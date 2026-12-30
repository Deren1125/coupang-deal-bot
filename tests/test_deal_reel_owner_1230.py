"""딜 릴스 주인 12/30 결정 (근거: ops-board full_survey/claude_review_2026-12-29.md '쇼핑 릴스 승인 목록').

R2 모음 원본(퍼온 영상) 50% 아래 + 장면에서 다시 세는 검사 · R5 믿음 카드 'N만원대(바뀔 수 있어요)' (확인된 가격만) ·
R6 자동 발행 18~21시 창 안 매번 다른 시각 (창이 지났으면 다음 날) · 쿠팡 상품 사진 흐리게 안 함(blur 0 · 어둡게 0.25) ·
무료 허가 영상(스톡·브랜드 허락 공식 영상) 자동 갈래 켬 — 키 없으면 조용히 건너뜀 · 라이선스 확인된 영상만.
R1(단품 길이)은 하지 않음 — 쇼츠 약속 12~15초 그대로. 모두 가짜 (쿠팡·유튜브·쇼츠 서버·인스타 실제 요청 0)."""

from __future__ import annotations

import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

import test_deal_reel_auto_1229 as A
import test_deal_reel_plan_1228 as P
from dash_helpers import post_json, push_settings, queued, session_headers
from dealbot.app import DealBot
from dealbot.config import DealReelAutoConfig, DealReelConfig, Settings
from dealbot.dashboard import dealreel, reel_auto, reel_finder, reel_pick, reel_plan
from dealbot.dashboard.webapp import STATIC_DIR

pytestmark = [pytest.mark.pick_gate, pytest.mark.reel_auto]

API = "/dashboard/api/dealreel"
KST = ZoneInfo("Asia/Seoul")


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1230")
    for k in ("KAKAO_REST_API_KEY", "YOUTUBE_API_KEY", "PEXELS_API_KEY", "PIXABAY_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    object.__setattr__(b.settings.secrets, "public_domain", "deal.example.test")
    b.notifier = A.FakeNotifier()  # type: ignore[assignment]
    monkeypatch.setattr(reel_auto, "_SLOT_RNG", random.Random(1230))
    yield b
    b.db.close()


def _kst(day: datetime, h: int, m: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, h, m, tzinfo=KST).astimezone(UTC)


# ---------------------------------------------------------------- R2 모음 원본 50% 아래
def test_pack_clip_share_under_half_and_check_catches_over_half() -> None:
    cs = P._three()
    plan = reel_plan.build_plan(cs[0], cs)
    assert plan["format"] == reel_plan.FORMAT_PACK
    assert plan["clip_ratio"] < 0.5 and reel_plan.shots_clip_ratio(plan["shots"]) < 0.5
    assert reel_plan.PACK_RANGE[0] <= plan["duration_sec"] <= reel_plan.PACK_RANGE[1]
    assert reel_plan.plan_problems(plan) == []
    # 이름 카드에도 원본을 깔면(옛 판처럼) 50% 넘음 — 적힌 clip_ratio 가 낮아도 장면에서 다시 세어 잡는다
    bad = json.loads(json.dumps(plan))
    for s in bad["shots"]:
        if "이름 카드" in s["scene"]:
            s["clip"] = {"start": 0.0, "end": 2.0, "note": "x"}
    assert reel_plan.shots_clip_ratio(bad["shots"]) > 0.5
    assert any("모음 원본 비율" in p for p in reel_plan.plan_problems(bad))
    # v2 장면표(쇼츠 서버로 가는 것)도 원본 합 25초의 50% 아래
    assert reel_plan.storyboard_problems(plan["storyboard_v2"]) == []


def test_single_length_contract_unchanged_r1_not_applied() -> None:
    assert reel_plan.SINGLE_RANGE == (12.0, 15.0)  # R1(16~18초)은 하지 않음 — 쇼츠 약속 v2 그대로
    cs = P._three()
    plan = reel_plan.build_plan(cs[0], [cs[0]], want=reel_plan.FORMAT_SINGLE)
    assert plan["format"] == reel_plan.FORMAT_SINGLE and plan["duration_sec"] == 12.5


# ---------------------------------------------------------------- R5 믿음 카드 가격 한 줄
def test_trust_card_price_band_only_when_price_confirmed() -> None:
    cs = P._three()
    c = cs[0]
    assert c["pick"]["checks"]["price"]["ok"] is True
    plan = reel_plan.build_plan(c, [c], want=reel_plan.FORMAT_SINGLE)
    trust = next(s for s in plan["shots"] if "믿음 카드" in s["scene"])
    assert "2만원대(바뀔 수 있어요)" in trust["text"]  # 29,900원
    sb_trust = next(s for s in plan["storyboard_v2"]["shots"] if s["role"] == "trust")
    assert "2만원대(바뀔 수 있어요)" in sb_trust["text"]
    blob = json.dumps(plan, ensure_ascii=False)
    assert "최저" not in blob and "역대" not in blob
    assert reel_plan.plan_problems(plan) == [] and reel_plan.storyboard_problems(plan["storyboard_v2"]) == []
    # 가격 확인 안 됨(기준 ③ ✗·모름) → 가격 숫자 없이 옛 '가격은 바뀔 수 있어요' 만
    c2 = json.loads(json.dumps(c))
    c2["pick"]["checks"]["price"] = {"ok": None, "text": "모름"}
    plan2 = reel_plan.build_plan(c2, [c2], want=reel_plan.FORMAT_SINGLE)
    blob2 = json.dumps(plan2["shots"], ensure_ascii=False) + json.dumps(plan2["storyboard_v2"], ensure_ascii=False)
    assert "만원대" not in blob2


def test_price_band_line_shapes() -> None:
    f = {"price": 9900, "price_ok": True}
    assert reel_plan.price_band_line(f) == "9천원대(바뀔 수 있어요)"
    assert reel_plan.price_band_line({"price": 69000, "price_ok": True}) == "6만원대(바뀔 수 있어요)"
    long_band = reel_plan.price_band_line({"price": 129000, "price_ok": True})
    assert long_band == "가격 12만원대" and len(long_band) <= reel_plan.TEXT_MAX
    assert reel_plan.price_band_line({"price": 29900, "price_ok": False}) == ""
    assert reel_plan.price_band_line({"price": 0, "price_ok": True}) == ""
    for p in (9900, 29900, 69000, 129000):
        assert len(reel_plan.price_band_line({"price": p, "price_ok": True})) <= reel_plan.TEXT_MAX


# ---------------------------------------------------------------- R6 발행 시각 창
def test_pick_slot_inside_window_varies_and_rolls_to_next_day(bot: DealBot) -> None:
    assert DealReelAutoConfig().pub_window == ["18:00", "21:00"]
    with pytest.raises(ValueError):
        DealReelAutoConfig(pub_window=["21:00", "18:00"])
    with pytest.raises(ValueError):
        DealReelAutoConfig(pub_window=["25:00", "26:00"])
    day = datetime(2026, 12, 30, tzinfo=KST)
    slots = {reel_auto.pick_pub_slot(bot, _kst(day, 10)) for _ in range(12)}
    assert len(slots) > 6  # 매번 다른 시각
    for s in slots:
        assert s is not None
        loc = s.astimezone(KST)
        assert loc.date() == day.date() and 18 <= loc.hour < 21
    # 창 안에서 만들어지면 지금 ~ 끝 사이
    now = _kst(day, 19, 30)
    s = reel_auto.pick_pub_slot(bot, now)
    assert s is not None and now <= s < _kst(day, 21)
    # 창이 지났으면 다음 날 창
    s = reel_auto.pick_pub_slot(bot, _kst(day, 21, 5))
    assert s is not None and s.astimezone(KST).date() == (day + timedelta(days=1)).date() and 18 <= s.astimezone(KST).hour < 21
    assert reel_auto.in_pub_window(bot, _kst(day, 18, 0)) and not reel_auto.in_pub_window(bot, _kst(day, 21, 0))
    object.__setattr__(bot.settings.deal_reel.auto, "pub_window", [])
    assert reel_auto.pick_pub_slot(bot, _kst(day, 10)) is None and reel_auto.in_pub_window(bot, _kst(day, 3))


async def _one_preview(bot: DealBot, pub_log: list[tuple[str, str]]) -> Any:
    desk = A._desk(bot)
    h = session_headers(bot)
    desk.shorts_call_fn = A._shorts([])
    desk.publish_fn = A._publisher(pub_log)
    c = A._cand(1)
    reel_pick.annotate([c])
    c["pick_state"] = "approved"
    reel_finder.save_candidates(bot.db, [c])
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_a1"}, h)
    assert st == 200 and d["preview"] is True and pub_log == []
    return desk


async def test_auto_publish_waits_for_random_slot_in_window(bot: DealBot) -> None:
    pub_log: list[tuple[str, str]] = []
    desk = await _one_preview(bot, pub_log)
    today = datetime.now(KST)
    t10 = _kst(today, 10)
    await desk.auto_cycle(now=t10)
    rec = desk._load()["reels"][0]
    assert pub_log == [] and rec["status"] == "preview"
    slot = datetime.fromisoformat(rec["auto_pub_slot"])
    assert rec["auto_pub_next_at"] == rec["auto_pub_slot"]
    loc = slot.astimezone(KST)
    assert loc.date() == today.date() and 18 <= loc.hour < 21
    assert any(e["kind"] == "slot" and "18:00~21:00" in e["text"] for e in json.loads(bot.db.kv_get(reel_auto.KV_LOG) or "[]"))
    # 정한 시각 전에는 안 올림
    await desk.auto_cycle(now=slot - timedelta(minutes=1))
    assert pub_log == []
    # 정한 시각이 되면 검사 그대로 지나 올림
    await desk.auto_cycle(now=slot + timedelta(seconds=30))
    assert len(pub_log) == 1 and desk._load()["reels"][0]["status"] == "published"


async def test_missed_slot_outside_window_moves_to_next_window(bot: DealBot) -> None:
    pub_log: list[tuple[str, str]] = []
    desk = await _one_preview(bot, pub_log)
    today = datetime.now(KST)
    rid = desk._load()["reels"][0]["id"]
    # 서버가 쉬어 창을 놓침 — 지난 시각이 남아 있어도 창 밖(23시)이면 올리지 않고 다음 날 창으로
    desk._auto_update_reel(rid, auto_pub_slot=_kst(today, 19).isoformat(timespec="seconds"))
    t23 = _kst(today, 23)
    res = await desk._auto_publish_one(rid, now=t23)
    assert res["code"] == "wait_slot" and pub_log == []
    nxt = datetime.fromisoformat(desk._load()["reels"][0]["auto_pub_slot"]).astimezone(KST)
    assert nxt.date() == (today + timedelta(days=1)).date() and 18 <= nxt.hour < 21


async def test_no_window_publishes_right_away(bot: DealBot) -> None:
    object.__setattr__(bot.settings.deal_reel.auto, "pub_window", [])
    pub_log: list[tuple[str, str]] = []
    desk = await _one_preview(bot, pub_log)
    await desk.auto_cycle(now=datetime.now(UTC))
    assert len(pub_log) == 1


# ---------------------------------------------------------------- 상품 사진 흐리게 안 함
def test_card_bg_not_blurred_defaults(bot: DealBot) -> None:
    cfg = DealReelConfig()
    assert cfg.card_bg_blur == 0 and cfg.card_bg_dim == 0.25
    assert dealreel.CARD_BG_BLUR_DEFAULT == 0 and dealreel.CARD_BG_DIM_DEFAULT == 0.25
    with pytest.raises(ValueError):
        DealReelConfig(card_bg_dim=0.1)  # 글자가 읽히게 — 너무 밝게는 못 함
    desk = A._desk(bot)
    f = desk._card_bg_fields("https://x.example.test/a.jpg")
    assert f["card_bg_blur"] == 0 and f["card_bg_dim"] == 0.25
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "흐리게·어둡게" not in js


# ---------------------------------------------------------------- 무료 허가 영상 자동 갈래 — 주인 12/30 10:28 다시 끔
# (운영 코드는 꺼짐 — tests/test_deal_reel_stockoff_1230.py. 아래는 상수를 켰을 때의 규칙만)
async def test_stock_auto_on_skips_quietly_without_key(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dealreel, "STOCK_AUTO_ENABLED", True)
    desk = A._desk(bot)
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.stock_fetch_fn = None
    queued(bot, product_id="coupang:spin9", name="전동 청소솔 무선 브러시", shop="coupang", price=19900,
           affiliate_url="https://link.coupang.com/a/bSpin9")
    res = await desk.run_auto_legal()
    assert res["ok"] is True and res["published"] is False and res["skipped"] == "no_key" and calls == []
    # 1분 tick 도 키·공식 영상이 없으면 아무것도 안 함 (오류 없음)
    await reel_finder.tick(bot, now=datetime(2026, 12, 30, 3, 0, tzinfo=UTC))  # 12:00 KST
    assert bot.db.kv_get(reel_finder.KV_LAST_AUTO_AT) is None and calls == []


async def test_stock_licensed_video_goes_through_auto_gate_with_credit(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dealreel, "STOCK_AUTO_ENABLED", True)
    monkeypatch.setenv("PEXELS_API_KEY", "px-test")
    desk = A._desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher(pub_log)

    async def stock(_kw: str) -> dict[str, Any]:
        return {"video_url": "https://videos.pexels.com/clean.mp4", "source_credit": "Pexels/CleanHome", "source_video_id": "pexels_1230",
                "quality_score": 82.0, "license": "pexels_commercial_free"}

    desk.stock_fetch_fn = stock
    queued(bot, product_id="coupang:spin8", name="전동 청소솔 무선 브러시", shop="coupang", price=19900,
           affiliate_url="https://link.coupang.com/a/bSpin8")
    res = await desk.run_auto_legal()
    assert res["preview"] is True and res["published"] is False, res
    assert calls and calls[-1]["source_rights"]["kind"] == "stock_license" and "Pexels" in calls[-1]["source_rights"]["note"]
    rec = desk._load()["reels"][0]
    assert rec["track"] == "auto" and reel_auto.preview_only_reasons(rec) == []
    # 완전 자동이 켜져 있으면 발행 시각 창 안에서 자동 발행 문(광고 고지·안 쓰는 말·깨끗함·하루 2편)을 지나 올림
    today = datetime.now(KST)
    await desk.auto_cycle(now=_kst(today, 10))
    assert pub_log == []
    slot = datetime.fromisoformat(desk._load()["reels"][0]["auto_pub_slot"])
    await desk.auto_cycle(now=slot + timedelta(seconds=30))
    assert len(pub_log) == 1
    cap = pub_log[0][1]
    assert cap.splitlines()[0].startswith("광고") or "광고" in cap.splitlines()[0]
    assert "Pexels/CleanHome" in cap  # 출처 표기
