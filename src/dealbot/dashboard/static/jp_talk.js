/* 취준 영어·발음 · 스피치·인문학 — 녹음은 브라우저 MediaRecorder → /dashboard/api/jobprep/upload (로그인 아래). */
(function () {
  'use strict';
  var JP = window.JP, h = JP.h;

  function recorder(kind, ref, onDone, maxS) {
    var state = { rec: null, chunks: [], t: null };
    var b = JP.btn('● 녹음 시작', toggle, 'sm');
    var audio = h('audio', { controls: true, hidden: true });
    function toggle() {
      if (state.rec) { state.rec.stop(); return; }
      if (!navigator.mediaDevices || !window.MediaRecorder) { JP.toast('이 브라우저는 녹음을 지원하지 않아요'); return; }
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
        var mime = ['audio/webm', 'audio/mp4', 'audio/ogg'].filter(function (m) { return MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(m); })[0];
        var rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
        state.rec = rec; state.chunks = [];
        rec.ondataavailable = function (e) { if (e.data && e.data.size) state.chunks.push(e.data); };
        rec.onstop = function () {
          clearTimeout(state.t);
          stream.getTracks().forEach(function (t) { t.stop(); });
          var blob = new Blob(state.chunks, { type: (rec.mimeType || mime || 'audio/webm').split(';')[0] });
          state.rec = null; b.textContent = '● 녹음 시작';
          audio.src = URL.createObjectURL(blob); audio.hidden = false;
          b.disabled = true;
          JP.upload(kind, ref, blob).then(function (d) { b.disabled = false; onDone(d); }, function (e) { b.disabled = false; JP.fail(e); });
        };
        rec.start(); b.textContent = '■ 녹음 멈춤';
        state.t = setTimeout(function () { if (state.rec) state.rec.stop(); }, (maxS || 15) * 1000);
      }, function () { JP.toast('마이크 권한을 허용해 주세요'); });
    }
    return h('div', { cls: 'jp-rec' }, b, audio);
  }
  JP.recorder = recorder;

  function pauseBars(mine, ref) {
    var max = Math.max(mine || 0, ref || 0, 0.1);
    return h('div', { cls: 'jp-pair' },
      h('div', { cls: 'jp-bar' }, h('div', { cls: 'jp-bar-l', text: '원본 쉼' }), h('div', { cls: 'jp-bar-t' }, h('div', { cls: 'jp-bar-f', style: 'width:' + Math.round((ref || 0) * 100 / max) + '%' })), h('div', { cls: 'jp-bar-n', text: (ref || 0).toFixed(2) + '초' })),
      h('div', { cls: 'jp-bar' }, h('div', { cls: 'jp-bar-l', text: '내 쉼' }), h('div', { cls: 'jp-bar-t' }, h('div', { cls: 'jp-bar-f me', style: 'width:' + Math.round((mine || 0) * 100 / max) + '%' })), h('div', { cls: 'jp-bar-n', text: (mine || 0).toFixed(2) + '초' })));
  }

  // ── 스피치 · 인문학 (#/speech) ──
  JP.reg('speech', function (box) {
    JP.busy(box);
    JP.api('speech').then(function (d) {
      box.textContent = '';
      if (d.last && d.last.ok === false) box.appendChild(h('p', { cls: 'jp-warn', text: '이번 주 자동 카드 안내: ' + d.last.why }));

      var intro = JP.card('스피치 리듬 연습',
        h('p', { cls: 'jp-lead', text: '원본의 말 빠르기와 반전 직전 쉼(초)을 따라 녹음해 비교하는 연습이에요.' }));
      if (!d.cards.length) {
        intro.appendChild(h('p', { cls: 'jp-sub', text: '아직 카드가 없어요 (매주 월요일 05:30 자동 생성 · 아래에 유튜브 주소를 붙여 직접 만들 수도 있어요).' }));
      }
      box.appendChild(intro);

      d.cards.forEach(function (c, idx) {
        var res = h('div');
        function show(r) {
          res.textContent = '';
          res.appendChild(h('div', { cls: 'jp-sub', text: '말 빠르기 ' + (r.wps || 0) + ' 낱말/초 (원본 ' + (r.ref_wps || 0) + ') · 쉼 ' + (r.pauses || []).length + '번' }));
          res.appendChild(pauseBars(r.twist_pause_mine, r.ref_pause));
        }
        if (c.takes && c.takes.length) show(c.takes[0].result);
        var head = h('h2', { cls: 'jp-h' }, h('span', { text: '카드 #' + (idx + 1) }), JP.link('원본 영상 ↗', c.link, 'jp-mini'));
        box.appendChild(JP.card(head,
          h('div', { cls: 'jp-row', style: 'margin:0 0 4px' }, JP.tag('앞부분'), h('span', { cls: 'jp-sub', text: '반전 앞 쉼 ' + (c.pause || 0) + '초 · ' + (c.wps || 0) + ' 낱말/초' })),
          h('div', { cls: 'jp-quote', text: c.setup }),
          h('div', { cls: 'jp-row', style: 'margin:8px 0 4px' }, JP.tag('반전 (Twist)', 'ac')),
          h('div', { cls: 'jp-quote twist', text: c.twist }),
          recorder('speech', c.id, function (r) { show(r.result); }, 20),
          res));
      });

      var u = h('input', { cls: 'jp-in', placeholder: 'https://youtu.be/... (내가 고른 영어 영상)' });
      box.appendChild(h('details', { cls: 'card jp-card' }, h('summary', { text: '유튜브 주소로 카드 직접 만들기' }), u,
        JP.btn('카드 만들기', function () { JP.api('speech/url', { url: u.value.trim() }).then(function () { JP.rerender(); }, JP.fail); })));

      var hm = d.human;
      if (hm) {
        var said = h('textarea', { cls: 'jp-in', rows: 3, placeholder: '30초로 요약해 말한 내용 (받아쓰기 버튼으로 채울 수 있어요)' });
        var rv = h('div', { cls: 'jp-text' });
        var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        var listen = SR ? JP.btn('말로 받아쓰기', function () {
          var r = new SR(); r.lang = 'ko-KR'; r.interimResults = false;
          r.onresult = function (ev) { said.value = Array.prototype.map.call(ev.results, function (x) { return x[0].transcript; }).join(' '); };
          r.start(); setTimeout(function () { try { r.stop(); } catch (e) { /* 끝남 */ } }, 32000);
        }, 'ghost sm') : null;
        box.appendChild(JP.card(
          h('h2', { cls: 'jp-h' }, h('span', { text: '오늘 인문학 · ' + hm.title }), JP.tag('3분 읽기 · 30초 요약', 'ac')),
          h('div', { cls: 'jp-text', text: hm.body }),
          h('div', { cls: 'jp-h3', text: '30초 요약 말하기' }),
          h('p', { cls: 'jp-sub', text: '① 녹음하거나 받아쓰기로 말한 뒤 ② "AI 피드백 받기"를 누르세요.' }),
          recorder('human', hm.day, function () { JP.toast('녹음을 저장했어요'); }, 35),
          h('div', { cls: 'jp-row' }, listen),
          said,
          JP.btn('AI 피드백 받기', function () {
            rv.textContent = '피드백을 정리하는 중…';
            JP.api('human/say', { text: said.value.trim() }).then(function (r) { rv.textContent = r.review; }, function (e) { rv.textContent = e.message; });
          }), rv));
      }
    }, function (e) { JP.busy(box, e.message); });
  });

  // ── 영어 · 발음 (#/eng) ──
  JP.reg('eng', function (box) {
    JP.busy(box);
    Promise.all([JP.api('eng/today'), JP.api('pron/set'), JP.api('pron/history')]).then(function (all) {
      var d = all[0], ps = all[1], hist = all[2];
      box.textContent = '';

      // 1) STEP 1: 오늘의 표현
      var ex = h('input', { cls: 'jp-in', value: d.expr, placeholder: '예: It slipped my mind (오늘 꼭 써볼 표현)' });
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '1단계 · 오늘 연습할 표현' }), JP.tag(d.expr ? '설정됨' : '선택', d.expr ? 'on' : '')),
        h('p', { cls: 'jp-sub', text: '저장하면 아래 AI 통화 프롬프트에 자동으로 들어가서 대화 중 써볼 기회를 만들어 줘요.' }),
        h('div', { cls: 'jp-row' }, ex, JP.btn('저장', function () {
          JP.api('eng/expr', { text: ex.value.trim() }).then(function () { JP.toast('저장했어요 — 프롬프트에 반영됐어요'); JP.rerender(); }, JP.fail);
        }, 'sm'))));

      // 2) STEP 2: 오늘의 AI 통화
      var p = d.persona;
      var callDone = d.sessions && d.sessions.length > 0;
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '2단계 · 오늘의 AI 통화 (20~30분)' }), JP.tag(callDone ? '오늘 완료 ✓' : 'Gemini Live', callDone ? 'on' : 'ac')),
        p ? h('div', { cls: 'jp-row', style: 'margin:0 0 6px' }, JP.tag(p.name, 'ac'), JP.tag(p.accent + ' 억양'), p.kind ? JP.tag(p.kind) : null)
          : h('p', { cls: 'jp-sub', text: '이번 주 통화 상대는 월요일 05:30에 생성돼요 (지금도 기본 규칙 프롬프트를 복사해 쓸 수 있어요).' }),
        p ? h('p', { cls: 'jp-text', text: p.situation }) : null,
        JP.btn('프롬프트 복사하기 (Gemini Live에 붙여넣기)', function () { JP.copy(d.prompt); }, 'full'),
        h('details', { style: 'margin-top:8px' }, h('summary', { cls: 'jp-sub', text: '프롬프트 전문 미리보기' }), h('pre', { cls: 'jp-pre', text: d.prompt }))));

      // 3) STEP 3: 통화 뒤 교정
      var ta = h('textarea', { cls: 'jp-in', rows: 5, placeholder: '통화가 끝난 뒤 대화 기록을 붙여 넣어 주세요 (3만 자까지)' });
      var out = h('div');
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '3단계 · 통화 뒤 표현 교정' }), JP.tag('AI 정리')),
        h('p', { cls: 'jp-sub', text: '내가 말한 문장만 골라 더 자연스러운 표현으로 고쳐 주고, 내일 통화 연습에 자동 반영해요.' }),
        ta,
        JP.btn('대화 교정받기', function () {
          out.textContent = '문장을 분석하는 중…';
          JP.api('eng/after', { text: ta.value }).then(function (r) {
            out.textContent = '';
            (r.fixes || []).forEach(function (f) {
              out.appendChild(h('div', { cls: 'jp-fix' },
                h('div', { cls: 'jp-mine', text: f.mine }),
                h('div', { cls: 'jp-better', text: f.better }),
                h('div', { cls: 'jp-sub', text: f.why }),
                h('button', { type: 'button', cls: 'jp-mini', text: '자료함에 저장', onclick: function () {
                  JP.addToLib({ kind: 'card', title: f.better.slice(0, 60), body: f.mine + ' → ' + f.better + '\n' + f.why, src_tab: 'eng', tags: ['영어'] });
                } })));
            });
            if (r.new_expr && r.new_expr.length) out.appendChild(h('p', { text: '유용한 새 표현: ' + r.new_expr.join(' · ') }));
            if (r.frequent && r.frequent.length) out.appendChild(h('p', { text: '자주 반복되는 실수: ' + r.frequent.join(' · ') }));
            out.appendChild(h('p', { cls: 'jp-sub', text: '오늘 목표 표현: ' + (r.expr_used ? '대화에서 잘 썼어요 ✓' : '아직 안 썼어요') }));
          }, function (e) { out.textContent = e.message; });
        }), out));

      // 4) 발음 연습
      var pbox = JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '발음 집중 연습 (5~10문장)' }), JP.tag(ps.ready ? '채점 가능' : '모델 준비 중', ps.ready ? 'on' : 'warn')));
      if (!ps.ready) pbox.appendChild(h('p', { cls: 'jp-sub', text: '발음 채점 모델을 아직 받지 않았어요 (서버 tools/jobprep_setup.py 실행 필요).' }));
      if (ps.weak && ps.weak.length) {
        pbox.appendChild(h('div', { cls: 'jp-row' }, h('span', { cls: 'jp-sub', text: '집중 보완 소리:' }), ps.weak.map(function (w) { return JP.tag(w, 'warn'); })));
      }
      (ps.sentences || []).forEach(function (s, idx) {
        var res = h('div', { cls: 'jp-sub' });
        function poll(id, n) {
          JP.api('pron/take/' + id).then(function (t) {
            if (t.state === 'done') {
              res.textContent = '';
              res.appendChild(JP.tag('점수 ' + t.score + '점', t.score >= 80 ? 'on' : t.score >= 60 ? 'ac' : 'warn'));
              var g = (t.detail && t.detail.groups) || {};
              var gText = Object.keys(g).map(function (k) { return k + ' ' + g[k]; }).join(' · ');
              if (gText) res.appendChild(h('div', { text: gText }));
              if (t.heard) res.appendChild(h('div', { text: '인식된 소리: ' + t.heard }));
              if (t.detail && t.detail.stress_ok === false) res.appendChild(h('div', { text: '팁: 강세 모음을 조금 더 길게 발음해 보세요.' }));
            } else if (t.state === 'error') res.textContent = t.heard || '채점하지 못했어요';
            else { res.textContent = t.state === 'queued' ? '채점 대기 중…' : '발음 분석 중…'; if (n < 90) setTimeout(function () { poll(id, n + 1); }, 2000); }
          }, function (e) { res.textContent = e.message; });
        }
        pbox.appendChild(h('div', { cls: 'jp-sent' },
          h('div', { style: 'font-weight:600', text: (idx + 1) + '. ' + s.text }),
          ps.ready ? recorder('pron', s.id, function (d2) { poll(d2.take_id, 0); }, 15) : null,
          res));
      });
      box.appendChild(pbox);
      box.appendChild(JP.card('발음 점수 변화', chart(hist.days)));
    }, function (e) { JP.busy(box, e.message); });
  });

  function chart(days) {
    if (!days || days.length < 2) return h('p', { cls: 'jp-sub', text: '2일 이상 발음 연습을 기록하면 추이 그래프가 그려져요.' });
    var W = 320, H = 120, P = 24, n = days.length;
    var pts = days.map(function (d, i) { return [P + i * (W - 2 * P) / (n - 1), H - P - (d.s || 0) * (H - 2 * P) / 100]; });
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg'); svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('class', 'jp-chart'); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', '날짜별 평균 발음 점수');
    var base = document.createElementNS(ns, 'line'); base.setAttribute('x1', P); base.setAttribute('x2', W - P); base.setAttribute('y1', H - P); base.setAttribute('y2', H - P); base.setAttribute('class', 'ax');
    svg.appendChild(base);
    var line = document.createElementNS(ns, 'polyline'); line.setAttribute('points', pts.map(function (p) { return p.join(','); }).join(' ')); line.setAttribute('class', 'ln');
    svg.appendChild(line);
    var last = days[n - 1], lt = document.createElementNS(ns, 'text');
    lt.setAttribute('x', pts[n - 1][0]); lt.setAttribute('y', pts[n - 1][1] - 6); lt.setAttribute('text-anchor', 'end'); lt.textContent = Math.round(last.s || 0) + '점';
    svg.appendChild(lt);
    [days[0], last].forEach(function (d, i) { var t = document.createElementNS(ns, 'text'); t.setAttribute('x', i ? W - P : P); t.setAttribute('y', H - 6); t.setAttribute('text-anchor', i ? 'end' : 'start'); t.setAttribute('class', 'lb'); t.textContent = d.d.slice(5); svg.appendChild(t); });
    return svg;
  }
})();
