"""딜 릴스 상품 고르는 새 기준 + 주인 OK 문 (주인 12/25 14:2x — 보드 '쇼핑 릴스 상품 기준 다시 바뀜').

① 짜증 하나 ② 후기 수백~수천·평점 높음 ③ 3초 안에 '오' ④ 믿을 만한 이름·판매처, 1~7만 원 ⑤ 조잡·장난감·과장 제외
⑥ 깨끗한 공식·사용 영상(앞단 낱말 거르기) · 주 2~3개(한 주 OK 3개까지) · 후보 표를 주인에게 먼저 — OK 전에는 릴스 안 만듦.
모두 가짜 (쿠팡·유튜브·인스타·쇼츠 서버 실제 요청 0)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import reel_copy, reel_finder, reel_pick
from dealbot.dashboard.webapp import STATIC_DIR

pytestmark = pytest.mark.pick_gate

API = "/dashboard/api/dealreel"
SEEN = (datetime.now(UTC) - timedelta(hours=2)).isoformat(timespec="seconds")


def _deal(n: int, title: str, price: int, **over: Any) -> dict[str, Any]:
    base = {
        "deal_id": f"cp_p{n}", "product_id": f"coupang:p{n}", "title": title, "price": price, "regular_price": price,
        "mall": "쿠팡", "shop": "coupang", "link_url": f"https://link.coupang.com/a/bPick{n}", "price_checked_at": SEEN,
        "is_rocket": True, "rating": 4.7, "review_count": 1800,
    }
    base.update(over)
    return base


def _cand(n: int, title: str = "필립스 전동 청소솔 욕실 물때 제거", price: int = 29900, *,
          video_title: str = "Electric spin scrubber demo - bathroom mold before and after",
          deal_over: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    base = {
        "id": f"rc_p{n}", "video_id": f"ytPick0000{n}", "platform": "youtube", "title": video_title,
        "description": "Official demo", "channel_title": f"Brand{n}", "channel_id": f"UCpick{n}", "source_credit": f"@brand{n}",
        "source_url": f"https://www.youtube.com/shorts/ytPick0000{n}", "score": 70.0, "has_referral": True,
        "status": "pending", "note": "", "keyword": "전동 청소솔", "video_category": "cleaning", "created_at": SEEN,
        "deal": _deal(n, title, price),
    }
    base["deal"].update(deal_over or {})
    base.update(over)
    return base


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1228")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _shorts(calls: list[dict[str, Any]]):  # type: ignore[no-untyped-def]
    def fake(_base: str, _token: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {"ok": True, "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}.mp4", "duration_sec": 18.0,
                "rendered_price": f"{payload['price']:,}원", "reel_format": payload.get("reel_format", ""),
                "comment_keyword": payload.get("comment_keyword", ""),
                "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 18.0}}}

    return fake


# ---------------------------------------------------------------- 기준 (순수 함수)
def test_good_candidate_passes_all_six_checks() -> None:
    pk = reel_pick.evaluate(_cand(1))
    assert pk["ok"] is True and pk["excluded"] == [] and pk["score"] >= reel_pick.MIN_TABLE_SCORE
    ch = pk["checks"]
    assert ch["problem"]["ok"] is True and "물때" in ch["problem"]["text"]
    assert ch["wow"]["ok"] is True and ch["price"]["ok"] is True and "29,900원" in ch["price"]["text"]
    assert ch["verified"]["ok"] is True and "후기 1,800개" in ch["verified"]["text"] and "평점 4.7" in ch["verified"]["text"]
    assert ch["trust"]["ok"] is True and "로켓배송" in ch["trust"]["text"]
    assert ch["video"]["ok"] is True


@pytest.mark.parametrize(("over", "why"), [
    ({"title": "피젯 스피너 장난감 세트"}, "조잡·장난감"),
    ({"title": "기적의 얼룩 제거 스프레이"}, "과장 광고"),
    ({"title": "역대 최저가 욕실 청소솔"}, "과장 광고"),
    ({"price": 8900}, "1~7만 원대 밖"),
    ({"price": 89000}, "1~7만 원대 밖"),
    ({"review_count": 40}, "후기 적음"),
    ({"review_count": 600}, "후기 적음"),                       # 벤치마크 기본 1,000개 이상
    ({"title": "3in1 전동 청소솔 다기능"}, "한 물건 여러 기능"),
    ({"title": "올인원 욕실 청소솔", "is_rocket": False}, "한 물건 여러 기능"),
    ({"title": "무브랜드 욕실 물때 청소솔 벌크", "is_rocket": False}, "브랜드·판매처 못 믿음"),
    ({"title": "병행수입 욕실 물때 청소솔"}, "브랜드·판매처 못 믿음"),
    ({"rating": 4.1}, "평점 낮음"),
    ({"link_url": "https://www.daisomall.co.kr/pd/pdr/SCR_PDR_0001?pdNo=1"}, "주인 레퍼럴 링크 없음"),
])
def test_hard_excludes(over: dict[str, Any], why: str) -> None:
    pk = reel_pick.evaluate(_cand(1, deal_over=over))
    assert pk["ok"] is False and any(why in x for x in pk["excluded"]), pk["excluded"]


def test_video_and_category_excludes() -> None:
    loud = reel_pick.evaluate(_cand(1, video_title="Funny prank with spin scrubber"))
    assert loud["ok"] is False and any("요란한 영상" in x or "조잡" in x for x in loud["excluded"])
    meme = reel_pick.evaluate(_cand(1, video_title="TikTok made me buy this scrubber"))
    assert meme["ok"] is False and meme["checks"]["video"]["ok"] is False
    food = reel_pick.evaluate(_cand(1, title="닭가슴살 스테이크 30팩", video_category="food"))
    assert food["ok"] is False and any("먹거리" in x for x in food["excluded"])
    fashion = reel_pick.evaluate(_cand(1, title="기모 후드티", video_category="fashion"))
    assert fashion["ok"] is False and any("옷" in x for x in fashion["excluded"])


def test_unknown_reviews_need_owner_check_and_mainstream_flag() -> None:
    pk = reel_pick.evaluate(_cand(1, deal_over={"rating": None, "review_count": None}))
    assert pk["ok"] is True and pk["checks"]["verified"]["ok"] is None
    assert "확인 필요" in pk["checks"]["verified"]["text"]
    big = reel_pick.evaluate(_cand(1, deal_over={"review_count": 85000}))
    assert "이미 다 아는 물건일 수 있음" in big["flags"]
    plain = reel_pick.evaluate(_cand(1, title="스테인리스 컵", video_title="cup", deal_over={"is_rocket": False, "rating": None,
                                                                                         "review_count": None},
                                     description="", keyword="컵", video_category="kitchen", score=10))
    assert plain["ok"] is False and not any("브랜드·판매처" in x for x in plain["excluded"])   # 12/28: 모름은 안 뺌
    assert plain["checks"]["trust"]["ok"] is None and any("기준 점수 낮음" in x for x in plain["excluded"])
    plain2 = reel_pick.evaluate(plain_c := _cand(1, title="스테인리스 컵", video_title="cup", description="", keyword="컵",
                                                 video_category="kitchen", score=10,
                                                 deal_over={"rating": None, "review_count": None}))
    assert plain2["ok"] is False and any("기준 점수 낮음" in x for x in plain2["excluded"]), plain_c


def test_annotate_keeps_owner_decisions_and_gate() -> None:
    cs = [_cand(1), _cand(2, deal_over={"price": 5000}), _cand(3, pick_state="approved"), _cand(4, status="waiting")]
    assert reel_pick.annotate(cs) is True
    assert [c.get("pick_state") for c in cs] == ["table", "excluded", "approved", None]
    assert reel_pick.annotate(cs) is False                      # 두 번째는 바뀐 것 없음
    assert [reel_pick.gate_ok(c) for c in cs[:3]] == [False, False, True]
    # 리스트 계획도 OK 한 후보만 쓴다
    assert reel_copy.plan_list(cs)["available"] == 1


def test_week_key_and_cap_text() -> None:
    mon = datetime(2026, 12, 27, 15, 30, tzinfo=UTC)   # KST 12/28(월) 00:30
    sun = datetime(2026, 12, 27, 14, 30, tzinfo=UTC)   # KST 12/27(일) 23:30
    assert reel_pick.week_key(mon) != reel_pick.week_key(sun)
    assert reel_pick.week_range_text(mon) == "12/28~1/3"
    assert "3개까지" in reel_pick.CAP_NOTE and "2~3" in reel_pick.CAP_NOTE


def test_share_target_only_links_to_approved_candidates(bot: DealBot) -> None:
    reel_finder.save_candidates(bot.db, [_cand(1, pick_state="table"), _cand(2, pick_state="excluded")])
    assert reel_finder.match_shared_to_candidate(bot.db, candidate_id="rc_p1") is None
    reel_finder.save_candidates(bot.db, [_cand(1, pick_state="table"), _cand(2, pick_state="approved")])
    hit = reel_finder.match_shared_to_candidate(bot.db, candidate_id="rc_p1")
    assert hit is not None and hit["id"] == "rc_p2"


# ---------------------------------------------------------------- 대시보드: 후보 표 → OK → 그 뒤에만 릴스
async def test_table_first_then_owner_ok_then_reel(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _shorts(calls)
    reel_finder.save_candidates(bot.db, [
        _cand(1),
        _cand(2, title="자석 양념통 선반 조셉조셉", keyword="양념통 선반", video_category="kitchen",
              video_title="Magnetic spice rack how to use - no more clutter", channel_id="UCpick2"),
        _cand(3, title="코멧 무선 센서등 3개", keyword="센서등", video_category="lighting",
              video_title="Motion sensor light demo - instantly lights up dark closet"),
        _cand(4, title="어린이 슬라임 장난감", price=12000),
        _cand(5, title="보풀제거기 탐사", keyword="보풀 제거기", video_title="lint remover before and after demo", price=19900),
    ])

    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert st == 200
    pt = state["pick_table"]
    ids = [r["id"] for r in pt["rows"]]
    assert "rc_p4" not in ids and set(ids) == {"rc_p1", "rc_p2", "rc_p3", "rc_p5"}
    assert pt["approved_week"] == 0 and pt["cap"] == 3 and pt["target"] == "2~3" and pt["excluded_n"] >= 1
    assert "조잡·장난감" in pt["excluded_text"] and len(pt["criteria"]) == 6
    assert all(set(r["checks"]) == {"problem", "verified", "wow", "trust", "price", "video", "source", "fresh"}
               for r in pt["rows"])
    assert all(r["checks"]["fresh"]["ok"] is None for r in pt["rows"])     # 큰 계정이 최근 다뤘는지는 모름
    r1 = next(r for r in pt["rows"] if r["id"] == "rc_p1")
    assert r1["facts"] == {"review_count": 1800, "rating": 4.7, "brand": "필립스", "is_rocket": True,
                           "channel_country": "", "channel_subs": None}
    assert r1["checks"]["source"]["ok"] is None and r1["channel_text"] == "채널 국가 모름 · 구독자 모름"
    assert "후기 1,000개 이상" in pt["criteria"][1] and "10,000~70,000원" in pt["criteria"][3]
    assert "최저가" not in str(pt)
    by_id = {c["id"]: c for c in state["candidates"]}
    assert by_id["rc_p1"]["pick_state"] == "table" and by_id["rc_p4"]["pick_state"] == "excluded"

    # OK 전: 받기·올리기·리스트 모두 거절 (후보를 '실패'로 적지 않음 · 쇼츠 서버 요청 0)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_p1"}, h)
    assert st == 409 and d["code"] == "pick_not_approved" and calls == []
    st, d, _ = await post_json(bot, f"{API}/candidate_upload", {"candidate_id": "rc_p1", "upload_id": "dr_abcdefabcdef"}, h)
    assert st == 409 and d["code"] == "pick_not_approved"
    st, d, _ = await post_json(bot, f"{API}/list_make", {"candidate_ids": ["rc_p1", "rc_p2", "rc_p3"]}, h)
    assert st == 409 and d["code"] == "pick_not_approved"
    c1 = next(c for c in reel_finder.load_candidates(bot.db) if c["id"] == "rc_p1")
    assert c1["status"] == "pending" and c1["pick_state"] == "table"

    # 기준 밖 후보는 OK 도 안 됨
    st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": "rc_p4"}, h)
    assert st == 409 and d["code"] == "pick_not_in_table" and "조잡" in d["text"]

    # 주인 OK → 그 뒤에 받기 → 미리보기 (발행은 여전히 주인이 누름)
    st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": "rc_p1"}, h)
    assert st == 200 and d["pick_state"] == "approved" and d["approved_week"] == 1
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_p1"}, h)
    assert st == 200 and d["preview"] is True and len(calls) == 1
    cap = d["reel"]["caption"]
    assert cap.splitlines()[0] == "광고 · 제휴 링크로 수수료를 받습니다" and "최저가" not in cap

    # 한 주 OK 3개까지 (주 2~3개)
    for cid in ("rc_p2", "rc_p3"):
        st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": cid}, h)
        assert st == 200
    st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": "rc_p5"}, h)
    assert st == 429 and d["code"] == "pick_week_cap" and "3개까지" in d["text"]
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["pick_table"]["cap_full"] is True and state["pick_table"]["approved_week"] == 3

    # 빼기 → 표에서 내려감
    st, d, _ = await post_json(bot, f"{API}/pick_skip", {"candidate_id": "rc_p5"}, h)
    assert st == 200 and d["pick_state"] == "skipped"
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert "rc_p5" not in [r["id"] for r in state["pick_table"]["rows"]]


async def test_share_match_refuses_unapproved_after_annotate(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _shorts(calls)
    reel_finder.save_candidates(bot.db, [_cand(1)])
    reel_pick.annotate(cands := reel_finder.load_candidates(bot.db))
    reel_finder.save_candidates(bot.db, cands)
    cand = reel_finder.match_shared_to_candidate(bot.db, candidate_id="rc_p1")
    assert cand is None and calls == []


async def test_refresh_marks_new_finds_for_table(bot: DealBot) -> None:
    async def fake_yt() -> list[dict[str, Any]]:
        return [{
            "video_id": "ytFind00001", "platform": "youtube", "title": "Electric spin scrubber demo - mold before and after",
            "description": "official demo", "channel_title": "BrandX", "source_credit": "@brandx",
            "source_url": "https://www.youtube.com/shorts/ytFind00001", "views": 300_000, "likes": 9000, "comments": 200,
            "days_old": 4.0, "duration_sec": 15.0, "region": "global", "score": 80.0,
        }]

    async def fake_match(_bot: Any, kw: str, **_kw: Any) -> tuple[dict[str, Any], str]:
        return _deal(9, "필립스 전동 청소솔 욕실", 29900), ""

    res = await reel_finder.refresh_candidates(bot, youtube_fetch_fn=fake_yt, match_fn=fake_match)
    assert res["added"] == 1 and "새 기준 표 1개" in res["summary_text"]
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["pick_state"] == "table" and c["pick"]["ok"] is True and c["description"] == "official demo"
    assert reel_pick.gate_ok(c) is False


def test_dashboard_js_shows_table_and_hides_unapproved_cards() -> None:
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "renderPickTable" in js and "pick_approve" in js and "pick_skip" in js
    assert "c.pick_state == null || c.pick_state === 'approved'" in js
    assert "OK (릴스 만들기 허락)" in js and "최저가" not in js.split("renderPickTable")[1][:4000]


def test_queries_point_to_clean_demo_videos() -> None:
    qs = (*reel_finder.GLOBAL_VIRAL_QUERIES, *reel_finder.KR_VIRAL_QUERIES)
    assert sum(1 for q in qs if any(w in q.lower() for w in ("demo", "how to use", "before and after", "사용법", "전후", "설치"))) == len(qs)
    for q in qs:
        assert reel_finder.is_compilation_video(q) is False


def test_numbers_come_from_config(bot: DealBot) -> None:
    """기준 숫자는 설정 deal_reel.pick (기본값 = 12/28 벤치마크 · 주인 확정 전)."""
    cfg = reel_pick.cfg_from(bot)
    assert cfg["min_reviews"] == 1000 and cfg["min_rating"] == 4.5 and (cfg["price_min"], cfg["price_max"]) == (10000, 70000)
    assert cfg["weekly_cap"] == 3 and cfg["weekly_target"] == "2~3" and cfg["require_brand_seller"] and cfg["one_function"]
    c = _cand(1, deal_over={"review_count": 600})
    assert reel_pick.evaluate(c, cfg)["ok"] is False
    bot.settings.deal_reel.pick.min_reviews = 500
    cfg2 = reel_pick.cfg_from(bot)
    assert reel_pick.evaluate(c, cfg2)["ok"] is True
    cs = [c]
    reel_pick.annotate(cs, cfg)
    assert cs[0]["pick_state"] == "excluded"
    assert reel_pick.annotate(cs, cfg2) is True and cs[0]["pick_state"] == "table"   # 설정이 바뀌면 다시 매김
    bot.settings.deal_reel.pick.price_max = 20000
    assert any("1~2만 원대 밖" in x for x in reel_pick.evaluate(c, reel_pick.cfg_from(bot))["excluded"])
    assert "2개까지" in reel_pick.cap_note({"weekly_cap": 2})


async def test_weekly_cap_from_config(bot: DealBot) -> None:
    bot.settings.deal_reel.pick.weekly_cap = 1
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, channel_id="UCx2")])
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["pick_table"]["cap"] == 1
    st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": "rc_p1"}, h)
    assert st == 200 and d["cap"] == 1
    st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": "rc_p2"}, h)
    assert st == 429 and "1개까지" in d["text"]


# ---------------------------------------------------------------- 12/28 주인 '후보 0개 · 브랜드·판매처 확인 안 됨 25'
def test_unknown_brand_goes_to_table_with_question_mark() -> None:
    """쿠팡 검색 API 엔 브랜드가 거의 없다 — 모르면 빼지 않고 ④ '?' (OK 때 주인이 봄)."""
    c = _cand(1, title="욕실 물때 청소솔 전동", deal_over={"is_rocket": False})
    pk = reel_pick.evaluate(c)
    assert pk["ok"] is True and pk["excluded"] == [], pk
    assert pk["checks"]["trust"]["ok"] is None and "확인 필요" in pk["checks"]["trust"]["text"]
    cs = [c]
    reel_pick.annotate(cs)
    assert cs[0]["pick_state"] == "table" and reel_pick.gate_ok(cs[0]) is False   # OK 문은 그대로


def test_old_brand_exclusion_is_reevaluated() -> None:
    """옛 판(ver 2)에서 '브랜드·판매처 확인 안 됨'으로 빠진 후보도 다시 매겨 표로."""
    c = _cand(1, title="욕실 물때 청소솔 전동", deal_over={"is_rocket": False}, pick_state="excluded",
              pick={"ver": 2, "ok": False, "excluded": ["브랜드·판매처 확인 안 됨"]})
    assert reel_pick.annotate([c]) is True and c["pick_state"] == "table" and c["pick"]["ver"] == reel_pick.PICK_VER


@pytest.mark.parametrize("title", ["무브랜드 욕실 청소솔 물때", "리퍼 상품 전동 청소솔 물때", "중국 직배송 물때 청소솔", "generic brand spin scrubber 물때"])
def test_explicit_bad_seller_signal_excludes(title: str) -> None:
    pk = reel_pick.evaluate(_cand(1, title=title))
    assert pk["ok"] is False and any(x.startswith("브랜드·판매처 못 믿음") for x in pk["excluded"]), pk["excluded"]
    assert pk["checks"]["trust"]["ok"] is False
    # 설정으로 끄면 표시만 (✗) 하고 빼지 않음
    pk2 = reel_pick.evaluate(_cand(1, title=title), {"require_brand_seller": False})
    assert not any("브랜드·판매처" in x for x in pk2["excluded"]) and pk2["checks"]["trust"]["ok"] is False


def test_unknown_reviews_and_rating_stay_in_table() -> None:
    pk = reel_pick.evaluate(_cand(1, title="욕실 물때 청소솔 전동", deal_over={"is_rocket": False, "rating": None, "review_count": None}))
    assert pk["ok"] is True and pk["checks"]["verified"]["ok"] is None and pk["checks"]["trust"]["ok"] is None


def test_table_orders_by_checks_and_reasons_sum_to_total(bot: DealBot) -> None:
    good = _cand(1)                                                             # ✓ 많음
    unknown = _cand(2, title="욕실 물때 청소솔 전동", deal_over={"is_rocket": False, "rating": None, "review_count": None},
                    score=100.0)                                                # ✓ 적음 (② ④ '?')
    cands = [unknown, good]
    # 뺀 후보: 까닭 8종류 이상 → 6개 + '그 밖'
    bad_overs: list[dict[str, Any]] = [
        {"deal_over": {"price": 100000}}, {"deal_over": {"price": 99800}}, {"deal_over": {"price": 5000}},
        {"deal_over": {"review_count": 300}}, {"deal_over": {"rating": 3.9}}, {"title": "피젯 장난감 청소솔"},
        {"title": "기적의 물때 제거"}, {"title": "3in1 물때 청소솔"}, {"video_title": "funny prank scrubber"},
        {"video_category": "other"}, {"title": "무브랜드 물때 청소솔"},
        {"deal_over": {"link_url": "https://www.daisomall.co.kr/pd/pdr/SCR_PDR_0001?pdNo=1"}},
    ]
    for i, ov in enumerate(bad_overs, start=10):
        cands.append(_cand(i, **ov))
    for i in range(20, 27):                                                     # 표 6줄 상한 확인용
        cands.append(_cand(i))
    reel_pick.annotate(cands)
    pt = reel_pick.build_table(cands, bot.db)
    assert len(pt["rows"]) == reel_pick.TABLE_SIZE
    oks = [r["ok_n"] for r in pt["rows"]]
    assert oks == sorted(oks, reverse=True)
    assert pt["excluded_n"] == len(bad_overs) == sum(pt["excluded_counts"].values())
    assert pt["excluded_counts"]["가격 1~7만 원대 밖"] == 3                       # 가격마다 따로 세지 않음
    assert "그 밖" in pt["excluded_text"]
    import re as _re
    total = sum(int(n) for n in _re.findall(r"(\d+)(?=\(|\s*·|$)", _re.sub(r"\(.*?\)", "", pt["excluded_text"])))
    assert total == pt["excluded_n"], pt["excluded_text"]
    # ✓ 적은 후보는 표에서 ✓ 많은 후보 뒤
    small = reel_pick.build_table([unknown, good], bot.db)
    assert [r["id"] for r in small["rows"]] == ["rc_p1", "rc_p2"]


# ---------------------------------------------------------------- 12/28 22:4x 출처 채널 · 영상·상품 물건 종류
# 주인: "왜 자꾸 인도 영상만 떠 · 신빙성이 없는데" + 핸드 청소기 상품 ↔ 'Mini floor scrubbing machine' 영상 짝.
ROMIN = "2세대 ROMIN 무선 미니 청소기 에어건 진공 핸드청소기 소형 저렴한 원룸 머리카락 핸디, [2세대] RO"


def test_owner_pair_hand_vacuum_vs_floor_scrubber_is_rejected() -> None:
    c = _cand(1, title=ROMIN, price=33450, video_title="Mini floor scrubbing machine #shorts", description="",
              keyword="미니 바닥 청소기", channel_title="Amit K Solution", source_credit="@amitksolution",
              deal_over={"rating": None, "review_count": None, "is_rocket": False})
    pk = reel_pick.evaluate(c)
    assert pk["ok"] is False
    assert any("영상·상품 물건 다름" in x and "물걸레" in x for x in pk["excluded"]), pk["excluded"]
    assert any("출처 채널 신뢰 낮음" in x for x in pk["excluded"]), pk["excluded"]
    assert pk["checks"]["source"]["ok"] is False
    # 출처가 괜찮아도 물건이 다르면 뺀다
    c2 = {**c, "channel_title": "Clean Lab", "source_credit": "@cleanlab", "channel_country": "US", "channel_subs": 250000}
    pk2 = reel_pick.evaluate(c2)
    assert pk2["ok"] is False and pk2["excluded"][0].startswith("영상·상품 물건 다름")
    # 찾기 단계(쿠팡 검색 결과 거르기)에서도 같은 짝은 불일치
    assert reel_finder.categories_compatible("cleaning", ROMIN, video_kw="미니 바닥 청소기",
                                             video_title="Mini floor scrubbing machine #shorts") is False
    assert reel_finder.categories_compatible("cleaning", ROMIN, video_kw="핸디 청소기",
                                             video_title="Cordless handheld vacuum demo - pet hair in seconds") is True
    # 같은 물건이면 통과
    ok = reel_pick.evaluate({**c2, "title": "Cordless handheld vacuum demo - pet hair in seconds"})
    assert not any("물건 다름" in x for x in ok["excluded"])


@pytest.mark.parametrize(("video", "product", "same"), [
    ("Mini floor scrubbing machine #shorts", ROMIN, False),
    ("Wet dry vacuum mop demo", "무선 핸디청소기 미니", False),
    ("Robot vacuum before and after", "무선 핸디청소기 미니", False),
    ("Lint remover before and after demo", "무선 핸디청소기", False),
    ("Humidifier how to use", "미니 제습기 원룸", False),
    ("Vegetable chopper demo", "스텐 채칼 슬라이서", False),
    ("Electric spin scrubber demo - bathroom mold", "필립스 전동 청소솔 욕실", True),
    ("Cordless handheld vacuum demo", "무선 미니 청소기 핸디", True),
    ("Spin mop demo - no more back pain", "회전 물걸레 청소기 밀대", True),
    ("Motion sensor light demo", "무선 센서등", True),          # 종류를 못 잡으면 막지 않음 (원래 갈래 검사가 맡음)
])
def test_product_type_pairs(video: str, product: str, same: bool) -> None:
    assert (reel_pick.types_mismatch(video, product) is None) is same, (reel_pick.product_types(video),
                                                                     reel_pick.product_types(product))


def test_longer_cue_masks_generic_one() -> None:
    assert reel_pick.product_types("물걸레 청소기 회전") == {"mop_scrubber"}
    assert reel_pick.product_types("로봇청소기 물걸레") == {"robot_vacuum", "mop_scrubber"}
    assert reel_pick.product_types("Electric spin scrubber") == {"cleaning_brush"}
    assert reel_pick.product_types(ROMIN) == {"vacuum", "air_duster"}


def test_source_channel_country_and_trust() -> None:
    base = _cand(1, channel_title="Home Lab", source_credit="@homelab", score=0, deal_over={"is_rocket": False})
    us = reel_pick.evaluate({**base, "channel_country": "US", "channel_subs": 150000})
    none = reel_pick.evaluate(base)
    assert us["ok"] is True and us["checks"]["source"]["ok"] is True and "채널 국가 US" in us["checks"]["source"]["text"]
    assert "구독자 15만" in us["checks"]["source"]["text"] and us["score"] > none["score"]
    assert none["checks"]["source"]["ok"] is None and none["ok"] is True       # 모르면 '?' (빼지 않음)
    kr = reel_pick.evaluate({**base, "channel_country": "kr", "channel_subs": 3000})
    assert kr["checks"]["source"]["ok"] is True
    out = reel_pick.evaluate({**base, "channel_country": "IN", "channel_subs": 900000})
    assert out["ok"] is False and any("국가 설정 밖(IN" in x for x in out["excluded"])
    assert "공식·신뢰 채널 우선" in out["excluded"][-1]
    soft = reel_pick.evaluate({**base, "channel_country": "IN", "channel_subs": 900000}, {"source_country_strict": False})
    assert soft["ok"] is True and soft["checks"]["source"]["ok"] is False      # strict 끄면 ✗ 표시만
    tiny = reel_pick.evaluate({**base, "channel_subs": 800})
    assert tiny["ok"] is False and any("출처 채널 정보 부족" in x for x in tiny["excluded"])
    # 공식 브랜드 채널은 국가 설정 밖이어도 통과 (필립스 상품 ↔ Philips 채널)
    off = reel_pick.evaluate({**base, "channel_title": "Philips", "source_credit": "@philips", "channel_country": "CN",
                              "channel_subs": 40000})
    assert off["ok"] is True and "공식 채널 같음" in off["checks"]["source"]["text"]
    ig = reel_pick.evaluate({**base, "platform": "instagram", "channel_country": "IN"})
    assert ig["checks"]["source"]["ok"] is None


@pytest.mark.parametrize("name", ["@amitksolution", "Gadget Store India", "Viral Gadgets Hub", "ReUpload Daily",
                                  "Smart Gadgets", "Kitchen Mart", "Home Finds"])
def test_low_trust_channel_names(name: str) -> None:
    why = reel_pick.source_drop_reason({"platform": "youtube", "channel_title": name, "source_credit": name})
    assert "출처 채널 신뢰 낮음" in why


@pytest.mark.parametrize("name", ["Walmart", "Home Lab", "Joseph Joseph", "Philips Korea", "Clean with Becky"])
def test_ok_channel_names(name: str) -> None:
    assert reel_pick.source_drop_reason({"platform": "youtube", "channel_title": name, "channel_country": "US"}) == ""


def test_source_countries_from_config(bot: DealBot) -> None:
    bot.settings.deal_reel.pick.source_countries = ["US"]
    cfg = reel_pick.cfg_from(bot)
    assert cfg["source_countries"] == ["US"]
    gb = reel_pick.evaluate({**_cand(1, channel_title="Home Lab"), "channel_country": "GB", "channel_subs": 50000}, cfg)
    assert gb["ok"] is False and any("국가 설정 밖(GB" in x for x in gb["excluded"])
    assert "US" in reel_pick.DEFAULTS["source_countries"] and "KR" in reel_pick.DEFAULTS["source_countries"]


def test_old_pick_rescored_and_channel_fill_rescores() -> None:
    assert reel_pick.PICK_VER >= 4
    c = _cand(1, channel_title="Home Lab")
    c["pick"] = {**reel_pick.evaluate(c), "ver": 3}
    c["pick_state"] = "table"
    assert reel_pick.annotate([c]) is True and c["pick"]["ver"] == reel_pick.PICK_VER and "source" in c["pick"]["checks"]
    assert reel_pick.annotate([c]) is False
    c["channel_country"], c["channel_subs"] = "IN", 120000      # 다음 찾기 때 채널 정보가 채워짐
    assert reel_pick.annotate([c]) is True and c["pick_state"] == "excluded"


# ---------------------------------------------------------------- 가짜 유튜브 API (실제 요청 0)
def _yt_transport(calls: list[tuple[str, dict[str, str]]], channels: dict[str, dict[str, Any]]):  # type: ignore[no-untyped-def]
    import httpx

    videos = [
        ("vidUS000001", "UCus", "Cordless handheld vacuum demo - pet hair in seconds", "Home Lab"),
        ("vidIN000001", "UCin", "Mini floor scrubbing machine demo", "Amit K Solution"),
        ("vidIN000002", "UCin2", "Spin scrubber demo before and after", "Clean Tips"),
        ("vidKR000001", "UCkr", "무선 청소기 사용법 전후", "살림연구소"),
    ]

    def handler(req: httpx.Request) -> httpx.Response:
        q = dict(req.url.params)
        calls.append((req.url.path, q))
        if req.url.path.endswith("/search"):
            return httpx.Response(200, json={"items": [
                {"id": {"videoId": v}, "snippet": {"title": t, "description": "official demo", "channelId": ch,
                                                   "channelTitle": n, "publishedAt": "2026-12-20T00:00:00Z"}}
                for v, ch, t, n in videos]})
        if req.url.path.endswith("/videos"):
            return httpx.Response(200, json={"items": [
                {"id": v, "statistics": {"viewCount": "900000", "likeCount": "40000", "commentCount": "900"},
                 "contentDetails": {"duration": "PT20S"}} for v, *_ in videos]})
        if req.url.path.endswith("/channels"):
            ids = q["id"].split(",")
            return httpx.Response(200, json={"items": [
                {"id": i, "snippet": {"title": channels[i]["title"], **({"country": channels[i]["country"]} if channels[i]["country"] else {})},
                 "statistics": {"subscriberCount": str(channels[i]["subs"])}} for i in ids if i in channels]})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


CHANNELS = {
    "UCus": {"title": "Home Lab", "country": "US", "subs": 210000},
    "UCin": {"title": "Amit K Solution", "country": "IN", "subs": 50000},
    "UCin2": {"title": "Clean Tips", "country": "IN", "subs": 400000},
    "UCkr": {"title": "살림연구소", "country": "KR", "subs": 30000},
}


async def test_youtube_fetch_attaches_channel_country_and_drops_low_trust(bot: DealBot) -> None:
    import httpx

    calls: list[tuple[str, dict[str, str]]] = []
    now = datetime(2026, 12, 28, 13, 0, tzinfo=UTC)
    async with httpx.AsyncClient(transport=_yt_transport(calls, CHANNELS)) as http:
        res = await reel_finder.fetch_youtube_viral_shorts(
            api_key="k-test", queries=[("handheld vacuum demo", "global"), ("청소기 사용법", "kr")], http=http, now=now,
            db=bot.db, source_cfg=reel_pick.cfg_from(bot))
        ids = {r["video_id"] for r in res}
        assert ids == {"vidUS000001", "vidKR000001"}, res       # '…Solution' 이름 · 설정 밖 국가는 앞단에서 빠짐
        us = next(r for r in res if r["video_id"] == "vidUS000001")
        assert us["channel_country"] == "US" and us["channel_subs"] == 210000
        searches = [q for p, q in calls if p.endswith("/search")]
        assert searches[0]["regionCode"] == "US" and searches[0]["relevanceLanguage"] == "en"
        assert searches[1]["regionCode"] == "KR" and searches[1]["relevanceLanguage"] == "ko"
        ch_calls = [q for p, q in calls if p.endswith("/channels")]
        assert len(ch_calls) == 1 and len(ch_calls[0]["id"].split(",")) == 4    # 한 번에 묶어서 (1 unit)
        # 두 번째 찾기 — 채널 정보는 kv 캐시 (channels.list 다시 안 부름)
        calls.clear()
        await reel_finder.fetch_youtube_viral_shorts(
            api_key="k-test", queries=[("handheld vacuum demo", "global")], http=http, now=now, db=bot.db)
        assert not [p for p, _ in calls if p.endswith("/channels")]
        # 옛 후보에도 채널 정보 채우기 — 캐시에 있으면 요청 0, 없는 채널만 한 번
        old = [{"platform": "youtube", "channel_id": "UCin"}, {"platform": "youtube", "channel_id": "UCnew"},
               {"platform": "instagram", "channel_id": "x"}, {"platform": "youtube", "channel_id": "UCus", "channel_country": "US"}]
        calls.clear()
        n = await reel_finder.enrich_channel_info(bot.db, old, api_key="k-test", http=http, now=now)
        assert n == 2 and old[0]["channel_country"] == "IN" and old[1]["channel_country"] == "" and old[1]["channel_subs"] is None
        assert "channel_country" not in old[2]
        assert [q["id"] for p, q in calls if p.endswith("/channels")] == ["UCnew"]
    # 키가 없으면 아무것도 안 함
    assert await reel_finder.enrich_channel_info(bot.db, [{"platform": "youtube", "channel_id": "UCzz"}], api_key="") == 0


async def test_refresh_drops_low_trust_source_before_coupang_search(bot: DealBot) -> None:
    matched: list[str] = []

    async def fake_yt() -> list[dict[str, Any]]:
        return [{
            "video_id": "ytSrc000001", "platform": "youtube", "title": "Mini floor scrubbing machine #shorts",
            "description": "", "channel_title": "Mini floor scrubbing", "source_credit": "@amitksolution",
            "source_url": "https://www.youtube.com/shorts/ytSrc000001", "views": 300_000, "score": 80.0,
            "channel_country": "", "channel_subs": None,
        }, {
            "video_id": "ytSrc000002", "platform": "youtube", "title": "Electric spin scrubber demo - mold before and after",
            "description": "official demo", "channel_title": "Home Lab", "source_credit": "@homelab",
            "source_url": "https://www.youtube.com/shorts/ytSrc000002", "views": 300_000, "score": 80.0,
            "channel_country": "US", "channel_subs": 120000,
        }]

    async def fake_match(_bot: Any, kw: str, **_kw: Any) -> tuple[dict[str, Any], str]:
        matched.append(kw)
        return _deal(9, "필립스 전동 청소솔 욕실", 29900), ""

    res = await reel_finder.refresh_candidates(bot, youtube_fetch_fn=fake_yt, match_fn=fake_match)
    assert res["drop_reasons"]["source"] == 1 and "출처 채널 1" in res["summary_text"]
    assert res["added"] == 1 and len(matched) == 1
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["channel_country"] == "US" and c["channel_subs"] == 120000 and c["pick"]["checks"]["source"]["ok"] is True
    pt = reel_pick.build_table([c], bot.db)
    assert pt["rows"][0]["channel_text"] == "채널 국가 US · 구독자 12만"


def test_dashboard_js_shows_channel_country() -> None:
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "['source', '⑥ 출처 채널']" in js and "r.channel_text" in js
