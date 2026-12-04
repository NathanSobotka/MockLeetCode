"""Phases 9-11 through the API: a real debug problem synced, submitted, scored and reviewed."""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.content.sync import sync_all
from app.db import models as m
from app.db.session import get_db, make_engine
from app.llm import provider as llm
from app.llm.provider import FakeProvider
from app.main import create_app

FIXED_FROM = ("range(len(takings) - 1)", "range(len(takings))")


@pytest.fixture
def client(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'p.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        s = sync_all(db, get_settings().content_dir, mode="local", only="1001-")
        assert s.added == ["shift-total"], s.failed
    app = create_app()

    def override():
        with Session() as db:
            yield db

    app.dependency_overrides[get_db] = override
    import app.services.submissions as subs

    orig = subs.execute

    async def local_execute(req, mode=None):
        return await orig(req, mode="local")

    subs.execute = local_execute
    with TestClient(app) as c:
        yield c, Session
    subs.execute = orig
    llm.set_provider(None)
    engine.dispose()


def test_debug_problem_detail_lists_and_lesson(client):
    c, _ = client
    d = c.get("/api/problems/shift-total").json()
    assert d["mode"] == "debug"
    assert "range(len(takings) - 1)" in d["starter_code"]["python"]  # the buggy program is prefilled
    assert "bug" not in d and "mode_data" not in d and "summary" not in str(d)  # location never leaks
    items = c.get("/api/problems", params={"mode": "debug"}).json()["items"]
    assert [i["slug"] for i in items] == ["shift-total"]
    assert c.get("/api/problems", params={"mode": "refactor"}).json()["total"] == 0
    concepts = {x["slug"]: x for x in c.get("/api/concepts").json()}
    assert concepts["debug-off-by-one"]["track"] == "debugging" and concepts["debug-off-by-one"]["has_lesson"]
    lesson = c.get("/api/concepts/debug-off-by-one").json()
    assert lesson["lesson_md"].startswith("# Off-by-one") and lesson["problems"][0]["slug"] == "shift-total"


def test_track_totals_count_each_problem_once_by_mode(client):
    # shift-total is tagged debug-off-by-one AND arrays (an algorithms concept). Summing
    # per-concept counts would add it to both tracks; totals must come from its mode.
    c, _ = client
    tracks = {t["track"]: t for t in c.get("/api/roadmap", params={"track": "debugging"}).json()["tracks"]}
    assert tracks["debugging"]["total"] == 1
    assert tracks["algorithms"]["total"] == 0


def test_roadmap_counts_are_a_breakdown_concepts_add_up_to_tiers_add_up_to_track(client):
    # Each problem is counted once, under its primary concept, in its own track only.
    c, _ = client
    for track, expected in (("debugging", 1), ("algorithms", 0)):
        r = c.get("/api/roadmap", params={"track": track}).json()
        for tier in r["tiers"]:
            assert tier["total"] == sum(x["problem_count"] for x in tier["concepts"])
        assert sum(t["total"] for t in r["tiers"]) == expected
    arrays = [x for t in c.get("/api/roadmap").json()["tiers"] for x in t["concepts"] if x["slug"] == "arrays"][0]
    assert arrays["problem_count"] == 0 and arrays["tagged_count"] == 1  # shift-total only mentions arrays


def test_submit_scores_the_fix_and_the_rubric_review_completes_the_score(client):
    c, Session = client
    c.post("/api/problems/shift-total/session")
    buggy = c.post("/api/problems/shift-total/submit", json={"code": c.get("/api/problems/shift-total").json()["starter_code"]["python"], "language": "python"}).json()
    assert buggy["verdict"] == "wrong_answer" and buggy["quality"]["score"] is None

    fixed = c.get("/api/problems/shift-total").json()["starter_code"]["python"].replace(*FIXED_FROM)
    r = c.post("/api/problems/shift-total/submit", json={"code": fixed, "language": "python"}).json()
    assert r["verdict"] == "passed"
    q = r["quality"]
    assert (q["type"], q["lines_changed"], q["fix_score"], q["score"]) == ("debug", 1, 100, 100)

    grade = {"scores": {"root_cause": {"score": 4, "reason": "r"}, "minimal_change": {"score": 4, "reason": "m"},
                        "robustness": {"score": 2, "reason": "b"}},
             "summary": "Good fix.", "strengths": ["focused"], "improvements": ["test empty input"]}
    fake = FakeProvider(json_reply=grade)
    llm.set_provider(fake)
    rev = c.post(f"/api/submissions/{r['submission_id']}/review").json()
    assert rev["kind"] == "rubric" and rev["mode"] == "debug" and set(rev["categories"]) == set(grade["scores"])
    assert "Score each rubric category" in fake.calls[0]["system"]
    with Session() as db:
        sub = db.get(m.Submission, r["submission_id"])
        assert sub.quality["rubric_pct"] == round(10 / 12, 3)
        assert sub.quality["score"] == round(0.5 * 100 + 0.5 * 100 * 10 / 12)  # 92


def test_need_help_level_3_tells_the_coach_about_the_bug(client):
    c, _ = client
    sid = c.post("/api/problems/shift-total/session").json()["id"]
    fake = FakeProvider(chat_reply="Look at the loop bounds.")
    llm.set_provider(fake)
    for _ in range(3):
        c.post(f"/api/sessions/{sid}/help/next", json={"code": "x"})
    systems = [x["system"] for x in fake.calls]
    assert "MODE: DEBUGGING" in systems[0]
    assert all("The planted bug (for your guidance" not in x for x in systems[:2])
    assert "stops one shift early" in systems[2]
