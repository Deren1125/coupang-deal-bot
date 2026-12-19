"""연결 탭 'AI 계정' 칸 (주인 12/19 16:38 — dashboard/aiacct.py + static/aiacct.js).

1) 모든 출처가 있을 때 (가짜 HOME: API 크레딧 장부 · Blog-Auto 활동 기록·설정 · codex-hub status.json) 카드 값.
2) 출처가 하나도 없을 때 '정보 없음' — 화면이 깨지지 않음.
3) 세션 만료 표시 + '다시 로그인' 은 안내만 (로그인 요청 없음).
4) 손 입력 저장·검사 (모르는 카드·칸·날짜·비밀 꼴 거절 · CSRF).
5) 비밀 값이 답에 없음. 6) 구글 '쉼 (주인 12/18)' 배지. 7) codex 세션 기록 대체. 8) 실제 Chromium 360px 그리기.
9) (주인 12/19 '넣어') Antigravity 카드 늘 보임 — 공유 보드 board.md(git show, 가짜 저장소) 마지막 일·맡겨 둔 일 수 · 손 입력 '○일 전 적음' 도장.
모든 값은 가짜.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot import api_credit
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import aiacct
from dealbot.dashboard.webapp import STATIC_DIR

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 19, 17, 0, tzinfo=KST).timestamp()
FAKE_KEY = "sk-ant-api03-FAKEFAKEFAKEFAKEFAKE0123456789"
FAKE_TOKEN = "sk-proj-SECRETSECRETSECRET123456"
SECRET_RE = re.compile(r"sk-[A-Za-z0-9_-]{6,}|AIza[0-9A-Za-z_-]{10,}|eyJ[A-Za-z0-9_-]{10,}")


def ep(y: int, mo: int, d: int, h: int = 0, mi: int = 0) -> float:
    return datetime(y, mo, d, h, mi, tzinfo=KST).timestamp()


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    h = tmp_path / "home"
    h.mkdir()
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.setattr(api_credit, "GOOGLE_PAID_OFF", True)  # 실제 값 (주인 12/18) — conftest 가 예전 시험용으로 끈 것을 되돌림
    for k in ("API_CREDIT_DIR", "API_CREDIT_MONTHLY_USD", "API_CREDIT_DAILY_USD", *api_credit.KEY_ENVS):
        monkeypatch.delenv(k, raising=False)
    return h


@pytest.fixture
def bot(settings: Settings, home: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(home / "Blog-Auto" / "var" / "metrics" / "blogauto.json")
    b = DealBot(push_settings(settings))
    b.dashboard.api.aiacct.clock = lambda: NOW  # type: ignore[union-attr]
    yield b
    b.db.close()


def write_sources(home: Path, *, logged_in: bool = True) -> None:
    led = home / ".local" / "share" / "api-credit"
    led.mkdir(parents=True)
    (led / "2026-11.jsonl").write_text(json.dumps({"at": "2026-11-28T10:00:00", "src": "blogauto", "job": "w", "model": "opus", "usd": 20.0}) + "\n"
                                       + json.dumps({"at": "2026-11-20T10:00:00", "src": "blogauto", "job": "w", "model": "opus", "usd": 99.0}) + "\n",
                                       encoding="utf-8")
    (led / "2026-12.jsonl").write_text("\n".join(json.dumps(r) for r in (
        {"at": "2026-12-10T10:00:00", "src": "dealbot", "job": "commentary", "model": "sonnet", "usd": 30.0},
        {"at": "2026-12-19T09:00:00", "src": "blogauto", "job": "w", "model": "opus", "usd": 5.0},
        {"at": "2026-12-05T09:00:00", "src": "dealbot", "job": "nl", "model": "gemini-2.5-flash-lite", "usd": 1.5, "prov": "gemini"},
    )) + "\nnot json\n", encoding="utf-8")
    ba = home / "Blog-Auto"
    (ba / "config").mkdir(parents=True)
    (ba / "config" / "issue.yaml").write_text(
        "llm:\n  api_credit:\n    month_limit_usd: 160\n    sprint_days: 5\n    grants:\n"
        '      - {name: "10/24 몫", usd: 167.30, granted: "2026-10-24", expires: "2026-11-27T09:00"}\n'
        '      - {name: "11/24 몫", usd: 200, granted: "2026-11-24", expires: "2026-12-27T09:00"}\n', encoding="utf-8")
    (ba / "var" / "metrics").mkdir(parents=True)
    (ba / "var" / "metrics" / "blogauto.json").write_text(json.dumps({
        "version": 2, "written_at": "2026-12-19T16:30:00+09:00",
        "ai_cost": {"account_week_util_pct": 40, "resets_at": int(ep(2026, 12, 22, 21)), "util_at": "2026-12-19T15:04:54",
                    "cli_resting": False, "limit_until": None, "usd_7d": 298.29,
                    "account_util": {"seven_day": "40% (풀림 12/22 21:00)", "at": "2026-12-19T15:04:54"}}}), encoding="utf-8")
    hub = home / "codex-hub"
    hub.mkdir()
    (hub / "status.json").write_text(json.dumps({
        "updated_at": int(NOW - 300), "used_pct": 42, "resets_at": int(ep(2026, 12, 21, 9)), "window_minutes": 10080,
        "logged_in": logged_in, "worker": "idle", "token": FAKE_TOKEN, "api_key": FAKE_KEY}), encoding="utf-8")


def cards(data: dict) -> dict[str, dict]:
    return {c["id"]: c for g in data["groups"] for c in g["cards"]}


async def test_state_all_sources(bot: DealBot, home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_sources(home)
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    st, data, hdr = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    assert st == 200 and hdr.get("Cache-Control") == "no-store"
    assert [g["provider"] for g in data["groups"]][:3] == ["Anthropic (Claude)", "OpenAI (ChatGPT·Codex)", "Google"]
    c = cards(data)
    assert c["antigravity"]["kind_label"] == "구독"  # 늘 보임 (주인 12/19)

    sub = c["claude_sub"]
    assert sub["kind_label"] == "구독" and sub["status"] == "ok"
    assert sub["usage"]["pct"] == 40 and sub["usage"]["reset"]["text"] == "12/22 21:00"
    assert sub["usage"]["reset"]["left"] == "3일 4시간 남음" and sub["badge"] is None and sub["login"] is None

    api = c["claude_api"]
    assert api["kind_label"] == "API"
    assert api["credit"] == {"left_usd": 145.0, "total_usd": 200.0, "label": "11/24 몫"}  # 200 − (20 + 30 + 5) · 11/20 줄은 앞 몫
    assert api["credit_exp"]["text"] == "12/27 09:00" and api["credit_exp"]["left"] == "7일 16시간 남음"
    assert api["usage"]["label"] == "이번 달 $35.00 / $160" and api["usage"]["reset"]["text"] == "01/01"
    assert any(ln.startswith("오늘 $5.00 / 하루 몫 $") for ln in api["lines"])
    assert api["session"]["state"] == "ok" and api["key_present"] is True

    gpt = c["chatgpt"]
    assert gpt["usage"]["pct"] == 42 and gpt["usage"]["label"] == "7일 사용률"
    assert gpt["session"]["state"] == "ok" and "Codex 일꾼: idle" in gpt["lines"]
    assert gpt["manual"]["fields"][0]["key"] == "sub_end"

    assert c["typecast"]["kind_label"] == "무료 요금제" and c["typecast"]["source"] == aiacct.SHORTS_NOTE
    assert c["elevenlabs"]["status"] == "none" and "정보 없음" in c["elevenlabs"]["note"]

    raw = json.dumps(data, ensure_ascii=False)
    assert FAKE_KEY not in raw and FAKE_TOKEN not in raw and not SECRET_RE.search(raw)


async def test_state_no_sources(bot: DealBot) -> None:
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    assert st == 200 and "error" not in data
    c = cards(data)
    for cid in ("claude_sub", "claude_api", "chatgpt", "elevenlabs", "typecast", "muse", "pickle"):
        assert c[cid]["status"] == "none" and "정보 없음" in c[cid]["note"], cid
        assert c[cid]["session"]["state"] != "expired" and c[cid]["login"] is None
    assert c["google"]["status"] == "ok"  # 배지·안내는 파일 없이도


async def test_expired_session_only_shows_owner_login_help(bot: DealBot, home: Path) -> None:
    write_sources(home, logged_in=False)
    h = session_headers(bot)
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "muse", "values": {"session_end": "2026-12-18", "left": "1,200", "total": 5000}}, h)
    assert st == 200, out
    c = cards(out["state"])
    gpt = c["chatgpt"]
    assert gpt["session"] == {"state": "expired", "text": "세션 만료됨"}
    assert "codex login" in gpt["login"]["text"] and gpt["login"]["href"] == ""
    muse = c["muse"]
    assert muse["session"]["state"] == "expired" and muse["login"]["href"] == "#/connect"
    assert muse["remain"]["value"] == 1200 and muse["usage"]["pct"] == 76.0
    # 화면: '다시 로그인' 은 안내 칸만 — 서버로 보내는 로그인 요청이 없다
    js = (STATIC_DIR / "aiacct.js").read_text(encoding="utf-8")
    assert "다시 로그인" in js
    assert "login.remote" not in js and "/login" not in js and "http://" not in js and "https://" not in js
    assert "innerHTML" not in js and "eval(" not in js and "localStorage" not in js


async def test_manual_save_validation_and_auth(bot: DealBot) -> None:
    h = session_headers(bot)
    bad = [({"card": "nope", "values": {"left": 1}}, "모르는 카드"),
           ({"card": "typecast", "values": {"total": 1}}, "모르는 칸"),
           ({"card": "typecast", "values": {"reset": "12/31"}}, "날짜"),
           ({"card": "typecast", "values": {"reset": "2026-02-30"}}, "없는 날짜"),
           ({"card": "typecast", "values": {"left": -5}}, "숫자"),
           ({"card": "muse", "values": {"left": FAKE_KEY}}, "키·토큰"),
           ({"card": "antigravity", "show": True}, "늘 보여요"),
           ({"card": "antigravity", "values": {"left_pct": 120}}, "0~100"),
           ({"card": "antigravity", "values": {"model": "가나 " * 14}}, "40자"),
           ({"card": "muse"}, "바꿀 값")]
    for body, word in bad:
        st, out, _ = await post_json(bot, aiacct.SAVE_PATH, body, h)
        assert st == 400 and word in out["text"], (body, out)
    assert bot.db.kv_get(aiacct.KV_MANUAL) is None

    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "typecast", "values": {"left": "9000", "reset": "2027-01-01"}}, h)
    assert st == 200
    tc = cards(out["state"])["typecast"]
    assert tc["remain"]["value"] == 9000 and tc["usage"]["pct"] == 40.0 and tc["usage"]["reset"]["text"] == "01/01"
    # 비우면 지움 · ChatGPT 구독 끝 날짜
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "typecast", "values": {"left": ""}}, h)
    assert st == 200 and "remain" not in cards(out["state"])["typecast"]
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "chatgpt", "values": {"sub_end": "2027-01-10T09:00"}}, h)
    gpt = cards(out["state"])["chatgpt"]
    assert gpt["credit_exp"]["label"] == "구독 끝" and gpt["credit_exp"]["text"] == "01/10 09:00"
    # Antigravity 손 입력 (남은 사용량 %·초기화·모델) + 도장
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "antigravity", "values": {
        "left_pct": "35", "reset": "2026-12-20T09:00", "model": "Claude·Codex Astra·Neon"}}, h)
    assert st == 200, out
    ag = cards(out["state"])["antigravity"]
    assert ag["usage"]["pct"] == 65.0 and ag["usage"]["label"] == "남은 사용량 35%" and ag["usage"]["reset"]["text"] == "12/20 09:00"
    assert {"key": "model", "k": "쓰는 모델", "v": "Claude·Codex Astra·Neon"} in ag["facts"]
    assert ag["saved"]["text"] == "오늘 적음" and ag["saved"]["old"] is False
    assert json.loads(bot.db.kv_get(aiacct.KV_MANUAL))["antigravity"]["_at"] == "2026-12-19T17:00:00"
    # CSRF 없음 · 다른 사이트 · 로그인 없음
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "typecast", "values": {"left": 1}}, session_headers(bot, csrf=False))
    assert st == 403
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "typecast", "values": {"left": 1}},
                                 session_headers(bot, **{"sec-fetch-site": "cross-site", "origin": "https://evil.example"}))
    assert st == 403
    st, _d, _ = await get_json(bot, aiacct.STATE_PATH, {":peer": "127.0.0.1"})
    assert st == 401


async def test_google_badge(bot: DealBot, monkeypatch: pytest.MonkeyPatch, home: Path) -> None:
    write_sources(home)
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    g = cards(data)["google"]
    assert api_credit.GOOGLE_PAID_OFF is True
    assert g["badge"] == {"text": "쉼 (주인 12/18)", "tone": "warn"}
    assert "Gemini 이번 달 $1.50 (장부)" in g["lines"] and any("YouTube Data API" in ln and "무료" in ln for ln in g["lines"])
    monkeypatch.setattr(api_credit, "GOOGLE_PAID_OFF", False)
    bot.dashboard.api.aiacct._cache = None  # type: ignore[union-attr]
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    assert cards(data)["google"]["badge"] is None


async def test_claude_limit_and_cache(bot: DealBot, home: Path) -> None:
    write_sources(home)
    p = home / "Blog-Auto" / "var" / "metrics" / "blogauto.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["ai_cost"].update(limit_until="2026-12-19T21:00:00", account_week_util_pct=None)
    p.write_text(json.dumps(doc), encoding="utf-8")
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    sub = cards(data)["claude_sub"]
    assert sub["badge"] == {"text": "한도 쉼 — 12/19 21:00 풀림", "tone": "bad"}
    assert sub["usage"]["pct"] == 40  # account_util 글에서
    # 60초 기억: 파일을 지워도 같은 답 → 시계가 지나면 다시 읽음
    shutil.rmtree(home / "Blog-Auto")
    st, again, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    assert cards(again)["claude_sub"]["badge"] is not None
    bot.dashboard.api.aiacct.clock = lambda: NOW + 61  # type: ignore[union-attr]
    st, later, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    assert cards(later)["claude_sub"]["status"] == "none"


def test_codex_sessions_fallback(home: Path) -> None:
    d = home / ".codex" / "sessions" / "2026" / "12" / "19"
    d.mkdir(parents=True)
    rl = {"primary": {"used_percent": 12.0, "window_minutes": 300, "resets_in_seconds": 3600},
          "secondary": {"used_percent": 63.0, "window_minutes": 10080, "resets_at": int(ep(2026, 12, 23, 6))}, "plan_type": "prolite"}
    lines = [json.dumps({"timestamp": "2026-12-19T07:00:00Z", "type": "event_msg", "payload": {"type": "token_count", "rate_limits": rl}}),
             json.dumps({"timestamp": "2026-12-19T07:01:00Z", "type": "event_msg", "payload": {"type": "agent_message", "message": FAKE_TOKEN}})]
    (d / "rollout-1.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    c = aiacct.chatgpt(home, {}, aiacct.naive_now(NOW))
    assert c["usage"]["pct"] == 63.0 and c["usage"]["label"] == "7일 사용률" and c["usage"]["reset"]["text"] == "12/23 06:00"
    assert "5시간 창 12%" in " ".join(c["lines"]) and "요금제 표시: prolite" in c["lines"]
    assert c["session"]["state"] == "unknown" and "sessions" in c["source"]
    assert FAKE_TOKEN not in json.dumps(c, ensure_ascii=False)


def test_render_in_real_browser(settings: Settings, home: Path) -> None:
    """실제 Chromium(360px)에서 연결 탭 AI 계정 칸: 카드·막대·세션 만료·다시 로그인 안내, 가로 넘침 없음."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    if subprocess.run([node, "-e", "require('playwright')"], capture_output=True).returncode != 0:
        pytest.skip("playwright node package not available")
    write_sources(home, logged_in=False)
    settings.dashboard.blogauto_metrics_path = str(home / "Blog-Auto" / "var" / "metrics" / "blogauto.json")
    b = DealBot(push_settings(settings))
    b.dashboard.api.aiacct.clock = lambda: NOW  # type: ignore[union-attr]
    try:
        h = session_headers(b)
        cookie_name, cookie_val = h["cookie"].split("=", 1)

        async def run() -> dict:
            b.web.host, b.web.port = "127.0.0.1", 0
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
  const errs = [], posts = [];
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', e => errs.push(String(e)));
  page.on('request', r => { if (r.method() === 'POST') posts.push(r.url()); });
  await page.goto(`http://127.0.0.1:${process.env.PORT}/dashboard/#/connect/ai`, { waitUntil: 'networkidle' });
  await page.waitForSelector('#aia .aia-c[data-card="chatgpt"]', { timeout: 15000 });
  await page.click('#aia .aia-c[data-card="chatgpt"] button.ac');
  const out = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    cards: document.querySelectorAll('#aia .aia-c').length,
    groups: [...document.querySelectorAll('#aia .aia-g h3')].map(e => e.textContent),
    expired: !!document.querySelector('#aia .aia-c.exp[data-card="chatgpt"]'),
    gpt: document.querySelector('#aia .aia-c[data-card="chatgpt"]').textContent,
    api: document.querySelector('#aia .aia-c[data-card="claude_api"]').textContent,
    bar: document.querySelector('#aia .aia-c[data-card="claude_sub"] .aia-bar i').style.width,
    google: document.querySelector('#aia .aia-c[data-card="google"] .aia-b').textContent,
  }));
  await browser.close();
  console.log(JSON.stringify({ errs, posts, out }));
})().catch(e => { console.error(e); process.exit(1); });
"""
            env = {**os.environ, "PORT": str(port), "CNAME": cookie_name, "CVAL": cookie_val}
            try:
                proc = await asyncio.to_thread(subprocess.run, [node, "-e", script], capture_output=True, text=True, env=env, timeout=60)
                assert proc.returncode == 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
                return json.loads(proc.stdout.strip().splitlines()[-1])
            finally:
                await b.web.stop()

        res = asyncio.run(run())
        out = res["out"]
        assert res["errs"] == [], res["errs"]
        assert res["posts"] == []  # '다시 로그인' 은 서버에 아무것도 보내지 않음
        assert out["overflow"] <= 0 and out["cards"] == 9
        assert out["groups"][0] == "Anthropic (Claude)"
        assert out["expired"] and "세션 만료됨" in out["gpt"] and "codex login" in out["gpt"]
        assert "$145.00" in out["api"] and "남은 크레딧" in out["api"]
        assert out["bar"] == "40%" and out["google"] == "쉼 (주인 12/18)"
    finally:
        b.db.close()


# ── Antigravity 카드 · 공유 보드 · 손 입력 도장 (주인 12/19 '넣어') ─────────────

BOARD = """# 보드
## 진행 중인 일
- [메인 6→Antigravity] 쇼츠 썸네일 틀 바꾸기 — 메인 6 | 12/18 22:10 | thumbs.py
- [총괄→Antigravity] 룩북 글 초안 3개 — 총괄 | 12/19 08:00
- [끝 abc1234] [메인 6→Antigravity] 지난 일 — 12/17 10:00
- [진행] 블로그 사진 — 메인 6 | 12/19 10:00 | blog.py
## 최근 소식
- 12/15 09:30 [Antigravity→메인 6] 옛 소식
- 12/19 09:30 KST [Antigravity→메인 6] **ag-drafts** 글 3개 올림 `drafts/1219.md` [보기](https://example.com/x)
- [끝 def5678] 사진 넣기 고침 — Antigravity | 12/18 23:40 | img.py
"""


def test_parse_board_latest_and_open() -> None:
    now = aiacct.naive_now(NOW)
    b = aiacct.parse_board(BOARD, now)
    assert b["at"] == datetime(2026, 12, 19, 9, 30)
    assert b["summary"] == "12/19 09:30 KST [Antigravity→메인 6] ag-drafts 글 3개 올림 drafts/1219.md 보기"
    assert b["open"] == 2  # '- [끝' 줄은 뺌 · [진행] 남의 줄도 뺌
    # 시각 없는 줄만 → 첫 줄 요약, 시각 None · 80자 자르기 · 연도 넘김
    b2 = aiacct.parse_board("- [Antigravity→총괄] " + "가" * 100, now)
    assert b2["at"] is None and len(b2["summary"]) == 80 and b2["summary"].endswith("…") and b2["open"] == 0
    assert aiacct.board_time("12/31 23:00 일", now) == datetime(2025, 12, 31, 23, 0)
    assert aiacct.parse_board("아무 줄", now) == {"at": None, "summary": "", "open": 0}
    assert FAKE_TOKEN not in aiacct.board_summary(f"- [Antigravity→메인] 키 {FAKE_TOKEN}")


def _git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=env).stdout.strip()


def make_board_repo(home: Path, text: str) -> Path:
    repo = home / "Blog-Auto"
    repo.mkdir(exist_ok=True)
    _git(repo, "init", "-q")
    blob = subprocess.run(["git", "-C", str(repo), "hash-object", "-w", "--stdin"], input=text.encode(), check=True,
                          capture_output=True).stdout.decode().strip()
    tree = subprocess.run(["git", "-C", str(repo), "mktree"], input=f"100644 blob {blob}\tboard.md\n".encode(), check=True,
                          capture_output=True).stdout.decode().strip()
    commit = _git(repo, "commit-tree", tree, "-m", "board")
    _git(repo, "update-ref", "refs/remotes/origin/ops-board", commit)
    return repo


@pytest.mark.skipif(not shutil.which("git"), reason="git 없음")
async def test_antigravity_card_from_board(bot: DealBot, home: Path) -> None:
    repo = make_board_repo(home, BOARD)
    assert aiacct.blogauto_repo(home / "Blog-Auto" / "var" / "metrics" / "blogauto.json") == repo
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    ag = cards(data)["antigravity"]
    facts = {f["key"]: f["v"] for f in ag["facts"]}
    assert facts["work_at"] == "12/19 09:30 (7시간 전)" and facts["open"] == "2개" and facts["work"].startswith("12/19 09:30 KST")
    assert ag["status"] == "ok" and ag["saved"] is None and [g for g in data["groups"] if g["provider"] == "그 밖"][0]["cards"][-1]["id"] == "antigravity"
    # 10분 기억: 보드가 바뀌어도 같은 값 → 10분 지나면 다시 읽음
    make_board_repo(home, "- [총괄→Antigravity] 새 일 하나\n")
    desk = bot.dashboard.api.aiacct  # type: ignore[union-attr]
    desk.clock = lambda: NOW + 120
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    assert {f["key"]: f["v"] for f in cards(data)["antigravity"]["facts"]}["open"] == "2개"
    desk.clock = lambda: NOW + 601
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    facts = {f["key"]: f["v"] for f in cards(data)["antigravity"]["facts"]}
    assert facts["open"] == "1개" and facts["work_at"] == "정보 없음"


async def test_antigravity_missing_repo(bot: DealBot, home: Path) -> None:
    assert aiacct.blogauto_repo(home / "Blog-Auto" / "var" / "metrics" / "blogauto.json") is None
    assert aiacct.read_board(None) is None and aiacct.read_board(home / "nope") is None
    st, data, _ = await get_json(bot, aiacct.STATE_PATH, session_headers(bot))
    ag = cards(data)["antigravity"]
    assert ag["status"] == "none" and "정보 없음" in ag["note"]
    assert {"key": "work_at", "k": "마지막으로 일한 시각", "v": "정보 없음"} in ag["facts"]
    assert ag["login"] is None and ag["manual"]["fields"][0] == {"key": "left_pct", "label": "남은 사용량 %", "kind": "pct", "value": None}


def test_saved_stamp_math() -> None:
    now = datetime(2026, 12, 19, 17, 0)
    st = lambda at: aiacct.saved_stamp(at, now, ["remain"])  # noqa: E731
    assert st(None) is None
    assert st(datetime(2026, 12, 19, 16, 30))["text"] == "오늘 적음"
    assert st(datetime(2026, 12, 19, 9, 0))["text"] == "8시간 전 적음"
    assert st(datetime(2026, 12, 18, 16, 30))["text"] == "1일 전 적음"
    assert st(datetime(2026, 12, 19, 16, 59, 30) + (datetime(2026, 12, 19, 17, 5) - datetime(2026, 12, 19, 17, 0)))["text"] == "오늘 적음"  # 미래 → 0
    late = aiacct.saved_stamp(datetime(2026, 12, 19, 0, 10), datetime(2026, 12, 19, 0, 40), [])
    assert late["text"] == "오늘 적음"
    cross = aiacct.saved_stamp(datetime(2026, 12, 18, 23, 50), datetime(2026, 12, 19, 0, 10), [])
    assert cross["text"] == "1시간 전 적음"  # 날이 바뀌었으면 '오늘' 아님
    seven = st(datetime(2026, 12, 12, 17, 0))
    assert seven["text"] == "7일 전 적음" and seven["old"] is False
    eight = st(datetime(2026, 12, 11, 16, 0))
    assert eight["text"] == "8일 전 적음" and eight["old"] is True and eight["parts"] == ["remain"]


async def test_manual_stamp_on_cards(bot: DealBot) -> None:
    h = session_headers(bot)
    desk = bot.dashboard.api.aiacct  # type: ignore[union-attr]
    desk.clock = lambda: NOW - 9 * 86400
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "elevenlabs", "values": {"left": 5000}}, h)
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "chatgpt", "values": {"sub_end": "2027-01-10"}}, h)
    desk.clock = lambda: NOW
    desk._cache = None
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "typecast", "values": {"left": 100}}, h)
    c = cards(out["state"])
    assert c["elevenlabs"]["saved"]["text"] == "9일 전 적음" and c["elevenlabs"]["saved"]["old"] is True
    assert c["chatgpt"]["saved"]["old"] is True and c["chatgpt"]["saved"]["parts"] == ["credit_exp"]
    assert c["typecast"]["saved"]["text"] == "오늘 적음" and c["muse"]["saved"] is None
    # 모두 지우면 도장도 없음 · 예전 show 칸은 저장 때 버림
    bot.db.kv_set(aiacct.KV_MANUAL, json.dumps({"antigravity": {"show": True, "left": 3}}))
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "antigravity", "values": {"model": "Neon"}}, h)
    assert set(json.loads(bot.db.kv_get(aiacct.KV_MANUAL))["antigravity"]) == {"model", "_at"}
    st, out, _ = await post_json(bot, aiacct.SAVE_PATH, {"card": "typecast", "values": {"left": ""}}, h)
    assert cards(out["state"])["typecast"]["saved"] is None
    js = (STATIC_DIR / "aiacct.js").read_text(encoding="utf-8")
    assert "카드 더하기" not in js and "show:" not in js and "aia-st" in js and "dim" in js
