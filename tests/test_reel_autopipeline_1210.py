"""12/10 주인 결정 · 인스타 릴스 '찾기 → 상품 연결 → 자동 검사 → 자동 발행' 종합 테스트 (₩0 · 실제 Chromium 포함)."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from dash_helpers import get_json, post_json, push_settings, queued, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import dealreel, reel_finder
from dealbot.publisher import ig_dm


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def _fake_mp4_bytes(tag: bytes = b"A") -> bytes:
    return b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41" + tag * 1024


def test_owner_referral_validator_three_gates(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LINKPRICE_AFFILIATE_ID", "A100699999")

    # 허용되는 주인 레퍼럴 (쿠팡 파트너스 · 토스 쉐어 · 링크프라이스)
    assert ig_dm.check_owner_referral("https://link.coupang.com/a/bTest123", shop="coupang")[0] is True
    assert ig_dm.check_owner_referral("https://coupa.ng/bOwner9", shop="coupang")[0] is True
    assert ig_dm.check_owner_referral("https://toss.im/_m/abcDEF12", shop="toss")[0] is True
    assert ig_dm.check_owner_referral("https://click.linkprice.com/click.php?m=11st&a_id=A100699999&l_id=0000", shop="11st")[0] is True

    # 차단되는 링크 (일반 쿠팡 상품 페이지 · 네이버 · 다른 a_id · 빈 링크)
    assert ig_dm.check_owner_referral("https://www.coupang.com/vp/products/12345", shop="coupang")[0] is False
    assert ig_dm.check_owner_referral("https://naver.me/xyz123", shop="naver")[0] is False
    assert ig_dm.check_owner_referral("https://link.coupang.com/a/bTest123", shop="naver", mall="네이버")[0] is False
    assert ig_dm.check_owner_referral("https://click.linkprice.com/click.php?m=11st&a_id=OTHER_ID", shop="11st")[0] is False
    assert ig_dm.check_owner_referral("", shop="coupang")[0] is False

    # Gate 3 (DM 등록 단계): 레퍼럴 없는 상품은 ValueError 로 강제 차단
    with pytest.raises(ValueError):
        ig_dm.register_dm_post(
            bot.db,
            media_id="m_bad",
            title="일반 쿠팡 링크 상품",
            price=12000,
            shop="coupang",
            link_url="https://www.coupang.com/vp/products/999",
        )


def test_seven_point_pre_publish_qc_blocks_any_failure(bot: DealBot) -> None:
    good_deal = {
        "deal_id": "d1",
        "title": "전동 청소솔 무선",
        "price": 19900,
        "regular_price": 32000,
        "mall": "쿠팡",
        "shop": "coupang",
        "disclosure": "광고 · 쿠팡 파트너스 수수료",
        "link_url": "https://link.coupang.com/a/bClean01",
    }
    good_caption = dealreel.build_reel_caption(good_deal, source_credit="@viral_home")
    base = dict(
        db=bot.db,
        deal=good_deal,
        caption=good_caption,
        source_credit="@viral_home",
        video_mode="upload",
        shorts_res={"rendered_price": "19,900원", "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 12.0}}},
        duration_sec=12.0,
        width=1080,
        height=1920,
        fingerprint="sha256:unique111",
        source_video_id="yt_vid_1",
        reported_sources={},
    )
    ok, probs = reel_finder.pre_publish_qc(**base)
    assert ok is True and probs == []

    # 1) 사진 모드 차단
    assert reel_finder.pre_publish_qc(**{**base, "video_mode": "photo"})[0] is False
    # 2) 레퍼럴 없음 차단
    assert reel_finder.pre_publish_qc(**{**base, "deal": {**good_deal, "link_url": "https://www.coupang.com/vp/products/1"}})[0] is False
    # 3) 자막 가격 != 실제 가격 차단
    assert reel_finder.pre_publish_qc(**{**base, "shorts_res": {"rendered_price": "9,900원", "qc": {"ok": True}}})[0] is False
    # 4) 광고 표시 누락 차단
    assert reel_finder.pre_publish_qc(**{**base, "caption": "고지 표시 없는 본문 19,900원"})[0] is False
    # 5) 출처 누락 / 저작권 신고 출처 차단
    assert reel_finder.pre_publish_qc(**{**base, "source_credit": ""})[0] is False
    assert reel_finder.pre_publish_qc(**{**base, "reported_sources": {"viral_home": {"credit": "@viral_home"}}})[0] is False
    # 6) 화질 720p 미만 / 길이 7~30초 이탈 차단
    assert reel_finder.pre_publish_qc(**{**base, "width": 480, "height": 854})[0] is False
    assert reel_finder.pre_publish_qc(**{**base, "duration_sec": 4.5})[0] is False
    assert reel_finder.pre_publish_qc(**{**base, "duration_sec": 35.0})[0] is False
    # 7) 같은 영상 중복 차단
    reel_finder.record_published_fingerprint(bot.db, "sha256:unique111")
    assert reel_finder.pre_publish_qc(**base)[0] is False


async def test_viral_finder_pwa_share_target_and_legal_auto_track(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHORTS_SERVER_URL", "https://shorts.example.test")
    monkeypatch.setenv("DEAL_REEL_API_TOKEN", "tok-auto-1210")

    # 쿠팡 레퍼럴 있는 딜 1개 + 네이버 딜 1개(제외되어야 함) + 레퍼럴 없는 딜 1개(차단되어야 함)
    queued(bot, product_id="coupang:spin1", name="전동 청소솔 무선 브러시", shop="coupang", price=19900, affiliate_url="https://link.coupang.com/a/bSpin99")
    queued(bot, product_id="naver:skip1", name="네이버 제외 상품", shop="naver", price=9900, affiliate_url="https://naver.me/skipme")
    queued(bot, product_id="coupang:noref1", name="레퍼럴 없는 쿠팡 일반 상품", shop="coupang", price=15000, affiliate_url="")

    desk = bot.dashboard.api.dealreel  # type: ignore[union-attr]
    h = session_headers(bot)

    # 1) 유튜브 공식 API 바이럴 후보 발굴 모킹 (해외 바이럴 1개 + 레퍼럴 매칭 실패 1개)
    async def fake_yt_fetch() -> list[dict[str, Any]]:
        return [
            {
                "video_id": "ytViralSpin1",
                "platform": "youtube",
                "title": "Electric Spin Scrubber Amazon Finds Must Have!",
                "channel_title": "HomeFindsUS",
                "source_credit": "@homefindsus",
                "thumbnail_url": "https://i.ytimg.com/vi/ytViralSpin1/hqdefault.jpg",
                "source_url": "https://www.youtube.com/shorts/ytViralSpin1",
                "views": 1_850_000,
                "likes": 95_000,
                "comments": 2_400,
                "days_old": 5.0,
                "duration_sec": 16.0,
                "region": "global",
                "score": 88.5,
                "keyword": "전동 청소솔",
            },
            {
                "video_id": "ytNoRef2",
                "platform": "youtube",
                "title": "Unmatched Alien Gadget",
                "channel_title": "NoMatchCh",
                "source_credit": "@nomatchch",
                "thumbnail_url": "",
                "source_url": "https://www.youtube.com/shorts/ytNoRef2",
                "views": 500_000,
                "likes": 20_000,
                "comments": 300,
                "days_old": 4.0,
                "duration_sec": 12.0,
                "region": "global",
                "score": 72.0,
                "keyword": "존재하지않는외계물건",
            },
        ]

    desk.youtube_fetch_fn = fake_yt_fetch
    st_f, res_f, _ = await post_json(bot, "/dashboard/api/dealreel/find", {}, h)
    assert st_f == 200 and res_f["added"] == 1 and res_f["dropped_no_referral"] == 1
    cand = res_f["candidates"][0]
    assert cand["video_id"] == "ytViralSpin1" and cand["has_referral"] is True
    assert "전동 청소솔" in cand["deal"]["title"]

    # 2) 주인이 '원본 열기' 탭 → last_opened 기록
    st_op, _, _ = await post_json(bot, "/dashboard/api/dealreel/candidate_open", {"candidate_id": cand["id"]}, h)
    assert st_op == 200

    # 3) ② PWA Web Share Target (POST /dashboard/share) — 비인증은 로그인 리다이렉트, 인증 시 자동 연결→편집→검사→자동 발행+DM!
    pub_log: list[tuple[str, str]] = []

    def fake_shorts(base: str, token: str, payload: dict, video_path: Path | None) -> dict:
        return {
            "ok": True,
            "mp4_url": f"/deal-reels/dr_{payload['deal_id']}.mp4",
            "duration_sec": 11.5,
            "rendered_price": f"{payload['price']:,}원",
            "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 11.5}},
        }

    async def fake_publish(vurl: str, cap: str) -> SimpleNamespace:
        pub_log.append((vurl, cap))
        return SimpleNamespace(ok=True, message_id=111222333 + len(pub_log))

    desk.shorts_call_fn = fake_shorts
    desk.publish_fn = fake_publish

    raw_vid = desk.tmp_upload_path()
    raw_vid.write_bytes(_fake_mp4_bytes(b"S"))
    mp_body, mp_ctype = dealreel._build_multipart_body({"title": "공유한 영상"}, "video", raw_vid)
    raw_vid.unlink(missing_ok=True)

    # 3a) 비인증 POST /dashboard/share → 302 로그인 (비인증 업로드/발행 차단)
    mp_tmp_anon = desk.tmp_upload_path()
    mp_tmp_anon.write_bytes(mp_body)
    res_anon = await bot.web.dispatch(
        "POST",
        "/dashboard/share",
        {"content-type": mp_ctype, "content-length": str(len(mp_body))},
        body_path=mp_tmp_anon,
    )
    assert res_anon[0] == 302 and "/dashboard/login" in res_anon[1]

    # 3b) 인증 POST /dashboard/share → 후보 자동 연결 + 편집 + 7항목 검사 + 바로 발행 + DM!
    mp_tmp_ok = desk.tmp_upload_path()
    mp_tmp_ok.write_bytes(mp_body)
    res_sh = await bot.web.dispatch(
        "POST",
        "/dashboard/share",
        {**h, "content-type": mp_ctype, "content-length": str(len(mp_body))},
        body_path=mp_tmp_ok,
    )
    assert res_sh[0] == 303 and res_sh[1] == "/dashboard/#/deal"
    # 주인 12/23: 공유로 들어와도 바로 올리지 않고 미리보기 — '발행'을 눌러야 올라간다
    assert len(pub_log) == 0
    _st_pv, d_pv, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    pv = [r for r in d_pv["reels"] if r["status"] == "preview"]
    assert len(pv) == 1 and pv[0]["preview_url"].startswith("/dashboard/api/dealreel/preview?id=rl_")
    assert "미리보기" in d_pv["last_share_notice"]
    s_pp, d_pp, _ = await post_json(bot, "/dashboard/api/dealreel/publish", {"reel_id": pv[0]["id"]}, h)
    assert s_pp == 200 and d_pp["ok"] is True, d_pp
    assert len(pub_log) == 1
    assert ig_dm.get_dm_post(bot.db, "111222334") is not None

    # 4) ① 완전 자동 갈래 (합법 무료 영상 Pexels/Pixabay) — 퀄리티 미달은 미발행, 퀄리티 충족 시 자동 발행!
    async def low_quality_stock(_kw: str) -> dict[str, Any]:
        return {
            "video_url": "https://videos.pexels.com/low.mp4",
            "source_credit": "Pexels/LowQ",
            "source_video_id": "pexels_low",
            "width": 1080,
            "height": 1920,
            "duration_sec": 10.0,
            "quality_score": 40.0,  # 기준(65.0) 미달 → 올리지 않아야 함
        }

    desk.stock_fetch_fn = low_quality_stock
    st_low, res_low, _ = await post_json(bot, "/dashboard/api/dealreel/auto_run", {}, h)
    assert st_low == 200 and res_low["published"] is False

    async def high_quality_stock(_kw: str) -> dict[str, Any]:
        return {
            "video_url": "https://videos.pexels.com/high.mp4",
            "source_credit": "Pexels/CleanHome",
            "source_video_id": "pexels_999",
            "width": 1080,
            "height": 1920,
            "duration_sec": 12.0,
            "quality_score": 82.0,
        }

    desk.stock_fetch_fn = high_quality_stock
    # 주인 12/30 10:28: 스톡 '완전 자동' 갈래 다시 끔 (스톡 영상은 AI 티) — 좋은 영상이 있어도 쇼츠 서버를 부르지 않고 아무것도 안 만든다
    st_off, res_off, _ = await post_json(bot, "/dashboard/api/dealreel/auto_run", {}, h)
    assert st_off == 200 and res_off["published"] is False and res_off["disabled"] is True and "preview" not in res_off
    assert dealreel.STOCK_AUTO_ENABLED is False and len(pub_log) == 1
    _st_s, d_s, _ = await get_json(bot, "/dashboard/api/dealreel/state", h)
    assert d_s["stock_auto"] is False and not [r for r in d_s["reels"] if r["track"] == "auto"]
    # (켰을 때의 '라이선스 없는 영상 안 씀 · 미리보기까지만' 은 상수를 켠 시험에서만 확인 — 운영 코드는 꺼짐)
    monkeypatch.setattr(dealreel, "STOCK_AUTO_ENABLED", True)
    st_nolic, res_nolic, _ = await post_json(bot, "/dashboard/api/dealreel/auto_run", {}, h)
    assert st_nolic == 200 and res_nolic["published"] is False and "preview" not in res_nolic
    assert len(pub_log) == 1

    async def licensed_stock(kw: str) -> dict[str, Any]:
        return {**(await high_quality_stock(kw)), "license": "pexels_commercial_free"}

    desk.stock_fetch_fn = licensed_stock
    st_hi, res_hi, _ = await post_json(bot, "/dashboard/api/dealreel/auto_run", {}, h)
    assert st_hi == 200 and res_hi["published"] is False and res_hi["preview"] is True
    assert len(pub_log) == 1  # 완전 자동 갈래도 미리보기까지만
    st_hi2, res_hi2, _ = await post_json(bot, "/dashboard/api/dealreel/auto_run", {}, h)
    assert st_hi2 == 200 and res_hi2["published"] is False and "미리보기" in res_hi2["reason"]  # 확인 대기 중엔 더 안 만듦
    s_pa, d_pa, _ = await post_json(bot, "/dashboard/api/dealreel/publish", {"reel_id": res_hi["reel_id"]}, h)
    assert s_pa == 200 and d_pa["ok"] is True, d_pa
    assert len(pub_log) == 2

    # 5) 저녁 하루 요약 한 줄 (올린 릴스 · DM 보낸 수 · 클릭)
    ig_dm.record_dm_sent(bot.db, 7)
    ig_dm.record_link_click(bot.db, 19)
    summary_line = reel_finder.evening_reel_summary_line(bot.db)
    assert "오늘 릴스 2편 올림" in summary_line
    assert "자동 1 · 공유 1" in summary_line
    assert "DM 7건" in summary_line and "클릭 19회" in summary_line

    owner_sum = await bot.owner_summary()
    assert "오늘 릴스 2편 올림" in owner_sum


def test_real_browser_deal_tab_candidates_and_summary(settings: Settings, tmp_path: Path) -> None:
    """실제 Chromium(360px 모바일)에서 #/deal 탭 '릴스 후보 · 저녁 요약 · 원본 열기 · 레퍼럴 ✓' 렌더 검증."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    if subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode != 0:
        pytest.skip("playwright node package not available")

    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    try:
        reel_finder.save_candidates(
            b.db,
            [
                {
                    "id": "rc_demo1",
                    "video_id": "ytDemo123",
                    "platform": "youtube",
                    "title": "Amazon Viral Magnetic Spice Rack",
                    "channel_title": "HomeFinds",
                    "source_credit": "@homefinds",
                    "thumbnail_url": "",
                    "source_url": "https://www.youtube.com/shorts/ytDemo123",
                    "views": 1_240_000,
                    "region": "global",
                    "score": 87.0,
                    "has_referral": True,
                    "status": "pending",
                    "deal": {
                        "deal_id": "cp_1",
                        "title": "자석 양념통 선반 정리대",
                        "price": 14900,
                        "mall": "쿠팡",
                        "shop": "coupang",
                        "link_url": "https://link.coupang.com/a/bSpice01",
                    },
                }
            ],
        )
        if b.dashboard is not None and b.dashboard.api.dealreel is not None:
            b.dashboard.api.dealreel.thumb_fetch_fn = lambda _vid: (dealreel._THUMB_PLACEHOLDER_PNG, "image/png")
        h = session_headers(b)
        cookie_name, cookie_val = h["cookie"].split("=", 1)

        async def run_browser() -> dict[str, Any]:
            b.web.host = "127.0.0.1"
            b.web.port = 0
            await b.web.start()
            assert b.web._server is not None
            port = b.web._server.sockets[0].getsockname()[1]
            b.settings.dashboard.public_url = f"http://127.0.0.1:{port}"
            script = r"""
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ viewport: { width: 360, height: 780 } });
  await ctx.addCookies([{ name: process.env.CNAME, value: process.env.CVAL, domain: '127.0.0.1', path: '/dashboard' }]);
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', e => errs.push(String(e)));

  await page.goto(`http://127.0.0.1:${process.env.PORT}/dashboard/#/deal`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#drp .dr-cand', { timeout: 15000 });
  const out = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    summary: document.querySelector('#drp .dr-sum')?.textContent || '',
    candText: document.querySelector('#drp .dr-cand')?.textContent || '',
    openHref: document.querySelector('#drp .dr-cand a.dr-btn')?.getAttribute('href') || '',
    btnHeight: Math.round(document.querySelector('#drp .dr-cand button.dr-btn.go')?.getBoundingClientRect().height || 0),
  }));
  await browser.close();
  console.log(JSON.stringify({ errs, out }));
})().catch(e => { console.error(e); process.exit(1); });
"""
            env = {**os.environ, "PORT": str(port), "CNAME": cookie_name, "CVAL": cookie_val}
            try:
                proc = await asyncio.to_thread(subprocess.run, [node, "-e", script], capture_output=True, text=True, env=env, timeout=60)
                assert proc.returncode == 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
                return json.loads(proc.stdout.strip().splitlines()[-1])
            finally:
                await b.web.stop()

        res = asyncio.run(run_browser())
        assert res["errs"] == [], res["errs"]
        assert res["out"]["overflow"] <= 0
        assert res["out"]["btnHeight"] >= 44
        assert "오늘 릴스" in res["out"]["summary"]
        assert "레퍼럴 ✓" in res["out"]["candText"] and "자석 양념통 선반" in res["out"]["candText"]
        assert res["out"]["openHref"] == "https://www.youtube.com/shorts/ytDemo123"
    finally:
        b.db.close()
