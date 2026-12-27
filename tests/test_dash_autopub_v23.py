"""하루치 한 번에 v23 (주인 12/27 13:0x 진짜 아이패드 v22 — 'TX:W5;n=appendComponents;x=?;b=1.81.0' · 포스트잇 「마감 시계」 글자가 두 번 연달아 들어감).

주인 블로그 에디터는 SE ONE 1.81.0 (모의 화면은 2.21.0 이었음). 공개 묶음 editor-static.pstatic.net/e/basic.desktop/1.81.0 을 모의 화면에 띄워 본 것:
- appendComponents 는 됨 (화면·모형 모두) — 그런데 넘긴 부품 JSON 을 그 자리에서 바꿈 ('@ctype' → 'ctype') → v22 의 새 인용구 셈(c['@ctype'])이 늘 0 →
  10초 뒤 같은 인용구를 또 넣음 = 「마감 시계」 두 번 · 빈 줄만인 글 조각은 사진 뒤 빈 글에 합쳐져 새 id 가 없음 → TX:W4 (모의 화면에서 주인 줄 그대로 재현).
- 글 부품은 넣는 자리의 글자 꾸밈을 물려받음 (굵게·형광·24px 가 다음 글 전체로) · 문단 가운데는 followCurrentAlign 을 꺼야 먹음.
v23: 복사본을 넘김 · 인용구도 끝 줄로 셈 · 빈 줄 조각은 던지지 않았으면 들어간 것 · 넓은 확인(첫·끝 줄 뒤 12자 — 화면 전체·모형) ·
같은 조각을 에디터 길로 다시 넣지 않음 (10초 + 4초 뒤에도 없으면 ② 본문 한 번 누름 길 — 누른 뒤 다시 보고 들어와 있으면 안 붙임) · 1.81.0 꼴 표면 꾸밈 기본값·정렬 그대로.
진짜 1.81.0 묶음으로 하루치 세 편은 tests/test_dash_autopub_1227.py (TAPFREE_SE181_CACHE 때만 · 네 엔진).

가짜 에디터 모드 (test_dash_autopub_v20 FAKE 에 더함): late12 첫 글 부품이 12초 뒤 (10초 기다림 뒤 — v22 는 꾸밈 뺀 다시 넣기로 두 벌) ·
mut 1.81.0 처럼 넘긴 부품의 '@ctype' 을 'ctype' 으로 바꿈 (에디터는 제 복사본으로 넣음)."""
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

MODES = (" const mut_ = o => { if (o && typeof o === 'object') { if ('@ctype' in o) { o.ctype = o['@ctype']; delete o['@ctype']; } Object.values(o).forEach(mut_); } };"
         " if (m_ === 'mut') { const k_ = JSON.parse(JSON.stringify(pl.data.components)); mut_(pl.data.components); window.__mut = (window.__mut || 0) + 1; pl = {...pl, data: {components: k_}}; }"
         " if (tx && m_ === 'late12' && !pl.late && !window.__l1) { window.__l1 = window.__slow = 1; setTimeout(() => ed.execCommand(n, {...pl, late: 1}), 12000); return; }")
assert t20.FAKE.count(t20.AP[1]) == 1
FAKE = t20.FAKE.replace(t20.AP[1], t20.AP[1] + MODES)


def _run(mode: str, posts: list[dict]) -> dict:
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    flow = ta.FLOW.replace("if (u.pathname === '/RabbitWrite.naver') {", "if (u.pathname === '/RabbitWrite.naver') { out.calls = (out.calls || []).concat([await q.frame().evaluate(() => "
                           "({calls: window.__calls, model: window.__model, slow: window.__slow || 0, mut: window.__mut || 0}))]);")
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    editor = ta._editor().replace("</body></html>", FAKE.replace("window.__model = [];", f"window.__model = []; window.__txm = '{mode}';")).replace("</body></html>", TITLE_CUR)
    out = subprocess.run([NODE, "-e", flow, editor, loader, json.dumps(posts, ensure_ascii=False), json.dumps({"mode": "xhr"})],
                         capture_output=True, text=True, timeout=400, env=env)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_v23_sources_copy_components_and_never_re_add_through_the_editor() -> None:
    assert "components: [JSON.parse(JSON.stringify(x))]" in API_SRC  # 1.81.0 은 넘긴 JSON 을 바꿈 — 복사본
    code = re.sub(r"//[^\n]*", "", re.sub(r"\A\s*/\*.*?\*/", "", API_SRC, count=1, flags=re.S))
    assert "pl(c)" not in code and "const pl =" not in code and ">P" not in code  # v20~v22 꾸밈 뺀 다시 넣기 없음
    assert "if (!await ap(c) && !await wait(has, 4e3)) return Y = y, Q = pr, false;" in API_SRC  # 10초 + 4초 (넓은 확인) 뒤에도 없을 때만 ② 본문 누름 길
    assert "D.body.textContent" in API_SRC and "fontSizeCode: 'fs15'" in API_SRC and "followCurrentAlign: false" in API_SRC
    assert "const N = () => AP != AL" in API_SRC  # 1.81.0 꼴 (표 이름이 appendComponents) 에서만 꾸밈 기본값·정렬 옵션 — 2.21.0 은 그대로
    on = autopub.runner(True)
    assert "const V = 23;" in on and "ps.at(-1)" not in autopub.runner(False)  # API_PATCHES 의 .at(-1) 줄이기는 에디터 길 판에만


@needs_node
def test_v23_text_landing_after_twelve_seconds_is_not_added_again() -> None:
    """첫 글 부품이 12초 뒤에 들어옴 (10초 기다림 뒤) → v22 는 꾸밈 뺀 같은 글을 또 넣어 두 벌 (멈춤) · v23 은 4초 더 보다가 들어온 것을 보고 다시 넣지 않음 → 글 한 번 · 누름 없음 · 발행."""
    got = _run("late12", ta._posts(ta._tomorrow())[:1])
    a, c, eg = t20._check({**got, "calls": [{**got["calls"][0], "lost": 0}]})
    assert c["slow"] == 1 and not any(x.startswith("TX") for x in eg), (c["slow"], eg)
    assert t20._text_of(c["model"]).count("첫 글 첫 문단.") == 1 and [k for k in c["calls"] if k == "appendComponentsCommand"], c["model"]
    assert not any("두 번" in x for x in got["bars"]), got["bars"][-3:]


@needs_node
def test_v23_editor_mutating_the_passed_components_like_1_81_does_not_get_quotes_twice() -> None:
    """1.81.0 처럼 넘긴 부품의 '@ctype' 을 바꾸는 에디터 → v23 은 복사본을 넘겨 새 인용구를 바로 셈 → 포스트잇·선이 한 번씩 (「마감 시계」 두 번 없음) · 누름 없음."""
    got = _run("mut", ta._posts(ta._tomorrow())[:1])
    a, c, eg = t20._check({**got, "calls": [{**got["calls"][0], "lost": 0}]})
    assert c["mut"] >= 3 and not any(x.startswith("TX") for x in eg), (c["mut"], eg)
    quotes = [x for x in c["model"] if x["@ctype"] == "quotation"]
    lines = [x for x in c["model"] if x["@ctype"] == "horizontalLine"]
    assert len(quotes) == 1 and len(lines) == ta._posts(ta._tomorrow())[0]["html"].count("<p>\u2063") and a["text"].count("포스트잇 한 줄") == 1, (quotes, lines)
