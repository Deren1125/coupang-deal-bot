/* 취준 코딩 — CtCI 189문제 완주 코스 · 난이도별 커리큘럼 로드맵 · 오늘 학습 큐 · 6단계 사다리 · 복무 중/실전 모드.
   책 글은 이 파일에 없다 (로그인 아래 API 로만 · no-store). */
(function () {
  'use strict';
  var JP = window.JP, h = JP.h;
  var VIEW_TAB = 'today'; // 'today' | 'roadmap'
  var ROADMAP_SORT = 'stage'; // 'stage' | 'book' | 'stuck'
  var REV_STEP = { 1: '1차(1일)', 2: '2차(3일)', 3: '3차(7일)', 4: '최종(21일)' };

  function pre(t) { return h('pre', { cls: 'jp-pre', text: t || '' }); }
  function para(t) { return h('div', { cls: 'jp-text', text: t || '' }); }

  JP.reg('code', function (box, arg) {
    if (arg) question(box, decodeURIComponent(arg));
    else home(box);
  });

  function home(box) {
    JP.busy(box);
    JP.api('code/today').then(function (d) {
      box.textContent = '';
      if (!d.ready) {
        box.appendChild(JP.card('코딩 학습', h('p', { cls: 'jp-sub', text: d.text })));
        return;
      }
      var q = d.quota || {};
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
            h('div', { cls: 'jp-sub', text: '남은 ' + (q.remain || 0) + '문제' }))),
        JP.prog(pct, pct >= 100 ? 'gr' : ''),
        h('div', { cls: 'jp-stats c4' },
          JP.stat('과정 기간', courseDays ? '약 ' + courseDays + '일 과정' : '-', q.finish_by ? '목표 ~' + q.finish_by + ' (' + (q.weeks || 0) + '주)' : '', null, ''),
          JP.stat('남은 완주', estDays ? '약 ' + estDays + '일' : '완주!', '하루 ' + perDay + '문제 기준', null, estDays ? '' : 'gr'),
          JP.stat('오늘 / 이번 주', todayDone + '/' + perDay, '이번 주 ' + (q.week_done || 0) + '/' + (q.per_week || 0), null, todayDone >= perDay ? 'gr' : 'ac'),
          JP.stat('연속 학습', streak ? streak + '일 연속' : '0일', streak ? '페이스 유지 중!' : '오늘 1문제부터 시작', null, streak >= 3 ? 'gr' : '')));

      // 학습 모드 세그먼트 (복무 중 vs 실전 코딩)
      var modeSeg = h('div', { cls: 'jp-seg' },
        h('button', { type: 'button', 'aria-pressed': d.service_mode ? 'true' : 'false', text: '복무 중 모드 (종이·자기채점)', onclick: function () {
          if (d.service_mode) return;
          JP.api('code/mode', { service: true }).then(function () { JP.toast('복무 중 모드로 바꿨어요'); home(box); }, JP.fail);
        } }),
        h('button', { type: 'button', 'aria-pressed': d.service_mode ? 'false' : 'true', text: '실전 코딩 모드 (직접 채점)', onclick: function () {
          if (!d.service_mode) return;
          JP.api('code/mode', { service: false }).then(function () { JP.toast('실전 코딩 모드로 바꿨어요'); home(box); }, JP.fail);
        } }));
      hero.appendChild(modeSeg);
      hero.appendChild(h('p', { cls: 'jp-sub', text: d.service_mode
        ? '지금은 복무 중 모드예요: 개념을 읽고 종이·머릿속으로 푼 뒤 "풀었음/막힘"을 눌러 진도와 복습을 기록해요.'
        : '지금은 실전 코딩 모드예요: 파이썬 코드를 직접 적고 테스트 케이스로 자동 채점받아요.' }));
      if (d.sandbox && !d.sandbox.strong && !d.service_mode) {
        hero.appendChild(h('p', { cls: 'jp-warn', text: d.sandbox.mode === 'rlimit'
          ? '코드 실행 격리가 약한 상태(rlimit 시험 설정)예요.'
          : '서버 격리를 쓸 수 없어 자동 채점이 멈춰 있어요 — 복무 중(자기 채점) 모드를 권장해요.' }));
      }
      box.appendChild(hero);

      // 커리큘럼 안내 (접이식)
      box.appendChild(h('details', { cls: 'card jp-card soft' },
        h('summary', { text: '이 코딩 과정은 어떤 순서·난이도인가요?' }),
        h('div', { cls: 'jp-sub', style: 'margin-top:8px' },
          h('div', { cls: 'jp-item', text: '① 난이도·중요도 순 추천: 1단계 기초 자료구조(1~3장) → 2단계 핵심 알고리즘(4·8·10·5장) → 3단계 실전 심화(16·17장) 순서로 자동 추천돼요.' }),
          h('div', { cls: 'jp-item', text: '② CS·설계 섞기: 수요일·토요일에는 수학·객체지향·시스템 설계·DB 같은 설명형 문제가 주 2문제씩 자동으로 섞여요.' }),
          h('div', { cls: 'jp-item', text: '③ 6단계 사다리: 문제를 열면 ①개념 → ②몸풀기 → ③실전 문제 → ④3단 힌트 → ⑤책 풀이 → ⑥심화 순으로 차근차근 익혀요.' }),
          h('div', { cls: 'jp-item', text: '④ 망각 곡선 복습: 푼 문제는 1일 → 3일 → 7일 → 21일 뒤에 자동으로 복습 목록에 올라와요.' }))));

      // 2) 오늘 학습 / 전체 커리큘럼 전환 탭
      var viewWrap = h('div');
      var viewSeg = h('div', { cls: 'jp-seg' });
      var bToday = h('button', { type: 'button', text: '오늘 학습 (' + ((d.reviews || []).length + (d.new || []).length) + ')', onclick: function () { VIEW_TAB = 'today'; drawSub(); } });
      var bMap = h('button', { type: 'button', text: '전체 커리큘럼 (' + chs.length + '장)', onclick: function () { VIEW_TAB = 'roadmap'; drawSub(); } });
      viewSeg.appendChild(bToday);
      viewSeg.appendChild(bMap);
      box.appendChild(viewSeg);
      box.appendChild(viewWrap);

      function drawSub() {
        bToday.setAttribute('aria-pressed', VIEW_TAB === 'today' ? 'true' : 'false');
        bMap.setAttribute('aria-pressed', VIEW_TAB === 'roadmap' ? 'true' : 'false');
        viewWrap.textContent = '';
        if (VIEW_TAB === 'today') drawToday(viewWrap, d, todayDone, perDay);
        else drawRoadmap(viewWrap, d, stuckTotal);
      }
      drawSub();
    }, function (e) { JP.busy(box, e.message); });
  }

  function drawToday(wrap, d, todayDone, perDay) {
    if (todayDone >= perDay) {
      wrap.appendChild(h('div', { cls: 'jp-ok-banner', text: '오늘 목표(' + perDay + '문제)를 이미 달성했어요! 복습을 챙기거나 다음 문제를 미리 풀어볼 수 있어요.' }));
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
    var nHead = h('h2', { cls: 'jp-h' }, h('span', { text: '오늘의 추천 문제 (순서대로)' }), JP.tag('하루 ' + perDay + '문제 목표', 'ac'));
    if (news.length) {
      wrap.appendChild(JP.card(nHead,
        h('p', { cls: 'jp-lead', text: '커리큘럼 순서대로 안 푼 문제를 골라 놓았어요. 위에서부터 하나씩 눌러 시작하세요.' }),
        news.map(function (r, idx) {
          return h('a', { cls: 'jp-qcard', href: '#/code/' + encodeURIComponent(r.qid) },
            h('div', { cls: 'jp-qcard-body' },
              h('div', { cls: 'jp-row', style: 'margin:0' },
                JP.tag('추천 #' + (idx + 1), 'ac'),
                r.level ? JP.tag(r.level) : null,
                JP.tag(r.kind === 'code' ? '코드 풀이' : '개념 설명', r.kind === 'code' ? '' : 'warn'),
                JP.tag(r.ladder ? '바로 시작' : '열면 자동 준비', r.ladder ? 'on' : '')),
              h('div', { cls: 'jp-qcard-t', text: r.qid + ' ' + r.title }),
              h('div', { cls: 'jp-sub', text: r.ch + '장 · ' + (r.ch_title_ko || r.ch_title || '') })),
            h('span', { cls: 'jp-btn sm', text: '풀기 →' }));
        })));
    } else {
      wrap.appendChild(JP.card(nHead, h('p', { cls: 'jp-ok-banner', text: '모든 문제를 다 풀었어요!' })));
    }

    // 3) 현재 진행 중인 단계 빠른 요약
    var stages = d.stages || [];
    var chMap = {};
    (d.chapters || []).forEach(function (c) { chMap[c.ch] = c; });
    if (stages.length) {
      wrap.appendChild(JP.card('단계별 진도 요약', stages.map(function (st) {
        var tot = 0, sol = 0;
        st.chapters.forEach(function (num) { var c = chMap[num]; if (c) { tot += c.n; sol += c.solved; } });
        return JP.bar(sol, tot, st.label);
      }), h('p', { cls: 'jp-sub', text: '장 안의 개별 문제를 고르려면 위 "전체 커리큘럼" 탭을 눌러주세요.' })));
    }
  }

  function drawRoadmap(wrap, d, stuckTotal) {
    var chips = h('div', { cls: 'jp-chips', style: 'margin:4px 0 8px' },
      JP.btn('추천 난이도 순', function () { ROADMAP_SORT = 'stage'; drawRoadmap(wrap, d, stuckTotal); }, ROADMAP_SORT === 'stage' ? 'on' : 'ghost'),
      JP.btn('책 목차 순 (1~17장)', function () { ROADMAP_SORT = 'book'; drawRoadmap(wrap, d, stuckTotal); }, ROADMAP_SORT === 'book' ? 'on' : 'ghost'),
      JP.btn('막힌 문제만 (' + stuckTotal + ')', function () { ROADMAP_SORT = 'stuck'; drawRoadmap(wrap, d, stuckTotal); }, ROADMAP_SORT === 'stuck' ? 'on' : 'ghost'));
    wrap.textContent = '';
    wrap.appendChild(chips);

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
          c.stuck ? JP.tag('막힘 ' + c.stuck, 'warn') : null,
          JP.tag(c.solved + '/' + c.n + ' (' + (c.pct || 0) + '%)', c.n && c.solved === c.n ? 'on' : 'ac')));
      det.appendChild(h('summary', null, top, JP.prog(c.pct || 0, c.n && c.solved === c.n ? 'gr' : '')));
      var qlist = h('div', { cls: 'jp-ch-qlist' });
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
      wrap.appendChild(h('p', { cls: 'jp-sub', text: '각 장을 누르면 문제 목록이 펼쳐져요. 원하는 문제를 바로 눌러 풀 수 있어요.' }));
      chs.forEach(function (c) { wrap.appendChild(chapterCard(c)); });
      return;
    }

    // 추천 난이도 단계별 그룹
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
      // 상단 이동 바
      var nav = h('div', { cls: 'jp-between', style: 'margin:4px 0 8px' },
        JP.link('← 코딩 홈', '#/code', 'jp-btn ghost sm'),
        h('div', { cls: 'jp-row', style: 'margin:0;gap:6px' },
          d.prev_qid ? JP.link('← ' + d.prev_qid, '#/code/' + encodeURIComponent(d.prev_qid), 'jp-btn ghost sm') : null,
          d.next_qid ? JP.link(d.next_qid + ' →', '#/code/' + encodeURIComponent(d.next_qid), 'jp-btn ghost sm') : null));
      box.appendChild(nav);

      // 문제 헤더 카드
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
          h('p', { cls: 'jp-sub', text: d.err ? '준비하지 못했어요: ' + d.err : '개념·몸풀기·힌트를 처음 한 번만 만들고 있어요 — 5초마다 자동 확인해요.' })));
        if (!d.err) setTimeout(function () { if (JP.ctx === qid && location.hash.indexOf(qid) >= 0) question(box, qid); }, 5000);
        return;
      }

      // 6단계 스텝 안내 바
      var steps = d.kind === 'code'
        ? [['① 개념', 's-concept'], ['② 몸풀기', 's-warm'], ['③ 책 문제', 's-book'], ['④ 힌트', 's-hint'], ['⑤ 풀이', 's-sol'], ['⑥ 심화', 's-twist']]
        : [['① 개념', 's-concept'], ['③ 설명 답안', 's-book'], ['④ 힌트', 's-hint'], ['⑤ 풀이', 's-sol'], ['⑥ 심화', 's-twist']];
      box.appendChild(h('div', { cls: 'jp-steps' }, steps.map(function (s, idx) {
        return h('button', { type: 'button', cls: 'jp-step' + (idx === 0 ? ' on' : ''), text: s[0], onclick: function () {
          var target = document.getElementById(s[1]);
          if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } });
      })));

      if (d.service_mode) {
        box.appendChild(h('div', { cls: 'jp-info-banner', text: '복무 중 모드예요 — ① 개념을 읽고 종이나 머릿속으로 아이디어를 정리한 뒤, 막히면 ④ 힌트를 하나씩 열고 맨 아래에서 "풀었음 / 막힘"을 기록하세요.' }));
      }

      // ① 개념
      var cCard = h('details', { cls: 'card jp-card', id: 's-concept', open: true }, h('summary', { text: '① 핵심 개념 이해하기' }), para(d.concept));
      box.appendChild(cCard);

      if (d.kind === 'code') {
        var ws = d.warmups || [], shown = d.warmups_shown || 2;
        var wbox = h('details', { cls: 'card jp-card', id: 's-warm' },
          h('summary', { text: '② 몸풀기 연습 (' + Math.min(shown, ws.length) + '개 추천' + (ws.length > shown ? ' · 추가 ' + (ws.length - shown) : '') + ')' }));
        ws.forEach(function (w, i) {
          var el = item(qid, 'w' + i, w, false, d.service_mode);
          if (i >= shown) { wbox.appendChild(h('details', null, h('summary', { text: '추가 몸풀기 보기' }), el)); }
          else wbox.appendChild(el);
        });
        box.appendChild(wbox);
        var bCard = JP.card('③ 책 본문제 풀기', item(qid, 'book', d.book, !d.tests_ready, d.service_mode));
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
      box.appendChild(JP.card(d.service_mode ? '풀이 완료 기록 (복무 중 · 자기 채점)' : '직접 완료 / 막힘 표시',
        h('p', { cls: 'jp-sub', text: '"풀었음"을 누르면 진도에 반영되고 1·3·7·21일 간격 복습이 자동 예약돼요.' }),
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

  function item(qid, key, it, selfOnly, serviceMode) {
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
    var ta = h('textarea', { cls: 'jp-in jp-code', rows: serviceMode ? 6 : 10, spellcheck: 'false', autocapitalize: 'off', autocomplete: 'off' });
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
    var editor = h('div', null, ta, h('div', { cls: 'jp-row' }, runBtn), out);
    if (serviceMode) {
      el.appendChild(h('details', null, h('summary', { cls: 'jp-sub', text: '직접 파이썬 코드 적어보기 (선택)' }), editor));
    } else {
      el.appendChild(editor);
    }
    return el;
  }
})();
