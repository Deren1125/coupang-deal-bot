"""⑦ 스피치·인문학.

스피치 카드 (주 3장): 지미 카 공식 채널 공개 영상의 **자막만** (영상 내려받기 없음 — yt-dlp --skip-download --write-auto-subs json3).
Claude(good) 이 자막에서 농담 3개 {setup, twist, t_start} 를 고르고, 쉼(초)은 코드가 낱말 시각의 빈틈으로 잰다. 카드에는 짧은 인용 + youtu.be 링크만.
유튜브가 서버를 막으면 우회(프록시·쿠키·로그인)하지 않고 실패 사유를 화면에 한 줄로 알린다. 주인이 유튜브 앱 '스크립트 보기'에서 복사한 자막을 붙여 넣어 카드를 직접 만들 수 있다.
따라 말하기: 녹음 → audio.measure → 말 빠르기·twist 앞 쉼·쉼 수를 원본과 나란히 막대 비교. AI 없음.
인문학: 하루 1주제 (3분 읽기 900~1100자, 1주제씩 안정 생성 · 매일 자동 보충 + 수동 만들기) + '30초로 설명' (주장→근거→한 줄 결론 구조 피드백).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard.jobprep import audio
from dealbot.dashboard.jobprep.store import JpError, clip

log = logging.getLogger(__name__)
KST = ZoneInfo("Asia/Seoul")
VID_RE = re.compile(r"(?:youtu\.be/|v=|/shorts/)([A-Za-z0-9_-]{11})")
VID_EXACT_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
TS_ONLY_RE = re.compile(r"^[\[\(]?(\d{1,2}):(\d{2})(?::(\d{2}))?[\]\)]?$")
TS_LEAD_RE = re.compile(r"^[\[\(]?(\d{1,2}):(\d{2})(?::(\d{2}))?[\]\)]?\s+(.+)$")
JOKES_SCHEMA = {"type": "object", "properties": {"jokes": {"type": "array", "items": {"type": "object", "properties": {
    "setup": {"type": "string"}, "twist": {"type": "string"}, "t_start": {"type": "number"}}, "required": ["setup", "twist", "t_start"]}}},
    "required": ["jokes"]}
HUMAN_SCHEMA = {"type": "object", "properties": {"topics": {"type": "array", "items": {"type": "object", "properties": {
    "title": {"type": "string"}, "body": {"type": "string"}}, "required": ["title", "body"]}}}, "required": ["topics"]}
HUMAN_ONE_SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}, "body": {"type": "string"}}, "required": ["title", "body"]}


def week_key(ts: float) -> str:
    d = datetime.fromtimestamp(ts, KST).date()
    return (d - timedelta(days=d.weekday())).isoformat()


def today_key(ts: float) -> str:
    return datetime.fromtimestamp(ts, KST).strftime("%Y-%m-%d")


def video_id(url: str) -> str | None:
    m = VID_RE.search(url or "")
    return m.group(1) if m else (url if VID_EXACT_RE.fullmatch(url or "") else None)


def _ytdlp_reason(stderr: str, code: int) -> tuple[str, str]:
    low = (stderr or "").lower()
    if code == -2:
        return "no_ytdlp", "yt-dlp가 설치되지 않았어요"
    if code == -1:
        return "yt_timeout", "유튜브 응답 시간이 초과됐어요 (자막 붙여넣기로 바로 만들 수 있어요)"
    if any(k in low for k in ("sign in to confirm", "not a bot", "429", "too many requests", "blocked", "cookies")):
        return "yt_blocked", "서버 IP에서 유튜브 자막 받기가 막혔어요 — 아래 '자막 붙여넣기'로 바로 만들 수 있어요"
    if "no subtitles" in low or "subtitles" in low:
        return "no_subs", "이 영상에 영어 자막이 없어요 — 유튜브 앱 '스크립트 보기'를 복사해 붙여 넣어 주세요"
    return "yt_blocked", "유튜브에서 자막을 받지 못했어요 — 아래 '자막 붙여넣기'로 바로 만들 수 있어요"


async def _ytdlp(*args: str, timeout: float = 90) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec("nice", "-n", "19", sys.executable, "-m", "yt_dlp", "--no-cookies", "--no-warnings", *args,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        o, e = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        log.info("jobprep ytdlp timeout")
        return -1, "", "timeout"
    err = e.decode("utf-8", "replace")
    if proc.returncode and "No module named yt_dlp" in err:
        return -2, "", err
    if proc.returncode:
        tail = next((ln.strip()[:160] for ln in reversed(err.splitlines()) if ln.strip()), "")
        log.info("jobprep ytdlp code=%d err=%s", proc.returncode, tail)
    return proc.returncode or 0, o.decode("utf-8", "replace"), err


async def recent_videos(url: str) -> list[str]:
    code, out, err = await _ytdlp("--flat-playlist", "-J", "--playlist-end", "12", url)
    if code != 0:
        ek, msg = _ytdlp_reason(err, code)
        raise JpError(503, ek, msg)
    try:
        data = json.loads(out)
    except ValueError:
        return []
    return [str(e.get("id")) for e in data.get("entries") or [] if isinstance(e, dict) and VID_EXACT_RE.fullmatch(str(e.get("id") or ""))]


async def subtitle_words(vid: str) -> list[dict[str, Any]]:
    tmp = Path(tempfile.mkdtemp(prefix="jpyt-"))
    try:
        code, _o, err = await _ytdlp("--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", "en.*,en", "--sub-format", "json3",
                                     "-o", str(tmp / "%(id)s.%(ext)s"), f"https://www.youtube.com/watch?v={vid}")
        files = sorted(tmp.glob("*.json3"))
        if code != 0 or not files:
            ek, msg = _ytdlp_reason(err, code)
            raise JpError(503, ek, msg)
        return audio.json3_words(json.loads(files[0].read_text(encoding="utf-8")))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _ts_sec(a: str, b: str, c: str | None) -> float:
    return float(int(a) * 3600 + int(b) * 60 + int(c)) if c is not None else float(int(a) * 60 + int(b))


def parse_pasted_transcript(raw: str) -> tuple[list[dict[str, Any]], bool]:
    """유튜브 앱 '스크립트 보기' 복사 글(타임스탬프 줄바꿈·같은 줄·무타임스탬프 모두) → (words, has_times)."""
    segs: list[tuple[float | None, list[str]]] = []
    cur_t: float | None = None
    has_times = False
    for line in (raw or "").splitlines():
        s = line.strip()
        if not s:
            continue
        m_only = TS_ONLY_RE.match(s)
        if m_only:
            cur_t = _ts_sec(m_only.group(1), m_only.group(2), m_only.group(3))
            has_times = True
            segs.append((cur_t, []))
            continue
        m_lead = TS_LEAD_RE.match(s)
        if m_lead:
            cur_t = _ts_sec(m_lead.group(1), m_lead.group(2), m_lead.group(3))
            has_times = True
            segs.append((cur_t, m_lead.group(4).split()))
            continue
        toks = s.split()
        if segs and segs[-1][0] == cur_t:
            segs[-1][1].extend(toks)
        else:
            segs.append((cur_t, toks))

    words: list[dict[str, Any]] = []
    if not has_times:
        t = 0.0
        for _st, toks in segs:
            for w in toks:
                words.append({"w": w, "t": round(t, 3)})
                t += 0.35
        return words, False

    timed = [(t, toks) for t, toks in segs if toks]
    for i, (t0, toks) in enumerate(timed):
        base = float(t0 or 0.0)
        next_t = timed[i + 1][0] if i + 1 < len(timed) and timed[i + 1][0] is not None else None
        span = (next_t - base) if (next_t is not None and next_t > base) else len(toks) * 0.35
        step = min(0.45, max(0.18, span / max(1, len(toks))))
        for j, w in enumerate(toks):
            words.append({"w": w, "t": round(base + j * step, 3)})
    return words, True


def transcript(words: list[dict[str, Any]], limit: int = 30000) -> str:
    out, last = [], -10.0
    for w in words:
        if w["t"] - last >= 5:
            out.append(f"\n[{w['t']:.0f}]")
            last = w["t"]
        out.append(w["w"])
    return " ".join(out)[:limit]


async def _cards_from_words(jp: Any, vid: str, words: list[dict[str, Any]], *, has_times: bool = True, n: int = 3, cache_key: str | None = None) -> list[int]:
    if len(words) < 25:
        raise JpError(422, "short", "자막이 너무 짧아요 (최소 몇 문장 이상 붙여 넣어 주세요)")
    ck = cache_key or f"speech.jokes:{vid}"
    out = await jp.llm.ask(ck, "good", "너는 스탠드업 코미디·스피치 코치다. 영어 자막에서 짧고 구조가 분명한 농담·반전 구절만 고른다.",
                           "자막 ([초] 표시):\n" + transcript(words) + f"\n\n구절 {n}개: setup(앞부분 원문 그대로), twist(반전 원문 그대로), t_start(setup 시작 초).",
                           schema=JOKES_SCHEMA)
    ids = []
    wk = week_key(jp.clock())
    for j in (out.get("jokes") or [])[:n]:
        setup = clip(j.get("setup"), 400)
        twist = clip(j.get("twist"), 300)
        if not setup or not twist:
            continue
        t0 = float(j.get("t_start") or 0) if has_times else 0.0
        first = (twist.split() or [""])[0]
        pause = audio.pause_before(words, first, t0) if has_times else 0.0
        span = audio.word_pauses(words, t0, t0 + 25) if has_times else {"wps": 0.0}
        quote = (clip(setup, 200) + " … " + clip(twist, 160)).strip()
        ids.append(jp.store.x("INSERT INTO speech_cards (week, video_id, setup, twist, t_start, pause, wps, quote, at) VALUES (?,?,?,?,?,?,?,?,?)",
                              (wk, vid, setup, twist, t0, pause, span["wps"], quote, jp.clock())))
    if not ids:
        raise JpError(422, "no_jokes", "자막에서 연습할 만한 앞부분·반전 구절을 찾지 못했어요")
    return ids


async def make_cards(jp: Any, vid: str, *, n: int = 3) -> list[int]:
    words = await subtitle_words(vid)
    if len(words) < 50:
        raise JpError(422, "short", "자막이 너무 짧아요")
    return await _cards_from_words(jp, vid, words, has_times=True, n=n)


async def weekly(jp: Any) -> dict[str, Any]:
    wk = week_key(jp.clock())
    if jp.store.one("SELECT id FROM speech_cards WHERE week=?", (wk,)):
        return {"skip": "already"}
    try:
        vids = await recent_videos(jp.cfg().speech_channel_url)
        used = {r["video_id"] for r in jp.store.q("SELECT DISTINCT video_id FROM speech_cards")}
        vid = next((v for v in vids if v not in used), None)
        if vid is None:
            jp.store.kv_set("speech_last", {"at": jp.clock(), "ok": False, "code": "no_video", "why": "새 공개 영상을 찾지 못했어요"})
            return {"skip": "no_video"}
        ids = await make_cards(jp, vid)
        jp.store.kv_set("speech_last", {"at": jp.clock(), "ok": True, "n": len(ids), "source": "auto"})
        return {"made": len(ids)}
    except Exception as e:  # noqa: BLE001
        code = getattr(e, "code", type(e).__name__)
        why = getattr(e, "text", None) or f"자동 생성 실패 ({type(e).__name__})"
        jp.store.kv_set("speech_last", {"at": jp.clock(), "ok": False, "code": code, "why": why})
        return {"skip": code}


async def from_url(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    vid = video_id(clip(body.get("url"), 200))
    if not vid:
        raise JpError(400, "bad_url", "유튜브 주소를 넣어 주세요")
    ids = await make_cards(jp, vid)
    jp.store.kv_set("speech_last", {"at": jp.clock(), "ok": True, "n": len(ids), "source": "url"})
    return {"made": len(ids)}


async def from_transcript(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    """유튜브 앱 '스크립트 보기'에서 복사한 자막 텍스트로 스피치 카드 생성 (서버 IP 차단 우회 없이 수동 입력)."""
    raw = clip(body.get("text"), 40000)
    if len(raw) < 40:
        raise JpError(400, "short", "유튜브 '스크립트 보기' 자막을 붙여 넣어 주세요")
    url = clip(body.get("url"), 200)
    vid = video_id(url) or ("manual:" + hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:10])
    n = max(1, min(3, int(body.get("n") or 3)))
    words, has_times = parse_pasted_transcript(raw)
    ck = "speech.paste:" + hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:12]
    ids = await _cards_from_words(jp, vid, words, has_times=has_times, n=n, cache_key=ck)
    jp.store.kv_set("speech_last", {"at": jp.clock(), "ok": True, "n": len(ids), "source": "paste"})
    return {"made": len(ids), "has_times": has_times}


def view(jp: Any) -> dict[str, Any]:
    cards = jp.store.q("SELECT * FROM speech_cards ORDER BY at DESC, id DESC LIMIT 9")
    for c in cards:
        vid = str(c.get("video_id") or "")
        c["link"] = f"https://youtu.be/{vid}?t={int(c['t_start'] or 0)}" if VID_EXACT_RE.fullmatch(vid) else ""
        c["takes"] = [{"id": t["id"], "at": t["at"], "result": json.loads(t["result"] or "{}")}
                      for t in jp.store.q("SELECT * FROM speech_takes WHERE card_id=? ORDER BY at DESC LIMIT 5", (c["id"],))]
    return {"cards": cards, "last": jp.store.kv_get("speech_last", {}), "human": human_today(jp), "human_last": jp.store.kv_get("human_last", {})}


async def take(jp: Any, card_id: int, wav: Path, fname: str) -> dict[str, Any]:
    c = jp.store.one("SELECT * FROM speech_cards WHERE id=?", (card_id,))
    if c is None:
        raise JpError(404, "gone", "그 카드가 없어요")
    words = len((c["setup"] + " " + c["twist"]).split())
    m = await audio.measure(wav, words)
    if m is None:
        raise JpError(422, "audio", "녹음을 읽지 못했어요")
    twist_mine = max((p["len"] for p in m["pauses"]), default=0.0)
    ref = {"wps": c["wps"], "pauses": []}
    res = {**m, "ref_wps": c["wps"], "ref_pause": c["pause"],
           "cmp": audio.compare(m, ref, c["pause"] or 0.0, twist_mine),
           "twist_pause_mine": twist_mine}
    tid = jp.store.x("INSERT INTO speech_takes (card_id, file, at, result) VALUES (?,?,?,?)", (card_id, fname, jp.clock(), json.dumps(res)))
    return {"id": tid, "result": res}


# ── 인문학 ──
async def human_make_one(jp: Any, day: str, *, force: bool = False) -> dict[str, Any]:
    """하루 1주제만 안전하게 생성 (큰 7개 JSON 잘림·타임아웃 방지)."""
    cur = jp.store.one("SELECT * FROM human_topics WHERE day=?", (day,))
    if cur is not None and not force:
        return {"day": day, "made": 0, "topic": cur}
    d = datetime.fromisoformat(day).date()
    wk = (d - timedelta(days=d.weekday())).isoformat()
    seen = [r["title"] for r in jp.store.q("SELECT title FROM human_topics ORDER BY day DESC LIMIT 40")]
    try:
        out = await jp.llm.ask(
            f"human.day:{day}", "good",
            "너는 교양 강의 작가다. 대학생이 3분에 읽을 한국어 글을 쓴다. 사실만, 출처가 분명한 내용만 쓴다.",
            "인문학·역사·철학·경제사·과학사 중 흥미로운 주제 1개를 골라 title 과 body(900~1100자, 이야기처럼 읽기 쉽게 · "
            "마지막 줄은 '30초로 말해 보기' 질문 하나)를 작성해 줘. "
            f"이미 다룬 주제는 피함: {', '.join(seen) or '(없음)'}",
            schema=HUMAN_ONE_SCHEMA, max_tokens=2200,
        )
    except Exception as e:  # noqa: BLE001
        why = getattr(e, "text", None) or f"주제 생성 실패 ({type(e).__name__})"
        jp.store.kv_set("human_last", {"at": jp.clock(), "ok": False, "day": day, "why": why})
        raise
    title = clip(out.get("title"), 120)
    body = clip(out.get("body"), 3000)
    if not title or not body:
        jp.store.kv_set("human_last", {"at": jp.clock(), "ok": False, "day": day, "why": "생성된 주제가 비어 있어요"})
        raise JpError(502, "empty", "인문학 주제를 만들지 못했어요")
    jp.store.x("INSERT OR REPLACE INTO human_topics (day, title, body, week) VALUES (?,?,?,?)", (day, title, body, wk))
    jp.store.kv_set("human_last", {"at": jp.clock(), "ok": True, "day": day})
    return {"day": day, "made": 1, "topic": jp.store.one("SELECT * FROM human_topics WHERE day=?", (day,))}


async def human_daily(jp: Any, *, force: bool = False) -> dict[str, Any]:
    """오늘 인문학 주제가 없으면 1개 생성 (매일 주기 일 · 수동 만들기 버튼 공용)."""
    return await human_make_one(jp, today_key(jp.clock()), force=force)


async def human_week(jp: Any) -> int:
    """주간 일정에서 이번 주 7일을 1주제씩 안정적으로 채움 (한 날 실패해도 앞선 날은 저장 유지)."""
    t = datetime.fromtimestamp(jp.clock(), KST).date()
    start = t - timedelta(days=t.weekday())
    n = 0
    for i in range(7):
        day = (start + timedelta(days=i)).isoformat()
        if jp.store.one("SELECT day FROM human_topics WHERE day=?", (day,)):
            continue
        try:
            r = await human_make_one(jp, day)
            n += int(r.get("made") or 0)
        except Exception as e:  # noqa: BLE001
            log.info("jobprep human_week %s: %s", day, type(e).__name__)
            break
    return n


def human_today(jp: Any) -> dict[str, Any] | None:
    day = today_key(jp.clock())
    r = jp.store.one("SELECT * FROM human_topics WHERE day<=? ORDER BY day DESC LIMIT 1", (day,))
    if r is None:
        return None
    takes = jp.store.q("SELECT id, said, review, at FROM human_takes WHERE day=? ORDER BY at DESC LIMIT 3", (r["day"],))
    return {**r, "takes": takes}


async def human_say(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    said = clip(body.get("text"), 3000)
    h = human_today(jp)
    if h is None:
        raise JpError(404, "none", "오늘 주제가 아직 없어요")
    if said:
        review = await jp.llm.ask(
            "human.say", "fast",
            "너는 논리 말하기 코치다. 지원자의 30초 요약을 반드시 '주장 → 근거 → 한 줄 결론' 3단 구조로 평가해 한국어로 짧고 명확하게 답한다.\n"
            "형식:\n"
            "1) 주장 (핵심 한 문장): ...\n"
            "2) 근거 (이유·사례): ...\n"
            "3) 한 줄 결론 (마무리·군말 줄이기): ...\n"
            "추천 30초 예시: (2~3문장)",
            f"주제 글:\n{h['body'][:2500]}\n\n내가 30초로 말한 내용:\n{said}",
            max_tokens=900,
        )
    else:
        review = "받아쓰기 글이 없어요 — 3단 구조로 스스로 점검해 보세요:\n① 주장: 핵심을 첫 문장에 말했나?\n② 근거: 이유나 예시를 하나 넣었나?\n③ 한 줄 결론: 30초 안에 군말 없이 끝냈나?"
    jp.store.x("INSERT INTO human_takes (day, file, said, review, at) VALUES (?,?,?,?,?)", (h["day"], clip(body.get("file"), 80), said, review, jp.clock()))
    return {"review": review}

