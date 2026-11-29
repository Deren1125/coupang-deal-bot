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

from dealbot.dashboard import autopub, cmtcap, one, seoi, statscap
from dealbot.dashboard.actions import RateWindow

log = logging.getLogger(__name__)

VERSION = 1
PAGE = "/dashboard/shortcut/"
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
    "아래 '단축어 코드 복사' 버튼을 누릅니다.",
    "아이패드 '단축어' 앱 → 오른쪽 위 '+' → 동작 추가 → '웹페이지에서 JavaScript 실행'을 고릅니다.",
    "기본 예시 코드를 모두 지우고 복사한 코드를 붙여 넣습니다.",
    "단축어 이름을 '블로그 한 번에'로 저장하고, 위쪽 정보(i) → '공유 시트에서 보기'를 켭니다.",
    "사파리에서 네이버 글쓰기 · 통계 · 이웃새글 · 내 발행 글을 열고 공유 단추 → '블로그 한 번에'를 누르면 화면에 맞춰 자동으로 실행됩니다.",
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


def build_shortcut_script(
    public_url: str,
    *,
    autopub_key: str,
    seoi_key: str,
    stat_key: str,
    post_audit_key: str,
    include_autopub: bool = True,
) -> dict[str, Any]:
    """iOS Apple 단축어 '웹페이지에서 JavaScript 실행' 용 자급형 통합 스크립트 생성.
    원격 코드 실행(eval/new Function) 0건 · 사파리 책갈피 50KB 제한 없음 · completion() 호출 보장."""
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
            autopub._code()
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
        f"// 블로그 한 번에 Apple 단축어 통합 실행기 v{VERSION} (원격 eval 0 · 자급형)\n"
        "(async function () {\n"
        f"  const CFG = {cfg_json};\n"
        "  const L = location, D = document;\n"
        "  let doneMsg = '블로그 한 번에 실행 완료';\n"
        "  const show = (msg) => {\n"
        "    doneMsg = String(msg || doneMsg);\n"
        "    let el = D.getElementById('sb-sc-toast');\n"
        "    if (!el) {\n"
        "      el = D.createElement('div');\n"
        "      el.id = 'sb-sc-toast';\n"
        "      el.style.cssText = 'position:fixed;left:10px;right:10px;bottom:14px;z-index:2147483647;padding:12px 14px;border-radius:12px;background:#0b3d2e;color:#fff;font:14px/1.5 -apple-system,sans-serif;white-space:pre-line;box-shadow:0 6px 20px rgba(0,0,0,.25)';\n"
        "      el.onclick = () => el.remove();\n"
        "      (D.body || D.documentElement).appendChild(el);\n"
        "    }\n"
        "    el.textContent = doneMsg;\n"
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
        "    const h = L.hostname, p = L.pathname;\n"
        "    const isWrite = h === 'blog.naver.com' && /(postwrite|GoBlogWrite|PostWriteForm)/i.test(p + L.search);\n"
        "    const isStat = /(^|\\.)stat\\.naver\\.com$/.test(h) || h === 'admin.blog.naver.com' || (/(^|\\.)blog\\.naver\\.com$/.test(h) && /\\/(stats?|statistics?)(\\/|$|\\.naver)/i.test(p));\n"
        "    const mPost = /(^|\\.)blog\\.naver\\.com$/.test(h) && (p.match(/^\\/([A-Za-z0-9_-]+)\\/(\\d{4,20})(?:\\/|$)/) || (/PostView\\.naver/i.test(p) && new URLSearchParams(L.search).get('logNo') ? [null, new URLSearchParams(L.search).get('blogId'), new URLSearchParams(L.search).get('logNo')] : null));\n"
        "    if (isWrite) {\n"
        "      await runAutopub();\n"
        "      doneMsg = '하루치 한 번에 실행됨';\n"
        "    } else if (mPost && isOurBlogId(mPost[1])) {\n"
        "      const msg = await runPostAudit(CFG);\n"
        "      show(msg);\n"
        "    } else if (isStat || h === 'm.blog.naver.com') {\n"
        "      const diet = await checkDiet();\n"
        "      if (diet && diet.run_today === false) {\n"
        "        show('작업 다이어트: ' + (diet.summary || '오늘은 쉬는 날(발행만)') + '\\n오늘만 실행하려면 대시보드 단축어 화면에서 켜 주세요.');\n"
        "      } else {\n"
        "        await runOne();\n"
        "        doneMsg = isStat ? '통계 전송 실행됨' : '댓글·서이추 실행됨';\n"
        "      }\n"
        "    } else {\n"
        "      show('네이버 글쓰기 · 통계 · 이웃새글 · 내 발행 글 화면에서 실행해 주세요.');\n"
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
    """단축어·작업 다이어트·발행 글 사후검수 스냅샷 핸들러."""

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

    def state_data(self) -> dict[str, Any]:
        db = self.api.bot.db
        tz = self._tz()
        diet = diet_status(db, tz=tz)
        snaps = load_snapshots(db)[:20]
        public_url = str(getattr(self.api.bot.settings.dashboard, "public_url", "") or "").strip()
        bundle: dict[str, Any] | None = None
        bundle_error = ""
        if public_url:
            try:
                bundle = build_shortcut_script(
                    public_url,
                    autopub_key=autopub.key(db),
                    seoi_key=seoi.key(db),
                    stat_key=statscap.key(db),
                    post_audit_key=audit_key(db),
                    include_autopub=bool(self.api.bot.settings.dashboard.auto_pub),
                )
            except ValueError as e:
                bundle_error = f"대시보드 공개 주소 확인 필요({e})"
        else:
            bundle_error = "대시보드 공개 주소(https://…)가 아직 설정되지 않았어요"
        return {
            "version": VERSION,
            "diet": diet,
            "bundle": bundle,
            "bundle_error": bundle_error,
            "snapshots": snaps,
        }

    async def root(self, query: dict[str, str]) -> Any:
        return 301, PAGE, None, {"Cache-Control": "no-store"}

    async def page(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        boot = {
            "csrf": self.api.csrf_token(headers),
            "data": self.state_data(),
        }
        return 200, page_html(boot), HT, {**_page_headers(), **self.api.renew_headers(headers)}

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
        """단축어·크롬 확장이 서이추·통계 실행 전 호출하는 데이터 전용 확인 길 (코드 내려주지 않음)."""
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
        """주인 브라우저(단축어·PC 크롬 확장)가 보낸 발행 글 읽기 전용 DOM 지표 저장."""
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
    web.route(f"{API}state", handler.api_state, with_headers=True)
    web.route_json(f"{API}diet", handler.api_diet, max_body=4096)
    web.route_post(DIET_CHECK_PATH, handler.diet_check, max_body=4096, with_headers=True, cross_site=True)
    web.route_post(AUDIT_PATH, handler.post_audit_snapshot, max_body=AUDIT_BODY_MAX, with_headers=True, cross_site=True)
    return handler
