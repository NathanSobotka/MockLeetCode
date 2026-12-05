"""API tests against a migrated temp DB with the two template problems synced
(local sandbox: real code execution, no Docker needed)."""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.content.sync import sync_all
from app.db.session import get_db, make_engine
from app.main import create_app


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

# Fails only on a hidden test (empty / single-element ledger).
HIDDEN_BUG = """
class Solution:
    def find_pair(self, amounts, target):
        if len(amounts) < 2:
            return [0, 0]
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


pytestmark = pytest.mark.sandbox


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    path = tmp_path_factory.mktemp("api") / "api.db"
    engine = make_engine(f"sqlite:///{path.as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        content = get_settings().content_dir
        sync_all(db, content, mode="local", only="pair-to-target")
        sync_all(db, content, mode="local", only="reverse-a-playlist")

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


def test_list_and_filter(client):
    r = client.get("/api/problems").json()
    assert r["total"] == 2
    # Numbers come from the file names (0004-pair-to-target, 0008-reverse-a-playlist);
    # the list is in number order.
    assert [(i["number"], i["slug"]) for i in r["items"]] == [(4, "pair-to-target"), (8, "reverse-a-playlist")]
    assert client.get("/api/problems/reverse-a-playlist").json()["number"] == 8
    r = client.get("/api/problems", params={"concept": "linked-lists"}).json()
    assert [i["slug"] for i in r["items"]] == ["reverse-a-playlist"]
    r = client.get("/api/problems", params={"q": "ledger"}).json()
    assert [i["slug"] for i in r["items"]] == ["pair-to-target"]
    r = client.get("/api/problems", params={"difficulty": "hard"}).json()
    assert r["total"] == 0


def test_detail_hides_secrets(client):
    d = client.get("/api/problems/pair-to-target").json()
    text = repr(d)
    assert "reference" not in text and "hints" not in text
    assert len(d["visible_tests"]) == 3 and d["hidden_test_count"] > 8
    assert client.get("/api/problems/nope").status_code == 404


def test_run_visible_and_custom(client):
    r = client.post(
        "/api/problems/pair-to-target/run",
        json={"code": GOOD, "custom_inputs": [{"amounts": [1, 2, 3], "target": 5}]},
    ).json()
    assert r["verdict"] == "passed" and r["total"] == 4
    custom = [c for c in r["cases"] if c["custom"]][0]
    assert custom["actual"] == [1, 2] and custom["status"] == "passed"


def test_bad_custom_input_rejected(client):
    r = client.post("/api/problems/pair-to-target/run", json={"code": GOOD, "custom_inputs": [{"x": 1}]})
    assert r.status_code == 422


def test_submit_wrong_answer_on_hidden_reveals_failing_case(client):
    r = client.post("/api/problems/pair-to-target/submit", json={"code": HIDDEN_BUG}).json()
    assert r["verdict"] == "wrong_answer"
    f = r["failing_case"]
    assert f["hidden"] is True
    assert f["expected"] == [-1, -1] and f["actual"] == [0, 0]
    # Only visible cases are listed in full.
    assert all(not c["hidden"] for c in r["cases"])


def test_submit_pass_updates_progress(client):
    r = client.post("/api/problems/pair-to-target/submit", json={"code": GOOD}).json()
    assert r["verdict"] == "passed" and r["passed"] == r["total"]
    d = client.get("/api/problems/pair-to-target").json()
    assert d["progress"]["status"] == "solved"
    assert d["progress"]["solve_count"] == 1
    lst = client.get("/api/problems", params={"status": "solved"}).json()
    assert [i["slug"] for i in lst["items"]] == ["pair-to-target"]


def test_runtime_error_and_tle(client):
    r = client.post("/api/problems/reverse-a-playlist/run",
                    json={"code": "class Solution:\n    def reverse_playlist(self, head):\n        return head.nope\n"}).json()
    assert r["verdict"] == "runtime_error"
    assert "AttributeError" in r["failing_case"]["error"]
    r = client.post("/api/problems/reverse-a-playlist/run",
                    json={"code": "class Solution:\n    def reverse_playlist(self, head):\n        while True: pass\n"}).json()
    assert r["verdict"] == "time_limit_exceeded"


def test_every_attempt_saved_and_star(client):
    # Counts only its own attempts, so it passes whichever other tests ran first (or on
    # another worker with pytest -n). A rejected request (422) is never stored.
    url = "/api/problems/pair-to-target"
    before = len(client.get(f"{url}/submissions").json())
    client.post(f"{url}/run", json={"code": GOOD})
    assert client.post(f"{url}/run", json={"code": GOOD, "custom_inputs": [{"x": 1}]}).status_code == 422
    client.post(f"{url}/submit", json={"code": GOOD})
    subs = client.get(f"{url}/submissions").json()  # newest first
    assert len(subs) == before + 2 and [s["mode"] for s in subs[:2]] == ["submit", "run"]
    assert subs[0]["code"] == GOOD
    r = client.patch("/api/problems/reverse-a-playlist/progress", json={"starred": True}).json()
    assert r["starred"] is True
    lst = client.get("/api/problems", params={"starred": "true"}).json()
    assert [i["slug"] for i in lst["items"]] == ["reverse-a-playlist"]


def test_code_autosave_round_trips_with_a_utc_timestamp(client):
    # The client fixture is shared by the module, so don't assume this problem is untouched.
    slug = "reverse-a-playlist"
    r = client.put(f"/api/problems/{slug}/code", json={"code": "class Solution:\n    pass\n"})
    assert r.status_code == 200
    p = client.get(f"/api/problems/{slug}").json()["progress"]
    assert p["last_code"] == "class Solution:\n    pass\n" and p["code_saved_at"] == r.json()["code_saved_at"]
    assert client.put(f"/api/problems/{slug}/code", json={"code": "x" * (64 * 1024 + 1)}).status_code == 422
    assert client.put("/api/problems/nope/code", json={"code": ""}).status_code == 404


def test_interview_prep_lists_known_problems_in_rank_order_with_companies(client):
    r = client.get("/api/interview-prep").json()
    # This module's DB has two problems, both on the list: the more commonly asked one first.
    items = r["items"]
    assert [i["slug"] for i in items] == ["reverse-a-playlist", "pair-to-target"]
    assert items[0]["rank"] < items[1]["rank"]
    assert items[0]["classic"] == "Reverse Linked List" and items[0]["companies"][0] == "amazon"
    assert {"number", "title", "difficulty", "status", "concepts", "due"} <= items[0].keys()
    companies = {c["key"]: c for c in r["companies"]}
    assert companies["amazon"]["name"] == "Amazon" and companies["amazon"]["count"] == 2
    counts = [c["count"] for c in r["companies"]]
    assert counts == sorted(counts, reverse=True)  # most questions first (ties keep the file order)
    assert companies["adobe"]["count"] == 0
