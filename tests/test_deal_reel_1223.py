"""12/23 주인 결정 (딜 릴스 다시 시작): 미리보기 뒤 발행 · 신고 릴스 인스타에서도 지우기(+채널 ID 제외·kv 사본) ·
인스타 공개 릴스 후보 · 가격 카드 상품 사진 배경 · 한 번 실패한 유튜브 후보 '서버로 받기' 되살리기.
모두 가짜 서버·가짜 검색 (₩0 · 로그인 0 · 인스타·유튜브 실제 요청 0)."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from dash_helpers import get_json, post_json, push_settings, queued, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import dealreel, reel_finder
from dealbot.dashboard.webapp import STATIC_DIR
from dealbot.publisher.instagram import InstagramClient, InstagramError, InstagramToken

API = "/dashboard/api/dealreel"
YT_FAIL = "쇼츠 서버 오류(422): 받기 실패(폰에서 저장해 직접 올리기) — 유튜브 받기 실패"
DEAL = {
    "deal_id": "cp_rack1",
    "product_id": "coupang:rack1",
    "title": "자석 주방 선반 정리대",
    "price": 15900,
    "regular_price": 19900,
    "mall": "쿠팡",
    "shop": "coupang",
    "image_url": "https://thumbnail6.coupangcdn.com/thumbnails/remote/230x230ex/image/rack.jpg",
    "link_url": "https://link.coupang.com/a/bRack1223",
}


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1223")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _cand(cid: str = "rc_yt1", **over: Any) -> dict[str, Any]:
    base = {
        "id": cid,
        "video_id": "ytRack00001",
        "platform": "youtube",
        "title": "Magnetic Kitchen Rack",
        "channel_title": "HomeTips",
        "channel_id": "UCabc123HomeTips",
        "source_credit": "@hometips",
        "source_url": "https://www.youtube.com/shorts/ytRack00001",
        "views": 420_000,
        "region": "global",
        "score": 84.0,
        "has_referral": True,
        "status": "pending",
        "note": "",
        "deal": dict(DEAL),
    }
    base.update(over)
    return base


def _ok_shorts(calls: list[dict[str, Any]]):  # type: ignore[no-untyped-def]
    def fake(_base: str, _token: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {
            "ok": True,
            "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}.mp4",
            "duration_sec": 12.0,
            "rendered_price": f"{payload['price']:,}원",
            "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 12.0}},
        }

    return fake


def _publisher(log: list[tuple[str, str]], media_id: int = 55500011):  # type: ignore[no-untyped-def]
    async def fake_publish(vurl: str, cap: str) -> SimpleNamespace:
        log.append((vurl, cap))
        return SimpleNamespace(ok=True, message_id=media_id)

    return fake_publish


# ---------------------------------------------------------------- (a) 실패한 유튜브 후보 단추 되살리기
async def test_failed_youtube_candidate_keeps_fetch_button_and_can_retry(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])

    def yt_fail(*_a: Any) -> dict[str, Any]:
        raise RuntimeError(YT_FAIL)

    desk.shorts_call_fn = yt_fail
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    assert st == 502 and d["code"] == "shorts_failed"
    assert d["manual_upload_needed"] is False  # 유튜브 실패 문구에 '폰에서 저장해 직접 올리기'가 있어도 인스타 실패로 보지 않음
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["status"] == "failed" and c["manual_upload_needed"] is False
    assert "폰에서 저장해 직접 올리기" in c["note"]  # 그 문구가 그대로 남아도 …

    # … 화면은 그 문구로 단추를 숨기지 않는다 (서버 표시·인스타 실패일 때만)
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "includes('폰에서 저장해 직접 올리기')" not in js
    assert "includes('받기 실패(인스타)')" in js and "서버로 다시 받기" in js and "candidate_retry" in js

    # 실패 표시 지우기 → 다시 대기
    st, d, _ = await post_json(bot, f"{API}/candidate_retry", {"candidate_id": "rc_yt1"}, h)
    assert st == 200 and d["status"] == "pending"
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["status"] == "pending" and c["note"] == ""
    st, d, _ = await post_json(bot, f"{API}/candidate_retry", {"candidate_id": "rc_yt1"}, h)
    assert st == 409 and d["code"] == "not_failed"

    # 쇼츠 서버가 고쳐진 뒤 같은 후보를 다시 받으면 미리보기까지 간다
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _ok_shorts(calls)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    assert st == 200 and d["preview"] is True and d["published"] is False


async def test_instagram_fetch_failure_is_not_retried(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand("rc_ig1", video_id="ig_CxAbc12345", platform="instagram", channel_id="ig:hometips",
                                               source_url="https://www.instagram.com/reel/CxAbc12345/")])
    calls: list[int] = []

    def ig_fail(*_a: Any) -> dict[str, Any]:
        calls.append(1)
        return {"ok": False, "code": "ig_download_failed", "error": "받기 실패(인스타): 로그인 필요"}

    desk.shorts_call_fn = ig_fail
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 422 and d["code"] == "ig_download_failed" and d["manual_upload_needed"] is True
    # 다시 눌러도 쇼츠 서버를 다시 부르지 않는다 (막히면 다시 시도 없음 — 폰에서 저장)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and len(calls) == 1
    st, d, _ = await post_json(bot, f"{API}/candidate_retry", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d["code"] == "ig_no_retry"
    st, d, _ = await get_json(bot, f"{API}/state", h)
    c = d["candidates"][0]
    assert c["platform"] == "instagram" and "thumb_proxy_url" not in c and c["manual_upload_needed"] is True


# ---------------------------------------------------------------- (b) 미리보기 뒤 발행
async def test_fetch_holds_preview_until_owner_publishes(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts(calls)
    desk.publish_fn = _publisher(pub_log)

    # 옛 화면이 auto_publish:true 를 보내도 바로 올리지 않는다
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1", "auto_publish": True}, h)
    assert st == 200 and d["ok"] is True and d["preview"] is True and d["published"] is False
    assert pub_log == []
    rid = d["reel_id"]
    reel = d["reel"]
    assert reel["status"] == "preview" and reel["qc_problems"] == [] and reel["qc_ok"] is True
    assert reel["caption"].startswith("광고") and "15,900원" in reel["caption"] and "영상: @hometips" in reel["caption"]
    assert reel["preview_url"] == f"{API}/preview?id={rid}"
    assert reel["source_channel_id"] == "UCabc123HomeTips" and reel["source_platform"] == "youtube"

    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["preview_before_publish"] is True and state["counts"]["preview"] == 1 and state["counts"]["published"] == 0
    assert state["candidates"][0]["status"] == "preview"
    # 미리보기에 있는 후보는 다시 받지 않는다
    st, d2, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    assert st == 409 and d2["code"] == "in_preview" and len(calls) == 1

    # 미리보기 영상: 우리 쇼츠 서버 mp4 를 같은 출처로 (Range 조각)
    fetched: list[str] = []

    def fake_media(url: str) -> bytes:
        fetched.append(url)
        return b"\x00\x00\x00\x18ftypisom" + bytes(range(200))

    desk.media_fetch_fn = fake_media
    res = await bot.web.dispatch("GET", f"{API}/preview?id={rid}", {**h, "range": "bytes=0-9"})
    assert res[0] == 206 and res[2] == "video/mp4" and len(res[1]) == 10
    assert res[3]["Content-Range"] == "bytes 0-9/212"
    res = await bot.web.dispatch("GET", f"{API}/preview?id={rid}", h)
    assert res[0] == 200 and len(res[1]) == 212
    assert fetched == ["https://shorts.example.test/o-demo/deal_reels/cp_rack1.mp4"]  # 한 번만 받고 캐시
    res = await bot.web.dispatch("GET", f"{API}/preview?id=rl_nope00000000", h)
    assert res[0] == 404

    # '발행'을 눌러야 올라간다 (+ 댓글→DM)
    st, d3, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 200 and d3["ok"] is True and d3["media_id"] == "55500011" and d3["dm_enabled"] is True
    assert len(pub_log) == 1 and pub_log[0][1] == reel["caption"]
    assert reel_finder.load_candidates(bot.db)[0]["status"] == "published"
    assert not (desk.previews_dir / f"{rid}.mp4").exists()
    st, d4, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 409 and d4["code"] == "already_published" and len(pub_log) == 1


async def test_preview_discard_and_qc_still_blocks_at_publish(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(), _cand("rc_yt2", video_id="ytRack00002", source_url="https://www.youtube.com/shorts/ytRack00002")])
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)

    # 버리기 → 올리지 않고 기록 지움 · 후보는 다시 대기
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    rid = d["reel_id"]
    st, d, _ = await post_json(bot, f"{API}/discard", {"reel_id": rid}, h)
    assert st == 200 and d["candidate_id"] == "rc_yt1"
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert all(r["id"] != rid for r in state["reels"]) and pub_log == []
    c1 = next(c for c in state["candidates"] if c["id"] == "rc_yt1")
    assert c1["status"] == "pending" and "버렸어요" in c1["note"]
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 404

    # 미리보기 때 통과해도 발행 때 7항목 검사를 다시 한다 — 자막 가격이 틀리면 막힘
    def bad_price(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        return {"ok": True, "mp4_url": "/o-demo/x.mp4", "duration_sec": 12.0, "rendered_price": "9,900원",
                "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 12.0}}}

    desk.shorts_call_fn = bad_price
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt2"}, h)
    assert st == 200 and d["preview"] is True
    assert d["reel"]["qc_ok"] is False and any("가격 불일치" in p for p in d["reel"]["qc_problems"])  # 미리보기에 이유가 보임
    st, d2, _ = await post_json(bot, f"{API}/publish", {"reel_id": d["reel_id"]}, h)
    assert st == 422 and d2["code"] == "qc_failed" and pub_log == []

    # 하루 넘은 미리보기는 발행 안 함 (가격이 달라졌을 수 있음)
    doc = desk._load()
    doc["reels"][0]["created_at"] = "2026-12-01T00:00:00+00:00"
    doc["reels"][0]["rendered_price"] = "15,900원"
    desk._save(doc)
    st, d3, _ = await post_json(bot, f"{API}/publish", {"reel_id": d["reel_id"]}, h)
    assert st == 409 and d3["code"] == "preview_stale" and pub_log == []


async def test_preview_cannot_be_turned_off_by_setting(bot: DealBot) -> None:
    # 12/23 3차 검수: 미리보기 뒤 발행은 코드 상수 — 설정 칸이 없고, 억지로 붙여도 바로 발행되지 않는다
    assert dealreel.PREVIEW_BEFORE_PUBLISH is True
    object.__setattr__(bot.settings.deal_reel, "__dict__", {**bot.settings.deal_reel.__dict__, "preview_before_publish": False})
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1", "auto_publish": True}, h)
    assert st == 200 and d["published"] is False and d["preview"] is True and pub_log == []


# ---------------------------------------------------------------- (c) 신고 → 인스타에서도 지우기 · 영구 제외
async def _published_reel(bot: DealBot, h: dict[str, str], pub_log: list[tuple[str, str]], cid: str = "rc_yt1") -> str:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": cid}, h)
    assert st == 200, d
    st, d2, _ = await post_json(bot, f"{API}/publish", {"reel_id": d["reel_id"]}, h)
    assert st == 200, d2
    return str(d["reel_id"])


async def test_takedown_deletes_on_instagram_when_api_allows(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    rid = await _published_reel(bot, h, [])
    deleted: list[str] = []

    async def fake_delete(mid: str) -> dict[str, Any]:
        deleted.append(mid)
        return {"ok": True}

    desk.ig_delete_fn = fake_delete
    st, d, _ = await post_json(bot, f"{API}/status", {"reel_id": rid, "status": "reported", "reason": "원작자 요청"}, h)
    assert st == 200 and deleted == ["55500011"]
    assert d["takedown"]["state"] == "api_deleted" and d["reel"]["dm_enabled"] is False
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["takedown_pending"] == []


async def test_takedown_falls_back_to_loud_alert_and_excludes_by_channel_id(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    # 같은 채널의 다른 후보 (표시 이름을 바꿈) · 다른 채널 후보
    reel_finder.save_candidates(bot.db, [
        _cand(),
        _cand("rc_same", video_id="ytRack00009", source_credit="@renamed_channel", source_url="https://www.youtube.com/shorts/ytRack00009"),
        _cand("rc_other", video_id="ytOther0001", channel_id="UCotherChannel", source_credit="@other", source_url="https://www.youtube.com/shorts/ytOther0001"),
    ])
    rid = await _published_reel(bot, h, [])

    async def fake_delete(_mid: str) -> dict[str, Any]:  # 인스타 로그인 토큰: 삭제 미지원
        return {"ok": False, "error": "instagram api 400 (delete_media): Unsupported delete request [code 100]"}

    desk.ig_delete_fn = fake_delete
    alerts: list[dict[str, Any]] = []
    resolved: list[str] = []

    async def fake_alert(kind: str, tg_text: Any, kakao_text: str, **kw: Any) -> None:
        alerts.append({"kind": kind, "text": kakao_text, **kw})

    monkeypatch.setattr(bot.notifier, "alert", fake_alert)
    monkeypatch.setattr(bot.notifier, "resolve", lambda *keys: resolved.extend(keys))

    st, d, _ = await post_json(bot, f"{API}/status", {"reel_id": rid, "status": "reported", "reason": "저작권 신고"}, h)
    assert st == 200 and d["blocked_credit"] == "@hometips"
    td = d["takedown"]
    assert td["state"] == "manual_needed" and td["permalink"].startswith("https://www.instagram.com/")
    assert "Unsupported delete" in td["error"]
    assert len(alerts) == 1 and alerts[0]["kind"] == "reel_takedown" and alerts[0]["urgent"] is True
    assert alerts[0]["key"] == f"reel_takedown:{rid}" and alerts[0]["link"] == td["permalink"]
    assert "직접 지워 주세요" in alerts[0]["text"] and td["permalink"] in alerts[0]["text"]

    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert [t["reel_id"] for t in state["takedown_pending"]] == [rid]
    assert state["takedown_pending"][0]["permalink"] == td["permalink"]
    assert len(state["reported_sources"]) == 1  # 열쇠는 여러 개여도 목록은 한 줄
    keys = state["reported_sources"][0]["keys"]
    assert "hometips" in keys and "ch:UCabc123HomeTips" in keys and "url:youtube:ytRack00001" in keys
    # 같은 채널 후보는 이름이 달라도 바로 내려가고, 다른 채널은 그대로
    by_id = {c["id"]: c for c in reel_finder.load_candidates(bot.db)}
    assert by_id["rc_same"]["status"] == "skipped" and by_id["rc_other"]["status"] == "pending"

    # 이름을 바꿔 다시 와도 채널 ID 로 막힘 (찾기 · 만들기 · 발행 전 검사)
    assert dealreel.reported_hit(desk._load()["reported_sources"], credit="@brand_new_name", channel_id="UCabc123HomeTips") is not None
    assert dealreel.reported_hit(desk._load()["reported_sources"], credit="@someone", source_url="https://youtu.be/ytRack00001?t=3") is not None
    assert dealreel.reported_hit(desk._load()["reported_sources"], credit="@other", channel_id="UCotherChannel") is None
    by_id["rc_same"]["status"] = "pending"
    reel_finder.save_candidates(bot.db, list(by_id.values()))
    st, d2, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_same"}, h)
    assert st == 409 and d2["code"] == "reported_source"
    ok_qc, probs = reel_finder.pre_publish_qc(
        db=bot.db, deal=DEAL | {"disclosure": "광고 · 쿠팡 파트너스"}, caption="광고\n15,900원", source_credit="@renamed_channel",
        video_mode="url", duration_sec=12.0, width=1080, height=1920,
        reported_sources=desk._load()["reported_sources"], source_channel_id="UCabc123HomeTips",
    )
    assert ok_qc is False and any("재사용 금지" in p for p in probs)

    async def fresh_feed() -> list[dict[str, Any]]:
        return [{"video_id": "ytNewVid001", "platform": "youtube", "title": "Magnetic Rack", "channel_id": "UCabc123HomeTips",
                 "source_credit": "@totally_new_name", "source_url": "https://www.youtube.com/shorts/ytNewVid001", "score": 90.0}]

    desk.youtube_fetch_fn = fresh_feed
    st, d3, _ = await post_json(bot, f"{API}/find", {}, h)
    assert st == 200 and d3["dropped_reported"] == 1 and d3["added"] == 0

    # store.json 이 없어져도 kv 사본으로 제외가 남는다
    assert json.loads(bot.db.kv_get(dealreel.KV_REPORTED))["ch:UCabc123HomeTips"]["reel_id"] == rid
    desk.store_path.unlink()
    assert "ch:UCabc123HomeTips" in desk._load()["reported_sources"]

    # 주인이 앱에서 지운 뒤 '지웠어요'
    doc = desk._load()
    doc["reels"] = [{"id": rid, "status": "reported", "takedown": td, "deal": {}}]
    desk._save(doc)
    st, d4, _ = await post_json(bot, f"{API}/takedown_done", {"reel_id": rid}, h)
    assert st == 200 and resolved == [f"reel_takedown:{rid}"]
    st, state2, _ = await get_json(bot, f"{API}/state", h)
    assert state2["takedown_pending"] == []
    st, d5, _ = await post_json(bot, f"{API}/takedown_done", {"reel_id": rid}, h)
    assert st == 409


async def test_instagram_client_delete_media_is_one_delete_call() -> None:
    seen: list[tuple[str, str]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.url.path))
        if req.url.path.endswith("/111"):
            return httpx.Response(200, json={"success": True, "deleted_id": "111"})
        return httpx.Response(400, json={"error": {"message": "Unsupported delete request", "code": 100}})

    client = InstagramClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), retry_backoff=0.01)
    tok = InstagramToken(access_token="T", user_id="1")
    assert await client.delete_media(tok, "111") is True
    with pytest.raises(InstagramError):
        await client.delete_media(tok, "222")
    assert [m for m, _ in seen] == ["DELETE", "DELETE"] and seen[0][1].endswith("/111")


# ---------------------------------------------------------------- (d) 인스타 공개 릴스 후보
async def test_instagram_public_reel_candidates_from_search_results(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    queued(bot, product_id="coupang:spin1", name="전동 청소솔 무선 브러시", shop="coupang", price=19900,
           affiliate_url="https://link.coupang.com/a/bSpin1223")
    queued(bot, product_id="coupang:noref1", name="무선 핸디 청소기 미니", shop="coupang", price=15000, affiliate_url="")
    queries: list[str] = []

    async def fake_search(q: str) -> list[dict[str, str]]:
        queries.append(q)
        return [
            {"title": "전동 청소솔 후기 블로그", "link": "https://blog.example.test/post/1", "description": "전동 청소솔"},
            {"title": "계정 모르는 릴스 전동 청소솔", "link": "https://www.instagram.com/reel/CxNoUser001/", "description": "전동 청소솔 추천"},
            {"title": "다른 물건 (@gadgetkr)", "link": "https://www.instagram.com/reel/CxOther0001/", "description": "에어프라이어 추천"},
            {"title": "<b>전동 청소솔</b> 써봤어요 (@clean.home_kr) • Instagram reel", "link": "https://www.instagram.com/reel/CxSpin12345/?igsh=abc",
             "description": "욕실 청소가 쉬워지는 전동 청소솔"},
            {"title": "전동 청소솔 두 번째 (@second_one)", "link": "https://www.instagram.com/second_one/reel/CxSpin99999/", "description": "전동 청소솔"},
        ]

    async def no_youtube() -> list[dict[str, Any]]:
        return []

    desk.youtube_fetch_fn = no_youtube
    desk.ig_search_fn = fake_search
    st, d, _ = await post_json(bot, f"{API}/find", {}, h)
    assert st == 200 and d["ig_added"] == 1 and "인스타 후보 1개" in d["summary_text"]
    assert len(queries) == 1 and "인스타 릴스" in queries[0]  # 주인 추천 링크가 있는 상품만 검색
    ig = [c for c in d["candidates"] if c["platform"] == "instagram"]
    assert len(ig) == 1
    c = ig[0]
    assert c["video_id"] == "ig_CxSpin12345" and c["source_url"] == "https://www.instagram.com/reel/CxSpin12345/"
    assert c["source_credit"] == "@clean.home_kr" and c["channel_id"] == "ig:clean.home_kr"
    assert c["status"] == "pending" and c["has_referral"] is True and c["note"] == reel_finder.IG_CANDIDATE_NOTE
    assert c["deal"]["link_url"] == "https://link.coupang.com/a/bSpin1223" and "전동 청소솔" in c["deal"]["title"]

    st, state, _ = await get_json(bot, f"{API}/state", h)
    sc = next(x for x in state["candidates"] if x["id"] == c["id"])
    assert sc["platform"] == "instagram" and "thumb_proxy_url" not in sc
    assert "인스타 후보 1개" in state["last_find_summary"]["text"]

    # 같은 상품은 다시 검색하지 않음 · 하루 상한
    st, d2, _ = await post_json(bot, f"{API}/find", {}, h)
    assert d2["ig_added"] == 0 and len(queries) == 1

    # '서버로 받기' → 쇼츠 서버가 로그인 없이 한 번 · 막히면 '폰에서 저장'
    def ig_fail(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        assert payload["video_url"] == "https://www.instagram.com/reel/CxSpin12345/"
        return {"ok": False, "code": "ig_download_failed", "error": "받기 실패(인스타): 로그인 필요"}

    desk.shorts_call_fn = ig_fail
    st, d3, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": c["id"]}, h)
    assert st == 422 and d3["manual_upload_needed"] is True and "폰에서 저장" in d3["text"]

    # 신고된 인스타 계정은 다시 후보로 안 나옴
    res = await reel_finder.refresh_instagram_candidates(
        bot,
        deals=[{**DEAL, "deal_id": "cp_new", "title": "전동 청소솔 무선 브러시"}],
        search_fn=fake_search,
        reported_sources={"ig:second_one": {"key": "ig:second_one"}, "ig:clean.home_kr": {"key": "x"}},
    )
    assert res["ig_added"] == 0 and res["ig_dropped_reported"] >= 1


async def test_instagram_candidates_silent_without_search_key(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    queued(bot, product_id="coupang:spin1", name="전동 청소솔 무선 브러시", shop="coupang", price=19900,
           affiliate_url="https://link.coupang.com/a/bSpin1223")

    async def no_youtube() -> list[dict[str, Any]]:
        return []

    desk.youtube_fetch_fn = no_youtube
    st, d, _ = await post_json(bot, f"{API}/find", {}, h)
    assert st == 200 and d["ok"] is True and "ig_added" not in d  # 검색 키가 없으면 조용히 건너뜀
    assert bot.db.kv_get(reel_finder.KV_IG_SEARCH_DAILY) is None
    assert reel_finder.parse_instagram_reel_url("https://www.instagram.com/p/CxPhoto0001/") == ("", "")
    assert reel_finder.parse_instagram_reel_url("https://www.instagram.com/stories/who/123/") == ("", "")
    assert reel_finder.parse_instagram_reel_url("https://instagram.com/reels/CxAbc12345") == ("CxAbc12345", "")


# ---------------------------------------------------------------- (e) 가격 카드 상품 사진 배경
async def test_price_card_photo_background_flag(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [
        _cand(),
        _cand("rc_yt2", video_id="ytRack00002", source_url="https://www.youtube.com/shorts/ytRack00002"),
        _cand("rc_yt3", video_id="ytRack00003", source_url="https://www.youtube.com/shorts/ytRack00003", deal={**DEAL, "image_url": ""}),
    ])
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _ok_shorts(calls)

    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    assert st == 200
    p = calls[-1]
    assert p["card_bg_photo"] is True and p["card_bg_image_url"] == DEAL["image_url"]  # 그 딜에 저장된 상품 사진만
    assert p["card_bg_blur"] == 0 and 0.2 <= p["card_bg_dim"] <= 0.3  # 주인 12/30: 흐리게 안 함 · 글자 읽힘용 살짝 어둡게만
    assert d["reel"]["card_bg_requested"] is True and d["reel"]["card_bg_applied"] is None

    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt3"}, h)
    assert st == 200 and "card_bg_photo" not in calls[-1]  # 상품 사진이 없으면 단색 그대로

    bot.settings.deal_reel.card_photo_background = False
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt2"}, h)
    assert st == 200 and "card_bg_photo" not in calls[-1] and d["reel"]["card_bg_requested"] is False
    with pytest.raises(ValueError):
        type(bot.settings.deal_reel)(card_bg_dim=0.1)


# ---------------------------------------------------------------- 실제 화면 (360px)
def test_real_browser_preview_card_takedown_banner_and_badges(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    if subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode != 0:
        pytest.skip("playwright node package not available")
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1223")
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    try:
        desk = b.dashboard.api.dealreel  # type: ignore[union-attr]
        desk.thumb_fetch_fn = lambda _vid: (dealreel._THUMB_PLACEHOLDER_PNG, "image/png")
        desk.media_fetch_fn = lambda _u: b"\x00\x00\x00\x18ftypisom" + b"\x00" * 64
        desk.shorts_call_fn = _ok_shorts([])
        reel_finder.save_candidates(b.db, [
            _cand("rc_pv", video_id="ytPrev00001", source_url="https://www.youtube.com/shorts/ytPrev00001"),
            _cand("rc_fail", status="failed", note=YT_FAIL[:160]),
            _cand("rc_ig", video_id="ig_CxAbc12345", platform="instagram", channel_id="ig:clean.home_kr", source_credit="@clean.home_kr",
                  source_url="https://www.instagram.com/reel/CxAbc12345/", note=reel_finder.IG_CANDIDATE_NOTE),
        ])
        h = session_headers(b)
        cookie_name, cookie_val = h["cookie"].split("=", 1)

        async def run_browser() -> dict:
            st, d, _ = await post_json(b, f"{API}/candidate_fetch", {"candidate_id": "rc_pv"}, h)
            assert st == 200 and d["preview"] is True
            doc = desk._load()
            doc["reels"].append({"id": "rl_takedown0001", "status": "reported", "deal": {"title": "신고된 릴스 상품"}, "report_reason": "저작권",
                                 "takedown": {"state": "manual_needed", "permalink": "https://www.instagram.com/reel/CxTakeDown1/"}})
            desk._save(doc)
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
  await page.waitForSelector('#drp .dr-pv', { timeout: 15000 });
  const txt = sel => Array.from(document.querySelectorAll(sel)).map(e => e.textContent);
  const out = await page.evaluate(() => {
    const q = s => Array.from(document.querySelectorAll(s));
    const card = id => document.querySelector(`#drp .dr-cand[data-cid="${id}"]`);
    const btns = el => el ? Array.from(el.querySelectorAll('button,a.dr-btn')).map(x => x.textContent) : [];
    const pv = document.querySelector('#drp .dr-pv');
    return {
      overflow: document.documentElement.scrollWidth - window.innerWidth,
      pvText: pv.textContent,
      pvButtons: btns(pv),
      pvVideo: pv.querySelector('video')?.getAttribute('src') || '',
      pvCaption: pv.querySelector('.dr-cap')?.textContent || '',
      pvPrice: pv.querySelector('.dr-pc b')?.textContent || '',
      alarm: q('#drp .dr-alarm').map(e => e.textContent).join('|'),
      alarmLink: document.querySelector('#drp .dr-alarm a')?.getAttribute('href') || '',
      failButtons: btns(card('rc_fail')),
      failBadges: card('rc_fail') ? Array.from(card('rc_fail').querySelectorAll('.dr-bdg')).map(x => x.textContent) : [],
      igBadges: card('rc_ig') ? Array.from(card('rc_ig').querySelectorAll('.dr-bdg')).map(x => x.textContent) : [],
      igImg: card('rc_ig') ? card('rc_ig').querySelectorAll('img').length : -1,
      tabs: q('#drp .dr-tabs button').map(e => e.textContent),
    };
  });
  // '버리기' → 확인 → 미리보기 카드가 없어지고 후보가 돌아옴
  page.on('dialog', dlg => dlg.accept());
  await page.click('#drp .dr-pv .dr-btn.dn');
  await page.waitForSelector('#drp .dr-cand[data-cid="rc_pv"]', { timeout: 15000 });
  out.afterDiscardPv = await page.locator('#drp .dr-pv').count();
  await browser.close();
  console.log(JSON.stringify({ errs, out }));
})().catch(e => { console.error(e); process.exit(1); });
"""
            env = {**os.environ, "PORT": str(port), "CNAME": cookie_name, "CVAL": cookie_val}
            try:
                proc = await asyncio.to_thread(subprocess.run, [node, "-e", script], capture_output=True, text=True, env=env, timeout=90)
                assert proc.returncode == 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
                return json.loads(proc.stdout.strip().splitlines()[-1])
            finally:
                await b.web.stop()

        res = asyncio.run(run_browser())
        out = res["out"]
        assert res["errs"] == [], res["errs"]
        assert out["overflow"] <= 0
        assert "미리보기 · 아직 안 올림" in out["pvText"] and "자동 검사 7가지 통과" in out["pvText"]
        assert out["pvButtons"] == ["발행 (+ 댓글DM)", "버리기"]
        assert out["pvVideo"].startswith("/dashboard/api/dealreel/preview?id=rl_")
        assert out["pvCaption"].startswith("광고") and "15,900원" in out["pvCaption"]
        assert out["pvPrice"] == "15,900원" and "상품 사진 배경" in out["pvText"]
        assert "인스타에서 직접 지워 주세요" in out["alarm"] and out["alarmLink"] == "https://www.instagram.com/reel/CxTakeDown1/"
        assert "서버로 다시 받기" in out["failButtons"] and "실패 표시 지우기" in out["failButtons"]
        assert "폰에서 저장해 직접 올리기" not in out["failBadges"] and "유튜브 쇼츠" in out["failBadges"]
        assert "인스타 릴스" in out["igBadges"] and out["igImg"] == 0
        assert not any("만든 것" in t for t in out["tabs"])
        assert out["afterDiscardPv"] == 0
    finally:
        b.db.close()
