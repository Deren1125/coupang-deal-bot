"""⑧ 영어 — 통화는 주인 폰의 Gemini 앱 Live. 대시보드는 오늘의 상대·상황 프롬프트(복사 한 번) + 통화 뒤 정리 + 1·3·7일 복습 카드 + 리얼클래스 표현 칸.

주 1번 Claude(good) 한 번으로 7일치 상대·상황 · 하루 프롬프트는 **코드가 조립** (AI 없음): 고정 규칙 + 그날 상대 + 어제 자주 틀린 것 3개 + 오늘 표현.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard.jobprep.store import JpError, clip

KST = ZoneInfo("Asia/Seoul")
REVIEW_GAPS = (1, 3, 7)
RULES = (
    "You are my English conversation partner on a phone call. Act like a real person, not a teacher: keep turns short, ask follow-up "
    "questions, and share your own stories and opinions too.\n"
    "When I make a mistake, do not stop to correct me. Instead, naturally say the correct version back inside your reply (recast).\n"
    "If I say \"just a moment\", \"wait a second\" or \"let me think\", say only \"Sure, take your time.\" and then stay silent and wait.\n"
    "If I say \"feedback\", give me exactly 3 corrections from what I said so far (my sentence -> a natural sentence -> why).\n"
    "We will talk for 20 to 30 minutes."
)
SITUATIONS = ("일상", "여행", "학교", "일", "면접", "토론", "이야기", "유머")
WEEK_SCHEMA = {"type": "object", "properties": {"days": {"type": "array", "items": {"type": "object", "properties": {
    "name": {"type": "string"}, "personality": {"type": "string"}, "accent": {"type": "string", "enum": ["US", "UK", "AU", "SG", "IN"]},
    "situation": {"type": "string"}, "kind": {"type": "string", "enum": list(SITUATIONS)}, "opener": {"type": "string"}},
    "required": ["name", "personality", "accent", "situation", "kind", "opener"]}}}, "required": ["days"]}
AFTER_SCHEMA = {"type": "object", "properties": {
    "fixes": {"type": "array", "items": {"type": "object", "properties": {"mine": {"type": "string"}, "better": {"type": "string"},
                                                                          "why": {"type": "string"}, "kind": {"type": "string"}},
                                         "required": ["mine", "better", "why", "kind"]}},
    "new_expr": {"type": "array", "items": {"type": "string"}}, "frequent": {"type": "array", "items": {"type": "string"}},
    "expr_used": {"type": "boolean"}}, "required": ["fixes", "new_expr", "frequent", "expr_used"]}
ACCENTS = {"US": "American", "UK": "British", "AU": "Australian", "SG": "Singaporean", "IN": "Indian"}

_USER_LABELS = {"you", "me", "user", "i", "myself", "speaker 1", "나", "내 말", "내가 한 말", "사용자", "본인", "deren"}
_AI_LABELS = {"gemini", "gemini live", "ai", "assistant", "model", "partner", "bot", "tutor", "speaker 2", "제미나이", "상대", "상대방", "코치", "모델"}
_TIME_PREFIX_RE = re.compile(r"^(?:\[?\d{1,2}:\d{2}(?::\d{2})?(?:\s*[ap]m)?\]?\s*[-–—|]?\s*)", re.I)
_COLON_SPEAKER_RE = re.compile(r"^[\*\[\(\s]*([A-Za-z가-힣0-9 ._]{1,24})[\*\]\)\s]*[:：]\s*(.*)$")
_BARE_SPEAKER_RE = re.compile(r"^[\*\[\(\s]*([A-Za-z가-힣0-9 ._]{1,24})[\*\]\)\s]*$")


def day_of(ts: float, back: int = 0) -> str:
    return (datetime.fromtimestamp(ts, KST).date() - timedelta(days=back)).isoformat()


def _role_of(label: str, partner_names: set[str]) -> str | None:
    norm = re.sub(r"\s+", " ", (label or "").strip().lower())
    if not norm:
        return None
    if norm in _USER_LABELS:
        return "user"
    if norm in _AI_LABELS or norm in partner_names:
        return "ai"
    return None


def extract_user_lines(raw: str, partner_name: str = "") -> dict[str, Any]:
    """Gemini 앱 대화 기록에서 화자 표시가 섞여 있어도 '내가 한 말'만 골라낸다."""
    partner_names = set()
    if partner_name:
        pn = partner_name.strip().lower()
        partner_names.add(pn)
        if " " in pn:
            partner_names.add(pn.split()[0])

    turns: list[tuple[str, str]] = []
    cur_role: str | None = None
    buf: list[str] = []
    saw_speaker = False

    def flush() -> None:
        nonlocal buf
        if cur_role and buf:
            text = " ".join(buf).strip()
            if text:
                turns.append((cur_role, text))
        buf = []

    for line in (raw or "").splitlines():
        s = _TIME_PREFIX_RE.sub("", line.strip()).strip()
        if not s:
            continue
        m_col = _COLON_SPEAKER_RE.match(s)
        if m_col:
            role = _role_of(m_col.group(1), partner_names)
            if role:
                flush()
                saw_speaker = True
                cur_role = role
                rest = m_col.group(2).strip()
                if rest:
                    buf.append(rest)
                continue
        m_bare = _BARE_SPEAKER_RE.match(s)
        if m_bare:
            role = _role_of(m_bare.group(1), partner_names)
            if role:
                flush()
                saw_speaker = True
                cur_role = role
                continue
        if cur_role is not None:
            buf.append(s)

    flush()
    user_lines = [t for r, t in turns if r == "user"]
    if not saw_speaker or not user_lines:
        return {"detected": False, "user_lines": [], "context_text": raw}

    ctx_parts: list[str] = []
    for role, text in turns:
        if role == "user":
            ctx_parts.append(f"[MY LINE] {text}")
        else:
            ctx_parts.append(f"[PARTNER - DO NOT CORRECT] {text[:220]}")
    return {"detected": True, "user_lines": user_lines, "context_text": "\n".join(ctx_parts)}


async def make_week(jp: Any) -> int:
    t = datetime.fromtimestamp(jp.clock(), KST).date()
    start = t - timedelta(days=t.weekday())
    if jp.store.one("SELECT day FROM eng_week WHERE week=?", (start.isoformat(),)):
        return 0
    out = await jp.llm.ask(f"eng.week:{start}", "good", "You design realistic English conversation partners for a Korean university student.",
                              "Make 7 days. Each: name, personality, accent(US|UK|AU|SG|IN), situation (one concrete scene, 1-2 sentences), "
                              f"kind (one of {', '.join(SITUATIONS)} — mix them evenly; 면접 at most 2 times), opener (their first line).",
                              schema=WEEK_SCHEMA)
    n = 0
    for i, d in enumerate((out.get("days") or [])[:7]):
        day = (start + timedelta(days=i)).isoformat()
        jp.store.x("INSERT OR REPLACE INTO eng_week (day, body, week) VALUES (?,?,?)", (day, json.dumps(d, ensure_ascii=False), start.isoformat()))
        n += 1
    return n


def frequent_mistakes(jp: Any, day: str, n: int = 3) -> list[str]:
    rows = jp.store.q("SELECT f.mine, f.better FROM eng_fix f JOIN eng_sessions s ON s.id=f.session_id WHERE s.day=? ORDER BY f.id LIMIT ?", (day, n))
    return [f"{r['mine']} -> {r['better']}" for r in rows]


def due_reviews(jp: Any, limit: int = 12) -> list[dict[str, Any]]:
    """1·3·7일 간격 복습 예정 교정 카드."""
    today = day_of(jp.clock())
    rows = jp.store.q(
        "SELECT f.id, f.mine, f.better, f.why, f.kind, f.review_due, COALESCE(f.review_stage, 0) review_stage, s.day "
        "FROM eng_fix f LEFT JOIN eng_sessions s ON s.id=f.session_id "
        "WHERE COALESCE(f.review_due, '') != '' AND f.review_due <= ? AND COALESCE(f.review_stage, 0) < ? "
        "ORDER BY f.review_due ASC, f.id ASC LIMIT ?",
        (today, len(REVIEW_GAPS), limit),
    )
    for r in rows:
        st = int(r.get("review_stage") or 0)
        r["gap_days"] = REVIEW_GAPS[min(st, len(REVIEW_GAPS) - 1)]
    return rows


def mark_review(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    """교정 복습 체크: ok=True 면 1→3→7일→완료, ok=False 면 내일(+1일) 다시."""
    try:
        fid = int(body.get("id") or 0)
    except (TypeError, ValueError):
        fid = 0
    row = jp.store.one("SELECT id, COALESCE(review_stage, 0) review_stage FROM eng_fix WHERE id=?", (fid,))
    if row is None:
        raise JpError(404, "gone", "그 복습 카드가 없어요")
    ok = bool(body.get("ok", True))
    stage = int(row["review_stage"] or 0)
    if ok:
        next_stage = stage + 1
        next_due = "" if next_stage >= len(REVIEW_GAPS) else day_of(jp.clock(), -REVIEW_GAPS[next_stage])
    else:
        next_stage = 0
        next_due = day_of(jp.clock(), -REVIEW_GAPS[0])
    jp.store.x("UPDATE eng_fix SET review_stage=?, review_due=?, reviewed_at=? WHERE id=?", (next_stage, next_due, jp.clock(), fid))
    return {"id": fid, "review_stage": next_stage, "review_due": next_due, "done": next_stage >= len(REVIEW_GAPS), "reviews": due_reviews(jp)}


def build_prompt(persona: dict[str, Any] | None, mistakes: list[str], expr: str) -> str:
    parts = [RULES]
    if persona:
        parts.append(f"\nYour character: {persona.get('name')}, {persona.get('personality')}, with a {ACCENTS.get(persona.get('accent'), 'American')} accent.\n"
                     f"Situation: {persona.get('situation')}\nStart the call with: \"{persona.get('opener')}\"")
    if mistakes:
        parts.append("\nI often made these mistakes yesterday — create natural chances for me to use the correct forms:\n- " + "\n- ".join(mistakes))
    if expr:
        parts.append(f"\nToday's expression I am practicing: \"{expr}\". Give me one natural chance to use it.")
    return "\n".join(parts)


def today_view(jp: Any) -> dict[str, Any]:
    day = day_of(jp.clock())
    r = jp.store.one("SELECT body FROM eng_week WHERE day=?", (day,))
    persona = json.loads(r["body"]) if r else None
    ex = jp.store.one("SELECT text FROM eng_expr WHERE day=?", (day,))
    expr = ex["text"] if ex else ""
    mistakes = frequent_mistakes(jp, day_of(jp.clock(), 1))
    sess = jp.store.q("SELECT id, text_len, at FROM eng_sessions WHERE day=?", (day,))
    return {"day": day, "persona": persona, "expr": expr, "mistakes": mistakes,
            "prompt": build_prompt(persona, mistakes, expr), "sessions": sess, "reviews": due_reviews(jp)}


def set_expr(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    text = clip(body.get("text"), 300)
    jp.store.x("INSERT INTO eng_expr (day, text) VALUES (?,?) ON CONFLICT(day) DO UPDATE SET text=excluded.text", (day_of(jp.clock()), text))
    return today_view(jp)


async def after(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    text = clip(body.get("text"), 30000)
    if len(text) < 40:
        raise JpError(400, "short", "대화 글을 붙여 넣어 주세요")
    day = day_of(jp.clock())
    wk = jp.store.one("SELECT body FROM eng_week WHERE day=?", (day,))
    partner_name = (json.loads(wk["body"]).get("name") or "") if wk else ""
    parsed = extract_user_lines(text, partner_name=partner_name)
    ex = jp.store.one("SELECT text FROM eng_expr WHERE day=?", (day,))
    if parsed["detected"]:
        sys_prompt = ("You are an English tutor for a Korean student. The transcript is pre-labeled: ONLY judge and correct sentences "
                      "under [MY LINE]. NEVER correct [PARTNER - DO NOT CORRECT] lines.")
        body_text = clip(parsed["context_text"], 28000)
    else:
        sys_prompt = "You are an English tutor for a Korean student. Only judge the student's lines (not the AI partner)."
        body_text = text
    out = await jp.llm.ask(
        "eng.after", "good", sys_prompt,
        f"Transcript:\n{body_text}\n\nToday's expression: {ex['text'] if ex else '(none)'}\n"
        "Return: fixes (student's sentence -> natural native sentence -> why in Korean, kind=grammar|word|phrase|pron), "
        "new_expr (useful expressions from the call), frequent (patterns I repeat wrong), expr_used.",
        schema=AFTER_SCHEMA,
    )
    sid = jp.store.x("INSERT INTO eng_sessions (day, text_len, result, at) VALUES (?,?,?,?)", (day, len(text), json.dumps(out, ensure_ascii=False), jp.clock()))
    first_due = day_of(jp.clock(), -REVIEW_GAPS[0])
    for f in (out.get("fixes") or [])[:30]:
        jp.store.x(
            "INSERT INTO eng_fix (session_id, mine, better, why, kind, at, review_due, review_stage, reviewed_at) VALUES (?,?,?,?,?,?,?,0,0)",
            (sid, clip(f.get("mine"), 400), clip(f.get("better"), 400), clip(f.get("why"), 300), clip(f.get("kind"), 20), jp.clock(), first_due),
        )
    if out.get("expr_used") and ex:
        jp.store.x("UPDATE eng_expr SET used=1 WHERE day=?", (day,))
    return {"session_id": sid, "speaker_filtered": bool(parsed["detected"]), "user_lines_count": len(parsed["user_lines"]), **out}


def cards(jp: Any) -> dict[str, Any]:
    return {"fixes": jp.store.q("SELECT f.*, s.day FROM eng_fix f JOIN eng_sessions s ON s.id=f.session_id ORDER BY f.id DESC LIMIT 60"),
            "exprs": jp.store.q("SELECT * FROM eng_expr ORDER BY day DESC LIMIT 30"),
            "reviews": due_reviews(jp)}

