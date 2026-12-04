"""The offline fake LLM used by end-to-end tests (LLM_PROVIDER=fake)."""
from app.llm import provider as prov
from app.services.coach import REVIEW_SCHEMA
from app.services.lld import grading_schema


def test_fake_json_matches_review_schema():
    data = prov.OfflineFakeProvider().json("sys", [], REVIEW_SCHEMA)
    assert set(data) == set(REVIEW_SCHEMA["required"])
    assert data["complexity"]["rating"] == "optimal"  # first string enum value
    assert data["improvements"][0]["area"] == "efficiency"
    assert data["better_approach"]["needed"] is False
    assert data["strengths"] and isinstance(data["strengths"][0], str)


def test_fake_json_grades_every_rubric_category_two_of_four():
    data = prov.OfflineFakeProvider().json("sys", [], grading_schema(["solid", "naming"]))
    assert {k: v["score"] for k, v in data["scores"].items()} == {"solid": 2, "naming": 2}


def test_fake_chat_echoes_last_user_message():
    reply = prov.OfflineFakeProvider().chat("sys", [{"role": "user", "content": "first"}, {"role": "assistant", "content": "x"},
                                                    {"role": "user", "content": "why   does it\nfail?"}])
    assert 'You said: "why does it fail?"' in reply


def test_setting_selects_the_fake_and_status_reports_it(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    get_settings.cache_clear()
    prov.set_provider(None)
    try:
        assert isinstance(prov.get_provider(), prov.OfflineFakeProvider)
        st = prov.llm_status()
        assert (st["provider"], st["model"], st["key_configured"], st["test_mode"]) == ("fake", "offline-fake", True, True)
    finally:
        monkeypatch.delenv("LLM_PROVIDER")
        get_settings.cache_clear()
        prov.set_provider(None)
