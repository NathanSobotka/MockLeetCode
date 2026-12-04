"""Structured walkthroughs (fake LLM): only after Give Up, step by step, never touching scores."""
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
from app.llm import provider as llm
from app.llm.provider import FakeProvider
from app.main import create_app
from app.services.walkthrough import DONE_MARKER, LLD_STEPS, PROBLEM_STEPS

REF = "class Solution:\n    def f(self, xs):\n        return sorted(xs)  # REFERENCE-MARKER\n"


@pytest.fixture
def env(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'walk.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        p = m.Problem(slug="sort-it", title="Sort It", difficulty="easy", description_md="Sort the list.",
                      signature={"function": "f", "params": [{"name": "xs", "type": "list[int]"}],
                                 "returns": "list[int]"},
                      starter_code={}, comparator={}, expected_time="O(n log n)", expected_space="O(n)",
                      content_hash="x", examples=[])
        db.add(p)
        db.flush()
        db.add(m.ReferenceSolution(problem_id=p.id, language="python", code=REF))
        db.add(m.Hint(problem_id=p.id, level=1, content_md="HINT-ONE order matters"))
        ws = m.WorkSession(problem_id=p.id)
        db.add(ws)
        db.commit()
        sid = ws.id
        sync_lld(db, get_settings().content_dir)

    app = create_app()

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    fake = FakeProvider(chat_reply="Restate the problem in your own words.")
    llm.set_provider(fake)
    with TestClient(app) as c:
        yield c, fake, sid, Session
    llm.set_provider(None)
    engine.dispose()


def _give_up(c, sid):
    r = c.post(f"/api/sessions/{sid}/finish", json={"outcome": "gave_up"})
    assert r.status_code == 200, r.text


def test_locked_until_give_up(env):
    c, fake, sid, _ = env
    st = c.get(f"/api/sessions/{sid}/walkthrough").json()
    assert st["available"] is False and st["started"] is False and st["total"] == len(PROBLEM_STEPS)
    r = c.post(f"/api/sessions/{sid}/walkthrough/start", json={})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "not_gave_up"
    assert fake.calls == []  # nothing was sent to the model


def test_problem_walkthrough_step_by_step(env):
    c, fake, sid, Session = env
    _give_up(c, sid)
    with Session() as db:
        before = db.scalar(select(m.ReviewItem).where(m.ReviewItem.item_type == "problem"))
        due, struggle = before.due_at, db.get(m.WorkSession, sid).struggle_score

    st = c.post(f"/api/sessions/{sid}/walkthrough/start", json={"code": "class Solution: ..."}).json()
    assert st["started"] and st["step"] == 1 and len(st["messages"]) == 2
    system = fake.calls[-1]["system"]
    assert "step 1 of 7" in system and "Understand the problem" in system
    assert "REFERENCE-MARKER" in system and "HINT-ONE" in system  # attempt is over: coach knows the answer
    assert "never give the full solution" in system
    # starting twice does not restart or call the model again
    n = len(fake.calls)
    assert c.post(f"/api/sessions/{sid}/walkthrough/start", json={}).json()["step"] == 1 and len(fake.calls) == n

    # the coach marks the step complete -> UI can highlight Next step
    fake.chat_reply = f"Good restatement. ✅ {DONE_MARKER}, press **Next step**."
    st = c.post(f"/api/sessions/{sid}/walkthrough/reply", json={"message": "Return xs sorted.", "code": "x"}).json()
    assert st["step_done"] is True
    assert "Student's current code" in fake.calls[-1]["messages"][-1]["content"]

    fake.chat_reply = "Let's try one small example by hand."
    st = c.post(f"/api/sessions/{sid}/walkthrough/next", json={}).json()
    assert st["step"] == 2 and st["step_done"] is False
    assert "step 2 of 7" in fake.calls[-1]["system"]

    c.post(f"/api/sessions/{sid}/walkthrough/stuck", json={})
    assert "I'm stuck" in fake.calls[-1]["messages"][-1]["content"]

    for _ in range(len(PROBLEM_STEPS) - 1):  # through the last step, then finished
        st = c.post(f"/api/sessions/{sid}/walkthrough/next", json={}).json()
    assert st["finished"] is True
    assert c.post(f"/api/sessions/{sid}/walkthrough/reply", json={"message": "hi"}).status_code == 409

    # scores and the review schedule are untouched by the walkthrough
    with Session() as db:
        after = db.scalar(select(m.ReviewItem).where(m.ReviewItem.item_type == "problem"))
        assert after.due_at == due and after.clean_streak == 0
        assert db.get(m.WorkSession, sid).struggle_score == struggle == 100


def test_failed_ai_call_changes_nothing(env):
    c, fake, sid, Session = env
    _give_up(c, sid)
    c.post(f"/api/sessions/{sid}/walkthrough/start", json={})

    def boom(*a, **k):
        raise llm.LLMUnavailable("down")

    fake.chat = boom
    assert c.post(f"/api/sessions/{sid}/walkthrough/next", json={}).status_code == 503
    st = c.get(f"/api/sessions/{sid}/walkthrough").json()
    assert st["step"] == 1 and len(st["messages"]) == 2  # did not advance, nothing half-stored


def test_failed_start_leaves_no_thread(env):
    c, fake, sid, Session = env
    _give_up(c, sid)

    def boom(*a, **k):
        raise llm.LLMUnavailable("down")

    fake.chat = boom
    assert c.post(f"/api/sessions/{sid}/walkthrough/start", json={}).status_code == 503
    assert c.get(f"/api/sessions/{sid}/walkthrough").json()["started"] is False


def test_lld_walkthrough(env):
    c, fake, _, _ = env
    lsid = c.post("/api/lld/questions/parking-lot/session").json()["id"]
    assert c.post(f"/api/lld/sessions/{lsid}/walkthrough/start", json={}).status_code == 409
    c.post(f"/api/lld/sessions/{lsid}/finish", json={"outcome": "gave_up"})
    st = c.post(f"/api/lld/sessions/{lsid}/walkthrough/start", json={}).json()
    assert st["step"] == 1 and st["total"] == len(LLD_STEPS)
    system = fake.calls[-1]["system"]
    assert "Clarify requirements" in system and "classDiagram" in system  # coach has the reference design
    st = c.post(f"/api/lld/sessions/{lsid}/walkthrough/reply",
                json={"message": "Which vehicles fit which spots?", "code": "classDiagram\n class Garage"}).json()
    assert len(st["messages"]) == 4
    assert "attached code/diagram" in fake.calls[-1]["messages"][-1]["content"]
