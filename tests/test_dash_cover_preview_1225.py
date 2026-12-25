"""대표 시안 보기가 안 보임 (주인 12/25 '블로그 쪽에 대표 시안보기가 안보여').

원인: 시안이 기다리는 글(posts.issue[])에만 붙어 있어 글이 발행되면 같이 사라지고, 0편이면 할 일 탭 줄이 숨었음.
고침: Blog-Auto 가 기록 파일 맨 위 cover_preview {note, shown, today, day_max, skips, posts[]} (최근 7일 시안 — 발행된 글도)를 주면
그것으로 화면을 그리고, 0편이어도 할 일 탭 줄·화면에 까닭 한 줄. 칸이 없으면(예전 Blog-Auto) 예전 그대로. 네트워크 없이."""

from __future__ import annotations

from pathlib import Path

import pytest

from dash_helpers import blogauto_status, get_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import webapp
from dealbot.dashboard.blogauto import parse_v2
from test_dash_cover_preview_1223 import CV
from test_dash_state import write_export

EMPTY_NOTE = "아직 만든 시안 없음 — 드라마·연예 글이 생기면 20분 안에 만들어요 · 못 만든 글: 흐린 사진 2편"


def _top(posts: list | None = None, **kw: object) -> dict:
    return {"note": EMPTY_NOTE, "shown": 0, "today": 0, "day_max": 6, "skips": {"흐린 사진": 2}, "posts": posts or [], **kw}


def _post(pid: int = 1501, **kw: object) -> dict:
    return {"pid": pid, "title": "마지막 회 결말 이야기", "phrase": CV["phrase"], "published": True, "items": CV["items"], **kw}


def test_parse_top_level_cover_preview() -> None:
    assert parse_v2({})["cover_preview"] is None and parse_v2({"cover_preview": {"note": "x"}})["cover_preview"] is None  # 예전 기록
    got = parse_v2({"cover_preview": _top()})["cover_preview"]
    assert got == {"note": EMPTY_NOTE, "shown": 0, "today": 0, "day_max": 6, "skips": {"흐린 사진": 2}, "posts": []}  # 0편이어도 칸은 있음
    bad = _post(1502, items=[{"style": "pen", "label": "x", "thumb": "../etc/passwd.jpg", "full": "a.jpg"}])
    got = parse_v2({"cover_preview": _top([_post(), bad, _post("x"), _post(1503, sample=True, published=False)], shown=2, today=2,
                                         skips={"흐린 사진": 2, "x" * 99: "많이", 5: 1})})["cover_preview"]
    assert [p["pid"] for p in got["posts"]] == [1501, 1503] and got["skips"] == {"흐린 사진": 2}  # 이상한 이름·글 번호·수는 빠짐
    assert got["posts"][0]["published"] is True and got["posts"][0]["sample"] is False and got["posts"][1]["sample"] is True
    assert [x["style"] for x in got["posts"][0]["items"]] == ["pen", "sticker", "bold"]
    assert len(parse_v2({"cover_preview": _top([_post(2000 + i) for i in range(40)])})["cover_preview"]["posts"]) == 24


@pytest.fixture
def cbot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


async def test_link_and_page_show_even_with_zero_previews(cbot: DealBot, settings: Settings, tmp_path: Path) -> None:
    write_export(tmp_path / "blogauto.json", cover_preview=_top())
    blogauto_status(settings)
    status, body, _ = await get_json(cbot, "/dashboard/api/routine", session_headers(cbot))
    assert status == 200 and body["cv"] == {"url": "/dashboard/cover_preview/", "label": "대표 시안 보기 (0편 · 아직 만든 시안 없음)", "n": 0}
    status, page, _ = await get_json(cbot, "/dashboard/cover_preview/", session_headers(cbot))
    assert status == 200 and "아직 만든 시안 없음 — 드라마·연예 글이 생기면 20분 안에 만들어요" in page and "흐린 사진 2편" in page
    assert "<script>" not in page


async def test_published_post_previews_stay_on_page(cbot: DealBot, settings: Settings, tmp_path: Path) -> None:
    """기다리는 글(posts.issue[])에 시안 글이 하나도 없어도 (다 발행됨) 맨 위 칸의 시안이 보인다 — 예전에는 여기서 0편·줄 숨김."""
    note = "최근 7일 시안 2편 (발행된 글도 남겨요) · 오늘 만듦 2/6"
    top = _top([_post(), _post(1503, title="<b>소식</b>", sample=True, published=False)], note=note, shown=2, today=2)
    write_export(tmp_path / "blogauto.json", cover_preview=top)
    blogauto_status(settings)
    status, body, _ = await get_json(cbot, "/dashboard/api/routine", session_headers(cbot))
    assert status == 200 and body["cv"] == {"url": "/dashboard/cover_preview/", "label": "대표 시안 보기 (2편)", "n": 2}
    status, page, _ = await get_json(cbot, "/dashboard/cover_preview/", session_headers(cbot))
    assert status == 200 and "데런픽 #1501" in page and "데런픽 #1503" in page and note in page
    assert page.count("· 발행된 글</span>") == 1 and page.count("예시 문구") == 1
    assert "<b>소식" not in page and "&lt;b&gt;소식" in page
    for x in CV["items"]:
        assert page.count(f'href="/dashboard/thumb/{x["full"]}" target="_blank"') == 2 and f'src="/dashboard/thumb/{x["thumb"]}"' in page
    assert "아직 시안이 없어요" not in page


async def test_old_blogauto_without_top_cell_keeps_old_behaviour(cbot: DealBot, settings: Settings, tmp_path: Path) -> None:
    write_export(tmp_path / "blogauto.json")
    blogauto_status(settings)
    status, body, _ = await get_json(cbot, "/dashboard/api/routine", session_headers(cbot))
    assert status == 200 and "cv" not in body
    status, page, _ = await get_json(cbot, "/dashboard/cover_preview/", session_headers(cbot))
    assert status == 200 and "아직 시안이 없어요" in page


def test_routine_js_draws_link_without_slots_and_app_js_untouched() -> None:
    js = (webapp.STATIC_DIR / "routine.js").read_text(encoding="utf-8")
    assert "!ok && !ab.length && !top && !st && !sd && !cv" in js and "box.replaceChildren(...[top, st, cv," in js  # 할 일이 없어도 줄은 보임
    assert "cover_preview" not in (webapp.STATIC_DIR / "app.js").read_text(encoding="utf-8")
