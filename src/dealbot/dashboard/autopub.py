"""'하루치 한 번에 (발행까지)' 책갈피 (주인 11/23 — "책갈피 누르면 한 번에 글 여러 개를 넣고, 발행 누르는 것까지 가능하게 만들자").

주인이 그 블로그로 로그인한 자기 사파리의 PC 글쓰기 화면에서 한 번 누르면: 그 블로그의 준비된 대기 글을 차례로 — 제목·본문·꾸미기·사진·태그·카테고리·예약 시각
(꾸미기 kkumi.js 통째) → 스스로 점검 → 깨끗하면 마지막 발행 단추까지 누름 → 발행 확인 → 할 일 줄 ✓ → 40~120초 쉬고 다음 글 (한 번에 10편까지 · 저녁 8시 뒤에 누르면 내일 하루치를 모두 예약 — 주인 11/25).
서버는 네이버를 열지도 로그인하지도 않는다 (모든 일은 주인 브라우저에서 · 서버는 글과 차례·간격·상한·쉼만 정해 줌).
옛 '글쓰기 한 번에'(writebm.py — 11/16 접음 · 발행은 주인이 누름)와 다른 점: 마지막 발행 단추를 책갈피가 누른다 · 그래서 점검에 하나라도 걸리면 그 글에서 멈춘다.

책갈피 = 진행기 코드 통째 (원격 코드 실행 금지 — 메인 11/16): static/autopub.js (껍데기) 의 '@@KKUMI@@' 자리에 static/kkumi.js 를 통째로 (PATCHES 다섯 줄만 바꿈 —
  ①~④ writebm 과 같은 넷 (머리 → 함수 · 붙여넣기 칸 대신 받은 글 · 글 넣기 전 제목 넣기 + 도구 넘기기 · 꼬리) ⑤ 붙여넣기 칸(ask) 코드는 뺌 — 쓰지 않음 · 주소를 짧게).
  kkumi.js 에서 그 줄이 사라지면 ValueError (test_dash_autopub 이 지킴 — kkumi.js 를 고칠 때 같이). 꾸미기 책갈피는 그대로 따로 돈다.
  대시보드는 코드를 내려 주지 않는다 (new Function·eval 없음) · autopub_act 는 데이터만. 고치면 책갈피를 다시 깔아야 함 (판 번호 V · 끝 줄 'v<n>').

POST /dashboard/api/autopub_act (폼 · 로그인 없이 · 열쇠 k = HMAC(kv autopub_secret) · CORS 는 https://*.blog.naver.com 만 · 데이터만):
  a=next b=블로그 [w=1]  {ok, next: {id, title, html, text, at, label, photos, disc} | None, n, m, left, wait(초), text}
      그 블로그의 오늘 할 일 발행·예약 줄 가운데 '올려도 되는 글'만 (ready): 체크 안 됨 · 다 만든 묶음 · 올리기 전 자동 점검 통과(gate.ok 참 — 점검에 걸린 글·점검 안 된 글·
      새 방향과 안 맞는다고 적힌 글(Blog-Auto direction.fit 거짓 — 주인 11/23 · 줄 글 '새 방향' 도)은 주지 않음) · 제휴 링크가 있는데 고지 줄이 없는 글 뺌 · 오늘 이미 해 본 글(ok·unsure·hold·두 번 멈춘 글) 뺌. 차례는 예약 시각 → 화면 차례.
      예약 시각 (v5 · 주인 11/23 13:45 · 간격 v6 11/24): 누른 때 기준 계획 schedule() — 첫 글 20~45분 뒤 · 다음은 짧게 40~60분·보통 75~140분·길게 2시간 반~4시간 섞음
        (이웃 간격끼리 20분 넘게 차이) · 분은 10·20·40·50 (하루 같은 분 두 번까지 · 30분·정각 없음 — 주인 11/24) · 다른 블로그와 20분 넘게 · 07:30~23:00 · 토·일도 평일과 같게 (주인 11/24) ·
        이미 한 그 블로그 시각과 40분 넘게 · kv autopub:plan 에 남겨 다시 눌러도 같은 계획 (지났거나 없는 글만 새로) · plan = 맨 위 한 줄 '오늘 예약 14:20 · 16:10'.
      첫 글 지금 발행 (v7 · 주인 11/16 '오늘 발행 글 없으면 1번 글 지금 발행' — v5 에서 빠졌던 것): 그 블로그에 오늘 발행·오늘 예약이 없으면
        (published_today — 계획의 쓴 시각 · 할 일 목록 체크 줄 · Blog-Auto 오늘 발행 수) 첫 글은 at '' = 발행창 '현재' · 나머지는 지금부터 40분 넘게 뒤 계획 ·
        07:30~23:00 일 때만 · plan = '지금 발행 · 오늘 예약 14:20 · 16:10'.
      하루치 모드 (주인 11/25 '하루에 한 번만 — 전날 밤에 눌러 그날 글을 다 예약'): 20:00 뒤(NIGHT_FROM)에 누르면 지금 발행 없이 모두 내일 07:30~23:00 에 예약 ·
        블로그마다 하루 DAY_MAX(8)편까지 (그날 쓴 시각·체크한 예약·계획을 셈 — 낮에 눌러도 같은 상한, 넘치면 다음 날) · 누른 때부터 HORIZON_H(28)시간 안만
        (네이버 예약 개수·기한 한도는 코드·기록에 알려진 것이 없어 하루 남짓으로 묶음) · 자리가 없는 글은 주지 않음 ('자리가 다 찼어요').
        누른 뒤 Blog-Auto 가 새로 쓴 글(속보·밤 글)은 할 일 줄에 '속보 n편 — 원하면 한 번 더'로만 (조르지 않음).
      wait = 앞 글 뒤 40~120초(GAP · 무작위)가 되기까지 남은 초. 한 판(RUN_IDLE_S 안에 이어진 글)에 RUN_MAX(10)편까지 — 넘으면 next 없음.
      주말 쉼 없음 (주인 11/24 '주말에도 글 쓰고 발행' — 11/21 주말 쉼은 지움 · 서버가 weekend 를 보내지 않음 · 책갈피 v7 에서
        '주말에도 시작' 단추·w 신호를 뺌 (옛 책갈피가 보내는 w 는 무시)).
      네이버 보호·제한 안내 뒤 24시간(kv autopub:cool)은 429 cool.
  a=done b id r [n] [u]  r: hold(발행 단추를 누르기 직전 — '해 봄'으로 적어 같은 글을 다시 주지 않음 · 두 번 발행 막기) · ok(발행·예약 확인 — 할 일 줄 체크 +
      블로그 프로그램에 pasted · u = 글 번호) · unsure(눌렀는데 확인 못 함 — 체크하지 않고 다시 주지 않음) · stop(점검에 걸려 발행하지 않음 · n = 걸린 것 —
      다시 누르면 같은 글부터 · 같은 글이 두 번 멈추면 오늘은 주지 않음) · fail(못 넣음) · wall(네이버 보호·제한 안내 → 그 블로그 24시간 쉼 · id 없어도 됨).
kv: "autopub:day:<날 KST>" = {tried: {줄 id: r}, stops: {줄 id: 수}, last: {블로그: 시각}, gap: {블로그: 초}, run: {블로그: {n, last}}, res: [{id, b, r, n, u, at}]} (그날·전날만) ·
    "autopub:held" = {줄 id: {r, at}} (발행을 눌러 본 글 — 14일 · 날이 바뀌어도 다시 주지 않음 · 이미 있으면 hold 는 409 dup — 두 탭 동시 발행 막기) ·
    "autopub:plan" = {블로그: {slots: {줄 id: 시각}, used: [발행을 눌러 본 글의 시각]}} ·
    "autopub:cool" = {블로그: {until, at, why}} (쉬는 것 — until 을 남김 · CLAUDE.md '딜봇이 스스로 쉬기 시작하면').
today() = 할 일 탭 블로그 카드의 진행 한 줄 (routine.view 의 autopub) · 연결 탭 설치 칸의 한 줄.
v25 (12/28 — 주인 '하루치 한 번에 글쓰기랑, 블로그 이웃 추가, 통계 보내기 모두 한 번에 · 책갈피를 합쳐 달라'): 진행기는 그대로 · 판 번호만 25 —
  연결 탭 맨 위 '하루치 한 번에'가 dayall.py (이 진행기 + 이웃 한 번에를 한 책갈피에 · 누른 화면으로 하나만 · 끝나면 '① 통계 보내기 · ② 이웃 추가' 링크) → 다시 깔기 알림.
v24 (12/27 16:1x·17:00 — 주인 아이패드 v23 '글 차례가 원고와 달라요' 자주): 원래 차례(want)에서 보이는 글 없는 빈 줄 조각을 뺌 (화면에는 안 보여 늘 어긋남 — API_PATCHES) ·
  카드 앞 커서를 끝에 못 두면(1.81.0 focusComponentById 는 화면만 옮김) 마지막 글 줄 끝을 누르고 · 끝내 못 두면 카드를 건너뜀 (글 줄 가운데 카드 → 줄이 끊김) ·
  멈춤 글에 처음 다른 자리 '<몇째>:<화면>/<원고>' (끈 판은 OFF_SHELL 로 옛 줄).
v23 (12/27 13:0x — 주인 아이패드 v22 'TX:W5;n=appendComponents;x=?;b=1.81.0' · 포스트잇 「마감 시계」 두 번): 주인 블로그 에디터는 SE ONE 1.81.0 — 넘긴 부품 JSON 을 그 자리에서 바꿔
새 인용구를 못 셈 → kkumi_api.js 가 복사본을 넘기고 · 같은 조각을 에디터 길로 다시 넣지 않음 (10초+4초 넓은 확인 뒤 ② 본문 누름 길) · 1.81.0 꼴이면 글자 꾸밈 기본값·문단 정렬 그대로 ·
진단 ';n=…;b=…' · 주소 줄이기는 API_PATCHES (.at(-1)).
v22 (12/27 11:3x — 주인 아이패드 v21 'TX:W2': 10초 동안 글 부품이 안 생기고 에디터 오류 글도 없음): kkumi_api.js 가 붙이기 명령 이름을 12/22 탭 없이 넣기 v3 처럼 에디터 명령 표
COMMAND.COMMON.APPEND_COMPONENTS 에서 읽음 (없으면 'appendComponentsCommand') · TX 까닭 뒤 진단 ';n=<표 이름 · 같으면 0>;x=<명령 관리자에 있나 1·0·?>;b=<에디터 판>' · 주소 줄이기는 kkumi_api.js 안에서만.
v20 (12/26 오후 — 주인 아이패드 v19 가 데런픽 글에서 '② 본문 … · 에디터 길 TX:W'): kkumi_api.js g 가 글 부품이 앞 부품에 합쳐져도(새 id 없음) 조각 끝 줄로 들어간 것을 알아봄 · 7초 ·
안 되면 글자 꾸밈을 뺀 같은 글로 한 번 더 (메모 '에디터 길 TX:W>P') · 그다음에만 ② 본문 누름 · MID 가 'text-align:center;font-size:16px' 도 가운데로 ·
주소 줄이기: 진행기가 안 읽는 꾸미기 셈(R.lines·R.api·R.catOk·R.pieces·R.q)을 PATCHES·API_PATCHES 로 뺌.
v20 검수: 첫 부품 10초까지 · 꾸밈 뺀 다시 넣기·② 본문 누름 뒤에 두 벌이면 멈춤('같은 글 두 번 들어감') · 누름 사이 늦게 들어왔으면 붙여넣지 않음 · 끝 알림 out 도 뺌.
v19 (12/26 13:10 — 주인 아이패드 v18 이 「김우빈 기프트…」 '멈췄어요 …: 제목 칸에 들어감 · …' — 제목 칸에 본문 첫 문단): f.t 로 제목을 넣은 글에서 글 조각을 에디터 길이 안 받으면
꾸미기 붙여넣기가 커서가 남은 제목 칸으로 갔음 → 붙여넣기 전에 ② 본문 한 번 누름(kkumi_api.js bd) · 안 받은 까닭 '에디터 길 TX:…' (TX:<칸 이름> · TX:<오류> · TX:W 모형에 안 생김) ·
주소 줄이기: 꾸미기 책갈피 혼자일 때만 쓰는 알림 글 넷 · <style> 가운데 class 읽기를 PATCHES 로 뺌.
v18 (12/26 — 주인 아이패드 v17 이 '에디터 길 IM:INSERT_IMAGES,INSERT_IMAGE_FILES,INSERT_IMAGE_URLS'): 진짜 에디터의 사진 명령 표에 INSERT_IMAGES_TYPE 이 없음 → 제목·글은 표와 상관없이 에디터 길 ·
사진은 장마다 INSERT_IMAGE_FILES → INSERT_IMAGES → (안 들어가면 그 사진만) 파일 붙여넣기 — 탄 길은 메모 '에디터 길 IMAGE_FILES·IMAGES·IMP F:… I:…' (kkumi_api.js f.i). 주소 줄이기 _squeeze ('()=>' → '_=>' · 3000 → 3e3 · 선택자 따옴표).
v18 검수 (12/26): 붙여넣기로 간 까닭 'IMP F:… I:…' 을 ② 안내 줄('본문 맨 아래 빈 곳')·멈춤 줄·stop·fail 메모·끝 요약에도 · 안 누르면 안 붙임 · _squeeze 에 [속성="이름"] 따옴표·안 쓰는 catch 이름 빼기.
v17 (12/25 — 주인 아이패드 v16 이 '① 제목 칸을 한 번 눌러 주세요'): 에디터 객체를 쓸 때마다 찾고 8초까지 기다림 · 책갈피를 누른 창의 SE·SE 자신도 봄 · 화면 제목은 제목 글 줄만 견줌 ·
에디터 속 길을 못 탔으면 까닭 '에디터 길 ○○'(kkumi_api.js 머리말 — SE·FN:…·IM:…·TT·BD·X:…·SC:…·NB)을 ① 안내 줄 끝·끝 요약·대시보드 메모(done n)에 남김.
주인 12/26 18:0x: 진짜 아이패드에서 에디터 길이 글 조각을 말없이 안 받음(TX:W)·v19 붙여넣기도 실패 → 에디터 길 기본 꺼짐 (kkumi.api_on · 켜기 kv kkumi_api="1"·KKUMI_API=1) — 하루치는 예전 두 번 누름 길.
주인 12/27 01:3x "그냥 확실하게 최대한 되게 만들어서, 클릭 안하고 한번에 버튼 되게 만들어주라": 에디터 길(v20 — 누르지 않는 길)을 다시 기본 켜짐
(kkumi.api_on · 끄기 kv kkumi_api="0"·KKUMI_API=0 = 155cecb 의 v19 두 번 누름 판 글자 그대로).
v16 (주인 12/24 '전부 자동'): 에디터 속 길(kkumi_api.js — 제목·글·인용구·선·사진을 에디터 명령으로 · 누름 없음)이 기본 켜짐 (kkumi.api_on — 12/26 에 다시 꺼짐) · 책갈피 한도 50.5KB 안으로:
  _plain() = 줄인 진행기 (한글 글은 글자 표 Z — _repack) → _code() = 이름 줄이기(jsmangle.mangle) 한 것. 한도를 넘으면 view() 가 예전 길 판 + 안내 (안전망).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import random
import re
import secrets
import time
from collections import Counter
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dealbot.dashboard import jsmangle, kkumi, seoi
from dealbot.dashboard.statscap import CaptureError

STATIC = Path(__file__).resolve().parent / "static"
SRC = STATIC / "autopub.js"
KV_SECRET = "autopub_secret"
KV_COOL = "autopub:cool"
KV_PLAN = "autopub:plan"  # 누른 때 기준 예약 계획 {블로그: {slots: {줄 id: 'YYYY-MM-DDTHH:MM'}, used: [시각…]}} (주인 11/23 13:45)
KV_DG = "autopub:dg"  # v9 (11/25): 예약 날짜를 못 골랐을 때 책갈피가 보낸 달력 모양 (최근 5개 · 글 없음 — 다음 고침에 진짜 달력 DOM 을 보려고)
DG_MAX = 9000  # v10: 꾸미기 v14 진단 (날짜 칸 · 찾은 달력 · 이름 칸 60개 · 누른 뒤 새로 보인 것)
DG_STRIP = (re.compile(r"\s(?:d|style|src|srcset|href)=\"[^\"]*\""), re.compile(r"https?:[^\s\"'<>]+"))
KV_HELD = "autopub:held"  # 발행을 눌러 본 글 {줄 id: {r, at}} — 날이 바뀌어도 다시 주지 않음 (두 번 발행 막기 · 검토 11/23)
HELD_S = 14 * 86400.0
DAY_KEY = "autopub:day:"
PATH = "/dashboard/api/autopub_act"
OFF_TEXT = "하루치 한 번에는 꺼져 있어요 — 꾸미기 책갈피를 쓰세요"
GAP = (40, 120)  # 글 사이 쉬는 초 (주인 11/23)
RUN_MAX = 10  # 한 판에 블로그마다 올리는 글 수 (11/25 하루치 모드 — 저녁에 한 번 눌러 내일 하루치를 다 예약 · 예전 5)
RUN_IDLE_S = 1800.0  # 마지막 글 뒤 이만큼 지나면 새 판
DAY_MAX = 8  # 블로그마다 하루 예약·발행 (주인 11/25 '블로그마다 하루 5~8편')
LIVE_DAY_MAX = 99  # 주인 12/17 '속보는 한도 둘 필요 없음' — 지금 발행(속보) 글은 하루 상한 없음 (앞 글과 40분 간격·07:00~마감 시각만 지킴)
HORIZON_H = 28  # 네이버 예약 개수·기한 한도는 알려진 것이 없음 (코드·devlog·playbook) → 하루 남짓으로만
COOL_S = 86400.0  # 네이버 보호·제한 안내 뒤 쉬는 시간 (이웃 관리 seoi.COOL_S 와 같게)
STOP_MAX = 2  # 같은 글이 점검에서 이만큼 멈추면 오늘은 주지 않음 (꾸미기 책갈피로 직접)
RESULTS = ("hold", "ok", "unsure", "stop", "fail", "wall", "skip")  # skip (v8): 가운데 글인데 제목이 끝내 왼쪽 — 발행 안 하고 오늘은 다시 주지 않음 (다음 글로)
TRIED = ("hold", "ok", "unsure")  # 오늘은 다시 주지 않는 결과
RES_MAX = 80
NOTE_MAX = 300
GROUPS = ("발행", "예약")
ROW_RE = re.compile(r"^(?:pub|rsv):(finance|issue|hotdeal):(\d{1,9})$")  # actions.PASTE_ROW_RE 와 같게 (test_dash_autopub 이 지킴)
NAMES = {**seoi.NAMES, "finance": "트로트"}  # 주인 11/25 최종 주제 — derenlog = 트로트 (style_lock B6)
# 올리면 안 되는 글 (대시보드 표시): 줄의 한마디·제목에 이런 말이 있으면 주지 않는다 (새 방향과 안 맞는 글 · 주인이 건너뛴 글 · 보류)
UNFIT_RE = re.compile(r"새 방향|방향과 안|안 맞|건너뛰|건너뜀|올리지 마|올리지 않|보류|안 올림")
DISC_RE = re.compile(r"수수료를\s*(받|제공|지급)")  # static/autopub.js DISC 와 같게
AFF_HOSTS = ("link.coupang.com", "coupa.ng", "s.zigzag.kr", "a-bly.com", "ably.link", "naver.me")  # 주소만 봐도 제휴 링크 (Blog-Auto issue_similar.AFF_HOSTS + 쇼핑커넥트 짧은 주소)
_TAG = re.compile(r"<[^>]+>")
U_RE = re.compile(r"\d{6,20}")
EG_RE = re.compile(r"에디터 길 (.+?)(?= · | / |$)")  # 책갈피가 메모(done n)에 적는 '에디터 길 <까닭>' (static/autopub.js EG · kkumi_api.js f.y)
# kkumi.js 의 옛 줄 → 진행기 안에서만 바뀌는 줄 (딱 한 번씩 나와야 함)
# v10: 껍데기가 쓰지 않는 도구(S·tap·tagIn·pubBtn)는 넘기지 않음 — 주소를 짧게 (BOTTOM·setSel 은 옛 껍데기 시험 tests/fixtures/autopub_v3.js 가 씀)
TOOLS = "API, D, W, R, vis, press, wait, real, comps, body_, host, setSel, count, BOTTOM, any, nImg, quotes, cards, shape, centered, titleMid, MAIN_CENTER, tagsIn, catIn, bookIn"
PATCHES: tuple[tuple[str, str], ...] = (
    ("(async () => {\n", "async (document, alert, confirm, GOT, PRE) => {\n"),
    ("const got = await ask();\n", "const got = GOT;\n"),
    ("try { window.__kkumiReport = R; } catch (e) {}\n", "if (!await PRE({" + TOOLS + "})) return;\n"),
    ("})().catch(e => alert('꾸미기 오류: ' + e));\n", "}\n"),
    # v5 (11/23 아이패드 '포스트잇 글이 안 들어감'): 안 확인을 4초까지 · 새로 그린 맨 끝 포스트잇도 봄 (꾸미기 차례·붙여넣기는 그대로 — 확인만 넓힘)
    # v5 (11/23 13:40 아이패드 '글 안 들어감' 첫 조각): 첫 조각이 안 들어가면 진행기(GOT.re — 본문이 비었을 때만 주인이 본문을 한 번 더 누름)로 다시
    ("      if (!await pasteIn(p.html, p.lines.join('\\n'), probe)) { R.bad.push('글 안 들어감: ' + (probe || '사진')); if (!R.done) break; }\n",
     "      let ok_ = await pasteIn(p.html, p.lines.join('\\n'), probe);\n"
     "      for (let r_ = 0; !ok_ && !R.done && GOT.re && r_ < 2 && await GOT.re(); r_++) ok_ = await pasteIn(p.html, p.lines.join('\\n'), probe);\n"
     "      if (!ok_) { R.bad.push('글 안 들어감: ' + (probe || '사진')); if (!R.done) break; }\n"),
    # v5: 글자 꾸밈 세기(끝 알림에만 쓰던 것)도 뺌 — 주소를 짧게
    ("const fx = h => [/background-color/gi, /[^-]color\\s*:/gi, /<(b|strong)[\\s>]|font-weight:\\s*(bold|[6-9]00)|class=\"[^\"]*bold/gi].map(x => (h.match(x) || []).length);\n", ""),
    ("R.fx = [fx(ps.filter(p => p.k === 'text').map(p => p.html).join('')), [0, 0, 0]];\n", ""),
    ("  R.fx[1] = fx(body_().map(p => p.innerHTML).join(''));\n", ""),
    # v6: 꾸미기 끝 알림에만 쓰던 한마디(R.notes)는 진행기에서 뺌 — 주소를 짧게 (점검은 R.bad·화면에서)
    ("      if (probe && !await align(p.align)) R.notes.push('가운데 못 함: ' + probe);\n", "      if (probe) await align(p.align);\n"),
    ("      if (why === 'x') R.bad.push('사진 안 들어감'); else if (why === 'slow') R.notes.push('사진 올라가는 중'); else if (why) R.notes.push('사진 주소로'); else R.pics[0]++;\n",
     "      if (why === 'x') R.bad.push('사진 안 들어감'); else if (!why) R.pics[0]++;\n"),
    ("    if (R.tagMiss.length) R.notes.push('태그 빠짐: ' + R.tagMiss.join(', '));\n", ""),
    # v6: 제목 가운데는 주인이 제목 칸을 누른 그 자리에서 (진행기 pre) — 끝에서 제목을 스크립트로 누르는 길은 아이패드에서 안 먹음
    ("  if (ps.some(p => p.align === 'center')) { R.title = await titleMid(); if (R.title) R.notes.push('제목 가운데 ' + R.title + ' — 직접'); }\n", ""),
    # v9 (11/25): 끝 알림에만 쓰던 한마디 둘도 뺌 — 다음 날 예약 달력 고침(꾸미기 v13) 자리
    ("  if (!short(e)) R.notes.push('선 모양 ' + (e.className.match(/se-l-[\\w-]+/) || [''])[0]);\n", ""),
    ("    if (mm !== m[4]) R.notes.push('분 내림');\n", ""),
    # v10 (11/26): 꾸미기 끝 알림에만 쓰던 포스트잇 차례(R.q)도 뺌 — 다음 날 예약 날짜 고침(꾸미기 v14) 자리
    ("W.__kkumiReport = R;\n", ""), ("R.pieces = ps.length;\n", ""), ("  R.shape = shape();\n", ""), ("R.ok = R.shape === R.want && !R.bad.length;\n", ""),
    ("  R.q.push('글 ' + (inside ? '안' : '밖'));\n", ""),
    ("  R.q.push(out ? '나옴' : '못 나옴' + (bt ? '' : ' (본문 추가 칸 없음)'));\n", ""),
    ("  const inside = P && await wait(has, 1500);\n", "  const inside = P && await wait(() => has() || tz((quotes().pop() || q).textContent).includes(P), 4000);\n"),
    # v19 (12/26): 꾸미기 책갈피 혼자일 때만 뜻이 있는 알림 글 넷은 뺌 — 진행기는 늘 글쓰기 문서를 넘기고 · 한 번에 하나만 돌고 · confirm 은 늘 거짓(빈 글이 아니면 그대로 끝)
    #   · 빈 조각은 위 점검이 잡음 (주소를 짧게 — 붙여넣기 전 본문 누름·에디터 길 까닭 TX 를 넣을 자리)
    ("if (!D) { alert('꾸미기: 글쓰기 화면이 아니에요'); return; }\n", "if (!D) return;\n"),
    ("if (W.__kkumi) { alert('꾸미기: 도는 중'); return; }\n", "if (W.__kkumi) return;\n"),
    ("if (!empty() && !confirm('꾸미기: 아래에 이을까요?')) return;\n", "if (!empty()) return;\n"),
    ("if (!ps.length) { alert('꾸미기: 빈 글'); return; }\n", "if (!ps.length) return;\n"),
    # v19: 붙여 넣은 HTML 의 <style> 칸(가운데 class) 읽기도 뺌 — 진행기가 받는 글은 딜봇이 다시 쓴 HTML 이라 <style> 이 없음 (blogauto._PasteHTML 이 통째로 뺌)
    ("  const mid_ = x => /text-align:\\s*center/i.test(x.html.slice(0, 200)) || (!!x.el && ((G(x.el, 'align') || '').toLowerCase() === 'center' || [...x.el.classList].some(c => midCls.has(c))));\n",
     "  const mid_ = x => /text-align:\\s*center/i.test(x.html.slice(0, 200)) || !!x.el && (G(x.el, 'align') || '').toLowerCase() === 'center';\n"),
    ("  const midCls = new Set();\n", ""),
    ("    for (const st of qa(doc, 'style')) for (const m of (st.textContent || '').matchAll(/\\.([\\w-]+)[^{]*\\{[^}]*text-align:\\s*center/g)) midCls.add(m[1]);\n", ""),
)
# 에디터 속 길 판(v20)에만: 12/26 밤 — 기본(두 번 누름) 판은 origin/main 155cecb 의 v19 책갈피와 글자 하나 다르지 않게 (tests/test_dash_autopub_v20.py 가 지문 고정) ·
# 진행기가 읽지 않는 꾸미기 셈 빼기도 에디터 속 길 판에만 (기본 판은 한도에 여유가 많음)
API_PATCHES: tuple[tuple[str, str], ...] = (
    ("  if (p.k == 'rule') R.lines[1]++, ok && R.lines[0]++;\n", ""), ("  R.api = (R.api || 0) + 1;\n", ""),
    # v20 (12/26): 진행기가 읽지 않는 꾸미기 셈(선 개수·에디터 길 개수·카테고리 됨 표시 — 꾸미기 끝 알림에만 쓰던 것)을 뺌 — 에디터 길 글 조각 확인(TX:W)을 넓힐 자리
    ("const R = {pieces: 0, done: 0, pics: [0, 0], cards: [0, 0], lines: [0, 0], quotes: [0, 0], tags: [0, 0], q: [], bad: [], notes: [], tagMiss: []};\n",
     "const R = {done: 0, pics: [0, 0], cards: [0, 0], quotes: [0, 0], tags: [0, 0], bad: [], notes: [], tagMiss: []};\n"),
    ("      R.lines[1]++;\n", ""), ("      if (why) R.bad.push('선 ' + why); else R.lines[0]++;\n", "      if (why) R.bad.push('선 ' + why);\n"),
    ("if (w) R.bad.push('카테고리 ' + w); else R.catOk = 1; }\n", "if (w) R.bad.push('카테고리 ' + w); }\n"),
    # v20 검수 (12/26): 끝 알림 글 모음(위 CUTS 로 뺀 alert 의 out)도 뺌 — 에디터 길 두 벌 점검 자리
    ("const out = [];\nconst nm = (a, label) =>", "const nm = (a, label) =>"),
    # v21 (주인 12/27 09:1x '선은 왜 가운데 정렬 안 되어 있어'): 누름 길(툴바) 선도 긴 선(line1 — 진짜 SE ONE 툴바 data-value 'line1') · 짧은 220px 왼쪽 선(default) 대신 ·
    #   메뉴 밖 아무 'default' 단추를 잡던 넓은 선택자 셋은 뺌 (line1 이 없을 때만 가로선 메뉴 안 default)
    ("const LINE_DEFAULT = [\"button[data-value='default'][data-name*='horizontal']\", \"[class*='horizontal'] button[data-value='default']\", \"button[data-value='horizontal-line-default']\", \"button[class*='horizontal-line-default']\", \"button[data-value='default']\"];\n",
     "const LINE_DEFAULT = [\"button[data-value='line1']\", \"button[class*='horizontalLine-line1']\", \"button[data-value='default'][data-name*='horizontal']\", \"[class*='horizontal'] button[data-value='default']\"];\n"),
    # v23 (주인 12/27 13:0x — 1.81.0 꾸밈 기본값·넓은 확인을 넣을 자리): 뜻 같은 줄이기 a[a.length - 1] → a.at(-1) (kkumi_api.js 가 v22 부터 진짜 아이패드에서 .at 을 씀)
    ("  setSel(at || ps[ps.length - 1]);\n", "  setSel(at || ps.at(-1));\n"),
    ("i = a[a.length - 1]; return a.length > n", "i = a.at(-1); return a.length > n"),
    ("txt(p)); return ps[ps.length - 1]; };", "txt(p)); return ps.at(-1); };"),
    ("await tap(hit || pl[d < 15 ? 0 : pl.length - 1]);", "await tap(hit || pl.at(d < 15 ? 0 : -1));"),
    ("const probe = (p.lines[p.lines.length - 1] || '').slice(0, 20);", "const probe = (p.lines.at(-1) || '').slice(0, 20);"),
    # v24 (주인 12/27 16:1x·17:00 '글 차례가 원고와 달라요' — 굿파트너2 · 투어스): 보이는 글 없는 빈 줄 조각(사진·인용구·선·카드 사이에 낀 <p><br></p> 만)은
    #   화면에서 글 부품으로 안 보이는데(kind '') 원래 차례에는 '글'로 들어가 늘 어긋났음 (큰 따옴표 소제목 둘 사이 빈 줄 · 소제목 밑 사진 뒤 빈 줄 뒤 소제목) → 원래 차례에서도 뺌
    ("const want = ps => ps.map(p => p.h && API ? '인용구' : ({text:", "const want = ps => ps.map(p => p.h && API ? '인용구' : p.lines == '' ? 0 : ({text:"),
    # v24: 커서를 본문 끝에 못 둔 카드(kkumi_api end — p.x)는 넣지 않고 건너뜀 (글 줄 가운데 들어가 그 줄을 끊지 않게 · 원래 차례에서도 뺌)
    # v24: press(칸, 1) = 그 칸 오른쪽 아래 끝을 누름 (kkumi_api end — 마지막 글 줄 끝에 커서 · 없으면 가운데 그대로)
    ("const press = e => fire(e, ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'], mid_(e));", "const press = (e, p) => fire(e, ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'], p ? (p = e.getBoundingClientRect(), {x: p.right - 2, y: p.bottom - 4}) : mid_(e));"),
    # v24 (주소 자리): 포스트잇 툴바 길이 못 나온 포스트잇 안에 든 다음 글 알림(R.stuck)은 뺌 — 에디터 길 판의 포스트잇은 에디터 부품 (못 나온 글은 lite 포스트잇 점검이 그대로 잡음)
    ("  else R.stuck = [Q(), i];\n", ""),
    ("      if (R.stuck && probe && tz(R.stuck[0].textContent).includes(tz(probe))) R.bad.push('포스트잇 ' + R.stuck[1] + \" 안에 든 글 '\" + probe + \"'\");\n      R.stuck = 0;\n", ""),
    ("      const why = await card(p.u);\n", "      const why = p.x || await card(p.u);\n"),
)
# 기본 판(에디터 속 길 꺼짐)의 진행기 껍데기는 v19 그대로: 판 번호 19 · 가운데 글 알아보기(MID)는 옛 식 (v20 MID 넓힘은 에디터 속 길 판에만 — 12/26 밤)
OFF_V = 19
OFF_SHELL = (("const V = 25;\n", f"const V = {OFF_V};\n"),  # 진행기 판(V)이 바뀌면 여기 25 도 (기본 판을 새로 낼 때는 OFF_V 도)
             # v24: 차례 다른 자리 알림은 에디터 길 판에만 (기본 판 v19 는 글자 하나 다르지 않게 — 옛 두 줄로 되돌림)
             ("""  const sh = K.shape(), a = sh.split(' '), b = R.want.split(' ');\n  let i = 0;\n  while (a[i] && a[i] == b[i]) i++;\n"""
              """  if (sh !== R.want && !(re && noC(sh) === noC(R.want))) P.push('글 차례가 원고와 달라요 ' + i + ':' + a[i] + '/' + b[i]);\n""",
              """  const sh = K.shape();\n  if (sh !== R.want && !(re && noC(sh) === noC(R.want))) P.push('글 차례가 원고와 달라요');\n"""),
             ("const MID = it => { const a = it.html.match(/<p[^>]*>(?!<img|<br>|<\\/)/g) || []; return a.filter(x => /center/.test(x)).length * 2 > a.length; };\n",
              "const MID = it => (it.html.match(/<p style=\"text-align:center\">(?!<img)/g) || []).length * 2 > (it.html.match(/<p[ >]/g) || []).length;\n"))
CUT = ("const ask = () => new Promise(res => {\n", "  setTimeout(() => box.focus(), 50);\n});\n")  # ⑤ 붙여넣기 칸 — 처음 줄부터 끝 줄까지 뺌
# v5: 꾸미기 끝 알림 글(진행기는 그 알림을 쓰지 않음 — 점검은 R 과 화면에서) 도 뺌 · 주소를 짧게 (49.5KB → 포스트잇 점검을 넣을 자리)
CUTS = (CUT, ("const nm = (a, label) =>", "else R.notes.push('꾸밈 없음');\n"), ("alert((R.ok ? '모두 됐어요'", "'\\nv' + V);\n"))
SLOT = "'@@KKUMI@@'"
STEPS = (
    "아래 '코드 복사'를 눌러요.",
    "사파리에서 아무 페이지나 연 뒤 공유 단추 → '책갈피 추가' → 이름을 '하루치 한 번에'로 저장해요.",
    "책갈피 목록 → '편집' → '하루치 한 번에'의 주소 칸을 모두 지우고, 복사한 코드를 붙여 넣은 뒤 '저장'. (코드가 길어요 — 저장이 안 되면 예전처럼 꾸미기 책갈피로)",
    "쓰는 법: 그 블로그로 로그인한 사파리 프로필에서 PC 글쓰기 화면(blog.naver.com/GoBlogWrite.naver)을 열고 '하루치 한 번에'를 한 번 → "
    "v16 부터는 제목 칸·본문을 누르지 않아도 돼요 — 손대지 않으면 제목·본문·꾸미기·사진·태그·카테고리·예약 시각까지 채우고, 스스로 점검한 뒤 깨끗하면 발행(예약)까지 눌러요 "
    "(화면 위 한 줄이 '① 제목 칸을 한 번 눌러 주세요'라고 할 때만 예전처럼 ① 제목 칸 ② 본문을 한 번씩 눌러 주세요 — 새 길이 안 될 때예요 · v17 부터 그 줄 끝과 끝 요약에 '에디터 길 ○○'(안 된 까닭)이 붙어요 — 그 글자를 Claude 에게 알려 주세요) → "
    f"{GAP[0]}~{GAP[1]}초 쉬고 다음 글 → 한 번에 {RUN_MAX}편까지 → 끝나면 할 일 줄이 체크되고 화면에 요약이 남아요. 화면을 켜 둔 채 그 탭에 두세요. "
    "(마지막 글이 발행되면 네이버가 글 화면으로 넘어가 요약이 안 보일 수 있어요 — 그래서 마지막 글은 발행 전에 요약 줄을 먼저 보이고, "
    "할 일 탭 그 블로그 줄에 '✓ 오늘 하루치 끝 ○○:○○ — ○편 올림'이 남아요 · 할 일 탭은 다시 열거나 새로 고치면 바뀌어요)",
    "점검에 하나라도 걸리면 (사진이 많이 빠짐 · 제목/본문이 원고와 다름 · 포스트잇 · 카테고리 못 찾음 · 예약 시각 못 채움 · 제휴 고지 · 태그가 여럿 빠짐 · 가운데 정렬) 그 글은 발행하지 않고 멈춰요 — "
    "사진은 원고의 90% 넘고 2장까지, 태그는 1개(또는 10%)까지 빠진 것은 발행하고 요약 줄에 적어요. "
    "화면에 적힌 것을 고친 뒤 '고쳤어요 — 다시 점검하고 발행' 단추(또는 책갈피 한 번 더)를 누르면 다시 점검하고 이어 가요. 멈추려면 탭을 닫으면 돼요.",
    "예약 시각은 책갈피를 누른 때 기준으로 나눠요 — 첫 글은 20~45분 뒤, 다음 글은 40분~4시간씩 들쭉날쭉 (분은 10·20·40·50 · 07:30~23:00 · 넘치면 다음 날 아침 · 토·일도 그날). 화면 맨 위에 '오늘 예약 14:20 · 16:10 …'이 보여요. 멈춘 뒤 새 글쓰기 화면에서 다시 눌러도 남은 글은 같은 시각 그대로 (지난 시각만 새로).",
    f"하루 한 번이면 돼요: 저녁 8시 뒤에 누르면 지금 발행 없이 준비된 글을 모두 내일 07:30~23:00 에 예약해요 (블로그마다 하루 {DAY_MAX}편 · 한 번에 {RUN_MAX}편까지). "
    "그 뒤에 새로 쓴 글(속보·밤 글)은 할 일 탭에 '속보 n편 — 원하면 한 번 더'로만 보여요 — 안 눌러도 돼요.",
    "이 브라우저에서 스스로 이어가기가 안 되면 화면을 다시 열고 '글마다 한 번'으로 바꿔요 — 그때는 글 하나가 올라갈 때마다 '다음 글 N/M — 책갈피 한 번 더'가 뜨고, "
    "새 글쓰기 화면이 열리면 한 번씩만 눌러 주면 돼요 (나머지는 그대로 자동).",
    "가운데 블로그(데런픽·트로트) 글은 제목도 가운데로 맞춰요 (v8) — 안 되면 본문을 넣기 전에 멈추고 '제목 칸을 누른 채 도구줄 가운데'를 부탁해요. "
    "그래도 왼쪽이면 그 글은 발행하지 않고 보류한 뒤 다음 글로 가요 (같은 판에서 2편 연속 보류면 나머지는 요약에 적고 발행 — 끝 요약 '제목 가운데 안 됨 n편'). 라커룸(왼쪽)은 그대로예요.",
    "토·일도 평일처럼 올려요 (주인 11/24 — 토요일에 누르면 토요일 자리에 예약). 대시보드 점검에 걸린 글·새 방향과 안 맞는 글·이미 체크한 글은 올리지 않아요.",
    "네이버가 자동입력 방지·보호조치·이용 제한·한도 안내를 보이면 풀지 않고 바로 멈추고, 그 블로그의 하루치 한 번에는 24시간 쉬어요 (그동안 다시 눌러도 하지 않아요). "
    "다른 블로그는 그 블로그 프로필에서 같은 식으로 (한 번에 로그인된 블로그 하나의 글만 해요).",
)
RICH_V = 15  # 큰 따옴표 소제목·긴 선 표시(kkumi.MARK_RICH)를 알아보는 첫 판 — 책갈피가 보낸 v 가 이보다 낮으면(없어도) 표시를 빼고 줌 (12/23 검수)
LEN_MAX = 50500  # 11/28 꾸미기 v16 (대표 한 장) +0.2KB → 50.1KB · 49.9KB 가 아이패드에서 돎 — '글쓰기 한 번에'(writebm.LEN_MAX)와 같은 한도 — 꾸미기(29KB) + 껍데기 · 넘으면 ValueError (연결 탭이 503)
HEAD = "(async()=>{const W=window;if(W.__apr){W.__apb&&W.__apb();return}W.__apr=1;try{await("
TAIL = (")({u:'@@URL@@',k:'@@KEY@@',bl:JSON.parse('@@BLOGS@@')})}catch(e){const o=document.createElement('div');"
        "o.style.cssText='position:fixed;left:8px;right:8px;top:8px;z-index:2147483647;padding:14px;background:#111;color:#fff;"
        "font:16px/1.5 sans-serif;text-align:center';o.textContent='하루치 오류: '+e;(document.body||document.documentElement).appendChild(o)}W.__apr=0})()")


def _secret(db: Any) -> bytes:
    k = db.kv_get(KV_SECRET)
    if not k:
        k = secrets.token_hex(32)
        db.kv_set(KV_SECRET, k)
    return bytes.fromhex(k)


def key(db: Any) -> str:
    mac = hmac.new(_secret(db), b"autopub", hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def key_ok(db: Any, given: str | None) -> bool:
    return bool(given) and hmac.compare_digest(key(db).encode(), str(given).encode())


@lru_cache(maxsize=1)
def version() -> int:
    m = re.search(r"^const V = (\d+);", SRC.read_text(encoding="utf-8"), re.M)
    return int(m.group(1)) if m else 0


def _core(api: bool = False) -> str:
    """꾸미기 책갈피 코드 → 진행기가 부르는 함수 (머리 주석 뺌 · PATCHES · 붙여넣기 칸 뺌). api: 에디터 속 길(kkumi_api.js — 주인 12/23, 설정 kkumi_api)."""
    src = re.sub(r"\A\s*/\*.*?\*/\s*", "", kkumi.source(api), count=1, flags=re.S)
    for old, new in PATCHES + (API_PATCHES if api else ()):
        if src.count(old) != 1:
            raise ValueError(f"kkumi.js 에 없는 줄: {old.strip()[:40]}")
        src = src.replace(old, new)
    for a, b in CUTS:
        if src.count(a) != 1 or src.count(b) != 1 or src.index(a) > src.index(b):
            raise ValueError(f"kkumi.js 에 뺄 줄이 없음: {a.strip()[:40]}")
        src = src[:src.index(a)] + src[src.index(b) + len(b):]
    return src.rstrip().rstrip(";")


def _shell(api: bool = False) -> str:
    shell = re.sub(r"\A\s*/\*.*?\*/\s*", "", SRC.read_text(encoding="utf-8"), count=1, flags=re.S)
    for old, new in () if api else OFF_SHELL:  # 옛 진행기(시험 fixtures 의 v3·v4)에는 없는 줄 — 그때는 그대로 (지금 파일은 기본 판 지문 시험이 봄)
        if shell.count(old) > 1:
            raise ValueError(f"autopub.js 에 두 번 있는 줄: {old.strip()[:40]}")
        shell = shell.replace(old, new)
    if shell.count(SLOT) != 1:
        raise ValueError("autopub.js 에 꾸미기 자리가 없음")
    return shell.rstrip().rstrip(";")


@lru_cache(maxsize=2)
def runner(api: bool = False) -> str:
    """진행기 코드 (함수 식 하나 — 'async CFG => {…}' · 줄이기 전 · 시험·읽기용)."""
    return _shell(api).replace(SLOT, _core(api))


def _plain(api: bool = False) -> str:
    """줄인 진행기 (이름 줄이기 전 — 시험·읽기용): 껍데기는 한글 글을 Z('…') 로 (seoi.pack — 주소에서 한글 한 자가 9자 → 3자) · 꾸미기 코드는 줄이기만 (정규식 안에 따옴표가 있어 pack 하지 않음) ·
    v16: 한글 글을 글자 표로 다시 싸기(_repack)."""
    shell = seoi.pack(kkumi.minify(_shell(api), let=True))  # v8: 'const' → 'let' (꾸미기 책갈피와 같게 · 한 번 도는 함수라 뜻이 같음 — 제목 가운데 멈춤을 넣을 자리 ~600자)
    if shell.count(SLOT) != 1:
        raise ValueError("autopub.js 에 꾸미기 자리가 없음")
    return _squeeze(HEAD + _repack(_join(shell.replace(SLOT, _zcore(kkumi.minify(_core(api), let=True))))) + TAIL)


_SEL_OK = re.compile(r"""\"[\w\s.#*^$~|=\[\]'+>,:()-]*\[[\w-]+[*^$~|]?='[\w\s.#*^$~|=\[\]'+>,:()-]*\"""")  # 선택자 글자만 + [속성='…'] 이 하나는 있음
_SEL_ATTR = re.compile(r"\[([\w-]+[*^$~|]?=)'([A-Za-z_][\w-]*)'\]")
# v18 검수: 작은따옴표로 쓴 선택자 글의 [속성="이름"] · [속성="이름" i] 도 따옴표 없이 (큰따옴표 하나가 주소에서 3자 — 붙여넣기 까닭 글을 넣을 자리)
_SEL_OK2 = re.compile(r"""'[\w\s.#*^$~|=\[\]"+>,:()-]*\[[\w-]+[*^$~|]?="[\w\s.#*^$~|=\[\]"+>,:()-]*'""")
_SEL_ATTR2 = re.compile(r"""\[([\w-]+[*^$~|]?=)"([A-Za-z_][\w-]*)"( i)?\]""")


def _unused(toks: list[tuple[str, str]], i: int, name: str) -> bool:
    """toks[i] 의 '{' 부터 짝 '}' 까지 name 이라는 이름이 한 번도 안 나오면 True (글·정규식 안은 이름이 아님 · 틀 글(`…${}`)이 있으면 안에 이름이 숨을 수 있어 False)."""
    depth = 0
    for k, v in toks[i:]:
        if (k, v) == ("p", "{"):
            depth += 1
        elif (k, v) == ("p", "}"):
            depth -= 1
            if not depth:
                return True
        elif v == name or v[:1] == "`":
            return False
    return False


def _squeeze(code: str) -> str:
    """v18 (12/26 — 사진 넣기 길을 넓힌 만큼 주소를 줄임 · 뜻은 그대로): 인자 없는 화살표 '()=>' → '_=>' (코드에 '_' 라는 이름이 없을 때만 · jsmangle 은 '_' 를 안 바꾸고 새 이름으로도 안 씀 —
    'async()=>' 와 이름·수 바로 뒤는 빈칸이 들어 이득이 없어 그대로) · 천 단위 수 3000 → 3e3 (같은 값) ·
    큰따옴표로 쓴 CSS 선택자 글의 [속성='이름'] → [속성=이름] + 작은따옴표 글로 (값이 CSS 이름 꼴이면 따옴표 없이도 같은 선택자 — 주소에서 큰따옴표 3자·작은따옴표 1자 ·
    선택자 글자만으로 된 글일 때만 · 이미 kkumi.js 가 [class*=rep-image] 처럼 씀) · 작은따옴표 선택자 글의 [속성=\"이름\"] 도 같게 (v18 검수).
    바뀌는 글 목록은 시험이 고정 (tests/test_dash_kkumi_v20.py — 선택자가 아닌 글이 걸리면 거기서 보임)."""
    try:
        toks, at = jsmangle._scan(code)
    except ValueError:
        return code
    lone = ("id", "_") not in toks
    out, pos = [], 0
    for i, (k, v) in enumerate(toks):
        new, end = None, at[i] + len(v)
        if k == "str" and v[0] == '"' and _SEL_OK.fullmatch(v) and "'" not in (w := _SEL_ATTR.sub(r"[\1\2]", v[1:-1])):
            new = f"'{w}'"
        elif k == "str" and _SEL_OK2.fullmatch(v):
            new = _SEL_ATTR2.sub(r"[\1\2\3]", v)
        elif k == "num" and re.fullmatch(r"[1-9]\d*000+", v):
            new = f"{v.rstrip('0')}e{len(v) - len(v.rstrip('0'))}"
        elif lone and (k, v) == ("p", "(") and toks[i + 1:i + 3] == [("p", ")"), ("p", "=>")] and at[i + 1] == at[i] + 1 \
                and not (i and toks[i - 1][0] in ("id", "num") and at[i - 1] + len(toks[i - 1][1]) == at[i]):
            new, end = "_", at[i] + 2
        elif (k, v) == ("p", "(") and i and toks[i - 1][1] == "catch" and toks[i + 1][0] == "id" and [t[1] for t in toks[i + 2:i + 4]] == [")", "{"] \
                and _unused(toks, i + 3, toks[i + 1][1]):
            new, end = "", at[i + 2] + 1  # 오류 값을 안 쓰는 catch 는 이름 없이: catch(e){…} → catch{…} (ES2019 · 사파리 11.1부터 — v18 검수)
        if new is not None and len(new) < end - at[i]:
            out.append(code[pos:at[i]] + new)
            pos = end
    out.append(code[pos:])
    return "".join(out)


@lru_cache(maxsize=2)
def _code(api: bool = False) -> str:
    """책갈피에 싣는 진행기: _plain + 이름 줄이기 (v16 — jsmangle)."""
    return _mangle(_plain(api))


def _mangle(code: str) -> str:
    """v16 (주인 12/24 — 에디터 속 길을 책갈피 한도 안으로): 선언된 이름을 짧게 (jsmangle). 못 다루는 문법이면 그대로 (길이 검사가 잡음)."""
    try:
        return jsmangle.mangle(code)
    except ValueError:
        return code


# v16: 한글 글을 더 짧게 — 자주 쓰는 글자 20개는 한 글자(G~Z) · 그다음 216개는 두 글자(A~F + 36진 한 글자) · 글자 표(ZT)는 책갈피에 한 번만 (글자마다 36진 세 글자).
# 표에 없는 한글·기호는 ~xxxx · 그 밖(따옴표·역슬래시·대문자 등)은 .xx · 빈칸은 _ . 한글이 든 정규식 /…/g 는 RegExp(Z('…'),'g') 로, 큰따옴표 글도 Z('…') 로.
ZT_SLOT = "@@ZT@@"
_ZPLAIN = set("abcdefghijklmnopqrstuvwxyz0123456789-!*();,/?:@&=+$")
_ZOLD = re.compile(r"([A-I])(..)|J(....)|\.(..)|_")
_HANGUL = re.compile("[가-힣]")
_B36 = "0123456789abcdefghijklmnopqrstuvwxyz"
_STR_ESC = re.compile(r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)", re.S)


def _unz_old(s: str) -> str:
    def f(m: re.Match[str]) -> str:
        if m.group(1):
            return chr(0xAC00 + (ord(m.group(1)) - 65) * 1296 + int(m.group(2), 36))
        return chr(int(m.group(3) or m.group(4), 16)) if m.group(3) or m.group(4) else " "
    return _ZOLD.sub(f, s)


def _unstr(tok: str) -> str | None:
    """따옴표 글 토큰 → 실제 글 (모르는 역슬래시 꼴이면 None — 그 글은 그대로 둠)."""
    bad = False

    def f(m: re.Match[str]) -> str:
        nonlocal bad
        e = m.group(1)
        if e[0] in "ux" and len(e) > 1:
            return chr(int(e[1:], 16))
        if e in "'\"\\/":
            return e
        if e == "n":
            return "\n"
        bad = True
        return ""
    out = _STR_ESC.sub(f, tok[1:-1])
    return None if bad else out


def zpack(text: str, table: str) -> str:
    out = []
    for ch in text:
        i = table.find(ch) if "가" <= ch <= "힣" else -1
        if 0 <= i < 20:
            out.append(chr(71 + i))
        elif 20 <= i < 236:
            out.append("ABCDEF"[(i - 20) // 36] + _B36[(i - 20) % 36])
        elif ch == " ":
            out.append("_")
        elif ch in _ZPLAIN:
            out.append(ch)
        elif ord(ch) < 256:
            out.append(f".{ord(ch):02x}")
        elif ord(ch) <= 0xFFFF:
            out.append(f"~{ord(ch):04x}")
        else:
            raise ValueError("zpack: 못 싣는 글자")
    return "".join(out)


def unz(s: str, table: str) -> str:
    """책갈피 Z 와 같은 풀기 (시험·읽기용)."""
    def f(m: re.Match[str]) -> str:
        if m.group(1):
            return table[int(m.group(1) + m.group(2), 36) - 340]
        if m.group(3) or m.group(4):
            return chr(int(m.group(3) or m.group(4), 16))
        return " " if m.group(0) == "_" else table[ord(m.group(0)) - 71]
    return re.sub(r"([A-F])(.)|~(....)|\.(..)|[G-Z_]", f, s)


def ztable(code: str) -> str:
    """책갈피 코드(주소로 바꾸기 전)에 실린 글자 표."""
    m = re.search(r"'((?:[0-9a-z]{3})*)'\.match\(/\.\.\./g\)", code)
    return "".join(chr(0xAC00 + int(m.group(1)[i:i + 3], 36)) for i in range(0, len(m.group(1)), 3)) if m else ""


def _repack(code: str) -> str:
    if ZT_SLOT not in code:  # 옛 껍데기(시험용 tests/fixtures/autopub_v3·v4.js — 옛 Z 풀기)는 그대로
        return code
    toks, at = jsmangle._scan(code)
    edits: list[tuple[int, int, str, str]] = []  # (처음, 끝, 글, 정규식 플래그 — 글이면 '')
    i = 0
    while i < len(toks):
        k, v = toks[i]
        if k == "id" and v == "Z" and i + 3 < len(toks) and toks[i + 1] == ("p", "(") and toks[i + 2][0] == "str" and toks[i + 3] == ("p", ")") \
                and not (i and toks[i - 1] == ("p", ".")):
            edits.append((at[i], at[i + 3] + 1, _unz_old(toks[i + 2][1][1:-1]), ""))
            i += 4
            continue
        if k == "str" and _HANGUL.search(v) and (t := _unstr(v)) is not None:
            prev = toks[i - 1] if i else ("", "")
            nxt = toks[i + 1] if i + 1 < len(toks) else ("", "")
            if not (prev == ("p", ",") and nxt == ("p", ":")) and not (prev == ("p", "{") and nxt == ("p", ":")):  # 객체 열쇠는 그대로
                edits.append((at[i], at[i] + len(v), t, ""))
        elif k == "re" and _HANGUL.search(v):
            j = v.rindex("/")
            edits.append((at[i], at[i] + len(v), v[1:j], v[j + 1:] or " "))
        i += 1
    freq = Counter(ch for _, _, t, _ in edits for ch in t if "가" <= ch <= "힣")
    table = "".join(ch for ch, _ in sorted(freq.items(), key=lambda x: (-x[1], x[0])))[:236]
    out, pos = [], 0
    for a, b, t, fl in edits:
        z = f"Z('{zpack(t, table)}')"
        out.append(code[pos:a] + (f"RegExp({z}" + (f",'{fl}')" if fl.strip() else ")") if fl else z))
        pos = b
    out.append(code[pos:])
    done = "".join(out)
    if done.count(ZT_SLOT) != 1:
        raise ValueError("autopub.js 에 글자 표 자리가 없음")
    return done.replace(ZT_SLOT, "".join(_B36[(c := ord(ch) - 0xAC00) // 1296] + _B36[c // 36 % 36] + _B36[c % 36] for ch in table))


def _join(code: str) -> str:
    """v8: '}' 로 끝난 줄은 다음 줄과 바로 붙임 (주소에서 줄바꿈은 %0A 세 글자 · ~330자). 다음 줄이 ( [ / + - ` 로 시작하면 뜻이 바뀔 수 있어 그대로 —
    그 밖에 줄바꿈에 기대던 문장(객체·함수 식 끝의 ';' 빠짐)은 붙이면 문법 오류가 되어 시험(node 로 읽기)이 잡는다."""
    return re.sub(r"\}\n(?![(\[/+\-`])", "}", code)


# v5: 꾸미기 코드의 한글 '…' 글도 Z('…') 로 (주소에서 한 자 9자 → 3자 · 포스트잇·본문 다시 누름·예약 계획을 넣을 자리) — 정규식 안 따옴표가 있어 seoi.pack 은 못 씀 →
# 문법상 값 자리( ( , = : ? + [ ! return 뒤)에서 시작하고 안에 따옴표·역슬래시·줄바꿈이 없고 ] 가 바로 뒤따르지 않는 작은따옴표 글만 (kkumi.js 정규식에는 따옴표·공백 없음 — kkumi.py 머리말)
_ZLIT = re.compile(r"(^|[(,=:?+\[!]|return)'([^'\"\\\n]*[가-힣][^'\"\\\n]*)'(?!\])")  # 선택자 안 '…'] (큰따옴표 글 속) 는 그대로


def _zcore(core: str) -> str:
    def sub(m: re.Match[str]) -> str:
        z = seoi.pack_text(m.group(2))
        head = m.group(1) + (" " if m.group(1) == "return" else "")  # return'…' → return Z('…') (붙이면 returnZ — 이름이 됨)
        return head + (f"Z('{z}')" if z is not None else f"'{m.group(2)}'")
    return _ZLIT.sub(sub, core)


def _blogs() -> str:
    """책갈피에 싣는 블로그 표 [[네이버 아이디, 블로그 열쇠], …] — 이름은 진행기가 안 써서 뺌 (v17 검수 12/25 · 한글 한 자가 주소에서 9자)."""
    return json.dumps([x[:2] for x in json.loads(seoi.blogs_json())], separators=(",", ":"))


def bookmarklet(endpoint: str, k: str, api: bool = False) -> str:
    """javascript: 주소 — 진행기 통째 + 주소·열쇠·블로그 표 (따옴표·역슬래시 없는 글자만)."""
    if not re.fullmatch(r"https://[A-Za-z0-9.\-:]+/[A-Za-z0-9_/\-]+", endpoint) or not re.fullmatch(r"[A-Za-z0-9_\-]+", k):
        raise ValueError("bad endpoint or key")
    return "javascript:" + kkumi.encode_short(_code(api).replace("@@URL@@", endpoint).replace("@@KEY@@", k).replace("@@BLOGS@@", _blogs()))


# ── 그날 기록
def _day(now: float, tz: ZoneInfo) -> str:
    return datetime.fromtimestamp(now, tz).strftime("%Y-%m-%d")


def _num(v: Any) -> float:
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else 0.0


def _load(db: Any, day: str) -> dict[str, Any]:
    try:
        v = json.loads(db.kv_get(DAY_KEY + day) or "{}")
    except (TypeError, ValueError):
        v = {}
    v = v if isinstance(v, dict) else {}

    def d(k: str) -> dict[str, Any]:
        return v[k] if isinstance(v.get(k), dict) else {}

    return {"tried": {str(k): str(x) for k, x in d("tried").items()}, "stops": {str(k): int(_num(x)) for k, x in d("stops").items()},
            "last": {str(k): _num(x) for k, x in d("last").items()}, "gap": {str(k): _num(x) for k, x in d("gap").items()},
            "run": {str(k): {"n": int(_num(x.get("n"))), "last": _num(x.get("last"))} for k, x in d("run").items() if isinstance(x, dict)},
            "end": {str(k): _num(x) for k, x in d("end").items()},  # 판이 끝난 때 {블로그: 시각} (v17 검수 12/25 — 마지막 글 발행 뒤 화면이 옮겨져 끝 요약을 못 봐도 할 일 탭에)
            "res": [r for r in (v.get("res") if isinstance(v.get("res"), list) else []) if isinstance(r, dict)][-RES_MAX:]}


def _save(db: Any, day: str, v: dict[str, Any]) -> None:
    db.kv_set(DAY_KEY + day, json.dumps(v, ensure_ascii=False, separators=(",", ":")))
    try:
        prev = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        db.kv_delete_prefix(DAY_KEY, keep=lambda k, _v: k in (DAY_KEY + day, DAY_KEY + prev))
    except (ValueError, AttributeError):
        pass


def _run_n(c: dict[str, Any], blog: str, now: float) -> int:
    """이번 판에 그 블로그에서 올린(누른) 글 수 — 마지막 글 뒤 RUN_IDLE_S 가 지났으면 새 판(0)."""
    r = c["run"].get(blog)
    return r["n"] if r and now - r["last"] <= RUN_IDLE_S else 0


def held(db: Any, now: float) -> dict[str, str]:
    """발행을 눌러 본 글 (hold·ok·unsure) — HELD_S 동안. 그날 기록(autopub:day)은 이틀만 남아, 확인 못 한 글이 다음 날 다시 나오는 것을 막는다."""
    try:
        v = json.loads(db.kv_get(KV_HELD) or "{}")
    except (TypeError, ValueError):
        v = {}
    return {str(k): str(x.get("r")) for k, x in (v if isinstance(v, dict) else {}).items()
            if isinstance(x, dict) and isinstance(x.get("at"), int | float) and now - x["at"] < HELD_S}


def _held_add(db: Any, rid: str, r: str, now: float) -> None:
    try:
        v = json.loads(db.kv_get(KV_HELD) or "{}")
    except (TypeError, ValueError):
        v = {}
    v = {k: x for k, x in (v if isinstance(v, dict) else {}).items() if isinstance(x, dict) and isinstance(x.get("at"), int | float) and now - x["at"] < HELD_S}
    v[rid] = {"r": r, "at": int(now)}
    db.kv_set(KV_HELD, json.dumps(v, separators=(",", ":")))


# ── 쉼 (네이버 보호·제한 안내 뒤 24시간)
def cooled(db: Any, now: float) -> dict[str, float]:
    try:
        v = json.loads(db.kv_get(KV_COOL) or "{}")
    except (TypeError, ValueError):
        v = {}
    return {b: float(x["until"]) for b, x in (v if isinstance(v, dict) else {}).items()
            if b in NAMES and isinstance(x, dict) and isinstance(x.get("until"), int | float) and x["until"] > now}


def cool(db: Any, blog: str, why: str, *, now: float) -> float:
    """그 블로그를 COOL_S 쉼 (이미 쉬는 중이면 늘리지 않음 — 처음 본 때부터 24시간). 돌려줌: 끝나는 시각."""
    have = cooled(db, now)
    if blog in have:
        return have[blog]
    try:
        v = json.loads(db.kv_get(KV_COOL) or "{}")
    except (TypeError, ValueError):
        v = {}
    v = {b: x for b, x in (v if isinstance(v, dict) else {}).items() if b in have}  # 지난 것은 지움
    v[blog] = {"until": now + COOL_S, "at": now, "why": why[:60]}
    db.kv_set(KV_COOL, json.dumps(v, ensure_ascii=False, separators=(",", ":")))
    return now + COOL_S


def cool_text(blog: str, until: float, tz: ZoneInfo) -> str:
    d = datetime.fromtimestamp(until, tz)
    return f"네이버 보호·제한 안내로 {NAMES.get(blog, blog)} 하루치 한 번에는 {d.month}/{d.day} {d:%H:%M}까지 쉬어요 — 그동안은 직접 올려 주세요"


# ── 올려도 되는 글
def unfit(i: dict[str, Any]) -> str:
    """그 줄을 스스로 올리면 안 되는 까닭 ('' = 올려도 됨). 대시보드가 막은 글은 절대 올리지 않는다 (주인 11/23)."""
    p = i.get("paste")
    if not isinstance(p, dict) or p.get("stale") or not p.get("html"):
        return "만드는 중이거나 점검에 걸린 글"
    d = i.get("direction")
    if isinstance(d, dict) and d.get("fit") is False:  # Blog-Auto 새 한 분야 방향 판정 (주인 11/23 — 옛 방향 대기 글은 스스로 올리지 않음)
        return f"새 방향과 안 맞음 — 올리지 않음 ({d.get('why') or '까닭 모름'})"
    g = i.get("gate")
    if not isinstance(g, dict) or g.get("ok") is not True:
        return "올리기 전 자동 점검을 통과하지 않은 글"
    if UNFIT_RE.search(f"{i.get('title') or ''} {i.get('note') or ''}"):
        return "대시보드에 올리지 않는 글로 적힌 글"
    html = str(p["html"])
    if any(h in html for h in AFF_HOSTS) and not DISC_RE.search(_TAG.sub("", html)):
        return "제휴 링크가 있는데 고지 줄이 없는 글"
    return ""


def misfits(rv: Any, blog: str) -> list[dict[str, Any]]:
    """그 블로그의 아직 안 한 발행·예약 줄 가운데 새 방향과 안 맞는 줄 (direction.fit 거짓 — 화면 한 줄용)."""
    if not isinstance(rv, dict) or not rv.get("today"):
        return []
    return [i for s in rv.get("slots") or [] for i in s.get("items") or []
            if i.get("group") in GROUPS and i.get("blog") == blog and not i.get("done")
            and isinstance(i.get("direction"), dict) and i["direction"].get("fit") is False]


# 12/08 주인 결정: 블로그별 황금시간대 앞당기기 + 실시간 즉시·속보 글 개수 추적 & 최적 업로드 시각 세팅
GOLDEN_TO: dict[str, tuple[int, int]] = {"hotdeal": (19, 30), "issue": (16, 50), "finance": (17, 50)}
RATING_RE = re.compile(r"시청률|첫\s*방|본방|막방|최종회|결방|재방송|편성표|방송\s*시간|몇\s*부작|몇\s*시"
                       r"|종영|자체\s*최고|분당\s*최고|화제성")  # 주인 12/30 D5: + Blog-Auto routine.DRAMA_RATING_RE 낱말·종영
BREAKING_RE = re.compile(r"속보|⚡|🔥|확정|계약|이적|대상|수상|자체\s*최고")
# 주인 12/30 D5 (Blog-Auto 1c361152 routine.time_kind 의 '배우·드라마 카테고리 + 방송 낱말'을 제목만으로): 드라마·예능 낱말에 회차·결말·반등·
# 역주행 같은 방송 사건 낱말이 함께일 때, 드라마 이름만 든 제목이면 회차·결말 낱말에 반등·숫자 % 가 함께일 때('3회 만에 반등')만 —
# '드라마 속 코트'(패션)·'신곡 역주행'·'음방 2회 1위'·'팬미팅 3회'(팬덤)는 밤으로 안 감
DRAMA_GENRE_RE = re.compile(r"드라마|예능|[월화수목금토일]{2}\s*극|일일\s*극|주말\s*극|미니\s*시리즈|시트콤|시즌\s*\d|(?<!음악)(?<!음악\s)방송")
DRAMA_CORE_RE = re.compile(r"(?<![제\d])(?<!제\s)\d+\s*회(?![사원장관의계])|회차|첫\s*회|결말|편성|출연진")
DRAMA_CHART_RE = re.compile(r"역주행|반등")
DRAMA_PCT_RE = re.compile(r"\d+(?:\.\d+)?\s*%")  # 회차 낱말과 함께일 때만 ('4회 만에 10%' — '드라마 속 코트 50% 할인'은 아님)


def drama_title(title: str) -> bool:
    """데런픽 드라마·방송 글 제목인가 (주인 12/30 D5 — 방송 당일 밤 21~23시)."""
    t = str(title or "")
    if RATING_RE.search(t):
        return True
    core, chart = bool(DRAMA_CORE_RE.search(t)), bool(DRAMA_CHART_RE.search(t))
    return (core and (chart or bool(DRAMA_PCT_RE.search(t)))) or ((core or chart) and bool(DRAMA_GENRE_RE.search(t)))


def day_end(blog: str = "", title: str = "") -> tuple[int, int]:
    """그 블로그의 하루 황금 마감 시각 (주인 12/08: 라커룸 ~19:30 · 데런픽 ~16:50 · 트로트 ~17:50).
    데런픽 드라마·방송 글은 ~22:50 (주인 12/30 D5 '밤 21~23시' — Blog-Auto routine.pick_time night 칸 21:10~22:50 · 12/08 은 시청률 ~21:50)."""
    if blog == "issue" and title and drama_title(title):
        return (22, 50)
    return GOLDEN_TO.get(blog, DAY_H[1])


def is_breaking(row: dict[str, Any]) -> bool:
    """실시간 속보·급등 글 여부 (제목·메모의 속보/⚡/🔥 또는 hot=True)."""
    if row.get("hot") is True:
        return True
    txt = f"{row.get('title') or ''} {row.get('note') or ''}"
    return bool(BREAKING_RE.search(txt))


def is_live(row: dict[str, Any]) -> bool:
    """즉시 발행 대상 글 여부 (pubnow=True 또는 '발행' 묶음의 신선한 속보 글)."""
    if row.get("pubnow") is True:
        return True
    if row.get("group") == "발행" and is_breaking(row):
        fr = row.get("fresh")
        if fr is None or (isinstance(fr, int | float) and not isinstance(fr, bool) and float(fr) >= 0.7):
            return True
    return False


def ready(rv: Any, blog: str, tried: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """routine.view() 값에서 그 블로그의 '스스로 올려도 되는' 대기 글 — 속보·즉시 발행(신선도순) 먼저, 이어서 예약 시각 차례. 오늘 목록이 아니면 []."""
    if not isinstance(rv, dict) or not rv.get("today"):
        return []
    out = []
    for s in rv.get("slots") or []:
        for i in s.get("items") or []:
            if (i.get("group") in GROUPS and i.get("blog") == blog and not i.get("done") and (m := ROW_RE.match(str(i.get("id") or "")))
                    and m.group(1) == blog and i["id"] not in (tried or {}) and not unfit(i)):
                out.append(i)
    return sorted(out, key=lambda i: (
        not is_live(i),
        not (is_live(i) and is_breaking(i)),
        -(float(i["fresh"]) if is_live(i) and isinstance(i.get("fresh"), int | float) and not isinstance(i.get("fresh"), bool) else 0.0),
        str((i.get("when") or {}).get("at") or "") if isinstance(i.get("when"), dict) else "",
    ))


# ── 누른 때 기준 예약 계획 (주인 11/23 13:45 · 11/24 불규칙 · 12/08 블로그별 황금시간대 앞당기기 + 실시간 즉시·속보 자동 간격)
FIRST_MIN, CLASH_MIN, LATE_MIN = (20, 45), 40, 12
PUBNOW_STEP = (40, 50)  # 즉시 발행 글 여러 편일 때 앞 글과 40~50분 간격 자동 예약 (주인 12/08)
GAPS = (("short", (40, 55), 0.30), ("mid", (70, 125), 0.44), ("long", (145, 200), 0.26))  # 12/08 앞당김: 황금시간대 안 자연스러운 혼합
GAP_DIFF, NEAR_MIN, MIN_REPEAT = 20, 20, 2  # 이웃 간격 차이 · 다른 블로그와 · 같은 분 하루 두 번까지
SPREAD = (0.75, 1.05)  # 12/08 앞당김: 황금시간대 안에 고루 배치
DAY_H = ((7, 30), (22, 50))  # 절대 상한 (블로그별 기본 마감은 GOLDEN_TO)
MINUTES = (10, 20, 40, 50)  # 이것만 (주인 11/24 — 정각·30분 없음 · Blog-Auto reserve_plan.MINUTES 와 같게)
# 하루치 모드 (주인 11/25): 이 시각 뒤에 누르면 지금 발행 없이 내일 하루치를 모두 예약 · 블로그마다 하루 상한 · 누른 때부터 이만큼 안만 예약
NIGHT_FROM = (20, 0)
NIGHT_FIRST = (7, 10, 35)  # 저녁에 누르면 내일 첫 글 = 07:10 + 0~35분 + FIRST_MIN (07:30~08:40 쯤)
FIRST_BY = (8, 40)


def night(x: datetime) -> bool:
    """하루치 모드 — 20:00~23:59 에 누름 (내일 하루치를 모두 예약 · 지금 발행 없음)."""
    return (x.hour, x.minute) >= NIGHT_FROM


def _old(i: dict[str, Any], day: str, tz: ZoneInfo) -> bool:
    """누른 날(day, 대시보드 시간대)보다 앞날에 쓴 글 — 줄의 saved(Blog-Auto v2 posts saved_at · 임시저장 시각)로만 봄. 모르면 새 글."""
    s = str(i.get("saved") or "")
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return False
    d = d.astimezone(tz) if d.tzinfo else d
    return f"{d:%Y-%m-%d}" < day


def late_last(rows: list[dict[str, Any]], day: str, tz: ZoneInfo) -> tuple[list[dict[str, Any]], set[str]]:
    """하루치 모드 차례 (주인 11/26 '하루 지난 속보는 내일 예약 맨 뒤로'): 앞날에 쓰고 못 올린 글(속보·🔥·남은 글)은 그날 쓴 새 글 뒤로 —
    두 묶음 안 차례는 그대로. (새 차례, 뒤로 보낸 글 id)."""
    old = [i for i in rows if _old(i, day, tz)]
    return [i for i in rows if i not in old] + old, {str(i["id"]) for i in old}


def _plans(db: Any) -> dict[str, dict[str, Any]]:
    try:
        v = json.loads(db.kv_get(KV_PLAN) or "{}")
    except (TypeError, ValueError):
        v = {}
    out: dict[str, dict[str, Any]] = {}
    for b, x in (v if isinstance(v, dict) else {}).items():
        if b in NAMES and isinstance(x, dict):
            sl = x.get("slots") if isinstance(x.get("slots"), dict) else {}
            us = x.get("used") if isinstance(x.get("used"), list) else []
            nw = x.get("now") if isinstance(x.get("now"), dict) else {}
            out[b] = {"slots": {str(k): str(t) for k, t in sl.items() if _dt(t)}, "used": [str(t) for t in us if _dt(t)]}
            if nw.get("id") and nw.get("day"):  # 지금 발행할 첫 글 (v7 · 그날만)
                out[b]["now"] = {"id": str(nw["id"]), "day": str(nw["day"])}
    return out


def _dt(t: Any) -> datetime | None:
    try:
        return datetime.strptime(str(t), "%Y-%m-%dT%H:%M")
    except ValueError:
        return None


def _fit(d: datetime, rng: Any = random, end_hm: tuple[int, int] | None = None) -> datetime:
    """블로그 황금시간대 밖이면 그날·다음 날 아침 (07:30 + 0~50분)으로 (토·일도 같게)."""
    (h0, m0), (h1, m1) = DAY_H[0], (end_hm or DAY_H[1])
    for _ in range(10):
        start, end = d.replace(hour=h0, minute=m0), d.replace(hour=h1, minute=m1)
        if d < start:
            d = start + timedelta(minutes=rng.randint(0, 50))
            continue
        if d > end:
            d = (d + timedelta(days=1)).replace(hour=h0, minute=m0) + timedelta(minutes=rng.randint(0, 50))
            continue
        break
    return d


def _ok_min(m: int) -> bool:
    return m in MINUTES


def _gap(rng: Any, prev: float | None, spread: float) -> float:
    """다음 간격(분) — 종류를 섞고, 앞 간격과 GAP_DIFF 넘게 다르게."""
    g = 0.0
    for _ in range(20):
        lo, hi = rng.choices([b for _n, b, _p in GAPS], weights=[p for *_x, p in GAPS])[0]
        g = rng.uniform(lo, hi) * (1.0 if lo < 70 else spread)
        if prev is None or abs(g - prev) > GAP_DIFF + 10:  # 10분 자리로 옮겨도 차이가 남게 여유
            return g
    return g


def _pubnow_next(prev: datetime, late: datetime, mine: list[datetime], others: list[datetime], until: datetime,
                 *, end_hm: tuple[int, int] = DAY_H[1], target_gap: int = 45, cap: int = LIVE_DAY_MAX) -> datetime | None:
    """즉시·속보 글 여러 편일 때 앞 글(prev) 뒤 40~50분 간격 10분 자리 (주인 12/08 · 블로그 황금시간대 안 우선 · 넘치면 다음 날 출근길 07:40~)."""
    start = max(prev + timedelta(minutes=PUBNOW_STEP[0]), late + timedelta(minutes=1))
    cur = start.replace(second=0, microsecond=0)
    if cur.minute % 10:
        cur += timedelta(minutes=10 - cur.minute % 10)
    cands: list[datetime] = []
    for step in range(24):
        x = cur + timedelta(minutes=10 * step)
        if x > until or not ((7, 0) <= (x.hour, x.minute) <= end_hm):
            continue
        if any(abs((x - b).total_seconds()) < PUBNOW_STEP[0] * 60 for b in mine):
            continue
        if sum(1 for b in mine if b.date() == x.date()) >= cap:
            continue
        cands.append(x)
    # 오늘 황금시간대를 넘겨 자리가 없으면 다음 날 출근길(07:40~)로 자동 이월
    if not cands:
        nxt = (prev + timedelta(days=1)).replace(hour=7, minute=40, second=0, microsecond=0)
        for step in range(36):
            x = nxt + timedelta(minutes=10 * step)
            if x > until or not ((7, 30) <= (x.hour, x.minute) <= end_hm):
                continue
            if any(abs((x - b).total_seconds()) < PUBNOW_STEP[0] * 60 for b in mine):
                continue
            if sum(1 for b in mine if b.date() == x.date()) >= cap:
                continue
            cands.append(x)
    if not cands:
        return None
    in_win = [x for x in cands if x.date() == prev.date() and PUBNOW_STEP[0] <= (x - prev).total_seconds() / 60 <= PUBNOW_STEP[1] + 5]
    pool = in_win or cands

    def far(x: datetime) -> bool:
        return all(not (x.date() == b.date() and abs((x - b).total_seconds()) < NEAR_MIN * 60) for b in others)

    for pred in (lambda x: _ok_min(x.minute) and far(x), lambda x: _ok_min(x.minute), far, lambda x: True):
        hit = [x for x in pool if pred(x)]
        if hit:
            if in_win:
                return min(hit, key=lambda x: abs((x - prev).total_seconds() / 60 - target_gap))
            return hit[0]
    return pool[0]


def _place_live(blog: str, now_rows: list[dict[str, Any]], n: datetime, late: datetime, until: datetime,
                taken_dts: list[datetime], keep: dict[str, str], busy: list[datetime], others: list[datetime],
                nw: dict[str, str] | None) -> tuple[dict[str, str] | None, dict[str, str]]:
    """실시간 즉시·속보 글 개수와 블로그 황금시간대에 맞춰 첫 글(지금) + 2번째~ 글(40~50분 자동 간격)을 계산한다."""
    if not now_rows:
        return nw, {}
    # 실시간 개수 반영: 즉시·속보가 4편 이상 몰리면 40분 쪽으로 촘촘히 압축, 2~3편이면 45분 중심
    n_live = len(now_rows)
    target_gap = 40 if n_live >= 4 else 45
    # 현재 시각이 황금시간대(또는 20:30~21:50 속보 창 · 드라마·방송 글은 ~22:50 — 주인 12/30 D5) 안인지
    max_end = max(day_end(blog, str(i.get("title") or "")) for i in now_rows)
    # 20:30 정시 알림 창(20:00~22:50)의 명시 pubnow/속보는 식기 전에 오늘 처리 허용
    eff_now_end = max(max_end, (21, 50) if any(is_breaking(i) or i.get("pubnow") is True for i in now_rows) else max_end)
    if not ((7, 0) <= (n.hour, n.minute) <= eff_now_end):
        return None, {}
    first_pid = str(now_rows[0]["id"])
    clash_now = any(abs((n - b).total_seconds()) < CLASH_MIN * 60 for b in taken_dts)
    if nw and nw["id"] in {str(i["id"]) for i in now_rows}:
        pass
    elif not clash_now and first_pid not in keep and sum(1 for b in busy if b.date() == n.date()) < LIVE_DAY_MAX:
        nw = {"id": first_pid, "day": f"{n:%Y-%m-%d}"}
    else:
        nw = None
    out: dict[str, str] = {}
    mine_pn = sorted(busy + ([n] if nw and n not in busy else []))
    anchor = n if nw else max([d for d in taken_dts if abs((n - d).total_seconds()) < CLASH_MIN * 60], default=n)
    for i in now_rows:
        k = str(i["id"])
        if nw and k == nw["id"]:
            continue
        if k in keep:
            anchor = max(anchor, _dt(keep[k]) or anchor)
            out[k] = keep[k]
            continue
        base_end = day_end(blog, str(i.get("title") or ""))
        need_ext = (i.get("pubnow") is True or is_breaking(i)) and (
            n.hour >= 20 or (anchor + timedelta(minutes=PUBNOW_STEP[1]) > anchor.replace(hour=base_end[0], minute=base_end[1]))
        )
        row_end = max(base_end, (21, 50) if need_ext else (0, 0))
        d = _pubnow_next(anchor, late, mine_pn, others, until, end_hm=row_end, target_gap=target_gap)
        if d is None:
            break
        at_s = d.strftime("%Y-%m-%dT%H:%M")
        out[k] = at_s
        mine_pn.append(d)
        anchor = d
    return nw, out


def live_plan(db: Any, blog: str, rows: list[dict[str, Any]], now: float, tz: ZoneInfo, *,
              taken: list[str] | None = None, near: list[str] | None = None) -> dict[str, Any]:
    """대시보드 실시간 미리보기용(kv 쓰기 없음): 현재 즉시·속보 글 개수와 최적 업로드 시각을 계산한다."""
    allp = _plans(db)
    pl = allp.get(blog, {"slots": {}, "used": []})
    n = datetime.fromtimestamp(now, tz).replace(tzinfo=None, second=0, microsecond=0)
    now_rows = [i for i in rows if is_live(i)]
    breaking_n = sum(1 for i in now_rows if is_breaking(i))
    end_hm = day_end(blog)
    win = f"{end_hm[0]:02d}:{end_hm[1]:02d}"
    if not now_rows:
        return {"slots": {}, "live_n": 0, "breaking_n": 0, "window": win}
    late = n + timedelta(minutes=LATE_MIN)
    until = n + timedelta(hours=HORIZON_H)
    ids = {str(i["id"]) for i in now_rows}
    nw = pl.get("now") if isinstance(pl.get("now"), dict) else None
    if nw and (nw["day"] != f"{n:%Y-%m-%d}" or nw["id"] not in ids):
        nw = None
    used = [t for t in pl["used"] if (d := _dt(t)) is not None and d > n - timedelta(days=1)]
    keep = {k: t for k, t in pl["slots"].items() if k in ids and (d := _dt(t)) is not None and d > late}
    taken_dts = [d for t in (*used, *(taken or [])) if (d := _dt(t)) is not None]
    busy = [d for t in (*used, *(taken or []), *keep.values()) if (d := _dt(t)) is not None]
    others = [d for b, p in allp.items() if b != blog for t in (*p["slots"].values(), *p["used"]) if (d := _dt(t))]
    others += [d for t in (near or []) if (d := _dt(t))]
    nw, placed = _place_live(blog, now_rows, n, late, until, taken_dts, keep, busy, others, nw)
    slots = ({nw["id"]: "", **placed} if nw else placed)
    return {"slots": slots, "live_n": len(now_rows), "breaking_n": breaking_n, "window": win}


def _dash_when(row: dict[str, Any], late: datetime, until: datetime, mine: list[datetime], ngt: bool, n: datetime,
               blog: str = "") -> datetime | None:
    """대시보드에 이미 떠 있는 Blog-Auto 명시 예약 시각(rule=False)이 살아 있고 황금시간대 안이면 그대로 쓴다 (주인 12/08)."""
    w = row.get("when")
    if not isinstance(w, dict) or w.get("rule") is not False or w.get("ap") or w.get("live"):
        return None
    d = _dt(w.get("at"))
    end_hm = day_end(blog or str(row.get("blog") or ""), str(row.get("title") or ""))
    if d is None or d <= late or d > until or not _ok_min(d.minute) or not _inday(d, end_hm):
        return None
    if ngt and d.date() <= n.date() and not (d.date() == n.date() and drama_tonight(row, n, blog)):
        return None  # 하루치 모드는 내일로 (주인 11/25) — 데런픽 드라마·방송 글의 오늘 밤 칸만 그대로 (주인 01/01)
    if any(abs((d - b).total_seconds()) <= CLASH_MIN * 60 for b in mine):
        return None
    if sum(1 for b in mine if b.date() == d.date()) >= DAY_MAX:
        return None
    return d


NIGHT_DRAMA_FROM = (21, 10)  # Blog-Auto routine.pick_time 드라마·방송 night 칸 21:10~22:50 (주인 12/30 D5)


def drama_tonight(row: dict[str, Any], n: datetime, blog: str = "") -> bool:
    """하루치 모드(20시 뒤 누름)여도 오늘 밤에 올릴 글인가 — 데런픽 드라마·방송 글이고 아직 22:50 전 (주인 01/01 '하루치를 밤에 눌러도 드라마 글은 그날 밤')."""
    b, t = blog or str(row.get("blog") or ""), str(row.get("title") or "")
    return b == "issue" and drama_title(t) and (n.hour, n.minute) < day_end(b, t)


def _tonight(n: datetime, late: datetime, mine: list[datetime], others: list[datetime], until: datetime,
             end_hm: tuple[int, int]) -> datetime | None:
    """하루치 모드 드라마·방송 글의 오늘 밤 빈 자리 (주인 01/01) — 21:10~22:50 안 10분 자리를 이른 것부터.
    같은 블로그 40분·하루 상한·기한은 지킴 · 분 10·20·40·50 + 다른 블로그와 20분 → 10분 → 같은 시각만 아니게 차례로 풂. 없으면 None (내일로)."""
    lo = max(late + timedelta(minutes=1), n.replace(hour=NIGHT_DRAMA_FROM[0], minute=NIGHT_DRAMA_FROM[1]))
    lo = lo.replace(second=0, microsecond=0)
    if lo.minute % 10:
        lo += timedelta(minutes=10 - lo.minute % 10)
    hi = n.replace(hour=end_hm[0], minute=end_hm[1])
    grid = [lo + timedelta(minutes=10 * j) for j in range(max(0, int((hi - lo).total_seconds() // 600) + 1))]
    grid = [x for x in grid if x <= until and _ok_min(x.minute) and not any(abs((x - b).total_seconds()) <= CLASH_MIN * 60 for b in mine)
            and sum(1 for b in mine if b.date() == x.date()) < DAY_MAX]

    def far(x: datetime, m: int) -> bool:
        return all(not (x.date() == b.date() and abs((x - b).total_seconds()) < m * 60) for b in others)

    for ok in (lambda x: far(x, NEAR_MIN), lambda x: far(x, 10), lambda x: far(x, 1)):
        for x in grid:
            if ok(x):
                return x
    return None


def schedule(db: Any, blog: str, rows: list[dict[str, Any]], now: float, tz: ZoneInfo, *,
             taken: list[str] | None = None, near: list[str] | None = None, rng: Any = None, first_now: bool = False,
             back: set[str] | None = None) -> dict[str, str]:
    """그 블로그의 남은 글 rows 의 예약 시각 {줄 id: 'YYYY-MM-DDTHH:MM'} — 살아 있는 계획은 그대로, 지났거나 없는 글만 새로 (kv 에 남김).
    12/08 주인 결정: 블로그별 황금시간대(라커룸 ~19:30 · 데런픽 ~16:50[드라마·방송 ~22:50 — 12/30 D5] · 트로트 ~17:50)로 앞당기고,
    실시간 즉시·속보 글 개수에 맞춰 첫 편은 지금 바로 발행, 2번째부터 40~50분 간격 자동 예약.
    12/09 주인 요청: 낮(07:30~19:59)에 책갈피를 늦게 누를 때는 오늘 첫 글이 없는 블로그는 무조건 첫 글 즉시 발행,
    나머지 글도 첫 발행 시각(n) 기준으로 황금시간대 압축(이미 지났으면 오늘 22:50 안 자연 연장) 재조정."""
    allp = _plans(db)
    pl = allp.get(blog, {"slots": {}, "used": []})
    n = datetime.fromtimestamp(now, tz).replace(tzinfo=None, second=0, microsecond=0)
    orig_rows = list(rows)
    ids0 = [str(i["id"]) for i in rows]
    by_id = {str(i["id"]): i for i in rows}
    now_rows = [i for i in rows if is_live(i)]
    nw = pl.get("now") if isinstance(pl.get("now"), dict) else None
    if nw and (nw["day"] != f"{n:%Y-%m-%d}" or nw["id"] not in ids0):
        nw = None
    ngt = night(n)
    used = [t for t in pl["used"] if (d := _dt(t)) is not None and d > n - timedelta(days=1)]
    taken_dts = [d for t in (*used, *(taken or [])) if (d := _dt(t)) is not None]
    late = n + timedelta(minutes=LATE_MIN)
    until = n + timedelta(hours=HORIZON_H)
    keep = {k: t for k, t in pl["slots"].items() if k in ids0 and (d := _dt(t)) is not None and d > late}
    if ngt and back and any(k not in keep and k not in back for k in ids0):  # 새로 쓴 글이 앞날 글 앞에 들게
        keep = {k: t for k, t in keep.items() if k not in back}
    busy = [d for t in (*used, *(taken or []), *keep.values()) if (d := _dt(t)) is not None]
    others = [d for b, p in allp.items() if b != blog for t in (*p["slots"].values(), *p["used"]) if (d := _dt(t))]
    others += [d for t in (near or []) if (d := _dt(t))]

    # 1) 실시간 즉시·속보 글(now_rows) 우선 배치 (첫 글 지금 발행 + 2번째부터 40~50분 자동 간격)
    if now_rows and not ngt:
        # 주인 12/17 '신선도 좋은 글은 바로 발행': 낮에 누르면 '⚡ 지금 발행' 글은 전에 잡아 둔 내일 자리(keep)를 버리고 오늘 지금부터 배치
        today_s = f"{n:%Y-%m-%d}"
        for i in now_rows:
            k = str(i["id"])
            if k in keep and keep[k][:10] > today_s:
                keep.pop(k)
        busy = [d for t in (*used, *(taken or []), *keep.values()) if (d := _dt(t)) is not None]
    if now_rows:
        # 오늘 첫 글(first_now)이면 예전 캐시 keep 때문에 첫 글 즉시 발행이 밀리지 않게 보장 (주인 12/09)
        if first_now and not ngt and _inday(n) and nw is None:
            keep.pop(str(now_rows[0]["id"]), None)
            busy = [d for t in (*used, *(taken or []), *keep.values()) if (d := _dt(t)) is not None]
        nw, placed_live = _place_live(blog, now_rows, n, late, until, taken_dts, keep, busy, others, nw)
        for k, at_s in placed_live.items():
            if k not in keep:
                keep[k] = at_s
                if (d := _dt(at_s)) is not None:
                    busy.append(d)
    elif first_now and _inday(n) and ids0 and not ngt:
        nw = nw or {"id": ids0[0], "day": f"{n:%Y-%m-%d}"}
    elif not first_now or ngt:
        nw = None
    if nw:
        rows = [i for i in rows if str(i["id"]) != nw["id"]]
        keep.pop(nw["id"], None)
        if n not in busy:
            busy.append(n)

    if rng is None:  # 블로그+날짜+누른 때 씨앗 (날마다·블로그마다 다른 모양)
        rng = random.Random(f"{blog}|{n:%Y-%m-%dT%H:%M}")
    ids = [str(i["id"]) for i in rows]
    new = [k for k in ids if k not in keep]
    if new:
        spread = rng.uniform(*SPREAD)
        mine = sorted(busy)
        if ngt:  # 주인 01/01: 하루치 모드여도 데런픽 드라마·방송 글은 오늘 밤 — Blog-Auto 칸(오늘·안 지남·22:50 안) 그대로, 없거나 지났으면 오늘 밤 빈 자리
            for k in sorted(new, key=lambda k: _dash_when(by_id.get(k) or {}, late, until, [], ngt, n, blog) is None):  # Blog-Auto 칸 있는 글 먼저
                row = by_id.get(k) or {}
                if not drama_tonight(row, n, blog):
                    continue
                w = row.get("when") if isinstance(row.get("when"), dict) else {}
                wd = _dash_when(row, late, until, mine, ngt, n, blog)
                given = _dt(w.get("at")) if w.get("rule") is False and not w.get("ap") and not w.get("live") else None
                if wd is not None and wd.date() != n.date():
                    continue  # Blog-Auto 가 내일 칸을 줌 → 보통 차례
                if wd is None and (k in (back or set()) or (given is not None and given.date() > n.date())):
                    continue  # 앞날 글(내일 맨 뒤 — 주인 11/26)·Blog-Auto 가 내일 이후 칸을 준 글은 빈 자리 찾기 안 함
                d = wd or _tonight(n, late, mine, others, until, day_end(blog, str(row.get("title") or "")))
                if d is None:
                    continue  # 오늘 밤 자리가 없음 → 지금처럼 내일
                keep[k] = d.strftime("%Y-%m-%dT%H:%M")
                mine.append(d)
                new.remove(k)
        # 하루치 모드의 내일 차례는 내일 자리만 보고 (오늘 밤 드라마 글이 내일 첫 글 07:30~08:40·간격을 밀지 않게)
        base = max([d for t in keep.values() if (d := _dt(t)) and (not ngt or d.date() > n.date())], default=n if nw else None)
        ks = sorted(d for t in keep.values() if (d := _dt(t)) and (not ngt or d.date() > n.date()))
        prev_gap = (ks[-1] - ks[-2]).total_seconds() / 60 if len(ks) > 1 and ks[-1].date() == ks[-2].date() else None
        prev = base
        n0 = n  # 첫 글은 이때 + FIRST_MIN
        end_blog = day_end(blog)
        # 12/09 주인 요청: 낮에 늦게 눌러 첫 글을 지금 발행할 때 나머지 글도 첫 발행 시각(n) 기준으로 간격·마감 재조정
        has_passed_when = any(
            isinstance(r.get("when"), dict)
            and r["when"].get("rule") is False
            and (d := _dt(r["when"].get("at"))) is not None
            and d.date() == n.date()
            and d <= late
            for r in orig_rows
        )
        late_shift = bool(not ngt and nw is not None and first_now and (has_passed_when or (n.hour, n.minute) > FIRST_BY))
        eff_end = end_blog
        if late_shift:
            anchor_dt = prev if prev is not None and prev.date() == n.date() else n
            k_rem = min(len(new), max(1, DAY_MAX - 1))
            avail_golden = (anchor_dt.replace(hour=end_blog[0], minute=end_blog[1]) - anchor_dt).total_seconds() / 60
            if avail_golden < k_rem * 55:
                ext_dt = min(anchor_dt.replace(hour=22, minute=50), anchor_dt + timedelta(minutes=k_rem * 75 + 20))
                eff_end = max(end_blog, (ext_dt.hour, ext_dt.minute))
            avail_span = max(0.0, (anchor_dt.replace(hour=eff_end[0], minute=eff_end[1]) - anchor_dt).total_seconds() / 60)
            avg_gap = avail_span * 0.80 / max(1, k_rem)
            spread = max(0.35, min(spread, (avg_gap - 12) / 111))
        if ngt:  # 하루치 모드: 새 글은 내일 아침부터 (황금시간대 마감 end_blog 안에 들게)
            h, m, j = NIGHT_FIRST
            n0 = (n + timedelta(days=1)).replace(hour=h, minute=m) + timedelta(minutes=rng.randint(0, j))
        if ngt and base is None:
            k_cnt = min(len(new), DAY_MAX)
            if k_cnt > 2:
                room = ((n0.replace(hour=end_blog[0], minute=end_blog[1]) - n0).total_seconds() / 60 - FIRST_MIN[1]) * 0.65 / (k_cnt - 1)
                spread = max(0.45, min(spread, (room - 12) / 111))
        placed_auto: list[str] = []
        for idx, k in enumerate(new):
            row = by_id.get(k) or {}
            row_end = max(eff_end, day_end(blog, str(row.get("title") or ""))) if late_shift else day_end(blog, str(row.get("title") or ""))
            # 대시보드에 이미 표시된 명시 예약 시각(rule=False)이 황금시간대 안에 살아 있으면 그대로 사용 (단 늦게 눌러 첫 글부터 재조정할 때는 새 첫 발행 시각 기준 재배치)
            if not late_shift and (wd := _dash_when(row, late, until, mine, ngt, n, blog)) is not None:
                keep[k] = wd.strftime("%Y-%m-%dT%H:%M")
                mine.append(wd)
                prev_gap = (wd - prev).total_seconds() / 60 if prev is not None and prev.date() == wd.date() else None
                prev = wd
                continue
            max_gap: float | None = None
            if late_shift and prev is not None and prev.date() == n.date():
                rem_after = len(new) - 1 - idx
                avail_left = (prev.replace(hour=row_end[0], minute=row_end[1]) - prev).total_seconds() / 60
                if avail_left > CLASH_MIN + 10:
                    max_gap = max(float(CLASH_MIN + 15), avail_left - rem_after * 55.0)
            try:
                d = (_morning(rng, n0, mine, others, until) if ngt and prev is None else None) \
                    or _place(rng, n0, prev, prev_gap, spread, mine, others, cap=DAY_MAX, until=until, end_hm=row_end, max_gap=max_gap)
            except AssertionError:  # 하루 상한·기한 안에 자리가 없음 — 이 글부터는 주지 않음 (다음에 누를 때 다시)
                break
            keep[k] = d.strftime("%Y-%m-%dT%H:%M")
            placed_auto.append(k)
            mine.append(d)
            prev_gap = (d - prev).total_seconds() / 60 if prev is not None and prev.date() == d.date() else None
            prev = d
        if placed_auto:  # 빈 자리 찾기가 앞쪽 빈칸을 채웠을 수 있음 → 자동 배치 시각은 글 차례대로
            for k, t in zip(placed_auto, sorted(keep[k] for k in placed_auto), strict=True):
                keep[k] = t
    allp[blog] = {"slots": keep, "used": used, **({"now": nw} if nw else {})}
    db.kv_set(KV_PLAN, json.dumps(allp, separators=(",", ":")))
    return {nw["id"]: "", **keep} if nw else keep


def _inday(x: datetime, end_hm: tuple[int, int] = (23, 0)) -> bool:
    return DAY_H[0] <= (x.hour, x.minute) <= end_hm


def _morning(rng: Any, n: datetime, mine: list[datetime], others: list[datetime], until: datetime) -> datetime | None:
    """하루치 모드 첫 글 (주인 11/26): 그날 07:30~FIRST_BY 안 한 자리 — 차례대로 풀어 가며 (분 10·20·40·50 + 다른 블로그와 20분 이상 (빈 자리 찾기와 같음) →
    10분 자리 + 20분 → 분 자리 + 10분 → 10분 자리 + 10분 → 같은 시각만 아니게 → 10분 자리). 같은 블로그 40분·하루 상한·기한은 지킴.
    그 블로그 그날 글이 이미 이 창 앞(07:30~)에 있으면 None (첫 글이 이미 이름 — 보통 자리 찾기로)."""
    (h0, m0), (h1, m1) = DAY_H[0], FIRST_BY
    lo, hi = n.replace(hour=h0, minute=m0), n.replace(hour=h1, minute=m1)
    if any(b.date() == n.date() and b <= hi for b in mine):
        return None
    target = min(hi, max(lo, n + timedelta(minutes=rng.randint(*FIRST_MIN))))
    grid = [lo + timedelta(minutes=10 * j) for j in range(int((hi - lo).total_seconds() // 600) + 1)]
    grid = [x for x in grid if x <= until and not any(abs((x - b).total_seconds()) <= CLASH_MIN * 60 for b in mine)
            and sum(1 for b in mine if b.date() == x.date()) < DAY_MAX]
    jit = {x: rng.random() for x in grid}
    grid.sort(key=lambda x: abs((x - target).total_seconds()) / 60 + 25 * jit[x])

    def far(x: datetime, m: int) -> bool:
        return all(not (x.date() == b.date() and abs((x - b).total_seconds()) < m * 60) for b in others)

    for ok in (lambda x: _ok_min(x.minute) and far(x, NEAR_MIN), lambda x: far(x, NEAR_MIN),
               lambda x: _ok_min(x.minute) and far(x, 10), lambda x: far(x, 10), lambda x: far(x, 1), lambda x: True):
        for x in grid:
            if ok(x):
                return x
    return None


def _place(rng: Any, n: datetime, prev: datetime | None, prev_gap: float | None, spread: float,
           mine: list[datetime], others: list[datetime], *, cap: int | None = None, until: datetime | None = None,
           end_hm: tuple[int, int] = DAY_H[1], max_gap: float | None = None) -> datetime:
    """다음 글 한 자리 — 블로그 황금시간대(end_hm) 안을 먼저 찾고, 극단적 과밀(하루 8편 × 3블로그)일 때만 저녁 예비 칸으로 확장."""
    day_mode = cap is not None or until is not None
    for strict in (4, 3, 2, 1) if day_mode else (4, 3, 2, 1, 0):
        for _ in range(30 if strict >= 2 else 1):
            if prev is None:
                target = n + timedelta(minutes=rng.randint(*FIRST_MIN))
            else:
                g = _gap(rng, prev_gap if strict >= 3 else None, spread)
                end_day = prev.replace(hour=end_hm[0], minute=end_hm[1])
                rem_day = (end_day - prev).total_seconds() / 60
                lim = min(rem_day, max_gap) if max_gap is not None else rem_day
                if lim >= CLASH_MIN + 15 and g > lim:
                    g = rng.uniform(CLASH_MIN + 5, lim)
                target = prev + timedelta(minutes=g)
                # 첫 글이 출근길(07:30~08:40)이면 둘째 글은 08:50 이후로 둬 다른 두 블로그 첫 글 자리를 비워 둠
                if day_mode and strict >= 2 and (prev.hour, prev.minute) <= FIRST_BY and (target.hour, target.minute) <= FIRST_BY:
                    target = prev.replace(hour=8, minute=50)
            target = _fit(target.replace(second=0, microsecond=0), rng, end_hm)
            span = 40 if strict >= 2 else 3 * 24 * 60
            cands = [x for j in range(span) if _ok_min((x := target + timedelta(minutes=j)).minute) and _inday(x, end_hm)]
            if prev is not None and strict >= 2 and rng.random() < 0.3 and len(cands) > 1:
                cands = cands[1:] + cands[:1]
            for x in cands:
                if until is not None and x > until:
                    continue
                if any(abs((x - b).total_seconds()) <= CLASH_MIN * 60 for b in mine):
                    continue
                if cap is not None and sum(1 for b in mine if b.date() == x.date()) >= cap:
                    continue
                if strict >= 1:
                    if any(x.date() == b.date() and abs((x - b).total_seconds()) <= NEAR_MIN * 60 for b in others):
                        continue
                    if prev is not None and x.minute == prev.minute:
                        continue
                    if sum(1 for b in mine if b.date() == x.date() and b.minute == x.minute) >= MIN_REPEAT:
                        continue
                if strict >= 1 and prev is not None and prev_gap is not None and prev.date() == x.date() \
                        and abs((x - prev).total_seconds() / 60 - prev_gap) <= GAP_DIFF:
                    continue
                if strict >= 4 and prev is not None and prev.date() == x.date() and (x - prev) > timedelta(hours=4, minutes=30):
                    continue
                return x
    if day_mode:  # 하루치 모드 빈 자리 찾기: 황금시간대(end_hm) 안 먼저 → 없으면 (23, 0) 예비 칸
        starts = ([prev + timedelta(minutes=CLASH_MIN + 1)] if prev is not None else []) + [n + timedelta(minutes=FIRST_MIN[0])]
        for cap_hm in (end_hm, (23, 0)) if end_hm < (23, 0) else (end_hm,):
            for start in starts:
                for j in range(3 * 24 * 60):
                    x = start + timedelta(minutes=j)
                    if until is not None and x > until:
                        break
                    if not _ok_min(x.minute) or not _inday(x, cap_hm) or any(abs((x - b).total_seconds()) <= CLASH_MIN * 60 for b in mine):
                        continue
                    if cap is not None and sum(1 for b in mine if b.date() == x.date()) >= cap:
                        continue
                    if any(x.date() == b.date() and abs((x - b).total_seconds()) < NEAR_MIN * 60 for b in others):
                        continue
                    return x
    raise AssertionError("no slot")


def _used(db: Any, blog: str, rid: str, now: float | None = None, tz: ZoneInfo | None = None) -> None:
    """발행을 눌러 본 글의 예약 시각은 계획에서 빼 '쓴 시각'으로 (다른 글이 그 시각 40분 안에 오지 않게).
    v7: 지금 발행한 첫 글은 누른 때를 '쓴 시각'으로 (= 오늘 발행한 글이 있음 → 다음 글부터 예약)."""
    allp = _plans(db)
    pl = allp.get(blog)
    if pl and rid in pl["slots"]:
        pl["used"] = [*pl["used"], pl["slots"].pop(rid)][-20:]
        db.kv_set(KV_PLAN, json.dumps(allp, separators=(",", ":")))
    elif pl and (pl.get("now") or {}).get("id") == rid and now is not None and tz is not None:
        pl.pop("now")
        pl["used"] = [*pl["used"], datetime.fromtimestamp(now, tz).strftime("%Y-%m-%dT%H:%M")][-20:]
        db.kv_set(KV_PLAN, json.dumps(allp, separators=(",", ":")))


def published_today(db: Any, blog: str, now: float, tz: ZoneInfo, rv: Any = None, pub: dict[str, Any] | None = None) -> bool:
    """그 블로그에 오늘(KST) 발행했거나 오늘 올라갈 예약이 이미 있는지 (v7 · 첫 글 지금 발행을 정함) — 하나라도 있으면 참:
    하루치 한 번에 계획의 '쓴 시각'(발행을 눌러 본 글의 예약 시각 · 지금 발행이면 누른 때 — 오늘 날짜만) · 오늘 할 일 목록에서 체크된 그 블로그 발행·예약 줄(예약은 오늘 시각만) ·
    Blog-Auto 활동 기록의 오늘 발행 수 (pub = {블로그: 수} · 없으면 안 봄)."""
    day = _day(now, tz)
    if any(t.startswith(day) for t in (_plans(db).get(blog) or {}).get("used", [])):
        return True
    if isinstance(rv, dict) and rv.get("day") == day:
        for s in rv.get("slots") or []:
            for i in s.get("items") or []:
                if i.get("blog") == blog and i.get("group") in GROUPS and i.get("done"):
                    w = i.get("when") if isinstance(i.get("when"), dict) else {}
                    if not w.get("at") or str(w["at"]).startswith(day):
                        return True
    try:
        return float((pub or {}).get(blog) or 0) > 0
    except (TypeError, ValueError):
        return False


def _label(t: str, now: float, tz: ZoneInfo) -> str:
    d, n = _dt(t), datetime.fromtimestamp(now, tz).replace(tzinfo=None)
    if d is None:
        return t
    k = (d.date() - n.date()).days
    return f"{'오늘' if k == 0 else '내일' if k == 1 else f'{d.month}/{d.day}'} {d:%H:%M}"


def plan_text(slots: dict[str, str], now: float, tz: ZoneInfo) -> str:
    """'오늘 예약 14:20 · 16:10 · 내일 07:50' — 진행기 맨 위 한 줄 (v7: 지금 발행할 글이 있으면 맨 앞 '지금 발행')."""
    out, day = (["지금 발행"] if "" in slots.values() else []), None
    for t in sorted(v for v in slots.values() if v):
        lab = _label(t, now, tz)
        head, hm = lab.rsplit(" ", 1)
        out.append(hm if head == day else (f"{head} 예약 {hm}" if day is None else f"{head} {hm}"))
        day = head
    return " · ".join(out)


def _taken(rv: Any, blog: str) -> list[str]:
    """이미 한(체크된) 그 블로그 예약 줄의 시각 — 겹치지 않게."""
    if not isinstance(rv, dict):
        return []
    return [str(i["when"]["at"]) for s in rv.get("slots") or [] for i in s.get("items") or []
            if i.get("blog") == blog and i.get("done") and isinstance(i.get("when"), dict) and i["when"].get("at")]


def _stamped(text: str, at: str) -> str:
    return kkumi.stamp(kkumi.unstamp(text), at) if at else kkumi.unstamp(text)


# ── 화면 한 줄
def today(db: Any, now: float, tz: ZoneInfo, rv: Any = None) -> dict[str, Any]:
    """오늘 한 것 {by: {블로그: {ok, unsure, stop, ready, cool, line}}, note} — line·note 는 보일 것이 없으면 ''. rv = routine.view 값 (준비된 글 수)."""
    day = _day(now, tz)
    c = _load(db, day)
    last = {str(r.get("id")): r for r in c["res"] if r.get("id")}  # 같은 글은 마지막 결과만
    cl, hd, plans = cooled(db, now), held(db, now), _plans(db)
    by: dict[str, dict[str, Any]] = {}
    for b, name in NAMES.items():
        mine = [r for r in last.values() if r.get("b") == b]
        ok = sum(1 for r in mine if r.get("r") == "ok")
        unsure = sum(1 for r in mine if r.get("r") in ("unsure", "hold"))
        stop = [r for r in mine if r.get("r") == "stop"]
        skip = sum(1 for r in mine if r.get("r") == "skip")
        rows = ready(rv, b, {**hd, **c["tried"]}) if rv is not None else []
        n = len(rows)
        mf = misfits(rv, b) if rv is not None else []
        # 하루치 모드 (주인 11/25): 이미 눌러 계획이 있는 블로그 — 계획에 든 글(못 마친 글)과 누른 뒤 새로 쓴 글(속보·밤 글)을 나눠, 새 글은 '원하면'으로만
        pl = plans.get(b) or {"slots": {}, "used": []}
        planned = set(pl["slots"]) | ({pl["now"]["id"]} if pl.get("now") else set())
        ahead = [t for t in pl["used"] if t[:10] > day]  # 내일 이후로 예약해 둔 글
        pressed = bool(planned) or any(t[:10] >= day for t in pl["used"])
        left = sum(1 for i in rows if i["id"] in planned)
        fresh = n - left
        bits = []
        if ok or unsure or stop or skip:
            bits.append(f"올린 글 {ok}")
        if ok and c["end"].get(b):  # 판이 끝남 (마지막 ok 뒤 남은 글 0 — act done) · 에디터 길을 못 탄 글이 있었으면 그 까닭도 (책갈피 끝 요약과 같은 것)
            why = sorted({w for r in mine if r.get("r") == "ok" for w in EG_RE.findall(str(r.get("n") or ""))})
            bits.append(f"✓ 오늘 하루치 끝 {datetime.fromtimestamp(c['end'][b], tz):%H:%M} — {name} {ok}편 올림" + (f" (에디터 길 {'·'.join(why)[:120]})" if why else ""))
        if ahead:
            bits.append(f"내일 예약 {len(ahead)}편 넣음")
        if unsure:
            bits.append(f"확인 필요 {unsure} (블로그에서 확인)")
        if stop:
            sv = str(stop[-1].get("v") or "")  # 책갈피 판 (11/26 — 주인이 어느 판을 쓰는지 보이게)
            bits.append(f"멈춘 글 {len(stop)} — {str(stop[-1].get('n') or '점검에 걸림')[:60]}" + (f" (v{sv})" if sv else ""))
        if skip:
            bits.append(f"제목 가운데 안 됨 {skip}편 보류 — 알려 주세요")
        if b in cl:
            bits.append(cool_text(b, cl[b], tz))
        elif n:
            new_n = fresh if pressed else 0  # 누른 뒤 새로 쓴 글 (속보·밤 글) — 원하면
            if n - new_n:
                bits.append(f"준비된 글 {n - new_n}편 — 글쓰기 화면에서 책갈피 한 번")
            if new_n:
                bits.append(f"속보 {new_n}편 — 원하면 한 번 더 (안 눌러도 돼요)")
        lp = live_plan(db, b, rows, now, tz, taken=_taken(rv, b)) if rows and b not in cl else {"slots": {}, "live_n": 0, "breaking_n": 0, "window": f"{day_end(b)[0]:02d}:{day_end(b)[1]:02d}"}
        if lp["live_n"]:
            pt = plan_text(lp["slots"], now, tz) if lp["slots"] else ""
            brk = f"·속보 {lp['breaking_n']}" if lp["breaking_n"] else ""
            bits.append(f"⚡ 즉시 {lp['live_n']}편{brk}" + (f" ({pt})" if pt else "") + f" · 황금 ~{lp['window']}")
        if mf:  # 주인 11/23 — 왜 안 올리는지 알게
            bits.append(f"새 방향과 안 맞아 올리지 않는 글 {len(mf)}편 ({str(mf[0]['direction'].get('why') or '')[:40]}"
                        + (f" 외 {len(mf) - 1}" if len(mf) > 1 else "") + ")")
        by[b] = {"name": name, "ok": ok, "unsure": unsure, "stop": len(stop), "skip": skip, "ready": n, "fresh": fresh if pressed else 0, "ahead": len(ahead),
                 "cool": b in cl, "misfit": len(mf), "live": lp,
                 "line": "하루치 한 번에: " + " · ".join(bits) if bits else ""}
    done = [f"{v['name']} {v['ok']}" for v in by.values() if v["ok"]]
    sums = {k: sum(v[k] for v in by.values()) for k in ("unsure", "stop", "skip")}
    extra = [f"{t} {sums[k]}" for t, k in (("확인 필요", "unsure"), ("멈춘 글", "stop"), ("제목 가운데 안 됨 보류", "skip")) if sums[k]]
    return {"by": by, "note": "오늘 하루치 한 번에: " + " · ".join([*(done or ["올린 글 0"]), *extra]) if last else ""}


def view(db: Any, public_url: str, *, now: float | None = None, tz: ZoneInfo | None = None) -> dict[str, Any]:
    """연결 탭 설치 칸 (로그인 아래에서만 — 열쇠가 든 코드)."""
    api = kkumi.api_on(db)
    code = bookmarklet(public_url.rstrip("/") + PATH, key(db), api)
    long_api = api and len(code) > LEN_MAX  # 에디터 속 길을 켠 판이 책갈피 한도를 넘으면 책갈피는 옛 길 판 · 에디터 속 길은 아이패드 단축어로 (주인 12/23 · v16 부터는 한도 안 — 다시 넘을 때의 안전망)
    if long_api:
        code = bookmarklet(public_url.rstrip("/") + PATH, key(db))
    if len(code) > LEN_MAX:
        raise ValueError("bookmarklet too long")
    n = version() if api and not long_api else OFF_V  # 끈(두 번 누름) 판은 v19 그대로 · v20 은 에디터 속 길 판 (12/27 부터 기본)
    out: dict[str, Any] = {"code": code, "len": len(code), "steps": list(STEPS), "version": n,
                           "note": f"지금 판 v{n} — 끝 요약 맨 끝이 v{n} 이면 새 판이에요"
                           + (" · 에디터 속 길(탭 없이)은 책갈피에 다 안 들어가 단축어 판에만 있어요" if long_api else "")}
    if tz is not None:
        t = today(db, now or time.time(), tz)
        cools = [cool_text(b, u, tz) for b, u in cooled(db, now or time.time()).items()]
        if extra := " · ".join(x for x in (t["note"], *cools) if x):
            out["note"] += " · " + extra
    return out


# ── 책갈피가 묻는 곳
def ver(form: dict[str, str]) -> str:
    """책갈피가 묻을 때마다 보내는 판 번호 v (autopub.js ask · 숫자만 · 없으면 '')."""
    v = str(form.get("v") or "")[:6]
    return v if v.isdigit() else ""


def _blog(form: dict[str, str]) -> str:
    b = str(form.get("b") or "")
    if b not in NAMES:
        raise CaptureError(400, "who", "어느 블로그인지 몰라요 — 우리 블로그 계정으로 로그인한 글쓰기 화면에서 눌러 주세요")
    return b


def _stale_list_text(rv: Any) -> str:
    """오늘 목록이 아닐 때 왜 없는지 날짜·경과분을 같이 알린다 (12/01 — 대시보드에 어제 목록이 보이는 상황 구분)."""
    if isinstance(rv, dict) and isinstance(rv.get("day"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", rv["day"]):
        mmdd = f"{int(rv['day'][5:7])}/{int(rv['day'][8:10])}"
        age = rv.get("age_min")
        age_s = f" · {age}분 전 기록" if isinstance(age, int) and age >= 15 else ""
        return f"오늘 할 일 목록이 아직 없어요 (지금은 {mmdd} 목록{age_s}) — 잠시 뒤 다시 눌러 주세요"
    return "오늘 할 일 목록이 아직 없어요 (블로그 목록 수신 전) — 잠시 뒤 다시 눌러 주세요"


def act(db: Any, form: dict[str, str], *, tz: ZoneInfo, now: float | None = None, rv: Any = None, rng: Any = random,
        pub: dict[str, Any] | None = None) -> dict[str, Any]:
    """책갈피가 보낸 폼 하나 (데이터만 — 코드는 내려 주지 않음). rv = routine.view() 값 (호출하는 쪽이 열쇠를 본 뒤 읽어 넘김).
    pub = Blog-Auto 활동 기록의 오늘 발행 수 {블로그: 수} (없으면 None — 첫 글 지금 발행은 딜봇 기록·할 일 목록만 보고 정함)."""
    if not key_ok(db, form.get("k")):
        raise CaptureError(403, "key", "열쇠가 맞지 않아요 — 대시보드 연결 탭에서 '하루치 한 번에' 책갈피를 다시 설치해 주세요")
    now = now or time.time()
    a, blog, day = str(form.get("a") or ""), _blog(form), _day(now, tz)
    cl = cooled(db, now)
    if a == "next":
        if blog in cl:
            raise CaptureError(429, "cool", cool_text(blog, cl[blog], tz))
        c = _load(db, day)
        rows, n = ready(rv, blog, {**held(db, now), **c["tried"]}), _run_n(c, blog, now)
        name = NAMES[blog]
        if not rows:
            fresh = isinstance(rv, dict) and rv.get("today")
            return {"ok": True, "next": None, "left": 0, "wait": 0,
                    "text": f"{name}: 지금 올릴 준비된 글이 없어요" if fresh else _stale_list_text(rv)}
        if n >= RUN_MAX:
            return {"ok": True, "next": None, "left": len(rows), "wait": 0,
                    "text": f"{name}: 한 번에 {RUN_MAX}편까지만 올려요 (남은 글 {len(rows)}) — {int(RUN_IDLE_S // 60)}분쯤 뒤에 다시 눌러 주세요"}
        back: set[str] = set()
        if night(datetime.fromtimestamp(now, tz)):  # 하루치 모드: 앞날에 쓴 못 올린 글은 내일 예약 맨 뒤 (주인 11/26 · 낮에 누름은 그대로)
            rows, back = late_last(rows, day, tz)
        slots = schedule(db, blog, rows, now, tz, taken=_taken(rv, blog),
                         near=[t for b in NAMES if b != blog for t in _taken(rv, b)],
                         first_now=not published_today(db, blog, now, tz, rv, pub), back=back)
        fit = [x for x in rows if str(x["id"]) in slots]
        # 낮에 누름 (11/26 데런픽 08:41 — 내일 자리 글에서 '예약 11/27 08:10 못 채움 (날짜 칸 못 찾음)'으로 멈춤): 내일 이후 자리의 글은 넣지 않고
        # 저녁 8시 뒤 하루치 한 번에로 (계획 시각은 kv 에 남아 저녁에 그대로 · 날짜 바꾸기는 하루치 모드에서만)
        later = [] if night(datetime.fromtimestamp(now, tz)) else [x for x in fit if slots[str(x["id"])][:10] > day]
        fit = [x for x in fit if x not in later]
        lt = f"내일 글 {len(later)}편은 저녁 8시 뒤 한 번에" if later else ""
        if not fit and later:
            return {"ok": True, "next": None, "left": 0, "later": len(later), "wait": 0, "text": f"{name}: 오늘 글은 다 했어요 · {lt}"}
        if not fit:  # 하루 상한·기한 안에 자리가 없음 (하루치 모드 11/25)
            return {"ok": True, "next": None, "left": len(rows), "wait": 0,
                    "text": f"{name}: 예약할 자리가 다 찼어요 (블로그마다 하루 {DAY_MAX}편 · {HORIZON_H}시간 안) — 남은 글 {len(rows)}편은 다음 날 저녁에 다시 누르면 돼요"}
        i = min(fit, key=lambda x: slots[str(x["id"])] or "")  # 계획 시각이 이른 글부터 (지금 발행 '' 이 맨 앞)
        p, at = i["paste"], slots[str(i["id"])]
        label = _label(at, now, tz) if at else "지금"
        html, text = _stamped(str(p["html"]), at), _stamped(str(p.get("text") or ""), at)
        if int(ver(form) or 0) < RICH_V:  # 옛 판 책갈피(다시 안 깐 아이패드)에는 새 표시 없이 — 짧은 선·보통 포스트잇으로 (12/23 검수)
            html, text = kkumi.plain_marks(html), kkumi.plain_marks(text)
        last, gap = c["last"].get(blog, 0.0), c["gap"].get(blog, 0.0)
        ids = {str(x["id"]) for x in fit}
        plan = " · ".join(x for x in (plan_text({k: t for k, t in slots.items() if k in ids}, now, tz), lt) if x)
        return {"ok": True, "left": len(fit), "n": n + 1, "plan": plan, "m": n + min(len(fit), RUN_MAX - n),
                "wait": max(0, math.ceil(last + gap - now)) if last else 0, "text": f"{name}: 남은 글 {len(rows)}",
                "next": {"id": i["id"], "title": p["title"], "html": html, "text": text, "at": at, "label": label,
                         "photos": html.count("<img"), "disc": bool(DISC_RE.search(_TAG.sub("", html)))}}
    if a == "done":
        rid, r = str(form.get("id") or ""), str(form.get("r") or "")
        m = ROW_RE.match(rid)
        if r not in RESULTS or (r != "wall" and not m) or (m and m.group(1) != blog):
            raise CaptureError(400, "bad", "모르는 요청이에요")
        note = " ".join("".join(ch for ch in str(form.get("n") or "") if ch.isprintable()).split())[:NOTE_MAX]
        c = _load(db, day)
        out: dict[str, Any] = {"ok": True, "checked": False, "text": ""}
        hd = held(db, now)
        known = bool(m) and (rid in c["tried"] or rid in hd or any(i["id"] == rid for i in ready(rv, blog)))
        if m and not known:  # 오늘 그 블로그의 올려도 되는 줄(또는 이미 해 본 줄)만 — 열쇠가 있어도 아무 줄이나 적지 못함
            raise CaptureError(400, "bad", "오늘 올릴 글이 아니에요")
        if r == "ok" and "ok" in (c["tried"].get(rid), hd.get(rid)):  # 같은 확인이 두 번 와도 한 번만
            return out
        if r == "hold" and (c["tried"].get(rid) in TRIED or rid in hd):  # 다른 탭·창이 이미 발행을 누른 글 — 두 번 발행 막기 (검토 11/23)
            raise CaptureError(409, "dup", "이미 발행을 눌러 본 글이에요 — 두 번 올리지 않아요 (블로그에서 확인해 주세요)")
        if r == "hold" and blog in cl:  # 쉬는 중에는 발행 단추를 누르게 두지 않는다 (책갈피는 hold 가 ok 일 때만 누름)
            raise CaptureError(429, "cool", cool_text(blog, cl[blog], tz))
        if r == "ok" and m and any(
            i["id"] == rid or ((im := ROW_RE.match(str(i["id"]))) and im.group(1) == m.group(1) and im.group(2) == m.group(2))
            for i in ready(rv, blog)
        ):
            # 오늘 그 블로그의 올려도 되는 대기 줄일 때만 체크 (열쇠가 있어도 아무 줄이나 못 건드림) — pub:/rsv: 전환도 같은 글로
            from dealbot.dashboard import routine

            routine.set_done(db, str(rv["day"]), rid, True)
            routine.relay_add(db, "pasted", {"blog": blog, "pid": int(m.group(2)), "done": True}, rid, now)
            out.update(checked=True, text="할 일 줄 체크 ✓")
        if r == "wall":
            until = cool(db, blog, note, now=now)
            out.update(until=until, text=cool_text(blog, until, tz))
        if m:
            if r in TRIED:
                c["tried"][rid] = r
                _held_add(db, rid, r, now)
                _used(db, blog, rid, now, tz)
            if r == "skip" and rid not in c["tried"]:
                c["tried"][rid] = "skip"
            if r == "stop":
                c["stops"][rid] = c["stops"].get(rid, 0) + 1
                if c["stops"][rid] >= STOP_MAX and rid not in c["tried"]:  # hold(발행을 눌러 봄)을 덮지 않음
                    c["tried"][rid] = "stop"
            if r in ("ok", "unsure"):
                # v5 (주인 11/23 14:35 '5편까지만 … 올린 글 0' — 실제로 올라간 건 3): 한 판 상한은 발행 확인(ok)된 글만 셈 · 멈춘·못 넣은·확인 못 한 글은 안 셈
                c["run"][blog] = {"n": _run_n(c, blog, now) + (r == "ok"), "last": now}
                c["last"][blog], c["gap"][blog] = now, float(rng.randint(*GAP))
        u = str(form.get("u") or "")
        c["res"] = [*c["res"], {"id": rid, "b": blog, "r": r, "n": note, "u": u if U_RE.fullmatch(u) else "", "at": int(now), "v": ver(form)}][-RES_MAX:]
        _save(db, day, c)
        if r == "ok":
            later = set() if night(datetime.fromtimestamp(now, tz)) else {
                k for k, t in ((_plans(db).get(blog) or {}).get("slots") or {}).items() if t[:10] > day}  # 낮: 내일 자리 글은 남은 글로 세지 않음
            left = sum(1 for i in ready(rv, blog, c["tried"]) if i["id"] not in later)
            out["left"] = min(left, max(0, RUN_MAX - _run_n(c, blog, now)))
            # v17 검수 (주인 12/25 — 마지막 글이 발행되면 네이버가 글 화면으로 옮겨 책갈피 끝 요약이 사라짐): 남은 글이 없으면 '판 끝'을 남겨 할 일 탭 줄(today)에 보이게
            if out["left"]:
                c["end"].pop(blog, None)
            else:
                c["end"][blog] = now
            _save(db, day, c)
        return out
    if a == "dg":  # 달력 모양 하나 (v10: 지운 뒤 9,000자까지 · 보이는 글자만 · 주소·style·svg d 는 지우고 빈칸은 하나로) — 대시보드 kv 에만 남김
        h = DG_STRIP[1].sub("~", DG_STRIP[0].sub("", "".join(ch for ch in str(form.get("n") or "") if ch.isprintable())))
        h = re.sub(r"\s+", " ", h)[:DG_MAX]
        if h:
            try:
                old = json.loads(db.kv_get(KV_DG) or "[]")
            except (TypeError, ValueError):
                old = []
            db.kv_set(KV_DG, json.dumps([*(old if isinstance(old, list) else [])[-4:], {"b": blog, "at": int(now), "v": ver(form), "h": h}],
                                        ensure_ascii=False))
        return {"ok": True}
    raise CaptureError(400, "bad", "모르는 요청이에요")
