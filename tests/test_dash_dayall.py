"""'하루치 한 번에' 하나로 (주인 12/28 — "하루치 한번에 글쓰기랑, 블로그 이웃 추가, 통계보내기 모두 한번에 · 책갈피를 합쳐달라" ·
주인 12/28 "만들 때 최대한 검수 모의 환경에서 최대한 돌려서 오류 없이").

1) 만들기 (dayall.py): 하루치 진행기(autopub.view 가 고르는 판)와 이웃 한 번에(one.view) 코드를 한 글자도 바꾸지 않고 껍데기 안에 · 열쇠 넷 · eval·new Function 없음 ·
   node 로 읽힘 · 길이 한도 · 끈 판(v19)이면 v19 를 실음 · 옛 두 책갈피는 그대로 · 연결 탭 맨 위 · GET /dashboard/api/dayall (로그인 아래 · auto_pub 끄면 403).
2) 누른 화면 고르기 (가짜 화면 · 네 엔진): PC 블로그 홈·네이버 첫 화면·로그인 화면·다른 사이트 → 세 갈래 링크만 (스스로 옮기지 않음 · 대시보드 요청 0 · 두 번 눌러도 하나) ·
   글쓰기 주소인데 에디터가 늦게 뜸 → 기다렸다 하루치 · 남의 블로그 글쓰기 → 아무것도 안 함.
3) 하루치 발행 (진짜 SE ONE 1.81.0·2.21.0 — TAPFREE_SE181_CACHE·TAPFREE_SE1_CACHE 가 있을 때만 · 네 엔진): Blog-Auto 19b3bb49 (paste.VERSION 24) 네 블로그 묶음 ·
   12/27 드라마(「함께 보면」 카드)·데런픽 · 누름 0 · 두 벌 0 · 끝 줄 아래 '① 통계 보내기 · ② 이웃 추가' (새 탭 · blogId) · 대시보드 못 닿음 · 느린 대시보드 · 도는 중 다시 누름.
4) 통계 보내기·이웃 추가 (test_dash_one 의 가짜 통계 앱·가짜 m.blog · 네 엔진): 같은 책갈피로 예전 '한 번에'와 같은 결과 · 로그인 안 된 m.blog.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote

import pytest
import test_dash_one as t1
from dash_helpers import get_json, session_headers
from test_dash_kkumi import NODE, _playwright_env
from test_dash_nbvisit import visit_row
from test_dash_seoi import nb_row
from test_dash_seoi_auto import POST_NO, _no_live_threads, bot  # noqa: F401
from test_dash_statscap import FakeDb

from dealbot.app import DealBot
from dealbot.dashboard import autopub, dayall, kkumi, one, seoi, statscap

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")
FIX = Path(__file__).parent / "fixtures"
DASH = "https://dash.example"
ENG = ("chromium", "ipad-webkit", "iphone-webkit", "galaxy-chrome")
ENGINES = {"chromium": {}, "ipad-webkit": {"engine": "webkit", "device": "iPad Pro 11"}, "iphone-webkit": {"engine": "webkit", "device": "iPhone 14"},
           "galaxy-chrome": {"device": "Galaxy S9+"}}
FEED = "https://m.blog.naver.com/FeedList.naver"
SAPP = "https://blog.stat.naver.com/m/blog/user/referer/total"


def plain(url: str) -> str:
    return unquote(url[len("javascript:"):])


def built(db: Any, base: str = DASH) -> str:
    return plain(dayall.view(db, base)["code"])


def _env(engine: str) -> dict[str, str]:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    if ENGINES[engine].get("engine") == "webkit" and subprocess.run(
            [NODE, "-e", "require('playwright').webkit.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"], env=env, capture_output=True, timeout=60).returncode:
        pytest.skip("웹킷 없음")
    return env


# ---------------------------------------------------------------- 1) 만들기
def test_dayall_holds_both_bookmarklets_verbatim_with_their_own_keys() -> None:
    db = FakeDb()
    v = dayall.view(db, DASH)
    assert v["code"].startswith("javascript:") and v["len"] == len(v["code"]) <= dayall.LEN_MAX and v["steps"] == list(dayall.STEPS)
    assert v["version"] == autopub.version() == 25 and v["note"].startswith("지금 판 v25")
    js = plain(v["code"])
    ap, on = plain(autopub.view(db, DASH)["code"]), plain(one.view(db, DASH)["code"])
    assert js.count(ap) == 1 and js.count(on) == 1  # 두 책갈피 코드 그대로 (한 글자도 다시 쓰지 않음)
    assert f"'{DASH}{autopub.PATH}'" in ap and autopub.key(db) in js and seoi.key(db) in js and statscap.key(db) in js
    assert "@@" not in js and "#" not in v["code"] and "\n" not in v["code"] and "/*" not in js
    assert unquote(kkumi.encode(js)) == js
    shell = js.replace(ap, "").replace(on, "")
    assert not re.search(r"\beval\b|new Function|Function\(|createElement\('script'\)|import\(", shell)  # 껍데기는 코드를 받아 돌리지 않음
    assert "fetch(" not in shell and "XMLHttpRequest" not in shell and "location.href=" not in shell.replace(" ", "")  # 껍데기는 요청·스스로 옮기기 없음 (링크는 누를 때만)
    # 통계 화면 조건은 one.js 줄 그대로
    assert dayall._statq() in js and "L.hostname==='admin.blog.naver.com'" in dayall._statq()


@needs_node
def test_dayall_parses_in_node(tmp_path: Path) -> None:
    f = tmp_path / "d.js"
    f.write_text(built(FakeDb()), encoding="utf-8")
    r = subprocess.run([NODE, "--check", str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


def test_dayall_off_build_carries_v19_and_length_with_real_address_sizes() -> None:
    from test_dash_kkumi_v20 import KV
    off = KV({kkumi.KV_API: "0"})
    v = dayall.view(off, DASH)
    assert v["version"] == autopub.OFF_V == 19 and plain(v["code"]).count(plain(autopub.view(off, DASH)["code"])) == 1 and "const V = 19;" not in plain(v["code"])
    # 주인 주소 44자 · 열쇠 43자 크기로 (autopub 길이 시험과 같은 크기)
    base = "https://" + "a" * 32 + ".com"
    assert len(base) == 44
    db = KV({autopub.KV_SECRET: "ab" * 32, seoi.KV_SECRET: "cd" * 32, statscap.KV_SECRET: "ef" * 32})
    n = dayall.view(db, base)["len"]
    assert n <= dayall.LEN_MAX and n == len(dayall.view(db, base)["code"]), n
    assert dayall.LEN_MAX - n >= 500, n  # 다음 고침 자리


def test_dayall_fails_loudly_when_the_inner_codes_change_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        dayall.code("(function(){})()", "(async function(){})();")
    with pytest.raises(ValueError):
        dayall.code("(async()=>{})()", "(()=>{})()")
    monkeypatch.setattr(dayall, "_STATQ", re.compile("nope"))
    with pytest.raises(ValueError):
        dayall._statq()


async def test_api_dayall_under_login_and_off_switch(bot: DealBot) -> None:  # noqa: F811
    st, v, _ = await get_json(bot, "/dashboard/api/dayall", {})
    assert st in (401, 403) and "code" not in v or not str(v.get("code", "")).startswith("javascript:")
    st, v, _ = await get_json(bot, "/dashboard/api/dayall", session_headers(bot))
    assert st == 200 and v["code"].startswith("javascript:") and v["version"] == autopub.version() and v["steps"] == list(dayall.STEPS)
    assert v["note"].startswith(f"지금 판 v{autopub.version()}·전부 — 끝 줄 맨 끝이 'v{autopub.version()}·전부' 면 이 하나로 책갈피")
    # 12/28 18시: 새로 고치기 전 옛 연결 탭(칸 이름 '(발행까지)' — only 없이 부름)도 하나로를 받음 · 발행만은 ?only=1 로만
    st, o, _ = await get_json(bot, "/dashboard/api/autopub", session_headers(bot))
    assert st == 200 and o["code"] == v["code"] and o["note"].startswith(dayall.OLD_TAB + " · 지금 판 v")
    st, a, _ = await get_json(bot, "/dashboard/api/autopub?only=1", session_headers(bot))
    assert st == 200 and a["code"] != v["code"] and plain(v["code"]).count(plain(a["code"])) == 1 and a["note"].startswith(f"지금 판 v{autopub.version()} — ")
    bot.settings.dashboard.auto_pub = False
    st, v, _ = await get_json(bot, "/dashboard/api/dayall", session_headers(bot))
    assert st == 403 and v["code"] == "off"
    for q in ("", "?only=1"):
        st, v, _ = await get_json(bot, "/dashboard/api/autopub" + q, session_headers(bot))
        assert st == 403 and v["code"] == "off"


def test_connect_tab_recommends_the_one_and_keeps_old_buttons_folded() -> None:
    lg = (t1.STATIC / "logins.js").read_text(encoding="utf-8")
    bm = lg.split("const BM = [", 1)[1].split("];", 1)[0]
    assert bm.startswith("{api: 'dayall', a: 1, vs: '·전부', t: '★ 하루치 한 번에 (전부) 버튼 설치 — 발행 + 통계 보내기 + 이웃 추가 · 이것 하나만 깔면 돼요'}, MORE,")
    # 12/28 18시 주인이 발행만 하는 칸을 깔았음 → 발행만은 '따로 쓰고 싶을 때' 안 · 이름·판에 '발행만' · ?only=1 로만 발행만 코드
    assert "{api: 'autopub?only=1', a: 1, old: 1, vs: '·발행만', t: '하루치 한 번에 (발행만 · 옛) 버튼 설치 — 이건 발행만 해요 (통계·이웃 없음)'}" in bm and "{api: 'one', old: 1," in bm
    assert "${b.vs || ''}" in lg


# ---------------------------------------------------------------- 2) 누른 화면 고르기 (가짜 화면)
# 다음 할 것 칸(#dabnx)이 화면에 보이는지 (12/28 18시 주인 아이패드 '링크가 안 보임'): 크기·화면 안·첫 링크 가운데를 누르면 그 링크(덮인 것 없음)·진행기 줄과 겹침·html 바로 아래
GEO = r"""() => {
  const all = [document, ...[...document.querySelectorAll('iframe,frame')].map(f => { try { return f.contentDocument; } catch (e) { return null; } }).filter(Boolean)];
  for (const d of all) {
    const e = d.getElementById('dabnx');
    if (!e) continue;
    const w = d.defaultView, r = e.getBoundingClientRect(), as = [...e.querySelectorAll('a')], u = d.getElementById('apb'), ur = u && u.getBoundingClientRect();
    const hit = as.every(a => { const q = a.getBoundingClientRect(), h = d.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2); return q.height > 0 && q.bottom <= w.innerHeight + 1 && !!h && (h === a || a.contains(h)); });
    return {n: all.filter(x => x.getElementById('dabnx')).length, h: Math.round(r.height), top: Math.round(r.top), bottom: Math.round(r.bottom), H: w.innerHeight, links: as.length, hit,
      shown: r.height > 0 && r.top >= 0 && r.bottom <= w.innerHeight + 1 && w.getComputedStyle(e).visibility === 'visible' && hit,
      over: ur && ur.height ? Math.max(0, Math.round(Math.min(r.bottom, ur.bottom) - Math.max(r.top, ur.top))) : 0, html: e.parentNode === d.documentElement,
      bar: u && u.firstChild ? u.firstChild.textContent : '', tag: !!(u && u.querySelector('.dabt'))};
  }
  return null;
}"""
ROUTE = r"""
const PW = require('playwright');
const GEO = __GEO__;
(async () => {
  const [code, sj] = process.argv.slice(1), S = JSON.parse(sj), E = S.eng;
  const b = await (E.engine === 'webkit' ? PW.webkit : PW.chromium).launch();
  const c = await b.newContext(E.device ? {...PW.devices[E.device], locale: 'ko-KR'} : {viewport: {width: 1100, height: 900}, locale: 'ko-KR'});
  const p = await c.newPage(), out = {dialogs: [], dash: [], errors: [], runs: []};
  p.on('dialog', async d => { out.dialogs.push(d.message()); await d.dismiss(); });
  p.on('pageerror', e => out.errors.push(String(e)));
  await c.route('**/*', async r => {
    const u = new URL(r.request().url());
    if (u.host === 'dash.example') { out.dash.push(u.pathname + ' ' + (r.request().postData() || ''));
      return r.fulfill({headers: {'Access-Control-Allow-Origin': '*'}, contentType: 'application/json', body: JSON.stringify({ok: true, next: null, left: 0, n: 1, m: 0, wait: 0, text: S.ntext || '데런픽: 지금 올릴 준비된 글이 없어요'})}); }
    const pg = S.pages[u.host + u.pathname];
    return r.fulfill({contentType: 'text/html; charset=utf-8', body: pg || '<!doctype html><meta charset=utf-8><body><p>다른 화면</p></body>'});
  });
  await p.goto(S.start);
  if (S.pre) await p.evaluate(S.pre);
  for (let i = 0; i < (S.presses || 1); i++) {
    p.evaluate(code).catch(e => { out.errors.push(String(e)); });
    await p.waitForTimeout(S.wait || 2500);
    if (S.mid) { await p.evaluate(S.mid); await p.waitForTimeout(S.wait2 || 1500); }
    const geos = [];
    for (const t of S.at || []) { await p.waitForTimeout(t); geos.push(await p.evaluate(GEO).catch(e => ({err: String(e)}))); }
    out.runs.push(await p.evaluate(() => {
      const all = [document, ...[...document.querySelectorAll('iframe,frame')].map(f => { try { return f.contentDocument; } catch (e) { return null; } }).filter(Boolean)];
      const pick = id => all.map(d => d.getElementById(id)).filter(Boolean);
      const m = pick('dabmenu'), n = pick('dabnx'), a = pick('apb');
      return {url: location.href, menu: m.length, menuText: m[0] ? m[0].firstChild.textContent : '', menuLinks: m[0] ? [...m[0].querySelectorAll('a')].map(x => x.textContent + '|' + x.href + '|' + (x.target || '')) : [],
        nx: n.length, nxLinks: n[0] ? [...n[0].querySelectorAll('a')].map(x => x.textContent + '|' + x.href + '|' + x.target) : [], bar: a[0] ? a[0].firstChild.textContent : '',
        sb1: !!document.getElementById('sb1card')};
    }).then(r => ({...r, geos})).catch(e => ({err: String(e)})));
  }
  console.log(JSON.stringify(out));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""
ED = "<!doctype html><meta charset=utf-8><body><div class='se-content'><p>본문</p></div></body>"
LATE = "<!doctype html><meta charset=utf-8><body><p>글쓰기 여는 중</p><script>setTimeout(()=>{const d=document.createElement('div');d.className='se-content';document.body.append(d)},3000)</script></body>"


def _route(engine: str, start: str, pages: dict[str, str] | None = None, **kw: Any) -> dict[str, Any]:
    env = _env(engine)
    r = subprocess.run([NODE, "-e", ROUTE.replace("__GEO__", GEO), built(FakeDb()), json.dumps({"eng": ENGINES[engine], "start": start, "pages": pages or {}, **kw}, ensure_ascii=False)],
                       capture_output=True, text=True, timeout=300, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


MENU = ["글쓰기 (하루치 발행)|https://blog.naver.com/GoBlogWrite.naver|", f"통계 보내기|{SAPP}|", f"이웃 추가|{FEED}|"]


@needs_node
@pytest.mark.parametrize("engine", ENG)
@pytest.mark.parametrize("start", ["https://blog.naver.com/derenpick", "https://www.naver.com/", "https://example.com/news"])
def test_other_pages_show_three_links_only_and_a_second_press_keeps_one_menu(engine: str, start: str) -> None:
    got = _route(engine, start, presses=2)
    assert got["dialogs"] == [] and got["errors"] == [] and got["dash"] == []
    for run in got["runs"]:
        assert run["url"] == start and run["menu"] == 1 and run["menuLinks"] == MENU and not run["sb1"] and run["bar"] == "", run  # 스스로 옮기지 않음 · 두 번 눌러도 하나
        assert run["menuText"].startswith("하루치 한 번에 · 어디서 할까요?")


@needs_node
@pytest.mark.parametrize("engine", ENG)
def test_logged_out_login_page_says_log_in_first(engine: str) -> None:
    start = "https://nid.naver.com/nidlogin.login?url=https%3A%2F%2Fblog.naver.com%2FGoBlogWrite.naver"
    got = _route(engine, start)
    run = got["runs"][0]
    assert got["dialogs"] == [] and got["dash"] == [] and run["menu"] == 1 and run["menuLinks"] == MENU
    assert run["menuText"].startswith("하루치 한 번에 · 네이버 로그인 화면이에요 — 로그인한 뒤")


@needs_node
@pytest.mark.parametrize("engine", ENG)
def test_write_address_with_a_late_editor_waits_then_runs_the_day_and_offers_next_steps(engine: str) -> None:
    got = _route(engine, "https://blog.naver.com/derenpick/postwrite", {"blog.naver.com/derenpick/postwrite": LATE}, wait=7000)
    run = got["runs"][0]
    assert got["dialogs"] == [] and got["errors"] == [] and run["menu"] == 0
    assert [d.split(" ")[0] for d in got["dash"]] == ["/dashboard/api/autopub_act"] and "a=next" in got["dash"][0] and "b=issue" in got["dash"][0] and "v=25" in got["dash"][0]
    assert run["bar"].startswith("하루치 한 번에 · ") and "준비된 글이 없어요" in run["bar"] and run["bar"].endswith(f" · v{autopub.version()}·전부")
    assert run["nx"] == 1 and run["nxLinks"] == [f"① 통계 보내기|{SAPP}?blogId=derenpick|_blank", f"② 이웃 추가|{FEED}|_blank"]


NX_LINKS = [f"① 통계 보내기|{SAPP}?blogId=derenpick|_blank", f"② 이웃 추가|{FEED}|_blank"]
OWNER_END = "트로트: 지금 올릴 준비된 글이 없어요"
# 진행기 줄을 다시 그리고 · 몸을 바꾸고 · 다음 할 것 칸을 지움 (12/28 가설 a — 진행기·네이버 화면이 끝난 뒤 줄을 다시 쓰는 경우)
WIPE_JS = "(" + "() => {\n" + "  const u = document.getElementById('apb');\n  if (u) { const t = u.firstChild.textContent; u.innerHTML = u.innerHTML; u.firstChild.textContent = t; }\n" \
    "  const e = document.getElementById('dabnx');\n  if (e) e.remove();\n" \
    "  const nb = document.createElement('body'); nb.append(...document.body.childNodes); document.body.replaceWith(nb);\n}" + ")()"


def _shown(run: dict[str, Any], n: int) -> None:
    assert len(run["geos"]) == n, run
    for g in run["geos"]:
        assert g and g["n"] == 1 and g["html"] and g["shown"] and g["links"] == 2 and g["over"] == 0 and g["tag"], g


@needs_node
@pytest.mark.parametrize("engine", ENG)
def test_owner_1228_ending_card_stays_on_screen_5s_and_30s_even_when_the_bar_is_redrawn(engine: str) -> None:
    """12/28 18시 주인 끝 줄 '트로트: 지금 올릴 준비된 글이 없어요 …' 뒤 — 줄 안을 다시 그리고 몸을 바꾸고 칸을 지워도 1초 안에 다시 · 5초·30초 뒤 화면 안 · 누를 수 있음."""
    got = _route(engine, "https://blog.naver.com/derenpick/postwrite", {"blog.naver.com/derenpick/postwrite": ED}, wait=1500, ntext=OWNER_END, mid=WIPE_JS,
                 wait2=1500, at=[2000, 25000])
    run = got["runs"][0]
    assert got["dialogs"] == [] and got["errors"] == [] and run["menu"] == 0 and run["nxLinks"] == NX_LINKS
    assert run["bar"] == f"하루치 한 번에 · {OWNER_END} · 올린 글 0 · 할 일 체크 0 · v{autopub.version()}·전부", run["bar"]
    _shown(run, 2)


@needs_node
@pytest.mark.parametrize("engine", ENG)
def test_one_by_one_mode_card_sits_above_the_bottom_bar(engine: str) -> None:
    """'글마다 한 번'(apbd) — 진행기 줄이 화면 아래에 붙음 → 다음 할 것 칸은 그 바로 위 (겹치지 않음) · 5초·30초."""
    got = _route(engine, "https://blog.naver.com/derenpick/postwrite", {"blog.naver.com/derenpick/postwrite": ED}, wait=1500, pre="localStorage.setItem('apbd', '1')",
                 at=[3500, 25000])
    run = got["runs"][0]
    assert got["errors"] == [] and run["nx"] == 1 and run["nxLinks"] == NX_LINKS
    _shown(run, 2)
    assert all(g["bottom"] <= g["H"] - 20 for g in run["geos"]), run["geos"]  # 화면 맨 아래 줄 위


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit"])
def test_pressed_while_another_run_is_busy_still_offers_next_steps_when_it_ends(engine: str) -> None:
    """다른 진행기(옛 발행만 책갈피 등)가 도는 중에 하나로를 누름 — 그 진행기가 끝 줄을 쓰면 1초 안에 다음 할 것 (약속을 기다리지 않음)."""
    pre = ("window.__apr = 1; const u = document.createElement('div'); u.id = 'apb'; u.style.cssText = 'position:fixed;left:0;right:0;bottom:0';"
           "const b = document.createElement('div'); b.textContent = '하루치 한 번에 · 2/2 「글」 지금 발행 — 확인하는 중'; u.append(b); document.body.append(u);")
    mid = f"document.getElementById('apb').firstChild.textContent = '하루치 한 번에 · {OWNER_END} · 올린 글 2 · 할 일 체크 2 · 할 일 줄 체크 ✓ · v25'; window.__apr = 0;"
    got = _route(engine, "https://blog.naver.com/derenpick/postwrite", {"blog.naver.com/derenpick/postwrite": ED}, wait=2500, pre=pre, mid=mid, wait2=1500, at=[3500])
    run = got["runs"][0]
    assert got["errors"] == [] and got["dash"] == [] and run["nx"] == 1 and run["nxLinks"] == NX_LINKS and run["bar"].endswith("· v25·전부")
    _shown(run, 1)


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit"])
def test_someone_elses_editor_does_nothing(engine: str) -> None:
    got = _route(engine, "https://blog.naver.com/someone/postwrite", {"blog.naver.com/someone/postwrite": ED})
    run = got["runs"][0]
    assert got["dash"] == [] and got["dialogs"] == [] and run["menu"] == 0
    assert "우리 블로그 계정의 글쓰기 화면이 아니에요" in run["bar"] and run["bar"].endswith("아무것도 하지 않았어요")


# ---------------------------------------------------------------- 3) 하루치 발행 — 진짜 SE ONE
def _ba(name: str) -> dict[str, Any]:
    return json.loads((FIX / f"blogauto_paste_1228_{name}.json").read_text(encoding="utf-8"))


def test_blogauto_v24_fixtures_carry_rich_marks() -> None:
    for name in ("finance", "hotdeal", "issue", "tws"):
        d = _ba(name)
        h = d["html"]
        assert "VERSION 24" in d["_"] and h.count("<img") == d["photos"] > 0 and "media:" not in h, name
        assert len(re.findall(r"<blockquote><p[^>]*>\u2061", h)) >= 2 and h.count("<p>\u2063\u2061</p>") >= 2, name
        assert "\u2064" in h, name  # 끝 태그 줄 (투어스 글은 render 뒤 paste.tags_line)


NX_PATCH = ("out.url = p.url(); out.outside = outside_;",
            "await p.waitForTimeout(1500); out.geos = []; if (opt.wipe) { for (const x of p.frames()) await x.evaluate(WIPE).catch(() => {}); }\n"
            "  for (const t of opt.at || []) { await p.waitForTimeout(t); let g = null; for (const x of p.frames()) { try { g = g || await x.evaluate(GEO_); } catch (e) {} } out.geos.push(g); }\n"
            "  out.nx = []; for (const x of p.frames()) { try { const v = await x.evaluate(() => { const e = document.getElementById('dabnx'); "
            "return e ? [e.firstChild.textContent, ...[...e.querySelectorAll('a')].map(a => a.textContent + '|' + a.href + '|' + a.target)] : null; }); if (v) out.nx.push(v); } catch (e) {} }\n"
            "  out.url = p.url(); out.outside = outside_;")
OPT_PATCH = ("const q = r.request(), u = new URL(q.url());",
             "const q = r.request(), u = new URL(q.url());\n"
             "    if (u.host === 'dash.test' && opt.slow) await new Promise(z => setTimeout(z, opt.slow));\n"
             "    if (u.host === 'dash.test' && opt.down && u.pathname === '/dashboard/api/autopub_act') return r.abort();")
TAP_PATCH = ("p.evaluate(loader).catch(() => {}); };", "p.evaluate(loader).catch(() => {}); if (opt.retap && out.taps === 1) setTimeout(() => { out.retapped = 1; p.evaluate(loader).catch(() => {}); }, opt.retap); };")


# 주인 12/28 18시 끝 줄 그대로: 대시보드 답 글 (트로트 · 할 일 줄 체크 ✓) · 끝 줄은 하나로 표시(·전부)까지 끝으로 봄
TXT_PATCH = ("text: '데런픽: 지금 올릴 준비된 글이 없어요'", "text: opt.ntext || '데런픽: 지금 올릴 준비된 글이 없어요'")
DTX_PATCH = ("'데런픽 하루치 한 번에는 24시간 쉬어요' : ''", "'데런픽 하루치 한 번에는 24시간 쉬어요' : (opt.dtext || '')")
END_PATCH = ("if (/ · v\\d+$/.test(bar) ||", "if (/ · v\\d+(·전부)?$/.test(bar) ||")
GEO_PATCH = ("const {chromium} = require('playwright');", "const {chromium} = require('playwright');\nconst GEO_ = __GEO__, WIPE = __WIPE__;")
# 진행기가 끝난 뒤 화면을 다시 그리는 경우 (12/28 가설 a): 줄(#apb) 안을 통째로 다시 그리고 · 몸(body)을 바꾸고 · 다음 할 것 칸을 지움 → 1초 안에 다시 떠야 함
WIPE = r"""() => {
  const u = document.getElementById('apb');
  if (u) { const t = u.firstChild.textContent; u.innerHTML = u.innerHTML; u.firstChild.textContent = t + ' · 할 일 줄 체크 ✓'; }
  const e = document.getElementById('dabnx');
  if (e) e.remove();
  if (document.body && document.body.tagName === 'BODY') { const nb = document.createElement('body'); nb.append(...document.body.childNodes); document.body.replaceWith(nb); }
}"""


def _flow() -> str:
    from tests import test_dash_autopub_real as tr
    f = tr.REAL_FLOW
    for a, b in (NX_PATCH, OPT_PATCH, TAP_PATCH, TXT_PATCH, DTX_PATCH, END_PATCH, GEO_PATCH):
        assert f.count(a) == 1, a
        f = f.replace(a, b)
    return f.replace("__GEO__", GEO).replace("__WIPE__", WIPE)


def _real(engine: str, ver: str, posts: list[dict[str, Any]], *, og: bool = False, **opt: Any) -> dict[str, Any]:
    from tests import test_dash_autopub_1227 as t27
    from tests import test_dash_autopub_real as tr
    from tests import test_dash_autopub_v24 as t24
    from tests.test_dash_kkumi_when import RSV

    cache = os.environ.get(tr.SE_VERS[ver])
    if not cache:
        pytest.skip(tr.SE_VERS[ver] + " 없음 — 진짜 SE ONE 시험은 손으로 켤 때만")
    env = _env(engine)
    Path(cache).mkdir(parents=True, exist_ok=True)
    from test_dash_kkumi_v20 import KV
    db = KV({autopub.KV_SECRET: "ab" * 32})
    assert kkumi.api_on(db) and dayall.view(db, "https://dash.test")["version"] == autopub.version() == 25
    # 시험 대시보드 주소·열쇠(KEY)로 하나로 책갈피를 만듦 (진행기·이웃 한 번에 모두 연결 탭과 같은 판)
    ap = plain(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True))
    on = plain(one.bookmarklet("https://dash.test/dashboard/api/seoi_act", "SKEY", "https://dash.test/dashboard/api/stats_capture", "TKEY"))
    loader = dayall.code(ap, on)
    cats = t27.CATS + "<li><span>야구 스토브리그</span></li>"
    page = ((tr.PAGE_T.replace("bad: window.__bad,", "bad: window.__bad, ogs: window.__ogs || 0, drift: window.__drift || 0,") if og else tr.PAGE_T).replace("__SEVER__", ver).replace("__PUBLISH__", tr.PUBLISH.replace(t27.CAT_AT, cats))
            .replace("__RSV__", (t24.OG.replace("window.__ogmid", "false") if og else "") + RSV.replace("__MODE__", "full").replace("</body></html>", "")))
    o = {"mode": "xhr", "hands": False, "cache": cache, "jpg": tr._jpg(), "give_up": 480, **ENGINES[engine], **opt}
    out = subprocess.run([NODE, "-e", _flow(), page, loader, json.dumps(posts, ensure_ascii=False), json.dumps(o)], capture_output=True, text=True, timeout=1700, env=env)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout)


def _posts(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from tests import test_dash_autopub as ta
    when = ta._tomorrow()
    out = []
    for i, d in enumerate(items):
        at = when.replace(hour=19 + i, minute=10).strftime("%Y-%m-%dT%H:%M")
        h = kkumi.stamp(d["html"], at)
        out.append({"id": f"rsv:issue:{61 + i}", "title": d["title"], "at": at, "label": "내일", "photos": h.count("<img"), "disc": False, "text": "", "html": h})
    return out


NX_OK = ["다음: ① 통계 보내기 → (보내고 스스로 이웃새글로) → ② 이웃 추가 — 열린 새 탭에서 이 책갈피를 한 번 더",
         f"① 통계 보내기|{SAPP}?blogId=derenpick|_blank", f"② 이웃 추가|{FEED}|_blank"]


def _published(got: dict[str, Any], posts: list[dict[str, Any]], text: bool = True, card: bool = False) -> None:
    from tests import test_dash_autopub_1227 as t27
    bars = got["bars"]
    ok_out = {"ssl.pstatic.net", "nlog.naver.com"} | ({"dthumb-phinf.pstatic.net"} if card else set())  # 막은 것: 사진 편집기 CSS · 에디터 자기 기록 · (카드) 미리보기 그림 썸네일
    assert got["dialogs"] == [] and set(got["outside"]) <= ok_out, (got["dialogs"], got["outside"])
    assert not any("눌러 주세요" in x and "책갈피" not in x for x in bars), [x for x in bars if "눌러" in x]
    assert not any("두 번" in x for x in bars) and not any("두 번" in (d.get("n") or "") for d in got["done"]), [x for x in bars if "두 번" in x]
    assert [(d["id"], d["r"]) for d in got["done"]] == [(p["id"], r) for p in posts for r in ("hold", "ok")], (got["done"], bars[-6:])
    for p, x in zip(posts, got["pub"], strict=True):
        assert x["title"] == p["title"] == x["domTitle"] and x["bad"] == [], (x["title"], x["bad"])
        assert x["imgs"] == p["photos"] and len([k for k in x["comps"] if k[:2] == "I:"]) == p["photos"], (p["title"], x["imgs"], x["comps"])
        assert not any(k.startswith("paste") for k in x["calls"]), x["calls"]
        if text:
            t27._text_complete(x["text"], p["html"], p["title"])
    assert got["end"].endswith(f" · v{autopub.version()}·전부") and f"올린 글 {len(posts)}" in got["end"], got["end"]
    assert got["nx"] == [NX_OK], got["nx"]  # 끝 줄 아래 다음 할 것 (하나만 · 새 탭 · 내 블로그 통계)
    _seen(got["geos"])


def _seen(geos: list[Any]) -> None:
    """다음 할 것 칸이 화면에 보임 (12/28 18시 주인 아이패드 '링크가 안 보임'): 하나 · html 바로 아래 · 화면 안 · 두 링크 모두 누를 수 있음(덮인 것 없음) · 진행기 줄과 안 겹침."""
    for g in geos:
        assert g and g["n"] == 1 and g["html"] and g["shown"] and g["links"] == 2 and g["over"] == 0 and "·전부" in g["bar"], g


@needs_node
@pytest.mark.parametrize("ver", ["1.81.0", "2.21.0"])
@pytest.mark.parametrize("engine", ENG)
def test_real_se_one_day_with_blogauto_v24_four_blogs_then_next_steps(engine: str, ver: str) -> None:
    """Blog-Auto 19b3bb49 (paste.VERSION 24) 드라마(트로트)·라커룸·데런픽·투어스 묶음 — 하나로 책갈피를 글쓰기 화면에서 한 번 · 누름 0 으로 네 편 발행 → 다음 할 것 링크."""
    posts = _posts([_ba("finance"), _ba("hotdeal"), _ba("issue"), _ba("tws")])
    got = _real(engine, ver, posts, at=[3500])
    _published(got, posts)
    assert len(got["geos"]) == 1
    for p, x in zip(posts[:3], got["pub"][:3], strict=True):
        assert x["tags"] and x["cat"], (p["title"], x["tags"], x["cat"])


ROUNDS = range(int(os.environ.get("DAYALL_ROUNDS", "1")))


@needs_node
@pytest.mark.parametrize("rnd", ROUNDS)
@pytest.mark.parametrize("ver", ["1.81.0", "2.21.0"])
@pytest.mark.parametrize("engine", ENG)
def test_real_owner_1228_two_posts_then_nothing_left_card_visible_5s_30s(engine: str, ver: str, rnd: int) -> None:
    """12/28 18시 주인 아이패드 끝 그대로: 두 편 올리고 '트로트: 지금 올릴 준비된 글이 없어요 · 올린 글 2 · 할 일 체크 2 · 할 일 줄 체크 ✓' —
    끝난 뒤 줄 안을 다시 그리고 몸을 바꾸고 칸을 지워도 다음 할 것 칸이 5초·30초 뒤 화면 안 (DAYALL_ROUNDS=3 이면 세 번)."""
    posts = _posts([_ba("finance"), _ba("issue")])
    got = _real(engine, ver, posts, ntext=OWNER_END, dtext="할 일 줄 체크 ✓", wipe=1, at=[3500, 25000])
    _published(got, posts)
    assert got["end"] == f"하루치 한 번에 · {OWNER_END} · 올린 글 2 · 할 일 체크 2 · 할 일 줄 체크 ✓ · v{autopub.version()}·전부", got["end"]
    assert len(got["geos"]) == 2


@needs_node
@pytest.mark.skipif(not os.environ.get("DAYALL_SOAK"), reason="DAYALL_SOAK 가 있을 때만 (손으로 여러 번 돌려 보는 시험)")
@pytest.mark.parametrize("ver", ["1.81.0", "2.21.0"])
@pytest.mark.parametrize("engine", ENG)
def test_soak_real_se_one_day_with_blogauto_1227_three_blogs(engine: str, ver: str) -> None:
    """12/27 묶음 (Blog-Auto 8cc41f70 · paste 21) 세 편 — test_dash_autopub_1227 과 같은 글을 하나로 책갈피로."""
    from tests import test_dash_autopub_1227 as t27
    posts = _posts([t27.BA[b] for b in t27.BLOGS])
    _published(_real(engine, ver, posts), posts)


@needs_node
@pytest.mark.parametrize("engine", ENG)
def test_real_1_81_drama_card_and_pick_from_1227_then_next_steps(engine: str) -> None:
    """12/27 주인 두 글 꼴 (드라마 + 끝 「함께 보면」 카드 · 데런픽 빈 줄 조각) — v24 시험과 같은 진짜 1.81.0 · 카드 툴바 흉내."""
    from tests import test_dash_autopub_v24 as t24
    posts = _posts([t24._drama(), t24._pick()])
    got = _real(engine, "1.81.0", posts, og=True)
    _published(got, posts, text=False, card=True)  # 카드 주소 줄은 카드가 됨 (v24 시험과 같게 글 줄 셈은 안 함)
    a = got["pub"][0]
    comps = [k for k in a["comps"] if k != "T:"]
    assert a["ogs"] == 1 and comps[-1] == "oglink" and comps[-2].endswith("함께 보면 좋은 글 "), comps[-3:]  # 카드 한 번 · 맨 끝


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit"])
def test_real_1_81_dashboard_down_stops_with_one_line_and_still_offers_next_steps(engine: str) -> None:
    posts = _posts([_ba("issue")])
    got = _real(engine, "1.81.0", posts, down=1, give_up=120, at=[3500])
    assert got["dialogs"] == [] and got["pub"] == [] and got["done"] == []
    assert got["end"] == f"하루치 한 번에 · {autopub_down()} · 올린 글 0 · 할 일 체크 0 · v{autopub.version()}·전부", got["end"]
    assert got["nx"] == [NX_OK]
    _seen(got["geos"])


def autopub_down() -> str:
    return "대시보드에 닿지 못했어요 — 잠시 뒤 다시 눌러 주세요"


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "iphone-webkit"])
def test_real_1_81_slow_dashboard_still_publishes(engine: str) -> None:
    posts = _posts([_ba("hotdeal"), _ba("issue")])
    got = _real(engine, "1.81.0", posts, slow=2500)
    _published(got, posts)


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit", "galaxy-chrome"])
def test_real_1_81_second_press_while_running_does_not_start_a_second_run(engine: str) -> None:
    """도는 중에 책갈피를 또 누름 (8초 뒤): 두 번째 진행기·두 번째 '다음' 줄 없음 · 두 편 그대로 한 번씩 발행."""
    posts = _posts([_ba("issue"), _ba("tws")])
    got = _real(engine, "1.81.0", posts, retap=8000)
    assert got.get("retapped") == 1
    _published(got, posts)
    assert len(got["pub"]) == 2


# ---------------------------------------------------------------- 4) 통계 보내기 · 이웃 추가 (test_dash_one 가짜 화면 그대로 · 네 엔진)
PW3E = t1.PW3.replace("const {chromium} = require('playwright');", "const PW = require('playwright');").replace(
    "const b = await chromium.launch(), c = await b.newContext(), p = await c.newPage();",
    "const E = S.eng || {}, b = await (E.engine === 'webkit' ? PW.webkit : PW.chromium).launch(), c = await b.newContext(E.device ? {...PW.devices[E.device], locale: 'ko-KR'} : {}), p = await c.newPage();")
RUN1E = t1.RUN1.replace("const {chromium} = require('playwright');", "const PW = require('playwright'), chromium = PW.chromium;").replace(
    "const b = await chromium.launch();\n  const c = await b.newContext({viewport: {width: 820, height: 1180}});",
    "const E = S.eng || {}, b = await (E.engine === 'webkit' ? PW.webkit : chromium).launch();\n"
    "  const c = await b.newContext(E.device ? {...PW.devices[E.device], locale: 'ko-KR'} : {viewport: {width: 820, height: 1180}});")
assert PW3E.count("PW.devices") == 1 and RUN1E.count("PW.devices") == 1


def _stats(engine: str, blog_id: str = "derenpick", start: str = t1.ST + "/m/blog/user/referer/total") -> dict[str, Any]:
    env = _env(engine)
    db = FakeDb()
    api = {"/api/blog/user-info": json.dumps({"baUserKey": "x", "blogId": blog_id}),
           "/api/blog/rank/cvContentPc": t1.SD("rankCv", ["date", "uri", "cv", "rank", "title"],
                                              {"date": ["2026-11-17"], "uri": ["https://blog.naver.com/derenpick/224"], "cv": [30], "rank": [1], "title": ["에이티즈 3년 연속 대상 받은 이유"]}),
           "/api/blog/user/referer/total": t1.SD("refererTotal", ["date", "referrerDomain", "cv_p"], {"date": ["2026-11-17"], "referrerDomain": ["네이버 통합검색_모바일"], "cv_p": [82.1]}),
           "/api/blog/user/referer/search": t1.SD("refererSearch", ["date", "keyword", "cv"], {"date": ["2026-11-17"], "keyword": ["에이티즈 대상"], "cv": [7]})}
    page = t1.STAT_APP.replace("__TAB__", "<ul><li><a href='#' id='st' role='tab'>검색 유입</a></li></ul>")
    res = subprocess.run([NODE, "-e", PW3E, built(db), json.dumps({"api": api, "page": page, "start": start, "bad": [], "eng": ENGINES[engine]})],
                         capture_output=True, text=True, timeout=400, env=env)
    assert res.returncode == 0, res.stderr[-3000:]
    got = json.loads(res.stdout)
    got["sent"] = [dict(parse_qsl(x, keep_blank_values=True)) for x in got["bodies"]]
    got["db"] = db
    return got


@needs_node
@pytest.mark.parametrize("engine", ENG)
def test_stats_screen_sends_the_three_views_and_moves_to_the_feed(engine: str) -> None:
    got = _stats(engine)
    assert got["dialogs"] == []
    assert [f["n"] for f in got["sent"]] == (["조회수 순위"] * 8 + ["유입분석"] * 8 + ["조회수 순위 · 주간"] * 2 + ["조회수 순위 · 월간"] * 2 + ["검색 유입"] * 8)
    assert all(f["k"] == statscap.key(got["db"]) and f["b"] == "derenpick" for f in got["sent"])
    assert got["end"].startswith(seoi.FEED_URL + "#sb1=") and unquote(got["end"].split("#sb1=")[1]).startswith("통계 보냄 ✓ 데런픽 28개")
    assert got["cards"][0] == "한 번에: 통계를 모아 보내요 — 이 탭을 켜 두세요"


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit"])
def test_stats_not_our_blog_and_admin_screen(engine: str) -> None:
    got = _stats(engine, "someoneelse")
    assert got["sent"] == [] and unquote(got["end"].split("#sb1=")[1]).startswith("어느 블로그인지 못 알아봐서 안 보냈어요")
    got = _stats(engine, start="https://admin.blog.naver.com/derenpick/stat/today")
    assert got["dialogs"] == [] and got["sent"] == [] and got["end"] == t1.ST + "/m/blog/user/referer/total"


async def _drive(bot: DealBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, rows: list[dict[str, Any]], scn: dict[str, Any], engine: str) -> dict[str, Any]:  # noqa: F811
    _env(engine)
    monkeypatch.setattr(t1, "built", lambda db, base=DASH: built(db, base))
    monkeypatch.setattr(t1, "RUN1", RUN1E)
    return await t1.drive1(bot, monkeypatch, tmp_path, rows, {**scn, "eng": ENGINES[engine]})


@needs_node
@pytest.mark.parametrize("engine", ENG)
async def test_feed_press_does_requests_and_visits_to_the_end(bot: DealBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, engine: str) -> None:  # noqa: F811
    from dealbot.dashboard import routine
    rows = [nb_row("issue", f"nb{i}", f"안녕하세요 nb{i} 님, 서로이웃 해요!") for i in range(3)] + [visit_row("issue", "vv1", POST_NO)]
    got = await _drive(bot, monkeypatch, tmp_path, rows, {}, engine)
    run = got["runs"][0]
    assert got["dialogs"] == []
    assert sorted(s["id"] for s in t1.ev(got, "submit")) == ["nb0", "nb1", "nb2"] and len(t1.ev(got, "comment")) == 1
    assert routine.done_ids(bot.db, got["day"]) == {"nb-add:issue:nb0", "nb-add:issue:nb1", "nb-add:issue:nb2", f"nb-visit:issue:vv1:{POST_NO}"}
    assert run["last"]["card"].split("\n")[0] == "한 번에 끝 ✓ · 오늘 여기서 서이추 3 · 들르기 1 · 건너뜀 0 · 안 된 것 0"
    ts = sorted(int(e["t"]) / 1000 for e in t1.ev(got, "submit") + t1.ev(got, "comment"))
    # 간격은 대시보드 값 그대로 — 가짜 시계가 1초씩 흘러 화면 쪽 기록은 1초 이르게 찍힐 수 있음 (test_dash_one 과 같은 harness 의 1초 흔들림 · 12/28 아이패드 웹킷에서 9.0 한 번)
    assert min(b - a for a, b in zip(ts, ts[1:], strict=False)) >= min(seoi.GAP["add"][0], seoi.GAP["visit"][0]) - 1
    assert all(r["form"]["v"] == str(seoi.version()) for r in got["reqs"] if r["form"].get("a") in ("add", "visit"))


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit"])
async def test_feed_limit_notice_stops_and_second_press_after_reload_opens_nothing_new(bot: DealBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, engine: str) -> None:  # noqa: F811
    rows = [nb_row("issue", f"nb{i}", "멘트") for i in range(4)]
    got = await _drive(bot, monkeypatch, tmp_path, rows, {"buddies": {"nb1": "limit"}, "presses": 2, "reload": 1}, engine)
    assert got["dialogs"] == [] and [s["id"] for s in t1.ev(got, "submit")] == ["nb0"]
    assert [d["u"] for d in got["docs"] if d["u"].startswith("/BuddyAddForm")] == ["/BuddyAddForm.naver?blogId=nb0", "/BuddyAddForm.naver?blogId=nb1"]
    assert any("오늘은 이웃 신청 한도 — 내일 다시 (데런픽)" in ln for ln in got["runs"][1]["last"]["card"].split("\n"))


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "iphone-webkit"])
async def test_logged_out_feed_sends_nothing(bot: DealBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, engine: str) -> None:  # noqa: F811
    got = await _drive(bot, monkeypatch, tmp_path, [nb_row("issue", "nb0", "멘트")], {"me": "", "max_s": 90}, engine)
    assert got["dialogs"] == [] and t1.ev(got, "submit") == [] and not [r for r in got["reqs"] if r["form"].get("a") in ("add", "visit", "done")]
    assert any("로그인" in c or "못 알아봤어요" in c or "내 블로그 화면으로" in c for c in got["card"]), got["card"]
