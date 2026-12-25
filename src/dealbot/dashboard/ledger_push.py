"""쿠팡 파트너스 하루 수익을 파밍 허브 가계부로 보낸다 (주인 12/25 승인).

- 언제: scheduler.dashboard_loop 가 1분마다 tick 을 부르지만 실제 확인은 15분에 한 번, 그리고 쿠팡 실적을 새로 읽었을 때만
  (kv earn:coupang:last_ok 가 마지막으로 보낸 값 kv ledger:coupang:sent_for 와 다를 때). earn.py 는 건드리지 않고 그 결과(DB·kv)만 읽는다.
  마지막 읽기가 실패했으면(kv earn:coupang:err) 보내지 않는다.
- 무엇: 마지막으로 읽은 30일 창(읽은 날 포함 30일, 한국 날짜)의 날짜별 수익 합 = earn_coupang.commission 을 서브아이디 모두 더한 값.
  창 안에 줄이 없는 날은 0. 오늘(한국 날짜)보다 뒤는 보내지 않는다. 합이 0보다 작으면 0 으로 보내고 경고만 남긴다.
- 취소: earn_coupang.cancel_amount 는 취소된 '주문 금액'(cancels 리포트의 gmv — 수익이 아님)이라 수익에서 빼지 않는다 (단위가 다름).
  commission 은 쿠팡 commission 리포트(정산 기준 — 취소가 이미 반영된 값)를 그대로 더한 것. 그 리포트를 못 쓰는 계정이면 earn.py 가
  주문 줄의 수익 합으로 대신 채우는데, 이때는 취소 전 값이고 표에서 가려낼 칸이 없다 (다음 읽기에 쿠팡 값이 바뀌면 같은 날을 다시 보냄).
- 어디로: FARM_HUB_URL + /api/ledger/income (POST JSON, Authorization: Bearer FARM_HUB_TOKEN — 주소·열쇠는 farm.FarmProxy.target 그대로:
  https *.ts.net 만, 리디렉션 안 따라감). 20초. 404 = 허브가 아직 이 주소를 모름 → 다음 읽기 때 다시. 그 밖의 실패 = 15분 뒤 다시.
  어떤 실패도 봇을 멈추지 않는다.
- 남기는 것: 로그에는 성공·실패·줄 수·응답 코드만. 열쇠·금액·상품·주문은 로그·kv 어디에도 없다 (공개 저장소).
  kv ledger:coupang:last = {"at", "ok", "rows", "code"} 뿐.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from dealbot.dashboard.farm import FarmProxy

log = logging.getLogger(__name__)

K_LAST_OK, K_ERR = "earn:coupang:last_ok", "earn:coupang:err"  # earn.py 가 쓰는 칸 (읽기만)
K_SENT_FOR, K_SKIP_FOR, K_LAST = "ledger:coupang:sent_for", "ledger:coupang:skip_for", "ledger:coupang:last"
PATH = "/api/ledger/income"
WINDOW_DAYS = 30  # earn.WINDOW_DAYS 와 같음 (tests/test_dash_ledger_push.py 가 고정)
CHECK_SEC = 15 * 60
TIMEOUT_S = 20.0
ROWS_MAX = 400
_next_check = 0.0


def build_rows(db: Any, last_ok: float, today: date, tz: str) -> tuple[list[dict[str, Any]], int]:
    """(보낼 줄, 0 으로 올린 음수 날 수). 창 = 마지막으로 읽은 날 포함 30일, 오늘보다 뒤는 뺌, 많으면 최근 400일만."""
    end = min(datetime.fromtimestamp(last_ok, ZoneInfo(tz)).date(), today)
    start = datetime.fromtimestamp(last_ok, ZoneInfo(tz)).date() - timedelta(days=WINDOW_DAYS - 1)
    got = {r["day"]: int(r["total"] or 0) for r in db._q(
        "SELECT day, SUM(commission) AS total FROM earn_coupang WHERE day >= ? AND day <= ? GROUP BY day", (start.isoformat(), end.isoformat()))}
    rows: list[dict[str, Any]] = []
    negative = 0
    d = start
    while d <= end:
        amount = got.get(d.isoformat(), 0)
        if amount < 0:
            negative, amount = negative + 1, 0
        rows.append({"source": "coupang", "account": "main", "day": d.isoformat(), "amount": amount, "currency": "KRW",
                     "cat": "aff", "name": "쿠팡 파트너스"})
        d += timedelta(days=1)
    return rows[-ROWS_MAX:], negative


def _record(db: Any, now: float, ok: bool, rows: int, code: int) -> None:
    db.kv_set(K_LAST, json.dumps({"at": int(now), "ok": ok, "rows": rows, "code": code}))


async def tick(bot: Any, *, client: httpx.AsyncClient | None = None, clock: Callable[[], float] = time.time) -> str | None:
    """보냈으면 'ok', 실패면 'fail', 보낼 게 없거나 아직 때가 아니면 None. 예외는 밖으로 내지 않는다."""
    global _next_check
    now = clock()
    if now < _next_check:
        return None
    _next_check = now + CHECK_SEC
    db = bot.db
    raw = db.kv_get(K_LAST_OK) or ""
    if not raw or raw in (db.kv_get(K_SENT_FOR), db.kv_get(K_SKIP_FOR)) or (db.kv_get(K_ERR) or ""):
        return None
    url, token = FarmProxy(SimpleNamespace(bot=bot)).target()
    if not (url and token):
        return None
    rows: list[dict[str, Any]] = []
    code = 0
    try:
        tz = bot.settings.app.timezone
        rows, negative = build_rows(db, float(raw), datetime.fromtimestamp(now, ZoneInfo(tz)).date(), tz)
        if negative:
            log.warning("ledger push coupang: 수익 합이 0보다 작은 날 %d개 — 0 으로 보냄", negative)
        if not rows:
            return None
        own = client is None
        c = client or httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=httpx.Timeout(TIMEOUT_S, connect=10.0))
        try:
            r = await c.post(url + PATH, json={"rows": rows}, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT_S)
        finally:
            if own:
                await c.aclose()
        code = int(r.status_code)
        body = r.json() if 200 <= code < 300 else None
        if isinstance(body, dict) and "new" in body:
            db.kv_set(K_SENT_FOR, raw)
            _record(db, now, True, len(rows), code)
            log.info("ledger push coupang: ok rows=%d", len(rows))
            return "ok"
        if code == 404:  # 허브가 아직 이 주소를 모름 — 이번 읽기는 건너뛰고 다음 읽기 때 다시
            db.kv_set(K_SKIP_FOR, raw)
    except Exception as e:  # noqa: BLE001 — 예외 글에는 주소·본문이 섞일 수 있어 종류만
        log.warning("ledger push coupang: failed (%s) rows=%d", type(e).__name__, len(rows))
        _record(db, now, False, len(rows), code)
        return "fail"
    log.warning("ledger push coupang: failed code=%d rows=%d", code, len(rows))
    _record(db, now, False, len(rows), code)
    return "fail"
