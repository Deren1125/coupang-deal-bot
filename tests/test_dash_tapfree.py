"""'탭 없이 넣기 시험' 책갈피 (주인 12/22 — 글마다 제목 칸·본문을 손으로 누르지 않게 · 시험판, 하루치 한 번에는 그대로).

1) tapfree.bookmarklet(): static/tapfree.js 를 꾸미기처럼 줄인 javascript: 주소 — new Function 으로 읽힘 · 작음 · 바깥 요청·원격 코드·발행/저장 단추·에디터 글 지우기 없음.
2) 가짜 SE ONE (진짜 크롬 · playwright 가 있을 때만) 세 모양:
   iframe  = 공개 크롬 확장 두 개가 적은 모양 — 글 줄 글자에 좌표 실은 mousedown 이면 그 줄을 고르고(.se-is-selected) 포커스가 숨은 입력 창(iframe)으로 · 그 창 입력을 모형에 넣고 다시 그림
             → 제목·본문 모두 손 없이 (✓) · 발행 0.
   trusted = 아이패드 10/29 기록처럼 스크립트 누름(isTrusted 아님)은 무시 · 커서 없는 편집 칸 붙여넣기는 본문 끝으로 → 엉뚱한 곳(본문)에 한 번 들어가면 바로 멈춤 (두 번 안 넣음) ✗.
   domonly = 숨은 창 없이 화면 편집 칸에만 든 글은 모형에 없어 곧 다시 그려져 사라짐 (11/23 v2·v3) → '들어갔다 사라짐'으로 셈, 됨으로 보지 않음 ✗.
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
    assert tapfree.version() >= 1 and tapfree.view()["code"] == tapfree.bookmarklet()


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
FAKE = r"""<!doctype html><html><head><meta charset="utf-8"><title>w</title></head><body>
<div id="tb"><button class="publish_btn__x" onclick="window.__pub=(window.__pub||0)+1">발행</button></div>
<div class="se-wrap"><div class="se-content" contenteditable="true">
<div class="se-component se-documentTitle" id="tc"><div class="se-text-paragraph" id="tp"></div></div>
<div class="se-component se-text" id="bc"><p class="se-text-paragraph" id="bp"></p></div>
</div></div>
<iframe id="rx" style="position:absolute;left:-9999px;top:0;width:2px;height:2px;border:0"></iframe>
<script>
(() => {
const MODE = '__MODE__', PRE = __PRE__;
const M = {title: PRE.title || '', body: PRE.body || '', sel: null, ins: []};
window.__M = M;
const host = document.querySelector('.se-content'), tc = document.getElementById('tc'), tp = document.getElementById('tp'), bp = document.getElementById('bp');
const esc = s => s.replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'})[c]);
const span = (t, ph) => t ? t.split('\n').map(x => '<span class="__se-node">' + esc(x) + '</span>').join('<br>') : '<span class="se-placeholder">' + ph + '</span>';
const draw = () => { tp.innerHTML = span(M.title, '제목'); bp.innerHTML = span(M.body, '글감과 함께 나의 일상을 기록해보세요!'); tc.className = 'se-component se-documentTitle' + (M.sel === 't' ? ' se-is-selected' : ''); };
draw();
setInterval(draw, 1000);
const put = t => { M.ins.push([M.sel, t]); if (M.sel === 't') M.title += t.split('\n')[0]; else M.body += t; draw(); };
const rd = document.getElementById('rx').contentDocument;
rd.open(); rd.write('<html><body contenteditable="true"></body></html>'); rd.close();
rd.body.addEventListener('input', () => { const t = rd.body.innerText; rd.body.textContent = ''; if (t.trim() && M.sel) put(t.replace(/\n$/, '')); });
rd.body.addEventListener('paste', e => { e.preventDefault(); if (M.sel) put(e.clipboardData.getData('text/plain')); });
document.addEventListener('mousedown', e => {
  if (MODE === 'trusted' && !e.isTrusted) return;
  const t = e.target.closest && e.target.closest('.se-component');
  if (!t) return;
  M.sel = t === tc ? 't' : 'b';
  draw();
  if (MODE === 'iframe') setTimeout(() => rd.body.focus(), 0);
  if (MODE === 'domonly') { const p = M.sel === 't' ? tp : bp, r = document.createRange(); p.innerHTML = '<span>\u200b</span>'; r.selectNodeContents(p.firstChild); r.collapse(false); host.focus(); getSelection().removeAllRanges(); getSelection().addRange(r); }
}, true);
host.addEventListener('paste', e => { e.preventDefault(); if (MODE === 'domonly') return; const t = e.clipboardData.getData('text/plain'); if (!M.sel) { M.sel = 'b'; put(t); M.sel = null; } else put(t); });
})();
</script></body></html>"""

RUN = r"""
const {chromium} = require('playwright');
(async () => {
  const [html, js] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await (await b.newContext({viewport: {width: 1000, height: 800}})).newPage();
  const out = {dialogs: [], errors: []};
  p.on('dialog', async d => { out.dialogs.push(d.message()); await d.dismiss(); });
  p.on('pageerror', e => out.errors.push(String(e)));
  await p.setContent(html);
  await p.evaluate(js);
  for (let i = 0; i < 160 && !(await p.evaluate(() => window.__tapfreeReport)); i++) await p.waitForTimeout(250);
  Object.assign(out, await p.evaluate(() => ({report: window.__tapfreeReport || '', pub: window.__pub || 0, M: window.__M,
    title: document.getElementById('tp').innerText, body: document.getElementById('bp').innerText})));
  await b.close();
  console.log(JSON.stringify(out));
})();
"""


def _run(mode: str, pre: dict | None = None) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    html = FAKE.replace("__MODE__", mode).replace("__PRE__", json.dumps(pre or {}, ensure_ascii=False))
    out = subprocess.run([NODE, "-e", RUN, html, code()], capture_output=True, text=True, timeout=180, env=env)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert r["pub"] == 0 and not r["errors"], r  # 발행 단추는 절대 안 누름
    return r


@needs_node
def test_hidden_input_frame_editor_takes_title_and_body_with_no_taps() -> None:
    r = _run("iframe")
    assert r["report"].startswith("✓ 제목(insertText) · 본문(insertText)"), r["report"]
    assert r["M"]["title"] == "탭 없이 넣기 시험 (지울 글)" and "탭 없이 넣기 시험 본문 첫 줄이에요." in r["M"]["body"]
    assert [s for s, _ in r["M"]["ins"]] == ["t", "b"]  # 제목에 한 번 · 본문에 한 번 (두 번 넣지 않음)
    assert "숨은 창" in r["report"] and "__se-node" in r["report"]


@needs_node
def test_ipad_like_editor_ignoring_scripted_taps_stops_after_one_misplaced_insert() -> None:
    r = _run("trusted")
    assert r["report"].startswith("✗ 제목: hostPaste 로 보냈는데 다른 곳에 들어갔어요"), r["report"]
    assert len(r["M"]["ins"]) == 1 and not r["M"]["title"]  # 한 번 들어가고 바로 멈춤 · 제목 칸은 그대로
    assert "insertText 못 보냄" in r["report"] or "insertText 안 들어감" in r["report"]


@needs_node
def test_text_only_on_screen_and_not_in_the_editor_model_is_not_counted_as_done() -> None:
    r = _run("domonly")
    assert r["report"].startswith("✗ 제목이 어느 길로도 안 들어갔어요"), r["report"]
    assert "들어갔다 사라짐" in r["report"] and not r["M"]["title"] and not r["M"]["ins"]


@needs_node
def test_a_post_already_being_written_is_left_alone() -> None:
    r = _run("iframe", {"title": "주인이 쓰던 제목"})
    assert "빈 새 글쓰기 화면에서 눌러 주세요" in r["report"] and r["M"]["title"] == "주인이 쓰던 제목" and not r["M"]["ins"]
