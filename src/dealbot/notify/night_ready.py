"""내일 올릴 글 모두 준비 완료 저녁 앱 푸시 알림 (주인 12/02 — "다음 날 올릴 글이 모두 준비되면 대시보드로 앱 알림 한번 보내주라. 그럼 세팅해놓고 잘게").

매일 20:00~23:30 (앱 시간대 · autopub 하루치 모드 시작 시각과 같음) 1분 일에서 확인:
1. Blog-Auto 기록 파일이 오늘 날짜이고 신선(45분 안)할 때, 세 블로그(라커룸 6 · 데런픽 5 · 트로트 4)의
   '바로 예약 가능한 글(autopub.ready)' 수와 이미 내일 예약 넣은 수(autopub.today ahead)를 센다.
2. 발송 조건 (하루 딱 한 번 · kv night_ready:day):
   - 세 블로그 모두 목표 편수에 도달했고(ready + ahead >= 목표), 아직 예약할 글이 1편 이상 있으며,
     만드는 중인 묶음(paste.stale)이 0건(또는 21:40 이후)이면 즉시 발송.
   - 22:00(DEADLINE)까지 목표 일부가 모자라더라도(예: 사진/검수 지연) 준비된 글이 1편 이상 있으면
     주인이 계속 기다리지 않도록 22:00에 현황으로 한 통 발송.
3. 이미 오늘 밤 세 블로그를 전부 예약 끝냈으면(ahead >= 1 이고 남은 ready == 0) 알리지 않고 day 만 기록.
4. 기기 0대·일시 오류면 day 를 적지 않고 10분마다 23:30 까지 재시도 (notify/stats_remind.py 와 같은 안전 패턴).
   할 일 줄·카톡 없음 — 대시보드 앱 웹 푸시 1통만.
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
START = (20, 0)       # autopub.NIGHT_FROM 과 동일 (하루치 예약 모드 시작)
STALE_GRACE = (21, 40)  # 이 시각 뒤에는 목표를 이미 다 채웠으면 여분 stale 글 1건 때문에 알림을 미루지 않음
DEADLINE = (22, 0)    # 21:30 마감 + 30분 여유 — 일부 모자라도 잠들기 전에 1회 알림
LAST = (23, 30)       # 이때까지 못 보냈으면 그날은 그만
RETRY_EVERY = 600     # 기기 0대·전송 실패 시 10분마다 재시도
FRESH_MAX_MIN = 45    # Blog-Auto 기록 파일 신선도 상한 (분)
BLOGS = ("hotdeal", "issue", "finance")
NAMES = {"hotdeal": "라커룸", "issue": "데런픽", "finance": "트로트"}
DEFAULT_TARGETS = {"hotdeal": 6, "issue": 5, "finance": 4}
URL = "/dashboard/#/todo"
TAG = "night-ready"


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
    if not isinstance(rv, dict) or not rv.get("today"):
        return {"fresh": False, "ready": {}, "ahead": {}, "targets": {}, "total_ready": 0, "total_ahead": 0, "stale": 0, "all_met": False}
    age = rv.get("age_min")
    if isinstance(age, (int, float)) and age > FRESH_MAX_MIN:
        return {"fresh": False, "ready": {}, "ahead": {}, "targets": {}, "total_ready": 0, "total_ahead": 0, "stale": 0, "all_met": False}
    if _weekend_paused(rv):
        return {"fresh": False, "ready": {}, "ahead": {}, "targets": {}, "total_ready": 0, "total_ahead": 0, "stale": 0, "all_met": False}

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
        "ready": ready_counts,
        "ahead": ahead_counts,
        "targets": tmap,
        "total_ready": sum(ready_counts.values()),
        "total_ahead": sum(ahead_counts.values()),
        "stale": stale,
        "all_met": all_met,
    }


def message(ready_counts: dict[str, int], *, all_met: bool) -> tuple[str, str]:
    """앱 푸시 제목(≤40자)·본문(≤120자)."""
    total = sum(ready_counts.values())
    parts = " · ".join(f"{NAMES[b]} {ready_counts[b]}" for b in BLOGS if b in ready_counts)
    if all_met:
        return "내일 올릴 글 모두 준비됐어요", f"{parts} (총 {total}편) — 지금 '한 번에' 예약하고 주무세요"
    return f"내일 올릴 글 준비 완료 (총 {total}편)", f"{parts} — 지금 '한 번에' 예약하고 주무세요"


async def check(
    bot: Any,
    now: float | None = None,
    *,
    view_fn: Any = None,
    targets: dict[str, int] | None = None,
) -> str | None:
    """1분 일에서 호출. 푸시를 보냈으면 한 줄 요약, 아니면 None."""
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
    if not info["fresh"]:
        return None

    # 이미 오늘 밤 예약까지 다 마친 상태면 조용히 오늘 끝으로 표시
    if info["total_ready"] == 0:
        if info["total_ahead"] >= 1:
            bot.db.kv_set(KV_DAY, day)
        return None

    should_fire = False
    if info["all_met"] and (info["stale"] == 0 or hm >= STALE_GRACE):
        should_fire = True
    elif hm >= DEADLINE:
        should_fire = True

    if not should_fire:
        return None

    bot.db.kv_set(KV_TRIED, str(now))
    title, body = message(info["ready"], all_met=info["all_met"])
    try:
        sent = int(await router.push_event(title, body, url=URL, tag=TAG) or 0)
    except Exception as e:  # noqa: BLE001 — 10분 뒤 재시도 (23:30 까지)
        log.info("night ready push failed: %s", type(e).__name__)
        return None
    log.info("night ready alert: %s — pushed to %d device(s)", body, sent)
    if sent < 1:
        return None
    bot.db.kv_set(KV_DAY, day)
    return f"{body} (알림 {sent}대)"
