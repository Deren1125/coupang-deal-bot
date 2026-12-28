"""하루치 한 번에 v22 (주인 12/27 11:3x 진짜 아이패드 v21 — 메모 'TX:W2': 10초 동안 글 부품이 안 생기고 에디터 오류 글도 없음 · 꾸밈 뺀 맨 모양 다시 넣기도 안 됨).

SE ONE execCommand(t, e) 는 명령 관리자에 없는 이름이면 말없이 아무것도 안 함 → 진짜 빌드가 'appendComponentsCommand' 를 다른 이름으로 둔 것으로 봄.
12/22 탭 없이 넣기 v3 (진짜 아이패드에서 글이 들어감)는 이름을 에디터 명령 표 COMMAND.COMMON.APPEND_COMPONENTS 값에서 읽었음 (SE.launcher.COMMAND 또는 SE.COMMAND) →
kkumi_api.js 도 같게 (없으면 글자 그대로) · TX 까닭 뒤 진단 ';n=<표 이름 · 글자 그대로와 같으면 0>;x=<명령 관리자(_papyrus 'module.executerManager')에 있나 1·0·?>;b=<editor-static 주소의 판 · 없으면 ->'."""
from __future__ import annotations

import json
import re
import subprocess
from urllib.parse import unquote

import pytest
from tests import test_dash_autopub as ta
from tests import test_dash_kkumi_v20 as k20
from tests.test_dash_autopub_v19 import TITLE_CUR
from tests.test_dash_autopub_v21 import _run
from tests.test_dash_kkumi import NODE

from dealbot.dashboard import autopub

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")
API_SRC = k20.API_JS.read_text(encoding="utf-8")

# 가짜 에디터: 붙이기 명령을 'appendComponentsCommandV9' 로만 앎 (글자 그대로 'appendComponentsCommand' 는 진짜 SE ONE 처럼 말없이 무시) · 명령 표 COMMON 에 그 이름 ·
#   명령 관리자 _papyrus.get('module.executerManager').get(이름) 은 그 이름만 있음
V9 = "appendComponentsCommandV9"
AP = "if (n !== 'appendComponentsCommand') return;"
CMD = "COMMAND: window.__noimg ? undefined : {IMAGE:"
ADD = "isEmptyDocumentContent() {"
PAP = ("_papyrus: {get: m => m === 'module.executerManager' ? {get: n => n === '" + V9 + "' ? {} : undefined} : undefined}, " + ADD)
assert k20.FAKE_SE.count(AP) == 1 and k20.FAKE_SE.count(CMD) == 1 and k20.FAKE_SE.count(ADD) == 1
FAKE_V9 = (k20.FAKE_SE.replace(AP, "if (n !== '" + V9 + "' || window.__v9no) return;")
           .replace(CMD, "COMMAND: window.__noimg ? undefined : {COMMON: {APPEND_COMPONENTS: '" + V9 + "'}, IMAGE:").replace(ADD, PAP))


def _editor(no: bool = False) -> str:
    fake = FAKE_V9.replace("window.__model = [];", "window.__model = []; window.__v9no = 1;") if no else FAKE_V9
    return ta._editor().replace("</body></html>", fake).replace("</body></html>", TITLE_CUR)


def test_v22_sources() -> None:
    assert "const AL = 'appendComponentsCommand';" in API_SRC and "AP = C.COMMON?.APPEND_COMPONENTS ?? AL" in API_SRC
    assert "(C = l.COMMAND ?? s.COMMAND ?? 0).IMAGE ?? 0" in API_SRC  # 명령 표는 탭 없이 넣기 v3 와 같은 곳 (launcher.COMMAND → SE.COMMAND)
    assert "'TX:' + e + cs().length + dg()" in API_SRC and "EV" not in API_SRC  # v23: 에디터 ERROR 이벤트 글(v21)·;x= 명령 관리자(v22) 진단은 뺌 — 1.81.0 에는 둘 다 없음 (늘 비고 '?')
    on, off = autopub.runner(True), autopub.runner(False)
    assert "const V = 25;" in on and "const V = 19;" in off and "executerManager" not in on


@needs_node
def test_v22_dg_reads_the_editor_build_version_from_editor_static_urls() -> None:
    dg = re.search(r"^const dg = \(\) => .*?;$", API_SRC, re.M).group(0)
    js = ("const AL = 'appendComponentsCommand'; let AP = AL, E = {}; const W = {performance: {getEntries: () => JSON.parse(process.argv[1]).map(name => ({name}))}};\n"
          + dg + "\nprocess.stdout.write(dg());")
    def run(urls: list[str]) -> str:
        out = subprocess.run([NODE, "-e", js, json.dumps(urls)], capture_output=True, text=True, timeout=30)
        assert out.returncode == 0, out.stderr
        return out.stdout
    assert run(["https://blog.naver.com/x.js", "https://editor-static.pstatic.net/e/basic.desktop/2.21.0/se-launcher.js"]) == ";n=0;b=2.21.0"
    assert run(["https://editor-static.pstatic.net/e/basic.desktop/1.81.0/se-launcher.js", "https://editor-static.pstatic.net/e/basic.desktop/1.81.0/se-82.js?t=1"]) == ";n=0;b=1.81.0"
    assert run(["https://ssl.pstatic.net/static/blog/2.1.3/a.js", "https://editor-static.pstatic.net/c/resources/x.png"]) == ";n=0;b=-"


@needs_node
def test_v22_uses_the_append_command_name_from_the_editor_command_table() -> None:
    """에디터가 붙이기 명령을 명령 표의 다른 이름으로 둠 → v22 는 그 이름으로 불러 글이 들어감 (② 본문 누름 없음 · 글자 그대로 이름은 부르지 않음)."""
    got = _run(_editor(), ta._posts(ta._tomorrow())[:1])
    assert got["dialogs"] == [] and [(d["id"], d["r"]) for d in got["done"]] == [("pub:issue:11", "hold"), ("pub:issue:11", "ok")], (got["done"], got["bars"][-4:])
    calls = got["calls"][0]["calls"]
    assert V9 in calls and "appendComponentsCommand" not in calls, calls
    assert not any("② 본문" in x for x in got["bars"]) and not any("TX:" in x for x in got["bars"]), got["bars"][-4:]
    a = got["pub"][0]
    assert a["title"] == "첫 글 제목이에요" and a["text"].count("첫 글 첫 문단.") == 1 and a["imgs"] == 1, a


@needs_node
def test_v22_tx_note_carries_name_executer_and_build_diagnostic() -> None:
    """명령 표 이름으로 불러도 글이 안 생김 → 까닭 'TX:W<부품 수>;n=<표 이름>;b=-' 이 ② 안내 줄·메모에 (v23: ;x= 는 뺌)."""
    got = _run(_editor(no=True), ta._posts(ta._tomorrow())[:1])
    eg = autopub.EG_RE.findall(got["done"][-1]["n"] or "")
    want = r"TX:W\d+;n=" + V9 + r";b=-"
    assert any(re.fullmatch(want, x) for x in eg), eg
    assert any(re.search(r"② 본문 맨 아래 빈 곳을 한 번 눌러 주세요 — 그 뒤 손대지 마세요 · 에디터 길 " + want + "$", x) for x in got["bars"]), got["bars"][-4:]
    assert "appendComponentsCommand" not in got["calls"][0]["calls"], got["calls"][0]["calls"]
