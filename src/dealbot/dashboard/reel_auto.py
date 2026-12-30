"""딜 릴스 완전 자동 (주인 12/29 08:2x — "나는 풀자동을 원해 발행까지 전부").

12/23 '받기·편집 뒤 미리보기 → 주인이 발행'·12/25 '후보 표를 주인에게 먼저'를 설정 deal_reel.auto.enabled 가 켜져 있을 때만 바꾼다.
끄기 스위치 두 개: 설정 enabled=false · 대시보드 딜 탭 '자동 끄기'(kv dealreel:auto_off — 배포해도 그대로, 주인만 다시 켬).

흐름 (reel_finder.tick 1분 주기에서 이 모듈의 tick):
  ① 후보 찾기 — 하루 find_times(기본 09:10·14:10·20:10)마다 짜증 갈래별 검색어 묶음(영어 regionCode US + 한국어 KR)으로
     '후보 새로 찾기' 한 번. 유튜브 몫은 kv 로 세어 하루 youtube_units_day 안 (search 100 + videos 1 + channels 1).
     출처 채널 신뢰·물건 종류 맞춤·새 기준(reel_pick)은 그대로. 매긴 점수 분포를 적어 둔다(기준 45 가 맞는지 볼 자료 — 바꾸지 않음).
  ② 자동 OK — 새 기준 표에 오른 후보 중 굳은 검사(auto_check)를 모두 넘은 것만, ✓ 많은 것·점수 높은 것 먼저.
     한 주 weekly_cap(3)·하루 daily_max(1)·하루 제작 시도 attempts_day·하루 발행 상한(2) 안.
  ③ 장면표(reel_plan, 한 상품 틀) → '제작 부탁' 줄 → 기존 '서버로 받기' 길(storyboard 칸)로 쇼츠 서버 제작 →
     쇼츠 서버가 영상 깨끗함 결과를 주면 더러우면 버리고 다음 후보 → 7항목 검사·광고 고지·안 쓰는 말·레퍼럴을 다시 보고 자동 발행.
     발행 시각 (주인 12/30 R6): 다 만들어지고 검사를 넘으면 바로 올리지 않고 pub_window(기본 18~21시) 안 무작위 시각을 정해
     그때 올림 (매번 다른 시각 · 창이 지났으면 다음 날 창). 정한 시각에 검사·하루 2편·가격·레퍼럴을 다시 본다.
  ④ 올릴 때마다 주인 알림(릴스 주소 + '내리기' 한 번 — 대시보드 #/deal/takedown/<id> → 기존 신고·삭제 처리) · 일요일 저녁 한 줄.

쇼츠 서버(Shorts-Auto)는 이 저장소에서 못 고친다. 쇼츠 약속 v2 (쇼츠 총괄 6 12/29 — SHORTS_CONTRACT 한 곳):
  보냄: storyboard ver 2(reel_plan.storyboard_v2) · source_rights {kind, note}(reel_pick.source_rights) · async_job:true
  받음: 202 + job_id → GET /api/deal-reel/jobs/{id} 30초마다(tick 안 · dealreel.poll_jobs) · 40분 넘으면 그만두고 알림 ·
        422 rejected(clean false) = 그 후보 버림 · clean null = 미리보기만 · caption_must_include 캡션에 그대로 · edit_style story_v1 길이.
  자동 발행 = status done + auto_publish_ok true + clean true + 원본 권리가 허락·라이선스(official_public·빈 값은 미리보기만) + 기존 검사 모두.
  칸이 없으면(옛 판) 그대로 '쇼츠 약속 기다림' (미리보기에 둠).
"""

from __future__ import annotations

import json
import logging
import random
import re
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard import reel_pick, reel_plan

log = logging.getLogger(__name__)

FORCE_OFF = False  # 시험 전용 — conftest 가 옛 흐름 테스트에서 켠다 (@pytest.mark.reel_auto 테스트만 자동이 돎). 서버에서는 늘 False
AUTO_TRACK = "auto_pick"
# 주인 12/30 — 새 틀 전까지 멈춤: 쇼핑 릴스 자동 발행(인스타에 올리기)만 멈춘다. 후보 찾기·자동 OK·제작·미리보기는 그대로.
# 코드 상수 — 설정(deal_reel.auto.enabled)·대시보드 '자동 다시 켜기'로 못 푼다 (서버 설정이 이기지 않게). 미리보기 '발행'(주인 누름)은 그대로.
REEL_AUTO_PUBLISH_PAUSED = True
PUBLISH_PAUSED_NOTE = "자동 발행 멈춤(주인 12/30) — 새 틀이 정해질 때까지 · 후보 찾기·미리보기 만들기는 그대로, 올리려면 미리보기에서 '발행'으로 직접"
# 주인 12/30 계정 보호: 인스타 경고(저작권·커뮤니티 규정)가 한 번이라도 기록되면 자동 발행 멈춤 — kv 라 배포해도 그대로, 주인만 지움.
# 기록 길: 대시보드 '경고 받음' 단추(주인) · 인스타 발행 오류 글에 저작권·지식재산·커뮤니티 규정 말이 보이면 자동.
KV_STRIKE = "dealreel:ig_strike"          # {at, kind, note, by, n}
STRIKE_KINDS: dict[str, str] = {"copyright": "저작권 경고", "community": "커뮤니티 규정 경고", "ig_error": "인스타 발행 오류(저작권·규정)",
                                "other": "인스타 경고"}
STRIKE_NOTE = "인스타 경고 기록됨 — 자동 발행 멈춤 (주인 12/30 계정 보호 · 주인이 '경고 기록 지우기'를 누를 때까지)"
_STRIKE_ERR_RE = re.compile(
    r"copyright|intellectual\s+property|infring|community\s+(?:guidelines|standards)|violat\w*\s+(?:our\s+)?(?:terms|policies)|"
    r"저작권|지식\s*재산|커뮤니티\s*(?:가이드|규정|규칙)|권리\s*침해",
    re.IGNORECASE,
)
KV_OFF = "dealreel:auto_off"              # 주인 '자동 끄기' {off, at}
KV_FIND_SLOTS = "dealreel:auto_find_slots"  # {날짜: [찾은 시각표 칸]}
KV_YT_UNITS = "dealreel:auto_yt_units"      # {날짜: 쓴 유튜브 몫}
KV_ATTEMPTS = "dealreel:auto_attempts"      # {날짜: 제작 시도 수}
KV_LOG = "dealreel:auto_log"                # 최근 일 [{at, kind, text, cid, reel_id}]
KV_SCORES = "dealreel:auto_score_dist"      # 마지막 찾기 때 점수 분포
KV_WEEK_SENT = "dealreel:auto_week_summary_sent"
LOG_KEEP = 40
YT_SEARCH_UNITS = 100
YT_EXTRA_UNITS = 2       # videos.list 1 + channels.list 1
PUB_RETRY_MIN = 30       # 잠깐 실패(인스타 오류 등)한 발행은 30분 뒤 다시 · 3번까지
PUB_TRIES_MAX = 3
WEEKLY_SUMMARY_HOUR = 20  # 일요일 20시 이후 한 번
PUB_SLOT_EDGE_SEC = 60    # 발행 시각 창 끝 1분 전까지만 고름 (1분 tick 이 창 안에서 잡게)
_SLOT_RNG = random.Random()  # 발행 시각 고르기 (시험은 바꿔 끼움)
SCORE_BUCKETS: tuple[tuple[str, float, float], ...] = (
    ("30 아래", -1.0, 30.0), ("30~44", 30.0, 45.0), ("45~59", 45.0, 60.0), ("60~74", 60.0, 75.0), ("75 이상", 75.0, 101.0))

DEFAULTS: dict[str, Any] = {
    "enabled": True, "find_times": ["09:10", "14:10", "20:10"], "queries_en": 4, "queries_ko": 2,
    "youtube_units_day": 3000, "weekly_cap": 3, "daily_max": 1, "attempts_day": 3, "notify": True, "weekly_summary": True,
    "pub_window": ["18:00", "21:00"],
}

# ---------------------------------------------------------------- 쇼츠 서버와의 약속 칸 (한 곳 — 쇼츠 총괄 6 답에 맞춰 여기만 고침)
# 주인 12/29 08:3x: 자연스러운(AI 티 안 나는) 편집은 쇼츠 총괄 6 몫. 보드로 부탁한 것: storyboard 칸 읽기 · 영상 깨끗함 clean: true|false + reason ·
# 다 만들어졌다는 신호. 칸은 모두 '있으면 쓰고 없으면 모름' — 없다고 실패로 보지 않는다.
SHORTS_CONTRACT: dict[str, Any] = {
    # 보내는 칸: 장면표는 '참고' — 쇼츠 서버가 컷 길이·음악·글 모양을 바꿔도 됨
    "storyboard_field": "storyboard",
    "storyboard_guide_flag": "guide_only",      # storyboard 안에 True 로 실음
    # 받는 칸: 영상 깨끗함 (위에서부터 먼저 찾은 것) — bool 또는 {ok|clean: bool, dirty: bool, reason}
    "clean_fields": ("clean", "clean_check", "clean_video"),          # 답 맨 위
    "clean_qc_fields": ("clean", "clean_video", "clean_check"),       # 답 qc 안
    "clean_qc_check_fields": ("clean_video", "clean"),                # 답 qc.checks 안
    "reason_fields": ("clean_reason", "reason", "dirty_reason"),      # 답 맨 위 까닭 (clean 이 bool 일 때)
    # 다 만들어짐: 지금은 POST /api/deal-reel 이 끝나 ok + mp4_url 이 오면 곧 다 만들어진 것 (동기).
    # 쇼츠 서버가 아래 칸에 False 를 주면 아직 — 그 후보를 다시 줄에 두고 다음 바퀴에 같은 요청(쇼츠 서버는 만든 것을 그대로 돌려줌)
    "render_ready_fields": ("render_ready", "ready"),
    "storyboard_used_fields": ("storyboard_used", "storyboard_applied"),
    # 쇼츠 총괄 6 12/29 09:35 미리 정함 (Shorts 가지 chief/deal-reel-auto-1229 — 최종 이름·예시 JSON 오늘 옴):
    #   clean true/false/null + clean_reasons · 최종 판정 auto_publish_ok + reason → true 일 때만 자동 발행 (null·false·없음 = 안 올림)
    "clean_reasons_field": "clean_reasons",
    "verdict_field": "auto_publish_ok",
    "verdict_reason_fields": ("auto_publish_reason", "reason"),
    # 보내는 칸: 원본 영상 주소 + 쓸 수 있는 근거 (비면 쇼츠 서버가 auto_publish_ok=false)
    "source_url_field": "source_url",
    "source_permission_field": "source_permission",
    "source_permissions": ("seller_provided", "affiliate_provided", "official_brand_channel", "own", "unknown"),
    # ---- 쇼츠 약속 v2 (쇼츠 총괄 6 12/29 — Shorts 가지 chief/deal-reel-auto-1229)
    "storyboard_ver": 2,                         # {"ver":2,"format","shots":[{role,text,item,clip}]} — reel_plan.storyboard_v2
    "source_rights_field": "source_rights",      # 후보(모음은 items 마다) {kind, note} — reel_pick.source_rights
    "async_field": "async_job",                  # True → 202 + job_id → GET /api/deal-reel/jobs/{job_id} (queued→rendering→done|failed)
    "job_id_field": "job_id",
    "job_status_field": "status",
    "rejected_field": "rejected",                # clean false → 422 + rejected:true (영상 안 만듦) — 그 후보 버리고 다음 (다시 안 보냄)
    "verdict_reasons_field": "auto_publish_reasons",
    "items_clean_field": "items_clean",
    "caption_must_field": "caption_must_include",  # 캡션에 그대로 넣음 (음악 출처) — 첫 줄 광고 고지는 그대로
    "music_field": "music",
    "edit_style_field": "edit_style",
    "required_fields": ("auto_publish_ok", "clean"),  # 둘 중 하나라도 없으면 옛 판 → '쇼츠 약속 기다림' (미리보기에 둠)
    # ---- 주인 12/30 '그냥 퍼오는걸로' — 실제 사용 영상을 퍼와 우리 자막·효과를 얹을 때 쇼츠 서버가 지킬 것 (보내는 칸 · 쇼츠 서버가 처리)
    "source_audio_field": "source_audio",        # "mute" — 원본 소리 끔 (우리 BGM 만)
    "credit_overlay_field": "source_credit_overlay",  # True — 화면에 '영상: 출처' 표기 (캡션 '영상: …' 은 우리가 그대로 넣음)
}
SOURCE_AUDIO_MUTE = "mute"


def source_handling_fields() -> dict[str, Any]:
    """쇼츠 서버로 보내는 원본 다루기 칸 — 원본 소리 끔 · 화면 출처 표기 (단일·모음 모두 · 주인 12/30)."""
    return {SHORTS_CONTRACT["source_audio_field"]: SOURCE_AUDIO_MUTE, SHORTS_CONTRACT["credit_overlay_field"]: True}
EDIT_STYLE_STORY = "story_v1"
# edit_style story_v1 길이 (쇼츠 약속 v2: 상품 하나 12~15초 · 모음 25~30초 — 0.2초 여유)
STORY_SINGLE_RANGE = (11.8, 15.2)
STORY_PACK_RANGE = (24.8, 30.2)
KV_JOBS = "dealreel:shorts_jobs"   # 쇼츠 서버 제작 일 {job_id: {reel_id, cid, started_at, next_poll_at, polls, errors}}
JOB_POLL_SEC = 30                  # 30초마다 확인 (1분 tick 안에서 — 스레드를 sleep 으로 붙잡지 않음)
JOB_TIMEOUT_MIN = 40               # 40분 넘게 안 끝나면 그만두고 주인에게 알림
WAIT_CONTRACT_TEXT = ("쇼츠 서버 약속 칸(auto_publish_ok) 기다림 — 쇼츠 총괄 6 이 붙이면 저절로 올라가요 · 그동안은 미리보기에서 '발행'으로 직접")
KV_CLEAN_SEEN = "dealreel:shorts_clean_seen"  # 쇼츠 서버가 깨끗함 칸을 준 적이 있으면 그때 (없으면 '모름' → 공식 채널 출처만 자동)


def contract_fields(res: dict[str, Any]) -> dict[str, Any]:
    """쇼츠 서버 답에서 약속 칸만 뽑아 릴스 기록에 남길 모양으로 (없는 칸은 안 넣음)."""
    out: dict[str, Any] = {}
    if not isinstance(res, dict):
        return out
    for k in (*SHORTS_CONTRACT["clean_fields"], *SHORTS_CONTRACT["reason_fields"],
              *SHORTS_CONTRACT["render_ready_fields"], *SHORTS_CONTRACT["storyboard_used_fields"]):
        v = res.get(k)
        if isinstance(v, (bool, dict)) or (isinstance(v, str) and k in SHORTS_CONTRACT["reason_fields"]):
            out[k] = v if not isinstance(v, str) else v[:160]
    # 최종 판정 — 칸이 있으면 null 도 그대로 (없음 = 옛 판 → '기다림', null = 판정 못 함 → 안 올림)
    vk = SHORTS_CONTRACT["verdict_field"]
    if vk in res:
        v = res.get(vk)
        out[vk] = v if isinstance(v, bool) else None
    for k in SHORTS_CONTRACT["verdict_reason_fields"]:
        if isinstance(res.get(k), str) and res[k].strip():
            out[k] = res[k].strip()[:160]
    rk = SHORTS_CONTRACT["clean_reasons_field"]
    if isinstance(res.get(rk), list):
        out[rk] = [str(x)[:80] for x in res[rk][:5]]
    if "clean" in res and res.get("clean") is None:
        out["clean"] = None
    # v2 칸
    ak = SHORTS_CONTRACT["verdict_reasons_field"]
    if isinstance(res.get(ak), list):
        out[ak] = [str(x)[:80] for x in res[ak][:5]]
    elif isinstance(res.get(ak), str) and res[ak].strip():
        out[ak] = [res[ak].strip()[:80]]
    ik = SHORTS_CONTRACT["items_clean_field"]
    if isinstance(res.get(ik), list):
        out[ik] = [x if isinstance(x, bool) else None for x in res[ik][:3]]
    ck = SHORTS_CONTRACT["caption_must_field"]
    if isinstance(res.get(ck), str) and res[ck].strip():
        out[ck] = res[ck].strip()[:300]
    mk = SHORTS_CONTRACT["music_field"]
    if isinstance(res.get(mk), (str, dict)) and res.get(mk):
        out[mk] = res[mk][:160] if isinstance(res[mk], str) else {str(k)[:30]: str(v)[:120] for k, v in list(res[mk].items())[:6]}
    ek = SHORTS_CONTRACT["edit_style_field"]
    if isinstance(res.get(ek), str) and res[ek].strip():
        out[ek] = res[ek].strip()[:40]
    return out


def contract_verdict(rec: dict[str, Any]) -> tuple[str, str]:
    """자동 발행 최종 판정 → ('ok'|'no'|'preview'|'missing', 까닭).
    ok = auto_publish_ok 가 정확히 true 이고 clean 도 true · preview = clean null(판정 못 함) → 미리보기만(주인이 발행) ·
    no = false·null → 자동 릴스는 버리고 다음 후보 · missing = 약속 칸(auto_publish_ok·clean) 없음 → 미리보기에서 기다림."""
    sc = rec.get("shorts_contract") if isinstance(rec.get("shorts_contract"), dict) else {}
    vk = SHORTS_CONTRACT["verdict_field"]
    if any(k not in sc for k in SHORTS_CONTRACT["required_fields"]):
        return "missing", WAIT_CONTRACT_TEXT
    why = next((str(sc[k]) for k in SHORTS_CONTRACT["verdict_reason_fields"] if isinstance(sc.get(k), str) and sc[k]), "")
    if not why and sc.get(SHORTS_CONTRACT["verdict_reasons_field"]):
        why = " · ".join(sc[SHORTS_CONTRACT["verdict_reasons_field"]][:3])
    if not why and sc.get(SHORTS_CONTRACT["clean_reasons_field"]):
        why = " · ".join(sc[SHORTS_CONTRACT["clean_reasons_field"]][:3])
    if sc.get("clean") is False:
        return "no", "쇼츠 서버 판정 clean=false" + (f" — {why}" if why else "")
    if sc.get("clean") is None:
        return "preview", "쇼츠 서버가 영상 깨끗함을 판정 못 함(clean=null) — 미리보기만 (주인이 보고 발행)"
    if sc.get(vk) is True:
        return "ok", why
    return "no", f"쇼츠 서버 판정 auto_publish_ok={'false' if sc.get(vk) is False else 'null'}" + (f" — {why}" if why else "")


def source_rights(cand: dict[str, Any] | None) -> dict[str, str]:
    """후보의 원본 영상 권리 {kind, note} — reel_pick.source_rights (쇼츠 약속 v2 source_rights 칸)."""
    return reel_pick.source_rights(cand)


def rec_rights(rec: dict[str, Any]) -> list[dict[str, str]]:
    """릴스 기록의 원본 권리 — 모음은 상품마다 (없으면 빈 값 = 자동 발행 안 함)."""
    if rec.get("reel_format") == "list" and isinstance(rec.get("items"), list) and rec["items"]:
        return [p.get("source_rights") if isinstance(p.get("source_rights"), dict) else {"kind": "", "note": ""}
                for p in rec["items"] if isinstance(p, dict)]
    r = rec.get("source_rights")
    return [r if isinstance(r, dict) else {"kind": "", "note": ""}]


def preview_only_reasons(rec: dict[str, Any]) -> list[str]:
    """자동 발행은 안 되고 미리보기에만 둘 까닭 (주인이 보고 발행할 수는 있음) — 원본 권리·clean null."""
    why: list[str] = []
    for i, r in enumerate(rec_rights(rec)):
        ok, w = reel_pick.rights_auto_ok(r)
        if not ok:
            why.append((f"{i + 1}번 상품 " if rec.get("reel_format") == "list" else "") + w)
    verdict, vwhy = contract_verdict(rec)
    if verdict == "preview":
        why.append(vwhy)
    return why


def caption_must_include(rec: dict[str, Any]) -> str:
    sc = rec.get("shorts_contract") if isinstance(rec.get("shorts_contract"), dict) else {}
    v = sc.get(SHORTS_CONTRACT["caption_must_field"])
    return v.strip() if isinstance(v, str) else ""


def with_caption_must(caption: str, rec: dict[str, Any]) -> str:
    """쇼츠 서버가 준 caption_must_include(음악 출처)를 캡션에 그대로 — 첫 줄(광고 고지)은 그대로 두고 끝에 붙임."""
    must = caption_must_include(rec)
    cap = str(caption or "")
    if not must or must in cap:
        return cap
    return cap.rstrip() + "\n" + must


def is_story(rec: dict[str, Any]) -> bool:
    sc = rec.get("shorts_contract") if isinstance(rec.get("shorts_contract"), dict) else {}
    return sc.get(SHORTS_CONTRACT["edit_style_field"]) == EDIT_STYLE_STORY


def duration_range(rec: dict[str, Any]) -> tuple[float, float] | None:
    """edit_style story_v1 이면 쇼츠 약속 v2 길이 (상품 하나 11.8~15.2초 · 모음 24.8~30.2초), 아니면 None (옛 검사 그대로)."""
    if not is_story(rec):
        return None
    return STORY_PACK_RANGE if rec.get("reel_format") == "list" else STORY_SINGLE_RANGE


def toss_link_ok(link_url: Any) -> bool:
    """토스 링크는 수익이 잡히는 쉐어링크(/_m/)만 — toss.shopping/t/ 는 수익 추적이 없음 (12/29). 토스가 아니면 True."""
    import urllib.parse

    u = urllib.parse.urlparse(str(link_url or ""))
    host = (u.hostname or "").lower()
    if not any(host == d or host.endswith("." + d) for d in ("toss.im", "toss.shopping")):
        return True
    return (u.path or "").startswith("/_m/")


def source_permission(cand: dict[str, Any] | None, *, channel_title: str = "", product_title: str = "") -> str:
    """원본 영상을 쓸 근거 — 지금 알 수 있는 것은 공식 브랜드 채널뿐 (그 밖은 'unknown' → 쇼츠 서버가 자동 발행 안 함)."""
    if isinstance(cand, dict) and is_official(cand):
        return "official_brand_channel"
    if channel_title and reel_pick.channel_is_official(channel_title, product_title):
        return "official_brand_channel"
    return "unknown"


def render_ready(res: dict[str, Any]) -> bool:
    """다 만들어졌나 — 지금 판: ok + mp4_url (동기). 약속 칸이 False 면 아직."""
    for k in SHORTS_CONTRACT["render_ready_fields"]:
        if res.get(k) is False:
            return False
    return bool(res.get("ok")) and bool(str(res.get("mp4_url") or "").strip())


def note_clean_seen(db: Any, rec: dict[str, Any], *, now: datetime | None = None) -> None:
    if clean_verdict(rec) is not None:
        try:
            db.kv_set(KV_CLEAN_SEEN, (now or datetime.now(UTC)).isoformat(timespec="seconds"))
        except Exception:  # noqa: BLE001
            pass


def clean_supported(db: Any) -> bool:
    try:
        return bool(db.kv_get(KV_CLEAN_SEEN))
    except Exception:  # noqa: BLE001
        return False


def is_official(cand: dict[str, Any]) -> bool:
    """출처가 공식 브랜드 채널 같은가 (reel_pick.channel_is_official — 채널 이름 ↔ 상품 브랜드)."""
    deal = cand.get("deal") if isinstance(cand.get("deal"), dict) else {}
    facts = ((cand.get("pick") or {}).get("facts") or {}) if isinstance(cand.get("pick"), dict) else {}
    name = str(cand.get("channel_title") or cand.get("source_credit") or "")
    return bool(reel_pick.channel_is_official(name, str(deal.get("title") or ""), str(facts.get("brand") or "")))


# 다들 겪는 짜증 하나 × 갈래 (주인 12/25 기준 ① — 한 물건 한 기능 · 사용·전후 영상이 나오게 'demo·how to use·before after')
CATEGORY_QUERIES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "kitchen": (("sink drain strainer clog demo", "oil splatter guard how to use", "garlic press easy clean demo",
                 "jar opener for weak hands demo"),
                ("싱크대 배수구 거름망 사용법", "기름 튀김 방지망 사용법")),
    "cleaning": (("electric spin scrubber grout before and after", "window squeegee no streaks demo",
                  "dust brush for blinds how to use", "pet hair remover broom demo"),
                 ("전동 청소솔 줄눈 전후", "창문 스퀴지 사용법")),
    "laundry": (("lint remover sweater before and after", "laundry ball pet hair demo", "sock clip laundry how to use"),
                ("보풀제거기 니트 전후", "세탁 망 양말 사용법")),
    "bathroom": (("shower drain hair catcher demo", "toilet brush silicone how to use", "anti fog mirror spray demo"),
                 ("배수구 머리카락 거름망 사용법", "욕실 물때 제거 솔 전후")),
    "desk": (("cable management box demo", "monitor stand drawer how to use", "keyboard cleaning gel demo"),
             ("선정리 박스 사용법", "모니터 받침대 수납 사용법")),
    "car": (("car seat gap filler demo", "car trash can how to use", "windshield cleaning tool before and after"),
            ("차량용 틈새 쿠션 사용법", "차량 유리 닦이 전후")),
    "travel": (("packing cubes compression demo", "travel shoe bag how to use", "luggage scale how to use"),
               ("압축 파우치 짐싸기 사용법", "여행용 신발 주머니 사용법")),
    "pet": (("pet hair roller reusable demo", "cat litter mat scatter demo", "dog paw cleaner cup how to use"),
            ("고양이 모래 매트 사용법", "강아지 발 세척컵 사용법")),
    "beauty_tools": (("makeup brush cleaner mat demo", "heatless hair curler how to use", "nail clipper catcher demo"),
                     ("메이크업 브러시 세척 매트 사용법", "손톱깎이 튐 방지 사용법")),
    "storage": (("under sink organizer demo", "fridge organizer bins how to use", "closet shelf divider demo"),
                ("싱크대 하부 정리대 사용법", "냉장고 정리 용기 사용법")),
}
CATEGORY_LABELS: dict[str, str] = {
    "kitchen": "주방", "cleaning": "청소", "laundry": "빨래", "bathroom": "욕실", "desk": "책상", "car": "차량",
    "travel": "여행", "pet": "반려동물", "beauty_tools": "미용 도구", "storage": "정리",
}


# ---------------------------------------------------------------- 설정 · 켜짐
def cfg_from(bot: Any) -> dict[str, Any]:
    out = dict(DEFAULTS)
    au = getattr(getattr(getattr(bot, "settings", None), "deal_reel", None), "auto", None)
    if au is not None:
        for k in DEFAULTS:
            v = getattr(au, k, None)
            if v is not None:
                out[k] = v
    return out


def _db(bot: Any) -> Any:
    return getattr(bot, "db", None)


def _kv_json(db: Any, key: str, default: Any) -> Any:
    try:
        raw = db.kv_get(key)
        val = json.loads(raw) if raw else default
    except Exception:  # noqa: BLE001
        return default
    return val if isinstance(val, type(default)) else default


def _kv_put(db: Any, key: str, val: Any) -> None:
    try:
        db.kv_set(key, json.dumps(val, ensure_ascii=False))
    except Exception as exc:  # noqa: BLE001
        log.warning("reel_auto: kv %s 저장 실패: %s", key, type(exc).__name__)


def owner_off(db: Any) -> dict[str, Any]:
    """주인이 대시보드에서 끈 기록 ({} = 안 끔)."""
    d = _kv_json(db, KV_OFF, {})
    return d if d.get("off") else {}


def set_owner_off(db: Any, off: bool, *, now: datetime | None = None) -> None:
    at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    _kv_put(db, KV_OFF, {"off": bool(off), "at": at})


def publish_paused() -> bool:
    """자동 발행 멈춤(주인 12/30)이 켜져 있나 — 코드 상수만 본다 (설정·kv 로 못 바꿈)."""
    return bool(REEL_AUTO_PUBLISH_PAUSED)


def strike_state(db: Any) -> dict[str, Any]:
    """인스타 경고 기록 ({} = 없음)."""
    if db is None:
        return {}
    d = _kv_json(db, KV_STRIKE, {})
    return d if d.get("at") else {}


def strike_text(st: dict[str, Any] | None) -> str:
    if not st:
        return ""
    kind = STRIKE_KINDS.get(str(st.get("kind") or ""), "인스타 경고")
    when = str(st.get("at") or "")[:16].replace("T", " ")
    note = str(st.get("note") or "").strip()
    n = int(st.get("n") or 1)
    return (f"⛔ {kind} 기록됨({when} UTC{' · ' + str(n) + '번' if n > 1 else ''}{' · ' + note[:60] if note else ''}) — "
            "자동 발행 멈춤 (주인이 '경고 기록 지우기'를 누를 때까지 · 미리보기 '발행'은 주인이 직접)")


def record_strike(db: Any, *, kind: str = "other", note: str = "", by: str = "owner", now: datetime | None = None) -> dict[str, Any]:
    """경고를 기록한다 (주인 12/30 — 한 번이라도 기록되면 자동 발행 멈춤). 이미 있으면 횟수만 늘리고 첫 시각은 그대로."""
    cur = strike_state(db)
    at = (now or datetime.now(UTC)).isoformat(timespec="seconds")
    doc = {
        "at": str(cur.get("at") or at),
        "last_at": at,
        "kind": kind if kind in STRIKE_KINDS else "other",
        "note": re.sub(r"\s+", " ", str(note or "")).strip()[:120],
        "by": "auto" if by == "auto" else "owner",
        "n": int(cur.get("n") or 0) + 1,
    }
    _kv_put(db, KV_STRIKE, doc)
    log_event(db, "strike", f"인스타 경고 기록({STRIKE_KINDS[doc['kind']]}{' · ' + doc['note'][:60] if doc['note'] else ''}) — 자동 발행 멈춤",
              now=now)
    return doc


def clear_strike(db: Any, *, now: datetime | None = None) -> None:
    if not strike_state(db):
        return
    _kv_put(db, KV_STRIKE, {})
    log_event(db, "strike_clear", "주인이 인스타 경고 기록을 지움 — 자동 발행 멈춤 풀림(다른 멈춤은 그대로)", now=now)


def strike_from_error(text: Any) -> bool:
    """인스타 발행 오류 글이 저작권·지식재산·커뮤니티 규정 경고로 보이나."""
    return bool(_STRIKE_ERR_RE.search(str(text or "")))


def auto_publish_block(db: Any) -> str:
    """자동 발행을 막는 까닭 ('' = 안 막음) — 코드 상수 멈춤(주인 12/30) 먼저, 그다음 인스타 경고 기록(kv)."""
    if publish_paused():
        return PUBLISH_PAUSED_NOTE
    if strike_state(db):
        return STRIKE_NOTE
    return ""


def is_on(bot: Any) -> bool:
    """완전 자동이 지금 켜져 있나 — 설정 enabled 이고 주인이 대시보드에서 끄지 않았을 때 (시험은 FORCE_OFF)."""
    if FORCE_OFF:
        return False
    if not cfg_from(bot).get("enabled"):
        return False
    db = _db(bot)
    return db is not None and not owner_off(db)


def _tz(bot: Any) -> ZoneInfo:
    try:
        return ZoneInfo(str(getattr(getattr(bot.settings, "app", None), "timezone", "") or "Asia/Seoul"))
    except Exception:  # noqa: BLE001
        return ZoneInfo("Asia/Seoul")


def _day(bot: Any, now: datetime) -> str:
    return now.astimezone(_tz(bot)).date().isoformat()


# ---------------------------------------------------------------- 발행 시각 창 (주인 12/30 R6 — 18~21시 안 매번 다른 시각)
def pub_window(bot: Any) -> tuple[int, int] | None:
    """설정 pub_window → (시작 분, 끝 분) · 없거나 틀리면 None (창 없음 = 바로 발행)."""
    w = cfg_from(bot).get("pub_window") or []
    try:
        a, b = (int(x.split(":")[0]) * 60 + int(x.split(":")[1]) for x in w)
    except (ValueError, TypeError, AttributeError):
        return None
    return (a, b) if 0 <= a < b <= 24 * 60 else None


def in_pub_window(bot: Any, now: datetime) -> bool:
    w = pub_window(bot)
    if w is None:
        return True
    local = now.astimezone(_tz(bot))
    m = local.hour * 60 + local.minute
    return w[0] <= m < w[1]


def pick_pub_slot(bot: Any, now: datetime, *, rng: random.Random | None = None) -> datetime | None:
    """창 안 무작위 발행 시각(UTC). 오늘 창이 남았으면 (지금 ~ 끝 1분 전) 안에서, 지났으면 다음 날 창 안에서. 창이 없으면 None."""
    w = pub_window(bot)
    if w is None:
        return None
    tz = _tz(bot)
    local = now.astimezone(tz)
    r = rng or _SLOT_RNG
    for add in (0, 1):
        day = local.date() + timedelta(days=add)
        base = datetime(day.year, day.month, day.day, tzinfo=tz)
        lo = max(base + timedelta(minutes=w[0]), local)
        hi = base + timedelta(minutes=w[1]) - timedelta(seconds=PUB_SLOT_EDGE_SEC)
        if lo < hi:
            span = int((hi - lo).total_seconds())
            return (lo + timedelta(seconds=r.randint(0, span))).astimezone(UTC).replace(microsecond=0)
    return None


def window_text(bot: Any) -> str:
    w = pub_window(bot)
    if w is None:
        return "창 없음"
    return f"{w[0] // 60:02d}:{w[0] % 60:02d}~{w[1] // 60:02d}:{w[1] % 60:02d}"


def _day_count(db: Any, key: str, day: str) -> int:
    return int(_kv_json(db, key, {}).get(day) or 0)


def _day_add(db: Any, key: str, day: str, n: int) -> int:
    d = _kv_json(db, key, {})
    d = {k: v for k, v in d.items() if k >= (datetime.fromisoformat(day) - timedelta(days=8)).date().isoformat()}
    d[day] = int(d.get(day) or 0) + int(n)
    _kv_put(db, key, d)
    return d[day]


def log_event(db: Any, kind: str, text: str, *, cid: str = "", reel_id: str = "", now: datetime | None = None) -> None:
    items = _kv_json(db, KV_LOG, [])
    items.append({"at": (now or datetime.now(UTC)).isoformat(timespec="seconds"), "kind": kind, "text": str(text)[:200],
                  **({"cid": cid} if cid else {}), **({"reel_id": reel_id} if reel_id else {})})
    _kv_put(db, KV_LOG, items[-LOG_KEEP:])
    log.info("reel_auto %s: %s", kind, text)


# ---------------------------------------------------------------- ① 찾기 시각표 · 검색어 묶음
def build_queries(now: datetime, slot_idx: int = 0, *, n_en: int = 4, n_ko: int = 2) -> list[tuple[str, str]]:
    """짜증 갈래를 날·칸마다 돌려 가며 영어 n_en 개(regionCode US) + 한국어 n_ko 개(KR). 같은 묶음 안에서 갈래가 겹치지 않게."""
    cats = list(CATEGORY_QUERIES)
    base = now.timetuple().tm_yday * 7 + slot_idx * 3
    out: list[tuple[str, str]] = []
    for i in range(max(0, n_en)):
        cat = cats[(base + i) % len(cats)]
        en = CATEGORY_QUERIES[cat][0]
        out.append((en[(base // len(cats) + i) % len(en)], "global"))
    for i in range(max(0, n_ko)):
        cat = cats[(base + n_en + i) % len(cats)]
        ko = CATEGORY_QUERIES[cat][1]
        out.append((ko[(base // len(cats) + i) % len(ko)], "kr"))
    return out


def query_category(q: str) -> str:
    for cat, (en, ko) in CATEGORY_QUERIES.items():
        if q in en or q in ko:
            return cat
    return ""


def due_find_slot(bot: Any, now: datetime) -> tuple[int, str] | None:
    """지금 돌 찾기 칸 (칸 번호, 'HH:MM') — 오늘 지난 칸 중 아직 안 돈 가장 늦은 것 하나 (밀린 칸은 한 번으로 합침)."""
    c = cfg_from(bot)
    local = now.astimezone(_tz(bot))
    hm = local.strftime("%H:%M")
    times = list(c.get("find_times") or [])
    done = set(_kv_json(_db(bot), KV_FIND_SLOTS, {}).get(local.date().isoformat()) or [])
    passed = [(i, t) for i, t in enumerate(times) if t <= hm]
    if not passed:
        return None
    i, t = passed[-1]
    if t in done:
        return None
    return i, t


def mark_slot(bot: Any, now: datetime, slot: str, *, also_earlier: bool = True) -> None:
    db = _db(bot)
    local = now.astimezone(_tz(bot))
    day = local.date().isoformat()
    d = _kv_json(db, KV_FIND_SLOTS, {})
    cur = set(d.get(day) or [])
    times = list(cfg_from(bot).get("find_times") or [])
    cur.add(slot)
    if also_earlier:  # 밀린 앞 칸은 다시 돌지 않는다 (한 번으로 합침)
        cur.update(t for t in times if t <= slot)
    d = {k: v for k, v in d.items() if k >= (local.date() - timedelta(days=3)).isoformat()}
    d[day] = sorted(cur)
    _kv_put(db, KV_FIND_SLOTS, d)


def yt_units_for(queries: list[tuple[str, str]]) -> int:
    return len(queries) * YT_SEARCH_UNITS + YT_EXTRA_UNITS


def next_find_text(bot: Any, now: datetime) -> str:
    local = now.astimezone(_tz(bot))
    hm = local.strftime("%H:%M")
    done = set(_kv_json(_db(bot), KV_FIND_SLOTS, {}).get(local.date().isoformat()) or [])
    for t in cfg_from(bot).get("find_times") or []:
        if t > hm and t not in done:
            return f"오늘 {t}"
    times = cfg_from(bot).get("find_times") or []
    return f"내일 {times[0]}" if times else "시각표 없음"


def score_distribution(cands: list[dict[str, Any]]) -> dict[str, Any]:
    """새 기준 점수 분포 — 기준 45 가 맞는지 볼 자료. low_only = 다른 까닭 없이 점수만 모자라 빠진 수."""
    buckets = {name: 0 for name, _lo, _hi in SCORE_BUCKETS}
    low_only = 0
    n = 0
    for c in cands:
        pk = c.get("pick") if isinstance(c, dict) and isinstance(c.get("pick"), dict) else None
        if not pk:
            continue
        n += 1
        sc = float(pk.get("score") or 0)
        for name, lo, hi in SCORE_BUCKETS:
            if lo <= sc < hi:
                buckets[name] += 1
                break
        ex = pk.get("excluded") or []
        if len(ex) == 1 and str(ex[0]).startswith("기준 점수 낮음"):
            low_only += 1
    text = " · ".join(f"{k} {v}" for k, v in buckets.items())
    return {"n": n, "buckets": buckets, "low_only": low_only, "threshold": reel_pick.MIN_TABLE_SCORE,
            "text": f"점수 분포(기준 {reel_pick.MIN_TABLE_SCORE:g}): {text} · 점수만 모자람 {low_only}"}


# ---------------------------------------------------------------- ② 자동 OK 검사
def auto_check(cand: dict[str, Any], *, reported_hit_fn: Any = None, published_fps: set[str] | None = None,
               require_official: bool = False) -> list[str]:
    """자동 OK 해도 되나 — 막는 까닭 목록 (빈 목록 = 통과). 새 기준 표 통과(가격대·한 기능·조잡 없음·종류·레퍼럴·출처)에
    더해, 주인 눈이 없으니 굳게: 출처 채널 ✓(공식·신뢰)만 · 후기·평점 ✓ 이거나 (모르지만 로켓배송·브랜드 ✓) · 영상 ✗ 아님 · 유튜브만."""
    from dealbot.publisher import ig_dm

    why: list[str] = []
    if not isinstance(cand, dict):
        return ["후보 아님"]
    pk = cand.get("pick") if isinstance(cand.get("pick"), dict) else {}
    if cand.get("auto_skip"):
        why.append(f"자동에서 뺌({cand.get('auto_skip')})")
    if cand.get("pick_state") not in (reel_pick.STATE_TABLE, reel_pick.STATE_APPROVED) or not pk.get("ok"):
        why.append("새 기준 표에 없음")
    if int(pk.get("ver") or 0) != reel_pick.PICK_VER:
        why.append("옛 판 기준")
    if cand.get("status") != "pending":
        why.append(f"대기 중 아님({cand.get('status')})")
    if str(cand.get("platform") or "youtube") != "youtube" or cand.get("manual_upload_needed"):
        why.append("유튜브 후보만 (인스타는 폰에서)")
    if not (cand.get("source_url") or cand.get("video_id")):
        why.append("영상 주소 없음")
    deal = cand.get("deal") if isinstance(cand.get("deal"), dict) else {}
    ok_ref, _ = ig_dm.check_owner_referral(deal.get("link_url"), shop=str(deal.get("shop") or ""), mall=str(deal.get("mall") or ""),
                                           topic_kind=str(deal.get("topic_kind") or "hotdeal"))
    if not ok_ref:
        why.append("주인 레퍼럴 링크 확인 실패")
    if not toss_link_ok(deal.get("link_url")):  # 토스는 /_m/ 수익 링크가 확인될 때까지 자동에서 뺌 (12/29)
        why.append("토스 링크가 /_m/ 쉐어링크 아님")
    rights_ok = reel_pick.rights_auto_ok(source_rights(cand))[0]
    checks = pk.get("checks") or {}
    if (checks.get("source") or {}).get("ok") is not True:
        why.append("출처 채널이 공식·신뢰 ✓ 아님")
    if (checks.get("video") or {}).get("ok") is False:
        why.append("요란한 영상")
    if (checks.get("price") or {}).get("ok") is not True:
        why.append("가격대 밖")
    if (checks.get("trust") or {}).get("ok") is False:
        why.append("판매처 나쁜 신호")
    v_ok = (checks.get("verified") or {}).get("ok")
    facts = pk.get("facts") or {}
    if v_ok is False:
        why.append("후기·평점 기준 밑")
    elif v_ok is None and not (facts.get("is_rocket") or facts.get("brand")):
        why.append("후기·평점 모름 + 로켓배송·브랜드도 모름")
    mm = reel_pick.types_mismatch(cand.get("title"), deal.get("title"), cand.get("description"), cand.get("keyword"))
    if mm:
        why.append(f"영상·상품 물건 다름({mm[0]} ↔ {mm[1]})")
    if require_official and not is_official(cand) and not rights_ok:
        # 원본 권리(허락·라이선스)가 있거나 공식 채널 출처만 (주인 12/29 08:3x) — 공식 채널 공개 영상은 미리보기까지만 (쇼츠 약속 v2)
        why.append("깨끗함 검사 모름 — 공식 채널 출처만 자동")
    vid = str(cand.get("video_id") or "")
    if published_fps and vid and f"vid:{vid}" in published_fps:
        why.append("이미 올린 영상")
    if cand.get("repeat_block"):  # 같은 출처 계정 되풀이 (주인 12/30 계정 보호 — reel_pick.repeat_source_why)
        why.append(str(cand["repeat_block"])[:80])
    if reported_hit_fn is not None and reported_hit_fn(cand):
        why.append("신고된 출처")
    return why


def rank_key(cand: dict[str, Any]) -> tuple[int, int, float, str]:
    """허락·라이선스 있는 영상 먼저 (쇼츠 약속 v2 — 그래야 자동 발행까지 감) → ✓ 많은 것 → 점수."""
    pk = cand.get("pick") or {}
    ok_n = sum(1 for v in (pk.get("checks") or {}).values() if isinstance(v, dict) and v.get("ok") is True)
    return (reel_pick.rights_tier(cand), -ok_n, -float(pk.get("score") or 0), str(cand.get("id") or ""))


def choose(cands: list[dict[str, Any]], **kw: Any) -> tuple[dict[str, Any] | None, dict[str, int]]:
    """통과한 후보 중 가장 좋은 것 하나 + 못 넘은 까닭별 수."""
    passed: list[dict[str, Any]] = []
    why_n: dict[str, int] = {}
    for c in cands:
        if not isinstance(c, dict) or c.get("pick_state") not in (reel_pick.STATE_TABLE,):
            continue
        why = auto_check(c, **kw)
        if why:
            key = why[0].split("(")[0]
            why_n[key] = why_n.get(key, 0) + 1
            continue
        passed.append(c)
    passed.sort(key=rank_key)
    return (passed[0] if passed else None), why_n


# ---------------------------------------------------------------- ③ 쇼츠 서버 깨끗함 · 발행 전 더 보기
def clean_verdict(rec: dict[str, Any]) -> bool | None:
    """쇼츠 서버가 준 영상 깨끗함 결과 — True(깨끗)·False(더러움: 효과음·남의 자막·워터마크 등)·None(안 줌).
    받는 꼴(어느 것이든): 답 clean_check {ok|clean: bool, dirty: bool} 또는 bool · qc.clean_video · qc.clean · qc.checks.clean_video."""
    sc = rec.get("shorts_contract") if isinstance(rec.get("shorts_contract"), dict) else {}
    cands: list[Any] = [sc.get(k) for k in SHORTS_CONTRACT["clean_fields"]] + [rec.get("clean_check")]
    qc = rec.get("qc") if isinstance(rec.get("qc"), dict) else {}
    cands += [qc.get(k) for k in SHORTS_CONTRACT["clean_qc_fields"]]
    checks = qc.get("checks") if isinstance(qc.get("checks"), dict) else {}
    cands += [checks.get(k) for k in SHORTS_CONTRACT["clean_qc_check_fields"]]
    verdict: bool | None = None
    for v in cands:
        if isinstance(v, bool):
            if v is False:
                return False
            verdict = True
        elif isinstance(v, dict):
            if v.get("dirty") is True or v.get("ok") is False or v.get("clean") is False:
                return False
            if v.get("ok") is True or v.get("clean") is True or v.get("dirty") is False:
                verdict = True
    return verdict


def clean_reason(rec: dict[str, Any]) -> str:
    sc = rec.get("shorts_contract") if isinstance(rec.get("shorts_contract"), dict) else {}
    if sc.get(SHORTS_CONTRACT["clean_reasons_field"]):
        return " · ".join(sc[SHORTS_CONTRACT["clean_reasons_field"]][:3])[:80]
    for k in SHORTS_CONTRACT["reason_fields"]:
        if isinstance(sc.get(k), str) and sc[k].strip():
            return sc[k].strip()[:80]
    qc = rec.get("qc") if isinstance(rec.get("qc"), dict) else {}
    for v in ([sc.get(k) for k in SHORTS_CONTRACT["clean_fields"]] + [rec.get("clean_check")]
              + [qc.get(k) for k in SHORTS_CONTRACT["clean_qc_fields"]] + [(qc.get("checks") or {}).get("clean_video")]):
        if isinstance(v, dict):
            r = v.get("reason") or v.get("why") or " · ".join(str(x) for x in (v.get("problems") or v.get("issues") or [])[:3])
            if r:
                return str(r)[:80]
    return "쇼츠 서버 깨끗함 검사 불합격"


def publish_gate(rec: dict[str, Any], caption: str) -> list[str]:
    """자동 발행 직전에 7항목 검사에 더해 보는 것 — 광고 고지(캡션 첫 줄·DM)·안 쓰는 말·쇼츠 깨끗함."""
    probs: list[str] = []
    first = str(caption or "").strip().splitlines()[0] if str(caption or "").strip() else ""
    if "광고" not in first:
        probs.append("캡션 첫 줄 광고 고지 없음")
    if reel_plan.has_banned(caption):
        probs.append("캡션에 안 쓰는 말")
    for part in [rec.get("deal") or {}, *[(p.get("deal") or {}) for p in rec.get("items") or [] if isinstance(p, dict)]]:
        disc = str(part.get("disclosure") or "")
        if not disc or not ("광고" in disc or "수수료" in disc):
            probs.append("광고 고지(화면·DM) 글 없음")
            break
    verdict = clean_verdict(rec)
    if verdict is False:
        probs.append("영상 깨끗함 불합격(쇼츠 서버) — " + clean_reason(rec))
    must = caption_must_include(rec)
    if must and must not in str(caption or ""):
        probs.append("캡션에 쇼츠 서버 필수 글(음악 출처) 없음")
    return probs


# ---------------------------------------------------------------- ④ 한 주 요약
def week_start(now: datetime, tz: ZoneInfo) -> datetime:
    d = now.astimezone(tz)
    return (d - timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def weekly_summary_line(bot: Any, *, now: datetime | None = None) -> str:
    """이번 주(월~오늘) 릴스: 올린 수(자동 n) · DM · 클릭."""
    from dealbot.dashboard.dealreel import DealReelDesk
    from dealbot.publisher import ig_dm

    db = _db(bot)
    tz = _tz(bot)
    now = now or datetime.now(UTC)
    start = week_start(now, tz)
    reels = (_kv_json(db, DealReelDesk.KV_KEY, {}) or {}).get("reels") or []
    pub = auto = 0
    for r in reels:
        try:
            at = datetime.fromisoformat(str(r.get("published_at") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if at.astimezone(tz) >= start:
            pub += 1
            auto += 1 if r.get("track") == AUTO_TRACK else 0
    dms = clicks = 0
    day = start
    while day.date() <= now.astimezone(tz).date():
        st = ig_dm.daily_dm_stats(db, tz_name=str(tz), now=(day + timedelta(hours=12)).astimezone(UTC))
        dms += int(st.get("dm_sent") or 0)
        clicks += int(st.get("clicks") or 0)
        day += timedelta(days=1)
    rng = f"{start.month}/{start.day}~{now.astimezone(tz).month}/{now.astimezone(tz).day}"
    return f"이번 주({rng}) 딜 릴스 {pub}편 올림 (완전 자동 {auto}) · DM {dms}건 · 클릭 {clicks}회"


def maybe_weekly_summary(bot: Any, now: datetime) -> str:
    """일요일 20시 뒤 한 번 — 저녁 정리 줄(notifier.summary)에."""
    if not cfg_from(bot).get("weekly_summary"):
        return ""
    local = now.astimezone(_tz(bot))
    if local.weekday() != 6 or local.hour < WEEKLY_SUMMARY_HOUR:
        return ""
    wk = reel_pick.week_key(now, str(_tz(bot)))
    db = _db(bot)
    if str(db.kv_get(KV_WEEK_SENT) or "") == wk:
        return ""
    line = weekly_summary_line(bot, now=now)
    notifier = getattr(bot, "notifier", None)
    if notifier is not None and hasattr(notifier, "summary"):
        try:
            notifier.summary("reels_week", line, replace=True)
        except Exception as exc:  # noqa: BLE001
            log.warning("reel_auto: 한 주 요약 실패: %s", type(exc).__name__)
    db.kv_set(KV_WEEK_SENT, wk)
    log_event(db, "week", line, now=now)
    return line


# ---------------------------------------------------------------- tick (reel_finder.tick 1분 주기)
def youtube_ready(desk: Any) -> bool:
    import os

    return bool(os.environ.get("YOUTUBE_API_KEY", "").strip()) or getattr(desk, "youtube_fetch_fn", None) is not None


async def run_find(bot: Any, desk: Any, now: datetime, slot_idx: int, slot: str) -> dict[str, Any]:
    """시각표 칸 하나의 '후보 새로 찾기' — 유튜브 몫이 남았을 때만."""
    c = cfg_from(bot)
    db = _db(bot)
    day = _day(bot, now)
    queries = build_queries(now, slot_idx, n_en=int(c["queries_en"]), n_ko=int(c["queries_ko"]))
    units = yt_units_for(queries)
    used = _day_count(db, KV_YT_UNITS, day)
    cap = int(c["youtube_units_day"])
    mark_slot(bot, now, slot)
    if not queries:
        return {"ok": False, "skipped": "no_queries"}
    if used + units > cap:
        log_event(db, "find_skip", f"{slot} 찾기 건너뜀 — 유튜브 몫 {used}+{units} > 하루 {cap}", now=now)
        return {"ok": False, "skipped": "yt_quota", "used": used, "cap": cap}
    _day_add(db, KV_YT_UNITS, day, units)  # 부르기 전에 센다 (실패해도 몫은 썼을 수 있음)
    res = await desk.find_candidates(queries=queries)
    try:
        from dealbot.dashboard import reel_finder

        dist = score_distribution(reel_finder.load_candidates(db))
        dist["at"] = now.isoformat(timespec="seconds")
        _kv_put(db, KV_SCORES, dist)
        log.info("reel_auto: %s", dist["text"])
    except Exception:  # noqa: BLE001
        dist = {}
    cats = "·".join(dict.fromkeys(CATEGORY_LABELS.get(query_category(q), "") for q, _ in queries if query_category(q)))
    log_event(db, "find", f"{slot} 찾기 ({cats}) — {res.get('summary_text') or ''} · 유튜브 몫 {used + units}/{cap}", now=now)
    return {**res, "queries": queries, "yt_units": used + units}


def pending_jobs(db: Any) -> dict[str, dict[str, Any]]:
    d = _kv_json(db, KV_JOBS, {})
    return {str(k): v for k, v in d.items() if isinstance(v, dict)}


def save_jobs(db: Any, jobs: dict[str, dict[str, Any]]) -> None:
    _kv_put(db, KV_JOBS, jobs)


def due_jobs(db: Any, now: datetime) -> list[str]:
    at = now.isoformat(timespec="seconds")
    return [jid for jid, j in pending_jobs(db).items() if str(j.get("next_poll_at") or "") <= at]


async def tick(bot: Any, desk: Any, *, now: datetime | None = None) -> list[str]:
    ran: list[str] = []
    now = now or datetime.now(UTC)
    db = _db(bot)
    # 쇼츠 서버 제작 일 확인 (30초 간격 · 뒤에서 — 자동을 꺼도 이미 맡긴 일은 끝까지 받아서 미리보기에 둠)
    if desk is not None and db is not None and hasattr(desk, "start_job_poll") and due_jobs(db, now):
        if desk.start_job_poll(now=now):
            ran.append("reel_auto_jobs")
    if not is_on(bot) or desk is None:
        return ran
    try:
        if maybe_weekly_summary(bot, now):
            ran.append("reel_auto_week")
    except Exception:  # noqa: BLE001
        log.exception("reel_auto: 한 주 요약 실패")
    slot = due_find_slot(bot, now)
    if slot is not None and youtube_ready(desk):
        res = await run_find(bot, desk, now, slot[0], slot[1])
        ran.append(f"reel_auto_find:{res.get('added', 0) if res.get('ok', True) else res.get('skipped')}")
    if desk.start_auto_cycle(now=now):
        ran.append("reel_auto_cycle")
    return ran
