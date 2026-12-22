"""'탭 없이 넣기 시험' 책갈피 (주인 12/22 — 글마다 제목 칸·본문을 손으로 누르지 않게 · 시험판, 하루치 한 번에는 그대로).

1) tapfree.bookmarklet(): static/tapfree.js 를 꾸미기처럼 줄인 javascript: 주소 — new Function 으로 읽힘 · 작음 · 바깥 요청·원격 코드·발행/저장 단추·에디터 글 지우기 없음.
2) 가짜 SE ONE (진짜 크롬 · playwright 가 있을 때만) 세 모양:
   iframe  = 공개 크롬 확장 두 개가 적은 모양 — 글 줄 글자에 좌표 실은 mousedown 이면 그 줄을 고르고(.se-is-selected) 포커스가 숨은 입력 창(iframe)으로 · 그 창 입력을 모형에 넣고 다시 그림
             → 제목·본문 모두 손 없이 (✓) · 발행 0.
   trusted = 아이패드 10/29 기록처럼 스크립트 누름(isTrusted 아님)은 무시 · 커서 없는 편집 칸 붙여넣기는 본문 끝으로 → 엉뚱한 곳(본문)에 한 번 들어가면 바로 멈춤 (두 번 안 넣음) ✗.
   domonly = 숨은 창 없이 화면 편집 칸에만 든 글은 모형에 없어 곧 다시 그려져 사라짐 (11/23 v2·v3) → '들어갔다 사라짐'으로 셈, 됨으로 보지 않음 ✗.
   v2 (12/22 아이패드 v1 진단 — 숨은 창은 잡혔는데 글이 제목 아닌 곳에):
   overlay = 덮개가 칸을 가려 칸 누르기는 안 먹고 elementFromPoint(제목 진짜 가운데) 로만 → '좌표' 길 ✓.
   touch   = 마우스 신호는 무시하고 터치 신호만 받음 → '터치' 길 ✓.
   stuck   = v1 아이패드 꼴: 숨은 창 포커스는 오는데 모형의 고른 줄이 본문 → 한 번 들어가면 '본문 1째 줄에 들어갔어요'로 바로 멈춤 · 지운 것 없음.
   trusted = 스크립트 누름 무시 → 고름 신호가 없으니 아무것도 넣지 않음.
   모양 적기: 전역 SE · SmartEditor · __se_editor_jsonp 의 이름·종류·함수 이름/인자 수만 세 겹까지 · 함수·getter 를 부르지 않음(__called 0) · 6,000자.
   그리고 쓰던 글이 있으면 아무것도 하지 않음 · 단축어 화면 상태에 tapfree 칸.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from dealbot.dashboard import kkumi, tapfree
from test_dash_kkumi import _playwright_env

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")


def code() -> str:
    c = tapfree.bookmarklet()
    assert c.startswith("javascript:")
    return unquote(c[len("javascript:"):])


def test_bookmarklet_is_small_minified_and_has_no_network_publish_or_editor_rewrites() -> None:
    src = tapfree.SRC.read_text(encoding="utf-8")
    js = code()
    assert js == kkumi.minify(src, let=True) and "/*" not in js and "\n//" not in js
    assert len(tapfree.bookmarklet()) < tapfree.LEN_MAX
    body = tapfree.bookmarklet()[len("javascript:"):]
    assert not set(body) - set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.!~*'();/?:@&=+$,%")
    for bad in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "import(", "eval(", "new Function", "Function(", ".src=", "location=",
                "location.href=", "http://", "https://", "publish", "confirm_btn", "seOnePublish", "RabbitWrite", "save", "임시저장'", "innerHTML", "outerHTML",
                "deleteContents", "execCommand('delete", "execCommand('undo", "localStorage"):
        assert bad not in js, bad
    assert set(re.findall(r"(\w+)\.textContent=", js)) <= {"cp", "msg"}  # 글을 바꾸는 곳은 우리 한 줄·단추뿐 (에디터 글은 안 건드림)
    for word in ("execCommand('insertText'", "beforeinput", "ClipboardEvent('paste'", "se-is-selected", "TouchEvent", "mousedown", "진단 복사", "__tapfreeReport"):
        assert word in js, word
    for word in ("elementFromPoint", "getOwnPropertyDescriptor", "touchstart", "se-is-selected", "모양 (이름·종류만"):
        assert word in js, word
    assert tapfree.version() >= 2 and tapfree.view()["code"] == tapfree.bookmarklet()


@needs_node
def test_bookmarklet_parses_as_a_function(tmp_path: Path) -> None:
    f = tmp_path / "tf.js"
    f.write_text(code(), encoding="utf-8")
    out = subprocess.run([NODE, "-e", "new Function(require('fs').readFileSync(process.argv[1],'utf8'))", str(f)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr


def test_shortcut_page_state_carries_the_trial_card() -> None:
    js = (tapfree.SRC.parent / "shortcut.js").read_text(encoding="utf-8")
    assert "renderTapfreeCard(DATA.tapfree)" in js and "시험 코드 복사" in js
    from dealbot.dashboard import shortcut
    assert "tapfree.view()" in Path(shortcut.__file__).read_text(encoding="utf-8")


# 가짜 SE ONE: 모형 M 이 글을 들고 늘 다시 그림 (화면에만 든 글은 다음 그리기에 사라짐) · 제목·본문 줄 · 발행 단추(누르면 __pub)
# 전역 SE · SmartEditor · __se_editor_jsonp: 함수를 부르거나 getter 를 읽으면 __called 가 올라감 (모양 적기는 읽기만이어야 함)
FAKE = r"""<!doctype html><html><head><meta charset="utf-8"><title>w</title></head><body>
<div id="tb"><button class="publish_btn__x" onclick="window.__pub=(window.__pub||0)+1">발행</button></div>
<div class="se-wrap" style="position:relative"><div class="se-content" contenteditable="true">
<div class="se-component se-documentTitle" id="tc" style="padding:10px"><div class="se-text-paragraph" id="tp"></div></div>
<div class="se-component se-text" id="bc" style="padding:10px"><p class="se-text-paragraph" id="bp"></p></div>
</div>__OVERLAY__</div>
<iframe id="rx" style="position:absolute;left:-9999px;top:0;width:2px;height:2px;border:0"></iframe>
<script>
(() => {
const bump = () => { window.__called = (window.__called || 0) + 1; };
function Editor(a, b) { bump(); }
Editor.prototype.setTitle = function setTitle(t) { bump(); };
const SE = {Editor, version: '9.9', get danger() { bump(); return 1; }, util: {focusTitle: function focusTitle(x) { bump(); }, deep: {deeper: {deepest: {tooDeep: 1}}}}};
SE.self = SE;
for (let i = 0; i < 300; i++) SE['k' + i] = i;
window.SE = SE;
window.SmartEditor = {getEditor: function getEditor(id) { bump(); }, inst: new Editor()};
window.__called = 0;
const jp = [[[1], {7: function (m, e, r) { bump(); }}]];
jp.push = function webpackJsonpCallback(d) { bump(); };
window.__se_editor_jsonp = jp;
})();
(() => {
const MODE = '__MODE__', PRE = __PRE__;
const M = {title: PRE.title || '', body: PRE.body || '', sel: PRE.sel || null, ins: []};
window.__M = M;
const host = document.querySelector('.se-content'), tc = document.getElementById('tc'), bc = document.getElementById('bc'), tp = document.getElementById('tp'), bp = document.getElementById('bp'), ov = document.getElementById('ov');
const esc = s => s.replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'})[c]);
const span = (t, ph) => t ? t.split('\n').map(x => '<span class="__se-node">' + esc(x) + '</span>').join('<br>') : '<span class="se-placeholder">' + ph + '</span>';
const draw = () => { tp.innerHTML = span(M.title, '제목'); bp.innerHTML = span(M.body, '글감과 함께 나의 일상을 기록해보세요!'); tc.className = 'se-component se-documentTitle' + (M.sel === 't' ? ' se-is-selected' : ''); bc.className = 'se-component se-text' + (M.sel === 'b' ? ' se-is-selected' : ''); };
draw();
setInterval(draw, 1000);
const put = t => { M.ins.push([M.sel, t]); if (M.sel === 't') M.title += t.split('\n')[0]; else M.body += t; draw(); };
const rd = document.getElementById('rx').contentDocument;
rd.open(); rd.write('<html><body contenteditable="true"></body></html>'); rd.close();
rd.body.addEventListener('input', () => { const t = rd.body.innerText; rd.body.textContent = ''; if (t.trim() && M.sel) put(t.replace(/\n$/, '')); });
rd.body.addEventListener('paste', e => { e.preventDefault(); if (M.sel) put(e.clipboardData.getData('text/plain')); });
const pick = t => { M.sel = t === tc ? 't' : 'b'; draw(); setTimeout(() => rd.body.focus(), 0); };
document.addEventListener('mousedown', e => {
  if (MODE === 'trusted' && !e.isTrusted) return;
  if (MODE === 'touch') return;
  if (MODE === 'overlay') {
    if (e.target !== ov) return;
    const c = [tc, bc].find(c => { const r = c.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; });
    if (c) pick(c);
    return;
  }
  const t = e.target.closest && e.target.closest('.se-component');
  if (!t) return;
  if (MODE === 'stuck') { M.sel = 'b'; draw(); setTimeout(() => rd.body.focus(), 0); return; }
  M.sel = t === tc ? 't' : 'b';
  draw();
  if (MODE === 'iframe') setTimeout(() => rd.body.focus(), 0);
  if (MODE === 'domonly') { const p = M.sel === 't' ? tp : bp, r = document.createRange(); p.innerHTML = '<span>\u200b</span>'; r.selectNodeContents(p.firstChild); r.collapse(false); host.focus(); getSelection().removeAllRanges(); getSelection().addRange(r); }
}, true);
document.addEventListener('touchstart', e => { if (MODE !== 'touch') return; const t = e.target.closest && e.target.closest('.se-component'); if (t) pick(t); }, true);
host.addEventListener('paste', e => { e.preventDefault(); if (MODE === 'domonly') return; const t = e.clipboardData.getData('text/plain'); if (!M.sel) { M.sel = 'b'; put(t); M.sel = null; } else put(t); });
})();
</script></body></html>"""

OVERLAY = '<div class="se-overlay" id="ov" style="position:absolute;left:0;top:0;right:0;bottom:0;z-index:5"></div>'

RUN = r"""
const {chromium} = require('playwright');
(async () => {
  const [html, js] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await (await b.newContext({viewport: {width: 1000, height: 800}, hasTouch: true})).newPage();
  const out = {dialogs: [], errors: []};
  p.on('dialog', async d => { out.dialogs.push(d.message()); await d.dismiss(); });
  p.on('pageerror', e => out.errors.push(String(e)));
  await p.setContent(html);
  await p.evaluate(js);
  for (let i = 0; i < 160 && !(await p.evaluate(() => window.__tapfreeReport)); i++) await p.waitForTimeout(250);
  Object.assign(out, await p.evaluate(() => ({report: window.__tapfreeReport || '', pub: window.__pub || 0, called: window.__called, M: window.__M,
    title: document.getElementById('tp').innerText, body: document.getElementById('bp').innerText})));
  await b.close();
  console.log(JSON.stringify(out));
})();
"""


def _run(mode: str, pre: dict | None = None) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    html = FAKE.replace("__OVERLAY__", OVERLAY if mode == "overlay" else "").replace("__MODE__", mode).replace("__PRE__", json.dumps(pre or {}, ensure_ascii=False))
    out = subprocess.run([NODE, "-e", RUN, html, code()], capture_output=True, text=True, timeout=180, env=env)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert r["pub"] == 0 and not r["errors"], r  # 발행 단추는 절대 안 누름
    assert r["called"] == 0, r["report"]  # 모양 적기는 에디터 함수·getter 를 부르지 않음
    return r


@needs_node
def test_hidden_input_frame_editor_takes_title_and_body_with_no_taps() -> None:
    r = _run("iframe")
    assert r["report"].startswith("✓ 제목(insertText·칸) · 본문(insertText·칸)"), r["report"]
    assert r["M"]["title"] == "탭 없이 넣기 시험 (지울 글)" and "탭 없이 넣기 시험 본문 첫 줄이에요." in r["M"]["body"]
    assert [s for s, _ in r["M"]["ins"]] == ["t", "b"]  # 제목에 한 번 · 본문에 한 번 (두 번 넣지 않음)
    assert "고름 표시 있음" in r["report"] and "숨은 창" in r["report"] and "__se-node" in r["report"]
    assert re.search(r"제목 칸: DIV(/ce)?\.se-component · 겨눌 곳 SPAN(/ce)?\.se-placeholder", r["report"]), r["report"]
    assert re.search(r"제목 칸: SPAN\.se-placeholder @\d+,\d+", r["report"]), r["report"]  # 진짜 가운데 좌표


@needs_node
def test_overlay_editor_gets_the_tap_through_element_from_point_at_the_title_centre() -> None:
    r = _run("overlay")
    assert r["report"].startswith("✓ 제목(insertText·좌표) · 본문(insertText·좌표)"), r["report"]
    assert re.search(r"제목 칸: SPAN(/ce)?\.se-placeholder @", r["report"]) and "→ 고르지 못해 넣지 않음" in r["report"]  # 칸 누르기는 덮개에 막힘 → 넣지 않음
    assert "제목 좌표: DIV.se-overlay @" in r["report"] and [s for s, _ in r["M"]["ins"]] == ["t", "b"]


@needs_node
def test_touch_only_editor_gets_the_tap_through_touch_events() -> None:
    r = _run("touch")
    assert r["report"].startswith("✓ 제목(insertText·터치) · 본문(insertText·터치)"), r["report"]
    assert "터치 Touch +" in r["report"] and [s for s, _ in r["M"]["ins"]] == ["t", "b"]


@needs_node
def test_ipad_v1_case_receiver_focused_but_model_on_body_stops_and_says_where() -> None:
    # 12/22 아이패드 v1: 숨은 창 BODY/ce 는 잡혔는데 에디터가 고른 줄은 제목이 아님 → 한 번 들어가면 자리를 적고 바로 멈춤
    r = _run("stuck", {"sel": "b"})
    assert r["report"].startswith("✗ 제목: insertText 로 보냈는데 본문 1째 줄에 들어갔어요 — 멈춤 (지운 것 없음)"), r["report"]
    assert "고름 표시 없음" in r["report"] and "숨은 창만 잡힘" in r["report"]
    assert len(r["M"]["ins"]) == 1 and not r["M"]["title"]  # 한 번만 · 제목 칸은 그대로 · 본문 글은 지우지 않음
    assert "탭 없이 넣기 시험 (지울 글)" in r["M"]["body"]


@needs_node
def test_ipad_like_editor_ignoring_scripted_taps_inserts_nothing() -> None:
    r = _run("trusted")
    assert r["report"].startswith("✗ 제목 칸을 고르지 못했어요"), r["report"]
    assert not r["M"]["ins"] and not r["M"]["title"] and "→ 고르지 못해 넣지 않음" in r["report"]


@needs_node
def test_text_only_on_screen_and_not_in_the_editor_model_is_not_counted_as_done() -> None:
    r = _run("domonly")
    assert r["report"].startswith("✗ 제목이 어느 길로도 안 들어갔어요"), r["report"]
    assert "들어갔다 사라짐" in r["report"] and not r["M"]["title"] and not r["M"]["ins"]


@needs_node
def test_a_post_already_being_written_is_left_alone() -> None:
    r = _run("iframe", {"title": "주인이 쓰던 제목"})
    assert "빈 새 글쓰기 화면에서 눌러 주세요" in r["report"] and r["M"]["title"] == "주인이 쓰던 제목" and not r["M"]["ins"]


@needs_node
def test_shape_dump_lists_names_and_types_only_and_is_capped() -> None:
    r = _run("trusted")
    rep = r["report"]
    sh = rep[rep.index("— 모양 (이름·종류만, 부르지 않음) —"):]
    for want in ("위 창 SE: obj", " Editor: fn Editor/2", "setTitle: fn setTitle/1", " danger: get", "  focusTitle: fn focusTitle/1",
                 " self: obj", "(앞에 나옴)", "키 3", "위 창 SmartEditor: obj", " getEditor: fn getEditor/1", "위 창 __se_editor_jsonp: arr",
                 " 길이 1", " push: fn webpackJsonpCallback/1", "   7: fn 7/3"):
        assert want in sh, (want, sh)
    assert "constructor" not in sh and " length:" not in sh  # 빈 prototype · length 잡음은 뺌
    assert "tooDeep" not in sh and "9.9" not in sh  # 세 겹까지 · 값은 적지 않음 (종류만)
    assert len(sh) <= 6000 + 40 and r["called"] == 0
