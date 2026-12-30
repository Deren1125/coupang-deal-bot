"""영상 올린 뒤 할 일 (주인 12/30 10:28 — '할 일 탭이 말한 거랑 다르게 보인다, 링크 페이지는 좋은데 대시보드 안에서 대시보드 디자인으로 보고 싶다,
한 일은 확인되면 저절로 내려가게'). 쇼츠 총괄 6 이 만드는 목록 파일 link/state.json 을 읽어 할 일 탭 맨 위 칸(static/routine.js)에 넘긴다.

- 읽는 주소는 STATE_URL 하나로 고정 (환경 변수·쿼리로 바꿀 수 없음 — 화면은 주소를 넘기지 못한다). 딜봇은 **읽기만** (쇼츠 서버에 쓰지 않음).
- GET /dashboard/api/shorts_todo (대시보드 로그인 아래 · no-store) → view(): 시간 초과 5초 · 크기 256KB · 리다이렉트 안 따라감 ·
  짧은 기억 2분(실패는 1분 — 화면이 여러 번 불러도 쇼츠 서버는 한 번) · 모양 검증(clean) · 주소는 https 만 통과(아니면 단추 없이 글만).
- 모양 (쇼츠 총괄 6): {at, items:[{id, title, channel, login, thumb, todo:[{k:'rel'|'pin', label, url, done}]}], ask:[{id, title, note, url}]}.
  다 끝난 영상은 그 파일에서 빠진다 — 여기서는 그대로 따름 (체크를 따로 저장하지 않음).
- 썸네일: 대시보드 CSP 가 img-src 'self' 라 GET /dashboard/api/shorts_todo/thumb?id=<영상 id> 로 같은 출처 중계.
  목록에 있는 그 영상의 thumb 만 · 쇼츠 서버·유튜브 썸네일 호스트(THUMB_HOSTS)만 · 그림만 · 300KB 까지 · 기억 40장.
- 실패·빈 목록이면 {ok: false, hm} / {ok: true, items: []} — 화면이 '목록을 못 읽었어요 (시각)' / '할 일 없음' 한 줄로 조용히.
- 좋아요 누를 댓글 (쇼츠 총괄 6 12/30 — API 로 못 누르는 댓글, 주인이 유튜브에서 직접): state.json `likes: [{id, title, channel, url}]` →
  틀린 줄은 그 줄만 버림 · url 은 https 만(아니면 그 줄 버림) · 50개까지. '눌렀어요'는 대시보드 kv(KV_LIKES)에 {id: [누른 시각, 목록에서 본 시각]} —
  POST /dashboard/api/shorts_todo/like_done {id} (같은 사이트 + X-Dash-Token) · 최근 500개만 · 목록에서 빠진 id 는 30일 뒤 정리.
  할 일 수(left·'할 일 N개')에는 안 셈.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlsplit
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)

STATE_URL = "https://3-35-144-76.sslip.io/o-7b0c7fb732a4/link/state.json"  # 쇼츠 총괄 6 (12/30) — 고정, 읽기만
THUMB_HOSTS = ("3-35-144-76.sslip.io", "i.ytimg.com", "i9.ytimg.com")
TIMEOUT = 5.0
MAX_BYTES = 256 * 1024
THUMB_MAX = 300 * 1024
THUMB_KEEP = 40
TTL_OK = 120  # 2분
TTL_FAIL = 60
ITEMS_MAX = 60
TODO_MAX = 8
ASK_MAX = 20
LIKES_MAX = 50
LIKE_KEEP = 500  # '눌렀어요' 저장은 최근 500개만
LIKE_GONE_S = 30 * 86400  # 목록에서 빠진 id 의 저장은 30일 뒤 정리
KV_LIKES = "shorts_todo_like_done"
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
K_RE = re.compile(r"^[a-z_]{1,16}$")
PATH = "/dashboard/api/shorts_todo"

_cache: dict[str, Any] = {}  # {"t": 받은 시각, "v": view 몸, "thumbs": {id: 원래 주소}}
_thumbs: dict[str, tuple[bytes, str]] = {}  # 영상 id → (그림, 종류) — 넣은 순서대로 오래된 것부터 버림
_lock = asyncio.Lock()


def _s(v: Any, n: int) -> str:
    if not isinstance(v, str):
        return ""
    t = " ".join(v.split())
    return t[:n] + ("…" if len(t) > n else "")


def _https(v: Any) -> str:
    """https 주소만 (공백·따옴표·꺾쇠 없는 2000자 안) — 아니면 빈 글 (단추 없음)."""
    if not isinstance(v, str):
        return ""
    u = v.strip()
    if len(u) > 2000 or not u.startswith("https://") or any(c in u for c in " \t\r\n\"'<>\\"):
        return ""
    try:
        p = urlsplit(u)
    except ValueError:
        return ""
    return u if p.scheme == "https" and p.hostname else ""


def _thumb_ok(u: str) -> bool:
    try:
        p = urlsplit(u)
    except ValueError:
        return False
    return p.scheme == "https" and (p.hostname or "") in THUMB_HOSTS and p.port in (None, 443) and not p.username


def _at_text(at: Any, tz: ZoneInfo) -> str:
    ts: float | None = None
    if isinstance(at, (int, float)) and not isinstance(at, bool):
        ts = float(at) / (1000 if at > 1e11 else 1)
    elif isinstance(at, str) and at.strip():
        try:
            d = datetime.fromisoformat(at.strip().replace("Z", "+00:00"))
            ts = (d if d.tzinfo else d.replace(tzinfo=tz)).timestamp()
        except ValueError:
            return ""
    if ts is None:
        return ""
    try:
        d = datetime.fromtimestamp(ts, tz)
    except (OverflowError, OSError, ValueError):
        return ""
    return f"{d.month}/{d.day} {d:%H:%M}"


def clean(raw: Any, tz: ZoneInfo) -> tuple[dict[str, Any], dict[str, str]]:
    """state.json → (화면 몸, {영상 id: 썸네일 원래 주소}). 모양이 틀리면 ValueError (틀린 줄은 그 줄만 버림)."""
    if not isinstance(raw, dict) or not isinstance(raw.get("items", []), list) or not isinstance(raw.get("ask", []), list):
        raise ValueError("shape")
    items: list[dict[str, Any]] = []
    thumbs: dict[str, str] = {}
    seen: set[str] = set()
    for x in raw.get("items") or []:
        if len(items) >= ITEMS_MAX:
            break
        if not isinstance(x, dict) or not isinstance(x.get("id"), str) or not ID_RE.fullmatch(x["id"]) or x["id"] in seen:
            continue
        todo = []
        for t in x.get("todo") if isinstance(x.get("todo"), list) else []:
            if len(todo) >= TODO_MAX:
                break
            if not isinstance(t, dict):
                continue
            k = t.get("k") if isinstance(t.get("k"), str) and K_RE.fullmatch(t["k"]) else "etc"
            label = _s(t.get("label"), 30) or {"rel": "관련 영상 넣기", "pin": "고정댓글 달기"}.get(k, "할 일")
            todo.append({"k": k, "label": label, "url": _https(t.get("url")), "done": t.get("done") is True})
        if not todo:
            continue
        seen.add(x["id"])
        th = _https(x.get("thumb"))
        if th and _thumb_ok(th):
            thumbs[x["id"]] = th
        items.append({"id": x["id"], "title": _s(x.get("title"), 100), "channel": _s(x.get("channel"), 30), "login": _s(x.get("login"), 60),
                      "thumb": f"{PATH}/thumb?id={quote(x['id'], safe='')}" if x["id"] in thumbs else "", "todo": todo})
    ask = []
    for a in raw.get("ask") or []:
        if len(ask) >= ASK_MAX:
            break
        if not isinstance(a, dict) or not (_s(a.get("title"), 100) or _s(a.get("note"), 200)):
            continue
        aid = a.get("id") if isinstance(a.get("id"), str) and ID_RE.fullmatch(a["id"]) else f"ask{len(ask)}"
        ask.append({"id": aid, "title": _s(a.get("title"), 100), "note": _s(a.get("note"), 200), "url": _https(a.get("url"))})
    left = sum(1 for v in items for t in v["todo"] if not t["done"])
    return {"ok": True, "at": _at_text(raw.get("at"), tz), "items": items, "ask": ask, "left": left, "likes": _likes(raw.get("likes"))}, thumbs


def _likes(raw: Any) -> list[dict[str, str]]:
    """좋아요 누를 댓글 — 틀린 줄(id 모양·같은 id·https 아닌 url)은 그 줄만 버림 · 50개까지 (목록이 아니면 없음)."""
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for x in raw if isinstance(raw, list) else []:
        if len(out) >= LIKES_MAX:
            break
        if not isinstance(x, dict) or not isinstance(x.get("id"), str) or not ID_RE.fullmatch(x["id"]) or x["id"] in seen:
            continue
        url = _https(x.get("url"))
        if not url:
            continue
        seen.add(x["id"])
        out.append({"id": x["id"], "title": _s(x.get("title"), 100), "channel": _s(x.get("channel"), 30), "url": url})
    return out


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _like_load(db: Any) -> dict[str, list[float]]:
    try:
        d = json.loads(db.kv_get(KV_LIKES) or "{}")
    except ValueError:
        return {}
    if not isinstance(d, dict):
        return {}
    return {k: [float(v[0]), float(v[1])] for k, v in d.items()
            if isinstance(k, str) and ID_RE.fullmatch(k) and isinstance(v, list) and len(v) == 2 and _num(v[0]) and _num(v[1])}


def _like_save(db: Any, d: dict[str, list[float]]) -> None:
    keep = sorted(d.items(), key=lambda kv: kv[1][0], reverse=True)[:LIKE_KEEP]  # 최근에 누른 것부터 500개
    db.kv_set(KV_LIKES, json.dumps(dict(keep), separators=(",", ":")))


def like_done(db: Any, item_id: Any, now: float | None = None) -> bool:
    """'눌렀어요' 저장 (id 모양이 틀리면 False · 저장 안 함)."""
    if not isinstance(item_id, str) or not ID_RE.fullmatch(item_id):
        return False
    now = now or time.time()
    d = _like_load(db)
    d[item_id] = [now, now]
    _like_save(db, d)
    return True


def with_likes(db: Any, v: dict[str, Any], now: float | None = None) -> dict[str, Any]:
    """화면 몸에서 '눌렀어요' 한 줄을 뺌 (기억한 v 는 그대로 — 새 dict). 목록을 읽었을 때만 정리: 목록에 있는 id 는 본 시각을 1시간마다 새로,
    목록에서 빠진 지 30일 넘은 id 는 지움."""
    now = now or time.time()
    likes = v.get("likes") or []
    d = _like_load(db)
    if d and v.get("ok"):
        live = {x["id"] for x in likes}
        changed = False
        for k, (t, seen) in list(d.items()):
            if k in live:
                if now - seen > 3600:
                    d[k] = [t, now]
                    changed = True
            elif now - seen > LIKE_GONE_S:
                del d[k]
                changed = True
        if changed:
            _like_save(db, d)
    return {**v, "likes": [x for x in likes if x["id"] not in d]}


async def _get(url: str, limit: int, accept: str) -> tuple[int, bytes, str]:
    import httpx

    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as c:
        async with c.stream("GET", url, headers={"Accept": accept}) as r:
            if r.status_code != 200:
                return r.status_code, b"", ""
            body = b""
            async for chunk in r.aiter_bytes():
                body += chunk
                if len(body) > limit:
                    return 413, b"", ""
            return 200, body, str(r.headers.get("content-type") or "").split(";", 1)[0].strip().lower()


fetch = _get  # 시험이 바꿔 끼움 (바깥 요청 없이)


async def view(tz: ZoneInfo, now: float | None = None) -> dict[str, Any]:
    now = now or time.time()
    async with _lock:
        c = _cache.get("v")
        if c is not None and now - _cache.get("t", 0) < (TTL_OK if c.get("ok") else TTL_FAIL):
            return c
        try:
            st, body, _ = await fetch(STATE_URL, MAX_BYTES, "application/json")
            if st != 200:
                raise ValueError(f"status {st}")
            v, th = clean(json.loads(body), tz)
        except Exception as e:  # noqa: BLE001 — 쇼츠 서버가 이상해도 할 일 탭은 그대로
            log.info("shorts todo fetch failed: %s", type(e).__name__)
            v, th = {"ok": False, "hm": f"{datetime.fromtimestamp(now, tz):%H:%M}", "items": [], "ask": [], "left": 0, "likes": []}, _cache.get("thumbs", {})
        _cache.update(t=now, v=v, thumbs=th)
        return v


async def thumb(item_id: str) -> tuple[bytes, str] | None:
    """목록에 있는 영상의 썸네일만 (없거나 그림이 아니면 None)."""
    if item_id in _thumbs:
        return _thumbs[item_id]
    u = (_cache.get("thumbs") or {}).get(item_id)
    if not u or not _thumb_ok(u):
        return None
    try:
        st, body, ct = await fetch(u, THUMB_MAX, "image/jpeg,image/png,image/webp")
    except Exception as e:  # noqa: BLE001
        log.info("shorts todo thumb failed: %s", type(e).__name__)
        return None
    if st != 200 or not body or ct not in ("image/jpeg", "image/png", "image/webp"):
        return None
    _thumbs[item_id] = (body, ct)
    while len(_thumbs) > THUMB_KEEP:
        _thumbs.pop(next(iter(_thumbs)))
    return body, ct


def reset() -> None:
    _cache.clear()
    _thumbs.clear()
