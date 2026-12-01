"""클로드 한도 임박(>=88%) / 휴식(rest) 웹 푸시 알림 단위 테스트 (multi.py watch_tick)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dash_helpers import push_settings
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import multi

KST = ZoneInfo("Asia/Seoul")
EXPECTED_MSG = "클로드 한도 임박/휴식 — 창 1(Antigravity)에 '오늘 블로그 글 써줘' 하시면 ag-drafts로 바로 채워드려요"


def test_extract_claude_limit_signal_thresholds_and_rest_forms() -> None:
    now_ts = datetime(2026, 12, 1, 14, 0, tzinfo=KST).timestamp()
    reset_ts = int(datetime(2026, 12, 1, 21, 0, tzinfo=KST).timestamp())

    # 1) 87% 정상 상태 → 알림 없음
    assert multi.extract_claude_limit_signal(
        {"ai_cost": {"account_week_util_pct": 87, "resets_at": reset_ts, "cli_resting": False}},
        now_ts,
    ) is None

    # 2) 88% 임박 → util 신호 + resets_at 창 키
    s88 = multi.extract_claude_limit_signal(
        {"ai_cost": {"account_week_util_pct": 88, "resets_at": reset_ts}},
        now_ts,
    )
    assert s88 is not None and s88["reason"] == "util" and s88["window_key"] == f"reset:{reset_ts}"

    # 3) account_util 문자열 포맷 ("97% (풀림 12/01 21:00)") 도 인식
    s_str = multi.extract_claude_limit_signal(
        {"ai_cost": {"account_util": {"seven_day": "97% (풀림 12/01 21:00)"}}},
        now_ts,
    )
    assert s_str is not None and s_str["util_pct"] == 97.0 and "12/01 21:00" in s_str["window_key"]

    # 4) cli_resting / 활성 limit_hits / snap_try=rest 모두 인식
    s_rest = multi.extract_claude_limit_signal(
        {"ai_cost": {"cli_resting": True, "limit_until": "2026-12-01T21:00:00"}},
        now_ts,
    )
    assert s_rest is not None and s_rest["reason"] == "rest" and s_rest["resting"] is True

    s_hit_dict = multi.extract_claude_limit_signal(
        {"ai_cost": {"limit_hits": [{"key": "claude_cli", "until": "2026-12-01T21:00:00"}]}},
        now_ts,
    )
    assert s_hit_dict is not None and s_hit_dict["resting"] is True

    s_hit_str = multi.extract_claude_limit_signal(
        {"ai_cost": {"limit_hits": ["11-29 14:10 claude_cli → 풀림 12-01T21:00"]}},
        now_ts,
    )
    assert s_hit_str is not None and s_hit_str["resting"] is True

    # 5) 이미 지난 limit_hits 만 있으면 알림 없음
    assert multi.extract_claude_limit_signal(
        {"ai_cost": {"limit_hits": [{"key": "claude_cli", "until": "2026-12-01T13:00:00"}]}},
        now_ts,
    ) is None


async def test_claude_limit_push_dedup_window_and_quiet_hours(settings: Settings, tmp_path: Path) -> None:
    metrics_path = tmp_path / "blogauto.json"
    metrics_path.write_text("{}", encoding="utf-8")
    settings.dashboard.blogauto_metrics_path = str(metrics_path)
    bot = DealBot(push_settings(settings))

    pushes: list[tuple[str, str, str, str]] = []

    class FakeRouter:
        def devices(self) -> list[dict[str, str]]:
            return [{"id": "ipad-1"}]

        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append((title, body, url, tag))
            return 1

    try:
        bot.router = FakeRouter()
        mh = bot.dashboard.api.multi

        day_ts = datetime(2026, 12, 1, 14, 0, tzinfo=KST).timestamp()
        reset1 = int(datetime(2026, 12, 1, 21, 0, tzinfo=KST).timestamp())

        # 1) 80% 정상 → 무알림
        metrics_path.write_text(json.dumps({"ai_cost": {"account_week_util_pct": 80, "resets_at": reset1}}), encoding="utf-8")
        assert await mh.check_claude_limit_push(bot, now=day_ts) == "idle"
        assert pushes == []

        # 2) 89% 도달 → watch_tick 경로에서도 즉시 1통 전송 + 정확한 안내 문구 확인
        metrics_path.write_text(json.dumps({"ai_cost": {"account_week_util_pct": 89, "resets_at": reset1}}), encoding="utf-8")
        await mh.watch_tick(bot, now=day_ts)
        assert len(pushes) == 1
        assert pushes[0][1] == EXPECTED_MSG
        assert pushes[0][3] == multi.CLAUDE_LIMIT_PUSH_TAG

        # 3) 같은 한도 창에서 cli_resting 으로 넘어가도 중복 푸시 0건 (창당 1통)
        metrics_path.write_text(json.dumps({
            "ai_cost": {"account_week_util_pct": 100, "resets_at": reset1, "cli_resting": True,
                        "limit_until": "2026-12-01T21:00:00"},
        }), encoding="utf-8")
        assert await mh.check_claude_limit_push(bot, now=day_ts + 600) == "idle"
        assert len(pushes) == 1

        # 4) 다음 주 새 한도 창이 밤 무음 시간대(02:00 KST)에 도달 → quiet 보관 (푸시 0건)
        reset2 = int(datetime(2026, 12, 8, 21, 0, tzinfo=KST).timestamp())
        night_ts = datetime(2026, 12, 7, 2, 0, tzinfo=KST).timestamp()
        metrics_path.write_text(json.dumps({
            "ai_cost": {"account_week_util_pct": 92, "resets_at": reset2, "cli_resting": True},
        }), encoding="utf-8")
        assert await mh.check_claude_limit_push(bot, now=night_ts) == "quiet"
        assert len(pushes) == 1

        # 5) 아침 08:00 KST(무음 종료 후) → 보관한 1통 전달, 이후 재호출은 중복 방지
        morning_ts = datetime(2026, 12, 7, 8, 0, tzinfo=KST).timestamp()
        assert await mh.check_claude_limit_push(bot, now=morning_ts) == "pushed:1"
        assert len(pushes) == 2 and pushes[1][1] == EXPECTED_MSG
        assert await mh.check_claude_limit_push(bot, now=morning_ts + 600) == "idle"
        assert len(pushes) == 2
    finally:
        bot.db.close()
