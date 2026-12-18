"""주인 12/18 10:50 '구글 크레딧(돈) 쓰는 작업 모든 세션 중지 · Claude 등으로 대체' — 딜봇의 Gemini 길을 모두 막음."""
from __future__ import annotations

from dealbot import api_credit


def test_google_paid_off_by_default_and_gemini_tasks_go_to_claude_api(monkeypatch) -> None:
    monkeypatch.setenv(api_credit.GEMINI_KEY_ENV, "x")
    monkeypatch.setenv(api_credit.TASKS_ENV, "nl:gemini")
    assert api_credit.GOOGLE_PAID_OFF is True
    assert api_credit.gemini_key() is None
    assert api_credit.provider("nl") == "api" and api_credit.provider("reel_kw") == "api"
