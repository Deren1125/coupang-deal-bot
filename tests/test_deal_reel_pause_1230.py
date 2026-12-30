"""쇼핑 릴스 자동 발행 멈춤 (주인 12/30 12시쯤 '응' — 새 틀이 정해질 때까지).

reel_auto.REEL_AUTO_PUBLISH_PAUSED (코드 상수) 가 켜져 있으면 후보 자동 OK·제작·미리보기는 그대로 하되 인스타에는 올리지 않고
미리보기에 '자동 발행 멈춤(주인 12/30)' 으로 남긴다. 설정·대시보드 '자동 다시 켜기'로 못 푼다. 주인이 미리보기에서 '발행'을 누르면 올라감.
모두 가짜 (유튜브·쿠팡·쇼츠 서버·인스타 실제 요청 0)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

import test_deal_reel_auto_1229 as A
from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import reel_auto, reel_finder
from dealbot.dashboard.webapp import STATIC_DIR

pytestmark = [pytest.mark.pick_gate, pytest.mark.reel_auto, pytest.mark.reel_pub_paused]

API = "/dashboard/api/dealreel"


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1230p")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    object.__setattr__(b.settings.secrets, "public_domain", "deal.example.test")
    object.__setattr__(b.settings.deal_reel.auto, "pub_window", [])
    b.notifier = A.FakeNotifier()  # type: ignore[assignment]
    yield b
    b.db.close()


async def test_auto_publish_paused_makes_preview_but_never_posts(bot: DealBot) -> None:
    assert reel_auto.REEL_AUTO_PUBLISH_PAUSED is True and reel_auto.publish_paused() is True  # 운영 코드 값
    assert reel_auto.is_on(bot) is True  # 설정은 켜져 있어도 (서버 설정이 이기지 않음)
    desk = A._desk(bot)
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher(pub_log)
    reel_finder.save_candidates(bot.db, [A._cand(1)])
    now = datetime.now(UTC)
    res = await desk.auto_cycle(now=now)
    assert len(calls) == 1 and pub_log == [], res                       # 만들기는 함 · 올리기는 안 함
    assert res["produced"]["publish"]["code"] == "paused"
    rec = desk._load()["reels"][0]
    assert rec["status"] == "preview" and "멈춤(주인 12/30)" in rec["auto_pub_paused"] and not rec.get("auto_pub_blocked")
    # 다음 바퀴들도 그대로 (버리지 않고 · 올리지 않고 · 알림 없음)
    for k in range(1, 4):
        await desk.auto_cycle(now=now + timedelta(minutes=3 * k))
    assert pub_log == [] and desk._load()["reels"][0]["status"] == "preview"
    assert not [a for a in bot.notifier.alerts if a["kind"] == "reel_posted"]  # type: ignore[attr-defined]
    # 딜 탭 상태에 '자동 발행 멈춤(주인 12/30)' 한 줄
    st, state, _ = await get_json(bot, f"{API}/state", h)
    a = state["auto"]
    assert st == 200 and a["publish_paused"] is True and "자동 발행 멈춤(주인 12/30)" in a["paused_text"]
    assert a["ready"] and a["ready"][0]["paused"] is True
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "a.publish_paused" in js and "자동 발행 멈춤(주인 12/30)" in js
    # 주인이 미리보기에서 '발행'을 누르면 올라감 (멈춤은 자동 발행만)
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rec["id"]}, h)
    assert st == 200 and d["ok"] is True and len(pub_log) == 1


async def test_owner_preview_not_auto_published_while_paused(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    desk = A._desk(bot)
    h = session_headers(bot)
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts([])
    desk.publish_fn = A._publisher(pub_log)
    from dealbot.dashboard import reel_pick

    c = A._cand(1)
    reel_pick.annotate([c])
    c["pick_state"] = "approved"
    reel_finder.save_candidates(bot.db, [c])
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_a1"}, h)
    assert st == 200 and d["preview"] is True
    await desk.auto_cycle(now=datetime.now(UTC))
    assert pub_log == [] and desk._load()["reels"][0]["status"] == "preview"
    # 멈춤을 코드에서 내리면 (새 틀이 정해진 뒤) 같은 미리보기가 그대로 이어서 올라감
    monkeypatch.setattr(reel_auto, "REEL_AUTO_PUBLISH_PAUSED", False)
    await desk.auto_cycle(now=datetime.now(UTC) + timedelta(minutes=3))
    assert len(pub_log) == 1 and desk._load()["reels"][0]["status"] == "published"
