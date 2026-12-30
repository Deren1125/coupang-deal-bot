"""'하루치 한 번에' 하나로 (주인 12/28 — "하루치 한번에 글쓰기랑, 블로그 이웃 추가, 통계보내기 모두 한번에 할 수 있게는 못만드나? 책갈피를 합쳐달라는 얘기야" ·
주인 12/25 '하루치 한 번에 책갈피만 쓴다 — 기능은 그 하나에').

static/dayall.js 껍데기에 이미 도는 두 책갈피의 코드를 통째로 넣는다 (다시 쓰지 않음 · 옛 두 책갈피는 그대로 돎):
  '@@AP@@'   ← autopub.view 가 고르는 그대로의 하루치 진행기 (에디터 길 켬 = 지금 판 V · 끔 = v19 · 주소·열쇠·블로그 표 채움)
  '@@ONE@@'  ← one.py 의 이웃 한 번에 (통계 보내기 statday + 독자 댓글 cmtcap + 이웃 관리 seoi · 주소·열쇠 저마다)
  '@@STATQ@@' ← one.js 의 통계 화면 조건 줄 그대로 (두 곳이 어긋나지 않게)
누른 화면으로 하나만: PC 글쓰기 → 하루치 발행 (끝나면 '① 통계 보내기 · ② 이웃 추가' 링크 — 누를 때만 새 탭) · 통계 화면 → 통계 보내기 → 스스로 이웃새글 ·
m.blog 글쓰기(폰 모바일 화면) → 데스크톱 화면 안내만 (12/30) · m.blog → 서이추·들르기 · 그 밖 → 세 갈래 링크. 한 화면에서 세 일을 다 못 하는 까닭: 글쓰기(blog.naver.com)·통계(blog.stat.naver.com)·모바일 블로그(m.blog.naver.com)는
출처가 달라 브라우저가 서로 못 만지게 막고, 책갈피 코드는 화면이 바뀌면 사라진다. 대시보드에서 코드를 받아 돌리는 길(로더)은 쓰지 않는다 (메인 11/16 — 대시보드가 뚫리면
네이버 로그인 화면에서 임의 코드).
대시보드에는 옛 길 그대로 (autopub_act · stats_capture · comments_capture · seoi_act — 열쇠·CORS·한도·간격 그대로 · 숫자를 하나도 두지 않음).
길이: 두 책갈피를 합친 만큼 (약 100KB · 12/30 103.2KB) — 지금까지 기기에서 돈 가장 긴 책갈피는 하루치 50.3KB. 저장이 안 되면 옛 두 책갈피 (연결 탭 '따로 쓰고 싶을 때').
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard import autopub, kkumi, one, seoi

SRC = Path(__file__).resolve().parent / "static" / "dayall.js"
LEN_MAX = 104_000  # 12/30 폰 모바일 글쓰기 안내 +1.1KB (103,000 → 104,000) · 12/28 저녁 다음 할 것 칸 고침 +1.1KB (102,000 → 103,000) · 하루치(한도 50.5KB) + 이웃 한 번에(한도 47KB) + 껍데기 — 기기 한도는 모름 (주인 기기에서 돈 가장 긴 것 50.3KB)
_STATQ = re.compile(r"^if \((/\(\^\|\\\.\)stat.*)\) \{$", re.M)
STEPS = (
    "아래 '코드 복사'를 눌러요.",
    "사파리 책갈피 목록 → '편집' → 쓰던 '하루치 한 번에'를 눌러 주소 칸을 모두 지우고, 복사한 코드를 붙여 넣은 뒤 '저장' (새 책갈피를 만들지 않고 바꾸면 돼요). "
    "코드가 길어요 (약 100KB — 예전 하루치의 두 배) — 저장이 안 되거나 눌러도 아무 일이 없으면 아래 '따로 쓰고 싶을 때'의 옛 '하루치 한 번에 (발행만)'·'이웃 한 번에'를 그대로 쓰세요.",
    "갤럭시·아이폰 (주인 12/30): 글쓰기는 PC 화면에서만 돼요 — 먼저 데스크톱 화면을 켜요 (갤럭시 Chrome ⋮ → '데스크톱 사이트' · 삼성 인터넷 ≡ → '데스크톱 버전' · "
    "아이폰 사파리 주소창 왼쪽 '가가' → '데스크톱 웹사이트 요청'). 책갈피 만들기: 아무 화면에서 ☆(별)로 책갈피를 만들고 목록에서 '수정·편집' → 이름은 짧게 '하루치' · 주소 칸을 모두 지우고 붙여 넣기. "
    "누르기: 갤럭시 Chrome 은 책갈피 목록에서 누르면 안 돌아요 — 주소창을 눌러 '하루치'를 치고 아래에 뜨는 별 표시 제안을 눌러요 (삼성 인터넷도 목록에서 안 돌면 같은 방법) · 아이폰은 책갈피 목록에서 눌러도 돼요.",
    "쓰는 법 ① 글쓰기: 예전처럼 PC 글쓰기 화면에서 한 번 → 하루치 발행 (하는 일·점검·멈춤은 예전 하루치 그대로). "
    "도는 동안 진행기 줄 아래에 초록 글씨 '하나로(전부)'가 보이고, 끝 줄은 'v25·전부' 처럼 끝나요 (그냥 'v25' 로 끝나면 발행만 하는 옛 책갈피를 누른 거예요). "
    "끝나면 진행기 줄 바로 아래 초록 칸에 '① 통계 보내기'·'② 이웃 추가' 링크가 떠요 (올릴 글이 없거나 멈춰 끝나도) — 누르면 새 탭으로 열려요.",
    "② 통계 보내기: 열린 통계 화면에서 같은 책갈피를 한 번 → 조회수 순위·유입분석·검색 유입을 보내고 스스로 이웃새글 화면으로 옮겨요 (예전 '한 번에' 그대로).",
    "③ 이웃 추가: 이웃새글 화면에서 같은 책갈피를 한 번 더 → 서이추·이웃 들르기(공감·댓글)를 끝까지 (간격·한 시간·하루 상한·쉼은 대시보드가 정한 그대로 — 예전 '한 번에'와 같아요).",
    "다른 화면(블로그 홈·네이버 첫 화면·로그인 화면)에서 누르면 '글쓰기 · 통계 보내기 · 이웃 추가' 세 링크만 떠요 — 눌러서 연 화면에서 한 번 더.",
    "왜 화면마다 한 번인가요: 글쓰기·통계·모바일 블로그는 네이버 주소가 달라 브라우저가 한 화면에서 다른 화면을 못 만지게 막고, 책갈피는 화면이 바뀌면 사라져요. "
    "책갈피는 하나 — 화면마다 한 번씩만 누르면 돼요. (대시보드에서 코드를 받아 돌리는 길은 보안 때문에 쓰지 않아요)",
)


# 옛 연결 탭 화면(새로 고치기 전 — 칸 이름 '하루치 한 번에 (발행까지)')의 칸이 받는 글 맨 앞 (12/28 18시 주인이 그 칸에서 발행만 하는 책갈피를 깔았음)
OLD_TAB = "이 칸도 이제 하나로(전부) 책갈피를 드려요 — 대시보드를 새로 고치면 연결 탭 맨 위 '하루치 한 번에 (전부)'로 보여요"


def _statq() -> str:
    m = _STATQ.search(one.SRC.read_text(encoding="utf-8"))
    if not m:
        raise ValueError("one.js 에 통계 화면 조건 줄이 없음")
    return m.group(1)


@lru_cache(maxsize=1)
def _shell() -> str:
    sh = seoi.pack(kkumi.minify(SRC.read_text(encoding="utf-8")))
    for slot in ("'@@AP@@'", "'@@ONE@@';", "'@@STATQ@@'", "'@@DBL@@'"):
        if sh.count(slot) != 1:
            raise ValueError(f"dayall.js 에 자리가 없음: {slot}")
    return sh.replace("'@@STATQ@@'", "(" + _statq() + ")")


def code(ap_code: str, one_code: str) -> str:
    """채운 두 코드(주소 앞 'javascript:' 를 푼 것) → 합친 코드 (주소로 바꾸기 전)."""
    ap, on = ap_code.strip(), one_code.strip()
    if not (ap.startswith("(async()=>{") and ap.endswith("})()")) or not (on.startswith("(async function") and on.endswith("})();")):
        raise ValueError("bad inner code")
    head, rest = _shell().split("'@@AP@@'")
    mid, tail = rest.split("'@@ONE@@';")
    return head.replace("'@@DBL@@'", "'" + autopub._blogs() + "'") + ap + mid + "await " + on + tail


def _plain(url: str) -> str:
    from urllib.parse import unquote
    return unquote(url[len("javascript:"):])


def view(db: Any, public_url: str, *, now: float | None = None, tz: ZoneInfo | None = None) -> dict[str, Any]:
    """연결 탭 설치 칸 (로그인 아래에서만 — 열쇠 넷이 든 코드). 판 번호·오늘 한 줄은 하루치 것 · 이웃·통계 한 줄은 이웃 한 번에 것."""
    ap = autopub.view(db, public_url, now=now, tz=tz)
    on = one.view(db, public_url, now=now, tz=tz)
    c = "javascript:" + kkumi.encode_short(code(_plain(ap["code"]), _plain(on["code"])))
    if len(c) > LEN_MAX:
        raise ValueError("bookmarklet too long")
    n = ap["version"]
    note = re.sub(r"^지금 판 v\d+ — 끝 요약 맨 끝이 v\d+ 이면 새 판이에요", f"지금 판 v{n}·전부 — 끝 줄 맨 끝이 'v{n}·전부' 면 이 하나로 책갈피 ('v{n}' 로만 끝나면 발행만 하는 옛 책갈피예요)", ap["note"])
    out: dict[str, Any] = {"code": c, "len": len(c), "steps": list(STEPS), "version": n, "note": note}
    for k in ("got", "go"):
        if on.get(k):
            out[k] = on[k]
    if on.get("note"):
        out["note"] += " · " + on["note"]
    return out

