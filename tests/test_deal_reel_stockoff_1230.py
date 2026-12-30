"""딜 릴스 주인 12/30 10:28 (ops-board shorts_feedback/2026-12-30_deren_raw.md 47줄).

① 스톡 영상(커피 드립 예시)은 "너무 대놓고 ai 티가 나서, 사기가 싫어" — 아침 fdc89b7 에서 켠 무료 스톡 자동 갈래를 다시 끔.
   키·라이선스 확인된 좋은 스톡 영상이 있어도 run_auto_legal · auto_run · reel_finder.tick 스톡 갈래가 아무것도 안 만든다.
② 유튜브 9tY04vLj_yg — 영상 속 물건(철사·나무 손잡이 긁개)과 연결 상품(글리너 스위프트)이 다름 → 원본 영상 제외 목록
   (reel_pick.BLOCKED_SOURCE_IDS)으로 후보 표·자동 OK·제작·자동 발행 입구에서 막음.
모두 가짜 (쿠팡·유튜브·Pexels·쇼츠 서버·인스타 실제 요청 0)."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import test_deal_reel_auto_1229 as A
from dash_helpers import get_json, post_json, push_settings, queued, session_headers
from dealbot.app import DealBot
from dealbot.config import DealReelConfig, Settings
from dealbot.dashboard import dealreel, reel_auto, reel_finder, reel_pick

pytestmark = [pytest.mark.pick_gate, pytest.mark.reel_auto]

API = "/dashboard/api/dealreel"
BLOCKED = "9tY04vLj_yg"


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1230b")
    for k in ("KAKAO_REST_API_KEY", "YOUTUBE_API_KEY", "PEXELS_API_KEY", "PIXABAY_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    object.__setattr__(b.settings.secrets, "public_domain", "deal.example.test")
    object.__setattr__(b.settings.deal_reel.auto, "pub_window", [])
    b.notifier = A.FakeNotifier()  # type: ignore[assignment]
    monkeypatch.setattr(reel_auto, "_SLOT_RNG", random.Random(1230))
    yield b
    b.db.close()


# ---------------------------------------------------------------- ① 스톡 자동 갈래 다시 끔
async def test_stock_auto_off_makes_nothing_even_with_key_and_licensed_video(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    assert dealreel.STOCK_AUTO_ENABLED is False
    assert not hasattr(DealReelConfig(), "stock_auto_enabled")  # 설정으로 켜는 칸 없음 (코드 상수)
    monkeypatch.setenv("PEXELS_API_KEY", "px-test")
    monkeypatch.setenv("PIXABAY_API_KEY", "pb-test")
    desk = A._desk(bot)
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    stock_calls: list[str] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher(pub_log)

    async def stock(kw: str) -> dict[str, Any]:  # 켜져 있었다면 쓰였을 '라이선스 확인된 좋은 영상'
        stock_calls.append(kw)
        return {"video_url": "https://videos.pexels.com/coffee-drip.mp4", "source_credit": "Pexels/Coffee",
                "source_video_id": "pexels_coffee", "quality_score": 95.0, "license": "pexels_commercial_free"}

    desk.stock_fetch_fn = stock
    queued(bot, product_id="coupang:drip1", name="핸드드립 커피 주전자 스테인리스", shop="coupang", price=19900,
           affiliate_url="https://link.coupang.com/a/bDrip1")
    res = await desk.run_auto_legal()
    assert res["published"] is False and res["disabled"] is True and "preview" not in res
    st, d, _ = await post_json(bot, f"{API}/auto_run", {}, h)
    assert st == 200 and d["disabled"] is True and d["published"] is False
    # 1분 tick 이 낮 시간에 돌아도 스톡 갈래는 돌지 않음 (마지막 실행 시각도 안 적음)
    ran = await reel_finder.tick(bot, now=datetime(2026, 12, 30, 3, 0, tzinfo=UTC))  # 12:00 KST
    assert not any(str(x).startswith("reel_auto:") for x in ran)
    assert bot.db.kv_get(reel_finder.KV_LAST_AUTO_AT) is None
    assert stock_calls == [] and calls == [] and pub_log == [] and desk._load()["reels"] == []
    _s, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["stock_auto"] is False  # 화면의 '① 완전 자동 1회' 단추도 안 보임


# ---------------------------------------------------------------- ② 원본 영상 제외 목록 (9tY04vLj_yg)
def test_blocked_source_id_matches_id_and_urls_only_exact() -> None:
    assert BLOCKED in reel_pick.BLOCKED_SOURCE_IDS
    assert reel_pick.blocked_source_why(video_id=BLOCKED)
    for u in (f"https://www.youtube.com/shorts/{BLOCKED}", f"https://youtu.be/{BLOCKED}?si=x",
              f"https://www.youtube.com/watch?v={BLOCKED}&t=3"):
        assert reel_pick.blocked_source_why(urls=(u,)), u
        assert reel_pick.blocked_source_why({"source_url": u})
    assert reel_pick.blocked_source_why(video_id="9tY04vLj_ygX") == ""          # 더 긴 다른 id 는 아님
    assert reel_pick.blocked_source_why(urls=("https://www.youtube.com/shorts/ytAuto00001",)) == ""
    assert reel_pick.blocked_source_why(None) == ""


async def test_blocked_video_never_auto_made_even_if_already_approved(bot: DealBot) -> None:
    desk = A._desk(bot)
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher(pub_log)
    bad = A._cand(1, title="글리너 스위프트 다용도 청소 브러시", video_id=BLOCKED,
                  source_url=f"https://www.youtube.com/shorts/{BLOCKED}")
    # 서버에 이미 자동 OK 된 채로 남아 있어도 (옛 판 pick 이 ok) 다시 매기면 빠진다
    reel_pick.annotate([bad])
    assert bad["pick_state"] == reel_pick.STATE_EXCLUDED and any("제외 목록" in x for x in bad["pick"]["excluded"])
    bad["pick"]["ok"] = True
    bad["pick_state"] = reel_pick.STATE_APPROVED
    bad["auto_approved"] = True
    assert reel_pick.gate_ok(bad) is False
    reel_finder.save_candidates(bot.db, [bad])
    res = await desk.auto_cycle(now=datetime.now(UTC))
    assert calls == [] and pub_log == [] and desk._load()["reels"] == [], res
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["pick_state"] == reel_pick.STATE_EXCLUDED and c["auto_approved"] is False
    # 손으로 '서버로 받기' 해도 쇼츠 서버로 안 보냄
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_a1"}, h)
    assert st >= 400 and d.get("ok") is not True and calls == []
    # 입구 자체(어느 길이든)도 막힘
    rec, err = await desk._render_record(deal=bad["deal"], source_credit="@brand1", video_url=f"https://youtu.be/{BLOCKED}",
                                         source_video_id="", track=reel_auto.AUTO_TRACK)
    assert rec is None and err is not None and err[1] == "source_blocked" and calls == []


async def test_blocked_video_does_not_hide_other_candidates(bot: DealBot) -> None:
    desk = A._desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher(pub_log)
    bad = A._cand(1, title="글리너 스위프트 다용도 청소 브러시", video_id=BLOCKED,
                  source_url=f"https://www.youtube.com/shorts/{BLOCKED}")
    good = A._cand(2, title="필립스 전동 청소솔 욕실 물때 제거", video_title="Philips spin scrubber demo before and after")
    reel_finder.save_candidates(bot.db, [bad, good])
    await desk.auto_cycle(now=datetime.now(UTC))
    assert len(calls) == 1 and BLOCKED not in str(calls[0].get("video_url") or "") and calls[0]["source_url"].endswith("ytAuto00002")
