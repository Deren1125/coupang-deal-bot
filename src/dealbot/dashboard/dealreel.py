"""대시보드 '딜' 탭 '릴스 만들기' 백엔드 API (주인 12/10 결정 · @oneul_hot_deal).

흐름 (폰·아이패드만으로 끝까지):
  1) GET  /dashboard/api/dealreel/state   — 고를 수 있는 딜 목록 · 만든/올린/신고·삭제 목록 · 신고된 출처 목록
  2) POST /dashboard/api/dealreel/upload  — 폰 영상 올리기 (.mp4/.mov, 100MB 안 · 스트리밍 저장)
  3) POST /dashboard/api/dealreel/make    — 쇼츠 서버 POST /api/deal-reel 호출 → mp4 미리보기 저장
                                            · 인스타·틱톡 로그인/우회 필요 주소는 즉시 안내('폰에 저장해서 올려 주세요')
                                            · 영상 넣을 때 출처(@원계정) 필수 · 신고된 출처는 차단
  4) POST /dashboard/api/dealreel/publish — '올리기' 한 번 → @oneul_hot_deal 릴스 발행 + 댓글→DM 자동 켜기(ig_dm)
  5) POST /dashboard/api/dealreel/status  — 신고/삭제 처리 → 해당 출처를 신고 출처 목록에 자동 등록(재사용 차단)

지킬 것:
  - 모든 경로는 /dashboard 로그인 + POST 는 CSRF(api.guard) 아래.
  - 서버는 인스타·틱톡에 로그인하거나 차단을 우회해서 영상을 받지 않음.
  - 응답에 토큰·비밀값·내부 경로를 넣지 않음.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger(__name__)

JT = "application/json; charset=utf-8"
API_PREFIX = "/dashboard/api/dealreel"
MAX_VIDEO_BYTES = 100 * 1024 * 1024  # 100 MB
ALLOWED_EXTS = (".mp4", ".mov", ".m4v")
UPLOAD_ID_RE = re.compile(r"^dr_[a-z0-9]{12,32}$")
REEL_ID_RE = re.compile(r"^rl_[a-z0-9]{8,32}$")
IG_DM_KV_KEY = "ig_dm:posts"
CTA_LINE = "💬 '링크' 댓글 → DM 으로 보내드려요"

# 서버가 로그인하거나 차단을 우회해서 받으면 안 되는 도메인
NO_LOGIN_BYPASS_DOMAINS: tuple[str, ...] = (
    "instagram.com",
    "instagr.am",
    "tiktok.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
    "threads.net",
    "facebook.com",
    "fb.watch",
    "x.com",
    "twitter.com",
)
LOGIN_BLOCK_GUIDE = "인스타·틱톡 등 로그인이나 차단이 필요한 주소는 서버에서 받지 않아요 — 폰에 저장해서 파일로 올려 주세요"

MALL_DISCLOSURES: dict[str, str] = {
    "coupang": "광고 · 쿠팡 파트너스 활동으로 일정액의 수수료를 제공받을 수 있습니다",
    "naver": "광고 · 네이버 쇼핑 커넥트 활동으로 일정액의 수수료를 제공받을 수 있습니다",
    "toss": "광고 · 토스 쇼핑 제휴 활동으로 일정액의 수수료를 제공받을 수 있습니다",
    "ali": "광고 · 제휴 링크를 통해 구매 시 일정액의 수수료를 제공받을 수 있습니다",
}


def _jresp(status: int, obj: Any, headers: dict[str, str] | None = None) -> tuple[int, str, str, dict[str, str]]:
    hdrs = {"Cache-Control": "no-store", **(headers or {})}
    return status, json.dumps(obj, ensure_ascii=False, separators=(",", ":")), JT, hdrs


def _err(status: int, code: str, text: str) -> tuple[int, str, str, dict[str, str]]:
    return _jresp(status, {"ok": False, "status": "error", "code": code, "text": text})


def normalize_credit(raw: str) -> str:
    """출처(@원계정 · 채널명) 표시용 정리."""
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    s = re.sub(r"^영상\s*[:：]\s*", "", s).strip()
    return s[:40]


def credit_key(raw: str) -> str:
    """신고 출처 비교용 정규화 키 (대소문자·앞쪽 @ 무시)."""
    c = normalize_credit(raw).lower()
    return c.lstrip("@").strip()


def check_video_url(url: str) -> str:
    """공개 영상 주소 검사 — 로그인·차단 우회가 필요한 주소는 거부하고 폰 저장 안내."""
    u = str(url or "").strip()
    if not u:
        return ""
    parsed = urllib.parse.urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("영상 주소는 http:// 또는 https:// 공개 주소로 넣어 주세요")
    host = (parsed.hostname or "").lower().strip(".")
    for blocked in NO_LOGIN_BYPASS_DOMAINS:
        if host == blocked or host.endswith("." + blocked):
            raise ValueError(LOGIN_BLOCK_GUIDE)
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.startswith(("10.", "192.168.", "169.254.")):
        raise ValueError("내부 네트워크 주소는 사용할 수 없어요")
    return u


def _shorts_base_url() -> str:
    for env_key in ("SHORTS_SERVER_URL", "DEAL_REEL_SERVER_URL", "DEALBOT_YT_BASE"):
        v = (os.environ.get(env_key) or "").strip().rstrip("/")
        if v.startswith(("http://", "https://")):
            return v
    try:
        from dealbot.dashboard import uploadplan

        base = getattr(uploadplan, "YT_BASE", "")
        if isinstance(base, str) and base.startswith("https://"):
            return base.rstrip("/")
    except Exception:  # noqa: BLE001
        pass
    return ""


def _shorts_api_token() -> str:
    return (os.environ.get("DEAL_REEL_API_TOKEN") or "").strip()


def _disclosure_for_mall(shop_key: str, mall_label: str) -> str:
    low = (shop_key or "").lower()
    if low in MALL_DISCLOSURES:
        return MALL_DISCLOSURES[low]
    return f"광고 · {mall_label or '제휴'} 링크를 통해 구매 시 소정의 수수료를 제공받을 수 있습니다"


def _ext_from_headers(headers: dict[str, str]) -> str:
    fname = urllib.parse.unquote((headers.get("x-file-name") or headers.get("x-filename") or "").strip())
    ext = Path(fname).suffix.lower() if fname else ""
    if ext in ALLOWED_EXTS:
        return ext
    ctype = (headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if ctype == "video/quicktime":
        return ".mov"
    if ctype in ("video/mp4", "video/x-m4v"):
        return ".mp4"
    return ""


def _looks_like_video_file(path: Path) -> bool:
    """간단한 MP4/MOV 매직 헤더 검사 (ftyp/moov/mdat/wide 박스 확인)."""
    try:
        head = path.read_bytes()[:64]
    except OSError:
        return False
    if len(head) < 12:
        return False
    return any(sig in head[:32] for sig in (b"ftyp", b"moov", b"mdat", b"wide", b"free"))


def build_reel_caption(deal: dict[str, Any], *, source_credit: str = "", highlights: list[str] | None = None) -> str:
    """@oneul_hot_deal 릴스 본문(캡션) — 첫 줄 광고 고지 + 가격·핵심 + 댓글→DM CTA + 영상 출처."""
    disc = str(deal.get("disclosure") or "").strip()
    if not disc:
        disc = _disclosure_for_mall("", str(deal.get("mall") or "핫딜"))
    elif "광고" not in disc:
        disc = f"광고 · {disc}"

    title = str(deal.get("title") or "").strip()
    price = int(deal.get("price") or 0)
    reg = int(deal.get("regular_price") or 0)
    pct = int(deal.get("discount_pct") or 0)
    mall = str(deal.get("mall") or "핫딜").strip()

    lines = [disc, ""]
    if pct >= 5 and reg > price:
        lines.append(f"🔥 {title}")
        lines.append(f"평소가 {reg:,}원 → 지금 {price:,}원 (-{pct}% · {mall})")
    else:
        lines.append(f"🔥 {title}")
        lines.append(f"지금 {price:,}원 ({mall})")

    hl = [re.sub(r"\s+", " ", str(x or "")).strip() for x in (highlights or []) if str(x or "").strip()]
    for h in hl[:3]:
        lines.append(f"• {h}")

    lines.append("")
    lines.append(CTA_LINE)
    credit = normalize_credit(source_credit)
    if credit:
        lines.append(f"영상: {credit}")
    return "\n".join(lines).strip()


def _build_multipart_body(
    fields: dict[str, str],
    file_field: str,
    file_path: Path,
    file_content_type: str = "video/mp4",
) -> tuple[bytes, str]:
    """표준 라이브러리만으로 multipart/form-data 본문 생성."""
    boundary = f"----DealReelBoundary{secrets.token_hex(12)}"
    parts: list[bytes] = []
    for k, v in fields.items():
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{k}"\r\n\r\n'
            f"{v}\r\n".encode("utf-8")
        )
    safe_name = re.sub(r"[^0-9A-Za-z._-]+", "_", file_path.name) or "video.mp4"
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{file_field}"; filename="{safe_name}"\r\n'
        f"Content-Type: {file_content_type}\r\n\r\n".encode("utf-8")
    )
    parts.append(file_path.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def _default_call_shorts_api(
    shorts_base: str,
    token: str,
    payload: dict[str, Any],
    video_path: Path | None = None,
) -> dict[str, Any]:
    """쇼츠 서버 POST /api/deal-reel 호출 (동기 — asyncio.to_thread 에서 실행)."""
    if not shorts_base:
        raise RuntimeError("쇼츠 서버 주소(SHORTS_SERVER_URL)가 설정되지 않았어요")
    if not token:
        raise RuntimeError("쇼츠 서버 연동 토큰(DEAL_REEL_API_TOKEN)이 설정되지 않았어요")
    url = shorts_base.rstrip("/") + "/api/deal-reel"
    hdrs: dict[str, str] = {"X-Deal-Reel-Token": token, "Accept": "application/json"}
    if video_path is not None and video_path.is_file():
        ctype_file = "video/quicktime" if video_path.suffix.lower() == ".mov" else "video/mp4"
        body, ctype = _build_multipart_body(
            {"deal_json": json.dumps(payload, ensure_ascii=False)},
            "video",
            video_path,
            file_content_type=ctype_file,
        )
        hdrs["Content-Type"] = ctype
    else:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        hdrs["Content-Type"] = "application/json; charset=utf-8"

    req = urllib.request.Request(url, data=body, headers=hdrs, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180.0) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {"ok": False, "error": "빈 응답"}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        try:
            err_obj = json.loads(detail)
            msg = str(err_obj.get("detail") or err_obj.get("error") or detail)
        except ValueError:
            msg = detail or f"HTTP {exc.code}"
        raise RuntimeError(f"쇼츠 서버 오류({exc.code}): {msg}") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"쇼츠 서버 연결 실패: {type(exc).__name__}") from exc


def list_selectable_deals(bot: Any, *, limit: int = 30) -> list[dict[str, Any]]:
    """딜 탭 '릴스 만들기'에서 고를 수 있는 최근/오늘 딜 목록 (대기열 + 최근 발행)."""
    db = bot.db
    reg = getattr(bot, "registry", None)
    seen: set[str] = set()
    deals: list[dict[str, Any]] = []

    def _shop_name(key: str) -> str:
        if reg is not None:
            s = reg.get(key)
            if s is not None and getattr(s, "name", None):
                return str(s.name)
        return {"coupang": "쿠팡", "naver": "네이버", "toss": "토스", "11st": "11번가"}.get(key, key or "핫딜")

    # 1) 최근 대기열 딜 (링크 대기·승인 대기·발행 완료 포함 — 가격/정가/최저가/이미지/제휴링크 정보 풍부)
    try:
        rows = db._q(
            "SELECT id, product_id, source, payload, status, created_at FROM deal_queue ORDER BY id DESC LIMIT ?",
            (limit * 2,),
        )
    except Exception:  # noqa: BLE001
        rows = []

    from dealbot.models import Deal

    for r in rows:
        try:
            d = Deal.from_dict(json.loads(r["payload"]))
        except Exception:  # noqa: BLE001
            continue
        p = d.product
        if not p.price or p.price <= 0:
            continue
        did = f"q{int(r['id'])}_{re.sub(r'[^0-9A-Za-z_-]+', '', str(p.product_id or ''))[:28]}"
        if did in seen:
            continue
        seen.add(did)
        mall = _shop_name(p.shop)
        regular = int(p.original_price or 0)
        if regular < p.price:
            regular = int(d.verdict.avg_price or 0) if getattr(d, "verdict", None) else p.price
        if regular < p.price:
            regular = p.price
        lowest = int(d.verdict.low_price or 0) if getattr(d, "verdict", None) else p.price
        if lowest <= 0:
            lowest = p.price
        pct = int(round(p.effective_discount_rate() or 0))
        if pct <= 0 and regular > p.price:
            pct = int(round((1.0 - p.price / float(regular)) * 100.0))
        link_url = str(d.affiliate_url or p.url or "").strip()
        deals.append({
            "deal_id": did,
            "qid": int(r["id"]),
            "product_id": str(p.product_id or ""),
            "title": " ".join(str(p.name or "").split())[:90],
            "price": int(p.price),
            "regular_price": int(regular),
            "lowest_price": int(lowest),
            "discount_pct": max(0, min(99, pct)),
            "mall": mall,
            "shop": str(p.shop or ""),
            "disclosure": _disclosure_for_mall(str(p.shop or ""), mall),
            "image_url": str(p.image_url or ""),
            "link_id": f"q{int(r['id'])}",
            "link_url": link_url,
            "status": str(r["status"] or ""),
            "at": str(r["created_at"] or ""),
        })
        if len(deals) >= limit:
            break

    # 2) 발행 기록(posts)에서 대기열에 없는 최근 딜 보강
    if len(deals) < limit:
        try:
            posts = db.recent_posts(limit)
        except Exception:  # noqa: BLE001
            posts = []
        for idx, po in enumerate(posts):
            pid = str(po.get("product_id") or f"p{idx}")
            price = int(po.get("price") or 0)
            if price <= 0:
                continue
            if any(x.get("product_id") == pid for x in deals):
                continue
            did = f"post_{re.sub(r'[^0-9A-Za-z_-]+', '', pid)[:36]}"
            if did in seen:
                continue
            seen.add(did)
            src = str(po.get("source") or "핫딜")
            mall = _shop_name(src)
            deals.append({
                "deal_id": did,
                "qid": None,
                "product_id": pid,
                "title": " ".join(str(po.get("name") or pid).split())[:90],
                "price": price,
                "regular_price": price,
                "lowest_price": price,
                "discount_pct": 0,
                "mall": mall,
                "shop": src,
                "disclosure": _disclosure_for_mall(src, mall),
                "image_url": "",
                "link_id": pid[:40],
                "link_url": str(po.get("affiliate_url") or ""),
                "status": "published",
                "at": str(po.get("posted_at") or ""),
            })
            if len(deals) >= limit:
                break

    return deals


class DealReelDesk:
    """딜 탭 '릴스 만들기' 상태·업로드·제작·발행·신고 출처 관리."""

    def __init__(
        self,
        api: Any,
        *,
        shorts_call_fn: Callable[[str, str, dict[str, Any], Path | None], dict[str, Any]] | None = None,
        publish_fn: Callable[[str, str], Any] | None = None,
    ) -> None:
        self.api = api
        self.bot = api.bot
        self.base_dir = Path(self.bot.settings.data_dir) / "deal_reels"
        self.uploads_dir = self.base_dir / "uploads"
        self.store_path = self.base_dir / "store.json"
        self.shorts_call_fn = shorts_call_fn or _default_call_shorts_api
        self.publish_fn = publish_fn

    def _load(self) -> dict[str, Any]:
        if self.store_path.is_file():
            try:
                doc = json.loads(self.store_path.read_text(encoding="utf-8"))
                if isinstance(doc, dict):
                    doc.setdefault("reels", [])
                    doc.setdefault("reported_sources", {})
                    return doc
            except (OSError, ValueError):
                pass
        return {"reels": [], "reported_sources": {}}

    def _save(self, doc: dict[str, Any]) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.store_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.store_path)

    def tmp_upload_path(self) -> Path:
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        return self.uploads_dir / f".tmp_{secrets.token_hex(8)}.part"

    def _find_upload(self, upload_id: str) -> Path | None:
        uid = str(upload_id or "").strip()
        if not UPLOAD_ID_RE.fullmatch(uid):
            return None
        for ext in ALLOWED_EXTS:
            p = self.uploads_dir / f"{uid}{ext}"
            if p.is_file():
                return p
        return None

    def _enable_ig_dm_post(self, *, media_id: str, reel: dict[str, Any]) -> bool:
        """댓글→DM 자동 켜기: ig_dm 모듈이 있으면 직접 등록 + DB kv(ig_dm:posts) 에 영구 저장."""
        now = datetime.now(UTC)
        deal = reel.get("deal") or {}
        entry = {
            "media_id": str(media_id),
            "reel_id": str(reel.get("id") or ""),
            "deal_id": str(deal.get("deal_id") or ""),
            "title": str(deal.get("title") or ""),
            "price": int(deal.get("price") or 0),
            "regular_price": int(deal.get("regular_price") or 0),
            "mall": str(deal.get("mall") or ""),
            "disclosure": str(deal.get("disclosure") or ""),
            "link_id": str(deal.get("link_id") or ""),
            "link_url": str(deal.get("link_url") or ""),
            "keyword": "링크",
            "enabled": True,
            "enabled_at": now.isoformat(timespec="seconds"),
            "expires_at": (now + timedelta(days=7)).isoformat(timespec="seconds"),
        }
        # 1) DB kv 저장 (ig_dm.py 폴링/웹훅이 자동 인식)
        try:
            raw = self.bot.db.kv_get(IG_DM_KV_KEY)
            posts = json.loads(raw) if raw else {}
            if not isinstance(posts, dict):
                posts = {}
            posts[str(media_id)] = entry
            # 최근 100개 유지
            if len(posts) > 100:
                oldest = sorted(posts.items(), key=lambda kv: str((kv[1] or {}).get("enabled_at") or ""))[:-100]
                for k, _ in oldest:
                    posts.pop(k, None)
            self.bot.db.kv_set(IG_DM_KV_KEY, json.dumps(posts, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: ig_dm kv 저장 실패: %s", exc)

        # 2) ig_dm 모듈이 배포돼 있으면 직접 등록 훅도 호출
        try:
            from dealbot.publisher import ig_dm  # type: ignore[import-not-found]

            reg_fn = getattr(ig_dm, "register_dm_post", None) or getattr(ig_dm, "enable_post", None)
            if callable(reg_fn):
                reg_fn(self.bot.db, **entry)
        except Exception:  # noqa: BLE001
            pass
        return True

    # ---------------------------------------------------------- HTTP 핸들러
    async def state(self, query: dict[str, str]) -> Any:
        doc = self._load()
        reels = list(doc.get("reels") or [])
        reported = dict(doc.get("reported_sources") or {})
        deals = list_selectable_deals(self.bot, limit=30)
        counts = {
            "made": sum(1 for r in reels if r.get("status") == "made"),
            "published": sum(1 for r in reels if r.get("status") == "published"),
            "reported": sum(1 for r in reels if r.get("status") in ("reported", "deleted")),
        }
        ig = getattr(self.bot, "instagram", None)
        ig_ready = bool(ig is not None and getattr(ig, "enabled", False))
        return _jresp(200, {
            "ok": True,
            "deals": deals,
            "reels": reels[:60],
            "reported_sources": list(reported.values()),
            "counts": counts,
            "shorts_ready": bool(_shorts_base_url() and _shorts_api_token()),
            "ig_ready": ig_ready,
            "max_video_mb": MAX_VIDEO_BYTES // (1024 * 1024),
        })

    async def upload(self, query: dict[str, str], headers: dict[str, str], path: Path) -> Any:
        try:
            g = self.api.guard(headers)
            if len(g) == 4:
                return g
            caller, _ident = g  # type: ignore[misc]
            ext = _ext_from_headers(headers)
            if not ext:
                return _err(415, "bad_type", "영상은 mp4 또는 mov 파일만 올릴 수 있어요")
            if not path.is_file():
                return _err(400, "empty", "영상 파일이 비어 있어요")
            size = path.stat().st_size
            if size <= 0:
                return _err(400, "empty", "영상 파일이 비어 있어요")
            if size > MAX_VIDEO_BYTES:
                return _err(413, "too_big", "영상 파일이 100MB 를 넘어요 — 100MB 이하로 올려 주세요")
            if not _looks_like_video_file(path):
                return _err(415, "bad_type", "올바른 mp4·mov 영상 파일이 아니에요")

            upload_id = f"dr_{secrets.token_hex(8)}"
            self.uploads_dir.mkdir(parents=True, exist_ok=True)
            dst = self.uploads_dir / f"{upload_id}{ext}"
            path.replace(dst)
            orig_name = urllib.parse.unquote((headers.get("x-file-name") or headers.get("x-filename") or f"{upload_id}{ext}").strip())[:80]
            self.api.audit(
                session8=caller.session,
                client8=caller.client8,
                action="dealreel.upload",
                target=upload_id,
                args={"bytes": size, "ext": ext},
                code="done",
                action_id=None,
            )
            return _jresp(200, {"ok": True, "upload_id": upload_id, "filename": orig_name, "bytes": size})
        finally:
            if path.exists():
                path.unlink(missing_ok=True)

    async def make(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]

        deal_id = str(body.get("deal_id") or "").strip()
        deal = body.get("deal") if isinstance(body.get("deal"), dict) else None
        if deal is None and deal_id:
            for d in list_selectable_deals(self.bot, limit=50):
                if d["deal_id"] == deal_id:
                    deal = d
                    break
        if not isinstance(deal, dict) or not str(deal.get("title") or "").strip() or int(deal.get("price") or 0) <= 0:
            return _err(400, "bad_deal", "딜을 먼저 골라 주세요")

        upload_id = str(body.get("upload_id") or "").strip()
        video_file: Path | None = None
        if upload_id:
            video_file = self._find_upload(upload_id)
            if video_file is None:
                return _err(400, "no_upload", "올린 영상 파일을 찾을 수 없어요 — 다시 올려 주세요")

        raw_vurl = str(body.get("video_url") or "").strip()
        video_url = ""
        if raw_vurl and video_file is None:
            try:
                video_url = check_video_url(raw_vurl)
            except ValueError as exc:
                return _err(400, "bad_video_url", str(exc))

        source_credit = normalize_credit(str(body.get("source_credit") or ""))
        has_video = bool(video_file is not None or video_url)
        if has_video and not source_credit:
            return _err(400, "need_credit", "영상을 넣을 때는 출처(원 계정·채널 이름)를 꼭 적어 주세요")

        doc = self._load()
        reported = doc.get("reported_sources") or {}
        ckey = credit_key(source_credit)
        if ckey and ckey in reported:
            rep_info = reported[ckey]
            reason = str(rep_info.get("reason") or "신고/삭제 이력")
            return _err(409, "reported_source", f"신고된 출처({source_credit})는 다시 쓸 수 없어요 ({reason})")

        raw_hl = body.get("highlights")
        if isinstance(raw_hl, str):
            highlights = [ln.strip() for ln in raw_hl.splitlines() if ln.strip()][:3]
        elif isinstance(raw_hl, list):
            highlights = [str(x).strip() for x in raw_hl if str(x or "").strip()][:3]
        else:
            highlights = []

        payload = {
            "deal_id": str(deal.get("deal_id") or deal_id),
            "title": str(deal.get("title") or ""),
            "price": int(deal.get("price") or 0),
            "regular_price": int(deal.get("regular_price") or deal.get("price") or 0),
            "lowest_price": int(deal.get("lowest_price") or deal.get("price") or 0),
            "discount_pct": int(deal.get("discount_pct") or 0),
            "image_url": str(deal.get("image_url") or ""),
            "mall": str(deal.get("mall") or "핫딜"),
            "disclosure": str(deal.get("disclosure") or _disclosure_for_mall(str(deal.get("shop") or ""), str(deal.get("mall") or ""))),
            "link_id": str(deal.get("link_id") or deal.get("deal_id") or ""),
            "source_credit": source_credit,
            "highlights": highlights,
            "force": bool(body.get("force", False)),
        }
        if video_url:
            payload["video_url"] = video_url

        shorts_base = _shorts_base_url()
        token = _shorts_api_token()
        try:
            res = await asyncio.to_thread(self.shorts_call_fn, shorts_base, token, payload, video_file)
        except Exception as exc:  # noqa: BLE001
            self.api.audit(
                session8=caller.session,
                client8=caller.client8,
                action="dealreel.make",
                target=payload["deal_id"],
                args={"video_mode": "upload" if video_file else ("url" if video_url else "photo")},
                code="failed",
                action_id=None,
            )
            return _err(502, "shorts_failed", str(exc)[:240])

        if not isinstance(res, dict) or not res.get("ok"):
            msg = str((res or {}).get("error") or (res or {}).get("detail") or "딜 릴스 만들기에 실패했어요")
            return _err(422, "make_failed", msg[:240])

        mp4_url = str(res.get("mp4_url") or "").strip()
        if mp4_url.startswith("/") and shorts_base:
            mp4_url = shorts_base.rstrip("/") + mp4_url

        reel_id = f"rl_{secrets.token_hex(6)}"
        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        record = {
            "id": reel_id,
            "status": "made",
            "deal": {
                "deal_id": payload["deal_id"],
                "title": payload["title"],
                "price": payload["price"],
                "regular_price": payload["regular_price"],
                "lowest_price": payload["lowest_price"],
                "discount_pct": payload["discount_pct"],
                "mall": payload["mall"],
                "disclosure": payload["disclosure"],
                "link_id": payload["link_id"],
                "link_url": str(deal.get("link_url") or ""),
            },
            "source_credit": source_credit,
            "video_mode": "upload" if video_file is not None else ("url" if video_url else "photo"),
            "highlights": highlights,
            "mp4_url": mp4_url,
            "duration_sec": float(res.get("duration_sec") or 10.5),
            "qc_ok": bool((res.get("qc") or {}).get("ok", True)),
            "media_id": "",
            "dm_enabled": False,
            "created_at": now_iso,
            "published_at": "",
            "status_at": now_iso,
            "report_reason": "",
        }
        doc.setdefault("reels", []).insert(0, record)
        doc["reels"] = doc["reels"][:120]
        self._save(doc)

        self.api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="dealreel.make",
            target=reel_id,
            args={"deal_id": payload["deal_id"], "video_mode": record["video_mode"], "credit": source_credit},
            code="done",
            action_id=None,
        )
        return _jresp(200, {"ok": True, "reel": record})

    async def publish(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]

        reel_id = str(body.get("reel_id") or "").strip()
        if not REEL_ID_RE.fullmatch(reel_id):
            return _err(400, "bad_id", "올릴 릴스를 찾지 못했어요")

        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is None:
            return _err(404, "not_found", "릴스 기록을 찾지 못했어요")
        if target.get("status") in ("reported", "deleted"):
            return _err(409, "reported", "신고·삭제된 릴스는 올릴 수 없어요")

        # 신고된 출처 재확인
        ckey = credit_key(str(target.get("source_credit") or ""))
        if ckey and ckey in (doc.get("reported_sources") or {}):
            return _err(409, "reported_source", f"신고된 출처({target.get('source_credit')})는 올릴 수 없어요")

        mp4_url = str(target.get("mp4_url") or "").strip()
        if not mp4_url.startswith(("http://", "https://")):
            return _err(400, "no_mp4", "공개 영상 주소(mp4_url)가 없어 인스타에 올릴 수 없어요")

        caption = str(body.get("caption") or "").strip() or build_reel_caption(
            target.get("deal") or {},
            source_credit=str(target.get("source_credit") or ""),
            highlights=list(target.get("highlights") or []),
        )

        if self.publish_fn is not None:
            pub_res = self.publish_fn(mp4_url, caption)
            if asyncio.iscoroutine(pub_res):
                pub_res = await pub_res
        else:
            ig = getattr(self.bot, "instagram", None)
            if ig is None or not getattr(ig, "enabled", False):
                return _err(503, "ig_off", "인스타그램(@oneul_hot_deal) 연동이 꺼져 있어요 — 연결 탭을 확인해 주세요")
            pub_res = await ig.publish_reel(mp4_url, caption)

        ok = bool(getattr(pub_res, "ok", False) if not isinstance(pub_res, dict) else pub_res.get("ok"))
        if not ok:
            err_msg = str(
                (getattr(pub_res, "error", None) if not isinstance(pub_res, dict) else pub_res.get("error"))
                or "인스타 릴스 발행에 실패했어요"
            )
            return _err(502, "publish_failed", err_msg[:200])

        mid_raw = getattr(pub_res, "message_id", None) if not isinstance(pub_res, dict) else pub_res.get("media_id") or pub_res.get("message_id")
        media_id = str(mid_raw or f"reel_{int(time.time())}")
        dm_on = self._enable_ig_dm_post(media_id=media_id, reel=target)

        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        target["status"] = "published"
        target["media_id"] = media_id
        target["dm_enabled"] = dm_on
        target["caption"] = caption
        target["published_at"] = now_iso
        target["status_at"] = now_iso
        self._save(doc)

        self.api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="dealreel.publish",
            target=reel_id,
            args={"media_id": media_id, "dm_enabled": dm_on},
            code="done",
            action_id=None,
        )
        return _jresp(200, {"ok": True, "reel": target, "media_id": media_id, "dm_enabled": dm_on})

    async def set_status(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]

        reel_id = str(body.get("reel_id") or "").strip()
        new_st = str(body.get("status") or "").strip().lower()
        reason = re.sub(r"\s+", " ", str(body.get("reason") or "")).strip()[:120]
        if not REEL_ID_RE.fullmatch(reel_id) or new_st not in ("reported", "deleted", "made"):
            return _err(400, "bad_args", "릴스 번호나 상태가 올바르지 않아요")

        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is None:
            return _err(404, "not_found", "릴스 기록을 찾지 못했어요")

        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        target["status"] = new_st
        target["status_at"] = now_iso
        if reason:
            target["report_reason"] = reason

        blocked_credit = ""
        if new_st in ("reported", "deleted"):
            credit = normalize_credit(str(target.get("source_credit") or ""))
            ck = credit_key(credit)
            if ck:
                doc.setdefault("reported_sources", {})[ck] = {
                    "credit": credit,
                    "key": ck,
                    "reel_id": reel_id,
                    "reason": reason or ("신고됨" if new_st == "reported" else "삭제됨"),
                    "at": now_iso,
                }
                blocked_credit = credit

        self._save(doc)
        self.api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="dealreel.status",
            target=reel_id,
            args={"status": new_st, "blocked_credit": blocked_credit},
            code="done",
            action_id=None,
        )
        return _jresp(200, {
            "ok": True,
            "reel": target,
            "blocked_credit": blocked_credit,
            "reported_sources": list((doc.get("reported_sources") or {}).values()),
        })


def register(
    web: Any,
    api: Any,
    *,
    shorts_call_fn: Callable[[str, str, dict[str, Any], Path | None], dict[str, Any]] | None = None,
    publish_fn: Callable[[str, str], Any] | None = None,
) -> DealReelDesk:
    """대시보드 API 에 딜 탭 '릴스 만들기' 경로 등록."""
    desk = DealReelDesk(api, shorts_call_fn=shorts_call_fn, publish_fn=publish_fn)
    web.route(f"{API_PREFIX}/state", desk.state)
    web.route_stream(
        f"{API_PREFIX}/upload",
        desk.upload,
        max_body=lambda _h: MAX_VIDEO_BYTES,
        tmp_path=desk.tmp_upload_path,
    )
    web.route_json(f"{API_PREFIX}/make", desk.make, max_body=64 * 1024)
    web.route_json(f"{API_PREFIX}/publish", desk.publish, max_body=32 * 1024)
    web.route_json(f"{API_PREFIX}/status", desk.set_status, max_body=16 * 1024)
    return desk
