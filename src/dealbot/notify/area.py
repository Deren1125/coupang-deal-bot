"""알림 분야 머리말 (주인 01/01 — "어떤 건 오리 모양, 어떤 건 삼성 인터넷, 쇼츠는 Sns-board 로 와서 다 달라 — 무슨 알림인지,
뭘 해야 하는지 알림을 지우고 나면 알기 어려워").

대시보드가 보내는 웹 푸시 제목 앞에 분야 하나: [블로그] · [쇼츠] · [딜] (퍼프덱스는 딜봇이 푸시하지 않음 — '오늘 온 알림' 칸에만).
분야는 이 파일의 area_of() 한 곳에서만 정한다 (router._payload·push_event·push_digest 와 dashboard/notices.py 가 같이 씀).

나누는 규칙 (위에서부터 먼저 맞는 것):
  1. 쇼츠: 태그·iid 가 shorts-owner·yt-alive·shorts-…·sht-…·yt-… (dashboard/uploadplan.py · shtodo)
  2. 블로그: Blog-Auto 가 낸 알림(src blogauto) · 태그 night-ready·stats-remind·digest(아침·저녁 정리 — 블로그 하루 정리가 대부분) ·
     iid post-·blog-·conn-naver-·ready-slot-·ready-instant-·sys-blogauto·digest- · 종류 blogauto_down
  3. 딜: 나머지 전부 (핫딜·링크·사진·제휴 수익·딜 릴스·SNS 연결·X·오픈톡 — 딜봇 본체)
"""

from __future__ import annotations

import re

AREAS = ("blog", "shorts", "deal", "perpdex")
LABELS = {"blog": "블로그", "shorts": "쇼츠", "deal": "딜", "perpdex": "퍼프덱스"}
SHORTS_TAGS = ("shorts-owner", "yt-alive")
SHORTS_HEADS = ("shorts-", "sht-", "yt-")
BLOG_TAGS = ("night-ready", "stats-remind", "digest")
BLOG_IID_HEADS = ("post-", "blog-", "conn-naver-", "ready-slot-", "ready-instant-", "sys-blogauto", "digest-")
BLOG_KINDS = ("blogauto_down",)
_PREFIX = re.compile(r"^\s*\[(블로그|쇼츠|딜|퍼프덱스)\]\s*")
# 밤 할 일 한 번에(night_ready)는 블로그·쇼츠·그 밖이 한 통이라 분야 머리말을 안 붙임 (메인 6 01/01 — '[블로그]' 로 보이면 쇼츠 할 일을 놓침)
ALL_IN_ONE = "🌙 오늘 밤 할 일"
_TODO = re.compile(r"^\s*할\s?일\s*:")


def area_of(*, tag: str = "", iid: str = "", src: str = "", kind: str = "") -> str:
    """알림 하나의 분야 → 'blog' | 'shorts' | 'deal' (모르면 딜 — 딜봇 본체)."""
    tag, iid = str(tag or ""), str(iid or "")
    for t in (tag, iid):
        if t in SHORTS_TAGS or t.startswith(SHORTS_HEADS):
            return "shorts"
    if src == "blogauto" or kind in BLOG_KINDS or tag in BLOG_TAGS or iid.startswith(BLOG_IID_HEADS):
        return "blog"
    if src == "perpdex":
        return "perpdex"
    return "deal"


def with_prefix(title: str, area: str) -> str:
    """'[분야] 제목' — 이미 분야 머리말이 붙어 있으면 그대로 (두 번 안 붙임)."""
    title = str(title or "")
    if _PREFIX.match(title) or title.startswith(ALL_IN_ONE):
        return title
    label = LABELS.get(area, LABELS["deal"])
    return f"[{label}] {title}".rstrip()


def strip_prefix(title: str) -> str:
    return _PREFIX.sub("", str(title or ""), count=1)


def todo_first(body: str) -> str:
    """본문에 '할 일: …' 줄이 있으면 그 줄을 맨 앞으로 (없으면 그대로)."""
    body = str(body or "")
    lines = body.split("\n")
    for i, ln in enumerate(lines):
        if _TODO.match(ln):
            if i == 0:
                return body
            return "\n".join([ln.strip(), *lines[:i], *lines[i + 1:]])
    return body


def todo_of(body: str) -> str:
    """본문의 '할 일: …' 한 줄 (뒤 글만) — 없으면 빈 글."""
    for ln in str(body or "").split("\n"):
        if _TODO.match(ln):
            return _TODO.sub("", ln, count=1).strip()
    return ""
