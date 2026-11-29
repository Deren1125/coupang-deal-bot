/* 멀티 AI 협업 화면 (/dashboard/multi/) — 큰 결정안·피드백·장단점·합의점·핵심 대화 */
(() => {
  'use strict';

  const bootEl = document.getElementById('m-boot');
  const BOOT = bootEl ? JSON.parse(bootEl.textContent || '{}') : {};
  const CSRF = BOOT.csrf || '';
  const main = document.getElementById('m-main');
  const rfBtn = document.getElementById('m-rf');
  const toastEl = document.getElementById('toast');

  let state = null;
  let tab = 'decisions';
  let toastTimer = null;

  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === 'class') node.className = v;
        else if (k === 'text') node.textContent = v;
        else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
        else node.setAttribute(k, v === true ? '' : String(v));
      }
    }
    for (const c of kids.flat()) {
      if (c === null || c === undefined || c === false) continue;
      node.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    }
    return node;
  }

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = '';
    toastEl.appendChild(el('span', { text: msg }));
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastEl.hidden = true; }, 2600);
  }

  function badgeOf(p) {
    if (p.owner_gate === 'held') return { label: '보류', cls: 'cp stop' };
    if (p.status === 'done') return { label: '완료', cls: 'cp info' };
    if (p.status === 'rejected') return { label: '안 함', cls: 'cp stop' };
    if (p.owner_gate === 'needed') return { label: '내 결정 필요', cls: 'cp hot' };
    if (p.status === 'in_progress') return { label: '진행 중', cls: 'cp ok' };
    if (p.status === 'agreed') return { label: '합의 끝', cls: 'cp ok' };
    if (p.status === 'changes_requested') return { label: '수정 요청', cls: 'cp hot' };
    return { label: '검토 중', cls: 'cp info' };
  }

  function shortTime(ts) {
    if (!ts) return '';
    return String(ts).replace('T', ' ').slice(5, 16);
  }

  async function apiGet(refresh) {
    const url = '/dashboard/api/multi/state' + (refresh ? '?refresh=1' : '');
    const res = await fetch(url, { credentials: 'same-origin' });
    if (res.status === 401) {
      location.href = '/dashboard/login?next=/dashboard/multi/';
      return null;
    }
    return await res.json();
  }

  async function sendDecision(id, decision, note) {
    const res = await fetch('/dashboard/api/multi/decide', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-Dash-Token': CSRF },
      body: JSON.stringify({ id, decision, note: note || '' }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.text || '저장하지 못했어요');
      return false;
    }
    showToast(data.text || '저장했어요');
    await load(false);
    return true;
  }

  function renderFold(label, bodyNode) {
    const wrap = el('div', { class: 'm-sec' });
    const content = el('div', { hidden: true }, bodyNode);
    const btn = el('button', {
      type: 'button',
      class: 'fold',
      'aria-expanded': 'false',
      text: label,
      onclick: () => {
        const open = btn.getAttribute('aria-expanded') === 'true';
        btn.setAttribute('aria-expanded', open ? 'false' : 'true');
        content.hidden = open;
      },
    });
    wrap.append(btn, content);
    return wrap;
  }

  function renderProposalCard(p) {
    const b = badgeOf(p);
    const card = el('article', { class: 'box m-card' });

    card.appendChild(
      el('div', { class: 'm-top' },
        el('h2', { class: 'm-ttl', text: p.title }),
        el('span', { class: b.cls, text: b.label }),
      )
    );

    const who = [p.repo, [p.from, (p.to || []).join(' · ')].filter(Boolean).join(' ↔ ')].filter(Boolean).join(' · ');
    card.appendChild(el('p', { class: 'm-sub', text: who }));

    if (p.summary) {
      card.appendChild(el('p', { class: 'm-sum', text: p.summary }));
    }

    if (p.positions && p.positions.length) {
      const sec = el('div', { class: 'm-sec' }, el('div', { class: 'm-sec-h', text: '세션별 의견 · 장단점' }));
      for (const pos of p.positions) {
        const ul = el('ul', { class: 'm-pc' });
        for (const pro of (pos.pros || [])) ul.appendChild(el('li', { class: 'pro', text: pro }));
        for (const con of (pos.cons || [])) ul.appendChild(el('li', { class: 'con', text: con }));
        sec.appendChild(
          el('div', { class: 'm-pos' },
            el('div', { class: 'm-pos-h' },
              el('span', { class: 'm-pos-who', text: pos.who || '' }),
              pos.stance ? el('span', { class: 'm-pos-st', text: pos.stance }) : null,
            ),
            ul.childNodes.length ? ul : null,
          )
        );
      }
      card.appendChild(sec);
    }

    if (p.agreement) {
      card.appendChild(
        el('div', { class: 'm-agree' },
          el('b', { text: '최종 합의점' }),
          p.agreement,
        )
      );
    }

    if (p.messages && p.messages.length) {
      const list = el('ul', { class: 'm-talk' });
      for (const m of p.messages) {
        list.appendChild(
          el('li', null,
            el('div', { class: 'm-talk-h' },
              el('b', { text: m.who || '' }),
              el('span', { text: shortTime(m.at) }),
            ),
            el('div', { text: m.text || '' }),
          )
        );
      }
      card.appendChild(renderFold(`핵심 대화 보기 (${p.messages.length})`, list));
    }

    if (p.owner_note) {
      card.appendChild(el('div', { class: 'm-my', text: `내 메모: ${p.owner_note}` }));
    }

    const noteArea = el('textarea', {
      class: 'fl short',
      maxlength: '300',
      placeholder: '세션들에게 남길 한 줄 의견 (선택)',
    });
    noteArea.value = p.owner_note || '';
    const noteWrap = el('div', { class: 'm-note-box', hidden: true },
      noteArea,
      el('button', {
        type: 'button',
        class: 'pb',
        text: '메모와 함께 저장',
        onclick: async () => {
          const dec = p.owner_gate === 'held' ? 'held' : 'approved';
          await sendDecision(p.id, dec, noteArea.value.trim());
        },
      }),
    );

    const isApproved = p.owner_gate === 'approved';
    const isHeld = p.owner_gate === 'held';
    const acts = el('div', { class: 'm-act' },
      el('button', {
        type: 'button',
        class: isApproved ? 'sm ac' : 'sm',
        text: isApproved ? '승인됨' : '승인',
        onclick: () => sendDecision(p.id, 'approved', noteArea.value.trim()),
      }),
      el('button', {
        type: 'button',
        class: isHeld ? 'sm ac' : 'sm',
        text: isHeld ? '보류됨' : '보류',
        onclick: () => sendDecision(p.id, 'held', noteArea.value.trim()),
      }),
      el('button', {
        type: 'button',
        class: 'sm',
        text: '메모',
        onclick: () => {
          noteWrap.hidden = !noteWrap.hidden;
          if (!noteWrap.hidden) noteArea.focus();
        },
      }),
    );
    card.append(acts, noteWrap);
    return card;
  }

  function renderDecisions() {
    const frag = document.createDocumentFragment();
    const list = (state && state.proposals) || [];
    const c = (state && state.counts) || {};
    const parts = [];
    if (c.need_owner) parts.push(`내 결정 필요 ${c.need_owner}건`);
    if (c.review) parts.push(`검토 중 ${c.review}건`);
    parts.push(`합의 끝 ${c.agreed || 0}건`);
    if (state && state.ref_sha) parts.push(`보드 ${state.ref_sha}`);
    frag.appendChild(el('p', { class: 'm-meta', text: parts.join(' · ') }));

    if (state && state.note) {
      frag.appendChild(el('div', { class: 'box' }, el('p', { class: 'm-sum', text: state.note })));
    }
    if (!list.length) {
      frag.appendChild(el('p', { class: 'empty', text: '올라온 큰 결정안이 아직 없어요.' }));
      return frag;
    }
    for (const p of list) {
      frag.appendChild(renderProposalCard(p));
    }
    return frag;
  }

  function renderSessions() {
    const frag = document.createDocumentFragment();
    const locks = (state && state.locks) || { claude: [], ag: [] };
    const allLocks = [...(locks.ag || []), ...(locks.claude || [])];

    const lockBox = el('section', { class: 'box' }, el('div', { class: 'm-sec-h', text: '작업 중 · 보호 파일 (충돌 방지)' }));
    if (!allLocks.length) {
      lockBox.appendChild(el('p', { class: 'note', text: '지금 잠긴 파일이 없어요.' }));
    } else {
      for (const lk of allLocks) {
        const filesWrap = el('div', { class: 'm-files' }, ...(lk.files || []).slice(0, 6).map(f => el('span', { class: 'm-file', text: f })));
        lockBox.appendChild(
          el('div', { class: 'row rr' },
            el('div', { class: 'grow' },
              el('span', { class: 't', text: `${lk.owner} · ${lk.repo}` }),
              lk.note ? el('span', { class: 's', text: lk.note }) : null,
              filesWrap,
            ),
          )
        );
      }
    }
    frag.appendChild(lockBox);

    const talks = (state && state.recent_talks) || [];
    if (talks.length) {
      const talkBox = el('section', { class: 'box' }, el('div', { class: 'm-sec-h', text: '최근 보드 전달 내역' }));
      for (const t of talks) {
        talkBox.appendChild(el('div', { class: 'row rr' }, el('div', { class: 'grow' }, el('span', { class: 's', text: t }))));
      }
      frag.appendChild(talkBox);
    }

    const sessions = (state && state.sessions) || [];
    if (sessions.length) {
      const sBox = el('section', { class: 'box' }, el('div', { class: 'm-sec-h', text: '세션 역할표' }));
      for (const s of sessions) {
        sBox.appendChild(
          el('div', { class: 'row rr' },
            el('div', { class: 'grow' },
              el('span', { class: 't', text: s.name }),
              el('span', { class: 's', text: s.scope || s.who }),
            ),
          )
        );
      }
      frag.appendChild(sBox);
    }
    return frag;
  }

  function render() {
    if (!main) return;
    main.textContent = '';
    const seg = el('div', { class: 'seg', role: 'tablist' },
      el('button', {
        type: 'button',
        'aria-pressed': tab === 'decisions' ? 'true' : 'false',
        text: '큰 결정안',
        onclick: () => { tab = 'decisions'; render(); },
      }),
      el('button', {
        type: 'button',
        'aria-pressed': tab === 'sessions' ? 'true' : 'false',
        text: '세션 · 잠금',
        onclick: () => { tab = 'sessions'; render(); },
      }),
    );
    main.appendChild(seg);
    main.appendChild(tab === 'decisions' ? renderDecisions() : renderSessions());
  }

  async function load(refresh) {
    if (rfBtn) {
      rfBtn.classList.add('busy');
      rfBtn.disabled = true;
    }
    try {
      const data = await apiGet(refresh);
      if (data) {
        state = data;
        render();
        if (refresh) showToast(data.fetched ? '최신 보드를 불러왔어요' : '방금 불러온 최신 상태예요');
      }
    } catch {
      showToast('불러오지 못했어요 — 잠시 뒤 다시 눌러 주세요');
    } finally {
      if (rfBtn) {
        rfBtn.classList.remove('busy');
        rfBtn.disabled = false;
      }
    }
  }

  if (rfBtn) rfBtn.addEventListener('click', () => load(true));
  load(false);
})();
