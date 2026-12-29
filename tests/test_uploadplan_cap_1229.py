"""12/29 쇼츠 세션 제보 — upload_tasks.json 243개, clean() 이 앞 200개만 읽어 파일 끝에 붙은 새 할 일(12/28 오후 뒤 쇼츠·네이버 클립 카드)이 빠짐.

→ 전부 읽고 id 겹치면 먼저 온 것, ITEMS_MAX 를 넘으면 열린 것·최근 것 먼저 남기고 지난 끝난 것부터 버림.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dealbot.dashboard import uploadplan

TZ = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 29, 12, 0, tzinfo=TZ)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _old_done(i: int) -> dict:
    return {"id": f"old{i}", "when": _iso(NOW - timedelta(days=30, hours=i)), "platform": "youtube_shorts",
            "title": f"옛 영상 {i}", "status": "공개" if i % 2 else "완료", "description": "설명 " * 50}


def test_250_rows_newest_open_at_end_survive(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(uploadplan, "ITEMS_MAX", 200)
    rows = [_old_done(i) for i in range(230)]
    rows += [{"id": f"new{i}", "when": _iso(NOW + timedelta(hours=i)), "platform": "naver_clip",
              "title": f"새 클립 {i}", "status": "대기"} for i in range(15)]
    rows += [{"id": f"todo{i}", "platform": "todo", "title": f"확인 {i}"} for i in range(5)]  # 날짜·상태 없음
    assert len(rows) == 250
    got = uploadplan.clean(rows, TZ, now=NOW.timestamp())
    ids = [x["id"] for x in got]
    assert len(got) == 200
    for i in range(15):
        assert f"new{i}" in ids
    for i in range(5):
        assert f"todo{i}" in ids
    # 남긴 것은 파일 순서 그대로 — 새 항목이 끝에
    assert ids[-20:] == [f"new{i}" for i in range(15)] + [f"todo{i}" for i in range(5)]


def test_old_finished_dropped_first(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(uploadplan, "ITEMS_MAX", 10)
    rows = [_old_done(i) for i in range(8)]  # old0 이 가장 최근, old7 이 가장 옛것
    rows.insert(0, {"id": "fail", "when": _iso(NOW - timedelta(days=60)), "title": "옛 실패", "status": "실패"})
    rows.insert(1, {"id": "gate", "when": _iso(NOW - timedelta(days=60)), "title": "관문", "status": "보냄", "gate_ok": False})
    rows.append({"id": "future", "when": _iso(NOW + timedelta(days=1)), "title": "예약", "status": "보냄"})
    rows.append({"id": "wait", "when": _iso(NOW - timedelta(days=90)), "title": "대기", "status": "대기"})
    got = [x["id"] for x in uploadplan.clean(rows, TZ, now=NOW.timestamp())]
    assert len(got) == 10
    assert {"fail", "gate", "future", "wait"} <= set(got)
    # 지난 끝난 것 8개 중 가장 옛것 2개(old6·old7)만 빠짐
    assert "old6" not in got and "old7" not in got
    assert all(f"old{i}" in got for i in range(6))
    assert got == ["fail", "gate"] + [f"old{i}" for i in range(6)] + ["future", "wait"]


def test_dedupe_first_wins_over_full_list(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(uploadplan, "ITEMS_MAX", 200)
    rows = [{"id": f"r{i}", "when": _iso(NOW + timedelta(minutes=i)), "title": f"첫 {i}", "status": "대기"} for i in range(240)]
    rows += [{"id": "r5", "title": "겹침", "status": "완료"}, {"id": "r239", "title": "겹침2"}]
    got = uploadplan.clean(rows, TZ, now=NOW.timestamp())
    by = {x["id"]: x for x in got}
    assert len(got) == 200 and len(by) == 200
    assert "r239" in by and by["r239"]["title"] == "첫 239"  # 끝쪽(새 것)이 남고, 먼저 온 것이 이김
    assert "r0" not in by  # 다 열린 것이면 when 이 이른 것부터 빠짐


def test_under_cap_unchanged_and_limits():  # type: ignore[no-untyped-def]
    rows = [{"id": f"a{i}", "title": str(i), "status": "완료", "when": _iso(NOW - timedelta(days=40))} for i in range(243)]
    got = uploadplan.clean(rows, TZ, now=NOW.timestamp())
    assert [x["id"] for x in got] == [f"a{i}" for i in range(243)]  # 243개는 상한 안 — 다 남음
    assert uploadplan.ITEMS_MAX >= 400 and uploadplan.MAX_BYTES >= 2 * 1024 * 1024
    assert uploadplan.SEEN_MAX >= uploadplan.ITEMS_MAX
