"""12/08 주인 결정: 블로그별 황금시간대 앞당기기 + 실시간 즉시·속보 글 개수 추적 & 최적 업로드 시각 세팅."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import autopub, kkumi, routine
from test_dash_autopub import FakeDb, NODE, STATIC, _tags_line, needs_node
from test_dash_routine import SLOTS, item, with_routine

KST = ZoneInfo("Asia/Seoul")


def _row(pid: int, *, blog: str = "hotdeal", group: str = "발행", title: str | None = None,
         pubnow: bool = False, hot: bool = False, fresh: float | None = None, when: dict | None = None) -> dict:
    r = {
        "id": f"{'pub' if group == '발행' else 'rsv'}:{blog}:{pid}",
        "group": group,
        "blog": blog,
        "title": title or f"글 {pid} 제목이에요",
        "done": False,
        "gate": {"ok": True},
        "paste": {
            "title": title or f"글 {pid} 제목이에요",
            "stale": False,
            "html": f"<p>글 {pid} 본문이에요.</p>" + _tags_line(["태그"], "셀럽 소식"),
            "text": f"글 {pid} 본문이에요.",
            "photos": 0,
        },
    }
    if pubnow:
        r["pubnow"] = True
    if hot:
        r["hot"] = True
    if fresh is not None:
        r["fresh"] = fresh
    if when is not None:
        r["when"] = when
    return r


def test_day_end_golden_windows_and_rating_exception() -> None:
    assert autopub.day_end("hotdeal") == (19, 30)
    assert autopub.day_end("finance") == (17, 50)
    assert autopub.day_end("issue") == (16, 50)
    assert autopub.day_end("issue", "장원영 공항패션 코트 어디 거야?") == (16, 50)
    assert autopub.day_end("issue", "드라마 시청률 자체 최고 14.3%… 최종회는?") == (22, 50)  # 주인 12/30 D5: 21:50 → 22:50
    assert autopub.day_end("issue", "새 금토극 첫 방송 몇 시 몇 부작?") == (22, 50)


def test_night_mode_schedules_inside_each_blogs_golden_window() -> None:
    now = datetime(2026, 12, 8, 20, 30, tzinfo=KST).timestamp()
    for blog, cap in (("hotdeal", (19, 30)), ("issue", (16, 50)), ("finance", (17, 50))):
        db = FakeDb()
        rows = [_row(10 + k, blog=blog, group="예약") for k in range(5)]
        slots = autopub.schedule(db, blog, rows, now, KST)
        assert len(slots) == 5
        ds = sorted(datetime.strptime(v, "%Y-%m-%dT%H:%M") for v in slots.values())
        assert all(d.date().isoformat() == "2026-12-09" for d in ds)
        assert (ds[-1].hour, ds[-1].minute) <= cap, (blog, [d.strftime("%H:%M") for d in ds])


def test_issue_rating_post_allowed_at_21h_while_fashion_rolls_to_morning() -> None:
    db = FakeDb()
    now = datetime(2026, 12, 8, 17, 10, tzinfo=KST).timestamp()
    fashion = _row(1, blog="issue", group="예약", title="장원영 겨울 코트 공항패션")
    rating = _row(2, blog="issue", group="예약", title="드라마 시청률 자체 최고, 남은 2회는?",
                  when={"at": "2026-12-08T21:10", "label": "12/8 21:10", "rule": False})
    slots = autopub.schedule(db, "issue", [fashion, rating], now, KST)
    # 17:10에 일반 패션 글은 데런픽 황금시간대(16:50) 지났으므로 내일 아침으로, 시청률 글은 21:10 유지
    assert slots["rsv:issue:1"].startswith("2026-12-09T07:") or slots["rsv:issue:1"].startswith("2026-12-09T08:")
    assert slots["rsv:issue:2"] == "2026-12-08T21:10"


def test_live_breaking_priority_and_burst_4_posts_compression() -> None:
    db = FakeDb()
    now = datetime(2026, 12, 8, 10, 10, tzinfo=KST).timestamp()
    rv = {
        "today": True,
        "slots": [{
            "items": [
                _row(1, blog="hotdeal", group="예약", title="일반 예약 글"),
                _row(2, blog="hotdeal", pubnow=True, fresh=0.98, title="일반 즉시 글"),
                _row(3, blog="hotdeal", pubnow=True, hot=True, fresh=0.95, title="[속보] 김하성 계약 확정"),
                _row(4, blog="hotdeal", pubnow=True, fresh=0.92, title="속보 노시환 포스팅"),
                _row(5, blog="hotdeal", pubnow=True, fresh=0.90, title="즉시 네 번째 글"),
            ],
        }],
    }
    ordered = autopub.ready(rv, "hotdeal")
    # 속보(3, 4) → 일반 즉시(2, 5) → 일반 예약(1)
    assert [r["id"] for r in ordered] == [
        "pub:hotdeal:3",
        "pub:hotdeal:4",
        "pub:hotdeal:2",
        "pub:hotdeal:5",
        "rsv:hotdeal:1",
    ]
    lp = autopub.live_plan(db, "hotdeal", ordered, now, KST)
    assert lp["live_n"] == 4 and lp["breaking_n"] == 2 and lp["window"] == "19:30"
    assert lp["slots"]["pub:hotdeal:3"] == ""  # 1번 속보 즉시 발행
    t2 = datetime.strptime(lp["slots"]["pub:hotdeal:4"], "%Y-%m-%dT%H:%M")
    t3 = datetime.strptime(lp["slots"]["pub:hotdeal:2"], "%Y-%m-%dT%H:%M")
    t4 = datetime.strptime(lp["slots"]["pub:hotdeal:5"], "%Y-%m-%dT%H:%M")
    # 4편 몰림 → 40~50분 촘촘 압축, 전부 19:30 안
    assert 40 <= (t2 - datetime(2026, 12, 8, 10, 10)).total_seconds() / 60 <= 50
    assert 40 <= (t3 - t2).total_seconds() / 60 <= 50
    assert 40 <= (t4 - t3).total_seconds() / 60 <= 50
    assert (t4.hour, t4.minute) <= (19, 30)


def test_routine_view_and_today_show_realtime_live_count_and_slots(settings: Settings, tmp_path: Path) -> None:
    now = datetime(2026, 12, 8, 10, 10, tzinfo=KST).timestamp()
    with_routine(tmp_path, {
        "day": "2026-12-08",
        "slots": SLOTS,
        "overflow": 0,
        "items": [
            item("pub:hotdeal:701", "s1", group="발행", blog="hotdeal", title="[속보] FA 계약 확정",
                 pubnow=True, fresh=1.00, gate={"ok": True},
                 paste={"title": "[속보] FA 계약 확정", "html": "<p>속보</p>" + _tags_line(["야구"], "KBO"), "tags": ["야구"], "cards": 0, "photos": 0}),
            item("pub:hotdeal:702", "s1", group="발행", blog="hotdeal", title="즉시 둘째 글",
                 pubnow=True, fresh=0.95, gate={"ok": True},
                 paste={"title": "즉시 둘째 글", "html": "<p>둘째</p>" + _tags_line(["야구"], "KBO"), "tags": ["야구"], "cards": 0, "photos": 0}),
            item("pub:hotdeal:703", "s1", group="발행", blog="hotdeal", title="즉시 셋째 글",
                 pubnow=True, fresh=0.90, gate={"ok": True},
                 paste={"title": "즉시 셋째 글", "html": "<p>셋째</p>" + _tags_line(["야구"], "KBO"), "tags": ["야구"], "cards": 0, "photos": 0}),
        ],
    })
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    settings.secrets.public_domain = "bot.example.com"
    bot = DealBot(settings)
    try:
        v = routine.view(bot, now)
        assert v is not None
        by_id = {i["id"]: i for s in v["slots"] for i in s["items"]}
        # 1번 속보: 지금 바로 발행 (when 없음)
        assert "when" not in by_id["pub:hotdeal:701"]
        # 2·3번 즉시 글: 실시간 40~50분 자동 세팅 + 태그 줄 스탬프
        assert by_id["pub:hotdeal:702"]["when"]["live"] is True
        assert by_id["pub:hotdeal:703"]["when"]["live"] is True
        at2 = by_id["pub:hotdeal:702"]["when"]["at"]
        at3 = by_id["pub:hotdeal:703"]["when"]["at"]
        assert kkumi.stamped(by_id["pub:hotdeal:702"]["paste"]["html"]) == at2
        assert kkumi.stamped(by_id["pub:hotdeal:703"]["paste"]["html"]) == at3
        t2, t3 = datetime.strptime(at2, "%Y-%m-%dT%H:%M"), datetime.strptime(at3, "%Y-%m-%dT%H:%M")
        assert 40 <= (t3 - t2).total_seconds() / 60 <= 55
        # 대시보드 상단 autopub 요약 줄에 실시간 즉시·속보 개수와 황금시간대 표시
        ap_line = v["autopub"]["hotdeal"]
        assert "⚡ 즉시 3편·속보 1" in ap_line and "황금 ~19:30" in ap_line, ap_line
    finally:
        bot.db.close()


@needs_node
def test_routine_js_parses_and_stays_under_budget() -> None:
    p = STATIC / "routine.js"
    # 12/11 +512 B: 할 일 탭에서 SNS·숏폼 뺌 (prune · HIDE) — test_dash_shell 예산 올림과 같은 몫
    # 12/11 오후 +768 B: 할 일 탭 숏폼·롱폼 칸 다시 + 오늘 올린 영상 목록 (pubs) — test_dash_shell 과 같은 몫
    assert p.stat().st_size <= 35584
    res = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True, timeout=20)
    assert res.returncode == 0, res.stderr


def test_checklist_stays_checked_across_pub_rsv_switch_and_pasted_flag(settings: Settings, tmp_path: Path) -> None:
    """주인 12/08: 하루치 한 번에 체크 뒤 pub:→rsv: 로 ID가 바뀌거나 Blog-Auto pasted=True 가 와도 체크리스트 체크 유지."""
    now = datetime(2026, 12, 8, 11, 0, tzinfo=KST).timestamp()
    with_routine(tmp_path, {
        "day": "2026-12-08",
        "slots": SLOTS,
        "overflow": 0,
        "items": [
            item("rsv:issue:801", "s1", group="예약", blog="issue", title="발행 뒤 ID 바뀐 글",
                 gate={"ok": True},
                 paste={"title": "발행 뒤 ID 바뀐 글", "html": "<p>글</p>" + _tags_line(["태그"], "셀럽 소식"), "tags": ["태그"], "cards": 0, "photos": 0}),
            item("rsv:hotdeal:802", "s1", group="예약", blog="hotdeal", title="Blog-Auto pasted 동기화 글",
                 pasted=True, gate={"ok": True},
                 paste={"title": "Blog-Auto pasted 동기화 글", "html": "<p>글</p>" + _tags_line(["야구"], "KBO"), "tags": ["야구"], "cards": 0, "photos": 0}),
        ],
    })
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    settings.secrets.public_domain = "bot.example.com"
    bot = DealBot(settings)
    try:
        # 801 은 pub:issue:801 로 체크됐는데 목록은 rsv:issue:801 로 바뀌어도 done=True 유지
        routine.set_done(bot.db, "2026-12-08", "pub:issue:801", True)
        v = routine.view(bot, now)
        assert v is not None
        by_id = {i["id"]: i for s in v["slots"] for i in s["items"]}
        assert by_id["rsv:issue:801"]["done"] is True
        assert by_id["rsv:hotdeal:802"]["done"] is True
        # 체크를 풀면 pub:/rsv: 둘 다 해제
        routine.set_done(bot.db, "2026-12-08", "rsv:issue:801", False)
        v2 = routine.view(bot, now)
        by_id2 = {i["id"]: i for s in v2["slots"] for i in s["items"]}
        assert by_id2["rsv:issue:801"]["done"] is False
    finally:
        bot.db.close()


def test_late_tap_first_post_always_now_and_rest_respace_inside_golden_window() -> None:
    """주인 12/09: 14:30에 늦게 책갈피를 누르면 첫 글은 무조건 지금 발행, 나머지 3편도 첫 발행 시각(14:30) 기준으로 황금시간대(19:30) 안으로 재조정."""
    db = FakeDb()
    now = datetime(2026, 12, 9, 14, 30, tzinfo=KST).timestamp()
    rows = [
        _row(1, blog="hotdeal", group="예약", when={"at": "2026-12-09T08:10", "label": "12/9 08:10", "rule": False}),
        _row(2, blog="hotdeal", group="예약", when={"at": "2026-12-09T10:40", "label": "12/9 10:40", "rule": False}),
        _row(3, blog="hotdeal", group="예약", when={"at": "2026-12-09T13:20", "label": "12/9 13:20", "rule": False}),
        _row(4, blog="hotdeal", group="예약", when={"at": "2026-12-09T16:10", "label": "12/9 16:10", "rule": False}),
    ]
    slots = autopub.schedule(db, "hotdeal", rows, now, KST, first_now=True)
    assert slots["rsv:hotdeal:1"] == ""  # 첫 글 무조건 즉시 발행
    rest = [datetime.strptime(slots[f"rsv:hotdeal:{k}"], "%Y-%m-%dT%H:%M") for k in (2, 3, 4)]
    assert rest == sorted(rest)
    assert all(d.date().isoformat() == "2026-12-09" for d in rest)
    assert (rest[0] - datetime(2026, 12, 9, 14, 30)).total_seconds() > 40 * 60
    assert all((b - a).total_seconds() > 40 * 60 for a, b in zip(rest, rest[1:]))
    assert (rest[-1].hour, rest[-1].minute) <= (19, 30), [d.strftime("%H:%M") for d in rest]


def test_very_late_tap_after_golden_window_keeps_all_posts_today_from_first_publish() -> None:
    """주인 12/09: 데런픽 황금시간대(16:50)가 지난 17:20에 늦게 눌러도 오늘 0편이면 1번 글 즉시 발행 + 나머지 3편도 오늘 22:50 안으로 자연 재조정."""
    db = FakeDb()
    now = datetime(2026, 12, 9, 17, 20, tzinfo=KST).timestamp()
    rows = [_row(10 + k, blog="issue", group="예약") for k in range(4)]
    slots = autopub.schedule(db, "issue", rows, now, KST, first_now=True)
    assert slots["rsv:issue:10"] == ""  # 첫 글 무조건 즉시 발행
    rest = [datetime.strptime(slots[f"rsv:issue:{10 + k}"], "%Y-%m-%dT%H:%M") for k in (1, 2, 3)]
    assert rest == sorted(rest)
    assert all(d.date().isoformat() == "2026-12-09" for d in rest), [d.isoformat() for d in rest]
    assert (rest[0] - datetime(2026, 12, 9, 17, 20)).total_seconds() > 40 * 60
    assert all((b - a).total_seconds() > 40 * 60 for a, b in zip(rest, rest[1:]))
    assert (rest[-1].hour, rest[-1].minute) <= (22, 50)


def test_late_tap_with_pubnow_posts_after_golden_window_keeps_second_pubnow_today() -> None:
    """주인 12/09: 17:30(데런픽 황금시간대 16:50 이후)에 즉시 글 2편+예약 1편을 눌러도 1번 즉시 · 2번 40~50분 뒤 오늘 · 3번 오늘 뒤로."""
    db = FakeDb()
    now = datetime(2026, 12, 9, 17, 30, tzinfo=KST).timestamp()
    rows = [
        _row(21, blog="issue", pubnow=True, fresh=1.00),
        _row(22, blog="issue", pubnow=True, fresh=0.95),
        _row(23, blog="issue", group="예약"),
    ]
    slots = autopub.schedule(db, "issue", rows, now, KST, first_now=True)
    assert slots["pub:issue:21"] == ""
    t2 = datetime.strptime(slots["pub:issue:22"], "%Y-%m-%dT%H:%M")
    t3 = datetime.strptime(slots["rsv:issue:23"], "%Y-%m-%dT%H:%M")
    assert t2.date().isoformat() == "2026-12-09"
    assert 40 <= (t2 - datetime(2026, 12, 9, 17, 30)).total_seconds() / 60 <= 55
    assert t3.date().isoformat() == "2026-12-09" and (t3 - t2).total_seconds() > 40 * 60


