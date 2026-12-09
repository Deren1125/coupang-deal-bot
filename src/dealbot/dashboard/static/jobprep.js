/* 취준 — /dashboard/jobprep/ 틀: 5개 메인 탭 · 서브탭 · 해시 이동 · AI 코치 대화창 · 오늘 대시보드 · 공용 그리기.
   데이터는 모두 /dashboard/api/jobprep/… (로그인 아래 · no-store) 에서 받는다 — 이 파일에는 데이터가 없다.
   글은 textContent 로만 넣는다. */
(function () {
  'use strict';
  var BOOT = {};
  try { BOOT = JSON.parse(document.getElementById('jp-boot').textContent || '{}'); } catch (e) { BOOT = {}; }
  var API = '/dashboard/api/jobprep/';
  var LAZY = { jobs: 'jp_jobs', cases: 'jp_jobs', code: 'jp_code', speech: 'jp_talk', eng: 'jp_talk', me: 'jp_misc', acad: 'jp_misc', lib: 'jp_misc', set: 'jp_misc' };
  var TITLES = { today: '오늘', me: '내 소개', acad: '학사·졸업', jobs: '공고', cases: '합격 사례', code: '코딩', lib: '자료함', speech: '스피치·인문학', eng: '영어', set: '설정' };
  var MAIN_OF = { today: 'today', jobs: 'jobs', cases: 'jobs', code: 'code', eng: 'eng', speech: 'eng', me: 'me', acad: 'me', lib: 'me', set: 'me' };
  var SUBTABS = {
    jobs: [{ key: 'jobs', href: '#/jobs', label: '채용 공고' }, { key: 'jobs/board', href: '#/jobs/board', label: '지원 현황' }, { key: 'cases', href: '#/cases', label: '합격 사례' }],
    eng: [{ key: 'eng', href: '#/eng', label: '영어 · 발음' }, { key: 'speech', href: '#/speech', label: '스피치 · 인문학' }],
    me: [{ key: 'me', href: '#/me', label: '내 소개' }, { key: 'acad', href: '#/acad', label: '학사 · 졸업' }, { key: 'lib', href: '#/lib', label: '자료함' }, { key: 'set', href: '#/set', label: '설정' }]
  };
  var QUICK_Q = {
    today: ['오늘 뭐부터 하면 좋을까?', '이번 주 우선순위 정해줘'],
    jobs: ['지금 열린 공고 중 추천 3곳 골라줘', '마감 임박한 공고 준비 포인트'],
    cases: ['합격 사례 기준으로 내 부족한 점은?'],
    code: ['지금 문제 접근 방향만 힌트 줘', '시간 복잡도 줄이는 법 알려줘'],
    eng: ['오늘 표현으로 자연스러운 예문 3개', '면접 영어 답변 팁 알려줘'],
    speech: ['30초 요약 구조 잡아줘'],
    me: ['내 스펙 강점 3줄로 정리해줘'],
    acad: ['남은 학점·재수강 전략 추천해줘'],
    lib: ['저장한 자료 복습 순서 짜줘'],
    set: ['지금 취준 설정 요약해줘']
  };
  var TODO_DESC = {
    code: '추천 커리큘럼 순서대로 오늘 몫 풀기',
    pron: '영어 5~10문장 녹음하고 발음 점수 확인',
    call: '프롬프트 복사 → Gemini Live 통화 후 교정',
    speech: '스피치 카드 1장 따라 말하기 · 쉼 비교'
  };
  var ST_LABEL = { interest: '관심', applied: '지원함', doc_pass: '서류 합격', interview: '면접', result: '결과' };
  var renders = {}, loading = {};
  var main = document.getElementById('jp-main');
  var subnav = document.getElementById('jp-subtabs');

  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === 'text') el.textContent = String(v);
        else if (k === 'cls') el.className = v;
        else if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), v);
        else el.setAttribute(k, v === true ? '' : String(v));
      });
    }
    for (var i = 2; i < arguments.length; i++) add(el, arguments[i]);
    return el;
  }
  function add(el, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) { c.forEach(function (x) { add(el, x); }); return; }
    el.appendChild(typeof c === 'object' ? c : document.createTextNode(String(c)));
  }
  function toast(t) {
    var el = document.getElementById('toast');
    el.textContent = t; el.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(function () { el.hidden = true; }, 3200);
  }
  function api(path, body) {
    var o = { method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin', headers: {} };
    if (body !== undefined) {
      o.headers['Content-Type'] = 'application/json'; o.headers['X-Dash-Token'] = BOOT.csrf || '';
      o.body = JSON.stringify(body);
    }
    return fetch(API + path, o).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (r.status === 401) { location.href = '/dashboard/login?next=' + encodeURIComponent('/dashboard/jobprep/'); }
        if (!r.ok) { var err = new Error(d.text || '오류'); err.code = d.code; err.status = r.status; throw err; }
        return d;
      });
    });
  }
  function upload(kind, ref, blob) {
    return fetch(API + 'upload', { method: 'POST', credentials: 'same-origin', body: blob,
      headers: { 'X-Dash-Token': BOOT.csrf || '', 'X-Jp-Kind': kind, 'X-Jp-Ref': String(ref || ''), 'Content-Type': (blob.type || 'application/octet-stream').split(';')[0] } })
      .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.text || '올리지 못했어요'); return d; }); });
  }
  function fail(e) { toast(e && e.message ? e.message : '실패했어요'); }
  function card(title) {
    var c = h('section', { cls: 'card jp-card' });
    if (title) c.appendChild(typeof title === 'object' ? title : h('h2', { cls: 'jp-h', text: title }));
    for (var i = 1; i < arguments.length; i++) add(c, arguments[i]);
    return c;
  }
  function btn(text, fn, cls) { return h('button', { type: 'button', cls: 'jp-btn' + (cls ? ' ' + cls : ''), text: text, onclick: fn }); }
  function link(text, href, cls) { return h('a', { href: href, text: text, cls: cls || null, rel: 'noopener noreferrer', target: href.charAt(0) === '#' ? null : '_blank' }); }
  function tag(text, tone) { return h('span', { cls: 'jp-tag' + (tone ? ' ' + tone : ''), text: text }); }
  function prog(pct, cls) {
    var p = Math.max(0, Math.min(100, Number(pct) || 0));
    return h('div', { cls: 'jp-prog-track' }, h('div', { cls: 'jp-prog-fill' + (cls ? ' ' + cls : ''), style: 'width:' + p + '%' }));
  }
  function stat(label, val, sub, href, cls) {
    var inner = [h('span', { cls: 'jp-stat-l', text: label }), h('span', { cls: 'jp-stat-v', text: val }), sub ? h('span', { cls: 'jp-stat-s', text: sub }) : null];
    return href ? h('a', { href: href, cls: 'jp-stat' + (cls ? ' ' + cls : '') }, inner) : h('div', { cls: 'jp-stat' + (cls ? ' ' + cls : '') }, inner);
  }
  function ddayTag(d, deadline) {
    if (d === null || d === undefined) {
      return deadline ? tag(deadline === '상시' ? '상시' : '마감 ' + deadline) : null;
    }
    if (d < 0) return tag('마감 지남', 'urg');
    if (d === 0) return tag('오늘 마감', 'urg');
    if (d <= 3) return tag('D-' + d, 'urg');
    if (d <= 7) return tag('D-' + d, 'warn');
    return tag('D-' + d, 'ac');
  }
  function when(ts) { if (!ts) return ''; var d = new Date(ts * 1000); return (d.getMonth() + 1) + '/' + d.getDate() + ' ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }
  function busy(el, t) { el.textContent = ''; el.appendChild(h('p', { cls: 'jp-sub', text: t || '불러오는 중…' })); }
  function copy(text) {
    if (navigator.clipboard) return navigator.clipboard.writeText(text).then(function () { toast('복사했어요'); }, function () { toast('복사하지 못했어요'); });
    var ta = h('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); toast('복사했어요'); } catch (e) { toast('복사하지 못했어요'); }
    ta.remove();
  }
  function bar(done, need, label, pending) {
    var pct = need > 0 ? Math.min(100, Math.round(done * 100 / need)) : 0;
    var pp = need > 0 && pending ? Math.min(100 - pct, Math.round(pending * 100 / need)) : 0;
    return h('div', { cls: 'jp-bar' }, h('div', { cls: 'jp-bar-l', text: label }),
      h('div', { cls: 'jp-bar-t' }, h('div', { cls: 'jp-bar-f', style: 'width:' + pct + '%' }), pp ? h('div', { cls: 'jp-bar-f pend', style: 'width:' + pp + '%' }) : null),
      h('div', { cls: 'jp-bar-n', text: (need > 0 ? done + '/' + need + ' (' + pct + '%)' : String(done)) + (pending ? ' +' + pending : '') }));
  }
  function addToLib(item) { return api('lib/add', item).then(function () { toast('자료함에 저장했어요'); }, fail); }

  function renderSubtabs(tab, arg) {
    if (!subnav) return;
    var grp = MAIN_OF[tab] || 'today';
    var items = SUBTABS[grp];
    subnav.textContent = '';
    if (!items) { subnav.hidden = true; return; }
    subnav.hidden = false;
    var curKey = (tab === 'jobs' && arg === 'board') ? 'jobs/board' : tab;
    items.forEach(function (it) {
      var a = h('a', { cls: 'jp-subtab', href: it.href, 'data-sub': it.key, text: it.label });
      if (it.key === curKey) a.setAttribute('aria-current', 'page');
      subnav.appendChild(a);
    });
  }

  var JP = window.JP = {
    h: h, api: api, upload: upload, toast: toast, fail: fail, card: card, btn: btn, link: link, tag: tag, prog: prog, stat: stat, ddayTag: ddayTag,
    when: when, busy: busy, copy: copy, bar: bar, addToLib: addToLib, boot: BOOT, ctx: '',
    reg: function (tab, fn) { renders[tab] = fn; }, rerender: function () { route(); }
  };

  // ── 탭 이동 ──
  function tabOf() {
    var m = /^#\/([a-z]+)(?:\/(.*))?$/.exec(location.hash || '');
    return m ? [m[1], m[2] || ''] : [localStorage.getItem('jp-tab') || 'today', ''];
  }
  function load(name) {
    if (loading[name]) return loading[name];
    var meta = document.querySelector('meta[name="jp-' + name + '"]');
    loading[name] = new Promise(function (ok, no) {
      if (!meta) { no(new Error('없는 화면')); return; }
      var s = document.createElement('script'); s.src = meta.content; s.defer = true; s.onload = ok; s.onerror = function () { no(new Error('화면을 받지 못했어요')); };
      document.head.appendChild(s);
    });
    return loading[name];
  }
  function route() {
    var t = tabOf(), tab = TITLES[t[0]] ? t[0] : 'today', arg = t[1];
    localStorage.setItem('jp-tab', tab);
    JP.tab = tab; JP.ctx = '';
    var mainKey = MAIN_OF[tab] || 'today';
    var ttl = (tab === 'jobs' && arg === 'board') ? '지원 현황' : TITLES[tab];
    document.getElementById('jp-ttl').textContent = '취준 · ' + ttl;
    Array.prototype.forEach.call(document.querySelectorAll('.jp-tab'), function (a) {
      if (a.getAttribute('data-tab') === mainKey) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    renderSubtabs(tab, arg);
    var chatBtn = document.getElementById('jp-chat-open');
    if (chatBtn) chatBtn.textContent = 'AI 코치에게 물어보기 · ' + ttl + ' 기준';
    main.textContent = '';
    var box = h('div', { cls: 'jp-view' }); main.appendChild(box);
    var run = function () { try { renders[tab](box, arg); } catch (e) { busy(box, '화면을 그리지 못했어요'); } };
    if (renders[tab]) run();
    else { busy(box); load(LAZY[tab]).then(run, function (e) { busy(box, e.message); }); }
  }
  window.addEventListener('hashchange', route);

  // ── ⓪ 오늘 ──
  JP.reg('today', function (box) {
    busy(box);
    api('today').then(function (d) {
      box.textContent = '';
      var w = d.window, cs = d.code_summary, js = d.jobs_summary || {};
      var doneCnt = (d.todo || []).filter(function (x) { return x.done; }).length;
      var totCnt = (d.todo || []).length || 4;
      var todoPct = Math.round(doneCnt * 100 / totCnt);

      // 1) 상단 히어로 + 핵심 요약 3칸
      var hero = h('section', { cls: 'card jp-card hero' },
        h('div', { cls: 'jp-dday' },
          h('div', { cls: 'jp-dday-item' },
            h('span', { cls: 'jp-stat-l', text: '전역까지' }),
            h('div', null, h('b', { text: d.discharge.d === null ? '-' : 'D-' + d.discharge.d }), h('span', { cls: 'jp-sub', text: ' · ' + d.discharge.date }))),
          w ? h('div', { cls: 'jp-dday-item' },
            h('span', { cls: 'jp-stat-l', text: w.label + (w.guess ? ' (추정)' : '') }),
            h('div', { cls: 'jp-row', style: 'margin:2px 0' },
              tag(w.open ? '지금 지원 열림' : 'D-' + w.d, w.open ? 'on' : 'ac'),
              h('span', { cls: 'jp-sub', text: w.start + ' ~ ' + w.end }))) : null),
        h('div', { cls: 'jp-stats c3' },
          stat('오늘 루틴', doneCnt + '/' + totCnt, todoPct + '% 달성', null, doneCnt === totCnt ? 'gr' : 'ac'),
          stat('코딩 진도', cs ? Math.round(cs.pct) + '%' : '-', cs ? (cs.solved + '/' + cs.total + (cs.review_due ? ' · 복습 ' + cs.review_due : '')) : '준비 전', '#/code'),
          stat('열린 공고', String(js.open_n || 0), (js.active_n ? '진행 중 ' + js.active_n + '건' : '공고 둘러보기'), '#/jobs', js.deadline_soon_n ? 'urg' : '')));
      box.appendChild(hero);

      // 2) 오늘 할 일 (루틴 4개)
      var todoHead = h('h2', { cls: 'jp-h' }, h('span', { text: '오늘 할 일' }), tag(doneCnt === totCnt ? '오늘 완료!' : (totCnt - doneCnt) + '개 남음', doneCnt === totCnt ? 'on' : 'ac'));
      box.appendChild(card(todoHead,
        prog(todoPct, doneCnt === totCnt ? 'gr' : ''),
        h('ul', { cls: 'jp-check' }, (d.todo || []).map(function (t) {
          var badge = t.done ? tag('완료', 'on') : tag(t.n ? t.n + ' 진행' : '시작 →', 'ac');
          return h('li', { cls: t.done ? 'done' : '' },
            h('a', { href: t.go },
              h('span', { cls: 'jp-box', text: t.done ? '✓' : '' }),
              h('span', { cls: 'jp-check-body' },
                h('span', { cls: 'jp-check-t', text: t.label }),
                TODO_DESC[t.key] ? h('span', { cls: 'jp-check-s', text: TODO_DESC[t.key] }) : null),
              badge));
        })),
        d.code_week_left ? h('p', { cls: 'jp-sub', text: '이번 주 코딩 목표 ' + d.code_week_left + '문제 남았어요' }) : null));

      // 3) 마감 임박 공고 (7일 이내)
      var dlHead = h('h2', { cls: 'jp-h' }, h('span', { text: '마감 임박 공고 (7일 이내)' }), link('전체 공고 →', '#/jobs', 'jp-mini'));
      if (d.deadlines && d.deadlines.length) {
        box.appendChild(card(dlHead, h('div', { cls: 'jp-dl-list' }, d.deadlines.map(function (j) {
          return h('a', { cls: 'jp-dl-item', href: '#/jobs' },
            ddayTag(j.d_day, j.deadline),
            h('div', { cls: 'jp-dl-body' },
              h('div', { cls: 'jp-dl-t', text: (j.company ? j.company + ' · ' : '') + j.title }),
              h('div', { cls: 'jp-dl-s', text: '마감 ' + j.deadline })),
            j.user_status ? tag(ST_LABEL[j.user_status] || j.user_status, 'on') : null);
        }))));
      } else {
        box.appendChild(card(dlHead, h('p', { cls: 'jp-sub', text: '7일 안에 마감되는 공고가 없어요. 공고 탭에서 새 공고를 확인해 보세요.' })));
      }

      // 4) 최근 24시간 변동
      var c = d.changes || {}, rows = [], totalCh = 0;
      [['new', '새 공고', 'on'], ['watch', '지켜보는 회사 변동', 'ac'], ['closed', '닫힌 공고', '']].forEach(function (k) {
        var x = c[k[0]]; if (!x || !x.n) return;
        totalCh += x.n;
        rows.push(h('div', { cls: 'jp-row' }, tag(k[1] + ' ' + x.n, k[2]), x.more ? link('더 보기 +' + x.more, '#/jobs', 'jp-mini') : null));
        rows.push(h('ul', { cls: 'jp-list' }, x.items.map(function (i) { return h('li', { text: i.note }); })));
      });
      if (totalCh) {
        box.appendChild(card(h('h2', { cls: 'jp-h' }, h('span', { text: '최근 24시간 변동' }), tag(totalCh + '건', 'ac')), rows));
      } else {
        box.appendChild(card('최근 24시간 변동', h('p', { cls: 'jp-sub', text: '지난 24시간 새로 올라오거나 바뀐 공고가 없어요.' })));
      }

      // 5) 처음 쓰는 분을 위한 한눈 안내 (접이식)
      box.appendChild(h('details', { cls: 'card jp-card soft' },
        h('summary', { text: '취준 메뉴 한눈에 보기 (사용 안내)' }),
        h('div', { cls: 'jp-sub', style: 'margin-top:8px' },
          h('div', { cls: 'jp-item', text: '• 공고: 채용 공고 검색·필터, 내 지원 현황 보드, 합격 사례 비교' }),
          h('div', { cls: 'jp-item', text: '• 코딩: 난이도·중요도 순 커리큘럼(기초→핵심→심화)으로 매일 풀고 1·3·7·21일 복습' }),
          h('div', { cls: 'jp-item', text: '• 영어·스피치: AI 영어 통화 프롬프트·교정, 발음 채점, 스피치·인문학 연습' }),
          h('div', { cls: 'jp-item', text: '• 내 정보: 내 소개(AI 적합도 기준), 학사·졸업 학점 계산, 학습 자료함, 설정' }),
          h('div', { cls: 'jp-item', text: '• 아래 "AI 코치에게 물어보기": 지금 보고 있는 화면 내용을 자동으로 참고해 답해줘요' }))));
    }, function (e) { busy(box, e.message); });
  });

  // ── 아래 AI 코치 대화창 ──
  var sheet = document.getElementById('jp-sheet');
  sheet.addEventListener('click', function (ev) { if (ev.target === sheet) sheet.hidden = true; });
  function spendLine(s) {
    if (!s || !s.claude) return '';
    var c = s.claude;
    return 'Claude 오늘 $' + c.today.toFixed(2) + '/$' + c.day_cap + ' · 이번 달 $' + c.month.toFixed(2) + '/$' + c.month_cap;
  }
  function openChat() {
    sheet.hidden = false; sheet.textContent = '';
    var tab = JP.tab, ctx = JP.ctx || '';
    var head = h('div', { cls: 'jp-sheet-h' },
      h('b', { text: 'AI 취준 코치 · ' + TITLES[tab] + (ctx ? ' (' + ctx + ')' : '') }),
      btn('닫기', function () { sheet.hidden = true; }, 'ghost sm'));
    var guide = h('p', { cls: 'jp-sub', text: '지금 보고 있는 화면과 내 스펙을 함께 보고 답해드려요.' });
    var spend = h('p', { cls: 'jp-sub' });
    var list = h('div', { cls: 'jp-msgs' });
    var ta = h('textarea', { cls: 'jp-in', rows: 2, placeholder: '궁금한 점을 적어 보세요' });
    function show(m) {
      list.appendChild(h('div', { cls: 'jp-msg ' + (m.role === 'user' ? 'me' : 'ai') }, h('div', { text: m.text }),
        m.role !== 'user' ? h('button', { type: 'button', cls: 'jp-mini', text: '자료함에 저장', onclick: function () { addToLib({ kind: 'card', title: m.text.slice(0, 40), body: m.text, src_tab: tab, tags: [TITLES[tab] || tab] }); } }) : null));
      list.scrollTop = list.scrollHeight;
    }
    function send(preset) {
      var t = (preset !== undefined ? preset : ta.value).trim(); if (!t) return;
      show({ role: 'user', text: t }); ta.value = '';
      var wait = h('div', { cls: 'jp-msg ai', text: '답변을 생각 중…' }); list.appendChild(wait);
      api('chat', { tab: tab, ctx: ctx, text: t }).then(function (d) { wait.remove(); show({ role: 'assistant', text: d.reply }); spend.textContent = spendLine(d.spend); },
        function (e) { wait.remove(); show({ role: 'assistant', text: e.message }); });
    }
    var qchips = (QUICK_Q[tab] || []).length ? h('div', { cls: 'jp-chips' }, (QUICK_Q[tab] || []).map(function (q) {
      return btn(q, function () { ta.value = q; ta.focus(); }, 'ghost sm');
    })) : null;
    sheet.appendChild(h('div', { cls: 'jp-sheet-in' }, head, guide, spend, list, qchips, ta,
      h('div', { cls: 'jp-row' }, btn('보내기', function () { send(); }, 'full'))));
    api('chat?tab=' + encodeURIComponent(tab) + '&ctx=' + encodeURIComponent(ctx)).then(function (d) { d.messages.forEach(show); spend.textContent = spendLine(d.spend); }, fail);
    ta.focus();
  }
  document.getElementById('jp-chat-open').addEventListener('click', openChat);
  JP.openChat = openChat;
  route();
})();
