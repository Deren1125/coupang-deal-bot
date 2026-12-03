"""단축어 · 작업 다이어트 · 발행 글 사후검수 스냅샷 · PC 크롬 확장 시험 (P-02)."""

from __future__ import annotations

import json
import re
import subprocess
import urllib.parse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from dash_helpers import get_json, post_json, push_settings, session_headers
from dealbot.app import DealBot
from dealbot.config import Settings
from dealbot.dashboard import autopub, login, seoi, shell, shortcut, statscap, webapp
from dealbot.storage.db import Database

KST = ZoneInfo("Asia/Seoul")
STATIC_DIR = webapp.STATIC_DIR
REPO_ROOT = Path(__file__).resolve().parents[1]
EXT_DIR = REPO_ROOT / "tools" / "chrome-ext"


@pytest.fixture
def sc_bot(settings: Settings, tmp_path: Path):  # type: ignore[no-untyped-def]
    settings.dashboard.public_url = "https://dash.example.test"
    settings.dashboard.blogauto_metrics_path = str(tmp_path / "metrics.json")
    b = DealBot(push_settings(settings))
    yield b, tmp_path
    b.db.close()


def test_diet_cadence_and_force_today(tmp_path: Path) -> None:
    db = Database(tmp_path / "t.db")
    sun = datetime(2026, 11, 29, 10, 0, tzinfo=KST).timestamp()
    tue = datetime(2026, 12, 1, 10, 0, tzinfo=KST).timestamp()

    st0 = shortcut.diet_status(db, now=sun, tz=KST)
    assert st0["mode"] == "daily" and st0["run_today"] is True

    st1 = shortcut.save_diet(db, mode="twice_tf", now=sun, tz=KST)
    assert st1["mode"] == "twice_tf"
    assert st1["scheduled_today"] is False
    assert st1["run_today"] is False
    assert st1["next_day"] == "화요일"

    st2 = shortcut.save_diet(db, force_today=True, now=sun, tz=KST)
    assert st2["force_today"] is True
    assert st2["run_today"] is True

    st3 = shortcut.diet_status(db, now=tue, tz=KST)
    assert st3["scheduled_today"] is True
    assert st3["run_today"] is True
    assert st3["force_today"] is False
    db.close()


def test_build_shortcut_script_is_valid_js_without_eval(tmp_path: Path) -> None:
    db = Database(tmp_path / "t.db")
    bundle = shortcut.build_shortcut_script(
        "https://dash.example.test",
        autopub_key=autopub.key(db),
        seoi_key=seoi.key(db),
        stat_key=statscap.key(db),
        post_audit_key=shortcut.audit_key(db),
    )
    js = bundle["script"]
    assert bundle["version"] == shortcut.VERSION == 5
    assert len(bundle["sha256"]) == 12
    assert "eval(" not in js and "new Function" not in js
    assert "innerHTML" not in Path(shortcut.__file__).read_text(encoding="utf-8")
    assert "completion(" in js
    assert "await runAutopub()" not in js and "await runOne()" not in js
    assert "Redirect=Write" in js and "hasEditorDom" in js and "isMobileWrite" in js
    assert "uiDoc" in js and "FRAMESET" in js and "clearToast" in js
    assert "scanWall()" in js and "WALL_MS" in js
    assert "/dashboard/api/post_audit_snapshot" in js
    assert "/dashboard/api/shortcut/diet_check" in js

    script_file = tmp_path / "shortcut_bundle.js"
    script_file.write_text(js, encoding="utf-8")
    proc = subprocess.run(["node", "--check", str(script_file)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    db.close()


def test_build_galaxy_userscript_is_valid_and_safe(tmp_path: Path) -> None:
    db = Database(tmp_path / "t.db")
    us = shortcut.build_userscript(
        "https://dash.example.test",
        seoi_key=seoi.key(db),
        stat_key=statscap.key(db),
        post_audit_key=shortcut.audit_key(db),
    )
    js = us["script"]
    assert us["version"] == shortcut.VERSION
    assert us["download_url"] == shortcut.USERSCRIPT_PATH
    assert len(us["sha256"]) == 12
    assert "// ==UserScript==" in js and "// ==/UserScript==" in js
    assert "@updateURL" not in js and "@downloadURL" not in js
    assert "*://*/*" not in js
    assert "eval(" not in js and "new Function" not in js and "innerHTML" not in js
    assert "runAutopub" not in js  # 글쓰기·발행은 아이패드 사파리 전용
    assert "GM_getValue" in js and "GM_setValue" in js and "GM_deleteValue" in js
    assert "scanWall()" in js and "CHAIN_TTL_MS" in js and "sb_gx_warmup_on" in js

    us_file = tmp_path / "galaxy.user.js"
    us_file.write_text(js, encoding="utf-8")
    proc = subprocess.run(["node", "--check", str(us_file)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    db.close()


def test_grade_and_record_snapshot_with_mirror(tmp_path: Path) -> None:
    db = Database(tmp_path / "t.db")
    mirror = tmp_path / "var" / "post_audit_snapshots.json"
    mirror.parent.mkdir(parents=True)

    ok_snap = shortcut.record_snapshot(
        db,
        {
            "blog": "issue",
            "log_no": "224099988877",
            "title": "아이유 신곡 쇼케이스",
            "img_count": "12",
            "broken_imgs": "0",
            "max_consec_imgs": "2",
            "para_count": "14",
            "max_text_wall_paras": "3",
            "max_text_wall_chars": "260",
            "text_chars": "1400",
            "has_quote": "1",
            "has_link_card": "0",
            "align_center": "1",
        },
        mirror_path=mirror,
    )
    assert ok_snap["grade"] == "ok" and ok_snap["warns"] == []

    bad_snap = shortcut.record_snapshot(
        db,
        {
            "blog": "finance",
            "log_no": "224099988899",
            "title": "임영웅 콘서트",
            "img_count": "6",
            "broken_imgs": "1",
            "max_consec_imgs": "4",
            "para_count": "10",
            "max_text_wall_paras": "6",
            "max_text_wall_chars": "620",
            "text_chars": "1100",
        },
        mirror_path=mirror,
    )
    assert bad_snap["grade"] == "warn"
    assert any("깨진 사진" in w for w in bad_snap["warns"])
    assert any("G2" in w for w in bad_snap["warns"])
    assert any("글벽" in w for w in bad_snap["warns"])

    mirrored = json.loads(mirror.read_text(encoding="utf-8"))
    assert len(mirrored["snapshots"]) == 2
    assert mirrored["snapshots"][0]["log_no"] == "224099988899"
    db.close()


async def test_shortcut_page_auth_csrf_and_public_hmac_routes(sc_bot) -> None:
    bot, tmp_path = sc_bot
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.9"}

    # 1) Unauthenticated redirects to login (including galaxy.user.js!); API returns 401
    res_anon = await bot.web.dispatch("GET", "/dashboard/shortcut/", anon)
    assert res_anon[0] == 302 and res_anon[1].startswith("/dashboard/login")
    assert login.NEXT_RE.fullmatch("/dashboard/shortcut/") is not None
    res_us_anon = await bot.web.dispatch("GET", shortcut.USERSCRIPT_PATH, anon)
    assert res_us_anon[0] == 302 and res_us_anon[1].startswith("/dashboard/login")
    res_api_anon = await bot.web.dispatch("GET", "/dashboard/api/shortcut/state", anon)
    assert res_api_anon[0] == 401

    # 2) Authenticated main header links to shortcut page & /dashboard/shortcut redirects 301
    h = session_headers(bot)
    res_home = await bot.web.dispatch("GET", "/dashboard/", h)
    assert res_home[0] == 200 and f'href="{shell.SHORTCUT_URL}"' in res_home[1] and "단축어" in res_home[1]
    redir = await bot.web.dispatch("GET", "/dashboard/shortcut", h)
    assert redir[0] == 301 and redir[1] == shortcut.PAGE

    # 3) Authenticated shortcut page renders with CSP & zero inline scripts
    res_pg = await bot.web.dispatch("GET", shortcut.PAGE, h)
    assert res_pg[0] == 200 and res_pg[1].startswith("<!doctype html>")
    csp = res_pg[3]["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "'unsafe-inline'" not in csp.split("script-src", 1)[1].split(";", 1)[0]
    scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", res_pg[1], re.S)
    assert len(scripts) == 3  # theme.js · shortcut.js · s-boot

    # 3b) Authenticated galaxy.user.js serves inline Tampermonkey userscript with security headers
    res_us = await bot.web.dispatch("GET", shortcut.USERSCRIPT_PATH, h)
    assert res_us[0] == 200
    assert res_us[2] == shortcut.JST
    assert res_us[1].startswith("// ==UserScript==")
    assert res_us[3]["Cache-Control"] == "no-store"
    assert res_us[3]["X-Content-Type-Options"] == "nosniff"
    assert "noindex" in res_us[3]["X-Robots-Tag"]

    # 4) State API returns csrf + valid bundle + userscript + safety_rules
    st_api, data_api, _ = await get_json(bot, "/dashboard/api/shortcut/state", h)
    assert st_api == 200 and data_api["ok"] is True
    assert data_api["data"]["bundle"]["version"] == shortcut.VERSION
    assert data_api["data"]["userscript"]["download_url"] == shortcut.USERSCRIPT_PATH
    assert len(data_api["data"]["safety_rules"]) >= 4
    csrf = data_api["csrf"]

    # 5) Diet POST enforces CSRF and saves cadence
    st_bad, _, _ = await post_json(bot, "/dashboard/api/shortcut/diet", {"mode": "twice_tf"}, h)
    assert st_bad == 403
    st_ok, data_ok, _ = await post_json(
        bot,
        "/dashboard/api/shortcut/diet",
        {"mode": "twice_tf"},
        {**h, "x-dash-token": csrf, "origin": "https://dash.example.test", "host": "dash.example.test"},
    )
    assert st_ok == 200 and data_ok["diet"]["mode"] == "twice_tf"

    # 6) Public HMAC diet_check rejects bad key & bad origin CORS
    res_bad = await bot.web.dispatch(
        "POST",
        shortcut.DIET_CHECK_PATH,
        {**anon, "origin": "https://evil.example", "content-type": "application/x-www-form-urlencoded"},
        b"k=wrong",
    )
    assert res_bad[0] == 403
    assert "Access-Control-Allow-Origin" not in (res_bad[3] or {})

    akey = shortcut.audit_key(bot.db)
    res_dc = await bot.web.dispatch(
        "POST",
        shortcut.DIET_CHECK_PATH,
        {**anon, "origin": "https://m.blog.naver.com", "content-type": "application/x-www-form-urlencoded"},
        urllib.parse.urlencode({"k": akey}).encode("utf-8"),
    )
    assert res_dc[0] == 200
    assert res_dc[3]["Access-Control-Allow-Origin"] == "https://m.blog.naver.com"
    assert json.loads(res_dc[1])["mode"] == "twice_tf"

    # 7) Public HMAC post_audit_snapshot stores snapshot and mirrors to Blog-Auto dir
    form = urllib.parse.urlencode(
        {
            "k": akey,
            "blog": "issue",
            "log_no": "224012345678",
            "title": "테스트 글",
            "img_count": "10",
            "broken_imgs": "0",
            "max_consec_imgs": "1",
            "para_count": "12",
            "max_text_wall_paras": "2",
            "max_text_wall_chars": "180",
            "text_chars": "1200",
        }
    ).encode("utf-8")
    res_au = await bot.web.dispatch(
        "POST",
        shortcut.AUDIT_PATH,
        {**anon, "origin": "https://blog.naver.com", "content-type": "application/x-www-form-urlencoded"},
        form,
    )
    assert res_au[0] == 200
    assert res_au[3]["Access-Control-Allow-Origin"] == "https://blog.naver.com"
    assert json.loads(res_au[1])["snapshot"]["grade"] == "ok"
    assert (tmp_path / "post_audit_snapshots.json").exists()


def test_shortcut_and_chrome_ext_hygiene_and_syntax() -> None:
    js_ui = (STATIC_DIR / "shortcut.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js_ui and "eval(" not in js_ui and "new Function" not in js_ui
    assert not re.findall(r"https?://", js_ui)
    proc_ui = subprocess.run(["node", "--check", str(STATIC_DIR / "shortcut.js")], capture_output=True, text=True, check=False)
    assert proc_ui.returncode == 0, proc_ui.stderr

    manifest = json.loads((EXT_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 3
    assert manifest["version"] == "1.1.0"
    assert "<all_urls>" not in str(manifest)
    for rel in ("popup.js", "scripts/post_audit.js", "scripts/wall_check.js"):
        p = EXT_DIR / rel
        code = p.read_text(encoding="utf-8")
        assert "innerHTML" not in code and "eval(" not in code and "new Function" not in code
        assert not re.search(r"duck" r"dns|ng" r"rok|trycloud" r"flare|sk-" r"ant-|gh" r"p_", code, re.I)
        proc = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"{rel}: {proc.stderr}"


async def test_autopub_act_accepts_large_calendar_diagnostic(sc_bot) -> None:
    """실제 달력 진단(a=dg, URL 인코딩 후 12KB 안팎)이 413으로 버려지지 않고 저장돼야 함 (v4)."""
    bot, _ = sc_bot
    anon = {":peer": "127.0.0.1", "x-forwarded-for": "203.0.113.9"}
    dg_payload = "@2026-12-02T09:50,true,2026. 12. 01,null,false,INPUT.input_date__x|B" + ("<div class='cal'>1</div>" * 240)
    form = urllib.parse.urlencode({"k": autopub.key(bot.db), "b": "issue", "a": "dg", "n": dg_payload}).encode("utf-8")
    assert 8000 < len(form) < 20000
    res = await bot.web.dispatch(
        "POST",
        "/dashboard/api/autopub_act",
        {**anon, "origin": "https://blog.naver.com", "content-type": "application/x-www-form-urlencoded"},
        form,
    )
    assert res[0] == 200, res
    saved = json.loads(bot.db.kv_get(autopub.KV_DG) or "[]")
    assert isinstance(saved, list) and saved and "INPUT.input_date__x" in str(saved[-1])


