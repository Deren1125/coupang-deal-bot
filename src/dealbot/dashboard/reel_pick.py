"""딜 릴스 상품 고르는 기준 + 주인 OK 문 (주인 12/25 14:2x).

주인: "다 너무 조잡한 제품들 · 효과음 많은 영상 · 필요해 보이지도 않음",
"너무 식상하면 내 링크로 안 산다. 신박하면서 쓰는 사람만 지금 쓰고 있고, 한번쯤 써보고 싶다는 생각이 들게".

기준 (보드 12/25 14:2x):
  ① 다들 겪는 짜증 하나를 푸는 물건            → 문제 낱말(물때·엉킴·보풀·clog·tangle …)
  ② 아직 아는 사람만 쓰는데 검증됨(후기 수백~수천·평점 높음)
                                              → 후기 1,000개 아래·평점 4.5 아래면 뺌, 2만 개 넘으면 '이미 다 아는 물건' 감점,
                                                모르면 '확인 필요'(표에서 주인이 봄)
  ③ 화면으로 3초 안에 "오" 하는 효과            → 전후·한 번에·instantly·satisfying …
  ④ 이름·판매처 믿을 만함, 1~7만 원대           → 로켓배송·알려진 브랜드·[브랜드] 표기면 ✓ / 10,000~70,000원 밖이면 뺌
                                                (12/28 주인 '후보 0개' — 쿠팡 검색 API 엔 브랜드가 거의 없어서
                                                 '모름'은 빼지 않고 표에 ④ '?'(확인 필요) · 무명·벌크·가품·병행수입 같은
                                                 나쁜 신호가 글에 보일 때만 뺌 — require_brand_seller)
  ⑤ 조잡·장난감·과장 광고 제외                  → 낱말로 뺌 (상품명·영상 제목)
  ⑥ 깨끗한 공식·사용 영상                       → 값싼 앞단 거르기만(밈·리액션·효과음·틱톡 메이드 미 바이 등은 뺌,
                                                공식·사용법·demo 는 가점). 영상 깨끗함 본 검사는 쇼츠 총괄(Shorts-Auto) 몫.
  + 늘 사는 것(옷·먹거리)은 '신박'과 멀어 뺌 (12/25 14:1x '늘 사는 것' 줄은 14:2x 에 취소됨).
  + 한 물건 = 한 기능 (N in 1·올인원·다기능·만능·겸용 뺌) · 다른 큰 계정이 최근 다뤘는지는 알 길이 없어 표에 '모름'.
  + 주 2~3개: 한 주(월~일, 앱 시간대)에 OK 는 3개까지.
  + 숫자 기준은 설정 deal_reel.pick (기본값 = 12/28 벤치마크 ops-board ig_shopping_reels_bench_1228.md · 주인 확정 전).
  + 후보 표를 주인에게 먼저 — pick_state 'table' 인 후보는 릴스로 만들 수 없다. 주인이 'OK'(approved) 해야 만든다.

이 모듈은 순수 함수 + kv 한 칸(이번 주 OK 기록)만 쓴다. 바깥 요청 없음.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.publisher import ig_dm

PICK_VER = 3  # 3: 12/28 — 브랜드·판매처 '모름'은 빼지 않고 ④ '?' (나쁜 신호가 보일 때만 뺌)
GATE_ENABLED = True  # 코드 상수 — 서버에서는 늘 켬 (옛 흐름 테스트만 conftest 가 끔) · 설정으로 못 끔
PRICE_SWEET = (15_000, 50_000)
# 설정이 없을 때의 기본값 (config.DealReelPickConfig 와 같음 — 12/28 벤치마크)
DEFAULTS: dict[str, Any] = {
    "min_reviews": 1000,
    "min_rating": 4.5,
    "mainstream_reviews": 20000,
    "price_min": 10000,
    "price_max": 70000,
    "require_brand_seller": True,
    "one_function": True,
    "weekly_cap": 3,
    "weekly_target": "2~3",
}
TABLE_SIZE = 6
MIN_TABLE_SCORE = 45.0
KV_APPROVALS = "dealreel:pick_approvals"
APPROVALS_KEEP = 60

STATE_TABLE = "table"
STATE_APPROVED = "approved"
STATE_SKIPPED = "skipped"
STATE_EXCLUDED = "excluded"

GATE_NOTE = "새 기준 후보 표에서 주인이 'OK' 한 후보만 릴스로 만들어요 (주인 12/25)"


def cfg_from(bot: Any) -> dict[str, Any]:
    """설정 deal_reel.pick → 기준 값 (없거나 깨지면 기본값)."""
    out = dict(DEFAULTS)
    pk = getattr(getattr(getattr(bot, "settings", None), "deal_reel", None), "pick", None)
    if pk is not None:
        for k in DEFAULTS:
            v = getattr(pk, k, None)
            if v is not None:
                out[k] = v
    return out


def _cfg(cfg: dict[str, Any] | None) -> dict[str, Any]:
    return {**DEFAULTS, **(cfg or {})}


def _cfg_sig(c: dict[str, Any]) -> str:
    return json.dumps([c[k] for k in sorted(DEFAULTS)], ensure_ascii=False)


def cap_note(cfg: dict[str, Any] | None = None) -> str:
    c = _cfg(cfg)
    return f"이번 주 OK 는 {int(c['weekly_cap'])}개까지예요 (주 {c['weekly_target']}개 — 주인 12/25)"


CAP_NOTE = cap_note()

# 늘 사는 것·옷은 '신박'과 멀다 (먹거리·패션) · 종류를 모르는 것도 뺀다
DENY_CATEGORIES: frozenset[str] = frozenset({"fashion", "food", "other", ""})
GOOD_CATEGORIES: frozenset[str] = frozenset({"kitchen", "cleaning", "storage", "bath", "lighting", "climate", "tech", "car"})

# ⑤ 조잡·장난감
_JUNK_RE = re.compile(
    r"장난감|토이(?!스토리)|피젯|슬라임|액괴|말랑이|스퀴시|팝잇|뽁뽁이\s*장난|가챠|랜덤\s*박스|뽑기|"
    r"짝퉁|짭(?!짤)|레플리카|레플|미러급|복각|호환\s*저가|가성비\s*끝판|"
    r"\b(?:toys?|fidget|squishy|slime|pop\s*it|prank|gag\s*gift|novelty|knock[\s-]?off|dupe)\b",
    re.IGNORECASE,
)
# ⑤ 과장 광고 (+ 우리 글 규칙상 '최저가'는 안 씀)
_EXAG_RE = re.compile(
    r"기적|만병통치|100\s*%\s*(?:효과|제거|해결)|무조건|평생\s*(?:보장|사용)|부작용\s*(?:없|제로)|의사들도|"
    r"충격(?!\s*(?:흡수|방지|완화|보호))|미친\s*(?:효과|성능|템)|사기템|역대급|끝판왕|레전드|최저가|단\s*하루만|"
    r"\b(?:miracle|magic\s*(?:fix|cure)|life[\s-]?changing|you\s+won'?t\s+believe|as\s+seen\s+on\s+tv|insane|mind[\s-]?blowing)\b",
    re.IGNORECASE,
)
# ⑥ 요란한 영상 (밈·리액션·효과음·남의 편집) — 앞단 거르기
_LOUD_VIDEO_RE = re.compile(
    r"효과음|밈|웃긴|웃참|리액션|몰카|asmr|"
    r"\b(?:meme|funny|prank|reaction|reacts?|duet|stitch|tiktok\s+made\s+me\s+buy|fyp|foryou|lol|omg|sfx|bass\s*boosted|edit\s*audio)\b",
    re.IGNORECASE,
)
_CLEAN_VIDEO_RE = re.compile(
    r"공식|사용법|사용\s*방법|시연|설명서|how\s+to\s+use|\b(?:official|demo|demonstration|tutorial|instructions?|setup)\b",
    re.IGNORECASE,
)
# ① 다들 겪는 짜증 하나
_PROBLEM_RE = re.compile(
    r"물때|곰팡이|얼룩|찌든\s*때|기름때|먼지|털\s*제거|머리카락|냄새|악취|엉킴|엉키|꼬임|꼬이|흘림|흘리|넘침|"
    r"결로|김\s*서림|습기|녹\s*제거|보풀|막힘|막히|배수구|미끄럼|미끄러|분실|잃어버|흔들림|소음|정전기|"
    r"번거|귀찮|손목|허리|자리\s*차지|어수선|지저분|"
    r"\b(?:clogs?|clogged|stains?|mold|mould|lint|tangles?|tangled|spills?|odou?r|smell|dust|pet\s+hair|mess|messy|leaks?|fog(?:gy)?|static|lost|clutter|annoying|tired\s+of|no\s+more|struggle|hassle)\b",
    re.IGNORECASE,
)
# ③ 3초 안에 "오"
_WOW_RE = re.compile(
    r"전후|비포\s*애프터|한\s*번에|한번에|순식간|단숨에|3\s*초|5\s*초|10\s*초|싹|쏙|말끔|깔끔하게|원터치|"
    r"\b(?:before\s*(?:and|&|/)?\s*after|instantly|in\s+seconds|one\s+(?:swipe|click|press|step)|satisfying|watch\s+this|in\s+one\s+go)\b",
    re.IGNORECASE,
)
# ④ 알려진 브랜드 (짧게 — 표기 있으면 가점만, 없어도 빼지는 않음)
_KNOWN_BRANDS_RE = re.compile(
    r"스카치\s*브라이트|락앤락|글라스락|코멧|탐사|곰곰|홈플래닛|샤오미|xiaomi|필립스|philips|브라운|braun|오랄비|"
    r"테팔|tefal|조셉조셉|joseph\s*joseph|옥소|oxo|브리타|brita|앤커|anker|벨킨|belkin|유그린|ugreen|로지텍|logitech|"
    r"무인양품|muji|이케아|ikea|보만|한일|신일|쿠쿠|쿠첸|키친아트|해피콜|코렐|실리만|\blg\b|삼성|samsung|다이슨|dyson|"
    r"보쉬|bosch|카처|karcher|블랙\s*앤\s*데커|black\s*\+?\s*decker|레녹스|lenox|스탠리|stanley|써모스|thermos|"
    r"ninja|닌자|cuisinart|쿠진아트|hario|하리오|zwilling|휘슬러|wmf|일렉트로룩스|electrolux|로보락|roborock|드리미|dreame",
    re.IGNORECASE,
)
_3M_RE = re.compile(r"(?<![0-9.])3M(?![A-Za-z0-9])")  # 대문자만 — '3m'(3미터)와 헷갈리지 않게
# 한 물건 = 한 기능 (벤치마크 12/28)
_MULTI_FUNC_RE = re.compile(r"\d\s*in\s*1|\d\s*[인]\s*1|올인원|all[\s-]?in[\s-]?one|다기능|멀티\s*기능|만능|겸용", re.IGNORECASE)
_BRACKET_BRAND_RE = re.compile(r"^\s*[\[【(]\s*([^\]】)]{2,20})\s*[\]】)]")
# ④ 판매처·브랜드 나쁜 신호 (12/28) — 이게 보일 때만 '브랜드·판매처 못 믿음'으로 뺀다. 모르는 것은 '?'.
# (짝퉁·레플리카 같은 가품 낱말은 ⑤ 조잡에서 이미 뺌)
_BAD_SELLER_RE = re.compile(
    r"무브랜드|브랜드\s*없음|무명\s*브랜드|노\s*네임|벌크(?!업)\s*(?:상품|포장)?|도매\s*(?:가|용|상품)|땡처리|재고\s*처분|"
    r"리퍼(?:\s*상품|\s*제품)?|B\s*급|반품\s*상품|전시\s*상품|병행\s*수입|가품|모조품|정품\s*아님|"
    r"중국\s*(?:직배송|직구|발송)|해외\s*(?:직배송|직구\s*상품)|배송\s*(?:2|3|4)\s*주|"
    r"\b(?:no[\s-]?brand|unbranded|generic\s+brand|oem\s+bulk|wholesale|refurbished|aliexpress|temu|wish\.com)\b",
    re.IGNORECASE,
)


def _txt(*parts: Any) -> str:
    return " ".join(str(p or "") for p in parts)


def _int_or_none(v: Any) -> int | None:
    try:
        if v is None or v == "":
            return None
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return None


def _float_or_none(v: Any) -> float | None:
    try:
        if v is None or v == "":
            return None
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _check(ok: bool | None, text: str) -> dict[str, Any]:
    return {"ok": ok, "text": text}


def evaluate(cand: dict[str, Any], cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """후보 하나를 새 기준으로 본다 → {ver, score, ok, excluded: [까닭], checks: {problem, verified, wow, trust, price, video}, flags}.

    ok=False 면 표에 안 올림(까닭은 excluded). checks 의 ok 는 True(맞음)·False(아님)·None(모름 — 주인 확인)."""
    deal = cand.get("deal") if isinstance(cand.get("deal"), dict) else {}
    title = str(deal.get("title") or "")
    vtitle = str(cand.get("title") or "")
    vdesc = str(cand.get("description") or "")
    channel = str(cand.get("channel_title") or cand.get("source_credit") or "")
    kw = str(cand.get("keyword") or "")
    blob_prod = _txt(title, kw)
    blob_video = _txt(vtitle, vdesc)
    blob_all = _txt(blob_prod, blob_video)

    c = _cfg(cfg)
    p_min, p_max = int(c["price_min"]), int(c["price_max"])
    min_rv, min_rt, main_rv = int(c["min_reviews"]), float(c["min_rating"]), int(c["mainstream_reviews"])
    excluded: list[str] = []
    flags: list[str] = []
    score = 0.0

    # 레퍼럴 — 주인 링크가 아니면 아예 안 됨 (원래 규칙 그대로 · 한 번 더 확인)
    ok_ref, _ = ig_dm.check_owner_referral(
        deal.get("link_url"), shop=str(deal.get("shop") or ""), mall=str(deal.get("mall") or ""),
        topic_kind=str(deal.get("topic_kind") or "hotdeal"),
    )
    if not ok_ref:
        excluded.append("주인 레퍼럴 링크 없음")

    # 종류 — 늘 사는 것·옷·모르는 종류는 뺌
    cat = str(cand.get("video_category") or "").strip().lower()
    if cat in DENY_CATEGORIES:
        excluded.append({"fashion": "옷·패션(늘 사는 것)", "food": "먹거리(늘 사는 것)"}.get(cat, "종류를 모름"))

    # ④ 가격
    price = _int_or_none(deal.get("price")) or 0
    band = f"{p_min / 10000:g}~{p_max / 10000:g}만 원대"
    if price < p_min or price > p_max:
        excluded.append(f"가격 {price:,}원 — {band} 밖")
        c_price = _check(False, f"{price:,}원 ({band} 밖)")
    else:
        sweet = PRICE_SWEET[0] <= price <= PRICE_SWEET[1]
        score += 10.0 if sweet else 6.0
        c_price = _check(True, f"{price:,}원")

    # ⑤ 조잡·장난감·과장
    m = _JUNK_RE.search(blob_all)
    if m:
        excluded.append(f"조잡·장난감('{m.group(0).strip()}')")
    m = _EXAG_RE.search(blob_all)
    if m:
        excluded.append(f"과장 광고('{m.group(0).strip()}')")
    if c["one_function"]:
        m = _MULTI_FUNC_RE.search(title)
        if m:
            excluded.append(f"한 물건 여러 기능('{m.group(0).strip()}' — 한 물건 한 기능만)")

    # ⑥ 영상 앞단 거르기
    m_loud = _LOUD_VIDEO_RE.search(_txt(blob_video, channel))
    m_clean = _CLEAN_VIDEO_RE.search(_txt(blob_video, channel))
    if m_loud:
        excluded.append(f"요란한 영상('{m_loud.group(0).strip()}')")
        c_video = _check(False, f"요란한 영상 낱말 '{m_loud.group(0).strip()}'")
    elif m_clean:
        score += 10.0
        c_video = _check(True, "공식·사용 영상 같음 (깨끗함 본 검사는 쇼츠 서버)")
    else:
        score += 4.0
        c_video = _check(None, "영상 깨끗한지 쇼츠 서버가 봄 · 원본 열어 확인")

    # ① 문제 하나
    m = _PROBLEM_RE.search(blob_all)
    if m:
        score += 20.0
        c_problem = _check(True, f"짜증 하나를 풂('{m.group(0).strip()}')")
    else:
        c_problem = _check(None, "어떤 짜증을 푸는지 글에서 못 찾음")
        flags.append("문제 낱말 없음")

    # ③ 3초 "오"
    m = _WOW_RE.search(blob_all)
    if m:
        score += 15.0
        c_wow = _check(True, f"바로 보이는 효과('{m.group(0).strip()}')")
    else:
        c_wow = _check(None, "3초 안에 보이는 효과인지 원본 확인")

    # ② 검증 (후기 수·평점)
    rv = _int_or_none(deal.get("review_count") if deal.get("review_count") is not None else cand.get("review_count"))
    rt = _float_or_none(deal.get("rating") if deal.get("rating") is not None else cand.get("rating"))
    vbits: list[str] = []
    v_ok: bool | None = None
    if rv is not None:
        vbits.append(f"후기 {rv:,}개")
        if rv < min_rv:
            excluded.append(f"후기 적음({rv:,}개 — {min_rv:,}개 이상만)")
            v_ok = False
        elif main_rv and rv > main_rv:
            score += 6.0
            flags.append("이미 다 아는 물건일 수 있음")
            v_ok = True
        else:
            score += 12.0
            v_ok = True
    if rt is not None:
        vbits.append(f"평점 {rt:.1f}")
        if rt < min_rt:
            excluded.append(f"평점 낮음({rt:.1f} — {min_rt:g} 이상만)")
            v_ok = False
        else:
            score += 8.0
            v_ok = v_ok if v_ok is not None else True
    if rv is None or rt is None:
        score += 3.0
        vbits.append("쿠팡 화면에서 후기 수·평점 확인 필요")
        if v_ok is True:
            v_ok = None
    c_verified = _check(v_ok, " · ".join(vbits))

    # ④ 이름·판매처
    tbits: list[str] = []
    trust = 0.0
    brand = ""
    if deal.get("is_rocket"):
        trust += 8.0
        tbits.append("로켓배송")
    mb = _KNOWN_BRANDS_RE.search(title) or _3M_RE.search(title)
    if mb:
        trust += 7.0
        brand = mb.group(0).strip()
        tbits.append(f"브랜드 {brand}")
    else:
        mbr = _BRACKET_BRAND_RE.search(title)
        if mbr:
            trust += 4.0
            brand = mbr.group(1).strip()
            tbits.append(f"브랜드 표기 [{brand}]")
    score += min(15.0, trust)
    # 12/28: 모르면 빼지 않고 '?' — 나쁜 신호가 보일 때만 뺀다 (require_brand_seller = 나쁜 신호면 뺌)
    m_bad = _BAD_SELLER_RE.search(_txt(title, deal.get("seller"), deal.get("vendor")))
    if m_bad:
        bad = m_bad.group(0).strip()
        tbits.append(f"나쁜 신호 '{bad}'")
        if c["require_brand_seller"]:
            excluded.append(f"브랜드·판매처 못 믿음('{bad}')")
        c_trust = _check(False, " · ".join(tbits))
    elif trust >= 7:
        c_trust = _check(True, " · ".join(tbits))
    elif tbits:
        c_trust = _check(None, " · ".join(tbits) + " — 쿠팡 화면에서 판매처 확인")
    else:
        c_trust = _check(None, "브랜드·판매처 모름 — 쿠팡 화면에서 확인 필요 (OK 전에 주인이 봄)")

    # 종류 가점 (전후가 보이는 생활 갈래)
    if cat in GOOD_CATEGORIES:
        score += 5.0

    # 바이럴 점수 조금 (0~100 → 0~10)
    score += max(0.0, min(10.0, float(cand.get("score") or 0) / 10.0))

    score = round(min(100.0, score), 1)
    ok = not excluded and score >= MIN_TABLE_SCORE
    if not excluded and score < MIN_TABLE_SCORE:
        excluded.append(f"기준 점수 낮음({score:.0f} < {MIN_TABLE_SCORE:.0f})")
    return {
        "ver": PICK_VER,
        "cfg": _cfg_sig(c),
        "score": score,
        "facts": {"review_count": rv, "rating": rt, "brand": brand, "is_rocket": bool(deal.get("is_rocket"))},
        "ok": ok,
        "excluded": excluded,
        "flags": flags,
        "checks": {
            "problem": c_problem,
            "verified": c_verified,
            "wow": c_wow,
            "trust": c_trust,
            "price": c_price,
            "video": c_video,
            # 다른 큰 계정이 최근 다뤘는지 — 알 길이 없음 (벤치마크 12/28: 모르면 건너뜀 → 표에 '모름')
            "fresh": _check(None, "다른 큰 계정이 최근 다뤘는지는 못 봄 — 원본 열어 확인"),
        },
    }


def annotate(cands: list[dict[str, Any]], cfg: dict[str, Any] | None = None) -> bool:
    """pick 이 없거나 옛 판이면 새로 매긴다. pick_state 가 없으면 'table'(기준 통과) 또는 'excluded'.
    주인이 정한 것(approved·skipped)은 그대로. 바뀐 게 있으면 True."""
    if not GATE_ENABLED:
        return False
    changed = False
    sig = _cfg_sig(_cfg(cfg))
    for c in cands:
        if not isinstance(c, dict) or c.get("status") == "waiting":
            continue
        pk = c.get("pick")
        if not isinstance(pk, dict) or int(pk.get("ver") or 0) != PICK_VER or pk.get("cfg") != sig:
            c["pick"] = evaluate(c, cfg)
            changed = True
        st = c.get("pick_state")
        if st in (STATE_APPROVED, STATE_SKIPPED):
            continue
        want = STATE_TABLE if c["pick"].get("ok") else STATE_EXCLUDED
        if st != want:
            c["pick_state"] = want
            changed = True
    return changed


def gate_ok(cand: dict[str, Any] | None) -> bool:
    """이 후보로 릴스를 만들어도 되나 — 주인이 OK 한 후보만.
    pick_state 가 아직 없는 옛 후보(새 기준을 안 본 것)는 상태 화면을 열 때 매겨지므로, 매겨진 뒤에는 OK 가 있어야 한다."""
    if not isinstance(cand, dict):
        return False
    if not GATE_ENABLED:
        return True
    st = cand.get("pick_state")
    if st is None:
        return True
    return st == STATE_APPROVED


# ---------------------------------------------------------------- 이번 주 OK 기록
def week_key(now: datetime | None = None, tz_name: str = "Asia/Seoul") -> str:
    d = (now or datetime.now(UTC)).astimezone(ZoneInfo(tz_name))
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def _load_approvals(db: Any) -> list[dict[str, Any]]:
    try:
        raw = json.loads(db.kv_get(KV_APPROVALS) or "[]")
    except (TypeError, ValueError):
        return []
    return [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []


def approvals_this_week(db: Any, *, now: datetime | None = None, tz_name: str = "Asia/Seoul") -> list[dict[str, Any]]:
    wk = week_key(now, tz_name)
    return [x for x in _load_approvals(db) if x.get("week") == wk]


def record_approval(db: Any, cand: dict[str, Any], *, now: datetime | None = None, tz_name: str = "Asia/Seoul") -> None:
    items = _load_approvals(db)
    at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    items.append({
        "id": str(cand.get("id") or ""),
        "week": week_key(now, tz_name),
        "at": at,
        "title": str((cand.get("deal") or {}).get("title") or cand.get("title") or "")[:60],
    })
    db.kv_set(KV_APPROVALS, json.dumps(items[-APPROVALS_KEEP:], ensure_ascii=False))


def week_range_text(now: datetime | None = None, tz_name: str = "Asia/Seoul") -> str:
    d = (now or datetime.now(UTC)).astimezone(ZoneInfo(tz_name))
    mon = d - timedelta(days=d.weekday())
    sun = mon + timedelta(days=6)
    return f"{mon.month}/{mon.day}~{sun.month}/{sun.day}"


def _reason_key(why: Any) -> str:
    """까닭 글 → 묶음 이름 ('후기 적음(600개 …)' → '후기 적음', '가격 100,000원 — 1~7만 원대 밖' → '가격 1~7만 원대 밖')."""
    key = re.sub(r"\(.*", "", str(why)).strip()
    key = re.sub(r"^가격\s+[\d,]+원\s*—\s*", "가격 ", key)
    return key or "까닭 기록 없음"


def build_table(cands: list[dict[str, Any]], db: Any, *, now: datetime | None = None, tz_name: str = "Asia/Seoul",
                cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """주인에게 먼저 보여 줄 '후보 표' — 기준 통과(table)·OK 한 것(approved)을 점수 순으로."""
    rows: list[dict[str, Any]] = []
    excl: dict[str, int] = {}
    excl_n = 0
    for c in cands:
        if not isinstance(c, dict) or c.get("status") in ("waiting",):
            continue
        st = c.get("pick_state")
        pk = c.get("pick") if isinstance(c.get("pick"), dict) else {}
        if st == STATE_EXCLUDED:
            # 후보 하나 = 한 번 (첫 까닭으로) — 까닭별 수를 더하면 '뺀 후보 n개'와 꼭 같게 (12/28: 6개만 보여 41/48)
            whys = pk.get("excluded") or []
            key = _reason_key(whys[0]) if whys else "까닭 기록 없음"
            excl[key] = excl.get(key, 0) + 1
            excl_n += 1
            continue
        if st not in (STATE_TABLE, STATE_APPROVED):
            continue
        if st == STATE_TABLE and c.get("status") not in ("pending", "failed"):
            continue
        deal = c.get("deal") or {}
        rows.append({
            "id": str(c.get("id") or ""),
            "state": st,
            "score": float(pk.get("score") or 0),
            "product": str(deal.get("title") or "")[:60],
            "mall": str(deal.get("mall") or ""),
            "price": int(deal.get("price") or 0),
            "video_title": str(c.get("title") or "")[:70],
            "source_credit": str(c.get("source_credit") or c.get("channel_title") or "")[:40],
            "source_url": str(c.get("source_url") or ""),
            "platform": str(c.get("platform") or "youtube"),
            "checks": pk.get("checks") or {},
            "facts": pk.get("facts") or {},
            "flags": list(pk.get("flags") or []),
            "status": str(c.get("status") or ""),
        })
        rows[-1]["ok_n"] = sum(1 for v in rows[-1]["checks"].values() if isinstance(v, dict) and v.get("ok") is True)
    # ✓ 가 많은 후보 먼저 (같으면 점수) — 12/28
    rows.sort(key=lambda r: (0 if r["state"] == STATE_APPROVED else 1, -r["ok_n"], -r["score"]))
    approved_rows = [r for r in rows if r["state"] == STATE_APPROVED]
    table_rows = [r for r in rows if r["state"] == STATE_TABLE][:TABLE_SIZE]
    used = len(approvals_this_week(db, now=now, tz_name=tz_name))
    c = _cfg(cfg)
    cap, target = int(c["weekly_cap"]), str(c["weekly_target"])
    ranked = sorted(excl.items(), key=lambda kv: (-kv[1], kv[0]))
    shown, rest = ranked[:6], ranked[6:]
    parts = [f"{k} {v}" for k, v in shown]
    if rest:
        parts.append(f"그 밖 {sum(v for _, v in rest)}(" + " · ".join(f"{k} {v}" for k, v in rest) + ")")
    excl_txt = " · ".join(parts)
    return {
        "week": week_range_text(now, tz_name),
        "approved_week": used,
        "cap": cap,
        "target": target,
        "cap_full": used >= cap,
        "rows": approved_rows + table_rows,
        "excluded_n": excl_n,
        "excluded_text": excl_txt,
        "excluded_counts": dict(ranked),
        "text": (
            f"새 기준 후보 표 ({week_range_text(now, tz_name)}) — 이번 주 OK {used}/{cap} (목표 주 {target}개) · "
            "OK 한 후보만 릴스로 만들어요"
        ),
        "criteria": [
            "① 다들 겪는 짜증 하나를 푸는 물건 (한 물건 한 기능)",
            f"② 아는 사람만 쓰지만 후기 {int(c['min_reviews']):,}개 이상·평점 {float(c['min_rating']):g} 이상",
            "③ 화면으로 3초 안에 '오' 하는 효과",
            f"④ 이름·판매처 믿을 만함 · {int(c['price_min']):,}~{int(c['price_max']):,}원",
            "⑤ 조잡·장난감·과장 광고 제외",
            "⑥ 깨끗한 공식·사용 영상 (효과음·남의 자막 많으면 탈락)",
        ],
    }
