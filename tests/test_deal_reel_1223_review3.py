"""12/23 딜 릴스 3차 검수 고침 (주인 결정: 인스타는 공개·로그인 없이만, 막히면 재시도 없음 · 미리보기 뒤 발행):
(1) 인스타 주소는 릴스 코드로 맞춤 — /reels/·/p/·/tv/·/<계정>/reel/·m.·instagr.am·쿼리·# 로 모양만 바꿔도 '다시 받지 않음'
(2) 같은 인스타 후보를 동시에 두 번 받지 않음 — 보내기 전에 '받는 중' 표시 · 받다가 죽으면 실패로 (다시 안 보냄)
(3) 인스타 받기가 한 번 막히면 그날(앱 시간대)은 어떤 인스타 후보도 안 받음 · 딜 탭에 한 줄
(4) 게시물 번호는 숫자만  (5) 만든 때를 모르는 미리보기는 오래된 것  (6) 미리보기 뒤 발행은 코드 상수  (7) 카톡 예비는 reel_takedown 만
모두 가짜 쇼츠 서버·가짜 발행 (인스타 실제 요청 0 · 로그인 0)."""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from dash_helpers import get_json, post_json, session_headers
from dealbot.app import DealBot
from dealbot.config import DealReelConfig
from dealbot.dashboard import dealreel, reel_finder
from dealbot.dashboard.webapp import STATIC_DIR
from dealbot.notify import router as nrouter
from test_deal_reel_1223_review import (  # noqa: F401
    API,
    DEAL,
    IG_URL,
    _cand,
    _ok_shorts,
    _preview,
    _publisher,
    bot,
)

CODE = "CxAbc12345"
VARIANTS = [
    f"https://www.instagram.com/reels/{CODE}/",
    f"https://www.instagram.com/p/{CODE}/",
    f"https://www.instagram.com/tv/{CODE}/",
    f"https://www.instagram.com/hometips/reel/{CODE}",
    f"https://www.instagram.com/hometips/p/{CODE}/",
    f"https://m.instagram.com/reel/{CODE}/",
    f"https://instagram.com/reel/{CODE}",
    f"http://instagr.am/p/{CODE}/",
    f"https://www.instagram.com/reel/{CODE}/?igsh=MWx0abc&utm_source=ig_web_copy_link",
    f"https://www.instagram.com/reel/{CODE}/#comments",
    f"https://WWW.Instagram.COM/Reel/{CODE}/",
    f"https://m.instagram.com/hometips/reels/{CODE}/?hl=ko#x",
]


def _ig_cand(cid: str = "rc_ig1", **over: Any) -> dict[str, Any]:
    return _cand(cid, **{"video_id": "ig_" + CODE, "platform": "instagram", "channel_id": "ig:hometips", "source_url": IG_URL, **over})


def _boom(calls: list[Any]):  # type: ignore[no-untyped-def]
    def fake(_b: str, _t: str, payload: dict[str, Any], _vp: Any) -> dict[str, Any]:
        calls.append(payload.get("video_url"))
        raise RuntimeError("쇼츠 서버 응답 없음 (timeout)")

    return fake


# ---------------------------------------------------------------- (1) 주소 모양만 바꾼 같은 릴스
@pytest.mark.parametrize("variant", VARIANTS)
def test_instagram_url_variants_share_one_key(variant: str) -> None:
    assert dealreel._norm_source_url(variant) == dealreel._norm_source_url(IG_URL) == f"instagram.com/reel/{CODE.lower()}"


def test_other_instagram_reel_and_youtube_keys_are_untouched() -> None:
    assert dealreel._norm_source_url("https://www.instagram.com/reel/CxOther9999/") != dealreel._norm_source_url(IG_URL)
    assert dealreel._norm_source_url("https://www.instagram.com/hometips/") == "instagram.com/hometips"
    assert dealreel._norm_source_url("https://m.youtube.com/shorts/ytRack00001?x=1") == "youtube:ytRack00001"
    assert dealreel._norm_source_url("https://example.com/reel/CxAbc12345/") == "example.com/reel/cxabc12345"


@pytest.mark.parametrize("variant", VARIANTS)
async def test_failed_instagram_reel_is_refused_in_every_url_shape(bot: DealBot, variant: str) -> None:  # noqa: F811
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_ig_cand()])
    calls: list[Any] = []
    desk.shorts_call_fn = _boom(calls)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 502 and len(calls) == 1
    # 다음 날이 되어 '오늘 인스타 쉼'이 풀려도 · 후보 목록이 지워져도 — 실패 기록(릴스 코드)만으로 막힌다
    bot.db.kv_set(dealreel.KV_IG_STOP_DAY, "2026-01-01")
    reel_finder.save_candidates(bot.db, [])
    st, d, _ = await post_json(bot, f"{API}/make", {"deal": DEAL, "video_url": variant, "source_credit": "@hometips"}, h)
    assert st in (400, 409), d  # /tv/·http 는 주소 검사에서(400), 나머지는 '다시 받지 않음'(409)
    assert d["code"] in ("ig_no_retry", "bad_video_url") and len(calls) == 1
    assert desk._ig_fetch_blocked(variant) is True
    # 다른 모양으로 적힌 새 후보도 막힌다
    reel_finder.save_candidates(bot.db, [_ig_cand("rc_ig2", source_url=variant)])
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig2"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and len(calls) == 1


# ---------------------------------------------------------------- (2) 동시에 두 번 · 받다가 죽음
async def test_concurrent_instagram_fetch_reaches_shorts_server_once(bot: DealBot) -> None:  # noqa: F811
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_ig_cand(), _ig_cand("rc_ig2", source_url=f"https://m.instagram.com/hometips/reels/{CODE}/?x=1")])
    calls: list[dict[str, Any]] = []
    gate = threading.Event()
    marks: list[dict[str, str]] = []
    ok = _ok_shorts(calls)

    def slow(b: str, t: str, payload: dict[str, Any], vp: Any) -> dict[str, Any]:
        marks.append(json.loads(bot.db.kv_get(dealreel.KV_IG_FETCHING) or "{}"))  # 나가는 순간 표시는 이미 적혀 있다
        gate.wait(5)
        return ok(b, t, payload, vp)

    desk.shorts_call_fn = slow

    async def release() -> None:
        while not calls and not marks:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.05)
        gate.set()

    r1, r2, r3, _ = await asyncio.gather(
        post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h),
        post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h),
        post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig2"}, h),  # 같은 릴스, 다른 모양·다른 후보
        release(),
    )
    sts = sorted(r[0] for r in (r1, r2, r3))
    assert sts == [200, 409, 409] and len(calls) == 1, (r1, r2, r3)
    refused = [r[1] for r in (r1, r2, r3) if r[0] == 409]
    assert all(d["code"] in ("ig_fetching", "in_preview") for d in refused) and any(d["code"] == "ig_fetching" for d in refused)
    assert marks == [{f"instagram.com/reel/{CODE.lower()}": marks[0][f"instagram.com/reel/{CODE.lower()}"]}]
    # 끝나면 표시가 지워지고 · 거절된 후보는 실패로 적히지 않았다 · 오늘 인스타 쉼도 아님
    assert json.loads(bot.db.kv_get(dealreel.KV_IG_FETCHING) or "{}") == {} and desk._ig_inflight == set()
    by = {c["id"]: c for c in reel_finder.load_candidates(bot.db)}
    assert by["rc_ig1"]["status"] == "preview" and by["rc_ig2"]["status"] == "pending" and not by["rc_ig2"].get("manual_upload_needed")
    assert desk._ig_stopped_today() is False


async def test_instagram_fetch_that_died_midway_is_failed_for_good(bot: DealBot) -> None:  # noqa: F811
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_ig_cand(), _ig_cand("rc_ig9", video_id="ig_CxOther9999", source_url="https://www.instagram.com/reel/CxOther9999/")])
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _ok_shorts(calls)
    # 앞선 프로세스가 받다가 죽음: KV 에 '받는 중' 표시만 남고 이 프로세스는 받고 있지 않다
    key = dealreel._norm_source_url(IG_URL)
    bot.db.kv_set(dealreel.KV_IG_FETCHING, json.dumps({key: datetime.now(UTC).isoformat(timespec="seconds")}))
    assert desk._ig_inflight == set()
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and calls == []
    by = {c["id"]: c for c in reel_finder.load_candidates(bot.db)}
    assert by["rc_ig1"]["status"] == "failed" and by["rc_ig1"]["manual_upload_needed"] is True and "다시 받지 않아요" in by["rc_ig1"]["note"]
    assert key in json.loads(bot.db.kv_get(dealreel.KV_IG_FAILED_URLS)) and json.loads(bot.db.kv_get(dealreel.KV_IG_FETCHING)) == {}
    # 다른 모양으로도 · 다른 인스타 후보도(그날 쉼) 나가지 않는다
    st, d, _ = await post_json(bot, f"{API}/make", {"deal": DEAL, "video_url": f"https://m.instagram.com/p/{CODE}/?a=1", "source_credit": "@hometips"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and calls == []
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig9"}, h)
    assert st == 409 and d["code"] == "ig_day_stop" and calls == []


async def test_stale_fetching_mark_is_swept_when_the_tab_opens(bot: DealBot) -> None:  # noqa: F811
    reel_finder.save_candidates(bot.db, [_ig_cand()])
    bot.db.kv_set(dealreel.KV_IG_FETCHING, json.dumps({dealreel._norm_source_url(IG_URL): "2026-12-01T00:00:00+00:00"}))
    st, state, _ = await get_json(bot, f"{API}/state", session_headers(bot))
    c = next(x for x in state["candidates"] if x["id"] == "rc_ig1")
    assert st == 200 and c["status"] == "failed" and c["manual_upload_needed"] is True
    assert state["ig_day_stop"]["on"] is False  # 죽은 날이 오늘이 아니면 오늘은 쉬지 않는다 (그 주소만 영구 실패)


# ---------------------------------------------------------------- (3) 한 번 막히면 그날 인스타 쉼
async def test_one_blocked_instagram_fetch_stops_instagram_until_next_day(bot: DealBot) -> None:  # noqa: F811
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    other = "https://www.instagram.com/reel/CxOther9999/"
    reel_finder.save_candidates(bot.db, [_ig_cand(), _ig_cand("rc_ig2", video_id="ig_CxOther9999", source_url=other), _cand()])
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["ig_day_stop"] == {"on": False, "text": ""}
    calls: list[Any] = []
    desk.shorts_call_fn = _boom(calls)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 502 and len(calls) == 1 and desk._ig_stopped_today() is True
    # 다른 인스타 후보·직접 만들기도 오늘은 안 나간다 — 그 후보는 실패로 적지 않는다 (내일 받을 수 있음)
    desk.shorts_call_fn = _ok_shorts(calls)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig2"}, h)
    assert st == 409 and d["code"] == "ig_day_stop" and "내일" in d["text"] and len(calls) == 1
    st, d, _ = await post_json(bot, f"{API}/make", {"deal": DEAL, "video_url": "https://www.instagram.com/reel/CxThird7777/", "source_credit": "@x"}, h)
    assert st == 409 and d["code"] == "ig_day_stop" and len(calls) == 1
    c2 = next(c for c in reel_finder.load_candidates(bot.db) if c["id"] == "rc_ig2")
    assert c2["status"] == "pending" and not c2.get("manual_upload_needed")
    # 딜 탭에 한 줄
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["ig_day_stop"]["on"] is True and "내일" in state["ig_day_stop"]["text"] and "\n" not in state["ig_day_stop"]["text"]
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "data.ig_day_stop.on" in js and "dr-igstop" in js
    # 유튜브 후보는 그대로
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    assert st == 200 and d["preview"] is True and len(calls) == 2
    # 다음 날(앱 시간대)이 되면 다른 인스타 후보는 받을 수 있다 — 실패한 그 주소는 여전히 안 됨
    yesterday = (datetime.now(UTC) + timedelta(hours=9) - timedelta(days=1)).date().isoformat()
    bot.db.kv_set(dealreel.KV_IG_STOP_DAY, yesterday)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and len(calls) == 2
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig2"}, h)
    assert st == 200 and d["preview"] is True and len(calls) == 3


async def test_non_fetch_failure_does_not_stop_instagram_for_the_day(bot: DealBot) -> None:  # noqa: F811
    # 받기를 시도하지 않은 실패(주소 모양이 틀림)는 '오늘 인스타 쉼'을 켜지 않는다
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_ig_cand(source_url="https://www.instagram.com/stories/hometips/123/")])
    calls: list[Any] = []
    desk.shorts_call_fn = _ok_shorts(calls)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 400 and d["code"] == "bad_video_url" and calls == [] and desk._ig_stopped_today() is False


# ---------------------------------------------------------------- (4) 게시물 번호는 숫자만
def test_real_media_id_takes_only_digit_strings() -> None:
    assert dealreel.real_media_id("17900000000000001") == "17900000000000001" and dealreel.real_media_id(55500011) == "55500011"
    assert dealreel.real_media_id(" 18000000000000002 ") == "18000000000000002"
    for bad in ("", None, 0, "0", "reel_1766480000", "dry-run", "None", "abc", "179_000", "17900000000000001_555", "1.5", "-17", "１２３", "1" * 65, True, {"id": 1}):
        assert dealreel.real_media_id(bad) == "", bad


# ---------------------------------------------------------------- (5) 만든 때를 모르는 미리보기
def test_preview_with_missing_or_unreadable_created_at_is_too_old() -> None:
    old = dealreel.DealReelDesk._preview_too_old
    now = datetime.now(UTC)
    for bad in (None, "", "   ", "어제", "2026-13-45T00:00:00", 1766480000, [], "0000-00-00"):
        assert old({"created_at": bad}) is True, bad
    assert old({}) is True
    assert old({"created_at": (now - timedelta(hours=25)).isoformat()}) is True
    assert old({"created_at": (now - timedelta(hours=1)).isoformat(timespec="seconds")}) is False
    assert old({"created_at": (now - timedelta(hours=1)).isoformat().replace("+00:00", "Z")}) is False
    assert old({"created_at": (now - timedelta(hours=1)).replace(tzinfo=None).isoformat()}) is False  # 시간대 없는 글은 UTC 로


async def test_preview_without_created_at_is_not_published(bot: DealBot) -> None:  # noqa: F811
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)
    rid = await _preview(bot, h, "rc_yt1")
    for bad in (None, "", "모름"):
        doc = desk._load()
        for r in doc["reels"]:
            if r["id"] == rid:
                if bad is None:
                    r.pop("created_at", None)
                else:
                    r["created_at"] = bad
        desk._save(doc)
        st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
        assert st == 409 and d["code"] == "preview_stale" and pub_log == []


# ---------------------------------------------------------------- (6) 미리보기 뒤 발행은 코드 상수
async def test_preview_before_publish_is_a_code_constant(bot: DealBot) -> None:  # noqa: F811
    assert dealreel.PREVIEW_BEFORE_PUBLISH is True
    assert "preview_before_publish" not in DealReelConfig.model_fields  # 설정 칸이 없다
    assert not hasattr(DealReelConfig(**{"preview_before_publish": False}), "preview_before_publish")  # 옛 설정 줄은 읽지 않음
    src = (STATIC_DIR.parent / "dealreel.py").read_text(encoding="utf-8")
    assert '_opt("preview_before_publish")' not in src
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)
    st, d, _ = await post_json(bot, f"{API}/make", {"deal": DEAL, "video_url": "https://www.youtube.com/shorts/ytRack00001",
                                                    "source_credit": "@hometips", "auto_publish": True}, h)
    assert st == 200 and d["preview"] is True and d["published"] is False and pub_log == []
    res = await desk.make_and_autopublish(deal=DEAL, source_credit="@other", video_url="https://www.youtube.com/shorts/ytRack00002", auto_publish=True)
    assert res["ok"] is True and res["preview"] is True and res["published"] is False and pub_log == []
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["preview_before_publish"] is True


# ---------------------------------------------------------------- (7) 카톡 예비
def test_kakao_fallback_keeps_takedown_and_drops_unconfirmed() -> None:
    assert "reel_takedown" in nrouter.KAKAO_KINDS and "reel_unconfirmed" not in nrouter.KAKAO_KINDS
    assert "reel_unconfirmed" in nrouter.LOCAL_URGENT and nrouter.urgency("reel_unconfirmed") == "URGENT"  # 푸시는 그대로
