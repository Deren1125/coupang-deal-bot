from __future__ import annotations

import os
from pathlib import Path

import pytest

from dealbot.config import Settings, load_settings
from dealbot.enrich import PageEnricher
from dealbot.infopost import InfoPostBuilder
from dealbot.pricing.evaluator import DealEvaluator
from dealbot.storage.db import Database

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in (
        "COUPANG_ACCESS_KEY",
        "COUPANG_SECRET_KEY",
        "COUPANG_SUB_ID",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHANNEL_ID",
        "TELEGRAM_ADMIN_CHAT_ID",
        "NAVER_CLIENT_ID",  # 네이버 쇼핑 검색 API (테스트에서 실제로 부르지 않게)
        "NAVER_CLIENT_SECRET",
        "DEALBOT_CONFIG",
        "DEALBOT_DATA_DIR",
        "DEALBOT_DRY_RUN",
        "LOG_LEVEL",
        "DEALBOT_MODEL_COMMENTARY",  # 모델 이름은 서버 .env 에서만 (테스트는 필요할 때 직접 넣음)
        "DEALBOT_MODEL_SUMMARIZER",
        "DASHBOARD_USER",  # 대시보드 기본 인증 (테스트는 필요할 때 직접 넣음)
        "DASHBOARD_PASSWORD",
        "FARM_HUB_URL",  # 파밍 대시보드 넘기기 (테스트는 가짜 허브만)
        "FARM_HUB_TOKEN",
    ):
        monkeypatch.delenv(k, raising=False)


@pytest.fixture(autouse=True)
def _api_credit_isolated(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """API 크레딧 장부는 시험마다 빈 임시 폴더 · 키·예산 값은 지움 (주인 11/21 — 진짜 장부·키를 건드리지 않게)."""
    monkeypatch.setenv("API_CREDIT_DIR", str(tmp_path_factory.mktemp("api_credit")))
    for k in ("CLAUDE_API_CREDIT_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "API_CREDIT_MONTHLY_USD",
              "API_CREDIT_DAILY_USD", "DEALBOT_API_TASKS"):
        monkeypatch.delenv(k, raising=False)
    from dealbot import api_credit

    api_credit._warned_mem.clear()


@pytest.fixture(autouse=True)
def _no_page_fetch(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """테스트는 인터넷을 타지 않는다: 상품 페이지·게시글 읽기는 기본적으로 '못 읽음'.
    필요한 테스트는 직접 가짜를 끼우거나, 가짜 HTTP 를 쓰는 테스트는 @pytest.mark.real_fetch 로 이 차단을 끈다."""
    if request.node.get_closest_marker("real_fetch"):
        return

    async def nothing(self: object, url: str, *args: object, **kwargs: object) -> None:
        return None

    monkeypatch.setattr(PageEnricher, "fetch", nothing)
    monkeypatch.setattr(InfoPostBuilder, "fetch", nothing)
    # 발행 전 사진 확인(deal_photo)은 연습 모드에서도 돌므로 사진 받기도 막는다
    from dealbot.app import DealBot

    monkeypatch.setattr(DealBot, "_fetch_image", nothing)


@pytest.fixture(autouse=True)
def _no_real_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    """테스트는 진짜 크롬을 띄우지 않는다: 스토어 사진 브라우저는 기본으로 '못 엶'. 필요한 테스트는 인스턴스에 가짜를 끼운다."""
    from dealbot.store_browser import StoreBrowser

    async def closed(self: object, url: str) -> tuple[int, str, str]:
        return 0, "", ""

    monkeypatch.setattr(StoreBrowser, "_open_page", closed)


@pytest.fixture(autouse=True)
def _no_claude_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    """테스트에서는 한줄평용 claude CLI 를 부르지 않는다."""
    import dealbot.commentary as commentary

    monkeypatch.setattr(commentary, "find_claude", lambda: None)


@pytest.fixture(autouse=True)
def _no_food_rule(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """테스트 상품 이름이 핫도그·소스·삼겹살처럼 식품이 많아, 식품 기준(평소 가격 대비 50%)은 기본으로 끈다.
    식품 기준을 보는 테스트는 @pytest.mark.food_rule 로 켠다."""
    if request.node.get_closest_marker("food_rule"):
        return
    monkeypatch.setattr(DealEvaluator, "is_food", lambda self, product: False)


@pytest.fixture(autouse=True)
def _no_reel_pick_gate(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """딜 릴스 새 기준 후보 표·주인 OK 문(주인 12/25)은 옛 릴스 흐름 테스트(후보를 바로 받기·올리기)에서는 끈다.
    문을 보는 테스트는 @pytest.mark.pick_gate 로 켠다 (tests/test_deal_reel_pick_1228.py)."""
    if request.node.get_closest_marker("pick_gate"):
        return
    from dealbot.dashboard import reel_pick

    monkeypatch.setattr(reel_pick, "GATE_ENABLED", False)


@pytest.fixture(autouse=True)
def _no_reel_auto(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """딜 릴스 완전 자동(주인 12/29 — 설정 기본 켬)은 옛 흐름 테스트(미리보기 → 주인 발행)에서는 끈다.
    자동을 보는 테스트는 @pytest.mark.reel_auto 로 켠다 (tests/test_deal_reel_auto_1229.py)."""
    if request.node.get_closest_marker("reel_auto"):
        return
    from dealbot.dashboard import reel_auto

    monkeypatch.setattr(reel_auto, "FORCE_OFF", True)


@pytest.fixture(autouse=True)
def _reel_pub_unpaused(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """쇼핑 릴스 자동 발행 멈춤(주인 12/30 — 코드 상수 REEL_AUTO_PUBLISH_PAUSED)은 자동 발행 흐름을 보는 옛 테스트에서는 푼다.
    멈춤 자체를 보는 테스트는 @pytest.mark.reel_pub_paused 로 (tests/test_deal_reel_pause_1230.py)."""
    if request.node.get_closest_marker("reel_pub_paused"):
        return
    from dealbot.dashboard import reel_auto

    monkeypatch.setattr(reel_auto, "REEL_AUTO_PUBLISH_PAUSED", False)


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("DEALBOT_DATA_DIR", str(tmp_path / "data"))
    s = load_settings(ROOT / "config.yaml", load_env=False)
    s.publish.templates_dir = ROOT / "templates"
    s.publish.dry_run = True
    s.autolink.toss.no_link_until = None  # 서버 설정의 토스 점검 기간(주인 10/30 — 11/4 까지 링크 없이)은 흐름 테스트에 넣지 않음 (test_toss_autolink 이 따로 봄)
    # 파이프라인 테스트는 '흐름'을 본다 → 판정 기준은 예전의 느슨한 값으로 (엄격한 기준은 test_strict_deal_rules.py 에서)
    d = s.deal
    d.min_price, d.community_min_recommend, d.min_history_samples, d.min_history_days = 1000, 5, 3, 0
    d.near_low_pct, d.recommend_needs_support, d.discount_alone, d.community_strong_recommend = None, False, True, 0
    d.exclude_keywords = []
    for rule in d.per_source.values():
        rule.discount_alone, rule.min_discount_rate = None, None
    d.market.min_token_match, d.market.require_first_token = 0.6, False
    # 운영 설정에서는 꺼 둔 복붙 문구·블로그 정리본도 흐름 테스트에서는 켠다
    s.copy_cfg.enabled = True
    s.blog_digest.enabled = True
    # 주인 알림 길 (주인 10/18): 예전 흐름 테스트는 legacy(카톡 받은편지함 + 텔레그램) 그대로 본다.
    # push(대시보드 앱 웹 푸시 · 관리자 챗 조용히)는 test_notify_*.py · test_dash_*.py 가 직접 켜서 본다
    s.notify.router = "legacy"
    # 주인 11/16 '자동 링크만 올려' (운영 기본 owner_link_requests: false): 예전 링크 요청 흐름 테스트는 켠 채로 본다.
    # 끈 흐름(묻지 않고 건너뜀·남은 요청 정리)은 test_autolink_only.py 가 직접 끄고 본다
    s.publish.owner_link_requests = True
    return s


@pytest.fixture
def db(tmp_path: Path) -> Database:
    d = Database(tmp_path / "test.db")
    yield d
    d.close()


@pytest.fixture
def fixtures_dir() -> Path:
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def repo_root() -> Path:
    return ROOT


def env_true(name: str) -> bool:
    return os.getenv(name, "").lower() in {"1", "true"}


@pytest.fixture
def ig_post_now():  # type: ignore[no-untyped-def]
    """인스타 대기열(주인 결정 10/15)의 다음 딜을 지금 올린다 — 테스트가 도는 시각과 상관없이 (시간대 07~23시·그날 캐러셀·릴스
    시각표는 비움). 텔레그램 발행 뒤 인스타는 바로가 아니라 대기열 → 시간표(instagram_tick)로 올라간다."""

    async def run(bot, *, gap: bool = False):  # type: ignore[no-untyped-def]
        from zoneinfo import ZoneInfo

        from dealbot.utils.timeutil import utcnow

        bot.settings.instagram.hours = "00:00-24:00"
        if not gap:
            bot.settings.instagram.min_gap_minutes = 0
            bot.settings.instagram.min_gap_max_minutes = 0  # 주인 10/18: 간격은 min~max 무작위
        day = utcnow().astimezone(ZoneInfo(bot.settings.app.timezone)).date().isoformat()
        bot.db.kv_set(f"ig_plan:{day}", "{}")
        return await bot.ig.tick()

    return run


@pytest.fixture(autouse=True)
def _google_paid_on_for_old_tests(monkeypatch, request):
    """주인 12/18 구글 유료 API 중지(api_credit.GOOGLE_PAID_OFF=True) — 예전 시험은 Gemini 길을 그대로 시험 (test_google_paid_off_1218 만 실제 값)."""
    if "google_paid_off" in request.node.nodeid:
        return
    from dealbot import api_credit
    monkeypatch.setattr(api_credit, "GOOGLE_PAID_OFF", False)


KKUMI_API_TESTS = {"test_dash_kkumi_v20", "test_dash_autopub_real", "test_dash_jsmangle", "test_dash_autopub_1227", "test_dash_dayall", "test_bookmarklet_devices_1230"}


@pytest.fixture(autouse=True)
def _kkumi_old_path_for_old_tests(monkeypatch, request):
    """꾸미기·하루치 한 번에의 옛 시험들은 에디터 속 길이 꺼진 판(예전 길 — 두 번 누름·붙여넣기)을 본다. 12/24~12/26 에 에디터 속 길이 기본 켜짐이라
    여기서 끔 (환경 변수 KKUMI_API=0 — 12/26~12/27 잠깐 기본 꺼짐 · 12/27 주인 결정으로 다시 기본 켜짐 — 서버 환경 변수와 상관없게 그대로). 켠 판을 보는 시험 묶음(KKUMI_API_TESTS)은 스스로 켬(kv "1"·api=True)."""
    if request.module.__name__.rsplit(".", 1)[-1] not in KKUMI_API_TESTS:
        monkeypatch.setenv("KKUMI_API", "0")
