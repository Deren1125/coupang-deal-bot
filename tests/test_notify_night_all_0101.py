"""주인 01/01 '매일 밤 블로그 글 올릴 시간에 내가 해야 할 것을 전부 한 번에 알림으로 — 유튜브 고정 댓글·롱폼↔숏폼 연결까지, 로그인된 모든 기기로'.

notify/night_ready 한 통: 20:25 (준비된 글 1편 이상이면 바로 · 0편이면 21:00 현황) · 본문 ① 블로그 데런픽 → 라커룸 → 트로트 ② 쇼츠 종류별 (0 은 뺌)
③ 그 밖 대시보드 할 일 · 하루 한 번 · 기기 0대면 10분마다 · notify/stats_remind 는 그 한 통이 간 날 21:30 에 안 보내고 23:00 에만.
"""
from __future__ import annotations

import json

import pytest

from dealbot.dashboard import autopub, shtodo, statscap
from dealbot.notify import night_ready, stats_remind
from test_dash_statscap import FakeDb
from test_night_ready import Router, at, make_bot, make_rv

FULL = {"hotdeal": 6, "issue": 5, "finance": 4}
SC = {"pin": 12, "rel": 9, "etc": 0, "like": 8, "ask": 0}
ZERO = {"pin": 0, "rel": 0, "etc": 0, "like": 0, "ask": 0}


def rv_with(counts: dict[str, int], *, neighbors: int = 0, neighbors_done: int = 0, sns: int = 0, ably: int = 0, published_left: int = 0) -> dict:
    rv = make_rv(counts)
    items = rv["slots"][0]["items"]
    for n in range(neighbors):
        items.append({"id": f"nb:{n}", "group": "이웃", "blog": "issue", "title": f"서로이웃 {n}", "done": n < neighbors_done})
    for n in range(sns):
        items.append({"id": f"sns:{n}", "group": "SNS", "blog": "", "title": f"팔로우 {n}", "done": False})
    for n in range(published_left):  # 오늘 '발행' 줄 (블로그 하루치 — 그 밖 할 일에 안 셈)
        items.append({"id": f"pub:{n}", "group": "발행", "blog": "hotdeal", "title": f"발행 {n}", "done": False})
    rv["ably"] = {"n": ably, "rows": []} if ably else None
    return rv


async def chk(b, t: float, rv: dict, sc: dict | None = ZERO) -> str | None:  # type: ignore[no-untyped-def]
    return await night_ready.check(b, t, view_fn=lambda _b, _n: rv, shorts_fn=lambda *_: sc)


def reserved_db() -> FakeDb:
    db = FakeDb()
    db.kv[autopub.KV_PLAN] = json.dumps({b: {"slots": {}, "used": ["2026-12-03T08:10"]} for b in FULL})
    return db


async def test_2025_one_push_all_devices_order_blog_shorts_other() -> None:
    b = make_bot()
    rv = rv_with(FULL, neighbors=5, neighbors_done=1, sns=1, ably=2, published_left=3)
    assert await chk(b, at(20, 24), rv, SC) is None and not b.router.sent  # 20:25 전에는 없음
    res = await chk(b, at(20, 25), rv, SC)
    assert res and "알림 1대" in res
    assert len(b.router.sent) == 1
    title, body, url, tag = b.router.sent[0]
    assert title == "🌙 오늘 밤 할 일 — 내일 글 다 준비됐어요"
    assert body.split("\n") == [
        "① 데런픽 5편 → 라커룸 6편 → 트로트 4편 (9시 전에 데런픽 먼저)",
        "② 쇼츠: 고정 댓글 12개 · 롱폼↔숏폼 연결 9개 · 좋아요 8개",
        "③ 그 밖 할 일 7개 (이웃·SNS·링크 요청)",  # 이웃 4(1개 함) + SNS 1 + 링크 요청 2 — 발행 줄 3 은 안 셈
    ]
    assert len(body) <= night_ready.BODY_MAX
    assert url == "/dashboard/#/todo" and tag == "night-ready"
    assert b.db.kv[night_ready.KV_SENT] == "2026-12-02"
    # 하루 한 번
    assert await chk(b, at(21, 0), rv, SC) is None and len(b.router.sent) == 1
    # 다음 날 또
    assert await chk(b, at(20, 30, d=3), rv, SC)
    assert len(b.router.sent) == 2


async def test_zero_lines_dropped_and_partial_blogs() -> None:
    b = make_bot()
    await chk(b, at(20, 25), rv_with({"hotdeal": 2, "issue": 0, "finance": 1}), {**ZERO, "rel": 3})
    title, body = b.router.sent[0][:2]
    assert title == "🌙 오늘 밤 할 일 — 내일 글 3편 준비"
    # 데런픽 0편은 빠지고 '9시 전에 데런픽 먼저' 도 없음 · 쇼츠는 0 인 종류를 뺌 · 그 밖 할 일 0 이면 줄 없음
    assert body == "① 라커룸 2편 → 트로트 1편\n② 쇼츠: 롱폼↔숏폼 연결 3개"
    # 쇼츠도 0 이면 그 줄 자체가 없음
    b2 = make_bot()
    await chk(b2, at(20, 25), rv_with(FULL), ZERO)
    assert b2.router.sent[0][1] == "① 데런픽 5편 → 라커룸 6편 → 트로트 4편 (9시 전에 데런픽 먼저)"


async def test_shorts_unreadable_line() -> None:
    b = make_bot()
    await chk(b, at(20, 25), rv_with(FULL, ably=1), None)
    assert b.router.sent[0][1].split("\n")[1:] == ["② 쇼츠 할 일 못 읽음(대시보드에서 확인)", "③ 그 밖 할 일 1개 (링크 요청)"]


async def test_zero_ready_waits_until_2100_or_sends_as_soon_as_ready() -> None:
    b = make_bot()
    empty = rv_with({"hotdeal": 0, "issue": 0, "finance": 0})
    assert await chk(b, at(20, 25), empty, SC) is None
    assert await chk(b, at(20, 45), empty, SC) is None
    assert not b.router.sent
    assert await chk(b, at(20, 50), rv_with({"hotdeal": 0, "issue": 2, "finance": 0}), SC)  # 그 사이 준비되면 바로
    assert b.router.sent[0][1].startswith("① 데런픽 2편 (9시 전에 데런픽 먼저)\n② 쇼츠:")

    b2 = make_bot()
    assert await chk(b2, at(20, 59), empty, SC) is None
    assert await chk(b2, at(21, 0), empty, SC)  # 21:00 현황
    title, body = b2.router.sent[0][:2]
    assert title == "🌙 오늘 밤 할 일 한 번에"
    assert body == "① 블로그: 아직 준비된 글 없음\n② 쇼츠: 고정 댓글 12개 · 롱폼↔숏폼 연결 9개 · 좋아요 8개"


async def test_already_reserved_day_sends_only_if_shorts_or_other() -> None:
    empty = rv_with({"hotdeal": 0, "issue": 0, "finance": 0})
    # 쇼츠 할 일이 있으면 20:25 에 바로
    b = make_bot(reserved_db())
    assert await chk(b, at(20, 25), empty, {**ZERO, "pin": 2})
    assert b.router.sent[0][:2] == ("🌙 오늘 밤 할 일 한 번에", "① 블로그: 내일 예약 다 넣음 ✓\n② 쇼츠: 고정 댓글 2개")
    # 아무것도 없으면 보내지 않고 오늘 끝 (예전 그대로)
    b2 = make_bot(reserved_db())
    assert await chk(b2, at(20, 25), empty, ZERO) is None
    assert not b2.router.sent and b2.db.kv[night_ready.KV_DAY] == "2026-12-02"
    assert night_ready.KV_SENT not in b2.db.kv
    # 쇼츠 목록을 못 읽으면 21:00 까지 기다렸다가 현황으로
    b3 = make_bot(reserved_db())
    assert await chk(b3, at(20, 25), empty, None) is None
    assert night_ready.KV_DAY not in b3.db.kv
    assert await chk(b3, at(21, 0), empty, None)
    assert b3.router.sent[0][1] == "① 블로그: 내일 예약 다 넣음 ✓\n② 쇼츠 할 일 못 읽음(대시보드에서 확인)"


async def test_zero_devices_retry_every_ten_minutes() -> None:
    b = make_bot(router=Router([0, RuntimeError("down"), 1]))
    rv = rv_with(FULL)
    assert await chk(b, at(20, 25), rv, SC) is None  # 기기 0대
    assert night_ready.KV_DAY not in b.db.kv and night_ready.KV_SENT not in b.db.kv
    assert await chk(b, at(20, 30), rv, SC) is None and len(b.router.sent) == 1  # 10분 안 — 안 해 봄
    assert await chk(b, at(20, 35), rv, SC) is None and len(b.router.sent) == 2  # 오류
    assert await chk(b, at(20, 45), rv, SC)
    assert len(b.router.sent) == 3 and b.db.kv[night_ready.KV_SENT] == "2026-12-02"


def test_long_body_falls_back_to_short_words_within_120() -> None:
    info = {"fresh": True, "ready": {"hotdeal": 16, "issue": 15, "finance": 14}, "total_ready": 45, "total_ahead": 0, "all_met": True}
    title, body = night_ready.message(info, {"pin": 120, "rel": 99, "etc": 3, "like": 48, "ask": 2}, {"이웃": 105, "SNS": 3, "링크 요청": 2})
    assert len(body) <= night_ready.BODY_MAX
    lines = body.split("\n")
    assert len(lines) == 3 and lines[1].startswith("② 쇼츠: 고정댓글 120 · 연결 99") and lines[2] == "③ 그 밖 할 일 110개"


def test_shorts_counts_kind_field_then_label_words() -> None:
    v = {"ok": True, "items": [
        {"id": "a", "todo": [{"k": "pin", "label": "첫 댓글 고정하기", "done": False}, {"k": "rel", "label": "관련 동영상 걸기", "done": True}]},
        {"id": "b", "todo": [{"k": "etc", "label": "고정댓글 달기", "done": False}, {"k": "etc", "label": "롱폼 연결", "done": False},
                             {"k": "etc", "label": "설명란 고치기", "done": False}]},
    ], "ask": [{"id": "x", "title": "보고 답하기"}], "likes": [{"id": "c1"}, {"id": "c2"}]}
    assert night_ready.shorts_counts(v) == {"pin": 2, "rel": 1, "etc": 1, "like": 2, "ask": 1}
    assert night_ready.shorts_counts({"ok": False, "items": []}) is None


async def test_default_reads_shtodo_fixed_url_and_skips_liked(monkeypatch: pytest.MonkeyPatch) -> None:
    shtodo.reset()
    seen: list[str] = []
    state = {"at": "2026-12-02T20:00:00+09:00", "items": [
        {"id": "v1", "title": "영상", "todo": [{"k": "pin", "label": "첫 댓글 고정하기", "url": "https://www.youtube.com/watch?v=v1", "done": False},
                                              {"k": "rel", "label": "관련 동영상 걸기", "url": "https://studio.youtube.com/video/v1/edit", "done": False}]}],
        "ask": [], "likes": [{"id": "c-1", "url": "https://www.youtube.com/watch?v=v1&lc=1"}, {"id": "c-2", "url": "https://www.youtube.com/watch?v=v1&lc=2"}]}

    async def fake(url: str, limit: int, accept: str) -> tuple[int, bytes, str]:
        seen.append(url)
        return 200, json.dumps(state).encode(), "application/json"

    monkeypatch.setattr(shtodo, "fetch", fake)
    try:
        b = make_bot()
        shtodo.like_done(b.db, "c-1", at(20, 0))
        assert await night_ready.check(b, at(20, 25), view_fn=lambda _b, _n: rv_with(FULL))
        assert seen == [shtodo.STATE_URL]
        assert b.router.sent[0][1].split("\n")[1] == "② 쇼츠: 고정 댓글 1개 · 롱폼↔숏폼 연결 1개 · 좋아요 1개"
    finally:
        shtodo.reset()


async def test_default_shorts_failure_is_quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    shtodo.reset()

    async def down(url: str, limit: int, accept: str) -> tuple[int, bytes, str]:
        raise OSError("down")

    monkeypatch.setattr(shtodo, "fetch", down)
    try:
        b = make_bot()
        assert await night_ready.check(b, at(20, 25), view_fn=lambda _b, _n: rv_with(FULL))
        assert b.router.sent[0][1].split("\n")[1] == "② 쇼츠 할 일 못 읽음(대시보드에서 확인)"
    finally:
        shtodo.reset()


def _got(db: FakeDb, blog: str) -> None:
    db.kv[f"{statscap.PREFIX}2026-12-02:100000-{blog}"] = json.dumps({"blog": blog})


async def test_stats_remind_skips_2130_when_night_push_went_then_2300_only_if_missing() -> None:
    b = make_bot()
    assert await chk(b, at(20, 25), rv_with(FULL), SC)
    sr = make_bot(b.db)
    assert await stats_remind.check(sr, at(21, 30)) is None
    assert await stats_remind.check(sr, at(22, 59)) is None
    assert not sr.router.sent
    _got(b.db, "issue")
    assert await stats_remind.check(sr, at(23, 0))  # 아직 안 온 블로그가 남음 — 예전 문구 그대로 한 번
    assert sr.router.sent[0][:2] == ("오늘 통계 보내기", "오늘 통계 보내기 — 아이패드 사파리 네이버 내 통계에서 책갈피 (아직: 라커룸·드라마)")
    assert await stats_remind.check(sr, at(23, 20)) is None and len(sr.router.sent) == 1
    # 23:00 에 다 왔으면 없음
    b2 = make_bot()
    assert await chk(b2, at(20, 25), rv_with(FULL), SC)
    for x in ("issue", "finance", "hotdeal"):
        _got(b2.db, x)
    sr2 = make_bot(b2.db)
    assert await stats_remind.check(sr2, at(23, 0)) is None and not sr2.router.sent


async def test_stats_remind_unchanged_when_night_push_not_delivered() -> None:
    b = make_bot(router=Router([0]))
    assert await chk(b, at(20, 25), rv_with(FULL), SC) is None  # 기기 0대 — 안 감
    sr = make_bot(b.db)
    assert await stats_remind.check(sr, at(21, 30))  # 예전대로 21:30
    assert sr.router.sent[0][0] == "오늘 통계 보내기"
