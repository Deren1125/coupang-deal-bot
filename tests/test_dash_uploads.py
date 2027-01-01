"""올리기 할 일 (주인 11/08 — 롱폼·쇼츠·룩북 릴스·설명글을 합친 대시보드에, to do list 처럼).

1) clean: 쇼츠 서버 upload_tasks.json 을 엄격히 거름 (http 파일 주소·틀린 id·겹친 id·모르는 필드 버림 · 태그 정리 · 목록/items/tasks 모양).
2) tick: 10분마다만 읽음 · 404 = 아직 없음(빈 목록) · 응답 없음 = 지난 목록 그대로 + 한 줄.
3) view: 오늘·내일·이번 주·나중·지난 것 묶음 · 룩북 칸과 같은 편은 lb · 할 일 '쇼츠 올리기 N' (오늘·밀린 것, 체크·룩북 빼고).
4) uploads.done {id, done}: 봇 DB 만 · 틀린 args 는 bad_args · GET /dashboard/api/uploads (로그인 아래 · no-store).
5) shorts.js: 바깥 주소·innerHTML 없음 · 한국어 단추 · sns.js 가 meta sb-shorts 로 받음 · app.js SNS 칸 '올리기'.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import api as dash_api
from dealbot.dashboard import shell, uploadplan

STATIC = Path(__file__).resolve().parents[1] / "src" / "dealbot" / "dashboard" / "static"
TZ = ZoneInfo("Asia/Seoul")


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


def iso(d: datetime) -> str:
    return d.isoformat()


def put(bot: DealBot, items: list[dict], state: str = "ok", tried: float = 0.0) -> None:
    tz = ZoneInfo(bot.settings.app.timezone)
    bot.db.kv_set(uploadplan.CACHE_KEY, json.dumps({"state": state, "items": uploadplan.clean(items, tz), "tried": tried, "at": tried}))


# ---------------------------------------------------------------- 1) clean
def test_clean_filters_strictly() -> None:
    raw = {"items": [
        {"id": "a-1", "when": "2031-03-05T19:00:00+09:00", "platform": "youtube", "what": "쇼츠 A", "file_url": "https://x.example/a.mp4",
         "title": "제목", "description": "설명", "tags": ["#코디", "데일리룩", "코디"], "order": 2, "note": "메모", "secret": "버림"},
        {"id": "a-1", "when": "2031-03-05T20:00:00+09:00", "title": "같은 id"},
        {"id": "bad id!", "when": "2031-03-05T21:00:00", "platform": "naver_clip", "file_url": "http://x.example/b.mp4", "tags": "가 나,다"},
        "줄 아님", {"when": "날짜 아님", "platform": "틱톡?"}]}
    got = uploadplan.clean(raw, TZ)
    assert [x["id"] for x in got][0] == "a-1" and len(got) == 3
    a = got[0]
    assert a["plat"] == "유튜브" and a["tags"] == ["코디", "데일리룩"] and a["file_url"].startswith("https://") and "secret" not in a
    b = got[1]
    assert re.match(r"^h[0-9a-f]{12}$", b["id"]) and b["file_url"] == "" and b["plat"] == "네이버 클립" and b["tags"] == ["가", "나", "다"]
    assert b["when"] == datetime(2031, 3, 5, 21, tzinfo=TZ).timestamp()  # 시간대 없는 시각은 대시보드 시간대
    assert got[2]["when"] is None
    assert uploadplan.clean([{"id": "x"}], TZ)[0]["id"] == "x" and uploadplan.clean({"tasks": [{"id": "y"}]}, TZ)[0]["id"] == "y"
    with pytest.raises(ValueError):
        uploadplan.clean({"nope": 1}, TZ)


# ---------------------------------------------------------------- 2) tick
async def test_tick_every_ten_minutes_and_keeps_old_list(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    replies = [("ok", uploadplan.clean([{"id": "a", "when": "2031-03-05T19:00:00+09:00"}], TZ)), ("down", None), ("none", None)]

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        calls.append(1)
        return replies[len(calls) - 1]

    monkeypatch.setattr(uploadplan, "fetch", fake)
    assert await uploadplan.tick(bot, now=1000.0) == "ok 1"
    assert await uploadplan.tick(bot, now=1000.0 + 599) is None and len(calls) == 1
    assert await uploadplan.tick(bot, now=1000.0 + 600) == "down 1"  # 지난 목록 그대로
    v = uploadplan.view(bot, now=1000.0 + 600)
    assert "쇼츠 서버 응답 없음" in v["err"] and not v["ok"]
    assert await uploadplan.tick(bot, now=1000.0 + 1200) == "none 0"
    v = uploadplan.view(bot, now=1000.0 + 1200)
    assert v["err"] is None and v["empty"] and v["groups"] == []


def test_url_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(uploadplan.URL_ENV, raising=False)
    assert uploadplan.url() == uploadplan.DEFAULT_URL
    monkeypatch.setenv(uploadplan.URL_ENV, "http://plain.example/x.json")
    assert uploadplan.url() == uploadplan.DEFAULT_URL  # https 만
    monkeypatch.setenv(uploadplan.URL_ENV, "https://other.example/x.json")
    assert uploadplan.url() == "https://other.example/x.json"


# ---------------------------------------------------------------- 3) view · 할 일
def test_view_groups_lookbook_and_todo(bot: DealBot) -> None:
    tz = ZoneInfo(bot.settings.app.timezone)
    now_dt = datetime(2031, 3, 5, 14, 0, tzinfo=tz)
    now = now_dt.timestamp()
    put(bot, [
        {"id": "late", "when": iso(now_dt - timedelta(days=1)), "what": "쇼츠 B", "title": "어제 것"},
        {"id": "old", "when": iso(now_dt - timedelta(days=30)), "title": "너무 옛날"},
        {"id": "t2", "when": iso(now_dt.replace(hour=21)), "what": "롱폼", "order": 1},
        {"id": "t1", "when": iso(now_dt.replace(hour=19)), "what": "쇼츠 A", "platform": "instagram"},
        {"id": "lb-1", "when": iso(now_dt.replace(hour=20)), "what": "룩북 릴스"},
        {"id": "tm", "when": iso(now_dt + timedelta(days=1)), "what": "쇼츠 C"},
        {"id": "wk", "when": iso(now_dt + timedelta(days=4)), "what": "쇼츠 D"},
        {"id": "far", "when": iso(now_dt + timedelta(days=20))},
        {"id": "nodate"}])
    lb = {"items": [{"id": "lb-1"}]}
    v = uploadplan.view(bot, now=now, lookbook=lb)
    g = {x["key"]: [i["id"] for i in x["items"]] for x in v["groups"]}
    assert list(g) == ["today", "tomorrow", "week", "later", "past"]
    assert g == {"past": ["late"], "today": ["t1", "lb-1", "t2"], "tomorrow": ["tm"], "week": ["wk"], "later": ["far", "nodate"]}
    today = v["groups"][0]["items"]
    assert today[0]["hm"] == "19:00" and today[0]["when_text"] == "3/5(수) 19:00" and today[0]["plat"] == "인스타" and today[1]["lb"]
    assert v["todo"] == 3  # late·t1·t2 (룩북 같은 편 빼고)
    put(bot, [{"id": "t1", "when": iso(now_dt.replace(hour=19)), "gate_ok": False, "platform": "youtube_shorts", "platform_label": "유튜브 쇼츠"},
              {"id": "t2", "when": iso(now_dt.replace(hour=20)), "platform": "youtube_long"}])
    v = uploadplan.view(bot, now=now)
    a, b = v["groups"][0]["items"]
    assert (a["gate"], a["plat"], b["gate"], b["plat"], v["todo"]) == (False, "유튜브 쇼츠", True, "유튜브 (롱폼)", 1)  # 검수 대기는 안 셈
    put(bot, [
        {"id": "late", "when": iso(now_dt - timedelta(days=1)), "what": "쇼츠 B", "title": "어제 것"},
        {"id": "t2", "when": iso(now_dt.replace(hour=21)), "what": "롱폼", "order": 1},
        {"id": "t1", "when": iso(now_dt.replace(hour=19)), "what": "쇼츠 A", "platform": "instagram"},
        {"id": "lb-1", "when": iso(now_dt.replace(hour=20)), "what": "룩북 릴스"}])
    uploadplan.set_done(bot.db, "t1", True)
    assert uploadplan.count(bot, now, lb) == 2 and uploadplan.view(bot, now=now, lookbook=lb)["groups"][0]["items"][0]["done"]

    def goto(label: str, route: str) -> dict:
        return {"label": label, "goto": route}

    row = uploadplan.todo_item(bot, now, goto, lb)
    assert row["title"] == "숏폼·롱폼 올리기 2" and row["primary"]["goto"] == "#/sns/shorts" and row["iid"] == "uploads"
    uploadplan.set_done(bot.db, "t2", True)
    uploadplan.set_done(bot.db, "late", True)
    assert uploadplan.todo_item(bot, now, goto, lb) is None
    uploadplan.set_done(bot.db, "t2", False)
    assert uploadplan.done_ids(bot.db) == {"t1", "late"}


def test_state_todo_has_uploads_line(bot: DealBot) -> None:
    now = datetime.now(ZoneInfo(bot.settings.app.timezone))
    put(bot, [{"id": "n1", "when": iso(now - timedelta(minutes=5)), "what": "쇼츠 A"}])
    rows = [i for i in bot.dash_state.items() if i["iid"] == "uploads"]
    assert rows and rows[0]["title"] == "숏폼·롱폼 올리기 1"


# ---------------------------------------------------------------- 4) 체크 · API
async def test_uploads_done_action_and_api(bot: DealBot) -> None:
    now = datetime.now(ZoneInfo(bot.settings.app.timezone))
    put(bot, [{"id": "s-1", "when": iso(now), "what": "쇼츠 A", "title": "t", "description": "d", "tags": ["a"]}])
    h = session_headers(bot)
    status, got, _ = await post_json(bot, "/dashboard/api/action", {"action": "uploads.done", "args": {"id": "s-1", "done": True}}, h)
    assert status == 200 and got["status"] == "ok" and got["text"] == "올렸어요로 표시했어요"
    assert json.loads(bot.db.kv_get(uploadplan.DONE_KEY)) == ["s-1"]
    status, v, headers = await get_json(bot, "/dashboard/api/uploads", h)
    assert status == 200 and headers["Cache-Control"] == "no-store" and v["todo"] == 0
    assert any(i["id"] == "s-1" and i["done"] for g in v["groups"] for i in g["items"])
    status, got, _ = await post_json(bot, "/dashboard/api/action", {"action": "uploads.done", "args": {"id": "s-1", "done": False}}, h)
    assert status == 200 and got["text"] == "체크를 풀었어요" and json.loads(bot.db.kv_get(uploadplan.DONE_KEY)) == []
    for bad in ({"id": "BAD ID", "done": True}, {"id": "a", "done": "yes"}, {"id": 3, "done": True}, {"done": True}, {"id": "x" * 65, "done": True}):
        status, got, _ = await post_json(bot, "/dashboard/api/action", {"action": "uploads.done", "args": bad}, h)
        assert status == 400 and got["code"] == "bad_args", bad
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.7"}
    assert (await bot.web.dispatch("GET", "/dashboard/api/uploads", anon))[0] == 401


# ---------------------------------------------------------------- 5) shorts.js
def test_shorts_js_local_safe_korean_and_wired() -> None:
    js = (STATIC / "shorts.js").read_text(encoding="utf-8")
    assert "http://" not in js and "https://" not in js and "innerHTML" not in js and "eval(" not in js and "new Function" not in js
    for word in ("/dashboard/api/uploads", "uploads.done", "W.SBShorts", "'파일 받기'", "'제목 복사'", "'설명글+태그 복사'", "지난 것",
                 "rel: 'noopener noreferrer'", "clipboard"):
        assert word in js, word
    for label in re.findall(r"btn\('[^']*', '([^']*)'", js):
        assert re.search(r"[가-힣]", label), label
    sns = (STATIC / "sns.js").read_text(encoding="utf-8")
    assert "meta[name=sb-shorts]" in sns and "W.SBShorts" in sns and "k === 'shorts'" in sns
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "['shorts', '숏폼/롱폼']" in app and "'lookbook', 'shorts']" in app
    html = shell.page({"me": {}})
    assert re.search(r'<meta name="sb-shorts" content="/dashboard/static/shorts\.js\?v=[0-9a-f]{10}">', html)
    assert html.count("<script src=") == 1
    assert "shorts.js" in dash_api.APP_FILES
    node = shutil.which("node")
    if node:
        for f in ("shorts.js", "sns.js"):
            assert subprocess.run([node, "--check", str(STATIC / f)], capture_output=True).returncode == 0, f


# 진짜 크롬 (ops 원칙 24 — '[object'·'undefined'·'NaN' 없음 · 콘솔 오류 없음 · 폰 너비에서 가로로 안 넘침 · 단추 44px)
BROWSER = r"""
const {chromium} = require('playwright');
const fs = require('fs');
(async () => {
  const [js, css, view, shot] = [fs.readFileSync(process.argv[1], 'utf8'), fs.readFileSync(process.argv[2], 'utf8'), process.argv[3], process.argv[4]];
  const b = await chromium.launch();
  const p = await b.newPage({viewport: {width: 360, height: 900}});
  const errors = [], posts = [];
  p.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  p.on('pageerror', e => errors.push(String(e)));
  const html = '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<link rel="stylesheet" href="/dashboard/static/app.css"></head><body><main id="main"><div id="b"></div></main></body></html>';
  await p.route('http://dash.test/**', async r => {
    const u = new URL(r.request().url());
    const json = (status, d) => r.fulfill({status, contentType: 'application/json', body: JSON.stringify(d)});
    if (u.pathname === '/dashboard/') return r.fulfill({contentType: 'text/html', body: html});
    if (u.pathname.endsWith('app.css')) return r.fulfill({contentType: 'text/css', body: css});
    if (u.pathname.endsWith('shorts.js')) return r.fulfill({contentType: 'text/javascript', body: js});
    if (u.pathname === '/dashboard/api/uploads') return json(200, JSON.parse(view));
    if (u.pathname === '/dashboard/api/action') { posts.push(JSON.parse(r.request().postData())); return json(200, {status: 'ok', text: ''}); }
    return r.fulfill({status: 404, body: ''});
  });
  await p.goto('http://dash.test/dashboard/');
  await p.addScriptTag({url: '/dashboard/static/shorts.js'});
  await p.evaluate(() => {
    const D = document;
    const el = (t, a, ...kids) => { const e = D.createElement(t); for (const n in a || {}) { const v = a[n]; if (v == null || v === false) continue;
      if (n === 'class') e.className = v; else if (n.startsWith('on')) e.addEventListener(n.slice(2), v); else e.setAttribute(n, v === true ? '' : v); }
      for (const c of kids.flat(9)) if (c != null && c !== false) e.append(c.nodeType ? c : String(c)); return e; };
    const btn = (cls, label, on, x) => el('button', Object.assign({class: cls, type: 'button', onclick: on}, x), label);
    const api = async (path, opt = {}) => { const r = await fetch(path, {method: opt.method || 'GET', headers: {'Content-Type': 'application/json'},
      body: opt.body ? JSON.stringify(opt.body) : undefined}); return {status: r.status, data: await r.json()}; };
    window.SBShorts.view(D.getElementById('b'), {el, btn, api, toast: () => {}, S: {}});
  });
  await p.waitForSelector('.upr');
  const out = {};
  out.text = await p.$eval('#b', e => e.innerText);
  out.wide = await p.evaluate(() => document.documentElement.scrollWidth);
  out.btn = await p.$$eval('.upb .pb', es => Math.min(...es.map(e => Math.round(e.getBoundingClientRect().height))));
  await p.click('.upk input');
  await p.waitForFunction(() => document.querySelector('.upr.d'));
  if (shot) await p.screenshot({path: shot, fullPage: true});
  out.posts = posts; out.errors = errors;
  console.log(JSON.stringify(out));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""


def test_real_browser_renders_clean(bot: DealBot, tmp_path: Path) -> None:
    from test_dash_kkumi import _playwright_env

    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    tz = ZoneInfo(bot.settings.app.timezone)
    now_dt = datetime(2031, 3, 5, 14, 0, tzinfo=tz)
    put(bot, [
        # 오늘 수동 업로드(채널 있음) → 'Deren님이 할 일' 첫 카드 (파일 받기·제목/설명글 복사·체크)
        {"id": "t1", "when": iso(now_dt.replace(hour=19)), "platform": "naver_clip", "channel": "kculture", "status": "대기",
         "what": "쇼츠 A", "file_url": "https://x.example/a.mp4",
         "title": "겨울 니트 코디 3가지 — 아주 긴 제목이 폰에서 어떻게 꺾이는지 보는 줄", "description": "설명", "tags": ["코디", "데일리룩"],
         "note": "음악은 앱에서"},
        # 오늘 수동 업로드(채널 미지정) → 주인 할 일이 보관 칸으로 숨지 않음
        {"id": "t2", "when": iso(now_dt.replace(hour=21)), "platform": "naver_clip", "what": "쇼츠 B", "title": "채널 없는 오늘 클립"},
        # 자동 유튜브 예약 → 7일 달력 ✓ + '자동 예약·공개됨' 접힘 칸
        {"id": "t3", "when": iso(now_dt.replace(hour=22)), "platform": "youtube_shorts", "channel": "motivation", "status": "대기",
         "what": "쇼츠", "title": "자동 예약 쇼츠", "file_url": "https://x.example/c.mp4"},
        # 사연 한 숟갈 롱폼 본편 → '롱폼 (1)' 탭
        {"id": "sen-1", "when": iso(now_dt.replace(hour=20)), "platform": "youtube_long", "channel": "senior", "status": "대기",
         "what": "롱폼 본편", "title": "사연 한 숟갈 1편 본편"},
        # 옛/룩북·어제 항목 → '보관' 접힘 칸
        {"id": "lb-1", "when": iso(now_dt.replace(hour=20)), "platform": "instagram", "channel": "lookbook", "what": "룩북 릴스"},
        {"id": "old", "when": iso(now_dt - timedelta(days=1)), "what": "쇼츠 B", "title": "어제 것"}])
    view = uploadplan.view(bot, now=now_dt.timestamp(), lookbook={"items": [{"id": "lb-1"}]})
    out = subprocess.run([shutil.which("node") or "node", "-e", BROWSER, str(STATIC / "shorts.js"), str(STATIC / "app.css"),
                          json.dumps(view, ensure_ascii=False), os.environ.get("UPLOADS_SHOT", "")],
                         capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["errors"] == []
    for bad in ("[object", "undefined", "NaN", "null"):
        assert bad not in got["text"], (bad, got["text"])
    for word in ("숏폼 (2)", "롱폼 (1)", "다음 7일 예약 달력", "쓸데없는데 궁금해", "Deren님이 할 일", "Korea Rules", "19:00", "네이버 클립",
                 "파일 받기", "제목 복사", "설명글+태그 복사", "채널 없는 오늘 클립", "자동 예약·공개됨 (2건)", "보관 (2건"):
        assert word in got["text"], word
    assert got["wide"] <= 360 and got["btn"] >= 44
    (sent,) = got["posts"]
    assert sent["action"] == "uploads.done" and sent["args"] == {"id": "t1", "done": True}


# ---------------------------------------------------------------- 6) 유튜브 받기 계정 카드 (11/14 쇼츠 총괄)
YT_SHIM = r"""
const out = {};
class T { constructor(s) { this.data = s; } get nodeType() { return 3; } get textContent() { return this.data; } }
class E {
  constructor(t) { this.tagName = t.toUpperCase(); this.children = []; this.attrs = {}; this.className = ''; this._t = ''; this.style = {}; this.hidden = false; }
  get nodeType() { return 1; }
  get firstChild() { return this.children[0] || null; }
  set textContent(v) { this._t = String(v); this.children = []; }
  get textContent() { return this._t + this.children.map(c => c.textContent).join(''); }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(n, f) { if (n === 'click') this.onclick = f; }  // 12/30: '오늘 올린 영상' 접기 단추를 눌러 봄
  append(...cs) { cs.forEach(c => this.children.push(c.nodeType ? c : new T(String(c)))); }
  prepend() {} replaceChildren(...cs) { this.children = []; this.append(...cs); }
  all(f, a = []) { for (const c of this.children) if (c.nodeType === 1) { if (f(c)) a.push(c); c.all(f, a); } return a; }
}
const ids = {main: new E('main'), boot: new E('script'), toast: new E('div')};
ids.boot.textContent = JSON.stringify({me: {csrf: 't'}});
ids.main.append(new E('p'));
global.location = {hash: '#/todo'};
global.window = {SBHub: {}, addEventListener() {}, dispatchEvent() {}, localStorage: {getItem: () => 'blog'}, navigator: {}};
global.MutationObserver = class { observe() {} };
global.document = {readyState: 'complete', visibilityState: 'visible', head: new E('head'), getElementById: i => ids[i] || null, createElement: t => new E(t), addEventListener() {}};
const UP = JSON.parse(process.argv[2]), fail = process.argv[3] === 'fail';
const urls = [];
global.fetch = async url => {
  urls.push(url);
  if (fail && url === '/dashboard/api/uploads') throw new Error('net');
  return url === '/dashboard/api/routine' ? {status: 200, json: async () => ({day: 'd', today: true, slots: [], total: 0, done: 0})} : {status: 200, json: async () => UP};
};
(async () => {
  require(process.argv[1]);
  await new Promise(r => setTimeout(r, 20));
  const R = window.SBRoutine, p = R.part('shorts', '숏폼·롱폼', [], []);
  out.urls = urls; out.parts = p.length;
  const yts = p.length ? p[0].all(c => c.attrs['data-id'] === 'yt-alive') : [];
  out.n = R.cnt.shorts.n; out.card = yts.map(c => c.textContent);
  out.links = yts.length ? yts[0].all(c => c.tagName === 'A').map(a => [a.textContent, a.attrs.href, a.attrs.target, a.attrs.rel]) : [];
  out.hot = p.length ? p[0].all(c => c.className === 'hu').map(c => c.textContent) : [];
  out.auto = p.length ? p[0].all(c => c.attrs['data-id'] === 'sh-auto').map(c => c.textContent) : [];
  out.todos = p.length ? p[0].all(c => (c.attrs['data-id'] || '').startsWith('up:')).map(c => c.textContent) : [];
  const fold = p.length ? p[0].all(c => c.tagName === 'BUTTON' && c.className === 'sl') : [];  // 12/30 주인: '오늘 올린 영상' 기본 접힘
  out.fold = fold.map(c => [c.textContent, c.attrs['aria-expanded']]);
  out.shut = p.length ? p[0].all(c => (c.attrs['data-id'] || '').startsWith('pub')).length : 0;
  if (fold.length) fold[0].onclick();
  const q = fold.length ? R.part('shorts', '숏폼·롱폼', [], []) : p;
  out.pubs = q.length ? q[0].all(c => (c.attrs['data-id'] || '').startsWith('pub')).map(c => [c.attrs['data-id'], c.textContent,
    ...c.all(a => a.tagName === 'A').map(a => [a.attrs.href, a.attrs.target, a.attrs.rel])]) : [];
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def test_shorts_back_in_todo_tab(bot: DealBot) -> None:
    """12/11 오후 주인 '숏폼 롱폼도 넣어는 줘야지' (오전엔 '할 일 탭에서, sns, 숏폼은 지워도 돼'): 할 일 탭이 /api/uploads 를 다시 받고 숏폼·롱폼 칸을 그림."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    view = _yt_view(bot, {"ok": False, "kind": "login", "why": "로그인 풀림", "at": "2031-03-05T14:07:00+09:00"})
    out = subprocess.run([node, "-e", YT_SHIM, str(STATIC / "routine.js"), json.dumps(view, ensure_ascii=False)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    # 12/30: 할 일 탭 맨 위 '영상 올린 뒤 할 일' 목록도 받음 (shtodo — 고정 주소 하나)
    # 01/01: '오늘 온 알림' 칸 (notices_today) 도 할 일 탭을 열 때 한 번
    assert got["urls"] == ["/dashboard/api/routine", "/dashboard/api/uploads", "/dashboard/api/shorts_todo", "/dashboard/api/notices_today"] and got["parts"] == 1 and got["n"] == 1 and got["hot"] == ["급함 1"]


def test_published_24h_list_server_and_todo_tab(bot: DealBot) -> None:
    """12/11 주인 '무슨 영상 발행했는지 알 수 있게 — 할 일 탭에서': uploadplan.published = 쇼츠 서버 일정의 공개·완료 줄 중 최근 24시간
    (public_at → 없으면 when) · 최신 먼저 · 채널·플랫폼·제목·숏폼/롱폼·HH:MM(KST)·https 주소 → 숏폼·롱폼 칸 '오늘 올린 영상 (24시간)'."""
    now = datetime(2031, 3, 5, 15, 0, tzinfo=TZ)
    put(bot, [
        {"id": "s1", "when": iso(now - timedelta(hours=3)), "platform": "youtube_shorts", "what": "쇼츠 A", "title": "고양이 쇼츠", "status": "공개",
         "channel": "animals", "platform_id": "abcdefghijk", "public_at": iso(now - timedelta(hours=2, minutes=30))},
        {"id": "l1", "when": iso(now - timedelta(hours=5)), "platform": "youtube_long", "what": "롱폼", "title": "사연 1편 " + "가" * 80, "status": "완료",
         "channel": "senior", "public_url": "https://www.youtube.com/watch?v=zyxwvutsrqp"},
        {"id": "r1", "when": iso(now - timedelta(hours=1)), "platform": "instagram_reels", "what": "릴스", "title": "룩북 릴스", "status": "공개", "channel": "lookbook"},
        {"id": "old", "when": iso(now - timedelta(hours=30)), "platform": "tiktok", "title": "어제 것", "status": "공개"},
        {"id": "wait", "when": iso(now - timedelta(hours=1)), "platform": "youtube_shorts", "title": "아직 대기", "status": "대기"},
        {"id": "todo", "when": iso(now - timedelta(hours=1)), "platform": "todo", "title": "확인", "status": "완료"},
        {"id": "next", "when": iso(now + timedelta(hours=3)), "platform": "naver_clip", "title": "나중 공개", "status": "공개"},
    ])
    v = uploadplan.view(bot, now=now.timestamp())
    ps = v["published_24h"]
    assert [p["id"] for p in ps] == ["r1", "s1", "l1"]  # 최신 먼저 · 24시간 밖·대기·확인 줄·앞으로 것은 뺌
    r1, s1, l1 = ps
    assert (r1["plat"], r1["form"], r1["hm"], r1["url"]) == ("인스타", "숏폼", "14:00", "")
    assert (s1["plat"], s1["form"], s1["hm"], s1["url"], s1["title"]) == ("유튜브", "숏폼", "12:30", "https://youtu.be/abcdefghijk", "고양이 쇼츠")
    assert (l1["form"], l1["hm"], l1["url"]) == ("롱폼", "10:00", "https://www.youtube.com/watch?v=zyxwvutsrqp") and len(l1["title"]) == 61
    assert all(p["ch"] for p in ps)
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    out = subprocess.run([node, "-e", YT_SHIM, str(STATIC / "routine.js"), json.dumps(v, ensure_ascii=False)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["fold"] == [["▸ 오늘 올린 영상 (24시간)3개", "false"]] and got["shut"] == 0  # 12/30 주인: 기본 접힘 (누르면 펼침)
    rows = got["pubs"]
    assert [r[0] for r in rows] == ["pub:r1", "pub:s1", "pub:l1"]
    assert rows[0][1] == f"▶룩북 릴스14:00 · {r1['ch']} · 인스타 · 숏폼" and len(rows[0]) == 2  # 주소 없으면 단추 없음
    assert rows[1][1].startswith("▶고양이 쇼츠12:30 · ") and rows[1][1].endswith(" · 유튜브 · 숏폼보기 ↗")
    assert rows[1][2] == ["https://youtu.be/abcdefghijk", "_blank", "noopener noreferrer"]
    # 비었으면 접힌 줄에 '없음' (칸은 그대로 보임 — 12/30 접힘)
    put(bot, [{"id": "wait", "when": iso(now - timedelta(hours=1)), "platform": "youtube_shorts", "title": "아직 대기", "status": "대기"}])
    v = uploadplan.view(bot, now=now.timestamp())
    assert v["published_24h"] == []
    out = subprocess.run([node, "-e", YT_SHIM, str(STATIC / "routine.js"), json.dumps(v, ensure_ascii=False)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["parts"] == 1 and got["fold"] == [["▸ 오늘 올린 영상 (24시간)없음", "false"]] and got["pubs"] == []


def _yt_view(bot: DealBot, raw: dict | None) -> dict:
    # 11/14 점검 14: yt 는 따로 작은 kv uploads:yt 에
    st = uploadplan.yt_state(bot.db)
    if raw is not None:
        st["yt"] = uploadplan.yt_clean(raw, TZ)
    bot.db.kv_set(uploadplan.YT_KEY, json.dumps(st))
    return uploadplan.view(bot, now=datetime(2031, 3, 4, 15, 0, tzinfo=TZ).timestamp())  # 값(3/5)보다 앞 — 날짜로 보임·묵지 않음


def test_yt_clean_kinds_and_time() -> None:
    at = datetime(2031, 3, 5, 14, 7, tzinfo=TZ).isoformat()
    assert uploadplan.yt_clean({"ok": True, "kind": "ok", "why": "", "at": at}, TZ) == {"kind": "ok", "why": "", "ts": datetime(2031, 3, 5, 14, 7, tzinfo=TZ).timestamp(), "page": "/ytlogin.html"}
    assert uploadplan.yt_clean({"ok": False, "kind": "login", "why": "쿠키 만료", "at": at}, TZ)["kind"] == "login"
    assert uploadplan.yt_clean({"ok": False, "kind": "weird", "at": 1900000000}, TZ)["kind"] == "other"
    assert uploadplan.yt_clean({"ok": True}, TZ)["ts"] is None and uploadplan.yt_clean({"ok": True}, TZ)["kind"] == "ok"
    assert uploadplan.yt_clean({"ok": True, "login_page": "/ytlogin2.html"}, TZ)["page"] == "/ytlogin2.html"
    for bad in ("https://evil.example/x", "//evil.example/x", "/../x", "x", 5):
        assert uploadplan.yt_clean({"ok": True, "login_page": bad}, TZ)["page"] == "/ytlogin.html"
    now = datetime(2031, 3, 5, 10, 0, tzinfo=TZ).timestamp()
    assert [uploadplan.yt_when(datetime(2031, 3, d, 8, 50, tzinfo=TZ).timestamp(), now, TZ) for d in (5, 4, 2)] == ["오늘 08:50", "어제 08:50", "3/2 08:50"]
    assert uploadplan.yt_when(None, now, TZ) == ""
    with pytest.raises(ValueError):
        uploadplan.yt_clean([1], TZ)


def _kst(d: int, h: int, m: int = 0) -> float:
    return datetime(2031, 3, d, h, m, tzinfo=TZ).timestamp()


async def test_tick_yt_absent_failure_keeps_last(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    replies = [("ok", {"kind": "login", "why": "x", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}), ("down", None), ("none", None)]
    n = []

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        n.append(1)
        return replies[len(n) - 1]

    monkeypatch.setattr(uploadplan, "fetch_yt", fake)
    t0 = _kst(5, 9, 0)  # 아침 갱신 창(08:50~09:30) — 5분마다
    assert uploadplan.view(bot, now=t0)["yt"] is None  # 아직 없음 = 조용히 아무것도 없음
    assert await uploadplan.tick_yt(bot, now=t0) == "ok"
    assert await uploadplan.tick_yt(bot, now=t0 + 100) is None and len(n) == 1  # 5분 안엔 다시 안 읽음
    v = uploadplan.view(bot, now=t0 + 100)["yt"]
    assert v["kind"] == "login" and v["login_url"].endswith("/ytlogin.html")
    assert await uploadplan.tick_yt(bot, now=t0 + 300) == "down" and uploadplan.view(bot, now=t0 + 300)["yt"]["kind"] == "login"  # 실패 = 지난 값
    assert await uploadplan.tick_yt(bot, now=t0 + 600) == "none" and uploadplan.view(bot, now=t0 + 600)["yt"] is None


async def test_tick_yt_every_30_minutes_outside_the_morning_window(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    n = []

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        n.append(1)
        return "ok", {"kind": "ok", "why": "", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}

    monkeypatch.setattr(uploadplan, "fetch_yt", fake)
    t0 = _kst(5, 14, 0)
    assert await uploadplan.tick_yt(bot, now=t0) == "ok"
    assert await uploadplan.tick_yt(bot, now=t0 + 600) is None  # 낮엔 10분 뒤에도 안 읽음
    assert await uploadplan.tick_yt(bot, now=t0 + 1800) == "ok" and len(n) == 2
    assert uploadplan.yt_every(_kst(6, 8, 49), TZ) == 1800 and uploadplan.yt_every(_kst(6, 8, 50), TZ) == 300
    assert uploadplan.yt_every(_kst(6, 9, 29), TZ) == 300 and uploadplan.yt_every(_kst(6, 9, 30), TZ) == 1800


async def test_tick_yt_does_not_rewrite_the_uploads_cache(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    put(bot, [{"id": "a", "when": "2031-03-05T19:00:00+09:00"}], tried=123.0)
    before = bot.db.kv_get(uploadplan.CACHE_KEY)

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", {"kind": "ok", "why": "", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}

    monkeypatch.setattr(uploadplan, "fetch_yt", fake)
    writes: list[str] = []
    real = bot.db.kv_set

    def spy(k: str, v: str) -> None:
        writes.append(k)
        real(k, v)

    monkeypatch.setattr(bot.db, "kv_set", spy)
    for i in range(3):
        assert await uploadplan.tick_yt(bot, now=_kst(5, 9, 0) + i * 300) == "ok"
    assert writes == [uploadplan.YT_KEY] * 3 and bot.db.kv_get(uploadplan.CACHE_KEY) == before
    assert "yt" not in uploadplan.cache(bot.db)


async def test_tick_yt_reads_the_old_cache_spot_once(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    # 배포 전 값(일정 캐시 안 yt)도 카드에 보임 — 첫 읽기 뒤엔 uploads:yt 로
    bot.db.kv_set(uploadplan.CACHE_KEY, json.dumps({"yt": {"kind": "ok", "why": "", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}, "yt_tried": 1.0}))
    assert uploadplan.view(bot, now=_kst(5, 12))["yt"]["kind"] == "ok"


async def test_yt_ok_to_login_pushes_once_a_day(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    pushes: list[dict] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append({"title": title, "body": body, "url": url, "tag": tag})
            return 1

    bot.router = Router()  # type: ignore[assignment]
    kinds = iter(["ok", "login", "login", "ok", "login", "ok", "login"])

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", {"kind": next(kinds), "why": "쿠키 만료", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}

    monkeypatch.setattr(uploadplan, "fetch_yt", fake)
    t = _kst(5, 10)
    for i in range(5):  # ok → login(알림) → login(그대로) → ok → login(같은 날 — 또 안 보냄)
        assert await uploadplan.tick_yt(bot, now=t + i * 1800) == "ok"
    assert len(pushes) == 1 and pushes[0]["tag"] == "yt-alive" and pushes[0]["url"] == "/dashboard/#/sns/shorts"
    assert "다시 로그인" in pushes[0]["body"] and "텔레그램" not in pushes[0]["body"]
    t2 = _kst(6, 10)  # 다음 날: ok → login 이면 다시 한 통
    assert await uploadplan.tick_yt(bot, now=t2) == "ok" and await uploadplan.tick_yt(bot, now=t2 + 1800) == "ok"
    assert len(pushes) == 2


async def test_yt_first_value_login_does_not_push(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    pushes: list[str] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append(tag)
            return 1

    bot.router = Router()  # type: ignore[assignment]

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", {"kind": "login", "why": "", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}

    monkeypatch.setattr(uploadplan, "fetch_yt", fake)
    assert await uploadplan.tick_yt(bot, now=_kst(5, 10)) == "ok" and pushes == []  # 바뀐 게 아님 (처음 본 값)


async def test_yt_login_push_is_done_only_after_a_device_got_it(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    # 마지막 검토 11/14: 기기 0대·오류로 못 간 알림을 '보냄'으로 적으면 그대로 잃음 (점검 13 과 같은 원칙) — 같은 날 안에서 다음 읽기 때 다시
    results: list[object] = [0, RuntimeError("push down"), 1]
    pushes: list[str] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append(body)
            r = results.pop(0)
            if isinstance(r, Exception):
                raise r
            return int(r)  # type: ignore[call-overload]

    bot.router = Router()  # type: ignore[assignment]
    kinds = iter(["ok"] + ["login"] * 6)

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", {"kind": next(kinds), "why": "쿠" * 200, "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}

    monkeypatch.setattr(uploadplan, "fetch_yt", fake)
    t = _kst(5, 10)
    for i in range(3):  # ok → login(0대) → login(오류)
        await uploadplan.tick_yt(bot, now=t + i * 1800)
    assert len(pushes) == 2 and not uploadplan.yt_state(bot.db).get("alerted")
    await uploadplan.tick_yt(bot, now=t + 3 * 1800)  # 이번엔 한 대
    st = uploadplan.yt_state(bot.db)
    assert len(pushes) == 3 and st["alerted"] is True and st["alert_day"] == "2031-03-05" and "want" not in st
    await uploadplan.tick_yt(bot, now=t + 4 * 1800)
    assert len(pushes) == 3  # 간 뒤엔 다시 안 보냄
    assert all(len(b) <= 120 and b.endswith("(주인이 눌러야 해요)") for b in pushes)  # 긴 까닭이 할 일을 밀어내지 않음 (본문 120자)


async def test_yt_login_push_not_retried_after_midnight(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    pushes: list[str] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append(tag)
            return 0  # 기기 없음

    bot.router = Router()  # type: ignore[assignment]
    kinds = iter(["ok"] + ["login"] * 5)

    async def fake(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", {"kind": next(kinds), "why": "", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}

    monkeypatch.setattr(uploadplan, "fetch_yt", fake)
    t = _kst(5, 23)
    for i in range(2):  # 23:00 ok → 23:30 login (0대)
        await uploadplan.tick_yt(bot, now=t + i * 1800)
    assert len(pushes) == 1 and uploadplan.yt_state(bot.db)["want"] == "2031-03-05"
    for i in range(2, 4):  # 00:00 · 00:30 — 날이 바뀌면 그만
        await uploadplan.tick_yt(bot, now=t + i * 1800)
    assert len(pushes) == 1 and "want" not in uploadplan.yt_state(bot.db)
    assert uploadplan.view(bot, now=t + 4 * 1800)["yt"]["kind"] == "login"  # 카드는 그대로


def test_yt_stale_value_is_not_shown_as_ok(bot: DealBot) -> None:
    ts = _kst(5, 8, 50)
    bot.db.kv_set(uploadplan.YT_KEY, json.dumps({"yt": {"kind": "ok", "why": "", "ts": ts, "page": "/ytlogin.html"}, "tried": ts, "fails": 0}))
    assert uploadplan.view(bot, now=ts + 35 * 3600)["yt"]["kind"] == "ok"
    v = uploadplan.view(bot, now=ts + 37 * 3600)["yt"]
    assert v["kind"] == "other" and v["why"] == "쇼츠 서버 확인이 1일째 안 옴"  # 3/5 값 → 3/6 밤
    v = uploadplan.view(bot, now=ts + 74 * 3600)["yt"]
    assert v["why"] == "쇼츠 서버 확인이 3일째 안 옴"
    # 값은 새것이어도 읽기가 계속 실패하면 확인 안 됨
    bot.db.kv_set(uploadplan.YT_KEY, json.dumps({"yt": {"kind": "ok", "why": "", "ts": ts, "page": "/ytlogin.html"}, "tried": ts, "fails": 12}))
    assert uploadplan.view(bot, now=ts + 6 * 3600)["yt"] == {**uploadplan.view(bot, now=ts + 6 * 3600)["yt"], "kind": "other", "why": "쇼츠 서버 확인이 1일째 안 옴"}


async def test_yt_fails_counter(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    async def down(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "down", None

    monkeypatch.setattr(uploadplan, "fetch_yt", down)
    bot.db.kv_set(uploadplan.YT_KEY, json.dumps({"yt": {"kind": "ok", "why": "", "ts": _kst(5, 8, 50), "page": "/ytlogin.html"}}))
    t = _kst(5, 10)
    for i in range(12):
        await uploadplan.tick_yt(bot, now=t + i * 1800)
    assert uploadplan.yt_state(bot.db)["fails"] == 12 and uploadplan.view(bot, now=t + 12 * 1800)["yt"]["kind"] == "other"


def test_yt_urls_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(uploadplan.YT_URL_ENV, raising=False)
    monkeypatch.delenv(uploadplan.YT_BASE_ENV, raising=False)
    assert uploadplan.yt_url() == uploadplan.YT_URL and uploadplan.yt_base() == uploadplan.YT_BASE
    monkeypatch.setenv(uploadplan.YT_URL_ENV, "http://plain.example/yt.json")
    assert uploadplan.yt_url() == uploadplan.YT_URL  # https 만
    monkeypatch.setenv(uploadplan.YT_URL_ENV, "https://new.example/sub/yt_alive.json")
    monkeypatch.setenv(uploadplan.YT_BASE_ENV, "https://new.example/")
    assert uploadplan.yt_url() == "https://new.example/sub/yt_alive.json" and uploadplan.yt_base() == "https://new.example"


async def test_fetch_yt_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    real = httpx.AsyncClient

    def mk(handler):  # type: ignore[no-untyped-def]
        return lambda **kw: real(transport=httpx.MockTransport(handler), **{k: v for k, v in kw.items() if k != "transport"})

    for code, body, want in ((200, '{"ok": true, "kind": "ok", "at": "2031-03-05T14:07:00+09:00"}', "ok"), (404, "", "none"), (500, "", "down"), (200, "not json", "down")):
        monkeypatch.setattr(httpx, "AsyncClient", mk(lambda r, c=code, b=body: httpx.Response(c, content=b)))
        assert (await uploadplan.fetch_yt(TZ))[0] == want

    def boom(r):  # type: ignore[no-untyped-def]
        raise httpx.ConnectError("x")

    monkeypatch.setattr(httpx, "AsyncClient", mk(boom))
    assert await uploadplan.fetch_yt(TZ) == ("down", None)


@pytest.mark.parametrize("raw,card,n,hot", [
    ({"ok": True, "kind": "ok", "why": "", "at": "2031-03-05T14:07:00+09:00"}, "유튜브 받기 계정✅ 정상 · 3/5 14:07", 0, []),
    ({"ok": False, "kind": "login", "why": "로그인 풀림", "at": "2031-03-05T14:07:00+09:00"}, "유튜브 받기 계정❗다시 로그인 필요 · 3/5 14:07다시 로그인", 1, ["급함 1"]),
    ({"ok": False, "kind": "runtime", "why": "크롬 죽음", "at": "2031-03-05T14:07:00+09:00"}, "유튜브 받기 계정⚠ 서버 문제 — 총괄이 보고 있어요 (크롬 죽음) · 3/5 14:07", 0, []),
    ({"ok": False, "kind": "other", "why": "", "at": "2031-03-05T14:07:00+09:00"}, "유튜브 받기 계정⚠ 서버 문제 — 총괄이 보고 있어요 · 3/5 14:07", 0, []),
    (None, None, 0, []),
])
def test_yt_card_in_shorts_category(bot: DealBot, raw: dict | None, card: str | None, n: int, hot: list[str]) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    view = _yt_view(bot, raw)
    out = subprocess.run([node, "-e", YT_SHIM, str(STATIC / "routine.js"), json.dumps(view, ensure_ascii=False)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["card"] == ([card] if card else []) and got["n"] == n and got["hot"] == hot
    if raw and raw["kind"] == "login":  # 주인이 누를 때만 새 탭 (자동으로 열지 않음)
        assert got["links"] == [["다시 로그인", "https://3-35-144-76.sslip.io/ytlogin.html", "_blank", "noopener noreferrer"]]
    else:
        assert got["links"] == []
    assert "window.open" not in (STATIC / "routine.js").read_text(encoding="utf-8")


def test_yt_card_fetch_failure_does_not_break(bot: DealBot) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    out = subprocess.run([node, "-e", YT_SHIM, str(STATIC / "routine.js"), "{}", "fail"], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["card"] == []


# ---------------------------------------------------------------- 7) 주인 손일 앱 푸시 (고정 댓글 · 확인/결정 · 오류 · 저작권 · 직접 올리기)
async def test_owner_action_pin_comment_pushes_once_and_no_boot_spam(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    pushes: list[dict] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append({"title": title, "body": body, "url": url, "tag": tag})
            return 1

    bot.router = Router()  # type: ignore[assignment]
    t0 = _kst(5, 19, 0)
    old_done = {"id": "old-pub", "when": "2031-03-05T18:00:00+09:00", "platform": "youtube_long", "status": "공개",
                "platform_id": "AAA111bbb22", "title": "이미 공개된 영상", "upload_note": "첫 댓글 달림 — 고정은 앱에서 손으로"}
    new_pin = {"id": "sen-ep1", "when": "2031-03-05T19:00:00+09:00", "platform": "youtube_long", "status": "공개",
               "platform_id": "ABC123def45", "public_at": "2031-03-05T19:05:00+09:00",
               "title": "사연 한 숟갈 1편", "comment": "여러분이라면 어떻게 하셨을까요?",
               "upload_note": "첫 댓글 달림 — 고정은 앱에서 손으로"}
    seq = iter([[old_done], [old_done, new_pin], [old_done, new_pin]])

    async def fake_fetch(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", uploadplan.clean(next(seq), tz)

    monkeypatch.setattr(uploadplan, "fetch", fake_fetch)
    monkeypatch.setattr(uploadplan, "tick_yt", lambda b, n: _noop_async())

    # 1차 실행: 기준선 시딩만 — 옛 항목 부팅 스팸 0통
    await uploadplan.tick(bot, now=t0)
    assert pushes == [] and uploadplan.alerts_state(bot.db)["seeded"] is True

    # 2차 실행(10분 뒤): 새 공개 영상 고정 댓글 필요 → 즉시 푸시 1통!
    await uploadplan.tick(bot, now=t0 + 600)
    assert len(pushes) == 1
    assert pushes[0]["title"] == "📌 고정 댓글 눌러 주세요"
    assert "사연 한 숟갈 1편" in pushes[0]["body"] and "고정" in pushes[0]["body"]
    assert pushes[0]["url"] == "/dashboard/#/sns/shorts" and pushes[0]["tag"] == "shorts-owner"

    # 3차 실행(20분 뒤): 같은 항목은 중복 발송 0통
    await uploadplan.tick(bot, now=t0 + 1200)
    assert len(pushes) == 1

    # 12/09 Deren님 원칙: 고정 댓글은 앱 알림만 보내고 할일(owner_actions · todo_items · todo · todo_item)에는 절대 넣지 않음!
    v = uploadplan.view(bot, now=t0 + 1200)
    assert all(x["id"] != "sen-ep1" for x in v["owner_actions"])
    assert all(x["id"] != "sen-ep1" for x in v["todo_items"])
    assert v["todo"] == 0
    row = uploadplan.todo_item(bot, t0 + 1200, lambda label, route: {"label": label, "goto": route})
    assert row is None
    # 대신 전체 일정(groups)에서는 공개 완료 + watch_url(youtu.be)로 깔끔하게 확인 가능
    pub_row = next(x for g in v["groups"] for x in g["items"] if x["id"] == "sen-ep1")
    assert pub_row["watch_url"] == "https://youtu.be/ABC123def45" and pub_row["auto"] is True and pub_row["actions"] == []


def test_redesigned_shorts_todo_tab_excludes_auto_yt_and_pin_comment_keeps_real_actions(bot: DealBot) -> None:
    """12/09 Deren님 '할일 숏폼 탭 새롭게 싹 고쳐 + 고정댓글은 알림만·할일 제외' 검증."""
    tz = ZoneInfo(bot.settings.app.timezone)
    now_dt = datetime(2031, 3, 5, 14, 0, tzinfo=tz)
    now = now_dt.timestamp()
    put(bot, [
        # 1) 자동 처리되는 유튜브들 → 할일 제외, auto_summary 에만 집계!
        {"id": "yt-pub", "when": iso(now_dt.replace(hour=12)), "platform": "youtube_shorts", "status": "공개",
         "platform_id": "AAA111bbb22", "title": "자동 공개 완료 쇼츠", "comment": "댓글 고정 필요", "upload_note": "첫 댓글 달림 — 고정은 앱에서 손으로"},
        {"id": "yt-wait", "when": iso(now_dt.replace(hour=18)), "platform": "youtube_shorts", "status": "대기",
         "title": "오늘 자동 예약 대기 쇼츠"},
        {"id": "yt-sent", "when": iso(now_dt.replace(hour=19)), "platform": "youtube_long", "status": "보냄",
         "title": "오늘 예약 업로드 완료 롱폼"},
        {"id": "yt-gate", "when": iso(now_dt.replace(hour=20)), "platform": "youtube_shorts", "status": "대기",
         "gate_ok": False, "title": "검수 대기 쇼츠"},
        {"id": "yt-tmrw", "when": iso(now_dt + timedelta(days=1)), "platform": "youtube_shorts", "status": "대기",
         "title": "내일 자동 쇼츠"},
        # 2) Shorts-Auto 가 만든 '첫 댓글 고정' 단독 todo-pub-* 카드 → 할일 제외!
        {"id": "todo-pub-yt-pub", "when": iso(now_dt.replace(hour=12, minute=5)), "platform": "todo",
         "title": "📌 [바른 정책노트] 쇼츠 공개 — 1가지", "note": "로그인: derenshorts\n① 첫 댓글 고정"},
        # 3) 진짜 주인이 손대야 하는 항목 2개 → 할일 포함!
        {"id": "todo-voice", "platform": "todo", "what": "목소리 선택", "title": "고마운 이야기 목소리 고르기",
         "action_url": "https://example.test/voice/index.html", "note": "시료 3개 중 고르기"},
        {"id": "yt-err", "when": iso(now_dt.replace(hour=13)), "platform": "youtube_shorts", "status": "실패",
         "title": "업로드 실패 쇼츠", "error": "채널 전화 인증 필요"},
    ])
    v = uploadplan.view(bot, now=now)
    assert v["todo"] == 2
    assert [x["id"] for x in v["todo_items"]] == ["yt-err", "todo-voice"]
    assert v["auto_summary"] == {
        "today_public": 1,
        "today_scheduled": 2,
        "waiting_gate": 1,
        "line": "오늘 공개 1 · 자동 예약 2 · 검수 중 1",
    }

    node = shutil.which("node")
    if node:
        out = subprocess.run(
            [node, "-e", YT_SHIM, str(STATIC / "routine.js"), json.dumps(v, ensure_ascii=False)],
            capture_output=True, text=True, timeout=30,
        )
        assert out.returncode == 0, out.stderr
        got = json.loads(out.stdout)
        assert got["n"] == 2
        assert got["hot"] == ["급함 2"]
        assert len(got["todos"]) == 2
        joined_todos = " ".join(got["todos"])
        assert "고마운 이야기 목소리 고르기" in joined_todos and "업로드 실패 쇼츠" in joined_todos
        assert "자동 공개 완료 쇼츠" not in joined_todos and "자동 예약 대기 쇼츠" not in joined_todos and "검수 대기 쇼츠" not in joined_todos
        assert got["auto"] and "오늘 공개 1 · 자동 예약 2 · 검수 중 1" in got["auto"][0]
        assert "고정댓글은 알림만" not in got["auto"][0]  # 12/30 주인: 낡은 글 지움 (고정댓글은 맨 위 '영상 올린 뒤 할 일' 칸에서)


async def _noop_async() -> None:
    return None


async def test_owner_actions_bundle_retry_done_and_quiet_hours(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    results: list[object] = [0, 1]
    pushes: list[dict] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append({"title": title, "body": body, "url": url, "tag": tag})
            r = results.pop(0)
            return int(r)  # type: ignore[call-overload]

    bot.router = Router()  # type: ignore[assignment]
    t0 = _kst(5, 10, 0)
    batch = [
        {"id": "todo-voices", "platform": "todo", "what": "목소리 선택", "title": "시니어 2편 새 인물 목소리 고르기",
         "action_url": "https://example.test/ep2_voices/index.html", "note": "명희 M-A2 · 두식 D-B2 추천"},
        {"id": "err-thumb", "when": "2031-03-05T09:00:00+09:00", "platform": "youtube_long", "status": "실패",
         "title": "1편 썸네일", "error": "썸네일 403 — 채널 전화 인증 필요"},
        {"id": "claim-1", "when": "2031-03-05T09:30:00+09:00", "platform": "youtube_shorts", "status": "보냄",
         "platform_id": "ZZZ111yyy22", "title": "배경음 확인", "claim_check": "확인 필요"},
        {"id": "tt-1", "when": "2031-03-05T09:40:00+09:00", "platform": "tiktok", "status": "보냄",
         "title": "틱톡 1편", "upload_note": "틱톡 앱 받은편지함에 들어갔어요"},
    ]
    seq = iter([[], batch, batch, batch])

    async def fake_fetch(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", uploadplan.clean(next(seq), tz)

    monkeypatch.setattr(uploadplan, "fetch", fake_fetch)
    monkeypatch.setattr(uploadplan, "tick_yt", lambda b, n: _noop_async())

    # 1) 빈 상태로 기준선 시딩
    await uploadplan.tick(bot, now=t0)
    assert pushes == []

    # 2) 4건 동시 발생 → 1통으로 묶음 · 첫 시도는 기기 0대(실패) → pending 유지
    await uploadplan.tick(bot, now=t0 + 600)
    assert len(pushes) == 1 and pushes[0]["title"] == "🔔 쇼츠 할 일 4건" and len(pushes[0]["body"]) <= 120
    assert len(uploadplan.alerts_state(bot.db)["pending"]) == 4

    # 3) 사용자가 todo-voices 를 먼저 체크 완료 → 재시도 때 3건만 묶여 발송되고 seen 으로 이동!
    uploadplan.set_done(bot.db, "todo-voices", True)
    await uploadplan.tick(bot, now=t0 + 1200)
    assert len(pushes) == 2 and pushes[1]["title"] == "🔔 쇼츠 할 일 3건"
    assert uploadplan.alerts_state(bot.db)["pending"] == {}

    # 4) quiet_hours 설정 시 조용한 시간엔 보관했다가 풀리면 발송
    bot.settings.notify.push_quiet_hours = "00:00-07:00"
    results.append(1)
    q_todo = [{"id": "todo-night", "platform": "todo", "title": "새벽 확인 건", "note": "아침에 확인"}]

    async def fake_night(tz: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", uploadplan.clean(q_todo, tz)

    monkeypatch.setattr(uploadplan, "fetch", fake_night)
    await uploadplan.tick(bot, now=_kst(6, 2, 0))
    assert len(pushes) == 2 and len(uploadplan.alerts_state(bot.db)["pending"]) == 1  # 새벽 2시엔 대기
    await uploadplan.tick(bot, now=_kst(6, 7, 10))
    assert len(pushes) == 3 and "새벽 확인 건" in pushes[2]["body"]
    assert uploadplan.alerts_state(bot.db)["pending"] == {}


async def test_shorts_only_related_video_todo_excluded_from_todo_and_push_keeps_senior(
    bot: DealBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """12/10 D: '관련 동영상 연결' todo-pub 카드는 롱폼 채널(사연 한 숟갈)만 유지, 쇼츠 전용 5채널은 할일·푸시 모두 제외."""
    tz = ZoneInfo(bot.settings.app.timezone)
    t0 = _kst(5, 17, 30)
    pushes: list[dict] = []

    class Router:
        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append({"title": title, "body": body, "url": url, "tag": tag})
            return 1

    bot.router = Router()  # type: ignore[assignment]
    shorts_only_todos = [
        {"id": "todo-pub-auto-cartoon_short-1210-yt", "when": "2031-03-05T17:40:00+09:00", "platform": "todo",
         "channel": "motivation", "source_channel": "cartoon_short",
         "title": "📌 [쓸데없는데 궁금해] 쇼츠 공개 — 1가지", "note": "로그인: heopremium\n① 관련 동영상 연결"},
        {"id": "todo-pub-auto-story_short-1210-yt", "when": "2031-03-05T18:00:00+09:00", "platform": "todo",
         "channel": "opsfile", "source_channel": "story_short",
         "title": "📌 [고마운 이야기] 쇼츠 공개 — 1가지", "note": "로그인: derenshorts\n① 관련 동영상 연결"},
        {"id": "todo-pub-auto-kculture-1210-yt", "when": "2031-03-05T07:30:00+09:00", "platform": "todo",
         "channel": "kculture",
         "title": "📌 [Korea Rules] 쇼츠 공개 — 1가지", "note": "로그인: derenshorts\n① 관련 동영상 연결"},
        {"id": "todo-pub-auto-politics-1210-yt", "when": "2031-03-05T18:30:00+09:00", "platform": "todo",
         "channel": "politics",
         "title": "📌 [바른 정책노트] 쇼츠 공개 — 1가지", "note": "로그인: derenpremiumindia\n① 관련 동영상 연결"},
        {"id": "todo-pub-skill-1210-yt", "when": "2031-03-05T17:00:00+09:00", "platform": "todo",
         "channel": "skill",
         "title": "📌 [이게 왜 되지?] 쇼츠 공개 — 1가지", "note": "로그인: hyeongseokheo7\n① 관련 동영상 연결"},
    ]
    senior_todo = {
        "id": "todo-pub-sen-short1", "when": "2031-03-05T17:05:00+09:00", "platform": "todo",
        "channel": "senior",
        "title": "📌 [사연 한 숟갈] 쇼츠 공개 — 1가지", "note": "로그인: derenshorts\n① 관련 동영상 → 건물 주인편",
    }

    seq = iter([[], shorts_only_todos, [*shorts_only_todos, senior_todo]])

    async def fake_fetch(tz_: ZoneInfo):  # type: ignore[no-untyped-def]
        return "ok", uploadplan.clean(next(seq), tz_)

    monkeypatch.setattr(uploadplan, "fetch", fake_fetch)
    monkeypatch.setattr(uploadplan, "tick_yt", lambda b, n: _noop_async())

    # 1) 시딩
    await uploadplan.tick(bot, now=t0)
    assert pushes == []

    # 2) 쇼츠 전용 5채널 '관련 동영상 연결' 카드만 들어와도 푸시 0건 · 할일 0건!
    await uploadplan.tick(bot, now=t0 + 600)
    assert pushes == [], f"쇼츠 전용 채널 관련 동영상 알림이 발송됨: {pushes}"
    v1 = uploadplan.view(bot, now=t0 + 600)
    assert v1["todo"] == 0 and v1["todo_items"] == []

    # 3) 롱폼 있는 채널(사연 한 숟갈)은 정상적으로 푸시 + 할일 카드 유지!
    await uploadplan.tick(bot, now=t0 + 1200)
    assert len(pushes) == 1 and "사연 한 숟갈" in pushes[0]["body"]
    v2 = uploadplan.view(bot, now=t0 + 1200)
    assert [x["id"] for x in v2["todo_items"]] == ["todo-pub-sen-short1"]


def test_comment_pin_auto_check_four_states_in_todo_and_shorts_tabs(bot: DealBot) -> None:
    """12/11 Deren님 '첫 댓글 고정' 자동 확인 4가지 상태 → 주인 12/28: 할 일 탭·숏폼 탭엔 고정 카드 0, 알림은 공개 24시간 안 한 번만."""
    tz = ZoneInfo(bot.settings.app.timezone)
    now_dt = datetime(2031, 3, 6, 14, 0, tzinfo=tz)
    now = now_dt.timestamp()
    pub_26h = iso(now_dt - timedelta(hours=26))
    pub_4h = iso(now_dt - timedelta(hours=4))

    put(bot, [
        # 1) 고정 완료(comment_pinned=True) → 할 일 0 · 숏폼 탭 0 · 푸시 0
        {"id": "pin-done", "when": pub_26h, "public_at": pub_26h, "platform": "youtube_shorts", "channel": "main",
         "status": "공개", "platform_id": "PinDone0001", "title": "고정 완료된 영상",
         "comment": "댓글", "comment_posted": True, "comment_pinned": True,
         "upload_note": "첫 댓글 달림 · 고정 완료(자동 확인)"},
        # 2) 공개 후 24시간 안 미고정 → 할 일 0 · 숏폼 탭 숨김
        {"id": "pin-within", "when": pub_4h, "public_at": pub_4h, "platform": "youtube_shorts", "channel": "motivation",
         "status": "공개", "platform_id": "PinWith0002", "title": "4시간 전 미고정 영상",
         "comment": "댓글", "comment_posted": True, "comment_pinned": False,
         "upload_note": "첫 댓글 달림"},
        # 3) 공개 후 24시간 경과 미고정 → (12/28) 할 일·알림 모두 0
        {"id": "pin-overdue", "when": pub_26h, "public_at": pub_26h, "platform": "youtube_shorts", "channel": "politics",
         "status": "공개", "platform_id": "PinOver0003", "title": "하루 지난 미고정 영상",
         "comment": "댓글", "comment_posted": True, "comment_pinned": False,
         "upload_note": "첫 댓글 달림"},
        # 4) 확인 실패(comment_pin_check_error) → (12/28) 할 일 0 · 24시간 안이면 공개 직후 알림 한 번
        {"id": "pin-failed", "when": pub_4h, "public_at": pub_4h, "platform": "youtube_shorts", "channel": "kculture",
         "status": "공개", "platform_id": "PinFail0004", "title": "확인 실패 영상",
         "comment": "댓글", "comment_posted": True, "comment_pinned": False,
         "comment_pin_check_error": "ytInitialData 파싱 실패 (화면 구조 변경 의심)",
         "upload_note": "첫 댓글 달림"},
    ])

    v = uploadplan.view(bot, now=now)
    todo_ids = {x["id"] for x in v["todo_items"]}
    sns_owner_ids = {x["id"] for x in v["sns_view"]["owner_cards"]}

    assert todo_ids == set()
    assert sns_owner_ids == set()
    assert v["todo"] == 0
    assert "pin-done" not in todo_ids and "pin-done" not in sns_owner_ids
    assert "pin-within" not in todo_ids and "pin-within" not in sns_owner_ids

    # 고정 완료 항목은 include_notify_only=True(푸시용)에서도 절대 안 뜸!
    push_acts = uploadplan.owner_actions(uploadplan.cache(bot.db)["items"], set(), now, tz, include_notify_only=True)
    push_ids = {a["id"] for a in push_acts}
    assert "pin-done" not in push_ids
    assert "pin-overdue" not in push_ids  # 12/28: 24시간 경과 미고정 매일 알림 없앰
    assert {"pin-within", "pin-failed"} <= push_ids
    assert {a["kind"] for a in push_acts if a["id"].startswith("pin-")} == {"pin_comment"}



