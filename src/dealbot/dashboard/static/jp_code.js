/* 취준 코딩 — 0~17장 이론 교재(0원) + 책 원문 연동 · CtCI 189문제 완주 코스 · 난이도별 커리큘럼 로드맵 · 6단계 사다리 · 코드/자기 채점.
   책 글은 이 파일에 없다 (로그인 아래 API 로만 · no-store). */
(function () {
  'use strict';
  var JP = window.JP, h = JP.h;
  var VIEW_TAB = 'today'; // 'today' | 'theory' | 'roadmap'
  var ROADMAP_SORT = 'stage'; // 'stage' | 'book' | 'stuck'
  var REV_STEP = { 1: '1차(1일)', 2: '2차(3일)', 3: '3차(7일)', 4: '최종(21일)' };

  function pre(t) { return h('pre', { cls: 'jp-pre', text: t || '' }); }
  function para(t) { return h('div', { cls: 'jp-text', text: t || '' }); }

  JP.reg('code', function (box, arg) {
    var a = arg ? decodeURIComponent(arg) : '';
    if (a === 'theory') { VIEW_TAB = 'theory'; home(box); return; }
    var m = /^theory\/(-?\d{1,2})$/.exec(a);
    if (m) { theoryChapter(box, parseInt(m[1], 10)); return; }
    if (a) { question(box, a); return; }
    home(box);
  });

  function home(box) {
    JP.busy(box);
    JP.api('code/today').then(function (d) {
      box.textContent = '';
      if (!d.ready) {
        box.appendChild(JP.card('코딩 학습', h('p', { cls: 'jp-sub', text: d.text }),
          JP.link('기초 1 · 파이썬 쌩기초부터 공부하기 →', '#/code/theory/-1', 'jp-btn sm')));
        return;
      }
      var q = d.quota || {};
      var tp = d.theory_progress || { done: 0, total: 19, pct: 0 };
      var pct = Number(q.pct || 0);
      var todayDone = Number(q.today_done || 0);
      var perDay = Number(q.per_day || 2);
      var streak = Number(q.streak || 0);
      var estDays = Number(q.est_days || 0);
      var courseDays = Number(q.course_days || 0);
      var chs = d.chapters || [];
      var stuckTotal = chs.reduce(function (s, c) { return s + (c.stuck || 0); }, 0);

      // 1) 상단 완주 코스 히어로 카드
      var hero = h('section', { cls: 'card jp-card hero' },
        h('div', { cls: 'jp-prog-head' },
          h('div', null,
            h('span', { cls: 'jp-stat-l', text: '코딩 면접 완주 코스' }),
            h('div', { cls: 'jp-prog-big', text: pct.toFixed(1).replace(/\.0$/, '') + '%' })),
          h('div', { style: 'text-align:right' },
            h('div', { style: 'font-weight:700;font-size:15px', text: (q.solved || 0) + ' / ' + (q.total || 0) + ' 문제' }),
            h('div', { cls: 'jp-sub', text: '이론 ' + tp.done + '/' + tp.total + '장 · 남은 ' + (q.remain || 0) + '문제' }))),
        JP.prog(pct, pct >= 100 ? 'gr' : ''),
        h('div', { cls: 'jp-stats c4' },
          JP.stat('과정 기간', courseDays ? '약 ' + courseDays + '일 과정' : '-', q.finish_by ? '목표 ~' + q.finish_by + ' (' + (q.weeks || 0) + '주)' : '', null, ''),
          JP.stat('남은 완주', estDays ? '약 ' + estDays + '일' : '완주!', '하루 ' + perDay + '문제 기준', null, estDays ? '' : 'gr'),
          JP.stat('오늘 / 이번 주', todayDone + '/' + perDay, '이번 주 ' + (q.week_done || 0) + '/' + (q.per_week || 0), null, todayDone >= perDay ? 'gr' : 'ac'),
          JP.stat('연속 학습', streak ? streak + '일 연속' : '0일', streak ? '페이스 유지 중!' : '오늘 1문제부터 시작', null, streak >= 3 ? 'gr' : '')));

      if (d.sandbox && !d.sandbox.strong) {
        hero.appendChild(h('p', { cls: 'jp-warn', text: d.sandbox.mode === 'rlimit'
          ? '코드 실행 격리가 시험 설정(rlimit) 상태예요.'
          : '서버 자동 채점이 잠시 꺼져 있어, 문제 아래 "풀었음 / 막힘" 자기 채점으로 기록할 수 있어요.' }));
      }
      box.appendChild(hero);

      // 커리큘럼 안내 (접이식)
      box.appendChild(h('details', { cls: 'card jp-card soft' },
        h('summary', { text: '선이수 순서대로 차근차근 공부하는 법' }),
        h('div', { cls: 'jp-sub', style: 'margin-top:8px' },
          h('div', { cls: 'jp-item', text: '0단계 쌩기초(0원): 파이썬 문법 복습(기초 1) → Big-O 시간·공간 복잡도(기초 2)를 먼저 복습해요.' }),
          h('div', { cls: 'jp-item', text: '1단계 기초 자료구조: 1장 배열·문자열 → 2장 연결 리스트 → 3장 스택·큐 순으로 뼈대를 세워요.' }),
          h('div', { cls: 'jp-item', text: '2단계 핵심 알고리즘: 10장 정렬·이진탐색 → 4장 트리·그래프 → 8장 재귀·DP → 5장 비트 연산으로 선이수대로 이어져요.' }),
          h('div', { cls: 'jp-item', text: '3~4단계 CS·설계 & 실전: 기초를 익힌 뒤 선이수가 끝난 개념 장만 수·토에 섞이고, 마지막 16·17장 실전으로 마무리해요.' }))));

      // 2) 오늘 학습 / 이론 교재 / 전체 커리큘럼 3단 전환
      var viewWrap = h('div');
      var viewSeg = h('div', { cls: 'jp-seg' });
      var bToday = h('button', { type: 'button', text: '오늘 학습 (' + ((d.reviews || []).length + (d.new || []).length) + ')', onclick: function () { VIEW_TAB = 'today'; drawSub(); } });
      var bTheory = h('button', { type: 'button', text: '이론 교재 (' + tp.done + '/' + tp.total + ')', onclick: function () { VIEW_TAB = 'theory'; drawSub(); } });
      var bMap = h('button', { type: 'button', text: '커리큘럼 (' + chs.length + '장)', onclick: function () { VIEW_TAB = 'roadmap'; drawSub(); } });
      viewSeg.appendChild(bToday);
      viewSeg.appendChild(bTheory);
      viewSeg.appendChild(bMap);
      box.appendChild(viewSeg);
      box.appendChild(viewWrap);

      function drawSub() {
        bToday.setAttribute('aria-pressed', VIEW_TAB === 'today' ? 'true' : 'false');
        bTheory.setAttribute('aria-pressed', VIEW_TAB === 'theory' ? 'true' : 'false');
        bMap.setAttribute('aria-pressed', VIEW_TAB === 'roadmap' ? 'true' : 'false');
        viewWrap.textContent = '';
        if (VIEW_TAB === 'today') drawToday(viewWrap, d, todayDone, perDay);
        else if (VIEW_TAB === 'theory') drawTheoryList(viewWrap);
        else drawRoadmap(viewWrap, d, stuckTotal);
      }
      drawSub();
    }, function (e) { JP.busy(box, e.message); });
  }

  function drawToday(wrap, d, todayDone, perDay) {
    if (todayDone >= perDay) {
      wrap.appendChild(h('div', { cls: 'jp-ok-banner', text: '오늘 목표(' + perDay + '문제)를 이미 달성했어요! 복습을 챙기거나 다음 장 이론을 미리 읽어보세요.' }));
    }

    // 0) 오늘 문제 풀기 전 "이론 먼저 공부하기" 자동 가이드 (선이수 순서: 기초1 -> 기초2 -> 오늘 문제 장)
    var preTheories = [];
    if (!d.theory_python_done) {
      preTheories.push({ ch: -1, badge: '기초 1 · 필수', title: '파이썬 코딩 테스트 쌩기초 복습', note: '오랜만에 시작할 때 문법·자료형·deque·heapq 빠르게 복습 (약 25분)' });
    }
    if (!d.theory_zero_done) {
      preTheories.push({ ch: 0, badge: '기초 2 · 필수', title: 'Big-O 시간·공간 복잡도 완전 입문', note: '내 코드가 빠른지 느린지 읽는 눈 기르기 (약 20분)' });
    }
    var seenCh = {};
    (d.new || []).forEach(function (r) {
      if (!r.theory_done && !seenCh[r.ch]) {
        seenCh[r.ch] = true;
        preTheories.push({ ch: r.ch, badge: r.ch + '장 이론', title: r.ch + '장. ' + (r.ch_title_ko || r.ch_title || ''), note: '오늘 추천 문제(' + r.qid + ') 풀기 전 원리·비유·패턴 익히기' });
      }
    });
    if (preTheories.length) {
      var tHead = h('h2', { cls: 'jp-h' }, h('span', { text: '문제 풀기 전 · 순서대로 이론 먼저 보기' }), JP.tag('0원 무료 교재', 'on'));
      wrap.appendChild(JP.card(tHead,
        h('p', { cls: 'jp-lead', text: '선이수 순서대로 아직 안 본 기초·장 이론을 골라 두었어요. 위에서부터 차례대로 보고 문제를 풀면 훨씬 쉬워요.' }),
        preTheories.slice(0, 3).map(function (t) {
          return h('a', { cls: 'jp-tcard ac', href: '#/code/theory/' + t.ch },
            h('div', { cls: 'jp-qcard-body' },
              h('div', { cls: 'jp-row', style: 'margin:0' }, JP.tag(t.badge, 'ac')),
              h('div', { cls: 'jp-qcard-t', text: t.title }),
              h('div', { cls: 'jp-sub', text: t.note })),
            h('span', { cls: 'jp-btn sm', text: '교재 열기 →' }));
        })));
    }

    // 1) 복습 대기 문제 (우선!)
    var revs = d.reviews || [];
    if (revs.length) {
      var rHead = h('h2', { cls: 'jp-h' }, h('span', { text: '오늘 복습할 문제 (먼저 추천)' }), JP.tag(revs.length + '문제', 'warn'));
      wrap.appendChild(JP.card(rHead,
        h('p', { cls: 'jp-lead', text: '기억이 흐려지기 전에 한 번 더 풀어보세요. 힌트 없이 풀면 다음 복습 간격으로 넘어가요.' }),
        revs.map(function (r) {
          return h('a', { cls: 'jp-qcard rev', href: '#/code/' + encodeURIComponent(r.qid) },
            h('div', { cls: 'jp-qcard-body' },
              h('div', { cls: 'jp-row', style: 'margin:0' },
                JP.tag(REV_STEP[r.n] || (r.n + '차 복습'), 'warn'),
                r.ch_title_ko ? JP.tag(r.ch + '장 ' + r.ch_title_ko) : null,
                h('span', { cls: 'jp-sub', text: '예정 ' + r.due })),
              h('div', { cls: 'jp-qcard-t', text: r.qid + ' ' + r.title })),
            h('span', { cls: 'jp-btn sm', text: '복습 →' }));
        })));
    }

    // 2) 오늘의 추천 새 문제
    var news = d.new || [];
    var nHead = h('h2', { cls: 'jp-h' }, h('span', { text: '오늘의 추천 문제 (선이수 순서)' }), JP.tag('하루 ' + perDay + '문제 목표', 'ac'));
    if (news.length) {
      wrap.appendChild(JP.card(nHead,
        h('p', { cls: 'jp-lead', text: '선이수 순서대로 기초부터 차근차근 골라 놓았어요. 이론을 본 뒤 위에서부터 하나씩 시작하세요.' }),
        news.map(function (r, idx) {
          return h('a', { cls: 'jp-qcard', href: '#/code/' + encodeURIComponent(r.qid) },
            h('div', { cls: 'jp-qcard-body' },
              h('div', { cls: 'jp-row', style: 'margin:0' },
                JP.tag('추천 #' + (idx + 1), 'ac'),
                r.level ? JP.tag(r.level) : null,
                JP.tag(r.kind === 'code' ? '코드 풀이' : '개념 설명', r.kind === 'code' ? '' : 'warn'),
                r.theory_done ? JP.tag('이론 완료 ✓', 'on') : JP.tag('이론 미학습')),
              h('div', { cls: 'jp-qcard-t', text: r.qid + ' ' + r.title }),
              h('div', { cls: 'jp-sub', text: r.ch + '장 · ' + (r.ch_title_ko || r.ch_title || '') })),
            h('span', { cls: 'jp-btn sm', text: '풀기 →' }));
        })));
    } else {
      wrap.appendChild(JP.card(nHead, h('p', { cls: 'jp-ok-banner', text: '모든 문제를 다 풀었어요!' })));
    }

    // 3) 단계별 진도 요약
    var stages = d.stages || [];
    var chMap = {};
    (d.chapters || []).forEach(function (c) { chMap[c.ch] = c; });
    if (stages.length) {
      wrap.appendChild(JP.card('단계별 문제 진도', stages.map(function (st) {
        var tot = 0, sol = 0;
        st.chapters.forEach(function (num) { var c = chMap[num]; if (c) { tot += c.n; sol += c.solved; } });
        return JP.bar(sol, tot, st.label);
      }), h('p', { cls: 'jp-sub', text: '기초 1부터 17장까지 전체 이론을 보려면 위 "이론 교재" 탭을 눌러주세요.' })));
    }
  }

  // ── 이론 교재 목록 (0단계 쌩기초 ~ 4단계 실전 · 19장) ──
  function drawTheoryList(wrap) {
    JP.busy(wrap);
    JP.api('code/theory').then(function (d) {
      wrap.textContent = '';
      var p = d.progress || { done: 0, total: 19, pct: 0 };
      wrap.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '코딩 면접 완전 교재 (선이수 5단계 · 19장)' }), JP.tag(p.done + '/' + p.total + '장 (' + p.pct + '%)', p.pct === 100 ? 'on' : 'ac')),
        JP.prog(p.pct, p.pct === 100 ? 'gr' : ''),
        h('p', { cls: 'jp-sub', text: '완전 쌩기초(파이썬·Big-O)부터 실전 고급까지 위에서 아래로 선이수 순서대로 정리했어요. 쉬운 비유·그림·손풀이 예시·파이썬 패턴까지 전부 0원 무료예요.' })));

      var byCh = {};
      (d.chapters || []).forEach(function (c) { byCh[c.ch] = c; });

      (d.stages || []).forEach(function (st) {
        var list = st.chapters.map(function (num) { return byCh[num]; }).filter(Boolean);
        var doneN = list.filter(function (c) { return c.done; }).length;
        wrap.appendChild(h('div', { cls: 'jp-stage-h' },
          h('div', { cls: 'jp-stage-t' },
            h('span', { text: st.label }),
            JP.tag(st.level, st.key === 'warmup' ? 'on' : st.key === 'advanced' ? 'warn' : 'ac'),
            JP.tag(doneN + '/' + list.length + ' 완료', doneN === list.length ? 'on' : '')),
          h('p', { cls: 'jp-sub', text: st.desc })));

        list.forEach(function (c) {
          wrap.appendChild(h('a', { cls: 'jp-tcard' + (c.done ? ' done' : ''), href: '#/code/theory/' + c.ch },
            h('div', { cls: 'jp-qcard-body' },
              h('div', { cls: 'jp-row', style: 'margin:0' },
                JP.tag('Step ' + c.step_no, 'ac'),
                JP.tag('약 ' + c.est_min + '분'),
                c.done ? JP.tag('✓ 이론 완료', 'on') : (c.prereq_ok ? JP.tag('지금 바로 학습 가능', 'on') : JP.tag('앞 장 먼저 추천', 'warn')),
                c.has_book ? JP.tag('책 원문 포함') : null),
              h('div', { cls: 'jp-qcard-t', text: c.code_label + '. ' + c.title_ko }),
              h('div', { cls: 'jp-sub', text: c.summary })),
            h('span', { cls: 'jp-btn sm ' + (c.done ? 'ghost' : ''), text: c.done ? '복습' : '공부 →' })));
        });
      });
    }, function (e) { JP.busy(wrap, e.message); });
  }

  // ── 개별 장 이론 교재 화면 (#/code/theory/<ch>) ──
  function theoryChapter(box, ch) {
    JP.ctx = 'theory:' + ch;
    JP.busy(box);
    JP.api('code/theory/' + ch).then(function (d) {
      box.textContent = '';

      // 상단 이동 바
      box.appendChild(h('div', { cls: 'jp-between', style: 'margin:4px 0 8px' },
        JP.link('← 이론 교재 목록', '#/code/theory', 'jp-btn ghost sm'),
        h('div', { cls: 'jp-row', style: 'margin:0;gap:6px' },
          d.prev_ch !== null && d.prev_ch !== undefined ? JP.link('← 이전 장', '#/code/theory/' + d.prev_ch, 'jp-btn ghost sm') : null,
          d.next_ch !== null && d.next_ch !== undefined ? JP.link('다음 장 →', '#/code/theory/' + d.next_ch, 'jp-btn ghost sm') : null)));

      function doneBtn(full) {
        return JP.btn(d.done ? '✓ 이론 공부 완료됨 (취소)' : '✓ 이 장 이론 완료 표시', function () {
          JP.api('code/theory/done', { ch: d.ch, done: !d.done }).then(function (r) {
            JP.toast(r.done ? d.code_label + ' 이론 완료로 기록했어요!' : '완료 표시를 풀었어요');
            theoryChapter(box, ch);
          }, JP.fail);
        }, (d.done ? 'on' : '') + (full ? ' full' : ' sm'));
      }

      // 헤더 카드 + 선수 과목 클릭 칩
      var preBar = (d.prereq_items && d.prereq_items.length)
        ? h('div', { cls: 'jp-prereq-row' },
            h('span', { cls: 'jp-sub', text: '선수 과목:' }),
            d.prereq_items.map(function (p) {
              return h('a', { cls: 'jp-prereq-chip ' + (p.done ? 'done' : 'need'), href: '#/code/theory/' + p.ch,
                text: (p.done ? '✓ ' : '먼저 보기 · ') + p.label });
            }))
        : null;

      box.appendChild(h('section', { cls: 'card jp-card hero' },
        h('div', { cls: 'jp-row', style: 'margin:0 0 6px' },
          JP.tag('Step ' + (d.step_no || '') + '/' + (d.total_chapters || 19), 'ac'),
          JP.tag(d.stage_label || d.level),
          JP.tag('약 ' + d.est_min + '분'),
          JP.tag('0원 무료', 'on'),
          d.done ? JP.tag('✓ 완료', 'on') : JP.tag('미학습')),
        h('h2', { cls: 'jp-h', style: 'font-size:19px;margin:4px 0', text: d.code_label + '. ' + d.title_ko }),
        h('div', { cls: 'jp-sub', text: d.title_en }),
        preBar,
        h('p', { cls: 'jp-text', text: d.summary }),
        h('div', { cls: 'jp-row' },
          doneBtn(false),
          d.first_qid ? JP.link('이 장 문제 풀기 (' + d.first_qid + ') →', '#/code/' + encodeURIComponent(d.first_qid), 'jp-btn ghost sm') : null)));

      // 목차 점프 칩
      var jumps = [['① 쉬운 원리', 'th-sec'], ['② 복잡도 표', 'th-cmp'], ['③ 파이썬 패턴', 'th-pat'], ['④ 단골 함정', 'th-pit'], ['⑤ 자가 점검', 'th-chk']];
      if (d.ch >= 0) jumps.push(['⑥ 책 원문', 'th-book']);
      box.appendChild(h('div', { cls: 'jp-steps' }, jumps.map(function (j, idx) {
        return h('button', { type: 'button', cls: 'jp-step' + (idx === 0 ? ' on' : ''), text: j[0], onclick: function () {
          var el = document.getElementById(j[1]);
          if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } });
      })));

      // ① 핵심 원리 (비유 박스 + 상세 설명 + 도식 + 손풀이 예시 트레이스)
      var secWrap = h('div', { id: 'th-sec' });
      (d.sections || []).forEach(function (s) {
        secWrap.appendChild(JP.card(s.title,
          s.analogy ? h('div', { cls: 'jp-analogy' }, h('b', { text: '한눈에 비유 · ' }), s.analogy) : null,
          para(s.body),
          s.diagram ? pre(s.diagram) : null,
          s.walkthrough ? h('div', { cls: 'jp-trace' }, h('span', { cls: 'jp-trace-h', text: '예시 한 줄씩 따라가기' }), s.walkthrough) : null));
      });
      box.appendChild(secWrap);

      // ② 시간·공간 복잡도 치트시트 표
      if (d.complexity && d.complexity.length) {
        var tbody = h('tbody', null, d.complexity.map(function (r) {
          return h('tr', null, h('td', { text: r.op }), h('td', { text: r.avg }), h('td', { text: r.worst }), h('td', { text: r.note }));
        }));
        var tbl = h('div', { cls: 'jp-table-wrap' },
          h('table', { cls: 'jp-ctable' },
            h('thead', null, h('tr', null, h('th', { text: '연산 / 유형' }), h('th', { text: '평균 / 기준' }), h('th', { text: '최악' }), h('th', { text: '포인트' }))),
            tbody));
        var cCard = JP.card('② 시간·공간 복잡도 치트시트', tbl);
        cCard.id = 'th-cmp';
        box.appendChild(cCard);
      }

      // ③ 파이썬 실전 템플릿 패턴
      if (d.patterns && d.patterns.length) {
        var pCard = JP.card('③ 파이썬 실전 구현 패턴 (복사해서 바로 쓰기)', d.patterns.map(function (p) {
          return h('div', { cls: 'jp-item' },
            h('div', { cls: 'jp-between' }, h('b', { text: p.title }), JP.btn('코드 복사', function () { JP.copy(p.code); }, 'ghost sm')),
            h('div', { cls: 'jp-sub', text: '언제 쓰나요: ' + p.when }),
            pre(p.code),
            p.note ? h('p', { cls: 'jp-sub', text: '핵심 팁: ' + p.note }) : null);
        }));
        pCard.id = 'th-pat';
        box.appendChild(pCard);
      }

      // ④ 면접 단골 함정 & 실수
      if (d.pitfalls && d.pitfalls.length) {
        var pitCard = JP.card('④ 면접 단골 함정 · 자주 하는 실수', d.pitfalls.map(function (t, i) {
          return h('div', { cls: 'jp-pitfall', text: (i + 1) + '. ' + t });
        }));
        pitCard.id = 'th-pit';
        box.appendChild(pitCard);
      }

      // ⑤ 문제 풀기 전 자가 점검
      if (d.checklist && d.checklist.length) {
        var chkKey = 'jp-th-chk:' + d.ch;
        var savedChk = {};
        try { savedChk = JSON.parse(localStorage.getItem(chkKey) || '{}'); } catch (e) { savedChk = {}; }
        var chkCard = JP.card('⑤ 넘어가기 전 자가 점검',
          h('p', { cls: 'jp-sub', text: '아래 항목을 스스로 말로 설명할 수 있으면 다음 단계로 넘어갈 준비 끝!' }),
          h('ul', { cls: 'jp-selfchk' }, d.checklist.map(function (t, i) {
            var cb = h('input', { type: 'checkbox', checked: !!savedChk[i], onchange: function () {
              savedChk[i] = cb.checked;
              localStorage.setItem(chkKey, JSON.stringify(savedChk));
            } });
            return h('li', null, h('label', null, cb, h('span', { text: t })));
          })));
        chkCard.id = 'th-chk';
        box.appendChild(chkCard);
      }

      // ⑥ 책 앞부분 원문 이론 (0~17장 · 서버 추출 시 자동 연동)
      if (d.ch >= 0) {
        var bk = d.book_excerpt;
        var bookCard = h('details', { cls: 'card jp-card', id: 'th-book' },
          h('summary', { text: bk ? '⑥ 책 앞부분 원문 함께 보기 (' + bk.part + '권 ' + bk.start_page + '~' + bk.end_page + '쪽)' : '⑥ 책 앞부분 원문 (추출 전)' }),
          bk ? para(bk.text)
            : h('p', { cls: 'jp-sub', style: 'margin-top:8px', text: '아직 서버에서 책 앞부분 이론 원문을 뽑지 않았어요. 서버에서 `tools/jobprep_ctci_extract.py`를 1회 실행하면 책 원문도 여기에 함께 표시돼요. (위 한국어 교재만으로도 100% 공부할 수 있어요!)' }));
        box.appendChild(bookCard);
      }

      // 하단 마무리 액션 카드
      box.appendChild(JP.card('학습 마무리 · 다음 단계',
        h('div', { cls: 'jp-row' },
          doneBtn(false),
          d.first_qid ? JP.link('이 장 문제 풀기 (' + d.first_qid + ') →', '#/code/' + encodeURIComponent(d.first_qid), 'jp-btn') : null,
          d.next_ch !== null && d.next_ch !== undefined ? JP.link('다음 이론으로 →', '#/code/theory/' + d.next_ch, 'jp-btn ghost') : null)));
    }, function (e) { JP.busy(box, e.message); });
  }

  function drawRoadmap(wrap, d, stuckTotal) {
    var chips = h('div', { cls: 'jp-chips', style: 'margin:4px 0 8px' },
      JP.btn('선이수 추천 순', function () { ROADMAP_SORT = 'stage'; drawRoadmap(wrap, d, stuckTotal); }, ROADMAP_SORT === 'stage' ? 'on' : 'ghost'),
      JP.btn('책 목차 순 (1~17장)', function () { ROADMAP_SORT = 'book'; drawRoadmap(wrap, d, stuckTotal); }, ROADMAP_SORT === 'book' ? 'on' : 'ghost'),
      JP.btn('막힌 문제만 (' + stuckTotal + ')', function () { ROADMAP_SORT = 'stuck'; drawRoadmap(wrap, d, stuckTotal); }, ROADMAP_SORT === 'stuck' ? 'on' : 'ghost'));
    wrap.textContent = '';
    wrap.appendChild(chips);

    // 0단계 쌩기초 고정 배너 2종
    wrap.appendChild(h('a', { cls: 'jp-theory-link', href: '#/code/theory/-1' },
      h('span', { text: '기초 1. 파이썬 코딩 테스트 쌩기초 복습' }),
      JP.tag(d.theory_python_done ? '✓ 완료' : '먼저 보기 →', d.theory_python_done ? 'on' : 'ac')));
    wrap.appendChild(h('a', { cls: 'jp-theory-link', href: '#/code/theory/0' },
      h('span', { text: '기초 2. Big-O 시간·공간 복잡도 완전 입문' }),
      JP.tag(d.theory_zero_done ? '✓ 완료' : '먼저 보기 →', d.theory_zero_done ? 'on' : 'ac')));

    var chs = d.chapters || [];
    if (ROADMAP_SORT === 'stuck') {
      var stuckItems = [];
      chs.forEach(function (c) {
        (c.questions || []).forEach(function (q) {
          if (q.state === 'stuck') stuckItems.push({ c: c, q: q });
        });
      });
      if (!stuckItems.length) {
        wrap.appendChild(JP.card('막힌 문제', h('p', { cls: 'jp-sub', text: '현재 막힘으로 표시한 문제가 없어요.' })));
        return;
      }
      wrap.appendChild(JP.card('막힌 문제 다시 도전 (' + stuckItems.length + ')', stuckItems.map(function (it) {
        return h('a', { cls: 'jp-qcard rev', href: '#/code/' + encodeURIComponent(it.q.qid) },
          h('div', { cls: 'jp-qcard-body' },
            h('div', { cls: 'jp-sub', text: it.c.ch + '장 ' + (it.c.title_ko || it.c.title) }),
            h('div', { cls: 'jp-qcard-t', text: it.q.qid + ' ' + it.q.title })),
          h('span', { cls: 'jp-btn sm', text: '다시 풀기 →' }));
      })));
      return;
    }

    function chapterCard(c) {
      var det = h('details', { cls: 'jp-ch' });
      var top = h('div', { cls: 'jp-ch-top' },
        h('div', null,
          h('span', { cls: 'jp-ch-name', text: c.ch + '장. ' + (c.title_ko || c.title) }),
          c.title_ko ? h('span', { cls: 'jp-ch-en', text: c.title }) : null),
        h('div', { cls: 'jp-row', style: 'margin:0;gap:4px' },
          c.theory_done ? JP.tag('이론 ✓', 'on') : null,
          c.stuck ? JP.tag('막힘 ' + c.stuck, 'warn') : null,
          JP.tag(c.solved + '/' + c.n + ' (' + (c.pct || 0) + '%)', c.n && c.solved === c.n ? 'on' : 'ac')));
      det.appendChild(h('summary', null, top, JP.prog(c.pct || 0, c.n && c.solved === c.n ? 'gr' : '')));
      var qlist = h('div', { cls: 'jp-ch-qlist' });
      qlist.appendChild(h('a', { cls: 'jp-theory-link', href: '#/code/theory/' + c.ch },
        h('span', { text: c.ch + '장 이론 교재 먼저 보기' }),
        JP.tag(c.theory_done ? '✓ 완료 · 다시 보기' : '이론 공부 →', c.theory_done ? 'on' : 'ac')));
      var qs = c.questions || [];
      if (!qs.length) {
        qlist.appendChild(h('p', { cls: 'jp-sub', text: '등록된 문제가 없어요.' }));
      } else {
        qs.forEach(function (q) {
          var icon = q.state === 'solved' ? '✓' : q.state === 'stuck' ? '!' : '○';
          var stLabel = q.state === 'solved' ? '완료' : q.state === 'stuck' ? '막힘' : '';
          qlist.appendChild(h('a', { cls: 'jp-ch-q ' + q.state, href: '#/code/' + encodeURIComponent(q.qid) },
            h('span', { cls: 'jp-qdot ' + q.state, text: icon }),
            h('span', { style: 'flex:1;min-width:0', text: q.qid + ' ' + q.title }),
            q.review_due ? JP.tag('복습 ' + q.review_due.slice(5), 'warn') : null,
            stLabel ? JP.tag(stLabel, q.state === 'solved' ? 'on' : 'warn') : (q.ladder ? JP.tag('준비됨') : null)));
        });
      }
      det.appendChild(qlist);
      return det;
    }

    if (ROADMAP_SORT === 'book') {
      wrap.appendChild(h('p', { cls: 'jp-sub', text: '각 장을 누르면 이론 교재와 문제 목록이 펼쳐져요.' }));
      chs.forEach(function (c) { wrap.appendChild(chapterCard(c)); });
      return;
    }

    var chMap = {};
    chs.forEach(function (c) { chMap[c.ch] = c; });
    (d.stages || []).forEach(function (st) {
      var list = st.chapters.map(function (num) { return chMap[num]; }).filter(Boolean);
      var tot = list.reduce(function (s, c) { return s + c.n; }, 0);
      var sol = list.reduce(function (s, c) { return s + c.solved; }, 0);
      var spct = tot ? Math.round(sol * 100 / tot) : 0;
      wrap.appendChild(h('div', { cls: 'jp-stage-h' },
        h('div', { cls: 'jp-stage-t' },
          h('span', { text: st.label }),
          JP.tag(st.level, st.key === 'advanced' ? 'warn' : 'ac'),
          JP.tag(sol + '/' + tot + ' (' + spct + '%)', tot && sol === tot ? 'on' : '')),
        h('p', { cls: 'jp-sub', text: st.desc })));
      list.forEach(function (c) { wrap.appendChild(chapterCard(c)); });
    });
  }

  function question(box, qid) {
    JP.ctx = qid;
    JP.busy(box);
    JP.api('code/q/' + qid).then(function (d) {
      box.textContent = '';
      var nav = h('div', { cls: 'jp-between', style: 'margin:4px 0 8px' },
        JP.link('← 코딩 홈', '#/code', 'jp-btn ghost sm'),
        h('div', { cls: 'jp-row', style: 'margin:0;gap:6px' },
          JP.link(d.q.ch + '장 이론', '#/code/theory/' + d.q.ch, 'jp-btn ghost sm'),
          d.prev_qid ? JP.link('← ' + d.prev_qid, '#/code/' + encodeURIComponent(d.prev_qid), 'jp-btn ghost sm') : null,
          d.next_qid ? JP.link(d.next_qid + ' →', '#/code/' + encodeURIComponent(d.next_qid), 'jp-btn ghost sm') : null));
      box.appendChild(nav);

      var stTag = d.state === 'solved' ? JP.tag('✓ 완료', 'on') : d.state === 'stuck' ? JP.tag('막힘 표시', 'warn') : JP.tag('미풀이');
      var qHead = h('h2', { cls: 'jp-h' }, h('span', { text: d.q.qid + ' ' + d.q.title }), stTag);
      box.appendChild(JP.card(qHead,
        h('div', { cls: 'jp-row', style: 'margin:0 0 6px' },
          d.level ? JP.tag(d.level, 'ac') : null,
          JP.tag(d.q.ch + '장 ' + (d.ch_title_ko || d.q.ch_title || '')),
          h('span', { cls: 'jp-sub', text: '책 ' + d.q.q_part + '권 ' + d.q.q_page + '쪽' }),
          d.review ? JP.tag('다음 복습 ' + d.review.due, 'warn') : null),
        para(d.question)));

      if (d.making) {
        box.appendChild(JP.card('학습 사다리 준비 중',
          h('p', { cls: 'jp-sub', text: d.err ? '준비하지 못했어요: ' + d.err : '개념·몸풀기·힌트를 처음 한 번만 만들고 있어요 — 5초마다 자동 확인해요.' }),
          JP.link('기다리는 동안 ' + d.q.ch + '장 이론 먼저 읽기 →', '#/code/theory/' + d.q.ch, 'jp-btn ghost sm')));
        if (!d.err) setTimeout(function () { if (JP.ctx === qid && location.hash.indexOf(qid) >= 0) question(box, qid); }, 5000);
        return;
      }

      var steps = d.kind === 'code'
        ? [['① 개념', 's-concept'], ['② 몸풀기', 's-warm'], ['③ 책 문제', 's-book'], ['④ 힌트', 's-hint'], ['⑤ 풀이', 's-sol'], ['⑥ 심화', 's-twist']]
        : [['① 개념', 's-concept'], ['③ 설명 답안', 's-book'], ['④ 힌트', 's-hint'], ['⑤ 풀이', 's-sol'], ['⑥ 심화', 's-twist']];
      box.appendChild(h('div', { cls: 'jp-steps' }, steps.map(function (s, idx) {
        return h('button', { type: 'button', cls: 'jp-step' + (idx === 0 ? ' on' : ''), text: s[0], onclick: function () {
          var target = document.getElementById(s[1]);
          if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } });
      })));

      // ① 개념
      var cCard = h('details', { cls: 'card jp-card', id: 's-concept', open: true }, h('summary', { text: '① 핵심 개념 이해하기' }), para(d.concept));
      box.appendChild(cCard);

      if (d.kind === 'code') {
        var ws = d.warmups || [], shown = d.warmups_shown || 2;
        var wbox = h('details', { cls: 'card jp-card', id: 's-warm' },
          h('summary', { text: '② 몸풀기 연습 (' + Math.min(shown, ws.length) + '개 추천' + (ws.length > shown ? ' · 추가 ' + (ws.length - shown) : '') + ')' }));
        ws.forEach(function (w, i) {
          var el = item(qid, 'w' + i, w, false);
          if (i >= shown) { wbox.appendChild(h('details', null, h('summary', { text: '추가 몸풀기 보기' }), el)); }
          else wbox.appendChild(el);
        });
        box.appendChild(wbox);
        var bCard = JP.card('③ 책 본문제 풀기', item(qid, 'book', d.book, !d.tests_ready));
        bCard.id = 's-book';
        box.appendChild(bCard);
      } else {
        var ans = h('textarea', { cls: 'jp-in jp-code', rows: 7, placeholder: '내 생각을 글로 적어 보세요 — 핵심 요점 ' + (d.rubric_n || 0) + '개와 비교해 드려요' });
        var out = h('div', { cls: 'jp-text' });
        var eCard = JP.card('③ 설명해 보기', ans, JP.btn('요점과 비교하기', function () {
          out.textContent = '비교하는 중…';
          JP.api('code/self', { qid: qid, result: 'explain', text: ans.value }).then(function (r) { out.textContent = r.text; }, function (e) { out.textContent = e.message; });
        }), out);
        eCard.id = 's-book';
        box.appendChild(eCard);
      }

      // ④ 힌트
      var hints = h('div');
      var hCount = d.hints.length;
      var hHead = h('h2', { cls: 'jp-h' }, h('span', { text: '④ 단계별 힌트' }), JP.tag(hCount + '/' + d.n_hints + ' 열림', 'ac'));
      function drawHints(list) {
        hints.textContent = '';
        if (!list.length) hints.appendChild(h('p', { cls: 'jp-sub', text: '막힐 때만 힌트를 하나씩 열어 보세요 (방향 → 자료구조 → 핵심 아이디어).' }));
        list.forEach(function (t, i) { hints.appendChild(h('p', { cls: 'jp-hint', text: '힌트 ' + (i + 1) + '. ' + t })); });
        hHead.lastChild.textContent = list.length + '/' + d.n_hints + ' 열림';
      }
      drawHints(d.hints);
      var hBtn = d.hints.length < d.n_hints ? JP.btn('힌트 하나 더 열기', function () {
        JP.api('code/step', { qid: qid, step: 'hint' }).then(function (r) {
          drawHints(r.hints);
          if (r.hints.length >= d.n_hints) hBtn.hidden = true;
        }, JP.fail);
      }, 'ghost') : null;
      var hCard = JP.card(hHead, hints, hBtn);
      hCard.id = 's-hint';
      box.appendChild(hCard);

      // ⑤ 풀이
      var sol = h('div');
      function drawSol(r) {
        sol.textContent = '';
        sol.appendChild(para(r.solution));
        if (r.ref_solution) {
          sol.appendChild(h('div', { cls: 'jp-h3', text: '참고 파이썬 코드' }));
          sol.appendChild(pre(r.ref_solution));
        }
      }
      if (d.saw_solution) drawSol(d);
      else sol.appendChild(h('p', { cls: 'jp-sub', text: '풀이를 열면 복습 간격이 처음(1일 뒤)부터 다시 시작돼요.' }));
      var openBtn = d.saw_solution ? null : JP.btn('풀이 열기', function () {
        JP.api('code/step', { qid: qid, step: 'solution' }).then(function (r) { drawSol(r); if (openBtn) openBtn.hidden = true; }, JP.fail);
      }, 'ghost');
      var sCard = JP.card('⑤ 공식 풀이 & 비교', sol, h('div', { cls: 'jp-row' }, openBtn, JP.btn('내 코드와 책 풀이 비교', function () {
        var o = h('div', { cls: 'jp-text', text: '비교하는 중…' }); sol.appendChild(o);
        JP.api('code/compare', { qid: qid }).then(function (r) { o.textContent = r.text; }, function (e) { o.textContent = e.message; });
      }, 'ghost')));
      sCard.id = 's-sol';
      box.appendChild(sCard);

      // ⑥ 한 단계 더
      var tCard = JP.card('⑥ 한 단계 더 (심화 질문)', para(d.twist));
      tCard.id = 's-twist';
      box.appendChild(tCard);

      if (d.leetcode && d.leetcode.length) {
        box.appendChild(JP.card('비슷한 연습 문제', d.leetcode.map(function (l) { return h('div', { cls: 'jp-item' }, JP.link(l.name + ' ↗', l.url)); })));
      }

      // 자기 채점 / 완료 기록 카드
      box.appendChild(JP.card('완료 · 막힘 직접 기록 (자기 채점)',
        h('p', { cls: 'jp-sub', text: '코드 채점을 통과하면 자동 완료되며, 눈·종이로 풀었을 때도 아래 버튼으로 진도와 1·3·7·21일 복습을 바로 기록할 수 있어요.' }),
        h('div', { cls: 'jp-row' },
          JP.btn('✓ 풀었음 (복습 예약)', function () {
            JP.api('code/self', { qid: qid, result: 'solved' }).then(function () {
              JP.toast('완료 기록했어요 — 복습 1·3·7·21일 예약!');
              question(box, qid);
            }, JP.fail);
          }),
          JP.btn('막힘으로 표시', function () {
            JP.api('code/self', { qid: qid, result: 'stuck' }).then(function () {
              JP.toast('막힘으로 표시했어요 — 로드맵에서 모아볼 수 있어요');
              question(box, qid);
            }, JP.fail);
          }, 'ghost'),
          d.next_qid ? JP.link('다음 문제 (' + d.next_qid + ') →', '#/code/' + encodeURIComponent(d.next_qid), 'jp-btn ghost') : null)));
    }, function (e) { JP.busy(box, e.message); });
  }

  function item(qid, key, it, selfOnly) {
    var el = h('div', { cls: 'jp-item' });
    if (key !== 'book') el.appendChild(h('b', { text: it.title }));
    if (it.statement) el.appendChild(para(it.statement));
    el.appendChild(h('div', { cls: 'jp-sub', text: '함수 이름: ' + it.fn + ' · 채점 테스트 ' + it.n_tests + '개' }));
    (it.examples || []).forEach(function (c) { el.appendChild(pre(it.fn + '(' + JSON.stringify(c.args).slice(1, -1) + ') → ' + JSON.stringify(c.expected))); });
    if (selfOnly) {
      el.appendChild(h('p', { cls: 'jp-warn', text: '자동 채점 테스트가 준비되지 않아 아래 자기 채점으로 기록해 주세요.' }));
      return el;
    }
    var saved = localStorage.getItem('jp-code:' + qid + ':' + key) || 'def ' + it.fn + '():\n    pass\n';
    var ta = h('textarea', { cls: 'jp-in jp-code', rows: 9, spellcheck: 'false', autocapitalize: 'off', autocomplete: 'off' });
    ta.value = saved;
    ta.addEventListener('input', function () { localStorage.setItem('jp-code:' + qid + ':' + key, ta.value); });
    ta.addEventListener('keydown', function (ev) {
      if (ev.key === 'Tab') {
        ev.preventDefault();
        var s = ta.selectionStart;
        ta.value = ta.value.slice(0, s) + '    ' + ta.value.slice(ta.selectionEnd);
        ta.selectionStart = ta.selectionEnd = s + 4;
      }
    });
    var out = h('div', { cls: 'jp-result' });
    var runBtn = JP.btn('코드 실행 · 채점', function () {
      out.textContent = '채점하는 중…';
      JP.api('code/run', { qid: qid, item: key, code: ta.value }).then(function (r) {
        out.textContent = '';
        out.appendChild(h('b', { cls: r.passed === r.total ? 'ok' : 'bad', text: '통과 ' + r.passed + '/' + r.total + (r.solved ? ' — 완벽해요! 풀었어요!' : '') }));
        if (r.fail) out.appendChild(pre('입력: ' + r.fail.args + '\n기대값: ' + r.fail.expected + '\n내 값: ' + (r.fail.got || '') + (r.fail.err ? '\n오류: ' + r.fail.err : '')));
        if (r.stdout) out.appendChild(pre('출력:\n' + r.stdout));
        var fb = h('div', { cls: 'jp-text', text: 'AI 코치가 피드백을 적는 중…' }); out.appendChild(fb);
        JP.api('code/feedback', { attempt_id: r.attempt_id }).then(function (f) { fb.textContent = f.text; }, function (e) { fb.textContent = e.message; });
      }, function (e) { out.textContent = e.message; });
    });
    el.appendChild(ta);
    el.appendChild(h('div', { cls: 'jp-row' }, runBtn));
    el.appendChild(out);
    return el;
  }
})();
