"""꾸미기 v17 · 하루치 v12 · 단축어 v5 — 실제 네이버 달력(12/03 22:55 진단) type 없는 button submit 오차단 수정.

실제 네이버 SE ONE 발행창 달력 HTML(12/03 22:55·23:00 probes.autopub_dg):
  <div class="ui-datepicker-header ...">
    <button class="ui-datepicker-next ..." title="다음달" tabindex="0">...</button>
    <div class="ui-datepicker-title"><span class="ui-datepicker-year">2026</span>년&nbsp;<span class="ui-datepicker-month">12월</span></div>
    <table>...<tbody>...<td class=""><button class="ui-state-default" style="pointer-events: initial;">4</button></td>

HTML 표준상 type 속성이 없는 <button> 은 DOM .type === "submit" 이다.
예전 tap() 은 b.type 을 그대로 검사해 네이버 달력 날짜·다음달 버튼을 전부 submit 으로 오차단(throw 0)해
저녁 8시 이후 다음 날 예약이 100% '날짜 칸 못 찾음'으로 실패했다.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from urllib.parse import unquote

import pytest

from dealbot.dashboard import autopub, kkumi, shortcut

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")


def _extract_tap_fn() -> str:
    src = kkumi.SRC.read_text(encoding="utf-8")
    m = re.search(r"const tap = async e => \{.*?\n\};", src, flags=re.S)
    assert m is not None
    return m.group(0)


@needs_node
def test_v17_tap_allows_real_naver_typeless_datepicker_buttons_and_still_blocks_publish_and_submit() -> None:
    """실제 네이버 달력(<button class="ui-state-default">4</button> · <button class="ui-datepicker-next">다음 달</button>)은
    type 속성이 없어 b.type==='submit' 이어도 누르고, 발행·확인·등록·명시적 type=submit·폼 안 비달력 submit 은 전부 차단한다."""
    tap_src = _extract_tap_fn()
    script = f"""
const pressed = [];
const G = (e, a) => e.getAttribute(a);
const press = e => pressed.push(e.id);
const S = () => Promise.resolve();
{tap_src}

function mkBtn(id, {{cls='', typeAttr=null, testid=null, text='', form=null}}) {{
  const el = {{
    id,
    className: cls,
    innerText: text,
    form,
    // HTML 표준: type 속성이 없는 <button> 은 .type === 'submit'
    get type() {{ return typeAttr || 'submit'; }},
    getAttribute(k) {{
      if (k === 'type') return typeAttr;
      if (k === 'data-testid') return testid;
      return null;
    }},
    closest() {{ return el; }},
  }};
  return el;
}}

const cases = [
  // 허용돼야 하는 실제 네이버 달력 버튼들 (type 속성 없음 → b.type === 'submit')
  ['day_out_form', {{cls: 'ui-state-default', text: '4', form: null}}, true],
  ['day_in_form', {{cls: 'ui-state-default', text: '4', form: {{}}}}, true],
  ['next_out_form', {{cls: 'ui-datepicker-next ui-corner-all ui-datepicker-month-nav', text: '다음 달', form: null}}, true],
  ['next_in_form', {{cls: 'ui-datepicker-next ui-corner-all ui-datepicker-month-nav', text: '다음 달', form: {{}}}}, true],
  ['date_input', {{cls: 'input_date__Qd7Rt', typeAttr: 'text', text: '', form: {{}}}}, true],
  // 반드시 차단돼야 하는 발행·제출 버튼들
  ['confirm_naver', {{cls: 'confirm_btn__WzX1', testid: 'seOnePublishBtn', text: '발행', form: null}}, false],
  ['explicit_submit', {{cls: 'ui-state-default', typeAttr: 'submit', text: '4', form: null}}, false],
  ['form_plain_btn', {{cls: 'some_btn__x', text: '이동', form: {{}}}}, false],
  ['publish_text_trap', {{cls: 'ui-state-default', text: '4일 발행', form: null}}, false],
  ['confirm_text_trap', {{cls: 'ui-state-default', text: '확인', form: null}}, false],
  ['register_text_trap', {{cls: 'ui-state-default', text: '등록', form: null}}, false],
  ['submit_class_trap', {{cls: 'submit_btn', typeAttr: 'button', text: '4', form: null}}, false],
];

(async () => {{
  const results = [];
  for (const [id, opts, expectOk] of cases) {{
    let ok = true;
    try {{ await tap(mkBtn(id, opts)); }} catch (e) {{ ok = false; }}
    results.push({{id, ok, expectOk}});
  }}
  process.stdout.write(JSON.stringify({{results, pressed}}));
}})();
"""
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout)
    for row in data["results"]:
        assert row["ok"] is row["expectOk"], row
    assert data["pressed"] == ["day_out_form", "day_in_form", "next_out_form", "next_in_form", "date_input"]


def test_v17_fix_propagates_to_kkumi_autopub_v12_and_shortcut_v5() -> None:
    """수정된 tap()·focus 600ms 대기·cross-frame fire() 가 꾸미기 v17 · 하루치 v12 · 단축어 v5 모두에 들어가고 한도 안이다."""
    assert kkumi.version() == 18 and autopub.version() == 13 and shortcut.VERSION == 5
    k_bm = kkumi.bookmarklet()
    a_bm = autopub.bookmarklet("https://dash.example.com/dashboard/api/autopub_act", "k" * 43)
    assert len(k_bm) < 31000 and len(a_bm) <= autopub.LEN_MAX
    bundle = shortcut.build_shortcut_script(
        "https://dash.example.com",
        autopub_key="a" * 43,
        seoi_key="b" * 43,
        stat_key="c" * 43,
        post_audit_key="d" * 43,
    )
    for name, code in (("kkumi", unquote(k_bm)), ("autopub", unquote(a_bm)), ("shortcut", bundle["script"])):
        assert "datepicker|ui-state" in code, name
        assert "wait(cal,600)" in code, name
        assert "ownerDocument.defaultView" in code, name
