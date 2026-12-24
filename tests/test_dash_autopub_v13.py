"""하루치 한 번에 v13 · 꾸미기 v18 · 07:00 알림 태그 분리 (주인 12/08 요청).

1) 꾸미기 v18: 주소 줄을 본문에 글자로 먼저 붙이지 않고 바로 링크 카드로 만듦 (카드 밖 bare URL 제거 · 못 만들어도 주소 줄 남김 없이 건너뜀).
2) 하루치 v13: [고쳤어요 — 다시 점검하고 발행] 시 카드 빠짐만으로 '글 차례가 원고와 달라요' 무한 멈춤에 걸리지 않음 (noC 비교).
3) 즉시 발행(pubnow · 신선도 1.00 등) 글도 하루치 한 번에에 신선도순으로 맨 먼저 포함 · 여러 편이면 앞 글과 40~50분 간격 자동 예약 (20:30 알림 창 포함).
4) 대시보드 ↔ 하루치 한 번에 예약 시각 양방향 통일: 대시보드 명시 시각(when.rule=False) 유지 + autopub:plan 시각을 routine.view 에 반영.
5) ready_slot / ready_instant 알림의 고유 푸시 태그(sys-blogauto 덮어쓰기 방지) + 클릭 시 /dashboard/go/todo 직행.
"""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import autopub, kkumi, routine
from dealbot.notify import iid as iidmod
from dealbot.notify.ingest import clean_open
from dealbot.notify.router import NotifyRouter
from dealbot.notify.store import Notice
from test_dash_autopub import FakeDb, NODE, STATIC, _tags_line, needs_node
from test_dash_routine import SLOTS, item, with_routine

KST = ZoneInfo("Asia/Seoul")


def _row(pid: int, *, group: str = "발행", blog: str = "issue", pubnow: bool = False,
         fresh: float | None = None, when: dict | None = None) -> dict:
    r = {
        "id": f"{'pub' if group == '발행' else 'rsv'}:{blog}:{pid}",
        "group": group,
        "blog": blog,
        "title": f"글 {pid} 제목이에요",
        "done": False,
        "gate": {"ok": True},
        "paste": {
            "stale": False,
            "html": f"<p>글 {pid} 본문이에요.</p>" + _tags_line(["태그하나"], "셀럽 소식"),
            "text": f"글 {pid} 본문이에요.",
            "photos": 0,
        },
    }
    if pubnow:
        r["pubnow"] = True
    if fresh is not None:
        r["fresh"] = fresh
    if when is not None:
        r["when"] = when
    return r


# ---------------------------------------------------------------- 1) pubnow 포함 + 40~50분 자동 간격
def test_ready_puts_pubnow_first_by_freshness_then_scheduled() -> None:
    rv = {
        "today": True,
        "slots": [{
            "items": [
                _row(1, group="예약", when={"at": "2026-12-08T14:20", "label": "12/8 14:20", "rule": False}),
                _row(2, pubnow=True, fresh=0.88),
                _row(3, pubnow=True, fresh=1.00),
                _row(4, pubnow=True, fresh=0.94),
                _row(5, group="예약", when={"at": "2026-12-08T11:40", "label": "12/8 11:40", "rule": False}),
            ],
        }],
    }
    got = autopub.ready(rv, "issue")
    assert [r["id"] for r in got] == [
        "pub:issue:3",  # pubnow 1.00
        "pub:issue:4",  # pubnow 0.94
        "pub:issue:2",  # pubnow 0.88
        "rsv:issue:5",  # 예약 11:40
        "rsv:issue:1",  # 예약 14:20
    ]


def test_multiple_pubnow_posts_space_40_to_50_min_apart_daytime() -> None:
    db = FakeDb()
    now = datetime(2026, 12, 8, 9, 5, tzinfo=KST).timestamp()
    rows = [
        _row(101, pubnow=True, fresh=1.00),
        _row(102, pubnow=True, fresh=0.96),
        _row(103, pubnow=True, fresh=0.90),
    ]
    slots = autopub.schedule(db, "issue", rows, now, KST)
    assert slots["pub:issue:101"] == ""  # 첫 즉시 글은 바로 발행
    t1 = datetime(2026, 12, 8, 9, 5)
    t2 = datetime.strptime(slots["pub:issue:102"], "%Y-%m-%dT%H:%M")
    t3 = datetime.strptime(slots["pub:issue:103"], "%Y-%m-%dT%H:%M")
    g12 = (t2 - t1).total_seconds() / 60
    g23 = (t3 - t2).total_seconds() / 60
    assert 40 <= g12 <= 55, (t1, t2, g12)
    assert 40 <= g23 <= 55, (t2, t3, g23)
    assert t2.minute in autopub.MINUTES and t3.minute in autopub.MINUTES


def test_multiple_pubnow_posts_still_run_in_2030_evening_alert_window() -> None:
    """20:30 정시 알림 때 누르면 pubnow 글은 오늘 40~50분 간격으로 발행·예약, 일반 예약 글은 내일로."""
    db = FakeDb()
    now = datetime(2026, 12, 8, 20, 30, tzinfo=KST).timestamp()
    rows = [
        _row(201, blog="hotdeal", pubnow=True, fresh=1.00),
        _row(202, blog="hotdeal", pubnow=True, fresh=0.95),
        _row(203, blog="hotdeal", group="예약"),
    ]
    slots = autopub.schedule(db, "hotdeal", rows, now, KST)
    assert slots["pub:hotdeal:201"] == ""
    t2 = datetime.strptime(slots["pub:hotdeal:202"], "%Y-%m-%dT%H:%M")
    t3 = datetime.strptime(slots["rsv:hotdeal:203"], "%Y-%m-%dT%H:%M")
    assert t2.date().isoformat() == "2026-12-08"
    assert 40 <= (t2 - datetime(2026, 12, 8, 20, 30)).total_seconds() / 60 <= 55
    assert t3.date().isoformat() == "2026-12-09"  # 일반 예약 글은 하루치 모드(내일)


def test_pubnow_spaces_after_recent_publish_within_40_min() -> None:
    """방금 15분 전에 발행한 글이 있으면 첫 pubnow 도 40~50분 뒤로 자동 예약."""
    db = FakeDb()
    now = datetime(2026, 12, 8, 12, 15, tzinfo=KST).timestamp()
    rows = [
        _row(301, pubnow=True, fresh=1.00),
        _row(302, pubnow=True, fresh=0.92),
    ]
    slots = autopub.schedule(db, "issue", rows, now, KST, taken=["2026-12-08T12:00"])
    assert slots["pub:issue:301"] != ""
    t0 = datetime(2026, 12, 8, 12, 0)
    t1 = datetime.strptime(slots["pub:issue:301"], "%Y-%m-%dT%H:%M")
    t2 = datetime.strptime(slots["pub:issue:302"], "%Y-%m-%dT%H:%M")
    assert 40 <= (t1 - t0).total_seconds() / 60 <= 55, (t0, t1)
    assert 40 <= (t2 - t1).total_seconds() / 60 <= 55, (t1, t2)


# ---------------------------------------------------------------- 2) 대시보드 ↔ 하루치 예약 시각 양방향 통일
def test_autopub_schedule_preserves_explicit_dashboard_when_time() -> None:
    db = FakeDb()
    now = datetime(2026, 12, 8, 10, 0, tzinfo=KST).timestamp()
    rows = [
        _row(401, blog="finance", group="예약", when={"at": "2026-12-08T15:20", "label": "12/8 15:20", "rule": False}),
        _row(402, blog="finance", group="예약", when={"at": "2026-12-08T17:20", "label": "12/8 17:20", "rule": False}),
    ]
    slots = autopub.schedule(db, "finance", rows, now, KST)
    assert slots["rsv:finance:401"] == "2026-12-08T15:20"
    assert slots["rsv:finance:402"] == "2026-12-08T17:20"


def test_routine_view_overlays_live_autopub_plan_time(settings: Settings, tmp_path: Path) -> None:
    now = datetime(2026, 12, 8, 10, 0, tzinfo=KST).timestamp()
    with_routine(tmp_path, {
        "day": "2026-12-08",
        "slots": SLOTS,
        "overflow": 0,
        "items": [item(
            "rsv:issue:501", "s1", group="예약", blog="issue", title="예약 시각 통일 시험 글",
            copy=[{"label": "글 제목", "text": "예약 시각 통일 시험 글"}, {"label": "예약 시각", "text": "14:10"}],
            paste={
                "title": "예약 시각 통일 시험 글",
                "html": "<p>본문이에요.</p>" + _tags_line(["시험"], "셀럽 소식"),
                "tags": ["시험"],
                "cards": 0,
                "photos": 0,
            },
        )],
    })
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    settings.secrets.public_domain = "bot.example.com"
    bot = DealBot(settings)
    try:
        # autopub:plan 에 살아 있는 시각(16:40)이 있으면 대시보드도 16:40으로 통일
        bot.db.kv_set(autopub.KV_PLAN, json.dumps({
            "issue": {"slots": {"rsv:issue:501": "2026-12-08T16:40"}, "used": []},
        }))
        v = routine.view(bot, now)
        assert v is not None
        got = next(i for s in v["slots"] for i in s["items"] if i["id"] == "rsv:issue:501")
        assert got["when"]["at"] == "2026-12-08T16:40"
        assert got["when"]["label"] == "12/8 16:40"
        assert got["when"]["ap"] is True
        assert kkumi.stamped(got["paste"]["html"]) == "2026-12-08T16:40"
    finally:
        bot.db.close()


# ---------------------------------------------------------------- 3) 꾸미기 v18 · 하루치 v13 코드·크기 점검
@needs_node
def test_v18_kkumi_and_v13_autopub_sizes_and_recheck_tolerance() -> None:
    assert kkumi.version() == 21 and autopub.version() == 16
    assert len(kkumi.bookmarklet()) < 31000
    assert len(autopub.view(FakeDb(), "https://52-79-136-64.sslip.io")["code"]) <= autopub.LEN_MAX
    shell = (STATIC / "autopub.js").read_text(encoding="utf-8")
    assert "const noC = " in shell
    assert "lite(it, R, 1)" in shell and "lite(it, R, 0)" in shell
    assert "[class*=oglink]" in shell and ".se-caption" in shell and "tz(x).length < 8 ? l.join('')" in shell
    noc_line = next(line for line in shell.splitlines() if line.startswith("const noC = "))
    noc_chk = subprocess.run(
        [NODE, "-e", noc_line + "\nconsole.log(JSON.stringify([noC('글 선 글 카드 글')===noC('글 선 글'), noC('글 카드 글 카드 글')==='글', noC('글 포스트잇 카드 선 글')==='글 포스트잇 선 글']));"],
        capture_output=True, text=True, timeout=20,
    )
    assert noc_chk.returncode == 0 and json.loads(noc_chk.stdout) == [True, True, True], (noc_chk.stdout, noc_chk.stderr)
    for name in ("kkumi.js", "autopub.js"):
        res = subprocess.run([NODE, "--check", str(STATIC / name)], capture_output=True, text=True, timeout=20)
        assert res.returncode == 0, (name, res.stderr)


# ---------------------------------------------------------------- 4) 07:00 알림 고유 태그 + /dashboard/go/todo 직행
def test_ready_slot_and_ready_instant_have_unique_iids_and_route_to_todo() -> None:
    i07 = iidmod.iid_for("ready_slot:2026-12-08:07:00", blog="finance", src="blogauto")
    i12 = iidmod.iid_for("ready_slot:2026-12-08:12:00", blog="finance", src="blogauto")
    iinst = iidmod.iid_for("ready_instant:2026-12-08:1003", blog="issue", pid=1003, src="blogauto")
    assert i07 == "ready-slot-20261208-0700"
    assert i12 == "ready-slot-20261208-1200"
    assert iinst == "ready-instant-1003"
    assert i07 != "sys-blogauto" and i07 != i12 and iidmod.ok(i07) and iidmod.ok(iinst)

    router = NotifyRouter.__new__(NotifyRouter)
    router.badge = lambda: 11
    now = time.time()
    n_slot = Notice(
        src="blogauto", key="ready_slot:2026-12-08:07:00", kind="hot", blog="finance", iid=i07, sev="hot",
        urgent=True, quiet=False, title="지금 발행할 글 11편", body="[트로트] 장민호 전국투어",
        short="지금 발행할 글 11편", ttl_h=1.0, group="", wait_s=None, wait_n=None, delay_s=0.0,
        opened_at=now, updated_at=now, resolved_at=None, pushed_at=None, push_ok=None, push_tries=0,
        next_try=None, kakao_at=None,
    )
    payload, tag = router._payload([n_slot], now)
    assert tag == "ready-slot-20261208-0700"
    assert payload["tag"] == "ready-slot-20261208-0700"
    assert payload["url"] == "/dashboard/go/todo"

    n_inst = Notice(
        src="blogauto", key="ready_instant:2026-12-08:1003", kind="hot", blog="issue", iid=iinst, sev="hot",
        urgent=True, quiet=False, title="[속보] 지금 발행할 글", body="김하성 계약 확정",
        short="[속보] 지금 발행할 글", ttl_h=1.0, group="", wait_s=None, wait_n=None, delay_s=0.0,
        opened_at=now, updated_at=now, resolved_at=None, pushed_at=None, push_ok=None, push_tries=0,
        next_try=None, kakao_at=None,
    )
    payload2, tag2 = router._payload([n_inst], now)
    assert tag2 == "ready-instant-1003"
    assert payload2["url"] == "/dashboard/go/todo"

    cleaned = clean_open({
        "key": "ready_slot:2026-12-08:07:00", "kind": "hot", "blog": "finance",
        "iid": "sys-blogauto", "sev": "hot", "title": "지금 발행할 글 11편", "body": "[트로트] 제목",
    })
    assert cleaned is not None and cleaned["iid"] == "ready-slot-20261208-0700"


def test_daytime_press_moves_fresh_pubnow_posts_off_tomorrow_slots_to_now_1217() -> None:
    """주인 12/17 '신선도 좋은 글은 바로 발행': 어젯밤 계획에 내일 자리로 잡힌 '⚡ 지금 발행' 글도 낮에 누르면 오늘 지금부터."""
    db = FakeDb()
    db.kv_set(autopub.KV_PLAN, json.dumps({"hotdeal": {"slots": {"pub:hotdeal:201": "2026-12-18T08:20",
                                                                  "pub:hotdeal:202": "2026-12-18T09:10"}, "used": []}}))
    now = datetime(2026, 12, 17, 9, 15, tzinfo=KST).timestamp()
    rows = [_row(201, blog="hotdeal", pubnow=True, fresh=1.0), _row(202, blog="hotdeal", pubnow=True, fresh=1.0)]
    slots = autopub.schedule(db, "hotdeal", rows, now, KST, first_now=True)
    assert slots["pub:hotdeal:201"] == ""  # 바로 발행
    assert slots["pub:hotdeal:202"][:10] == "2026-12-17", slots  # 오늘 40~50분 뒤
    # 지금 발행이 아닌 예약 글의 내일 자리는 그대로
    db2 = FakeDb()
    db2.kv_set(autopub.KV_PLAN, json.dumps({"hotdeal": {"slots": {"rsv:hotdeal:301": "2026-12-18T08:20"}, "used": []}}))
    s2 = autopub.schedule(db2, "hotdeal", [_row(301, group="예약", blog="hotdeal")], now, KST)
    assert s2["rsv:hotdeal:301"] == "2026-12-18T08:20"


def test_live_posts_have_no_daily_cap_only_40_min_gaps_1217() -> None:
    """주인 12/17 '속보는 한도 둘 필요 없음': 지금 발행 글은 하루 8편을 넘어도 오늘 (40분 간격 그대로) · 보통 글은 8편."""
    db = FakeDb()
    now = datetime(2026, 12, 17, 9, 50, tzinfo=KST).timestamp()
    taken = ["2026-12-17T07:50", "2026-12-17T08:40", "2026-12-17T09:20", "2026-12-17T11:10", "2026-12-17T13:40",
             "2026-12-17T15:20", "2026-12-17T16:20", "2026-12-17T17:10"]  # 이미 8편
    rows = [_row(p, group="예약", blog="hotdeal", pubnow=True, fresh=1.0) for p in (201, 202, 203, 204)]
    s = autopub.schedule(db, "hotdeal", rows, now, KST, taken=taken)
    today = [k for k, v in s.items() if v == "" or v[:10] == "2026-12-17"]
    assert len(today) == 4, s
    ts = sorted(datetime.strptime(v, "%Y-%m-%dT%H:%M") for v in s.values() if v)
    assert all((b - a).total_seconds() >= 40 * 60 for a, b in zip(ts, ts[1:])), ts
    assert autopub.DAY_MAX == 8 and autopub.LIVE_DAY_MAX >= 99
