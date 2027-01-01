"""주인 01/01 '하루치를 밤에 눌러도 드라마 글은 그날 밤에 올리자'.

하루치 모드(20시 뒤 누름 — 주인 11/25 '모두 내일')여도 데런픽 드라마·방송 글(autopub.drama_title)은
Blog-Auto 가 준 오늘 밤 칸(routine.pick_time night 21:10~22:50)이 안 지났으면 그대로, 없거나 지났으면 오늘 밤 남은 빈 자리(21:10~22:50) —
22:50 뒤 누르거나 자리가 없으면 지금처럼 내일. 그 밖 글(패션·라커룸·트로트)은 그대로 내일.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dealbot.dashboard import autopub
from test_dash_autopub import FakeDb
from test_dash_golden_live_1208 import _row

KST = ZoneInfo("Asia/Seoul")
TODAY, TMR = "2027-01-01", "2027-01-02"
DRAMA = "'모범택시3' 3회 만에 반등, 오늘 밤 4회"
DRAMA2 = "주말극 16회 결방 까닭"


def _at(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M")


def _ts(hh: int, mm: int) -> float:
    return datetime(2027, 1, 1, hh, mm, tzinfo=KST).timestamp()


def _w(at: str) -> dict:
    return {"at": at, "label": at[11:], "rule": False}


def _tomorrow_ok(slots: dict[str, str], ids: list[str], end: tuple[int, int] = (16, 50)) -> None:
    ds = sorted(_at(slots[k]) for k in ids)
    for k in ids:
        d = _at(slots[k])
        assert d.date().isoformat() == TMR and (7, 30) <= (d.hour, d.minute) <= end, (k, slots[k])
    assert (ds[0].hour, ds[0].minute) <= autopub.FIRST_BY, ds  # 내일 첫 글 07:30~08:40 그대로
    assert all(b - a > timedelta(minutes=autopub.CLASH_MIN) for a, b in zip(ds, ds[1:], strict=False)), ds


def test_2030_press_keeps_drama_2110_slot_fashion_tomorrow() -> None:
    rows = [_row(1, blog="issue", group="예약", title="장원영 겨울 코트 공항패션"),
            _row(2, blog="issue", group="예약", title=DRAMA, when=_w(f"{TODAY}T21:10")),
            _row(3, blog="issue", group="예약", title="아이브 콘서트 굿즈 줄서기")]
    slots = autopub.schedule(FakeDb(), "issue", rows, _ts(20, 30), KST)
    assert slots["rsv:issue:2"] == f"{TODAY}T21:10"
    _tomorrow_ok(slots, ["rsv:issue:1", "rsv:issue:3"])


def test_2030_press_drama_without_blogauto_slot_goes_tonight() -> None:
    rows = [_row(1, blog="issue", group="예약", title="장원영 겨울 코트 공항패션"),
            _row(2, blog="issue", group="예약", title=DRAMA)]
    slots = autopub.schedule(FakeDb(), "issue", rows, _ts(20, 30), KST)
    d = _at(slots["rsv:issue:2"])
    assert d.date().isoformat() == TODAY and (21, 10) <= (d.hour, d.minute) <= (22, 50) and d.minute in autopub.MINUTES, d
    _tomorrow_ok(slots, ["rsv:issue:1"])


def test_2220_press_keeps_2240_slot_passed_2110_goes_left_slot_or_tomorrow() -> None:
    rows = [_row(1, blog="issue", group="예약", title="장원영 겨울 코트 공항패션"),
            _row(2, blog="issue", group="예약", title=DRAMA2, when=_w(f"{TODAY}T21:10")),  # 지난 칸
            _row(3, blog="issue", group="예약", title=DRAMA, when=_w(f"{TODAY}T22:40"))]
    slots = autopub.schedule(FakeDb(), "issue", rows, _ts(22, 20), KST)
    assert slots["rsv:issue:3"] == f"{TODAY}T22:40"
    d2 = _at(slots["rsv:issue:2"])
    # 오늘 밤 남은 자리(22:40 과 40분 넘게)는 없으니 내일 — 드라마 마감 22:50 안
    assert d2.date().isoformat() == TMR and (7, 30) <= (d2.hour, d2.minute) <= (22, 50), d2
    _tomorrow_ok(slots, ["rsv:issue:1"])


def test_2200_press_passed_slot_takes_left_slot_tonight() -> None:
    rows = [_row(2, blog="issue", group="예약", title=DRAMA2, when=_w(f"{TODAY}T21:10"))]
    d = _at(autopub.schedule(FakeDb(), "issue", rows, _ts(22, 0), KST)["rsv:issue:2"])
    assert d.date().isoformat() == TODAY and (22, 20) <= (d.hour, d.minute) <= (22, 50), d


def test_2255_press_all_tomorrow() -> None:
    rows = [_row(1, blog="issue", group="예약", title="장원영 겨울 코트 공항패션"),
            _row(2, blog="issue", group="예약", title=DRAMA, when=_w(f"{TODAY}T22:50")),
            _row(3, blog="issue", group="예약", title=DRAMA2)]
    slots = autopub.schedule(FakeDb(), "issue", rows, _ts(22, 55), KST)
    assert all(v.startswith(TMR) for v in slots.values()), slots
    _tomorrow_ok(slots, ["rsv:issue:1"])


def test_blogauto_tomorrow_slot_for_drama_kept() -> None:
    rows = [_row(2, blog="issue", group="예약", title=DRAMA, when=_w(f"{TMR}T21:40"))]
    assert autopub.schedule(FakeDb(), "issue", rows, _ts(20, 30), KST)["rsv:issue:2"] == f"{TMR}T21:40"


def test_lockerroom_trot_rows_unaffected() -> None:
    """드라마 낱말이 든 라커룸·트로트 글은 오늘 밤 칸을 받아도 지금처럼 내일 (데런픽만)."""
    for blog in ("hotdeal", "finance"):
        rows = [_row(1, blog=blog, group="예약", title=DRAMA, when=_w(f"{TODAY}T21:10")),
                _row(2, blog=blog, group="예약", title=DRAMA2)]
        slots = autopub.schedule(FakeDb(), blog, rows, _ts(20, 30), KST)
        assert len(slots) == 2 and all(v.startswith(TMR) for v in slots.values()), (blog, slots)


def test_tonight_drama_is_todays_share_tomorrow_still_full_cap() -> None:
    """오늘 밤 드라마 글은 오늘 몫 — 내일 데런픽 하루 상한(DAY_MAX)은 그대로 다 씀."""
    rows = [_row(2, blog="issue", group="예약", title=DRAMA, when=_w(f"{TODAY}T21:10"))]
    rows += [_row(10 + k, blog="issue", group="예약", title=f"셀럽 소식 {k}") for k in range(autopub.DAY_MAX + 1)]
    slots = autopub.schedule(FakeDb(), "issue", rows, _ts(20, 30), KST)
    assert slots["rsv:issue:2"] == f"{TODAY}T21:10"
    tmr = [k for k, v in slots.items() if v.startswith(TMR)]
    assert len(tmr) == autopub.DAY_MAX, slots
    assert (min(_at(slots[k]) for k in tmr).hour, min(_at(slots[k]) for k in tmr).minute) <= autopub.FIRST_BY


def test_second_press_keeps_tonight_drama_and_tomorrow_first_in_morning() -> None:
    """다시 눌러도 오늘 밤 칸은 그대로, 새 글의 내일 첫 글은 07:30~08:40 (오늘 밤 글이 내일 차례를 밀지 않음)."""
    db = FakeDb()
    rows = [_row(2, blog="issue", group="예약", title=DRAMA, when=_w(f"{TODAY}T21:10"))]
    s1 = autopub.schedule(db, "issue", rows, _ts(20, 30), KST)
    assert s1["rsv:issue:2"] == f"{TODAY}T21:10"
    rows2 = rows + [_row(5, blog="issue", group="예약", title="장원영 겨울 코트 공항패션")]
    s2 = autopub.schedule(db, "issue", rows2, _ts(20, 40), KST)
    assert s2["rsv:issue:2"] == f"{TODAY}T21:10"
    _tomorrow_ok(s2, ["rsv:issue:5"])


def test_other_blog_near_slot_respected() -> None:
    """다른 블로그가 21:10 을 쓰면 20분 떨어진 자리로 (빈 자리 규칙 그대로)."""
    rows = [_row(2, blog="issue", group="예약", title=DRAMA)]
    d = _at(autopub.schedule(FakeDb(), "issue", rows, _ts(20, 30), KST, near=[f"{TODAY}T21:10"])["rsv:issue:2"])
    assert d.date().isoformat() == TODAY and d - datetime(2027, 1, 1, 21, 10) >= timedelta(minutes=autopub.NEAR_MIN), d


def test_daytime_unchanged() -> None:
    rows = [_row(2, blog="issue", group="예약", title=DRAMA, when=_w(f"{TODAY}T21:10"))]
    assert autopub.schedule(FakeDb(), "issue", rows, _ts(17, 10), KST)["rsv:issue:2"] == f"{TODAY}T21:10"
