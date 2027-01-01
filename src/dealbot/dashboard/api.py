"""대시보드 앱(Sns-board) API — /dashboard/api/… (spec §5.1). 모두 /dashboard 앞부분 로그인(guard_prefix) 아래.

  GET  /dashboard/                      앱 화면 (C 의 shell.page — boot JSON 을 넣어서). 없으면 예전 화면
  GET  /dashboard/go/<iid>              → 302 /dashboard/#/i/<iid> (알림·카톡의 바로가기 — 로그인 화면을 거쳐도 next 로 돌아옴)
  GET  /dashboard/api/state             State (ETag · If-None-Match → 304). 1분 60번
  GET  /dashboard/api/item/<iid>        Item 하나 (긴 칸까지)
  POST /dashboard/api/action            {"action","args","cid","ctoken"} → actions.ActionDesk
  GET  /dashboard/api/actions?ids=a_1,a_2   {"actions":[ActionStatus]} (20개까지)
  GET  /dashboard/api/today[?day=yesterday] 오늘 한 일 시트 (today.TodayView — 열 때만). 1분 30번
  POST /dashboard/api/upload            본문 = 파일 하나 (X-Upload-Kind: photo|ledger) → {"upload_id","w","h","bytes","thumb"}
  GET  /dashboard/upload/<id>/thumb     받은 사진 썸네일 · GET /dashboard/thumb/<이름>  Blog-Auto 사진 자리 썸네일
  GET  /dashboard/pic/<이름>            링크에서 고른 후보 사진 원본 (blog_view/pics — 꾹 눌러 저장·복사)
  GET  /dashboard/lookbook/<lb-id>/{video.mp4,cover.jpg}   룩북 릴스 영상·표지 (blog_view 사본, 없으면 Blog-Auto var/lookbook/<id>/ 만 ·
                                        영상은 Range → 206 — 아이폰 사파리 <video> 가 조각으로 받음)
  POST /dashboard/api/push/subscribe    {"endpoint","keys":{"p256dh","auth"},"label"} → {"id"}
  POST /dashboard/api/push/unsubscribe  {"id"} 또는 {"endpoint"}   ·  POST /dashboard/api/push/test {} → {"sent","failed"}
  GET  /dashboard/api/push/key          {"key": VAPID 공개 키}
  GET  /dashboard/api/digest/<id>       {"id","title","at","sections":[{"label","sentences"}]}
  GET  /dashboard/api/xplan             수익 계정 X 2주 계획 (blogauto._x_plan — X 화면을 열 때만, 첫 상태 값 예산 밖) · 없으면 404
  GET  /dashboard/api/lbtrial           룩북 사진 시험 [{base_id, theme, created_at, sets: [{id, style, status, looks}]}] (lbview.trials —
                                        '사진 시험'을 열 때만, 첫 상태 값 예산 밖) · 없으면 []
  GET  /dashboard/api/lbcands           룩북 상품 후보 {n, max_pick, groups, picked, picked_at} (lbview.cands — 주인 11/03 · 룩북 화면을 열 때만,
                                        첫 상태 값 예산 밖 · no-store) · 후보가 없으면 404
  GET  /dashboard/api/logins            로그인 관리 칸 (logins.view — 연결 탭을 열 때만, 첫 상태 값 예산 밖 · no-store)
  GET  /dashboard/api/routine           오늘 할 일 칸 (routine.view — 할 일 탭을 열 때만, 첫 상태 값 예산 밖 · no-store)
  GET  /dashboard/api/uploads           올리기 할 일 칸 (uploadplan.view — SNS 탭 '올리기'를 열 때만 · no-store)
  GET  /dashboard/api/notices_today?day=YYYY-MM-DD   '오늘 온 알림' 칸 (notices.view — 그날 보낸 푸시·주인 알림을 블로그·쇼츠·딜·퍼프덱스로 ·
                                        읽기만 · 7일 안 · no-store · 1분 30번, 주인 01/01)
  GET  /dashboard/api/shorts_todo       영상 올린 뒤 할 일 (shtodo.view — 쇼츠 총괄 link/state.json 고정 주소 읽기만 · 2분 기억 · no-store) · …/thumb?id= 썸네일 중계
  POST /dashboard/api/shorts_todo/like_done  좋아요 누를 댓글 '눌렀어요' {id} → kv (shtodo.like_done — 같은 사이트 + X-Dash-Token · 최근 500개 · 할 일 수에 안 셈)
  GET  /dashboard/api/accounts          계정 정리 표 (accounts_map.view — 연결 탭 '계정 정리 (구글·인스타)'를 펼칠 때만 · 상수 · 쓰임만, 주소·비밀 없음)
  GET  /dashboard/api/dashacct          대시보드 로그인 칸 (dashacct.py — 아이디만 · no-store) · POST …/reveal (비밀번호 10초 보기, 1분 5번) · POST …/save (바꾸기)
  GET  /dashboard/api/kkumi_api         에디터 길(하루치 v20) 켜기·끄기 화면 · POST 같은 주소 on=1|0 → kv kkumi_api (주인 12/26 밤 — 로그인 아래 · kkumi.switch_page)
  GET  /dashboard/api/kkumi             '꾸미기' 책갈피 {code: "javascript:…", len, steps, ver, version, ack} (kkumi.view — 연결 탭 '꾸미기 버튼 설치'를 펼칠 때만 ·
                                        ver = 코드 지문 · ack = 주인이 이 판을 '설치했어요' 했는지 — 대시보드 일 kkumi.installed {ver}, 주인 11/14)
  GET  /dashboard/api/statscap          '통계 보내기' 책갈피 {code, len, steps} (statscap.view — 열쇠가 든 코드 · 연결 탭 설치 칸을 펼칠 때만)
  POST /dashboard/api/stats_capture     책갈피가 네이버 내 통계 화면에서 보낸 폼 (로그인 없이 · 교차 사이트 — 본문 열쇠 k 로만 받음 ·
                                        CORS 는 https://*.naver.com 만 · via=form 이면 HTML 한 장) → statscap.save
  POST /dashboard/api/comments_capture  '한 번에' 책갈피(11/27 v5)가 모바일 블로그 화면에서 보낸 우리 블로그 독자 댓글 한 블로그치
                                        (열쇠·CORS·크기·횟수는 stats_capture 와 같게 · 댓글 쓴 사람 아이디·별명은 받지 않음) → cmtcap.save
  GET  /dashboard/api/ablyrank          'Ably 랭킹 보내기' 책갈피 {code, len, steps} (ablyrank.view — 열쇠가 든 코드 · 연결 탭 설치 칸을 펼칠 때만)
  POST /dashboard/api/ably_rank_capture 책갈피가 에이블리 랭킹 화면에서 보낸 폼 (로그인 없이 · 교차 사이트 · 열쇠 k · CORS 는 https://*.a-bly.com 만)
                                        → ablyrank.save (kv) → Blog-Auto 가 알리면 일 ably_rank_capture 로 넘김 · 서버는 에이블리를 열지 않음
  GET  /dashboard/api/one               '한 번에' 책갈피 {code, len, steps, note?, go?} (one.view — 통계 보내기 + 이웃 관리를 하나로 · 열쇠 둘이 든 코드 · 주인 11/16 ·
                                        새 POST 길 없음 — 책갈피는 아래 stats_capture·seoi_act 로만 보냄)
  GET  /dashboard/api/seoi              '이웃 관리' 책갈피 {code, len, steps, note, today} (seoi.view — 열쇠가 든 코드 · 연결 탭 설치 칸을 펼칠 때만 · 주인 11/14)
  POST /dashboard/api/seoi_act          책갈피가 누르기 전에 묻는 곳 (로그인 없이 — 열쇠 k · 폼 · 교차 사이트 허용 · CORS 는 https://*.blog.naver.com 만)
                                        → seoi.act: 간격·하루·한 시간 상한 (넘으면 429 + 알릴 글) · 이웃 글이면 댓글 초안 (claude CLI) · 서버는 네이버를 열지 않음
  GET  /dashboard/api/writebm           '글쓰기 한 번에' 책갈피 {code, len, steps, note?} (writebm.view — 열쇠가 든 진행기 통째 · 연결 탭 설치 칸을 펼칠 때만 · 주인 11/16)
                                        주인 11/16 14시 접음: 설정 dashboard.write_bm 이 false(기본)면 이것·write_act 둘 다 403 off '이제 안 써요 — 꾸미기 책갈피를 쓰세요'
  GET  /dashboard/api/autopub           ?only=1 = '하루치 한 번에 (발행만)' 책갈피 {code, len, steps, version, note} · only 없으면 하나로(dayall.view — 12/28 옛 연결 탭 화면 대비) (autopub.view — 열쇠가 든 진행기 통째 · 주인 11/23 · 설정 dashboard.auto_pub 을 끄면 403 off)
  GET  /dashboard/api/dayall            '하루치 한 번에' 하나로 {code, len, steps, version, note} (dayall.view — 하루치 진행기 + 이웃 한 번에를 한 책갈피에 · 누른 화면으로 하나만 · 주인 12/28 · auto_pub 을 끄면 403 off)
  POST /dashboard/api/autopub_act       그 책갈피가 묻는 곳 (로그인 없이 — 열쇠 k · 폼 · CORS 는 https://*.blog.naver.com 만) → autopub.act (데이터만): a=next 다음에 올릴 준비된 글·예약 시각·쉴 초 ·
                                        a=done 결과 (hold·ok·unsure·stop·fail·wall — ok 면 할 일 줄 체크 · wall 이면 그 블로그 24시간 쉼) · 서버는 네이버를 열지 않음
  POST /dashboard/api/write_act         그 책갈피가 묻는 곳 (로그인 없이 — 열쇠 k · 폼 · 교차 사이트 허용 · CORS 는 https://*.blog.naver.com 만)
                                        → writebm.act (데이터만 — 코드는 책갈피 안에 통째): a=next 그 블로그의 다음 붙여넣기 대기 글 · a=done 결과 (발행 확인이면 할 일 줄 체크) · 서버는 네이버를 열지 않음
                                        · 들른 글이 오늘 할 일의 이웃 글 들르기 줄이면 그 줄도 체크 (nbvisit.tick — 응답에 row · 블로그마다 하루 5번)
                                        · 자동 (주인 11/15): a=queue 다음 차례·기다릴 초 · a=done 결과 (서로이웃 줄 체크 + nb_requested 맡기기) —
                                          오늘 목록(routine.blog_routine)일 때만 · 체크된 줄(done_ids·carried)은 뺌
  POST /dashboard/api/ssalmuk/{push,ack,llm} · GET /dashboard/api/ssalmuk/{commands,search}   이벤트 참여(쌀먹) 서버가 부름 (로그인 없이 · X-Ssalmuk-Key)
  GET  /dashboard/api/ssalmuk/{state,key} · POST /dashboard/api/ssalmuk/{act,rotate}   이벤트 참여 화면 (ssalmuk.py — 주인 11/14)
  GET  /dashboard/api/xstudio/state · POST /dashboard/api/xstudio/{draft,reply,posted,reply_go,targets,handoff}   X 글쓰기·답글 도구 (xstudio.py — 주인 11/14)
  GET  /dashboard/api/xtoday/state · POST /dashboard/api/xtoday/{make,skip,react}   오늘 X 글 카드 · 큰 사건 바로 알림 (xtoday.py — 주인 11/15)
  GET  /dashboard/api/xtrend/state · POST /dashboard/api/xtrend/{refresh,draft,posted}   지금 뜨는 주제 · 내 주제로 글 쓰기 (xtrend.py — 주인 11/16)
  GET  /dashboard/api/kwruns   오늘 키워드 글쓰기 결과 줄 (kwrun.py — 주인 11/17)
  GET  /dashboard/api/xphoto/state · img/<이름>.jpg · POST xphoto/draft   사진으로 X 글 쓰기 · 초안에 붙일 사진 (xphoto.py — 주인 11/17)
  GET  /dashboard/api/xcap/state · img/<번호>-<n>.jpg · POST xcap/{make,skip}   X 커뮤 캡처 글 (xcap.py — 주인 11/17)
  GET  /dashboard/api/xaggro/state · img/<번호>-<n>.jpg · POST xaggro/{make,skip,posted}   X 어그로 후보 (xaggro.py — 주인 11/17)
  GET  /dashboard/api/xengage/state · POST /dashboard/api/xengage/{add,handoff,open,step,draft}   X 반응 연속 모드 (xengage.py — 주인 11/15 · 반자동: 누르기는 주인)
  GET  /dashboard/api/xhelper · GET /dashboard/share · GET /dashboard/x   'X 도우미' 책갈피 코드 · 안드로이드 공유 시트 · 바로 가기 디딤돌 (xstudio.py —
                                        뒤 둘은 로그인 없이: 주소만 넘김)
  GET  /dashboard/api/naver_qr.png      딜봇 네이버 QR 로그인 화면 (logins.qr_png — 주인이 'QR 로그인'을 누른 뒤 2분 동안만, 아니면 404)
  GET  /dashboard/api/deal/hot?n=  ·  GET /dashboard/api/deal/find?q=   (/hot · /find)
  GET  /dashboard/api/stats.html        통계 카드 조각 (폼·스크립트 없음)
  GET  /dashboard/connect/<threads|instagram|instagram_look>   스레드·인스타·데런픽 룩 (다시) 연결 → 302 승인 화면 (같은 사이트에서 연 것만)
  GET  /dashboard/sw.js · /dashboard/static/{app.js,app.css,edit.js,product.js,sched.js,earn.js,xpost.js,lookbook.js,logins.js,accounts.js,sns.js,routine.js,seoires.js,kz.js,kkumi.js,ssalmuk.js,todohub.js,xstudio.js,xtoday.js,xengage.js,xtrend.js,xgo.js,badge-72.png}   앱 파일 (로그인 없이 — 데이터 없음)

상태를 바꾸는 POST 는 모두: 세션마다 다른 X-Dash-Token + Sec-Fetch-Site(same-origin 또는 없음) + Origin(있으면 대시보드 주소만).
응답·기록에 비밀값(토큰·코드·카카오 주소·푸시 주소·CSRF 키)을 넣지 않는다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

from dealbot.dashboard import srvcheck, webapp
from dealbot.dashboard.actions import TEXTS, ActionDesk, Caller, RateWindow
from dealbot.dashboard.auth import client_key
from dealbot.dashboard.blogauto import LB_ID_RE, PIC_FILE_RE
from dealbot.dashboard.login import (
    SESSION_COOKIE,
    SessionCsrf,
    cookie_values,
    session_cookie,
    session_hash,
)
from dealbot.dashboard.uploads import ID_RE as UPLOAD_ID_RE
from dealbot.dashboard.uploads import UploadError, Uploads, max_bytes, media_type
from dealbot.notify import iid as iidmod
from dealbot.notify import webpush
from dealbot.web import page as webapp_page

log = logging.getLogger(__name__)

JT = "application/json; charset=utf-8"
API = "/dashboard/api"
KEYZARD_PREFIX = "/dashboard/keyzard/"  # Blog-Auto tools/keyzard_indexer (127.0.0.1:KEYZARD_PORT)
KEYZARD_PORT = 8110
THUMB_RE = re.compile(r"^[a-z0-9-]{1,64}\.(jpg|webp)$")
PIC_MAX_BYTES = 8_000_000
SEOI_RATE_N = 180  # 이웃 관리 책갈피 손님마다 10분에 (자동 한 번 = 묻기 3~4번 · 12/03 간격 15~35초·건너뜀 5~12초 → 10분 100~120번 안팎 · 예전 120)
# 룩북 릴스 (주인 10/25): /dashboard/lookbook/<id>/video.mp4 · cover.jpg — 이름은 번호에서 정해짐 (붙여 넣은 경로를 그대로 쓰지 않음)
LB_FILE_RE = re.compile(r"^(lb-[0-9]{8}-[0-9]{4})/(video\.mp4|cover\.jpg)$")
LB_FILES = {"video.mp4": ("reels", "{id}.mp4", "video/mp4"), "cover.jpg": ("thumbs", "{id}-c.jpg", "image/jpeg")}
REEL_MAX_BYTES = 80 * 1024 * 1024  # Blog-Auto lookbook_api.VIDEO_MAX 와 같게 (그보다 큰 파일은 Blog-Auto 가 받지 않음)
RANGE_RE = re.compile(r"^bytes=([0-9]{0,15})-([0-9]{0,15})$")
RANGE_CHUNK = 8 * 1024 * 1024  # 끝을 안 정한 조각(bytes=a-)은 이만큼씩 (브라우저가 이어서 다시 부름 — 큰 영상을 한 번에 메모리에 올리지 않게)
APP_FILES = {"app.js": "text/javascript; charset=utf-8", "app.css": "text/css; charset=utf-8", "badge-72.png": "image/png",
             "edit.js": "text/javascript; charset=utf-8",  # edit.js: 사진 고치기·편집기 (10/19, 처음 쓸 때만)
             "product.js": "text/javascript; charset=utf-8",  # product.js: 제품 테스트 (10/21, 처음 열 때만)
             "sched.js": "text/javascript; charset=utf-8",  # sched.js: 일정 화면 (10/21, 처음 열 때만)
             "earn.js": "text/javascript; charset=utf-8",  # earn.js: 통계 탭 제휴 수익 칸 (10/23, 처음 열 때만)
             "thpost.js": "text/javascript; charset=utf-8",  # thpost.js: 스레드 글·예약·댓글·통계 칸 (10/21, threads.js 칸에 붙음)
             "threads.js": "text/javascript; charset=utf-8",  # threads.js: 스레드 화면 (10/21, SNS 탭에서 처음 열 때만)
             "x.js": "text/javascript; charset=utf-8",  # x.js: X 자동 반응·승인함 (10/25, SNS 탭 X 칸을 처음 열 때만)
             "theme.js": "text/javascript; charset=utf-8",  # theme.js: 화면 밝기 단추 (10/24, 머리에서 먼저)
             "xpost.js": "text/javascript; charset=utf-8",  # xpost.js: X(트위터) 초안함·진행률·글감 카드 (10/25, SNS 탭에서 처음 열 때만)
             "lookbook.js": "text/javascript; charset=utf-8",  # lookbook.js: 룩북 릴스 (10/25, SNS 탭에서 처음 열 때만)
             "logins.js": "text/javascript; charset=utf-8",  # logins.js: 연결 탭 '로그인 관리' 칸 (10/26, 셸이 defer 로 — app.js 는 예산 끝)
             "accounts.js": "text/javascript; charset=utf-8",  # accounts.js: 연결 탭 '계정 정리 (구글·인스타)' 접는 칸 (11/15, 셸이 defer 로 — logins.js 는 예산 끝)
             "dashacct.js": "text/javascript; charset=utf-8",  # dashacct.js: 연결 탭 '대시보드 로그인' 접는 칸 (11/16, 셸이 defer 로 — 아이디·비밀번호 보기·바꾸기)
             "sns.js": "text/javascript; charset=utf-8",  # sns.js: SNS 탭 상자 (10/26, SNS 탭을 처음 열 때만)
             "routine.js": "text/javascript; charset=utf-8",  # routine.js: 할 일 탭 '오늘 할 일' 칸 (10/27, 셸이 defer 로 — app.js 는 예산 끝)
             "seoires.js": "text/javascript; charset=utf-8",  # seoires.js: 할 일 탭 블로그 칸 '오늘 자동 결과' 표 (11/15, 셸이 defer 로 — routine.js 는 예산 끝)
             "shorts.js": "text/javascript; charset=utf-8",  # shorts.js: SNS 탭 '올리기' 칸 (11/08, 처음 열 때만 — sns.js 가 meta sb-shorts 로)
             "kz.js": "text/javascript; charset=utf-8",  # kz.js: 키자드 칸 셋 (11/12, 셸이 defer 로 — /dashboard/keyzard/api/… 를 부름)
             "kkumi.js": "text/javascript; charset=utf-8",  # kkumi.js: '꾸미기' 책갈피 원본 (10/27 — 화면은 받지 않음, kkumi.py 가 javascript: 주소로)
             "ssalmuk.js": "text/javascript; charset=utf-8",  # ssalmuk.js: 할 일 탭 '이벤트 참여' 카드·화면 (11/14, 셸이 defer 로)
             "todohub.js": "text/javascript; charset=utf-8",  # todohub.js: 할 일 종류 목록·종류별 화면 (11/14, 셸이 defer 로)
             "xstudio.js": "text/javascript; charset=utf-8",  # xstudio.js: X 글쓰기·답글 도구 (11/14, 셸이 defer 로 — #/sns/xs)
             "xtoday.js": "text/javascript; charset=utf-8",  # xtoday.js: '오늘 X 글' 카드·화면 · 큰 사건 배너 (11/15, 셸이 defer 로 — #/sns/xt)
             "xengage.js": "text/javascript; charset=utf-8",  # xengage.js: X 반응 연속 모드 조종석 (11/15, 셸이 defer 로 — #/sns/xe)
             "xtrend.js": "text/javascript; charset=utf-8",  # xtrend.js: '지금 뜨는 주제' 카드·화면 · 내 주제로 글 쓰기 (11/16, 셸이 defer 로 — #/sns/xr)
             "kwrun.js": "text/javascript; charset=utf-8",
             "xphoto.js": "text/javascript; charset=utf-8",  # xphoto.js: #/sns/xr/w '사진으로 글 쓰기' 칸 (11/17, 셸이 defer 로 — xcap.js 다음)
             "xcap.js": "text/javascript; charset=utf-8",  # xcap.js: SNS 탭 X 칸 '커뮤 캡처 글' 카드 (11/17, 셸이 defer 로 — 오늘 X 글 카드 아래)  # kwrun.js: 키워드 글쓰기 결과 줄 (11/17, 셸이 defer 로 — 인기 키워드·막 뜨는 중 단추 옆)
             "xaggro.js": "text/javascript; charset=utf-8",  # xaggro.js: SNS 탭 X 칸 '어그로 후보' 카드 (11/17, 셸이 defer 로 — 커뮤 캡처 글 카드 아래)
             "jobprep.js": "text/javascript; charset=utf-8", "jobprep.css": "text/css; charset=utf-8",  # 취준 (11/22) 틀 · 데이터 없음
             "jp_jobs.js": "text/javascript; charset=utf-8", "jp_code.js": "text/javascript; charset=utf-8",
             "jp_talk.js": "text/javascript; charset=utf-8", "jp_misc.js": "text/javascript; charset=utf-8",
             "multi.js": "text/javascript; charset=utf-8", "multi.css": "text/css; charset=utf-8",  # 멀티 AI 협업 (11/29) 틀 · 데이터 없음
             "shortcut.js": "text/javascript; charset=utf-8", "shortcut.css": "text/css; charset=utf-8",  # 단축어·작업 다이어트 (11/29) 틀 · 데이터 없음
             "dealreel.js": "text/javascript; charset=utf-8",  # 딜 탭 릴스 만들기 칸 (12/10) — app.js 무접촉
             "aiacct.js": "text/javascript; charset=utf-8",  # 연결 탭 'AI 계정' 칸 (12/19) — app.js 무접촉
             "xgo.js": "text/javascript; charset=utf-8"}  # xgo.js: X 도구 바로 가기 디딤돌 (/dashboard/x — 같은 사이트 안 이동으로 한 번 넘김)
SW_PATH = "/dashboard/sw.js"
ACTION_BODY_MAX = 64 * 1024
PUSH_BODY_MAX = 4096
TEST_BODY_MAX = 1024
STATSCAP_BODY_MAX = 1_500_000  # statscap.BODY_MAX 와 같게
CMTCAP_BODY_MAX = 400_000  # cmtcap.BODY_MAX 와 같게 (댓글 100개 × 600자)
NAVER_ORIGIN_RE = re.compile(r"^https://([a-z0-9-]+\.)*naver\.com$")
ABLY_ORIGIN_RE = re.compile(r"^https://([a-z0-9-]+\.)*a-bly\.com$")
SEOI_ORIGIN_RE = re.compile(r"^https://([a-z0-9-]+\.)*blog\.naver\.com$")  # 이웃 관리 책갈피가 도는 화면만 (seoi.js 의 hostname 확인과 같게)
ABLYRANK_BODY_MAX = 600_000  # ablyrank.BODY_MAX 와 같게
SEOI_BODY_MAX = 60_000  # seoi.BODY_MAX 와 같게
WRITEBM_RATE_N = 90  # 글쓰기 한 번에 책갈피 (손님마다 10분에 — 글 하나에 next·done 두 번 + 코드 한 번)
LABELS = ("Galaxy", "iPhone", "iPad", "컴퓨터", "휴대폰")


def jresp(status: int, obj: Any, headers: dict[str, str] | None = None) -> tuple[int, str, str, dict[str, str]]:
    return status, json.dumps(obj, ensure_ascii=False, separators=(",", ":")), JT, dict(headers or {})


def err(status: int, code: str, text: str | None = None) -> tuple[int, str, str, dict[str, str]]:
    return jresp(status, {"status": "error", "code": code, "text": text or TEXTS.get(code, TEXTS["failed"])})


def device_label(ua: str) -> str:
    """User-Agent → 'Galaxy' · 'iPhone' · 'iPad' · '컴퓨터' (기기 이름 칸)."""
    u = (ua or "").lower()
    if "ipad" in u or ("macintosh" in u and "mobile" in u):
        return "iPad"
    if "iphone" in u:
        return "iPhone"
    if "samsung" in u or "sm-" in u or "galaxy" in u:
        return "Galaxy"
    if "android" in u:
        return "휴대폰"
    return "컴퓨터"


def ssalmuk_show(bot: Any) -> bool:
    """설정 dashboard.ssalmuk.show (주인 11/18 기본 숨김). 설정이 없으면 숨김."""
    d = getattr(getattr(bot, "settings", None), "dashboard", None)
    return bool(getattr(getattr(d, "ssalmuk", None), "show", False))


def boot_json(state: dict[str, Any]) -> str:
    """<script type="application/json" id="boot"> 안에 넣을 글 ('</' 와 꺾쇠를 막아 페이지를 깨지 않게)."""
    raw = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").replace("\u2028", "\\u2028").replace(
        "\u2029", "\\u2029")


class DashApi:
    def __init__(self, dash: Any, bot: Any) -> None:
        self.dash = dash
        self.bot = bot
        self.csrf = SessionCsrf(dash.db)
        self.uploads = Uploads(dash.db, bot.settings.data_dir)
        key = hashlib.sha256(b"ctoken|" + self.csrf._secret()).digest()
        self.state_rate = RateWindow(60, 60.0)
        self.today_rate = RateWindow(30, 60.0)
        self.upload_rate = RateWindow(60, 600.0)
        self.sub_rate = RateWindow(10, 3600.0)
        self.notices_rate = RateWindow(30, 60.0)  # '오늘 온 알림' 칸 (01/01)
        self.like_rate = RateWindow(60, 60.0)  # 좋아요 '눌렀어요' (12/30)
        self.cmtcap_rate = RateWindow(120, 600.0)  # 독자 댓글 (11/27 — 통계 보내기와 같은 한도 · 책갈피는 하루 한 번 블로그 셋)
        self.statscap_rate = RateWindow(120, 600.0)  # 통계 보내기 (손님마다 10분에 120번 — 11/12 한 번 누르면 40개까지)
        self.ablyrank_rate = RateWindow(20, 600.0)  # Ably 랭킹 보내기 (손님마다 10분에 20번)
        self.writebm_rate = RateWindow(WRITEBM_RATE_N, 600.0)
        self.autopub_rate = RateWindow(WRITEBM_RATE_N, 600.0)  # 하루치 한 번에 책갈피 (글 하나에 next·hold·done 세 번쯤)
        self.seoi_rate = RateWindow(SEOI_RATE_N, 600.0)  # 이웃 관리 책갈피 (손님마다 10분에 SEOI_RATE_N 번 — 진짜 간격·상한은 seoi.gate 가 kv 로)
        self.test_rate = RateWindow(5, 600.0)  # /api/push/test 와 /api/action push.test 가 같이 센다
        self.desk = ActionDesk(bot, outbox=bot.actions_out, uploads=self.uploads, key=key, audit=self.audit,
                               facts=self._facts, test_rate=self.test_rate)

    # ---------------------------------------------------------- 누가
    def caller(self, headers: dict[str, str]) -> tuple[Caller, str, str | None]:
        """(Caller, CSRF 를 셀 이름, 세션 쿠키 값). 세션 쿠키가 먼저, 없으면 기본 인증 ('basic:' + 지문)."""
        token = self.dash.sessions.first_valid(cookie_values(headers, SESSION_COOKIE))
        client8 = hashlib.sha256(client_key(headers).encode()).hexdigest()[:8]
        if token is not None:
            h = session_hash(token)
            return Caller(session=h[:8], client8=client8), h, token
        return Caller(session="basic", client8=client8), "basic:" + self.dash.sessions.fingerprint, None

    def csrf_token(self, headers: dict[str, str]) -> str:
        return self.csrf.token(self.caller(headers)[1])

    def allowed_origins(self) -> set[str]:
        s = self.bot.settings
        out = {s.dashboard.public_url.rstrip("/")}
        for host in s.secrets.served_hosts:
            out.add(f"https://{host}")
        return out

    def same_site(self, headers: dict[str, str]) -> bool:
        site = (headers.get("sec-fetch-site") or "").strip().lower()
        if site not in ("", "same-origin"):
            return False
        origin = (headers.get("origin") or "").strip().rstrip("/")
        return not origin or origin in self.allowed_origins()

    def guard(self, headers: dict[str, str]) -> tuple[Caller, str] | tuple[int, str, str, dict[str, str]]:
        """POST 앞 확인: 같은 사이트 + X-Dash-Token. 통과하면 (Caller, ident)."""
        if not self.same_site(headers):
            return err(403, "cross_site", "다른 곳에서 보낸 요청은 받지 않아요")
        caller, ident, _tok = self.caller(headers)
        if not self.csrf.check(ident, headers.get("x-dash-token")):
            return err(403, "csrf", "화면이 오래됐어요 — 다시 불러올게요")
        return caller, ident

    def audit(self, *, session8: str, client8: str, action: str, target: str, args: dict[str, Any], code: str,
              action_id: str | None) -> None:
        with self.dash.db._lock:
            self.dash.db._conn.execute(
                "INSERT INTO dash_audit (ts, session8, client8, action, target, args_redacted, result_code, action_id) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (time.time(), session8[:8], client8[:8], action[:40], target[:64], json.dumps(args, ensure_ascii=False)[:2000],
                 code[:40], action_id))

    def _facts(self, target: str) -> dict[str, Any]:
        post = iidmod.post_of(target)
        if post is None or self.bot.dash_state is None:
            return {}
        export = self.bot.dash_state._export()
        for p in (getattr(export, "v2", None) or {}).get("posts", {}).get(post[0], []):
            if p["pid"] == post[1]:
                return {"owner_edited": bool(p.get("owner_edited"))}
        return {}

    # ---------------------------------------------------------- 등록
    def register(self, web: Any) -> None:
        web.route(f"{API}/state", self.state, with_headers=True)
        web.route_prefix(f"{API}/item/", self.item, with_headers=True)
        web.route_json(f"{API}/action", self.action, max_body=ACTION_BODY_MAX)
        web.route(f"{API}/actions", self.actions, with_headers=True)
        web.route(f"{API}/today", self.today, with_headers=True)
        web.route_stream(f"{API}/upload", self.upload, max_body=lambda h: max_bytes((h.get("x-upload-kind") or "").strip()),
                         tmp_path=self.uploads.tmp_path)
        web.route_prefix("/dashboard/upload/", self.upload_thumb)
        web.route_prefix("/dashboard/thumb/", self.blog_thumb)
        web.route_prefix("/dashboard/pic/", self.blog_pic)
        web.route_prefix("/dashboard/lookbook/", self.blog_lookbook, with_headers=True)
        web.route_json(f"{API}/push/subscribe", self.push_subscribe, max_body=PUSH_BODY_MAX)
        web.route_json(f"{API}/push/unsubscribe", self.push_unsubscribe, max_body=PUSH_BODY_MAX)
        web.route_json(f"{API}/push/test", self.push_test, max_body=TEST_BODY_MAX)
        web.route(f"{API}/push/key", self.push_key)
        web.route_prefix(f"{API}/digest/", self.digest)
        web.route(f"{API}/xplan", self.xplan)
        web.route(f"{API}/lbtrial", self.lbtrial)
        web.route(f"{API}/lbcands", self.lbcands)
        web.route(f"{API}/logins", self.logins)
        web.route(f"{API}/accounts", self.accounts)
        web.route(f"{API}/routine", self.routine)
        web.route(f"{API}/uploads", self.uploads_plan)
        web.route(f"{API}/notices_today", self.notices_today, with_headers=True)  # 오늘 온 알림 (01/01 — notices.py · 읽기만)
        web.route(f"{API}/shorts_todo", self.shorts_todo)  # 영상 올린 뒤 할 일 (12/30 — shtodo.py · 고정 주소 하나만 읽기)
        web.route(f"{API}/shorts_todo/thumb", self.shorts_todo_thumb)
        web.route_json(f"{API}/shorts_todo/like_done", self.shorts_todo_like_done, max_body=512)  # 좋아요 누를 댓글 '눌렀어요' (12/30 — kv)
        web.route(f"{API}/kkumi", self.kkumi)
        web.route(f"{API}/kkumi_api", self.kkumi_api)  # 에디터 길(하루치 v20) 켜기·끄기 화면 (주인 12/26 밤 — 사파리에서 주소로 · kkumi.switch_page)
        web.route_post(f"{API}/kkumi_api", self.kkumi_api_set, max_body=200)
        web.route(f"{API}/statscap", self.statscap)
        web.route_post(f"{API}/stats_capture", self.stats_capture, max_body=STATSCAP_BODY_MAX, with_headers=True, cross_site=True)
        web.route_post(f"{API}/comments_capture", self.comments_capture, max_body=CMTCAP_BODY_MAX, with_headers=True, cross_site=True)
        web.route(f"{API}/ablyrank", self.ablyrank)
        web.route_post(f"{API}/ably_rank_capture", self.ably_rank_capture, max_body=ABLYRANK_BODY_MAX, with_headers=True, cross_site=True)
        web.route(f"{API}/seoi", self.seoi)
        web.route(f"{API}/one", self.one)
        web.route_post(f"{API}/seoi_act", self.seoi_act, max_body=SEOI_BODY_MAX, with_headers=True, cross_site=True)
        web.route(f"{API}/naver_qr.png", self.naver_qr)
        web.route(f"{API}/writebm", self.writebm)
        web.route_post(f"{API}/write_act", self.write_act, max_body=4000, with_headers=True, cross_site=True)
        web.route(f"{API}/autopub", self.autopub)
        web.route(f"{API}/dayall", self.dayall)
        web.route_post(f"{API}/autopub_act", self.autopub_act, max_body=24000, with_headers=True, cross_site=True)
        web.route(f"{API}/deal/hot", self.deal_hot)
        web.route(f"{API}/deal/find", self.deal_find)
        web.route(f"{API}/stats.html", self.stats_html)
        web.route_prefix("/dashboard/go/", self.go)
        from dealbot.dashboard import remote_login, ssalmuk, xstudio

        # 이벤트 참여 (쌀먹, 주인 11/14) — push·commands·ack 는 로그인 없이 X-Ssalmuk-Key 로만 · state·act·key·rotate 는 로그인 아래
        self.ssalmuk = ssalmuk.register(web, self)
        # X 글쓰기·답글 도구 (주인 11/14) — 모두 로그인 아래 · POST 는 guard (같은 사이트 + X-Dash-Token) · 서버는 초안만, 올리기는 주인 손
        self.xstudio = xstudio.register(web, self)
        # 오늘 X 글 · 큰 사건 바로 알림 (주인 11/15) — 초안은 xstudio 와 같은 길로만 (Opus 까지) · scheduler 1분 일이 tick
        from dealbot.dashboard import xtoday

        self.xtoday = xtoday.register(web, self, self.xstudio)
        # X 반응 연속 모드 (주인 11/15) — 같은 틀 · 글을 차례로 보여 주기만, ♥·리포스트·게시는 주인이 X 에서 직접
        from dealbot.dashboard import xengage

        self.xengage = xengage.register(web, self, self.xstudio)
        self.xtoday.engage = self.xengage  # '오늘 X 글' 체크리스트의 '오늘 반응 할 것' 줄 (주인 11/16)
        # 지금 뜨는 주제 · 내 주제로 글 쓰기 (주인 11/16) — 공개 출처만 · 초안은 xstudio 와 같은 길 · ✓ 는 오늘 X 체크리스트(xtoday)에
        from dealbot.dashboard import xtrend

        self.xtrend = xtrend.register(web, self, self.xstudio, self.xtoday)
        # 키워드로 글 쓰기 결과 줄 (주인 11/17 — '눌렀는데 글이 안 써짐': 단추 옆에 진행·완료·못 쓴 까닭) — 읽기만 · kwrun.js
        from dealbot.dashboard import kwrun

        kwrun.register(web, self)
        # X 커뮤 캡처 글 (주인 11/17) — 공개 커뮤니티 인기 글 본문 캡처 + 한 줄 초안 · ✓ 는 오늘 X 체크리스트(xtoday)에 · scheduler 1분 일이 tick
        from dealbot.dashboard import xcap

        self.xcap = xcap.register(web, self, self.xstudio, self.xtoday)
        # 사진으로 X 글 쓰기 · 초안에 붙일 사진 (주인 11/17) — 업로드는 기존 길 · 모자이크본만 남김 · 초안은 xtrend '내 초안'에 · 기사 사진은 xtoday 카드에
        from dealbot.dashboard import xphoto

        self.xphoto = xphoto.register(web, self, self.xstudio, self.xtoday, self.xtrend)
        # X 어그로 후보 (주인 11/17) — xcap 과 같은 출처·캡처(가림) 길 · 속도 점수로 고름 · 초안은 xstudio 길 · ✓ 는 오늘 X 체크리스트에 · scheduler 1분 일이 tick
        from dealbot.dashboard import xaggro

        self.xaggro = xaggro.register(web, self, self.xstudio, self.xtoday, self.xcap, self.xtrend)

        # 대시보드 로그인 보기·바꾸기 (주인 11/16) — 로그인 아래 · POST 는 guard + 로그인 세션만 · 값은 데이터 폴더 파일 (.env 는 그대로)
        from dealbot.dashboard import dashacct

        dashacct.register(web, self)
        # 취준 탭 (주인 11/22 — dashboard/jobprep/ · docs/jobprep_plan.md) — /dashboard/jobprep/ · /dashboard/api/jobprep/… 모두 로그인 아래
        from dealbot.dashboard import jobprep

        self.jobprep = jobprep.register(web, self)
        # 멀티 AI 협업 (주인 11/29 — dashboard/multi.py) — /dashboard/multi/ · /dashboard/api/multi/… 모두 로그인 아래
        from dealbot.dashboard import multi

        self.multi = multi.register(web, self)
        # 단축어·작업 다이어트·사후검수 스냅샷 (주인 11/29 — dashboard/shortcut.py)
        from dealbot.dashboard import shortcut

        self.shortcut = shortcut.register(web, self)
        # 대표 시안 미리보기 화면 (주인 12/23 — dashboard/coverprev.py · /dashboard/cover_preview/ · 로그인 아래 · app.js 무접촉)
        from dealbot.dashboard import coverprev

        self.coverprev = coverprev.register(web, self)
        # 딜 탭 '릴스 만들기' (주인 12/10 결정 — dashboard/dealreel.py · @oneul_hot_deal)
        from dealbot.dashboard import dealreel

        self.dealreel = dealreel.register(web, self)
        # 연결 탭 'AI 계정' 칸 (주인 12/19 16:38 — dashboard/aiacct.py) — 파일 읽기만 · 로그인·명령 실행 없음 · 손 입력은 kv
        from dealbot.dashboard import aiacct

        self.aiacct = aiacct.register(web, self)

        # 원격 로그인 화면 (주인 10/23): 대시보드 로그인 뒤, 세션이 살아 있을 때만 127.0.0.1:6080(websockify)로 잇는다
        web.route_tunnel(remote_login.PREFIX, lambda: remote_login.port(self.bot.db))
        # 키자드 등록 도우미·룩북 수집·코디 트렌드 화면 (주인 11/11): Blog-Auto 데몬이 127.0.0.1:8110 에 띄움 (blogauto/keyzard_tool.py).
        # 대시보드 로그인을 그대로 쓴다 — 화면 자체 비밀번호 없음. 버튼(POST·DELETE)은 같은 사이트에서 온 것만.
        # '모두 등록'·'지금 수집'은 몇 분 걸림 → 답을 15분까지 기다림 (11/12 대시보드 안 키자드 칸 — kz.js)
        web.route_tunnel(KEYZARD_PREFIX, lambda: KEYZARD_PORT, methods=("GET", "POST", "DELETE"), wait_s=900)
        web.route_prefix("/dashboard/connect/", self.connect, with_headers=True)
        web.route(SW_PATH, self.sw)
        for name in APP_FILES:
            web.route(webapp.STATIC_PREFIX + name, self._app_file(name))

    @staticmethod
    def public_paths() -> list[str]:
        """로그인 없이 여는 앱 파일 (데이터 없음)."""
        from dealbot.dashboard.shortcut import PUBLIC_PATHS as SHORTCUT_PUBLIC
        from dealbot.dashboard.ssalmuk import PUBLIC_PATHS as SSALMUK_PUBLIC
        from dealbot.dashboard.xstudio import PUBLIC_PATHS as XSTUDIO_PUBLIC

        return [SW_PATH, *(webapp.STATIC_PREFIX + n for n in APP_FILES), f"{API}/stats_capture", f"{API}/comments_capture",
                f"{API}/ably_rank_capture", f"{API}/seoi_act",  # stats_capture·ably_rank_capture·seoi_act: 열쇠로 직접 확인
                f"{API}/write_act",  # 글쓰기 한 번에 책갈피: 열쇠로 직접 확인
                f"{API}/autopub_act",  # 하루치 한 번에 책갈피: 열쇠로 직접 확인
                *SHORTCUT_PUBLIC,  # 단축어 다이어트 확인·발행 글 사후검수 스냅샷: HMAC 열쇠로 직접 확인
                *SSALMUK_PUBLIC,  # 이벤트 참여 push·commands·ack: X-Ssalmuk-Key 로 직접 확인
                *XSTUDIO_PUBLIC]  # X 도구 바로 가기 디딤돌·공유 시트: 주소만 넘김 (데이터 없음 — 그다음 화면은 로그인 아래)

    # ---------------------------------------------------------- 화면
    def state_body(self, headers: dict[str, str]) -> dict[str, Any]:
        caller, ident, _tok = self.caller(headers)
        body = self.bot.dash_state.state(session=caller.session, csrf=self.csrf.token(ident), logout_t=self.dash.form_token)
        # 이벤트 참여 화면 스위치 (주인 11/18 숨김 — 설정 dashboard.ssalmuk.show · ssalmuk.js·todohub.js 가 boot 에서 읽음 · API 는 그대로)
        body["ssalmuk"] = {"show": ssalmuk_show(self.bot)}
        return body

    def renew_headers(self, headers: dict[str, str]) -> dict[str, str]:
        """세션이 7일 안에 끝나면 30일로 늘리고 쿠키도 다시."""
        _c, _i, token = self.caller(headers)
        if token is not None and self.dash.sessions.renew(token):
            return {"Set-Cookie": session_cookie(token)}
        return {}

    async def state(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        caller, _ident, _tok = self.caller(headers)
        if not self.state_rate.hit(caller.session):
            return err(429, "rate")
        body = self.state_body(headers)
        etag = self.bot.dash_state.etag(body)
        extra = {"ETag": f'"{etag}"', "Cache-Control": "no-cache", **self.renew_headers(headers)}
        body["etag"] = etag
        if (headers.get("if-none-match") or "").strip().strip('"') == etag:
            return 304, b"", JT, extra
        return jresp(200, body, extra)

    async def item(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        iid = query.get("path", "")
        if not iidmod.ok(iid):
            return err(404, "not_found")
        if iidmod.digest_of(iid) is not None and self.bot.router is not None:
            d = self.bot.router.store.digest(iid)
            return jresp(200, d) if d else err(404, "not_found")
        it = self.bot.dash_state.item(iid)
        return jresp(200, it) if it is not None else err(404, "not_found", "이미 처리됐어요")

    async def action(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        status, obj = await self.desk.run(body, caller)
        return jresp(status, obj)

    async def actions(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        ids = [x for x in (query.get("ids") or "").split(",") if re.fullmatch(r"a_[0-9a-z]{26}", x)][:20]
        try:
            self.bot.actions_out.ingest()  # 고를 때마다 결과를 먼저 읽는다
        except Exception as e:  # noqa: BLE001
            log.warning("dashboard actions ingest failed: %s", e)
        from dealbot.bridge.actions_out import TERMINAL, status_of

        out = []
        for aid in ids:
            row = self.bot.actions_out.store.get(aid)
            if row is None:
                continue
            st = status_of(row)
            if row["action"] == "blog.server_check" and (row["status"] in TERMINAL or row["status"] == "unknown"):
                st = await asyncio.to_thread(srvcheck.finish, self.bot, st)  # 딜봇 쪽 점검을 합쳐 한 시트로
            if row["action"] == "blog.kakao_auth_url" and row["status"] == "ok":
                url = self.bot.actions_out.take_url(aid)
                if url:
                    st["url"] = url  # 한 번만 (저장하지 않음)
            out.append(st)
        return jresp(200, {"actions": out}, {"Cache-Control": "no-store"})

    async def today(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        """오늘 한 일 (주인 10/18) — 로그인(guard_prefix) 아래, 읽기만이라 state 처럼 CSRF 없이."""
        from dealbot.dashboard.today import TodayView

        caller, _ident, _tok = self.caller(headers)
        if not self.today_rate.hit(caller.session):
            return err(429, "rate")
        try:
            self.bot.actions_out.ingest()  # Blog-Auto 결과를 먼저 읽는다 (진행 중 → 완료)
        except Exception as e:  # noqa: BLE001
            log.warning("dashboard today ingest failed: %s", e)
        back = 1 if query.get("day") == "yesterday" else 0
        return jresp(200, TodayView(self.bot).view(now=time.time(), back=back), {"Cache-Control": "no-store"})

    # ---------------------------------------------------------- 파일
    async def upload(self, query: dict[str, str], headers: dict[str, str], path: Path) -> Any:
        try:
            g = self.guard(headers)
            if len(g) == 4:
                return g
            caller, _ident = g  # type: ignore[misc]
            if not self.upload_rate.hit(caller.session):
                return err(429, "rate")
            kind = (headers.get("x-upload-kind") or "").strip()
            ctype = media_type(headers)
            try:
                got = await asyncio.to_thread(self.uploads.process, path, kind=kind, ctype=ctype, session=caller.session)
            except UploadError as e:
                self.audit(session8=caller.session, client8=caller.client8, action="upload", target="", args={"kind": kind},
                           code=e.code, action_id=None)
                return err(415 if e.code == "bad_type" else 413 if e.code == "too_big" else 400, "bad_upload", e.text)
            self.audit(session8=caller.session, client8=caller.client8, action="upload", target="", args={"kind": kind},
                       code="done", action_id=None)
            return jresp(200, got)
        finally:
            if path.exists():
                path.unlink(missing_ok=True)

    @staticmethod
    def _file(path: Path | None, ctype: str) -> Any:
        if path is None:
            return 404, "없는 파일", "text/plain; charset=utf-8", {"X-Content-Type-Options": "nosniff"}
        return 200, path.read_bytes(), ctype, {"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"}

    async def upload_thumb(self, query: dict[str, str]) -> Any:
        rest = query.get("path", "")
        uid, _, tail = rest.partition("/")
        if tail != "thumb" or not UPLOAD_ID_RE.match(uid):
            return self._file(None, "")
        return self._file(self.uploads.thumb_path(uid), "image/jpeg")

    def _blog_view(self, sub: str, name: str) -> Path | None:
        """blog_view/<sub>/<이름> — 그 폴더 바로 아래의 진짜 파일만 (바로가기·밖으로 나가는 이름은 None)."""
        base = (Path(self.bot.settings.data_dir) / "blog_view" / sub).resolve()
        p = base / name
        try:
            return p if p.is_file() and not p.is_symlink() and p.resolve().parent == base else None
        except OSError:
            return None

    async def blog_thumb(self, query: dict[str, str]) -> Any:
        name = query.get("path", "")
        if not THUMB_RE.match(name):
            return self._file(None, "")
        return self._file(self._blog_view("thumbs", name), "image/webp" if name.endswith(".webp") else "image/jpeg")

    async def blog_pic(self, query: dict[str, str]) -> Any:
        """후보 사진 원본 (로그인 아래 · 이름 규칙 PIC_FILE_RE · 개인 캐시). 크면 휴대폰이 받는 데 오래 걸려 8MB 까지."""
        name = query.get("path", "")
        p = self._blog_view("pics", name) if PIC_FILE_RE.match(name) else None
        try:
            if p is not None and p.stat().st_size > PIC_MAX_BYTES:
                p = None
        except OSError:
            p = None
        ext = name.rsplit(".", 1)[-1]
        return self._file(p, {"png": "image/png", "webp": "image/webp"}.get(ext, "image/jpeg"))

    def _lookbook_file(self, jid: str, name: str) -> Path | None:
        """룩북 릴스 파일 하나: Blog-Auto 가 대시보드용으로 둔 blog_view 사본 먼저, 없으면 Blog-Auto var/lookbook/<id>/<이름>
        (활동 기록 파일 var/metrics/blogauto.json 옆 — 그 폴더 바로 아래의 진짜 파일만, 바로가기 안 됨). 크기 상한을 넘으면 None."""
        sub, view, _ctype = LB_FILES[name]
        p = self._blog_view(sub, view.format(id=jid))
        if p is None:
            try:
                base = (Path(self.bot.settings.dashboard.blogauto_metrics_path).expanduser().parent.parent / "lookbook").resolve()
                q = base / jid / name
                p = q if q.is_file() and not q.is_symlink() and q.resolve() == q else None
            except (OSError, ValueError):
                p = None
        try:
            return p if p is not None and p.stat().st_size <= (REEL_MAX_BYTES if name == "video.mp4" else PIC_MAX_BYTES) else None
        except OSError:
            return None

    @staticmethod
    def _byte_range(raw: str | None, size: int) -> tuple[int, int] | str | None:
        """Range 머리 하나 (bytes=a-b · a- · -n) → (처음, 끝 포함). 없거나 모르는 모양·여러 조각이면 None (전체 200),
        파일 밖이면 'bad' (416)."""
        m = RANGE_RE.match((raw or "").strip().lower())
        if m is None or (not m.group(1) and not m.group(2)):
            return None
        if not m.group(1):  # 끝에서 n 바이트
            n = int(m.group(2))
            return (max(0, size - n), size - 1) if n > 0 and size > 0 else "bad"
        start = int(m.group(1))
        end = min(int(m.group(2)), size - 1) if m.group(2) else min(size - 1, start + RANGE_CHUNK - 1)
        return (start, end) if start < size and start <= end else "bad"

    async def blog_lookbook(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        """룩북 릴스 영상·표지 (로그인 아래 · 개인 캐시). 영상은 Range 를 받아 206 으로 조각만 읽어 보낸다 (아이폰 <video> 는 조각으로만 받음)."""
        m = LB_FILE_RE.match(query.get("path", ""))
        p = self._lookbook_file(m.group(1), m.group(2)) if m and LB_ID_RE.match(m.group(1)) else None
        if p is None or m is None:
            return self._file(None, "")
        ctype = LB_FILES[m.group(2)][2]
        size = p.stat().st_size
        head = {"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes"}
        rng = self._byte_range(headers.get("range"), size)
        if rng == "bad":
            return 416, b"", "text/plain; charset=utf-8", {**head, "Content-Range": f"bytes */{size}"}

        def read(start: int, n: int) -> bytes:
            with p.open("rb") as f:
                f.seek(start)
                return f.read(n)

        if rng is None:
            return 200, await asyncio.to_thread(read, 0, size), ctype, head
        start, end = rng  # type: ignore[misc]
        return 206, await asyncio.to_thread(read, start, end - start + 1), ctype, {**head, "Content-Range": f"bytes {start}-{end}/{size}"}

    # ---------------------------------------------------------- 푸시
    async def push_key(self, query: dict[str, str]) -> Any:
        router = self.bot.router
        key = router.public_key if router is not None else None
        return jresp(200, {"key": key}) if key else err(503, "off", "알림 키가 없어요")

    async def push_subscribe(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        router = self.bot.router
        if router is None:
            return err(503, "off")
        if not self.sub_rate.hit(caller.session):
            return err(429, "rate")
        endpoint = body.get("endpoint")
        keys = body.get("keys") if isinstance(body.get("keys"), dict) else {}
        p256dh, auth = keys.get("p256dh"), keys.get("auth")
        if webpush.endpoint_problem(endpoint) is not None:
            self.audit(session8=caller.session, client8=caller.client8, action="push.subscribe", target="", args={},
                       code="bad_endpoint", action_id=None)
            return err(400, "bad_endpoint", "이 브라우저의 알림 주소는 받을 수 없어요")
        try:
            from cryptography.hazmat.primitives.asymmetric import ec

            from dealbot.notify.vapid import b64u_decode

            point = b64u_decode(str(p256dh))
            ok = len(point) == 65 and point[0] == 0x04 and len(b64u_decode(str(auth))) == 16
            if ok:  # P-256 위의 점인지 (아니면 보낼 때마다 암호화가 깨진다)
                ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)
        except (ValueError, TypeError):
            ok = False
        if not ok:
            return err(400, "bad_args")
        label = body.get("label") if body.get("label") in LABELS else device_label(headers.get("user-agent") or "")
        sid = router.store.add_sub(endpoint=str(endpoint), endpoint_hash=webpush.endpoint_hash(str(endpoint)), p256dh=str(p256dh),
                                   auth=str(auth), label=label, session=caller.session, now=time.time())
        self.audit(session8=caller.session, client8=caller.client8, action="push.subscribe", target=sid, args={"label": label},
                   code="done", action_id=None)
        log.info("web push: 기기 등록 (%s, %s)", label, webpush.log_name(str(endpoint)))
        return jresp(200, {"id": sid})

    async def push_unsubscribe(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        router = self.bot.router
        if router is None:
            return err(503, "off")
        sub = None
        if isinstance(body.get("id"), str):
            sub = router.store.sub(body["id"])
        elif isinstance(body.get("endpoint"), str):
            sub = router.store.sub_by_hash(webpush.endpoint_hash(body["endpoint"]))
        if sub is None:
            return jresp(200, {"status": "ok", "code": "done"})
        if sub.get("session") != caller.session:  # 다른 기기 → 확인 창 (★)
            if body.get("ctoken") is None:
                tok = self.desk.tokens.issue(caller.session, "push.unsubscribe", {"id": sub["id"]})
                return jresp(409, {"status": "confirm", "ctoken": tok, "title": f"{sub.get('label') or '그 기기'} 알림을 끌까요?",
                                   "body": "그 기기에는 알림이 더 가지 않아요.", "ok": "끄기", "danger": False})
            if not self.desk.tokens.check(body.get("ctoken"), caller.session, "push.unsubscribe", {"id": sub["id"]}):
                return err(409, "confirm_expired")
        router.store.drop_sub(sub["id"])
        self.audit(session8=caller.session, client8=caller.client8, action="push.unsubscribe", target=sub["id"], args={},
                   code="done", action_id=None)
        return jresp(200, {"status": "ok", "code": "done"})

    async def push_test(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        g = self.guard(headers)
        if len(g) == 4:
            return g
        caller, _ident = g  # type: ignore[misc]
        router = self.bot.router
        if router is None:
            return err(503, "off")
        if not self.test_rate.hit(caller.session):
            return err(429, "rate")
        got = await router.push_test()
        self.audit(session8=caller.session, client8=caller.client8, action="push.test", target="", args={},
                   code="pushed" if got["sent"] else ("no_device" if got.get("kakao") else "failed"), action_id=None)
        return jresp(200, got)

    # ---------------------------------------------------------- 그 밖
    async def digest(self, query: dict[str, str]) -> Any:
        did = query.get("path", "")
        router = self.bot.router
        d = router.store.digest(did) if router is not None and iidmod.digest_of(did) else None
        if d is None:
            return err(404, "not_found")
        return jresp(200, {"id": d["id"], "title": d["title"], "at": d["at"], "sections": d["sections"]})

    async def xplan(self, query: dict[str, str]) -> Any:
        plan = self.bot.dash_state.xplan()
        return jresp(200, plan, {"Cache-Control": "no-store"}) if plan else err(404, "not_found", "2주 계획이 아직 없어요")

    async def lbtrial(self, query: dict[str, str]) -> Any:
        return jresp(200, self.bot.dash_state.lbtrial(), {"Cache-Control": "no-store"})

    async def lbcands(self, query: dict[str, str]) -> Any:
        c = self.bot.dash_state.lbcands()
        return jresp(200, c, {"Cache-Control": "no-store"}) if c else err(404, "not_found", "룩북 상품 후보가 아직 없어요")

    async def logins(self, query: dict[str, str]) -> Any:
        """로그인 관리 칸 (주인 10/26) — 상태를 읽기만 (사이트를 열지 않음). 원격 화면 주소(이번 비밀번호)가 들어 있어 저장하지 않게."""
        from dealbot.dashboard import logins

        return jresp(200, logins.view(self.bot), {"Cache-Control": "no-store"})  # 할 일 줄(remote_login.item)처럼 같은 흐름에서 (짧게 읽기만)

    async def accounts(self, query: dict[str, str]) -> Any:
        """계정 정리 표 (주인 11/15) — 어느 계정을 어디에 쓰는지 상수 표 (쓰임만 · 주소·비밀 없음 · 아무것도 읽거나 열지 않음)."""
        from dealbot.dashboard import accounts_map

        # '⑤ 쌀먹 전용 구글' 줄은 이벤트 참여 화면과 같은 스위치 (주인 11/18 숨김 · dashboard.ssalmuk.show)
        return jresp(200, accounts_map.view(ssalmuk_show(self.bot)), {"Cache-Control": "no-cache"})

    async def routine(self, query: dict[str, str]) -> Any:
        """오늘 할 일 칸 (주인 10/27) — 블로그 프로그램 목록 + 그날 체크 (읽기만, 사이트를 열지 않음)."""
        from dealbot.dashboard import kkumi, routine

        rv = routine.view(self.bot)
        try:  # '본문 복사' + 꾸미기: 주인이 지금 판을 '설치했어요' 하기 전에는 새 표시(큰 따옴표 소제목·긴 선) 없이 (12/23 검수 — 옛 판은 못 알아봄)
            if kkumi.is_new(self.bot.db):
                rv = kkumi.plain_view(rv)
        except Exception as e:  # noqa: BLE001 — 못 봐도 목록은 그대로
            log.warning("routine: kkumi marks check failed: %s", type(e).__name__)
        return jresp(200, rv, {"Cache-Control": "no-store"})

    async def uploads_plan(self, query: dict[str, str]) -> Any:
        """올리기 할 일 (주인 11/08) — 쇼츠 서버 일정(10분마다 읽어 둔 것) + 체크 (읽기만, 쇼츠 서버에 쓰지 않음)."""
        return jresp(200, self.bot.dash_state.uploads(), {"Cache-Control": "no-store"})

    async def notices_today(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        """오늘 온 알림 (주인 01/01) — 그날 기기로 간 푸시·주인 알림을 분야별로 (읽기만 · 로그인 아래 · day 는 7일 안)."""
        from dealbot.dashboard import notices

        caller, _ident, _tok = self.caller(headers)
        if not self.notices_rate.hit(caller.session):
            return err(429, "rate")
        try:
            v = await notices.view(self.bot, str((query or {}).get("day") or "") or None)
        except ValueError:
            return err(400, "bad_day", "날짜는 오늘부터 7일 전까지만 볼 수 있어요")
        return jresp(200, v, {"Cache-Control": "no-store"})

    async def shorts_todo(self, query: dict[str, str]) -> Any:
        """영상 올린 뒤 할 일 (주인 12/30) — 쇼츠 총괄 목록 link/state.json 을 고정 주소로 읽어 거른 것 (쿼리는 안 씀 · 쇼츠 서버에 쓰지 않음)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import shtodo

        v = await shtodo.view(ZoneInfo(self.bot.settings.app.timezone))
        return jresp(200, shtodo.with_likes(self.bot.db, v), {"Cache-Control": "no-store"})

    async def shorts_todo_like_done(self, body: dict[str, Any], headers: dict[str, str]) -> Any:
        """좋아요 누를 댓글 '눌렀어요' {id} (쇼츠 총괄 6 12/30) → 대시보드 kv (같은 사이트 + X-Dash-Token · id 모양만 · 최근 500개)."""
        from dealbot.dashboard import shtodo

        g = self.guard(headers)
        if len(g) == 4:
            return g
        caller = g[0]  # type: ignore[index]
        if not self.like_rate.hit(caller.session):
            return err(429, "rate", "너무 자주 눌렀어요 — 잠시 뒤 다시")
        vid = body.get("id")
        ok = shtodo.like_done(self.bot.db, vid)
        self.audit(session8=caller.session, client8=caller.client8, action="shorts_todo.like_done", target=vid[:64] if ok else "", args={},
                   code="done" if ok else "bad_args", action_id=None)
        if not ok:
            return err(400, "bad_args", "잘못된 id 예요")
        return jresp(200, {"status": "ok"}, {"Cache-Control": "no-store"})

    async def shorts_todo_thumb(self, query: dict[str, str]) -> Any:
        """그 목록 영상의 썸네일만 같은 출처로 (CSP img-src 'self') — id 만 받고 주소는 받지 않음."""
        from dealbot.dashboard import shtodo

        vid = str((query or {}).get("id") or "")
        got = await shtodo.thumb(vid) if shtodo.ID_RE.fullmatch(vid) else None
        if got is None:
            return err(404, "not_found", "썸네일이 없어요")
        return 200, got[0], got[1], {"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"}

    async def kkumi(self, query: dict[str, str]) -> Any:
        """'꾸미기' 책갈피 코드 (주인 10/27 — 네이버 글쓰기에 붙여 넣은 글의 링크 카드를 주인 아이패드에서 만듦 · 바깥 요청 없는 코드)."""
        from dealbot.dashboard import kkumi

        return jresp(200, kkumi.view(self.bot.db), {"Cache-Control": "no-cache"})

    async def kkumi_api(self, query: dict[str, str]) -> Any:
        """에디터 길 켜기·끄기 화면 (주인 12/26 밤 — 로그인 아래 · 바꾸기는 같은 주소로 POST)."""
        from dealbot.dashboard import kkumi

        return 200, kkumi.switch_page(self.bot.db), "text/html; charset=utf-8", {"Cache-Control": "no-store"}

    async def kkumi_api_set(self, form: dict[str, str]) -> Any:
        """{on: "1"|"0"} → kv kkumi_api (그 밖의 값은 400)."""
        from dealbot.dashboard import kkumi

        on = str(form.get("on") or "")
        if not kkumi.switch(self.bot.db, on):
            return 400, webapp_page("잘못된 값", "켜기(1)·끄기(0)만 받아요.", back=kkumi.SWITCH_PATH), "text/html; charset=utf-8", {}
        return 200, kkumi.switch_page(self.bot.db, on), "text/html; charset=utf-8", {"Cache-Control": "no-store"}

    async def statscap(self, query: dict[str, str]) -> Any:
        """'통계 보내기' 책갈피 코드 (주인 11/11 — 열쇠가 들어 있어 로그인 아래에서만 · 캐시 안 함)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import statscap

        try:
            return jresp(200, statscap.view(self.bot.db, self.bot.settings.dashboard.public_url, tz=ZoneInfo(self.bot.settings.app.timezone)), {"Cache-Control": "no-store"})
        except ValueError:
            return err(503, "failed", "대시보드 공개 주소가 이상해요")

    async def stats_capture(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """책갈피가 보낸 통계 (주인 11/11). 열쇠·크기·하루 개수 확인 → 저장 → {ok, label}. 응답 CORS 는 네이버 화면에만."""
        import html as _html
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import statscap

        origin = (headers.get("origin") or "").strip().rstrip("/")
        cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if NAVER_ORIGIN_RE.match(origin) else {"Vary": "Origin"}
        as_page = form.get("via") == "form"

        def answer(status: int, obj: dict[str, Any]) -> Any:
            if as_page:
                title = f"통계 보냄 ✓ ({obj['label']})" if obj.get("ok") else "통계 보내기 — 받지 않았어요"
                body = "뒤로 가기를 눌러 통계 화면으로 돌아가요." if obj.get("ok") else _html.escape(str(obj.get("text") or ""))
                return status, webapp_page(title, body), "text/html; charset=utf-8", {}
            return jresp(status, obj, cors)

        if not self.statscap_rate.hit(client_key(headers)):
            statscap.note_fail(self.bot.db, "rate", form.get("u"))
            return answer(429, {"ok": False, "code": "rate", "text": "너무 자주 보냈어요 — 잠시 뒤 다시"})
        try:
            got = statscap.save(self.bot.db, form, tz=ZoneInfo(self.bot.settings.app.timezone))
        except statscap.CaptureError as e:
            statscap.note_fail(self.bot.db, e.code, form.get("u"))  # 11/17: 못 받은 것도 서버 보고에 (까닭 코드·주소 앞부분만)
            if e.code == "key":
                log.info("stats_capture: wrong key from %s", hashlib.sha256(client_key(headers).encode()).hexdigest()[:8])
            return answer(e.status, {"ok": False, "code": e.code, "text": e.text})
        log.info("stats_capture saved: %s", got["label"])
        return answer(200, got)

    async def comments_capture(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """책갈피가 보낸 한 블로그의 독자 댓글 (주인 11/27). 열쇠(통계 것)·크기·하루 횟수 → kv reader_cmt:* → {ok, label, n, new}.
        서버는 네이버를 열지 않는다 · 자동 답글 없음. 응답 CORS 는 네이버 화면에만."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import cmtcap, statscap

        origin = (headers.get("origin") or "").strip().rstrip("/")
        cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if NAVER_ORIGIN_RE.match(origin) else {"Vary": "Origin"}
        if not self.cmtcap_rate.hit(client_key(headers)):
            return jresp(429, {"ok": False, "code": "rate", "text": "너무 자주 보냈어요 — 잠시 뒤 다시"}, cors)
        try:
            got = cmtcap.save(self.bot.db, form, tz=ZoneInfo(self.bot.settings.app.timezone))
        except statscap.CaptureError as e:
            if e.code == "key":
                log.info("comments_capture: wrong key from %s", hashlib.sha256(client_key(headers).encode()).hexdigest()[:8])
            return jresp(e.status, {"ok": False, "code": e.code, "text": e.text}, cors)
        log.info("comments_capture saved: %s", got["label"])
        return jresp(200, got, cors)

    async def ablyrank(self, query: dict[str, str]) -> Any:
        """'Ably 랭킹 보내기' 책갈피 코드 (주인 11/12 — 열쇠가 들어 있어 로그인 아래에서만 · 캐시 안 함)."""
        from dealbot.dashboard import ablyrank

        try:
            return jresp(200, ablyrank.view(self.bot.db, self.bot.settings.dashboard.public_url), {"Cache-Control": "no-store"})
        except ValueError:
            return err(503, "failed", "대시보드 공개 주소가 이상해요")

    async def ably_rank_capture(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """책갈피가 보낸 에이블리 랭킹 (주인 11/12). 열쇠·크기·하루 개수 → kv → (Blog-Auto 가 알리면) 룩북 감독 길로 넘김.
        서버는 받은 주소(상품·사진)를 열지 않는다 (10/28). 응답 CORS 는 에이블리 화면에만."""
        import html as _html
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import ablyrank, statscap

        origin = (headers.get("origin") or "").strip().rstrip("/")
        cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if ABLY_ORIGIN_RE.match(origin) else {"Vary": "Origin"}
        as_page = form.get("via") == "form"

        def answer(status: int, obj: dict[str, Any]) -> Any:
            if as_page:
                title = f"Ably 랭킹 보냄 ✓ ({obj['label']})" if obj.get("ok") else "Ably 랭킹 보내기 — 받지 않았어요"
                body = "뒤로 가기를 눌러 에이블리 화면으로 돌아가요." if obj.get("ok") else _html.escape(str(obj.get("text") or ""))
                return status, webapp_page(title, body), "text/html; charset=utf-8", {}
            return jresp(status, obj, cors)

        if not self.ablyrank_rate.hit(client_key(headers)):
            return answer(429, {"ok": False, "code": "rate", "text": "너무 자주 보냈어요 — 잠시 뒤 다시"})
        try:
            got = ablyrank.save(self.bot.db, form, tz=ZoneInfo(self.bot.settings.app.timezone))
        except statscap.CaptureError as e:
            if e.code == "key":
                log.info("ably_rank_capture: wrong key from %s", hashlib.sha256(client_key(headers).encode()).hexdigest()[:8])
            return answer(e.status, {"ok": False, "code": e.code, "text": e.text})
        aid = ablyrank.hand_off(getattr(self.bot, "actions_out", None), got["key"])
        log.info("ably_rank_capture saved: %s (handed=%s)", got["label"], bool(aid))
        return answer(200, {"ok": True, "label": got["label"], "handed": bool(aid)})

    async def seoi(self, query: dict[str, str]) -> Any:
        """'이웃 관리' 책갈피 코드 + 오늘 수 (주인 11/14 — 열쇠가 들어 있어 로그인 아래에서만 · 캐시 안 함)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import seoi

        try:
            return jresp(200, seoi.view(self.bot.db, self.bot.settings.dashboard.public_url, tz=ZoneInfo(self.bot.settings.app.timezone)),
                         {"Cache-Control": "no-store"})
        except ValueError:
            return err(503, "failed", "대시보드 공개 주소가 이상해요")

    async def one(self, query: dict[str, str]) -> Any:
        """'한 번에' 책갈피 코드 (주인 11/16 — 통계 보내기 + 이웃 관리 · 열쇠가 들어 있어 로그인 아래에서만 · 캐시 안 함)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import one

        try:
            return jresp(200, one.view(self.bot.db, self.bot.settings.dashboard.public_url, tz=ZoneInfo(self.bot.settings.app.timezone)),
                         {"Cache-Control": "no-store"})
        except ValueError:
            return err(503, "failed", "대시보드 공개 주소가 이상해요")

    async def seoi_act(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """책갈피가 누르기 전에 묻는 곳 (주인 11/14 서이추·이웃 들르기). 열쇠 → 간격·상한 → (이웃 글이면) 댓글 초안. 안 되면 알릴 글과 함께 거절 —
        책갈피는 그 글만 보이고 아무것도 하지 않는다. 서버는 네이버를 열지 않고, 남의 글 본문은 기록하지 않는다. 응답 CORS 는 네이버 블로그 화면에만."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import seoi, statscap

        origin = (headers.get("origin") or "").strip().rstrip("/")
        cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if SEOI_ORIGIN_RE.fullmatch(origin) else {"Vary": "Origin"}
        cors["Cache-Control"] = "no-store"
        if not self.seoi_rate.hit(client_key(headers)):
            return jresp(429, {"ok": False, "code": "rate", "text": "너무 자주 눌렀어요 — 잠시 뒤 다시"}, cors)
        rows, done, day = None, None, None
        if form.get("a") in ("add", "queue", "done") and seoi.key_ok(self.bot.db, form.get("k")):  # 서이추: 오늘 할 일 줄에서 그 블로그의 멘트 (읽기만 · 열쇠가 맞을 때만)
            try:
                from dealbot.dashboard import routine

                r = routine.blog_routine(self.bot) or {}
                rows = r.get("items")
                if form.get("a") != "add":  # 자동 (주인 11/15): 오늘 목록일 때만 차례를 주고 줄을 체크 · 이미 체크된 줄은 뺌
                    t = time.time()
                    day = r.get("day") if r.get("day") == routine.today(self.bot, t) else None
                    done = (routine.done_ids(self.bot.db, day) | routine.carried(self.bot.db, t)) if day else set()
            except Exception as e:  # noqa: BLE001 — 줄을 못 읽어도 책갈피는 되게 (멘트는 주소·물어보기로)
                log.warning("seoi_act: routine rows failed: %s", type(e).__name__)
        try:
            got = await seoi.act(self.bot.db, form, tz=ZoneInfo(self.bot.settings.app.timezone), rows=rows, done=done, day=day)
        except seoi.CaptureError as e:
            if e.code == "key":
                log.info("seoi_act: wrong key from %s", hashlib.sha256(client_key(headers).encode()).hexdigest()[:8])
            return jresp(e.status, {"ok": False, "code": e.code, "text": e.text}, cors)
        if form.get("a") == "queue" and got.get("blog"):
            # '한 번에' 책갈피의 끝 요약 (주인 11/16): 오늘 그 블로그 통계가 왔는지 한 칸 (읽기만 · 못 읽으면 칸 없음)
            try:
                from dealbot.notify import stats_remind

                tz = ZoneInfo(self.bot.settings.app.timezone)
                got = {**got, "stats": got["blog"] not in stats_remind.missing(self.bot.db, time.time(), tz),
                       "stats_line": statscap.received(self.bot.db, time.time(), tz)["line"]}  # 11/17: 몇 개·어느 블로그·화면 날짜
            except Exception as e:  # noqa: BLE001
                log.warning("seoi_act: stats flag failed: %s", type(e).__name__)
        if form.get("a") == "visit" and got.get("ok") and got.get("like") is not False:
            # 들른 글이 오늘 할 일의 이웃 글 들르기 줄이면 그 줄도 체크 (주인 11/14 — nbvisit.tick · 오늘 목록·그 블로그 줄만 · 하루 5번 · 봇 DB 만)
            try:
                from dealbot.dashboard import nbvisit

                t = nbvisit.tick(self.bot, str(got.get("blog") or ""), form.get("u"), time.time())
                if t.get("ok"):
                    got = {**got, "row": t["id"], "text": f"{got.get('text') or ''} · 할 일 줄 체크 ✓".strip(" ·")}
            except Exception as e:  # noqa: BLE001 — 체크가 안 돼도 책갈피 응답은 그대로
                log.warning("seoi_act: nbvisit tick failed: %s", type(e).__name__)
        return jresp(200, got, cors)

    async def naver_qr(self, query: dict[str, str]) -> Any:
        from dealbot.dashboard import logins

        p = logins.qr_png(self.bot)
        if p is None:
            return 404, "QR 이 없어요 — 로그인 관리에서 'QR 로그인'을 다시 눌러 주세요", "text/plain; charset=utf-8", {
                "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}
        return 200, p.read_bytes(), "image/png", {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}

    async def writebm(self, query: dict[str, str]) -> Any:
        """'글쓰기 한 번에' 책갈피 코드 (주인 11/16 — 열쇠가 들어 있어 로그인 아래에서만 · 캐시 안 함)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import writebm

        if not self.bot.settings.dashboard.write_bm:  # 주인 11/16 접음 — 설정 write_bm 을 켤 때만
            return err(403, "off", writebm.OFF_TEXT)
        try:
            return jresp(200, writebm.view(self.bot.db, self.bot.settings.dashboard.public_url, tz=ZoneInfo(self.bot.settings.app.timezone)),
                         {"Cache-Control": "no-store"})
        except ValueError:
            return err(503, "failed", "대시보드 공개 주소가 이상해요")

    async def write_act(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """'글쓰기 한 번에' 책갈피가 묻는 곳 (주인 11/16). 열쇠 → 다음 붙여넣기 대기 글 · 결과 (발행 확인이면 할 일 줄 체크).
        서버는 네이버를 열지 않는다 — 글은 주인 브라우저가 가져가 넣는다. 응답 CORS 는 네이버 블로그 화면에만 (이 길만)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import writebm

        origin = (headers.get("origin") or "").strip().rstrip("/")
        cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if SEOI_ORIGIN_RE.fullmatch(origin) else {"Vary": "Origin"}
        cors["Cache-Control"] = "no-store"
        if not self.writebm_rate.hit(client_key(headers)):
            return jresp(429, {"ok": False, "code": "rate", "text": "너무 자주 눌렀어요 — 잠시 뒤 다시"}, cors)
        if not self.bot.settings.dashboard.write_bm:  # 주인 11/16 14시 접음 — 이미 깐 책갈피를 눌러도 한 줄만 (열쇠·목록을 읽지 않음)
            return jresp(403, {"ok": False, "code": "off", "text": writebm.OFF_TEXT}, cors)
        rv = None
        if form.get("a") in ("next", "done") and writebm.key_ok(self.bot.db, form.get("k")):  # 오늘 할 일 (열쇠가 맞을 때만 읽음)
            try:
                from dealbot.dashboard import routine

                rv = routine.view(self.bot)
            except Exception as e:  # noqa: BLE001 — 못 읽으면 '목록이 아직 없어요'
                log.warning("write_act: routine view failed: %s", type(e).__name__)
        try:
            got = writebm.act(self.bot.db, form, tz=ZoneInfo(self.bot.settings.app.timezone), rv=rv)
        except writebm.CaptureError as e:
            if e.code == "key":
                log.info("write_act: wrong key from %s", hashlib.sha256(client_key(headers).encode()).hexdigest()[:8])
            return jresp(e.status, {"ok": False, "code": e.code, "text": e.text}, cors)
        if form.get("a") == "done":
            log.info("write_act: done blog=%s r=%s checked=%s", form.get("b"), form.get("r"), got.get("checked"))
        return jresp(200, got, cors)

    async def autopub(self, query: dict[str, str]) -> Any:
        """'하루치 한 번에 (발행까지)' 책갈피 코드 (주인 11/23 — 열쇠가 들어 있어 로그인 아래에서만 · 캐시 안 함)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import autopub

        if not self.bot.settings.dashboard.auto_pub:
            return err(403, "off", autopub.OFF_TEXT)
        try:
            if query.get("only") != "1":
                # 12/28 18시 주인 아이패드: 옛 연결 탭 화면(새로 고치기 전 logins.js — 칸 이름 '(발행까지)')에서 이 길로 발행만 하는 책갈피를 깔았음 →
                # 칸 이름과 상관없이 하나로(전부)를 줌. 발행만은 새 연결 탭의 '따로 쓰고 싶을 때' 칸(?only=1)에서만
                from dealbot.dashboard import dayall
                v = dayall.view(self.bot.db, self.bot.settings.dashboard.public_url, tz=ZoneInfo(self.bot.settings.app.timezone))
                v["note"] = dayall.OLD_TAB + " · " + v["note"]
                return jresp(200, v, {"Cache-Control": "no-store"})
            return jresp(200, autopub.view(self.bot.db, self.bot.settings.dashboard.public_url, tz=ZoneInfo(self.bot.settings.app.timezone)),
                         {"Cache-Control": "no-store"})
        except ValueError:
            return err(503, "failed", "대시보드 공개 주소가 이상해요")

    async def dayall(self, query: dict[str, str]) -> Any:
        """'하루치 한 번에' 하나로 (주인 12/28 — 발행 + 이웃 추가 + 통계 보내기를 책갈피 하나에 · 열쇠 넷이 들어 있어 로그인 아래에서만 · 캐시 안 함)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import autopub, dayall

        if not self.bot.settings.dashboard.auto_pub:
            return err(403, "off", autopub.OFF_TEXT)
        try:
            return jresp(200, dayall.view(self.bot.db, self.bot.settings.dashboard.public_url, tz=ZoneInfo(self.bot.settings.app.timezone)),
                         {"Cache-Control": "no-store"})
        except ValueError:
            return err(503, "failed", "대시보드 공개 주소가 이상해요")

    def _autopub_pub(self) -> dict[str, float] | None:
        """Blog-Auto 활동 기록의 오늘 발행 수 {블로그: 수} — 하루치 한 번에 v7 '오늘 발행 글 없으면 첫 글 지금 발행' (오늘 쓴 기록만 · 못 읽으면 None)."""
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import autopub

        try:
            st = getattr(self.bot, "dash_state", None)
            ex = st._export() if st is not None else None
            w = getattr(ex, "written_at", None)
            tz = ZoneInfo(self.bot.settings.app.timezone)
            if ex is None or not ex.ok or w is None or w.astimezone(tz).date() != datetime.now(tz).date():
                return None
            return {b: float((ex.blog(b) or {}).get("posts_today") or 0) for b in autopub.NAMES}
        except Exception as e:  # noqa: BLE001 — 못 읽으면 딜봇 기록·할 일 목록만 봄
            log.warning("autopub_act: Blog-Auto 오늘 발행 수를 못 읽음: %s", type(e).__name__)
            return None

    async def autopub_act(self, form: dict[str, str], headers: dict[str, str]) -> Any:
        """'하루치 한 번에' 책갈피가 묻는 곳 (주인 11/23). 열쇠 → 다음에 올릴 준비된 글 · 결과 (발행 확인이면 할 일 줄 체크 · 네이버 안내면 24시간 쉼).
        서버는 네이버를 열지 않는다 — 글은 주인 브라우저가 가져가 넣고 발행한다. 응답 CORS 는 네이버 블로그 화면에만 (이 길만)."""
        from zoneinfo import ZoneInfo

        from dealbot.dashboard import autopub

        origin = (headers.get("origin") or "").strip().rstrip("/")
        cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if SEOI_ORIGIN_RE.fullmatch(origin) else {"Vary": "Origin"}
        cors["Cache-Control"] = "no-store"
        if not self.autopub_rate.hit(client_key(headers)):
            return jresp(429, {"ok": False, "code": "rate", "text": "너무 자주 눌렀어요 — 잠시 뒤 다시"}, cors)
        if not self.bot.settings.dashboard.auto_pub:  # 끄면 이미 깐 책갈피를 눌러도 한 줄만 (열쇠·목록을 읽지 않음)
            return jresp(403, {"ok": False, "code": "off", "text": autopub.OFF_TEXT}, cors)
        rv = None
        if form.get("a") in ("next", "done") and autopub.key_ok(self.bot.db, form.get("k")):  # 오늘 할 일 (열쇠가 맞을 때만 읽음)
            try:
                from dealbot.dashboard import routine

                rv = routine.view(self.bot)
            except Exception as e:  # noqa: BLE001 — 못 읽으면 '목록이 아직 없어요'
                log.warning("autopub_act: routine view failed: %s", type(e).__name__)
        try:
            got = autopub.act(self.bot.db, form, tz=ZoneInfo(self.bot.settings.app.timezone), rv=rv,
                              pub=self._autopub_pub() if form.get("a") == "next" and rv is not None else None)
        except autopub.CaptureError as e:
            if e.code == "key":
                log.info("autopub_act: wrong key from %s", hashlib.sha256(client_key(headers).encode()).hexdigest()[:8])
            return jresp(e.status, {"ok": False, "code": e.code, "text": e.text}, cors)
        if form.get("a") == "done":  # v = 책갈피 판 (11/26 — 주인이 다시 깔았는지 로그로 보이게) · 멈춤·못 넣음은 까닭 앞부분도
            lv = log.warning if form.get("r") == "wall" else log.info
            why = " n=" + " ".join(str(form.get("n") or "").split())[:80] if form.get("r") in ("stop", "fail") else ""
            lv("autopub_act: done blog=%s id=%s r=%s u=%s checked=%s v=%s%s", form.get("b"), form.get("id"), form.get("r"), form.get("u"), got.get("checked"),
               autopub.ver(form) or "-", why)
        elif form.get("a") in ("next", "dg"):
            log.info("autopub_act: %s blog=%s v=%s%s", form.get("a"), form.get("b"), autopub.ver(form) or "-",
                     f" left={got.get('left')} later={got.get('later', 0)}" if form.get("a") == "next" else "")
        return jresp(200, got, cors)

    async def deal_hot(self, query: dict[str, str]) -> Any:
        raw = (query.get("n") or "5").strip()
        n = int(raw) if raw.isdigit() and 1 <= int(raw) <= 100 else 5
        return jresp(200, {"items": self.bot.hot_view(n)})

    async def deal_find(self, query: dict[str, str]) -> Any:
        q = " ".join((query.get("q") or "").split())
        if not q or len(q) > 40:
            return err(400, "bad_args", "찾을 낱말을 40자 안으로 넣어 주세요")
        return jresp(200, {"items": self.bot.find_view(q)})

    def _ai_cost_note(self) -> str | None:
        """통계 탭 '블로그 글 만들기' 한 줄 (주인 11/16 — Blog-Auto 기록 파일 ai_cost 칸). 칸이 없거나 못 읽으면 None."""
        from dealbot.dashboard.blogauto import ai_cost_line

        try:
            reader = self.dash.ctx.blogauto
            return ai_cost_line(reader.read().ai_cost) if reader is not None else None
        except Exception:  # noqa: BLE001 — 이 줄 때문에 통계 탭이 깨지지 않게
            return None

    async def stats_html(self, query: dict[str, str]) -> Any:
        """통계 카드 조각 — render.stats_fragment(C) 가 있으면 그것, 없으면 예전 카드 그대로 (폼 없이)."""
        from dealbot.dashboard import render

        views = self.dash.views()
        frag = getattr(render, "stats_fragment", None)
        if frag is not None:
            html = frag(views=views, today=self.dash.ctx.today(), tz=self.dash.ctx.tz, spark_days=self.dash.cfg.spark_days,
                        note=self._ai_cost_note())
        else:
            html = "".join(render.card_html(v, token="", today=self.dash.ctx.today(), tz=self.dash.ctx.tz,
                                            spark_days=self.dash.cfg.spark_days) for v in views)
            html = re.sub(r"<form\b.*?</form>", "", html, flags=re.S)
        return 200, html, "text/html; charset=utf-8", {"Cache-Control": "no-store"}

    async def go(self, query: dict[str, str]) -> Any:
        """알림·카톡의 바로가기: /dashboard/go/<iid> → /dashboard/#/i/<iid> (할 일 묶음은 #/todo)."""
        iid = query.get("path", "")
        if iid == iidmod.TODO_IID:
            return 302, "/dashboard/#/todo"
        if not iidmod.ok(iid):
            return 302, "/dashboard/"
        return 302, f"/dashboard/#/i/{quote(iid)}"

    async def connect(self, query: dict[str, str], headers: dict[str, str]) -> Any:
        """스레드·인스타 다시 연결: 같은 사이트에서 연 것만 (다른 사이트 링크로 주인 브라우저에서 OAuth 를 시작하지 못하게)."""
        platform = query.get("path", "")
        if (headers.get("sec-fetch-site") or "").strip().lower() not in ("", "same-origin") \
                or platform not in ("threads", "instagram", "instagram_look"):
            return 403, "다른 곳에서 연 링크는 받지 않아요", "text/plain; charset=utf-8", {}
        if platform == "threads":
            url = await self.bot.threads_auth_link()
        elif platform == "instagram_look":  # '데런픽 룩 연결' (주인 10/26) — 같은 승인 화면, state 에 계정 표시
            url = await self.bot.instagram_auth_link("look")
        else:
            url = await self.bot.instagram_auth_link()
        caller = self.caller(headers)[0]
        self.audit(session8=caller.session, client8=caller.client8, action="connect", target=platform, args={},
                   code="redirect" if url else "failed", action_id=None)  # 주소(state 포함)는 남기지 않는다
        if not url:
            return 302, "/dashboard/#/connect"
        log.info("%s auth redirect", platform)
        return 302, url, None, {"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}

    async def sw(self, query: dict[str, str]) -> Any:
        p = webapp.STATIC_DIR / "sw.js"
        if not p.is_file():
            return 404, "없는 파일", "text/plain; charset=utf-8", {}
        return 200, p.read_bytes(), "text/javascript; charset=utf-8", {
            "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff", "Service-Worker-Allowed": "/dashboard/"}

    @staticmethod
    def _app_file(name: str) -> Any:
        async def handler(query: dict[str, str]) -> Any:
            p = webapp.STATIC_DIR / name
            if not p.is_file():
                return 404, "없는 파일", "text/plain; charset=utf-8", {"X-Content-Type-Options": "nosniff"}
            return 200, p.read_bytes(), APP_FILES[name], {"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"}

        return handler

