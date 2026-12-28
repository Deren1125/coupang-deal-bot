"""'꾸미기' 책갈피 (주인 10/27 — 서버는 네이버에 로그인하지 않고 주인이 아이패드 사파리에서 붙여 넣음 · 10/29 v4: 위에서부터 차례로 쌓기).

1) kkumi.bookmarklet(): static/kkumi.js 를 줄여 "javascript:" + encode_short (11/15 — encodeURI 와 같되 '#' 은 %23 · 풀면 같은 코드) — new Function 으로 읽힘 ·
   바깥 요청 없음.
2) 가짜 글쓰기 화면(iframe 안 · 진짜 크롬, playwright 가 있을 때만) — 10/29 아이패드에서 본 대로: 스크립트로 넣은 것은 늘 맨 끝 · 붙여넣기
   신호는 맨 끝에 붙음 · 위 정렬 단추는 커서가 있는 글 덩어리에 · '본문 추가'로 맨 끝 새 줄. 칸에 붙여 넣은 글(표시 줄·인용구·주소 줄·태그 줄)이
   글 → 짧은 선 → 글 → 포스트잇(안에 글) → 글 → 카드 … 차례로 쌓이고 태그는 발행 설정창에 · 글쓰기 화면이 아니면 알림 하나.
3) GET /dashboard/api/kkumi (로그인 아래) · static/kkumi.js (공개 파일) · 연결 탭 '꾸미기 버튼 설치' 칸 (logins.js — 펼치면 4단계 + 코드 복사).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from dash_helpers import get_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import kkumi, logins
from test_dash_logins import DOM_SHIM as LG_SHIM
from test_dash_state import write_export

STATIC = Path(__file__).resolve().parents[1] / "src" / "dealbot" / "dashboard" / "static"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")


def code() -> str:
    c = kkumi.bookmarklet()
    assert c.startswith("javascript:")
    return unquote(c[len("javascript:"):])


# ---------------------------------------------------------------- 1) 만들기
def test_bookmarklet_is_minified_encoded_and_has_no_network() -> None:
    src = kkumi.SRC.read_text(encoding="utf-8")
    js = code()
    assert js == kkumi.minify(src, let=True) and len(js) < len(src) * 0.85 and "/*" not in js and "\n//" not in js
    # 사파리 책갈피 주소 칸 (10/29 아이패드: v4 23KB · 11/09 25.9KB 돎 → 카테고리 넣으며 28KB 안 · 주인 확인)
    # 11/14 v6 예약 시각 채움 +5.5KB → 33.4KB (32KB 를 넘는 길이는 아이패드에서 저장해 본 적 없음) → 11/15 마지막 검토: 주소에 그대로 써도 되는
    # 글자(; / ? : @ & = + $ ,)를 % 로 바꾸지 않아(encode_short) 29.1KB — 아이패드에서 돈 v5(27.9KB)보다 1.3KB 김 · 주인 확인 필요
    # 11/24 v11 (사진 두 번 막기·네이버 꼴 태그) +0.9KB → 30.1KB — 같은 코드를 통째로 담은 '하루치 한 번에'(49.8KB)가 11/23~ 주인 아이패드 사파리 책갈피로 돎
    # 11/27 v15 (링크 카드 다시 하기 · 못 만들면 주소 줄 지움) +0.3KB → 30.7KB — 같은 코드를 담은 '하루치 한 번에'(49.9KB)가 아이패드에서 돌아 한도를 31KB 로
    assert len(kkumi.bookmarklet()) < 31000
    body = kkumi.bookmarklet()[len("javascript:"):]
    assert not set(body) - set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.!~*'();/?:@&=+$,%")  # '#'·빈칸·줄바꿈·한글은 모두 %XX
    assert kkumi.encode(js) != body and unquote(kkumi.encode(js)) == js  # 옛 방식(encodeURIComponent)으로 싼 것과 풀면 같은 코드
    # 받기는 사진 하나뿐 (11/09 — 우리 공개 사진 /media/blog_*.jpg 만 · 쿠키 없이 → 네이버에 파일로 올림)
    assert js.count("fetch(") == 1 and "fetch(u,{credentials:'omit'})" in js and "if(!PIC.test(u))throw 0;" in js
    for net in ("XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "import(", ".src=", "location", "open(", "http://"):
        assert net not in js, net
    for word in ("ClipboardEvent('paste'", "DataTransfer", "se-canvas-bottom-button", "oglink", "se-popup-button-confirm", "quotation_postit",
                 "se-horizontalLine", "se-l-default", "publish_btn", "tag_input", "여기에 붙여넣기", "모두 됐어요", "placeholder"):
        assert word in js, word
    assert "data-value='left'" not in js and "execCommand" not in js  # 왼쪽으로 바꾸지 않음 · 글자 고치기 없음
    assert kkumi.view() == {"code": kkumi.bookmarklet(), "len": len(kkumi.bookmarklet()), "steps": list(kkumi.STEPS),
                            "check": kkumi.check_line(), "use": kkumi.USE, "ver": kkumi.ver(), "version": kkumi.version()} and len(kkumi.STEPS) == 3
    assert kkumi.check_line().endswith(f"맨 아래가 v{kkumi.version()} 이면 새 판이에요.") and "'\\nv' + V);" in kkumi.SRC.read_text(encoding="utf-8")  # 끝 알림 맨 아래 v8 (11/17)
    assert [s.split()[0] for s in kkumi.STEPS] == ["사파리에서", "'책갈피", "책갈피"] and "공유 단추" in kkumi.STEPS[0] and "주소 칸" in kkumi.STEPS[2]  # 쉬운 3단계
    # 판 번호 (주인 11/14 — 끝 알림 'v5' · 지문은 코드가 바뀌면 달라짐) · 글꼴 살피기(나눔명조 — 주인이 취소)는 넣지 않음
    assert kkumi.version() >= 5 and re.search(rf"let V={kkumi.version()}[;,]", js) and "const " not in js and "'\\nv'+V" in js
    assert len(kkumi.ver()) == 10 and kkumi.ver() == __import__("hashlib").sha256(kkumi.bookmarklet().encode()).hexdigest()[:10]
    assert "se-ff-" not in js and "글꼴" not in js


def test_minify_keeps_strings_and_word_gaps() -> None:
    assert kkumi.minify("/* 머리 */\n  // 주석\nconst a = 'x  y' + \"p q\";\n\n  if (a) return b;\nawait  S(1);", let=True) == \
        "let a='x  y'+\"p q\";if(a)return b;await S(1);"  # ';' 로 끝난 줄은 이어 붙임 (11/09)
    assert kkumi.minify("if (a) {\n  b();\n}\nc();") == "if(a){b();}\nc();"  # '}' 뒤는 줄바꿈 그대로
    assert kkumi.minify("const s = '\\' a';", let=True) == "let s='\\' a';"  # 따옴표 안 역슬래시
    # v9: 따옴표 밖 'const ' 만 'let ' 으로 (따옴표 안·이름 끝은 그대로)
    assert kkumi.minify("const t = 'const a'; for (const k of x) myconst = 1;", let=True) == "let t='const a';for(let k of x)myconst=1;"
    assert kkumi.minify("const a = 1;") == "const a=1;"  # 다른 책갈피(통계·한 번에·서이추 등)는 그대로
    # v13 (11/25): 같은 묶음의 이어진 let 은 ',' 로 (안쪽 묶음·for 머리·let 아닌 문장 뒤·정규식 안 따옴표는 그대로)
    assert kkumi.minify("const a = 1;\nconst b = () => { const c = 2; const d = 3; return c; };\nconst e = /\"/g;\nconst f = 'x;let y';", let=True) == \
        "let a=1,b=()=>{let c=2,d=3;return c;},e=/\"/g,f='x;let y';"
    assert kkumi.minify("let a = 1;\nfoo();\nlet b = 2;\nfor (let i = 0; i < 2; i++) {}\nlet c = 3;", let=True) == "let a=1;foo();let b=2;for(let i=0;i<2;i++){}\nlet c=3;"
    assert kkumi._merge_let("let a=(1;let b=2;") == "let a=(1;let b=2;"  # 괄호가 안 맞으면 그대로


@needs_node
def test_bookmarklet_parses_and_matches_encode_uri() -> None:
    js = code()
    # 브라우저가 책갈피를 돌릴 때처럼 % 를 풀면 그 코드 · 만들기는 encodeURI 에 '#' 만 %23
    chk = "const c=process.argv[1],b=process.argv[2];new Function(c);" \
          "process.stdout.write(String('javascript:'+encodeURI(c).replace(/#/g,'%23')===b&&decodeURIComponent(b)==='javascript:'+c&&new URL(b).hash===''))"
    out = subprocess.run([NODE, "-e", chk, js, kkumi.bookmarklet()], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert out.stdout == "true"
    assert subprocess.run([NODE, "--check", str(STATIC / "kkumi.js")], capture_output=True).returncode == 0


# ---------------------------------------------------------------- 2) 가짜 글쓰기 화면
# 10/29 아이패드에서 본 네이버 에디터처럼: 붙여넣기 신호·툴바로 넣은 것은 맨 끝에 (포스트잇 안에 커서가 있으면 그 안에) · 위 정렬 단추는
# 지금 정렬과 마지막 글 덩어리를 바꿈 · 넣은 선은 지금 정렬을 따름 · 맨 아래 '본문 추가'는 맨 끝 새 줄(포스트잇에서 나옴) · 링크 팝업 · 발행 설정창 태그 칸.
INNER = r"""<html><body>
<div class="se-documentTitle"><p class="se-text-paragraph">제목</p></div>
<div class="se-content" contenteditable="true"><div class="se-component se-text"><p class="se-text-paragraph"><span class="se-placeholder __se_placeholder">글감과 함께 나의 일상을 기록해보세요!</span></p></div></div>
<div id="tb">
<button data-name="horizontal-line">선</button><button data-name="horizontal-line-select">v</button>
<button data-name="quotation">인용</button><button data-name="quotation-select">v</button>
<button data-name="oglink">링크</button>
<button class="publish_btn">발행</button>
<button class="se-canvas-bottom-button __edge-area">본문 추가</button>
<button data-value="left">왼</button><button data-value="center">가</button>
</div>
<script>
const C = document.querySelector('.se-content');
let inPostit = null, selected = null, align = 'left';
document.querySelector("[data-value='left']").onclick = () => { align = 'left'; const t = [...C.querySelectorAll('.se-component.se-text')].pop(); if (t && t.querySelector('.se-section')) t.querySelector('.se-section').className = 'se-section se-section-align-left'; };
document.querySelector("[data-value='center']").onclick = () => { align = 'center'; const t = [...C.querySelectorAll('.se-component.se-text')].pop(); if (t && t.querySelector('.se-section')) t.querySelector('.se-section').className = 'se-section se-section-align-center'; };
const add = el => { C.append(el); return el; };
const comp = (cls, html) => { const d = document.createElement('div'); d.className = 'se-component ' + cls; d.innerHTML = html; return d; };
C.addEventListener('paste', e => {
  e.preventDefault();
  // 사진 파일 붙여넣기 → 네이버처럼 올린 뒤 네이버 주소로 (11/09 아이패드 시험: blogfiles.pstatic.net · '대표' 뜸)
  if (e.clipboardData.files.length) { const c = add(comp('se-image', '<img src="data:image/svg+xml;base64,PHN2">')); setTimeout(() => { c.querySelector('img').src = 'https://blogfiles.pstatic.net/up.jpg'; }, 300); return; }
  const h = e.clipboardData.getData('text/html');
  const im = new DOMParser().parseFromString(h, 'text/html').querySelector('img');
  if (im) { add(comp('se-image', '<img src="' + im.getAttribute('src') + '">')); return; }
  const doc = new DOMParser().parseFromString(h, 'text/html');
  const ps = [...doc.body.querySelectorAll('p')];
  // 빈 첫 줄 정리
  const first = C.querySelector('.se-component.se-text');
  if (first && C.children.length === 1 && first.querySelector('.se-placeholder')) first.remove();
  for (const p of ps) {
    const t = p.textContent;
    if (inPostit) { const q = document.createElement('p'); q.className = 'se-text-paragraph'; q.innerHTML = p.innerHTML; inPostit.querySelector('.qbox').append(q); }
    else { const lastc = C.lastElementChild; if (lastc && /se-text/.test(lastc.className) && !lastc.textContent) { lastc.querySelector('p').textContent = t; continue; } const c = add(comp('se-text', '<div class="se-section se-section-align-' + align + '"><p class="se-text-paragraph"></p></div>')); c.querySelector('p').textContent = t; }
  }
});
const menu = (id, attrs, label, fn) => { if (document.getElementById(id)) return; const b = document.createElement('button'); b.id = id; for (const k in attrs) b.setAttribute(k, attrs[k]); b.textContent = label; b.onclick = () => { fn(); b.remove(); }; document.getElementById('tb').append(b); };
const selectComp = c => { selected = c; document.querySelectorAll('.fbar').forEach(x => x.remove());
  const bar = document.createElement('div'); bar.className = 'fbar'; bar.style.cssText = 'position:relative';
  const al = document.createElement('button'); al.className = 'zz-al'; al.textContent = '≡';
  al.onclick = () => { const o = document.createElement('button'); o.className = 'zz-opt'; o.setAttribute('data-value', 'center'); o.textContent = '가'; o.onclick = () => { selected.querySelector('.se-section').className = 'se-section se-section-align-center'; o.remove(); }; bar.append(o); };
  const st = document.createElement('button'); st.className = 'zz-st'; st.textContent = '—';
  const tr = document.createElement('button'); tr.className = 'zz-tr'; tr.textContent = '🗑'; tr.onclick = () => { if (selected) { selected.remove(); selected = null; } bar.remove(); };
  bar.append(al, st, tr); c.before(bar); };
// 하루치 v21: 진짜 SE ONE 툴바처럼 가로선 메뉴에 '구분선 2'(긴 선 line1 — data-value 'line1' · class se-horizontalLine-line1-toolbar-button)도
const hline = l => () => {
  const c = comp('se-horizontalLine se-l-' + l, '<div class="se-section se-section-align-' + align + '"><hr></div>');
  if (inPostit) { inPostit.after(c); inPostit = null; } else add(c);
  selectComp(c);
};
document.querySelector("[data-name='horizontal-line-select']").onclick = () => { menu('ld', {'data-value': 'default', 'data-name': 'horizontal-default'}, '기본', hline('default'));
  menu('l1', {'data-value': 'line1', 'data-name': 'line1', class: 'se-toolbar-option-horizontalLine-line1-button se-horizontalLine-line1-toolbar-button'}, '긴 선', hline('line1')); };
document.addEventListener('click', e => { if (e.target.getAttribute && e.target.getAttribute('data-name') === 'align') menu('ac', {'data-value': 'center'}, '가운데', () => { if (selected) selected.querySelector('.se-section').classList.add('se-section-align-center'); }); }, true);
document.querySelector("[data-name='quotation-select']").onclick = () => menu('qp', {'data-value': 'quotation_postit'}, '포스트잇', () => {
  const c = add(comp('se-quotation se-l-quotation_postit', '<div class="qbox"></div>')); inPostit = c;
});
document.querySelector("[data-name='oglink']").onclick = () => {
  const pop = document.createElement('div'); pop.className = 'se-popup-oglink';
  pop.innerHTML = '<input placeholder="URL"><button class="se-popup-oglink-button">검색</button><button class="se-popup-button-confirm">확인</button>';
  document.body.append(pop);
  pop.querySelector('.se-popup-oglink-button').onclick = () => { const i = document.createElement('img'); pop.append(i); };
  pop.querySelector('.se-popup-button-confirm').onclick = () => { const u = pop.querySelector('input').value; const c = comp('se-oglink', '<a>' + u + '</a>'); if (inPostit) { inPostit.after(c); inPostit = null; } else add(c); pop.remove(); };
};
document.querySelector('.se-canvas-bottom-button').onclick = () => { inPostit = null; add(comp('se-text', '<div class="se-section se-section-align-' + align + '"><p class="se-text-paragraph"></p></div>')); };
document.querySelector('.publish_btn').onclick = () => { if (document.getElementById('tg')) return; const d = document.createElement('div'); d.id='tg'; d.innerHTML='<div class="option_category"><button>셀럽 패션</button></div><ul class="category_list" style="display:none"><li><span>셀럽 패션</span></li><li><span>ㄴ 하위 카테고리 셀럽 소식</span></li><li><label><span style=\"position:absolute;width:1px;height:1px;overflow:hidden\">하위 카테고리</span>드라마 패션</label></li><li><span>드라마, 예능</span></li><li><span>레전드 다시 보기</span></li><li><label><span style=\"position:absolute;width:1px;height:1px;overflow:hidden\">하위 카테고리</span>배우의 레전드작</label></li><li><span>해외OTT 드라마</span></li><li><label><span style=\"position:absolute;width:1px;height:1px;overflow:hidden\">하위 카테고리</span>해외·OTT 드라마</label></li><li><label><span style=\"position:absolute;width:1px;height:1px;overflow:hidden\">하위 카테고리</span>스포츠·버라이어티 예능</label></li></ul><span class="chips"></span><input class="tag_input">'; document.body.append(d);
  const cb = d.querySelector('.option_category button'), ul = d.querySelector('.category_list');
  cb.onclick = () => { ul.style.display = ul.style.display === 'none' ? 'block' : 'none'; };  // 누르면 열고 한 번 더 누르면 닫힘
  ul.querySelectorAll('li').forEach(li => { li.onclick = () => { cb.textContent = li.textContent.replace(/ㄴ 하위 카테고리 |하위 카테고리/, ''); ul.style.display = 'none'; }; });
  d.querySelector('input').addEventListener('keydown', e => { if (e.key === 'Enter') { d.querySelector('.chips').textContent += ' #' + e.target.value; e.target.value=''; } }); };
</script></body></html>
"""

# 대시보드 '본문 복사'와 같은 모양 (Blog-Auto paste 표시 줄 모드): 가운데 글 · \u2063 줄 = 구분선 자리 · 인용구 · 주소 줄 · 끝에 \u2064 태그 줄
PASTED = "<p style=\"text-align:center\">[\uc2dc\ud5d8 2] \uac00\uc6b4\ub370 \uc815\ub82c \uae00 \u2014 \uc800\uc7a5\ud558\uc9c0 \uc54a\ub294 \uae00</p><p style=\"text-align:center\"><br></p><p style=\"text-align:center\">\uac00\uc6b4\ub370 \uc815\ub82c \uccab \ubb38\ub2e8\uc774\uc5d0\uc694.</p><p style=\"text-align:center\">\ub458\uc9f8 \uc904\ub3c4 \uac00\uc6b4\ub370\uc608\uc694.</p><p>\u2063</p><p style=\"text-align:center\">\uad6c\ubd84\uc120 \uc544\ub798\ub3c4 \uac00\uc6b4\ub370\uc608\uc694.</p><blockquote><p style=\"text-align:center\">\ud3ec\uc2a4\ud2b8\uc787 \uae00\uc774\uc5d0\uc694.</p><p style=\"text-align:center\">\ub458\uc9f8 \uc904\uc774\uc5d0\uc694.</p></blockquote><p style=\"text-align:center\">\ud3ec\uc2a4\ud2b8\uc787 \uc544\ub798 \uac00\uc6b4\ub370 \ubb38\ub2e8\uc774\uc5d0\uc694.</p><p style=\"text-align:center\">https://t.me/Derens_tip</p><p style=\"text-align:center\">\uce74\ub4dc \uc544\ub798 \uac00\uc6b4\ub370 \ubb38\ub2e8\uc774\uc5d0\uc694.</p><p>\u2063</p><p style=\"text-align:center\">\ub9c8\uc9c0\ub9c9 \uac00\uc6b4\ub370 \ubb38\ub2e8\uc774\uc5d0\uc694.</p><p>\u2064\u200d\u200d\u200d\u200c\u200d\u200c\u200d\u200c\u200d\u200c\u200d\u200d\u200c\u200c\u200c\u200c\u200d\u200c\u200c\u200c\u200c\u200c\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200d\u200c\u200c\u200d\u200d\u200c\u200d\u200c\u200d\u200c\u200d\u200d\u200c\u200d\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200c\u200d\u200d\u200d\u200c\u200c\u200c\u200d\u200d\u200c\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200d\u200c\u200c\u200c\u200d\u200c\u200d\u200d\u200d\u200c\u200c\u200d\u200d\u200d\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200d\u200c\u200d\u200d\u200d\u200d\u200c\u200c\u200d\u200d\u200c\u200c\u200c\u200c\u200c\u200d\u200c\u200c\u200c\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200c\u200d\u200d\u200d\u200c\u200c\u200c\u200d\u200d\u200c\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200c\u200d\u200d\u200d\u200c\u200c\u200d\u200d\u200d\u200d\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200c\u200d\u200d\u200d\u200c\u200d\u200c\u200c\u200c\u200c\u200d\u200d\u200c\u200c\u200d\u200d\u200d\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200c\u200d\u200c\u200d\u200c\u200d\u200d\u200c\u200d\u200d\u200d\u200d\u200c\u200d\u200d\u200d\u200c\u200c\u200c\u200c\u200c\u200d\u200c\u200c\u200c\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200d\u200c\u200d\u200d\u200c\u200c\u200c\u200d\u200d\u200c\u200c\u200c\u200c\u200d\u200c\u200d\u200d\u200d\u200d\u200c\u200d\u200c\u200d\u200c\u200d\u200c\u200d\u200d\u200c\u200c\u200c\u200c\u200d\u200c\u200c\u200c\u200d\u200c\u200c\u200c\u200d\u200d\u200d\u200c\u200d\u200d\u200c\u200d\u200d\u200c\u200c\u200d\u200c\u200d\u200c\u200c\u200d\u200c\u200d\u200d\u200d\u200d\u200c\u200c</p>"

RUN = r"""
const {chromium} = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  const alerts = [];
  p.on('dialog', async d => { alerts.push(d.message()); await d.accept(); });
  const [inner, code, pasted] = process.argv.slice(1), out = {};
  await p.setContent('<iframe id="mainFrame" style="width:900px;height:700px"></iframe>');
  await p.$eval('iframe', (f, h) => { f.srcdoc = h; }, inner);
  const frame = await (await p.waitForSelector('iframe')).contentFrame();
  await frame.waitForSelector('.se-content');
  p.evaluate(code);
  await frame.waitForSelector('[aria-label="여기에 붙여넣기"]');
  await frame.evaluate(h => { const box = document.querySelector('[aria-label="여기에 붙여넣기"]'), dt = new DataTransfer();
    dt.setData('text/html', h); dt.setData('text/plain', 'x');
    box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: dt})); }, pasted);
  for (let i = 0; i < 400 && !alerts.length; i++) await p.waitForTimeout(100);
  out.alert = alerts[0] || '';
  out.comps = await frame.evaluate(() => [...document.querySelectorAll('.se-content > .se-component')].map(c => {
    const k = /horizontalLine/.test(c.className) ? 'LINE' : /quotation/.test(c.className) ? 'POSTIT' : /oglink/.test(c.className) ? 'CARD' : 'TEXT';
    const al = /align-center/.test((c.querySelector('.se-section') || {}).className || '') ? ' C' : '';
    return k + al + (k === 'LINE' ? '' : ' ' + c.textContent.trim().slice(0, 14));
  }).filter(x => x !== 'TEXT  ' && x !== 'TEXT C ' && x.trim() !== 'TEXT'));
  out.tags = await frame.evaluate(() => (document.querySelector('.chips') || {}).textContent || '');
  out.cat = await frame.evaluate(() => (document.querySelector('.option_category button') || {}).textContent || '');
  await p.setContent('<p>다른 화면</p>');
  const n = alerts.length;
  await p.evaluate(code);
  for (let i = 0; i < 50 && alerts.length === n; i++) await p.waitForTimeout(100);
  out.elsewhere = alerts.slice(n);
  console.log(JSON.stringify(out));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""


def _playwright_env() -> dict[str, str] | None:
    if NODE is None:
        return None
    env = dict(os.environ)
    roots = [str(Path(NODE).resolve().parents[1] / "lib" / "node_modules")]
    if npm := shutil.which("npm"):
        try:
            roots.append(subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=20).stdout.strip())
        except (OSError, subprocess.SubprocessError):
            pass
    env["NODE_PATH"] = os.pathsep.join(r for r in [env.get("NODE_PATH", ""), *roots] if r)
    ok = subprocess.run([NODE, "-e", "const {chromium}=require('playwright');chromium.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"],
                        capture_output=True, env=env, timeout=60)
    return env if ok.returncode == 0 else None


def test_bookmarklet_builds_the_post_top_down_on_a_mock_editor() -> None:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    out = subprocess.run([NODE, "-e", RUN, INNER, code(), PASTED], capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["alert"].startswith("모두 됐어요") and "링크 카드 1/1 · 구분선 2/2 · 포스트잇 1/1 · 태그 3/3" in got["alert"], got["alert"]
    assert "포스트잇: 글 안 → 나옴" in got["alert"]
    kinds = [c.split(" ")[0] for c in got["comps"]]
    assert [k for i, k in enumerate(kinds) if not (k == "TEXT" and i and kinds[i - 1] == "TEXT")] == \
        ["TEXT", "LINE", "TEXT", "POSTIT", "TEXT", "CARD", "TEXT", "LINE", "TEXT"], got["comps"]  # 맨 끝에 차례로 쌓아 원래 차례 그대로
    assert all(c.startswith("LINE C") for c in got["comps"] if c.startswith("LINE"))  # 가운데 글 → 가운데 선
    assert any("포스트잇 글이에요" in c for c in got["comps"] if c.startswith("POSTIT"))  # 인용구 글은 포스트잇 안에
    # v18: 주소 줄을 본문에 붙이지 않고 바로 링크 카드로 만듦 (카드 밖에 주소 글자가 남지 않음)
    assert sum(k == "CARD" for k in kinds) == 1 and not any(c.startswith("TEXT") and "https://t.me" in c for c in got["comps"])
    assert got["tags"].split() == ["#가운데시험", "#데런로그", "#책갈피"]
    assert got["elsewhere"] == ["꾸미기: 글쓰기 화면이 아니에요"]


# 라커룸 소제목 (주인 11/14 16:4x 벤치마킹 — 인용구 안 19px 굵게): 책갈피가 인용구 줄을 다시 쓸 때 글자 크기·굵게를 살림 (Blog-Auto kkumi_v4.js qline)
HEAD_PASTED = ('<p>첫 문단이에요.</p>'
               '<blockquote><p style="text-align:center"><span style="font-size:19px"><b>1. 9회말에 뒤집힌 경기</b></span></p></blockquote>'
               '<p>가운데 문단이에요.</p>'
               '<blockquote><p><span style="font-size:19px; color:#333"><strong>2. 다음 주 일정</strong></span></p></blockquote>'
               '<p>표 앞 문단이에요.</p>'
               '<blockquote><p>순위 | 팀 | 승</p><p>1 | 가 | 80</p></blockquote>'
               '<p>끝 문단이에요.</p>')
HEAD_RUN = RUN.replace("out.tags =", "out.quotes = await frame.evaluate(() => [...document.querySelectorAll('.se-quotation .qbox')].map(q => q.innerHTML));out.tags =")


def test_quote_lines_keep_size_and_bold_and_a_table_quote_stays_plain() -> None:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    out = subprocess.run([NODE, "-e", HEAD_RUN, INNER, code(), HEAD_PASTED], capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["alert"].startswith("모두 됐어요") and "포스트잇 3/3" in got["alert"], got["alert"]
    assert got["alert"].rstrip().endswith(f"v{kkumi.version()}")  # 어느 판이 돌았는지 끝 줄에
    q = got["quotes"]
    assert len(q) == 3
    for h, text in zip(q[:2], ("1. 9회말에 뒤집힌 경기", "2. 다음 주 일정"), strict=True):  # 소제목: 19px + 굵게 둘 다 (strong·색은 b 로 다시 씀)
        assert h.count('<span style="font-size:19px"><b>') == 1 and f"<b>{text}</b></span>" in h, h
        assert "color" not in h and "strong" not in h
    assert "font-size" not in q[2] and "<b>" not in q[2] and "순위 | 팀 | 승" in q[2] and "1 | 가 | 80" in q[2]  # 표 인용구는 글자만


@needs_node
def test_pieces_build_quote_html_with_qline() -> None:
    """크롬 없이도: pieces() 가 만드는 인용구 조각 — 크기·굵게만 남기고 글자를 다시 씀 (다른 꾸밈·태그는 버림 · 글자는 이스케이프)."""
    src = kkumi.SRC.read_text(encoding="utf-8")
    m = __import__("re").search(r"^const qline = .*$", src, __import__("re").M)
    assert m and "const esc = " in src
    esc = __import__("re").search(r"^const esc = .*$", src, __import__("re").M).group(0)
    um = __import__("re").search(r"^const um = .*$", src, __import__("re").M).group(0)  # 12/23 검수: 인용구 글자에서 큰 따옴표 소제목 표시(\u2061)를 뺌
    js = esc + "\n" + um + "\n" + m.group(0) + r"""
const P = (html, text, bold) => ({outerHTML: html, textContent: text, querySelector: () => bold ? {} : null});
console.log(JSON.stringify([
  qline(P('<p><span style="font-size:19px"><b>1. 소제목</b></span></p>', ' 1. 소제목 ', true)),
  qline(P('<p style="font-weight:700;font-size: 19px">굵은 줄</p>', '굵은 줄', false)),
  qline(P('<p>순위 | 팀</p>', '순위 | 팀', false)),
  qline(P('<p><b>a<c & d</b></p>', 'a<c & d', true)),
  qline(P('<p>\u2061<span style="font-size:19px"><b>「큰 소제목」</b></span></p>', '\u2061「큰 소제목」', true)),
]));"""
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == ['<p><span style="font-size:19px"><b>1. 소제목</b></span></p>',
                                      '<p><span style="font-size:19px"><b>굵은 줄</b></span></p>', "<p>순위 | 팀</p>", "<p><b>a&lt;c &amp; d</b></p>",
                                      '<p><span style="font-size:19px"><b>「큰 소제목」</b></span></p>']


# ---------------------------------------------------------------- 3) 대시보드
@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


async def test_kkumi_api_needs_login_and_static_file_is_public(bot: DealBot) -> None:
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.7"}
    assert (await bot.web.dispatch("GET", "/dashboard/api/kkumi", anon))[0] == 401
    status, v, _ = await get_json(bot, "/dashboard/api/kkumi", session_headers(bot))
    assert status == 200 and v == kkumi.view(bot.db) and v["ack"] is False and v["ver"] == kkumi.ver()
    res = await bot.web.dispatch("GET", "/dashboard/static/kkumi.js", {})
    assert res[0] == 200 and res[2].startswith("text/javascript") and res[3]["X-Content-Type-Options"] == "nosniff"


@needs_node
def test_connect_tab_install_section_copies_the_code(bot: DealBot, tmp_path: Path) -> None:
    write_export(tmp_path / "blogauto.json")
    view = logins.view(bot)
    shim = LG_SHIM.replace("global.window = {addEventListener() {}};",
                           "const clip = []; global.window = {addEventListener() {}, navigator: {clipboard: {writeText: async t => { clip.push(t); }}}};")
    shim = shim.replace("return url === '/dashboard/api/logins'",
                        "if (url === '/dashboard/api/kkumi') return {status: 200, json: async () => KK}; return url === '/dashboard/api/logins'")
    shim = shim.replace("const VIEW = JSON.parse(process.argv[2]);", "const VIEW = JSON.parse(process.argv[2]), KK = JSON.parse(process.argv[3]);")
    flow = shim.split("  const box = () =>")[0] + r"""
  const box = () => main.children.find(c => c.attrs.id === 'lgp');
  // 주인 11/16 14시: 꾸미기는 접기 없이 맨 위 카드 (연결 탭을 열면 바로 받음) · 그 아래 접기 = 이웃 한 번에 · 따로 쓰고 싶을 때
  await tick(); await tick();
  const kb = () => box().all(c => c.className === 'kb')[0];
  out.head = kb().all(c => c.tagName === 'H3').map(c => c.textContent);
  out.folds = box().all(c => c.className === 'fold kf').map(c => c.textContent);
  out.steps = box().all(c => c.tagName === 'LI').map(c => c.textContent);
  out.notes = kb().all(c => c.className === 'note').map(c => c.textContent);
  out.order = kb().children.map(c => c.tagName + ':' + c.textContent.slice(0, 6));
  out.ack = box().all(c => c.tagName === 'BUTTON' && /^설치했어요|설치됨/.test(c.textContent)).map(c => [c.textContent, 'disabled' in c.attrs]);
  box().all(c => c.tagName === 'BUTTON' && c.textContent === '코드 복사')[0].click();
  await tick();
  out.clip = clip; out.toast = toast.textContent;
  main.replaceChildren(new E('div'));  // app.js 가 연결 탭을 다시 그려도 카드는 그대로 · 다시 받지 않음
  await tick();
  out.keep = box().all(c => c.className === 'kb').length;
  out.calls = calls.filter(c => c.url === '/dashboard/api/kkumi').length;
  out.text = box().textContent;
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""
    out = subprocess.run([NODE, "-e", flow, str(STATIC / "logins.js"), json.dumps(view, ensure_ascii=False), json.dumps(kkumi.view())],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    v = kkumi.version()
    assert got["head"] == [f"꾸미기 책갈피 (v{v})"] and len(got["folds"]) == 2
    assert got["folds"][0].startswith("★ 하루치 한 번에 (전부) 버튼 설치 — 발행 + 통계 보내기 + 이웃 추가")  # 주인 12/28 — 책갈피 하나 (옛 하루치·이웃 한 번에는 접기 안)
    assert got["folds"][1] == "따로 쓰고 싶을 때 (옛 하루치 발행만 · 이웃 한 번에 · 이웃 관리 · 통계 보내기 · Ably 랭킹)"
    assert got["steps"] == list(kkumi.STEPS) and got["clip"] == [kkumi.bookmarklet()] and got["toast"].startswith("복사했어요")
    assert got["notes"][1:] == [kkumi.check_line(), kkumi.USE] and f"맨 아래가 v{v}" in got["notes"][1]
    assert [o.split(":")[0] for o in got["order"]] == ["H3", "P", "BUTTON", "OL", "P", "BUTTON", "P"] and got["order"][2] == "BUTTON:코드 복사"  # 코드 복사 → 3단계 → 판 확인
    assert got["keep"] == 1 and got["calls"] == 1 and "글쓰기 한 번에" not in got["text"] and "X 도우미" not in got["text"]
    assert got["ack"] == [[f"설치했어요 (v{v})", False]]  # 새 판 알림을 끄는 단추 (11/14 — kkumi.installed {ver})
    lg = (STATIC / "logins.js").read_text(encoding="utf-8")
    assert "action: 'kkumi.installed', args: {ver: b.d.ver}" in lg and "b.d.ack ? `v${b.d.version} 설치됨 ✓`" in lg


PHOTO_RUN = RUN.replace("const [inner, code, pasted] = process.argv.slice(1), out = {};",
                        "const [inner, code, pasted] = process.argv.slice(1), out = {};"
                        "await p.route('**/media/**', r => r.fulfill({status: 200, contentType: 'image/jpeg', body: Buffer.from([255, 216, 255, 217]),"
                        " headers: {'Access-Control-Allow-Origin': '*'}}));") \
    .replace("out.tags =", "out.imgs = await frame.evaluate(() => [...document.querySelectorAll('.se-component.se-image img')].map(i => i.src));out.tags =")


def test_bookmarklet_uploads_our_photos_as_files_and_keeps_others_as_address() -> None:
    """주인 11/09: 꾸미기로 붙인 사진이 서버 주소로 남아 대표 사진이 안 됨 → 우리 공개 사진은 받아서 파일로 붙여 네이버에 올림.
    우리 사진 모양이 아닌 주소는 받지 않고 예전처럼 주소로."""
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    ours = "https://52-79-136-64.sslip.io/media/blog_issue_267_1_b6af4b78.jpg"
    other = "https://example.com/x.jpg"
    pasted = (f'<p style="text-align:center">첫 글이에요.</p><p style="text-align:center"><img src="{ours}"></p>'
              f'<p style="text-align:center">가운데 글이에요.</p><p style="text-align:center"><img src="{other}"></p><p>끝 글이에요.</p>')
    out = subprocess.run([NODE, "-e", PHOTO_RUN, INNER, code(), pasted], capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["imgs"] == ["https://blogfiles.pstatic.net/up.jpg", other], got
    assert "사진 1/2" in got["alert"] and "사진 주소로" in got["alert"], got["alert"]



def _tags_line(tags: list[str], category: str) -> str:
    """Blog-Auto paste.tags_line 과 같은 모양 (카테고리 + \\x01 + 태그 → 비트 → 안 보이는 글자)."""
    bits = "".join(f"{b:08b}" for b in (category + "\x01" + " ".join(tags)).encode("utf-8"))
    return "<p>\u2064" + bits.replace("0", "\u200c").replace("1", "\u200d") + "</p>"


def test_bookmarklet_picks_the_category_in_the_publish_layer() -> None:
    """주인 11/09 '카테고리가 다 셀럽 패션으로': 태그 줄 앞 카테고리를 발행창에서 고름 (하위 카테고리 말·'ㄴ' 무시)."""
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    pasted = '<p style="text-align:center">첫 글이에요.</p><p>끝 글이에요.</p>' + _tags_line(["아일릿", "키링"], "셀럽 소식")
    out = subprocess.run([NODE, "-e", RUN, INNER, code(), pasted], capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["cat"] == "셀럽 소식" and "카테고리 셀럽 소식" in got["alert"] and "태그 2/2" in got["alert"], got


def test_bookmarklet_picks_a_sub_category_whose_label_has_a_hidden_prefix() -> None:
    """11/10 아이패드: 네이버 하위 카테고리는 <label><span 숨김>하위 카테고리</span>드라마 패션</label> — 글자가 자식 칸 밖이라
    '맨 끝 칸'만 보던 꾸미기가 '카테고리 목록에 없음'으로 넘어감 → 이름이 맞는 가장 안쪽 칸을 누른다. 쉼표 든 이름도."""
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    for cat in ("드라마 패션", "드라마, 예능"):
        pasted = '<p style="text-align:center">첫 글이에요.</p><p>끝 글이에요.</p>' + _tags_line(["신민아"], cat)
        out = subprocess.run([NODE, "-e", RUN, INNER, code(), pasted], capture_output=True, text=True, timeout=120, env=env)
        assert out.returncode == 0, out.stderr
        got = json.loads(out.stdout)
        assert got["cat"] == cat and f"카테고리 {cat}" in got["alert"] and "목록에 없음" not in got["alert"], got


def test_bookmarklet_category_ignores_spaces_and_middle_dots_exact_first() -> None:
    """주인 11/18 카테고리 화면: 실제 이름 '레전드 다시 보기'인데 글은 '레전드 다시보기' → 띄어쓰기·가운뎃점(ㆍ・ 등)을 빼고 비교 ·
    하위 카테고리도 · 똑같은 이름이 있으면 그것 먼저 ('해외OTT 드라마' 와 '해외·OTT 드라마' 가 같이 있을 때)."""
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    for want, real in (("레전드 다시보기", "레전드 다시 보기"), ("배우의레전드작", "배우의 레전드작"),
                       ("스포츠ㆍ버라이어티 예능", "스포츠·버라이어티 예능"), ("해외OTT 드라마", "해외OTT 드라마"),
                       ("해외·OTT 드라마", "해외·OTT 드라마")):
        pasted = '<p style="text-align:center">첫 글이에요.</p><p>끝 글이에요.</p>' + _tags_line(["도깨비"], want)
        out = subprocess.run([NODE, "-e", RUN, INNER, code(), pasted], capture_output=True, text=True, timeout=120, env=env)
        assert out.returncode == 0, out.stderr
        got = json.loads(out.stdout)
        assert got["cat"] == real and "목록에 없음" not in got["alert"] and "확인 못 함" not in got["alert"], (want, got)


async def test_new_version_banner_until_installed_is_sent(bot: DealBot, tmp_path: Path) -> None:
    """주인 11/14 — 책갈피는 주인이 다시 복사·저장해야 바뀜: 지금 판을 '설치했어요' 하기 전까지 routine.view()['kkumi_new'] 가 참."""
    from dash_helpers import post_json
    from dealbot.dashboard import routine

    write_export(tmp_path / "blogauto.json")
    h = session_headers(bot)
    assert kkumi.is_new(bot.db) and routine.view(bot)["kkumi_new"] is True
    status, body, _ = await post_json(bot, "/dashboard/api/action", {"action": "kkumi.installed", "args": {"ver": "0" * 10}, "cid": "c_oldver1", "ctoken": None}, h)
    assert status == 200 and body["status"] == "error" and "다시" in body["text"] and kkumi.is_new(bot.db)  # 옛 지문은 받지 않음
    for bad in ({}, {"ver": "zz"}, {"ver": 5}, {"ver": kkumi.ver().upper() + "x"}):
        status, body, _ = await post_json(bot, "/dashboard/api/action", {"action": "kkumi.installed", "args": bad, "cid": None, "ctoken": None}, h)
        assert status == 400 and body["code"] == "bad_args"
    status, body, _ = await post_json(bot, "/dashboard/api/action", {"action": "kkumi.installed", "args": {"ver": kkumi.ver()}, "cid": "c_newver1", "ctoken": None}, h)
    assert status == 200 and body["status"] == "ok" and f"v{kkumi.version()}" in body["text"]
    assert bot.db.kv_get(kkumi.KV_ACK) == kkumi.ver() and not kkumi.is_new(bot.db) and routine.view(bot)["kkumi_new"] is False
    _s, v, _ = await get_json(bot, "/dashboard/api/kkumi", h)
    assert v["ack"] is True and v["version"] == kkumi.version()
    bot.db.kv_set(kkumi.KV_ACK, "f" * 10)  # 코드가 바뀌면(지문이 달라지면) 다시 알림
    assert routine.view(bot)["kkumi_new"] is True


def test_slow_upload_is_never_pasted_again_by_address() -> None:
    """주인 11/24 10:28 라커룸 '하루치 한 번에' 5/5 김혜성 글 '똑같은 사진이 여러 개': 사진 파일이 30초 안에 다 안 올라가면 v10 은
    주소로 한 번 더 붙였다 → 늦게 올라간 파일 + 주소 사진 = 같은 사진 두 장. v11: 사진 칸이 생겼으면 올라갈 때까지 기다리고 주소로 또 넣지 않음."""
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    ours = "https://52-79-136-64.sslip.io/media/blog_hotdeal_522_1_b6af4b78.jpg"
    pasted = f'<p>첫 글이에요.</p><p style="text-align:center"><img src="{ours}"></p><p>끝 글이에요.</p>'
    slow = INNER.replace("c.querySelector('img').src = 'https://blogfiles.pstatic.net/up.jpg'; }, 300)",
                         "c.querySelector('img').src = 'https://blogfiles.pstatic.net/up.jpg'; }, 34000)")
    assert slow != INNER
    run = PHOTO_RUN.replace("for (let i = 0; i < 400 && !alerts.length; i++)", "for (let i = 0; i < 900 && !alerts.length; i++)")
    assert run != PHOTO_RUN
    out = subprocess.run([NODE, "-e", run, slow, code(), pasted], capture_output=True, text=True, timeout=180, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["imgs"] == ["https://blogfiles.pstatic.net/up.jpg"], got  # 한 장만 (주소로 또 붙인 사진 없음)
    assert "사진 1/1" in got["alert"] and "사진 주소로" not in got["alert"], got["alert"]


def test_tags_go_in_the_naver_form_and_a_dropped_tag_is_tried_once_more() -> None:
    """주인 11/24 10:32 드라마 1/5 '태그 13/14': 네이버 태그 칸은 문장부호·빈칸이 든 태그를 받지 않고(칸에 글이 남음) 대소문자만 다른 태그는 하나로 —
    v11: 넣기 전에 글자·숫자·_ 만 남기고 겹친 것 빼고 · 비교도 같은 꼴로 · 안 들어간 태그는 한 번 더 · 그래도 없으면 이름을 알림에."""
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    naver = INNER.replace(
        "d.querySelector('input').addEventListener('keydown', e => { if (e.key === 'Enter') { d.querySelector('.chips').textContent += ' #' + e.target.value; e.target.value=''; } }); };",
        "let late = 1; d.querySelector('input').addEventListener('keydown', e => { if (e.key !== 'Enter') return; const v = e.target.value, ch = d.querySelector('.chips');"
        " if (/[^\\p{L}\\p{N}_]/u.test(v)) return;"  # 받지 않음 — 칸에 글이 남음
        " if (v === '늦게' && late) { late = 0; return; }"  # 처음 한 번은 Enter 를 놓침
        " if (ch.textContent.toLowerCase().split('#').map(x => x.trim()).includes(v.toLowerCase())) { e.target.value = ''; return; }"
        " ch.textContent += ' #' + v; e.target.value = ''; }); };")
    assert naver != INNER
    pasted = '<p>첫 글이에요.</p><p>끝 글이에요.</p>' + _tags_line(["닥터X:하얀마피아의시대", "닥터x하얀마피아의시대", "15.2%최종회", "늦게", "#?"], "셀럽 소식")
    out = subprocess.run([NODE, "-e", RUN, naver, code(), pasted], capture_output=True, text=True, timeout=120, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["tags"].split() == ["#닥터X하얀마피아의시대", "#152최종회", "#늦게"], got
    assert "태그 3/3" in got["alert"] and "태그 빠짐" not in got["alert"], got["alert"]
