"""'★ 하루치 한 번에 (전부)' 책갈피 — 갤럭시·아이폰·아이패드 (주인 12/30 "아이패드, 갤럭시, 아이폰 모두에서 책갈피 가능하게 꼼꼼하게 점검 · 지금 바로 갤럭시에 책갈피").

폰은 기본이 모바일 화면이라 네이버가 글쓰기를 m.blog 모바일 글쓰기로 보낸다 — 하루치는 PC 글쓰기(SE ONE)에서만 발행하므로:
1) 폰 모바일 화면의 m.blog 글쓰기에서 누르면 이웃 한 번에(서이추)로 새지 않고 '데스크톱 화면으로 바꾸세요' 안내만 (대시보드 요청 0 · 스스로 옮기지 않음 · 두 번 눌러도 하나).
2) 폰 모바일 화면의 그 밖 화면 메뉴에는 데스크톱 화면 안내 한 줄 · 데스크톱 화면(브라우저 이름표에 Android·iPhone 없음)·아이패드는 그대로.
3) 데스크톱 화면을 켠 갤럭시 Chrome·삼성 인터넷·아이폰 사파리 (브라우저 이름표 = 데스크톱 · 화면 크기·터치는 폰 그대로) → PC 글쓰기에서 하루치 · 끝나면 다음 할 것 링크.
4) 책갈피 주소 통째(약 103KB 'javascript:…')를 주소로 돌림 (location 에 넣음 — % 풀기까지 브라우저가 함) — 갤럭시 크롬(크로뮴)·아이폰(웹킷).
5) 진짜 SE ONE 1.81.0·2.21.0 (캐시 있을 때만) — 데스크톱 화면 갤럭시·아이폰에서 두 편 발행 → 다음 할 것.
진짜 네이버는 열지 않는다 (모든 요청을 가짜 화면으로 받음).
"""
from __future__ import annotations

import json
import subprocess
from typing import Any

import pytest
import test_dash_dayall as td
from test_dash_kkumi import NODE
from test_dash_statscap import FakeDb

from dealbot.dashboard import autopub, dayall

needs_node = pytest.mark.skipif(NODE is None, reason="node 없음")

# 데스크톱 화면 요청을 켰을 때 브라우저가 보내는 이름표 (화면 크기·터치는 폰 그대로)
UA_CHROME_DESK = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
UA_SAMSUNG_DESK = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/27.0 Chrome/125.0.0.0 Safari/537.36"
UA_SAMSUNG_MOB = "Mozilla/5.0 (Linux; Android 14; SM-S921N) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/27.0 Chrome/125.0.0.0 Mobile Safari/537.36"
UA_IPHONE_DESK = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"
DEV = {
    "galaxy-chrome": {"device": "Galaxy S9+"},
    "galaxy-samsung": {"device": "Galaxy S9+", "ua": UA_SAMSUNG_MOB},
    "iphone-webkit": {"engine": "webkit", "device": "iPhone 14"},
    "ipad-webkit": {"engine": "webkit", "device": "iPad Pro 11"},
    "galaxy-chrome-desk": {"device": "Galaxy S9+", "ua": UA_CHROME_DESK},
    "galaxy-samsung-desk": {"device": "Galaxy S9+", "ua": UA_SAMSUNG_DESK},
    "iphone-webkit-desk": {"engine": "webkit", "device": "iPhone 14", "ua": UA_IPHONE_DESK},
}
PHONES_MOBILE = ("galaxy-chrome", "galaxy-samsung", "iphone-webkit")
PHONES_DESK = ("galaxy-chrome-desk", "galaxy-samsung-desk", "iphone-webkit-desk")
CTX = "{...PW.devices[E.device], locale: 'ko-KR'}"
ROUTE = td.ROUTE.replace(CTX, "{...PW.devices[E.device], ...(E.ua ? {userAgent: E.ua} : {}), locale: 'ko-KR'}").replace(
    "p.evaluate(code).catch(", "(S.jsurl ? p.evaluate(u => { location.href = u; }, code) : p.evaluate(code)).catch(")
assert ROUTE.count("E.ua ?") == 1 and ROUTE.count("S.jsurl") == 1
GO = "https://blog.naver.com/GoBlogWrite.naver"
MOBILE_WRITES = ("https://m.blog.naver.com/derenpick/postwrite", "https://m.blog.naver.com/PostWriteForm.naver?blogId=derenpick")


def _env(name: str) -> dict[str, str]:
    base = "iphone-webkit" if DEV[name].get("engine") == "webkit" else "galaxy-chrome"
    return td._env(base)


def _route(name: str, start: str, pages: dict[str, str] | None = None, *, jsurl: bool = False, **kw: Any) -> dict[str, Any]:
    env = _env(name)
    code = dayall.view(FakeDb(), td.DASH)["code"] if jsurl else td.built(FakeDb())
    r = subprocess.run([NODE, "-e", ROUTE.replace("__GEO__", td.GEO), code,
                        json.dumps({"eng": DEV[name], "start": start, "pages": pages or {}, "jsurl": jsurl, **kw}, ensure_ascii=False)],
                       capture_output=True, text=True, timeout=300, env=env)
    assert r.returncode == 0, r.stderr[-3000:]
    return json.loads(r.stdout)


def _mobile_write_hint(got: dict[str, Any], start: str) -> None:
    assert got["dialogs"] == [] and got["errors"] == [] and got["dash"] == [], got  # 이웃 한 번에(서이추·통계)로 새지 않음 — 대시보드 요청 0
    for run in got["runs"]:
        assert run["url"] == start and run["menu"] == 1 and not run["sb1"] and run["bar"] == "", run  # 스스로 옮기지 않음 · 두 번 눌러도 하나
        assert run["menuText"].startswith("하루치 한 번에 · 모바일 글쓰기 화면이에요 — 하루치 발행은 PC 글쓰기 화면에서만 돼요"), run["menuText"]
        assert run["menuLinks"] == [f"PC 글쓰기 (하루치 발행)|{GO}|"]


# ---------------------------------------------------------------- 1) 폰 모바일 화면의 m.blog 글쓰기
@needs_node
@pytest.mark.parametrize("start", MOBILE_WRITES)
@pytest.mark.parametrize("name", PHONES_MOBILE)
def test_phone_mobile_write_page_shows_desktop_hint_only_and_runs_nothing(name: str, start: str) -> None:
    got = _route(name, start, presses=2)
    _mobile_write_hint(got, start)
    t = got["runs"][0]["menuText"]
    assert "갤럭시 Chrome ⋮ → 데스크톱 사이트" in t and "삼성 인터넷 ≡ → 데스크톱 버전" in t and "데스크톱 웹사이트 요청" in t


# ---------------------------------------------------------------- 2) 그 밖 화면 메뉴의 데스크톱 안내
@needs_node
@pytest.mark.parametrize("name", list(DEV))
def test_menu_hints_desktop_only_on_phone_mobile_mode(name: str) -> None:
    got = _route(name, "https://www.naver.com/")
    run = got["runs"][0]
    assert got["dialogs"] == [] and got["errors"] == [] and got["dash"] == [] and run["menu"] == 1 and run["menuLinks"] == td.MENU
    assert run["menuText"].startswith("하루치 한 번에 · 어디서 할까요?")
    assert ("폰 모바일 화면이에요 — 글쓰기(하루치 발행)는 PC 화면에서만" in run["menuText"]) == (name in PHONES_MOBILE), (name, run["menuText"])


# ---------------------------------------------------------------- 3) 데스크톱 화면을 켠 폰 → PC 글쓰기에서 하루치
@needs_node
@pytest.mark.parametrize("name", PHONES_DESK)
def test_desktop_mode_phone_runs_the_day_on_pc_write_and_offers_next_steps(name: str) -> None:
    got = _route(name, "https://blog.naver.com/derenpick/postwrite", {"blog.naver.com/derenpick/postwrite": td.LATE}, wait=7000)
    run = got["runs"][0]
    assert got["dialogs"] == [] and got["errors"] == [] and run["menu"] == 0
    assert [d.split(" ")[0] for d in got["dash"]] == ["/dashboard/api/autopub_act"] and "a=next" in got["dash"][0] and "v=25" in got["dash"][0]
    assert run["bar"].startswith("하루치 한 번에 · ") and run["bar"].endswith(f" · v{autopub.version()}·전부"), run["bar"]
    assert run["nx"] == 1 and run["nxLinks"] == td.NX_LINKS


# ---------------------------------------------------------------- 4) 책갈피 주소 통째를 주소로 돌림
@needs_node
@pytest.mark.parametrize("name", ["galaxy-chrome", "iphone-webkit"])
def test_whole_bookmark_address_runs_as_an_address_on_mobile_write(name: str) -> None:
    v = dayall.view(FakeDb(), td.DASH)
    assert v["code"].startswith("javascript:") and 100_000 < v["len"] <= dayall.LEN_MAX
    got = _route(name, MOBILE_WRITES[0], jsurl=True)
    _mobile_write_hint(got, MOBILE_WRITES[0])


@needs_node
@pytest.mark.parametrize("name", ["galaxy-chrome-desk", "iphone-webkit-desk"])
def test_whole_bookmark_address_runs_the_day_on_pc_write(name: str) -> None:
    got = _route(name, "https://blog.naver.com/derenpick/postwrite", {"blog.naver.com/derenpick/postwrite": td.ED}, jsurl=True, wait=4000)
    run = got["runs"][0]
    assert got["dialogs"] == [] and got["errors"] == [] and run["menu"] == 0 and run["url"] == "https://blog.naver.com/derenpick/postwrite"
    assert [d.split(" ")[0] for d in got["dash"]] == ["/dashboard/api/autopub_act"]
    assert run["bar"].endswith(f" · v{autopub.version()}·전부") and run["nx"] == 1 and run["nxLinks"] == td.NX_LINKS, run


# ---------------------------------------------------------------- 5) 진짜 SE ONE (캐시 있을 때만) — 데스크톱 화면 폰
@needs_node
@pytest.mark.parametrize("ver", ["1.81.0", "2.21.0"])
@pytest.mark.parametrize("name", ["galaxy-chrome-desk", "iphone-webkit-desk"])
def test_real_se_one_desktop_mode_phone_two_posts_then_next_steps(name: str, ver: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests import test_dash_autopub_real as tr
    a = "{...PW.devices[opt.device], locale: 'ko-KR'}"
    assert tr.REAL_FLOW.count(a) == 1
    monkeypatch.setattr(tr, "REAL_FLOW", tr.REAL_FLOW.replace(a, "{...PW.devices[opt.device], ...(opt.ua ? {userAgent: opt.ua} : {}), locale: 'ko-KR'}"))
    monkeypatch.setitem(td.ENGINES, name, DEV[name])
    posts = td._posts([td._ba("finance"), td._ba("issue")])
    got = td._real(name, ver, posts, at=[3500])
    td._published(got, posts)
