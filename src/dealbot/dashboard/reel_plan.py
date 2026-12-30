"""딜 릴스 '시험안 장면표' — 주인이 새 기준 후보 표에서 OK 하면 만들기 전에 먼저 보여 줄 장면표 (주인 12/28).

주인 12/28: "유사한 채널을 인스타에서 찾아서 분석해서, 퀄리티 좋게 진행해보자" → 벤치마크
ops-board `ig_shopping_reels_bench_1228.md` 의 두 틀을 그대로 장면표로 만든다.

  (1) single — 상품 하나 6~15초: 첫 1.5초 결과(전후) 장면 · 내레이션 없음 · 차분한 BGM(원본 소리 끔) ·
      한 줄씩 짧은 사실 글(크기·재질·후기 수·평점은 확인된 것만) · 믿음 카드 · 끝 CTA('링크' 댓글 → DM, 팔로우 조건 없음) ·
      처음부터 끝까지 위쪽 '광고' 띠 + 캡션 첫 줄 광고 고지.
  (2) pack3 — 상품 셋 25~30초: 숫자 3이 든 제목 → 상품마다 '불편 컷 + 해결 컷' → 끝 가격·상품 정보.
      주인이 OK 한 상품 셋이 모두 깨끗한 영상(⑥ 영상 ✓)일 때만. 하나라도 아니면 single.

장면표 = 장면마다 {시간, 원본 영상 구간 제안(시작·끝 초 — 알 때만), 화면 글(한 줄 14자 안), 소리}
       + 캡션 초안(벤치 3-4 일곱 칸 순서 · 첫 줄 광고) + DM 초안(주인 레퍼럴 링크 자리 — 실제 링크는 보낼 때 기존 코드가 넣음)
       + 해시태그 5~8개.

규칙:
  - 틀(템플릿)로만 만든다 — AI 요청 없음 (Claude API 크레딧 없음 · 바깥 요청 0).
  - 안 쓰는 말: 최저가·역대급·품절 임박·모르면 손해·인생템·무조건·대박·써 본 척 → 모든 글에서 지움(scrub) + 시험으로 고정.
  - 숫자(후기 수·평점)는 기준 ② 가 ✓(확인됨)일 때만 싣는다. 모르면 싣지 않는다 (지어내지 않음).
  - 한 주 OK 3개·OK 문은 그대로 (reel_pick) — 이 모듈은 OK 한 후보에만 장면표를 만든다.
  - '이대로 제작 부탁' → 상태 requested + kv 줄(dealreel:plan_requests — 쇼츠 총괄이 읽음) + 보드에 붙일 한 줄.
    그 후보를 '서버로 받기' 하면 쇼츠 서버 요청에 storyboard 칸으로 같이 간다 (쇼츠 서버는 모르는 칸을 무시 — 옛 판 그대로 돎).

저장: kv 두 칸 (dealreel:plans · dealreel:plan_requests). 후보 목록(reel_finder)은 건드리지 않는다.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

from dealbot.dashboard import reel_copy, reel_pick

PLAN_VER = 2  # 2: 12/29 쇼츠 약속 v2 — 쇼츠 서버로는 storyboard ver 2(역할·글·상품·원본 구간)를 보냄 · 모음 원본 비율 50% 아래
KV_PLANS = "dealreel:plans"
KV_REQUESTS = "dealreel:plan_requests"
PLANS_KEEP = 40
REQUESTS_KEEP = 30

FORMAT_SINGLE = "single"
FORMAT_PACK = "pack3"
SINGLE_RANGE = (12.0, 15.0)   # 쇼츠 약속 v2 (12/29): 상품 하나 12~15초 · 모음 25~30초 — 실제 컷 길이는 쇼츠 서버가 정함
PACK_RANGE = (25.0, 30.0)
TEXT_MAX = 14          # 화면 글 한 줄 (벤치 3-4 '14자 안팎')
CLIP_MAX_SEC = 4.0     # 원본 한 번에 4초 아래 (12/14 원칙)
PACK_CLIP_SEC = 2.0    # 모음 원본 한 컷 (상품당 불편+해결 2컷 × 3 = 12초 — 가장 짧은 모음 25초의 절반 아래 · 12/14 원본 50% 원칙)
PACK_CLIP_SHARE_MAX = 0.5
SB_VER = 2             # 쇼츠 약속 v2 storyboard
SB_TEXT_MAX = 16       # 쇼츠 약속 v2: 화면 글 한 줄 16자 안 (넘으면 쇼츠 서버 400)
SB_ROLES: tuple[str, ...] = ("title", "pain", "use", "result", "angle", "name", "fact", "trust")
SB_CLIP_ROLES: tuple[str, ...] = ("pain", "use", "result", "angle")
HASHTAGS_MIN, HASHTAGS_MAX = 5, 8
AD_LABEL = "광고"
AUDIO_BGM = "원본 소리 끔 · 차분한 BGM (내레이션 없음)"
LINK_PLACEHOLDER = "{주인 레퍼럴 링크}"
CTA_TEXT = "댓글 '링크' → DM"
CTA_SUB = "팔로우 안 해도 돼요"
PRICE_NOTE = "가격은 바뀔 수 있어요"
PRICE_BAND_TAIL = "(바뀔 수 있어요)"  # 믿음 카드 'N만원대(바뀔 수 있어요)' (주인 12/30 R5)
STATE_DRAFT = "draft"
STATE_REQUESTED = "requested"

# 벤치 3-3 '안 쓰는 말' + 써 본 척 (주인 12/24·12/28)
BANNED_WORDS: tuple[str, ...] = (
    "최저가", "역대급", "품절 임박", "품절임박", "모르면 손해", "인생템", "무조건", "대박", "끝판왕", "마감 임박",
    "제가 써", "직접 써", "써 봤", "써봤", "사용해 봤", "사용해봤", "내돈내산",
)
_BANNED_RE = re.compile("|".join(re.escape(w).replace(r"\ ", r"\s*") for w in BANNED_WORDS))

# 문제 낱말 → 결과·불편 짧은 글 (사실 꼴 — 효과 주장·써 본 척 없음)
_PROBLEM_WORDS: tuple[tuple[str, str], ...] = (
    (r"물때|stain|mold|mould|곰팡이", "물때"),
    (r"기름때|찌든\s*때", "기름때"),
    (r"얼룩", "얼룩"),
    (r"먼지|dust", "먼지"),
    (r"머리카락|털\s*제거|pet\s+hair", "머리카락"),
    (r"냄새|악취|odou?r|smell", "냄새"),
    (r"엉킴|엉키|꼬임|꼬이|tangle", "엉킴"),
    (r"보풀|lint", "보풀"),
    (r"막힘|막히|배수구|clog", "막힘"),
    (r"결로|김\s*서림|습기|fog", "습기"),
    (r"흘림|흘리|넘침|spill|leak", "흘림"),
    (r"어수선|지저분|자리\s*차지|clutter|mess", "자리 차지"),
    (r"미끄럼|미끄러", "미끄럼"),
    (r"정전기|static", "정전기"),
    (r"손목|허리", "손목 부담"),
    (r"분실|잃어버|lost", "잃어버림"),
)
_CATEGORY_PLACE = {
    "kitchen": "주방", "cleaning": "청소", "storage": "정리", "bath": "욕실", "lighting": "조명",
    "climate": "겨울", "tech": "책상", "car": "차량",
}
_CATEGORY_TAG = {
    "kitchen": "주방용품", "cleaning": "청소템", "storage": "정리템", "bath": "욕실용품", "lighting": "조명",
    "climate": "겨울준비", "tech": "데스크템", "car": "차량용품",
}
_FOR_WHOM = {
    "kitchen": ("주방 정리가 고민인 분", "자취 주방"),
    "cleaning": ("청소 시간이 아까운 분", "물때 잦은 집"),
    "storage": ("수납이 모자란 집", "좁은 방 정리"),
    "bath": ("욕실 청소가 귀찮은 분", "물때 잦은 욕실"),
    "lighting": ("어두운 곳이 불편한 분", "현관·옷장"),
    "climate": ("겨울 준비하는 집", "결로·습기 고민"),
    "tech": ("책상이 어수선한 분", "선 정리 고민"),
    "car": ("차 안 정리가 고민인 분", "장거리 운전"),
}
_MATERIAL_RE = re.compile(r"스테인리스|스텐|실리콘|원목|대나무|유리|세라믹|알루미늄|극세사|면\s*100|PP|ABS|TPU|PET|황동|무쇠")
_SIZE_RE = re.compile(r"(?<![0-9.])(\d{1,4}(?:\.\d)?)\s*(cm|mm|m|L|ml|mL|리터|인치)(?![A-Za-z가-힣])")
_COUNT_RE = re.compile(r"(?<![0-9.,])(\d{1,3})\s*(개입|개|팩|매|롤|세트)(?![가-힣])")


# ---------------------------------------------------------------- 글 도우미
def scrub(text: Any) -> str:
    """안 쓰는 말을 지우고 빈칸을 정리."""
    t = _BANNED_RE.sub("", str(text or ""))
    return re.sub(r"[ \t]{2,}", " ", t).strip(" ,·")


def has_banned(text: Any) -> bool:
    return bool(_BANNED_RE.search(str(text or "")))


def fit(text: Any, limit: int = TEXT_MAX) -> str:
    """화면 글 한 줄 — 안 쓰는 말 지우고 낱말 사이에서 limit 자 안으로 (넘치면 '…' 없이 자름 — 화면 글은 짧게)."""
    t = " ".join(scrub(text).split())
    if len(t) <= limit:
        return t
    cut = t[:limit]
    if t[limit] != " " and " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,·-/→")


def _blob(cand: dict[str, Any]) -> str:
    deal = cand.get("deal") if isinstance(cand.get("deal"), dict) else {}
    return " ".join(str(x or "") for x in (deal.get("title"), cand.get("keyword"), cand.get("title"), cand.get("description")))


def problem_word(cand: dict[str, Any]) -> str:
    blob = _blob(cand)
    for pat, word in _PROBLEM_WORDS:
        if re.search(pat, blob, re.IGNORECASE):
            return word
    return ""


def thing_name(cand: dict[str, Any]) -> str:
    """물건 이름 짧게 — 상품명 물건 낱말 → 검색어 끝 낱말 → 상품명 앞 낱말."""
    deal = cand.get("deal") if isinstance(cand.get("deal"), dict) else {}
    w = reel_copy.thing_word(deal.get("title"))
    if w:
        return w
    toks = re.findall(r"[가-힣]{2,6}", str(cand.get("keyword") or ""))
    if toks:
        return toks[-1]
    toks = re.findall(r"[가-힣]{2,6}", str(deal.get("title") or ""))
    return toks[-1] if toks else "이 물건"


def facts_of(cand: dict[str, Any]) -> dict[str, Any]:
    """확인된 사실만 — 후기 수·평점은 기준 ② 가 ✓ 일 때만, 브랜드는 기준 ④ 가 찾은 것만, 크기·재질·개수는 상품명에 적힌 것만."""
    deal = cand.get("deal") if isinstance(cand.get("deal"), dict) else {}
    pk = cand.get("pick") if isinstance(cand.get("pick"), dict) else {}
    pf = pk.get("facts") if isinstance(pk.get("facts"), dict) else {}
    checks = pk.get("checks") if isinstance(pk.get("checks"), dict) else {}
    verified = (checks.get("verified") or {}).get("ok") is True
    title = str(deal.get("title") or "")
    out: dict[str, Any] = {"brand": scrub(pf.get("brand") or ""), "is_rocket": bool(pf.get("is_rocket") or deal.get("is_rocket"))}
    rv, rt = pf.get("review_count"), pf.get("rating")
    out["review_count"] = int(rv) if verified and isinstance(rv, (int, float)) and rv > 0 else None
    out["rating"] = float(rt) if verified and isinstance(rt, (int, float)) and rt > 0 else None
    m = _SIZE_RE.search(title)
    out["size"] = f"{m.group(1)}{m.group(2)}" if m else ""
    m = _MATERIAL_RE.search(title)
    out["material"] = m.group(0).replace("스텐", "스테인리스") if m else ""
    m = _COUNT_RE.search(title)
    out["count"] = f"{m.group(1)}{reel_copy._UNIT_NORM.get(m.group(2), m.group(2))}" if m else ""
    out["price"] = int(deal.get("price") or 0)
    # 가격 확인됨 = 기준 ③ 가격 칸이 ✓ (쿠팡 표시가가 1~7만 원 안으로 확인된 것) — 믿음 카드 'N만원대' 줄은 이때만 (주인 12/30 R5)
    out["price_ok"] = out["price"] > 0 and (checks.get("price") or {}).get("ok") is True
    return out


def is_clean_video(cand: dict[str, Any]) -> bool:
    """⑥ 영상이 ✓(공식·사용 영상 낱말)이고 받기 실패·폰에서 저장 표시가 없는 후보."""
    pk = cand.get("pick") if isinstance(cand.get("pick"), dict) else {}
    checks = pk.get("checks") or {}
    v = checks.get("video") or {}
    if v.get("ok") is not True:
        return False
    if (checks.get("source") or {}).get("ok") is False:   # ⑥ 출처 채널 ✗ (PICK_VER 4 — 되파는 가게·설정 밖 나라)
        return False
    if cand.get("status") in ("failed", "skipped", "waiting") or cand.get("manual_upload_needed"):
        return False
    return bool(cand.get("source_url") or cand.get("video_id"))


def _dur(cand: dict[str, Any]) -> float:
    try:
        d = float(cand.get("duration_sec") or 0)
    except (TypeError, ValueError):
        d = 0.0
    return d if 0 < d <= 600 else 0.0


def _given_segment(cand: dict[str, Any], kind: str) -> dict[str, Any] | None:
    """다른 모듈이 영상 구간을 찾아 두었으면 그것 (clip_segments: [{start, end, kind|label}])."""
    segs = cand.get("clip_segments") or cand.get("segments")
    if not isinstance(segs, list):
        return None
    for s in segs:
        if not isinstance(s, dict):
            continue
        k = str(s.get("kind") or s.get("label") or "")
        if k != kind:
            continue
        try:
            a, b = float(s.get("start")), float(s.get("end"))
        except (TypeError, ValueError):
            continue
        if 0 <= a < b:
            return {"start": round(a, 1), "end": round(min(b, a + CLIP_MAX_SEC - 0.1), 1), "note": "찾아 둔 구간"}
    return None


def clip_segment(cand: dict[str, Any], kind: str, length: float) -> dict[str, Any]:
    """원본 영상 구간 제안. kind: result(끝쪽 결과) · use(물건이 일하는 순간) · angle(다른 각도) · before(앞쪽 불편).
    영상 길이를 알면 시작·끝 초(추정 — 원본 보고 맞춤), 모르면 초 없이 안내만."""
    given = _given_segment(cand, kind)
    if given:
        return given
    length = min(float(length), CLIP_MAX_SEC - 0.1)
    d = _dur(cand)
    guide = {"result": "끝쪽 결과(후) 장면", "use": "물건이 일하는 순간", "angle": "다른 각도 사용 장면", "before": "앞쪽 불편(전) 장면"}[kind]
    if d < 3:
        return {"start": None, "end": None, "note": f"{guide} — 영상 길이 모름, 원본 보고 고름"}
    pos = {"result": max(0.0, d - length - 0.5), "use": d * 0.3, "angle": d * 0.55, "before": min(0.5, d * 0.05)}[kind]
    a = round(max(0.0, min(pos, d - length)), 1)
    return {"start": a, "end": round(min(d, a + length), 1), "note": f"{guide} (추정 — 원본 보고 맞춤)"}


def _shot(t0: float, t1: float, scene: str, text: list[str], *, clip: dict[str, Any] | None = None, audio: str = AUDIO_BGM) -> dict[str, Any]:
    return {
        "t0": round(t0, 1), "t1": round(t1, 1), "range": f"{t0:g}~{t1:g}초", "scene": scene,
        "clip": clip, "text": [fit(x) for x in text if fit(x)], "audio": audio,
    }


def _fact_lines(f: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if f.get("size"):
        lines.append(f"크기 {f['size']}")
    if f.get("material"):
        lines.append(f"{f['material']} 재질")
    if f.get("count"):
        lines.append(f"{f['count']} 구성")
    return lines


def price_band_line(f: dict[str, Any]) -> str:
    """믿음 카드 가격 한 줄 (주인 12/30 R5 — 리뷰 R5 '가격 N만원대(바뀔 수 있어요)'). 확인된 가격 숫자가 있을 때만, 아니면 빈 글.
    '최저가'·'역대가' 같은 말은 쓰지 않는다 — 'N만원대' 만. 화면 글 14자 안이라 '가격' 낱말은 뺀다 (예: '3만원대(바뀔 수 있어요)')."""
    price = int(f.get("price") or 0)
    if not f.get("price_ok") or price <= 0:
        return ""
    band = f"{price // 10000}만원대" if price >= 10000 else f"{max(1, price // 1000)}천원대"
    line = f"{band}{PRICE_BAND_TAIL}"
    return line if len(line) <= TEXT_MAX else f"가격 {band}"


def _trust_lines(f: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if f.get("review_count"):
        lines.append(f"후기 {int(f['review_count']):,}개")
    if f.get("rating"):
        lines.append(f"평점 {float(f['rating']):.1f}")
    band = price_band_line(f)
    if band:  # 확인된 가격이 있으면 브랜드보다 먼저 (믿음 카드 3줄 안)
        lines.append(band)
    if f.get("brand"):
        lines.append(f"브랜드 {f['brand']}")
    elif f.get("is_rocket"):
        lines.append("로켓배송")
    if not band:
        lines.append(PRICE_NOTE)
    return lines[:3]


# 다시 쓰기 — 같은 사실로 말만 바꿈 (변형 번호로 정해짐 · 무작위 아님)
_RESULT_TEXT = ("{p} 전 → 후", "{p}, 이렇게 끝나요", "결과부터 보세요")
_USE_TEXT = ("{t} 쓰는 모습", "{t} 이렇게 써요", "{t} 쓰는 순간")
_SUMMARY = ("{p} 고민엔 {t}", "{p} 때문에 번거로웠다면 {t}", "{t} — {p} 푸는 물건 하나")
_PACK_TITLE = ("{place} 고민 3가지 해결", "{place} 불편 3가지", "{place} 짜증 3가지 정리")


def _v(seq: tuple[str, ...], variant: int) -> str:
    return seq[variant % len(seq)]


# ---------------------------------------------------------------- 틀 (1) 상품 하나
def single_shots(cand: dict[str, Any], *, variant: int = 0) -> list[dict[str, Any]]:
    f = facts_of(cand)
    p, t = problem_word(cand), thing_name(cand)
    res_txt = _v(_RESULT_TEXT, variant).format(p=p, t=t) if p else "결과부터 보세요"
    use_txt = _v(_USE_TEXT, variant).format(p=p, t=t)
    facts = _fact_lines(f) or ([f"브랜드 {f['brand']}"] if f.get("brand") else [f"{t} 하나"])
    shots = [
        _shot(0.0, 1.5, "결과(전후) 장면 — 첫 화면에 다 된 모습", [res_txt], clip=clip_segment(cand, "result", 1.5)),
        _shot(1.5, 4.0, "'오' 장면 — 물건이 일하는 순간", [use_txt], clip=clip_segment(cand, "use", 2.5)),
        _shot(4.0, 6.0, "다른 각도 사용 장면", facts[:2], clip=clip_segment(cand, "angle", 2.0)),
        _shot(6.0, 9.0, "믿음 카드 (우리 카드 · 원본 영상 없음)", _trust_lines(f)),
        _shot(9.0, 12.5, "끝 CTA (계정 공통 끝 장면)", [CTA_TEXT, CTA_SUB]),
    ]
    return shots


# ---------------------------------------------------------------- 틀 (2) 상품 셋
def _pack_place(cands: list[dict[str, Any]]) -> str:
    cats = {str(c.get("video_category") or "").lower() for c in cands}
    if len(cats) == 1:
        return _CATEGORY_PLACE.get(next(iter(cats)), "생활")
    return "생활"


def pack_shots(cands: list[dict[str, Any]], *, variant: int = 0) -> list[dict[str, Any]]:
    place = _pack_place(cands)
    shots = [_shot(0.0, 2.0, "제목 카드 (숫자 3)", [_v(_PACK_TITLE, variant).format(place=place)])]
    t = 2.0
    for i, c in enumerate(cands[:3], start=1):
        p, name = problem_word(c), thing_name(c)
        f = facts_of(c)
        # 12/29: 원본 컷은 2초씩 (상품당 2컷) + 우리 이름 카드 — 원본 비율 50% 아래 (12/14 원칙 · 옛 판 18/27초 = 67%)
        shots.append(_shot(t, t + PACK_CLIP_SEC, f"{i}/3 불편 컷 — {name}", [f"{i}/3", f"{p} 번거로울 때" if p else f"{name} 필요할 때"],
                           clip=clip_segment(c, "before", PACK_CLIP_SEC)))
        t += PACK_CLIP_SEC
        shots.append(_shot(t, t + PACK_CLIP_SEC, f"{i}/3 해결 컷 — {name}", [f"{name} 쓰는 모습"], clip=clip_segment(c, "use", PACK_CLIP_SEC)))
        t += PACK_CLIP_SEC
        extra = (_fact_lines(f) or ([f"브랜드 {f['brand']}"] if f.get("brand") else []) or (["로켓배송"] if f.get("is_rocket") else []))[:1]
        shots.append(_shot(t, t + 2.5, f"{i}/3 이름 카드 (우리 카드 · 원본 영상 없음) — {name}", [name, *extra]))
        t += 2.5
    info = [fit(f"{i}. {thing_name(c)} {facts_of(c)['price']:,}원") for i, c in enumerate(cands[:3], start=1)]
    shots.append(_shot(t, t + 4.0, "끝 가격·상품 정보 카드", [*info, PRICE_NOTE]))
    t += 4.0
    shots.append(_shot(t, t + 3.0, "끝 CTA", ["번호를 댓글로 → DM", CTA_SUB]))
    return shots


# ---------------------------------------------------------------- 쇼츠 약속 v2 장면표 (12/29 — 쇼츠 총괄 6)
# {"ver":2,"format":"single"|"pack3","shots":[{"role","text","item","clip":{"start","end"}}]}
#   role: title·pain·use·result·angle·name·fact·trust · 불편(pain) 컷이 맨 앞 · 글 한 줄 16자 안 · '~함' 끝말 없음 · 안 쓰는 말 없음.
#   끝 CTA 글·컷 길이는 쇼츠 서버가 정함 (보내지 않음). item = 상품 번호(0부터 — 모음은 items 순서와 같음).
_SB_PAIN = ("{p} 때문에 번거로워요", "{p}, 매번 신경 쓰여요", "{p} 고민이라면")
_SB_PAIN_NONE = ("{t} 필요할 때", "{t} 찾고 있다면", "{t} 고민이라면")


def sb_line(text: Any) -> str:
    """v2 화면 글 한 줄 — 안 쓰는 말 지우고 16자 안, '~함' 으로 끝나지 않게."""
    t = fit(text, SB_TEXT_MAX)
    while t.endswith("함"):
        t = t[:-1].rstrip(" ,·")
    return t


def _sb_clip(cand: dict[str, Any], kind: str, length: float) -> dict[str, Any] | None:
    seg = clip_segment(cand, kind, length)
    if seg.get("start") is None or seg.get("end") is None:
        return None  # 영상 길이를 모르면 구간을 지어내지 않음 (쇼츠 서버가 고름)
    return {"start": float(seg["start"]), "end": float(seg["end"])}


def _sb_shot(role: str, lines: list[str], item: int, clip: dict[str, Any] | None = None) -> dict[str, Any] | None:
    text = "\n".join(x for x in (sb_line(v) for v in lines) if x)
    if not text:
        return None
    return {"role": role, "text": text, "item": int(item), "clip": clip}


def storyboard_v2(cands: list[dict[str, Any]], fmt: str, *, variant: int = 0) -> dict[str, Any]:
    """쇼츠 서버로 보낼 v2 장면표. 상품 하나: 불편 → 쓰는 모습 → 결과 → 이름·사실 → 믿음.
    모음: 상품마다 불편 → 쓰는 모습 → 이름 (원본 컷은 상품당 2개 · 2초 제안 — 모음 원본 50% 아래)."""
    shots: list[dict[str, Any] | None] = []
    if fmt == FORMAT_PACK:
        for i, c in enumerate(cands[:3]):
            p, t = problem_word(c), thing_name(c)
            f = facts_of(c)
            pain = _v(_SB_PAIN, variant).format(p=p) if p else _v(_SB_PAIN_NONE, variant).format(t=t)
            shots.append(_sb_shot("pain", [pain], i, _sb_clip(c, "before", PACK_CLIP_SEC)))
            shots.append(_sb_shot("use", [f"{t} 쓰는 모습"], i, _sb_clip(c, "use", PACK_CLIP_SEC)))
            extra = (_fact_lines(f) or ([f"브랜드 {f['brand']}"] if f.get("brand") else []))[:1]
            shots.append(_sb_shot("name", [t, *extra], i))
    else:
        c = cands[0]
        p, t = problem_word(c), thing_name(c)
        f = facts_of(c)
        pain = _v(_SB_PAIN, variant).format(p=p) if p else _v(_SB_PAIN_NONE, variant).format(t=t)
        shots.append(_sb_shot("pain", [pain], 0, _sb_clip(c, "before", 2.0)))
        shots.append(_sb_shot("use", [_v(_USE_TEXT, variant).format(p=p, t=t)], 0, _sb_clip(c, "use", 2.5)))
        shots.append(_sb_shot("result", [_v(_RESULT_TEXT, variant).format(p=p, t=t) if p else "결과부터 보세요"], 0,
                              _sb_clip(c, "result", 2.0)))
        facts = _fact_lines(f)
        shots.append(_sb_shot("name", [t, *([f"브랜드 {f['brand']}"] if f.get("brand") else [])][:2], 0))
        if facts:
            shots.append(_sb_shot("fact", facts[:2], 0))
        trust = [x for x in _trust_lines(f) if x != PRICE_NOTE]
        band = price_band_line(f)
        if band and band not in trust[:2]:  # 확인된 가격 줄은 믿음 컷 두 줄 안에 꼭 (12/30 R5)
            trust = [*[x for x in trust if x != band][:1], band]
        if trust:
            shots.append(_sb_shot("trust", trust[:2], 0))
    return {"ver": SB_VER, "format": FORMAT_PACK if fmt == FORMAT_PACK else FORMAT_SINGLE, "shots": [x for x in shots if x]}


def storyboard_problems(sb: dict[str, Any]) -> list[str]:
    """v2 장면표 자체 검사 — 쇼츠 서버가 400 을 주는 것(16자·'~함'·안 쓰는 말)과 모음 원본 50% 를 보내기 전에 여기서 본다."""
    probs: list[str] = []
    if not isinstance(sb, dict) or sb.get("ver") != SB_VER:
        return ["장면표 ver 2 아님"]
    fmt = sb.get("format")
    if fmt not in (FORMAT_SINGLE, FORMAT_PACK):
        probs.append(f"형식 모름({fmt})")
    shots = sb.get("shots") if isinstance(sb.get("shots"), list) else []
    if not shots:
        return probs + ["장면 없음"]
    if shots[0].get("role") != "pain":
        probs.append("불편(pain) 컷이 맨 앞이 아님")
    n_items = 3 if fmt == FORMAT_PACK else 1
    clip_sum = 0.0
    for i, s in enumerate(shots):
        role = s.get("role")
        if role not in SB_ROLES:
            probs.append(f"{i + 1}번 장면 역할 모름({role})")
        item = s.get("item")
        if not isinstance(item, int) or isinstance(item, bool) or not 0 <= item < n_items:
            probs.append(f"{i + 1}번 장면 상품 번호 틀림({item})")
        text = s.get("text")
        if not isinstance(text, str) or not text.strip():
            probs.append(f"{i + 1}번 장면 글 없음")
            text = ""
        for line in text.split("\n"):
            if len(line) > SB_TEXT_MAX:
                probs.append(f"화면 글 {len(line)}자(16자 넘음): {line}")
            if line.rstrip().endswith("함"):
                probs.append(f"'~함' 끝말: {line}")
        if has_banned(text):
            probs.append(f"안 쓰는 말: {text}")
        clip = s.get("clip")
        if clip is not None:
            try:
                a, b = float(clip["start"]), float(clip["end"])
            except (TypeError, KeyError, ValueError):
                probs.append(f"{i + 1}번 장면 원본 구간 꼴 틀림")
                continue
            if not 0 <= a < b:
                probs.append(f"{i + 1}번 장면 원본 구간 틀림")
            elif b - a >= CLIP_MAX_SEC:
                probs.append(f"{i + 1}번 장면 원본 구간 4초 넘음")
            clip_sum += max(0.0, b - a)
    if fmt == FORMAT_PACK:
        if {s.get("item") for s in shots} != {0, 1, 2}:
            probs.append("모음 장면에 상품 셋이 다 없음")
        if clip_sum > PACK_RANGE[0] * PACK_CLIP_SHARE_MAX:  # 쇼츠 서버가 가장 짧게(25초) 만들어도 원본 50% 아래
            probs.append(f"모음 원본 구간 합 {clip_sum:g}초 — 25초의 50% 넘음")
    return probs


# ---------------------------------------------------------------- 캡션·DM·해시태그
def hashtags_for(cands: list[dict[str, Any]]) -> list[str]:
    raw: list[str] = ["광고"]
    for c in cands:
        deal = c.get("deal") if isinstance(c.get("deal"), dict) else {}
        raw.append(re.sub(r"[^가-힣A-Za-z0-9]", "", str(deal.get("mall") or "")))
        raw.append(thing_name(c).replace(" ", ""))
        raw.append(_CATEGORY_TAG.get(str(c.get("video_category") or "").lower(), ""))
        b = re.sub(r"[^가-힣A-Za-z0-9]", "", facts_of(c).get("brand") or "")
        raw.append(b)
    raw += ["살림템", "생활용품", "꿀템", "생활꿀팁"]
    out: list[str] = []
    for tag in raw:
        tag = scrub(tag).replace(" ", "")
        if tag and tag != "이물건" and f"#{tag}" not in out:
            out.append(f"#{tag}")
    return out[:HASHTAGS_MAX]


def _for_whom(cand: dict[str, Any]) -> tuple[str, str]:
    return _FOR_WHOM.get(str(cand.get("video_category") or "").lower(), ("집안일을 줄이고 싶은 분", "작은 불편이 쌓인 집"))


def caption_for(cands: list[dict[str, Any]], fmt: str, *, variant: int = 0, tz_name: str = "Asia/Seoul") -> list[str]:
    """벤치 3-4 일곱 칸 순서: ① 광고 고지 ② 한 줄 요약 ③ 사실 ④ 이런 분께 ✔ ⑤ 댓글→DM ⑥ 영상 출처 ⑦ 해시태그."""
    lead = cands[0]
    deal = lead.get("deal") if isinstance(lead.get("deal"), dict) else {}
    lines = [reel_copy.AD_LINE]
    if fmt == FORMAT_PACK:
        lines.append(_v(_PACK_TITLE, variant).format(place=_pack_place(cands)))
        for i, c in enumerate(cands[:3], start=1):
            d = c.get("deal") or {}
            f = facts_of(c)
            bits = [reel_copy.short_title(scrub(d.get("title")), 30), f"{f['price']:,}원"]
            if f.get("review_count"):
                bits.append(f"후기 {f['review_count']:,}개")
            lines.append(f"{i}. " + " · ".join(bits))
    else:
        p, t = problem_word(lead), thing_name(lead)
        lines.append(_v(_SUMMARY, variant).format(p=p, t=t) if p else reel_copy.short_title(scrub(deal.get("title")), 40))
        f = facts_of(lead)
        facts = _fact_lines(f)
        if f.get("review_count") or f.get("rating"):
            facts.append(" · ".join(x for x in (f"후기 {f['review_count']:,}개" if f.get("review_count") else "",
                                                f"평점 {f['rating']:.1f}" if f.get("rating") else "") if x))
        if f.get("brand"):
            facts.append(f"브랜드 {f['brand']}")
        checked = reel_copy.check_label(deal.get("price_checked_at"), tz_name)
        facts.append(f"지금 {f['price']:,}원" + (f" · {checked} 확인" if checked else ""))
        lines += [f"• {x}" for x in facts[:3]]
    a, b = _for_whom(lead)
    lines.append(f"✔ 이런 분께: {a} · {b}")
    lines.append("💬 " + ("갖고 싶은 번호(1·2·3)를 댓글로 남기면 DM으로 보내드려요" if fmt == FORMAT_PACK
                         else "댓글에 '링크' 남기면 DM으로 보내드려요") + " · 안 오면 '메시지 요청함'을 확인해 주세요")
    credits: list[str] = []
    for c in cands:
        cr = str(c.get("source_credit") or c.get("channel_title") or "").strip()
        if cr and cr not in credits:
            credits.append(cr)
    if credits:
        lines.append("영상: " + " · ".join(credits) + f" · {PRICE_NOTE}")
    else:
        lines.append(PRICE_NOTE)
    lines.append(" ".join(hashtags_for(cands)))
    return [scrub(x) if i else x for i, x in enumerate(lines)]


def dm_for(cands: list[dict[str, Any]], fmt: str) -> str:
    """DM 초안 — 링크 자리만 (실제 주인 레퍼럴 링크는 보낼 때 기존 DM 코드가 넣음). 팔로우 조건 없음."""
    if fmt == FORMAT_PACK:
        body = ["요청하신 링크예요"]
        for i, c in enumerate(cands[:3], start=1):
            body.append(f"{i}. {reel_copy.short_title(scrub((c.get('deal') or {}).get('title')), 30)} 👉 {LINK_PLACEHOLDER}")
    else:
        body = [f"요청하신 {reel_copy.short_title(scrub((cands[0].get('deal') or {}).get('title')), 30)} 링크예요 👉 {LINK_PLACEHOLDER}"]
    body.append("이 링크로 사시면 저에게 수수료가 생겨요(광고). 가격은 바뀔 수 있어요.")
    return "\n".join(scrub(x) for x in body)


# ---------------------------------------------------------------- 형식 고르기 · 장면표 만들기
def pack_members(cand: dict[str, Any], approved: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """이 후보 + OK 한 다른 후보 둘 — 셋 모두 깨끗한 영상일 때만 (아니면 빈 목록 → single)."""
    if not is_clean_video(cand):
        return []
    others = [c for c in approved if isinstance(c, dict) and c.get("id") != cand.get("id")
              and c.get("pick_state") == "approved" and is_clean_video(c)]
    if len(others) < 2:
        return []
    # 같은 물건 종류가 겹치지 않는 후보 먼저 (모음은 서로 다른 불편 셋 — reel_pick.product_types)
    def _types(c: dict[str, Any]) -> frozenset[str]:
        return reel_pick.product_types(str((c.get("deal") or {}).get("title") or ""))

    lead_t = _types(cand)
    others.sort(key=lambda c: (1 if (lead_t and _types(c) & lead_t) else 0,
                               -float((c.get("pick") or {}).get("score") or 0), str(c.get("id") or "")))
    return [cand, *others[:2]]


def choose_format(cand: dict[str, Any], approved: list[dict[str, Any]], *, want: str = "") -> tuple[str, list[dict[str, Any]], str]:
    members = pack_members(cand, approved)
    if want == FORMAT_SINGLE:
        return FORMAT_SINGLE, [cand], "주인이 한 상품 틀로 고름"
    if members:
        return FORMAT_PACK, members, "OK 한 상품 셋 모두 영상이 깨끗해서 모음(3가지) 틀"
    n_clean = 1 + sum(1 for c in approved if c.get("id") != cand.get("id") and c.get("pick_state") == "approved" and is_clean_video(c))
    why = "이 후보 영상이 깨끗한지 아직 모름(⑥ ?)" if not is_clean_video(cand) else f"깨끗한 영상 OK 후보 {n_clean}/3"
    return FORMAT_SINGLE, [cand], f"한 상품 틀 ({why} — 모음은 3개 모두 깨끗할 때만)"


def build_plan(cand: dict[str, Any], approved: list[dict[str, Any]] | None = None, *, variant: int = 0, want: str = "",
               now: datetime | None = None, tz_name: str = "Asia/Seoul") -> dict[str, Any]:
    approved = [c for c in (approved or []) if isinstance(c, dict)]
    fmt, members, why = choose_format(cand, approved, want=want)
    shots = pack_shots(members, variant=variant) if fmt == FORMAT_PACK else single_shots(cand, variant=variant)
    total = shots[-1]["t1"] if shots else 0.0
    clip_sec = sum(s["t1"] - s["t0"] for s in shots if s.get("clip"))
    return {
        "ver": PLAN_VER,
        "candidate_id": str(cand.get("id") or ""),
        "format": fmt,
        "format_label": "모음 3가지 (25~30초)" if fmt == FORMAT_PACK else "상품 하나 (12~15초)",
        "format_why": why,
        "members": [str(c.get("id") or "") for c in members],
        "products": [reel_copy.short_title(scrub((c.get("deal") or {}).get("title")), 40) for c in members],
        "variant": int(variant),
        "want": want if want in (FORMAT_SINGLE,) else "",
        "duration_sec": total,
        "clip_ratio": round(clip_sec / total, 2) if total else 0.0,
        "overlay_top": AD_LABEL,
        "overlay_bottom": "영상: " + " · ".join(dict.fromkeys(
            str(c.get("source_credit") or c.get("channel_title") or "") for c in members if c.get("source_credit") or c.get("channel_title"))),
        "audio": AUDIO_BGM,
        # 원본 영상 채널 (PICK_VER 4 — 채널 국가·구독자 · 주인이 출처를 한 번 더 봄)
        "sources": [" · ".join(x for x in (str(c.get("source_credit") or c.get("channel_title") or ""), reel_pick.channel_text(c)) if x)
                    for c in members],
        "shots": shots,
        "storyboard_v2": storyboard_v2(members, fmt, variant=variant),
        "caption": caption_for(members, fmt, variant=variant, tz_name=tz_name),
        "dm_text": dm_for(members, fmt),
        "hashtags": hashtags_for(members),
        "state": STATE_DRAFT,
        "made_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "note": "시험안 — 원본 구간 초는 추정이에요. 원본을 열어 보고 '이대로 제작 부탁' 또는 '다시 쓰기'",
    }


def shots_clip_ratio(shots: list[dict[str, Any]]) -> float:
    """장면 목록에서 원본(퍼온 영상) 장면 시간 / 전체 길이."""
    shots = [s for s in shots if isinstance(s, dict)]
    if not shots:
        return 0.0
    try:
        total = float(shots[-1].get("t1") or 0)
        clip = sum(float(s.get("t1") or 0) - float(s.get("t0") or 0) for s in shots if s.get("clip"))
    except (TypeError, ValueError):
        return 1.0
    return round(clip / total, 2) if total > 0 else 0.0


def plan_problems(plan: dict[str, Any]) -> list[str]:
    """장면표 자체 검사 — 시험·화면 경고용 (빈 목록이면 통과)."""
    probs: list[str] = []
    lo, hi = PACK_RANGE if plan.get("format") == FORMAT_PACK else SINGLE_RANGE
    if not lo <= float(plan.get("duration_sec") or 0) <= hi:
        probs.append(f"길이 {plan.get('duration_sec')}초 — {lo:g}~{hi:g}초 밖")
    for s in plan.get("shots") or []:
        for t in s.get("text") or []:
            if len(t) > TEXT_MAX:
                probs.append(f"화면 글 {len(t)}자: {t}")
        c = s.get("clip") or {}
        if c.get("start") is not None and float(c["end"]) - float(c["start"]) >= CLIP_MAX_SEC:
            probs.append(f"원본 구간 {s.get('range')} 4초 넘음")
    if plan.get("format") == FORMAT_PACK:
        # 모음 원본(퍼온 영상) 50% 아래 (12/14 원칙 · 주인 12/30 R2) — 적힌 clip_ratio 와 장면에서 다시 센 값 중 큰 것으로 본다
        ratio = max(float(plan.get("clip_ratio") or 0), shots_clip_ratio(plan.get("shots") or []))
        if ratio > PACK_CLIP_SHARE_MAX:
            probs.append(f"모음 원본 비율 {ratio:.0%} — 50% 넘음")
    blob = json.dumps({k: plan.get(k) for k in ("shots", "caption", "dm_text", "hashtags")}, ensure_ascii=False)
    if has_banned(blob):
        probs.append("안 쓰는 말이 들어감")
    cap = plan.get("caption") or []
    if not cap or "광고" not in cap[0]:
        probs.append("캡션 첫 줄 광고 고지 없음")
    if plan.get("overlay_top") != AD_LABEL:
        probs.append("위쪽 '광고' 띠 없음")
    if not HASHTAGS_MIN <= len(plan.get("hashtags") or []) <= HASHTAGS_MAX:
        probs.append("해시태그 5~8개 아님")
    if "팔로우하" in blob or "팔로우 후" in blob:
        probs.append("팔로우 조건")
    return probs


# ---------------------------------------------------------------- 저장 (kv)
def load_plans(db: Any) -> dict[str, dict[str, Any]]:
    try:
        raw = json.loads(db.kv_get(KV_PLANS) or "{}")
    except (TypeError, ValueError):
        return {}
    return {str(k): v for k, v in raw.items() if isinstance(v, dict)} if isinstance(raw, dict) else {}


def save_plans(db: Any, plans: dict[str, dict[str, Any]]) -> None:
    items = sorted(plans.items(), key=lambda kv: str(kv[1].get("made_at") or ""))[-PLANS_KEEP:]
    db.kv_set(KV_PLANS, json.dumps(dict(items), ensure_ascii=False))


def load_requests(db: Any) -> list[dict[str, Any]]:
    try:
        raw = json.loads(db.kv_get(KV_REQUESTS) or "[]")
    except (TypeError, ValueError):
        return []
    return [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []


def _approved(cands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [c for c in cands if isinstance(c, dict) and c.get("pick_state") == "approved"
            and c.get("status") not in ("skipped", "published", "reported", "deleted")]


def ensure_plans(db: Any, cands: list[dict[str, Any]], *, tz_name: str = "Asia/Seoul", now: datetime | None = None) -> dict[str, dict[str, Any]]:
    """OK 한 후보마다 장면표를 둔다 (없으면 만들고, 시험안인데 모음 짝이 바뀌었으면 같은 변형으로 다시). 부탁한 것은 그대로."""
    plans = load_plans(db)
    approved = _approved(cands)
    changed = False
    for c in approved:
        cid = str(c.get("id") or "")
        if not cid:
            continue
        old = plans.get(cid)
        if old and old.get("state") == STATE_REQUESTED:
            continue
        if old and int(old.get("ver") or 0) == PLAN_VER:
            fmt, members, _ = choose_format(c, approved, want=str(old.get("want") or ""))
            if fmt == old.get("format") and [str(m.get("id") or "") for m in members] == old.get("members"):
                continue
        variant = int((old or {}).get("variant") or 0)
        plans[cid] = build_plan(c, approved, variant=variant, want=str((old or {}).get("want") or ""), now=now, tz_name=tz_name)
        changed = True
    if changed:
        save_plans(db, plans)
    return plans


def rewrite(db: Any, cands: list[dict[str, Any]], cid: str, *, want: str = "", tz_name: str = "Asia/Seoul") -> dict[str, Any] | None:
    """'다시 쓰기' — 다음 변형으로 (부탁했던 것이면 부탁을 거두고 시험안으로)."""
    cand = next((c for c in cands if isinstance(c, dict) and c.get("id") == cid), None)
    if cand is None or cand.get("pick_state") != "approved":
        return None
    plans = load_plans(db)
    old = plans.get(cid) or {}
    variant = int(old.get("variant") or 0) + 1
    if want not in (FORMAT_SINGLE, "auto"):
        want = str(old.get("want") or "")
    plan = build_plan(cand, _approved(cands), variant=variant, want="" if want == "auto" else want, tz_name=tz_name)
    plans[cid] = plan
    save_plans(db, plans)
    reqs = [r for r in load_requests(db) if r.get("candidate_id") != cid]
    db.kv_set(KV_REQUESTS, json.dumps(reqs, ensure_ascii=False))
    return plan


def board_line(plan: dict[str, Any], *, at: datetime | None = None, tz_name: str = "Asia/Seoul") -> str:
    from zoneinfo import ZoneInfo

    d = (at or datetime.now(UTC)).astimezone(ZoneInfo(tz_name))
    prods = " / ".join(plan.get("products") or [])[:80]
    return (f"- [넘김] 딜 릴스 시험안 제작 — 쇼츠 총괄 | {d.month}/{d.day} {d:%H:%M} | "
            f"{plan.get('format_label')} · {prods} · 후보 {plan.get('candidate_id')} · 장면표 kv {KV_REQUESTS}")


def request_production(db: Any, cands: list[dict[str, Any]], cid: str, *, tz_name: str = "Asia/Seoul",
                       now: datetime | None = None) -> dict[str, Any] | None:
    """'이대로 제작 부탁' — 상태 requested + 쇼츠 총괄이 읽는 kv 줄 + 보드 한 줄. OK 문·한 주 상한은 그대로(OK 한 후보만)."""
    cand = next((c for c in cands if isinstance(c, dict) and c.get("id") == cid), None)
    if cand is None or cand.get("pick_state") != "approved":
        return None
    plans = ensure_plans(db, cands, tz_name=tz_name, now=now)
    plan = plans.get(cid)
    if plan is None:
        return None
    at = now or datetime.now(UTC)
    plan["state"] = STATE_REQUESTED
    plan["requested_at"] = at.isoformat(timespec="seconds")
    plan["board_line"] = board_line(plan, at=at, tz_name=tz_name)
    plans[cid] = plan
    save_plans(db, plans)
    reqs = [r for r in load_requests(db) if r.get("candidate_id") != cid]
    reqs.append({"candidate_id": cid, "requested_at": plan["requested_at"], "format": plan["format"],
                 "members": plan["members"], "board_line": plan["board_line"], "storyboard": payload_of(plan)})
    db.kv_set(KV_REQUESTS, json.dumps(reqs[-REQUESTS_KEEP:], ensure_ascii=False))
    return plan


def payload_of(plan: dict[str, Any]) -> dict[str, Any] | None:
    """쇼츠 서버로 보낼 장면표 — 쇼츠 약속 v2 꼴 {ver:2, format, shots:[{role, text, item, clip}]} 만.
    옛 판(ver 1) 장면표라 v2 가 없거나 자체 검사에 걸리면 None (보내지 않음 — 쇼츠 서버가 400 을 주기 전에 여기서 막음)."""
    sb = plan.get("storyboard_v2") if isinstance(plan, dict) else None
    if not isinstance(sb, dict) or storyboard_problems(sb):
        return None
    return sb


def storyboard_for(db: Any, cid: str) -> dict[str, Any] | None:
    """'서버로 받기' 때 쇼츠 서버 요청에 같이 실을 장면표 — 주인이 '이대로 제작 부탁' 한 것만."""
    if not cid:
        return None
    plan = load_plans(db).get(cid)
    if not plan or plan.get("state") != STATE_REQUESTED:
        return None
    return payload_of(plan)


def attach_to_table(table: dict[str, Any], plans: dict[str, dict[str, Any]]) -> None:
    """후보 표의 OK 한 줄에 장면표를 붙인다 (화면이 그 후보 밑에 보여 줌)."""
    for r in table.get("rows") or []:
        if r.get("state") == "approved" and r.get("id") in plans:
            p = dict(plans[r["id"]])
            p["problems"] = plan_problems(p)
            r["plan"] = p
