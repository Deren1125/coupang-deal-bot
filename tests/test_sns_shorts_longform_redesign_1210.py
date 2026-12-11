"""대시보드 SNS 탭 '숏폼 / 롱폼' 정리 테스트 (Deren님 12/10 · 유료 호출 0)."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dealbot.dashboard import uploadplan

TZ = ZoneInfo("Asia/Seoul")
STATIC = Path(__file__).resolve().parents[1] / "src" / "dealbot" / "dashboard" / "static"


class _FakeDB:
    def __init__(self) -> None:
        self._kv: dict[str, str] = {}

    def kv_get(self, k: str) -> str | None:
        return self._kv.get(k)

    def kv_set(self, k: str, v: str) -> None:
        self._kv[k] = v


class _FakeBot:
    def __init__(self) -> None:
        self.db = _FakeDB()
        self.settings = type("S", (), {"app": type("A", (), {"timezone": "Asia/Seoul"})()})()


def _seed(bot: _FakeBot, items: list[dict], *, yt: dict | None = None) -> None:
    cleaned = uploadplan.clean(items, TZ)
    bot.db.kv_set(uploadplan.CACHE_KEY, json.dumps({"state": "ok", "at": 1.0, "tried": 1.0, "items": cleaned}, ensure_ascii=False))
    if yt is not None:
        bot.db.kv_set(uploadplan.YT_KEY, json.dumps({"yt": yt, "tried": 1.0, "ok_at": 1.0, "fails": 0}, ensure_ascii=False))


def test_sns_view_owner_only_cards_easy_status_channel_names_no_email_and_archive() -> None:
    bot = _FakeBot()
    now_dt = datetime(2026, 12, 10, 11, 0, tzinfo=TZ)
    iso = lambda dt: dt.isoformat()

    _seed(
        bot,
        [
            # 자동 유튜브 예약 → 기본 'Deren님이 할 일' 카드에서 숨김 (자동 접힘 칸 + 7일 달력에만 표시)
            {"id": "yt-auto-1", "when": iso(now_dt.replace(hour=17, minute=30)), "platform": "youtube_shorts",
             "channel": "motivation", "status": "대기", "what": "쇼츠", "title": "마트 카트 바퀴 비밀", "gate_ok": True},
            {"id": "yt-auto-2", "when": iso(now_dt + timedelta(days=1)), "platform": "youtube_shorts",
             "channel": "main", "status": "보냄", "what": "쇼츠", "title": "부산 지하철 60대 미담", "gate_ok": True},
            # 수동 손일 1: 네이버 클립 수동 업로드
            {"id": "clip-1", "when": iso(now_dt.replace(hour=18)), "platform": "naver_clip",
             "channel": "kculture", "status": "대기", "what": "쇼츠", "title": "Korean convenience store cup ice",
             "file_url": "https://3-35-144-76.sslip.io/a.mp4", "gate_ok": True},
            # 수동 손일 2: 사연 한 숟갈 본편 공개 후 25시간 경과 + 첫 댓글 미고정 (이메일 노출 금지 검증 포함!)
            {"id": "sen-ep2-main", "when": iso(now_dt - timedelta(hours=25)), "public_at": iso(now_dt - timedelta(hours=25)),
             "platform": "youtube_long", "channel": "senior", "status": "공개", "what": "롱폼 본편",
             "title": "사연 한 숟갈 2편 본편", "platform_id": "abcdefghijk", "comment_posted": True,
             "comment": "여러분 생각은 어떠신가요?", "note": "eunji.secret@gmail.com 으로 고정하세요", "gate_ok": True},
            # 24시간 안 미고정 영상 → 할 일 탭·숏폼 탭 둘 다 숨김 (12/11 규칙)
            {"id": "yt-within-24h", "when": iso(now_dt - timedelta(hours=3)), "public_at": iso(now_dt - timedelta(hours=3)),
             "platform": "youtube_shorts", "channel": "main", "status": "공개", "what": "쇼츠",
             "title": "방금 공개된 미고정 쇼츠", "platform_id": "Within24h01", "comment_posted": True, "comment": "댓글", "gate_ok": True},
            # 수동 손일 3: 사연 한 숟갈 2편 딸린 쇼츠 + 관련 동영상 연결 필요
            {"id": "sen-ep2-sh1", "when": iso(now_dt + timedelta(hours=2)), "platform": "youtube_shorts",
             "channel": "senior", "status": "공개", "what": "쇼츠 A", "title": "2편 예고 쇼츠 A",
             "platform_id": "12345678901", "note": "본편 관련 동영상 연결 필요", "gate_ok": True},
            {"id": "sen-ep2-sh2", "when": iso(now_dt + timedelta(days=1)), "platform": "youtube_shorts",
             "channel": "senior", "status": "대기", "what": "쇼츠 B", "title": "2편 예고 쇼츠 B", "gate_ok": True},
            # 보관 대상들: opsfile, animals, lookbook, 두부, channel 없음, 대체됨, 2주 넘은 보류
            {"id": "old-ops", "when": iso(now_dt), "platform": "youtube_shorts", "channel": "opsfile", "status": "대기", "title": "옛 정부작전파일"},
            {"id": "old-ani", "when": iso(now_dt), "platform": "youtube_shorts", "channel": "animals", "status": "대기", "title": "옛 동물"},
            {"id": "old-lb", "when": iso(now_dt), "platform": "instagram_reels", "channel": "lookbook", "status": "대기", "title": "룩북"},
            {"id": "old-dubu", "when": iso(now_dt), "platform": "youtube_shorts", "channel": "politics", "status": "대기", "title": "두부 알바 쇼츠"},
            {"id": "old-noch", "when": iso(now_dt), "platform": "youtube_shorts", "channel": "", "status": "대기", "title": "채널 없음"},
            {"id": "old-rep", "when": iso(now_dt), "platform": "youtube_shorts", "channel": "politics", "status": "대체됨", "title": "교체된 편"},
            {"id": "old-hold", "when": iso(now_dt - timedelta(days=20)), "platform": "instagram_reels", "channel": "senior", "status": "보류", "title": "20일 지난 보류 사본"},
        ],
        yt={"kind": "login", "why": "쿠키 만료", "ts": now_dt.timestamp(), "page": "/ytlogin.html"},
    )

    v = uploadplan.view(bot, now=now_dt.timestamp())
    sv = v["sns_view"]

    # 1) 기본 화면 'Deren님이 할 일'에는 수동 손일 + 로그인 필요 + 24시간 지난 미고정 댓글 + 관련 동영상만 (자동 유튜브·24h안·보관 제외!)
    owner_ids = {c["id"] for c in sv["owner_cards"]}
    assert {"yt-login-required", "clip-1", "sen-ep2-main", "sen-ep2-sh1"} <= owner_ids
    assert "yt-auto-1" not in owner_ids
    assert "yt-auto-2" not in owner_ids
    assert "yt-within-24h" not in owner_ids
    assert not ({"old-ops", "old-ani", "old-lb", "old-dubu", "old-noch", "old-rep", "old-hold"} & owner_ids)

    # 2) 한 줄 지시 + 계정 표기 규칙(이메일 미노출) + 쉬운 상태 단어
    main_card = next(c for c in sv["owner_cards"] if c["id"] == "sen-ep2-main")
    assert "[사연 한 숟갈]" in main_card["instruction"]
    assert "첫 댓글 고정" in main_card["instruction"]
    assert "본 구글 (창작층)" in main_card["instruction"]
    assert "@" not in main_card["instruction"] and "eunji" not in main_card["instruction"]
    assert "@" not in main_card["note"]
    assert main_card["status_label"] == "공개됨"

    auto_by_id = {c["id"]: c for c in sv["auto_items"]}
    assert auto_by_id["yt-auto-1"]["channel_name"] == "쓸데없는데 궁금해"
    assert auto_by_id["yt-auto-1"]["status_label"] == "예약됨"
    assert auto_by_id["yt-auto-2"]["channel_name"] == "고마운 이야기"
    assert auto_by_id["yt-auto-2"]["status_label"] == "올라감(비공개)"

    # 3) 보관 접힘 칸 (삭제 0 · 7건 전부 숨김)
    arch_by_id = {c["id"]: c for c in sv["archived_items"]}
    assert {"old-ops", "old-ani", "old-lb", "old-dubu", "old-noch", "old-rep", "old-hold"} == set(arch_by_id.keys())
    assert arch_by_id["old-ops"]["channel_name"] == "옛 정부작전파일"
    assert arch_by_id["old-hold"]["status_label"] == "올리지 않음"

    # 4) 다음 7일 달력 (채널 × 7일 · 예약 있음 ✓ / 빈 칸 ⚠️)
    cal = sv["calendar_7d"]
    assert len(cal["days"]) == 7
    cal_by_ch = {c["channel_id"]: c for c in cal["channels"]}
    assert cal_by_ch["cartoon_short"]["cells"][0]["mark"] == "✓"
    assert cal_by_ch["cartoon_short"]["cells"][1]["mark"] == "⚠️"
    assert cal_by_ch["story_short"]["cells"][1]["mark"] == "✓"

    # 5) 롱폼 탭: 사연 한 숟갈 편별(본편 1줄 + 딸린 쇼츠 접힘)
    eps = sv["longform_episodes"]
    assert len(eps) == 1 and eps[0]["label"] == "2편"
    assert eps[0]["main"]["id"] == "sen-ep2-main"
    assert {s["id"] for s in eps[0]["shorts"]} == {"sen-ep2-sh1", "sen-ep2-sh2"}

    # 6) 할일 탭(todo_items)도 숏폼 탭과 동일: 24시간 안 미고정은 숨기고 24시간 지난 미고정은 표시 (12/11 원칙)
    todo_ids = {x["id"] for x in v["todo_items"]}
    assert "yt-within-24h" not in todo_ids
    assert "sen-ep2-main" in todo_ids


def test_shorts_js_syntax_and_ui_markers() -> None:
    js_path = STATIC / "shorts.js"
    proc = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    txt = js_path.read_text(encoding="utf-8")
    for marker in ("Deren님이 할 일", "다음 7일 예약 달력", "자동 예약·공개됨", "보관 (", "사연 한 숟갈 편별", "딸린 쇼츠", "숏폼", "롱폼"):
        assert marker in txt


def test_unassigned_channel_active_owner_tasks_stay_visible() -> None:
    """channel 이 비어 있더라도 오늘·앞으로 수동 업로드나 확인·오류 손일은 보관 칸으로 숨기지 않음."""
    bot = _FakeBot()
    now_dt = datetime(2026, 12, 10, 11, 0, tzinfo=TZ)
    iso = lambda dt: dt.isoformat()

    _seed(
        bot,
        [
            {"id": "todo-noch", "platform": "todo", "what": "목소리 선택", "title": "목소리 고르기", "note": "시료 확인"},
            {"id": "clip-noch-today", "when": iso(now_dt.replace(hour=19)), "platform": "naver_clip", "status": "대기", "title": "오늘 클립"},
            {"id": "err-noch", "when": iso(now_dt.replace(hour=12)), "platform": "youtube_shorts", "status": "실패", "title": "인증 오류", "error": "전화 인증 필요"},
            {"id": "auto-noch", "when": iso(now_dt.replace(hour=18)), "platform": "youtube_shorts", "status": "대기", "title": "채널 없는 자동 예약"},
            {"id": "old-noch", "when": iso(now_dt - timedelta(days=10)), "platform": "naver_clip", "status": "대기", "title": "10일 전 클립"},
        ],
    )
    sv = uploadplan.view(bot, now=now_dt.timestamp())["sns_view"]
    owner_ids = {c["id"] for c in sv["owner_cards"]}
    arch_ids = {c["id"] for c in sv["archived_items"]}
    assert {"todo-noch", "clip-noch-today", "err-noch"} <= owner_ids
    assert "auto-noch" in arch_ids and "auto-noch" not in owner_ids
    assert "old-noch" in arch_ids and "old-noch" not in owner_ids
