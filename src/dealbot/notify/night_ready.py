"""오늘 밤 할 일 한 번에 — 저녁 앱 푸시 알림 한 통 (주인 12/02 '내일 글 모두 준비되면 앱 알림 한 번' →
주인 01/01 '매일 밤 블로그 글 올릴 시간에 내가 해야 할 것을 전부 한 번에 — 유튜브 고정 댓글·롱폼↔숏폼 연결까지, 로그인된 모든 기기로').

주인 책갈피 시간은 밤 20:30~21:00 (데런픽 → 라커룸 → 트로트 '하루치 한 번에' · 데런픽 드라마 글이 21:10 부터 그날 밤 칸이라 9시 전에 데런픽 먼저).
매일 20:25~23:30 (앱 시간대) 1분 일에서 확인 — 하루 딱 한 번 (kv night_ready:day):
1. Blog-Auto 기록 파일이 오늘 날짜이고 신선(45분 안)할 때 세 블로그의 '바로 예약 가능한 글(autopub.ready)' 수와 내일 예약 넣은 수를 센다.
2. 보내는 때:
   - 20:25(START) 에 준비된 글이 1편 이상이면 바로.
   - 0편이면 21:00(WAIT_TO) 까지 기다림 (그 사이 준비되면 바로) → 21:00 에 현황으로 한 통 (기록 파일이 낡았으면 '블로그 현황 못 읽음').
   - 블로그는 할 일이 없는 날 (이미 내일 예약까지 다 넣음 · 주말 쉼): 쇼츠·그 밖 할 일이 있으면 20:25 에 보내고, 쇼츠 목록을 못 읽었으면
     21:00 에 보내고, 아무것도 없으면 보내지 않고 day 만 적음 (예전 '이미 다 예약한 날은 조용히' 그대로).
3. 본문 (웹 푸시 본문은 120자까지 — router.push_event): ① 블로그 '데런픽 n편 → 라커룸 n편 → 트로트 n편 (9시 전에 데런픽 먼저)'
   ② 쇼츠 '고정 댓글 n개 · 롱폼↔숏폼 연결 n개 · 좋아요 n개 · 답할 것 n개' (0 인 것은 뺌 · 쇼츠 총괄 6 의 link/state.json 을 dashboard/shtodo 로 읽기만 —
   todo 칸 k 'pin'·'rel' 로 묶고 없으면 글자('고정'·'관련·연결·롱폼·숏폼')로 · 좋아요는 '눌렀어요' 뺀 것 · 못 읽으면 '쇼츠 할 일 못 읽음(대시보드에서 확인)')
   ③ 그 밖 대시보드 할 일 n개 (routine 의 이웃·SNS 줄 중 안 한 것 + 에이블리 링크 요청 — 블로그 하루치(발행·예약)와 쇼츠는 뺌).
   누르면 대시보드 할 일 탭 (/dashboard/#/todo). 줄이 길면 짧은 말로 바꾸고 그래도 길면 뒤쪽 괄호부터 뺀다.
4. 기기 0대·일시 오류면 day 를 적지 않고 10분마다 23:30 까지 재시도. 한 대 이상 가면 kv night_ready:sent = 날짜
   (notify/stats_remind 가 그날 21:30 통계 알림을 빼고 23:00 에 아직 안 온 블로그가 있을 때만 한 번).
   할 일 줄·카톡 없음 — 대시보드 앱 웹 푸시 1통만 (router 가 push_subs 의 모든 기기로).
"""
from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard import autopub
from dealbot.dashboard import routine as routine_mod

log = logging.getLogger(__name__)

KV_DAY = "night_ready:day"
KV_TRIED = "night_ready:tried"
KV_SENT = "night_ready:sent"  # 한 대 이상 실제로 간 날 — notify/stats_remind 가 읽음
START = (20, 25)      # 주인 01/01 — 책갈피 20:30 바로 전 (autopub.NIGHT_FROM 20:00 하루치 모드 안)
WAIT_TO = (21, 0)     # 준비된 글이 0편이면 여기까지 기다렸다가 현황으로
LAST = (23, 30)       # 이때까지 못 보냈으면 그날은 그만
RETRY_EVERY = 600     # 기기 0대·전송 실패 시 10분마다 재시도
FRESH_MAX_MIN = 45    # Blog-Auto 기록 파일 신선도 상한 (분)
BODY_MAX = 120        # router.push_event 가 자르는 길이
BLOGS = ("hotdeal", "issue", "finance")
ORDER = ("issue", "hotdeal", "finance")  # 주인 01/01 책갈피 순서 — 데런픽 → 라커룸 → 트로트
NAMES = {"hotdeal": "라커룸", "issue": "데런픽", "finance": "트로트"}
DEFAULT_TARGETS = {"hotdeal": 6, "issue": 5, "finance": 4}
OTHER_GROUPS = ("이웃", "SNS")  # routine 줄 중 블로그 하루치(발행·예약)가 아닌 것
URL = "/dashboard/#/todo"
TAG = "night-ready"
_NUMS = "①②③④"


def _active_targets(bot: Any) -> dict[str, int]:
    """켜져 있는 블로그별 내일 목표 편수. 일시정지(paused)이거나 채널 없이 blog_off 인 블로그만 제외."""
    out = dict(DEFAULT_TARGETS)
    try:
        dash = getattr(bot, "dashboard", None)
        state = getattr(dash, "state", None)
        exp = state._export() if state is not None and hasattr(state, "_export") else None  # noqa: SLF001
        v2 = getattr(exp, "v2", None) if exp is not None else None
        blogs = ((v2.get("status") or {}).get("blogs") or {}) if isinstance(v2, dict) else {}
        for b in list(out):
            meta = blogs.get(b)
            if isinstance(meta, dict) and (meta.get("paused") or (meta.get("blog_off") and not meta.get("channel"))):
                out.pop(b, None)
    except Exception:  # noqa: BLE001
        pass
    return out or dict(DEFAULT_TARGETS)


def _stale_building(rv: dict[str, Any], blogs: set[str]) -> int:
    """아직 붙여넣기 묶음을 만드는 중인 글 수(paste.stale=True · 미완료 · 발행/예약 줄)."""
    n = 0
    for s in rv.get("slots") or []:
        for i in s.get("items") or []:
            if i.get("group") not in autopub.GROUPS or i.get("done") or i.get("blog") not in blogs:
                continue
            p = i.get("paste")
            if isinstance(p, dict) and p.get("stale"):
                n += 1
    return n


def _weekend_paused(rv: dict[str, Any]) -> bool:
    """주말 쉼 안내가 있으면 내일 글 준비 알림을 보내지 않는다."""
    rests = rv.get("rests") or []
    return any("주말 쉼" in str(r) for r in rests)


def status_summary(
    bot: Any,
    now: float,
    tz: ZoneInfo,
    *,
    rv: dict[str, Any] | None = None,
    targets: dict[str, int] | None = None,
) -> dict[str, Any]:
    """지금 시점의 블로그별 준비 편수·예약 완료 편수·목표 달성 여부 계산."""
    rv = routine_mod.view(bot, now) if rv is None else rv
    empty = {"fresh": False, "why": "old", "ready": {}, "ahead": {}, "targets": {}, "total_ready": 0, "total_ahead": 0, "stale": 0, "all_met": False}
    if not isinstance(rv, dict) or not rv.get("today"):
        return empty
    age = rv.get("age_min")
    if isinstance(age, (int, float)) and age > FRESH_MAX_MIN:
        return empty
    if _weekend_paused(rv):
        return {**empty, "why": "weekend"}

    tmap = dict(targets) if targets is not None else _active_targets(bot)
    ap = autopub.today(bot.db, now, tz, rv)
    ap_by = ap.get("by") if isinstance(ap, dict) else {}

    ready_counts: dict[str, int] = {}
    ahead_counts: dict[str, int] = {}
    for b in BLOGS:
        if b not in tmap:
            continue
        row = ap_by.get(b) if isinstance(ap_by, dict) else None
        ready_counts[b] = int((row or {}).get("ready") or 0)
        ahead_counts[b] = int((row or {}).get("ahead") or 0)

    stale = _stale_building(rv, set(tmap))
    all_met = bool(tmap) and all(ready_counts.get(b, 0) + ahead_counts.get(b, 0) >= need for b, need in tmap.items())
    return {
        "fresh": True,
        "why": "",
        "ready": ready_counts,
        "ahead": ahead_counts,
        "targets": tmap,
        "total_ready": sum(ready_counts.values()),
        "total_ahead": sum(ahead_counts.values()),
        "stale": stale,
        "all_met": all_met,
    }


def other_todo(rv: Any) -> dict[str, int]:
    """그 밖 대시보드 할 일 — 오늘 목록의 이웃·SNS 줄 중 안 한 것 + 에이블리 링크 요청 (블로그 하루치·쇼츠 뺌). 오늘 목록이 아니면 {}."""
    if not isinstance(rv, dict) or not rv.get("today"):
        return {}
    out: dict[str, int] = {}
    for s in rv.get("slots") or []:
        for i in s.get("items") or []:
            g = i.get("group")
            if g in OTHER_GROUPS and not i.get("done"):
                out[g] = out.get(g, 0) + 1
    ably = rv.get("ably")
    n = ably.get("n") if isinstance(ably, dict) else 0
    if isinstance(n, int) and not isinstance(n, bool) and n > 0:
        out["링크 요청"] = n
    return out


def _todo_kind(t: dict[str, Any]) -> str:
    """쇼츠 할 일 한 칸의 종류 — k 칸('pin'·'rel')이 먼저, 없거나 모르는 값이면 글자로."""
    k = str(t.get("k") or "")
    if k in ("pin", "rel"):
        return k
    label = str(t.get("label") or "")
    if "고정" in label:
        return "pin"
    if any(w in label for w in ("관련", "연결", "롱폼", "숏폼", "재생목록")):
        return "rel"
    return "etc"


def shorts_counts(v: Any) -> dict[str, int] | None:
    """shtodo.view(+with_likes) 몸 → {pin, rel, etc, like, ask} (안 한 것만). 목록을 못 읽었으면 None."""
    if not isinstance(v, dict) or v.get("ok") is not True:
        return None
    c = {"pin": 0, "rel": 0, "etc": 0, "like": 0, "ask": 0}
    for it in v.get("items") or []:
        for t in (it.get("todo") if isinstance(it, dict) else None) or []:
            if isinstance(t, dict) and not t.get("done"):
                c[_todo_kind(t)] += 1
    c["like"] = len(v.get("likes") or [])
    c["ask"] = len(v.get("ask") or [])
    return c


_SHORTS_LABELS = (  # (칸, 긴 말, 짧은 말)
    ("pin", "고정 댓글", "고정댓글"),
    ("rel", "롱폼↔숏폼 연결", "연결"),
    ("like", "좋아요", "좋아요"),
    ("ask", "답할 것", "답할 것"),
    ("etc", "그 밖", "그 밖"),
)


def _blog_line(info: dict[str, Any], short: bool) -> str:
    if not info.get("fresh"):
        if info.get("why") == "weekend":
            return "블로그: 주말 쉼"
        return "블로그 현황 못 읽음(대시보드에서 확인)"
    ready = info.get("ready") or {}
    parts = [f"{NAMES[b]} {ready[b]}편" for b in ORDER if ready.get(b)]
    if parts:
        tip = ""
        if ready.get("issue"):  # 데런픽 드라마 글이 21:10 부터 그날 밤 칸 — 9시 전에 데런픽 먼저 (주인 01/01)
            tip = " (9시 전 데런픽 먼저)" if short else " (9시 전에 데런픽 먼저)"
        return " → ".join(parts) + tip
    if info.get("total_ahead"):
        return "블로그: 내일 예약 다 넣음 ✓"
    return "블로그: 아직 준비된 글 없음"


def _shorts_line(sc: dict[str, int] | None, short: bool) -> str:
    if sc is None:
        return "쇼츠 할 일 못 읽음(대시보드에서 확인)"
    bits = [f"{(sl if short else ll)} {sc[k]}" + ("" if short else "개") for k, ll, sl in _SHORTS_LABELS if sc.get(k)]
    return ("쇼츠: " + " · ".join(bits)) if bits else ""


def _other_line(other: dict[str, int], detail: bool) -> str:
    n = sum(other.values())
    if not n:
        return ""
    names = "·".join(k for k in other)
    return f"그 밖 할 일 {n}개" + (f" ({names})" if detail else "")


def message(info: dict[str, Any], sc: dict[str, int] | None, other: dict[str, int]) -> tuple[str, str]:
    """앱 푸시 제목(한 줄)·본문(번호 붙은 줄 · 120자 안 — 길면 짧은 말 → 괄호 뺌)."""
    total = int(info.get("total_ready") or 0)
    if total and info.get("all_met"):
        title = "🌙 오늘 밤 할 일 — 내일 글 다 준비됐어요"
    elif total:
        title = f"🌙 오늘 밤 할 일 — 내일 글 {total}편 준비"
    else:
        title = "🌙 오늘 밤 할 일 한 번에"
    body = ""
    for short, detail in ((False, True), (True, True), (True, False)):
        lines = [x for x in (_blog_line(info, short), _shorts_line(sc, short), _other_line(other, detail)) if x]
        body = "\n".join(f"{_NUMS[i]} {x}" for i, x in enumerate(lines))
        if len(body) <= BODY_MAX:
            break
    return title, body[:BODY_MAX]


async def _shorts(bot: Any, now: float, tz: ZoneInfo) -> dict[str, int] | None:
    """쇼츠 총괄 6 목록 (dashboard/shtodo — 고정 주소 · 2분 기억 · 읽기만) → 종류별 수. 못 읽으면 None."""
    try:
        from dealbot.dashboard import shtodo

        v = await shtodo.view(tz, now)
        return shorts_counts(shtodo.with_likes(bot.db, v, now))
    except Exception as e:  # noqa: BLE001 — 쇼츠 서버가 이상해도 블로그 줄은 보냄
        log.info("night ready shorts read failed: %s", type(e).__name__)
        return None


async def check(
    bot: Any,
    now: float | None = None,
    *,
    view_fn: Any = None,
    targets: dict[str, int] | None = None,
    shorts_fn: Any = None,
) -> str | None:
    """1분 일에서 호출. 푸시를 보냈으면 한 줄 요약, 아니면 None. shorts_fn(bot, now, tz) — 시험이 바꿔 끼움 (awaitable 또는 값)."""
    router = getattr(bot, "router", None)
    if router is None:
        return None
    now = time.time() if now is None else now
    tz = ZoneInfo(bot.settings.app.timezone)
    t = datetime.fromtimestamp(now, tz)
    hm = (t.hour, t.minute)
    if hm < START or hm >= LAST:
        return None
    day = t.strftime("%Y-%m-%d")
    if bot.db.kv_get(KV_DAY) == day:
        return None
    try:
        tried = float(bot.db.kv_get(KV_TRIED) or 0)
    except ValueError:
        tried = 0.0
    if 0 <= now - tried < RETRY_EVERY:
        return None

    rv = view_fn(bot, now) if view_fn is not None else routine_mod.view(bot, now)
    info = status_summary(bot, now, tz, rv=rv, targets=targets)
    late = hm >= WAIT_TO
    blog_idle = (info["fresh"] and info["total_ready"] == 0 and info["total_ahead"] >= 1) or info.get("why") == "weekend"
    if not info["fresh"] and info.get("why") != "weekend" and not late:
        return None  # 기록 파일이 낡음 — 21:00 까지 새로 오기를 기다림
    if info["fresh"] and info["total_ready"] == 0 and not blog_idle and not late:
        return None  # 아직 0편 — 21:00 까지 기다림 (그 사이 준비되면 바로)

    async def _sc() -> dict[str, int] | None:
        if shorts_fn is None:
            return await _shorts(bot, now, tz)
        r = shorts_fn(bot, now, tz)
        return (await r) if hasattr(r, "__await__") else r

    sc = await _sc()
    other = other_todo(rv)
    if blog_idle:
        has_more = bool(sum(other.values())) or bool(sc and sum(sc.values()))
        if not has_more:
            if sc is not None:
                bot.db.kv_set(KV_DAY, day)  # 블로그도 쇼츠도 할 일 없음 — 오늘은 조용히 끝
                return None
            if not late:
                return None  # 쇼츠 목록을 못 읽음 — 21:00 에 현황으로

    bot.db.kv_set(KV_TRIED, str(now))
    title, body = message(info, sc, other)
    try:
        sent = int(await router.push_event(title, body, url=URL, tag=TAG) or 0)
    except Exception as e:  # noqa: BLE001 — 10분 뒤 재시도 (23:30 까지)
        log.info("night ready push failed: %s", type(e).__name__)
        return None
    log.info("night ready alert: %s — pushed to %d device(s)", body.replace("\n", " / "), sent)
    if sent < 1:
        return None
    bot.db.kv_set(KV_DAY, day)
    bot.db.kv_set(KV_SENT, day)
    return f"{body} (알림 {sent}대)"


def sent_today(db: Any, now: float, tz: ZoneInfo) -> bool:
    """오늘 밤 할 일 알림이 기기 한 대 이상에 갔는지 (notify/stats_remind 가 씀)."""
    return db.kv_get(KV_SENT) == datetime.fromtimestamp(now, tz).strftime("%Y-%m-%d")
