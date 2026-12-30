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

PICK_VER = 5  # 3: 12/28 — 브랜드·판매처 '모름'은 빼지 않고 ④ '?' (나쁜 신호가 보일 때만 뺌)
#               4: 12/28 22:4x — 출처 채널(공식·신뢰 채널 우선, 국가 설정) + 영상·상품 물건 종류가 같아야 함
#               5: 12/30 — 앞 3초 '불편→해결' 가점(hook) · 물건 맞춤 근거(match) · 신박 가점 · '예쁜 영상'만이면 감점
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
    # 출처 채널 (주인 12/28 22:4x '신빙성 있는 채널') — 공식·신뢰 채널 우선 (국가 설정)
    "source_countries": ["US", "GB", "CA", "AU", "NZ", "IE", "DE", "FR", "NL", "BE", "LU", "SE", "NO", "DK", "FI",
                         "CH", "AT", "ES", "IT", "PT", "KR", "JP", "TW", "SG"],
    "source_country_strict": True,   # 채널 국가가 알려졌고 설정 밖이면 뺌 (공식 브랜드 채널은 예외) · 끄면 ✗ 표시만
    "source_min_subs": 10000,        # 채널 국가를 모르고 구독자가 이보다 적으면 뺌 (구독자도 모르면 '?')
    # 계정 보호 (주인 12/30 — 쇼핑 릴스 원본은 실제 사용 영상을 퍼오되 한 출처 계정 되풀이 금지)
    "repeat_source_days": 14,        # 같은 출처 계정(채널·인스타 계정) 영상은 최근 이 날 수 안에
    "repeat_source_max": 1,          # 이 편 수까지 (넘으면 후보 단계에서 뺌)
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

# 원본 영상 영구 제외 (영상 id → 까닭). 서버 DB 를 손으로 못 고치니 코드로 막는다 — 후보 표·자동 OK·제작(쇼츠 서버 부탁)·자동 발행 입구 모두.
# 신고 출처 제외(reported_sources)는 채널 단위라, 채널은 멀쩡하고 그 영상만 안 맞을 때 여기에 적는다.
BLOCKED_SOURCE_IDS: dict[str, str] = {
    # 주인 12/30 확인 — 영상 속 물건(철사·나무 손잡이 긁개)과 연결 상품(글리너 스위프트)이 다름
    "9tY04vLj_yg": "영상·상품 물건 다름(영상 철사·나무 손잡이 긁개 ↔ 상품 글리너 스위프트) — 주인 12/30",
}


def blocked_source_why(cand: dict[str, Any] | None = None, *, video_id: str = "", urls: tuple[str, ...] = ()) -> str:
    """제외 목록에 있는 원본 영상이면 까닭, 아니면 ''. 후보(video_id·source_url·video_url) 또는 id·주소를 직접 받는다."""
    ids: list[str] = [str(video_id or "").strip()]
    texts: list[str] = [str(u or "") for u in urls]
    if isinstance(cand, dict):
        ids += [str(cand.get("video_id") or "").strip(), str(cand.get("source_video_id") or "").strip()]
        texts += [str(cand.get("source_url") or ""), str(cand.get("video_url") or "")]
    for bid, why in BLOCKED_SOURCE_IDS.items():
        if bid in ids:
            return why
        pat = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(bid) + r"(?![A-Za-z0-9_-])")
        if any(t and pat.search(t) for t in texts):
            return why
    return ""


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
    return json.dumps([c[k] for k in sorted(DEFAULTS)], ensure_ascii=False, default=list)


def _countries(c: dict[str, Any]) -> frozenset[str]:
    raw = c.get("source_countries")
    if isinstance(raw, str):
        raw = re.split(r"[\s,]+", raw)
    return frozenset(str(x).strip().upper() for x in (raw or []) if str(x).strip())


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


# 앞 3초 '불편 → 해결' (주인 12/30 — 영상 분석은 못 하니 제목·설명 앞부분·자막 앞부분·쇼츠 서버 장면 정보에서) · 가산만
_HOOK_PAIN_RE = re.compile(
    r"불편|귀찮|번거|짜증|힘들|고민|골치|답답|"
    r"\b(?:tired\s+of|annoying|struggle|struggling|hate\s+when|problem|hassle|no\s+more|sick\s+of|frustrat\w*)\b",
    re.IGNORECASE,
)
_HOOK_FIX_RE = re.compile(
    r"꿀팁|이렇게|한\s*번에|한번에|해결|간단하게|쉽게|순식간|단숨에|전후|비포|"
    r"\b(?:before\s*(?:and|&|/)?\s*after|hack|trick|easy|easily|instantly|in\s+seconds|fix(?:ed|es)?|solved?|"
    r"game[\s-]?changer)\b",
    re.IGNORECASE,
)
HOOK_DESC_HEAD = 120     # 설명 앞부분 (글자)
HOOK_TRANSCRIPT_HEAD = 160  # 자막·트랜스크립트 앞부분 (≈ 앞 3초 말)
HOOK_SCENE_SEC = 3.0     # 쇼츠 서버 장면 정보 — 이 초 안 장면만
HOOK_MAX_BONUS = 10.0
# 신박함 먼저 (주인 12/25 '신박하면서' · 12/30 '신박함 먼저')
_NOVEL_RE = re.compile(
    r"신박|처음\s*보는|이런\s*게\s*있|몰랐던|발명|아이디어\s*(?:상품|제품)|"
    r"\b(?:genius|clever|invention|didn'?t\s+know|never\s+seen|why\s+didn'?t\s+i)\b",
    re.IGNORECASE,
)
# '예쁜 영상' (브이로그·감성·하울·언박싱·룸투어 — 물건이 무엇을 푸는지 안 보임) · ASMR 은 ⑥ 요란한 영상에서 이미 뺌
_PRETTY_RE = re.compile(
    r"브이로그|감성|하울|언박싱|룸\s*투어|집\s*꾸미기|모닝\s*루틴|일상\s*기록|살림\s*일상|리스탁|"
    r"\b(?:vlog|aesthetic|haul|unboxing|room\s+tour|grwm|get\s+ready\s+with\s+me|morning\s+routine|"
    r"day\s+in\s+(?:my|the)\s+life|cozy|restock|asmr)\b",
    re.IGNORECASE,
)
PRETTY_ONLY_PENALTY = 15.0   # 예쁜 영상 낱말만 있고 불편·해결·신박 신호가 없으면
PRETTY_MIXED_PENALTY = 5.0   # 예쁜 영상 낱말이 있지만 불편·해결 신호도 있으면
NOVEL_BONUS = 6.0


def _scene_texts(cand: dict[str, Any], max_sec: float = HOOK_SCENE_SEC) -> list[str]:
    """쇼츠 서버가 준 장면 정보(scenes · scene_info — [{t|start, text|label|caption|role}])에서 앞 max_sec 초 안 글."""
    out: list[str] = []
    raw = cand.get("scenes") if isinstance(cand.get("scenes"), list) else cand.get("scene_info")
    if not isinstance(raw, list):
        return out
    for sc in raw[:40]:
        if not isinstance(sc, dict):
            continue
        t = _float_or_none(sc.get("t") if sc.get("t") is not None else sc.get("start"))
        if t is None or t < 0 or t >= max_sec:
            continue
        out.append(_txt(sc.get("text"), sc.get("label"), sc.get("caption"), sc.get("role")).strip())
    return [x for x in out if x]


def hook_check(cand: dict[str, Any]) -> tuple[dict[str, Any], float]:
    """앞 3초 '불편 → 해결' 신호 (주인 12/30) → (표 칸 {ok, text, src}, 가점). 확실치 않으면 감점 없이 ok None · 가점 0.
    보는 글: 영상 제목 · 설명 앞 120자 · 자막/트랜스크립트 앞 160자(있으면) · 쇼츠 서버 장면 정보 앞 3초(있으면)."""
    srcs: list[tuple[str, str]] = [
        ("제목", str(cand.get("title") or "")),
        ("설명 앞부분", str(cand.get("description") or "")[:HOOK_DESC_HEAD]),
    ]
    tr = cand.get("transcript_head") or cand.get("transcript") or cand.get("captions")
    if isinstance(tr, list):
        tr = " ".join(str(x.get("text") if isinstance(x, dict) else x) for x in tr[:20])
    if tr:
        srcs.append(("자막 앞부분", str(tr)[:HOOK_TRANSCRIPT_HEAD]))
    scenes = _scene_texts(cand)
    if scenes:
        srcs.append(("장면 앞 3초", " · ".join(scenes)[:200]))
    pain = fix = None
    pain_src = fix_src = ""
    for name, text in srcs:
        if pain is None:
            m = _HOOK_PAIN_RE.search(text)
            if m:
                pain, pain_src = m.group(0).strip(), name
        if fix is None:
            m = _HOOK_FIX_RE.search(text)
            if m:
                fix, fix_src = m.group(0).strip(), name
    bonus = 0.0
    bits: list[str] = []
    if pain:
        bonus += 4.0
        bits.append(f"불편 '{pain}'({pain_src})")
    if fix:
        bonus += 4.0
        bits.append(f"해결 '{fix}'({fix_src})")
    if pain and fix:
        bonus += 2.0
    if scenes and (pain_src == "장면 앞 3초" or fix_src == "장면 앞 3초"):
        bonus += 2.0
    bonus = min(HOOK_MAX_BONUS, bonus)
    if not bits:
        return {"ok": None, "text": "앞 3초 '불편→해결' 신호를 글에서 못 찾음 (감점 없음 — 원본 열어 확인)", "src": ""}, 0.0
    ok = True if (pain and fix) else None
    return {"ok": ok, "text": " → ".join(bits) + ("" if ok else " (한쪽만 — 원본 확인)"), "src": " · ".join(dict.fromkeys(x for x in (pain_src, fix_src) if x))}, bonus


def match_check(video_title: Any, product_text: Any, video_desc: Any = "", video_kw: Any = "") -> dict[str, Any]:
    """영상 속 물건 = 연결 상품 판정 근거 (주인 12/30 — 후보 행에 남김). 어긋남(ok False)은 evaluate 가 탈락(gate)으로 쓴다."""
    vt, pt = video_types(video_title, video_desc, video_kw), product_types(product_text)
    name = lambda ts: "·".join(TYPE_LABELS.get(t, t) for t in sorted(ts))  # noqa: E731
    if not vt or not pt:
        miss = "영상" if not vt else "상품"
        return {"ok": None, "text": f"{miss} 물건 종류를 글에서 못 잡음 — 원본 열어 확인 (상품 맞춤 검사는 찾기 때 함)",
                "video": name(vt), "product": name(pt)}
    mm = types_mismatch(video_title, product_text, video_desc, video_kw)
    if mm:
        return {"ok": False, "text": f"영상 {mm[0]} ≠ 상품 {mm[1]} — 탈락", "video": name(vt), "product": name(pt)}
    same = vt & pt
    txt = f"영상 {name(same)} = 상품 {name(same)}" if same else f"영상 {name(vt)} ≈ 상품 {name(pt)} (같은 물건으로 보는 짝)"
    return {"ok": True, "text": txt, "video": name(vt), "product": name(pt)}


# ---------------------------------------------------------------- 같은 출처 계정 되풀이 금지 (주인 12/30 계정 보호)
def _acct_norm(raw: Any) -> str:
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    s = re.sub(r"^영상\s*[:：]\s*", "", s).strip()[:40].lower()
    return s.lstrip("@").strip()


def source_account_keys(credit: Any = "", channel_id: Any = "") -> frozenset[str]:
    """출처 계정 열쇠 — 채널 ID(ch:… · 인스타는 ig:…) + 표시 이름(cr:…). 둘 중 하나라도 겹치면 같은 계정."""
    keys: set[str] = set()
    cid = str(channel_id or "").strip()
    if cid:
        keys.add(cid.lower() if cid.lower().startswith("ig:") else f"ch:{cid}")
    ck = _acct_norm(credit)
    if ck:
        keys.add(f"cr:{ck}")
    return frozenset(keys)


def cand_account_keys(cand: dict[str, Any]) -> frozenset[str]:
    return source_account_keys(cand.get("source_credit") or cand.get("channel_title"), cand.get("channel_id"))


def _reel_time(r: dict[str, Any]) -> datetime | None:
    for k in ("published_at", "created_at", "status_at"):
        raw = str(r.get(k) or "")
        if not raw:
            continue
        try:
            d = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            continue
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    return None


def _reel_parts(r: dict[str, Any]) -> list[dict[str, Any]]:
    items = [p for p in (r.get("items") or []) if isinstance(p, dict)]
    return items or [r]


def repeat_source_why(cand: dict[str, Any], reels: list[dict[str, Any]] | None, cfg: dict[str, Any] | None = None,
                      *, now: datetime | None = None) -> str:
    """같은 출처 계정 영상을 최근 repeat_source_days 일 안에 repeat_source_max 편 넘게 쓰면 뺄 까닭, 아니면 ''.
    셈: 우리 릴스 기록(만드는 중·미리보기·올림·신고·삭제 모두 — 버린 것은 기록이 없어 안 셈) · 이 후보 자신으로 만든 릴스는 안 셈."""
    c = _cfg(cfg)
    days, cap = int(c.get("repeat_source_days") or 0), int(c.get("repeat_source_max") or 0)
    if days <= 0 or cap <= 0 or not isinstance(cand, dict) or not reels:
        return ""
    keys = cand_account_keys(cand)
    if not keys:
        return ""
    since = (now or datetime.now(UTC)) - timedelta(days=days)
    cid, vid = str(cand.get("id") or ""), str(cand.get("video_id") or "")
    used = 0
    for r in reels:
        if not isinstance(r, dict):
            continue
        at = _reel_time(r)
        if at is None or at < since:
            continue
        for p in _reel_parts(r):
            if (cid and str(p.get("candidate_id") or r.get("candidate_id") or "") == cid) or \
                    (vid and str(p.get("source_video_id") or r.get("source_video_id") or "") == vid):
                continue
            pk = source_account_keys(p.get("source_credit"), p.get("source_channel_id") or p.get("channel_id"))
            if pk & keys:
                used += 1
                break
    if used < cap:
        return ""
    name = str(cand.get("source_credit") or cand.get("channel_title") or "").strip()[:30]
    return f"같은 출처 계정 되풀이({name + ' — ' if name else ''}최근 {days}일 {used}편 · {cap}편까지 · 주인 12/30 계정 보호)"


def reels_from_db(db: Any) -> list[dict[str, Any]]:
    """딜 릴스 기록 (kv dealreel:store 사본 — 최근 120편). 못 읽으면 []."""
    try:
        doc = json.loads(db.kv_get("dealreel:store") or "{}")
    except Exception:  # noqa: BLE001
        return []
    reels = doc.get("reels") if isinstance(doc, dict) else None
    return [r for r in reels if isinstance(r, dict)] if isinstance(reels, list) else []


# ---------------------------------------------------------------- 물건 종류 (주인 12/28 22:4x)
# 같은 갈래(cleaning)여도 물건이 다르면 안 됨 — 예: 핸드 청소기 상품 ↔ 바닥 물걸레 기계(floor scrubber) 영상.
# 긴 낱말부터 찾고 찾은 자리는 지워서('물걸레 청소기' 안의 '청소기'를 다시 세지 않게) 물건 종류 묶음을 만든다.
# 영상·상품 둘 다 종류가 잡혔는데 겹치는 게 하나도 없으면 '영상·상품 물건 다름'.
PRODUCT_TYPE_CUES: dict[str, tuple[str, ...]] = {
    "robot_vacuum": ("로봇청소기", "로봇 청소기", "robot vacuum", "robovac", "robot mop", "로봇 물걸레"),
    "mop_scrubber": ("물걸레청소기", "물걸레 청소기", "습식청소기", "습식 청소기", "바닥세정기", "바닥 세정기", "스크러버",
                     "물걸레", "밀대", "걸레", "floor scrubber", "floor scrubbing", "scrubbing machine", "scrubber machine",
                     "floor washer", "floor cleaning machine", "wet dry vacuum", "wet and dry vacuum", "wet-dry vacuum",
                     "spin mop", "steam mop", "mop", "mopping"),
    "cleaning_brush": ("전동 청소솔", "전동청소솔", "청소솔", "청소 브러시", "청소브러시", "세척솔", "전동 브러시", "전동브러시",
                       "spin scrubber", "electric scrubber", "power scrubber", "scrub brush", "cleaning brush", "spin brush"),
    "vacuum": ("진공청소기", "진공 청소기", "핸디청소기", "핸디 청소기", "핸드청소기", "핸드 청소기", "무선청소기", "무선 청소기",
               "미니청소기", "미니 청소기", "차량용 청소기", "차량용청소기", "스틱청소기", "스틱 청소기", "청소기",
               "handheld vacuum", "hand vacuum", "cordless vacuum", "mini vacuum", "car vacuum", "stick vacuum",
               "dustbuster", "vacuum cleaner", "vacuum"),
    "air_duster": ("에어건", "에어 건", "에어더스터", "에어 더스터", "에어블로워", "에어 블로워", "air duster", "air blower",
                   "electric duster", "compressed air"),
    "lint_remover": ("보풀제거기", "보풀 제거기", "보풀", "lint remover", "fabric shaver", "sweater shaver", "lint shaver"),
    "lint_roller": ("돌돌이", "테이프클리너", "테이프 클리너", "lint roller", "pet hair roller"),
    "steamer": ("스팀다리미", "스팀 다리미", "핸디 스티머", "garment steamer", "clothes steamer", "steam iron"),
    "window_cleaner": ("창문닦이", "창문 닦이", "유리창 청소", "window cleaner", "window robot", "window vacuum", "squeegee", "스퀴지"),
    "humidifier": ("가습기", "humidifier"),
    "dehumidifier": ("제습기", "dehumidifier"),
    "fan": ("선풍기", "서큘레이터", "넥밴드 선풍기", "neck fan", "desk fan", "circulator", "mini fan", "fan"),
    "heater": ("히터", "온풍기", "전기난로", "heater"),
    "chopper": ("다지기", "야채 다지기", "chopper", "food processor", "garlic press", "마늘 다지기"),
    "slicer": ("채칼", "슬라이서", "mandoline", "slicer", "peeler", "필러"),
    "blender": ("블렌더", "믹서기", "blender"),
    "label_printer": ("라벨프린터", "라벨 프린터", "라벨기", "label printer", "label maker"),
    "photo_printer": ("포토프린터", "포토 프린터", "photo printer"),
}
# 겹치지 않아도 같은 물건으로 보는 짝 (없으면 비움 — 늘릴 때만)
COMPATIBLE_TYPE_PAIRS: frozenset[frozenset[str]] = frozenset({
    frozenset({"chopper", "blender"}),
})
_TYPE_CUES_SORTED: tuple[tuple[str, str, bool], ...] = tuple(sorted(
    ((cue.lower(), t, bool(re.fullmatch(r"[a-z0-9 \-]+", cue.lower()))) for t, cues in PRODUCT_TYPE_CUES.items() for cue in cues),
    key=lambda x: -len(x[0].replace(" ", "")),
))
TYPE_LABELS: dict[str, str] = {
    "robot_vacuum": "로봇청소기", "mop_scrubber": "물걸레·바닥 세정기", "cleaning_brush": "청소솔", "vacuum": "청소기(진공)",
    "air_duster": "에어건", "lint_remover": "보풀제거기", "lint_roller": "돌돌이", "steamer": "스팀다리미",
    "window_cleaner": "창문닦이", "humidifier": "가습기", "dehumidifier": "제습기", "fan": "선풍기", "heater": "히터",
    "chopper": "다지기", "slicer": "채칼", "blender": "블렌더", "label_printer": "라벨프린터", "photo_printer": "포토프린터",
}


def product_types(text: Any) -> frozenset[str]:
    """글에서 물건 종류 묶음을 뽑는다 (긴 낱말 먼저 · 찾은 자리는 지움). 영어는 낱말 경계로, 한글은 띄어쓰기 무시."""
    low = re.sub(r"\s+", " ", str(text or "")).lower()
    if not low.strip():
        return frozenset()
    eng = f" {low} "
    kor = low.replace(" ", "")
    found: set[str] = set()
    for cue, t, is_eng in _TYPE_CUES_SORTED:
        if is_eng:
            pat = re.compile(r"(?<![a-z0-9])" + r"[\s\-]*".join(re.escape(w) for w in re.split(r"[\s\-]+", cue)) + r"(?:s|es|ers?|ing)?(?![a-z0-9])")
            if pat.search(eng):
                found.add(t)
                eng = pat.sub(" ", eng)
        else:
            c = cue.replace(" ", "")
            if c in kor:
                found.add(t)
                kor = kor.replace(c, "|")
    return frozenset(found)


def video_types(video_title: Any, video_desc: Any = "", video_kw: Any = "") -> frozenset[str]:
    """영상의 물건 종류 — 제목 먼저 (설명은 해시태그가 섞여 제목에서 못 잡을 때만, 그다음 검색어)."""
    return product_types(video_title) or product_types(video_desc) or product_types(video_kw)


def types_mismatch(video_title: Any, product_text: Any, video_desc: Any = "", video_kw: Any = "") -> tuple[str, str] | None:
    """영상·상품 둘 다 물건 종류가 잡혔는데 하나도 안 겹치면 (영상 종류, 상품 종류) 이름 — 아니면 None (모르면 막지 않음)."""
    vt, pt = video_types(video_title, video_desc, video_kw), product_types(product_text)
    if not vt or not pt or vt & pt:
        return None
    if any(frozenset({a, b}) in COMPATIBLE_TYPE_PAIRS for a in vt for b in pt):
        return None
    name = lambda ts: "·".join(TYPE_LABELS.get(t, t) for t in sorted(ts))  # noqa: E731
    return name(vt), name(pt)


# ---------------------------------------------------------------- 출처 채널 (주인 12/28 22:4x)
# 남의 영상 다시 올림·모음·되파는 가게(…solution·…mart·gadget store) 같은 채널 이름이면 뺀다 (공식 브랜드 채널은 예외).
LOW_TRUST_CHANNEL_RE = re.compile(
    r"solutions?|(?<![a-z])mart(?![a-z])|gadgets?\s*(?:store|shop|world|zone|hub|point|bazaar|corner|house)|"
    r"(?<![a-z])(?:store|shop|shopping|kart|bazaar|mall|traders?|enterprises?|wholesale|deals?)(?![a-z])|"
    r"re[\s-]?uploads?|compilations?|viral\s*(?:videos?|clips?|products?|gadgets?)|trending|"
    r"(?:amazing|smart|cool|useful|top|best|new)\s*(?:gadgets?|products?|items?)|(?<![a-z])finds(?![a-z])|"
    r"(?<![a-z])hacks?(?![a-z])|life\s*hacks?|도매|땡처리|구매대행|해외직구|모음",
    re.IGNORECASE,
)
_CHANNEL_GENERIC_WORDS = frozenset({
    "official", "officials", "channel", "global", "korea", "korean", "japan", "store", "shop", "tv", "the", "and", "home",
    "life", "living", "kitchen", "clean", "cleaning", "studio", "media", "daily", "review", "reviews", "shorts", "video",
    "videos", "world", "brand", "inc", "ltd", "co", "kr", "us", "uk", "공식", "채널", "스토어",
})


def _fmt_subs(n: int | None) -> str:
    if n is None:
        return "구독자 모름"
    if n >= 10_000:
        return f"구독자 {n / 10_000:.1f}만".replace(".0만", "만")
    return f"구독자 {n:,}"


# 알려진 브랜드의 한글·영문 이름 (채널은 영문, 쿠팡 상품명은 한글인 때가 많음)
_BRAND_ALIASES: dict[str, str] = {
    "philips": "필립스", "dyson": "다이슨", "xiaomi": "샤오미", "braun": "브라운", "tefal": "테팔", "oxo": "옥소",
    "brita": "브리타", "anker": "앤커", "belkin": "벨킨", "ugreen": "유그린", "logitech": "로지텍", "muji": "무인양품",
    "ikea": "이케아", "samsung": "삼성", "bosch": "보쉬", "karcher": "카처", "stanley": "스탠리", "thermos": "써모스",
    "ninja": "닌자", "cuisinart": "쿠진아트", "hario": "하리오", "electrolux": "일렉트로룩스", "roborock": "로보락",
    "dreame": "드리미", "josephjoseph": "조셉조셉", "lenox": "레녹스", "lg": "엘지", "tineco": "티네코", "bissell": "비셀",
    "shark": "샤크", "eufy": "유피", "lockandlock": "락앤락", "locknlock": "락앤락",
}


def channel_is_official(channel_name: str, product_title: str = "", brand: str = "") -> str:
    """채널 이름이 상품 브랜드와 맞으면 그 브랜드 이름 ('' = 모름). 알려진 브랜드 표기가 채널 이름에 있어도 맞음으로 봄."""
    ch = re.sub(r"\s+", " ", str(channel_name or "")).strip().lower()
    if not ch:
        return ""
    ch_comp = re.sub(r"[^0-9a-z가-힣]", "", ch)
    if brand:
        b = re.sub(r"[^0-9a-z가-힣]", "", str(brand).lower())
        if len(b) >= 2 and b in ch_comp:
            return str(brand)
    p_comp = re.sub(r"[^0-9a-z가-힣]", "", str(product_title or "").lower())
    for tok in re.findall(r"[a-z][a-z0-9]{2,}|[가-힣]{2,}", ch):
        if tok in _CHANNEL_GENERIC_WORDS:
            continue
        if p_comp and tok in p_comp:
            return tok
    for en, ko in _BRAND_ALIASES.items():
        if len(en) >= 3 and en in ch_comp and (not p_comp or ko in p_comp or en in p_comp):
            return en
    m = _KNOWN_BRANDS_RE.search(ch)
    if m and (not p_comp or re.sub(r"[^0-9a-z가-힣]", "", m.group(0).lower()) in p_comp):
        return m.group(0).strip()
    return ""


# ---------------------------------------------------------------- 원본 영상 쓸 권리 (쇼츠 약속 v2 · 12/29 — source_rights {kind, note})
# 자동 발행 되는 종류: 스톡 라이선스(Mixkit·Pexels 무료 라이선스 등)·우리 영상·브랜드 허락·만든 사람 허락·CC 라이선스.
# 뒤 셋은 허락 근거 note 가 비면 안 됨. official_public(공식 채널 공개 영상 — 허락 증거 없음)·빈 값 = 자동 발행 절대 안 함(미리보기만).
RIGHTS_AUTO_KINDS: tuple[str, ...] = ("stock_license", "own_footage", "brand_authorized", "creator_permission", "cc_license")
RIGHTS_NOTE_KINDS: tuple[str, ...] = ("brand_authorized", "creator_permission", "cc_license")
RIGHTS_OFFICIAL_PUBLIC = "official_public"
RIGHTS_KINDS: tuple[str, ...] = (*RIGHTS_AUTO_KINDS, RIGHTS_OFFICIAL_PUBLIC)
RIGHTS_OFFICIAL_NOTE = "공식 채널 공개 영상 — 허락 증거 없음"
STOCK_LICENSES: dict[str, str] = {
    "pexels_commercial_free": "Pexels License (상업 무료)", "pixabay_commercial_free": "Pixabay Content License (상업 무료)",
    "mixkit_free": "Mixkit Free License",
}


def _cand_is_official(cand: dict[str, Any]) -> bool:
    deal = cand.get("deal") if isinstance(cand.get("deal"), dict) else {}
    facts = ((cand.get("pick") or {}).get("facts") or {}) if isinstance(cand.get("pick"), dict) else {}
    name = str(cand.get("channel_title") or cand.get("source_credit") or "")
    return bool(channel_is_official(name, str(deal.get("title") or ""), str(facts.get("brand") or "")))


def source_rights(cand: dict[str, Any] | None) -> dict[str, str]:
    """후보의 원본 영상 권리 {kind, note}. 후보에 근거가 적혀 있으면(source_rights — 스톡·판매자 제공 영상 등) 그것,
    없으면 유튜브 공식 채널 = official_public, 그 밖 = 빈 값. 근거를 지어내지 않는다."""
    if not isinstance(cand, dict):
        return {"kind": "", "note": ""}
    raw = cand.get("source_rights")
    if isinstance(raw, dict):
        kind = str(raw.get("kind") or "").strip()
        note = re.sub(r"\s+", " ", str(raw.get("note") or "")).strip()[:200]
        if kind in RIGHTS_KINDS:
            return {"kind": kind, "note": note}
    lic = str(cand.get("license") or "").strip().lower()
    if lic in STOCK_LICENSES:  # 이미 있는 스톡 받기 길(reel_finder.fetch_stock_videos)이 적어 둔 라이선스
        return {"kind": "stock_license", "note": STOCK_LICENSES[lic]}
    if _cand_is_official(cand):
        return {"kind": RIGHTS_OFFICIAL_PUBLIC, "note": RIGHTS_OFFICIAL_NOTE}
    return {"kind": "", "note": ""}


def rights_auto_ok(rights: dict[str, Any] | None) -> tuple[bool, str]:
    """이 권리로 자동 발행해도 되나 → (됨, 안 되는 까닭)."""
    r = rights if isinstance(rights, dict) else {}
    kind, note = str(r.get("kind") or "").strip(), str(r.get("note") or "").strip()
    if not kind:
        return False, "원본 영상 권리 모름"
    if kind == RIGHTS_OFFICIAL_PUBLIC:
        return False, "공식 채널 공개 영상(허락 증거 없음) — 미리보기만"
    if kind not in RIGHTS_AUTO_KINDS:
        return False, f"원본 영상 권리 종류 모름({kind[:20]})"
    if kind in RIGHTS_NOTE_KINDS and not note:
        return False, f"{kind} 허락 근거(note) 없음"
    return True, ""


def rights_tier(cand: dict[str, Any] | None) -> int:
    """순위 — 0: 허락·라이선스 있는 영상 · 1: 공식 채널 공개 영상 · 2: 모름 (작을수록 먼저)."""
    r = source_rights(cand)
    if rights_auto_ok(r)[0]:
        return 0
    return 1 if r["kind"] == RIGHTS_OFFICIAL_PUBLIC else 2


def source_check(cand: dict[str, Any], cfg: dict[str, Any] | None = None, *, product_title: str = "",
                 brand: str = "") -> tuple[bool | None, str, str, float]:
    """출처 채널 → (ok, 표 글, 뺄 까닭 또는 '', 가점). ok: True(공식·설정 국가) · False(신뢰 낮음·설정 밖) · None(모름)."""
    c = _cfg(cfg)
    if str(cand.get("platform") or "youtube") == "instagram":
        return None, "인스타 공개 릴스 — 원본 열어 출처 확인", "", 0.0
    name = _txt(cand.get("channel_title"), cand.get("source_credit")).strip()
    country = str(cand.get("channel_country") or "").strip().upper()
    subs = _int_or_none(cand.get("channel_subs"))
    official = channel_is_official(name, product_title, brand)
    where = " · ".join(x for x in (f"채널 국가 {country}" if country else "채널 국가 모름", _fmt_subs(subs)) if x)
    if official:
        return True, f"공식 채널 같음(브랜드 {official}) · {where}", "", 10.0
    m = LOW_TRUST_CHANNEL_RE.search(name)
    if m:
        bad = m.group(0).strip()
        return False, f"믿기 어려운 채널 이름('{bad}') · {where}", f"출처 채널 신뢰 낮음('{bad}' — 공식·신뢰 채널만)", 0.0
    allow = _countries(c)
    if country:
        if not allow or country in allow:
            bonus = 8.0 + (2.0 if (subs or 0) >= 100_000 else 0.0)
            return True, f"{where} (공식·신뢰 채널 우선 — 국가 설정 안)", "", bonus
        why = f"출처 채널 국가 설정 밖({country} — 공식·신뢰 채널 우선)" if c.get("source_country_strict", True) else ""
        return False, f"{where} (국가 설정 밖)", why, 0.0
    min_subs = int(c.get("source_min_subs") or 0)
    if subs is not None and min_subs and subs < min_subs:
        return False, f"{where} — 작은 채널", f"출처 채널 정보 부족(국가 모름 · {_fmt_subs(subs)})", 0.0
    return None, f"{where} — 원본 열어 출처 확인", "", 0.0


def channel_text(cand: dict[str, Any]) -> str:
    """후보 표 한 줄 — '채널 국가 US · 구독자 12.3만' (인스타는 '')."""
    if str(cand.get("platform") or "youtube") == "instagram":
        return ""
    country = str(cand.get("channel_country") or "").strip().upper()
    return f"{'채널 국가 ' + country if country else '채널 국가 모름'} · {_fmt_subs(_int_or_none(cand.get('channel_subs')))}"


def source_drop_reason(video: dict[str, Any], cfg: dict[str, Any] | None = None) -> str:
    """후보 찾기 앞단 — 쿠팡 검색·LLM 을 쓰기 전에 믿기 어려운 출처 영상은 뺀다 (상품을 모르니 공식 판정은 알려진 브랜드만)."""
    ok, _text, why, _bonus = source_check(video, cfg)
    return why if ok is False else ""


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

    # 앞 3초 '불편 → 해결' (주인 12/30 — 글에서 본 신호 · 가산만)
    hook, hook_bonus = hook_check(cand)
    score += hook_bonus
    # 신박함 먼저 · '예쁜 영상'만이면 감점 (주인 12/30)
    m_novel = _NOVEL_RE.search(blob_all)
    if m_novel:
        score += NOVEL_BONUS
        flags.append(f"신박 신호('{m_novel.group(0).strip()}')")
    m_pretty = _PRETTY_RE.search(_txt(blob_video, channel))
    if m_pretty:
        pw = m_pretty.group(0).strip()
        solves = bool(_PROBLEM_RE.search(blob_all) or hook.get("ok") or _HOOK_FIX_RE.search(blob_video))
        if solves or m_novel:
            score -= PRETTY_MIXED_PENALTY
            flags.append(f"예쁜 영상 낱말('{pw}') — 감점 조금")
        else:
            score -= PRETTY_ONLY_PENALTY
            flags.append(f"예쁜 영상('{pw}')만 — 불편 해결·신박 신호 없음, 감점")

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

    # 영상·상품 물건 종류 (주인 12/28 22:4x — 핸드 청소기 상품 ↔ 바닥 물걸레 기계 영상)
    mm = types_mismatch(vtitle, title, vdesc, kw)
    if mm:
        excluded.insert(0, f"영상·상품 물건 다름(영상 {mm[0]} ↔ 상품 {mm[1]})")
    match = match_check(vtitle, title, vdesc, kw)  # 판정 근거 (후보 행에 남김 — 12/30)
    b_why = blocked_source_why(cand)
    if b_why:
        excluded.insert(0, f"원본 영상 제외 목록: {b_why}")

    # 출처 채널 — 공식·신뢰 채널 우선 (국가 설정)
    s_ok, s_text, s_why, s_bonus = source_check(cand, c, product_title=title, brand=brand)
    if s_why:
        excluded.append(s_why)
    score += s_bonus
    c_source = _check(s_ok, s_text)

    # 종류 가점 (전후가 보이는 생활 갈래)
    if cat in GOOD_CATEGORIES:
        score += 5.0

    # 바이럴 점수 조금 (0~100 → 0~10)
    score += max(0.0, min(10.0, float(cand.get("score") or 0) / 10.0))

    score = round(max(0.0, min(100.0, score)), 1)
    ok = not excluded and score >= MIN_TABLE_SCORE
    if not excluded and score < MIN_TABLE_SCORE:
        excluded.append(f"기준 점수 낮음({score:.0f} < {MIN_TABLE_SCORE:.0f})")
    return {
        "ver": PICK_VER,
        "cfg": _cfg_sig(c),
        "score": score,
        "facts": {"review_count": rv, "rating": rt, "brand": brand, "is_rocket": bool(deal.get("is_rocket")),
                  "channel_country": str(cand.get("channel_country") or "").upper(),
                  "channel_subs": _int_or_none(cand.get("channel_subs"))},
        "ok": ok,
        "excluded": excluded,
        "flags": flags,
        # 12/30 — 후보 행 근거: 영상 속 물건 = 연결 상품 (어긋나면 위 excluded 로 탈락) · 앞 3초 '불편→해결' (가산만)
        "match": match,
        "hook": hook,
        "checks": {
            "problem": c_problem,
            "verified": c_verified,
            "wow": c_wow,
            "trust": c_trust,
            "price": c_price,
            "video": c_video,
            "source": c_source,
            # 다른 큰 계정이 최근 다뤘는지 — 알 길이 없음 (벤치마크 12/28: 모르면 건너뜀 → 표에 '모름')
            "fresh": _check(None, "다른 큰 계정이 최근 다뤘는지는 못 봄 — 원본 열어 확인"),
        },
    }


def _channel_changed(c: dict[str, Any], pk: dict[str, Any]) -> bool:
    """채널 국가·구독자가 나중에 채워졌으면(옛 후보) 다시 매긴다."""
    f = pk.get("facts") if isinstance(pk.get("facts"), dict) else {}
    return (str(c.get("channel_country") or "").upper() != str(f.get("channel_country") or "")
            or _int_or_none(c.get("channel_subs")) != f.get("channel_subs"))


def annotate(cands: list[dict[str, Any]], cfg: dict[str, Any] | None = None, *, reels: list[dict[str, Any]] | None = None,
             now: datetime | None = None) -> bool:
    """pick 이 없거나 옛 판이면 새로 매긴다. pick_state 가 없으면 'table'(기준 통과) 또는 'excluded'.
    주인이 정한 것(approved·skipped)은 그대로. 바뀐 게 있으면 True.
    reels(우리 릴스 기록)를 주면 같은 출처 계정 되풀이(최근 14일 1편 — 12/30)를 다시 보고 repeat_block 을 적거나 지운다
    (안 주면 전에 적힌 repeat_block 그대로)."""
    if not GATE_ENABLED:
        return False
    changed = False
    full = _cfg(cfg)
    sig = _cfg_sig(full)
    for c in cands:
        if not isinstance(c, dict) or c.get("status") == "waiting":
            continue
        pk = c.get("pick")
        if not isinstance(pk, dict) or int(pk.get("ver") or 0) != PICK_VER or pk.get("cfg") != sig or _channel_changed(c, pk):
            c["pick"] = evaluate(c, cfg)
            changed = True
        st = c.get("pick_state")
        if blocked_source_why(c):  # 제외 목록 영상은 주인·자동 OK 가 있어도 표에서 뺀다 (옛 판 pick 도)
            if c["pick"].get("ok") or st != STATE_EXCLUDED:
                c["pick"] = evaluate(c, cfg)
                c["pick_state"] = STATE_EXCLUDED
                changed = True
            continue
        if reels is not None:
            rb = repeat_source_why(c, reels, full, now=now)
            if rb != str(c.get("repeat_block") or ""):
                if rb:
                    c["repeat_block"] = rb
                else:
                    c.pop("repeat_block", None)
                changed = True
        if st in (STATE_APPROVED, STATE_SKIPPED):
            continue
        want = STATE_TABLE if c["pick"].get("ok") and not c.get("repeat_block") else STATE_EXCLUDED
        if st != want:
            c["pick_state"] = want
            changed = True
    return changed


def gate_ok(cand: dict[str, Any] | None) -> bool:
    """이 후보로 릴스를 만들어도 되나 — 주인이 OK 한 후보만.
    pick_state 가 아직 없는 옛 후보(새 기준을 안 본 것)는 상태 화면을 열 때 매겨지므로, 매겨진 뒤에는 OK 가 있어야 한다."""
    if not isinstance(cand, dict):
        return False
    if blocked_source_why(cand):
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


def record_approval(db: Any, cand: dict[str, Any], *, now: datetime | None = None, tz_name: str = "Asia/Seoul",
                    by: str = "owner") -> None:
    items = _load_approvals(db)
    at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    items.append({
        "id": str(cand.get("id") or ""),
        "week": week_key(now, tz_name),
        "at": at,
        "title": str((cand.get("deal") or {}).get("title") or cand.get("title") or "")[:60],
        **({"by": by} if by != "owner" else {}),  # 12/29 완전 자동: 'auto'
    })
    db.kv_set(KV_APPROVALS, json.dumps(items[-APPROVALS_KEEP:], ensure_ascii=False))


def drop_approval(db: Any, cand_id: str) -> bool:
    """자동 OK 한 후보가 만들기·검사에서 떨어지면 그 OK 를 거둔다 (한 주 상한을 쓰지 않게 — 12/29 완전 자동)."""
    items = _load_approvals(db)
    keep = [x for x in items if str(x.get("id") or "") != str(cand_id)]
    if len(keep) == len(items):
        return False
    db.kv_set(KV_APPROVALS, json.dumps(keep, ensure_ascii=False))
    return True


def approvals_on_day(db: Any, *, now: datetime | None = None, tz_name: str = "Asia/Seoul") -> list[dict[str, Any]]:
    """오늘(앱 시간대) OK 한 기록."""
    tz = ZoneInfo(tz_name)
    today = (now or datetime.now(UTC)).astimezone(tz).date()
    out: list[dict[str, Any]] = []
    for x in _load_approvals(db):
        try:
            if datetime.fromisoformat(str(x.get("at") or "").replace("Z", "+00:00")).astimezone(tz).date() == today:
                out.append(x)
        except ValueError:
            continue
    return out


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
            if pk.get("ok") and c.get("repeat_block"):
                whys = [c["repeat_block"]]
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
            "channel_country": str(c.get("channel_country") or "").upper(),
            "channel_subs": _int_or_none(c.get("channel_subs")),
            "channel_text": channel_text(c),
            "source_url": str(c.get("source_url") or ""),
            "platform": str(c.get("platform") or "youtube"),
            "checks": pk.get("checks") or {},
            "facts": pk.get("facts") or {},
            "flags": list(pk.get("flags") or []),
            "status": str(c.get("status") or ""),
            "match": pk.get("match") if isinstance(pk.get("match"), dict) else None,   # 12/30 영상 물건 = 상품 근거
            "hook": pk.get("hook") if isinstance(pk.get("hook"), dict) else None,      # 12/30 앞 3초 '불편→해결'
            "repeat_block": str(c.get("repeat_block") or ""),
        })
        rows[-1]["ok_n"] = sum(1 for v in rows[-1]["checks"].values() if isinstance(v, dict) and v.get("ok") is True)
        rows[-1]["rights_kind"] = source_rights(c)["kind"]
        rows[-1]["rights_tier"] = rights_tier(c)
    # 허락·라이선스 있는 영상 먼저 (12/29 쇼츠 약속 v2) → ✓ 가 많은 후보 → 점수 — 12/28
    rows.sort(key=lambda r: (0 if r["state"] == STATE_APPROVED else 1, r["rights_tier"], -r["ok_n"], -r["score"]))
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
            "⑥ 깨끗한 공식·사용 영상 (효과음·남의 자막 많으면 탈락) · 공식·신뢰 채널 우선 (국가 설정) · 영상 속 물건 = 쿠팡 상품",
        ],
        # 주인 12/30 — 쇼핑 릴스 원본 = 실제 그 상품을 쓰는 영상을 퍼와 우리 자막·효과 (스톡·AI 영상 금지)
        "criteria_1230": (
            f"+ 앞 3초 '불편→해결' 가점 · 신박함 먼저('예쁜 영상'만이면 감점) · 영상 속 물건 ≠ 상품이면 탈락 · "
            f"같은 출처 계정은 {int(c['repeat_source_days'])}일에 {int(c['repeat_source_max'])}편까지 · 브랜드·판매자 공식 영상 먼저"
        ),
    }
