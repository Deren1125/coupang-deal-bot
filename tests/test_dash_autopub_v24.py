"""하루치 한 번에 v24 (주인 12/27 16:1x·17:00 진짜 아이패드 v23 · SE ONE 1.81.0 — '글 차례가 원고와 달라요' 가 자주 뜸).

① 16:1x 「굿파트너2, 장나라·김혜윤, 첫 회 8.4%에서 12회 17.5%로 자체 최고」 (드라마 · 끝 「함께 보면」 링크 카드):
   화면에서 카드가 앞 글 줄 「다른 드라마의 시청률 흐름도 …」 가운데 들어가 그 줄이 끊김 (진짜 잘못 — 멈춘 것은 맞음).
   까닭: 카드는 툴바로 커서 자리에 들어가는데, 1.81.0 의 focusComponentById 는 화면만 옮기고 커서는 그대로 · 붙인 뒤 커서가 다른 곳으로 가 있으면
   end() 가 커서를 끝에 못 두고도 카드를 넣었음. 모의 화면(진짜 1.81.0)에서 붙인 뒤 커서를 그 줄 가운데로 옮겨 두면 그대로 재현:
   v23 화면 '… 글 카드 글' / 원고 '… 글 카드'.
   v24: 끝이 아니면 빈 글을 붙이고 · 그래도 아니면 마지막 글 줄 오른쪽 끝을 한 번 누름(1.81.0 은 눌린 자리로 커서를 옮김) · 손댈 때마다 0.4초 뒤 다시 봄 ·
   끝내 끝이 아니면 카드는 넣지 않고 건너뜀 (글 줄을 끊지 않게 — 원래 차례에서도 뺌).
② 17:00 「투어스 일정, …」 (큰 따옴표 소제목 둘이 빈 줄만 사이에 두고 연달아): 보이는 글 없는 빈 줄 조각(<p><br></p> 만 — 인용구·선·카드 사이, 사진만 끼어도)은
   화면에서는 글 부품으로 안 보이는데 원래 차례(want)에는 '글'로 들어가 늘 어긋났음: 화면 '인용구 선 인용구' / 원고 '인용구 선 글 인용구' (잘못이 아닌데 멈춤).
   v24: 원래 차례에서 빈 줄 조각을 뺌 (에디터 길 판 API_PATCHES) — 진짜 빠진·더 든 부품은 그대로 멈춤.
③ 멈춤 글에 처음 다른 자리: '글 차례가 원고와 달라요 <몇째(0부터)>:<화면>/<원고>'.
끈 판(v19)은 글자 하나 다르지 않음 (test_dash_autopub_v20 지문)."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest
from tests import test_dash_autopub as ta
from tests.test_dash_kkumi import NODE, _playwright_env

from dealbot.dashboard import autopub, kkumi

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")
FIX = Path(__file__).parent / "fixtures"
CARD_URL = "https://blog.naver.com/ttrot2026/224100000001"
LEAD = "다른 드라마의 시청률 흐름도 <b>함께 보면 좋아요</b>."
B = "<p><br></p>"
HEAD = '<blockquote><p style="text-align:center">\u2061<span style="font-size:19px"><b>{}</b></span></p></blockquote><p>\u2063\u2061</p>'


def _img(blog: str, n: int) -> str:
    return f'<p style="text-align:center"><img src="https://dash.test/media/blog_{blog}_9_{n}_abcdef12.jpg"></p>'


def _drama() -> dict:
    """Blog-Auto 드라마(트로트 블로그 channel.rich_blocks) 묶음 (tests/fixtures/blogauto_paste_1227_finance.json — Blog-Auto paste.package) 끝에
    주인 두 글의 꼴을 더함: 큰 따옴표 소제목 둘이 빈 줄만 사이에 두고 연달아 (투어스) · 소제목 밑 사진만 있고 바로 다음 소제목 · 끝 「함께 보면」 앞 글 줄 +
    확인 꼬리 줄 + 「함께 보면 좋은 글」 + 이 블로그 글 카드 (channel.py C4 — 굿파트너2)."""
    d = json.loads((FIX / "blogauto_paste_1227_finance.json").read_text(encoding="utf-8"))
    h = d["html"]
    i = h.index("<p>\u2064")
    add = (B + HEAD.format("새해 첫 무대는 하노이,") + B + B + B + HEAD.format("봄에는 베루나 돔") + B + _img("finance", 21) + B + B
           + HEAD.format("다음 무대는 도쿄") + B + '<p style="text-align:center;font-size:16px">12월 31일 도쿄에서 MC 를 맡습니다.</p>' + B
           + f'<p style="text-align:center;font-size:16px">{LEAD}</p>'
           + '<p style="text-align:center;font-size:13px"><span style="color:#999999">12월 27일(일) 확인 · 일정이 바뀌면 공식 공지가 우선</span>&nbsp;</p>'
           + B + '<p style="text-align:center;font-size:16px"><b>함께 보면 좋은 글</b>&nbsp;</p>' + f"<p>{CARD_URL}</p>")
    return {"title": "굿파트너2, 장나라·김혜윤, 첫 회 8.4%에서 12회 17.5%로 자체 최고", "html": h[:i] + add + h[i:]}


def _pick() -> dict:
    """데런픽(blogauto/pick_rich) 묶음 (blogauto_paste_1227_issue.json) — 끝에 사진 뒤 빈 줄만 두고 큰 따옴표 소제목 (빈 줄 조각이 부품 사이에)."""
    d = json.loads((FIX / "blogauto_paste_1227_issue.json").read_text(encoding="utf-8"))
    h = d["html"]
    i = h.index("<p>\u2064")
    add = B + B + HEAD.format("투어스 일정") + B + _img("issue", 31) + B + B + HEAD.format("12월 31일 가요대제전") + B + "<p>도쿄에서 MC 를 맡아요.</p>"
    return {"title": d["title"], "html": h[:i] + add + h[i:]}


# 가짜 링크 카드 툴바 (모의 화면에는 네이버 링크 미리보기 서버가 없음): 꾸미기 card1 이 찾는 단추·창·미리보기·확인 → 진짜 1.81.0 insertComponents (커서 자리에 넣음 — 툴바 카드와 같은 자리)
# mid 면 커서를 보지 않고 첫 본문 부품 자리에 넣음 (진짜 잘못 — 멈춰야 함)
OG = r"""<script>
setInterval(() => document.querySelectorAll("button[data-name='oglink'],button.se-oglink-toolbar-button").forEach(b => { if (b.id !== 'fog') { b.removeAttribute('data-name'); b.classList.remove('se-oglink-toolbar-button'); b.style.display = 'none'; } }), 300);
document.addEventListener('DOMContentLoaded', () => { const b = document.createElement('button'); b.id = 'fog'; b.dataset.name = 'oglink'; b.textContent = 'og'; b.style.cssText = 'position:absolute;right:4px;top:4px;z-index:9'; document.body.append(b);
  b.onclick = () => { const pop = document.createElement('div'); pop.className = 'se-popup-oglink'; pop.style.cssText = 'position:absolute;left:10px;top:10px;z-index:99;background:#fff';
    pop.innerHTML = '<input placeholder="URL"><button class="se-popup-oglink-button">s</button>'; document.body.append(pop);
    pop.querySelector('button').onclick = () => { const i = document.createElement('img'); i.src = 'https://blogfiles.pstatic.net/mock/og.jpg'; i.width = i.height = 20; pop.append(i);
      const c = document.createElement('button'); c.className = 'se-popup-button-confirm'; c.textContent = 'ok'; pop.append(c);
      c.onclick = () => { const ed = window.SE.launcher._editors.blogpc001, u = pop.querySelector('input').value; window.__ogs = (window.__ogs || 0) + 1;
        if (window.__ogmid) { const cs = ed.getDocumentData().document.components; ed.focusComponentById(cs[1].id); }
        ed.execCommand('insertComponents', {data: {components: [{'@ctype': 'oglink', layout: 'large_image', title: '100일의 거짓말, 첫 회 5.3%에서 최종 14.3%', domain: 'blog.naver.com', link: u,
          description: '설명', video: false, oglinkSign: 'x', thumbnail: {'@ctype': 'thumbnail', src: 'https://blogfiles.pstatic.net/mock/og.jpg', width: 480, height: 270}}]}});
        pop.remove(); }; }; }; });
// 진짜 아이패드에서 커서가 끝이 아닐 때 흉내: 글 부품을 붙이고 0.3초 뒤 커서를 「흐름도」 줄 가운데로 (그 줄을 누름)
const __st = setInterval(() => { const ed = window.SE && window.SE.launcher && window.SE.launcher._editors && window.SE.launcher._editors.blogpc001; if (!ed || !window.__seReady) return; clearInterval(__st);
  const ex = ed.execCommand; ed.execCommand = function (n) { const r = ex.apply(this, arguments);
    if (/appendComponents/.test(n)) setTimeout(() => { const p = [...document.querySelectorAll('.se-content .se-text-paragraph')].find(x => x.textContent.includes('흐름도')); if (!p) return;
      const rc = p.getBoundingClientRect(); for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) p.dispatchEvent(new (t.startsWith('pointer') ? PointerEvent : MouseEvent)(t, {bubbles: true, cancelable: true, clientX: rc.left + 40, clientY: rc.top + rc.height / 2, button: 0, view: window})); window.__drift = (window.__drift || 0) + 1; }, 300);
    return r; }; }, 200);
</script>"""


def _run(engine: str, posts: list[dict], mid: bool = False) -> dict:
    from tests import test_dash_autopub_1227 as t27
    from tests import test_dash_autopub_real as tr
    from tests.test_dash_kkumi_when import RSV

    cache = os.environ.get("TAPFREE_SE181_CACHE")
    if not cache:
        pytest.skip("TAPFREE_SE181_CACHE 없음 — 진짜 SE ONE 1.81.0 시험은 손으로 켤 때만")
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    if tr.ENGINES[engine].get("engine") == "webkit" and subprocess.run(
            [NODE, "-e", "require('playwright').webkit.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"], env=env, capture_output=True, timeout=60).returncode:
        pytest.skip("웹킷 없음")
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    page = (tr.PAGE_T.replace("bad: window.__bad,", "bad: window.__bad, ogs: window.__ogs || 0, drift: window.__drift || 0,")
            .replace("__SEVER__", "1.81.0").replace("__PUBLISH__", tr.PUBLISH.replace(t27.CAT_AT, t27.CATS))
            .replace("__RSV__", OG.replace("window.__ogmid", "true" if mid else "false") + RSV.replace("__MODE__", "full").replace("</body></html>", "")))
    assert page.count("ogs: window.__ogs") == 1
    opt = {"mode": "xhr", "hands": False, "cache": cache, "jpg": tr._jpg(), "give_up": 420, **tr.ENGINES[engine]}
    out = subprocess.run([NODE, "-e", tr.REAL_FLOW, page, loader, json.dumps(posts, ensure_ascii=False), json.dumps(opt)], capture_output=True, text=True, timeout=1700, env=env)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout)


def _posts(items: list[dict]) -> list[dict]:
    when = ta._tomorrow()
    out = []
    for i, d in enumerate(items):
        at = when.replace(hour=19 + i, minute=10).strftime("%Y-%m-%dT%H:%M")
        h = kkumi.stamp(d["html"], at)
        out.append({"id": f"rsv:issue:{41 + i}", "title": d["title"], "at": at, "label": "내일", "photos": h.count("<img"), "disc": False, "text": "", "html": h})
    return out


def test_v24_sources_blank_pieces_off_want_and_card_only_at_the_end() -> None:
    on, off = autopub.runner(True), autopub.runner(False)
    assert "const V = 25;" in on and "const V = 19;" in off
    assert "p.lines == '' ? 0 :" in on and "p.lines == '' ? 0 :" not in off  # 빈 줄 조각은 원래 차례에서 뺌 — 에디터 길 판에만
    assert "const why = p.x || await card(p.u);" in on and "p.x ||" not in off  # 커서를 끝에 못 둔 카드는 건너뜀
    assert "' + i + ':' + a[i] + '/' + b[i]" in on and "' + i + ':'" not in off  # 처음 다른 자리 — 에디터 길 판에만
    api = (Path(autopub.__file__).parent / "static" / "kkumi_api.js").read_text(encoding="utf-8")
    assert "else return p.k == 'card' && !await end() && (p.x = 1), false;" in api and "press(body_().at(-1), 1)" in api and "await S(400);" in api
    assert len(autopub.bookmarklet("https://dash-abcdefghij.example-domain.co.kr" + autopub.PATH, "k" * 43, True)) <= autopub.LEN_MAX - 150


@needs_node
def test_v24_want_drops_blank_only_text_pieces_but_keeps_real_ones() -> None:
    """원래 차례(want) — 에디터 길 판 kkumi 식을 node 로: 빈 줄 조각만 빠지고 글이 든 조각·인용구·선·카드는 그대로 (글글은 하나로)."""
    src = autopub.runner(True)
    want = re.search(r"const want = ps => .*?;\n", src).group(0)
    js = ("const API = 1;\n" + want + "const P = (k, o = {}) => ({k, ...o});\n"
          "console.log(JSON.stringify([\n"
          "  want([P('quote', {h: 1, lines: ['a']}), P('rule', {L: 1}), P('text', {lines: []}), P('quote', {h: 1, lines: ['b']})]),\n"
          "  want([P('quote', {h: 1, lines: ['a']}), P('rule', {L: 1}), P('text', {lines: []}), P('img'), P('text', {lines: []}), P('quote', {h: 1, lines: ['b']})]),\n"
          "  want([P('text', {lines: ['x']}), P('img'), P('text', {lines: ['y']}), P('card'), P('text', {lines: []})]),\n"
          "  want([P('text', {lines: ['x']}), P('card'), P('text', {lines: ['z']}), P('quote', {lines: ['p']}), P('tags')]),\n"
          "]));")
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == ["인용구 선 인용구", "인용구 선 인용구", "글 카드", "글 카드 글 포스트잇"]


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit", "iphone-webkit", "galaxy-chrome"])
def test_v24_real_1_81_drama_and_pick_rich_posts_publish_with_card_at_the_end(engine: str) -> None:
    """진짜 1.81.0 · 드라마(큰 따옴표 소제목 연달아 · 사진만 든 장 · 끝 「함께 보면」 카드 — 붙인 뒤 커서가 「흐름도」 줄 가운데로 감) + 데런픽:
    두 편 모두 누름 없이 발행 · 카드는 맨 끝 (앞 글 줄 「흐름도 …」 이 끊기지 않음) · '글 차례' 멈춤 없음."""
    items = [_drama(), _pick()]
    posts = _posts(items)
    got = _run(engine, posts)
    bars = got["bars"]
    assert not [x for x in bars if "차례" in x], [x for x in bars if "차례" in x]
    assert got["dialogs"] == [] and not any("눌러 주세요" in x and "책갈피" not in x for x in bars), [x for x in bars if "눌러" in x]
    assert [(d["id"], d["r"]) for d in got["done"]] == [(p["id"], r) for p in posts for r in ("hold", "ok")], (got["done"], bars[-6:])
    a, b = got["pub"]
    assert a["ogs"] == 1 and a["drift"] >= 1, (a["ogs"], a["drift"])  # 카드 한 번 · 커서가 흐름도 줄로 옮겨진 뒤
    comps = [k for k in a["comps"] if k != "T:"]
    assert comps[-1] == "oglink" and comps[-2].startswith("T:") and comps[-2].endswith("함께 보면 좋은 글 "), comps[-3:]  # 카드는 「함께 보면 좋은 글」 뒤 맨 끝
    assert "다른 드라마의 시청률 흐름도 함께 보면 좋아요." in comps[-2] and comps[-2].index("흐름도") < comps[-2].index("12월 27일(일) 확인"), comps[-2]
    heads = [k.split(":", 2)[2] for k in comps if k.startswith("Q:default:")]
    assert heads[-3:] == ["새해 첫 무대는 하노이,", "봄에는 베루나 돔", "다음 무대는 도쿄"], heads
    assert [k for k in b["comps"] if k.startswith("Q:default:")][-2:] == ["Q:default:투어스 일정", "Q:default:12월 31일 가요대제전"] and b["imgs"] == posts[1]["photos"], b["comps"][-6:]
    assert got["end"].endswith(f" · v{autopub.version()}") and "올린 글 2" in got["end"], got["end"]


@needs_node
def test_v24_card_really_in_the_middle_still_stops_with_the_first_differing_spot() -> None:
    """카드가 정말 엉뚱한 자리에 들어가면(가짜 툴바가 커서를 보지 않고 첫 본문 부품 자리에) 그대로 멈춤 — 발행 안 함 · 멈춤 글에 처음 다른 자리 '0:카드/글'."""
    posts = _posts([_drama()])
    got = _run("chromium", posts, mid=True)
    assert [(d["id"], d["r"]) for d in got["done"]] == [(posts[0]["id"], "stop")], got["done"]
    stop = [x for x in got["bars"] if "차례" in x][-1]
    assert re.search(r"글 차례가 원고와 달라요 0:카드/글$", stop), stop  # 화면: 카드 글 … · 원고: 글 인용구 … (1.81.0 은 그 자리 앞에 넣음)
    assert got["pub"] == []


def _tws(v: str) -> dict:
    """Blog-Auto 가 만든 투어스 글 (주인 17:00 그 글 — tests/test_quote_gap_1227 원고): v22 = 소제목 한 줄이 줄 길이로 나뉘어 큰 따옴표 인용구 둘이 빈 줄만 사이에 두고 잇따름 ·
    v23 (Blog-Auto 5f93af90) = 한 인용구로 합침 · 위아래 빈 줄 한 줄."""
    d = json.loads((FIX / f"blogauto_paste_1227_tws_{v}.json").read_text(encoding="utf-8"))
    return {"title": d["title"] + f" ({v})", "html": d["html"]}


def test_v24_tws_fixtures_are_blogauto_v22_split_and_v23_merged_subheads() -> None:
    old, new = _tws("v22")["html"], _tws("v23")["html"]
    assert re.search(r"하노이,</b></span></p></blockquote><p><br></p><blockquote><p>\u2061", old)  # 인용구 · 빈 줄만 · 인용구 (v23 원래 차례에 '글'이 끼던 자리)
    assert "새해 첫 무대는 하노이, 봄에는 베루나 돔" in new and new.count("<blockquote>") == 3 and old.count("<blockquote>") == 5


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit"])
def test_v24_real_1_81_tws_post_old_and_new_blogauto_payloads_publish(engine: str) -> None:
    """진짜 1.81.0 · Blog-Auto 투어스 글 옛 묶음(v22 — 인용구 둘 사이 빈 줄만)·새 묶음(v23 — 합친 인용구): 둘 다 누름 없이 발행 · '글 차례' 멈춤 없음 (v23 진행기는 옛 묶음에서 멈췄음)."""
    posts = _posts([_tws("v22"), _tws("v23")])
    got = _run(engine, posts)
    assert not [x for x in got["bars"] if "차례" in x], [x for x in got["bars"] if "차례" in x]
    assert [(d["id"], d["r"]) for d in got["done"]] == [(p["id"], r) for p in posts for r in ("hold", "ok")], (got["done"], got["bars"][-6:])
    a, b = got["pub"]
    assert [k for k in a["comps"] if k.startswith("Q:")][:2] == ["Q:default:새해 첫 무대는 하노이,", "Q:default:봄에는 베루나 돔"], a["comps"]
    assert [k for k in b["comps"] if k.startswith("Q:")][0] == "Q:default:새해 첫 무대는 하노이, 봄에는 베루나 돔" and b["imgs"] == a["imgs"] == 4, b["comps"]
