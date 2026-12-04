"""Databases track through the API: a real SQL problem synced, run, submitted and listed."""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.content.sync import sync_all
from app.db.session import get_db, make_engine
from app.llm import provider as llm
from app.main import create_app

GOOD = "SELECT c.id, c.name FROM Customers c LEFT JOIN Orders o ON o.customer_id = c.id WHERE o.id IS NULL ORDER BY c.id"
# Classic mistake: NOT IN breaks when the subquery has NULLs; here it's just missing the ORDER BY.
UNSORTED = "SELECT id, name FROM Customers WHERE id NOT IN (SELECT customer_id FROM Orders) ORDER BY name DESC"


@pytest.fixture
def client(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 's.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        s = sync_all(db, get_settings().content_dir, mode="local", only="4010-")
        assert s.added == ["never-ordered"], s.failed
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
        yield c
    subs.execute = orig
    llm.set_provider(None)
    engine.dispose()


def test_sql_problem_is_listed_in_the_databases_track_with_its_schema(client):
    d = client.get("/api/problems/never-ordered").json()
    assert d["kind"] == "sql" and d["mode"] == "sql" and d["language"] == "sql"
    assert set(d["signature"]["tables"]) == {"Customers", "Orders"}
    assert "sql" in d["starter_code"] and "reference_solution" not in d
    assert [i["slug"] for i in client.get("/api/problems", params={"mode": "sql"}).json()["items"]] == ["never-ordered"]
    tracks = {t["track"]: t for t in client.get("/api/roadmap", params={"track": "databases"}).json()["tracks"]}
    assert tracks["databases"]["total"] == 1
    assert client.get("/api/concepts/sql-joins").json()["lesson_md"].startswith("# Joins")


def test_run_and_submit_a_query(client):
    r = client.post("/api/problems/never-ordered/run", json={"code": GOOD, "language": "sql"}).json()
    assert r["verdict"] == "passed", r
    s = client.post("/api/problems/never-ordered/submit", json={"code": GOOD, "language": "sql"}).json()
    assert s["verdict"] == "passed" and s["passed"] == s["total"] >= 10
    bad = client.post("/api/problems/never-ordered/submit", json={"code": UNSORTED, "language": "sql"}).json()
    assert bad["verdict"] == "wrong_answer"


def test_custom_tables_get_expected_rows_from_the_reference(client):
    custom = [{"Customers": [[1, "Ava", "Lima", None], [2, "Ben", "Cairo", "b@x"]], "Orders": [[1, 2, "2024-01-01", 50]]}]
    r = client.post("/api/problems/never-ordered/run",
                    json={"code": GOOD, "language": "sql", "custom_inputs": custom}).json()
    case = [c for c in r["cases"] if c.get("custom")][0]
    assert case["expected"] == [[1, "Ava"]] and case["actual"] == [[1, "Ava"]]
    wrong_keys = client.post("/api/problems/never-ordered/run",
                             json={"code": GOOD, "language": "sql", "custom_inputs": [{"Customers": []}]})
    assert wrong_keys.status_code == 422


def test_python_code_is_refused_for_a_sql_problem_and_writes_are_blocked(client):
    r = client.post("/api/problems/never-ordered/run", json={"code": "print(1)", "language": "python"})
    assert r.status_code == 400 and "SQL" in r.json()["detail"]
    d = client.post("/api/problems/never-ordered/run", json={"code": "DELETE FROM Orders", "language": "sql"}).json()
    assert d["verdict"] != "passed" and "not authorized" in (d.get("message") or str(d))
