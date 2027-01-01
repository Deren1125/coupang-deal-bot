"""내일 올릴 글 모두 준비 완료 저녁 앱 푸시 알림 시험 (주인 12/02 — notify/night_ready.py).
주인 01/01 '오늘 밤 할 일 한 번에' 로 넓힘: 20:25 · 0편이면 21:00 · 순서 데런픽 → 라커룸 → 트로트 (자세한 것은 test_notify_night_all_0101.py)."""
from __future__ import annotations

import json
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from dealbot.dashboard import autopub
from dealbot.notify import night_ready
from test_dash_statscap import FakeDb

TZ = ZoneInfo("Asia/Seoul")
NO_SHORTS = {"pin": 0, "rel": 0, "etc": 0, "like": 0, "ask": 0}


async def chk(b: SimpleNamespace, t: float, rv: dict, sc: dict | None = NO_SHORTS) -> str | None:
    return await night_ready.check(b, t, view_fn=lambda _b, _n: rv, shorts_fn=lambda *_: sc)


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

    # 20:25 전에는 보내지 않음 (주인 01/01 — 책갈피 20:30 바로 전)
    assert await chk(b, at(20, 24), rv_full) is None
    assert not b.router.sent

    # 20:25 전부 준비 완료 → 즉시 1통 발송
    res = await chk(b, at(20, 25), rv_full)
    assert res and "알림 1대" in res
    assert len(b.router.sent) == 1
    title, body, url, tag = b.router.sent[0]
    assert title == "🌙 오늘 밤 할 일 — 내일 글 다 준비됐어요"
    assert body == "① 데런픽 5편 → 라커룸 6편 → 트로트 4편 (9시 전에 데런픽 먼저)"
    assert url == "/dashboard/#/todo" and tag == "night-ready"

    # 같은 날 다시 돌아도 두 번 보내지 않음
    assert await chk(b, at(21, 45), rv_full) is None
    assert len(b.router.sent) == 1

    # 다음 날(12/03)에는 다시 1통 발송
    assert await chk(b, at(21, 35, d=3), rv_full)
    assert len(b.router.sent) == 2


async def test_partial_or_stale_no_longer_waits_sends_at_2025() -> None:
    """주인 01/01: 20:25 에 준비된 글이 1편 이상이면 목표가 모자라도·만드는 중 묶음이 있어도 바로 (예전 22:00 마감·21:40 기다림은 없앰)."""
    b = make_bot()
    rv_short = make_rv({"hotdeal": 5, "issue": 5, "finance": 4})
    res = await chk(b, at(20, 25), rv_short)
    assert res
    assert b.router.sent[0][0] == "🌙 오늘 밤 할 일 — 내일 글 14편 준비"
    assert "데런픽 5편 → 라커룸 5편 → 트로트 4편" in b.router.sent[0][1]

    b2 = make_bot()
    rv_stale = make_rv({"hotdeal": 6, "issue": 5, "finance": 4}, stale={"issue": 1})
    assert await chk(b2, at(20, 26), rv_stale)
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
    assert await chk(b, at(22, 10), rv_empty) is None
    assert not b.router.sent
    assert db.kv.get(night_ready.KV_DAY) == "2026-12-02"

    # 기록 파일이 오래됐으면(age_min > 45) 21:00 까지 기다렸다가 '블로그 현황 못 읽음' 으로 (주인 01/01 — 쇼츠·그 밖 할 일은 그래도 알림)
    b2 = make_bot()
    assert await chk(b2, at(20, 40), make_rv({"hotdeal": 6, "issue": 5, "finance": 4}, age_min=60)) is None
    assert await chk(b2, at(21, 0), make_rv({"hotdeal": 6, "issue": 5, "finance": 4}, age_min=60))
    assert b2.router.sent[0][1] == "① 블로그 현황 못 읽음(대시보드에서 확인)"
    # 주말 쉼이고 쇼츠·그 밖 할 일도 없으면 보내지 않고 오늘 끝
    b3 = make_bot()
    assert await chk(b3, at(21, 40), make_rv({"hotdeal": 6, "issue": 5, "finance": 4}, rests=["주말 쉼"])) is None
    assert not b3.router.sent and b3.db.kv.get(night_ready.KV_DAY) == "2026-12-02"


async def test_retries_every_ten_minutes_on_zero_device_or_error_and_stops_at_2330() -> None:
    b = make_bot(router=Router([0, RuntimeError("push down"), 1]))
    rv_full = make_rv({"hotdeal": 6, "issue": 5, "finance": 4})

    assert await chk(b, at(21, 30), rv_full) is None  # 기기 0대
    assert b.db.kv.get(night_ready.KV_DAY) is None
    assert await chk(b, at(21, 35), rv_full) is None  # 10분 안이라 스킵
    assert len(b.router.sent) == 1
    assert await chk(b, at(21, 41), rv_full) is None  # 10분 뒤 오류
    assert b.db.kv.get(night_ready.KV_DAY) is None
    assert await chk(b, at(21, 52), rv_full)  # 성공!
    assert b.db.kv.get(night_ready.KV_DAY) == "2026-12-02"
    assert len(b.router.sent) == 3

    # 23:30 이후엔 포기
    b2 = make_bot(router=Router([0]))
    assert await chk(b2, at(23, 30), rv_full) is None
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

