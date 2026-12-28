"""주인 12/28 10:12 '이런 알림 자꾸 오던데 이유가 뭐야' — 유튜브 '댓글 고정' 거짓 알림.

로그아웃된 쇼츠 서버엔 유튜브가 댓글을 보여 주지 않아 comment_pin 확인이 모든 영상을 no_comments(미고정)로 읽는다.
→ '24시간 경과 미고정'(pin_overdue)·'자동 확인 실패'(pin_check_failed) 매일 폰 알림과 할 일 카드를 없애고,
  공개 직후 '고정 댓글 눌러 주세요'(pin_comment) 한 번만 남긴다.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from dash_helpers import push_settings
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import uploadplan

TZ = ZoneInfo("Asia/Seoul")


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _row(rid: str, pub: datetime, **extra: object) -> dict:
    r = {"id": rid, "when": pub.isoformat(), "public_at": pub.isoformat(), "platform": "youtube_shorts", "channel": "main",
         "status": "공개", "platform_id": (rid.replace("-", "") + "XXXXXXXXXXX")[:11], "title": f"{rid} 영상",
         "comment": "댓글", "comment_posted": True, "comment_pinned": False, "upload_note": "첫 댓글 달림"}
    r.update(extra)
    return r


def _put(bot: DealBot, items: list[dict]) -> None:
    bot.db.kv_set(uploadplan.CACHE_KEY, json.dumps({"state": "ok", "items": uploadplan.clean(items, TZ), "tried": 0, "at": 0}))


NO_COMMENTS = {"comment_pin_check_error": "reason=no_comments"}
API_OVERDUE = {"pin_todo": {"needs_todo": True, "needs_alert": True, "state": "overdue_24h"}}


@pytest.mark.parametrize("extra", [{}, NO_COMMENTS, API_OVERDUE])
def test_no_pin_cards_in_todo_or_shorts_tab_and_no_daily_alert(bot: DealBot, extra: dict) -> None:
    now_dt = datetime(2031, 3, 6, 14, 0, tzinfo=TZ)
    now = now_dt.timestamp()
    _put(bot, [_row("pin-old", now_dt - timedelta(hours=30), **extra), _row("pin-new", now_dt - timedelta(hours=3), **extra)])

    v = uploadplan.view(bot, now=now)
    assert v["todo"] == 0 and v["todo_items"] == []
    assert v["sns_view"]["owner_cards"] == []
    assert uploadplan.todo_item(bot, now, lambda label, route: {"label": label, "goto": route}) is None

    acts = uploadplan.owner_actions(uploadplan.cache(bot.db)["items"], set(), now, TZ, include_notify_only=True)
    kinds = {(a["id"], a["kind"]) for a in acts}
    assert kinds == {("pin-new", "pin_comment")}  # 하루 지난 것은 알림 0 · 막 공개된 것만 한 번
    assert not any(a["kind"] in ("pin_comment_overdue", "pin_comment_check_failed") for a in acts)
    assert not any(":pin_overdue:" in a["fp"] or ":pin_check_failed:" in a["fp"] for a in acts)


def test_pinned_video_gets_nothing(bot: DealBot) -> None:
    now_dt = datetime(2031, 3, 6, 14, 0, tzinfo=TZ)
    _put(bot, [_row("pin-done", now_dt - timedelta(hours=2), comment_pinned=True, upload_note="고정 완료")])
    acts = uploadplan.owner_actions(uploadplan.cache(bot.db)["items"], set(), now_dt.timestamp(), TZ, include_notify_only=True)
    assert acts == []


async def _noop_async() -> None:
    return None


async def test_one_push_after_public_then_silent_for_days(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    pushes: list[dict] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append({"title": title, "body": body, "url": url, "tag": tag})
            return 1

    bot.router = Router()  # type: ignore[assignment]
    t0_dt = datetime(2031, 3, 5, 14, 0, tzinfo=TZ)
    video = _row("pin-live", t0_dt + timedelta(minutes=5), **NO_COMMENTS)
    seq = iter([[]] + [[video]] * 10)

    async def fake_fetch(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", uploadplan.clean(next(seq), tz)

    monkeypatch.setattr(uploadplan, "fetch", fake_fetch)
    monkeypatch.setattr(uploadplan, "tick_yt", lambda b, n: _noop_async())

    t0 = t0_dt.timestamp()
    await uploadplan.tick(bot, now=t0)  # 기준선
    assert pushes == []
    await uploadplan.tick(bot, now=t0 + 600)  # 공개 직후 → 한 번
    assert len(pushes) == 1 and pushes[0]["title"] == "📌 고정 댓글 눌러 주세요"
    # 같은 날 다시, 다음 날·그다음 날 같은 시각 — 미고정(no_comments)이어도 더는 안 옴
    for dt in (1200, 3600 * 3, 86400 + 600, 86400 * 2 + 600, 86400 * 3 + 600):
        await uploadplan.tick(bot, now=t0 + dt)
    assert len(pushes) == 1
    v = uploadplan.view(bot, now=t0 + 86400 * 2 + 600)
    assert v["todo"] == 0 and v["todo_items"] == []
