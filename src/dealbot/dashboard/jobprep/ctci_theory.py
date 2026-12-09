"""코딩 이론 교재 -1~17장 (순수 CS·알고리즘 표준 한국어 상세 교재 · AI 비용 0원) + 서버 책 앞부분 이론 원문 연동.

선이수 학습 순서 (5단계 · 19장):
  0단계 쌩기초 워밍업 : -1(파이썬 쌩기초) -> 0(Big-O)
  1단계 기초 자료구조 : 1(배열·문자열) -> 2(연결 리스트) -> 3(스택·큐)
  2단계 탐색·정렬·트리·DP : 10(정렬·이진탐색) -> 4(트리·그래프) -> 8(재귀·DP) -> 5(비트 연산)
  3단계 논리·CS·설계 : 6(수학·논리) -> 7(객체지향) -> 11(테스팅) -> 14(DB) -> 12(C++) -> 13(Java) -> 15(스레드) -> 9(시스템 설계)
  4단계 실전 종합 심화 : 16(실전 중급) -> 17(실전 고급)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dealbot.dashboard.jobprep.ctci_theory_basics import CHAPTERS_BASICS
from dealbot.dashboard.jobprep.ctci_theory_part2 import CHAPTERS_PART2
from dealbot.dashboard.jobprep.store import JpError

THEORY_STAGES = (
    {"key": "warmup", "label": "0단계 · 쌩기초 워밍업", "level": "필수 기초",
     "desc": "오랜만에 시작할 때 파이썬 문법과 Big-O 복잡도를 먼저 복습해요.", "chapters": [-1, 0]},
    {"key": "beginner", "label": "1단계 · 기초 자료구조", "level": "★☆☆ 입문",
     "desc": "배열 → 연결 리스트 → 스택·큐 순으로 선형 자료구조의 뼈대를 다져요.", "chapters": [1, 2, 3]},
    {"key": "core", "label": "2단계 · 정렬·탐색·트리·DP", "level": "★★☆ 핵심",
     "desc": "이진 탐색·정렬을 먼저 익힌 뒤 트리·그래프 → 재귀·DP → 비트 연산으로 자연스럽게 확장해요.", "chapters": [10, 4, 8, 5]},
    {"key": "concept", "label": "3단계 · 논리·CS·시스템 설계", "level": "★★☆ 개념·설계",
     "desc": "코딩 1~2단계를 익힌 뒤 수학·객체지향·테스팅·DB·언어·동시성·시스템 설계를 차근차근 쌓아요.", "chapters": [6, 7, 11, 14, 12, 13, 15, 9]},
    {"key": "advanced", "label": "4단계 · 실전 종합 심화", "level": "★★★ 실전",
     "desc": "앞의 모든 자료구조와 알고리즘을 조합해 유형이 숨겨진 실전 중급·고급 문제를 풀어요.", "chapters": [16, 17]},
)

THEORY_ORDER = [ch for s in THEORY_STAGES for ch in s["chapters"]]

CHAPTERS_PART1: dict[int, dict[str, Any]] = {
    1: {
        "ch": 1,
        "code_label": "1장",
        "stage": "beginner",
        "title_ko": "배열과 문자열",
        "title_en": "Arrays and Strings",
        "est_min": 25,
        "level": "★☆☆ 입문",
        "prereq": ["기초 1. 파이썬 쌩기초", "기초 2. Big-O"],
        "prereq_chs": [-1, 0],
        "summary": "코딩 면접 출제 빈도 1위 장입니다. 배열의 메모리 구조, 해시 테이블(O(1) 검색), 문자열 불변성, 투 포인터·슬라이딩 윈도우 4가지 도구만 익히면 1장 9문제가 술술 풀립니다.",
        "sections": [
            {
                "title": "1. 배열과 해시 테이블(Hash Table) — O(N) 검색을 O(1)로",
                "analogy": "배열은 '0번부터 번호가 붙은 사물함 줄', 해시 테이블(`dict`/`set`)은 '이름만 말하면 직원이 단번에 물건을 꺼내 주는 코트 보관소'예요.",
                "body": "• **배열(동적 배열 · 파이썬 `list`)**: 메모리에 원소가 나란히 붙어 있어 `arr[3]`처럼 인덱스만 알면 단번에 O(1)로 꺼냅니다. 대신 맨 앞이나 중간에 끼워 넣으면 뒤에 있는 원소를 전부 한 칸씩 밀어야 해서 **O(N)**이 걸립니다.\n"
                        "• **해시 테이블(`dict`, `set`, `Counter`)**: 키(Key)를 해시 함수로 숫자(인덱스)로 바꿔 평균 **O(1)**에 조회·삽입·삭제합니다.\n"
                        "• **핵심 사고법 (공간 ↔ 시간 교환)**: '배열에서 중복이 있나?'를 이중 루프로 찾으면 O(N²)지만, `seen = set()`에 하나씩 넣어두면 메모리를 O(N) 쓰고 시간이 **O(N)**으로 줄어듭니다!",
                "diagram": "배열 (인덱스 -> 값):   [0:'a'] [1:'b'] [2:'c']  -> arr[2] 즉시 O(1)\n"
                           "해시 (키 -> 버킷):     hash('cat') % 8 = 3  ->  bucket[3] = ('cat', 1)  O(1)\n"
                           "충돌 시(Chaining):     bucket[3] -> ('cat',1) -> ('dog',2)",
                "walkthrough": "손으로 따라가기: 'abcda'에 중복 문자가 있는지 O(N)으로 찾기\n"
                               "seen = set()\n"
                               "1) 'a': seen에 없음 -> seen={'a'}\n"
                               "2) 'b': seen에 없음 -> seen={'a','b'}\n"
                               "3) 'c': seen에 없음 -> seen={'a','b','c'}\n"
                               "4) 'd': seen에 없음 -> seen={'a','b','c','d'}\n"
                               "5) 'a': seen에 이미 있음! -> 즉시 True 반환 (총 5번만 검사)",
            },
            {
                "title": "2. 문자열 불변성(Immutability)과 빈도수 배열",
                "analogy": "파이썬 문자열은 '돌에 새긴 글자'라 한 글자만 고칠 수 없어요. 글자를 덧붙일 때마다 새 돌판에 처음부터 다시 새깁니다.",
                "body": "• 루프 안에서 `s = s + c`를 N번 하면 `1 + 2 + ... + N = O(N²)` 시간이 낭비됩니다.\n"
                        "• **해결책**: 리스트 `parts = []`에 `append(c)`로 모은 뒤 마지막에 `''.join(parts)` 한 번만 호출 → **O(N)**!\n"
                        "• **ASCII(128자) vs 유니코드 확인**: 면접관이 문자열 문제를 주면 'ASCII 문자인가요, 대소문자를 구분하나요?' 꼭 물어보세요. 소문자 알파벳 26자뿐이라면 길이 26짜리 리스트나 `Counter`로 O(N)에 끝납니다.",
                "diagram": "나쁜 방법 (O(N²)):  '' -> 'a' -> 'ab' -> 'abc' -> 'abcd' (매번 전체 복사)\n"
                           "좋은 방법 (O(N)) :  ['a','b','c','d'] -> ''.join() 한 번에 조립!",
                "walkthrough": "손으로 따라가기: 'listen'과 'silent'가 아나그램(철자 재배열)인지 확인\n"
                               "1) 길이 비교: 6 == 6 통과\n"
                               "2) Counter('listen') = {'l':1,'i':1,'s':1,'t':1,'e':1,'n':1}\n"
                               "3) Counter('silent') = {'s':1,'i':1,'l':1,'e':1,'n':1,'t':1}\n"
                               "4) 두 딕셔너리가 같으므로 True! (정렬 O(N log N)보다 빠른 O(N))",
            },
            {
                "title": "3. 투 포인터(Two Pointers) & 2차원 행렬 제자리 조작",
                "analogy": "투 포인터는 '양손 검지 손가락 2개로 책의 앞쪽과 뒤쪽을 동시에 짚으며 가운데로 좁혀 오는 것'이에요.",
                "body": "• **양 끝 포인터(`l=0, r=n-1`)**: 회문(앞뒤가 똑같은 글자) 검사, 정렬된 배열에서 두 수의 합 찾기를 추가 메모리 O(1)로 풉니다.\n"
                        "• **읽기/쓰기 포인터**: 공백을 `%20`으로 바꾸거나 중복을 제자리에서 제거할 때 **뒤에서부터 채우면** 아직 안 읽은 글자를 덮어쓰지 않습니다!\n"
                        "• **N×N 행렬 90도 시계 회전**: ① 대각선 대칭(전치: `m[r][c] ↔ m[c][r]`) → ② 각 행을 좌우로 뒤집기(`row.reverse()`). 공식 외울 필요 없이 2단계면 끝!",
                "diagram": "90도 시계 회전 = 전치(대각선) + 각 행 좌우 반전:\n"
                           "1 2 3      1 4 7      7 4 1\n"
                           "4 5 6  ->  2 5 8  ->  8 5 2\n"
                           "7 8 9      3 6 9      9 6 3",
                "walkthrough": "회문 검사: s = 'level'\n"
                               "l=0('l'), r=4('l') -> 같음 -> l=1, r=3\n"
                               "l=1('e'), r=3('e') -> 같음 -> l=2, r=2 (교차!) -> True",
            },
        ],
        "complexity": [
            {"op": "배열 인덱스 접근 `arr[i]`", "avg": "O(1)", "worst": "O(1)", "note": "메모리 주소 즉시 계산"},
            {"op": "배열 끝 추가 / 중간 삽입", "avg": "O(1) / O(N)", "worst": "O(N)", "note": "중간 삽입·삭제는 뒤 원소 이동"},
            {"op": "해시(`dict`/`set`) 조회·삽입", "avg": "O(1)", "worst": "O(N)", "note": "충돌 적을 때 평균 O(1)"},
            {"op": "문자열 `''.join(list)`", "avg": "O(N)", "worst": "O(N)", "note": "루프 `+=` 대신 필수"},
        ],
        "patterns": [
            {
                "title": "아나그램 · 빈도 비교 (Counter 활용)",
                "when": "두 문자열이 같은 문자 구성인지, 회문 순열이 가능한지 O(N)에 확인할 때",
                "code": "from collections import Counter\n\n"
                        "def is_permutation(a: str, b: str) -> bool:\n"
                        "    if len(a) != len(b):\n"
                        "        return False\n"
                        "    return Counter(a) == Counter(b)\n\n"
                        "def can_form_palindrome(s: str) -> bool:\n"
                        "    # 회문이 되려면 홀수 번 등장하는 문자가 최대 1개!\n"
                        "    cnt = Counter(ch.lower() for ch in s if ch.isalpha())\n"
                        "    return sum(v % 2 for v in cnt.values()) <= 1",
                "note": "회문 순열(Palindrome Permutation)의 핵심 성질: 짝수 번 나온 문자는 양쪽에 대칭 배치되고, 홀수 번 문자는 정중앙에 최대 1개만 올 수 있습니다.",
            },
            {
                "title": "문자열 압축 & 행렬 90도 제자리 회전",
                "when": "연속 문자 묶기(Run-Length) 또는 2D 행렬 회전 구현 시",
                "code": "def compress(s: str) -> str:\n"
                        "    if not s: return s\n"
                        "    out, cnt = [], 1\n"
                        "    for i in range(1, len(s) + 1):\n"
                        "        if i < len(s) and s[i] == s[i - 1]:\n"
                        "            cnt += 1\n"
                        "        else:\n"
                        "            out.append(f'{s[i - 1]}{cnt}')\n"
                        "            cnt = 1\n"
                        "    res = ''.join(out)\n"
                        "    return res if len(res) < len(s) else s\n\n"
                        "def rotate_90(m):\n"
                        "    n = len(m)\n"
                        "    for r in range(n):\n"
                        "        for c in range(r + 1, n):\n"
                        "            m[r][c], m[c][r] = m[c][r], m[r][c]\n"
                        "    for row in m:\n"
                        "        row.reverse()",
                "note": "행렬 전치 루프에서 `c`를 `r + 1`부터 시작해야 같은 칸을 두 번 바꿔 원상 복구되는 실수를 막습니다.",
            },
        ],
        "pitfalls": [
            "ASCII(128자) vs 유니코드, 대소문자 구분, 공백 무시 여부를 안 묻고 넘어가는 실수",
            "행렬에서 0이 있는 행/열을 0으로 바꿀 때, 순회하면서 바로 0으로 덮어써서 행렬 전체가 0이 되는 실수(먼저 0이 있던 행·열 목록만 기록한 뒤 한꺼번에 0 처리!)",
            "문자열 회전 확인(`waterbottle`이 `erbottlewat`의 회전인가): `s2 in (s1 + s1)` 한 줄 트릭을 기억해 두세요!",
        ],
        "checklist": [
            "배열과 해시 테이블(`dict`/`set`)의 장단점과 시간 복잡도를 바로 말할 수 있다.",
            "문자열을 루프 안에서 이어 붙일 때 왜 리스트 + `''.join()`을 써야 하는지 안다.",
            "투 포인터와 행렬 90도 회전(전치 + 행 반전)을 손으로 그릴 수 있다.",
        ],
    },
    2: {
        "ch": 2,
        "code_label": "2장",
        "stage": "beginner",
        "title_ko": "연결 리스트",
        "title_en": "Linked Lists",
        "est_min": 25,
        "level": "★☆☆ 입문",
        "prereq": ["기초 1. 클래스·참조", "1장 배열과 문자열"],
        "prereq_chs": [-1, 1],
        "summary": "기차 칸(노드)들이 고리(`next`)로 이어진 자료구조입니다. 배열과 달리 중간 삽입·삭제가 O(1)이지만 인덱스로 바로 점프할 수 없습니다. '더미 노드', '런너(Fast/Slow)', '3포인터 뒤집기' 3가지만 마스터하면 끝납니다.",
        "sections": [
            {
                "title": "1. 연결 리스트의 구조와 더미(Dummy) 노드 마법",
                "analogy": "배열은 번호가 붙은 아파트 호수, 연결 리스트는 '다음 보물 위치를 적은 쪽지(`next`)를 따라가는 보물찾기'예요.",
                "body": "• 각 노드는 값(`val`)과 다음 노드를 가리키는 화살표(`next`)를 가집니다. 마지막 노드의 `next`는 `None`입니다.\n"
                        "• **왜 더미 노드(`dummy = Node(0, head)`)를 쓰나요?**\n"
                        "  맨 첫 번째 노드(`head`)를 삭제하거나 맨 앞에 새 노드를 붙일 때, `head`는 앞에 '이전 노드'가 없어서 예외 처리가 꼬이기 쉽습니다. 맨 앞에 가짜 노드 `dummy`를 세워두면 `head`도 평범한 중간 노드가 되어 코드가 절반으로 줄고 버그가 사라집니다!",
                "diagram": "더미 노드 없을 때: head가 바뀌면 매번 if head == ... 예외 처리\n"
                           "더미 노드 있을 때: [dummy] -> [10] -> [20] -> [30] -> None\n"
                           "                  작업 후 return dummy.next 끝!",
                "walkthrough": "예시: [10] -> [20] -> [30] 에서 값 10(맨 앞) 삭제하기\n"
                               "dummy = Node(0, head)   # [0] -> [10] -> [20] -> [30]\n"
                               "cur = dummy\n"
                               "cur.next.val == 10 발견 -> cur.next = cur.next.next\n"
                               "결과: dummy -> [20] -> [30] -> return dummy.next = [20]",
            },
            {
                "title": "2. 런너(Runner · Fast & Slow 투 포인터) 기법",
                "analogy": "운동장 트랙을 1배속으로 걷는 거북이(`slow`)와 2배속으로 뛰는 토끼(`fast`)를 동시에 출발시키는 거예요.",
                "body": "연결 리스트는 전체 길이 N을 모르기 때문에, 포인터 2개의 속도나 간격 차이로 한 번에(1-Pass) 답을 찾습니다:\n"
                        "① **정중앙 노드 찾기**: `slow` 1칸, `fast` 2칸 이동 → `fast`가 끝에 닿으면 `slow`가 정확히 절반 위치!\n"
                        "② **뒤에서 K번째 노드 찾기**: `fast`를 먼저 K칸 앞세운 뒤, 둘 다 1칸씩 전진 → `fast`가 `None`이 되는 순간 `slow`가 뒤에서 K번째!\n"
                        "③ **사이클(루프) 탐지 & 시작점 찾기**: 루프가 있으면 토끼와 거북이가 반드시 루프 안에서 만납니다. 만난 지점에서 한 명을 `head`로 되돌리고 둘 다 1칸씩 걸으면 **정확히 루프 입구**에서 다시 만납니다!",
                "diagram": "뒤에서 K=2번째 노드 찾기:\n"
                           "[1] -> [2] -> [3] -> [4] -> [5] -> None\n"
                           "1단계: fast만 2칸 전진 -> slow=[1], fast=[3]\n"
                           "2단계: 둘 다 1칸씩 전진 -> slow=[4], fast=None -> 정답 [4]!",
                "walkthrough": "중간 노드 찾기: [1] -> [2] -> [3] -> [4] -> [5]\n"
                               "시작: slow=1, fast=1\n"
                               "1회: slow=2, fast=3\n"
                               "2회: slow=3, fast=5 (fast.next가 None -> 종료!)\n"
                               "정답: slow = 3 (정중앙)",
            },
            {
                "title": "3. 제자리 역순 뒤집기 (3포인터: prev, cur, nxt)",
                "analogy": "기차 칸 사이의 연결 고리를 하나씩 풀어서 반대 방향으로 다시 거는 작업이에요. 고리를 풀기 전에 반드시 '다음 칸 위치(`nxt`)'를 손으로 잡아둬야 기차가 안 떨어져 나갑니다!",
                "body": "매 반복마다 딱 4줄을 순서대로 실행합니다:\n"
                        "1) `nxt = cur.next` (다음 칸 미리 잡기)\n"
                        "2) `cur.next = prev` (화살표를 뒤로 꺾기)\n"
                        "3) `prev = cur` (`prev` 한 칸 전진)\n"
                        "4) `cur = nxt` (`cur` 한 칸 전진)",
                "diagram": "전: None   [1] -> [2] -> [3] -> None\n"
                           "    prev   cur    nxt\n"
                           "후: None <- [1]   [2] -> [3] -> None\n"
                           "           prev   cur",
                "walkthrough": "[1] -> [2] -> [3] 뒤집기\n"
                               "초기: prev=None, cur=1\n"
                               "1회: nxt=2, 1->None, prev=1, cur=2\n"
                               "2회: nxt=3, 2->1,    prev=2, cur=3\n"
                               "3회: nxt=None, 3->2, prev=3, cur=None (종료)\n"
                               "반환 prev = [3]->[2]->[1]->None!",
            },
        ],
        "complexity": [
            {"op": "K번째 원소 접근", "avg": "O(N)", "worst": "O(N)", "note": "head부터 하나씩 따라가야 함"},
            {"op": "맨 앞 삽입/삭제", "avg": "O(1)", "worst": "O(1)", "note": "포인터 1개만 변경"},
            {"op": "이전 노드를 알 때 삽입/삭제", "avg": "O(1)", "worst": "O(1)", "note": "배열(O(N))보다 압도적 장점"},
            {"op": "제자리 역순 뒤집기", "avg": "O(N)", "worst": "O(N)", "note": "추가 공간 O(1)"},
        ],
        "patterns": [
            {
                "title": "더미 노드 + 3포인터 역순 뒤집기",
                "when": "노드 삭제, 값 기준 분할(Partition), 리스트 뒤집기, 회문 확인",
                "code": "def reverse_list(head):\n"
                        "    prev, cur = None, head\n"
                        "    while cur:\n"
                        "        nxt = cur.next      # 1) 다음 노드 보관\n"
                        "        cur.next = prev     # 2) 방향 뒤집기\n"
                        "        prev, cur = cur, nxt # 3) 한 칸씩 전진\n"
                        "    return prev",
                "note": "회문(Palindrome) 확인은 ① 런너로 중간 찾기 → ② 뒷부분 `reverse_list` → ③ 앞·뒤 차례 비교로 O(N) 시간·O(1) 공간에 끝납니다.",
            },
            {
                "title": "런너 기법 (뒤에서 K번째 & 사이클 시작점)",
                "when": "길이를 모르는 연결 리스트에서 뒤에서 K번째 노드나 루프 입구를 찾을 때",
                "code": "def kth_from_end(head, k):\n"
                        "    slow = fast = head\n"
                        "    for _ in range(k):\n"
                        "        if not fast: return None\n"
                        "        fast = fast.next\n"
                        "    while fast:\n"
                        "        slow, fast = slow.next, fast.next\n"
                        "    return slow\n\n"
                        "def detect_cycle_start(head):\n"
                        "    slow = fast = head\n"
                        "    while fast and fast.next:\n"
                        "        slow, fast = slow.next, fast.next.next\n"
                        "        if slow is fast:\n"
                        "            slow = head\n"
                        "            while slow is not fast:\n"
                        "                slow, fast = slow.next, fast.next\n"
                        "            return slow\n"
                        "    return None",
                "note": "반드시 `while fast and fast.next:` 순서로 체크해야 `fast`가 `None`일 때 오류가 안 납니다.",
            },
        ],
        "pitfalls": [
            "`nxt = cur.next`를 저장하기 전에 `cur.next`를 덮어써서 뒷부분 리스트 전체를 잃어버리는 실수",
            "빈 리스트(`head is None`)나 노드 1개짜리 리스트에서 `head.next` 접근 오류",
            "분할(Partition) 후 두 리스트를 합칠 때 마지막 노드의 `.next = None`을 끊지 않아 무한 루프가 생기는 버그",
            "두 리스트 교차점(Intersection)은 '값(`val`)이 같은 노드'가 아니라 **메모리 참조(`a is b`)가 같은 노드**를 뜻함!",
        ],
        "checklist": [
            "더미 노드를 써서 `head` 변경 예외를 없애는 방법을 설명할 수 있다.",
            "런너(Fast/Slow) 기법으로 중간 노드·뒤에서 K번째·사이클을 찾는 원리를 설명할 수 있다.",
            "`prev, cur, nxt`로 연결 리스트 뒤집기를 보지 않고 작성할 수 있다.",
        ],
    },
    3: {
        "ch": 3,
        "code_label": "3장",
        "stage": "beginner",
        "title_ko": "스택과 큐",
        "title_en": "Stacks and Queues",
        "est_min": 20,
        "level": "★☆☆ 입문",
        "prereq": ["1장 배열과 문자열", "2장 연결 리스트"],
        "prereq_chs": [1, 2],
        "summary": "넣고 빼는 입구가 정해진 두 자료구조: 뷔페 접시 쌓기(스택 · LIFO)와 카페 줄 서기(큐 · FIFO)입니다. 바로 다음 2단계(트리 DFS · 그래프 BFS)의 핵심 부품이 되므로 여기서 확실히 익혀 둡니다.",
        "sections": [
            {
                "title": "1. 스택(LIFO) vs 큐(FIFO) — 언제 뭘 쓰나?",
                "analogy": "스택은 '프링글스 통(맨 위 과자부터 꺼냄)', 큐는 '놀이공원 줄 서기(먼저 줄 선 사람부터 입장)'예요.",
                "body": "• **스택(Stack · Last-In First-Out)**: 가장 최근에 넣은 것을 가장 먼저 꺼냅니다.\n"
                        "  - 파이썬 구현: 그냥 일반 `list` (`st.append(x)`, `st.pop()`, 맨 위 보기 `st[-1]`) → 모두 **O(1)**!\n"
                        "  - 신호 키워드: '가장 최근 것과 짝짓기(괄호)', '되돌리기(Undo)', '깊이 우선(DFS)', '재귀를 반복문으로'.\n"
                        "• **큐(Queue · First-In First-Out)**: 가장 먼저 넣은 것을 가장 먼저 꺼냅니다.\n"
                        "  - 파이썬 구현: 반드시 **`collections.deque`** (`q.append(x)`, `q.popleft()`) → 모두 **O(1)**! (`list.pop(0)`은 O(N)이라 절대 금지!)\n"
                        "  - 신호 키워드: '들어온 순서대로 처리', '최단 거리 물결 탐색(BFS)', '대기열'.",
                "diagram": "Stack (LIFO · list):          Queue (FIFO · deque):\n"
                           "  append/pop -> [ 3 ] <- top    popleft <- [ 1 | 2 | 3 ] <- append\n"
                           "                [ 2 ]                      front         rear\n"
                           "                [ 1 ]",
                "walkthrough": "괄호 검사 예시: s = '([{}])'\n"
                               "'(' -> push -> ['(']\n"
                               "'[' -> push -> ['(', '[']\n"
                               "'{' -> push -> ['(', '[', '{']\n"
                               "'}' -> top이 '{' 짝 맞음! pop -> ['(', '[']\n"
                               "']' -> top이 '[' 짝 맞음! pop -> ['(']\n"
                               "')' -> top이 '(' 짝 맞음! pop -> [] (비었으니 올바른 괄호!)",
            },
            {
                "title": "2. 면접 단골 3대 트릭: MinStack · 두 스택 큐 · 스택 정렬",
                "analogy": "두 스택 큐는 '입고 상자(`in_stack`)에 쌓아 두었다가, 출고 상자(`out_stack`)가 비었을 때만 통째로 뒤집어 쏟아붓는 것'이에요.",
                "body": "① **O(1) 최솟값 스택 (`MinStack`)**: 값을 넣을 때 `(값, 지금까지 최솟값)`을 함께 저장하면 `pop()`을 해도 바로 아래 칸에 이전 최솟값이 그대로 남아 O(1)!\n"
                        "② **스택 2개로 큐 만들기**: 넣을 땐 `in_st.append(x)` (O(1)), 뺄 땐 `out_st`가 비었을 때만 `in_st`를 전부 `out_st`로 옮겨 `pop()` → 원소 하나당 평생 최대 2번만 움직이므로 **평균(분할 상환) O(1)**!\n"
                        "③ **임시 스택 1개로 스택 정렬**: 원래 스택에서 하나(`tmp`)를 꺼내, 정렬 스택의 맨 위가 `tmp`보다 크면 다시 원래 스택으로 옮긴 뒤 제자리에 끼워 넣습니다(삽입 정렬과 같은 원리 · O(N²)).",
                "diagram": "두 스택 큐 (1, 2, 3 넣고 하나 빼기):\n"
                           "enqueue 1,2,3: in=[1, 2, 3], out=[]\n"
                           "dequeue 요청 : out 비었음 -> in을 뒤집어 이동! in=[], out=[3, 2, 1]\n"
                           "out.pop()    : 1 반환! (FIFO 성공!)",
                "walkthrough": "MinStack 추적: push(5) -> push(3) -> push(7) -> pop() -> get_min()\n"
                               "1) push(5): [(5, min=5)]\n"
                               "2) push(3): [(5, 5), (3, min=3)]\n"
                               "3) push(7): [(5, 5), (3, 3), (7, min=3)]\n"
                               "4) pop()  : (7, 3) 제거 -> top은 (3, 3)\n"
                               "5) get_min(): top의 min = 3 즉시 반환 O(1)!",
            },
        ],
        "complexity": [
            {"op": "스택 `append` / `pop` / `[-1]`", "avg": "O(1)", "worst": "O(1)", "note": "파이썬 `list` 사용"},
            {"op": "큐 `deque.append` / `popleft`", "avg": "O(1)", "worst": "O(1)", "note": "`list.pop(0)`은 O(N)이라 금지"},
            {"op": "두 스택 큐 `enqueue` / `dequeue`", "avg": "분할 상환 O(1)", "worst": "O(N) (옮길 때)", "note": "N번 합계 O(N)"},
        ],
        "patterns": [
            {
                "title": "O(1) MinStack & 두 스택으로 만든 큐",
                "when": "스택 최솟값 O(1) 유지 또는 스택 2개로 FIFO 큐를 구현할 때",
                "code": "class MinStack:\n"
                        "    def __init__(self):\n"
                        "        self.st = []   # (값, 현재까지 최솟값)\n"
                        "    def push(self, x):\n"
                        "        m = x if not self.st else min(x, self.st[-1][1])\n"
                        "        self.st.append((x, m))\n"
                        "    def pop(self): return self.st.pop()[0]\n"
                        "    def get_min(self): return self.st[-1][1]\n\n"
                        "class TwoStackQueue:\n"
                        "    def __init__(self):\n"
                        "        self.in_st, self.out_st = [], []\n"
                        "    def enqueue(self, x): self.in_st.append(x)\n"
                        "    def dequeue(self):\n"
                        "        if not self.out_st:\n"
                        "            while self.in_st:\n"
                        "                self.out_st.append(self.in_st.pop())\n"
                        "        return self.out_st.pop()",
                "note": "두 스택 큐는 매번 옮기지 않고 **`out_st`가 비었을 때만** 옮기는 게 O(1)의 핵심입니다.",
            },
            {
                "title": "보조 스택 1개로 스택 정렬하기",
                "when": "다른 자료구조 없이 스택 1개만 더 써서 작은 값이 위로 오게 정렬할 때",
                "code": "def sort_stack(st):\n"
                        "    s = []                       # 큰 값이 위로 가게 쌓는 보조 스택\n"
                        "    while st:\n"
                        "        tmp = st.pop()\n"
                        "        while s and s[-1] > tmp:\n"
                        "            st.append(s.pop())   # tmp보다 큰 원소 잠시 되돌리기\n"
                        "        s.append(tmp)\n"
                        "    while s:                     # 다시 옮기면 작은 값이 맨 위로!\n"
                        "        st.append(s.pop())",
                "note": "카드를 손에 쥐고 알맞은 자리에 끼워 넣는 삽입 정렬을 스택 두 개로 흉내 낸 것입니다.",
            },
        ],
        "pitfalls": [
            "빈 스택/큐에서 `pop()`이나 `[-1]`을 호출해 `IndexError` 발생 → 항상 `if not st:` 먼저 확인!",
            "파이썬에서 큐를 `list`로 만들고 `pop(0)`을 써서 O(N²) 시간 초과",
            "괄호 문제에서 루프가 끝난 뒤 스택이 비어있는지(`return not st`) 확인 안 해서 `'((('`를 True로 통과시키는 실수",
        ],
        "checklist": [
            "스택(LIFO)과 큐(FIFO)의 차이와 파이썬 구현 도구(`list` vs `deque`)를 바로 말할 수 있다.",
            "`MinStack`과 `TwoStackQueue`가 왜 O(1)인지 설명할 수 있다.",
            "빈 스택/큐 예외 처리와 괄호 검증 종료 조건을 놓치지 않는다.",
        ],
    },
    4: {
        "ch": 4,
        "code_label": "4장",
        "stage": "core",
        "title_ko": "트리와 그래프",
        "title_en": "Trees and Graphs",
        "est_min": 30,
        "level": "★★☆ 핵심",
        "prereq": ["2장 연결 리스트", "3장 스택·큐", "10장 정렬과 탐색"],
        "prereq_chs": [2, 3, 10],
        "summary": "연결 리스트의 '다음 화살표'가 2개(`left`, `right`)로 늘어나면 트리, 여러 개로 자유롭게 이어지면 그래프입니다. 이진 탐색 트리(BST), 트리 순회 3종, DFS·BFS, 위상 정렬을 한눈에 마스터합니다.",
        "sections": [
            {
                "title": "1. 트리(Tree)와 이진 탐색 트리(BST) — 10장 이진 탐색의 트리 버전!",
                "analogy": "일반 트리는 '가계도/폴더 구조', 이진 탐색 트리(BST)는 '왼쪽엔 나보다 작은 값 전부, 오른쪽엔 나보다 큰 값 전부를 배치해 이진 탐색을 할 수 있게 만든 가계도'예요.",
                "body": "• **핵심 용어**: 맨 위 `루트(Root)`, 자식이 없는 끝 `리프(Leaf)`, 루트에서 가장 먼 리프까지의 층수 `높이(Height)`.\n"
                        "• **BST 절대 조건**: 바로 옆 자식만 작은 게 아니라 **왼쪽 서브트리 전체 ≤ 현재 노드 < 오른쪽 서브트리 전체**가 성립해야 합니다!\n"
                        "• **순회(Traversal) 3종 — 내(`root`)를 언제 방문하느냐 차이**:\n"
                        "  - **중위(In-order: 왼 → 나 → 오)**: **BST를 중위 순회하면 오름차순 정렬된 배열이 나옵니다!**\n"
                        "  - **전위(Pre-order: 나 → 왼 → 오)**: 트리를 그대로 복사하거나 파일로 저장할 때.\n"
                        "  - **후위(Post-order: 왼 → 오 → 나)**: 자식들의 결과(높이·균형·합)를 받아서 내 답을 계산할 때!",
                "diagram": "        8          전위(나-왼-오): 8 -> 4 -> 2 -> 6 -> 12 -> 10 -> 14\n"
                           "      /   \\        중위(왼-나-오): 2 -> 4 -> 6 -> 8 -> 10 -> 12 -> 14 (정렬!)\n"
                           "     4     12      후위(왼-오-나): 2 -> 6 -> 4 -> 10 -> 14 -> 12 -> 8\n"
                           "    / \\   /  \\\n"
                           "   2   6 10  14",
                "walkthrough": "왜 바로 아래 자식만 비교하면 BST 검증이 틀릴까?\n"
                               "     8\n"
                               "    / \\\n"
                               "   4   12\n"
                               "    \\\n"
                               "     10  <-- 4보다 크니 ok 같지만, 루트 8의 왼쪽인데 10 > 8이라 BST 위반!\n"
                               "=> 해결: 재귀로 내려갈 때 허용 범위 (lo, hi)를 함께 넘겨준다!",
            },
            {
                "title": "2. 그래프 탐색: DFS(깊이 우선) vs BFS(너비 우선)",
                "analogy": "DFS는 '미로에서 한 골목을 막다른 길까지 끝까지 들어가 보고 되돌아 나오기(스택/재귀)', BFS는 '호수에 돌을 던졌을 때 1칸, 2칸, 3칸 물결이 동그랗게 퍼져 나가기(큐 `deque`)'예요.",
                "body": "• 그래프는 사이클(빙글빙글 도는 길)이 있을 수 있으므로 **반드시 `visited = set()`**으로 방문 기록을 남겨야 무한 루프에 안 빠집니다!\n"
                        "• **DFS 선택 시**: '경로가 존재하는가?', '모든 연결 덩어리(섬 개수) 세기', '사이클 판별' — 재귀 5줄로 가장 짧고 깔끔합니다.\n"
                        "• **BFS 선택 시**: **'A에서 B까지 최소 이동 횟수(최단 경로)'** — 가까운 거리부터 차례대로 보므로 처음 도착한 순간이 무조건 최단 거리입니다!",
                "diagram": "그래프 인접 리스트 표현:\n"
                           "graph = {'A': ['B', 'C'], 'B': ['D'], 'C': ['D'], 'D': []}\n"
                           "BFS 거리: dist(A)=0 -> dist(B)=1, dist(C)=1 -> dist(D)=2",
                "walkthrough": "BFS 최단 거리 추적 (A -> D):\n"
                               "q = deque([('A', 0)]), seen = {'A'}\n"
                               "1) pop ('A', 0) -> 이웃 B, C를 seen에 추가, q=[('B',1), ('C',1)]\n"
                               "2) pop ('B', 1) -> 이웃 D를 seen에 추가, q=[('C',1), ('D',2)]\n"
                               "3) pop ('C', 1) -> D는 이미 seen이라 건너뜀\n"
                               "4) pop ('D', 2) -> 목표 D 도착! 최단 거리 = 2",
            },
            {
                "title": "3. 위상 정렬(Topological Sort) — 선이수 과목 순서 정하기",
                "analogy": "우리가 지금 공부하는 것처럼 '기초 1을 들어야 1장을 듣고, 1장을 들어야 2장을 듣는' 수강 신청 순서를 자동으로 뽑아주는 알고리즘이에요!",
                "body": "• 각 노드마다 '나보다 먼저 끝내야 하는 화살표 수(**진입 차수 `indegree`**)'를 셉니다.\n"
                        "• `indegree == 0`(지금 바로 시작 가능한 과목)을 전부 큐에 넣고 하나씩 꺼내면서, 연결된 다음 과목들의 `indegree`를 1씩 뺍니다.\n"
                        "• 새로 `indegree == 0`이 된 과목을 큐에 넣기를 반복! 끝났는데 전체 과목 수보다 덜 뽑혔다면 **순환 모순(사이클)**이 있다는 뜻입니다.",
                "diagram": "A -> C, B -> C, C -> D\n"
                           "진입차수: A(0), B(0), C(2), D(1)\n"
                           "큐 시작: [A, B] -> A 꺼냄(C:1) -> B 꺼냄(C:0, 큐 추가) -> C 꺼냄(D:0) -> D 꺼냄\n"
                           "완성 순서: A -> B -> C -> D",
                "walkthrough": None,
            },
        ],
        "complexity": [
            {"op": "그래프 DFS / BFS", "avg": "O(V + E)", "worst": "O(V + E)", "note": "V=정점 수, E=간선 수"},
            {"op": "균형 BST 탐색/삽입", "avg": "O(log N)", "worst": "O(N) (한쪽 쏠림)", "note": "균형 트리 높이 = log N"},
            {"op": "위상 정렬 (Kahn BFS)", "avg": "O(V + E)", "worst": "O(V + E)", "note": "사이클 탐지 동시 가능"},
            {"op": "최소 힙 `heappush`/`heappop`", "avg": "O(log N)", "worst": "O(log N)", "note": "최솟값 `h[0]` 조회는 O(1)"},
        ],
        "patterns": [
            {
                "title": "BFS 최단 경로 & 범위 전달 BST 검증",
                "when": "두 노드 사이 최단 거리 또는 트리가 유효한 BST인지 확인할 때",
                "code": "from collections import deque\n\n"
                        "def shortest_path(graph, start, target):\n"
                        "    q = deque([(start, 0)])\n"
                        "    seen = {start}                 # 큐에 넣을 때 바로 방문 표시!\n"
                        "    while q:\n"
                        "        node, dist = q.popleft()\n"
                        "        if node == target:\n"
                        "            return dist\n"
                        "        for nxt in graph.get(node, []):\n"
                        "            if nxt not in seen:\n"
                        "                seen.add(nxt)\n"
                        "                q.append((nxt, dist + 1))\n"
                        "    return -1\n\n"
                        "def is_bst(node, lo=float('-inf'), hi=float('inf')):\n"
                        "    if not node: return True\n"
                        "    if not (lo < node.val <= hi): return False\n"
                        "    return is_bst(node.left, lo, node.val) and is_bst(node.right, node.val, hi)",
                "note": "BFS에서 꺼낼 때가 아니라 **큐에 넣을 때 `seen.add()`** 해야 중복 삽입 폭발을 막습니다.",
            },
            {
                "title": "위상 정렬 (Kahn BFS) & 후위 순회 균형 트리 검사(O(N))",
                "when": "빌드 순서 정하기(Build Order) 또는 트리 균형 여부 O(N) 검사",
                "code": "from collections import deque\n\n"
                        "def topo_sort(nodes, deps):  # (a, b): a 먼저, 그다음 b\n"
                        "    g = {u: [] for u in nodes}\n"
                        "    indeg = {u: 0 for u in nodes}\n"
                        "    for a, b in deps:\n"
                        "        g[a].append(b); indeg[b] += 1\n"
                        "    q = deque([u for u in nodes if indeg[u] == 0])\n"
                        "    order = []\n"
                        "    while q:\n"
                        "        u = q.popleft()\n"
                        "        order.append(u)\n"
                        "        for v in g[u]:\n"
                        "            indeg[v] -= 1\n"
                        "            if indeg[v] == 0:\n"
                        "                q.append(v)\n"
                        "    return order if len(order) == len(nodes) else []\n\n"
                        "def is_balanced(root):\n"
                        "    def height(node):\n"
                        "        if not node: return 0\n"
                        "        lh, rh = height(node.left), height(node.right)\n"
                        "        if lh == -1 or rh == -1 or abs(lh - rh) > 1:\n"
                        "            return -1                  # 불균형 신호 즉시 전파\n"
                        "        return max(lh, rh) + 1\n"
                        "    return height(root) != -1",
                "note": "후위 순회로 '높이'와 '불균형(-1)'을 한 번에 올려 보내면 모든 노드를 딱 1번씩만 방문해 O(N)이 됩니다.",
            },
        ],
        "pitfalls": [
            "BST 검증 시 바로 아래 자식만 비교해 조상 제약을 놓치는 실수(반드시 `(lo, hi)` 범위 전달!)",
            "그래프 탐색에서 `visited`를 안 넣거나, BFS에서 꺼낼 때 `visited`를 찍어 시간 초과 나는 실수",
            "트리가 비어 있는 경우(`root is None`)와 연결되지 않은 그래프(섬이 여러 개)를 놓치는 실수",
        ],
        "checklist": [
            "전위·중위·후위 순회의 방문 순서와 BST 중위 순회의 결과를 바로 말할 수 있다.",
            "최단 경로에 왜 DFS가 아니라 BFS(`deque`)를 쓰는지 설명할 수 있다.",
            "범위 전달 BST 검증과 진입 차수 위상 정렬을 작성할 수 있다.",
        ],
    },
    5: {
        "ch": 5,
        "code_label": "5장",
        "stage": "core",
        "title_ko": "비트 연산",
        "title_en": "Bit Manipulation",
        "est_min": 20,
        "level": "★★☆ 핵심",
        "prereq": ["기초 1. 파이썬 쌩기초", "기초 2. Big-O"],
        "prereq_chs": [-1, 0],
        "summary": "정수를 0과 1의 전구 스위치 줄로 다루는 장입니다. 겉보기엔 어려워 보이지만 'i번 전구 확인/켜기/끄기' 3줄과 `n & (n - 1)`, XOR 성질만 알면 아주 깔끔하게 풀립니다.",
        "sections": [
            {
                "title": "1. 2진수와 비트 연산자 6종 — 전구 스위치로 이해하기",
                "analogy": "숫자 13(`1101`)은 '8W, 4W, 2W, 1W 전구 4개 중 8W·4W·1W만 켜진 상태'예요. 비트 연산은 이 전구들을 한 번에 켜고 끄는 스위치 조작입니다.",
                "body": "• **`&` (AND)**: 둘 다 1일 때만 1 → 특정 전구만 골라 확인하거나 끄기(마스크).\n"
                        "• **`|` (OR)**: 하나라도 1이면 1 → 특정 전구를 무조건 켜기.\n"
                        "• **`^` (XOR)**: 서로 다르면 1, 같으면 0 → **같은 수끼리 XOR하면 0(`x ^ x == 0`)**, `x ^ 0 == x`!\n"
                        "• **`~` (NOT)**: 0↔1 전부 뒤집기.\n"
                        "• **`<< k` / `>> k`**: 왼쪽 시프트(`× 2^k`) / 오른쪽 시프트(`÷ 2^k`).\n"
                        "• **2의 보수(음수 표현)**: 컴퓨터는 `-x`를 `(~x) + 1`로 저장해 덧셈 회로 하나로 뺄셈까지 처리합니다.",
                "diagram": "숫자 13 = 1*8 + 1*4 + 0*2 + 1*1 = 1 1 0 1 (2진수)\n"
                           "자리 번호 (오른쪽부터 0번):        3 2 1 0\n"
                           "(1 << 2) = 1을 왼쪽으로 2칸 =     0 1 0 0 (= 4)",
                "walkthrough": "XOR 마법 예시: [4, 1, 2, 1, 2]에서 짝 없는 홀로 남은 수 찾기 (O(N), 공간 O(1))\n"
                               "ans = 0 ^ 4 ^ 1 ^ 2 ^ 1 ^ 2\n"
                               "    = 4 ^ (1 ^ 1) ^ (2 ^ 2) = 4 ^ 0 ^ 0 = 4!",
            },
            {
                "title": "2. 암기 필수 4줄: Get · Set · Clear · `n & (n - 1)`",
                "analogy": "`1 << i`는 '딱 i번 전구 하나만 켠 손전등(마스크)'이에요.",
                "body": "① **i번 비트 확인(Get)**: `(n & (1 << i)) != 0`\n"
                        "② **i번 비트 켜기(Set)**: `n | (1 << i)`\n"
                        "③ **i번 비트 끄기(Clear)**: `n & ~(1 << i)`\n"
                        "④ **맨 오른쪽 1비트 하나 끄기**: **`n & (n - 1)`**\n"
                        "   - `n > 0 and (n & (n - 1)) == 0` ⇒ **n이 2의 거듭제곱(1, 2, 4, 8...)인지 O(1) 판별!**\n"
                        "   - `while n: n &= n - 1; cnt += 1` ⇒ **1의 개수 세기!**",
                "diagram": "n       = 1 0 1 0 0  (20)\n"
                           "n - 1   = 1 0 0 1 1  (19)  <- 맨 오른쪽 1이 0이 되고, 그 뒤 0들이 1로!\n"
                           "n&(n-1) = 1 0 0 0 0  (16)  <- 맨 오른쪽 1비트만 쏙 사라짐!",
                "walkthrough": "예시: a = 29 (11101)을 b = 15 (01111)로 바꾸려면 몇 비트를 뒤집어야 할까?\n"
                               "1) a ^ b = 11101 ^ 01111 = 10010 (다른 자리만 1!)\n"
                               "2) 10010의 1 개수 세기: 10010 -> 10000 -> 00000 (2번!) -> 정답 2비트",
            },
        ],
        "complexity": [
            {"op": "비트 연산자 (`&`, `|`, `^`, `<<`, `>>`)", "avg": "O(1)", "worst": "O(1)", "note": "CPU 단일 명령어"},
            {"op": "1비트 개수 세기 (`n &= n - 1`)", "avg": "O(k)", "worst": "O(b)", "note": "k=1의 개수, b=전체 비트 수"},
        ],
        "patterns": [
            {
                "title": "비트 기본 4종 세트 & 구간 비트 삽입",
                "when": "특정 비트 조회/변경, 두 수의 다른 비트 수, 비트 구간 교체",
                "code": "def get_bit(n, i):   return (n & (1 << i)) != 0\n"
                        "def set_bit(n, i):   return n | (1 << i)\n"
                        "def clear_bit(n, i): return n & ~(1 << i)\n\n"
                        "def bit_diff_count(a, b):\n"
                        "    c, cnt = a ^ b, 0\n"
                        "    while c:\n"
                        "        c &= c - 1\n"
                        "        cnt += 1\n"
                        "    return cnt",
                "note": "파이썬 정수는 비트 길이 제한이 없으므로 32비트 연산 시 `& 0xFFFFFFFF`로 32비트 폭을 고정하세요.",
            },
        ],
        "pitfalls": [
            "연산자 우선순위 실수: `n & 1 == 0`은 `n & (1 == 0)`으로 해석됨! 반드시 **`(n & 1) == 0`**처럼 괄호 필수!",
            "파이썬에서 음수에 `>>`를 계속하면 `-1`에서 무한 루프(`& 0xFFFFFFFF` 마스크로 해결)",
            "산술 시프트(`>>`, 부호 비트 채움)와 논리 시프트(`>>>`, 무조건 0 채움)를 혼동하는 실수",
        ],
        "checklist": [
            "Get / Set / Clear 3줄과 `n & (n - 1)`의 의미를 보지 않고 설명할 수 있다.",
            "XOR 성질(`x ^ x = 0`)과 비트 연산 괄호 우선순위를 기억한다.",
            "2진수 자리값(1, 2, 4, 8, 16...)으로 작은 수를 바로 변환할 수 있다.",
        ],
    },
    6: {
        "ch": 6,
        "code_label": "6장",
        "stage": "concept",
        "title_ko": "수학·논리 퍼즐",
        "title_en": "Math and Logic Puzzles",
        "est_min": 20,
        "level": "★★☆ 개념·설계",
        "prereq": ["기초 2. Big-O", "1단계 기초 자료구조"],
        "prereq_chs": [0, 1],
        "summary": "정수론(소수·에라토스테네스의 체·최대공약수), 확률 기본 공식, 그리고 면접 논리 퍼즐을 '감'이 아니라 '규칙과 불변량'으로 풀어내는 3가지 사고 도구를 익힙니다.",
        "sections": [
            {
                "title": "1. 정수론 핵심: 소수(Prime)와 최대공약수(GCD)",
                "analogy": "소수는 '더 이상 쪼갤 수 없는 레고 기본 블록'이에요. 모든 자연수는 이 소수 블록들의 곱으로 유일하게 분해됩니다.",
                "body": "• **단일 소수 판별 `O(√N)`**: `n = a × b`라면 둘 중 하나는 반드시 `√n` 이하입니다. 그래서 `2..int(√n)`까지만 나눠보면 끝!\n"
                        "• **에라토스테네스의 체 `O(N log log N)`**: 1~N 사이의 소수를 한꺼번에 찾을 때, 2의 배수 지우고, 3의 배수 지우고... 소수 `p`의 배수는 `p²`부터 지웁니다.\n"
                        "• **유클리드 호제법 `O(log N)`**: `gcd(a, b) = gcd(b, a % b)`. 최소공배수 `lcm(a, b) = a * b // gcd(a, b)`.",
                "diagram": "36의 약수 짝: (1,36) (2,18) (3,12) (4,9) (6,6) <- √36=6 이후엔 순서만 뒤집힘!",
                "walkthrough": "gcd(48, 18) 구하기:\n"
                               "gcd(48, 18) -> gcd(18, 48%18=12) -> gcd(12, 18%12=6) -> gcd(6, 12%6=0) -> 정답 6!",
            },
            {
                "title": "2. 논리 퍼즐이 막힐 때 꺼내는 3가지 공식",
                "analogy": "퍼즐은 '천재적 번뜩임'이 아니라 '작은 숫자로 실험 → 패턴 발견 → 수학적 증명' 3단계로 푸는 거예요.",
                "body": "① **작은 N(N=1, 2, 3)부터 손으로 풀기**: 100명 모자 문제·100개 사물함 문제는 N=1, 2, 3만 해보면 규칙이 바로 보입니다.\n"
                        "② **가중치로 정보 한 번에 뽑기**: '저울 1번으로 20개 약통 중 무거운 1통 찾기' → 1번 통에서 1알, 2번 통에서 2알, ..., 20번 통에서 20알을 꺼내 달면 초과 무게가 곧 통 번호!\n"
                        "③ **불변량(Invariant) 찾기**: 도미노로 체스판 덮기(모서리 2칸 자르면 흑/백 개수가 달라져 절대 불가능!), 사물함 열림(약수가 홀수 개인 완전제곱수만 열림!).",
                "diagram": "무거운 약통(1.1g vs 1.0g) 저울 1번에 찾기:\n"
                           "정상 합계: 1+2+...+20 = 210.0g\n"
                           "실제 무게가 211.3g 이라면 -> 초과량 1.3g ÷ 0.1g = 13번 통!",
                "walkthrough": "여사건 확률 예시: 농구 자유투 성공률 p일 때, 3번 던져 2번 이상 넣을 확률?\n"
                               "3번 중 2번 성공: 3 * p^2 * (1-p)\n"
                               "3번 중 3번 성공: p^3\n"
                               "합계 = 3p^2 - 2p^3  (1번 던지기 p와 비교해 p > 0.5면 3번 게임 유리!)",
            },
        ],
        "complexity": [
            {"op": "단일 수 소수 판별", "avg": "O(√N)", "worst": "O(√N)", "note": "√N까지만 나눗셈 확인"},
            {"op": "에라토스테네스의 체", "avg": "O(N log log N)", "worst": "O(N log log N)", "note": "거의 선형 시간"},
            {"op": "유클리드 호제법 GCD", "avg": "O(log N)", "worst": "O(log N)", "note": "파이썬 `math.gcd` 내장"},
        ],
        "patterns": [
            {
                "title": "에라토스테네스의 체 (소수 한꺼번에 구하기)",
                "when": "N 이하의 소수 목록이 필요할 때",
                "code": "def sieve(n: int) -> list[int]:\n"
                        "    if n < 2: return []\n"
                        "    is_prime = [True] * (n + 1)\n"
                        "    is_prime[0] = is_prime[1] = False\n"
                        "    p = 2\n"
                        "    while p * p <= n:\n"
                        "        if is_prime[p]:\n"
                        "            for m in range(p * p, n + 1, p):\n"
                        "                is_prime[m] = False\n"
                        "        p += 1\n"
                        "    return [i for i, ok in enumerate(is_prime) if ok]",
                "note": "`p * p` 미만의 배수는 이미 이전 소수에서 지워졌으므로 `p * p`부터 지우면 됩니다.",
            },
        ],
        "pitfalls": [
            "1을 소수로 착각하는 실수(소수는 2부터!)",
            "확률 문제에서 조건부 확률이나 표본 공간 전체를 안 적고 직관으로 찍는 실수",
            "최악의 경우 균형(계란 떨어뜨리기): 고정 간격(10층씩) 대신 14, 13, 12...처럼 간격을 1씩 줄여야 최악 시도 횟수가 최소화됨",
        ],
        "checklist": [
            "소수 판별이 `√N`까지만 검사해도 되는 이유를 설명할 수 있다.",
            "퍼즐이 막혔을 때 작은 N 대입·가중치 부여·불변량(흑백/홀짝) 3원칙을 적용할 수 있다.",
            "확률의 여사건(`1 - P(아님)`)을 활용해 계산을 단순화할 수 있다.",
        ],
    },
    7: {
        "ch": 7,
        "code_label": "7장",
        "stage": "concept",
        "title_ko": "객체지향 설계",
        "title_en": "Object-Oriented Design",
        "est_min": 20,
        "level": "★★☆ 개념·설계",
        "prereq": ["기초 1. 클래스 기본", "1단계 기초 자료구조"],
        "prereq_chs": [-1, 1],
        "summary": "주차장, 콜센터, 카드 게임 같은 현실 시스템을 클래스와 메서드로 깔끔하게 설계하는 법을 배웁니다. 면접 4단계 프레임워크와 SOLID·핵심 디자인 패턴 4종이 무기입니다.",
        "sections": [
            {
                "title": "1. 객체지향 설계 면접 4단계 공식",
                "analogy": "집을 지을 때 벽돌부터 쌓지 않고 ① 거주자 요구 확인 → ② 방 목록 정하기 → ③ 방 배치도 → ④ 문·배선 연결 순으로 설계하는 것과 같아요.",
                "body": "① **모호함 해소(질문하기)**: '주차장에 오토바이/버스도 들어가나요? 층이 여러 개인가요? 결제도 포함인가요?'\n"
                        "② **핵심 객체(명사) 뽑기**: 문장의 명사가 클래스 후보(`ParkingLot`, `Level`, `ParkingSpot`, `Vehicle`).\n"
                        "③ **관계 정하기**: `is-a`(상속: `Bus`는 `Vehicle`이다) vs `has-a`(합성: `ParkingLot`은 여러 `Level`을 가진다). **유연성을 위해 상속보다 합성(Composition)을 우선**하세요!\n"
                        "④ **핵심 동작(동사) 배치**: `park_vehicle()`, `leave()` 같은 메서드를 가장 적절한 클래스의 책임으로 배치합니다.",
                "diagram": "ParkingLot (1) --has-a--> (*) Level (1) --has-a--> (*) ParkingSpot\n"
                           "Vehicle (추상) <--is-a-- Motorcycle / Car / Bus",
                "walkthrough": "콜센터 설계 예시:\n"
                               "명사: CallCenter, Call, Employee(Respondent / Manager / Director)\n"
                               "동작: dispatch_call() -> 응대 가능한 가장 낮은 직급부터 배정, 못 풀면 escalate()로 상급자에게 넘김!",
            },
            {
                "title": "2. SOLID 원칙 & 실전 디자인 패턴 4선",
                "analogy": "디자인 패턴은 '건축가들이 수십 년간 검증해 이름을 붙여 둔 표준 설계 도면'이에요.",
                "body": "• **SOLID 핵심**: S(단일 책임: 클래스당 역할 하나) · O(개방-폐쇄: 기존 코드 안 고치고 새 타입 확장) · D(구체 클래스 대신 추상 인터페이스에 의존).\n"
                        "• **단골 패턴 4개**:\n"
                        "  - **싱글톤(Singleton)**: 시스템 전체에 객체 딱 1개만 보장(설정·로그 관리자).\n"
                        "  - **팩토리(Factory)**: `create_game(type)`처럼 생성 코드를 한곳에 모아 결합도 낮추기.\n"
                        "  - **전략(Strategy)**: 결제 방식·할인 정책처럼 바뀌는 알고리즘을 교체 가능하게 분리.\n"
                        "  - **옵저버(Observer)**: 상태가 바뀌면 구독자들에게 자동 알림(알람·채팅).",
                "diagram": None,
                "walkthrough": None,
            },
        ],
        "complexity": [
            {"op": "합성 (Composition)", "avg": "유연성 높음", "worst": "-", "note": "런타임 행동 교체 가능 · 상속보다 권장"},
            {"op": "상속 (Inheritance)", "avg": "공통 규약 공유", "worst": "결합도 증가", "note": "명확한 is-a 관계에만 얕게 사용"},
        ],
        "patterns": [
            {
                "title": "추상 클래스(`ABC`) + `Enum` 설계 기본 틀",
                "when": "차량·카드·직원 직급처럼 여러 하위 유형을 깔끔하게 확장할 때",
                "code": "from abc import ABC, abstractmethod\n"
                        "from enum import Enum\n\n"
                        "class Size(Enum):\n"
                        "    SMALL = 1; MEDIUM = 2; LARGE = 3\n\n"
                        "class Vehicle(ABC):\n"
                        "    def __init__(self, plate: str, size: Size):\n"
                        "        self.plate, self.size = plate, size\n"
                        "    @abstractmethod\n"
                        "    def spots_needed(self) -> int: ...\n\n"
                        "class Car(Vehicle):\n"
                        "    def spots_needed(self) -> int: return 1",
                "note": "상태/종류는 문자열 대신 `Enum`으로 고정하면 오타 버그를 원천 차단합니다.",
            },
        ],
        "pitfalls": [
            "요구사항 질문 없이 바로 코드부터 쓰다 면접관이 원한 범위와 어긋나는 실수",
            "모든 걸 상속으로 억지 연결해 클래스 계층이 깊어지는 실수(합성 우선!)",
            "한 클래스에 모든 기능을 몰아넣는 'God Object' 안티패턴",
        ],
        "checklist": [
            "OOD 4단계(질문→명사→관계→동작) 순서대로 설계할 수 있다.",
            "상속(`is-a`)과 합성(`has-a`)의 차이를 예시로 설명할 수 있다.",
            "싱글톤·팩토리·전략·옵저버 패턴의 용도를 한 줄씩 설명할 수 있다.",
        ],
    },
    8: {
        "ch": 8,
        "code_label": "8장",
        "stage": "core",
        "title_ko": "재귀와 동적 계획법(DP)",
        "title_en": "Recursion and Dynamic Programming",
        "est_min": 30,
        "level": "★★☆ 핵심",
        "prereq": ["3장 스택·큐", "4장 트리 재귀", "10장 분할 정복"],
        "prereq_chs": [3, 4, 10],
        "summary": "4장 트리 재귀를 익힌 뒤 넘어오면 훨씬 수월합니다! '큰 문제를 작은 문제로 쪼개고(재귀), 똑같은 계산이 겹치면 메모해 두 번 안 구한다(DP)'가 전부입니다.",
        "sections": [
            {
                "title": "1. 재귀(Recursion) 설계 3원칙 — 믿음의 도약",
                "analogy": "계단 10칸을 오르는 방법은 '9칸까지 올라온 뒤 1칸 더 + 8칸까지 올라온 뒤 2칸 더'예요. 9칸·8칸을 어떻게 올라왔는지는 재귀가 알아서 해결해 준다고 믿으세요!",
                "body": "재귀를 짤 때 모든 호출을 끝까지 머리로 추적하면 헷갈립니다. 딱 3가지만 정하세요:\n"
                        "① **함수 뜻(상태 정의)**: `f(n)`이 무엇을 반환하는지 한 문장으로 정의 (`f(n) = n번째 계단에 도달하는 방법 수`).\n"
                        "② **기저 조건(Base Case)**: 더 안 쪼개도 답을 바로 아는 가장 작은 값 (`n == 0 → 1`, `n < 0 → 0`).\n"
                        "③ **점화식(Transition)**: 작은 값들로 큰 값 조합 (`f(n) = f(n-1) + f(n-2) + f(n-3)`).",
                "diagram": "ways(4) = ways(3) + ways(2) + ways(1)\n"
                           "  ways(0) = 1\n"
                           "  ways(1) = 1\n"
                           "  ways(2) = 2\n"
                           "  ways(3) = 4  => ways(4) = 4 + 2 + 1 = 7가지!",
                "walkthrough": "왜 그냥 재귀가 느린가? fib(5) 호출 트리:\n"
                               "fib(5) -> fib(4) + fib(3)\n"
                               "fib(4) -> fib(3) + fib(2)  <-- fib(3)을 또 계산!\n"
                               "fib(3) -> fib(2) + fib(1)  <-- fib(2)를 3번이나 계산!\n"
                               "=> 한 번 구한 답을 memo[k]에 저장해 두면 각 k를 딱 1번만 계산 -> O(N)!",
            },
            {
                "title": "2. 동적 계획법(DP): Top-Down vs Bottom-Up",
                "analogy": "Top-Down은 '큰 목표에서 시작해 모르는 것만 수첩(`memo`)에 적어가며 풀기', Bottom-Up은 '1번부터 차례대로 표(`dp[]`)를 채워 올라가기'예요.",
                "body": "• **Top-Down (메모이제이션)**: 재귀 함수 위에 파이썬 `@lru_cache(maxsize=None)` 한 줄만 붙이면 끝! 가장 직관적이고 생각한 점화식이 그대로 코드가 됩니다.\n"
                        "• **Bottom-Up (타뷸레이션)**: `dp = [0] * (n + 1)` 배열을 작은 인덱스부터 `for`문으로 채웁니다. 재귀 깊이 제한이 없고, 직전 2~3칸만 필요하면 변수 2~3개로 **공간 O(1)** 최적화까지 가능!",
                "diagram": "Top-Down : f(5) -> f(4), f(3) ... (캐시에 있으면 O(1) 즉시 반환)\n"
                           "Bottom-Up: dp[0]=1 -> dp[1]=1 -> dp[2]=2 -> dp[3]=4 -> dp[4]=7",
                "walkthrough": "동전 [1, 5, 10]으로 6원 만드는 경우의 수 (Bottom-Up):\n"
                               "dp = [1, 0, 0, 0, 0, 0, 0]  (0원 만드는 법 1가지)\n"
                               "1원 사용: dp = [1, 1, 1, 1, 1, 1, 1]\n"
                               "5원 사용: dp[5]+=dp[0](->2), dp[6]+=dp[1](->2)\n"
                               "정답: dp[6] = 2가지 ({1×6}, {5+1})!",
            },
            {
                "title": "3. 백트래킹(Backtracking) — 선택 → 탐색 → 취소",
                "analogy": "갈림길에 돌멩이를 하나 놓고 들어가 봤다가(선택→탐색), 다 보고 나오면서 돌멩이를 다시 줍고(취소) 옆 길로 들어가는 거예요.",
                "body": "모든 부분집합·순열·올바른 괄호 조합·N-Queens 문제는 전부 **① 선택(`path.append`) → ② 재귀 탐색(`dfs`) → ③ 취소(`path.pop`)** 3줄 틀로 풀립니다!",
                "diagram": "subsets([1, 2]) 탐색 트리:\n"
                           "         []\n"
                           "       /    \\\n"
                           "     [1]    [2]\n"
                           "     /\n"
                           "  [1, 2]       결과: [[], [1], [1, 2], [2]]",
                "walkthrough": None,
            },
        ],
        "complexity": [
            {"op": "단순 피보나치 재귀", "avg": "O(2^N)", "worst": "O(2^N)", "note": "중복 호출 폭발"},
            {"op": "메모이제이션 / Bottom-Up DP", "avg": "O(상태 수 × 전이)", "worst": "O(상태 수 × 전이)", "note": "피보나치·계단은 O(N)"},
            {"op": "부분집합 / 순열 생성", "avg": "O(N · 2^N) / O(N · N!)", "worst": "-", "note": "결과 개수 자체가 하한"},
        ],
        "patterns": [
            {
                "title": "Top-Down 메모이제이션 → Bottom-Up 공간 O(1) 변환",
                "when": "계단 오르기·경로 수·최소 비용 등 DP 문제",
                "code": "from functools import lru_cache\n\n"
                        "@lru_cache(maxsize=None)\n"
                        "def climb_td(n: int) -> int:\n"
                        "    if n < 0: return 0\n"
                        "    if n == 0: return 1\n"
                        "    return climb_td(n - 1) + climb_td(n - 2) + climb_td(n - 3)\n\n"
                        "def climb_bu(n: int) -> int:\n"
                        "    if n <= 1: return 1\n"
                        "    a, b, c = 1, 1, 2\n"
                        "    for _ in range(3, n + 1):\n"
                        "        a, b, c = b, c, a + b + c\n"
                        "    return c",
                "note": "면접에서는 Top-Down으로 먼저 점화식을 검증한 뒤, Bottom-Up으로 다듬으면 실수가 가장 적습니다.",
            },
            {
                "title": "백트래킹 3줄 공식 (부분집합 & 올바른 괄호 생성)",
                "when": "가능한 모든 조합·순열·괄호 쌍을 만들어야 할 때",
                "code": "def subsets(nums):\n"
                        "    res, path = [], []\n"
                        "    def dfs(start):\n"
                        "        res.append(path[:])            # 반드시 복사본 path[:]!\n"
                        "        for i in range(start, len(nums)):\n"
                        "            path.append(nums[i])       # 1) 선택\n"
                        "            dfs(i + 1)                 # 2) 탐색\n"
                        "            path.pop()                 # 3) 취소\n"
                        "    dfs(0)\n"
                        "    return res\n\n"
                        "def gen_parens(n):\n"
                        "    res = []\n"
                        "    def dfs(s, open_n, close_n):\n"
                        "        if len(s) == 2 * n: res.append(s); return\n"
                        "        if open_n < n: dfs(s + '(', open_n + 1, close_n)\n"
                        "        if close_n < open_n: dfs(s + ')', open_n, close_n + 1)\n"
                        "    dfs('', 0, 0)\n"
                        "    return res",
                "note": "괄호 생성에서 닫는 괄호는 `close_n < open_n`일 때만 붙이면 잘못된 괄호(`)(`)를 아예 만들지 않습니다!",
            },
        ],
        "pitfalls": [
            "기저 조건을 빠뜨리거나 음수 경계를 처리 안 해 `RecursionError` 발생",
            "백트래킹에서 `res.append(path)`로 원본 리스트 참조를 넣어 나중에 전부 빈 리스트가 되는 실수(`path[:]` 필수!)",
            "동전 조합에서 바깥 루프를 금액으로, 안쪽 루프를 동전으로 돌면 순서가 다른 중복(`[1,5]`·`[5,1]`)이 2번 세짐 → **바깥 루프가 동전**이어야 조합!",
        ],
        "checklist": [
            "재귀의 3요소(상태 정의 · 기저 조건 · 점화식)를 먼저 적고 코드를 쓸 수 있다.",
            "Top-Down(`@lru_cache`)과 Bottom-Up(`dp[]`)의 차이와 장단점을 설명할 수 있다.",
            "백트래킹 3줄(선택→탐색→취소)과 `path[:]` 복사 이유를 설명할 수 있다.",
        ],
    },
}

THEORY: dict[int, dict[str, Any]] = {**CHAPTERS_BASICS, **CHAPTERS_PART1, **CHAPTERS_PART2}
STAGE_OF_CH = {ch: s for s in THEORY_STAGES for ch in s["chapters"]}


def _decorate_chapter(ch: int, raw: dict[str, Any]) -> dict[str, Any]:
    st = STAGE_OF_CH.get(ch, THEORY_STAGES[-1])
    return {
        **raw,
        "code_label": raw.get("code_label") or (f"{ch}장" if ch >= 1 else ("기초 1" if ch == -1 else "기초 2")),
        "stage": raw.get("stage") or st["key"],
        "stage_label": st["label"],
        "prereq_chs": list(raw.get("prereq_chs") or []),
    }


def theory_dir(jp: Any) -> Path:
    return jp.store.root / "ctci" / "theory"


def load_book_theory(jp: Any, ch: int) -> dict[str, Any] | None:
    """서버 <data>/ctci/theory/<ch>.json (tools/jobprep_ctci_extract.py 가 뽑은 책 앞부분 이론 원문). 없으면 None."""
    if not isinstance(ch, int) or not (0 <= ch <= 17):
        return None
    p = theory_dir(jp) / f"{ch}.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not (data.get("text") or "").strip():
        return None
    return data


def done_map(jp: Any) -> dict[str, float]:
    raw = jp.store.kv_get("theory_done", {})
    return raw if isinstance(raw, dict) else {}


def set_done(jp: Any, body: dict[str, Any]) -> dict[str, Any]:
    ch = body.get("ch")
    if isinstance(ch, bool) or not isinstance(ch, int) or ch not in THEORY:
        raise JpError(400, "bad_ch", "장 번호(-1~17)를 확인해 주세요")
    done = bool(body.get("done", True))
    dm = dict(done_map(jp))
    if done:
        dm[str(ch)] = jp.clock()
    else:
        dm.pop(str(ch), None)
    jp.store.kv_set("theory_done", dm)
    return {"ch": ch, "done": done, "progress": progress_summary(jp)}


def progress_summary(jp: Any) -> dict[str, Any]:
    dm = done_map(jp)
    total = len(THEORY)
    done = sum(1 for ch in THEORY if str(ch) in dm)
    return {"done": done, "total": total, "pct": round(done * 100 / total) if total else 0}


def list_view(jp: Any) -> dict[str, Any]:
    dm = done_map(jp)
    items = []
    for idx, ch in enumerate(THEORY_ORDER, 1):
        t = _decorate_chapter(ch, THEORY[ch])
        bk = load_book_theory(jp, ch)
        missing_pre = [p for p in t["prereq_chs"] if str(p) not in dm]
        items.append({
            "ch": ch,
            "step_no": idx,
            "code_label": t["code_label"],
            "stage": t["stage"],
            "stage_label": t["stage_label"],
            "title_ko": t["title_ko"],
            "title_en": t["title_en"],
            "est_min": t["est_min"],
            "level": t["level"],
            "prereq": t["prereq"],
            "prereq_chs": t["prereq_chs"],
            "prereq_ok": len(missing_pre) == 0,
            "summary": t["summary"],
            "done": str(ch) in dm,
            "done_at": dm.get(str(ch)),
            "has_book": bk is not None,
        })
    stages = [{"key": s["key"], "label": s["label"], "level": s["level"], "desc": s["desc"], "chapters": list(s["chapters"])} for s in THEORY_STAGES]
    return {"progress": progress_summary(jp), "stages": stages, "chapters": items}


def chapter_view(jp: Any, ch: int) -> dict[str, Any]:
    if ch not in THEORY:
        raise JpError(404, "no_ch", "없는 장이에요")
    from dealbot.dashboard.jobprep import ctci

    t = _decorate_chapter(ch, THEORY[ch])
    dm = done_map(jp)
    pos = THEORY_ORDER.index(ch)
    prev_ch = THEORY_ORDER[pos - 1] if pos > 0 else None
    next_ch = THEORY_ORDER[pos + 1] if pos < len(THEORY_ORDER) - 1 else None
    idx = ctci.load_index(jp)
    prog = ctci.progress_map(jp)
    ch_qs = sorted((r for r in idx if r["ch"] == ch), key=lambda r: ctci.qsort(r["qid"])) if ch >= 1 else []
    first_open = next((r["qid"] for r in ch_qs if (prog.get(r["qid"]) or {}).get("state") != "solved"), ch_qs[0]["qid"] if ch_qs else None)
    bk = load_book_theory(jp, ch)
    prereq_items = [
        {"ch": p, "label": _decorate_chapter(p, THEORY[p])["code_label"] + " " + THEORY[p]["title_ko"], "done": str(p) in dm}
        for p in t["prereq_chs"] if p in THEORY
    ]
    return {
        **t,
        "step_no": pos + 1,
        "total_chapters": len(THEORY_ORDER),
        "done": str(ch) in dm,
        "done_at": dm.get(str(ch)),
        "prev_ch": prev_ch,
        "next_ch": next_ch,
        "prereq_items": prereq_items,
        "first_qid": first_open,
        "n_questions": len(ch_qs),
        "solved_questions": sum(1 for r in ch_qs if (prog.get(r["qid"]) or {}).get("state") == "solved"),
        "book_ready": bk is not None,
        "book_excerpt": bk,
    }
