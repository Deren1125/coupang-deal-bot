"""딜 릴스 완전 자동 (주인 12/29 08:2x — '나는 풀자동을 원해 발행까지 전부').

찾기 시각표·유튜브 몫 · 자동 OK 고르기·빼기 · 주/하루 상한 · 켜지면 '발행' 누름 없이 발행 · 끄면 그대로 누름 필요 ·
쇼츠 서버가 '더러운 영상'이면 건너뛰고 다음 후보 · 올린 뒤 알림 + '내리기' · 끄기 스위치 · 한 주 요약.
모두 가짜 (유튜브·쿠팡·쇼츠 서버·인스타 실제 요청 0)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import DealReelAutoConfig, Settings
from dealbot.dashboard import reel_auto, reel_finder, reel_pick, reel_plan
from dealbot.dashboard.webapp import STATIC_DIR
from dealbot.notify import router as nrouter
from dealbot.publisher import ig_dm

pytestmark = [pytest.mark.pick_gate, pytest.mark.reel_auto]

API = "/dashboard/api/dealreel"
KST = ZoneInfo("Asia/Seoul")
SEEN = (datetime.now(UTC) - timedelta(hours=2)).isoformat(timespec="seconds")
MUSIC_CREDIT = "🎵 Music: Calm Morning — Mixkit Free License"


def _deal(n: int, title: str, price: int, **over: Any) -> dict[str, Any]:
    base = {
        "deal_id": f"cp_a{n}", "product_id": f"coupang:a{n}", "title": title, "price": price, "regular_price": price,
        "mall": "쿠팡", "shop": "coupang", "link_url": f"https://link.coupang.com/a/bAuto{n}", "price_checked_at": SEEN,
        "is_rocket": True, "rating": 4.7, "review_count": 1800,
    }
    base.update(over)
    return base


def _cand(n: int, title: str = "필립스 전동 청소솔 욕실 물때 제거 30cm", price: int = 29900, *,
          video_title: str = "Electric spin scrubber demo - bathroom mold before and after",
          deal_over: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    base = {
        "id": f"rc_a{n}", "video_id": f"ytAuto0000{n}", "platform": "youtube", "title": video_title,
        "description": "Official demo", "channel_title": f"Philips Home {n}", "channel_id": f"UCauto{n}", "source_credit": f"@brand{n}",
        "channel_country": "US", "channel_subs": 150000,
        "source_url": f"https://www.youtube.com/shorts/ytAuto0000{n}", "score": 70.0, "has_referral": True,
        "status": "pending", "note": "", "keyword": "전동 청소솔", "video_category": "cleaning", "created_at": SEEN,
        "duration_sec": 20.0, "deal": _deal(n, title, price),
        # 쇼츠 약속 v2 (12/29): 허락 근거가 있는 원본만 자동 발행 — 시험 기본은 브랜드 허락
        "source_rights": {"kind": "brand_authorized", "note": "브랜드 허락 메일 12/29"},
    }
    base["deal"].update(deal_over or {})
    base.update(over)
    return base


class FakeNotifier:
    def __init__(self) -> None:
        self.alerts: list[dict[str, Any]] = []
        self.summaries: list[tuple[str, str]] = []

    async def alert(self, kind: str, tg: Any, text: str, **kw: Any) -> None:
        self.alerts.append({"kind": kind, "text": text, **kw})

    def summary(self, cat: str, text: str, *, replace: bool = False) -> None:
        self.summaries.append((cat, text))

    def resolve(self, *keys: str) -> None:
        pass


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1229")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    object.__setattr__(b.settings.secrets, "public_domain", "deal.example.test")
    object.__setattr__(b.settings.deal_reel.auto, "pub_window", [])  # 발행 시각 창(주인 12/30 R6)은 test_deal_reel_owner_1230 이 봄
    b.notifier = FakeNotifier()  # type: ignore[assignment]
    yield b
    b.db.close()


def _shorts(calls: list[dict[str, Any]], *, dirty_vids: tuple[str, ...] = (), contract: bool = True):  # type: ignore[no-untyped-def]
    """가짜 쇼츠 서버 — contract=True 면 쇼츠 총괄 6 약속 칸(clean · auto_publish_ok)을 줌 (근거 unknown 이면 false)."""
    def fake(_base: str, _token: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        res: dict[str, Any] = {
            "ok": True, "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}.mp4", "duration_sec": 12.0,
            "rendered_price": f"{payload['price']:,}원",
            "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 12.0}},
        }
        dirty = any(v in str(payload.get("video_url") or "") for v in dirty_vids)
        if contract:
            rights = payload.get("source_rights") or {}
            perm_ok = payload.get("source_url") and rights.get("kind") in reel_pick.RIGHTS_AUTO_KINDS
            res["clean"] = not dirty
            res["edit_style"] = "story_v1"
            res["caption_must_include"] = MUSIC_CREDIT
            res["clean_reasons"] = ["효과음·남의 자막 많음"] if dirty else []
            res["auto_publish_ok"] = bool(perm_ok and not dirty)
            res["reason"] = "" if res["auto_publish_ok"] else ("영상 깨끗하지 않음" if dirty else "원본 근거 없음")
        elif dirty:
            res["clean_check"] = {"ok": False, "reason": "효과음·남의 자막 많음"}
        return res

    return fake


def _publisher(log: list[tuple[str, str]], media_id: int = 1789000111):  # type: ignore[no-untyped-def]
    async def fake_publish(vurl: str, cap: str) -> SimpleNamespace:
        log.append((vurl, cap))
        return SimpleNamespace(ok=True, message_id=media_id + len(log))

    return fake_publish


def _desk(bot: DealBot) -> Any:
    return bot.dashboard.api.dealreel  # type: ignore[union-attr]


# ---------------------------------------------------------------- ① 찾기 시각표 · 검색어 · 유튜브 몫
def test_queries_cover_problem_categories_both_regions() -> None:
    now = datetime(2026, 12, 29, 0, 20, tzinfo=UTC)
    q = reel_auto.build_queries(now, 0, n_en=4, n_ko=2)
    assert [r for _, r in q] == ["global"] * 4 + ["kr"] * 2
    cats = [reel_auto.query_category(t) for t, _ in q]
    assert all(cats) and len(set(cats)) == 6                     # 한 묶음 안에서 갈래가 겹치지 않음
    assert all(any(w in t for w in ("demo", "how to use", "before and after")) for t, r in q if r == "global")
    assert reel_auto.build_queries(now, 1) != q                   # 칸마다 다른 갈래
    all_cats = {reel_auto.query_category(t) for d in range(10) for s in range(3)
                for t, _ in reel_auto.build_queries(now + timedelta(days=d), s)}
    assert {"kitchen", "cleaning", "laundry", "bathroom", "desk", "car", "travel", "pet", "beauty_tools"} <= all_cats
    assert DealReelAutoConfig().enabled is True and DealReelAutoConfig().weekly_cap == 3 and DealReelAutoConfig().daily_max == 1
    with pytest.raises(ValueError):
        DealReelAutoConfig(find_times=["25:00"])


async def test_find_schedule_and_youtube_quota(bot: DealBot) -> None:
    desk = _desk(bot)
    desk.youtube_fetch_fn = lambda **_kw: []
    found: list[list[tuple[str, str]]] = []

    async def fake_find(*, queries: list[tuple[str, str]] | None = None) -> dict[str, Any]:
        found.append(list(queries or []))
        return {"ok": True, "added": 1, "summary_text": "추가 1개"}

    desk.find_candidates = fake_find
    desk.start_auto_cycle = lambda now=None: False
    day = datetime(2026, 12, 29, tzinfo=KST)
    assert await reel_auto.tick(bot, desk, now=(day + timedelta(hours=8)).astimezone(UTC)) == []          # 09:10 전
    ran = await reel_auto.tick(bot, desk, now=(day + timedelta(hours=9, minutes=15)).astimezone(UTC))
    assert ran == ["reel_auto_find:1"] and len(found) == 1 and len(found[0]) == 6
    assert await reel_auto.tick(bot, desk, now=(day + timedelta(hours=9, minutes=40)).astimezone(UTC)) == []  # 같은 칸 다시 안 돎
    assert reel_auto._day_count(bot.db, reel_auto.KV_YT_UNITS, "2026-12-29") == 602
    # 밀린 칸은 한 번으로 합침 (14:10·20:10 둘 다 지난 21시 → 한 번)
    await reel_auto.tick(bot, desk, now=(day + timedelta(hours=21)).astimezone(UTC))
    assert len(found) == 2 and reel_auto.due_find_slot(bot, (day + timedelta(hours=22)).astimezone(UTC)) is None
    # 다음 날 유튜브 몫이 모자라면 찾지 않고 기록만
    object.__setattr__(bot.settings.deal_reel.auto, "youtube_units_day", 500)
    nxt = day + timedelta(days=1, hours=9, minutes=11)
    await reel_auto.tick(bot, desk, now=nxt.astimezone(UTC))
    assert len(found) == 2
    assert any(x["kind"] == "find_skip" for x in reel_auto._kv_json(bot.db, reel_auto.KV_LOG, []))
    # 유튜브 키도 가짜 찾기도 없으면 찾지 않음
    object.__setattr__(bot.settings.deal_reel.auto, "youtube_units_day", 3000)
    desk.youtube_fetch_fn = None
    await reel_auto.tick(bot, desk, now=(day + timedelta(days=1, hours=14, minutes=11)).astimezone(UTC))
    assert len(found) == 2


async def test_finder_tick_uses_auto_schedule_not_old_daily_find(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YOUTUBE_API_KEY", "k-test")
    desk = _desk(bot)
    found: list[Any] = []

    async def fake_find(*, queries: Any = None) -> dict[str, Any]:
        found.append(queries)
        return {"ok": True, "added": 0}

    desk.find_candidates = fake_find
    desk.start_auto_cycle = lambda now=None: False
    now = datetime(2026, 12, 29, 9, 30, tzinfo=KST).astimezone(UTC)
    await reel_finder.tick(bot, now=now)
    assert len(found) == 1 and found[0]                           # 자동 칸 한 번만 (검색어 묶음 있음) — 옛 하루 1회 찾기 안 돎
    reel_auto.set_owner_off(bot.db, True)                         # 끄면 옛 하루 1회 찾기로 돌아감
    await reel_finder.tick(bot, now=now + timedelta(minutes=5))
    assert len(found) == 2 and found[1] is None


async def test_score_distribution_logged_after_find(bot: DealBot) -> None:
    desk = _desk(bot)
    desk.youtube_fetch_fn = lambda **_kw: []
    cands = [_cand(1), _cand(2, price=5000), _cand(3, video_title="clip", description="", keyword="솔", video_category="kitchen",
                                                     deal_over={"is_rocket": False, "rating": None, "review_count": None})]
    reel_pick.annotate(cands)
    reel_finder.save_candidates(bot.db, cands)

    async def fake_find(*, queries: Any = None) -> dict[str, Any]:
        return {"ok": True, "added": 0, "summary_text": "추가 0개"}

    desk.find_candidates = fake_find
    desk.start_auto_cycle = lambda now=None: False
    await reel_auto.tick(bot, desk, now=datetime(2026, 12, 29, 9, 30, tzinfo=KST).astimezone(UTC))
    dist = reel_auto._kv_json(bot.db, reel_auto.KV_SCORES, {})
    assert dist["n"] == 3 and sum(dist["buckets"].values()) == 3 and dist["threshold"] == reel_pick.MIN_TABLE_SCORE
    assert "점수 분포" in dist["text"]


# ---------------------------------------------------------------- ② 자동 OK 고르기·빼기
def test_auto_check_picks_best_and_excludes_unsafe() -> None:
    good = _cand(1)
    best = _cand(2, title="필립스 전동 청소솔 욕실 물때 제거", video_title="Philips spin scrubber official demo - instantly removes mold")
    no_country = _cand(3, channel_title="Brand3", channel_country="", channel_subs=None)  # 출처 채널 모름(?) → 자동 아님
    ig = _cand(4, platform="instagram", source_url="https://www.instagram.com/reel/AbCdEf123/")
    unverified = _cand(5, title="전동 청소솔 욕실 물때 제거", deal_over={"is_rocket": False, "rating": None, "review_count": None})
    unverified_rocket = _cand(6, title="전동 청소솔 욕실 물때 제거", deal_over={"rating": None, "review_count": None})
    low_trust = _cand(7, channel_title="Amazing Gadgets Store")                       # 새 기준에서 이미 빠짐
    pricey = _cand(8, price=89000)
    no_ref = _cand(9, deal_over={"link_url": "https://www.coupang.com/vp/products/1"})
    cs = [good, best, no_country, ig, unverified, unverified_rocket, low_trust, pricey, no_ref]
    reel_pick.annotate(cs)
    assert low_trust["pick_state"] == "excluded" and pricey["pick_state"] == "excluded" and no_ref["pick_state"] == "excluded"
    assert reel_auto.auto_check(good) == []
    assert any("출처 채널" in w for w in reel_auto.auto_check(no_country))
    assert reel_auto.auto_check(ig)                                                    # 인스타는 자동 아님
    assert any("후기·평점 모름" in w for w in reel_auto.auto_check(unverified))
    assert reel_auto.auto_check(unverified_rocket) == []                               # 모르지만 로켓배송 ✓ → 됨
    picked, why = reel_auto.choose(cs)
    assert picked is not None and picked["id"] in ("rc_a1", "rc_a2", "rc_a6")
    assert picked["id"] == sorted([good, best, unverified_rocket], key=reel_auto.rank_key)[0]["id"]
    assert sum(why.values()) >= 3
    # 이미 올린 영상·신고된 출처·자동에서 뺀 후보는 고르지 않음
    assert reel_auto.auto_check(good, published_fps={"vid:ytAuto00001"})
    assert reel_auto.auto_check(good, reported_hit_fn=lambda c: True)
    assert reel_auto.auto_check({**good, "auto_skip": "더러운 영상"})
    # 영상·상품 물건 다름 (청소솔 상품 ↔ 바닥 물걸레 기계 영상)
    mm = _cand(10, video_title="Floor scrubber machine demo before and after")
    reel_pick.annotate([mm])
    assert mm["pick_state"] == "excluded" or reel_auto.auto_check(mm)


# ---------------------------------------------------------------- ③ 켜지면 누름 없이 발행 + 알림 + '내리기'
async def test_full_auto_makes_and_publishes_without_tap_and_notifies(bot: DealBot) -> None:
    desk = _desk(bot)
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _shorts(calls)
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, title="필립스 전동 청소솔 욕실 물때 제거",
                                                       video_title="Philips spin scrubber demo before and after")])
    now = datetime.now(UTC)
    res = await desk.auto_cycle(now=now)
    assert len(calls) == 1 and len(pub_log) == 1, res
    payload = calls[0]
    sb = payload["storyboard"]
    assert sb["ver"] == 2 and sb["format"] == "single" and sb["shots"][0]["role"] == "pain"   # 쇼츠 약속 v2 장면표
    assert reel_plan.storyboard_problems(sb) == [] and set(sb) == {"ver", "format", "shots"}
    assert payload["source_url"].startswith("https://www.youtube.com/shorts/") and payload["source_permission"] == "official_brand_channel"
    assert payload["source_rights"] == {"kind": "brand_authorized", "note": "브랜드 허락 메일 12/29"}
    assert payload["async_job"] is True
    cap = pub_log[0][1]
    assert cap.splitlines()[0].startswith("광고") and not reel_plan.has_banned(cap)
    assert MUSIC_CREDIT in cap                                                          # caption_must_include 그대로
    doc = desk._load()
    rec = doc["reels"][0]
    assert rec["status"] == "published" and rec["track"] == reel_auto.AUTO_TRACK and rec["dm_enabled"] is True
    cid = rec["candidate_id"]
    cand = next(c for c in reel_finder.load_candidates(bot.db) if c["id"] == cid)
    assert cand["status"] == "published" and cand["auto_approved"] is True and cand["pick_state"] == "approved"
    appr = reel_pick.approvals_this_week(bot.db)
    assert [a["id"] for a in appr] == [cid] and appr[0]["by"] == "auto"
    assert reel_plan.load_plans(bot.db)[cid]["state"] == "requested"
    assert ig_dm.get_dm_post(bot.db, rec["media_id"]) is not None                       # 댓글→DM 켜짐 (광고 고지 DM)
    # 알림: 릴스 주소 + '내리기'
    al = bot.notifier.alerts[-1]  # type: ignore[attr-defined]
    assert al["kind"] == "reel_posted" and al["links"][0]["label"] == "내리기"
    assert al["links"][0]["url"] == f"https://deal.example.test/dashboard/#/deal/takedown/{rec['id']}"
    assert al["links"][1]["label"] == "릴스 보기" and al["links"][1]["url"].startswith("https://www.instagram.com/")
    assert "reel_posted" in nrouter.LOCAL_URGENT and "reel_posted" in nrouter.LINK_LABEL_KINDS and "reel_posted" not in nrouter.KAKAO_KINDS
    # 같은 날 두 번째 바퀴: 하루 자동 OK 1개 → 새로 만들지 않음
    desk._auto_last = None
    res2 = await desk.auto_cycle(now=now + timedelta(minutes=5))
    assert res2["produced"] == {"skipped": "day_max"} and len(calls) == 1
    # 상태 화면
    st, state, _ = await get_json(bot, f"{API}/state", h)
    a = state["auto"]
    assert st == 200 and a["on"] is True and "완전 자동 켜짐" in a["text"] and state["preview_before_publish"] is False
    assert a["published"][0]["reel_id"] == rec["id"] and a["today"]["approved"] == 1 and a["week"]["cap"] == 3
    assert state["pick_table"]["auto_on"] is True and "정보만" in state["pick_table"]["text"]
    # '내리기' (알림 링크 → 화면이 부르는 같은 신고·삭제 처리)
    st, d, _ = await post_json(bot, f"{API}/status", {"reel_id": rec["id"], "status": "deleted", "reason": "주인 내리기 (자동 발행 알림)"}, h)
    assert st == 200 and d["ok"]
    doc = desk._load()
    assert doc["reels"][0]["status"] == "deleted" and doc["reels"][0]["dm_enabled"] is False
    assert not (ig_dm.get_dm_post(bot.db, rec["media_id"]) or {}).get("enabled", False)


async def test_auto_publishes_owner_previews_without_tap(bot: DealBot) -> None:
    desk = _desk(bot)
    h = session_headers(bot)
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _shorts([])
    desk.publish_fn = _publisher(pub_log)
    c = _cand(1)
    reel_pick.annotate([c])
    c["pick_state"] = "approved"
    reel_finder.save_candidates(bot.db, [c])
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_a1"}, h)
    assert st == 200 and d["preview"] is True and pub_log == []
    await desk.auto_cycle(now=datetime.now(UTC))
    assert len(pub_log) == 1 and desk._load()["reels"][0]["status"] == "published"


async def test_disabled_or_switched_off_still_requires_tap(bot: DealBot) -> None:
    desk = _desk(bot)
    h = session_headers(bot)
    pub_log: list[tuple[str, str]] = []
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _shorts(calls)
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1)])
    # 끄기 스위치 (화면 '자동 끄기')
    st, d, _ = await post_json(bot, f"{API}/auto_switch", {"on": False}, h)
    assert st == 200 and d["on"] is False and d["auto"]["owner_off"] is True and "꺼짐" in d["auto"]["text"]
    assert reel_auto.is_on(bot) is False
    assert await desk.auto_cycle(now=datetime.now(UTC)) == {"ok": True, "off": True}
    assert desk.start_auto_cycle() is False and await reel_auto.tick(bot, desk) == []
    assert calls == [] and pub_log == []
    # 꺼져 있으면 OK·받기 뒤 미리보기 → '발행'을 눌러야 올라감 (12/23 그대로)
    st, _d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": "rc_a1"}, h)
    assert st == 200
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_a1"}, h)
    assert st == 200 and d["preview"] is True and d["published"] is False and pub_log == []
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["preview_before_publish"] is True and state["auto"]["on"] is False and state["pick_table"]["auto_on"] is False
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": d["reel_id"]}, h)
    assert st == 200 and len(pub_log) == 1
    # 다시 켜기
    st, d, _ = await post_json(bot, f"{API}/auto_switch", {"on": True}, h)
    assert st == 200 and d["on"] is True and reel_auto.is_on(bot)
    # 설정으로 끄면 스위치와 상관없이 꺼짐
    object.__setattr__(bot.settings.deal_reel.auto, "enabled", False)
    assert reel_auto.is_on(bot) is False


# ---------------------------------------------------------------- 상한
async def test_weekly_cap_and_daily_publish_cap(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _shorts(calls)
    desk.publish_fn = _publisher([])
    reel_finder.save_candidates(bot.db, [_cand(1)])
    now = datetime.now(UTC)
    # 이번 주 OK 가 이미 3개 (주인 OK 포함)
    for i in range(3):
        reel_pick.record_approval(bot.db, {"id": f"rc_old{i}", "deal": {"title": "옛 OK"}}, now=now - timedelta(minutes=1))
    if datetime.now(KST).weekday() == 0 and datetime.now(KST).hour == 0:
        pytest.skip("주 경계 1분 안")
    res = await desk.auto_cycle(now=now)
    assert res["produced"] == {"skipped": "week_cap"} and calls == []
    # 하루 발행 2편이 차면 만들지도 않음
    bot.db.kv_set(reel_pick.KV_APPROVALS, "[]")
    doc = desk._load()
    doc["reels"] = [{"id": f"rl_pub{i}aaaaaaa", "status": "published", "published_at": now.isoformat(timespec="seconds"),
                     "deal": {}, "track": "fetch"} for i in range(2)]
    desk._save(doc)
    res = await desk.auto_cycle(now=now)
    assert res["produced"] == {"skipped": "daily_cap"} and calls == []


async def test_attempts_per_day_cap(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []

    def boom(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {"ok": False, "error": "렌더 오류"}

    desk.shorts_call_fn = boom
    desk.publish_fn = _publisher([])
    reel_finder.save_candidates(bot.db, [_cand(i, title=f"필립스 전동 청소솔 욕실 물때 제거 {i}") for i in range(1, 6)])
    now = datetime.now(UTC)
    for _ in range(5):
        await desk.auto_cycle(now=now)
    assert len(calls) == 3                                                               # 하루 제작 시도 3번
    cands = reel_finder.load_candidates(bot.db)
    failed = [c for c in cands if c.get("auto_skip")]
    assert len(failed) == 3 and all(c["pick_state"] == "table" and not c.get("auto_approved") for c in failed)
    assert reel_pick.approvals_this_week(bot.db, now=now) == []                         # 실패한 OK 는 거둠


async def test_shorts_transient_failure_requeues_same_candidate(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    ok = _shorts(calls)

    def flaky(b: str, t: str, payload: dict[str, Any], vp: Path | None) -> dict[str, Any]:
        if not calls:
            calls.append(payload)
            raise RuntimeError("쇼츠 서버 오류(503): 잠깐 바쁨")
        return ok(b, t, payload, vp)

    desk.shorts_call_fn = flaky
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1)])
    now = datetime.now(UTC)
    await desk.auto_cycle(now=now)
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["status"] == "pending" and c["auto_approved"] and c["auto_tries"] == 1 and not c.get("auto_skip")
    assert len(reel_pick.approvals_this_week(bot.db, now=now)) == 1                      # OK 는 그대로 (같은 후보를 다시 만듦)
    await desk.auto_cycle(now=now + timedelta(minutes=3))
    assert len(pub_log) == 1 and desk._load()["reels"][0]["candidate_id"] == "rc_a1"


# ---------------------------------------------------------------- 더러운 영상 → 건너뛰고 다음 후보
async def test_dirty_video_from_shorts_is_skipped_and_next_candidate_published(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    first, second = _cand(1), _cand(2, title="필립스 전동 청소솔 욕실 물때 제거", video_title="Philips spin scrubber demo before and after")
    cs = [first, second]
    reel_pick.annotate(cs)
    top = sorted(cs, key=reel_auto.rank_key)[0]
    desk.shorts_call_fn = _shorts(calls, dirty_vids=(str(top["video_id"]),))
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, cs)
    now = datetime.now(UTC)
    r1 = await desk.auto_cycle(now=now)
    assert r1["produced"]["code"] == "dirty" and pub_log == []
    assert desk._load()["reels"] == []                                                   # 더러운 영상은 기록도 버림
    c_top = next(c for c in reel_finder.load_candidates(bot.db) if c["id"] == top["id"])
    assert "깨끗함" in c_top["auto_skip"] and c_top["status"] == "failed"
    assert reel_pick.approvals_this_week(bot.db, now=now) == []
    r2 = await desk.auto_cycle(now=now + timedelta(minutes=3))
    assert len(pub_log) == 1 and r2["produced"]["publish"]["ok"] is True
    assert desk._load()["reels"][0]["candidate_id"] != top["id"]
    # 쇼츠 서버가 결과를 주는 여러 꼴
    assert reel_auto.clean_verdict({"qc": {"clean_video": False}}) is False
    assert reel_auto.clean_verdict({"qc": {"checks": {"clean_video": {"ok": True}}}}) is True
    assert reel_auto.clean_verdict({"clean_check": {"dirty": True}}) is False
    assert reel_auto.clean_verdict({"qc": {"ok": True}}) is None                       # 지금 판 — 안 줌


async def test_banned_word_caption_blocks_auto_publish(bot: DealBot) -> None:
    desk = _desk(bot)
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _shorts([])
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1, title="필립스 전동 청소솔 대박 욕실 물때 제거")])
    res = await desk.auto_cycle(now=datetime.now(UTC))
    assert pub_log == [] and res["produced"]["publish"]["code"] == "auto_gate"
    assert any("안 쓰는 말" in p for p in res["produced"]["publish"]["problems"])
    c = reel_finder.load_candidates(bot.db)[0]
    assert c.get("auto_skip") and desk._load()["reels"] == []


# ---------------------------------------------------------------- 쇼츠 서버 약속 칸 (있으면 쓰고 없으면 모름 — 주인 12/29 08:3x)
async def test_only_official_sources_auto_and_gate_on_auto_publish_ok(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _shorts(calls)
    desk.publish_fn = _publisher(pub_log)
    plain = _cand(1, channel_title="Clean Home Studio", source_rights=None)              # 미국 채널 ✓ 이지만 공식 브랜드 아님 → 근거 unknown
    reel_finder.save_candidates(bot.db, [plain])
    now = datetime.now(UTC)
    res = await desk.auto_cycle(now=now)
    assert res["produced"]["skipped"] == "no_candidate" and calls == []                 # 쇼츠가 어차피 false → 만들지 않음
    assert reel_auto.source_permission(plain) == "unknown" and reel_auto.source_permission(_cand(2)) == "official_brand_channel"
    # 판정 칸: true 만 올림 · false·null 은 안 올림 · 없음 = 기다림 · clean null = 미리보기만
    base = {"track": reel_auto.AUTO_TRACK}
    assert reel_auto.contract_verdict({**base, "shorts_contract": {"clean": True, "auto_publish_ok": True}})[0] == "ok"
    assert reel_auto.contract_verdict({**base, "shorts_contract": {"clean": True, "auto_publish_ok": False, "reason": "근거 없음"}}) == (
        "no", "쇼츠 서버 판정 auto_publish_ok=false — 근거 없음")
    assert reel_auto.contract_verdict({**base, "shorts_contract": {"clean": True, "auto_publish_ok": None}})[0] == "no"
    assert reel_auto.contract_verdict({**base, "shorts_contract": {"clean": None, "auto_publish_ok": True}})[0] == "preview"
    assert reel_auto.contract_verdict({**base, "shorts_contract": {"clean": True}})[0] == "missing"
    assert reel_auto.contract_verdict({**base, "shorts_contract": {"auto_publish_ok": True}})[0] == "missing"
    assert reel_auto.contract_fields({"auto_publish_ok": None, "clean": None})["auto_publish_ok"] is None
    assert reel_auto.contract_fields({"auto_publish_ok": "yes"})["auto_publish_ok"] is None   # 정확히 true 만


async def test_missing_contract_waits_in_preview_and_shows_state(bot: DealBot) -> None:
    desk = _desk(bot)
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _shorts(calls, contract=False)                                 # 지금 쇼츠 판 — 약속 칸 없음
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, title="필립스 전동 청소솔 욕실 물때 제거")])
    now = datetime.now(UTC)
    r1 = await desk.auto_cycle(now=now)
    assert r1["produced"]["publish"]["code"] == "wait_contract" and pub_log == []
    rec = desk._load()["reels"][0]
    assert rec["status"] == "preview" and rec["auto_wait_contract"] is True
    desk._auto_last = None
    r2 = await desk.auto_cycle(now=now + timedelta(minutes=3))
    assert r2["produced"] == {"skipped": "preview_waiting"} and len(calls) == 1 and pub_log == []   # 기다리는 동안 더 안 만듦
    st, state, _ = await get_json(bot, f"{API}/state", h)
    a = state["auto"]
    assert a["contract"]["state"] == "waiting" and "auto_publish_ok" in a["contract"]["text"]
    assert a["ready"][0]["wait_contract"] is True
    # 주인은 그동안 직접 '발행' 가능
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rec["id"]}, h)
    assert st == 200 and len(pub_log) == 1


async def test_shorts_verdict_false_skips_to_next(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    base = _shorts(calls)
    desk.shorts_call_fn = lambda b, t, p, v: {**base(b, t, p, v), **({"auto_publish_ok": None} if len(calls) == 1 else {})}
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, title="필립스 전동 청소솔 욕실 물때 제거")])
    now = datetime.now(UTC)
    r1 = await desk.auto_cycle(now=now)
    assert r1["produced"]["publish"]["code"] == "shorts_verdict" and pub_log == [] and desk._load()["reels"] == []
    await desk.auto_cycle(now=now + timedelta(minutes=3))
    assert len(pub_log) == 1 and len(calls) == 2


def test_contract_fields_tolerant() -> None:
    c = reel_auto.SHORTS_CONTRACT
    assert c["storyboard_field"] == "storyboard" and "clean" in c["clean_fields"] and "render_ready" in c["render_ready_fields"]
    got = reel_auto.contract_fields({"ok": True, "clean": False, "reason": "효과음 많음", "render_ready": True, "junk": 1, "mp4_url": "x"})
    assert got == {"clean": False, "reason": "효과음 많음", "render_ready": True}
    assert c["verdict_field"] == "auto_publish_ok" and c["source_permission_field"] == "source_permission"
    rec = {"shorts_contract": got}
    assert reel_auto.clean_verdict(rec) is False and reel_auto.clean_reason(rec) == "효과음 많음"
    assert reel_auto.clean_verdict({"shorts_contract": {}}) is None
    assert reel_auto.render_ready({"ok": True, "mp4_url": "/a.mp4"}) is True                # 지금 판: 답이 오면 다 만들어짐
    assert reel_auto.render_ready({"ok": True, "mp4_url": "/a.mp4", "render_ready": False}) is False
    assert reel_auto.contract_fields({}) == {} and reel_auto.contract_fields(None) == {}  # type: ignore[arg-type]


async def test_render_not_ready_requeues(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    base = _shorts(calls)
    desk.shorts_call_fn = lambda b, t, p, v: {**base(b, t, p, v), "render_ready": len(calls) > 1}
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1)])
    now = datetime.now(UTC)
    r1 = await desk.auto_cycle(now=now)
    assert r1["produced"]["code"] == "not_ready" and pub_log == [] and desk._load()["reels"] == []
    assert reel_finder.load_candidates(bot.db)[0]["status"] == "pending"
    await desk.auto_cycle(now=now + timedelta(minutes=3))
    assert len(pub_log) == 1


# ---------------------------------------------------------------- 한 주 요약 · 화면
async def test_weekly_summary_on_sunday_evening_once(bot: DealBot) -> None:
    desk = _desk(bot)
    desk.start_auto_cycle = lambda now=None: False
    sun = datetime(2027, 1, 3, 20, 30, tzinfo=KST).astimezone(UTC)
    assert reel_auto.maybe_weekly_summary(bot, sun - timedelta(hours=2)) == ""
    ran = await reel_auto.tick(bot, desk, now=sun)
    assert "reel_auto_week" in ran
    cat, line = bot.notifier.summaries[-1]  # type: ignore[attr-defined]
    assert cat == "reels_week" and "딜 릴스" in line and "DM" in line and "클릭" in line
    await reel_auto.tick(bot, desk, now=sun + timedelta(minutes=30))
    assert len(bot.notifier.summaries) == 1  # type: ignore[attr-defined]


def test_dashboard_js_auto_card_switch_and_takedown_route() -> None:
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "function renderAuto" in js and "완전 자동 켜짐" in js and "자동 끄기" in js and "auto_switch" in js
    assert "#\\/deal\\/takedown\\/" in js and "status: 'deleted'" in js and "W.confirm(" in js
    assert "autoOn ?" in js and "pt.auto_on" in js                                     # 켜지면 후보 표는 정보로만
    assert "OK (릴스 만들기 허락)" in js                                                 # 꺼지면 OK 단추 그대로


def test_config_yaml_has_auto_block() -> None:
    import yaml

    raw = yaml.safe_load((Path(__file__).resolve().parents[1] / "config.yaml").read_text(encoding="utf-8"))
    assert raw["deal_reel"]["auto"]["enabled"] is True and raw["deal_reel"]["auto"]["weekly_cap"] == 3
    assert json.dumps(raw["deal_reel"]["auto"]["find_times"]) == '["09:10", "14:10", "20:10"]'
