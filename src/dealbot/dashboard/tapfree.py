"""'탭 없이 넣기 시험' 책갈피 (주인 12/22 — 하루치 한 번에서 글마다 제목 칸·본문을 손으로 누르는 일을 없앨 수 있는지 한 번 시험).

static/tapfree.js 를 꾸미기와 같은 식으로 줄여(kkumi.minify · encode_short) "javascript:" 주소로 만든다. 시험판이라 하루치 한 번에(autopub)·꾸미기는 그대로.
  - v2 (12/22 아이패드 v1 진단 뒤): 전역 SE·SmartEditor·__se_editor_jsonp 모양(이름·종류만) 적기 · 제목 진짜 가운데 좌표로 칸 → elementFromPoint → 터치 차례로 겨누고
    고름 신호가 있을 때만 넣기 · 제목 아닌 곳에 들어가면 그 자리를 적고 바로 멈춤.
  - v3 (12/22 아이패드 v2 진단 — 화면 신호로는 제목을 못 고름): 에디터 객체 SE.launcher._editors.blogpc001 을 읽기만으로 적고(네 겹 · prototype 메서드 · 명령 표 값),
    이름이 정확히 같을 때만 에디터 속 길 — 제목 setDocumentTitle · 본문 execCommand(COMMON.APPEND_COMPONENTS, 글 칸 하나). 공개 SE ONE 2.21.0 을 모의 환경에 띄워
    두 길 모두 화면·모형에 들어가는 것을 확인함 (tests/test_dash_tapfree.py 진짜 에디터 시험 — TAPFREE_SE1_CACHE 가 있을 때만). 옛 누르기 시험은 꺼 둠 (OLD = 0).
  - 빈 새 글쓰기 화면에서 시험 제목 한 줄 · 본문 두 줄만 넣어 보고 어느 길로 들어갔는지 적고 멈춤 (발행·저장 단추 없음 · 바깥 요청 없음 · 원격 코드 없음).
  - 대시보드 단축어 화면(/dashboard/shortcut/) '탭 없이 넣기 시험' 칸이 view() 를 받아 '코드 복사'.
  - 시험이 통과하면(✓ 제목·본문) 그 길을 하루치 한 번에 pre() 의 손 기다리기 앞에 넣는다 — 그때도 안 되면 지금처럼 주인 손 (다음 커밋 · 주인 확인 뒤).
"""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from dealbot.dashboard import kkumi

SRC = Path(__file__).resolve().parent / "static" / "tapfree.js"
LEN_MAX = 32_000  # 시험판은 작게 (v1 약 9KB · v2 약 19KB · v3 에디터 속 적기·길로 약 29KB — 하루치 50KB 와 견주면 작음)
STEPS = (
    "아래 '시험 코드 복사'를 눌러요. (v2 책갈피가 있으면 새 코드로 바꿔야 해요 — 판 번호가 v3 으로 바뀌었어요)",
    "사파리 공유 단추 → '책갈피 추가' → 이름 '탭 없이 시험'으로 저장 → 책갈피 '편집'에서 주소 칸을 모두 지우고 복사한 코드를 붙여 넣어 저장해요.",
    "블로그 PC 글쓰기 화면(blog.naver.com/GoBlogWrite.naver)을 새로 열어요. '작성 중인 글' 창이 뜨면 '취소'로 닫아요. 제목 칸·본문은 누르지 말아요.",
    "책갈피 '탭 없이 시험'을 한 번 눌러요 → 15~40초 동안 손대지 말아요 → 화면 아래 줄에 ✓ 또는 ✗ 가 떠요.",
    "'진단 복사'를 눌러 Claude 대화창에 붙여 주세요. 시험 글은 발행·저장하지 않아요 — 글쓰기 창을 닫고 '임시저장' 목록에 시험 글이 남았으면 지워 주세요.",
)


@lru_cache(maxsize=1)
def bookmarklet() -> str:
    code = "javascript:" + kkumi.encode_short(kkumi.minify(SRC.read_text(encoding="utf-8"), let=True))
    if len(code) > LEN_MAX:
        raise ValueError(f"탭 없이 넣기 시험 책갈피가 너무 길어요 ({len(code)})")
    return code


@lru_cache(maxsize=1)
def version() -> int:
    m = re.search(r"^const V = (\d+);", SRC.read_text(encoding="utf-8"), re.M)
    return int(m.group(1)) if m else 0


def view() -> dict[str, Any]:
    code = bookmarklet()
    return {"code": code, "len": len(code), "version": version(), "sha256": hashlib.sha256(code.encode("utf-8")).hexdigest()[:12], "steps": list(STEPS)}
