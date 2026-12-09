"""멀티 AI 협업 대시보드 (/dashboard/multi/ · 주인 11/29).

클로드 세션들과 Antigravity(AG 개발)가 Blog-Auto 의 `ops-board` 가지(`ag_hub/proposals.json` ·
`ag_hub/locks.json` · `board.md`)로 주고받는 큰 결정안·세션 피드백·장단점·합의점·핵심 대화를
기존 대시보드(app.css · theme.js) 그대로의 초간결 화면으로 보여 주고, 주인의 승인·보류·한 줄 메모를
저장한다.

- 로그인 보호: 페이지와 API 모두 대시보드 세션 아래에서만 (로그인 없으면 302/401).
- POST 보호: api.guard (같은 사이트 + X-Dash-Token) + 분당 요청 한도.
- 저장소 안전: Blog-Auto 작업 폴더(working tree)는 절대 건드리지 않는다 — 읽기는 `git show`,
  주인 결정 동기화(`ag_hub/owner_notes.json`)는 임시 index 파일로만 `ops-board` 에 올린다.
- 공개 저장소 안전: 비밀값·토큰·개인 주소를 코드·응답·로그에 남기지 않는다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard.actions import RateWindow

log = logging.getLogger(__name__)

PAGE = "/dashboard/multi/"
API = "/dashboard/api/multi/"
KV_KEY = "multi:owner_decisions"
KV_WATCH = "multi:watch_state"
KV_CLAUDE_LIMIT = "multi:claude_limit_watch"
WATCH_EVERY_S = 300.0  # 5분마다 무료 파이썬 확인 (AI 토큰 0원)
WATCH_PUSH_TAG = "ops-board-watch"
# 주인 12/10 '클로드 새 글 같은 알림은 안 오게': 폰 푸시는 주인 결정 필요(owner)만. 클로드 새 글·넘김·메시지는 Deren Studio 화면에만 (seen 기록은 그대로).
# None 이면 예전처럼 모든 신호를 푸시.
WATCH_PUSH_KINDS: tuple[str, ...] | None = ("owner",)
CLAUDE_LIMIT_PUSH_TAG = "claude-limit-backup"
CLAUDE_LIMIT_UTIL_PCT = 88
CLAUDE_LIMIT_TITLE = "클로드 한도 임박/휴식"
CLAUDE_LIMIT_BODY = "클로드 한도 임박/휴식 — 창 1(Antigravity)에 '오늘 블로그 글 써줘' 하시면 ag-drafts로 바로 채워드려요"
WATCH_SEEN_MAX = 160
WATCH_QUIET_START = (23, 0)
WATCH_QUIET_END = (7, 30)
_SELF_AUTHORS = frozenset({"antigravity", "ag 개발", "deren님", "주인"})
_TO_AG_RE = re.compile(r"\[([^\]→]+)→\s*(?:Antigravity|AG\s*개발|AG)\s*\]")
_SELF_LINE_RE = re.compile(
    r"^\s*-\s*(?:\[끝[^\]]*\]\s*)?(?:\d{2}/\d{2}\s+[\dx:]+\s+)?(?:\[(?:Antigravity|AG\s*개발)→|(?:Antigravity|AG\s*개발):)|—\s*(?:Antigravity|AG\s*개발)\b"
)
OPS_REFS = ("refs/remotes/origin/ops-board", "ops-board")
ID_RE = re.compile(r"^[A-Z][A-Z0-9]{0,7}-\d{1,4}$")
DECISIONS = ("approved", "held", "reset")
NOTE_MAX = 300
FETCH_MIN_S = 15.0
AUTO_FETCH_TTL_S = 60.0
KST = ZoneInfo("Asia/Seoul")
JT = "application/json; charset=utf-8"
HT = "text/html; charset=utf-8"

STATUS_ORDER = {
    "need_owner": 0,
    "changes_requested": 1,
    "review_requested": 2,
    "in_progress": 3,
    "agreed": 4,
    "held": 5,
    "done": 6,
    "rejected": 7,
}


def _now_kst() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def _clip(val: Any, limit: int) -> str:
    return " ".join(str(val or "").split())[:limit]


def _page_headers() -> dict[str, str]:
    from dealbot.dashboard.service import SECURITY_HEADERS

    return {**SECURITY_HEADERS, "Cache-Control": "no-store"}


def system_metrics(*, mem_info: dict[str, int] | None = None, disk_path: str = "/") -> dict[str, Any]:
    """현재 서버의 실시간 메모리·디스크·CPU 부하 요약 (추가 패키지·루트 권한 불필요)."""
    from dealbot.dashboard import srvcheck

    out: dict[str, Any] = {"at": datetime.now(KST).strftime("%H:%M:%S"), "ram": None, "disk": None, "cpu": None}
    try:
        info = srvcheck.meminfo() if mem_info is None else mem_info
        total = int(info.get("MemTotal") or 0)
        avail = info.get("MemAvailable")
        if total > 0 and avail is not None:
            avail_i = max(0, min(total, int(avail)))
            used = max(0, total - avail_i)
            free_pct = round(avail_i * 100.0 / total, 1)
            used_pct = round(100.0 - free_pct, 1)
            st = int(info.get("SwapTotal") or 0)
            sf = int(info.get("SwapFree") or 0)
            su = max(0, st - sf) if st > 0 else 0
            level = "bad" if avail_i < 150 or free_pct < 10 else ("warn" if avail_i < 350 or free_pct < 20 else "ok")
            out["ram"] = {
                "total_mb": total,
                "used_mb": used,
                "avail_mb": avail_i,
                "free_pct": free_pct,
                "used_pct": used_pct,
                "swap_total_mb": st,
                "swap_used_mb": su,
                "level": level,
            }
    except Exception:  # noqa: BLE001
        pass

    try:
        du = shutil.disk_usage(disk_path)
        if du.total > 0:
            gib = 1024.0 ** 3
            free_pct = round(du.free * 100.0 / du.total, 1)
            used_pct = round(100.0 - free_pct, 1)
            level = "bad" if free_pct < 8 else ("warn" if free_pct < 15 else "ok")
            out["disk"] = {
                "total_gb": round(du.total / gib, 1),
                "used_gb": round(du.used / gib, 1),
                "free_gb": round(du.free / gib, 1),
                "free_pct": free_pct,
                "used_pct": used_pct,
                "level": level,
            }
    except OSError:
        pass

    try:
        cores = max(1, int(os.cpu_count() or 1))
        load1 = round(float(os.getloadavg()[0]), 2)
        load_pct = round(min(100.0, (load1 / cores) * 100.0), 1)
        level = "bad" if load1 >= cores * 1.5 else ("warn" if load1 >= cores * 0.85 else "ok")
        out["cpu"] = {
            "load_1m": load1,
            "cores": cores,
            "load_pct": load_pct,
            "free_pct": round(max(0.0, 100.0 - load_pct), 1),
            "level": level,
        }
    except (OSError, AttributeError):
        pass
    return out


def _clean_radar_scorecard(doc: dict[str, Any]) -> dict[str, Any] | None:
    """ops-board ag_hub/radar_scorecard.json 요약 정제 (원문 로그 없음 · 검증 전/참고용 고정)."""
    if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
        return None
    items: list[dict[str, Any]] = []
    for raw in doc["items"][:80]:
        if not isinstance(raw, dict):
            continue
        verdict = _clip(raw.get("verdict") or "watch", 12)
        if verdict not in ("keep", "watch", "prune"):
            verdict = "watch"
        m = raw.get("metrics") if isinstance(raw.get("metrics"), dict) else {}
        items.append({
            "id": _clip(raw.get("id"), 40),
            "name_ko": _clip(raw.get("name_ko") or raw.get("id"), 60),
            "category": _clip(raw.get("category") or "레이더", 16),
            "verdict": verdict,
            "verdict_ko": _clip(raw.get("verdict_ko"), 24),
            "basis_ko": _clip(raw.get("basis_ko"), 220),
            "reason_ko": _clip(raw.get("reason_ko"), 200),
            "key_stat": _clip(m.get("key_stat"), 120),
            "data_status": _clip(m.get("data_status"), 20),
        })
    if not items:
        return None
    redesigned: list[dict[str, Any]] = []
    for raw in (doc.get("redesigned_radars") or [])[:12]:
        if not isinstance(raw, dict):
            continue
        m = raw.get("metrics") if isinstance(raw.get("metrics"), dict) else {}
        redesigned.append({
            "id": _clip(raw.get("id"), 40),
            "name_ko": _clip(raw.get("name_ko") or raw.get("id"), 60),
            "direction": _clip(raw.get("direction") or "long", 16),
            "status_ko": _clip(raw.get("status_ko"), 60),
            "merged_from": [_clip(x, 24) for x in (raw.get("merged_from") or [])[:10]],
            "basis_ko": _clip(raw.get("basis_ko"), 240),
            "anti_drop_ko": _clip(raw.get("anti_drop_ko"), 240),
            "key_stat": _clip(m.get("key_stat"), 140),
        })
    forensics = doc.get("drop_cause_forensics") if isinstance(doc.get("drop_cause_forensics"), dict) else {}
    top_causes: list[dict[str, Any]] = []
    for raw in (forensics.get("top_drop_causes") or [])[:10]:
        if not isinstance(raw, dict):
            continue
        top_causes.append({
            "label_ko": _clip(raw.get("label_ko"), 80),
            "dip5_in": raw.get("dip5_in"),
            "delta_pp": raw.get("delta_pp"),
            "net_in": raw.get("net_in"),
            "n_in": raw.get("n_in"),
        })
    return {
        "generated_at_utc": _clip(doc.get("generated_at_utc"), 32),
        "label": _clip(doc.get("label") or "검증 전/참고용 · 수익 보장 아님", 80),
        "summary": {
            "keep": sum(1 for x in items if x["verdict"] == "keep"),
            "watch": sum(1 for x in items if x["verdict"] == "watch"),
            "prune": sum(1 for x in items if x["verdict"] == "prune"),
            "total": len(items),
            "redesigned": len(redesigned),
        },
        "redesigned": redesigned,
        "drop_def_ko": _clip(forensics.get("definition_ko"), 180),
        "top_causes": top_causes,
        "items": items,
    }


def page_html(boot: dict[str, Any]) -> str:
    """/dashboard/multi/ (Deren Studio) HTML 한 장 — 페이지 안 실행 스크립트 없음(CSP script-src 'self')."""
    from dealbot.dashboard.api import boot_json
    from dealbot.dashboard.shell import asset_url

    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta name="format-detection" content="telephone=no"><meta name="robots" content="noindex,nofollow">'
        "<title>Deren Studio</title>"
        f'<link rel="stylesheet" href="{asset_url("app.css")}">'
        f'<link rel="stylesheet" href="{asset_url("multi.css")}">'
        f'<script blocking="render" src="{asset_url("theme.js")}"></script>'
        f'<script defer src="{asset_url("multi.js")}"></script>'
        '</head><body class="mh ds-body">'
        '<header class="hd m-hd ds-hd">'
        '<div class="ds-brand"><span class="ds-mark" aria-hidden="true">D</span>'
        "<h1>Deren Studio</h1>"
        '<span class="ds-live" id="m-live"><i class="ds-dot" aria-hidden="true"></i>실시간</span></div>'
        '<nav class="ds-nav" aria-label="스튜디오 이동">'
        '<a class="ds-lnk" href="/dashboard/">대시보드</a>'
        '<a class="ds-lnk" href="/dashboard/shortcut/">단축어</a>'
        '<button type="button" class="ds-pill" id="m-theme">라이트</button>'
        '<button type="button" class="ds-pill pri" id="m-rf">새로고침</button>'
        "</nav>"
        "</header>"
        '<main id="m-main" class="ds-main" tabindex="-1"><p class="boot">불러오는 중…</p></main>'
        '<div class="toast" id="toast" role="status" aria-live="polite" hidden></div>'
        f'<script type="application/json" id="m-boot">{boot_json(boot)}</script>'
        "</body></html>"
    )


def parse_board_summary(md: str) -> tuple[list[dict[str, str]], list[str]]:
    """board.md 에서 역할표 요약과 최근 세션 간 대화([A→B]) 줄만 뽑는다."""
    sessions: list[dict[str, str]] = []
    talks: list[str] = []
    in_roles = False
    in_active = False
    for raw in (md or "").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            in_roles = line.startswith("## 역할표")
            in_active = line.startswith("## 진행 중인 일")
            continue
        if in_roles and line.startswith("|"):
            cells = [c.strip().strip("*") for c in line.strip("|").split("|")]
            if len(cells) >= 3 and cells[0] not in ("이름", "---") and not cells[0].startswith("---"):
                sessions.append({"name": _clip(cells[0], 40), "who": _clip(cells[1], 70), "scope": _clip(cells[2], 120)})
        elif in_active and line.startswith("- ") and "→" in line and "[" in line:
            talks.append(_clip(line[2:], 240))
    return sessions[:20], talks[:12]


class MultiHub:
    def __init__(self, api: Any, *, repo_dir: Path | None = None, clock: Any = time.time) -> None:
        self.api = api
        self._repo_override = repo_dir
        self.clock = clock
        self._last_fetch = 0.0
        self._git_lock = asyncio.Lock()

    def repo_dir(self) -> Path | None:
        """Blog-Auto 로컬 git 저장소 경로를 찾는다 (설정의 blogauto_metrics_path 기준)."""
        if self._repo_override is not None:
            return self._repo_override if (self._repo_override / ".git").exists() else None
        raw = getattr(getattr(self.api.bot.settings, "dashboard", None), "blogauto_metrics_path", "") or ""
        if not raw:
            return None
        p = Path(raw).expanduser()
        # 보통 <repo>/var/metrics/blogauto.json → 위쪽 부모에서 .git 을 찾는다
        for cand in (p.parent, *p.parents):
            if (cand / ".git").exists():
                return cand
        return None

    async def _git(self, repo: Path, *args: str, stdin: bytes | None = None, env: dict[str, str] | None = None,
                   timeout: float = 8.0) -> tuple[int, bytes, bytes]:
        run_env = {**(env if env is not None else os.environ), "GIT_TERMINAL_PROMPT": "0"}
        proc = await asyncio.create_subprocess_exec(
            "git", "-C", str(repo), *args,
            stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=run_env,
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(stdin), timeout=timeout)
        except TimeoutError:
            proc.kill()
            await proc.communicate()
            return 124, b"", b"timeout"
        return proc.returncode or 0, out, err

    async def _pick_ref(self, repo: Path) -> tuple[str, str]:
        for ref in OPS_REFS:
            rc, out, _ = await self._git(repo, "rev-parse", "--short", ref)
            if rc == 0 and out.strip():
                return ref, out.decode("utf-8", "replace").strip()
        return "", ""

    async def _maybe_fetch(self, repo: Path, *, force: bool) -> bool:
        now = float(self.clock())
        if force and (now - self._last_fetch) < FETCH_MIN_S:
            return False
        if not force and (now - self._last_fetch) < AUTO_FETCH_TTL_S:
            return False
        rc, _, _ = await self._git(repo, "remote", "get-url", "origin")
        if rc != 0:
            return False
        self._last_fetch = now
        rc, _, _ = await self._git(
            repo, "fetch", "-q", "--no-write-fetch-head", "origin",
            "+ops-board:refs/remotes/origin/ops-board", timeout=10.0,
        )
        return rc == 0

    async def _show_json(self, repo: Path, ref: str, path: str) -> dict[str, Any]:
        rc, out, _ = await self._git(repo, "show", f"{ref}:{path}")
        if rc != 0 or not out:
            return {}
        try:
            got = json.loads(out.decode("utf-8"))
            return got if isinstance(got, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    async def _show_text(self, repo: Path, ref: str, path: str) -> str:
        rc, out, _ = await self._git(repo, "show", f"{ref}:{path}")
        return out.decode("utf-8", "replace") if rc == 0 else ""

    def _local_decisions(self) -> dict[str, dict[str, Any]]:
        raw = self.api.bot.db.kv_get(KV_KEY, "")
        if not raw:
            return {}
        try:
            got = json.loads(raw)
            return got if isinstance(got, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    def _save_local_decisions(self, data: dict[str, dict[str, Any]]) -> None:
        self.api.bot.db.kv_set(KV_KEY, json.dumps(data, ensure_ascii=False))

    @staticmethod
    def _merge_decisions(remote: dict[str, Any], local: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        merged: dict[str, dict[str, Any]] = {}
        r_items = remote.get("decisions") if isinstance(remote.get("decisions"), dict) else {}
        for src in (r_items, local):
            for pid, entry in src.items():
                if not isinstance(entry, dict):
                    continue
                prev = merged.get(pid)
                if prev is None or str(entry.get("at") or "") >= str(prev.get("at") or ""):
                    merged[pid] = dict(entry)
        return merged

    @staticmethod
    def _clean_proposal(raw: dict[str, Any], owner_entry: dict[str, Any] | None) -> dict[str, Any]:
        pid = _clip(raw.get("id"), 16)
        status = _clip(raw.get("status") or "review_requested", 24)
        owner_gate = _clip(raw.get("owner_gate") or "needed", 24)
        owner_note = ""
        owner_at = ""
        if owner_entry:
            dec = _clip(owner_entry.get("decision"), 16)
            if dec in ("approved", "held"):
                owner_gate = dec
            owner_note = _clip(owner_entry.get("note"), NOTE_MAX)
            owner_at = _clip(owner_entry.get("at"), 32)
        positions: list[dict[str, Any]] = []
        for pos in raw.get("positions") or []:
            if not isinstance(pos, dict):
                continue
            positions.append({
                "who": _clip(pos.get("who"), 40),
                "stance": _clip(pos.get("stance"), 40),
                "pros": [_clip(x, 180) for x in (pos.get("pros") or []) if str(x).strip()][:5],
                "cons": [_clip(x, 180) for x in (pos.get("cons") or []) if str(x).strip()][:5],
            })
        messages: list[dict[str, str]] = []
        for m in raw.get("messages") or []:
            if not isinstance(m, dict):
                continue
            messages.append({
                "who": _clip(m.get("who"), 40),
                "at": _clip(m.get("at"), 32),
                "text": _clip(m.get("text"), 400),
            })
        to_val = raw.get("to")
        to_list = [_clip(x, 40) for x in to_val] if isinstance(to_val, list) else ([_clip(to_val, 40)] if to_val else [])
        eff_key = "held" if owner_gate == "held" else ("need_owner" if owner_gate == "needed" and status not in ("done", "rejected") else status)
        return {
            "id": pid,
            "repo": _clip(raw.get("repo"), 32),
            "title": _clip(raw.get("title"), 120),
            "from": _clip(raw.get("from"), 40),
            "to": to_list[:5],
            "status": status,
            "owner_gate": owner_gate,
            "owner_note": owner_note,
            "owner_at": owner_at,
            "major": bool(raw.get("major", True)),
            "summary": _clip(raw.get("summary"), 400),
            "positions": positions,
            "agreement": _clip(raw.get("agreement"), 320),
            "constraints": [_clip(x, 220) for x in (raw.get("constraints") or []) if str(x).strip()][:8],
            "target_files": [_clip(x, 100) for x in (raw.get("target_files") or []) if str(x).strip()][:10],
            "messages": messages[-12:],
            "_sort": STATUS_ORDER.get(eff_key, 9),
        }

    async def state(self, *, refresh: bool = False) -> dict[str, Any]:
        repo = self.repo_dir()
        local_dec = self._local_decisions()
        sys_info = system_metrics()
        if repo is None:
            return {
                "source": "unavailable",
                "ref_sha": "",
                "updated_at": _now_kst(),
                "fetched": False,
                "note": "Blog-Auto 공유 보드(ops-board) 폴더를 아직 찾지 못했어요.",
                "counts": {"need_owner": 0, "review": 0, "agreed": 0, "locks": 0},
                "proposals": [],
                "locks": {"claude": [], "ag": []},
                "sessions": [],
                "recent_talks": [],
                "system": sys_info,
                "radar_scorecard": None,
            }
        async with self._git_lock:
            fetched = await self._maybe_fetch(repo, force=refresh)
            ref, sha = await self._pick_ref(repo)
            if not ref:
                return {
                    "source": "unavailable",
                    "ref_sha": "",
                    "updated_at": _now_kst(),
                    "fetched": fetched,
                    "note": "ops-board 가지를 아직 받지 못했어요 — 새로고침을 눌러 주세요.",
                    "counts": {"need_owner": 0, "review": 0, "agreed": 0, "locks": 0},
                    "proposals": [],
                    "locks": {"claude": [], "ag": []},
                    "sessions": [],
                    "recent_talks": [],
                    "system": sys_info,
                    "radar_scorecard": None,
                }
            p_doc = await self._show_json(repo, ref, "ag_hub/proposals.json")
            l_doc = await self._show_json(repo, ref, "ag_hub/locks.json")
            o_doc = await self._show_json(repo, ref, "ag_hub/owner_notes.json")
            r_doc = await self._show_json(repo, ref, "ag_hub/radar_scorecard.json")
            board_md = await self._show_text(repo, ref, "board.md")

        merged_dec = self._merge_decisions(o_doc, local_dec)
        proposals = [
            self._clean_proposal(p, merged_dec.get(str(p.get("id") or "")))
            for p in (p_doc.get("proposals") or [])
            if isinstance(p, dict) and p.get("id")
        ]
        proposals.sort(key=lambda x: (x["_sort"], x["id"]))
        for p in proposals:
            p.pop("_sort", None)

        claude_locks = [
            {
                "owner": _clip(x.get("owner"), 40),
                "repo": _clip(x.get("repo"), 32),
                "files": [_clip(f, 80) for f in (x.get("files") or [])][:10],
                "note": _clip(x.get("note"), 160),
            }
            for x in (l_doc.get("active_locks") or [])
            if isinstance(x, dict)
        ]
        ag_locks = [
            {
                "owner": _clip(x.get("owner") or "Antigravity", 40),
                "proposal": _clip(x.get("proposal"), 16),
                "repo": _clip(x.get("repo"), 32),
                "files": [_clip(f, 80) for f in (x.get("files") or [])][:10],
                "note": _clip(x.get("note"), 160),
            }
            for x in (l_doc.get("ag_active_locks") or [])
            if isinstance(x, dict)
        ]
        sessions, recent_talks = parse_board_summary(board_md)
        counts = {
            "need_owner": sum(1 for p in proposals if p["owner_gate"] == "needed" and p["status"] not in ("done", "rejected")),
            "review": sum(1 for p in proposals if p["status"] in ("review_requested", "changes_requested") and p["owner_gate"] != "held"),
            "agreed": sum(1 for p in proposals if p["status"] in ("agreed", "in_progress") and p["owner_gate"] == "approved"),
            "done": sum(1 for p in proposals if p["status"] == "done"),
            "locks": len(claude_locks) + len(ag_locks),
        }
        return {
            "source": "ops-board",
            "ref_sha": sha,
            "updated_at": _clip(p_doc.get("updated_at") or _now_kst(), 32),
            "fetched": fetched,
            "note": "",
            "counts": counts,
            "proposals": proposals,
            "locks": {"claude": claude_locks, "ag": ag_locks},
            "sessions": sessions,
            "recent_talks": recent_talks,
            "system": sys_info,
            "radar_scorecard": _clean_radar_scorecard(r_doc),
        }

    async def _sync_owner_notes_to_board(self, decisions: dict[str, dict[str, Any]]) -> bool:
        """임시 index 파일만 써서 Blog-Auto 작업 폴더를 전혀 건드리지 않고 ops-board 에 owner_notes.json 만 올린다."""
        repo = self.repo_dir()
        if repo is None:
            return False
        async with self._git_lock:
            has_origin = (await self._git(repo, "remote", "get-url", "origin"))[0] == 0
            if has_origin:
                await self._git(repo, "fetch", "-q", "--no-write-fetch-head", "origin",
                                "+ops-board:refs/remotes/origin/ops-board", timeout=10.0)
            ref, _ = await self._pick_ref(repo)
            if not ref:
                return False
            rc, parent_out, _ = await self._git(repo, "rev-parse", ref)
            if rc != 0 or not parent_out.strip():
                return False
            parent = parent_out.decode("utf-8").strip()
            payload = json.dumps(
                {"schema_version": 1, "updated_at": _now_kst(), "decisions": decisions},
                ensure_ascii=False, indent=2,
            ).encode("utf-8") + b"\n"
            rc, blob_out, _ = await self._git(repo, "hash-object", "-w", "--stdin", stdin=payload)
            if rc != 0 or not blob_out.strip():
                return False
            blob = blob_out.decode("utf-8").strip()

            fd, idx_path = tempfile.mkstemp(prefix="multi_idx_")
            os.close(fd)
            Path(idx_path).unlink(missing_ok=True)
            env = {**os.environ, "GIT_INDEX_FILE": idx_path}
            try:
                if (await self._git(repo, "read-tree", parent, env=env))[0] != 0:
                    return False
                if (await self._git(repo, "update-index", "--add", "--cacheinfo",
                                    f"100644,{blob},ag_hub/owner_notes.json", env=env))[0] != 0:
                    return False
                rc, tree_out, _ = await self._git(repo, "write-tree", env=env)
                if rc != 0 or not tree_out.strip():
                    return False
                tree = tree_out.decode("utf-8").strip()
                cenv = {
                    **env,
                    "GIT_AUTHOR_NAME": "Dashboard",
                    "GIT_AUTHOR_EMAIL": "dashboard@local",
                    "GIT_COMMITTER_NAME": "Dashboard",
                    "GIT_COMMITTER_EMAIL": "dashboard@local",
                }
                rc, commit_out, _ = await self._git(
                    repo, "commit-tree", tree, "-p", parent, "-m", "ag_hub: update owner decision from dashboard",
                    env=cenv,
                )
                if rc != 0 or not commit_out.strip():
                    return False
                commit = commit_out.decode("utf-8").strip()
                if has_origin:
                    rc, _, _ = await self._git(repo, "push", "origin", f"{commit}:refs/heads/ops-board", timeout=10.0)
                    if rc == 0:
                        await self._git(repo, "update-ref", "refs/remotes/origin/ops-board", commit)
                        return True
                    return False
                # 원격이 없는 로컬 저장소(테스트 등)면 ops-board 가지만 갱신
                return (await self._git(repo, "update-ref", "refs/heads/ops-board", commit))[0] == 0
            finally:
                Path(idx_path).unlink(missing_ok=True)

    async def decide(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        pid = _clip(body.get("id"), 16)
        decision = _clip(body.get("decision"), 16)
        note = _clip(body.get("note"), NOTE_MAX)
        if not ID_RE.fullmatch(pid):
            return 400, {"status": "error", "code": "bad_id", "text": "안건 번호가 올바르지 않아요"}
        if decision not in DECISIONS:
            return 400, {"status": "error", "code": "bad_decision", "text": "승인·보류·초기화 중 하나를 골라 주세요"}
        data = self._local_decisions()
        if decision == "reset":
            data.pop(pid, None)
        else:
            data[pid] = {"decision": decision, "note": note, "at": _now_kst()}
        self._save_local_decisions(data)
        synced = False
        try:
            synced = await self._sync_owner_notes_to_board(data)
        except Exception as e:  # noqa: BLE001
            log.info("multi sync skipped: %s", type(e).__name__)
        return 200, {
            "status": "ok",
            "id": pid,
            "decision": decision,
            "note": note,
            "synced": synced,
            "text": "저장하고 보드에 올렸어요" if synced else "대시보드에 저장했어요",
        }

    def _load_watch_state(self) -> dict[str, Any]:
        db = getattr(getattr(self.api, "bot", None), "db", None)
        if db is None:
            return {}
        try:
            raw = json.loads(db.kv_get(KV_WATCH) or "{}")
        except (TypeError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def _save_watch_state(self, state: dict[str, Any]) -> None:
        db = getattr(getattr(self.api, "bot", None), "db", None)
        if db is None:
            return
        db.kv_set(KV_WATCH, json.dumps(state, ensure_ascii=False, separators=(",", ":")))

    def _load_claude_limit_state(self) -> dict[str, Any]:
        db = getattr(getattr(self.api, "bot", None), "db", None)
        if db is None:
            return {}
        try:
            raw = json.loads(db.kv_get(KV_CLAUDE_LIMIT) or "{}")
        except (TypeError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def _save_claude_limit_state(self, state: dict[str, Any]) -> None:
        db = getattr(getattr(self.api, "bot", None), "db", None)
        if db is None:
            return
        db.kv_set(KV_CLAUDE_LIMIT, json.dumps(state, ensure_ascii=False, separators=(",", ":")))

    def _load_blogauto_metrics(self) -> dict[str, Any]:
        """blogauto.json 읽기 전용 로드 (AI 토큰·네트워크 0원)."""
        settings = getattr(getattr(self.api, "bot", None), "settings", None)
        dash = getattr(settings, "dashboard", None)
        raw_path = getattr(dash, "blogauto_metrics_path", "") or ""
        if not raw_path:
            return {}
        p = Path(os.path.expanduser(str(raw_path)))
        try:
            if not p.is_file() or p.stat().st_size > 4_000_000:
                return {}
            data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    async def check_claude_limit_push(
        self,
        bot: Any,
        *,
        now: float | None = None,
        metrics_doc: dict[str, Any] | None = None,
    ) -> str:
        """blogauto.json 의 ai_cost(주간 사용률 >=88% 또는 클로드 구독 rest) 감지 시 한도 창당 1통 웹 푸시.
        - 밤 23:00~07:30 KST 무음 시간대에는 pending 보관 후 아침 07:30 이후 전달.
        - 같은 한도 창(resets_at / limit_until)에서는 최대 1통만 전송(중복 방지)."""
        ts = float(self.clock() if now is None else now)
        st = self._load_claude_limit_state()
        sent_windows: list[str] = [x for x in (st.get("sent_windows") or []) if isinstance(x, str)]
        sent_set = set(sent_windows)
        pending = st.get("pending") if isinstance(st.get("pending"), dict) and st["pending"].get("window_key") else None

        doc = self._load_blogauto_metrics() if metrics_doc is None else metrics_doc
        sig = extract_claude_limit_signal(doc, ts)
        if sig is not None and sig["window_key"] not in sent_set:
            pending = sig

        if not pending or pending["window_key"] in sent_set:
            if st.get("pending") is not None:
                st["pending"] = None
                self._save_claude_limit_state(st)
            return "idle"

        if is_quiet_kst(ts):
            st["pending"] = pending
            st["sent_windows"] = sent_windows[-24:]
            self._save_claude_limit_state(st)
            return "quiet"

        router = getattr(bot, "router", None)
        if router is None:
            st["pending"] = None
            self._save_claude_limit_state(st)
            return "no_router"

        has_devices = bool(router.devices()) if hasattr(router, "devices") else True
        sent = 0
        try:
            sent = int(await router.push_event(
                CLAUDE_LIMIT_TITLE,
                CLAUDE_LIMIT_BODY,
                url=PAGE,
                tag=CLAUDE_LIMIT_PUSH_TAG,
            ) or 0)
        except Exception as e:  # noqa: BLE001
            log.info("claude limit push failed: %s", type(e).__name__)
        if sent >= 1 or not has_devices:
            sent_windows.append(str(pending["window_key"]))
            st["sent_windows"] = sent_windows[-24:]
            st["pending"] = None
            st["last_pushed_at"] = ts
            self._save_claude_limit_state(st)
            return f"pushed:{sent}"
        st["pending"] = pending
        st["sent_windows"] = sent_windows[-24:]
        self._save_claude_limit_state(st)
        return "retry"

    async def watch_tick(self, bot: Any, *, now: float | None = None) -> str | None:
        """5분마다 무료 파이썬으로 ops-board 변화 + blogauto.json 클로드 한도를 확인해 웹 푸시 전송 (AI 토큰 0원).
        - 첫 실행은 기준선(init)만 저장해 부팅 스팸 0건.
        - Antigravity 본인이 남긴 줄은 무시.
        - 밤 23:00~07:30 KST 무음 시간대에는 pending 으로 보관했다가 아침 07:30 이후 전달."""
        ts = float(self.clock() if now is None else now)
        st = self._load_watch_state()
        if ts - float(st.get("checked_at") or 0) < WATCH_EVERY_S:
            return None

        try:
            await self.check_claude_limit_push(bot, now=ts)
        except Exception as e:  # noqa: BLE001
            log.info("claude limit watch check skipped: %s", type(e).__name__)

        repo = self.repo_dir()
        if repo is None:
            st["checked_at"] = ts
            self._save_watch_state(st)
            return None

        async with self._git_lock:
            await self._maybe_fetch(repo, force=False)
            ref, sha = await self._pick_ref(repo)
            if not ref or not sha:
                st["checked_at"] = ts
                self._save_watch_state(st)
                return None
            last_sha = str(st.get("last_sha") or "")
            need_read = (not st.get("init")) or (sha != last_sha)
            board_md = await self._show_text(repo, ref, "board.md") if need_read else ""
            p_doc = await self._show_json(repo, ref, "ag_hub/proposals.json") if need_read else {}

        st["checked_at"] = ts
        seen_list: list[str] = [x for x in (st.get("seen") or []) if isinstance(x, str)]
        seen_set = set(seen_list)
        pending: list[dict[str, str]] = [x for x in (st.get("pending") or []) if isinstance(x, dict) and x.get("fp")]

        if not st.get("init"):
            sigs = extract_watch_signals(board_md, p_doc)
            st["init"] = True
            st["last_sha"] = sha
            st["seen"] = [s["fp"] for s in sigs][-WATCH_SEEN_MAX:]
            st["pending"] = []
            self._save_watch_state(st)
            return "init"

        if sha != last_sha:
            sigs = extract_watch_signals(board_md, p_doc)
            pend_fps = {x["fp"] for x in pending}
            for s in sigs:
                fp = s["fp"]
                if fp not in seen_set:
                    seen_set.add(fp)
                    seen_list.append(fp)
                    if fp not in pend_fps:
                        pending.append(s)
                        pend_fps.add(fp)
            st["last_sha"] = sha
            st["seen"] = seen_list[-WATCH_SEEN_MAX:]

        if WATCH_PUSH_KINDS is not None:
            pending = [x for x in pending if x.get("kind") in WATCH_PUSH_KINDS]

        if not pending:
            st["pending"] = []
            self._save_watch_state(st)
            return "idle"

        if is_quiet_kst(ts):
            st["pending"] = pending[-12:]
            self._save_watch_state(st)
            return "quiet"

        router = getattr(bot, "router", None)
        if router is None:
            st["pending"] = []
            self._save_watch_state(st)
            return "no_router"

        first = pending[0]
        extra = f" 외 {len(pending) - 1}건" if len(pending) > 1 else ""
        title = "Deren Studio · 결정 필요" if first.get("kind") == "owner" else "Deren Studio · 클로드 새 글"
        body = f"{first['who']}: {first['text'][:68]}{extra} — Deren Studio에서 확인"
        has_devices = bool(router.devices()) if hasattr(router, "devices") else True
        sent = 0
        try:
            sent = int(await router.push_event(title, body, url=PAGE, tag=WATCH_PUSH_TAG) or 0)
        except Exception as e:  # noqa: BLE001
            log.info("multi board watch push failed: %s", type(e).__name__)
        if sent >= 1 or not has_devices:
            st["pending"] = []
            st["last_pushed_at"] = ts
            self._save_watch_state(st)
            return f"pushed:{sent}"
        st["pending"] = pending[-12:]
        self._save_watch_state(st)
        return "retry"


def is_quiet_kst(ts: float) -> bool:
    """밤 23:00 ~ 아침 07:30 KST 는 알림 무음 시간대."""
    dt = datetime.fromtimestamp(ts, KST)
    hm = (dt.hour, dt.minute)
    return hm >= WATCH_QUIET_START or hm < WATCH_QUIET_END


_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_RESET_LABEL_RE = re.compile(r"풀림\s*([0-9/\-:T ]{5,19})")
_ISO_DT_RE = re.compile(r"(20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?)")
_MD_HM_RE = re.compile(r"(\d{2})-(\d{2})[T ](\d{2}):(\d{2})")


def _parse_kst_dt(raw: Any, ref_dt: datetime) -> datetime | None:
    s = str(raw or "").strip()
    if not s:
        return None
    if m := _ISO_DT_RE.search(s):
        try:
            dt = datetime.fromisoformat(m.group(1).replace(" ", "T"))
            return dt.replace(tzinfo=KST) if dt.tzinfo is None else dt.astimezone(KST)
        except ValueError:
            pass
    if m := _MD_HM_RE.search(s):
        month, day, hour, minute = (int(m.group(i)) for i in range(1, 5))
        year = ref_dt.year
        if ref_dt.month == 12 and month == 1:
            year += 1
        elif ref_dt.month == 1 and month == 12:
            year -= 1
        try:
            return datetime(year, month, day, hour, minute, tzinfo=KST)
        except ValueError:
            return None
    return None


def _extract_util_pct(ac: dict[str, Any]) -> tuple[float | None, str]:
    """ai_cost 에서 주간 사용률(%)과 reset 표기 문자열을 추출한다."""
    pct: float | None = None
    reset_label = ""
    raw_week = ac.get("account_week_util_pct")
    if isinstance(raw_week, (int, float)) and not isinstance(raw_week, bool):
        pct = float(raw_week)
    au = ac.get("account_util")
    if isinstance(au, (int, float)) and not isinstance(au, bool):
        val = float(au)
        cand = val * 100.0 if 0.0 <= val <= 1.0 else val
        pct = cand if pct is None else max(pct, cand)
    elif isinstance(au, dict):
        for key in ("seven_day", "week", "seven_day_sonnet", "seven_day_opus"):
            v = au.get(key)
            if v is None:
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                val = float(v)
                cand = val * 100.0 if 0.0 <= val <= 1.0 else val
                pct = cand if pct is None else max(pct, cand)
            elif isinstance(v, str):
                if m := _PCT_RE.search(v):
                    cand = float(m.group(1))
                    pct = cand if pct is None else max(pct, cand)
                if not reset_label and (rm := _RESET_LABEL_RE.search(v)):
                    reset_label = rm.group(1).strip()
    return pct, reset_label


def extract_claude_limit_signal(metrics_doc: dict[str, Any] | None, now_ts: float) -> dict[str, Any] | None:
    """blogauto.json 의 `ai_cost` 에서 클로드 한도 임박(>=88%) 또는 휴식(rest/limit_hits) 신호를 추출 (AI 토큰 0원)."""
    if not isinstance(metrics_doc, dict):
        return None
    ac = metrics_doc.get("ai_cost")
    if not isinstance(ac, dict):
        return None
    now_dt = datetime.fromtimestamp(now_ts, KST)
    util_pct, reset_label = _extract_util_pct(ac)

    resting = bool(ac.get("cli_resting") is True)
    active_until_dt: datetime | None = None

    lim_dt = _parse_kst_dt(ac.get("limit_until"), now_dt)
    if lim_dt is not None and lim_dt > now_dt:
        resting = True
        active_until_dt = lim_dt

    snap_try = ac.get("snap_try")
    if isinstance(snap_try, dict) and str(snap_try.get("result") or "").strip().lower() == "rest":
        st_dt = _parse_kst_dt(snap_try.get("at"), now_dt)
        if st_dt is None or abs((now_dt - st_dt).total_seconds()) <= 86400:
            resting = True

    hits = ac.get("limit_hits")
    if isinstance(hits, list):
        for h in hits:
            dt: datetime | None = None
            if isinstance(h, dict):
                dt = _parse_kst_dt(h.get("until"), now_dt)
            elif isinstance(h, str) and "풀림" in h:
                after = h.split("풀림", 1)[1]
                dt = _parse_kst_dt(after, now_dt)
            if dt is not None and dt > now_dt:
                resting = True
                if active_until_dt is None or dt > active_until_dt:
                    active_until_dt = dt

    is_high = util_pct is not None and util_pct >= CLAUDE_LIMIT_UTIL_PCT
    if not is_high and not resting:
        return None

    resets_at = ac.get("resets_at")
    if isinstance(resets_at, (int, float)) and not isinstance(resets_at, bool) and int(resets_at) > 0:
        window_key = f"reset:{int(resets_at)}"
    elif reset_label:
        window_key = f"util:{reset_label}"
    elif active_until_dt is not None:
        window_key = f"until:{active_until_dt.strftime('%Y-%m-%dT%H:%M')}"
    else:
        iso = now_dt.isocalendar()
        window_key = f"week:{iso.year}-W{iso.week:02d}"

    return {
        "window_key": window_key,
        "reason": "rest" if resting else "util",
        "util_pct": round(util_pct, 1) if util_pct is not None else None,
        "resting": resting,
        "until": active_until_dt.isoformat(timespec="minutes") if active_until_dt is not None else "",
    }


def _fp(tag: str, text: str) -> str:
    return hashlib.sha1(f"{tag}|{text}".encode()).hexdigest()[:12]


def extract_watch_signals(board_md: str, p_doc: dict[str, Any]) -> list[dict[str, str]]:
    """ops-board 의 board.md · proposals.json 에서 클로드 새 답장·주인 결정 필요 신호만 추출 (AI 토큰 0원)."""
    out: list[dict[str, str]] = []
    seen_local: set[str] = set()

    def add(kind: str, who: str, text: str) -> None:
        clean = _clip(text, 140)
        if not clean:
            return
        fp = _fp(kind, f"{who}|{clean}")
        if fp in seen_local:
            return
        seen_local.add(fp)
        out.append({"fp": fp, "kind": kind, "who": _clip(who, 32), "text": clean})

    section = ""
    for raw in (board_md or "").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if not line.startswith("- "):
            continue
        if not (section.startswith("진행 중인 일") or section.startswith("최근 소식")):
            continue
        if _SELF_LINE_RE.search(line):
            continue
        m_to = _TO_AG_RE.search(line)
        if m_to:
            sender = _clip(m_to.group(1), 28) or "클로드"
            if sender.lower() not in _SELF_AUTHORS:
                add("board", sender, line[2:])
            continue
        if "[넘김]" in line:
            add("handoff", "오류 넘김", line[2:])

    for raw in (p_doc.get("proposals") or []) if isinstance(p_doc, dict) else []:
        if not isinstance(raw, dict):
            continue
        pid = _clip(raw.get("id"), 16)
        status = _clip(raw.get("status"), 24)
        owner_gate = _clip(raw.get("owner_gate"), 24)
        if pid and owner_gate == "needed" and status not in ("done", "rejected"):
            add("owner", "결정 필요", f"{pid} {_clip(raw.get('title'), 80)}")
        for msg in raw.get("messages") or []:
            if not isinstance(msg, dict):
                continue
            who = _clip(msg.get("who"), 32)
            if not who or who.lower() in _SELF_AUTHORS:
                continue
            txt = _clip(msg.get("text"), 110)
            if txt:
                add("msg", who, f"{pid} · {txt}" if pid else txt)

    return out


def register(web: Any, api: Any, *, repo_dir: Path | None = None, clock: Any = time.time) -> MultiHub:
    hub = MultiHub(api, repo_dir=repo_dir, clock=clock)
    get_rate = RateWindow(60.0, 120)
    post_rate = RateWindow(60.0, 30)
    ns = {"Cache-Control": "no-store"}

    def j(code: int, payload: dict[str, Any]) -> tuple[int, str, str, dict[str, str]]:
        return code, json.dumps(payload, ensure_ascii=False), JT, ns

    async def root(query: dict[str, str]) -> Any:
        return 301, PAGE, None, ns

    async def page_get(query: dict[str, str], headers: dict[str, str]) -> Any:
        boot = {"csrf": api.csrf_token(headers), "v": 1}
        return 200, page_html(boot), HT, _page_headers()

    async def state_get(query: dict[str, str], headers: dict[str, str]) -> Any:
        caller, _ident, _tok = api.caller(headers)
        if not get_rate.hit(caller.session):
            return j(429, {"status": "error", "code": "rate", "text": "잠시 뒤에 다시 열어 주세요"})
        refresh = str(query.get("refresh") or "") in ("1", "true", "yes")
        return j(200, await hub.state(refresh=refresh))

    async def decide_post(body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g
        if not post_rate.hit(caller.session):
            return j(429, {"status": "error", "code": "rate", "text": "잠시 뒤에 다시 눌러 주세요"})
        code, payload = await hub.decide(body if isinstance(body, dict) else {})
        api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="multi.decide",
            target=_clip((body or {}).get("id") if isinstance(body, dict) else "", 24),
            args={"decision": _clip((body or {}).get("decision") if isinstance(body, dict) else "", 16)},
            code=str(payload.get("code") or payload.get("status") or code),
            action_id=None,
        )
        return j(code, payload)

    web.route("/dashboard/multi", root)
    web.route("/dashboard/studio", root)
    web.route("/dashboard/studio/", root)
    web.route(PAGE, page_get, with_headers=True)
    web.route(API + "state", state_get, with_headers=True)
    web.route_json(API + "decide", decide_post, max_body=8 * 1024)
    return hub
