"""12/24 검수에서 나온 것 고침 (딜 릴스 @oneul_hot_deal):
1. 리스트 영상 받기 실패(쇼츠 서버 HTTP 422 · failed_item) → 그 후보만 실패, 다음에는 다른 3개 · 화면에는 안내문(날것 오류 없음)
5. 리스트 deal_id 는 후보 3개 id 로 만든 고정 값 (다시 눌러도 쇼츠 서버의 같은 파일) · 기다림 시간은 쇼츠 최악을 덮음
6. 리스트 DM 은 링크마다 품절을 보고 남은 링크만 · 모두 품절이면 품절 안내
7. 댓글 낱말은 물건 낱말 먼저 · 후크는 낱말 종류에 맞게
4. '최근 30일 확인가' → '최근 30일 평균가' (값이 30일 평균)
쇼츠 서버는 이 시험이 띄운 진짜 로컬 HTTP 서버 (유튜브·인스타 요청 0 · 로그인 0 · ₩0)."""

from __future__ import annotations

import json
import random
import threading
import time
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import InstagramDmConfig, Settings
from dealbot.dashboard import dealreel, reel_copy, reel_finder
from dealbot.dashboard.webapp import STATIC_DIR
from dealbot.publisher import ig_dm
from dealbot.publisher.instagram import InstagramToken
from dealbot.utils.timeutil import to_iso

API = "/dashboard/api/dealreel"
SEEN = (datetime.now(UTC) - timedelta(hours=3)).isoformat(timespec="seconds")
TITLES = [
    ("문틈 외풍 차단 문풍지 5m 2개", 9900),
    ("냉동 닭가슴살 스테이크 100g 30팩", 29900),
    ("욕실 무타공 코너 선반 2단", 12900),
    ("싱크대 물빠짐 수세미 거치대", 7900),
]


def _cand(n: int) -> dict[str, Any]:
    title, price = TITLES[n - 1]
    return {
        "id": f"rc_f{n}", "video_id": f"ytFix00000{n}", "platform": "youtube", "title": f"video {n}", "channel_title": f"Ch{n}",
        "channel_id": f"UCfix{n}", "source_credit": f"@ch{n}", "source_url": f"https://www.youtube.com/shorts/ytFix00000{n}",
        "score": 70.0 - n, "has_referral": True, "status": "pending", "note": "", "keyword": title.split()[-1], "created_at": SEEN,
        "deal": {"deal_id": f"cp_f{n}", "product_id": f"coupang:f{n}", "title": title, "price": price, "regular_price": price,
                 "mall": "쿠팡", "shop": "coupang", "link_url": f"https://link.coupang.com/a/bFix{n}", "price_checked_at": SEEN},
    }


class _Shorts:
    """진짜 로컬 HTTP 서버 — POST /api/deal-reel 에 정해 둔 답(상태 코드·본문)을 차례로 준다."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.answers: list[tuple[int, dict[str, Any], float]] = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8"))
                outer.requests.append(body)
                code, doc, wait = outer.answers.pop(0) if outer.answers else (500, {"detail": "no answer"}, 0.0)
                if wait:
                    time.sleep(wait)
                raw = json.dumps(doc, ensure_ascii=False).encode("utf-8")
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                except OSError:
                    pass   # 딜봇이 기다리다 끊은 경우

            def log_message(self, *_a: Any) -> None:
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def _ok_list(payload_id: str = "x") -> dict[str, Any]:
    return {"ok": True, "mp4_url": f"/o-demo/deal_reels/{payload_id}.mp4", "duration_sec": 46.0, "rendered_price": "9,900원",
            "reel_format": "list", "comment_keyword": "모음", "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 46.0}}}


def _dl_fail(idx: int, *, error: str = "받기 실패(폰에서 저장해 직접 올리기) — 유튜브 받기 실패", detail: str = "yt-dlp exit 1: ERROR: [youtube] ytFix: Video unavailable") -> dict[str, Any]:
    # 쇼츠 서버 render_deal_reel 이 list 받기 실패 때 주는 본문 그대로 (deal_reel_api 가 HTTP 422 로 답함)
    return {"ok": False, "download_failed": True, "manual_upload_needed": True, "platform": "youtube", "deal_id": f"cp_f{idx + 1}",
            "failed_item": idx, "error": error, "detail": detail}


@pytest.fixture
def shorts():  # type: ignore[no-untyped-def]
    srv = _Shorts()
    yield srv
    srv.close()


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shorts: _Shorts):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", shorts.url)
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1224")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(k, raising=False)   # 로컬 서버로 가는 요청이 프록시를 타지 않게
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _status(bot: DealBot) -> dict[str, str]:
    return {c["id"]: c["status"] for c in reel_finder.load_candidates(bot.db)}


# ---------------------------------------------------------------- 1. 진짜 HTTP 422 (failed_item)
async def test_list_download_422_marks_only_that_candidate_and_next_try_uses_other_trio(bot: DealBot, shorts: _Shorts) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    assert desk.shorts_call_fn is dealreel._default_call_shorts_api          # 가짜 함수가 아니라 진짜 HTTP 호출
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(n) for n in (1, 2, 3, 4)])
    st, d, _ = await get_json(bot, f"{API}/state", h)
    first_ids = d["format_plan"]["candidate_ids"]
    assert len(first_ids) == 3

    shorts.answers = [(422, _dl_fail(1), 0.0), (200, _ok_list(), 0.0)]
    st, d, _ = await post_json(bot, f"{API}/list_make", {}, h)
    assert st == 202
    await desk._list_task
    sent = shorts.requests[0]
    failed_cid = first_ids[1]
    assert [it["deal_id"] for it in sent["items"]][1] == f"cp_f{failed_cid[-1]}"
    # 그 후보만 실패 · 나머지는 그대로 대기
    stat = _status(bot)
    assert stat[failed_cid] == "failed" and all(v == "pending" for k, v in stat.items() if k != failed_cid), stat
    st, d, _ = await get_json(bot, f"{API}/state", h)
    job = d["list_job"]
    assert job["state"] == "failed" and job["code"] == "list_item_failed"
    assert "2번째 상품" in job["text"] and "다른 후보" in job["text"]
    assert "yt-dlp" not in job["text"] and "ERROR" not in job["text"] and "Video unavailable" not in job["text"]   # 날것 오류는 화면에 없음
    note = next(c["note"] for c in reel_finder.load_candidates(bot.db) if c["id"] == failed_cid)
    assert "yt-dlp" not in note and "받기 실패" in note
    # 다음에는 실패한 후보를 뺀 다른 3개
    second_ids = d["format_plan"]["candidate_ids"]
    assert len(second_ids) == 3 and failed_cid not in second_ids and set(second_ids) != set(first_ids)
    st, d, _ = await post_json(bot, f"{API}/list_make", {}, h)
    assert st == 202
    await desk._list_task
    assert len(shorts.requests) == 2
    assert f"cp_f{failed_cid[-1]}" not in [it["deal_id"] for it in shorts.requests[1]["items"]]
    assert shorts.requests[1]["deal_id"] != sent["deal_id"]
    st, d, _ = await get_json(bot, f"{API}/state", h)
    assert d["list_job"]["state"] == "done" and any(r["reel_format"] == "list" and r["status"] == "preview" for r in d["reels"])


async def test_account_wide_download_block_does_not_fail_candidates(bot: DealBot, shorts: _Shorts) -> None:
    """유튜브 하루 상한·막힘은 그 영상 탓이 아니다 → 후보를 실패로 바꾸지 않고 안내문만."""
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    reel_finder.save_candidates(bot.db, [_cand(n) for n in (1, 2, 3)])
    cap_msg = "유튜브 받기 하루 상한(14/14) — 내일 다시"
    shorts.answers = [(422, _dl_fail(0, error=f"받기 실패(폰에서 저장해 직접 올리기) — {cap_msg}", detail=cap_msg), 0.0)]
    res = await desk.make_list(reel_finder.load_candidates(bot.db))
    assert res["ok"] is False and res["code"] == "list_download_blocked" and "하루 상한" in res["text"]
    assert set(_status(bot).values()) == {"pending"}
    # 쇼츠 서버가 account_wide 를 알려 주면 글자와 상관없이 같은 처리
    shorts.answers = [(422, {**_dl_fail(2), "account_wide": True}, 0.0)]
    res = await desk.make_list(reel_finder.load_candidates(bot.db))
    assert res["code"] == "list_download_blocked" and set(_status(bot).values()) == {"pending"}


def test_default_call_keeps_422_body_and_still_raises_other_errors(shorts: _Shorts, monkeypatch: pytest.MonkeyPatch) -> None:
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(k, raising=False)
    long_detail = "yt-dlp " + "x" * 900      # 본문이 300자를 넘어도 failed_item 을 읽는다
    shorts.answers = [(422, _dl_fail(2, detail=long_detail), 0.0), (422, {"detail": "딜 릴스 품질 검사 실패: 가격"}, 0.0), (500, {"detail": "boom"}, 0.0)]
    res = dealreel._default_call_shorts_api(shorts.url, "tok", {"deal_id": "a", "reel_format": "list"}, None)
    assert res["ok"] is False and res["failed_item"] == 2 and res["error"].startswith("받기 실패") and res["http_status"] == 422
    with pytest.raises(RuntimeError, match="품질 검사 실패"):      # 받기 실패가 아닌 422 는 그대로 오류
        dealreel._default_call_shorts_api(shorts.url, "tok", {"deal_id": "a"}, None)
    with pytest.raises(RuntimeError, match=r"쇼츠 서버 오류\(500\)"):
        dealreel._default_call_shorts_api(shorts.url, "tok", {"deal_id": "a"}, None)


# ---------------------------------------------------------------- 5. 고정 deal_id · 기다림 시간
async def test_list_timeout_then_retry_sends_same_deal_id(bot: DealBot, shorts: _Shorts, monkeypatch: pytest.MonkeyPatch) -> None:
    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)
    reel_finder.save_candidates(bot.db, [_cand(n) for n in (1, 2, 3)])
    monkeypatch.setattr(dealreel, "SHORTS_LIST_WAIT_SEC", 0.4)
    shorts.answers = [(200, _ok_list(), 1.5), (200, _ok_list(), 0.0)]       # 첫 답은 기다림보다 늦게 온다
    st, d, _ = await post_json(bot, f"{API}/list_make", {}, h)
    await desk._list_task
    st, d, _ = await get_json(bot, f"{API}/state", h)
    job = d["list_job"]
    assert job["code"] == "shorts_timeout" and "아직 만드는 중" in job["text"] and "다시 누르면" in job["text"]
    assert not job["text"].startswith("리스트 릴스를 못 만들었어요")
    assert set(_status(bot).values()) == {"pending"} and d["reels"] == []      # 시간 초과로는 후보를 실패로 안 바꿈
    st, d, _ = await post_json(bot, f"{API}/list_make", {}, h)
    await desk._list_task
    a, b = shorts.requests
    ids = sorted(c["id"] for c in reel_finder.load_candidates(bot.db))
    assert a["deal_id"] == b["deal_id"] == reel_copy.list_deal_id(ids)        # 같은 3개 → 같은 id → 쇼츠 서버의 같은 파일
    assert a["force"] is False and [it["deal_id"] for it in a["items"]] == [it["deal_id"] for it in b["items"]]
    st, d, _ = await get_json(bot, f"{API}/state", h)
    assert d["list_job"]["state"] == "done"


def test_list_deal_id_is_order_free_and_wait_covers_shorts_worst_case() -> None:
    assert reel_copy.list_deal_id(["rc_b", "rc_a", "rc_c"]) == reel_copy.list_deal_id(["rc_c", "rc_b", "rc_a"])
    assert reel_copy.list_deal_id(["rc_a", "rc_b", "rc_c"]) != reel_copy.list_deal_id(["rc_a", "rc_b", "rc_d"])
    did = reel_copy.list_deal_id(["rc_a", "rc_b", "rc_c"])
    assert did.startswith("list_") and len(did) <= 40 and did.replace("_", "").isalnum()
    # 쇼츠 최악: 유튜브 받기 (사이 쉼 40 + yt-dlp 120) × 3 + ffmpeg 420
    assert dealreel.SHORTS_LIST_WAIT_SEC >= (40 + 120) * 3 + 420 + 60
    assert dealreel.SHORTS_WAIT_SEC == 180.0


# ---------------------------------------------------------------- 6. 리스트 DM 품절 — 링크마다
def _list_post(bot: DealBot) -> dict[str, Any]:
    items = [{"title": TITLES[i][0], "price": TITLES[i][1], "mall": "쿠팡", "shop": "coupang",
              "link_url": f"https://link.coupang.com/a/bFix{i + 1}"} for i in range(3)]
    ig_dm.register_dm_post(
        bot.db, media_id="1800999000111", deal_id="list_x", title=items[0]["title"], price=items[0]["price"], mall="쿠팡", shop="coupang",
        disclosure="쿠팡 파트너스 활동의 일환으로 수수료를 제공받습니다.", link_id="l1", link_url=items[0]["link_url"],
        keyword="모음", price_checked_at="2026-12-24T05:10:00+00:00", items=items,
    )
    post = ig_dm.get_dm_post(bot.db, "1800999000111")
    assert post is not None
    return post


def test_list_dm_text_sends_available_links_and_notes_sold_out(bot: DealBot) -> None:
    post = _list_post(bot)
    full = ig_dm.build_dm_text(post)
    assert all(f"/a/bFix{i}" in full for i in (1, 2, 3)) and "3가지입니다" in full.splitlines()[0] and "품절" not in full
    part = ig_dm.build_dm_text(post, sold_out_items=[0])            # 첫 상품이 품절이어도 남은 두 링크는 간다
    assert "/a/bFix1" not in part and "/a/bFix2" in part and "/a/bFix3" in part
    assert "2가지입니다" in part.splitlines()[0] and "1. 문틈 외풍 차단 문풍지 5m 2개 — 품절이라 링크를 뺐어요" in part
    assert part.startswith("광고 · 제휴 링크예요.") and part.count("👉") == 2
    gone = ig_dm.build_dm_text(post, sold_out_items=[0, 1, 2])      # 모두 품절이면 품절 안내 (링크 0)
    assert "모두 품절" in gone and "http" not in gone and gone.startswith("광고")
    assert "모두 품절" in ig_dm.build_dm_text(post, sold_out=True) and "http" not in ig_dm.build_dm_text(post, sold_out=True)
    # 이름이 낱말 사이에서 줄어든다 (숫자가 가격 앞에 붙지 않음)
    long_post = {**post, "items": [{**post["items"][0], "title": "냉동 닭가슴살 스테이크 100g 30팩 대용량 벌크 구성 특가전 모음"}] + post["items"][1:]}
    line = ig_dm.build_dm_text(long_post).splitlines()[2]
    assert line.startswith("1. ") and "… — 9,900원" in line and len(line.split(" — ")[0]) <= 3 + 33


async def test_dm_worker_checks_stock_per_link(bot: DealBot) -> None:
    now = datetime(2026, 12, 24, 6, 0, tzinfo=UTC)
    tok = InstagramToken(access_token="ig-test-1224", user_id="17841400001", expires_at=now + timedelta(days=40))
    bot.instagram.save_token(tok, username="oneul_hot_deal")
    bot.instagram.dry_run = False
    bot.instagram.enabled = True
    post = _list_post(bot)
    sent: list[str] = []
    asked: list[str] = []
    sold_links: set[str] = {"https://link.coupang.com/a/bFix1"}

    async def fake_dm(_tok: InstagramToken, _cid: str, text: str) -> dict[str, Any]:
        sent.append(text)
        return {"message_id": "m"}

    async def fake_reply(_tok: InstagramToken, _cid: str, _msg: str) -> str:
        return "r"

    async def no_sleep(_s: float) -> None:
        return None

    def check(target: dict[str, Any]) -> bool:
        asked.append(str(target.get("link_url")))
        return str(target.get("link_url")) in sold_links

    bot.instagram.client.send_private_reply = fake_dm  # type: ignore[method-assign]
    bot.instagram.client.reply_comment = fake_reply  # type: ignore[method-assign]
    worker = ig_dm.InstagramDmWorker(bot.instagram, bot.db, config=InstagramDmConfig(), sleep_fn=no_sleep, rng=random.Random(1), soldout_check_fn=check)

    def comment(n: int) -> dict[str, Any]:
        return {"id": f"c{n}", "text": "모음", "timestamp": to_iso(now - timedelta(minutes=1)), "from": {"id": f"u{n}", "username": f"user{n}"}}

    r1 = await worker.process_comment(post, comment(1), tok, now=now)
    assert r1["action"] == "sent" and r1["sold_out"] is False and r1["sold_out_items"] == [0]
    assert asked == [f"https://link.coupang.com/a/bFix{i}" for i in (1, 2, 3)]          # 링크 3개를 따로 물음
    assert "/a/bFix1" not in sent[0] and "/a/bFix2" in sent[0] and "/a/bFix3" in sent[0] and "품절이라 링크를 뺐어요" in sent[0]

    sold_links.update({"https://link.coupang.com/a/bFix2", "https://link.coupang.com/a/bFix3"})
    r2 = await worker.process_comment(post, comment(2), tok, now=now)
    assert r2["action"] == "sent" and r2["sold_out"] is True and "모두 품절" in sent[1] and "http" not in sent[1]

    sold_links.clear()
    r3 = await worker.process_comment(post, comment(3), tok, now=now)
    assert r3["sold_out_items"] == [] and all(f"/a/bFix{i}" in sent[2] for i in (1, 2, 3))


# ---------------------------------------------------------------- 7. 댓글 낱말·후크
def test_keyword_prefers_product_noun_over_place_word() -> None:
    assert reel_copy.pick_keyword({"title": "욕실 수납 선반"}) == "선반"
    assert reel_copy.pick_keyword({"title": "욕실 무타공 코너 선반 2단"}) == "선반"
    assert reel_copy.pick_keyword({"title": "싱크대 물빠짐 수세미 거치대"}) == "거치대"
    assert reel_copy.pick_keyword({"title": "쓰레기통 10L"}) == "휴지통"
    assert reel_copy.pick_keyword({"title": "욕실 정리 세트"}) == "욕실"           # 물건 낱말이 없을 때만 장소 낱말
    assert reel_copy.pick_keyword({"title": "문틈 외풍 차단 문풍지 5m 2개"}) == "외풍"  # 문제 낱말은 그대로
    for kw in ("선반", "거치대", "휴지통", "욕실"):
        assert reel_copy.KEYWORD_RE.fullmatch(kw)
    assert reel_copy.keyword_kind("선반") == "thing" and reel_copy.keyword_kind("욕실") == "place" and reel_copy.keyword_kind("청소") == "action"


def test_hook_template_fits_the_word_kind() -> None:
    def hook(title: str) -> str:
        return reel_copy.hook_line({"title": title, "price": 9900, "mall": "쿠팡"})

    assert hook("욕실 수납 선반") == "쿠팡에서 선반 살 때 이 조건부터 보세요"
    assert hook("욕실 정리 세트") == "욕실에 둘 물건, 쿠팡 가격부터 보세요"
    assert hook("곰팡이 제거 청소 젤") == "쿠팡에서 청소 용품 살 때 이 조건부터 보세요"
    assert hook("냉동 블루베리 1kg") == "쿠팡에서 냉동 식품 살 때 이 조건부터 보세요"
    for bad in ("욕실 살 때", "청소 살 때", "냉동 살 때", "주방 살 때"):
        for t in ("욕실 수납 선반", "욕실 정리 세트", "곰팡이 제거 청소 젤", "냉동 블루베리 1kg", "주방 정리 용품"):
            assert bad not in hook(t)
    assert reel_copy.keyword_hook("링크", "쿠팡") == "" and reel_copy.keyword_hook("선반", "") == "" and reel_copy.keyword_hook("모음", "쿠팡") == ""
    assert all(len(hook(t)) <= 40 and "최저가" not in hook(t) for t in ("욕실 수납 선반", "욕실 정리 세트", "곰팡이 제거 청소 젤"))


# ---------------------------------------------------------------- 4. '최근 30일 평균가'
def test_thirty_day_value_is_labelled_average_everywhere() -> None:
    deal = {"title": "페달 휴지통 20L", "price": 15000, "regular_price": 20000, "regular_price_source": dealreel.PRICE_SOURCE_HISTORY,
            "price_history_count": 4, "discount_pct": 25, "mall": "쿠팡"}
    assert reel_copy.BASIS_LABEL == "최근 30일 평균가"
    assert reel_copy.hook_line(deal) == "최근 30일 평균 20,000원, 지금 15,000원이에요"
    reel = {"reel_format": "single", "comment_keyword": "휴지통", "price_checked_at": "2026-12-24T05:10:00+00:00", "deal": deal}
    cap = dealreel.build_reel_caption(deal, reel=reel)
    assert "최근 30일 평균가 20,000원보다 5,000원 낮아요" in cap
    legacy = dealreel.build_reel_caption(deal, source_credit="@ch1")          # 옛 틀 캡션도 30일 값은 평균가로
    assert "최근 30일 평균가 20,000원 → 지금 15,000원" in legacy
    dm = ig_dm.build_dm_text({"title": "페달 휴지통", "price": 15000, "regular_price": 20000, "basis_ok": True,
                              "link_url": "https://link.coupang.com/a/bFix1", "price_checked_at": "2026-12-24T05:10:00+00:00"})
    assert "최근 30일 평균가 20,000원보다 5,000원 낮아요" in dm
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    for blob in (cap, legacy, dm, js, reel_copy.hook_line(deal)):
        assert "30일 확인가" not in blob and "최저가" not in blob
    assert "평소가" not in cap and "평소" not in dm and "평소" not in reel_copy.hook_line(deal)
    # 리스트 캡션의 상품명은 낱말 사이에서 줄인다
    assert reel_copy.short_title("냉동 닭가슴살 스테이크 100g 30팩", 14) == "냉동 닭가슴살 스테이크…"
    assert reel_copy.short_title("욕실 선반", 14) == "욕실 선반"
