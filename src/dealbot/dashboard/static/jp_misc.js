/* 취준 내 소개 · 학사·졸업 · 자료함 · 설정. 데이터 없음 — 모두 /dashboard/api/jobprep/… */
(function () {
  'use strict';
  var JP = window.JP, h = JP.h;
  var GP = { 'A+': 4.3, A0: 4.0, 'A-': 3.7, 'B+': 3.3, B0: 3.0, 'B-': 2.7, 'C+': 2.3, C0: 2.0, 'C-': 1.7, 'D+': 1.3, D0: 1.0, 'D-': 0.7, F: 0 };

  // ── 내 소개 (#/me) ──
  JP.reg('me', function (box) {
    JP.busy(box);
    JP.api('profile').then(function (d) {
      box.textContent = '';
      // 1) 스펙 요약 (가장 자주 확인)
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '내 스펙 요약' }), JP.tag('v' + d.ver, 'ac')),
        h('p', { cls: 'jp-lead', text: '공고 AI 적합도(★), 합격 사례 비교, AI 코치 답변에 자동으로 반영돼요.' }),
        h('p', { cls: 'jp-text', text: d.summary })));

      // 2) AI 자기소개
      var out = h('div');
      function showIntro(i) {
        out.textContent = '';
        [['한 줄 소개 (한국어)', i.one_liner_ko], ['One-liner (EN)', i.one_liner_en], ['1분 자기소개 (한국어)', i.pitch_ko], ['1-minute pitch (EN)', i.pitch_en]].forEach(function (x) {
          out.appendChild(h('div', { cls: 'jp-item' },
            h('div', { cls: 'jp-between' }, h('b', { text: x[0] }), JP.btn('복사', function () { JP.copy(x[1]); }, 'ghost sm')),
            h('div', { cls: 'jp-text', text: x[1] })));
        });
      }
      if (d.intro) showIntro(d.intro);
      else out.appendChild(h('p', { cls: 'jp-sub', text: '내 스펙을 바탕으로 한/영 한 줄 소개와 1분 자기소개를 만들어 드려요.' }));
      box.appendChild(JP.card('AI 자기소개 만들기', out, JP.btn(d.intro ? '다시 만들기 (AI)' : '자기소개 만들기 (AI)', function () {
        out.textContent = '자기소개를 쓰는 중…';
        JP.api('profile/intro', {}).then(function (r) { showIntro(r.intro); }, function (e) { out.textContent = e.message; });
      }, 'ghost')));

      // 3) 상세 정보 수정
      var ins = {};
      var grid = h('div', { cls: 'jp-grid-form' }, (d.fields || []).map(function (f) {
        ins[f.k] = h('textarea', { cls: 'jp-in', rows: f.v.length > 50 ? 3 : 1 });
        ins[f.k].value = f.v;
        return h('label', { cls: 'jp-field' }, h('span', { text: f.label }), ins[f.k]);
      }));
      box.appendChild(JP.card('상세 프로필 수정',
        h('p', { cls: 'jp-sub', text: '바꾸고 저장하면 열린 공고의 AI 적합도도 천천히 다시 계산해요.' }),
        grid,
        JP.btn('프로필 저장하기', function () {
          var body = {}; Object.keys(ins).forEach(function (k) { body[k] = ins[k].value; });
          JP.api('profile', { fields: body }).then(function (r) {
            JP.toast(r.changed ? '저장했어요 — 공고 적합도를 다시 볼게요' : '바뀐 내용이 없어요');
            JP.rerender();
          }, JP.fail);
        }, 'full')));
    }, function (e) { JP.busy(box, e.message); });
  });

  // ── 학사 · 졸업 (#/acad) ──
  function gpa(cs) {
    var p = 0, c = 0;
    cs.forEach(function (x) { var g = GP[String(x.grade || '').toUpperCase()]; if (g === undefined) return; p += g * (+x.credits || 0); c += +x.credits || 0; });
    return c ? Math.round(p / c * 100) / 100 : null;
  }

  JP.reg('acad', function (box) {
    JP.busy(box);
    JP.api('acad').then(function (d) {
      box.textContent = '';
      var totalBar = (d.bars || []).filter(function (b) { return b.area === '총'; })[0] || {};
      var gpa45 = d.gpa === null ? null : Math.round(d.gpa * 4.5 / 4.3 * 100) / 100;
      var u = d.upper, g = d.ge, m = d.military;
      var draftBox = h('div');

      // 1) 상단 학사 핵심 요약 히어로
      box.appendChild(h('section', { cls: 'card jp-card hero' },
        h('h2', { cls: 'jp-h', text: '학사 · 졸업 한눈에' }),
        h('div', { cls: 'jp-stats c3' },
          JP.stat('현재 평점', d.gpa === null ? '-' : d.gpa + ' / 4.3', gpa45 !== null ? '4.5 환산 ' + gpa45 : '과목 입력 필요', null, 'ac'),
          JP.stat('이수 학점', (totalBar.done || 0) + (totalBar.need ? '/' + totalBar.need : ''), '들은 과목 ' + d.courses.length + '개' + (totalBar.pending ? ' · 예정 +' + totalBar.pending : ''), null, ''),
          JP.stat('실제 남은 학점', String(d.real_left), u.extra ? '상위 단위 +' + u.extra + ' 포함' : '졸업까지 남은 학점', null, d.real_left ? '' : 'gr'))));

      // 2) 남은 학점 상세
      box.appendChild(JP.card('남은 학점 현황 (진하게 = 끝 · 옅게 = 수강 중·계획)',
        d.bars.map(function (b) { return JP.bar(b.done, b.need, b.area + (b.left !== null ? ' (남음 ' + b.left + ')' : ''), b.pending); }),
        JP.bar(u.done, u.need, '3000·4000단위' + (u.short ? ' (모자람 ' + u.short + ')' : ''), u.pending),
        u.extra ? h('p', { cls: 'jp-warn', text: '3000·4000단위 조건 때문에 ' + u.extra + '학점이 더 필요해요 — 남은 과목은 가급적 3000/4000단위로 채우세요.' }) : null,
        d.required_missing.length ? h('div', { cls: 'jp-item' }, h('b', { text: '아직 안 들은 전공기초·전필' }), d.required_missing.map(function (r) {
          return h('div', { cls: r.note ? 'jp-warn' : 'jp-sub', text: r.code + ' ' + r.name + (r.pending ? ' (예정)' : '') + (r.note ? ' — ' + r.note : '') });
        })) : null,
        h('p', { cls: 'jp-sub', text: '소속변경 전 EEE 과목은 전공 인정 · CEE 과목은 일반선택 · 최소 이수 학기 없음' }),
        reqForm(d)));

      // 3) 교양 6영역 & 군강좌
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '교양 6영역' }), JP.tag('완료 ' + g.done + '/' + g.need + ' · 예정 포함 ' + g.with_pending, g.ok_if_plan ? 'on' : 'warn')),
        h('div', { cls: 'jp-chips' }, g.areas.map(function (a) { return JP.tag(a.area + (a.state === 'done' ? ' ✓' : a.state ? ' (예정)' : ''), a.state === 'done' ? 'on' : a.state ? 'ac' : ''); })),
        g.missing.length ? h('p', { cls: g.ok_if_plan ? 'jp-sub' : 'jp-warn', text: '비어 있는 영역: ' + g.missing.join(' · ') + (g.ok_if_plan ? ' (계획대로 서로 다른 영역을 채우면 충족)' : '') }) : null));

      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '군강좌 (P/NP · 평점 제외)' }), JP.tag(m.used + ' / ' + m.total + '학점', m.over ? 'urg' : 'ac')),
        m.terms.map(function (t) { return h('div', { cls: t.over ? 'jp-warn' : 'jp-sub', text: t.term + ': ' + t.credits + '학점' + (t.over ? ' — 학기당 ' + m.per_term + '학점 초과' : '') }); }),
        m.over ? h('p', { cls: 'jp-warn', text: '군강좌 총 상한을 넘었어요.' }) : null));

      // 4) 수강 계획 & 재수강
      box.appendChild(planCard(d));
      box.appendChild(retakeCard(d));

      // 5) 성적표 올리기 & 과목 직접 수정
      function edit(rows) {
        draftBox.textContent = '';
        var t = h('div', { cls: 'jp-table' });
        function row(c) {
          var st = h('select', { cls: 'jp-sel', 'data-k': 'status' }, [['done', '끝'], ['in_progress', '수강 중'], ['planned', '계획']].map(function (o) {
            var e = h('option', { value: o[0], text: o[1] }); if ((c.status || 'done') === o[0]) e.selected = true; return e;
          }));
          var ge = h('select', { cls: 'jp-sel', 'data-k': 'ge_area' }, [''].concat(d.ge6).map(function (ga) {
            var e = h('option', { value: ga, text: ga || '6영역 —' }); if ((c.ge_area || '') === ga) e.selected = true; return e;
          }));
          var r = h('div', { cls: 'jp-trow', 'data-id': c.id === undefined ? '' : c.id },
            ['name', 'credits', 'grade', 'area', 'term'].map(function (k) { return h('input', { cls: 'jp-in sm', value: c[k] === undefined ? '' : c[k], 'data-k': k, placeholder: k }); }),
            st, ge,
            h('label', { cls: 'jp-sub' }, h('input', { type: 'checkbox', 'data-k': 'military', checked: !!c.military }), '군'),
            h('label', { cls: 'jp-sub' }, h('input', { type: 'checkbox', 'data-k': 'no_retake', checked: !!c.no_retake }), '재수강 안 함'),
            h('input', { type: 'hidden', 'data-k': 'retake', value: c.retake ? '1' : '' }),
            JP.btn('×', function () { r.remove(); }, 'ghost sm'));
          t.appendChild(r);
        }
        rows.forEach(row);
        draftBox.appendChild(h('p', { cls: 'jp-sub', text: '읽은 표를 확인하고 틀린 곳만 고친 뒤 "맞아요 (저장)"를 눌러주세요.' }));
        draftBox.appendChild(t);
        draftBox.appendChild(h('div', { cls: 'jp-row' },
          JP.btn('줄 더하기', function () { row({}); }, 'ghost sm'),
          JP.btn('맞아요 (저장)', function () {
            var cs = Array.prototype.map.call(t.querySelectorAll('.jp-trow'), function (r) {
              var o = {};
              Array.prototype.forEach.call(r.querySelectorAll('input,select'), function (i) {
                var k = i.getAttribute('data-k'); if (!k) return;
                o[k] = i.type === 'checkbox' ? (i.checked ? 1 : 0) : i.value;
              });
              o.credits = +o.credits || 0; o.retake = o.retake ? 1 : 0;
              var id = r.getAttribute('data-id'); if (id) o.id = +id;
              return o;
            });
            JP.api('acad/courses', { courses: cs }).then(function () { JP.toast('과목을 저장했어요'); JP.rerender(); }, JP.fail);
          }, 'sm')));
      }

      var file = h('input', { type: 'file', accept: 'image/*', multiple: true });
      var upCard = h('details', { cls: 'card jp-card', open: !d.courses.length },
        h('summary', { text: '성적표 사진 올리기 · 들은 과목 수정 (' + d.courses.length + '개)' }),
        h('p', { cls: 'jp-sub', text: '성적표나 졸업 자가진단 캡처를 올리면 AI가 표로 읽어 드려요.' }),
        file,
        h('div', { cls: 'jp-row' },
          JP.btn('사진 올리고 읽기', function () {
            var fs = Array.prototype.slice.call(file.files || []); if (!fs.length) { JP.toast('사진을 먼저 골라 주세요'); return; }
            draftBox.textContent = '사진을 올리는 중…';
            Promise.all(fs.map(function (f) { return JP.upload('acad', '', f); })).then(function (rs) {
              draftBox.textContent = '과목 표를 읽는 중…';
              return JP.api('acad/parse', { doc_ids: rs.map(function (r) { return r.doc_id; }) });
            }).then(function (r) { edit(r.draft.courses || []); }, function (e) { draftBox.textContent = e.message; });
          }, 'sm'),
          JP.btn('저장된 과목 직접 고치기', function () { edit(d.courses); }, 'ghost sm')),
        draftBox);
      box.appendChild(upCard);
    }, function (e) { JP.busy(box, e.message); });
  });

  function reqForm(d) {
    var ins = {};
    return h('details', { style: 'margin-top:8px' }, h('summary', { cls: 'jp-sub', text: '졸업 기준 학점 수정 (자가진단 숫자)' }),
      ['교양', '전필', '전선', '기타', '총', 'term_max'].map(function (k) {
        ins[k] = h('input', { cls: 'jp-in sm', type: 'number', value: d.req[k] === undefined ? '' : d.req[k] });
        return h('label', { cls: 'jp-field' }, h('span', { text: k === 'term_max' ? '학기 최대 학점' : k }), ins[k]);
      }),
      JP.btn('기준 저장', function () {
        var b = {}; Object.keys(ins).forEach(function (k) { if (ins[k].value !== '') b[k] = +ins[k].value; });
        JP.api('acad/req', b).then(function () { JP.toast('졸업 기준을 저장했어요'); JP.rerender(); }, JP.fail);
      }, 'sm'));
  }

  function planCard(d) {
    var c = JP.card('수강 계획 (복학 후 3학기 · 겨울 계절 없음)');
    var out = h('div');
    d.terms.forEach(function (t) {
      var cs = d.plans[t] || [];
      out.appendChild(h('div', { cls: 'jp-item' },
        h('b', { text: t + ' · ' + cs.reduce(function (s, x) { return s + (+x.credits || 0); }, 0) + '학점' }),
        cs.length ? cs.map(function (x) { return h('div', { cls: 'jp-sub', text: x.name + ' (' + x.credits + '학점 · ' + x.area + ')' }); }) : h('div', { cls: 'jp-sub', text: '아직 계획 없음' })));
    });
    c.appendChild(out);
    var sug = h('div');
    c.appendChild(JP.btn('AI 과목 조합 제안받기', function () {
      sug.textContent = '과목 계획을 짜는 중…';
      JP.api('acad/plan', { action: 'suggest' }).then(function (r) {
        sug.textContent = '';
        Object.keys(r.suggest).forEach(function (t) {
          sug.appendChild(h('div', { cls: 'jp-item' }, h('b', { text: t }), r.suggest[t].map(function (x) { return h('div', { text: x.name + ' (' + x.credits + ') — ' + x.why }); })));
        });
        (r.errors || []).forEach(function (e) { sug.appendChild(h('p', { cls: 'jp-warn', text: e })); });
        sug.appendChild(JP.btn('이대로 저장하기', function () { JP.api('acad/plan', { terms: r.suggest, force: true }).then(function () { JP.rerender(); }, JP.fail); }, 'sm'));
      }, function (e) { sug.textContent = e.message; });
    }, 'ghost sm'));
    c.appendChild(sug);
    return c;
  }

  function retakeCard(d) {
    var cap = GP[d.retake_max] === undefined ? 4.0 : GP[d.retake_max];
    var out = h('p', { cls: 'jp-text' });
    var sels = [], list = h('div');
    d.courses.forEach(function (c) {
      var s = h('select', { cls: 'jp-sel' }, [h('option', { value: '', text: '그대로' })].concat(Object.keys(GP).map(function (g) { return h('option', { value: g, text: g }); })));
      s.addEventListener('change', calc); sels.push([c, s]);
      list.appendChild(h('div', { cls: 'jp-between jp-item' }, h('span', { text: c.name + ' (' + c.grade + ')' }), s));
    });
    function calc() {
      var now = gpa(d.courses);
      var next = gpa(sels.map(function (p) {
        if (!p[1].value) return p[0];
        var g = Math.min(GP[p[1].value], cap);
        var k = Object.keys(GP).filter(function (x) { return GP[x] === g; })[0];
        return { credits: p[0].credits, grade: k };
      }));
      out.textContent = '지금 ' + (now === null ? '-' : now + ' (4.5 환산 ' + (Math.round(now * 4.5 / 4.3 * 100) / 100) + ')') +
        ' → 재수강 뒤 ' + (next === null ? '-' : next + ' (4.5 환산 ' + (Math.round(next * 4.5 / 4.3 * 100) / 100) + ')');
    }
    calc();
    var r = d.retake, auto = h('div');
    var plus = h('input', { type: 'checkbox', onchange: drawAuto });
    function drawAuto() {
      var x = plus.checked ? r.bplus : r.b0, L = x.load;
      auto.textContent = '';
      auto.appendChild(h('p', { cls: 'jp-info-banner', text: '추천 상위 ' + x.top.length + '과목을 ' + r.max + ' 받으면 → 평점 ' +
        (x.after === null ? '-' : x.after + ' (4.5 환산 ' + x.after45 + ')') + ' (현재 ' + (r.now === null ? '-' : r.now) + ')' }));
      if (!x.cands.length) auto.appendChild(h('p', { cls: 'jp-sub', text: '재수강 후보 과목이 없어요.' }));
      x.cands.forEach(function (c) {
        var top = x.top.indexOf(c.id) >= 0;
        auto.appendChild(h('div', { cls: 'jp-row' + (top ? '' : ' jp-sub') },
          JP.tag(top ? '추천' : '후보', top ? 'on' : ''),
          h('span', { text: c.name + ' (' + c.grade + ' · ' + c.credits + '학점 · 이득 +' + c.gain + ')' })));
      });
      if (L.per_term !== null) {
        auto.appendChild(h('p', { cls: L.over ? 'jp-warn' : 'jp-sub', text: '학기당 부담: 남은 ' + L.left_credits + '학점 + 재수강 ' + L.retake_credits +
          '학점 ÷ ' + L.terms + '학기 = ' + L.per_term + '학점' + (L.over ? ' (최대 ' + L.term_max + '학점 초과)' : '') }));
      }
    }
    drawAuto();
    return JP.card(
      h('h2', { cls: 'jp-h' }, h('span', { text: '재수강 시뮬레이터' }), JP.tag(r.left + '/' + r.total + '회 남음 · 최고 ' + r.max, 'ac')),
      h('p', { cls: 'jp-sub' }, r.note + ' · ', JP.link('학교 안내 ↗', r.src)),
      h('label', { cls: 'jp-row' }, plus, ' B+ 과목도 후보에 포함 (기본은 B0 이하)'),
      auto,
      h('details', null, h('summary', { cls: 'jp-sub', text: '과목 직접 골라 평점 계산해 보기' }), list, out));
  }

  // ── 자료함 (#/lib) ──
  JP.reg('lib', function (box, arg) {
    var tag = arg ? decodeURIComponent(arg) : '';
    JP.busy(box);
    JP.api('lib?tag=' + encodeURIComponent(tag)).then(function (d) {
      box.textContent = '';
      var qIn = h('input', { cls: 'jp-in', type: 'search', placeholder: '자료 제목·메모 검색…' });
      var listBox = h('div');

      var t = h('input', { cls: 'jp-in', placeholder: '제목' }), u = h('input', { cls: 'jp-in', placeholder: 'https:// 링크 (선택)' }),
        b = h('textarea', { cls: 'jp-in', rows: 3, placeholder: '메모 내용' }), tg = h('input', { cls: 'jp-in', placeholder: '꼬리표 (쉼표로 구분 · 예: 코딩, 영어)' });
      box.appendChild(h('details', { cls: 'card jp-card' }, h('summary', { text: '+ 새 자료·메모 추가하기' }), t, u, b, tg,
        JP.btn('자료함에 저장', function () {
          JP.api('lib/add', { kind: u.value ? 'link' : 'note', title: t.value, url: u.value.trim(), body: b.value, tags: tg.value.split(',').map(function (x) { return x.trim(); }).filter(Boolean), src_tab: 'lib' })
            .then(function () { JP.toast('저장했어요'); JP.rerender(); }, JP.fail);
        })));

      var chips = h('div', { cls: 'jp-chips' },
        JP.link('전체 (' + d.items.length + ')', '#/lib', 'jp-btn sm ' + (!tag ? 'on' : 'ghost')),
        (d.tags || []).map(function (x) { return JP.link(x[0] + ' ' + x[1], '#/lib/' + encodeURIComponent(x[0]), 'jp-btn sm ' + (tag === x[0] ? 'on' : 'ghost')); }));
      box.appendChild(JP.card(null, qIn, chips));
      box.appendChild(listBox);

      function drawItems() {
        listBox.textContent = '';
        var kw = (qIn.value || '').trim().toLowerCase();
        var items = (d.items || []).filter(function (it) {
          if (!kw) return true;
          return ((it.title || '') + ' ' + (it.body || '') + ' ' + (it.tags || []).join(' ')).toLowerCase().indexOf(kw) >= 0;
        });
        if (!items.length) {
          listBox.appendChild(JP.card('저장된 자료가 없어요', h('p', { cls: 'jp-sub', text: 'AI 코치 답변이나 영어 교정에서 "자료함에 저장"을 누르면 여기에 모여요.' })));
          return;
        }
        items.forEach(function (it) {
          var sum = h('div', { cls: 'jp-sub' });
          listBox.appendChild(JP.card(null,
            h('div', { cls: 'jp-between' }, h('b', { text: it.title }), h('span', { cls: 'jp-sub', text: JP.when(it.at) })),
            it.url ? h('div', { style: 'margin:4px 0' }, JP.link(it.url, it.url)) : null,
            it.body ? h('div', { cls: 'jp-text', text: it.body }) : null,
            (it.tags && it.tags.length) ? h('div', { cls: 'jp-row' }, it.tags.map(function (tg2) { return JP.tag(tg2, 'ac'); })) : null,
            h('div', { cls: 'jp-row' },
              it.body ? JP.btn('AI 3줄 요약', function () { sum.textContent = '요약하는 중…'; JP.api('lib/summary', { id: it.id }).then(function (r) { sum.textContent = r.summary; }, function (e) { sum.textContent = e.message; }); }, 'ghost sm') : null,
              JP.btn('삭제', function () { JP.api('lib/del', { id: it.id }).then(function () { JP.rerender(); }, JP.fail); }, 'ghost sm')),
            sum));
        });
      }
      qIn.addEventListener('input', drawItems);
      drawItems();
    }, function (e) { JP.busy(box, e.message); });
  });

  // ── 설정 (#/set) ──
  JP.reg('set', function (box) {
    JP.busy(box);
    JP.api('settings').then(function (d) {
      box.textContent = '';
      var s = d.spend, c = d.caps;
      var dayPct = s.claude.day_cap ? Math.round(s.claude.today * 100 / s.claude.day_cap) : 0;
      var monPct = c.claude_month ? Math.round(s.claude.month * 100 / c.claude_month) : 0;

      // 1) AI 예산 게이지
      box.appendChild(JP.card('AI 사용량 · 예산',
        h('div', { cls: 'jp-between' }, h('span', { text: 'Claude 오늘' }), h('b', { text: '$' + s.claude.today.toFixed(2) + ' / $' + s.claude.day_cap })),
        JP.prog(dayPct, dayPct >= 90 ? 'urg' : dayPct >= 70 ? 'warn' : ''),
        h('div', { cls: 'jp-between', style: 'margin-top:8px' }, h('span', { text: 'Claude 이번 달' }), h('b', { text: '$' + s.claude.month.toFixed(2) + ' / $' + c.claude_month })),
        JP.prog(monPct, monPct >= 90 ? 'urg' : monPct >= 70 ? 'warn' : ''),
        h('p', { cls: 'jp-sub', text: '빠른 일: ' + d.models.fast + ' · 깊은 일: ' + d.models.good + ' · 밤 사다리 준비 하루 $' + c.ladder_day + (s.claude.key ? '' : ' · API 키 없음') }),
        s.gemini.key === 'own' ? h('p', { cls: 'jp-sub', text: '무료 Gemini 키 사용 중 · 오늘 fast ' + s.gemini.fast + '/' + c.gemini_calls.fast + ' · good ' + s.gemini.good + '/' + c.gemini_calls.good }) : null));

      // 2) 복무 중 모드 스위치
      var svc = h('input', { type: 'checkbox', checked: d.service_mode, onchange: function (ev) { JP.api('code/mode', { service: ev.target.checked }).then(function () { JP.toast('학습 모드를 바꿨어요'); }, JP.fail); } });
      box.appendChild(JP.card('코딩 학습 모드',
        h('label', { cls: 'jp-row' }, svc, h('span', { text: '복무 중 모드 (개념 + 종이 풀이 · 자기 채점 위주)' })),
        h('p', { cls: 'jp-sub', text: '코딩 탭 상단에서도 바로 전환할 수 있어요.' })));

      // 3) 일정 · 지원 창
      box.appendChild(JP.card('주요 일정 · 지원 창',
        (d.windows || []).map(function (w) { return h('div', { cls: 'jp-item', text: w.label + ': ' + w.start + ' ~ ' + w.end + (w.guess === '1' ? ' (추정)' : '') }); }),
        h('p', { cls: 'jp-sub', text: '전역 ' + d.discharge + ' · 코딩 목표 ' + d.book_finish_by + ' · 재수강 최고 학점 ' + d.retake_max })));

      // 4) 공고 수집 상태
      var src = Object.keys(d.sources || {}).map(function (k) {
        var x = d.sources[k];
        return h('div', { cls: 'jp-sub', text: k + ': ' + (x.until && x.until * 1000 > Date.now() ? '일시 쉼 (' + x.why + ')' : x.why ? '실패 ' + x.n + '회 (' + x.why + ')' : '정상') });
      });
      var last = d.collect_last || {};
      box.appendChild(JP.card('공고 자동 수집',
        h('p', { text: last.at ? '마지막 수집 ' + JP.when(last.at) : '아직 수집 기록 없음 (매일 06:00 자동)' }),
        Object.keys(last.boards || {}).map(function (k) {
          var b = last.boards[k];
          return h('div', { cls: 'jp-sub', text: k + ': ' + (b.ok ? '새 ' + b.new + ' · 닫힘 ' + b.closed + ' · 규칙 밖 ' + b.rule_out : '실패 ' + b.why) });
        }),
        h('details', null, h('summary', { cls: 'jp-sub', text: '출처별 상태 보기' }), src.length ? src : h('p', { cls: 'jp-sub', text: '기록 없음' })),
        JP.btn('지금 공고 수집하기 (하루 2회)', function () { JP.api('jobs/collect', {}).then(function (r) { JP.toast('수집 시작 · 오늘 ' + r.left + '회 남음'); }, JP.fail); }, 'ghost sm')));

      // 5) 서버 상태 & 제외 목록
      box.appendChild(JP.card('서버 기능 상태',
        h('div', { cls: 'jp-row' },
          JP.tag('코드 격리: ' + (d.sandbox.strong ? '안전(systemd)' : d.sandbox.mode === 'off' ? '꺼짐' : d.sandbox.mode === 'rlimit' ? '시험(rlimit)' : '미지원'), d.sandbox.strong ? 'on' : 'warn'),
          JP.tag('발음 모델: ' + (d.pron_ready ? '준비됨' : '미설치'), d.pron_ready ? 'on' : 'warn')),
        d.busy ? h('p', { cls: 'jp-sub', text: '지금 실행 중인 작업: ' + d.busy }) : null));

      box.appendChild(h('details', { cls: 'card jp-card' }, h('summary', { text: '숨긴 공고·회사 제외 목록 (' + (d.exclusions || []).length + ')' }),
        (d.exclusions || []).length ? d.exclusions.map(function (e) {
          return h('div', { cls: 'jp-between jp-item' }, h('span', { text: e.label }), JP.btn('되돌리기', function () { JP.api('jobs/restore', { id: e.id }).then(function () { JP.rerender(); }, JP.fail); }, 'ghost sm'));
        }) : h('p', { cls: 'jp-sub', text: '숨긴 항목이 없어요.' })));

      box.appendChild(h('details', { cls: 'card jp-card' }, h('summary', { text: '최근 자동 백그라운드 작업 로그' }),
        (d.runs || []).length ? d.runs.map(function (r) { return h('div', { cls: 'jp-sub', text: JP.when(r.at) + ' ' + r.name + ' (' + r.s + '초) ' + JSON.stringify(r.result).slice(0, 120) }); })
          : h('p', { cls: 'jp-sub', text: '아직 실행 로그가 없어요.' })));
    }, function (e) { JP.busy(box, e.message); });
  });
})();
