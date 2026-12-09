"""멀티 AI 협업 대시보드 (/dashboard/multi/ · 주인 11/29) 테스트.

- 로그인 보호(302/401), CSRF·같은 사이트 보호(403), CSP script-src 'self'·인라인 스크립트 없음
- 정적 파일(multi.js · multi.css): 바깥 주소·eval·innerHTML 없음, 한국어 문구, 크기 예산 안
- 임시 git 저장소 ops-board 가지의 ag_hub/{proposals,locks}.json + board.md 읽기 · 주인 승인/보류 저장
  및 작업 폴더(working tree)를 건드리지 않고 ops-board 에 owner_notes.json 만 올리기 확인
"""

from __future__ import annotations

import gzip
import json
import re
import subprocess
from pathlib import Path

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import multi, shell, webapp

STATIC = webapp.STATIC_DIR
MULTI_JS_MAX = 30 * 1024
MULTI_JS_GZIP_MAX = 10 * 1024
MULTI_CSS_MAX = 14 * 1024


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
    return res.stdout.strip()


def _init_ops_board_repo(root: Path) -> Path:
    repo = root / "Blog-Auto"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@local")
    (repo / "README.md").write_text("main working tree\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init main")

    # ops-board 고아 가지 생성 + ag_hub 파일 + board.md
    _git(repo, "checkout", "--orphan", "ops-board")
    _git(repo, "rm", "-rf", ".")
    (repo / "ag_hub").mkdir()
    (repo / "ag_hub" / "proposals.json").write_text(
        json.dumps({
            "schema_version": 1,
            "updated_at": "2026-11-29T14:42:00+09:00",
            "proposals": [
                {
                    "id": "P-01",
                    "repo": "Blog-Auto",
                    "title": "3블로그 홈판 개선",
                    "from": "AG 개발",
                    "to": ["메인 6"],
                    "status": "agreed",
                    "owner_gate": "needed",
                    "major": True,
                    "summary": "데런픽 편중 해소 + 트로트 1인 사진 + G2 차단",
                    "positions": [
                        {"who": "AG 개발", "stance": "제안", "pros": ["확정 버그 4건 즉시 해결"], "cons": ["직접 크롤링 금지 주의"]},
                        {"who": "메인 6", "stance": "조건부 동의", "pros": ["P0 찬성"], "cons": ["m.blog.naver.com 직접 열기 금지"]},
                    ],
                    "agreement": "검색 API·주인 단축어만 사용 · 잠금 문서 유지",
                    "messages": [
                        {"who": "AG 개발", "at": "2026-11-29T13:45:00+09:00", "text": "2차 홈판 개선안 검토 부탁드려요"},
                        {"who": "메인 6", "at": "2026-11-29T14:35:00+09:00", "text": "조건 지켜 주시면 찬성합니다"},
                    ],
                },
                {
                    "id": "P-03",
                    "repo": "Shorts-Auto",
                    "title": "ElevenLabs 누수 제거",
                    "from": "AG 개발",
                    "to": ["쇼츠 총괄 6"],
                    "status": "agreed",
                    "owner_gate": "approved",
                    "major": True,
                    "summary": "faster-whisper 로컬 전환",
                    "agreement": "faster-whisper int8 small 이하 · 브랜치 작업 후 총괄 배포",
                    "messages": [],
                },
            ],
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    (repo / "ag_hub" / "locks.json").write_text(
        json.dumps({
            "schema_version": 1,
            "active_locks": [
                {"owner": "쇼츠 총괄 6", "repo": "Shorts-Auto", "files": ["shorts_auto/senior/**"], "note": "보호 영역"},
            ],
            "ag_active_locks": [
                {"owner": "AG 개발", "proposal": "P-00", "repo": "coupang-deal-bot", "files": ["dashboard/multi.py"], "note": "신규 탭"},
            ],
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    (repo / "board.md").write_text(
        "## 역할표\n"
        "| 이름 | 세션 | 맡는 것 | 연락 |\n"
        "|---|---|---|---|\n"
        "| AG 개발 | Antigravity | 주력 코딩 | 보드 |\n"
        "| 메인 7 | Claude | 총괄·판단 | 보드 |\n\n"
        "## 진행 중인 일\n"
        "- 11/29 14:3x [AG 개발→메인 6] 공용 협의함 올렸습니다.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "ag_hub/proposals.json", "ag_hub/locks.json", "board.md")
    _git(repo, "commit", "-m", "seed ops-board")
    # main 가지로 되돌려 두고 작업 폴더에 수정 안 한 흔적 남김
    _git(repo, "checkout", "main")
    (repo / "var" / "metrics").mkdir(parents=True)
    (repo / "var" / "metrics" / "blogauto.json").write_text("{}", encoding="utf-8")
    return repo


@pytest.fixture
def multi_bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    repo = _init_ops_board_repo(tmp_path)
    settings.dashboard.blogauto_metrics_path = str(repo / "var" / "metrics" / "blogauto.json")
    b = DealBot(push_settings(settings))
    yield b, repo
    b.db.close()


async def test_multi_requires_login(multi_bot) -> None:
    bot, _repo = multi_bot
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.9"}
    res = await bot.web.dispatch("GET", "/dashboard/multi/", anon)
    assert res[0] == 302 and res[1].startswith("/dashboard/login")
    res = await bot.web.dispatch("GET", "/dashboard/api/multi/state", anon)
    assert res[0] == 401
    res = await bot.web.dispatch("POST", "/dashboard/api/multi/decide", anon, b'{"id":"P-01","decision":"approved"}')
    assert res[0] == 401


async def test_multi_page_headers_csp_and_shell_link(multi_bot) -> None:
    bot, _repo = multi_bot
    h = session_headers(bot)
    # 기본 대시보드 머리에 Studio 진입 링크 존재
    res_home = await bot.web.dispatch("GET", "/dashboard/", h)
    assert res_home[0] == 200 and f'href="{shell.MULTI_URL}"' in res_home[1] and "Studio" in res_home[1]
    # /dashboard/multi · /dashboard/studio -> 301 /dashboard/multi/
    redir = await bot.web.dispatch("GET", "/dashboard/multi", h)
    assert redir[0] == 301 and redir[1] == multi.PAGE
    redir2 = await bot.web.dispatch("GET", "/dashboard/studio/", h)
    assert redir2[0] == 301 and redir2[1] == multi.PAGE
    # 본 화면 CSP·인라인 스크립트 금지·boot JSON 확인
    res = await bot.web.dispatch("GET", multi.PAGE, h)
    assert res[0] == 200 and res[1].startswith("<!doctype html>") and "Deren Studio" in res[1]
    csp = res[3]["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "'unsafe-inline'" not in csp.split("script-src", 1)[1].split(";", 1)[0]
    scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", res[1], re.S)
    assert len(scripts) == 3  # theme.js · multi.js · m-boot
    outside = re.sub(r'<script type="application/json" id="m-boot">.*?</script>', "", res[1], flags=re.S)
    assert not re.search(r"\son[a-z]+=", outside)
    m = re.search(r'<script type="application/json" id="m-boot">(.*?)</script>', res[1], re.S)
    assert m and json.loads(m.group(1))["csrf"] == bot.dashboard.api.csrf_token(h)


async def test_multi_reads_ops_board_and_saves_decision_without_touching_worktree(multi_bot) -> None:
    bot, repo = multi_bot
    h = session_headers(bot)
    status, data, _ = await get_json(bot, "/dashboard/api/multi/state", h)
    assert status == 200 and data["source"] == "ops-board" and data["ref_sha"]
    assert isinstance(data.get("system"), dict) and "at" in data["system"]
    # 내 결정 필요(P-01)가 합의 끝(P-03)보다 먼저 정렬됨
    assert [p["id"] for p in data["proposals"]] == ["P-01", "P-03"]
    assert data["proposals"][0]["positions"][0]["who"] == "AG 개발"
    assert data["proposals"][0]["agreement"] == "검색 API·주인 단축어만 사용 · 잠금 문서 유지"
    assert len(data["proposals"][0]["messages"]) == 2
    assert data["counts"]["need_owner"] == 1 and data["counts"]["agreed"] == 1
    assert len(data["locks"]["claude"]) == 1 and len(data["locks"]["ag"]) == 1
    assert any(s["name"] == "AG 개발" for s in data["sessions"])
    assert any("AG 개발→메인 6" in t for t in data["recent_talks"])

    # CSRF 없이 POST -> 403
    bad_h = session_headers(bot, csrf=False)
    st_bad, err_body, _ = await post_json(bot, "/dashboard/api/multi/decide", {"id": "P-01", "decision": "approved"}, bad_h)
    assert st_bad == 403 and err_body["code"] == "csrf"

    # 잘못된 id -> 400
    st_id, _, _ = await post_json(bot, "/dashboard/api/multi/decide", {"id": "../bad", "decision": "approved"}, h)
    assert st_id == 400

    # 정상 승인 + 메모 저장
    st_ok, res_ok, _ = await post_json(
        bot, "/dashboard/api/multi/decide",
        {"id": "P-01", "decision": "approved", "note": "조건대로 진행해줘"},
        h,
    )
    assert st_ok == 200 and res_ok["status"] == "ok" and res_ok["synced"] is True

    # Blog-Auto main 작업 폴더(working tree)는 전혀 건드리지 않음!
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert (repo / "README.md").read_text(encoding="utf-8") == "main working tree\n"
    assert not (repo / "ag_hub").exists()
    # ops-board 가지에는 ag_hub/owner_notes.json 이 cleanly 커밋됨
    saved = json.loads(_git(repo, "show", "ops-board:ag_hub/owner_notes.json"))
    assert saved["decisions"]["P-01"]["decision"] == "approved"
    assert saved["decisions"]["P-01"]["note"] == "조건대로 진행해줘"

    # 다시 읽으면 P-01 이 승인 상태 + 메모 반영
    st2, data2, _ = await get_json(bot, "/dashboard/api/multi/state", h)
    assert st2 == 200
    p1 = next(p for p in data2["proposals"] if p["id"] == "P-01")
    assert p1["owner_gate"] == "approved" and p1["owner_note"] == "조건대로 진행해줘"


def test_system_metrics_and_radar_scorecard_helpers(tmp_path: Path) -> None:
    sys_m = multi.system_metrics(
        mem_info={"MemTotal": 4000, "MemAvailable": 1000, "SwapTotal": 1000, "SwapFree": 800},
        disk_path=str(tmp_path),
    )
    assert sys_m["ram"]["avail_mb"] == 1000 and sys_m["ram"]["free_pct"] == 25.0 and sys_m["ram"]["level"] == "ok"
    assert sys_m["ram"]["swap_used_mb"] == 200
    assert sys_m["disk"] is not None and sys_m["disk"]["total_gb"] > 0
    assert sys_m["cpu"] is not None and sys_m["cpu"]["cores"] >= 1

    sc = multi._clean_radar_scorecard({
        "generated_at_utc": "2026-11-29T07:00:00Z",
        "label": "검증 전/참고용",
        "items": [
            {"id": "korea", "name_ko": "코리아 레이더", "category": "레이더", "verdict": "prune",
             "verdict_ko": "정리 추천", "basis_ko": "김치 프리미엄 급변", "reason_ko": "손실률 81%", "metrics": {"key_stat": "평균 -3.46%"}},
            {"id": "f7", "name_ko": "신코인 초기 점화", "category": "디텍터", "verdict": "keep",
             "verdict_ko": "유지 추천", "basis_ko": "신코인+추격 차단", "reason_ko": "MDD -59%", "metrics": {"key_stat": "평균 +4.81%"}},
        ],
    })
    assert sc is not None and sc["summary"] == {"keep": 1, "watch": 0, "prune": 1, "total": 2, "redesigned": 0}


async def test_multi_graceful_fallback_when_repo_missing(settings: Settings, tmp_path: Path) -> None:
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "missing" / "blogauto.json")
    bot = DealBot(push_settings(settings))
    try:
        h = session_headers(bot)
        status, data, _ = await get_json(bot, "/dashboard/api/multi/state", h)
        assert status == 200 and data["source"] == "unavailable" and data["proposals"] == []
        assert "찾지 못했어요" in data["note"]
        assert isinstance(data.get("system"), dict)
    finally:
        bot.db.close()


async def test_multi_static_assets_safe_and_in_budget(multi_bot) -> None:
    bot, _repo = multi_bot
    for name, ctype in (("multi.js", "text/javascript"), ("multi.css", "text/css")):
        res = await bot.web.dispatch("GET", f"/dashboard/static/{name}", {})
        assert res[0] == 200 and res[2].startswith(ctype) and res[3]["X-Content-Type-Options"] == "nosniff"
    js_bytes = (STATIC / "multi.js").read_bytes()
    css_bytes = (STATIC / "multi.css").read_bytes()
    assert len(js_bytes) <= MULTI_JS_MAX and len(gzip.compress(js_bytes, 9)) <= MULTI_JS_GZIP_MAX
    assert len(css_bytes) <= MULTI_CSS_MAX
    js = js_bytes.decode("utf-8")
    css = css_bytes.decode("utf-8")
    for text in (js, css):
        assert "http://" not in text and "https://" not in text
        assert "eval(" not in text and "new Function" not in text and "document.write" not in text
    assert "innerHTML" not in js
    proc = subprocess.run(["node", "--check", str(STATIC / "multi.js")], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    for word in ("큰 결정안", "세션 · 잠금", "최종 합의점", "승인", "보류", "Antigravity", "실시간 서버 현황", "레이더 성적표"):
        assert word in js


def _commit_ops_board_file(repo: Path, rel: str, text: str, msg: str) -> None:
    """ops-board 브랜치에만 파일 하나를 덧붙여 커밋 (main 작업 폴더 불변)."""
    _git(repo, "checkout", "ops-board")
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    _git(repo, "add", rel)
    _git(repo, "commit", "-m", msg)
    _git(repo, "checkout", "main")


async def test_ops_board_watch_extract_quiet_and_push_flow(multi_bot, monkeypatch) -> None:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    bot, repo = multi_bot
    kst = ZoneInfo("Asia/Seoul")
    day_ts = datetime(2026, 11, 30, 14, 0, tzinfo=kst).timestamp()
    night_ts = datetime(2026, 12, 1, 2, 0, tzinfo=kst).timestamp()
    morning_ts = datetime(2026, 12, 1, 8, 0, tzinfo=kst).timestamp()

    assert multi.is_quiet_kst(day_ts) is False
    assert multi.is_quiet_kst(night_ts) is True
    assert multi.is_quiet_kst(morning_ts) is False

    pushes: list[tuple[str, str, str, str]] = []

    class FakeRouter:
        def devices(self) -> list[dict[str, str]]:
            return [{"id": "ipad-1"}]

        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append((title, body, url, tag))
            return 1

    monkeypatch.setattr(multi, "WATCH_PUSH_KINDS", None)  # 12/10 기본은 owner 만 — 이 시험은 예전 전체 푸시 동작을 봄
    bot.router = FakeRouter()
    mh = bot.dashboard.api.multi

    # 1) 첫 실행은 기준선(init)만 기록 → 부팅 스팸 0건
    assert await mh.watch_tick(bot, now=day_ts) == "init"
    assert pushes == []

    # 2) 5분 미만 재호출 → 스킵
    assert await mh.watch_tick(bot, now=day_ts + 60) is None

    # 3) Antigravity 본인이 남긴 줄 → 무시(0건 푸시)
    cur_board = _git(repo, "show", "ops-board:board.md")
    ag_board = cur_board.replace(
        "## 진행 중인 일\n",
        "## 진행 중인 일\n- 11/30 14:05 [Antigravity→메인 7] 테스트 보고 — Antigravity\n",
    )
    _commit_ops_board_file(repo, "board.md", ag_board, "ag self line")
    assert await mh.watch_tick(bot, now=day_ts + 360) == "idle"
    assert pushes == []

    # 4) 클로드(메인 7)가 Antigravity에게 새 답장 → 웹 푸시 1통 발송!
    claude_board = ag_board.replace(
        "## 진행 중인 일\n",
        "## 진행 중인 일\n- 11/30 14:12 [메인 7→Antigravity] P-01 확인 완료, 다음 작업 논의해요\n",
    )
    _commit_ops_board_file(repo, "board.md", claude_board, "claude reply")
    assert await mh.watch_tick(bot, now=day_ts + 720) == "pushed:1"
    assert len(pushes) == 1
    title, body, url, tag = pushes[0]
    assert "클로드 새 글" in title and "메인 7" in body and url == multi.PAGE and tag == multi.WATCH_PUSH_TAG

    # 5) 같은 커밋 재확인 → 중복 푸시 0건
    assert await mh.watch_tick(bot, now=day_ts + 1080) == "idle"
    assert len(pushes) == 1

    # 6) 밤 무음 시간대(02:00 KST) 클로드 새 글 → quiet 보관, 아침 08:00 KST에 1통 전달!
    night_board = claude_board.replace(
        "## 진행 중인 일\n",
        "## 진행 중인 일\n- 12/01 01:55 [쇼츠 총괄→Antigravity] P-03 검토 완료, 배포 진행합니다\n",
    )
    _commit_ops_board_file(repo, "board.md", night_board, "night claude reply")
    assert await mh.watch_tick(bot, now=night_ts) == "quiet"
    assert len(pushes) == 1
    assert await mh.watch_tick(bot, now=morning_ts) == "pushed:1"
    assert len(pushes) == 2 and "쇼츠 총괄" in pushes[1][1]



async def test_ops_board_watch_default_pushes_only_owner_decisions(multi_bot) -> None:
    """주인 12/10 '클로드 새 글 같은 알림은 안 오게' — 기본(WATCH_PUSH_KINDS=('owner',))은 클로드 새 글·넘김을 폰에 안 보냄."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    assert multi.WATCH_PUSH_KINDS == ("owner",)
    bot, repo = multi_bot
    day_ts = datetime(2026, 11, 30, 14, 0, tzinfo=ZoneInfo("Asia/Seoul")).timestamp()
    pushes: list[tuple[str, str]] = []

    class FakeRouter:
        def devices(self) -> list[dict[str, str]]:
            return [{"id": "ipad-1"}]

        async def push_event(self, title: str, body: str, *, url: str, tag: str) -> int:
            pushes.append((title, body))
            return 1

    bot.router = FakeRouter()
    mh = bot.dashboard.api.multi
    assert await mh.watch_tick(bot, now=day_ts) == "init"
    cur = _git(repo, "show", "ops-board:board.md")
    new = cur.replace("## 진행 중인 일\n", "## 진행 중인 일\n- 12/10 [메인 6→Antigravity] 새 답장\n- [넘김] 인스타 오류 — 메인 6\n")
    _commit_ops_board_file(repo, "board.md", new, "claude lines")
    assert await mh.watch_tick(bot, now=day_ts + 360) == "idle"
    assert pushes == []
    sigs = multi.extract_watch_signals(new, {})
    assert {s["kind"] for s in sigs} >= {"board", "handoff"}
