"""주인 12/30 D5 '데런픽 드라마·방송 글은 밤 21~23시' — 딜봇 autopub.day_end 가 Blog-Auto routine.pick_time night 칸(21:10~22:50)을 다시 당기지 않게."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from dealbot.dashboard import autopub
from test_dash_autopub import FakeDb
from test_dash_golden_live_1208 import _row

KST = ZoneInfo("Asia/Seoul")
DRAMA = [
    "드라마 시청률 자체 최고 14.3%… 최종회는?",
    "새 금토극 첫 방송 몇 시 몇 부작?",
    "'모범택시3' 3회 만에 반등",
    "'눈물의 여왕' 4회 만에 10% 돌파",
    "드라마 결말 해석, 남은 2회는?",
    "예능 출연진 공개 첫 회부터 웃음",
    "종영 앞둔 배우 소감",
    "화제성 1위 드라마 주인공",
    "드라마 역주행 넷플릭스 1위",
    "주말극 16회 결방 까닭",
    "월화극 2회차 분당 최고",
]
NOT_DRAMA = [
    "장원영 공항패션 코트 어디 거야?",
    "드라마 속 김지원 코트 브랜드",
    "드라마 속 김지원 코트 50% 할인",
    "드라마 캐스팅 확정 배우",
    "아이브 신곡 차트 역주행",
    "아이돌 앨범 역주행 판매량 50% 반등",
    "음악방송 2회 연속 1위",
    "음악 방송 3회 1위 트로피",
    "팬미팅 3회 추가 공연",
    "아이브 콘서트 2회 추가 30분 만에 매진",
    "제62회 백상 드라마 부문",
    "제 5회 시상식 레드카펫 드레스",
]


def _at(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M")


@pytest.mark.parametrize("title", DRAMA)
def test_issue_drama_titles_end_at_2250(title: str) -> None:
    assert autopub.drama_title(title)
    assert autopub.day_end("issue", title) == (22, 50)


@pytest.mark.parametrize("title", NOT_DRAMA)
def test_fashion_fandom_titles_stay_in_golden_window(title: str) -> None:
    assert not autopub.drama_title(title)
    assert autopub.day_end("issue", title) == (16, 50)


def test_other_blogs_and_no_title_unchanged() -> None:
    assert autopub.day_end("issue") == (16, 50)
    assert autopub.day_end("hotdeal", "드라마 시청률 자체 최고") == (19, 30)
    assert autopub.day_end("finance", "주말극 16회 결방") == (17, 50)
    assert autopub.day_end() == autopub.DAY_H[1] == (22, 50)


@pytest.mark.parametrize("at", ["2026-12-30T21:10", "2026-12-30T22:20", "2026-12-30T22:50"])
def test_blogauto_night_slot_kept_for_drama(at: str) -> None:
    """Blog-Auto 가 고른 22시대 칸(rule=False)을 딜봇이 그대로 둠 — 12/08 규칙(21:50)이면 22시대는 내일 아침으로 당겼음."""
    db = FakeDb()
    now = datetime(2026, 12, 30, 17, 10, tzinfo=KST).timestamp()
    fashion = _row(1, blog="issue", group="예약", title="장원영 겨울 코트 공항패션")
    drama = _row(2, blog="issue", group="예약", title="'모범택시3' 3회 만에 반등, 오늘 밤 4회",
                 when={"at": at, "label": at[11:], "rule": False})
    slots = autopub.schedule(db, "issue", [fashion, drama], now, KST)
    assert slots["rsv:issue:2"] == at
    assert slots["rsv:issue:1"].startswith("2026-12-31T0")  # 패션은 데런픽 황금시간대(16:50) 지나 내일 아침


def test_blogauto_slot_after_2250_not_kept() -> None:
    db = FakeDb()
    now = datetime(2026, 12, 30, 17, 10, tzinfo=KST).timestamp()
    drama = _row(2, blog="issue", group="예약", title="드라마 시청률 자체 최고",
                 when={"at": "2026-12-30T23:00", "label": "23:00", "rule": False})
    slots = autopub.schedule(db, "issue", [drama], now, KST)
    d = _at(slots["rsv:issue:2"])
    assert d != _at("2026-12-30T23:00")
    assert autopub.DAY_H[0] <= (d.hour, d.minute) <= (22, 50)


def test_fashion_blogauto_night_slot_still_pulled() -> None:
    db = FakeDb()
    now = datetime(2026, 12, 30, 14, 0, tzinfo=KST).timestamp()
    fashion = _row(1, blog="issue", group="예약", title="드라마 속 김지원 코트 브랜드",
                   when={"at": "2026-12-30T22:20", "label": "22:20", "rule": False})
    d = _at(autopub.schedule(db, "issue", [fashion], now, KST)["rsv:issue:1"])
    assert d != _at("2026-12-30T22:20") and (d.hour, d.minute) <= (16, 50)


def test_late_tap_drama_pubnow_publishes_now_until_2250() -> None:
    """밤 22:20 에 누른 드라마·방송 '⚡ 지금 발행' 글은 지금 발행 (12/08 규칙이면 21:50 뒤라 안 됐음). 패션 즉시 글은 그대로 안 됨."""
    now = datetime(2026, 12, 30, 22, 20, tzinfo=KST).timestamp()
    drama = _row(5, blog="issue", pubnow=True, fresh=0.99, title="주말극 16회 결방 까닭")
    lp = autopub.live_plan(FakeDb(), "issue", [drama], now, KST)
    assert lp["slots"] == {"pub:issue:5": ""}
    fashion = _row(6, blog="issue", pubnow=True, fresh=0.99, title="장원영 공항패션 코트")
    assert autopub.live_plan(FakeDb(), "issue", [fashion], now, KST)["slots"] == {}
    late = datetime(2026, 12, 30, 22, 55, tzinfo=KST).timestamp()
    assert autopub.live_plan(FakeDb(), "issue", [drama], late, KST)["slots"] == {}


def test_second_drama_pubnow_goes_into_22h_slot_same_night() -> None:
    db = FakeDb()
    now = datetime(2026, 12, 30, 21, 20, tzinfo=KST).timestamp()
    rows = [_row(7, blog="issue", pubnow=True, fresh=1.0, title="'모범택시3' 3회 만에 반등"),
            _row(8, blog="issue", pubnow=True, fresh=0.95, title="드라마 시청률 자체 최고 경신")]
    slots = autopub.schedule(db, "issue", rows, now, KST)
    assert slots["pub:issue:7"] == ""
    t2 = _at(slots["pub:issue:8"])
    assert t2.date().isoformat() == "2026-12-30" and (22, 0) <= (t2.hour, t2.minute) <= (22, 50)


def test_night_mode_rows_go_tomorrow_inside_each_end() -> None:
    """하루치 모드(20시 뒤 누름): 나머지 글은 모두 내일 16:50 안 — 드라마·방송 글만 오늘 밤 21:10~22:50 (주인 01/01 — 12/30 엔 '모두 내일')."""
    db = FakeDb()
    now = datetime(2026, 12, 30, 20, 30, tzinfo=KST).timestamp()
    rows = [_row(10 + k, blog="issue", group="예약", title=f"셀럽 소식 {k}") for k in range(3)]
    rows.append(_row(20, blog="issue", group="예약", title="'모범택시3' 3회 만에 반등"))
    slots = autopub.schedule(db, "issue", rows, now, KST)
    assert len(slots) == 4
    for k, v in slots.items():
        d = _at(v)
        if k == "rsv:issue:20":
            assert d.date().isoformat() == "2026-12-30" and (21, 10) <= (d.hour, d.minute) <= (22, 50), (k, v)
            continue
        assert d.date().isoformat() == "2026-12-31", (k, v)
        assert (d.hour, d.minute) <= (16, 50), (k, v)
