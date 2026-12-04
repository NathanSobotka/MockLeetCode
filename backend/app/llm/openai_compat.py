"""OpenAI-style chat APIs: OpenAI itself, Google Gemini and services such as OpenRouter or Groq.

Why one class for all of them
-----------------------------
OpenAI's Chat Completions format became the common language of LLM APIs. Google serves
Gemini through an OpenAI-compatible endpoint, and OpenRouter, Groq, Together, DeepSeek etc.
do the same, so the official `openai` SDK pointed at a different `base_url` talks to all of
them. The alternative (one SDK per company) would add dependencies and code paths that
all do the same thing.

Structured output (the part that differs between services)
----------------------------------------------------------
Code review and LLD grading need JSON in an exact shape. Three layers keep that reliable:
1. Native mode: `response_format={"type": "json_schema", ...}` asks the service to force the
   shape. OpenAI honours `strict: true` (our schemas already meet its rules: every property
   required, additionalProperties false). Other services get `strict: false`, because some
   reject the flag or only support part of JSON Schema.
2. If a service rejects `response_format` (HTTP 400 mentioning it), this provider remembers
   that and switches to prompt mode: the schema goes into the system prompt instead.
3. Whatever came back is parsed and checked against the schema here (`validate`). On a
   failure the model gets ONE retry, told exactly what was wrong. Free and smaller models
   need this; big hosted ones rarely do.
"""
from __future__ import annotations

import json
import re
from typing import Any

from app.llm.errors import LLMError, LLMRateLimited, LLMUnavailable

# How long one request may take before we give up (a long code review is ~30-60 s).
TIMEOUT_S = 120


class OpenAICompatProvider:
    def __init__(self, label: str, model: str, api_key: str, base_url: str | None,
                 strict_schema: bool, key_env: str, max_retries: int = 2, http_client: Any = None):
        import openai

        self._openai = openai
        self.label = label        # shown in error messages ("Gemini rejected the API key")
        self.model = model
        self.key_env = key_env    # the .env name to point the user at
        self.strict_schema = strict_schema
        self.native_schema = True  # flips to False if the service rejects response_format
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=TIMEOUT_S,
                                    max_retries=max_retries, http_client=http_client)

    # ------------------------------------------------------------ the two methods

    def chat(self, system: str, messages: list[dict], effort: str = "low") -> str:
        # `effort` has no portable equivalent (reasoning_effort is rejected by non-reasoning
        # models), so it is ignored here: the service's default is used.
        text = self._complete(system, messages)
        if not text:
            raise LLMError(f"{self.label} returned an empty answer. Try again.")
        return text

    def json(self, system: str, messages: list[dict], schema: dict, effort: str = "medium") -> dict:
        msgs = list(messages)
        problem = ""
        for attempt in range(2):
            text = self._complete_json(system, msgs, schema)
            try:
                data = json.loads(_strip_fences(text))
            except json.JSONDecodeError:
                problem = "Your reply was not valid JSON."
            else:
                errors = validate(data, schema)
                if not errors:
                    return data
                problem = "Your JSON did not match the schema: " + "; ".join(errors[:8])
            if attempt == 0:
                # One retry: show the model its own answer and what was wrong with it.
                msgs = msgs + [
                    {"role": "assistant", "content": text},
                    {"role": "user", "content": f"{problem} Reply again with ONLY the corrected JSON object."},
                ]
        raise LLMError(f"{self.label} returned malformed output twice ({problem}). Try again or pick a stronger model.")

    # ------------------------------------------------------------ helpers

    def list_models(self) -> list[str]:
        try:
            ids = [m.id for m in self.client.models.list()]
        except self._openai.OpenAIError as e:
            raise self._map(e) from e
        # Gemini's compatible endpoint names models "models/gemini-..."; the chat call takes
        # the bare name too, which is what people type.
        return sorted({i.removeprefix("models/") for i in ids})

    def _complete_json(self, system: str, messages: list[dict], schema: dict) -> str:
        if self.native_schema:
            fmt = {"type": "json_schema",
                   "json_schema": {"name": "answer", "schema": schema, "strict": self.strict_schema}}
            try:
                return self._complete(system, messages, response_format=fmt)
            except LLMError as e:
                if not getattr(e, "format_rejected", False):
                    raise
                self.native_schema = False  # remember for later calls; fall through to prompt mode
        prompt = (f"{system}\n\nReply with ONLY a JSON object (no prose, no code fences) that matches this "
                  f"JSON Schema exactly:\n{json.dumps(schema)}")
        return self._complete(prompt, messages)

    def _complete(self, system: str, messages: list[dict], **extra) -> str:
        o = self._openai
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, *messages],
                **extra,
            )
        except o.OpenAIError as e:
            raise self._map(e, uses_format="response_format" in extra) from e
        if not resp.choices:
            raise LLMError(f"{self.label} returned no answer. Try again.")
        choice = resp.choices[0]
        if choice.finish_reason == "length":
            raise LLMError("The AI's answer was cut off. Try again.")
        if choice.finish_reason == "content_filter":
            raise LLMError(f"{self.label} declined this request. Try rephrasing your question.")
        return (choice.message.content or "").strip()

    def _map(self, e: Exception, uses_format: bool = False) -> LLMError:
        """Turn SDK exceptions into the app's three friendly error types."""
        o, who = self._openai, self.label
        if isinstance(e, o.AuthenticationError):
            return LLMUnavailable(f"{who} rejected the API key. Check {self.key_env} in .env and restart the backend.")
        if isinstance(e, o.PermissionDeniedError):
            return LLMUnavailable(f"This {who} API key isn't allowed to use model '{self.model}'.")
        if isinstance(e, o.NotFoundError):
            return LLMUnavailable(f"{who} has no model '{self.model}'. Pick another model in Settings.")
        if isinstance(e, o.RateLimitError):
            msg = str(getattr(e, "message", e)).lower()
            if "quota" in msg or "billing" in msg or "credit" in msg:
                return LLMUnavailable(f"Your {who} account is out of quota or credits.")
            return LLMRateLimited(f"{who}'s rate limit was hit (free tiers allow only a few requests per minute). "
                                  "Wait a minute and try again.")
        if isinstance(e, o.BadRequestError):
            msg = str(getattr(e, "message", e))
            low = msg.lower()
            if "api key" in low or "api_key" in low:  # Gemini reports a bad key as HTTP 400
                return LLMUnavailable(f"{who} rejected the API key. Check {self.key_env} in .env and restart the backend.")
            err = LLMError(f"{who} rejected the request: {msg[:300]}")
            if uses_format and ("response_format" in low or "json_schema" in low or "schema" in low):
                err.format_rejected = True  # type: ignore[attr-defined]
            return err
        if isinstance(e, o.APITimeoutError):
            return LLMError(f"{who} took too long to answer. Try again.")
        if isinstance(e, o.APIConnectionError):
            return LLMError(f"Couldn't reach {who}. Check your internet connection (and the base URL, if you set one).")
        if isinstance(e, o.APIStatusError):
            return LLMError(f"{who} API error ({e.status_code}). Try again shortly.")
        return LLMError(f"{who} error: {e}")


def _strip_fences(text: str) -> str:
    """Models in prompt mode sometimes wrap JSON in ```json ... ``` despite being asked not to."""
    m = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.S)
    return m.group(1) if m else text


# ------------------------------------------------------------------ schema check

_TYPES: dict[str, tuple[type, ...]] = {
    "object": (dict,), "array": (list,), "string": (str,), "boolean": (bool,),
    "integer": (int,), "number": (int, float), "null": (type(None),),
}


def validate(value: Any, schema: dict, path: str = "$") -> list[str]:
    """Check `value` against the JSON Schema subset our schemas use.

    Supported: type, properties, required, additionalProperties: false, items, enum.
    Returns readable error strings (empty list = valid). A full JSON Schema library would
    be another dependency for features we never use.
    """
    errs: list[str] = []
    kind = schema.get("type")
    if kind:
        ok = isinstance(value, _TYPES.get(kind, (object,)))
        if kind in ("integer", "number") and isinstance(value, bool):
            ok = False  # in Python, True is an int; in JSON it isn't a number
        if not ok:
            return [f"{path} should be {kind}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path} must be one of {schema['enum']}")
    if kind == "object":
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errs.append(f"{path}.{key} is missing")
        if schema.get("additionalProperties") is False:
            errs += [f"{path}.{k} is not allowed" for k in value if k not in props]
        for k, sub in props.items():
            if k in value:
                errs += validate(value[k], sub, f"{path}.{k}")
    if kind == "array" and "items" in schema:
        for i, item in enumerate(value):
            errs += validate(item, schema["items"], f"{path}[{i}]")
    return errs
