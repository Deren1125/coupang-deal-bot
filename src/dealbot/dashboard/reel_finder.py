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
import json
import logging
import math
import os
import re
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx

from dealbot.publisher import ig_dm

log = logging.getLogger(__name__)

KV_CANDIDATES = "dealreel:candidates"
KV_LAST_OPENED = "dealreel:last_opened_candidate"
KV_FINGERPRINTS = "dealreel:published_fingerprints"
KV_OFFICIAL_VIDEOS = "dealreel:official_videos"
KV_LAST_FIND_DAY = "dealreel:last_find_day"
KV_LAST_AUTO_AT = "dealreel:last_auto_at"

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

# 해외 바이럴 영문 제목 → 한국 쇼핑몰 검색어 핵심 키워드 매핑
EN_TO_KO_HINTS: dict[str, str] = {
    "mini printer": "미니 포토 프린터",
    "thermal printer": "감열 라벨 프린터",
    "label maker": "라벨프린터",
    "spin scrubber": "전동 청소솔",
    "electric scrubber": "전동 청소솔",
    "spice rack": "자석 양념통 선반",
    "magnetic": "자석 거치대",
    "vegetable chopper": "야채 다지기",
    "chopper": "만능 야채 다지기",
    "oil sprayer": "오일 스프레이어",
    "vacuum sealer": "진공 포장기",
    "lint remover": "보풀 제거기",
    "fabric shaver": "보풀 제거기",
    "portable blender": "무선 텀블러 믹서기",
    "mini vacuum": "무선 핸디 청소기",
    "cordless vacuum": "무선 핸디 청소기",
    "desk organizer": "데스크 정리함",
    "cable organizer": "선정리 홀더",
    "power bank": "초고속 보조배터리",
    "magsafe": "맥세이프 보조배터리",
    "night light": "무선 센서등",
    "motion sensor light": "무선 센서등",
    "sink caddy": "싱크대 수세미 거치대",
    "ice cube": "실리콘 얼음틀",
    "tumbler": "보냉 텀블러",
    "humidifier": "미니 가습기",
    "garment steamer": "핸디 스팀다리미",
    "steamer": "핸디 스팀다리미",
    "neck fan": "무선 넥밴드 선풍기",
    "mini fan": "휴대용 무선 선풍기",
    "drawer organizer": "서랍 정리함",
    "shoe rack": "신발 정리대",
    "soap dispenser": "자동 손세정기 디스펜서",
    "smart plug": "스마트 플러그",
    "kitchen": "주방 꿀템 정리",
    "gadget": "생활 아이디어 용품",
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


def extract_product_keyword(title: str, description: str = "") -> str:
    """영상 제목/설명에서 쿠팡·토스·링크프라이스 상품 검색용 핵심 키워드를 뽑는다."""
    raw = f"{title or ''} {description[:120] if description else ''}".strip()
    low = raw.lower()
    for en_key, ko_val in EN_TO_KO_HINTS.items():
        if en_key in low:
            return ko_val

    cleaned = _NOISE_WORDS_RE.sub(" ", str(title or ""))
    cleaned = re.sub(r"[|\[\]()🔥😱💥✨👉💬?!@#]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # 한국어가 있으면 한국어 핵심 어절 2~4개 우선
    ko_tokens = re.findall(r"[가-힣0-9]{2,15}", cleaned)
    if ko_tokens:
        return " ".join(ko_tokens[:4])
    en_tokens = [w for w in re.findall(r"[A-Za-z0-9]{3,18}", cleaned) if w.lower() not in ("the", "and", "for", "with", "this", "that", "from", "best", "top")]
    return " ".join(en_tokens[:4])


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


async def match_product_and_referral(
    bot: Any,
    keyword: str,
    *,
    topic_kind: str = "useful",
) -> dict[str, Any] | None:
    """키워드로 쿠팡(파트너스 API)·토스·링크프라이스 상품을 찾고 주인 레퍼럴 링크를 붙인다.

    네이버는 제외하며, 주인 레퍼럴 링크를 만들지 못하면 None 을 반환해 후보에서 뺀다.
    """
    kw = re.sub(r"\s+", " ", str(keyword or "")).strip()
    if not kw:
        return None

    # A) 쿠팡 파트너스 공식 검색 + 딥링크 (가장 우선)
    coupang = getattr(bot, "coupang", None)
    if coupang is not None and hasattr(coupang, "search"):
        try:
            products = await coupang.search(kw, limit=5)
        except Exception as exc:  # noqa: BLE001
            log.debug("reel_finder: coupang search skipped (%s): %s", kw, exc)
            products = []
        for p in products or []:
            if not getattr(p, "price", 0) or int(p.price) <= 0:
                continue
            ref_url = str(getattr(p, "affiliate_url", "") or "").strip()
            ok_ref, _ = ig_dm.check_owner_referral(ref_url, shop="coupang", mall="쿠팡")
            if not ok_ref and hasattr(coupang, "deeplink") and getattr(p, "url", ""):
                try:
                    dl = await coupang.deeplink([p.url])
                    if dl and getattr(dl[0], "shorten_url", ""):
                        ref_url = str(dl[0].shorten_url).strip()
                        ok_ref, _ = ig_dm.check_owner_referral(ref_url, shop="coupang", mall="쿠팡")
                except Exception:  # noqa: BLE001
                    ok_ref = False
            if ok_ref:
                price = int(p.price)
                reg = int(getattr(p, "original_price", 0) or price)
                if reg < price:
                    reg = price
                pct = int(round((1.0 - price / float(reg)) * 100.0)) if reg > price else 0
                return {
                    "deal_id": f"cp_{re.sub(r'[^0-9A-Za-z_-]+', '', str(getattr(p, 'product_id', '') or ''))[:28] or secrets.token_hex(4)}",
                    "title": " ".join(str(p.name or kw).split())[:90],
                    "price": price,
                    "regular_price": reg,
                    "lowest_price": price,
                    "discount_pct": max(0, min(95, pct)),
                    "mall": "쿠팡",
                    "shop": "coupang",
                    "topic_kind": topic_kind,
                    "disclosure": _disclosure_for_shop("coupang", "쿠팡"),
                    "image_url": str(getattr(p, "image_url", "") or ""),
                    "link_id": str(getattr(p, "product_id", "") or "")[:40],
                    "link_url": ref_url,
                    "referral_provider": "coupang",
                }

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
        title_low = str(d.get("title") or "").lower()
        hits = sum(1 for t in tokens if t in title_low)
        if tokens and hits == 0:
            continue
        link_url = str(d.get("link_url") or "").strip()
        ok_ref, prov = ig_dm.check_owner_referral(link_url, shop=shop, mall=mall)
        if not ok_ref and lp_provider is not None and reg_shops is not None:
            s_obj = reg_shops.get(shop)
            if s_obj is not None and s_obj.provider == "linkprice" and link_url.startswith("https://"):
                try:
                    converted = await lp_provider.convert(link_url)
                    ok_ref, prov = ig_dm.check_owner_referral(converted, shop=shop, mall=mall)
                    if ok_ref:
                        link_url = converted
                except Exception:  # noqa: BLE001
                    ok_ref = False
        if not ok_ref:
            continue
        matched = {**d, "link_url": link_url, "referral_provider": prov, "topic_kind": topic_kind}
        if best is None or hits > best[0]:
            best = (hits, matched)

    return best[1] if best is not None else None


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


async def refresh_candidates(
    bot: Any,
    *,
    youtube_fetch_fn: Callable[..., Any] | None = None,
    match_fn: Callable[..., Any] | None = None,
    reported_sources: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """유튜브 공식 API 후보 탐색 → 쿠팡/토스/링크프라이스 상품·레퍼럴 연결 → 레퍼럴 없는 후보는 제외."""
    from dealbot.dashboard.dealreel import credit_key

    fetcher = youtube_fetch_fn or fetch_youtube_viral_shorts
    matcher = match_fn or match_product_and_referral
    raw_videos = await fetcher()

    existing = load_candidates(bot.db)
    seen_vids = {str(c.get("video_id") or "") for c in existing}
    published_fps = _load_fingerprints(bot.db)
    rep = reported_sources or {}

    added: list[dict[str, Any]] = []
    dropped_no_ref = 0
    dropped_reported = 0
    now_iso = datetime.now(UTC).isoformat(timespec="seconds")

    for v in raw_videos or []:
        vid = str(v.get("video_id") or "").strip()
        if not vid or vid in seen_vids or f"vid:{vid}" in published_fps:
            continue
        ck = credit_key(str(v.get("source_credit") or ""))
        if ck and ck in rep:
            dropped_reported += 1
            continue
        kw = str(v.get("keyword") or extract_product_keyword(str(v.get("title") or ""))).strip()
        deal = await matcher(bot, kw)
        if not deal:
            dropped_no_ref += 1
            continue
        ok_ref, ref_prov = ig_dm.check_owner_referral(
            deal.get("link_url"),
            shop=str(deal.get("shop") or ""),
            mall=str(deal.get("mall") or ""),
        )
        if not ok_ref:
            dropped_no_ref += 1
            continue

        cand = {
            "id": f"rc_{secrets.token_hex(5)}",
            "video_id": vid,
            "platform": str(v.get("platform") or "youtube"),
            "title": str(v.get("title") or "")[:100],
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
            "deal": {**deal, "referral_provider": ref_prov},
            "has_referral": True,
            "status": "pending",
            "created_at": now_iso,
            "note": "",
        }
        added.append(cand)
        seen_vids.add(vid)

    merged = added + existing
    merged.sort(key=lambda c: (0 if c.get("status") == "pending" else 1, -float(c.get("score") or 0)))
    save_candidates(bot.db, merged)
    return {
        "ok": True,
        "found": len(raw_videos or []),
        "added": len(added),
        "dropped_no_referral": dropped_no_ref,
        "dropped_reported": dropped_reported,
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
