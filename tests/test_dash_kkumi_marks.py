"""12/23 검수 — 새 표시(\\u2061: 큰 따옴표 소제목 · 긴 선)와 옛 판 책갈피.

1) 옛 판(꾸미기 v19 · 하루치 v14)은 긴 선 줄 '\\u2063\\u2061' 을 글로 봄 (선이 빠지고 안 보이는 문단이 남음) → 서버가 판을 보고 표시를 빼고 줌:
   하루치 한 번에 = 책갈피가 보낸 v < 15 · '본문 복사' + 꾸미기 = 주인이 지금 판을 '설치했어요' 하기 전 · 글쓰기 한 번에(접음) = 늘.
2) 지금 판 옛 길(에디터 속 길 꺼짐·에디터가 거절): 큰 따옴표 소제목을 포스트잇으로 넣을 때 표시 글자가 글 앞에 남지 않음.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from dash_helpers import get_json, session_headers
from dealbot.app import DealBot
from dealbot.dashboard import autopub, kkumi, routine, writebm
from test_dash_autopub import DAY, NODE, OK, TZ, Rng, _no_live_threads, _paste, bot  # noqa: F401 — fixture
from test_dash_kkumi import INNER, RUN, _playwright_env
from test_dash_routine import SLOTS, at, item, with_routine

M = kkumi.MARK_RICH
HEAD = '<blockquote><p style="text-align:center">' + M + '<span style="font-size:19px"><b>「100일의 거짓말」 정보</b></span></p></blockquote>'
BODY = "<p>첫 문단이에요.</p><p>\u2063" + M + "</p>" + HEAD + "<p>끝 문단이에요.</p>"
REPO = Path(__file__).resolve().parents[1]
V19 = "1bd2eaf"  # 꾸미기 v19 · 하루치 v14 의 마지막 커밋 (v20 = 3107445 바로 앞)


def _rows() -> dict:
    return {"day": DAY, "slots": SLOTS, "overflow": 0, "items": [
        item("pub:issue:13", "s1", group="발행", blog="issue", title="데런픽 발행 · 바로", paste={**_paste("글 바로", BODY), "text": "첫 문단\n" + M + "소제목"}, gate=OK)]}


def _next(b: DealBot, now: float, **form: str) -> dict:
    return autopub.act(b.db, {"k": autopub.key(b.db), "a": "next", "b": "issue", **form}, tz=TZ, now=now, rv=routine.view(b, now=now), rng=Rng(), pub={"issue": 1})["next"]


def test_plain_marks_turns_new_markers_into_what_old_builds_know() -> None:
    assert kkumi.plain_marks(BODY) == BODY.replace(M, "") and "<p>\u2063</p>" in kkumi.plain_marks(BODY)
    tags = kkumi.MARK_TAGS + kkumi.BIT0 + kkumi.BIT1
    assert kkumi.plain_marks(tags) == tags  # 끝 태그 줄은 그대로
    rv = {"slots": [{"items": [{"id": "a", "paste": {"title": "t", "html": BODY, "text": M + "x", "stale": False}}, {"id": "b"}]}], "n": 1}
    out = kkumi.plain_view(rv)
    assert M not in json.dumps(out, ensure_ascii=False) and out["slots"][0]["items"][0]["paste"]["title"] == "t" and out["n"] == 1
    assert rv["slots"][0]["items"][0]["paste"]["html"] == BODY  # 받은 값은 그대로 (하루치 한 번에가 같은 목록을 읽음)


def test_autopub_gives_old_bookmarklets_no_new_markers(bot: DealBot, tmp_path: Path) -> None:  # noqa: F811
    with_routine(tmp_path, _rows())
    t = at(bot, DAY, "10:00")
    for v in ({}, {"v": "14"}, {"v": "9"}, {"v": "x"}):
        n = _next(bot, t, **v)
        assert M not in n["html"] and M not in n["text"] and "<p>\u2063</p>" in n["html"] and "「100일의 거짓말」 정보" in n["html"], v
    for v in ("15", "16"):
        n = _next(bot, t, v=v)
        assert "<p>\u2063" + M + "</p>" in n["html"] and '">' + M + "<span" in n["html"] and M in n["text"], v
    assert autopub.RICH_V == 15 <= autopub.version()


def test_writebm_always_gives_no_new_markers(bot: DealBot, tmp_path: Path) -> None:  # noqa: F811
    with_routine(tmp_path, _rows())
    t = at(bot, DAY, "10:00")
    n = writebm.act(bot.db, {"k": writebm.key(bot.db), "a": "next", "b": "issue", "v": "1"}, tz=TZ, now=t, rv=routine.view(bot, now=t))["next"]
    assert n and M not in n["html"] + n["text"] and "<p>\u2063</p>" in n["html"]


async def test_dashboard_copy_has_new_markers_only_after_the_owner_installed_this_build(bot: DealBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    with_routine(tmp_path, _rows())
    monkeypatch.setattr(routine.time, "time", lambda: at(bot, DAY, "10:00"))

    async def paste() -> dict:
        status, v, _ = await get_json(bot, "/dashboard/api/routine", session_headers(bot))
        assert status == 200
        return next(i for s in v["slots"] for i in s["items"] if i["id"] == "pub:issue:13")["paste"]
    assert kkumi.is_new(bot.db)
    p = await paste()
    assert M not in p["html"] + p["text"] and "<p>\u2063</p>" in p["html"] and "「100일의 거짓말」 정보" in p["html"]
    bot.db.kv_set(kkumi.KV_ACK, "0123456789")  # 옛 판을 '설치했어요' 한 채
    assert M not in (await paste())["html"]
    assert kkumi.ack(bot.db, kkumi.ver(kkumi.api_on(bot.db)))
    p = await paste()
    assert "<p>\u2063" + M + "</p>" in p["html"] and M in p["text"]


# ---------------------------------------------------------------- 가짜 에디터 (진짜 크롬)
def _paste_run(code: str, pasted: str) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    out = subprocess.run([NODE, "-e", RUN, INNER, code, pasted], capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_current_build_paste_path_leaves_no_marker_in_the_postit() -> None:
    got = _paste_run(unquote(kkumi.bookmarklet()[len("javascript:"):]), BODY)
    assert got["alert"].startswith("모두 됐어요") and "구분선 1/1 · 포스트잇 1/1" in got["alert"] and "차례: 글 선 포스트잇 글" in got["alert"], got["alert"]
    assert M not in json.dumps(got["comps"], ensure_ascii=False), got["comps"]
    assert any(c.startswith("POSTIT") and c.split(" ", 1)[1].lstrip("C ").startswith("「100일의 거짓말」") for c in got["comps"]), got["comps"]


def test_previous_build_draws_the_rule_only_when_the_markers_are_taken_out() -> None:
    old = subprocess.run(["git", "-C", str(REPO), "show", V19 + ":src/dealbot/dashboard/static/kkumi.js"], capture_output=True, text=True)
    if old.returncode or "const V = 19;" not in old.stdout:
        pytest.skip("git 에 꾸미기 v19 가 없음")
    code = kkumi.minify(old.stdout, let=True)
    raw = _paste_run(code, BODY)
    assert "LINE" not in raw["comps"] and "구분선" not in raw["alert"], raw  # 옛 판: 새 표시 줄을 글로 봄 (선이 빠짐 — 이래서 서버가 뺌)
    got = _paste_run(code, kkumi.plain_marks(BODY))
    assert got["alert"].startswith("모두 됐어요") and "구분선 1/1 · 포스트잇 1/1" in got["alert"], got["alert"]
    assert got["comps"].count("LINE") == 1 and M not in json.dumps(got["comps"], ensure_ascii=False), got["comps"]
