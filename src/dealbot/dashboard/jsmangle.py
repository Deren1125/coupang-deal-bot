"""책갈피 코드의 이름 줄이기 (주인 12/24 — '전부 자동' 하루치 한 번에를 책갈피 한도 50.5KB 안으로 · 바깥 도구 없이 서버가 그때그때).

mangle(code): 코드 안에서 선언된 이름(let·const·var · 화살표/function 인자 · catch 인자 · 풀어 받기 [a, b]·{a, b: c})을 짧은 이름으로 바꾼다.
  이름마다 '쓰이는 구간'(선언한 함수의 처음~끝 · 같은 이름의 구간이 겹치면 하나로 합침)을 구하고, 구간이 겹치지 않는 이름끼리는 같은 짧은 이름을 다시 쓴다.
  한 구간 안에서는 같은 옛 이름 ↔ 같은 새 이름이라 가림(shadowing) 관계가 그대로다. 구간 밖에서도 쓰이는 이름·맨 바깥 이름은 코드 전체가 구간 (새 이름을 혼자 씀).
  바꾸지 않는 것: 점 뒤 이름(e.textContent) · 객체 열쇠({k: 1}) · 따옴표 글·정규식 안 · 예약어 · 브라우저에 있는 이름(SKIP — document·alert·name·top …
  선언은 됐어도 다른 곳에서 브라우저 것을 그대로 쓸 수 있어 통째로 둠) · 선언되지 않은 이름(바깥 것).
  줄여 쓴 열쇠 {a, b} 는 {a:x, b:y} 로 풀어 쓴다 (객체 글·풀어 받기 둘 다 같은 꼴 — 열쇠 이름은 그대로).
  모르는 문법(switch·class·템플릿 글 ${}·getter·label 등)을 만나면 ValueError — 부르는 쪽이 줄이지 않은 코드를 쓴다 (조용히 틀린 코드를 내지 않음).
시험 tests/test_dash_jsmangle.py: 문법(node) · 줄인 코드와 원래 코드가 같은 값을 냄 · 바뀐 이름이 브라우저 전역이 아님(크롬·웹킷) · 하루치·꾸미기 모의 화면 시험 전부가 줄인 코드로 돈다.
"""

from __future__ import annotations

import re
from collections import Counter
from urllib.parse import quote

KEYWORDS = frozenset(
    "break case catch class const continue debugger default delete do else export extends finally for function if import in instanceof let new return super switch "
    "this throw try typeof var void while with yield async await of null true false undefined NaN Infinity arguments get set static".split())
# 브라우저·자바스크립트에 원래 있는 이름 — 코드가 같은 이름을 선언해도 바꾸지 않음 (다른 자리에서 원래 것을 쓸 수 있음). 시험이 진짜 브라우저 window 와 견줌.
SKIP = frozenset(
    "window document alert confirm prompt name top self parent open close closed status length event location history origin screen find stop focus blur print fetch "
    "frames opener navigator performance crypto caches scroll scrollTo scrollBy scrollX scrollY innerWidth innerHeight outerWidth outerHeight screenX screenY "
    "localStorage sessionStorage indexedDB console external menubar toolbar locationbar personalbar scrollbars statusbar visualViewport clientInformation "
    "setTimeout clearTimeout setInterval clearInterval requestAnimationFrame cancelAnimationFrame queueMicrotask atob btoa matchMedia getComputedStyle getSelection "
    "postMessage moveTo moveBy resizeTo resizeBy captureEvents releaseEvents isSecureContext crossOriginIsolated devicePixelRatio styleMedia chrome safari webkit "
    "onload onerror onmessage onclick onfocus onblur onchange oninput onscroll onresize onkeydown onkeyup onpaste "
    "Object Function Array Number String Boolean Symbol BigInt Math Date RegExp Error TypeError RangeError JSON Promise Proxy Reflect Map Set WeakMap WeakSet "
    "Intl URL URLSearchParams Blob File FileReader FormData Image Audio Option Node Element Event Range Selection DOMParser XMLHttpRequest DataTransfer "
    "ClipboardEvent MouseEvent PointerEvent KeyboardEvent InputEvent TouchEvent Touch CustomEvent MutationObserver NodeFilter Text Document HTMLElement "
    "parseInt parseFloat isNaN isFinite encodeURI decodeURI encodeURIComponent decodeURIComponent escape unescape eval globalThis "
    "_".split())  # '_' = 하루치가 인자 없는 화살표에 쓰는 버리는 인자 (autopub._squeeze — 바꾸지도 새 이름으로 쓰지도 않음)
_TOK = re.compile(
    r"(?P<ws>[ \t\r]+)|(?P<nl>\n)|(?P<com>//[^\n]*|/\*.*?\*/)|(?P<str>'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\")|(?P<tpl>`(?:\\.|[^`\\])*`)"
    r"|(?P<num>(?:0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+)n?)|(?P<id>[A-Za-z_$][A-Za-z0-9_$]*)"
    r"|(?P<p>=>|\.\.\.|\?\.(?!\d)|===|!==|\*\*=?|>>>=?|<<=?|>>=?|&&=?|\|\|=?|\?\?=?|[-+*/%&|^<>=!]=|\+\+|--|[{}()\[\];,.<>+\-*/%&|^!~?:=])", re.S)
_RE = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*")
_RE_AFTER_KW = frozenset("return typeof case in of delete void throw new else do await yield instanceof".split())
_A = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ$_"


def tokens(code: str) -> list[tuple[str, str]]:
    """(종류, 글) 목록 — 종류: id · str · re · num · p(기호) · nl. 빈칸·주석은 뺌 (줄바꿈은 남김 — 문장 끝일 수 있음)."""
    return _scan(code)[0]


def _scan(code: str) -> tuple[list[tuple[str, str]], list[int]]:
    out: list[tuple[str, str]] = []
    at: list[int] = []
    i, n = 0, len(code)
    while i < n:
        if code[i] == "/" and not code.startswith(("//", "/*"), i):
            prev = next((t for t in reversed(out) if t[0] != "nl"), None)
            if prev is None or (prev[0] == "p" and prev[1] not in (")", "]", "}")) or (prev[0] == "id" and prev[1] in _RE_AFTER_KW):
                m = _RE.match(code, i)
                if not m:
                    raise ValueError(f"정규식을 못 읽음: {code[i:i + 30]}")
                out.append(("re", m.group(0)))
                at.append(i)
                i = m.end()
                continue
        m = _TOK.match(code, i)
        if not m:
            raise ValueError(f"모르는 글자: {code[i:i + 30]!r}")
        kind = m.lastgroup or ""
        if kind == "tpl":
            if "${" in m.group(0):
                raise ValueError("템플릿 글 ${} 은 못 다룸")
            kind = "str"
        if kind not in ("ws", "com"):
            out.append((kind, m.group(0)))
            at.append(i)
        i = m.end()
    return out, at


def _match(t: list[tuple[str, str]], i: int) -> int:
    """t[i] 가 여는 괄호일 때 짝 닫는 괄호 자리."""
    d = 0
    for j in range(i, len(t)):
        if t[j][0] == "p":
            if t[j][1] in "([{":
                d += 1
            elif t[j][1] in ")]}":
                d -= 1
                if not d:
                    return j
    raise ValueError("괄호 짝이 안 맞음")


def _match_back(t: list[tuple[str, str]], i: int) -> int:
    d = 0
    for j in range(i, -1, -1):
        if t[j][0] == "p":
            if t[j][1] in ")]}":
                d += 1
            elif t[j][1] in "([{":
                d -= 1
                if not d:
                    return j
    raise ValueError("괄호 짝이 안 맞음")


def _skip_expr(t: list[tuple[str, str]], i: int, end: int) -> int:
    """i 부터 식 하나를 건너뜀 → 깊이 0 의 ',' · ';' · 줄바꿈 · 닫는 괄호(또는 end) 자리."""
    d = 0
    while i < end:
        k, v = t[i]
        if k == "p":
            if v in "([{":
                d += 1
            elif v in ")]}":
                if not d:
                    return i
                d -= 1
            elif not d and v in ",;":
                return i
        elif k == "nl" and not d:
            return i
        i += 1
    return i


def _pattern(t: list[tuple[str, str]], i: int, names: list[tuple[str, int]], short: set[int]) -> int:
    """받는 꼴 하나(이름 · [..] · {..})를 읽어 (선언 이름, 자리)를 names 에 · 줄여 쓴 열쇠 자리를 short 에. 다음 자리를 돌려줌."""
    k, v = t[i]
    if k == "id" and v not in KEYWORDS:
        names.append((v, i))
        return i + 1
    if k == "p" and v in "[{":
        end = _match(t, i)
        j = i + 1
        while j < end:
            kk, vv = t[j]
            if kk == "nl" or (kk == "p" and vv in (",", "...")):
                j += 1
                continue
            if v == "{" and kk in ("id", "str", "num") and t[j + 1] == ("p", ":"):
                j = _pattern(t, j + 2, names, short)
            elif v == "{":
                if kk != "id" or vv in KEYWORDS:
                    raise ValueError(f"풀어 받기 꼴을 모름: {vv}")
                names.append((vv, j))
                short.add(j)
                j += 1
            else:
                j = _pattern(t, j, names, short)
            if j < end and t[j] == ("p", "="):
                j = _skip_expr(t, j + 1, end)
        return end + 1
    raise ValueError(f"받는 꼴을 모름: {v}")


def _params(t: list[tuple[str, str]], a: int, b: int, names: list[tuple[str, int]], short: set[int]) -> None:
    """t[a] '(' … t[b] ')' 사이 인자 목록."""
    j = a + 1
    while j < b:
        k, v = t[j]
        if k == "nl" or (k == "p" and v in (",", "...")):
            j += 1
            continue
        j = _pattern(t, j, names, short)
        if j < b and t[j] == ("p", "="):
            j = _skip_expr(t, j + 1, b)


def _candidates():  # noqa: ANN202
    yield from _A
    for a in _A:
        for b in _A + "0123456789":
            yield a + b
    for a in _A:
        for b in _A:
            for c in _A:
                yield a + b + c


def _cost(text: str) -> int:
    """책갈피 주소에서의 글자 수 (kkumi.encode_short 와 같은 셈)."""
    return len(quote(text, safe="~()*!.'-_;,/?:@&=+$"))


def _is_key(t: list[tuple[str, str]], prev: dict[int, int], nxt: dict[int, int], i: int) -> bool:
    p, q = prev.get(i), nxt.get(i)
    return p is not None and q is not None and t[q] == ("p", ":") and t[p] in (("p", "{"), ("p", ","))


def _brace_parent(t: list[tuple[str, str]], i: int) -> bool:
    """t[i] 를 바로 감싼 괄호가 중괄호인가 ('{a, b}' 안 — '{f(a, b)}' 의 a 는 아님)."""
    d = 0
    for j in range(i - 1, -1, -1):
        if t[j][0] == "p":
            if t[j][1] in ")]}":
                d += 1
            elif t[j][1] in "([{":
                if not d:
                    return t[j][1] == "{"
                d -= 1
    return False


def _empty_body(t: list[tuple[str, str]], prev: dict[int, int], i: int) -> bool:
    """t[i] ';' 가 몸이 빈 문장의 끝인가 — 'for (…);' · 'while (…);' · 'if (…);' · 'else;' · 'do;' (이때 ';' 를 빼면 문법이 달라짐)."""
    p = prev.get(i)
    if p is None:
        return False
    if t[p][0] == "id" and t[p][1] in ("else", "do"):
        return True
    if t[p] == ("p", ")"):
        a = prev.get(_match_back(t, p))
        return a is not None and t[a][0] == "id" and t[a][1] in ("for", "while", "if")
    return False


class Plan:
    """줄이기 계획: t 토큰 · new[자리] = 그 자리 이름 토큰의 새 이름 · short 줄여 쓴 열쇠 자리 · keep 안 바꾸는 자리 · prop/lit = 맨 앞에 선언할 속성 이름·따옴표 글 표."""

    def __init__(self) -> None:
        self.t: list[tuple[str, str]] = []
        self.new: dict[int, str] = {}
        self.short: set[int] = set()
        self.keep: set[int] = set()
        self.prop: dict[str, str] = {}
        self.lit: dict[str, str] = {}
        self.prev: dict[int, int] = {}
        self.nxt: dict[int, int] = {}
        self.vars: list[tuple[str, int, int, str]] = []  # (옛 이름, 구간 처음, 끝, 새 이름) — 시험·읽기용


def plan(code: str, t: list[tuple[str, str]] | None = None, alias: bool = False) -> Plan:
    P = Plan()
    t = P.t = tokens(code) if t is None else t
    n = len(t)
    sig = [i for i, x in enumerate(t) if x[0] != "nl"]  # 줄바꿈 뺀 자리
    prev = P.prev = {b: a for a, b in zip(sig, sig[1:], strict=False)}
    nxt = P.nxt = {a: b for a, b in zip(sig, sig[1:], strict=False)}
    short = P.short
    funcs: list[tuple[int, int]] = []                 # 함수 구간 (처음, 끝) — 화살표·function
    decl: list[tuple[str, int, tuple[int, int] | None]] = []  # (이름, 자리, 구간 — None 이면 감싼 함수)
    for i, (k, v) in enumerate(t):
        if k == "id" and v in ("switch", "class", "with", "debugger", "import", "export", "eval", "yield", "super"):
            raise ValueError(f"못 다루는 문법: {v}")
        dotted = prev.get(i) is not None and t[prev[i]] == ("p", ".")
        if k == "id" and v in ("let", "const", "var") and not dotted:
            names: list[tuple[str, int]] = []
            j = i + 1
            while True:
                while t[j][0] == "nl":
                    j += 1
                j = _pattern(t, j, names, short)
                if j < n and t[j] == ("p", "="):
                    j = _skip_expr(t, j + 1, n)
                if j < n and t[j] == ("p", ","):
                    j += 1
                    continue
                break
            # for (let … ) { … } 머리의 선언은 그 for 문 전체가 구간 (몸이 { } 일 때만 — 아니면 감싼 함수)
            rng = None
            p = prev.get(i)
            if p is not None and t[p] == ("p", "(") and prev.get(p) is not None and t[prev[p]] == ("id", "for"):
                c = _match(t, p)
                b = nxt.get(c)
                if b is not None and t[b] == ("p", "{"):
                    rng = (prev[p], _match(t, b))
            decl += [(nm, at_, rng) for nm, at_ in names]
        elif k == "p" and v == "=>":
            p = prev[i]
            names = []
            if t[p] == ("p", ")"):
                a = _match_back(t, p)
                _params(t, a, p, names, short)
            elif t[p][0] == "id" and t[p][1] not in KEYWORDS:
                a = p
                names.append((t[p][1], p))
            else:
                raise ValueError("화살표 함수 인자를 모름")
            b = nxt[i]
            end = _match(t, b) if t[b] == ("p", "{") else _skip_expr(t, b, n) - 1
            funcs.append((a, end))
            decl += [(nm, at_, (a, end)) for nm, at_ in names]
        elif k == "id" and v in ("function", "catch") and not dotted:
            j = nxt.get(i)
            names = []
            if j is not None and t[j][0] == "id" and v == "function":
                raise ValueError("이름 있는 function 은 못 다룸")
            if j is not None and t[j] == ("p", "("):
                c = _match(t, j)
                _params(t, j, c, names, short)
                b = nxt.get(c)
                if b is None or t[b] != ("p", "{"):
                    raise ValueError(f"{v} 꼴을 모름")
                rng = (i, _match(t, b))
                if v == "function":
                    funcs.append(rng)
                decl += [(nm, at_, rng) for nm, at_ in names]
            elif v == "function":
                raise ValueError("function 꼴을 모름")
    # 중괄호 종류: 객체(글·풀어 받기) / 묶음 — 앞 토큰으로
    keep = P.keep                 # 바꾸지 않는 이름 자리 (점 뒤 · 객체 열쇠)
    stack: list[bool] = []        # 지금 중괄호가 객체인가
    for i in sig:
        k, v = t[i]
        p = prev.get(i)
        pk, pv = t[p] if p is not None else ("", "")
        if k == "p" and v == "{":
            stack.append((pk == "p" and pv not in (")", "]", "}", ";", "{", "=>")) or (pk == "id" and pv in ("return", "let", "const", "var", "of", "in", "typeof", "await", "new", "case")))
        elif k == "p" and v == "}":
            if not stack:
                raise ValueError("중괄호 짝이 안 맞음")
            stack.pop()
        elif k == "id":
            if pk == "p" and pv in (".", "?."):
                keep.add(i)
                continue
            q = nxt.get(i)
            qv = t[q][1] if q is not None and t[q][0] == "p" else ""
            in_obj = bool(stack and stack[-1]) and pk == "p" and pv in ("{", ",") and _brace_parent(t, i)
            if in_obj and qv == ":":
                keep.add(i)
            elif in_obj and qv in (",", "}") and v not in KEYWORDS:
                short.add(i)
            elif in_obj and qv == "(":
                raise ValueError(f"객체 안 함수 줄여 쓰기는 못 다룸: {v}")
            elif in_obj and qv == "=" and i not in short:
                raise ValueError(f"풀어 받기 기본값 꼴을 모름: {v}")
    if stack:
        raise ValueError("중괄호 짝이 안 맞음")
    # 이름마다 구간: 선언 자리의 구간(없으면 그 자리를 감싼 가장 작은 함수 · 그것도 없으면 코드 전체)을 겹치는 것끼리 합침
    whole = (0, n - 1)

    def enclosing(i: int) -> tuple[int, int]:
        best = whole
        for a, b in funcs:
            if a <= i <= b and b - a < best[1] - best[0]:
                best = (a, b)
        return best

    occ: dict[str, list[int]] = {}
    for i, (k, v) in enumerate(t):
        if k == "id" and i not in keep:
            occ.setdefault(v, []).append(i)
    ranges: dict[str, list[tuple[int, int]]] = {}
    for nm, at_, rng in decl:
        if nm not in SKIP and nm not in KEYWORDS:
            ranges.setdefault(nm, []).append(rng or enclosing(at_))
    # (세는 수, 옛 이름, 구간 처음, 끝) — 옛 이름이 '.' 로 시작하면 속성 이름 · 따옴표로 시작하면 글 (둘 다 코드 전체가 구간)
    todo: list[tuple[int, str, int, int]] = []
    for nm, rs in ranges.items():
        merged: list[list[int]] = []
        for a, b in sorted(rs):
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        if any(not any(a <= i <= b for a, b in merged) for i in occ[nm]):
            merged = [list(whole)]  # 구간 밖에서도 쓰임 → 코드 전체
        todo += [(sum(1 for i in occ[nm] if a <= i <= b), nm, a, b) for a, b in merged]
    if alias:
        # 자주 쓰는 긴 속성 이름은 e.textContent → e[x] · 여러 번 나오는 같은 따옴표 글도 이름 하나로 (객체 열쇠 자리는 빼고) — 주소에서 이득이 있을 때만
        props = Counter(v for i, (k, v) in enumerate(t) if k == "id" and i in keep and t[prev[i]] == ("p", "."))
        todo += [(c, "." + nm, *whole) for nm, c in props.items() if c * (len(nm) + 1 - 8) - (len(nm) + 6) > 0]
        strs = Counter(v for i, (k, v) in enumerate(t) if k == "str" and not _is_key(t, prev, nxt, i))
        todo += [(c, lit, *whole) for lit, c in strs.items() if c * _cost(lit) - (c * 2 + _cost(lit) + 4) > 0]
    renamed = set(ranges)
    taken = {v for v in occ if v not in renamed} | KEYWORDS | SKIP
    used: dict[str, list[tuple[int, int]]] = {}
    for _c, nm, a, b in sorted(todo, key=lambda x: (-x[0], x[1], x[2])):
        for cand in _candidates():
            if cand not in taken and all(b < x or y < a for x, y in used.get(cand, ())):
                break
        used.setdefault(cand, []).append((a, b))
        if nm[0] == ".":
            P.prop[nm[1:]] = cand
        elif nm[0] in "'\"":
            P.lit[nm] = cand
        else:
            P.vars.append((nm, a, b, cand))
            for i in occ[nm]:
                if a <= i <= b:
                    P.new[i] = cand
    return P


HEAD = "(async()=>{"


def mangle(code: str, alias: bool | None = None) -> str:
    """이름을 줄인 코드 (빈칸·줄바꿈·주석은 원래 그대로 — 이름 토큰만 바꿈 · true/false 는 !0/!1).
    코드가 '(async()=>{' 로 시작하면(책갈피 통째 · alias=False 로 끌 수 있음) 자주 쓰는 긴 속성 이름을 e[x] 로, 여러 번 나오는 따옴표 글을 이름으로 줄이고 그 표를 맨 앞에 선언한다."""
    toks, at = _scan(code)
    alias = code.startswith(HEAD) if alias is None else alias and code.startswith(HEAD)
    P = plan(code, toks, alias)
    t = P.t
    out: list[str] = []
    pos = 0
    for i, (k, v) in enumerate(t):
        if k == "str" and v in P.lit and not _is_key(t, P.prev, P.nxt, i):
            glued = i and t[i - 1][0] in ("id", "num") and at[i - 1] + len(t[i - 1][1]) == at[i]
            after = i + 1 < len(t) and t[i + 1][0] in ("id", "num") and at[i] + len(v) == at[i + 1]
            out.append(code[pos:at[i]] + (" " if glued else "") + P.lit[v] + (" " if after else ""))  # return'x' → return x · 'x'in o → x in o
            pos = at[i] + len(v)
        if k == "p" and v == ";" and t[P.nxt.get(i, i)] == ("p", "}") and not _empty_body(t, P.prev, i):
            out.append(code[pos:at[i]])  # ';}' → '}' (묶음 끝의 ';' 는 없어도 같음 — 몸이 빈 for·while·if 뒤만 그대로)
            pos = at[i] + 1
        if k != "id":
            continue
        new = None
        if i in P.keep:
            if i and t[i - 1] == ("p", ".") and v in P.prop and at[i - 1] + 1 == at[i]:
                out.append(code[pos:at[i - 1]] + "[" + P.prop[v] + "]")
                pos = at[i] + len(v)
            continue
        if i in P.new:
            new = f"{v}:{P.new[i]}" if i in P.short else P.new[i]
        elif v in ("true", "false") and not (i + 1 < len(t) and t[i + 1] == ("p", ":")):
            new = "!0" if v == "true" else "!1"
        if new is not None:
            gap = code[pos:at[i]]
            if new[0] == "!" and gap.endswith(" ") and i and t[i - 1][0] == "id":
                gap = gap[:-1]  # 'return true' → 'return!0'
            out.append(gap + new)
            pos = at[i] + len(v)
    out.append(code[pos:])
    done = "".join(out)
    al = ",".join([f"{new}='{old}'" for old, new in P.prop.items()] + [f"{new}={old}" for old, new in P.lit.items()])
    return HEAD + "let " + al + ";" + done[len(HEAD):] if al else done
