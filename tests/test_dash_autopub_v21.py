"""하루치 한 번에 v21 (주인 12/27 09:1x 진짜 아이패드 v20 — 글마다 '② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 · 에디터 길 TX:W' "본문 자동이 안돼" ·
"이거 선은 왜 가운데 정렬 안되어있어").

1) kkumi_api.js: execCommand 는 오류를 삼킴 (handleError → SE.launcher.EVENT.ERROR 이벤트) → 그 이벤트 글을 받아 TX 까닭 끝에 붙임 ('TX:W<그때 모형 부품 수><오류 글>').
2) 꾸밈 뺀 다시 넣기(pl)는 style 열쇠를 모두 뺀 맨 모양 (12/22 탭 없이 넣기 v3 가 진짜 아이패드에서 글을 넣은 꼴) — 가운데 문단의 정렬만 남김 (빼면 가운데 점검에 걸려 멈춤) ·
   다시 넣기 전에 커서를 본문 끝으로 (end — focusComponentById).
3) 에디터 길 선 부품 align center · 누름 길(툴바) 선도 긴 선 line1 (autopub API_PATCHES — 짧은 220px 왼쪽 선 대신 · 끈 판은 155cecb v19 그대로)."""
from __future__ import annotations

import json
import re
import subprocess
from urllib.parse import unquote

import pytest
from tests import test_dash_autopub as ta
from tests import test_dash_autopub_v20 as t20
from tests import test_dash_kkumi_v20 as k20
from tests.test_dash_autopub_v19 import TITLE_CUR
from tests.test_dash_kkumi import NODE, _playwright_env

from dealbot.dashboard import autopub

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")
API_SRC = k20.API_JS.read_text(encoding="utf-8")


@needs_node
def test_v21_plain_retry_has_no_style_keys_except_centred_paragraph_align() -> None:
    pl = re.search(r"^const pl = .*;$", API_SRC, re.M).group(0)
    c = {"id": "a", "layout": "default", "@ctype": "text", "value": [
        {"id": "p1", "nodes": [{"id": "n1", "value": "왼쪽", "style": {"@ctype": "nodeStyle", "fontSizeCode": "fs16", "bold": True}, "@ctype": "textNode"}],
         "style": {"@ctype": "paragraphStyle"}, "@ctype": "paragraph"},
        {"id": "p2", "nodes": [{"id": "n2", "value": "가운데", "style": {"@ctype": "nodeStyle", "fontFamily": "nanumuriddalsongeulssi"}, "@ctype": "textNode"}],
         "style": {"@ctype": "paragraphStyle", "align": "center"}, "@ctype": "paragraph"}]}
    out = subprocess.run([NODE, "-e", pl + "; process.stdout.write(JSON.stringify(pl(JSON.parse(process.argv[1]))))", json.dumps(c, ensure_ascii=False)],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert all("style" not in n for p in got["value"] for n in p["nodes"]) and "style" not in got["value"][0], got  # 글자 꾸밈·왼쪽 문단 꾸밈 열쇠 없음 (맨 모양)
    assert got["value"][1]["style"] == {"@ctype": "paragraphStyle", "align": "center"}, got  # 가운데 문단 정렬만
    assert [n["value"] for p in got["value"] for n in p["nodes"]] == ["왼쪽", "가운데"] and got["@ctype"] == "text"
    left = dict(c, value=c["value"][:1])
    out = subprocess.run([NODE, "-e", pl + "; process.stdout.write(JSON.stringify(pl(JSON.parse(process.argv[1]))))", json.dumps(left, ensure_ascii=False)],
                         capture_output=True, text=True, timeout=30)
    assert '"style"' not in out.stdout and "Style" not in out.stdout, out.stdout  # 왼쪽 글은 style 열쇠가 하나도 없음 (탭 없이 넣기 v3 꼴)


def test_v21_sources() -> None:
    assert "align: 'center', '@ctype': 'horizontalLine'" in API_SRC  # 에디터 길 선 부품 가운데
    assert "(end(), !await ap(pl(c)))" in API_SRC  # 다시 넣기 전 커서를 본문 끝으로
    assert "'TX:' + e + cs().length + dg() + (EV.message ?? EV)" in API_SRC and "l.EVENT?.ERROR, q => EV = q" in API_SRC  # v22: 진단 dg 가 부품 수 뒤에
    on, off = autopub.runner(True), autopub.runner(False)
    assert "button[data-value='line1']" in on and "button[data-value='line1']" not in off  # 누름 길 긴 선은 에디터 길 판에만 (끈 판은 v19 그대로)
    assert "const V = 22;" in on and "const V = 19;" in off


# 가짜 에디터: 글 부품을 받지 않고 ERROR 이벤트만 냄 (진짜 SE ONE execCommand 처럼 오류를 삼킴) · 받은 글 부품 몸을 모두 적음
AP = "if (n !== 'appendComponentsCommand') return;"
AP_ERR = (AP + " window.__pls = (window.__pls || []).concat(pl.data.components.filter(c => c['@ctype'] === 'text').map(c => JSON.stringify(c)));"
          " if (window.__txerr && pl.data.components.some(c => c['@ctype'] === 'text' && c.value.some(p => p.nodes.some(x => x.value)))) { (window.__errl || []).forEach(f => f({message: 'boom'})); return; }")
ADD = "isEmptyDocumentContent() {"
ADD_L = "addEventListener(t, f) { if (t === 'se:error') (window.__errl = window.__errl || []).push(f); }, " + ADD
SE_L = "window.SE = {launcher: {_editors: {blogpc001: ed}, COMMAND:"
assert k20.FAKE_SE.count(AP) == 1 and k20.FAKE_SE.count(ADD) == 1 and k20.FAKE_SE.count(SE_L) == 1
FAKE_ERR = k20.FAKE_SE.replace(AP, AP_ERR).replace(ADD, ADD_L).replace(SE_L, "window.SE = {launcher: {_editors: {blogpc001: ed}, EVENT: {ERROR: 'se:error'}, COMMAND:")


def _run(editor: str, posts: list[dict]) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    flow = ta.FLOW.replace("if (u.pathname === '/RabbitWrite.naver') {", "if (u.pathname === '/RabbitWrite.naver') { out.calls = (out.calls || []).concat([await q.frame().evaluate(() => "
                           "({calls: window.__calls || [], pls: window.__pls || [], lines: [...document.querySelectorAll('.se-content .se-horizontalLine')].map(e => e.className)}))]);")
    assert flow.count("window.__pls") == 1
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    out = subprocess.run([NODE, "-e", flow, editor, loader, json.dumps(posts, ensure_ascii=False), json.dumps({"mode": "xhr"})],
                         capture_output=True, text=True, timeout=400, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _with_line(posts: list[dict]) -> list[dict]:
    h = posts[0]["html"]
    assert h.count("<p>첫 글 끝 문단.</p>") == 1
    posts[0]["html"] = h.replace("<p>첫 글 끝 문단.</p>", "<hr><p>첫 글 끝 문단.</p>")
    return posts


@needs_node
def test_v21_swallowed_editor_error_goes_into_the_tx_note_with_component_count_and_retry_is_bare() -> None:
    """에디터가 글 부품을 조용히 안 받고 ERROR 이벤트만 냄 → 꾸밈 뺀 맨 모양으로 한 번 더(커서를 끝으로 먼저) → 그래도 안 됨 → ② 본문 한 번 누름 뒤 붙여넣기 ·
    까닭 'TX:W<부품 수>boom' 이 ② 안내 줄·메모에 · 다시 넣은 글 부품에는 style 열쇠가 없음 · 누름 길 선은 긴 선(line1)."""
    editor = ta._editor().replace("</body></html>", FAKE_ERR.replace("window.__model = [];", "window.__model = []; window.__txerr = 1;")).replace("</body></html>", TITLE_CUR)
    got = _run(editor, _with_line(ta._posts(ta._tomorrow())[:1]))
    assert got["dialogs"] == [] and [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok")], (got["done"], got["bars"][-4:])
    eg = autopub.EG_RE.findall(got["done"][-1]["n"] or "")
    assert any(re.fullmatch(r"TX:W\d+;n=0;x=[01?];b=[-\d.]+boom", x) for x in eg), eg
    assert any(re.search(r"② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 — 그 뒤 손대지 마세요 · 에디터 길 TX:W\d+;n=0;x=[01?];b=[-\d.]+boom$", x) for x in got["bars"]), got["bars"][-4:]
    c = got["calls"][0]
    tx = [x for x in c["pls"] if "첫 글 첫 문단." in x]
    assert len(tx) == 2 and '"style"' in tx[0] and '"style"' not in tx[1], tx  # 첫 넣기는 꾸밈 그대로 · 다시 넣기는 맨 모양
    i = c["calls"].index("appendComponentsCommand")
    assert "focus" in c["calls"][i + 1:], c["calls"]  # 다시 넣기 전에 커서를 끝으로 (focusComponentById)
    a = got["pub"][0]
    assert a["title"] == "첫 글 제목이에요" and a["text"].count("첫 글 첫 문단.") == 1 and a["imgs"] == 1, a


@needs_node
def test_v21_tap_path_rule_is_the_long_line1_line() -> None:
    """에디터 객체가 없는 화면(누름 길 — 툴바로 선): v20 까지는 '구분선 1'(default — 짧은 220px · 왼쪽) · v21 은 '구분선 2'(line1 — 긴 선)."""
    got = _run(ta._editor(se1="real"), _with_line(ta._posts(ta._tomorrow())[:1]))
    assert got["dialogs"] == [] and [d["r"] for d in got["done"]] == ["hold", "ok"], (got["done"], got["bars"][-4:])
    lines = got["calls"][0]["lines"]
    assert len(lines) == 1 and "se-l-line1" in lines[0], lines


@needs_node
def test_v21_editor_path_rule_component_is_centred() -> None:
    got = k20._run(k20.INNER_API, k20.RICH)
    hl = [c for c in got["model"] if c["@ctype"] == "horizontalLine"]
    assert len(hl) == 2 and all(c.get("align") == "center" for c in hl), hl
