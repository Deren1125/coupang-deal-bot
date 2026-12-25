"""대표 시안 미리보기 화면 (/dashboard/cover_preview/ · 주인 12/23 — 데런픽 드라마·연예 대표 꾸미기 세 꼴을 진짜 글 사진으로 보고 고르게).

Blog-Auto 기록 파일 posts.issue[].cover_preview (cover_style.make_preview — blogauto.py _cover_preview 로 거른 것)만 읽어
글마다 제목·문구·세 장(손글씨·둥근 라벨·굵은 글꼴)을 보여 준다. 12/25 (주인 '대표 시안 보기가 안 보여'): 기록 파일 맨 위 cover_preview 칸
(최근 7일 시안 — 발행된 글도 · 0편이면 왜 없는지 한 줄)이 있으면 그것을, 없으면(예전 Blog-Auto) 기다리는 글의 시안만. 사진은 기존 /dashboard/thumb/ 길 (blog_view/thumbs · 로그인 아래).
서버가 그린 HTML 한 장 — 스크립트 없음 (CSP script-src 'self' 그대로) · 사진을 누르면 큰 사본을 새 창으로. 고르기·바꾸기 단추 없음 (보기만).
app.js 무접촉 — 들어오는 길은 할 일 탭 한 줄 (routine.view cv → routine.js '대표 시안 보기 (n편)')."""

from __future__ import annotations

import html
import logging
from typing import Any

log = logging.getLogger(__name__)

PAGE = "/dashboard/cover_preview/"
THUMB = "/dashboard/thumb/"
HT = "text/html; charset=utf-8"
TITLE = "대표 시안 (고르기 전 미리보기)"

_CSS = (
    "body{margin:0 auto;max-width:720px;padding:12px 14px 40px}"
    ".cv{margin:0 0 18px;padding:12px;border-radius:12px;background:var(--card,#fff);border:1px solid var(--line,#e5e7eb)}"
    ".cv h2{font-size:15px;margin:0 0 4px}.cv .ph{margin:0 0 8px;font-size:14px}"
    ".cv .g{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}"
    ".cv a.t{display:block;text-decoration:none;color:inherit;font-size:12px;text-align:center}"
    ".cv .sm{font-size:12px;font-weight:400;opacity:.7}"
    ".cv a.t img{display:block;width:100%;aspect-ratio:1;object-fit:cover;border-radius:10px;background:#ddd;margin-bottom:4px}"
)


def _reader(bot: Any) -> Any:
    dash = getattr(bot, "dashboard", None)
    return getattr(getattr(dash, "ctx", None), "blogauto", None)


def _v2(bot: Any) -> dict[str, Any]:
    try:
        reader = _reader(bot)
        export = reader.read() if reader is not None else None
    except Exception as e:  # noqa: BLE001 — 화면·할 일 줄이 깨지지 않게
        log.warning("cover_preview: Blog-Auto 기록을 못 읽음: %s", type(e).__name__)
        return {}
    return getattr(export, "v2", None) or {}


def view(bot: Any) -> dict[str, Any]:
    """{rows: [{pid, title, phrase, published, sample, items: [{label, thumb, full}]}], note, always}.
    새 Blog-Auto (12/25 — 기록 파일 맨 위 cover_preview 칸): 최근 7일 시안을 발행된 글까지 · note = 한 줄(0편이면 왜 없는지) · always = 0편이어도 줄을 보임.
    예전 Blog-Auto (칸 없음): 기다리는 글의 시안만 (발행된 글 빼고) · 0편이면 줄 숨김. 못 읽으면 rows []."""
    v2 = _v2(bot)

    def items(cv: dict[str, Any]) -> list[dict[str, str]]:
        return [{"label": x["label"], "thumb": THUMB + x["thumb"], "full": THUMB + x["full"]} for x in cv["items"]]

    top = v2.get("cover_preview")
    if isinstance(top, dict):
        rows = [{"pid": p["pid"], "title": p["title"], "phrase": p["phrase"], "published": p["published"], "sample": p["sample"],
                 "items": items(p)} for p in top["posts"]]
        return {"rows": rows, "note": top.get("note") or "", "always": True}
    rows = []
    for p in (v2.get("posts") or {}).get("issue") or []:
        cv = p.get("cover_preview")
        if not cv or p.get("status") == "published":
            continue
        rows.append({"pid": p["pid"], "title": p["title"], "phrase": cv.get("phrase") or "", "published": False, "sample": False, "items": items(cv)})
    return {"rows": rows, "note": "", "always": False}


def posts(bot: Any) -> list[dict[str, Any]]:
    """미리보기가 있는 데런픽 글 (view.rows). 못 읽으면 []."""
    return view(bot)["rows"]


EMPTY = "아직 만든 시안 없음"


def link(bot: Any) -> dict[str, Any] | None:
    """할 일 탭 한 줄 {url, label: '대표 시안 보기 (n편)', n}. 12/25: 새 Blog-Auto 면 0편이어도 보임 ('대표 시안 보기 (0편 · 아직 만든 시안 없음)' —
    까닭은 화면 맨 위 한 줄) · 예전 Blog-Auto·미리보기 꺼짐이면 0편일 때 None (줄 숨김)."""
    v = view(bot)
    n = len(v["rows"])
    if not n and not v["always"]:
        return None
    return {"url": PAGE, "label": f"대표 시안 보기 ({n}편)" if n else f"대표 시안 보기 (0편 · {EMPTY})", "n": n}


def page_html(rows: list[dict[str, Any]], note: str = "") -> str:
    from dealbot.dashboard.shell import asset_url

    e = html.escape
    cards = []
    for r in rows:
        tiles = "".join(f'<a class="t" href="{e(x["full"])}" target="_blank" rel="noopener noreferrer">'
                        f'<img src="{e(x["thumb"])}" alt="{e(x["label"])}" loading="lazy">{e(x["label"])}</a>' for x in r["items"])
        sample = ' <span class="sm">(예시 문구 — 켜면 글마다 그 글에 맞는 말로 바뀌어요)</span>' if r.get("sample") else ""
        phrase = f'<p class="ph">“{e(r["phrase"])}”{sample}</p>' if r["phrase"] else ""
        pub = ' <span class="sm">· 발행된 글</span>' if r.get("published") else ""
        cards.append(f'<section class="cv"><h2>데런픽 #{int(r["pid"])} · {e(r["title"])}{pub}</h2>{phrase}<div class="g">{tiles}</div></section>')
    why = f'<p class="note why">{e(note)}</p>' if note else ""  # Blog-Auto 가 준 한 줄 (몇 편 · 오늘 만든 수 · 못 만든 까닭 — 0편이면 왜 없는지)
    body = why + ("".join(cards) or ("" if note else
                                     '<p class="empty">아직 시안이 없어요 — 드라마·연예 글에 또렷한 사진이 들어오면 하루 6편까지 만들어져요</p>'))
    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta name="format-detection" content="telephone=no"><meta name="robots" content="noindex,nofollow">'
        f"<title>{TITLE}</title>"
        f'<link rel="stylesheet" href="{asset_url("app.css")}">'
        f'<script blocking="render" src="{asset_url("theme.js")}"></script>'
        f"<style>{_CSS}</style>"
        "</head><body>"
        '<header class="hd"><a class="lnk" href="/dashboard/">← 대시보드</a></header>'
        f"<h1>{TITLE}</h1>"
        '<p class="note">세 가지 꾸미기를 그 글의 실제 대표 사진으로 그려 본 것이에요 — 진짜 대표는 아직 안 바뀌어요. 사진을 누르면 크게 보여요.</p>'
        f"{body}</body></html>"
    )


class CoverPreview:
    def __init__(self, api: Any) -> None:
        self.api = api

    async def root(self, query: dict[str, str]) -> Any:
        return 301, PAGE, None, {"Cache-Control": "no-store"}

    async def page(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        from dealbot.dashboard.service import SECURITY_HEADERS

        return 200, page_html((v := view(self.api.bot))["rows"], v["note"]), HT, {**SECURITY_HEADERS, "Cache-Control": "no-store", **self.api.renew_headers(headers)}


def register(web: Any, api: Any) -> CoverPreview:
    h = CoverPreview(api)
    web.route("/dashboard/cover_preview", h.root)
    web.route(PAGE, h.page, with_headers=True)
    return h
