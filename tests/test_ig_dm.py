"""12/10 인스타(@oneul_hot_deal) 댓글→DM 자동 발송(publisher/ig_dm.py) 종합 테스트 (₩0)."""

from __future__ import annotations

import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from dash_helpers import post_json, push_settings, queued, session_headers
from dealbot.app import DealBot
from dealbot.config import InstagramDmConfig, Settings
from dealbot.publisher import ig_dm
from dealbot.publisher.instagram import (
    API_VERSION,
    GRAPH_BASE,
    InstagramClient,
    InstagramError,
    InstagramPublisher,
    InstagramToken,
)
from dealbot.publisher.scopes import IG_COMMENTS, IG_MESSAGES, MISSING
from dealbot.publisher.templates import TemplateRenderer
from dealbot.utils.timeutil import to_iso


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _setup_token(pub: InstagramPublisher, *, user_id: str = "17841400001", username: str = "oneul_hot_deal") -> InstagramToken:
    tok = InstagramToken(access_token="ig-test-token-1210", user_id=user_id, expires_at=datetime.now(UTC) + timedelta(days=40))
    pub.save_token(tok, username=username)
    pub.dry_run = False
    pub.enabled = True
    return tok


def test_toxic_filter_trigger_mall_and_templates() -> None:
    # 1) 몰 허용 규칙 (12/10 주인 결정: 쿠팡·토스·링크프라이스 허용, 네이버 제외)
    assert ig_dm.is_allowed_dm_mall("coupang") is True
    assert ig_dm.is_allowed_dm_mall("쿠팡") is True
    assert ig_dm.is_allowed_dm_mall("토스") is True
    assert ig_dm.is_allowed_dm_mall("linkprice") is True
    assert ig_dm.is_allowed_dm_mall("naver") is False
    assert ig_dm.is_allowed_dm_mall("네이버 스마트스토어") is False

    # 2) 악플·혐오·욕설·스팸 링크 거르개
    for bad in (
        "시발 링크나 줘",
        "시 발 이거 사기네",
        "ㅅㅂ 광고충 꺼져",
        "완전 사기꾼이네 신고함",
        "주작이네 ㅂㅅ",
        "무료코인 리딩방 링크 https://scam.xyz/a",
        "카지노 안전놀이터 텔레그램 문의",
        "this is a scam fuck off",
    ):
        assert ig_dm.is_toxic_comment(bad) is True, bad
        assert ig_dm.matches_dm_trigger(bad, require_keyword=False) is False, bad

    # 3) 정상 요청 댓글 통과
    for good in ("링크", "링크 부탁드려요!", "ㄹㅋ 주세요", "어디서 구매하나요?", "link please", "가격 좋네요 정보 좀요"):
        assert ig_dm.is_toxic_comment(good) is False, good
        assert ig_dm.matches_dm_trigger(good, keyword="링크", require_keyword=True) is True, good

    assert ig_dm.matches_dm_trigger("와 예쁘네요", keyword="링크", require_keyword=True) is False
    assert ig_dm.matches_dm_trigger("와 예쁘네요", keyword="링크", require_keyword=False) is True

    # 4) 쿠팡 subId=insta_dm 자동 부착
    cp_url = "https://link.coupang.com/re/AFFSDP?lptag=AF1234"
    tagged = ig_dm.append_insta_dm_subid(cp_url, "insta_dm")
    assert "subId=insta_dm" in tagged
    assert ig_dm.append_insta_dm_subid(tagged, "insta_dm") == tagged  # 중복 추가 안 함
    assert ig_dm.append_insta_dm_subid("https://toss.im/_m/abc", "insta_dm") == "https://toss.im/_m/abc"

    # 5) 6종 DM 문구 + 첫 줄 '광고' 고지 + 상품/가격 + 부드러운 팔로우 한 줄 + 품절 무링크
    post = {
        "title": "무선 청소기 프로",
        "price": 129000,
        "regular_price": 219000,
        "mall": "쿠팡",
        "disclosure": "광고 · 쿠팡 파트너스 활동으로 일정액의 수수료를 제공받을 수 있습니다",
        "link_url": cp_url,
    }
    texts = {ig_dm.build_dm_text(post, template_idx=i) for i in range(len(ig_dm.DM_TEMPLATES))}
    assert len(texts) == len(ig_dm.DM_TEMPLATES)
    for t in texts:
        assert t.splitlines()[0].startswith("광고")
        assert "무선 청소기 프로" in t and "129,000원" in t and "subId=insta_dm" in t
        assert "@oneul_hot_deal" in t
        assert "팔로우해야" not in t

    sold = ig_dm.build_dm_text(post, sold_out=True)
    assert sold.splitlines()[0].startswith("광고")
    assert "품절" in sold and "https://" not in sold

    # 6) 8종 공개 답글 — 링크 절대 없음
    replies = {ig_dm.build_public_reply_text(template_idx=i) for i in range(len(ig_dm.PUBLIC_REPLY_TEMPLATES))}
    assert len(replies) == len(ig_dm.PUBLIC_REPLY_TEMPLATES)
    for r in replies:
        assert "http" not in r.lower() and ".com" not in r.lower() and "link." not in r.lower()


async def test_register_dm_post_polling_private_reply_public_reply_and_privacy(bot: DealBot) -> None:
    now = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    _setup_token(bot.instagram)

    # 1) 게시물 등록 + 조회 + 7일 만료 확인
    ig_dm.register_dm_post(
        bot.db,
        media_id="1800111222333",
        deal_id="q1_earbuds",
        title="노이즈캔슬링 무선 이어폰",
        price=189000,
        regular_price=329000,
        mall="쿠팡",
        disclosure="광고 · 쿠팡 파트너스 활동으로 일정액의 수수료를 제공받을 수 있습니다",
        link_id="q1",
        link_url="https://link.coupang.com/re/AFFSDP?lptag=AF999",
        enabled_at=to_iso(now - timedelta(hours=1)),
        expires_at=to_iso(now + timedelta(days=6)),
    )
    active = ig_dm.list_dm_posts(bot.db, active_only=True, now=now)
    assert len(active) == 1 and active[0]["media_id"] == "1800111222333"

    # 2) 공식 Graph API 목 클라이언트 구성 (댓글 5개: 정상 1 · 같은 사람 중복 1 · 악플 1 · 내 계정 1 · 7일 만료 1)
    sent_dms: list[tuple[str, str]] = []
    public_replies: list[tuple[str, str]] = []
    sleeps: list[float] = []

    async def fake_list_comments(token: InstagramToken, media_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        assert media_id == "1800111222333"
        return [
            {"id": "c_ok_1", "text": "링크 부탁드려요!", "timestamp": to_iso(now - timedelta(minutes=5)), "from": {"id": "u_alice", "username": "alice_secret_handle"}},
            {"id": "c_dup_user", "text": "링크 한 번 더요", "timestamp": to_iso(now - timedelta(minutes=3)), "from": {"id": "u_alice", "username": "alice_secret_handle"}},
            {"id": "c_toxic", "text": "시발 사기꾼이네 신고함", "timestamp": to_iso(now - timedelta(minutes=4)), "from": {"id": "u_troll", "username": "troll99"}},
            {"id": "c_own", "text": "링크 댓글 남겨주세요!", "timestamp": to_iso(now - timedelta(minutes=6)), "from": {"id": "17841400001", "username": "oneul_hot_deal"}},
            {"id": "c_old", "text": "링크요", "timestamp": to_iso(now - timedelta(days=9)), "from": {"id": "u_old", "username": "old_user"}},
        ]

    async def fake_send_dm(token: InstagramToken, comment_id: str, text: str) -> dict[str, Any]:
        sent_dms.append((comment_id, text))
        return {"recipient_id": "hashed", "message_id": "m_1"}

    async def fake_reply(token: InstagramToken, comment_id: str, message: str) -> str:
        public_replies.append((comment_id, message))
        return "r_1"

    async def fake_sleep(sec: float) -> None:
        sleeps.append(sec)

    bot.instagram.client.list_comments = fake_list_comments  # type: ignore[method-assign]
    bot.instagram.client.send_private_reply = fake_send_dm  # type: ignore[method-assign]
    bot.instagram.client.reply_comment = fake_reply  # type: ignore[method-assign]

    worker = ig_dm.InstagramDmWorker(
        bot.instagram,
        bot.db,
        config=InstagramDmConfig(dm_delay_min_sec=3.0, dm_delay_max_sec=8.0, public_reply_delay_min_sec=20.0, public_reply_delay_max_sec=45.0),
        sleep_fn=fake_sleep,
        rng=random.Random(42),
    )
    res = await worker.poll_once(now=now)
    assert res["ok"] is True
    assert res["posts_checked"] == 1
    assert res["comments_seen"] == 5
    assert res["dm_sent"] == 1
    assert res["public_replied"] == 1
    assert res["skipped_toxic"] == 1
    assert res["skipped_dup"] == 1

    # 비공개 답장 1통 + 공개 답글 1건 정확히 c_ok_1 에만
    assert len(sent_dms) == 1 and sent_dms[0][0] == "c_ok_1"
    assert sent_dms[0][1].startswith("광고") and "subId=insta_dm" in sent_dms[0][1]
    assert len(public_replies) == 1 and public_replies[0][0] == "c_ok_1"
    assert "http" not in public_replies[0][1].lower()
    # 무작위 지연 (DM 3~8초, 공개 답글 20~45초)
    assert len(sleeps) == 2 and 3.0 <= sleeps[0] <= 8.0 and 20.0 <= sleeps[1] <= 45.0

    # 개인정보 보호: DB kv 어디에도 아이디('alice_secret_handle'·'troll99')나 댓글 원문이 저장되지 않음
    for kv_key in (ig_dm.IG_DM_SENT_KEY, ig_dm.IG_DM_LOG_KEY):
        raw = bot.db.kv_get(kv_key) or ""
        assert "alice_secret_handle" not in raw
        assert "troll99" not in raw
        assert "링크 부탁드려요" not in raw
        assert "사기꾼" not in raw

    # 두 번째 폴링에서는 이미 보낸 댓글/작성자 전부 중복 건너뜀
    res2 = await worker.poll_once(now=now + timedelta(minutes=2))
    assert res2["dm_sent"] == 0 and res2["skipped_dup"] == 2

    # 통계 확인
    st = worker.stats(now=now)
    assert st["active_posts"] == 1 and st["today_sent"] == 1 and st["today_public_replied"] == 1 and st["paused"] is None

    # 데런픽 룩 계정(look)에서는 절대 실행되지 않음
    look_worker = ig_dm.InstagramDmWorker(bot.instagram_look, bot.db)
    look_res = await look_worker.poll_once(now=now)
    assert look_res["skipped"] == "not_main_account"


async def test_pause_on_spam_limit_and_missing_scope(bot: DealBot) -> None:
    now = datetime(2026, 12, 10, 14, 0, tzinfo=UTC)
    _setup_token(bot.instagram)
    ig_dm.register_dm_post(
        bot.db,
        media_id="1800999",
        title="테스트 특가",
        price=19900,
        mall="쿠팡",
        link_url="https://link.coupang.com/re/AFFSDP?lptag=AF1",
        enabled_at=to_iso(now - timedelta(minutes=10)),
        expires_at=to_iso(now + timedelta(days=7)),
    )

    async def fake_comments(token: InstagramToken, media_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        return [{"id": "c_err_1", "text": "링크요", "timestamp": to_iso(now - timedelta(minutes=1)), "from": {"id": "u_bob"}}]

    async def fail_spam(token: InstagramToken, comment_id: str, text: str) -> dict[str, Any]:
        raise InstagramError("Action blocked: spam detected", code=368, step="private_reply")

    bot.instagram.client.list_comments = fake_comments  # type: ignore[method-assign]
    bot.instagram.client.send_private_reply = fail_spam  # type: ignore[method-assign]

    async def no_sleep(_s: float) -> None:
        return None

    worker = ig_dm.InstagramDmWorker(
        bot.instagram,
        bot.db,
        config=InstagramDmConfig(dm_delay_min_sec=0.0, dm_delay_max_sec=0.0, public_reply_delay_min_sec=0.0, public_reply_delay_max_sec=0.0),
        notifier=bot.notifier,
        sleep_fn=no_sleep,
    )
    r1 = await worker.poll_once(now=now)
    assert r1["failed"] == 1
    assert worker.is_paused(now=now) is True
    assert "368" in (worker.pause_info(now=now) or {}).get("reason", "")

    # 멈춤 동안에는 폴링을 즉시 건너뜀 (반복 시도 금지)
    r2 = await worker.poll_once(now=now + timedelta(minutes=5))
    assert r2["skipped"] == "paused" and r2["posts_checked"] == 0

    # 권한 오류(code=200) → ScopeState missing 기록 + 같은 토큰 반복 호출 금지
    worker.clear_pause()

    async def fail_perm(token: InstagramToken, comment_id: str, text: str) -> dict[str, Any]:
        raise InstagramError("Missing permission", code=200, step="private_reply")

    bot.instagram.client.send_private_reply = fail_perm  # type: ignore[method-assign]
    r3 = await worker.poll_once(now=now + timedelta(minutes=10))
    assert r3["failed"] == 1
    assert bot.instagram.scopes.status(IG_MESSAGES) == MISSING
    worker.clear_pause()
    r4 = await worker.poll_once(now=now + timedelta(minutes=15))
    assert r4["skipped"] == "missing_scope" and r4["posts_checked"] == 0


async def test_instagram_client_official_graph_endpoints() -> None:
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        calls.append((request.method, str(request.url), body))
        if request.url.path.endswith("/comments"):
            return httpx.Response(200, json={"data": [{"id": "c1", "text": "링크"}]})
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json={"recipient_id": "r1", "message_id": "m1"})
        if request.url.path.endswith("/replies"):
            return httpx.Response(200, json={"id": "rep1"})
        return httpx.Response(404, json={"error": {"message": "not found"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = InstagramClient(http)
        tok = InstagramToken(access_token="tok_abc", user_id="178414999")
        cs = await client.list_comments(tok, "1800123")
        assert len(cs) == 1 and cs[0]["id"] == "c1"
        dm = await client.send_private_reply(tok, "c1", "광고 · 링크예요")
        assert dm["message_id"] == "m1"
        rid = await client.reply_comment(tok, "c1", "DM 보내드렸어요!")
        assert rid == "rep1"

    assert calls[0][0] == "GET" and f"{GRAPH_BASE}/{API_VERSION}/1800123/comments" in calls[0][1]
    assert calls[1][0] == "POST" and f"{GRAPH_BASE}/{API_VERSION}/178414999/messages" in calls[1][1]
    assert calls[1][2] == {"recipient": {"comment_id": "c1"}, "message": {"text": "광고 · 링크예요"}}
    assert calls[2][0] == "POST" and f"{GRAPH_BASE}/{API_VERSION}/c1/replies" in calls[2][1]


async def test_dealreel_publish_calls_ig_dm_register_hook(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    """dealreel.py 의 publish 가 실제 publisher.ig_dm.register_dm_post 를 호출해 연동되는지 확인."""
    from types import SimpleNamespace

    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1210")
    queued(bot, name="원터치 텀블러 특가", affiliate_url="https://link.coupang.com/a/bTumbler1")
    h = session_headers(bot)

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    desk.shorts_call_fn = lambda base, tok, payload, vp: {
        "ok": True,
        "deal_id": payload["deal_id"],
        "mp4_url": "/o-demo/deal_reels/t1.mp4",
        "duration_sec": 10.5,
        "rendered_price": f"{payload['price']:,}원",
        "qc": {"ok": True, "errors": [], "probe": {"width": 1080, "height": 1920, "duration_sec": 10.5}},
    }

    async def fake_pub(_url: str, _cap: str) -> SimpleNamespace:
        return SimpleNamespace(ok=True, message_id=777888999)

    desk.publish_fn = fake_pub
    st, st_doc, _ = await post_json(bot, "/dashboard/api/dealreel/make", {"deal_id": bot.dashboard.api.dealreel._load() and "" or ""}, h)
    # 정상 딜 선택 (12/10: 영상 필수 + 주인 레퍼럴 필수)
    from dash_helpers import get_json

    _, sdoc, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    did = sdoc["deals"][0]["deal_id"]
    s1, d1, _ = await post_json(
        bot,
        "/dashboard/api/dealreel/make",
        {"deal_id": did, "video_url": "https://cdn.example.org/tumbler.mp4", "source_credit": "@tumbler_tip"},
        h,
    )
    assert s1 == 200 and d1["ok"] is True

    called: list[str] = []
    orig_reg = ig_dm.register_dm_post

    def spy_reg(db: Any, **kw: Any) -> dict[str, Any]:
        called.append(str(kw.get("media_id")))
        return orig_reg(db, **kw)

    monkeypatch.setattr(ig_dm, "register_dm_post", spy_reg)
    s2, d2, _ = await post_json(bot, "/dashboard/api/dealreel/publish", {"reel_id": d1["reel"]["id"]}, h)
    assert s2 == 200 and d2["ok"] is True
    assert called == ["777888999"]
    posts = ig_dm.list_dm_posts(bot.db, active_only=True)
    assert any(p["media_id"] == "777888999" for p in posts)
