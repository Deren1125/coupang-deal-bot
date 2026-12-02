"""내일 올릴 글 모두 준비 완료 저녁 앱 푸시 알림 시험 (주인 12/02 — notify/night_ready.py)."""
from __future__ import annotations

import json
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from dealbot.dashboard import autopub
from dealbot.notify import night_ready
from test_dash_statscap import FakeDb

TZ = ZoneInfo("Asia/Seoul")


def at(h: int, m: int, d: int = 2) -> float:
    return datetime(2026, 12, d, h, m, tzinfo=TZ).timestamp()


class Router:
    def __init__(self, results: list[object] | None = None) -> None:
        self.sent: list[tuple[str, str, str, str]] = []
        self.results = list(results) if results is not None else None

    async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
        self.sent.append((title, body, url, tag))
        if self.results is not None:
            r = self.results.pop(0) if self.results else 1
            if isinstance(r, Exception):
                raise r
            return int(r)  # type: ignore[call-overload]
        return 1


def make_bot(db: FakeDb | None = None, router: Router | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        db=db if db is not None else FakeDb(),
        router=router if router is not None else Router(),
        settings=SimpleNamespace(app=SimpleNamespace(timezone="Asia/Seoul")),
    )


def make_rv(counts: dict[str, int], *, stale: dict[str, int] | None = None, today: bool = True, age_min: int = 5, rests: list[str] | None = None) -> dict:
    items = []
    pid = 100
    for blog, n in counts.items():
        for _ in range(n):
            pid += 1
            items.append({
                "id": f"rsv:{blog}:{pid}",
                "group": "예약",
                "blog": blog,
                "title": f"{blog} 글 {pid}",
                "done": False,
                "paste": {"html": "<p>ok</p>", "stale": False},
                "gate": {"ok": True, "codes": []},
                "direction": {"fit": True},
            })
    for blog, n in (stale or {}).items():
        for _ in range(n):
            pid += 1
            items.append({
                "id": f"rsv:{blog}:{pid}",
                "group": "예약",
                "blog": blog,
                "title": f"{blog} 만드는 중 {pid}",
                "done": False,
                "paste": {"stale": True},
                "gate": {"ok": False, "codes": ["G2B"]},
            })
    return {"today": today, "age_min": age_min, "rests": rests or [], "slots": [{"key": "s5", "items": items}]}


async def test_fires_once_immediately_when_all_three_blogs_ready_after_2000() -> None:
    b = make_bot()
    rv_full = make_rv({"hotdeal": 6, "issue": 5, "finance": 4})

    # 20:00 전에는 보내지 않음
    assert await night_ready.check(b, at(19, 59), view_fn=lambda _b, _n: rv_full) is None
    assert not b.router.sent

    # 20:05 전부 준비 완료 → 즉시 1통 발송
    res = await night_ready.check(b, at(20, 5), view_fn=lambda _b, _n: rv_full)
    assert res and "알림 1대" in res
    assert len(b.router.sent) == 1
    title, body, url, tag = b.router.sent[0]
    assert title == "내일 올릴 글 모두 준비됐어요"
    assert "라커룸 6 · 데런픽 5 · 트로트 4 (총 15편)" in body
    assert url == "/dashboard/#/todo" and tag == "night-ready"

    # 같은 날 다시 돌아도 두 번 보내지 않음
    assert await night_ready.check(b, at(21, 45), view_fn=lambda _b, _n: rv_full) is None
    assert len(b.router.sent) == 1

    # 다음 날(12/03)에는 다시 1통 발송
    assert await night_ready.check(b, at(21, 35, d=3), view_fn=lambda _b, _n: rv_full)
    assert len(b.router.sent) == 2


async def test_waits_for_missing_or_stale_until_2200_then_fires_deadline_fallback() -> None:
    b = make_bot()
    # 라커룸이 5/6으로 1편 부족
    rv_short = make_rv({"hotdeal": 5, "issue": 5, "finance": 4})
    assert await night_ready.check(b, at(21, 30), view_fn=lambda _b, _n: rv_short) is None
    assert await night_ready.check(b, at(21, 59), view_fn=lambda _b, _n: rv_short) is None
    assert not b.router.sent

    # 22:00 마감에는 준비된 14편으로 1회 안내
    res = await night_ready.check(b, at(22, 0), view_fn=lambda _b, _n: rv_short)
    assert res
    assert b.router.sent[0][0] == "내일 올릴 글 준비 완료 (총 14편)"
    assert "라커룸 5 · 데런픽 5 · 트로트 4" in b.router.sent[0][1]

    # stale 묶음이 만드는 중일 때는 21:40 전엔 기다리고, 21:40 뒤 목표 달성 시 발송
    b2 = make_bot()
    rv_stale = make_rv({"hotdeal": 6, "issue": 5, "finance": 4}, stale={"issue": 1})
    assert await night_ready.check(b2, at(21, 20), view_fn=lambda _b, _n: rv_stale) is None
    assert await night_ready.check(b2, at(21, 40), view_fn=lambda _b, _n: rv_stale)
    assert len(b2.router.sent) == 1


async def test_skips_if_already_reserved_tonight_or_stale_export_or_weekend_pause() -> None:
    # 이미 오늘 밤 내일 예약까지 끝내 ready==0, ahead>=1 인 경우 조용히 종료
    db = FakeDb()
    db.kv[autopub.KV_PLAN] = json.dumps({
        "hotdeal": {"slots": {}, "used": ["2026-12-03T08:10"]},
        "issue": {"slots": {}, "used": ["2026-12-03T08:40"]},
        "finance": {"slots": {}, "used": ["2026-12-03T09:10"]},
    })
    b = make_bot(db)
    rv_empty = make_rv({"hotdeal": 0, "issue": 0, "finance": 0})
    assert await night_ready.check(b, at(22, 10), view_fn=lambda _b, _n: rv_empty) is None
    assert not b.router.sent
    assert db.kv.get(night_ready.KV_DAY) == "2026-12-02"

    # 기록 파일이 오래됐거나(age_min > 45) 주말 쉼이면 보내지 않음
    b2 = make_bot()
    assert await night_ready.check(b2, at(21, 40), view_fn=lambda _b, _n: make_rv({"hotdeal": 6, "issue": 5, "finance": 4}, age_min=60)) is None
    assert await night_ready.check(b2, at(21, 40), view_fn=lambda _b, _n: make_rv({"hotdeal": 6, "issue": 5, "finance": 4}, rests=["주말 쉼"])) is None
    assert not b2.router.sent


async def test_retries_every_ten_minutes_on_zero_device_or_error_and_stops_at_2330() -> None:
    b = make_bot(router=Router([0, RuntimeError("push down"), 1]))
    rv_full = make_rv({"hotdeal": 6, "issue": 5, "finance": 4})

    assert await night_ready.check(b, at(21, 30), view_fn=lambda _b, _n: rv_full) is None  # 기기 0대
    assert b.db.kv.get(night_ready.KV_DAY) is None
    assert await night_ready.check(b, at(21, 35), view_fn=lambda _b, _n: rv_full) is None  # 10분 안이라 스킵
    assert len(b.router.sent) == 1
    assert await night_ready.check(b, at(21, 41), view_fn=lambda _b, _n: rv_full) is None  # 10분 뒤 오류
    assert b.db.kv.get(night_ready.KV_DAY) is None
    assert await night_ready.check(b, at(21, 52), view_fn=lambda _b, _n: rv_full)  # 성공!
    assert b.db.kv.get(night_ready.KV_DAY) == "2026-12-02"
    assert len(b.router.sent) == 3

    # 23:30 이후엔 포기
    b2 = make_bot(router=Router([0]))
    assert await night_ready.check(b2, at(23, 30), view_fn=lambda _b, _n: rv_full) is None
    assert not b2.router.sent


def test_active_targets_keeps_channel_blogs_with_blog_off() -> None:
    exp = SimpleNamespace(v2={
        "status": {
            "blogs": {
                "hotdeal": {"blog_off": True, "channel": "sports", "paused": False},
                "issue": {"blog_off": False, "channel": "", "paused": False},
                "finance": {"blog_off": False, "channel": "drama", "paused": True},
            }
        }
    })
    b = SimpleNamespace(dashboard=SimpleNamespace(state=SimpleNamespace(_export=lambda: exp)))
    got = night_ready._active_targets(b)  # noqa: SLF001
    assert got == {"hotdeal": 6, "issue": 5}

