"""12/10 딜 탭 '릴스 만들기' (dealreel.py + dealreel.js) 종합 테스트 (₩0 · 로그인/우회 0)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import dealreel
from dash_helpers import get_json, post_json, push_settings, queued, session_headers
from dealbot.dashboard.webapp import STATIC_DIR


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


async def test_dealreel_state_and_static_js_safety(bot: DealBot) -> None:
    queued(bot, name="초저소음 무선 선풍기 특가")
    h = session_headers(bot)
    status, data, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert status == 200
    assert data["ok"] is True
    assert data["max_video_mb"] == 100
    assert len(data["deals"]) >= 1
    d0 = data["deals"][0]
    assert "초저소음 무선 선풍기" in d0["title"]
    assert d0["price"] > 0 and "광고" in d0["disclosure"]

    # dealreel.js 안전 규칙 검증 (바깥 URL·eval·innerHTML·capture 금지)
    js_text = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "http://" not in js_text and "https://" not in js_text
    assert "eval(" not in js_text and "innerHTML" not in js_text and "capture" not in js_text
    assert "폰에 저장해서" in js_text and "신고된 출처" in js_text


async def test_dealreel_upload_make_publish_and_reported_source_block(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "test-tok-1210")

    queued(bot, name="실리콘 주방매트 대형", affiliate_url="https://link.coupang.com/a/bOwnerTest1")
    h = session_headers(bot)

    # 1) 딜 목록 조회
    st, state_doc, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert st == 200 and state_doc["deals"]
    deal_id = state_doc["deals"][0]["deal_id"]
    assert state_doc["deals"][0]["has_referral"] is True

    # 2) 폰 영상 업로드 (mp4 매직 헤더 포함 · route_stream 은 body_path 로 전달) → upload_id 반환
    fake_mp4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41" + b"\x00" * 512
    tmp_mp4 = bot.dashboard.api.dealreel.tmp_upload_path()  # type: ignore[union-attr]
    tmp_mp4.write_bytes(fake_mp4)
    up_hdrs = {
        **h,
        "content-type": "video/mp4",
        "content-length": str(len(fake_mp4)),
        "x-file-name": "phone_clip.mp4",
    }
    res_up = await bot.web.dispatch("POST", "/dashboard/api/dealreel/upload", up_hdrs, body_path=tmp_mp4)
    assert res_up[0] == 200, res_up[1]
    up_doc = json.loads(res_up[1])
    assert up_doc["ok"] is True and up_doc["upload_id"].startswith("dr_")
    upload_id = up_doc["upload_id"]

    # 2b) 잘못된 파일 확장자 → 415 거부
    tmp_bad = bot.dashboard.api.dealreel.tmp_upload_path()  # type: ignore[union-attr]
    tmp_bad.write_bytes(b"not a video file!!!!")
    bad_hdrs = {**h, "content-type": "text/plain", "content-length": "20", "x-file-name": "evil.exe"}
    res_bad = await bot.web.dispatch("POST", "/dashboard/api/dealreel/upload", bad_hdrs, body_path=tmp_bad)
    assert res_bad[0] == 415

    # 3) 로그인·차단 필요 URL 붙여넣기 → 400 + '폰에 저장해서' 안내 (12/15: 인스타 공개 /reel/ 은 쇼츠 서버 1회 시도 허용, 스토리·틱톡은 차단)
    for blocked in (
        "https://www.instagram.com/stories/daisolife/12345/",
        "https://www.tiktok.com/@daisolife/video/739999",
        "https://vm.tiktok.com/ZM9abc/",
    ):
        s_blk, d_blk, _ = await post_json(
            bot,
            "/dashboard/api/dealreel/make",
            {"deal_id": deal_id, "video_url": blocked, "source_credit": "@daisolife"},
            h,
        )
        assert s_blk == 400 and "폰에 저장해서" in d_blk["text"]

    # 3b) 정지 사진 주소(.jpg/.png) 붙여넣기 → 400 차단 (영상만 허용)
    s_img, d_img, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/make",
        {"deal_id": deal_id, "video_url": "https://cdn.example.test/item.jpg", "source_credit": "@daisolife"},
        h,
    )
    assert s_img == 400 and "사진" in d_img["text"]

    # 4) 영상 첨부했는데 출처 누락 → 400 거부
    s_nc, d_nc, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/make",
        {"deal_id": deal_id, "upload_id": upload_id, "source_credit": ""},
        h,
    )
    assert s_nc == 400 and "출처" in d_nc["text"]

    # 5) 정상 '만들기' → 쇼츠 서버 호출 검증 (mock shorts_call_fn)
    seen_calls: list[dict] = []

    def fake_shorts(base: str, token: str, payload: dict, video_path: Path | None) -> dict:
        seen_calls.append({"base": base, "token": token, "payload": payload, "has_video": video_path is not None and video_path.is_file()})
        return {
            "ok": True,
            "deal_id": payload["deal_id"],
            "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}_v_1234.mp4",
            "duration_sec": 10.5,
            "rendered_price": f"{payload['price']:,}원",
            "qc": {"ok": True, "errors": [], "probe": {"width": 1080, "height": 1920, "duration_sec": 10.5}},
        }

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    desk.shorts_call_fn = fake_shorts

    s_mk, d_mk, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/make",
        {
            "deal_id": deal_id,
            "upload_id": upload_id,
            "source_credit": "@daisolife",
            "highlights": ["주방 물기 싹 잡아주는 실리콘 매트", "지금 역대 최저가"],
        },
        h,
    )
    assert s_mk == 200 and d_mk["ok"] is True, d_mk
    reel = d_mk["reel"]
    assert reel["status"] == "preview"  # 주인 12/23: 만들면 미리보기 — '발행'을 눌러야 올라감
    assert d_mk["published"] is False and d_mk["preview"] is True
    assert reel["video_mode"] == "upload"
    assert reel["source_credit"] == "@daisolife"
    assert reel["mp4_url"].startswith("https://shorts.example.test/o-demo/deal_reels/")
    assert len(seen_calls) == 1 and seen_calls[0]["has_video"] is True

    # 6) '올리기' 한 번 → 7항목 자동 검사 통과 → @oneul_hot_deal 발행 + 댓글→DM 자동 켜기 (ig_dm:posts kv 저장)
    pub_calls: list[tuple[str, str]] = []

    async def fake_publish(vurl: str, cap: str) -> SimpleNamespace:
        pub_calls.append((vurl, cap))
        return SimpleNamespace(ok=True, message_id=987654321)

    desk.publish_fn = fake_publish
    s_pub, d_pub, _ = await post_json(bot, "/dashboard/api/dealreel/publish", {"reel_id": reel["id"]}, h)
    assert s_pub == 200 and d_pub["ok"] is True, d_pub
    assert d_pub["reel"]["status"] == "published"
    assert d_pub["dm_enabled"] is True
    assert d_pub["media_id"] == "987654321"
    assert len(pub_calls) == 1
    assert pub_calls[0][1].startswith("광고")
    assert "'링크' 댓글" in pub_calls[0][1]
    assert "영상: @daisolife" in pub_calls[0][1]

    dm_raw = bot.db.kv_get(dealreel.IG_DM_KV_KEY)
    assert dm_raw is not None
    dm_map = json.loads(dm_raw)
    assert "987654321" in dm_map and dm_map["987654321"]["enabled"] is True
    assert dm_map["987654321"]["keyword"] == "링크"

    # 7) 신고/삭제 처리 → 해당 출처(@daisolife)가 reported_sources 에 등록되고 재사용 시 409 차단!
    s_rep, d_rep, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/status",
        {"reel_id": reel["id"], "status": "reported", "reason": "원작자 삭제 요청"},
        h,
    )
    assert s_rep == 200 and d_rep["ok"] is True
    assert d_rep["blocked_credit"] == "@daisolife"

    s_again, d_again, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/make",
        {"deal_id": deal_id, "upload_id": upload_id, "source_credit": "DAISOLIFE"},
        h,
    )
    assert s_again == 409 and d_again["code"] == "reported_source"
    assert "신고된 출처" in d_again["text"]

    # 8) 12/10 주인 결정: 사진으로 만드는 릴스는 중단 — 영상 없이 만들기 요청 시 400 video_required 차단!
    s_photo, d_photo, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/make",
        {"deal_id": deal_id},
        h,
    )
    assert s_photo == 400 and d_photo["code"] == "video_required"


async def test_v5_price_card_basis_30d_history_vs_coupang_listed(
    bot: DealBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """딜 릴스 5차 ①: 가격 카드 '평소가'는 price_history 최근 30일 기록 기준, 없으면 '쿠팡 표시가' + 내림 후크 허용 여부 전송."""
    from datetime import UTC, datetime, timedelta
    from dealbot.models import Product

    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-v5-price")

    now = datetime.now(UTC)
    # A) 최근 30일 price_history 기록이 있고 실제로 내린 상품 (평균 29,000원 → 지금 19,900원)
    p_hist = Product(
        product_id="coupang:hist30",
        name="회전 양념통 정리대 2단",
        price=30000,
        original_price=35000,
        source="coupang",
        shop="coupang",
        url="https://www.coupang.com/vp/products/hist30",
    )
    from dataclasses import replace as dc_replace
    bot.db.record_observation(p_hist, now=now - timedelta(days=10))
    bot.db.record_observation(dc_replace(p_hist, price=28000), now=now - timedelta(days=3))
    queued(
        bot,
        product_id="coupang:hist30",
        name="회전 양념통 정리대 2단",
        shop="coupang",
        price=19900,
        original_price=35000,
        affiliate_url="https://link.coupang.com/a/bHist30",
    )

    # B) 최근 30일 price_history 기록이 있지만 내림이 없는 상품 (평균 15,000원 → 지금 15,000원)
    p_flat = Product(
        product_id="coupang:flat30",
        name="실리콘 싱크대 물막이",
        price=15000,
        original_price=22000,
        source="coupang",
        shop="coupang",
        url="https://www.coupang.com/vp/products/flat30",
    )
    bot.db.record_observation(p_flat, now=now - timedelta(days=5))
    queued(
        bot,
        product_id="coupang:flat30",
        name="실리콘 싱크대 물막이",
        shop="coupang",
        price=15000,
        original_price=22000,
        affiliate_url="https://link.coupang.com/a/bFlat30",
    )

    # C) 최근 30일 기록이 없는 상품 (45일 전 기록만 있거나 아예 없음 → '쿠팡 표시가' · 내림 후크 불가)
    p_old = Product(
        product_id="coupang:nohist",
        name="무선 미니 청소기 핸디형",
        price=40000,
        original_price=45000,
        source="coupang",
        shop="coupang",
        url="https://www.coupang.com/vp/products/nohist",
    )
    bot.db.record_observation(p_old, now=now - timedelta(days=45))
    queued(
        bot,
        product_id="coupang:nohist",
        name="무선 미니 청소기 핸디형",
        shop="coupang",
        price=24900,
        original_price=39000,
        affiliate_url="https://link.coupang.com/a/bNoHist",
    )

    h = session_headers(bot)
    st, state_doc, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert st == 200
    by_pid = {d["product_id"]: d for d in state_doc["deals"]}

    # state deals 검증
    assert by_pid["coupang:hist30"]["regular_price"] == 29000
    assert by_pid["coupang:hist30"]["regular_price_source"] == "최근 30일 평소가"
    assert by_pid["coupang:hist30"]["price_drop_hook_allowed"] is True
    assert by_pid["coupang:hist30"]["has_price_drop_record"] is True

    assert by_pid["coupang:flat30"]["regular_price"] == 15000
    assert by_pid["coupang:flat30"]["regular_price_source"] == "최근 30일 평소가"
    assert by_pid["coupang:flat30"]["price_drop_hook_allowed"] is False

    assert by_pid["coupang:nohist"]["regular_price"] == 39000
    assert by_pid["coupang:nohist"]["regular_price_source"] == "쿠팡 표시가"
    assert by_pid["coupang:nohist"]["price_drop_hook_allowed"] is False
    assert by_pid["coupang:nohist"]["lowest_price"] == 0

    # 쇼츠 서버로 보내는 payload 검증
    sent_payloads: list[dict] = []

    def fake_shorts(_base: str, _token: str, payload: dict, _vp: Path | None) -> dict:
        sent_payloads.append(payload)
        return {
            "ok": True,
            "mp4_url": f"/deal_reels/{payload['deal_id']}.mp4",
            "duration_sec": 14.0,
            "rendered_price": f"{payload['price']:,}원",
            "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 14.0}},
        }

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    desk.shorts_call_fn = fake_shorts

    for idx, pid in enumerate(("coupang:hist30", "coupang:nohist"), start=1):
        s_mk, d_mk, _ = await post_json(
            bot,
            "/dashboard/api/dealreel/make",
            {
                "deal_id": by_pid[pid]["deal_id"],
                "video_url": f"https://www.youtube.com/shorts/vidPriceTest{idx}",
                "source_credit": f"@creator{idx}",
            },
            h,
        )
        assert s_mk == 200 and d_mk["ok"] is True, d_mk

    p_with_hist, p_without_hist = sent_payloads[0], sent_payloads[1]
    assert p_with_hist["regular_price"] == 29000
    assert p_with_hist["regular_price_source"] == "최근 30일 평소가"
    assert p_with_hist["price_drop_hook_allowed"] is True
    assert p_with_hist["has_price_drop_record"] is True
    assert p_with_hist["price_history_count"] == 2

    assert p_without_hist["regular_price"] == 39000
    assert p_without_hist["regular_price_source"] == "쿠팡 표시가"
    assert p_without_hist["price_drop_hook_allowed"] is False
    assert p_without_hist["has_price_drop_record"] is False
    assert p_without_hist["price_history_count"] == 0

    # 캡션도 '쿠팡 표시가'와 '평소가'를 구분
    cap_nohist = dealreel.build_reel_caption(by_pid["coupang:nohist"], source_credit="@creator2")
    assert "쿠팡 표시가 39,000원 → 지금 24,900원" in cap_nohist
    cap_hist = dealreel.build_reel_caption(by_pid["coupang:hist30"], source_credit="@creator1")
    assert "최근 30일 평균가 29,000원 → 지금 19,900원" in cap_hist   # 12/24 검수: 30일 기록에서 온 값은 평균이라 그렇게 적는다


async def test_v5_dm_pause_status_line_and_ig_fetch_fail_and_video_only_candidates(
    bot: DealBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """딜 릴스 5차 ②·③·④: DM 멈춤 1줄 · 인스타 받기 실패 시 '폰에서 저장해 직접 올리기' · 사진만 있는 상품 후보 차단."""
    from datetime import UTC, datetime, timedelta
    from dealbot.dashboard import reel_finder
    from dealbot.publisher import ig_dm

    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-v5-ig")
    h = session_headers(bot)
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]

    # ② DM 멈춤 상태: 기본(정상) → 멈춤 설정(ig_dm:until + 이유, 비밀값 마스킹 포함)
    st0, d0, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert st0 == 200 and d0["dm_pause"]["paused"] is False
    assert "정상" in d0["dm_pause"]["line"]

    until_dt = datetime.now(UTC) + timedelta(hours=12)
    bot.db.kv_set(
        ig_dm.IG_DM_UNTIL_KEY,
        json.dumps({"until": until_dt.isoformat(timespec="seconds"), "reason": "메타 스팸/제한 오류(code=368) Bearer EAAGSECRETTOKEN1234567890"}),
    )
    st1, d1, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert st1 == 200 and d1["dm_pause"]["paused"] is True
    assert "멈춤" in d1["dm_pause"]["line"]
    assert "code=368" in d1["dm_pause"]["line"]
    assert "KST까지" in d1["dm_pause"]["line"]
    assert "EAAGSECRETTOKEN" not in d1["dm_pause"]["line"]

    # ④ 사진만 있는 상품은 릴스 후보로 올리지 않음 (refresh_candidates + save_candidates + state + pre_publish_qc)
    queued(
        bot,
        product_id="coupang:spin99",
        name="전동 청소솔 무선 브러시",
        shop="coupang",
        price=19900,
        affiliate_url="https://link.coupang.com/a/bSpin99",
    )

    async def fake_mixed_feed() -> list[dict]:
        return [
            # 사진만 있는 상품 3종 (영상 주소 없음 / .jpg 이미지 주소 / video_mode=photo)
            {
                "video_id": "",
                "platform": "coupang",
                "title": "Electric Spin Scrubber Photo Only",
                "source_url": "",
                "image_url": "https://cdn.example.test/scrubber.jpg",
                "score": 95.0,
                "keyword": "전동 청소솔",
            },
            {
                "video_id": "imgOnly01",
                "platform": "web",
                "title": "Electric Spin Scrubber JPG",
                "source_url": "https://cdn.example.test/scrubber.jpg",
                "score": 94.0,
                "keyword": "전동 청소솔",
            },
            {
                "video_id": "photoMode02",
                "platform": "youtube",
                "video_mode": "photo",
                "title": "Electric Spin Scrubber Slideshow",
                "source_url": "https://www.youtube.com/shorts/photoMode02",
                "score": 93.0,
                "keyword": "전동 청소솔",
            },
            # 영상이 있는 정상 후보 1건 (인스타 공개 릴스)
            {
                "video_id": "CxReelPub01",
                "platform": "instagram",
                "title": "Electric Spin Scrubber Reel",
                "channel_title": "HomeTips",
                "source_credit": "@hometips",
                "source_url": "https://www.instagram.com/reel/CxReelPub01/",
                "views": 650_000,
                "score": 88.0,
                "region": "global",
                "keyword": "전동 청소솔",
            },
        ]

    desk.youtube_fetch_fn = fake_mixed_feed
    st_f, res_f, _ = await post_json(bot, "/dashboard/api/dealreel/find", {}, h)
    assert st_f == 200 and res_f["ok"] is True
    assert res_f["added"] == 1
    assert res_f["dropped_no_video"] == 3
    assert len(res_f["candidates"]) == 1
    ig_cand = res_f["candidates"][0]
    assert ig_cand["video_id"] == "CxReelPub01"

    # pre_publish_qc 도 auto_motion / image / photo 모두 차단
    for bad_mode in ("photo", "image", "auto_motion", "still", "photo_only"):
        ok_qc, _ = reel_finder.pre_publish_qc(
            db=bot.db,
            deal=ig_cand["deal"],
            caption=dealreel.build_reel_caption(ig_cand["deal"], source_credit="@hometips"),
            source_credit="@hometips",
            video_mode=bad_mode,
            duration_sec=14.0,
            width=1080,
            height=1920,
        )
        assert ok_qc is False

    # ③ 쇼츠 서버가 '받기 실패(인스타)'를 돌려주면 후보 카드에 '폰에서 저장해 직접 올리기' 표시
    def fake_shorts_ig_fail(_base: str, _token: str, payload: dict, _vp: Path | None) -> dict:
        assert payload["video_url"] == "https://www.instagram.com/reel/CxReelPub01/"
        return {"ok": False, "code": "ig_download_failed", "error": "받기 실패(인스타): 로그인 필요"}

    desk.shorts_call_fn = fake_shorts_ig_fail
    st_cf, d_cf, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/candidate_fetch",
        {"candidate_id": ig_cand["id"], "auto_publish": True},
        h,
    )
    assert st_cf == 422 and d_cf["code"] == "ig_download_failed"
    assert d_cf["manual_upload_needed"] is True
    assert "폰에서 저장해 직접 올리기" in d_cf["text"]

    # /state 로 다시 조회했을 때 후보 카드에 '폰에서 저장해 직접 올리기'와 manual_upload_needed=True 가 저장됨
    st2, d2, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert st2 == 200
    c_after = next(c for c in d2["candidates"] if c["id"] == ig_cand["id"])
    assert c_after["status"] == "failed"
    assert c_after["manual_upload_needed"] is True
    assert "폰에서 저장해 직접 올리기" in c_after["note"]


def test_v5_real_browser_dm_pause_and_manual_upload_notice(settings: Settings, tmp_path: Path) -> None:
    """실제 Chromium(360px 모바일)에서 DM 멈춤 1줄과 인스타 받기 실패 후보 카드('폰에서 저장해 직접 올리기') 렌더 확인."""
    import asyncio
    import os
    import shutil
    import subprocess
    from datetime import UTC, datetime, timedelta
    from dealbot.dashboard import reel_finder
    from dealbot.publisher import ig_dm

    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    if subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode != 0:
        pytest.skip("playwright node package not available")

    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    try:
        until_dt = datetime.now(UTC) + timedelta(hours=8)
        b.db.kv_set(
            ig_dm.IG_DM_UNTIL_KEY,
            json.dumps({"until": until_dt.isoformat(timespec="seconds"), "reason": "메시지 권한 필요"}),
        )
        reel_finder.save_candidates(
            b.db,
            [
                {
                    "id": "rc_igfail1",
                    "video_id": "CxIgFail01",
                    "platform": "instagram",
                    "title": "Magnetic Kitchen Rack",
                    "channel_title": "HomeTips",
                    "source_credit": "@hometips",
                    "thumbnail_url": "",
                    "source_url": "https://www.instagram.com/reel/CxIgFail01/",
                    "views": 420_000,
                    "region": "global",
                    "score": 84.0,
                    "has_referral": True,
                    "status": "failed",
                    "manual_upload_needed": True,
                    "note": dealreel.IG_FETCH_FAIL_NOTE,
                    "deal": {
                        "deal_id": "cp_ig1",
                        "title": "자석 주방 선반 정리대",
                        "price": 15900,
                        "mall": "쿠팡",
                        "shop": "coupang",
                        "link_url": "https://link.coupang.com/a/bIgFail1",
                    },
                }
            ],
        )
        if b.dashboard is not None and b.dashboard.api.dealreel is not None:
            b.dashboard.api.dealreel.thumb_fetch_fn = lambda _vid: (dealreel._THUMB_PLACEHOLDER_PNG, "image/png")

        h = session_headers(b)
        cookie_name, cookie_val = h["cookie"].split("=", 1)

        async def run_browser() -> dict:
            b.web.host = "127.0.0.1"
            b.web.port = 0
            await b.web.start()
            assert b.web._server is not None
            port = b.web._server.sockets[0].getsockname()[1]
            b.settings.dashboard.public_url = f"http://127.0.0.1:{port}"
            script = r"""
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ viewport: { width: 360, height: 780 } });
  await ctx.addCookies([{ name: process.env.CNAME, value: process.env.CVAL, domain: '127.0.0.1', path: '/dashboard' }]);
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', e => errs.push(String(e)));

  await page.goto(`http://127.0.0.1:${process.env.PORT}/dashboard/#/deal`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#drp .dr-cand', { timeout: 15000 });
  const out = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    dmPause: document.querySelector('#drp .dr-dm-pause')?.textContent || '',
    dmPauseWarn: !!document.querySelector('#drp .dr-warn.dr-dm-pause'),
    candText: document.querySelector('#drp .dr-cand')?.textContent || '',
  }));
  await browser.close();
  console.log(JSON.stringify({ errs, out }));
})().catch(e => { console.error(e); process.exit(1); });
"""
            env = {**os.environ, "PORT": str(port), "CNAME": cookie_name, "CVAL": cookie_val}
            try:
                proc = await asyncio.to_thread(subprocess.run, [node, "-e", script], capture_output=True, text=True, env=env, timeout=60)
                assert proc.returncode == 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
                return json.loads(proc.stdout.strip().splitlines()[-1])
            finally:
                await b.web.stop()

        res = asyncio.run(run_browser())
        assert res["errs"] == [], res["errs"]
        assert res["out"]["overflow"] <= 0
        assert res["out"]["dmPauseWarn"] is True
        assert "멈춤" in res["out"]["dmPause"] and "메시지 권한 필요" in res["out"]["dmPause"]
        assert "폰에서 저장해 직접 올리기" in res["out"]["candText"]
    finally:
        b.db.close()
