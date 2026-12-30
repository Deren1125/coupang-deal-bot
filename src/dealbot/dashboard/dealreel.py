"""대시보드 '딜' 탭 '릴스 후보 · 만들기 · 자동 발행' 백엔드 API (주인 12/10 결정 · @oneul_hot_deal).

주인 결정(12/10):
  - 사진으로 만드는 릴스는 그만 — 영상만 올림.
  - 계정은 넓게(핫딜·유용한 물건·새 물건·주인 앱 홍보).
  - 주인 레퍼럴(쿠팡 파트너스·토스 쉐어·링크프라이스, 주인 아이디 붙은 링크)이 없는 물건은
    후보·만들기·올리기·DM 모두 금지 (네이버 제외) — 서버가 3중으로 막음.
  - 두 갈래 병행:
    ① 완전 자동: 합법적으로 자동 확보 가능한 영상(Pexels·Pixabay API·브랜드 공식 허락 영상) →
       퀄리티 기준 통과 시 자동 편집 → 7항목 자동 검사 → 바로 발행 + 댓글→DM.
    ② 블로그 수준: 유튜브 공식 API 바이럴 후보 카드 → 주인은 원본 저장→공유(PWA Web Share Target)만 →
       해당 후보 자동 연결 → 쇼츠 서버 편집 → 7항목 자동 검사 → 바로 발행 + 댓글→DM.
  - 저녁 하루 요약 한 줄: 올린 릴스 · DM 보낸 수 · 클릭.

경로:
  GET  /dashboard/api/dealreel/state            — 후보·딜(레퍼럴 검증됨)·릴스 목록·신고 출처·오늘 요약 1줄
  POST /dashboard/api/dealreel/find             — 유튜브 공식 API 바이럴 후보 찾기 + 상품/레퍼럴 매칭
  POST /dashboard/api/dealreel/candidate_open   — '원본 열기' 기록 (PWA 공유 시 해당 후보 자동 연결용)
  POST /dashboard/api/dealreel/candidate_upload — 후보 카드에서 저장한 영상 바로 올리기→자동 편집·검사·발행
  POST /dashboard/api/dealreel/candidate_skip   — 후보 건너뛰기
  POST /dashboard/api/dealreel/auto_run         — ① 완전 자동 갈래 1회 실행(합법 무료/공식 영상)
  POST /dashboard/api/dealreel/upload           — 폰 영상 올리기 (.mp4/.mov, 100MB 안 · 스트리밍)
  POST /dashboard/api/dealreel/make             — 영상 릴스 만들기 (auto_publish=true 면 검사 후 바로 발행+DM)
  POST /dashboard/api/dealreel/publish          — 7항목 사전 자동 검사 통과 시 @oneul_hot_deal 발행 + 댓글→DM
  POST /dashboard/api/dealreel/status           — 신고/삭제 처리 → 출처 재사용 차단 + DM 끄기 + 인스타 지우기 시도(안 되면 큰 알림)
  GET  /dashboard/api/dealreel/preview          — 미리보기 영상 (쇼츠 서버 mp4 를 같은 출처로 중계 · Range)
  POST /dashboard/api/dealreel/discard          — 미리보기 버리기 (발행 안 함 · 후보는 다시 대기)
  POST /dashboard/api/dealreel/candidate_retry  — 실패한 후보를 다시 대기로 (인스타 받기 실패는 다시 안 받음)
  POST /dashboard/api/dealreel/takedown_done    — '인스타에서 직접 지웠어요' (알림 내리기)

주인 결정(12/23):
  (2) 받기·편집이 끝나면 미리보기에 두고 주인이 '발행'을 눌러야 올린다 (7항목 검사는 발행 때 그대로).
  (3) 신고 처리 때 인스타에서도 지운다 — API 가 안 되면(인스타 로그인 토큰은 미지원) 큰 알림 + 게시물 바로 가기.
      출처 제외는 표시 이름 + 채널 ID + 영상 주소로, store.json 과 kv 두 곳에.
  (4) 인스타 공개 릴스도 후보로 (로그인·쿠키 없음 · 막히면 다시 시도 없이 '폰에서 저장').
  (5) 가격 카드 배경에 상품 사진 — 쇼츠 서버에 card_bg_* 로 넘긴다. (주인 12/30: 흐리게 하지 않음 · blur 0 · 어둡게 0.25)
  POST /dashboard/share                         — PWA Web Share Target(영상 파일 수신 → 후보 자동 연결→자동 발행)

12/23 2차 검수 (코드로 잠금):
  - 인스타 후보는 한 번 실패하면(까닭 무관) 영구 '폰에서 저장' — 버리기·실패 표시 지우기로 안 풀림, 그 주소는 어느 길로도 쇼츠 서버에 다시 안 감.
  - 게시물 번호는 지어내지 않는다 — 인스타가 번호를 안 주면 published_unconfirmed (DM 안 켬 · 다시 발행 안 됨 · 급한 알림).
  - 스톡 '완전 자동' 갈래(run_auto_legal · auto_run)는 STOCK_AUTO_ENABLED 코드 상수 — 주인 12/30 10:28 다시 끔 (아침 fdc89b7 켬을 되돌림:
    스톡 영상은 AI 티가 나서 사고 싶지 않다 — 실제 신박한 물건을 실제로 쓰는 영상만). 켜면 키·공식 영상 없을 때 건너뜀·라이선스 확인 영상만 (코드는 남김).
  - 신고 처리 순서: 상태 저장 → DM 끔 → 출처 영구 제외 → 같은 출처 후보·미리보기 버림 → 인스타 지우기 (지우기가 실패해도 앞의 것은 끝나 있음).
    같은 출처로 올린 다른 릴스는 알림(reel_takedown · 급함 · 게시물 링크)에 적는다.
  - 발행은 하루 DAILY_PUBLISH_CAP(2)편까지, 24시간 넘었거나 가격이 바뀐 미리보기는 발행 안 됨.

주인 결정(12/24 — Muse 쇼핑 릴스 조사는 참고만, 논리가 서는 것만 · 규칙은 reel_copy.py):
  - 두 형식: single(15~25초 · 상품 1개) · list(40~60초 · 상품 딱 3개 · 유튜브 후보만). 하루 계획 = 리스트에 쓸 후보가 3개 모이면
    single 1 + list 1, 아니면 single 2 (list 는 하루 1편까지 — 발행 때 코드로 막음). 하루 2편·미리보기 뒤 발행은 그대로.
  - 가격 띠를 첫 3초 안에(쇼츠 서버) · 광고 고지는 영상 시작·끝 + 캡션 첫 줄 '광고 · 제휴 링크로 수수료를 받습니다'.
  - 댓글 낱말을 릴스마다 상품 낱말(한글 2~4자)로 — 릴스 기록 comment_keyword 에 적고 DM 은 그 낱말과 '링크' 둘 다 받음.
  - 가격 확인 시각(price_checked_at)을 영상·캡션·DM 첫 문장에. 확인 시각을 모르는 딜은 옛 틀 그대로(지어내지 않음).
  - 쇼츠 서버가 옛 판이면(답에 reel_format 없음) 옛 틀·'링크' 그대로 적는다. list 는 새 판에서만.
  POST /dashboard/api/dealreel/list_make        — 리스트 릴스(3개) 만들기 시작 (뒤에서 돎 → 미리보기 · state 의 list_job 으로 진행 표시)

주인 12/28 (벤치마크 ig_shopping_reels_bench_1228 — reel_plan.py): OK 한 후보마다 만들기 전 '시험안 장면표'(상품 하나 12~15초 ·
  모음 3가지 25~30초 — OK 한 셋 모두 깨끗한 영상일 때만)를 후보 표 그 줄 밑에 보여 준다.
  POST /dashboard/api/dealreel/plan_request     — '이대로 제작 부탁' (kv dealreel:plan_requests + 보드 한 줄 · 받기 때 storyboard 칸으로 감)
  POST /dashboard/api/dealreel/plan_rewrite     — '다시 쓰기' (다음 변형 · format=single 이면 한 상품 틀)

주인 12/29 08:2x ('나는 풀자동을 원해 발행까지 전부' — reel_auto.py · 설정 deal_reel.auto): 켜져 있으면
  후보 찾기 하루 3번 → 기준 통과 후보 자동 OK(주 3·하루 1) → 한 상품 장면표 → 쇼츠 서버 제작 → 깨끗함·7항목·광고 고지·안 쓰는 말 검사
  → 주인 '발행' 누름 없이 발행 → 알림(릴스 주소 + '내리기'). 미리보기에 있는 다른 릴스도 검사 뒤 올린다.
  PREVIEW_BEFORE_PUBLISH 는 자동이 꺼졌을 때(설정 끔·주인 '자동 끄기') 그대로 돈다.
  POST /dashboard/api/dealreel/auto_switch      — '자동 끄기' / '자동 다시 켜기' {on} (kv dealreel:auto_off)

주인 12/30 12:3x (쇼핑 릴스 원본 = 실제 그 상품을 쓰는 유튜브·인스타 영상을 퍼와 우리 자막·효과 · 스톡·AI 영상 금지):
  후보 고르기는 reel_pick (앞 3초 '불편→해결' 가점 · 물건 맞춤 근거 · 신박 먼저·'예쁜 영상' 감점 · 같은 출처 계정 14일 1편).
  쇼츠 서버로 원본 소리 끔(source_audio 'mute') · 화면 출처 표기(source_credit_overlay) — reel_auto.source_handling_fields.
  POST /dashboard/api/dealreel/strike           — '경고 받음' / '경고 기록 지우기' (kv dealreel:ig_strike — 기록되면 자동 발행 멈춤)
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import httpx

from dealbot.dashboard import reel_auto, reel_copy, reel_finder, reel_pick, reel_plan
from dealbot.dashboard.login import SESSION_COOKIE, cookie_values
from dealbot.publisher import ig_dm

log = logging.getLogger(__name__)

JT = "application/json; charset=utf-8"
API_PREFIX = "/dashboard/api/dealreel"
SHARE_PATH = "/dashboard/share"
MAX_VIDEO_BYTES = 100 * 1024 * 1024  # 100 MB
MAX_THUMB_BYTES = 512 * 1024  # 512 KB (YouTube hqdefault.jpg ~ 10-40KB)
MAX_THUMB_CACHE = 80
# 1x1 회색(#2e3440) PNG 자리표시 그림 — 네트워크 차단·일시 실패 시 콘솔 404 없이 표시(캐시 미저장)
_THUMB_PLACEHOLDER_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGPQM3EAAAE2AKMD+A/IAAAAAElFTkSuQmCC"
)
ALLOWED_EXTS = (".mp4", ".mov", ".m4v")
UPLOAD_ID_RE = re.compile(r"^dr_[a-z0-9]{12,32}$")
REEL_ID_RE = re.compile(r"^rl_[a-z0-9]{8,32}$")
YT_VID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
IG_DM_KV_KEY = ig_dm.KV_POSTS
KV_SHARE_NOTICE = "dealreel:last_share_notice"
CTA_LINE = "💬 '링크' 댓글 → DM 으로 보내드려요"

# 서버가 로그인하거나 차단을 우회해서 받으면 안 되는 도메인 (주인 12/15: 인스타 공개 릴스만 쇼츠 서버가 로그인 없이 1회 시도)
NO_LOGIN_BYPASS_DOMAINS: tuple[str, ...] = (
    "tiktok.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
    "threads.net",
    "facebook.com",
    "fb.watch",
    "x.com",
    "twitter.com",
)
INSTAGRAM_DOMAINS: tuple[str, ...] = ("instagram.com", "instagr.am")
_IG_PUBLIC_VIDEO_PATH_RE = re.compile(r"^/(?:(?:[A-Za-z0-9._-]+/)?(?:reel|reels|p)/[A-Za-z0-9_-]+)", re.IGNORECASE)
LOGIN_BLOCK_GUIDE = "틱톡 등 로그인이나 차단이 필요한 주소는 서버에서 받지 않아요 — 폰에 저장해서 파일로 올려 주세요"
IG_FETCH_FAIL_NOTE = "받기 실패(인스타) — 폰에서 저장해 직접 올리기"
IG_NO_RETRY_NOTE = "인스타 영상은 서버에서 다시 받지 않아요 — 폰에서 저장해 직접 올려 주세요"
KV_REPORTED = "dealreel:reported_sources"  # 신고 출처 제외 목록 두 번째 사본 (store.json 이 없어져도 남게)
PREVIEW_NOTE = "미리보기 — 확인하고 '발행'을 눌러야 올라가요"
PREVIEW_MAX_AGE_HOURS = 24  # 미리보기가 이보다 오래되면 가격이 달라졌을 수 있어 다시 받게 함
MAX_PREVIEW_BYTES = 60 * 1024 * 1024
MAX_PREVIEW_CACHE = 12
RANGE_RE = re.compile(r"^bytes=([0-9]{0,15})-([0-9]{0,15})$")
RANGE_CHUNK = 4 * 1024 * 1024
TAKEDOWN_MANUAL = "manual_needed"
# 주인 12/23 (2차 검수): 하루 발행 상한 — 코드로 막는다 (설정 deal_reel.daily_publish_cap 은 낮추기만 됨)
DAILY_PUBLISH_CAP = 2
# 스톡(Pexels·Pixabay)·브랜드 허락 공식 영상 '완전 자동' 갈래 — 주인 12/30 10:28 — 스톡 영상은 AI 티, 실제 물건 영상만 → 다시 끔
# (12/30 아침 fdc89b7 '무료 허가 영상 자동으로 써' 켬을 되돌림 · 12/15·12/23 접음과 같음). 아래 켰을 때의 규칙은 코드에 남김 (꺼져 있어 안 돎).
# 코드 상수 (설정으로 켜고 끄는 칸 없음). 키가 없으면 조용히 건너뜀 · 상업 이용 라이선스가 확인된 영상만(rights stock_license·brand_authorized) ·
# 레퍼럴 상품만 · 미리보기 → (완전 자동이 켜져 있으면) 자동 발행 문(광고 고지·안 쓰는 말·쇼츠 깨끗함·하루 2편·발행 시각 창) 그대로.
STOCK_AUTO_ENABLED = False
STOCK_NO_KEY_NOTE = "무료 영상 키(Pexels·Pixabay)도 브랜드 허락 공식 영상도 없어 건너뛰었어요"
STOCK_AUTO_OFF_NOTE = "완전 자동(스톡 영상) 갈래는 접었어요 — 후보에서 '서버로 받기'나 저장 영상 올리기로 만들어 주세요"
KV_IG_FAILED_URLS = "dealreel:ig_failed_urls"  # 한 번이라도 받기에 실패한 인스타 주소 (다시 쇼츠 서버로 보내지 않음 — 지우는 길 없음)
IG_FAILED_URLS_MAX = 500
IG_ANY_FAIL_TAIL = " — 인스타 영상은 다시 받지 않아요 (폰에서 저장해 직접 올리기)"
IG_DISCARD_NOTE = "미리보기를 버렸어요 — 인스타 영상은 서버로 다시 받지 않아요 (폰에 저장한 영상으로 다시 올리기)"
# 주인 12/23 (3차 검수): 미리보기 뒤 발행은 코드 상수 — 설정으로 끌 수 없다 (STOCK_AUTO_ENABLED 와 같은 방식)
PREVIEW_BEFORE_PUBLISH = True
# 인스타 주소는 릴스 코드로 맞춘다 (/reel/·/reels/·/p/·/tv/ · 앞에 /계정/ · www·m·instagr.am · 쿼리·# 무시) — 모양만 바꾼 같은 릴스가 '다시 받지 않음'을 못 지나가게
_IG_CODE_PATH_RE = re.compile(r"(?:^|/)(?:reel|reels|p|tv)/([A-Za-z0-9_-]{5,40})(?:/|$)", re.IGNORECASE)
KV_IG_FETCHING = "dealreel:ig_fetching"  # 지금 쇼츠 서버로 보내 받는 중인 인스타 주소 {열쇠: 시작 시각} — 보내기 전에 적는다 (동시에 두 번 안 보냄 · 중간에 죽으면 실패로)
KV_IG_STOP_DAY = "dealreel:ig_stop_day"  # 인스타 받기가 실패한 날(앱 시간대 날짜) — 그날은 어떤 인스타 후보도 받지 않는다
IG_FETCHING_NOTE = "이 인스타 영상은 지금 받는 중이에요 — 잠시 뒤 미리보기를 봐 주세요"
IG_DAY_STOP_NOTE = "오늘 인스타 받기가 한 번 막혀서 내일까지 인스타 영상은 서버로 받지 않아요 — 폰에서 저장해 직접 올려 주세요"
IG_DIED_NOTE = "받는 중에 프로그램이 꺼졌어요"
UNCONFIRMED = "published_unconfirmed"  # 발행은 됐다는데 인스타 게시물 번호를 못 받음 — DM 안 켬 · 다시 발행 안 됨
PUBLISHED_STATES = ("published", UNCONFIRMED)
_FAKE_MEDIA_ID_RE = re.compile(r"^(?:reel_\d+|dry-run|none|null|0)$", re.IGNORECASE)
TAKEDOWN_API_DONE = "api_deleted"
TAKEDOWN_MANUAL_DONE = "manual_done"

PRICE_HISTORY_DAYS = 30
PRICE_SOURCE_HISTORY = "최근 30일 평소가"
PRICE_SOURCE_COUPANG = "쿠팡 표시가"

MALL_DISCLOSURES: dict[str, str] = {
    "coupang": "광고 · 쿠팡 파트너스 활동으로 일정액의 수수료를 제공받을 수 있습니다",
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


def _norm_source_url(url: str) -> str:
    """영상 주소 비교용 (쿼리·끝 빗금·www·대소문자 무시). 유튜브는 영상 ID 로 맞춘다."""
    u = str(url or "").strip()
    if not u.startswith(("http://", "https://")):
        return ""
    pr = urllib.parse.urlparse(u)
    host = (pr.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    if host == "m.youtube.com":
        host = "youtube.com"
    path = (pr.path or "").rstrip("/")
    if host.startswith("m.") and is_instagram_url(u):
        host = host[2:]
    if is_instagram_url(u):
        m = _IG_CODE_PATH_RE.search(pr.path or "")
        if m:
            return f"instagram.com/reel/{m.group(1).lower()}"
        if host.endswith("instagr.am"):
            host = "instagram.com"
    if host in ("youtube.com", "youtu.be"):
        vid = ""
        if host == "youtu.be":
            vid = path.strip("/")
        elif path.startswith("/shorts/"):
            vid = path.split("/")[2] if len(path.split("/")) > 2 else ""
        else:
            vid = (urllib.parse.parse_qs(pr.query).get("v") or [""])[0]
        if vid:
            return f"youtube:{vid}"
    return f"{host}{path}".lower() if host else ""


def source_keys(credit: str = "", *, channel_id: str = "", source_url: str = "") -> list[str]:
    """신고 출처 제외에 쓰는 열쇠들 — 표시 이름(옛 열쇠 그대로) · 채널 ID(ch:…) · 인스타 계정(ig:…) · 영상 주소(url:…).
    표시 이름은 채널이 바꿀 수 있어서 채널 ID·주소를 같이 적는다 (주인 12/23)."""
    keys: list[str] = []
    ck = credit_key(credit)
    if ck:
        keys.append(ck)
    cid = str(channel_id or "").strip()
    if cid:
        keys.append(cid.lower() if cid.lower().startswith("ig:") else f"ch:{cid}")
    nu = _norm_source_url(source_url)
    if nu:
        keys.append(f"url:{nu}")
        pr = urllib.parse.urlparse(str(source_url).strip())
        if is_instagram_url(source_url):
            first = (pr.path or "").strip("/").split("/")[0].lower()
            if first and first not in ("reel", "reels", "p", "tv", "stories", "explore"):
                keys.append(f"ig:{first}")
    if is_instagram_url(source_url) and ck and re.fullmatch(r"[a-z0-9._]{1,30}", ck):
        keys.append(f"ig:{ck}")
    out: list[str] = []
    for k in keys:
        if k and k not in out:
            out.append(k)
    return out


def reported_hit(reported: dict[str, Any] | None, *, credit: str = "", channel_id: str = "", source_url: str = "") -> dict[str, Any] | None:
    """신고된 출처면 그 기록, 아니면 None."""
    if not reported:
        return None
    for k in source_keys(credit, channel_id=channel_id, source_url=source_url):
        hit = reported.get(k)
        if hit is not None:
            return hit if isinstance(hit, dict) else {"key": k}
    return None


def _byte_range(raw: str | None, size: int) -> tuple[int, int] | str | None:
    """Range 머리 하나 → (처음, 끝 포함). 없거나 모르는 모양이면 None(전체), 파일 밖이면 'bad'(416)."""
    m = RANGE_RE.match((raw or "").strip().lower())
    if m is None or (not m.group(1) and not m.group(2)):
        return None
    if not m.group(1):
        n = int(m.group(2))
        return (max(0, size - n), size - 1) if n > 0 and size > 0 else "bad"
    start = int(m.group(1))
    end = min(int(m.group(2)), size - 1) if m.group(2) else min(size - 1, start + RANGE_CHUNK - 1)
    return (start, end) if start < size and start <= end else "bad"


def is_instagram_url(url: str) -> bool:
    u = str(url or "").strip()
    if not u:
        return False
    host = (urllib.parse.urlparse(u).hostname or "").lower().strip(".")
    return any(host == d or host.endswith("." + d) for d in INSTAGRAM_DOMAINS)


def real_media_id(raw: Any) -> str:
    """인스타가 돌려준 진짜 게시물 번호만 — 숫자로만 된 것 (없거나 다른 모양이면 ''). 예전 코드가 지어낸 'reel_<시각>' 은 진짜가 아니다."""
    mid = str(raw if raw is not None else "").strip()
    if _FAKE_MEDIA_ID_RE.fullmatch(mid) or not re.fullmatch(r"[0-9]{1,64}", mid):  # 숫자만 — 지우기 길(_takedown_instagram)과 같은 기준
        return ""
    return mid


def is_ig_candidate(cand: dict[str, Any] | None) -> bool:
    """인스타 주소 후보인가 (받기에 한 번 실패하면 영구 '폰에서 저장')."""
    if not isinstance(cand, dict):
        return False
    return (str(cand.get("platform") or "") == "instagram"
            or is_instagram_url(str(cand.get("source_url") or ""))
            or is_instagram_url(str(cand.get("video_url") or "")))


def is_ig_download_failure(msg: str = "", *, code: str = "", video_url: str = "") -> bool:
    """쇼츠 서버가 인스타 영상 받기 실패(로그인 필요·차단 등)를 돌려줬는지 판별한다."""
    low_msg = str(msg or "").lower()
    low_code = str(code or "").lower()
    if low_code in ("ig_download_failed", "instagram_download_failed", "ig_fetch_failed", "instagram_login_required"):
        return True
    has_ig_hint = ("인스타" in low_msg) or ("instagram" in low_msg) or ("ig_" in low_code) or is_instagram_url(video_url)
    has_fail_hint = (
        "받기 실패" in low_msg
        or "download_failed" in low_code
        or "download_failed" in low_msg
        or "login" in low_msg
        or "로그인" in low_msg
        or "차단" in low_msg
        or "직접 올리기" in low_msg
        or "yt-dlp" in low_msg
        or "ytdlp" in low_msg
    )
    return bool(has_ig_hint and has_fail_hint)


def resolve_price_card_basis(
    db: Any,
    deal: dict[str, Any],
    *,
    days: int = PRICE_HISTORY_DAYS,
    now: datetime | None = None,
) -> dict[str, Any]:
    """가격 카드 '평소가'와 '~원까지 내려왔어요' 후크 허용 여부를 price_history 최근 30일 기록으로 계산한다.

    - price_history 최근 30일 기록 있음: regular_price=30일 평균가, regular_price_source='최근 30일 평소가',
      현재가가 30일 평균가보다 실제로 낮을 때만 price_drop_hook_allowed=True.
    - price_history 최근 30일 기록 없음: regular_price_source='쿠팡 표시가'(쿠팡/기본),
      price_drop_hook_allowed=False (내림 기록 없음 → '~원까지 내려왔어요' 후크 금지).
    """
    price = max(0, int(deal.get("price") or 0))
    pid = str(deal.get("product_id") or "").strip()
    if not pid:
        lid = str(deal.get("link_id") or "").strip()
        if ":" in lid:
            pid = lid

    stats = None
    if db is not None and pid and hasattr(db, "price_stats"):
        try:
            stats = db.price_stats(pid, days=days, now=now)
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: price_stats lookup failed (%s): %s", pid, exc)
            stats = None

    if stats is not None and int(getattr(stats, "count", 0) or 0) > 0 and getattr(stats, "avg", None):
        avg_won = int(round(float(stats.avg)))
        regular = avg_won if avg_won > 0 else price
        min_won = int(stats.min) if (getattr(stats, "min", None) and int(stats.min) > 0) else price
        has_drop = bool(price > 0 and regular > price)
        pct = int(round((1.0 - price / float(regular)) * 100.0)) if (regular > price > 0) else 0
        return {
            "regular_price": regular,
            "regular_price_source": PRICE_SOURCE_HISTORY,
            "lowest_price": min_won,
            "discount_pct": max(0, min(95, pct)),
            "has_price_drop_record": has_drop,
            "price_drop_hook_allowed": has_drop,
            "price_history_count": int(stats.count),
        }

    # 최근 30일 price_history 기록 없음 → '쿠팡 표시가' (또는 해당 몰 표시가), 내림 기록 없음
    reg_raw = int(deal.get("regular_price") or 0)
    regular = reg_raw if reg_raw >= price else price
    shop_low = str(deal.get("shop") or "").strip().lower()
    mall_label = str(deal.get("mall") or "").strip()
    if shop_low == "coupang" or not shop_low or "쿠팡" in mall_label:
        source_label = PRICE_SOURCE_COUPANG
    else:
        source_label = f"{mall_label} 표시가" if mall_label else PRICE_SOURCE_COUPANG
    pct = int(round((1.0 - price / float(regular)) * 100.0)) if (regular > price > 0) else 0
    return {
        "regular_price": regular,
        "regular_price_source": source_label,
        "lowest_price": 0,
        "discount_pct": max(0, min(95, pct)),
        "has_price_drop_record": False,
        "price_drop_hook_allowed": False,
        "price_history_count": 0,
    }


def check_video_url(url: str) -> str:
    """공개 영상 주소 검사 — 사진 주소 및 로그인·차단 우회가 필요한 주소는 거부하고 폰 저장 안내."""
    u = str(url or "").strip()
    if not u:
        return ""
    parsed = urllib.parse.urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("영상 주소는 http:// 또는 https:// 공개 주소로 넣어 주세요")
    if reel_finder.looks_like_image_url(u):
        raise ValueError("사진 주소는 사용할 수 없어요 — 영상 파일이나 공개 영상 주소를 넣어 주세요")
    host = (parsed.hostname or "").lower().strip(".")
    for blocked in NO_LOGIN_BYPASS_DOMAINS:
        if host == blocked or host.endswith("." + blocked):
            raise ValueError(LOGIN_BLOCK_GUIDE)
    if is_instagram_url(u):
        if not _IG_PUBLIC_VIDEO_PATH_RE.match(parsed.path or ""):
            raise ValueError("인스타 스토리·비공개 경로는 받을 수 없어요 — 공개 릴스 주소(/reel/…)이거나 폰에 저장해서 올려 주세요")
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


def build_reel_caption(
    deal: dict[str, Any], *, source_credit: str = "", highlights: list[str] | None = None, reel: dict[str, Any] | None = None,
) -> str:
    """@oneul_hot_deal 릴스 본문(캡션) — 첫 줄 광고 고지 + 가격·핵심 + 댓글→DM CTA + 영상 출처.
    12/24 형식 릴스(reel.reel_format = single·list)는 reel_copy.build_caption 틀(댓글 낱말·확인 시각·해시태그 5개까지)."""
    if reel and reel.get("reel_format") in reel_copy.REEL_FORMATS:
        cap = reel_copy.build_caption({**reel, "deal": reel.get("deal") or deal, "source_credit": reel.get("source_credit") or source_credit})
        return reel_auto.with_caption_must(cap, reel)  # 쇼츠 약속 v2 caption_must_include (음악 출처) 그대로
    cap = _build_plain_caption(deal, source_credit=source_credit, highlights=highlights)
    return reel_auto.with_caption_must(cap, reel) if reel else cap


def _build_plain_caption(deal: dict[str, Any], *, source_credit: str = "", highlights: list[str] | None = None) -> str:
    disc = str(deal.get("disclosure") or "").strip()
    if not disc:
        disc = _disclosure_for_mall(str(deal.get("shop") or ""), str(deal.get("mall") or "핫딜"))
    elif "광고" not in disc:
        disc = f"광고 · {disc}"

    title = str(deal.get("title") or "").strip()
    price = int(deal.get("price") or 0)
    reg = int(deal.get("regular_price") or 0)
    pct = int(deal.get("discount_pct") or 0)
    mall = str(deal.get("mall") or "핫딜").strip()

    lines = [disc, ""]
    reg_src = str(deal.get("regular_price_source") or "").strip()
    # 30일 가격 기록에서 온 값은 평균이다 → '평소가' 대신 '최근 30일 평균가'로 적는다 (12/24 검수)
    reg_label = reel_copy.BASIS_LABEL if "30일" in reg_src else ("평소가" if (not reg_src or "평소가" in reg_src) else reg_src)
    if pct >= 5 and reg > price:
        lines.append(f"🔥 {title}")
        lines.append(f"{reg_label} {reg:,}원 → 지금 {price:,}원 (-{pct}% · {mall})")
    else:
        lines.append(f"🔥 {title}")
        lines.append(f"지금 {price:,}원 ({mall})")

    hl = [re.sub(r"\s+", " ", str(x or "")).strip() for x in (highlights or []) if str(x or "").strip()]
    hl = [h for h in hl if "최저가" not in h]  # '최저가' 말은 캡션에 싣지 않는다 (주인 12/24 — 근거를 댈 수 없는 말)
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


def parse_multipart_share(body_path: Path, content_type: str, out_video_path: Path) -> tuple[dict[str, str], Path | None, str]:
    """PWA Web Share Target multipart/form-data 파일 본문에서 텍스트 필드와 video 파일을 뽑는다."""
    m = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type or "", re.IGNORECASE)
    if not m:
        return {}, None, ""
    boundary = (m.group(1) or m.group(2) or "").encode("latin-1")
    delim = b"--" + boundary
    raw = body_path.read_bytes()
    fields: dict[str, str] = {}
    saved_video: Path | None = None
    orig_filename = ""

    for chunk in raw.split(delim)[1:]:
        if chunk.startswith(b"--"):
            break
        if chunk.startswith(b"\r\n"):
            chunk = chunk[2:]
        if chunk.endswith(b"\r\n"):
            chunk = chunk[:-2]
        sep = chunk.find(b"\r\n\r\n")
        if sep < 0:
            continue
        head_str = chunk[:sep].decode("utf-8", errors="replace")
        body = chunk[sep + 4 :]
        nm = re.search(r'name="([^"]+)"', head_str)
        if not nm:
            continue
        name = nm.group(1)
        fm = re.search(r'filename="([^"]*)"', head_str)
        if fm and body:
            if name in ("video", "file", "media") and saved_video is None:
                orig_filename = urllib.parse.unquote(fm.group(1))[:120]
                out_video_path.parent.mkdir(parents=True, exist_ok=True)
                out_video_path.write_bytes(body)
                saved_video = out_video_path
        else:
            fields[name] = body.decode("utf-8", errors="replace").strip()[:2000]
    return fields, saved_video, orig_filename


# 쇼츠 서버 답을 기다리는 시간. 리스트는 쇼츠 쪽 최악을 덮게 잡는다 (12/24 검수 — 480초는 모자랐음):
# 유튜브 받기 (사이 쉼 최대 40초 + yt-dlp 120초) × 3 = 480 · ffmpeg 렌더 420 · 음성·검사·앞 렌더 기다림 여유 180 → 1080초.
SHORTS_WAIT_SEC = 180.0
SHORTS_LIST_WAIT_SEC = 1080.0
LIST_TIMEOUT_NOTE = "쇼츠 서버가 아직 만드는 중이에요 — 몇 분 뒤 '리스트 릴스 만들기'를 다시 누르면 만들어 둔 것을 그대로 받아요 (영상을 다시 받지 않아요)"
# 가격 카드 배경 칸 — 모음은 items 마다 (맨 위에는 안 올림)
_CARD_BG_KEYS = ("card_bg_photo", "card_bg_image_url", "card_bg_blur", "card_bg_dim")
# 주인 12/30: 쿠팡 상품 사진은 흐리게 하지 않음 (12/23 흐림 18 바꿈) · 글씨 읽힘용 어둡게만 0.25 (옛 0.55)
CARD_BG_BLUR_DEFAULT = 0
CARD_BG_DIM_DEFAULT = 0.25
# 받기 실패가 그 영상 탓이 아닌 경우 (유튜브 하루 상한·막힘·쿠키) — 후보를 실패로 바꾸지 않는다 (다른 3개로 해도 똑같이 안 됨)
_ACCOUNT_WIDE_FAIL = ("하루 상한", "받기 멈춤", "쿠키 없음", "쿠키 만료", "로그인 필요")


SHORTS_JOB_POLL_TIMEOUT_SEC = 15  # 일 확인 GET 한 번 (제작은 쇼츠 서버가 뒤에서 — 여기서 기다리지 않음)


class ShortsTimeout(RuntimeError):
    """쇼츠 서버 답을 기다리다 시간이 넘음 (쇼츠 서버는 계속 만들고 있을 수 있다)."""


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
    is_list = payload.get("reel_format") == "list"
    try:
        with urllib.request.urlopen(req, timeout=SHORTS_LIST_WAIT_SEC if is_list else SHORTS_WAIT_SEC) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {"ok": False, "error": "빈 응답"}
    except urllib.error.HTTPError as exc:
        raw_err = exc.read(64 * 1024).decode("utf-8", errors="replace")
        try:
            err_obj = json.loads(raw_err)
        except ValueError:
            err_obj = None
        # 영상 받기 실패(HTTP 422 · download_failed)는 본문을 그대로 돌려준다 — failed_item(리스트의 몇 번째 영상인지)·
        # error(안내문)를 살려서 그 후보만 실패로 표시하게 (12/24 검수: 예외로 던지면 make_list 가 failed_item 을 못 봄)
        if exc.code == 422 and isinstance(err_obj, dict) and (err_obj.get("download_failed") or "failed_item" in err_obj):
            return {**err_obj, "ok": False, "http_status": 422}
        # 쇼츠 약속 v2: 영상이 깨끗하지 않으면(clean false) 422 + rejected:true — 영상은 안 만듦. 본문(까닭)을 그대로 돌려줌
        if exc.code == 422 and isinstance(err_obj, dict) and err_obj.get("rejected") is True:
            return {**err_obj, "ok": False, "rejected": True, "http_status": 422}
        if isinstance(err_obj, dict):
            msg = str(err_obj.get("detail") or err_obj.get("error") or raw_err)[:300]
        else:
            msg = raw_err[:300] or f"HTTP {exc.code}"
        raise RuntimeError(f"쇼츠 서버 오류({exc.code}): {msg}") from exc
    except TimeoutError as exc:
        raise ShortsTimeout("쇼츠 서버가 아직 만드는 중이에요 (기다림 시간 넘김)") from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise ShortsTimeout("쇼츠 서버가 아직 만드는 중이에요 (기다림 시간 넘김)") from exc
        raise RuntimeError(f"쇼츠 서버 연결 실패: {type(exc).__name__}") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"쇼츠 서버 연결 실패: {type(exc).__name__}") from exc


def _default_poll_shorts_job(shorts_base: str, token: str, job_id: str) -> dict[str, Any]:
    """쇼츠 약속 v2: GET /api/deal-reel/jobs/{job_id} — {status: queued|rendering|done|failed, ...} (동기 · 짧게 — to_thread 에서)."""
    if not shorts_base or not token:
        raise RuntimeError("쇼츠 서버 주소·토큰이 설정되지 않았어요")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", str(job_id or "")):
        return {"status": "failed", "error": "job_id 꼴이 이상해요"}
    url = shorts_base.rstrip("/") + "/api/deal-reel/jobs/" + urllib.parse.quote(str(job_id), safe="")
    req = urllib.request.Request(url, headers={"X-Deal-Reel-Token": token, "Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=SHORTS_JOB_POLL_TIMEOUT_SEC) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw_err = exc.read(64 * 1024).decode("utf-8", errors="replace")
        try:
            err_obj = json.loads(raw_err)
        except ValueError:
            err_obj = None
        if isinstance(err_obj, dict) and (exc.code in (404, 410, 422) or err_obj.get("status")):
            return {"status": err_obj.get("status") or "failed", **err_obj, "http_status": exc.code}
        raise RuntimeError(f"쇼츠 서버 일 확인 오류({exc.code})") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"쇼츠 서버 일 확인 실패: {type(exc).__name__}") from exc


def list_selectable_deals(bot: Any, *, limit: int = 30, only_referral: bool = False) -> list[dict[str, Any]]:
    """딜 탭 '릴스 만들기'에서 고를 수 있는 최근/오늘 딜 목록 (네이버 제외 · 레퍼럴 검증 표시)."""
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

    try:
        rows = db._q(
            "SELECT id, product_id, source, payload, status, created_at FROM deal_queue ORDER BY id DESC LIMIT ?",
            (limit * 3,),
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
        if str(p.shop or "").lower() == "naver":
            continue  # 12/10 주인 결정: 네이버 제외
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
        link_url = str(d.affiliate_url or p.affiliate_url or p.url or "").strip()
        ok_ref, ref_prov = ig_dm.check_owner_referral(link_url, shop=str(p.shop or ""), mall=mall)
        if only_referral and not ok_ref:
            continue
        base_deal = {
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
            "category": str(p.category or ""),
            "disclosure": _disclosure_for_mall(str(p.shop or ""), mall),
            "image_url": str(p.image_url or ""),
            "link_id": f"q{int(r['id'])}",
            "link_url": link_url,
            "has_referral": ok_ref,
            "referral_provider": ref_prov if ok_ref else "",
            "referral_note": "" if ok_ref else ref_prov,
            "status": str(r["status"] or ""),
            "at": str(r["created_at"] or ""),
            "price_checked_at": str(r["created_at"] or ""),  # 이 가격을 본 때 (딜 대기열에 들어온 때)
        }
        base_deal.update(resolve_price_card_basis(db, base_deal))
        deals.append(base_deal)
        if len(deals) >= limit:
            break

    if len(deals) < limit:
        try:
            posts = db.recent_posts(limit * 2)
        except Exception:  # noqa: BLE001
            posts = []
        for idx, po in enumerate(posts):
            pid = str(po.get("product_id") or f"p{idx}")
            price = int(po.get("price") or 0)
            src = str(po.get("source") or "핫딜")
            if price <= 0 or src.lower() == "naver":
                continue
            if any(x.get("product_id") == pid for x in deals):
                continue
            did = f"post_{re.sub(r'[^0-9A-Za-z_-]+', '', pid)[:36]}"
            if did in seen:
                continue
            seen.add(did)
            mall = _shop_name(src)
            link_url = str(po.get("affiliate_url") or "").strip()
            ok_ref, ref_prov = ig_dm.check_owner_referral(link_url, shop=src, mall=mall)
            if only_referral and not ok_ref:
                continue
            post_deal = {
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
                "link_url": link_url,
                "has_referral": ok_ref,
                "referral_provider": ref_prov if ok_ref else "",
                "referral_note": "" if ok_ref else ref_prov,
                "status": "published",
                "at": str(po.get("posted_at") or ""),
            }
            post_deal.update(resolve_price_card_basis(db, post_deal))
            deals.append(post_deal)
            if len(deals) >= limit:
                break

    # 레퍼럴 검증된 딜을 맨 위로 정렬
    deals.sort(key=lambda x: (0 if x.get("has_referral") else 1))
    return deals


class DealReelDesk:
    """딜 탭 '릴스 후보 · 만들기 · 자동 발행' 상태·업로드·제작·발행·신고 출처 관리."""

    KV_KEY = "dealreel:store"

    def __init__(
        self,
        api: Any,
        *,
        shorts_call_fn: Callable[[str, str, dict[str, Any], Path | None], dict[str, Any]] | None = None,
        publish_fn: Callable[[str, str], Any] | None = None,
        youtube_fetch_fn: Callable[..., Any] | None = None,
        stock_fetch_fn: Callable[..., Any] | None = None,
        match_fn: Callable[..., Any] | None = None,
        thumb_fetch_fn: Callable[[str], Any] | None = None,
        ig_delete_fn: Callable[[str], Any] | None = None,
        ig_search_fn: Callable[..., Any] | None = None,
        media_fetch_fn: Callable[[str], Any] | None = None,
        shorts_job_fn: Callable[[str, str, str], dict[str, Any]] | None = None,
    ) -> None:
        self.api = api
        self.bot = api.bot
        self.base_dir = Path(self.bot.settings.data_dir) / "deal_reels"
        self.uploads_dir = self.base_dir / "uploads"
        self.thumbs_dir = self.base_dir / "thumbs"
        self.store_path = self.base_dir / "store.json"
        self.shorts_call_fn = shorts_call_fn or _default_call_shorts_api
        self.publish_fn = publish_fn
        self.youtube_fetch_fn = youtube_fetch_fn
        self.stock_fetch_fn = stock_fetch_fn
        self.match_fn = match_fn
        self.thumb_fetch_fn = thumb_fetch_fn
        self.ig_delete_fn = ig_delete_fn  # (media_id) → {ok, error} — 시험·다른 지우기 길
        self.ig_search_fn = ig_search_fn  # (검색어) → [{title, link, description}] — 인스타 공개 릴스 후보
        self.media_fetch_fn = media_fetch_fn  # (mp4_url) → bytes — 미리보기 영상 받기 (시험)
        self.previews_dir = self.base_dir / "previews"
        self._pub_lock = asyncio.Lock()  # 발행은 한 번에 하나 (하루 상한·두 번 발행을 동시에 눌러도 지키게)
        self._ig_inflight: set[str] = set()  # 이 프로세스가 지금 받는 중인 인스타 열쇠 (KV 표시는 있는데 여기 없으면 = 받다가 죽은 것)
        self._list_task: asyncio.Task[Any] | None = None  # 리스트 릴스 만들기 (뒤에서 한 번에 하나)
        self._list_job: dict[str, Any] = {}
        self._auto_task: asyncio.Task[Any] | None = None  # 12/29 완전 자동 한 바퀴 (뒤에서 한 번에 하나)
        self._auto_job: dict[str, Any] = {}
        self._auto_last: datetime | None = None
        self.shorts_job_fn = shorts_job_fn or _default_poll_shorts_job  # 쇼츠 약속 v2 제작 일 확인 (시험은 가짜)
        self._job_task: asyncio.Task[Any] | None = None

    def _opt(self, name: str, default: Any = True) -> Any:
        return getattr(getattr(self.bot.settings, "deal_reel", None), name, default)

    def _card_bg_fields(self, image_url: Any) -> dict[str, Any]:
        """가격 카드 배경 상품 사진 칸 (주인 12/23 결정 5 · 12/30 '흐리게 하지 마' — 흐림 0·어둡게 0.25 기본). 단일·모음 상품 같은 조건:
        옵션이 켜져 있고 http(s) 이며 영상 주소가 아닐 때만 — 아니면 빈 dict."""
        img_u = str(image_url or "")
        img_path = urllib.parse.urlparse(img_u).path.lower()
        if not (self._opt("card_photo_background") and img_u.startswith(("http://", "https://"))
                and not img_path.endswith((".mp4", ".mov", ".m4v", ".webm"))):
            return {}
        return {
            "card_bg_photo": True,
            "card_bg_image_url": img_u,
            "card_bg_blur": int(self._opt("card_bg_blur", CARD_BG_BLUR_DEFAULT)),
            "card_bg_dim": float(self._opt("card_bg_dim", CARD_BG_DIM_DEFAULT)),
        }

    def _kv_reported(self) -> dict[str, Any]:
        try:
            doc = json.loads(self.bot.db.kv_get(KV_REPORTED) or "{}")
        except Exception:  # noqa: BLE001
            return {}
        return doc if isinstance(doc, dict) else {}

    def _ig_failed_urls(self) -> list[str]:
        try:
            raw = json.loads(self.bot.db.kv_get(KV_IG_FAILED_URLS) or "[]")
        except Exception:  # noqa: BLE001
            return []
        return [str(x) for x in raw if isinstance(x, str)] if isinstance(raw, list) else []

    def _today_local(self, at: datetime | None = None) -> str:
        try:
            tz = ZoneInfo(str(self.bot.settings.app.timezone or "Asia/Seoul"))
        except Exception:  # noqa: BLE001
            tz = ZoneInfo("Asia/Seoul")
        return (at or datetime.now(UTC)).astimezone(tz).date().isoformat()

    def _ig_stop_day(self, day: str = "") -> None:
        """인스타 받기가 막힌 날을 적는다 — 그날은 어떤 인스타 후보도 받지 않는다 (주인 12/23: 막히면 재시도 없음 · 막힌 IP 로 더 안 보냄)."""
        day = day or self._today_local()
        try:
            if day > str(self.bot.db.kv_get(KV_IG_STOP_DAY) or ""):
                self.bot.db.kv_set(KV_IG_STOP_DAY, day)
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: ig stop day 기록 실패: %s", type(exc).__name__)

    def _ig_stopped_today(self) -> bool:
        try:
            return str(self.bot.db.kv_get(KV_IG_STOP_DAY) or "") >= self._today_local()
        except Exception:  # noqa: BLE001
            return True  # 못 읽으면 받지 않는 쪽

    def _ig_fetching(self) -> dict[str, str]:
        try:
            raw = json.loads(self.bot.db.kv_get(KV_IG_FETCHING) or "{}")
        except Exception:  # noqa: BLE001
            return {}
        return {str(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}

    def _ig_fetch_begin(self, url: str) -> bool:
        """쇼츠 서버로 보내기 **전에** '받는 중' 표시를 적는다. 못 적으면 False (보내지 않음)."""
        nu = _norm_source_url(url)
        if not nu:
            return False
        cur = self._ig_fetching()
        cur[nu] = datetime.now(UTC).isoformat(timespec="seconds")
        try:
            self.bot.db.kv_set(KV_IG_FETCHING, json.dumps(cur, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: ig fetching 표시 실패: %s", type(exc).__name__)
            return False
        self._ig_inflight.add(nu)
        return True

    def _ig_fetch_end(self, url: str) -> None:
        nu = _norm_source_url(url)
        self._ig_inflight.discard(nu)
        cur = self._ig_fetching()
        if nu in cur:
            del cur[nu]
            try:
                self.bot.db.kv_set(KV_IG_FETCHING, json.dumps(cur, ensure_ascii=False))
            except Exception as exc:  # noqa: BLE001
                log.warning("dealreel: ig fetching 표시 지우기 실패: %s", type(exc).__name__)

    def _sweep_ig_stale(self) -> None:
        """'받는 중' 표시가 남았는데 이 프로세스가 받고 있지 않다 = 받다가 죽은 것 → 실패로 (그 주소는 다시 안 보냄 · 그날 인스타 쉼)."""
        cur = self._ig_fetching()
        stale = {k: v for k, v in cur.items() if k not in self._ig_inflight}
        if not stale:
            return
        failed = self._ig_failed_urls()
        for k, started in stale.items():
            if k not in failed:
                failed.append(k)
            try:
                self._ig_stop_day(self._today_local(datetime.fromisoformat(started.replace("Z", "+00:00"))))
            except (ValueError, TypeError):
                self._ig_stop_day()
        try:
            self.bot.db.kv_set(KV_IG_FAILED_URLS, json.dumps(failed[-IG_FAILED_URLS_MAX:], ensure_ascii=False))
            self.bot.db.kv_set(KV_IG_FETCHING, json.dumps({k: v for k, v in cur.items() if k not in stale}, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: ig stale 정리 실패: %s", type(exc).__name__)
            return
        cands = reel_finder.load_candidates(self.bot.db)
        changed = False
        for c in cands:
            if not is_ig_candidate(c) or c.get("status") not in ("pending", "waiting"):
                continue
            if stale.keys() & {_norm_source_url(str(c.get("source_url") or "")), _norm_source_url(str(c.get("video_url") or ""))}:
                c["status"] = "failed"
                c["note"] = (IG_DIED_NOTE + IG_ANY_FAIL_TAIL)[:160]
                c["manual_upload_needed"] = True
                changed = True
        if changed:
            reel_finder.save_candidates(self.bot.db, cands)

    def _note_ig_failed(self, url: str, *, stop_day: bool = False) -> None:
        """인스타 주소가 한 번 실패함 — 다시는 쇼츠 서버로 보내지 않게 적어 둔다 (주인 12/23: 막히면 재시도 없음).
        stop_day: 실제로 받기를 시도해 실패한 것 → 그날 인스타 받기를 모두 쉰다."""
        nu = _norm_source_url(url)
        if not nu or not is_instagram_url(url):
            return
        if stop_day:
            self._ig_stop_day()
        cur = self._ig_failed_urls()
        if nu in cur:
            return
        cur.append(nu)
        try:
            self.bot.db.kv_set(KV_IG_FAILED_URLS, json.dumps(cur[-IG_FAILED_URLS_MAX:], ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: ig failed url 기록 실패: %s", type(exc).__name__)

    def _ig_fetch_blocked(self, url: str, candidate_id: str = "") -> bool:
        """이 인스타 주소를 서버로 (다시) 받으면 안 되는가 — 실패 기록이 있거나, 같은 주소 후보가 실패·'폰에서 저장' 표시."""
        if not is_instagram_url(url):
            return False
        self._sweep_ig_stale()
        nu = _norm_source_url(url)
        if nu and nu in self._ig_failed_urls():
            return True
        for c in reel_finder.load_candidates(self.bot.db):
            same = (candidate_id and c.get("id") == candidate_id) or (
                nu and nu in (_norm_source_url(str(c.get("source_url") or "")), _norm_source_url(str(c.get("video_url") or ""))))
            if same and is_ig_candidate(c) and (c.get("manual_upload_needed") or c.get("status") == "failed"):
                return True
        return False

    def _published_today(self, doc: dict[str, Any], *, now: datetime | None = None, fmt: str | None = None) -> int:
        """오늘(앱 시간대) 인스타에 올린 릴스 수 — 뒤에 신고·삭제된 것, 번호 못 받은 것도 센다. fmt='list' 면 리스트 릴스만."""
        try:
            tz = ZoneInfo(str(self.bot.settings.app.timezone or "Asia/Seoul"))
        except Exception:  # noqa: BLE001
            tz = ZoneInfo("Asia/Seoul")
        today = (now or datetime.now(UTC)).astimezone(tz).date()
        n = 0
        for r in doc.get("reels") or []:
            pat = str(r.get("published_at") or "")
            if not pat or (fmt is not None and str(r.get("reel_format") or "") != fmt):
                continue
            try:
                if datetime.fromisoformat(pat.replace("Z", "+00:00")).astimezone(tz).date() == today:
                    n += 1
            except ValueError:
                continue
        return n

    def _daily_cap(self) -> int:
        try:
            cfg = int(self._opt("daily_publish_cap", DAILY_PUBLISH_CAP))
        except (TypeError, ValueError):
            cfg = DAILY_PUBLISH_CAP
        return max(0, min(DAILY_PUBLISH_CAP, cfg))

    @staticmethod
    def _parts(rec: dict[str, Any]) -> list[dict[str, Any]]:
        """릴스에 든 상품·출처 묶음 — 한 상품 릴스는 1개, 리스트 릴스는 3개."""
        if rec.get("reel_format") == "list":
            items = [p for p in rec.get("items") or [] if isinstance(p, dict)]
            if items:
                return items
        return [{
            "deal": rec.get("deal") or {},
            "source_credit": str(rec.get("source_credit") or ""),
            "source_channel_id": str(rec.get("source_channel_id") or ""),
            "source_url": str(rec.get("source_url") or ""),
            "source_video_id": str(rec.get("source_video_id") or ""),
            "candidate_id": str(rec.get("candidate_id") or ""),
        }]

    def _mark_parts(self, rec: dict[str, Any], status: str, note: str = "", *, manual_upload_needed: bool | None = None) -> None:
        for part in self._parts(rec):
            cid = str(part.get("candidate_id") or "")
            if cid:
                self._mark_candidate_status(cid, status, note, manual_upload_needed=manual_upload_needed)

    @staticmethod
    def _price_checked_at(deal: dict[str, Any], hint: str = "") -> str:
        """그 가격을 본 때 (ISO). 딜에 적힌 때 → 후보를 찾은 때 → 딜 대기열에 들어온 때. 모르면 빈 글 (지어내지 않음)."""
        for raw in (deal.get("price_checked_at"), hint, deal.get("at")):
            txt = str(raw or "").strip()
            if not txt:
                continue
            try:
                dt = datetime.fromisoformat(txt.replace("Z", "+00:00"))
            except ValueError:
                continue
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            if dt - datetime.now(UTC) > timedelta(minutes=5):
                continue
            return dt.astimezone(UTC).isoformat(timespec="seconds")
        return ""

    def _tz_name(self) -> str:
        return str(getattr(getattr(self.bot.settings, "app", None), "timezone", "") or "Asia/Seoul")

    def _current_price(self, deal: dict[str, Any]) -> int | None:
        """그 상품의 지금 가격 (딜 대기열의 가장 새 줄). 모르면 None."""
        pid = str(deal.get("product_id") or "").strip()
        m = re.match(r"^q(\d+)_", str(deal.get("deal_id") or ""))
        try:
            rows = []
            if pid:
                rows = self.bot.db._q("SELECT payload FROM deal_queue WHERE product_id = ? ORDER BY id DESC LIMIT 1", (pid,))
            if not rows and m:
                rows = self.bot.db._q("SELECT payload FROM deal_queue WHERE id = ?", (int(m.group(1)),))
            if not rows:
                return None
            from dealbot.models import Deal

            price = int(Deal.from_dict(json.loads(rows[0]["payload"])).product.price or 0)
            return price if price > 0 else None
        except Exception:  # noqa: BLE001
            return None

    async def _owner_alert(self, kind: str, text: str, *, key: str, short: str, link: str = "", link_label: str = "", ttl_h: float = 72) -> None:
        notifier = getattr(self.bot, "notifier", None)
        if notifier is None or not hasattr(notifier, "alert"):
            return
        links = [{"label": link_label or "인스타에서 열기", "url": link}] if link else None
        try:
            await notifier.alert(kind, None, text, key=key, short=short, urgent=True, link=link, ttl_h=ttl_h, links=links)
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: %s alert failed: %s", kind, exc)

    def _load(self) -> dict[str, Any]:
        if self.store_path.is_file():
            try:
                doc = json.loads(self.store_path.read_text(encoding="utf-8"))
                if isinstance(doc, dict):
                    doc.setdefault("reels", [])
                    doc.setdefault("reported_sources", {})
                    if not isinstance(doc["reported_sources"], dict):
                        doc["reported_sources"] = {}
                    # 신고 출처는 kv 사본과 합쳐서 본다 (어느 한쪽이 없어져도 제외가 풀리지 않게)
                    for k, v in self._kv_reported().items():
                        doc["reported_sources"].setdefault(k, v)
                    return doc
            except (OSError, ValueError):
                pass
        return {"reels": [], "reported_sources": dict(self._kv_reported())}

    def _save(self, doc: dict[str, Any]) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.store_path.with_suffix(".json.tmp")
        encoded = json.dumps(doc, ensure_ascii=False, indent=1)
        tmp.write_text(encoded, encoding="utf-8")
        tmp.replace(self.store_path)
        # 저녁 하루 요약(evening_reel_summary_line)에서 파일 경로 의존 없이 읽을 수 있게 DB kv 동기화
        try:
            self.bot.db.kv_set(self.KV_KEY, json.dumps({"reels": (doc.get("reels") or [])[:120]}, ensure_ascii=False))
        except Exception:  # noqa: BLE001
            pass
        try:  # 신고 출처 제외 목록 두 번째 사본 (지우는 길 없음 — 영구 제외)
            merged = {**self._kv_reported(), **(doc.get("reported_sources") or {})}
            self.bot.db.kv_set(KV_REPORTED, json.dumps(merged, ensure_ascii=False))
        except Exception:  # noqa: BLE001
            pass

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
        """댓글→DM 자동 켜기 (3차 레퍼럴 게이트: 주인 레퍼럴이 없으면 차단)."""
        deal = reel.get("deal") or {}
        try:
            ig_dm.register_dm_post(
                self.bot.db,
                media_id=str(media_id),
                reel_id=str(reel.get("id") or ""),
                deal_id=str(deal.get("deal_id") or ""),
                title=str(deal.get("title") or ""),
                price=int(deal.get("price") or 0),
                regular_price=int(deal.get("regular_price") or 0),
                mall=str(deal.get("mall") or ""),
                shop=str(deal.get("shop") or ""),
                disclosure=str(deal.get("disclosure") or ""),
                link_id=str(deal.get("link_id") or ""),
                link_url=str(deal.get("link_url") or ""),
                topic_kind=str(deal.get("topic_kind") or "hotdeal"),
                # 12/24: 릴스마다 댓글 낱말 (DM 은 이 낱말과 '링크' 둘 다 받음) · 확인 시각 · 리스트는 3개 링크
                keyword=reel_copy.valid_keyword(reel.get("comment_keyword")) or reel_copy.DEFAULT_KEYWORD,
                price_checked_at=str(reel.get("price_checked_at") or ""),
                basis_ok=reel_copy.has_basis(deal),
                items=[
                    {k: (p.get("deal") or {}).get(k) for k in ("title", "price", "mall", "shop", "link_url")}
                    for p in self._parts(reel)
                ] if reel.get("reel_format") == "list" else None,
            )
            return True
        except ValueError as exc:
            log.warning("dealreel: DM 등록 차단 (레퍼럴 검증 실패): %s", exc)
            return False

    # ---------------------------------------------------------- 핵심 제작·검사·발행 파이프라인
    async def _render_record(
        self,
        *,
        deal: dict[str, Any],
        source_credit: str,
        video_file: Path | None = None,
        video_url: str = "",
        highlights: list[str] | None = None,
        track: str = "share",
        source_video_id: str = "",
        candidate_id: str = "",
        source_channel_id: str = "",
        source_url: str = "",
        comment_keyword: str = "",
        keyword_hint: str = "",
        checked_hint: str = "",
        source_permission: str = "",
        source_rights: dict[str, Any] | None = None,
        async_job: bool = False,
    ) -> tuple[dict[str, Any] | None, tuple[int, str, str] | None]:
        """쇼츠 서버 POST /api/deal-reel 호출 후 record 생성. 실패 시 (None, (status, code, msg)).
        async_job=True(쇼츠 약속 v2): 쇼츠 서버가 202 + job_id 를 주면 record 는 status 'rendering' + job_id 로 두고 돌아옴
        (다 만들어졌는지는 poll_jobs 가 1분 tick 에서 30초 간격으로 확인 — 스레드를 기다리게 하지 않음)."""
        source_url = str(source_url or video_url or "").strip()
        # 1) 사진 릴스 금지 (영상만 허용)
        has_video = bool((video_file is not None and video_file.is_file()) or video_url)
        if not has_video or (video_file is None and reel_finder.looks_like_image_url(video_url)):
            return None, (400, "video_required", "사진으로 만드는 릴스는 중단했어요 — 영상 파일이나 합법 공개 영상 주소를 넣어 주세요")

        # 2) 주인 레퍼럴 강제 검사 (2차 게이트 — 네이버 제외)
        ok_ref, ref_msg = ig_dm.check_owner_referral(
            deal.get("link_url"),
            shop=str(deal.get("shop") or ""),
            mall=str(deal.get("mall") or ""),
            topic_kind=str(deal.get("topic_kind") or "hotdeal"),
        )
        if not ok_ref:
            return None, (400, "no_referral", f"레퍼럴 확인 실패: {ref_msg}")

        # 2-1) 원본 영상 제외 목록 (reel_pick.BLOCKED_SOURCE_IDS — 영상·상품 물건 다름 등) — 어느 길로 와도 쇼츠 서버로 안 보냄
        b_why = reel_pick.blocked_source_why(video_id=source_video_id, urls=(source_url, video_url))
        if b_why:
            return None, (409, "source_blocked", f"이 원본 영상은 쓰지 않아요 — {b_why}"[:240])

        # 3) 출처 필수 + 신고 출처 차단
        credit = normalize_credit(source_credit)
        if not credit:
            return None, (400, "need_credit", "영상을 넣을 때는 출처(원 계정·채널 이름)를 꼭 적어 주세요")
        doc = self._load()
        rep_hit = reported_hit(doc.get("reported_sources") or {}, credit=credit, channel_id=source_channel_id, source_url=source_url)
        if rep_hit is not None:
            reason = str(rep_hit.get("reason") or "신고/삭제 이력")
            return None, (409, "reported_source", f"신고된 출처({credit})는 다시 쓸 수 없어요 ({reason})")

        # 4) 같은 영상 중복 사전 차단
        fp = reel_finder.video_fingerprint(video_file, source_video_id=source_video_id)
        seen_fps = reel_finder._load_fingerprints(self.bot.db)
        if (fp and fp in seen_fps) or (source_video_id and f"vid:{source_video_id}" in seen_fps):
            return None, (409, "duplicate_video", "이미 올린 같은 영상이에요 — 중복 발행을 막았어요")

        # 4-1) 한 번 실패한 인스타 주소는 쇼츠 서버로 다시 보내지 않는다 (주인 12/23 — 막히면 재시도 없음 · 어느 길로 와도)
        ig_src = video_file is None and is_instagram_url(video_url)
        if ig_src and self._ig_fetch_blocked(video_url, candidate_id):
            return None, (409, "ig_no_retry", IG_NO_RETRY_NOTE)
        if ig_src and self._ig_stopped_today():  # 오늘 인스타 받기가 한 번 막힘 → 내일까지 어떤 인스타 주소도 안 보냄
            return None, (409, "ig_day_stop", IG_DAY_STOP_NOTE)
        if ig_src and _norm_source_url(video_url) in self._ig_inflight:  # 같은 릴스를 동시에 두 번 받지 않는다
            return None, (409, "ig_fetching", IG_FETCHING_NOTE)

        # 5) 가격 카드 '평소가' 기준(price_history 최근 30일 vs '쿠팡 표시가') + 내림 후크 허용 여부
        price_basis = resolve_price_card_basis(self.bot.db, deal)

        hl = [str(x).strip() for x in (highlights or []) if str(x or "").strip()][:3]
        payload = {
            "deal_id": str(deal.get("deal_id") or ""),
            "product_id": str(deal.get("product_id") or ""),
            "title": str(deal.get("title") or ""),
            "price": int(deal.get("price") or 0),
            "regular_price": price_basis["regular_price"],
            "regular_price_source": price_basis["regular_price_source"],
            "lowest_price": price_basis["lowest_price"],
            "discount_pct": price_basis["discount_pct"],
            "has_price_drop_record": price_basis["has_price_drop_record"],
            "price_drop_hook_allowed": price_basis["price_drop_hook_allowed"],
            "price_history_count": price_basis["price_history_count"],
            "image_url": str(deal.get("image_url") or ""),
            "mall": str(deal.get("mall") or "핫딜"),
            "shop": str(deal.get("shop") or ""),
            "disclosure": str(deal.get("disclosure") or _disclosure_for_mall(str(deal.get("shop") or ""), str(deal.get("mall") or ""))),
            "link_id": str(deal.get("link_id") or deal.get("deal_id") or ""),
            "source_credit": credit,
            "highlights": hl,
            "force": False,
        }
        if video_url:
            payload["video_url"] = video_url
        # 12/29 쇼츠 총괄 6 약속: 원본 영상 주소 + 쓸 수 있는 근거 (비거나 unknown 이면 쇼츠 서버가 auto_publish_ok=false · 칸 이름 SHORTS_CONTRACT)
        perm = source_permission if source_permission in reel_auto.SHORTS_CONTRACT["source_permissions"] else (
            reel_auto.source_permission(None, channel_title=credit, product_title=str(deal.get("title") or "")))
        payload[reel_auto.SHORTS_CONTRACT["source_url_field"]] = source_url[:300]
        payload[reel_auto.SHORTS_CONTRACT["source_permission_field"]] = perm
        # 쇼츠 약속 v2: 원본 권리 {kind, note} — 모르면 공식 채널 = official_public · 그 밖 빈 값 (둘 다 자동 발행 안 함)
        if not isinstance(source_rights, dict) or source_rights.get("kind") not in reel_pick.RIGHTS_KINDS:
            source_rights = reel_auto.source_rights({"channel_title": credit, "deal": {"title": str(deal.get("title") or "")}})
        rights = {"kind": str(source_rights.get("kind") or ""), "note": str(source_rights.get("note") or "")[:200]}
        payload[reel_auto.SHORTS_CONTRACT["source_rights_field"]] = rights
        # 주인 12/30 '그냥 퍼오는걸로' — 원본 소리 끔 · 화면 출처 표기 (쇼츠 서버가 처리 · 캡션 '영상: 출처'는 우리가 그대로)
        payload.update(reel_auto.source_handling_fields())
        # 12/28 시험안 장면표 — 주인이 '이대로 제작 부탁' 한 후보만 같이 보냄. 12/29 쇼츠 약속 v2 꼴(ver 2)만 — 자체 검사에 걸리면 안 보냄
        storyboard = reel_plan.storyboard_for(self.bot.db, candidate_id)
        if storyboard:
            payload[reel_auto.SHORTS_CONTRACT["storyboard_field"]] = storyboard
        if async_job:
            payload[reel_auto.SHORTS_CONTRACT["async_field"]] = True
        # 12/24 형식(single): 가격 확인 시각을 알 때만 — 모르면 옛 틀 그대로 (확인 시각을 지어내지 않음)
        checked_at = self._price_checked_at(deal, checked_hint)
        if checked_at:
            payload.update(self._format_fields({**deal, **price_basis}, checked_at, comment_keyword=comment_keyword, keyword_hint=keyword_hint))
            payload["reel_format"] = "single"
        # 가격 카드 배경에 상품 사진 (주인 12/23 결정 5 · 12/30 흐리게 안 함) — 그 딜에 이미 저장된 상품 사진만, 살짝 어둡게 깔아 글자가 읽히게
        bg_fields = self._card_bg_fields(payload["image_url"])
        card_bg = bool(bg_fields)
        payload.update(bg_fields)

        shorts_base = _shorts_base_url()
        token = _shorts_api_token()
        # 인스타 주소는 보내기 **전에** '받는 중' 표시 (여기까지 4-1 검사부터 await 가 없어 두 요청이 같이 지나가지 못한다).
        # 표시는 KV 에 남는다 — 받다가 프로세스가 죽으면 다음에 실패로 처리되어 그 주소는 다시 안 나간다.
        if ig_src and not self._ig_fetch_begin(video_url):
            return None, (409, "ig_fetching", IG_FETCHING_NOTE)
        try:
            res = await asyncio.to_thread(self.shorts_call_fn, shorts_base, token, payload, video_file)
        except asyncio.CancelledError:
            if ig_src:  # 끊긴 요청 — 쇼츠 서버로는 이미 나갔을 수 있다 → 실패로 (다시 안 보냄)
                self._note_ig_failed(video_url, stop_day=True)
                self._ig_fetch_end(video_url)
            raise
        except Exception as exc:  # noqa: BLE001
            err_txt = str(exc)[:240]
            if ig_src:  # 인스타 주소는 실패 까닭이 무엇이든(시간 초과 포함) 한 번으로 끝 — 다시 받지 않음
                self._note_ig_failed(video_url, stop_day=True)
                self._ig_fetch_end(video_url)
            if is_ig_download_failure(err_txt, video_url=video_url):
                if candidate_id:
                    self._mark_candidate_status(candidate_id, "failed", IG_FETCH_FAIL_NOTE, manual_upload_needed=True)
                return None, (422, "ig_download_failed", IG_FETCH_FAIL_NOTE)
            if ig_src and candidate_id:
                self._mark_candidate_status(candidate_id, "failed", err_txt[:90] + IG_ANY_FAIL_TAIL, manual_upload_needed=True)
            return None, (502, "shorts_failed", err_txt)

        job_id = str(res.get(reel_auto.SHORTS_CONTRACT["job_id_field"]) or "").strip() if isinstance(res, dict) else ""
        is_job = bool(async_job and job_id and res.get("ok") is not False and not res.get("rejected")
                      and not str(res.get("mp4_url") or "").strip())
        if isinstance(res, dict) and res.get("rejected") is True:
            # 쇼츠 약속 v2: clean false → 422 + rejected — 영상 안 만듦. 그 후보는 버림(다시 보내지 않음)
            if ig_src:
                self._note_ig_failed(video_url, stop_day=False)
                self._ig_fetch_end(video_url)
            why = " · ".join(str(x) for x in (res.get("clean_reasons") or [])[:3] if x) or str(res.get("error") or res.get("reason") or "")
            return None, (422, "shorts_rejected", ("쇼츠 서버가 영상을 거절함(깨끗하지 않음)" + (f": {why}" if why else ""))[:240])
        if not is_job and (not isinstance(res, dict) or not res.get("ok")):
            res_code = str((res or {}).get("code") or "")
            msg = str((res or {}).get("error") or (res or {}).get("detail") or "딜 릴스 만들기에 실패했어요")
            if ig_src:
                self._note_ig_failed(video_url, stop_day=True)
                self._ig_fetch_end(video_url)
            if is_ig_download_failure(msg, code=res_code, video_url=video_url):
                if candidate_id:
                    self._mark_candidate_status(candidate_id, "failed", IG_FETCH_FAIL_NOTE, manual_upload_needed=True)
                return None, (422, "ig_download_failed", IG_FETCH_FAIL_NOTE)
            if ig_src and candidate_id:
                self._mark_candidate_status(candidate_id, "failed", msg[:90] + IG_ANY_FAIL_TAIL, manual_upload_needed=True)
            return None, (422, "make_failed", msg[:240])

        if ig_src:
            self._ig_fetch_end(video_url)
        reel_id = f"rl_{secrets.token_hex(6)}"
        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        record = {
            "id": reel_id,
            "status": "made",
            "reel_format": "",
            "comment_keyword": reel_copy.DEFAULT_KEYWORD,
            "price_checked_at": "",
            "track": track,
            "candidate_id": candidate_id,
            "source_video_id": source_video_id,
            "fingerprint": fp or "",
            "deal": {
                "deal_id": payload["deal_id"],
                "product_id": payload["product_id"],
                "title": payload["title"],
                "price": payload["price"],
                "regular_price": payload["regular_price"],
                "regular_price_source": payload["regular_price_source"],
                "lowest_price": payload["lowest_price"],
                "discount_pct": payload["discount_pct"],
                "has_price_drop_record": payload["has_price_drop_record"],
                "price_drop_hook_allowed": payload["price_drop_hook_allowed"],
                "price_history_count": payload["price_history_count"],
                "mall": payload["mall"],
                "shop": payload["shop"],
                "topic_kind": str(deal.get("topic_kind") or "hotdeal"),
                "disclosure": payload["disclosure"],
                "link_id": payload["link_id"],
                "link_url": str(deal.get("link_url") or ""),
                "referral_provider": ref_msg,
                "price_checked_at": "",
            },
            "source_credit": credit,
            "source_channel_id": str(source_channel_id or "")[:64],
            "source_url": source_url[:300],
            "source_platform": "instagram" if is_instagram_url(source_url) else ("youtube" if _norm_source_url(source_url).startswith("youtube:") else ""),
            "source_rights": rights,  # 쇼츠 약속 v2 — 자동 발행은 허락·라이선스 종류만 (reel_pick.rights_auto_ok)
            "card_bg_requested": card_bg,  # 상품 사진 배경을 부탁했는지
            "card_bg_applied": None,
            "video_mode": "upload" if video_file is not None else "url",
            "highlights": hl,
            "mp4_url": "",
            "duration_sec": 0.0,
            "width": 0,
            "height": 0,
            "rendered_price": f"{payload['price']:,}원",
            "qc": {},
            "qc_ok": True,
            "clean_check": None,
            "shorts_contract": {},
            "storyboard_sent": bool(storyboard),
            "media_id": "",
            "dm_enabled": False,
            "created_at": now_iso,
            "published_at": "",
            "status_at": now_iso,
            "report_reason": "",
            "_checked_at": checked_at,
        }
        if is_job:
            # 쇼츠 서버가 뒤에서 만듦 (202 + job_id) — 다 만들어지면 poll_jobs 가 같은 칸을 채움
            record.update({"status": "rendering", "job_id": job_id[:80], "job_status": str(res.get("status") or "queued")[:20],
                           "job_started_at": now_iso})
        else:
            self._apply_render_result(record, res, shorts_base=shorts_base)
        doc.setdefault("reels", []).insert(0, record)
        doc["reels"] = doc["reels"][:120]
        self._save(doc)
        return record, None

    @staticmethod
    def _apply_render_result(record: dict[str, Any], res: dict[str, Any], *, shorts_base: str) -> dict[str, Any]:
        """쇼츠 서버가 다 만든 결과(바로 온 답 또는 일 확인 done 답)를 릴스 기록에 채운다 — 한 상품 릴스."""
        mp4_url = str(res.get("mp4_url") or "").strip()
        if mp4_url.startswith("/") and shorts_base:
            mp4_url = shorts_base.rstrip("/") + mp4_url
        qc_obj = res.get("qc") if isinstance(res.get("qc"), dict) else {}
        probe = qc_obj.get("probe") if isinstance(qc_obj.get("probe"), dict) else {}
        checked_at = str(record.pop("_checked_at", "") or "")
        # 쇼츠 서버가 실제로 그린 형식·댓글 낱말만 적는다 (옛 판 서버는 reel_format 을 안 돌려줌 → 옛 틀 · '링크')
        fmt = "single" if (checked_at and str(res.get("reel_format") or "") == "single") else ""
        record.update({
            "status": "made",
            "reel_format": fmt,
            "comment_keyword": (reel_copy.valid_keyword(res.get("comment_keyword")) or reel_copy.DEFAULT_KEYWORD) if fmt else reel_copy.DEFAULT_KEYWORD,
            "price_checked_at": checked_at if fmt else "",
            "fingerprint": str(record.get("fingerprint") or "") or reel_finder.video_fingerprint(mp4_url=mp4_url),
            "card_bg_applied": res.get("card_bg_photo") if isinstance(res.get("card_bg_photo"), bool) else None,  # 쇼츠 서버가 실제로 깔았는지
            "mp4_url": mp4_url,
            "duration_sec": float(res.get("duration_sec") or probe.get("duration_sec") or 10.5),
            "width": int(probe.get("width") or res.get("width") or 1080),
            "height": int(probe.get("height") or res.get("height") or 1920),
            "rendered_price": str(res.get("rendered_price") or record.get("rendered_price") or ""),
            "qc": qc_obj,
            "qc_ok": bool(qc_obj.get("ok", True)),
            # 12/29 완전 자동: 쇼츠 서버가 영상 깨끗함 검사 결과를 주면 그대로 적는다 (reel_auto.clean_verdict)
            "clean_check": res.get("clean_check") if isinstance(res.get("clean_check"), (dict, bool)) else None,
            "shorts_contract": reel_auto.contract_fields(res),  # 약속 칸(clean·auto_publish_ok·caption_must_include·edit_style … 있을 때만)
        })
        record.setdefault("deal", {})["price_checked_at"] = checked_at if fmt else ""
        for k in ("job_status",):
            record.pop(k, None)
        return record

    def _format_fields(
        self, deal: dict[str, Any], checked_at: str, *, comment_keyword: str = "", keyword_hint: str = "",
    ) -> dict[str, Any]:
        """12/24 형식 릴스에 쇼츠 서버로 같이 보내는 칸 — 댓글 낱말 · 개수(개당 가격) · 가격 확인 시각 · 첫 문장(사실만)."""
        kw = reel_copy.pick_keyword(deal, hint=keyword_hint, override=comment_keyword)
        n, label = reel_copy.parse_unit(deal.get("title"))
        out: dict[str, Any] = {"comment_keyword": kw, "price_checked_at": checked_at}
        if n:
            out["unit_count"] = n
            out["unit_label"] = label
        hook = reel_copy.hook_line(deal, keyword=kw)
        if hook:
            out["hook_text"] = hook
        return out

    @staticmethod
    def _deal_block(deal: dict[str, Any], price_basis: dict[str, Any], ref_msg: str, checked_at: str) -> dict[str, Any]:
        return {
            "deal_id": str(deal.get("deal_id") or ""),
            "product_id": str(deal.get("product_id") or ""),
            "title": str(deal.get("title") or ""),
            "price": int(deal.get("price") or 0),
            "regular_price": price_basis["regular_price"],
            "regular_price_source": price_basis["regular_price_source"],
            "lowest_price": price_basis["lowest_price"],
            "discount_pct": price_basis["discount_pct"],
            "has_price_drop_record": price_basis["has_price_drop_record"],
            "price_drop_hook_allowed": price_basis["price_drop_hook_allowed"],
            "price_history_count": price_basis["price_history_count"],
            "mall": str(deal.get("mall") or "핫딜"),
            "shop": str(deal.get("shop") or ""),
            "topic_kind": str(deal.get("topic_kind") or "hotdeal"),
            "disclosure": str(deal.get("disclosure") or _disclosure_for_mall(str(deal.get("shop") or ""), str(deal.get("mall") or ""))),
            "link_id": str(deal.get("link_id") or deal.get("deal_id") or ""),
            "link_url": str(deal.get("link_url") or ""),
            "referral_provider": ref_msg,
            "price_checked_at": checked_at,
        }

    async def make_list(
        self, cands: list[dict[str, Any]], *, title: str = "", keyword: str = "",
    ) -> dict[str, Any]:
        """리스트 릴스(상품 딱 3개 · 유튜브 후보만) → 미리보기. 상품마다 레퍼럴·출처·신고·중복·확인 시각을 본 뒤 쇼츠 서버로 한 번 보낸다."""
        def _fail(st: int, code: str, text: str) -> dict[str, Any]:
            return {"ok": False, "published": False, "status_code": st, "code": code, "text": text}

        if len(cands) != reel_copy.LIST_ITEMS:
            return _fail(400, "list_need_three", f"리스트 릴스는 영상 있는 상품이 딱 {reel_copy.LIST_ITEMS}개 있어야 해요")
        doc = self._load()
        seen_fps = reel_finder._load_fingerprints(self.bot.db)
        parts: list[dict[str, Any]] = []
        items_payload: list[dict[str, Any]] = []
        seen_pid: set[str] = set()
        for c in cands:
            deal = c.get("deal") or {}
            cid = str(c.get("id") or "")
            name = str(deal.get("title") or cid)[:24]
            raw_src = str(c.get("source_url") or c.get("video_url") or "").strip()
            if c.get("status") != "pending" or not reel_finder.has_candidate_video(c):
                return _fail(409, "list_bad_candidate", f"대기 중인 영상 후보만 쓸 수 있어요: {name}")
            if not reel_pick.gate_ok(c):
                return _fail(409, "pick_not_approved", f"{name}: {reel_pick.GATE_NOTE}")
            if is_ig_candidate(c) or is_instagram_url(raw_src):
                return _fail(400, "list_no_instagram", "리스트 릴스에는 인스타 후보를 쓰지 않아요 (한 번 막히면 다시 못 받아서) — 유튜브 후보 3개로 만들어요")
            try:
                video_url = check_video_url(raw_src)
            except ValueError as exc:
                return _fail(400, "bad_video_url", f"{name}: {exc}")
            ok_ref, ref_msg = ig_dm.check_owner_referral(
                deal.get("link_url"), shop=str(deal.get("shop") or ""), mall=str(deal.get("mall") or ""),
                topic_kind=str(deal.get("topic_kind") or "hotdeal"),
            )
            if not ok_ref:
                return _fail(400, "no_referral", f"레퍼럴 확인 실패({name}): {ref_msg}")
            credit = normalize_credit(str(c.get("source_credit") or c.get("channel_title") or ""))
            if not credit:
                return _fail(400, "need_credit", f"영상 출처가 없는 후보예요: {name}")
            src = self._cand_src(c)
            if reported_hit(doc.get("reported_sources") or {}, credit=credit, channel_id=src["source_channel_id"], source_url=src["source_url"]):
                return _fail(409, "reported_source", f"신고된 출처({credit})는 다시 쓸 수 없어요")
            vid = str(c.get("video_id") or "")
            if vid and f"vid:{vid}" in seen_fps:
                return _fail(409, "duplicate_video", f"이미 올린 같은 영상이에요: {name}")
            pid = str(deal.get("product_id") or deal.get("deal_id") or "")
            if not pid or pid in seen_pid or int(deal.get("price") or 0) <= 0:
                return _fail(400, "list_same_product", "리스트 릴스의 상품 3개는 서로 달라야 해요")
            seen_pid.add(pid)
            checked_at = self._price_checked_at(deal, str(c.get("created_at") or ""))
            if not checked_at:
                return _fail(400, "no_check_time", f"가격을 본 때를 몰라요({name}) — '후보 새로 찾기' 뒤에 다시 해 주세요")
            basis = resolve_price_card_basis(self.bot.db, deal)
            block = self._deal_block(deal, basis, ref_msg, checked_at)
            item = {
                "deal_id": block["deal_id"], "product_id": block["product_id"], "title": block["title"], "price": block["price"],
                "regular_price": block["regular_price"], "regular_price_source": block["regular_price_source"],
                "lowest_price": block["lowest_price"], "discount_pct": block["discount_pct"],
                "has_price_drop_record": block["has_price_drop_record"], "price_drop_hook_allowed": block["price_drop_hook_allowed"],
                "price_history_count": block["price_history_count"], "image_url": str(deal.get("image_url") or ""),
                "mall": block["mall"], "shop": block["shop"], "disclosure": block["disclosure"], "link_id": block["link_id"],
                "source_credit": credit, "video_url": video_url,
                # 쇼츠 약속 v2: 상품마다 원본 권리 {kind, note}
                reel_auto.SHORTS_CONTRACT["source_rights_field"]: reel_auto.source_rights(c),
                **self._format_fields({**deal, **basis}, checked_at, keyword_hint=str(c.get("keyword") or "")),
            }
            item.pop("comment_keyword", None)
            # 12/30 쇼츠 서버 부탁: 모음 상품 카드에도 상품 사진 배경 (단일과 같은 조건·옵션)
            item.update(self._card_bg_fields(item["image_url"]))
            items_payload.append(item)
            parts.append({
                "deal": block, "source_credit": credit, "source_channel_id": src["source_channel_id"][:64],
                "source_url": src["source_url"][:300], "source_video_id": vid, "candidate_id": cid,
                "source_rights": item[reel_auto.SHORTS_CONTRACT["source_rights_field"]],
            })

        kw = reel_copy.valid_keyword(keyword) or "모음"
        list_title = re.sub(r"\s+", " ", str(title or "")).strip()[:30] or "가격 확인한 3가지"
        oldest = min(p["deal"]["price_checked_at"] for p in parts)  # 가장 먼저 본 때를 적는다 (늦게 본 것으로 꾸미지 않음)
        draft = {"reel_format": "list", "comment_keyword": kw, "price_checked_at": oldest, "list_title": list_title, "items": parts,
                 "deal": parts[0]["deal"], "source_credit": parts[0]["source_credit"]}
        dm_probe = ig_dm.build_reel_dm_text({
            "price_checked_at": oldest, "disclosure": parts[0]["deal"]["disclosure"],
            "items": [{"title": p["deal"]["title"], "price": p["deal"]["price"], "link_url": p["deal"]["link_url"]} for p in parts],
        })
        if len(dm_probe) > reel_copy.DM_MAX_CHARS:
            return _fail(400, "list_dm_too_long", "링크 3개가 길어서 DM 한 통에 못 담아요 — 다른 상품으로 골라 주세요")
        payload = {**{k: v for k, v in items_payload[0].items() if k != "video_url" and k not in _CARD_BG_KEYS},
                   # 고정 id (후보 3개 id 를 정렬해 만든 값) — 시간 초과 뒤 다시 눌러도 쇼츠 서버의 같은 파일에 걸린다
                   "deal_id": reel_copy.list_deal_id([p["candidate_id"] for p in parts]), "reel_format": "list", "comment_keyword": kw,
                   "price_checked_at": oldest, "list_title": list_title, "items": items_payload, "force": False}
        payload.pop(reel_auto.SHORTS_CONTRACT["source_rights_field"], None)  # 모음은 items 마다
        payload.update(reel_auto.source_handling_fields())  # 주인 12/30 — 원본 소리 끔 · 화면 출처 표기 (모음도)
        # 쇼츠 약속 v2: 모음도 장면표(pack3)를 reel_format list + items 와 같이 보냄 (12/29 — 전에는 안 보냄)
        sb = reel_plan.storyboard_v2(cands, reel_plan.FORMAT_PACK)
        sb_probs = reel_plan.storyboard_problems(sb)
        if sb_probs:
            log.warning("dealreel: 모음 장면표 자체 검사 걸림 — 장면표 없이 보냄: %s", " · ".join(sb_probs[:3]))
        else:
            payload[reel_auto.SHORTS_CONTRACT["storyboard_field"]] = sb
        try:
            res = await asyncio.to_thread(self.shorts_call_fn, _shorts_base_url(), _shorts_api_token(), payload, None)
        except ShortsTimeout:
            return _fail(504, "shorts_timeout", LIST_TIMEOUT_NOTE)
        except Exception as exc:  # noqa: BLE001
            return _fail(502, "shorts_failed", str(exc)[:240])
        if isinstance(res, dict) and res.get("rejected") is True:
            why = " · ".join(str(x) for x in (res.get("clean_reasons") or [])[:3] if x) or str(res.get("error") or "")
            return _fail(422, "shorts_rejected", ("쇼츠 서버가 영상을 거절했어요(깨끗하지 않음)" + (f": {why}" if why else ""))[:200])
        if not isinstance(res, dict) or not res.get("ok"):
            res = res if isinstance(res, dict) else {}
            # 주인에게는 안내문(error)을 보여 준다 — detail('yt-dlp exit 1' 같은 날것)은 화면에 싣지 않음
            friendly = str(res.get("error") or "").strip()[:160]
            raw_blob = f"{friendly} {res.get('detail') or ''}"
            bad = res.get("failed_item")
            if isinstance(bad, int) and not isinstance(bad, bool) and 0 <= bad < len(parts):
                name = reel_copy.short_title(parts[bad]["deal"].get("title"), 20)
                if res.get("account_wide") or any(k in raw_blob for k in _ACCOUNT_WIDE_FAIL):
                    # 유튜브 하루 상한·막힘은 그 영상 탓이 아님 → 후보는 그대로 두고 까닭만 알림
                    return _fail(422, "list_download_blocked", friendly or "지금은 유튜브 영상을 받을 수 없어요 — 나중에 다시 해 주세요")
                # 그 영상만 못 받음 → 그 후보만 실패로 (다시 누르면 남은 후보에서 다른 3개를 고름)
                self._mark_candidate_status(parts[bad]["candidate_id"], "failed", "리스트 릴스: 영상 받기 실패 — 다른 후보로 만들어요")
                return _fail(
                    422, "list_item_failed",
                    f"{bad + 1}번째 상품({name}) 영상을 못 받았어요 — 그 후보만 실패로 두었어요. "
                    "'리스트 릴스 만들기'를 다시 누르면 다른 후보로 만들어요",
                )
            return _fail(422, "make_failed", friendly or str(res.get("detail") or "리스트 릴스 만들기에 실패했어요")[:200])
        if str(res.get("reel_format") or "") != "list":
            return _fail(502, "list_unsupported", "쇼츠 서버가 아직 리스트 형식을 몰라요 — 쇼츠 서버 업데이트 뒤에 만들 수 있어요")

        shorts_base = _shorts_base_url()
        mp4_url = str(res.get("mp4_url") or "").strip()
        if mp4_url.startswith("/") and shorts_base:
            mp4_url = shorts_base.rstrip("/") + mp4_url
        qc_obj = res.get("qc") if isinstance(res.get("qc"), dict) else {}
        probe = qc_obj.get("probe") if isinstance(qc_obj.get("probe"), dict) else {}
        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        record = {
            **draft,
            "id": f"rl_{secrets.token_hex(6)}",
            "status": "made",
            "comment_keyword": reel_copy.valid_keyword(res.get("comment_keyword")) or kw,
            "track": "list",
            "candidate_id": parts[0]["candidate_id"],
            "source_video_id": parts[0]["source_video_id"],
            "fingerprint": reel_finder.video_fingerprint(mp4_url=mp4_url),
            "source_channel_id": parts[0]["source_channel_id"],
            "source_url": parts[0]["source_url"],
            "source_platform": "youtube",
            "card_bg_requested": False,
            "card_bg_applied": None,
            "video_mode": "url",
            "highlights": [],
            "mp4_url": mp4_url,
            "duration_sec": float(res.get("duration_sec") or probe.get("duration_sec") or 0.0),
            "width": int(probe.get("width") or res.get("width") or 1080),
            "height": int(probe.get("height") or res.get("height") or 1920),
            "rendered_price": str(res.get("rendered_price") or f"{parts[0]['deal']['price']:,}원"),
            "qc": qc_obj,
            "qc_ok": bool(qc_obj.get("ok", True)),
            # 12/29 완전 자동: 쇼츠 서버가 영상 깨끗함 검사 결과를 주면 그대로 적는다 (지금 판은 안 줌 — reel_auto.clean_verdict)
            "clean_check": res.get("clean_check") if isinstance(res.get("clean_check"), (dict, bool)) else None,
            "shorts_contract": reel_auto.contract_fields(res),  # 쇼츠 약속 v2 칸 (모음도 — edit_style·caption_must_include)
            "storyboard_sent": "storyboard" in payload,
            "media_id": "",
            "dm_enabled": False,
            "created_at": now_iso,
            "published_at": "",
            "status_at": now_iso,
            "report_reason": "",
        }
        doc = self._load()
        doc.setdefault("reels", []).insert(0, record)
        doc["reels"] = doc["reels"][:120]
        self._save(doc)
        held = self._hold_preview(record["id"]) or record
        self._mark_parts(held, "preview", PREVIEW_NOTE, manual_upload_needed=False)
        return {"ok": True, "published": False, "preview": True, "reel": self._reel_view(held), "reel_id": held["id"]}

    async def _publish_record(
        self,
        reel_id: str,
        *,
        caption_override: str = "",
    ) -> tuple[dict[str, Any] | None, tuple[int, str, str] | None]:
        """7항목 사전 자동 검사(pre_publish_qc) 통과 시에만 @oneul_hot_deal 발행 + 댓글→DM 켜기.
        한 번에 하나만 돈다 (하루 상한·두 번 발행을 동시에 눌러도 지키게)."""
        async with self._pub_lock:
            return await self._publish_record_locked(reel_id, caption_override=caption_override)

    async def _publish_record_locked(
        self,
        reel_id: str,
        *,
        caption_override: str = "",
    ) -> tuple[dict[str, Any] | None, tuple[int, str, str] | None]:
        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is None:
            return None, (404, "not_found", "릴스 기록을 찾지 못했어요")
        if target.get("status") in ("reported", "deleted"):
            return None, (409, "reported", "신고·삭제된 릴스는 올릴 수 없어요")
        if target.get("status") == "published":
            return None, (409, "already_published", "이미 올린 릴스예요")
        if target.get("status") == UNCONFIRMED:
            return None, (409, "already_published", "이미 발행을 보낸 릴스예요 — 인스타 앱에서 올라갔는지 확인해 주세요 (다시 올리지 않아요)")
        if target.get("status") not in ("preview", "made"):
            return None, (409, "bad_status", "미리보기에 있는 릴스만 올릴 수 있어요")
        # 하루 상한 (주인 12/23 — 2주 시험: 하루 최대 2편). 누르는 때에 코드로 막는다
        cap = self._daily_cap()
        used = self._published_today(doc)
        if used >= cap:
            return None, (429, "daily_cap", f"오늘은 릴스를 이미 {used}편 올렸어요 (하루 최대 {cap}편) — 올리지 않았어요. 미리보기는 그대로 두었으니 내일 다시 확인해 주세요")
        if target.get("reel_format") == "list" and self._published_today(doc, fmt="list") >= 1:
            return None, (429, "list_today", "오늘은 리스트 릴스를 이미 올렸어요 (리스트는 하루 1편) — 올리지 않았어요. 한 상품 릴스로 올려 주세요")
        if self._preview_too_old(target):
            return None, (409, "preview_stale", f"미리보기가 {PREVIEW_MAX_AGE_HOURS}시간을 넘었어요 — 가격이 달라졌을 수 있으니 버리고 다시 받아 주세요")
        # 미리보기를 만든 뒤 그 상품 가격이 바뀌었으면 옛 가격 카드로 올리지 않는다 (다시 받아 새로 그리기)
        for part in self._parts(target):  # 리스트 릴스는 상품 3개 모두
            made_price = int((part.get("deal") or {}).get("price") or 0)
            now_price = self._current_price(part.get("deal") or {})
            if now_price is not None and made_price > 0 and now_price != made_price:
                target["qc_ok"] = False
                target["qc_problems"] = [f"가격이 바뀜({made_price:,}원 → {now_price:,}원)"]
                self._save(doc)
                return None, (409, "preview_price_changed", f"가격이 바뀌었어요 ({made_price:,}원 → {now_price:,}원) — 이 미리보기는 버리고 다시 받아 주세요")

        mp4_url = str(target.get("mp4_url") or "").strip()
        if not mp4_url.startswith(("http://", "https://")):
            return None, (400, "no_mp4", "공개 영상 주소(mp4_url)가 없어 인스타에 올릴 수 없어요")

        deal = target.get("deal") or {}
        caption = caption_override.strip() or build_reel_caption(
            deal,
            source_credit=str(target.get("source_credit") or ""),
            highlights=list(target.get("highlights") or []),
            reel=target,
        )

        # 발행 전 7항목 자동 검사 (하나라도 틀리면 절대 안 올림!)
        qc_pass, problems = self._qc(target, caption, doc)
        if not qc_pass:
            target["qc_ok"] = False
            target["qc_problems"] = problems
            self._save(doc)
            return None, (422, "qc_failed", "자동 검사 불합격(미발행): " + " · ".join(problems[:4]))

        # 레퍼럴 없이는 절대 올리지 않는다 — 올리기 직전에 한 번 더 (DM 등록과 같은 검사, 올린 뒤에 막히지 않게)
        for part in self._parts(target):
            pdeal = part.get("deal") or {}
            ok_ref, ref_msg = ig_dm.check_owner_referral(
                pdeal.get("link_url"), shop=str(pdeal.get("shop") or ""), mall=str(pdeal.get("mall") or ""),
                topic_kind=str(pdeal.get("topic_kind") or "hotdeal"),
            )
            if not ok_ref:
                return None, (400, "no_referral", f"레퍼럴 확인 실패(미발행): {ref_msg}")

        if self.publish_fn is not None:
            pub_res = self.publish_fn(mp4_url, caption)
            if asyncio.iscoroutine(pub_res):
                pub_res = await pub_res
        else:
            ig = getattr(self.bot, "instagram", None)
            if ig is None or not getattr(ig, "enabled", False):
                return None, (503, "ig_off", "인스타그램(@oneul_hot_deal) 연동이 꺼져 있어요 — 연결 탭을 확인해 주세요")
            pub_res = await ig.publish_reel(mp4_url, caption)

        ok = bool(getattr(pub_res, "ok", False) if not isinstance(pub_res, dict) else pub_res.get("ok"))
        dry = bool(getattr(pub_res, "dry_run", False) if not isinstance(pub_res, dict) else pub_res.get("dry_run"))
        if ok and dry:
            return None, (409, "dry_run", "인스타 시험 모드(dry-run)라 실제로 올리지 않았어요 — 미리보기는 그대로예요")
        if not ok:
            err_msg = str(
                (getattr(pub_res, "error", None) if not isinstance(pub_res, dict) else pub_res.get("error"))
                or "인스타 릴스 발행에 실패했어요"
            )
            if reel_auto.strike_from_error(err_msg):  # 주인 12/30 — 저작권·규정 경고로 보이면 기록 → 자동 발행 멈춤
                try:
                    reel_auto.record_strike(self.bot.db, kind="ig_error", note=err_msg[:120], by="auto")
                except Exception as exc:  # noqa: BLE001
                    log.warning("dealreel: 인스타 경고 기록 실패: %s", type(exc).__name__)
            return None, (502, "publish_failed", err_msg[:200])

        mid_raw = getattr(pub_res, "message_id", None) if not isinstance(pub_res, dict) else pub_res.get("media_id") or pub_res.get("message_id")
        # 게시물 번호는 인스타가 돌려준 것만 쓴다 — 지어내지 않는다 (주인 12/23 2차 검수: DM·신고 지우기가 가짜 번호에 걸리지 않게)
        media_id = real_media_id(mid_raw)
        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        title = str(deal.get("title") or reel_id)[:40]
        # 발행 요청이 성공했으면 그 뒤 무슨 일이 있어도 '올린 것'으로 먼저 적는다 (다시 눌러 두 번 올라가지 않게 · 하루 상한에 셈)
        target["status"] = "published" if media_id else UNCONFIRMED
        target["media_id"] = media_id
        target["dm_enabled"] = False
        target["caption"] = caption
        target["published_at"] = now_iso
        target["status_at"] = now_iso
        target.pop("qc_problems", None)
        self._save(doc)
        self._drop_preview_file(str(target.get("id") or ""))
        try:
            reel_finder.record_published_fingerprint(
                self.bot.db,
                str(target.get("fingerprint") or ""),
                *[f"vid:{p['source_video_id']}" for p in self._parts(target) if p.get("source_video_id")],
                reel_finder.video_fingerprint(mp4_url=mp4_url),
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: fingerprint 기록 실패: %s", type(exc).__name__)

        if not media_id:
            self._mark_parts(target, "published", "발행 보냄 — 게시물 번호 못 받음 (인스타에서 확인)")
            ig = getattr(self.bot, "instagram", None)
            uname = str(getattr(ig, "username", "") or "").strip().lstrip("@") if ig is not None else ""
            link = f"https://www.instagram.com/{uname}/reels/" if re.fullmatch(r"[A-Za-z0-9._]{1,30}", uname) else "https://www.instagram.com/"
            await self._owner_alert(
                "reel_unconfirmed",
                f"🚨 릴스 발행을 보냈는데 인스타가 게시물 번호를 주지 않았어요: {title}\n"
                f"인스타 앱에서 올라갔는지 확인해 주세요. 댓글→DM 자동 답장은 켜지 않았어요 (다시 발행하지 마세요).\n{link}",
                key=f"reel_unconfirmed:{reel_id}", short="릴스 올라갔는지 확인 (DM 꺼짐)", link=link,
            )
            try:
                self.bot.db.log_event("ERROR", "dealreel", f"릴스 발행 뒤 게시물 번호 없음 — DM 안 켬 ({reel_id})")
            except Exception:  # noqa: BLE001
                pass
            return None, (502, UNCONFIRMED, "발행을 보냈지만 인스타가 게시물 번호를 주지 않았어요 — 인스타 앱에서 올라갔는지 확인해 주세요. 댓글→DM 은 켜지 않았고, 다시 발행되지 않아요")

        dm_on = self._enable_ig_dm_post(media_id=media_id, reel=target)
        target["dm_enabled"] = bool(dm_on)
        self._save(doc)
        self._mark_parts(target, "published", f"발행 완료 ({media_id})")
        if not dm_on:  # 발행 전 검사에서 레퍼럴을 이미 봤으므로 거의 없는 일 — 그래도 올라간 뒤라 조용히 넘기지 않는다
            await self._owner_alert(
                "reel_unconfirmed",
                f"🚨 릴스는 올라갔는데 댓글→DM 등록이 막혔어요 (레퍼럴 확인 실패): {title}\n인스타에서 이 릴스를 확인해 주세요.",
                key=f"reel_unconfirmed:{reel_id}", short="릴스 DM 등록 실패 — 확인", link="",
            )
        return target, None

    def _qc(self, target: dict[str, Any], caption: str, doc: dict[str, Any]) -> tuple[bool, list[str]]:
        """발행 전 7항목 자동 검사 (미리보기 때는 결과만 보여 주고, 발행 때는 하나라도 틀리면 막는다)."""
        ok, problems = self._qc_base(target, caption, doc)
        problems = list(problems)
        if "최저가" in str(caption or ""):
            problems.append("캡션에 '최저가' 말이 들어 있음")
        must = reel_auto.caption_must_include(target)
        if must and must not in str(caption or ""):
            problems.append("캡션에 쇼츠 서버 필수 글(음악 출처) 누락")
        fmt = str(target.get("reel_format") or "")
        if fmt in reel_copy.REEL_FORMATS:
            kw = reel_copy.valid_keyword(target.get("comment_keyword")) or reel_copy.DEFAULT_KEYWORD
            if f"'{kw}'" not in str(caption or ""):
                problems.append(f"캡션에 댓글 낱말('{kw}') 누락")
            if len(re.findall(r"#\S", str(caption or ""))) > reel_copy.MAX_HASHTAGS:
                problems.append(f"해시태그가 {reel_copy.MAX_HASHTAGS}개를 넘음")
            if not reel_copy.check_label(target.get("price_checked_at"), self._tz_name()):
                problems.append("가격 확인 시각 없음")
        if fmt == "list":
            parts = self._parts(target)
            if len(parts) != reel_copy.LIST_ITEMS:
                problems.append("리스트 릴스의 상품이 3개가 아님")
            seen = reel_finder._load_fingerprints(self.bot.db)
            for part in parts[1:]:
                pdeal = part.get("deal") or {}
                ok_ref, ref_msg = ig_dm.check_owner_referral(
                    pdeal.get("link_url"), shop=str(pdeal.get("shop") or ""), mall=str(pdeal.get("mall") or ""),
                    topic_kind=str(pdeal.get("topic_kind") or "hotdeal"),
                )
                if not ok_ref:
                    problems.append(f"레퍼럴 없음: {ref_msg}")
                credit = str(part.get("source_credit") or "")
                if not credit_key(credit):
                    problems.append("영상 출처 표시 누락")
                elif reported_hit(doc.get("reported_sources") or {}, credit=credit,
                                  channel_id=str(part.get("source_channel_id") or ""), source_url=str(part.get("source_url") or "")):
                    problems.append(f"저작권 신고·삭제된 출처({credit}) 재사용 금지")
                if part.get("source_video_id") and f"vid:{part['source_video_id']}" in seen:
                    problems.append(f"이미 올린 원본 영상({part['source_video_id']})과 중복됨")
                won = f"{int(pdeal.get('price') or 0):,}원"
                if won not in str(caption or ""):
                    problems.append(f"캡션에 실제 가격({won}) 누락")
        return (ok and not problems), problems

    def _qc_base(self, target: dict[str, Any], caption: str, doc: dict[str, Any]) -> tuple[bool, list[str]]:
        fmt = str(target.get("reel_format") or "")
        lo_hi = reel_auto.duration_range(target)  # edit_style story_v1 (쇼츠 약속 v2): 상품 하나 11.8~15.2초 · 모음 24.8~30.2초
        return reel_finder.pre_publish_qc(
            max_duration_sec=lo_hi[1] if lo_hi else {"single": 25.5, "list": 60.5}.get(fmt),
            min_duration_sec=lo_hi[0] if lo_hi else {"single": 14.5, "list": 39.5}.get(fmt),
            db=self.bot.db,
            deal=target.get("deal") or {},
            caption=caption,
            source_credit=str(target.get("source_credit") or ""),
            video_mode=str(target.get("video_mode") or ""),
            shorts_res={
                "rendered_price": target.get("rendered_price"),
                "duration_sec": target.get("duration_sec"),
                "width": target.get("width"),
                "height": target.get("height"),
                "qc": target.get("qc") or {"ok": target.get("qc_ok", True)},
            },
            duration_sec=float(target.get("duration_sec") or 0.0),
            width=int(target.get("width") or 0),
            height=int(target.get("height") or 0),
            fingerprint=str(target.get("fingerprint") or ""),
            source_video_id=str(target.get("source_video_id") or ""),
            reported_sources=doc.get("reported_sources") or {},
            source_channel_id=str(target.get("source_channel_id") or ""),
            source_url=str(target.get("source_url") or ""),
        )

    @staticmethod
    def _preview_too_old(target: dict[str, Any]) -> bool:
        """만든 때가 없거나 못 읽으면 오래된 것으로 본다 (언제 가격인지 모르는 미리보기는 올리지 않음)."""
        raw = target.get("created_at")
        if not isinstance(raw, str) or not raw.strip():
            return True
        try:
            made = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
            if made.tzinfo is None:
                made = made.replace(tzinfo=UTC)
            return datetime.now(UTC) - made > timedelta(hours=PREVIEW_MAX_AGE_HOURS)
        except (ValueError, TypeError, OverflowError):
            return True

    def _hold_preview(self, reel_id: str) -> dict[str, Any] | None:
        """만든 릴스를 '미리보기'에 둔다 — 올리지 않음. 캡션과 7항목 검사 결과를 같이 적어 화면에 보여 준다."""
        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is None:
            return None
        caption = build_reel_caption(
            target.get("deal") or {},
            source_credit=str(target.get("source_credit") or ""),
            highlights=list(target.get("highlights") or []),
            reel=target,
        )
        ok, problems = self._qc(target, caption, doc)
        target["status"] = "preview"
        target["caption"] = caption
        target["qc_ok"] = bool(ok)
        target["qc_problems"] = problems
        target["status_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        self._save(doc)
        return target

    def _drop_preview_file(self, reel_id: str) -> None:
        if REEL_ID_RE.fullmatch(reel_id or ""):
            try:
                (self.previews_dir / f"{reel_id}.mp4").unlink(missing_ok=True)
            except OSError:
                pass

    async def make_and_autopublish(
        self,
        *,
        deal: dict[str, Any],
        source_credit: str,
        video_file: Path | None = None,
        video_url: str = "",
        highlights: list[str] | None = None,
        track: str = "share",
        source_video_id: str = "",
        candidate_id: str = "",
        source_channel_id: str = "",
        source_url: str = "",
        auto_publish: bool | None = None,
        comment_keyword: str = "",
        keyword_hint: str = "",
        checked_hint: str = "",
        source_permission: str = "",
        source_rights: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """편집 → (주인 12/23) 미리보기에 두기. 주인이 '발행'을 눌러야 7항목 검사 → 발행 + 댓글→DM.
        PREVIEW_BEFORE_PUBLISH(코드 상수)가 켜져 있는 한 auto_publish 를 보내도 바로 발행하지 않는다 (설정으로 못 끔)."""
        rec, err_t = await self._render_record(
            deal=deal,
            source_credit=source_credit,
            video_file=video_file,
            video_url=video_url,
            highlights=highlights,
            track=track,
            source_video_id=source_video_id,
            candidate_id=candidate_id,
            source_channel_id=source_channel_id,
            source_url=source_url,
            comment_keyword=comment_keyword,
            keyword_hint=keyword_hint,
            checked_hint=checked_hint,
            source_permission=source_permission,
            source_rights=source_rights,
        )
        if err_t is not None or rec is None:
            st, code, msg = err_t or (500, "failed", "릴스 생성 실패")
            return {"ok": False, "published": False, "status_code": st, "code": code, "text": msg}

        publish_now = (not PREVIEW_BEFORE_PUBLISH) and auto_publish is not False
        if not publish_now:
            held = self._hold_preview(rec["id"]) or rec
            if candidate_id:
                self._mark_candidate_status(candidate_id, "preview", PREVIEW_NOTE, manual_upload_needed=False)
            return {"ok": True, "published": False, "preview": True, "reel": self._reel_view(held), "reel_id": held["id"]}

        pub_rec, pub_err = await self._publish_record(rec["id"])
        if pub_err is not None or pub_rec is None:
            st, code, msg = pub_err or (500, "publish_failed", "자동 발행 실패")
            return {"ok": False, "published": False, "reel": rec, "status_code": st, "code": code, "text": msg}

        if candidate_id:
            self._mark_candidate_status(candidate_id, "published", f"자동 발행 완료 ({pub_rec['media_id']})")
        return {"ok": True, "published": True, "reel": pub_rec, "reel_id": pub_rec["id"], "media_id": pub_rec["media_id"],
                "dm_enabled": bool(pub_rec.get("dm_enabled"))}

    @staticmethod
    def _cand_src(cand: dict[str, Any]) -> dict[str, str]:
        """후보의 출처 식별 값 (신고 제외용: 채널 ID·원본 주소)."""
        return {
            "source_channel_id": str(cand.get("channel_id") or ""),
            "source_url": str(cand.get("source_url") or cand.get("video_url") or ""),
        }

    @staticmethod
    def _reel_view(rec: dict[str, Any]) -> dict[str, Any]:
        """화면용 릴스 기록 — 아직 안 올린 것(미리보기)은 같은 출처 영상 주소를 붙인다."""
        out = dict(rec)
        if rec.get("status") in ("preview", "made") and REEL_ID_RE.fullmatch(str(rec.get("id") or "")):
            out["preview_url"] = f"{API_PREFIX}/preview?id={rec['id']}"
            if not out.get("caption"):
                out["caption"] = build_reel_caption(
                    rec.get("deal") or {},
                    source_credit=str(rec.get("source_credit") or ""),
                    highlights=list(rec.get("highlights") or []),
                    reel=rec,
                )
            # 가격을 본 지 오래됐으면 미리보기에 알려 준다 (막지는 않음 — 영상·캡션에 확인 시각이 그대로 적혀 있음)
            try:
                seen_at = datetime.fromisoformat(str(rec.get("price_checked_at") or ""))
                out["price_check_age_h"] = int(max(0.0, (datetime.now(UTC) - seen_at).total_seconds() // 3600))
            except (ValueError, TypeError):
                pass
        return out

    def _mark_candidate_status(
        self,
        candidate_id: str,
        status: str,
        note: str = "",
        *,
        manual_upload_needed: bool | None = None,
    ) -> None:
        cands = reel_finder.load_candidates(self.bot.db)
        changed = False
        for c in cands:
            if c.get("id") == candidate_id:
                # 인스타 후보: 한 번 실패하면(까닭 무관) '폰에서 저장' 표시가 붙고, 그 뒤로는 어떤 길로도 지워지지 않는다
                # (미리보기·버리기·발행 뒤에도 그대로 — 주인 12/23 '막히면 재시도 없음')
                ig_sticky = is_ig_candidate(c) and (status == "failed" or bool(c.get("manual_upload_needed")))
                c["status"] = status
                c["note"] = (IG_DISCARD_NOTE if ig_sticky and status == "pending" else note)[:160]
                if ig_sticky:
                    c["manual_upload_needed"] = True
                    if status == "failed":
                        self._note_ig_failed(str(c.get("source_url") or c.get("video_url") or ""))
                elif manual_upload_needed is not None:
                    c["manual_upload_needed"] = bool(manual_upload_needed)
                elif status == "published":
                    c["manual_upload_needed"] = False
                changed = True
                break
        if changed:
            reel_finder.save_candidates(self.bot.db, cands)

    async def find_candidates(self, *, queries: list[tuple[str, str]] | None = None) -> dict[str, Any]:
        doc = self._load()
        res = await reel_finder.refresh_candidates(
            self.bot,
            youtube_fetch_fn=self.youtube_fetch_fn,
            match_fn=self.match_fn,
            reported_sources=doc.get("reported_sources") or {},
            queries=queries,
        )
        # 인스타 공개 릴스 후보 (주인 12/23 결정 4) — 인스타에는 요청 0, 공식 검색 결과의 공개 주소만. 실패해도 유튜브 결과는 그대로
        if self._opt("instagram_candidates") and (self.ig_search_fn is not None or reel_finder._kakao_key(self.bot)):
            try:
                ig_res = await reel_finder.refresh_instagram_candidates(
                    self.bot,
                    deals=list_selectable_deals(self.bot, limit=25, only_referral=True),
                    search_fn=self.ig_search_fn,
                    reported_sources=doc.get("reported_sources") or {},
                )
            except Exception as exc:  # noqa: BLE001
                log.info("dealreel: instagram candidates skipped (%s)", type(exc).__name__)
                ig_res = {}
            n_ig = int(ig_res.get("ig_added") or 0)
            res["ig_added"] = n_ig
            res["ig_searched"] = int(ig_res.get("ig_searched") or 0)
            if n_ig:
                res["summary_text"] = f"{res.get('summary_text') or ''} · 인스타 후보 {n_ig}개".strip(" ·")
                res["candidates"] = reel_finder.load_candidates(self.bot.db)[:30]
                try:
                    last = json.loads(self.bot.db.kv_get(reel_finder.KV_LAST_FIND_SUMMARY) or "{}")
                    if isinstance(last, dict):
                        last["text"] = res["summary_text"]
                        last["ig_added"] = n_ig
                        self.bot.db.kv_set(reel_finder.KV_LAST_FIND_SUMMARY, json.dumps(last, ensure_ascii=False))
                except Exception:  # noqa: BLE001
                    pass
        return res

    async def retry_waiting_candidates(self, *, now: datetime | None = None) -> dict[str, Any]:
        """예산 대기(waiting) 후보만 쿠팡/DB 상품에 다시 매칭한다(유튜브 호출 0)."""
        doc = self._load()
        return await reel_finder.retry_waiting_candidates(
            self.bot,
            match_fn=self.match_fn,
            reported_sources=doc.get("reported_sources") or {},
            now=now,
        )

    async def run_auto_legal(self) -> dict[str, Any]:
        """① 완전 자동 갈래: 합법 무료 영상(Pexels·Pixabay) 또는 브랜드 허락 공식 영상만 사용.
        퀄리티 기준 미달이거나 레퍼럴 상품이 없으면 올리지 않는다(하루 편수 강제 없음).
        주인 12/30 10:28: 다시 끔 (STOCK_AUTO_ENABLED False — 스톡 영상은 AI 티, 실제 물건 영상만). 켜면 키·공식 영상 목록이 없을 때 조용히 건너뜀.
        상업 이용 라이선스가 확인된 영상만 (스톡 license 가 STOCK_LICENSES 안 · 공식 영상은 brand_authorized) — 권리 칸(source_rights)을
        쇼츠 서버에 그대로 보내고, 발행은 미리보기 → 자동 발행 문(광고 고지·안 쓰는 말·쇼츠 깨끗함·하루 2편·발행 시각 창) 그대로."""
        if not STOCK_AUTO_ENABLED:
            return {"ok": True, "published": False, "disabled": True, "reason": STOCK_AUTO_OFF_NOTE}
        officials = reel_finder.list_official_videos(self.bot.db)
        has_key = bool(os.environ.get("PEXELS_API_KEY", "").strip() or os.environ.get("PIXABAY_API_KEY", "").strip())
        if not has_key and not officials and self.stock_fetch_fn is None:
            return {"ok": True, "published": False, "skipped": "no_key", "reason": STOCK_NO_KEY_NOTE}
        if any(r.get("status") == "preview" and r.get("track") == "auto" for r in self._load().get("reels") or []):
            return {"ok": True, "published": False, "reason": "미리보기에 확인을 기다리는 자동 릴스가 있어요 — 먼저 발행하거나 버려 주세요"}
        deals = list_selectable_deals(self.bot, limit=25, only_referral=True)
        if not deals:
            return {"ok": True, "published": False, "reason": "레퍼럴이 확인된 상품이 없어요"}

        seen_fps = reel_finder._load_fingerprints(self.bot.db)
        stock_fn = self.stock_fetch_fn or reel_finder.fetch_legal_stock_video

        for deal in deals[:8]:
            # 1) 브랜드 허락 공식 영상 우선
            matched_vid: dict[str, Any] | None = None
            for ov in officials:
                if ov.get("deal_id") == deal["deal_id"] or ov.get("product_id") == deal.get("product_id"):
                    v_u = str(ov.get("video_url") or "").strip()
                    if not v_u.startswith("https://") or reel_finder.looks_like_image_url(v_u):
                        continue
                    vid_id = str(ov.get("source_video_id") or f"official_{deal['deal_id']}")
                    if f"vid:{vid_id}" not in seen_fps:
                        matched_vid = {
                            "video_url": v_u,
                            "source_credit": str(ov.get("source_credit") or deal.get("mall") or "공식 브랜드"),
                            "source_video_id": vid_id,
                            "quality_score": float(ov.get("quality_score") or 85.0),
                            # list_official_videos 는 brand_authorized=True 인 것만 — 그 표시를 근거로 적는다 (지어내지 않음)
                            "source_rights": {"kind": "brand_authorized", "note": (
                                f"공식 영상 목록 brand_authorized · {str(ov.get('note') or ov.get('permission_note') or ov.get('source_credit') or '')}"
                            ).strip(" ·")[:200]},
                        }
                        break

            # 2) 상업 이용 무료 영상 API (Pexels / Pixabay)
            if matched_vid is None:
                kw = reel_finder.extract_product_keyword(deal["title"]) or "home lifestyle"
                cand_vid = await stock_fn(kw)
                if cand_vid and float(cand_vid.get("quality_score") or 0) >= reel_finder.MIN_AUTO_QUALITY_SCORE:
                    v_u = str(cand_vid.get("video_url") or "").strip()
                    vid_id = str(cand_vid.get("source_video_id") or "")
                    rights = reel_pick.source_rights({"license": cand_vid.get("license")})
                    if not reel_pick.rights_auto_ok(rights)[0]:  # 상업 이용 라이선스가 확인 안 된 영상은 안 씀 (12/30)
                        log.info("dealreel: 무료 영상 라이선스 확인 안 됨 — 건너뜀 (%s)", str(cand_vid.get("license") or "없음")[:40])
                    elif v_u.startswith("https://") and not reel_finder.looks_like_image_url(v_u) and (not vid_id or f"vid:{vid_id}" not in seen_fps):
                        matched_vid = {**cand_vid, "source_rights": rights}

            if matched_vid is None:
                continue

            if float(matched_vid.get("quality_score") or 0) < reel_finder.MIN_AUTO_QUALITY_SCORE:
                continue

            res = await self.make_and_autopublish(
                deal=deal,
                source_credit=str(matched_vid.get("source_credit") or "Pexels"),
                video_url=str(matched_vid["video_url"]),
                highlights=[f"{deal['mall']} · 지금 {int(deal['price']):,}원"],
                track="auto",
                source_video_id=str(matched_vid.get("source_video_id") or ""),
                source_url=str(matched_vid["video_url"]),
                source_rights=dict(matched_vid.get("source_rights") or {}),
            )
            if res.get("preview"):
                res["reason"] = ("편집까지 끝났어요 — 검사를 넘으면 발행 시각 창 안에서 자동으로 올려요" if reel_auto.is_on(self.bot)
                                 else "편집까지 끝났어요 — 미리보기에서 확인하고 '발행'을 눌러 주세요")
            return res

        return {"ok": True, "published": False, "reason": "퀄리티 기준을 넘는 합법 자동 영상이 없어 올리지 않았어요"}

    # ---------------------------------------------------------- 12/29 완전 자동 (주인 '풀자동 · 발행까지 전부' — reel_auto.py)
    AUTO_CYCLE_GAP_SEC = 120

    def start_auto_cycle(self, *, now: datetime | None = None) -> bool:
        """완전 자동 한 바퀴를 뒤에서 시작 (이미 도는 중이거나 2분 안에 돌았으면 안 함). 쇼츠 제작·인스타 발행이 몇 분 걸려
        1분 주기(dashboard_loop)를 붙잡지 않게 (주인 11/08 '일하는 중에도 바로 대답')."""
        if not reel_auto.is_on(self.bot):
            return False
        if self._auto_task is not None and not self._auto_task.done():
            return False
        cur = now or datetime.now(UTC)
        if self._auto_last is not None and (cur - self._auto_last).total_seconds() < self.AUTO_CYCLE_GAP_SEC:
            return False
        self._auto_last = cur
        self._auto_task = asyncio.create_task(self.auto_cycle(now=now))
        return True

    async def auto_cycle(self, *, now: datetime | None = None) -> dict[str, Any]:
        """① 미리보기에 있는 릴스를 검사해 올림 (자동이 켜져 있으면 주인 '발행' 누름 없이) ② 다음 후보를 골라 만들고 올림."""
        if not reel_auto.is_on(self.bot):
            return {"ok": True, "off": True}
        cur = now or datetime.now(UTC)
        out: dict[str, Any] = {"ok": True}
        try:
            out["published"] = await self._auto_publish_ready(now=cur)
            out["produced"] = await self._auto_produce_next(now=cur)
        except Exception as exc:  # noqa: BLE001
            log.exception("dealreel: 완전 자동 한 바퀴 실패")
            reel_auto.log_event(self.bot.db, "error", f"자동 한 바퀴 오류: {type(exc).__name__}", now=cur)
            self._auto_job = {"state": "idle", "text": f"오류로 멈춤 — 다음 바퀴에 다시 ({type(exc).__name__})", "at": cur.isoformat(timespec="seconds")}
            out["ok"] = False
        return out

    async def _auto_publish_ready(self, *, now: datetime) -> list[dict[str, Any]]:
        doc = self._load()
        ready = [r for r in doc.get("reels") or [] if r.get("status") in ("preview", "made") and not r.get("auto_pub_blocked")]
        ready.sort(key=lambda r: str(r.get("created_at") or ""))
        res: list[dict[str, Any]] = []
        for r in ready:
            nxt = str(r.get("auto_pub_next_at") or "")
            if nxt and nxt > now.isoformat(timespec="seconds"):
                continue
            one = await self._auto_publish_one(str(r.get("id") or ""), now=now)
            res.append(one)
            if one.get("code") in ("daily_cap", "paused"):
                break
        return res

    def _auto_update_reel(self, reel_id: str, **fields: Any) -> dict[str, Any] | None:
        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is None:
            return None
        for k, v in fields.items():
            if v is None:
                target.pop(k, None)
            else:
                target[k] = v
        self._save(doc)
        return target

    def _auto_drop_reel(self, reel_id: str) -> None:
        doc = self._load()
        doc["reels"] = [r for r in doc.get("reels") or [] if r.get("id") != reel_id]
        self._save(doc)
        self._drop_preview_file(reel_id)

    def _auto_fail(self, cid: str, why: str, *, now: datetime, back_to_queue: bool = False) -> dict[str, Any]:
        """자동 OK 한 후보가 떨어짐 — 그 후보는 자동에서 빼고(또는 다시 줄에) 한 주 OK 를 거둔다 → 다음 바퀴에 다음 후보."""
        cands = reel_finder.load_candidates(self.bot.db)
        cand = next((c for c in cands if c.get("id") == cid), None)
        if cand is not None:
            if back_to_queue:
                cand["status"] = "pending"
                cand["note"] = f"완전 자동 — 다시 만들어요 ({why})"[:160]
            else:
                was_auto = bool(cand.get("auto_approved"))
                cand["status"] = "failed"
                cand["note"] = f"완전 자동에서 뺌: {why}"[:160]
                cand["auto_skip"] = why[:80]
                if was_auto:
                    cand["auto_approved"] = False
                    cand["pick_state"] = reel_pick.STATE_TABLE
                    reel_pick.drop_approval(self.bot.db, cid)
            reel_finder.save_candidates(self.bot.db, cands)
        reel_auto.log_event(self.bot.db, "requeue" if back_to_queue else "skip", why, cid=cid, now=now)
        self._auto_job = {"state": "idle", "text": ("다시 만들기 줄로: " if back_to_queue else "건너뜀: ") + why[:120],
                          "at": now.isoformat(timespec="seconds")}
        return {"ok": False, "candidate_id": cid, "skipped": why}

    async def _auto_publish_one(self, reel_id: str, *, now: datetime) -> dict[str, Any]:
        """미리보기 하나를 주인 누름 없이 올린다 — 자동 발행 문(publish_gate) + 기존 7항목 검사·하루 2편·가격·레퍼럴 그대로."""
        # 주인 12/30 — 새 틀 전까지 자동 발행 멈춤(코드 상수) · 인스타 경고가 한 번이라도 기록되면 멈춤(kv) — 미리보기에 '멈춤'으로 남김
        block = reel_auto.auto_publish_block(self.bot.db)
        if block:
            return self._auto_pub_paused(reel_id, now=now, note=block)
        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is None:
            return {"ok": False, "reel_id": reel_id, "code": "not_found"}
        is_auto = target.get("track") == reel_auto.AUTO_TRACK
        cid = str(target.get("candidate_id") or "")
        title = str((target.get("deal") or {}).get("title") or reel_id)[:40]
        b_why = reel_pick.blocked_source_why(video_id=str(target.get("source_video_id") or ""),
                                             urls=(str(target.get("source_url") or ""), str(target.get("video_url") or "")))
        if b_why:  # 제외 목록 영상으로 이미 만든 미리보기는 자동으로 올리지 않는다
            return self._auto_reject(target, [f"원본 영상 제외 목록: {b_why}"], code="source_blocked", now=now)
        caption = build_reel_caption(target.get("deal") or {}, source_credit=str(target.get("source_credit") or ""),
                                     highlights=list(target.get("highlights") or []), reel=target)
        # 쇼츠 서버 최종 판정 auto_publish_ok === true 일 때만 (12/29 쇼츠 총괄 6 약속) — 칸이 없으면(옛 판) 미리보기에서 기다림
        verdict, vwhy = reel_auto.contract_verdict(target)
        if verdict == "missing":
            if not target.get("auto_wait_contract"):
                self._auto_update_reel(reel_id, auto_wait_contract=True)
                reel_auto.log_event(self.bot.db, "wait_contract", f"{title} — {vwhy}", reel_id=reel_id, now=now)
            self._auto_job = {"state": "waiting_contract", "text": vwhy, "at": now.isoformat(timespec="seconds")}
            return {"ok": False, "reel_id": reel_id, "code": "wait_contract"}
        # 쇼츠 약속 v2: 원본 권리가 허락·라이선스가 아니거나(official_public·빈 값) clean null → 자동 발행 안 함 · 미리보기에만 (주인이 보고 발행)
        # (쇼츠 서버는 그런 원본이면 auto_publish_ok=false 를 줌 — 그래도 버리지 않고 미리보기. 더러운 영상(clean=false)만 버림)
        hold = reel_auto.preview_only_reasons(target)
        dirty = ((target.get("shorts_contract") or {}).get("clean") is False)
        if verdict == "no" and (dirty or not hold):
            return self._auto_reject(target, [vwhy], code="shorts_verdict", now=now)
        if verdict != "ok" or hold:
            return self._auto_hold_preview(target, hold or [vwhy], now=now)
        gate = reel_auto.publish_gate(target, caption)
        if gate:
            return self._auto_reject(target, gate, code="auto_gate", now=now)
        wait = self._auto_pub_slot_wait(target, title, now=now)
        if wait is not None:
            return wait
        pub, err = await self._publish_record(reel_id)
        if err is None and pub is not None:
            reel_auto.log_event(self.bot.db, "published", f"올림: {title} ({pub.get('media_id')})", cid=cid, reel_id=reel_id, now=now)
            await self._auto_notify(pub, now=now)
            self._auto_job = {"state": "idle", "text": f"올림: {title}", "at": now.isoformat(timespec="seconds")}
            return {"ok": True, "reel_id": reel_id, "media_id": pub.get("media_id"), "dm_enabled": bool(pub.get("dm_enabled"))}
        st, code, msg = err or (500, "publish_failed", "발행 실패")
        if code in ("daily_cap", "list_today"):
            day = self._today_local(now)
            self._auto_update_reel(reel_id, auto_pub_slot=None)  # 내일 창 안에서 새 시각을 고름 (12/30 R6)
            if target.get("auto_wait_day") != day:
                self._auto_update_reel(reel_id, auto_wait_day=day)
                reel_auto.log_event(self.bot.db, "wait", f"하루 발행 상한 — 내일 올려요: {title}", reel_id=reel_id, now=now)
            return {"ok": False, "reel_id": reel_id, "code": code}
        if code == UNCONFIRMED:  # 발행은 나갔고 번호만 못 받음 — 큰 알림은 _publish_record 가 이미 보냄
            reel_auto.log_event(self.bot.db, "unconfirmed", f"발행 보냄 · 번호 못 받음: {title}", reel_id=reel_id, now=now)
            return {"ok": False, "reel_id": reel_id, "code": code}
        if code in ("publish_failed", "ig_off", "dry_run"):  # 잠깐 실패 — 30분 뒤 다시, 3번까지
            tries = int(target.get("auto_pub_tries") or 0) + 1
            nxt = (now + timedelta(minutes=reel_auto.PUB_RETRY_MIN)).isoformat(timespec="seconds")
            blocked = f"자동 발행 {tries}번 실패: {msg}"[:160] if tries >= reel_auto.PUB_TRIES_MAX else None
            self._auto_update_reel(reel_id, auto_pub_tries=tries, auto_pub_next_at=nxt, auto_pub_blocked=blocked,
                                   auto_pub_error=f"{code}: {msg}"[:160])
            reel_auto.log_event(self.bot.db, "pub_retry", f"발행 실패({code}) {tries}/{reel_auto.PUB_TRIES_MAX}: {title} — {msg}"[:200],
                                reel_id=reel_id, now=now)
            return {"ok": False, "reel_id": reel_id, "code": code, "tries": tries}
        if code in ("preview_stale", "preview_price_changed") and is_auto and cid:
            self._auto_drop_reel(reel_id)
            return {**self._auto_fail(cid, msg[:80], now=now, back_to_queue=True), "code": code}
        return self._auto_reject(target, [msg], code=code, now=now)

    def _auto_pub_slot_wait(self, target: dict[str, Any], title: str, *, now: datetime) -> dict[str, Any] | None:
        """주인 12/30 R6: 자동 발행은 pub_window(기본 18~21시) 안 무작위 시각에만 — 그 시각이 아니면 기다림 결과, 올릴 때면 None.
        정한 시각(auto_pub_slot)이 지났는데 창 밖이면(서버가 쉬었던 등) 다음 창에서 새로 고른다. 창이 없으면(설정 []) 바로 올림."""
        reel_id = str(target.get("id") or "")
        slot: datetime | None = None
        raw = str(target.get("auto_pub_slot") or "")
        if raw:
            try:
                slot = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                if slot.tzinfo is None:
                    slot = slot.replace(tzinfo=UTC)
            except ValueError:
                slot = None
        if slot is not None and slot <= now and reel_auto.in_pub_window(self.bot, now):
            return None
        if slot is None or slot <= now:
            if reel_auto.pub_window(self.bot) is None:
                return None
            slot = reel_auto.pick_pub_slot(self.bot, now)
            if slot is None:
                return None
            iso = slot.isoformat(timespec="seconds")
            self._auto_update_reel(reel_id, auto_pub_slot=iso, auto_pub_next_at=iso)
            local = slot.astimezone(reel_auto._tz(self.bot))
            when = ("오늘" if local.date() == now.astimezone(local.tzinfo).date() else "내일") + local.strftime(" %H:%M")
            reel_auto.log_event(self.bot.db, "slot", f"발행 시각 {when} (창 {reel_auto.window_text(self.bot)} 안 무작위): {title}",
                                reel_id=reel_id, now=now)
        if slot <= now:
            return None
        local = slot.astimezone(reel_auto._tz(self.bot))
        self._auto_job = {"state": "waiting_slot", "text": f"{local.strftime('%m/%d %H:%M')}에 올려요 (발행 시각 창 안 무작위): {title}",
                          "at": now.isoformat(timespec="seconds")}
        return {"ok": False, "reel_id": reel_id, "code": "wait_slot", "slot": slot.isoformat(timespec="seconds")}

    def _auto_hold_preview(self, target: dict[str, Any], reasons: list[str], *, now: datetime) -> dict[str, Any]:
        """자동 발행은 안 되는 릴스 — 버리지 않고 미리보기에 둔다 (주인이 '발행'을 누르면 기존 검사 뒤 올라감).
        자동 바퀴는 막지 않음(auto_pub_blocked) — 다음 후보는 하루·주 상한 안에서 그대로."""
        rid = str(target.get("id") or "")
        why = " · ".join(str(p) for p in reasons[:3])[:160]
        if target.get("auto_pub_blocked") != why:
            self._auto_update_reel(rid, auto_pub_blocked=why, auto_preview_only=True)
            reel_auto.log_event(self.bot.db, "preview_only", f"미리보기만(자동 발행 안 함): {why}", reel_id=rid,
                                cid=str(target.get("candidate_id") or ""), now=now)
        self._auto_job = {"state": "idle", "text": f"미리보기에 둠 — {why}"[:160], "at": now.isoformat(timespec="seconds")}
        return {"ok": False, "reel_id": rid, "code": "preview_only", "reasons": list(reasons)[:4]}

    def _auto_pub_paused(self, reel_id: str, *, now: datetime, note: str = "") -> dict[str, Any]:
        """자동 발행 멈춤(주인 12/30) — 인스타에 올리지 않고 미리보기에 '멈춤' 표시만 (버리지 않음 · 멈춤이 풀리면 그대로 이어서).
        note: 코드 상수 멈춤(PUBLISH_PAUSED_NOTE) 또는 인스타 경고 기록(STRIKE_NOTE)."""
        note = note or reel_auto.PUBLISH_PAUSED_NOTE
        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is not None and target.get("auto_pub_paused") != note:
            self._auto_update_reel(reel_id, auto_pub_paused=note)
            title = str((target.get("deal") or {}).get("title") or reel_id)[:40]
            head = "자동 발행 멈춤(인스타 경고 기록)" if note == reel_auto.STRIKE_NOTE else "자동 발행 멈춤(주인 12/30)"
            reel_auto.log_event(self.bot.db, "paused", f"{head} — 미리보기에 둠: {title}", reel_id=reel_id, now=now)
        self._auto_job = {"state": "paused", "text": note, "at": now.isoformat(timespec="seconds")}
        return {"ok": False, "reel_id": reel_id, "code": "paused", "reason": note}

    def _auto_reject(self, target: dict[str, Any], problems: list[str], *, code: str, now: datetime) -> dict[str, Any]:
        """자동 발행 문에서 막힘 — 자동 릴스는 버리고 그 후보를 빼서 다음 후보로, 주인이 만든 미리보기는 그대로 두고 표시만."""
        rid = str(target.get("id") or "")
        why = " · ".join(str(p) for p in problems[:3])[:160]
        if target.get("track") == reel_auto.AUTO_TRACK:
            self._auto_drop_reel(rid)
            cid = str(target.get("candidate_id") or "")
            if cid:
                self._auto_fail(cid, why, now=now)
        else:
            self._auto_update_reel(rid, auto_pub_blocked=why, qc_problems=list(problems)[:6])
            reel_auto.log_event(self.bot.db, "blocked", f"자동 발행 막힘(미리보기에 둠): {why}", reel_id=rid, now=now)
        return {"ok": False, "reel_id": rid, "code": code, "problems": problems}

    async def _auto_notify(self, rec: dict[str, Any], *, now: datetime) -> None:
        """올릴 때마다 주인에게 — 릴스 주소 + '내리기' 한 번 (대시보드 #/deal/takedown/<id> → 기존 신고·삭제 처리)."""
        if not reel_auto.cfg_from(self.bot).get("notify"):
            return
        rid = str(rec.get("id") or "")
        mid = real_media_id(rec.get("media_id"))
        ig = getattr(self.bot, "instagram", None)
        link = ""
        if mid and ig is not None and hasattr(ig, "media_permalink"):
            try:
                link = str(await ig.media_permalink(mid) or "")
            except Exception:  # noqa: BLE001
                link = ""
        if not link.startswith("https://www.instagram.com/"):
            uname = str(getattr(ig, "username", "") or "").strip().lstrip("@") if ig is not None else ""
            link = f"https://www.instagram.com/{uname}/reels/" if re.fullmatch(r"[A-Za-z0-9._]{1,30}", uname) else "https://www.instagram.com/"
        self._auto_update_reel(rid, permalink=link)
        try:
            base = str(getattr(getattr(self.bot.settings, "secrets", None), "public_base_url", "") or "").rstrip("/")
        except Exception:  # noqa: BLE001
            base = ""
        down = f"{base}/dashboard/#/deal/takedown/{rid}" if base.startswith("https://") else ""
        links = ([{"label": "내리기", "url": down}] if down else []) + [{"label": "릴스 보기", "url": link}]
        deal = rec.get("deal") or {}
        text = (f"📣 딜 릴스를 자동으로 올렸어요: {str(deal.get('title') or rid)[:40]} · {int(deal.get('price') or 0):,}원\n{link}\n"
                + ("문제가 있으면 '내리기' 한 번 (댓글DM 끄고 · 출처 제외 · 인스타 지우기 시도)" if down
                   else "문제가 있으면 대시보드 딜 탭 릴스 목록에서 '신고·삭제 처리'"))
        notifier = getattr(self.bot, "notifier", None)
        if notifier is None or not hasattr(notifier, "alert"):
            return
        try:
            await notifier.alert("reel_posted", None, text, key=f"reel_posted:{rid}", short="딜 릴스 자동 올림",
                                 urgent=True, link=links[0]["url"], ttl_h=24, links=links)
        except Exception as exc:  # noqa: BLE001
            log.warning("dealreel: 자동 발행 알림 실패: %s", exc)

    async def _auto_produce_next(self, *, now: datetime) -> dict[str, Any]:
        """다음 후보를 자동 OK → 장면표 → 쇼츠 서버 제작 → 깨끗함 → 발행. 상한·진행 중이면 그냥 돌아옴."""
        c = reel_auto.cfg_from(self.bot)
        pick_cfg = reel_pick.cfg_from(self.bot)
        tz = self._tz_name()
        db = self.bot.db
        doc = self._load()
        if any(r.get("status") in ("preview", "made") and r.get("track") == reel_auto.AUTO_TRACK and not r.get("auto_pub_blocked")
               for r in doc.get("reels") or []):
            return {"skipped": "preview_waiting"}
        if any(r.get("status") == "rendering" and r.get("track") == reel_auto.AUTO_TRACK for r in doc.get("reels") or []):
            return {"skipped": "rendering"}  # 쇼츠 서버가 뒤에서 만드는 중 (poll_jobs 가 확인)
        if self._published_today(doc, now=now) >= self._daily_cap():
            return {"skipped": "daily_cap"}
        day = self._today_local(now)
        if reel_auto._day_count(db, reel_auto.KV_ATTEMPTS, day) >= int(c["attempts_day"]):
            return {"skipped": "attempts_day"}
        cands = reel_finder.load_candidates(db)
        changed = reel_pick.annotate(cands, pick_cfg, reels=list(doc.get("reels") or []), now=now)  # 같은 출처 계정 되풀이(12/30)도
        for x in cands:  # 제외 목록 영상이 이미 자동 OK 됐으면 OK 를 거둔다 (한 주 상한에서도 빠짐)
            if isinstance(x, dict) and x.get("auto_approved") and reel_pick.blocked_source_why(x):
                x["auto_approved"] = False
                x["auto_skip"] = "원본 영상 제외 목록"
                reel_pick.drop_approval(db, str(x.get("id") or ""))
                changed = True
        if changed:
            reel_finder.save_candidates(db, cands)
        resume = [x for x in cands if x.get("auto_approved") and x.get("pick_state") == reel_pick.STATE_APPROVED
                  and x.get("status") == "pending" and not x.get("auto_skip") and not x.get("repeat_block")]
        if resume:
            resume.sort(key=reel_auto.rank_key)
            return await self._auto_produce(resume[0]["id"], new=False, now=now)
        week_cap = min(int(c["weekly_cap"]), int(pick_cfg["weekly_cap"]))
        if len(reel_pick.approvals_this_week(db, now=now, tz_name=tz)) >= week_cap:
            return {"skipped": "week_cap"}
        if len(reel_pick.approvals_on_day(db, now=now, tz_name=tz)) >= int(c["daily_max"]):
            return {"skipped": "day_max"}
        reported = doc.get("reported_sources") or {}
        cand, why_n = reel_auto.choose(
            cands,
            reported_hit_fn=lambda x: reported_hit(reported, credit=str(x.get("source_credit") or ""),
                                                   channel_id=str(x.get("channel_id") or ""), source_url=str(x.get("source_url") or "")) is not None,
            published_fps=reel_finder._load_fingerprints(db),
            # 원본 쓸 근거를 지금 알 수 있는 것은 공식 브랜드 채널뿐 — 그 밖은 source_permission 'unknown' 이라 쇼츠 서버가 auto_publish_ok=false
            require_official=True,
        )
        if cand is None:
            why = " · ".join(f"{k} {v}" for k, v in sorted(why_n.items(), key=lambda kv: -kv[1])[:4])
            self._auto_job = {"state": "idle", "text": "자동 OK 할 후보 없음" + (f" ({why})" if why else " — 다음 찾기를 기다려요"),
                              "at": now.isoformat(timespec="seconds")}
            return {"skipped": "no_candidate", "why": why_n}
        return await self._auto_produce(str(cand["id"]), new=True, now=now)

    async def _auto_produce(self, cid: str, *, new: bool, now: datetime) -> dict[str, Any]:
        db = self.bot.db
        tz = self._tz_name()
        reel_auto._day_add(db, reel_auto.KV_ATTEMPTS, self._today_local(now), 1)
        cands = reel_finder.load_candidates(db)
        cand = next((x for x in cands if x.get("id") == cid), None)
        if cand is None:
            return {"skipped": "gone"}
        title = str((cand.get("deal") or {}).get("title") or cid)[:40]
        cand["auto_tries"] = int(cand.get("auto_tries") or 0) + 1
        tries = int(cand["auto_tries"])
        if new:  # 자동 OK (주인 12/29 — 후보 표는 정보로만) · 한 주 OK 기록에 'auto'
            cand["pick_state"] = reel_pick.STATE_APPROVED
            cand["pick_approved_at"] = now.isoformat(timespec="seconds")
            cand["auto_approved"] = True
            reel_pick.record_approval(db, cand, now=now, tz_name=tz, by="auto")
            reel_auto.log_event(db, "approve", f"자동 OK: {title} (기준 {float((cand.get('pick') or {}).get('score') or 0):.0f})", cid=cid, now=now)
        reel_finder.save_candidates(db, cands)
        try:  # 장면표 — 자동은 한 상품 틀 → '제작 부탁' (받기 때 storyboard 칸으로 감)
            plans = reel_plan.load_plans(db)
            old = plans.get(cid) or {}
            if (old.get("format") != reel_plan.FORMAT_SINGLE or old.get("want") != reel_plan.FORMAT_SINGLE
                    or old.get("state") != reel_plan.STATE_REQUESTED or not old.get("storyboard_v2")):
                approved = [x for x in cands if x.get("pick_state") == reel_pick.STATE_APPROVED]
                plans[cid] = reel_plan.build_plan(cand, approved, want=reel_plan.FORMAT_SINGLE, now=now, tz_name=tz)
                reel_plan.save_plans(db, plans)
                reel_plan.request_production(db, cands, cid, tz_name=tz, now=now)
        except Exception:  # noqa: BLE001 — 장면표가 망가져도 제작은 옛 틀로
            log.exception("dealreel: 자동 장면표 실패")
        self._auto_job = {"state": "rendering", "candidate_id": cid, "title": title, "text": f"쇼츠 서버에서 만드는 중: {title}",
                          "at": now.isoformat(timespec="seconds")}
        try:
            video_url = check_video_url(str(cand.get("source_url") or cand.get("video_url") or ""))
        except ValueError as exc:
            return self._auto_fail(cid, str(exc)[:80], now=now)
        rec, err = await self._render_record(
            deal=cand.get("deal") or {},
            source_credit=str(cand.get("source_credit") or cand.get("channel_title") or ""),
            video_url=video_url,
            track=reel_auto.AUTO_TRACK,
            source_video_id=str(cand.get("video_id") or ""),
            candidate_id=cid,
            keyword_hint=str(cand.get("keyword") or ""),
            checked_hint=str(cand.get("created_at") or ""),
            source_permission=reel_auto.source_permission(cand),
            source_rights=reel_auto.source_rights(cand),
            async_job=True,  # 쇼츠 약속 v2: 202 + job_id → 다음 tick 들에서 확인 (옛 판 서버는 바로 다 만든 답)
            **self._cand_src(cand),
        )
        if err is not None or rec is None:
            _st, code, msg = err or (500, "failed", "릴스 생성 실패")
            if code == "shorts_rejected":  # 깨끗하지 않음 → 영상 안 만듦 · 그 후보 버리고 다음 (다시 보내지 않음)
                return {**self._auto_fail(cid, msg[:120], now=now), "code": "rejected"}
            # 쇼츠 서버 연결·시간 초과·하루 상한(429) 같은 잠깐 실패는 그 후보를 다시 줄에 (모두 3번까지 · 하루 시도 상한 그대로)
            if code == "shorts_failed" and tries < reel_auto.PUB_TRIES_MAX:
                return self._auto_fail(cid, f"쇼츠 서버 잠깐 실패 {tries}/{reel_auto.PUB_TRIES_MAX}: {msg}"[:120], now=now, back_to_queue=True)
            return self._auto_fail(cid, f"제작 실패({code}): {msg}"[:120], now=now)
        if rec.get("status") == "rendering":
            jobs = reel_auto.pending_jobs(db)
            jobs[str(rec["job_id"])] = {"reel_id": rec["id"], "cid": cid, "started_at": now.isoformat(timespec="seconds"),
                                        "next_poll_at": (now + timedelta(seconds=reel_auto.JOB_POLL_SEC)).isoformat(timespec="seconds"),
                                        "polls": 0, "errors": 0}
            reel_auto.save_jobs(db, jobs)
            self._mark_candidate_status(cid, "pending", "완전 자동 — 쇼츠 서버가 만드는 중", manual_upload_needed=False)
            reel_auto.log_event(db, "job", f"쇼츠 서버에 맡김(job {str(rec['job_id'])[:24]}): {title}", cid=cid, reel_id=str(rec["id"]), now=now)
            self._auto_job = {"state": "rendering", "candidate_id": cid, "title": title, "job_id": rec["job_id"],
                              "text": f"쇼츠 서버에서 만드는 중(30초마다 확인): {title}", "at": now.isoformat(timespec="seconds")}
            return {"candidate_id": cid, "reel_id": rec["id"], "job_id": rec["job_id"], "code": "rendering"}
        return await self._auto_after_render(cid, rec, cand, now=now)

    async def _auto_after_render(self, cid: str, rec: dict[str, Any], cand: dict[str, Any] | None, *, now: datetime) -> dict[str, Any]:
        """다 만들어진 자동 릴스 — 깨끗함 → 미리보기 → 자동 발행 문 (바로 온 답·일 확인 done 둘 다)."""
        db = self.bot.db
        title = str((rec.get("deal") or {}).get("title") or cid)[:40]
        cand = cand or {}
        if not reel_auto.render_ready({**(rec.get("shorts_contract") or {}), "ok": True, "mp4_url": rec.get("mp4_url")}):
            self._auto_drop_reel(str(rec["id"]))  # 쇼츠 서버가 '아직'이라 함 → 같은 후보를 다음 바퀴에 다시 (만든 것을 돌려받음)
            return {**self._auto_fail(cid, "쇼츠 서버가 아직 만드는 중", now=now, back_to_queue=True), "code": "not_ready"}
        reel_auto.note_clean_seen(db, rec, now=now)
        official = bool(cand) and reel_auto.is_official(cand)
        self._auto_update_reel(str(rec["id"]), source_official=official)
        rec["source_official"] = official
        if reel_auto.clean_verdict(rec) is False:  # 쇼츠 서버가 '더러운 영상'이라 함 → 버리고 다음 후보
            self._auto_drop_reel(str(rec["id"]))
            return {**self._auto_fail(cid, "영상 깨끗함 불합격 — " + reel_auto.clean_reason(rec), now=now), "code": "dirty"}
        self._hold_preview(str(rec["id"]))
        self._mark_candidate_status(cid, "preview", "완전 자동 — 검사 통과하면 바로 올려요", manual_upload_needed=False)
        reel_auto.log_event(db, "made", f"만들어짐: {title}", cid=cid, reel_id=str(rec["id"]), now=now)
        self._auto_job = {"state": "publishing", "candidate_id": cid, "title": title, "text": f"검사·올리는 중: {title}",
                          "at": now.isoformat(timespec="seconds")}
        res = await self._auto_publish_one(str(rec["id"]), now=now)
        if self._auto_job.get("state") == "publishing":
            self._auto_job = {"state": "idle", "text": f"올리기 기다림: {title} ({res.get('code') or ''})", "at": now.isoformat(timespec="seconds")}
        return {"candidate_id": cid, "reel_id": rec["id"], "publish": res}

    # ---------------------------------------------------------- 쇼츠 약속 v2 제작 일 확인 (202 + job_id → GET /api/deal-reel/jobs/{id})
    def start_job_poll(self, *, now: datetime | None = None) -> bool:
        """맡긴 제작 일 확인을 뒤에서 한 번 (이미 도는 중이면 안 함) — 1분 tick 을 붙잡지 않게."""
        if self._job_task is not None and not self._job_task.done():
            return False
        self._job_task = asyncio.create_task(self.poll_jobs(now=now))
        return True

    async def poll_jobs(self, *, now: datetime | None = None) -> list[dict[str, Any]]:
        cur = now or datetime.now(UTC)
        out: list[dict[str, Any]] = []
        for jid, j in list(reel_auto.pending_jobs(self.bot.db).items()):
            if str(j.get("next_poll_at") or "") > cur.isoformat(timespec="seconds"):
                continue
            try:
                out.append(await self._poll_one_job(jid, j, now=cur))
            except Exception as exc:  # noqa: BLE001
                log.exception("dealreel: 제작 일 확인 실패")
                reel_auto.log_event(self.bot.db, "error", f"제작 일 확인 오류: {type(exc).__name__}", now=cur)
        return out

    def _job_done(self, jid: str) -> None:
        jobs = reel_auto.pending_jobs(self.bot.db)
        if jobs.pop(jid, None) is not None:
            reel_auto.save_jobs(self.bot.db, jobs)

    def _job_fail(self, jid: str, j: dict[str, Any], why: str, *, now: datetime, code: str) -> dict[str, Any]:
        """제작 일이 실패·거절·시간 초과 — 릴스 기록을 버리고 그 후보는 자동에서 뺌 (다시 맡기지 않음)."""
        rid, cid = str(j.get("reel_id") or ""), str(j.get("cid") or "")
        self._job_done(jid)
        doc = self._load()
        rec = next((r for r in doc.get("reels") or [] if r.get("id") == rid), None)
        if rec is not None and rec.get("status") == "rendering":
            self._auto_drop_reel(rid)
        if cid and (rec is None or rec.get("track") == reel_auto.AUTO_TRACK):
            self._auto_fail(cid, why[:120], now=now)
        elif cid:
            self._mark_candidate_status(cid, "failed", why[:120])
        return {"job_id": jid, "reel_id": rid, "candidate_id": cid, "code": code, "text": why}

    async def _poll_one_job(self, jid: str, j: dict[str, Any], *, now: datetime) -> dict[str, Any]:
        db = self.bot.db
        rid, cid = str(j.get("reel_id") or ""), str(j.get("cid") or "")
        doc = self._load()
        rec = next((r for r in doc.get("reels") or [] if r.get("id") == rid), None)
        if rec is None or rec.get("status") != "rendering":
            self._job_done(jid)  # 주인이 버렸거나 이미 처리됨
            return {"job_id": jid, "reel_id": rid, "code": "gone"}
        try:
            started = datetime.fromisoformat(str(j.get("started_at") or rec.get("job_started_at") or "").replace("Z", "+00:00"))
            if started.tzinfo is None:
                started = started.replace(tzinfo=UTC)
        except ValueError:
            started = now
        elapsed_min = (now - started).total_seconds() / 60.0
        title = str((rec.get("deal") or {}).get("title") or rid)[:40]
        shorts_base = _shorts_base_url()
        try:
            res = await asyncio.to_thread(self.shorts_job_fn, shorts_base, _shorts_api_token(), jid)
            res = res if isinstance(res, dict) else {}
        except Exception as exc:  # noqa: BLE001 — 잠깐 못 닿음: 다음 확인에 다시 (시간 초과는 그대로 셈)
            res = {"status": "unknown", "_error": str(exc)[:120]}
            j["errors"] = int(j.get("errors") or 0) + 1
        status = str(res.get(reel_auto.SHORTS_CONTRACT["job_status_field"]) or "").strip().lower()
        if status == "done":
            body = {**res, **(res.get("result") if isinstance(res.get("result"), dict) else {})}
            if body.get("rejected") is True:
                why = " · ".join(str(x) for x in (body.get("clean_reasons") or [])[:3] if x) or "깨끗하지 않음"
                return self._job_fail(jid, j, f"쇼츠 서버가 영상을 거절함: {why}", now=now, code="rejected")
            if not str(body.get("mp4_url") or "").strip():
                return self._job_fail(jid, j, "쇼츠 서버 '다 됨'인데 영상 주소 없음", now=now, code="no_mp4")
            self._apply_render_result(rec, {"ok": True, **body}, shorts_base=shorts_base)
            for k in ("job_status",):
                rec.pop(k, None)
            rec["job_done_at"] = now.isoformat(timespec="seconds")
            self._save(doc)
            self._job_done(jid)
            reel_auto.log_event(db, "job_done", f"쇼츠 서버 제작 끝({elapsed_min:.0f}분): {title}", cid=cid, reel_id=rid, now=now)
            if rec.get("track") == reel_auto.AUTO_TRACK and reel_auto.is_on(self.bot):
                cand = next((c for c in reel_finder.load_candidates(db) if c.get("id") == cid), None)
                res2 = await self._auto_after_render(cid, rec, cand, now=now)
                return {"job_id": jid, "reel_id": rid, "code": "done", "after": res2}
            held = self._hold_preview(rid) or rec  # 자동이 꺼졌으면 미리보기에 둠 (주인이 발행)
            if cid:
                self._mark_candidate_status(cid, "preview", PREVIEW_NOTE, manual_upload_needed=False)
            return {"job_id": jid, "reel_id": held.get("id"), "code": "done_preview"}
        if status == "failed":
            body = {**res, **(res.get("result") if isinstance(res.get("result"), dict) else {})}
            if body.get("rejected") is True:
                why = " · ".join(str(x) for x in (body.get("clean_reasons") or [])[:3] if x) or "깨끗하지 않음"
                return self._job_fail(jid, j, f"쇼츠 서버가 영상을 거절함: {why}", now=now, code="rejected")
            err = str(body.get("error") or body.get("detail") or "제작 실패")[:100]
            return self._job_fail(jid, j, f"쇼츠 서버 제작 실패: {err}", now=now, code="failed")
        if elapsed_min >= reel_auto.JOB_TIMEOUT_MIN:
            out = self._job_fail(jid, j, f"쇼츠 서버가 {reel_auto.JOB_TIMEOUT_MIN}분 넘게 못 끝냄 — 그만둠", now=now, code="timeout")
            await self._owner_alert(
                "reel_unconfirmed",
                f"⏱ 딜 릴스 제작이 {reel_auto.JOB_TIMEOUT_MIN}분 넘게 안 끝나서 그만뒀어요: {title}\n"
                f"쇼츠 서버 제작 일 {jid[:24]} (상태 {status or '모름'}) — 올리지 않았고 다음 후보로 넘어가요.",
                key=f"reel_job_timeout:{jid[:40]}", short="딜 릴스 제작 시간 초과", ttl_h=24,
            )
            return out
        # queued·rendering·모름 → 30초 뒤 다시
        j["polls"] = int(j.get("polls") or 0) + 1
        j["next_poll_at"] = (now + timedelta(seconds=reel_auto.JOB_POLL_SEC)).isoformat(timespec="seconds")
        j["status"] = status or "unknown"
        jobs = reel_auto.pending_jobs(db)
        if jid in jobs:
            jobs[jid] = j
            reel_auto.save_jobs(db, jobs)
        if status in ("queued", "rendering") and rec.get("job_status") != status:
            rec["job_status"] = status
            self._save(doc)
        if rec.get("track") == reel_auto.AUTO_TRACK:
            self._auto_job = {"state": "rendering", "candidate_id": cid, "title": title, "job_id": jid,
                              "text": f"쇼츠 서버에서 만드는 중({status or '확인 못 함'} · {elapsed_min:.0f}분): {title}",
                              "at": now.isoformat(timespec="seconds")}
        return {"job_id": jid, "reel_id": rid, "code": status or "unknown"}

    def _auto_view(self, doc: dict[str, Any], cands: list[dict[str, Any]]) -> dict[str, Any]:
        """딜 탭 '완전 자동' 칸 — 켜짐·꺼짐 · 줄(자동 OK 뒤 만들기 기다림) · 만드는 중 · 올리기 기다림 · 최근 올림 · 오늘·이번 주 숫자."""
        bot = self.bot
        db = bot.db
        c = reel_auto.cfg_from(bot)
        pick_cfg = reel_pick.cfg_from(bot)
        on = reel_auto.is_on(bot)
        off = reel_auto.owner_off(db)
        now = datetime.now(UTC)
        tz = self._tz_name()
        reels = doc.get("reels") or []
        times = list(c.get("find_times") or [])
        week_cap = min(int(c["weekly_cap"]), int(pick_cfg["weekly_cap"]))
        if on:
            text = (f"완전 자동 켜짐 — 하루 {len(times)}번 후보 찾기({' · '.join(times)}) → 기준 통과 후보 자동 OK(주 {week_cap}개 · 하루 "
                    f"{int(c['daily_max'])}개) → 장면표 → 쇼츠 서버 제작 → 검사 → 발행(하루 최대 {self._daily_cap()}편) → 알림('내리기')")
        elif off:
            text = f"완전 자동 꺼짐 — 주인이 껐어요 ({str(off.get('at') or '')[:16].replace('T', ' ')} UTC) · '자동 다시 켜기'로 켜요"
        else:
            text = "완전 자동 꺼짐 (설정 deal_reel.auto.enabled)"
        job = dict(self._auto_job)
        if self._auto_task is not None and not self._auto_task.done() and not job:
            job = {"state": "running", "text": "자동 한 바퀴 도는 중"}
        log_items = reel_auto._kv_json(db, reel_auto.KV_LOG, [])[-8:][::-1]
        strike = reel_auto.strike_state(db)
        return {
            "on": on,
            "cfg_enabled": bool(c.get("enabled")),
            "owner_off": bool(off),
            "text": text,
            "publish_paused": reel_auto.publish_paused(),  # 주인 12/30 — 새 틀 전까지 자동 발행 멈춤
            "paused_text": reel_auto.PUBLISH_PAUSED_NOTE if reel_auto.publish_paused() else "",
            # 주인 12/30 계정 보호 — 인스타 경고가 한 번이라도 기록되면 자동 발행 멈춤 (대시보드 '경고 받음' · 발행 오류 글)
            "strike": bool(strike),
            "strike_text": reel_auto.strike_text(strike),
            "job": job,
            "queue": [
                {"id": str(x.get("id") or ""), "title": str((x.get("deal") or {}).get("title") or "")[:60],
                 "price": int((x.get("deal") or {}).get("price") or 0), "status": str(x.get("status") or ""), "note": str(x.get("note") or "")}
                for x in cands if x.get("auto_approved") and x.get("pick_state") == reel_pick.STATE_APPROVED
                and x.get("status") in ("pending", "preview")
            ][:6],
            "ready": [
                {"reel_id": str(r.get("id") or ""), "title": str((r.get("deal") or {}).get("title") or "")[:60],
                 "track": str(r.get("track") or ""), "blocked": str(r.get("auto_pub_blocked") or ""),
                 "wait_day": str(r.get("auto_wait_day") or ""), "next_at": str(r.get("auto_pub_next_at") or ""),
                 "wait_contract": bool(r.get("auto_wait_contract")) and reel_auto.contract_verdict(r)[0] == "missing",
                 "paused": reel_auto.publish_paused() or bool(strike)}
                for r in reels if r.get("status") in ("preview", "made")
            ][:6],
            "published": [
                {"reel_id": str(r.get("id") or ""), "title": str((r.get("deal") or {}).get("title") or "")[:60],
                 "published_at": str(r.get("published_at") or ""), "permalink": str(r.get("permalink") or ""),
                 "status": str(r.get("status") or "")}
                for r in reels if r.get("track") == reel_auto.AUTO_TRACK and r.get("published_at")
            ][:5],
            "week": {"used": len(reel_pick.approvals_this_week(db, now=now, tz_name=tz)), "cap": week_cap},
            "today": {"approved": len(reel_pick.approvals_on_day(db, now=now, tz_name=tz)), "max": int(c["daily_max"]),
                      "attempts": reel_auto._day_count(db, reel_auto.KV_ATTEMPTS, self._today_local(now)), "attempts_max": int(c["attempts_day"]),
                      "yt_units": reel_auto._day_count(db, reel_auto.KV_YT_UNITS, self._today_local(now)), "yt_cap": int(c["youtube_units_day"])},
            "next_find": reel_auto.next_find_text(bot, now) if on else "",
            "score_dist": reel_auto._kv_json(db, reel_auto.KV_SCORES, {}),
            "week_line": reel_auto.weekly_summary_line(bot, now=now),
            "contract": self._auto_contract_state(reels),
            "log": log_items,
        }

    @staticmethod
    def _auto_contract_state(reels: list[dict[str, Any]]) -> dict[str, Any]:
        """쇼츠 서버 약속 칸 상태 — 마지막으로 받은 릴스 기준: 'ok'(auto_publish_ok 칸 있음) · 'waiting'(칸 없음 — 쇼츠 총괄 6 기다림) · 'none'."""
        last = next((r for r in reels if isinstance(r.get("shorts_contract"), dict)), None)
        if last is None:
            return {"state": "none", "text": "쇼츠 서버에서 받은 릴스가 아직 없어요 — 자동 발행은 쇼츠 판정 auto_publish_ok=true 일 때만"}
        verdict, why = reel_auto.contract_verdict(last)
        if verdict == "missing":
            return {"state": "waiting", "text": reel_auto.WAIT_CONTRACT_TEXT}
        return {"state": "ok", "text": f"쇼츠 서버 판정 칸 받는 중 (마지막: {'올려도 됨' if verdict == 'ok' else why})"[:160]}

    async def api_auto_switch(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """'자동 끄기' / '자동 다시 켜기' (주인 12/29 — 끄기 스위치 하나). kv 라 배포해도 그대로."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        on = bool(body.get("on"))
        reel_auto.set_owner_off(self.bot.db, not on)
        reel_auto.log_event(self.bot.db, "switch", "주인이 완전 자동을 다시 켬" if on else "주인이 완전 자동을 끔")
        self.api.audit(session8=caller.session, client8=caller.client8, action="dealreel.auto_switch", target="auto",
                       args={"on": on}, code="done", action_id=None)
        doc = self._load()
        return _jresp(200, {"ok": True, "on": reel_auto.is_on(self.bot), "auto": self._auto_view(doc, reel_finder.load_candidates(self.bot.db)),
                            "text": "완전 자동을 다시 켰어요" if on else "완전 자동을 껐어요 — 미리보기는 '발행'을 눌러야 올라가요"})

    async def api_strike(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """'경고 받음' / '경고 기록 지우기' (주인 12/30 계정 보호 — 인스타 저작권·커뮤니티 경고가 한 번이라도 기록되면 자동 발행 멈춤).
        {action: 'record'|'clear', kind: copyright|community|other, note}. kv 라 배포해도 그대로."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        action = str(body.get("action") or "record").strip().lower()
        if action not in ("record", "clear"):
            return _err(400, "bad_args", "action 은 record 또는 clear 예요")
        if action == "record":
            kind = str(body.get("kind") or "other").strip().lower()
            note = re.sub(r"\s+", " ", str(body.get("note") or "")).strip()[:120]
            reel_auto.record_strike(self.bot.db, kind=kind if kind in reel_auto.STRIKE_KINDS else "other", note=note, by="owner")
            text = "경고를 기록했어요 — 자동 발행을 멈췄어요 (미리보기는 그대로 · '발행'은 직접)"
        else:
            reel_auto.clear_strike(self.bot.db)
            text = "경고 기록을 지웠어요" + (" — 자동 발행은 주인 12/30 멈춤으로 아직 멈춰 있어요" if reel_auto.publish_paused() else "")
        self.api.audit(session8=caller.session, client8=caller.client8, action="dealreel.strike", target="auto",
                       args={"action": action}, code="done", action_id=None)
        doc = self._load()
        return _jresp(200, {"ok": True, "strike": bool(reel_auto.strike_state(self.bot.db)),
                            "auto": self._auto_view(doc, reel_finder.load_candidates(self.bot.db)), "text": text})

    # ---------------------------------------------------------- HTTP 핸들러
    def _prune_thumbs(self) -> None:
        if not self.thumbs_dir.is_dir():
            return
        files = sorted(self.thumbs_dir.glob("*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[MAX_THUMB_CACHE:]:
            try:
                old.unlink(missing_ok=True)
            except OSError:
                pass

    async def thumb(self, query: dict[str, str]) -> Any:
        """대시보드 엄격 CSP(img-src 'self') 안에서 유튜브 썸네일(i.ytimg.com/vi/<id>/hqdefault.jpg)을 동일 출처로 중계한다."""
        vid = str((query or {}).get("vid") or "").strip()
        if not YT_VID_RE.fullmatch(vid):
            return _err(400, "bad_vid", "올바른 유튜브 영상 ID 가 아니에요")
        cache_path = self.thumbs_dir / f"{vid}.jpg"
        headers = {"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"}
        if cache_path.is_file():
            try:
                cached = cache_path.read_bytes()
                if cached:
                    return 200, cached, "image/jpeg", headers
            except OSError:
                pass

        data: bytes | None = None
        ctype = "image/jpeg"
        if self.thumb_fetch_fn is not None:
            fetched = self.thumb_fetch_fn(vid)
            if asyncio.iscoroutine(fetched):
                fetched = await fetched
            if isinstance(fetched, tuple) and len(fetched) == 2 and fetched[0]:
                data, ctype = bytes(fetched[0]), str(fetched[1] or "image/jpeg")
            elif isinstance(fetched, (bytes, bytearray)) and fetched:
                data = bytes(fetched)
        else:
            urls = (
                f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
            )
            try:
                async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
                    for u in urls:
                        r = await client.get(u, headers={"Accept": "image/jpeg,image/webp,image/*"})
                        ct = str(r.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
                        if r.status_code == 200 and ct.startswith("image/") and 0 < len(r.content) <= MAX_THUMB_BYTES:
                            data = bytes(r.content)
                            ctype = ct
                            break
            except Exception as exc:  # noqa: BLE001
                log.warning("dealreel: youtube thumb fetch failed (%s): %s", vid, exc)

        if not data or len(data) > MAX_THUMB_BYTES:
            # 네트워크 차단·일시 실패 시 브라우저 콘솔 404 오류를 막기 위해 회색 자리표시 PNG(200)를 캐시 없이 반환
            return 200, _THUMB_PLACEHOLDER_PNG, "image/png", {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}

        try:
            self.thumbs_dir.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".jpg.tmp")
            tmp.write_bytes(data)
            tmp.replace(cache_path)
            self._prune_thumbs()
        except OSError:
            pass
        return 200, data, ctype, headers

    async def state(self, query: dict[str, str]) -> Any:
        self._sweep_ig_stale()
        doc = self._load()
        reels = list(doc.get("reels") or [])
        reported = dict(doc.get("reported_sources") or {})
        deals = list_selectable_deals(self.bot, limit=30, only_referral=False)
        raw_candidates = reel_finder.load_candidates(self.bot.db)
        # 새 기준(주인 12/25): 옛 후보도 여기서 한 번 매긴다 → 기준 통과는 '후보 표', 주인 OK 뒤에만 릴스
        pick_cfg = reel_pick.cfg_from(self.bot)
        if reel_pick.annotate(raw_candidates, pick_cfg, reels=reels):  # 같은 출처 계정 되풀이(주인 12/30)도 여기서
            reel_finder.save_candidates(self.bot.db, raw_candidates)
        candidates: list[dict[str, Any]] = []
        for c in raw_candidates:
            if not reel_finder.has_candidate_video(c):
                continue
            vid = str(c.get("video_id") or "").strip()
            t_url = reel_finder.youtube_thumbnail_url(vid, str(c.get("thumbnail_url") or ""))
            enriched = {**c, "thumbnail_url": t_url}
            if str(c.get("platform") or "") == "instagram" or is_instagram_url(str(c.get("source_url") or "")):
                enriched["platform"] = "instagram"
                enriched["thumbnail_url"] = ""
            elif YT_VID_RE.fullmatch(vid):
                enriched["thumb_proxy_url"] = f"{API_PREFIX}/thumb?vid={vid}"
            candidates.append(enriched)
        counts = {
            "made": sum(1 for r in reels if r.get("status") == "made"),
            "preview": sum(1 for r in reels if r.get("status") in ("preview", "made")),
            "published": sum(1 for r in reels if r.get("status") in PUBLISHED_STATES),
            "unconfirmed": sum(1 for r in reels if r.get("status") == UNCONFIRMED),
            "reported": sum(1 for r in reels if r.get("status") in ("reported", "deleted")),
            "candidates": sum(1 for c in candidates if c.get("status") == "pending"),
            "waiting": sum(1 for c in candidates if c.get("status") == "waiting"),
        }
        ig = getattr(self.bot, "instagram", None)
        ig_ready = bool(ig is not None and getattr(ig, "enabled", False))
        summary_line = reel_finder.evening_reel_summary_line(self.bot.db, tz_name=self.bot.settings.app.timezone)
        dm_pause = ig_dm.read_pause_status(self.bot.db, tz_name=self.bot.settings.app.timezone)
        last_find = reel_finder.load_last_find_summary(self.bot.db)
        share_notice = ""
        raw_notice = self.bot.db.kv_get(KV_SHARE_NOTICE)
        if raw_notice:
            try:
                share_notice = str((json.loads(raw_notice) or {}).get("text") or "")
            except ValueError:
                share_notice = ""
        return _jresp(200, {
            "ok": True,
            "video_only": True,
            "deals": deals,
            "candidates": candidates[:30],
            "reels": [self._reel_view(r) for r in reels[:60]],
            "reported_sources": self._reported_list(reported),
            "takedown_pending": [
                {
                    "reel_id": str(r.get("id") or ""),
                    "title": str((r.get("deal") or {}).get("title") or ""),
                    "permalink": str((r.get("takedown") or {}).get("permalink") or ""),
                    "reason": str(r.get("report_reason") or ""),
                }
                for r in reels
                if (r.get("takedown") or {}).get("state") == TAKEDOWN_MANUAL
            ],
            "preview_before_publish": bool(PREVIEW_BEFORE_PUBLISH) and not reel_auto.is_on(self.bot),
            "auto": self._auto_view(doc, raw_candidates),
            "ig_day_stop": {"on": True, "text": IG_DAY_STOP_NOTE} if self._ig_stopped_today() else {"on": False, "text": ""},
            "daily_cap": {"cap": self._daily_cap(), "used": self._published_today(doc)},
            "format_plan": self._format_plan(doc, raw_candidates),
            "pick_table": self._pick_table_with_plans(raw_candidates, pick_cfg),
            "pick_gate_note": reel_pick.GATE_NOTE,
            "list_job": dict(self._list_job),
            "stock_auto": bool(STOCK_AUTO_ENABLED),
            "counts": counts,
            "today_summary": summary_line,
            "dm_pause": dm_pause,
            "last_find_summary": last_find,
            "last_share_notice": share_notice,
            "shorts_ready": bool(_shorts_base_url() and _shorts_api_token()),
            "ig_ready": ig_ready,
            "max_video_mb": MAX_VIDEO_BYTES // (1024 * 1024),
        })

    def _pick_table_with_plans(self, raw_candidates: list[dict[str, Any]], pick_cfg: dict[str, Any]) -> dict[str, Any]:
        """후보 표 + OK 한 후보 밑의 시험안 장면표 (주인 12/28 — 만들기 전에 먼저 보기)."""
        tz = self._tz_name()
        table = reel_pick.build_table(raw_candidates, self.bot.db, tz_name=tz, cfg=pick_cfg)
        try:
            reel_plan.attach_to_table(table, reel_plan.ensure_plans(self.bot.db, raw_candidates, tz_name=tz))
        except Exception:  # noqa: BLE001 — 장면표가 망가져도 후보 표·OK 는 그대로
            log.exception("dealreel: 시험안 장면표 만들기 실패")
        # 12/29 완전 자동이 켜져 있으면 표는 정보로만 (서버가 기준 통과 후보를 골라 OK) — 화면은 OK 단추를 숨김
        table["auto_on"] = reel_auto.is_on(self.bot)
        if table["auto_on"]:
            table["text"] = (f"새 기준 후보 표 ({table.get('week')}) — 완전 자동: 서버가 기준 통과 후보를 골라 만들어요 · "
                             f"이번 주 {table.get('approved_week')}/{table.get('cap')} (정보만)")
        return table

    async def api_plan_request(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """시험안 장면표 '이대로 제작 부탁' — 쇼츠 총괄이 읽는 줄(dealreel:plan_requests)에 넣고 보드에 붙일 한 줄을 준다."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        if not cid:
            return _err(400, "bad_id", "후보 번호가 비어 있어요")
        cands = reel_finder.load_candidates(self.bot.db)
        plan = reel_plan.request_production(self.bot.db, cands, cid, tz_name=self._tz_name())
        if plan is None:
            return _err(409, "plan_not_approved", f"OK 한 후보만 제작을 부탁할 수 있어요 — {reel_pick.GATE_NOTE}")
        return _jresp(200, {
            "ok": True, "candidate_id": cid, "plan": plan, "board_line": plan.get("board_line", ""),
            "text": "제작 부탁을 적었어요 — 쇼츠 총괄이 이 장면표대로 만들어요 (후보 카드 '서버로 받기' 때 장면표가 같이 가요)",
        })

    async def api_plan_rewrite(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """시험안 장면표 '다시 쓰기' — 같은 사실로 말만 바꾼 다음 변형 (format=single 이면 한 상품 틀, auto 면 다시 고름)."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        if not cid:
            return _err(400, "bad_id", "후보 번호가 비어 있어요")
        want = str(body.get("format") or "").strip()
        cands = reel_finder.load_candidates(self.bot.db)
        plan = reel_plan.rewrite(self.bot.db, cands, cid, want=want, tz_name=self._tz_name())
        if plan is None:
            return _err(409, "plan_not_approved", f"OK 한 후보만 장면표가 있어요 — {reel_pick.GATE_NOTE}")
        return _jresp(200, {"ok": True, "candidate_id": cid, "plan": {**plan, "problems": reel_plan.plan_problems(plan)},
                            "text": "장면표를 다시 썼어요"})

    @staticmethod
    def _reported_list(reported: dict[str, Any]) -> list[dict[str, Any]]:
        """신고 출처 목록 (한 출처가 열쇠 여러 개로 적혀 있어도 한 줄)."""
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for k, v in (reported or {}).items():
            if not isinstance(v, dict):
                continue
            ident = str(v.get("key") or k)
            if ident in seen:
                continue
            seen.add(ident)
            out.append(v)
        return out

    async def api_find(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        res = await self.find_candidates()
        return _jresp(200, res)

    async def api_candidate_open(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        if not cid:
            return _err(400, "bad_id", "후보 번호가 비어 있어요")
        reel_finder.mark_last_opened_candidate(self.bot.db, cid)
        return _jresp(200, {"ok": True, "candidate_id": cid})

    async def api_candidate_skip(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        if not cid:
            return _err(400, "bad_id", "후보 번호가 비어 있어요")
        self._mark_candidate_status(cid, "skipped", "건너뜀")
        return _jresp(200, {"ok": True, "candidate_id": cid})

    async def api_pick_approve(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """새 기준 후보 표에서 주인 'OK' (주인 12/25) — 이 뒤에만 그 후보로 릴스를 만든다. 한 주 OK 3개까지."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        if not cid:
            return _err(400, "bad_id", "후보 번호가 비어 있어요")
        cands = reel_finder.load_candidates(self.bot.db)
        pick_cfg = reel_pick.cfg_from(self.bot)
        cap = int(pick_cfg["weekly_cap"])
        reel_pick.annotate(cands, pick_cfg, reels=list(self._load().get("reels") or []))
        cand = next((c for c in cands if c.get("id") == cid), None)
        if cand is None:
            return _err(404, "not_found", "후보를 찾을 수 없어요")
        if cand.get("pick_state") == reel_pick.STATE_APPROVED:
            return _jresp(200, {"ok": True, "candidate_id": cid, "pick_state": reel_pick.STATE_APPROVED, "text": "이미 OK 한 후보예요"})
        if cand.get("pick_state") != reel_pick.STATE_TABLE:
            why = " · ".join((cand.get("pick") or {}).get("excluded") or []) or str(cand.get("repeat_block") or "") or "후보 표에 없는 후보"
            return _err(409, "pick_not_in_table", f"새 기준에 안 맞아 OK 할 수 없어요: {why}"[:200])
        if cand.get("status") not in ("pending", "failed"):
            return _err(409, "pick_bad_status", "대기 중인 후보만 OK 할 수 있어요")
        tz = self._tz_name()
        if len(reel_pick.approvals_this_week(self.bot.db, tz_name=tz)) >= cap:
            return _err(429, "pick_week_cap", reel_pick.cap_note(pick_cfg))
        cand["pick_state"] = reel_pick.STATE_APPROVED
        cand["pick_approved_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        reel_finder.save_candidates(self.bot.db, cands)
        reel_pick.record_approval(self.bot.db, cand, tz_name=tz)
        used = len(reel_pick.approvals_this_week(self.bot.db, tz_name=tz))
        try:  # 12/28: OK 하면 바로 시험안 장면표 (만들기 전에 주인이 먼저 봄)
            reel_plan.ensure_plans(self.bot.db, cands, tz_name=tz)
        except Exception:  # noqa: BLE001
            log.exception("dealreel: 시험안 장면표 만들기 실패")
        return _jresp(200, {
            "ok": True, "candidate_id": cid, "pick_state": reel_pick.STATE_APPROVED,
            "approved_week": used, "cap": cap,
            "text": f"OK — 이제 이 후보로 릴스를 만들 수 있어요 (이번 주 {used}/{cap})",
        })

    async def api_pick_skip(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """후보 표에서 '빼기' — 그 후보는 표·후보 목록에서 내려간다."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        if not cid:
            return _err(400, "bad_id", "후보 번호가 비어 있어요")
        cands = reel_finder.load_candidates(self.bot.db)
        cand = next((c for c in cands if c.get("id") == cid), None)
        if cand is None:
            return _err(404, "not_found", "후보를 찾을 수 없어요")
        if cand.get("status") == "preview":
            return _err(409, "in_preview", "이미 미리보기에 있어요 — 미리보기에서 버려 주세요")
        cand["pick_state"] = reel_pick.STATE_SKIPPED
        cand["status"] = "skipped"
        cand["note"] = "후보 표에서 뺌"
        reel_finder.save_candidates(self.bot.db, cands)
        return _jresp(200, {"ok": True, "candidate_id": cid, "pick_state": reel_pick.STATE_SKIPPED})

    async def api_candidate_fetch(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """후보의 영상 주소(유튜브 shorts·인스타 공개 릴스)를 쇼츠 서버로 보내 받아서 편집한다 → 미리보기 (주인 12/23).
        실패한 유튜브 후보는 다시 눌러 받을 수 있다. 인스타 받기 실패는 다시 받지 않는다(폰에서 저장해 직접 올리기)."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        cand = next((c for c in reel_finder.load_candidates(self.bot.db) if c.get("id") == cid), None)
        if cand is None:
            return _err(404, "not_found", "후보를 찾을 수 없어요")
        if not reel_finder.has_candidate_video(cand):
            return _err(400, "video_required", "영상이 없는 후보는 릴스로 만들 수 없어요")
        if cand.get("status") == "preview":
            return _err(409, "in_preview", "이미 미리보기에 있어요 — 발행하거나 버려 주세요")
        if not reel_pick.gate_ok(cand):  # 주인 12/25: 후보 표를 먼저 보여 주고 OK 한 것만 — 거절은 후보를 실패로 적지 않는다
            return _err(409, "pick_not_approved", reel_pick.GATE_NOTE)

        raw_src = str(cand.get("source_url") or cand.get("video_url") or "").strip()
        is_ig = is_ig_candidate(cand) or is_instagram_url(raw_src)
        if is_ig and (cand.get("manual_upload_needed") or cand.get("status") == "failed" or self._ig_fetch_blocked(raw_src, cid)):
            # 인스타는 막히면 다시 시도하지 않는다 (주인 12/23 결정 4 — 쿠키·계정·프록시·재시도 없음)
            return _jresp(409, {"ok": False, "status": "error", "code": "ig_no_retry", "text": IG_NO_RETRY_NOTE,
                                "manual_upload_needed": True, "candidate_id": cid})
        if is_ig and self._ig_stopped_today():  # 오늘 인스타가 한 번 막힘 — 이 후보는 실패로 적지 않는다 (요청이 나가지 않았음)
            return _jresp(409, {"ok": False, "status": "error", "code": "ig_day_stop", "text": IG_DAY_STOP_NOTE, "candidate_id": cid})
        if is_ig and _norm_source_url(raw_src) in self._ig_inflight:
            return _jresp(409, {"ok": False, "status": "error", "code": "ig_fetching", "text": IG_FETCHING_NOTE, "candidate_id": cid})
        try:
            video_url = check_video_url(raw_src)
        except ValueError as exc:
            self._mark_candidate_status(cid, "failed", str(exc))
            return _err(400, "bad_video_url", str(exc))

        # 미리보기 뒤 발행(코드 상수)이라 요청이 auto_publish 를 보내도 바로 올리지 않는다 (옛 화면이 남아 있어도 안전)
        publish_now = (not PREVIEW_BEFORE_PUBLISH) and bool(body.get("auto_publish", True))
        res = await self.make_and_autopublish(
            deal=cand.get("deal") or {},
            source_credit=str(cand.get("source_credit") or cand.get("channel_title") or ""),
            video_url=video_url,
            track="fetch",
            source_video_id=str(cand.get("video_id") or ""),
            candidate_id=cid,
            auto_publish=publish_now,
            comment_keyword=str(body.get("comment_keyword") or ""),
            keyword_hint=str(cand.get("keyword") or ""),
            checked_hint=str(cand.get("created_at") or ""),
            source_permission=reel_auto.source_permission(cand),
            source_rights=reel_auto.source_rights(cand),
            **self._cand_src(cand),
        )
        if not res.get("ok"):
            code = str(res.get("code") or "failed")
            msg = str(res.get("text") or "자동 받기 실패")
            if code in ("ig_day_stop", "ig_fetching"):  # 쇼츠 서버로 나가지 않은 거절 — 후보를 실패로 적지 않는다
                return _jresp(409, {"ok": False, "status": "error", "code": code, "text": msg, "candidate_id": cid})
            ig_dl = code == "ig_download_failed" or is_ig_download_failure(msg, code=code, video_url=video_url)
            # 인스타 후보는 실패 까닭이 무엇이든 한 번 실패하면 '폰에서 저장' (주인 12/23 — 시간 초과·502 도 다시 받지 않음)
            manual_flag = ig_dl or is_ig
            if ig_dl:
                msg = IG_FETCH_FAIL_NOTE
            elif is_ig and code != "ig_no_retry":
                msg = msg[:90] + IG_ANY_FAIL_TAIL
            if code != UNCONFIRMED:  # 발행은 나갔는데 번호만 못 받은 것 — 후보는 '올림'으로 이미 적혀 있다
                self._mark_candidate_status(cid, "failed", msg, manual_upload_needed=manual_flag)
            return _jresp(
                int(res.get("status_code") or 422),
                {
                    "ok": False,
                    "status": "error",
                    "code": "ig_download_failed" if ig_dl else code,
                    "text": msg,
                    "manual_upload_needed": manual_flag,
                    "candidate_id": cid,
                },
            )
        return _jresp(200, res)

    def _format_plan(self, doc: dict[str, Any], cands: list[dict[str, Any]]) -> dict[str, Any]:
        """오늘 형식 계획 (주인 12/24): 리스트에 쓸 후보가 3개 모이면 한 상품 1편 + 리스트 1편, 아니면 한 상품 2편."""
        plan = reel_copy.plan_list(cands)
        list_done = self._published_today(doc, fmt="list")
        list_waiting = any(r.get("reel_format") == "list" and r.get("status") in ("preview", "made") for r in doc.get("reels") or [])
        can_list = bool(plan["ready"]) and list_done == 0 and not list_waiting
        if list_done:
            text = "오늘 계획: 리스트 릴스는 올렸어요 — 남은 1편은 한 상품 릴스"
        elif list_waiting:
            text = "오늘 계획: 한 상품 릴스 1편 + 리스트 릴스 1편 (리스트는 미리보기에 있어요)"
        elif can_list:
            text = f"오늘 계획: 한 상품 릴스 1편 + 리스트 릴스 1편 ('{plan['title']}' — 영상 있는 후보 3개가 모였어요)"
        else:
            text = f"오늘 계획: 한 상품 릴스 2편 (리스트에 쓸 유튜브 후보가 {plan['available']}개 — 3개가 모이면 리스트 1편)"
        return {
            "list_ready": can_list,
            "candidate_ids": plan["candidate_ids"] if can_list else [],
            "title": plan["title"] if can_list else "",
            "keyword": plan["keyword"] if can_list else "",
            "available": plan["available"],
            "today": {"list": list_done, "single": self._published_today(doc) - list_done},
            "text": text,
        }

    async def api_list_make(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """리스트 릴스(유튜브 후보 3개) 만들기 시작 — 영상 3개를 사이 쉼을 두고 받아 몇 분 걸리므로 뒤에서 돌리고 바로 답한다.
        끝나면 미리보기에 뜬다 (발행은 주인이 눌러야). 진행은 state 의 list_job."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        if self._list_task is not None and not self._list_task.done():
            return _err(409, "list_busy", "리스트 릴스를 이미 만드는 중이에요 — 잠시 뒤 미리보기를 봐 주세요")
        doc = self._load()
        if any(r.get("reel_format") == "list" and r.get("status") in ("preview", "made") for r in doc.get("reels") or []):
            return _err(409, "in_preview", "리스트 릴스가 이미 미리보기에 있어요 — 발행하거나 버려 주세요")
        if self._published_today(doc, fmt="list") >= 1:
            return _err(429, "list_today", "오늘은 리스트 릴스를 이미 올렸어요 (리스트는 하루 1편)")
        all_cands = reel_finder.load_candidates(self.bot.db)
        plan = reel_copy.plan_list(all_cands)
        raw_ids = body.get("candidate_ids")
        ids = [str(x) for x in raw_ids][:8] if isinstance(raw_ids, list) and raw_ids else list(plan["candidate_ids"])
        cands = [c for cid in ids for c in all_cands if c.get("id") == cid]
        if any(not reel_pick.gate_ok(c) for c in cands):
            return _err(409, "pick_not_approved", "리스트 릴스도 " + reel_pick.GATE_NOTE)
        if len(ids) != reel_copy.LIST_ITEMS or len(cands) != reel_copy.LIST_ITEMS or len(set(ids)) != reel_copy.LIST_ITEMS:
            return _err(400, "list_need_three", f"리스트 릴스는 영상 있는 유튜브 후보가 딱 {reel_copy.LIST_ITEMS}개 있어야 해요 (지금 쓸 수 있는 후보 {plan['available']}개)")
        same_as_plan = ids == list(plan["candidate_ids"])
        title = str(body.get("title") or (plan["title"] if same_as_plan else ""))
        keyword = str(body.get("comment_keyword") or (plan["keyword"] if same_as_plan else ""))
        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        self._list_job = {"state": "running", "at": now_iso, "text": "리스트 릴스를 만드는 중이에요 — 영상 3개를 받아서 몇 분 걸려요"}

        async def _run() -> None:
            try:
                res = await self.make_list(cands, title=title, keyword=keyword)
            except Exception as exc:  # noqa: BLE001
                log.warning("dealreel: list make failed: %s", type(exc).__name__)
                res = {"ok": False, "text": f"리스트 릴스 만들기 오류({type(exc).__name__})"}
            done_iso = datetime.now(UTC).isoformat(timespec="seconds")
            if res.get("ok"):
                self._list_job = {"state": "done", "at": done_iso, "reel_id": str(res.get("reel_id") or ""),
                                  "text": "리스트 릴스가 미리보기에 떴어요 — 확인하고 '발행'을 눌러 주세요"}
            else:
                code = str(res.get("code") or "failed")
                head = "" if code == "shorts_timeout" else "리스트 릴스를 못 만들었어요: "   # 시간 초과는 '아직 만드는 중' 안내 그대로
                self._list_job = {"state": "failed", "at": done_iso, "code": code, "text": head + str(res.get("text") or "")[:200]}

        self._list_task = asyncio.create_task(_run())
        return _jresp(202, {"ok": True, "status": "running", "candidate_ids": ids, "text": self._list_job["text"]})

    async def api_candidate_retry(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """실패한 후보를 다시 '대기'로 돌린다 (실패 표시 지우기). 인스타 받기 실패는 그대로 — 폰에서 저장해 올리는 길만."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        cand = next((c for c in reel_finder.load_candidates(self.bot.db) if c.get("id") == cid), None)
        if cand is None:
            return _err(404, "not_found", "후보를 찾을 수 없어요")
        if cand.get("status") != "failed":
            return _err(409, "not_failed", "실패한 후보가 아니에요")
        if is_ig_candidate(cand):  # 인스타 후보의 실패 표시는 지울 수 없다 (까닭 무관)
            return _err(409, "ig_no_retry", IG_NO_RETRY_NOTE)
        self._mark_candidate_status(cid, "pending", "", manual_upload_needed=False)
        return _jresp(200, {"ok": True, "candidate_id": cid, "status": "pending"})

    async def api_candidate_upload(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """후보 카드에 영상(upload_id)을 바로 연결 → 편집 → 미리보기 (주인 12/23 — '발행'을 눌러야 7항목 검사 뒤 올라감)."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        cid = str(body.get("candidate_id") or "").strip()
        upload_id = str(body.get("upload_id") or "").strip()
        cand = next((c for c in reel_finder.load_candidates(self.bot.db) if c.get("id") == cid), None)
        if cand is None:
            return _err(404, "not_found", "후보를 찾을 수 없어요")
        if cand.get("status") == "preview":
            return _err(409, "in_preview", "이미 미리보기에 있어요 — 발행하거나 버려 주세요")
        if not reel_pick.gate_ok(cand):
            return _err(409, "pick_not_approved", reel_pick.GATE_NOTE)
        video_file = self._find_upload(upload_id)
        if video_file is None:
            return _err(400, "no_upload", "올린 영상 파일을 찾을 수 없어요")

        res = await self.make_and_autopublish(
            deal=cand.get("deal") or {},
            source_credit=str(cand.get("source_credit") or cand.get("channel_title") or ""),
            video_file=video_file,
            track="share",
            source_video_id=str(cand.get("video_id") or ""),
            candidate_id=cid,
            comment_keyword=str(body.get("comment_keyword") or ""),
            keyword_hint=str(cand.get("keyword") or ""),
            checked_hint=str(cand.get("created_at") or ""),
            source_permission=reel_auto.source_permission(cand),
            source_rights=reel_auto.source_rights(cand),
            **self._cand_src(cand),
        )
        if not res.get("ok"):
            if str(res.get("code") or "") != UNCONFIRMED:
                self._mark_candidate_status(
                    cid, "failed", str(res.get("text") or "자동 발행 실패"),
                    manual_upload_needed=bool(cand.get("manual_upload_needed")),  # 인스타 '폰에서 저장' 표시는 그대로
                )
            return _err(int(res.get("status_code") or 422), str(res.get("code") or "failed"), str(res.get("text") or "자동 발행 실패"))
        return _jresp(200, res)

    async def api_auto_run(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        res = await self.run_auto_legal()
        return _jresp(200, res)

    async def share_receive(self, query: dict[str, str], headers: dict[str, str], path: Path) -> Any:
        """POST /dashboard/share — PWA Web Share Target(영상 파일 수신 → 후보 자동 연결→자동 편집·검사·발행)."""
        try:
            # POST /dashboard/share 는 반드시 로그인 세션 확인(비인증 업로드/발행 차단)
            sess_tok = self.api.dash.sessions.first_valid(cookie_values(headers, SESSION_COOKIE))
            if sess_tok is None and self.api.dash.check_auth(headers) is not True:
                return 302, "/dashboard/login?next=/dashboard/%23/deal", None, {"Cache-Control": "no-store"}

            ctype = headers.get("content-type") or ""
            tmp_vid = self.uploads_dir / f"share_{secrets.token_hex(6)}.mp4"
            fields, video_file, orig_name = parse_multipart_share(path, ctype, tmp_vid)

            # 영상 파일이 없는 텍스트/URL 공유라면 기존 xstudio.share_target 으로 자연스럽게 넘김
            if video_file is None:
                from dealbot.dashboard import xstudio

                return 302, xstudio.share_target(fields), None, {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}

            if not _looks_like_video_file(video_file):
                video_file.unlink(missing_ok=True)
                self._note_share("공유된 파일이 mp4·mov 영상이 아니에요")
                return 303, "/dashboard/#/deal", None, {"Cache-Control": "no-store"}

            # 1) 후보 자동 연결
            cand = reel_finder.match_shared_to_candidate(
                self.bot.db,
                candidate_id=fields.get("candidate_id", ""),
                title=fields.get("title", ""),
                text=fields.get("text", ""),
                url=fields.get("url", ""),
            )
            if cand is None:
                video_file.unlink(missing_ok=True)
                self._note_share("연결할 대기 후보가 없어요 — 먼저 '후보 새로 찾기'를 눌러 주세요")
                return 303, "/dashboard/#/deal", None, {"Cache-Control": "no-store"}
            if not reel_pick.gate_ok(cand):
                video_file.unlink(missing_ok=True)
                self._note_share("공유 영상을 안 만들었어요 — " + reel_pick.GATE_NOTE)
                return 303, "/dashboard/#/deal", None, {"Cache-Control": "no-store"}

            # 2) 쇼츠 서버 재편집 → 7항목 자동 검사 → 바로 발행 + 댓글→DM
            res = await self.make_and_autopublish(
                deal=cand.get("deal") or {},
                source_credit=str(cand.get("source_credit") or cand.get("channel_title") or ""),
                video_file=video_file,
                track="share",
                source_video_id=str(cand.get("video_id") or ""),
                candidate_id=str(cand.get("id") or ""),
                **self._cand_src(cand),
            )
            video_file.unlink(missing_ok=True)
            if res.get("preview"):
                self._note_share(f"공유 영상({orig_name or 'clip'}) → 편집 끝! 미리보기에서 확인하고 '발행'을 눌러 주세요")
            elif res.get("published"):
                self._note_share(f"공유 영상({orig_name or 'clip'}) → 자동 편집·검사 통과 → 바로 발행 + DM 켰어요!")
            else:
                if str(res.get("code") or "") != UNCONFIRMED:  # 발행은 나갔는데 번호만 못 받은 것은 실패가 아님
                    self._mark_candidate_status(str(cand.get("id") or ""), "failed", str(res.get("text") or "자동 발행 실패"))
                self._note_share(f"공유 영상 자동 발행 중단: {res.get('text') or '검사 실패'}")
            return 303, "/dashboard/#/deal", None, {"Cache-Control": "no-store"}
        finally:
            if path.exists():
                path.unlink(missing_ok=True)

    def _note_share(self, text: str) -> None:
        try:
            self.bot.db.kv_set(KV_SHARE_NOTICE, json.dumps({"text": text[:200], "at": datetime.now(UTC).isoformat(timespec="seconds")}, ensure_ascii=False))
        except Exception:  # noqa: BLE001
            pass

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

        raw_hl = body.get("highlights")
        if isinstance(raw_hl, str):
            highlights = [ln.strip() for ln in raw_hl.splitlines() if ln.strip()][:3]
        elif isinstance(raw_hl, list):
            highlights = [str(x).strip() for x in raw_hl if str(x or "").strip()][:3]
        else:
            highlights = []

        rec, err_t = await self._render_record(
            deal=deal,
            source_credit=str(body.get("source_credit") or ""),
            video_file=video_file,
            video_url=video_url,
            highlights=highlights,
            track="manual",
            source_video_id=str(body.get("source_video_id") or ""),
            candidate_id=str(body.get("candidate_id") or "").strip(),
            comment_keyword=str(body.get("comment_keyword") or ""),
        )
        if err_t is not None or rec is None:
            st, code, msg = err_t or (500, "failed", "릴스 생성 실패")
            return _err(st, code, msg)

        self.api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="dealreel.make",
            target=rec["id"],
            args={"deal_id": rec["deal"]["deal_id"], "video_mode": rec["video_mode"], "credit": rec["source_credit"]},
            code="done",
            action_id=None,
        )

        # 주인 12/23: 미리보기 뒤 발행(코드 상수 — 설정으로 못 끔)이라 auto_publish 를 보내도 바로 올리지 않고 미리보기에 둔다
        if PREVIEW_BEFORE_PUBLISH:
            held = self._hold_preview(rec["id"]) or rec
            if rec.get("candidate_id"):
                self._mark_candidate_status(str(rec["candidate_id"]), "preview", PREVIEW_NOTE, manual_upload_needed=False)
            return _jresp(200, {"ok": True, "reel": self._reel_view(held), "published": False, "preview": True})

        # (PREVIEW_BEFORE_PUBLISH 상수를 코드에서 내린 경우만 — 지금은 닿지 않는 길) auto_publish=True 이면 바로 자동 검사 → 발행 + DM
        if bool(body.get("auto_publish")):
            pub_rec, pub_err = await self._publish_record(rec["id"])
            if pub_err is not None or pub_rec is None:
                st, code, msg = pub_err or (422, "qc_failed", "자동 발행 실패")
                return _err(st, code, msg)
            return _jresp(200, {"ok": True, "reel": pub_rec, "published": True, "media_id": pub_rec["media_id"], "dm_enabled": bool(pub_rec.get("dm_enabled"))})

        return _jresp(200, {"ok": True, "reel": self._reel_view(rec), "published": False})

    async def publish(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]

        reel_id = str(body.get("reel_id") or "").strip()
        if not REEL_ID_RE.fullmatch(reel_id):
            return _err(400, "bad_id", "올릴 릴스를 찾지 못했어요")

        target, err_t = await self._publish_record(reel_id, caption_override=str(body.get("caption") or ""))
        if err_t is not None or target is None:
            st, code, msg = err_t or (500, "publish_failed", "릴스 발행 실패")
            return _err(st, code, msg)

        self.api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="dealreel.publish",
            target=reel_id,
            args={"media_id": target["media_id"], "dm_enabled": bool(target.get("dm_enabled"))},
            code="done",
            action_id=None,
        )
        return _jresp(200, {"ok": True, "reel": target, "media_id": target["media_id"], "dm_enabled": bool(target.get("dm_enabled"))})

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

        old_st = str(target.get("status") or "")
        if new_st == "made" and (old_st in ("reported", "deleted", *PUBLISHED_STATES) or target.get("published_at")):
            return _err(400, "bad_args", "올렸거나 신고·삭제한 릴스는 되돌릴 수 없어요")

        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        target["status"] = new_st
        target["status_at"] = now_iso
        if reason:
            target["report_reason"] = reason

        blocked_credit = ""
        takedown: dict[str, Any] | None = None
        others: list[dict[str, Any]] = []
        dropped_previews: list[str] = []
        if new_st in ("reported", "deleted"):
            # 순서 (주인 12/23 2차 검수): ① 상태 저장 ② 댓글→DM 끔 ③ 출처 영구 제외 ④ 같은 출처 후보·미리보기 버림 —
            # 여기까지는 우리 쪽 일이라 인스타 지우기가 실패해도(또는 중간에 오류가 나도) 반드시 끝난 뒤에 ⑤ 인스타 지우기를 한다.
            self._save(doc)
            if target.get("media_id"):
                try:
                    ig_dm.disable_dm_post(self.bot.db, str(target["media_id"]))
                except Exception as exc:  # noqa: BLE001
                    log.warning("dealreel: DM 끄기 실패 (%s): %s", reel_id, type(exc).__name__)
            target["dm_enabled"] = False
            credit = normalize_credit(str(target.get("source_credit") or ""))
            ch_id = str(target.get("source_channel_id") or "")
            src_url = str(target.get("source_url") or "")
            try:
                cands = reel_finder.load_candidates(self.bot.db)
            except Exception:  # noqa: BLE001
                cands = []
            if (not ch_id or not src_url) and target.get("candidate_id"):
                # 12/23 전에 만든 기록에는 채널 ID·주소가 없다 → 그 후보에서 채움
                cand0 = next((c for c in cands if c.get("id") == target.get("candidate_id")), None)
                if cand0 is not None:
                    ch_id = ch_id or str(cand0.get("channel_id") or "")
                    src_url = src_url or str(cand0.get("source_url") or "")
            keys = source_keys(credit, channel_id=ch_id, source_url=src_url)
            if keys:
                entry = {
                    "credit": credit,
                    "key": keys[0],
                    "keys": keys,
                    "channel_id": ch_id,
                    "source_url": src_url[:300],
                    "reel_id": reel_id,
                    "reason": reason or ("신고됨" if new_st == "reported" else "삭제됨"),
                    "at": now_iso,
                }
                rep_map = doc.setdefault("reported_sources", {})
                for k in keys:  # 이름·채널 ID·주소 어느 것으로 다시 와도 걸리게 (영구 — 지우는 길 없음)
                    rep_map[k] = entry
                blocked_credit = credit or keys[0]
                self._save(doc)  # 제외 목록을 먼저 굳힌다 (store.json + kv 사본)

                this_map = {k: entry for k in keys}  # 이번에 신고된 출처만 (옛 신고 출처와 섞지 않음)
                # 리스트 릴스는 어느 영상이 신고됐는지 알 수 없다 → 그 릴스에 쓴 출처 3개를 모두 영구 제외 (주인 12/15 '신고 오면 그 출처 영구 제외'를 넓게)
                for part in self._parts(target)[1:]:
                    c2 = normalize_credit(str(part.get("source_credit") or ""))
                    keys2 = source_keys(c2, channel_id=str(part.get("source_channel_id") or ""), source_url=str(part.get("source_url") or ""))
                    if not keys2:
                        continue
                    e2 = {**entry, "credit": c2, "key": keys2[0], "keys": keys2, "channel_id": str(part.get("source_channel_id") or ""),
                          "source_url": str(part.get("source_url") or "")[:300]}
                    for k in keys2:
                        rep_map[k] = e2
                        this_map[k] = e2
                    blocked_credit = f"{blocked_credit} · {c2 or keys2[0]}"
                self._save(doc)

                def _same_source(r: dict[str, Any]) -> bool:
                    return any(reported_hit(
                        this_map,
                        credit=str(pt.get("source_credit") or ""),
                        channel_id=str(pt.get("source_channel_id") or r.get("channel_id") or ""),
                        source_url=str(pt.get("source_url") or ""),
                    ) is not None for pt in self._parts(r))

                # 같은 출처의 미리보기 대기 릴스는 버린다 (올리지 않음)
                keep: list[dict[str, Any]] = []
                for r in doc.get("reels") or []:
                    if r.get("id") != reel_id and r.get("status") in ("preview", "made") and _same_source(r):
                        dropped_previews.append(str(r.get("id") or ""))
                        continue
                    keep.append(r)
                doc["reels"] = keep
                for rid0 in dropped_previews:
                    self._drop_preview_file(rid0)
                # 같은 출처로 이미 올린 다른 릴스 — 자동으로 지우지 않고 알림에 적어 주인이 본다
                others = [
                    {"reel_id": str(r.get("id") or ""), "title": str((r.get("deal") or {}).get("title") or "")[:40],
                     "media_id": real_media_id(r.get("media_id")), "published_at": str(r.get("published_at") or "")}
                    for r in doc.get("reels") or []
                    if r.get("id") != reel_id and r.get("status") in PUBLISHED_STATES and _same_source(r)
                ]
                # 같은 출처의 남은 후보도 바로 내림 (미리보기에 걸려 있던 후보 포함)
                changed = False
                for c in cands:
                    if c.get("status") in ("pending", "waiting", "failed", "preview") and reported_hit(
                        rep_map,
                        credit=str(c.get("source_credit") or ""),
                        channel_id=str(c.get("channel_id") or ""),
                        source_url=str(c.get("source_url") or ""),
                    ):
                        c["status"] = "skipped"
                        c["note"] = "신고된 출처 — 다시 쓰지 않아요"
                        changed = True
                if changed:
                    try:
                        reel_finder.save_candidates(self.bot.db, cands)
                    except Exception as exc:  # noqa: BLE001
                        log.warning("dealreel: 신고 출처 후보 내리기 실패: %s", type(exc).__name__)
            self._drop_preview_file(reel_id)
            self._save(doc)
            # ⑤ 인스타에 올라간 릴스면 인스타에서도 지운다 (주인 12/23 결정 3) — 번호를 모르면(확인 안 된 발행) 지우기 없이 큰 알림
            if target.get("published_at") and (target.get("takedown") or {}).get("state") not in (TAKEDOWN_API_DONE, TAKEDOWN_MANUAL_DONE):
                try:
                    takedown = await self._takedown_instagram(target, reason=reason, others=others)
                except Exception as exc:  # noqa: BLE001
                    log.warning("dealreel: takedown failed (%s): %s", reel_id, exc)
                    takedown = {"state": TAKEDOWN_MANUAL, "at": now_iso, "permalink": "https://www.instagram.com/", "error": type(exc).__name__}
                target["takedown"] = takedown

        self._save(doc)
        self.api.audit(
            session8=caller.session,
            client8=caller.client8,
            action="dealreel.status",
            target=reel_id,
            args={"status": new_st, "blocked_credit": blocked_credit, "takedown": (takedown or {}).get("state", "")},
            code="done",
            action_id=None,
        )
        return _jresp(200, {
            "ok": True,
            "reel": target,
            "blocked_credit": blocked_credit,
            "takedown": takedown,
            "same_source_published": others,
            "discarded_previews": dropped_previews,
            "reported_sources": self._reported_list(doc.get("reported_sources") or {}),
        })

    async def _takedown_instagram(self, reel: dict[str, Any], *, reason: str = "", others: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """신고된 릴스를 인스타에서 지운다. API 로 한 번 시도하고(다시 시도 없음), 안 되면 주인에게 큰 알림 + 게시물 바로 가기.
        Meta 문서: 게시물 삭제(DELETE /<IG_MEDIA_ID>)는 페이스북 로그인 방식만 지원 — 우리 토큰(인스타 로그인)으로는 지금 안 된다."""
        mid = str(reel.get("media_id") or "")
        rid = str(reel.get("id") or "")
        now_iso = datetime.now(UTC).isoformat(timespec="seconds")
        ig = getattr(self.bot, "instagram", None)
        err = ""
        mid = real_media_id(mid)
        fake_id = not mid.isdigit()  # 인스타가 준 진짜 번호가 없음 (확인 안 된 발행 · 옛 기록의 지어낸 번호) — 지우기 호출 자체를 안 함
        others = list(others or [])
        others_txt = ""
        if others:
            others_txt = f"\n같은 출처로 올린 다른 릴스 {len(others)}편도 확인해 주세요: " + " · ".join(o.get("title") or o.get("reel_id") or "" for o in others[:5])
        if fake_id:
            err = "인스타 게시물 번호를 몰라요"
        elif not self._opt("takedown_api_delete"):
            err = "API 지우기 꺼짐"
        else:
            try:
                if self.ig_delete_fn is not None:
                    res = self.ig_delete_fn(mid)
                    if asyncio.iscoroutine(res):
                        res = await res
                elif ig is not None and hasattr(ig, "delete_media"):
                    res = await ig.delete_media(mid)
                else:
                    res = {"ok": False, "error": "인스타 연동 없음"}
                ok = bool(res.get("ok") if isinstance(res, dict) else getattr(res, "ok", False))
                if ok:
                    try:
                        self.bot.db.log_event("WARNING", "dealreel", f"신고 릴스 인스타에서 지움 ({rid})")
                    except Exception:  # noqa: BLE001
                        pass
                    if others:  # 지우기는 됐지만 같은 출처의 다른 릴스가 남아 있음 — 주인이 보게 알림
                        await self._owner_alert(
                            "reel_takedown",
                            f"🚨 신고된 릴스는 인스타에서 지웠어요: {str((reel.get('deal') or {}).get('title') or rid)[:40]}{others_txt}",
                            key=f"reel_takedown:{rid}", short="신고 출처의 다른 릴스 확인",
                        )
                    return {"state": TAKEDOWN_API_DONE, "at": now_iso, "permalink": "", "error": ""}
                err = str((res.get("error") if isinstance(res, dict) else getattr(res, "error", "")) or "지우기 실패")
            except Exception as exc:  # noqa: BLE001
                err = f"{type(exc).__name__}: {exc}"

        # API 로 못 지움 → 게시물 주소를 찾아 주인이 한 번 눌러 지우게
        link = str(reel.get("permalink") or "")
        if not link and not fake_id and ig is not None and hasattr(ig, "media_permalink"):
            try:
                link = str(await ig.media_permalink(mid) or "")
            except Exception:  # noqa: BLE001
                link = ""
        if not link.startswith("https://www.instagram.com/"):
            uname = str(getattr(ig, "username", "") or "").strip().lstrip("@") if ig is not None else ""
            link = f"https://www.instagram.com/{uname}/reels/" if re.fullmatch(r"[A-Za-z0-9._]{1,30}", uname) else "https://www.instagram.com/"
        title = str((reel.get("deal") or {}).get("title") or rid)[:40]
        text = (
            f"🚨 신고된 릴스를 인스타에서 직접 지워 주세요: {title}\n"
            f"{link}\n"
            f"인스타 API 로는 못 지웠어요 (지금 연결 방식은 삭제를 지원하지 않아요). 위 주소를 눌러 앱에서 지워 주세요."
            + (f"\n사유: {reason}" if reason else "")
            + others_txt
        )
        await self._owner_alert("reel_takedown", text, key=f"reel_takedown:{rid}", short="신고 릴스 인스타에서 지우기", link=link)
        try:
            self.bot.db.log_event("ERROR", "dealreel", f"신고 릴스 — 인스타에서 직접 지워야 함 ({rid})")
        except Exception:  # noqa: BLE001
            pass
        return {"state": TAKEDOWN_MANUAL, "at": now_iso, "permalink": link, "error": err[:160]}

    async def api_takedown_done(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """주인이 인스타 앱에서 직접 지운 뒤 누름 → 알림 내리기."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        reel_id = str(body.get("reel_id") or "").strip()
        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None) if REEL_ID_RE.fullmatch(reel_id) else None
        if target is None:
            return _err(404, "not_found", "릴스 기록을 찾지 못했어요")
        td = dict(target.get("takedown") or {})
        if td.get("state") != TAKEDOWN_MANUAL:
            return _err(409, "no_takedown", "직접 지울 것으로 표시된 릴스가 아니에요")
        td["state"] = TAKEDOWN_MANUAL_DONE
        td["done_at"] = datetime.now(UTC).isoformat(timespec="seconds")
        target["takedown"] = td
        self._save(doc)
        notifier = getattr(self.bot, "notifier", None)
        if notifier is not None and hasattr(notifier, "resolve"):
            try:
                notifier.resolve(f"reel_takedown:{reel_id}")
            except Exception:  # noqa: BLE001
                pass
        self.api.audit(session8=caller.session, client8=caller.client8, action="dealreel.takedown_done", target=reel_id,
                       args={}, code="done", action_id=None)
        return _jresp(200, {"ok": True, "reel_id": reel_id})

    async def api_discard(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """미리보기 버리기 — 올리지 않고 기록을 지운다. 후보는 다시 대기로 돌아가 다시 받을 수 있다."""
        g = self.api.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        reel_id = str(body.get("reel_id") or "").strip()
        if not REEL_ID_RE.fullmatch(reel_id):
            return _err(400, "bad_id", "버릴 릴스를 찾지 못했어요")
        doc = self._load()
        target = next((r for r in doc.get("reels") or [] if r.get("id") == reel_id), None)
        if target is None:
            return _err(404, "not_found", "릴스 기록을 찾지 못했어요")
        if target.get("status") not in ("preview", "made"):
            return _err(409, "not_preview", "미리보기에 있는 릴스만 버릴 수 있어요")
        doc["reels"] = [r for r in doc.get("reels") or [] if r.get("id") != reel_id]
        self._save(doc)
        self._drop_preview_file(reel_id)
        cid = str(target.get("candidate_id") or "")
        # 인스타 '폰에서 저장' 표시는 _mark_candidate_status 가 지우지 않는다 (버려도 서버로 다시 받지 않음) · 리스트 릴스는 후보 3개 모두
        self._mark_parts(target, "pending", "미리보기를 버렸어요 — 다시 받을 수 있어요", manual_upload_needed=False)
        self.api.audit(session8=caller.session, client8=caller.client8, action="dealreel.discard", target=reel_id,
                       args={"candidate_id": cid}, code="done", action_id=None)
        return _jresp(200, {"ok": True, "reel_id": reel_id, "candidate_id": cid})

    def _prune_previews(self) -> None:
        if not self.previews_dir.is_dir():
            return
        files = sorted(self.previews_dir.glob("rl_*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[MAX_PREVIEW_CACHE:]:
            try:
                old.unlink(missing_ok=True)
            except OSError:
                pass

    async def preview(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        """미리보기 영상 — 쇼츠 서버가 만든 mp4 를 같은 출처로 중계 (대시보드 CSP media-src 'self' · 아이폰은 Range 조각으로만 받음).
        우리 쇼츠 서버 주소의 영상만 받는다 (다른 주소 중계 안 함). 로그인은 /dashboard 앞부분 확인(guard_prefix)이 맡는다."""
        rid = str((query or {}).get("id") or "").strip()
        if not REEL_ID_RE.fullmatch(rid):
            return _err(400, "bad_id", "릴스 번호가 올바르지 않아요")
        target = next((r for r in self._load().get("reels") or [] if r.get("id") == rid), None)
        if target is None:
            return _err(404, "not_found", "릴스 기록을 찾지 못했어요")
        path = self.previews_dir / f"{rid}.mp4"
        if not path.is_file() or path.stat().st_size <= 0:
            mp4_url = str(target.get("mp4_url") or "").strip()
            base = _shorts_base_url()
            if not mp4_url.startswith(("http://", "https://")) or not base or not mp4_url.startswith(base.rstrip("/") + "/"):
                return _err(404, "no_mp4", "미리보기 영상 주소가 없어요")
            data: bytes | None = None
            try:
                if self.media_fetch_fn is not None:
                    got = self.media_fetch_fn(mp4_url)
                    if asyncio.iscoroutine(got):
                        got = await got
                    data = bytes(got) if got else None
                else:
                    async with httpx.AsyncClient(timeout=60.0, follow_redirects=False) as client:
                        r = await client.get(mp4_url, headers={"Accept": "video/mp4"})
                        if r.status_code == 200 and 0 < len(r.content) <= MAX_PREVIEW_BYTES:
                            data = bytes(r.content)
            except Exception as exc:  # noqa: BLE001
                log.warning("dealreel: preview fetch failed (%s): %s", rid, type(exc).__name__)
            if not data or len(data) > MAX_PREVIEW_BYTES:
                return _err(502, "preview_failed", "미리보기 영상을 받지 못했어요 — 잠시 뒤 다시 눌러 주세요")
            try:
                self.previews_dir.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".mp4.tmp")
                tmp.write_bytes(data)
                tmp.replace(path)
                self._prune_previews()
            except OSError:
                return _err(500, "preview_failed", "미리보기 영상을 저장하지 못했어요")

        size = path.stat().st_size
        head = {"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes"}
        rng = _byte_range(headers.get("range"), size)
        if rng == "bad":
            return 416, b"", "text/plain; charset=utf-8", {**head, "Content-Range": f"bytes */{size}"}

        def read(start: int, n: int) -> bytes:
            with path.open("rb") as f:
                f.seek(start)
                return f.read(n)

        if rng is None:
            return 200, await asyncio.to_thread(read, 0, size), "video/mp4", head
        start, end = rng  # type: ignore[misc]
        return 206, await asyncio.to_thread(read, start, end - start + 1), "video/mp4", {**head, "Content-Range": f"bytes {start}-{end}/{size}"}


def register(
    web: Any,
    api: Any,
    *,
    shorts_call_fn: Callable[[str, str, dict[str, Any], Path | None], dict[str, Any]] | None = None,
    publish_fn: Callable[[str, str], Any] | None = None,
) -> DealReelDesk:
    """대시보드 API 에 딜 탭 '릴스 후보 · 만들기 · 자동 발행' 경로 + PWA Web Share Target 등록."""
    desk = DealReelDesk(api, shorts_call_fn=shorts_call_fn, publish_fn=publish_fn)
    web.route(f"{API_PREFIX}/state", desk.state)
    web.route(f"{API_PREFIX}/thumb", desk.thumb)
    web.route(f"{API_PREFIX}/preview", desk.preview, with_headers=True)
    web.route_stream(
        f"{API_PREFIX}/upload",
        desk.upload,
        max_body=lambda _h: MAX_VIDEO_BYTES,
        tmp_path=desk.tmp_upload_path,
    )
    web.route_stream(
        SHARE_PATH,
        desk.share_receive,
        max_body=lambda _h: MAX_VIDEO_BYTES + 1024 * 1024,
        tmp_path=desk.tmp_upload_path,
    )
    web.route_json(f"{API_PREFIX}/find", desk.api_find, max_body=8 * 1024)
    web.route_json(f"{API_PREFIX}/candidate_open", desk.api_candidate_open, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/candidate_skip", desk.api_candidate_skip, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/candidate_fetch", desk.api_candidate_fetch, max_body=8 * 1024)
    web.route_json(f"{API_PREFIX}/candidate_upload", desk.api_candidate_upload, max_body=16 * 1024)
    web.route_json(f"{API_PREFIX}/auto_run", desk.api_auto_run, max_body=8 * 1024)
    web.route_json(f"{API_PREFIX}/make", desk.make, max_body=64 * 1024)
    web.route_json(f"{API_PREFIX}/publish", desk.publish, max_body=32 * 1024)
    web.route_json(f"{API_PREFIX}/status", desk.set_status, max_body=16 * 1024)
    web.route_json(f"{API_PREFIX}/candidate_retry", desk.api_candidate_retry, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/discard", desk.api_discard, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/takedown_done", desk.api_takedown_done, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/list_make", desk.api_list_make, max_body=8 * 1024)
    web.route_json(f"{API_PREFIX}/pick_approve", desk.api_pick_approve, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/pick_skip", desk.api_pick_skip, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/plan_request", desk.api_plan_request, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/plan_rewrite", desk.api_plan_rewrite, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/auto_switch", desk.api_auto_switch, max_body=4 * 1024)
    web.route_json(f"{API_PREFIX}/strike", desk.api_strike, max_body=4 * 1024)
    return desk
