"""쇼핑 릴스 후보 고르기 — 주인 12/30 12:3x 결정 (ops-board owner_decisions.md · 쇼츠 총괄 6 전달).

원본 = 실제 그 상품이 나오는 유튜브·인스타의 실제 사용 영상을 퍼와 우리 자막·효과 ('그냥 퍼오는걸로') · 스톡·AI 영상 금지.
  1. 후보 점수·거르기: 앞 3초 '불편→해결' 가점(글에서 — 가산만) · 영상 속 물건 ≠ 연결 상품이면 탈락(gate) + 근거를 후보 행에 ·
     신박함 먼저 · '예쁜 영상'만이면 감점 · 브랜드·판매자 공식 영상 먼저(rights_tier 1순위 그대로).
  2. 계정 보호: 같은 출처 계정 14일 1편(설정) · 원본 소리 끔·화면 출처 표기(쇼츠 서버 계약 칸) · 내려 달라 → 내림·출처 영구 제외
     (이미 있는 장치 고정) · 인스타 경고가 한 번이라도 기록되면 자동 발행 멈춤(kv · '경고 받음' 단추 · 발행 오류 글).
모두 가짜 (유튜브·쿠팡·쇼츠 서버·인스타 실제 요청 0)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import test_deal_reel_auto_1229 as A
from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import DealReelPickConfig, Settings
from dealbot.dashboard import dealreel, reel_auto, reel_finder, reel_pick
from dealbot.dashboard.webapp import STATIC_DIR

pytestmark = [pytest.mark.pick_gate, pytest.mark.reel_auto]

API = "/dashboard/api/dealreel"
NOW = datetime(2026, 12, 30, 5, 0, tzinfo=UTC)
SRC = Path(__file__).resolve().parents[1] / "src" / "dealbot" / "dashboard"


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-1230s")
    monkeypatch.delenv("KAKAO_REST_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    object.__setattr__(b.settings.secrets, "public_domain", "deal.example.test")
    object.__setattr__(b.settings.deal_reel.auto, "pub_window", [])
    b.notifier = A.FakeNotifier()  # type: ignore[assignment]
    yield b
    b.db.close()


def _plain(n: int = 1, video_title: str = "Electric spin scrubber", **over: Any) -> dict[str, Any]:
    """문제 낱말 없는 상품명 (예쁜 영상 감점 크기를 보려고)."""
    return A._cand(n, "필립스 전동 청소솔 30cm", video_title=video_title, **over)


# ---------------------------------------------------------------- 운영 상수는 그대로 (건드리지 않음)
def test_owner_constants_untouched() -> None:
    auto_src = (SRC / "reel_auto.py").read_text(encoding="utf-8")
    assert "\nREEL_AUTO_PUBLISH_PAUSED = True\n" in auto_src          # 자동 발행 멈춤 (conftest 가 옛 흐름 시험에서만 풂)
    assert dealreel.STOCK_AUTO_ENABLED is False                       # 스톡·AI 영상 금지
    assert reel_pick.PICK_VER == 5


# ---------------------------------------------------------------- 1. 앞 3초 '불편 → 해결' — 가산만
def test_hook_signal_from_title_desc_transcript_and_scenes() -> None:
    both, b1 = reel_pick.hook_check({"title": "Tired of hair clogging the drain? Fixed in seconds", "description": ""})
    assert both["ok"] is True and b1 == 10.0 and "불편" in both["text"] and "해결" in both["text"]
    one, b2 = reel_pick.hook_check({"title": "샤워 배수구 거름망", "description": "머리카락 귀찮을 때 " + "x" * 300})
    assert one["ok"] is None and b2 == 4.0 and "설명 앞부분" in one["src"]
    # 설명 뒷부분(120자 뒤)은 앞 3초로 보지 않음
    late, b3 = reel_pick.hook_check({"title": "샤워 배수구 거름망", "description": "x" * 200 + " 귀찮 한 번에"})
    assert late["ok"] is None and b3 == 0.0
    # 자막 앞부분 · 쇼츠 서버 장면 정보 앞 3초 (있으면)
    tr, b4 = reel_pick.hook_check({"title": "drain catcher", "transcript": "so annoying... now it's easy"})
    assert tr["ok"] is True and b4 == 10.0 and "자막 앞부분" in tr["src"]
    sc, b5 = reel_pick.hook_check({"title": "drain catcher", "scenes": [{"t": 0.4, "label": "불편 — 머리카락 막힘"},
                                                                      {"t": 1.8, "text": "한 번에 쏙"}, {"t": 6.0, "text": "struggle"}]})
    assert sc["ok"] is True and b5 == 10.0 and sc["src"] == "장면 앞 3초"
    late_sc, b6 = reel_pick.hook_check({"title": "drain catcher", "scenes": [{"t": 4.0, "text": "귀찮 한 번에"}]})
    assert late_sc["ok"] is None and b6 == 0.0                         # 3초 뒤 장면은 안 봄


def test_hook_is_bonus_only_never_penalty() -> None:
    with_hook = reel_pick.evaluate(_plain(video_title="Electric spin scrubber — tired of grout? clean it in seconds"))
    no_hook = reel_pick.evaluate(_plain())
    assert no_hook["hook"]["ok"] is None and "감점 없음" in no_hook["hook"]["text"]
    assert no_hook["ok"] is True and not any("3초" in x for x in no_hook["excluded"])   # 신호가 없어도 빼지 않음
    assert with_hook["hook"]["ok"] is True and with_hook["score"] > no_hook["score"]


# ---------------------------------------------------------------- 1. 영상 속 물건 = 연결 상품 (gate + 근거)
def test_object_match_gate_and_evidence_on_row() -> None:
    ok = reel_pick.evaluate(A._cand(1))
    assert ok["match"]["ok"] is True and "청소솔" in ok["match"]["text"] and ok["ok"] is True
    bad_c = A._cand(2, "샤오미 무선 핸디 청소기 차량용", video_title="Floor scrubber machine demo before and after")
    bad = reel_pick.evaluate(bad_c)
    assert bad["match"]["ok"] is False and "탈락" in bad["match"]["text"]
    assert bad["ok"] is False and bad["excluded"][0].startswith("영상·상품 물건 다름")   # 감점이 아니라 탈락
    assert reel_auto.auto_check({**bad_c, "pick": bad, "pick_state": "table"})              # 자동 OK 도 막힘
    unknown = reel_pick.evaluate(A._cand(3, "필립스 욕실 물때 제거 30cm", video_title="bathroom mold before and after"))
    assert unknown["match"]["ok"] is None and unknown["ok"] is True                       # 모르면 막지 않음 (표에 '?')
    # 후보 표 행에 근거
    cands = [A._cand(1), bad_c]
    assert reel_pick.annotate(cands, reels=[]) is True
    table = reel_pick.build_table(cands, _Db())
    row = table["rows"][0]
    assert row["id"] == "rc_a1" and row["match"]["ok"] is True and row["hook"] is not None
    assert table["excluded_counts"].get("영상·상품 물건 다름") == 1
    assert "영상 물건 = 상품" in table["criteria_1230"] or "영상 속 물건" in table["criteria_1230"]
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "r.match" in js and "영상 물건 = 상품" in js and "r.hook" in js and "pt.criteria_1230" in js


# ---------------------------------------------------------------- 1. 신박함 먼저 · '예쁜 영상' 감점
def test_pretty_video_penalty_and_novelty_bonus() -> None:
    base = reel_pick.evaluate(_plain())
    pretty = reel_pick.evaluate(_plain(video_title="Electric spin scrubber cozy aesthetic vlog"))
    assert base["score"] - pretty["score"] == pytest.approx(reel_pick.PRETTY_ONLY_PENALTY)
    assert any("예쁜 영상" in f for f in pretty["flags"])
    # 불편 해결 신호가 같이 있으면 조금만
    mixed = reel_pick.evaluate(A._cand(1, video_title="Electric spin scrubber unboxing — bathroom mold"))
    ctrl = reel_pick.evaluate(A._cand(1, video_title="Electric spin scrubber — bathroom mold"))
    assert ctrl["score"] - mixed["score"] == pytest.approx(reel_pick.PRETTY_MIXED_PENALTY)
    # 하울·언박싱만 = 감점 · ASMR 은 원래대로 요란한 영상으로 탈락
    assert reel_pick.evaluate(_plain(video_title="Spin scrubber haul"))["score"] < base["score"]
    asmr = reel_pick.evaluate(_plain(video_title="Electric spin scrubber ASMR"))
    assert asmr["ok"] is False and any("요란한 영상" in x for x in asmr["excluded"])
    novel = reel_pick.evaluate(_plain(video_title="Electric spin scrubber — genius invention"))
    assert novel["score"] - base["score"] == pytest.approx(reel_pick.NOVEL_BONUS) and any("신박" in f for f in novel["flags"])


# ---------------------------------------------------------------- 1. 브랜드·판매자 공식 영상 먼저 (rights_tier 1순위)
def test_official_brand_video_ranks_first() -> None:
    official = _plain(1, score=0.0)
    official.pop("source_rights")                      # 공식 채널 공개 영상 = official_public (tier 1)
    other = A._cand(2, video_title="Electric spin scrubber — tired of grout? clean it in seconds · genius",
                    channel_title="Clean Daily Lab", channel_id="UCother2", source_credit="@cleandaily", score=100.0)
    other.pop("source_rights")                         # 권리 모름 (tier 2)
    licensed = A._cand(3, score=0.0)                   # brand_authorized (tier 0)
    cands = [other, official, licensed]
    reel_pick.annotate(cands, reels=[])
    assert all(c["pick_state"] == "table" for c in cands)
    assert other["pick"]["score"] > official["pick"]["score"]
    rows = reel_pick.build_table(cands, _Db())["rows"]
    assert [r["id"] for r in rows] == ["rc_a3", "rc_a1", "rc_a2"]          # 점수가 낮아도 허락 → 공식 → 모름
    assert [r["rights_tier"] for r in rows] == [0, 1, 2]
    assert sorted(cands, key=reel_auto.rank_key)[0]["id"] == "rc_a3"
    assert sorted([other, official], key=reel_auto.rank_key)[0]["id"] == "rc_a1"


# ---------------------------------------------------------------- 2. 같은 출처 계정 되풀이 금지 (14일 1편)
def _reel(ch: str, credit: str, at: datetime, *, cid: str = "rc_zz", vid: str = "ytZZ", status: str = "published") -> dict[str, Any]:
    return {"id": "rl_aaaaaaaa01", "status": status, "candidate_id": cid, "source_video_id": vid, "source_credit": credit,
            "source_channel_id": ch, "created_at": at.isoformat(timespec="seconds"),
            "published_at": at.isoformat(timespec="seconds") if status == "published" else ""}


class _Db:
    def __init__(self, kv: dict[str, str] | None = None) -> None:
        self.kv = dict(kv or {})

    def kv_get(self, k: str) -> str | None:
        return self.kv.get(k)

    def kv_set(self, k: str, v: str) -> None:
        self.kv[k] = v


def test_repeat_source_account_blocked_for_14_days() -> None:
    assert DealReelPickConfig().repeat_source_days == 14 and DealReelPickConfig().repeat_source_max == 1
    assert reel_pick.DEFAULTS["repeat_source_days"] == 14 and reel_pick.DEFAULTS["repeat_source_max"] == 1
    c = A._cand(2, channel_id="UCsame", source_credit="@same")
    recent = [_reel("UCsame", "@same", NOW - timedelta(days=3))]
    cands = [c]
    assert reel_pick.annotate(cands, reels=recent, now=NOW) is True
    assert c["pick"]["ok"] is True and c["pick_state"] == "excluded" and "같은 출처 계정 되풀이" in c["repeat_block"]
    assert "최근 14일 1편" in c["repeat_block"]
    t = reel_pick.build_table(cands, _Db(), now=NOW)
    assert t["rows"] == [] and t["excluded_counts"].get("같은 출처 계정 되풀이") == 1
    assert any("같은 출처 계정" in w for w in reel_auto.auto_check(c))
    # 14일이 지나면 다시 표로
    assert reel_pick.annotate(cands, reels=recent, now=NOW + timedelta(days=12)) is True
    assert "repeat_block" not in c and c["pick_state"] == "table"
    # reels 를 안 주면 전에 적힌 것 그대로 (부르는 곳마다 다르게 풀리지 않게)
    c["repeat_block"] = "같은 출처 계정 되풀이(시험)"
    reel_pick.annotate(cands)
    assert c["pick_state"] == "excluded" and c["repeat_block"]


def test_repeat_source_keys_and_exceptions() -> None:
    at = NOW - timedelta(days=1)
    c = A._cand(5, channel_id="UCx", source_credit="@brand5")
    # 표시 이름으로도 (채널 ID 없는 옛 기록) · 인스타 계정(ig:) · 모음 릴스 items
    assert reel_pick.repeat_source_why(c, [_reel("", "@Brand5", at)], now=NOW)
    ig = A._cand(6, platform="instagram", channel_id="ig:homefinds", source_credit="@homefinds")
    assert reel_pick.repeat_source_why(ig, [_reel("ig:homefinds", "@other", at)], now=NOW)
    pack = {"id": "rl_pack00001", "status": "published", "published_at": at.isoformat(), "items": [
        {"source_credit": "@a", "source_channel_id": "UCa", "candidate_id": "rc_q1"},
        {"source_credit": "@b", "source_channel_id": "UCx", "candidate_id": "rc_q2"}]}
    assert reel_pick.repeat_source_why(c, [pack], now=NOW)
    # 이 후보 자신으로 만든 릴스는 안 셈 · 다른 계정은 안 셈 · 오래된 것은 안 셈
    assert reel_pick.repeat_source_why(c, [_reel("UCx", "@brand5", at, cid="rc_a5")], now=NOW) == ""
    assert reel_pick.repeat_source_why(c, [_reel("UCx", "@brand5", at, vid="ytAuto00005")], now=NOW) == ""
    assert reel_pick.repeat_source_why(c, [_reel("UCy", "@zzz", at)], now=NOW) == ""
    assert reel_pick.repeat_source_why(c, [_reel("UCx", "@brand5", NOW - timedelta(days=15))], now=NOW) == ""
    # 설정: 0 = 안 봄 · 2편까지면 1편 쓴 계정은 됨
    assert reel_pick.repeat_source_why(c, [_reel("UCx", "", at)], {"repeat_source_days": 0}, now=NOW) == ""
    assert reel_pick.repeat_source_why(c, [_reel("UCx", "", at)], {"repeat_source_max": 2}, now=NOW) == ""
    assert reel_pick.repeat_source_why(c, [_reel("UCx", "", at), {**_reel("UCx", "", at), "id": "rl_b2"}],
                                       {"repeat_source_max": 2}, now=NOW)


def test_reels_from_db_reads_store_copy() -> None:
    db = _Db({"dealreel:store": json.dumps({"reels": [_reel("UCx", "@a", NOW)]})})
    assert reel_pick.reels_from_db(db)[0]["source_channel_id"] == "UCx"
    assert reel_pick.reels_from_db(_Db({"dealreel:store": "{깨짐"})) == []


async def test_desk_auto_skips_same_source_after_first_reel(bot: DealBot) -> None:
    desk = A._desk(bot)
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher([])
    c1 = A._cand(1, channel_id="UCsame", source_credit="@samechan")
    c2 = A._cand(2, "필립스 전동 청소솔 욕실 물때 제거", channel_id="UCsame", source_credit="@samechan",
                 video_title="Philips spin scrubber demo before and after")
    reel_finder.save_candidates(bot.db, [c1, c2])
    await desk.auto_cycle(now=datetime.now(UTC))
    assert len(calls) == 1
    made = calls[0]["source_url"]
    st, state, _ = await get_json(bot, f"{API}/state", h)
    assert st == 200
    other = next(c for c in reel_finder.load_candidates(bot.db) if c["source_url"] != made)
    assert other["pick_state"] == "excluded" and "같은 출처 계정 되풀이" in other["repeat_block"]
    assert state["pick_table"]["excluded_counts"].get("같은 출처 계정 되풀이") == 1
    # 주인 OK 도 안 됨 (표에 없는 후보)
    st, d, _ = await post_json(bot, f"{API}/pick_approve", {"candidate_id": other["id"]}, h)
    assert st == 409 and "같은 출처 계정" in d["text"]


# ---------------------------------------------------------------- 2. 원본 소리 끔 · 출처 표기 (쇼츠 서버 계약 칸)
async def test_single_payload_mutes_source_audio_and_credits(bot: DealBot) -> None:
    desk = A._desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher(pub_log)
    reel_finder.save_candidates(bot.db, [A._cand(1)])
    await desk.auto_cycle(now=datetime.now(UTC))
    p = calls[0]
    assert p["source_audio"] == "mute" and p["source_credit_overlay"] is True and p["source_credit"] == "@brand1"
    assert reel_auto.SHORTS_CONTRACT["source_audio_field"] == "source_audio"
    assert reel_auto.SHORTS_CONTRACT["credit_overlay_field"] == "source_credit_overlay"
    assert pub_log and "영상: @brand1" in pub_log[0][1]                  # 캡션 출처 표기 그대로


async def test_list_payload_mutes_source_audio(bot: DealBot) -> None:
    from test_deal_reel_list_cardbg_1230 import IMGS, _send

    p = await _send(bot, IMGS)
    assert p["source_audio"] == "mute" and p["source_credit_overlay"] is True
    assert all(it.get("source_credit") for it in p["items"])


# ---------------------------------------------------------------- 2. 내려 달라 → 바로 내림 · 출처 영구 제외 (이미 있는 장치)
async def test_takedown_removes_and_blocks_source_forever(bot: DealBot) -> None:
    desk = A._desk(bot)
    h = session_headers(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts(calls)
    desk.publish_fn = A._publisher(pub_log)
    reel_finder.save_candidates(bot.db, [A._cand(1)])
    await desk.auto_cycle(now=datetime.now(UTC))
    rec = desk._load()["reels"][0]
    assert rec["status"] == "published"
    st, d, _ = await post_json(bot, f"{API}/status", {"reel_id": rec["id"], "status": "deleted", "reason": "원작자 내려 달라 연락"}, h)
    assert st == 200 and d["ok"]
    doc = desk._load()
    assert doc["reels"][0]["status"] == "deleted" and doc["reels"][0]["dm_enabled"] is False
    rep = doc["reported_sources"]
    assert "ch:UCauto1" in rep and "brand1" in rep and "url:youtube:ytAuto00001" in rep
    assert json.loads(bot.db.kv_get(dealreel.KV_REPORTED) or "{}").get("ch:UCauto1")   # kv 사본에도 (영구)
    # 같은 채널 다른 영상은 어느 길로도 다시 안 씀
    _, err = await desk._render_record(deal=A._deal(9, "필립스 전동 청소솔", 29900), source_credit="@renamed",
                                       video_url="https://www.youtube.com/shorts/ytOther00009", source_channel_id="UCauto1",
                                       source_url="https://www.youtube.com/shorts/ytOther00009")
    assert err is not None and err[1] == "reported_source"
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "신고·삭제 처리" in js and "#\\/deal\\/takedown\\/" in js


# ---------------------------------------------------------------- 2. 인스타 경고 → 자동 발행 멈춤
async def test_strike_button_pauses_auto_publish_until_cleared(bot: DealBot) -> None:
    assert reel_auto.publish_paused() is False      # conftest 가 코드 상수 멈춤을 풀어 둔 상태에서 경고만 본다
    desk = A._desk(bot)
    h = session_headers(bot)
    pub_log: list[tuple[str, str]] = []
    desk.shorts_call_fn = A._shorts([])
    desk.publish_fn = A._publisher(pub_log)
    st, d, _ = await post_json(bot, f"{API}/strike", {"action": "record", "kind": "copyright", "note": "릴스 저작권 경고"}, h)
    assert st == 200 and d["ok"] and d["strike"] is True and d["auto"]["strike"] is True
    assert reel_auto.auto_publish_block(bot.db) == reel_auto.STRIKE_NOTE
    reel_finder.save_candidates(bot.db, [A._cand(1)])
    res = await desk.auto_cycle(now=datetime.now(UTC))
    assert pub_log == [] and res["produced"]["publish"]["code"] == "paused", res
    rec = desk._load()["reels"][0]
    assert rec["status"] == "preview" and rec["auto_pub_paused"] == reel_auto.STRIKE_NOTE
    st, state, _ = await get_json(bot, f"{API}/state", h)
    a = state["auto"]
    assert a["strike"] is True and "저작권 경고" in a["strike_text"] and "자동 발행 멈춤" in a["strike_text"]
    assert a["ready"][0]["paused"] is True
    js = (STATIC_DIR / "dealreel.js").read_text(encoding="utf-8")
    assert "a.strike" in js and "인스타 경고 받음" in js and "경고 기록 지우기" in js and "'strike'" in js
    # 주인이 직접 '발행' 은 됨 (멈춤은 자동 발행만)
    # 지우면 다시 자동
    st, d, _ = await post_json(bot, f"{API}/strike", {"action": "clear"}, h)
    assert st == 200 and d["strike"] is False and reel_auto.auto_publish_block(bot.db) == ""
    desk._auto_last = None
    await desk.auto_cycle(now=datetime.now(UTC) + timedelta(minutes=3))
    assert len(pub_log) == 1
    st, d, _ = await post_json(bot, f"{API}/strike", {"action": "nope"}, h)
    assert st == 400


async def test_strike_recorded_from_instagram_publish_error(bot: DealBot) -> None:
    desk = A._desk(bot)
    h = session_headers(bot)

    async def fail_publish(_v: str, _c: str) -> SimpleNamespace:
        return SimpleNamespace(ok=False, error="(#10) This content may violate copyright — intellectual property")

    desk.shorts_call_fn = A._shorts([])
    desk.publish_fn = fail_publish
    reel_finder.save_candidates(bot.db, [A._cand(1)])
    await desk.auto_cycle(now=datetime.now(UTC))
    st0 = reel_auto.strike_state(bot.db)
    assert st0 and st0["by"] == "auto" and st0["kind"] == "ig_error" and "copyright" in st0["note"]
    assert reel_auto.auto_publish_block(bot.db) == reel_auto.STRIKE_NOTE
    # 보통 오류는 경고로 안 봄
    assert reel_auto.strike_from_error("Media upload timed out") is False
    assert reel_auto.strike_from_error("저작권 침해 신고로 게시물이 삭제되었습니다") is True
    # 두 번째 기록은 횟수만 늘림 (첫 시각 그대로)
    first_at = st0["at"]
    st1 = reel_auto.record_strike(bot.db, kind="community", note="커뮤니티 규정")
    assert st1["n"] == 2 and st1["at"] == first_at
    _ = h


def test_strike_state_helpers_tolerant() -> None:
    db = _Db()
    assert reel_auto.strike_state(db) == {} and reel_auto.strike_text({}) == ""
    db.kv[reel_auto.KV_STRIKE] = "{깨짐"
    assert reel_auto.strike_state(db) == {}
    reel_auto.record_strike(db, kind="weird", note="  a \n b ")
    st = reel_auto.strike_state(db)
    assert st["kind"] == "other" and st["note"] == "a b" and st["by"] == "owner"
    reel_auto.clear_strike(db)
    assert reel_auto.strike_state(db) == {}
    assert reel_auto.strike_state(None) == {}
