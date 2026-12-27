"""하루치 한 번에 v19 (주인 12/26 13:10 진짜 아이패드 v18 — 「김우빈 기프트, 첫 회 3.8%에서 6회 7.4%로 자체 최고 경신」 '멈췄어요 — 발행하지 않았어요 …:
제목 칸에 들어감 · 태그 줄이 없어 발행창을 못 채웠어요 · 제목이 원고와 달라요 · 본문이 원고와 달라요 · 사진 0/12 · 글 차례가 원고와 달라요' —
화면: 제목 칸에 두 줄(본문 첫 문단 + 진짜 제목) · 본문 빈 칸 · 에디터 길 까닭 없음 · ① 누름 부탁 없음).

f.t(setDocumentTitle)는 됐는데 첫 글 조각을 에디터 길(kkumi_api.js g — appendComponents)이 안 받아 꾸미기 원래 붙여넣기로 갔고,
그때 에디터 커서는 제목 칸(setDocumentTitle 뒤 · 누른 적 없는 화면) → 본문 첫 문단이 제목 칸으로 · kkumi.js '제목 칸에 들어감'.
v19: 누름 없는 길(T)에서 글 조각을 붙여넣기로 돌리기 전에 ② 본문 한 번 누름(사진과 같은 그 글에서 한 번) 뒤 커서를 본문 끝으로 · 안 받은 까닭을 'TX:…' 로
② 안내 줄 · 대시보드 메모(done n '에디터 길 TX:…') · 끝 요약('에디터 길 1편 ok,TX:…')에.
가짜 화면: test_dash_kkumi_v20 FAKE_SE (가짜 에디터 객체) + TITLE_CUR (진짜 기기처럼 — 제목을 넣은 뒤 커서는 제목 칸 · 본문을 진짜로 누르기 전 붙여넣기는 제목으로 · 사진 파일 붙여넣기는 버림).
진짜 SE ONE 2.21.0 (TAPFREE_SE1_CACHE 가 있을 때만): Blog-Auto paste.py 로 만든 묶음(데런픽·트로트 꾸밈 켬·라커룸 꾸밈 켬·드라마) 글 조각이 모두 에디터 길로 (누름 0).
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
from tests.test_dash_kkumi import NODE, _playwright_env

from dealbot.dashboard import autopub

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")

# 진짜 기기처럼: 제목을 넣은 뒤 커서는 제목 칸 · 본문을 진짜로 누르기(isTrusted) 전 붙여넣기는 제목 칸으로(글) · 버림(사진 파일)
TITLE_CUR = r"""<script>(() => { let cur = 'title';
document.addEventListener('pointerdown', e => { if (e.isTrusted && e.target.closest && e.target.closest('.se-content')) cur = 'body'; }, true);
window.addEventListener('paste', e => { if (cur === 'body') return; e.stopImmediatePropagation(); e.preventDefault(); window.__lost = (window.__lost || 0) + 1;
  if (!e.clipboardData.files.length) document.querySelector('.se-documentTitle p').textContent += e.clipboardData.getData('text/plain'); }, true);
})();</script></body></html>"""
# 가짜 에디터가 글 부품을 안 받음: 'x' 늘 던짐 · 'w' 첫 글 부품만 조용히 안 넣음 (모형에 안 생김 → 3초 뒤 TX:W) · 'p' 맨 위 칸이 P 가 아닌 글 (TX:<칸 이름>)
TXBAD = ("if (n !== 'appendComponentsCommand') return;",
         "if (n !== 'appendComponentsCommand') return; const tx = pl.data.components.some(c => c['@ctype'] === 'text' && c.value.some(p => p.nodes.some(x => x.value)));"
         " if (tx && window.__txbad === 'x') throw new Error('tx'); if (tx && window.__txbad === 'w' && !window.__w1) { window.__w1 = 1; return; }")
assert k20.FAKE_SE.count(TXBAD[0]) == 1


def _run(bad: str, posts: list[dict]) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    flow = ta.FLOW.replace("if (u.pathname === '/RabbitWrite.naver') {", "if (u.pathname === '/RabbitWrite.naver') { out.calls = (out.calls || []).concat([await q.frame().evaluate(() => [window.__calls, window.__lost || 0])]);")
    assert flow.count("window.__calls") == 1
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    fake = k20.FAKE_SE.replace(TXBAD[0], TXBAD[1]).replace("window.__model = [];", f"window.__model = []; window.__txbad = '{bad}';")
    editor = ta._editor().replace("</body></html>", fake).replace("</body></html>", TITLE_CUR)
    out = subprocess.run([NODE, "-e", flow, editor, loader, json.dumps(posts, ensure_ascii=False), json.dumps({"mode": "xhr"})],
                         capture_output=True, text=True, timeout=300, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
@pytest.mark.parametrize(("bad", "why", "aps"), [("x", "TX:Error: tx", 0)])
def test_v19_text_piece_refused_after_title_goes_to_the_body_after_one_body_tap(bad: str, why: str, aps: int) -> None:
    """첫 글 조각을 에디터 길이 안 받음 (x: appendComponents 가 던짐 · w: 모형에 안 생김) — 예전(v18)은 붙여넣기가 커서가 남은 제목 칸으로 가 '제목 칸에 들어감'으로 멈춤.
    v19: ② 본문 맨 아래 빈 곳 한 번 누름(까닭 TX 가 그 줄에) → 본문에 붙여넣기 → 사진·태그·발행까지. 제목 칸은 원고 제목 그대로 · 누름은 그 글에서 한 번 (사진 붙여넣기도 그 누름으로)."""
    got = _run(bad, ta._posts(ta._tomorrow())[:1])
    assert got["dialogs"] == [], got["dialogs"]
    assert [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok")], (got["done"], got["bars"][-4:])
    a = got["pub"][0]
    assert a["title"] == "첫 글 제목이에요" and "첫 글 첫 문단." in a["text"] and "첫 글 끝 문단." in a["text"] and "수수료를 받을 수" in a["text"], a
    assert a["imgs"] == 1 and a["tags"].split() == ["#아일릿", "#키링"] and a["cat"] == "셀럽 소식", a
    calls, lost = got["calls"][0]
    assert lost == 0, (lost, calls)  # 제목 칸·누른 적 없는 화면에 붙인 것 없음
    assert calls.count("appendComponentsCommand") >= aps and "setDocumentData" not in calls, calls
    asked = [x for x in got["bars"] if "눌러 주세요" in x]
    wr = re.escape(why) + r"\d+;n=0;b=[-\d.]+"  # v22: 부품 수 뒤 진단 n·x·b · v21: TX 까닭 끝에 그때 모형 부품 수 (+ 에디터 ERROR 이벤트 글 — 가짜 에디터는 안 냄)
    assert got.get("hands", 0) == 1 and len(asked) == 1 and re.search("② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 — 그 뒤 손대지 마세요 · 에디터 길 " + wr + "$", asked[0]), asked
    assert any(re.fullmatch(wr, x) for x in autopub.EG_RE.findall(got["done"][-1]["n"] or "")), got["done"][-1]
    assert got["bars"][-1].endswith(f" · v{autopub.version()}") and re.search("에디터 길 1편 ok," + wr, got["bars"][-1]), got["bars"][-1]


@needs_node
def test_v23_text_piece_silently_dropped_once_is_not_re_added_but_goes_to_one_body_tap() -> None:
    """v19 의 'w' (첫 글 부품만 조용히 안 넣음) — v20~v22 는 7~10초 뒤 꾸밈 뺀 같은 글로 한 번 더 (메모 'TX:W>P') ·
    v23 (주인 12/27 13:0x '마감 시계 두 번' — 늦게 들어온 것과 안 받은 것은 구별이 안 됨): 에디터 길로는 다시 넣지 않고 10초 + 4초 뒤 ② 본문 한 번 누름 → 붙여넣기 · 글 한 번."""
    got = _run("w", ta._posts(ta._tomorrow())[:1])
    assert got["dialogs"] == [] and [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok")], (got["done"], got["bars"][-4:])
    a = got["pub"][0]
    assert a["title"] == "첫 글 제목이에요" and a["text"].count("첫 글 첫 문단.") == 1 and "첫 글 끝 문단." in a["text"] and a["imgs"] == 1, a
    calls, lost = got["calls"][0]
    asked = [x for x in got["bars"] if "눌러 주세요" in x]
    assert lost == 0 and got.get("hands", 0) == 1 and len(asked) == 1, (lost, asked)
    assert any(re.fullmatch(r"TX:W\d+;n=0;b=[-\d.]+", x) for x in autopub.EG_RE.findall(got["done"][-1]["n"] or "")), got["done"][-1]


@needs_node
def test_v19_non_paragraph_top_level_piece_is_refused_with_its_tag_and_pasted_in_the_body() -> None:
    """맨 위 칸이 P·H·DIV 가 아닌 글 조각(여기서는 표 TABLE — 네이버 표로 들어가야 해 글 부품으로 못 바꿈)은 붙여넣기 — 까닭 'TX:TABLE' · 붙여넣기 전에 본문 한 번 누름."""
    posts = ta._posts(ta._tomorrow())[:1]
    posts[0]["html"] = posts[0]["html"].replace("<p>첫 글 첫 문단.</p>", "<table><tbody><tr><td><p>첫 글 첫 문단.</p></td></tr></tbody></table>", 1)
    assert "<table>" in posts[0]["html"]
    got = _run("", posts)
    assert [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok")], (got["done"], got["bars"][-4:])
    a = got["pub"][0]
    assert a["title"] == "첫 글 제목이에요" and "첫 글 첫 문단." in a["text"] and a["imgs"] == 1, a
    assert got["calls"][0][1] == 0 and got.get("hands", 0) == 1 and any(x.endswith("에디터 길 TX:TABLE") for x in got["bars"] if "눌러 주세요" in x), got["bars"]
    assert "TX:TABLE" in autopub.EG_RE.findall(got["done"][-1]["n"] or ""), got["done"][-1]


@needs_node
def test_v19_body_tap_not_given_means_no_paste_and_the_post_stops_with_the_code() -> None:
    """누름 없는 길에서 글 조각을 안 받았는데 ② 본문 누름을 안 하면(10분) — 제목 칸·누른 적 없는 화면에 붙이지 않고 그 글은 발행하지 않음 (까닭 TX 가 멈춤 메모에)."""
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    posts = ta._posts(ta._tomorrow())[:1]
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    fake = k20.FAKE_SE.replace(TXBAD[0], TXBAD[1]).replace("window.__model = [];", "window.__model = []; window.__txbad = 'x';")
    editor = ta._editor().replace("</body></html>", fake).replace("</body></html>", TITLE_CUR)
    out = subprocess.run([NODE, "-e", ta.FLOW, editor, loader, json.dumps(posts, ensure_ascii=False), json.dumps({"mode": "xhr", "hands": False, "give_up": 60})],
                         capture_output=True, text=True, timeout=300, env=env)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["pub"] == [] and not any(d["r"] in ("hold", "ok") for d in got["done"]), (got["done"], got["bars"][-4:])
    assert any(re.search(r"② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 — 그 뒤 손대지 마세요 · 에디터 길 TX:Error: tx\d+;n=0;b=[-\d.]+$", x) for x in got["bars"]), got["bars"][-4:]
    assert not any("제목 칸에 들어감" in x for x in got["bars"]), got["bars"][-4:]


# ---------------------------------------------------------------- 진짜 SE ONE 2.21.0 + Blog-Auto 묶음 (손으로 켤 때만)
# Blog-Auto paste.render 로 만든 묶음 (12/26 origin/main c8528a51 — tests/test_channel_paste_mock·test_pick_paste_mock 원고):
#   issue_drama15 = 데런픽 (드라마·예능 카테고리처럼 문단마다 가운데·15px 를 붙임) · trot_rich = 트로트 꾸밈 켬 (큰 따옴표 소제목·긴 선·24px 첫 낱말·손글씨 13px·사진 캡션) ·
#   sports_rich = 라커룸 꾸밈 켬 · drama_plain = 드라마 꾸밈 끔 (회색 스포일러·13px 캡션·형광 19px) — 사진은 dash.test 주소 · 끝 태그 줄은 시험이 붙임
BA = json.loads((Path(__file__).parent / "fixtures" / "blogauto_paste_1226.json").read_text(encoding="utf-8"))


@needs_node
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit"])
def test_v19_real_se_one_takes_every_blogauto_text_piece_through_the_editor_path(engine: str) -> None:
    cache = os.environ.get("TAPFREE_SE1_CACHE")
    if not cache:
        pytest.skip("TAPFREE_SE1_CACHE 없음 — 진짜 SE ONE 시험은 손으로 켤 때만")
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    from tests import test_dash_autopub_real as tr
    from tests.test_dash_kkumi_when import RSV
    from dealbot.dashboard import kkumi
    if tr.ENGINES[engine].get("engine") == "webkit" and subprocess.run(
            [NODE, "-e", "require('playwright').webkit.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"], env=env, capture_output=True, timeout=60).returncode:
        pytest.skip("웹킷 없음")
    when = ta._tomorrow()
    line = ta._tags_line(["아일릿", "키링"], "셀럽 소식")
    posts = []
    for i, (name, h) in enumerate(BA.items()):
        at = when.replace(hour=19 + i).strftime("%Y-%m-%dT%H:%M")
        posts.append({"id": f"rsv:issue:{11 + i}", "title": f"{name} 제목", "at": at, "label": "내일", "photos": h.count("<img"), "disc": False, "text": "",
                      "html": h + kkumi.stamp(line, at)})
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    page = tr.PAGE.replace("__PUBLISH__", tr.PUBLISH).replace("__RSV__", RSV.replace("__MODE__", "full").replace("</body></html>", ""))
    opt = {"mode": "xhr", "hands": False, "cache": cache, "jpg": tr._jpg(), "give_up": 300, **tr.ENGINES[engine]}
    out = subprocess.run([NODE, "-e", tr.REAL_FLOW, page, loader, json.dumps(posts, ensure_ascii=False), json.dumps(opt)], capture_output=True, text=True, timeout=1500, env=env)
    assert out.returncode == 0, out.stderr[-3000:]
    got = json.loads(out.stdout)
    assert got["dialogs"] == [] and not any("눌러 주세요" in x for x in got["bars"]), [x for x in got["bars"] if "눌러" in x]
    assert [d["r"] for d in got["done"]] == ["hold", "ok"] * len(posts), (got["done"], got["bars"][-4:])
    for p, x in zip(posts, got["pub"], strict=True):
        assert x["title"] == p["title"] and x["bad"] == [] and x["imgs"] == p["photos"], (p["title"], x["imgs"], x["bad"])
        assert not any(k.startswith("paste") for k in x["calls"]), (p["title"], x["calls"])  # 글·사진 모두 에디터 명령 (붙여넣기 0)
    st = {n[0].strip(): n[1] for n in got["pub"][1]["styles"]}  # 트로트 꾸밈: 24px 첫 낱말 · 손글씨 13px · 회색 스포일러 (끝 빈칸 — Blog-Auto plain_end 의 &nbsp; — 은 떼고 봄)
    assert st["하…"] == {"@ctype": "nodeStyle", "bold": True, "fontSizeCode": "fs24"}, st
    assert st["(이 장면은 다시 봐도 웃기다)"]["fontFamily"] == "nanumuriddalsongeulssi" and st["(이 장면은 다시 봐도 웃기다)"]["fontSizeCode"] == "fs13", st
    assert st["※ 7회까지 내용이 있습니다"].get("fontColor") == "#999999", st
