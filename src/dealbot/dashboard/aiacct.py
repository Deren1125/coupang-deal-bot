"""AI 계정 칸 (주인 12/19 16:38 — '공급자별로 묶고 계정마다 카드: 남은 크레딧·크레딧 만료·세션 만료·7일 사용률 막대').

연결 탭의 칸 (static/aiacct.js · 바로 가기 #/connect/ai). 같은 블로그 서버의 파일만 읽는다 (네트워크·AI 호출·로그인 0):

카드와 읽는 곳 (모두 없어도 됨 — 없으면 '정보 없음')
  Claude 구독   Blog-Auto 활동 기록(settings.dashboard.blogauto_metrics_path = var/metrics/blogauto.json)의 ai_cost 칸
                (Blog-Auto ai_cost.summary — account_week_util_pct·resets_at·util_at·cli_resting·limit_until · 대시보드가 이미 읽는 파일)
  Claude API    API 크레딧 장부 ~/.local/share/api-credit/YYYY-MM.jsonl (api_credit.ledger_dir — 두 프로그램 합계) +
                Blog-Auto config/issue.yaml llm.api_credit {month_limit_usd, sprint_days, grants, day_boost} (읽기만 · 계산은 Blog-Auto 와 같게)
  ChatGPT/Codex ~/codex-hub/status.json (10분마다 갱신 — 칸 이름이 달라도 아는 것만 골라 읽음) → 없으면 가장 새 ~/.codex/sessions/**/*.jsonl 의
                rate_limits · 구독 끝나는 날은 주인 손 입력
  Google        api_credit.GOOGLE_PAID_OFF (주인 12/18 쉼) · 장부의 Gemini 줄 · YouTube Data API 는 무료 할당량
  ElevenLabs·Typecast  쇼츠 서버 값이라 여기선 못 읽음 → 주인 손 입력 ('쇼츠 서버 값 — 손 입력')
  Muse·피클  손 입력
  Antigravity   늘 보임 (주인 12/19 '넣어'). 자동: Blog-Auto 공유 보드 board.md 의 AG 줄 — 마지막으로 일한 시각·무슨 일·맡겨 둔 일 수.
                Blog-Auto 저장소 = 활동 기록 경로의 부모 중 .git 이 있는 곳 (없으면 ~/Blog-Auto) → 읽기만
                `git -C <repo> show origin/ops-board:board.md` (fetch 없음 · 5초 · 10분 기억 — 받아 오기는 multi.py·Blog-Auto 가 함).
                손 입력: 남은 사용량 %·초기화 시각·쓰는 모델
  손 입력 카드는 모두 '○일 전 적음' 도장 (저장 시각 _at) — 7일 넘은 값은 흐리게.

하지 않는 것: 로그인 열기·다시 로그인·명령 실행(codex login status 등)·키/토큰/쿠키 값 출력. 세션이 끝났으면 '세션 만료됨' + '다시 로그인'
  단추는 주인이 직접 하는 길(안내 글·연결 탭 로그인 관리)만 보여 준다 (주인 10/26 '서버 로그인 반복 금지').

API (모두 /dashboard 로그인 아래)
  GET  /dashboard/api/aiacct/state  → {groups:[{provider, cards:[…]}], at} (60초 기억)
  POST /dashboard/api/aiacct/save   {card, values:{칸: 값|null}} — 같은 사이트 + X-Dash-Token · kv aiacct:manual (카드마다 저장 시각 _at)
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import re
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dealbot import api_credit

log = logging.getLogger(__name__)

API_PREFIX = "/dashboard/api/aiacct"
STATE_PATH = API_PREFIX + "/state"
SAVE_PATH = API_PREFIX + "/save"
KV_MANUAL = "aiacct:manual"
CACHE_S = 60.0
BODY_MAX = 4096
KST = ZoneInfo("Asia/Seoul")
METRICS_MAX = 4_000_000
STATUS_MAX = 1_000_000
YAML_MAX = 2_000_000
SESS_TAIL = 512 * 1024
STALE_H = 24
BOARD_CACHE_S = 600.0
BOARD_TIMEOUT_S = 5.0
BOARD_MAX = 2_000_000
BOARD_REFS = ("origin/ops-board", "ops-board")
SUMMARY_MAX = 80
MANUAL_OLD_DAYS = 7
TEXT_MAX = 40
CODEX_STALE_H = 2
DAY_CAP_MAX_SHARE = 0.15  # Blog-Auto api_credit.DAY_CAP_MAX_SHARE 와 같게
SPRINT_DAYS = 5
TYPECAST_FREE = 15000
NO_STORE = {"Cache-Control": "no-store"}

KIND_LABEL = {"api": "API", "sub": "구독", "free": "무료 요금제"}
SHORTS_NOTE = "쇼츠 서버 값 — 손 입력"
_LEFT = ("left", "남은 양", "num")
_TOTAL = ("total", "전체 양", "num")
_RESET = ("reset", "다음 초기화", "date")
_SESSION = ("session_end", "로그인 만료", "date")
MANUAL: dict[str, list[tuple[str, str, str]]] = {
    "chatgpt": [("sub_end", "구독 끝나는 날", "date")],
    "elevenlabs": [("left", "남은 크레딧(글자)", "num"), ("total", "한 달 전체", "num"), _RESET],
    "typecast": [("left", "남은 글자", "num"), _RESET],
    "muse": [("left", "남은 토큰", "num"), _TOTAL, _RESET, _SESSION],
    "pickle": [("left", "남은 토큰", "num"), _TOTAL, _RESET, _SESSION],
    "antigravity": [("left_pct", "남은 사용량 %", "pct"), ("reset", "초기화 시각", "date"), ("model", "쓰는 모델", "text")],
}
SAVED_AT = "_at"  # 카드마다 마지막으로 손 입력을 저장한 시각 (한국 시각 ISO)
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?$")
# 값이 비밀처럼 보이면 내보내지 않는다 (status.json 등에서 글을 옮길 때 — 키·토큰 꼴)
_SECRETISH = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{10,}|eyJ[A-Za-z0-9_-]{10,}|gh[pousr]_[A-Za-z0-9]{10,}|xox[abp]-|"
                        r"[A-Za-z0-9_-]{32,}|bearer\s)", re.I)


# ── 작은 도움 ─────────────────────────────────────────────

def _num(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, str):
        v = v.strip().rstrip("%").replace(",", "")
        if not v:
            return None
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _safe_text(v: Any, n: int = 60) -> str:
    s = " ".join(str(v or "").split())[:n]
    return "" if not s or _SECRETISH.search(s) else s


def naive_now(now: float) -> datetime:
    """장부·설정 시각과 같은 꼴 (서버 시각 = 한국 시각, tz 없음)."""
    return datetime.fromtimestamp(now, KST).replace(tzinfo=None)


def _epoch_to_naive(ts: float) -> datetime | None:
    try:
        return datetime.fromtimestamp(ts, KST).replace(tzinfo=None)
    except (OverflowError, OSError, ValueError):
        return None


def _parse_when(v: Any) -> datetime | None:
    """epoch(초·밀리초) · ISO 글 → tz 없는 한국 시각."""
    n = _num(v) if not isinstance(v, str) or re.fullmatch(r"\s*\d+(\.\d+)?\s*", v) else None
    if n is not None:
        if n > 1e12:
            n /= 1000
        return _epoch_to_naive(n) if n > 1e9 else None
    if isinstance(v, str) and v.strip():
        try:
            dt = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        return dt.astimezone(KST).replace(tzinfo=None) if dt.tzinfo else dt
    return None


def fmt(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return f"{dt:%m/%d}" if (dt.hour, dt.minute) == (0, 0) else f"{dt:%m/%d %H:%M}"


def left_text(dt: datetime | None, now: datetime) -> str:
    """'3일 5시간 남음' · '5시간 12분 남음' · '지남'."""
    if dt is None:
        return ""
    sec = int((dt - now).total_seconds())
    if sec <= 0:
        return "지남"
    d, rem = divmod(sec, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return f"{d}일 {h}시간 남음" if h else f"{d}일 남음"
    if h:
        return f"{h}시간 {m}분 남음" if m else f"{h}시간 남음"
    return f"{max(1, m)}분 남음"


def when(dt: datetime | None, now: datetime) -> dict[str, Any] | None:
    if dt is None:
        return None
    return {"at": dt.isoformat(timespec="minutes"), "text": fmt(dt), "left": left_text(dt, now), "past": dt <= now}


def usage(pct: float | None, label: str, reset: datetime | None, now: datetime) -> dict[str, Any] | None:
    if pct is None:
        return None
    pct = max(0.0, min(100.0, pct))
    return {"pct": round(pct, 1), "label": label, "reset": when(reset, now)}


def card(cid: str, name: str, kind: str, **kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"id": cid, "name": name, "kind": kind, "kind_label": KIND_LABEL[kind], "status": "ok", "note": "",
                            "credit": None, "credit_exp": None, "session": {"state": "unknown", "text": ""}, "usage": None,
                            "lines": [], "badge": None, "source": "", "manual": None, "login": None, "facts": [], "saved": None}
    base.update(kw)
    return base


def _read_json(p: Path, limit: int) -> Any:
    try:
        if not p.is_file() or p.stat().st_size > limit:
            return None
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None


# ── 손 입력 ──────────────────────────────────────────────

def load_manual(db: Any) -> dict[str, dict[str, Any]]:
    try:
        raw = json.loads(db.kv_get(KV_MANUAL) or "{}")
    except (ValueError, TypeError):
        return {}
    return {k: v for k, v in raw.items() if k in MANUAL and isinstance(v, dict)} if isinstance(raw, dict) else {}


def check_value(kind: str, v: Any) -> tuple[Any, str | None]:
    """(저장할 값, 문제) — None·빈 글은 지움(None, None)."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, None
    if kind in ("num", "pct"):
        n = _num(v)
        if n is None or n < 0 or n > 1e10:
            return None, "숫자(0 이상)로 넣어 주세요"
        if kind == "pct" and n > 100:
            return None, "0~100 사이 숫자로 넣어 주세요"
        return (int(n) if n == int(n) else round(n, 2)), None
    if kind == "text":
        if not isinstance(v, str):
            return None, "글로 넣어 주세요"
        t = " ".join(v.split())
        if len(t) > TEXT_MAX or any(ord(ch) < 32 for ch in t) or re.search(r"[<>]", t):
            return None, f"{TEXT_MAX}자 안의 글로 넣어 주세요"
        return t, None
    if not isinstance(v, str) or not (m := _DATE_RE.fullmatch(v.strip())):
        return None, "날짜는 2026-12-31 (또는 2026-12-31T09:00) 꼴로 넣어 주세요"
    y, mo, d, hh, mm = (int(x) if x else 0 for x in m.groups())
    try:
        dt = datetime(y, mo, d, hh, mm)
    except ValueError:
        return None, "없는 날짜예요"
    if not 2024 <= y <= 2100:
        return None, "연도를 확인해 주세요"
    return dt.isoformat(timespec="minutes") if m.group(4) else dt.date().isoformat(), None


def apply_save(manual: dict[str, dict[str, Any]], body: dict[str, Any],
               now: datetime | None = None) -> tuple[dict[str, dict[str, Any]], str | None]:
    """저장 요청 → (새 손 입력, 문제). 모르는 카드·칸·비밀처럼 보이는 값은 거절. 저장하면 그 카드의 _at = now."""
    cid = body.get("card")
    if not isinstance(cid, str) or cid not in MANUAL:
        return manual, "모르는 카드예요"
    kinds = {k: kind for k, _l, kind in MANUAL[cid]}
    # 예전 칸(Antigravity show·left·total 등)은 버린다 — Antigravity 카드는 이제 늘 보임 (주인 12/19)
    cur = {k: v for k, v in (manual.get(cid) or {}).items() if k in kinds or k == SAVED_AT}
    if "show" in body:
        return manual, "카드 보이기·숨기기는 없어졌어요 (Antigravity 카드는 늘 보여요)"
    values = body.get("values")
    if values is not None:
        if not isinstance(values, dict) or len(values) > 8:
            return manual, "값 모양이 달라요"
        for k, v in values.items():
            if k not in kinds:
                return manual, f"모르는 칸이에요 ({str(k)[:20]})"
            if isinstance(v, str) and _SECRETISH.search(v):
                return manual, "키·토큰 같은 값은 넣지 않아요"
            val, problem = check_value(kinds[k], v)
            if problem:
                return manual, problem
            if val is None:
                cur.pop(k, None)
            else:
                cur[k] = val
    else:
        return manual, "바꿀 값이 없어요"
    if any(k != SAVED_AT for k in cur):
        cur[SAVED_AT] = (now or naive_now(time.time())).isoformat(timespec="seconds")
    else:
        cur.pop(SAVED_AT, None)
    out = dict(manual)
    out[cid] = cur
    return out, None


def saved_stamp(at: datetime | None, now: datetime, parts: list[str]) -> dict[str, Any] | None:
    """손 입력 저장 시각 → {at, text, days, old, parts}. '오늘 적음' · 'N시간 전 적음' · 'N일 전 적음' — 7일 넘으면 old (화면이 parts 를 흐리게)."""
    if at is None:
        return None
    sec = max(0, int((now - at).total_seconds()))
    days = sec // 86400
    if days >= 1:
        text = f"{days}일 전 적음"
    elif at.date() == now.date() and sec < 3600:
        text = "오늘 적음"
    else:
        text = f"{max(1, sec // 3600)}시간 전 적음"
    return {"at": at.isoformat(timespec="minutes"), "text": text, "days": days,
            "old": sec > MANUAL_OLD_DAYS * 86400, "parts": parts}


def manual_spec(cid: str, values: dict[str, Any], title: str = "값 고치기") -> dict[str, Any]:
    return {"title": title, "fields": [{"key": k, "label": label, "kind": kind, "value": values.get(k)} for k, label, kind in MANUAL[cid]]}


# ── Claude 구독 (Blog-Auto 활동 기록 ai_cost) ───────────────────

def claude_sub(metrics: dict[str, Any] | None, now: datetime) -> dict[str, Any]:
    c = card("claude_sub", "Claude 구독 (서버 claude CLI)", "sub", source="Blog-Auto 활동 기록 ai_cost (한 시간마다)")
    c["login"] = {"text": "주인이 직접: Termius 로 블로그 서버에 들어가 claude 를 열고 /login (대시보드는 로그인을 열지 않아요)", "href": ""}
    ac = (metrics or {}).get("ai_cost") if isinstance(metrics, dict) else None
    if not isinstance(ac, dict):
        c.update(status="none", note="정보 없음 — Blog-Auto 활동 기록에 ai_cost 칸이 없어요")
        return c
    from dealbot.dashboard.multi import _extract_util_pct

    pct = _num(ac.get("account_week_util_pct"))
    if pct is None:
        pct = _extract_util_pct(ac)[0]
    reset = _parse_when(ac.get("resets_at"))
    c["usage"] = usage(pct, "7일 사용률 (계정 전체)", reset, now)
    if c["usage"] is None:
        c.update(status="none", note="정보 없음 — 7일 사용률을 아직 못 쟀어요")
    at = _parse_when(ac.get("util_at"))
    if at is not None:
        c["lines"].append(f"잰 시각 {fmt(at)}")
        if (now - at).total_seconds() > STALE_H * 3600:
            c["status"] = "stale"
            c["note"] = f"{int((now - at).total_seconds() // 3600)}시간 전 값이에요"
    until = _parse_when(ac.get("limit_until"))
    if until is not None and until > now:
        c["badge"] = {"text": f"한도 쉼 — {fmt(until)} 풀림", "tone": "bad"}
    elif ac.get("cli_resting") is True:
        c["badge"] = {"text": "한도 쉼", "tone": "bad"}
    usd = _num(ac.get("usd_7d"))
    if usd:
        c["lines"].append(f"서버 7일 환산 ≈ ${usd:.0f} (구독이라 실제로 내는 돈 아님)")
    auth = ac.get("cli_auth")
    if auth is False or (isinstance(auth, str) and auth.lower() in ("expired", "revoked", "logged_out")):
        c["session"] = {"state": "expired", "text": "세션 만료됨"}
    else:
        c["session"] = {"state": "unknown", "text": "따로 재는 값 없음 (끊기면 Blog-Auto 가 알림)"}
    return c


# ── Claude API 크레딧 (장부 + Blog-Auto 설정) ──────────────────

def blogauto_root(metrics_path: Path | None) -> Path | None:
    cands: list[Path] = []
    if metrics_path is not None:
        cands += list(metrics_path.parents)[:4]
    cands.append(Path(os.path.expanduser("~/Blog-Auto")))
    return next((p for p in cands if (p / "config" / "issue.yaml").is_file()), None)


def read_plan(root: Path | None) -> dict[str, Any]:
    if root is None:
        return {}
    p = root / "config" / "issue.yaml"
    try:
        if p.stat().st_size > YAML_MAX:
            return {}
        import yaml

        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001 — 설정을 못 읽으면 장부만
        return {}
    got = (raw.get("llm") or {}).get("api_credit") if isinstance(raw, dict) and isinstance(raw.get("llm"), dict) else None
    return got if isinstance(got, dict) else {}


def parse_grants(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Blog-Auto api_credit.parse_plan 과 같은 기간 셈: 기간 = 앞 몫 만료 ~ 이 몫 만료 (첫 몫은 받은 날 · 없으면 만료 31일 전)."""
    out = []
    for g in raw.get("grants") or []:
        if not isinstance(g, dict):
            continue
        exp, amount = _parse_when(str(g.get("expires") or "")), _num(g.get("usd"))
        if exp is None or not amount or amount <= 0:
            continue
        out.append({"usd": amount, "expires": exp, "granted": _parse_when(str(g.get("granted") or "")),
                    "name": _safe_text(g.get("name"), 40)})
    out.sort(key=lambda g: g["expires"])
    for i, g in enumerate(out):
        g["start"] = (out[i - 1]["expires"] if i else None) or g["granted"] or (g["expires"] - timedelta(days=31))
    return out


def ledger_rows(start: datetime, end: datetime, prov: str = "") -> float:
    total, y, m = 0.0, start.year, start.month
    d = api_credit.ledger_dir()
    while (y, m) <= (end.year, end.month):
        try:
            text = (d / f"{y:04d}-{m:02d}.jsonl").read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        for line in text.splitlines():
            try:
                r = json.loads(line)
                at = datetime.fromisoformat(str(r.get("at") or "")).replace(tzinfo=None)
            except (ValueError, AttributeError):
                continue
            if isinstance(r, dict) and str(r.get("prov") or "") == prov and start <= at < end:
                total += _num(r.get("usd")) or 0.0
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return total


def _days_until(now: datetime, until: datetime) -> int:
    last = until.date() if (until.hour, until.minute, until.second) != (0, 0, 0) else until.date() - timedelta(days=1)
    return max(0, (last - now.date()).days + 1)


def grant_state(grants: list[dict[str, Any]], raw: dict[str, Any], now: datetime) -> dict[str, Any] | None:
    """Blog-Auto api_credit.grant_state 와 같은 셈 (고정 하루 상한 .env 는 이 프로그램에서 못 봄)."""
    g = next((g for g in grants if g["start"] <= now < g["expires"]), None)
    if g is None:
        return None
    day0 = max(g["start"], datetime(now.year, now.month, now.day))
    before, today = ledger_rows(g["start"], day0), ledger_rows(day0, now + timedelta(seconds=1))
    even = max(0.0, g["usd"] - before) / max(1, _days_until(now, g["expires"]))
    total_days = max(1, _days_until(g["start"], g["expires"]))
    elapsed = min(total_days, max(1, (now.date() - g["start"].date()).days + 1))
    pace = g["usd"] * elapsed / total_days - before
    cap = min(max(even, pace), g["usd"] * DAY_CAP_MAX_SHARE)
    boosts = raw.get("day_boost") if isinstance(raw.get("day_boost"), dict) else {}
    boost = next((min(_num(v) or 0.0, 20.0) for k, v in boosts.items() if str(k)[:10] == now.date().isoformat()), 0.0)
    sprint_days = _num(raw.get("sprint_days"))
    sprint_days = int(sprint_days) if sprint_days is not None and sprint_days >= 0 else SPRINT_DAYS
    return {"grant": g, "spent": before + today, "left": max(0.0, g["usd"] - before - today), "today": today,
            "cap": round(cap + max(0.0, boost), 2), "sprint": now >= g["expires"] - timedelta(days=sprint_days)}


def claude_api(plan_raw: dict[str, Any], now: datetime) -> dict[str, Any]:
    c = card("claude_api", "Claude API 크레딧 (블로그 서버 합계)", "api",
             source="API 크레딧 장부 (Blog-Auto + 딜봇) · Blog-Auto config/issue.yaml")
    ledger_has = any(api_credit.ledger_dir().glob("*.jsonl")) if api_credit.ledger_dir().is_dir() else False
    grants = parse_grants(plan_raw)
    if not ledger_has and not grants:
        c.update(status="none", note="정보 없음 — 장부·크레딧 설정을 못 찾았어요")
        return c
    limit = _num(plan_raw.get("month_limit_usd")) or api_credit.monthly_budget()
    t = api_credit.totals(now)
    nxt = datetime(now.year + (now.month == 12), now.month % 12 + 1, 1)
    c["usage"] = usage(t["month"] / limit * 100 if limit else None, f"이번 달 ${t['month']:.2f} / ${limit:.0f}", nxt, now)
    gs = grant_state(grants, plan_raw, now)
    if gs is not None:
        g = gs["grant"]
        c["credit"] = {"left_usd": round(gs["left"], 2), "total_usd": round(g["usd"], 2), "label": g["name"] or "지금 몫"}
        c["credit_exp"] = when(g["expires"], now)
        c["lines"].append(f"오늘 ${gs['today']:.2f} / 하루 몫 ${gs['cap']:.2f} (어림)")
        if gs["sprint"]:
            c["lines"].append("만료 전 빠짝 기간 — 하루 몫 없이 남은 것까지 씀")
        for later in (x for x in grants if x["start"] >= g["expires"]):
            c["lines"].append(f"다음 몫 ${later['usd']:.0f} ({fmt(later['expires'])} 만료)")
    else:
        c["lines"].append(f"오늘 ${t['today']:.2f}")
        if grants:
            c["note"] = "지금 쓰는 크레딧 몫이 없어요 (설정의 몫이 모두 끝남)"
    has_key = api_credit.api_key() is not None
    failed = api_credit.failed_until(now)
    if failed is not None:
        c["session"] = {"state": "error", "text": f"키 오류로 쉼 — {fmt(failed)}까지 구독으로 돌림"}
    else:
        c["session"] = {"state": "ok" if has_key else "unknown",
                        "text": "키 있음 (딜봇)" if has_key else "딜봇에는 키 없음 (Blog-Auto 는 따로 씀)"}
    c["key_present"] = has_key
    return c


# ── ChatGPT / Codex ─────────────────────────────────────────

def _find(d: Any, keys: tuple[str, ...], depth: int = 3) -> Any:
    if not isinstance(d, dict) or depth < 0:
        return None
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    for v in d.values():
        if isinstance(v, dict) and (hit := _find(v, keys, depth - 1)) is not None:
            return hit
    return None


def pick_window(rl: Any, base: datetime | None) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """rate_limits {primary, secondary} → (7일 창 · 없으면 primary, 모든 창). 창 = {pct, minutes, reset}."""
    if not isinstance(rl, dict):
        return None, []
    wins = []
    for name in ("primary", "secondary"):
        w = rl.get(name)
        if not isinstance(w, dict):
            continue
        pct = _num(w.get("used_percent", w.get("used_pct")))
        if pct is None:
            continue
        reset = _parse_when(w.get("resets_at", w.get("reset_at")))
        secs = _num(w.get("resets_in_seconds"))
        if reset is None and secs is not None and base is not None:
            reset = base + timedelta(seconds=secs)
        wins.append({"name": name, "pct": pct, "minutes": _num(w.get("window_minutes")), "reset": reset})
    week = next((w for w in wins if (w["minutes"] or 0) >= 7 * 24 * 60 - 60), None)
    return (week or (wins[0] if wins else None)), wins


def _win_label(w: dict[str, Any]) -> str:
    m = w.get("minutes")
    if not m:
        return "사용률"
    return "7일 사용률" if m >= 10000 else f"{m / 60:g}시간 창" if m >= 60 else f"{m:g}분 창"


def codex_from_status(doc: Any, mtime: datetime | None) -> dict[str, Any] | None:
    if not isinstance(doc, dict):
        return None
    at = _parse_when(_find(doc, ("updated_at", "at", "ts", "checked_at"), 1)) or mtime
    out: dict[str, Any] = {"at": at, "wins": [], "main": None}
    main, wins = pick_window(_find(doc, ("rate_limits",)), at)
    if main is None:
        pct = _num(_find(doc, ("weekly_used_pct", "week_used_pct", "used_pct", "used_percent")))
        if pct is not None:
            reset = _parse_when(_find(doc, ("weekly_resets_at", "resets_at", "reset_at")))
            mins = _num(_find(doc, ("window_minutes",)))
            main = {"name": "status", "pct": pct, "minutes": mins, "reset": reset}
            wins = [main]
    out.update(main=main, wins=wins)
    logged = _find(doc, ("logged_in", "login_ok", "auth_ok"))
    login = _find(doc, ("login", "auth", "login_status"))
    expired = _find(doc, ("session_expired", "login_expired"))
    if expired is True or logged is False or (isinstance(login, str) and re.search(r"expired|logged\s*out|not\s*logged|만료", login, re.I)):
        out["login"] = "expired"
    elif logged is True or expired is False or (isinstance(login, str) and re.search(r"^ok$|logged\s*in|chatgpt|로그인됨", login, re.I)):
        out["login"] = "ok"
    else:
        out["login"] = "unknown"
    out["plan"] = _safe_text(_find(doc, ("plan_type", "plan")), 30)
    worker = _find(doc, ("worker", "worker_status", "status"), 1)
    if isinstance(worker, dict):
        worker = worker.get("state") or worker.get("status")
    out["worker"] = _safe_text(worker, 40) if isinstance(worker, str) else ""
    return out if (main is not None or out["login"] != "unknown" or out["worker"]) else None


def codex_from_sessions(base: Path) -> dict[str, Any] | None:
    """가장 새 세션 파일 몇 개의 끝부분에서 마지막 rate_limits (codex CLI 가 쓰는 token_count 줄)."""
    if not base.is_dir():
        return None
    files: list[Path] = []
    try:
        for y in sorted((p for p in base.iterdir() if p.is_dir()), reverse=True)[:2]:
            for m in sorted((p for p in y.iterdir() if p.is_dir()), reverse=True)[:2]:
                for d in sorted((p for p in m.iterdir() if p.is_dir()), reverse=True)[:3]:
                    files += list(d.glob("*.jsonl"))
        files += list(base.glob("*.jsonl"))
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return None
    for f in files[:10]:
        try:
            size = f.stat().st_size
            with open(f, "rb") as fh:
                fh.seek(max(0, size - SESS_TAIL))
                tail = fh.read().decode("utf-8", errors="replace")
            mtime = _epoch_to_naive(f.stat().st_mtime)
        except OSError:
            continue
        for line in reversed(tail.splitlines()):
            if '"rate_limits"' not in line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            rl = _find(ev, ("rate_limits",))
            at = _parse_when(ev.get("timestamp")) if isinstance(ev, dict) else None
            main, wins = pick_window(rl, at or mtime)
            if main is not None:
                return {"at": at or mtime, "main": main, "wins": wins, "login": "unknown",
                        "plan": _safe_text(_find(rl, ("plan_type",)), 30), "worker": ""}
    return None


def chatgpt(home: Path, manual: dict[str, Any], now: datetime) -> dict[str, Any]:
    c = card("chatgpt", "ChatGPT Pro (prolite) · Codex", "sub", manual=manual_spec("chatgpt", manual, "구독 끝나는 날"))
    c["login"] = {"text": "주인이 직접: Termius 로 블로그 서버에 들어가 codex login 을 한 번 (대시보드는 로그인·명령을 실행하지 않아요)", "href": ""}
    sp = home / "codex-hub" / "status.json"
    info = None
    try:
        mt = _epoch_to_naive(sp.stat().st_mtime) if sp.is_file() else None
    except OSError:
        mt = None
    if mt is not None:
        info = codex_from_status(_read_json(sp, STATUS_MAX), mt)
        c["source"] = "~/codex-hub/status.json (10분마다)"
    if info is None or info.get("main") is None:
        fb = codex_from_sessions(home / ".codex" / "sessions")
        if fb is not None:
            if info is not None:  # 로그인·일꾼은 status.json 것을 그대로
                fb.update({k: info[k] for k in ("login", "worker", "plan") if info.get(k) and info[k] != "unknown"})
            info = fb
            c["source"] = (c["source"] + " · " if c["source"] else "") + "~/.codex/sessions 마지막 기록"
    end = _parse_when(manual.get("sub_end"))
    if end is not None:
        c["credit_exp"] = when(end, now)
        c["credit_exp"]["label"] = "구독 끝"
    c["saved"] = saved_stamp(_parse_when(manual.get(SAVED_AT)), now, ["credit_exp"])
    c["lines"].append("체험(trial) 요금제")
    if info is None:
        c.update(status="none", note="정보 없음 — codex-hub 상태 파일·codex 기록이 없어요")
        return c
    main = info.get("main")
    if main is not None:
        c["usage"] = usage(main["pct"], _win_label(main), main.get("reset"), now)
        for w in info.get("wins") or []:
            if w is not main:
                r = f" · {left_text(w['reset'], now)} 뒤 초기화" if w.get("reset") else ""
                c["lines"].append(f"{_win_label(w)} {w['pct']:.0f}%{r}")
    if info.get("plan"):
        c["lines"].append(f"요금제 표시: {info['plan']}")
    if info.get("worker"):
        c["lines"].append(f"Codex 일꾼: {info['worker']}")
    at = info.get("at")
    if at is not None:
        c["lines"].append(f"잰 시각 {fmt(at)}")
        if (now - at).total_seconds() > CODEX_STALE_H * 3600:
            c["status"] = "stale"
            c["note"] = f"{int((now - at).total_seconds() // 3600)}시간 전 값이에요"
    c["session"] = {"expired": {"state": "expired", "text": "세션 만료됨"},
                    "ok": {"state": "ok", "text": "로그인돼 있음"}}.get(info.get("login"), {"state": "unknown", "text": "로그인 상태 값 없음"})
    return c


# ── Google ───────────────────────────────────────────────

def google(now: datetime) -> dict[str, Any]:
    c = card("google", "Google (Gemini·Veo)", "api", source="딜봇 api_credit.GOOGLE_PAID_OFF · API 크레딧 장부 Gemini 줄")
    if api_credit.GOOGLE_PAID_OFF:
        c["badge"] = {"text": "쉼 (주인 12/18)", "tone": "warn"}
        c["lines"].append("구글 돈 쓰는 호출(Gemini·Veo) 모두 끔 — Claude 로 대신")
    spent = api_credit.totals(now, api_credit.GEMINI)["month"]
    c["lines"].append(f"Gemini 이번 달 ${spent:.2f} (장부)")
    c["lines"].append("YouTube Data API 는 무료 할당량 (돈 안 나감)")
    c["session"] = {"state": "unknown", "text": "키 값은 보지 않아요"}
    return c


# ── 손 입력 카드 ──────────────────────────────────────────

def manual_card(cid: str, name: str, kind: str, values: dict[str, Any], now: datetime, *, total: float | None = None,
                unit: str = "", source: str = "주인 손 입력", login_href: str = "#/connect") -> dict[str, Any]:
    c = card(cid, name, kind, source=source, manual=manual_spec(cid, values))
    c["saved"] = saved_stamp(_parse_when(values.get(SAVED_AT)), now, ["remain", "usage", "session", "lines"])
    left = _num(values.get("left"))
    tot = _num(values.get("total")) or total
    reset = _parse_when(values.get("reset"))
    if left is None and reset is None and not values.get("session_end"):
        c.update(status="none", note="정보 없음 — '값 고치기'로 넣어 주세요")
    if left is not None:
        c["remain"] = {"value": left, "unit": unit, "total": tot}
        if tot:
            c["usage"] = usage((tot - left) / tot * 100, f"쓴 양 {tot - left:,.0f} / {tot:,.0f}{unit}", reset, now)
    if c["usage"] is None and reset is not None:
        c["lines"].append(f"다음 초기화 {fmt(reset)} ({left_text(reset, now)})")
    send = _parse_when(values.get("session_end"))
    if send is not None:
        c["session"] = ({"state": "expired", "text": "세션 만료됨"} if send <= now
                        else {"state": "ok", "text": f"로그인 만료 {fmt(send)} ({left_text(send, now)})", "until": when(send, now)})
        c["login"] = {"text": f"주인이 직접 {name} 에 다시 로그인한 뒤, 여기 '로그인 만료' 날짜를 고쳐 주세요 (서버는 로그인하지 않아요)",
                      "href": login_href}
    return c


# ── Antigravity (공유 보드 board.md + 손 입력) ─────────────────────

_AG_WORK_RE = re.compile(r"\[Antigravity→|—\s*Antigravity\s*\||\[끝[^\]]*\].*Antigravity")
_AG_TASK_RE = re.compile(r"→\s*Antigravity\s*\]")
_BOARD_TIME_RE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})\s+(\d{1,2}):(\d{2})(?!\d)(?:\s*KST)?")
_MD_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def blogauto_repo(metrics_path: Path | None) -> Path | None:
    """Blog-Auto git 저장소: 활동 기록 경로(<repo>/var/metrics/blogauto.json)의 부모 중 .git 이 있는 곳 → 없으면 ~/Blog-Auto (multi.py 와 같게)."""
    cands: list[Path] = list(metrics_path.parents) if metrics_path is not None else []
    cands.append(Path(os.path.expanduser("~/Blog-Auto")))
    return next((p for p in cands if (p / ".git").exists()), None)


def read_board(repo: Path | None) -> str | None:
    """읽기만: git show <ops-board>:board.md (fetch 없음 · 5초). 못 읽으면 None."""
    if repo is None:
        return None
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"}
    for ref in BOARD_REFS:
        try:
            p = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:board.md"], capture_output=True,
                               timeout=BOARD_TIMEOUT_S, env=env, stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        if p.returncode == 0 and len(p.stdout) <= BOARD_MAX:
            return p.stdout.decode("utf-8", errors="replace")
    return None


def board_time(line: str, now: datetime) -> datetime | None:
    """줄 속 가장 늦은 'MM/DD HH:MM' (KST 붙어도 됨). 연도는 올해 — 내일보다 뒤면 작년."""
    best = None
    for m in _BOARD_TIME_RE.finditer(line):
        mo, d, hh, mm = (int(x) for x in m.groups())
        try:
            dt = datetime(now.year, mo, d, hh, mm)
        except ValueError:
            continue
        if dt > now + timedelta(days=1):
            dt = dt.replace(year=now.year - 1)
        best = dt if best is None or dt > best else best
    return best


def board_summary(line: str) -> str:
    t = re.sub(r"^\s*[-*+]\s+", "", line)
    t = _MD_LINK_RE.sub(r"\1", t)
    t = re.sub(r"[`*]|~~|__|^#+\s*", "", t)
    t = _SECRETISH.sub("…", " ".join(t.split()))
    return t if len(t) <= SUMMARY_MAX else t[:SUMMARY_MAX - 1].rstrip() + "…"


def parse_board(text: str, now: datetime) -> dict[str, Any]:
    """board.md → {at, summary, open}. at·summary = AG 가 일한 줄 중 시각이 가장 늦은 것 (시각 없으면 첫 줄)
    · open = '→Antigravity]' 줄 중 '- [끝' 으로 시작하지 않는 것."""
    best: tuple[datetime, str] | None = None
    first = ""
    opened = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _AG_TASK_RE.search(line) and not line.startswith("- [끝"):
            opened += 1
        if _AG_WORK_RE.search(line):
            first = first or line
            at = board_time(line, now)
            if at is not None and (best is None or at > best[0]):
                best = (at, line)
    at, line = best if best is not None else (None, first)
    return {"at": at, "summary": board_summary(line) if line else "", "open": opened}


def antigravity(board: dict[str, Any] | None, values: dict[str, Any], now: datetime) -> dict[str, Any]:
    c = card("antigravity", "Antigravity (AG 개발)", "sub", source="Blog-Auto 공유 보드 board.md (10분마다) · 주인 손 입력",
             manual=manual_spec("antigravity", values))
    c["saved"] = saved_stamp(_parse_when(values.get(SAVED_AT)), now, ["usage", "lines", "fact:model"])
    if board is None:
        c["facts"].append({"key": "work_at", "k": "마지막으로 일한 시각", "v": "정보 없음"})
    else:
        at = board.get("at")
        c["facts"].append({"key": "work_at", "k": "마지막으로 일한 시각",
                           "v": f"{fmt(at)} ({_ago(at, now)})" if at is not None else ("시각 모름" if board.get("summary") else "정보 없음")})
        if board.get("summary"):
            c["facts"].append({"key": "work", "k": "무슨 일", "v": board["summary"]})
        c["facts"].append({"key": "open", "k": "지금 맡겨 둔 일", "v": f"{int(board.get('open') or 0)}개"})
    left = _num(values.get("left_pct"))
    reset = _parse_when(values.get("reset"))
    if left is not None:
        c["usage"] = usage(100 - left, f"남은 사용량 {left:g}%", reset, now)
    elif reset is not None:
        c["lines"].append(f"다음 초기화 {fmt(reset)} ({left_text(reset, now)})")
    if values.get("model"):
        c["facts"].append({"key": "model", "k": "쓰는 모델", "v": _safe_text(values["model"], TEXT_MAX)})
    if board is None and left is None and reset is None and not values.get("model"):
        c.update(status="none", note="정보 없음 — 공유 보드를 못 읽었어요 · 사용량은 '값 고치기'로")
    elif board is None:
        c["note"] = "공유 보드를 못 읽었어요 (Blog-Auto 저장소·ops-board 없음)"
    c["session"] = {"state": "unknown", "text": ""}
    return c


def _ago(at: datetime, now: datetime) -> str:
    sec = max(0, int((now - at).total_seconds()))
    if sec < 3600:
        return f"{max(1, sec // 60)}분 전"
    if sec < 86400:
        return f"{sec // 3600}시간 전"
    return f"{sec // 86400}일 전"


# ── 모으기 ───────────────────────────────────────────────

def build_state(*, now: float, home: Path, metrics: dict[str, Any] | None, plan_raw: dict[str, Any],
                manual: dict[str, dict[str, Any]], board: dict[str, Any] | None = None) -> dict[str, Any]:
    n = naive_now(now)
    m = lambda k: manual.get(k) or {}  # noqa: E731
    shorts = SHORTS_NOTE
    groups = [
        {"provider": "Anthropic (Claude)", "cards": [claude_sub(metrics, n), claude_api(plan_raw, n)]},
        {"provider": "OpenAI (ChatGPT·Codex)", "cards": [chatgpt(home, m("chatgpt"), n)]},
        {"provider": "Google", "cards": [google(n)]},
        {"provider": "음성 (쇼츠)", "cards": [
            manual_card("elevenlabs", "ElevenLabs (연간)", "sub", m("elevenlabs"), n, unit="자", source=shorts),
            manual_card("typecast", "Typecast (무료 15,000자)", "free", m("typecast"), n, total=TYPECAST_FREE, unit="자", source=shorts)]},
        {"provider": "그 밖", "cards": [
            manual_card("muse", "Muse", "sub", m("muse"), n, unit=" 토큰"),
            manual_card("pickle", "피클", "sub", m("pickle"), n, unit=" 토큰"),
            antigravity(board, m("antigravity"), n)]},
    ]
    for g in groups:
        for c in g["cards"]:
            if c["session"]["state"] != "expired":
                c["login"] = None  # '다시 로그인' 은 끝났을 때만
    return {"groups": groups, "at": n.isoformat(timespec="seconds"),
            "rule": "서버는 스스로 로그인하지 않아요 — 다시 로그인은 주인이 직접"}


class AiAccounts:
    def __init__(self, api: Any, *, clock: Any = time.time) -> None:
        self.api = api
        self.clock = clock
        self._cache: tuple[float, dict[str, Any]] | None = None
        self._board: tuple[float, dict[str, Any] | None] | None = None

    @property
    def db(self) -> Any:
        return self.api.bot.db

    def metrics_path(self) -> Path | None:
        reader = getattr(getattr(getattr(self.api, "dash", None), "ctx", None), "blogauto", None)
        p = getattr(reader, "path", None)
        if p is None:
            raw = getattr(getattr(getattr(self.api.bot, "settings", None), "dashboard", None), "blogauto_metrics_path", "") or ""
            p = Path(os.path.expanduser(str(raw))) if raw else None
        return Path(p) if p is not None else None

    def refresh_board(self) -> None:
        """공유 보드 10분 기억 (git 만 — db 안 씀 · 쓰레드에서 불러도 됨). 못 읽으면 None 도 10분 기억."""
        now = float(self.clock())
        if self._board is not None and now - self._board[0] < BOARD_CACHE_S:
            return
        text = read_board(blogauto_repo(self.metrics_path()))
        try:
            parsed = parse_board(text, naive_now(now)) if text is not None else None
        except Exception:  # noqa: BLE001
            log.exception("aiacct: board.md 읽기 실패")
            parsed = None
        if self._board is None or parsed != self._board[1]:
            self._cache = None
        self._board = (now, parsed)

    def state(self) -> dict[str, Any]:
        now = float(self.clock())
        if self._cache is not None and now - self._cache[0] < CACHE_S:
            return self._cache[1]
        mp = self.metrics_path()
        metrics = _read_json(mp, METRICS_MAX) if mp is not None else None
        try:
            body = build_state(now=now, home=Path(os.path.expanduser("~")), metrics=metrics if isinstance(metrics, dict) else None,
                               plan_raw=read_plan(blogauto_root(mp)), manual=load_manual(self.db),
                               board=self._board[1] if self._board is not None else None)
        except Exception:  # noqa: BLE001 — 칸 하나 때문에 연결 탭이 깨지지 않게
            log.exception("aiacct: state 만들기 실패")
            body = {"groups": [], "at": naive_now(now).isoformat(timespec="seconds"), "error": "불러오지 못했어요"}
        self._cache = (now, body)
        return body

    def save(self, body: dict[str, Any]) -> tuple[bool, str]:
        new, problem = apply_save(load_manual(self.db), body, naive_now(float(self.clock())))
        if problem:
            return False, problem
        new = {k: v for k, v in new.items() if v}
        self.db.kv_set(KV_MANUAL, json.dumps(new, ensure_ascii=False, separators=(",", ":")))
        self._cache = None
        return True, "저장했어요"


def register(web: Any, api: Any) -> AiAccounts:
    """DashApi.register 가 부른다."""
    from dealbot.dashboard.actions import RateWindow
    from dealbot.dashboard.api import jresp

    desk = AiAccounts(api)
    rate = RateWindow(20, 60.0)

    async def state(query: dict[str, str]) -> Any:
        await asyncio.to_thread(desk.refresh_board)  # git show 는 쓰레드에서 (5초 상한 · 10분 기억)
        return jresp(200, desk.state(), NO_STORE)

    async def save(body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = api.guard(headers)
        if len(g) == 4:
            return g
        caller = g[0]
        if not rate.hit("all"):
            return jresp(429, {"status": "error", "code": "rate", "text": "너무 자주 눌렀어요 — 1분 뒤 다시"}, NO_STORE)
        ok, text = desk.save(body if isinstance(body, dict) else {})
        card_id = body.get("card") if isinstance(body, dict) and isinstance(body.get("card"), str) else ""
        api.audit(session8=caller.session, client8=caller.client8, action="aiacct.save", target=card_id[:20], args={},
                  code="done" if ok else "refused", action_id=None)
        if not ok:
            return jresp(400, {"status": "error", "code": "bad_args", "text": text}, NO_STORE)
        return jresp(200, {"status": "ok", "text": text, "state": desk.state()}, NO_STORE)

    web.route(STATE_PATH, state)
    web.route_json(SAVE_PATH, save, max_body=BODY_MAX)
    return desk
