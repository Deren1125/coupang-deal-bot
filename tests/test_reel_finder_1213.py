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
    budget = ApiBudget(10, reserve={"deeplink": 3}, caps={"deeplink": 7, "photo": 2, "reel": 4})
    search_map: dict[str, Any] = {
        # 1) 0건 (검색 예외 → warning 로그 + zero)
        "미니 가습기": RuntimeError("upstream 500"),
        # 2) 가격 0원 → price
        "보풀 제거기": [
            _cp_item(
                product_id=3001, name="충전식 보풀 제거기", price=0,
                url="https://link.coupang.com/a/bPrice0", category="생활용품>세탁용품>보풀제거기",
            )
        ],
        # 3) 레퍼럴 없음 (deeplink 응답 비어 있음) → referral
        "무선 센서등": [
            _cp_item(
                product_id=3002, name="무선 센서등 LED", price=12900,
                url="https://www.coupang.com/vp/products/3002", category="조명>센서등",
            )
        ],
        # 4) 종류 불일치 (kitchen 영상 vs fashion 상품) → mismatch
        "야채 다지기": [
            _cp_item(
                product_id=3003, name="남성 반팔 티셔츠 코튼", price=15000,
                url="https://link.coupang.com/a/bShirt03", category="패션의류>남성의류>티셔츠",
            )
        ],
        # 5) 5번째 후보는 per_find_cap=4 초과 → budget (waiting)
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

    async def fake_yt_5() -> list[dict[str, Any]]:
        return [
            _video("d_zero", "Mini Humidifier Desk", score=95.0),
            _video("d_price", "Fabric Shaver Lint Remover", score=90.0),
            _video("d_ref", "Motion Sensor Light Hallway", score=85.0),
            _video("d_mis", "Vegetable Chopper Kitchen", score=80.0),
            _video("d_bud", "Glass Oil Sprayer", score=75.0),
        ]

    desk.youtube_fetch_fn = fake_yt_5
    try:
        with caplog.at_level(logging.WARNING, logger="dealbot.dashboard.reel_finder"):
            st_f, res_f, _ = await post_json(bot, "/dashboard/api/dealreel/find", {}, h)
        assert st_f == 200 and res_f["ok"] is True
        assert res_f["added"] == 0
        assert res_f["waiting"] == 1
        assert res_f["drop_reasons"] == {
            "budget": 1,
            "zero": 1,
            "price": 1,
            "referral": 1,
            "mismatch": 1,
        }
        for label in ("예산 1", "0건 1", "가격 1", "레퍼럴 1", "불일치 1"):
            assert label in res_f["reason_summary"]
            assert label in res_f["summary_text"]
        assert any("coupang search failed" in rec.message and rec.levelno == logging.WARNING for rec in caplog.records)

        # GET /dashboard/api/dealreel/state 에도 last_find_summary 와 waiting 수 노출 확인
        st_s, state_d, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
        assert st_s == 200 and state_d["ok"] is True
        assert state_d["counts"]["waiting"] == 1
        assert state_d["last_find_summary"]["drop_reasons"] == res_f["drop_reasons"]
        assert "불일치 1" in state_d["last_find_summary"]["text"]
    finally:
        await http.aclose()
