from types import SimpleNamespace

import pytest

from newsroom.ai import get_provider, provider_status_bn
from newsroom.ai.anthropic_provider import AnthropicProvider
from newsroom.ai.base import ProviderError, StoryInput
from newsroom.ai.cost import check_budget, cost_usd
from newsroom.ai.mock import TemplateProvider
from newsroom.config import Settings, load_settings
from newsroom.security import check_password, mask_secret, scrub
from newsroom.telegram import TelegramNotifier

STORY = StoryInput(title="শিরোনাম", summary="তথ্য", category="general", region="west_bengal", language="bn")


def test_defaults_are_safe(tmp_path):
    s = load_settings(env_file=tmp_path / "missing.env")
    assert s.is_test_mode and s.news_source_mode == "sample"
    assert not s.allow_paid_api and not s.paid_ai_allowed and not s.telegram_live


def test_paid_ai_needs_every_switch():
    base = dict(ai_provider="anthropic", anthropic_api_key="sk-test", allow_paid_api=True, app_mode="live")
    assert Settings(**base).paid_ai_allowed
    for off in ({"app_mode": "test"}, {"allow_paid_api": False}, {"anthropic_api_key": ""}, {"ai_provider": "mock"}):
        assert not Settings(**{**base, **off}).paid_ai_allowed


def test_provider_falls_back_to_free_template(db):
    s = Settings(ai_provider="anthropic", anthropic_api_key="sk-test", allow_paid_api=True)  # test mode
    assert isinstance(get_provider(s, db), TemplateProvider)
    assert "বিনামূল্যের" in provider_status_bn(s)


def test_anthropic_provider_refuses_in_test_mode(db):
    s = Settings(ai_provider="anthropic", anthropic_api_key="sk-test")
    with pytest.raises(ProviderError):
        AnthropicProvider(s, db, client=object()).generate(STORY)


class FakeClient:
    def __init__(self, text='{"headline":"h","poster_text":"p","summary":"s","caption_body":"c",'
                            '"hashtags":["#a"],"uncertainty_notes":["n"]}', stop="end_turn"):
        resp = SimpleNamespace(stop_reason=stop, model="claude-opus-5-5",
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=500),
                               content=[SimpleNamespace(type="text", text=text)])
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: self.calls.append(kw) or resp))


def live_settings(**kw):
    return Settings(app_mode="live", ai_provider="anthropic", anthropic_api_key="sk-test", allow_paid_api=True, **kw)


def test_anthropic_provider_records_cost(db):
    client = FakeClient()
    out = AnthropicProvider(live_settings(), db, client=client).generate(STORY, story_id=1)
    assert out.ai_generated and out.headline == "h"
    assert client.calls[0]["output_config"]["format"]["type"] == "json_schema"
    spent, calls = db.ai_spend_since("2000-01-01")
    assert calls == 1 and spent == pytest.approx(cost_usd("claude-opus-5-5", 1000, 500))


def test_budget_blocks_calls(db):
    s = live_settings(ai_daily_budget_usd=0.01)
    db.record_ai_usage("anthropic", "claude-opus-5-5", 0, 0, 0.02)
    assert not check_budget(db, s).allowed
    client = FakeClient()
    with pytest.raises(ProviderError):
        AnthropicProvider(s, db, client=client).generate(STORY)
    assert client.calls == []  # no API call was made


def test_daily_call_limit(db):
    s = live_settings(ai_max_calls_per_day=1)
    db.record_ai_usage("anthropic", "claude-opus-5-5", 1, 1, 0.0)
    assert not check_budget(db, s).allowed


def test_refusal_is_reported(db):
    with pytest.raises(ProviderError):
        AnthropicProvider(live_settings(), db, client=FakeClient(text="", stop="refusal")).generate(STORY)


def test_secret_helpers():
    assert mask_secret("1234567890abcdef").endswith("cdef") and "1234" not in mask_secret("1234567890abcdef")
    assert scrub("https://api.telegram.org/botSECRET123/sendMessage", "SECRET123") == \
        "https://api.telegram.org/bot***/sendMessage"
    assert check_password("abc", "abc") and not check_password("abd", "abc") and check_password("", "")


class FakeHTTP:
    def __init__(self, status=200, body=None, exc=None):
        self.status, self.body, self.exc, self.calls = status, body or {"ok": True}, exc, []

    def post(self, url, **kw):
        self.calls.append((url, kw))
        if self.exc:
            raise self.exc
        return SimpleNamespace(status_code=self.status, json=lambda: self.body,
                               headers={"content-type": "application/json"})


def test_telegram_dry_run_makes_no_request(db):
    http = FakeHTTP()
    res = TelegramNotifier(Settings(), db, session=http).send_message("hi")
    assert res["dry_run"] and http.calls == []
    assert db.telegram_log()[0]["status"] == "dry_run"


def test_telegram_live_send_and_error_never_leaks_token(db):
    s = Settings(telegram_enabled=True, telegram_bot_token="TOKEN123", telegram_chat_id="-100")
    http = FakeHTTP()
    assert TelegramNotifier(s, db, session=http).send_message("hi")["ok"]
    assert http.calls[0][1]["data"]["chat_id"] == "-100"
    bad = FakeHTTP(exc=ConnectionError("failed for https://api.telegram.org/botTOKEN123/sendMessage"))
    res = TelegramNotifier(s, db, session=bad).send_message("hi")
    assert not res["ok"] and "TOKEN123" not in res["error"]
    assert all("TOKEN123" not in row["detail"] for row in db.telegram_log())
