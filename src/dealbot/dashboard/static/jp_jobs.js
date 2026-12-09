/* 취준 공고 · 지원 현황 · 합격 사례. 데이터 없음 — 모두 /dashboard/api/jobprep/… */
(function () {
  'use strict';
  var JP = window.JP, h = JP.h;
  var ST = {
    order: ['interest', 'applied', 'doc_pass', 'interview', 'result'],
    label: { interest: '관심', applied: '지원함', doc_pass: '서류 합격', interview: '면접', result: '결과' }
  };
  var F = { cat: '', region: '', season: '', q: '', sort: 'fit', highOnly: false, boardStage: '' };

  function tri(v, yes, no) { return v === 1 ? yes : v === 0 ? no : '미확인'; }
  function stars(n) { return n ? '★'.repeat(n) + '☆'.repeat(5 - n) : '평가 대기'; }

  function sortItems(items) {
    var arr = items.slice();
    if (F.sort === 'deadline') {
      arr.sort(function (a, b) {
        var da = a.d_day === null || a.d_day === undefined ? 9999 : a.d_day;
        var db = b.d_day === null || b.d_day === undefined ? 9999 : b.d_day;
        return da - db || (b.fit || 0) - (a.fit || 0);
      });
    } else if (F.sort === 'new') {
      arr.sort(function (a, b) { return (b.first_seen || 0) - (a.first_seen || 0); });
    } else {
      arr.sort(function (a, b) { return (b.fit || 0) - (a.fit || 0) || (b.first_seen || 0) - (a.first_seen || 0); });
    }
    return arr;
  }

  function jobCard(j, reload) {
    var chips = h('div', { cls: 'jp-meta-chips' },
      (j.loc || j.region) ? JP.tag(j.loc || j.region) : null,
      j.start ? JP.tag('시작 ' + j.start) : null,
      JP.tag('전환 ' + tri(j.conversion, 'O', 'X'), j.conversion === 1 ? 'on' : ''),
      JP.tag('학사 ' + tri(j.bachelor_ok, 'O', 'X'), j.bachelor_ok === 1 ? 'on' : j.bachelor_ok === 0 ? 'urg' : ''),
      j.cases ? h('a', { cls: 'jp-tag ac', href: '#/cases/' + encodeURIComponent(j.company), text: '합격 사례 ' + j.cases + '건 →' }) : null);

    var box = h('article', { cls: 'jp-job' },
      h('div', { cls: 'jp-job-h' },
        h('b', { text: j.company }),
        JP.ddayTag(j.d_day, j.deadline),
        j.tag ? JP.tag(j.tag, 'ac') : null,
        j.status ? JP.tag(ST.label[j.status] || j.status, 'on') : null),
      JP.link(j.title + ' ↗', j.url, 'jp-job-title'),
      h('div', { cls: 'jp-fit' },
        JP.tag(stars(j.fit), (j.fit || 0) >= 4 ? 'ac' : ''),
        j.fit_why ? h('span', { text: j.fit_why }) : null),
      chips);

    if (j.state === 'closed') {
      box.appendChild(h('div', { cls: 'jp-sub', text: '닫힘 사유: ' + j.closed_why }));
      return box;
    }
    var row = h('div', { cls: 'jp-row' },
      JP.btn(j.status === 'interest' ? '★ 관심 중' : '★ 관심', function () { mark(j.id, j.status === 'interest' ? '' : 'interest', reload); }, (j.status === 'interest' ? 'on' : 'ghost') + ' sm'),
      JP.btn(j.status === 'applied' ? '✓ 지원함' : '지원함', function () { mark(j.id, j.status === 'applied' ? '' : 'applied', reload); }, (j.status === 'applied' ? 'on' : 'ghost') + ' sm'),
      JP.btn('숨기기', function () { notMine(j, reload); }, 'ghost sm'));
    box.appendChild(row);
    return box;
  }

  function mark(id, status, reload) {
    JP.api('jobs/mark', { id: id, status: status }).then(function () {
      JP.toast(status ? (ST.label[status] || status) + '으로 옮겼어요' : '상태를 풀었어요');
      reload();
    }, JP.fail);
  }

  function notMine(j, reload) {
    var pick = h('div', { cls: 'jp-row' },
      JP.btn('이 공고만 숨기기', function () { ex('job', String(j.id)); }, 'ghost'),
      JP.btn('이 회사 전체 숨기기', function () { ex('company', String(j.company_id)); }, 'ghost'),
      j.cat ? JP.btn('이 분야 전체 숨기기', function () { ex('cat', j.cat); }, 'ghost') : null);
    function ex(scope, key) {
      JP.api('jobs/exclude', { scope: scope, key: key }).then(function () {
        JP.toast('숨겼어요 — 아래 제외 목록에서 언제든 되돌릴 수 있어요');
        reload();
      }, JP.fail);
    }
    var s = document.getElementById('jp-sheet');
    s.hidden = false; s.textContent = '';
    s.appendChild(h('div', { cls: 'jp-sheet-in' },
      h('div', { cls: 'jp-sheet-h' }, h('b', { text: '숨기기 범위 선택 · ' + j.company }), JP.btn('닫기', function () { s.hidden = true; }, 'ghost sm')),
      h('p', { cls: 'jp-sub', text: '원하는 범위만 숨길 수 있고, 제외 목록에서 다시 복구돼요.' }),
      pick));
    pick.addEventListener('click', function () { s.hidden = true; });
  }

  JP.reg('jobs', function (box, arg) {
    if (arg === 'board') { renderBoard(box); return; }
    renderList(box);
  });

  function renderList(box) {
    var cache = null;
    function reload() {
      JP.busy(box);
      var q = 'jobs?cat=' + encodeURIComponent(F.cat) + '&region=' + encodeURIComponent(F.region) + '&season=' + encodeURIComponent(F.season);
      JP.api(q).then(function (d) { cache = d; paint(); }, function (e) { JP.busy(box, e.message); });
    }

    function paint() {
      var d = cache;
      box.textContent = '';
      var sm = d.summary || {};
      var last = d.last || {};

      // 1) 상단 요약 카드
      var hero = h('section', { cls: 'card jp-card hero' },
        h('div', { cls: 'jp-between' },
          h('div', null,
            h('h2', { cls: 'jp-h', style: 'margin:0', text: '채용 공고 현황' }),
            h('div', { cls: 'jp-sub', text: last.at ? '마지막 자동 수집 ' + JP.when(last.at) + ' · 보드 ' + Object.keys(last.boards || {}).length + '곳' : '매일 06:00 자동 수집 (아직 수집 전)' })),
          JP.btn('지금 수집', function () {
            JP.api('jobs/collect', {}).then(function (r) { JP.toast('공고 수집을 시작했어요 · 오늘 ' + r.left + '번 남음'); }, JP.fail);
          }, 'ghost sm')),
        h('div', { cls: 'jp-stats c4' },
          JP.stat('열린 공고', String(sm.open_n || 0), '현재 탐색 가능', null, ''),
          JP.stat('★4+ 추천', String(sm.high_fit_n || 0), '내 스펙 적합', null, 'ac'),
          JP.stat('7일 내 마감', String(sm.deadline_soon_n || 0), '서둘러 확인', null, sm.deadline_soon_n ? 'urg' : ''),
          JP.stat('지원 현황', String(sm.board_total || 0), '보드에서 관리 →', '#/jobs/board', sm.board_total ? 'gr' : '')));
      box.appendChild(hero);

      // 2) 검색 & 스마트 필터 카드
      var qIn = h('input', { cls: 'jp-in', type: 'search', value: F.q, placeholder: '회사명이나 직무로 빠르게 검색…' });
      var listHost = h('div');
      qIn.addEventListener('input', function () { F.q = qIn.value; drawGroups(); });

      var chips = h('div', { cls: 'jp-chips' },
        JP.btn('전체 분야', function () { F.cat = ''; reload(); }, F.cat ? 'ghost' : 'on'),
        Object.keys(d.cats || {}).map(function (k) {
          return JP.btn(d.cats[k], function () { F.cat = k; reload(); }, F.cat === k ? 'on' : 'ghost');
        }));

      var reg = h('select', { cls: 'jp-sel', onchange: function () { F.region = reg.value; reload(); } },
        [['', '모든 지역'], ['KR', '한국'], ['SG', '싱가포르'], ['HK', '홍콩'], ['US', '미국'], ['REMOTE', '원격'], ['UNK', '지역 미정']].map(function (o) {
          var e = h('option', { value: o[0], text: o[1] }); if (o[0] === F.region) e.selected = true; return e;
        }));
      var sortSel = h('select', { cls: 'jp-sel', onchange: function () { F.sort = sortSel.value; drawGroups(); } },
        [['fit', '추천순 (★)'], ['deadline', '마감 임박순'], ['new', '최신 수집순']].map(function (o) {
          var e = h('option', { value: o[0], text: o[1] }); if (o[0] === F.sort) e.selected = true; return e;
        }));
      var highBtn = JP.btn(F.highOnly ? '★4+만 보는 중' : '★4+만 보기', function () {
        F.highOnly = !F.highOnly;
        highBtn.className = 'jp-btn sm ' + (F.highOnly ? 'on' : 'ghost');
        highBtn.textContent = F.highOnly ? '★4+만 보는 중' : '★4+만 보기';
        drawGroups();
      }, (F.highOnly ? 'on' : 'ghost') + ' sm');

      box.appendChild(JP.card(null, qIn, h('div', { cls: 'jp-row' }, sortSel, reg, highBtn), chips));
      box.appendChild(listHost);

      function drawGroups() {
        listHost.textContent = '';
        var kw = (F.q || '').trim().toLowerCase();
        var shownTotal = 0;
        (d.groups || []).forEach(function (g) {
          var items = g.items.filter(function (j) {
            if (F.highOnly && (j.fit || 0) < 4) return false;
            if (kw && ((j.company || '') + ' ' + (j.title || '') + ' ' + (j.loc || '')).toLowerCase().indexOf(kw) < 0) return false;
            return true;
          });
          if (!items.length) return;
          shownTotal += items.length;
          var sorted = sortItems(items);
          var gHead = h('h2', { cls: 'jp-h' }, h('span', { text: g.label }), JP.tag(sorted.length + '건', 'ac'));
          listHost.appendChild(JP.card(gHead, sorted.slice(0, 80).map(function (j) { return jobCard(j, reload); })));
        });
        if (!shownTotal) {
          listHost.appendChild(JP.card('조건에 맞는 공고가 없어요',
            h('p', { cls: 'jp-sub', text: '검색어나 필터를 풀거나, 위 "지금 수집"으로 새 공고를 받아보세요.' }),
            (F.cat || F.region || F.q || F.highOnly) ? JP.btn('필터 초기화', function () {
              F.cat = ''; F.region = ''; F.q = ''; F.highOnly = false; reload();
            }, 'ghost sm') : null));
        }
      }
      drawGroups();

      // 3) 하단 공고 관리 아코디언 그룹
      box.appendChild(h('div', { cls: 'jp-h3', text: '공고 관리 · 설정' }));
      box.appendChild(addCard(reload));
      box.appendChild(watchCard(d.watch || [], reload));
      if (d.auto_out_n) {
        box.appendChild(h('details', { cls: 'card jp-card' },
          h('summary', { text: '자동으로 거른 공고 (' + d.auto_out_n + '건 · 인턴 아님·학사/졸업 조건 불일치)' }),
          (d.auto_out || []).map(function (j) { return jobCard(j, reload); })));
      }
      box.appendChild(h('details', { cls: 'card jp-card' },
        h('summary', { text: '닫힌 공고 (' + (d.closed || []).length + '건)' }),
        (d.closed || []).length ? d.closed.map(function (j) { return jobCard(j, reload); }) : h('p', { cls: 'jp-sub', text: '닫힌 공고가 없어요.' })));
      box.appendChild(h('details', { cls: 'card jp-card' },
        h('summary', { text: '숨긴(제외) 목록 (' + (d.exclusions || []).length + '건)' }),
        (d.exclusions || []).length ? d.exclusions.map(function (e) {
          return h('div', { cls: 'jp-between jp-item' },
            h('span', { text: e.label + ' (' + ({ job: '공고', company: '회사', cat: '분야' })[e.scope] + ')' }),
            JP.btn('되돌리기', function () { JP.api('jobs/restore', { id: e.id }).then(reload, JP.fail); }, 'ghost sm'));
        }) : h('p', { cls: 'jp-sub', text: '숨긴 항목이 없어요.' })));
    }
    reload();
  }

  // ── 지원 현황 파이프라인 뷰 (#/jobs/board) ──
  function renderBoard(box) {
    function reload() {
      JP.busy(box);
      JP.api('jobs').then(function (d) {
        box.textContent = '';
        var bd = d.board || {};
        var total = ST.order.reduce(function (s, k) { return s + (bd[k] || []).length; }, 0);

        var funnel = h('div', { cls: 'jp-funnel' }, ST.order.map(function (k) {
          var cnt = (bd[k] || []).length;
          return h('button', { type: 'button', cls: 'jp-funnel-btn', 'aria-pressed': F.boardStage === k ? 'true' : 'false', onclick: function () {
            F.boardStage = (F.boardStage === k) ? '' : k;
            renderBoard(box);
          } }, h('b', { text: String(cnt) }), ST.label[k]);
        }));

        box.appendChild(JP.card(
          h('h2', { cls: 'jp-h' }, h('span', { text: '내 지원 현황' }), JP.tag('총 ' + total + '건', total ? 'ac' : '')),
          h('p', { cls: 'jp-lead', text: '단계를 눌러 걸러 보거나, 카드에서 진행 단계를 바로 바꿀 수 있어요.' }),
          funnel));

        if (!total) {
          box.appendChild(JP.card('아직 담은 공고가 없어요',
            h('p', { cls: 'jp-sub', text: '채용 공고에서 "★ 관심"이나 "지원함"을 누르면 이곳에 자동으로 모여요.' }),
            JP.link('채용 공고 보러가기 →', '#/jobs', 'jp-btn sm')));
          return;
        }

        var stages = F.boardStage ? [F.boardStage] : ST.order;
        stages.forEach(function (k) {
          var items = bd[k] || [];
          if (!items.length && !F.boardStage) return;
          var head = h('h2', { cls: 'jp-h' }, h('span', { text: ST.label[k] }), JP.tag(items.length + '건', k === 'interview' || k === 'doc_pass' ? 'on' : 'ac'));
          box.appendChild(JP.card(head, items.length ? items.map(function (j) {
            var sel = h('select', { cls: 'jp-sel', onchange: function () { mark(j.id, sel.value, reload); } },
              ST.order.map(function (s) { var o = h('option', { value: s, text: ST.label[s] }); if (s === j.status) o.selected = true; return o; })
                .concat([h('option', { value: '', text: '보드에서 빼기' })]));
            return h('div', { cls: 'jp-board-card' },
              h('div', { cls: 'jp-job-h' }, h('b', { text: j.company }), JP.ddayTag(j.d_day, j.deadline), j.state === 'closed' ? JP.tag('공고 닫힘') : null),
              JP.link(j.title + ' ↗', j.url, 'jp-job-title'),
              h('div', { cls: 'jp-between', style: 'margin-top:8px' },
                h('span', { cls: 'jp-sub', text: (j.loc || j.region || '') + (j.deadline ? ' · 마감 ' + j.deadline : '') }),
                sel));
          }) : h('p', { cls: 'jp-sub', text: '이 단계에 있는 공고가 없어요.' })));
        });
      }, function (e) { JP.busy(box, e.message); });
    }
    reload();
  }

  function watchCard(rows, reload) {
    var onCnt = rows.filter(function (r) { return r.on; }).length;
    var d = h('details', { cls: 'card jp-card' }, h('summary', { text: '지켜보는 회사 (' + onCnt + '곳 감시 중)' }));
    d.appendChild(h('p', { cls: 'jp-sub', text: '채용 페이지 글이 바뀌면 매일 아침 "오늘 → 최근 24시간 변동"에 알려줘요.' }));
    rows.forEach(function (r) {
      var url = h('input', { cls: 'jp-in', value: r.url, placeholder: 'https:// 채용 페이지 주소' });
      d.appendChild(h('div', { cls: 'jp-watch' },
        h('label', { style: 'font-weight:650' }, h('input', { type: 'checkbox', checked: r.on, onchange: function (ev) { JP.api('jobs/watch', { id: r.id, on: ev.target.checked }).then(null, JP.fail); } }), ' ' + r.name),
        r.growth ? h('div', { cls: 'jp-sub', text: r.growth }) : null,
        r.changed_at ? h('div', { cls: 'jp-sub', text: '변경 감지 ' + JP.when(r.changed_at) + ' · ' + r.note }) : null,
        h('div', { cls: 'jp-row' }, url, JP.btn('주소 저장', function () { JP.api('jobs/watch', { id: r.id, url: url.value.trim() }).then(function () { JP.toast('저장했어요'); }, JP.fail); }, 'ghost sm'))));
    });
    var nm = h('input', { cls: 'jp-in', placeholder: '새로 지켜볼 회사 이름' }), u = h('input', { cls: 'jp-in', placeholder: 'https:// 채용 페이지' });
    d.appendChild(h('div', { cls: 'jp-item' }, h('b', { text: '새 회사 추가' }), nm, u, JP.btn('추가하기', function () { JP.api('jobs/watch', { name: nm.value.trim(), url: u.value.trim() }).then(reload, JP.fail); }, 'sm')));
    return d;
  }

  function addCard(reload) {
    var u = h('input', { cls: 'jp-in', placeholder: 'https:// 공고 주소 (필수)' }), c = h('input', { cls: 'jp-in', placeholder: '회사 이름' }),
      t = h('input', { cls: 'jp-in', placeholder: '직무명' }), dl = h('input', { cls: 'jp-in', type: 'date' });
    return h('details', { cls: 'card jp-card' }, h('summary', { text: '공고 직접 넣기' }),
      h('p', { cls: 'jp-sub', text: '직접 찾은 공고를 넣으면 관심 목록에 담기고, 매일 마감 여부를 자동 확인해요.' }),
      u, c, t, dl,
      JP.btn('공고 넣기', function () {
        JP.api('jobs/add', { url: u.value.trim(), company: c.value.trim(), title: t.value.trim(), deadline: dl.value }).then(function () {
          JP.toast('관심 공고에 넣었어요'); reload();
        }, JP.fail);
      }));
  }

  // ── 합격 사례 (#/cases) ──
  JP.reg('cases', function (box, arg) {
    var comp = arg ? decodeURIComponent(arg) : '';
    JP.busy(box);
    JP.api('cases?company=' + encodeURIComponent(comp)).then(function (d) {
      box.textContent = '';
      var tree = h('div');
      Object.keys(d.tree || {}).forEach(function (cat) {
        tree.appendChild(h('details', { cls: 'jp-item', open: true },
          h('summary', { style: 'font-weight:700;cursor:pointer', text: (d.cats[cat] || cat) }),
          h('div', { cls: 'jp-row', style: 'margin-top:6px' }, Object.keys(d.tree[cat]).map(function (c) {
            return JP.link(c + ' (' + d.tree[cat][c] + ')', '#/cases/' + encodeURIComponent(c), 'jp-btn sm ' + (c === comp ? 'on' : 'ghost'));
          }))));
      });
      box.appendChild(JP.card('분야별 합격 사례 탐색',
        h('p', { cls: 'jp-lead', text: '회사를 선택하면 공개 합격자 스펙을 보고 내 스펙과 AI로 비교할 수 있어요.' }),
        Object.keys(d.tree || {}).length ? tree : h('p', { cls: 'jp-sub', text: '아직 모은 합격 사례가 없어요 (매주 월요일 05:50 자동 수집 · 아래에서 직접 넣을 수도 있어요).' })));

      if (comp) {
        var cmpOut = h('div');
        box.appendChild(JP.card(
          h('h2', { cls: 'jp-h' }, h('span', { text: comp + (d.similar ? ' · 비슷한 회사 사례' : ' 합격 사례') }), JP.tag((d.items || []).length + '건', 'ac')),
          JP.btn('내 스펙과 AI 비교하기', function () {
            cmpOut.textContent = '내 스펙과 비교하는 중…';
            JP.api('cases/compare', { company: comp, role: '' }).then(function (r) {
              cmpOut.textContent = '';
              cmpOut.appendChild(h('div', { cls: 'jp-h3', text: '보완할 점' }));
              cmpOut.appendChild(h('ol', { cls: 'jp-list' }, (r.gaps || []).map(function (g) { return h('li', { text: g.what + ' — ' + g.why + ' → ' + g.todo }); })));
              cmpOut.appendChild(h('div', { cls: 'jp-h3', text: '내 강점' }));
              cmpOut.appendChild(h('ul', { cls: 'jp-list' }, (r.strengths || []).map(function (s) { return h('li', { text: s }); })));
            }, function (e) { cmpOut.textContent = e.message; });
          }, 'full'),
          cmpOut,
          (d.items || []).map(function (c) {
            return h('div', { cls: 'jp-case' },
              h('div', { cls: 'jp-job-h' }, h('b', { text: (c.company || '') + ' · ' + (c.role || '') }), d.similar ? JP.tag('비슷한 회사') : null),
              ['school', 'major', 'gpa', 'english', 'exp', 'certs', 'questions', 'prep'].filter(function (k) { return c[k]; }).map(function (k) {
                return h('div', { cls: 'jp-kv' }, h('span', { text: ({ school: '학교', major: '전공', gpa: '학점', english: '영어', exp: '경험', certs: '자격증', questions: '면접 질문', prep: '준비 기간' })[k] }), h('span', { text: c[k] }));
              }),
              JP.link('원본 출처 ↗', c.url, 'jp-mini'));
          })));
      }

      box.appendChild(JP.card('공식 이력서 본보기', (d.resumes || []).map(function (r) {
        return h('div', { cls: 'jp-item' }, JP.link(r.label + ' ↗', r.url), r.summary ? h('div', { cls: 'jp-sub', text: r.summary }) : null);
      })));

      var u = h('input', { cls: 'jp-in', placeholder: 'https:// 공개 합격 후기 글 주소' }), cc = h('input', { cls: 'jp-in', placeholder: '회사 이름', value: comp });
      box.appendChild(h('details', { cls: 'card jp-card' }, h('summary', { text: '합격 사례 직접 넣기' }), u, cc,
        JP.btn('읽고 저장하기', function () { JP.api('cases/add', { url: u.value.trim(), company: cc.value.trim() }).then(function () { JP.toast('저장했어요'); JP.rerender(); }, JP.fail); })));
    }, function (e) { JP.busy(box, e.message); });
  });
})();
