"""코딩 이론 교재 0~17장 (순수 CS·알고리즘 표준 한국어 교재 · AI 비용 0원) + 서버 책 앞부분 이론 원문 연동.

- 내장 한국어 교재(0장 Big-O ~ 17장 실전 고급)는 저작권 없는 표준 CS 지식만 담아 무료(0원)로 즉시 제공.
- 서버 <data>/ctci/theory/<ch>.json 이 있으면(tools/jobprep_ctci_extract.py 로 추출) 책 앞부분 원문도 로그인 아래 no-store API 로 함께 제공.
- 완료 기록은 kv 'theory_done' ({ch_str: timestamp}) 에 저장.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dealbot.dashboard.jobprep.ctci_theory_part2 import CHAPTERS_PART2
from dealbot.dashboard.jobprep.store import JpError

THEORY_ORDER = [0, 1, 2, 3, 4, 8, 10, 5, 16, 17, 6, 7, 9, 11, 12, 13, 14, 15]

CHAPTERS_PART1: dict[int, dict[str, Any]] = {
    0: {
        "ch": 0,
        "title_ko": "Big-O 시간·공간 복잡도",
        "title_en": "Big O Notation",
        "est_min": 20,
        "level": "필수 입문",
        "prereq": ["없음 (가장 먼저 읽는 0장)"],
        "summary": "모든 코딩 문제의 기준이 되는 '코드 속도(시간 복잡도)'와 '메모리 사용량(공간 복잡도)'을 계산하는 법을 배웁니다. 면접에서 코드를 짠 뒤 거의 100% 물어보는 필수 기초입니다.",
        "sections": [
            {
                "title": "1. Big-O란 무엇인가? — 입력 N이 커질 때 늘어나는 기울기",
                "body": "컴퓨터마다 사양이 다르므로 '0.3초 걸린다' 대신, 입력 크기 N이 커질 때 연산 횟수가 어떤 모양으로 커지는지(성장률)로 성능을 표현합니다.\n"
                        "• **상수항은 버린다**: `O(2N)` → `O(N)`, `O(100)` → `O(1)`.\n"
                        "• **가장 큰 항만 남긴다**: `O(N² + N)` → `O(N²)`.\n"
                        "• **서로 다른 입력은 문자를 따로 쓴다**: 배열 A(길이 a)와 배열 B(길이 b)를 각각 훑으면 `O(a + b)`, 중첩하면 `O(a × b)` (절대 `O(N)`이나 `O(N²)`로 뭉개지 마세요!).",
                "diagram": "빠름 ─────────────────────────────────────────────> 느림\n"
                           "O(1) < O(log N) < O(N) < O(N log N) < O(N²) < O(2^N) < O(N!)\n"
                           "(해시)  (이진탐색) (1중루프) (정렬)     (2중루프) (부분집합) (순열)",
            },
            {
                "title": "2. 암기해 두면 바로 보이는 5가지 패턴",
                "body": "① **단순 반복문 1개**: `O(N)` — 원소 하나씩 한 번 보기.\n"
                        "② **중첩 반복문**: 안쪽이 `i+1..N`처럼 절반 삼각형이어도 `N(N-1)/2` → `O(N²)`.\n"
                        "③ **매 단계 절반씩 줄어듦**: `N → N/2 → N/4 → ... → 1` → `O(log N)` (이진 탐색, 균형 이진 트리 높이).\n"
                        "④ **분할 후 매 층마다 N만큼 일함**: 병합 정렬처럼 높이 `log N` × 층마다 `N` → `O(N log N)`.\n"
                        "⑤ **분기 재귀 (`f(n-1) + f(n-2)`)**: 호출마다 2갈래로 퍼지고 깊이가 N이면 `O(분기수^깊이) = O(2^N)`.",
                "diagram": "재귀 트리 (f(n) = f(n-1) + f(n-2)):\n"
                           "            f(4)           <- 1개\n"
                           "          /      \\\n"
                           "       f(3)      f(2)      <- 2개\n"
                           "       /  \\      /  \\\n"
                           "     f(2) f(1) f(1) f(0)   <- 4개  => 총 O(2^N) 노드",
            },
            {
                "title": "3. 공간 복잡도와 재귀 호출 스택",
                "body": "공간 복잡도는 내가 새로 만든 배열·해시 크기뿐 아니라 **재귀 호출 스택(Call Stack) 깊이**도 포함합니다!\n"
                        "• `def f(n): return 0 if n <= 0 else n + f(n - 1)` → 배열은 안 만들었지만 스택이 N층 쌓이므로 **공간 `O(N)`**.\n"
                        "• 반대로 `for`문으로 N번 반복하며 단일 함수를 호출하면 스택은 최대 1층이라 **공간 `O(1)`**.\n"
                        "• 문자열 S를 길이별로 비교/정렬하는 문제에서 문자열 길이 `s`와 개수 `a`를 혼동하지 마세요: `O(a · s log s + s · a log a)`처럼 문자 길이를 곱해야 정확합니다.",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "N ≤ 10~12", "avg": "O(N!) 가능", "worst": "완전 탐색·순열", "note": "10! ≈ 360만"},
            {"op": "N ≤ 20~25", "avg": "O(2^N) 가능", "worst": "부분집합·백트래킹", "note": "2^20 ≈ 100만"},
            {"op": "N ≤ 2,000~5,000", "avg": "O(N²) 가능", "worst": "이중 루프·2D DP", "note": "5000² = 2,500만"},
            {"op": "N ≤ 100,000+", "avg": "O(N log N) 또는 O(N)", "worst": "정렬·해시·투포인터", "note": "코딩테스트 1초 ≈ 약 10^7~10^8 연산"},
        ],
        "patterns": [
            {
                "title": "분할 상환 시간(Amortized O(1)) 이해하기",
                "when": "파이썬 `list.append()`가 가끔 배열을 2배로 복사하는데도 왜 O(1)인지 설명할 때",
                "code": "# 동적 배열이 꽉 찰 때마다 크기를 2배로 늘리면:\n"
                        "# 크기 1 -> 2 -> 4 -> 8 -> ... -> N 복사 총합 = 1 + 2 + 4 + ... + N/2 < N\n"
                        "# N번 삽입하는 동안 총 복사 횟수가 N 미만이므로 1회 평균 = O(1)!\n"
                        "arr = []\n"
                        "for x in range(100_000):\n"
                        "    arr.append(x)      # 분할 상환 O(1) (총 O(N))",
                "note": "반대로 파이썬 문자열 `s += ch`를 루프에서 반복하면 매번 새 문자열을 복사해 O(N²)가 될 수 있으니 `''.join(parts)`를 씁니다.",
            },
        ],
        "pitfalls": [
            "두 입력 `A`, `B`의 길이가 다른데 둘 다 `N`으로 퉁쳐서 `O(N²)`라고 말하는 실수",
            "재귀 호출 스택 메모리(`O(깊이)`)를 공간 복잡도에서 빼먹는 실수",
            "문자열 비교(`a == b`)나 슬라이싱(`arr[i:j]`)이 O(1)이 아니라 문자열/조각 길이 `O(L)`임을 놓치는 실수",
            "`O(N + M)`을 보고 멋대로 `O(N)`으로 줄이는 실수 (M이 N보다 훨씬 클 수 있음)",
        ],
        "checklist": [
            "상수항과 낮은 차수 항을 제거하고, 서로 다른 입력 크기는 따로 표기할 수 있다.",
            "재귀 함수의 시간 복잡도(`O(분기^깊이)`)와 호출 스택 공간 복잡도(`O(깊이)`)를 구할 수 있다.",
            "입력 크기 N을 보고 허용되는 목표 시간 복잡도(O(N), O(N log N), O(N²))를 바로 떠올릴 수 있다.",
        ],
    },
    1: {
        "ch": 1,
        "title_ko": "배열과 문자열",
        "title_en": "Arrays and Strings",
        "est_min": 20,
        "level": "★☆☆ 입문",
        "prereq": ["0장 Big-O"],
        "summary": "코딩 면접 출제 빈도 1위 장입니다. 해시 테이블(`dict`/`set`), 투 포인터, 슬라이딩 윈도우, 문자 빈도 배열 4가지 도구만 손에 익히면 1장 대부분을 깔끔하게 풀 수 있습니다.",
        "sections": [
            {
                "title": "1. 해시 테이블(Hash Table) — 검색을 O(N)에서 O(1)로",
                "body": "키(Key)를 해시 함수로 배열 인덱스로 바꿔 평균 **O(1)**에 조회·삽입·삭제하는 마법의 자료구조입니다. 파이썬의 `dict`와 `set`, `collections.Counter`가 바로 해시 테이블입니다.\n"
                        "• 해시 충돌(Collision): 서로 다른 키가 같은 칸에 들어가면 연결 리스트(Chaining)나 빈 칸 탐색(Open Addressing)으로 해결합니다. 최악은 O(N)이지만 좋은 해시 함수로 평균 O(1)을 유지합니다.\n"
                        "• 공간과 시간의 교환(Space-Time Tradeoff): '이 값이 앞에서 나왔나?'를 매번 배열 전체로 찾으면 O(N²)지만, `set`에 기록해 두면 공간 O(N)을 쓰고 시간을 **O(N)**으로 줄입니다!",
                "diagram": "key('apple') -> hash() % 8 -> bucket[3] -> ('apple', 5)\n"
                           "조회: O(1) 평균 | 중복 확인: x in seen (O(1))",
            },
            {
                "title": "2. 문자열 불변성 & 문자 빈도수 세기",
                "body": "파이썬의 `str`은 **불변(Immutable)**입니다. 글자를 하나 바꿀 수 없고, 루프 안에서 `s = s + c`를 N번 하면 길이가 1+2+...+N으로 늘어나 O(N²)가 됩니다.\n"
                        "• 해결책: 리스트 `parts = []`에 `append`로 모은 뒤 마지막에 `''.join(parts)` → **O(N)** (자바의 `StringBuilder`와 같은 원리!).\n"
                        "• 아나그램·회문·중복 문자 문제에서는 **문자 종류가 ASCII(128개)인지 유니코드인지** 꼭 확인하세요. ASCII라면 길이 128 배열이나 `Counter`로 O(N) 시간·O(1) 공간에 끝납니다.",
                "diagram": None,
            },
            {
                "title": "3. 투 포인터(Two Pointers) & 제자리(In-Place) 행렬 조작",
                "body": "• **투 포인터**: 양 끝(`l=0, r=n-1`)에서 좁혀 오거나(회문·두 수의 합), 읽기/쓰기 두 포인터(`read`, `write`)로 공백 치환·압축을 제자리에서 처리합니다.\n"
                        "• **2차원 행렬 회전/0 채우기**: 90도 회전은 `(r, c) → (c, n-1-r)` 또는 **전치(Transpose) 후 각 행 뒤집기**로 O(1) 추가 공간에 깔끔하게 풀립니다!",
                "diagram": "90도 시계 회전 = 전치(대각선 뒤집기) + 각 행 좌우 반전\n"
                           "1 2 3      1 4 7      7 4 1\n"
                           "4 5 6  ->  2 5 8  ->  8 5 2\n"
                           "7 8 9      3 6 9      9 6 3",
            },
        ],
        "complexity": [
            {"op": "배열 인덱스 접근 `arr[i]`", "avg": "O(1)", "worst": "O(1)", "note": "연속 메모리 주소 계산"},
            {"op": "배열 끝 추가 `append` / 중간 삽입", "avg": "O(1) / O(N)", "worst": "O(N)", "note": "중간 삽입·삭제는 뒤 원소 전부 이동"},
            {"op": "해시(`dict`/`set`) 조회·삽입·삭제", "avg": "O(1)", "worst": "O(N)", "note": "중복/빈도 문제 1순위 도구"},
            {"op": "문자열 `''.join(list)`", "avg": "O(N)", "worst": "O(N)", "note": "루프 `+=` 대신 반드시 사용"},
        ],
        "patterns": [
            {
                "title": "문자 빈도 비교 & 투 포인터 (아나그램·1회 편집 판별)",
                "when": "두 문자열이 같은 구성인지, 한 글자만 다른지 O(N)에 확인할 때",
                "code": "from collections import Counter\n\n"
                        "def is_permutation(a: str, b: str) -> bool:\n"
                        "    if len(a) != len(b):\n"
                        "        return False\n"
                        "    return Counter(a) == Counter(b)   # O(N) 시간, 문자종류 O(K) 공간",
                "note": "길이가 다르면 바로 `False`로 가지치기(Early Return)하는 습관이 좋습니다.",
            },
            {
                "title": "슬라이딩 윈도우 & 문자열 압축 빌더",
                "when": "연속 문자 압축이나 부분 문자열 조건을 O(N)으로 처리할 때",
                "code": "def compress(s: str) -> str:\n"
                        "    if not s:\n"
                        "        return s\n"
                        "    out, cnt = [], 1\n"
                        "    for i in range(1, len(s) + 1):\n"
                        "        if i < len(s) and s[i] == s[i - 1]:\n"
                        "            cnt += 1\n"
                        "        else:\n"
                        "            out.append(f'{s[i - 1]}{cnt}')\n"
                        "            cnt = 1\n"
                        "    res = ''.join(out)\n"
                        "    return res if len(res) < len(s) else s",
                "note": "루프 끝 경계(`i == len(s)`)를 한 번에 처리하면 마지막 문자 그룹을 빼먹는 버그가 사라집니다.",
            },
        ],
        "pitfalls": [
            "ASCII(128) vs 확장 ASCII(256) vs 유니코드, 대소문자 구분·공백 무시 여부를 확인하지 않는 실수",
            "문자열을 루프 안에서 `+=`로 이어 붙여 O(N²)가 되는 실수",
            "2차원 행렬을 수정할 때 원본 값을 덮어써서 다음 행/열 판단이 오염되는 실수(먼저 표시할 행·열을 기록한 뒤 일괄 수정!)",
            "빈 문자열 `''`이나 길이 1 문자열 경계값 누락",
        ],
        "checklist": [
            "배열과 해시 테이블의 조회·삽입 시간 복잡도를 바로 말할 수 있다.",
            "문자열 루프 연결에 `''.join()`을 써야 하는 이유를 설명할 수 있다.",
            "행렬 90도 회전(전치+반전)과 투 포인터 패턴을 머릿속으로 그릴 수 있다.",
        ],
    },
    2: {
        "ch": 2,
        "title_ko": "연결 리스트",
        "title_en": "Linked Lists",
        "est_min": 18,
        "level": "★☆☆ 입문",
        "prereq": ["0장 Big-O", "1장 배열·문자열"],
        "summary": "노드들이 포인터(`next`)로 이어진 자료구조입니다. 배열과 달리 중간 삽입·삭제가 O(1)이지만 인덱스 접근은 O(N)입니다. 더미 노드와 런너(Fast/Slow) 기법이 핵심 무기입니다.",
        "sections": [
            {
                "title": "1. 연결 리스트의 구조와 더미(Dummy) 노드 마법",
                "body": "단일 연결 리스트의 노드는 `val`(값)과 `next`(다음 노드 참조)만 갖습니다.\n"
                        "• 연결 리스트 문제에서 가장 흔한 실수는 **머리 노드(`head`)가 바뀌거나 삭제될 때 `None` 예외가 터지는 것**입니다.\n"
                        "• 해결책: 맨 앞에 가짜 노드 **`dummy = Node(0, head)`**를 하나 세우고 작업한 뒤 마지막에 `return dummy.next`! 머리 노드를 특별 취급하는 `if`문이 싹 사라집니다.",
                "diagram": "[dummy] -> [1] -> [2] -> [3] -> None\n"
                           "  ^head 삭제·삽입·분할할 때도 똑같은 코드로 안전하게 처리!",
            },
            {
                "title": "2. 런너(Runner · Fast/Slow 포인터) 기법",
                "body": "포인터 2개를 서로 다른 속도나 간격으로 동시에 움직이는 핵심 테크닉입니다.\n"
                        "• **중간 노드 찾기**: `slow`는 1칸, `fast`는 2칸 이동 → `fast`가 끝에 닿으면 `slow`가 정확히 가운데!\n"
                        "• **뒤에서 K번째 노드 찾기**: `fast`를 먼저 K칸 앞세운 뒤, 둘 다 1칸씩 이동 → `fast`가 `None`일 때 `slow`가 뒤에서 K번째!\n"
                        "• **사이클(루프) 탐지 (플로이드의 토끼와 거북이)**: 루프가 있으면 2칸씩 뛰는 `fast`와 1칸씩 걷는 `slow`가 반드시 안에서 만납니다. 만난 뒤 한 포인터를 `head`로 보내고 둘 다 1칸씩 걸으면 **루프 시작점**에서 정확히 다시 만납니다!",
                "diagram": "뒤에서 K=2번째 찾기:\n"
                           "[1] -> [2] -> [3] -> [4] -> [5] -> None\n"
                           "               ^slow          ^fast (2칸 앞섬)",
            },
            {
                "title": "3. 제자리 역순 뒤집기(Reverse) & 재귀 활용",
                "body": "연결 리스트를 O(1) 공간으로 뒤집으려면 `prev`, `cur`, `nxt` 세 포인터만 순서대로 옮기면 됩니다.\n"
                        "회문(Palindrome) 판별도 ① 런너로 중간 찾기 → ② 뒷부분 뒤집기 → ③ 앞·뒤 비교의 3단계로 O(N) 시간·O(1) 공간에 끝납니다!",
                "diagram": "뒤집기 한 스텝:\n"
                           "prev <- cur   nxt\n"
                           "nxt = cur.next; cur.next = prev; prev = cur; cur = nxt",
            },
        ],
        "complexity": [
            {"op": "K번째 원소 접근", "avg": "O(N)", "worst": "O(N)", "note": "head부터 차례대로 이동 필수"},
            {"op": "맨 앞 삽입/삭제", "avg": "O(1)", "worst": "O(1)", "note": "head 포인터만 교체"},
            {"op": "위치(이전 노드)를 알 때 삽입/삭제", "avg": "O(1)", "worst": "O(1)", "note": "배열(O(N)) 대비 최대 장점"},
            {"op": "값 탐색", "avg": "O(N)", "worst": "O(N)", "note": "정렬돼 있어도 이진 탐색 불가"},
        ],
        "patterns": [
            {
                "title": "더미 노드 + 제자리 역순 뒤집기 템플릿",
                "when": "노드 삭제·분할(Partition) 및 리스트 반전 문제",
                "code": "def reverse_list(head):\n"
                        "    prev, cur = None, head\n"
                        "    while cur:\n"
                        "        nxt = cur.next\n"
                        "        cur.next = prev\n"
                        "        prev, cur = cur, nxt\n"
                        "    return prev",
                "note": "반드시 `nxt = cur.next`로 다음 링크를 먼저 저장해 두고 `cur.next = prev`로 방향을 꺾으세요.",
            },
            {
                "title": "런너 기법 (중간 찾기 & 사이클 시작점 탐지)",
                "when": "회문 판별, 리스트 절반 분할, 루프 시작 노드 찾기",
                "code": "def detect_cycle_start(head):\n"
                        "    slow = fast = head\n"
                        "    while fast and fast.next:\n"
                        "        slow = slow.next\n"
                        "        fast = fast.next.next\n"
                        "        if slow is fast:\n"
                        "            slow = head\n"
                        "            while slow is not fast:\n"
                        "                slow = slow.next\n"
                        "                fast = fast.next\n"
                        "            return slow\n"
                        "    return None",
                "note": "`while fast and fast.next:` 순서로 검사해야 `fast`가 `None`일 때 `AttributeError`가 나지 않습니다.",
            },
        ],
        "pitfalls": [
            "포인터 순서를 잘못 바꿔 남은 리스트 전체 링크를 잃어버리는 실수",
            "`None` 노드(빈 리스트) 또는 노드 1개짜리 리스트에서 `node.next` 접근 오류",
            "분할(Partition)이나 병합 후 마지막 노드의 `.next = None`을 끊어주지 않아 무한 사이클이 생기는 버그",
            "단일 연결 리스트인지 이중 연결 리스트인지 문제 조건을 확인하지 않는 실수",
        ],
        "checklist": [
            "더미(Dummy) 노드를 언제, 왜 쓰는지 설명할 수 있다.",
            "런너(Fast/Slow) 기법으로 중간 노드·뒤에서 K번째·사이클을 찾을 수 있다.",
            "`prev/cur/nxt` 3포인터로 연결 리스트 뒤집기를 안 보고 작성할 수 있다.",
        ],
    },
    3: {
        "ch": 3,
        "title_ko": "스택과 큐",
        "title_en": "Stacks and Queues",
        "est_min": 15,
        "level": "★☆☆ 입문",
        "prereq": ["0장 Big-O", "1장 배열", "2장 연결 리스트"],
        "summary": "입출구 순서가 엄격한 두 자료구조: 접시 쌓기(스택 · LIFO)와 줄 서기(큐 · FIFO)입니다. 괄호 짝짓기, 최솟값 추적, BFS, 재귀를 반복문으로 바꿀 때 필수입니다.",
        "sections": [
            {
                "title": "1. 스택(LIFO) vs 큐(FIFO) 핵심 비교",
                "body": "• **스택(Stack, Last-In First-Out)**: 마지막에 넣은 것이 가장 먼저 나옵니다. 파이썬에서는 일반 `list`의 `append()` / `pop()`이 O(1) 스택입니다.\n"
                        "  - 단골 활용: 괄호 검증, 되돌리기(Undo), 재귀 호출을 반복문으로 변환, 보조 스택으로 O(1) 최솟값 추적(`MinStack`).\n"
                        "• **큐(Queue, First-In First-Out)**: 먼저 들어온 것이 먼저 나옵니다. **절대 파이썬 `list.pop(0)`을 쓰지 마세요(O(N))!** 반드시 `collections.deque`의 `append()` / `popleft()` (O(1))를 씁니다.\n"
                        "  - 단골 활용: 너비 우선 탐색(BFS), 작업 대기열, 캐시 구현.",
                "diagram": "Stack (LIFO):              Queue (FIFO):\n"
                           "  push/pop -> [ 3 ]         dequeue <- [ 1 | 2 | 3 ] <- enqueue\n"
                           "              [ 2 ]                    front         rear\n"
                           "              [ 1 ]",
            },
            {
                "title": "2. 면접 단골 트릭 3가지",
                "body": "① **보조 스택으로 상태 기억(`MinStack`)**: 각 원소와 함께 '지금까지의 최솟값'을 `(val, cur_min)` 튜플이나 별도 `min_stack`에 저장하면 `min()`도 O(1)!\n"
                        "② **스택 2개로 큐 만들기**: `in_stack`에 넣고, 뺄 때는 `out_stack`이 비었을 때만 `in_stack` 전체를 뒤집어 옮깁니다 → 각 원소가 최대 2번 이동하므로 **분할 상환 O(1)**!\n"
                        "③ **단조 스택(Monotonic Stack)**: 스택 안이 항상 오름차순/내림차순이 되게 유지하면 '오른쪽에서 처음 나오는 더 큰 수', '히스토그램 최대 넓이'를 O(N)에 해결합니다.",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "스택 `append` / `pop` / `[-1]`", "avg": "O(1)", "worst": "O(1)", "note": "파이썬 `list` 사용"},
            {"op": "큐 `deque.append` / `popleft`", "avg": "O(1)", "worst": "O(1)", "note": "`list.pop(0)`은 O(N)이라 금지!"},
            {"op": "스택/큐 내부 임의 검색", "avg": "O(N)", "worst": "O(N)", "note": "양 끝 외 접근은 비효율적"},
        ],
        "patterns": [
            {
                "title": "O(1) MinStack & 두 스택으로 만든 큐",
                "when": "최솟값을 O(1)에 조회하는 스택 또는 스택 2개로 FIFO 큐를 구현할 때",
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
                "note": "두 스택 큐에서 매 `enqueue`마다 뒤집지 않고, **`out_st`가 비었을 때만** 한꺼번에 옮겨야 분할 상환 O(1)이 됩니다.",
            },
        ],
        "pitfalls": [
            "빈 스택/큐에서 `pop()`이나 `[-1]`을 호출해 `IndexError`가 나는 실수(항상 `if not stack:` 체크!)",
            "파이썬에서 큐를 일반 `list`로 만들고 `pop(0)`을 써서 O(N²) 시간 초과 나는 실수",
            "`MinStack`에서 같은 최솟값이 2번 들어왔는데 하나 pop할 때 최솟값 기록을 같이 지워버리는 버그(`<=` 조건 주의!)",
        ],
        "checklist": [
            "파이썬에서 큐 구현 시 왜 `list.pop(0)` 대신 `collections.deque.popleft()`를 써야 하는지 안다.",
            "두 스택으로 만든 큐가 왜 분할 상환 O(1)인지 설명할 수 있다.",
            "`MinStack`과 스택 1개 정렬(임시 변수 + 보조 스택)의 동작 원리를 설명할 수 있다.",
        ],
    },
    4: {
        "ch": 4,
        "title_ko": "트리와 그래프",
        "title_en": "Trees and Graphs",
        "est_min": 25,
        "level": "★★☆ 핵심",
        "prereq": ["0장 Big-O", "3장 스택·큐"],
        "summary": "코딩 면접의 꽃이자 최다 빈출 핵심 장입니다. 이진 트리 순회 3종, BST 성질, DFS와 BFS의 차이, 위상 정렬까지 확실히 잡으면 4장 12문제가 훤히 보입니다.",
        "sections": [
            {
                "title": "1. 트리(Tree) 핵심 용어와 이진 탐색 트리(BST)",
                "body": "트리는 사이클이 없는 연결 그래프입니다. 면접 전 꼭 확인해야 할 3가지:\n"
                        "• **이진 트리 vs 이진 탐색 트리(BST)**: BST는 모든 노드에서 `왼쪽 서브트리 전체 ≤ 현재 노드 < 오른쪽 서브트리 전체`가 성립합니다(바로 옆 자식만 비교하면 틀림!).\n"
                        "• **균형 트리(Balanced)**: 좌우 서브트리 높이 차가 1 이하이면 높이가 `O(log N)`이지만, 한쪽으로 쏠리면(Skewed) 연결 리스트처럼 `O(N)`이 됩니다.\n"
                        "• **트리 순회 3종**:\n"
                        "  - 중위(In-order: 왼→나→오): **BST를 중위 순회하면 오름차순 정렬!**\n"
                        "  - 전위(Pre-order: 나→왼→오): 트리 복사·직렬화에 유용.\n"
                        "  - 후위(Post-order: 왼→오→나): 자식 결과를 모아 부모를 계산할 때(높이·균형·LCA·삭제).",
                "diagram": "이진 탐색 트리 (BST):\n"
                           "        8\n"
                           "      /   \\\n"
                           "     4     12\n"
                           "    / \\   /  \\\n"
                           "   2   6 10  14\n"
                           "중위 순회: 2 -> 4 -> 6 -> 8 -> 10 -> 12 -> 14 (정렬됨!)",
            },
            {
                "title": "2. 그래프 탐색: DFS(깊이 우선) vs BFS(너비 우선)",
                "body": "그래프는 보통 **인접 리스트(`dict[node, list]`)**로 표현합니다. **트리는 사이클이 없지만 그래프는 사이클이 있으므로 반드시 `visited` 집합이 필수입니다!**\n"
                        "• **DFS (재귀/스택)**: 한 길을 끝까지 파고듦. 경로 존재 여부, 사이클 탐지, 모든 노드 방문, 위상 정렬에 깔끔합니다.\n"
                        "• **BFS (큐 `deque`)**: 출발점에서 1칸, 2칸, 3칸 거리 순으로 물결처럼 퍼짐. **가중치 없는 그래프의 최단 경로**는 무조건 BFS!",
                "diagram": "DFS: 깊게 끝까지 (재귀/스택)  ->  A -> B -> D -> E\n"
                           "BFS: 한 층씩 넓게 (deque 큐)  ->  거리0(A) -> 거리1(B,C) -> 거리2(D,E)",
            },
            {
                "title": "3. 위상 정렬(Topological Sort) & 힙(Heap)",
                "body": "• **위상 정렬 (작업 순서 정하기)**: 선이수 과목·빌드 순서처럼 방향 그래프(DAG)에서 앞선 노드를 먼저 배치합니다. 진입 차수(`indegree`)가 0인 노드부터 큐에 넣어 꺼내는 **칸(Kahn) 알고리즘**이 가장 직관적이고 사이클 탐지(`len(order) < N`)도 동시에 됩니다!\n"
                        "• **최소 힙(`heapq`)**: 최솟값 조회 O(1), 삽입/추출 O(log N). 최대 힙이 필요하면 파이썬에서는 값에 `-`를 붙여 넣습니다.",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "그래프 DFS / BFS", "avg": "O(V + E)", "worst": "O(V + E)", "note": "V=정점 수, E=간선 수"},
            {"op": "균형 BST 탐색/삽입", "avg": "O(log N)", "worst": "O(N) (편향 시)", "note": "균형 보장 시 O(log N)"},
            {"op": "위상 정렬 (Kahn BFS)", "avg": "O(V + E)", "worst": "O(V + E)", "note": "사이클 있으면 결과 길이 < V"},
            {"op": "힙 `heappush` / `heappop`", "avg": "O(log N)", "worst": "O(log N)", "note": "최솟값 확인 `h[0]`은 O(1)"},
        ],
        "patterns": [
            {
                "title": "BFS 최단 거리 & BST 유효성 검증 (범위 전달)",
                "when": "두 노드 간 최단 경로 또는 트리가 진짜 BST인지 검증할 때",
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
                        "    if not node:\n"
                        "        return True\n"
                        "    if not (lo < node.val <= hi):\n"
                        "        return False\n"
                        "    return is_bst(node.left, lo, node.val) and is_bst(node.right, node.val, hi)",
                "note": "BFS에서 꺼낼 때가 아니라 **큐에 넣을 때 `seen.add()`** 해야 같은 노드가 중복 삽입되어 시간 초과 나는 걸 막습니다.",
            },
            {
                "title": "위상 정렬 (Kahn 알고리즘 — 빌드/선이수 순서)",
                "when": "의존성 순서 정하기(Build Order) 및 방향 그래프 사이클 탐지",
                "code": "from collections import deque\n\n"
                        "def topo_sort(nodes, deps):  # (a, b): a 먼저 하고 b\n"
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
                        "    return order if len(order) == len(nodes) else []  # 빈 리스트 = 사이클 존재",
                "note": "결과 길이가 전체 노드 수보다 작으면 순환 의존성(사이클)이 있다는 뜻입니다.",
            },
        ],
        "pitfalls": [
            "BST 검증 시 바로 아래 자식(`left.val < node.val < right.val`)만 보고 조상 제약을 놓치는 대표적인 실수",
            "그래프 탐색에서 `visited` 체크를 빠뜨리거나, BFS에서 꺼낼 때 체크해 중복 폭발이 일어나는 실수",
            "연결되지 않은 컴포넌트(섬이 여러 개)나 방향/무방향 여부를 확인하지 않는 실수",
            "이진 트리 높이를 매 노드마다 다시 계산해 O(N²)가 되는 실수 → 후위 순회로 한 번에 높이와 균형 여부를 함께 반환(O(N))!",
        ],
        "checklist": [
            "전위·중위·후위 순회의 순서와 BST에서 중위 순회가 갖는 의미를 말할 수 있다.",
            "가중치 없는 최단 경로에 왜 DFS가 아니라 BFS를 써야 하는지 설명할 수 있다.",
            "진입 차수(indegree) 기반 위상 정렬과 범위 전달 BST 검증을 작성할 수 있다.",
        ],
    },
    5: {
        "ch": 5,
        "title_ko": "비트 연산",
        "title_en": "Bit Manipulation",
        "est_min": 18,
        "level": "★★☆ 핵심",
        "prereq": ["0장 Big-O"],
        "summary": "정수를 0과 1의 비트 열로 직접 다루는 장입니다. Get/Set/Clear 3가지 기본 연산과 `n & (n - 1)`, XOR 성질만 익혀두면 겁먹을 필요 없이 명쾌하게 풀립니다.",
        "sections": [
            {
                "title": "1. 비트 연산자 6종과 2의 보수",
                "body": "• `&` (AND): 둘 다 1일 때만 1 (특정 비트 추출·끄기).\n"
                        "• `|` (OR): 하나라도 1이면 1 (특정 비트 켜기).\n"
                        "• `^` (XOR): 서로 다르면 1, 같으면 0. **`x ^ x = 0`, `x ^ 0 = x`** (쌍 중 홀로 남은 수 찾기 치트키!).\n"
                        "• `~` (NOT): 모든 비트 반전 (파이썬 정수는 무한 비트라 `~x == -(x + 1)`).\n"
                        "• `<< k` / `>> k`: 왼쪽 시프트(× 2^k) / 오른쪽 시프트(÷ 2^k).\n"
                        "• **2의 보수(음수 표현)**: `-x = (~x) + 1`. 32비트에서 맨 앞 비트(부호 비트)가 1이면 음수입니다.",
                "diagram": "비트 자리 (0번이 맨 오른쪽 LSB):\n"
                           "값 13 = 0 0 0 0 1 1 0 1\n"
                           "자리    7 6 5 4 3 2 1 0\n"
                           "마스크 (1 << 2) = 0 0 0 0 0 1 0 0",
            },
            {
                "title": "2. 반드시 외울 핵심 트릭 4가지",
                "body": "① **i번째 비트 확인(Get)**: `(n & (1 << i)) != 0`\n"
                        "② **i번째 비트 1로 켜기(Set)**: `n | (1 << i)`\n"
                        "③ **i번째 비트 0으로 끄기(Clear)**: `n & ~(1 << i)`\n"
                        "④ **가장 오른쪽 1비트 끄기**: **`n & (n - 1)`**\n"
                        "   - `n > 0 and (n & (n - 1)) == 0` ⇒ **n이 2의 거듭제곱인지 O(1) 판별!**\n"
                        "   - 루프로 `n &= n - 1`을 반복한 횟수 ⇒ **1의 개수(Popcount)**!",
                "diagram": "n       = 1 0 1 0 0\n"
                           "n - 1   = 1 0 0 1 1\n"
                           "n&(n-1) = 1 0 0 0 0  <- 맨 오른쪽 1이 깔끔하게 사라짐!",
            },
        ],
        "complexity": [
            {"op": "비트 연산자 (`&`, `|`, `^`, `<<`, `>>`)", "avg": "O(1)", "worst": "O(1)", "note": "CPU 단일 명령어 수준"},
            {"op": "1비트 개수 세기 (`n &= n - 1`)", "avg": "O(k)", "worst": "O(b)", "note": "k=1의 개수, b=전체 비트 수(32/64)"},
        ],
        "patterns": [
            {
                "title": "비트 Get / Set / Clear / 구간 비우기 & 두 수의 다른 비트 수",
                "when": "비트 삽입·교체·플립(Flip) 문제 기본 도구",
                "code": "def get_bit(n, i):   return (n & (1 << i)) != 0\n"
                        "def set_bit(n, i):   return n | (1 << i)\n"
                        "def clear_bit(n, i): return n & ~(1 << i)\n\n"
                        "def bit_diff_count(a, b):   # a를 b로 바꾸려면 뒤집어야 할 비트 수\n"
                        "    c, cnt = a ^ b, 0\n"
                        "    while c:\n"
                        "        c &= c - 1          # 1비트를 하나씩 지움\n"
                        "        cnt += 1\n"
                        "    return cnt",
                "note": "파이썬에서 32비트 부호 없는 마스크가 필요할 때는 결과에 `& 0xFFFFFFFF`를 씌워 비트 폭을 고정하세요.",
            },
        ],
        "pitfalls": [
            "파이썬은 임의 정밀도 정수라 음수에 `>>`를 계속하면 `-1`에서 영원히 끝나지 않는 무한 루프(`& 0xFFFFFFFF` 마스크 필수!)",
            "연산자 우선순위 실수: `==`가 `&`보다 우선순위가 높으므로 반드시 `(n & mask) == 0`처럼 괄호를 씌워야 함!",
            "산술 시프트(`>>`, 부호 비트 유지)와 논리 시프트(`>>>`, 무조건 0 채움)의 차이를 혼동하는 실수",
        ],
        "checklist": [
            "Get / Set / Clear 비트 연산 3줄을 안 보고 적을 수 있다.",
            "`n & (n - 1) == 0`이 왜 2의 거듭제곱을 뜻하는지 설명할 수 있다.",
            "파이썬에서 비트 연산 시 괄호 우선순위와 32비트 마스크 주의점을 알고 있다.",
        ],
    },
    6: {
        "ch": 6,
        "title_ko": "수학·논리 퍼즐",
        "title_en": "Math and Logic Puzzles",
        "est_min": 15,
        "level": "개념·설명",
        "prereq": ["없음 (첫날 바로 학습 가능)"],
        "summary": "정수론(소수·최대공약수), 확률·기댓값, 그리고 논리 퍼즐(저울·물통·불변량)의 정석 사고법을 정리합니다. 수·토 보너스 문제들의 기초 체력이 됩니다.",
        "sections": [
            {
                "title": "1. 소수(Prime)와 에라토스테네스의 체 · 최대공약수(GCD)",
                "body": "• **소수 판별 O(√N)**: 어떤 수 `n`이 합성수라면 반드시 `√n` 이하의 약수를 하나 이상 가집니다. 따라서 `2`부터 `int(n**0.5)`까지만 나눠보면 됩니다.\n"
                        "• **에라토스테네스의 체 O(N log log N)**: `1..N` 사이의 모든 소수를 찾을 때, 2의 배수 지우고, 3의 배수 지우고... 소수 `p`의 배수는 `p²`부터 지웁니다.\n"
                        "• **유클리드 호제법**: `gcd(a, b) = gcd(b, a % b)` (`O(log min(a, b))`). 최소공배수 `lcm(a, b) = a * b // gcd(a, b)`.",
                "diagram": None,
            },
            {
                "title": "2. 확률 기본 공식 & 논리 퍼즐 3가지 접근법",
                "body": "• 확률 기본: `P(A ∪ B) = P(A) + P(B) - P(A ∩ B)`, 독립이면 `P(A ∩ B) = P(A)P(B)`, 여사건 `P(적어도 1번) = 1 - P(한 번도 안 일어남)`.\n"
                        "• **논리 퍼즐이 막힐 때 3원칙**:\n"
                        "  ① **작은 N(N=1, 2, 3)부터 손으로 풀기** → 규칙과 귀납 구조가 보입니다.\n"
                        "  ② **정보량·구분하기**: '저울 한 번으로 20개 중 하나를 찾으려면?' → 통마다 **서로 다른 가중치(1개, 2개, ..., 20개)**를 부여해 합계의 초과량으로 번호를 바로 역산!\n"
                        "  ③ **불변량(Invariant)과 대칭성**: 체스판 색칠(흑백 개수 차이), 약수 개수의 홀짝(완전제곱수만 약수가 홀수 개!)을 확인하세요.",
                "diagram": "완전제곱수의 마법 (100개 사물함 문제):\n"
                           "일반 수 12의 약수: (1,12), (2,6), (3,4) -> 짝수 개 (닫힘)\n"
                           "제곱수 16의 약수: (1,16), (2,8), (4)    -> 홀수 개 (열림!)",
            },
        ],
        "complexity": [
            {"op": "단일 수 소수 판별", "avg": "O(√N)", "worst": "O(√N)", "note": "√N까지만 나눗셈 확인"},
            {"op": "에라토스테네스의 체 (1..N)", "avg": "O(N log log N)", "worst": "O(N log log N)", "note": "거의 선형에 가까운 속도"},
            {"op": "유클리드 호제법 GCD", "avg": "O(log N)", "worst": "O(log N)", "note": "파이썬 `math.gcd` 내장"},
        ],
        "patterns": [
            {
                "title": "에라토스테네스의 체 (소수 목록 생성)",
                "when": "N 이하의 모든 소수를 빠르게 구해야 할 때",
                "code": "def sieve(n: int) -> list[int]:\n"
                        "    if n < 2:\n"
                        "        return []\n"
                        "    is_prime = [True] * (n + 1)\n"
                        "    is_prime[0] = is_prime[1] = False\n"
                        "    p = 2\n"
                        "    while p * p <= n:\n"
                        "        if is_prime[p]:\n"
                        "            for m in range(p * p, n + 1, p):\n"
                        "                is_prime[m] = False\n"
                        "        p += 1\n"
                        "    return [i for i, ok in enumerate(is_prime) if ok]",
                "note": "`p * p`보다 작은 `p`의 배수는 이미 앞선 소수 단계에서 지워졌으므로 `p * p`부터 시작합니다.",
            },
        ],
        "pitfalls": [
            "직관으로만 확률을 찍고 표본 공간(전체 경우의 수)이나 조건부 확률을 놓치는 실수",
            "최악의 경우 균형 맞추기(계란 떨어뜨리기 문제): 첫 번째 계란 간격을 14, 13, 12...처럼 1씩 줄여 총 시도 횟수를 일정하게 유지하는 발상을 놓치는 경우",
            "1을 소수로 착각하거나, `N=0, 1` 경계값을 빠뜨리는 실수",
        ],
        "checklist": [
            "소수 판별이 왜 `√N`까지만 검사해도 충분한지 설명할 수 있다.",
            "퍼즐이 막혔을 때 작은 N 대입·가중치 부여·불변량(흑백/홀짝) 체크를 적용할 수 있다.",
            "여사건(`1 - P(아님)`)으로 확률을 단순화할 수 있다.",
        ],
    },
    7: {
        "ch": 7,
        "title_ko": "객체지향 설계",
        "title_en": "Object-Oriented Design",
        "est_min": 20,
        "level": "개념·설명",
        "prereq": ["없음 (기초 문법만 있으면 OK)"],
        "summary": "주차장, 카드 게임, 엘리베이터, 콜센터 같은 시스템을 클래스와 관계로 설계하는 법을 배웁니다. SOLID 원칙과 4단계 설계 공식이 핵심입니다.",
        "sections": [
            {
                "title": "1. 객체지향 설계 면접 4단계 공식",
                "body": "① **모호함 해소(질문하기)**: '주차장에 전기차/오토바이도 들어가나요? 요금 결제는 포함하나요?' — 6하 원칙으로 범위를 좁힙니다.\n"
                        "② **핵심 객체(명사) 도출**: 요구사항 문장에서 핵심 명사를 클래스 후보로 뽑습니다(`ParkingLot`, `Level`, `ParkingSpot`, `Vehicle`).\n"
                        "③ **관계 분석**: 상속(`is-a`: `Bus`는 `Vehicle`이다) vs 합성(`has-a`: `ParkingLot`은 여러 `Level`을 가진다). **상속보다 합성(Composition)을 우선**하세요!\n"
                        "④ **핵심 동작(동사) 배치**: 각 메서드가 어느 클래스의 책임인지 정하고, 추상화·확장성을 점검합니다.",
                "diagram": "ParkingLot (1) --has-a--> (*) Level (1) --has-a--> (*) ParkingSpot\n"
                           "Vehicle (추상) <--is-a-- Motorcycle / Car / Bus",
            },
            {
                "title": "2. SOLID 원칙 & 실전 디자인 패턴 4선",
                "body": "• **S (단일 책임)**: 클래스는 바뀔 이유가 하나만 있어야 한다.\n"
                        "• **O (개방-폐쇄)**: 기존 코드 수정 없이 새 타입을 확장할 수 있게(인터페이스·다형성).\n"
                        "• **L (리스코프 치환)** · **I (인터페이스 분리)** · **D (의존성 역전)**: 구체 클래스가 아니라 추상 인터페이스에 의존.\n"
                        "• **단골 패턴 4개**:\n"
                        "  - **싱글톤(Singleton)**: 전역에서 인스턴스 1개만 보장(예: 설정/로그 매니저).\n"
                        "  - **팩토리(Factory)**: 객체 생성 로직을 별도 메서드로 숨겨 호출부 결합도 제거.\n"
                        "  - **전략(Strategy)**: 결제 방식·할인 규칙처럼 알고리즘을 교체 가능하게 분리.\n"
                        "  - **옵저버(Observer)**: 상태 변화 시 구독자들에게 자동 알림(이벤트/채팅).",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "합성(Composition)", "avg": "유연함 ↑", "worst": "-", "note": "런타임에 행동 교체 가능, 상속보다 선호"},
            {"op": "상속(Inheritance)", "avg": "공통 계약", "worst": "결합도 ↑", "note": "진짜 is-a 관계일 때만 얕게 사용"},
        ],
        "patterns": [
            {
                "title": "추상 클래스 + 팩토리·전략 패턴 파이썬 기본 틀",
                "when": "차량·카드·결제 수단처럼 여러 하위 타입을 깔끔하게 확장할 때",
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
                "note": "상태값은 문자열 대신 `Enum`으로 정의하고, 변경 불가능한 규약은 `ABC`로 묶으면 설계가 매우 깔끔해집니다.",
            },
        ],
        "pitfalls": [
            "요구사항 확인 없이 거대한 클래스 다이어그램부터 그리는 실수",
            "모든 걸 상속으로 억지 연결해 클래스 계층이 지나치게 깊어지는 실수(합성 우선!)",
            "하나의 '신(God) 클래스'에 모든 로직을 몰아넣고 책임을 안 나누는 실수",
        ],
        "checklist": [
            "OOD 4단계(질문→명사/객체→관계→동사/메서드) 흐름대로 설계를 진행할 수 있다.",
            "상속(`is-a`)과 합성(`has-a`)의 차이를 예시로 설명할 수 있다.",
            "싱글톤·팩토리·전략·옵저버 패턴을 언제 쓰는지 한 줄씩 말할 수 있다.",
        ],
    },
    8: {
        "ch": 8,
        "title_ko": "재귀와 동적 계획법(DP)",
        "title_en": "Recursion and Dynamic Programming",
        "est_min": 25,
        "level": "★★☆ 핵심",
        "prereq": ["0장 Big-O", "1장 배열", "4장 트리"],
        "summary": "많은 분이 가장 어려워하지만 패턴이 가장 뚜렷한 장입니다. '큰 문제를 작은 부분 문제로 쪼개고(재귀), 이미 계산한 답을 저장해 두 번 안 구한다(DP)'가 전부입니다.",
        "sections": [
            {
                "title": "1. 재귀(Recursion) 설계 3원칙",
                "body": "재귀를 쓸 때 머릿속으로 모든 호출을 끝까지 따라가면 무조건 꼬입니다. 대신 **믿음의 도약(Leap of Faith)**을 쓰세요:\n"
                        "① **함수 정의(상태)**: `f(n)`이 정확히 무엇을 반환하는지 한 문장으로 정의합니다.\n"
                        "② **기저 조건(Base Case)**: 가장 작은 입력(`n == 0` 또는 `1`)의 답을 즉시 반환합니다.\n"
                        "③ **점화식(Transition)**: `f(n-1)`이 이미 정답을 준다고 **믿고**, `f(n)`을 조합합니다.\n"
                        "• 키워드 신호: 'N번째 값을 구하라', '모든 부분집합/순열을 나열하라', '경우의 수를 세라' ⇒ 거의 100% 재귀 또는 DP!",
                "diagram": "계단 오르기 (1, 2, 3칸):\n"
                           "ways(n) = ways(n-1) + ways(n-2) + ways(n-3)\n"
                           "기저: ways(0) = 1, ways(<0) = 0",
            },
            {
                "title": "2. 동적 계획법(DP): Top-Down vs Bottom-Up",
                "body": "재귀 트리를 그려보니 **똑같은 `f(k)`가 여러 번 반복 계산**된다면? 그 순간 DP로 바꾸면 O(2^N)이 **O(N)**으로 바뀝니다!\n"
                        "• **Top-Down (메모이제이션)**: 재귀 함수 위에 파이썬 `@lru_cache(None)`(또는 `memo` 딕셔너리)만 붙이면 끝! 직관적이고 필요한 상태만 계산합니다.\n"
                        "• **Bottom-Up (타뷸레이션)**: 작은 값 `dp[0]`, `dp[1]`부터 `for`문으로 차례대로 채웁니다. 재귀 깊이 제한(`RecursionError`)이 없고, 직전 몇 칸만 필요하면 공간도 `O(1)`로 줄일 수 있습니다!",
                "diagram": "Top-Down:  f(5) -> f(4), f(3) ... (캐시에 있으면 즉시 반환)\n"
                           "Bottom-Up: dp[0] -> dp[1] -> dp[2] -> ... -> dp[5]",
            },
            {
                "title": "3. 백트래킹(Backtracking) — 부분집합·순열·N-Queens",
                "body": "가능한 모든 조합을 탐색하되, 조건에 안 맞으면 그 자리에서 되돌아오는(가지치기) 재귀 패턴입니다.\n"
                        "**선택(Choose) → 탐색(Explore) → 취소(Unchoose)** 3줄 구조만 기억하면 부분집합·순열·괄호 생성·N-Queens가 모두 같은 틀로 풀립니다!",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "단순 피보나치 재귀", "avg": "O(2^N)", "worst": "O(2^N)", "note": "중복 계산 폭발"},
            {"op": "메모이제이션 / Bottom-Up DP", "avg": "O(상태 수 × 전이)", "worst": "O(상태 수 × 전이)", "note": "피보나치는 O(N) 시간"},
            {"op": "Bottom-Up 공간 최적화", "avg": "O(1) ~ O(N)", "worst": "-", "note": "직전 2~3개 값만 유지 시 O(1)"},
            {"op": "부분집합 / 순열 생성", "avg": "O(N · 2^N) / O(N · N!)", "worst": "-", "note": "결과 자체 크기가 하한"},
        ],
        "patterns": [
            {
                "title": "Top-Down 메모이제이션 vs Bottom-Up 타뷸레이션",
                "when": "경우의 수(계단, 동전 교환)나 최적값(최소 비용 경로) DP 문제",
                "code": "from functools import lru_cache\n\n"
                        "# 1) Top-Down (가장 빠르게 아이디어 검증)\n"
                        "@lru_cache(maxsize=None)\n"
                        "def climb_td(n: int) -> int:\n"
                        "    if n < 0: return 0\n"
                        "    if n == 0: return 1\n"
                        "    return climb_td(n - 1) + climb_td(n - 2) + climb_td(n - 3)\n\n"
                        "# 2) Bottom-Up 공간 O(1) 최적화\n"
                        "def climb_bu(n: int) -> int:\n"
                        "    if n <= 1: return 1\n"
                        "    a, b, c = 1, 1, 2          # dp[0], dp[1], dp[2]\n"
                        "    for _ in range(3, n + 1):\n"
                        "        a, b, c = b, c, a + b + c\n"
                        "    return c",
                "note": "면접에서는 Top-Down으로 먼저 정확한 점화식을 세운 뒤, 여유가 있으면 Bottom-Up으로 최적화하면 완벽합니다.",
            },
            {
                "title": "백트래킹 3줄 템플릿 (선택 → 탐색 → 취소)",
                "when": "모든 부분집합, 순열, 올바른 괄호 조합, N-Queens 문제",
                "code": "def subsets(nums):\n"
                        "    res, path = [], []\n"
                        "    def dfs(start):\n"
                        "        res.append(path[:])            # 현재 조합 복사 저장!\n"
                        "        for i in range(start, len(nums)):\n"
                        "            path.append(nums[i])       # 1. 선택\n"
                        "            dfs(i + 1)                 # 2. 탐색\n"
                        "            path.pop()                 # 3. 취소 (복구)\n"
                        "    dfs(0)\n"
                        "    return res",
                "note": "`res.append(path)`가 아니라 반드시 `path[:]`(복사본)을 넣어야 나중에 `pop()`될 때 결과가 비어 버리지 않습니다!",
            },
        ],
        "pitfalls": [
            "기저 조건(Base Case)을 빼먹거나 음수 경계를 처리 안 해 무한 재귀(`RecursionError`) 발생",
            "백트래킹에서 `path[:]` 복사본 대신 `path` 참조를 그대로 결과에 넣어 전부 빈 리스트가 되는 실수",
            "동전 교환(조합)에서 순서가 다른 중복(`[1,5]`와 `[5,1]`)을 막으려면 동전 인덱스 `i`를 상태로 고정해야 함",
            "DP 상태 정의가 모호해 점화식이 안 세워질 때 → '지금 결정에 꼭 필요한 변수(인덱스, 남은 금액 등)만 매개변수로!'",
        ],
        "checklist": [
            "재귀 함수의 상태·기저 조건·점화식 3요소를 먼저 적고 코딩할 수 있다.",
            "Top-Down 메모이제이션과 Bottom-Up 타뷸레이션의 장단점을 비교할 수 있다.",
            "백트래킹의 `선택 → 탐색 → 취소` 구조와 `path[:]` 복사 이유를 설명할 수 있다.",
        ],
    },
}

THEORY: dict[int, dict[str, Any]] = {**CHAPTERS_PART1, **CHAPTERS_PART2}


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
        raise JpError(400, "bad_ch", "장 번호(0~17)를 확인해 주세요")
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
    for ch in THEORY_ORDER:
        t = THEORY[ch]
        bk = load_book_theory(jp, ch)
        items.append({
            "ch": ch,
            "title_ko": t["title_ko"],
            "title_en": t["title_en"],
            "est_min": t["est_min"],
            "level": t["level"],
            "prereq": t["prereq"],
            "summary": t["summary"],
            "done": str(ch) in dm,
            "done_at": dm.get(str(ch)),
            "has_book": bk is not None,
        })
    return {"progress": progress_summary(jp), "chapters": items}


def chapter_view(jp: Any, ch: int) -> dict[str, Any]:
    if ch not in THEORY:
        raise JpError(404, "no_ch", "없는 장이에요")
    from dealbot.dashboard.jobprep import ctci

    t = THEORY[ch]
    dm = done_map(jp)
    pos = THEORY_ORDER.index(ch)
    prev_ch = THEORY_ORDER[pos - 1] if pos > 0 else None
    next_ch = THEORY_ORDER[pos + 1] if pos < len(THEORY_ORDER) - 1 else None
    idx = ctci.load_index(jp)
    prog = ctci.progress_map(jp)
    ch_qs = sorted((r for r in idx if r["ch"] == ch), key=lambda r: ctci.qsort(r["qid"]))
    first_open = next((r["qid"] for r in ch_qs if (prog.get(r["qid"]) or {}).get("state") != "solved"), ch_qs[0]["qid"] if ch_qs else None)
    bk = load_book_theory(jp, ch)
    return {
        **t,
        "done": str(ch) in dm,
        "done_at": dm.get(str(ch)),
        "prev_ch": prev_ch,
        "next_ch": next_ch,
        "first_qid": first_open,
        "n_questions": len(ch_qs),
        "solved_questions": sum(1 for r in ch_qs if (prog.get(r["qid"]) or {}).get("state") == "solved"),
        "book_ready": bk is not None,
        "book_excerpt": bk,
    }
