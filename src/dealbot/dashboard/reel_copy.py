"""딜 릴스 문구·형식 규칙 (주인 12/24 — Muse 쇼핑 릴스 조사는 '참고만': 설득력 있고 논리가 서는 것만 씀).

여기 있는 것은 모두 순수 함수다 (DB·네트워크 없음).
- 댓글 낱말: '링크' 대신 상품 낱말(한글 2~4자). 못 고르면 '링크'. DM 은 그 낱말과 '링크' 둘 다 받는다(ig_dm).
- 개당 가격: 상품명에서 개수가 하나로 분명할 때만 (애매하면 안 씀 — 지어내지 않음).
- 첫 문장(후크): 조사 틀에 확인된 사실(상품 낱말·가격·개수·30일 기록)만 채움. 써 본 척·'최저가' 없음.
  낱말은 물건 낱말(선반) 먼저, 후크 틀은 낱말 종류(물건·장소·하는 일)에 맞게 (keyword_hook).
- 캡션: 첫 줄 광고 고지 → 제목 → 가격·확인 시각 → 댓글 낱말 → 해시태그 5개까지.
- 후보 순서 가점: 주방·정리 / 냉동·다시 사는 먹거리(개당 가격을 알 때) / 지금 계절 문제 / 계절 보습. 순서만 바꾸고 거르지 않는다.
쓰지 않은 것: 올리는 시각 바꾸기(남의 계정 관찰뿐), '2만원 넘으면 뒤로'(조사 스스로 '추정'이라 적음), 직접 시연 찍기(주인이 못 함).
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard import reel_pick

AD_LINE = "광고 · 제휴 링크로 수수료를 받습니다"
PRICE_NOTE = "가격·재고는 변동될 수 있어요"
BASIS_LABEL = "최근 30일 평균가"   # 값이 우리 가격 기록의 30일 평균이라 '확인가'가 아니라 '평균가'로 적는다 (12/24 검수)
DEFAULT_KEYWORD = "링크"
KEYWORD_RE = re.compile(r"^[가-힣]{2,4}$")
REEL_FORMATS = ("single", "list")
LIST_ITEMS = 3
MAX_HASHTAGS = 5
DM_MAX_CHARS = 950  # 인스타 메시지 한 통(1000자) 안에 들어가게

WINTER = (11, 12, 1, 2)
DRY_SEASON = (10, 11, 12, 1, 2, 3)

# (상품명 패턴, 댓글 낱말 — None 이면 걸린 낱말 그대로, 갈래, 철(달) — None 이면 늘, 후크에 쓸 문제 낱말)
_TOPICS: tuple[tuple[re.Pattern[str], str | None, str, tuple[int, ...] | None, str], ...] = (
    (re.compile(r"문풍지|외풍|틈막이|틈새\s*막이|방풍|바람막이\s*비닐|단열\s*(?:시트|뽁뽁이|필름)"), "외풍", "season", WINTER, "외풍"),
    (re.compile(r"결로"), "결로", "season", WINTER, "결로"),
    (re.compile(r"핫팩|전기요|전기장판|전기매트|온수매트|난로|히터|온풍기"), None, "season", WINTER, ""),
    (re.compile(r"가습기"), "가습기", "season", DRY_SEASON, ""),
    (re.compile(r"휴지통|쓰레기통"), "휴지통", "organize", None, ""),
    (re.compile(r"욕실.{0,12}(?:선반|수납|정리|거치)|(?:선반|수납|정리|거치).{0,12}욕실"), "욕실", "organize", None, ""),
    (re.compile(r"수납함|정리함|리빙박스|수납장|선반|행거|거치대|정리대|수납"), None, "organize", None, ""),
    (re.compile(r"곰팡이|물때|청소포|청소솔|매직블럭|세정제|청소"), "청소", "problem", None, ""),
    (re.compile(r"냉동"), "냉동", "food", None, ""),
    (re.compile(r"만두|닭가슴살|볶음밥|돈까스|핫도그|치킨너겟|라면|즉석밥|햇반|생수|참치|두유|견과|커피믹스"), None, "food", None, ""),
    (re.compile(r"수세미|도마|프라이팬|냄비|밀폐용기|반찬통|식기건조대|채반|주방|싱크대|텀블러"), None, "kitchen", None, ""),
    (re.compile(r"핸드크림|바디로션|립밤|보습|수분\s*크림|로션"), "보습", "beauty", DRY_SEASON, ""),
)
CATEGORY_LABEL = {"season": "겨울 준비", "organize": "정리", "problem": "청소", "food": "먹거리", "kitchen": "주방", "beauty": "보습"}
_CATEGORY_TAG = {"season": "겨울준비", "organize": "정리템", "problem": "청소템", "food": "냉동식품", "kitchen": "주방용품", "beauty": "보습"}
_LIST_KEYWORD = {"season": "겨울", "organize": "정리", "problem": "청소", "food": "먹거리", "kitchen": "주방", "beauty": "보습"}
# 후보 순서 가점 (바이럴 점수 0~100 에 더함 — 순서만 바꿈)
_BOOST = {"season": 8.0, "organize": 6.0, "kitchen": 6.0, "problem": 6.0, "beauty": 4.0}
FOOD_UNIT_BOOST = 6.0   # 먹거리는 개당 가격을 알 때만 (조사 ③ '개당 가격')

# 댓글 낱말·후크 고정 규칙 (12/24 검수 — '욕실 수납 선반' 이 '쿠팡에서 욕실 살 때'가 되던 것):
# 물건 낱말(선반·휴지통)이 상품명에 있으면 그것을 먼저 쓰고, 장소(욕실)·하는 일(청소)·꾸밈(냉동) 낱말은 물건 낱말이 없을 때만 쓴다.
# 후크는 낱말 종류에 맞는 틀로 — 물건: '○○ 살 때' · 장소: '○○에 둘 물건' · 하는 일·꾸밈: '○○ 용품 살 때'.
_THING_RE = re.compile(
    r"휴지통|쓰레기통|수납함|정리함|리빙박스|수납장|선반|행거|거치대|정리대|건조대|바구니|트레이|"
    r"문풍지|핫팩|전기요|전기장판|전기매트|온수매트|난로|히터|온풍기|가습기|"
    r"청소포|청소솔|청소기|매직블럭|세정제|"
    r"만두|닭가슴살|볶음밥|돈까스|핫도그|치킨너겟|라면|즉석밥|햇반|생수|참치|두유|견과|커피믹스|"
    r"수세미|도마|프라이팬|냄비|밀폐용기|반찬통|채반|텀블러|"
    r"핸드크림|바디로션|립밤|수분\s*크림|로션"
)
_THING_ALIAS = {"쓰레기통": "휴지통"}
PLACE_WORDS = frozenset({"욕실", "화장실", "주방", "부엌", "싱크대", "현관", "베란다", "거실", "침실", "안방", "책상", "차량", "사무실", "냉장고", "옷장"})
# 하는 일·꾸밈 낱말 → 후크에 쓸 말 ('청소 살 때'가 아니라 '청소 용품 살 때')
KEYWORD_PHRASE = {
    "청소": "청소 용품", "정리": "정리 용품", "수납": "수납 용품", "거치": "거치 용품", "보습": "보습 제품",
    "냉동": "냉동 식품", "외풍": "외풍 막는 용품", "결로": "결로 막는 용품", "겨울": "겨울 용품", "먹거리": "먹거리", "모음": "",
}

_UNIT_RE = re.compile(r"(?<![0-9.,])(\d{1,4})\s*(개입|개|팩|매|롤|입|봉지|봉|캔|병|포|장|박스|세트)(?![가-힣])")
_MULTI_RE = re.compile(r"\d\s*[xX×*]\s*\d|\d\s*(?:개입|개|팩|매|롤|입|봉지|봉|캔|병|포|장|박스|세트)\s*[xX×*]")
_UNIT_NORM = {"개입": "개", "입": "개", "봉지": "봉"}
_BAD_KEYWORDS = frozenset({"최저가", "무료", "공짜", "이벤트", "당첨", "쿠팡", "토스", "특가", "핫딜", "할인"})
_TOXIC_HINT = re.compile(r"씨발|시발|병신|지랄|좆|존나|걸레|창녀|카지노|바카라|토토")


def valid_keyword(raw: Any) -> str:
    """한글 2~4자 낱말이면 그대로, 아니면 빈 글."""
    kw = re.sub(r"\s+", "", str(raw or ""))
    if not KEYWORD_RE.fullmatch(kw) or kw in _BAD_KEYWORDS or _TOXIC_HINT.search(kw):
        return ""
    return kw


def short_title(title: Any, max_chars: int) -> str:
    """상품명을 낱말 사이에서 줄인다 — 잘렸으면 끝에 '…'. 낱말 중간에서 자르면 '스테이크 1' 처럼 숫자가 남아
    뒤의 가격과 붙어 읽힌다 (12/24 검수: '스테이크 1 29,900원')."""
    t = " ".join(str(title or "").split())
    if len(t) <= max_chars:
        return t
    cut = t[:max_chars]
    if t[max_chars] != " " and " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,·-/") + "…"


def thing_word(title: Any) -> str:
    """상품명에 든 물건 낱말 — 여러 개면 뒤쪽 것(우리말은 물건 이름이 뒤에 온다: '욕실 무타공 코너 선반'). 없으면 빈 글."""
    found = [valid_keyword(_THING_ALIAS.get(re.sub(r"\s+", "", m.group(0)), m.group(0))) for m in _THING_RE.finditer(str(title or ""))]
    found = [w for w in found if w]
    return found[-1] if found else ""


def keyword_kind(kw: Any) -> str:
    """낱말 종류 — 'place'(장소) · 'action'(하는 일·꾸밈 — KEYWORD_PHRASE) · 'thing'(물건 · 그 밖은 모두 물건으로 봄)."""
    w = str(kw or "")
    if w in PLACE_WORDS:
        return "place"
    if w in KEYWORD_PHRASE:
        return "action"
    return "thing"


def keyword_hook(kw: Any, mall: Any) -> str:
    """낱말 종류에 맞는 후크 한 줄 (사실만 — 써 본 척·가격 주장 없음). 못 만들면 빈 글."""
    w, m = str(kw or "").strip(), str(mall or "").strip()
    if not w or w == DEFAULT_KEYWORD or not m:
        return ""
    kind = keyword_kind(w)
    if kind == "place":
        return f"{w}에 둘 물건, {m} 가격부터 보세요"
    if kind == "action":
        phrase = KEYWORD_PHRASE.get(w) or ""
        return f"{m}에서 {phrase} 살 때 이 조건부터 보세요" if phrase else ""
    return f"{m}에서 {w} 살 때 이 조건부터 보세요"


def list_deal_id(candidate_ids: Any) -> str:
    """리스트 릴스의 쇼츠 서버 deal_id — 후보 3개의 id 를 정렬해 만든 고정 값.
    같은 3개로 다시 누르면 같은 id 라서 쇼츠 서버가 이미 만든 파일을 그대로 돌려준다 (다시 받지 않음 — 유튜브 하루 몫을 안 씀)."""
    ids = sorted(str(x) for x in (candidate_ids or []) if str(x))
    return "list_" + hashlib.sha256("|".join(ids).encode("utf-8")).hexdigest()[:12]


def _month(now: datetime | None, tz_name: str = "Asia/Seoul") -> int:
    cur = now or datetime.now(ZoneInfo("UTC"))
    try:
        return cur.astimezone(ZoneInfo(tz_name)).month
    except Exception:  # noqa: BLE001
        return cur.month


def classify(deal: dict[str, Any] | None, *, now: datetime | None = None) -> dict[str, Any]:
    """상품명으로 갈래·댓글 낱말·문제 낱말을 고른다. 철이 있는 갈래는 그 철일 때만 갈래로 친다(낱말은 늘 씀)."""
    title = " ".join(str((deal or {}).get("title") or "").split())
    month = _month(now)
    for pat, kw, cat, months, problem in _TOPICS:
        m = pat.search(title)
        if not m:
            continue
        word = valid_keyword(kw if kw is not None else m.group(0))
        if not problem and keyword_kind(word) != "thing":   # 장소·하는 일 낱말보다 물건 낱말 (문제 낱말 '외풍'·'결로'는 그대로)
            word = thing_word(title) or word
        in_season = months is None or month in months
        return {"category": cat if in_season else "", "keyword": word, "problem": problem if in_season else "", "in_season": in_season}
    return {"category": "", "keyword": "", "problem": "", "in_season": True}


def parse_unit(title: Any) -> tuple[int, str]:
    """상품명에서 개수 — '2개'·'30팩' 처럼 하나로 분명할 때만 (곱하기 꼴·여러 개수면 모름 → (0, ''))."""
    t = str(title or "")
    if _MULTI_RE.search(t):
        return 0, ""
    hits = {(int(n), _UNIT_NORM.get(u, u)) for n, u in _UNIT_RE.findall(t)}
    hits = {h for h in hits if 2 <= h[0] <= 1000}
    if len(hits) != 1:
        return 0, ""
    n, u = next(iter(hits))
    return n, u


def unit_price(price: int, unit_count: int) -> int:
    return int(round(price / float(unit_count))) if price > 0 and unit_count >= 2 else 0


def pick_keyword(deal: dict[str, Any] | None, *, hint: str = "", override: str = "", now: datetime | None = None) -> str:
    """릴스의 댓글 낱말. 순서: 주인이 적은 낱말 → 상품명 갈래 낱말 → 후보 검색어의 끝 낱말 → '링크'."""
    kw = valid_keyword(override)
    if kw:
        return kw
    kw = str(classify(deal, now=now).get("keyword") or "")
    if kw:
        return kw
    toks = re.findall(r"[가-힣]+", str(hint or ""))
    # 검색어의 끝 낱말(물건 이름)만 본다 — 앞의 꾸밈말('미니'·'무선')은 낱말로 쓰지 않음
    return (valid_keyword(toks[-1]) if toks else "") or DEFAULT_KEYWORD


def check_label(iso: Any, tz_name: str = "Asia/Seoul") -> str:
    """'12월 24일 14시' — 못 읽으면 빈 글."""
    try:
        dt = datetime.fromisoformat(str(iso or "").strip().replace("Z", "+00:00"))
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    try:
        dt = dt.astimezone(ZoneInfo(tz_name))
    except Exception:  # noqa: BLE001
        dt = dt.astimezone(ZoneInfo("Asia/Seoul"))
    return f"{dt.month}월 {dt.day}일 {dt.hour}시"


def has_basis(deal: dict[str, Any] | None) -> bool:
    """평소가를 말해도 되는가 — 우리 가격 기록(최근 30일)이 있고 지금 가격이 그보다 낮을 때만."""
    d = deal or {}
    return ("30일" in str(d.get("regular_price_source") or "") and int(d.get("price_history_count") or 0) > 0
            and int(d.get("regular_price") or 0) > int(d.get("price") or 0) > 0)


def hook_line(deal: dict[str, Any], *, keyword: str = "", now: datetime | None = None) -> str:
    """첫 문장 — 조사 틀에 확인된 사실만 채운다 (써 본 척 없음 · 못 채우면 빈 글 → 쇼츠 서버가 상품명을 씀)."""
    price = int(deal.get("price") or 0)
    n, label = parse_unit(deal.get("title"))
    info = classify(deal, now=now)
    kw = keyword if keyword and keyword != DEFAULT_KEYWORD else str(info.get("keyword") or "")
    mall = str(deal.get("mall") or "").strip()
    if info.get("problem"):
        return f"겨울마다 반복되는 {info['problem']}"
    if n and price > 0:
        return f"이건 할인율보다 {label}당 가격이 중요해요"
    if has_basis(deal):   # 값은 30일 평균 — '평소'·'확인가'라 하지 않고 평균이라고 적는다
        return f"최근 30일 평균 {int(deal['regular_price']):,}원, 지금 {price:,}원이에요"
    return keyword_hook(kw, mall)


def rank_boost(deal: dict[str, Any] | None, *, now: datetime | None = None) -> float:
    """후보 순서 가점 (0~8). 조사에서 논리가 서는 갈래만 — 전후가 보이는 주방·정리, 개당 가격이 분명한 먹거리, 지금 철 문제."""
    d = deal or {}
    cat = str(classify(d, now=now).get("category") or "")
    if cat == "food":
        return FOOD_UNIT_BOOST if parse_unit(d.get("title"))[0] else 0.0
    return float(_BOOST.get(cat, 0.0))


def hashtags(deal: dict[str, Any], *, keyword: str = "", category: str = "") -> list[str]:
    """해시태그 — 5개까지."""
    mall = re.sub(r"[^가-힣A-Za-z0-9]", "", str(deal.get("mall") or ""))
    raw = [mall, "핫딜", _CATEGORY_TAG.get(category, ""), keyword if keyword != DEFAULT_KEYWORD else "", "살림템" if category in ("organize", "kitchen", "problem") else ""]
    out: list[str] = []
    for t in raw:
        if t and f"#{t}" not in out:
            out.append(f"#{t}")
    return out[:MAX_HASHTAGS]


def price_line(deal: dict[str, Any], *, checked: str = "") -> str:
    """'지금 9,900원, 개당 4,950원 · 12월 24일 14시 확인'"""
    price = int(deal.get("price") or 0)
    n, label = parse_unit(deal.get("title"))
    line = f"지금 {price:,}원"
    if n:
        line += f", {label}당 {unit_price(price, n):,}원"
    if checked:
        line += f" · {checked} 확인"
    return line


def build_caption(reel: dict[str, Any], *, tz_name: str = "Asia/Seoul", now: datetime | None = None) -> str:
    """형식 릴스(single·list) 캡션. 첫 줄 광고 고지 → 제목 → 가격·확인 시각 → 댓글 낱말 → 출처·몰 고지 → 해시태그(5개까지)."""
    deal = reel.get("deal") or {}
    kw = valid_keyword(reel.get("comment_keyword")) or DEFAULT_KEYWORD
    checked = check_label(reel.get("price_checked_at"), tz_name)
    is_list = reel.get("reel_format") == "list"
    lines = [AD_LINE]
    credits: list[str] = []
    if is_list:
        parts = [p for p in (reel.get("items") or []) if isinstance(p, dict)]
        lines.append(str(reel.get("list_title") or "가격 확인한 3가지"))
        for i, p in enumerate(parts):
            d = p.get("deal") or {}
            lines.append(f"{i + 1}. {short_title(d.get('title'), 36)} — {price_line(d)}")
            c = str(p.get("source_credit") or "").strip()
            if c and c not in credits:
                credits.append(c)
        if checked:
            lines.append(f"{checked} 확인")
        lines.append(f"댓글에 '{kw}' 남기면 3가지 링크를 DM으로 보내드릴게요")
        cats = {str(classify(p.get("deal") or {}, now=now).get("category") or "") for p in parts}
        category = next(iter(cats)) if len(cats) == 1 else ""
    else:
        title = str(deal.get("title") or "").strip()[:60].rstrip()
        lines.append(f"{title}, 이 가격이면 확인할 만해요" if has_basis(deal) else title)
        lines.append(price_line(deal, checked=checked))
        if has_basis(deal):
            reg, price = int(deal["regular_price"]), int(deal["price"])
            lines.append(f"{BASIS_LABEL} {reg:,}원보다 {reg - price:,}원 낮아요")
        lines.append(f"댓글에 '{kw}' 남기면 링크 보내드릴게요")
        c = str(reel.get("source_credit") or "").strip()
        if c:
            credits.append(c)
        category = str(classify(deal, now=now).get("category") or "")
    lines.append(f"{PRICE_NOTE} · DM 이 안 보이면 '메시지 요청함'을 확인해 주세요")
    if credits:
        lines.append("영상: " + " · ".join(credits))
    disc = str(deal.get("disclosure") or "").strip()
    if disc and disc != AD_LINE:
        lines.append(disc)
    tags = hashtags(deal, keyword=kw, category=category)
    if tags:
        lines.append(" ".join(tags))
    return "\n".join(lines)


def plan_list(cands: list[dict[str, Any]], *, now: datetime | None = None) -> dict[str, Any]:
    """리스트 릴스에 쓸 후보 3개 고르기 — 대기 중인 유튜브 후보(레퍼럴 확인됨) 중 상품·출처가 서로 다른 것.
    같은 갈래가 3개 모이면 그 갈래로(제목이 선다), 아니면 점수 순 3개. 인스타 후보는 안 씀(한 번 막히면 끝이라 3개를 걸지 않음)."""
    pool: list[dict[str, Any]] = []
    seen_p: set[str] = set()
    seen_s: set[str] = set()
    ranked = sorted(
        (c for c in cands if isinstance(c, dict)),
        key=lambda c: -(float(c.get("score") or 0) + rank_boost(c.get("deal"), now=now)),
    )
    for c in ranked:
        deal = c.get("deal") or {}
        src = str(c.get("source_url") or "")
        if c.get("status") != "pending" or not c.get("has_referral") or c.get("manual_upload_needed"):
            continue
        if not reel_pick.gate_ok(c):  # 주인 12/25: 새 기준 후보 표에서 OK 한 후보만
            continue
        if str(c.get("platform") or "youtube") != "youtube" or "instagram.com" in src.lower() or not str(c.get("video_id") or ""):
            continue
        pid = str(deal.get("product_id") or deal.get("deal_id") or "")
        sid = str(c.get("channel_id") or c.get("source_credit") or c.get("channel_title") or "")
        if not pid or pid in seen_p or (sid and sid in seen_s) or int(deal.get("price") or 0) <= 0:
            continue
        seen_p.add(pid)
        seen_s.add(sid)
        pool.append(c)
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for c in pool:
        cat = str(classify(c.get("deal"), now=now).get("category") or "")
        if cat:
            by_cat.setdefault(cat, []).append(c)
    best_cat = next((cat for cat, xs in by_cat.items() if len(xs) >= LIST_ITEMS), "")
    picks = by_cat[best_cat][:LIST_ITEMS] if best_cat else pool[:LIST_ITEMS]
    ready = len(picks) == LIST_ITEMS
    return {
        "ready": ready,
        "candidate_ids": [str(c.get("id") or "") for c in picks] if ready else [],
        "category": best_cat if ready else "",
        "title": (f"{CATEGORY_LABEL[best_cat]} 3가지" if best_cat else "가격 확인한 3가지") if ready else "",
        "keyword": (_LIST_KEYWORD.get(best_cat) or "모음") if ready else "",
        "available": len(pool),
    }
