"""할 일 탭 '영상 올린 뒤 할 일' 칸 (주인 12/30 10:28 — '할 일 탭이 말한 거랑 다르게 보인다, 링크 페이지는 좋은데 대시보드 안에서
대시보드 디자인으로 보고 싶다, 한 일은 확인되면 저절로 내려가게' · 쇼츠 총괄 6 부탁).

1) shtodo.py: 고정 주소 하나만 읽음(쿼리로 못 바꿈) · 모양 검증 · 주소는 https 만 · 실패·큰 응답·틀린 JSON 은 {ok: false, hm} · 2분 기억 ·
   썸네일은 목록 영상만·허용 호스트만·그림만 · 로그인 아래
2) routine.js: 칸이 할 일 탭 맨 위(종류 목록 #tdh 첫 자식) · 접지 않음 · 남은 일 수를 '할 일 N개'·숏폼 줄 수에 더함 · 같은 id 의 옛 do-* 카드 숨김 ·
   '오늘 올린 영상' 기본 접힘 · '고정댓글은 할일에 넣지 않아요' 글 없음
3) 진짜 브라우저(Playwright): 아이폰(390)·아이패드(820) 스크린샷 (SHT_SHOT 이 있으면 저장)
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from dash_helpers import blogauto_status, get_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import routine, shtodo, webapp
from test_dash_routine import SLOTS, item, tz_now, with_routine

STATIC = webapp.STATIC_DIR
NODE = shutil.which("node")
TZ = ZoneInfo("Asia/Seoul")


def sample() -> dict:
    return {"at": "2026-12-30T10:40:00+09:00", "items": [
        {"id": "v-aa1", "title": "겨울 패딩 고르는 법 3가지", "channel": "생활꿀팁", "login": "꿀팁 채널 (구글 2번)",
         "thumb": "https://3-35-144-76.sslip.io/o-7b0c7fb732a4/link/t/aa1.jpg",
         "todo": [{"k": "rel", "label": "관련 영상 넣기", "url": "https://studio.youtube.com/video/aa1/edit", "done": True},
                  {"k": "pin", "label": "고정댓글 달기", "url": "https://studio.youtube.com/video/aa1/comments", "done": False}]},
        {"id": "do-bb2", "title": "시니어 건강 체조 2편", "channel": "시니어", "login": "시니어 채널 (구글 1번)",
         "thumb": "https://i.ytimg.com/vi/bb2bb2bb2bb/hqdefault.jpg",
         "todo": [{"k": "rel", "label": "관련 영상 넣기", "url": "https://studio.youtube.com/video/bb2/edit", "done": False},
                  {"k": "pin", "label": "고정댓글 달기", "url": "https://studio.youtube.com/video/bb2/comments", "done": False}]},
        {"id": "v-cc3", "title": "다 끝난 것도 파일에 남아 있으면 초록", "channel": "생활꿀팁", "login": "꿀팁 채널 (구글 2번)", "thumb": "",
         "todo": [{"k": "rel", "label": "관련 영상 넣기", "url": "https://studio.youtube.com/x", "done": True}]},
    ], "ask": [{"id": "q1", "title": "썸네일 글자 둘 중 고르기", "note": "A안 '3가지' · B안 '이것만'", "url": "https://3-35-144-76.sslip.io/o-7b0c7fb732a4/link/q1.html"}]}


@pytest.fixture(autouse=True)
def _reset() -> None:
    shtodo.reset()
    yield
    shtodo.reset()


@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


@pytest.fixture(autouse=True)
def _no_live_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    from dealbot.dashboard import threads_proxy

    def off(*a: object) -> None:
        raise ConnectionError("test")
    monkeypatch.setattr(threads_proxy, "_call", off)


def fake(monkeypatch: pytest.MonkeyPatch, answers: dict[str, object]) -> list[str]:
    calls: list[str] = []

    async def f(url: str, limit: int, accept: str) -> tuple[int, bytes, str]:
        calls.append(url)
        a = answers.get(url, (404, b"", ""))
        if isinstance(a, Exception):
            raise a
        return a  # type: ignore[return-value]
    monkeypatch.setattr(shtodo, "fetch", f)
    return calls


# ---------------------------------------------------------------- 1) shtodo.py
def test_clean_keeps_shape_https_only_and_counts_left() -> None:
    raw = sample()
    raw["items"] += [{"id": "bad id!", "title": "x", "todo": [{"k": "rel", "label": "y", "done": False}]},  # 틀린 id → 버림
                     {"id": "v-dd4", "title": "  여러   칸  ", "thumb": "https://evil.example/t.jpg", "todo": [
                         {"k": "pin", "label": "고정댓글", "url": "http://studio.youtube.com/x", "done": "yes"},  # http · done 이 true 가 아님
                         {"k": "rel", "label": "자바", "url": "javascript:alert(1)", "done": False},
                         {"k": "WEIRD", "url": "https://a.example/\"x", "done": False}, "글자"]},
                     {"id": "v-ee5", "title": "할 일 없음", "todo": []},  # 할 일 없는 영상 → 버림
                     {"id": "v-aa1", "title": "같은 id 두 번", "todo": [{"k": "rel", "done": False}]}]
    raw["ask"] += [{"title": "", "note": ""}, {"id": "<x>", "title": "id 틀려도 글은", "url": "ftp://x"}]
    v, th = shtodo.clean(raw, TZ)
    assert v["ok"] is True and v["at"] == "12/30 10:40"
    assert [x["id"] for x in v["items"]] == ["v-aa1", "do-bb2", "v-cc3", "v-dd4"]
    d4 = v["items"][3]
    assert d4["title"] == "여러 칸" and d4["thumb"] == ""  # 허용 호스트 아닌 썸네일은 안 씀
    assert [t["url"] for t in d4["todo"]] == ["", "", ""] and [t["done"] for t in d4["todo"]] == [False, False, False]
    assert d4["todo"][2] == {"k": "etc", "label": "할 일", "url": "", "done": False}
    assert v["items"][0]["thumb"] == "/dashboard/api/shorts_todo/thumb?id=v-aa1" and set(th) == {"v-aa1", "do-bb2"}
    assert v["left"] == 1 + 2 + 0 + 3
    assert [a["id"] for a in v["ask"]] == ["q1", "ask1"] and v["ask"][1]["url"] == ""
    for bad in (None, [], "x", {"items": "x"}, {"ask": {}}):
        with pytest.raises(ValueError):
            shtodo.clean(bad, TZ)
    assert shtodo.clean({}, TZ)[0] == {"ok": True, "at": "", "items": [], "ask": [], "left": 0, "likes": []}


async def test_view_reads_only_the_fixed_url_and_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    assert shtodo.STATE_URL == "https://3-35-144-76.sslip.io/o-7b0c7fb732a4/link/state.json"
    calls = fake(monkeypatch, {shtodo.STATE_URL: (200, json.dumps(sample()).encode(), "application/json")})
    v = await shtodo.view(TZ, now=1000)
    assert v["ok"] and len(v["items"]) == 3 and v["left"] == 3
    assert (await shtodo.view(TZ, now=1000 + 119)) is v and calls == [shtodo.STATE_URL]  # 2분 기억
    await shtodo.view(TZ, now=1000 + 121)
    assert calls == [shtodo.STATE_URL] * 2


@pytest.mark.parametrize("answer", [(500, b"", ""), (413, b"", ""), (200, b"not json", "text/html"), (200, b"[1,2]", "application/json"),
                                    TimeoutError("slow")])
async def test_view_failure_is_quiet(monkeypatch: pytest.MonkeyPatch, answer: object) -> None:
    calls = fake(monkeypatch, {shtodo.STATE_URL: answer})
    v = await shtodo.view(TZ, now=1798595400)  # 2026-12-30 10:50 KST
    assert v == {"ok": False, "hm": "10:50", "items": [], "ask": [], "left": 0, "likes": []}
    await shtodo.view(TZ, now=1798595400 + 59)
    assert len(calls) == 1  # 실패도 1분 기억
    await shtodo.view(TZ, now=1798595400 + 61)
    assert len(calls) == 2


async def test_get_limits_size_and_does_not_follow_redirects(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    seen: dict[str, object] = {}

    class C:
        def __init__(self, **kw: object) -> None:
            seen.update(kw)

        async def __aenter__(self) -> C:
            return self

        async def __aexit__(self, *a: object) -> None:
            return None

        def stream(self, method: str, url: str, headers: dict) -> object:
            seen["url"] = url

            class R:
                status_code = 200
                headers = {"content-type": "application/json; charset=utf-8"}

                async def __aenter__(self) -> R:
                    return self

                async def __aexit__(self, *a: object) -> None:
                    return None

                async def aiter_bytes(self):  # type: ignore[no-untyped-def]
                    for _ in range(5):
                        yield b"x" * 100_000
            return R()
    monkeypatch.setattr(httpx, "AsyncClient", C)
    assert await shtodo._get(shtodo.STATE_URL, shtodo.MAX_BYTES, "application/json") == (413, b"", "")
    assert seen["follow_redirects"] is False and seen["timeout"] == shtodo.TIMEOUT and seen["url"] == shtodo.STATE_URL


async def test_api_needs_login_ignores_query_and_relays_only_listed_thumbs(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    png = (STATIC / "icon-192.png").read_bytes()
    calls = fake(monkeypatch, {shtodo.STATE_URL: (200, json.dumps(sample()).encode(), "application/json"),
                               "https://3-35-144-76.sslip.io/o-7b0c7fb732a4/link/t/aa1.jpg": (200, png, "image/png"),
                               "https://i.ytimg.com/vi/bb2bb2bb2bb/hqdefault.jpg": (200, b"<html>", "text/html")})
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.7"}
    assert (await bot.web.dispatch("GET", "/dashboard/api/shorts_todo", anon))[0] == 401
    assert (await bot.web.dispatch("GET", "/dashboard/api/shorts_todo/thumb?id=v-aa1", anon))[0] == 401
    assert calls == []
    h = session_headers(bot)
    st, v, hd = await get_json(bot, "/dashboard/api/shorts_todo?url=https%3A%2F%2Fevil.example%2Fx.json", h)
    assert st == 200 and v["ok"] and v["left"] == 3 and hd.get("Cache-Control") == "no-store"
    assert calls == [shtodo.STATE_URL]  # 쿼리의 주소는 안 씀
    res = await bot.web.dispatch("GET", "/dashboard/api/shorts_todo/thumb?id=v-aa1", h)
    assert res[0] == 200 and res[1] == png and res[2] == "image/png"
    await bot.web.dispatch("GET", "/dashboard/api/shorts_todo/thumb?id=v-aa1", h)
    assert calls.count("https://3-35-144-76.sslip.io/o-7b0c7fb732a4/link/t/aa1.jpg") == 1  # 기억
    assert (await bot.web.dispatch("GET", "/dashboard/api/shorts_todo/thumb?id=do-bb2", h))[0] == 404  # 그림이 아님
    assert (await bot.web.dispatch("GET", "/dashboard/api/shorts_todo/thumb?id=v-cc3", h))[0] == 404  # 썸네일 없음
    assert (await bot.web.dispatch("GET", "/dashboard/api/shorts_todo/thumb?id=https://evil.example/a.jpg", h))[0] == 404
    assert not [c for c in calls if "evil" in c]


# ---------------------------------------------------------------- 2) routine.js · todohub.js
def test_routine_js_box_on_top_not_folded_and_counted() -> None:
    js = (STATIC / "routine.js").read_text(encoding="utf-8")
    th = (STATIC / "todohub.js").read_text(encoding="utf-8")
    assert "https://" not in js and "innerHTML" not in js and "/dashboard/api/shorts_todo'" in js
    assert "영상 올린 뒤 할 일" in js and "'보고 답할 것'" in js and "목록을 못 읽었어요 (" in js and "'할 일 없음 ✓'" in js
    assert "고정댓글은 할일에 넣지 않아요" not in js  # 낡은 글 (④)
    assert "let pubO = false;" in js and "오늘 올린 영상 (24시간)" in js  # '오늘 올린 영상' 기본 접힘
    assert "+ yl + sl," in js and "const sl = k === 'shorts' ? sleft() : 0" in js  # 숏폼 줄 남은 일 수에 더함
    assert "!x.lb && !s.has(x.id)" in js  # 같은 id 옛 do-* 카드 숨김
    assert "function hdr()" in js and "new MutationObserver(hdr).observe(t," in js and "pat('bdg'" in js  # 맨 위 '할 일 N개'
    assert "Object.assign(W.SBRoutine, {sht, sleft});" in js
    assert "rel: 'noopener noreferrer'" in js and "target: '_blank'" in js
    # 종류 목록 맨 위 (알림 줄·종류 줄보다 앞) · 숏폼 화면에서도 맨 위 · 접는 단추 없음
    # 01/01: 종류 목록에서는 '오늘 온 알림'(nx) 칸만 이 칸 위 (test_notices_today_0101)
    assert "box.replaceChildren(...(nx ? [nx] : []), ...(sx ? [sx] : []), ...notes(p)" in th and "sg, ...(sx ? [sx] : []), ...notes(p)" in th
    assert "(p === 'hub' || p === 'shorts') && R && R.sht ? R.sht() : null" in th
    i = js.index("function sht()")
    assert "aria-expanded" not in js[i:js.index("function hdr()")]
    if NODE:
        for f in ("routine.js", "todohub.js"):
            assert subprocess.run([NODE, "--check", str(STATIC / f)], capture_output=True).returncode == 0


# ---------------------------------------------------------------- 3) 진짜 브라우저
BROWSER = r"""
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [html, boot, rt, sh, up, dir, shots] = process.argv.slice(1);
  const b = await chromium.launch();
  const out = {}, errors = [];
  async function open(width, height, hash, shBody) {
    const ctx = await b.newContext({viewport: {width, height}, deviceScaleFactor: 1, serviceWorkers: 'block', hasTouch: width < 600});
    const p = await ctx.newPage();
    p.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    p.on('pageerror', e => errors.push(String(e)));
    await p.route('http://dash.test/**', r => {
      const u = new URL(r.request().url()), j = d => r.fulfill({contentType: 'application/json', body: d});
      if (u.pathname === '/dashboard/') return r.fulfill({contentType: 'text/html', body: html});
      if (u.pathname.startsWith('/dashboard/static/')) {
        const f = path.join(dir, path.basename(u.pathname));
        return fs.existsSync(f) ? r.fulfill({contentType: f.endsWith('.css') ? 'text/css' : f.endsWith('.js') ? 'text/javascript' : 'image/png', body: fs.readFileSync(f)})
          : r.fulfill({status: 404, body: ''});
      }
      if (u.pathname === '/dashboard/api/routine') return j(rt);
      if (u.pathname === '/dashboard/api/uploads') return j(up);
      if (u.pathname === '/dashboard/api/shorts_todo') return shBody === null ? r.fulfill({status: 502, body: ''}) : j(shBody);
      if (u.pathname === '/dashboard/api/shorts_todo/thumb') return r.fulfill({contentType: 'image/png', body: fs.readFileSync(path.join(dir, 'icon-192.png'))});
      if (u.pathname === '/dashboard/api/state') return j(boot);
      return j('{}');
    });
    await p.goto('http://dash.test/dashboard/' + hash);
    await p.waitForFunction(() => document.querySelector('#tdh') && window.SBRoutine && window.SBRoutine.cnt.shorts);
    await p.waitForTimeout(600);
    return p;
  }
  const vis = p => p.$$eval('#main > *', es => es.filter(e => getComputedStyle(e).display !== 'none' && e.getClientRects().length)
    .map(e => e.id || (e.hasAttribute('data-k') ? 'k:' + e.getAttribute('data-k') : e.className)));
  const top = p => p.evaluate(() => { const t = document.getElementById('tdh'), s = document.getElementById('sht');
    return {first: t && t.firstElementChild && t.firstElementChild.id, inTdh: !!(s && t.contains(s)), y: s ? Math.round(s.getBoundingClientRect().top) : -1,
      h2: s ? s.querySelector('h2').textContent : '', vids: s ? [...s.querySelectorAll('[data-id^="sv:"]')].map(e => e.getAttribute('data-id')) : [],
      ok: s ? [...s.querySelectorAll('.sc.ok')].map(e => e.textContent) : [], btn: s ? [...s.querySelectorAll('a.sm')].map(e => [e.textContent, e.target, e.rel, e.href]) : [],
      ask: s ? [...s.querySelectorAll('[data-id^="ask:"]')].map(e => e.innerText.replace(/\s+/g, ' ').trim()) : [],
      imgs: s ? [...s.querySelectorAll('img')].map(e => e.naturalWidth > 0) : [], text: s ? s.innerText : '',
      ttl: document.getElementById('ttl').textContent, base: document.getElementById('ttl').getAttribute('data-sb'),
      bdg: [document.getElementById('bdg').textContent, document.getElementById('bdg').getAttribute('data-sb'), document.getElementById('bdg').hidden],
      row: (document.querySelector('#tdh .row2[data-cat=shorts]') || {innerText: ''}).innerText.replace(/\s+/g, ' ').trim()}; });
  for (const [name, w, h] of [['iphone', 390, 844], ['ipad', 820, 1180]]) {
    const p = await open(w, h, '#/todo', sh);
    out[name] = await top(p); out[name + 'Vis'] = await vis(p);
    out[name + 'Wide'] = await p.evaluate(() => document.documentElement.scrollWidth);
    if (shots) await p.screenshot({path: shots + '-' + name + '-hub.png'});
    if (shots) await p.screenshot({path: shots + '-' + name + '-hub-full.png', fullPage: true});
    await p.context().close();
  }
  let p = await open(390, 844, '#/todo/shorts', sh);
  out.shorts = await top(p); out.shortsVis = await vis(p);
  out.oldCards = await p.$$eval('[data-k=shorts] [data-id^="up:"]', es => es.map(e => e.getAttribute('data-id')));
  out.pubFold = await p.$$eval('[data-k=shorts] button.sl', es => es.map(e => [e.innerText.replace(/\s+/g, ' ').trim(), e.getAttribute('aria-expanded')]));
  out.pubRows = await p.$$eval('[data-k=shorts] [data-id^="pub:"]', es => es.length);
  out.stale = await p.evaluate(() => document.body.innerText.includes('고정댓글은 할일에'));
  if (shots) await p.screenshot({path: shots + '-iphone-shorts.png', fullPage: true});
  await p.click('[data-k=shorts] button.sl'); await p.waitForTimeout(400);
  out.pubOpen = await p.$$eval('[data-k=shorts] [data-id^="pub:"]', es => es.length);
  await p.context().close();
  p = await open(390, 844, '#/todo', null);
  out.fail = await top(p);
  if (shots) await p.screenshot({path: shots + '-iphone-fail.png'});
  await p.context().close();
  p = await open(390, 844, '#/todo', JSON.stringify({ok: true, at: '', items: [], ask: [], left: 0}));
  out.empty = await top(p);
  await p.context().close();
  out.errors = errors;
  console.log(JSON.stringify(out));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""


async def test_real_browser_box_on_top_iphone_ipad(bot: DealBot, settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dealbot.dashboard import logins
    from test_dash_kkumi import _playwright_env

    monkeypatch.setattr(logins, "mall_todo", lambda *a, **k: [])
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    day = tz_now(bot).date().isoformat()
    with_routine(tmp_path, {"day": day, "slots": SLOTS, "items": [
        item("pub:issue:1", "s1", group="발행", blog="issue", title="데런픽 글 발행", min=5)]})
    blogauto_status(settings)
    h = session_headers(bot)
    html = (await bot.web.dispatch("GET", "/dashboard/", h))[1]
    boot = html.split('<script type="application/json" id="boot">', 1)[1].split("</script>", 1)[0]
    rt = routine.view(bot)
    sh, _ = shtodo.clean(sample(), TZ)
    card = {"platform": "youtube_shorts", "plat": "유튜브 쇼츠", "what": "고정댓글", "actions": [{"kind": "pin", "badge": "📌 고정댓글", "hint": "", "url": ""}],
            "done": False, "lb": False, "tags": [], "desc": ""}
    up = {"ok": True, "state": "ok", "todo_items": [dict(card, id="do-bb2", title="옛 카드 (같은 id — 숨김)"), dict(card, id="do-zz9", title="옛 카드 (다른 id — 그대로)")],
          "auto_summary": {"line": "오늘 공개 3"}, "inbox_url": "",
          "published_24h": [{"id": f"p{i}", "title": f"올린 영상 {i}", "hm": "09:0" + str(i), "ch": "생활꿀팁", "plat": "유튜브", "form": "숏폼", "url": ""} for i in range(8)]}
    shots = os.environ.get("SHT_SHOT", "")
    out = subprocess.run([NODE or "node", "-e", BROWSER, html, boot, json.dumps(rt, ensure_ascii=False), json.dumps(sh, ensure_ascii=False),
                          json.dumps(up, ensure_ascii=False), str(STATIC), shots], capture_output=True, text=True, timeout=180, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert [e for e in got["errors"] if "status of 502" not in e] == [], got["errors"]  # 502 = 일부러 낸 '목록 못 읽음'
    for name in ("iphone", "ipad"):
        g = got[name]
        # 할 일 탭 맨 위 (종류 목록 #tdh 의 첫 자식 · 화면 위쪽) · 접는 단추 없이 영상·단추가 바로 보임
        assert g["first"] == "sht" and g["inTdh"] and 0 <= g["y"] < 200 and got[name + "Vis"] == ["tdh"], g
        assert g["h2"] == "영상 올린 뒤 할 일 3개" and g["vids"] == ["sv:v-aa1", "sv:do-bb2", "sv:v-cc3"]
        assert g["ok"] == ["✓ 관련 영상 넣기", "✓ 관련 영상 넣기"]  # done → 초록 ✓
        assert [b[0] for b in g["btn"]] == ["고정댓글 달기 ↗", "관련 영상 넣기 ↗", "고정댓글 달기 ↗", "열기 ↗"]
        assert all(b[1] == "_blank" and b[2] == "noopener noreferrer" and b[3].startswith("https://") for b in g["btn"])
        assert g["ask"] == ["? 썸네일 글자 둘 중 고르기 A안 '3가지' · B안 '이것만' 열기 ↗"]
        assert g["imgs"] == [True, True] and "🔑 꿀팁 채널 (구글 2번)" in g["text"] and "12/30 10:40" in g["text"]
        # 맨 위 '할 일 N개' = app.js 수 + 남은 3 · 숏폼 줄도 (옛 do-zz9 카드 1 + 3)
        m = re.fullmatch(r"할 일(?: (\d+)개)?", g["base"] or "")
        assert m, g["base"]
        base = int(m.group(1) or 0)
        assert g["ttl"] == f"할 일 {base + 3}개", g
        assert g["bdg"] == [str(base + 3), str(base), False], g  # 아래 할 일 탭 숫자도
        assert "남은 일 5" in g["row"], g["row"]  # 옛 카드 do-zz9 1 + 룩북 '확인할 것' 1 + 새 칸 3 (do-bb2 옛 카드는 안 셈)
        for bad in ("[object", "undefined", "NaN", "null"):
            assert bad not in g["text"], bad
    assert got["iphoneWide"] <= 390 and got["ipadWide"] <= 820
    s = got["shorts"]
    assert s["first"] != "sht" and s["inTdh"] and s["vids"] == ["sv:v-aa1", "sv:do-bb2", "sv:v-cc3"] and got["shortsVis"] == ["tdh", "k:shorts"]
    assert got["oldCards"] == ["up:do-zz9"]  # 같은 id(do-bb2)는 새 칸만
    assert got["pubFold"] == [["▸ 오늘 올린 영상 (24시간) 8개", "false"]] and got["pubRows"] == 0 and got["pubOpen"] == 8
    assert got["stale"] is False
    assert got["fail"]["first"] == "sht" and "목록을 못 읽었어요 (" in got["fail"]["text"] and got["fail"]["vids"] == []
    assert got["fail"]["h2"] == "영상 올린 뒤 할 일"
    assert got["empty"]["first"] == "sht" and "할 일 없음 ✓" in got["empty"]["text"]


# ---------------------------------------------------------------- 4) 좋아요 누를 댓글 (쇼츠 총괄 6 12/30 — likes)
# 주인이 유튜브에서 직접 좋아요를 누를 댓글 (API 로 못 누름). 모양 검증(틀린 줄만 버림·https 만·50개) · '눌렀어요'는 대시보드 kv
# (POST …/like_done · 같은 사이트 + X-Dash-Token · 최근 500개 · 목록에서 빠진 id 는 30일 뒤 정리) · 할 일 수에 안 셈 · 기본 접힘 · 0개면 칸 없음
def likes_sample() -> list:
    return [{"id": "c-111", "title": "패딩 영상 첫 댓글 '정보 감사해요'", "channel": "생활꿀팁", "url": "https://www.youtube.com/watch?v=aa1&lc=c111"},
            {"id": "c-222", "title": "체조 2편 댓글 '매일 따라해요'", "channel": "시니어", "url": "https://www.youtube.com/watch?v=bb2&lc=c222"}]


def test_clean_likes_shape_https_only_and_cap() -> None:
    raw = sample()
    raw["likes"] = likes_sample() + [
        {"id": "bad id!", "title": "x", "url": "https://www.youtube.com/a"},  # id 모양 틀림 → 그 줄만 버림
        {"id": "c-111", "title": "같은 id", "url": "https://www.youtube.com/b"},
        {"id": "c-333", "title": "http", "url": "http://www.youtube.com/c"},  # https 아님 → 그 줄 버림
        {"id": "c-444", "title": "자바", "url": "javascript:alert(1)"},
        {"id": "c-555", "title": "주소 없음"}, "글자", None,
        {"id": "c-666", "title": "  여러   칸 ", "channel": 3, "url": "https://www.youtube.com/watch?v=x\"y"},  # 따옴표 → 버림
        {"id": "c-777", "title": "  여러   칸 ", "channel": 3, "url": " https://www.youtube.com/watch?v=ok "}]
    v, _ = shtodo.clean(raw, TZ)
    assert [x["id"] for x in v["likes"]] == ["c-111", "c-222", "c-777"]
    assert v["likes"][2] == {"id": "c-777", "title": "여러 칸", "channel": "", "url": "https://www.youtube.com/watch?v=ok"}
    assert v["left"] == 3  # 할 일 수에 안 셈
    raw["likes"] = [{"id": f"c-{i}", "title": f"댓글 {i}", "url": f"https://www.youtube.com/watch?v={i}"} for i in range(80)]
    assert len(shtodo.clean(raw, TZ)[0]["likes"]) == shtodo.LIKES_MAX == 50
    for bad in ("x", {"id": "c-1"}, 3, None):  # 목록이 아니면 없음 (나머지 목록은 그대로)
        raw["likes"] = bad
        v, _ = shtodo.clean(raw, TZ)
        assert v["likes"] == [] and len(v["items"]) == 3


def test_like_store_cap_prune_and_filter(bot: DealBot) -> None:
    db = bot.db
    v, _ = shtodo.clean(dict(sample(), likes=likes_sample()), TZ)
    assert [x["id"] for x in shtodo.with_likes(db, v, now=1000)["likes"]] == ["c-111", "c-222"]
    assert db.kv_get(shtodo.KV_LIKES) is None  # 저장할 것 없으면 안 씀
    for bad in ("bad id!", "", None, 3, "x" * 81, ["c-111"]):
        assert shtodo.like_done(db, bad, now=1000) is False
    assert db.kv_get(shtodo.KV_LIKES) is None
    assert shtodo.like_done(db, "c-111", now=1000) is True
    got = shtodo.with_likes(db, v, now=1001)
    assert [x["id"] for x in got["likes"]] == ["c-222"] and [x["id"] for x in v["likes"]] == ["c-111", "c-222"]  # 기억한 v 는 그대로
    assert got["left"] == v["left"] == 3
    # 목록에서 빠진 id: 30일 넘으면 정리 · 목록에 있으면 본 시각을 새로 (1시간마다)
    shtodo.like_done(db, "c-gone", now=1000)
    day = 86400
    shtodo.with_likes(db, v, now=1000 + 20 * day)
    st = json.loads(db.kv_get(shtodo.KV_LIKES))
    assert st["c-111"] == [1000, 1000 + 20 * day] and st["c-gone"] == [1000, 1000]
    shtodo.with_likes(db, v, now=1000 + 31 * day)
    st = json.loads(db.kv_get(shtodo.KV_LIKES))
    assert set(st) == {"c-111"}  # c-111 은 목록에 있어 남음
    # 목록을 못 읽었을 때는 정리하지 않음
    shtodo.like_done(db, "c-gone2", now=1000)
    shtodo.with_likes(db, {"ok": False, "hm": "10:50", "items": [], "ask": [], "left": 0, "likes": []}, now=1000 + 90 * day)
    assert "c-gone2" in json.loads(db.kv_get(shtodo.KV_LIKES))
    # 최근 500개만 (먼저 누른 것부터 버림)
    for i in range(520):
        shtodo.like_done(db, f"n-{i}", now=2000 + i)
    st = json.loads(db.kv_get(shtodo.KV_LIKES))
    assert len(st) == shtodo.LIKE_KEEP == 500 and "n-519" in st and "n-19" not in st and "c-111" not in st
    db.kv_set(shtodo.KV_LIKES, "{깨짐")
    assert shtodo.like_done(db, "c-1", now=3000) and set(json.loads(db.kv_get(shtodo.KV_LIKES))) == {"c-1"}


async def test_like_done_api_auth_and_get_hides(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    from dash_helpers import post_json

    fake(monkeypatch, {shtodo.STATE_URL: (200, json.dumps(dict(sample(), likes=likes_sample())).encode(), "application/json")})
    path = "/dashboard/api/shorts_todo/like_done"
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.7", "content-type": "application/json"}
    assert (await post_json(bot, path, {"id": "c-111"}, anon))[0] == 401
    assert (await post_json(bot, path, {"id": "c-111"}, session_headers(bot, csrf=False)))[0] == 403  # X-Dash-Token 없음
    assert (await post_json(bot, path, {"id": "c-111"}, session_headers(bot, **{"x-dash-token": "nope"})))[0] == 403
    assert (await post_json(bot, path, {"id": "c-111"}, session_headers(bot, **{"sec-fetch-site": "cross-site"})))[0] == 403
    assert (await post_json(bot, path, {"id": "c-111"}, session_headers(bot, origin="https://evil.example")))[0] == 403
    h = session_headers(bot)
    st, d, _ = await post_json(bot, path, {"id": "bad id!"}, h)
    assert st == 400 and d["code"] == "bad_args"
    assert bot.db.kv_get(shtodo.KV_LIKES) is None
    st, v, _ = await get_json(bot, "/dashboard/api/shorts_todo", h)
    assert [x["id"] for x in v["likes"]] == ["c-111", "c-222"] and v["left"] == 3
    st, d, hd = await post_json(bot, path, {"id": "c-111"}, h)
    assert st == 200 and d == {"status": "ok"} and hd.get("Cache-Control") == "no-store"
    st, v, _ = await get_json(bot, "/dashboard/api/shorts_todo", h)
    assert [x["id"] for x in v["likes"]] == ["c-222"] and v["left"] == 3  # 할 일 수는 그대로
    raw = json.dumps({"id": "c-222", "pad": "x" * 600}).encode()  # 몸 512 B 상한
    res = await bot.web.dispatch("POST", path, dict(h, **{"content-length": str(len(raw))}), raw)
    assert res[0] == 413


def test_routine_js_likes_folded_not_counted() -> None:
    js = (STATIC / "routine.js").read_text(encoding="utf-8")
    i, j = js.index("function slikes()"), js.index("function sht()")
    assert "let lkO = false;" in js and "좋아요 누를 댓글 ${ls.length}개" in js and "'/dashboard/api/shorts_todo/like_done'" in js
    assert "return ls.length ? [" in js[i:j] and ": [];" in js[i:j] and "...slikes()" in js  # 0개면 칸 없음
    assert "target: '_blank'" in js[i:j] or "ext(x.url, '열기 ↗'" in js[i:j]
    assert "slk" not in js[js.index("const sleft"):js.index("const sids")]  # 할 일 수(sleft)에 안 셈
    assert "lk" not in js[js.index("function hdr()"):js.index("function draw()")]


LIKES_BROWSER = r"""
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [html, boot, rt, sh, up, dir, shot] = process.argv.slice(1);
  const b = await chromium.launch();
  const out = {posts: [], errors: []};
  async function open(shBody, failPost) {
    const ctx = await b.newContext({viewport: {width: 390, height: 844}, deviceScaleFactor: 1, serviceWorkers: 'block', hasTouch: true});
    const p = await ctx.newPage();
    p.on('console', m => { if (m.type() === 'error') out.errors.push(m.text()); });
    p.on('pageerror', e => out.errors.push(String(e)));
    await p.route('http://dash.test/**', r => {
      const q = r.request(), u = new URL(q.url()), j = d => r.fulfill({contentType: 'application/json', body: d});
      if (u.pathname === '/dashboard/') return r.fulfill({contentType: 'text/html', body: html});
      if (u.pathname.startsWith('/dashboard/static/')) {
        const f = path.join(dir, path.basename(u.pathname));
        return fs.existsSync(f) ? r.fulfill({contentType: f.endsWith('.css') ? 'text/css' : f.endsWith('.js') ? 'text/javascript' : 'image/png', body: fs.readFileSync(f)})
          : r.fulfill({status: 404, body: ''});
      }
      if (u.pathname === '/dashboard/api/shorts_todo/like_done') {
        out.posts.push({m: q.method(), body: q.postData(), tok: q.headers()['x-dash-token'] || '', ct: q.headers()['content-type'] || ''});
        return failPost ? r.fulfill({status: 500, contentType: 'application/json', body: '{"status":"error","code":"failed"}'}) : j('{"status":"ok"}');
      }
      if (u.pathname === '/dashboard/api/routine') return j(rt);
      if (u.pathname === '/dashboard/api/uploads') return j(up);
      if (u.pathname === '/dashboard/api/shorts_todo') return j(shBody);
      if (u.pathname === '/dashboard/api/shorts_todo/thumb') return r.fulfill({contentType: 'image/png', body: fs.readFileSync(path.join(dir, 'icon-192.png'))});
      if (u.pathname === '/dashboard/api/state') return j(boot);
      return j('{}');
    });
    await p.goto('http://dash.test/dashboard/#/todo');
    await p.waitForFunction(() => document.querySelector('#tdh') && window.SBRoutine && window.SBRoutine.cnt.shorts);
    await p.waitForTimeout(600);
    return p;
  }
  const look = p => p.evaluate(() => { const s = document.getElementById('sht'), l = document.getElementById('shl'), t = document.getElementById('bdg');
    const tg = l && l.querySelector('button.sl');
    return {has: !!l, inSht: !!(l && s && s.contains(l)), toggle: tg ? [tg.innerText.replace(/\s+/g, ' ').trim(), tg.getAttribute('aria-expanded')] : null,
      rows: l ? [...l.querySelectorAll('[data-id^="lk:"]')].map(e => e.getAttribute('data-id')) : [],
      links: l ? [...l.querySelectorAll('a.sm')].map(e => [e.textContent, e.target, e.rel, e.href]) : [],
      checks: l ? [...l.querySelectorAll('button[role=checkbox]')].map(e => e.textContent) : [],
      text: l ? l.innerText : '', h2: s ? s.querySelector('h2').textContent : '',
      ttl: document.getElementById('ttl').textContent, base: document.getElementById('ttl').getAttribute('data-sb'),
      bdg: [t.textContent, t.getAttribute('data-sb')], wide: document.documentElement.scrollWidth}; });
  let p = await open(sh, false);
  out.closed = await look(p);
  await p.click('#shl button.sl'); await p.waitForTimeout(200);
  out.opened = await look(p);
  if (shot) await p.screenshot({path: shot});
  await p.click('[data-id="lk:c-111"] button[role=checkbox]'); await p.waitForTimeout(400);
  out.one = await look(p);
  await p.click('[data-id="lk:c-222"] button[role=checkbox]'); await p.waitForTimeout(400);
  out.none = await look(p);
  await p.context().close();
  p = await open(sh, true);  // 저장 실패 → 그 줄이 되돌아옴
  await p.click('#shl button.sl'); await p.waitForTimeout(200);
  await p.click('[data-id="lk:c-111"] button[role=checkbox]'); await p.waitForTimeout(600);
  out.failed = await look(p);
  await p.context().close();
  p = await open(JSON.stringify(Object.assign(JSON.parse(sh), {likes: []})), false);
  out.zero = await look(p);
  await p.context().close();
  console.log(JSON.stringify(out));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""


async def test_real_browser_likes_fold_check_hides(bot: DealBot, settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dealbot.dashboard import logins
    from test_dash_kkumi import _playwright_env

    monkeypatch.setattr(logins, "mall_todo", lambda *a, **k: [])
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    day = tz_now(bot).date().isoformat()
    with_routine(tmp_path, {"day": day, "slots": SLOTS, "items": [
        item("pub:issue:1", "s1", group="발행", blog="issue", title="데런픽 글 발행", min=5)]})
    blogauto_status(settings)
    h = session_headers(bot)
    html = (await bot.web.dispatch("GET", "/dashboard/", h))[1]
    boot = html.split('<script type="application/json" id="boot">', 1)[1].split("</script>", 1)[0]
    csrf = json.loads(boot)["me"]["csrf"]
    rt = routine.view(bot)
    sh, _ = shtodo.clean(dict(sample(), likes=likes_sample()), TZ)
    up = {"ok": True, "state": "ok", "todo_items": [], "auto_summary": {"line": "오늘 공개 3"}, "inbox_url": "", "published_24h": []}
    shot = os.environ.get("SHT_LIKES_SHOT", "")
    out = subprocess.run([NODE or "node", "-e", LIKES_BROWSER, html, boot, json.dumps(rt, ensure_ascii=False), json.dumps(sh, ensure_ascii=False),
                          json.dumps(up, ensure_ascii=False), str(STATIC), shot], capture_output=True, text=True, timeout=180, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert [e for e in got["errors"] if "status of 500" not in e] == [], got["errors"]  # 500 = 일부러 낸 저장 실패
    c = got["closed"]
    # 기본 접힘 · '영상 올린 뒤 할 일' 칸 안(아래) · 할 일 수(제목 '3개'·맨 위 '할 일 N개'·탭 숫자)에 안 더함
    assert c["has"] and c["inSht"] and c["toggle"] == ["▸ 좋아요 누를 댓글 2개 유튜브에서 직접", "false"] and c["rows"] == [], c
    assert c["h2"] == "영상 올린 뒤 할 일 3개"
    m = re.fullmatch(r"할 일(?: (\d+)개)?", c["base"] or "")
    assert m, c["base"]
    base = int(m.group(1) or 0)
    assert c["ttl"] == f"할 일 {base + 3}개" and c["bdg"] == [str(base + 3), str(base)], c
    o = got["opened"]
    assert o["toggle"] == ["▾ 좋아요 누를 댓글 2개 접기", "true"] and o["rows"] == ["lk:c-111", "lk:c-222"]
    assert [x[0] for x in o["links"]] == ["열기 ↗", "열기 ↗"] and all(x[1] == "_blank" and x[2] == "noopener noreferrer" for x in o["links"])
    assert [x[3] for x in o["links"]] == [x["url"] for x in likes_sample()]
    assert o["checks"] == ["☐ 눌렀어요", "☐ 눌렀어요"] and "생활꿀팁" in o["text"] and "정보 감사해요" in o["text"]
    assert o["wide"] <= 390
    for bad in ("[object", "undefined", "NaN", "null"):
        assert bad not in o["text"], bad
    # '눌렀어요' → 그 줄 사라지고 N 줄어듦 · 할 일 수 그대로 · 마지막까지 누르면 칸 없음
    one = got["one"]
    assert one["rows"] == ["lk:c-222"] and one["toggle"][0] == "▾ 좋아요 누를 댓글 1개 접기" and one["ttl"] == f"할 일 {base + 3}개"
    assert got["none"]["has"] is False and got["none"]["h2"] == "영상 올린 뒤 할 일 3개" and got["none"]["ttl"] == f"할 일 {base + 3}개"
    posts = got["posts"]
    assert [json.loads(x["body"]) for x in posts[:2]] == [{"id": "c-111"}, {"id": "c-222"}]
    assert all(x["m"] == "POST" and x["tok"] == csrf and x["ct"] == "application/json" for x in posts)
    assert got["failed"]["rows"] == ["lk:c-111", "lk:c-222"] and len(posts) == 3  # 저장 실패 → 되돌아옴
    assert got["zero"]["has"] is False and got["zero"]["h2"] == "영상 올린 뒤 할 일 3개"
