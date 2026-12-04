"""Phase 8: OpenAI-style providers (OpenAI, Gemini, OpenRouter/Groq...) and provider choice.

The real `openai` SDK runs against httpx.MockTransport, so request shapes (URL, auth header,
response_format) are checked exactly as they would go over the wire, with no network.
"""
import json

import httpx
import pytest

from app.config import get_settings
from app.llm import provider as prov
from app.llm.errors import LLMError, LLMRateLimited, LLMUnavailable
from app.llm.openai_compat import OpenAICompatProvider, validate
from app.services.coach import REVIEW_SCHEMA

SCHEMA = {
    "type": "object",
    "properties": {"score": {"type": "integer", "enum": [0, 1, 2]}, "tips": {"type": "array", "items": {"type": "string"}}},
    "required": ["score", "tips"],
    "additionalProperties": False,
}


def completion(content: str, finish: str = "stop") -> dict:
    return {"id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": finish, "message": {"role": "assistant", "content": content}}]}


def make(handler, strict=False, base="https://api.example.test/v1") -> tuple[OpenAICompatProvider, list]:
    seen: list[httpx.Request] = []

    def wrapped(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return handler(req, len(seen))

    client = httpx.Client(transport=httpx.MockTransport(wrapped))
    p = OpenAICompatProvider("TestAI", "m-1", "sk-test", base, strict_schema=strict, key_env="TEST_KEY",
                             max_retries=0, http_client=client)
    return p, seen


def body(req: httpx.Request) -> dict:
    return json.loads(req.content)


def test_chat_sends_system_first_bearer_key_and_base_url():
    p, seen = make(lambda r, n: httpx.Response(200, json=completion("Try a hash map.")))
    assert p.chat("be brief", [{"role": "user", "content": "hi"}]) == "Try a hash map."
    req = seen[0]
    assert str(req.url) == "https://api.example.test/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-test"
    b = body(req)
    assert b["model"] == "m-1"
    assert b["messages"] == [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hi"}]
    assert "response_format" not in b


def test_json_uses_native_schema_mode_with_strict_flag():
    p, seen = make(lambda r, n: httpx.Response(200, json=completion('{"score": 2, "tips": ["a"]}')), strict=True)
    assert p.json("grade", [{"role": "user", "content": "x"}], SCHEMA) == {"score": 2, "tips": ["a"]}
    rf = body(seen[0])["response_format"]
    assert rf == {"type": "json_schema", "json_schema": {"name": "answer", "schema": SCHEMA, "strict": True}}


def test_json_retries_once_with_the_error_then_succeeds():
    replies = ['{"score": 7, "tips": []}', '```json\n{"score": 1, "tips": []}\n```']
    p, seen = make(lambda r, n: httpx.Response(200, json=completion(replies[n - 1])))
    assert p.json("grade", [{"role": "user", "content": "x"}], SCHEMA) == {"score": 1, "tips": []}
    retry = body(seen[1])["messages"]
    assert retry[-2] == {"role": "assistant", "content": replies[0]}
    assert "$.score must be one of [0, 1, 2]" in retry[-1]["content"]


def test_json_gives_up_after_two_bad_answers():
    p, seen = make(lambda r, n: httpx.Response(200, json=completion("not json")))
    with pytest.raises(LLMError, match="malformed output twice"):
        p.json("grade", [], SCHEMA)
    assert len(seen) == 2


def test_falls_back_to_prompt_mode_when_service_rejects_response_format():
    def handler(req, n):
        if "response_format" in body(req):
            return httpx.Response(400, json={"error": {"message": "response_format json_schema is not supported"}})
        return httpx.Response(200, json=completion('{"score": 0, "tips": ["x"]}'))

    p, seen = make(handler)
    assert p.json("grade", [], SCHEMA) == {"score": 0, "tips": ["x"]}
    assert "JSON Schema" in body(seen[1])["messages"][0]["content"]
    assert p.native_schema is False
    p.json("grade", [], SCHEMA)  # later calls skip the doomed native attempt
    assert len(seen) == 3


@pytest.mark.parametrize("status,payload,err,text", [
    (401, {"error": {"message": "bad key"}}, LLMUnavailable, "rejected the API key. Check TEST_KEY"),
    (400, {"error": {"message": "API key not valid. Please pass a valid API key."}}, LLMUnavailable, "TEST_KEY"),
    (404, {"error": {"message": "no such model"}}, LLMUnavailable, "has no model 'm-1'"),
    (429, {"error": {"message": "Rate limit reached"}}, LLMRateLimited, "rate limit"),
    (429, {"error": {"message": "You exceeded your current quota"}}, LLMUnavailable, "out of quota"),
    (500, {"error": {"message": "boom"}}, LLMError, r"API error \(500\)"),
])
def test_errors_become_friendly_messages(status, payload, err, text):
    p, _ = make(lambda r, n: httpx.Response(status, json=payload))
    with pytest.raises(err, match=text) as ei:
        p.chat("s", [{"role": "user", "content": "x"}])
    assert type(ei.value) is err


def test_cut_off_answer_is_an_error():
    p, _ = make(lambda r, n: httpx.Response(200, json=completion("half", finish="length")))
    with pytest.raises(LLMError, match="cut off"):
        p.chat("s", [])


def test_list_models_strips_gemini_prefix():
    data = {"object": "list", "data": [{"id": "models/gemini-x", "object": "model", "created": 0, "owned_by": "g"},
                                       {"id": "gpt-y", "object": "model", "created": 0, "owned_by": "o"}]}
    p, seen = make(lambda r, n: httpx.Response(200, json=data))
    assert p.list_models() == ["gemini-x", "gpt-y"]
    assert seen[0].url.path == "/v1/models"


def test_validate_checks_the_review_schema():
    good = prov.OfflineFakeProvider().json("s", [], REVIEW_SCHEMA)
    assert validate(good, REVIEW_SCHEMA) == []
    bad = {**good, "extra": 1, "strengths": "x"}
    del bad["summary"]
    errs = validate(bad, REVIEW_SCHEMA)
    assert "$.summary is missing" in errs and "$.extra is not allowed" in errs
    assert "$.strengths should be array, got str" in errs
    assert validate(True, {"type": "integer"}) == ["$ should be integer, got bool"]


# ------------------------------------------------------------------ choosing a provider


@pytest.fixture
def env(monkeypatch):
    def set_env(**kw):
        for k in ["LLM_PROVIDER", "LLM_MODEL", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY",
                  "OPENAI_COMPATIBLE_API_KEY", "OPENAI_COMPATIBLE_BASE_URL"]:
            monkeypatch.setenv(k, "")
        for k, v in kw.items():
            monkeypatch.setenv(k, v)
        get_settings.cache_clear()
    yield set_env
    get_settings.cache_clear()
    prov.set_choice(None, None)
    prov.set_provider(None)


def test_env_provider_with_default_model(env):
    env(LLM_PROVIDER="gemini", GEMINI_API_KEY="g-key")
    assert prov.current_choice() == ("gemini", "gemini-3.8-flash")
    p = prov.build_provider(*prov.current_choice())
    assert isinstance(p, OpenAICompatProvider)
    assert str(p.client.base_url) == "https://generativelanguage.googleapis.com/v1beta/openai/"
    assert p.strict_schema is False


def test_settings_choice_beats_env_and_env_model_only_applies_to_env_provider(env):
    env(LLM_PROVIDER="anthropic", LLM_MODEL="claude-haiku-5-5", OPENAI_API_KEY="o-key")
    assert prov.current_choice() == ("anthropic", "claude-haiku-5-5")
    prov.set_choice("openai", "gpt-test")
    assert prov.current_choice() == ("openai", "gpt-test")
    prov.set_choice("anthropic", None)
    assert prov.current_choice() == ("anthropic", "claude-haiku-5-5")


def test_fake_mode_beats_a_saved_choice(env):
    env(LLM_PROVIDER="fake")
    prov.set_choice("openai", "gpt-test")
    assert prov.current_choice() == ("fake", "offline-fake")


def test_missing_key_model_or_base_url_explain_what_to_set(env):
    env(LLM_PROVIDER="openai")
    with pytest.raises(LLMUnavailable, match="Pick a model for OpenAI"):
        prov.build_provider("openai", None)
    with pytest.raises(LLMUnavailable, match="Set OPENAI_API_KEY"):
        prov.build_provider("openai", "gpt-test")
    env(LLM_PROVIDER="openai", OPENAI_COMPATIBLE_API_KEY="k")
    with pytest.raises(LLMUnavailable, match="OPENAI_COMPATIBLE_BASE_URL"):
        prov.build_provider("openai_compatible", "some/model")
    assert prov.is_configured("openai_compatible") is False


def test_status_lists_providers_without_any_key(env):
    env(LLM_PROVIDER="gemini", GEMINI_API_KEY="secret-g", OPENAI_API_KEY="secret-o")
    st = prov.llm_status()
    assert "secret" not in json.dumps(st)
    conf = {p["key"]: p["configured"] for p in st["providers"]}
    assert conf == {"anthropic": False, "openai": True, "gemini": True, "openai_compatible": False}
    assert (st["provider"], st["model"], st["key_configured"]) == ("gemini", "gemini-3.8-flash", True)


def test_client_is_rebuilt_when_the_choice_changes(env):
    env(LLM_PROVIDER="openai", OPENAI_API_KEY="o", GEMINI_API_KEY="g")
    prov.set_choice("openai", "gpt-a")
    a = prov.get_provider()
    assert prov.get_provider() is a  # cached
    prov.set_choice("gemini", "gemini-b")
    b = prov.get_provider()
    assert b is not a and b.model == "gemini-b"
