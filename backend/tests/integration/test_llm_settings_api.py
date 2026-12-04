"""Phase 8: choosing the AI provider on the Settings page (API side). No network, no keys sent."""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import BACKEND_DIR, get_settings
from app.db import models as m
from app.db.session import get_db, make_engine
from app.llm import provider as llm
from app.main import create_app


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    for k in ["LLM_PROVIDER", "LLM_MODEL", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENAI_COMPATIBLE_API_KEY",
              "OPENAI_COMPATIBLE_BASE_URL"]:
        monkeypatch.setenv(k, "")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("GEMINI_API_KEY", "secret-gemini-key")
    get_settings.cache_clear()
    engine = make_engine(f"sqlite:///{(tmp_path / 'llm.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)

    def make() -> TestClient:
        app = create_app()

        def override():
            with Session() as db:
                yield db

        app.dependency_overrides[get_db] = override
        return TestClient(app)

    yield make, Session
    llm.set_choice(None, None)
    llm.set_provider(None)
    get_settings.cache_clear()


def test_choice_is_saved_survives_a_restart_and_never_exposes_keys(make_client):
    make, Session = make_client
    with make() as c:
        st = c.get("/api/llm/status").json()
        assert (st["provider"], st["model"]) == ("anthropic", "claude-sonnet-5-5")
        assert "secret" not in str(st)
        r = c.put("/api/llm/choice", json={"provider": "gemini", "model": " gemini-test "})
        assert r.status_code == 200
        assert (r.json()["provider"], r.json()["model"], r.json()["key_configured"]) == ("gemini", "gemini-test", True)
    with Session() as db:
        row = db.get(m.Settings, 1)
        assert (row.llm_provider, row.llm_model) == ("gemini", "gemini-test")

    llm.set_choice(None, None)  # simulate a fresh process: memory empty, DB has the choice
    with make() as c:  # startup hook reloads it
        assert c.get("/api/llm/status").json()["model"] == "gemini-test"
        # Back to .env defaults.
        assert c.put("/api/llm/choice", json={"provider": None}).json()["provider"] == "anthropic"


def test_unknown_provider_and_missing_key_errors(make_client):
    make, _ = make_client
    with make() as c:
        assert c.put("/api/llm/choice", json={"provider": "skynet"}).status_code == 422
        r = c.post("/api/llm/test", json={"provider": "openai", "model": "gpt-x"})
        assert r.status_code == 503
        assert "OPENAI_API_KEY" in r.json()["detail"]["message"]
        assert c.get("/api/llm/models", params={"provider": "nope"}).status_code == 422


def test_connection_test_uses_the_chosen_provider(make_client, monkeypatch):
    make, _ = make_client
    calls = []

    class Stub:
        model = "stub"

        def chat(self, system, messages, effort="low"):
            calls.append(system)
            return "OK"

        def list_models(self):
            return ["a", "b"]

    monkeypatch.setattr(llm, "build_provider", lambda p, mdl: Stub())
    with make() as c:
        assert c.post("/api/llm/test", json={"provider": "gemini", "model": "g"}).json() == {"ok": True, "reply": "OK"}
        assert c.get("/api/llm/models", params={"provider": "gemini"}).json()["models"] == ["a", "b"]
    assert "connection test" in calls[0]
