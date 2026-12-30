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

import asyncio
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
from dealbot.dashboard import reel_pick as _reel_pick
from dealbot.llm_json import JsonAsker, LLMError
from dealbot.models import Product
from dealbot.publisher import ig_dm

log = logging.getLogger(__name__)

KV_CANDIDATES = "dealreel:candidates"
KV_LAST_OPENED = "dealreel:last_opened_candidate"
KV_FINGERPRINTS = "dealreel:published_fingerprints"
KV_OFFICIAL_VIDEOS = "dealreel:official_videos"
KV_LAST_FIND_DAY = "dealreel:last_find_day"
KV_LAST_WAITING_RETRY_AT = "dealreel:last_waiting_retry_at"
KV_LAST_AUTO_AT = "dealreel:last_auto_at"
KV_REEL_SEARCH_DAILY = "dealreel:search_daily"
KV_REEL_SEARCH_CACHE = "dealreel:search_cache"
KV_REEL_KW_CACHE = "dealreel:kw_cache"
KV_LAST_FIND_SUMMARY = "dealreel:last_find_summary"
KV_CHANNEL_INFO = "dealreel:channel_info"  # 유튜브 채널 국가·구독자 (channels.list 1회 = 1 unit · 14일 캐시)
CHANNEL_INFO_TTL_SEC = 14 * 86400
CHANNEL_INFO_MAX = 800
YT_GLOBAL_REGION = "US"  # 영어 검색은 미국 기준 결과로 (regionCode — 채널 국가 거르기는 reel_pick.source_check)

REEL_SEARCH_KIND = "reel"
REEL_SEARCH_DAILY_CAP = 8
REEL_SEARCH_PER_FIND_CAP = 3  # 시간당 reel 상한(CoupangConfig.reel_search_per_hour=3) 이하로 맞춤
REEL_DEEPLINK_PER_FIND_CAP = 2  # 찾기 1회당 coupang.deeplink 최대 2회 (본 발행 예약 몫 보호)
REEL_KW_LLM_PER_FIND_CAP = 6  # 찾기 1회당 검색어 LLM 호출 최대 6회
WAITING_RETRY_OFFPEAK_MINUTES = 20  # 00~07시 KST 한가한 시간대 대기 후보 우선 재시도 간격
WAITING_RETRY_INTERVAL_MINUTES = 60  # 평시 대기 후보 자동 재시도 간격 (공용 몫이 완전히 비면 15분 뒤 바로 가능)
WAITING_RETRY_IDLE_MINUTES = 15
REEL_SEARCH_CACHE_TTL_SEC = 7 * 86400
REEL_SEARCH_CACHE_MAX = 200
REEL_KW_TASK = "reel_kw"
REEL_VERIFY_TASK = "reel_verify"
HOUSEHOLD_MAX_PRICE_WON = 100_000
HOUSEHOLD_CATEGORIES: frozenset[str] = frozenset({
    "kitchen",
    "cleaning",
    "storage",
    "lighting",
    "climate",
    "bath",
    "beauty",
    "pet",
    "car",
})

DROP_REASON_ORDER: tuple[str, ...] = ("compilation", "source", "budget", "zero", "price", "referral", "mismatch")
DROP_REASON_LABELS: dict[str, str] = {
    "compilation": "모음 영상",
    "source": "출처 채널",
    "budget": "예산",
    "zero": "0건",
    "price": "가격",
    "referral": "레퍼럴",
    "mismatch": "불일치",
}

_IMAGE_URL_EXT_RE = re.compile(r"\.(?:jpe?g|png|webp|gif|bmp|svg|avif)(?:[?#].*)?$", re.IGNORECASE)
_PHOTO_ONLY_MODES: frozenset[str] = frozenset({"photo", "image", "still", "photo_only", "auto_motion", "slideshow"})


def looks_like_image_url(url: str) -> bool:
    """주소가 정지 사진 파일(.jpg/.png/.webp 등)을 직접 가리키면 True."""
    u = str(url or "").strip()
    if not u:
        return False
    return bool(_IMAGE_URL_EXT_RE.search(u))


def has_candidate_video(item: dict[str, Any] | None) -> bool:
    """주인 12/15 결정: 영상이 실제로 있는 후보만 통과(사진만 있는 상품은 릴스 후보로 올리지 않음)."""
    if not isinstance(item, dict):
        return False
    if item.get("photo_only") is True or item.get("has_video") is False:
        return False
    for k in ("video_mode", "media_type", "media_kind"):
        val = str(item.get(k) or "").strip().lower()
        if val in _PHOTO_ONLY_MODES:
            return False
    src_url = str(item.get("source_url") or item.get("video_url") or "").strip()
    if not src_url.startswith(("http://", "https://")):
        return False
    if looks_like_image_url(src_url):
        return False
    return True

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

# 해외 바이럴 우선 + 국내 실용/신박템 단일 상품 검색어 (YouTube Data API v3 공식 검색만 · 모음 영상 키워드 제외)
# 주인 12/25 14:2x: 짜증 하나를 푸는 물건 · 3초 안에 보이는 효과 · 깨끗한 공식·사용 영상 쪽으로 (demo·how to use·사용법)
GLOBAL_VIRAL_QUERIES: tuple[str, ...] = (
    "electric spin scrubber demo",
    "lint remover before and after",
    "vegetable chopper how to use",
    "oil sprayer how to use",
    "cable organizer how to use",
    "motion sensor light demo",
    "label maker how to use",
)
KR_VIRAL_QUERIES: tuple[str, ...] = (
    "전동 청소솔 사용법",
    "보풀제거기 전후",
    "야채 다지기 사용법",
    "무선 센서등 설치",
    "선정리 홀더 사용법",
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
    "신박템", "신박한", "필수템", "자취", "쿠팡", "신상", "아이템", "제품", "물건", "인기", "바이럴",
}

# 상품명 기반 구체(강한) 단서 — 모든 칸을 비교해 가장 길고 구체적인 단서가 이김 (순서 의존 금지)
# '거치대·홀더·컵·선반'처럼 여러 칸에 걸치는 낱말은 아래 _CATEGORY_WEAK_CUES 로 분리.
_CATEGORY_NAME_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("cleaning", ("전동 청소솔", "청소솔", "청소기", "스팀다리미", "보풀제거기", "보풀 제거기", "돌돌이", "테이프클리너", "물걸레", "밀대", "스퀴지", "세탁망", "청소브러시", "청소 브러시", "세척솔")),
    ("lighting", ("무선 센서등", "센서등", "무드등", "나이트라이트", "스탠드조명", "취침등", "랜턴", "조명등", "led등", "led 등", "전구")),
    ("climate", ("넥밴드 선풍기", "선풍기", "가습기", "제습기", "온풍기", "히터", "공기청정기", "냉풍기", "넥밴드")),
    ("tech", ("감열 라벨 프린터", "미니 포토 프린터", "라벨프린터", "프린터", "라벨기", "보조배터리", "무선충전기", "충전기", "맥세이프", "스마트플러그", "스마트 플러그", "키보드", "마우스", "이어폰", "스피커", "삼각대", "카메라", "어댑터", "멀티탭", "허브", "ssd", "usb")),
    ("bath", ("자동 손세정기", "손세정기", "디스펜서", "샤워헤드", "샤워기", "칫솔", "치약", "면도기", "헤어드라이기", "헤어드라이어", "드라이기", "드라이어", "고데기", "비누받침", "욕실매트", "수건")),
    ("kitchen", ("곡물 디스펜서", "쌀통", "곡물통", "야채 다지기", "다지기", "채칼", "양념통", "오일스프레이", "오일 스프레이", "진공포장기", "진공 포장기", "믹서기", "블렌더", "텀블러", "보온병", "얼음틀", "수세미", "싱크대", "프라이팬", "냄비", "도마", "식칼", "주방가위", "밀폐용기", "식기건조대", "에어프라이어", "커피머신", "주전자", "국자")),
    ("storage", ("데스크 정리함", "서랍 정리함", "신발 정리대", "선정리 홀더", "케이블홀더", "정리함", "정리대", "수납함", "수납장", "행거", "옷걸이", "신발정리", "서랍정리", "트롤리", "바구니", "선정리")),
    ("beauty", ("화장품", "선크림", "세럼", "로션", "스킨케어", "립스틱", "립밤", "마스크팩", "클렌징", "향수", "메이크업", "화장솜", "퍼프", "헤어에센스", "헤어오일")),
    ("fashion", ("티셔츠", "맨투맨", "후드티", "원피스", "청바지", "슬랙스", "자켓", "패딩", "코트", "운동화", "스니커즈", "슬리퍼", "양말", "모자", "백팩", "지갑", "벨트")),
    ("food", ("샐러드", "닭가슴살", "원두", "과자", "라면", "음료", "초콜릿", "견과류", "영양제", "비타민", "프로틴", "간식", "식품", "김치", "소스")),
    ("pet", ("반려동물", "강아지", "고양이", "캣타워", "배변패드", "리드줄", "애견", "사료")),
    ("car", ("차량용", "자동차", "블랙박스", "와이퍼", "세차", "차량")),
)

# 용도·공간을 못 박는 핵심 단서(다른 구체 단서보다 우선: 예 '차량용 휴대폰 거치대' → car, '싱크대 수세미 거치대' → kitchen)
_DOMAIN_ANCHOR_CUES: dict[str, tuple[str, ...]] = {
    "car": ("차량용", "자동차"),
    "pet": ("반려동물", "강아지", "고양이", "애견"),
    "kitchen": ("싱크대", "양념통", "수세미", "곡물 디스펜서", "곡물통", "쌀통"),
}

# 여러 칸에 걸치는 약한 단서 (강한 단서·쿠팡 카테고리가 전혀 없을 때만 보조 판별)
_CATEGORY_WEAK_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("storage", ("거치대", "홀더", "선반", "파우치")),
    ("kitchen", ("컵",)),
    ("tech", ("휴대폰", "스마트폰", "핸드폰")),
)

_COUPANG_CAT_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("pet", ("반려동물", "애견", "애묘")),
    ("car", ("자동차용품", "차량용품", "차량")),
    ("fashion", ("패션의류", "패션잡화", "여성의류", "남성의류", "신발")),
    ("beauty", ("화장품", "스킨케어", "메이크업", "이미용가전", "헤어기기", "뷰티")),
    ("food", ("신선식품", "가공식품", "건강식품", "식품", "음료")),
    ("kitchen", ("주방용품", "주방가전", "조리도구", "식기")),
    ("cleaning", ("청소용품", "세탁용품", "청소기")),
    ("lighting", ("조명", "스탠드")),
    ("climate", ("계절가전", "선풍기", "가습기", "난방")),
    ("bath", ("욕실용품", "구강", "헤어", "바디")),
    ("storage", ("수납용품", "정리용품", "수납")),
    ("tech", ("가전디지털", "컴퓨터", "휴대폰", "모바일", "디지털", "프린터")),
)

# 실무상 경계가 겹치는 상품 종류 짝 (예: 주방 정리↔수납↔청소, 뷰티↔욕실/이미용, 차량↔전자 거치대)
_COMPATIBLE_CATEGORY_PAIRS: frozenset[frozenset[str]] = frozenset({
    frozenset({"kitchen", "storage"}),
    frozenset({"kitchen", "cleaning"}),
    frozenset({"storage", "cleaning"}),
    frozenset({"beauty", "bath"}),
    frozenset({"tech", "car"}),
    frozenset({"cleaning", "bath"}),
})

# 핵심 물건 이름 추출 시 떼어 낼 수식어·재질·일반 용어
_ITEM_MODIFIER_WORDS: frozenset[str] = frozenset({
    "무선", "유선", "미니", "소형", "대형", "대용량", "휴대용", "휴대", "자동", "전동", "수동",
    "충전식", "충전", "스마트", "감열", "실리콘", "유리", "스텐", "스테인리스", "플라스틱", "원목",
    "자석", "마그네틱", "회전", "회전식", "만능", "초고속", "고속", "강력", "다용도", "벽걸이",
    "접이식", "보냉", "보온", "음이온", "프리미엄", "바이럴", "무지", "세트", "신형", "최신",
    "원터치", "핸디", "데스크", "차량용", "가정용", "주방용", "욕실용", "거치", "정리", "수납",
})
_GENERIC_CONTAINER_WORDS: frozenset[str] = frozenset({
    "거치대", "홀더", "선반", "정리함", "정리대", "수납함", "수납장", "보관함",
    "케이스", "커버", "받침대", "걸이", "트레이", "용기", "파우치",
})

# 여러 물건 모음 영상 판별 패턴 (수집 단계 제외 → 대시보드 '모음 영상')
_COMPILATION_ALWAYS_RE = re.compile(
    r"(?:"
    r"모음(?:집)?|총정리"
    r"|(?:꿀템|살림템|추천템|필수템|아이템|제품|물건)\s*\d+\s*(?:가지|선|종|개)"
    r"|\d+\s*가지\s*(?:꿀템|살림템|추천템|필수템|아이템|제품|물건|추천)?"
    r"|(?:베스트|best|top)\s*(?:[2-9]|[1-9]\d+)"
    r"|\b(?:buys|hauls?|products|gadgets|items)\b"
    r"|(?<!#)\b(?:[2-9]|[1-9]\d+)\s+(?:amazon|tiktok|home|kitchen|viral|cool|useful|best|must[\s-]have)\b"
    r"|(?<!#)\b(?:[2-9]|[1-9]\d+)\s+(?:finds|things|hacks)\b"
    r")",
    re.IGNORECASE,
)
_COMPILATION_FINDS_QUAL_RE = re.compile(
    r"(?:"
    r"\b(?:home|kitchen|useful|best|top|viral|must[\s-]have|my|favorite|fav|random|weird|cool|tiktok)\s+finds\b"
    r"|\bfinds\s+(?:haul|part|vol|list|you\s+need|that|under|compilation|202\d)\b"
    r")",
    re.IGNORECASE,
)
_FINDS_WORD_RE = re.compile(r"\bfinds\b", re.IGNORECASE)

# 도서·책 판별 패턴 (책상·책장·책꽂이 등 가구/수납은 제외)
_BOOK_CAT_KEYWORDS: tuple[str, ...] = ("도서", "서적", "문고", "잡지", "만화", "교재", "참고서", "전자책", "e북", "ebook", "book")
_BOOK_NAME_RE = re.compile(
    r"(?:"
    r"(?:전\s*)?\d+\s*권(?:\s|$|[,.\-\)\]\/~·]|세트|묶음)"
    r"|양장본|단행본|전집|문고판|개정판|초판|화보집|도감|문제집|수험서|도서"
    r"|하드커버|소프트커버|페이퍼백|\b(?:hardcover|softcover|paperback)\b"
    r"|(?:^|\s)(?:[가-힣]{1,6}\s*)?책(?![상장꽂받가갈])(?:\s|$|[,.\-\)\]\/~·]|\d|세트)"
    r")",
    re.IGNORECASE,
)
_HOUSEHOLD_CAT_TEXT_CUES: tuple[str, ...] = ("생활용품", "주방용품", "욕실용품", "수납용품", "청소용품", "세탁용품")
_YT_VID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")

_KW_LLM_SYSTEM = (
    "너는 쇼츠 제품 영상을 보고 한국 쿠팡에서 똑같은 상품을 찾을 검색어를 뽑는 분류기다.\n"
    "영상 제목과 설명에서 핵심 상품 1개를 골라 한국어 쿠팡 검색어 1개(구체 품목명 2~24자)와 상품 종류(category)를 JSON 으로만 답하라.\n"
    "규칙:\n"
    "- '주방 꿀템 정리', '생활 아이디어 용품', '살림템 추천', '바이럴 후드' 같은 막연한 문구 금지.\n"
    "- 반드시 실제 살 수 있는 구체 상품명만(예: '전동 청소솔', '야채 다지기', '감열 미니 프린터', '무선 센서등').\n"
    "- 여러 물건 모음 영상이거나 상품이 뚜렷하지 않으면 keyword 는 빈 문자열, category 는 'other'."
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

_SAME_PROD_SYSTEM = (
    "너는 쇼츠 영상 속 물건과 쿠팡 검색 상품이 실제로 같은 물건인지 판정하는 검수기다.\n"
    "영상 제목·추출 검색어와 쿠팡 상품명·카테고리를 비교해 같은 물건이면 same=true, answer='yes', "
    "다른 물건이거나 애매하면 same=false, answer='no' 로 JSON 만 답하라.\n"
    "예: 회전 곡물 디스펜서 vs 양념통 세트 -> no / 바이럴 후드 vs 무지 후드티 -> no / "
    "회전 곡물 디스펜서 vs 6칸 잡곡 보관함 디스펜서 -> yes."
)
_SAME_PROD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "same": {"type": "boolean"},
        "answer": {"type": "string", "enum": ["yes", "no"]},
    },
    "required": ["same", "answer"],
    "additionalProperties": False,
}

_ISO_DUR_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")
_NOISE_WORDS_RE = re.compile(
    r"\b(?:shorts?|viral|amazon\s+finds?|tiktok\s+made\s+me\s+buy\s+it|must\s+have|part\s*\d+|#\S+|202[4-9]|fyp)\b",
    re.IGNORECASE,
)


def youtube_thumbnail_url(video_id: str, existing: str = "") -> str:
    """유튜브 후보 썸네일 표준 주소(https://i.ytimg.com/vi/<id>/hqdefault.jpg)를 보장한다."""
    cur = str(existing or "").strip()
    if cur.startswith("https://i.ytimg.com/vi/"):
        return cur
    vid = str(video_id or "").strip()
    if _YT_VID_RE.fullmatch(vid):
        return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    return cur


def is_compilation_video(title: str, description: str = "") -> bool:
    """여러 물건 모음 영상(finds/buys/haul/모음/꿀템 N가지/products 등) 여부를 판별한다."""
    blob = f"{title or ''} {description[:240] if description else ''}".strip()
    if not blob:
        return False
    if _COMPILATION_ALWAYS_RE.search(blob):
        return True
    if _FINDS_WORD_RE.search(blob):
        if _COMPILATION_FINDS_QUAL_RE.search(blob):
            return True
        # 단일 구체 상품명(EN_TO_KO_PRODUCT_HINTS) 없이 'finds' 만 있으면 모음 영상으로 제외
        low = blob.lower()
        has_single_product = any(en_key in low for en_key in EN_TO_KO_PRODUCT_HINTS)
        if not has_single_product:
            return True
    return False


def is_book_product(product_name: str, product_category: str = "") -> bool:
    """책·도서 칸이거나 도서 상품(예: '건축 책 3권')인지 판별한다."""
    cat_low = str(product_category or "").strip().lower()
    if cat_low and any(k in cat_low for k in _BOOK_CAT_KEYWORDS):
        return True
    if cat_low and ("책" in cat_low) and not any(x in cat_low for x in ("책상", "책장", "책꽂이")):
        return True
    name = str(product_name or "").strip()
    if name and _BOOK_NAME_RE.search(name):
        return True
    return False


def is_price_unreasonable(video_category: str, price: int, product_category: str = "") -> bool:
    """영상 속 물건이 생활용품인데 상품 가격이 10만원을 넘으면 True(제외)."""
    if int(price or 0) <= HOUSEHOLD_MAX_PRICE_WON:
        return False
    v_cat = str(video_category or "").strip().lower()
    if v_cat in HOUSEHOLD_CATEGORIES:
        return True
    p_cat = str(product_category or "").strip()
    if p_cat and any(cue in p_cat for cue in _HOUSEHOLD_CAT_TEXT_CUES):
        return True
    return False


def parse_iso_duration(iso_dur: str | None) -> float:
    """YouTube ISO-8601 duration('PT18S', 'PT1M5S') → 초."""
    m = _ISO_DUR_RE.match(str(iso_dur or "").strip().upper())
    if not m:
        return 0.0
    h = int(m.group(1) or 0)
    mi = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return float(h * 3600 + mi * 60 + s)


def has_single_product_title(title: str) -> bool:
    """제목이 모음 영상이 아니면서 구체적인 단일 물건 이름을 담고 있는지 판별한다."""
    t = str(title or "").strip()
    if not t or is_compilation_video(t):
        return False
    low = t.lower()
    if any(en_key in low for en_key in EN_TO_KO_PRODUCT_HINTS):
        return True
    if classify_product_category(t) != "other":
        return True
    return False


def score_candidate(
    *,
    views: int,
    likes: int,
    comments: int,
    days_old: float,
    subscribers: int,
    region: str = "global",
    title: str = "",
) -> float:
    """바이럴 점수(0~100): 조회수·반응률(좋아요/댓글)·신선도·채널 대비 터짐·해외 바이럴 가점 + 단일 물건 제목 우선."""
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

    # 6) 제목이 한 물건 이름을 담은 단일 상품 영상 우선 가점 (+8점) · 모음 영상 감점 (-12점)
    title_pts = 0.0
    if title:
        if has_single_product_title(title):
            title_pts = 8.0
        elif is_compilation_video(title):
            title_pts = -12.0

    return round(min(100.0, max(0.0, view_pts + eng_pts + fresh_pts + viral_pts + region_pts + title_pts)), 1)


def rank_score(cand: dict[str, Any]) -> float:
    """후보를 줄 세우는 점수 = 바이럴 점수 + 갈래 가점(주인 12/24 — 주방·정리 · 개당 가격을 아는 먹거리 · 지금 철 문제 · 철 보습).
    순서만 바꾼다 (거르지 않음 · 저장된 score 는 그대로)."""
    from dealbot.dashboard import reel_copy

    return float(cand.get("score") or 0) + reel_copy.rank_boost(cand.get("deal") if isinstance(cand.get("deal"), dict) else {})


def _is_vague_keyword(kw: str) -> bool:
    s = re.sub(r"\s+", " ", str(kw or "")).strip()
    if not s:
        return True
    toks = re.findall(r"[가-힣a-zA-Z0-9]+", s.lower())
    if not toks:
        return True
    return all(t in _VAGUE_KW_WORDS or len(t) <= 1 for t in toks)


def _best_cue_match(
    text: str,
    cue_table: tuple[tuple[str, tuple[str, ...]], ...],
    *,
    anchors: dict[str, tuple[str, ...]] | None = None,
) -> str:
    """모든 칸의 단서를 비교해 가장 길고 구체적인 단서(용도 앵커 > 최장 매치 길이 > 누적 길이)를 고른다."""
    low = re.sub(r"\s+", " ", str(text or "")).strip().lower()
    if not low:
        return ""
    compact = low.replace(" ", "")
    best_cat = ""
    best_score: tuple[int, int, int] = (0, 0, 0)
    for cat, cues in cue_table:
        max_len = 0
        total_len = 0
        has_anchor = 0
        cat_anchors = {a.lower().replace(" ", "") for a in (anchors or {}).get(cat, ())}
        for cue in cues:
            c_low = cue.lower()
            c_comp = c_low.replace(" ", "")
            if c_low in low or c_comp in compact:
                clen = len(c_comp)
                if clen > max_len:
                    max_len = clen
                total_len += clen
                if c_comp in cat_anchors:
                    has_anchor = 1
        if max_len > 0:
            score = (has_anchor, max_len, total_len)
            if score > best_score:
                best_score = score
                best_cat = cat
    return best_cat


def classify_product_category(name: str, category_name: str = "") -> str:
    """상품명과 쿠팡 categoryName 으로 표준 상품 종류(PRODUCT_CATEGORIES)를 판별한다.
    강한 구체 단서(전 칸 최장·앵커 우선) > 쿠팡 카테고리명(전 칸 최장) > 약한 다의 단서 순."""
    strong = _best_cue_match(name, _CATEGORY_NAME_CUES, anchors=_DOMAIN_ANCHOR_CUES)
    if strong:
        return strong
    from_cat = _best_cue_match(category_name, _COUPANG_CAT_CUES)
    if from_cat:
        return from_cat
    weak = _best_cue_match(name, _CATEGORY_WEAK_CUES)
    return weak or "other"


def categories_compatible(
    video_category: str,
    product_name: str,
    product_category: str = "",
    *,
    video_kw: str = "",
    video_title: str = "",
) -> bool:
    """영상 상품의 종류와 연결 상품의 종류가 맞는지 검사 (영상 종류가 other 이거나 다르면 False → 불일치 제외).
    12/28 22:4x: 같은 갈래여도 물건 종류(핸드 청소기 ↔ 바닥 물걸레 기계 등)가 둘 다 잡혔는데 안 겹치면 False."""
    if is_book_product(product_name, product_category):
        return False
    if _reel_pick.types_mismatch(video_title, product_name, "", video_kw):
        return False
    v_cat = str(video_category or "").strip().lower()
    if v_cat not in PRODUCT_CATEGORIES:
        v_cat = "other"
    if v_cat == "other" and video_kw:
        v_cat = classify_product_category(video_kw)
    if v_cat == "other":
        return False

    p_cat = classify_product_category(product_name, product_category)
    if p_cat == v_cat:
        return True
    if frozenset({v_cat, p_cat}) in _COMPATIBLE_CATEGORY_PAIRS:
        return True
    if p_cat == "other":
        # 상품 종류를 못 잡았을 때는 검색어 핵심 물건 낱말이 하나라도 상품명에 들어야 허용
        return has_core_item_token(video_kw, product_name) if video_kw else False
    return False


def extract_core_item_tokens(keyword: str) -> list[str]:
    """검색어에서 수식어·일반 용어를 뺀 핵심 물건 이름 낱말 목록을 뽑는다(예: '회전 곡물 디스펜서' → ['곡물', '디스펜서'])."""
    raw = re.sub(r"\s+", " ", str(keyword or "")).strip().lower()
    if not raw:
        return []
    toks = [
        t for t in re.findall(r"[가-힣a-zA-Z0-9]{2,}", raw)
        if not t.isdigit() and t not in _VAGUE_KW_WORDS
    ]
    if not toks:
        return []
    non_mod = [t for t in toks if t not in _ITEM_MODIFIER_WORDS]
    cand = non_mod or toks
    specific = [t for t in cand if t not in _GENERIC_CONTAINER_WORDS]
    return specific or cand


def has_core_item_token(keyword: str, product_name: str) -> bool:
    """핵심 물건 이름 낱말 중 하나 이상이 상품명에 들어 있는지 확인한다."""
    core = extract_core_item_tokens(keyword)
    if not core:
        return False
    p_low = re.sub(r"\s+", " ", str(product_name or "")).strip().lower()
    p_comp = p_low.replace(" ", "")
    return any((t in p_low or t in p_comp) for t in core)


async def verify_same_product_llm(
    *,
    video_title: str,
    video_kw: str,
    product_name: str,
    product_category: str = "",
    run_budget: dict[str, int] | None = None,
    llm_per_find_cap: int = REEL_KW_LLM_PER_FIND_CAP,
    llm_asker: Any = None,
) -> bool:
    """핵심 물건 낱말이 상품명에 없을 때 haiku LLM 한 번으로 '같은 물건인가(yes/no)' 판정.
    찾기 1회당 6번 상한(run_budget['llm_used'] < llm_per_find_cap) 안에서만 호출하며, 예산이 모자라거나 실패하면 False(제외)."""
    llm_used = int((run_budget or {}).get("llm_used", 0))
    if llm_per_find_cap > 0 and llm_used >= llm_per_find_cap:
        return False

    user_msg = (
        f"영상 제목: {str(video_title or '').strip()[:120]}\n"
        f"추출 검색어: {str(video_kw or '').strip()[:40]}\n"
        f"쿠팡 상품명: {str(product_name or '').strip()[:120]}\n"
        f"쿠팡 카테고리: {str(product_category or '').strip()[:80] or '(없음)'}"
    )
    res: dict[str, Any] | None = None
    try:
        if llm_asker is not None:
            if run_budget is not None:
                run_budget["llm_used"] = llm_used + 1
            res = await llm_asker.ask(_SAME_PROD_SYSTEM, user_msg, _SAME_PROD_SCHEMA)
        else:
            prov = api_credit.provider(REEL_VERIFY_TASK)
            asker = JsonAsker(
                None,
                cli_model="haiku",
                timeout=15,
                effort="low",
                max_tokens=128,
                task=REEL_VERIFY_TASK,
                posted=False,
            )
            if prov == "api" and api_credit.allow(REEL_VERIFY_TASK)[0]:
                if run_budget is not None:
                    run_budget["llm_used"] = llm_used + 1
                model = api_credit.api_model("haiku", posted=False)
                res = await api_credit.ask(
                    REEL_VERIFY_TASK,
                    model,
                    _SAME_PROD_SYSTEM,
                    user_msg,
                    schema=_SAME_PROD_SCHEMA,
                    effort="low",
                    max_tokens=128,
                    timeout=15,
                )
            elif asker.configured:
                if run_budget is not None:
                    run_budget["llm_used"] = llm_used + 1
                res = await asker.ask(_SAME_PROD_SYSTEM, user_msg, _SAME_PROD_SCHEMA)
            else:
                return False
    except (LLMError, api_credit.ApiError, Exception) as exc:  # noqa: BLE001
        log.warning("reel_finder: same-product LLM verify failed (%s): %s", type(exc).__name__, str(exc)[:120])
        return False

    if not isinstance(res, dict):
        return False
    ans = str(res.get("answer") or "").strip().lower()
    if ans in ("yes", "no"):
        return ans == "yes"
    return bool(res.get("same") is True)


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
    en_stop = {
        "the", "and", "for", "with", "this", "that", "from", "best", "top",
        "kitchen", "gadget", "gadgets", "home", "find", "finds", "useful", "cool", "tech",
        "amazon", "tiktok", "viral", "must", "have", "made", "buy", "review",
        "hack", "hacks", "short", "shorts", "product", "products", "item", "items",
    }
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
    allow_llm: bool = True,
    run_budget: dict[str, int] | None = None,
    llm_per_find_cap: int = REEL_KW_LLM_PER_FIND_CAP,
    now: datetime | None = None,
) -> tuple[str, str]:
    """기존 llm_router(api_credit/JsonAsker 가벼운 모델)로 '영상 제목·설명 → 한국 쿠팡 검색어 1개 + 상품 종류'.
    - allow_llm=False 이거나 찾기 1회 LLM 상한(기본 6회)을 넘기면 LLM 을 부르지 않고 규칙 폴백.
    - 실패하거나 AI 미설정 시 규칙 기반 매핑(extract_product_info_rule)으로 안전 폴백."""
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

    llm_used = int((run_budget or {}).get("llm_used", 0))
    can_call_llm = allow_llm and (llm_per_find_cap <= 0 or llm_used < llm_per_find_cap)

    user_msg = f"영상 제목: {t}\n영상 설명: {d or '(없음)'}"
    res: dict[str, Any] | None = None
    if can_call_llm:
        try:
            if llm_asker is not None:
                if run_budget is not None:
                    run_budget["llm_used"] = llm_used + 1
                res = await llm_asker.ask(_KW_LLM_SYSTEM, user_msg, _KW_LLM_SCHEMA)
            else:
                prov = api_credit.provider(REEL_KW_TASK)
                if prov == "gemini" and api_credit.gemini_allow(REEL_KW_TASK)[0]:
                    if run_budget is not None:
                        run_budget["llm_used"] = llm_used + 1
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
                        if run_budget is not None:
                            run_budget["llm_used"] = llm_used + 1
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


# ------------------------------------------------------------------ 유튜브 채널 정보 (국가·구독자) — 주인 12/28 22:4x
def _load_channel_cache(db: Any) -> dict[str, dict[str, Any]]:
    if db is None:
        return {}
    try:
        raw = json.loads(db.kv_get(KV_CHANNEL_INFO) or "{}")
    except (TypeError, ValueError):
        return {}
    return {str(k): v for k, v in raw.items() if isinstance(v, dict)} if isinstance(raw, dict) else {}


def _save_channel_cache(db: Any, cache: dict[str, dict[str, Any]], now_ts: float) -> None:
    if db is None:
        return
    fresh = {k: v for k, v in cache.items() if now_ts - float(v.get("at") or 0) < CHANNEL_INFO_TTL_SEC}
    if len(fresh) > CHANNEL_INFO_MAX:
        fresh = dict(sorted(fresh.items(), key=lambda kv: -float(kv[1].get("at") or 0))[:CHANNEL_INFO_MAX])
    db.kv_set(KV_CHANNEL_INFO, json.dumps(fresh, ensure_ascii=False))


async def fetch_channel_info(
    channel_ids: list[str],
    *,
    api_key: str,
    client: httpx.AsyncClient,
    db: Any = None,
    now: datetime | None = None,
) -> dict[str, dict[str, Any]]:
    """채널 id → {country, subs(None=숨김·모름), title, handle}. kv 캐시(14일)에 없는 것만 channels.list 한 번(50개씩, 1 unit)."""
    now_ts = (now or datetime.now(UTC)).timestamp()
    cache = _load_channel_cache(db)
    out: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for cid in dict.fromkeys(str(c or "").strip() for c in channel_ids):
        if not cid:
            continue
        hit = cache.get(cid)
        if hit and now_ts - float(hit.get("at") or 0) < CHANNEL_INFO_TTL_SEC:
            out[cid] = hit
        else:
            missing.append(cid)
    changed = False
    for i in range(0, len(missing), 50):
        batch = missing[i:i + 50]
        try:
            cr = await client.get(
                "https://www.googleapis.com/youtube/v3/channels",
                params={"part": "statistics,snippet", "id": ",".join(batch), "key": api_key},
            )
        except httpx.HTTPError as exc:
            log.warning("reel_finder: youtube channels failed: %s", exc)
            break
        if cr.status_code != 200:
            log.warning("reel_finder: youtube channels HTTP %s", cr.status_code)
            break
        got: set[str] = set()
        for item in (cr.json() or {}).get("items") or []:
            cid = str(item.get("id") or "")
            st = item.get("statistics") or {}
            sn = item.get("snippet") or {}
            subs: int | None
            if st.get("hiddenSubscriberCount") or st.get("subscriberCount") in (None, ""):
                subs = None
            else:
                try:
                    subs = int(st.get("subscriberCount"))
                except (TypeError, ValueError):
                    subs = None
            out[cid] = cache[cid] = {
                "country": str(sn.get("country") or "").strip().upper()[:2],
                "subs": subs,
                "title": str(sn.get("title") or "").strip()[:60],
                "handle": str(sn.get("customUrl") or "").strip()[:60],
                "at": now_ts,
            }
            got.add(cid)
            changed = True
        for cid in batch:
            if cid not in got:  # 지워진·숨은 채널 — 다시 묻지 않게 '모름'으로 적어 둠
                out[cid] = cache[cid] = {"country": "", "subs": None, "title": "", "handle": "", "at": now_ts}
                changed = True
    if changed:
        _save_channel_cache(db, cache, now_ts)
    return out


async def enrich_channel_info(
    db: Any,
    items: list[dict[str, Any]],
    *,
    api_key: str | None = None,
    http: httpx.AsyncClient | None = None,
    now: datetime | None = None,
) -> int:
    """채널 국가·구독자가 아직 없는 유튜브 후보(옛 후보 포함)에 채워 넣는다. 키가 없으면 아무것도 안 함. 채운 수."""
    key = (api_key if api_key is not None else os.environ.get("YOUTUBE_API_KEY") or "").strip()
    todo = [
        c for c in items
        if isinstance(c, dict) and str(c.get("platform") or "youtube") == "youtube"
        and str(c.get("channel_id") or "").strip() and "channel_country" not in c
    ]
    if not key or not todo:
        return 0
    owns = http is None
    client = http or httpx.AsyncClient(timeout=15.0)
    try:
        info = await fetch_channel_info([str(c["channel_id"]) for c in todo], api_key=key, client=client, db=db, now=now)
    finally:
        if owns:
            await client.aclose()
    n = 0
    for c in todo:
        ci = info.get(str(c["channel_id"]).strip())
        if ci is None:
            continue
        c["channel_country"] = str(ci.get("country") or "")
        c["channel_subs"] = ci.get("subs")
        n += 1
    return n


# ------------------------------------------------------------------ 1) 유튜브 공식 Data API 후보 찾기
async def fetch_youtube_viral_shorts(
    *,
    api_key: str | None = None,
    queries: list[tuple[str, str]] | None = None,
    per_query: int = 6,
    http: httpx.AsyncClient | None = None,
    now: datetime | None = None,
    db: Any = None,
    source_cfg: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """YouTube Data API v3 공식 검색으로 바이럴 제품 쇼츠 후보를 수집한다(로그인/우회 0).
    12/28 22:4x: 채널 국가·구독자(channels.list — kv 14일 캐시)를 붙이고, 믿기 어려운 출처(되파는 가게·다시 올림·
    국가 설정 밖)는 여기서 빼서 쿠팡 검색 몫을 안 씀 · 국가 설정 안 채널은 순위 가점 (reel_pick.source_check)."""
    key = (api_key if api_key is not None else os.environ.get("YOUTUBE_API_KEY") or "").strip()
    if not key:
        return []

    now_dt = now or datetime.now(UTC)
    if queries:
        q_list = queries
    else:
        day_idx = now_dt.timetuple().tm_yday
        g_rot = [GLOBAL_VIRAL_QUERIES[(day_idx + i) % len(GLOBAL_VIRAL_QUERIES)] for i in range(min(3, len(GLOBAL_VIRAL_QUERIES)))]
        k_rot = [KR_VIRAL_QUERIES[(day_idx + i) % len(KR_VIRAL_QUERIES)] for i in range(min(2, len(KR_VIRAL_QUERIES)))]
        q_list = [*((q, "global") for q in g_rot), *((q, "kr") for q in k_rot)]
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
                params["regionCode"] = YT_GLOBAL_REGION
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

        # channels.list (구독자 규모·국가) — kv 캐시에 없는 채널만 한 번 (1 unit)
        cids = list({m["channel_id"] for m in video_meta.values() if m.get("channel_id")})[:50]
        ch_info = await fetch_channel_info(cids, api_key=key, client=client, db=db, now=now_dt) if cids else {}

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
            ci = ch_info.get(meta["channel_id"]) or {}
            ch_subs_known = ci.get("subs") if ci else None
            subs = int(ch_subs_known) if ch_subs_known is not None else 10_000
            handle = str(ci.get("handle") or ci.get("title") or "") or meta["channel_title"]
            if handle and not handle.startswith("@") and re.fullmatch(r"[A-Za-z0-9._-]+", handle):
                handle = f"@{handle}"
            sc = score_candidate(
                views=views,
                likes=likes,
                comments=comments,
                days_old=days_old,
                subscribers=subs,
                region=meta["region"],
                title=meta["title"],
            )
            if sc < MIN_CANDIDATE_SCORE:
                continue
            src_probe = {
                "platform": "youtube", "channel_title": meta["channel_title"], "source_credit": handle,
                "channel_country": str(ci.get("country") or ""), "channel_subs": ch_subs_known,
            }
            if _reel_pick.source_drop_reason(src_probe, source_cfg):
                continue
            s_ok, _s_txt, _s_why, s_bonus = _reel_pick.source_check(src_probe, source_cfg)
            if s_ok:
                sc = round(min(100.0, sc + min(6.0, s_bonus)), 1)
            results.append(
                {
                    "video_id": vid,
                    "platform": "youtube",
                    "title": meta["title"],
                    "description": meta["description"],
                    "channel_title": meta["channel_title"],
                    "channel_id": meta["channel_id"],
                    "source_credit": handle or meta["channel_title"],
                    "thumbnail_url": youtube_thumbnail_url(vid, str(meta["thumbnail_url"] or "")),
                    "source_url": f"https://www.youtube.com/shorts/{vid}",
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "subscribers": subs,
                    "channel_country": str(ci.get("country") or ""),
                    "channel_subs": ch_subs_known,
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
    video_title: str = "",
    run_budget: dict[str, int] | None = None,
    per_find_cap: int = REEL_SEARCH_PER_FIND_CAP,
    daily_cap: int = REEL_SEARCH_DAILY_CAP,
    deeplink_per_find_cap: int = REEL_DEEPLINK_PER_FIND_CAP,
    llm_per_find_cap: int = REEL_KW_LLM_PER_FIND_CAP,
    verify_llm_asker: Any = None,
    now: datetime | None = None,
    return_detail: bool = False,
) -> Any:
    """키워드로 쿠팡(파트너스 API)·토스·링크프라이스 상품을 찾고 주인 레퍼럴 링크를 붙인다.

    - 쿠팡 search 응답 dict 목록은 parse_api_product(raw, "reel") 로 Product 변환.
    - 릴스 검색은 kind="reel" 별도 예산 · 하루 8회 상한(실제 API 호출은 실패해도 셈) · 1회 찾기 상한 · 결과 kv 7일 캐시.
    - coupang.deeplink 는 A·B갈래 합쳐 찾기 1회 최대 2회(성공 시 즉시 중단)로 본 발행 예약 몫을 보호.
    - 영상 상품 종류가 'other' 이거나 연결 상품 종류가 다르면 제외(mismatch).
    - 도서·책 상품 제외(mismatch), 생활용품 10만원 초과 제외(price).
    - 종류가 같아도 핵심 물건 낱말이 상품명에 없으면 haiku LLM 1회 판정(상한 6회 안, 모자라면 제외).
    - B갈래(최근 딜 DB) 쿠팡 딜도 coupang.deeplink 로 레퍼럴 변환.
    - return_detail=True 면 (deal_or_none, drop_reason) 반환 (compilation|budget|zero|price|referral|mismatch|"").
    """
    kw = re.sub(r"\s+", " ", str(keyword or "")).strip()
    if not kw:
        return (None, "zero") if return_detail else None

    eff_cat = str(video_category or "").strip().lower()
    if eff_cat not in PRODUCT_CATEGORIES or eff_cat == "other":
        eff_cat = classify_product_category(kw)
    if eff_cat == "other":
        return (None, "mismatch") if return_detail else None

    db = getattr(bot, "db", None)
    tz_name = str(getattr(getattr(getattr(bot, "settings", None), "app", None), "timezone", None) or "Asia/Seoul")
    budget_state = run_budget if run_budget is not None else {
        "used": 0,
        "deeplink_used": 0,
        "llm_used": 0,
        "cache_hits": 0,
    }

    saw_budget = False
    saw_price = False
    saw_mismatch = False
    saw_referral = False
    coupang = getattr(bot, "coupang", None)

    async def _try_coupang_deeplink(src_url: str, branch_label: str) -> tuple[str, bool, bool]:
        """찾기 1회 상한(기본 2회) 안에서만 coupang.deeplink 를 호출한다. (url, ok_ref, hit_budget)"""
        if coupang is None or not hasattr(coupang, "deeplink") or not src_url:
            return "", False, False
        dl_used = int(budget_state.get("deeplink_used", 0))
        if deeplink_per_find_cap > 0 and dl_used >= deeplink_per_find_cap:
            return "", False, True
        local_limited = False
        try:
            dl = await coupang.deeplink([src_url])
            if dl and getattr(dl[0], "shorten_url", ""):
                cand_url = str(dl[0].shorten_url).strip()
                ok_r, _ = ig_dm.check_owner_referral(cand_url, shop="coupang", mall="쿠팡")
                if ok_r:
                    return cand_url, True, False
            return "", False, False
        except CoupangRateLimited as exc:
            local_limited = True
            log.warning("reel_finder: %s coupang deeplink rate-limited (%s): %s", branch_label, src_url, exc)
            return "", False, True
        except Exception as exc:  # noqa: BLE001
            log.warning("reel_finder: %s coupang deeplink failed (%s): %s", branch_label, src_url, exc)
            return "", False, False
        finally:
            if not local_limited:
                budget_state["deeplink_used"] = int(budget_state.get("deeplink_used", 0)) + 1

    async def _passes_item_name(prod_name: str, prod_cat: str) -> bool:
        """핵심 물건 낱말이 상품명에 있으면 통과(단, 옷·신발 fashion 칸은 항상 haiku 판정 필수).
        없거나 fashion 이면 haiku LLM 1회 판정(상한 6회 안, 모자라면 False)."""
        p_cat = classify_product_category(prod_name, prod_cat)
        must_verify = (eff_cat == "fashion" or p_cat == "fashion")
        if not must_verify and has_core_item_token(kw, prod_name):
            return True
        return await verify_same_product_llm(
            video_title=video_title,
            video_kw=kw,
            product_name=prod_name,
            product_category=prod_cat,
            run_budget=budget_state,
            llm_per_find_cap=llm_per_find_cap,
            llm_asker=verify_llm_asker,
        )

    # A) 쿠팡 파트너스 공식 검색(kind="reel", 7일 kv 캐시, 하루 8회/1회 상한) + parse_api_product + 딥링크
    if coupang is not None and hasattr(coupang, "search"):
        raw_items = _get_cached_search(db, kw, now=now)
        if raw_items is not None:
            budget_state["cache_hits"] = int(budget_state.get("cache_hits", 0)) + 1
        else:
            run_used = int(budget_state.get("used", 0))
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
                local_rate_limited = False
                try:
                    raw_res = await coupang.search(kw, **search_kw)
                    raw_items = list(raw_res or [])
                    dict_items = [x for x in raw_items if isinstance(x, dict)]
                    if dict_items or not raw_items:
                        _set_cached_search(db, kw, dict_items, now=now)
                except CoupangRateLimited as exc:
                    local_rate_limited = True
                    log.warning("reel_finder: coupang search rate-limited (%s): %s", kw, exc)
                    saw_budget = True
                    raw_items = []
                except Exception as exc:  # noqa: BLE001
                    log.warning("reel_finder: coupang search failed (%s): %s", kw, exc)
                    raw_items = []
                finally:
                    # 실제 쿠팡 API 를 부른 호출이면 실패(500·429·네트워크 오류)해도 하루 8회·1회 상한에 센다
                    if not local_rate_limited:
                        _inc_daily_search(db, tz_name=tz_name, now=now)
                        budget_state["used"] = int(budget_state.get("used", 0)) + 1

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

            p_cat_str = str(p.category or "")
            if is_book_product(p.name, p_cat_str):
                saw_mismatch = True
                continue
            if not getattr(p, "price", 0) or int(p.price) <= 0 or is_price_unreasonable(eff_cat, int(p.price), p_cat_str):
                saw_price = True
                continue
            if not categories_compatible(eff_cat, p.name, p_cat_str, video_kw=kw, video_title=video_title):
                saw_mismatch = True
                continue
            if not await _passes_item_name(p.name, p_cat_str):
                saw_mismatch = True
                continue

            ref_url = str(getattr(p, "affiliate_url", "") or "").strip()
            ok_ref, _ = ig_dm.check_owner_referral(ref_url, shop="coupang", mall="쿠팡")
            dl_hit_budget = False
            if not ok_ref and getattr(p, "url", ""):
                cand_url, ok_ref, dl_hit_budget = await _try_coupang_deeplink(str(p.url), "A-branch")
                if ok_ref:
                    ref_url = cand_url
                elif dl_hit_budget:
                    saw_budget = True
            if not ok_ref:
                if not dl_hit_budget:
                    saw_referral = True
                continue

            price = int(p.price)
            reg = int(getattr(p, "original_price", 0) or price)
            if reg < price:
                reg = price
            pct = int(round((1.0 - price / float(reg)) * 100.0)) if reg > price else 0
            deal_obj = {
                "deal_id": f"cp_{re.sub(r'[^0-9A-Za-z_-]+', '', str(getattr(p, 'product_id', '') or ''))[:28] or secrets.token_hex(4)}",
                "product_id": str(getattr(p, "product_id", "") or ""),
                "title": " ".join(str(p.name or kw).split())[:90],
                "price": price,
                "regular_price": reg,
                "lowest_price": price,
                "discount_pct": max(0, min(95, pct)),
                "mall": "쿠팡",
                "shop": "coupang",
                "category": p_cat_str,
                "topic_kind": topic_kind,
                "disclosure": _disclosure_for_shop("coupang", "쿠팡"),
                "image_url": str(getattr(p, "image_url", "") or ""),
                "link_id": str(getattr(p, "product_id", "") or "")[:40],
                "link_url": ref_url,
                "referral_provider": "coupang",
                "price_checked_at": datetime.now(UTC).isoformat(timespec="seconds"),  # 쿠팡 검색에서 이 가격을 본 때
                # 새 기준(주인 12/25) 표에 쓰는 값 — API 에 있을 때만 (없으면 표에 '확인 필요')
                "is_rocket": bool(getattr(p, "is_rocket", False)),
                "rating": getattr(p, "rating", None),
                "review_count": getattr(p, "review_count", None),
            }
            return (deal_obj, "") if return_detail else deal_obj

    # B) 봇 DB 최근 딜 중 쿠팡·토스·링크프라이스(네이버 제외) 키워드 매칭 + 레퍼럴 확인/변환
    # 이미 레퍼럴이 있는 딜을 우선 채택(deeplink 0회)하고, 변환 필요 시 상한(최대 2회) 안에서 첫 성공 즉시 멈춤.
    from dealbot.dashboard.dealreel import list_selectable_deals

    tokens = [t.lower() for t in re.findall(r"[가-힣a-zA-Z0-9]{2,}", kw)]
    lp_provider = (getattr(getattr(bot, "link_router", None), "providers", None) or {}).get("linkprice")
    reg_shops = getattr(bot, "registry", None)
    b_candidates: list[tuple[int, int, dict[str, Any], str, str, str, bool, str]] = []

    for d in list_selectable_deals(bot, limit=50):
        shop = str(d.get("shop") or "").lower()
        mall = str(d.get("mall") or "")
        if shop == "naver" or "네이버" in mall:
            continue
        title = str(d.get("title") or "")
        d_cat = str(d.get("category") or "")
        title_low = title.lower()
        hits = sum(1 for t in tokens if t in title_low)
        if tokens and hits == 0:
            continue
        if is_book_product(title, d_cat):
            saw_mismatch = True
            continue
        d_price = int(d.get("price") or 0)
        if d_price <= 0 or is_price_unreasonable(eff_cat, d_price, d_cat):
            saw_price = True
            continue
        if not categories_compatible(eff_cat, title, d_cat, video_kw=kw, video_title=video_title):
            saw_mismatch = True
            continue
        link_url = str(d.get("link_url") or "").strip()
        ok_ref, prov = ig_dm.check_owner_referral(link_url, shop=shop, mall=mall)
        b_candidates.append((1 if ok_ref else 0, hits, d, shop, mall, link_url, ok_ref, prov))

    b_candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)

    for _has_ref, _hits, d, shop, mall, link_url, ok_ref, prov in b_candidates:
        d_title = str(d.get("title") or "")
        d_cat = str(d.get("category") or "")
        if not await _passes_item_name(d_title, d_cat):
            saw_mismatch = True
            continue
        if ok_ref:
            matched = {**d, "link_url": link_url, "referral_provider": prov, "topic_kind": topic_kind}
            return (matched, "") if return_detail else matched

        dl_hit_budget = False
        # B갈래 쿠팡 딜도 레퍼럴이 없으면 coupang.deeplink 로 변환 시도 (1회 상한 2회 · 첫 성공 즉시 반환)
        if shop == "coupang" and coupang is not None and hasattr(coupang, "deeplink"):
            cp_src = _coupang_product_url(link_url, str(d.get("product_id") or ""))
            if cp_src:
                cand_url, ok_ref, dl_hit_budget = await _try_coupang_deeplink(cp_src, "B-branch")
                if ok_ref:
                    link_url = cand_url
                    prov = "coupang"
                elif dl_hit_budget:
                    saw_budget = True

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
            if not dl_hit_budget:
                saw_referral = True
            continue
        matched = {**d, "link_url": link_url, "referral_provider": prov, "topic_kind": topic_kind}
        return (matched, "") if return_detail else matched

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
    source_channel_id: str = "",
    source_url: str = "",
    max_duration_sec: float | None = None,
    min_duration_sec: float | None = None,
) -> tuple[bool, list[str]]:
    """발행 전 7항목 자동 검사 — 하나라도 틀리면 (False, problems) 로 발행을 막는다."""
    from dealbot.dashboard.dealreel import credit_key, reported_hit

    problems: list[str] = []
    res = shorts_res or {}
    qc = res.get("qc") if isinstance(res.get("qc"), dict) else {}
    probe = qc.get("probe") if isinstance(qc.get("probe"), dict) else {}

    # 1) 사진 릴스 금지 (영상만 올림 — 주인 12/15)
    if str(video_mode or "").strip().lower() in _PHOTO_ONLY_MODES:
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
    elif reported_sources and reported_hit(
        reported_sources, credit=source_credit, channel_id=source_channel_id, source_url=source_url
    ):
        problems.append(f"저작권 신고·삭제된 출처({source_credit}) 재사용 금지")

    # 6) 화질(720p 이상) · 길이(7~30초) · 쇼츠 QC 통과
    w = int(width or probe.get("width") or res.get("width") or 0)
    h = int(height or probe.get("height") or res.get("height") or 0)
    if (w or h) and min(w, h) < MIN_VIDEO_HEIGHT:
        problems.append(f"화질 미달({w}x{h} < 720p)")
    dur = float(duration_sec or probe.get("duration_sec") or res.get("duration_sec") or 0.0)
    # 12/24 형식 릴스는 형식마다 길이가 다르다 (single 15~25초 · list 40~60초) — 안 주면 옛 기준 7~30초
    dur_lo = float(min_duration_sec) if min_duration_sec else MIN_DURATION_SEC
    dur_hi = float(max_duration_sec) if max_duration_sec else MAX_DURATION_SEC
    if dur < dur_lo or dur > dur_hi:
        problems.append(f"영상 길이 벗어남({dur:.1f}초, 기준 {int(round(dur_lo))}~{int(round(dur_hi))}초)")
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
    video_only = [c for c in (items or []) if has_candidate_video(c)]
    db.kv_set(KV_CANDIDATES, json.dumps(video_only[:MAX_CANDIDATES], ensure_ascii=False))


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
    from dealbot.dashboard import reel_pick

    # 주인 12/25: 새 기준 후보 표에서 OK 한 후보에만 잇는다 (OK 전 후보에 영상이 붙지 않게)
    cands = [c for c in load_candidates(db) if c.get("status") in ("pending", "failed") and reel_pick.gate_ok(c)]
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


def _has_search_budget_left(
    bot: Any,
    run_budget: dict[str, int],
    *,
    per_find_cap: int,
    daily_cap: int,
    tz_name: str,
    now: datetime | None,
) -> bool:
    """이번 찾기에서 실제로 쿠팡 검색 API 를 더 부를 예산이 남았는지 확인한다."""
    coupang = getattr(bot, "coupang", None)
    if coupang is None or not hasattr(coupang, "search"):
        return True
    if per_find_cap > 0 and int(run_budget.get("used", 0)) >= per_find_cap:
        return False
    if daily_cap > 0 and _daily_search_used(getattr(bot, "db", None), tz_name=tz_name, now=now) >= daily_cap:
        return False
    cp_budget = getattr(coupang, "budget", None) or getattr(bot, "budget", None)
    if cp_budget is not None and hasattr(cp_budget, "available") and not cp_budget.available(REEL_SEARCH_KIND):
        return False
    return True


def _channel_fields(v: dict[str, Any]) -> dict[str, Any]:
    """채널 국가·구독자 — 알려졌을 때만 칸을 둔다 (칸이 없으면 다음 찾기 때 채널 정보를 채움)."""
    if "channel_country" not in v:
        return {}
    subs = v.get("channel_subs")
    try:
        subs = int(subs) if subs is not None else None
    except (TypeError, ValueError):
        subs = None
    return {"channel_country": str(v.get("channel_country") or "").upper()[:2], "channel_subs": subs}


def _waiting_candidate_entry(
    v: dict[str, Any],
    *,
    vid: str,
    title_s: str,
    desc_s: str,
    kw: str,
    video_cat: str,
    now_iso: str,
) -> dict[str, Any]:
    return {
        "id": str(v.get("id") or f"rc_{secrets.token_hex(5)}"),
        "video_id": vid,
        "platform": str(v.get("platform") or "youtube"),
        "title": title_s[:100],
        "description": desc_s[:240],
        "channel_title": str(v.get("channel_title") or "")[:60],
        "channel_id": str(v.get("channel_id") or "")[:64],
        "source_credit": str(v.get("source_credit") or v.get("channel_title") or "")[:40],
        **_channel_fields(v),
        "thumbnail_url": youtube_thumbnail_url(vid, str(v.get("thumbnail_url") or "")),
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
    }


async def _call_matcher(
    matcher: Callable[..., Any],
    bot: Any,
    kw: str,
    *,
    video_category: str,
    video_title: str,
    run_budget: dict[str, int],
    per_find_cap: int,
    daily_cap: int,
    deeplink_per_find_cap: int,
    llm_per_find_cap: int,
    verify_llm_asker: Any,
    now: datetime | None,
) -> tuple[dict[str, Any] | None, str]:
    if matcher is match_product_and_referral or _search_accepts_kw(matcher, "return_detail"):
        call_kw: dict[str, Any] = {
            "video_category": video_category,
            "run_budget": run_budget,
            "per_find_cap": per_find_cap,
            "daily_cap": daily_cap,
            "now": now,
            "return_detail": True,
        }
        if matcher is match_product_and_referral or _search_accepts_kw(matcher, "deeplink_per_find_cap"):
            call_kw["deeplink_per_find_cap"] = deeplink_per_find_cap
        if matcher is match_product_and_referral or _search_accepts_kw(matcher, "video_title"):
            call_kw["video_title"] = video_title
        if matcher is match_product_and_referral or _search_accepts_kw(matcher, "llm_per_find_cap"):
            call_kw["llm_per_find_cap"] = llm_per_find_cap
        if matcher is match_product_and_referral or _search_accepts_kw(matcher, "verify_llm_asker"):
            call_kw["verify_llm_asker"] = verify_llm_asker
        res = await matcher(bot, kw, **call_kw)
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
    verify_llm_asker: Any = None,
    reported_sources: dict[str, Any] | None = None,
    per_find_cap: int = REEL_SEARCH_PER_FIND_CAP,
    daily_cap: int = REEL_SEARCH_DAILY_CAP,
    deeplink_per_find_cap: int = REEL_DEEPLINK_PER_FIND_CAP,
    llm_per_find_cap: int = REEL_KW_LLM_PER_FIND_CAP,
    retry_only: bool = False,
    now: datetime | None = None,
    queries: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """유튜브 공식 API 후보 탐색 → 모음 영상 제외 → 경량 LLM 검색어+종류(검색 예산 남은 영상만 · 최대 6회) →
    쿠팡(kind='reel', 하루8회·1회3회·7일캐시)/DB 매칭(종류·물건이름+haiku검증·도서/가격·딥링크 최대 2회) →
    예산 초과 후보는 'waiting'(대기), 나머지는 탈락 이유 6종(모음 영상·예산·0건·가격·레퍼럴·불일치)으로 집계.
    retry_only=True 면 유튜브 검색 없이 기존 'waiting'(예산 대기) 후보만 다시 매칭한다."""
    from dealbot.dashboard.dealreel import reported_hit

    fetcher = youtube_fetch_fn or fetch_youtube_viral_shorts
    matcher = match_fn or match_product_and_referral
    pick_cfg = _reel_pick.cfg_from(bot)
    fetch_kw: dict[str, Any] = {}
    if _search_accepts_kw(fetcher, "db"):
        fetch_kw["db"] = bot.db
    if _search_accepts_kw(fetcher, "source_cfg"):
        fetch_kw["source_cfg"] = pick_cfg
    if queries and _search_accepts_kw(fetcher, "queries"):  # 12/29 완전 자동: 짜증 갈래별 검색어 묶음 (reel_auto.build_queries)
        fetch_kw["queries"] = list(queries)
    raw_videos = [] if retry_only else await fetcher(**fetch_kw)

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
    dropped_no_video = 0
    run_budget: dict[str, int] = {"used": 0, "deeplink_used": 0, "llm_used": 0, "cache_hits": 0}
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
        if not has_candidate_video(v):
            dropped_no_video += 1
            dropped_no_ref += 1
            continue
        vid = str(v.get("video_id") or "").strip()
        if not vid or vid in seen_vids or vid in waiting_vids or f"vid:{vid}" in published_fps:
            continue
        work_items.append((v, False))

    for v, is_resumed in work_items:
        vid = str(v.get("video_id") or "").strip()
        if not has_candidate_video(v):
            dropped_no_video += 1
            dropped_no_ref += 1
            continue
        # 신고된 출처는 표시 이름뿐 아니라 채널 ID·영상 주소로도 뺀다 (주인 12/23 — 이름을 바꿔도 다시 안 나오게)
        if reported_hit(
            rep,
            credit=str(v.get("source_credit") or ""),
            channel_id=str(v.get("channel_id") or ""),
            source_url=str(v.get("source_url") or ""),
        ):
            dropped_reported += 1
            continue

        title_s = str(v.get("title") or "")
        desc_s = str(v.get("description") or "")
        preset_kw = str(v.get("keyword") or "").strip()
        preset_cat = str(v.get("video_category") or "").strip().lower()

        # 여러 물건 모음 영상(finds/buys/haul/모음/꿀템 N가지/products 등)은 수집 단계에서 즉시 제외
        if is_compilation_video(title_s, desc_s):
            drop_reasons["compilation"] += 1
            dropped_no_ref += 1
            continue
        # 믿기 어려운 출처 채널(되파는 가게·다시 올림·국가 설정 밖)은 쿠팡 검색·LLM 을 쓰기 전에 뺀다 (주인 12/28 22:4x)
        if _reel_pick.source_drop_reason(v, pick_cfg):
            drop_reasons["source"] += 1
            dropped_no_ref += 1
            continue

        # 검색어 LLM 은 이번 찾기에서 실제로 검색할 예산이 남아 있고, 1회 최대 6회 상한 안일 때만 호출
        has_search_budget = _has_search_budget_left(
            bot,
            run_budget,
            per_find_cap=per_find_cap,
            daily_cap=daily_cap,
            tz_name=tz_name,
            now=now_dt,
        )
        allow_llm_now = has_search_budget and (
            llm_per_find_cap <= 0 or int(run_budget.get("llm_used", 0)) < llm_per_find_cap
        )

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
                allow_llm=allow_llm_now,
                run_budget=run_budget,
                llm_per_find_cap=llm_per_find_cap,
                now=now_dt,
            )
            if llm_kw and not _is_vague_keyword(llm_kw):
                kw, video_cat = llm_kw, llm_cat
            elif preset_kw and not _is_vague_keyword(preset_kw):
                kw = preset_kw
                video_cat = preset_cat if preset_cat in PRODUCT_CATEGORIES else classify_product_category(preset_kw)
            else:
                kw, video_cat = "", "other"

        if kw and (video_cat not in PRODUCT_CATEGORIES or video_cat == "other"):
            video_cat = classify_product_category(kw)

        if not kw or video_cat == "other":
            if not allow_llm_now:
                # 검색/LLM 예산이 다 차서 LLM 추출을 건너뛴 영상은 버리지 않고 '대기(waiting)'로 저장
                drop_reasons["budget"] += 1
                still_waiting.append(
                    _waiting_candidate_entry(
                        v,
                        vid=vid,
                        title_s=title_s,
                        desc_s=desc_s,
                        kw="" if not kw else kw,
                        video_cat="other",
                        now_iso=now_iso,
                    )
                )
                seen_vids.add(vid)
            elif not kw:
                drop_reasons["zero"] += 1
                dropped_no_ref += 1
            else:
                # 영상 상품 종류를 정하지 못한(other) 경우 후보 제외 (이유: 불일치)
                drop_reasons["mismatch"] += 1
                dropped_no_ref += 1
            continue

        deal, reason = await _call_matcher(
            matcher,
            bot,
            kw,
            video_category=video_cat,
            video_title=title_s,
            run_budget=run_budget,
            per_find_cap=per_find_cap,
            daily_cap=daily_cap,
            deeplink_per_find_cap=deeplink_per_find_cap,
            llm_per_find_cap=llm_per_find_cap,
            verify_llm_asker=verify_llm_asker,
            now=now_dt,
        )

        if not deal:
            rkey = reason if reason in drop_reasons else "zero"
            drop_reasons[rkey] += 1
            if rkey == "budget":
                # 예산 초과 후보는 버리지 않고 '대기(waiting)'로 저장해 다음 찾기 때 이어서 연결
                still_waiting.append(
                    _waiting_candidate_entry(
                        v,
                        vid=vid,
                        title_s=title_s,
                        desc_s=desc_s,
                        kw=kw,
                        video_cat=video_cat,
                        now_iso=now_iso,
                    )
                )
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
            "description": desc_s[:300],
            "channel_title": str(v.get("channel_title") or "")[:60],
            "channel_id": str(v.get("channel_id") or "")[:64],
            "source_credit": str(v.get("source_credit") or v.get("channel_title") or "")[:40],
            **_channel_fields(v),
            "thumbnail_url": youtube_thumbnail_url(vid, str(v.get("thumbnail_url") or "")),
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
    merged.sort(key=lambda c: (_status_ord.get(str(c.get("status") or ""), 3), -rank_score(c)))
    from dealbot.dashboard import reel_pick

    try:  # 옛 후보에도 채널 국가·구독자 (kv 캐시 · 없을 때만 channels.list 1회)
        await enrich_channel_info(bot.db, [c for c in merged if c.get("status") != "waiting"], now=now_dt)
    except Exception as exc:  # noqa: BLE001
        log.warning("reel_finder: channel info enrich failed: %s", exc)
    # 새 기준(주인 12/25) — 통과한 것만 '후보 표', 주인 OK 뒤에만 릴스 · 같은 출처 계정 되풀이(주인 12/30 — 14일 1편)도
    reel_pick.annotate(merged, pick_cfg, reels=reel_pick.reels_from_db(bot.db), now=now_dt)
    pick_table_n = sum(1 for c in added if c.get("pick_state") == reel_pick.STATE_TABLE)
    save_candidates(bot.db, merged)

    reason_summary = format_drop_reasons(drop_reasons)
    daily_used_now = _daily_search_used(bot.db, tz_name=tz_name, now=now_dt)
    dropped_total = sum(v for k, v in drop_reasons.items() if k != "budget")
    summary_parts = [f"추가 {len(added)}개"]
    if added:
        summary_parts.append(f"새 기준 표 {pick_table_n}개")
    if still_waiting:
        summary_parts.append(f"대기 {len(still_waiting)}개")
    if dropped_no_video:
        summary_parts.append(f"영상 없음 {dropped_no_video}")
    if dropped_total or drop_reasons["budget"]:
        summary_parts.append(f"사유({reason_summary})")
    if run_budget["cache_hits"]:
        summary_parts.append(f"캐시 {run_budget['cache_hits']}")
    summary_body = " · ".join(summary_parts)
    summary_line = f"대기 재시도: {summary_body}" if retry_only else summary_body

    summary_doc = {
        "at": now_iso,
        "mode": "retry_waiting" if retry_only else "find",
        "found": len(waiting_prev) if retry_only else len(raw_videos or []),
        "added": len(added),
        "waiting": len(still_waiting),
        "dropped_no_referral": dropped_no_ref,
        "dropped_reported": dropped_reported,
        "dropped_no_video": dropped_no_video,
        "drop_reasons": drop_reasons,
        "reason_summary": reason_summary,
        "text": summary_line,
        "search_budget": {
            "daily_used": daily_used_now,
            "daily_cap": daily_cap,
            "run_used": run_budget["used"],
            "run_cap": per_find_cap,
            "deeplink_used": run_budget["deeplink_used"],
            "deeplink_cap": deeplink_per_find_cap,
            "llm_used": run_budget["llm_used"],
            "llm_cap": llm_per_find_cap,
            "cache_hits": run_budget["cache_hits"],
        },
    }
    try:
        bot.db.kv_set(KV_LAST_FIND_SUMMARY, json.dumps(summary_doc, ensure_ascii=False))
    except Exception as exc:  # noqa: BLE001
        log.warning("reel_finder: last find summary save failed: %s", exc)

    return {
        "ok": True,
        "mode": summary_doc["mode"],
        "found": summary_doc["found"],
        "retried": len(waiting_prev) if retry_only else 0,
        "added": len(added),
        "waiting": len(still_waiting),
        "dropped_no_referral": dropped_no_ref,
        "dropped_reported": dropped_reported,
        "dropped_no_video": dropped_no_video,
        "drop_reasons": drop_reasons,
        "reason_summary": reason_summary,
        "summary_text": summary_line,
        "search_budget": summary_doc["search_budget"],
        "candidates": merged[:30],
    }


async def retry_waiting_candidates(
    bot: Any,
    *,
    match_fn: Callable[..., Any] | None = None,
    llm_asker: Any = None,
    verify_llm_asker: Any = None,
    reported_sources: dict[str, Any] | None = None,
    per_find_cap: int = REEL_SEARCH_PER_FIND_CAP,
    daily_cap: int = REEL_SEARCH_DAILY_CAP,
    deeplink_per_find_cap: int = REEL_DEEPLINK_PER_FIND_CAP,
    llm_per_find_cap: int = REEL_KW_LLM_PER_FIND_CAP,
    now: datetime | None = None,
) -> dict[str, Any]:
    """예산 대기(waiting) 후보만 쿠팡/DB 상품에 다시 매칭한다(유튜브 API 호출 0 · 기존 상한 그대로)."""
    existing = load_candidates(bot.db)
    waiting = [c for c in existing if c.get("status") == "waiting"]
    if not waiting:
        return {
            "ok": True,
            "mode": "retry_waiting",
            "found": 0,
            "retried": 0,
            "added": 0,
            "waiting": 0,
            "candidates": existing[:30],
        }
    return await refresh_candidates(
        bot,
        match_fn=match_fn,
        llm_asker=llm_asker,
        verify_llm_asker=verify_llm_asker,
        reported_sources=reported_sources,
        per_find_cap=per_find_cap,
        daily_cap=daily_cap,
        deeplink_per_find_cap=deeplink_per_find_cap,
        llm_per_find_cap=llm_per_find_cap,
        retry_only=True,
        now=now,
    )


# ------------------------------------------------------------------ 5b) 인스타 공개 릴스 후보 (주인 12/23 결정 4)
# 로그인·쿠키·계정·프록시 없음. 인스타에는 아무 요청도 하지 않는다 — 공식 검색 API(카카오 웹 검색) 결과에 나온
# 공개 릴스 주소(instagram.com/reel/…)만 후보로 적는다. 영상 받기는 '서버로 받기'를 눌렀을 때 쇼츠 서버가 로그인 없이 한 번,
# 막히면 다시 시도 없이 '폰에서 저장'.
KV_IG_SEARCH_DAILY = "dealreel:ig_search_daily"
IG_SEARCH_PER_FIND_CAP = 3
IG_SEARCH_DAILY_CAP = 6
IG_CANDIDATE_NOTE = "인스타 후보 — 같은 상품인지 원본을 열어 확인해 주세요"
KAKAO_WEB_SEARCH_URL = "https://dapi.kakao.com/v2/search/web"
_IG_REEL_URL_RE = re.compile(
    r"^https?://(?:www\.)?instagram\.com/(?:(?P<user>[A-Za-z0-9._]{1,30})/)?(?:reel|reels)/(?P<code>[A-Za-z0-9_-]{5,20})(?:[/?#]|$)",
    re.IGNORECASE,
)
# 계정 이름은 주소(/계정/reel/…)나 인스타가 제목에 적는 꼴에서만 — 글 속 @멘션은 올린 사람이 아닐 수 있어 안 씀
_IG_USER_HINT_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\(@([A-Za-z0-9._]{2,30})\)"),
    re.compile(r"\b([A-Za-z0-9._]{2,30}) on Instagram\b"),
    re.compile(r"Instagram의 ([A-Za-z0-9._]{2,30})님"),
)
_IG_RESERVED_USERS = frozenset({"reel", "reels", "p", "explore", "tv", "stories", "accounts", "instagram"})
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def parse_instagram_reel_url(url: str) -> tuple[str, str]:
    """공개 릴스 주소 → (짧은 코드, 주소에 든 계정 이름 또는 ''). 릴스 주소가 아니면 ('', '')."""
    m = _IG_REEL_URL_RE.match(str(url or "").strip())
    if m is None:
        return "", ""
    user = str(m.group("user") or "")
    if user.lower() in _IG_RESERVED_USERS:
        user = ""
    return str(m.group("code")), user


def _ig_username_hint(text: str) -> str:
    for rx in _IG_USER_HINT_RES:
        m = rx.search(text or "")
        if m and m.group(1).lower() not in _IG_RESERVED_USERS:
            return m.group(1).strip(".")
    return ""


def _kakao_key(bot: Any) -> str:
    key = (os.environ.get("KAKAO_REST_API_KEY") or "").strip()
    if key:
        return key
    try:  # 딜봇 환경에 없으면 Blog-Auto .env 의 그 한 줄 (쌀먹 대리 검색·X 뉴스와 같은 길)
        from dealbot.dashboard.ssalmuk import BlogKeyFile

        return BlogKeyFile(lambda: bot.settings.dashboard.ssalmuk_search_env_file).kakao() or ""
    except Exception:  # noqa: BLE001
        return ""


async def kakao_web_search(bot: Any, query: str) -> list[dict[str, str]]:
    """카카오(다음) 공식 웹 검색 한 번 → [{title, link, description}]. 키 없음·오류면 조용히 []."""
    key = _kakao_key(bot)
    http = getattr(bot, "http", None)
    if not key or http is None:
        return []
    try:
        r = await http.get(
            KAKAO_WEB_SEARCH_URL,
            params={"query": query, "sort": "recency", "size": 20, "page": 1},
            headers={"Authorization": f"KakaoAK {key}"},
            timeout=10.0,
        )
    except Exception as exc:  # noqa: BLE001 — 키·주소는 로그에 안 남김
        log.info("reel_finder: ig search failed (%s)", type(exc).__name__)
        return []
    if r.status_code != 200:
        log.info("reel_finder: ig search HTTP %s", r.status_code)
        return []
    out: list[dict[str, str]] = []
    for d in (r.json() or {}).get("documents") or []:
        if isinstance(d, dict):
            out.append({
                "title": _HTML_TAG_RE.sub("", str(d.get("title") or "")),
                "link": str(d.get("url") or ""),
                "description": _HTML_TAG_RE.sub("", str(d.get("contents") or "")),
            })
    return out


def _ig_daily_used(db: Any, day: str) -> int:
    try:
        doc = json.loads(db.kv_get(KV_IG_SEARCH_DAILY) or "{}")
    except ValueError:
        return 0
    return int(doc.get("n") or 0) if isinstance(doc, dict) and doc.get("day") == day else 0


async def refresh_instagram_candidates(
    bot: Any,
    *,
    deals: list[dict[str, Any]],
    search_fn: Callable[..., Any] | None = None,
    reported_sources: dict[str, Any] | None = None,
    per_find_cap: int = IG_SEARCH_PER_FIND_CAP,
    daily_cap: int = IG_SEARCH_DAILY_CAP,
    now: datetime | None = None,
) -> dict[str, Any]:
    """주인 추천 링크가 확인된 상품(deals) → 공식 검색으로 그 상품의 인스타 공개 릴스 주소를 찾아 후보에 더한다.
    인스타에는 요청 0 (로그인·쿠키 없음). 계정 이름(출처)을 알 수 없는 결과·신고된 출처·이미 있는 영상은 뺀다."""
    from dealbot.dashboard.dealreel import reported_hit

    now_dt = now or datetime.now(UTC)
    now_iso = now_dt.isoformat(timespec="seconds")
    tz_name = str(getattr(getattr(getattr(bot, "settings", None), "app", None), "timezone", None) or "Asia/Seoul")
    day = _tz_day(tz_name, now_dt)
    used = _ig_daily_used(bot.db, day)
    rep_src = reported_sources or {}
    existing = load_candidates(bot.db)
    seen_vids = {str(c.get("video_id") or "") for c in existing}
    seen_deals = {str((c.get("deal") or {}).get("deal_id") or "") for c in existing if c.get("platform") == "instagram"}
    published_fps = _load_fingerprints(bot.db)
    added: list[dict[str, Any]] = []
    searched = 0
    dropped_reported = 0

    for deal in deals or []:
        if searched >= per_find_cap or used + searched >= daily_cap:
            break
        did = str(deal.get("deal_id") or "")
        if not did or did in seen_deals:
            continue
        ok_ref, ref_prov = ig_dm.check_owner_referral(
            deal.get("link_url"), shop=str(deal.get("shop") or ""), mall=str(deal.get("mall") or "")
        )
        if not ok_ref:  # 주인 추천 링크 없는 상품은 후보로도 안 올림
            continue
        kw = extract_product_keyword(str(deal.get("title") or ""))
        if not kw or _is_vague_keyword(kw):
            continue
        searched += 1
        try:
            if search_fn is not None:
                res = search_fn(f"{kw} 인스타 릴스")
                if asyncio.iscoroutine(res):
                    res = await res
            else:
                res = await kakao_web_search(bot, f"{kw} 인스타 릴스")
        except Exception as exc:  # noqa: BLE001 — 막히면 조용히 건너뜀
            log.info("reel_finder: ig search skipped (%s)", type(exc).__name__)
            res = []
        for item in res or []:
            if not isinstance(item, dict):
                continue
            link = str(item.get("link") or item.get("url") or "").strip()
            code, user = parse_instagram_reel_url(link)
            if not code:
                continue
            title_s = _HTML_TAG_RE.sub("", str(item.get("title") or "")).strip()
            desc_s = _HTML_TAG_RE.sub("", str(item.get("description") or "")).strip()
            user = user or _ig_username_hint(f"{title_s} {desc_s}")
            if not user:
                continue  # 출처(계정)를 모르면 출처 표시를 못 하니 뺌
            vid = f"ig_{code}"
            if vid in seen_vids or f"vid:{vid}" in published_fps:
                continue
            if not has_core_item_token(kw, f"{title_s} {desc_s}"):
                continue  # 검색 결과 글에 그 물건 이름이 없으면 다른 상품일 수 있음
            src_url = f"https://www.instagram.com/reel/{code}/"
            credit = f"@{user}"
            if reported_hit(rep_src, credit=credit, channel_id=f"ig:{user.lower()}", source_url=src_url):
                dropped_reported += 1
                continue
            added.append({
                "id": f"rc_{secrets.token_hex(5)}",
                "video_id": vid,
                "platform": "instagram",
                "title": (title_s or desc_s or kw)[:100],
                "channel_title": user[:60],
                "channel_id": f"ig:{user.lower()}"[:64],
                "source_credit": credit[:40],
                "thumbnail_url": "",
                "source_url": src_url,
                "views": 0,
                "likes": 0,
                "comments": 0,
                "days_old": 0.0,
                "region": "kr",
                "score": float(MIN_CANDIDATE_SCORE),
                "duration_sec": 15.0,
                "keyword": kw,
                "video_category": classify_product_category(kw, str(deal.get("category") or "")),
                "deal": {**deal, "referral_provider": ref_prov},
                "has_referral": True,
                "status": "pending",
                "created_at": now_iso,
                "note": IG_CANDIDATE_NOTE,
            })
            seen_vids.add(vid)
            seen_deals.add(did)
            break  # 상품 하나에 인스타 후보 하나

    if searched:
        try:
            bot.db.kv_set(KV_IG_SEARCH_DAILY, json.dumps({"day": day, "n": used + searched}))
        except Exception:  # noqa: BLE001
            pass
    if added:
        merged = load_candidates(bot.db) + added
        _status_ord = {"pending": 0, "waiting": 1, "failed": 2}
        merged.sort(key=lambda c: (_status_ord.get(str(c.get("status") or ""), 3), -rank_score(c)))
        from dealbot.dashboard import reel_pick

        # 새 기준(주인 12/25) — 인스타 후보도 같은 표·같은 OK 문 (12/30 같은 출처 계정 되풀이도)
        reel_pick.annotate(merged, reel_pick.cfg_from(bot), reels=reel_pick.reels_from_db(bot.db))
        save_candidates(bot.db, merged)
    return {"ok": True, "ig_added": len(added), "ig_searched": searched, "ig_dropped_reported": dropped_reported}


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
    auto_n = sum(1 for r in pub_today if r.get("track") in ("auto", "auto_pick"))
    share_n = len(pub_today) - auto_n
    detail = f" (자동 {auto_n} · 공유 {share_n})" if pub_today else ""
    return f"오늘 릴스 {len(pub_today)}편 올림{detail} · DM {dm_st['dm_sent']}건 · 클릭 {dm_st['clicks']}회"


def _waiting_retry_due(
    bot: Any,
    *,
    now_utc: datetime,
    now_local: datetime,
    tz_name: str,
) -> bool:
    """예산 대기(waiting) 후보 자동 재시도 시점인지 확인한다.
    - 대기 후보가 있고, 하루 8회 상한 안이며, 시간당 쿠팡 reel 몫이 available() 이어야 함.
    - 00~07시 KST 한가한 시간대 우선(20분 간격) · 공용 몫이 완전히 비어 있으면 15분 간격 · 평시는 1시간 간격."""
    if not any(c.get("status") == "waiting" for c in load_candidates(bot.db)):
        return False
    if _daily_search_used(bot.db, tz_name=tz_name, now=now_utc) >= REEL_SEARCH_DAILY_CAP:
        return False

    coupang = getattr(bot, "coupang", None)
    cp_budget = (getattr(coupang, "budget", None) if coupang is not None else None) or getattr(bot, "budget", None)
    shared_idle = True
    if cp_budget is not None:
        if hasattr(cp_budget, "available") and not cp_budget.available(REEL_SEARCH_KIND):
            return False
        if hasattr(cp_budget, "usage"):
            try:
                shared_idle = sum(int(v) for v in (cp_budget.usage() or {}).values()) == 0
            except Exception:  # noqa: BLE001
                shared_idle = False

    last_raw = bot.db.kv_get(KV_LAST_WAITING_RETRY_AT)
    if not last_raw:
        return True
    try:
        elapsed = now_utc - datetime.fromisoformat(last_raw)
    except ValueError:
        return True

    if 0 <= now_local.hour < 7:
        return elapsed >= timedelta(minutes=WAITING_RETRY_OFFPEAK_MINUTES)
    if shared_idle:
        return elapsed >= timedelta(minutes=WAITING_RETRY_IDLE_MINUTES)
    return elapsed >= timedelta(minutes=WAITING_RETRY_INTERVAL_MINUTES)


async def tick(bot: Any, *, now: datetime | None = None) -> list[str]:
    """dashboard_loop 1분 주기에서 호출: 매일 1회 후보 발굴 + 예산 대기 후보 자동 재시도 + 완전 자동 갈래 실행."""
    ran: list[str] = []
    desk = getattr(getattr(getattr(bot, "dashboard", None), "api", None), "dealreel", None)
    if desk is None:
        return ran

    tz_name = str(getattr(getattr(getattr(bot, "settings", None), "app", None), "timezone", None) or "Asia/Seoul")
    tz = ZoneInfo(tz_name)
    now_utc = now or datetime.now(UTC)
    now_local = now_utc.astimezone(tz)
    today_str = now_local.strftime("%Y-%m-%d")

    # 0) 완전 자동 (주인 12/29 — 찾기 하루 몇 번 · 자동 OK · 제작 · 발행 · 알림). 켜져 있으면 아래 '하루 1회 찾기'는 그 시각표가 맡는다
    from dealbot.dashboard import reel_auto as _reel_auto

    auto_on = _reel_auto.is_on(bot)
    try:
        ran.extend(await _reel_auto.tick(bot, desk, now=now_utc))
    except Exception:  # noqa: BLE001 — 자동이 망가져도 아래 대기 재시도는 그대로
        log.exception("reel_finder: 완전 자동 tick 실패")

    # 1) 매일 1회 유튜브 공식 API 후보 발굴 (YOUTUBE_API_KEY 설정 시, 오전 08시 이후)
    if not auto_on and os.environ.get("YOUTUBE_API_KEY", "").strip() and now_local.hour >= 8:
        if bot.db.kv_get(KV_LAST_FIND_DAY) != today_str:
            res = await desk.find_candidates()
            bot.db.kv_set(KV_LAST_FIND_DAY, today_str)
            if res.get("added"):
                ran.append(f"reel_find:{res['added']}")

    # 2) 예산 대기(waiting) 후보 자동 재시도 (00~07시 KST 우선 · 공용 몫 비면 즉시/평시 1시간마다 · 상한 그대로)
    if _waiting_retry_due(bot, now_utc=now_utc, now_local=now_local, tz_name=tz_name):
        bot.db.kv_set(KV_LAST_WAITING_RETRY_AT, now_utc.isoformat(timespec="seconds"))
        retry_res = await desk.retry_waiting_candidates(now=now_utc)
        ran.append(f"reel_retry:{retry_res.get('added', 0)}")

    # 3) ① 완전 자동 갈래 (Pexels/Pixabay 키 또는 브랜드 공식 영상이 있을 때, 6시간 간격 체크 — 퀄리티 미달 시 미발행)
    #    주인 12/30 10:28: 다시 끔 (dealreel.STOCK_AUTO_ENABLED False — 스톡 영상은 AI 티, 실제 물건 영상만) — 키·공식 영상이 있어도 돌지 않는다
    from dealbot.dashboard import dealreel as _dealreel

    if not _dealreel.STOCK_AUTO_ENABLED:
        return ran
    if (os.environ.get("PEXELS_API_KEY", "").strip() or os.environ.get("PIXABAY_API_KEY", "").strip() or list_official_videos(bot.db)) and 9 <= now_local.hour <= 21:
        last_raw = bot.db.kv_get(KV_LAST_AUTO_AT)
        due = True
        if last_raw:
            try:
                due = (now_utc - datetime.fromisoformat(last_raw)) >= timedelta(hours=6)
            except ValueError:
                due = True
        if due:
            bot.db.kv_set(KV_LAST_AUTO_AT, now_utc.isoformat(timespec="seconds"))
            auto_res = await desk.run_auto_legal()
            if auto_res.get("published"):
                ran.append(f"reel_auto:{auto_res.get('reel_id', '')}")
    return ran
