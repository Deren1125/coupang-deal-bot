"""코딩 이론 교재 0단계 쌩기초(-1장 파이썬 필수 문법 복습 · 0장 Big-O 시간·공간 복잡도 입문).

순수 CS·파이썬 표준 한국어 교재 (API 비용 0원 · 책 원문 미포함).
"""

from __future__ import annotations

from typing import Any

CHAPTERS_BASICS: dict[int, dict[str, Any]] = {
    -1: {
        "ch": -1,
        "code_label": "기초 1",
        "stage": "warmup",
        "title_ko": "파이썬 코딩 테스트 쌩기초 복습",
        "title_en": "Python Essentials Refresher",
        "est_min": 25,
        "level": "0단계 · 쌩기초",
        "prereq": ["없음 (오랜만에 시작할 때 가장 먼저!)"],
        "prereq_chs": [],
        "summary": "오랜만에 파이썬을 다시 잡을 때 꼭 필요한 문법·자료형·반복문·함수·클래스·핵심 표준 라이브러리만 한눈에 복습합니다. 이 장만 익혀도 1장부터 막힘 없이 코드를 짤 수 있어요.",
        "sections": [
            {
                "title": "1. 기본 자료형 4종: 숫자 · 문자열 · 리스트 · 튜플",
                "analogy": "리스트는 '수정 가능한 장바구니', 튜플은 '밀봉된 택배 상자', 문자열은 '글자 하나하나가 이어진 불변 리본'이라고 생각하면 쉬워요.",
                "body": "• **정수 나눗셈 주의**: `/`는 실수(`5 / 2 == 2.5`), `//`는 몫(`5 // 2 == 2`), `%`는 나머지(`5 % 2 == 1`). 코딩 테스트 인덱스 계산은 항상 `//`를 씁니다!\n"
                        "• **리스트(`list`)**: 순서가 있고 수정 가능. 끝 추가 `arr.append(x)` (O(1)), 끝 삭제 `arr.pop()` (O(1)), 길이 `len(arr)`.\n"
                        "• **슬라이싱(`arr[start:end:step]`)**: `start`는 포함, `end`는 **미포함**! `arr[::-1]`은 뒤집기, `arr[:]`는 새 복사본 만들기.\n"
                        "• **튜플(`tuple`)**: `(x, y)`처럼 수정 불가. 좌표나 `(값, 인덱스)` 쌍으로 묶어 `dict` 키나 `set` 원소로 넣을 때 씁니다(리스트는 `set`에 못 넣음!).\n"
                        "• **문자열(`str`)**: 한 글자만 `s[0] = 'a'`처럼 직접 못 바꿉니다(불변). 문자↔아스키 숫자는 `ord('a') == 97`, `chr(97) == 'a'`.",
                "diagram": "arr = [10, 20, 30, 40, 50]\n"
                           "양수 인덱스:   0   1   2   3   4\n"
                           "음수 인덱스:  -5  -4  -3  -2  -1\n"
                           "arr[1:4]   -> [20, 30, 40]   (1 포함, 4 제외)\n"
                           "arr[-1]    -> 50             (맨 마지막 원소)\n"
                           "arr[::-1]  -> [50, 40, 30, 20, 10]",
                "walkthrough": "예시: s = 'hello world' 를 단어별로 뒤집기\n"
                               "1) words = s.split()         -> ['hello', 'world']\n"
                               "2) rev = [w[::-1] for w in words] -> ['olleh', 'dlrow']\n"
                               "3) ' '.join(rev)             -> 'olleh dlrow'",
            },
            {
                "title": "2. 딕셔너리(`dict`)와 집합(`set`) — 코테 치트키",
                "analogy": "리스트에서 물건 찾기는 '서랍을 1번부터 끝까지 열어보기(O(N))', 딕셔너리/집합은 '이름표 보고 바로 꺼내기(O(1))'예요.",
                "body": "• **딕셔너리(`dict`)**: `{키: 값}` 쌍 저장. 조회 `d.get(k, 기본값)`을 쓰면 키가 없을 때 `KeyError` 대신 기본값을 돌려줘 안전합니다.\n"
                        "• **집합(`set`)**: 중복 없는 바구니. `x in seen`이 평균 **O(1)**이라 '이미 본 값인가?' 확인에 무조건 씁니다. 빈 집합은 `{}`(이건 빈 dict!)가 아니라 **`set()`**으로 만드세요.\n"
                        "• **자주 쓰는 편리 도구 2개 (`collections`)**:\n"
                        "  - `Counter('banana')` → `{'a': 3, 'n': 2, 'b': 1}` (문자·숫자 빈도 자동 집계!)\n"
                        "  - `defaultdict(list)` → 키가 없어도 `g[u].append(v)` 바로 가능(그래프 인접 리스트 필수!).",
                "diagram": "seen = set()\n"
                           "for x in [3, 1, 3]:\n"
                           "  x=3: 3 in seen? False -> seen={3}\n"
                           "  x=1: 1 in seen? False -> seen={3, 1}\n"
                           "  x=3: 3 in seen? True! -> 중복 발견 (총 O(N))",
                "walkthrough": "예시: nums = [2, 7, 11, 15], target = 9 (합이 9인 두 인덱스 찾기)\n"
                               "seen = {}  # 값 -> 인덱스\n"
                               "i=0, x=2: 필요한 짝 9-2=7 이 seen에 없음 -> seen[2] = 0\n"
                               "i=1, x=7: 필요한 짝 9-7=2 가 seen에 있음(0)! -> 정답 (0, 1) 바로 반환!",
            },
            {
                "title": "3. 반복문 · 정렬 · 함수 · 클래스(노드) 핵심 문법",
                "analogy": "클래스(`class Node`)는 '붕어빵 틀', 객체(`Node(5)`)는 그 틀로 찍어낸 '실제 붕어빵(노드 하나)'이에요.",
                "body": "• **인덱스와 값 동시에 꺼내기**: `for i, x in enumerate(arr):` (C처럼 `range(len(arr))`보다 훨씬 깔끔!)\n"
                        "• **두 리스트 동시에 묶기**: `for a, b in zip(arr1, arr2):`\n"
                        "• **커스텀 정렬**: `arr.sort(key=lambda x: (x[0], -x[1]))` → 첫 번째 값 오름차순, 같으면 두 번째 값 내림차순!\n"
                        "• **재귀 함수 기본**: 함수가 자기 자신을 호출합니다. 반드시 **멈추는 조건(Base Case)**을 맨 위에 적어야 무한 호출이 안 납니다.\n"
                        "• **연결 리스트/트리용 클래스**: `self.val`, `self.next`, `self.left`, `self.right` — 파이썬에서 `None`은 '비어 있음(null)'을 뜻합니다.",
                "diagram": "class ListNode:\n"
                           "    def __init__(self, val=0, nxt=None):\n"
                           "        self.val = val\n"
                           "        self.next = nxt\n\n"
                           "a = ListNode(1); b = ListNode(2); a.next = b\n"
                           "메모리 모양: [1 | next] ---> [2 | None]",
                "walkthrough": "예시: students = [('민수', 80), ('지영', 95), ('철수', 95)]\n"
                               "점수 높은 순, 같으면 이름 가나다순 정렬:\n"
                               "sorted(students, key=lambda s: (-s[1], s[0]))\n"
                               "-> [('지영', 95), ('철수', 95), ('민수', 80)]",
            },
            {
                "title": "4. 코딩 테스트 필수 표준 라이브러리 4총사",
                "analogy": "직접 톱으로 나무를 깎지 않고, 파이썬이 기본 제공하는 전동 공구 4개를 꺼내 쓰는 거예요.",
                "body": "① **`collections.deque`**: 양쪽 끝에서 O(1) 삽입·삭제(`append`, `popleft`). **큐·BFS 필수**.\n"
                        "② **`heapq`**: 최소 힙(우선순위 큐). `heappush(h, x)`, `heappop(h)` 모두 O(log N). 최대 힙은 `-x`를 넣어 구현.\n"
                        "③ **`collections.Counter` / `defaultdict`**: 빈도 세기와 그래프 인접 리스트 생성.\n"
                        "④ **`bisect`**: 정렬된 리스트에서 O(log N) 이진 탐색 위치 찾기(`bisect_left`, `bisect_right`).",
                "diagram": "도구 선택 치트키:\n"
                           "• 중복 확인 / 키-값 조회 -> set / dict\n"
                           "• 먼저 들어온 것 먼저(큐/BFS) -> deque\n"
                           "• 계속 최솟값/최댓값 꺼내기 -> heapq\n"
                           "• 빈도수 집계 -> Counter",
                "walkthrough": None,
            },
        ],
        "complexity": [
            {"op": "`x in list` vs `x in set`", "avg": "O(N) vs O(1)", "worst": "O(N)", "note": "존재 여부 확인은 무조건 set/dict!"},
            {"op": "`list.append` / `list.pop()`", "avg": "O(1)", "worst": "O(1)", "note": "끝에서 넣고 빼기는 빠름"},
            {"op": "`list.pop(0)` vs `deque.popleft()`", "avg": "O(N) vs O(1)", "worst": "O(N) vs O(1)", "note": "앞에서 뺄 땐 반드시 deque!"},
            {"op": "`arr.sort()` / `sorted(arr)`", "avg": "O(N log N)", "worst": "O(N log N)", "note": "Timsort(안정 정렬)"},
        ],
        "patterns": [
            {
                "title": "파이썬 코테 필수 문법 한 장 요약",
                "when": "오랜만에 파이썬 코드를 쓰기 시작할 때 옆에 두고 참고",
                "code": "from collections import Counter, defaultdict, deque\n"
                        "import heapq\n\n"
                        "# 1) 빈도 세기 & 기본값 딕셔너리\n"
                        "cnt = Counter('abracadabra')            # {'a': 5, 'b': 2, ...}\n"
                        "graph = defaultdict(list)\n"
                        "graph['A'].append('B')\n\n"
                        "# 2) 큐(FIFO)와 최소 힙\n"
                        "q = deque([1, 2, 3])\n"
                        "first = q.popleft()                     # 1 (O(1))\n"
                        "h = []\n"
                        "heapq.heappush(h, 5); heapq.heappush(h, 2)\n"
                        "smallest = heapq.heappop(h)             # 2 (O(log N))\n\n"
                        "# 3) 2차원 배열 안전하게 만들기 (주의: [[0]*m]*n 금지!)\n"
                        "rows, cols = 3, 4\n"
                        "grid = [[0] * cols for _ in range(rows)]",
                "note": "`[[0] * cols] * rows`로 만들면 모든 행이 같은 리스트를 공유해 한 칸만 바꿔도 모든 행이 같이 바뀌는 치명적 버그가 납니다! 반드시 컴프리헨션을 쓰세요.",
            },
            {
                "title": "함수·재귀·클래스 기본 틀",
                "when": "연결 리스트·트리 노드와 재귀 함수를 깔끔하게 작성할 때",
                "code": "class Node:\n"
                        "    def __init__(self, val, nxt=None):\n"
                        "        self.val = val\n"
                        "        self.next = nxt\n\n"
                        "def fact(n: int) -> int:\n"
                        "    if n <= 1:          # 1) 멈추는 조건 (Base Case)\n"
                        "        return 1\n"
                        "    return n * fact(n - 1)  # 2) 더 작은 문제 호출",
                "note": "함수 안에서 바깥 리스트를 수정하면 원본도 바뀌므로, 복사본이 필요하면 `arr[:]` 또는 `list(arr)`을 씁니다.",
            },
        ],
        "pitfalls": [
            "2차원 배열을 `[[0] * 3] * 3`으로 만들어 모든 행이 동시에 바뀌는 파이썬 최다 실수(반드시 `[[0]*3 for _ in range(3)]`!)",
            "빈 집합을 `{}`로 만드는 실수(`{}`는 빈 `dict`! 빈 집합은 `set()`)",
            "리스트를 `for x in arr:`로 순회하면서 동시에 `arr.remove(x)`로 지워 원소를 건너뛰는 실수(새 리스트로 필터링 `[x for x in arr if ...]` 사용)",
            "`a = b`는 리스트 복사가 아니라 같은 리스트를 가리키는 별명! 복사하려면 `a = b[:]`",
        ],
        "checklist": [
            "`list`, `tuple`, `dict`, `set` 중 언제 무엇을 써야 하는지 바로 고를 수 있다.",
            "`[[0]*m for _ in range(n)]`, `enumerate`, `''.join()`, `deque.popleft()`를 헷갈리지 않고 쓸 수 있다.",
            "`class Node`로 노드 객체를 만들고 `None` 체크를 할 수 있다.",
        ],
    },
    0: {
        "ch": 0,
        "code_label": "기초 2",
        "stage": "warmup",
        "title_ko": "Big-O 시간·공간 복잡도 완전 입문",
        "title_en": "Big O Notation",
        "est_min": 20,
        "level": "0단계 · 쌩기초",
        "prereq": ["기초 1. 파이썬 쌩기초"],
        "prereq_chs": [-1],
        "summary": "내 코드가 '1초 안에 통과할지, 시간 초과로 터질지'를 실행해 보지 않고도 예측하는 눈을 기릅니다. 모든 알고리즘 장(1~17장)의 공통 언어이므로 반드시 여기서 확실히 잡고 넘어갑니다.",
        "sections": [
            {
                "title": "1. Big-O란? — '데이터가 10배 늘면 시간은 몇 배 느려지나?'",
                "analogy": "책 100권 중에서 특정 책을 찾을 때, 맨 앞부터 한 권씩 넘겨보면 책이 10배 늘면 시간도 10배 걸리죠(O(N)). 반면 색인표로 절반씩 접어 찾으면 100권이 10만 권이 돼도 몇 번만 더 펼치면 됩니다(O(log N)).",
                "body": "컴퓨터 성능에 따라 '0.02초'는 달라지지만, **입력 크기 N이 커질 때 연산 횟수가 커지는 모양(성장률)**은 변하지 않습니다.\n"
                        "Big-O를 적는 3가지 절대 규칙:\n"
                        "① **앞에 곱해진 상수는 버린다**: `O(2N)` → `O(N)`, `O(500)` → `O(1)`.\n"
                        "② **가장 빨리 커지는 지배 항만 남긴다**: `O(N² + 10N + 5)` → `O(N²)`.\n"
                        "③ **서로 다른 두 입력은 문자를 절대 합치지 않는다**: 배열 A(길이 a)와 B(길이 b)를 따로 돌면 `O(a + b)`, 중첩해서 돌면 `O(a × b)`!",
                "diagram": "N = 1,000일 때 실제 연산 횟수 체감:\n"
                           "• O(1)       :             1 번  (즉시)\n"
                           "• O(log N)   :            10 번  (눈 깜짝할 새)\n"
                           "• O(N)       :         1,000 번  (아주 빠름)\n"
                           "• O(N log N) :        10,000 번  (정렬 기준 · 매우 빠름)\n"
                           "• O(N²)      :     1,000,000 번  (N=10만이면 100억 -> 시간초과!)\n"
                           "• O(2^N)     :   우주 원자 수 초과 (N=25 넘어가면 불가능)",
                "walkthrough": "연습: 아래 2개 코드의 Big-O는?\n"
                               "코드 A: for x in A: ... 그 다음 for y in B: ...\n"
                               "  -> 차례대로 실행(더하기) => O(a + b)\n"
                               "코드 B: for x in A: (안쪽에서) for y in B: ...\n"
                               "  -> A 하나마다 B 전체(곱하기) => O(a * b)",
            },
            {
                "title": "2. 코드만 보고 3초 만에 시간 복잡도 읽는 5가지 패턴",
                "analogy": "악보를 보듯 루프 모양만 보면 속도가 바로 읽힙니다.",
                "body": "① **단순 루프 1개 (`for i in range(n)`)**: N번 실행 → **`O(N)`**.\n"
                        "② **안쪽 루프가 `i+1`부터 시작하는 삼각형 2중 루프**: `(n-1) + (n-2) + ... + 1 = n(n-1)/2` → 상수 1/2 버리면 똑같이 **`O(N²)`**!\n"
                        "③ **루프마다 크기가 절반씩 줄어듦 (`n //= 2`)**: 1024 → 512 → 256 → ... → 1 (10번!) → **`O(log N)`**.\n"
                        "④ **정렬 (`arr.sort()`)**: 비교 기반 정렬은 무조건 **`O(N log N)`**.\n"
                        "⑤ **재귀가 한 번에 2갈래씩 호출 (`f(n-1) + f(n-2)`)**: 깊이 N, 갈래 2 → **`O(2^N)`** (기억법: `O(분기 수 ^ 깊이)`!).",
                "diagram": "분기 재귀 f(n) = f(n-1) + f(n-2) 호출 트리:\n"
                           "            f(4)           <- 2^0 = 1번\n"
                           "          /      \\\n"
                           "       f(3)      f(2)      <- 2^1 = 2번\n"
                           "       /  \\      /  \\\n"
                           "     f(2) f(1) f(1) f(0)   <- 2^2 = 4번  => 합계 O(2^N)",
                "walkthrough": "함정 예시: 배열에 길이 S짜리 문자열이 A개 들어 있을 때, 각 문자열을 정렬하고 전체 배열도 정렬하면?\n"
                               "1) 각 문자열 정렬: A개 × (S log S) = O(A · S log S)\n"
                               "2) 전체 배열 정렬: 문자열 비교 1번이 O(S) × 비교 횟수 (A log A) = O(A · S log A)\n"
                               "3) 최종 합: O(A · S (log A + log S))!",
            },
            {
                "title": "3. 공간 복잡도(메모리) — 내가 만든 변수 + 재귀 호출 스택",
                "analogy": "책상 위에 펼쳐 둔 메모지(새 배열·딕셔너리)와, 아직 끝내지 못해 쌓아 둔 서류 더미(재귀 호출 스택)를 합친 높이가 공간 복잡도예요.",
                "body": "• 입력 배열 자체의 크기는 보통 제외하고, **내 알고리즘이 추가로 쓰는 메모리**를 셉니다.\n"
                        "• 길이 N짜리 새 리스트나 `set`을 만들면 → 공간 `O(N)`.\n"
                        "• 변수 몇 개(`total`, `i`, `left`, `right`)만 쓰면 → 공간 `O(1)`.\n"
                        "• **★ 자주 놓치는 포인트**: 배열을 하나도 안 만들어도 `def sum_to(n): return 0 if n==0 else n + sum_to(n-1)`은 함수가 N겹 동시에 쌓이므로 **공간 `O(N)`**입니다!",
                "diagram": "sum_to(4) 실행 시 호출 스택 (최대 깊이 4 -> 공간 O(N)):\n"
                           "[ sum_to(1) ]  <- 지금 실행 중\n"
                           "[ sum_to(2) ]  <- 대기 중\n"
                           "[ sum_to(3) ]  <- 대기 중\n"
                           "[ sum_to(4) ]  <- 대기 중",
                "walkthrough": None,
            },
        ],
        "complexity": [
            {"op": "N ≤ 10~12", "avg": "O(N!) 가능", "worst": "순열·완전탐색", "note": "10! ≈ 360만"},
            {"op": "N ≤ 20~25", "avg": "O(2^N) 가능", "worst": "부분집합·백트래킹", "note": "2^20 ≈ 100만"},
            {"op": "N ≤ 2,000~5,000", "avg": "O(N²) 가능", "worst": "이중 루프·2D DP", "note": "5,000² = 2,500만"},
            {"op": "N ≤ 100,000+", "avg": "O(N log N) 또는 O(N)", "worst": "정렬·해시·투포인터", "note": "1초 ≈ 약 10^7~10^8 연산"},
        ],
        "patterns": [
            {
                "title": "같은 문제, O(N²) → O(N)으로 시간 복잡도 깎는 감각",
                "when": "이중 루프(O(N²))가 보일 때 해시(`set`)로 한 번에 O(N)으로 최적화하기",
                "code": "# 느린 풀이: O(N²) 시간, O(1) 공간\n"
                        "def has_dup_slow(arr):\n"
                        "    for i in range(len(arr)):\n"
                        "        for j in range(i + 1, len(arr)):\n"
                        "            if arr[i] == arr[j]:\n"
                        "                return True\n"
                        "    return False\n\n"
                        "# 빠른 풀이: O(N) 시간, O(N) 공간 (메모리를 조금 써서 시간을 크게 벌기!)\n"
                        "def has_dup_fast(arr):\n"
                        "    seen = set()\n"
                        "    for x in arr:\n"
                        "        if x in seen:\n"
                        "            return True\n"
                        "        seen.add(x)\n"
                        "    return False",
                "note": "앞으로 1~17장 모든 최적화의 핵심은 '불필요한 안쪽 O(N) 검색을 해시(O(1))나 이진탐색(O(log N))으로 바꾸는 것'입니다.",
            },
        ],
        "pitfalls": [
            "두 입력 배열 A, B의 길이가 다른데 둘 다 N으로 써서 `O(N²)`라고 말하는 실수(`O(a × b)`가 정확!)",
            "재귀 호출 스택 메모리(`O(깊이)`)를 공간 복잡도에서 빼먹는 실수",
            "문자열 비교(`a == b`), 문자열 연결(`s += ch`), 리스트 슬라이싱(`arr[i:j]`)이 O(1)이 아니라 길이 `O(L)`임을 놓치는 실수",
            "분할 상환 시간(Amortized O(1)): `list.append()`가 가끔 2배 복사를 해도 N번 합이 2N 미만이라 평균 O(1)임을 헷갈리는 경우",
        ],
        "checklist": [
            "상수항과 낮은 차수 항을 제거하고, 서로 다른 입력 크기는 따로 표기할 수 있다.",
            "코드의 루프/재귀 모양을 보고 `O(1)`, `O(log N)`, `O(N)`, `O(N log N)`, `O(N²)`, `O(2^N)`을 구분할 수 있다.",
            "재귀 호출이 스택 메모리를 `O(깊이)`만큼 쓴다는 점을 설명할 수 있다.",
        ],
    },
}
