"""The only place the app talks to an LLM.

Everything else calls `get_provider()` and uses two methods:
  json(system, messages, schema)  -> dict   (structured output, schema-enforced)
  chat(system, messages)          -> str    (plain coaching text)

Which company's API answers is chosen per call by `current_choice()`:
  1. the provider + model picked on the Settings page (stored in the settings row), else
  2. LLM_PROVIDER / LLM_MODEL from .env, else Claude.
API keys are read ONLY from .env (Settings never stores or returns them).

Tests replace the provider with FakeProvider (see set_provider), so no test
ever needs a key or spends money. LLM_PROVIDER=fake gives the offline fake (e2e tests).
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Protocol

from app.config import get_settings


from app.llm.errors import LLMError, LLMRateLimited, LLMUnavailable  # noqa: F401  (re-exported)


class LLMProvider(Protocol):
    model: str

    def json(self, system: str, messages: list[dict], schema: dict, effort: str = "medium") -> dict: ...

    def chat(self, system: str, messages: list[dict], effort: str = "low") -> str: ...


_lock = threading.Lock()

# ------------------------------------------------------------------ rate limit


class RateLimiter:
    """Sliding-window cap on LLM calls (protects your bill from a stuck button)."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._calls: deque[float] = deque()
        self._lock = threading.Lock()

    def check(self) -> None:
        now = time.monotonic()
        with self._lock:
            while self._calls and now - self._calls[0] > 60:
                self._calls.popleft()
            if len(self._calls) >= self.per_minute:
                wait = int(60 - (now - self._calls[0])) + 1
                raise LLMRateLimited(f"Too many AI requests. Try again in {wait} s.")
            self._calls.append(now)


# ------------------------------------------------------------------ Anthropic


FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicProvider:
    """Claude via the official SDK.

    - Credentials: ANTHROPIC_API_KEY from .env if set; otherwise the SDK's own
      lookup (an environment variable or an `ant auth login` profile).
    - fallbacks="default": if a safety classifier declines, the API retries on
      Anthropic's recommended fallback model inside the same call.
    - Thinking is left at the model default (adaptive); effort sets how hard it thinks.
    """

    def __init__(self, model: str, api_key: str | None, max_retries: int = 2):
        import anthropic

        self._anthropic = anthropic
        self.model = model
        try:
            self.client = anthropic.Anthropic(api_key=api_key, max_retries=max_retries) if api_key \
                else anthropic.Anthropic(max_retries=max_retries)
        except anthropic.AnthropicError as e:
            raise LLMUnavailable(
                "No Claude API credentials found. Set ANTHROPIC_API_KEY in the repo-root .env and restart the backend."
            ) from e

    def _create(self, **kw) -> Any:
        a = self._anthropic
        try:
            resp = self.client.beta.messages.create(
                model=self.model,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                **kw,
            )
        except a.AuthenticationError as e:
            raise LLMUnavailable("Claude rejected the API key. Check ANTHROPIC_API_KEY in .env.") from e
        except a.PermissionDeniedError as e:
            raise LLMUnavailable("This API key isn't allowed to use that model.") from e
        except a.NotFoundError as e:
            raise LLMUnavailable(f"Model '{self.model}' not found. Check LLM_MODEL in .env.") from e
        except a.RateLimitError as e:
            raise LLMRateLimited("Claude's rate limit was hit. Wait a minute and try again.") from e
        except a.BadRequestError as e:
            msg = str(getattr(e, "message", e))
            if "credit balance" in msg.lower():
                raise LLMUnavailable("Your Anthropic account has no API credits left (Console → Billing).") from e
            raise LLMError(f"Claude rejected the request: {msg}") from e
        except a.APIStatusError as e:
            raise LLMError(f"Claude API error ({e.status_code}). Try again shortly.") from e
        except a.APIConnectionError as e:
            raise LLMError("Couldn't reach the Claude API. Check your internet connection.") from e
        if resp.stop_reason == "refusal":
            raise LLMError("Claude declined this request. Try rephrasing your question.")
        if resp.stop_reason == "max_tokens":
            raise LLMError("The AI's answer was cut off. Try again.")
        return resp

    def list_models(self) -> list[str]:
        a = self._anthropic
        try:
            return sorted(m.id for m in self.client.models.list())
        except a.AuthenticationError as e:
            raise LLMUnavailable("Claude rejected the API key. Check ANTHROPIC_API_KEY in .env.") from e
        except a.APIError as e:
            raise LLMError("Couldn't list Claude models. Try again shortly.") from e

    @staticmethod
    def _text(resp: Any) -> str:
        return "".join(b.text for b in resp.content if b.type == "text").strip()

    def json(self, system: str, messages: list[dict], schema: dict, effort: str = "medium") -> dict:
        resp = self._create(
            max_tokens=16000,
            system=system,
            messages=messages,
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        )
        try:
            return json.loads(self._text(resp))
        except json.JSONDecodeError as e:
            raise LLMError("The AI returned malformed output. Try again.") from e

    def chat(self, system: str, messages: list[dict], effort: str = "low") -> str:
        resp = self._create(
            max_tokens=8000,
            system=system,
            messages=messages,
            output_config={"effort": effort},
        )
        text = self._text(resp)
        if not text:
            raise LLMError("The AI returned an empty answer. Try again.")
        return text


# ------------------------------------------------------------------ fake (tests)


class FakeProvider:
    """Records calls and returns canned answers. Used only by tests."""

    model = "fake-model"

    def __init__(self, json_reply: dict | None = None, chat_reply: str = "What do you notice about the input?"):
        self.json_reply = json_reply or {}
        self.chat_reply = chat_reply
        self.calls: list[dict] = []

    def json(self, system, messages, schema, effort="medium"):
        self.calls.append({"kind": "json", "system": system, "messages": messages, "schema": schema})
        return self.json_reply

    def chat(self, system, messages, effort="low"):
        self.calls.append({"kind": "chat", "system": system, "messages": messages})
        return self.chat_reply


class OfflineFakeProvider:
    """No-network stand-in for end-to-end tests (LLM_PROVIDER=fake).

    json() builds the smallest valid answer for whatever schema it is given, so every
    structured feature (code review, LLD grading) works without knowing their shapes:
    strings say they are fake, arrays get one item, string enums take the first value and
    integer enums the middle one (an LLD rubric score of 2/4 -> 50%). chat() echoes the
    last user message so a test can see its own text came back.
    """

    model = "offline-fake"

    def json(self, system, messages, schema, effort="medium"):
        return _fake_from_schema(schema, "answer")

    def chat(self, system, messages, effort="low"):
        last = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
        if isinstance(last, list):  # content blocks
            last = " ".join(b.get("text", "") for b in last if isinstance(b, dict))
        snippet = " ".join(str(last).split())[:80]
        return f"(Offline fake AI) You said: \"{snippet}\". What would you try next?"


def _fake_from_schema(schema: dict, name: str) -> Any:
    if "enum" in schema:
        values = schema["enum"]
        return values[len(values) // 2] if schema.get("type") == "integer" else values[0]
    kind = schema.get("type")
    if kind == "object":
        props = schema.get("properties", {})
        return {k: _fake_from_schema(v, k) for k, v in props.items()}
    if kind == "array":
        return [_fake_from_schema(schema.get("items", {"type": "string"}), name)]
    if kind == "boolean":
        return False
    if kind in ("integer", "number"):
        return schema.get("minimum", 0)
    return f"Fake {name.replace('_', ' ')} (offline test mode)."


# ------------------------------------------------------------------ registry


@dataclass(frozen=True)
class ProviderInfo:
    key: str                  # value of LLM_PROVIDER / the settings row
    label: str                # shown in the UI and in error messages
    key_env: str              # the .env variable holding its API key
    key_url: str              # where to create a key
    default_model: str | None  # used when no model is picked; None = must pick one
    base_url: str | None = None  # None = the SDK default (or from .env, see below)
    free_tier: bool = False


PROVIDERS: dict[str, ProviderInfo] = {p.key: p for p in [
    ProviderInfo("anthropic", "Claude (Anthropic)", "ANTHROPIC_API_KEY",
                 "https://platform.claude.com/settings/keys", "claude-sonnet-5-5"),
    ProviderInfo("openai", "OpenAI", "OPENAI_API_KEY",
                 "https://platform.openai.com/api-keys", None),
    # Google's OpenAI-compatible endpoint (aistudio.google.com/docs/openai).
    ProviderInfo("gemini", "Google Gemini", "GEMINI_API_KEY",
                 "https://aistudio.google.com/apikey", "gemini-3.8-flash",
                 base_url="https://generativelanguage.googleapis.com/v1beta/openai/", free_tier=True),
    # Any service speaking OpenAI's API: OpenRouter, Groq, Together, DeepSeek, ... The base
    # URL comes from OPENAI_COMPATIBLE_BASE_URL.
    ProviderInfo("openai_compatible", "OpenAI-compatible service", "OPENAI_COMPATIBLE_API_KEY",
                 "", None, free_tier=True),
]}


def _key_for(s: Any, provider: str) -> str | None:
    return {
        "anthropic": s.anthropic_api_key, "openai": s.openai_api_key, "gemini": s.gemini_api_key,
        "openai_compatible": s.openai_compatible_api_key,
    }.get(provider) or None


def is_configured(provider: str) -> bool:
    s = get_settings()
    if provider == "fake":
        return True
    if provider == "openai_compatible":
        return bool(s.openai_compatible_api_key and s.openai_compatible_base_url)
    return bool(_key_for(s, provider))


# The Settings page choice, mirrored from the settings row (see load_choice / set_choice).
# Kept in memory so get_provider() needs no database session.
_choice: tuple[str | None, str | None] = (None, None)


def set_choice(provider: str | None, model: str | None) -> None:
    global _choice
    with _lock:
        _choice = (provider or None, (model or "").strip() or None)


def load_choice(db: Any) -> None:
    """Read the saved choice at start-up. A missing row/columns just means "use .env"."""
    from app.db import models as m

    try:
        row = db.get(m.Settings, 1)
    except Exception:  # noqa: BLE001  (old schema before the migration ran)
        return
    if row is not None:
        set_choice(row.llm_provider, row.llm_model)


def current_choice() -> tuple[str, str | None]:
    """(provider, model) actually in use. The model is None when it still has to be picked."""
    s = get_settings()
    picked, picked_model = _choice
    if s.llm_provider == "fake":  # test mode beats any saved choice
        return "fake", OfflineFakeProvider.model
    provider = picked if picked in PROVIDERS else s.llm_provider
    if picked_model and provider == picked:
        return provider, picked_model
    if s.llm_model and provider == s.llm_provider:
        return provider, s.llm_model
    return provider, PROVIDERS[provider].default_model


def build_provider(provider: str, model: str | None) -> LLMProvider:
    """A fresh client for one provider. Raises LLMUnavailable with setup advice if it can't."""
    s = get_settings()
    if provider == "fake":
        return OfflineFakeProvider()
    info = PROVIDERS.get(provider)
    if info is None:
        raise LLMUnavailable(f"Unknown AI provider '{provider}'.")
    if not model:
        raise LLMUnavailable(f"Pick a model for {info.label} on the Settings page (or set LLM_MODEL in .env).")
    if provider == "anthropic":
        return AnthropicProvider(model, s.anthropic_api_key)
    key = _key_for(s, provider)
    if not key:
        raise LLMUnavailable(f"No {info.label} API key. Set {info.key_env} in the repo-root .env and restart the backend.")
    base = info.base_url
    if provider == "openai_compatible":
        base = s.openai_compatible_base_url
        if not base:
            raise LLMUnavailable("Set OPENAI_COMPATIBLE_BASE_URL in .env (the service's API URL) and restart the backend.")
    from app.llm.openai_compat import OpenAICompatProvider

    return OpenAICompatProvider(info.label, model, key, base, strict_schema=(provider == "openai"),
                                key_env=info.key_env)


# ------------------------------------------------------------------ access

_override: LLMProvider | None = None   # set by tests
_cached: tuple[tuple[str, str | None], LLMProvider] | None = None
_limiter: RateLimiter | None = None


def set_provider(p: LLMProvider | None) -> None:
    """Override the provider (tests) or reset it (None) so .env is re-read."""
    global _override, _cached, _limiter
    with _lock:
        _override = p
        _cached = None
        _limiter = None


def get_provider() -> LLMProvider:
    """The provider in use, with the per-minute rate limit applied to each fetch.

    The client is cached and rebuilt only when the chosen provider/model changes.
    """
    global _cached, _limiter
    s = get_settings()
    choice = current_choice()
    with _lock:
        if _limiter is None:
            _limiter = RateLimiter(s.llm_calls_per_minute)
        limiter = _limiter
        provider = _override
        if provider is None:
            if _cached is None or _cached[0] != choice:
                _cached = (choice, build_provider(*choice))
            provider = _cached[1]
    limiter.check()
    return provider


def llm_status() -> dict:
    """For the UI: which AI is in use and which providers have a key. Never returns a key."""
    provider, model = current_choice()
    return {
        "provider": provider,
        "model": model,
        "key_configured": is_configured(provider) and bool(model),
        "providers": [
            {"key": i.key, "label": i.label, "configured": is_configured(i.key), "key_env": i.key_env,
             "key_url": i.key_url, "default_model": i.default_model, "free_tier": i.free_tier}
            for i in PROVIDERS.values()
        ],
        "test_mode": provider == "fake",
    }
