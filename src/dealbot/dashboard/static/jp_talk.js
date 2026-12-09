/* 취준 영어·발음 · 스피치·인문학 — 녹음은 브라우저 MediaRecorder → /dashboard/api/jobprep/upload (로그인 아래). */
(function () {
  'use strict';
  var JP = window.JP, h = JP.h;
  var GROUP_KO = { 'r/l': 'R·L 구분', 'th': 'TH 소리', 'f/p': 'F·P 구분', 'v/b': 'V·B 구분', 'z': 'Z 울림', '긴/짧은 모음': '긴·짧은 모음', 'æ/ɛ': '애·에 벌림' };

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

  function pairBar(title, note, refVal, mineVal, unit, digits) {
    var r = Number(refVal) || 0, m = Number(mineVal) || 0;
    var max = Math.max(r, m, 0.1);
    var d = digits === undefined ? 2 : digits;
    return h('div', { cls: 'jp-cmp-box' },
      h('div', { cls: 'jp-between' }, h('b', { cls: 'jp-cmp-t', text: title }), note ? h('span', { cls: 'jp-sub', text: note }) : null),
      h('div', { cls: 'jp-bar' },
        h('div', { cls: 'jp-bar-l', text: '원본' }),
        h('div', { cls: 'jp-bar-t' }, h('div', { cls: 'jp-bar-f', style: 'width:' + Math.round(r * 100 / max) + '%' })),
        h('div', { cls: 'jp-bar-n', text: r.toFixed(d) + unit })),
      h('div', { cls: 'jp-bar' },
        h('div', { cls: 'jp-bar-l', text: '내 녹음' }),
        h('div', { cls: 'jp-bar-t' }, h('div', { cls: 'jp-bar-f me', style: 'width:' + Math.round(m * 100 / max) + '%' })),
        h('div', { cls: 'jp-bar-n', text: m.toFixed(d) + unit })));
  }

  function speechCompare(r) {
    var refP = Number(r.ref_pause) || 0, myP = Number(r.twist_pause_mine) || 0;
    var refW = Number(r.ref_wps) || 0, myW = Number(r.wps) || 0;
    var pDiff = myP - refP;
    var pNote = refP > 0 ? (Math.abs(pDiff) <= 0.15 ? '원본과 비슷해요' : (pDiff > 0 ? '+' + pDiff.toFixed(2) + '초 여유' : pDiff.toFixed(2) + '초 짧음')) : '내 최대 쉼';
    var wNote = '';
    if (refW > 0 && myW > 0) {
      var pct = Math.round(myW * 100 / refW);
      wNote = '원본의 ' + pct + '% · ' + (pct > 115 ? '조금 빠름' : pct < 85 ? '조금 느림' : '적당함');
    } else if (myW > 0) {
      wNote = '쉼 ' + (r.pauses || []).length + '번';
    }
    return h('div', { cls: 'jp-pair' },
      pairBar('반전 직전 쉼', pNote, refP, myP, '초', 2),
      pairBar('말 빠르기', wNote, refW, myW, '단어/초', 1));
  }

  // ── 스피치 · 인문학 (#/speech) ──
  JP.reg('speech', function (box) {
    JP.busy(box);
    JP.api('speech').then(function (d) {
      box.textContent = '';
      if (d.last && d.last.ok === false) {
        box.appendChild(h('p', { cls: 'jp-warn', text: '스피치 자동 생성 실패: ' + (d.last.why || '자막을 받지 못했어요') }));
      }

      var intro = JP.card('스피치 리듬 연습',
        h('p', { cls: 'jp-lead', text: '반전 직전 쉼(초)과 말 빠르기를 원본과 나란히 막대로 비교하며 연습해요.' }));
      if (!d.cards.length) {
        intro.appendChild(h('p', { cls: 'jp-sub', text: '아직 카드가 없어요. 아래에서 유튜브 자막을 붙여 넣으면 바로 연습 카드가 만들어져요.' }));
      }
      box.appendChild(intro);

      d.cards.forEach(function (c, idx) {
        var res = h('div');
        function show(r) {
          res.textContent = '';
          res.appendChild(speechCompare(r));
        }
        if (c.takes && c.takes.length) show(c.takes[0].result);
        var head = h('h2', { cls: 'jp-h' }, h('span', { text: '카드 #' + (idx + 1) }), c.link ? JP.link('원본 영상 ↗', c.link, 'jp-mini') : null);
        box.appendChild(JP.card(head,
          h('div', { cls: 'jp-row', style: 'margin:0 0 4px' }, JP.tag('앞부분'),
            h('span', { cls: 'jp-sub', text: '반전 앞 쉼 ' + (c.pause || 0) + '초 · ' + (c.wps || 0) + ' 단어/초' })),
          h('div', { cls: 'jp-quote', text: c.setup }),
          h('div', { cls: 'jp-row', style: 'margin:8px 0 4px' }, JP.tag('반전 대사', 'ac')),
          h('div', { cls: 'jp-quote twist', text: c.twist }),
          recorder('speech', c.id, function (r) { show(r.result); }, 20),
          res));
      });

      // 유튜브 '스크립트 보기' 자막 붙여넣기 (서버 IP 차단 우회 없이 수동 생성)
      var pUrl = h('input', { cls: 'jp-in', placeholder: '(선택) 유튜브 영상 주소 https://youtu.be/...' });
      var pTxt = h('textarea', { cls: 'jp-in', rows: 5, placeholder: '유튜브 앱에서 [설명 → 스크립트 보기] 자막을 복사해 붙여 넣어 주세요' });
      var pBtn = JP.btn('자막으로 카드 만들기', function () {
        pBtn.disabled = true; pBtn.textContent = '카드 만드는 중…';
        JP.api('speech/transcript', { text: pTxt.value, url: pUrl.value.trim() }).then(function (r) {
          JP.toast('스피치 카드 ' + (r.made || 0) + '장을 만들었어요');
          JP.rerender();
        }, function (e) { pBtn.disabled = false; pBtn.textContent = '자막으로 카드 만들기'; JP.fail(e); });
      }, 'full');
      var pasteBox = h('details', { cls: 'card jp-card', open: !d.cards.length },
        h('summary', { text: '유튜브 자막 붙여넣기로 카드 만들기' }),
        h('p', { cls: 'jp-sub', text: '유튜브 앱 영상 설명 → "스크립트 보기" 내용을 그대로 복사해 넣으면 쉼·속도 기준 카드 3장을 만들어 줘요.' }),
        pUrl, pTxt, pBtn);
      box.appendChild(pasteBox);

      var u = h('input', { cls: 'jp-in', placeholder: 'https://youtu.be/... (공개 영어 영상 주소)' });
      var uBtn = JP.btn('주소로 바로 가져오기', function () {
        uBtn.disabled = true;
        JP.api('speech/url', { url: u.value.trim() }).then(function () { JP.rerender(); }, function (e) { uBtn.disabled = false; JP.fail(e); });
      }, 'ghost full');
      box.appendChild(h('details', { cls: 'card jp-card' }, h('summary', { text: '유튜브 주소로 직접 시도하기' }), u, uBtn));

      // 오늘 인문학
      var hm = d.human;
      if (hm) {
        var said = h('textarea', { cls: 'jp-in', rows: 3, placeholder: '30초로 요약해 말한 내용 (주장 → 근거 → 한 줄 결론)' });
        var rv = h('div', { cls: 'jp-text' });
        if (hm.takes && hm.takes.length && hm.takes[0].review) {
          rv.textContent = hm.takes[0].review;
        }
        var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        var listen = SR ? JP.btn('말로 받아쓰기', function () {
          var r = new SR(); r.lang = 'ko-KR'; r.interimResults = false;
          r.onresult = function (ev) { said.value = Array.prototype.map.call(ev.results, function (x) { return x[0].transcript; }).join(' '); };
          r.start(); setTimeout(function () { try { r.stop(); } catch (e) { /* 끝남 */ } }, 32000);
        }, 'ghost sm') : null;
        var sayBtn = JP.btn('3단 구조 피드백 받기', function () {
          sayBtn.disabled = true;
          rv.textContent = '주장 → 근거 → 한 줄 결론 기준으로 정리하는 중…';
          JP.api('human/say', { text: said.value.trim() }).then(function (r) {
            sayBtn.disabled = false; rv.textContent = r.review;
          }, function (e) { sayBtn.disabled = false; rv.textContent = e.message; });
        }, 'full');
        box.appendChild(JP.card(
          h('h2', { cls: 'jp-h' }, h('span', { text: '오늘 인문학 · ' + hm.title }), JP.tag('3분 읽기 · 30초 요약', 'ac')),
          h('div', { cls: 'jp-text', text: hm.body }),
          h('div', { cls: 'jp-h3', text: '30초 요약 말하기' }),
          h('p', { cls: 'jp-sub', text: '① 주장(핵심 한 문장) → ② 근거(이유·사례) → ③ 한 줄 결론 순서로 말해 보세요.' }),
          recorder('human', hm.day, function () { JP.toast('녹음을 저장했어요'); }, 35),
          listen ? h('div', { cls: 'jp-row' }, listen) : null,
          said, sayBtn, rv));
      } else {
        var hl = d.human_last || {};
        var mkBtn = JP.btn('오늘 인문학 주제 만들기', function () {
          mkBtn.disabled = true; mkBtn.textContent = '주제 만드는 중…';
          JP.api('human/make', {}).then(function () {
            JP.toast('오늘 인문학 주제를 만들었어요');
            JP.rerender();
          }, function (e) { mkBtn.disabled = false; mkBtn.textContent = '오늘 인문학 주제 만들기'; JP.fail(e); });
        }, 'full');
        box.appendChild(JP.card(
          h('h2', { cls: 'jp-h' }, h('span', { text: '오늘 인문학 (1일 1주제)' }), JP.tag('준비 전', 'warn')),
          hl.ok === false ? h('p', { cls: 'jp-warn', text: '최근 생성 실패: ' + (hl.why || '잠시 뒤 다시 시도해 주세요') }) : null,
          h('p', { cls: 'jp-sub', text: '매일 아침 06:30에 오늘 주제가 자동 생성돼요. 지금 바로 만들 수도 있어요.' }),
          mkBtn));
      }
    }, function (e) { JP.busy(box, e.message); });
  });

  // ── 영어 · 발음 (#/eng) ──
  JP.reg('eng', function (box) {
    JP.busy(box);
    Promise.all([JP.api('eng/today'), JP.api('pron/set'), JP.api('pron/history')]).then(function (all) {
      var d = all[0], ps = all[1], hist = all[2];
      box.textContent = '';

      // 0) 오늘 복습할 교정 카드 (1·3·7일 간격)
      if (d.reviews && d.reviews.length) {
        var rlist = h('div');
        function renderReviews(items) {
          rlist.textContent = '';
          if (!items.length) { rlist.appendChild(h('p', { cls: 'jp-ok-banner', text: '오늘 복습할 교정 카드를 다 마쳤어요 ✓' })); return; }
          items.forEach(function (rv) {
            rlist.appendChild(h('div', { cls: 'jp-fix' },
              h('div', { cls: 'jp-row', style: 'margin:0 0 4px' }, JP.tag((rv.gap_days || 1) + '일 복습', 'ac'), rv.day ? h('span', { cls: 'jp-sub', text: rv.day + ' 통화' }) : null),
              h('div', { cls: 'jp-mine', text: rv.mine }),
              h('div', { cls: 'jp-better', text: rv.better }),
              rv.why ? h('div', { cls: 'jp-sub', text: rv.why }) : null,
              h('div', { cls: 'jp-row' },
                JP.btn('기억나요 ✓', function () {
                  JP.api('eng/review', { id: rv.id, ok: true }).then(function (res) { JP.toast(res.done ? '복습 완료!' : '다음 복습으로 넘겼어요'); renderReviews(res.reviews || []); }, JP.fail);
                }, 'on sm'),
                JP.btn('내일 다시 볼래요', function () {
                  JP.api('eng/review', { id: rv.id, ok: false }).then(function (res) { JP.toast('내일 다시 보여 드릴게요'); renderReviews(res.reviews || []); }, JP.fail);
                }, 'ghost sm'))));
          });
        }
        renderReviews(d.reviews);
        box.appendChild(JP.card(
          h('h2', { cls: 'jp-h' }, h('span', { text: '오늘 복습할 표현 카드' }), JP.tag(d.reviews.length + '장', 'ac')),
          h('p', { cls: 'jp-sub', text: '통화에서 고친 문장을 1일 · 3일 · 7일 간격으로 다시 보여 드려요.' }),
          rlist));
      }

      // 1) 1단계: 오늘의 표현
      var ex = h('input', { cls: 'jp-in', value: d.expr, placeholder: '예: It slipped my mind (오늘 꼭 써볼 표현)' });
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '1단계 · 오늘 연습할 표현' }), JP.tag(d.expr ? '설정됨' : '선택', d.expr ? 'on' : '')),
        h('p', { cls: 'jp-sub', text: '저장하면 아래 AI 통화 안내문에 자동으로 들어가서 대화 중 써볼 기회를 만들어 줘요.' }),
        ex,
        JP.btn('표현 저장하기', function () {
          JP.api('eng/expr', { text: ex.value.trim() }).then(function () { JP.toast('저장했어요 — 안내문에 반영됐어요'); JP.rerender(); }, JP.fail);
        }, 'full')));

      // 2) 2단계: 오늘의 AI 통화
      var p = d.persona;
      var callDone = d.sessions && d.sessions.length > 0;
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '2단계 · 오늘의 AI 통화 (20~30분)' }), JP.tag(callDone ? '오늘 완료 ✓' : '음성 대화', callDone ? 'on' : 'ac')),
        p ? h('div', { cls: 'jp-row', style: 'margin:0 0 6px' }, JP.tag(p.name, 'ac'), JP.tag(p.accent + ' 억양'), p.kind ? JP.tag(p.kind) : null)
          : h('p', { cls: 'jp-sub', text: '이번 주 통화 상대는 월요일 05:30에 생성돼요 (지금도 기본 규칙 안내문을 복사해 쓸 수 있어요).' }),
        p ? h('p', { cls: 'jp-text', text: p.situation }) : null,
        JP.btn('통화 안내문 복사하기', function () { JP.copy(d.prompt); }, 'full'),
        h('details', { style: 'margin-top:8px' }, h('summary', { cls: 'jp-sub', text: '안내문 전문 미리보기' }), h('pre', { cls: 'jp-pre', text: d.prompt }))));

      // 3) 3단계: 통화 뒤 교정
      var ta = h('textarea', { cls: 'jp-in', rows: 5, placeholder: 'Gemini 앱 대화 기록을 통째로 붙여 넣어 주세요 (화자 표시가 섞여 있어도 내가 한 말만 골라내요)' });
      var out = h('div');
      var afterBtn = JP.btn('내 말만 골라 교정받기', function () {
        afterBtn.disabled = true;
        out.textContent = '내가 한 말만 골라 분석하는 중…';
        JP.api('eng/after', { text: ta.value }).then(function (r) {
          afterBtn.disabled = false;
          out.textContent = '';
          if (r.speaker_filtered) {
            out.appendChild(h('p', { cls: 'jp-info-banner', text: '대화 기록에서 내가 한 말 ' + (r.user_lines_count || 0) + '줄만 골라 교정했어요 · 1·3·7일 복습 카드와 내일 발음 연습에 자동 등록돼요.' }));
          }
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
        }, function (e) { afterBtn.disabled = false; out.textContent = e.message; });
      }, 'full');
      box.appendChild(JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '3단계 · 통화 뒤 표현 교정' }), JP.tag('내 말만 교정')),
        h('p', { cls: 'jp-sub', text: '대화 기록을 그대로 붙여 넣으면 내가 말한 문장만 골라 고쳐 주고, 1·3·7일 복습 카드와 다음 날 발음 문장에 넣어 줘요.' }),
        ta, afterBtn, out));

      // 4) 발음 연습
      var st = ps.status || {};
      var canScore = ps.ready && (st.runtime_ok !== false);
      var pbox = JP.card(
        h('h2', { cls: 'jp-h' }, h('span', { text: '발음 집중 연습 (5~10문장)' }),
          JP.tag(canScore ? '채점 가능' : '채점 준비 중', canScore ? 'on' : 'warn')));
      if (!ps.ready) {
        var miss = st.missing || [];
        var msg = st.has_model
          ? ('발음 모델은 있어요 — 빠진 보조 파일(' + miss.join(', ') + ')만 받으면 바로 채점돼요.')
          : ('발음 채점 파일을 아직 받지 않았어요' + (miss.length ? ' (없음: ' + miss.join(', ') + ')' : '') + '.');
        pbox.appendChild(h('p', { cls: 'jp-warn', text: msg }));
      } else if (st.runtime_ok === false) {
        pbox.appendChild(h('p', { cls: 'jp-warn', text: '발음 모델 파일은 준비됐지만 서버에 채점 엔진(onnxruntime) 설치가 필요해요.' }));
      } else if (st.low_mem) {
        pbox.appendChild(h('p', { cls: 'jp-sub', text: '지금 서버 여유 메모리가 부족해 녹음하면 대기했다가 여유가 생기면 자동 채점돼요.' }));
      }
      if (ps.weak_tips && ps.weak_tips.length) {
        var tipWrap = h('div', { cls: 'jp-tips' });
        ps.weak_tips.forEach(function (wt) {
          tipWrap.appendChild(h('div', { cls: 'jp-tip-item' },
            JP.tag('약한 소리 · ' + wt.label, 'warn'),
            h('div', { cls: 'jp-sub', text: '입 모양 팁: ' + wt.tip })));
        });
        pbox.appendChild(tipWrap);
      }
      (ps.sentences || []).forEach(function (s, idx) {
        var res = h('div', { cls: 'jp-sub' });
        function poll(id, n) {
          JP.api('pron/take/' + id).then(function (t) {
            if (t.state === 'done') {
              res.textContent = '';
              res.appendChild(JP.tag('점수 ' + t.score + '점', t.score >= 80 ? 'on' : t.score >= 60 ? 'ac' : 'warn'));
              var g = (t.detail && t.detail.groups) || {};
              var gText = Object.keys(g).map(function (k) { return (GROUP_KO[k] || k) + ' ' + g[k] + '점'; }).join(' · ');
              if (gText) res.appendChild(h('div', { cls: 'jp-sub', text: gText }));
              (t.tips || []).forEach(function (tp) {
                res.appendChild(h('div', { cls: 'jp-tip-line', text: '• ' + tp.label + ' (' + tp.score + '점): ' + tp.tip }));
              });
              if (t.heard) res.appendChild(h('div', { cls: 'jp-sub', text: '들린 소리: ' + t.heard }));
              if (t.detail && t.detail.stress_ok === false) res.appendChild(h('div', { cls: 'jp-tip-line', text: '• 강세 팁: 강세가 있는 모음을 조금 더 길고 또렷하게 말해 보세요.' }));
            } else if (t.state === 'error') {
              res.textContent = t.heard || '채점하지 못했어요';
            } else {
              res.textContent = t.state === 'queued'
                ? (t.low_mem ? '서버 여유 메모리 확보 대기 중… (1GB 이상일 때 자동 채점)' : '채점 대기 중…')
                : '발음 분석 중…';
              if (n < 90) setTimeout(function () { poll(id, n + 1); }, 2000);
            }
          }, function (e) { res.textContent = e.message; });
        }
        pbox.appendChild(h('div', { cls: 'jp-sent' },
          s.why ? h('div', { cls: 'jp-row', style: 'margin:0 0 4px' }, JP.tag(s.why, 'ac')) : null,
          h('div', { style: 'font-weight:600', text: (idx + 1) + '. ' + s.text }),
          ps.ready ? recorder('pron', s.id, function (d2) { poll(d2.take_id, 0); }, 15) : null,
          res));
      });
      box.appendChild(pbox);
      box.appendChild(JP.card('발음 점수 변화 (날짜별)', chart(hist.days)));
    }, function (e) { JP.busy(box, e.message); });
  });

  function chart(days) {
    if (!days || !days.length) return h('p', { cls: 'jp-sub', text: '발음 녹음을 1번 이상 채점하면 날짜별 점수 그래프가 그려져요.' });
    var W = 320, H = 132, P = 26, n = days.length;
    var yOf = function (v) { return H - P - Math.max(0, Math.min(100, v || 0)) * (H - 2 * P) / 100; };
    var pts = days.map(function (d, i) {
      var x = n === 1 ? W / 2 : P + i * (W - 2 * P) / (n - 1);
      return [x, yOf(d.s)];
    });
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.setAttribute('class', 'jp-chart');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', '날짜별 평균 발음 점수');

    [60, 80].forEach(function (refV) {
      var gy = yOf(refV);
      var gl = document.createElementNS(ns, 'line');
      gl.setAttribute('x1', P); gl.setAttribute('x2', W - P); gl.setAttribute('y1', gy); gl.setAttribute('y2', gy);
      gl.setAttribute('class', 'ax'); gl.setAttribute('stroke-dasharray', '3 3');
      svg.appendChild(gl);
      var gt = document.createElementNS(ns, 'text');
      gt.setAttribute('x', P - 4); gt.setAttribute('y', gy + 3); gt.setAttribute('text-anchor', 'end'); gt.textContent = String(refV);
      svg.appendChild(gt);
    });
    var base = document.createElementNS(ns, 'line');
    base.setAttribute('x1', P); base.setAttribute('x2', W - P); base.setAttribute('y1', H - P); base.setAttribute('y2', H - P); base.setAttribute('class', 'ax');
    svg.appendChild(base);

    if (n >= 2) {
      var line = document.createElementNS(ns, 'polyline');
      line.setAttribute('points', pts.map(function (p) { return p.join(','); }).join(' '));
      line.setAttribute('class', 'ln');
      svg.appendChild(line);
    }
    pts.forEach(function (pt, idx) {
      var dot = document.createElementNS(ns, 'circle');
      dot.setAttribute('cx', pt[0]); dot.setAttribute('cy', pt[1]); dot.setAttribute('r', idx === n - 1 ? '4' : '3');
      dot.setAttribute('class', 'pt');
      svg.appendChild(dot);
    });

    var last = days[n - 1], lt = document.createElementNS(ns, 'text');
    lt.setAttribute('x', pts[n - 1][0]); lt.setAttribute('y', Math.max(12, pts[n - 1][1] - 8));
    lt.setAttribute('text-anchor', n === 1 ? 'middle' : 'end');
    lt.textContent = Math.round(last.s || 0) + '점';
    svg.appendChild(lt);

    var labels = n === 1 ? [[days[0], W / 2, 'middle']] : [[days[0], P, 'start'], [last, W - P, 'end']];
    labels.forEach(function (it) {
      var t = document.createElementNS(ns, 'text');
      t.setAttribute('x', it[1]); t.setAttribute('y', H - 6); t.setAttribute('text-anchor', it[2]); t.setAttribute('class', 'lb');
      t.textContent = String(it[0].d || '').slice(5);
      svg.appendChild(t);
    });
    return svg;
  }
})();

