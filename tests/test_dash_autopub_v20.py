"""하루치 한 번에 v20 (주인 12/26 오후 진짜 아이패드 v19 — 데런픽(가운데 15·16px 문단) 글에서 '② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 · 에디터 길 TX:W').

TX:W = kkumi_api.js g 가 appendComponents 를 불렀고 던지지도 않았는데 3초 안에 모형에 '새 id + 같은 종류' 부품이 안 생김.
진짜 SE ONE 2.21.0 모의 화면에서 본 것 (시험 아래 test_v20_real_se_one_merges_consecutive_text_components): 글 부품을 이어 붙이면 앞 부품이 글일 때
그 부품에 합쳐져(문단만 늘고 id 그대로) 새 id 가 안 생김 · 빈 첫 칸 뒤 첫 조각은 2.21.0 에서는 새 id 로 바뀜 — 진짜 빌드가 빈 칸 id 를 남기면 첫 조각부터 TX:W.
v20: g 는 '새 id' 또는 조각 끝 줄이 모형·화면에 늘었으면 들어간 것 · 7초까지 기다림 · 안 들어갔으면 글자 꾸밈을 뺀 같은 글(문단 정렬은 남김)로 한 번 더 →
되면 메모 '에디터 길 TX:W>P' · 그래도 안 되면 v19 처럼 ② 본문 한 번 누름 뒤 붙여넣기. 넣기 전마다 들어왔는지 다시 봄 (두 번 넣지 않음).
가짜 화면: test_dash_kkumi_v20 FAKE_SE + test_dash_autopub_v19 TITLE_CUR (제목을 넣은 뒤 커서는 제목 칸 · 진짜 누름 전 붙여넣기는 제목 칸으로 — 붙이면 바로 보임).
에디터 모드 (window.__txm): merge 글 부품을 앞 글 부품·빈 첫 칸에 합침 (새 id 없음) · slow 글 부품이 5초 뒤에 들어감 · style 글자 크기·글꼴이 있는 글 부품은 조용히 안 받음 ·
align 문단 정렬이 있는 글 부품은 조용히 안 받음.
v20 검수 모드: slow + window.__slowms (9초) · late1 첫 글 부품만 11초 뒤 (꾸밈 뺀 다시 넣기는 바로 → 두 벌 → 멈춤) · lateonly 첫 글 부품 24초 뒤 · 그 다시 넣기는 안 받음 (② 본문 누름 사이에 들어옴).
가운데 글 알아보기(MID — autopub.js): Blog-Auto 글은 <p style="text-align:center;font-size:16px"> · 빈 줄 <p><br></p>·사진 줄이 많음 (v19 까지 가운데로 못 셈).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest
from tests import test_dash_autopub as ta
from tests import test_dash_kkumi_v20 as k20
from tests.test_dash_autopub_v19 import TITLE_CUR
from tests.test_dash_kkumi import NODE, _playwright_env

from dealbot.dashboard import autopub

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")
STATIC = Path(autopub.__file__).parent / "static"

AP = ("if (n !== 'appendComponentsCommand') return;",
      "if (n !== 'appendComponentsCommand') return; const m_ = window.__txm, cs_ = pl.data.components, tx = cs_.some(c => c['@ctype'] === 'text' && c.value.some(p => p.nodes.some(x => x.value)));"
      " if (tx && m_ === 'slow' && !pl.late) { window.__slow = (window.__slow || 0) + 1; setTimeout(() => ed.execCommand(n, {...pl, late: 1}), window.__slowms || 5000); return; }"
      " if (tx && m_ === 'late1' && !pl.late && !window.__l1) { window.__l1 = window.__slow = 1; setTimeout(() => ed.execCommand(n, {...pl, late: 1}), 11000); return; }"
      " if (tx && m_ === 'lateonly' && !pl.late && (window.__l1 || 0) < 2) { if (window.__l1) { window.__l1 = 2; window.__rej = 1; return; } window.__l1 = window.__slow = 1; setTimeout(() => ed.execCommand(n, {...pl, late: 1}), 24000); return; }"
      " if (tx && m_ === 'style' && cs_.some(c => c.value.some(p => p.nodes.some(x => x.style && (x.style.fontSizeCode || x.style.fontFamily))))) { window.__rej = (window.__rej || 0) + 1; return; }"
      " if (tx && m_ === 'align' && cs_.some(c => c.value.some(p => p.style && p.style.align))) { window.__rej = (window.__rej || 0) + 1; return; }")
MERGE = ("dropTail(); first(); __model.push(c); sel = endOf(c);",
         "dropTail(); first(); __model.push(c); sel = endOf(c);"
         " if (window.__txm === 'merge' && t0 === 'text') { const L = __model[__model.length - 2]; if (!L) c.id = 'SE-e0', window.__merged = (window.__merged || 0) + 1; else if (L['@ctype'] === 'text') { L.value.push(...c.value); __model.pop(); sel = endOf(L); window.__merged = (window.__merged || 0) + 1; } }")
assert k20.FAKE_SE.count(AP[0]) == 1 and k20.FAKE_SE.count(MERGE[0]) == 1
# 가운데 글의 제목 가운데(꾸미기 titleMid — 에디터 길이면 focusTitle 뒤 도구줄 가운데): 가짜 도구줄(test_dash_autopub TITLE_MID)은 마지막으로 누른 칸을 보므로 focusTitle 이 제목 칸 누름 신호를 냄
FT = "focusTitle() { __calls.push('focusTitle');"
assert k20.FAKE_SE.count(FT) == 1
FAKE = (k20.FAKE_SE.replace(AP[0], AP[1]).replace(MERGE[0], "const t0 = c['@ctype']; " + MERGE[1])
        .replace(FT, FT + " document.querySelector('.se-documentTitle p').dispatchEvent(new PointerEvent('pointerdown', {bubbles: true}));"))


def _centred(posts: list[dict], px: int = 15) -> list[dict]:
    """데런픽처럼 글 문단마다 가운데 + 글자 크기 (사진 줄·태그 줄은 그대로)."""
    h = posts[0]["html"]
    for old in ("<p>첫 글 첫 문단.</p>", "<blockquote><p>포스트잇 한 줄</p>", "<p>첫 글 끝 문단.</p>", "<p>이 포스팅은"):
        assert h.count(old) == 1, old
        h = h.replace(old, old.replace("<p>", f'<p style="text-align:center;font-size:{px}px">'))
    posts[0]["html"] = h
    return posts


def _run(mode: str, posts: list[dict], ms: int = 0, **opt) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    flow = ta.FLOW.replace("if (u.pathname === '/RabbitWrite.naver') {", "if (u.pathname === '/RabbitWrite.naver') { out.calls = (out.calls || []).concat([await q.frame().evaluate(() => "
                           "({calls: window.__calls, lost: window.__lost || 0, model: window.__model, slow: window.__slow || 0, rej: window.__rej || 0, merged: window.__merged || 0}))]);")
    assert flow.count("window.__calls") == 1
    tap = "await ed().click('.se-content .se-text-paragraph'); continue; }"  # ② 본문 누름 — opt.tapwait 만큼 늦게 (주인이 늦게 누름)
    flow = flow.replace("window.__se1b() : 0); " + tap, "window.__se1b() : 0); if (opt.tapwait) await p.waitForTimeout(opt.tapwait); " + tap)
    assert "opt.tapwait" in flow
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    editor = ta._editor().replace("</body></html>", FAKE.replace("window.__model = [];", f"window.__model = []; window.__txm = '{mode}'; window.__slowms = {ms};")).replace("</body></html>", TITLE_CUR)
    out = subprocess.run([NODE, "-e", flow, editor, loader, json.dumps(posts, ensure_ascii=False), json.dumps({"mode": "xhr", **opt})],
                         capture_output=True, text=True, timeout=400, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _text_of(model: list[dict]) -> str:
    return "/".join("".join(n["value"] for n in p["nodes"]) for c in model if c["@ctype"] in ("text", "quotation") for p in c["value"])


def _check(got: dict, taps: int = 0) -> tuple[dict, dict, list[str]]:
    assert got["dialogs"] == [], got["dialogs"]
    assert [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok")], (got["done"], got["bars"][-4:])
    a, c = got["pub"][0], got["calls"][0]
    assert a["title"] == "첫 글 제목이에요" and a["imgs"] == 1 and a["tags"].split() == ["#아일릿", "#키링"], a
    asked = [x for x in got["bars"] if "눌러 주세요" in x]
    assert got.get("hands", 0) == taps and len(asked) == taps and c["lost"] == 0, (asked, c["lost"])  # 제목 칸·누른 적 없는 화면에 붙인 것 없음
    tx = _text_of(c["model"])
    for s in ("첫 글 첫 문단.", "포스트잇 한 줄", "첫 글 끝 문단.", "수수료를 받을 수"):  # 원고 글이 화면에 꼭 한 번씩 · 에디터 길이면 모형에도 (두 번 넣지 않음 — 붙여넣은 글은 가짜 모형에 안 들어감)
        assert a["text"].count(s) == 1 and (taps or tx.count(s) == 1), (s, a["text"], tx)
    return a, c, autopub.EG_RE.findall(got["done"][-1]["n"] or "")


@needs_node
def test_v20_text_merged_into_the_placeholder_and_previous_text_is_seen_by_its_text_not_a_new_id() -> None:
    """에디터가 글 부품을 빈 첫 칸(같은 id)·앞 글 부품에 합침 → 새 id 가 없어도 조각 끝 줄이 모형·화면에 늘어 바로 들어간 것으로 (v19 는 TX:W → ② 본문 누름).
    다시 넣기 없음 · 누름 없음 · 메모에 TX 없음."""
    got = _run("merge", ta._posts(ta._tomorrow())[:1])
    a, c, eg = _check(got)
    assert not any(x.startswith("TX") for x in eg), eg
    assert c["merged"] >= 1 and not any(x["id"] == "SE-e0" for x in c["model"][1:]), c["model"]
    assert c["model"][0]["id"] == "SE-e0" and c["model"][0]["value"][0]["nodes"][0]["value"] == "첫 글 첫 문단.", c["model"][0]  # 빈 첫 칸 id 그대로 (합쳐짐)
    assert got["bars"][-1].endswith(f" · v{autopub.version()}") and "에디터 길" not in got["bars"][-1], got["bars"][-1]


@needs_node
def test_v20_slow_model_five_seconds_is_waited_for_and_not_inserted_twice() -> None:
    """글 부품이 5초 뒤에야 모형·화면에 들어감 (아이패드가 느림) — 7초까지 기다려 들어간 것으로 · 꾸밈 뺀 다시 넣기·붙여넣기 없음 (모형에 한 번씩)."""
    got = _run("slow", ta._posts(ta._tomorrow())[:1])
    a, c, eg = _check(got)
    assert c["slow"] == 2 and not any(x.startswith("TX") for x in eg), (c["slow"], eg)


@needs_node
def test_v20_slow_model_nine_seconds_is_still_waited_for_without_a_plain_retry() -> None:
    """v20 검수: 글 부품이 9초 뒤에야 들어감 — 첫 부품은 10초까지 기다림 (7초에 꾸밈 뺀 같은 글을 또 보내면 늦게 온 첫 부품과 두 벌) · 다시 넣기·붙여넣기·누름 없음."""
    got = _run("slow", ta._posts(ta._tomorrow())[:1], ms=9000)
    a, c, eg = _check(got)
    assert c["slow"] == 2 and not any(x.startswith("TX") for x in eg), (c["slow"], eg)


@needs_node
def test_v20_first_component_landing_after_the_plain_retry_stops_the_post_instead_of_publishing_twice() -> None:
    """v20 검수: 첫 부품이 11초 뒤에 들어오고 (10초 기다림 뒤) 꾸밈 뺀 다시 넣기는 바로 들어감 → 두 벌 · 2초 뒤 점검이 '같은 글 두 번 들어감' 으로 멈춤 (발행 안 함 — 주인이 겹친 글을 지우고 다시 점검)."""
    got = _run("late1", ta._posts(ta._tomorrow())[:1])
    assert got["dialogs"] == [] and got["pub"] == [] and [(d["id"], d["r"], d["n"]) for d in got["done"]] == [("pub:issue:11", "stop", "같은 글 두 번 들어감")], got["done"]
    assert got["bars"][-1].endswith("아래를 고친 뒤 단추를 눌러 주세요: 같은 글 두 번 들어감"), got["bars"][-2:]


@needs_node
def test_v20_component_landing_while_waiting_for_the_body_tap_is_not_pasted_again() -> None:
    """v20 검수: 첫 부품이 24초 뒤에 들어옴 · 꾸밈 뺀 다시 넣기는 안 받음 → ② 본문 누름 부탁 → 주인이 늦게 누르는 사이(8초) 첫 부품이 들어옴 →
    누른 뒤 들어왔는지 다시 보고 붙여넣지 않음 (글 한 번씩) · 발행."""
    got = _run("lateonly", ta._posts(ta._tomorrow())[:1], tapwait=8000)
    a, c, eg = _check(got, taps=1)
    assert c["slow"] == 1 and c["rej"] == 1 and any(re.fullmatch(r"TX:W\d+;n=0;x=[01?];b=[-\d.]+", x) for x in eg), (c, eg)
    assert _text_of(c["model"]).count("첫 글 첫 문단.") == 1, c["model"]  # 모형(에디터 길)에 한 번 · 붙여넣지 않음 (화면 한 번은 _check)


@needs_node
def test_v20_style_rejecting_editor_takes_the_same_text_without_character_styles_and_notes_it() -> None:
    """데런픽 글 (문단마다 가운데·15px): 에디터가 글자 크기(fontSizeCode)·글꼴이 있는 글 부품을 조용히 안 받음 → 7초 뒤 글자 꾸밈을 뺀 같은 글(문단 가운데는 남김)로 한 번 더 →
    들어감 · 메모 '에디터 길 TX:W>P' · 누름 없음 · 가운데 글이라 제목도 가운데 (MID — v19 는 text-align:center;font-size:15px 를 가운데로 못 셈)."""
    got = _run("style", _centred(ta._posts(ta._tomorrow())[:1]))
    a, c, eg = _check(got)
    assert any(re.fullmatch(r"TX:W\d+;n=0;x=[01?];b=[-\d.]+>P", x) for x in eg) and not any(re.fullmatch(r"TX:W\d+;n=0;x=[01?];b=[-\d.]+", x) for x in eg), eg
    assert c["rej"] >= 2, c["rej"]
    texts = [c_ for c_ in c["model"] if c_["@ctype"] == "text" and any(n["value"] for p in c_["value"] for n in p["nodes"])]
    assert texts and all(p["style"].get("align") == "center" and all("style" not in n for n in p["nodes"])
                         for c_ in texts for p in c_["value"] if any(n["value"] for n in p["nodes"])), texts
    assert not any("제목 가운데" in x for x in got["bars"]) and "제목 가운데 아님" not in (got["done"][-1]["n"] or ""), (got["bars"][-3:], got["done"][-1])


@needs_node
def test_v20_align_rejecting_editor_on_a_centred_post_still_falls_back_to_one_body_tap() -> None:
    """문단 정렬을 안 받는 에디터 + 가운데 글: 꾸밈 뺀 다시 넣기도 가운데를 남기므로 (빼면 가운데 점검에 걸려 멈춤) 안 들어감 → v19 처럼 ② 본문 한 번 누름 뒤 붙여넣기 · 까닭 TX:W.
    (왼쪽 글이면 정렬이 없어 그대로 들어감 — 위 merge·slow 시험)"""
    got = _run("align", _centred(ta._posts(ta._tomorrow())[:1]))
    a, c, eg = _check(got, taps=1)
    assert any(re.fullmatch(r"TX:W\d+;n=0;x=[01?];b=[-\d.]+", x) for x in eg) and not any(x.endswith(">P") for x in eg), eg
    assert any(re.search(r"② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 — 그 뒤 손대지 마세요 · 에디터 길 TX:W\d+;n=0;x=[01?];b=[-\d.]+$", x) for x in got["bars"]), got["bars"][-4:]
    # 12/26 밤 검수: 첫 글 조각이 끝내 안 들어가 누름으로 갔으면 남은 글 조각은 에디터 길로 다시 기다리지 않음 (글 조각마다 10초+10초 — 바로 붙여넣기)
    assert c["rej"] == 2, c["rej"]


@needs_node
def test_v20_mid_counts_blogauto_centred_paragraphs_with_font_size() -> None:
    """autopub.js MID: Blog-Auto 묶음 (12/26) — 데런픽·트로트·드라마는 가운데 블로그 · 라커룸은 왼쪽. 빈 줄 <p><br></p>·사진 줄은 세지 않음."""
    src = (STATIC / "autopub.js").read_text(encoding="utf-8")
    mid = re.search(r"^const MID = .*;$", src, re.M)
    assert mid, "MID 없음"
    ba = json.loads((Path(__file__).parent / "fixtures" / "blogauto_paste_1226.json").read_text(encoding="utf-8"))
    cases = {**{k: v for k, v in ba.items()}, "left_plain": "<p>왼쪽 글.</p><p>둘째 줄.</p>", "old_centre": '<p style="text-align:center">가운데</p><p style="text-align:center">둘</p><p>셋</p>',
             "left_with_centred_photos": "<p>왼쪽</p>" + '<p style="text-align:center"><img src="x"></p>' * 5 + "<p>끝</p>"}
    js = mid.group(0) + "\nconst c = " + json.dumps(cases, ensure_ascii=False) + ";\nconsole.log(JSON.stringify(Object.fromEntries(Object.entries(c).map(([k, h]) => [k, MID({html: h})]))));"
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == {"issue_drama15": True, "trot_rich": True, "sports_rich": False, "drama_plain": True, "left_plain": False, "old_centre": True,
                                      "left_with_centred_photos": False}


@needs_node
@pytest.mark.parametrize("engine", ["chromium"])
def test_v20_real_se_one_merges_consecutive_text_components(engine: str) -> None:
    """진짜 SE ONE 2.21.0 (TAPFREE_SE1_CACHE 있을 때만): appendComponents 로 글 부품 둘을 잇달아 붙이면 둘째는 첫째에 합쳐짐 (새 id 없음 — v19 g 의 '새 id' 확인이 실패하는 꼴) ·
    진행기 g 는 둘 다 들어간 것으로 봄 (조각 끝 줄이 모형·화면에 늘었음) — 앞 글 바로 뒤 글 조각 (Blog-Auto 묶음의 사진 줄을 못 넣은 경우 등)."""
    cache = os.environ.get("TAPFREE_SE1_CACHE")
    if not cache:
        pytest.skip("TAPFREE_SE1_CACHE 없음 — 진짜 SE ONE 시험은 손으로 켤 때만")
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    from tests import test_dash_autopub_real as tr
    page = tr.PAGE.replace("__PUBLISH__", "").replace("__RSV__", "")
    probe = r"""(async () => {
const ed = SE.launcher._editors.blogpc001, cs = () => ed.getDocumentData().document.components, S = ms => new Promise(r => setTimeout(r, ms));
const T = v => ({id: 'SE-' + Math.random().toString(36).slice(2), layout: 'default', value: [{id: 'SE-p' + Math.random(), nodes: [{id: 'SE-n' + Math.random(), value: v, style: {'@ctype': 'nodeStyle', fontSizeCode: 'fs15'}, '@ctype': 'textNode'}],
  style: {'@ctype': 'paragraphStyle', align: 'center'}, '@ctype': 'paragraph'}], '@ctype': 'text'});
ed.setDocumentTitle('제목'); await S(300);
const out = [];
for (const v of ['첫 문단이에요', '둘째 문단이에요']) { const i0 = new Set(cs().map(x => x.id)); ed.execCommand('appendComponentsCommand', {data: {components: [T(v)]}}); await S(600);
  out.push({n: cs().length, fresh: cs().filter(x => !i0.has(x.id)).length, inModel: JSON.stringify(cs()).includes(v)}); }
return out; })()"""
    js = r"""const PW = require('playwright'), fs = require('fs'), path = require('path'), crypto = require('crypto'), cp = require('child_process');
const [page, probe, cache] = process.argv.slice(1);
const get = u => { const f = path.join(cache, crypto.createHash('sha1').update(u).digest('hex').slice(0, 16)); if (!fs.existsSync(f) && cp.spawnSync('curl', ['-sSf', '-o', f, u], {timeout: 60000}).status !== 0) return null; return f; };
const CT = {'.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.woff2': 'font/woff2', '.svg': 'image/svg+xml'};
(async () => { const b = await PW.chromium.launch(), ctx = await b.newContext({locale: 'ko-KR'});
  await ctx.route('**/*', r => { const q = r.request(), u = new URL(q.url());
    if (u.host === 'blog.naver.com') return r.fulfill({contentType: 'text/html', body: page});
    if (/^https:\/\/editor-static\.pstatic\.net\//.test(q.url())) { const f = get(q.url().split('#')[0]); return f ? r.fulfill({contentType: CT[path.extname(u.pathname)] || 'application/octet-stream', headers: {'access-control-allow-origin': '*'}, body: fs.readFileSync(f)}) : r.abort(); }
    if (u.host === 'platform.editor.naver.com') return r.fulfill({contentType: 'application/json', headers: {'access-control-allow-origin': 'https://blog.naver.com', 'access-control-allow-credentials': 'true'}, body: '{"serviceInfo":{"isInHouse":false}}'});
    return r.abort(); });
  const p = await ctx.newPage(); await p.goto('https://blog.naver.com/w'); await p.waitForFunction(() => window.__seReady, null, {timeout: 60000});
  console.log(JSON.stringify(await p.evaluate(probe))); await b.close(); })();"""
    out = subprocess.run([NODE, "-e", js, page, probe, cache], capture_output=True, text=True, timeout=180, env=env)
    assert out.returncode == 0, out.stderr[-2000:]
    first, second = json.loads(out.stdout.strip().splitlines()[-1])
    assert first == {"n": 2, "fresh": 1, "inModel": True}, first  # 빈 첫 칸 자리 (2.21.0 은 새 id 로 바꿈)
    assert second == {"n": 2, "fresh": 0, "inModel": True}, second  # 합쳐짐 — 새 id 없음 · 글은 모형에 있음


DEFAULT_SHA = "61cc9adc8dcbe5318f3d7a80b9b5fa0e41450f02fe7e6709f3650931cce56de7"  # origin/main 155cecb 의 기본(두 번 누름) 판 진행기 _code(False)


def test_off_switch_two_tap_build_is_byte_identical_to_the_155cecb_build_and_default_is_v20(monkeypatch: pytest.MonkeyPatch) -> None:
    """주인 12/27 01:3x "클릭 안하고 한번에 버튼 되게": 기본 = 에디터 길 판(v20 — 누르지 않는 길) · 끈 판(kv kkumi_api="0") = 155cecb 의 v19 두 번 누름 책갈피와 글자 하나 다르지 않게.
    MID 넓힘·꾸미기 셈 빼기·kkumi_api.js 고침은 에디터 길 판에만 (OFF_SHELL · API_PATCHES)."""
    import hashlib

    monkeypatch.delenv("KKUMI_API", raising=False)
    assert all(autopub.SRC.read_text(encoding="utf-8").count(o) == 1 for o, _ in autopub.OFF_SHELL)
    assert hashlib.sha256(autopub._code(False).encode()).hexdigest() == DEFAULT_SHA
    off, on = autopub.runner(False), autopub.runner(True)
    assert "const V = 22;" in on and "const V = 19;" in off
    assert '/<p style="text-align:center">(?!<img)/g' in off and '/<p style="text-align:center">(?!<img)/g' not in on and "/center/.test(x)" in on
    url = "https://dash-abcdefghij.example-domain.co.kr"
    db = k20.KV({autopub.KV_SECRET: "ab" * 32, "kkumi_api": "0"})
    v0 = autopub.view(db, url)
    assert v0["version"] == 19 and v0["code"] == autopub.bookmarklet(url + autopub.PATH, autopub.key(db))
    assert "appendComponentsCommand" not in unquote(v0["code"])
    del db.v["kkumi_api"]
    v = autopub.view(db, url)
    assert v["version"] == 22 and v["code"] == autopub.bookmarklet(url + autopub.PATH, autopub.key(db), True)
    assert "appendComponentsCommand" in unquote(v["code"]) and v["len"] <= autopub.LEN_MAX - 150, v["len"]
