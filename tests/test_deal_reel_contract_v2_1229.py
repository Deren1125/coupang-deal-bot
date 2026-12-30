"""쇼츠 서버 '쇼핑 릴스 약속 v2' 딜봇 쪽 (쇼츠 총괄 6 12/29 · 주인 12/29 '쇼핑 릴스 발행까지 완전 자동 — 안전장치는 그대로').

1. 장면표 ver 2 (역할·글 16자·'~함' 없음·안 쓰는 말 없음·불편 컷 먼저 · 모음 원본 50% 아래) · 모음도 장면표를 같이 보냄
2. 답 칸 (clean·clean_reasons·auto_publish_ok·caption_must_include·edit_style …) · 422 rejected = 그 후보 버림(다시 안 보냄) · clean null = 미리보기만
3. async_job → 202 + job_id → 30초마다 일 확인 (tick 안에서 · sleep 없음) → done + auto_publish_ok true 일 때만 발행 · 40분 넘으면 그만둠 + 알림
4. story_v1 길이 · caption_must_include 그대로 · source_rights 종류 · official_public·빈 값 = 미리보기만
5. 토스: /_m/ 만 (toss.im·toss.shopping 둘 다) · /t/ 막음
6. 허락·라이선스 영상 먼저
모두 가짜 (유튜브·쿠팡·쇼츠 서버·인스타 실제 요청 0)."""

from __future__ import annotations

import io
import json
import urllib.error
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from dash_helpers import push_settings
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import dealreel, reel_auto, reel_finder, reel_pick, reel_plan
from dealbot.publisher import ig_dm

SEEN = (datetime.now(UTC) - timedelta(hours=2)).isoformat(timespec="seconds")
MUSIC = "🎵 Music: Calm Morning — Mixkit Free License"
BRAND_OK = {"kind": "brand_authorized", "note": "브랜드 허락 메일 12/29"}


def _deal(n: int, title: str, price: int, **over: Any) -> dict[str, Any]:
    base = {
        "deal_id": f"cp_v{n}", "product_id": f"coupang:v{n}", "title": title, "price": price, "regular_price": price,
        "mall": "쿠팡", "shop": "coupang", "link_url": f"https://link.coupang.com/a/bV2x{n}", "price_checked_at": SEEN,
        "is_rocket": True, "rating": 4.7, "review_count": 1800,
    }
    base.update(over)
    return base


def _cand(n: int, title: str = "필립스 전동 청소솔 욕실 물때 제거 30cm", price: int = 29900, *,
          deal_over: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    base = {
        "id": f"rc_v{n}", "video_id": f"ytV2xx0000{n}", "platform": "youtube",
        "title": "Electric spin scrubber demo - bathroom mold before and after", "description": "Official demo",
        "channel_title": f"Philips Home {n}", "channel_id": f"UCv2{n}", "source_credit": f"@brand{n}",
        "channel_country": "US", "channel_subs": 150000, "source_url": f"https://www.youtube.com/shorts/ytV2xx0000{n}",
        "score": 70.0, "has_referral": True, "status": "pending", "note": "", "keyword": "전동 청소솔",
        "video_category": "cleaning", "created_at": SEEN, "duration_sec": 20.0, "deal": _deal(n, title, price),
        "source_rights": dict(BRAND_OK),
    }
    base["deal"].update(deal_over or {})
    base.update(over)
    return base


class FakeNotifier:
    def __init__(self) -> None:
        self.alerts: list[dict[str, Any]] = []

    async def alert(self, kind: str, tg: Any, text: str, **kw: Any) -> None:
        self.alerts.append({"kind": kind, "text": text, **kw})

    def summary(self, cat: str, text: str, *, replace: bool = False) -> None:
        pass

    def resolve(self, *keys: str) -> None:
        pass


@pytest.fixture
def bot(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-v2")
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    object.__setattr__(b.settings.secrets, "public_domain", "deal.example.test")
    object.__setattr__(b.settings.deal_reel.auto, "pub_window", [])  # 발행 시각 창(주인 12/30 R6)은 test_deal_reel_owner_1230 이 봄
    b.notifier = FakeNotifier()  # type: ignore[assignment]
    yield b
    b.db.close()


def _desk(bot: DealBot) -> Any:
    return bot.dashboard.api.dealreel  # type: ignore[union-attr]


def _done_body(payload: dict[str, Any], **over: Any) -> dict[str, Any]:
    rights = payload.get("source_rights") or {}
    body = {
        "ok": True, "mp4_url": f"/o-demo/deal_reels/{payload['deal_id']}.mp4", "duration_sec": 13.4,
        "rendered_price": f"{payload['price']:,}원", "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 13.4}},
        "clean": True, "clean_reasons": [], "items_clean": [True], "edit_style": "story_v1",
        "auto_publish_ok": rights.get("kind") in reel_pick.RIGHTS_AUTO_KINDS, "auto_publish_reasons": [],
        "caption_must_include": MUSIC, "music": {"title": "Calm Morning", "license": "Mixkit"},
    }
    body.update(over)
    return body


def _publisher(log: list[tuple[str, str]]):  # type: ignore[no-untyped-def]
    async def fake_publish(vurl: str, cap: str) -> SimpleNamespace:
        log.append((vurl, cap))
        return SimpleNamespace(ok=True, message_id=1789000500 + len(log))

    return fake_publish


# ---------------------------------------------------------------- 1. 장면표 ver 2
def _approved(*cs: dict[str, Any]) -> list[dict[str, Any]]:
    out = list(cs)
    reel_pick.annotate(out)
    for c in out:
        c["pick_state"] = "approved"
        c["pick"]["checks"]["video"] = {"ok": True, "text": "사용 영상"}
    return out


def _three() -> list[dict[str, Any]]:
    return _approved(_cand(1), _cand(2, "조셉조셉 자석 양념통 선반 스테인리스", 19900, keyword="양념통 선반"), _cand(3, "락앤락 냉장고 정리 용기 6개입", 24900, keyword="냉장고 정리"))


@pytest.mark.pick_gate
def test_storyboard_v2_single_shape_and_rules() -> None:
    c = _approved(_cand(1))[0]
    sb = reel_plan.storyboard_v2([c], reel_plan.FORMAT_SINGLE)
    assert set(sb) == {"ver", "format", "shots"} and sb["ver"] == 2 and sb["format"] == "single"
    assert sb["shots"][0]["role"] == "pain"                                          # 불편 컷 먼저
    assert all(s["role"] in reel_plan.SB_ROLES and s["item"] == 0 and set(s) == {"role", "text", "item", "clip"} for s in sb["shots"])
    for s in sb["shots"]:
        for line in s["text"].split("\n"):
            assert len(line) <= 16 and not line.endswith("함") and not reel_plan.has_banned(line)
    assert all(s["clip"] is None for s in sb["shots"] if s["role"] in ("name", "fact", "trust"))   # 카드는 원본 없음
    assert any(s["clip"] and s["clip"]["end"] - s["clip"]["start"] < 4 for s in sb["shots"])
    assert not any("CTA" in s["text"] or "DM" in s["text"] for s in sb["shots"])    # 끝 CTA 는 쇼츠 서버가 정함
    assert reel_plan.storyboard_problems(sb) == []
    # 영상 길이를 모르면 구간을 지어내지 않음
    nodur = _approved(_cand(2, duration_sec=None))[0]
    assert all(s["clip"] is None for s in reel_plan.storyboard_v2([nodur], "single")["shots"])


def test_storyboard_problems_catches_server_400_cases() -> None:
    good = {"ver": 2, "format": "single", "shots": [{"role": "pain", "text": "물때 때문에 번거로워요", "item": 0, "clip": None}]}
    assert reel_plan.storyboard_problems(good) == []
    bad = json.loads(json.dumps(good))
    bad["shots"][0]["text"] = "이 정도면 정말 너무 깔끔하고 좋은 물건"                      # 17자+
    assert any("16자" in p for p in reel_plan.storyboard_problems(bad))
    bad["shots"][0]["text"] = "청소 끝 깔끔함"
    assert any("'~함'" in p for p in reel_plan.storyboard_problems(bad))
    bad["shots"][0]["text"] = "최저가 청소솔"
    assert any("안 쓰는 말" in p for p in reel_plan.storyboard_problems(bad))
    first_use = {"ver": 2, "format": "single", "shots": [{"role": "use", "text": "쓰는 모습", "item": 0, "clip": None}]}
    assert any("pain" in p for p in reel_plan.storyboard_problems(first_use))
    assert reel_plan.storyboard_problems({"ver": 1, "format": "single", "shots": []}) == ["장면표 ver 2 아님"]
    assert reel_plan.sb_line("청소가 아주 깔끔함") == "청소가 아주 깔끔"                    # 끝말 '~함' 지움
    # 모음 원본 구간 합이 25초의 절반을 넘으면 걸림 (쇼츠 서버가 컷 길이를 정해도 50% 를 넘게 강요하지 않게)
    heavy = {"ver": 2, "format": "pack3", "shots": [
        {"role": "pain" if j == 0 else "use", "text": "불편", "item": i, "clip": {"start": 0.0, "end": 3.5}}
        for i in range(3) for j in range(2)]}
    assert any("50%" in p for p in reel_plan.storyboard_problems(heavy))


@pytest.mark.pick_gate
def test_storyboard_v2_pack_and_v1_pack_original_share_under_half() -> None:
    cs = _three()
    sb = reel_plan.storyboard_v2(cs, reel_plan.FORMAT_PACK)
    assert sb["format"] == "pack3" and sb["shots"][0]["role"] == "pain" and {s["item"] for s in sb["shots"]} == {0, 1, 2}
    assert reel_plan.storyboard_problems(sb) == []
    clip_sum = sum(s["clip"]["end"] - s["clip"]["start"] for s in sb["shots"] if s["clip"])
    assert clip_sum <= 12.5                                                            # 가장 짧은 모음(25초)의 50% 아래
    plan = reel_plan.build_plan(cs[0], cs)
    assert plan["format"] == "pack3" and 25.0 <= plan["duration_sec"] <= 30.0
    assert plan["clip_ratio"] <= 0.5                                                   # 옛 판 18/27초 = 67% → 50% 아래
    assert reel_plan.plan_problems(plan) == []
    assert reel_plan.payload_of(plan) == plan["storyboard_v2"]                         # 쇼츠 서버로는 v2 꼴만
    assert reel_plan.payload_of({"ver": 1, "shots": []}) is None                       # 옛 장면표는 안 보냄
    single = reel_plan.build_plan(cs[0], cs, want="single")
    assert 12.0 <= single["duration_sec"] <= 15.0 and reel_plan.plan_problems(single) == []


async def test_make_list_sends_pack_storyboard_and_rights_per_item(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []

    def fake(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {**_done_body(payload), "reel_format": "list", "duration_sec": 27.0,
                "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 27.0}}}

    desk.shorts_call_fn = fake
    cs = [_cand(1), _cand(2, "조셉조셉 자석 양념통 선반", 19900, keyword="양념통 선반", source_rights=None,
                                channel_title="Clean Home Studio"),
          _cand(3, "락앤락 냉장고 정리 용기 6개입", 24900, keyword="냉장고 정리",
                source_rights=None, license="pexels_commercial_free")]
    reel_finder.save_candidates(bot.db, cs)
    res = await desk.make_list(reel_finder.load_candidates(bot.db))
    assert res["ok"] is True, res
    p = calls[0]
    assert p["reel_format"] == "list" and len(p["items"]) == 3
    assert p["storyboard"]["ver"] == 2 and p["storyboard"]["format"] == "pack3" and reel_plan.storyboard_problems(p["storyboard"]) == []
    assert [it["source_rights"]["kind"] for it in p["items"]] == ["brand_authorized", "", "stock_license"]
    assert "source_rights" not in p                                                    # 모음은 items 마다
    rec = desk._load()["reels"][0]
    assert rec["shorts_contract"]["edit_style"] == "story_v1" and rec["shorts_contract"]["caption_must_include"] == MUSIC
    assert [x["source_rights"]["kind"] for x in rec["items"]] == ["brand_authorized", "", "stock_license"]
    assert MUSIC in rec["caption"] and rec["caption"].splitlines()[0].startswith("광고")
    # 한 상품이라도 권리가 비면 자동 발행 안 함 (미리보기만)
    assert any("2번 상품" in w for w in reel_auto.preview_only_reasons(rec))


async def test_make_list_rejected_is_reported(bot: DealBot) -> None:
    desk = _desk(bot)
    desk.shorts_call_fn = lambda *_a: {"ok": False, "rejected": True, "clean": False, "clean_reasons": ["워터마크"], "http_status": 422}
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, "조셉조셉 자석 양념통 선반", 19900), _cand(3, "락앤락 냉장고 정리 용기", 24900)])
    res = await desk.make_list(reel_finder.load_candidates(bot.db))
    assert res["ok"] is False and res["code"] == "shorts_rejected" and "워터마크" in res["text"]


# ---------------------------------------------------------------- 2. 답 칸 · 422 rejected
def test_contract_fields_v2_and_caption_must_include() -> None:
    got = reel_auto.contract_fields({
        "ok": True, "clean": True, "clean_reasons": [], "items_clean": [True, False, "x"], "auto_publish_ok": True,
        "auto_publish_reasons": ["원본 권리 brand_authorized"], "caption_must_include": f"  {MUSIC}  ",
        "music": {"title": "Calm Morning"}, "edit_style": "story_v1", "junk": 1})
    assert got["clean"] is True and got["auto_publish_ok"] is True and got["edit_style"] == "story_v1"
    assert got["items_clean"] == [True, False, None] and got["caption_must_include"] == MUSIC and got["music"] == {"title": "Calm Morning"}
    assert got["auto_publish_reasons"] == ["원본 권리 brand_authorized"] and "junk" not in got
    rec = {"reel_format": "single", "shorts_contract": got}
    cap = reel_auto.with_caption_must("광고 · 쿠팡 파트너스\n본문", rec)
    assert cap.splitlines()[0] == "광고 · 쿠팡 파트너스" and cap.endswith(MUSIC)      # 첫 줄 광고 고지 그대로 · 끝에 그대로
    assert reel_auto.with_caption_must(cap, rec) == cap                                # 두 번 안 붙임
    assert reel_auto.publish_gate({**rec, "deal": {"disclosure": "광고 · 수수료"}}, "광고\n본문") == ["캡션에 쇼츠 서버 필수 글(음악 출처) 없음"]
    cap2 = dealreel.build_reel_caption({"title": "청소솔", "price": 1000, "disclosure": "광고 · 수수료"}, reel={"shorts_contract": got})
    assert cap2.startswith("광고") and MUSIC in cap2


def test_default_call_returns_422_rejected_body(monkeypatch: pytest.MonkeyPatch) -> None:
    body = json.dumps({"rejected": True, "clean": False, "clean_reasons": ["남의 자막"]}).encode("utf-8")

    def boom(req: Any, timeout: float = 0) -> Any:
        raise urllib.error.HTTPError(req.full_url, 422, "Unprocessable", {}, io.BytesIO(body))  # type: ignore[arg-type]

    monkeypatch.setattr(dealreel.urllib.request, "urlopen", boom)
    res = dealreel._default_call_shorts_api("https://shorts.example.test", "tok", {"deal_id": "a"}, None)
    assert res["ok"] is False and res["rejected"] is True and res["clean_reasons"] == ["남의 자막"]


def test_default_poll_job_get(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Any] = []

    class R:
        def __init__(self, raw: bytes) -> None:
            self.raw = raw

        def read(self) -> bytes:
            return self.raw

        def __enter__(self) -> R:
            return self

        def __exit__(self, *_a: Any) -> None:
            return None

    def fake_open(req: Any, timeout: float = 0) -> Any:
        seen.append((req.get_method(), req.full_url, req.headers.get("X-deal-reel-token")))
        return R(json.dumps({"status": "rendering"}).encode())

    monkeypatch.setattr(dealreel.urllib.request, "urlopen", fake_open)
    assert dealreel._default_poll_shorts_job("https://shorts.example.test/", "tok", "job_123")["status"] == "rendering"
    assert seen == [("GET", "https://shorts.example.test/api/deal-reel/jobs/job_123", "tok")]
    assert dealreel._default_poll_shorts_job("https://s.test", "tok", "../etc")["status"] == "failed"   # 이상한 id 는 안 부름
    assert len(seen) == 1


@pytest.mark.pick_gate
@pytest.mark.reel_auto
async def test_rejected_422_skips_candidate_without_retry(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []

    def fake(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        if len(calls) == 1:
            return {"ok": False, "rejected": True, "clean": False, "clean_reasons": ["효과음·남의 자막"], "http_status": 422}
        return {"ok": True, "job_id": f"job_{len(calls)}", "status": "queued"}

    desk.shorts_call_fn = fake
    desk.publish_fn = _publisher([])
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, "필립스 전동 청소솔 욕실 물때 제거")])
    now = datetime.now(UTC)
    r1 = await desk.auto_cycle(now=now)
    assert r1["produced"]["code"] == "rejected" and desk._load()["reels"] == []
    first = calls[0]["deal_id"]
    c = next(x for x in reel_finder.load_candidates(bot.db) if x["deal"]["deal_id"] == first)
    assert c["status"] == "failed" and "거절" in c["auto_skip"] and not c.get("auto_approved")
    assert reel_pick.approvals_this_week(bot.db, now=now) == []
    # 다음 날 바퀴에도 같은 후보는 다시 보내지 않음
    await desk.auto_cycle(now=now + timedelta(days=1))
    assert [p["deal_id"] for p in calls].count(first) == 1


# ---------------------------------------------------------------- 3. async job (202 + job_id → 일 확인)
@pytest.mark.pick_gate
@pytest.mark.reel_auto
async def test_async_job_polled_in_ticks_then_published(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    polls: list[str] = []
    pub_log: list[tuple[str, str]] = []
    state = {"status": "queued"}

    def post(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {"ok": True, "job_id": "job_abc", "status": "queued", "http_status": 202}

    def poll(_b: str, _t: str, jid: str) -> dict[str, Any]:
        polls.append(jid)
        if state["status"] != "done":
            return {"status": state["status"]}
        return {"status": "done", "result": _done_body(calls[0])}

    desk.shorts_call_fn = post
    desk.shorts_job_fn = poll
    desk.publish_fn = _publisher(pub_log)
    desk.start_auto_cycle = lambda now=None: False
    reel_finder.save_candidates(bot.db, [_cand(1)])
    t0 = datetime.now(UTC)
    r = await desk.auto_cycle(now=t0)
    assert r["produced"]["code"] == "rendering" and calls[0]["async_job"] is True
    rec = desk._load()["reels"][0]
    assert rec["status"] == "rendering" and rec["job_id"] == "job_abc" and pub_log == []
    assert list(reel_auto.pending_jobs(bot.db)) == ["job_abc"]
    # 30초가 안 지났으면 확인 안 함
    assert await reel_auto.tick(bot, desk, now=t0 + timedelta(seconds=10)) == [] and polls == []
    ran = await reel_auto.tick(bot, desk, now=t0 + timedelta(seconds=31))
    assert "reel_auto_jobs" in ran
    await desk._job_task
    assert polls == ["job_abc"] and desk._load()["reels"][0]["status"] == "rendering"
    # 만드는 중에는 새로 만들지 않음
    desk._auto_last = None
    assert (await desk.auto_cycle(now=t0 + timedelta(seconds=40)))["produced"] == {"skipped": "rendering"} and len(calls) == 1
    state["status"] = "rendering"
    await desk.poll_jobs(now=t0 + timedelta(seconds=65))
    assert desk._load()["reels"][0]["job_status"] == "rendering"
    state["status"] = "done"
    out = await desk.poll_jobs(now=t0 + timedelta(seconds=100))
    assert out[0]["code"] == "done" and out[0]["after"]["publish"]["ok"] is True, out
    assert len(pub_log) == 1 and MUSIC in pub_log[0][1] and pub_log[0][1].splitlines()[0].startswith("광고")
    rec = desk._load()["reels"][0]
    assert rec["status"] == "published" and rec["shorts_contract"]["edit_style"] == "story_v1" and abs(rec["duration_sec"] - 13.4) < 0.01
    assert reel_auto.pending_jobs(bot.db) == {}


@pytest.mark.pick_gate
@pytest.mark.reel_auto
async def test_async_job_done_but_not_ok_or_failed_or_timeout(bot: DealBot) -> None:
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []
    pub_log: list[tuple[str, str]] = []
    answer: dict[str, Any] = {}

    def post(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {"ok": True, "job_id": f"job_{len(calls)}", "status": "queued"}

    desk.shorts_call_fn = post
    desk.shorts_job_fn = lambda _b, _t, _j: dict(answer)
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(i, f"필립스 전동 청소솔 욕실 물때 제거 {i}") for i in (1, 2, 3)])
    t0 = datetime.now(UTC)
    # (가) failed → 그 후보 빼고 다음 바퀴에 다음 후보
    await desk.auto_cycle(now=t0)
    answer.clear()
    answer.update({"status": "failed", "error": "렌더 오류"})
    out = await desk.poll_jobs(now=t0 + timedelta(minutes=1))
    assert out[0]["code"] == "failed" and desk._load()["reels"] == [] and reel_auto.pending_jobs(bot.db) == {}
    # (나) done 이지만 auto_publish_ok false → 발행 안 함 (자동 릴스는 버리고 다음)
    await desk.auto_cycle(now=t0 + timedelta(days=1))
    answer.clear()
    answer.update({"status": "done", **_done_body(calls[-1], auto_publish_ok=False, auto_publish_reasons=["원본 권리 확인 못 함"])})
    out = await desk.poll_jobs(now=t0 + timedelta(days=1, minutes=1))
    assert out[0]["after"]["publish"]["code"] == "shorts_verdict" and pub_log == []
    # (다) 40분 넘게 안 끝남 → 그만두고 주인 알림
    await desk.auto_cycle(now=t0 + timedelta(days=2))
    answer.clear()
    answer.update({"status": "rendering"})
    out = await desk.poll_jobs(now=t0 + timedelta(days=2, minutes=41))
    assert out[0]["code"] == "timeout" and desk._load()["reels"] == [] and reel_auto.pending_jobs(bot.db) == {}
    assert any("40분" in a["text"] for a in bot.notifier.alerts)  # type: ignore[attr-defined]
    assert pub_log == []


@pytest.mark.pick_gate
@pytest.mark.reel_auto
async def test_clean_null_and_official_public_stay_preview_only(bot: DealBot) -> None:
    desk = _desk(bot)
    pub_log: list[tuple[str, str]] = []
    over: dict[str, Any] = {"clean": None}
    desk.shorts_call_fn = lambda _b, _t, p, _v: _done_body(p, **over)
    desk.publish_fn = _publisher(pub_log)
    reel_finder.save_candidates(bot.db, [_cand(1), _cand(2, "필립스 전동 청소솔 욕실 물때 제거", source_rights=None)])
    now = datetime.now(UTC)
    r = await desk.auto_cycle(now=now)
    pub = r["produced"]["publish"]
    assert pub["code"] == "preview_only" and "clean=null" in pub["reasons"][0] and pub_log == []
    rec = desk._load()["reels"][0]
    assert rec["status"] == "preview" and rec["auto_preview_only"] is True and rec["auto_pub_blocked"]   # 버리지 않음 (주인이 발행 가능)
    # 다음 날: 공식 채널 공개 영상(허락 증거 없음) → official_public 로 보내고 미리보기만
    over.clear()
    r2 = await desk.auto_cycle(now=now + timedelta(days=1))
    p2 = r2["produced"]["publish"]
    assert p2["code"] == "preview_only" and "공식 채널 공개 영상" in p2["reasons"][0] and pub_log == []
    assert desk._load()["reels"][0]["source_rights"]["kind"] == "official_public"


# ---------------------------------------------------------------- 4. story_v1 길이 · source_rights 종류
def test_story_v1_duration_ranges() -> None:
    sc = {"edit_style": "story_v1"}
    assert reel_auto.duration_range({"reel_format": "single", "shorts_contract": sc}) == (11.8, 15.2)
    assert reel_auto.duration_range({"reel_format": "", "shorts_contract": sc}) == (11.8, 15.2)
    assert reel_auto.duration_range({"reel_format": "list", "shorts_contract": sc}) == (24.8, 30.2)
    assert reel_auto.duration_range({"reel_format": "single", "shorts_contract": {}}) is None   # 옛 검사 그대로


@pytest.mark.parametrize(("dur", "ok"), [(11.7, False), (11.8, True), (15.2, True), (15.3, False)])
async def test_story_v1_length_check_in_qc(bot: DealBot, dur: float, ok: bool) -> None:
    desk = _desk(bot)
    target = {"id": "rl_aaaaaaaaaaaa", "reel_format": "single", "comment_keyword": "청소솔", "price_checked_at": SEEN,
              "deal": _deal(1, "필립스 전동 청소솔", 29900, disclosure="광고 · 쿠팡 파트너스 활동으로 수수료를 받아요"),
              "source_credit": "@brand1", "video_mode": "url", "duration_sec": dur, "width": 1080, "height": 1920,
              "rendered_price": "29,900원", "qc": {"ok": True}, "fingerprint": "fp:x", "shorts_contract": {"edit_style": "story_v1"}}
    _ok, probs = desk._qc_base(target, "광고\n29,900원\n영상: @brand1", desk._load())
    assert (not any("길이" in p for p in probs)) is ok, probs


def test_source_rights_kinds() -> None:
    ok = reel_pick.rights_auto_ok
    assert ok({"kind": "stock_license", "note": ""})[0] is True
    assert ok({"kind": "own_footage", "note": ""})[0] is True
    for k in ("brand_authorized", "creator_permission", "cc_license"):
        assert ok({"kind": k, "note": ""})[0] is False and ok({"kind": k, "note": "허락 메일"})[0] is True
    assert ok({"kind": "official_public", "note": "x"})[0] is False
    assert ok({"kind": "", "note": ""})[0] is False and ok(None)[0] is False and ok({"kind": "weird"})[0] is False
    official = _cand(1, source_rights=None)
    assert reel_pick.source_rights(official) == {"kind": "official_public", "note": reel_pick.RIGHTS_OFFICIAL_NOTE}
    assert reel_pick.source_rights(_cand(2, source_rights=None, channel_title="Clean Home Studio"))["kind"] == ""
    assert reel_pick.source_rights(_cand(3, source_rights=None, license="pexels_commercial_free"))["kind"] == "stock_license"
    assert reel_pick.source_rights(_cand(4))["kind"] == "brand_authorized"


# ---------------------------------------------------------------- 5. 토스 링크
def test_toss_links_allow_m_block_t() -> None:
    chk = ig_dm.check_owner_referral
    assert chk("https://toss.im/_m/AbC12xyz", shop="toss")[0] is True
    assert chk("https://toss.shopping/_m/AbC12xyz", shop="toss")[0] is True            # 수익 링크 (전에는 막힘)
    assert chk("https://toss.shopping/t/801712557", shop="toss")[0] is False           # 수익 추적 없음 (전에는 통과)
    assert chk("https://toss.shopping/t/1?share=1", shop="toss")[0] is False
    assert chk("https://toss.im/_m/", shop="toss")[0] is False
    assert chk("https://toss.im/t/1", shop="toss")[0] is False
    assert reel_auto.toss_link_ok("https://toss.shopping/t/1") is False and reel_auto.toss_link_ok("https://toss.im/_m/x") is True
    assert reel_auto.toss_link_ok("https://link.coupang.com/a/b") is True


@pytest.mark.pick_gate
def test_auto_check_skips_toss_t_links() -> None:
    c = _cand(1, deal_over={"link_url": "https://toss.shopping/t/801712557", "shop": "toss", "mall": "토스쇼핑"})
    reel_pick.annotate([c])
    c["pick_state"] = "table"
    why = reel_auto.auto_check(c)
    assert any("토스" in w for w in why)


# ---------------------------------------------------------------- 6. 허락·라이선스 영상 먼저
@pytest.mark.pick_gate
def test_ranking_prefers_permission_backed_sources() -> None:
    plain = _cand(1, source_rights=None)                       # 공식 채널 공개 영상
    licensed = _cand(2, "필립스 전동 청소솔 욕실 물때 제거", source_rights={"kind": "stock_license", "note": "Mixkit"})
    unknown = _cand(3, "필립스 전동 청소솔 욕실 물때", source_rights=None, channel_title="Clean Home Studio")
    cs = [plain, unknown, licensed]
    reel_pick.annotate(cs)
    assert [reel_pick.rights_tier(c) for c in cs] == [1, 2, 0]
    assert sorted(cs, key=reel_auto.rank_key)[0]["id"] == "rc_v2"
    rows = reel_pick.build_table(cs, _DB())["rows"]
    tiers = [r["rights_tier"] for r in rows]
    assert tiers and tiers == sorted(tiers)


class _DB:
    def kv_get(self, _k: str) -> str:
        return ""

    def kv_set(self, _k: str, _v: str) -> None:
        pass
