"""HTTP tests for sessions, settings, dashboard and progress (local sandbox)."""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.content.sync import sync_all
from app.db.session import get_db, make_engine
from app.main import create_app

pytestmark = pytest.mark.sandbox

GOOD = """
class Solution:
    def find_pair(self, amounts, target):
        l, r = 0, len(amounts) - 1
        while l < r:
            s = amounts[l] + amounts[r]
            if s == target:
                return [l, r]
            if s < target:
                l += 1
            else:
                r -= 1
        return [-1, -1]
"""
BAD = "class Solution:\n    def find_pair(self, amounts, target):\n        return [0, 1]\n"


@pytest.fixture
def client(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'api.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        content = get_settings().content_dir
        for slug in ("pair-to-target", "reverse-a-playlist"):
            sync_all(db, content, mode="local", only=slug)

    app = create_app()

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    import app.services.submissions as subs

    orig = subs.execute

    async def local_execute(req, mode=None):
        return await orig(req, mode="local")

    subs.execute = local_execute
    with TestClient(app) as c:
        yield c
    subs.execute = orig
    engine.dispose()


def test_open_session_is_reused(client):
    a = client.post("/api/problems/pair-to-target/session").json()
    b = client.post("/api/problems/pair-to-target/session").json()
    assert a["id"] == b["id"] and a["status"] == "in_progress"
    assert client.post("/api/problems/nope/session").status_code == 404


def test_heartbeat_adds_capped_time(client):
    sid = client.post("/api/problems/pair-to-target/session").json()["id"]
    assert client.post(f"/api/sessions/{sid}/heartbeat", json={"seconds": 30}).json()["active_seconds"] == 30
    assert client.post(f"/api/sessions/{sid}/heartbeat", json={"seconds": 600}).json()["active_seconds"] == 90
    assert client.post(f"/api/sessions/{sid}/heartbeat", json={"seconds": -1}).status_code == 422


def test_solve_flow_scores_and_schedules(client):
    sid = client.post("/api/problems/pair-to-target/session").json()["id"]
    # Solved needs a passing submit first.
    assert client.post(f"/api/sessions/{sid}/finish", json={"outcome": "solved", "confidence": 0}).status_code == 409
    client.post("/api/problems/pair-to-target/submit", json={"code": BAD})
    r = client.post("/api/problems/pair-to-target/submit", json={"code": GOOD}).json()
    assert r["verdict"] == "passed" and r["session_id"] == sid
    s = client.post("/api/problems/pair-to-target/session").json()
    assert s["has_passing_submit"] and s["failed_submissions"] == 1

    res = client.post(f"/api/sessions/{sid}/finish", json={"outcome": "solved", "confidence": 1}).json()
    assert res["struggle"] == 10  # 1 failed submit (5) + unsure (5)
    assert res["interval_days"] == 14 and res["clean"]
    # A new attempt gets a new session.
    assert client.post("/api/problems/pair-to-target/session").json()["id"] != sid


def test_give_up_and_dashboard(client):
    client.patch("/api/settings", json={"timezone": "America/Chicago", "daily_goal": 3})
    sid = client.post("/api/problems/reverse-a-playlist/session").json()["id"]
    client.post("/api/problems/reverse-a-playlist/run", json={"code": "x = 1"})
    res = client.post(f"/api/sessions/{sid}/finish", json={"outcome": "gave_up"}).json()
    assert res["struggle"] == 100 and res["interval_days"] == 1
    assert res["variant_problem_slug"] is None  # no other linked-lists problem loaded

    d = client.get("/api/dashboard").json()
    assert d["timezone"] == "America/Chicago"
    assert d["goal"] == {"daily": 3, "solved_today": 0, "minutes_today": 0}
    assert d["streak"]["current"] == 1  # a submission today
    assert [w["slug"] for w in d["weak_concepts"]] == ["linked-lists"]
    assert d["due_reviews"] == []  # due tomorrow, not today
    # Linked lists is weak, but its only problem is already queued for review.
    assert d["recommended"]["slug"] == "pair-to-target"
    assert d["progress"]["attempted"] == 1
    # Redesign fields: one sitting, a Run (not a Submit), 7 days of minutes.
    assert d["sessions_total"] == 1
    assert d["acceptance"] == {"submits": 0, "accepted": 0, "pct": None}
    assert len(d["week_minutes"]) == 7 and d["week_minutes"][-1]["date"] == d["today"]
    assert d["resume"]["slug"] == "reverse-a-playlist" and d["resume"]["concept"]["slug"] == "linked-lists"
    assert [u["slug"] for u in d["up_next"]][:2] == ["reverse-a-playlist", "pair-to-target"]
    assert len({u["slug"] for u in d["up_next"]}) == len(d["up_next"]) <= 3


def test_progress_page_data(client):
    sid = client.post("/api/problems/pair-to-target/session").json()["id"]
    client.post("/api/problems/pair-to-target/submit", json={"code": GOOD})
    client.post(f"/api/sessions/{sid}/finish", json={"outcome": "solved", "confidence": 0})
    p = client.get("/api/progress").json()
    assert p["progress"]["by_difficulty"]["easy"] == {"solved": 1, "total": 2}
    assert p["acceptance"] == {"submits": 1, "accepted": 1, "pct": 100}
    assert len(p["heatmap"]) == 365
    assert p["heatmap"][-1]["solved"] == 1 and p["heatmap"][-1]["submissions"] == 1
    assert p["weekly"][-1]["solved"] == 1 and len(p["weekly"]) == 12
    assert {x["key"] for x in p["lists"]} == {"blind75", "neetcode150"}
    two = next(c for c in p["concepts"] if c["slug"] == "two-pointers")
    assert two["status"] == "in_progress" and two["solved_count"] == 1
    lst = client.get("/api/problems", params={"status": "solved"}).json()
    assert [i["slug"] for i in lst["items"]] == ["pair-to-target"]


def test_settings_validation(client):
    assert client.patch("/api/settings", json={"timezone": "Mars/Base"}).status_code == 422
    assert client.patch("/api/settings", json={"daily_goal": 0}).status_code == 422
    assert client.get("/api/settings").json()["timezone"] == "UTC"


def test_optional_timer_untimed_by_default_and_overtime_only_counts_after_start(client):
    """Untimed sessions get no overtime points; a timer switched on later counts from then."""
    slug = client.get("/api/problems").json()["items"][0]["slug"]
    s = client.post(f"/api/problems/{slug}/session").json()
    assert (s["timed"], s["timer_from_seconds"]) == (False, None)
    sid = s["id"]
    for _ in range(10):  # 10 x 300 s = 50 minutes of untimed thinking
        client.post(f"/api/sessions/{sid}/heartbeat", json={"seconds": 300})
    started = client.post(f"/api/sessions/{sid}/timer").json()
    assert started["timed"] is True and started["timer_from_seconds"] == started["active_seconds"]
    # Starting again is a no-op (keeps the original start).
    assert client.post(f"/api/sessions/{sid}/timer").json()["timer_from_seconds"] == started["timer_from_seconds"]
    r = client.post(f"/api/sessions/{sid}/finish", json={"outcome": "gave_up"}).json()
    assert r["breakdown"]["overtime"] == 0  # 50 untimed minutes never count as overtime


def test_timed_session_from_the_start(client):
    slug = client.get("/api/problems").json()["items"][1]["slug"]
    s = client.post(f"/api/problems/{slug}/session", json={"timed": True}).json()
    assert (s["timed"], s["timer_from_seconds"]) == (True, 0)
