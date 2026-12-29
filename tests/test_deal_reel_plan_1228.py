"""딜 릴스 시험안 장면표 (주인 12/28 — 벤치마크 ops-board ig_shopping_reels_bench_1228.md).

OK 한 후보 → 만들기 전 장면표: 상품 하나 6~15초 / 모음 3가지 25~30초(OK 한 셋 모두 깨끗한 영상일 때만).
첫 1.5초 결과 장면 · 화면 글 14자 안 · 위쪽 '광고' 띠 · 캡션 첫 줄 광고 · 안 쓰는 말 없음 · 해시태그 5~8 · DM 링크 자리.
모두 가짜 (쿠팡·유튜브·쇼츠 서버 실제 요청 0 · AI 요청 0)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import reel_finder, reel_pick, reel_plan
from dealbot.dashboard.webapp import STATIC_DIR

pytestmark = pytest.mark.pick_gate

API = "/dashboard/api/dealreel"
SEEN = (datetime.now(UTC) - timedelta(hours=2)).isoformat(timespec="seconds")


def _deal(n: int, title: str, price: int, **over: Any) -> dict[str, Any]:
    base = {
        "deal_id": f"cp_q{n}", "product_id": f"coupang:q{n}", "title": title, "price": price, "regular_price": price,
        "mall": "쿠팡", "shop": "coupang", "link_url": f"https://link.coupang.com/a/bPlan{n}", "price_checked_at": SEEN,
        "is_rocket": True, "rating": 4.7, "review_count": 1800,
    }
    base.update(over)
    return base


def _cand(n: int, title: str = "필립스 전동 청소솔 욕실 물때 제거 30cm", price: int = 29900, *,
          video_title: str = "Electric spin scrubber demo - bathroom mold before and after",
          deal_over: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    base = {
        "id": f"rc_q{n}", "video_id": f"ytPlan0000{n}", "platform": "youtube", "title": video_title,
        "description": "Official demo", "channel_title": f"Brand{n}", "channel_id": f"UCplan{n}", "source_credit": f"@brand{n}",
        "source_url": f"https://www.youtube.com/shorts/ytPlan0000{n}", "score": 70.0, "has_referral": True,
        "status": "pending", "note": "", "keyword": "전동 청소솔", "video_category": "cleaning", "created_at": SEEN,
        "duration_sec": 20.0, "deal": _deal(n, title, price),
    }
    base["deal"].update(deal_over or {})
    base.update(over)
    return base


def _approved(*cands: dict[str, Any]) -> list[dict[str, Any]]:
    cs = list(cands)
    reel_pick.annotate(cs)
    for c in cs:
        assert c["pick_state"] in ("table", "approved"), c["pick"]
        c["pick_state"] = "approved"
    return cs


def _three() -> list[dict[str, Any]]:
    return _approved(
        _cand(1),
        _cand(2, title="조셉조셉 자석 양념통 선반", keyword="양념통 선반", video_category="cleaning",
              video_title="Magnetic spice rack how to use - no more clutter demo"),
        _cand(3, title="코멧 무선 센서등 3개", keyword="센서등", video_category="cleaning",
              video_title="Motion sensor light demo - instantly lights up dark closet"),
    )


def _all_text(plan: dict[str, Any]) -> str:
    return json.dumps({k: plan.get(k) for k in ("shots", "caption", "dm_text", "hashtags", "products")}, ensure_ascii=False)


# ---------------------------------------------------------------- 형식 고르기
def test_single_when_fewer_than_three_clean() -> None:
    cs = _approved(_cand(1), _cand(2, title="조셉조셉 자석 양념통 선반", keyword="양념통 선반",
                                   video_title="Magnetic spice rack how to use demo"))
    plan = reel_plan.build_plan(cs[0], cs)
    assert plan["format"] == "single" and plan["members"] == ["rc_q1"]
    assert "2/3" in plan["format_why"]
    assert 6.0 <= plan["duration_sec"] <= 15.0
    assert reel_plan.plan_problems(plan) == []


def test_pack_only_with_three_clean_approved() -> None:
    cs = _three()
    plan = reel_plan.build_plan(cs[0], cs)
    assert plan["format"] == "pack3" and len(plan["members"]) == 3 and plan["members"][0] == "rc_q1"
    assert 25.0 <= plan["duration_sec"] <= 30.0
    assert "3" in plan["shots"][0]["text"][0]                       # 제목에 숫자 3
    scenes = [s["scene"] for s in plan["shots"]]
    for i in (1, 2, 3):
        assert any(x.startswith(f"{i}/3 불편 컷") for x in scenes) and any(x.startswith(f"{i}/3 해결 컷") for x in scenes)
    assert "가격" in plan["shots"][-2]["scene"] and any("29,900원" in t for t in plan["shots"][-2]["text"])
    assert reel_plan.plan_problems(plan) == []
    # 주인이 한 상품 틀로 고르면 single
    assert reel_plan.build_plan(cs[0], cs, want="single")["format"] == "single"


def test_pack_refused_when_one_video_not_clean() -> None:
    cs = _three()
    cs[2]["pick"]["checks"]["video"] = {"ok": None, "text": "모름"}          # 영상 깨끗한지 모름
    assert reel_plan.build_plan(cs[0], cs)["format"] == "single"
    cs = _three()
    cs[1]["status"] = "failed"                                              # 받기 실패한 후보
    assert reel_plan.build_plan(cs[0], cs)["format"] == "single"
    cs = _three()
    cs[2]["pick_state"] = "table"                                           # OK 안 한 후보는 안 씀
    assert reel_plan.build_plan(cs[0], cs)["format"] == "single"
    cs = _three()
    cs[1]["pick"]["checks"]["source"] = {"ok": False, "text": "되파는 가게 채널"}   # ⑥ 출처 채널 ✗ (PICK_VER 4)
    assert reel_plan.build_plan(cs[0], cs)["format"] == "single"


def test_plan_shows_source_channel_country_and_subs() -> None:
    cs = _approved(_cand(1, channel_country="us", channel_subs=123000))
    plan = reel_plan.build_plan(cs[0], cs)
    assert plan["sources"] == ["@brand1 · 채널 국가 US · 구독자 12.3만"], plan["sources"]


# ---------------------------------------------------------------- 내용 규칙
def test_single_shot_order_and_rules() -> None:
    cs = _approved(_cand(1))
    plan = reel_plan.build_plan(cs[0], cs)
    first = plan["shots"][0]
    assert (first["t0"], first["t1"]) == (0.0, 1.5) and "결과" in first["scene"]
    assert first["clip"]["start"] is not None and first["clip"]["end"] <= 20.0       # 영상 길이를 알면 초 제안
    assert all(s["audio"] == reel_plan.AUDIO_BGM for s in plan["shots"]) and "내레이션 없음" in plan["audio"]
    assert plan["overlay_top"] == "광고"
    trust = next(s for s in plan["shots"] if "믿음 카드" in s["scene"])
    assert "후기 1,800개" in trust["text"] and "평점 4.7" in trust["text"] and trust["clip"] is None
    assert any("크기 30cm" in t for s in plan["shots"] for t in s["text"])
    end = plan["shots"][-1]
    assert "링크" in end["text"][0] and "DM" in end["text"][0]
    assert plan["clip_ratio"] < 0.5
    for s in plan["shots"]:
        c = s["clip"] or {}
        if c.get("start") is not None:
            assert c["end"] - c["start"] < reel_plan.CLIP_MAX_SEC


def test_unverified_numbers_are_not_shown() -> None:
    cs = _approved(_cand(1, deal_over={"rating": None, "review_count": None}))
    plan = reel_plan.build_plan(cs[0], cs)
    blob = _all_text(plan)
    assert "후기" not in blob and "평점" not in blob


def test_text_length_limits_everywhere() -> None:
    long = _cand(1, title="필립스 아주아주 긴 이름의 프리미엄 전동 회전 청소솔 욕실 물때 제거용 세트 30cm", keyword="초대형 프리미엄 전동 청소솔")
    cs = _approved(long, *_three()[1:])
    for plan in (reel_plan.build_plan(cs[0], cs), reel_plan.build_plan(cs[0], cs, want="single"),
                 reel_plan.build_plan(cs[0], cs, variant=1), reel_plan.build_plan(cs[0], cs, variant=2)):
        for s in plan["shots"]:
            assert s["text"], s
            for t in s["text"]:
                assert len(t) <= reel_plan.TEXT_MAX, t
        assert reel_plan.plan_problems(plan) == [], plan["format"]
    assert reel_plan.fit("가나다라 마바사아 자차카타파하") == "가나다라 마바사아"


def test_banned_words_absent_and_scrubbed() -> None:
    cs = _approved(_cand(1, title="필립스 욕실 물때 청소솔 인생템 대박"))
    plan = reel_plan.build_plan(cs[0], cs)
    blob = _all_text(plan)
    for w in ("최저가", "역대급", "품절 임박", "품절임박", "인생템", "대박", "무조건", "써 봤", "써봤", "모르면 손해"):
        assert w not in blob, w
    assert reel_plan.scrub("역대급 최저가 청소솔 품절 임박") == "청소솔"
    assert reel_plan.has_banned("제가 써 봤는데") is True


def test_caption_order_ad_first_dm_and_hashtags() -> None:
    cs = _approved(_cand(1))
    plan = reel_plan.build_plan(cs[0], cs)
    cap = plan["caption"]
    assert cap[0] == "광고 · 제휴 링크로 수수료를 받습니다"
    assert "물때" in cap[1]                                                    # 한 줄 요약 (불편 → 해결)
    assert any(x.startswith("• ") for x in cap[2:5])                           # 사실
    i_who = next(i for i, x in enumerate(cap) if x.startswith("✔ 이런 분께"))
    i_cta = next(i for i, x in enumerate(cap) if x.startswith("💬"))
    i_src = next(i for i, x in enumerate(cap) if x.startswith("영상: "))
    assert i_who < i_cta < i_src < len(cap) - 1 and "메시지 요청함" in cap[i_cta]
    assert cap[-1].startswith("#광고")
    tags = plan["hashtags"]
    assert 5 <= len(tags) <= 8 and len(set(tags)) == len(tags) and "#광고" in tags
    assert reel_plan.LINK_PLACEHOLDER in plan["dm_text"] and "광고" in plan["dm_text"]
    assert "http" not in plan["dm_text"]                                       # 실제 링크는 보낼 때
    assert "팔로우하" not in _all_text(plan)                                    # 팔로우 조건 없음
    pack = reel_plan.build_plan(_three()[0], _three())
    assert pack["caption"][0].startswith("광고") and pack["dm_text"].count(reel_plan.LINK_PLACEHOLDER) == 3
    assert 5 <= len(pack["hashtags"]) <= 8


def test_rewrite_is_deterministic_and_changes_words() -> None:
    cs = _approved(_cand(1))
    a = reel_plan.build_plan(cs[0], cs, variant=0)
    b = reel_plan.build_plan(cs[0], cs, variant=1)
    a2 = reel_plan.build_plan(cs[0], cs, variant=0)
    assert a["shots"] == a2["shots"] and a["caption"] == a2["caption"]
    assert a["shots"][0]["text"] != b["shots"][0]["text"]


def test_unknown_duration_gives_guide_not_seconds() -> None:
    cs = _approved(_cand(1, duration_sec=None))
    plan = reel_plan.build_plan(cs[0], cs)
    c = plan["shots"][0]["clip"]
    assert c["start"] is None and "원본 보고" in c["note"]
    given = _approved(_cand(1, clip_segments=[{"start": 11.2, "end": 13.0, "kind": "result"}]))
    assert reel_plan.build_plan(given[0], given)["shots"][0]["clip"]["start"] == 11.2


# ---------------------------------------------------------------- 대시보드: OK → 장면표 → 제작 부탁·다시 쓰기
@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1228p")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


async def test_ok_makes_plan_then_request_and_rewrite(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []

    def fake(_base: str, _token: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {"ok": True, "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}.mp4", "duration_sec": 12.0,
                "rendered_price": f"{payload['price']:,}원", "reel_format": payload.get("reel_format", ""),
                "comment_keyword": payload.get("comment_keyword", ""),
                "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 12.0}}}

    desk.shorts_call_fn = fake
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, title="조셉조셉 자석 양념통 선반", keyword="양념통 선반",
                                                       video_title="Magnetic spice rack how to use demo")])
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert st == 200 and all("plan" not in r for r in state["pick_table"]["rows"])     # OK 전엔 장면표 없음
    st, d, _ = await post_json(bot, f"{API}/plan_request", {"candidate_id": "rc_q1"}, h)
    assert st == 409 and d["code"] == "plan_not_approved"

    st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": "rc_q1"}, h)
    assert st == 200
    assert "rc_q1" in reel_plan.load_plans(bot.db)                                     # OK 하자마자 만들어 둠
    st, state, _ = await get_json(bot, f"{API}/state", h)
    row = next(r for r in state["pick_table"]["rows"] if r["id"] == "rc_q1")
    plan = row["plan"]
    assert plan["format"] == "single" and plan["state"] == "draft" and plan["problems"] == []
    assert plan["caption"][0].startswith("광고") and plan["overlay_top"] == "광고"
    assert state["pick_table"]["approved_week"] == 1 and state["pick_table"]["cap"] == 3      # 한 주 상한 그대로

    st, d, _ = await post_json(bot, f"{API}/plan_rewrite", {"candidate_id": "rc_q1"}, h)
    assert st == 200 and d["plan"]["variant"] == 1 and d["plan"]["problems"] == []
    st, d, _ = await post_json(bot, f"{API}/plan_request", {"candidate_id": "rc_q1"}, h)
    assert st == 200 and d["plan"]["state"] == "requested"
    assert d["board_line"].startswith("- [넘김] 딜 릴스 시험안 제작 — 쇼츠 총괄 |") and "rc_q1" in d["board_line"]
    reqs = reel_plan.load_requests(bot.db)
    assert [r["candidate_id"] for r in reqs] == ["rc_q1"] and reqs[0]["storyboard"]["shots"]
    assert calls == []                                                                 # 부탁만으로는 쇼츠 서버 요청 0

    # 받기 때 장면표가 storyboard 칸으로 같이 감
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_q1"}, h)
    assert st == 200 and len(calls) == 1
    assert calls[0]["storyboard"]["format"] == "single" and calls[0]["storyboard"]["ver"] == 2   # 쇼츠 약속 v2 꼴 (12/29)
    assert calls[0]["storyboard"]["shots"][0]["role"] == "pain"

    # 다시 쓰기 → 부탁 거둠
    st, d, _ = await post_json(bot, f"{API}/plan_rewrite", {"candidate_id": "rc_q1"}, h)
    assert st == 200 and d["plan"]["state"] == "draft" and reel_plan.load_requests(bot.db) == []

    # OK 안 한 후보는 받기 때 장면표 없음 · 부탁도 안 됨
    st, d, _ = await post_json(bot, f"{API}/plan_rewrite", {"candidate_id": "rc_q2"}, h)
    assert st == 409


def test_dashboard_js_renders_plan_under_approved_row() -> None:
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "function renderPlan" in js and "ok ? renderPlan(r.plan, r.id) : null" in js
    assert "이대로 제작 부탁" in js and "다시 쓰기" in js and "plan_request" in js and "plan_rewrite" in js
    seg = js.split("function renderPlan")[1][:5000]
    assert "최저가" not in seg and "overlay_top" in seg and "dm_text" in seg
