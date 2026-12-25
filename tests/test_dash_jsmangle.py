"""책갈피 이름 줄이기 (dashboard/jsmangle.py — 주인 12/24 '전부 자동' 하루치 한 번에를 책갈피 한도 50.5KB 안으로).

줄인 코드가 원래 코드와 같은 일을 하는지:
1) 작은 코드 조각을 node 로 돌려 원래 것과 같은 값 (가림·풀어 받기·줄여 쓴 열쇠·for·catch·기본값·정규식·따옴표 글).
2) 하루치 한 번에 책갈피 통째(에디터 속 길 켠 판·끈 판): 이름·true/false·';}' 말고는 토큰이 하나도 안 바뀜 (점 뒤 이름·객체 열쇠·따옴표 글·정규식·숫자·기호 그대로 ·
   맨 앞 표로 뺀 속성 이름·따옴표 글을 되돌리면 같음).
3) 같은 통째를 espree + eslint-scope 로 읽어 (eslint 가 깔려 있을 때만) 이름마다 '어느 선언을 가리키는지'가 원래와 같고, 선언 없는 바깥 이름(window·document·fetch …)은 이름이 그대로.
4) 못 다루는 문법은 ValueError (조용히 틀린 코드를 내지 않음) · 하루치 한 번에는 그때 줄이지 않은 코드.
모의 화면 시험(test_dash_autopub*·test_dash_kkumi_v20·test_dash_autopub_real)은 모두 이 줄인 책갈피로 돈다."""
from __future__ import annotations

import json
import subprocess

import pytest
from tests.test_dash_kkumi import NODE, _playwright_env

from dealbot.dashboard import autopub, jsmangle

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")

CASES = [
    # 가림: 같은 이름이 안쪽에서 다시 선언돼도 관계 그대로
    "const total = 3; const f = total => { const inner = total * 2; return [1, 2].map(total => total + inner); }; return [total, f(5)];",
    # 풀어 받기 · 줄여 쓴 열쇠 · 기본값 · 나머지
    "const o = {alpha: 1, beta: {gamma: 2}}; const {alpha, beta: {gamma}, delta = 9} = o; const [first, , third = 7, ...rest] = [1, 2, undefined, 4, 5];"
    " const pack = {alpha, gamma, delta, first}; return [pack, third, rest, (({alpha, zeta = alpha + 1}) => alpha + zeta)(o)];",
    # 객체 열쇠·점 뒤 이름은 그대로 (같은 이름의 변수가 있어도)
    "const value = 2, key = 'k'; const o = {value: value + 1, key, [key]: 5, 'value2': value}; o.value += o.key.length; return [o.value, o.k, o.value2, Object.keys(o)];",
    # for · catch · function · 삼항 · 정규식·따옴표 글 안 이름
    "let out = []; for (let index = 0, limit = 3; index < limit; index++) { out.push(index); } for (const item of [4, 5]) out.push(item);"
    " try { null.x; } catch (error) { out.push(error instanceof TypeError); } const g = function (left, right) { return left - right; };"
    " const index = 'index item limit'; out.push(g(5, 2), /index|item/.test(index) ? index.replace(/item/g, 'x') : 0, true, false, typeof out === 'object'); return out;",
    # 화살표 몸이 식 · 겹친 화살표 · 같은 구간 밖 다시 쓰기
    "const add = first => second => first + second, twice = fn => value => fn(fn(value)); const inc = add(1); let count = 0;"
    " [1, 2, 3].forEach(value => { count += twice(inc)(value); }); return [count, add(2)(3), [[1, 2], [3, 4]].map(([left, right]) => left * right)];",
    # 빈 몸 for · while · if (';' 를 빼면 안 되는 자리) · 묶음 끝 ';'
    "let i = 0, n = 0; for (; i < 5; i++); while (n < 3) n++; { if (i > 100); n += 1; } const done = () => { n += i; return n; }; return [i, done()];",
]
RUN = "const fs = require('fs'); const [a, b] = JSON.parse(fs.readFileSync(0, 'utf8')); const run = c => JSON.stringify(new Function(c)()); console.log(JSON.stringify([run(a), run(b)]));"


@needs_node
@pytest.mark.parametrize("src", CASES)
def test_small_programs_give_the_same_result(src: str) -> None:
    small = jsmangle.mangle(src)
    assert small != src and len(small) < len(src)
    out = subprocess.run([NODE, "-e", RUN], input=json.dumps([src, small]), capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, (out.stderr[:500], small)
    a, b = json.loads(out.stdout)
    assert a == b, small


def test_names_that_stay() -> None:
    src = ("const node = document.querySelector('.x'), list = [...node.children].filter(child => child.textContent.includes('node list child'));"
           "const report = {node, list: list.length, alert: /node|list/g, ok: true}; alert(report.node, window.name, fetch);")
    out = jsmangle.mangle(src)
    for keep in ("document.querySelector('.x')", ".children", ".textContent.includes('node list child')", "node:", "list:", ".length", "alert:/node|list/g".replace(":", ": "),
                 "ok: !0", "alert(", ".node", "window.name", "fetch"):
        assert keep in out, (keep, out)
    assert "child=>child" not in out and "const node" not in out and "{node:" in out  # 줄여 쓴 열쇠 {node} → {node:a}


@pytest.mark.parametrize("bad", ["switch (x) { case 1: y(); }", "class A {}", "const a = `x${b}`;", "const o = {f() { return 1; }};", "function named(a) { return a; }"])
def test_unknown_syntax_is_refused_not_guessed(bad: str) -> None:
    with pytest.raises(ValueError):
        jsmangle.mangle(bad)
    assert autopub._mangle(bad) == bad  # 하루치 한 번에는 그때 줄이지 않은 코드 (길이 검사가 따로 있음)


def _plain(api: bool) -> str:
    """줄이기 바로 전 책갈피 코드."""
    return autopub._plain(api)


def _unalias(code: str, plain: str) -> str:
    """맨 앞 표(let x='textContent',y='글',…;)를 떼고 e[x] → e.textContent · y → '글' 로 되돌림 (어느 이름이 속성·글인지는 같은 계획에서)."""
    P = jsmangle.plan(plain, alias=True)
    props, lits = {new: old for old, new in P.prop.items()}, {new: old for old, new in P.lit.items()}
    table = ",".join([f"{new}='{old}'" for new, old in props.items()] + [f"{new}={old}" for new, old in lits.items()])
    head = jsmangle.HEAD + "let " + table + ";"
    assert code.startswith(head) and table, code[:200]
    body = code[len(head):]
    t, at = jsmangle._scan(body)
    out, pos = [jsmangle.HEAD], 0
    for j, (k, v) in enumerate(t):
        if k != "id" or (j and t[j - 1] == ("p", ".")) or (t[j - 1] in (("p", "{"), ("p", ",")) and t[j + 1] == ("p", ":")):  # 점 뒤 이름·객체 열쇠는 그대로
            continue
        if v in props:
            assert t[j - 1] == ("p", "[") and t[j + 1] == ("p", "]"), body[at[j] - 20:at[j] + 20]
            out.append(body[pos:at[j - 1]] + "." + props[v])
            pos = at[j + 1] + 1
        elif v in lits:
            out.append(body[pos:at[j]] + lits[v])
            pos = at[j] + len(v)
    out.append(body[pos:])
    return "".join(out)


def _norm(code: str) -> list[tuple[str, str]]:
    """견줄 토큰: 이름은 자리만(점 뒤 이름·객체 열쇠는 글자까지) · true/false = !0/!1 · '}' 앞 ';' 뺌 · 줄여 쓴 열쇠는 풀어 씀 · 줄바꿈 뺌."""
    P = jsmangle.plan(code)
    out: list[tuple[str, str]] = []
    for i, (k, v) in enumerate(P.t):
        if k == "nl":
            continue
        if k == "id" and v in ("true", "false") and i not in P.keep and P.t[P.nxt.get(i, i)] != ("p", ":"):
            out += [("p", "!"), ("num", "0" if v == "true" else "1")]
        elif k == "id" and i in P.short:
            out += [("key", v), ("p", ":"), ("id", "")]
        elif k == "id":
            out.append(("key", v) if i in P.keep or v in jsmangle.KEYWORDS else ("id", ""))
        elif k == "p" and v == "}" and out and out[-1] == ("p", ";"):
            out[-1] = (k, v)
        else:
            out.append((k, v))
    return out


@pytest.mark.parametrize("api", [False, True])
def test_whole_bookmarklet_changes_nothing_but_names(api: bool) -> None:
    plain, small = _plain(api), autopub._code(api)
    assert small.startswith(jsmangle.HEAD + "let ") and len(small) < len(plain) - 3000
    back = _unalias(small, plain)
    a, b = _norm(plain), _norm(back)
    assert len(a) == len(b), (len(a), len(b))
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        assert x == y, (i, x, y, a[max(0, i - 6):i + 3], b[max(0, i - 6):i + 3])
    # 이름 줄이기만(표 없이) 한 것도 같음
    assert _norm(jsmangle.mangle(plain, alias=False)) == a


# espree + eslint-scope: 이름마다 가리키는 선언이 원래와 같은지 (선언 없는 이름은 글자까지 같아야 함)
SCOPE = r"""
const path = require('path'), fs = require('fs');
const root = path.dirname(require.resolve('eslint/package.json')), need = n => require(require.resolve(n, {paths: [root]}));
const espree = need('espree'), scope = need('eslint-scope');
const read = code => {
  const ast = espree.parse(code, {ecmaVersion: 2022, range: true}), sm = scope.analyze(ast, {ecmaVersion: 2022, sourceType: 'script'});
  const refs = [], pos = new Set();
  const walk = s => { for (const r of s.references) refs.push(r); for (const v of s.variables) for (const d of v.identifiers) pos.add(d.range[0]); s.childScopes.forEach(walk); };
  walk(sm.globalScope);
  for (const r of refs) pos.add(r.identifier.range[0]);
  const ord = new Map([...pos].sort((a, b) => a - b).map((p, i) => [p, i]));
  refs.sort((a, b) => a.identifier.range[0] - b.identifier.range[0]);
  return {n: ord.size, refs: refs.map(r => r.resolved && r.resolved.identifiers.length ? ord.get(Math.min(...r.resolved.identifiers.map(d => d.range[0]))) : 'G:' + r.identifier.name)};
};
const [a, b] = JSON.parse(fs.readFileSync(0, 'utf8')), A = read(a), B = read(b), bad = [];
if (A.n !== B.n || A.refs.length !== B.refs.length) bad.push('count ' + A.n + '/' + B.n + ' ' + A.refs.length + '/' + B.refs.length);
else A.refs.forEach((x, i) => { if (x !== B.refs[i] && bad.length < 5) bad.push(i + ': ' + x + ' != ' + B.refs[i]); });
console.log(JSON.stringify({bad, refs: A.refs.length, globals: [...new Set(A.refs.filter(x => typeof x === 'string'))].length}));
"""


@needs_node
@pytest.mark.parametrize("api", [False, True])
def test_every_name_still_points_at_the_same_declaration(api: bool) -> None:
    env = _playwright_env()
    if env is None or subprocess.run([NODE, "-e", "require.resolve('eslint/package.json')"], env=env, capture_output=True, timeout=30).returncode:
        pytest.skip("eslint(espree·eslint-scope) 없음")
    plain, small = _plain(api), autopub._code(api)
    for other in (jsmangle.mangle(plain, alias=False), _unalias(small, plain)):
        out = subprocess.run([NODE, "-e", SCOPE], input=json.dumps([plain, other]), capture_output=True, text=True, timeout=120, env=env)
        assert out.returncode == 0, out.stderr[-800:]
        got = json.loads(out.stdout)
        assert got["bad"] == [] and got["refs"] > 3000 and got["globals"] > 10, got


def test_short_names_are_reused_where_ranges_do_not_overlap() -> None:
    P = jsmangle.plan(_plain(True), alias=True)
    by: dict[str, list[tuple[int, int]]] = {}
    for _old, a, b, new in P.vars:
        by.setdefault(new, []).append((a, b))
    assert any(len(v) > 3 for v in by.values())  # 같은 짧은 이름을 여러 구간에서
    for new, rs in by.items():
        rs.sort()
        assert all(x[1] < y[0] for x, y in zip(rs, rs[1:], strict=False)), new  # 같은 새 이름의 구간은 겹치지 않음
        assert new not in jsmangle.KEYWORDS and new not in jsmangle.SKIP
    assert not set(by) & set(P.prop.values()) and not set(by) & set(P.lit.values()) and len(P.prop) > 5 and len(P.lit) > 10


# ---------------------------------------------------------------- 한글 글자 표 (autopub._repack — v16)
ZRUN = r"""const fs = require('fs'); const [zt, z, list] = JSON.parse(fs.readFileSync(0, 'utf8'));
const ZT = eval(zt), Z = eval(z); console.log(JSON.stringify(list.map(x => Z(x))));"""


@needs_node
def test_korean_text_table_unpacks_to_the_same_text_in_the_browser_code() -> None:
    import re

    plain = autopub._plain(True)
    table = autopub.ztable(plain)
    assert 100 < len(table) <= 236 and len(set(table)) == len(table) and "@@ZT@@" not in plain
    packed = re.findall(r"Z\('([^']*)'\)", plain)
    assert len(packed) > 150 and not re.search("[가-힣]", plain[len(autopub.HEAD):-len(autopub.TAIL)])  # 한글은 모두 표로 (맨 끝 오류 줄만 그대로)
    texts = [autopub.unz(p, table) for p in packed]
    assert all(autopub.zpack(t, table) == p for t, p in zip(texts, packed, strict=True))
    for want in ("① 제목 칸을 한 번 눌러 주세요", "② 본문", " 맨 아래 빈 곳", "을 한 번 눌러 주세요 — 그 뒤 손대지 마세요", "사진 안 들어감", "발행|확인|등록", "하위\\s*카테고리"):
        assert want in texts, want
    # 책갈피 안의 풀기 코드(ZT·Z)가 같은 글을 냄
    zt = re.search(r"ZT=('[0-9a-z]+'\.match\(/\.\.\./g\)\.map\(x=>String\.fromCharCode\(44032\+parseInt\(x,36\)\)\))", plain)
    z = re.search(r",Z=(s=>s\.replace\(.*?' ':ZT\[m\.charCodeAt\(\)-71\]\))", plain)
    assert zt and z, plain[:600]
    out = subprocess.run([NODE, "-e", ZRUN], input=json.dumps([zt.group(1), z.group(1), packed]), capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[:400]
    assert json.loads(out.stdout) == texts
    # 한글이 든 정규식은 RegExp(Z('…'),'플래그') — 풀면 원래 정규식 글
    assert "RegExp(Z('" in plain and re.search(r"RegExp\(Z\('[^']*'\),'g'\)", plain)
