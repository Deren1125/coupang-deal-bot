"""작업 다이어트 + 아이패드 Apple 단축어 1개 + 발행 글 사후검수 스냅샷 (/dashboard/shortcut/ · 주인 11/29).

- 작업 다이어트 (kv `diet:cadence`): 서이추·통계 주 2회(화·금 / 월·목) · 매일 · 잠시 쉼 선택 + '오늘만 실행 허용' 토글.
- 아이패드 Apple 단축어 1개: 사파리 책갈피 50KB 제한 없이 발행(autopub) + 통계·댓글·서이추(one) +
  읽기 전용 발행 글 사후검수 스냅샷(post_audit)을 한 스크립트로 묶어 제공 (로그인 세션 아래에서만 코드 표시).
- 보안 원칙 (메인 11/16 · 메인 6 11/29):
  - 원격 코드 실행(`new Function` · `eval` · 원격 JS 내려받기) 절대 금지 — 단축어 코드는 자급형(self-contained) 정적 코드.
  - 주인이 직접 실행할 때만 동작, 주인 글 수정·삭제 0건, 서버의 네이버 직접 접속 0건.
  - 공개 저장소 안전: 비밀값·토큰·개인 주소를 코드나 응답에 하드코딩하지 않음.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard import autopub, cmtcap, kkumi, one, seoi, statscap, tapfree
from dealbot.dashboard.actions import RateWindow

log = logging.getLogger(__name__)

VERSION = 5
PAGE = "/dashboard/shortcut/"
USERSCRIPT_PATH = "/dashboard/shortcut/galaxy.user.js"
API = "/dashboard/api/shortcut/"
AUDIT_PATH = "/dashboard/api/post_audit_snapshot"
DIET_CHECK_PATH = "/dashboard/api/shortcut/diet_check"
PUBLIC_PATHS: tuple[str, ...] = (AUDIT_PATH, DIET_CHECK_PATH)

KV_DIET = "diet:cadence"
KV_AUDIT_SECRET = "post_audit_secret"
KV_AUDIT_SNAPS = "post_audit:snapshots"
AUDIT_MAX_SNAPS = 60
AUDIT_BODY_MAX = 16_000
KST = ZoneInfo("Asia/Seoul")
JT = "application/json; charset=utf-8"
HT = "text/html; charset=utf-8"
JST = "text/javascript; charset=utf-8"

# CORS: 네이버 블로그·통계 화면에서만 (열쇠로 직접 검증 · 쿠키 없음)
ORIGIN_RE = re.compile(r"^https://(([a-z0-9-]+\.)*blog\.naver\.com|blog\.stat\.naver\.com|admin\.blog\.naver\.com)$")
_URL_OK = re.compile(r"^https://[A-Za-z0-9.\-:]+(/[A-Za-z0-9_/\-]*)?$")
_KEY_OK = re.compile(r"^[A-Za-z0-9_\-]+$")
_LOG_NO_RE = re.compile(r"^\d{4,20}$")
_VALID_BLOGS = frozenset({"issue", "finance", "hotdeal", "unknown"})

DIET_MODES: dict[str, dict[str, Any]] = {
    "daily": {"label": "매일", "days": [0, 1, 2, 3, 4, 5, 6], "desc": "매일 서이추·통계 실행"},
    "twice_tf": {"label": "주 2회 (화·금)", "days": [1, 4], "desc": "화·금만 서이추·통계 · 나머지는 발행만"},
    "twice_mt": {"label": "주 2회 (월·목)", "days": [0, 3], "desc": "월·목만 서이추·통계 · 나머지는 발행만"},
    "off": {"label": "잠시 쉼", "days": [], "desc": "서이추·통계 쉼 · 발행만 진행"},
}
_WD_KO = ("월", "화", "수", "목", "금", "토", "일")

IPAD_STEPS: tuple[str, ...] = (
    "【최초 1회】 아이패드 '설정' 앱 → 앱 → 단축어 → 고급 → '웹페이지에서 JavaScript 실행 허용' 스위치를 켭니다.",
    "이 화면 아래 '아이패드 단축어 코드 복사' 버튼을 누릅니다.",
    "아이패드 '단축어' 앱 → 오른쪽 위 '+' → 아래쪽 정보(i) → '공유 시트에서 보기'를 켭니다.",
    "【입력 설정 (중요)】 맨 위 줄 '공유 시트에서 [앱 및 18개] 받기'의 파란 글씨('앱 및 18개' 또는 '임의 항목')를 탭 → 왼쪽 아래 '지우기'(모두 해제) → 'Safari 웹페이지' 하나만 체크 → 오른쪽 위 '완료'를 누릅니다. (바로 아래 '입력이 없는 경우: 계속하기'는 그대로 두세요!)",
    "아래 '동작 검색'에서 '웹페이지에서 JavaScript 실행'을 추가합니다. 동작 제목이 '[단축어 입력]에서 JavaScript 실행'으로 돼 있으면 완료! 만약 흐린 '웹페이지'라고 돼 있으면 '웹페이지'를 탭 → 키보드 위 바에서 '단축어 입력'을 고릅니다.",
    "코드 칸의 기본 예시 코드를 모두 지우고 복사한 v5 코드를 붙여 넣은 뒤, 맨 위 이름을 '블로그 한 번에'로 저장합니다.",
    "사용법: 사파리에서 네이버 PC 글쓰기(blog.naver.com/GoBlogWrite.naver) · 통계 · 이웃새글 · 내 발행 글을 열고 오른쪽 위 공유 단추(↑) → '블로그 한 번에'를 누릅니다.",
    "v5 개선: 네이버 실제 달력 날짜·다음달 버튼(type 없는 button)이 submit 으로 오차단되던 오류 근본 수정 + 포커스 후 달력 대기 보강(600ms)을 반영했습니다.",
)

GALAXY_STEPS: tuple[str, ...] = (
    "갤럭시 Play 스토어에서 무료 정식 'Firefox(파이어폭스)' 브라우저를 설치하고 내 블로그 계정으로 로그인합니다.",
    "파이어폭스 메뉴(⋮) → '확장 기능'에서 공식 'Tampermonkey'를 1탭 설치합니다 (PC 불필요 · 무료).",
    "파이어폭스로 이 대시보드 화면을 연 뒤, 아래 '1탭 설치 (galaxy.user.js)' 버튼을 눌러 Tampermonkey 설치를 확인합니다.",
    "처음 2~3일은 기본 켜짐인 '워밍업 모드(통계·사후검수 읽기 전용)'로만 가볍게 사용해 브라우저 신뢰를 쌓습니다.",
    "2~3일 뒤 네이버 화면 오른쪽 아래 '블로그 도우미' 버튼에서 워밍업을 끄면 랜덤 7~18초 사람 속도로 통계 → 댓글·서이추를 자동 순회합니다. (글쓰기·발행은 아이패드 사파리 권장)",
)

SAFETY_RULES: tuple[str, ...] = (
    "이상 감지(보호조치·보안문자·자동입력방지·이용제한) 즉시 정지 + 24시간 자동 잠금",
    "페이지 이동 7~18초 · 글 발행 40~120초 불규칙 랜덤 사람 속도",
    "갤럭시 새 브라우저 초기 워밍업 모드(읽기 전용) 기본 ON",
    "원격 코드 실행(eval) 0 · 자동 로그인/계정 전환 0 · 발행 글 수정/삭제 0",
)


def _page_headers() -> dict[str, str]:
    from dealbot.dashboard.service import SECURITY_HEADERS

    return {**SECURITY_HEADERS, "Cache-Control": "no-store"}


def _cors_headers(headers: dict[str, str]) -> dict[str, str]:
    origin = (headers.get("origin") or "").strip().rstrip("/")
    out = {"Vary": "Origin", "Cache-Control": "no-store"}
    if ORIGIN_RE.fullmatch(origin):
        out["Access-Control-Allow-Origin"] = origin
    return out


def _audit_secret(db: Any) -> bytes:
    raw = db.kv_get(KV_AUDIT_SECRET)
    if not raw:
        raw = secrets.token_hex(32)
        db.kv_set(KV_AUDIT_SECRET, raw)
    return bytes.fromhex(raw)


def audit_key(db: Any) -> str:
    mac = hmac.new(_audit_secret(db), b"post_audit", hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def audit_key_ok(db: Any, given: str | None) -> bool:
    return bool(given) and hmac.compare_digest(audit_key(db).encode(), str(given).encode())


def load_diet(db: Any) -> dict[str, Any]:
    try:
        raw = json.loads(db.kv_get(KV_DIET) or "{}")
    except (TypeError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    mode = str(raw.get("mode") or "daily")
    if mode not in DIET_MODES:
        mode = "daily"
    force_day = str(raw.get("force_day") or "")
    return {"mode": mode, "force_day": force_day, "updated_at": str(raw.get("updated_at") or "")}


def save_diet(db: Any, *, mode: str | None = None, force_today: bool | None = None, now: float | None = None, tz: ZoneInfo = KST) -> dict[str, Any]:
    cur = load_diet(db)
    dt = datetime.fromtimestamp(now if now is not None else time.time(), tz)
    day = dt.strftime("%Y-%m-%d")
    if mode is not None:
        if mode not in DIET_MODES:
            raise ValueError("bad diet mode")
        cur["mode"] = mode
    if force_today is not None:
        cur["force_day"] = day if force_today else ""
    cur["updated_at"] = dt.isoformat(timespec="seconds")
    db.kv_set(KV_DIET, json.dumps(cur, ensure_ascii=False))
    return diet_status(db, now=dt.timestamp(), tz=tz)


def diet_status(db: Any, *, now: float | None = None, tz: ZoneInfo = KST) -> dict[str, Any]:
    cur = load_diet(db)
    dt = datetime.fromtimestamp(now if now is not None else time.time(), tz)
    day = dt.strftime("%Y-%m-%d")
    wd = dt.weekday()
    mode = cur["mode"]
    meta = DIET_MODES[mode]
    days: list[int] = list(meta["days"])
    scheduled = wd in days
    forced = cur["force_day"] == day
    run_today = scheduled or forced
    next_label = ""
    if not run_today and days:
        for offset in range(1, 8):
            cand = (wd + offset) % 7
            if cand in days:
                next_label = f"{_WD_KO[cand]}요일"
                break
    if mode == "daily":
        summary = "매일 모드 · 오늘도 서이추·통계 실행"
    elif mode == "off":
        summary = "잠시 쉼 · 오늘만 실행 허용됨" if forced else "잠시 쉼 · 오늘은 발행만 하시면 돼요"
    elif scheduled:
        summary = f"{meta['label']} · 오늘({_WD_KO[wd]})은 서이추·통계 하는 날"
    elif forced:
        summary = f"{meta['label']} · 오늘만 실행 허용됨"
    else:
        summary = f"{meta['label']} · 오늘({_WD_KO[wd]})은 쉬는 날(발행만) · 다음 {next_label}"
    return {
        "mode": mode,
        "label": meta["label"],
        "desc": meta["desc"],
        "today": day,
        "weekday": _WD_KO[wd],
        "scheduled_today": scheduled,
        "force_today": forced,
        "run_today": run_today,
        "next_day": next_label,
        "summary": summary,
        "modes": [{"id": k, "label": v["label"], "desc": v["desc"]} for k, v in DIET_MODES.items()],
    }


def _clip(v: Any, limit: int) -> str:
    return " ".join("".join(ch for ch in str(v or "") if ch.isprintable()).split())[:limit]


def _int_bound(v: Any, lo: int, hi: int) -> int:
    try:
        n = int(str(v or "0").strip())
    except ValueError:
        return lo
    return max(lo, min(hi, n))


def _bool_flag(v: Any) -> bool:
    return str(v or "").strip().lower() in ("1", "true", "yes", "y", "on")


def grade_snapshot(snap: dict[str, Any]) -> tuple[str, list[str]]:
    """읽기 전용 DOM 지표로 간단한 홈판 품질 판정(수정·삭제 없음)."""
    warns: list[str] = []
    if snap["broken_imgs"] > 0:
        warns.append(f"깨진 사진 {snap['broken_imgs']}장")
    if snap["img_count"] < 4:
        warns.append(f"사진 부족({snap['img_count']}장)")
    if snap["max_consec_imgs"] >= 3:
        warns.append(f"사진 연속 {snap['max_consec_imgs']}장 붙음(G2)")
    if snap["max_text_wall_paras"] >= 5 or snap["max_text_wall_chars"] >= 450:
        warns.append(f"글벽({snap['max_text_wall_paras']}문단·{snap['max_text_wall_chars']}자)")
    if not warns:
        return "ok", []
    severe = snap["broken_imgs"] > 0 or snap["max_consec_imgs"] >= 3 or snap["max_text_wall_paras"] >= 5 or snap["max_text_wall_chars"] >= 450
    return ("warn" if severe else "check"), warns


def load_snapshots(db: Any) -> list[dict[str, Any]]:
    try:
        raw = json.loads(db.kv_get(KV_AUDIT_SNAPS) or "[]")
    except (TypeError, ValueError):
        raw = []
    return [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []


def record_snapshot(
    db: Any,
    form: dict[str, str],
    *,
    now: float | None = None,
    tz: ZoneInfo = KST,
    mirror_path: Path | None = None,
) -> dict[str, Any]:
    blog = str(form.get("blog") or "unknown").strip().lower()
    if blog not in _VALID_BLOGS:
        blog = "unknown"
    log_no = str(form.get("log_no") or "").strip()
    if not _LOG_NO_RE.fullmatch(log_no):
        raise ValueError("글 번호가 올바르지 않아요")
    ts = now if now is not None else time.time()
    snap: dict[str, Any] = {
        "blog": blog,
        "log_no": log_no,
        "title": _clip(form.get("title"), 200),
        "img_count": _int_bound(form.get("img_count"), 0, 200),
        "broken_imgs": _int_bound(form.get("broken_imgs"), 0, 200),
        "max_consec_imgs": _int_bound(form.get("max_consec_imgs"), 0, 50),
        "para_count": _int_bound(form.get("para_count"), 0, 300),
        "max_text_wall_paras": _int_bound(form.get("max_text_wall_paras"), 0, 100),
        "max_text_wall_chars": _int_bound(form.get("max_text_wall_chars"), 0, 20000),
        "text_chars": _int_bound(form.get("text_chars"), 0, 100000),
        "has_quote": _bool_flag(form.get("has_quote")),
        "has_link_card": _bool_flag(form.get("has_link_card")),
        "align_center": _bool_flag(form.get("align_center")),
        "at": datetime.fromtimestamp(ts, tz).isoformat(timespec="seconds"),
    }
    grade, warns = grade_snapshot(snap)
    snap["grade"] = grade
    snap["warns"] = warns
    snaps = [x for x in load_snapshots(db) if not (x.get("blog") == blog and x.get("log_no") == log_no)]
    snaps.insert(0, snap)
    snaps = snaps[:AUDIT_MAX_SNAPS]
    db.kv_set(KV_AUDIT_SNAPS, json.dumps(snaps, ensure_ascii=False))
    if mirror_path is not None:
        _write_mirror(mirror_path, snaps)
    return snap


def _write_mirror(path: Path, snaps: list[dict[str, Any]]) -> None:
    try:
        if not path.parent.exists():
            return
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps({"snapshots": snaps}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError as e:
        log.warning("post_audit mirror write skipped: %s", type(e).__name__)


def _audit_helper_js() -> str:
    """읽기 전용 발행 글 DOM 분석기 — 쿠키/비밀값 접근 없음 · DOM 수정/삭제 0건."""
    return r"""async function runPostAudit(cfg) {
  const pickDoc = () => {
    try {
      const f = document.querySelector('#mainFrame');
      if (f && f.contentDocument && f.contentDocument.body) return f.contentDocument;
    } catch (e) {}
    return document;
  };
  const doc = pickDoc();
  const root = doc.querySelector('.se-main-container') || doc.querySelector('.se_component_wrap') || doc.querySelector('#postViewArea') || doc.querySelector('article') || doc.body;
  if (!root) return '사후검수: 본문을 찾지 못했어요';
  const imgs = Array.from(root.querySelectorAll('img')).filter(im => {
    const cls = String(im.className || '');
    const src = String(im.currentSrc || im.src || '');
    if (/sticker|oglink|map|profile|emoticon/i.test(cls + ' ' + src)) return false;
    return true;
  });
  const broken = imgs.filter(im => im.complete && im.naturalWidth === 0).length;
  const comps = Array.from(root.querySelectorAll('.se-component'));
  let maxConsec = 0, curConsec = 0, maxWallParas = 0, curWallParas = 0, maxWallChars = 0, curWallChars = 0, paraCount = 0, textChars = 0, alignCenter = 0;
  for (const c of comps) {
    const cl = String(c.className || '');
    if (cl.includes('se-image') || cl.includes('se-imageGroup') || cl.includes('se-imageStrip')) {
      const n = Math.max(1, c.querySelectorAll('img').length);
      curConsec += n;
      if (curConsec > maxConsec) maxConsec = curConsec;
      curWallParas = 0; curWallChars = 0;
    } else if (cl.includes('se-text')) {
      const ps = Array.from(c.querySelectorAll('p.se-text-paragraph')).map(p => (p.textContent || '').trim()).filter(Boolean);
      if (ps.length) {
        curConsec = 0;
        paraCount += ps.length;
        const chars = ps.reduce((a, b) => a + b.length, 0);
        textChars += chars;
        curWallParas += ps.length;
        curWallChars += chars;
        if (curWallParas > maxWallParas) maxWallParas = curWallParas;
        if (curWallChars > maxWallChars) maxWallChars = curWallChars;
        if (c.querySelector('.se-text-paragraph-align-center')) alignCenter = 1;
      }
    } else if (cl.includes('se-quotation') || cl.includes('se-sectionTitle') || cl.includes('se-horizontalLine') || cl.includes('se-oglink')) {
      curConsec = 0; curWallParas = 0; curWallChars = 0;
    }
  }
  if (!comps.length) {
    const txt = (root.innerText || '').trim();
    const ps = txt.split(/\n+/).map(s => s.trim()).filter(Boolean);
    paraCount = ps.length;
    textChars = txt.length;
    maxWallParas = ps.length;
    maxWallChars = textChars;
  }
  const hasQuote = !!root.querySelector('.se-quotation, blockquote');
  const hasLink = !!root.querySelector('.se-oglink, a[href*="coupang"], a[href*="naver.me"]');
  const titleEl = doc.querySelector('.se-title-text, .pcol1, h3.tit_h3, .se_textarea');
  const title = ((titleEl && titleEl.textContent) || doc.title || '').trim().slice(0, 200);
  const urlStr = String(location.href || '');
  let blogId = '', logNo = '';
  const mPath = location.pathname.match(/^\/([A-Za-z0-9_-]+)\/(\d{4,20})(?:\/|$)/);
  if (mPath) { blogId = mPath[1]; logNo = mPath[2]; }
  else {
    const sp = new URLSearchParams(location.search);
    blogId = sp.get('blogId') || '';
    logNo = sp.get('logNo') || '';
  }
  if (!logNo) return '사후검수: 발행 글 번호를 찾지 못했어요';
  const found = (cfg.blogs || []).find(x => String(x[0] || '').toLowerCase() === blogId.toLowerCase());
  const blogKey = found ? found[1] : 'unknown';
  const body = new URLSearchParams({
    k: cfg.auditKey,
    blog: blogKey,
    log_no: logNo,
    title: title,
    img_count: String(imgs.length),
    broken_imgs: String(broken),
    max_consec_imgs: String(maxConsec),
    para_count: String(paraCount),
    max_text_wall_paras: String(maxWallParas),
    max_text_wall_chars: String(maxWallChars),
    text_chars: String(textChars),
    has_quote: hasQuote ? '1' : '0',
    has_link_card: hasLink ? '1' : '0',
    align_center: alignCenter ? '1' : '0',
  });
  const res = await fetch(cfg.auditUrl, { method: 'POST', body: body });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) return '사후검수 전송 실패: ' + (data.text || res.status);
  const w = (data.snapshot && data.snapshot.warns && data.snapshot.warns.length) ? ' · 주의: ' + data.snapshot.warns.join(', ') : ' · 모두 통과';
  return '사후검수 저장 ✓ (사진 ' + imgs.length + '장' + w + ')';
}"""


def _wall_guard_js() -> str:
    """네이버 보호조치·보안문자·이용제한 감지 + 24시간 안전 잠금 공용 JS (원격 호출·DOM 수정 0)."""
    return r"""const WALL_MS = 24 * 3600 * 1000;
const WALL_PHRASES = [
  '자동입력 방지', '자동 입력 방지', '보안문자', '로봇이 아닙니다',
  '회원님의 아이디를 보호하고 있습니다', '아이디를 보호하고 있습니다',
  '보호조치', '보호 조치', '이용이 제한', '일시적으로 제한',
  '발행 한도', '등록 한도', '한도를 초과', '더 이상 등록할 수 없',
];
function scanWall() {
  try {
    const h = String(location.hostname || '').toLowerCase();
    const p = String(location.pathname || '');
    if (h === 'nid.naver.com' || /(nidlogin|captcha|protect)/i.test(p)) return '네이버 로그인·보호 화면';
    if (document.querySelector('#captchaimg, #captcha_wrap, .captcha_area, input[name="chptcha"]')) return '자동입력 방지(캡차)';
    const title = String(document.title || '');
    for (const w of WALL_PHRASES) {
      if (title.includes(w)) return w;
    }
    const modals = document.querySelectorAll('[role="dialog"], [role="alertdialog"], .ly_alert, .popup_layer, .layer_popup, .se-popup-alert');
    for (const m of modals) {
      if (m && m.offsetParent !== null) {
        const mt = String(m.innerText || '').slice(0, 800);
        for (const w of WALL_PHRASES) {
          if (mt.includes(w)) return w;
        }
      }
    }
    const isArticle = !!document.querySelector('.se-main-container, .se-content, #postViewArea, .se_component_wrap');
    if (!isArticle && document.body) {
      const bt = String(document.body.innerText || '').slice(0, 2500);
      for (const w of WALL_PHRASES) {
        if (bt.includes(w)) return w;
      }
    }
  } catch (e) {}
  return '';
}
function fmtRemain(ms) {
  const m = Math.max(1, Math.ceil(ms / 60000));
  const h = Math.floor(m / 60);
  const r = m % 60;
  return h > 0 ? (h + '시간 ' + r + '분') : (r + '분');
}
function randInt(lo, hi) {
  return lo + Math.floor(Math.random() * Math.max(1, hi - lo + 1));
}"""


def _statday_expr(stat_url: str, stat_key: str, blogs_js: str) -> str:
    """statday.js(일간·주간·월간 통계 읽기 전용)를 줄여 단독 함수 안에 넣을 식으로 준비."""
    raw = kkumi.minify(statscap.DAY_SRC.read_text(encoding="utf-8"))
    return (
        raw.replace("@@URL@@", stat_url)
        .replace("@@KEY@@", stat_key)
        .replace("@@BLOGS@@", blogs_js)
        .rstrip(";")
    )


def build_shortcut_script(
    public_url: str,
    *,
    autopub_key: str,
    seoi_key: str,
    stat_key: str,
    post_audit_key: str,
    include_autopub: bool = True,
    api: bool = False,
) -> dict[str, Any]:
    """iOS Apple 단축어 '웹페이지에서 JavaScript 실행' 용 자급형 통합 스크립트 v3.
    원격 코드 실행(eval/new Function) 0건 · 5중 보호조치 방어선(24시간 잠금) · 다음 화면 원탭 안내 · 즉시 completion() 보장."""
    base = public_url.rstrip("/")
    if not _URL_OK.fullmatch(base):
        raise ValueError("bad public_url")
    for k in (autopub_key, seoi_key, stat_key, post_audit_key):
        if not _KEY_OK.fullmatch(k):
            raise ValueError("bad key")

    ap_url = base + autopub.PATH
    seoi_url = base + seoi.PATH
    stat_url = base + statscap.PATH
    cmt_url = base + cmtcap.PATH
    audit_url = base + AUDIT_PATH
    diet_url = base + DIET_CHECK_PATH
    blogs_js = seoi.blogs_json()

    if include_autopub:
        ap_expr = (
            autopub._code(api)  # api: 에디터 속 길 (kkumi_api — 주인 12/23 · 단축어는 길이 한도 없음)
            .replace("@@URL@@", ap_url)
            .replace("@@KEY@@", autopub_key)
            .replace("@@BLOGS@@", blogs_js)
            .rstrip(";")
        )
        ap_fn = f"async function runAutopub() {{\n  await ({ap_expr});\n}}"
    else:
        ap_fn = "async function runAutopub() {\n  show('하루치 한 번에가 대시보드 설정에서 꺼져 있어요');\n}"

    one_expr = (
        one._code()
        .replace("@@CURL@@", cmt_url)
        .replace("@@SURL@@", stat_url)
        .replace("@@SKEY@@", stat_key)
        .replace("@@URL@@", seoi_url)
        .replace("@@KEY@@", seoi_key)
        .replace("@@BLOGS@@", blogs_js)
        .rstrip(";")
    )
    one_fn = f"async function runOne() {{\n  await ({one_expr});\n}}"

    cfg_json = json.dumps(
        {
            "v": VERSION,
            "auditUrl": audit_url,
            "auditKey": post_audit_key,
            "dietUrl": diet_url,
            "blogs": [[nid, b, name] for nid, b, name in seoi.BLOGS],
        },
        ensure_ascii=False,
    )

    script = (
        f"// 블로그 한 번에 Apple 단축어 통합 실행기 v{VERSION} (원격 eval 0 · 자급형 · 5중 안전가드)\n"
        "(async function () {\n"
        f"  const CFG = {cfg_json};\n"
        "  const L = location, D = document;\n"
        "  const LOCK_KEY = 'sb_sc_wall_lock_until';\n"
        "  const URL_STAT = 'https://blog.stat.naver.com/m/blog/user/referer/total';\n"
        "  const URL_FEED = 'https://m.blog.naver.com/FeedList.naver';\n"
        "  const URL_WRITE = 'https://blog.naver.com/GoBlogWrite.naver';\n"
        "  let doneMsg = '블로그 한 번에 실행 완료';\n"
        f"  {_wall_guard_js()}\n"
        "  const getLockUntil = () => { try { return Number(localStorage.getItem(LOCK_KEY) || 0) || 0; } catch (e) { return 0; } };\n"
        "  const setLock24h = () => { try { localStorage.setItem(LOCK_KEY, String(Date.now() + WALL_MS)); } catch (e) {} };\n"
        "  const clearLock = () => { try { localStorage.removeItem(LOCK_KEY); } catch (e) {} };\n"
        "  const allDocs = (w, o) => {\n"
        "    o = o || [];\n"
        "    try {\n"
        "      const d = w.document;\n"
        "      if (d && d.body) {\n"
        "        o.push(d);\n"
        "        for (const f of d.querySelectorAll('iframe,frame')) allDocs(f.contentWindow, o);\n"
        "      }\n"
        "    } catch (e) {}\n"
        "    return o;\n"
        "  };\n"
        "  const uiDoc = () => allDocs(window).find(x => x.body && x.body.tagName !== 'FRAMESET') || D;\n"
        "  const clearToast = () => {\n"
        "    for (const d of allDocs(window)) {\n"
        "      const t = d.getElementById('sb-sc-toast');\n"
        "      if (t) t.remove();\n"
        "    }\n"
        "  };\n"
        "  const show = (msg, actions) => {\n"
        "    doneMsg = String(msg || doneMsg);\n"
        "    const UD = uiDoc();\n"
        "    let box = UD.getElementById('sb-sc-toast');\n"
        "    if (!box) {\n"
        "      box = UD.createElement('div');\n"
        "      box.id = 'sb-sc-toast';\n"
        "      box.style.cssText = 'position:fixed;left:10px;right:10px;bottom:14px;z-index:2147483647;padding:13px 14px;border-radius:14px;background:#14181f;color:#f3f4f6;border:1px solid #2e3542;font:14px/1.5 -apple-system,sans-serif;box-shadow:0 10px 28px rgba(0,0,0,.38)';\n"
        "      (UD.body || UD.documentElement).appendChild(box);\n"
        "    }\n"
        "    while (box.firstChild) box.removeChild(box.firstChild);\n"
        "    const txt = UD.createElement('div');\n"
        "    txt.style.cssText = 'white-space:pre-line;margin-bottom:8px';\n"
        "    txt.textContent = doneMsg;\n"
        "    box.appendChild(txt);\n"
        "    const row = UD.createElement('div');\n"
        "    row.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px';\n"
        "    const list = Array.isArray(actions) ? actions.slice() : [];\n"
        "    list.push({ label: '닫기', fn: () => box.remove(), ghost: true });\n"
        "    for (const act of list) {\n"
        "      const b = UD.createElement('button');\n"
        "      b.type = 'button';\n"
        "      b.textContent = act.label;\n"
        "      b.style.cssText = act.ghost\n"
        "        ? 'min-height:36px;padding:0 11px;border-radius:9px;border:1px solid #3a4252;background:#232834;color:#d1d5db;font:600 13px -apple-system,sans-serif'\n"
        "        : 'min-height:36px;padding:0 12px;border-radius:9px;border:0;background:#d9935f;color:#16120e;font:700 13px -apple-system,sans-serif';\n"
        "      b.onclick = () => { if (act.href) L.href = act.href; else if (act.fn) act.fn(); };\n"
        "      row.appendChild(b);\n"
        "    }\n"
        "    box.appendChild(row);\n"
        "  };\n"
        f"  {_audit_helper_js()}\n"
        f"  {ap_fn}\n"
        f"  {one_fn}\n"
        "  const isOurBlogId = (id) => (CFG.blogs || []).some(x => String(x[0] || '').toLowerCase() === String(id || '').toLowerCase());\n"
        "  const checkDiet = async () => {\n"
        "    try {\n"
        "      const res = await fetch(CFG.dietUrl, { method: 'POST', body: new URLSearchParams({ k: CFG.auditKey }) });\n"
        "      if (!res.ok) return { run_today: true };\n"
        "      return await res.json();\n"
        "    } catch (e) { return { run_today: true }; }\n"
        "  };\n"
        "  try {\n"
        "    const rem = getLockUntil() - Date.now();\n"
        "    if (rem > 0) {\n"
        "      show(\n"
        "        '보호조치 안전 잠금 중 (' + fmtRemain(rem) + ' 남음)\\n직접 보안 안내를 해결한 뒤에만 해제해 주세요.',\n"
        "        [{ label: '안전 잠금 해제', fn: () => { clearLock(); show('안전 잠금을 해제했어요. 다시 공유 단추로 실행하세요.'); } }]\n"
        "      );\n"
        "      return;\n"
        "    }\n"
        "    const wall = scanWall();\n"
        "    if (wall) {\n"
        "      setLock24h();\n"
        "      show('네이버 보안·제한 안내 감지(' + wall + ') → 즉시 정지 및 24시간 안전 잠금했어요.\\n자동 재시도를 하지 않습니다. 직접 확인 후 해결해 주세요.');\n"
        "      return;\n"
        "    }\n"
        "    const h = L.hostname, p = L.pathname;\n"
        "    const writeRe = /(postwrite|GoBlogWrite|PostWriteForm|Redirect=Write)/i;\n"
        "    const hasEditorDom = () => allDocs(window).some(d => { try { return !!d.querySelector('.se-content'); } catch (e) { return false; } });\n"
        "    const isMobileWrite = h === 'm.blog.naver.com' && writeRe.test(p + L.search);\n"
        "    const isWrite = h === 'blog.naver.com' && (writeRe.test(p + L.search) || hasEditorDom());\n"
        "    const isStat = /(^|\\.)stat\\.naver\\.com$/.test(h) || h === 'admin.blog.naver.com' || (/(^|\\.)blog\\.naver\\.com$/.test(h) && /\\/(stats?|statistics?)(\\/|$|\\.naver)/i.test(p));\n"
        "    const mPost = /(^|\\.)blog\\.naver\\.com$/.test(h) && (p.match(/^\\/([A-Za-z0-9_-]+)\\/(\\d{4,20})(?:\\/|$)/) || (/PostView\\.naver/i.test(p) && new URLSearchParams(L.search).get('logNo') ? [null, new URLSearchParams(L.search).get('blogId'), new URLSearchParams(L.search).get('logNo')] : null));\n"
        "    if (isMobileWrite) {\n"
        "      show(\n"
        "        '모바일 글쓰기 화면이에요 — 발행은 PC 글쓰기 화면에서 진행합니다.\\n아래 버튼을 눌러 PC 글쓰기 화면을 연 뒤 다시 공유 단추(↑) → 블로그 한 번에를 눌러 주세요.',\n"
        "        [{ label: 'PC 글쓰기 열기', href: URL_WRITE }]\n"
        "      );\n"
        "    } else if (isWrite) {\n"
        "      show('하루치 한 번에 시작 중… 잠시만 기다려 주세요.');\n"
        "      doneMsg = '하루치 한 번에 시작됨';\n"
        "      setTimeout(() => {\n"
        "        clearToast();\n"
        "        void runAutopub().catch(e => show('하루치 한 번에 오류: ' + String((e && e.message) || e).slice(0, 140)));\n"
        "      }, 80);\n"
        "    } else if (mPost && isOurBlogId(mPost[1])) {\n"
        "      const msg = await runPostAudit(CFG);\n"
        "      show(msg, [{ label: '글쓰기 열기', href: URL_WRITE }, { label: '내 통계 열기', href: URL_STAT }]);\n"
        "    } else if (isStat || h === 'm.blog.naver.com') {\n"
        "      const diet = await checkDiet();\n"
        "      if (diet && diet.run_today === false) {\n"
        "        show(\n"
        "          '작업 다이어트: ' + (diet.summary || '오늘은 쉬는 날(발행만)') + '\\n오늘만 실행하려면 대시보드 단축어 화면에서 켜 주세요.',\n"
        "          [{ label: '글쓰기 열기(발행만)', href: URL_WRITE }]\n"
        "        );\n"
        "      } else {\n"
        "        show(isStat ? '통계 전송 시작 중…' : '댓글·서이추 시작 중…');\n"
        "        doneMsg = isStat ? '통계 전송 시작됨' : '댓글·서이추 시작됨';\n"
        "        setTimeout(() => {\n"
        "          clearToast();\n"
        "          void runOne().then(() => {\n"
        "            const postWall = scanWall();\n"
        "            if (postWall) {\n"
        "              setLock24h();\n"
        "              show('실행 중 보안·제한 안내 감지(' + postWall + ') → 24시간 안전 잠금했어요.');\n"
        "            } else if (!isStat) {\n"
        "              show('댓글·서이추 실행 완료 ✓\\n글 발행이 남았다면 아래 버튼으로 글쓰기 화면을 여세요.', [{ label: '글쓰기 열기', href: URL_WRITE }]);\n"
        "            }\n"
        "          }).catch(e => show('단축어 오류: ' + String((e && e.message) || e).slice(0, 140)));\n"
        "        }, 80);\n"
        "      }\n"
        "    } else {\n"
        "      show(\n"
        "        '아래 버튼으로 네이버 첫 화면을 연 뒤, 화면이 뜨면 위쪽 공유 단추(↑) → 블로그 한 번에를 눌러 주세요.',\n"
        "        [\n"
        "          { label: '내 통계 열기', href: URL_STAT },\n"
        "          { label: '이웃새글 열기', href: URL_FEED },\n"
        "          { label: '글쓰기 열기', href: URL_WRITE },\n"
        "        ]\n"
        "      );\n"
        "    }\n"
        "  } catch (e) {\n"
        "    show('단축어 오류: ' + String((e && e.message) || e).slice(0, 140));\n"
        "  } finally {\n"
        "    if (typeof completion === 'function') completion(doneMsg);\n"
        "  }\n"
        "})();\n"
    )
    sha = hashlib.sha256(script.encode("utf-8")).hexdigest()[:12]
    return {
        "version": VERSION,
        "sha256": sha,
        "bytes": len(script.encode("utf-8")),
        "script": script,
        "steps": list(IPAD_STEPS),
        "chrome_config": {
            "dashboard_url": base,
            "audit_key": post_audit_key,
            "blogs": [[nid, b, name] for nid, b, name in seoi.BLOGS],
        },
    }


def build_userscript(
    public_url: str,
    *,
    seoi_key: str,
    stat_key: str,
    post_audit_key: str,
) -> dict[str, Any]:
    """갤럭시폰 Firefox(Tampermonkey) 용 무료 자급형 .user.js 생성기 v2.
    - 원격 코드 실행(@updateURL · eval · new Function) 0건 · PC 불필요 · 1탭 설치.
    - GM_getValue/GM_setValue 로 서브도메인(blog.stat ↔ m.blog ↔ blog) 간 24시간 안전 잠금·15분 체인·워밍업 상태 공유.
    - 글쓰기/발행(autopub)은 의도적으로 제외(화면 넓은 아이패드 사파리 전용으로 보호조치·에디터 꼬임 방지)."""
    base = public_url.rstrip("/")
    if not _URL_OK.fullmatch(base):
        raise ValueError("bad public_url")
    for k in (seoi_key, stat_key, post_audit_key):
        if not _KEY_OK.fullmatch(k):
            raise ValueError("bad key")

    seoi_url = base + seoi.PATH
    stat_url = base + statscap.PATH
    cmt_url = base + cmtcap.PATH
    audit_url = base + AUDIT_PATH
    diet_url = base + DIET_CHECK_PATH
    blogs_js = seoi.blogs_json()

    stat_expr = _statday_expr(stat_url, stat_key, blogs_js)
    one_expr = (
        one._code()
        .replace("@@CURL@@", cmt_url)
        .replace("@@SURL@@", stat_url)
        .replace("@@SKEY@@", stat_key)
        .replace("@@URL@@", seoi_url)
        .replace("@@KEY@@", seoi_key)
        .replace("@@BLOGS@@", blogs_js)
        .rstrip(";")
    )

    cfg_json = json.dumps(
        {
            "v": VERSION,
            "auditUrl": audit_url,
            "auditKey": post_audit_key,
            "dietUrl": diet_url,
            "blogs": [[nid, b, name] for nid, b, name in seoi.BLOGS],
        },
        ensure_ascii=False,
    )

    script = (
        "// ==UserScript==\n"
        "// @name         블로그 도우미 (갤럭시 Firefox 안전판)\n"
        "// @namespace    deren.blog.helper.galaxy\n"
        f"// @version      {VERSION}.0.0\n"
        "// @description  주인이 버튼 1번 누를 때만 동작하는 네이버 블로그 통계·댓글·서이추·사후검수 도우미 (5중 보호조치 안전가드 · 원격 eval 0)\n"
        "// @match        https://blog.stat.naver.com/*\n"
        "// @match        https://admin.blog.naver.com/*\n"
        "// @match        https://m.blog.naver.com/*\n"
        "// @match        https://blog.naver.com/*\n"
        "// @grant        GM_getValue\n"
        "// @grant        GM_setValue\n"
        "// @grant        GM_deleteValue\n"
        "// @run-at       document-idle\n"
        "// @noframes\n"
        "// ==/UserScript==\n"
        "\n"
        "(function () {\n"
        "  'use strict';\n"
        "  if (window.top !== window.self) return;\n"
        "  if (window.__sbGalaxyMounted) return;\n"
        "  window.__sbGalaxyMounted = true;\n"
        f"  const CFG = {cfg_json};\n"
        "  const L = location, D = document;\n"
        "  const URL_STAT = 'https://blog.stat.naver.com/m/blog/user/referer/total';\n"
        "  const URL_FEED = 'https://m.blog.naver.com/FeedList.naver';\n"
        "  const CHAIN_TTL_MS = 15 * 60 * 1000;\n"
        "  const K_LOCK = 'sb_gx_wall_lock_until';\n"
        "  const K_WARMUP = 'sb_gx_warmup_on';\n"
        "  const K_CHAIN = 'sb_gx_chain_v2';\n"
        "  const K_DONE = 'sb_gx_done_day';\n"
        f"  {_wall_guard_js()}\n"
        f"  {_audit_helper_js()}\n"
        "  async function runStatOnly(noteCb) {\n"
        "    const alert = (t) => { if (noteCb) noteCb(String(t || '')); };\n"
        "    const confirm = () => false;\n"
        f"    await ({stat_expr});\n"
        "  }\n"
        "  async function runOne() {\n"
        f"    await ({one_expr});\n"
        "  }\n"
        "  const gmGet = (k, def) => {\n"
        "    try { if (typeof GM_getValue === 'function') return GM_getValue(k, def); } catch (e) {}\n"
        "    try { const v = localStorage.getItem(k); return v === null ? def : JSON.parse(v); } catch (e) { return def; }\n"
        "  };\n"
        "  const gmSet = (k, v) => {\n"
        "    try { if (typeof GM_setValue === 'function') { GM_setValue(k, v); return; } } catch (e) {}\n"
        "    try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {}\n"
        "  };\n"
        "  const gmDel = (k) => {\n"
        "    try { if (typeof GM_deleteValue === 'function') { GM_deleteValue(k); return; } } catch (e) {}\n"
        "    try { localStorage.removeItem(k); } catch (e) {}\n"
        "  };\n"
        "  const todayStr = () => {\n"
        "    const d = new Date();\n"
        "    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');\n"
        "  };\n"
        "  const isWarmup = () => gmGet(K_WARMUP, true) !== false;\n"
        "  const getLockUntil = () => Number(gmGet(K_LOCK, 0) || 0) || 0;\n"
        "  const setLock24h = (reason) => { gmSet(K_LOCK, Date.now() + WALL_MS); gmDel(K_CHAIN); setStatus('보안·제한 감지(' + reason + ') → 즉시 정지 · 24시간 안전 잠금'); };\n"
        "  const getChain = () => {\n"
        "    const c = gmGet(K_CHAIN, null);\n"
        "    if (!c || typeof c !== 'object' || Number(c.expires || 0) < Date.now()) { gmDel(K_CHAIN); return null; }\n"
        "    return c;\n"
        "  };\n"
        "  const isOurBlogId = (id) => (CFG.blogs || []).some(x => String(x[0] || '').toLowerCase() === String(id || '').toLowerCase());\n"
        "  const pageKind = () => {\n"
        "    const h = L.hostname, p = L.pathname;\n"
        "    if (h === 'blog.naver.com' && /(postwrite|GoBlogWrite|PostWriteForm)/i.test(p + L.search)) return { kind: 'write' };\n"
        "    if (/(^|\\.)stat\\.naver\\.com$/.test(h) || h === 'admin.blog.naver.com' || (/(^|\\.)blog\\.naver\\.com$/.test(h) && /\\/(stats?|statistics?)(\\/|$|\\.naver)/i.test(p))) return { kind: 'stat' };\n"
        "    const m = /(^|\\.)blog\\.naver\\.com$/.test(h) && (p.match(/^\\/([A-Za-z0-9_-]+)\\/(\\d{4,20})(?:\\/|$)/) || (/PostView\\.naver/i.test(p) && new URLSearchParams(L.search).get('logNo') ? [null, new URLSearchParams(L.search).get('blogId'), new URLSearchParams(L.search).get('logNo')] : null));\n"
        "    if (m && isOurBlogId(m[1])) return { kind: 'post', blogId: m[1], logNo: m[2] };\n"
        "    if (h === 'm.blog.naver.com') return { kind: 'feed' };\n"
        "    return { kind: 'other' };\n"
        "  };\n"
        "  const checkDiet = async () => {\n"
        "    try {\n"
        "      const res = await fetch(CFG.dietUrl, { method: 'POST', body: new URLSearchParams({ k: CFG.auditKey }) });\n"
        "      if (!res.ok) return { run_today: true };\n"
        "      return await res.json();\n"
        "    } catch (e) { return { run_today: true }; }\n"
        "  };\n"
        "  let abortFlag = false;\n"
        "  let busy = false;\n"
        "  let statusEl = null, modeBadge = null, stopBtn = null, unlockBtn = null, warmBtn = null, panelEl = null;\n"
        "  function setStatus(msg) { if (statusEl) statusEl.textContent = String(msg || ''); }\n"
        "  function refreshControls() {\n"
        "    const w = isWarmup();\n"
        "    if (modeBadge) {\n"
        "      modeBadge.textContent = w ? '워밍업 ON · 읽기전용' : '전체 순회 ON';\n"
        "      modeBadge.style.background = w ? 'rgba(245,158,11,.18)' : 'rgba(34,197,94,.18)';\n"
        "      modeBadge.style.color = w ? '#fbbf24' : '#4ade80';\n"
        "    }\n"
        "    if (warmBtn) warmBtn.textContent = w ? '워밍업 끄기 (전체 순회 허용)' : '워밍업 켜기 (통계·검수만)';\n"
        "    const rem = getLockUntil() - Date.now();\n"
        "    if (unlockBtn) unlockBtn.style.display = rem > 0 ? 'inline-flex' : 'none';\n"
        "    if (stopBtn) stopBtn.style.display = (busy || !!getChain()) ? 'inline-flex' : 'none';\n"
        "  }\n"
        "  async function waitHuman(loSec, hiSec, label) {\n"
        "    const total = randInt(loSec, hiSec);\n"
        "    for (let left = total; left > 0; left--) {\n"
        "      if (abortFlag) return false;\n"
        "      const w = scanWall();\n"
        "      if (w) { setLock24h(w); return false; }\n"
        "      setStatus(label + ' (' + left + '초 남음 · 화면을 켜 두세요)');\n"
        "      await new Promise(r => setTimeout(r, 1000));\n"
        "    }\n"
        "    return !abortFlag;\n"
        "  }\n"
        "  function stopAll(msg) {\n"
        "    abortFlag = true;\n"
        "    busy = false;\n"
        "    gmDel(K_CHAIN);\n"
        "    setStatus(msg || '즉시 정지했어요.');\n"
        "    refreshControls();\n"
        "  }\n"
        "  async function runStatStep(chainNext) {\n"
        "    if (busy) return;\n"
        "    busy = true;\n"
        "    abortFlag = false;\n"
        "    refreshControls();\n"
        "    try {\n"
        "      let lastNote = '통계 수집 완료';\n"
        "      setStatus('통계 수집 중… (요청마다 0.8~2초 사람 속도)');\n"
        "      await runStatOnly((t) => { lastNote = t; setStatus(t); });\n"
        "      const w = scanWall();\n"
        "      if (w) { setLock24h(w); return; }\n"
        "      if (abortFlag) return;\n"
        "      if (!chainNext || isWarmup()) {\n"
        "        gmDel(K_CHAIN);\n"
        "        gmSet(K_DONE, todayStr());\n"
        "        setStatus(lastNote + ' (워밍업 모드: 통계만 안전 완료 ✓)');\n"
        "        return;\n"
        "      }\n"
        "      gmSet(K_CHAIN, { step: 'feed', expires: Date.now() + CHAIN_TTL_MS });\n"
        "      const ok = await waitHuman(7, 18, '이웃새글(댓글·서이추)로 안전 이동 대기');\n"
        "      if (!ok) return;\n"
        "      L.href = URL_FEED;\n"
        "    } finally {\n"
        "      busy = false;\n"
        "      refreshControls();\n"
        "    }\n"
        "  }\n"
        "  async function runFeedStep() {\n"
        "    if (busy) return;\n"
        "    busy = true;\n"
        "    abortFlag = false;\n"
        "    refreshControls();\n"
        "    try {\n"
        "      const ok = await waitHuman(7, 16, '이웃새글 준비 대기');\n"
        "      if (!ok) return;\n"
        "      setStatus('댓글 수집 · 서이추 실행 중… (화면을 켜 두세요)');\n"
        "      await runOne();\n"
        "      const w = scanWall();\n"
        "      if (w) { setLock24h(w); return; }\n"
        "      gmDel(K_CHAIN);\n"
        "      gmSet(K_DONE, todayStr());\n"
        "      setStatus('오늘 갤럭시 안전 순회 완료 ✓ (글쓰기·발행은 아이패드 사파리에서 진행하세요)');\n"
        "    } finally {\n"
        "      busy = false;\n"
        "      refreshControls();\n"
        "    }\n"
        "  }\n"
        "  async function startFlow(forceRepeat) {\n"
        "    if (busy) return;\n"
        "    const rem = getLockUntil() - Date.now();\n"
        "    if (rem > 0) { setStatus('24시간 안전 잠금 중 (' + fmtRemain(rem) + ' 남음)'); refreshControls(); return; }\n"
        "    const wall = scanWall();\n"
        "    if (wall) { setLock24h(wall); refreshControls(); return; }\n"
        "    const pk = pageKind();\n"
        "    if (pk.kind === 'write') {\n"
        "      setStatus('글쓰기·발행은 작은 폰 화면에서 깨질 수 있어요. 아이패드 사파리 단축어로 진행해 주세요.');\n"
        "      return;\n"
        "    }\n"
        "    if (pk.kind === 'post') {\n"
        "      busy = true; refreshControls();\n"
        "      try {\n"
        "        setStatus('발행 글 구조 지표 읽는 중 (읽기 전용)…');\n"
        "        setStatus(await runPostAudit(CFG));\n"
        "      } finally { busy = false; refreshControls(); }\n"
        "      return;\n"
        "    }\n"
        "    const diet = await checkDiet();\n"
        "    if (diet && diet.run_today === false) {\n"
        "      setStatus('작업 다이어트: ' + (diet.summary || '오늘은 쉬는 날(발행만)'));\n"
        "      return;\n"
        "    }\n"
        "    if (!forceRepeat && gmGet(K_DONE, '') === todayStr()) {\n"
        "      setStatus('오늘 이미 한 번 실행했어요(중복 방지). 꼭 다시 하려면 버튼을 한 번 더 누르세요.');\n"
        "      gmSet(K_DONE, '');\n"
        "      return;\n"
        "    }\n"
        "    if (pk.kind === 'stat') {\n"
        "      await runStatStep(!isWarmup());\n"
        "      return;\n"
        "    }\n"
        "    busy = true; abortFlag = false; refreshControls();\n"
        "    try {\n"
        "      gmSet(K_CHAIN, { step: 'stat', expires: Date.now() + CHAIN_TTL_MS });\n"
        "      const ok = await waitHuman(7, 16, '내 통계 화면으로 안전 이동 대기');\n"
        "      if (!ok) return;\n"
        "      L.href = URL_STAT;\n"
        "    } finally { busy = false; refreshControls(); }\n"
        "  }\n"
        "  function mountUi() {\n"
        "    if (!D.body || D.getElementById('sb-gx-root')) return;\n"
        "    const root = D.createElement('div');\n"
        "    root.id = 'sb-gx-root';\n"
        "    root.style.cssText = 'position:fixed;right:12px;bottom:14px;z-index:2147483646;font:13px/1.45 -apple-system,sans-serif;max-width:300px';\n"
        "    const pill = D.createElement('button');\n"
        "    pill.type = 'button';\n"
        "    pill.textContent = '블로그 도우미';\n"
        "    pill.style.cssText = 'min-height:40px;padding:0 14px;border-radius:999px;border:1px solid #d9935f;background:#17191d;color:#eef1f5;font:700 13px -apple-system,sans-serif;box-shadow:0 6px 18px rgba(0,0,0,.32);display:block;margin-left:auto';\n"
        "    panelEl = D.createElement('div');\n"
        "    panelEl.style.cssText = 'display:none;margin-bottom:8px;padding:12px;border-radius:14px;background:#17191d;color:#eef1f5;border:1px solid #2e3542;box-shadow:0 12px 30px rgba(0,0,0,.42)';\n"
        "    const head = D.createElement('div');\n"
        "    head.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:8px';\n"
        "    const ttl = D.createElement('strong');\n"
        "    ttl.textContent = '갤럭시 안전 도우미 v' + CFG.v;\n"
        "    modeBadge = D.createElement('span');\n"
        "    modeBadge.style.cssText = 'padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700';\n"
        "    head.appendChild(ttl);\n"
        "    head.appendChild(modeBadge);\n"
        "    statusEl = D.createElement('div');\n"
        "    statusEl.style.cssText = 'font-size:12px;color:#cbd5e1;white-space:pre-line;margin-bottom:10px';\n"
        "    statusEl.textContent = '버튼을 누를 때만 천천히 동작해요. 자동 로그인·글 수정 없음.';\n"
        "    const row = D.createElement('div');\n"
        "    row.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px';\n"
        "    const mkBtn = (label, pri, fn) => {\n"
        "      const b = D.createElement('button');\n"
        "      b.type = 'button';\n"
        "      b.textContent = label;\n"
        "      b.style.cssText = pri\n"
        "        ? 'min-height:36px;padding:0 12px;border-radius:9px;border:0;background:#d9935f;color:#16120e;font:700 12px -apple-system,sans-serif;display:inline-flex;align-items:center'\n"
        "        : 'min-height:36px;padding:0 10px;border-radius:9px;border:1px solid #3a4252;background:#232834;color:#e5e7eb;font:600 12px -apple-system,sans-serif;display:inline-flex;align-items:center';\n"
        "      b.onclick = fn;\n"
        "      return b;\n"
        "    };\n"
        "    const pk = pageKind();\n"
        "    const startLabel = pk.kind === 'post' ? '이 글 사후검수' : '오늘 작업 시작';\n"
        "    row.appendChild(mkBtn(startLabel, true, () => startFlow(false)));\n"
        "    stopBtn = mkBtn('즉시 정지', false, () => stopAll('사용자가 즉시 정지했어요.'));\n"
        "    stopBtn.style.borderColor = '#ef4444';\n"
        "    stopBtn.style.color = '#fca5a5';\n"
        "    row.appendChild(stopBtn);\n"
        "    warmBtn = mkBtn('', false, () => {\n"
        "      const next = !isWarmup();\n"
        "      gmSet(K_WARMUP, next);\n"
        "      setStatus(next ? '워밍업 모드를 켰어요 (통계·사후검수 읽기 전용).' : '워밍업 모드를 껐어요 (랜덤 7~18초 간격으로 통계 → 댓글·서이추 순회).');\n"
        "      refreshControls();\n"
        "    });\n"
        "    row.appendChild(warmBtn);\n"
        "    unlockBtn = mkBtn('24시간 잠금 해제', false, () => { gmDel(K_LOCK); setStatus('안전 잠금을 해제했어요.'); refreshControls(); });\n"
        "    row.appendChild(unlockBtn);\n"
        "    panelEl.appendChild(head);\n"
        "    panelEl.appendChild(statusEl);\n"
        "    panelEl.appendChild(row);\n"
        "    pill.onclick = () => { panelEl.style.display = panelEl.style.display === 'none' ? 'block' : 'none'; refreshControls(); };\n"
        "    root.appendChild(panelEl);\n"
        "    root.appendChild(pill);\n"
        "    D.body.appendChild(root);\n"
        "    refreshControls();\n"
        "    const chain = getChain();\n"
        "    if (chain) {\n"
        "      panelEl.style.display = 'block';\n"
        "      const rem = getLockUntil() - Date.now();\n"
        "      const w = scanWall();\n"
        "      if (rem > 0) { gmDel(K_CHAIN); setStatus('24시간 안전 잠금 중이라 이어가기를 중단했어요.'); refreshControls(); return; }\n"
        "      if (w) { setLock24h(w); refreshControls(); return; }\n"
        "      if (chain.step === 'stat' && pk.kind === 'stat') {\n"
        "        (async () => {\n"
        "          const ok = await waitHuman(7, 15, '통계 화면 준비 대기');\n"
        "          if (ok) await runStatStep(!isWarmup());\n"
        "        })();\n"
        "      } else if (chain.step === 'feed' && pk.kind === 'feed' && !isWarmup()) {\n"
        "        runFeedStep();\n"
        "      }\n"
        "    }\n"
        "  }\n"
        "  mountUi();\n"
        "})();\n"
    )
    sha = hashlib.sha256(script.encode("utf-8")).hexdigest()[:12]
    return {
        "version": VERSION,
        "sha256": sha,
        "bytes": len(script.encode("utf-8")),
        "download_url": USERSCRIPT_PATH,
        "script": script,
        "steps": list(GALAXY_STEPS),
    }


def page_html(boot: dict[str, Any]) -> str:
    """/dashboard/shortcut/ HTML 한 장 — 페이지 안 실행 스크립트 없음(CSP script-src 'self')."""
    from dealbot.dashboard.api import boot_json
    from dealbot.dashboard.shell import asset_url

    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta name="format-detection" content="telephone=no"><meta name="robots" content="noindex,nofollow">'
        "<title>단축어 · 작업 다이어트</title>"
        f'<link rel="stylesheet" href="{asset_url("app.css")}">'
        f'<link rel="stylesheet" href="{asset_url("shortcut.css")}">'
        f'<script blocking="render" src="{asset_url("theme.js")}"></script>'
        f'<script defer src="{asset_url("shortcut.js")}"></script>'
        '</head><body class="sc-body">'
        '<header class="hd s-hd">'
        '<a class="lnk s-back" href="/dashboard/">← 대시보드</a>'
        "<h1>단축어</h1>"
        '<a class="lnk" href="/dashboard/multi/">Deren Studio</a>'
        '<button type="button" class="rf" id="s-rf">새로고침</button>'
        "</header>"
        '<main id="s-main" tabindex="-1"><p class="boot">불러오는 중…</p></main>'
        '<div class="toast" id="toast" role="status" aria-live="polite" hidden></div>'
        f'<script type="application/json" id="s-boot">{boot_json(boot)}</script>'
        "</body></html>"
    )


class Shortcut:
    """단축어·작업 다이어트·갤럭시 유저스크립트·발행 글 사후검수 스냅샷 핸들러."""

    def __init__(self, api: Any) -> None:
        self.api = api
        self.diet_rate = RateWindow(60.0, 30)
        self.public_rate = RateWindow(60.0, 60)

    def _tz(self) -> ZoneInfo:
        return ZoneInfo(self.api.bot.settings.app.timezone)

    def _mirror_path(self) -> Path | None:
        raw = str(getattr(self.api.bot.settings.dashboard, "blogauto_metrics_path", "") or "").strip()
        if not raw:
            return None
        p = Path(raw)
        return p.parent / "post_audit_snapshots.json"

    def _build_all(self) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str]:
        db = self.api.bot.db
        public_url = str(getattr(self.api.bot.settings.dashboard, "public_url", "") or "").strip()
        if not public_url:
            return None, None, "대시보드 공개 주소(https://…)가 아직 설정되지 않았어요"
        try:
            sk = seoi.key(db)
            stk = statscap.key(db)
            ak = audit_key(db)
            bundle = build_shortcut_script(
                public_url,
                autopub_key=autopub.key(db),
                seoi_key=sk,
                stat_key=stk,
                post_audit_key=ak,
                include_autopub=bool(self.api.bot.settings.dashboard.auto_pub),
                api=kkumi.api_on(db),
            )
            us = build_userscript(public_url, seoi_key=sk, stat_key=stk, post_audit_key=ak)
            return bundle, us, ""
        except ValueError as e:
            return None, None, f"대시보드 공개 주소 확인 필요({e})"

    def state_data(self) -> dict[str, Any]:
        db = self.api.bot.db
        tz = self._tz()
        diet = diet_status(db, tz=tz)
        snaps = load_snapshots(db)[:20]
        bundle, us, bundle_error = self._build_all()
        return {
            "version": VERSION,
            "diet": diet,
            "safety_rules": list(SAFETY_RULES),
            "bundle": bundle,
            "userscript": us,
            "bundle_error": bundle_error,
            "snapshots": snaps,
            "tapfree": tapfree.view(),  # 12/22 시험판 — 탭 없이 제목·본문 넣기 (발행·저장 없음)
        }

    async def root(self, query: dict[str, str]) -> Any:
        return 301, PAGE, None, {"Cache-Control": "no-store"}

    async def page(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        boot = {
            "csrf": self.api.csrf_token(headers),
            "data": self.state_data(),
        }
        return 200, page_html(boot), HT, {**_page_headers(), **self.api.renew_headers(headers)}

    async def userscript(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        """로그인 세션 아래에서만 갤럭시 Firefox(Tampermonkey) 1탭 설치용 .user.js 제공."""
        _bundle, us, err_msg = self._build_all()
        if not us:
            return 503, f"// {err_msg or '설정이 필요해요'}\n", JST, {**_page_headers(), **self.api.renew_headers(headers)}
        return 200, us["script"], JST, {**_page_headers(), **self.api.renew_headers(headers)}

    async def api_state(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        from dealbot.dashboard.api import jresp

        body = {"ok": True, "csrf": self.api.csrf_token(headers), "data": self.state_data()}
        return jresp(200, body, {"Cache-Control": "no-store", **self.api.renew_headers(headers)})

    async def api_diet(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        from dealbot.dashboard.api import err, jresp

        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g
        if not self.diet_rate.hit(caller.session):
            return err(429, "rate", "잠시 뒤 다시 시도해 주세요")
        if not isinstance(body, dict):
            return err(400, "bad_args", "요청 형식이 잘못됐어요")
        mode = body.get("mode")
        force_today = body.get("force_today")
        if mode is not None and str(mode) not in DIET_MODES:
            return err(400, "bad_args", "모르는 다이어트 모드예요")
        if force_today is not None and not isinstance(force_today, bool):
            return err(400, "bad_args", "force_today 는 참/거짓이어야 해요")
        updated = save_diet(
            self.api.bot.db,
            mode=str(mode) if mode is not None else None,
            force_today=force_today,
            tz=self._tz(),
        )
        self.api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="shortcut.diet",
            target=updated["mode"],
            args={"force_today": updated["force_today"]},
            code="ok",
            action_id=None,
        )
        return jresp(200, {"ok": True, "diet": updated}, {"Cache-Control": "no-store"})

    async def diet_check(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """단축어·유저스크립트·크롬 확장이 서이추·통계 실행 전 호출하는 데이터 전용 확인 길 (코드 내려주지 않음)."""
        from dealbot.dashboard.api import client_key, jresp

        cors = _cors_headers(headers)
        if not self.public_rate.hit(client_key(headers)):
            return jresp(429, {"ok": False, "code": "rate", "text": "잠시 뒤 다시"}, cors)
        if not audit_key_ok(self.api.bot.db, form.get("k")):
            return jresp(403, {"ok": False, "code": "key", "text": "열쇠가 맞지 않아요"}, cors)
        st = diet_status(self.api.bot.db, tz=self._tz())
        return jresp(
            200,
            {"ok": True, "mode": st["mode"], "run_today": st["run_today"], "summary": st["summary"], "next_day": st["next_day"]},
            cors,
        )

    async def post_audit_snapshot(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """주인 브라우저(단축어·갤럭시 유저스크립트·PC 크롬 확장)가 보낸 발행 글 읽기 전용 DOM 지표 저장."""
        from dealbot.dashboard.api import client_key, jresp

        cors = _cors_headers(headers)
        if not self.public_rate.hit(client_key(headers)):
            return jresp(429, {"ok": False, "code": "rate", "text": "잠시 뒤 다시"}, cors)
        if not audit_key_ok(self.api.bot.db, form.get("k")):
            return jresp(403, {"ok": False, "code": "key", "text": "열쇠가 맞지 않아요"}, cors)
        try:
            snap = record_snapshot(self.api.bot.db, form, tz=self._tz(), mirror_path=self._mirror_path())
        except ValueError as e:
            return jresp(400, {"ok": False, "code": "bad", "text": str(e)}, cors)
        return jresp(200, {"ok": True, "snapshot": snap}, cors)


def register(web: Any, api: Any) -> Shortcut:
    handler = Shortcut(api)
    web.route("/dashboard/shortcut", handler.root)
    web.route(PAGE, handler.page, with_headers=True)
    web.route(USERSCRIPT_PATH, handler.userscript, with_headers=True)
    web.route(f"{API}state", handler.api_state, with_headers=True)
    web.route_json(f"{API}diet", handler.api_diet, max_body=4096)
    web.route_post(DIET_CHECK_PATH, handler.diet_check, max_body=4096, with_headers=True, cross_site=True)
    web.route_post(AUDIT_PATH, handler.post_audit_snapshot, max_body=AUDIT_BODY_MAX, with_headers=True, cross_site=True)
    return handler
