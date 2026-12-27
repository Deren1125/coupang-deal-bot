"""하루치 한 번에 v20 기본 켜짐 (주인 12/27 01:3x "그냥 확실하게 최대한 되게 만들어서, 클릭 안하고 한번에 버튼 되게 만들어주라").

내일 아침 진짜 글과 같은 모양으로 본다: Blog-Auto(origin/main 8cc41f70)는 세 블로그 모두 꾸밈 표시를 냄 —
트로트·라커룸 channel.rich_blocks (c8528a51) · 데런픽 blogauto/pick_rich.py (f6e8a762 · paste VERSION 21).
묶음 tests/fixtures/blogauto_paste_1227_{issue,finance,hotdeal}.json = Blog-Auto 자신의 paste.package 로 만든 것
(tests/test_rich_blocks_1223 _rich_draft · tests/test_flow pick_post 원고 · 사진 주소만 dash.test 로 · 끝 태그 줄은 Blog-Auto 그대로 → 딜봇이 kkumi.stamp 로 시각을 넣음).
1) 진짜 SE ONE 2.21.0 (TAPFREE_SE1_CACHE 가 있을 때만) · 크롬·아이패드 웹킷·아이폰 웹킷·갤럭시 크롬: 하루치 세 편이 누름 없이 —
   제목 칸에 제목 · 원고 글이 빠짐없이 한 번씩 · 큰 따옴표 소제목 = quotation(default) · 긴 선 = horizontalLine(line1) · 사진 수 · '같은 글 두 번' 없음.
2) 가짜 에디터 merge 모드 (글 부품을 빈 첫 칸·앞 글 부품에 합침 — 새 id 없음): 같은 세 편이 누름 없이."""
from __future__ import annotations

import html as H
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
BLOGS = ("issue", "finance", "hotdeal")  # 데런픽 · 트로트 · 라커룸
BA = {b: json.loads((FIX / f"blogauto_paste_1227_{b}.json").read_text(encoding="utf-8")) for b in BLOGS}
# 모의 발행 창 카테고리 목록 (데런픽 블로그 것)에 트로트·라커룸 카테고리를 더함 — 세 블로그 글을 한 모의 블로그에 올리므로
CAT_AT = "<li><span>레전드 다시 보기</span></li>"
CATS = CAT_AT + "<li><span>회차·결말 정리</span></li><li><span>KBO 소식</span></li>"
CAT = {"issue": "셀럽 소식", "finance": "회차·결말 정리", "hotdeal": "KBO 소식"}  # Blog-Auto 끝 태그 줄 첫 칸
ZW = re.compile(r"[\u200b-\u200d\u2060-\u2064\ufeff]")


def _lines(h: str) -> list[str]:
    """원고의 글 줄 (문단·인용구 문단 · 태그 줄·빈 줄·표시 줄 뺌)."""
    out = []
    for m in re.finditer(r"<p[^>]*>(.*?)</p>", h, re.S):
        if "\u2064" in m.group(1):
            continue
        t = ZW.sub("", H.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).replace("\xa0", " ").strip()
        if t:
            out.append(t)
    return out


def _nn(s: str) -> str:
    return re.sub(r"\s+", "", ZW.sub("", s.replace("\xa0", " ")))


def _posts(when) -> list[dict]:  # noqa: ANN001
    posts = []
    for i, b in enumerate(BLOGS):
        at = when.replace(hour=19 + i).strftime("%Y-%m-%dT%H:%M")
        h = kkumi.stamp(BA[b]["html"], at)
        assert h != BA[b]["html"] and kkumi.stamped(h) == at, b  # Blog-Auto 끝 태그 줄에 시각이 들어감
        posts.append({"id": f"rsv:issue:{21 + i}", "title": BA[b]["title"], "at": at, "label": "내일", "photos": h.count("<img"), "disc": False, "text": "", "html": h})
    return posts


def test_fixtures_carry_rich_marks_for_all_three_blogs() -> None:
    for b in BLOGS:
        h = BA[b]["html"]
        assert h.count("<img") == BA[b]["photos"] > 0, b
        assert len(re.findall(r"<blockquote><p[^>]*>\u2061", h)) >= 2 and h.count("<p>\u2063\u2061</p>") >= 2, b  # 큰 따옴표 소제목 · 긴 선
        assert '<span style="font-size:24px"><b>' in h and "se-ff-nanumuriddalsongeulssi" in h, b  # 첫 낱말 크게 · 손글씨
        assert "\u2064" in h and "media:" not in h and len(_lines(h)) >= 10, b


def _text_complete(text: str, h: str, who: str) -> None:
    """원고 글 줄이 화면 글에 빠짐없이 · 원고에 나온 만큼만 (두 번 넣지 않음)."""
    lines, got, src = _lines(h), _nn(text), _nn("\n".join(_lines(h)))
    for s in lines:
        assert got.count(_nn(s)) == src.count(_nn(s)), (who, s, got.count(_nn(s)), src.count(_nn(s)))


# ── 1) 진짜 SE ONE ─────────────────────────────────────────────

@needs_node
@pytest.mark.parametrize("ver", ["2.21.0", "1.81.0"])
@pytest.mark.parametrize("engine", ["chromium", "ipad-webkit", "iphone-webkit", "galaxy-chrome"])
def test_v20_default_real_se_one_whole_day_with_blogauto_1227_packages_no_taps(engine: str, ver: str) -> None:
    """ver 1.81.0 = 주인 블로그 에디터 빌드 (12/27 13:0x 진단 b=1.81.0 — TAPFREE_SE181_CACHE 폴더)."""
    from tests.test_dash_autopub_real import SE_VERS
    cache = os.environ.get(SE_VERS[ver])
    if not cache:
        pytest.skip(SE_VERS[ver] + " 없음 — 진짜 SE ONE 시험은 손으로 켤 때만")
    env = _playwright_env()
    if env is None:
        pytest.skip("node playwright·크롬 없음")
    from tests import test_dash_autopub_real as tr
    from tests.test_dash_kkumi_when import RSV

    if tr.ENGINES[engine].get("engine") == "webkit" and subprocess.run(
            [NODE, "-e", "require('playwright').webkit.launch().then(b=>b.close()).then(()=>process.exit(0),()=>process.exit(3))"], env=env, capture_output=True, timeout=60).returncode:
        pytest.skip("웹킷 없음")
    Path(cache).mkdir(parents=True, exist_ok=True)
    when = ta._tomorrow()
    posts = _posts(when)
    # 기본 판 = 연결 탭 책갈피 (kv 값 없음 → 에디터 길 v20)
    from tests.test_dash_kkumi_v20 import KV
    db = KV({autopub.KV_SECRET: "ab" * 32})
    assert kkumi.api_on(db) and autopub.view(db, "https://dash.test")["version"] == autopub.version() == 24
    loader = unquote(autopub.bookmarklet("https://dash.test/dashboard/api/autopub_act", "KEY", True)[len("javascript:"):])
    assert tr.PUBLISH.count(CAT_AT) == 1
    page = tr.PAGE_T.replace("__SEVER__", ver).replace("__PUBLISH__", tr.PUBLISH.replace(CAT_AT, CATS)).replace("__RSV__", RSV.replace("__MODE__", "full").replace("</body></html>", ""))
    opt = {"mode": "xhr", "hands": False, "cache": cache, "jpg": tr._jpg(), "give_up": 420, **tr.ENGINES[engine]}
    out = subprocess.run([NODE, "-e", tr.REAL_FLOW, page, loader, json.dumps(posts, ensure_ascii=False), json.dumps(opt)],
                         capture_output=True, text=True, timeout=1700, env=env)
    assert out.returncode == 0, out.stderr[-3000:]
    got = json.loads(out.stdout)
    bars = got["bars"]
    assert got["dialogs"] == [] and set(got["outside"]) <= {"ssl.pstatic.net", "nlog.naver.com"}, (got["dialogs"], got["outside"])  # 막은 것: 사진 편집기 CSS · 1.81.0 에디터 자기 기록(nlog — 막힘)
    assert not any("눌러 주세요" in x and "책갈피" not in x for x in bars), [x for x in bars if "눌러" in x]  # 제목 칸·본문 누름 부탁 0
    assert not any("두 번" in x for x in bars) and not any("두 번" in (d.get("n") or "") for d in got["done"]), [x for x in bars if "두 번" in x]
    assert [(d["id"], d["r"]) for d in got["done"]] == [(p["id"], r) for p in posts for r in ("hold", "ok")], (got["done"], bars[-6:])
    for b, p, x in zip(BLOGS, posts, got["pub"], strict=True):
        assert x["title"] == p["title"] == x["domTitle"] and x["first"] == "documentTitle" and x["bad"] == [], (b, x["title"], x["bad"])
        # 1.81.0 은 화면 밖 사진을 늦게 그림 (자리 그림 data:image/svg — 모형에는 올린 주소) → 사진 주소는 모형(comps I:)으로 · 화면은 수와 자리 그림만
        lazy = ("data:image/svg+xml",) if ver == "1.81.0" else ()
        assert x["imgs"] == p["photos"] == len(x["domImgs"]) and all(i.startswith((tr.UP[2:], *lazy)) for i in x["domImgs"]), (b, x["imgs"], p["photos"], x["domImgs"])
        assert len([k for k in x["comps"] if k[:2] == "I:"]) == p["photos"] and all(k.startswith(tr.UP) for k in x["comps"] if k[:2] == "I:"), (b, x["comps"])
        assert x["calls"].count("img:byfile") == p["photos"] and not any(k.startswith("paste") for k in x["calls"]), (b, x["calls"])  # 글·사진 모두 에디터 명령 (붙여넣기 0)
        comps = [k for k in x["comps"] if k != "T:"]
        kinds = [{"text": "T", "image": "I", "quotation": "Q", "horizontalLine": "L"}[d] for d, k in zip(x["dom"], x["comps"], strict=True) if k != "T:"]
        assert kinds == [k[0] for k in comps], (b, x["dom"], x["comps"])
        h = p["html"]
        heads = [ZW.sub("", H.unescape(re.sub(r"<[^>]+>", "", m))).strip() for m in re.findall(r"<blockquote><p[^>]*>\u2061(.*?)</p>", h)]
        assert [k.split(":", 2)[2] for k in comps if k.startswith("Q:default:")] == heads, (b, comps, heads)  # 큰 따옴표 소제목 = 인용구 부품 (순서대로)
        assert sum(k == "L:line1" for k in comps) == h.count("<p>\u2063\u2061</p>"), (b, comps)  # 긴 선 = 선 부품
        assert x["tags"] and x["tags"].split() == ["#" + t for t in BA[b]["tags"]] and x["cat"] == CAT[b], (b, x["tags"], x["cat"])
        _text_complete(x["text"], h, b)
    assert got["end"].endswith(f" · v{autopub.version()}") and "올린 글 3" in got["end"] and "에디터 길" not in got["end"], got["end"]


# ── 2) 가짜 에디터 merge 모드 ─────────────────────────────────────

@needs_node
def test_v20_merge_mode_fake_editor_takes_blogauto_1227_packages_without_taps(monkeypatch: pytest.MonkeyPatch) -> None:
    """글 부품을 빈 첫 칸(같은 id)·앞 글 부품에 합치는 에디터에서도 세 편 모두 누름 없이 · 다시 넣기·두 벌 없음 · 빈 첫 칸 id 그대로."""
    from tests import test_dash_autopub_v20 as t20

    editor = ta._editor
    assert editor().count(CAT_AT) == 1
    monkeypatch.setattr(ta, "_editor", lambda *a, **k: editor(*a, **k).replace(CAT_AT, CATS))
    posts = _posts(ta._tomorrow())
    got = t20._run("merge", posts)
    assert got["dialogs"] == [], got["dialogs"]
    assert [(d["id"], d["r"]) for d in got["done"]] == [(p["id"], r) for p in posts for r in ("hold", "ok")], (got["done"], got["bars"][-6:])
    assert not [x for x in got["bars"] if "눌러 주세요" in x] and got.get("hands", 0) == 0
    assert not any("두 번" in x for x in got["bars"]), [x for x in got["bars"] if "두 번" in x]
    assert len(got["calls"]) == len(posts)
    for b, p, x, c in zip(BLOGS, posts, got["pub"], got["calls"], strict=True):
        assert x["title"] == p["title"] and x["imgs"] == p["photos"] and c["lost"] == 0, (b, x["title"], x["imgs"], c["lost"])
        assert x["tags"].split() == ["#" + t for t in BA[b]["tags"]] and x["cat"] == CAT[b], (b, x["tags"], x["cat"])
        assert c["merged"] >= 1 and c["model"][0]["id"] == "SE-e0", (b, c["merged"], c["model"][:1])  # 빈 첫 칸 id 그대로 (합쳐짐)
        _text_complete(x["text"], p["html"], b)
        _text_complete(t20._text_of(c["model"]), p["html"], b + " 모형")
        eg = autopub.EG_RE.findall(next(d for d in got["done"] if d["id"] == p["id"] and d["r"] == "ok")["n"] or "")
        assert not any(e.startswith("TX") for e in eg), (b, eg)
    assert got["bars"][-1].endswith(f" · v{autopub.version()}"), got["bars"][-1]
