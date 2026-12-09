"""⑤ 코딩 (CtCI) — 문제 목록(한 번 뽑기) · 사다리(문제마다 딱 한 번 · Claude(good)) · 시험 정답 맞추기(샌드박스) · 간격 복습 · 주간 몫.

책 글은 git·로그·static 에 안 들어감 — jobprep-data/ctci/ 에만, API 답은 no-store (로그인 아래).
뽑기 순수 함수(split_questions·find_solutions·verify·apply_overrides)는 tools/jobprep_ctci_extract.py 가 PDF 글로 부른다.
"""

from __future__ import annotations

import asyncio
import difflib
import json
import logging
import math
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard.jobprep.store import JpError, clip

log = logging.getLogger(__name__)
KST = ZoneInfo("Asia/Seoul")

EXPECTED = [9, 8, 6, 12, 8, 10, 12, 14, 8, 11, 6, 11, 8, 7, 7, 26, 26]  # 장별 문제 수 (합 189)
CODE_CH = {1, 2, 3, 4, 5, 8, 10, 16, 17}
ORDER = [1, 2, 3, 10, 4, 8, 5, 16, 17]  # 선이수 순: 배열→연결리스트→스택/큐→정렬·이진탐색→트리·그래프→재귀·DP→비트→중급→고급
EXPLAIN_ORDER = [6, 7, 11, 14, 12, 13, 15, 9]  # 쉬운 논리·OOP → 테스팅 → DB → 언어 → 스레드 → 종합 시스템 설계
EXPLAIN_MIN_CODE_SOLVED = 3  # 첫 시작 직후 1장 기초를 최소 3문제 익힌 뒤 수·토 설명 문제 해금
EXPLAIN_PREREQ_CH: dict[int, tuple[int, ...]] = {
    6: (), 7: (), 11: (1,), 12: (2,), 13: (2,), 14: (4,), 15: (3,), 9: (4,),
}
EXPLAIN_PER_WEEK = 2
INTERVALS = [1, 3, 7, 21]
QID_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})$")
MIN_TESTS = 8
LADDER_VER = 1
LADDER_THINKING = 1024  # Gemini 생각 토큰 상한 (출력이 잘리지 않게 — 리뷰 11/22)
LADDER_RETRY_S = 3600
RUN_PER_MIN = 6
RUN_PER_DAY = 300
FOOT_RE = re.compile(r"^(Chapter \d.*|\d+ Cracking the Coding Interview.*|CrackingTheCoding.*|Cracking the Coding Interview, 6th Edition\s*|"
                     r"Solutions to Chapter.*)$")
HINTS_RE = re.compile(r"^\s*H[il1]nts\s*[:;]?\s*#")
SOL_RE = re.compile(r"SOLUT[I1l][O0]\S{0,4}")


# ── 뽑기 (순수 함수) ──
def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _lines(pages: list[str], a: int, b: int) -> list[tuple[int, str]]:
    out = []
    for i in range(a, min(b, len(pages))):
        for ln in (pages[i] or "").split("\n"):
            if not FOOT_RE.match(ln.strip()):
                out.append((i, ln))
    return out


def split_questions(pages: list[str], ch_pages: list[int]) -> list[dict[str, Any]]:
    """ch_pages = [1장 시작, 2장 시작, …, 17장 시작, 풀이 시작] (전역 쪽 번호). 문제는 'Hints: #' 줄로 끝난다 → 장 안 차례로 번호."""
    out: list[dict[str, Any]] = []
    for c in range(len(ch_pages) - 1):
        ch = c + 1
        lines = _lines(pages, ch_pages[c], ch_pages[c + 1])
        k = next((j for j, (_i, ln) in enumerate(lines) if "Interview Questions" in ln), None)
        if k is None:
            k = next((j for j, (_i, ln) in enumerate(lines) if re.match(rf"^\s*{ch}\s*[.,]\s*1\s", ln)), 0) - 1
        cur: list[tuple[int, str]] = []
        n = 0
        for i, ln in lines[k + 1:]:
            if HINTS_RE.match(ln):
                n += 1
                text = " ".join(x.strip() for _p, x in cur)
                m = re.search(rf"\b{ch}\s*[.,]\s*[\dOo]", text)
                if m:
                    text = text[m.start():]
                m2 = re.match(r"^\d{1,2}\s*[.,]\s*[\dOo]{1,2}(?:\s[o\d](?=\s))?\s*(.{1,60}?)\s*[:!;]\s?(.*)$", text)
                if m2:
                    title, body = m2.group(1), m2.group(2)
                else:
                    m3 = re.match(r"^\s*(?:\d{1,2}\s*[.,]\s*\d{1,2}\s+)*([A-Z][^:]{1,60}?)\s*[:!;]\s?(.*)$", text)
                    title, body = (m3.group(1), m3.group(2)) if m3 else ("", text)
                title = re.sub(r"^(\d{1,2}\s*[.,]\s*\d{1,2}\s+)+", "", title)
                title = re.sub(r"^[Oo0]\s+", "", title).replace("\ufffd", "e").strip()
                body = re.sub(rf"\s\b{ch}\s*\.\s*\d{{1,2}}\s(?=\s*{ch}\s*\.|\s*[A-Z])", " ", body)
                out.append({"qid": f"{ch}.{n}", "ch": ch, "title": title, "q_page": cur[0][0] if cur else ch_pages[c],
                            "question": body.strip(), "book_hints_raw": ln.strip()})
                cur = []
            else:
                cur.append((i, ln))
    return out


def split_chapter_theories(pages: list[str], ch_pages: list[int], *, part1_pages: int = 10**9,
                           big_o_span: tuple[int, int] | None = None) -> dict[int, dict[str, Any]]:
    """각 장 시작 쪽 ~ 'Interview Questions' 직전까지의 앞부분 이론 글 추출 (순수 함수). 0장은 big_o_span."""
    def part_of(p: int) -> tuple[int, int]:
        return (1, p + 1) if p < part1_pages else (2, p - part1_pages + 1)

    out: dict[int, dict[str, Any]] = {}
    if big_o_span and 0 <= big_o_span[0] < big_o_span[1]:
        a, b = big_o_span
        lines = _lines(pages, a, b)
        txt = "\n".join(ln.rstrip() for _i, ln in lines).strip()
        if txt:
            sp, sn = part_of(a)
            _ep, en = part_of(max(a, min(b, len(pages)) - 1))
            out[0] = {"ch": 0, "part": sp, "start_page": sn, "end_page": en, "text": txt[:60000]}
    for c in range(len(ch_pages) - 1):
        ch = c + 1
        lines = _lines(pages, ch_pages[c], ch_pages[c + 1])
        k = next((j for j, (_i, ln) in enumerate(lines) if "Interview Questions" in ln), None)
        if k is None:
            k = next((j for j, (_i, ln) in enumerate(lines) if re.match(rf"^\s*{ch}\s*[.,]\s*1\s", ln)), len(lines))
        intro = lines[:k]
        txt = "\n".join(ln.rstrip() for _i, ln in intro).strip()
        if not txt:
            continue
        first_p = intro[0][0]
        last_p = intro[-1][0]
        sp, sn = part_of(first_p)
        _ep, en = part_of(last_p)
        out[ch] = {"ch": ch, "part": sp, "start_page": sn, "end_page": en, "text": txt[:60000]}
    return out


def _title_in(nt: str, pre: str) -> bool:
    if not nt:
        return False
    if nt in pre:
        return True
    w = len(nt)
    sm = difflib.SequenceMatcher(None, nt, "", autojunk=False)
    for s in range(0, max(1, len(pre) - w + 1)):
        cand = pre[s:s + w + 1]
        if cand[:1] != nt[:1] and cand[1:2] != nt[1:2]:
            continue
        sm.set_seq2(cand)
        if sm.quick_ratio() >= 0.85 and sm.ratio() >= 0.85:
            return True
    return False


def find_solutions(pages: list[str], sol_pages: list[int], questions: list[dict[str, Any]]) -> list[str]:
    """sol_pages = [1장 풀이 시작, …, 17장 풀이 시작, 풀이 끝]. 질문마다 sol_page·sol_end·solution 을 채움. 짝 없는 qid 목록을 돌려줌."""
    missing = []
    for c in range(len(sol_pages) - 1):
        ch = c + 1
        a, b = sol_pages[c], sol_pages[c + 1]
        text, starts = "", []
        for i in range(a, min(b, len(pages))):
            starts.append((len(text), i))
            text += (pages[i] or "") + "\n"

        def page_at(off: int) -> int:
            p = a
            for s, i in starts:
                if s <= off:
                    p = i
            return p

        marks = [m.start() for m in SOL_RE.finditer(text)]
        qs = [q for q in questions if q["ch"] == ch]
        j = 0
        found: list[tuple[dict[str, Any], int]] = []
        for q in qs:
            nt = norm(q["title"])
            num = re.compile(rf"\b{ch}\s*[.,]\s*{q['qid'].split('.')[1]}\b")
            best = None
            for mi in range(j, len(marks)):
                raw_pre = text[max(0, marks[mi] - 1500):marks[mi]]
                if _title_in(nt, norm(raw_pre)) or (num.search(raw_pre[-700:]) and mi == j):
                    best = mi
                    break
            if best is None:
                missing.append(q["qid"])
                continue
            j = best + 1
            found.append((q, marks[best]))
        for k, (q, off) in enumerate(found):
            end = len(text)
            if k + 1 < len(found):
                nxt = found[k + 1][1]
                window = text[max(off, nxt - 1500):nxt]
                hs = list(re.finditer(rf"\n\s*{ch}\s*[.,]\s*[\dOo]{{1,2}}\s+\S", window))
                end = (max(off, nxt - 1500) + hs[-1].start()) if hs else max(off, nxt - 600)
            q["sol_page"] = page_at(off)
            q["sol_end"] = page_at(max(off, end - 1))
            q["solution"] = text[off:end].strip()
    return missing


def verify(questions: list[dict[str, Any]], missing: list[str]) -> list[str]:
    errs = []
    for ch, n in enumerate(EXPECTED, 1):
        got = sum(1 for q in questions if q["ch"] == ch)
        if got != n:
            errs.append(f"{ch}장: {got}개 (책 {n}개)")
    errs += [f"{qid}: 풀이 짝 없음" for qid in missing]
    return errs


def apply_overrides(questions: list[dict[str, Any]], over: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    by = {q["qid"]: q for q in questions}
    for qid, o in (over or {}).items():
        if qid in by and isinstance(o, dict):
            by[qid].update({k: v for k, v in o.items() if k in ("title", "q_page", "sol_page", "sol_end", "question", "solution")})
    return questions


def index_rows(questions: list[dict[str, Any]], part1_pages: int) -> list[dict[str, Any]]:
    def part(p: int | None) -> tuple[int | None, int | None]:
        if p is None:
            return None, None
        return (1, p + 1) if p < part1_pages else (2, p - part1_pages + 1)

    out = []
    for q in questions:
        qp, qn = part(q.get("q_page"))
        sp, sn = part(q.get("sol_page"))
        _ep, en = part(q.get("sol_end"))
        out.append({"qid": q["qid"], "ch": q["ch"], "ch_title": CH_TITLES.get(q["ch"], ""), "title": q["title"], "q_part": qp, "q_page": qn,
                    "sol_part": sp, "sol_page": sn, "sol_end": en, "kind": "code" if q["ch"] in CODE_CH else "explain"})
    return out


CH_TITLES = {1: "Arrays and Strings", 2: "Linked Lists", 3: "Stacks and Queues", 4: "Trees and Graphs", 5: "Bit Manipulation",
             6: "Math and Logic Puzzles", 7: "Object-Oriented Design", 8: "Recursion and Dynamic Programming", 9: "System Design and Scalability",
             10: "Sorting and Searching", 11: "Testing", 12: "C and C++", 13: "Java", 14: "Databases", 15: "Threads and Locks", 16: "Moderate",
             17: "Hard"}

CH_KO = {
    1: "배열과 문자열", 2: "연결 리스트", 3: "스택과 큐", 4: "트리와 그래프", 5: "비트 연산",
    6: "수학·논리 퍼즐", 7: "객체지향 설계", 8: "재귀와 동적 계획법", 9: "시스템 설계·확장성",
    10: "정렬과 탐색", 11: "테스팅", 12: "C와 C++", 13: "자바(Java)", 14: "데이터베이스",
    15: "스레드와 락", 16: "실전 중급", 17: "실전 고급",
}

STAGES = (
    {"key": "beginner", "label": "1단계 · 기초 자료구조", "level": "★☆☆ 입문",
     "desc": "배열·문자열 → 연결 리스트 → 스택·큐 순으로 기초를 먼저 탄탄히 다져요.", "chapters": [1, 2, 3]},
    {"key": "core", "label": "2단계 · 정렬·탐색·트리·DP", "level": "★★☆ 핵심",
     "desc": "정렬·이진탐색(10장)을 먼저 익힌 뒤 트리·그래프(4장) → 재귀·DP(8장) → 비트(5장)로 이어져요.", "chapters": [10, 4, 8, 5]},
    {"key": "concept", "label": "3단계 · 논리·CS·시스템 설계", "level": "★★☆ 개념·설계",
     "desc": "기초를 익힌 뒤 수·토요일마다 선이수가 충족된 개념·설계 장부터 차례대로 섞여요.", "chapters": [6, 7, 11, 14, 12, 13, 15, 9]},
    {"key": "advanced", "label": "4단계 · 실전 종합 심화", "level": "★★★ 실전",
     "desc": "앞 단계의 모든 도구를 조합해 실전 중급(16장)·고급(17장)으로 마무리해요.", "chapters": [16, 17]},
)
CH_STAGE = {ch: s for s in STAGES for ch in s["chapters"]}
CURRICULUM_ORDER = [ch for s in STAGES for ch in s["chapters"]]


# ── 책 자료 읽기 ──
def ctci_dir(jp: Any) -> Path:
    return jp.store.root / "ctci"


def load_index(jp: Any) -> list[dict[str, Any]]:
    cache = getattr(jp, "_ctci_index", None)
    p = ctci_dir(jp) / "index.json"
    try:
        mt = p.stat().st_mtime
    except OSError:
        return []
    if cache and cache[0] == mt:
        return cache[1]
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = [r for r in rows if isinstance(r, dict) and QID_RE.match(str(r.get("qid") or ""))]
    jp._ctci_index = (mt, rows)
    return rows


def load_text(jp: Any, qid: str) -> dict[str, Any]:
    if not QID_RE.match(qid or ""):
        return {}
    try:
        return json.loads((ctci_dir(jp) / "text" / f"{qid}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def qsort(qid: str) -> tuple[int, int]:
    m = QID_RE.match(qid)
    return (int(m.group(1)), int(m.group(2))) if m else (99, 99)


# ── 진도·복습·몫 ──
def today(jp: Any) -> date:
    return datetime.fromtimestamp(jp.clock(), KST).date()


def progress_map(jp: Any) -> dict[str, dict[str, Any]]:
    return {r["qid"]: r for r in jp.store.q("SELECT * FROM ctci_progress")}


def schedule_review(jp: Any, qid: str, *, reset: bool) -> None:
    r = jp.store.one("SELECT n FROM reviews WHERE qid=?", (qid,))
    n = 0 if (reset or r is None) else int(r["n"])
    if n >= len(INTERVALS):
        jp.store.x("DELETE FROM reviews WHERE qid=?", (qid,))
        return
    due = (today(jp) + timedelta(days=INTERVALS[n])).isoformat()
    jp.store.x("INSERT INTO reviews (qid, due, n) VALUES (?,?,?) ON CONFLICT(qid) DO UPDATE SET due=excluded.due, n=excluded.n", (qid, due, n + 1))


def mark_solved(jp: Any, qid: str) -> None:
    p = jp.store.one("SELECT * FROM ctci_progress WHERE qid=?", (qid,)) or {}
    helped = int(p.get("opened_hints") or 0) >= 3 or bool(p.get("saw_solution"))
    first = p.get("state") != "solved"
    jp.store.x("INSERT INTO ctci_progress (qid, state, solved_at, clean) VALUES (?, 'solved', ?, ?) ON CONFLICT(qid) DO UPDATE SET state='solved', "
               "solved_at=COALESCE(solved_at, excluded.solved_at), clean=excluded.clean",
               (qid, jp.clock(), 0 if (helped or int(p.get("opened_hints") or 0) > 0) else 1))
    if first:
        schedule_review(jp, qid, reset=True)
    else:
        schedule_review(jp, qid, reset=helped)


def _streak_days(prog: dict[str, dict[str, Any]], cur: date) -> int:
    days: set[date] = set()
    for r in prog.values():
        ts = float(r.get("solved_at") or 0)
        if r.get("state") == "solved" and ts > 0:
            days.add(datetime.fromtimestamp(ts, KST).date())
    if not days:
        return 0
    d = cur if cur in days else (cur - timedelta(days=1) if (cur - timedelta(days=1)) in days else None)
    if d is None:
        return 0
    n = 0
    while d in days:
        n += 1
        d -= timedelta(days=1)
    return n


def quota(jp: Any) -> dict[str, Any]:
    idx = load_index(jp)
    prog = progress_map(jp)
    total = len(idx)
    solved = sum(1 for r in idx if (prog.get(r["qid"]) or {}).get("state") == "solved")
    remain = total - solved
    t = today(jp)
    try:
        finish = date.fromisoformat(jp.cfg().book_finish_by)
    except ValueError:
        finish = t + timedelta(days=280)
    days_left = max(0, (finish - t).days)
    weeks = max(1, math.ceil(max(1, days_left) / 7))
    per_week = math.ceil(remain / weeks) if remain else 0
    per_day = max(2, math.ceil(per_week / 7)) if remain else 0
    week_start = t - timedelta(days=t.weekday())
    ws = datetime(week_start.year, week_start.month, week_start.day, tzinfo=KST).timestamp()
    ds = datetime(t.year, t.month, t.day, tzinfo=KST).timestamp()
    done_week = sum(1 for r in prog.values() if r.get("state") == "solved" and float(r.get("solved_at") or 0) >= ws)
    done_today = sum(1 for r in prog.values() if r.get("state") == "solved" and float(r.get("solved_at") or 0) >= ds)
    pct = round(solved * 100 / total, 1) if total else 0.0
    est_days = math.ceil(remain / per_day) if (remain and per_day) else 0
    course_days = math.ceil(total / max(2, per_day)) if total else 0
    return {"total": total, "solved": solved, "remain": remain, "weeks": weeks, "per_week": per_week, "per_day": per_day,
            "week_done": done_week, "week_left": max(0, per_week - done_week), "today_done": done_today, "pct": pct,
            "days_left": days_left, "est_days": est_days, "course_days": course_days, "finish_by": finish.isoformat(),
            "streak": _streak_days(prog, t)}


def _chapter_solved_done(idx: list[dict[str, Any]], prog: dict[str, dict[str, Any]], ch: int) -> bool:
    rows = [r for r in idx if r["ch"] == ch]
    return bool(rows) and all((prog.get(r["qid"]) or {}).get("state") == "solved" for r in rows)


def next_new(jp: Any, n: int) -> list[dict[str, Any]]:
    idx = load_index(jp)
    prog = progress_map(jp)
    open_ = [r for r in idx if (prog.get(r["qid"]) or {}).get("state") != "solved"]
    code = sorted((r for r in open_ if r["ch"] in CODE_CH), key=lambda r: (ORDER.index(r["ch"]) if r["ch"] in ORDER else 99, qsort(r["qid"])[1]))
    ex_pos = {ch: i for i, ch in enumerate(EXPLAIN_ORDER)}
    explain_all = sorted((r for r in open_ if r["ch"] not in CODE_CH), key=lambda r: (ex_pos.get(r["ch"], 99), qsort(r["qid"])[1]))
    code_solved_n = sum(1 for r in idx if r["ch"] in CODE_CH and (prog.get(r["qid"]) or {}).get("state") == "solved")
    # 선이수 게이트: 기초 코드 문제를 최소 3개 이상 푼 뒤 + 해당 장의 선수 코드 장을 끝낸 설명 문제만 추천 (단, 코드 문제를 다 풀었으면 남은 설명 문제 모두 개방)
    explain = [
        r for r in explain_all
        if not code or (code_solved_n >= EXPLAIN_MIN_CODE_SOLVED and all(_chapter_solved_done(idx, prog, req) for req in EXPLAIN_PREREQ_CH.get(r["ch"], ())))
    ]
    t = today(jp)
    ws = datetime(*(t - timedelta(days=t.weekday())).timetuple()[:3], tzinfo=KST).timestamp()
    ex_done = sum(1 for qid, r in prog.items() if r.get("state") == "solved" and float(r.get("solved_at") or 0) >= ws
                  and qsort(qid)[0] not in CODE_CH)
    out = []
    if explain and ex_done < EXPLAIN_PER_WEEK and t.weekday() in (2, 5):  # 수·토에 선이수 충족 설명 문제 하나씩
        out.append(explain[0])
    out += code[:max(0, n - len(out))]
    if len(out) < n and not code:
        picked = {r["qid"] for r in out}
        out += [r for r in explain_all if r["qid"] not in picked][:n - len(out)]
    return out[:n]


def due_reviews(jp: Any) -> list[dict[str, Any]]:
    t = today(jp).isoformat()
    by = {r["qid"]: r for r in load_index(jp)}
    return [{**by[r["qid"]], "due": r["due"], "n": r["n"]} for r in jp.store.q("SELECT * FROM reviews WHERE due<=? ORDER BY due", (t,)) if r["qid"] in by]


def warmups_to_show(jp: Any, ch: int) -> int:
    rows = [r for r in jp.store.q("SELECT * FROM ctci_progress WHERE state='solved' ORDER BY solved_at DESC") if qsort(r["qid"])[0] == ch][:3]
    if len(rows) < 3:
        return 2
    if any(int(r.get("opened_hints") or 0) > 0 or r.get("saw_solution") for r in rows):
        return 3
    if all(int(r.get("clean") or 0) for r in rows):
        return 1
    return 2


# ── 사다리 ──
ITEM = {"type": "object", "properties": {"title": {"type": "string"}, "statement": {"type": "string"}, "fn": {"type": "string"},
        "compare": {"type": "string", "enum": ["exact", "unordered", "float", "any_of"]}, "codec": {"type": "string", "enum": ["none", "linked_list", "tree"]},
        "tests": {"type": "array", "items": {"type": "object", "properties": {"args": {"type": "array", "items": {}}, "expected": {}},
                                             "required": ["args", "expected"]}},
        "ref_solution": {"type": "string"}}, "required": ["title", "statement", "fn", "compare", "codec", "tests", "ref_solution"]}
LADDER_SCHEMA = {"type": "object", "properties": {
    "concept": {"type": "string"}, "warmups": {"type": "array", "items": ITEM}, "hints": {"type": "array", "items": {"type": "string"}},
    "twist": {"type": "string"}, "book": ITEM, "leetcode": {"type": "array", "items": {"type": "object", "properties": {
        "name": {"type": "string"}, "url": {"type": "string"}}, "required": ["name", "url"]}}},
    "required": ["concept", "warmups", "hints", "twist", "book", "leetcode"]}
EXPLAIN_SCHEMA = {"type": "object", "properties": {"concept": {"type": "string"}, "hints": {"type": "array", "items": {"type": "string"}},
                  "twist": {"type": "string"}, "rubric": {"type": "array", "items": {"type": "string"}}}, "required": ["concept", "hints", "twist", "rubric"]}
LADDER_SYSTEM = ("너는 코딩 면접 튜터다. 학생은 이 주제를 처음 본다고 생각하고 한국어로 아주 자세히 설명한다(비유·글자 그림(ASCII)·작은 예를 손으로 따라가기). "
                 "코드는 파이썬. 시험은 함수 인자(args 배열)와 기대값(expected)만 적는다 — 연결 리스트는 리스트로, 트리는 레벨 순서 리스트(None 포함)로 적고 codec 을 맞춘다.")


def ladder_prompt(q: dict[str, Any], text: dict[str, Any]) -> str:
    return (f"CtCI {q['qid']} {q['title']} ({q.get('ch_title', '')})\n문제:\n{(text.get('question') or '')[:2500]}\n\n"
            "만들 것: concept(개념 설명) · warmups 2~3개(중급부터, 각 title·statement·fn·compare·codec·tests 6~10개·ref_solution) · "
            "hints 3개(방향 → 자료구조 → 거의 풀이) · twist(한 단계 더) · book(이 책 문제를 함수로: fn·compare·codec·tests 12~20개(작은 것·경계·큰 것)·"
            "ref_solution) · leetcode 2~3개(비슷한 문제 이름·https://leetcode.com/problems/… 주소).")


async def _valid_tests(jp: Any, item: dict[str, Any]) -> list[dict[str, Any]]:
    tests = {"fn": item.get("fn") or "", "cases": [c for c in (item.get("tests") or []) if isinstance(c, dict) and isinstance(c.get("args"), list)][:30],
             "compare": item.get("compare") or "exact", "codec": item.get("codec") or "none"}
    if not tests["cases"] or not tests["fn"]:
        return []
    res = await jp.sandbox.run(str(item.get("ref_solution") or ""), tests)
    return [c for c, r in zip(tests["cases"], res.get("cases") or [], strict=False) if r.get("ok")]


async def make_ladder(jp: Any, qid: str) -> dict[str, Any]:
    by = {r["qid"]: r for r in load_index(jp)}
    q = by.get(qid)
    if q is None:
        raise JpError(404, "no_q", "그 문제가 목록에 없어요")
    text = load_text(jp, qid)
    if q["kind"] != "code":
        out = await jp.llm.ask(f"ctci.ladder:{qid}:v{LADDER_VER}", "good", LADDER_SYSTEM,
                                  f"CtCI {qid} {q['title']}\n문제:\n{(text.get('question') or '')[:2500]}\n\n설명 문제다. concept·hints 3개·twist·"
                                  "rubric(좋은 답에 꼭 들어갈 요점 4~6개)을 만들어 줘.", schema=EXPLAIN_SCHEMA, ver=LADDER_VER, thinking=LADDER_THINKING, max_tokens=8000)
        lad = {"kind": "explain", **out}
        jp.store.kv_set(f"ladder:{qid}", lad)
        return lad
    best: dict[str, Any] | None = None
    for attempt in range(2):
        raw = await jp.llm.ask(f"ctci.ladder:{qid}:v{LADDER_VER}", "good", LADDER_SYSTEM, ladder_prompt(q, text), schema=LADDER_SCHEMA,
                                  ver=LADDER_VER + attempt * 100, max_tokens=16000, thinking=LADDER_THINKING)
        book = dict(raw.get("book") or {})
        book["tests"] = await _valid_tests(jp, book)
        warm = []
        for w in (raw.get("warmups") or [])[:3]:
            w = dict(w)
            w["tests"] = await _valid_tests(jp, w)
            if len(w["tests"]) >= 3:
                warm.append(w)
        lad = {"kind": "code", "concept": raw.get("concept") or "", "warmups": warm, "hints": (raw.get("hints") or [])[:3],
               "twist": raw.get("twist") or "", "book": book, "leetcode": [x for x in (raw.get("leetcode") or [])
                                                                             if str(x.get("url") or "").startswith("https://leetcode.com/")][:3],
               "tests_ready": len(book["tests"]) >= MIN_TESTS}
        if best is None or len(book["tests"]) > len(best["book"]["tests"]):
            best = lad
        if lad["tests_ready"]:
            break
    assert best is not None
    jp.store.kv_set(f"ladder:{qid}", best)
    return best


def ladder(jp: Any, qid: str) -> dict[str, Any] | None:
    return jp.store.kv_get(f"ladder:{qid}")


def ladder_err(jp: Any, qid: str) -> dict[str, Any] | None:
    """최근(LADDER_RETRY_S 안) 만들기 실패 {at, why} — 그동안은 다시 부르지 않음."""
    e = jp.store.kv_get(f"ladder_err:{qid}")
    return e if isinstance(e, dict) and jp.clock() - float(e.get("at") or 0) < LADDER_RETRY_S else None


def start_ladder(jp: Any, qid: str) -> bool:
    """뒤에서 만들기 (도는 중이거나 1시간 안에 실패했으면 그대로). True = 시작함."""
    busy = jp.bg.get(f"ladder:{qid}")
    if (busy is not None and not busy.done()) or ladder_err(jp, qid):
        return False

    async def go() -> None:
        try:
            await make_ladder(jp, qid)
        except Exception as e:  # noqa: BLE001
            jp.store.kv_set(f"ladder_err:{qid}", {"at": jp.clock(), "why": getattr(e, "text", type(e).__name__)})
            log.info("jobprep ladder %s: %s", qid, type(e).__name__)

    jp.bg[f"ladder:{qid}"] = asyncio.ensure_future(go())
    return True


async def pregen(jp: Any, n: int | None = None) -> int:
    """밤 03:30 — 다음 문제 사다리를 조금씩 (하루 ladder_prebuild_daily_usd(~$1) · 최대 ladder_prebuild_max 개). 나머지는 열 때 만듦.
    한 번 만든 사다리는 캐시 · 실패한 문제는 1시간 쉼."""
    cfg = jp.cfg()
    n = int(cfg.ladder_prebuild_max if n is None else n)
    budget = float(cfg.ladder_prebuild_daily_usd)
    made = 0
    for r in next_new(jp, 30):
        if made >= n or jp.llm.kind_spent_today("ctci.ladder") >= budget:
            break
        if ladder(jp, r["qid"]) is None and not ladder_err(jp, r["qid"]):
            try:
                await make_ladder(jp, r["qid"])
                made += 1
            except Exception as e:  # noqa: BLE001
                jp.store.kv_set(f"ladder_err:{r['qid']}", {"at": jp.clock(), "why": getattr(e, "text", type(e).__name__)})
    return made


# ── 화면 ──
def public_item(item: dict[str, Any], *, with_tests: bool = True) -> dict[str, Any]:
    tests = item.get("tests") or []
    return {"title": item.get("title") or "", "statement": item.get("statement") or "", "fn": item.get("fn") or "",
            "examples": tests[:2] if with_tests else [], "n_tests": len(tests)}


def _ladder_qids(jp: Any) -> set[str]:
    rows = jp.store.q("SELECT k FROM kv WHERE k LIKE 'ladder:%'")
    return {str(r["k"])[7:] for r in rows}


def _curriculum_sorted(idx: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pos = {ch: i for i, ch in enumerate(CURRICULUM_ORDER)}
    return sorted(idx, key=lambda r: (pos.get(r["ch"], 99), qsort(r["qid"])[1]))


def today_view(jp: Any) -> dict[str, Any]:
    from dealbot.dashboard.jobprep import ctci_theory

    idx = load_index(jp)
    if not idx:
        return {"ready": False, "text": "CtCI 목록을 아직 만들지 않았어요 (tools/jobprep_ctci_extract.py 한 번)",
                "theory_progress": ctci_theory.progress_summary(jp)}
    qt = quota(jp)
    prog = progress_map(jp)
    lads = _ladder_qids(jp)
    dm = ctci_theory.done_map(jp)
    rev_map = {r["qid"]: r for r in jp.store.q("SELECT qid, due, n FROM reviews")}
    pos = {ch: i + 1 for i, ch in enumerate(CURRICULUM_ORDER)}
    chapters = []
    for ch in range(1, 18):
        rows = sorted((r for r in idx if r["ch"] == ch), key=lambda r: qsort(r["qid"]))
        st = CH_STAGE.get(ch, STAGES[-1])
        solved_n = sum(1 for r in rows if (prog.get(r["qid"]) or {}).get("state") == "solved")
        stuck_n = sum(1 for r in rows if (prog.get(r["qid"]) or {}).get("state") == "stuck")
        qs = []
        for r in rows:
            p = prog.get(r["qid"]) or {}
            rv = rev_map.get(r["qid"])
            qs.append({"qid": r["qid"], "title": r["title"], "kind": r.get("kind") or ("code" if ch in CODE_CH else "explain"),
                       "state": p.get("state") or "open", "ladder": r["qid"] in lads,
                       "review_due": rv["due"] if rv else None, "review_n": int(rv["n"]) if rv else 0})
        chapters.append({"ch": ch, "title": CH_TITLES[ch], "title_ko": CH_KO.get(ch, ""), "n": len(rows), "solved": solved_n,
                         "stuck": stuck_n, "pct": round(solved_n * 100 / len(rows)) if rows else 0,
                         "kind": "code" if ch in CODE_CH else "explain", "stage": st["key"], "stage_label": st["label"],
                         "level": st["level"], "order_idx": pos.get(ch, 99), "theory_done": str(ch) in dm,
                         "has_book_theory": ctci_theory.load_book_theory(jp, ch) is not None, "questions": qs})
    new = []
    for r in next_new(jp, max(2, qt["per_day"])):
        st = CH_STAGE.get(r["ch"], STAGES[-1])
        new.append({**r, "ch_title_ko": CH_KO.get(r["ch"], ""), "stage": st["key"], "stage_label": st["label"],
                    "level": st["level"], "ladder": r["qid"] in lads, "theory_done": str(r["ch"]) in dm})
    reviews = []
    for r in due_reviews(jp):
        st = CH_STAGE.get(r["ch"], STAGES[-1])
        reviews.append({**r, "ch_title_ko": CH_KO.get(r["ch"], ""), "stage_label": st["label"], "level": st["level"]})
    stages = [{"key": s["key"], "label": s["label"], "level": s["level"], "desc": s["desc"], "chapters": list(s["chapters"])} for s in STAGES]
    return {"ready": True, "quota": qt, "new": new, "reviews": reviews, "chapters": chapters, "stages": stages,
            "theory_progress": ctci_theory.progress_summary(jp), "theory_python_done": "-1" in dm, "theory_zero_done": "0" in dm,
            "service_mode": bool(jp.store.kv_get("service_mode", False)), "sandbox": {"mode": jp.sandbox.mode(), "strong": jp.sandbox.strong()}}


def q_view(jp: Any, qid: str) -> dict[str, Any]:
    idx = load_index(jp)
    by = {r["qid"]: r for r in idx}
    q = by.get(qid)
    if q is None:
        raise JpError(404, "no_q", "그 문제가 목록에 없어요")
    ordered = _curriculum_sorted(idx)
    qids = [r["qid"] for r in ordered]
    cur_i = qids.index(qid) if qid in qids else -1
    prev_qid = qids[cur_i - 1] if cur_i > 0 else None
    next_qid = qids[cur_i + 1] if (0 <= cur_i < len(qids) - 1) else None
    st = CH_STAGE.get(q["ch"], STAGES[-1])
    rev = jp.store.one("SELECT due, n FROM reviews WHERE qid=?", (qid,))
    meta = {"prev_qid": prev_qid, "next_qid": next_qid, "ch_title_ko": CH_KO.get(q["ch"], ""),
            "stage_label": st["label"], "level": st["level"], "service_mode": bool(jp.store.kv_get("service_mode", False)),
            "review": {"due": rev["due"], "n": int(rev["n"])} if rev else None}
    text = load_text(jp, qid)
    lad = ladder(jp, qid)
    prog = jp.store.one("SELECT * FROM ctci_progress WHERE qid=?", (qid,)) or {}
    if lad is None:
        started = start_ladder(jp, qid)
        err = ladder_err(jp, qid)
        return {"q": q, "question": text.get("question") or "", "making": True, "started": started,
                "err": (err["why"] + " · 1시간 뒤 다시 만들어요") if err else "", **meta}
    shown = prog.get("warmups_shown")
    if shown is None:
        shown = warmups_to_show(jp, q["ch"])
        jp.store.x("INSERT INTO ctci_progress (qid, state, warmups_shown) VALUES (?, 'open', ?) ON CONFLICT(qid) DO UPDATE SET warmups_shown=excluded.warmups_shown",
                   (qid, shown))
    opened = int(prog.get("opened_hints") or 0)
    attempts = jp.store.q("SELECT id, item, passed, total, at FROM attempts WHERE qid=? ORDER BY at DESC LIMIT 10", (qid,))
    out: dict[str, Any] = {"q": q, "question": text.get("question") or "", "making": False, "concept": lad.get("concept") or "",
                           "hints": (lad.get("hints") or [])[:opened], "n_hints": len(lad.get("hints") or []), "twist": lad.get("twist") or "",
                           "state": prog.get("state") or "open", "saw_solution": bool(prog.get("saw_solution")), "attempts": attempts,
                           "leetcode": lad.get("leetcode") or [], "kind": lad.get("kind"), **meta}
    if lad.get("kind") == "code":
        out["warmups"] = [public_item(w) for w in lad.get("warmups") or []]
        out["warmups_shown"] = int(shown)
        out["book"] = public_item(lad.get("book") or {})
        out["tests_ready"] = bool(lad.get("tests_ready"))
    else:
        out["rubric_n"] = len(lad.get("rubric") or [])
    if prog.get("saw_solution"):
        out["solution"] = text.get("solution") or ""
        out["ref_solution"] = (lad.get("book") or {}).get("ref_solution") or ""
    return out


def step(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    qid, st = str(body.get("qid") or ""), body.get("step")
    lad = ladder(jp, qid)
    if lad is None:
        raise JpError(409, "making", "아직 만드는 중이에요")
    jp.store.x("INSERT OR IGNORE INTO ctci_progress (qid, state) VALUES (?, 'open')", (qid,))
    if st == "hint":
        p = jp.store.one("SELECT opened_hints FROM ctci_progress WHERE qid=?", (qid,)) or {}
        n = min(len(lad.get("hints") or []), int(p.get("opened_hints") or 0) + 1)
        jp.store.x("UPDATE ctci_progress SET opened_hints=? WHERE qid=?", (n, qid))
        return {"hints": (lad.get("hints") or [])[:n]}
    if st == "solution":
        jp.store.x("UPDATE ctci_progress SET saw_solution=1 WHERE qid=?", (qid,))
        text = load_text(jp, qid)
        return {"solution": text.get("solution") or "", "ref_solution": (lad.get("book") or {}).get("ref_solution") or ""}
    raise JpError(400, "bad", "모르는 단계예요")


def _item(lad: dict[str, Any], item: str) -> dict[str, Any] | None:
    if item == "book":
        return lad.get("book")
    m = re.fullmatch(r"w(\d)", item or "")
    ws = lad.get("warmups") or []
    return ws[int(m.group(1))] if m and int(m.group(1)) < len(ws) else None


def run_gate(jp: Any) -> None:
    """코드 돌리기 상한: 1분 6번 · 하루 300번 · 여유 메모리 min_free_mb(400MB) 아래면 거절."""
    from dealbot.dashboard.jobprep import store as storemod

    now = jp.clock()
    recent = [t for t in getattr(jp, "_run_times", []) if now - t < 60]
    if len(recent) >= RUN_PER_MIN:
        raise JpError(429, "rate", f"채점은 1분에 {RUN_PER_MIN}번까지예요 — 잠깐 뒤 다시")
    day = datetime.fromtimestamp(now, KST).strftime("%Y-%m-%d")
    r = jp.store.one("SELECT n FROM usage WHERE day=? AND kind='sandbox'", (day,))
    if r and int(r["n"]) >= RUN_PER_DAY:
        raise JpError(429, "rate", f"오늘 채점 {RUN_PER_DAY}번을 다 썼어요 — 내일 다시")
    if storemod.mem_free_mb() < int(jp.cfg().min_free_mb):
        raise JpError(503, "low_mem", "서버 메모리가 모자라요 — 잠깐 뒤 다시")
    jp._run_times = [*recent, now]
    jp.store.x("INSERT INTO usage (day, kind, n, usd) VALUES (?, 'sandbox', 1, 0) ON CONFLICT(day, kind) DO UPDATE SET n=n+1", (day,))


async def run(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    qid, item, code = str(body.get("qid") or ""), str(body.get("item") or "book"), body.get("code")
    if not isinstance(code, str) or not code.strip():
        raise JpError(400, "empty", "코드를 넣어 주세요")
    lad = ladder(jp, qid)
    it = _item(lad or {}, item)
    if it is None or not it.get("tests"):
        raise JpError(409, "no_tests", "시험이 준비되지 않았어요 — 자기 채점으로 해 주세요")
    tests = {"fn": it["fn"], "cases": it["tests"], "compare": it.get("compare") or "exact", "codec": it.get("codec") or "none"}
    run_gate(jp)
    res = await jp.sandbox.run(code, tests)
    fail = None
    for c, r in zip(it["tests"], res.get("cases") or [], strict=False):
        if not r.get("ok"):
            fail = {"args": json.dumps(c["args"], ensure_ascii=False)[:300], "expected": json.dumps(c["expected"], ensure_ascii=False)[:200],
                    "got": r.get("got"), "err": r.get("err")}
            break
    if res.get("error") and fail is None:
        fail = {"args": "", "expected": "", "got": "", "err": res["error"]}
    aid = jp.store.x("INSERT INTO attempts (qid, item, code, passed, total, fail_case, at) VALUES (?,?,?,?,?,?,?)",
                     (qid, item, code[:50000], res["passed"], res["total"], json.dumps(fail, ensure_ascii=False) if fail else "", jp.clock()))
    passed_all = res["total"] > 0 and res["passed"] == res["total"]
    if passed_all and item == "book":
        mark_solved(jp, qid)
    return {"attempt_id": aid, "passed": res["passed"], "total": res["total"], "fail": fail, "stdout": res.get("stdout") or "",
            "solved": passed_all and item == "book", "mode": res.get("mode")}


FEEDBACK_SYSTEM = "너는 친절한 코딩 튜터다. 한국어로 짧게. 정답 코드나 풀이 전체는 말하지 않는다."


async def feedback(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    a = jp.store.one("SELECT * FROM attempts WHERE id=?", (body.get("attempt_id"),)) if isinstance(body.get("attempt_id"), int) else None
    if a is None:
        raise JpError(404, "gone", "그 채점 기록이 없어요")
    by = {r["qid"]: r for r in load_index(jp)}
    q = by.get(a["qid"], {})
    text = load_text(jp, a["qid"])
    ok = a["passed"] == a["total"]
    ask = ("통과했다. 시간/공간 복잡도와 더 나은 길만 3줄로." if ok else
           "실패했다. 왜 틀렸나(실패 입력·기대값·내 값) · 시간/공간 복잡도 · 고칠 점 · 다음 힌트 한 줄 (풀이는 말하지 않음).")
    reply = await jp.llm.ask("code.feedback", "fast", FEEDBACK_SYSTEM,
                                f"문제 {a['qid']} {q.get('title', '')}: {(text.get('question') or '')[:1200]}\n내 코드:\n{a['code'][:6000]}\n"
                                f"결과: {a['passed']}/{a['total']} · 실패한 경우: {a['fail_case'] or '-'}\n{ask}")
    jp.store.x("INSERT INTO chat (tab, ctx, role, model, text, at) VALUES ('code', ?, 'assistant', 'gemini', ?, ?)", (a["qid"], reply, jp.clock()))
    return {"text": reply}


async def compare(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    qid = str(body.get("qid") or "")
    text = load_text(jp, qid)
    if not text.get("solution"):
        raise JpError(404, "no_sol", "책 풀이 글이 없어요")
    last = jp.store.one("SELECT code FROM attempts WHERE qid=? AND item='book' ORDER BY at DESC LIMIT 1", (qid,))
    reply = await jp.llm.ask(f"code.compare:{qid}", "good", FEEDBACK_SYSTEM.replace("정답 코드나 풀이 전체는 말하지 않는다.", "책 풀이와 비교해 준다."),
                                f"책 풀이 요점:\n{text['solution'][:8000]}\n\n내 코드:\n{(last or {}).get('code', '(없음)')[:6000]}\n"
                                "책 풀이의 핵심 생각·복잡도와 내 코드의 차이를 한국어로 5줄 안에.")
    return {"text": reply}


async def self_grade(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    qid, result = str(body.get("qid") or ""), body.get("result")
    if result not in ("solved", "stuck", "explain"):
        raise JpError(400, "bad", "결과를 골라 주세요")
    jp.store.x("INSERT OR IGNORE INTO ctci_progress (qid, state) VALUES (?, 'open')", (qid,))
    if result == "solved":
        mark_solved(jp, qid)
        return {"ok": True}
    if result == "stuck":
        jp.store.x("UPDATE ctci_progress SET state='stuck' WHERE qid=? AND state<>'solved'", (qid,))
        return {"ok": True}
    answer = clip(body.get("text"), 6000)
    lad = ladder(jp, qid) or {}
    text = load_text(jp, qid)
    reply = await jp.llm.ask("code.explain", "good", FEEDBACK_SYSTEM,
                                f"설명 문제 {qid}. 요점: {json.dumps(lad.get('rubric') or [], ensure_ascii=False)}\n책 풀이 요점:\n{(text.get('solution') or '')[:5000]}\n"
                                f"내 답:\n{answer}\n빠진 요점·좋은 점·고칠 점을 한국어로 짧게.")
    return {"text": reply}


def set_mode(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    jp.store.kv_set("service_mode", bool(body.get("service")))
    return {"service_mode": bool(body.get("service"))}
