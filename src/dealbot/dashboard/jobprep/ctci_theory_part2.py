"""코딩 이론 교재 9~17장 (순수 CS·알고리즘 표준 한국어 교재 · AI 비용 0원 · 책 원문 미포함)."""

from __future__ import annotations

from typing import Any

CHAPTERS_PART2: dict[int, dict[str, Any]] = {
    9: {
        "ch": 9,
        "code_label": "9장",
        "stage": "concept",
        "title_ko": "시스템 설계와 확장성",
        "title_en": "System Design and Scalability",
        "est_min": 25,
        "level": "★★☆ 개념·설계",
        "prereq": ["1장 해시 테이블", "4장 트리·그래프", "14장 DB", "15장 스레드·락"],
        "prereq_chs": [1, 4, 14, 15],
        "summary": "수백만~수억 명이 동시에 쓰는 서비스를 어떻게 나누고 확장할지 설계하는 종합 장입니다. 해시·DB·스레드를 먼저 익힌 뒤 보면 모든 부품이 하나로 연결됩니다.",
        "sections": [
            {
                "title": "1. 면접에서 통하는 시스템 설계 5단계",
                "analogy": "작은 동네 김밥집(서버 1대)이 전국 프랜차이즈(서버 1,000대)로 커질 때 주방·주문대·냉장고를 어떻게 쪼갤지 설계하는 거예요.",
                "body": "바로 DB나 서버 그림부터 그리면 안 됩니다.\n"
                        "① 범위·요구사항 확정: 누가 쓰고 핵심 기능 2~3개는 무엇인지, 읽기/쓰기 비율과 지연 목표(ms)를 묻습니다.\n"
                        "② 대략적 규모 추정: 일일 사용자(DAU), 초당 요청 수(QPS), 저장 용량을 거칠게 계산합니다.\n"
                        "③ 고수준 아키텍처: 클라이언트 → 로드밸런서 → 앱 서버 → 캐시/DB 기본 뼈대를 그립니다.\n"
                        "④ 병목 탐색과 심화: 트래픽이 100배 늘면 어디가 터질지 짚고 캐시·샤딩·큐·CDN을 붙입니다.\n"
                        "⑤ 장애 대응과 트레이드오프: 단일 장애점(SPOF) 제거와 일관성 vs 가용성 선택 이유를 설명합니다.",
                "diagram": "[Client] -> [CDN / DNS] -> [Load Balancer]\n"
                           "                              |\n"
                           "                    +---------+---------+\n"
                           "                    v                   v\n"
                           "               [App Server]        [App Server]\n"
                           "                /        \\              |\n"
                           "               v          v             v\n"
                           "         [Redis Cache]  [Message Queue] -> [Worker]\n"
                           "               \\                        /\n"
                           "                +------> [DB Primary] -+-> [Read Replicas]",
                "walkthrough": "규모 추정 손풀이: 단축 URL(bit.ly) 서비스\n"
                               "1) 하루 새 URL 1,000만 건 -> 쓰기 QPS = 10^7 / 10^5 = 100 QPS\n"
                               "2) 읽기:쓰기 = 100:1 -> 읽기 QPS = 10,000 QPS (캐시 필수!)\n"
                               "3) 1건 500B × 하루 1,000만 = 5GB/일 -> 5년 약 9TB (샤딩 고려)",
            },
            {
                "title": "2. 수직 확장 vs 수평 확장 & 핵심 부품 5가지",
                "analogy": "수직 확장은 '요리사 1명을 초인으로 키우기', 수평 확장은 '똑같은 레시피를 가진 요리사 10명을 채용하고 주문 분배원(로드밸런서)을 두는 것'이에요.",
                "body": "• 수직 확장(Scale-up): 서버 CPU/RAM을 키움. 간단하지만 한계와 단일 장애점이 있습니다.\n"
                        "• 수평 확장(Scale-out): 서버 대수를 늘림. 앱 서버를 무상태(Stateless)로 만들어야 자유롭게 늘릴 수 있습니다.\n"
                        "• 로드밸런서(LB): 트래픽을 여러 서버에 분산 + 죽은 서버 자동 제외(Health Check).\n"
                        "• 캐시(Redis/Memcached): DB 앞단에서 자주 읽히는 데이터를 메모리에 저장(Cache-Aside 패턴). 읽기 병목 해결의 1순위입니다.\n"
                        "• 메시지 큐(Kafka/RabbitMQ): 무거운 작업(알림, 영상 처리, 피드 전파)을 비동기로 넘겨 응답 속도를 지킵니다.",
                "diagram": None,
                "walkthrough": None,
            },
            {
                "title": "3. 데이터베이스 확장: 복제(Replication)와 샤딩(Sharding)",
                "analogy": "복제는 '도서관 인기 책을 10권 복사해 두기(읽기 분산)', 샤딩은 'ㄱ~ㅅ 책은 1층, ㅇ~ㅎ 책은 2층 도서관으로 나누기(저장 분산)'예요.",
                "body": "• 읽기 복제(Read Replica): 쓰기는 Primary(Master), 읽기는 여러 Replica로 분산합니다. 읽기 비율이 높은 서비스에 가장 먼저 씁니다.\n"
                        "• 샤딩(Sharding): 데이터가 한 DB에 안 들어가면 user_id 해시나 지역 기준으로 여러 DB에 수평 분할합니다.\n"
                        "• 일관된 해싱(Consistent Hashing): 서버가 추가/제거될 때 키 전체가 아닌 일부(1/N)만 재배치되게 하는 링(Ring) 구조입니다.\n"
                        "• CAP 정리: 네트워크 분할(P)이 생길 때 강한 일관성(C, 금융/재고)과 가용성(A, SNS/피드) 중 서비스 성격에 맞춰 선택합니다.",
                "diagram": None,
                "walkthrough": None,
            },
        ],
        "complexity": [
            {"op": "메모리(RAM) 접근", "avg": "~100 ns", "worst": "-", "note": "가장 빠름 (캐시 근거)"},
            {"op": "SSD 랜덤 읽기", "avg": "~100 µs", "worst": "-", "note": "RAM보다 약 1,000배 느림"},
            {"op": "같은 데이터센터 네트워크", "avg": "~0.5 ms", "worst": "-", "note": "마이크로서비스 간 호출"},
            {"op": "대륙 간 왕복(RTT)", "avg": "~150 ms", "worst": "-", "note": "CDN이 필요한 이유"},
        ],
        "patterns": [
            {
                "title": "규모 추정(Back-of-the-envelope) 치트시트",
                "when": "설계 초반에 QPS와 스토리지 용량을 빠르게 계산할 때",
                "code": "# 하루 = 86,400초 ≈ 10^5 초로 근사하면 암산이 쉬움\n"
                        "# 예: DAU 1,000만 명, 1인당 하루 10회 요청\n"
                        "dau = 10_000_000\n"
                        "avg_qps = (dau * 10) / 100_000       # 약 1,000 QPS\n"
                        "peak_qps = avg_qps * 3               # 피크는 보통 평균의 2~5배 (3,000 QPS)\n"
                        "# 용량: 1건 1KB × 하루 1억 건 = 100GB/일 ≈ 36TB/년",
                "note": "정확한 숫자보다 자릿수(10^3 vs 10^6)를 맞추고, '왜 샤딩/캐시가 필요한지' 근거로 연결하세요.",
            },
            {
                "title": "Cache-Aside 패턴 (읽기 캐시 표준)",
                "when": "읽기 비중이 높은 상세 페이지·프로필 조회 최적화",
                "code": "def get_profile(user_id, cache, db):\n"
                        "    val = cache.get(user_id)\n"
                        "    if val is not None:\n"
                        "        return val                     # Cache Hit\n"
                        "    val = db.query_user(user_id)       # Cache Miss\n"
                        "    if val is not None:\n"
                        "        cache.set(user_id, val, ttl=300)\n"
                        "    return val",
                "note": "쓰기 시에는 DB 업데이트 후 캐시를 삭제(Invalidate)하고, 만료 시간(TTL)을 함께 둡니다.",
            },
        ],
        "pitfalls": [
            "요구사항 질문 없이 바로 기술 스택(Kafka, Cassandra 등) 이름부터 던지는 실수",
            "인기 유저/인기 상품에 요청이 몰리는 핫키(Hot Key)·샤드 불균형(Celebrity Problem)을 놓치는 경우",
            "캐시 만료 순간 DB에 요청이 한꺼번에 쏠리는 캐시 스탬피드(Thundering Herd) 미고려",
            "트레이드오프(장단점) 없이 장점만 나열하는 답변",
        ],
        "checklist": [
            "수직 확장과 수평 확장의 차이와 Stateless 서버가 필요한 이유를 설명할 수 있다.",
            "읽기 복제(Replication)와 샤딩(Sharding)의 차이를 구분해 말할 수 있다.",
            "1일 = 약 10만 초 근사로 대략적인 QPS를 암산할 수 있다.",
            "일관성(C)과 가용성(A) 중 어떤 서비스에 무엇을 우선할지 예시를 들 수 있다.",
        ],
    },
    10: {
        "ch": 10,
        "code_label": "10장",
        "stage": "core",
        "title_ko": "정렬과 탐색",
        "title_en": "Sorting and Searching",
        "est_min": 25,
        "level": "★★☆ 핵심",
        "prereq": ["기초 2. Big-O", "1장 배열과 문자열"],
        "prereq_chs": [0, 1],
        "summary": "2단계의 첫 장! 배열을 정렬하는 원리(O(N log N))와 절반씩 버리며 찾는 이진 탐색(O(log N))을 여기서 먼저 익히면, 바로 다음 4장(이진 탐색 트리)과 8장(분할 정복·DP)이 훨씬 쉬워집니다.",
        "sections": [
            {
                "title": "1. 핵심 정렬 3대장: 병합·퀵·계수 정렬",
                "analogy": "병합 정렬은 '카드 뭉치를 반씩 계속 쪼개서 1장짜리로 만든 뒤, 정렬하며 합쳐 올라오는 것', 퀵 정렬은 '기준 키(피벗) 1명을 뽑아 작은 사람 왼쪽·큰 사람 오른쪽으로 줄 세우는 것'이에요.",
                "body": "• 병합 정렬(Merge Sort): 반으로 계속 쪼갠 뒤 정렬하며 합칩니다. 항상 O(N log N)이고 안정 정렬(같은 값 순서 유지)이지만, O(N) 추가 메모리가 필요합니다.\n"
                        "• 퀵 정렬(Quick Sort): 피벗(Pivot)을 기준으로 작은 값/큰 값을 나눕니다. 평균 O(N log N), 제자리(In-place, O(log N) 스택)라 캐시 효율이 좋지만 피벗을 잘못 고르면 최악 O(N²).\n"
                        "• 계수/기수 정렬(Counting/Radix Sort): 값의 범위 K가 작거나 자릿수가 고정이면 비교 없이 O(N + K)로 선형 시간 정렬이 가능합니다.\n"
                        "• 파이썬 `sort()`/`sorted()`는 Timsort(병합+삽입 정렬 하이브리드)로 최악 O(N log N), 안정 정렬입니다.",
                "diagram": "병합 정렬 (분할 -> 정복):\n"
                           "[38, 27, 43, 3]\n"
                           "  /         \\\n"
                           "[38, 27]   [43, 3]\n"
                           "  |           |\n"
                           "[27, 38]   [3, 43]  <- 정렬하며 병합\n"
                           "       \\     /\n"
                           "   [3, 27, 38, 43]",
                "walkthrough": "두 정렬 배열 병합(제자리) 손풀이: A = [1, 5, 9, 0, 0], B = [2, 6]\n"
                               "앞에서 채우면 A의 5, 9를 덮어써버림! -> **뒤에서부터** 큰 값 채우기:\n"
                               "1) 9 vs 6 -> 끝칸(idx 4)에 9\n"
                               "2) 5 vs 6 -> idx 3에 6\n"
                               "3) 5 vs 2 -> idx 2에 5\n"
                               "4) 1 vs 2 -> idx 1에 2 -> 결과 [1, 2, 5, 6, 9]!",
            },
            {
                "title": "2. 이진 탐색(Binary Search) — 절반씩 버리는 마법",
                "analogy": "1~100 업다운(Up/Down) 숫자 맞추기 게임에서 매번 딱 가운데(50 → 75 → 63...)를 부르는 것과 똑같아요!",
                "body": "정렬된 배열에서 매 단계마다 탐색 범위를 절반으로 줄이므로 100만 개 데이터도 단 20번 비교 안에 찾습니다.\n"
                        "단순 값 찾기뿐 아니라 '조건을 만족하는 최솟값/최댓값 찾기(매개변수 탐색, Parametric Search)'와 '회전된 정렬 배열(Rotated Sorted Array)' 탐색으로 자주 확장됩니다.\n"
                        "핵심은 루프 불변식(Invariant): `lo`와 `hi`의 포함 범위를 `[lo, hi]`(닫힌 구간)로 할지 `[lo, hi)`(반열린 구간)로 할지 하나로 고정하는 것입니다.",
                "diagram": "arr = [2, 5, 8, 12, 16, 23, 38], target = 16\n"
                           "Step 1: lo=0, hi=6 -> mid=3 (12 < 16) -> lo = mid + 1 = 4\n"
                           "Step 2: lo=4, hi=6 -> mid=5 (23 > 16) -> hi = mid - 1 = 4\n"
                           "Step 3: lo=4, hi=4 -> mid=4 (16 == 16) -> 찾음!",
                "walkthrough": None,
            },
            {
                "title": "3. 정렬 전처리 사고법",
                "analogy": "어지럽게 흩어진 서류에서 중복을 찾기 전에 먼저 가나다순으로 한 번 정리해 두면, 같은 서류가 바로 옆에 붙어서 한 번에 보이는 원리예요.",
                "body": "문제가 O(N²)처럼 보일 때 '먼저 정렬하면 O(N log N)으로 풀리지 않을까?'를 떠올려 보세요.\n"
                        "• 중복 제거, 아나그램 그룹핑, 두 수의 합(Two Sum), 구간 합치기(Merge Intervals), 두 정렬 배열 합치기가 대표적입니다.",
                "diagram": None,
                "walkthrough": None,
            },
        ],
        "complexity": [
            {"op": "병합 정렬 (Merge Sort)", "avg": "O(N log N)", "worst": "O(N log N)", "note": "공간 O(N), 안정 정렬"},
            {"op": "퀵 정렬 (Quick Sort)", "avg": "O(N log N)", "worst": "O(N²)", "note": "공간 O(log N), 랜덤 피벗 권장"},
            {"op": "계수 정렬 (Counting Sort)", "avg": "O(N + K)", "worst": "O(N + K)", "note": "정수 범위 K가 작을 때"},
            {"op": "이진 탐색 (Binary Search)", "avg": "O(log N)", "worst": "O(log N)", "note": "정렬된 배열 필수, 공간 O(1)"},
        ],
        "patterns": [
            {
                "title": "이진 탐색 표준 템플릿 (정확한 값 & 하한선)",
                "when": "정렬된 배열 검색 또는 조건을 만족하는 첫 위치(lower_bound) 찾기",
                "code": "def binary_search(nums, target):\n"
                        "    lo, hi = 0, len(nums) - 1\n"
                        "    while lo <= hi:\n"
                        "        mid = lo + (hi - lo) // 2\n"
                        "        if nums[mid] == target:\n"
                        "            return mid\n"
                        "        if nums[mid] < target:\n"
                        "            lo = mid + 1\n"
                        "        else:\n"
                        "            hi = mid - 1\n"
                        "    return -1\n\n"
                        "def lower_bound(nums, target):  # target 이상이 처음 나오는 인덱스\n"
                        "    lo, hi = 0, len(nums)\n"
                        "    while lo < hi:\n"
                        "        mid = (lo + hi) // 2\n"
                        "        if nums[mid] < target:\n"
                        "            lo = mid + 1\n"
                        "        else:\n"
                        "            hi = mid\n"
                        "    return lo",
                "note": "파이썬 표준 라이브러리 `bisect.bisect_left` / `bisect_right`도 내부적으로 동일한 하한선 템플릿입니다.",
            },
            {
                "title": "병합 정렬 구현 (분할 정복 기본기)",
                "when": "안정 정렬이나 역전 쌍(Inversion Count) 계산이 필요할 때",
                "code": "def merge_sort(arr):\n"
                        "    if len(arr) <= 1:\n"
                        "        return arr\n"
                        "    mid = len(arr) // 2\n"
                        "    left = merge_sort(arr[:mid])\n"
                        "    right = merge_sort(arr[mid:])\n"
                        "    res, i, j = [], 0, 0\n"
                        "    while i < len(left) and j < len(right):\n"
                        "        if left[i] <= right[j]:\n"
                        "            res.append(left[i]); i += 1\n"
                        "        else:\n"
                        "            res.append(right[j]); j += 1\n"
                        "    return res + left[i:] + right[j:]",
                "note": "두 정렬 배열을 앞쪽 배열의 남는 뒷공간에 합칠 때는 덮어쓰기를 막기 위해 **뒤에서부터** 채웁니다.",
            },
        ],
        "pitfalls": [
            "이진 탐색에서 `lo = mid` 또는 `hi = mid`로 잘못 갱신해 무한 루프에 빠지는 실수",
            "원소가 0개·1개·2개이거나 모두 중복된 배열에서 경계값(Off-by-one) 오류",
            "회전 정렬 배열에서 중복 원소가 있을 때 최악 O(N)이 될 수 있음을 놓치는 경우",
            "공간 제한이 있는데 무심코 O(N) 슬라이싱 복사를 남발하는 실수",
        ],
        "checklist": [
            "병합 정렬과 퀵 정렬의 시간/공간 복잡도와 안정성 차이를 비교해 말할 수 있다.",
            "이진 탐색의 종료 조건(`lo <= hi` vs `lo < hi`)을 헷갈리지 않고 작성할 수 있다.",
            "두 정렬 배열을 제자리 병합할 때 왜 뒤에서부터 채우는지 설명할 수 있다.",
        ],
    },
    11: {
        "ch": 11,
        "code_label": "11장",
        "stage": "concept",
        "title_ko": "테스팅",
        "title_en": "Testing",
        "est_min": 15,
        "level": "★★☆ 개념·설계",
        "prereq": ["1~3장 기초 자료구조", "7장 객체지향 설계"],
        "prereq_chs": [1, 7],
        "summary": "코드를 잘 짜는 것만큼 중요한 '어떻게 검증할 것인가'를 다룹니다. 면접관이 테스트 질문을 할 때 체계적인 4축 프레임워크로 답하면 점수가 크게 올라갑니다.",
        "sections": [
            {
                "title": "1. 테스트 케이스 설계 4축 (면접 답변 공식)",
                "analogy": "자동차 출고 전에 ① 일반 도로 주행(정상) → ② 영하 30도/급경사(경계) → ③ 잘못된 연료 주입(오류) → ④ 10만km 연속 주행(부하) 4단계로 검사하는 것과 같아요.",
                "body": "무엇을 테스트하라고 물으면 즉흥적으로 말하지 말고 4가지 축으로 나눠 답하세요.\n"
                        "① 정상 동작(Normal/Happy Path): 일반적인 입력과 기대 결과.\n"
                        "② 극단·경계값(Edge/Boundary): 빈 값(None, '', []), 0, 음수, 최댓값(INT_MAX), 원소 1개, 중복.\n"
                        "③ 오류·비정상 입력(Invalid/Error): 잘못된 타입, 권한 없음, 네트워크 끊김, 타임아웃.\n"
                        "④ 성능·부하·동시성(Stress/Concurrency): 대용량 입력, 동시 요청 충돌, 메모리 누수.",
                "diagram": "테스트 피라미드:\n"
                           "        /\\        E2E 테스트 (적음 · 느림 · 전체 흐름)\n"
                           "       /  \\       통합 테스트 (중간 · 모듈/DB 연동)\n"
                           "      /____\\      단위 테스트 (많음 · 빠름 · 함수 하나)",
            },
            {
                "title": "2. 현실 사물(펜·엘리베이터) vs 소프트웨어 테스트",
                "body": "면접에서는 가끔 '볼펜을 테스트해 보라' 같은 문제가 나옵니다.\n"
                        "• 먼저 질문으로 대상을 좁힙니다: '누가 쓰나요? 어떤 환경(우주/물속/일반 사무실)인가요?'\n"
                        "• 그다음 기능(잘 써지는가) → 안전(잉크 독성) → 내구성(낙하·고온) → 사용성(그립감) 순으로 분류합니다.\n"
                        "• 소프트웨어에서는 블랙박스(내부 모르고 입출력만 검증)와 화이트박스(분기·경로 커버리지 검증)를 구분해 말합니다.",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "단위 테스트 (Unit)", "avg": "밀리초(ms)", "worst": "-", "note": "함수/클래스 단위, Mock 활용"},
            {"op": "통합 테스트 (Integration)", "avg": "초(s)", "worst": "-", "note": "API·DB·외부 모듈 연동 검증"},
            {"op": "부하 테스트 (Load/Stress)", "avg": "분(m)", "worst": "-", "note": "한계 트래픽·메모리 누수 탐지"},
        ],
        "patterns": [
            {
                "title": "경계값 우선 단위 테스트 체크 패턴",
                "when": "알고리즘 함수 작성 직후 스스로 버그를 검증할 때",
                "code": "def test_cases_template(fn):\n"
                        "    # 1) 경계값: 빈 입력, 원소 1개\n"
                        "    assert fn([]) == 0\n"
                        "    assert fn([5]) == 5\n"
                        "    # 2) 정상 + 음수/중복\n"
                        "    assert fn([-3, 0, 3, 3]) == 3\n"
                        "    # 3) 대규모/성능 확인\n"
                        "    assert fn(list(range(10_000))) == 9_999",
                "note": "면접 코딩 후 '이제 테스트 케이스를 직접 손으로 따라가 보겠습니다' 하고 빈 입력·1개·일반 순으로 짚으면 매우 좋은 인상을 줍니다.",
            },
        ],
        "pitfalls": [
            "정상 케이스만 떠올리고 None/빈 배열/오버플로 같은 경계값을 빠뜨리는 실수",
            "요구사항과 사용 대상을 먼저 묻지 않고 테스트 목록부터 읊는 습관",
            "우연히 통과하는 테스트(Flaky Test: 현재 시각·랜덤·네트워크에 의존)를 방치하는 경우",
        ],
        "checklist": [
            "테스트 4축(정상·경계·비정상·부하/동시성)으로 구조화해 답할 수 있다.",
            "단위 테스트와 통합 테스트, 블랙박스와 화이트박스의 차이를 설명할 수 있다.",
            "부호 있는 정수 오버플로나 무한 루프(예: `unsigned int i >= 0`) 버그를 찾아낼 수 있다.",
        ],
    },
    12: {
        "ch": 12,
        "code_label": "12장",
        "stage": "concept",
        "title_ko": "C와 C++ 핵심",
        "title_en": "C and C++",
        "est_min": 20,
        "level": "★★☆ 개념·설계",
        "prereq": ["1장 배열·문자열", "2장 연결 리스트", "7장 객체지향"],
        "prereq_chs": [1, 2, 7],
        "summary": "메모리를 직접 다루는 C/C++의 핵심 개념(포인터·참조·스택/힙·가상 함수·스마트 포인터·얕은/깊은 복사)을 면접 출제 포인트 중심으로 정리합니다.",
        "sections": [
            {
                "title": "1. 포인터(Pointer) vs 참조(Reference) & 메모리 영역",
                "analogy": "포인터는 '집 주소가 적힌 메모지(다른 집 주소로 고쳐 쓸 수 있음)', 참조는 '그 사람 자체의 별명(태어날 때부터 한 사람에게만 고정)'이에요.",
                "body": "• 포인터(`int* p`): 주소를 담는 변수. `nullptr` 가능, 가리키는 대상 변경 가능, 포인터 연산 가능.\n"
                        "• 참조(`int& r`): 기존 변수의 별명(Alias). 선언 시 반드시 초기화해야 하며, null 불가·재바인딩 불가.\n"
                        "• 스택(Stack): 지역 변수·함수 호출 프레임 저장. 빠르고 함수 종료 시 자동 해제.\n"
                        "• 힙(Heap): `new`/`malloc`으로 동적 할당. 크기가 크고 오래 유지되지만 직접 해제(`delete`/`free`) 안 하면 메모리 누수!",
                "diagram": "메모리 레이아웃 (높은 주소 -> 낮은 주소)\n"
                           "[ Stack ]  <- 지역 변수, 함수 프레임 (아래로 자람)\n"
                           "    ↓\n"
                           "    ↑\n"
                           "[ Heap  ]  <- new / malloc 동적 할당 (위로 자람)\n"
                           "[ Data  ]  <- 전역 / static 변수\n"
                           "[ Code  ]  <- 기계어 명령",
            },
            {
                "title": "2. 가상 함수(virtual)와 vtable · 가상 소멸자",
                "body": "부모 포인터(`Base* b = new Derived();`)로 메서드를 부를 때:\n"
                        "• 일반 함수: 컴파일 타임에 포인터 타입(`Base`) 기준으로 정적 바인딩.\n"
                        "• `virtual` 함수: 객체 내부 숨겨진 `vptr`이 클래스의 `vtable`(가상 함수 표)을 찾아가 런타임에 실제 타입(`Derived`) 함수를 호출(동적 바인딩).\n"
                        "• **가상 소멸자 필수**: 상속할 부모 클래스의 소멸자가 `virtual`이 아니면 `delete b;` 때 `Derived` 소멸자가 안 불려 리소스가 샙니다!",
                "diagram": None,
            },
            {
                "title": "3. 얕은 복사 vs 깊은 복사 & 스마트 포인터(RAII)",
                "body": "• 얕은 복사(Shallow Copy): 포인터 주소값만 복사 → 두 객체가 같은 힙 메모리를 가리켜 이중 해제(Double Free) 폭발!\n"
                        "• 깊은 복사(Deep Copy): 새 힙 메모리를 할당해 내용까지 복제.\n"
                        "• RAII와 스마트 포인터: 객체 수명과 자원 해제를 묶습니다. `unique_ptr`(단독 소유), `shared_ptr`(참조 카운트 공유), `weak_ptr`(순환 참조 방지).",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "스택 할당/해제", "avg": "O(1)", "worst": "O(1)", "note": "스택 포인터 이동 한 번"},
            {"op": "가상 함수 호출", "avg": "O(1)", "worst": "O(1)", "note": "vtable 간접 참조 1회 추가"},
            {"op": "shared_ptr 복사", "avg": "O(1)", "worst": "O(1)", "note": "원자적(atomic) 참조 카운트 증감"},
        ],
        "patterns": [
            {
                "title": "참조 카운트 기반 스마트 포인터 핵심 구조 (개념 코드)",
                "when": "스마트 포인터 내부 동작을 설명하거나 직접 구현하라고 할 때",
                "code": "// C++ 개념 의사코드 (소유권 공유 + 0이 되면 해제)\n"
                        "template <class T>\n"
                        "class SmartPtr {\n"
                        "    T* ptr; unsigned* ref_count;\n"
                        "public:\n"
                        "    explicit SmartPtr(T* p) : ptr(p), ref_count(new unsigned(1)) {}\n"
                        "    SmartPtr(const SmartPtr& other) : ptr(other.ptr), ref_count(other.ref_count) {\n"
                        "        ++(*ref_count);\n"
                        "    }\n"
                        "    ~SmartPtr() {\n"
                        "        if (--(*ref_count) == 0) { delete ptr; delete ref_count; }\n"
                        "    }\n"
                        "};",
                "note": "대입 연산자(`operator=`)에서는 자기 대입(`if (this == &other)`) 체크와 기존 참조 카운트 감소가 꼭 필요합니다.",
            },
        ],
        "pitfalls": [
            "부모 클래스 소멸자에 `virtual`을 빼먹어 자식 메모리 누수 발생",
            "`delete`와 `delete[]` 혼동, 또는 이미 해제된 댕글링 포인터(Dangling Pointer) 접근",
            "`shared_ptr`끼리 서로 가리켜 참조 카운트가 0이 안 되는 순환 참조(→ `weak_ptr`로 해결)",
            "`volatile` 키워드를 멀티스레드 동기화 도구로 착각하는 실수(컴파일러 최적화 방지용일 뿐 원자성/락 아님)",
        ],
        "checklist": [
            "포인터와 참조의 차이 3가지를 바로 말할 수 있다.",
            "가상 함수가 vtable을 통해 어떻게 동작하는지, 왜 가상 소멸자가 필요한지 설명할 수 있다.",
            "얕은 복사와 깊은 복사의 차이와 이중 해제 문제를 설명할 수 있다.",
        ],
    },
    13: {
        "ch": 13,
        "code_label": "13장",
        "stage": "concept",
        "title_ko": "자바(Java) 핵심",
        "title_en": "Java",
        "est_min": 18,
        "level": "★★☆ 개념·설계",
        "prereq": ["7장 객체지향 설계", "12장 C/C++ 비교"],
        "prereq_chs": [7, 12],
        "summary": "자바 면접의 단골 주제인 JVM·가비지 컬렉션·오버로딩 vs 오버라이딩·추상 클래스 vs 인터페이스·제네릭·람다/스트림을 한 번에 정리합니다.",
        "sections": [
            {
                "title": "1. 오버로딩 vs 오버라이딩 & final / finally / finalize",
                "analogy": "오버로딩은 '같은 이름의 메뉴판(재료가 다름: 김치찌개 소/대)', 오버라이딩은 '부모 레시피를 자식이 자기 스타일로 덮어쓰기'예요.",
                "body": "• 오버로딩(Overloading): 같은 클래스 안에서 **메서드 이름은 같고 매개변수(개수·타입)가 다름** (컴파일 타임 결정).\n"
                        "• 오버라이딩(Overriding): 자식 클래스가 부모 메서드를 **같은 시그니처로 재정의** (런타임 동적 바인딩).\n"
                        "• `final`: 변수(재할당 불가), 메서드(오버라이딩 불가), 클래스(상속 불가).\n"
                        "• `finally`: `try-catch`에서 예외 발생 여부와 무관하게 항상 실행(자원 정리).\n"
                        "• `finalize`: GC 직전 호출되던 옛 메서드(예측 불가라 Java 9+에서 deprecated).",
                "diagram": None,
            },
            {
                "title": "2. 추상 클래스 vs 인터페이스 & 컬렉션 비교",
                "body": "• 추상 클래스(`abstract class`): 공통 상태(필드)와 구현을 공유하는 'is-a' 관계, 단일 상속만 가능.\n"
                        "• 인터페이스(`interface`): 행동 규약('can-do') 정의, 다중 구현 가능(Java 8+ `default` 메서드 지원).\n"
                        "• `ArrayList` vs `LinkedList` vs `Vector`: ArrayList는 동적 배열(임의 접근 O(1), 비동기화), Vector는 동기화되어 느림(레거시), LinkedList는 이중 연결 리스트.\n"
                        "• `HashMap` vs `TreeMap`: HashMap은 해시 기반 O(1)(순서 없음), TreeMap은 레드-블랙 트리 기반 O(log N)(키 정렬 유지).",
                "diagram": None,
            },
            {
                "title": "3. 제네릭(Generics), 람다와 스트림, 그리고 메모리(GC)",
                "body": "• 제네릭은 컴파일 타임에 타입 안전성을 보장하고 런타임에는 타입 소거(Type Erasure)가 일어납니다.\n"
                        "• 람다 표현식(`x -> x * 2`)과 Stream API(`filter`, `map`, `reduce`)로 컬렉션 처리를 선언형으로 깔끔하게 씁니다.\n"
                        "• 자바 객체는 Heap에 생성되고 더 이상 도달 불가능(Unreachable)해지면 GC가 수거합니다. 단, 참조를 컬렉션에 계속 쥐고 있으면 GC가 못 치워 메모리 누수가 생깁니다.",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "ArrayList get(i) / add(끝)", "avg": "O(1)", "worst": "O(N) 리사이징", "note": "중간 삽입/삭제는 O(N)"},
            {"op": "HashMap get / put", "avg": "O(1)", "worst": "O(log N)", "note": "Java 8+ 충돌 많으면 트리로 변환"},
            {"op": "TreeMap get / put", "avg": "O(log N)", "worst": "O(log N)", "note": "키가 항상 정렬 상태 유지"},
        ],
        "patterns": [
            {
                "title": "자바 Stream filter → map → reduce 파이프라인",
                "when": "조건에 맞는 객체만 걸러 합계/변환을 한 줄로 표현할 때",
                "code": "// 특정 대륙(continent) 나라들의 인구 합계\n"
                        "int getPopulation(List<Country> countries, String continent) {\n"
                        "    return countries.stream()\n"
                        "        .filter(c -> continent.equals(c.getContinent()))\n"
                        "        .mapToInt(Country::getPopulation)\n"
                        "        .sum();\n"
                        "}",
                "note": "스트림은 지연 평가(Lazy Evaluation)라 최종 연산(`sum`, `collect`)을 부르기 전까지 실행되지 않습니다.",
            },
        ],
        "pitfalls": [
            "`private` 생성자가 있는 클래스는 상속할 수 없다는 점을 놓치는 경우",
            "`finally` 블록은 `return`이 있어도 실행되지만 `System.exit()`나 JVM 강제 종료 시에는 실행 안 됨",
            "`==`(참조 주소 비교)와 `.equals()`(내용 비교) 혼동, `equals()` 재정의 시 `hashCode()`도 함께 재정의해야 함",
        ],
        "checklist": [
            "오버로딩과 오버라이딩의 차이를 한 문장으로 구분할 수 있다.",
            "`final` / `finally` / `finalize`의 차이를 설명할 수 있다.",
            "`HashMap`과 `TreeMap`, `equals()`와 `hashCode()`의 관계를 설명할 수 있다.",
        ],
    },
    14: {
        "ch": 14,
        "code_label": "14장",
        "stage": "concept",
        "title_ko": "데이터베이스",
        "title_en": "Databases",
        "est_min": 22,
        "level": "★★☆ 개념·설계",
        "prereq": ["기초 2. Big-O", "4장 트리(B+Tree 인덱스)"],
        "prereq_chs": [0, 4],
        "summary": "SQL 실전 쿼리(JOIN·GROUP BY·HAVING)부터 스키마 정규화, B+Tree 인덱스, 트랜잭션 ACID까지 백엔드·데이터 직무 면접 필수 DB 이론을 정리합니다.",
        "sections": [
            {
                "title": "1. SQL JOIN 4종과 GROUP BY / HAVING",
                "analogy": "INNER JOIN은 '양쪽 명단에 다 있는 사람만', LEFT JOIN은 '왼쪽 반 학생 전원 출석부(숙제 안 낸 학생은 빈칸 NULL)'예요.",
                "body": "• `INNER JOIN`: 양쪽 테이블 모두 일치하는 행만 반환.\n"
                        "• `LEFT JOIN`: 왼쪽 테이블의 모든 행을 살리고, 오른쪽에 매칭이 없으면 `NULL`로 채움('주문 없는 고객 찾기' 단골!).\n"
                        "• `WHERE` vs `HAVING`: `WHERE`는 그룹화 **전** 개별 행 필터링, `HAVING`은 `GROUP BY` **후** 집계 결과(`COUNT(*) > 1`) 필터링.\n"
                        "• SQL 실행 순서 기억하기: `FROM → JOIN → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT`.",
                "diagram": "INNER JOIN:  ( A ∩ B )   양쪽 다 있는 것만\n"
                           "LEFT JOIN:   ( A     )   A는 전부 + B 매칭 없으면 NULL\n"
                           "FULL JOIN:   ( A ∪ B )   양쪽 전부",
            },
            {
                "title": "2. 정규화(Normalization) vs 비정규화(Denormalization)",
                "body": "• 정규화: 데이터 중복을 없애 삽입·수정·삭제 이상(Anomaly)을 막고 일관성을 지킵니다(1NF 원자값 → 2NF 부분 종속 제거 → 3NF 이행 종속 제거).\n"
                        "• 비정규화: 조인이 너무 많아 읽기 성능이 떨어질 때, 의도적으로 요약 컬럼(예: 게시글의 `comment_count`)이나 중복 컬럼을 두어 읽기 속도를 높입니다. 대신 쓰기 시 동기화 부담이 생깁니다.",
                "diagram": None,
            },
            {
                "title": "3. 인덱스(Index)와 트랜잭션 ACID",
                "body": "• 인덱스: 책 뒤 찾아보기처럼 B+Tree로 정렬된 색인을 만들어 조회를 O(N) 풀스캔 → O(log N)으로 줄입니다.\n"
                        "  단, INSERT/UPDATE/DELETE마다 인덱스도 갱신해야 하므로 쓰기가 느려지고 저장 공간을 더 씁니다. 카디널리티(고유값 비율)가 높은 컬럼에 거는 게 효과적입니다.\n"
                        "• ACID: 원자성(All or Nothing), 일관성(제약조건 유지), 격리성(동시 트랜잭션 간섭 차단), 지속성(커밋 후 영구 보존).",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "Full Table Scan (인덱스 없음)", "avg": "O(N)", "worst": "O(N)", "note": "모든 행을 순차 탐색"},
            {"op": "B+Tree 인덱스 탐색", "avg": "O(log N)", "worst": "O(log N)", "note": "범위 검색(`BETWEEN`, `ORDER BY`)에도 강함"},
            {"op": "해시 인덱스 동등(=) 탐색", "avg": "O(1)", "worst": "O(N)", "note": "범위 검색 불가"},
        ],
        "patterns": [
            {
                "title": "건수가 0인 항목까지 세기 (LEFT JOIN + COUNT(오른쪽컬럼))",
                "when": "건물별 빈 방 수, 학생별 수강 과목 수처럼 '0건'도 빠뜨리면 안 될 때",
                "code": "-- 주의: COUNT(*) 대신 COUNT(r.id)를 써야 NULL 행이 0으로 집계됨!\n"
                        "SELECT b.id, b.name, COUNT(r.id) AS open_requests\n"
                        "FROM buildings b\n"
                        "LEFT JOIN requests r\n"
                        "  ON r.building_id = b.id AND r.status = 'Open'\n"
                        "GROUP BY b.id, b.name\n"
                        "ORDER BY open_requests DESC;",
                "note": "오른쪽 테이블 필터 조건(`r.status = 'Open'`)을 `WHERE`에 쓰면 NULL 행이 날아가 `INNER JOIN`처럼 변합니다. 반드시 `ON` 절에 넣으세요!",
            },
            {
                "title": "2개 이상 보유한 대상 찾기 (GROUP BY + HAVING)",
                "when": "아파트를 2채 이상 임대한 세입자, 중복 이메일 찾기 등",
                "code": "SELECT t.id, t.name\n"
                        "FROM tenants t\n"
                        "JOIN apt_tenants at ON t.id = at.tenant_id\n"
                        "GROUP BY t.id, t.name\n"
                        "HAVING COUNT(*) > 1;",
                "note": "집계 조건은 `WHERE`가 아니라 `HAVING` 절에 씁니다.",
            },
        ],
        "pitfalls": [
            "`LEFT JOIN` 후 오른쪽 테이블 조건을 `WHERE` 절에 써서 NULL 행이 사라지는 실수",
            "`COUNT(*)`와 `COUNT(컬럼)`의 차이(NULL 포함 여부)를 놓쳐 0건이 1건으로 나오는 버그",
            "복합 인덱스 `(a, b)`에서 `b`만 단독 검색할 때는 인덱스를 못 탄다는 점(선두 컬럼 원칙)",
            "N:M 다대다 관계에서 중간 연결 테이블(Join Table)을 빼먹는 스키마 설계 실수",
        ],
        "checklist": [
            "`INNER JOIN`과 `LEFT JOIN`의 차이 및 `ON` vs `WHERE` 조건 위치 차이를 설명할 수 있다.",
            "정규화를 하는 이유와 언제 비정규화를 선택하는지 트레이드오프를 말할 수 있다.",
            "인덱스가 읽기를 빠르게 하는 원리와 쓰기 시 단점을 설명할 수 있다.",
        ],
    },
    15: {
        "ch": 15,
        "code_label": "15장",
        "stage": "concept",
        "title_ko": "스레드와 락",
        "title_en": "Threads and Locks",
        "est_min": 22,
        "level": "★★☆ 개념·설계",
        "prereq": ["3장 스택·큐", "14장 트랜잭션·락"],
        "prereq_chs": [3, 14],
        "summary": "여러 작업이 동시에 실행될 때 생기는 경쟁 조건, 데드락(교착 상태), 동기화 도구(뮤텍스·세마포어)를 명확히 정리합니다.",
        "sections": [
            {
                "title": "1. 프로세스 vs 스레드",
                "analogy": "프로세스는 '각자 독립된 집', 스레드는 '같은 집(힙 메모리 공유) 안에서 각자 자기 방(스택)을 쓰며 같이 일하는 가족들'이에요.",
                "body": "• 프로세스(Process): OS에서 독립된 메모리 공간(Code/Data/Heap/Stack)을 할당받아 실행되는 프로그램. 프로세스 간 통신(IPC)은 비용이 큽니다.\n"
                        "• 스레드(Thread): 한 프로세스 안에서 **Code·Data·Heap은 공유**하고 **Stack과 레지스터만 따로** 갖는 실행 흐름입니다. 생성·전환이 가볍지만, 공유 메모리를 동시에 건드리면 데이터가 망가집니다(Race Condition).",
                "diagram": "Process\n"
                           "+-----------------------------------+\n"
                           "|  공유: Code / Data / Heap         |\n"
                           "+-----------+-----------+-----------+\n"
                           "| Thread 1  | Thread 2  | Thread 3  |\n"
                           "| (Stack 1) | (Stack 2) | (Stack 3) |\n"
                           "+-----------+-----------+-----------+",
            },
            {
                "title": "2. 뮤텍스(Mutex) · 세마포어(Semaphore) · 조건 변수",
                "body": "• 임계 구역(Critical Section): 한 번에 한 스레드만 들어가야 안전한 공유 자원 접근 코드.\n"
                        "• 뮤텍스(Lock): 열쇠가 1개. 잠근 스레드만 풀 수 있습니다(상호 배제).\n"
                        "• 세마포어(Semaphore): 허가증(Permit)이 N개. 동시에 최대 N개 스레드 접근을 허용하거나, 한 스레드가 작업 완료 신호(`release`)를 다른 스레드(`acquire`)에 보낼 때 씁니다.\n"
                        "• 컨텍스트 스위칭(Context Switching): CPU가 실행 중인 스레드의 레지스터·스택 상태를 저장하고 다른 스레드로 갈아끼우는 비용.",
                "diagram": None,
            },
            {
                "title": "3. 교착 상태(Deadlock) 4가지 필요조건과 해결법",
                "body": "두 스레드가 서로 상대가 쥔 락을 영원히 기다리며 멈추는 현상입니다. 아래 4가지가 **모두** 성립할 때 발생하며, **하나만 깨면** 예방됩니다.\n"
                        "① 상호 배제(Mutual Exclusion): 자원은 한 번에 하나만 사용.\n"
                        "② 점유와 대기(Hold and Wait): 하나를 쥔 채 다른 자원을 기다림.\n"
                        "③ 비선점(No Preemption): 남의 자원을 강제로 못 뺏음.\n"
                        "④ 순환 대기(Circular Wait): A→B→A 원형으로 기다림.\n"
                        "★ 실전 1순위 해결책: **락 획득 순서를 전역적으로 고정**(예: 항상 번호 작은 락부터 획득 → 순환 대기 파괴!).",
                "diagram": "Deadlock (순환 대기):\n"
                           "Thread A --(보유)--> Lock 1\n"
                           "   |                   ^\n"
                           "(대기)               (대기)\n"
                           "   v                   |\n"
                           "Lock 2 <--(보유)-- Thread B",
            },
        ],
        "complexity": [
            {"op": "락 경합 없음", "avg": "수십 ns", "worst": "-", "note": "유저 공간 빠른 경로"},
            {"op": "컨텍스트 스위칭", "avg": "수 µs", "worst": "-", "note": "캐시 미스 비용까지 동반"},
            {"op": "파이썬 GIL", "avg": "-", "worst": "-", "note": "CPU 바운드는 multiprocessing, I/O 바운드는 threading/asyncio"},
        ],
        "patterns": [
            {
                "title": "락 순서 고정으로 데드락 예방 (식사하는 철학자 패턴)",
                "when": "두 개 이상의 락을 동시에 잡아야 할 때 (계좌 이체, 철학자 젓가락 등)",
                "code": "import threading\n\n"
                        "def transfer(acc_a, acc_b, amount):\n"
                        "    # id가 작은 락부터 항상 같은 순서로 획득 -> 순환 대기 불가!\n"
                        "    first, second = (acc_a, acc_b) if acc_a.id < acc_b.id else (acc_b, acc_a)\n"
                        "    with first.lock:\n"
                        "        with second.lock:\n"
                        "            acc_a.balance -= amount\n"
                        "            acc_b.balance += amount",
                "note": "`with lock:` 컨텍스트 매니저를 쓰면 예외가 나도 락이 자동으로 풀립니다.",
            },
            {
                "title": "세마포어로 실행 순서 강제하기 (A → B → C)",
                "when": "스레드들이 뒤섞여 시작해도 특정 메서드가 반드시 순서대로 실행돼야 할 때",
                "code": "import threading\n\n"
                        "class OrderedRun:\n"
                        "    def __init__(self):\n"
                        "        self.s1 = threading.Semaphore(0)\n"
                        "        self.s2 = threading.Semaphore(0)\n"
                        "    def first(self):  do_1(); self.s1.release()\n"
                        "    def second(self): self.s1.acquire(); do_2(); self.s2.release()\n"
                        "    def third(self):  self.s2.acquire(); do_3()",
                "note": "초깃값이 0인 세마포어는 `release()`가 불릴 때까지 `acquire()`가 대기하므로 순서 신호등으로 완벽합니다.",
            },
        ],
        "pitfalls": [
            "`x += 1` 한 줄이 원자적(Atomic)일 거라고 착각하는 실수(실제는 읽기→더하기→쓰기 3단계!)",
            "락을 잡은 채 예외가 발생해 `unlock`을 못 부르고 영원히 잠기는 실수(`with` / `try-finally` 필수)",
            "락 범위를 너무 넓게 잡아 멀티스레드의 병렬성 이점을 다 날려버리는 경우",
        ],
        "checklist": [
            "프로세스와 스레드가 무엇을 공유하고 무엇을 따로 갖는지 말할 수 있다.",
            "데드락의 4가지 필요조건과 '락 순서 고정'이 왜 데드락을 막는지 설명할 수 있다.",
            "뮤텍스와 세마포어의 차이를 설명할 수 있다.",
        ],
    },
    16: {
        "ch": 16,
        "code_label": "16장",
        "stage": "advanced",
        "title_ko": "실전 중급 패턴",
        "title_en": "Moderate",
        "est_min": 22,
        "level": "★★★ 실전",
        "prereq": ["1~3장 기초", "10장 정렬·탐색", "4장 트리·그래프", "8장 DP"],
        "prereq_chs": [1, 4, 8, 10],
        "summary": "유형이 미리 알려지지 않은 실전 중급 문제(26문제)를 푸는 사고 도구를 정리합니다. '브루트포스 → 병목 찾기 → 자료구조/정렬/수학으로 깎기(BUD 전략)'가 핵심입니다.",
        "sections": [
            {
                "title": "1. 막힐 때 꺼내는 BUD 최적화 3원칙",
                "analogy": "요리 시간을 줄이려면 ① 제일 오래 걸리는 찌개 끓이기(병목 B)부터 줄이고, ② 쓸데없는 동작(U)과 ③ 똑같은 재료 두 번 썰기(D)를 없애는 거예요.",
                "body": "먼저 가장 단순한 무식한 풀이(Brute Force)를 1분 안에 말한 뒤, 아래 3가지를 지워나갑니다.\n"
                        "• **B (Bottleneck · 병목)**: 전체 시간 복잡도를 잡아먹는 가장 느린 부분. 보통 '검색 O(N)'을 해시 O(1)이나 이진 탐색 O(log N)으로 바꿉니다.\n"
                        "• **U (Unnecessary Work · 불필요한 계산)**: 끝까지 안 봐도 되는 가지치기, 수식으로 바로 구할 수 있는 값.\n"
                        "• **D (Duplicated Work · 중복 계산)**: 같은 계산을 반복하면 해시 테이블/누적합(Prefix Sum)/DP로 미리 저장해 재사용합니다.",
                "diagram": "실전 사고 루프:\n"
                           "작은 예시 손으로 풀기 -> 브루트포스(O(N²)) -> BUD 체크 -> 자료구조 대입(해시/정렬/투포인터/힙) -> 경계값 검증",
            },
            {
                "title": "2. 중급 단골 패턴 4가지",
                "body": "• **누적합(Prefix Sum) + 해시**: 부분 배열의 합·차이 문제는 `prefix[j] - prefix[i]`로 O(N)에 해결.\n"
                        "• **정렬 + 투 포인터**: 두 배열의 최소 차이, 두 수의 합 쌍 찾기 → 정렬 후 양쪽 포인터를 좁히며 O(N log N).\n"
                        "• **라인 스위핑(Event Sorting)**: '가장 많은 사람이 살아 있던 연도', '겹치는 구간 합치기' → `(시작, +1)`, `(끝, -1)` 이벤트로 정렬해 한 번 훑기.\n"
                        "• **카데인 알고리즘(Kadane's Algorithm)**: 연속 부분 수열 최대 합을 O(N), O(1) 공간으로 계산.",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "정렬 + 투 포인터", "avg": "O(N log N)", "worst": "O(N log N)", "note": "O(N²) 쌍 비교를 단번에 절감"},
            {"op": "라인 스위핑 (구간 이벤트)", "avg": "O(N log N)", "worst": "O(N log N)", "note": "시간/연도 범위가 작으면 차분 배열 O(N+R)"},
            {"op": "카데인 (연속 최대 합)", "avg": "O(N)", "worst": "O(N)", "note": "공간 O(1)"},
        ],
        "patterns": [
            {
                "title": "라인 스위핑 (가장 많이 겹치는 시점 찾기)",
                "when": "생존 연도, 회의실 배정, 동시 접속자 최대 수 등 구간 겹침 문제",
                "code": "def max_overlap(intervals):  # [(start, end), ...]\n"
                        "    events = []\n"
                        "    for s, e in intervals:\n"
                        "        events.append((s, 1))\n"
                        "        events.append((e + 1, -1))   # 끝 연도 포함일 때 e+1\n"
                        "    events.sort()\n"
                        "    cur = best = best_t = 0\n"
                        "    for t, delta in events:\n"
                        "        cur += delta\n"
                        "        if cur > best:\n"
                        "            best, best_t = cur, t\n"
                        "    return best_t, best",
                "note": "같은 시점에 시작(+1)과 끝(-1)이 동시에 있을 때 문제 조건(끝 포함 여부)에 따라 정렬 순서를 꼭 확인하세요.",
            },
            {
                "title": "카데인 알고리즘 (연속 부분 배열 최대 합)",
                "when": "음수가 섞인 배열에서 연속 구간의 합을 최대화할 때",
                "code": "def max_subarray(nums):\n"
                        "    cur = best = nums[0]\n"
                        "    for x in nums[1:]:\n"
                        "        cur = max(x, cur + x)  # 이어갈지, 새로 시작할지\n"
                        "        best = max(best, cur)\n"
                        "    return best",
                "note": "배열 원소가 전부 음수일 때 0이 아니라 가장 큰 음수를 반환해야 하므로 `nums[0]`으로 초기화합니다.",
            },
        ],
        "pitfalls": [
            "예시가 너무 작거나 특수한 경우(정렬된 배열, 대칭 트리 등)만 그려서 일반 규칙을 놓치는 실수",
            "문자열 파싱·영어 숫자 변환·체스판 판별 같은 구현 문제에서 헬퍼 함수를 안 쪼개고 한 함수에 몰아쓰다 꼬이는 실수",
            "기하/선분 교차 문제에서 수직선(기울기 무한대)이나 평행·겹침 케이스를 누락하는 경우",
        ],
        "checklist": [
            "문제 유형이 안 보일 때 브루트포스 → BUD(병목·불필요·중복) 순으로 접근할 수 있다.",
            "구간 겹침 문제를 이벤트 정렬(라인 스위핑)로 바꿀 수 있다.",
            "복잡한 구현 문제를 역할별 작은 헬퍼 함수로 쪼개 작성할 수 있다.",
        ],
    },
    17: {
        "ch": 17,
        "code_label": "17장",
        "stage": "advanced",
        "title_ko": "실전 고급 패턴",
        "title_en": "Hard",
        "est_min": 25,
        "level": "★★★ 실전",
        "prereq": ["16장 실전 중급", "4장 트리·그래프", "8장 DP"],
        "prereq_chs": [4, 8, 16],
        "summary": "고급 알고리즘(26문제)에서 자주 등장하는 트라이(Trie), 힙 Top-K, 랜덤 샘플링(저수지 표집), 양방향 BFS, 대용량 외부 처리 패턴을 한 번에 정리합니다.",
        "sections": [
            {
                "title": "1. 문자열 다중 검색의 왕: 트라이(Trie)",
                "analogy": "트라이는 '휴대폰 검색창 자동완성 나무'예요. c → a를 치는 순간 cat, car, card가 같은 가지 아래 모여 있어 즉시 찾아냅니다.",
                "body": "사전 속 수많은 단어에서 접두사(Prefix)나 여러 패턴을 동시에 찾을 때 씁니다. 각 노드가 문자 하나를 담고, 단어 끝 표시(`end=True`)를 둡니다.\n"
                        "긴 문서에서 짧은 단어 여러 개 찾기, 자동완성, 가장 긴 합성어 찾기 문제의 핵심 열쇠입니다.",
                "diagram": "Trie ({'cat', 'car', 'dog'}):\n"
                           "       (root)\n"
                           "       /    \\\n"
                           "      c      d\n"
                           "      |      |\n"
                           "      a      o\n"
                           "     / \\     |\n"
                           "   t*   r*   g*   (* = 단어 끝)",
            },
            {
                "title": "2. 스트리밍·랜덤·Top-K 패턴",
                "body": "• **실시간 중앙값(Two Heaps)**: 왼쪽 최대 힙(작은 절반) + 오른쪽 최소 힙(큰 절반)의 크기 차이를 1 이하로 유지 → 삽입 O(log N), 중앙값 조회 O(1)!\n"
                        "• **Top-K(Smallest/Largest K)**: 크기 K짜리 힙을 유지하면 O(N log K), 퀵셀렉트(Quickselect)를 쓰면 평균 O(N).\n"
                        "• **피셔-예이츠 셔플 & 저수지 표집(Reservoir Sampling)**: 길이를 모르는 무한 스트림에서 모든 원소가 동일한 확률 K/N으로 뽑히게 하는 마법 같은 O(N) 알고리즘.",
                "diagram": None,
            },
            {
                "title": "3. 그래프 심화: 양방향 BFS & 유니온 파인드(DSU)",
                "body": "• **양방향 BFS**: 단어 변환(Word Transformer)처럼 시작과 끝을 모두 알 때 양쪽에서 동시에 BFS를 펼치면 탐색량이 O(b^d) → O(b^(d/2))로 극적으로 줄어듭니다.\n"
                        "• **유니온 파인드(Disjoint Set Union)**: 같은 이름/동의어 묶기, 네트워크 연결성 판단을 경로 압축 + 랭크 합치기로 거의 O(1)(α(N))에 처리합니다.",
                "diagram": None,
            },
        ],
        "complexity": [
            {"op": "트라이(Trie) 삽입/탐색", "avg": "O(L)", "worst": "O(L)", "note": "L = 단어 길이 (단어 개수 N과 무관!)"},
            {"op": "Two Heaps 중앙값 삽입/조회", "avg": "O(log N) / O(1)", "worst": "O(log N) / O(1)", "note": "실시간 스트림 중앙값"},
            {"op": "유니온 파인드 find/union", "avg": "O(α(N)) ≈ O(1)", "worst": "O(log N)", "note": "경로 압축 적용 시"},
            {"op": "퀵셀렉트 (K번째 작은 수)", "avg": "O(N)", "worst": "O(N²)", "note": "랜덤 피벗으로 최악 회피"},
        ],
        "patterns": [
            {
                "title": "유니온 파인드(DSU) 템플릿 (동의어·그룹 합치기)",
                "when": "전달 관계(A=B, B=C ⇒ A=C)로 원소들을 그룹으로 묶을 때",
                "code": "class DSU:\n"
                        "    def __init__(self):\n"
                        "        self.parent = {}\n"
                        "    def find(self, x):\n"
                        "        self.parent.setdefault(x, x)\n"
                        "        if self.parent[x] != x:\n"
                        "            self.parent[x] = self.find(self.parent[x])  # 경로 압축\n"
                        "        return self.parent[x]\n"
                        "    def union(self, a, b):\n"
                        "        ra, rb = self.find(a), self.find(b)\n"
                        "        if ra != rb:\n"
                        "            self.parent[rb] = ra",
                "note": "같은 이름(Baby Names) 빈도 합산 문제처럼 문자열 키에도 그대로 쓸 수 있습니다.",
            },
            {
                "title": "트라이(Trie) + 피셔-예이츠 셔플 템플릿",
                "when": "다중 접두사 검색 또는 공정한 카드 섞기/샘플링",
                "code": "import random\n\n"
                        "def build_trie(words):\n"
                        "    root = {}\n"
                        "    for w in words:\n"
                        "        cur = root\n"
                        "        for ch in w:\n"
                        "            cur = cur.setdefault(ch, {})\n"
                        "        cur['#'] = True\n"
                        "    return root\n\n"
                        "def shuffle_fair(arr):\n"
                        "    for i in range(len(arr) - 1, 0, -1):\n"
                        "        j = random.randint(0, i)   # 0..i 중 균등 선택\n"
                        "        arr[i], arr[j] = arr[j], arr[i]\n"
                        "    return arr",
                "note": "셔플에서 `random.randint(0, n-1)`을 매번 돌리면 N^N이 N!로 안 나누어져 편향이 생깁니다. 반드시 `0..i` 범위로 줄여야 공정합니다.",
            },
        ],
        "pitfalls": [
            "셔플/샘플링에서 모든 경우의 확률이 정확히 1/N! 또는 K/N인지 수학적 귀납법으로 검증하지 않는 실수",
            "고급 문제를 처음부터 완벽한 O(N)으로 풀려다 막히는 실수 → 먼저 O(N²)나 단순 버전을 잡은 뒤 핵심 자료구조(Trie/Heap/DSU)를 끼워 넣으세요",
            "2D 히스토그램·최대 부분 행렬 문제에서 1D 문제(스택·카데인)로 차원 축소하는 아이디어를 놓치는 경우",
        ],
        "checklist": [
            "트라이(Trie)가 해시 테이블보다 유리한 상황(접두사 검색·다중 패턴 매칭)을 설명할 수 있다.",
            "최대 힙과 최소 힙 두 개로 실시간 중앙값을 O(log N)에 유지하는 원리를 설명할 수 있다.",
            "피셔-예이츠 셔플과 유니온 파인드(경로 압축)를 안 보고 작성할 수 있다.",
        ],
    },
}
