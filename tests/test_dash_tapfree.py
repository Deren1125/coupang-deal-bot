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
   v3 (12/22 아이패드 v2 진단 — 화면 신호로는 제목을 못 고름): 옛 누르기 시험은 꺼 둠(OLD = 0 · 옛 모형 시험은 code(old=True) 로 켜서 그대로).
   가짜 에디터 객체 SE.launcher._editors.x (prototype 두 층 · 금지 이름 · getter · COMMAND/OPTION 표): 적기는 읽기만(getter 0 · 부름 0) · prototype 메서드 이름 · 명령 표 값 ·
   허용 이름(setDocumentTitle · execCommand + APPEND_COMPONENTS · 읽기 확인 셋)만 부름 · 금지 이름은 절대 안 부름 · 제목이 엉뚱한 곳이면 본문 전에 멈춤.
   진짜 SE ONE 2.21.0 (공개 정적 파일 · TAPFREE_SE1_CACHE 가 있을 때만): iframe#mainFrame 에서 크롬 · 아이패드 흉내 · 웹킷 아이패드 흉내 모두 제목·본문이 화면과 모형에 들어감.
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


def code(old: bool = False) -> str:
    """책갈피 글 (old=True 면 꺼 둔 옛 누르기 시험(v1·v2)을 켠 판 — 옛 모형 시험만)."""
    c = tapfree.bookmarklet()
    assert c.startswith("javascript:")
    if not old:
        return unquote(c[len("javascript:"):])
    src = tapfree.SRC.read_text(encoding="utf-8")
    assert "const OLD = 0;" in src
    return kkumi.minify(src.replace("const OLD = 0;", "const OLD = 1;", 1), let=True)


def test_bookmarklet_is_small_minified_and_has_no_network_publish_or_editor_rewrites() -> None:
    src = tapfree.SRC.read_text(encoding="utf-8")
    js = code()
    assert js == kkumi.minify(src, let=True) and "/*" not in js and "\n//" not in js
    # v3: 부르지 않는 이름 목록(NO 정규식)에만 save·publish 같은 낱말이 있음 — 그 목록을 빼고 나머지를 검사
    m = re.search(r"\bNO=(/[^\n]*?/i)[,;]", js)
    assert m, "NO 목록 없음"
    for w in ("save", "publish", "submit", "temp", "autosave", "post", "upload", "delete", "destroy", "remove", "clear", "reset", "setdocument(?!title)", "load"):
        assert w in m.group(1), w
    js = js.replace(m.group(1), "/NO/i")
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
    for word in ("setDocumentTitle", "APPEND_COMPONENTS", "getPrototypeOf", "REGION_TYPE", "OLD=0", "isEmptyDocumentContent"):
        assert word in js, word
    assert tapfree.version() >= 3 and tapfree.view()["code"] == tapfree.bookmarklet()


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


def _run(mode: str, pre: dict | None = None, old: bool = True) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    html = FAKE.replace("__OVERLAY__", OVERLAY if mode == "overlay" else "").replace("__MODE__", mode).replace("__PRE__", json.dumps(pre or {}, ensure_ascii=False))
    out = subprocess.run([NODE, "-e", RUN, html, code(old)], capture_output=True, text=True, timeout=180, env=env)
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


@needs_node
def test_v3_default_does_not_run_the_old_tap_attempts() -> None:
    # 옛 누르기 시험은 꺼 둠 (OLD = 0): 에디터 객체가 없는 화면이면 아무것도 넣지 않고 모양만 적음
    r = _run("iframe", old=False)
    assert r["report"].startswith("○ 아무것도 부르거나 넣지 않았어요"), r["report"]
    assert "옛 누르기 끔" in r["report"] and "에디터 못 찾음" not in r["report"] and not r["M"]["ins"] and not r["M"]["title"]


# v3 가짜 에디터 객체 (SE.launcher._editors.x — 공개 SE ONE 2.21.0 모양): prototype 두 층에 메서드 · COMMAND·OPTION 상수 표 · getter 는 읽으면 __getters 가 오름
# 메서드는 부르면 __calls 에 이름이 쌓임 · 금지 이름(save·publish·setDocumentData·destroy …)도 있음 — 절대 불리면 안 됨
API = r"""<!doctype html><html><head><meta charset="utf-8"><title>w</title></head><body>
<div id="tb"><button class="publish_btn__x" onclick="window.__pub=(window.__pub||0)+1">발행</button></div>
<div class="se-wrap" id="wrap"><div class="se-content" contenteditable="true">
<div class="se-component se-documentTitle" id="tc"><div class="se-text-paragraph" id="tp"></div></div>
<div class="se-component se-text" id="bc"><p class="se-text-paragraph" id="bp"></p></div>
</div></div>
<script>
(() => {
const MODE = '__MODE__', PRE = __PRE__;
const M = {title: PRE.title || '', body: PRE.body || '', domTitle: PRE.domTitle || ''};
window.__M = M; window.__calls = []; window.__getters = 0; window.__pub = 0;
const tp = document.getElementById('tp'), bp = document.getElementById('bp');
const esc = s => s.replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'})[c]);
const span = (t, ph) => t ? t.split('\n').map(x => '<span class="__se-node">\ufeff' + esc(x) + '</span>').join('<br>') : '<span class="se-placeholder">' + ph + '</span>';
const draw = () => { tp.innerHTML = span(M.domTitle || M.title, '제목'); bp.innerHTML = span(M.body, '글감과 함께 나의 일상을 기록해보세요!'); };
draw();
setInterval(draw, 1000);
const C = k => window.__calls.push(k);
class Base {
  get [Symbol.toStringTag]() { window.__getters++; return 'Ed'; }
  initialize(a, b) { C('initialize'); }
  destroy() { C('destroy'); }
  _doAction(a, b) { C('_doAction'); }
}
class Editor extends Base {
  get id() { window.__getters++; return 'x'; }
  getDocument() { C('getDocument'); return {}; }
  setDocument(d) { C('setDocument'); }
  focusTitle() { C('focusTitle'); }
  insertCustomData(a, b) { C('insertCustomData'); }
  save() { C('save'); }
  publish() { C('publish'); }
  tempSave() { C('tempSave'); }
  autosave() { C('autosave'); }
  uploadImages(f) { C('uploadImages'); }
  clearAll() { C('clearAll'); }
  resetDocument() { C('resetDocument'); }
  loadDocument(d) { C('loadDocument'); }
  removeComponent(id) { C('removeComponent'); }
}
if (MODE !== 'none') {
  Editor.prototype.getDocumentTitle = function getDocumentTitle() { C('getDocumentTitle'); return M.title; };
  Editor.prototype.getContentText = function getContentText() { C('getContentText'); return M.body; };
  Editor.prototype.isEmptyDocumentContent = function isEmptyDocumentContent() { C('isEmptyDocumentContent'); return !M.body; };
  Editor.prototype.setDocumentTitle = function setDocumentTitle(t) { C('setDocumentTitle'); if (MODE === 'wrong') M.body += t; else M.title += t; draw(); return Promise.resolve(); };
  Editor.prototype.execCommand = function execCommand(n, p) {
    C('execCommand');
    if (n !== 'appendComponentsCommand') return;
    const v = p.data.components[0].value.map(x => x.nodes.map(y => y.value).join('')).join('\n');
    M.body += (M.body ? '\n' : '') + v; draw();
  };
}
const ed = new Editor();
ed._store = {initialized: true, get danger() { window.__getters++; return 1; }};
ed.setDocumentData = function setDocumentData(d) { C('setDocumentData'); };
ed.getDocumentData = function getDocumentData() { C('getDocumentData'); return {}; };
function t() { C('launcher'); }
t._editors = {x: ed};
t._containers = {x: document.getElementById('wrap')};
t.getEditor = function getEditor(id) { C('getEditor'); };
t.launch = function launch(c) { C('launch'); };
t.COMMAND = {COMMON: MODE === 'nobody' ? {INSERT_COMPONENTS: 'insertComponentsCommand'} : {INSERT_COMPONENTS: 'insertComponentsCommand', PREPEND_COMPONENTS: 'prependComponentsCommand', APPEND_COMPONENTS: 'appendComponentsCommand'},
  IMAGE: {INSERT_IMAGES: 'insertImagesCommand', INSERT_IMAGES_TYPE: {FILE: 'file', URL: 'url'}}};
t.OPTION = {REGION_TYPE: {TOP: 'top', BOTTOM: 'bottom', LEVEL: 3}};
window.SE = {launcher: t};
window.SmartEditor = t;
})();
</script></body></html>"""

BLOCKED = {"save", "publish", "tempSave", "autosave", "uploadImages", "clearAll", "resetDocument", "loadDocument", "removeComponent", "destroy",
           "setDocument", "setDocumentData", "initialize", "_doAction", "launch", "launcher", "getEditor", "getDocument", "getDocumentData", "focusTitle", "insertCustomData"}
ALLOWED = {"setDocumentTitle", "execCommand", "getDocumentTitle", "getContentText", "isEmptyDocumentContent"}

RUN_API = r"""
const {chromium} = require('playwright');
(async () => {
  const [html, js] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await (await b.newContext({viewport: {width: 1000, height: 800}})).newPage();
  const out = {errors: []};
  p.on('dialog', async d => { await d.dismiss(); });
  p.on('pageerror', e => out.errors.push(String(e)));
  await p.setContent(html);
  await p.evaluate(js);
  for (let i = 0; i < 120 && !(await p.evaluate(() => window.__tapfreeReport)); i++) await p.waitForTimeout(250);
  Object.assign(out, await p.evaluate(() => ({report: window.__tapfreeReport || '', pub: window.__pub, calls: window.__calls, getters: window.__getters, M: window.__M})));
  await b.close();
  console.log(JSON.stringify(out));
})();
"""


def _api(mode: str, pre: dict | None = None) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    html = API.replace("__MODE__", mode).replace("__PRE__", json.dumps(pre or {}, ensure_ascii=False))
    out = subprocess.run([NODE, "-e", RUN_API, html, code()], capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert r["pub"] == 0 and not r["errors"], r
    assert r["getters"] == 0, r["report"]  # getter 는 한 번도 안 읽음 (Symbol.toStringTag getter 포함)
    assert not set(r["calls"]) & BLOCKED and set(r["calls"]) <= ALLOWED, r["calls"]  # 허용 이름만 · 금지 이름은 절대 안 부름
    return r


@needs_node
def test_v3_editor_api_path_puts_title_and_body_into_the_model_and_screen() -> None:
    r = _api("ok")
    rep = r["report"]
    assert rep.startswith("✓ 제목(setDocumentTitle·모형) · 본문(execCommand appendComponentsCommand·모형)"), rep
    assert r["M"]["title"] == "탭 없이 넣기 시험 (지울 글)" and r["M"]["body"] == "탭 없이 넣기 시험 본문 첫 줄이에요.\n두 번째 줄 — 발행하지 않아요."
    assert r["calls"].count("setDocumentTitle") == 1 and r["calls"].count("execCommand") == 1
    # 적기는 읽기만: 첫 부름은 적기가 끝난 뒤의 읽기 확인 (getDocumentTitle) — 그 앞에 불린 것 없음
    assert r["calls"][:2] == ["getDocumentTitle", "isEmptyDocumentContent"], r["calls"]
    assert r["calls"].index("setDocumentTitle") < r["calls"].index("execCommand")
    assert "SE.launcher._editors.x" in rep and "부름: setDocumentTitle(" in rep and '부름: execCommand("appendComponentsCommand"' in rep
    # 에디터 속 적기: prototype 두 층 메서드 이름/인자 수 · 자기 칸 · getter 는 get
    for want in ("[proto1 fn Editor/0]", "setDocumentTitle:fn/1", "execCommand:fn/2", "save:fn/0", "id:get", "[proto2 fn Base/0]", "destroy:fn/0",
                 " setDocumentData: fn setDocumentData/1", " _store: obj", "  danger: get"):
        assert want in rep, (want, rep)
    # 명령 표는 상수 값까지
    for want in ('INSERT_COMPONENTS = "insertComponentsCommand"', 'APPEND_COMPONENTS = "appendComponentsCommand"', 'INSERT_IMAGES = "insertImagesCommand"',
                 ' FILE = "file"', 'TOP = "top"', "LEVEL = 3", "COMMAND.COMMON:", "OPTION.REGION_TYPE:"):
        assert want in rep, (want, rep)
    bad = rep[rep.index("부르지 않는 이름"):].split("\n")[0]
    for name in ("save", "publish", "tempSave", "autosave", "uploadImages", "clearAll", "resetDocument", "loadDocument", "removeComponent", "destroy", "setDocument", "setDocumentData"):
        assert name in bad, (name, bad)
    assert "setDocumentTitle" not in bad and len(rep[rep.index("— 에디터 속"):rep.index("— 명령 표")]) <= 9000 + 40


@needs_node
def test_v3_no_allow_listed_method_means_nothing_is_called() -> None:
    r = _api("none")
    assert r["report"].startswith("○ 아무것도 부르거나 넣지 않았어요"), r["report"]
    assert r["calls"] == [] and not r["M"]["title"] and not r["M"]["body"]
    assert "제목 길 없음" in r["report"] and "[proto1 fn Editor/0]" in r["report"]


@needs_node
def test_v3_title_landing_elsewhere_stops_before_the_body_call() -> None:
    r = _api("wrong")
    assert r["report"].startswith("✗ 제목: setDocumentTitle 를 불렀는데 본문 1째 줄에 들어갔어요") or \
        r["report"].startswith("✗ 제목: setDocumentTitle 를 불렀는데 본문 1째 줄"), r["report"]
    assert "멈춤 (지운 것 없음)" in r["report"] and "execCommand" not in r["calls"] and r["calls"].count("setDocumentTitle") == 1


@needs_node
def test_v3_without_append_components_only_the_title_is_set() -> None:
    r = _api("nobody")
    assert r["report"].startswith("✗ 제목은 됐는데(setDocumentTitle·모형) 본문 길"), r["report"]
    assert "execCommand" not in r["calls"] and r["M"]["title"] and not r["M"]["body"]


@needs_node
def test_v3_a_draft_in_the_model_is_left_alone_even_if_the_screen_looks_empty() -> None:
    r = _api("ok", {"title": "주인이 쓰던 제목", "domTitle": " "})
    assert "빈 새 글쓰기 화면에서 눌러 주세요" in r["report"], r["report"]
    assert "setDocumentTitle" not in r["calls"] and "execCommand" not in r["calls"] and r["M"]["title"] == "주인이 쓰던 제목"


# 진짜 SE ONE 시험 (주인 12/22 '모의 환경에서 먼저 끝까지'): 공개 정적 파일 editor-static.pstatic.net/e/basic.desktop/2.21.0 (SE.launcher === SmartEditor ·
# _editors.blogpc001 — 주인 아이패드 v2 모양과 같은 줄기)을 빈 로컬 화면의 iframe#mainFrame 에 띄워 책갈피를 그대로 돌림. 로그인·blog.naver.com 없음 ·
# 받는 곳은 editor-static.pstatic.net 하나 (curl 로 받아 TAPFREE_SE1_CACHE 에 둠 — 네이버 파일은 저장소에 넣지 않음) · 설정 요청 platform.editor.naver.com 은 가짜 답 · 그 밖은 막음.
# TAPFREE_SE1_CACHE 가 없으면 건너뜀. 엔진: 크롬 · 크롬 아이패드 흉내 · 웹킷 아이패드 흉내(설치돼 있을 때).
REAL = r"""
const pw = require('playwright'), fs = require('fs'), path = require('path'), cp = require('child_process'), crypto = require('crypto');
const [js, CACHE, engine] = process.argv.slice(1), O = 'http://localhost:8765';
const get = u => { const f = path.join(CACHE, crypto.createHash('sha1').update(u).digest('hex').slice(0, 16)); if (!fs.existsSync(f) && cp.spawnSync('curl', ['-sSf', '-o', f, u], {timeout: 60000}).status !== 0) return null; return f; };
const CT = {'.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.woff2': 'font/woff2', '.svg': 'image/svg+xml'};
(async () => {
  const b = await (engine === 'webkit' ? pw.webkit : pw.chromium).launch();
  const ctx = await b.newContext(engine === 'chromium' ? {locale: 'ko-KR', viewport: {width: 1300, height: 1000}} : {...pw.devices['iPad Pro 11'], locale: 'ko-KR'});
  const top = await ctx.newPage(), out = {errors: [], outside: []};
  top.on('dialog', d => d.dismiss());
  await top.route('**/*', async r => {
    const u = r.request().url();
    if (u === O + '/') return r.fulfill({contentType: 'text/html; charset=utf-8', body: '<!doctype html><meta charset="utf-8"><iframe id="mainFrame" name="mainFrame" src="/PostWriteForm.naver" style="width:100%;height:950px;border:0"></iframe>'});
    if (u.startsWith(O)) return r.fulfill({contentType: 'text/html; charset=utf-8', body: '<!doctype html><meta charset="utf-8"><body style="margin:0"><div id="ed" style="height:900px"></div>'});
    if (/^https?:\/\/platform\.editor\.naver\.com\//.test(u)) return r.fulfill({contentType: 'application/json', headers: {'access-control-allow-origin': O, 'access-control-allow-credentials': 'true'}, body: '{"serviceInfo":{"isInHouse":false}}'});
    if (/^https:\/\/editor-static\.pstatic\.net\//.test(u)) { const f = get(u.split('#')[0]); return f ? r.fulfill({contentType: CT[path.extname(new URL(u).pathname)] || 'application/octet-stream', headers: {'access-control-allow-origin': '*'}, body: fs.readFileSync(f)}) : r.abort(); }
    if (!u.startsWith('blob:') && !u.startsWith('data:')) out.outside.push(new URL(u).host);
    return r.abort();
  });
  await top.goto(O + '/');
  await top.waitForSelector('#mainFrame');
  const f = top.frame({name: 'mainFrame'});
  await f.waitForSelector('#ed');
  f.page().on('pageerror', e => out.errors.push(String(e).slice(0, 200)));
  await f.addScriptTag({url: 'https://editor-static.pstatic.net/e/basic.desktop/2.21.0/se-launcher.js'});
  await f.waitForFunction(() => !!window.SmartEditor, null, {timeout: 60000});
  out.boot = await f.evaluate(async () => { try { await window.SmartEditor.launch({appCode: 'blogpc001', token: 'x', document: null, containerElement: document.getElementById('ed'),
    productConfig: {help: false, documentWidth: 1062, contentStandardWidth: 1062, layoutType: 'embed'}, plugins: {excludeComponents: ['sticker']},
    executers: {imageUpload: async () => [], fileUpload: async () => ({})}}); return ''; } catch (e) { return String(e); } });
  await f.waitForTimeout(2500);
  await f.evaluate(() => { document.querySelectorAll('.se-modal button[class*="close"], .se-popup-close-button').forEach(b => b.click());
    const ed = window.SE.launcher._editors.blogpc001; window.__bad = [];
    for (const k of ['setDocument', 'setDocumentData', 'destroy', 'validate', 'validateAsync', 'focusTitle', 'focusFirstText']) { const o = ed[k]; ed[k] = function () { window.__bad.push(k); return o.apply(this, arguments); }; } });
  await top.evaluate(js);
  for (let i = 0; i < 160 && !(await f.evaluate(() => window.__tapfreeReport)); i++) await f.waitForTimeout(250);
  await f.waitForTimeout(2000);
  Object.assign(out, await f.evaluate(() => { const ed = window.SE.launcher._editors.blogpc001, x = s => (s || '').replace(/\ufeff/g, ''); return {report: window.__tapfreeReport || '', bad: window.__bad,
    mTitle: ed.getDocumentTitle(), mText: ed.getContentText(), ctypes: ed.getDocumentData().document.components.map(c => c['@ctype']),
    dTitle: x(document.querySelector('.se-documentTitle .se-text-paragraph').innerText), dBody: [...document.querySelectorAll('.se-text-paragraph')].filter(p => !p.closest('.se-documentTitle')).map(p => x(p.innerText))}; }));
  await b.close();
  console.log(JSON.stringify(out));
})();
"""


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad", "webkit"])
def test_real_smarteditor_one_takes_title_and_body_through_the_editor_api(engine: str, tmp_path: Path) -> None:
    import os
    cache = os.environ.get("TAPFREE_SE1_CACHE")
    if not cache:
        pytest.skip("TAPFREE_SE1_CACHE 없음 — 진짜 SE ONE 시험은 손으로 켤 때만")
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    if engine == "webkit" and subprocess.run([NODE, "-e", "require('playwright').webkit.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"], env=env, capture_output=True, timeout=60).returncode:
        pytest.skip("웹킷 없음")
    Path(cache).mkdir(parents=True, exist_ok=True)
    out = subprocess.run([NODE, "-e", REAL, code(), cache, engine], capture_output=True, text=True, timeout=240, env=env)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert not r["boot"] and not r["errors"] and set(r["outside"]) <= {"ssl.pstatic.net"}, r  # 막은 것: 에디터가 스스로 부르는 사진 편집기 CSS 뿐
    rep = r["report"]
    assert rep.startswith("✓ 제목(setDocumentTitle·모형) · 본문(execCommand appendComponentsCommand·모형)"), rep
    assert "에디터 프레임 안(mainFrame) · SE.launcher._editors.blogpc001" in rep and r["bad"] == [], r["bad"]
    assert r["mTitle"] == r["dTitle"] == "탭 없이 넣기 시험 (지울 글)"  # 모형 · 화면 모두
    assert r["mText"] == "탭 없이 넣기 시험 본문 첫 줄이에요.\n두 번째 줄 — 발행하지 않아요." and r["dBody"] == ["탭 없이 넣기 시험 본문 첫 줄이에요.", "두 번째 줄 — 발행하지 않아요."]
    assert r["ctypes"] == ["documentTitle", "text"]
    assert ("iPad · " in rep) == (engine != "chromium")
