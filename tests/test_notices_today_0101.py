"""알림 분야 머리말 + 대시보드 '오늘 온 알림' 칸 (주인 01/01 — "알림이 오리 모양·삼성 인터넷·Sns-board 로 다 달라서 무슨 알림인지,
뭘 해야 하는지 지우고 나면 알기 어려워 · 대시보드에 조그만 화면으로 블로그·쇼츠·퍼프덱스 분야별로 중요한 것 위주로").

1) 머리말: 모든 웹 푸시 제목 앞 [블로그]·[쇼츠]·[딜] (한 함수 area_of) · 이미 있으면 두 번 안 붙임 · 본문 '할 일: …' 줄이 맨 앞
2) 기록: 보낸 푸시의 제목·본문·분야·대시보드 주소가 push_log 에 (푸시 주소·키 없음)
3) notices.view: 분야 나누기 · 중요도 순 · 같은 알림 한 줄(몇 번) · 해결된 것 흐리게 아래로 · 어제 보기 · 7일 밖 거부 · 쇼츠 할 일 줄
4) 퍼프덱스: 주소가 비면 '연결 전' 한 줄(요청 0) · 있으면 가짜 서버에서 읽어 그날 것만 · 1시간 기억 · https 만 · 리다이렉트 안 따라감
5) API: 로그인 아래 · no-store · 틀린 day 400
6) routine.js·todohub.js: 칸이 할 일 탭 맨 위 (#tdh 첫 자식 · 접지 않음) · 진짜 브라우저 아이폰 크기 (NTC_SHOT 이 있으면 저장)
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from dash_helpers import (
    ORIGIN,
    Clock,
    PushServer,
    decrypt,
    get_json,
    push_settings,
    session_headers,
    subscription,
)
from dealbot.app import DealBot
from dealbot.bridge.kakao_out import KakaoOut
from dealbot.config import Settings
from dealbot.dashboard import notices, shtodo, webapp
from dealbot.notify import area as areamod
from dealbot.notify.router import NotifyRouter, dress
from dealbot.storage.db import Database

TZ = ZoneInfo("Asia/Seoul")
STATIC = webapp.STATIC_DIR
NODE = shutil.which("node")
T0 = datetime(2027, 1, 1, 21, 0, tzinfo=TZ).timestamp()


@pytest.fixture(autouse=True)
def _reset() -> None:
    notices.reset()
    shtodo.reset()
    yield
    notices.reset()
    shtodo.reset()


class Env:
    def __init__(self, tmp: Path) -> None:
        self.db = Database(tmp / "t.db")
        self.clock = Clock(T0)
        self.server = PushServer(201)
        self.kakao = KakaoOut(tmp, bridge_ok=lambda: True, inbox=lambda x: True, clock=self.clock)
        self.router = NotifyRouter(self.db, data_dir=tmp, http=self.server.client(), public_url=ORIGIN, tz="Asia/Seoul",
                                   kakao=self.kakao, clock=self.clock)
        self.ua = None

    def device(self) -> None:
        from dealbot.notify import webpush

        body, self.ua = subscription()
        self.router.store.add_sub(endpoint=body["endpoint"], endpoint_hash=webpush.endpoint_hash(body["endpoint"]),
                                  p256dh=body["keys"]["p256dh"], auth=body["keys"]["auth"], label="iPhone", session="s1", now=self.clock())

    def open(self, key: str, kind: str = "link_request", *, src: str = "dealbot", iid: str = "deal-1", **kw: Any) -> str:
        n = {"src": src, "key": key, "kind": kind, "iid": iid, "title": f"{key} 제목", "body": "대시보드에서 해 주세요", "short": key,
             "ttl_h": 24, "at": self.clock()}
        n.update(kw)
        return self.router.open(n)

    def pushes(self) -> list[dict[str, Any]]:
        return [decrypt(r.content, self.ua) for r in self.server.requests]


@pytest.fixture
def env(tmp_path: Path):  # type: ignore[no-untyped-def]
    e = Env(tmp_path)
    yield e
    e.db.close()


# ---------------------------------------------------------------- 1) 머리말
def test_area_rules_one_function() -> None:
    a = areamod.area_of
    assert a(tag="shorts-owner") == "shorts" and a(tag="yt-alive") == "shorts" and a(iid="sht-abc") == "shorts"
    assert a(tag="night-ready") == "blog" and a(tag="stats-remind") == "blog" and a(tag="digest") == "blog"
    assert a(iid="post-issue-3", src="dealbot") == "blog" and a(iid="ready-instant-1720") == "blog" and a(src="blogauto", iid="sys-blogauto") == "blog"
    assert a(iid="conn-naver-hotdeal") == "blog" and a(kind="blogauto_down", iid="sys-blogauto") == "blog"
    assert a(iid="deal-12", src="dealbot", kind="link_request") == "deal" and a(tag="earn") == "deal" and a(tag="openchat-5") == "deal"
    assert a(iid="sns-instagram") == "deal" and a(tag="") == "deal"


def test_prefix_once_and_todo_first() -> None:
    assert areamod.with_prefix("🔔 쇼츠 할 일 3건", "shorts") == "[쇼츠] 🔔 쇼츠 할 일 3건"
    assert areamod.with_prefix("[쇼츠] 이미 붙음", "blog") == "[쇼츠] 이미 붙음"  # 두 번 안 붙임 (다른 분야 머리말도 그대로)
    assert areamod.with_prefix("[속보] 라커룸", "blog") == "[블로그] [속보] 라커룸"  # 분야가 아닌 [ ] 는 제목의 일부
    assert areamod.strip_prefix("[딜] 🎉 수익") == "🎉 수익" and areamod.strip_prefix("그냥") == "그냥"
    assert areamod.todo_first("설명 줄\n할 일: 고정 댓글 달기\n끝") == "할 일: 고정 댓글 달기\n설명 줄\n끝"
    assert areamod.todo_first("할 일: 먼저\n뒤") == "할 일: 먼저\n뒤" and areamod.todo_first("할 일 없음 · 그대로") == "할 일 없음 · 그대로"
    assert areamod.todo_of("a\n할 일: 책갈피 누르기") == "책갈피 누르기" and areamod.todo_of("없음") == ""
    p = dress({"type": "event", "title": "[블로그] 내일 글 준비 끝", "body": "세 블로그\n할 일: 예약 걸기", "tag": "night-ready"})
    assert p["title"] == "[블로그] 내일 글 준비 끝" and p["body"].startswith("할 일: 예약 걸기") and p["area"] == "blog"
    p2 = dress(p)
    assert p2["title"] == p["title"] and p2["body"] == p["body"]  # 두 번 입혀도 같음
    assert dress({"type": "test", "title": "🔔 테스트 알림", "body": "x"})["title"] == "🔔 테스트 알림"


async def test_every_push_kind_gets_a_prefix_and_is_logged(env: Env) -> None:
    env.device()
    env.open("link:1", iid="deal-1")
    env.clock.tick(21)
    await env.router.tick()
    env.open("draft:issue:7", "draft_ready", src="blogauto", iid="post-issue-7", title="글 발행 준비", body="설명\n할 일: 책갈피로 발행")
    env.clock.tick(21)
    await env.router.tick()
    await env.router.push_event("🔔 쇼츠 할 일 2건", "고정댓글 2 — SNS 숏폼 탭에서 바로 처리하세요", url="/dashboard/#/sns/shorts", tag="shorts-owner")
    await env.router.push_event("🌙 내일 올릴 글 준비 끝", "세 블로그 15편", url="/dashboard/#/todo", tag="night-ready")
    await env.router.push_event("🎉 제휴 수익이 생겼어요!", "1건", url="/dashboard/#/stats", tag="earn")
    await env.router.push_digest("digest-20270101-pm", "🌙 저녁 정리", "오늘 한 일")
    ps = env.pushes()
    assert [p["title"] for p in ps] == ["[딜] link:1 제목", "[블로그] 글 발행 준비", "[쇼츠] 🔔 쇼츠 할 일 2건", "[블로그] 🌙 내일 올릴 글 준비 끝",
                                       "[딜] 🎉 제휴 수익이 생겼어요!", "[블로그] 🌙 저녁 정리"]
    assert ps[1]["body"].startswith("할 일: 책갈피로 발행")
    rows = env.router.store.pushes_between(T0 - 10, T0 + 3600)
    assert [(r["type"], r["tag"], r["area"]) for r in rows] == [("item", "deal-1", "deal"), ("item", "post-issue-7", "blog"),
                                                                ("event", "shorts-owner", "shorts"), ("event", "night-ready", "blog"),
                                                                ("event", "earn", "deal"), ("digest", "digest", "blog")]
    assert rows[0]["title"] == "[딜] link:1 제목" and rows[0]["url"] == "/dashboard/go/deal-1" and rows[0]["sent"] == 1
    cols = {r["name"] for r in env.db._conn.execute("PRAGMA table_info(push_log)").fetchall()}  # noqa: SLF001
    assert {"title", "body", "area", "url"} <= cols and not {"endpoint", "p256dh", "auth"} & cols  # 푸시 주소·키는 남기지 않음


async def test_push_with_no_device_is_not_listed(env: Env) -> None:
    assert await env.router.push_event("x", "y", url="/dashboard/#/todo", tag="night-ready") == 0
    assert env.router.store.pushes_between(0, T0 + 10) == []


# ---------------------------------------------------------------- 3) notices.view
class Bot:
    def __init__(self, env: Env, perpdex_url: str = "") -> None:
        self.router = env.router
        self.db = env.db
        self.settings = Settings()
        self.settings.notices.perpdex_url = perpdex_url


def no_shorts(monkeypatch: pytest.MonkeyPatch, v: dict[str, Any] | None = None) -> None:
    async def f(tz: ZoneInfo, now: float | None = None) -> dict[str, Any]:
        return v or {"ok": False, "hm": "21:00", "items": [], "ask": [], "left": 0, "likes": []}
    monkeypatch.setattr(shtodo, "view", f)


def area(v: dict[str, Any], k: str) -> dict[str, Any]:
    return next(a for a in v["areas"] if a["k"] == k)


async def test_view_groups_by_area_orders_by_importance_and_merges_repeats(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    no_shorts(monkeypatch)
    env.device()
    env.open("link:1", iid="deal-1", title="무선청소기 링크", body="할 일: 쿠팡 링크 넣기")
    env.clock.tick(21)
    await env.router.tick()
    env.clock.tick(600)
    env.open("publish_broken", "publish_broken", iid="sys-dealbot", sev="stop", title="⛔ 발행이 멈췄어요", body="서버 점검")
    env.clock.tick(21)
    await env.router.tick()
    env.open("published", "published", iid="deal-9", title="채널에 올림", body="딜 14개")  # DIGEST (푸시 안 감) → 소식
    for i in range(3):  # 같은 쇼츠 알림 3번 → 한 줄 ×3 (마지막 글)
        env.clock.tick(60)
        await env.router.push_event(f"🔔 쇼츠 할 일 {i + 1}건", f"고정댓글 {i + 1}\n할 일: 유튜브에서 고정", url="/dashboard/#/sns/shorts", tag="shorts-owner")
    await env.router.push_event("🌙 내일 올릴 글 준비 끝", "세 블로그 15편", url="/dashboard/#/todo", tag="night-ready")
    env.open("draft:issue:7", "draft_ready", src="blogauto", iid="post-issue-7", title="글 발행", body="데런픽 7번")
    env.clock.tick(21)
    await env.router.tick()
    env.router.resolve("blogauto", ["draft:issue:7"])  # 해결 → 흐리게 · 아래로
    env.clock.tick(60)
    v = await notices.view(Bot(env), None, now=env.clock())
    assert v["ok"] and v["day"] == "2027-01-01" and v["today"] and v["yday"] == "2026-12-31"
    assert [a["k"] for a in v["areas"]] == ["blog", "shorts", "deal", "perpdex"]
    deal = area(v, "deal")
    assert [x["title"] for x in deal["items"]] == ["⛔ 발행이 멈췄어요", "무선청소기 링크", "채널에 올림"]  # 급함 → 할 일 → 소식
    assert [x["level"] for x in deal["items"]] == ["bad", "todo", "info"] and deal["bad"] == 1 and deal["todo"] == 1
    assert deal["items"][1]["todo"] == "쿠팡 링크 넣기" and deal["items"][1]["url"] == "#/i/deal-1" and deal["items"][1]["n"] == 1
    assert deal["items"][2]["n"] == 0 and deal["items"][0]["hm"] == "21:10"
    sh = area(v, "shorts")
    assert len(sh["items"]) == 1 and sh["items"][0]["title"] == "🔔 쇼츠 할 일 3건" and sh["items"][0]["n"] == 3  # 머리말은 뺌
    assert sh["items"][0]["todo"] == "유튜브에서 고정" and sh["items"][0]["url"] == "#/sns/shorts"
    blog = area(v, "blog")
    assert [(x["title"], x["done"]) for x in blog["items"]] == [("🌙 내일 올릴 글 준비 끝", False), ("글 발행", True)]
    assert blog["items"][0]["url"] == "#/todo" and blog["todo"] == 1
    assert area(v, "perpdex")["items"] == [] and area(v, "perpdex")["note"] == notices.PERPDEX_OFF
    assert all(a["show"] == 3 for a in v["areas"])
    body = json.dumps(v, ensure_ascii=False)
    for bad in ("endpoint", "p256dh", "fcm.googleapis", "push.apple"):
        assert bad not in body


async def test_yesterday_and_seven_day_window(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    no_shorts(monkeypatch)
    env.device()
    env.clock.t = T0 - 86400  # 어제 21:00
    await env.router.push_event("📊 오늘 통계 보내기", "책갈피", url="/dashboard/#/connect", tag="stats-remind")
    env.clock.t = T0
    bot = Bot(env)
    today = await notices.view(bot, None, now=T0)
    assert area(today, "blog")["items"] == []
    y = await notices.view(bot, "2026-12-31", now=T0)
    assert not y["today"] and y["day"] == "2026-12-31" and [x["title"] for x in area(y, "blog")["items"]] == ["📊 오늘 통계 보내기"]
    assert (await notices.view(bot, "2026-12-26", now=T0))["yday"] == ""  # 7일째 날 — 그 전날 단추 없음
    for bad in ("2026-12-25", "2027-01-02", "어제", "2027-1-1", "2027-13-01"):
        with pytest.raises(ValueError):
            await notices.view(bot, bad, now=T0)


async def test_quiet_notice_and_batch_push_are_not_extra_lines(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    no_shorts(monkeypatch)
    env.device()
    env.open("link:1", iid="deal-1")
    env.open("photo:2", "photo_need", iid="deal-2")
    env.clock.tick(21)
    await env.router.tick()
    assert env.pushes()[0]["type"] == "batch"
    with env.router.quiet("deal-3"):
        env.open("link:3", iid="deal-3")
    v = await notices.view(Bot(env), None, now=env.clock())
    items = area(v, "deal")["items"]
    assert sorted(x["key"] for x in items) == ["i:deal-1", "i:deal-2"] and all(x["n"] == 1 for x in items)


async def test_shorts_todo_line_only_today(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_routine_shorts_todo_1230 import sample

    no_shorts(monkeypatch, shtodo.clean(sample(), TZ)[0])
    v = await notices.view(Bot(env), None, now=T0)
    [x] = area(v, "shorts")["items"]
    assert x["title"] == "영상 올린 뒤 할 일 4개" and x["todo"] == "고정댓글 2 · 롱폼·숏폼 연결 1 · 답할 것 1" and x["url"] == "#/todo/shorts"
    assert x["hm"] == "지금" and not x["done"]
    assert area(await notices.view(Bot(env), "2026-12-31", now=T0), "shorts")["items"] == []


# ---------------------------------------------------------------- 4) 퍼프덱스
PD_URL = "https://perp.example/owner/notices.json"


def fake_pd(monkeypatch: pytest.MonkeyPatch, answer: Any) -> list[str]:
    calls: list[str] = []

    async def f(url: str) -> tuple[int, bytes]:
        calls.append(url)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(notices, "fetch", f)
    return calls


async def test_perpdex_off_when_url_empty_makes_no_request(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    no_shorts(monkeypatch)
    calls = fake_pd(monkeypatch, (200, b"{}"))
    for url in ("", "http://perp.example/x.json", "https://u:p@perp.example/x", "https://perp.example:8443/x"):
        notices.reset()
        v = await notices.view(Bot(env, url), None, now=T0)
        assert area(v, "perpdex")["note"] == notices.PERPDEX_OFF
    assert calls == []


async def test_perpdex_reads_fake_server_hourly_and_only_that_day(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    no_shorts(monkeypatch)
    data = {"owner_notices": [
        {"at": T0 - 3600, "level": "bad", "title": "⛔ 봇 멈춤", "body": "오라클 서버 메모리", "todo": "서버 재시작 눌러 주세요", "url": "https://perp.example/p"},
        {"at": "2027-01-01T18:30:00+09:00", "level": "info", "title": "오늘 수익 +3.2%", "body": "포지션 2개"},
        {"at": T0 - 86400, "level": "warn", "title": "어제 것", "todo": "x"},
        {"at": T0, "level": "warn", "title": "자바 주소", "url": "javascript:alert(1)"},
        {"title": "시각 없음"}, "글자",
    ]}
    calls = fake_pd(monkeypatch, (200, json.dumps(data).encode()))
    bot = Bot(env, PD_URL)
    v = await notices.view(bot, None, now=T0)
    pd = area(v, "perpdex")
    assert [x["title"] for x in pd["items"]] == ["⛔ 봇 멈춤", "자바 주소", "오늘 수익 +3.2%"] and pd["note"] == ""
    assert pd["items"][0]["level"] == "bad" and pd["items"][0]["todo"] == "서버 재시작 눌러 주세요" and pd["items"][0]["url"] == "https://perp.example/p"
    assert pd["items"][1]["url"] == "" and pd["items"][2]["level"] == "info" and pd["items"][2]["note"] == "포지션 2개"
    await notices.view(bot, None, now=T0 + 3599)
    assert calls == [PD_URL]  # 1시간 기억
    await notices.view(bot, None, now=T0 + 3601)
    assert calls == [PD_URL] * 2
    y = await notices.view(bot, "2026-12-31", now=T0 + 3601)
    assert [x["title"] for x in area(y, "perpdex")["items"]] == ["어제 것"]


@pytest.mark.parametrize("answer", [(500, b""), (413, b""), (200, b"not json"), (200, b"[1]"), (200, b'{"owner_notices": "x"}'), TimeoutError("slow")])
async def test_perpdex_failure_is_one_quiet_line(env: Env, monkeypatch: pytest.MonkeyPatch, answer: Any) -> None:
    no_shorts(monkeypatch)
    fake_pd(monkeypatch, answer)
    v = await notices.view(Bot(env, PD_URL), None, now=T0)
    assert area(v, "perpdex")["items"] == [] and area(v, "perpdex")["note"] == "퍼프덱스 알림을 못 읽었어요 (21:00)"


async def test_perpdex_get_limits_size_and_no_redirects(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    seen: dict[str, Any] = {}

    class R:
        status_code = 200

        async def aiter_bytes(self):  # type: ignore[no-untyped-def]
            for _ in range(300):
                yield b"x" * 1024

    class S:
        async def __aenter__(self) -> R:
            return R()

        async def __aexit__(self, *a: Any) -> None:
            return None

    class C:
        def __init__(self, **kw: Any) -> None:
            seen.update(kw)

        async def __aenter__(self) -> C:
            return self

        async def __aexit__(self, *a: Any) -> None:
            return None

        def stream(self, method: str, url: str, headers: dict[str, str]) -> S:
            seen["method"] = method
            return S()
    monkeypatch.setattr(httpx, "AsyncClient", C)
    st, body = await notices._get(PD_URL)  # noqa: SLF001
    assert (st, body) == (413, b"") and seen["follow_redirects"] is False and seen["timeout"] == 5.0 and seen["method"] == "GET"


# ---------------------------------------------------------------- 5) API
@pytest.fixture
def bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b
    b.db.close()


async def test_api_guarded_no_store_and_bad_day(bot: DealBot, monkeypatch: pytest.MonkeyPatch) -> None:
    no_shorts(monkeypatch)
    st, _body, _h = await get_json(bot, "/dashboard/api/notices_today", {":peer": "127.0.0.1"})
    assert st in (302, 401, 403)
    h = session_headers(bot)
    bot.router.store.log_push(type_="event", tag="shorts-owner", sent=1, failed=0, now=__import__("time").time(),
                              title="[쇼츠] 🔔 쇼츠 할 일 1건", body="할 일: 고정", area="shorts", url="/dashboard/#/sns/shorts")
    st, v, hd = await get_json(bot, "/dashboard/api/notices_today", h)
    assert st == 200 and hd.get("Cache-Control") == "no-store" and v["today"]
    assert area(v, "shorts")["items"][0]["title"] == "🔔 쇼츠 할 일 1건"
    st, v2, _ = await get_json(bot, "/dashboard/api/notices_today?day=1999-01-01", h)
    assert st == 400 and v2["code"] == "bad_day"


# ---------------------------------------------------------------- 6) 화면
def test_routine_js_has_the_box_on_top() -> None:
    js = (STATIC / "routine.js").read_text(encoding="utf-8")
    assert "/dashboard/api/notices_today" in js and "id: 'ntc'" in js and "'오늘 온 알림'" in js and "'어제 보기'" in js
    assert "W.SBRoutine.ntc = ntc;" in js and "if (nx) box.prepend(nx);" in js
    hub = (STATIC / "todohub.js").read_text(encoding="utf-8")
    assert "R.ntc ? R.ntc()" in hub and "box.replaceChildren(...(nx ? [nx] : []), ...(sx ? [sx] : [])" in hub


BROWSER = r"""
const {chromium} = require('playwright');
const fs = require('fs'), path = require('path');
const [html, boot, rt, nt, dir, shot] = process.argv.slice(1);
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 390, height: 844}, deviceScaleFactor: 2, serviceWorkers: 'block', hasTouch: true});
  const p = await ctx.newPage(), errors = [], asked = [];
  p.on('pageerror', e => errors.push(String(e)));
  p.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  await p.route('http://dash.test/**', r => {
    const u = new URL(r.request().url()), j = d => r.fulfill({contentType: 'application/json', body: d});
    if (u.pathname === '/dashboard/') return r.fulfill({contentType: 'text/html', body: html});
    if (u.pathname.startsWith('/dashboard/static/')) {
      const f = path.join(dir, path.basename(u.pathname));
      return fs.existsSync(f) ? r.fulfill({contentType: f.endsWith('.css') ? 'text/css' : f.endsWith('.js') ? 'text/javascript' : 'image/png', body: fs.readFileSync(f)})
        : r.fulfill({status: 404, body: ''});
    }
    if (u.pathname === '/dashboard/api/routine') return j(rt);
    if (u.pathname === '/dashboard/api/notices_today') { asked.push(u.search); return j(nt); }
    if (u.pathname === '/dashboard/api/shorts_todo') return j(JSON.stringify({ok: true, at: '', items: [], ask: [], left: 0}));
    if (u.pathname === '/dashboard/api/state') return j(boot);
    return j('{}');
  });
  await p.goto('http://dash.test/dashboard/#/todo');
  await p.waitForFunction(() => document.querySelector('#tdh #ntc'));
  await p.waitForTimeout(500);
  const look = () => p.evaluate(() => { const t = document.getElementById('tdh'), s = document.getElementById('ntc');
    return {first: t.firstElementChild && t.firstElementChild.id, y: Math.round(s.getBoundingClientRect().top), text: s.innerText,
      rows: [...s.querySelectorAll('.nl')].map(e => [e.getAttribute('data-k'), e.className, e.getAttribute('href')]),
      wide: document.documentElement.scrollWidth}; });
  const out = {top: await look()};
  if (shot) await p.screenshot({path: shot});
  await p.click('#ntc button.lnk:text("더 보기 1개")'); await p.waitForTimeout(200);
  out.more = await look();
  await p.click('#ntc button.lnk:text("어제 보기")'); await p.waitForTimeout(400);
  out.asked = asked; out.errors = errors;
  console.log(JSON.stringify(out));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""


def fake_view() -> dict[str, Any]:
    def it(key: str, level: str, hm: str, title: str, todo: str = "", note: str = "", url: str = "", n: int = 1, done: bool = False) -> dict[str, Any]:
        return {"key": key, "level": level, "hm": hm, "title": title, "todo": todo, "note": note, "url": url, "n": n, "done": done}
    return {"ok": True, "day": "2027-01-01", "today": True, "yday": "2026-12-31", "tday": "2027-01-01", "hm": "21:40", "areas": [
        {"k": "blog", "label": "블로그", "show": 3, "bad": 0, "todo": 2, "items": [
            it("p:night-ready", "todo", "21:05", "🌙 내일 올릴 글 준비 끝 (15편)", todo="하루치 한 번에 책갈피로 예약", url="#/todo"),
            it("i:post-issue-7", "todo", "20:12", "데런픽 글 사진 고르기", todo="사진 2장 고르기", url="#/i/post-issue-7", n=2),
            it("p:stats-remind", "info", "21:30", "📊 오늘 통계 보내기", note="아이패드 사파리에서 책갈피", url="#/connect"),
            it("i:post-hotdeal-3", "todo", "09:40", "라커룸 글 발행", url="#/i/post-hotdeal-3", done=True)]},
        {"k": "shorts", "label": "쇼츠", "show": 3, "bad": 0, "todo": 1, "items": [
            it("sht", "todo", "지금", "영상 올린 뒤 할 일 3개", todo="고정댓글 2 · 롱폼·숏폼 연결 1", url="#/todo/shorts", n=0)]},
        {"k": "deal", "label": "딜", "show": 3, "bad": 1, "todo": 0, "items": [
            it("i:sys-dealbot", "bad", "18:02", "⛔ 인스타 연결이 끊겼어요", todo="연결 탭에서 다시 연결", url="#/i/sns-instagram")]},
        {"k": "perpdex", "label": "퍼프덱스", "show": 3, "bad": 0, "todo": 0, "items": [], "note": notices.PERPDEX_OFF}]}


async def test_real_browser_iphone_box_on_top(bot: DealBot, settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dash_helpers import blogauto_status
    from dealbot.dashboard import logins, routine
    from test_dash_kkumi import _playwright_env
    from test_dash_routine import SLOTS, item, tz_now, with_routine

    monkeypatch.setattr(logins, "mall_todo", lambda *a, **k: [])
    penv = _playwright_env()
    if penv is None:
        pytest.skip("node playwright·크롬 없음")
    day = tz_now(bot).date().isoformat()
    with_routine(tmp_path, {"day": day, "slots": SLOTS, "items": [item("pub:issue:1", "s1", group="발행", blog="issue", title="데런픽 글 발행", min=5)]})
    blogauto_status(settings)
    html = (await bot.web.dispatch("GET", "/dashboard/", session_headers(bot)))[1]
    boot = html.split('<script type="application/json" id="boot">', 1)[1].split("</script>", 1)[0]
    shot = os.environ.get("NTC_SHOT", "")
    out = subprocess.run([NODE or "node", "-e", BROWSER, html, boot, json.dumps(routine.view(bot), ensure_ascii=False),
                          json.dumps(fake_view(), ensure_ascii=False), str(STATIC), shot], capture_output=True, text=True, timeout=180, env=penv)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["errors"] == [], got["errors"]
    t = got["top"]
    assert t["first"] == "ntc" and 0 <= t["y"] < 200 and t["wide"] <= 390, t  # 할 일 탭 맨 위 · 접지 않음 · 옆으로 안 넘침
    assert "오늘 온 알림" in t["text"] and "어제 보기" in t["text"] and "블로그 · 할 일 2" in t["text"] and "딜 · 급함 1" in t["text"]
    assert "할 일: 하루치 한 번에 책갈피로 예약" in t["text"] and "×2" in t["text"] and "더 보기 1개" in t["text"]
    assert notices.PERPDEX_OFF in t["text"]
    assert [r[0] for r in t["rows"]] == ["p:night-ready", "i:post-issue-7", "p:stats-remind", "sht", "i:sys-dealbot"]  # 분야마다 3줄
    assert t["rows"][0][2] == "#/todo" and "bad" in t["rows"][4][1]
    for bad in ("[object", "undefined", "NaN", "null"):
        assert bad not in t["text"], bad
    m = got["more"]
    assert [r[0] for r in m["rows"]][3] == "i:post-hotdeal-3" and " dn" in m["rows"][3][1] and "접기" in m["text"]  # 해결된 것 흐리게
    assert got["asked"][-1] == "?day=2026-12-31"


def test_all_in_one_night_title_has_no_area_prefix():
    from dealbot.notify import area
    assert area.with_prefix("🌙 오늘 밤 할 일 — 내일 글 다 준비됐어요", "blog") == "🌙 오늘 밤 할 일 — 내일 글 다 준비됐어요"
    assert area.with_prefix("🌙 오늘 밤 할 일 한 번에", "blog") == "🌙 오늘 밤 할 일 한 번에"
    assert area.with_prefix("내일 올릴 글", "blog") == "[블로그] 내일 올릴 글"
