"""하루치 한 번에 v16 · 꾸미기 v21 (주인 12/24 '전부 자동으로 하는 책갈피') — 진짜 SE ONE 2.21.0 을 띄운 모의 글쓰기 화면에서 하루치(여러 편)를 끝까지.

모의 화면 = 공개 SE ONE 정적 파일(editor-static.pstatic.net/e/basic.desktop/2.21.0 · TAPFREE_SE1_CACHE 폴더에 받아 둔 것 — 네이버 파일은 저장소에 안 넣음 ·
blog.naver.com 은 열지 않음 · 주소만 흉내)로 띄운 진짜 에디터 + 가짜 발행창(카테고리·태그·예약 — tests/test_dash_kkumi·test_dash_kkumi_when 것 그대로) +
가짜 대시보드(test_dash_autopub FLOW). 사진 올리기는 에디터에 넘긴 가짜 업로더(executers.imageUpload — 네이버 주소 흉내 https://blogfiles.pstatic.net/…)로.
주인 손(제목 칸·본문 누름)은 흉내 내지 않는다 (hands false) — 누름 부탁이 뜨면 시험이 멈춰 실패한다.

엔진: 크롬 · 크롬 아이패드 흉내 · 웹킷 아이패드 흉내 · 웹킷 아이폰 흉내 · 크롬 갤럭시 흉내.
확인: 제목(모형·화면) · 가운데 글이면 제목 가운데 · 글·인용구(큰 따옴표/포스트잇)·선(긴/짧은)·사진이 원고 차례대로 · 사진은 모두 업로더 주소 · 글자 꾸밈 ·
태그·카테고리·예약 시각 · 세 편 모두 발행(둘은 예약) · 누름 부탁 0 · 알림 창 0 · setDocument(Data)·저장 이름 안 부름.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest
from tests import test_dash_autopub as ta
from tests.test_dash_kkumi import INNER, NODE, _playwright_env
from tests.test_dash_kkumi_when import RSV

from dealbot.dashboard import autopub, kkumi

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")
PUBLISH = INNER[INNER.index("document.querySelector('.publish_btn').onclick"):INNER.index("</script></body></html>")]
# 글쓰기 화면: 진짜 SE ONE (#ed) + 발행 단추·발행창. 발행 '확인'을 누르면 에디터 모형을 읽어 /RabbitWrite.naver 로 (가짜 대시보드가 적음)
PAGE_T = r"""<!doctype html><html><head><meta charset="utf-8"><title>w</title></head><body style="margin:0">
<div id="ed" style="height:760px"></div>
<div id="tb"><button class="publish_btn">발행</button></div>
<script>
__PUBLISH__
</script>__RSV__<script>
window.__bad = []; window.__up = 0;
document.addEventListener('click', e => {
  if (!e.target.closest || !e.target.closest('.confirm_btn__W')) return;
  const ed = window.SE.launcher._editors.blogpc001, st = window.rsvState ? window.rsvState() : {}, cs = ed.getDocumentData().document.components, x = new XMLHttpRequest();
  const tx = c => (c.value || []).map(p => p.nodes.map(n => n.value).join('')).join('/');
  const body = JSON.stringify({title: ed.getDocumentTitle(), titleAlign: cs[0].align || '', first: cs[0]['@ctype'], text: ed.getContentText(), bad: window.__bad, up: window.__up, calls: window.__calls,
    comps: cs.slice(1).map(c => c['@ctype'] === 'text' ? 'T:' + tx(c) : c['@ctype'] === 'image' ? 'I:' + c.src : c['@ctype'] === 'quotation' ? 'Q:' + c.layout + ':' + tx(c) : c['@ctype'] === 'horizontalLine' ? 'L:' + c.layout : c['@ctype']),
    styles: cs.slice(1).filter(c => c['@ctype'] === 'text').flatMap(c => c.value.flatMap(p => p.nodes.map(n => [n.value, n.style, (p.style || {}).align || '']))),
    dom: [...document.querySelectorAll('.se-content .se-component')].filter(c => !c.closest('.se-documentTitle')).map(c => (c.className.match(/se-(text|image|quotation|horizontalLine)\b/) || ['', '?'])[1]),
    domImgs: [...document.querySelectorAll('.se-component.se-image img')].map(i => i.src),
    domTitle: document.querySelector('.se-documentTitle').innerText.replace(/\ufeff/g, '').trim(),
    tags: (document.querySelector('.chips') || {}).textContent, cat: (document.querySelector('.option_category button') || {}).textContent,
    book: st.book, date: st.date, h: st.h, m: st.m, imgs: document.querySelectorAll('.se-image').length, trusted: e.isTrusted});
  x.open('POST', '/RabbitWrite.naver');
  x.onload = () => { top.location.href = JSON.parse(x.responseText).result.redirectUrl; };
  x.send(body);
});
const s = document.createElement('script');
s.src = 'https://editor-static.pstatic.net/e/basic.desktop/__SEVER__/se-launcher.js';
s.onload = async () => {
  // 1.81.0 (주인 블로그 빌드 — 12/27 진단 b=1.81.0)은 전역 SE 를 안 만듦 · 블로그 화면이 SE.launcher·SE.COMMAND 를 둠 (주인 12/22 진단 모양) → 그 모양 흉내
  if (!window.SE) window.SE = {launcher: window.SmartEditor, COMMAND: window.SmartEditor.COMMAND};
  // 가짜 업로더: 에디터가 넘긴 파일마다 0.6초 뒤 '올라감' — 주소는 네이버 사진 서버 흉내 (진짜 블로그에서는 네이버가 넣어 둔 업로더가 이 자리)
  const imageUpload = async a => { const out = []; for (const x of a.data) { await new Promise(r => setTimeout(r, 600)); const n = ++window.__up;
    out.push(a.handleEachUpload({id: x.id, code: 'SUCCESS', data: {domain: 'https://blogfiles.pstatic.net', path: '/mock/up' + n + '_' + x.file.size + '.jpg', fileName: x.file.name, fileSize: x.file.size, width: x.file.fileInfo.width, height: x.file.fileInfo.height}})); } return out; };
  try { await window.SmartEditor.launch({appCode: 'blogpc001', token: 'x', document: null, containerElement: document.getElementById('ed'),
    productConfig: {help: false, documentWidth: 1062, contentStandardWidth: 1062, layoutType: 'embed'}, plugins: {excludeComponents: ['sticker']},
    executers: {imageUpload, fileUpload: async () => ({})}}); } catch (e) { window.__boot = String(e); }
  await new Promise(r => setTimeout(r, 1500));
  document.querySelectorAll('.se-modal button[class*="close"], .se-popup-close-button').forEach(b => b.click());
  const ed = window.SE.launcher._editors.blogpc001;
  // 1.81.0 은 executers.imageUpload 를 안 씀 — 네이버 사진 서버 업로더(NAVER_PHOTO_INFRA)를 같은 가짜 업로더로 바꿈 (진짜 블로그에서는 네이버 업로더가 이 자리)
  const ius = ed._videoUploadService && ed._videoUploadService._imageUploadService;
  if (ius && ius._imageUploader !== undefined && !window.SmartEditor.launcher) ius._imageUploader = {PROVIDER: 'MOCK', warmUp: async () => {}, upload: async f => { await new Promise(r => setTimeout(r, 600)); const n = ++window.__up;
    return {code: 'SUCCESS', domain: 'https://blogfiles.pstatic.net', path: '/mock/up' + n + '_' + f.size + '.jpg', fileName: f.name, fileSize: f.size, width: 800, height: 500}; }};
  for (const k of ['setDocument', 'setDocumentData', 'destroy', 'validate', 'validateAsync']) { const o = ed[k]; ed[k] = function () { window.__bad.push(k); return o.apply(this, arguments); }; }
  window.__calls = []; const ex = ed.execCommand; ed.execCommand = function (n0, pl) { const n = String(n0).replace(/Command$/, ''); window.__calls.push(n === 'appendComponents' ? 'ap:' + pl.data.components.map(c => c['@ctype'] + (c.value && !c.value.some(p => p.nodes.some(x => x.value)) ? '(빈)' : '')).join(',') : n === 'insertImages' ? 'img:' + pl.type : n === 'insertImagesByFile' ? 'img:byfile' + ('type' in pl ? '+type' : '') : n0); return ex.apply(this, arguments); };
  document.addEventListener('paste', e => { window.__calls.push('paste' + (e.clipboardData && e.clipboardData.files.length ? ':file' : '')); }, true);
  window.__seReady = 1;
};
document.head.append(s);
</script></body></html>"""
# 에디터 판 → 받아 둔 폴더 환경 변수 (12/27 13:0x 주인 진단 b=1.81.0 — 주인 블로그 빌드는 1.81.0 · 2.21.0 은 공개 GitHub 코드에서 본 주소)
SE_VERS = {"2.21.0": "TAPFREE_SE1_CACHE", "1.81.0": "TAPFREE_SE181_CACHE"}
PAGE = PAGE_T.replace("__SEVER__", "2.21.0")
# test_dash_autopub FLOW 에: 엔진·기기 고르기 · pstatic 정적 파일(받아 둔 폴더)·에디터 설정 흉내·사진 서버 흉내 · 진짜 JPEG · 에디터가 다 뜬 뒤 책갈피
REAL_FLOW = (ta.FLOW
             .replace("const b = await chromium.launch();", "const PW = require('playwright'), fs = require('fs'), path = require('path'), crypto = require('crypto'), cp = require('child_process');\n"
                      "  const CT = {'.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.woff2': 'font/woff2', '.svg': 'image/svg+xml'};\n"
                      "  const get = u0 => { const u = u0.replace(/^http:/, 'https:').replace(/\\?t=\\d+$/, ''), f = path.join(opt.cache, crypto.createHash('sha1').update(u).digest('hex').slice(0, 16)); if (!fs.existsSync(f) && cp.spawnSync('curl', ['-sSf', '-o', f, u], {timeout: 60000}).status !== 0) return null; return f; };\n"
                      "  const JPG = Buffer.from(opt.jpg, 'base64'), outside_ = [];\n"
                      "  const b = await (opt.engine === 'webkit' ? PW.webkit : chromium).launch();")
             .replace("const ctx = await b.newContext({viewport: {width: 1100, height: 900}});",
                      "const ctx = await b.newContext(opt.device ? {...PW.devices[opt.device], locale: 'ko-KR'} : {viewport: {width: 1300, height: 1000}, locale: 'ko-KR'});")
             .replace("r.fulfill({headers: {'Access-Control-Allow-Origin': '*'}, contentType: 'image/jpeg', body: Buffer.from([255, 216, 255, 217])});",
                      "r.fulfill({headers: {'Access-Control-Allow-Origin': '*'}, contentType: 'image/jpeg', body: JPG});\n"
                      "    if (/^https?:\\/\\/editor-static\\.pstatic\\.net\\//.test(q.url())) { const f = get(q.url().split('#')[0]); return f ? r.fulfill({contentType: CT[path.extname(u.pathname)] || 'application/octet-stream', headers: {'access-control-allow-origin': '*'}, body: fs.readFileSync(f)}) : r.abort(); }\n"
                      "    if (u.host === 'platform.editor.naver.com') return r.fulfill({contentType: 'application/json', headers: {'access-control-allow-origin': 'https://blog.naver.com', 'access-control-allow-credentials': 'true'}, body: '{\"serviceInfo\":{\"isInHouse\":false}}'});\n"
                      "    if (u.host === 'blogfiles.pstatic.net') return r.fulfill({contentType: 'image/jpeg', body: JPG});\n"
                      "    if (u.host !== 'blog.naver.com' && u.host !== 'dash.test' && !/^(blob|data):/.test(q.url())) outside_.push(u.host);")
             .replace("out.url = p.url();", "out.url = p.url(); out.outside = outside_;")
             .replace("await p.frames()[1].waitForSelector('.se-content');", "await p.frames()[1].waitForSelector('.se-content'); await p.frames()[1].waitForFunction(() => window.__seReady, null, {timeout: 60000});"))
assert REAL_FLOW.count("PW.webkit") == 1 and REAL_FLOW.count("PW.devices") == 1 and REAL_FLOW.count("editor-static") == 1 and REAL_FLOW.count("__seReady") == 1
ENGINES = {"chromium": {}, "ipad-chrome": {"device": "iPad Pro 11"}, "ipad-webkit": {"engine": "webkit", "device": "iPad Pro 11"},
           "iphone-webkit": {"engine": "webkit", "device": "iPhone 14"}, "galaxy-chrome": {"device": "Galaxy S9+"}}


# 가운데 글 (Blog-Auto 묶음처럼 문단마다 <p style="text-align:center"> — 하루치 한 번에 MID 가 가운데 블로그로 봄 → 제목도 가운데)
RICH2 = ('<p style="text-align:center">가운데 첫 문단이에요.</p>'
         '<blockquote><p style="text-align:center">\u2061<span style="font-size:19px"><b>「100일의 거짓말」 정보</b></span></p></blockquote><p>\u2063\u2061</p>'
         '<p style="text-align:center"><span style="font-size:24px"><b>하…</b></span> 이번 화는 <b>진짜 길었다</b>.</p>'
         '<p style="text-align:center"><span class="se-ff-nanumuriddalsongeulssi" style="font-size:13px">(플리스가 이렇게 쓰이기 있나요 하..)</span></p>'
         '<p>\u2063</p><blockquote><p>포스트잇 글이에요.</p></blockquote>'
         '<p style="text-align:center">끝에서 둘째 문단 <span style="background-color:#ffe3c8">형광</span>이에요.</p>')


def _jpg() -> str:
    import base64

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (800, 500), (90, 140, 200)).save(buf, "JPEG", quality=70)
    return base64.b64encode(buf.getvalue()).decode()


def _img(n: int) -> str:
    return f'<p><img src="https://dash.test/media/blog_issue_{n}_1_abcdef12.jpg"></p>'


def posts(when: datetime) -> list[dict]:
    """하루치 세 편: ① 지금 발행 · 왼쪽 글 · 사진 4 (글 뒤 · 사진 뒤 · 선 바로 뒤) · 포스트잇 · 짧은 선 · 굵게·형광 ② 예약 · 가운데 글(제목도 가운데) · 큰 따옴표 소제목·긴 선·큰 글씨·손글씨 · 사진 2 (첫 조각이 사진) ③ 예약 · 사진 없음."""
    disc = "<p>이 포스팅은 크리에이터 활동의 일환으로, 링크를 통해 구매하시면 일정액의 수수료를 받을 수 있습니다.</p>"
    line = ta._tags_line(["아일릿", "키링"], "셀럽 소식")
    at2, at3 = when.strftime("%Y-%m-%dT%H:%M"), when.replace(hour=21, minute=20).strftime("%Y-%m-%dT%H:%M")
    return [
        {"id": "pub:issue:11", "title": "첫 글 제목이에요", "at": "", "label": "지금", "photos": 4, "disc": True, "text": "",
         "html": "<p>첫 글 첫 문단.</p><p>둘째 줄 <b>굵은 말</b>이에요.</p>" + _img(11) + "<blockquote><p>포스트잇 한 줄</p></blockquote><p>사진 사이 글 <span style=\"background-color:#ffe3c8\">형광</span>.</p>"
                 + _img(12) + _img(13) + "<p>\u2063</p>" + _img(14) + "<p>첫 글 끝 문단.</p>" + disc + line},
        {"id": "rsv:issue:12", "title": "둘째 글 제목 (가운데)", "at": at2, "label": "내일", "photos": 2, "disc": False, "text": "",
         "html": _img(21) + RICH2 + _img(22) + '<p style="text-align:center">둘째 글 끝 문단.</p>' + kkumi.stamp(line, at2)},
        {"id": "rsv:issue:13", "title": "셋째 글 제목", "at": at3, "label": "내일", "photos": 0, "disc": False, "text": "",
         "html": "<p>셋째 글 첫 문단.</p><blockquote><p>\u2061<b>소제목이에요</b></p></blockquote><p>셋째 글 끝 문단.</p>" + kkumi.stamp(line, at3)},
    ]


def run(engine: str, cache: str, when: datetime, env: dict[str, str], api: bool = True, timeout: int = 600) -> dict[str, Any]:
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", api)[len("javascript:"):])
    page = PAGE.replace("__PUBLISH__", PUBLISH).replace("__RSV__", RSV.replace("__MODE__", "full").replace("</body></html>", ""))
    opt = {"mode": "xhr", "hands": False, "cache": cache, "jpg": _jpg(), "give_up": 420, **ENGINES[engine]}
    out = subprocess.run([NODE, "-e", REAL_FLOW, page, loader, json.dumps(posts(when), ensure_ascii=False), json.dumps(opt)],
                         capture_output=True, text=True, timeout=timeout, env=env)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout)


UP = "I:https://blogfiles.pstatic.net/mock/up"


def check(got: dict[str, Any], when: datetime) -> None:
    assert got["dialogs"] == [] and set(got["outside"]) <= {"ssl.pstatic.net"}, (got["dialogs"], got["outside"])
    bars = got["bars"]
    assert not any("눌러 주세요" in x and "책갈피" not in x for x in bars), [x for x in bars if "눌러" in x]  # 제목 칸·본문 누름 부탁 0
    assert [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok"), ("rsv:issue:12", "hold"), ("rsv:issue:12", "ok"),
                                                         ("rsv:issue:13", "hold"), ("rsv:issue:13", "ok")], (got["done"], bars[-8:])
    a, b, c = got["pub"]
    for x in (a, b, c):
        assert x["bad"] == [] and x["first"] == "documentTitle" and x["trusted"] is False and x["title"] == x["domTitle"] and x["tags"].split() == ["#아일릿", "#키링"] and x["cat"] == "셀럽 소식", x
        assert all(i.startswith("https://blogfiles.pstatic.net/mock/up") for i in x["domImgs"]) and len(x["domImgs"]) == x["imgs"], x["domImgs"]  # 사진은 모두 업로더 주소
        # 사진은 에디터 사진 넣기 명령으로만 · 붙여넣기 신호 0 (누름·포커스에 기대지 않음) ·
        # v18 (주인 12/26 — 진짜 아이패드 표에 INSERT_IMAGES_TYPE 없음): INSERT_IMAGE_FILES = insertImagesByFileCommand {data: [{file}]} 로 장마다 한 번 (insertImagesCommand 는 안 부름 · 두 번 넣지 않음)
        assert x["calls"].count("img:byfile") == x["imgs"] and not any(k.startswith(("paste", "img:")) and k != "img:byfile" for k in x["calls"]), x["calls"]
        kinds = [k[0] for k in x["comps"] if k != "T:"]
        assert [{"text": "T", "image": "I", "quotation": "Q", "horizontalLine": "L"}[d] for d, k in zip(x["dom"], x["comps"], strict=True) if k != "T:"] == kinds, (x["dom"], x["comps"])
    # ① 왼쪽 글 · 사진 3장이 원고 자리 그대로
    assert a["title"] == "첫 글 제목이에요" and a["titleAlign"] != "center" and a["book"] is False and a["imgs"] == 4
    ka = [k for k in a["comps"] if k != "T:"]
    assert [k[:2] if k[0] != "I" else "I" for k in ka] == ["T:", "I", "Q:", "T:", "I", "I", "L:", "I", "T:"], ka
    assert ka[0] == "T:첫 글 첫 문단./둘째 줄 굵은 말이에요." and ka[2] == "Q:quotation_postit:포스트잇 한 줄" and ka[3] == "T:사진 사이 글 형광." and ka[6] == "L:default", ka
    assert ka[8].startswith("T:첫 글 끝 문단./이 포스팅은") and all(k.startswith(UP) for k in ka if k[0] == "I"), ka
    assert len({k for k in ka if k[0] == "I"}) == 4 and not any(k == "T:" for k in a["comps"][:-1]), a["comps"]  # 사진마다 다른 올린 주소 · 사이에 빈 글 칸이 안 생김
    sa = {n[0]: n[1] for n in a["styles"]}
    assert sa["굵은 말"].get("bold") is True and sa["형광"].get("backgroundColor") == "#ffe3c8" and "수수료를 받을 수" in a["text"]
    # ② 가운데 글 · 제목 가운데 · 첫 조각이 사진 · 큰 따옴표 소제목(default)·긴 선(line1)·짧은 선·포스트잇 · 예약
    assert b["title"] == "둘째 글 제목 (가운데)" and b["titleAlign"] == "center" and b["imgs"] == 2 and b["book"] is True
    kb = [k for k in b["comps"] if k != "T:"]
    assert [k.split(":")[0] + (":" + k.split(":")[1] if k[0] in "QL" else "") for k in kb] == [
        "I", "T", "Q:default", "L:line1", "T", "L:default", "Q:quotation_postit", "T", "I", "T"], kb
    assert kb[2] == "Q:default:「100일의 거짓말」 정보" and kb[-1] == "T:둘째 글 끝 문단." and kb[0].startswith(UP) and kb[8].startswith(UP), kb
    sb = {n[0]: n for n in b["styles"]}
    assert sb["하…"][1] == {"@ctype": "nodeStyle", "bold": True, "fontSizeCode": "fs24"} and sb["(플리스가 이렇게 쓰이기 있나요 하..)"][1]["fontFamily"] == "nanumuriddalsongeulssi"
    assert sb["형광"][1].get("backgroundColor") == "#ffe3c8" and all(n[2] == "center" for n in b["styles"] if n[0]), [n for n in b["styles"] if n[2] != "center"]
    assert (b["h"], b["m"]) == ("19", "40") and b["date"] == f"{when.year}. {when.month:02d}. {when.day:02d}"
    # ③ 사진 없는 글 · 큰 따옴표 소제목
    assert c["title"] == "셋째 글 제목" and c["imgs"] == 0 and c["book"] is True and (c["h"], c["m"]) == ("21", "20")
    assert [k for k in c["comps"] if k != "T:"] == ["T:셋째 글 첫 문단.", "Q:default:소제목이에요", "T:셋째 글 끝 문단."], c["comps"]
    assert got["end"].endswith(f" · v{autopub.version()}") and "올린 글 3" in got["end"], got["end"]


@needs_node
@pytest.mark.parametrize("engine", list(ENGINES))
def test_real_se_one_whole_day_three_posts_no_taps_photos_in_place(engine: str) -> None:
    cache = os.environ.get("TAPFREE_SE1_CACHE")
    if not cache:
        pytest.skip("TAPFREE_SE1_CACHE 없음 — 진짜 SE ONE 시험은 손으로 켤 때만")
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    if ENGINES[engine].get("engine") == "webkit" and subprocess.run(
            [NODE, "-e", "require('playwright').webkit.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"], env=env, capture_output=True, timeout=60).returncode:
        pytest.skip("웹킷 없음")
    Path(cache).mkdir(parents=True, exist_ok=True)
    when = ta._tomorrow()
    check(run(engine, cache, when, env), when)
