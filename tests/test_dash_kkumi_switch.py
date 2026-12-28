"""주인 12/26 밤 '오늘 밤 아이패드로 하루치 v20 시험' — 에디터 길(kkumi_api)을 대시보드 로그인만으로 켜고 끄는 화면 (app.js 안 고침).

GET /dashboard/api/kkumi_api = 상태 + 단추 · POST on=1|0 → kv kkumi_api · 바꾸면 책갈피 지문이 바뀌어 '꾸미기 새 판 — 다시 깔아 주세요'(is_new) ·
하루치 한 번에 책갈피가 에디터 길 판(v20)·두 번 누름 판(v19)으로 · 로그인 없거나 다른 사이트 폼이면 안 바뀜.
주인 12/27 01:3x "클릭 안하고 한번에 버튼 되게": 기본은 켜짐(v20) · 끄기 = 예전 두 번 누름 길."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlencode

import pytest

from dash_helpers import get_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import autopub, kkumi


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    settings.secrets.public_domain = "bot.example.com"
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _form(h: dict[str, str], on: str) -> tuple[dict[str, str], bytes]:
    raw = urlencode({"on": on}).encode()
    return {**h, "content-type": "application/x-www-form-urlencoded", "content-length": str(len(raw))}, raw


async def test_owner_turns_the_editor_path_on_and_off_from_safari(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KKUMI_API", raising=False)
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.7"}
    assert (await bot.web.dispatch("GET", kkumi.SWITCH_PATH, anon))[0] == 401
    h, raw = _form(anon, "0")
    assert (await bot.web.dispatch("POST", kkumi.SWITCH_PATH, h, raw))[0] == 401 and kkumi.api_on(bot.db)

    s = session_headers(bot, csrf=False)  # 사파리 폼 — X-Dash-Token 없음
    r = await bot.web.dispatch("GET", kkumi.SWITCH_PATH, s)
    assert r[0] == 200 and "켜짐" in r[1] and "기본" in r[1] and "name='on' value='0'" in r[1] and f"action='{kkumi.SWITCH_PATH}'" in r[1]
    kkumi.ack(bot.db, kkumi.ver(True))  # 주인이 기본(에디터 길) 판을 설치해 둔 상태
    assert not kkumi.is_new(bot.db)
    st, v1, _ = await get_json(bot, "/dashboard/api/autopub?only=1", session_headers(bot))
    assert st == 200 and v1["version"] == autopub.version() == 25 and "appendComponentsCommand" in unquote(v1["code"])

    # 다른 사이트에서 보낸 폼 · 이상한 값은 안 바뀜
    h, raw = _form({**s, "sec-fetch-site": "cross-site"}, "0")
    assert (await bot.web.dispatch("POST", kkumi.SWITCH_PATH, h, raw))[0] == 403 and kkumi.api_on(bot.db)
    h, raw = _form(s, "yes")
    assert (await bot.web.dispatch("POST", kkumi.SWITCH_PATH, h, raw))[0] == 400 and kkumi.api_on(bot.db)

    # 끄기 → 예전 두 번 누름 판(v19) · '다시 깔아 주세요'
    h, raw = _form(s, "0")
    r = await bot.web.dispatch("POST", kkumi.SWITCH_PATH, h, raw)
    assert r[0] == 200 and "꺼짐" in r[1] and "두 번 누름" in r[1] and "다시 설치" in r[1] and "v19" in r[1] and "value='1'" in r[1]
    assert bot.db.kv_get(kkumi.KV_API) == "0" and not kkumi.api_on(bot.db) and kkumi.is_new(bot.db)
    st, v0, _ = await get_json(bot, "/dashboard/api/autopub?only=1", session_headers(bot))
    assert st == 200 and v0["version"] == 19 and "appendComponentsCommand" not in unquote(v0["code"]) and v0["code"] != v1["code"]

    # 다시 켜기 → 기본 판 그대로 (설치해 둔 지문과 같아 '새 판' 줄도 사라짐)
    h, raw = _form(s, "1")
    r = await bot.web.dispatch("POST", kkumi.SWITCH_PATH, h, raw)
    assert r[0] == 200 and "켜짐" in r[1] and bot.db.kv_get(kkumi.KV_API) == "1" and kkumi.api_on(bot.db) and not kkumi.is_new(bot.db)
    st, v2, _ = await get_json(bot, "/dashboard/api/autopub?only=1", session_headers(bot))
    assert v2["code"] == v1["code"] and v2["version"] == 25
