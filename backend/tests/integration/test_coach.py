"""Code review + Need Help with a fake LLM: no key, no network, no cost.

The important checks are about what the model is GIVEN: hints only up to the
current level, and the reference solution only after level-5 confirmation.
"""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.config import BACKEND_DIR
from app.db import models as m
from app.db.session import get_db, make_engine
from app.llm import provider as llm
from app.llm.provider import FakeProvider, LLMRateLimited, RateLimiter
from app.main import create_app

REF = "class Solution:\n    def f(self, xs):\n        return sorted(xs)  # REFERENCE-MARKER\n"
HINTS = {1: "HINT-ONE what order?", 2: "HINT-TWO sort first", 3: "HINT-THREE steps", 4: "HINT-FOUR pseudo"}

REVIEW = {
    "summary": "Clean.",
    "complexity": {"your_time": "O(n log n)", "your_space": "O(n)", "best_time": "O(n log n)",
                   "best_space": "O(n)", "rating": "optimal", "explanation": "Sorting dominates."},
    "strengths": ["Uses built-ins"],
    "improvements": [],
    "better_approach": {"needed": False, "idea": "", "worked_example": ""},
}


@pytest.fixture
def env(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'coach.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as db:
        p = m.Problem(slug="sort-it", title="Sort It", difficulty="easy", description_md="Sort the list.",
                      signature={"function": "f", "params": [{"name": "xs", "type": "list[int]"}], "returns": "list[int]"},
                      starter_code={}, comparator={}, expected_time="O(n log n)", expected_space="O(n)",
                      content_hash="x", examples=[{"input": {"xs": [2, 1]}, "output": [1, 2]}])
        db.add(p)
        db.flush()
        db.add(m.ReferenceSolution(problem_id=p.id, language="python", code=REF))
        for lvl, txt in HINTS.items():
            db.add(m.Hint(problem_id=p.id, level=lvl, content_md=txt))
        ws = m.WorkSession(problem_id=p.id)
        db.add(ws)
        db.flush()
        db.add(m.Submission(session_id=ws.id, problem_id=p.id, language="python", code="return xs",
                            mode="submit", verdict="wrong_answer", passed=0, total=3,
                            failing_case={"input": {"xs": [3, 1]}, "expected": [1, 3], "actual": [3, 1]}))
        good = m.Submission(session_id=ws.id, problem_id=p.id, language="python", code="return sorted(xs)",
                            mode="submit", verdict="passed", passed=3, total=3, runtime_ms=4.0)
        db.add(good)
        db.commit()
        ids = {"session": ws.id, "good": good.id, "bad": good.id - 1}

    app = create_app()

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    fake = FakeProvider(json_reply=REVIEW, chat_reply="What happens if the list is empty? Try it.")
    llm.set_provider(fake)
    with TestClient(app) as c:
        yield c, fake, ids, Session
    llm.set_provider(None)
    engine.dispose()


def system_of(call):
    return call["system"]


# ------------------------------------------------------------------ review


def test_review_accepted_submission_and_cache(env):
    c, fake, ids, _ = env
    r = c.post(f"/api/submissions/{ids['good']}/review")
    assert r.status_code == 200
    body = r.json()
    assert body["complexity"]["rating"] == "optimal" and body["model"] == "fake-model"
    sent = fake.calls[0]["messages"][0]["content"]
    assert "PASSED 3/3" in sent and "return sorted(xs)" in sent and "O(n log n)" in sent
    assert fake.calls[0]["schema"]["additionalProperties"] is False
    # Second request is served from the database.
    c.post(f"/api/submissions/{ids['good']}/review")
    assert len(fake.calls) == 1
    c.post(f"/api/submissions/{ids['good']}/review", params={"force": True})
    assert len(fake.calls) == 2


def test_review_refused_for_failed_submission(env):
    c, fake, ids, _ = env
    r = c.post(f"/api/submissions/{ids['bad']}/review")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "not_accepted"
    assert fake.calls == []
    assert c.post("/api/submissions/99999/review").status_code == 404


# ------------------------------------------------------------------ need help gating


def test_help_hidden_until_requested(env):
    c, fake, ids, _ = env
    h = c.get(f"/api/sessions/{ids['session']}/help").json()
    assert h["level"] == 0 and h["messages"] == []
    r = c.post(f"/api/sessions/{ids['session']}/help/ask", json={"question": "hi", "code": ""})
    assert r.status_code == 409  # must press Need Help first
    assert fake.calls == []


def test_each_level_only_sees_its_hints(env):
    c, fake, ids, Session = env
    sid = ids["session"]
    for level in range(1, 5):
        r = c.post(f"/api/sessions/{sid}/help/next", json={"code": "def f(xs): pass"})
        assert r.status_code == 200 and r.json()["level"] == level
        system = system_of(fake.calls[-1])
        for h, txt in HINTS.items():
            assert (txt in system) == (h <= level), f"level {level} hint {h}"
        assert "REFERENCE-MARKER" not in system
        assert "Never write solution code" in system
    with Session() as db:
        assert db.get(m.WorkSession, sid).max_help_level == 4  # feeds the struggle score


def test_level5_needs_confirmation_then_gets_reference(env):
    c, fake, ids, Session = env
    sid = ids["session"]
    for _ in range(4):
        c.post(f"/api/sessions/{sid}/help/next", json={"code": ""})
    n = len(fake.calls)
    r = c.post(f"/api/sessions/{sid}/help/next", json={"code": ""})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "confirm_required"
    assert len(fake.calls) == n  # no LLM call, level unchanged
    assert c.get(f"/api/sessions/{sid}/help").json()["level"] == 4
    r = c.post(f"/api/sessions/{sid}/help/next", json={"code": "", "confirm_solution": True})
    assert r.status_code == 200 and r.json()["level"] == 5 and r.json()["solution_confirmed"]
    assert "REFERENCE-MARKER" in system_of(fake.calls[-1])
    with Session() as db:
        assert db.get(m.WorkSession, sid).max_help_level == 5
    assert c.post(f"/api/sessions/{sid}/help/next", json={"code": "", "confirm_solution": True}).status_code == 409


def test_help_sees_current_code_and_failing_test(env):
    c, fake, ids, _ = env
    c.post(f"/api/sessions/{ids['session']}/help/next", json={"code": "MY-CURRENT-CODE"})
    last = fake.calls[-1]["messages"][-1]["content"]
    assert "MY-CURRENT-CODE" in last and "[3, 1]" in last and "wrong_answer" in last


def test_followup_history_and_stored_messages(env):
    c, fake, ids, _ = env
    sid = ids["session"]
    c.post(f"/api/sessions/{sid}/help/next", json={"code": "v1"})
    r = c.post(f"/api/sessions/{sid}/help/ask", json={"question": "Why sort?", "code": "v2"})
    msgs = r.json()["messages"]
    assert [x["role"] for x in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[2]["content"] == "Why sort?"  # stored without the auto context block
    sent = fake.calls[-1]["messages"]
    assert [x["role"] for x in sent] == ["user", "assistant", "user"]
    assert "v1" not in sent[0]["content"] and "v2" in sent[-1]["content"]  # code only in latest turn


def test_llm_failure_rolls_back_level(env):
    c, fake, ids, _ = env

    def boom(*a, **k):
        raise llm.LLMUnavailable("No Claude API credentials found.")

    fake.chat = boom
    r = c.post(f"/api/sessions/{ids['session']}/help/next", json={"code": ""})
    assert r.status_code == 503 and "credentials" in r.json()["detail"]["message"]
    h = c.get(f"/api/sessions/{ids['session']}/help").json()
    assert h["level"] == 0 and h["messages"] == []


def test_no_help_on_finished_session(env):
    c, fake, ids, Session = env
    with Session() as db:
        db.get(m.WorkSession, ids["session"]).status = "solved"
        db.commit()
    assert c.post(f"/api/sessions/{ids['session']}/help/next", json={"code": ""}).status_code == 409


def test_status_never_leaks_key(env, monkeypatch):
    c, *_ = env
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-SECRET")
    body = c.get("/api/llm/status").text
    assert "SECRET" not in body and '"key_configured":true' in body


def test_rate_limiter():
    rl = RateLimiter(per_minute=2)
    rl.check()
    rl.check()
    with pytest.raises(LLMRateLimited):
        rl.check()


def test_anthropic_provider_without_credentials(monkeypatch):
    """With no key and no profile, the error tells the user what to do."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    try:
        p = llm.AnthropicProvider("claude-sonnet-5-5", None, max_retries=0)
    except llm.LLMUnavailable as e:
        assert "ANTHROPIC_API_KEY" in str(e)
    else:  # the SDK may defer the check to the first request (or find an ant profile)
        assert p.model == "claude-sonnet-5-5"


# ------------------------------------------------------------------ tutor chat


def test_tutor_never_given_hints_or_solution_mid_attempt(env):
    c, fake, ids, Session = env
    sid = ids["session"]
    r = c.post(f"/api/sessions/{sid}/chat", json={"message": "What does IndexError mean?", "code": "xs[9]"})
    assert r.status_code == 200
    body = r.json()
    assert body["open_mode"] is False
    assert [x["role"] for x in body["messages"]] == ["user", "assistant"]
    system = system_of(fake.calls[-1])
    assert "REFERENCE-MARKER" not in system
    assert not any(h in system for h in HINTS.values())
    assert "must NOT reveal" in system and "Sort the list." in system
    assert "xs[9]" in fake.calls[-1]["messages"][-1]["content"]  # sees current code
    with Session() as db:
        assert db.get(m.WorkSession, sid).max_help_level == 0  # chat never counts as help


def test_tutor_and_help_threads_are_separate(env):
    c, fake, ids, _ = env
    sid = ids["session"]
    c.post(f"/api/sessions/{sid}/chat", json={"message": "hi", "code": ""})
    c.post(f"/api/sessions/{sid}/help/next", json={"code": ""})
    # The help request's history must not contain the tutor chat.
    help_msgs = fake.calls[-1]["messages"]
    assert len(help_msgs) == 1 and "hi" not in help_msgs[0]["content"].split("---")[0]
    assert len(c.get(f"/api/sessions/{sid}/chat").json()["messages"]) == 2
    assert len(c.get(f"/api/sessions/{sid}/help").json()["messages"]) == 2
    assert c.get(f"/api/sessions/{sid}/help").json()["level"] == 1


def test_tutor_open_mode_after_attempt_finished(env):
    c, fake, ids, Session = env
    sid = ids["session"]
    with Session() as db:
        db.get(m.WorkSession, sid).status = "solved"
        db.commit()
    r = c.post(f"/api/sessions/{sid}/chat", json={"message": "Show me other ways", "code": ""})
    assert r.status_code == 200 and r.json()["open_mode"] is True
    assert "REFERENCE-MARKER" in system_of(fake.calls[-1])


def test_tutor_validation_and_failure(env):
    c, fake, ids, _ = env
    sid = ids["session"]
    assert c.post(f"/api/sessions/{sid}/chat", json={"message": "", "code": ""}).status_code == 422
    assert c.post(f"/api/sessions/{sid}/chat", json={"message": "   ", "code": ""}).status_code == 422
    assert c.post("/api/sessions/99999/chat", json={"message": "hi", "code": ""}).status_code == 404

    def boom(*a, **k):
        raise llm.LLMRateLimited("Too many AI requests. Try again in 30 s.")

    fake.chat = boom
    r = c.post(f"/api/sessions/{sid}/chat", json={"message": "hi", "code": ""})
    assert r.status_code == 429 and "Too many" in r.json()["detail"]["message"]
    assert c.get(f"/api/sessions/{sid}/chat").json()["messages"] == []  # nothing half-saved
