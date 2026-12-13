"""인스타 릴스 '찾기 → 상품 연결 → 자동 검사 → 자동 발행' 파이프라인 (12/10 주인 결정).

주인 결정(12/10):
- 사진 릴스 그만(영상만 올림).
- 핫딜만이 아니라 유용한 물건·새 물건·주인 앱 홍보까지 넓게.
- 주인 레퍼럴(쿠팡 파트너스·토스 쉐어·링크프라이스, 주인 아이디 붙은 링크)이 없으면
  후보 선별·만들기·올리기·DM 모두 차단 (네이버 제외).
- 해외 바이럴 등 퀄리티 좋은 영상 우선 ('불편→해결'에 묶지 않고 쇼핑 욕구 자극 제품 영상이면 OK).
- 두 갈래 병행:
  ① 완전 자동: 합법적으로 자동 확보 가능한 영상만 (Pexels·Pixabay API 상업 무료 영상,
     브랜드가 다운로드를 허락한 공식 영상, 상품 사진 모션 영상). 퀄리티 기준 미달이면 올리지 않음.
  ② 블로그 수준: 유튜브 공식 Data API로 해외·국내 바이럴 쇼츠 후보 발굴 → 상품/레퍼럴 자동 연결 →
     주인은 원본 앱에서 저장→공유(PWA Web Share Target)만 → 쇼츠 서버 재편집 → 자동 검사 통과 시 바로 발행+DM.
- 발행 전 자동 검사(하나라도 틀리면 안 올림):
  레퍼럴 있음 · 자막 가격=실제 가격 · 광고 표시 · 출처 표시 · 화질 720p+ · 길이 7~30초 ·
  같은 영상 중복 아님 · 저작권 신고 출처 아님.
- 저녁 하루 요약 한 줄: 올린 릴스·DM 보낸 수·클릭.

지킬 것:
- 서버는 인스타·틱톡에 로그인하거나 차단을 우회해서 영상을 받지 않음(공식 API·공개 정보만).
- affiliate.py·shop_search.py·threads.js·x.js·threads_proxy.py·app.js 무접촉.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import logging
import math
import os
import re
import secrets
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx

from dealbot import api_credit
from dealbot.coupang.client import CoupangRateLimited, parse_api_product
from dealbot.llm_json import JsonAsker, LLMError
from dealbot.models import Product
from dealbot.publisher import ig_dm

log = logging.getLogger(__name__)

KV_CANDIDATES = "dealreel:candidates"
KV_LAST_OPENED = "dealreel:last_opened_candidate"
KV_FINGERPRINTS = "dealreel:published_fingerprints"
KV_OFFICIAL_VIDEOS = "dealreel:official_videos"
KV_LAST_FIND_DAY = "dealreel:last_find_day"
KV_LAST_AUTO_AT = "dealreel:last_auto_at"
KV_REEL_SEARCH_DAILY = "dealreel:search_daily"
KV_REEL_SEARCH_CACHE = "dealreel:search_cache"
KV_REEL_KW_CACHE = "dealreel:kw_cache"
KV_LAST_FIND_SUMMARY = "dealreel:last_find_summary"

REEL_SEARCH_KIND = "reel"
REEL_SEARCH_DAILY_CAP = 8
REEL_SEARCH_PER_FIND_CAP = 4
REEL_SEARCH_CACHE_TTL_SEC = 7 * 86400
REEL_SEARCH_CACHE_MAX = 200
REEL_KW_TASK = "reel_kw"

DROP_REASON_ORDER: tuple[str, ...] = ("budget", "zero", "price", "referral", "mismatch")
DROP_REASON_LABELS: dict[str, str] = {
    "budget": "예산",
    "zero": "0건",
    "price": "가격",
    "referral": "레퍼럴",
    "mismatch": "불일치",
}

PRODUCT_CATEGORIES: tuple[str, ...] = (
    "kitchen",
    "cleaning",
    "storage",
    "tech",
    "lighting",
    "climate",
    "bath",
    "beauty",
    "fashion",
    "food",
    "pet",
    "car",
    "other",
)

MAX_CANDIDATES = 60
MIN_CANDIDATE_SCORE = 52.0
MIN_AUTO_QUALITY_SCORE = 65.0
MIN_VIDEO_HEIGHT = 720
MIN_DURATION_SEC = 7.0
MAX_DURATION_SEC = 30.0

# 해외 바이럴 우선 + 국내 실용/신박템 검색어 (YouTube Data API v3 공식 검색만)
GLOBAL_VIRAL_QUERIES: tuple[str, ...] = (
    "amazon finds must have",
    "tiktok made me buy it gadget",
    "viral kitchen gadgets",
    "useful home finds",
    "cool tech gadgets",
)
KR_VIRAL_QUERIES: tuple[str, ...] = (
    "살림템 추천 꿀템",
    "쿠팡 꿀템 신박한",
    "자취 필수템 추천",
    "주방 꿀템 신상",
)

# 해외 바이럴 영문 구체 상품명 → (한국 쿠팡 검색어, 상품 종류)
# 막연한 일반 매핑(kitchen→'주방 꿀템 정리', gadget→'생활 아이디어 용품' 등)은 제외.
EN_TO_KO_PRODUCT_HINTS: dict[str, tuple[str, str]] = {
    "mini printer": ("미니 포토 프린터", "tech"),
    "thermal printer": ("감열 라벨 프린터", "tech"),
    "label maker": ("라벨프린터", "tech"),
    "spin scrubber": ("전동 청소솔", "cleaning"),
    "electric scrubber": ("전동 청소솔", "cleaning"),
    "magnetic spice rack": ("자석 양념통 선반", "kitchen"),
    "spice rack": ("양념통 선반", "kitchen"),
    "vegetable chopper": ("야채 다지기", "kitchen"),
    "food chopper": ("야채 다지기", "kitchen"),
    "chopper": ("야채 다지기", "kitchen"),
    "oil sprayer": ("오일 스프레이어", "kitchen"),
    "vacuum sealer": ("진공 포장기", "kitchen"),
    "lint remover": ("보풀 제거기", "cleaning"),
    "fabric shaver": ("보풀 제거기", "cleaning"),
    "portable blender": ("무선 텀블러 믹서기", "kitchen"),
    "mini vacuum": ("무선 핸디 청소기", "cleaning"),
    "cordless vacuum": ("무선 핸디 청소기", "cleaning"),
    "desk organizer": ("데스크 정리함", "storage"),
    "cable organizer": ("선정리 홀더", "storage"),
    "power bank": ("초고속 보조배터리", "tech"),
    "magsafe charger": ("맥세이프 무선충전기", "tech"),
    "magsafe": ("맥세이프 보조배터리", "tech"),
    "motion sensor light": ("무선 센서등", "lighting"),
    "night light": ("무선 센서등", "lighting"),
    "sink caddy": ("싱크대 수세미 거치대", "kitchen"),
    "ice cube tray": ("실리콘 얼음틀", "kitchen"),
    "ice cube": ("실리콘 얼음틀", "kitchen"),
    "tumbler": ("보냉 텀블러", "kitchen"),
    "humidifier": ("미니 가습기", "climate"),
    "garment steamer": ("핸디 스팀다리미", "cleaning"),
    "steamer": ("핸디 스팀다리미", "cleaning"),
    "neck fan": ("무선 넥밴드 선풍기", "climate"),
    "mini fan": ("휴대용 무선 선풍기", "climate"),
    "drawer organizer": ("서랍 정리함", "storage"),
    "shoe rack": ("신발 정리대", "storage"),
    "soap dispenser": ("자동 손세정기 디스펜서", "bath"),
    "smart plug": ("스마트 플러그", "tech"),
}
EN_TO_KO_HINTS: dict[str, str] = {k: v[0] for k, v in EN_TO_KO_PRODUCT_HINTS.items()}

# 막연한 일반 문구(구체 상품명 없이 꿀템·용품·추천 등만 있는 경우)는 검색어로 쓰지 않음
_VAGUE_KW_WORDS = {
    "주방", "꿀템", "정리", "생활", "아이디어", "용품", "살림템", "추천", "추천템",
    "신박템", "신박한", "필수템", "자취", "쿠팡", "신상", "아이템", "제품", "물건", "인기",
}

# 상품명·카테고리 기반 종류 판별 규칙 (구체 품목 우선)
_CATEGORY_NAME_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("cleaning", ("청소솔", "청소기", "스팀다리미", "보풀제거기", "보풀 제거기", "돌돌이", "테이프클리너", "물걸레", "밀대", "스퀴지", "세탁망", "청소브러시", "청소 브러시", "세척솔")),
    ("lighting", ("센서등", "무드등", "나이트라이트", "스탠드조명", "취침등", "랜턴", "조명등", "led등", "led 등", "전구")),
    ("climate", ("선풍기", "가습기", "제습기", "온풍기", "히터", "공기청정기", "냉풍기", "넥밴드")),
    ("tech", ("프린터", "라벨프린터", "라벨기", "보조배터리", "충전기", "맥세이프", "스마트플러그", "스마트 플러그", "키보드", "마우스", "이어폰", "스피커", "삼각대", "카메라", "어댑터", "멀티탭", "거치대", "허브", "ssd", "usb")),
    ("bath", ("손세정기", "디스펜서", "샤워기", "샤워헤드", "칫솔", "치약", "면도기", "드라이기", "고데기", "비누받침", "욕실매트", "수건")),
    ("kitchen", ("다지기", "채칼", "양념통", "오일스프레이", "오일 스프레이", "진공포장기", "진공 포장기", "믹서기", "블렌더", "텀블러", "보온병", "얼음틀", "수세미", "싱크대", "프라이팬", "냄비", "도마", "식칼", "주방가위", "밀폐용기", "식기건조대", "에어프라이어", "커피머신", "주전자", "컵")),
    ("storage", ("정리함", "정리대", "수납함", "수납장", "선반", "행거", "옷걸이", "신발정리", "서랍정리", "트롤리", "바구니", "파우치", "선정리", "케이블홀더", "홀더")),
    ("beauty", ("화장품", "선크림", "세럼", "로션", "스킨케어", "립스틱", "립밤", "마스크팩", "클렌징", "향수", "메이크업", "화장솜", "퍼프")),
    ("fashion", ("티셔츠", "맨투맨", "후드티", "원피스", "청바지", "슬랙스", "자켓", "패딩", "코트", "운동화", "스니커즈", "슬리퍼", "양말", "모자", "백팩", "지갑", "벨트")),
    ("food", ("샐러드", "닭가슴살", "원두", "과자", "라면", "음료", "초콜릿", "견과류", "영양제", "비타민", "프로틴", "간식", "식품", "김치", "소스")),
    ("pet", ("강아지", "고양이", "사료", "캣타워", "배변패드", "반려동물", "리드줄", "애견")),
    ("car", ("차량용", "자동차", "와이퍼", "세차", "블랙박스", "차량")),
)

_COUPANG_CAT_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("pet", ("반려동물", "애견", "애묘")),
    ("car", ("자동차용품", "차량")),
    ("fashion", ("패션의류", "패션잡화", "신발", "여성의류", "남성의류")),
    ("beauty", ("뷰티", "화장품", "스킨케어", "메이크업")),
    ("food", ("식품", "음료", "신선식품", "가공식품", "건강식품")),
    ("kitchen", ("주방용품", "주방가전", "조리도구", "식기")),
    ("cleaning", ("청소용품", "세탁용품", "청소기")),
    ("lighting", ("조명", "스탠드")),
    ("climate", ("계절가전", "선풍기", "가습기", "난방")),
    ("bath", ("욕실용품", "구강", "헤어", "바디")),
    ("storage", ("수납", "정리용품")),
    ("tech", ("가전디지털", "컴퓨터", "휴대폰", "모바일", "디지털", "프린터")),
)

_KITCHEN_STORAGE_BRIDGE = ("양념", "싱크대", "수세미", "주방", "식기", "선반", "거치대", "정리", "보관")
_CLEANING_BATH_BRIDGE = ("청소", "솔", "브러시", "스퀴지", "밀대", "걸레", "세척")

_KW_LLM_SYSTEM = (
    "너는 쇼츠 제품 영상을 보고 한국 쿠팡에서 똑같은 상품을 찾을 검색어를 뽑는 분류기다.\n"
    "영상 제목과 설명에서 핵심 상품 1개를 골라 한국어 쿠팡 검색어 1개(구체 품목명 2~24자)와 상품 종류(category)를 JSON 으로만 답하라.\n"
    "규칙:\n"
    "- '주방 꿀템 정리', '생활 아이디어 용품', '살림템 추천' 같은 막연한 문구 금지.\n"
    "- 반드시 실제 살 수 있는 구체 상품명만(예: '전동 청소솔', '야채 다지기', '감열 미니 프린터', '무선 센서등').\n"
    "- 상품이 뚜렷하지 않으면 keyword 는 빈 문자열, category 는 'other'."
)
_KW_LLM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "keyword": {"type": "string"},
        "category": {"type": "string", "enum": list(PRODUCT_CATEGORIES)},
    },
    "required": ["keyword", "category"],
    "additionalProperties": False,
}

_ISO_DUR_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")
_NOISE_WORDS_RE = re.compile(
    r"\b(?:shorts?|viral|amazon\s+finds?|tiktok\s+made\s+me\s+buy\s+it|must\s+have|part\s*\d+|#\S+|202[4-9]|fyp)\b",
    re.IGNORECASE,
)


def parse_iso_duration(iso_dur: str | None) -> float:
    """YouTube ISO-8601 duration('PT18S', 'PT1M5S') → 초."""
    m = _ISO_DUR_RE.match(str(iso_dur or "").strip().upper())
    if not m:
        return 0.0
    h = int(m.group(1) or 0)
    mi = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return float(h * 3600 + mi * 60 + s)


def score_candidate(
    *,
    views: int,
    likes: int,
    comments: int,
    days_old: float,
    subscribers: int,
    region: str = "global",
) -> float:
    """바이럴 점수(0~100): 조회수·반응률(좋아요/댓글)·신선도·채널 대비 터짐·해외 바이럴 가점."""
    v = max(0, int(views))
    lk = max(0, int(likes))
    cm = max(0, int(comments))
    subs = max(1000, int(subscribers or 1000))
    days = max(0.2, float(days_old))

    # 1) 조회수 규모 (최대 35점: 1만=14, 10만=23, 100만=32, 300만+=35)
    view_pts = min(35.0, max(0.0, (math.log10(v + 1) - 2.5) * 8.8))

    # 2) 조회수 대비 반응률 (최대 25점: 좋아요 + 댓글*3)
    eng_rate = (lk + cm * 3.0) / max(1.0, float(v))
    eng_pts = min(25.0, eng_rate * 420.0)

    # 3) 올린 지 며칠 (최대 18점: 7일 이내 최고, 60일 이후 완만 감소)
    if days <= 7:
        fresh_pts = 18.0
    elif days <= 30:
        fresh_pts = 18.0 - (days - 7.0) * 0.35
    else:
        fresh_pts = max(3.0, 10.0 - (days - 30.0) * 0.12)

    # 4) 채널 규모 대비 바이럴 배수 (최대 14점: 구독자보다 조회수가 훨씬 크면 바이럴)
    ratio = v / float(subs)
    viral_pts = min(14.0, max(0.0, math.log10(ratio + 1.0) * 9.5))

    # 5) 해외 바이럴 우선 가점 (최대 8점 — 12/10 주인 결정)
    region_pts = 8.0 if (region == "global" and v >= 50_000) else (4.0 if region == "global" else 2.0)

    return round(min(100.0, view_pts + eng_pts + fresh_pts + viral_pts + region_pts), 1)


def _is_vague_keyword(kw: str) -> bool:
    s = re.sub(r"\s+", " ", str(kw or "")).strip()
    if not s:
        return True
    toks = re.findall(r"[가-힣a-zA-Z0-9]+", s.lower())
    if not toks:
        return True
    return all(t in _VAGUE_KW_WORDS or len(t) <= 1 for t in toks)


def classify_product_category(name: str, category_name: str = "") -> str:
    """상품명과 쿠팡 categoryName 으로 표준 상품 종류(PRODUCT_CATEGORIES)를 판별한다."""
    n_low = re.sub(r"\s+", " ", str(name or "")).strip().lower()
    n_compact = n_low.replace(" ", "")
    for cat, cues in _CATEGORY_NAME_CUES:
        for cue in cues:
            c_low = cue.lower()
            if c_low in n_low or c_low.replace(" ", "") in n_compact:
                return cat
    c_low = re.sub(r"\s+", " ", str(category_name or "")).strip().lower()
    if c_low:
        for cat, cues in _COUPANG_CAT_CUES:
            for cue in cues:
                if cue in c_low:
                    return cat
    return "other"


def categories_compatible(
    video_category: str,
    product_name: str,
    product_category: str = "",
    *,
    video_kw: str = "",
) -> bool:
    """영상 상품의 종류와 연결 상품의 종류가 맞는지 검사 (다르면 False → 불일치 제외)."""
    v_cat = str(video_category or "").strip().lower()
    if v_cat not in PRODUCT_CATEGORIES:
        v_cat = "other"
    if v_cat == "other" and video_kw:
        v_cat = classify_product_category(video_kw)

    p_cat = classify_product_category(product_name, product_category)
    if v_cat == "other":
        return True
    if p_cat == v_cat:
        return True
    p_low = str(product_name or "").lower()
    if {v_cat, p_cat} == {"kitchen", "storage"} and any(w in p_low for w in _KITCHEN_STORAGE_BRIDGE):
        return True
    if {v_cat, p_cat} == {"cleaning", "bath"} and any(w in p_low for w in _CLEANING_BATH_BRIDGE):
        return True
    if p_cat == "other":
        # 상품 종류를 못 잡았을 때는 검색어 핵심 한국어 토큰이 하나라도 상품명에 들어야 허용
        kw_toks = [t for t in re.findall(r"[가-힣a-zA-Z0-9]{2,}", str(video_kw or "").lower()) if t not in _VAGUE_KW_WORDS]
        return any(t in p_low for t in kw_toks) if kw_toks else True
    return False


def extract_product_info_rule(title: str, description: str = "") -> tuple[str, str]:
    """규칙 기반 영상 제목·설명 → (한국어 쿠팡 검색어, 상품 종류). 막연한 매핑은 제외."""
    raw = f"{title or ''} {description[:160] if description else ''}".strip()
    low = raw.lower()
    for en_key in sorted(EN_TO_KO_PRODUCT_HINTS, key=len, reverse=True):
        if en_key in low:
            return EN_TO_KO_PRODUCT_HINTS[en_key]

    cleaned = _NOISE_WORDS_RE.sub(" ", str(title or ""))
    cleaned = re.sub(r"[|\[\]()🔥😱💥✨👉💬?!@#]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    ko_tokens = [w for w in re.findall(r"[가-힣0-9]{2,15}", cleaned) if w not in _VAGUE_KW_WORDS]
    if ko_tokens:
        kw = " ".join(ko_tokens[:4])
        if not _is_vague_keyword(kw):
            return kw, classify_product_category(kw)
    en_stop = {"the", "and", "for", "with", "this", "that", "from", "best", "top", "kitchen", "gadget", "gadgets", "home", "finds", "useful", "cool", "tech"}
    en_tokens = [w for w in re.findall(r"[A-Za-z0-9]{3,18}", cleaned) if w.lower() not in en_stop]
    kw = " ".join(en_tokens[:4])
    return (kw, "other") if kw else ("", "other")


def extract_product_keyword(title: str, description: str = "") -> str:
    """영상 제목/설명에서 쿠팡·토스·링크프라이스 상품 검색용 핵심 키워드를 뽑는다."""
    return extract_product_info_rule(title, description)[0]


def _load_kw_cache(db: Any) -> dict[str, dict[str, Any]]:
    if db is None:
        return {}
    raw = db.kv_get(KV_REEL_KW_CACHE)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _save_kw_cache(db: Any, cache: dict[str, dict[str, Any]], now_ts: float) -> None:
    if db is None:
        return
    fresh = {
        k: v for k, v in cache.items()
        if isinstance(v, dict) and now_ts - float(v.get("at") or 0) <= REEL_SEARCH_CACHE_TTL_SEC
    }
    if len(fresh) > REEL_SEARCH_CACHE_MAX:
        keep = sorted(fresh.items(), key=lambda kv: float(kv[1].get("at") or 0), reverse=True)[:REEL_SEARCH_CACHE_MAX]
        fresh = dict(keep)
    try:
        db.kv_set(KV_REEL_KW_CACHE, json.dumps(fresh, ensure_ascii=False))
    except Exception as exc:  # noqa: BLE001
        log.warning("reel_finder: kw cache save failed: %s", exc)


async def extract_product_query_and_category(
    title: str,
    description: str = "",
    *,
    db: Any = None,
    video_id: str = "",
    llm_asker: Any = None,
    now: datetime | None = None,
) -> tuple[str, str]:
    """기존 llm_router(api_credit/JsonAsker 가벼운 모델)로 '영상 제목·설명 → 한국 쿠팡 검색어 1개 + 상품 종류'.
    실패하거나 AI 미설정 시 규칙 기반 매핑(extract_product_info_rule)으로 안전 폴백."""
    t = str(title or "").strip()
    d = str(description or "").strip()[:240]
    if not t and not d:
        return "", "other"

    now_ts = (now or datetime.now(UTC)).timestamp()
    cache_key = str(video_id or "").strip() or hashlib.sha1(f"{t}|{d}".encode("utf-8")).hexdigest()[:16]
    cache = _load_kw_cache(db)
    hit = cache.get(cache_key)
    if isinstance(hit, dict) and now_ts - float(hit.get("at") or 0) <= REEL_SEARCH_CACHE_TTL_SEC:
        ckw = str(hit.get("keyword") or "").strip()
        ccat = str(hit.get("category") or "other").strip().lower()
        if ckw and not _is_vague_keyword(ckw) and ccat in PRODUCT_CATEGORIES:
            return ckw, ccat

    user_msg = f"영상 제목: {t}\n영상 설명: {d or '(없음)'}"
    res: dict[str, Any] | None = None
    try:
        if llm_asker is not None:
            res = await llm_asker.ask(_KW_LLM_SYSTEM, user_msg, _KW_LLM_SCHEMA)
        else:
            prov = api_credit.provider(REEL_KW_TASK)
            if prov == "gemini" and api_credit.gemini_allow(REEL_KW_TASK)[0]:
                res = await api_credit.ask_gemini(REEL_KW_TASK, _KW_LLM_SYSTEM, user_msg, _KW_LLM_SCHEMA, timeout=15)
            else:
                asker = JsonAsker(
                    None,
                    cli_model="haiku",
                    timeout=15,
                    effort="low",
                    max_tokens=256,
                    task=REEL_KW_TASK,
                    posted=False,
                )
                if asker.configured or (prov in ("api", "gemini") and api_credit.allow(REEL_KW_TASK)[0]):
                    if asker.configured:
                        res = await asker.ask(_KW_LLM_SYSTEM, user_msg, _KW_LLM_SCHEMA)
                    else:
                        model = api_credit.api_model("haiku", posted=False)
                        res = await api_credit.ask(
                            REEL_KW_TASK, model, _KW_LLM_SYSTEM, user_msg,
                            schema=_KW_LLM_SCHEMA, effort="low", max_tokens=256, timeout=15,
                        )
    except (LLMError, api_credit.ApiError, Exception) as exc:  # noqa: BLE001
        log.warning("reel_finder: keyword LLM fallback to rule (%s): %s", type(exc).__name__, str(exc)[:120])
        res = None

    if isinstance(res, dict):
        kw = re.sub(r"\s+", " ", str(res.get("keyword") or "")).strip()[:32]
        cat = str(res.get("category") or "other").strip().lower()
        if cat not in PRODUCT_CATEGORIES:
            cat = classify_product_category(kw)
        if kw and not _is_vague_keyword(kw):
            if cat == "other":
                cat = classify_product_category(kw)
            cache[cache_key] = {"keyword": kw, "category": cat, "at": now_ts}
            _save_kw_cache(db, cache, now_ts)
            return kw, cat

    return extract_product_info_rule(t, d)


# ------------------------------------------------------------------ 1) 유튜브 공식 Data API 후보 찾기
async def fetch_youtube_viral_shorts(
    *,
    api_key: str | None = None,
    queries: list[tuple[str, str]] | None = None,
    per_query: int = 6,
    http: httpx.AsyncClient | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """YouTube Data API v3 공식 검색으로 바이럴 제품 쇼츠 후보를 수집한다(로그인/우회 0)."""
    key = (api_key if api_key is not None else os.environ.get("YOUTUBE_API_KEY") or "").strip()
    if not key:
        return []

    q_list = queries or [
        *((q, "global") for q in GLOBAL_VIRAL_QUERIES[:3]),
        *((q, "kr") for q in KR_VIRAL_QUERIES[:2]),
    ]
    now_dt = now or datetime.now(UTC)
    published_after = (now_dt - timedelta(days=45)).strftime("%Y-%m-%dT%H:%M:%SZ")

    owns_client = http is None
    client = http or httpx.AsyncClient(timeout=15.0)
    try:
        video_meta: dict[str, dict[str, Any]] = {}
        for q_text, region in q_list:
            params = {
                "part": "snippet",
                "type": "video",
                "videoDuration": "short",
                "order": "viewCount",
                "maxResults": max(1, min(10, per_query)),
                "publishedAfter": published_after,
                "q": q_text,
                "key": key,
            }
            if region == "kr":
                params["relevanceLanguage"] = "ko"
                params["regionCode"] = "KR"
            else:
                params["relevanceLanguage"] = "en"
            r = await client.get("https://www.googleapis.com/youtube/v3/search", params=params)
            if r.status_code != 200:
                log.warning("reel_finder: youtube search HTTP %s for %s", r.status_code, q_text)
                continue
            for item in (r.json() or {}).get("items") or []:
                vid = str(((item.get("id") or {}).get("videoId")) or "").strip()
                if not vid or vid in video_meta:
                    continue
                sn = item.get("snippet") or {}
                thumbs = sn.get("thumbnails") or {}
                thumb = (
                    (thumbs.get("high") or {}).get("url")
                    or (thumbs.get("medium") or {}).get("url")
                    or (thumbs.get("default") or {}).get("url")
                    or ""
                )
                video_meta[vid] = {
                    "video_id": vid,
                    "title": str(sn.get("title") or "").strip(),
                    "description": str(sn.get("description") or "").strip()[:300],
                    "channel_id": str(sn.get("channelId") or "").strip(),
                    "channel_title": str(sn.get("channelTitle") or "").strip(),
                    "published_at": str(sn.get("publishedAt") or "").strip(),
                    "thumbnail_url": str(thumb),
                    "region": region,
                    "query": q_text,
                }

        if not video_meta:
            return []

        # videos.list (통계·길이)
        vids = list(video_meta.keys())[:50]
        vr = await client.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={"part": "statistics,contentDetails", "id": ",".join(vids), "key": key},
        )
        v_stats: dict[str, dict[str, Any]] = {}
        if vr.status_code == 200:
            for item in (vr.json() or {}).get("items") or []:
                vid = str(item.get("id") or "")
                v_stats[vid] = {
                    "statistics": item.get("statistics") or {},
                    "contentDetails": item.get("contentDetails") or {},
                }

        # channels.list (구독자 규모)
        cids = list({m["channel_id"] for m in video_meta.values() if m.get("channel_id")})[:50]
        ch_subs: dict[str, int] = {}
        ch_handle: dict[str, str] = {}
        if cids:
            cr = await client.get(
                "https://www.googleapis.com/youtube/v3/channels",
                params={"part": "statistics,snippet", "id": ",".join(cids), "key": key},
            )
            if cr.status_code == 200:
                for item in (cr.json() or {}).get("items") or []:
                    cid = str(item.get("id") or "")
                    st = item.get("statistics") or {}
                    sn = item.get("snippet") or {}
                    ch_subs[cid] = int(st.get("subscriberCount") or 0)
                    ch_handle[cid] = str(sn.get("customUrl") or sn.get("title") or "").strip()

        results: list[dict[str, Any]] = []
        for vid, meta in video_meta.items():
            st = (v_stats.get(vid) or {}).get("statistics") or {}
            cd = (v_stats.get(vid) or {}).get("contentDetails") or {}
            views = int(st.get("viewCount") or 0)
            likes = int(st.get("likeCount") or 0)
            comments = int(st.get("commentCount") or 0)
            dur = parse_iso_duration(cd.get("duration"))
            if dur and (dur < 5.0 or dur > 65.0):
                continue
            try:
                pub_dt = datetime.fromisoformat(meta["published_at"].replace("Z", "+00:00"))
                days_old = max(0.1, (now_dt - pub_dt).total_seconds() / 86400.0)
            except ValueError:
                days_old = 14.0
            subs = ch_subs.get(meta["channel_id"], 10_000)
            handle = ch_handle.get(meta["channel_id"]) or meta["channel_title"]
            if handle and not handle.startswith("@") and re.fullmatch(r"[A-Za-z0-9._-]+", handle):
                handle = f"@{handle}"
            sc = score_candidate(
                views=views,
                likes=likes,
                comments=comments,
                days_old=days_old,
                subscribers=subs,
                region=meta["region"],
            )
            if sc < MIN_CANDIDATE_SCORE:
                continue
            results.append(
                {
                    "video_id": vid,
                    "platform": "youtube",
                    "title": meta["title"],
                    "description": meta["description"],
                    "channel_title": meta["channel_title"],
                    "source_credit": handle or meta["channel_title"],
                    "thumbnail_url": meta["thumbnail_url"],
                    "source_url": f"https://www.youtube.com/shorts/{vid}",
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "subscribers": subs,
                    "days_old": round(days_old, 1),
                    "duration_sec": dur or 15.0,
                    "region": meta["region"],
                    "score": sc,
                    "keyword": extract_product_keyword(meta["title"], meta["description"]),
                }
            )

        results.sort(key=lambda x: (-float(x["score"]), -int(x["views"])))
        return results[:20]
    finally:
        if owns_client:
            await client.aclose()


# ------------------------------------------------------------------ 2) 같은 상품 찾기 + 레퍼럴 링크 붙이기
def _disclosure_for_shop(shop: str, mall: str) -> str:
    low = (shop or "").lower()
    if low == "coupang":
        return "광고 · 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
    if low == "toss":
        return "광고 · 토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
    return f"광고 · {mall or '제휴'} 링크프라이스 제휴마케팅 활동의 일환으로 수수료를 제공받습니다."


def _norm_kw(keyword: str) -> str:
    return re.sub(r"\s+", " ", str(keyword or "")).strip().lower()


def _tz_day(tz_name: str = "Asia/Seoul", now: datetime | None = None) -> str:
    tz = ZoneInfo(tz_name)
    return (now or datetime.now(UTC)).astimezone(tz).strftime("%Y-%m-%d")


def _daily_search_used(db: Any, *, tz_name: str = "Asia/Seoul", now: datetime | None = None) -> int:
    if db is None:
        return 0
    today = _tz_day(tz_name, now)
    raw = db.kv_get(KV_REEL_SEARCH_DAILY)
    if not raw:
        return 0
    try:
        doc = json.loads(raw)
    except ValueError:
        return 0
    if isinstance(doc, dict) and doc.get("day") == today:
        return max(0, int(doc.get("used") or 0))
    return 0


def _inc_daily_search(db: Any, *, tz_name: str = "Asia/Seoul", now: datetime | None = None) -> int:
    today = _tz_day(tz_name, now)
    used = _daily_search_used(db, tz_name=tz_name, now=now) + 1
    if db is not None:
        try:
            db.kv_set(KV_REEL_SEARCH_DAILY, json.dumps({"day": today, "used": used}, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            log.warning("reel_finder: daily search counter save failed: %s", exc)
    return used


def _slim_coupang_raw(raw: dict[str, Any]) -> dict[str, Any]:
    keep = (
        "productId", "productName", "productPrice", "productImage", "productUrl",
        "categoryName", "originalPrice", "productOriginalPrice", "basePrice",
        "discountRate", "productDiscountRate", "isRocket", "isFreeShipping",
        "vendorItemId", "rank", "keyword",
    )
    return {k: raw[k] for k in keep if k in raw and raw[k] is not None}


def _get_cached_search(db: Any, keyword: str, *, now: datetime | None = None) -> list[dict[str, Any]] | None:
    if db is None:
        return None
    nk = _norm_kw(keyword)
    if not nk:
        return None
    raw = db.kv_get(KV_REEL_SEARCH_CACHE)
    if not raw:
        return None
    try:
        cache = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(cache, dict):
        return None
    entry = cache.get(nk)
    if not isinstance(entry, dict):
        return None
    now_ts = (now or datetime.now(UTC)).timestamp() if now is not None else time.time()
    if now_ts - float(entry.get("at") or 0) > REEL_SEARCH_CACHE_TTL_SEC:
        return None
    items = entry.get("items")
    return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []


def _set_cached_search(db: Any, keyword: str, raw_items: list[dict[str, Any]], *, now: datetime | None = None) -> None:
    if db is None:
        return
    nk = _norm_kw(keyword)
    if not nk:
        return
    now_ts = (now or datetime.now(UTC)).timestamp() if now is not None else time.time()
    cache: dict[str, Any] = {}
    prev = db.kv_get(KV_REEL_SEARCH_CACHE)
    if prev:
        try:
            loaded = json.loads(prev)
            if isinstance(loaded, dict):
                cache = loaded
        except ValueError:
            cache = {}
    fresh: dict[str, Any] = {
        k: v for k, v in cache.items()
        if isinstance(v, dict) and now_ts - float(v.get("at") or 0) <= REEL_SEARCH_CACHE_TTL_SEC
    }
    fresh[nk] = {
        "at": now_ts,
        "items": [_slim_coupang_raw(x) for x in raw_items[:5] if isinstance(x, dict)],
    }
    if len(fresh) > REEL_SEARCH_CACHE_MAX:
        keep = sorted(fresh.items(), key=lambda kv: float(kv[1].get("at") or 0), reverse=True)[:REEL_SEARCH_CACHE_MAX]
        fresh = dict(keep)
    try:
        db.kv_set(KV_REEL_SEARCH_CACHE, json.dumps(fresh, ensure_ascii=False))
    except Exception as exc:  # noqa: BLE001
        log.warning("reel_finder: search cache save failed: %s", exc)


def _search_accepts_kw(fn: Any, name: str) -> bool:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    if name in sig.parameters:
        return True
    return any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())


def _coupang_product_url(link_url: str, product_id: str = "") -> str:
    u = str(link_url or "").strip()
    if u.startswith("https://") and "coupang.com" in u.lower():
        return u
    m = re.search(r"coupang:(\d+)", str(product_id or ""))
    if m:
        return f"https://www.coupang.com/vp/products/{m.group(1)}"
    return ""


async def match_product_and_referral(
    bot: Any,
    keyword: str,
    *,
    topic_kind: str = "useful",
    video_category: str = "",
    run_budget: dict[str, int] | None = None,
    per_find_cap: int = REEL_SEARCH_PER_FIND_CAP,
    daily_cap: int = REEL_SEARCH_DAILY_CAP,
    now: datetime | None = None,
    return_detail: bool = False,
) -> Any:
    """키워드로 쿠팡(파트너스 API)·토스·링크프라이스 상품을 찾고 주인 레퍼럴 링크를 붙인다.

    - 쿠팡 search 응답 dict 목록은 parse_api_product(raw, "reel") 로 Product 변환.
    - 릴스 검색은 kind="reel" 별도 예산 · 하루 8회 상한 · 1회 찾기 상한 · 결과 kv 7일 캐시.
    - 영상 상품 종류와 연결 상품 종류가 다르면 제외(mismatch).
    - B갈래(최근 딜 DB) 쿠팡 딜도 coupang.deeplink 로 레퍼럴 변환.
    - return_detail=True 면 (deal_or_none, drop_reason) 반환 (budget|zero|price|referral|mismatch|"").
    """
    kw = re.sub(r"\s+", " ", str(keyword or "")).strip()
    if not kw:
        return (None, "zero") if return_detail else None

    eff_cat = str(video_category or "").strip().lower()
    if eff_cat not in PRODUCT_CATEGORIES or eff_cat == "other":
        eff_cat = classify_product_category(kw)

    db = getattr(bot, "db", None)
    tz_name = str(getattr(getattr(getattr(bot, "settings", None), "app", None), "timezone", None) or "Asia/Seoul")

    saw_budget = False
    saw_price = False
    saw_mismatch = False
    saw_referral = False

    # A) 쿠팡 파트너스 공식 검색(kind="reel", 7일 kv 캐시, 하루 8회/1회 상한) + parse_api_product + 딥링크
    coupang = getattr(bot, "coupang", None)
    if coupang is not None and hasattr(coupang, "search"):
        raw_items = _get_cached_search(db, kw, now=now)
        if raw_items is not None:
            if run_budget is not None:
                run_budget["cache_hits"] = int(run_budget.get("cache_hits", 0)) + 1
        else:
            run_used = int((run_budget or {}).get("used", 0))
            day_used = _daily_search_used(db, tz_name=tz_name, now=now)
            cp_budget = getattr(coupang, "budget", None) or getattr(bot, "budget", None)
            if per_find_cap > 0 and run_used >= per_find_cap:
                saw_budget = True
                raw_items = []
            elif daily_cap > 0 and day_used >= daily_cap:
                saw_budget = True
                raw_items = []
            elif cp_budget is not None and hasattr(cp_budget, "available") and not cp_budget.available(REEL_SEARCH_KIND):
                saw_budget = True
                raw_items = []
            else:
                search_kw: dict[str, Any] = {"limit": 5}
                if _search_accepts_kw(coupang.search, "kind"):
                    search_kw["kind"] = REEL_SEARCH_KIND
                if _search_accepts_kw(coupang.search, "attempts"):
                    search_kw["attempts"] = 1
                try:
                    raw_res = await coupang.search(kw, **search_kw)
                    raw_items = list(raw_res or [])
                    _inc_daily_search(db, tz_name=tz_name, now=now)
                    if run_budget is not None:
                        run_budget["used"] = run_used + 1
                    dict_items = [x for x in raw_items if isinstance(x, dict)]
                    if dict_items or not raw_items:
                        _set_cached_search(db, kw, dict_items, now=now)
                except CoupangRateLimited as exc:
                    log.warning("reel_finder: coupang search rate-limited (%s): %s", kw, exc)
                    saw_budget = True
                    raw_items = []
                except Exception as exc:  # noqa: BLE001
                    log.warning("reel_finder: coupang search failed (%s): %s", kw, exc)
                    raw_items = []

        for raw in raw_items or []:
            if isinstance(raw, Product):
                p: Product | None = raw
            elif isinstance(raw, dict):
                p = parse_api_product(raw, REEL_SEARCH_KIND)
                if p is None:
                    raw_price = raw.get("productPrice")
                    try:
                        p_val = int(float(str(raw_price).replace(",", ""))) if raw_price not in (None, "") else 0
                    except ValueError:
                        p_val = 0
                    if p_val <= 0:
                        saw_price = True
                    continue
            else:
                continue

            if not getattr(p, "price", 0) or int(p.price) <= 0:
                saw_price = True
                continue
            if not categories_compatible(eff_cat, p.name, str(p.category or ""), video_kw=kw):
                saw_mismatch = True
                continue

            ref_url = str(getattr(p, "affiliate_url", "") or "").strip()
            ok_ref, _ = ig_dm.check_owner_referral(ref_url, shop="coupang", mall="쿠팡")
            dl_rate_limited = False
            if not ok_ref and hasattr(coupang, "deeplink") and getattr(p, "url", ""):
                try:
                    dl = await coupang.deeplink([p.url])
                    if dl and getattr(dl[0], "shorten_url", ""):
                        ref_url = str(dl[0].shorten_url).strip()
                        ok_ref, _ = ig_dm.check_owner_referral(ref_url, shop="coupang", mall="쿠팡")
                except CoupangRateLimited as exc:
                    log.warning("reel_finder: coupang deeplink rate-limited (%s): %s", p.url, exc)
                    saw_budget = True
                    dl_rate_limited = True
                    ok_ref = False
                except Exception as exc:  # noqa: BLE001
                    log.warning("reel_finder: coupang deeplink failed (%s): %s", p.url, exc)
                    ok_ref = False
            if not ok_ref:
                if not dl_rate_limited:
                    saw_referral = True
                continue

            price = int(p.price)
            reg = int(getattr(p, "original_price", 0) or price)
            if reg < price:
                reg = price
            pct = int(round((1.0 - price / float(reg)) * 100.0)) if reg > price else 0
            deal_obj = {
                "deal_id": f"cp_{re.sub(r'[^0-9A-Za-z_-]+', '', str(getattr(p, 'product_id', '') or ''))[:28] or secrets.token_hex(4)}",
                "title": " ".join(str(p.name or kw).split())[:90],
                "price": price,
                "regular_price": reg,
                "lowest_price": price,
                "discount_pct": max(0, min(95, pct)),
                "mall": "쿠팡",
                "shop": "coupang",
                "category": str(p.category or ""),
                "topic_kind": topic_kind,
                "disclosure": _disclosure_for_shop("coupang", "쿠팡"),
                "image_url": str(getattr(p, "image_url", "") or ""),
                "link_id": str(getattr(p, "product_id", "") or "")[:40],
                "link_url": ref_url,
                "referral_provider": "coupang",
            }
            return (deal_obj, "") if return_detail else deal_obj

    # B) 봇 DB 최근 딜 중 쿠팡·토스·링크프라이스(네이버 제외) 키워드 매칭 + 레퍼럴 확인/변환
    from dealbot.dashboard.dealreel import list_selectable_deals

    tokens = [t.lower() for t in re.findall(r"[가-힣a-zA-Z0-9]{2,}", kw)]
    lp_provider = (getattr(getattr(bot, "link_router", None), "providers", None) or {}).get("linkprice")
    reg_shops = getattr(bot, "registry", None)
    best: tuple[int, dict[str, Any]] | None = None

    for d in list_selectable_deals(bot, limit=50):
        shop = str(d.get("shop") or "").lower()
        mall = str(d.get("mall") or "")
        if shop == "naver" or "네이버" in mall:
            continue
        title = str(d.get("title") or "")
        title_low = title.lower()
        hits = sum(1 for t in tokens if t in title_low)
        if tokens and hits == 0:
            continue
        if int(d.get("price") or 0) <= 0:
            saw_price = True
            continue
        if not categories_compatible(eff_cat, title, str(d.get("category") or ""), video_kw=kw):
            saw_mismatch = True
            continue

        link_url = str(d.get("link_url") or "").strip()
        ok_ref, prov = ig_dm.check_owner_referral(link_url, shop=shop, mall=mall)
        dl_rate_limited = False

        # B갈래 쿠팡 딜도 레퍼럴이 없으면 coupang.deeplink 로 변환 시도
        if not ok_ref and shop == "coupang" and coupang is not None and hasattr(coupang, "deeplink"):
            cp_src = _coupang_product_url(link_url, str(d.get("product_id") or ""))
            if cp_src:
                try:
                    dl = await coupang.deeplink([cp_src])
                    if dl and getattr(dl[0], "shorten_url", ""):
                        cand_url = str(dl[0].shorten_url).strip()
                        ok_ref, prov = ig_dm.check_owner_referral(cand_url, shop="coupang", mall="쿠팡")
                        if ok_ref:
                            link_url = cand_url
                except CoupangRateLimited as exc:
                    log.warning("reel_finder: B-branch coupang deeplink rate-limited (%s): %s", cp_src, exc)
                    saw_budget = True
                    dl_rate_limited = True
                    ok_ref = False
                except Exception as exc:  # noqa: BLE001
                    log.warning("reel_finder: B-branch coupang deeplink failed (%s): %s", cp_src, exc)
                    ok_ref = False

        if not ok_ref and lp_provider is not None and reg_shops is not None:
            s_obj = reg_shops.get(shop)
            if s_obj is not None and s_obj.provider == "linkprice" and link_url.startswith("https://"):
                try:
                    converted = await lp_provider.convert(link_url)
                    ok_ref, prov = ig_dm.check_owner_referral(converted, shop=shop, mall=mall)
                    if ok_ref:
                        link_url = converted
                except Exception as exc:  # noqa: BLE001
                    log.warning("reel_finder: linkprice convert failed (%s): %s", shop, exc)
                    ok_ref = False
        if not ok_ref:
            if not dl_rate_limited:
                saw_referral = True
            continue
        matched = {**d, "link_url": link_url, "referral_provider": prov, "topic_kind": topic_kind}
        if best is None or hits > best[0]:
            best = (hits, matched)

    if best is not None:
        return (best[1], "") if return_detail else best[1]

    if saw_referral:
        reason = "referral"
    elif saw_mismatch:
        reason = "mismatch"
    elif saw_price:
        reason = "price"
    elif saw_budget:
        reason = "budget"
    else:
        reason = "zero"
    return (None, reason) if return_detail else None


# ------------------------------------------------------------------ 3) 사전 자동 검사 (7항목 — 하나라도 틀리면 안 올림)
def video_fingerprint(video_path: Path | None = None, *, source_video_id: str = "", mp4_url: str = "") -> str:
    if video_path is not None and video_path.is_file():
        h = hashlib.sha256()
        with video_path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return "sha256:" + h.hexdigest()[:24]
    if source_video_id:
        return "vid:" + str(source_video_id).strip()
    if mp4_url:
        return "url:" + hashlib.sha256(mp4_url.encode("utf-8")).hexdigest()[:24]
    return ""


def _load_fingerprints(db: Any) -> set[str]:
    raw = db.kv_get(KV_FINGERPRINTS)
    if not raw:
        return set()
    try:
        arr = json.loads(raw)
    except ValueError:
        return set()
    return {str(x) for x in arr} if isinstance(arr, list) else set()


def record_published_fingerprint(db: Any, *fps: str) -> None:
    cur = list(_load_fingerprints(db))
    for fp in fps:
        s = str(fp or "").strip()
        if s and s not in cur:
            cur.append(s)
    db.kv_set(KV_FINGERPRINTS, json.dumps(cur[-500:], ensure_ascii=False))


def pre_publish_qc(
    *,
    db: Any,
    deal: dict[str, Any],
    caption: str,
    source_credit: str,
    video_mode: str,
    shorts_res: dict[str, Any] | None = None,
    duration_sec: float = 0.0,
    width: int = 0,
    height: int = 0,
    fingerprint: str = "",
    source_video_id: str = "",
    reported_sources: dict[str, Any] | None = None,
) -> tuple[bool, list[str]]:
    """발행 전 7항목 자동 검사 — 하나라도 틀리면 (False, problems) 로 발행을 막는다."""
    from dealbot.dashboard.dealreel import credit_key

    problems: list[str] = []
    res = shorts_res or {}
    qc = res.get("qc") if isinstance(res.get("qc"), dict) else {}
    probe = qc.get("probe") if isinstance(qc.get("probe"), dict) else {}

    # 1) 사진 릴스 금지 (영상만 올림)
    if str(video_mode or "").lower() == "photo":
        problems.append("사진 릴스는 중단됨(영상만 허용)")

    # 2) 주인 레퍼럴 링크 필수 (네이버 제외)
    ok_ref, ref_msg = ig_dm.check_owner_referral(
        deal.get("link_url"),
        shop=str(deal.get("shop") or ""),
        mall=str(deal.get("mall") or ""),
        topic_kind=str(deal.get("topic_kind") or "hotdeal"),
    )
    if not ok_ref:
        problems.append(f"레퍼럴 없음: {ref_msg}")

    # 3) 자막 가격 == 실제 가격
    actual_price = int(deal.get("price") or 0)
    expected_won = f"{actual_price:,}원" if actual_price > 0 else ""
    rendered_price = str(res.get("rendered_price") or "").strip()
    if actual_price <= 0:
        problems.append("실제 상품 가격이 0원 이하")
    elif rendered_price and rendered_price != expected_won:
        problems.append(f"자막 가격 불일치({rendered_price} != {expected_won})")
    if expected_won and expected_won not in str(caption or ""):
        problems.append(f"캡션에 실제 가격({expected_won}) 누락")

    # 4) 광고 표시 필수
    disc = str(deal.get("disclosure") or "")
    first_line = (str(caption or "").splitlines() or [""])[0]
    if "광고" not in disc or "광고" not in first_line:
        problems.append("광고 표시 누락")

    # 5) 출처 표시 필수 (퍼온/외부 영상) + 저작권 신고 출처 차단
    ck = credit_key(source_credit)
    if not ck:
        problems.append("영상 출처 표시 누락")
    elif reported_sources and ck in reported_sources:
        problems.append(f"저작권 신고·삭제된 출처({source_credit}) 재사용 금지")

    # 6) 화질(720p 이상) · 길이(7~30초) · 쇼츠 QC 통과
    w = int(width or probe.get("width") or res.get("width") or 0)
    h = int(height or probe.get("height") or res.get("height") or 0)
    if (w or h) and min(w, h) < MIN_VIDEO_HEIGHT:
        problems.append(f"화질 미달({w}x{h} < 720p)")
    dur = float(duration_sec or probe.get("duration_sec") or res.get("duration_sec") or 0.0)
    if dur < MIN_DURATION_SEC or dur > MAX_DURATION_SEC:
        problems.append(f"영상 길이 벗어남({dur:.1f}초, 기준 {int(MIN_DURATION_SEC)}~{int(MAX_DURATION_SEC)}초)")
    if qc and qc.get("ok") is False:
        qerrs = qc.get("problems") or qc.get("errors") or ["쇼츠 QC 불합격"]
        problems.append("쇼츠 QC 실패: " + "; ".join(str(e) for e in qerrs[:3]))

    # 7) 같은 영상 중복 아님
    seen = _load_fingerprints(db)
    if fingerprint and fingerprint in seen:
        problems.append("이미 올린 영상과 중복됨")
    if source_video_id and f"vid:{source_video_id}" in seen:
        problems.append(f"이미 올린 원본 영상({source_video_id})과 중복됨")

    return len(problems) == 0, problems


# ------------------------------------------------------------------ 4) ① 완전 자동 갈래 (합법 무료/공식 영상만)
async def fetch_legal_stock_video(
    keyword: str,
    *,
    pexels_key: str | None = None,
    pixabay_key: str | None = None,
    http: httpx.AsyncClient | None = None,
) -> dict[str, Any] | None:
    """상업 이용 무료 영상 API(Pexels · Pixabay)에서 720p+ · 7~30초 합법 공개 mp4 를 찾는다."""
    px_key = (pexels_key if pexels_key is not None else os.environ.get("PEXELS_API_KEY") or "").strip()
    pb_key = (pixabay_key if pixabay_key is not None else os.environ.get("PIXABAY_API_KEY") or "").strip()
    if not px_key and not pb_key:
        return None

    owns_client = http is None
    client = http or httpx.AsyncClient(timeout=15.0)
    try:
        if px_key:
            r = await client.get(
                "https://api.pexels.com/videos/search",
                headers={"Authorization": px_key},
                params={"query": keyword, "orientation": "portrait", "per_page": 6},
            )
            if r.status_code == 200:
                for v in (r.json() or {}).get("videos") or []:
                    dur = float(v.get("duration") or 0)
                    if not (MIN_DURATION_SEC <= dur <= MAX_DURATION_SEC):
                        continue
                    files = [
                        vf for vf in (v.get("video_files") or [])
                        if str(vf.get("file_type") or "") == "video/mp4"
                        and min(int(vf.get("width") or 0), int(vf.get("height") or 0)) >= MIN_VIDEO_HEIGHT
                        and str(vf.get("link") or "").startswith("https://")
                    ]
                    if not files:
                        continue
                    files.sort(key=lambda x: int(x.get("height") or 0), reverse=True)
                    best = files[0]
                    user = (v.get("user") or {}).get("name") or "Pexels"
                    return {
                        "video_url": best["link"],
                        "source_credit": f"Pexels/{user}",
                        "source_video_id": f"pexels_{v.get('id')}",
                        "width": int(best.get("width") or 1080),
                        "height": int(best.get("height") or 1920),
                        "duration_sec": dur,
                        "quality_score": 78.0 if int(best.get("height") or 0) >= 1080 else 68.0,
                        "license": "pexels_commercial_free",
                    }

        if pb_key:
            r = await client.get(
                "https://pixabay.com/api/videos/",
                params={"key": pb_key, "q": keyword, "per_page": 6, "safesearch": "true"},
            )
            if r.status_code == 200:
                for hit in (r.json() or {}).get("hits") or []:
                    dur = float(hit.get("duration") or 0)
                    if not (MIN_DURATION_SEC <= dur <= MAX_DURATION_SEC):
                        continue
                    vids = hit.get("videos") or {}
                    chosen = vids.get("large") or vids.get("medium") or {}
                    url = str(chosen.get("url") or "")
                    w, h = int(chosen.get("width") or 0), int(chosen.get("height") or 0)
                    if url.startswith("https://") and min(w, h) >= MIN_VIDEO_HEIGHT:
                        user = str(hit.get("user") or "Pixabay")
                        return {
                            "video_url": url,
                            "source_credit": f"Pixabay/{user}",
                            "source_video_id": f"pixabay_{hit.get('id')}",
                            "width": w,
                            "height": h,
                            "duration_sec": dur,
                            "quality_score": 75.0 if min(w, h) >= 1080 else 66.0,
                            "license": "pixabay_commercial_free",
                        }
        return None
    finally:
        if owns_client:
            await client.aclose()


def list_official_videos(db: Any) -> list[dict[str, Any]]:
    """브랜드가 다운로드를 허락한 공식 영상 목록(brand_authorized=True 인 것만)."""
    raw = db.kv_get(KV_OFFICIAL_VIDEOS)
    if not raw:
        return []
    try:
        arr = json.loads(raw)
    except ValueError:
        return []
    return [x for x in arr if isinstance(x, dict) and x.get("brand_authorized") and str(x.get("video_url") or "").startswith("https://")] if isinstance(arr, list) else []


# ------------------------------------------------------------------ 5) 후보 저장소 & 자동 매칭
def load_candidates(db: Any) -> list[dict[str, Any]]:
    raw = db.kv_get(KV_CANDIDATES)
    if not raw:
        return []
    try:
        arr = json.loads(raw)
    except ValueError:
        return []
    return arr if isinstance(arr, list) else []


def save_candidates(db: Any, items: list[dict[str, Any]]) -> None:
    db.kv_set(KV_CANDIDATES, json.dumps(items[:MAX_CANDIDATES], ensure_ascii=False))


def mark_last_opened_candidate(db: Any, candidate_id: str) -> None:
    cid = str(candidate_id or "").strip()
    if cid:
        db.kv_set(KV_LAST_OPENED, json.dumps({"id": cid, "at": datetime.now(UTC).isoformat(timespec="seconds")}))


def match_shared_to_candidate(
    db: Any,
    *,
    candidate_id: str = "",
    title: str = "",
    text: str = "",
    url: str = "",
) -> dict[str, Any] | None:
    """PWA Web Share Target 으로 영상이 들어왔을 때 가장 잘 맞는 대기 후보에 자동 연결한다."""
    cands = [c for c in load_candidates(db) if c.get("status") in ("pending", "failed")]
    if not cands:
        return None
    if candidate_id:
        hit = next((c for c in cands if c.get("id") == candidate_id), None)
        if hit is not None:
            return hit

    blob = f"{title} {text} {url}".lower()
    # 1) video_id 나 출처 핸들 직접 매칭
    for c in cands:
        vid = str(c.get("video_id") or "").lower()
        if vid and vid in blob:
            return c
        src = str(c.get("source_credit") or "").lstrip("@").lower()
        if src and len(src) >= 3 and src in blob:
            return c

    # 2) 직전에 주인이 '원본 열기' 를 누른 후보(갤러리에서 파일만 공유할 때 가장 정확)
    raw_last = db.kv_get(KV_LAST_OPENED)
    if raw_last:
        try:
            lo = json.loads(raw_last)
            hit = next((c for c in cands if c.get("id") == lo.get("id")), None)
            if hit is not None:
                return hit
        except ValueError:
            pass

    # 3) 제목 토큰 겹침 매칭
    if blob.strip():
        best: tuple[int, dict[str, Any]] | None = None
        for c in cands:
            words = [w for w in re.findall(r"[가-힣a-z0-9]{2,}", str(c.get("title") or "").lower())]
            score = sum(1 for w in words if w in blob)
            if score > 0 and (best is None or score > best[0]):
                best = (score, c)
        if best is not None:
            return best[1]

    # 4) 최근 점수가 가장 높은 대기 후보
    return cands[0]


def format_drop_reasons(drop_reasons: dict[str, int]) -> str:
    """탈락 이유 5종(예산·0건·가격·레퍼럴·불일치) 요약 문자열."""
    parts = [
        f"{DROP_REASON_LABELS[k]} {int(drop_reasons.get(k) or 0)}"
        for k in DROP_REASON_ORDER
        if int(drop_reasons.get(k) or 0) > 0
    ]
    return " · ".join(parts) if parts else "없음"


def load_last_find_summary(db: Any) -> dict[str, Any] | None:
    if db is None:
        return None
    raw = db.kv_get(KV_LAST_FIND_SUMMARY)
    if not raw:
        return None
    try:
        doc = json.loads(raw)
    except ValueError:
        return None
    return doc if isinstance(doc, dict) else None


async def _call_matcher(
    matcher: Callable[..., Any],
    bot: Any,
    kw: str,
    *,
    video_category: str,
    run_budget: dict[str, int],
    per_find_cap: int,
    daily_cap: int,
    now: datetime | None,
) -> tuple[dict[str, Any] | None, str]:
    if matcher is match_product_and_referral or _search_accepts_kw(matcher, "return_detail"):
        res = await matcher(
            bot,
            kw,
            video_category=video_category,
            run_budget=run_budget,
            per_find_cap=per_find_cap,
            daily_cap=daily_cap,
            now=now,
            return_detail=True,
        )
    else:
        res = await matcher(bot, kw)
    if isinstance(res, tuple) and len(res) == 2:
        deal, reason = res
        return (deal if isinstance(deal, dict) else None), str(reason or ("zero" if deal is None else ""))
    if isinstance(res, dict):
        return res, ""
    return None, "zero"


async def refresh_candidates(
    bot: Any,
    *,
    youtube_fetch_fn: Callable[..., Any] | None = None,
    match_fn: Callable[..., Any] | None = None,
    llm_asker: Any = None,
    reported_sources: dict[str, Any] | None = None,
    per_find_cap: int = REEL_SEARCH_PER_FIND_CAP,
    daily_cap: int = REEL_SEARCH_DAILY_CAP,
    now: datetime | None = None,
) -> dict[str, Any]:
    """유튜브 공식 API 후보 탐색 → 경량 LLM 검색어+종류 → 쿠팡(kind='reel', 하루8회·7일캐시)/DB 매칭 →
    예산 초과 후보는 'waiting'(대기), 나머지는 탈락 이유 5종(예산·0건·가격·레퍼럴·불일치)으로 집계."""
    from dealbot.dashboard.dealreel import credit_key

    fetcher = youtube_fetch_fn or fetch_youtube_viral_shorts
    matcher = match_fn or match_product_and_referral
    raw_videos = await fetcher()

    existing_all = load_candidates(bot.db)
    waiting_prev = [c for c in existing_all if c.get("status") == "waiting"]
    kept_existing = [c for c in existing_all if c.get("status") != "waiting"]
    seen_vids = {str(c.get("video_id") or "") for c in kept_existing}
    published_fps = _load_fingerprints(bot.db)
    rep = reported_sources or {}

    added: list[dict[str, Any]] = []
    still_waiting: list[dict[str, Any]] = []
    drop_reasons: dict[str, int] = {k: 0 for k in DROP_REASON_ORDER}
    dropped_no_ref = 0
    dropped_reported = 0
    run_budget: dict[str, int] = {"used": 0, "cache_hits": 0}
    now_dt = now or datetime.now(UTC)
    now_iso = now_dt.isoformat(timespec="seconds")
    tz_name = str(getattr(getattr(getattr(bot, "settings", None), "app", None), "timezone", None) or "Asia/Seoul")

    # 이전에 예산으로 대기(waiting)해 둔 후보를 먼저 다시 연결하고, 새 유튜브 후보를 이어서 처리
    work_items: list[tuple[dict[str, Any], bool]] = []
    waiting_vids: set[str] = set()
    for wc in sorted(waiting_prev, key=lambda c: -float(c.get("score") or 0)):
        wvid = str(wc.get("video_id") or "").strip()
        if wvid and wvid not in seen_vids and f"vid:{wvid}" not in published_fps:
            work_items.append((wc, True))
            waiting_vids.add(wvid)
    for v in raw_videos or []:
        vid = str(v.get("video_id") or "").strip()
        if not vid or vid in seen_vids or vid in waiting_vids or f"vid:{vid}" in published_fps:
            continue
        work_items.append((v, False))

    for v, is_resumed in work_items:
        vid = str(v.get("video_id") or "").strip()
        ck = credit_key(str(v.get("source_credit") or ""))
        if ck and ck in rep:
            dropped_reported += 1
            continue

        title_s = str(v.get("title") or "")
        desc_s = str(v.get("description") or "")
        preset_kw = str(v.get("keyword") or "").strip()
        preset_cat = str(v.get("video_category") or "").strip().lower()

        if preset_kw and is_resumed and not _is_vague_keyword(preset_kw):
            kw = preset_kw
            video_cat = preset_cat if preset_cat in PRODUCT_CATEGORIES else classify_product_category(kw)
        else:
            llm_kw, llm_cat = await extract_product_query_and_category(
                title_s,
                desc_s,
                db=bot.db,
                video_id=vid,
                llm_asker=llm_asker,
                now=now_dt,
            )
            if llm_kw and not _is_vague_keyword(llm_kw):
                kw, video_cat = llm_kw, llm_cat
            elif preset_kw and not _is_vague_keyword(preset_kw):
                kw = preset_kw
                video_cat = preset_cat if preset_cat in PRODUCT_CATEGORIES else classify_product_category(preset_kw)
            else:
                kw, video_cat = "", "other"

        if not kw:
            drop_reasons["zero"] += 1
            dropped_no_ref += 1
            continue

        deal, reason = await _call_matcher(
            matcher,
            bot,
            kw,
            video_category=video_cat,
            run_budget=run_budget,
            per_find_cap=per_find_cap,
            daily_cap=daily_cap,
            now=now_dt,
        )

        if not deal:
            rkey = reason if reason in drop_reasons else "zero"
            drop_reasons[rkey] += 1
            if rkey == "budget":
                # 예산 초과 후보는 버리지 않고 '대기(waiting)'로 저장해 다음 찾기 때 이어서 연결
                still_waiting.append({
                    "id": str(v.get("id") or f"rc_{secrets.token_hex(5)}"),
                    "video_id": vid,
                    "platform": str(v.get("platform") or "youtube"),
                    "title": title_s[:100],
                    "description": desc_s[:240],
                    "channel_title": str(v.get("channel_title") or "")[:60],
                    "source_credit": str(v.get("source_credit") or v.get("channel_title") or "")[:40],
                    "thumbnail_url": str(v.get("thumbnail_url") or ""),
                    "source_url": str(v.get("source_url") or ""),
                    "views": int(v.get("views") or 0),
                    "likes": int(v.get("likes") or 0),
                    "comments": int(v.get("comments") or 0),
                    "days_old": float(v.get("days_old") or 0),
                    "region": str(v.get("region") or "global"),
                    "score": float(v.get("score") or 0),
                    "duration_sec": float(v.get("duration_sec") or 15.0),
                    "keyword": kw,
                    "video_category": video_cat,
                    "deal": None,
                    "has_referral": False,
                    "status": "waiting",
                    "created_at": str(v.get("created_at") or now_iso),
                    "note": "검색 예산 대기 — 다음 찾기 때 자동 연결",
                })
                seen_vids.add(vid)
            else:
                dropped_no_ref += 1
            continue

        ok_ref, ref_prov = ig_dm.check_owner_referral(
            deal.get("link_url"),
            shop=str(deal.get("shop") or ""),
            mall=str(deal.get("mall") or ""),
        )
        if not ok_ref:
            drop_reasons["referral"] += 1
            dropped_no_ref += 1
            continue

        cand = {
            "id": str(v.get("id") or f"rc_{secrets.token_hex(5)}"),
            "video_id": vid,
            "platform": str(v.get("platform") or "youtube"),
            "title": title_s[:100],
            "channel_title": str(v.get("channel_title") or "")[:60],
            "source_credit": str(v.get("source_credit") or v.get("channel_title") or "")[:40],
            "thumbnail_url": str(v.get("thumbnail_url") or ""),
            "source_url": str(v.get("source_url") or ""),
            "views": int(v.get("views") or 0),
            "likes": int(v.get("likes") or 0),
            "comments": int(v.get("comments") or 0),
            "days_old": float(v.get("days_old") or 0),
            "region": str(v.get("region") or "global"),
            "score": float(v.get("score") or 0),
            "duration_sec": float(v.get("duration_sec") or 15.0),
            "keyword": kw,
            "video_category": video_cat,
            "deal": {**deal, "referral_provider": ref_prov},
            "has_referral": True,
            "status": "pending",
            "created_at": str(v.get("created_at") or now_iso),
            "note": "",
        }
        added.append(cand)
        seen_vids.add(vid)

    merged = added + kept_existing + still_waiting
    _status_ord = {"pending": 0, "waiting": 1, "failed": 2}
    merged.sort(key=lambda c: (_status_ord.get(str(c.get("status") or ""), 3), -float(c.get("score") or 0)))
    save_candidates(bot.db, merged)

    reason_summary = format_drop_reasons(drop_reasons)
    daily_used_now = _daily_search_used(bot.db, tz_name=tz_name, now=now_dt)
    dropped_total = sum(v for k, v in drop_reasons.items() if k != "budget")
    summary_parts = [f"추가 {len(added)}개"]
    if still_waiting:
        summary_parts.append(f"대기 {len(still_waiting)}개")
    if dropped_total or drop_reasons["budget"]:
        summary_parts.append(f"사유({reason_summary})")
    if run_budget["cache_hits"]:
        summary_parts.append(f"캐시 {run_budget['cache_hits']}")
    summary_line = " · ".join(summary_parts)

    summary_doc = {
        "at": now_iso,
        "found": len(raw_videos or []),
        "added": len(added),
        "waiting": len(still_waiting),
        "dropped_no_referral": dropped_no_ref,
        "dropped_reported": dropped_reported,
        "drop_reasons": drop_reasons,
        "reason_summary": reason_summary,
        "text": summary_line,
        "search_budget": {
            "daily_used": daily_used_now,
            "daily_cap": daily_cap,
            "run_used": run_budget["used"],
            "run_cap": per_find_cap,
            "cache_hits": run_budget["cache_hits"],
        },
    }
    try:
        bot.db.kv_set(KV_LAST_FIND_SUMMARY, json.dumps(summary_doc, ensure_ascii=False))
    except Exception as exc:  # noqa: BLE001
        log.warning("reel_finder: last find summary save failed: %s", exc)

    return {
        "ok": True,
        "found": len(raw_videos or []),
        "added": len(added),
        "waiting": len(still_waiting),
        "dropped_no_referral": dropped_no_ref,
        "dropped_reported": dropped_reported,
        "drop_reasons": drop_reasons,
        "reason_summary": reason_summary,
        "summary_text": summary_line,
        "search_budget": summary_doc["search_budget"],
        "candidates": merged[:30],
    }


# ------------------------------------------------------------------ 6) 저녁 하루 요약 한 줄
def evening_reel_summary_line(
    db: Any,
    *,
    tz_name: str = "Asia/Seoul",
    now: datetime | None = None,
    only_if_active: bool = False,
) -> str:
    """저녁 하루 요약 한 줄: 올린 릴스·DM 보낸 수·클릭."""
    from dealbot.dashboard.dealreel import DealReelDesk

    tz = ZoneInfo(tz_name)
    now_local = (now or datetime.now(UTC)).astimezone(tz)
    today_str = now_local.strftime("%Y-%m-%d")

    raw_doc = db.kv_get(DealReelDesk.KV_KEY)
    reels: list[dict[str, Any]] = []
    if raw_doc:
        try:
            reels = list((json.loads(raw_doc) or {}).get("reels") or [])
        except ValueError:
            reels = []

    pub_today = []
    for r in reels:
        if r.get("status") != "published":
            continue
        pat = str(r.get("published_at") or "")
        if not pat:
            continue
        try:
            dt = datetime.fromisoformat(pat.replace("Z", "+00:00")).astimezone(tz)
            if dt.strftime("%Y-%m-%d") == today_str:
                pub_today.append(r)
        except ValueError:
            continue

    dm_st = ig_dm.daily_dm_stats(db, tz_name=tz_name, now=now)
    if only_if_active and not pub_today and dm_st["dm_sent"] == 0 and dm_st["clicks"] == 0:
        return ""
    auto_n = sum(1 for r in pub_today if r.get("track") == "auto")
    share_n = len(pub_today) - auto_n
    detail = f" (자동 {auto_n} · 공유 {share_n})" if pub_today else ""
    return f"오늘 릴스 {len(pub_today)}편 올림{detail} · DM {dm_st['dm_sent']}건 · 클릭 {dm_st['clicks']}회"


async def tick(bot: Any) -> list[str]:
    """dashboard_loop 1분 주기에서 호출: 매일 1회 후보 발굴 + 설정 시 완전 자동 갈래 실행."""
    ran: list[str] = []
    desk = getattr(getattr(getattr(bot, "dashboard", None), "api", None), "dealreel", None)
    if desk is None:
        return ran

    tz = ZoneInfo(bot.settings.app.timezone)
    now_local = datetime.now(UTC).astimezone(tz)
    today_str = now_local.strftime("%Y-%m-%d")

    # 1) 매일 1회 유튜브 공식 API 후보 발굴 (YOUTUBE_API_KEY 설정 시, 오전 08시 이후)
    if os.environ.get("YOUTUBE_API_KEY", "").strip() and now_local.hour >= 8:
        if bot.db.kv_get(KV_LAST_FIND_DAY) != today_str:
            res = await desk.find_candidates()
            bot.db.kv_set(KV_LAST_FIND_DAY, today_str)
            if res.get("added"):
                ran.append(f"reel_find:{res['added']}")

    # 2) ① 완전 자동 갈래 (Pexels/Pixabay 키 또는 브랜드 공식 영상이 있을 때, 6시간 간격 체크 — 퀄리티 미달 시 미발행)
    if (os.environ.get("PEXELS_API_KEY", "").strip() or os.environ.get("PIXABAY_API_KEY", "").strip() or list_official_videos(bot.db)) and 9 <= now_local.hour <= 21:
        last_raw = bot.db.kv_get(KV_LAST_AUTO_AT)
        due = True
        if last_raw:
            try:
                due = (datetime.now(UTC) - datetime.fromisoformat(last_raw)) >= timedelta(hours=6)
            except ValueError:
                due = True
        if due:
            bot.db.kv_set(KV_LAST_AUTO_AT, datetime.now(UTC).isoformat(timespec="seconds"))
            auto_res = await desk.run_auto_legal()
            if auto_res.get("published"):
                ran.append(f"reel_auto:{auto_res.get('reel_id', '')}")
    return ran
