"""12/13 메인 6→AG coupang-deal-bot 딜 릴스 후보 0개 고치기 회귀 테스트 (진짜 쿠팡 dict 픽스처 · ₩0).

검증 항목:
1) coupang.search() 진짜 응답 dict 목록 → parse_api_product(raw, "reel") 변환 (가짜 함수로 덮지 않음).
2) kind="reel" 별도 예산 · 하루 8회 상한 · 1회 찾기 상한 · 7일 kv 캐시 · 예산 초과 후보 'waiting'(대기) 및 다음 찾기 자동 연결.
3) 경량 LLM(llm_router/api_credit) 검색어+종류 추출(실패 시 규칙 폴백) · 막연한 매핑(kitchen→'주방 꿀템 정리') 제거.
4) 영상 상품 종류 vs 연결 상품 종류 불일치 시 제외(mismatch).
5) B갈래(최근 딜 DB) 쿠팡 딜도 coupang.deeplink 로 레퍼럴 변환.
6) 탈락 이유 5종(예산·0건·가격·레퍼럴·불일치) 집계 · 대시보드 API(/find, /state) 표시 · log.warning 로깅.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from dash_helpers import get_json, post_json, push_settings, queued, session_headers
from dealbot import api_credit
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.coupang.client import ApiBudget, CoupangClient
from dealbot.dashboard import reel_finder
from dealbot.llm_json import LLMError


def _cp_item(
    *,
    product_id: int,
    name: str,
    price: int | None,
    url: str,
    category: str = "생활용품>청소용품>청소솔",
    image: str = "https://thumbnail6.coupangcdn.com/thumbnails/remote/230x230ex/image/sample.jpg",
    original_price: int | None = None,
) -> dict[str, Any]:
    """실제 쿠팡 파트너스 /products/search productData 원소 dict 꼴."""
    row: dict[str, Any] = {
        "productId": product_id,
        "productName": name,
        "productImage": image,
        "productUrl": url,
        "categoryName": category,
        "isRocket": True,
        "isFreeShipping": True,
    }
    if price is not None:
        row["productPrice"] = price
    if original_price is not None:
        row["originalPrice"] = original_price
    return row


def _make_real_coupang_client(
    search_map: dict[str, list[dict[str, Any]] | Exception],
    *,
    deeplink_map: dict[str, str] | None = None,
    budget: ApiBudget | None = None,
    call_log: list[tuple[str, str]] | None = None,
) -> tuple[CoupangClient, httpx.AsyncClient]:
    """실제 CoupangClient + httpx.MockTransport (parse_api_product · ApiBudget · deeplink 전부 실경로)."""
    dl_map = deeplink_map or {}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/products/search"):
            kw = request.url.params.get("keyword", "")
            if call_log is not None:
                call_log.append(("search", kw))
            val = search_map.get(kw, [])
            if isinstance(val, Exception):
                return httpx.Response(500, text=str(val))
            return httpx.Response(200, json={"rCode": "0", "rMessage": "", "data": {"productData": val}})
        if path.endswith("/deeplink"):
            body = json.loads(request.content.decode("utf-8"))
            urls = body.get("coupangUrls") or []
            if call_log is not None:
                call_log.append(("deeplink", ",".join(urls)))
            data = []
            for u in urls:
                short = dl_map.get(u, dl_map.get("*", ""))
                if short:
                    data.append({"originalUrl": u, "shortenUrl": short, "landingUrl": u})
            return httpx.Response(200, json={"rCode": "0", "rMessage": "", "data": data})
        return httpx.Response(404, text="not found")

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = CoupangClient(
        "test-ak",
        "test-sk",
        http=http,
        sub_id="AF123456",
        max_retries=1,
        retry_backoff=0.0,
        budget=budget,
    )
    return client, http


def _video(vid: str, title: str, *, desc: str = "", score: float = 85.0) -> dict[str, Any]:
    return {
        "video_id": vid,
        "platform": "youtube",
        "title": title,
        "description": desc,
        "channel_title": "HomeFinds",
        "source_credit": "@homefinds",
        "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        "source_url": f"https://www.youtube.com/shorts/{vid}",
        "views": 950_000,
        "likes": 42_000,
        "comments": 800,
        "days_old": 3.0,
        "duration_sec": 14.0,
        "region": "global",
        "score": score,
    }


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


async def test_real_coupang_dict_parsed_with_parse_api_product_and_deeplink(bot: DealBot) -> None:
    """① 진짜 쿠팡 search 응답 dict 목록이 parse_api_product(raw, 'reel')로 Product 변환되어 후보에 추가된다."""
    calls: list[tuple[str, str]] = []
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    search_map: dict[str, Any] = {
        "전동 청소솔": [
            _cp_item(
                product_id=7890123456,
                name="전동 청소솔 무선 욕실 브러시 세트",
                price=24900,
                original_price=35000,
                url="https://link.coupang.com/re/AFFSDP?lptag=AF123456&pageKey=7890123456&itemId=111&vendorItemId=222",
                category="생활용품>청소용품>청소솔",
            )
        ],
        "야채 다지기": [
            # productUrl 이 일반 상품 페이지인 경우에도 deeplink 변환으로 주인 레퍼럴 생성
            _cp_item(
                product_id=7890123457,
                name="만능 야채 다지기 채칼 세트",
                price=15900,
                url="https://www.coupang.com/vp/products/7890123457?itemId=333&vendorItemId=444",
                category="주방용품>조리도구>다지기",
            )
        ],
    }
    dl_map = {
        "https://www.coupang.com/vp/products/7890123457?itemId=333&vendorItemId=444": "https://link.coupang.com/a/bChopper01",
    }
    client, http = _make_real_coupang_client(search_map, deeplink_map=dl_map, budget=budget, call_log=calls)
    bot.coupang = client
    bot.budget = budget
    try:
        async def fake_yt() -> list[dict[str, Any]]:
            return [
                _video("v_spin", "Electric Spin Scrubber Must Have!"),
                _video("v_chop", "Viral Vegetable Chopper Amazon Finds"),
            ]

        res = await reel_finder.refresh_candidates(bot, youtube_fetch_fn=fake_yt)
        assert res["ok"] is True
        assert res["added"] == 2
        assert res["dropped_no_referral"] == 0
        # ApiBudget 에 kind='reel' 로 기록되었는지 확인
        assert budget.usage().get("reel") == 2
        assert budget.usage().get("deeplink") == 1

        by_vid = {c["video_id"]: c for c in res["candidates"]}
        assert by_vid["v_spin"]["deal"]["price"] == 24900
        assert by_vid["v_spin"]["deal"]["discount_pct"] == 29
        assert by_vid["v_spin"]["deal"]["link_url"].startswith("https://link.coupang.com/re/AFFSDP")
        assert by_vid["v_chop"]["deal"]["price"] == 15900
        assert by_vid["v_chop"]["deal"]["link_url"] == "https://link.coupang.com/a/bChopper01"
    finally:
        await http.aclose()


async def test_reel_budget_daily_cap_7day_cache_and_waiting_queue(bot: DealBot) -> None:
    """② kind='reel' 별도 예산 · 1회 상한 · 하루 8회 상한 · 7일 kv 캐시 · 넘친 후보 'waiting' → 다음 찾기 연결."""
    calls: list[tuple[str, str]] = []
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    search_map: dict[str, Any] = {
        "전동 청소솔": [
            _cp_item(
                product_id=1001, name="전동 청소솔 무선", price=21900,
                url="https://link.coupang.com/a/bSpin01", category="생활용품>청소용품>청소솔",
            )
        ],
        "야채 다지기": [
            _cp_item(
                product_id=1002, name="만능 야채 다지기", price=14900,
                url="https://link.coupang.com/a/bChop02", category="주방용품>조리도구>다지기",
            )
        ],
        "오일 스프레이어": [
            _cp_item(
                product_id=1003, name="유리 오일 스프레이어", price=9900,
                url="https://link.coupang.com/a/bOil03", category="주방용품>조리도구>양념통",
            )
        ],
    }
    client, http = _make_real_coupang_client(search_map, budget=budget, call_log=calls)
    bot.coupang = client
    bot.budget = budget
    t0 = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)
    try:
        vids = [
            _video("v1", "Electric Spin Scrubber", score=92.0),
            _video("v2", "Vegetable Chopper", score=88.0),
            _video("v3", "Glass Oil Sprayer", score=84.0),
        ]

        async def yt_all() -> list[dict[str, Any]]:
            return vids

        # 1차 찾기: per_find_cap=1 → v1 만 검색 성공, v2·v3 는 'waiting'(대기)로 저장 + drop_reasons['budget']==2
        r1 = await reel_finder.refresh_candidates(bot, youtube_fetch_fn=yt_all, per_find_cap=1, daily_cap=8, now=t0)
        assert r1["added"] == 1
        assert r1["waiting"] == 2
        assert r1["drop_reasons"]["budget"] == 2
        assert len([c for c in calls if c[0] == "search"]) == 1
        stored1 = {c["video_id"]: c for c in reel_finder.load_candidates(bot.db)}
        assert stored1["v1"]["status"] == "pending"
        assert stored1["v2"]["status"] == "waiting" and stored1["v2"]["has_referral"] is False
        assert stored1["v3"]["status"] == "waiting" and stored1["v3"]["has_referral"] is False

        # 2차 찾기: waiting 에 있던 v2·v3 가 자동으로 이어서 연결됨 (per_find_cap=2)
        r2 = await reel_finder.refresh_candidates(bot, youtube_fetch_fn=yt_all, per_find_cap=2, daily_cap=8, now=t0 + timedelta(minutes=5))
        assert r2["added"] == 2
        assert r2["waiting"] == 0
        stored2 = {c["video_id"]: c for c in reel_finder.load_candidates(bot.db)}
        assert stored2["v2"]["status"] == "pending" and stored2["v2"]["has_referral"] is True
        assert stored2["v3"]["status"] == "pending" and stored2["v3"]["has_referral"] is True

        # 7일 캐시 검증: 같은 키워드 '전동 청소솔' 을 새 영상으로 다시 찾아도 쿠팡 API 호출 0회 (캐시 히트!)
        calls_before = len(calls)
        r_cache = await reel_finder.refresh_candidates(
            bot,
            youtube_fetch_fn=lambda: _async_val([_video("v4_dup_kw", "Electric Spin Scrubber Pro")]),
            per_find_cap=4,
            daily_cap=8,
            now=t0 + timedelta(days=6),
        )
        assert r_cache["added"] == 1
        assert r_cache["search_budget"]["cache_hits"] == 1
        assert len(calls) == calls_before  # 7일 안 캐시 적중 → API 호출 0!

        # 8일 뒤 캐시 만료 확인
        assert reel_finder._get_cached_search(bot.db, "전동 청소솔", now=t0 + timedelta(days=8)) is None

        # 하루 8회 상한 검증: daily_used 를 8로 채우면 새 키워드 검색 차단 → 'budget' + waiting
        bot.db.kv_set(reel_finder.KV_REEL_SEARCH_DAILY, json.dumps({"day": "2026-12-13", "used": 8}))
        calls_before_cap = len(calls)
        r_daycap = await reel_finder.refresh_candidates(
            bot,
            youtube_fetch_fn=lambda: _async_val([_video("v5_over", "Portable Mini Vacuum Cleaner")]),
            per_find_cap=4,
            daily_cap=8,
            now=t0 + timedelta(hours=1),
        )
        assert r_daycap["added"] == 0
        assert r_daycap["waiting"] == 1
        assert r_daycap["drop_reasons"]["budget"] == 1
        assert len(calls) == calls_before_cap
    finally:
        await http.aclose()


async def _async_val(val: Any) -> Any:
    return val


async def test_llm_keyword_category_fallback_and_no_vague_mappings(bot: DealBot, caplog: pytest.LogCaptureFixture) -> None:
    """③ 경량 LLM 으로 한국 쿠팡 검색어+종류 추출, 실패 시 규칙 폴백, 막연한 매핑(kitchen→'주방 꿀템 정리') 제거."""
    # api_credit 기본 라우팅: reel_kw 는 가장 가벼운 gemini 티어
    assert api_credit.provider("reel_kw") == "gemini"
    assert "kitchen" not in reel_finder.EN_TO_KO_HINTS
    assert "gadget" not in reel_finder.EN_TO_KO_HINTS
    assert reel_finder.extract_product_keyword("Viral Kitchen Gadgets Amazon Finds!") == ""

    # 1) LLM 정상 응답 → 검색어+종류 반환 + kv 7일 캐시로 2회차 호출 0
    llm_calls: list[str] = []

    class FakeLightLLM:
        async def ask(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
            llm_calls.append(user)
            return {"keyword": "실리콘 국자 거치대", "category": "kitchen"}

    kw1, cat1 = await reel_finder.extract_product_query_and_category(
        "Viral Spoon Rest Hack", "silicone spoon rest for stove", db=bot.db, video_id="vid_llm_1", llm_asker=FakeLightLLM()
    )
    assert kw1 == "실리콘 국자 거치대" and cat1 == "kitchen" and len(llm_calls) == 1

    kw2, cat2 = await reel_finder.extract_product_query_and_category(
        "Viral Spoon Rest Hack", "silicone spoon rest for stove", db=bot.db, video_id="vid_llm_1", llm_asker=FakeLightLLM()
    )
    assert kw2 == "실리콘 국자 거치대" and cat2 == "kitchen" and len(llm_calls) == 1  # 캐시 적중

    # 2) LLM 실패 시 warning 로그 + 규칙 매핑 폴백
    class BrokenLLM:
        async def ask(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
            raise LLMError("quota exceeded")

    with caplog.at_level(logging.WARNING, logger="dealbot.dashboard.reel_finder"):
        kw_fb, cat_fb = await reel_finder.extract_product_query_and_category(
            "Electric Spin Scrubber Review", "", db=bot.db, video_id="vid_fb_1", llm_asker=BrokenLLM()
        )
    assert kw_fb == "전동 청소솔" and cat_fb == "cleaning"
    assert any("keyword LLM fallback" in rec.message for rec in caplog.records)


async def test_category_mismatch_rejected_and_b_branch_coupang_deeplink(bot: DealBot) -> None:
    """④ 영상-상품 종류 불일치 제외 + ⑤ B갈래(최근 딜 DB) 쿠팡 딜도 coupang.deeplink 로 레퍼럴 변환."""
    calls: list[tuple[str, str]] = []
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    search_map: dict[str, Any] = {
        # 야채 다지기(kitchen) 영상인데 쿠팡이 식품 샐러드(food)만 돌려준 경우 → 불일치 제외!
        "야채 다지기": [
            _cp_item(
                product_id=2001,
                name="유기농 손질 야채 샐러드 500g",
                price=7900,
                url="https://link.coupang.com/a/bSalad01",
                category="식품>신선식품>샐러드",
            )
        ],
        # 전동 청소솔 검색은 0건 → B갈래 최근 딜 DB 로 내려감
        "전동 청소솔": [],
    }
    dl_map = {
        "https://www.coupang.com/vp/products/555666777": "https://link.coupang.com/a/bBranchB1",
    }
    client, http = _make_real_coupang_client(search_map, deeplink_map=dl_map, budget=budget, call_log=calls)
    bot.coupang = client
    bot.budget = budget

    # B갈래용 최근 딜 DB: 레퍼럴 없는 쿠팡 일반 URL 딜 등록
    queued(
        bot,
        product_id="coupang:555666777",
        name="전동 청소솔 무선 브러시",
        shop="coupang",
        price=19900,
        url="https://www.coupang.com/vp/products/555666777",
        affiliate_url="",
    )
    try:
        deal_mis, why_mis = await reel_finder.match_product_and_referral(
            bot, "야채 다지기", video_category="kitchen", return_detail=True
        )
        assert deal_mis is None and why_mis == "mismatch"

        deal_b, why_b = await reel_finder.match_product_and_referral(
            bot, "전동 청소솔", video_category="cleaning", return_detail=True
        )
        assert deal_b is not None and why_b == ""
        assert deal_b["link_url"] == "https://link.coupang.com/a/bBranchB1"
        assert deal_b["referral_provider"] == "coupang"
        assert any(c[0] == "deeplink" and "555666777" in c[1] for c in calls)
    finally:
        await http.aclose()


async def test_dashboard_find_reports_all_five_drop_reasons_and_logs_warning(
    bot: DealBot, caplog: pytest.LogCaptureFixture
) -> None:
    """⑥ 탈락 이유 5종(예산·0건·가격·레퍼럴·불일치)이 대시보드 /find·/state 응답에 표시되고 검색 오류는 warning 로깅."""
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    # 기본 per_find_cap=3 에서도 5종 사유를 모두 검증할 수 있게 불일치 키워드 1건은 7일 캐시에 미리 둔다
    reel_finder._set_cached_search(
        bot.db,
        "야채 다지기",
        [
            _cp_item(
                product_id=3003, name="남성 반팔 티셔츠 코튼", price=15000,
                url="https://link.coupang.com/a/bShirt03", category="패션의류>남성의류>티셔츠",
            )
        ],
    )
    search_map: dict[str, Any] = {
        # 1) 0건 (검색 예외 → warning 로그 + zero, 실제 API 호출이므로 run_used=1)
        "미니 가습기": RuntimeError("upstream 500"),
        # 2) 가격 0원 → price (run_used=2)
        "보풀 제거기": [
            _cp_item(
                product_id=3001, name="충전식 보풀 제거기", price=0,
                url="https://link.coupang.com/a/bPrice0", category="생활용품>세탁용품>보풀제거기",
            )
        ],
        # 3) 레퍼럴 없음 (deeplink 응답 비어 있음) → referral (run_used=3)
        "무선 센서등": [
            _cp_item(
                product_id=3002, name="무선 센서등 LED", price=12900,
                url="https://www.coupang.com/vp/products/3002", category="조명>센서등",
            )
        ],
        # 5) 4번째 실검색 후보는 기본 per_find_cap=3 초과 → budget (waiting)
        "오일 스프레이어": [
            _cp_item(
                product_id=3004, name="유리 오일 스프레이어", price=9900,
                url="https://link.coupang.com/a/bOil04", category="주방용품>조리도구",
            )
        ],
    }
    client, http = _make_real_coupang_client(search_map, deeplink_map={}, budget=budget)
    bot.coupang = client
    bot.budget = budget

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)

    async def fake_yt_6() -> list[dict[str, Any]]:
        return [
            _video("d_comp", "Amazon home buys you need", score=98.0),
            _video("d_zero", "Mini Humidifier Desk", score=95.0),
            _video("d_price", "Fabric Shaver Lint Remover", score=90.0),
            _video("d_ref", "Motion Sensor Light Hallway", score=85.0),
            _video("d_mis", "Vegetable Chopper Kitchen", score=80.0),
            _video("d_bud", "Glass Oil Sprayer", score=75.0),
        ]

    desk.youtube_fetch_fn = fake_yt_6
    try:
        with caplog.at_level(logging.WARNING, logger="dealbot.dashboard.reel_finder"):
            st_f, res_f, _ = await post_json(bot, "/dashboard/api/dealreel/find", {}, h)
        assert st_f == 200 and res_f["ok"] is True
        assert res_f["added"] == 0
        assert res_f["waiting"] == 1
        assert res_f["drop_reasons"] == {
            "compilation": 1,
            "source": 0,
            "budget": 1,
            "zero": 1,
            "price": 1,
            "referral": 1,
            "mismatch": 1,
        }
        for label in ("모음 영상 1", "예산 1", "0건 1", "가격 1", "레퍼럴 1", "불일치 1"):
            assert label in res_f["reason_summary"]
            assert label in res_f["summary_text"]
        assert any("coupang search failed" in rec.message and rec.levelno == logging.WARNING for rec in caplog.records)

        # GET /dashboard/api/dealreel/state 에도 last_find_summary 와 waiting 수 노출 확인
        st_s, state_d, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
        assert st_s == 200 and state_d["ok"] is True
        assert state_d["counts"]["waiting"] == 1
        assert state_d["last_find_summary"]["drop_reasons"] == res_f["drop_reasons"]
        assert "모음 영상 1" in state_d["last_find_summary"]["text"]
        assert "불일치 1" in state_d["last_find_summary"]["text"]
    finally:
        await http.aclose()


def test_category_classification_and_compatibility_review_cases() -> None:
    """검수 ①: 가장 길고 구체적인 단서 우선 + 약한 다의 낱말 분리 + 겹치는 짝 허용 (4개 사례 전부)."""
    # 1) '싱크대 수세미 거치대' → tech 오판 금지, kitchen 으로 판별
    assert reel_finder.classify_product_category("싱크대 수세미 거치대") == "kitchen"
    assert reel_finder.categories_compatible("kitchen", "싱크대 수세미 거치대", "주방용품>수납정리") is True

    # 2) '자석 양념통 선반 거치대' (kitchen) → 불일치 오판 금지 (kitchen·storage 모두 허용)
    assert reel_finder.classify_product_category("자석 양념통 선반 거치대") == "kitchen"
    assert reel_finder.categories_compatible("kitchen", "자석 양념통 선반 거치대", "가구/홈데코>수납") is True
    assert reel_finder.categories_compatible("kitchen", "자석 냉장고 수납 선반 거치대", "가구/홈데코>수납") is True

    # 3) '차량용 휴대폰 거치대' (car) → tech 오판·불일치 금지 (차량용 앵커 우선 + tech↔car 허용)
    assert reel_finder.classify_product_category("차량용 휴대폰 거치대") == "car"
    assert reel_finder.classify_product_category("차량용 맥세이프 무선충전기 거치대") == "car"
    assert reel_finder.categories_compatible("car", "차량용 휴대폰 거치대", "가전디지털>휴대폰") is True
    assert reel_finder.categories_compatible("car", "맥세이프 무선충전기 거치대", "가전디지털>휴대폰") is True

    # 4) 드라이기: LLM beauty ↔ bath 호환 (양방향)
    assert reel_finder.classify_product_category("고속 음이온 헤어 드라이기", "생활용품>욕실") == "bath"
    assert reel_finder.categories_compatible("beauty", "고속 음이온 헤어 드라이기", "생활용품>욕실") is True
    assert reel_finder.categories_compatible("bath", "이미용 음이온 스타일러", "뷰티>이미용가전") is True

    # 추가 겹치는 짝(kitchen↔cleaning, storage↔cleaning) 허용 · 명백한 불일치는 여전히 제외
    assert reel_finder.categories_compatible("kitchen", "주방 세척솔 브러시", "생활용품>청소용품") is True
    assert reel_finder.categories_compatible("storage", "세탁망 정리 파우치", "생활용품>세탁용품") is True
    assert reel_finder.categories_compatible("kitchen", "유기농 야채 샐러드 500g", "식품>신선식품") is False
    assert reel_finder.categories_compatible("kitchen", "남성 반팔 티셔츠", "패션의류>남성의류") is False
    assert reel_finder.categories_compatible("cleaning", "무선 블루투스 이어폰", "가전디지털>음향") is False


async def test_deeplink_capped_at_2_even_with_50_recent_deals_and_stops_on_first_success(bot: DealBot) -> None:
    """검수 ②: 최근 딜 50개여도 coupang.deeplink 호출 ≤ 2, 첫 성공 즉시 멈춤, 이미 레퍼럴 있으면 0회."""
    # 최근 딜 DB 에 레퍼럴 없는 쿠팡 딜 50개 적재
    for idx in range(50):
        queued(
            bot,
            product_id=f"coupang:{880000 + idx}",
            name=f"전동 청소솔 무선 브러시 모델 {idx}",
            shop="coupang",
            price=19900 + idx * 100,
            url=f"https://www.coupang.com/vp/products/{880000 + idx}",
            affiliate_url="",
        )

    # Case 1: deeplink 가 전부 비어 실패해도 찾기 1회 동안 호출은 최대 2회
    calls_fail: list[tuple[str, str]] = []
    budget1 = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    client1, http1 = _make_real_coupang_client({"전동 청소솔": [], "보풀 제거기": []}, deeplink_map={}, budget=budget1, call_log=calls_fail)
    bot.coupang = client1
    bot.budget = budget1
    try:
        res_fail = await reel_finder.refresh_candidates(
            bot,
            youtube_fetch_fn=lambda: _async_val([
                _video("dl_fail_1", "Electric Spin Scrubber 1", score=90.0),
                _video("dl_fail_2", "Electric Spin Scrubber 2", score=88.0),
            ]),
        )
        dl_calls_fail = [c for c in calls_fail if c[0] == "deeplink"]
        assert len(dl_calls_fail) <= 2
        assert len(dl_calls_fail) == 2
        assert res_fail["search_budget"]["deeplink_used"] == 2
        assert res_fail["search_budget"]["deeplink_cap"] == 2
    finally:
        await http1.aclose()

    # Case 2: 첫 번째 deeplink 가 성공하면 나머지 49개 딜을 돌지 않고 1회로 즉시 멈춤
    calls_ok: list[tuple[str, str]] = []
    budget2 = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    client2, http2 = _make_real_coupang_client(
        {"전동 청소솔": []},
        deeplink_map={"*": "https://link.coupang.com/a/bStopOnFirst"},
        budget=budget2,
        call_log=calls_ok,
    )
    bot.coupang = client2
    bot.budget = budget2
    try:
        deal, reason = await reel_finder.match_product_and_referral(
            bot, "전동 청소솔", video_category="cleaning", return_detail=True
        )
        dl_calls_ok = [c for c in calls_ok if c[0] == "deeplink"]
        assert deal is not None and reason == ""
        assert deal["link_url"] == "https://link.coupang.com/a/bStopOnFirst"
        assert len(dl_calls_ok) == 1
    finally:
        await http2.aclose()

    # Case 3: A갈래 검색 결과 5개 모두 일반 URL 이어도 deeplink 호출은 최대 2회
    calls_a: list[tuple[str, str]] = []
    budget3 = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    five_plain = [
        _cp_item(
            product_id=9100 + i,
            name=f"유리 오일 스프레이어 {i}",
            price=12000 + i * 500,
            url=f"https://www.coupang.com/vp/products/{9100 + i}",
            category="주방용품>조리도구",
        )
        for i in range(5)
    ]
    client3, http3 = _make_real_coupang_client({"오일 스프레이어": five_plain}, deeplink_map={}, budget=budget3, call_log=calls_a)
    bot.coupang = client3
    bot.budget = budget3
    try:
        deal_a, _ = await reel_finder.match_product_and_referral(
            bot, "오일 스프레이어", video_category="kitchen", return_detail=True
        )
        assert deal_a is None
        assert len([c for c in calls_a if c[0] == "deeplink"]) == 2
    finally:
        await http3.aclose()

    # Case 4: 이미 레퍼럴이 붙은 최근 딜이 있으면 deeplink 호출 0회로 즉시 채택
    queued(
        bot,
        product_id="coupang:999001",
        name="전동 청소솔 무선 브러시 레퍼럴완료",
        shop="coupang",
        price=21000,
        url="https://www.coupang.com/vp/products/999001",
        affiliate_url="https://link.coupang.com/a/bAlreadyRef",
    )
    calls_zero: list[tuple[str, str]] = []
    budget4 = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    client4, http4 = _make_real_coupang_client({"전동 청소솔": []}, deeplink_map={}, budget=budget4, call_log=calls_zero)
    bot.coupang = client4
    bot.budget = budget4
    try:
        deal_z, reason_z = await reel_finder.match_product_and_referral(
            bot, "전동 청소솔", video_category="cleaning", return_detail=True
        )
        assert deal_z is not None and reason_z == ""
        assert deal_z["link_url"] == "https://link.coupang.com/a/bAlreadyRef"
        assert len([c for c in calls_zero if c[0] == "deeplink"]) == 0
    finally:
        await http4.aclose()


async def test_keyword_llm_only_called_while_search_budget_left_and_max_6_per_find(bot: DealBot) -> None:
    """검수 ③: 검색어 LLM 은 검색 예산이 남은 영상에만 호출되고, 찾기 1회 최대 6회로 제한."""
    # Case 1: 영상 10개 · 기본 per_find_cap=3 → 검색 3건 끝난 뒤 7개는 LLM 호출 0회 + waiting(대기)
    llm_calls_1: list[str] = []

    class CountingLLM:
        def __init__(self, sink: list[str]) -> None:
            self.sink = sink

        async def ask(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
            idx = len(self.sink) + 1
            self.sink.append(user)
            return {"keyword": f"실리콘 주방매트 {idx}", "category": "kitchen"}

    search_calls_1: list[tuple[str, str]] = []
    budget1 = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    search_map_1 = {
        f"실리콘 주방매트 {i}": [
            _cp_item(
                product_id=5000 + i,
                name=f"실리콘 주방매트 {i}형",
                price=11900,
                url=f"https://link.coupang.com/a/bMat{i}",
                category="주방용품>주방잡화",
            )
        ]
        for i in range(1, 11)
    }
    client1, http1 = _make_real_coupang_client(search_map_1, budget=budget1, call_log=search_calls_1)
    bot.coupang = client1
    bot.budget = budget1
    try:
        vids10 = [_video(f"llm_b_{i}", f"Viral Kitchen Find #{i} Must Have", score=95.0 - i) for i in range(10)]
        res1 = await reel_finder.refresh_candidates(
            bot,
            youtube_fetch_fn=lambda: _async_val(vids10),
            llm_asker=CountingLLM(llm_calls_1),
        )
        assert res1["added"] == 3
        assert res1["waiting"] == 7
        assert len(llm_calls_1) == 3  # 검색 예산 남은 3편에만 LLM 호출 (나머지 7편은 0회)
        assert res1["search_budget"]["llm_used"] == 3
        assert len([c for c in search_calls_1 if c[0] == "search"]) == 3
    finally:
        await http1.aclose()

    # Case 2: 검색 예산이 충분(또는 캐시 적중)해도 LLM 호출은 찾기 1회 최대 6회
    reel_finder.save_candidates(bot.db, [])
    llm_calls_2: list[str] = []
    budget2 = ApiBudget(30, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 20})
    client2, http2 = _make_real_coupang_client(search_map_1, budget=budget2)
    bot.coupang = client2
    bot.budget = budget2
    try:
        vids10_b = [_video(f"llm_cap_{i}", f"Amazon Home Gadget #{i} Viral", score=95.0 - i) for i in range(10)]
        res2 = await reel_finder.refresh_candidates(
            bot,
            youtube_fetch_fn=lambda: _async_val(vids10_b),
            llm_asker=CountingLLM(llm_calls_2),
            per_find_cap=10,
            daily_cap=20,
        )
        assert len(llm_calls_2) == reel_finder.REEL_KW_LLM_PER_FIND_CAP == 6
        assert res2["search_budget"]["llm_used"] == 6
        assert res2["search_budget"]["llm_cap"] == 6
        assert res2["waiting"] == 4  # 7~10번째는 LLM 상한으로 건너뛰어 waiting 저장
    finally:
        await http2.aclose()


async def test_daily_8_cap_counts_failed_coupang_search_api_calls(bot: DealBot) -> None:
    """검수 ④: 쿠팡 search API 를 실제로 부른 호출이면 실패(HTTP 500 등)해도 하루 8회·1회 상한에 센다."""
    t0 = datetime(2026, 12, 13, 11, 0, tzinfo=UTC)
    calls: list[tuple[str, str]] = []
    budget = ApiBudget(20, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 10})
    search_map: dict[str, Any] = {
        "전동 청소솔": RuntimeError("coupang 500 error 1"),
        "야채 다지기": RuntimeError("coupang 500 error 2"),
        "오일 스프레이어": RuntimeError("coupang 500 error 3"),
    }
    client, http = _make_real_coupang_client(search_map, budget=budget, call_log=calls)
    bot.coupang = client
    bot.budget = budget
    try:
        # 3건 모두 HTTP 500 실패해도 daily_used == 3 으로 기록되어야 함
        run_b = {"used": 0, "deeplink_used": 0, "llm_used": 0, "cache_hits": 0}
        for kw in ("전동 청소솔", "야채 다지기", "오일 스프레이어"):
            deal, reason = await reel_finder.match_product_and_referral(
                bot, kw, run_budget=run_b, per_find_cap=5, daily_cap=8, now=t0, return_detail=True
            )
            assert deal is None and reason == "zero"
        assert run_b["used"] == 3
        assert reel_finder._daily_search_used(bot.db, now=t0) == 3

        # 하루 누적 7회 상태에서 1회 실패하면 8/8 도달 → 다음 검색은 실제 API 호출 없이 budget 차단
        bot.db.kv_set(reel_finder.KV_REEL_SEARCH_DAILY, json.dumps({"day": "2026-12-13", "used": 7}))
        before = len(calls)
        deal1, reason1 = await reel_finder.match_product_and_referral(
            bot, "전동 청소솔", run_budget={"used": 0, "deeplink_used": 0, "llm_used": 0, "cache_hits": 0},
            per_find_cap=5, daily_cap=8, now=t0, return_detail=True,
        )
        assert deal1 is None and reason1 == "zero"
        assert len(calls) == before + 1
        assert reel_finder._daily_search_used(bot.db, now=t0) == 8

        deal2, reason2 = await reel_finder.match_product_and_referral(
            bot, "야채 다지기", run_budget={"used": 0, "deeplink_used": 0, "llm_used": 0, "cache_hits": 0},
            per_find_cap=5, daily_cap=8, now=t0, return_detail=True,
        )
        assert deal2 is None and reason2 == "budget"
        assert len(calls) == before + 1  # 하루 8회 상한 도달 → 추가 API 호출 0
    finally:
        await http.aclose()


def test_per_find_cap_aligned_with_hourly_reel_cap() -> None:
    """검수 ⑤: REEL_SEARCH_PER_FIND_CAP <= CoupangConfig.reel_search_per_hour (둘 다 3)."""
    from dealbot.config import CoupangConfig

    cfg = CoupangConfig()
    assert cfg.reel_search_per_hour == 3
    assert reel_finder.REEL_SEARCH_PER_FIND_CAP == 3
    assert reel_finder.REEL_SEARCH_PER_FIND_CAP <= cfg.reel_search_per_hour
    assert reel_finder.REEL_DEEPLINK_PER_FIND_CAP == 2
    assert reel_finder.REEL_KW_LLM_PER_FIND_CAP == 6


async def test_review3_real_1214_mismatches_rejected_and_good_pair_passes(bot: DealBot) -> None:
    """검수 3차 고정 시험: 12/14 실제 오매칭 3건 전부 제외 + 맞는 짝(싱크대 수세미 거치대→수세미 거치대) 통과."""
    # 1) categories_compatible: 영상 종류가 other 면 False (바이럴 후드 → 무지 후드티 차단)
    assert reel_finder.categories_compatible("other", "남녀공용 무지 후드티", "패션의류>남성의류>후드티") is False
    assert reel_finder.categories_compatible("other", "남녀공용 무지 후드티", "패션의류>남성의류>후드티", video_kw="바이럴 후드") is False
    # 책·도서 칸도 즉시 False
    assert reel_finder.categories_compatible("storage", "건축 책 3권 세트", "도서>예술/건축", video_kw="정리함") is False

    # 2) 실제 3건 + 맞는 짝 1건을 한 번에 refresh_candidates 로 End-to-End 검증
    kw_map = {
        "v_grain": {"keyword": "회전 곡물 디스펜서", "category": "kitchen"},
        "v_hood": {"keyword": "바이럴 후드", "category": "other"},
        "v_sponge": {"keyword": "싱크대 수세미 거치대", "category": "kitchen"},
    }
    kw_calls: list[str] = []
    verify_calls: list[str] = []

    class FakeKwLLM:
        async def ask(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
            kw_calls.append(user)
            if "Grain Dispenser" in user:
                return kw_map["v_grain"]
            if "Viral Hood" in user:
                return kw_map["v_hood"]
            if "Sink Sponge" in user:
                return kw_map["v_sponge"]
            return {"keyword": "", "category": "other"}

    class FakeVerifyHaiku:
        async def ask(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
            verify_calls.append(user)
            # 회전 곡물 디스펜서 vs 양념통 세트 → 다른 물건(no)
            if "회전 곡물 디스펜서" in user and "양념통 세트" in user:
                return {"same": False, "answer": "no"}
            return {"same": False, "answer": "no"}

    search_map: dict[str, Any] = {
        "회전 곡물 디스펜서": [
            _cp_item(
                product_id=7001,
                name="자석 양념통 세트 6종 주방 스파이스랙",
                price=18900,
                url="https://link.coupang.com/a/bSpiceWrong",
                category="주방용품>조리도구>양념통",
            )
        ],
        "바이럴 후드": [
            _cp_item(
                product_id=7002,
                name="남녀공용 오트밀 무지 후드티 기모",
                price=22900,
                url="https://link.coupang.com/a/bHoodWrong",
                category="패션의류>남성의류>후드티",
            )
        ],
        "싱크대 수세미 거치대": [
            _cp_item(
                product_id=7003,
                name="스테인리스 주방 수세미 거치대 물빠짐 트레이",
                price=12900,
                url="https://link.coupang.com/a/bSpongeOk",
                category="주방용품>수납정리",
            )
        ],
    }
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    client, http = _make_real_coupang_client(search_map, budget=budget)
    bot.coupang = client
    bot.budget = budget
    try:
        vids = [
            # 실제 사례 1: 회전 곡물 디스펜서 → 양념통 세트 (같은 kitchen 이지만 핵심 물건 이름 불일치 + haiku no → 제외)
            _video("v_grain_1214", "Rotating Grain Dispenser Kitchen Organizer", score=94.0),
            # 실제 사례 2: 바이럴 후드 → 무지 후드티 (종류 other → mismatch 제외, 쿠팡 검색 0회)
            _video("v_hood_1214", "Viral Hood Must See", score=92.0),
            # 실제 사례 3: 'Amazon home buys' 모음 → 건축 책 3권 (수집 단계 모음 영상 제외, LLM/검색 0회)
            _video("v_comp_1214", "Amazon home buys for small spaces", desc="architecture books and decor", score=90.0),
            # 맞는 짝: 싱크대 수세미 거치대 → 수세미 거치대 (통과!)
            _video("v_sponge_1214", "Sink Sponge Holder Caddy Kitchen", score=88.0),
        ]
        res = await reel_finder.refresh_candidates(
            bot,
            youtube_fetch_fn=lambda: _async_val(vids),
            llm_asker=FakeKwLLM(),
            verify_llm_asker=FakeVerifyHaiku(),
        )
        assert res["ok"] is True
        assert res["added"] == 1
        assert [c["video_id"] for c in res["candidates"]] == ["v_sponge_1214"]
        assert "수세미 거치대" in res["candidates"][0]["deal"]["title"]
        # 3건 전부 제외 사유 집계 확인: 모음 영상 1 + 불일치 2(곡물디스펜서→양념통 + 바이럴후드 other)
        assert res["drop_reasons"]["compilation"] == 1
        assert res["drop_reasons"]["mismatch"] == 2
        assert "모음 영상 1" in res["summary_text"]
        # 양념통 세트만 haiku 검증 1회 호출, 수세미 거치대는 핵심 낱말('수세미') 일치로 LLM 검증 0회!
        assert len(verify_calls) == 1
        assert "양념통 세트" in verify_calls[0]
    finally:
        await http.aclose()


async def test_review3_core_item_name_llm_verify_yes_no_and_6_cap(bot: DealBot) -> None:
    """검수 3차 ②: 핵심 물건 낱말 없을 때 haiku 1회 yes/no 판정 · 6회 상한 초과 시 제외."""
    # 핵심 물건 낱말 추출 검증
    assert reel_finder.extract_core_item_tokens("회전 곡물 디스펜서") == ["곡물", "디스펜서"]
    assert reel_finder.has_core_item_token("회전 곡물 디스펜서", "자석 양념통 세트") is False
    assert reel_finder.has_core_item_token("싱크대 수세미 거치대", "수세미 거치대") is True

    # 1) 핵심 낱말이 없어도 haiku 가 yes 라면 통과 (동의어: 곡물 디스펜서 ↔ 잡곡 보관함)
    calls_yes: list[str] = []

    class YesLLM:
        async def ask(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
            calls_yes.append(user)
            return {"same": True, "answer": "yes"}

    budget1 = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    client1, http1 = _make_real_coupang_client(
        {
            "회전 곡물 디스펜서": [
                _cp_item(
                    product_id=7101,
                    name="6칸 회전 잡곡 보관함 밀폐 주방용기",
                    price=29900,
                    url="https://link.coupang.com/a/bGrainOk",
                    category="주방용품>밀폐용기",
                )
            ]
        },
        budget=budget1,
    )
    bot.coupang = client1
    bot.budget = budget1
    try:
        rb = {"used": 0, "deeplink_used": 0, "llm_used": 0, "cache_hits": 0}
        deal_ok, why_ok = await reel_finder.match_product_and_referral(
            bot,
            "회전 곡물 디스펜서",
            video_category="kitchen",
            video_title="Rotating Grain Dispenser",
            run_budget=rb,
            verify_llm_asker=YesLLM(),
            return_detail=True,
        )
        assert deal_ok is not None and why_ok == ""
        assert len(calls_yes) == 1
        assert rb["llm_used"] == 1

        # 2) 찾기 1회 LLM 상한(6회)이 이미 다 찬 상태면 LLM 을 부르지 않고 즉시 제외(mismatch)!
        rb_full = {"used": 0, "deeplink_used": 0, "llm_used": 6, "cache_hits": 0}
        deal_cap, why_cap = await reel_finder.match_product_and_referral(
            bot,
            "회전 곡물 디스펜서",
            video_category="kitchen",
            video_title="Rotating Grain Dispenser",
            run_budget=rb_full,
            verify_llm_asker=YesLLM(),
            return_detail=True,
        )
        assert deal_cap is None and why_cap == "mismatch"
        assert len(calls_yes) == 1  # 상한 도달 → 추가 LLM 호출 0회
    finally:
        await http1.aclose()


async def test_review3_compilation_filter_and_household_price_and_book_guard(bot: DealBot) -> None:
    """검수 3차 ③④: 모음 영상 판별 · 생활용품 10만원 초과 제외 · 책/도서 칸 제외."""
    # ③ 모음 영상 판별
    for comp_title in (
        "Amazon home buys",
        "Amazon Home Finds 2026",
        "Viral TikTok Haul",
        "Best Kitchen Products",
        "자취 꿀템 모음집",
        "쿠팡 꿀템 5가지 추천",
        "살림템 3가지",
        "Top 10 Kitchen Gadgets",
    ):
        assert reel_finder.is_compilation_video(comp_title) is True, comp_title
    for single_title in (
        "싱크대 수세미 거치대 추천",
        "Electric Spin Scrubber Review",
        "Rotating Grain Dispenser",
        "Electric Spin Scrubber Amazon Finds Must Have!",
    ):
        assert reel_finder.is_compilation_video(single_title) is False, single_title

    # ④ 도서·책 판별 (책상·책꽂이는 책이 아님)
    assert reel_finder.is_book_product("건축 책 3권", "도서>예술/건축") is True
    assert reel_finder.is_book_product("모던 건축 디자인 3권 세트", "생활용품") is True
    assert reel_finder.is_book_product("원목 책상 정리함", "가구/홈데코>수납") is False
    assert reel_finder.is_book_product("철제 책꽂이 선반", "가구/홈데코>수납") is False

    # ④ 생활용품 10만원 초과 제외(price) vs 10만원 이하 통과
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    search_map: dict[str, Any] = {
        "전동 청소솔": [
            _cp_item(
                product_id=7201,
                name="프리미엄 업소용 전동 청소솔 세트",
                price=149000,  # 생활용품 10만원 초과 → 제외!
                url="https://link.coupang.com/a/bTooExp",
                category="생활용품>청소용품>청소솔",
            )
        ],
        "데스크 정리함": [
            _cp_item(
                product_id=7202,
                name="건축 디자인 책 3권 정리함",
                price=38000,
                url="https://link.coupang.com/a/bBookSkip",
                category="도서>예술/건축",
            )
        ],
    }
    client, http = _make_real_coupang_client(search_map, budget=budget)
    bot.coupang = client
    bot.budget = budget
    try:
        d_exp, why_exp = await reel_finder.match_product_and_referral(
            bot, "전동 청소솔", video_category="cleaning", return_detail=True
        )
        assert d_exp is None and why_exp == "price"

        d_book, why_book = await reel_finder.match_product_and_referral(
            bot, "데스크 정리함", video_category="storage", return_detail=True
        )
        assert d_book is None and why_book == "mismatch"
    finally:
        await http.aclose()


async def test_review3_youtube_thumbnail_same_origin_proxy_under_strict_csp(bot: DealBot) -> None:
    """검수 3차 ⑤: 유튜브 썸네일이 엄격 CSP(img-src 'self') 아래 검은 박스 없이 동일 출처 중계로 표시된다."""
    from dealbot.dashboard.service import SECURITY_HEADERS

    # 엄격 CSP(img-src 'self' data: blob:) 는 그대로 유지
    assert "img-src 'self' data: blob:;" in SECURITY_HEADERS["Content-Security-Policy"]

    # thumbnail_url 이 비어 있는 후보도 표준 i.ytimg.com/vi/<id>/hqdefault.jpg 주소와 thumb_proxy_url 을 자동 부여
    vid = "dQw4w9WgXcQ"
    assert reel_finder.youtube_thumbnail_url(vid, "") == f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    reel_finder.save_candidates(
        bot.db,
        [
            {
                "id": "rc_thumb1",
                "video_id": vid,
                "platform": "youtube",
                "title": "Sink Sponge Holder",
                "thumbnail_url": "",
                "source_url": f"https://www.youtube.com/shorts/{vid}",
                "status": "pending",
                "has_referral": True,
                "score": 88.0,
                "deal": {"mall": "쿠팡", "title": "수세미 거치대", "price": 12900},
            }
        ],
    )

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    st_s, state_d, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert st_s == 200 and state_d["ok"] is True
    c0 = state_d["candidates"][0]
    assert c0["thumbnail_url"] == f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    assert c0["thumb_proxy_url"] == f"/dashboard/api/dealreel/thumb?vid={vid}"

    # GET /dashboard/api/dealreel/thumb?vid=<id> 동일 출처 200 image/jpeg + 2회차 디스크 캐시 적중
    fetched: list[str] = []
    fake_jpg = b"\xff\xd8\xff\xe0" + b"JFIF_THUMB_OK" * 20 + b"\xff\xd9"

    async def fake_thumb_fetch(video_id: str) -> tuple[bytes, str]:
        fetched.append(video_id)
        return fake_jpg, "image/jpeg"

    desk.thumb_fetch_fn = fake_thumb_fetch
    r1 = await bot.web.dispatch("GET", f"/dashboard/api/dealreel/thumb?vid={vid}", h)
    assert r1[0] == 200 and r1[1] == fake_jpg and r1[2] == "image/jpeg"
    assert fetched == [vid]

    r2 = await bot.web.dispatch("GET", f"/dashboard/api/dealreel/thumb?vid={vid}", h)
    assert r2[0] == 200 and r2[1] == fake_jpg
    assert fetched == [vid]  # 캐시 히트 → 추가 네트워크 요청 0

    # 잘못된 vid / 경로 탐색 시도는 400 차단
    r_bad = await bot.web.dispatch("GET", "/dashboard/api/dealreel/thumb?vid=../etc/passwd", h)
    assert r_bad[0] == 400

    # 썸네일 다운로드 실패(네트워크 차단 등) 시 404 대신 200 회색 PNG 자리표시 반환 + 디스크 캐시 미저장
    offline_vid = "offLineVid99"
    offline_tries: list[str] = []

    async def fail_thumb_fetch(video_id: str) -> None:
        offline_tries.append(video_id)
        return None

    desk.thumb_fetch_fn = fail_thumb_fetch
    r_off1 = await bot.web.dispatch("GET", f"/dashboard/api/dealreel/thumb?vid={offline_vid}", h)
    assert r_off1[0] == 200 and r_off1[2] == "image/png"
    assert r_off1[1].startswith(b"\x89PNG\r\n\x1a\n")
    assert r_off1[3].get("Cache-Control") == "no-store"
    assert not (desk.thumbs_dir / f"{offline_vid}.jpg").exists()

    # 캐시에 저장하지 않았으므로 재요청 시 다시 fetch 시도
    r_off2 = await bot.web.dispatch("GET", f"/dashboard/api/dealreel/thumb?vid={offline_vid}", h)
    assert r_off2[0] == 200 and len(offline_tries) == 2

    # dealreel.js 가 외부 호스트 대신 동일 출처 /thumb?vid= 를 쓰는지 확인
    js_path = Path(__file__).resolve().parents[1] / "src" / "dealbot" / "dashboard" / "static" / "dealreel.js"
    js_src = js_path.read_text(encoding="utf-8")
    assert "/thumb?vid=" in js_src
    assert "ytimg.com" not in js_src


async def test_review3_fashion_always_requires_haiku_verify_and_respects_6_cap(bot: DealBot) -> None:
    """검수 3차 추가 ②: fashion(옷·신발) 칸은 핵심 낱말('후드티')이 상품명에 있어도 항상 haiku 판정 필수 · 6회 상한."""
    assert reel_finder.has_core_item_token("후드티", "남녀공용 무지 후드티 기모") is True

    calls: list[str] = []

    class FashionJudgeLLM:
        def __init__(self, ans: str) -> None:
            self.ans = ans

        async def ask(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
            calls.append(user)
            return {"same": self.ans == "yes", "answer": self.ans}

    search_map: dict[str, Any] = {
        "후드티": [
            _cp_item(
                product_id=7301,
                name="남녀공용 무지 후드티 기모 오버핏",
                price=24900,
                url="https://link.coupang.com/a/bPlainHoodie",
                category="패션의류>남성의류>후드티",
            )
        ]
    }
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    client, http = _make_real_coupang_client(search_map, budget=budget)
    bot.coupang = client
    bot.budget = budget
    try:
        # 1) 'Viral Hoodie' → 검색어 '후드티' → '무지 후드티': 핵심 낱말이 겹쳐도 haiku 가 no 면 제외(mismatch)!
        rb1 = {"used": 0, "deeplink_used": 0, "llm_used": 0, "cache_hits": 0}
        d_no, why_no = await reel_finder.match_product_and_referral(
            bot,
            "후드티",
            video_category="fashion",
            video_title="Viral Blanket Travel Hoodie",
            run_budget=rb1,
            verify_llm_asker=FashionJudgeLLM("no"),
            return_detail=True,
        )
        assert d_no is None and why_no == "mismatch"
        assert len(calls) == 1 and rb1["llm_used"] == 1

        # 2) haiku 가 yes 로 판정하면 통과
        rb2 = {"used": 0, "deeplink_used": 0, "llm_used": 0, "cache_hits": 0}
        d_yes, why_yes = await reel_finder.match_product_and_referral(
            bot,
            "후드티",
            video_category="fashion",
            video_title="Oversized Fleece Plain Hoodie",
            run_budget=rb2,
            verify_llm_asker=FashionJudgeLLM("yes"),
            return_detail=True,
        )
        assert d_yes is not None and why_yes == ""
        assert len(calls) == 2 and rb2["llm_used"] == 1

        # 3) 찾기 1회 LLM 상한(6회)이 모자라면 LLM 호출 0회로 즉시 제외(mismatch)!
        rb_cap = {"used": 0, "deeplink_used": 0, "llm_used": 6, "cache_hits": 0}
        d_cap, why_cap = await reel_finder.match_product_and_referral(
            bot,
            "후드티",
            video_category="fashion",
            video_title="Oversized Fleece Plain Hoodie",
            run_budget=rb_cap,
            verify_llm_asker=FashionJudgeLLM("yes"),
            return_detail=True,
        )
        assert d_cap is None and why_cap == "mismatch"
        assert len(calls) == 2  # 상한 도달 → 추가 호출 0
    finally:
        await http.aclose()


def test_review3_book_product_punctuation_and_cover_terms_without_category() -> None:
    """검수 3차 추가 ③: '전3권,' 쉼표·마침표·괄호·하이픈 및 '하드커버·소프트커버·페이퍼백' 카테고리 없이 True."""
    for book_name in (
        "Advanced Architecture 1~3 세트 - 전3권, 하드커버",
        "세계 건축사 전5권.",
        "미니멀 인테리어 가이드 (2권)",
        "디자인 입문 3권-완결",
        "모던 리빙 아트북 소프트커버",
        "영문 소설 클래식 페이퍼백",
        "Modern Interiors Hardcover",
        "Design Classics Paperback",
    ):
        assert reel_finder.is_book_product(book_name, "") is True, book_name

    # 도서가 아닌 일반 생활용품은 False 유지
    for non_book in (
        "원목 책상 정리함",
        "철제 책꽂이 선반",
        "권총형 고압 분무기",
        "스테인리스 수세미 거치대",
    ):
        assert reel_finder.is_book_product(non_book, "") is False, non_book


async def test_review4_waiting_auto_retry_in_tick_offpeak_and_shared_budget(
    bot: DealBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """검수 4차 ①: tick() 이 예산 대기(waiting) 후보만 자동 재시도 (공용 몫 체크 · 00~07시 KST 우선 · 1시간 간격 · 상한 유지 · 최근 찾기 갱신)."""
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)

    waiting_4 = [
        {
            "id": f"rc_w{i}",
            "video_id": f"waitVid{i:04d}",
            "platform": "youtube",
            "title": title,
            "channel_title": "SingleGadget",
            "source_credit": "@singlegadget",
            "thumbnail_url": "",
            "source_url": f"https://www.youtube.com/shorts/waitVid{i:04d}",
            "views": 600_000,
            "region": "global",
            "score": 90.0 - i,
            "keyword": kw,
            "video_category": cat,
            "deal": None,
            "has_referral": False,
            "status": "waiting",
        }
        for i, (title, kw, cat) in enumerate(
            [
                ("Electric Spin Scrubber Review", "전동 청소솔", "cleaning"),
                ("Vegetable Chopper Shorts", "야채 다지기", "kitchen"),
                ("Glass Oil Sprayer Review", "오일 스프레이어", "kitchen"),
                ("Sink Sponge Holder Caddy", "싱크대 수세미 거치대", "kitchen"),
            ],
            start=1,
        )
    ]
    reel_finder.save_candidates(bot.db, waiting_4)

    search_map: dict[str, Any] = {
        "전동 청소솔": [_cp_item(product_id=8101, name="무선 전동 청소솔 세트", price=22900, url="https://link.coupang.com/a/bRetry1", category="생활용품>청소용품")],
        "야채 다지기": [_cp_item(product_id=8102, name="만능 야채 다지기 채칼", price=14900, url="https://link.coupang.com/a/bRetry2", category="주방용품>조리도구")],
        "오일 스프레이어": [_cp_item(product_id=8103, name="유리 오일 스프레이어", price=9900, url="https://link.coupang.com/a/bRetry3", category="주방용품>조리도구")],
        "싱크대 수세미 거치대": [_cp_item(product_id=8104, name="스테인리스 수세미 거치대", price=12900, url="https://link.coupang.com/a/bRetry4", category="주방용품>수납정리")],
    }
    calls: list[tuple[str, str]] = []
    busy_budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    for _ in range(7):
        busy_budget.record("search")  # 공용 몫 7/7 다 찬 상태 → reel available() == False
    client_busy, http_busy = _make_real_coupang_client(search_map, budget=busy_budget, call_log=calls)
    bot.coupang = client_busy
    bot.budget = busy_budget

    # 유튜브 fetcher 는 절대 호출되면 안 됨 (대기 재시도 전용)
    yt_called = False

    async def fail_if_yt_called() -> list[dict[str, Any]]:
        nonlocal yt_called
        yt_called = True
        return []

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    desk.youtube_fetch_fn = fail_if_yt_called

    # 1) 공용 몫이 꽉 찼으면(available('reel') False) 재시도 건너뜀 + 타이머 미기록
    t_off1 = datetime(2026, 12, 14, 17, 30, tzinfo=UTC)  # 2026-12-15 02:30 KST (00~07시 한가한 시간)
    try:
        ran_busy = await reel_finder.tick(bot, now=t_off1)
        assert ran_busy == []
        assert calls == []
        assert bot.db.kv_get(reel_finder.KV_LAST_WAITING_RETRY_AT) is None
    finally:
        await http_busy.aclose()

    # 2) 00~07시 KST 공용 몫이 비었을 때: 찾기당 3회 상한대로 3건 연결 + 1건 대기 + '최근 찾기' 갱신
    free_budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
    client_free, http_free = _make_real_coupang_client(search_map, budget=free_budget, call_log=calls)
    bot.coupang = client_free
    bot.budget = free_budget
    try:
        ran1 = await reel_finder.tick(bot, now=t_off1)
        assert ran1 == ["reel_retry:3"]
        assert yt_called is False
        assert len([c for c in calls if c[0] == "search"]) == 3
        last_sum = reel_finder.load_last_find_summary(bot.db)
        assert last_sum is not None
        assert last_sum["mode"] == "retry_waiting"
        assert "대기 재시도:" in last_sum["text"]
        assert last_sum["added"] == 3 and last_sum["waiting"] == 1

        # 3) 10분 뒤(02:40 KST, < 20분)에는 재시도 안 함
        ran_soon = await reel_finder.tick(bot, now=t_off1 + timedelta(minutes=10))
        assert ran_soon == []

        # 4) 21분 뒤(02:51 KST, 00~07시 KST 우선 간격 20분 경과) + 새 시간당 예산 → 남은 1건 마저 연결!
        free_budget2 = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
        bot.coupang.budget = free_budget2
        bot.budget = free_budget2
        ran2 = await reel_finder.tick(bot, now=t_off1 + timedelta(minutes=21))
        assert ran2 == ["reel_retry:1"]
        assert len([c for c in calls if c[0] == "search"]) == 4
        assert all(c["status"] == "pending" for c in reel_finder.load_candidates(bot.db))

        # 5) 평시(14:00 KST) 공용 몫 일부 사용 중(shared_idle=False)엔 1시간 간격 준수 확인
        reel_finder.save_candidates(bot.db, [waiting_4[0]])
        t_day = datetime(2026, 12, 15, 5, 0, tzinfo=UTC)  # 14:00 KST
        bot.db.kv_set(reel_finder.KV_LAST_WAITING_RETRY_AT, t_day.isoformat(timespec="seconds"))
        part_budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 3})
        part_budget.record("search")  # 1건 사용 중 → shared_idle=False, available('reel')=True
        bot.coupang.budget = part_budget
        bot.budget = part_budget
        assert await reel_finder.tick(bot, now=t_day + timedelta(minutes=30)) == []
        ran_day = await reel_finder.tick(bot, now=t_day + timedelta(minutes=61))
        assert ran_day == ["reel_retry:1"]
    finally:
        await http_free.aclose()


async def test_review4_waiting_candidates_rendered_as_gray_cards_and_skippable(bot: DealBot) -> None:
    """검수 4차 ②: 대기(waiting) 후보도 회색 카드('검색 차례 기다림' · 원본 열기/건너뛰기만)로 노출되고 건너뛰기 가능."""
    reel_finder.save_candidates(
        bot.db,
        [
            {
                "id": "rc_wait_ui_1",
                "video_id": "waitUiVid01",
                "platform": "youtube",
                "title": "Electric Spin Scrubber Review",
                "channel_title": "HomeReview",
                "source_credit": "@homereview",
                "thumbnail_url": "",
                "source_url": "https://www.youtube.com/shorts/waitUiVid01",
                "views": 820_000,
                "region": "global",
                "score": 86.0,
                "keyword": "전동 청소솔",
                "video_category": "cleaning",
                "deal": None,
                "has_referral": False,
                "status": "waiting",
            },
            {
                "id": "rc_wait_ui_2",
                "video_id": "waitUiVid02",
                "platform": "youtube",
                "title": "Vegetable Chopper Shorts",
                "channel_title": "KitchenReview",
                "source_credit": "@kitchenreview",
                "thumbnail_url": "",
                "source_url": "https://www.youtube.com/shorts/waitUiVid02",
                "views": 410_000,
                "region": "global",
                "score": 80.0,
                "keyword": "야채 다지기",
                "video_category": "kitchen",
                "deal": None,
                "has_referral": False,
                "status": "waiting",
            },
        ],
    )
    h = session_headers(bot)
    st_s, state_d, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert st_s == 200 and state_d["ok"] is True
    assert state_d["counts"]["candidates"] == 0
    assert state_d["counts"]["waiting"] == 2
    assert len(state_d["candidates"]) == 2
    assert state_d["candidates"][0]["status"] == "waiting"
    assert state_d["candidates"][0]["thumb_proxy_url"] == "/dashboard/api/dealreel/thumb?vid=waitUiVid01"

    # waiting 후보 건너뛰기 동작 확인
    st_sk, res_sk, _ = await post_json(bot, "/dashboard/api/dealreel/candidate_skip", {"candidate_id": "rc_wait_ui_1"}, h)
    assert st_sk == 200 and res_sk["ok"] is True
    _, state_after, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert state_after["counts"]["waiting"] == 1

    # dealreel.js 가 waiting 회색 카드('.dr-cand wait', '검색 차례 기다림')와 원본 열기·건너뛰기만 렌더하는지 확인
    js_path = Path(__file__).resolve().parents[1] / "src" / "dealbot" / "dashboard" / "static" / "dealreel.js"
    js_src = js_path.read_text(encoding="utf-8")
    assert "dr-cand wait" in js_src
    assert "검색 차례 기다림" in js_src
    assert "waitingCands" in js_src


def test_review4_single_product_queries_and_title_priority_scoring() -> None:
    """검수 4차 ③: 유튜브 수집 검색어가 단일 상품 꼴(모음 키워드 0)이고, 한 물건 이름 제목에 우선 점수 부여."""
    assert len(reel_finder.GLOBAL_VIRAL_QUERIES) >= 3
    assert len(reel_finder.KR_VIRAL_QUERIES) >= 2
    for q in (*reel_finder.GLOBAL_VIRAL_QUERIES, *reel_finder.KR_VIRAL_QUERIES):
        assert reel_finder.is_compilation_video(q) is False, q
        low = q.lower()
        for bad in ("finds", "buys", "haul", "products", "gadgets", "모음"):
            assert bad not in low, (q, bad)

    # 단일 상품 제목 판별
    assert reel_finder.has_single_product_title("This Electric Spin Scrubber is Genius") is True
    assert reel_finder.has_single_product_title("싱크대 수세미 거치대 실사용 리뷰") is True
    assert reel_finder.has_single_product_title("Amazon home buys") is False
    assert reel_finder.has_single_product_title("Cool random video") is False

    # 같은 조회수·반응 조건에서 단일 물건 제목 > 일반 제목 > 모음 영상 점수 순
    common = dict(views=150_000, likes=5_000, comments=100, days_old=10.0, subscribers=50_000, region="global")
    sc_single = reel_finder.score_candidate(**common, title="Electric Spin Scrubber Review")
    sc_plain = reel_finder.score_candidate(**common, title="Cool random video")
    sc_comp = reel_finder.score_candidate(**common, title="Amazon home buys")
    assert sc_single > sc_plain > sc_comp
    assert sc_single - sc_plain >= 7.5



