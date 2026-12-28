"""주인 12/28 10:3x '키자드 이제 안할거야 꺼' — 딜봇 쪽 남은 키자드 칸 끄기 (코드는 남김 · 다시 켤 수 있게).

1) kz.js: 키자드 도구 /api/status 가 keyzard_on: false 라고 할 때만 블로그 탭 맨 위 '키자드' 칸을 통째로 숨김 (못 읽으면 그대로 · 룩북 칸은 그대로).
2) searchreg.py: 딜봇 kv keyzard_on 이 켜짐 값일 때만 체크리스트 — 기본 꺼짐 → 빈 목록 (app.js 는 days 가 비면 링크·화면 안 그림).
3) notify/digest.py: 꺼져 있으면 '키자드에 등록할 글 N개가 있어요' 줄 없음.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from dash_helpers import blogauto_status, get_json, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard.searchreg import KV, SearchReg, keyzard_on, off_view
from dealbot.notify.digest import Digests
from test_dash_kz import LOOK, NAVER, RECIPES, STATUS
from test_dash_search_reg import NOW, recent_now, row
from test_dash_search_reg import bot as bot  # noqa: F401 — 픽스처
from test_dash_visits import write_export
from test_notify_router import Env

STATIC = Path(__file__).resolve().parents[1] / "src" / "dealbot" / "dashboard" / "static"


class DB:
    def __init__(self, **kv: str) -> None:
        self.kv: dict[str, str] = dict(kv)
        self.writes = 0

    def kv_get(self, k: str, default: str | None = None) -> str | None:
        return self.kv.get(k, default)

    def kv_set(self, k: str, v: str) -> None:
        self.writes += 1
        self.kv[k] = v


class Broken:
    def kv_get(self, k: str, default: str | None = None) -> str | None:
        raise RuntimeError("db gone")


def test_flag_defaults_off_and_only_on_values_turn_it_on() -> None:
    assert keyzard_on(DB()) is False and keyzard_on(Broken()) is False
    for v in ("0", "false", "off", "", "no"):
        assert keyzard_on(DB(keyzard_on=v)) is False, v
    for v in ("1", "true", "ON", " on "):
        assert keyzard_on(DB(keyzard_on=v)) is True, v


def test_searchreg_off_gives_empty_view_and_writes_nothing() -> None:
    db = DB()
    v2 = {"recent": {"issue": [row(1, NOW - 600), row(2, NOW - 1200)]}}
    got = SearchReg(db, tz="Asia/Seoul", now=lambda: NOW).view(v2)
    assert got == off_view() and got["days"] == [] and got["blogs"] == [] and got["left"] == 0 and got["off"] is True
    assert db.writes == 0 and KV not in db.kv  # 글 모으기도 안 함
    db.kv["keyzard_on"] = "1"  # 다시 켜면 예전 그대로
    on = SearchReg(db, tz="Asia/Seoul", now=lambda: NOW).view(v2)
    assert on["left"] == 2 and "off" not in on


async def test_state_api_search_empty_and_app_js_draws_nothing(bot: DealBot, settings: Settings, tmp_path: Path) -> None:
    write_export(tmp_path / "blogauto.json", recent=recent_now())
    blogauto_status(settings)
    _, body, _ = await get_json(bot, "/dashboard/api/state", session_headers(bot))
    assert body["search"]["days"] == [] and body["search"]["left"] == 0
    assert "search" not in {it["iid"] for it in body["todo"]}
    assert not any(it.get("kind") == "search_reg" for it in body["todo"])
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    # 블로그 탭 도구 칸: days 가 비면 '구글 검색 등록' 링크 없음 (app.js 는 그대로)
    assert "sr && sr.days.length && {href: '#/blog/search'" in app


def test_digest_drops_keyzard_line_when_off(tmp_path: Path) -> None:
    env = Env(tmp_path)
    try:
        todo = [{"kind": "link_request", "title": "무선청소기"}, {"kind": "search_reg", "title": "구글 검색 등록 2개", "n": 2}]
        dg = Digests(env.db, env.router, tz="Asia/Seoul", rng=random.Random(5), todo=lambda: todo)
        d = dg.build(datetime(2026, 10, 18).date(), "pm", env.clock())
        assert d["sections"][0]["sentences"] == ["링크를 기다리는 딜 1개(무선청소기)가 있어요."]
        assert "키자드" not in json.dumps(d, ensure_ascii=False)
        env.db.kv_set("keyzard_on", "1")
        d = dg.build(datetime(2026, 10, 18).date(), "pm", env.clock())
        assert "키자드에 등록할 글 2개가 있어요." in d["sections"][0]["sentences"]
    finally:
        env.db.close()


def test_kz_js_hides_only_on_explicit_false() -> None:
    js = (STATIC / "kz.js").read_text(encoding="utf-8")
    assert "ST.d.keyzard_on === false" in js and "BOX.kzb.remove()" in js
    for name in ("autopub.js", "app.js"):
        assert "keyzard_on" not in (STATIC / name).read_text(encoding="utf-8")


BROWSER = r"""
const {chromium} = require('playwright');
const fs = require('fs');
(async () => {
  const [js, data] = [fs.readFileSync(process.argv[1], 'utf8'), JSON.parse(process.argv[2])];
  const b = await chromium.launch();
  const p = await b.newPage({viewport: {width: 360, height: 900}});
  const errors = [], out = {};
  p.on('pageerror', e => errors.push(String(e)));
  const html = '<!doctype html><html lang="ko"><head><meta charset="utf-8"></head><body><main id="main"></main><div id="toast" hidden></div>' +
    '<script>window.fakeRender = () => { const m = document.getElementById("main"), t = location.hash.split("/")[1];' +
    'const a = document.createElement("div"); a.className = t === "blog" ? "seg" : "top"; a.textContent = "앱 " + t;' +
    'const c = document.createElement("p"); c.textContent = "앱 칸"; m.replaceChildren(a, c); };' +
    'addEventListener("hashchange", fakeRender);</script></body></html>';
  await p.route('http://dash.test/**', async r => {
    const u = new URL(r.request().url());
    const json = d => r.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify(d)});
    if (u.pathname === '/dashboard/') return r.fulfill({contentType: 'text/html', body: html});
    if (u.pathname.endsWith('kz.js')) return r.fulfill({contentType: 'text/javascript', body: js});
    const a = u.pathname.slice('/dashboard/keyzard/api/'.length);
    if (a === 'status') return json(data.status);
    if (a === 'look') return json(data.look);
    if (a === 'look/recipes') return json(data.recipes);
    if (a === 'naver/result') return json(data.naver);
    return r.fulfill({status: 404, body: ''});
  });
  await p.goto('http://dash.test/dashboard/#/blog/issue');
  await p.evaluate(() => fakeRender());
  await p.addScriptTag({url: '/dashboard/static/kz.js'});
  await p.waitForTimeout(500);
  const shot = async () => ({text: await p.$eval('#main', e => e.innerText), ids: await p.$$eval('#main > *', es => es.map(e => e.id || e.className))});
  out.blog = await shot();
  await p.evaluate(() => fakeRender());  // 앱이 다시 그려도 안 생김
  await p.waitForTimeout(300);
  out.again = await shot();
  await p.evaluate(() => { location.hash = '#/sns/lookbook'; });
  await p.waitForTimeout(400);
  out.look = await shot();
  out.errors = errors;
  console.log(JSON.stringify(out));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""


def _run(status: dict) -> dict:
    from test_dash_kkumi import _playwright_env

    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    data = {"status": status, "look": LOOK, "recipes": RECIPES, "naver": NAVER}
    out = subprocess.run([shutil.which("node") or "node", "-e", BROWSER, str(STATIC / "kz.js"), json.dumps(data, ensure_ascii=False)],
                         capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_real_browser_box_gone_when_off_lookbook_stays() -> None:
    got = _run(dict(STATUS, keyzard_on=False, blogs=[dict(b, waiting=[]) for b in STATUS["blogs"]]))
    assert got["errors"] == []
    for k in ("blog", "again"):
        assert "kzb" not in got[k]["ids"] and "키자드" not in got[k]["text"] and "앱 칸" in got[k]["text"], got[k]
    assert "kzk" in got["look"]["ids"] and "룩북 수집" in got["look"]["text"] and "코디 레시피" in got["look"]["text"]


def test_real_browser_box_stays_when_flag_true_or_missing() -> None:
    for st in (dict(STATUS, keyzard_on=True), STATUS):
        got = _run(st)
        assert got["errors"] == []
        assert got["blog"]["ids"][:2] == ["seg", "kzb"] and "등록 대기 2개" in got["blog"]["text"]
