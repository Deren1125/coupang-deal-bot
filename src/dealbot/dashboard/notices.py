"""'오늘 온 알림' 작은 칸 (주인 01/01 — "대시보드에 조그만 화면을 하나 만들어서 블로그·쇼츠·퍼프덱스 분야별로 무슨 알림이 왔는지
중요한 것 위주로. 대시보드 들어가면 바로 볼 수 있게").

GET /dashboard/api/notices_today?day=YYYY-MM-DD (대시보드 로그인 아래 · 읽기만 · no-store) → view():
- 그날(앱 시간대) 기기로 간 웹 푸시(push_log — 제목·본문·분야·대시보드 주소, 14일 남김) + 그날 열리거나 푸시된 주인 알림(owner_notices)을
  분야(블로그·쇼츠·딜·퍼프덱스 — notify/area.area_of 한 곳)로 묶는다.
- 한 줄 = 시각 · 제목(머리말 뺌) · 할 일 한 줄 · 누를 곳 · 몇 번 왔는지. 같은 알림(주인 알림 iid · 푸시 태그)은 한 줄.
- 순서: 안 끝난 것 먼저 → 중요도(bad ⛔·급함 → todo 주인 할 일 → info 소식) → 늦게 온 것 먼저. 해결된 할 일은 done (흐리게·아래로).
- 쇼츠: shorts-owner 푸시 + 쇼츠 총괄 할 일 목록(dashboard/shtodo — 오늘만, 2분 기억)에서 남은 고정 댓글·관련 영상 수 한 줄.
- 퍼프덱스: 설정 notices.perpdex_url (https JSON) 이 비어 있으면 '아직 연결 전' 한 줄. 있으면 1시간에 한 번 GET
  (5초·256KB·리다이렉트 안 따라감·https 만 · 읽기만) → {"owner_notices": [{at, level: bad|warn|info, title, body, todo, url?}]}.
- day 는 오늘부터 7일 전까지만 (그 밖은 ValueError → 400).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from dealbot.notify import area as areamod

log = logging.getLogger(__name__)

KEEP_DAYS = 7
SHOW = 3  # 분야마다 먼저 보이는 줄 (나머지는 '더 보기')
ITEMS_MAX = 30
LEVELS = ("bad", "todo", "info")
LEVEL_RANK = {"bad": 0, "todo": 1, "info": 2}
INFO_TAGS = ("digest", "earn")  # 좋은 소식·정리 — 할 일 없음
PERPDEX_TTL_OK = 3600  # 1시간에 한 번
PERPDEX_TTL_FAIL = 600
PERPDEX_TIMEOUT = 5.0
PERPDEX_MAX = 256 * 1024
PERPDEX_OFF = "퍼프덱스 알림은 아직 연결 전 — 퍼프덱스 쪽 준비 중"
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_SAFE = re.compile(r"^[a-z0-9-]{1,64}$")

_pd: dict[str, Any] = {}  # {"url", "t", "ok", "rows", "hm"}
_pd_lock = asyncio.Lock()


def _s(v: Any, n: int) -> str:
    if not isinstance(v, str):
        return ""
    t = " ".join(v.split())
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def pick_day(raw: str | None, tz: ZoneInfo, now: float) -> date:
    """쿼리 day → 날짜 (없으면 오늘). 오늘부터 7일 전까지만 — 아니면 ValueError."""
    today = datetime.fromtimestamp(now, tz).date()
    if not raw:
        return today
    if not DAY_RE.match(raw):
        raise ValueError("day")
    d = date.fromisoformat(raw)
    if d > today or d < today - timedelta(days=KEEP_DAYS - 1):
        raise ValueError("day")
    return d


def _bounds(d: date, tz: ZoneInfo) -> tuple[float, float]:
    start = datetime(d.year, d.month, d.day, tzinfo=tz)
    return start.timestamp(), (start + timedelta(days=1)).timestamp()


def link(url: str) -> str:
    """알림 주소 → 대시보드 화면 안에서 누를 곳 ('#/…') · 바깥 https 는 그대로 · 그 밖은 빈 글."""
    u = str(url or "").strip()
    if u.startswith("/dashboard/go/"):
        rest = u.removeprefix("/dashboard/go/").split("?", 1)[0]
        return "#/todo" if rest == "todo" else (f"#/i/{rest}" if ID_SAFE.match(rest) else "")
    if u.startswith("/dashboard/#/"):
        return u.removeprefix("/dashboard/")
    if u.startswith("#/"):
        return u
    return _https(u)


def _https(v: Any) -> str:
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


def _sev_level(sev: str, urgent: bool) -> str:
    if sev in ("stop", "hot"):
        return "bad"
    if sev == "info":
        return "info"
    return "todo" if urgent else "info"


def _push_level(p: dict[str, Any]) -> str:
    title = areamod.strip_prefix(str(p.get("title") or "")).lstrip()
    if title.startswith(("⛔", "🚨")):
        return "bad"
    if str(p.get("tag") or "") in INFO_TAGS or p.get("type") == "digest":
        return "info"
    return "todo"


def _row(*, area: str, level: str, at: float, title: str, body: str, url: str, n: int, done: bool, key: str) -> dict[str, Any]:
    todo = areamod.todo_of(body)
    first = next((ln for ln in str(body or "").split("\n") if ln.strip() and not areamod.todo_of(ln)), "")
    return {"key": key, "area": area, "level": level, "at": at, "title": _s(areamod.strip_prefix(title), 80) or "(제목 없음)",
            "todo": _s(todo, 90), "note": _s(first, 90), "url": link(url),
            "n": n, "done": bool(done)}


def collect(store: Any, start: float, end: float) -> list[dict[str, Any]]:
    """그날의 푸시 + 주인 알림 → 한 줄씩 (같은 알림은 하나로 · 몇 번 왔는지)."""
    pushes = store.pushes_between(start, end)
    notices = [n for n in store.opened_between(start, end) if not n.quiet]
    by_key: dict[str, dict[str, Any]] = {}
    item_n: dict[str, int] = {}
    for p in pushes:
        if p.get("type") == "item":
            item_n[str(p.get("tag") or "")] = item_n.get(str(p.get("tag") or ""), 0) + 1
    # 주인 알림 — 같은 일(iid)은 한 줄, 가장 급한 줄의 글
    groups: dict[str, list[Any]] = {}
    for n in notices:
        groups.setdefault(n.iid, []).append(n)
    for iid, ns in groups.items():
        lead = min(ns, key=lambda x: (LEVEL_RANK[_sev_level(x.sev, x.urgent)], -x.opened_at))
        pushed = sum(1 for x in ns if x.pushed_at is not None and x.push_ok and start <= x.pushed_at < end)
        area = areamod.area_of(tag=iid, iid=iid, src=lead.src, kind=lead.kind)
        by_key["i:" + iid] = _row(area=area, level=_sev_level(lead.sev, any(x.urgent for x in ns)), at=max(x.opened_at for x in ns),
                                  title=lead.title or lead.short, body=lead.body, url=f"/dashboard/go/{iid}",
                                  n=max(item_n.get(iid, 0), 1 if pushed else 0), done=all(x.resolved_at is not None for x in ns),
                                  key="i:" + iid)
    for p in pushes:
        typ, tag = str(p.get("type") or ""), str(p.get("tag") or "")
        if typ == "batch" or (typ == "item" and "i:" + tag in by_key):
            continue  # 묶음 한 통은 안에 든 주인 알림 줄로 · 주인 알림이 있는 푸시는 그 줄에 셈
        key = ("i:" if typ == "item" else "p:") + tag
        area = str(p.get("area") or "") or areamod.area_of(tag=tag, iid=tag if typ == "item" else "")
        cur = by_key.get(key)
        if cur is None:
            by_key[key] = _row(area=area if area in areamod.AREAS else "deal", level=_push_level(p), at=float(p["at"]),
                               title=str(p.get("title") or ""), body=str(p.get("body") or ""), url=str(p.get("url") or ""),
                               n=1, done=False, key=key)
        else:  # 같은 태그가 또 옴 — 마지막 글로 바꾸고 셈만 더함
            fresh = _row(area=cur["area"], level=min(cur["level"], _push_level(p), key=LEVEL_RANK.__getitem__), at=float(p["at"]),
                         title=str(p.get("title") or ""), body=str(p.get("body") or ""), url=str(p.get("url") or ""),
                         n=cur["n"] + 1, done=False, key=key)
            by_key[key] = fresh
    return list(by_key.values())


def order(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda r: (r["done"], LEVEL_RANK.get(r["level"], 2), -float(r["at"])))


def _hm(at: float, tz: ZoneInfo) -> str:
    return f"{datetime.fromtimestamp(at, tz):%H:%M}"


def shorts_row(sq: dict[str, Any] | None, now: float) -> dict[str, Any] | None:
    """쇼츠 총괄 할 일 목록 → 한 줄 ('영상 올린 뒤 할 일 N개 — 고정댓글 a · 관련 영상 b'). 목록을 못 읽었거나 비었으면 None."""
    if not isinstance(sq, dict) or not sq.get("ok"):
        return None
    counts: dict[str, int] = {}
    total = 0
    for v in sq.get("items") or []:
        for t in v.get("todo") or []:
            total += 1
            if not t.get("done"):
                label = {"pin": "고정댓글", "rel": "롱폼·숏폼 연결"}.get(t.get("k"), "그 밖")
                counts[label] = counts.get(label, 0) + 1
    asks = len(sq.get("ask") or [])
    left = sum(counts.values())
    if not total and not asks:
        return None
    what = " · ".join(f"{k} {v}" for k, v in counts.items())
    if asks:
        what = (what + " · " if what else "") + f"답할 것 {asks}"
    return {"key": "sht", "area": "shorts", "level": "todo" if left or asks else "info", "at": now,
            "title": f"영상 올린 뒤 할 일 {left + asks}개" if left or asks else "영상 올린 뒤 할 일 다 끝냄 ✓",
            "todo": what if left or asks else "", "note": "", "url": "#/todo/shorts", "n": 0, "done": not (left or asks)}


# ---------------------------------------------------------------- 퍼프덱스 (읽기만)
def perpdex_url_ok(url: str) -> bool:
    try:
        p = urlsplit(url)
        port = p.port
    except ValueError:
        return False
    return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password and port in (None, 443) and len(url) <= 500


async def _get(url: str) -> tuple[int, bytes]:
    import httpx

    async with httpx.AsyncClient(timeout=PERPDEX_TIMEOUT, follow_redirects=False) as c:
        async with c.stream("GET", url, headers={"Accept": "application/json"}) as r:
            if r.status_code != 200:
                return r.status_code, b""
            body = b""
            async for chunk in r.aiter_bytes():
                body += chunk
                if len(body) > PERPDEX_MAX:
                    return 413, b""
            return 200, body


fetch = _get  # 시험이 바꿔 끼움


def _ts(v: Any, tz: ZoneInfo) -> float | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v) / (1000 if v > 1e11 else 1)
    if isinstance(v, str) and v.strip():
        try:
            d = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        return (d if d.tzinfo else d.replace(tzinfo=tz)).timestamp()
    return None


def clean_perpdex(raw: Any, tz: ZoneInfo) -> list[dict[str, Any]]:
    """{owner_notices: [...]} → 한 줄씩 (틀린 줄은 그 줄만 버림 · 200개까지). 모양이 틀리면 ValueError."""
    if not isinstance(raw, dict) or not isinstance(raw.get("owner_notices"), list):
        raise ValueError("shape")
    out = []
    for x in raw["owner_notices"][:200]:
        if not isinstance(x, dict):
            continue
        at = _ts(x.get("at"), tz)
        title = _s(x.get("title"), 80)
        if at is None or not title:
            continue
        lv = {"bad": "bad", "warn": "todo", "info": "info"}.get(str(x.get("level") or ""), "info")
        todo = _s(x.get("todo"), 90)
        if lv == "info" and todo:
            lv = "todo"
        out.append({"at": at, "level": lv, "title": title, "body": _s(x.get("body"), 200), "todo": todo, "url": _https(x.get("url"))})
    return out


async def perpdex(url: str, tz: ZoneInfo, now: float) -> dict[str, Any]:
    """{on, ok, rows, hm}. 주소가 비었거나 https 가 아니면 on False (아무 요청 없음)."""
    url = (url or "").strip()
    if not url or not perpdex_url_ok(url):
        return {"on": False, "ok": False, "rows": [], "hm": ""}
    async with _pd_lock:
        if _pd.get("url") == url and now - _pd.get("t", 0) < (PERPDEX_TTL_OK if _pd.get("ok") else PERPDEX_TTL_FAIL):
            return {"on": True, "ok": _pd["ok"], "rows": _pd["rows"], "hm": _pd["hm"]}
        try:
            st, body = await fetch(url)
            if st != 200:
                raise ValueError(f"status {st}")
            rows, ok = clean_perpdex(json.loads(body), tz), True
        except Exception as e:  # noqa: BLE001 — 퍼프덱스가 이상해도 칸은 그대로
            log.info("perpdex notices fetch failed: %s", type(e).__name__)
            rows, ok = (_pd.get("rows") if _pd.get("url") == url else None) or [], False
        _pd.update(url=url, t=now, ok=ok, rows=rows, hm=_hm(now, tz))
        return {"on": True, "ok": ok, "rows": rows, "hm": _pd["hm"]}


def reset() -> None:
    _pd.clear()


# ---------------------------------------------------------------- 화면 몸
async def view(bot: Any, day: str | None = None, now: float | None = None) -> dict[str, Any]:
    now = time.time() if now is None else now
    tz = ZoneInfo(bot.settings.app.timezone)
    d = pick_day(day, tz, now)
    today = datetime.fromtimestamp(now, tz).date()
    start, end = _bounds(d, tz)
    router = getattr(bot, "router", None)
    store = router.store if router is not None else None
    if store is None:
        from dealbot.notify.store import NotifyStore

        store = NotifyStore(bot.db)
    rows = collect(store, start, end)
    if d == today:
        try:
            from dealbot.dashboard import shtodo

            r = shorts_row(await shtodo.view(tz, now), now)
            if r is not None:
                rows.append(r)
        except Exception as e:  # noqa: BLE001 — 쇼츠 목록을 못 읽어도 칸은 그대로
            log.info("notices: shorts todo failed: %s", type(e).__name__)
    cfg = getattr(getattr(bot.settings, "notices", None), "perpdex_url", "") or ""
    pd = await perpdex(cfg, tz, now)
    for x in pd["rows"]:
        if start <= x["at"] < end:
            rows.append({"key": f"pd:{int(x['at'])}:{x['title'][:20]}", "area": "perpdex", "level": x["level"], "at": x["at"],
                         "title": x["title"], "todo": x["todo"], "note": "" if x["todo"] else x["body"][:90], "url": x["url"],
                         "n": 0, "done": False})
    areas = []
    groups = {k: order([r for r in rows if r["area"] == k])[:ITEMS_MAX] for k in areamod.AREAS}
    for k in areamod.AREAS:
        mine = groups[k]
        for r in mine:
            r["hm"] = _hm(r["at"], tz) if r["key"] != "sht" else "지금"
            r.pop("at", None)
            r.pop("area", None)
        a: dict[str, Any] = {"k": k, "label": areamod.LABELS[k], "items": mine, "show": SHOW,
                             "bad": sum(1 for r in mine if r["level"] == "bad" and not r["done"]),
                             "todo": sum(1 for r in mine if r["level"] == "todo" and not r["done"])}
        if k == "perpdex":
            a["note"] = PERPDEX_OFF if not pd["on"] else ("" if pd["ok"] else f"퍼프덱스 알림을 못 읽었어요 ({pd['hm']})")
        areas.append(a)
    return {"ok": True, "day": d.isoformat(), "today": d == today, "yday": (d - timedelta(days=1)).isoformat()
            if d > today - timedelta(days=KEEP_DAYS - 1) else "", "tday": today.isoformat(), "hm": _hm(now, tz), "areas": areas}
