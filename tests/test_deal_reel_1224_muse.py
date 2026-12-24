"""12/24 주인 결정 (Muse 쇼핑 릴스 조사는 참고만 — 논리가 서는 것만):
두 형식(single·list) · 댓글 낱말(릴스마다 · '링크'도 받음) · 가격 확인 시각 · 캡션 첫 줄 광고 고지 · 해시태그 5개까지 ·
평소가는 30일 가격 기록이 있을 때만 · 리스트 DM 은 링크 3개 · 리스트는 하루 1편 · 후보 순서 가점.
모두 가짜 서버 (₩0 · 로그인 0 · 인스타·유튜브 실제 요청 0)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import dealreel, reel_copy, reel_finder
from dealbot.dashboard.webapp import STATIC_DIR
from dealbot.publisher import ig_dm

API = "/dashboard/api/dealreel"
SEEN = (datetime.now(UTC) - timedelta(hours=3)).isoformat(timespec="seconds")
DEC = datetime(2026, 12, 24, 3, 0, tzinfo=UTC)
JUL = datetime(2026, 7, 10, 3, 0, tzinfo=UTC)


def _deal(n: int, title: str, price: int, **over: Any) -> dict[str, Any]:
    base = {
        "deal_id": f"cp_m{n}", "product_id": f"coupang:m{n}", "title": title, "price": price, "regular_price": price,
        "mall": "쿠팡", "shop": "coupang", "link_url": f"https://link.coupang.com/a/bMuse{n}", "price_checked_at": SEEN,
    }
    base.update(over)
    return base


def _cand(n: int, title: str, price: int, **over: Any) -> dict[str, Any]:
    base = {
        "id": f"rc_m{n}", "video_id": f"ytMuse0000{n}", "platform": "youtube", "title": f"video {n}", "channel_title": f"Ch{n}",
        "channel_id": f"UCmuse{n}", "source_credit": f"@ch{n}", "source_url": f"https://www.youtube.com/shorts/ytMuse0000{n}",
        "score": 70.0 - n, "has_referral": True, "status": "pending", "note": "", "keyword": title.split()[-1],
        "created_at": SEEN, "deal": _deal(n, title, price),
    }
    base.update(over)
    return base


CANDS = [
    ("문틈 외풍 차단 문풍지 5m 2개", 9900),
    ("싱크대 물빠짐 수세미 거치대", 7900),
    ("욕실 무타공 코너 선반 2단", 12900),
]


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1224")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _new_shorts(calls: list[dict[str, Any]]):  # type: ignore[no-untyped-def]
    """새 판 쇼츠 서버 흉내 — 받은 형식·댓글 낱말을 그대로 돌려준다."""
    def fake(_base: str, _token: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        dur = 46.0 if payload.get("reel_format") == "list" else 18.0
        return {
            "ok": True, "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}.mp4", "duration_sec": dur,
            "rendered_price": f"{payload['price']:,}원", "reel_format": payload.get("reel_format", ""),
            "comment_keyword": payload.get("comment_keyword", ""),
            "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": dur}},
        }

    return fake


def _publisher(log: list[tuple[str, str]], media_id: int = 77700011):  # type: ignore[no-untyped-def]
    async def fake_publish(vurl: str, cap: str) -> SimpleNamespace:
        log.append((vurl, cap))
        return SimpleNamespace(ok=True, message_id=media_id + len(log))

    return fake_publish


# ---------------------------------------------------------------- 문구 규칙 (순수 함수)
def test_unit_count_only_when_unambiguous() -> None:
    assert reel_copy.parse_unit("문틈 외풍 차단 문풍지 5m 2개") == (2, "개")
    assert reel_copy.parse_unit("냉동 닭가슴살 스테이크 100g 30팩") == (30, "팩")
    assert reel_copy.parse_unit("물티슈 100매 x 10팩") == (0, "")       # 곱하기 꼴은 모름
    assert reel_copy.parse_unit("키친타월 2롤 150매") == (0, "")          # 개수가 둘이면 모름
    assert reel_copy.parse_unit("욕실 무타공 코너 선반 2단") == (0, "")
    assert reel_copy.parse_unit("기저귀 24개월 아기용") == (0, "")
    assert reel_copy.parse_unit("멀티탭 3구 2m") == (0, "")


def test_keyword_is_short_product_word_or_falls_back_to_link() -> None:
    assert reel_copy.pick_keyword({"title": "문틈 외풍 차단 문풍지 5m 2개"}) == "외풍"
    assert reel_copy.pick_keyword({"title": "페달 휴지통 20L"}) == "휴지통"
    assert reel_copy.pick_keyword({"title": "냉동 닭가슴살 스테이크 100g 30팩"}) == "닭가슴살"   # 꾸밈말(냉동)보다 물건 낱말
    assert reel_copy.pick_keyword({"title": "ABC Mini Projector X200"}, hint="미니 빔프로젝터") == "링크"   # 5자 넘는 낱말은 안 씀
    assert reel_copy.pick_keyword({"title": "ABC X200"}, hint="무선 청소기") == "청소기"
    assert reel_copy.pick_keyword({"title": "페달 휴지통 20L"}, override="쓰레기") == "쓰레기"
    assert reel_copy.pick_keyword({"title": "페달 휴지통"}, override="최저가") == "휴지통"                     # 못 쓰는 낱말은 버림
    for kw in ("외풍", "휴지통", "청소기"):
        assert reel_copy.KEYWORD_RE.fullmatch(kw)
        assert ig_dm.matches_dm_trigger(f"{kw}요", keyword=kw) and ig_dm.matches_dm_trigger("링크 주세요", keyword=kw)
    assert not ig_dm.matches_dm_trigger("예쁘네요", keyword="외풍")


def test_hook_uses_verified_facts_only() -> None:
    wind = {"title": "문틈 외풍 차단 문풍지 5m 2개", "price": 9900, "mall": "쿠팡"}
    assert reel_copy.hook_line(wind, now=DEC) == "겨울마다 반복되는 외풍"
    assert reel_copy.hook_line(wind, now=JUL) == "이건 할인율보다 개당 가격이 중요해요"     # 철이 아니면 겨울 말 안 씀
    assert reel_copy.hook_line({"title": "냉동 만두 30팩", "price": 29900, "mall": "쿠팡"}) == "이건 할인율보다 팩당 가격이 중요해요"
    rec = {"title": "페달 휴지통 20L", "price": 15000, "regular_price": 20000, "regular_price_source": "최근 30일 평소가",
           "price_history_count": 4, "mall": "쿠팡"}
    assert reel_copy.hook_line(rec) == "최근 30일 평균 20,000원, 지금 15,000원이에요"
    norec = {**rec, "regular_price_source": "쿠팡 표시가", "price_history_count": 0}
    assert reel_copy.hook_line(norec) == "쿠팡에서 휴지통 살 때 이 조건부터 보세요"                # 기록 없으면 '평소' 말 없음
    assert reel_copy.hook_line({"title": "ABC X200", "price": 1000, "mall": "쿠팡"}) == ""
    for d in (wind, rec, norec):
        assert "최저가" not in reel_copy.hook_line(d, now=DEC) and "써" not in reel_copy.hook_line(d, now=DEC)


def test_rank_boost_orders_but_never_filters() -> None:
    assert reel_copy.rank_boost({"title": "문풍지 외풍 차단"}, now=DEC) == 8.0
    assert reel_copy.rank_boost({"title": "문풍지 외풍 차단"}, now=JUL) == 0.0          # 철 지난 계절 문제는 가점 없음
    assert reel_copy.rank_boost({"title": "싱크대 수세미 거치대"}, now=JUL) == 6.0
    assert reel_copy.rank_boost({"title": "냉동 만두 30팩"}, now=JUL) == 6.0            # 개당 가격을 알 때만
    assert reel_copy.rank_boost({"title": "냉동 만두 1kg"}, now=JUL) == 0.0
    assert reel_copy.rank_boost({"title": "핸드크림 50ml"}, now=DEC) == 4.0 and reel_copy.rank_boost({"title": "핸드크림 50ml"}, now=JUL) == 0.0
    assert reel_copy.rank_boost({"title": "무선 이어폰", "price": 59000}, now=DEC) == 0.0   # 비싼 상품을 뒤로 미는 규칙은 넣지 않음(조사도 '추정')
    a = {"score": 70.0, "deal": {"title": "무선 이어폰"}}
    b = {"score": 66.0, "deal": {"title": "싱크대 수세미 거치대"}}
    assert reel_finder.rank_score(b) > reel_finder.rank_score(a) and b["score"] == 66.0


def test_caption_template_first_line_disclosure_and_five_hashtags() -> None:
    deal = {"title": "문틈 외풍 차단 문풍지 5m 2개", "price": 9900, "regular_price": 13000, "regular_price_source": "최근 30일 평소가",
            "price_history_count": 6, "mall": "쿠팡", "disclosure": "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따라 일정액의 수수료를 제공받습니다."}
    reel = {"reel_format": "single", "comment_keyword": "외풍", "price_checked_at": "2026-12-24T05:10:00+00:00", "deal": deal, "source_credit": "@ch1"}
    cap = dealreel.build_reel_caption(deal, source_credit="@ch1", reel=reel)
    lines = cap.splitlines()
    assert lines[0] == "광고 · 제휴 링크로 수수료를 받습니다"
    assert lines[1] == "문틈 외풍 차단 문풍지 5m 2개, 이 가격이면 확인할 만해요"
    assert lines[2] == "지금 9,900원, 개당 4,950원 · 12월 24일 14시 확인"
    assert "최근 30일 평균가 13,000원보다 3,100원 낮아요" in cap
    assert "댓글에 '외풍' 남기면 링크 보내드릴게요" in cap and "가격·재고는 변동될 수 있어요" in cap
    assert "영상: @ch1" in cap and "쿠팡 파트너스" in cap
    assert 1 <= cap.count("#") <= 5 and "최저가" not in cap and "평소가" not in cap
    # 가격 기록이 없으면 평소가·'확인할 만해요' 없이 지금 가격만
    cap2 = dealreel.build_reel_caption(deal, reel={**reel, "deal": {**deal, "regular_price_source": "쿠팡 표시가", "price_history_count": 0}})
    assert "평균가 13,000원" not in cap2 and "확인할 만해요" not in cap2 and "13,000" not in cap2
    assert cap2.splitlines()[1] == "문틈 외풍 차단 문풍지 5m 2개"


def test_dm_first_sentence_has_check_time_and_price() -> None:
    post = {"title": "문풍지 2개", "price": 9900, "regular_price": 13000, "link_url": "https://link.coupang.com/a/bMuse1",
            "price_checked_at": "2026-12-24T05:10:00+00:00", "disclosure": "쿠팡 파트너스 활동의 일환으로 수수료를 제공받습니다."}
    txt = ig_dm.build_dm_text(post, template_idx=3)
    assert txt.splitlines()[0] == "광고 · 제휴 링크예요. 12월 24일 14시 확인가 9,900원입니다. 가격·재고는 변동될 수 있어요."
    assert "subId=insta_dm" in txt and "평소" not in txt and "13,000" not in txt       # basis_ok 가 없으면 평소가 말 없음
    assert "최근 30일 평균가 13,000원보다 3,100원 낮아요" in ig_dm.build_dm_text({**post, "basis_ok": True})
    items = [{"title": f"상품{i}", "price": 1000 * i, "link_url": f"https://link.coupang.com/a/bMuse{i}"} for i in (1, 2, 3)]
    lst = ig_dm.build_dm_text({**post, "items": items})
    assert lst.splitlines()[0] == "광고 · 제휴 링크예요. 12월 24일 14시 확인가 기준 3가지입니다. 가격·재고는 변동될 수 있어요."
    assert all(f"/a/bMuse{i}" in lst for i in (1, 2, 3)) and len(lst) < 1000
    assert "품절" in ig_dm.build_dm_text(post, sold_out=True)                             # 품절 안내는 그대로
    assert all("최저가" not in t for t in ig_dm.DM_TEMPLATES)


# ---------------------------------------------------------------- single: 댓글 낱말·확인 시각이 릴스에 적히고 DM 에 걸림
async def test_single_reel_keeps_keyword_and_dm_accepts_keyword_and_link(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(1, *CANDS[0])])
    calls: list[dict[str, Any]] = []
    pub: list[tuple[str, str]] = []
    desk.shorts_call_fn = _new_shorts(calls)
    desk.publish_fn = _publisher(pub)

    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_m1"}, h)
    assert st == 200 and d["preview"] is True and pub == []
    p = calls[0]
    assert p["reel_format"] == "single" and p["comment_keyword"] == "외풍" and p["unit_count"] == 2 and p["unit_label"] == "개"
    assert p["price_checked_at"] == SEEN and p["regular_price_source"] == "쿠팡 표시가"       # 가격 기록 없음 → 쇼츠 서버가 평소가를 안 그림
    assert p["hook_text"] and "최저가" not in p["hook_text"]
    reel = d["reel"]
    assert reel["reel_format"] == "single" and reel["comment_keyword"] == "외풍" and reel["price_checked_at"] == SEEN
    cap = reel["caption"]
    assert cap.splitlines()[0] == "광고 · 제휴 링크로 수수료를 받습니다" and "'외풍'" in cap and "9,900원" in cap and cap.count("#") <= 5
    assert reel["qc_problems"] == [] and reel["price_check_age_h"] == 3

    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": reel["id"]}, h)
    assert st == 200 and d["dm_enabled"] is True, d
    assert pub[0][1].splitlines()[0] == "광고 · 제휴 링크로 수수료를 받습니다"
    post = ig_dm.get_dm_post(bot.db, d["media_id"])
    assert post is not None and post["keyword"] == "외풍" and post["price_checked_at"] == SEEN
    assert ig_dm.matches_dm_trigger("외풍", keyword=post["keyword"]) and ig_dm.matches_dm_trigger("링크", keyword=post["keyword"])
    assert ig_dm.build_dm_text(post).startswith("광고 · 제휴 링크예요. ") and "확인가 9,900원입니다" in ig_dm.build_dm_text(post)

    # 캡션을 고쳐 '최저가'를 넣거나 댓글 낱말을 빼면 발행이 막힌다
    reel_finder.save_candidates(bot.db, [_cand(2, *CANDS[1])])
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_m2"}, h)
    rid = d["reel"]["id"]
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid, "caption": d["reel"]["caption"] + "\n역대 최저가"}, h)
    assert st == 422 and "최저가" in d["text"]
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid, "caption": "광고 · 제휴 링크로 수수료를 받습니다\n7,900원"}, h)
    assert st == 422 and "댓글 낱말" in d["text"] and len(pub) == 1


async def test_old_shorts_server_keeps_legacy_link_keyword(bot: DealBot) -> None:
    """쇼츠 서버가 옛 판(답에 reel_format 없음)이면 영상에는 '링크'가 그려진다 → 기록·캡션·DM 도 '링크' (영상과 캡션이 어긋나지 않게)."""
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(1, *CANDS[0])])

    def old(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        return {"ok": True, "mp4_url": "/o/x.mp4", "duration_sec": 12.0, "rendered_price": f"{payload['price']:,}원",
                "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 12.0}}}

    desk.shorts_call_fn = old
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_m1"}, h)
    assert st == 200
    reel = d["reel"]
    assert reel["reel_format"] == "" and reel["comment_keyword"] == "링크" and "'링크'" in reel["caption"] and reel["qc_problems"] == []
    # 가격을 본 때를 모르는 딜은 형식 칸을 보내지 않는다 (확인 시각을 지어내지 않음)
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _new_shorts(calls)
    c = _cand(2, *CANDS[1])
    c.pop("created_at")
    c["deal"].pop("price_checked_at")
    reel_finder.save_candidates(bot.db, [c])
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_m2"}, h)
    assert st == 200 and "reel_format" not in calls[0] and "price_checked_at" not in calls[0] and d["reel"]["reel_format"] == ""


# ---------------------------------------------------------------- list: 딱 3개 · 링크 3개 DM · 하루 1편
async def test_list_reel_three_products_and_dm_sends_three_links(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(i + 1, *CANDS[i]) for i in range(3)])
    calls: list[dict[str, Any]] = []
    pub: list[tuple[str, str]] = []
    desk.shorts_call_fn = _new_shorts(calls)
    desk.publish_fn = _publisher(pub)

    st, d, _ = await get_json(bot, f"{API}/state", h)
    plan = d["format_plan"]
    assert plan["list_ready"] is True and len(plan["candidate_ids"]) == 3 and "리스트 릴스 1편" in plan["text"]

    st, d, _ = await post_json(bot, f"{API}/list_make", {}, h)
    assert st == 202 and d["status"] == "running"
    st2, d2, _ = await post_json(bot, f"{API}/list_make", {}, h)
    assert st2 == 409 and d2["code"] == "list_busy"                     # 만드는 중에 또 누르면 안 만듦
    await desk._list_task
    assert len(calls) == 1 and pub == []
    p = calls[0]
    assert p["reel_format"] == "list" and len(p["items"]) == 3 and "video_url" not in p
    assert all(it["video_url"].startswith("https://www.youtube.com/") and it["source_credit"] and it["price_checked_at"] == SEEN for it in p["items"])
    assert reel_copy.KEYWORD_RE.fullmatch(p["comment_keyword"])

    st, d, _ = await get_json(bot, f"{API}/state", h)
    assert d["list_job"]["state"] == "done" and d["format_plan"]["list_ready"] is False
    reel = next(r for r in d["reels"] if r["reel_format"] == "list")
    assert reel["status"] == "preview" and len(reel["items"]) == 3 and reel["qc_problems"] == [], reel["qc_problems"]
    cap = reel["caption"]
    assert cap.splitlines()[0] == "광고 · 제휴 링크로 수수료를 받습니다" and "3가지 링크를 DM" in cap and cap.count("#") <= 5
    assert all(f"{price:,}원" in cap for _t, price in CANDS) and all(f"@ch{i}" in cap for i in (1, 2, 3))
    assert all(c["status"] == "preview" for c in reel_finder.load_candidates(bot.db))

    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": reel["id"]}, h)
    assert st == 200 and d["dm_enabled"] is True, d
    post = ig_dm.get_dm_post(bot.db, d["media_id"])
    assert post is not None and len(post["items"]) == 3 and post["keyword"] == p["comment_keyword"]
    dm = ig_dm.build_dm_text(post)
    assert all(f"/a/bMuse{i}" in dm for i in (1, 2, 3)) and "3가지입니다" in dm.splitlines()[0]
    assert ig_dm.matches_dm_trigger("링크", keyword=post["keyword"]) and ig_dm.matches_dm_trigger(post["keyword"], keyword=post["keyword"])

    # 같은 날 리스트를 한 편 더는 안 됨 (만들기·발행 둘 다)
    st, d, _ = await post_json(bot, f"{API}/list_make", {}, h)
    assert st == 429 and d["code"] == "list_today"
    st, d, _ = await get_json(bot, f"{API}/state", h)
    assert d["format_plan"]["today"] == {"list": 1, "single": 0} and d["daily_cap"]["used"] == 1


async def test_list_needs_three_youtube_candidates_with_referral(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _new_shorts(calls)
    two = [_cand(i + 1, *CANDS[i]) for i in range(2)]
    ig = _cand(3, *CANDS[2], platform="instagram", video_id="ig_Cx1", source_url="https://www.instagram.com/reel/CxMuse3/")
    reel_finder.save_candidates(bot.db, two + [ig])
    st, d, _ = await get_json(bot, f"{API}/state", h)
    assert d["format_plan"]["list_ready"] is False and "한 상품 릴스 2편" in d["format_plan"]["text"]
    st, d, _ = await post_json(bot, f"{API}/list_make", {}, h)
    assert st == 400 and d["code"] == "list_need_three"
    # 인스타 후보를 손으로 끼워도 안 됨 · 레퍼럴 없는 상품(다이소 등)도 안 됨 — 쇼츠 서버 호출 0
    res = await desk.make_list(two + [ig])
    assert res["ok"] is False and res["code"] == "list_no_instagram"
    noref = _cand(3, *CANDS[2])
    noref["deal"]["link_url"] = "https://www.daisomall.co.kr/pd/pdr/SCR_PDR_0001?pdNo=1"
    res = await desk.make_list(two + [noref])
    assert res["ok"] is False and res["code"] == "no_referral" and calls == []
    # 옛 판 쇼츠 서버는 리스트를 못 만든다 → 기록을 남기지 않음
    desk.shorts_call_fn = lambda *_a: {"ok": True, "mp4_url": "/o/x.mp4", "duration_sec": 12.0}
    res = await desk.make_list(two + [_cand(3, *CANDS[2])])
    assert res["ok"] is False and res["code"] == "list_unsupported"
    st, d, _ = await get_json(bot, f"{API}/state", h)
    assert d["reels"] == []


async def test_reporting_list_reel_blocks_all_three_sources(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(i + 1, *CANDS[i]) for i in range(3)])
    desk.shorts_call_fn = _new_shorts([])
    res = await desk.make_list(reel_finder.load_candidates(bot.db), title="정리 3가지", keyword="정리")
    assert res["ok"] is True, res
    st, d, _ = await post_json(bot, f"{API}/status", {"reel_id": res["reel_id"], "status": "reported", "reason": "저작권 신고"}, h)
    assert st == 200
    credits = {r["credit"] for r in d["reported_sources"]}
    assert credits == {"@ch1", "@ch2", "@ch3"}
    assert all(c["status"] == "skipped" for c in reel_finder.load_candidates(bot.db))


def test_screen_shows_plan_keyword_and_list_button() -> None:
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    for needle in ("format_plan", "list_make", "리스트 릴스 만들기 (3개)", "comment_keyword", "price_check_age_h", "list_job"):
        assert needle in js
    assert "innerHTML" not in js
