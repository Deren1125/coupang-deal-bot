/* AI 계정 (주인 12/19 16:38 — '공급자별로 묶고 계정마다 카드: 남은 크레딧·크레딧 만료·세션 만료·7일 사용률 막대').
   연결 탭의 칸 (바로 가기 #/connect/ai). 값은 aiacct.py:
   - 펼치면 GET /dashboard/api/aiacct/state (60초 기억). 손 입력 카드는 '값 고치기' → POST …/save (X-Dash-Token).
   - 세션이 끝난 카드만 빨간 '세션 만료됨' + '다시 로그인' — 누르면 주인이 직접 하는 길(안내 글·연결 탭 로그인 관리)만 보여 준다.
     서버에 로그인을 시키는 요청은 없다 (주인 10/26 '서버 로그인 반복 금지').
   - Antigravity 카드는 늘 보임 (주인 12/19 '넣어') — 공유 보드의 마지막 일·맡겨 둔 일 수 + 손 입력(남은 사용량 %·초기화·모델).
   - 손 입력 카드는 '○일 전 적음' 도장 — 7일 넘은 손 입력 값은 흐리게 (stamp.parts).
   글자는 모두 텍스트 노드 · 바깥 주소 없음. #main 을 다시 그리면 다시 붙인다. */
'use strict';
(() => {
const D = document, W = window;
const API = '/dashboard/api/aiacct';
const CSS = '#aia{margin:12px 0;scroll-margin-top:64px}' +
  '#aia .aia-g{margin:6px 0 14px}#aia .aia-g h3{font-size:13px;font-weight:700;color:var(--sub);margin:12px 0 8px}' +
  '#aia .aia-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}' +
  '#aia .aia-c{background:var(--tile);border:1px solid var(--line);border-radius:12px;padding:12px;min-width:0}' +
  '#aia .aia-c.exp{border-color:var(--red)}#aia .aia-h{display:flex;align-items:center;gap:6px;flex-wrap:wrap}' +
  '#aia .aia-n{font-weight:700;font-size:15px;flex:1 1 auto;min-width:0;overflow-wrap:anywhere}' +
  '#aia .aia-chip{font-size:11px;font-weight:700;border-radius:999px;padding:2px 8px;background:var(--ac-soft);color:var(--ac-ink);white-space:nowrap}' +
  '#aia .aia-chip.free{background:var(--gr-soft);color:var(--gr)}#aia .aia-chip.sub{background:var(--or-soft);color:var(--or)}' +
  '#aia .aia-b{display:inline-block;font-size:12px;font-weight:700;border-radius:8px;padding:2px 8px;margin:6px 0 0}' +
  '#aia .aia-b.warn{background:var(--or-soft);color:var(--or)}#aia .aia-b.bad{background:var(--red-soft);color:var(--red)}' +
  '#aia .aia-kv{display:flex;justify-content:space-between;gap:8px;font-size:13px;margin:6px 0 0}#aia .aia-kv .k{color:var(--sub);white-space:nowrap}' +
  '#aia .aia-kv .v{font-weight:600;text-align:right;overflow-wrap:anywhere}#aia .aia-big{font-size:20px;font-weight:800}' +
  '#aia .aia-bar{height:8px;border-radius:999px;background:var(--line);overflow:hidden;margin:8px 0 2px}' +
  '#aia .aia-bar>i{display:block;height:100%;background:var(--ac);border-radius:999px}#aia .aia-bar.hi>i{background:var(--or)}#aia .aia-bar.full>i{background:var(--red)}' +
  '#aia .ln{font-size:12px;color:var(--sub);margin:4px 0 0;overflow-wrap:anywhere}#aia .bad{color:var(--red);font-weight:700}' +
  '#aia .src{font-size:11px;color:var(--muted);margin:8px 0 0}#aia .bt{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 0}' +
  '#aia .aia-help{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 10px;margin:8px 0 0;font-size:13px}' +
  '#aia label{display:block;font-size:12px;font-weight:600;color:var(--sub);margin:8px 0 0}' +
  '#aia input{display:block;width:100%;margin:4px 0 0;font-size:16px;padding:8px 10px;min-height:44px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--text)}' +
  '#aia .note{margin:8px 0 12px}#aia .aia-st{font-size:11px;color:var(--muted);margin:6px 0 0}#aia .aia-st.old{color:var(--or);font-weight:700}' +
  '#aia .dim{opacity:.45}';
let box = null, data = null, busy = false, open = true, failed = false, jumped = '', msg = '', msgBad = false;
const editing = {}, helping = {}, drafts = {};

function el(t, a, ...kids) {
  const e = D.createElement(t);
  for (const n in a || {}) {
    const v = a[n];
    if (v == null || v === false) continue;
    if (n === 'class') e.className = v; else if (n.startsWith('on')) e.addEventListener(n.slice(2), v); else e.setAttribute(n, v === true ? '' : v);
  }
  for (const c of kids.flat(9)) if (c != null && c !== false) e.append(c.nodeType ? c : String(c));
  return e;
}
const on = () => /^#\/connect(\/|$)/.test(location.hash);
const direct = () => /^#\/connect\/ai(\/|$)/.test(location.hash);
const s = v => (typeof v === 'string' ? v : '');
const btn = (cls, label, f, off) => el('button', {class: cls, type: 'button', disabled: !!off, onclick: f}, label);
const money = n => '$' + (Math.round(Number(n) * 100) / 100).toFixed(2);
const nf = n => Number(n).toLocaleString('ko-KR');
function csrf() {
  try { return JSON.parse(D.getElementById('boot').textContent).me.csrf || ''; } catch (e) { return ''; }
}

async function load(force) {
  if (busy || (data && !force)) return;
  busy = true;
  failed = false;
  try {
    const r = await fetch(API + '/state', {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}});
    if (r.status === 200) data = await r.json(); else failed = true;
  } catch (e) { failed = true; }
  busy = false;
  draw();
}

async function save(id, body) {
  if (busy) return;
  busy = true;
  msg = '';
  draw();
  let r = null, d = {};
  try {
    r = await fetch(API + '/save', {method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: {'Content-Type': 'application/json', 'X-Dash-Token': csrf()}, body: JSON.stringify(Object.assign({card: id}, body))});
    d = await r.json();
  } catch (e) { /* 아래에서 안내 */ }
  busy = false;
  if (r && r.status === 200) {
    if (d.state) data = d.state;
    editing[id] = false;
    delete drafts[id];
    msg = s(d.text) || '저장했어요';
    msgBad = false;
  } else {
    msg = !r ? '인터넷 연결을 확인해 주세요' : r.status === 401 ? '다시 로그인해 주세요 — 새로고침하면 로그인 화면이 떠요'
      : r.status === 403 && d.code === 'csrf' ? '화면이 오래됐어요 — 새로고침해 주세요' : s(d.text) || '저장하지 못했어요 — 잠시 뒤 다시';
    msgBad = true;
  }
  draw();
}

const kv = (k, v, cls) => el('div', {class: 'aia-kv'}, el('span', {class: 'k'}, k), el('span', {class: 'v' + (cls ? ' ' + cls : '')}, v));

function bar(u) {
  const p = Math.max(0, Math.min(100, Number(u.pct) || 0));
  const r = u.reset && u.reset.text ? `${u.reset.past ? '초기화 지남' : s(u.reset.left).replace(/ 남음$/, '') + ' 뒤 초기화'} (${s(u.reset.text)})` : '';
  return [kv(s(u.label) || '사용률', `${Math.round(p)}%`),
    el('div', {class: 'aia-bar' + (p >= 95 ? ' full' : p >= 80 ? ' hi' : ''), role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': '100',
      'aria-valuenow': String(Math.round(p))}, el('i', {style: `width:${p}%`})),
    r ? el('p', {class: 'ln'}, r) : null];
}

function form(c) {
  const d = drafts[c.id] || (drafts[c.id] = {});
  const fields = (c.manual && c.manual.fields) || [];
  return el('div', {class: 'aia-help'},
    fields.map(f => el('label', {}, f.label, el('input', {type: f.kind === 'num' ? 'text' : 'text', inputmode: f.kind === 'num' ? 'decimal' : 'text',
      placeholder: f.kind === 'date' ? '2026-12-31' : f.kind === 'text' ? '예: Claude·Codex Astra' : f.kind === 'pct' ? '0~100' : '숫자',
      autocomplete: 'off', maxlength: f.kind === 'text' ? '40' : '20',
      value: d[f.key] != null ? d[f.key] : (f.value != null ? String(f.value) : ''), oninput: e => { d[f.key] = e.currentTarget.value; }}))),
    el('p', {class: 'ln'}, '비우면 지워요 · 날짜는 2026-12-31 (또는 2026-12-31T09:00) 꼴 · 키·토큰은 넣지 않아요'),
    el('div', {class: 'bt'},
      btn('sm ac', '저장', () => {
        const values = {};
        for (const f of fields) if (f.key in d) values[f.key] = d[f.key].trim();
        save(c.id, {values});
      }, busy),
      btn('sm', '취소', () => { editing[c.id] = false; delete drafts[c.id]; draw(); })));
}

function cardEl(c) {
  const expired = c.session && c.session.state === 'expired';
  const st = c.saved && c.saved.text ? c.saved : null;
  const old = new Set(st && st.old ? (st.parts || []) : []);
  const dim = (part, node) => { if (old.has(part) && node && node.classList) node.classList.add('dim'); return node; };
  const kids = [el('div', {class: 'aia-h'}, el('span', {class: 'aia-n'}, s(c.name)),
    el('span', {class: 'aia-chip ' + s(c.kind)}, s(c.kind_label)))];
  if (c.badge) kids.push(el('span', {class: 'aia-b ' + s(c.badge.tone)}, s(c.badge.text)));
  if (c.status === 'none') kids.push(el('p', {class: 'ln'}, s(c.note) || '정보 없음'));
  else if (c.note) kids.push(el('p', {class: 'ln'}, s(c.note)));
  if (c.credit) kids.push(kv('남은 크레딧', el('span', {class: 'aia-big'}, money(c.credit.left_usd)),
    ''), el('p', {class: 'ln'}, `${s(c.credit.label)} ${money(c.credit.total_usd)} 중`));
  if (c.remain) kids.push(dim('remain', kv('남은 양', `${nf(c.remain.value)}${s(c.remain.unit)}`)));
  if (c.credit_exp) kids.push(dim('credit_exp', kv(s(c.credit_exp.label) || '크레딧 만료', `${s(c.credit_exp.text)} · ${s(c.credit_exp.left)}`, c.credit_exp.past ? 'bad' : '')));
  for (const f of c.facts || []) kids.push(dim('fact:' + s(f.key), el('div', {class: 'aia-kv', 'data-fact': s(f.key)},
    el('span', {class: 'k'}, s(f.k)), el('span', {class: 'v'}, s(f.v)))));
  if (c.session && c.session.text) kids.push(dim('session', kv('세션', s(c.session.text), expired || c.session.state === 'error' ? 'bad' : '')));
  if (c.usage) kids.push(...bar(c.usage).map(n => dim('usage', n)));
  for (const ln of c.lines || []) kids.push(dim('lines', el('p', {class: 'ln'}, s(ln))));
  if (st) kids.push(el('p', {class: 'aia-st' + (st.old ? ' old' : '')}, s(st.text) + (st.old ? ' — 오래된 값이에요, 다시 적어 주세요' : '')));
  const bt = [];
  if (expired && c.login) bt.push(btn('sm ac', '다시 로그인', () => { helping[c.id] = !helping[c.id]; draw(); }));
  if (c.manual) bt.push(btn('sm', editing[c.id] ? '닫기' : s(c.manual.title) || '값 고치기', () => { editing[c.id] = !editing[c.id]; draw(); }));
  if (bt.length) kids.push(el('div', {class: 'bt'}, bt));
  if (expired && c.login && helping[c.id]) kids.push(el('div', {class: 'aia-help', role: 'note'}, el('p', {}, s(c.login.text)),
    /^#\//.test(s(c.login.href)) ? el('a', {class: 'sm', href: c.login.href}, '연결 탭 로그인 관리 열기') : null,
    el('p', {class: 'ln'}, '서버가 스스로 로그인하지 않아요 — 주인이 직접 할 때만')));
  if (c.manual && editing[c.id]) kids.push(form(c));
  if (c.source) kids.push(el('p', {class: 'src'}, '출처: ' + s(c.source)));
  return el('div', {class: 'aia-c' + (expired ? ' exp' : ''), 'data-card': s(c.id)}, kids);
}

function body() {
  if (!data) return [el('p', {class: 'note'}, failed ? '불러오지 못했어요 — 접었다 다시 펼쳐 주세요' : '불러오는 중…')];
  const out = [];
  if (data.error) out.push(el('p', {class: 'note bad'}, s(data.error)));
  for (const g of data.groups || []) {
    out.push(el('div', {class: 'aia-g'}, el('h3', {}, s(g.provider)), el('div', {class: 'aia-grid'}, (g.cards || []).map(cardEl))));
  }
  if (msg) out.push(el('p', {class: 'note' + (msgBad ? ' bad' : ''), role: 'status'}, msg));
  out.push(el('div', {class: 'bt'}, btn('sm', '새로 읽기', () => load(true), busy)));
  out.push(el('p', {class: 'note'}, `${s(data.at).replace('T', ' ').slice(5, 16)} 기준 · ${s(data.rule)}`));
  return out;
}

function draw() {
  if (!box) return;
  box.replaceChildren(el('div', {class: 'box', style: 'padding:0 14px'},
    el('button', {class: 'fold', type: 'button', 'aria-expanded': open ? 'true' : 'false', onclick: () => {
      open = !open;
      if (open) load();
      draw();
    }}, 'AI 계정 (크레딧·사용률·세션)'),
    ...(open ? body() : [])));
}

function mount() {
  const m = D.getElementById('main');
  if (!m) return;
  if (!on()) { jumped = ''; return; }
  if (!box) {
    if (!D.getElementById('aia-css')) D.head.append(el('style', {id: 'aia-css'}, CSS));
    box = el('section', {id: 'aia', 'aria-label': 'AI 계정'});
    draw();
  }
  if (box.parentNode !== m) {  // 연결 탭을 다시 그리면 빠짐 → 대시보드 로그인(없으면 계정 정리·로그인 관리) 칸 아래에
    const up = D.getElementById('dac') || D.getElementById('acm') || D.getElementById('lgp');
    if (up && up.parentNode === m) up.after(box); else m.prepend(box);
  }
  if (open) load();
  if (direct() && jumped !== location.hash) {
    jumped = location.hash;
    if (!open) { open = true; draw(); load(); }
    setTimeout(() => { if (box.scrollIntoView) box.scrollIntoView({block: 'start'}); }, 60);
  } else if (!direct()) jumped = '';
}

function start() {
  const m = D.getElementById('main');
  if (!m) return;
  new MutationObserver(mount).observe(m, {childList: true});
  W.addEventListener('hashchange', mount);
  mount();
}
W.SBAiAcct = {mount};
if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', start); else start();
})();
