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

    # 3) 인스타·틱톡 URL 붙여넣기 → 로그인/우회 금지 400 + '폰에 저장해서' 안내
    for blocked in (
        "https://www.instagram.com/reel/Cx12345/",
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
    assert reel["status"] == "made"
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
