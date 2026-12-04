"""Roadmap and History endpoints, driven through real sessions (local sandbox)."""
import pytest

from app.config import get_settings
from app.content.lld import sync_lld
from app.db.session import get_db
from tests.integration.test_learning_api import BAD, GOOD, client  # noqa: F401 (fixture)

pytestmark = pytest.mark.sandbox


def _open(c, slug="pair-to-target") -> int:
    return c.post(f"/api/problems/{slug}/session").json()["id"]


def test_roadmap_groups_concepts_by_tier(client):  # noqa: F811
    r = client.get("/api/roadmap").json()
    tiers = [t["tier"] for t in r["tiers"]]
    assert tiers == [t for t in ("foundation", "core", "advanced") if t in tiers] and tiers[0] == "foundation"
    concepts = [c for t in r["tiers"] for c in t["concepts"]]
    orders = [c["order"] for c in concepts if c["tier"] == "foundation"]
    assert orders == sorted(orders)
    two = next(c for c in concepts if c["slug"] == "two-pointers")
    assert two["problem_count"] >= 1 and two["solved_count"] == 0 and "description" in two
    assert {c["status"] for c in concepts} <= {"mastered", "weak", "in_progress", "available", "locked"}
    foundation = r["tiers"][0]
    assert foundation["total"] == sum(c["problem_count"] for c in foundation["concepts"])


def test_history_lists_real_attempts_only(client):  # noqa: F811
    _open(client)  # opened, nothing done
    assert client.get("/api/history").json() == {"total": 0, "items": []}

    sid = _open(client)
    client.post("/api/problems/pair-to-target/submit", json={"code": BAD})
    client.post("/api/problems/pair-to-target/submit", json={"code": GOOD})
    client.post(f"/api/sessions/{sid}/finish", json={"outcome": "solved", "confidence": 0})

    h = client.get("/api/history").json()
    assert h["total"] == 1
    item = h["items"][0]
    assert item["kind"] == "problem" and item["id"] == sid and item["status"] == "solved"
    assert item["submits"] == 2 and item["last_verdict"] == "passed" and item["struggle"] == 5

    d = client.get(f"/api/history/sessions/{sid}").json()
    assert [s["verdict"] for s in d["submissions"]] == ["wrong_answer", "passed"]
    assert "find_pair" in d["submissions"][1]["code"]
    assert d["scheduled"]["interval_days"] == 14 and d["confidence"] == 0
    assert client.get("/api/history/sessions/99999").status_code == 404

    # solving updated the roadmap
    concepts = [c for t in client.get("/api/roadmap").json()["tiers"] for c in t["concepts"]]
    assert next(c for c in concepts if c["slug"] == "two-pointers")["solved_count"] == 1


def test_history_merges_lld_and_filters(client):  # noqa: F811
    db_gen = client.app.dependency_overrides[get_db]()
    sync_lld(next(db_gen), get_settings().content_dir)
    db_gen.close()

    sid = _open(client)
    client.post(f"/api/sessions/{sid}/finish", json={"outcome": "gave_up"})
    lid = client.post("/api/lld/questions/parking-lot/session").json()["id"]
    client.post(f"/api/lld/sessions/{lid}/finish", json={"outcome": "gave_up"})

    h = client.get("/api/history").json()
    assert [(i["kind"], i["id"]) for i in h["items"]] == [("lld", lid), ("problem", sid)]  # newest first
    assert client.get("/api/history?kind=lld").json()["total"] == 1
    assert client.get("/api/history?status=solved").json()["total"] == 0
    assert client.get("/api/history?limit=1&offset=1").json()["items"][0]["kind"] == "problem"
    assert client.get("/api/history?kind=bogus").status_code == 422

    t = client.get("/api/history/trends").json()
    assert [p["struggle"] for p in t["struggle"]] == [100, 100]
    assert t["concepts"] and t["concepts"][0]["points"]
