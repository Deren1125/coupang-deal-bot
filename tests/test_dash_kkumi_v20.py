"""꾸미기 v20 · 하루치 v15 (주인 12/23 — '글이 AI 같고 읽기 힘들다, 드라마·스포츠 팬 블로그처럼' + 탭 없이 넣기 v3 가 진짜 아이패드에서 됨).

1) 조각: Blog-Auto 묶음의 큰 따옴표 소제목(인용구 첫 줄 앞 \\u2061) · 긴 선(표시 줄 \\u2063\\u2061)을 알아봄 (에디터 속 길이 꺼져 있어도 — 그때는 포스트잇·짧은 선).
2) 설정 kkumi_api (기본 켜짐 — 주인 12/27 01:3x '클릭 안하고 한번에' · 끄기 봇 DB kv "0" · 환경 변수 KKUMI_API=0 · 12/26 18:0x~12/27 만 기본 꺼짐): 켜면 static/kkumi_api.js 를 'const API = null;' 자리에 넣어
   글·인용구·선을 execCommand('appendComponentsCommand') 로 SE ONE 부품 JSON 으로 넣음 (글자 꾸밈 → nodeStyle · 가운데 → align).
   꺼져 있으면 책갈피 코드에 에디터 속 길이 없음 (예전 길 그대로 · 하루치 한 번에 50.5KB 안).
3) 하루치 한 번에: 에디터 속 길이 있으면 빈 글에 setDocumentTitle → 제목 칸·본문 누름을 건너뜀 · 안 되면 예전 두 번 누름.
   에디터 속 길을 켠 판은 책갈피 한도(50.5KB)를 넘음 → 연결 탭 책갈피는 옛 길 판 + 안내 · 아이패드 단축어 판(길이 한도 없음)에만 에디터 속 길.
4) 진짜 SE ONE 2.21.0 (TAPFREE_SE1_CACHE 가 있을 때만 — tests/test_dash_tapfree.py 와 같은 모의 화면): 크롬 · 아이패드 흉내 · 웹킷 아이패드 흉내에서
   큰 따옴표 인용구(default)·긴 선(line1)·첫 낱말 fs24 굵게·손글씨 fontFamily·가운데가 모형과 화면에 들어감."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from dealbot.dashboard import autopub, kkumi, shortcut
from tests.test_dash_kkumi import INNER, NODE, RUN, STATIC, _playwright_env

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")
API_JS = STATIC / "kkumi_api.js"


class KV:
    def __init__(self, v: dict | None = None) -> None:
        self.v = dict(v or {})

    def kv_get(self, k):  # noqa: ANN001, ANN201
        return self.v.get(k)

    def kv_set(self, k, v) -> None:  # noqa: ANN001
        self.v[k] = v


def test_on_by_default_since_1227_and_off_switch_keeps_the_old_bookmarklet(monkeypatch: pytest.MonkeyPatch) -> None:
    """주인 12/27 01:3x "그냥 확실하게 최대한 되게 만들어서, 클릭 안하고 한번에 버튼 되게 만들어주라" — 에디터 길(v20 누르지 않는 길) 다시 기본 켜짐.
    끄기: kv "0" · 환경 변수 KKUMI_API=0 (환경 변수가 먼저). 값 없음·다른 값·db 없음·DB 못 읽음 = 켜짐 (12/26 18:0x~12/27 은 기본 꺼짐이었음)."""
    monkeypatch.delenv("KKUMI_API", raising=False)
    assert kkumi.api_on(None) and kkumi.api_on(KV()) and kkumi.api_on(KV({"kkumi_api": "1"})) and kkumi.api_on(KV({"kkumi_api": "yes"}))
    assert not kkumi.api_on(KV({"kkumi_api": "0"}))

    class Broken:
        def kv_get(self, k):  # noqa: ANN001, ANN201
            raise RuntimeError("db")

    assert kkumi.api_on(Broken())  # DB 를 못 읽어도 켜짐 (주인 12/27 — 되게)
    assert kkumi.view(KV())["code"] == kkumi.bookmarklet(True) and "appendComponentsCommand" in unquote(kkumi.view(None)["code"])
    assert kkumi.view(KV({"kkumi_api": "0"}))["code"] == kkumi.bookmarklet()
    off = unquote(kkumi.bookmarklet())
    assert "API=null" in off and "appendComponentsCommand" not in off and "setDocumentTitle" not in off
    on = unquote(kkumi.bookmarklet(True))
    assert "API=null" not in on and "appendComponentsCommand" in on and "quotation_postit" in on and "'line1'" in on
    monkeypatch.setenv("KKUMI_API", "0")
    assert not kkumi.api_on(None) and not kkumi.api_on(KV({"kkumi_api": "1"}))
    monkeypatch.setenv("KKUMI_API", "1")
    assert kkumi.api_on(KV({"kkumi_api": "0"}))
    assert kkumi.version() == 21 and autopub.version() == 25


def test_view_and_ack_follow_the_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KKUMI_API", raising=False)
    db = KV({"kkumi_api": "1"})  # 켠 판 (12/27 부터 기본 — kv "1" 도 켬)
    v = kkumi.view(db)
    assert v["code"] == kkumi.bookmarklet(True) and v["ver"] == kkumi.ver(True) != kkumi.ver() and v["ack"] is False
    assert kkumi.ack(db, kkumi.ver(True)) and not kkumi.is_new(db) and not kkumi.ack(db, kkumi.ver())
    db.v["kkumi_api"] = "0"
    assert kkumi.view(db)["code"] == kkumi.bookmarklet() and kkumi.view(db)["ver"] == kkumi.ver() and kkumi.is_new(db)  # 끄면 예전 길 판 (다시 깔기 알림)


def test_editor_path_never_calls_save_publish_or_set_document() -> None:
    src = API_JS.read_text(encoding="utf-8")
    body = re.sub(r"\A\s*/\*.*?\*/", "", src, count=1, flags=re.S)
    assert not re.search(r"\b(eval|Function)\s*\(|import\(|fetch\(|XMLHttpRequest|\.src\s*=", body)
    calls = set(re.findall(r"\bE\.(\w+)\(", body))
    assert calls == {"execCommand", "focusComponentById", "focusTitle", "getDocumentData", "getDocumentTitle", "getSelection", "isEmptyDocumentContent", "setDocumentTitle"}, calls
    # 부르는 명령은 맨 끝에 붙이기(appendComponentsCommand) · 사진 넣기(에디터 명령 표 IMAGE 의 INSERT_IMAGE_FILES → INSERT_IMAGES — 파일로만 · 하루치 v18: INSERT_IMAGES_TYPE 은 안 봄)
    # v22: 붙이기 이름 AP 는 에디터 명령 표 COMMON.APPEND_COMPONENTS (없으면 AL) — 탭 없이 넣기 v3 처럼 · 명령 관리자는 읽기만 (진단 ;x=)
    assert re.findall(r"execCommand\(([\w.\[\]]+)", body) == ["AP", "IM[k]"] and "const AL = 'appendComponentsCommand';" in body and "AP = C.COMMON?.APPEND_COMPONENTS ?? AL" in body
    assert "_papyrus" not in body and "addEventListener" not in body  # v23: 명령 관리자 진단(;x=)·ERROR 이벤트 글은 뺌 — 1.81.0 에는 _papyrus.get·EVENT.ERROR 가 없음
    assert "for (const k of ['INSERT_IMAGE_FILES', 'INSERT_IMAGES']) if (e && (P ? P == k : IM[k])) {" in body and "k[13] ? {data} : {type: 'file', data}" in body and "data = [{file}]" in body
    assert ".catch(e => b = e); } catch (e) { b = e; }" in body and "const bd = async () => (H ??= !f.h || await f.h() ? 1 : 2) < 2 && (await end(), 1);" in body and "return await bd() ? nImg() > n : 2;" in body  # v18 검수: 오류 글을 남김 · 안 누르면 안 붙임 · 누른 뒤 커서를 다시 끝으로 (v19: 그 누름 bd 는 글 조각 붙여넣기와 같이 씀)
    assert "return ok || /xt|qu/.test(p.k) && T && (H ? 0 : R.notes.push('에디터 길 ' + Y), await bd() ? L && L() : R.bad.push('글 안 들어감: ' + Y));" in body  # v19: 누름 없는 길에서 글 조각을 붙여넣기로 돌리기 전에 본문 한 번 누름 (안 누르면 안 붙임) · v20 검수: 누른 뒤 늦게 들어왔으면(L) 안 붙임
    assert "const e = seek() && await end()," in body and "if (!e && !T) return !1;" in body and "Y = e ? 'IMP' : 'IMP E';" in body  # v18 검수 2: 커서를 끝에 못 둬도 누름 없는 길은 까닭 'IMP E' → 본문 누름 → 붙여넣기
    assert "INSERT_IMAGES_TYPE" not in re.sub(r"//[^\n]*", "", body) and "INSERT_IMAGE_URLS" not in body and ".URL" not in body and "'url'" not in body  # 주소로 넣는 사진 길은 안 씀
    assert "'@ctype': 'image'" not in body and '"image"' not in body  # 사진 부품 JSON 을 직접 만들지 않음 (네이버 업로더를 거치지 않은 사진 금지)
    assert not re.search(r"setDocument(Data)?\(|save|publish|submit|delete|remove", body.replace("setDocumentTitle", "")), "금지 이름"
    assert kkumi.source().count(kkumi.API_SLOT) == 1


@needs_node
def test_both_builds_parse() -> None:
    for api in (False, True):
        c = unquote(kkumi.bookmarklet(api)[len("javascript:"):])
        out = subprocess.run([NODE, "-e", "new Function(process.argv[1]);", c], capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, (api, out.stderr[:300])
    assert subprocess.run([NODE, "--check", str(API_JS)], capture_output=True).returncode == 0
    r = autopub.runner(True)
    out = subprocess.run([NODE, "-e", "new Function('return (' + process.argv[1] + ')');", r], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[:300]


def test_autopub_with_the_editor_path_fits_the_bookmark_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """v16 (주인 12/24): 에디터 속 길을 켠 '하루치 한 번에'가 책갈피 한도(50.5KB) 안 — 이름 줄이기(jsmangle)·한글 글자 표. 연결 탭 책갈피가 곧 에디터 속 길 판."""
    monkeypatch.delenv("KKUMI_API", raising=False)
    off = autopub.bookmarklet("https://x.example/dashboard/api/autopub", "k")
    on = autopub.bookmarklet("https://x.example/dashboard/api/autopub", "k", True)
    assert len(off) < len(on) <= autopub.LEN_MAX == 50500, (len(off), len(on))
    assert "appendComponentsCommand" not in unquote(off) and "appendComponentsCommand" in unquote(on) and "INSERT_IMAGES" in unquote(on)
    db = KV({autopub.KV_SECRET: "ab" * 32, "kkumi_api": "1"})  # 켠 판 (12/27 부터 기본 — kv "1" 도 켬)
    # 진짜 대시보드 주소 길이(40자 남짓)·열쇠(43자)로도 한도 안 + 다음 고침 자리 150자
    v = autopub.view(db, "https://dash-abcdefghij.example-domain.co.kr")
    assert v["len"] <= autopub.LEN_MAX - 150 and "appendComponentsCommand" in unquote(v["code"]) and "단축어 판에만" not in v["note"], v["len"]
    db.v["kkumi_api"] = "0"
    v0 = autopub.view(db, "https://dash-abcdefghij.example-domain.co.kr")
    assert "appendComponentsCommand" not in unquote(v0["code"]) and v0["len"] < v["len"]
    del db.v["kkumi_api"]  # 12/27: 값이 없으면 켜짐 = 에디터 길 판 (하루치 기본 · 주인 '클릭 안하고 한번에')
    assert autopub.view(db, "https://dash-abcdefghij.example-domain.co.kr")["code"] == v["code"]
    b = shortcut.build_shortcut_script("https://x.example", autopub_key="a", seoi_key="b", stat_key="c", post_audit_key="d", api=True)
    s = json.dumps(b, ensure_ascii=False)
    assert "appendComponentsCommand" in s and "setDocumentTitle" in s
    b0 = shortcut.build_shortcut_script("https://x.example", autopub_key="a", seoi_key="b", stat_key="c", post_audit_key="d")
    assert "appendComponentsCommand" not in json.dumps(b0, ensure_ascii=False)
    js = autopub.runner(True)
    assert "const C = k.API && body0 && !tt(), A = C && await k.API.t(it.title);" in js and "if (k.API) k.API.o = !DIR;" in js and "return A ? (k.API.h = tap, A) : tap();" in js
    # 한도를 넘는 판이 다시 생기면: 연결 탭은 예전 길 판 + 안내 (안전망 그대로)
    monkeypatch.setattr(autopub, "LEN_MAX", len(v0["code"]) + 10)
    db.v["kkumi_api"] = "1"
    v2 = autopub.view(db, "https://dash-abcdefghij.example-domain.co.kr")
    assert "appendComponentsCommand" not in unquote(v2["code"]) and "단축어 판에만" in v2["note"]


# ---------------------------------------------------------------- 가짜 에디터 객체 (SE.launcher._editors.blogpc001)
# 진짜 SE ONE 2.21.0 처럼 (12/24 모의 화면에서 본 대로): appendComponentsCommand 는 맨 끝에 붙이고 부품 id 는 새로 매김 · 커서는 붙인 글 끝 ·
# 빈 글을 붙이면 앞 글에 합쳐져 사라짐(커서만 끝으로) / 사진·선·인용구 뒤면 빈 글 칸 · 맨 끝 빈 글 칸은 다음에 붙는 것이 차지 · 빈 본문에는 빈 글 칸 하나 ·
# focusComponentById 는 그 부품 처음에 커서 · 사진 넣기 명령(SE.launcher.COMMAND.IMAGE — window.__noimg 면 명령 표 없음)은 커서 자리(맨 끝)에 올린 사진.
FAKE_SE = r"""<script>
window.__model = []; window.__calls = [];
(() => {
let sel = null, nid = 0;
const E0 = {'@ctype': 'text', id: 'SE-e0', layout: 'default', value: [{id: 'SE-e0p', nodes: [{id: 'SE-e0n', value: ''}], style: {}}]}, els = new Map();
const emptyT = c => c['@ctype'] === 'text' && c.value.every(p => p.nodes.every(x => !x.value));
const endOf = c => { const p = c.value && c.value[c.value.length - 1], x = p && p.nodes[p.nodes.length - 1]; return {compId: c.id, nodeId: x ? x.id : null, offset: x ? x.value.length : 1}; };
const dropTail = () => { const l = __model[__model.length - 1]; if (l && emptyT(l)) __model.pop(); };
const first = () => { const f = C.querySelector('.se-component.se-text'); if (f && C.children.length === 1 && f.querySelector('.se-placeholder')) f.remove(); };
const ed = {
  execCommand(n, pl) { __calls.push(n); if (window.__broken) throw new Error('x');
    // 사진 명령 (window.__im — 하루치 v18): '' 옛 표 (INSERT_IMAGES + INSERT_IMAGES_TYPE · insertImagesCommand {type:'file'} 만 앎) ·
    //   'real' 12/26 진짜 아이패드 표 (INSERT_IMAGES · INSERT_IMAGE_FILES · INSERT_IMAGE_URLS — INSERT_IMAGES_TYPE 없음): insertImagesByFileCommand {data:[{file}]} 가 됨 ·
    //   'images' 같은 표인데 ByFile 은 거절(Promise reject) · insertImagesCommand {type:'file'} 만 됨 · 'none' ByFile 은 조용히 아무 일 없음 · insertImagesCommand 는 던짐 (→ 그 사진만 붙여넣기)
    //   'late' (v18 검수): ByFile 이 첫 장은 되고 둘째 장부터 던짐 (기억한 명령이 나중에 안 됨 → 그때 본문 한 번 누름 부탁 뒤 붙여넣기)
    const im = window.__im || '', by = n === 'insertImagesByFileCommand';
    if (by && im === 'late' && (window.__nby = (window.__nby || 0) + 1) > 1) throw new Error('late fail');
    if (by && (!im || im === 'none')) return;
    if (by && im === 'images') return Promise.reject(new Error('no'));
    if (n === 'insertImagesCommand' && im === 'none') throw new Error('Please, Input data type');
    if (by || n === 'insertImagesCommand') { if ((by ? 'type' in pl : pl.type !== 'file') || !(pl.data[0].file instanceof File)) throw new Error('bad payload');
      dropTail(); first(); const c = {'@ctype': 'image', id: 'SE-n' + ++nid}, el = add(comp('se-image', '<img src="data:image/svg+xml;base64,PHN2">'));
      setTimeout(() => { el.querySelector('img').src = 'https://blogfiles.pstatic.net/up.jpg'; }, 300); __model.push(c); sel = {compId: c.id, nodeId: null, offset: 1}; return; }
    if (n !== 'appendComponentsCommand') return;
    for (const c0 of pl.data.components) { const c = JSON.parse(JSON.stringify(c0)), l = __model[__model.length - 1]; c.id = 'SE-n' + ++nid;
      (c.value || []).forEach(p => { p.id = 'SE-p' + ++nid; p.nodes.forEach(x => { x.id = 'SE-x' + ++nid; }); });
      if (emptyT(c)) { if (!l) sel = {compId: E0.id, nodeId: 'SE-e0n', offset: 0}; else if (l['@ctype'] === 'text') sel = endOf(l); else { __model.push(c); sel = {compId: c.id, nodeId: c.value[0].nodes[0].id, offset: 0}; } continue; }
      dropTail(); first(); __model.push(c); sel = endOf(c);
      const t = c['@ctype'], ps = (c.value || []).map(p => '<p class="se-text-paragraph">' + p.nodes.map(x => '<span>\ufeff' + x.value + '</span>').join('') + '</p>').join('');
      const al = (c.value || []).some(p => (p.style || {}).align === 'center') ? 'center' : 'left';  // v21: 꾸밈 뺀 다시 넣기는 style 열쇠가 없을 수 있음 (맨 모양)
      add(comp(t === 'text' ? 'se-text' : t === 'quotation' ? 'se-quotation se-l-' + c.layout : 'se-horizontalLine se-l-' + c.layout,
        '<div class="se-section se-section-align-' + al + '">' + (t === 'horizontalLine' ? '<hr>' : ps) + '</div>')); } },
  getDocumentData() { return {document: {components: [{'@ctype': 'documentTitle', id: 'SE-t'}, ...(__model.length ? __model : [E0])]}}; },
  getSelection() { if (window.__selx) throw new Error('sel'); return {focus: sel || {compId: E0.id, nodeId: 'SE-e0n', offset: 0}}; },
  getDocumentTitle() { return window.__title || ''; },
  setDocumentTitle(t) { window.__title = t; document.querySelector('.se-documentTitle p').textContent = t; },
  isEmptyDocumentContent() { return !__model.length; },
  focusComponentById(i) { __calls.push('focus'); if (window.__fcx) throw new Error('fc'); sel = {compId: i, nodeId: null, offset: 0}; if (typeof wbFocus !== 'undefined') wbFocus = 'body'; },
  focusTitle() { __calls.push('focusTitle'); sel = {compId: 'SE-t', nodeId: null, offset: 0}; if (typeof wbFocus !== 'undefined') wbFocus = 'title'; },
  setDocumentData() { __calls.push('setDocumentData'); }, };
window.SE = {launcher: {_editors: {blogpc001: ed}, COMMAND: window.__noimg ? undefined : {IMAGE: window.__im
  ? {INSERT_IMAGES: 'insertImagesCommand', INSERT_IMAGE_FILES: 'insertImagesByFileCommand', INSERT_IMAGE_URLS: 'insertImagesByUrlCommand'}
  : {INSERT_IMAGES: 'insertImagesCommand', INSERT_IMAGES_TYPE: {FILE: 'file', URL: 'url'}}}}};
})();
</script></body></html>"""
INNER_API = INNER.replace("</script></body></html>", "</script>" + FAKE_SE.replace("</body></html>", "") + "</body></html>")
API_RUN = RUN.replace("out.tags =", "out.model = await frame.evaluate(() => window.__model); out.calls = await frame.evaluate(() => window.__calls); out.tags =")
RICH = ('<p style="text-align:center;font-size:16px">첫 문단이에요.</p>'
        '<blockquote><p style="text-align:center">\u2061<span style="font-size:19px"><b>「100일의 거짓말」 정보</b></span></p></blockquote><p>\u2063\u2061</p>'
        '<p style="text-align:center;font-size:16px"><span style="font-size:24px"><b>하…</b></span> 이번 화는 <b>진짜 길었다</b>.</p>'
        '<p style="text-align:center;font-size:13px;font-family:se-nanumuriddalsongeulssi,우리딸손글씨,cursive"><span class="se-ff-nanumuriddalsongeulssi">(플리스가 이렇게 쓰이기 있나요 하..)</span></p>'
        '<p style="text-align:center;font-size:13px"><span style="color:#999999">"그리웠어. 정말 많이."</span>&nbsp;</p>'
        '<p>\u2063</p><blockquote><p>포스트잇 글이에요.</p></blockquote>'
        '<p style="text-align:center">끝 문단 <span style="background-color:#ffe3c8">형광</span>이에요.</p>')


def _run(inner: str, pasted: str, api: bool = True) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    out = subprocess.run([NODE, "-e", API_RUN, inner, unquote(kkumi.bookmarklet(api)[len("javascript:"):]), pasted],
                         capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_editor_path_builds_se_one_components() -> None:
    got = _run(INNER_API, RICH)
    assert got["alert"].startswith("모두 됐어요") and "구분선 2/2 · 포스트잇 2/2" in got["alert"], got["alert"]
    assert "차례: 글 인용구 선 글 선 포스트잇 글" in got["alert"], got["alert"]
    m = got["model"]
    assert [c["@ctype"] + ":" + c["layout"] for c in m] == ["text:default", "quotation:default", "horizontalLine:line1", "text:default",
                                                            "horizontalLine:default", "quotation:quotation_postit", "text:default"]
    head = m[1]["value"][0]
    assert head["nodes"][0]["value"] == "「100일의 거짓말」 정보" and head["nodes"][0]["style"] == {"@ctype": "nodeStyle", "bold": True, "fontSizeCode": "fs19"}
    ps = m[3]["value"]
    assert [(n["value"], {k: v for k, v in n["style"].items() if k != "@ctype"}) for n in ps[0]["nodes"]] == [
        ("하…", {"bold": True, "fontSizeCode": "fs24"}), (" 이번 화는 ", {"fontSizeCode": "fs16"}), ("진짜 길었다", {"bold": True, "fontSizeCode": "fs16"}), (".", {"fontSizeCode": "fs16"})]
    assert ps[1]["nodes"][0]["style"] == {"@ctype": "nodeStyle", "fontSizeCode": "fs13", "fontFamily": "nanumuriddalsongeulssi"}
    assert ps[2]["nodes"][0] | {"id": ""} == {"id": "", "value": "\"그리웠어. 정말 많이.\"", "style": {"@ctype": "nodeStyle", "fontColor": "#999999", "fontSizeCode": "fs13"}, "@ctype": "textNode"}
    assert all(p["style"].get("align") == "center" for p in ps)
    assert m[6]["value"][0]["nodes"][1]["style"]["backgroundColor"] == "#ffe3c8"
    # setDocumentData 등은 부르지 않음 (사진·카드가 없으면 커서 옮김도 없음) · v22: 가운데 글이라 끝에 제목 가운데 — 에디터 커서를 제목으로(focusTitle) 옮긴 뒤 도구줄 가운데
    assert set(got["calls"]) == {"appendComponentsCommand", "focusTitle"} and got["calls"][-1] == "focusTitle" and got["calls"].count("focusTitle") <= 3
    assert "\u2061" not in json.dumps(m, ensure_ascii=False)


def test_editor_path_falls_back_to_paste_when_the_editor_refuses() -> None:
    got = _run(INNER_API.replace("window.__model = [];", "window.__model = []; window.__broken = 1;"), RICH)
    assert got["model"] == [] and got["alert"].startswith("모두 됐어요"), got["alert"]  # 예전 붙여넣기·툴바 길로 끝까지
    assert "차례: 글 포스트잇 선 글 선 포스트잇 글" in got["alert"], got["alert"]  # 큰 따옴표 소제목은 포스트잇으로 (옛 길)
    assert "\u2061" not in json.dumps(got["comps"], ensure_ascii=False), got["comps"]  # 표시 글자는 포스트잇 글에 안 남음 (12/23 검수)


def test_without_the_flag_markers_still_mean_quote_and_line() -> None:
    got = _run(INNER_API, RICH, api=False)
    assert got["model"] == [] and got["calls"] == [] and got["alert"].startswith("모두 됐어요"), got["alert"]
    assert "구분선 2/2 · 포스트잇 2/2" in got["alert"] and "차례: 글 포스트잇 선 글 선 포스트잇 글" in got["alert"], got["alert"]
    assert "\u2061" not in json.dumps(got["comps"], ensure_ascii=False), got["comps"]  # 표시 글자는 포스트잇 글에 안 남음 (12/23 검수)


# ---------------------------------------------------------------- 진짜 SE ONE 2.21.0 (손으로 켤 때만)
REAL = (Path(__file__).with_name("test_dash_tapfree.py").read_text(encoding="utf-8").split('REAL = r"""', 1)[1].split('"""', 1)[0])
REAL_KK = (REAL.replace("const [js, CACHE, engine] = process.argv.slice(1)", "const [js, CACHE, engine, pasted] = process.argv.slice(1)")
           .replace("  await top.evaluate(js);\n",
                    "  await top.evaluate(c => { setTimeout(() => (0, eval)(c), 0); }, js);\n"
                    "  await f.waitForSelector('[aria-label=\"여기에 붙여넣기\"]');\n"
                    "  await f.evaluate(h => { const b = document.querySelector('[aria-label=\"여기에 붙여넣기\"]'), dt = new DataTransfer(); dt.setData('text/html', h); dt.setData('text/plain', '');"
                    " b.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: dt})); }, pasted);\n")
           .replace("!(await f.evaluate(() => window.__tapfreeReport))", "!(await f.evaluate(() => window.__kkumiReport && window.__kkumiReport.done >= window.__kkumiReport.pieces))")
           .replace("return {report: window.__tapfreeReport || '',",
                    "const R = window.__kkumiReport, cs = ed.getDocumentData().document.components; return {R: {done: R.done, pieces: R.pieces, want: R.want, bad: R.bad, api: R.api, lines: R.lines, quotes: R.quotes},"
                    " comps: cs.map(c => [c['@ctype'], c.layout || '', (c.value || []).map(p => [p.style.align || '', p.nodes.map(n => [n.value, n.style])])]),"
                    " dom: [...document.querySelectorAll('.se-component')].filter(c => !c.closest('.se-documentTitle')).map(c => (c.className.match(/se-(text|quotation|horizontalLine)\\b/) || ['', ''])[1] + ':' + (c.className.match(/se-l-\\S+/) || [''])[0]),"
                    " spans: [...document.querySelectorAll('.se-component.se-text span.__se-node')].map(s => s.className.replace('__se-node ', '') + '|' + getComputedStyle(s).fontSize + '|' + (s.querySelector('b') ? 'b' : '')).filter(x => /fs24|uriddal/.test(x)),"))


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad", "webkit"])
def test_real_smarteditor_one_takes_the_rich_blocks_through_append_components(engine: str) -> None:
    cache = os.environ.get("TAPFREE_SE1_CACHE")
    if not cache:
        pytest.skip("TAPFREE_SE1_CACHE 없음 — 진짜 SE ONE 시험은 손으로 켤 때만")
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    if engine == "webkit" and subprocess.run([NODE, "-e", "require('playwright').webkit.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"], env=env, capture_output=True, timeout=60).returncode:
        pytest.skip("웹킷 없음")
    Path(cache).mkdir(parents=True, exist_ok=True)
    code = unquote(kkumi.bookmarklet(True)[len("javascript:"):])
    out = subprocess.run([NODE, "-e", REAL_KK, code, cache, engine, RICH], capture_output=True, text=True, timeout=300, env=env)
    assert out.returncode == 0, out.stderr[-2000:]
    r = json.loads(out.stdout)
    assert not r["boot"] and set(r["outside"]) <= {"ssl.pstatic.net"} and r["bad"] == [], r
    R = r["R"]
    assert R["done"] == R["pieces"] and R["api"] == R["pieces"] and not R["bad"] and R["quotes"] == [2, 2] and R["lines"] == [2, 2], R
    kinds = [(c[0], c[1]) for c in r["comps"]]
    assert kinds == [("documentTitle", "default"), ("text", "default"), ("quotation", "default"), ("horizontalLine", "line1"), ("text", "default"),
                     ("horizontalLine", "default"), ("quotation", "quotation_postit"), ("text", "default")], kinds
    assert r["dom"] == ["text:se-l-default", "quotation:se-l-default", "horizontalLine:se-l-line1", "text:se-l-default", "horizontalLine:se-l-default",
                        "quotation:se-l-quotation_postit", "text:se-l-default"], r["dom"]
    styles = {n[0]: n[1] for c in r["comps"] for p in c[2] for n in p[1]}
    assert styles["하…"] == {"@ctype": "nodeStyle", "bold": True, "fontSizeCode": "fs24"} and styles["「100일의 거짓말」 정보"]["bold"] is True
    assert styles["(플리스가 이렇게 쓰이기 있나요 하..)"]["fontFamily"] == "nanumuriddalsongeulssi"
    assert any(s.startswith("se-fs24") and s.endswith("|24px|b") for s in r["spans"]) and any("se-ff-nanumuriddalsongeulssi" in s and "|13px|" in s for s in r["spans"]), r["spans"]
    assert all(p[0] == "center" for c in r["comps"] if c[0] == "text" for p in c[2])


# ---------------------------------------------------------------- 하루치 한 번에 + 에디터 속 길 (가짜 글쓰기 화면 + 가짜 에디터 객체)
def _flow_api(posts: list[dict], **opt) -> dict:  # noqa: ANN003
    from tests import test_dash_autopub as ta
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    editor = ta._editor().replace("</body></html>", FAKE_SE)
    out = subprocess.run([NODE, "-e", ta.FLOW, editor, loader, json.dumps(posts, ensure_ascii=False), json.dumps({"mode": "xhr", **opt})],
                         capture_output=True, text=True, timeout=300, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_autopub_with_the_editor_path_needs_no_title_or_body_tap_and_keeps_every_check() -> None:
    from tests import test_dash_autopub as ta
    when = ta._tomorrow()
    posts = ta._posts(when)
    posts[1]["html"] = RICH + posts[1]["html"]
    got = _flow_api(posts)
    assert got["dialogs"] == [], got
    assert [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok"), ("rsv:issue:12", "hold"), ("rsv:issue:12", "ok")], (got["done"], got["bars"][-6:])
    a, b = got["pub"]
    assert a["title"] == "첫 글 제목이에요" and a["imgs"] == 1 and "첫 글 끝 문단." in a["text"] and "첫 글 제목" not in a["text"]
    assert a["tags"].split() == ["#아일릿", "#키링"] and a["cat"] == "셀럽 소식" and "수수료를 받을 수" in a["text"]
    assert b["title"] == "둘째 글 제목" and "「100일의 거짓말」 정보" in b["text"] and "둘째 글 끝 문단." in b["text"] and b["book"] is True
    assert not any("제목 칸을 한 번 눌러" in x or "본문을 한 번 눌러" in x for x in got["bars"]), [x for x in got["bars"] if "눌러" in x]  # 누름 부탁 없음
    # v21: 사진은 에디터 사진 넣기 명령으로 (붙여넣기 없이) — 제목 뒤 커서를 본문 맨 끝으로 옮긴 뒤


def _photo_run(setup: str, photos: int = 1) -> dict:
    """글 한 편(사진 photos 장)을 에디터 속 길 판 하루치로 — 가짜 에디터의 사진 명령 표·동작은 setup (window.__im · __noimg). calls = 발행 때까지 에디터가 받은 부름."""
    from tests import test_dash_autopub as ta
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    flow = ta.FLOW.replace("if (u.pathname === '/RabbitWrite.naver') {", "if (u.pathname === '/RabbitWrite.naver') { out.calls = (out.calls || []).concat([await q.frame().evaluate(() => window.__calls)]);")
    assert flow.count("window.__calls") == 1
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    posts = ta._posts(ta._tomorrow())[:1]
    if photos == 2:
        posts[0]["photos"] = 2
        posts[0]["html"] = posts[0]["html"].replace("<p>첫 글 끝 문단.</p>", '<p>가운데 문단.</p><p><img src="https://dash.test/media/blog_issue_11_2_abcdef34.jpg"></p><p>첫 글 끝 문단.</p>')
        assert posts[0]["html"].count("<img") == 2
    if "__fcx" in setup:  # 사진을 인용구 바로 뒤로 — end() 가 빈 글을 붙이고 focusComponentById 를 부르는 자리
        img = '<p><img src="https://dash.test/media/blog_issue_11_1_abcdef12.jpg"></p>'
        q = "<blockquote><p>포스트잇 한 줄</p></blockquote>"
        assert img + q in posts[0]["html"]
        posts[0]["html"] = posts[0]["html"].replace(img + q, q + img)
    editor = ta._editor().replace("</body></html>", FAKE_SE.replace("window.__model = [];", "window.__model = []; " + setup))
    out = subprocess.run([NODE, "-e", flow, editor, loader, json.dumps(posts, ensure_ascii=False), json.dumps({"mode": "xhr"})],
                         capture_output=True, text=True, timeout=300, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    got["calls"] = got["calls"][0] if got.get("calls") else []
    return got


# (가짜 에디터 설정, 사진 장수, ByFile 부른 횟수, insertImagesCommand 부른 횟수, 메모의 사진 길, 본문 누름 부탁 횟수)
PHOTO_PATHS = [
    ("", 1, 0, 1, "IMAGES", 0),                          # 옛 표 (INSERT_IMAGES + INSERT_IMAGES_TYPE · INSERT_IMAGE_FILES 열쇠 없음) — v21 그대로 insertImagesCommand type file
    ("window.__im = 'real';", 2, 2, 0, "IMAGE_FILES", 0),   # 12/26 진짜 아이패드 표 (INSERT_IMAGES_TYPE 없음) — 두 장 모두 insertImagesByFileCommand {data:[{file}]}
    ("window.__im = 'images';", 2, 1, 2, "IMAGES", 0),      # ByFile 이 거절 → 바로 insertImagesCommand {type:'file'} (둘째 장은 ByFile 을 다시 안 부름)
    ("window.__im = 'none';", 2, 1, 1, "IMP F:0 I:Please, Input data type", 1),      # ByFile 은 조용히 아무 일 없음(10초 봄) · insertImagesCommand 는 던짐 → 본문 한 번 누름 부탁 뒤 그 사진만 파일 붙여넣기 · 둘째 장은 명령도 누름 부탁도 없이 붙여넣기
    ("window.__noimg = 1;", 1, 0, 0, "IMP", 1),
    # v18 검수 2: 커서를 본문 끝에 못 둠 (진짜 기기에서 안 돌아 본 getSelection·focusComponentById 가 던짐) — 명령 없이 까닭 'IMP E' · 본문 한 번 누름 → 두 장 모두 붙여넣기 (예전: 사진 0/2 '사진 안 들어감')
    ("window.__im = 'real'; window.__selx = 1;", 2, 0, 0, "IMP E", 1),
    ("window.__im = 'real'; window.__fcx = 1;", 1, 0, 0, "IMP E", 1),        # 사진 명령 표가 아예 없음 — 그래도 제목·글은 에디터 길 · 사진만 (본문 한 번 누른 뒤) 붙여넣기
]


@needs_node
@pytest.mark.parametrize(("setup", "photos", "by_file", "by_cmd", "path", "taps"), PHOTO_PATHS)
def test_v18_title_and_body_take_the_editor_path_whatever_the_image_command_table_is(setup: str, photos: int, by_file: int, by_cmd: int, path: str, taps: int) -> None:
    """v18 (주인 12/26 03:04 진짜 아이패드 v17 — '① 제목 칸을 한 번 눌러 주세요 · 에디터 길 IM:INSERT_IMAGES,INSERT_IMAGE_FILES,INSERT_IMAGE_URLS'):
    진짜 에디터의 COMMAND.IMAGE 에는 INSERT_IMAGES_TYPE 이 없음 — v17 은 그 열쇠가 없다고 글 전체를 예전 두 번 누름으로 돌렸음.
    이제 사진 명령 표가 어떻든 제목·글은 에디터 길 (① 제목 칸 누름 부탁 없음) · 사진은 장마다 INSERT_IMAGE_FILES → INSERT_IMAGES → (안 들어가면 그 사진만) 파일 붙여넣기 —
    붙여넣기로 갈 때만 그 글에서 한 번 '② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 · 에디터 길 IMP …' (v18 검수 — 까닭도 그 줄에) (누른 적 없는 화면의 붙여넣기는 에디터가 버림 — 모의 화면 SE1R · 11월 진짜 기기).
    같은 사진이 두 번 들어가지 않고(사진 수 = 글의 사진 수), 탄 길이 메모(done n '에디터 길 …')에 남음. 발행까지."""
    got = _photo_run(setup, photos)
    assert got["dialogs"] == [], got["dialogs"]
    assert [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok")], (setup, got["done"], got["bars"][-4:])
    a = got["pub"][0]
    assert a["title"] == "첫 글 제목이에요" and "첫 글 첫 문단." in a["text"] and "첫 글 끝 문단." in a["text"] and "첫 글 제목" not in a["text"], a
    assert a["imgs"] == photos, (setup, a["imgs"])  # 빠지지도 겹치지도 않음
    calls = got["calls"]
    assert "appendComponentsCommand" in calls and "setDocumentData" not in calls, calls  # 글은 에디터 명령으로
    assert (calls.count("insertImagesByFileCommand"), calls.count("insertImagesCommand")) == (by_file, by_cmd), (setup, calls)
    assert "insertImagesByUrlCommand" not in calls
    asked = [x for x in got["bars"] if "눌러 주세요" in x]
    assert got.get("hands", 0) == taps and len(asked) == taps and not any("제목 칸" in x for x in asked), (setup, got.get("hands"), asked)  # ① 제목 칸 누름은 없음
    # v18 검수: 붙여넣기 누름 안내는 '본문 맨 아래 빈 곳' + 명령이 왜 안 됐는지 (글이 이미 들어 있는 화면 — 누른 자리에 사진이 붙음)
    assert all("② 본문 맨 아래 빈 곳을 한 번 눌러 주세요" in x and x.endswith(" · 에디터 길 " + path) for x in asked), asked
    note = got["done"][-1]["n"] or ""
    assert autopub.EG_RE.findall(note) == [path], (setup, note)  # 사진 길은 글마다 한 번 · '에디터 길 IM:' (v17 까닭) 은 이제 안 나옴
    # 끝 요약: 명령으로 넣었으면 안 붙음 · 붙여넣기로 갔으면 까닭이 붙음 ('에디터 길 1편 ok,IMP …')
    assert got["bars"][-1].endswith(" · v25") and ("에디터 길 1편 ok," + path in got["bars"][-1] if taps else "에디터 길" not in got["bars"][-1]), got["bars"][-1]


@needs_node
def test_v18_remembered_image_command_that_fails_later_asks_for_one_body_tap_then_pastes_that_photo_only() -> None:
    """v18 검수: 첫 장을 넣은 명령(기억한 것)이 둘째 장에서 던지면 — 누른 적 없는 화면에 그냥 붙여넣지 않고(에디터가 버림 → 사진 빠짐), 그때 본문을 한 번 눌러 달라고 한 뒤 그 사진만 붙여넣기.
    다른 명령을 다시 불러 보지 않음 (겹침 막기) · 메모에는 두 길 모두 · 사진은 두 장 그대로 · 발행까지."""
    got = _photo_run("window.__im = 'late';", 2)
    assert got["dialogs"] == [] and [d["r"] for d in got["done"]] == ["hold", "ok"], (got["done"], got["bars"][-4:])
    assert got["pub"][0]["imgs"] == 2, got["pub"][0]
    calls = got["calls"]
    assert (calls.count("insertImagesByFileCommand"), calls.count("insertImagesCommand")) == (2, 0), calls
    asked = [x for x in got["bars"] if "눌러 주세요" in x]
    assert got.get("hands", 0) == 1 and len(asked) == 1 and asked[0].endswith("② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 — 그 뒤 손대지 마세요 · 에디터 길 IMP F:late fail"), asked
    assert autopub.EG_RE.findall(got["done"][-1]["n"] or "") == ["IMAGE_FILES", "IMP F:late fail"], got["done"][-1]


def test_v18_squeeze_rewrites_only_known_selector_strings_and_unused_catch_names() -> None:
    """v18 검수: 주소 줄이기(_squeeze)가 글 내용을 바꾸는 곳은 CSS 선택자 글의 [속성='이름']·[속성="이름"] 뿐 — 바뀌는 글을 여기 고정 (선택자가 아닌 글이 같은 꼴로 걸리면 이 시험이 알려 줌).
    catch(e){…} 의 e 는 안 쓸 때만 뺌 (쓰는 catch 는 그대로) · '_' 라는 이름이 코드에 있으면 '()=>' 를 안 바꿈."""
    sq = autopub._squeeze
    assert sq("""a=q("[role='dialog'] b");try{x()}catch(e){}try{y()}catch(e){z(e)}try{y()}catch(e){w=1}""") == """a=q('[role=dialog] b');try{x()}catch{}try{y()}catch(e){z(e)}try{y()}catch{w=1}"""
    assert sq("""a='[class*="close"],img[src*="captcha" i]';b='<img src="x">';c="it's [a='b'] 글";d='[a="1x"]'""") == """a='[class*=close],img[src*=captcha i]';b='<img src="x">';c="it's [a='b'] 글";d='[a="1x"]'"""
    assert sq("a=()=>1;b=3000;c=1500") == "a=_=>1;b=3e3;c=1500" and sq("_=1;a=()=>1") == "_=1;a=()=>1"
    assert sq("try{x()}catch(e){y=`${e}`}") == "try{x()}catch(e){y=`${e}`}"
    from dealbot.dashboard import jsmangle
    before = autopub.HEAD + autopub._repack(autopub._join(autopub.seoi.pack(kkumi.minify(autopub._shell(True), let=True)).replace(autopub.SLOT, autopub._zcore(kkumi.minify(autopub._core(True), let=True))))) + autopub.TAIL
    a, b = jsmangle._scan(before)[0], jsmangle._scan(sq(before))[0]
    changed = sorted({(x[1], y[1]) for x, y in zip([t for t in a if t[0] == "str"], [t for t in b if t[0] == "str"], strict=True) if x != y})
    assert all(re.fullmatch(r"""["'][\w\s.#*^$~|=\[\]"'+>,:()-]+["']""", x) and "[" in x and re.sub(r"""["']""", "", x) == re.sub(r"""["']""", "", y) for x, y in changed), changed
    assert 30 <= len(changed) <= 50, changed  # 지금 40개 — 크게 늘면 새 글이 걸린 것


@needs_node
def test_editor_path_build_still_asks_for_the_two_taps_when_the_page_has_no_editor_object() -> None:
    """에디터 객체(SE.launcher._editors)가 안 보이는 화면에서는 에디터 속 길 판도 예전처럼 ① 제목 칸 ② 본문 두 번 누름으로 끝까지 (안전망)."""
    from tests import test_dash_autopub as ta
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    when = ta._tomorrow()
    out = subprocess.run([NODE, "-e", ta.FLOW, ta._editor(se1="real"), loader, json.dumps(ta._posts(when), ensure_ascii=False), json.dumps({"mode": "xhr"})],
                         capture_output=True, text=True, timeout=300, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["dialogs"] == [] and [d["r"] for d in got["done"]] == ["hold", "ok", "hold", "ok"], (got["done"], got["bars"][-6:])
    a, b = got["pub"]
    assert a["title"] == "첫 글 제목이에요" and a["imgs"] == 1 and a["text"].lstrip().startswith("첫 글 첫 문단.") and b["title"] == "둘째 글 제목" and b["book"] is True
    assert got["hands"] == 4 and any("① 제목 칸을 한 번 눌러 주세요" in x for x in got["bars"]) and any("② 본문을 한 번 눌러 주세요" in x for x in got["bars"])
    # v17: 까닭 SE (에디터 전역이 어느 창에도 없음) — ① 안내 줄 · 끝 요약 · 대시보드 메모
    assert any("① 제목 칸을 한 번 눌러 주세요 · 에디터 길 SE" in x for x in got["bars"]) and "에디터 길 1편 SE,2편 SE · v25" in got["bars"][-1], got["bars"][-3:]
    assert all("에디터 길 SE" in d["n"] for d in got["done"] if d["r"] == "ok"), got["done"]


def _flow_fake(fake: str, n: int = 1) -> dict:
    from tests import test_dash_autopub as ta
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    out = subprocess.run([NODE, "-e", ta.FLOW, ta._editor().replace("</body></html>", fake), loader, json.dumps(ta._posts(ta._tomorrow())[:n], ensure_ascii=False), json.dumps({"mode": "xhr"})],
                         capture_output=True, text=True, timeout=300, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


SE_LINE = "window.SE = {launcher: {_editors: {blogpc001: ed}, COMMAND:"


@needs_node
def test_v17_editor_that_registers_late_is_still_found_and_needs_no_tap() -> None:
    """v17 (12/25 주인 아이패드 v16 '① 제목 칸을 한 번 눌러 주세요'): 하루치는 글마다 글쓰기 화면을 새로 열어 .se-content 가 보이자마자 돎 —
    에디터가 그 뒤에 등록돼도(여기서는 5초 뒤 · 그 전에는 _editors 가 빈 표) 8초까지 기다려 누름 없이 끝까지. v16 은 처음 한 번만 봐서 두 번 누름으로 갔음."""
    assert FAKE_SE.count(SE_LINE) == 1
    late = FAKE_SE.replace(SE_LINE, "window.SE = {launcher: {_editors: {}}}; setTimeout(() => { SE.launcher._editors.blogpc001 = ed; }, 5000); SE.launcher.COMMAND = 0 || {launcher: {_editors: 0, COMMAND:").replace(
        "{FILE: 'file', URL: 'url'}}}}};", "{FILE: 'file', URL: 'url'}}}}}.launcher.COMMAND;")
    got = _flow_fake(late, 2)
    assert got["dialogs"] == [] and [d["r"] for d in got["done"]] == ["hold", "ok", "hold", "ok"], (got["done"], got["bars"][-6:])
    assert got.get("hands", 0) == 0 and not any("눌러 주세요" in x or "에디터 길" in x for x in got["bars"]), [x for x in got["bars"] if "눌러" in x or "에디터 길" in x]
    assert [a["title"] for a in got["pub"]] == ["첫 글 제목이에요", "둘째 글 제목"] and got["pub"][0]["imgs"] == 1 and got["bars"][-1].endswith(" · v25")


@needs_node
def test_v17_editor_on_the_bookmark_window_or_under_se_itself_and_title_box_with_extra_text() -> None:
    """v17: 탭 없이 넣기 v3(진짜 아이패드에서 됨)처럼 넓게 찾음 — _editors·COMMAND 가 SE.launcher 가 아니라 SE 자신에 있어도 ·
    화면 제목은 제목 글 줄만 견줌 (제목 칸 안에 단추 글자가 있어도 — v16 은 칸 통째라 달랐음)."""
    flat = FAKE_SE.replace(SE_LINE, "document.querySelector('.se-documentTitle').insertAdjacentHTML('beforeend', '<button type=\"button\"><span>사진</span></button>');"
                           " window.SE = {launcher: {}, _editors: {blogpc001: ed}, COMMAND:").replace("{FILE: 'file', URL: 'url'}}}}};", "{FILE: 'file', URL: 'url'}}}};")
    assert flat != FAKE_SE
    got = _flow_fake(flat)
    assert [d["r"] for d in got["done"]] == ["hold", "ok"] and got.get("hands", 0) == 0 and not any("에디터 길" in x for x in got["bars"]), (got["done"], got["bars"][-4:])
    assert got["pub"][0]["title"] == "첫 글 제목이에요" and got["pub"][0]["imgs"] == 1


@needs_node
def test_v17_records_why_the_editor_path_was_skipped() -> None:
    """v17: 에디터 속 길을 못 탄 까닭이 ① 안내 줄 끝 · 끝 요약 · 대시보드 메모(done n)에 남음 — 다음 진짜 기기 시험에서 바로 보이게.
    FN:<없는 메서드><에디터 수> · BD (모형 본문이 안 빔 — 8초 기다린 뒤)."""
    for fake, why in ((FAKE_SE.replace("  getDocumentTitle() { return window.__title || ''; },\n", ""), "FN:getDocumentTitle1"),
                      (FAKE_SE.replace("isEmptyDocumentContent() { return !__model.length; }", "isEmptyDocumentContent() { return false; }"), "BD")):
        assert fake != FAKE_SE
        got = _flow_fake(fake)
        assert [d["r"] for d in got["done"]] == ["hold", "ok"] and got["hands"] == 2, (why, got["done"], got["bars"][-4:])
        assert any("① 제목 칸을 한 번 눌러 주세요 · 에디터 길 " + why in x for x in got["bars"]) and ("에디터 길 1편 " + why + " · v25") in got["bars"][-1], (why, got["bars"][-3:])
        assert ("에디터 길 " + why) in got["done"][-1]["n"], (why, got["done"])


# ---------------------------------------------------------------- v17 검수 고침 (12/25)
TOP_PROBE = "out.top = await p.evaluate(() => [window.__model.length, window.__title || '', window.__calls.length]).catch(e => String(e));\n  out.url = p.url();"


def _flow_x(fake: str, flow: str, n: int = 1, **opt: object) -> dict:
    from tests import test_dash_autopub as ta
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    out = subprocess.run([NODE, "-e", flow, ta._editor().replace("</body></html>", fake), loader, json.dumps(ta._posts(ta._tomorrow())[:n], ensure_ascii=False),
                          json.dumps({"mode": "xhr", **opt})], capture_output=True, text=True, timeout=400, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
@pytest.mark.parametrize("tolerant", [False, True])
def test_v17_stale_editor_of_the_pressed_window_is_never_used(tolerant: bool) -> None:
    """검수 (12/25): 책갈피를 누른 창이 글쓰기 화면 자체(PostWriteForm)면 그 창의 SE 에는 이미 비운 옛 화면의 에디터가 등록돼 있음 —
    새 iframe 의 에디터가 5초 늦게 등록되면 v17 은 옛 에디터를 먼저 잡아 글이 옛 모형으로 들어가고 발행 0편.
    이어가기 길은 글을 쓰는 창의 에디터만 봄 (API.o) → 누름 없이 끝까지 발행하고, 누른 창의 옛 에디터에는 아무것도 안 씀.
    tolerant = 옛 에디터의 setDocumentTitle 이 오류 없이 모형만 바꾸는 꼴 (화면 확인 SC 로만 드러남)."""
    from tests import test_dash_autopub as ta
    late = FAKE_SE.replace(SE_LINE, "window.SE = {launcher: {_editors: {}}}; setTimeout(() => { SE.launcher._editors.blogpc001 = ed; }, window.top === window ? 0 : 5000);"
                           " SE.launcher.COMMAND = 0 || {launcher: {_editors: 0, COMMAND:").replace("{FILE: 'file', URL: 'url'}}}}};", "{FILE: 'file', URL: 'url'}}}}}.launcher.COMMAND;")
    if tolerant:
        late = late.replace("document.querySelector('.se-documentTitle p').textContent = t;", "(document.querySelector('.se-documentTitle p') || {}).textContent = t;")
    assert late.count("window.top === window ? 0 : 5000") == 1 and (not tolerant or "|| {}).textContent = t;" in late)
    flow = ta.FLOW.replace("const write = 'https://blog.naver.com/' + (opt.blog || 'derenpick') + '/postwrite';", "const write = 'https://blog.naver.com/PostWriteForm.naver?blogId=derenpick&mode=xhr';").replace(
        "await p.frames()[1].waitForSelector('.se-content')", "await p.mainFrame().waitForSelector('.se-content')").replace("out.url = p.url();", TOP_PROBE)
    assert flow.count("PostWriteForm.naver?blogId=derenpick") == 1 and "p.mainFrame().waitFor" in flow and flow.count("out.top = ") == 1
    got = _flow_x(late, flow, give_up=150)
    assert got["dialogs"] == [] and [d["r"] for d in got["done"]] == ["hold", "ok"], (got["done"], got["bars"][-6:])
    assert [(a["title"], a["imgs"]) for a in got["pub"]] == [("첫 글 제목이에요", 1)] and got["pub"][0]["text"].lstrip("\ufeff").startswith("첫 글 첫 문단."), got["pub"]
    assert got["top"] == [0, "", 0], got["top"]  # 누른 창의 옛 에디터: 모형·제목·명령 모두 그대로
    assert got.get("hands", 0) == 0 and not any("에디터 길" in x for x in got["bars"]), got["bars"][-4:]


@needs_node
def test_v17_editor_whose_title_never_shows_on_this_screen_is_dropped_for_the_whole_post() -> None:
    """검수 (12/25): 제목을 넣었는데 이 글쓰기 화면에 안 보이면(SC) 그 에디터는 이 문서 것이 아님 → 버림 —
    그 글은 본문도 에디터 명령(appendComponents)으로 넣지 않고 예전 두 번 누름·붙여넣기로 끝까지 (전에는 제목만 예전 길 · 본문은 그 에디터로)."""
    from tests import test_dash_autopub as ta
    fake = FAKE_SE.replace("document.querySelector('.se-documentTitle p').textContent = t;", "")
    assert fake != FAKE_SE
    flow = ta.FLOW.replace("if (u.pathname === '/RabbitWrite.naver') {", "if (u.pathname === '/RabbitWrite.naver') { out.calls = (out.calls || []).concat([await q.frame().evaluate(() => window.__calls)]);")
    assert flow.count("window.__calls") == 1
    got = _flow_x(fake, flow)
    assert [d["r"] for d in got["done"]] == ["hold", "ok"] and got["hands"] == 2, (got["done"], got["bars"][-4:])
    assert any("① 제목 칸을 한 번 눌러 주세요 · 에디터 길 SC:truefalse" in x for x in got["bars"]) and "에디터 길 1편 SC:truefalse · v25" in got["bars"][-1], got["bars"][-3:]
    assert got["calls"] == [[]] and got["pub"][0]["title"] == "첫 글 제목이에요" and got["pub"][0]["text"].lstrip("\ufeff").startswith("첫 글 첫 문단."), (got["calls"], got["pub"])


@needs_node
def test_v17_reason_is_per_post_and_the_last_post_shows_the_summary_before_publishing() -> None:
    """검수 (12/25): ① 에디터 길 까닭은 글마다 새로 — 첫 글만 못 탔으면(BD) 둘째 글의 안내·메모에는 안 붙고, 끝 요약에는 글마다 한 번씩 '에디터 길 1편 BD,2편 ok'.
    ② 빈 글이 아니면(BD) 8초 기다리지 않고 바로 ① 안내. ③ 주인 12/25 '마지막 글 뒤 끝 요약이 안 보임' (네이버가 글 화면으로 옮김):
    마지막 글은 발행을 누르기 전에 요약 줄(이 글까지 센 것)을 먼저 보임."""
    # 글쓰기 화면이 뜬 차례 (누른 화면 1 · 첫 글 2 · 둘째 글 3) — 첫 글의 에디터만 본문이 안 빈 모형
    fake = FAKE_SE.replace("isEmptyDocumentContent() { return !__model.length; }", "isEmptyDocumentContent() { return NTH !== 2 && !__model.length; }").replace(
        "window.__model = [];", "window.__model = []; const NTH = window.top.__nth = (window.top.__nth || 0) + 1;")
    assert "NTH !== 2" in fake and "const NTH" in fake
    from tests import test_dash_autopub as ta
    got = _flow_x(fake, ta.FLOW, 2)
    assert [d["r"] for d in got["done"]] == ["hold", "ok", "hold", "ok"] and got["hands"] == 2, (got["done"], got["bars"][-6:])
    first = [x for x in got["bars"] if "1/2 「" in x]
    assert any(x.endswith("① 제목 칸을 한 번 눌러 주세요 · 에디터 길 BD") for x in first) and not any("에디터 길" in x for x in got["bars"] if "2/2 「" in x), got["bars"]
    assert "에디터 길 BD" in got["done"][1]["n"] and "에디터 길" not in (got["done"][3]["n"] or ""), got["done"]
    assert got["bars"][-1].endswith(" · 올린 글 2 · 할 일 체크 2 · 에디터 길 1편 BD,2편 ok · v25"), got["bars"][-1]
    last = [x for x in got["lines"] if x.startswith("2/2 끝 — 할 일 탭에 남아요 · 올린 글 2 · 할 일 체크 2")]
    assert len(last) == 1 and last[0].endswith(" · 에디터 길 1편 BD,2편 ok · v25") and got["lines"].index(last[0]) == 1, got["lines"]

