/* Deren Studio (/dashboard/multi/) — 쉬운 한글 요약 · 실시간 말풍선 · 서버 게이지 · 레이더 성적표 */
(() => {
  'use strict';

  const bootEl = document.getElementById('m-boot');
  const BOOT = bootEl ? JSON.parse(bootEl.textContent || '{}') : {};
  const CSRF = BOOT.csrf || '';
  const main = document.getElementById('m-main');
  const rfBtn = document.getElementById('m-rf');
  const themeBtn = document.getElementById('m-theme');
  const liveEl = document.getElementById('m-live');
  const toastEl = document.getElementById('toast');

  const REPO_KO = {
    'Blog-Auto': '블로그 3개',
    'coupang-deal-bot': '딜봇 · 대시보드',
    'Shorts-Auto': '쇼츠 자동화',
    'perpdex-farming': '퍼프덱스 파밍',
    Bridge: 'Deren Studio',
  };
  const SHORT_TTL = {
    'P-00': 'Deren Studio 통합 대시보드',
    'P-01': '블로그 3개 홈판 개선',
    'P-02': '작업 다이어트 · Apple 단축어',
    'P-03': '쇼츠 무료 음성 전환 · 주입 훅',
    'P-04': '퍼프덱스 크라임·페어 백테스트',
  };
  const THEME_KEY = 'ds_theme_v1';

  let state = null;
  let selectedId = '';
  let filterMode = 'all';
  let centerTab = 'chat';
  let radarFilter = 'all';
  let mobPane = 'center';
  let openPros = false;
  let toastTimer = null;
  let pollTimer = null;

  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === 'class') node.className = v;
        else if (k === 'text') node.textContent = String(v);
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

  function whoKo(s) {
    return String(s || '').replace(/AG 개발/g, 'Antigravity');
  }

  function repoKo(r) {
    return REPO_KO[r] || String(r || '');
  }

  function titleKo(p) {
    return SHORT_TTL[p.id] || whoKo(p.title || p.id);
  }

  function shortTime(ts) {
    if (!ts) return '';
    return String(ts).replace('T', ' ').slice(5, 16);
  }

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = '';
    toastEl.appendChild(el('span', { text: msg }));
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastEl.hidden = true; }, 2500);
  }

  function applyTheme(t) {
    const mode = t === 'light' ? 'light' : 'dark';
    document.body.setAttribute('data-ds-theme', mode);
    try { localStorage.setItem(THEME_KEY, mode); } catch (e) {}
    if (themeBtn) themeBtn.textContent = mode === 'dark' ? '라이트' : '다크';
  }

  function initTheme() {
    let saved = 'dark';
    try { saved = localStorage.getItem(THEME_KEY) || 'dark'; } catch (e) {}
    applyTheme(saved);
    if (themeBtn) {
      themeBtn.addEventListener('click', () => {
        const cur = document.body.getAttribute('data-ds-theme') || 'dark';
        applyTheme(cur === 'dark' ? 'light' : 'dark');
      });
    }
  }

  function badgeOf(p) {
    if (p.owner_gate === 'held') return { label: '보류', cls: 'bad', dot: 'bad' };
    if (p.status === 'done') return { label: '완료', cls: 'done', dot: 'done' };
    if (p.status === 'rejected') return { label: '안 함', cls: 'bad', dot: 'bad' };
    if (p.owner_gate === 'needed') return { label: '내 결정 필요', cls: 'warn', dot: 'warn' };
    if (p.status === 'in_progress') return { label: '진행 중', cls: 'ok', dot: 'ok' };
    if (p.status === 'agreed') return { label: '합의 끝', cls: 'ok', dot: 'ok' };
    return { label: '검토 중', cls: 'warn', dot: 'warn' };
  }

  async function apiGet(refresh) {
    const url = '/dashboard/api/multi/state' + (refresh ? '?refresh=1' : '');
    const res = await fetch(url, { credentials: 'same-origin', cache: 'no-store' });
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
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      showToast(data.text || '저장하지 못했어요');
      return false;
    }
    showToast(data.text || '저장했어요');
    await load(false);
    return true;
  }

  function filteredProposals() {
    const all = (state && state.proposals) || [];
    if (filterMode === 'active') return all.filter(p => p.status !== 'done' && p.status !== 'rejected');
    if (filterMode === 'done') return all.filter(p => p.status === 'done');
    return all;
  }

  function activeProposal() {
    const all = (state && state.proposals) || [];
    if (!all.length) return null;
    const hit = all.find(p => p.id === selectedId);
    if (hit) return hit;
    selectedId = all[0].id;
    return all[0];
  }

  function renderLeftRail() {
    const all = (state && state.proposals) || [];
    const activeCnt = all.filter(p => p.status !== 'done' && p.status !== 'rejected').length;
    const doneCnt = all.filter(p => p.status === 'done').length;

    const chips = el('div', { class: 'ds-chips' },
      el('button', { type: 'button', class: 'ds-chip' + (filterMode === 'all' ? ' on' : ''), text: `전체 ${all.length}`, onclick: () => { filterMode = 'all'; render(); } }),
      el('button', { type: 'button', class: 'ds-chip' + (filterMode === 'active' ? ' on' : ''), text: `진행 ${activeCnt}`, onclick: () => { filterMode = 'active'; render(); } }),
      el('button', { type: 'button', class: 'ds-chip' + (filterMode === 'done' ? ' on' : ''), text: `완료 ${doneCnt}`, onclick: () => { filterMode = 'done'; render(); } }),
    );

    const list = el('div', { class: 'ds-list' });
    const rows = filteredProposals();
    if (!rows.length) {
      list.appendChild(el('p', { class: 'ds-note', text: '표시할 작업이 없어요.' }));
    } else {
      for (const p of rows) {
        const b = badgeOf(p);
        const on = p.id === selectedId;
        list.appendChild(
          el('button', {
            type: 'button',
            class: 'ds-item' + (on ? ' on' : ''),
            onclick: () => { selectedId = p.id; centerTab = 'chat'; mobPane = 'center'; openPros = false; render(); },
          },
            el('div', { class: 'ds-item-top' },
              el('i', { class: 'ds-sdot ' + b.dot, 'aria-hidden': 'true' }),
              el('span', { class: 'ds-item-t', text: titleKo(p) }),
            ),
            el('div', { class: 'ds-item-m' },
              el('span', { text: repoKo(p.repo) }),
              el('span', { text: b.label }),
            ),
          )
        );
      }
    }

    return el('aside', { class: 'ds-col ds-left' + (mobPane !== 'left' ? ' mob-hide' : '') },
      el('div', { class: 'ds-sec-h' }, el('span', { text: '큰 결정안' }), el('span', { text: `${all.length}건` })),
      chips,
      list,
    );
  }

  function renderChatTab(p) {
    const wrap = el('div', { class: 'ds-chat' });
    if (!p) {
      wrap.appendChild(el('div', { class: 'ds-card' }, el('p', { class: 'ds-note', text: (state && state.note) || '선택된 작업이 없어요.' })));
      return wrap;
    }
    const b = badgeOf(p);
    const who = [repoKo(p.repo), [whoKo(p.from), (p.to || []).map(whoKo).join(' · ')].filter(Boolean).join(' ↔ ')].filter(Boolean).join(' · ');

    const headerCard = el('section', { class: 'ds-card' },
      el('div', { class: 'ds-title-row' },
        el('h2', { text: titleKo(p) }),
        el('span', { class: 'ds-badge ' + b.cls, text: b.label }),
      ),
      el('p', { class: 'ds-subline', text: who }),
      p.agreement ? el('div', { class: 'ds-agree' }, el('b', { text: '최종 합의점' }), whoKo(p.agreement)) : null,
    );
    wrap.appendChild(headerCard);

    const msgs = p.messages || [];
    for (const m of msgs) {
      const name = whoKo(m.who);
      const isAg = name.includes('Antigravity');
      wrap.appendChild(
        el('div', { class: 'ds-msg' },
          el('div', { class: 'ds-msg-h' },
            el('i', { class: 'ds-av' + (isAg ? ' ag' : ''), 'aria-hidden': 'true' }),
            el('b', { text: name }),
            el('span', { text: shortTime(m.at) }),
          ),
          el('div', { text: whoKo(m.text) }),
        )
      );
    }

    if (p.owner_note) {
      wrap.appendChild(
        el('div', { class: 'ds-msg me' },
          el('div', { class: 'ds-msg-h' },
            el('i', { class: 'ds-av me', 'aria-hidden': 'true' }),
            el('b', { text: 'Deren님 메모' }),
            el('span', { text: shortTime(p.owner_at) }),
          ),
          el('div', { text: p.owner_note }),
        )
      );
    }

    if (p.positions && p.positions.length) {
      const posBox = el('div', { hidden: !openPros, class: 'ds-pos-grid' });
      for (const pos of p.positions) {
        const ul = el('ul');
        for (const pro of (pos.pros || [])) ul.appendChild(el('li', { class: 'pro', text: whoKo(pro) }));
        for (const con of (pos.cons || [])) ul.appendChild(el('li', { class: 'con', text: whoKo(con) }));
        posBox.appendChild(
          el('div', { class: 'ds-pos' },
            el('div', { class: 'ds-pos-h' },
              el('span', { text: whoKo(pos.who) }),
              el('span', { class: 'ds-note', text: pos.stance || '' }),
            ),
            ul,
          )
        );
      }
      const fbtn = el('button', {
        type: 'button',
        class: 'ds-fold-btn',
        text: (openPros ? '▾ ' : '▸ ') + `세션별 장단점 (${p.positions.length}곳)`,
        onclick: () => { openPros = !openPros; posBox.hidden = !openPros; fbtn.textContent = (openPros ? '▾ ' : '▸ ') + `세션별 장단점 (${p.positions.length}곳)`; },
      });
      wrap.append(fbtn, posBox);
    }

    const input = el('textarea', {
      class: 'ds-input',
      id: 'ds-note-input',
      maxlength: '300',
      rows: '2',
      placeholder: 'Antigravity · 클로드 세션에 남길 지시나 메모를 입력하세요…',
    });
    input.value = p.owner_note || '';

    const isApproved = p.owner_gate === 'approved';
    const isHeld = p.owner_gate === 'held';
    const dock = el('div', { class: 'ds-dock' },
      input,
      el('div', { class: 'ds-dock-row' },
        el('span', { class: 'ds-note', text: '저장하면 공유 보드(ops-board)에 바로 기록됩니다' }),
        el('div', { class: 'ds-btn-row' },
          el('button', {
            type: 'button',
            class: 'ds-btn' + (isApproved ? ' ok' : ''),
            text: isApproved ? '승인됨' : '승인',
            onclick: () => sendDecision(p.id, 'approved', input.value.trim()),
          }),
          el('button', {
            type: 'button',
            class: 'ds-btn' + (isHeld ? ' bad' : ''),
            text: isHeld ? '보류됨' : '보류',
            onclick: () => sendDecision(p.id, 'held', input.value.trim()),
          }),
          el('button', {
            type: 'button',
            class: 'ds-btn pri',
            text: '메모 전송',
            onclick: () => sendDecision(p.id, isHeld ? 'held' : 'approved', input.value.trim()),
          }),
        ),
      ),
    );
    wrap.appendChild(dock);
    return wrap;
  }

  function renderRadarTab() {
    const sc = state && state.radar_scorecard;
    const wrap = el('div', { class: 'ds-chat' });
    if (!sc || !sc.items || !sc.items.length) {
      wrap.appendChild(
        el('div', { class: 'ds-card' },
          el('h2', { text: '퍼프덱스 레이더 · 계산기 성적표' }),
          el('p', { class: 'ds-note', text: '전수 백테스트 성적표를 분석하는 중이에요. 완료되면 유지 추천 · 관찰 · 정리 추천과 판단 근거가 여기에 자동으로 표시됩니다.' }),
        )
      );
      return wrap;
    }
    const sm = sc.summary || {};
    const red = sc.redesigned || [];
    const causes = sc.top_causes || [];
    const cur = (radarFilter === 'all' && red.length) ? 'new' : radarFilter;
    const chipBtns = [];
    if (red.length) chipBtns.push(el('button', { type: 'button', class: 'ds-chip' + (cur === 'new' ? ' on' : ''), text: `신규 통합 ${red.length}`, onclick: () => { radarFilter = 'new'; render(); } }));
    if (causes.length) chipBtns.push(el('button', { type: 'button', class: 'ds-chip' + (cur === 'causes' ? ' on' : ''), text: `하락 원인 ${causes.length}`, onclick: () => { radarFilter = 'causes'; render(); } }));
    chipBtns.push(
      el('button', { type: 'button', class: 'ds-chip' + (cur === 'keep' ? ' on' : ''), text: `유지 ${sm.keep || 0}`, onclick: () => { radarFilter = 'keep'; render(); } }),
      el('button', { type: 'button', class: 'ds-chip' + (cur === 'watch' ? ' on' : ''), text: `관찰 ${sm.watch || 0}`, onclick: () => { radarFilter = 'watch'; render(); } }),
      el('button', { type: 'button', class: 'ds-chip' + (cur === 'prune' ? ' on' : ''), text: `정리 ${sm.prune || 0}`, onclick: () => { radarFilter = 'prune'; render(); } }),
      el('button', { type: 'button', class: 'ds-chip' + (cur === 'existing' ? ' on' : ''), text: `기존 전체 ${sm.total || 0}`, onclick: () => { radarFilter = 'existing'; render(); } }),
    );
    wrap.appendChild(
      el('div', { class: 'ds-card' },
        el('div', { class: 'ds-title-row' },
          el('h2', { text: '레이더 · 계산기 성적표' }),
          el('span', { class: 'ds-badge warn', text: '검증 전/참고용' }),
        ),
        el('p', { class: 'ds-subline', text: sc.label || '검증 전/참고용 · 수익 보장 아님' }),
        el('div', { class: 'ds-chips', style: 'margin-top:10px;margin-bottom:0' }, ...chipBtns),
      )
    );
    if (cur === 'new' && red.length) {
      const grid = el('div', { class: 'ds-radar-grid' });
      for (const r of red) {
        const good = (r.status_ko || '').includes('개선') || (r.status_ko || '').includes('통과') || (r.status_ko || '').includes('유효');
        const cls = good ? 'ok' : 'warn';
        grid.appendChild(
          el('article', { class: 'ds-radar' },
            el('div', { class: 'ds-radar-h' },
              el('b', { text: r.name_ko }),
              el('span', { class: 'ds-badge ' + cls, text: good ? '통과 후보' : '관찰' }),
            ),
            el('span', { class: 'ds-note', text: `통합: ${(r.merged_from || []).join(' · ')}` }),
            r.key_stat ? el('div', { class: 'ds-radar-stat', text: r.key_stat }) : null,
            r.basis_ko ? el('p', { class: 'ds-radar-p', text: '판단 근거: ' + r.basis_ko }) : null,
            r.anti_drop_ko ? el('p', { class: 'ds-radar-p', text: '제거한 하락 원인: ' + r.anti_drop_ko }) : null,
          )
        );
      }
      wrap.appendChild(grid);
      return wrap;
    }
    if (cur === 'causes' && causes.length) {
      const box = el('section', { class: 'ds-card' },
        el('div', { class: 'ds-sec-h' }, el('span', { text: '탐지 직후 하락 기여 원인 TOP (Train 분석)' }), el('span', { text: '반등해도 선행 -5%는 실패' })),
        sc.drop_def_ko ? el('p', { class: 'ds-note', style: 'margin-bottom:8px', text: sc.drop_def_ko }) : null,
      );
      for (const c of causes) {
        box.appendChild(
          el('div', { class: 'ds-ai-row' },
            el('div', { class: 'ds-ai-l' }, el('i', { class: 'ds-sdot bad', 'aria-hidden': 'true' }), el('b', { text: c.label_ko })),
            el('span', { class: 'ds-ai-r', text: `실패율 ${c.dip5_in}% (+${c.delta_pp}%p · n=${c.n_in})` }),
          )
        );
      }
      wrap.appendChild(box);
      return wrap;
    }
    const grid = el('div', { class: 'ds-radar-grid' });
    const rows = (cur === 'existing' || cur === 'all') ? sc.items : sc.items.filter(x => x.verdict === cur);
    for (const it of rows) {
      const cls = it.verdict === 'keep' ? 'ok' : (it.verdict === 'prune' ? 'bad' : 'warn');
      const vko = it.verdict_ko || (it.verdict === 'keep' ? '유지 추천' : (it.verdict === 'prune' ? '정리 추천' : '관찰 · 보류'));
      grid.appendChild(
        el('article', { class: 'ds-radar' },
          el('div', { class: 'ds-radar-h' },
            el('b', { text: it.name_ko }),
            el('span', { class: 'ds-badge ' + cls, text: vko }),
          ),
          el('span', { class: 'ds-note', text: it.category }),
          it.key_stat ? el('div', { class: 'ds-radar-stat', text: it.key_stat }) : null,
          it.basis_ko ? el('p', { class: 'ds-radar-p', text: '판단 근거: ' + it.basis_ko }) : null,
          it.reason_ko ? el('p', { class: 'ds-radar-p', text: '결론: ' + it.reason_ko }) : null,
        )
      );
    }
    wrap.appendChild(grid);
    return wrap;
  }

  function renderSessionsTab() {
    const wrap = el('div', { class: 'ds-chat' });
    const locks = (state && state.locks) || { claude: [], ag: [] };
    const allLocks = [...(locks.ag || []), ...(locks.claude || [])];

    const lkCard = el('section', { class: 'ds-card' },
      el('div', { class: 'ds-sec-h' }, el('span', { text: '충돌 방지 잠금 영역' }), el('span', { text: `${allLocks.length}건` })),
    );
    if (!allLocks.length) {
      lkCard.appendChild(el('p', { class: 'ds-note', text: '지금 잠겨 있는 영역이 없어요.' }));
    } else {
      for (const lk of allLocks) {
        lkCard.appendChild(
          el('div', { class: 'ds-ai-row' },
            el('div', { class: 'ds-ai-l' },
              el('i', { class: 'ds-sdot ok', 'aria-hidden': 'true' }),
              el('b', { text: `${whoKo(lk.owner)} · ${repoKo(lk.repo)}` }),
            ),
            el('span', { class: 'ds-ai-r', text: whoKo(lk.note || (lk.files || []).join(', ')) }),
          )
        );
      }
    }
    wrap.appendChild(lkCard);

    const sessions = (state && state.sessions) || [];
    if (sessions.length) {
      const sCard = el('section', { class: 'ds-card' },
        el('div', { class: 'ds-sec-h' }, el('span', { text: '등록된 AI 역할' }), el('span', { text: `${sessions.length}곳` })),
      );
      for (const s of sessions) {
        sCard.appendChild(
          el('div', { class: 'ds-ai-row' },
            el('div', { class: 'ds-ai-l' }, el('b', { text: whoKo(s.name) })),
            el('span', { class: 'ds-ai-r', text: whoKo(s.role) }),
          )
        );
      }
      wrap.appendChild(sCard);
    }
    return wrap;
  }

  function renderCenter() {
    const p = activeProposal();
    const sc = state && state.radar_scorecard;
    const radarBadge = sc && sc.summary ? ` (${sc.summary.total})` : '';

    const tabs = el('div', { class: 'ds-tabs', role: 'tablist' },
      el('button', { type: 'button', class: 'ds-tab' + (centerTab === 'chat' ? ' on' : ''), text: '대화 · 요약', onclick: () => { centerTab = 'chat'; render(); } }),
      el('button', { type: 'button', class: 'ds-tab' + (centerTab === 'radar' ? ' on' : ''), text: '레이더 성적표' + radarBadge, onclick: () => { centerTab = 'radar'; render(); } }),
      el('button', { type: 'button', class: 'ds-tab' + (centerTab === 'sessions' ? ' on' : ''), text: '세션 · 잠금', onclick: () => { centerTab = 'sessions'; render(); } }),
    );

    const body = centerTab === 'radar' ? renderRadarTab() : (centerTab === 'sessions' ? renderSessionsTab() : renderChatTab(p));
    return el('section', { class: 'ds-col ds-center' + (mobPane !== 'center' ? ' mob-hide' : '') }, tabs, body);
  }

  function gaugeBlock(title, rightText, pct, level, subText) {
    const fill = Math.max(2, Math.min(100, Number(pct) || 0));
    const barFill = el('i', { class: level === 'bad' ? 'bad' : (level === 'warn' ? 'warn' : '') });
    barFill.style.width = fill + '%';
    return el('div', { class: 'ds-gauge' },
      el('div', { class: 'ds-g-top' },
        el('b', { text: title }),
        el('span', { class: 'ds-g-val ' + (level || 'ok'), text: rightText }),
      ),
      el('div', { class: 'ds-bar' }, barFill),
      subText ? el('div', { class: 'ds-g-sub', text: subText }) : null,
    );
  }

  function renderRightRail() {
    const sys = (state && state.system) || {};
    const srvCard = el('div', { class: 'ds-side-card' },
      el('div', { class: 'ds-sec-h' }, el('span', { text: '실시간 서버 현황' }), el('span', { text: sys.at || '' })),
    );
    if (sys.ram) {
      const r = sys.ram;
      const swap = r.swap_total_mb ? ` · 스왑 ${r.swap_used_mb}/${r.swap_total_mb}MB` : '';
      srvCard.appendChild(gaugeBlock(
        '메모리 (RAM)',
        `${r.free_pct}% 여유`,
        r.free_pct,
        r.level,
        `여유 ${r.avail_mb}MB / 전체 ${r.total_mb}MB${swap}`,
      ));
    }
    if (sys.disk) {
      const d = sys.disk;
      srvCard.appendChild(gaugeBlock(
        '디스크 (저장공간)',
        `${d.free_pct}% 여유`,
        d.free_pct,
        d.level,
        `여유 ${d.free_gb}GB / 전체 ${d.total_gb}GB`,
      ));
    }
    if (sys.cpu) {
      const c = sys.cpu;
      srvCard.appendChild(gaugeBlock(
        'CPU 여유',
        `${c.free_pct}% 여유`,
        c.free_pct,
        c.level,
        `1분 부하 ${c.load_1m} (${c.cores}코어)`,
      ));
    }
    if (!sys.ram && !sys.disk && !sys.cpu) {
      srvCard.appendChild(el('p', { class: 'ds-note', text: '서버 수치를 읽는 중이에요.' }));
    }

    const locks = (state && state.locks) || { claude: [], ag: [] };
    const aiCard = el('div', { class: 'ds-side-card' },
      el('div', { class: 'ds-sec-h' }, el('span', { text: 'AI 연결 · 상태' }), el('span', { text: `잠금 ${(locks.ag || []).length + (locks.claude || []).length}` })),
      el('div', { class: 'ds-ai-row' },
        el('div', { class: 'ds-ai-l' }, el('i', { class: 'ds-sdot done', 'aria-hidden': 'true' }), el('b', { text: 'Antigravity' })),
        el('span', { class: 'ds-ai-r', text: '주력 개발 · 활성' }),
      ),
      el('div', { class: 'ds-ai-row' },
        el('div', { class: 'ds-ai-l' }, el('i', { class: 'ds-sdot ok', 'aria-hidden': 'true' }), el('b', { text: '메인 6 / 7' })),
        el('span', { class: 'ds-ai-r', text: '블로그 · 대시보드' }),
      ),
      el('div', { class: 'ds-ai-row' },
        el('div', { class: 'ds-ai-l' }, el('i', { class: 'ds-sdot ok', 'aria-hidden': 'true' }), el('b', { text: '쇼츠 총괄 6' })),
        el('span', { class: 'ds-ai-r', text: '쇼츠 운영 · 배포' }),
      ),
      el('div', { class: 'ds-ai-row' },
        el('div', { class: 'ds-ai-l' }, el('i', { class: 'ds-sdot ok', 'aria-hidden': 'true' }), el('b', { text: '퍼프덱스 세션' })),
        el('span', { class: 'ds-ai-r', text: '크라임 · 페어 봇' }),
      ),
    );

    const sc = state && state.radar_scorecard;
    const radarCard = el('div', { class: 'ds-side-card' },
      el('div', { class: 'ds-sec-h' }, el('span', { text: '레이더 성적표' }), el('span', { text: sc ? `${sc.summary.total}종` : '분석 중' })),
      el('p', {
        class: 'ds-note',
        text: sc ? `유지 ${sc.summary.keep} · 관찰 ${sc.summary.watch} · 정리 ${sc.summary.prune} (참고용)` : '전수 백테스트가 끝나면 자동 반영됩니다.',
      }),
      el('button', {
        type: 'button',
        class: 'ds-pill',
        style: 'margin-top:8px;width:100%',
        text: '성적표 자세히 보기',
        onclick: () => { centerTab = 'radar'; mobPane = 'center'; render(); },
      }),
    );

    return el('aside', { class: 'ds-col ds-right' + (mobPane !== 'right' ? ' mob-hide' : '') }, srvCard, aiCard, radarCard);
  }

  function render() {
    if (!main || !state) return;
    if (liveEl) {
      const tm = (state.system && state.system.at) || '';
      liveEl.replaceChildren(el('i', { class: 'ds-dot', 'aria-hidden': 'true' }), tm ? `${tm} 갱신` : '실시간');
    }

    const mobBar = el('div', { class: 'ds-mob-bar' },
      el('button', { type: 'button', class: mobPane === 'left' ? 'on' : '', text: '작업 목록', onclick: () => { mobPane = 'left'; render(); } }),
      el('button', { type: 'button', class: mobPane === 'center' ? 'on' : '', text: '대화 · 성적표', onclick: () => { mobPane = 'center'; render(); } }),
      el('button', { type: 'button', class: mobPane === 'right' ? 'on' : '', text: '서버 현황', onclick: () => { mobPane = 'right'; render(); } }),
    );

    const grid = el('div', { class: 'ds-grid' },
      renderLeftRail(),
      renderCenter(),
      renderRightRail(),
    );
    main.replaceChildren(mobBar, grid);
  }

  async function load(refresh) {
    if (rfBtn) rfBtn.disabled = true;
    try {
      const data = await apiGet(refresh);
      if (data) {
        state = data;
        render();
        if (refresh) showToast('최신 상태로 갱신했어요');
      }
    } catch (e) {
      if (refresh) showToast('불러오지 못했어요');
    } finally {
      if (rfBtn) rfBtn.disabled = false;
    }
  }

  function startPolling() {
    clearInterval(pollTimer);
    pollTimer = setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      const ae = document.activeElement;
      if (ae && ae.id === 'ds-note-input') return;
      load(false);
    }, 15000);
  }

  initTheme();
  if (rfBtn) rfBtn.addEventListener('click', () => load(true));
  load(false);
  startPolling();
})();
