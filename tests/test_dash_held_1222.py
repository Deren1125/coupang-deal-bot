"""주인 12/22 09:31 라커룸 #1430: 사진 엄격 검사(G15) 중인 글이 대시보드에 '붙여넣기 대기 · 오늘 할 일에서 복사'로 보였는데
'하루치 한 번에' 책갈피에는 안 나옴 → Blog-Auto 가 주는 held 칸이면 '검수 중 — 사진 확인 중 (책갈피에 아직 안 나옴)' 과
붙여넣기 단추 없음 · 블로그 머리 '붙여넣기 대기 N' 에 안 셈 · 오늘 할 일 묶음 칸(why review)은 Blog-Auto 가 쓴 진짜 상태 그대로."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from dash_helpers import blogauto_status, fixture, push_settings
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import blogauto
from test_dash_state import state, write_export

HELD = "검수 중 — 사진 확인 중 (책갈피에 아직 안 나옴)"


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _export(tmp_path: Path) -> None:
    data = fixture("export_v2.json")
    data["status"]["blogs"]["issue"]["paste"] = True
    base = data["posts"]["issue"][1]
    data["posts"]["issue"] += [
        {**base, "pid": 60, "status": "failed", "needs": [], "paste": True, "schedule": None, "title": "붙여넣기 되는 글"},
        {**base, "pid": 61, "status": "failed", "needs": [], "paste": True, "schedule": None, "title": "사진 검사 중인 글",
         "held": HELD, "popular": True, "score": 90},
    ]
    write_export(tmp_path / "blogauto.json", status=data["status"], posts=data["posts"])


def test_export_post_keeps_held_line() -> None:
    row = {"pid": 1430, "title": "구자욱 FA", "status": "failed", "paste": True, "held": HELD}
    assert blogauto._export_post(row)["held"] == HELD
    assert "held" not in blogauto._export_post({**row, "held": ""})
    assert "held" not in blogauto._export_post({**row, "held": 3})
    assert "held" not in blogauto._export_post({k: v for k, v in row.items() if k != "held"})


def test_review_stub_keeps_real_reason() -> None:
    p = blogauto._paste_stale("t", {"why": "review", "reason": HELD, "tags": [], "photos": 4})
    assert p["why"] == "review" and p["reason"] == HELD and p["html"] == "" and p["stale"] is True


async def test_held_post_shows_real_state_not_paste_waiting(bot: DealBot, settings: Settings, tmp_path: Path) -> None:
    _export(tmp_path)
    blogauto_status(settings)
    now = time.time()
    for pid in (60, 61):
        bot.router.open({"src": "blogauto", "key": f"draft:issue:{pid}", "kind": "draft_ready", "iid": f"post-issue-{pid}",  # type: ignore[union-attr]
                         "title": f"Pick #{pid}", "at": now})
    body = await state(bot)
    by = {it["iid"]: it for it in body["todo"]}
    ok, held = by["post-issue-60"], by["post-issue-61"]
    assert ok["status"].startswith("붙여넣기 대기") and ok["primary"]["goto"] == "#/todo" and "held" not in ok
    assert held["status"] == HELD and held["held"] is True
    assert held["primary"] is None or held["primary"].get("goto") != "#/todo"
    assert "붙여넣기" not in held["status"]
    issue = body["blogs"]["issue"]
    assert "post-issue-61" in issue["hide"] and "post-issue-60" in issue["hide"]
    n = int(issue["head"].split("·")[0].removeprefix("붙여넣기 대기").strip())
    assert n == len(issue["hide"]) - 1  # 검수 중 글(#61)은 '붙여넣기 대기' 수에 안 셈
