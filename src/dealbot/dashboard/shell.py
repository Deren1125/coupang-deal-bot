"""대시보드 앱(Sns-board) 첫 화면 — 껍데기 HTML + 첫 화면 값(boot JSON) (spec §1·§5.5, 주인 10/18).

"휴대폰으로 일 처리를 많이 하다보니 휴대폰에서도 대시보드 (엡) 사용이 용이햇으면 좋겟어" ·
"대시보드 구성은 반드시 깔끔해야해" — 휴대폰(360~412px)이 먼저, 아래 탭 6개(할 일 · 딜 · 블로그 · SNS · 통계 · 연결 — SNS 는 10/26).

- 스크립트는 /dashboard/static/app.js 하나 (CSP script-src 'self' — 페이지 안 스크립트 없음). 사진 편집기 edit.js 는 처음 쓸 때만.
  첫 화면 값은 <script type="application/json" id="boot"> (실행되지 않는 글, api.boot_json 이 '</' 등을 막음)
- 머리(제목·새로고침)와 아래 탭은 HTML 에 미리 그려 둔다 — app.js 를 받기 전에도 화면 틀이 바로 보이게
- app.js·app.css 주소에는 파일 내용의 짧은 해시(?v=) — 바꾸면 서비스 워커가 새 파일을 받는다
"""

from __future__ import annotations

import hashlib
from functools import cache
from html import escape
from typing import Any

from dealbot.dashboard import icons, webapp
from dealbot.dashboard.api import boot_json

APP_JS = "app.js"
APP_CSS = "app.css"
EDIT_JS = "edit.js"  # 사진 고치기·편집기 (10/19) — app.js 가 처음 쓸 때만 불러온다 (주소는 meta sb-edit)
PRODUCT_JS = "product.js"  # 제품 테스트 (10/21) — 블로그 › Pick '제품 테스트'를 처음 열 때만 (주소는 meta sb-product)
SCHED_JS = "sched.js"  # 일정 (10/21) — 블로그 탭 '예약 일정 보기'를 처음 열 때만 (주소는 meta sb-sched)
EARN_JS = "earn.js"  # 제휴 수익 칸 (10/23) — 통계 탭을 처음 열 때만 (주소는 meta sb-earn)
THPOST_JS = "thpost.js"  # 스레드 글·예약·댓글·통계 칸 (10/21) — threads.js 의 세 칸에 붙는 그리기. 어느 쪽이 먼저 떠도 붙도록 defer 로 먼저 받는다
THEME_JS = "theme.js"  # 화면 밝기 단추 (10/24) — 머리에서 먼저 돌아 첫 화면부터 고른 색 (자동·밝게·어둡게)
XPOST_JS = "xpost.js"  # X(트위터) 초안함·진행률 (10/25) — SNS 탭 'X(트위터)' 칸을 처음 열 때만 (주소는 meta sb-xpost)
LOOKBOOK_JS = "lookbook.js"  # 룩북 릴스 (10/25) — SNS 탭 '룩북 릴스' 칸을 처음 열 때만 (주소는 meta sb-lookbook)
THREADS_JS = "threads.js"  # 스레드 (10/21) — SNS 탭 '스레드·인스타' 칸을 처음 열 때만 (주소는 meta sb-threads, threads_proxy.py)
X_JS = "x.js"  # X (10/25) — SNS 탭 'X(트위터)' 칸을 처음 열 때만 (주소는 meta sb-x — threads.js 'X →' 도 같은 주소)
SHORTS_JS = "shorts.js"  # 올리기 할 일 (11/08) — SNS 탭 '올리기' 칸을 처음 열 때만 (주소는 meta sb-shorts — sns.js 가 받음)
SNS_JS = "sns.js"  # SNS 탭 (10/26) — 스레드·인스타 · X · 룩북 릴스 화면을 담는 상자. SNS 탭을 처음 열 때만 (주소는 meta sb-sns)
LOGINS_JS = "logins.js"  # 로그인 관리 (10/26) — 연결 탭 맨 위 칸. app.js 가 예산 끝이라 셸이 defer 로 받고, 칸은 스스로 연결 탭에 붙는다
ACCOUNTS_JS = "accounts.js"  # 계정 정리 (구글·인스타) (11/15) — 연결 탭 접는 칸 (#/connect/accounts). logins.js 가 예산 끝이라 셸이 defer 로 (logins.js 다음 — 그 칸 아래에 붙음)
DASHACCT_JS = "dashacct.js"  # 대시보드 로그인 (11/16) — 연결 탭 접는 칸 (#/connect/login): 아이디·비밀번호 보기·바꾸기. 셸이 defer 로 (accounts.js 다음 — 그 칸 아래에 붙음)
KZ_JS = "kz.js"  # 키자드 (11/12) — 블로그 탭 '키자드' 칸·연결 탭 '키자드 로그인'·SNS 룩북 아래 수집·레시피·트렌드. logins.js 처럼 셸이 defer 로, 칸은 스스로 붙는다
SSALMUK_JS = "ssalmuk.js"  # 이벤트 참여 (11/14) — 할 일 탭 카드·화면 (#/todo/ev). routine.js 처럼 셸이 defer 로, 칸은 스스로 붙는다
TODOHUB_JS = "todohub.js"  # 할 일 종류 목록 (11/14) — #/todo 는 종류만, #/todo/<종류> 는 그 종류 할 일만. 셸이 defer 로 (ssalmuk.js 다음)
XSTUDIO_JS = "xstudio.js"  # X 글쓰기·답글 도구 (11/14) — SNS 탭 X 칸 카드·화면 (#/sns/xs)·바로 가기 주소 (#/x/…). 셸이 defer 로, 칸은 스스로 붙는다
XTODAY_JS = "xtoday.js"  # 오늘 X 글 · 큰 사건 배너 (11/15) — SNS 탭 X 칸 카드·화면 (#/sns/xt). xstudio.js 다음 (그 화면에 초안을 넘김)
XENGAGE_JS = "xengage.js"  # X 반응 연속 모드 (11/15) — SNS 탭 X 칸 카드·조종석 화면 (#/sns/xe). 셸이 defer 로 (xtoday.js 다음 — 그 카드 아래에 붙음)
XTREND_JS = "xtrend.js"  # 지금 뜨는 주제 · 내 주제로 글 쓰기 (11/16) — SNS 탭 X 칸 카드·화면 (#/sns/xr). 셸이 defer 로 (xengage.js 다음 — 그 카드 아래에 붙음)
XCAP_JS = "xcap.js"  # X 커뮤 캡처 글 (11/17) — SNS 탭 X 칸 카드 (오늘 X 글 카드 아래). 셸이 defer 로 (kwrun.js 다음)
XAGGRO_JS = "xaggro.js"  # X 어그로 후보 (11/17) — SNS 탭 X 칸 카드 (커뮤 캡처 글 카드 아래). 셸이 defer 로 (xphoto.js 다음)
AIACCT_JS = "aiacct.js"  # 연결 탭 'AI 계정' 칸 (12/19, 주인 결정) — 공급자별 계정 카드 · #/connect/ai (app.js 무접촉)
DEALREEL_JS = "dealreel.js"  # 딜 탭 '릴스 만들기' 칸 (12/10, 주인 결정) — #/deal 화면에 스스로 붙는다 (app.js 무접촉)
XPHOTO_JS = "xphoto.js"  # 사진으로 X 글 쓰기 (11/17) — 지금 뜨는 주제 화면(#/sns/xr/w)의 '사진으로 글 쓰기' 칸. 셸이 defer 로 (xcap.js 다음)
KWRUN_JS = "kwrun.js"  # 키워드 글쓰기 결과 줄 (11/17) — 블로그 탭 인기 키워드·할 일 탭 막 뜨는 중 단추 옆. 셸이 defer 로 (xtrend.js 다음)
SEOIRES_JS = "seoires.js"  # 오늘 자동 결과 표 (11/15) — 할 일 탭 블로그 칸의 이웃 들르기 줄 아래 접는 칸. routine.js 가 예산 끝이라 셸이 defer 로 (routine.js 다음)
FARM_URL = "/dashboard/farm/"  # 파밍 대시보드 (11/15, farm.py)
SSAL_URL = "/dashboard/farm/#ssal"  # 쌀먹 (주인 12/25 '쌀먹 탭 다시 살려' — 파밍 허브 안 부수입 달력·응모한 이벤트·피클 연결 화면 바로가기 · 옛 이벤트 참여 화면·자동 응모는 그대로 꺼짐)
JOBPREP_URL = "/dashboard/jobprep/"  # 취준 (11/22, dashboard/jobprep/) — 설정 dashboard.jobprep.enabled 가 false 면 링크 숨김
MULTI_URL = "/dashboard/multi/"  # 멀티 AI 협업 (11/29, multi.py) — 머리 줄에서 한 번 눌러 진입 (app.js·아래 탭 8칸 예산 그대로)
SHORTCUT_URL = "/dashboard/shortcut/"  # 단축어·작업 다이어트 (11/29, shortcut.py) — 머리 줄에서 한 번 눌러 진입
ROUTINE_JS = "routine.js"  # 오늘 할 일 (10/27) — 할 일 탭 맨 위 칸. logins.js 와 같이 셸이 defer 로 받고, 칸은 스스로 할 일 탭에 붙는다


@cache
def asset_url(name: str) -> str:
    """'/dashboard/static/app.js?v=1a2b3c4d5e' (파일이 없으면 v=0)."""
    try:
        ver = hashlib.sha256((webapp.STATIC_DIR / name).read_bytes()).hexdigest()[:10]
    except OSError:
        ver = "0"
    return f"{webapp.STATIC_PREFIX}{name}?v={ver}"


def _tabs() -> str:
    out = []
    for key, label, svg in icons.TABS:
        badge = '<b class="bdg" id="bdg" hidden></b>' if key == "todo" else ""
        out.append(f'<a class="tab" href="#/{key}" data-tab="{key}">{svg}{badge}<span>{escape(label)}</span></a>')
    # 파밍 (주인 11/15 'sns 대시보드랑 파밍 대시보드 합치기'): 일곱째 칸 — 해시 화면이 아니라 /dashboard/farm/ 로 넘어감 (같은 탭 안 이동).
    # data-tab 이 없어 app.js 가 고른 탭으로 칠하지 않는다. 돌아오기는 파밍 화면의 '← SNS'
    out.append(f'<a class="tab" href="{FARM_URL}">{icons.TAB_FARM}<span>파밍</span></a>')
    out.append(f'<a class="tab" href="{SSAL_URL}">{icons.TAB_SSAL}<span>쌀먹</span></a>')  # 쌀먹 (12/25): 파밍과 같은 꼴 (data-tab 없음 · 같은 탭 안 이동)
    from dealbot.dashboard import jobprep  # 취준 (11/22): 여덟째 칸 — 파밍과 같은 꼴 (data-tab 없음 · 같은 탭 안 이동)

    if jobprep.enabled():
        out.append(f'<a class="tab" href="{JOBPREP_URL}">{icons.TAB_JOBPREP}<span>취준</span></a>')
    return "".join(out)


def page(boot: dict[str, Any], title: str = "") -> str:
    """앱 화면 한 장. boot = /dashboard/api/state 와 같은 값 (비밀값 없음 — state.py 가 만든 것)."""
    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta name="format-detection" content="telephone=no">'
        + webapp.head_tags()
        + f'<link rel="stylesheet" href="{asset_url(APP_CSS)}">'
        f'<script blocking="render" src="{asset_url(THEME_JS)}"></script>'  # defer 없음 — 그리기 전에 data-theme 를 붙여 깜빡이지 않게 ("<script src=" 아님 — app.js 하나만 세는 시험과 구분)
        f'<script src="{asset_url(APP_JS)}" defer></script>'
        f'<script defer src="{asset_url(THPOST_JS)}"></script>'  # "<script src=" 아님 — app.js 하나만 세는 시험과 구분
        f'<script defer src="{asset_url(LOGINS_JS)}"></script>'  # 로그인 관리 칸 (10/26) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(ACCOUNTS_JS)}"></script>'  # 계정 정리 칸 (11/15) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(DASHACCT_JS)}"></script>'  # 대시보드 로그인 칸 (11/16) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(ROUTINE_JS)}"></script>'  # 오늘 할 일 칸 (10/27) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(SEOIRES_JS)}"></script>'  # 오늘 자동 결과 표 (11/15) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(KZ_JS)}"></script>'  # 키자드 칸 (11/12) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(SSALMUK_JS)}"></script>'  # 이벤트 참여 (11/14) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(TODOHUB_JS)}"></script>'  # 할 일 종류 목록 (11/14) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(XSTUDIO_JS)}"></script>'  # X 글쓰기·답글 도구 (11/14) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(XTODAY_JS)}"></script>'  # 오늘 X 글 (11/15) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(XENGAGE_JS)}"></script>'  # X 반응 연속 모드 (11/15) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(XTREND_JS)}"></script>'  # 지금 뜨는 주제 (11/16) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(KWRUN_JS)}"></script>'  # 키워드 글쓰기 결과 줄 (11/17) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(XCAP_JS)}"></script>'  # X 커뮤 캡처 글 (11/17) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(XPHOTO_JS)}"></script>'  # 사진으로 X 글 쓰기 (11/17) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(XAGGRO_JS)}"></script>'  # X 어그로 후보 (11/17) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(DEALREEL_JS)}"></script>'  # 딜 탭 릴스 만들기 (12/10) — 같은 이유로 "<script defer src="
        f'<script defer src="{asset_url(AIACCT_JS)}"></script>'  # 연결 탭 AI 계정 (12/19) — 같은 이유로 "<script defer src="
        f'<meta name="sb-edit" content="{asset_url(EDIT_JS)}">'
        f'<meta name="sb-product" content="{asset_url(PRODUCT_JS)}">'
        f'<meta name="sb-sched" content="{asset_url(SCHED_JS)}">'
        f'<meta name="sb-earn" content="{asset_url(EARN_JS)}">'
        f'<meta name="sb-threads" content="{asset_url(THREADS_JS)}">'
        f'<meta name="sb-x" content="{asset_url(X_JS)}">'
        f'<meta name="sb-xpost" content="{asset_url(XPOST_JS)}">'
        f'<meta name="sb-lookbook" content="{asset_url(LOOKBOOK_JS)}">'
        f'<meta name="sb-sns" content="{asset_url(SNS_JS)}">'
        f'<meta name="sb-shorts" content="{asset_url(SHORTS_JS)}">'
        '</head><body>'
        '<header class="hd"><h1 id="ttl">할 일</h1><span class="old" id="old" hidden></span>'
        f'<a class="lnk" href="{SHORTCUT_URL}">단축어</a>'
        f'<a class="lnk" href="{MULTI_URL}">Studio</a>'
        '<button type="button" class="rf" id="rf">새로고침</button></header>'
        '<div class="ptr" id="ptr" aria-hidden="true"></div>'
        '<main id="main" tabindex="-1"><p class="boot">불러오는 중…</p></main>'
        f'<nav class="tabs" aria-label="메뉴">{_tabs()}</nav>'
        '<div class="toast" id="toast" role="status" aria-live="polite" hidden></div>'
        '<div id="sheets"></div>'
        f'<script type="application/json" id="boot">{boot_json(boot)}</script>'
        '</body></html>'
    )
