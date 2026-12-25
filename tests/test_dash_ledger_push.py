"""쿠팡 하루 수익 → 파밍 허브 가계부 (주인 12/25 — dashboard/ledger_push.py).

가짜 허브(httpx.MockTransport)로만 — 실제 접속 없음. 줄 모양 · 줄 없는 날 0 · 음수 → 0 · 앞날 뺌 · 400줄 상한 ·
새로 읽었을 때만 · 404 는 다음 읽기 때 · 실패해도 예외 없음 · 로그·kv 에 열쇠·금액 없음 · earn.py 안 고침.
"""

from __future__ import annotations

import json
import logging
import subprocess
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import httpx
import pytest

from dealbot.dashboard import earn, ledger_push
from dealbot.storage.db import Database

HUB = "https://perpfarm.tail1234.ts.net"
TOKEN = "farm-tok-9f8e7d6c5b4a-SECRET"
TZ = "Asia/Seoul"
NOW = datetime(2026, 12, 25, 10, 0, tzinfo=ZoneInfo(TZ)).timestamp()
ROOT = Path(__file__).resolve().parents[1]


class Hub:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.reply = lambda req: httpx.Response(200, json={"ok": True, "new": 3, "updated": 0})

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.reply(request)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))

    def rows(self, i: int = -1) -> list[dict]:
        return json.loads(self.requests[i].content)["rows"]


@pytest.fixture
def bot(db: Database):  # type: ignore[no-untyped-def]
    ledger_push._next_check = 0.0
    s = SimpleNamespace(secrets=SimpleNamespace(farm_hub_url=HUB, farm_hub_token=TOKEN), dashboard=SimpleNamespace(farm_hub_url=""),
                        app=SimpleNamespace(timezone=TZ))
    return SimpleNamespace(db=db, settings=s)


def put(db: Database, day: str, sub: str, commission: int, cancel: int = 0) -> None:
    with db._tx() as c:
        c.execute("INSERT OR REPLACE INTO earn_coupang (day, sub_id, clicks, orders, amount, cancel_amount, commission, read_at) "
                  "VALUES (?, ?, 0, 0, 0, ?, ?, 'x')", (day, sub, cancel, commission))


def read_ok(db: Database, at: float = NOW) -> None:
    db.kv_set(ledger_push.K_LAST_OK, str(at))
    db.kv_set(ledger_push.K_ERR, "")


def own_log(caplog) -> str:  # type: ignore[no-untyped-def]
    """이 모듈이 남긴 로그만 (httpx 가 남기는 요청 줄에는 허브 주소가 있다 — farm.py 와 같음)."""
    return "\n".join(r.getMessage() for r in caplog.records if r.name == ledger_push.log.name)


async def run(bot, hub: Hub, now: float = NOW):  # type: ignore[no-untyped-def]
    ledger_push._next_check = 0.0
    async with hub.client() as c:
        return await ledger_push.tick(bot, client=c, clock=lambda: now)


async def test_rows_shape_and_zero_days(bot, caplog) -> None:  # type: ignore[no-untyped-def]
    put(bot.db, "2026-12-24", "a", 1234, cancel=99999)  # cancel_amount 는 주문 금액이라 빼지 않음
    put(bot.db, "2026-12-24", "b", 4321)
    put(bot.db, "2026-12-01", "", 777)
    put(bot.db, "2026-11-20", "", 55555)  # 창 밖 (11/26 ~ 12/25)
    read_ok(bot.db)
    hub = Hub()
    with caplog.at_level(logging.DEBUG):
        assert await run(bot, hub) == "ok"
    req = hub.requests[0]
    assert str(req.url) == HUB + "/api/ledger/income" and req.method == "POST"
    assert req.headers["authorization"] == f"Bearer {TOKEN}"
    body = json.loads(req.content)
    assert set(body) == {"rows"}
    rows = body["rows"]
    assert len(rows) == 30 and rows[0]["day"] == "2026-11-26" and rows[-1]["day"] == "2026-12-25"
    by = {r["day"]: r for r in rows}
    assert by["2026-12-24"] == {"source": "coupang", "account": "main", "day": "2026-12-24", "amount": 5555, "currency": "KRW",
                                "cat": "aff", "name": "쿠팡 파트너스"}
    assert by["2026-12-01"]["amount"] == 777 and by["2026-12-25"]["amount"] == 0
    assert sum(r["amount"] for r in rows) == 5555 + 777
    assert all(type(r["amount"]) is int and "state" not in r for r in rows)
    # 로그·kv: 열쇠·금액 없음
    assert TOKEN not in caplog.text
    text = own_log(caplog) + "".join(f"{r['key']}={r['value']}" for r in bot.db._q("SELECT key, value FROM kv"))
    for bad in (TOKEN, "5555", "1234", "4321", "777", "Bearer"):
        assert bad not in text
    assert "ok rows=30" in own_log(caplog)
    last = json.loads(bot.db.kv_get(ledger_push.K_LAST))
    assert last == {"at": int(NOW), "ok": True, "rows": 30, "code": 200}


async def test_negative_day_sends_zero_and_warns_without_amount(bot, caplog) -> None:  # type: ignore[no-untyped-def]
    put(bot.db, "2026-12-20", "a", -98765)
    put(bot.db, "2026-12-20", "b", 100)
    read_ok(bot.db)
    hub = Hub()
    with caplog.at_level(logging.DEBUG):
        assert await run(bot, hub) == "ok"
    assert {r["day"]: r["amount"] for r in hub.rows()}["2026-12-20"] == 0
    assert any(r.levelno == logging.WARNING for r in caplog.records)
    assert "98765" not in caplog.text and "98665" not in caplog.text


async def test_future_days_never_sent(bot) -> None:  # type: ignore[no-untyped-def]
    put(bot.db, "2026-12-26", "", 500)
    read_ok(bot.db)
    hub = Hub()
    await run(bot, hub)
    assert max(r["day"] for r in hub.rows()) == "2026-12-25"
    # 시계가 어긋나 읽은 시각이 오늘보다 뒤여도 오늘까지만
    rows, _ = ledger_push.build_rows(bot.db, NOW + 3 * 86400, date(2026, 12, 25), TZ)
    assert rows[-1]["day"] == "2026-12-25" and all(r["day"] <= "2026-12-25" for r in rows)


async def test_row_cap_400(bot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(ledger_push, "WINDOW_DAYS", 500)
    rows, _ = ledger_push.build_rows(bot.db, NOW, date(2026, 12, 25), TZ)
    assert len(rows) == 400 and rows[-1]["day"] == "2026-12-25"
    assert ledger_push.ROWS_MAX == 400


def test_window_matches_earn() -> None:
    assert ledger_push.WINDOW_DAYS == earn.WINDOW_DAYS == 30
    assert (ledger_push.K_LAST_OK, ledger_push.K_ERR) == (earn.K_LAST_OK, earn.K_ERR)


async def test_only_after_new_read_and_throttle(bot) -> None:  # type: ignore[no-untyped-def]
    hub = Hub()
    assert await run(bot, hub) is None and not hub.requests  # 아직 읽은 적 없음
    read_ok(bot.db)
    assert await run(bot, hub) == "ok"
    assert await run(bot, hub, NOW + 3600) is None and len(hub.requests) == 1  # 같은 읽기는 다시 안 보냄
    read_ok(bot.db, NOW + 3 * 3600)
    async with hub.client() as c:  # 15분에 한 번만 확인
        ledger_push._next_check = 0.0
        assert await ledger_push.tick(bot, client=c, clock=lambda: NOW + 3 * 3600) == "ok"
        read_ok(bot.db, NOW + 3 * 3600 + 60)
        assert await ledger_push.tick(bot, client=c, clock=lambda: NOW + 3 * 3600 + 120) is None
        assert await ledger_push.tick(bot, client=c, clock=lambda: NOW + 3 * 3600 + 901) == "ok"
    assert len(hub.requests) == 3


async def test_skip_when_last_read_failed_or_not_configured(bot) -> None:  # type: ignore[no-untyped-def]
    hub = Hub()
    read_ok(bot.db)
    bot.db.kv_set(ledger_push.K_ERR, "시간당 한도")
    assert await run(bot, hub) is None
    bot.db.kv_set(ledger_push.K_ERR, "")
    bot.settings.secrets.farm_hub_token = ""
    assert await run(bot, hub) is None
    bot.settings.secrets.farm_hub_token = TOKEN
    bot.settings.secrets.farm_hub_url = "https://evil.example.com"  # ts.net 이 아니면 열쇠를 싣지 않음
    assert await run(bot, hub) is None and not hub.requests


async def test_404_waits_for_next_read(bot, caplog) -> None:  # type: ignore[no-untyped-def]
    hub = Hub()
    hub.reply = lambda req: httpx.Response(404, text="not found")
    read_ok(bot.db)
    with caplog.at_level(logging.DEBUG):
        assert await run(bot, hub) == "fail"
    assert json.loads(bot.db.kv_get(ledger_push.K_LAST)) == {"at": int(NOW), "ok": False, "rows": 30, "code": 404}
    assert bot.db.kv_get(ledger_push.K_SENT_FOR) is None
    assert await run(bot, hub, NOW + 1800) is None and len(hub.requests) == 1  # 같은 읽기로는 다시 안 부름
    hub.reply = lambda req: httpx.Response(200, json={"new": 0})
    read_ok(bot.db, NOW + 3 * 3600)
    assert await run(bot, hub, NOW + 3 * 3600) == "ok" and len(hub.requests) == 2
    assert TOKEN not in caplog.text


async def test_failures_do_not_raise_and_retry(bot, caplog) -> None:  # type: ignore[no-untyped-def]
    put(bot.db, "2026-12-24", "", 31337)
    read_ok(bot.db)
    hub = Hub()
    replies = [lambda req: httpx.Response(500, text="boom 31337"), lambda req: httpx.Response(200, text="<html>"),
               lambda req: httpx.Response(200, json={"ok": True}), lambda req: httpx.Response(302, headers={"location": "https://x.example/"})]

    def down(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot reach {req.url} with {TOKEN}")

    with caplog.at_level(logging.DEBUG):
        for i, rep in enumerate([*replies, down]):
            hub.reply = rep
            assert await run(bot, hub, NOW + i * 900) == "fail"
            assert json.loads(bot.db.kv_get(ledger_push.K_LAST))["ok"] is False
        assert len(hub.requests) == 5 and bot.db.kv_get(ledger_push.K_SENT_FOR) is None
        hub.reply = lambda req: httpx.Response(201, json={"new": 1})
        assert await run(bot, hub, NOW + 6 * 900) == "ok"
    assert TOKEN not in caplog.text and "31337" not in caplog.text and HUB not in own_log(caplog)
    assert set(json.loads(bot.db.kv_get(ledger_push.K_LAST))) == {"at", "ok", "rows", "code"}


def test_earn_untouched_and_scheduled() -> None:
    assert "ledger_push.tick(bot)" in (ROOT / "src/dealbot/scheduler.py").read_text(encoding="utf-8")
    src = (ROOT / "src/dealbot/dashboard/earn.py").read_text(encoding="utf-8")
    assert "ledger" not in src
    got = subprocess.run(["git", "diff", "--name-only", "origin/main", "--", "src/dealbot/dashboard/earn.py", "src/dealbot/dashboard/static/earn.js"],
                         cwd=ROOT, capture_output=True, text=True, check=False)
    if got.returncode == 0:
        assert got.stdout.strip() == ""
