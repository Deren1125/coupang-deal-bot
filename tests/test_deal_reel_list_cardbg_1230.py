"""모음(리스트) 릴스 상품 카드에도 상품 사진 배경 (쇼츠 서버 12/30 부탁 · 주인 12/23 결정 5 — 흐림 18·어둡게 0.55).

단일과 같은 조건: card_photo_background 켜짐 + http(s) + 영상 주소 아님 → items 마다 card_bg_* 4칸.
맨 위(payload)에는 올리지 않는다. 모두 가짜 (쇼츠 서버·쿠팡 실제 요청 0)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dealbot.app import DealBot
from dealbot.dashboard import reel_finder
from test_deal_reel_contract_v2_1229 import _cand, _desk, _done_body, bot  # noqa: F401 — bot 은 fixture

IMGS = ("https://thumbnail.coupangcdn.com/a1.jpg", "https://thumbnail.coupangcdn.com/b2.png", "http://img.example.test/c3.webp")
BG_KEYS = ("card_bg_photo", "card_bg_image_url", "card_bg_blur", "card_bg_dim")


def _cands(imgs: tuple[str, ...]) -> list[dict[str, Any]]:
    return [
        _cand(1, deal_over={"image_url": imgs[0]}),
        _cand(2, "조셉조셉 자석 양념통 선반", 19900, keyword="양념통 선반", deal_over={"image_url": imgs[1]}),
        _cand(3, "락앤락 냉장고 정리 용기 6개입", 24900, keyword="냉장고 정리", deal_over={"image_url": imgs[2]}),
    ]


async def _send(bot: DealBot, imgs: tuple[str, ...]) -> dict[str, Any]:  # noqa: F811
    desk = _desk(bot)
    calls: list[dict[str, Any]] = []

    def fake(_b: str, _t: str, payload: dict[str, Any], _vp: Path | None) -> dict[str, Any]:
        calls.append(payload)
        return {**_done_body(payload), "reel_format": "list", "duration_sec": 27.0,
                "qc": {"ok": True, "probe": {"width": 1080, "height": 1920, "duration_sec": 27.0}}}

    desk.shorts_call_fn = fake
    reel_finder.save_candidates(bot.db, _cands(imgs))
    res = await desk.make_list(reel_finder.load_candidates(bot.db))
    assert res["ok"] is True, res
    assert len(calls) == 1 and calls[0]["reel_format"] == "list" and len(calls[0]["items"]) == 3
    return calls[0]


async def test_pack_items_get_card_bg_when_option_on(bot: DealBot) -> None:  # noqa: F811
    assert bot.settings.deal_reel.card_photo_background is True  # 기본 켬
    p = await _send(bot, IMGS)
    for it, img in zip(p["items"], IMGS, strict=True):
        assert it["image_url"] == img
        assert it["card_bg_photo"] is True and it["card_bg_image_url"] == img
        assert it["card_bg_blur"] == 0 and it["card_bg_dim"] == 0.25           # 주인 12/30 기본 (흐리게 안 함 — 12/23 18·0.55 바꿈)
    assert not any(k in p for k in BG_KEYS)                                      # 맨 위에는 안 올림


async def test_pack_items_follow_blur_dim_options(bot: DealBot) -> None:  # noqa: F811
    object.__setattr__(bot.settings.deal_reel, "card_bg_blur", 24)
    object.__setattr__(bot.settings.deal_reel, "card_bg_dim", 0.4)
    p = await _send(bot, IMGS)
    assert all(it["card_bg_blur"] == 24 and it["card_bg_dim"] == 0.4 for it in p["items"])


async def test_pack_items_no_card_bg_when_option_off(bot: DealBot) -> None:  # noqa: F811
    object.__setattr__(bot.settings.deal_reel, "card_photo_background", False)
    p = await _send(bot, IMGS)
    for it in p["items"]:
        assert not any(k in it for k in BG_KEYS)
    assert not any(k in p for k in BG_KEYS)


@pytest.mark.parametrize("bad", [
    "https://cdn.example.test/clip.mp4", "https://cdn.example.test/clip.MOV?x=1", "https://cdn.example.test/v.webm",
    "ftp://img.example.test/a.jpg", "/static/local.jpg", "",
])
async def test_pack_item_video_or_non_http_image_gets_no_card_bg(bot: DealBot, bad: str) -> None:  # noqa: F811
    p = await _send(bot, (IMGS[0], bad, IMGS[2]))
    a, b, c = p["items"]
    assert a["card_bg_photo"] is True and a["card_bg_image_url"] == IMGS[0]
    assert not any(k in b for k in BG_KEYS)                                      # 그 상품만 빠짐
    assert c["card_bg_photo"] is True and c["card_bg_image_url"] == IMGS[2]


def test_card_bg_helper_matches_single_rules(bot: DealBot) -> None:  # noqa: F811
    desk = _desk(bot)
    assert desk._card_bg_fields("https://x.example.test/a.jpg") == {
        "card_bg_photo": True, "card_bg_image_url": "https://x.example.test/a.jpg", "card_bg_blur": 0, "card_bg_dim": 0.25}
    assert desk._card_bg_fields("https://x.example.test/a.m4v") == {}
    assert desk._card_bg_fields(None) == {}
