"""12/23 딜 릴스 2차 검수 고침 (주인 12/15·12/23 결정을 코드로 잠금):
(1) 인스타 후보는 한 번 실패하면(까닭 무관) 영구 '폰에서 저장' — 버리기로도 안 풀림 · 그 주소로 쇼츠 서버 두 번째 호출 없음
(2) 신고 릴스 알림 'reel_takedown' 은 진짜 급한 알림(푸시 + 게시물 링크)
(3) 게시물 번호를 지어내지 않음 — 번호를 못 받으면 published_unconfirmed · DM 안 켬 · 알림
(4) 스톡 '완전 자동' 갈래는 코드로 꺼짐
(5) 신고 처리: 인스타 지우기가 실패해도 DM 끔·영구 제외 · 같은 출처 미리보기 버림 · 같은 출처로 올린 다른 릴스는 알림에
(6) 24시간 넘었거나 가격이 바뀐 미리보기는 발행 안 됨
(7) 하루 2편 상한
모두 가짜 쇼츠 서버·가짜 발행 (인스타·유튜브 실제 요청 0 · 로그인 0)."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from dash_helpers import get_json, post_json, push_settings, queued, session_headers
from dealbot.app import DealBot
from dealbot.config import DealReelConfig, Settings
from dealbot.dashboard import dealreel, reel_finder
from dealbot.dashboard.webapp import STATIC_DIR
from dealbot.notify import router as nrouter
from dealbot.publisher import ig_dm

API = "/dashboard/api/dealreel"
IG_URL = "https://www.instagram.com/reel/CxAbc12345/"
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
        "id": cid, "video_id": "ytRack00001", "platform": "youtube", "title": "Magnetic Kitchen Rack",
        "channel_title": "HomeTips", "channel_id": "UCabc123HomeTips", "source_credit": "@hometips",
        "source_url": "https://www.youtube.com/shorts/ytRack00001", "views": 420_000, "region": "global", "score": 84.0,
        "has_referral": True, "status": "pending", "note": "", "deal": dict(DEAL),
    }
    base.update(over)
    return base


def _ig_cand(cid: str = "rc_ig1", **over: Any) -> dict[str, Any]:
    return _cand(cid, video_id="ig_CxAbc12345", platform="instagram", channel_id="ig:hometips", source_url=IG_URL, **over)


def _ok_shorts(calls: list[dict[str, Any]]):  # type: ignore[no-untyped-def]
    def fake(_base: str, _token: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {
            "ok": True, "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}_{len(calls)}.mp4", "duration_sec": 12.0,
            "rendered_price": f"{payload['price']:,}원",
            "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 12.0}},
        }

    return fake


def _publisher(log: list[tuple[str, str]], media_id: int | None = 55500011):  # type: ignore[no-untyped-def]
    async def fake_publish(vurl: str, cap: str) -> SimpleNamespace:
        log.append((vurl, cap))
        return SimpleNamespace(ok=True, message_id=(media_id + len(log) - 1) if media_id else None)

    return fake_publish


def _upload(desk: Any, tag: bytes = b"A") -> str:
    desk.uploads_dir.mkdir(parents=True, exist_ok=True)
    uid = "dr_" + (tag.decode().lower() * 12)
    (desk.uploads_dir / f"{uid}.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + tag * 4096)
    return uid


def _catch_alerts(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    async def fake_alert(kind: str, tg_text: Any, kakao_text: str, **kw: Any) -> None:
        alerts.append({"kind": kind, "text": kakao_text, **kw})

    monkeypatch.setattr(bot.notifier, "alert", fake_alert)
    return alerts


async def _preview(bot: DealBot, h: dict[str, str], cid: str) -> str:
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": cid}, h)
    assert st == 200 and d["preview"] is True, d
    return str(d["reel_id"])


# ---------------------------------------------------------------- (1) 인스타: 한 번 실패 = 영구 '폰에서 저장'
async def test_instagram_candidate_any_failure_goes_to_phone_save_for_good(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_ig_cand()])
    calls: list[int] = []

    def timeout(*_a: Any) -> dict[str, Any]:  # 인스타 실패로 분류되지 않는 오류 (시간 초과)
        calls.append(1)
        raise RuntimeError("쇼츠 서버 응답 없음 (timeout)")

    desk.shorts_call_fn = timeout
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 502 and d["code"] == "shorts_failed" and d["manual_upload_needed"] is True
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["status"] == "failed" and c["manual_upload_needed"] is True and "다시 받지 않아요" in c["note"]
    # 다시 눌러도 · 실패 표시를 지우려 해도 쇼츠 서버로 안 간다
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and len(calls) == 1
    st, d, _ = await post_json(bot, f"{API}/candidate_retry", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d["code"] == "ig_no_retry"
    assert reel_finder.load_candidates(bot.db)[0]["status"] == "failed"
    # '직접 만들기'에 같은 주소를 붙여 넣어도 · 표시가 없는 옛 기록(실패만 적힘)이어도 막힌다
    st, d, _ = await post_json(bot, f"{API}/make", {"deal": DEAL, "video_url": IG_URL + "?igsh=abc", "source_credit": "@hometips"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and len(calls) == 1
    bot.db.kv_set(dealreel.KV_IG_FAILED_URLS, "[]")
    reel_finder.save_candidates(bot.db, [_ig_cand(status="failed", note="쇼츠 서버 오류(502)")])  # manual_upload_needed 칸 없음
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d["code"] == "ig_no_retry" and len(calls) == 1
    # 유튜브 후보는 그대로 다시 받을 수 있다 (쿠키 길은 쇼츠 서버 몫)
    reel_finder.save_candidates(bot.db, [_cand()])
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    assert st == 502 and d["manual_upload_needed"] is False
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_yt1"}, h)
    assert st == 502 and len(calls) == 3
    # 화면: 인스타 실패 후보에는 '서버로 받기'·'실패 표시 지우기' 단추가 없다
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "(isIg && isFailed)" in js


async def test_discard_after_manual_upload_keeps_instagram_phone_save_flag(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_ig_cand()])
    ig_calls: list[int] = []

    def ig_fail(*_a: Any) -> dict[str, Any]:
        ig_calls.append(1)
        return {"ok": False, "code": "ig_download_failed", "error": "받기 실패(인스타): 로그인 필요"}

    desk.shorts_call_fn = ig_fail
    st, d, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 422 and d["manual_upload_needed"] is True and len(ig_calls) == 1

    # 주인이 폰에 저장한 영상을 올림 → 미리보기 (파일 길 — 인스타 받기 아님)
    file_calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = _ok_shorts(file_calls)
    st, d, _ = await post_json(bot, f"{API}/candidate_upload", {"candidate_id": "rc_ig1", "upload_id": _upload(desk)}, h)
    assert st == 200 and d["preview"] is True and len(file_calls) == 1 and "video_url" not in file_calls[0]
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["status"] == "preview" and c["manual_upload_needed"] is True  # 미리보기로 가도 표시는 그대로

    # 버리기 → 후보는 대기로 돌아가지만 '폰에서 저장' 표시는 안 풀림 → 서버로 받기는 쇼츠 서버를 부르지 않음
    st, d2, _ = await post_json(bot, f"{API}/discard", {"reel_id": d["reel_id"]}, h)
    assert st == 200
    c = reel_finder.load_candidates(bot.db)[0]
    assert c["status"] == "pending" and c["manual_upload_needed"] is True and "다시 받지 않아요" in c["note"]
    st, d3, _ = await post_json(bot, f"{API}/candidate_fetch", {"candidate_id": "rc_ig1"}, h)
    assert st == 409 and d3["code"] == "ig_no_retry" and d3["manual_upload_needed"] is True
    assert len(ig_calls) == 1 and len(file_calls) == 1  # 그 인스타 주소로 두 번째 호출 없음
    # 저장 영상으로는 다시 올릴 수 있다
    st, d4, _ = await post_json(bot, f"{API}/candidate_upload", {"candidate_id": "rc_ig1", "upload_id": _upload(desk, b"B")}, h)
    assert st == 200 and d4["preview"] is True and len(file_calls) == 2


# ---------------------------------------------------------------- (2) 신고 알림은 진짜 급한 알림 + 게시물 링크
async def test_takedown_alert_is_urgent_with_post_link_through_real_notifier(bot: DealBot) -> None:
    assert nrouter.urgency("reel_takedown") == "URGENT" and nrouter.urgency("reel_unconfirmed") == "URGENT"
    assert "reel_takedown" in nrouter.LOCAL_URGENT and "reel_takedown" in nrouter.KAKAO_KINDS
    assert "reel_unconfirmed" not in nrouter.KAKAO_KINDS  # 주인 10/19 '카톡은 진짜 급한 것만' — 번호 못 받음은 푸시·할 일까지만
    assert "reel_takedown" not in nrouter.URGENCY  # 두 저장소가 같이 쓰는 표(계약)는 그대로

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher([])
    rid = await _preview(bot, h, "rc_yt1")
    st, _d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 200

    async def no_delete(_mid: str) -> dict[str, Any]:
        return {"ok": False, "error": "Unsupported delete request"}

    desk.ig_delete_fn = no_delete
    st, d, _ = await post_json(bot, f"{API}/status", {"reel_id": rid, "status": "reported", "reason": "저작권 신고"}, h)
    assert st == 200 and d["takedown"]["state"] == "manual_needed"
    link = d["takedown"]["permalink"]

    # 가짜가 아닌 진짜 AdminNotifier → 알림 길(router) 표에 급한 알림으로, 게시물 링크와 함께
    assert bot.router is not None and bot.notifier.router is bot.router
    n = bot.router.store.get("dealbot", f"reel_takedown:{rid}")
    assert n is not None and n.kind == "reel_takedown" and n.urgent is True
    assert n.links == [{"label": "인스타에서 열기", "url": link}]
    assert "직접 지워 주세요" in n.title or "직접 지워 주세요" in n.body or "신고" in n.title
    # 푸시 한 통: 급함 + 버튼이 게시물로 간다
    assert n.quiet is False  # 대시보드에서 누른 일이어도 조용한 알림이 아님 (푸시가 나감)
    payload, _tag = bot.router._payload([n], time.time())
    assert payload["urgent"] is True and payload["open"] == {"title": "인스타에서 열기", "url": link}

    # link 하나만 온 알림도 AdminNotifier 가 급함·링크를 지킨다 (urgent=True 가 DIGEST 로 내려가지 않음)
    note = bot.notifier._notice_from_note({"kind": "reel_takedown", "key": "reel_takedown:rl_x", "text": "🚨 지워 주세요\n" + link,
                                           "short": "신고 릴스", "urgent": True, "link": link})
    assert note["urgent"] is True and note["links"] and note["links"][0]["url"] == link
    # 모르는 종류는 여전히 정리에만 (urgent=True 를 보내도)
    other = bot.notifier._notice_from_note({"kind": "some_new_kind", "key": "k", "text": "x", "urgent": True, "link": link})
    assert other["urgent"] is False and other["links"] == []


# ---------------------------------------------------------------- (3) 게시물 번호를 지어내지 않는다
async def test_publish_without_media_id_is_unconfirmed_no_dm_and_alerts(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    alerts = _catch_alerts(bot, monkeypatch)
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log, media_id=None)  # 발행은 됐다는데 번호가 없음
    rid = await _preview(bot, h, "rc_yt1")
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 502 and d["code"] == "published_unconfirmed" and len(pub_log) == 1
    rec = next(r for r in desk._load()["reels"] if r["id"] == rid)
    assert rec["status"] == "published_unconfirmed" and rec["media_id"] == "" and rec["dm_enabled"] is False and rec["published_at"]
    assert ig_dm.list_dm_posts(bot.db, active_only=False) == []  # DM 등록 0 — 가짜 번호로 걸지 않음
    assert not any(str(k).startswith("reel_") for k in json.loads(bot.db.kv_get(ig_dm.IG_DM_POSTS_KEY) or "{}"))
    assert [a["kind"] for a in alerts] == ["reel_unconfirmed"] and alerts[0]["urgent"] is True
    assert alerts[0]["key"] == f"reel_unconfirmed:{rid}" and "확인" in alerts[0]["text"]
    assert reel_finder.load_candidates(bot.db)[0]["status"] == "published"
    # 다시 눌러도 두 번 올라가지 않는다 · 하루 상한에는 센다
    st, d2, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 409 and d2["code"] == "already_published" and len(pub_log) == 1
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["daily_cap"] == {"cap": 2, "used": 1} and state["counts"]["unconfirmed"] == 1

    # 신고 처리: 번호가 없으니 지우기 API 는 부르지 않고 큰 알림 + 영구 제외
    deleted: list[str] = []

    async def fake_delete(mid: str) -> dict[str, Any]:
        deleted.append(mid)
        return {"ok": True}

    desk.ig_delete_fn = fake_delete
    st, d3, _ = await post_json(bot, f"{API}/status", {"reel_id": rid, "status": "reported", "reason": "신고"}, h)
    assert st == 200 and deleted == [] and d3["takedown"]["state"] == "manual_needed"
    assert alerts[-1]["kind"] == "reel_takedown" and d3["blocked_credit"] == "@hometips"


async def test_dry_run_and_legacy_fake_ids_are_never_used(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    assert dealreel.real_media_id("17900000000000001") == "17900000000000001" and dealreel.real_media_id(55500011) == "55500011"
    for fake in ("", None, "reel_1766480000", "dry-run", "None", 0):
        assert dealreel.real_media_id(fake) == ""
    src = Path(dealreel.__file__).read_text(encoding="utf-8")
    assert 'f"reel_{int(time.time())}"' not in src  # 번호를 지어내던 줄이 없다

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand()])
    alerts = _catch_alerts(bot, monkeypatch)
    desk.shorts_call_fn = _ok_shorts([])

    async def dry(_v: str, _c: str) -> SimpleNamespace:
        return SimpleNamespace(ok=True, dry_run=True, message_id=None)

    desk.publish_fn = dry
    rid = await _preview(bot, h, "rc_yt1")
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 409 and d["code"] == "dry_run"
    assert next(r for r in desk._load()["reels"] if r["id"] == rid)["status"] == "preview" and alerts == []

    # 옛 코드가 지어낸 번호(reel_<시각>)가 적힌 기록: 신고 때 그 번호로 지우기를 부르지 않는다
    doc = desk._load()
    rec = doc["reels"][0]
    rec.update({"status": "published", "media_id": "reel_1766480000", "published_at": "2026-12-20T03:00:00+00:00", "dm_enabled": True})
    desk._save(doc)
    deleted: list[str] = []

    async def fake_delete(mid: str) -> dict[str, Any]:
        deleted.append(mid)
        return {"ok": True}

    desk.ig_delete_fn = fake_delete
    st, d2, _ = await post_json(bot, f"{API}/status", {"reel_id": rid, "status": "reported"}, h)
    assert st == 200 and deleted == [] and d2["takedown"]["state"] == "manual_needed" and d2["reel"]["dm_enabled"] is False
    assert alerts[-1]["kind"] == "reel_takedown"


# ---------------------------------------------------------------- (4) 스톡 '완전 자동' 갈래는 코드로 꺼짐 — 주인 12/30 10:28 다시 끔 (아침 fdc89b7 켬 되돌림 · 스톡 영상은 AI 티)
async def test_stock_auto_path_is_off_even_with_api_keys(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PEXELS_API_KEY", "px-key-later")
    monkeypatch.setenv("PIXABAY_API_KEY", "pb-key-later")
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    queued(bot, product_id="coupang:spin1", name="전동 청소솔 무선 브러시", shop="coupang", price=19900,
           affiliate_url="https://link.coupang.com/a/bSpin1")
    bot.db.kv_set(reel_finder.KV_OFFICIAL_VIDEOS, json.dumps([{"product_id": "coupang:spin1", "video_url": "https://brand.example/v.mp4"}]))
    shorts_calls: list[dict[str, Any]] = []
    stock_calls: list[str] = []
    pub_log: list[tuple[str, str]] = []

    async def stock(kw: str) -> dict[str, Any]:
        stock_calls.append(kw)
        return {"video_url": "https://videos.pexels.com/high.mp4", "source_credit": "Pexels/X", "source_video_id": "px1", "quality_score": 95.0}

    desk.stock_fetch_fn = stock
    desk.shorts_call_fn = _ok_shorts(shorts_calls)
    desk.publish_fn = _publisher(pub_log)
    assert dealreel.STOCK_AUTO_ENABLED is False
    assert not hasattr(DealReelConfig(), "stock_auto_enabled")  # 설정으로 켜는 칸이 없다
    res = await desk.run_auto_legal()
    assert res["published"] is False and res["disabled"] is True
    st, d, _ = await post_json(bot, f"{API}/auto_run", {}, h)
    assert st == 200 and d["disabled"] is True and "접었" in d["reason"]
    # 1분 주기 tick 이 낮 시간에 돌아도 자동 갈래는 아무것도 안 함
    ran = await reel_finder.tick(bot, now=datetime(2026, 12, 23, 3, 0, tzinfo=UTC))  # 12:00 KST
    assert not any(str(x).startswith("reel_auto") for x in ran)
    assert bot.db.kv_get(reel_finder.KV_LAST_AUTO_AT) is None
    assert stock_calls == [] and shorts_calls == [] and pub_log == [] and desk._load()["reels"] == []
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "data.stock_auto" in js


# ---------------------------------------------------------------- (4-1) 상수를 켠 시험에서만 (운영 코드는 꺼짐)
# 켜졌어도 상업 이용 라이선스가 확인 안 된 영상(license 없음)·brand_authorized 표시 없는 공식 영상은 쓰지 않는다.
async def test_stock_auto_on_but_unlicensed_videos_never_used(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PEXELS_API_KEY", "px-key-later")
    monkeypatch.setenv("PIXABAY_API_KEY", "pb-key-later")
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    queued(bot, product_id="coupang:spin1", name="전동 청소솔 무선 브러시", shop="coupang", price=19900,
           affiliate_url="https://link.coupang.com/a/bSpin1")
    bot.db.kv_set(reel_finder.KV_OFFICIAL_VIDEOS, json.dumps([{"product_id": "coupang:spin1", "video_url": "https://brand.example/v.mp4"}]))
    shorts_calls: list[dict[str, Any]] = []
    stock_calls: list[str] = []
    pub_log: list[tuple[str, str]] = []

    async def stock(kw: str) -> dict[str, Any]:
        stock_calls.append(kw)
        return {"video_url": "https://videos.pexels.com/high.mp4", "source_credit": "Pexels/X", "source_video_id": "px1", "quality_score": 95.0}

    desk.stock_fetch_fn = stock
    desk.shorts_call_fn = _ok_shorts(shorts_calls)
    desk.publish_fn = _publisher(pub_log)
    monkeypatch.setattr(dealreel, "STOCK_AUTO_ENABLED", True)  # 주인 12/30 10:28 다시 끔 — 켰을 때 규칙만 시험
    res = await desk.run_auto_legal()
    assert res["published"] is False and not res.get("disabled") and "preview" not in res
    st, d, _ = await post_json(bot, f"{API}/auto_run", {}, h)
    assert st == 200 and d["published"] is False and "preview" not in d
    # 1분 주기 tick 이 낮 시간에 돌면 갈래는 돌지만 (키 있음) 라이선스 없는 영상은 쇼츠 서버로 안 보냄
    ran = await reel_finder.tick(bot, now=datetime(2026, 12, 23, 3, 0, tzinfo=UTC))  # 12:00 KST
    assert not any(str(x).startswith("reel_auto:") for x in ran)
    assert bot.db.kv_get(reel_finder.KV_LAST_AUTO_AT) is not None
    assert stock_calls and shorts_calls == [] and pub_log == [] and desk._load()["reels"] == []
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "data.stock_auto" in js


# ---------------------------------------------------------------- (5) 신고 처리 순서
async def test_takedown_does_dm_off_and_exclusion_even_when_delete_blows_up(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [
        _cand("rc_a"),
        _cand("rc_b", video_id="ytRack00002", source_url="https://www.youtube.com/shorts/ytRack00002"),
        _cand("rc_c", video_id="ytRack00003", source_credit="@renamed", source_url="https://www.youtube.com/shorts/ytRack00003"),
        _cand("rc_other", video_id="ytOther0001", channel_id="UCotherChannel", source_credit="@other",
              source_url="https://www.youtube.com/shorts/ytOther0001"),
    ])
    alerts = _catch_alerts(bot, monkeypatch)
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)
    rid_a = await _preview(bot, h, "rc_a")
    rid_b = await _preview(bot, h, "rc_b")
    rid_c = await _preview(bot, h, "rc_c")          # 같은 채널(이름만 다름) — 미리보기에서 기다림
    rid_o = await _preview(bot, h, "rc_other")      # 다른 채널 — 미리보기에서 기다림
    for rid in (rid_a, rid_b):
        st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
        assert st == 200, d
    assert ig_dm.get_dm_post(bot.db, "55500011")["enabled"] is True

    async def boom(_mid: str) -> dict[str, Any]:
        raise RuntimeError("network down")

    desk.ig_delete_fn = boom

    async def boom_link(_mid: str) -> str:
        raise RuntimeError("network down")

    monkeypatch.setattr(bot.instagram, "media_permalink", boom_link, raising=False)
    st, d, _ = await post_json(bot, f"{API}/status", {"reel_id": rid_a, "status": "reported", "reason": "저작권 신고"}, h)
    assert st == 200 and d["takedown"]["state"] == "manual_needed"
    # 지우기가 터져도: DM 끔 + 출처 영구 제외 (store.json · kv 사본 둘 다)
    assert ig_dm.get_dm_post(bot.db, "55500011")["enabled"] is False and d["reel"]["dm_enabled"] is False
    assert "ch:UCabc123HomeTips" in desk._load()["reported_sources"]
    assert "ch:UCabc123HomeTips" in json.loads(bot.db.kv_get(dealreel.KV_REPORTED))
    # 같은 출처의 미리보기 대기 릴스는 버려지고 (다른 출처는 그대로), 그 후보도 내려간다
    reels = {r["id"]: r for r in desk._load()["reels"]}
    assert rid_c not in reels and reels[rid_o]["status"] == "preview" and d["discarded_previews"] == [rid_c]
    by_id = {c["id"]: c for c in reel_finder.load_candidates(bot.db)}
    assert by_id["rc_c"]["status"] == "skipped" and by_id["rc_other"]["status"] == "preview"
    st, d2, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid_c}, h)
    assert st == 404 and len(pub_log) == 2
    # 같은 출처로 이미 올린 다른 릴스는 알림과 응답에 적힌다 (자동으로 지우지는 않음)
    assert [o["reel_id"] for o in d["same_source_published"]] == [rid_b] and reels[rid_b]["status"] == "published"
    assert len(alerts) == 1 and alerts[0]["kind"] == "reel_takedown" and alerts[0]["urgent"] is True
    assert "다른 릴스 1편" in alerts[0]["text"] and alerts[0]["link"].startswith("https://www.instagram.com/")
    assert alerts[0]["links"] == [{"label": "인스타에서 열기", "url": alerts[0]["link"]}]
    # 신고한 것은 되돌릴 수 없다
    st, d3, _ = await post_json(bot, f"{API}/status", {"reel_id": rid_a, "status": "made"}, h)
    assert st == 400


# ---------------------------------------------------------------- (6) 오래됐거나 가격이 바뀐 미리보기
async def test_stale_or_repriced_preview_is_not_published(bot: DealBot) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    item = queued(bot, product_id="coupang:rack1", name="자석 주방 선반 정리대", shop="coupang", price=15900,
                  affiliate_url="https://link.coupang.com/a/bRack1223")
    reel_finder.save_candidates(bot.db, [_cand("rc_p"), _cand("rc_s", video_id="ytRack00002", source_url="https://www.youtube.com/shorts/ytRack00002")])
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)
    assert desk._current_price(DEAL) == 15900
    rid = await _preview(bot, h, "rc_p")

    # 미리보기를 만든 뒤 그 상품 가격이 바뀜 → 옛 가격 카드로는 안 올라감
    row = bot.db._q("SELECT payload FROM deal_queue WHERE id = ?", (item.id,))[0]
    payload = json.loads(row["payload"])
    payload["product"]["price"] = 17900
    with bot.db._lock:
        bot.db._conn.execute("UPDATE deal_queue SET payload = ? WHERE id = ?", (json.dumps(payload, ensure_ascii=False), item.id))
    assert desk._current_price(DEAL) == 17900
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 409 and d["code"] == "preview_price_changed" and "15,900원 → 17,900원" in d["text"] and pub_log == []
    st, state, _ = await get_json(bot, f"{API}/state", h)
    pv = next(r for r in state["reels"] if r["id"] == rid)
    assert pv["status"] == "preview" and pv["qc_ok"] is False and "가격이 바뀜" in pv["qc_problems"][0]
    # 가격이 돌아오면 그대로 올릴 수 있다 (다시 확인)
    payload["product"]["price"] = 15900
    with bot.db._lock:
        bot.db._conn.execute("UPDATE deal_queue SET payload = ? WHERE id = ?", (json.dumps(payload, ensure_ascii=False), item.id))

    # 24시간 넘은 미리보기 (만든 상태 'made' 도 같은 규칙)
    rid2 = await _preview(bot, h, "rc_s")
    doc = desk._load()
    for r in doc["reels"]:
        if r["id"] == rid2:
            r["created_at"] = "2026-12-01T00:00:00+00:00"
            r["status"] = "made"
    desk._save(doc)
    st, d2, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid2}, h)
    assert st == 409 and d2["code"] == "preview_stale" and pub_log == []
    st, d3, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
    assert st == 200 and len(pub_log) == 1


# ---------------------------------------------------------------- (7) 하루 2편 상한
async def test_daily_cap_of_two_is_enforced_at_publish(bot: DealBot) -> None:
    assert dealreel.DAILY_PUBLISH_CAP == 2
    with pytest.raises(ValueError):
        DealReelConfig(daily_publish_cap=3)  # 설정으로 올릴 수 없다 (낮추기만)
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [
        _cand(f"rc_{i}", video_id=f"ytRack0000{i}", channel_id=f"UCchan{i}", source_credit=f"@chan{i}",
              source_url=f"https://www.youtube.com/shorts/ytRack0000{i}")
        for i in range(1, 4)
    ])
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = _ok_shorts([])
    desk.publish_fn = _publisher(pub_log)
    rids = [await _preview(bot, h, f"rc_{i}") for i in range(1, 4)]
    for rid in rids[:2]:
        st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rid}, h)
        assert st == 200, d
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rids[2]}, h)
    assert st == 429 and d["code"] == "daily_cap" and "하루 최대 2편" in d["text"] and len(pub_log) == 2
    assert next(r for r in desk._load()["reels"] if r["id"] == rids[2])["status"] == "preview"  # 미리보기는 그대로
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert state["daily_cap"] == {"cap": 2, "used": 2}
    # 오늘 올린 것을 신고·삭제해도 오늘 몫은 돌아오지 않는다
    st, _d, _ = await post_json(bot, f"{API}/status", {"reel_id": rids[0], "status": "deleted"}, h)
    assert st == 200
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rids[2]}, h)
    assert st == 429 and len(pub_log) == 2
    # 날이 바뀌면(어제 올린 것) 다시 올릴 수 있다
    doc = desk._load()
    for r in doc["reels"]:
        if r.get("published_at"):
            r["published_at"] = "2026-12-01T03:00:00+00:00"
    desk._save(doc)
    st, d, _ = await post_json(bot, f"{API}/publish", {"reel_id": rids[2]}, h)
    assert st == 200 and len(pub_log) == 3
    # 설정으로 0 = 발행 멈춤
    bot.settings.deal_reel.daily_publish_cap = 0
    assert desk._daily_cap() == 0
