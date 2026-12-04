"""LLD interview flow with a fake LLM: no key, no network, no cost.

The key checks are about what the model is GIVEN at each point:
  - the interviewer never sees the reference design or the hints
  - Need Help sees hints only up to its level, and the reference only at a confirmed level 5
  - the grader's 0-4 scores flow into the struggle score and the review schedule
"""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.content.lld import sync_lld
from app.db import models as m
from app.db.session import get_db, make_engine
from app.learning.config import get_config
from app.llm import provider as llm
from app.llm.provider import FakeProvider
from app.main import create_app

CATS = get_config().lld.rubric_categories
GRADE_ALL_4 = {
    "scores": {c: {"score": 4, "reason": f"strong {c}"} for c in CATS},
    "summary": "Solid design.",
    "strengths": ["Clear classes"],
    "improvements": ["Discuss concurrency earlier"],
}


@pytest.fixture
def env(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'lld.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        sync_lld(db, get_settings().content_dir)
        q = db.scalar(select(m.LldQuestion).where(m.LldQuestion.slug == "parking-lot"))
        secrets = {"reference": q.reference_design_md, "hints": dict(q.hints),
                   "twist": q.new_requirement_md}

    app = create_app()

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    fake = FakeProvider(json_reply=GRADE_ALL_4, chat_reply="Good start. Which vehicle sizes exist?")
    llm.set_provider(fake)
    with TestClient(app) as c:
        yield c, fake, secrets, Session
    llm.set_provider(None)
    engine.dispose()


def _open(c) -> dict:
    r = c.post("/api/lld/questions/parking-lot/session")
    assert r.status_code == 200, r.text
    return r.json()


def _say(c, sid, text="I'd ask which vehicles fit which spots.", **extra):
    r = c.post(f"/api/lld/sessions/{sid}/messages", json={"text": text, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def test_list_and_public_question_hide_secrets(env):
    c, _, secrets, _ = env
    qs = c.get("/api/lld/questions").json()
    assert len(qs) == 7 and all(q["attempts"] == 0 for q in qs)
    s = _open(c)
    body = str(s)
    assert secrets["reference"][:60] not in body
    assert not any(h[:30] in body for h in secrets["hints"].values())
    assert "interviewer_focus" not in body
    assert s["new_requirement_md"] is None  # twist is hidden until its stage
    assert [st["key"] for st in s["question"]["stages"]][0] == "clarify"


def test_open_session_resumes_in_progress(env):
    c, *_ = env
    assert _open(c)["id"] == _open(c)["id"]


def test_interviewer_never_sees_reference_or_hints(env):
    c, fake, secrets, _ = env
    sid = _open(c)["id"]
    s = _say(c, sid, diagram="classDiagram\n  class Garage")
    assert [x["role"] for x in s["messages"]] == ["user", "interviewer"]
    assert s["messages"][0]["diagram"].startswith("classDiagram")
    call = fake.calls[-1]
    assert call["kind"] == "chat"
    seen = call["system"] + str(call["messages"])
    assert secrets["reference"][:60] not in seen
    assert not any(h[:30] in seen for h in secrets["hints"].values())
    assert "Current stage: **clarify**" in call["system"]
    assert "class Garage" in call["messages"][-1]["content"]  # the diagram reached the interviewer


def test_failed_ai_call_stores_nothing(env):
    c, fake, _, Session = env
    sid = _open(c)["id"]

    def boom(*a, **k):
        raise llm.LLMUnavailable("AI is down")

    fake.chat = boom
    r = c.post(f"/api/lld/sessions/{sid}/messages", json={"text": "hello"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "llm"
    with Session() as db:
        assert db.scalars(select(m.LldMessage)).all() == []


def test_stages_advance_and_reveal_twist(env):
    c, fake, secrets, _ = env
    sid = _open(c)["id"]
    for expected in ("classes", "relationships", "patterns", "new_requirement"):
        s = c.post(f"/api/lld/sessions/{sid}/advance").json()
        assert s["current_stage"] == expected
    assert s["new_requirement_md"] == secrets["twist"]
    r = c.post(f"/api/lld/sessions/{sid}/advance")
    assert r.status_code == 409  # already at the last stage
    _say(c, sid, "EV spots become a ChargingSpot subclass.")
    assert secrets["twist"][:40] in fake.calls[-1]["system"]


def test_help_levels_are_gated(env):
    c, fake, secrets, _ = env
    sid = _open(c)["id"]
    h = secrets["hints"]
    for level in (1, 2, 3, 4):
        r = c.post(f"/api/lld/sessions/{sid}/help/next", json={})
        assert r.status_code == 200 and r.json()["level"] == level
        sysmsg = fake.calls[-1]["system"]
        assert h[str(level)][:30] in sysmsg
        if level < 4:
            assert h[str(level + 1)][:30] not in sysmsg
        assert secrets["reference"][:60] not in sysmsg
    r = c.post(f"/api/lld/sessions/{sid}/help/next", json={})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "confirm_required"
    r = c.post(f"/api/lld/sessions/{sid}/help/next", json={"confirm_solution": True})
    assert r.status_code == 200 and r.json()["solution_confirmed"]
    assert secrets["reference"][:60] in fake.calls[-1]["system"]
    s = c.get(f"/api/lld/sessions/{sid}").json()
    assert s["max_help_level"] == 5 and s["reference_design_md"] == secrets["reference"]


def test_help_ask_needs_help_first(env):
    c, *_ = env
    sid = _open(c)["id"]
    assert c.post(f"/api/lld/sessions/{sid}/help/ask", json={"question": "why?"}).status_code == 409
    c.post(f"/api/lld/sessions/{sid}/help/next", json={})
    r = c.post(f"/api/lld/sessions/{sid}/help/ask", json={"question": "why?"})
    assert r.status_code == 200 and len(r.json()["messages"]) == 4


def test_finish_requires_an_answer(env):
    c, *_ = env
    sid = _open(c)["id"]
    r = c.post(f"/api/lld/sessions/{sid}/finish", json={"outcome": "solved"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "empty"


def test_finish_grades_scores_and_schedules(env):
    c, fake, secrets, Session = env
    sid = _open(c)["id"]
    _say(c, sid)
    r = c.post(f"/api/lld/sessions/{sid}/finish", json={"outcome": "solved", "confidence": 0})
    assert r.status_code == 200, r.text
    body = r.json()
    grader = fake.calls[-1]
    assert grader["kind"] == "json"
    assert set(grader["schema"]["properties"]["scores"]["required"]) == set(CATS)
    assert secrets["reference"][:60] in grader["messages"][0]["content"]  # calibration only
    fin = body["finish"]
    assert fin["rubric_pct"] == 1.0 and fin["struggle"] == 0 and fin["clean"]
    s = body["session"]
    assert s["status"] == "solved" and s["result"]["grading"]["scores"]["solid"]["reason"] == "strong solid"
    assert s["reference_design_md"] == secrets["reference"]  # revealed after finishing
    with Session() as db:
        item = db.scalar(select(m.ReviewItem).where(m.ReviewItem.item_type == "lld"))
        assert item is not None and item.interval_days == 14
    q = next(x for x in c.get("/api/lld/questions").json() if x["slug"] == "parking-lot")
    assert q["attempts"] == 1 and q["best_rubric_pct"] == 1.0 and q["next_review_day"]
    # finished sessions are read-only, and a new attempt is a new session
    assert c.post(f"/api/lld/sessions/{sid}/messages", json={"text": "more"}).status_code == 409
    assert _open(c)["id"] != sid


def test_give_up_scores_100(env):
    c, *_ = env
    sid = _open(c)["id"]
    r = c.post(f"/api/lld/sessions/{sid}/finish", json={"outcome": "gave_up"})
    assert r.status_code == 200
    assert r.json()["finish"]["struggle"] == 100 and r.json()["finish"]["interval_days"] == 1


def test_grader_failure_leaves_session_open(env):
    c, fake, _, _ = env
    sid = _open(c)["id"]
    _say(c, sid)

    def boom(*a, **k):
        raise llm.LLMError("bad reply")

    fake.json = boom
    assert c.post(f"/api/lld/sessions/{sid}/finish", json={"outcome": "solved"}).status_code == 502
    assert c.get(f"/api/lld/sessions/{sid}").json()["status"] == "in_progress"


def test_heartbeat_caps_seconds(env):
    c, *_ = env
    sid = _open(c)["id"]
    assert c.post(f"/api/lld/sessions/{sid}/heartbeat", json={"seconds": 600}).json()["active_seconds"] == 60
