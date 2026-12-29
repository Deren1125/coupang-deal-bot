"""올리기 할 일 — 쇼츠 서버가 정한 영상 올리기 일정 (주인 11/08: "룩북, 숏폼, 롱폼, 설명글 모두 대시보드에 알아보기 쉽게,
간소화해서, 영상 업로드 일정 최적으로 세팅해서, to do list 처럼 — 합쳐진 대시보드에").

- 데이터: 쇼츠 서버 upload_tasks.json (일정은 쇼츠 총괄이 정함 · 코딩 4 가 만듦). 딜봇은 **읽기만** — 10분마다(scheduler.dashboard_loop → tick)
  타임아웃 5초 · 크기 512KB 까지 · 실패하면 지난 목록 그대로 두고 '쇼츠 서버 응답 없음' 한 줄. 쇼츠 서버에 쓰는 일은 없음.
- 항목 필드 (코딩 4 이름): id · when(ISO 시각) · platform · platform_label · what(롱폼/쇼츠 A~D/룩북 릴스) · file_url(https) · title · description ·
  tags · order · gate_ok(false = 감독 검수 전 — '검수 대기 · 아직 올리지 마세요' 회색, '영상 보기'만(미리 보기) · 체크 없음, 할 일 수에 안 셈) · note.
  맨 위는 목록 그대로 또는 {"items"|"tasks": [...]} 둘 다 받음. id 가 없으면 when·platform·what·title 로 만든 짧은 해시 (체크가 붙도록).
- 체크(올렸어요): 봇 DB kv "uploads_done" = id 목록 (JSON). 바꾸는 일은 대시보드 일 uploads.done {id, done} 하나뿐 (actions.py).
- 화면: GET /dashboard/api/uploads → view() (SNS 탭 '올리기' 칸을 열 때만 · 그리기는 static/shorts.js).
  묶음: 오늘 · 내일 · 이번 주(7일 안) · 나중 · 지난 것(맨 아래 접힘). 할 일 탭 '지금 할 일' 에는 todo_item() 한 줄 '쇼츠 올리기 N' (오늘·밀린 것).
- 룩북 릴스는 기존 '룩북 릴스' 칸과 같은 편(id 같음)이면 여기서는 그 칸으로 가는 줄만 (lb: true) — 할 일 수에 두 번 세지 않음.
- 주소는 환경 변수 DEALBOT_UPLOAD_TASKS_URL (없으면 아래 기본값). 화면에는 주소가 오지 않음 (file_url 만).
- 유튜브 받기 계정 카드 (주인 11/14 점검 14): yt_alive.json 은 따로 작은 kv 'uploads:yt' 에 (일정 캐시를 5분마다 다시 쓰지 않게).
  30분마다 읽고, 쇼츠 서버가 갱신하는 08:50~09:30 KST 에만 5분마다. ok → login 으로 바뀌면 앱 알림 한 통(tag yt-alive, 하루 한 번까지 —
  텔레그램 없음). 다시 로그인은 언제나 주인이 누르는 단추 — 서버는 로그인하지 않는다.
  값이 36시간 넘게 묵었거나 읽기가 계속 실패하면 옛 'ok' 대신 '쇼츠 서버 확인이 n일째 안 옴'(other).
  주소는 DEALBOT_YT_ALIVE_URL · DEALBOT_YT_BASE 로 바꿀 수 있음 (https 만, 없으면 기본값).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)

DEFAULT_URL = "https://3-35-144-76.sslip.io/o-7b0c7fb732a4/upload_tasks.json"
URL_ENV = "DEALBOT_UPLOAD_TASKS_URL"
YT_URL = "https://3-35-144-76.sslip.io/o-7b0c7fb732a4/sub/yt_alive.json"  # 유튜브 받기 계정 살아 있나 (11/14 쇼츠 총괄) — 같은 쇼츠 서버, 읽기만
YT_BASE = "https://3-35-144-76.sslip.io"  # 다시 로그인 주소 = 이 주소 + yt_alive.json 의 login_page (기본 /ytlogin.html) — '다시 로그인' 단추 — 주인이 누를 때만 새 탭 (자동으로 열지 않음)
YT_URL_ENV = "DEALBOT_YT_ALIVE_URL"
YT_BASE_ENV = "DEALBOT_YT_BASE"
YT_KINDS = ("ok", "login", "runtime", "other")
YT_EVERY = 1800  # 평소 30분마다 (주인 11/14 점검 14)
YT_EVERY_FAST = 300  # 쇼츠 서버가 갱신하는 아침 창(08:50~09:30)엔 5분마다
YT_FAST = ((8, 50), (9, 30))
YT_KEY = "uploads:yt"  # {"yt", "tried", "ok_at", "fails", "alert_day", "alerted", "want"} — 일정 캐시(uploads:cache)와 따로
YT_STALE = 36 * 3600  # 이보다 묵은 값은 'ok' 로 보이지 않음
YT_FAILS_STALE = 12  # 읽기가 이만큼 잇달아 실패하면 (30분마다 ≈ 6시간) 확인 안 됨으로
YT_PUSH_TAG = "yt-alive"
YT_PUSH_URL = "/dashboard/#/sns/shorts"
ALERTS_KEY = "uploads:alerts"  # {"seeded", "seen": {fp: ts}, "pending": {fp: {...}}} — 주인 손일 푸시 상태 (일정 캐시와 따로)
OWNER_PUSH_TAG = "shorts-owner"
OWNER_PUSH_URL = "/dashboard/#/sns/shorts"
OWNER_PENDING_TTL = 24 * 3600  # 24시간 지난 미전송 알림은 버림
SEEN_MAX = 600  # 항목 상한(ITEMS_MAX)보다 넉넉히 — 살아 있는 알림 지문이 잘려 다시 울리지 않게
VID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
STATUSES = ("대기", "보냄", "공개", "실패", "완료", "보류", "대체됨")
CLAIMS = ("확인 필요", "없음", "있음")
CACHE_KEY = "uploads:cache"
DONE_KEY = "uploads_done"
DONE_MAX = 500
EVERY = 600  # 10분
TIMEOUT = 5.0
MAX_BYTES = 4 * 1024 * 1024  # 12/29 — 항목 243개+·설명 5000자(한글은 \uXXXX 로 오면 6바이트) 를 받을 만큼
ITEMS_MAX = 400  # 12/29 — 넘으면 열린 것·최근 것 먼저 남김 (_keep_rows)
OPEN_STATUSES = ("", "대기", "실패")
PAST_DAYS = 7  # 지난 것은 일주일만 보여 줌
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
TODO_IID = "uploads"

PLATFORMS = {"youtube_long": "유튜브 (롱폼)", "youtube_shorts": "유튜브 쇼츠", "instagram_reels": "인스타 릴스", "youtube": "유튜브", "yt": "유튜브", "instagram": "인스타", "ig": "인스타", "reels": "인스타",
             "naver_clip": "네이버 클립", "clip": "네이버 클립", "naverclip": "네이버 클립", "tiktok": "틱톡", "threads": "스레드", "todo": "확인·결정"}
WEEK = "월화수목금토일"


def url() -> str:
    u = (os.environ.get(URL_ENV) or "").strip()
    return u if u.startswith("https://") else DEFAULT_URL


def _https_env(name: str, default: str) -> str:
    u = (os.environ.get(name) or "").strip()
    return u.rstrip("/") if u.startswith("https://") else default


def yt_url() -> str:
    """yt_alive.json 주소 (DEALBOT_UPLOAD_TASKS_URL 처럼 환경 변수로 바꿀 수 있음 — 주인 11/14 점검 14)."""
    return _https_env(YT_URL_ENV, YT_URL)


def yt_base() -> str:
    return _https_env(YT_BASE_ENV, YT_BASE)


def _s(v: Any, n: int) -> str:
    return v.strip()[:n] if isinstance(v, str) else ""


def _https(v: Any, n: int = 1000) -> str:
    u = _s(v, n)
    return u if u.startswith("https://") else ""


def _when(v: Any, tz: ZoneInfo) -> float | None:
    if not isinstance(v, str) or not v.strip():
        return None
    try:
        d = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=tz)).timestamp()


def _tags(v: Any) -> list[str]:
    if isinstance(v, str):
        v = re.split(r"[\s,]+", v)
    if not isinstance(v, list):
        return []
    out = []
    for t in v[:30]:
        t = _s(t, 40).lstrip("#")
        if t and t not in out:
            out.append(t)
    return out


def clean(raw: Any, tz: ZoneInfo, now: float | None = None) -> list[dict[str, Any]]:
    """받은 JSON → 고른 항목 목록 (모르는 필드는 버림 · 주소는 https 만 · id 겹치면 먼저 온 것만 · ITEMS_MAX 넘으면 _keep_rows)."""
    rows = raw.get("items", raw.get("tasks")) if isinstance(raw, dict) else raw
    if not isinstance(rows, list):
        raise ValueError("no list")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in rows:
        if not isinstance(r, dict):
            continue
        when = _when(r.get("when"), tz)
        plat = _s(r.get("platform"), 30)
        what, title = _s(r.get("what"), 40), _s(r.get("title"), 200)
        rid = r.get("id")
        if not (isinstance(rid, str) and ID_RE.match(rid)):
            rid = "h" + hashlib.sha256(f"{r.get('when')}|{plat}|{what}|{title}".encode()).hexdigest()[:12]
        if rid in seen:
            continue
        seen.add(rid)
        order = r.get("order")
        st = _s(r.get("status"), 20)
        pid = _s(r.get("platform_id"), 20)
        cc = _s(r.get("claim_check"), 20)
        row: dict[str, Any] = {
            "id": rid, "when": when, "platform": plat,
            "plat": _s(r.get("platform_label"), 40) or PLATFORMS.get(plat.lower(), plat),
            "gate": r.get("gate_ok") is not False,
            "what": what, "title": title, "desc": _s(r.get("description"), 5000), "tags": _tags(r.get("tags")),
            "file_url": _https(r.get("file_url")),
            "order": order if isinstance(order, (int, float)) and not isinstance(order, bool) else 0,
            "note": _s(r.get("note"), 600),
            "status": st if st in STATUSES else "",
            "channel": _s(r.get("channel"), 30),
            "source_channel": _s(r.get("source_channel"), 30),
            "platform_id": pid if VID_RE.match(pid) else "",
            "public_url": _https(r.get("public_url")),
            "action_url": _https(r.get("action_url") or r.get("url")),
            "upload_note": _s(r.get("upload_note"), 400),
            "comment": _s(r.get("comment"), 1000),
            "comment_posted": r.get("comment_posted") if isinstance(r.get("comment_posted"), bool) else None,
            "comment_pinned": bool(r.get("comment_pinned")),
            "comment_pin_checked_at": _when(r.get("comment_pin_checked_at"), tz),
            "comment_pin_check_error": _s(r.get("comment_pin_check_error"), 200),
            "comment_pin_alerted_day": _s(r.get("comment_pin_alerted_day"), 20),
            "pin_todo": r.get("pin_todo") if isinstance(r.get("pin_todo"), dict) else None,
            "claim_check": cc if cc in CLAIMS else "",
            "error": _s(r.get("error"), 300),
            "publish_failed": _s(r.get("publish_failed"), 40),
            "delete_needed": bool(r.get("delete_needed")),
            "public_at": _when(r.get("public_at"), tz),
        }
        out.append(row)
    return _keep_rows(out, time.time() if now is None else now)


def _is_open(x: dict[str, Any]) -> bool:
    """할 일로 남은 것 — 대기·빈 상태·실패, 관문 못 넘음, 지울 것·올리기 실패 표시."""
    return (x.get("status") or "") in OPEN_STATUSES or not x.get("gate", True) or bool(x.get("delete_needed")) or bool(x.get("publish_failed"))


def _keep_rows(rows: list[dict[str, Any]], now: float) -> list[dict[str, Any]]:
    """ITEMS_MAX 를 넘으면 (12/29 — 쇼츠 서버 243개, 새 항목은 파일 끝에 붙음):
    ① 열린 것 ② 앞으로 올 것·날짜 없는 것 ③ 지난 끝난 것(완료·공개·보냄·대체됨·보류) 순으로 남기고,
    같은 묶음 안에서는 when 이 늦은 것(날짜 없으면 파일 뒤쪽 = 새 것) 먼저. 남긴 것은 파일 순서 그대로."""
    if len(rows) <= ITEMS_MAX:
        return rows

    def rank(ix: int) -> tuple[int, int, float, int]:
        x = rows[ix]
        w = x.get("when")
        tier = 0 if _is_open(x) else (1 if w is None or w >= now else 2)
        # 열린 것·앞으로 올 것: 날짜 없는 할 일 먼저 · 지난 끝난 것: 날짜 있는 최근 것 먼저
        undated_first = 0 if (w is None) == (tier < 2) else 1
        return (tier, undated_first, -(w or 0.0), -ix)

    keep = sorted(sorted(range(len(rows)), key=rank)[:ITEMS_MAX])
    return [rows[i] for i in keep]


def _tz(bot: Any) -> ZoneInfo:
    try:
        return ZoneInfo(bot.settings.app.timezone)
    except Exception:  # noqa: BLE001
        return ZoneInfo("Asia/Seoul")


def cache(db: Any) -> dict[str, Any]:
    try:
        v = json.loads(db.kv_get(CACHE_KEY) or "{}")
        return v if isinstance(v, dict) else {}
    except (ValueError, TypeError):
        return {}


async def fetch(tz: ZoneInfo) -> tuple[str, list[dict[str, Any]] | None]:
    """('ok', 목록) · ('none', None) 파일이 아직 없음(404) · ('down', None) 응답 없음·이상함."""
    import httpx

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as c:
            async with c.stream("GET", url(), headers={"Accept": "application/json"}) as r:
                if r.status_code == 404:
                    return "none", None
                if r.status_code != 200:
                    return "down", None
                body = b""
                async for chunk in r.aiter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        return "down", None
        return "ok", clean(json.loads(body), tz)
    except Exception as e:  # noqa: BLE001 — 쇼츠 서버가 이상해도 대시보드는 그대로
        log.info("upload tasks fetch failed: %s", type(e).__name__)
        return "down", None


def yt_clean(raw: Any, tz: ZoneInfo) -> dict[str, Any]:
    """yt_alive.json {ok, kind, why, at} → {kind, why, hm}. 모르는 kind 는 other (kind 없이 ok:true 면 ok) · at 은 ISO 또는 초."""
    if not isinstance(raw, dict):
        raise ValueError("no object")
    kind = raw.get("kind")
    if kind not in YT_KINDS:
        kind = "ok" if raw.get("ok") is True and kind in (None, "") else "other"
    at = raw.get("at")
    ts = at if isinstance(at, (int, float)) and not isinstance(at, bool) else _when(at, tz)
    if ts and ts > 1e11:
        ts /= 1000
    page = raw.get("login_page")
    if not (isinstance(page, str) and re.fullmatch(r"/[A-Za-z0-9_./-]{1,100}", page) and "//" not in page and ".." not in page):
        page = "/ytlogin.html"  # 모르는 값·바깥 주소는 버리고 기본 (주소는 항상 쇼츠 서버 안)
    return {"kind": kind, "why": _s(raw.get("why"), 200), "ts": ts or None, "page": page}


def yt_when(ts: Any, now: float, tz: ZoneInfo) -> str:
    """'오늘 08:50' · '어제 08:50' · '11/12 08:50' (하루 한 번 08:50 에 갱신되니 나이를 같이 보여 줌)."""
    try:
        d = datetime.fromtimestamp(float(ts), tz)
    except (TypeError, ValueError, OverflowError, OSError):
        return ""
    days = (_day(now, tz).date() - d.date()).days
    return f"{'오늘' if days == 0 else '어제' if days == 1 else f'{d.month}/{d.day}'} {d:%H:%M}"


async def fetch_yt(tz: ZoneInfo) -> tuple[str, dict[str, Any] | None]:
    import httpx

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as c:
            r = await c.get(yt_url(), headers={"Accept": "application/json"})
        if r.status_code == 404:
            return "none", None
        if r.status_code != 200 or len(r.content) > 16 * 1024:
            return "down", None
        return "ok", yt_clean(json.loads(r.content), tz)
    except Exception as e:  # noqa: BLE001 — 실패해도 대시보드는 그대로
        log.info("yt_alive fetch failed: %s", type(e).__name__)
        return "down", None


def yt_state(db: Any) -> dict[str, Any]:
    """kv uploads:yt (없으면 예전 일정 캐시 안의 yt 를 이어 받음 — 배포 직후 카드가 비지 않게)."""
    try:
        v = json.loads(db.kv_get(YT_KEY) or "null")
    except (ValueError, TypeError):
        v = None
    if isinstance(v, dict):
        return v
    old = cache(db)
    return {"yt": old["yt"], "tried": old.get("yt_tried")} if isinstance(old.get("yt"), dict) else {}


def yt_every(now: float, tz: ZoneInfo) -> int:
    t = datetime.fromtimestamp(now, tz)
    return YT_EVERY_FAST if YT_FAST[0] <= (t.hour, t.minute) < YT_FAST[1] else YT_EVERY


async def _yt_push(bot: Any, yt: dict[str, Any]) -> int:
    """로그인 풀림 앱 알림 한 통 (텔레그램·카톡 없음 · 다시 로그인은 주인이 대시보드 단추로)."""
    router = getattr(bot, "router", None)
    if router is None:
        return 0
    why = f" ({str(yt.get('why'))[:30]})" if yt.get("why") else ""  # 알림 본문은 120자까지 (router.push_event) — 할 일이 잘리지 않게
    return int(await router.push_event("유튜브 받기 계정 로그인 풀림",
                                       f"쇼츠 서버 유튜브 받기 계정이 로그아웃됐어요{why} — SNS 숏폼 칸 '다시 로그인' 단추 (주인이 눌러야 해요)",
                                       url=YT_PUSH_URL, tag=YT_PUSH_TAG) or 0)


async def tick_yt(bot: Any, now: float | None = None) -> str | None:
    """30분마다 (아침 08:50~09:30 은 5분마다 · tick 과 따로 — 로그인 풀림은 빨리 알려야 함). 없음(404) = 카드 없음 · 실패 = 지난 값 그대로.
    적는 곳은 작은 kv uploads:yt 하나 (일정 캐시 uploads:cache 는 건드리지 않음)."""
    now = now or time.time()
    tz = _tz(bot)
    s = yt_state(bot.db)
    if now - float(s.get("tried") or 0) < yt_every(now, tz):
        return None
    st, yt = await fetch_yt(tz)
    prev = s.get("yt") if isinstance(s.get("yt"), dict) else None
    s["tried"] = now
    if st == "down":
        s["fails"] = int(s.get("fails") or 0) + 1
    else:
        s["fails"], s["ok_at"] = 0, now
    if st == "ok" and yt is not None:
        s["yt"] = yt
        day = datetime.fromtimestamp(now, tz).strftime("%Y-%m-%d")
        if yt.get("kind") == "ok":
            s.pop("alerted", None)  # 다시 살아남 — 다음에 풀리면 또 알림 (하루 한 번까지는 그대로)
            s.pop("want", None)
        elif yt.get("kind") == "login":
            if prev is not None and prev.get("kind") == "ok" and s.get("alert_day") != day and not s.get("alerted"):
                s["want"] = day  # ok → login: 보낼 알림이 생김
            if s.get("want") == day:
                # 기기에 한 대라도 간 뒤에만 끝 (통계 알림과 같은 원칙, 주인 11/14 점검 13) — 0대·오류면 같은 날 안에서 다음 읽기 때 다시.
                # 날이 바뀌면 그만 (밤중에 묵은 알림이 울리지 않게 — 카드는 그대로 '다시 로그인 필요')
                try:
                    n = await _yt_push(bot, yt)
                except Exception as e:  # noqa: BLE001 — 알림이 안 가도 카드는 그대로
                    n = 0
                    log.info("yt_alive push failed: %s", type(e).__name__)
                if n >= 1:
                    s["alert_day"], s["alerted"] = day, True
                    s.pop("want", None)
                    log.info("yt_alive: ok → login — pushed to %d device(s)", n)
            else:
                s.pop("want", None)
        else:
            s.pop("want", None)
    elif st == "none":
        s.pop("yt", None)
        s.pop("want", None)
    bot.db.kv_set(YT_KEY, json.dumps(s, ensure_ascii=False, separators=(",", ":")))
    return st


def yt_view(db: Any, now: float, tz: ZoneInfo) -> dict[str, Any] | None:
    """카드 몸 {kind, why, hm, login_url} — 묵었으면(36시간) 또는 읽기가 계속 실패하면 'ok' 대신 other '쇼츠 서버 확인이 n일째 안 옴'."""
    s = yt_state(db)
    yt = s.get("yt") if isinstance(s.get("yt"), dict) else None
    if yt is None:
        return None
    out = {"kind": yt.get("kind"), "why": yt.get("why") or "", "hm": yt_when(yt.get("ts"), now, tz),
           "login_url": yt_base() + (yt.get("page") or "/ytlogin.html")}
    ref = yt.get("ts") or s.get("ok_at") or s.get("tried")
    try:
        ref = float(ref) if ref else None
    except (TypeError, ValueError):
        ref = None
    stale = ref is not None and now - ref > YT_STALE
    failing = int(s.get("fails") or 0) >= YT_FAILS_STALE
    if stale or failing:
        since = ref if ref is not None else now
        days = max(1, (_day(now, tz).date() - datetime.fromtimestamp(since, tz).date()).days)
        out["kind"], out["why"] = "other", f"쇼츠 서버 확인이 {days}일째 안 옴"
    return out


def watch_url(x: dict[str, Any]) -> str:
    """유튜브 영상 바로 열기 주소 (공개 주소 우선, 없으면 11자리 platform_id 로 생성)."""
    pu = _https(x.get("public_url"))
    if pu:
        return pu
    pid = str(x.get("platform_id") or "")
    if str(x.get("platform") or "").lower().startswith("youtube") and VID_RE.match(pid):
        return f"https://youtu.be/{pid}"
    return ""


def _short_hash(*parts: Any) -> str:
    raw = "|".join(str(p or "") for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


def _recent_enough(x: dict[str, Any], now: float, tz: ZoneInfo) -> bool:
    """7일 넘게 지난 옛 공개 항목은 고정 댓글/수동 알림 대상에서 제외."""
    ref = x.get("public_at") or x.get("when")
    if ref is None:
        return True
    try:
        return float(ref) >= (_day(now, tz) - timedelta(days=PAST_DAYS)).timestamp()
    except (TypeError, ValueError):
        return True


NOTIFY_ONLY_KINDS = frozenset({"pin_comment"})  # Deren님 12/09: 고정댓글은 앱 알림만 보내고 할일 목록엔 넣지 않음
AUTO_PLATFORMS = frozenset({"youtube", "yt", "youtube_shorts", "youtube_long"})
AUTO_HANDLED_STATUSES = frozenset({"대기", "보냄", "공개", "완료", "보류", "대체됨"})
INACTIVE_STATUSES = frozenset({"공개", "완료", "보류", "대체됨"})
MANUAL_UPLOAD_PLATFORMS = frozenset({"instagram", "ig", "reels", "instagram_reels", "tiktok", "naver_clip", "clip", "naverclip"})

# 12/10 Deren님 채널 이름 현행화 · 쉬운 상태 단어 · 계정 표기 규칙(이메일 절대 미노출)
CHANNEL_CANON: dict[str, str] = {
    "main": "story_short",
    "story_short": "story_short",
    "motivation": "cartoon_short",
    "cartoon_short": "cartoon_short",
    "kculture": "kculture",
    "kculture_anime": "kculture",
    "politics": "politics",
    "senior": "senior",
    "skill": "skill",
    "subchannel": "skill",
    "opsfile": "opsfile",
    "animals": "animals",
    "lookbook": "lookbook",
    "dubu": "dubu",
    "두부": "dubu",
}
CHANNEL_LABELS: dict[str, str] = {
    "story_short": "고마운 이야기",
    "cartoon_short": "쓸데없는데 궁금해",
    "kculture": "Korea Rules",
    "politics": "바른 정책노트",
    "senior": "사연 한 숟갈",
    "skill": "이게 왜 되지?",
    "opsfile": "옛 정부작전파일",
    "animals": "옛 동물 채널",
    "lookbook": "룩북",
    "dubu": "옛 두부",
    "": "채널 미지정",
}
ACTIVE_CALENDAR_CHANNELS: tuple[str, ...] = (
    "cartoon_short",
    "story_short",
    "kculture",
    "politics",
    "skill",
    "senior",
)
RETIRED_CHANNELS = frozenset({"opsfile", "animals", "lookbook", "dubu"})
ARCHIVED_CHANNELS = frozenset({"opsfile", "animals", "lookbook", "dubu", ""})
ARCHIVE_HOLD_DAYS = 14  # 보류 2주 넘은 항목은 보관 접힘 칸으로
STATUS_EASY: dict[str, str] = {
    "대기": "예약됨",
    "보류": "올리지 않음",
    "보냄": "올라감(비공개)",
    "공개": "공개됨",
    "완료": "완료됨",
    "대체됨": "교체됨",
    "실패": "확인 필요",
}
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def _scrub_emails(text: str) -> str:
    """계정 이메일 표기 규칙(accounts_map.py): 화면 지시문·메모에 이메일 주소가 절대 노출되지 않도록 가린다."""
    return _EMAIL_RE.sub("등록된 계정", str(text or ""))


def canonical_channel(raw: str | None) -> str:
    s = str(raw or "").strip().lower()
    return CHANNEL_CANON.get(s, s)


def channel_label(raw: str | None) -> str:
    c = canonical_channel(raw)
    return CHANNEL_LABELS.get(c, str(raw or "").strip() or "채널 미지정")


def easy_status(status: str | None) -> str:
    s = str(status or "").strip()
    return STATUS_EASY.get(s, s)


def account_label_for(channel: str | None, platform: str | None) -> str:
    """accounts_map.py 규칙 준수 계정 라벨(이메일 미노출)."""
    plat = str(platform or "").strip().lower()
    if plat in ("instagram", "ig", "reels", "instagram_reels"):
        return "인스타 계정"
    if plat == "tiktok":
        return "틱톡 계정"
    if plat in ("naver_clip", "clip", "naverclip"):
        return "네이버 클립 계정"
    c = canonical_channel(channel)
    if c == "politics":
        return "격리층 구글"
    if c in ("skill", "animals"):
        return "클립층 구글"
    if c in ("story_short", "cartoon_short", "kculture", "senior", "opsfile"):
        return "본 구글 (창작층)"
    return "본 구글"


def archive_reason(x: dict[str, Any], now: float, *, keep_unassigned: bool = False) -> str:
    """보관 접힘 칸으로 옮길 사유 반환(빈 문자열이면 현행 유지 · 지우지 않고 숨김)."""
    c = canonical_channel(x.get("channel"))
    rid = str(x.get("id") or "").lower()
    title = str(x.get("title") or "")
    st = str(x.get("status") or "")
    if "두부" in title or "dubu" in rid or "opsfile" in rid:
        return "중단된 채널"
    if c in RETIRED_CHANNELS:
        return "옛 채널·미지정"
    if st == "대체됨":
        return "교체됨"
    if st == "보류":
        w = x.get("when")
        if w is None or (now - float(w)) >= ARCHIVE_HOLD_DAYS * 86400:
            return "2주 넘은 올리지 않음"
    if c == "" and not keep_unassigned:
        return "채널 미지정"
    return ""


def _episode_info(x: dict[str, Any]) -> tuple[str, str]:
    """사연 한 숟갈 편별 묶음 키/라벨 추출 (예: ('ep2', '2편'))."""
    blob = f"{x.get('id') or ''} {x.get('title') or ''} {x.get('what') or ''} {x.get('note') or ''}"
    m = re.search(r"(?:^|[^a-z0-9])ep[_-]?0*(\d+)(?:[^0-9]|$)", blob, re.I)
    if m:
        n = int(m.group(1))
        return f"ep{n}", f"{n}편"
    m2 = re.search(r"(\d+)\s*편", blob)
    if m2:
        n = int(m2.group(1))
        return f"ep{n}", f"{n}편"
    return "ep0", "기타 편"


def _is_senior_longform_main(x: dict[str, Any]) -> bool:
    plat = str(x.get("platform") or "").lower()
    what = str(x.get("what") or "")
    return plat == "youtube_long" or "롱폼" in what or "본편" in what


def _has_related_video_task(x: dict[str, Any]) -> bool:
    blob = f"{x.get('note') or ''} {x.get('upload_note') or ''} {x.get('what') or ''} {x.get('title') or ''}"
    if not any(k in blob for k in ("관련 동영상", "관련 영상")):
        return False
    return "연결 완료" not in blob


def _deadline_text(x: dict[str, Any], tz: ZoneInfo) -> str:
    w = x.get("public_at") or x.get("when")
    if w is None:
        return "확인 시"
    d = datetime.fromtimestamp(float(w), tz)
    return f"{d.month}/{d.day} {d:%H:%M}"


def build_instruction(x: dict[str, Any], acts: list[dict[str, Any]], tz: ZoneInfo) -> str:
    """카드 한 장 = 한 줄 지시: '[채널 이름] 무엇을 · 언제까지 · 어느 계정으로' (이메일 미노출)."""
    ch_name = channel_label(x.get("channel"))
    when_s = _deadline_text(x, tz)
    acc = account_label_for(x.get("channel"), x.get("platform"))
    plat = str(x.get("platform") or "").lower()
    what_raw = str(x.get("what") or "").strip()

    action_text = ""
    if acts:
        k0 = str(acts[0].get("kind") or "")
        if k0 in ("pin_comment", "pin_comment_overdue", "pin_comment_check_failed"):
            prefix = "본편 공개 뒤 " if _is_senior_longform_main(x) else "공개 뒤 "
            suffix = " (24시간 경과)" if k0 == "pin_comment_overdue" else (" (자동 확인 실패)" if k0 == "pin_comment_check_failed" else "")
            action_text = f"{prefix}첫 댓글 고정{suffix}"
        elif k0 == "related_video":
            action_text = "쇼츠에 본편 관련 동영상 연결"
        elif k0 == "manual_publish":
            if plat == "tiktok":
                action_text = "틱톡 앱 받은편지함에서 게시"
            elif plat in ("naver_clip", "clip", "naverclip"):
                action_text = "네이버 클립 앱에 직접 올리기"
            else:
                action_text = f"{x.get('plat') or '인스타'} 앱에 직접 올리기"
        elif k0 == "upload_error":
            action_text = "업로드·인증 오류 확인"
        elif k0 == "claim_check":
            action_text = "유튜브 스튜디오 저작권 확인"
        else:
            action_text = _scrub_emails(str(x.get("title") or what_raw or "확인·결정"))[:36]
    elif plat in MANUAL_UPLOAD_PLATFORMS:
        action_text = f"{x.get('plat') or plat} 수동 올리기"
    else:
        st_lbl = easy_status(x.get("status"))
        action_text = f"{what_raw or '영상'} {st_lbl}".strip()

    return _scrub_emails(f"[{ch_name}] {action_text} · {when_s} · {acc}")


def _is_auto_handled(x: dict[str, Any]) -> bool:
    """쇼츠 서버(upload/runner)가 자동으로 올리거나 이미 처리한 유튜브 항목인지 판별."""
    plat = str(x.get("platform") or "").lower()
    st = str(x.get("status") or "")
    return plat in AUTO_PLATFORMS and st in AUTO_HANDLED_STATUSES


LONGFORM_CHANNELS = frozenset({"senior"})  # Deren님 12/10 D: 롱폼이 있는 채널(사연 한 숟갈)만 '관련 동영상 연결' 할 일


def _is_pin_only_todo(x: dict[str, Any]) -> bool:
    """Shorts-Auto 가 공개 직후 올린 '첫 댓글 고정' 단독 todo 카드인지 판별 (Deren님 12/09: 고정댓글은 알림만·할일 제외)."""
    if str(x.get("platform") or "").lower() != "todo":
        return False
    rid = str(x.get("id") or "")
    note = str(x.get("note") or "")
    title = str(x.get("title") or "")
    if not (rid.startswith("todo-pub-") or "고정" in note or "고정" in title):
        return False
    other_work = any(k in note or k in title for k in ("관련 동영상", "목소리", "파일럿", "인증", "삭제", "저작권", "결정"))
    return ("첫 댓글 고정" in note or "고정 댓글" in note or "고정 댓글" in title) and not other_work


def _is_shorts_only_related_video_todo(x: dict[str, Any]) -> bool:
    """쇼츠 전용 채널(사연 한 숟갈 외)의 공개 후 '관련 동영상 연결' todo-pub 카드 차단 (Deren님 12/10 D)."""
    if str(x.get("platform") or "").lower() != "todo":
        return False
    rid = str(x.get("id") or "")
    note = str(x.get("note") or "")
    title = str(x.get("title") or "")
    what = str(x.get("what") or "")
    if not (rid.startswith("todo-pub-") or "관련 동영상" in note or "관련 동영상" in title):
        return False
    if "관련 동영상" not in note and "관련 동영상" not in title:
        return False
    other_work = any(k in note or k in title for k in ("목소리", "파일럿", "인증", "삭제", "저작권", "결정", "실패"))
    if other_work:
        return False
    ch = str(x.get("channel") or "").strip().lower()
    src = str(x.get("source_channel") or "").strip().lower()
    blob = f"{title} {what} {rid}"
    is_longform = (
        ch in LONGFORM_CHANNELS
        or src in LONGFORM_CHANNELS
        or "사연 한 숟갈" in blob
        or "todo-pub-sen-" in rid.lower()
    )
    return not is_longform


PIN_OVERDUE_HOURS = 24.0


def _pin_todo_state(x: dict[str, Any], now: float, tz: ZoneInfo) -> dict[str, Any]:
    """Deren님 12/11 '첫 댓글 고정' 할 일 판정 (Shorts-Auto comment_pin.pin_todo_state 와 동일).

    - `comment_pinned=True` 또는 `upload_note` 에 '고정 완료' → 할 일 0 (`pinned`)
    - 쇼츠 서버 API `pin_todo` 값이 있으면 그대로 따름
    - 확인 실패(`comment_pin_check_error`) → 숨기지 말고 띄움 (`check_failed`)
    - 공개 후 24시간 안 → 할 일 숨김 (`within_24h`)
    - 공개 후 24시간 경과 미고정 → 할 일 + 하루 1번 알림 (`overdue_24h`)
    """
    unote = str(x.get("upload_note") or "")
    if x.get("comment_pinned") is True or "고정 완료" in unote:
        return {"needs_todo": False, "needs_alert": False, "state": "pinned"}
    if x.get("comment_posted") is False:
        return {"needs_todo": False, "needs_alert": False, "state": "no_comment"}
    api_state = x.get("pin_todo")
    if isinstance(api_state, dict) and "needs_todo" in api_state:
        return {
            "needs_todo": bool(api_state.get("needs_todo")),
            "needs_alert": bool(api_state.get("needs_alert")),
            "state": str(api_state.get("state") or ("overdue_24h" if api_state.get("needs_todo") else "within_24h")),
        }
    has_pin_cue = (x.get("comment_posted") is True) or ("고정" in unote) or bool(x.get("comment"))
    if not has_pin_cue:
        return {"needs_todo": False, "needs_alert": False, "state": "no_comment"}
    if str(x.get("comment_pin_check_error") or "").strip():
        return {"needs_todo": True, "needs_alert": False, "state": "check_failed"}
    pub_ts = x.get("public_at") or x.get("when")
    if pub_ts is not None:
        try:
            age_h = (now - float(pub_ts)) / 3600.0
            if age_h < PIN_OVERDUE_HOURS:
                return {"needs_todo": False, "needs_alert": False, "state": "within_24h"}
            return {"needs_todo": True, "needs_alert": True, "state": "overdue_24h"}
        except (TypeError, ValueError):
            pass
    return {"needs_todo": True, "needs_alert": True, "state": "overdue_unknown_age"}


def _pin_within_hours(x: dict[str, Any], now: float) -> bool:
    """공개(public_at → 없으면 when) 후 PIN_OVERDUE_HOURS 안인지. 시각을 모르면 False (알림 안 보냄)."""
    pub_ts = x.get("public_at") or x.get("when")
    if pub_ts is None:
        return False
    try:
        return 0 <= (now - float(pub_ts)) / 3600.0 < PIN_OVERDUE_HOURS
    except (TypeError, ValueError):
        return False


def item_owner_actions(
    x: dict[str, Any],
    now: float,
    tz: ZoneInfo,
    done: set[str],
    *,
    include_notify_only: bool = False,
) -> list[dict[str, Any]]:
    """항목 1개에서 주인 손이 필요한 일 목록.

    - 기본(include_notify_only=False): 할일 탭·SNS 숏폼 탭 공통 (확인·결정 / 오류·인증 / 저작권 / 관련 동영상 / 앱 직접 올리기).
      첫 댓글 고정은 할 일에 넣지 않음 (주인 12/28 — 24시간 경과·확인 실패 카드 없앰).
    - include_notify_only=True(푸시 발송용): 공개 24시간 안 첫 댓글 고정 알림(`pin_comment`) 영상당 한 번 — 단 `comment_pinned=True` 면 알림도 0.
    """
    rid = str(x.get("id") or "")
    if not rid or rid in done:
        return []
    plat = str(x.get("platform") or "").lower()
    st = str(x.get("status") or "")
    unote = str(x.get("upload_note") or "")
    err = str(x.get("error") or "")
    title = str(x.get("title") or x.get("what") or rid)[:60]
    plat_lbl = str(x.get("plat") or PLATFORMS.get(plat, plat))
    wurl = watch_url(x)
    aurl = _https(x.get("action_url")) or wurl or _https(x.get("file_url"))
    acts: list[dict[str, Any]] = []

    # 1) 쇼츠 총괄 → 주인 확인·결정 할 일 (platform == "todo": 목소리 고르기·컷 수 결정·채널 인증 등)
    #    단, '첫 댓글 고정' 단독 카드 및 쇼츠 전용 채널의 '관련 동영상 연결' 공개 후 카드는 할일·푸시 모두 제외!
    if plat == "todo":
        if _is_pin_only_todo(x) or _is_shorts_only_related_video_todo(x):
            return acts
        if x.get("gate", True) and st not in ("완료", "공개", "대체됨"):
            hint = str(x.get("note") or "쇼츠 확인·결정이 필요해요")[:80]
            acts.append({
                "kind": "owner_todo",
                "fp": f"{rid}:owner_todo:{_short_hash(title, hint, aurl)}",
                "id": rid,
                "badge": "🗳️ 확인·결정 필요",
                "push_title": "🗳️ 쇼츠 확인·결정 필요",
                "push_body": f"{title[:40]} — {hint[:55]}",
                "hint": hint,
                "url": aurl,
            })
        return acts

    # 2) 유튜브 공개 완료 → 첫 댓글 고정 알림은 공개 직후 한 번만 (주인 12/28 10:12 '이런 알림 자꾸 오던데 이유가 뭐야')
    #    - 로그아웃 쇼츠 서버엔 유튜브가 댓글을 안 보여 줘 comment_pin 확인이 모든 영상을 no_comments(미고정)로 읽음
    #      → 예전 '24시간 경과 미고정'(pin_overdue)·'자동 확인 실패'(pin_check_failed) 매일 알림·할 일은 거짓 → 둘 다 없앰
    #    - 고정 완료(comment_pinned=True) → 알림 0
    #    - 공개 후 24시간 안 · 미고정 → 푸시 발송용(include_notify_only=True)에서만 영상당 한 번(fp 고정) 알림, 할 일 목록엔 안 넣음
    if include_notify_only and plat.startswith("youtube") and st == "공개" and _recent_enough(x, now, tz):
        pst = _pin_todo_state(x, now, tz)
        if pst["state"] not in ("pinned", "no_comment") and _pin_within_hours(x, now):
            acts.append({
                "kind": "pin_comment",
                "fp": f"{rid}:pin_comment:{x.get('platform_id') or ''}:{int(x.get('public_at') or 0)}",
                "id": rid,
                "badge": "📌 고정 댓글 필요",
                "push_title": "📌 고정 댓글 눌러 주세요",
                "push_body": f"{title[:45]} 공개 완료! 유튜브 앱에서 첫 댓글 '고정'만 눌러 주세요",
                "hint": "유튜브 앱에서 첫 댓글 '고정'만 눌러 주세요",
                "url": wurl,
            })

    # 3) 업로드 실패 · 공개 실패 · 삭제 필요 · 썸네일 403/전화 인증 필요
    need_auth_or_thumb = any(k in unote for k in ("전화 인증", "403", "삭제 필요"))
    if x.get("delete_needed") or st == "실패" or x.get("publish_failed") or (st != "공개" and err) or need_auth_or_thumb:
        reason = err or unote or ("신고된 영상 삭제 필요" if x.get("delete_needed") else "업로드 확인 필요")
        acts.append({
            "kind": "upload_error",
            "fp": f"{rid}:upload_error:{_short_hash(st, reason, x.get('publish_failed'), x.get('delete_needed'))}",
            "id": rid,
            "badge": "⚠️ 확인 필요",
            "push_title": "⚠️ 쇼츠 업로드 확인 필요",
            "push_body": f"{title[:40]} — {reason[:60]}",
            "hint": reason[:120],
            "url": wurl or aurl,
        })

    # 4) 저작권 주장 확인 필요 (claim_check == "확인 필요")
    if x.get("claim_check") == "확인 필요":
        acts.append({
            "kind": "claim_check",
            "fp": f"{rid}:claim_check:{x.get('platform_id') or rid}",
            "id": rid,
            "badge": "🛡️ 저작권 확인",
            "push_title": "🛡️ 쇼츠 저작권 확인 필요",
            "push_body": f"{title[:45]} — 유튜브 스튜디오에서 저작권 표시 확인해 주세요",
            "hint": "유튜브 스튜디오에서 저작권 표시 확인 필요",
            "url": wurl,
        })

    # 4b) 관련 동영상 연결 필요 (쇼츠 → 본편 연결)
    if st not in ("완료", "보류", "대체됨") and _has_related_video_task(x) and not any(a["kind"] == "related_video" for a in acts):
        acts.append({
            "kind": "related_video",
            "fp": f"{rid}:related_video:{x.get('platform_id') or rid}",
            "id": rid,
            "badge": "🔗 관련 동영상 연결",
            "push_title": "🔗 관련 동영상 연결해 주세요",
            "push_body": f"{title[:45]} — 쇼츠에 본편 관련 동영상 연결",
            "hint": "유튜브 스튜디오에서 본편 '관련 동영상' 연결",
            "url": wurl or aurl,
        })

    # 5) 앱에서 직접 올리기 (틱톡 받은편지함 도착 · 네이버 클립·인스타 수동 올리기)
    if st not in INACTIVE_STATUSES and x.get("gate", True):
        if plat == "tiktok" and st == "보냄":
            acts.append({
                "kind": "manual_publish",
                "fp": f"{rid}:manual_publish:tiktok:{st}",
                "id": rid,
                "badge": "🎬 틱톡 앱 게시",
                "push_title": "🎬 틱톡 앱에서 게시해 주세요",
                "push_body": f"{title[:45]} — 틱톡 받은편지함에서 'AI 생성' 켜고 게시",
                "hint": "틱톡 앱 받은편지함에서 'AI 생성' 켜고 게시",
                "url": _https(x.get("file_url")),
            })
        elif plat == "naver_clip" and x.get("when") is not None:
            w_ts = float(x["when"])
            lo = (_day(now, tz) - timedelta(days=PAST_DAYS)).timestamp()
            if lo <= w_ts <= now + EVERY:
                acts.append({
                    "kind": "manual_publish",
                    "fp": f"{rid}:manual_publish:naver_clip:{int(w_ts)}",
                    "id": rid,
                    "badge": "🎬 손 업로드",
                    "push_title": f"🎬 {plat_lbl} 올려 주세요",
                    "push_body": f"{title[:45]} — SNS 숏폼 탭에서 파일 받아 올려 주세요",
                    "hint": "SNS 숏폼 탭에서 파일 받기 → 앱에서 올리고 체크",
                    "url": _https(x.get("file_url")),
                })

    return acts


def owner_actions(
    items: list[dict[str, Any]],
    done: set[str],
    now: float,
    tz: ZoneInfo,
    *,
    include_notify_only: bool = False,
) -> list[dict[str, Any]]:
    """현재 주인 손이 필요한 쇼츠·롱폼 항목 전체 (기본: 고정댓글 알림 제외)."""
    out: list[dict[str, Any]] = []
    for x in items:
        out.extend(item_owner_actions(x, now, tz, done, include_notify_only=include_notify_only))
    return out


def alerts_state(db: Any) -> dict[str, Any]:
    """kv uploads:alerts (주인 손일 푸시 발송 이력 · 중복/부팅 스팸 방지)."""
    try:
        v = json.loads(db.kv_get(ALERTS_KEY) or "null")
    except (ValueError, TypeError):
        v = None
    if isinstance(v, dict):
        return {"seeded": bool(v.get("seeded")),
                "seen": v.get("seen") if isinstance(v.get("seen"), dict) else {},
                "pending": v.get("pending") if isinstance(v.get("pending"), dict) else {}}
    return {"seeded": False, "seen": {}, "pending": {}}


def _in_quiet_hours(bot: Any, now: float, tz: ZoneInfo) -> bool:
    """설정에 push_quiet_hours 가 적혀 있을 때만 조용한 시간 준수 (기본값 비어 있음 = 24시간 즉시 발송)."""
    spec = getattr(getattr(getattr(bot, "settings", None), "notify", None), "push_quiet_hours", "") or ""
    if not spec:
        return False
    from dealbot.notify.router import _parse_quiet

    rng = _parse_quiet(str(spec))
    if rng is None:
        return False
    s, e = rng
    t = datetime.fromtimestamp(now, tz)
    cur = t.hour * 60 + t.minute
    return (s <= cur < e) if s < e else (cur >= s or cur < e)


_KIND_SHORT = {"pin_comment": "📌 고정 댓글", "pin_comment_overdue": "📌 고정 댓글(24h)",
               "pin_comment_check_failed": "📌 고정 확인 필요", "owner_todo": "🗳️ 확인·결정", "upload_error": "⚠️ 확인 필요",
               "claim_check": "🛡️ 저작권", "related_video": "🔗 관련 동영상", "manual_publish": "🎬 직접 올리기"}


def _owner_push_payload(pending: list[dict[str, Any]]) -> tuple[str, str]:
    """1건이면 구체 제목·본문, 2건+이면 한 통으로 묶음 (본문 120자 제한 준수)."""
    if len(pending) == 1:
        a = pending[0]
        return str(a.get("push_title") or "🔔 쇼츠 할 일"), str(a.get("push_body") or "")[:120]
    counts: dict[str, int] = {}
    for a in pending:
        k = str(a.get("kind") or "owner_todo")
        counts[k] = counts.get(k, 0) + 1
    parts = [f"{_KIND_SHORT.get(k, '할 일')} {n}" for k, n in counts.items()]
    body = " · ".join(parts) + " — SNS 숏폼 탭에서 바로 처리하세요"
    return f"🔔 쇼츠 할 일 {len(pending)}건", body[:120]


async def _push_owner_actions(bot: Any, items: list[dict[str, Any]], now: float, tz: ZoneInfo) -> int:
    """새로 생긴 주인 알림(고정 댓글 알림 전용 포함 + 확인/결정·오류/인증·저작권·직접 올리기)을 앱 푸시로 발송."""
    st = alerts_state(bot.db)
    acts = owner_actions(items, done_ids(bot.db), now, tz, include_notify_only=True)
    active_by_fp = {a["fp"]: a for a in acts}

    if not st["seeded"]:
        # 첫 실행 기준선 저장 — 배포 직후 옛 항목 스팸 방지
        st["seeded"] = True
        for fp in active_by_fp:
            st["seen"][fp] = now
        bot.db.kv_set(ALERTS_KEY, json.dumps(st, ensure_ascii=False, separators=(",", ":")))
        return 0

    # 이미 끝났거나 24시간 넘은 pending 은 제거
    for fp in list(st["pending"]):
        if fp not in active_by_fp or (now - float((st["pending"][fp] or {}).get("ts") or now)) > OWNER_PENDING_TTL:
            st["pending"].pop(fp, None)

    # 새 항목을 pending 에 적재
    for fp, a in active_by_fp.items():
        if fp not in st["seen"] and fp not in st["pending"]:
            st["pending"][fp] = {"kind": a["kind"], "push_title": a["push_title"],
                                 "push_body": a["push_body"], "id": a["id"], "ts": now}

    sent = 0
    router = getattr(bot, "router", None)
    if st["pending"] and router is not None and not _in_quiet_hours(bot, now, tz):
        batch = list(st["pending"].values())
        title, body = _owner_push_payload(batch)
        try:
            sent = int(await router.push_event(title, body, url=OWNER_PUSH_URL, tag=OWNER_PUSH_TAG) or 0)
        except Exception as e:  # noqa: BLE001 — 실패 시 pending 유지 → 다음 틱 재시도
            sent = 0
            log.info("shorts owner push failed: %s", type(e).__name__)
        if sent >= 1:
            for fp in list(st["pending"]):
                st["seen"][fp] = now
            st["pending"] = {}
            if len(st["seen"]) > SEEN_MAX:
                keep = sorted(st["seen"].items(), key=lambda kv: float(kv[1] or 0))[-SEEN_MAX:]
                st["seen"] = dict(keep)

    bot.db.kv_set(ALERTS_KEY, json.dumps(st, ensure_ascii=False, separators=(",", ":")))
    return sent


async def tick(bot: Any, now: float | None = None) -> str | None:
    """1분마다 불림 (scheduler.dashboard_loop). 10분이 안 지났으면 바로 돌아옴. 한 일을 짧게."""
    now = now or time.time()
    try:
        await tick_yt(bot, now)
    except Exception:  # noqa: BLE001
        log.info("yt_alive tick failed")
    db = bot.db
    c = cache(db)
    if now - float(c.get("tried") or 0) < EVERY:
        return None
    tz = _tz(bot)
    st, items = await fetch(tz)
    c = cache(db)  # tick_yt 가 그 사이 다른 kv 를 썼을 수 있음 — 다시 읽음
    if db.kv_get(YT_KEY):  # 예전 자리(일정 캐시 안)의 yt 는 이제 uploads:yt 에 — 옮겨졌으면 지움
        c.pop("yt", None)
        c.pop("yt_tried", None)
    c["tried"], c["state"] = now, st
    if st == "ok":
        c["items"], c["at"] = items, now
    elif st == "none":
        c["items"] = []
    db.kv_set(CACHE_KEY, json.dumps(c, ensure_ascii=False, separators=(",", ":")))
    if st == "ok" and items is not None:
        try:
            await _push_owner_actions(bot, items, now, tz)
        except Exception:  # noqa: BLE001 — 푸시 실패가 일정 캐시를 막지 않음
            log.info("shorts owner actions push check failed")
    return f"{st} {len(c.get('items') or [])}"


def done_ids(db: Any) -> set[str]:
    try:
        v = json.loads(db.kv_get(DONE_KEY) or "[]")
    except (ValueError, TypeError):
        return set()
    return {x for x in v if isinstance(x, str)} if isinstance(v, list) else set()


def set_done(db: Any, rid: str, done: bool) -> None:
    ids = [x for x in json.loads(db.kv_get(DONE_KEY) or "[]") if isinstance(x, str) and x != rid]
    if done:
        ids.append(rid)
    db.kv_set(DONE_KEY, json.dumps(ids[-DONE_MAX:], ensure_ascii=False))


def _lb_ids(lookbook: dict[str, Any] | None) -> set[str]:
    return {str(x.get("id")) for x in (lookbook or {}).get("items") or [] if isinstance(x, dict) and x.get("id")}


def _day(ts: float, tz: ZoneInfo) -> datetime:
    return datetime.fromtimestamp(ts, tz).replace(hour=0, minute=0, second=0, microsecond=0)


def _needs_manual_upload_todo(x: dict[str, Any], lo: float, hi: float) -> bool:
    """자동 업로드 대상(유튜브 대기/보냄/공개/완료 등)을 뺀, 오늘·밀린 진짜 수동 업로드 항목인지 판별."""
    if str(x.get("platform") or "").lower() == "todo":
        return False
    if x.get("status") in INACTIVE_STATUSES:
        return False
    if _is_auto_handled(x):
        return False
    w = x.get("when")
    return w is not None and lo <= w < hi and bool(x.get("gate", True))


def _build_calendar_7d(rows: list[dict[str, Any]], today: datetime, tz: ZoneInfo, now: float) -> dict[str, Any]:
    """다음 7일 채널별 예약 달력 (채널 줄 × 날짜 칸 · 예약 있음 ✓ / 빈 칸 ⚠️)."""
    days: list[dict[str, Any]] = []
    day_keys: list[str] = []
    for i in range(7):
        d = today + timedelta(days=i)
        dk = d.strftime("%Y-%m-%d")
        day_keys.append(dk)
        days.append({
            "date": dk,
            "label": f"{d.month}/{d.day}",
            "weekday": WEEK[d.weekday()],
            "is_today": i == 0,
        })

    counts: dict[tuple[str, str], int] = {}
    for x in rows:
        if archive_reason(x, now):
            continue
        c = canonical_channel(x.get("channel"))
        if c not in ACTIVE_CALENDAR_CHANNELS:
            continue
        plat = str(x.get("platform") or "").lower()
        if plat == "todo":
            continue
        st = str(x.get("status") or "")
        if st in ("보류", "대체됨", "실패") or x.get("gate") is False:
            continue
        w = x.get("public_at") or x.get("when")
        if w is None:
            continue
        dk = datetime.fromtimestamp(float(w), tz).strftime("%Y-%m-%d")
        if dk in day_keys:
            counts[(c, dk)] = counts.get((c, dk), 0) + 1

    ch_rows: list[dict[str, Any]] = []
    for cid in ACTIVE_CALENDAR_CHANNELS:
        cells = []
        for dk in day_keys:
            cnt = counts.get((cid, dk), 0)
            cells.append({
                "date": dk,
                "count": cnt,
                "ok": cnt > 0,
                "mark": "✓" if cnt > 0 else "⚠️",
            })
        ch_rows.append({
            "channel_id": cid,
            "name": CHANNEL_LABELS.get(cid, cid),
            "cells": cells,
        })
    return {"days": days, "channels": ch_rows}


PUB_STATUSES = ("공개", "완료")
PUB_HOURS = 24
PUB_MAX = 20


def _plat_short(x: dict[str, Any]) -> str:
    p = str(x.get("platform") or "").lower()
    if p.startswith(("youtube", "yt")):
        return "유튜브"
    if p.startswith(("instagram", "ig", "reels")):
        return "인스타"
    if p == "tiktok":
        return "틱톡"
    if "clip" in p or p.startswith("naver"):
        return "네이버 클립"
    return str(x.get("plat") or x.get("platform") or "")[:20]


def published(rows: list[dict[str, Any]], now: float, tz: ZoneInfo) -> list[dict[str, Any]]:
    """오늘(최근 24시간) 올린 영상 (주인 12/11 '무슨 영상 발행했는지 할 일 탭에서') — 쇼츠 서버 일정의 status 공개·완료 줄.
    시각은 public_at(공개된 시각) → 없으면 when(예약 시각). 최신 먼저 · 20개까지 · 채널·플랫폼·제목·숏폼/롱폼·HH:MM(KST)·https 주소만."""
    out: list[tuple[float, dict[str, Any]]] = []
    for x in rows:
        if str(x.get("status") or "") not in PUB_STATUSES or str(x.get("platform") or "").lower() == "todo":
            continue
        t = x.get("public_at") or x.get("when")
        if not isinstance(t, (int, float)) or not (now - PUB_HOURS * 3600 <= t <= now + 600):
            continue
        title = str(x.get("title") or x.get("what") or "")
        out.append((t, {
            "id": x.get("id"), "ch": channel_label(x.get("channel")), "plat": _plat_short(x),
            "title": title[:60] + ("…" if len(title) > 60 else ""),
            "form": "롱폼" if _is_senior_longform_main(x) else "숏폼",
            "hm": f"{datetime.fromtimestamp(t, tz):%H:%M}", "url": watch_url(x),
        }))
    out.sort(key=lambda p: -p[0])
    return [p for _, p in out[:PUB_MAX]]


def view(bot: Any, now: float | None = None, lookbook: dict[str, Any] | None = None) -> dict[str, Any]:
    """GET /dashboard/api/uploads 몸 (할일 숏폼 탭용 todo_items·auto_summary + SNS 숏폼/롱폼 sns_view + 호환 groups)."""
    now = now or time.time()
    tz = _tz(bot)
    c = cache(bot.db)
    done = done_ids(bot.db)
    lbs = _lb_ids(lookbook)
    today = _day(now, tz)
    lo_ts = (today - timedelta(days=PAST_DAYS)).timestamp()
    hi_ts = (today + timedelta(days=1)).timestamp()
    edges = [("past", "지난 것", None), ("today", "오늘", today + timedelta(days=1)), ("tomorrow", "내일", today + timedelta(days=2)),
             ("week", "이번 주", today + timedelta(days=7)), ("later", "나중", None)]
    groups: dict[str, list[dict[str, Any]]] = {k: [] for k, _, _ in edges}
    all_items = c.get("items") or []
    rows = sorted(all_items, key=lambda x: (x.get("when") is None, x.get("when") or 0, x.get("order") or 0))
    action_cards: list[dict[str, Any]] = []
    todo_items: list[dict[str, Any]] = []
    todo_seen: set[str] = set()
    sns_owner_cards: list[dict[str, Any]] = []
    sns_auto_items: list[dict[str, Any]] = []
    sns_archived_items: list[dict[str, Any]] = []
    senior_ep_map: dict[str, dict[str, Any]] = {}
    today_public = 0
    today_scheduled = 0
    waiting_gate = 0

    yt_st = yt_view(bot.db, now, tz)
    if isinstance(yt_st, dict) and yt_st.get("kind") == "login":
        sns_owner_cards.append({
            "id": "yt-login-required",
            "channel": "skill",
            "channel_name": "유튜브 받기 계정",
            "account_label": "받기용 버림 계정",
            "platform": "todo",
            "plat": "로그인 필요",
            "status": "실패",
            "status_label": "확인 필요",
            "what": "다시 로그인",
            "title": "유튜브 받기 계정 로그인이 풀렸어요",
            "instruction": "[유튜브 받기 계정] 다시 로그인 필요 · 지금 · 받기용 버림 계정",
            "note": _scrub_emails(str(yt_st.get("why") or "아래 단추로 새 탭에서 로그인해 주세요")),
            "action_url": str(yt_st.get("login_url") or ""),
            "watch_url": "",
            "file_url": "",
            "comment": "",
            "desc": "",
            "tags": [],
            "done": False,
            "gate": True,
            "auto": False,
            "is_login_card": True,
            "actions": [{"kind": "login", "badge": "🔐 로그인 필요", "hint": "받기용 버림 계정으로 다시 로그인", "url": str(yt_st.get("login_url") or "")}],
            "when_text": "지금",
            "hm": "",
        })

    for x in rows:
        acts = item_owner_actions(x, now, tz, done, include_notify_only=False)
        sns_acts = list(acts)

        wurl = watch_url(x)
        w = x.get("when")
        plat_l = str(x.get("platform") or "").lower()
        st = str(x.get("status") or "")
        # channel 이 비어 있어도 오늘·앞으로 수동 업로드나 주인 확인/오류/댓글고정 등 실제 손일은 보관 칸으로 숨기지 않음
        keep_unassigned = (
            x["id"] not in lbs
            and (
                bool(sns_acts)
                or (
                    plat_l in MANUAL_UPLOAD_PLATFORMS
                    and st not in INACTIVE_STATUSES
                    and x.get("gate", True)
                    and (w is None or w >= today.timestamp())
                )
            )
        )
        arch_why = archive_reason(x, now, keep_unassigned=keep_unassigned)
        ch_canon = canonical_channel(x.get("channel"))
        ch_name = channel_label(x.get("channel"))
        acc_label = account_label_for(x.get("channel"), x.get("platform"))
        st_easy = easy_status(st)
        auto_flag = _is_auto_handled(x)
        ep_key, ep_label = _episode_info(x) if ch_canon == "senior" else ("", "")
        is_long_main = ch_canon == "senior" and _is_senior_longform_main(x)
        d = datetime.fromtimestamp(w, tz) if w is not None else None

        enriched = {
            **x,
            "done": x["id"] in done,
            "lb": x["id"] in lbs,
            "auto": auto_flag,
            "watch_url": wurl,
            "channel_canon": ch_canon,
            "channel_name": ch_name,
            "account_label": acc_label,
            "status_label": st_easy,
            "note": _scrub_emails(str(x.get("note") or "")),
            "upload_note": _scrub_emails(str(x.get("upload_note") or "")),
            "instruction": build_instruction(x, sns_acts, tz),
            "archived": bool(arch_why),
            "archive_reason": arch_why,
            "episode_key": ep_key,
            "episode_label": ep_label,
            "is_longform_main": is_long_main,
            "actions": [{"kind": a["kind"], "badge": a["badge"], "hint": _scrub_emails(a["hint"]), "url": a["url"]} for a in acts],
            "sns_actions": [{"kind": a["kind"], "badge": a["badge"], "hint": _scrub_emails(a["hint"]), "url": a["url"]} for a in sns_acts],
            "when_text": f"{d.month}/{d.day}({WEEK[d.weekday()]}) {d:%H:%M}" if d else "날짜 미정",
            "hm": f"{d:%H:%M}" if d else "",
        }

        # ── 1) SNS 숏폼/롱폼 정리 분류 ──
        is_manual_sns = (
            (not arch_why)
            and x["id"] not in lbs
            and (
                bool(sns_acts)
                or (
                    plat_l in MANUAL_UPLOAD_PLATFORMS
                    and st not in INACTIVE_STATUSES
                    and x.get("gate", True)
                )
            )
        )
        if arch_why:
            sns_archived_items.append(enriched)
        elif ch_canon == "senior":
            ep_bucket = senior_ep_map.setdefault(
                ep_key or "ep0",
                {"episode_key": ep_key or "ep0", "label": ep_label or "기타 편", "main": None, "shorts": []},
            )
            if is_long_main and ep_bucket["main"] is None:
                ep_bucket["main"] = enriched
            elif st != "보류" or is_manual_sns:
                ep_bucket["shorts"].append(enriched)
            if is_manual_sns:
                sns_owner_cards.append(enriched)
            else:
                sns_auto_items.append(enriched)
        else:
            if is_manual_sns:
                sns_owner_cards.append(enriched)
            else:
                sns_auto_items.append(enriched)

        # ── 2) 기존 할일 탭·호환 groups 유지 ──
        if w is not None and w < today.timestamp():
            if w < lo_ts and not acts:
                continue
            key = "past"
        elif w is None:
            key = "today" if plat_l == "todo" and acts else "later"
        else:
            key = next((k for k, _, e in edges[1:4] if w < e.timestamp()), "later")

        if key == "today" and plat_l != "todo":
            if st in ("공개", "완료"):
                today_public += 1
            elif x.get("gate", True) and auto_flag and st in ("대기", "보냄"):
                today_scheduled += 1
            elif x.get("gate") is False:
                waiting_gate += 1
        elif key == "tomorrow" and x.get("gate") is False:
            waiting_gate += 1

        groups[key].append(enriched)
        if acts and x["id"] not in lbs:
            action_cards.append(enriched)
            if x["id"] not in todo_seen:
                todo_seen.add(x["id"])
                todo_items.append(enriched)
        elif x["id"] not in lbs and x["id"] not in done and _needs_manual_upload_todo(x, lo_ts, hi_ts):
            if x["id"] not in todo_seen:
                todo_seen.add(x["id"])
                todo_items.append(enriched)

    for g in groups.values():
        for x in g:
            x.pop("order", None)
    for lst in (todo_items, sns_owner_cards, sns_auto_items, sns_archived_items):
        for x in lst:
            x.pop("order", None)

    def _ep_num(item: dict[str, Any]) -> tuple[int, str]:
        m = re.search(r"(\d+)", str(item.get("episode_key") or ""))
        return (-(int(m.group(1)) if m else -1), str(item.get("episode_key") or ""))

    longform_episodes = sorted(senior_ep_map.values(), key=_ep_num)
    calendar_7d = _build_calendar_7d(rows, today, tz, now)

    sum_parts: list[str] = []
    if today_public:
        sum_parts.append(f"오늘 공개 {today_public}")
    if today_scheduled:
        sum_parts.append(f"자동 예약 {today_scheduled}")
    if waiting_gate:
        sum_parts.append(f"검수 중 {waiting_gate}")
    auto_summary = {
        "today_public": today_public,
        "today_scheduled": today_scheduled,
        "waiting_gate": waiting_gate,
        "line": " · ".join(sum_parts),
    }

    state = c.get("state") or "wait"
    at = c.get("at")
    err = None
    if state == "down":
        err = "쇼츠 서버 응답 없음" + (f" — {datetime.fromtimestamp(at, tz):%m/%d %H:%M} 목록을 보여 줘요" if at else "")
    elif state == "wait":
        err = "쇼츠 서버 일정을 읽는 중이에요 (10분마다)"
    base = (YT_BASE or "").rstrip("/")
    return {"ok": state == "ok", "state": state, "err": err, "yt": yt_st, "empty": state == "none" or not rows,
            "inbox_url": f"{base}/inbox.html" if base else "",
            "upload_url": f"{base}/upload.html" if base else "",
            "owner_actions": action_cards,
            "todo_items": todo_items,
            "auto_summary": auto_summary,
            "published_24h": published(all_items, now, tz),
            "sns_view": {
                "calendar_7d": calendar_7d,
                "owner_cards": sns_owner_cards,
                "auto_items": sns_auto_items,
                "archived_items": sns_archived_items,
                "longform_episodes": longform_episodes,
            },
            "groups": [{"key": k, "label": lab, "items": groups[k]} for k, lab, _ in edges[1:] + edges[:1] if groups[k]],  # 지난 것은 맨 아래
            "todo": count(bot, now, lookbook)}


def count(bot: Any, now: float, lookbook: dict[str, Any] | None = None) -> int:
    """'지금 할 일' 수: 진짜 주인 손 필요 항목(확인/결정·오류·저작권·수동 올리기만 · 고정댓글/자동 유튜브 제외)."""
    tz = _tz(bot)
    today = _day(now, tz)
    lo, hi = (today - timedelta(days=PAST_DAYS)).timestamp(), (today + timedelta(days=1)).timestamp()
    done, lbs = done_ids(bot.db), _lb_ids(lookbook)
    todo_ids: set[str] = set()
    for x in cache(bot.db).get("items") or []:
        rid = x.get("id")
        if not rid or rid in done or rid in lbs:
            continue
        acts = item_owner_actions(x, now, tz, done, include_notify_only=False)
        if acts:
            todo_ids.add(rid)
            continue
        if _needs_manual_upload_todo(x, lo, hi):
            todo_ids.add(rid)
    return len(todo_ids)


def todo_item(bot: Any, now: float, goto: Any, lookbook: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """할 일 한 줄 '숏폼·롱폼 올리기 N' (없으면 None · 고정댓글 알림 전용 및 자동 유튜브 제외)."""
    n = count(bot, now, lookbook)
    if not n:
        return None
    tz = _tz(bot)
    done = done_ids(bot.db)
    acts = owner_actions(cache(bot.db).get("items") or [], done, now, tz, include_notify_only=False)
    if acts:
        counts: dict[str, int] = {}
        for a in acts:
            k = a["kind"]
            counts[k] = counts.get(k, 0) + 1
        summary = " · ".join(f"{_KIND_SHORT.get(k, '확인')} {cnt}" for k, cnt in counts.items())
        status = f"{summary} — 숏폼 탭에서 바로 처리하고 체크"
        urgent = any(a["kind"] in ("upload_error", "owner_todo", "claim_check") for a in acts)
    else:
        status = "직접 올릴 영상 · 파일 받기 → 앱에서 올리고 체크"
        urgent = False
    return {"iid": TODO_IID, "src": "blog", "blog": "", "kind": "uploads", "sev": "todo", "urgent": urgent,
            "title": f"숏폼·롱폼 올리기 {n}", "status": status,
            "since": None, "expires_at": None, "primary": goto("보기", "#/sns/shorts"), "more": [], "detail": {"lines": []}}
