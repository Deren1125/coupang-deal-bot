"""인스타그램(@oneul_hot_deal) 댓글→DM 자동 발송 + 악플 거르개 + 공개 답글 (주인 12/10 결정 · 공식 API 전용).

원칙 (owner_decisions.md 12/10 · ig_comment_dm_plan_1210.md):
  1) 공식 Instagram Graph API 만 사용 (브라우저/비밀번호 자동 로그인 절대 금지 · @oneul_hot_deal main 계정만).
  2) 글 등록: register_dm_post(db, media_id=..., ...) → DB kv `ig_dm:posts` (7일 만료 · dealreel.py 와 공유).
  3) 폴링(poll_once) & 단일 댓글 처리(process_comment, 향후 웹훅 공용):
     - 내 계정 댓글 제외 · 7일 넘은 댓글 제외 · 중복(comment_id/작성자 해시) 제외
     - 악플·혐오·욕설·스팸 링크 거르개(is_toxic_comment) → 걸리면 DM·공개답글 모두 건너뜀
     - 요청 키워드 매칭('링크'·'link'·'ㄹㅋ'·'정보'·'구매' 등 · require_keyword=False 면 악플만 빼고 모두)
     - 비공개 답장(Private Reply) 1통: 6종 문구 돌려쓰기 · 첫 줄 '광고' 고지 필수 · 상품명+가격+링크(쿠팡 subId=insta_dm) ·
       팔로우 강제 조건 없음(끝에 부드러운 팔로우 한 줄만) · 품절 시 링크 없는 안내
     - 공개 답글(주인 12/10 예외 승인): DM 발송에 성공한 댓글에만 · 8종 문구 돌려쓰기 · 링크 절대 없음 · 수십 초 무작위 간격
  4) 개인정보 보호: 댓글 작성자 아이디·댓글 원문 저장 0 (중복 방지용 SHA-256 해시만 30일 보관).
  5) 안전 멈춤: 시간 실패율 > 20%(5건 이상 시도) · 스팸/제한 코드 · 토큰 오류 → `ig_dm:until` 기록 후 즉시 멈춤
     (자동 재로그인·무한 재시도 금지 · 권한 부족 시 ScopeState 에 missing 기록해 반복 호출 차단).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import random
import re
import urllib.parse
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.config import InstagramDmConfig
from dealbot.publisher.instagram import MAIN, InstagramError, InstagramPublisher, InstagramToken
from dealbot.publisher.scopes import IG_COMMENTS, IG_MESSAGES
from dealbot.utils.timeutil import from_iso, to_iso, utcnow

log = logging.getLogger(__name__)

# DB kv 키 (dealreel.py 와 동일)
IG_DM_POSTS_KEY = "ig_dm:posts"
KV_POSTS = IG_DM_POSTS_KEY
IG_DM_SENT_KEY = "ig_dm:sent"
IG_DM_UNTIL_KEY = "ig_dm:until"
IG_DM_LOG_KEY = "ig_dm:log"
IG_DM_STATS_KEY = "ig_dm:stats"
KV_DAILY_STATS = "ig_dm:daily_stats"

NAVER_DOMAINS: tuple[str, ...] = ("naver.com", "naver.me", "smartstore.naver.com", "brand.naver.com", "brandconnect.naver.com")
COUPANG_REF_HOSTS: tuple[str, ...] = ("link.coupang.com", "coupa.ng")
TOSS_REF_HOSTS: tuple[str, ...] = ("toss.im", "toss.shopping")
LINKPRICE_REF_HOSTS: tuple[str, ...] = ("click.linkprice.com", "lase.kr", "lpweb.kr", "ac.linkprice.com")

MAX_POSTS = 100
SENT_RETENTION_DAYS = 30
LOG_RETENTION_DAYS = 30
LOG_MAX_ITEMS = 500
COMMENT_MAX_AGE_DAYS = 7  # 메타 Private Reply 7일 제한

# 12/10 주인 결정: 쿠팡·토스·링크프라이스 허용, 네이버 제외
ALLOWED_DM_MALLS: tuple[str, ...] = ("coupang", "toss", "linkprice", "쿠팡", "토스", "링크프라이스")
DISALLOWED_DM_MALLS: tuple[str, ...] = ("naver", "네이버", "스마트스토어")

# 기본 요청 키워드 (대소문자 무시)
DEFAULT_TRIGGER_KEYWORDS: tuple[str, ...] = (
    "링크",
    "link",
    "ㄹㅋ",
    "좌표",
    "정보",
    "구매",
    "어디",
    "가격",
    "사고싶",
    "알려주",
    "알려줘",
    "부탁",
    "주세요",
    "주세여",
    "보내주",
    "디엠",
    "dm",
)

# 악플·혐오·욕설·사기 협박·스팸 광고 패턴 (공백/특수문자 제거본과 원문 둘 다 검사)
_TOXIC_PATTERNS: tuple[re.Pattern[str], ...] = (
    # 한국어 욕설·비하·초성 욕설
    re.compile(r"(씨발|시발|시팔|씨팔|씹새|씹년|개새끼|개세끼|개색|개년|개놈|병신|븅신|빙신|지랄|염병|미친놈|미친년|미친새끼|꺼져|닥쳐|뒤져|디져|죽어라|좆|존나|썅|쌍년|쌍놈|호로|느금마|니애미|엠창|걸레|창녀|한남|한녀|틀딱|급식충|맘충|개돼지)", re.I),
    re.compile(r"(?:^|[\s\W])(ㅅㅂ|ㅆㅂ|ㅂㅅ|ㅈㄹ|ㄱㅅㄲ|ㅁㅊ|ㄷㅊ|ㄲㅈ)(?:$|[\s\W])", re.I),
    # 혐오·비방·허위/사기 공격·신고 협박
    re.compile(r"(사기꾼|사기치네|개사기|사기네|주작이네|개주작|쓰레기같|역겹|구역질|극혐|혐오|신고했|신고함|신고할|신고각|고소할|차단했|차단함|팔이피플|광고충|홍보충|거지같)", re.I),
    # 스팸·불법 도박·성인·리딩방·투자 사기
    re.compile(r"(카지노|바카라|토토사이트|안전놀이터|먹튀|성인방송|출장안마|조건만남|리딩방|급등주|무료코인|선물리딩|원금보장|수익보장|고수익알바|텔레그램.{0,8}문의|카톡.{0,8}문의|프로필.{0,8}클릭)", re.I),
    # 영문 욕설·스팸
    re.compile(r"\b(fuck|fucking|shit|bitch|asshole|scam|scammer|fraud|fake\s+ad|spam|crypto\s+profit|dm\s+me\s+for\s+money)\b", re.I),
)
_URL_IN_TEXT_RE = re.compile(r"(https?://|www\.|[a-z0-9-]+\.(?:com|net|kr|co\.kr|me|ly|gg|io|xyz)/)", re.I)

# 첫 DM 문구 틀 6종 돌려 쓰기 (첫 줄 고지 원문 고정 · 링크만 단독 발송 금지 · 끝 줄 부드러운 팔로우)
DM_TEMPLATES: tuple[str, ...] = (
    "{disclosure}\n\n요청하신 상품 링크 보내드려요 👇\n• {title}\n• {price_line}\n👉 {link_url}\n\n※ 가격은 실시간으로 바뀔 수 있어요.\n더 빠른 특가 소식은 @oneul_hot_deal 팔로우로 받아보세요 :)",
    "{disclosure}\n\n댓글 남겨주셔서 감사해요! 확인하신 딜 링크예요 😊\n• {title}\n• {price_line}\n👉 {link_url}\n\n※ 재고·가격은 수시로 변동될 수 있어요.\n매일 올라오는 꿀딜은 @oneul_hot_deal 팔로우로 놓치지 마세요!",
    "{disclosure}\n\n찾으시던 특가 링크 바로 챙겨드렸어요 💌\n• {title}\n• {price_line}\n👉 {link_url}\n\n※ 판매처 사정에 따라 가격이 바뀔 수 있어요.\n오늘의 특가 알림은 @oneul_hot_deal 팔로우로 받아보세요 :)",
    "{disclosure}\n\n기다리신 구매 링크 여기 있어요 ✨\n• {title}\n• {price_line}\n👉 {link_url}\n\n※ 실시간 가격 변동이 있을 수 있어요.\n놓치기 아까운 핫딜은 @oneul_hot_deal 팔로우해 두시면 편해요!",
    "{disclosure}\n\n방금 보신 핫딜 링크 전달드려요 🙌\n• {title}\n• {price_line}\n👉 {link_url}\n\n※ 품절 시 가격이 오를 수 있으니 먼저 확인해 보세요.\n실속 특가 정보는 @oneul_hot_deal 팔로우로 이어서 받아보세요 :)",
    "{disclosure}\n\n요청하신 딜 정보와 링크 함께 보내드려요 🛍️\n• {title}\n• {price_line}\n👉 {link_url}\n\n※ 가격은 실시간 기준으로 달라질 수 있어요.\n매일 엄선된 딜은 @oneul_hot_deal 팔로우로 확인해 보세요!",
)

# 공개 자동 답글 8종 돌려 쓰기 (주인 12/10 예외 승인 · 링크 절대 없음 · DM 성공 댓글에만)
PUBLIC_REPLY_TEMPLATES: tuple[str, ...] = (
    "DM으로 링크 보내드렸어요! 메시지 요청함도 한 번 확인해 주세요 😊",
    "요청하신 링크 DM으로 쏙 보내드렸습니다 💌",
    "방금 DM 보내드렸어요! 안 보이시면 메시지 요청함 확인 부탁드려요 🙌",
    "댓글 감사해요! 구매 링크 DM으로 전달드렸어요 ✨",
    "DM 발송 완료했어요! 혹시 안 보이면 요청함 쪽 확인해 주세요 :)",
    "요청하신 상품 링크 방금 DM으로 보내드렸어요 🛍️",
    "DM 확인해 주세요! 링크 바로 챙겨드렸습니다 😊",
    "방금 DM으로 보내드렸어요! 좋은 가격에 득템하세요 💌",
)

# 메타 오류 코드 분류
_SPAM_LIMIT_CODES = frozenset({4, 17, 32, 341, 368, 613})
_AUTH_ERROR_CODES = frozenset({102, 190})
_PERM_ERROR_CODES = frozenset({10, 200, 230})


def _hash_id(value: str) -> str:
    """개인정보 보호: 댓글 ID·작성자 ID 는 원문 대신 짧은 SHA-256 해시만 저장."""
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()[:16]


def is_allowed_dm_mall(mall_or_shop: str) -> bool:
    """12/10 주인 결정: 쿠팡·토스·링크프라이스 허용, 네이버 제외."""
    low = str(mall_or_shop or "").strip().lower()
    if not low:
        return True
    if any(bad in low for bad in DISALLOWED_DM_MALLS):
        return False
    return any(ok in low for ok in ALLOWED_DM_MALLS)


def is_toxic_comment(text: str) -> bool:
    """악플·혐오·욕설·사기 비방·스팸 광고 링크 거르개."""
    raw = str(text or "").strip()
    if not raw:
        return False
    # 외부 URL/스팸 도메인 댓글 차단
    if _URL_IN_TEXT_RE.search(raw):
        return True
    # 원문 검사 + 공백/특수문자 제거본 검사 ('시 발', '사.기.꾼' 우회 차단)
    compact = re.sub(r"[\s._\-*!?~]+", "", raw)
    for pat in _TOXIC_PATTERNS:
        if pat.search(raw) or pat.search(compact):
            return True
    return False


def matches_dm_trigger(text: str, *, keyword: str = "링크", require_keyword: bool = True) -> bool:
    """댓글이 DM 발송 대상인지 판정 (악플·혐오는 무조건 False)."""
    raw = str(text or "").strip()
    if not raw or is_toxic_comment(raw):
        return False
    kw = str(keyword or "").strip()
    if (not require_keyword) or kw == "*":
        return True
    low = raw.lower()
    compact = re.sub(r"\s+", "", low)
    kws = list(DEFAULT_TRIGGER_KEYWORDS)
    if kw and kw.lower() not in kws:
        kws.insert(0, kw.lower())
    return any(k in low or k in compact for k in kws)


def append_insta_dm_subid(url: str, sub_id: str = "insta_dm") -> str:
    """쿠팡 파트너스 링크에 subId=insta_dm 이 없으면 안전하게 추가 (다른 몰 링크는 그대로)."""
    u = str(url or "").strip()
    if not u or not sub_id:
        return u
    try:
        parsed = urllib.parse.urlparse(u)
        host = (parsed.hostname or "").lower()
        if not any(h in host for h in ("coupang.com", "link.coupang.com")):
            return u
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        if any(k.lower() == "subid" for k in qs):
            return u
        sep = "&" if parsed.query else ""
        new_query = f"{parsed.query}{sep}subId={urllib.parse.quote(sub_id)}"
        return urllib.parse.urlunparse(parsed._replace(query=new_query))
    except Exception:  # noqa: BLE001
        return u


def _format_price_line(post: dict[str, Any]) -> str:
    price = int(post.get("price") or 0)
    reg = int(post.get("regular_price") or 0)
    mall = str(post.get("mall") or "").strip()
    mall_tag = f" ({mall})" if mall else ""
    if price > 0 and reg > price:
        pct = int(round((1.0 - price / float(reg)) * 100.0))
        return f"평소가 {reg:,}원 → 지금 {price:,}원 (-{pct}%){mall_tag}"
    if price > 0:
        return f"지금가 {price:,}원{mall_tag}"
    return f"특가 진행 중{mall_tag}"


def _check_label(iso: Any, tz_name: str = "Asia/Seoul") -> str:
    """'12월 24일 14시' — 못 읽으면 빈 글."""
    dt = from_iso(str(iso or "").strip()) if iso else None
    if dt is None:
        return ""
    try:
        dt = dt.astimezone(ZoneInfo(tz_name))
    except Exception:  # noqa: BLE001
        dt = dt.astimezone(ZoneInfo("Asia/Seoul"))
    return f"{dt.month}월 {dt.day}일 {dt.hour}시"


def post_items(post: dict[str, Any]) -> list[dict[str, Any]]:
    """리스트 릴스(상품 3개)의 상품 목록 — 한 상품 릴스면 빈 목록."""
    return [it for it in (post.get("items") or []) if isinstance(it, dict) and str(it.get("link_url") or "").strip()]


def _short_title(title: Any, max_chars: int) -> str:
    """상품명을 낱말 사이에서 줄인다 (잘렸으면 '…') — 낱말 중간에서 잘린 숫자가 뒤 가격과 붙어 읽히지 않게."""
    t = " ".join(str(title or "").split())
    if len(t) <= max_chars:
        return t
    cut = t[:max_chars]
    if t[max_chars] != " " and " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,·-/") + "…"


def build_reel_dm_text(
    post: dict[str, Any], *, sub_id: str = "insta_dm", tz_name: str = "Asia/Seoul", sold_out_items: Any = (),
) -> str:
    """12/24 릴스 DM — 첫 문장: '광고 · 제휴 링크예요. ○월 ○일 ○시 확인가 ○원입니다. 가격·재고는 변동될 수 있어요.'
    리스트 릴스는 상품 3개 링크를 한 통에. 30일 평균가 말은 30일 가격 기록이 있을 때만(basis_ok). 끝 줄에 몰 고지 원문.
    sold_out_items(리스트의 몇 번째 상품이 품절인지 · 0부터): 품절 상품은 링크 없이 '품절'로 적고 남은 링크만 보낸다."""
    checked = _check_label(post.get("price_checked_at"), tz_name)
    items = post_items(post)
    when = f"{checked} " if checked else ""
    if items:
        sold = {int(i) for i in (sold_out_items or ()) if isinstance(i, int) and 0 <= int(i) < len(items)}
        left = len(items) - len(sold)
        head = f"광고 · 제휴 링크예요. {when}확인가 기준 {left}가지입니다. 가격·재고는 변동될 수 있어요."
        body = []
        for i, it in enumerate(items):
            name = _short_title(it.get("title"), 32)
            if i in sold:   # 품절 상품은 링크를 보내지 않는다 (번호는 영상 속 순서 그대로)
                body.append(f"{i + 1}. {name} — 품절이라 링크를 뺐어요")
                continue
            link = append_insta_dm_subid(str(it.get("link_url") or "").strip(), sub_id=sub_id)
            body.append(f"{i + 1}. {name} — {int(it.get('price') or 0):,}원\n👉 {link}")
        mid = "\n".join(body)
    else:
        price = int(post.get("price") or 0)
        reg = int(post.get("regular_price") or 0)
        head = f"광고 · 제휴 링크예요. {when}확인가 {price:,}원입니다. 가격·재고는 변동될 수 있어요."
        link = append_insta_dm_subid(str(post.get("link_url") or "").strip(), sub_id=sub_id)
        mid = f"• {str(post.get('title') or '').strip()[:90]}"
        if post.get("basis_ok") and reg > price > 0:
            mid += f"\n• 최근 30일 평균가 {reg:,}원보다 {reg - price:,}원 낮아요"
        mid += f"\n👉 {link}"
    disc = str(post.get("disclosure") or "").strip()
    tail = f"\n\n{disc}" if disc else ""
    return f"{head}\n\n{mid}{tail}"


def build_dm_text(
    post: dict[str, Any],
    *,
    template_idx: int = 0,
    sold_out: bool = False,
    sub_id: str = "insta_dm",
    sold_out_items: Any = (),
) -> str:
    """첫 DM 문구 생성 (첫 줄 광고 고지 필수 · 6종 돌려 쓰기 · 품절 시 링크 없음 · 팔로우 강제 없음).
    가격 확인 시각이 적힌 게시물(12/24 형식 릴스)은 build_reel_dm_text 한 가지 틀.
    리스트 릴스: sold_out_items(품절인 상품 순번)만 빼고 남은 링크를 보낸다 — 모두 품절이면 품절 안내."""
    items = post_items(post)
    sold_idx = {int(i) for i in (sold_out_items or ()) if isinstance(i, int) and 0 <= int(i) < len(items)}
    if items and len(sold_idx) >= len(items):
        sold_out = True
    if post.get("price_checked_at") and not sold_out and (str(post.get("link_url") or "").strip() or items):
        return build_reel_dm_text(post, sub_id=sub_id, sold_out_items=sold_idx)
    disc = str(post.get("disclosure") or "").strip()
    mall = str(post.get("mall") or "제휴").strip()
    if not disc:
        disc = f"광고 · {mall} 링크를 통해 구매 시 소정의 수수료를 제공받을 수 있습니다"
    elif "광고" not in disc:
        disc = f"광고 · {disc}"

    title = str(post.get("title") or "요청하신 특가 상품").strip()[:90]
    link_url = append_insta_dm_subid(str(post.get("link_url") or "").strip(), sub_id=sub_id)

    if sold_out and items:   # 리스트 릴스 — 상품이 모두 품절
        return (
            f"{disc}\n\n"
            f"요청하신 {len(items)}가지 딜은 아쉽게도 모두 품절되었거나 링크가 마감됐어요 😢\n"
            "오늘 올라온 다른 특가는 @oneul_hot_deal 프로필 링크에서 확인해 보세요!"
        )
    if sold_out or not link_url:
        return (
            f"{disc}\n\n"
            f"요청하신 [{title}] 딜은 아쉽게도 품절되었거나 링크가 마감됐어요 😢\n"
            "오늘 올라온 다른 특가는 @oneul_hot_deal 프로필 링크에서 확인해 보세요!"
        )

    tpl = DM_TEMPLATES[int(template_idx) % len(DM_TEMPLATES)]
    return tpl.format(
        disclosure=disc,
        title=title,
        price_line=_format_price_line(post),
        link_url=link_url,
    )


def build_public_reply_text(*, template_idx: int = 0) -> str:
    """공개 답글 문구 선택 (8종 돌려 쓰기 · 링크 절대 포함 안 됨)."""
    msg = PUBLIC_REPLY_TEMPLATES[int(template_idx) % len(PUBLIC_REPLY_TEMPLATES)]
    if _URL_IN_TEXT_RE.search(msg):
        raise ValueError("공개 답글에 링크를 넣을 수 없습니다")
    return msg


# ------------------------------------------------------------ DB kv 저장소 헬퍼
def _load_json_kv(db: Any, key: str, default: Any) -> Any:
    try:
        raw = db.kv_get(key)
        if not raw:
            return default
        val = json.loads(raw)
        return val if type(val) is type(default) else default
    except Exception:  # noqa: BLE001
        return default


def _save_json_kv(db: Any, key: str, value: Any) -> None:
    db.kv_set(key, json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def _host_matches(host: str, domain: str) -> bool:
    h = (host or "").lower().rstrip(".")
    d = (domain or "").lower().rstrip(".")
    return h == d or h.endswith("." + d)


def check_owner_referral(
    link_url: str | None,
    *,
    shop: str = "",
    mall: str = "",
    coupang_sub_id: str | None = None,
    linkprice_aid: str | None = None,
    topic_kind: str = "hotdeal",
) -> tuple[bool, str]:
    """주인 레퍼럴(쿠팡 파트너스·토스 쉐어·링크프라이스, 네이버 제외) 엄격 검증 (12/10 주인 결정)."""
    u = str(link_url or "").strip()
    shop_low = str(shop or "").strip().lower()
    mall_low = str(mall or "").strip().lower()

    if shop_low == "naver" or "네이버" in mall_low:
        return False, "네이버 상품은 릴스·DM 대상에서 제외돼요"
    if not u:
        return False, "주인 레퍼럴 링크(쿠팡 파트너스·토스 쉐어·링크프라이스)가 없어 진행할 수 없어요"

    parsed = urllib.parse.urlparse(u)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        return False, "레퍼럴 링크는 https:// 주소여야 해요"

    host = (parsed.hostname or "").lower().rstrip(".")
    for nd in NAVER_DOMAINS:
        if _host_matches(host, nd):
            return False, "네이버 링크는 릴스·DM 대상에서 제외돼요"

    if topic_kind == "own_app" and host in ("apps.apple.com", "play.google.com"):
        return True, "own_app"

    qs = urllib.parse.parse_qs(parsed.query)

    if any(_host_matches(host, d) for d in COUPANG_REF_HOSTS):
        if host == "coupa.ng":
            return (True, "coupang") if len(parsed.path.strip("/")) >= 3 else (False, "쿠팡 파트너스 단축 링크 형식이 올바르지 않아요")
        has_partner_param = any(k in qs for k in ("lptag", "pageKey", "itemId", "subid", "traceid")) or "/a/" in parsed.path or "/re/" in parsed.path
        if not has_partner_param:
            return False, "쿠팡 파트너스 레퍼럴 식별자가 없는 링크예요"
        sub = (coupang_sub_id if coupang_sub_id is not None else os.environ.get("COUPANG_SUB_ID") or "").strip()
        if sub and "subid" in qs and sub not in qs.get("subid", []):
            return False, "주인 쿠팡 파트너스 subId 와 다른 링크예요"
        return True, "coupang"

    if any(_host_matches(host, d) for d in TOSS_REF_HOSTS):
        path = parsed.path or ""
        # 12/29: 수익이 잡히는 건 쉐어링크 /_m/ (toss.im·toss.shopping 둘 다) — toss.shopping/t/ 는 그냥 상품 주소라 수익 추적이 없어 막음
        if path.startswith("/_m/") and len(path) > len("/_m/"):
            return True, "toss"
        return False, "토스 쉐어링크(toss.im/_m/ 또는 toss.shopping/_m/)가 아니라서 막았어요 — /t/ 상품 주소는 수익이 안 잡혀요"

    if any(_host_matches(host, d) for d in LINKPRICE_REF_HOSTS):
        aid = (linkprice_aid if linkprice_aid is not None else os.environ.get("LINKPRICE_AFFILIATE_ID") or "").strip()
        if "a_id" in qs:
            got_aid = (qs["a_id"][0] or "").strip()
            if not got_aid:
                return False, "링크프라이스 제휴 ID(a_id)가 비어 있어요"
            if aid and got_aid != aid:
                return False, "주인 링크프라이스 ID 와 다른 링크예요"
            return True, "linkprice"
        if host in ("lase.kr", "lpweb.kr") and len(parsed.path.strip("/")) >= 3:
            return True, "linkprice"
        return False, "링크프라이스 제휴 ID(a_id)가 없는 링크예요"

    return False, "주인 레퍼럴(쿠팡 파트너스·토스 쉐어·링크프라이스) 링크만 허용돼요"


def register_dm_post(
    db: Any,
    *,
    media_id: str,
    title: str = "",
    price: int = 0,
    regular_price: int = 0,
    mall: str = "",
    shop: str = "",
    disclosure: str = "",
    link_id: str = "",
    link_url: str = "",
    keyword: str = "링크",
    reel_id: str = "",
    deal_id: str = "",
    topic_kind: str = "hotdeal",
    price_checked_at: str = "",
    basis_ok: bool = False,
    items: list[dict[str, Any]] | None = None,
    enabled: bool = True,
    enabled_at: str | None = None,
    expires_at: str | None = None,
    expire_days: int = COMMENT_MAX_AGE_DAYS,
    **extra: Any,
) -> dict[str, Any]:
    """댓글→DM 자동 대상 게시물 등록 (3차 레퍼럴 게이트: 주인 레퍼럴 없으면 ValueError 로 차단)."""
    mid = str(media_id or "").strip()
    if not mid:
        raise ValueError("media_id 가 비어 있습니다")
    ok_ref, ref_info = check_owner_referral(link_url, shop=shop, mall=mall, topic_kind=topic_kind)
    if not ok_ref:
        raise ValueError(f"DM 등록 차단: {ref_info}")
    # 리스트 릴스: 상품마다 주인 레퍼럴 확인 — 하나라도 없으면 등록 안 함
    clean_items: list[dict[str, Any]] = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        ok_it, info_it = check_owner_referral(
            it.get("link_url"), shop=str(it.get("shop") or ""), mall=str(it.get("mall") or ""), topic_kind=topic_kind
        )
        if not ok_it:
            raise ValueError(f"DM 등록 차단: {info_it}")
        clean_items.append({
            "title": " ".join(str(it.get("title") or "").split())[:100],
            "price": int(it.get("price") or 0),
            "mall": str(it.get("mall") or "").strip()[:30],
            "shop": str(it.get("shop") or "").strip()[:30],
            "link_url": str(it.get("link_url") or "").strip()[:500],
        })
    now = utcnow()
    en_at = str(enabled_at or to_iso(now))
    ex_at = str(expires_at or to_iso(now + timedelta(days=max(1, int(expire_days)))))
    entry: dict[str, Any] = {
        "media_id": mid,
        "reel_id": str(reel_id or ""),
        "deal_id": str(deal_id or ""),
        "title": " ".join(str(title or "").split())[:100],
        "price": int(price or 0),
        "regular_price": int(regular_price or 0),
        "mall": str(mall or "").strip()[:30],
        "shop": str(shop or "").strip()[:30],
        "topic_kind": str(topic_kind or "hotdeal"),
        "referral_provider": ref_info,
        "disclosure": str(disclosure or "").strip()[:160],
        "link_id": str(link_id or "").strip()[:80],
        "link_url": str(link_url or "").strip()[:500],
        "keyword": str(keyword or "링크").strip()[:30] or "링크",
        "enabled": bool(enabled),
        "enabled_at": en_at,
        "expires_at": ex_at,
    }
    if price_checked_at:   # 12/24 형식 릴스 — DM 첫 문장에 확인 시각·가격
        entry["price_checked_at"] = str(price_checked_at)[:40]
        entry["basis_ok"] = bool(basis_ok)
    if clean_items:
        entry["items"] = clean_items
    posts = _load_json_kv(db, IG_DM_POSTS_KEY, {})
    posts[mid] = entry
    if len(posts) > MAX_POSTS:
        oldest = sorted(posts.items(), key=lambda kv: str((kv[1] or {}).get("enabled_at") or ""))[:-MAX_POSTS]
        for k, _ in oldest:
            posts.pop(k, None)
    _save_json_kv(db, IG_DM_POSTS_KEY, posts)
    return entry


enable_post = register_dm_post


def get_dm_post(db: Any, media_id: str) -> dict[str, Any] | None:
    posts = _load_json_kv(db, IG_DM_POSTS_KEY, {})
    hit = posts.get(str(media_id or "").strip())
    return hit if isinstance(hit, dict) else None


def _day_key(tz_name: str = "Asia/Seoul", now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).astimezone(ZoneInfo(tz_name)).strftime("%Y-%m-%d")


def record_dm_sent(db: Any, count: int = 1, *, tz_name: str = "Asia/Seoul", now: datetime | None = None) -> dict[str, int]:
    day = _day_key(tz_name, now)
    stats = _load_json_kv(db, KV_DAILY_STATS, {})
    cur = dict(stats.get(day) or {"dm_sent": 0, "clicks": 0})
    cur["dm_sent"] = int(cur.get("dm_sent") or 0) + max(0, int(count))
    stats[day] = cur
    if len(stats) > 35:
        stats = {k: stats[k] for k in sorted(stats.keys())[-35:]}
    _save_json_kv(db, KV_DAILY_STATS, stats)
    return cur


def record_link_click(db: Any, count: int = 1, *, tz_name: str = "Asia/Seoul", now: datetime | None = None) -> dict[str, int]:
    day = _day_key(tz_name, now)
    stats = _load_json_kv(db, KV_DAILY_STATS, {})
    cur = dict(stats.get(day) or {"dm_sent": 0, "clicks": 0})
    cur["clicks"] = int(cur.get("clicks") or 0) + max(0, int(count))
    stats[day] = cur
    if len(stats) > 35:
        stats = {k: stats[k] for k in sorted(stats.keys())[-35:]}
    _save_json_kv(db, KV_DAILY_STATS, stats)
    return cur


def daily_dm_stats(db: Any, *, tz_name: str = "Asia/Seoul", now: datetime | None = None) -> dict[str, int]:
    """오늘 DM 발송 수(InstagramDmWorker 실로그 + 수동/후크 집계) 및 링크 클릭 수."""
    tz = ZoneInfo(tz_name)
    day = _day_key(tz_name, now)
    cur = _load_json_kv(db, KV_DAILY_STATS, {}).get(day) or {}
    # InstagramDmWorker 실전 로그(ig_dm:log)에서 오늘 sent 건수도 합산
    logs = _load_json_kv(db, IG_DM_LOG_KEY, [])
    log_sent = 0
    if isinstance(logs, list):
        for entry in logs:
            if not isinstance(entry, dict) or entry.get("result") != "sent":
                continue
            dt = from_iso(entry.get("at"))
            if dt is not None and dt.astimezone(tz).strftime("%Y-%m-%d") == day:
                log_sent += 1
    return {
        "dm_sent": max(log_sent, int(cur.get("dm_sent") or 0)),
        "clicks": int(cur.get("clicks") or 0),
    }


def disable_dm_post(db: Any, media_id: str) -> bool:
    posts = _load_json_kv(db, IG_DM_POSTS_KEY, {})
    mid = str(media_id or "").strip()
    if mid not in posts:
        return False
    posts[mid]["enabled"] = False
    _save_json_kv(db, IG_DM_POSTS_KEY, posts)
    return True


def list_dm_posts(db: Any, *, active_only: bool = True, now: datetime | None = None) -> list[dict[str, Any]]:
    cur = now or utcnow()
    posts = _load_json_kv(db, IG_DM_POSTS_KEY, {})
    out: list[dict[str, Any]] = []
    for mid, item in posts.items():
        if not isinstance(item, dict):
            continue
        item.setdefault("media_id", str(mid))
        if active_only:
            if not item.get("enabled", True):
                continue
            exp = from_iso(item.get("expires_at"))
            if exp is not None and exp <= cur:
                continue
        out.append(item)
    out.sort(key=lambda x: str(x.get("enabled_at") or ""), reverse=True)
    return out


def prune_expired_posts(db: Any, *, now: datetime | None = None) -> int:
    cur = now or utcnow()
    posts = _load_json_kv(db, IG_DM_POSTS_KEY, {})
    removed = 0
    for mid in list(posts):
        item = posts.get(mid)
        if not isinstance(item, dict):
            posts.pop(mid, None)
            removed += 1
            continue
        exp = from_iso(item.get("expires_at"))
        if exp is not None and exp + timedelta(days=3) <= cur:
            posts.pop(mid, None)
            removed += 1
    if removed:
        _save_json_kv(db, IG_DM_POSTS_KEY, posts)
    return removed


def _classify_error(exc: Exception) -> str:
    """InstagramError 분류: 'permission' | 'auth' | 'spam_limit' | 'other'."""
    if not isinstance(exc, InstagramError):
        return "other"
    msg = str(exc).lower()
    if exc.code in _AUTH_ERROR_CODES or "oauth" in msg or "expired" in msg or "invalid access token" in msg:
        return "auth"
    if exc.code in _PERM_ERROR_CODES or "permission" in msg or "capability" in msg or "not authorized" in msg:
        return "permission"
    if exc.code in _SPAM_LIMIT_CODES or any(w in msg for w in ("action blocked", "spam", "temporarily blocked", "rate limit", "too many")):
        return "spam_limit"
    return "other"


_SECRET_STRIP_RE = re.compile(r"(?:Bearer\s+\S+|access_token=\S+|EA[A-Za-z0-9]{16,})", re.IGNORECASE)


def _sanitize_pause_reason(raw: Any) -> str:
    txt = re.sub(r"\s+", " ", str(raw or "")).strip()
    txt = _SECRET_STRIP_RE.sub("[redacted]", txt)
    return txt[:160]


def read_pause_status(
    db: Any,
    *,
    tz_name: str = "Asia/Seoul",
    now: datetime | None = None,
) -> dict[str, Any]:
    """ig_dm:until kv 를 읽어 딜 탭 표시용 1줄 상태(멈춤 여부·해제 시각 KST·사유)를 반환한다."""
    cur = now or utcnow()
    raw = db.kv_get(IG_DM_UNTIL_KEY) if db is not None else None
    if not raw:
        return {"paused": False, "until": "", "until_kst": "", "reason": "", "line": "댓글→DM 정상 작동 중"}
    try:
        doc = json.loads(raw) if str(raw).startswith("{") else {"until": str(raw), "reason": ""}
    except ValueError:
        doc = {"until": str(raw), "reason": ""}
    if not isinstance(doc, dict):
        doc = {"until": str(raw), "reason": ""}
    until = from_iso(doc.get("until"))
    if until is None or until <= cur:
        return {"paused": False, "until": "", "until_kst": "", "reason": "", "line": "댓글→DM 정상 작동 중"}
    reason = _sanitize_pause_reason(doc.get("reason"))
    until_iso = to_iso(until)
    until_kst = until.astimezone(ZoneInfo(tz_name)).strftime("%m/%d %H:%M KST")
    reason_part = f" · {reason}" if reason else ""
    return {
        "paused": True,
        "until": until_iso,
        "until_kst": until_kst,
        "reason": reason,
        "line": f"댓글→DM 멈춤 중 ({until_kst}까지{reason_part})",
    }


class InstagramDmWorker:
    """@oneul_hot_deal 공식 API 댓글 폴링 · 비공개 답장(DM) · 악플 거르개 · 공개 답글 워커."""

    def __init__(
        self,
        publisher: InstagramPublisher,
        db: Any,
        *,
        config: InstagramDmConfig | None = None,
        notifier: Any = None,
        sleep_fn: Callable[[float], Awaitable[None]] | None = None,
        rng: random.Random | None = None,
        soldout_check_fn: Callable[[dict[str, Any]], Awaitable[bool] | bool] | None = None,
    ) -> None:
        self.publisher = publisher
        self.db = db
        self.cfg = config or InstagramDmConfig()
        self.notifier = notifier
        self._sleep = sleep_fn or asyncio.sleep
        self._rng = rng or random.Random()
        self._soldout_check = soldout_check_fn
        self._last_poll_mono: float = 0.0

    # ------------------------------------------------------------ 멈춤 상태(ig_dm:until)
    def pause_info(self, *, now: datetime | None = None) -> dict[str, Any] | None:
        cur = now or utcnow()
        raw = self.db.kv_get(IG_DM_UNTIL_KEY)
        if not raw:
            return None
        try:
            doc = json.loads(raw) if raw.startswith("{") else {"until": raw, "reason": ""}
        except ValueError:
            doc = {"until": raw, "reason": ""}
        until = from_iso(doc.get("until"))
        if until is None or until <= cur:
            return None
        return {"until": to_iso(until), "reason": str(doc.get("reason") or "")}

    def is_paused(self, *, now: datetime | None = None) -> bool:
        return self.pause_info(now=now) is not None

    def pause_for(self, hours: float, reason: str, *, now: datetime | None = None) -> dict[str, Any]:
        cur = now or utcnow()
        until = cur + timedelta(hours=max(0.5, float(hours)))
        doc = {"until": to_iso(until), "reason": str(reason)[:160], "at": to_iso(cur)}
        _save_json_kv(self.db, IG_DM_UNTIL_KEY, doc)
        log.warning("ig_dm paused until %s: %s", doc["until"], doc["reason"])
        try:
            self.db.log_event("WARNING", "ig_dm", f"댓글→DM 자동 멈춤 ({doc['reason']})")
        except Exception:  # noqa: BLE001
            pass
        if self.notifier is not None:
            owner_line = getattr(self.notifier, "owner_line", None)
            if callable(owner_line):
                try:
                    owner_line({
                        "kind": "ig_dm_paused",
                        "key": f"ig_dm_pause:{cur.strftime('%Y%m%d')}",
                        "urgent": True,
                        "text": f"인스타 댓글→DM 자동 멈춤: {doc['reason']}",
                        "short": "인스타 댓글→DM 멈춤",
                        "ttl_h": 24,
                    })
                except Exception:  # noqa: BLE001
                    pass
        return doc

    def clear_pause(self) -> None:
        self.db.kv_set(IG_DM_UNTIL_KEY, "")

    # ------------------------------------------------------------ 중복·기록(개인정보 0)
    def _load_sent(self, *, now: datetime) -> dict[str, str]:
        sent = _load_json_kv(self.db, IG_DM_SENT_KEY, {})
        cutoff = now - timedelta(days=SENT_RETENTION_DAYS)
        cleaned: dict[str, str] = {}
        for k, ts in sent.items():
            dt = from_iso(ts)
            if dt is None or dt >= cutoff:
                cleaned[str(k)] = str(ts)
        return cleaned

    def _save_sent(self, sent: dict[str, str]) -> None:
        if len(sent) > 5000:
            items = sorted(sent.items(), key=lambda kv: kv[1])[-5000:]
            sent = dict(items)
        _save_json_kv(self.db, IG_DM_SENT_KEY, sent)

    def _append_log(self, entry: dict[str, Any], *, now: datetime) -> list[dict[str, Any]]:
        logs = _load_json_kv(self.db, IG_DM_LOG_KEY, [])
        cutoff = now - timedelta(days=LOG_RETENTION_DAYS)
        kept = [x for x in logs if isinstance(x, dict) and (from_iso(x.get("at")) or now) >= cutoff]
        kept.append(entry)
        kept = kept[-LOG_MAX_ITEMS:]
        _save_json_kv(self.db, IG_DM_LOG_KEY, kept)
        return kept

    def _hourly_failure_rate(self, logs: list[dict[str, Any]], *, now: datetime) -> tuple[int, int, float]:
        since = now - timedelta(hours=1)
        attempts = [
            x for x in logs
            if (from_iso(x.get("at")) or now) >= since and x.get("result") in ("sent", "failed")
        ]
        total = len(attempts)
        fails = sum(1 for x in attempts if x.get("result") == "failed")
        rate = (fails / float(total)) if total else 0.0
        return total, fails, rate

    def _today_sent_count(self, logs: list[dict[str, Any]], *, now: datetime) -> int:
        day = now.strftime("%Y-%m-%d")
        return sum(1 for x in logs if str(x.get("at") or "").startswith(day) and x.get("result") == "sent")

    async def _is_sold_out(self, target: dict[str, Any]) -> bool:
        """품절 확인 훅 한 번 — 훅이 없거나 오류면 품절 아님으로 본다 (모르면 링크를 보냄)."""
        if self._soldout_check is None:
            return False
        try:
            chk = self._soldout_check(target)
            return bool(await chk if asyncio.iscoroutine(chk) else chk)
        except Exception:  # noqa: BLE001
            return False

    def _is_own_comment(self, comment: dict[str, Any], token: InstagramToken) -> bool:
        frm = comment.get("from") if isinstance(comment.get("from"), dict) else {}
        uid = str(frm.get("id") or "")
        uname = str(comment.get("username") or frm.get("username") or "").lstrip("@").lower()
        my_uname = str(self.publisher.username or "oneul_hot_deal").lstrip("@").lower()
        if uid and token.user_id and uid == str(token.user_id):
            return True
        if uname and my_uname and uname == my_uname:
            return True
        return False

    def _commenter_dedup_key(self, media_id: str, comment: dict[str, Any]) -> str:
        frm = comment.get("from") if isinstance(comment.get("from"), dict) else {}
        who = str(frm.get("id") or comment.get("username") or frm.get("username") or "")
        if not who:
            return ""
        return f"u:{_hash_id(f'{media_id}:{who}')}"

    # ------------------------------------------------------------ 단일 댓글 처리 (폴링·웹훅 공용)
    async def process_comment(
        self,
        post: dict[str, Any],
        comment: dict[str, Any],
        token: InstagramToken,
        *,
        now: datetime | None = None,
        sent_map: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """댓글 1건 평가 → 비공개 답장(DM) 1통 → 성공 시 링크 없는 공개 답글."""
        cur = now or utcnow()
        media_id = str(post.get("media_id") or "")
        cid = str(comment.get("id") or "").strip()
        text = str(comment.get("text") or "").strip()

        if not cid or not media_id:
            return {"action": "skip", "reason": "bad_comment"}
        if self._is_own_comment(comment, token):
            return {"action": "skip", "reason": "own_comment"}
        # 7일 지난 댓글 제외 (메타 Private Reply 기한)
        c_ts = from_iso(comment.get("timestamp"))
        if c_ts is not None and (cur - c_ts) > timedelta(days=COMMENT_MAX_AGE_DAYS):
            return {"action": "skip", "reason": "expired_comment"}

        # 3차 레퍼럴 게이트: 주인 레퍼럴(쿠팡 파트너스·토스 쉐어·링크프라이스)이 없으면 DM 발송 금지
        ok_ref, _ref_reason = check_owner_referral(
            post.get("link_url"),
            shop=str(post.get("shop") or ""),
            mall=str(post.get("mall") or ""),
            topic_kind=str(post.get("topic_kind") or "hotdeal"),
        )
        if not ok_ref:
            return {"action": "skip", "reason": "no_referral"}
        for it in post_items(post):   # 리스트 릴스: 세 링크 모두 주인 레퍼럴이어야 보냄
            ok_it, _r = check_owner_referral(
                it.get("link_url"), shop=str(it.get("shop") or ""), mall=str(it.get("mall") or ""),
                topic_kind=str(post.get("topic_kind") or "hotdeal"),
            )
            if not ok_it:
                return {"action": "skip", "reason": "no_referral"}

        # 악플·혐오·스팸 거르개 (DM·공개답글 모두 차단)
        if is_toxic_comment(text):
            return {"action": "skip", "reason": "toxic"}

        if not matches_dm_trigger(
            text,
            keyword=str(post.get("keyword") or "링크"),
            require_keyword=bool(self.cfg.require_keyword),
        ):
            return {"action": "skip", "reason": "no_keyword"}

        sent = sent_map if sent_map is not None else self._load_sent(now=cur)
        c_key = f"c:{_hash_id(cid)}"
        u_key = self._commenter_dedup_key(media_id, comment)
        if c_key in sent or (u_key and u_key in sent):
            return {"action": "skip", "reason": "duplicate"}

        # 품절 체크 (선택적 훅) — 리스트 릴스는 링크마다 따로 본다 (12/24 검수: 첫 상품만 보면 첫 상품이 품절일 때
        # 남은 두 링크까지 안 나갔음). 품절 아닌 링크만 보내고, 모두 품절일 때만 품절 안내.
        sold_out = False
        sold_items: list[int] = []
        list_items = post_items(post)
        if self._soldout_check is not None and list_items:
            for idx, it in enumerate(list_items):
                probe = {**it, "topic_kind": post.get("topic_kind"), "media_id": media_id, "item_index": idx, "list_item": True}
                if await self._is_sold_out(probe):
                    sold_items.append(idx)
            sold_out = len(sold_items) == len(list_items)
        elif self._soldout_check is not None:
            sold_out = await self._is_sold_out(post)

        tpl_idx = self._rng.randrange(len(DM_TEMPLATES))
        dm_text = build_dm_text(post, template_idx=tpl_idx, sold_out=sold_out, sub_id=self.cfg.sub_id, sold_out_items=sold_items)

        # DM 발송 간 짧은 무작위 간격
        if self.cfg.dm_delay_max_sec > 0:
            delay = self._rng.uniform(
                min(self.cfg.dm_delay_min_sec, self.cfg.dm_delay_max_sec),
                max(self.cfg.dm_delay_min_sec, self.cfg.dm_delay_max_sec),
            )
            if delay > 0:
                await self._sleep(delay)

        # 1) 비공개 답장(Private Reply) 공식 API 호출
        try:
            await self.publisher.client.send_private_reply(token, cid, dm_text)
            self.publisher.scopes.mark(IG_MESSAGES, True)
        except Exception as exc:  # noqa: BLE001
            kind = _classify_error(exc)
            code = getattr(exc, "code", None)
            logs = self._append_log(
                {"at": to_iso(cur), "media_id": media_id, "deal_id": post.get("deal_id") or "", "result": "failed", "err": kind, "code": code},
                now=cur,
            )
            if kind == "permission":
                self.publisher.scopes.mark(IG_MESSAGES, False)
                self.pause_for(24.0, "메시지 권한(instagram_business_manage_messages) 필요", now=cur)
            elif kind == "auth":
                self.pause_for(24.0, "인스타 토큰 만료/오류 — 다시 연결 필요", now=cur)
            elif kind == "spam_limit":
                self.pause_for(12.0, f"메타 스팸/제한 오류(code={code}) 감지", now=cur)
            else:
                tot, _f, rate = self._hourly_failure_rate(logs, now=cur)
                if tot >= 5 and rate > 0.20:
                    self.pause_for(6.0, f"시간 실패율 {int(round(rate * 100))}% 초과 ({_f}/{tot})", now=cur)
            return {"action": "failed", "reason": kind, "code": code}

        # 중복 기록 저장 (원문·아이디 0, 해시만)
        now_iso = to_iso(cur)
        sent[c_key] = now_iso
        if u_key:
            sent[u_key] = now_iso
        if sent_map is None:
            self._save_sent(sent)

        # 2) 공개 답글 (주인 12/10 예외 승인: DM 성공 댓글에만 · 링크 없음 · 8종 돌려쓰기 · 수십 초 무작위 간격)
        public_replied = False
        if self.cfg.public_reply_enabled and not sold_out and self.publisher.scopes.usable(IG_COMMENTS):
            if self.cfg.public_reply_delay_max_sec > 0:
                p_delay = self._rng.uniform(
                    min(self.cfg.public_reply_delay_min_sec, self.cfg.public_reply_delay_max_sec),
                    max(self.cfg.public_reply_delay_min_sec, self.cfg.public_reply_delay_max_sec),
                )
                if p_delay > 0:
                    await self._sleep(p_delay)
            reply_msg = build_public_reply_text(template_idx=self._rng.randrange(len(PUBLIC_REPLY_TEMPLATES)))
            try:
                await self.publisher.client.reply_comment(token, cid, reply_msg)
                public_replied = True
            except Exception as exc:  # noqa: BLE001
                rkind = _classify_error(exc)
                log.warning("ig_dm public reply failed (%s): %s", rkind, exc)
                if rkind == "permission":
                    self.publisher.scopes.mark(IG_COMMENTS, False)
                elif rkind == "spam_limit":
                    self.pause_for(12.0, f"공개 답글 제한 오류(code={getattr(exc, 'code', None)})", now=cur)

        self._append_log(
            {
                "at": now_iso,
                "media_id": media_id,
                "deal_id": post.get("deal_id") or "",
                "result": "sent",
                "public_replied": public_replied,
                "sold_out": sold_out,
            },
            now=cur,
        )
        return {"action": "sent", "public_replied": public_replied, "sold_out": sold_out, "sold_out_items": sold_items}

    # ------------------------------------------------------------ 폴링 루프 1회 실행
    async def poll_once(self, *, now: datetime | None = None) -> dict[str, Any]:
        """활성 게시물의 댓글을 공식 API로 폴링해 DM + 공개 답글 처리."""
        cur = now or utcnow()
        summary: dict[str, Any] = {
            "ok": True,
            "skipped": "",
            "posts_checked": 0,
            "comments_seen": 0,
            "dm_sent": 0,
            "public_replied": 0,
            "skipped_toxic": 0,
            "skipped_dup": 0,
            "skipped_other": 0,
            "failed": 0,
        }
        # @oneul_hot_deal (main) 계정만 실행 (데런픽 룩 계정 절대 제외)
        if self.publisher.account != MAIN:
            summary["skipped"] = "not_main_account"
            return summary
        if not self.cfg.enabled or not self.publisher.enabled:
            summary["skipped"] = "disabled"
            return summary
        if self.publisher.dry_run:
            summary["skipped"] = "dry_run"
            return summary
        if self.is_paused(now=cur):
            summary["skipped"] = "paused"
            return summary
        if not self.publisher.scopes.usable(IG_COMMENTS) or not self.publisher.scopes.usable(IG_MESSAGES):
            summary["skipped"] = "missing_scope"
            return summary

        posts = list_dm_posts(self.db, active_only=True, now=cur)
        if not posts:
            summary["skipped"] = "no_posts"
            return summary

        token = await self.publisher.ensure_fresh()
        if token is None:
            summary["skipped"] = "no_token"
            return summary

        sent = self._load_sent(now=cur)
        logs = _load_json_kv(self.db, IG_DM_LOG_KEY, [])
        today_sent = self._today_sent_count(logs, now=cur)
        processed_in_tick = 0

        for post in posts:
            if self.is_paused(now=cur) or processed_in_tick >= self.cfg.max_per_tick:
                break
            if self.cfg.daily_cap > 0 and today_sent >= self.cfg.daily_cap:
                break
            media_id = str(post.get("media_id") or "")
            if not media_id:
                continue
            summary["posts_checked"] += 1
            try:
                comments = await self.publisher.client.list_comments(token, media_id, limit=50)
                self.publisher.scopes.mark(IG_COMMENTS, True)
            except Exception as exc:  # noqa: BLE001
                kind = _classify_error(exc)
                summary["failed"] += 1
                if kind == "permission":
                    self.publisher.scopes.mark(IG_COMMENTS, False)
                    self.pause_for(24.0, "댓글 읽기 권한(instagram_business_manage_comments) 필요", now=cur)
                    break
                if kind == "auth":
                    self.pause_for(24.0, "인스타 토큰 만료/오류 — 다시 연결 필요", now=cur)
                    break
                if kind == "spam_limit":
                    self.pause_for(12.0, f"댓글 조회 제한 오류(code={getattr(exc, 'code', None)})", now=cur)
                    break
                continue

            for comment in comments:
                if self.is_paused(now=cur) or processed_in_tick >= self.cfg.max_per_tick:
                    break
                if self.cfg.daily_cap > 0 and today_sent >= self.cfg.daily_cap:
                    break
                summary["comments_seen"] += 1
                res = await self.process_comment(post, comment, token, now=cur, sent_map=sent)
                act = res.get("action")
                if act == "sent":
                    summary["dm_sent"] += 1
                    today_sent += 1
                    processed_in_tick += 1
                    if res.get("public_replied"):
                        summary["public_replied"] += 1
                elif act == "failed":
                    summary["failed"] += 1
                    processed_in_tick += 1
                else:
                    reason = res.get("reason")
                    if reason == "toxic":
                        summary["skipped_toxic"] += 1
                    elif reason == "duplicate":
                        summary["skipped_dup"] += 1
                    else:
                        summary["skipped_other"] += 1

        self._save_sent(sent)
        prune_expired_posts(self.db, now=cur)
        return summary

    def stats(self, *, now: datetime | None = None) -> dict[str, Any]:
        """대시보드/모니터링용 오늘 통계 (개인정보 0)."""
        cur = now or utcnow()
        day = cur.strftime("%Y-%m-%d")
        logs = _load_json_kv(self.db, IG_DM_LOG_KEY, [])
        today_logs = [x for x in logs if isinstance(x, dict) and str(x.get("at") or "").startswith(day)]
        return {
            "active_posts": len(list_dm_posts(self.db, active_only=True, now=cur)),
            "today_sent": sum(1 for x in today_logs if x.get("result") == "sent"),
            "today_public_replied": sum(1 for x in today_logs if x.get("result") == "sent" and x.get("public_replied")),
            "today_failed": sum(1 for x in today_logs if x.get("result") == "failed"),
            "paused": self.pause_info(now=cur),
        }
