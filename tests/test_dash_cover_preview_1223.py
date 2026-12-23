"""대표 시안 미리보기 (주인 12/23 — 데런픽 드라마·연예 대표 꾸미기 세 꼴을 진짜 글 사진으로 보고 고르게).

Blog-Auto 가 기록 파일 posts[].cover_preview {title, phrase, items: [{style, label, thumb, full}]} 를 주면 (사진은 blog_view/thumbs)
글 시트에 '대표 시안 (고르기 전 미리보기)' 줄 + 세 장 (누르면 크게 — 기존 /dashboard/thumb/ 길 그대로, 새 길 없음). 네트워크 없이."""

from __future__ import annotations

from pathlib import Path

import pytest

from dash_helpers import blogauto_status, fixture, get_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import webapp
from dealbot.dashboard.blogauto import parse_v2
from test_dash_state import state, write_export

CV = {"title": "대표 시안 (고르기 전 미리보기)", "phrase": "하... 이 결말 실화?",
      "items": [{"style": "pen", "label": "손글씨", "thumb": "post-issue-46-cvpen-1a2b3c4d.jpg", "full": "post-issue-46-cvpen-1a2b3c4d-f.jpg"},
                {"style": "sticker", "label": "둥근 라벨", "thumb": "post-issue-46-cvsticker-1a2b3c4d.jpg",
                 "full": "post-issue-46-cvsticker-1a2b3c4d-f.jpg"},
                {"style": "bold", "label": "굵은 글꼴", "thumb": "post-issue-46-cvbold-1a2b3c4d.jpg", "full": "post-issue-46-cvbold-1a2b3c4d-f.jpg"}]}


def _row(**kw: object) -> dict:
    row = dict(fixture("export_v2.json")["posts"]["issue"][1])
    row.update(kw)
    return row


def test_parse_keeps_three_styles_and_drops_bad_names() -> None:
    got = parse_v2({"posts": {"issue": [_row(cover_preview=CV)]}})["posts"]["issue"][0]["cover_preview"]
    assert [x["style"] for x in got["items"]] == ["pen", "sticker", "bold"] and got["phrase"] == "하... 이 결말 실화?"
    bad = {"items": [{"style": "pen", "label": "x", "thumb": "../etc/passwd.jpg", "full": "a.jpg"},
                     {"style": "neon", "label": "x", "thumb": "a.jpg", "full": "a-f.jpg"},
                     {"style": "bold", "label": "x", "thumb": "https://evil.example/a.jpg", "full": "a-f.jpg"}]}
    assert "cover_preview" not in parse_v2({"posts": {"issue": [_row(cover_preview=bad)]}})["posts"]["issue"][0]
    assert "cover_preview" not in parse_v2({"posts": {"issue": [_row()]}})["posts"]["issue"][0]  # 없는 글 = 칸 없음 (예전 기록 그대로)
    dup = {"items": [CV["items"][0], CV["items"][0]]}
    assert len(parse_v2({"posts": {"issue": [_row(cover_preview=dup)]}})["posts"]["issue"][0]["cover_preview"]["items"]) == 1


@pytest.fixture
def cbot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


async def test_post_sheet_shows_three_previews_through_thumb_route(cbot: DealBot, settings: Settings, tmp_path: Path) -> None:
    posts = fixture("export_v2.json")["posts"]
    posts["issue"][0]["cover_preview"] = CV
    write_export(tmp_path / "blogauto.json", posts=posts)
    blogauto_status(settings)
    body = await state(cbot)
    items = [x for b in body["blogs"].values() for x in b.get("waiting") or []] + list(body.get("todo") or [])
    it = next(x for x in items if x["iid"] == "post-issue-46")
    cv = it["detail"]["cv"]
    assert cv["t"].startswith("대표 시안 (고르기 전 미리보기)") and "이 결말 실화?" in cv["t"]
    assert [x["thumb"] for x in cv["items"]] == [f"/dashboard/thumb/{x['thumb']}" for x in CV["items"]]
    assert [x["full"] for x in cv["items"]] == [f"/dashboard/thumb/{x['full']}" for x in CV["items"]]
    assert [x["why"] for x in cv["items"]] == ["대표 시안 · 손글씨", "대표 시안 · 둥근 라벨", "대표 시안 · 굵은 글꼴"]
    other = next(x for x in items if x["iid"] == "post-issue-48")
    assert "cv" not in other["detail"]  # 미리보기가 없는 글은 칸 없음
    # 사진은 기존 /dashboard/thumb/ 길 (blog_view/thumbs · 로그인 아래) — 새 길 없음
    d = Path(settings.data_dir) / "blog_view" / "thumbs"
    d.mkdir(parents=True, exist_ok=True)
    (d / CV["items"][0]["full"]).write_bytes(b"\xff\xd8\xff\xe0jpeg")
    status, raw, _ = await get_json(cbot, "/dashboard/thumb/" + CV["items"][0]["full"], session_headers(cbot))
    assert status == 200 and raw.startswith(b"\xff\xd8")
    status, _, _ = await get_json(cbot, "/dashboard/thumb/" + CV["items"][0]["full"], {})
    assert status in (302, 401, 403)  # 로그인 없이는 안 보임
    assert "cv" not in (webapp.STATIC_DIR / "app.js").read_text(encoding="utf-8").split("d.note")[1][:200]  # app.js 무접촉 (12/23 코디)


async def test_cover_preview_page_and_routine_link(cbot: DealBot, settings: Settings, tmp_path: Path) -> None:
    """/dashboard/cover_preview/ — 로그인 아래 HTML 한 장 (스크립트 없음) · 할 일 탭 '대표 시안 보기 (n편)' 한 줄 (routine.js)."""
    write_export(tmp_path / "blogauto.json")
    blogauto_status(settings)
    status, body, _ = await get_json(cbot, "/dashboard/api/routine", session_headers(cbot))
    assert status == 200 and "cv" not in body  # 미리보기 글이 없으면 줄 숨김
    status, page, _ = await get_json(cbot, "/dashboard/cover_preview/", session_headers(cbot))
    assert status == 200 and "아직 시안이 없어요" in page
    posts = fixture("export_v2.json")["posts"]
    posts["issue"][0]["cover_preview"] = dict(CV, phrase="<b>하... 이 결말</b>")
    write_export(tmp_path / "blogauto.json", posts=posts)
    status, body, _ = await get_json(cbot, "/dashboard/api/routine", session_headers(cbot))
    assert status == 200 and body["cv"] == {"url": "/dashboard/cover_preview/", "label": "대표 시안 보기 (1편)", "n": 1}
    status, page, head = await get_json(cbot, "/dashboard/cover_preview/", session_headers(cbot))
    assert status == 200 and "대표 시안 (고르기 전 미리보기)" in page and "데런픽 #46" in page
    for x in CV["items"]:
        assert f'href="/dashboard/thumb/{x["full"]}" target="_blank"' in page and f'src="/dashboard/thumb/{x["thumb"]}"' in page
    assert "손글씨" in page and "둥근 라벨" in page and "굵은 글꼴" in page
    assert "<b>하" not in page and "&lt;b&gt;" in page  # 글자는 이스케이프
    assert "<script>" not in page and "script-src 'self'" in head.get("Content-Security-Policy", "")  # 페이지 안 스크립트 없음
    status, _, _ = await get_json(cbot, "/dashboard/cover_preview/", {})
    assert status in (302, 303, 401)  # 로그인 없이는 안 보임 (로그인 화면으로)
    status, _, head = await get_json(cbot, "/dashboard/cover_preview", session_headers(cbot))
    assert status == 301
    js = (webapp.STATIC_DIR / "routine.js").read_text(encoding="utf-8")
    assert "data.cv.url" in js and "data.cv.label" in js
