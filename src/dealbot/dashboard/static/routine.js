/* 오늘 할 일 (주인 10/27 — 손일 하루 5번). 할 일 탭 맨 위 칸(급한 알림만 그 위) · GET /dashboard/api/routine (routine.py).
   #main 을 다시 그리면 같은 칸을 다시 붙임 (logins.js 틀). 체크는 단추 (app.js 는 입력 칸 커서 동안 그리기를 미룸).
   그 아래 에이블리 링크 부탁 (10/28): 폰 앱에서 만든 링크를 붙여 넣어 blog.similar_links {blog, pid, links, rid}. */
'use strict';
(() => {
const D = document, W = window;
const CSS = '.rt .box,.box.rt{padding:4px 16px 6px;margin-bottom:20px}.rt .sl{display:flex;align-items:center;gap:10px;width:100%;min-height:56px;padding:12px 0;' +
  'border:0;border-top:1px solid var(--line);background:none;text-align:left;color:var(--text)}.rt .box>.sl:first-child,.box.rt>.sl:first-child{border-top:0}' +
  '.rt .sl b{flex:1;min-width:0;font-size:15px;line-height:1.4}.rt .sl span{font-size:13px;color:var(--sub);font-weight:500}' +
  '.rt .sl.cur span{color:var(--ac-ink);font-weight:600}.rt .it{display:flex;gap:12px;align-items:flex-start;padding:14px 0}' +
  '.rt .it+.it{background:linear-gradient(var(--line),var(--line)) 56px 0/100% 1px no-repeat}' +
  '.rt .cb{flex:none;width:44px;height:44px;padding:0;border:2px solid var(--fline);border-radius:12px;background:var(--field);color:var(--gr);font-size:20px}' +
  '.rt .cb[aria-checked=true]{background:var(--gr-soft);border-color:var(--gr)}.rt .it .grow{flex:1;min-width:0;padding-top:10px}' +
  '.rt .t{display:block;font-size:15px;font-weight:600;line-height:1.45;overflow-wrap:anywhere}.rt .dn .t{text-decoration:line-through;color:var(--sub)}.rt .sc{display:inline-block;margin-left:6px;padding:0 7px;border-radius:9px;font-size:12px;font-weight:600;line-height:20px;font-style:normal;color:var(--sub);background:var(--line);white-space:nowrap}.rt .sc.h{color:#E8590C;background:rgba(232,89,12,.14)}.rt .sc.ok{color:var(--gr);background:var(--gr-soft)}.rt .sc.now{margin:0 6px 0 0;color:#fff;background:#E8590C}.rt .pp .sm[disabled]{opacity:.55}' +
  '.rt .s{display:block;margin-top:3px;font-size:13px;line-height:1.5;color:var(--sub);overflow-wrap:anywhere}.rt .bt{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}' +
  '.rt a.sm{display:inline-flex;align-items:center;text-decoration:none;color:var(--text)}.rt a.sm.ac{color:var(--ac-on)}' +
  '.rt .bar{height:6px;border-radius:3px;background:var(--line);overflow:hidden;margin:0 0 14px}.rt .bar i{display:block;height:100%;background:var(--gr)}' +
  '.rt .pp .sm{flex:1 1 30%;min-height:48px;font-size:15px;font-weight:600;justify-content:center}' +
  '.rt .ab .grow{padding-top:0}.rt .ab+.ab{background-position:0 0}.rt .pf .fl{flex:1 1 60%;min-width:0;font-size:16px}' +
  '.rt .pf .sm{min-height:48px;font-size:15px;font-weight:600;padding:0 18px}.rt .er{color:var(--red)}' +
  '.bk{padding:0 16px 4px}.bk .bh{display:flex;align-items:center;gap:12px;width:100%;min-height:64px;padding:14px 0 10px;border:0;background:none;text-align:left;color:var(--text)}' +
  '.bk .dt{flex:none;width:12px;height:12px;border-radius:50%}.bk .bn2{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}' +
  '.bk .bn2 b{font-size:17px;line-height:1.3}.bk .bn2 span{font-size:13px;color:var(--sub)}.bk .cv{flex:none;font-size:14px;font-weight:600;color:var(--ac-ink)}' +
  '.bk .bar{margin:0 0 12px}.rt .sg{display:flex;justify-content:space-between;margin:14px 0 2px;font-size:13px;font-weight:700;color:var(--sub)}' +
  '.rt .sg i{font-style:normal;font-weight:600}.rt .mi{padding:10px 0;gap:10px}.rt .mi .grow{padding-top:2px}.rt .mi .t{font-size:14px}' +
  '.rt .mi .bt{margin-top:8px;gap:6px}.rt .mi .sm{min-height:36px;padding:0 12px;font-size:13px}' +
  '.bk .hu{margin-left:8px;padding:2px 8px;border-radius:999px;background:var(--red);color:#fff;font-size:12px;font-style:normal;font-weight:700;vertical-align:2px}' +
  '.bk .itm{margin:8px 0}.rt .ath{flex:none;width:76px;height:76px;object-fit:cover;border-radius:10px;background:var(--line)}' +
  '.rt .sv .grow{padding-top:0}.rt .sv .bt{gap:6px;margin-top:10px}.rt .sv .sm{min-height:40px;padding:0 10px;font-size:13px}.rt .sv .sc{margin:0;line-height:40px;padding:0 10px;border-radius:10px;font-size:13px}#sht{margin-bottom:6px}' +
  '#ntc{margin-bottom:6px}#ntc .box{padding:2px 14px 6px}#ntc .na{margin:10px 0 0;font-size:12px;font-weight:700;color:var(--sub)}#ntc .nl{display:block;padding:7px 0;border-top:1px solid var(--line);color:var(--text);text-decoration:none}' +
  '#ntc .na+.nl{border-top:0}#ntc .nl b{display:block;font-size:14px;font-weight:600;line-height:1.4;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#ntc .nl span{display:block;font-size:13px;line-height:1.4;color:var(--sub);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
  '#ntc .nl.dn{opacity:.45}#ntc .nl.bad b{color:var(--red)}#ntc .nz{margin:8px 0 4px;font-size:13px;color:var(--sub)}';
let box = null, data = null, at = 0, timer = null, busy = false, tt = null, open = {}, cur = '', sig = '';
const bo = {};
let up = null, sq = null, sbx = null;  // 숏폼·릴스·롱폼 올리기 (uploadplan.py · 주인 11/09 '릴스·쇼츠·룩북도 다 할 일 탭에')  // 블로그별 칸 펼침 (주인 11/09 '한 블로그 로그인하면 그 블로그 일 몰아서')
const HIDE = new Set(['sns']);  // 할 일 탭에서 뺀 종류 (주인 12/11 — 숏폼·롱폼은 다시 넣음)
const kindOf = i => i.blog || (i.group === 'SNS' ? 'sns' : '');
function prune(d) {  // SNS 줄(블로그 프로그램 group 'SNS'·스레드 세션 몫)은 할 일 칸·'오늘 손일 n/m' 수에서 뺌
  if (!d || !Array.isArray(d.slots)) return d;
  for (const s of d.slots) {
    s.items = (s.items || []).filter(i => !HIDE.has(kindOf(i)));
    s.done = s.items.filter(i => i.done).length; s.total = s.items.length; s.min_left = s.items.reduce((n, i) => n + (i.done ? 0 : i.min), 0);
  }
  d.done = d.slots.reduce((n, s) => n + s.done, 0); d.total = d.slots.reduce((n, s) => n + s.total, 0);
  return d;
}
const typed = {}, sent = {}, errs = {};  // 붙여 넣던 글 · 넣은 부탁(다음 목록까지 숨김) · 안 된 이유

function el(t, a, ...kids) {
  const e = D.createElement(t);
  for (const n in a || {}) {
    const v = a[n];
    if (v == null || v === false) continue;
    if (n === 'class') e.className = v; else if (n === 'text') e.textContent = v;
    else if (n.startsWith('on')) e.addEventListener(n.slice(2), v); else e.setAttribute(n, v === true ? '' : v);
  }
  for (const c of kids.flat(9)) if (c != null && c !== false) e.append(c.nodeType ? c : String(c));
  return e;
}
const on = () => /^(#\/?(todo(\/\w*)?\/?)?)?$/.test(location.hash) && !/\/(deal|ev)\/?$/.test(location.hash);  // #/todo · #/todo/<종류> (딜만 보기 #/todo/deal · 이벤트 #/todo/ev 는 아님)
function toast(text) {
  const t = D.getElementById('toast');
  if (!t) return;
  t.replaceChildren(el('span', {text}));
  t.hidden = false;
  clearTimeout(tt);
  tt = setTimeout(() => { t.hidden = true; }, 3000);
}
function csrf() {
  try { return JSON.parse(D.getElementById('boot').textContent).me.csrf || ''; } catch (e) { return ''; }
}
const rid = () => 'c_' + Array.from(crypto.getRandomValues(new Uint8Array(12)), b => (b % 36).toString(36)).join('');

const ids = () => data && data.slots ? data.slots.flatMap(s => s.items.map(i => i.id)) : [];
async function load() {
  if (busy) return;
  busy = true;
  try {
    const r = await fetch('/dashboard/api/routine', {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}});
    if (r.status === 200) { data = prune(await r.json()); at = Date.now(); }
    if (by()) { const u = await fetch('/dashboard/api/uploads', {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}}); if (u.status === 200) up = await u.json(); }
  } catch (e) { /* 다음에 다시 */ }
  await sload();
  await nload();
  busy = false;
  const c = data && (data.slots || []).find(s => s.current);
  if (c && c.key !== cur) { cur = c.key; open = {[cur]: true, tm: open.tm, rs: open.rs}; }
  const a = D.activeElement;
  if (!(a && a.tagName === 'INPUT' && box && box.contains(a))) draw();  // 붙여 넣는 중이면 다음에
  const k = ids().join() + ssig();
  if (k !== sig && W.dispatchEvent) { sig = k; W.dispatchEvent(new Event('sb-routine')); }  // app.js 가 겹친 할 일을 빼고 다시 그림
  hdr();
  if (W.SBHub && W.SBHub.draw) W.SBHub.draw();  // 종류 목록의 소식·점검 줄 (todohub.js — 새 신호를 만들지 않고 바로 다시 그림)
  clearTimeout(timer);
  if (on() && D.visibilityState === 'visible') timer = setTimeout(load, 300000);
}

function recount() {
  data.done = 0;
  for (const s of data.slots) {
    s.done = s.items.filter(i => i.done).length;
    s.min_left = s.items.reduce((n, i) => n + (i.done ? 0 : i.min), 0);
    data.done += s.done;
  }
}

async function send(body, u) {
  let r = null, d = {};
  try {
    r = await fetch(u || '/dashboard/api/action', {method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: {'Content-Type': 'application/json', 'X-Dash-Token': csrf()}, body: JSON.stringify(body)});
    d = await r.json().catch(() => ({}));
  } catch (x) { r = null; }
  return [r ? r.status : 0, d];
}
const why = (s, d, f) => !s ? '인터넷 연결을 확인해 주세요' : s === 401 ? '다시 로그인해 주세요 — 새로고침하면 로그인 화면이 떠요'
  : s === 403 && d.code === 'csrf' ? '화면이 오래됐어요 — 새로고침해 주세요' : d.text || f;

async function check(it) {
  const v = !it.done;
  it.done = v; recount(); draw(); bump();
  const [s, d] = await send({action: 'routine.done', args: {id: it.id, done: v}, cid: rid(), ctoken: null});
  if (s === 200 && d.status === 'ok') { if (/^(pub|rsv):/.test(it.id) || /깨어나면/.test(d.text)) toast(d.text); return; }
  it.done = !v; recount(); draw(); bump();
  toast(why(s, d, '체크하지 못했어요 — 잠시 뒤 다시'));
}

// 에이블리 링크 부탁 (주인 10/28) — 넣으면 줄을 숨기고, 블로그 프로그램 결과가 실패면 이유와 함께 다시 보임
async function put(r, f, b, m) {
  const v = f.value.trim();
  if (!v) { m.textContent = '에이블리 앱에서 만든 링크를 먼저 붙여 넣어 주세요'; return; }
  b.disabled = true; m.textContent = '넣는 중…';
  const body = {action: 'blog.similar_links', args: {blog: 'issue', pid: r.pid, links: [v], rid: r.rid}, cid: rid(), ctoken: null};
  let [s, d] = await send(body);
  if (s === 409 && d.ctoken && W.confirm && W.confirm(d.title || '이대로 넣을까요?')) { body.ctoken = d.ctoken; [s, d] = await send(body); }
  b.disabled = false;
  if (s === 202 || (s === 200 && d.status === 'ok')) {
    sent[r.rid] = 1; delete typed[r.rid]; delete errs[r.rid]; toast('넣었어요'); draw();
    if (d.id) watch(d.id, r.rid, 0);
    return;
  }
  m.textContent = d.status === 'confirm' ? '취소했어요' : why(s, d, '넣지 못했어요 — 잠시 뒤 다시');
}
async function watch(id, k, n) {
  let x = null;
  try {
    const r = await fetch('/dashboard/api/actions?ids=' + id, {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}});
    x = ((await r.json()).actions || [])[0];
  } catch (e) { x = null; }
  if (x && /^(error|rejected|expired)$/.test(x.status)) {
    delete sent[k]; errs[k] = x.text || '넣지 못했어요 — 다시 넣어 주세요'; toast(errs[k]); draw();
  } else if (!(x && x.status === 'ok') && n < 60) setTimeout(() => watch(id, k, n + 1), 3000);
}
const won = n => n ? n.toLocaleString('ko-KR') + '원' : '';
function req(r) {
  const m = el('span', {class: 's' + (errs[r.rid] ? ' er' : ''), role: 'status'}, errs[r.rid] || '');
  const f = el('input', {class: 'fl', type: 'text', placeholder: '여기에 링크 붙여넣기', autocomplete: 'off', autocapitalize: 'off',
    spellcheck: 'false', enterkeyhint: 'done', 'aria-label': `${r.name} 에이블리 링크`, oninput: e => { typed[r.rid] = e.currentTarget.value; }});
  f.value = typed[r.rid] || '';
  const b = el('button', {class: 'sm ac', type: 'button', onclick: () => put(r, f, b, m)}, '넣기');
  // 주인 10/29 '사진 보고 디자인이 비슷해야' — 같은 상품 사진 · 후기 · 만족 · 글 속 옷과 닮음
  const facts = [r.reviews && `후기 ${r.reviews.toLocaleString('ko-KR')}개`, r.satisfaction && `만족 ${r.satisfaction}%`, r.sim && `닮음 ${r.sim}점`].filter(Boolean);
  return el('div', {class: 'it ab', 'data-rid': r.rid},
    r.thumb ? el('img', {class: 'ath', src: '/dashboard/thumb/' + encodeURIComponent(r.thumb), alt: `${r.name} 사진`, loading: 'lazy'}) : null,
    el('div', {class: 'grow'}, el('span', {class: 't'}, r.name),
    el('span', {class: 's'}, [r.piece, won(r.price), r.shop].filter(Boolean).join(' · ')),
    facts.length ? el('span', {class: 's'}, facts.join(' · ')) : null,
    el('span', {class: 's'}, [r.title && `글: ${r.title}`, r.due_text && `발행 ${r.due_text} 전`].filter(Boolean).join(' · ')),
    el('div', {class: 'bt'}, el('a', {class: 'sm', href: r.url, target: '_blank', rel: 'noopener noreferrer'}, '에이블리에서 열기 ↗')),
    el('div', {class: 'bt pf'}, f, b), m));
}
function ably() {
  const rs = data && data.ably && data.ably.rows ? data.ably.rows.filter(r => !sent[r.rid]) : [];
  cnt.ab = rs.length;
  return rs.length ? [el('div', {class: 'top', style: 'margin:4px 0 6px'}, el('h2', {}, `에이블리 링크 부탁 (${rs.length})`)),
    data.ably.note ? el('p', {class: 'note', style: 'margin:0 0 10px'}, data.ably.note) : null, el('div', {class: 'box'}, rs.map(req))] : [];
}

function copy(text) {
  const c = W.navigator && W.navigator.clipboard;
  (c && c.writeText ? c.writeText(text) : Promise.reject(new Error('x')))
    .then(() => toast('복사했어요'), () => toast('복사하지 못했어요 — 글을 길게 눌러 복사해 주세요'));
}

// 본문 복사 (10/27): html+글 한 번에 · 안 되면 화면 밖 칸에 DOM 으로 담아 복사 (html 글을 그대로 넣지 않음 · on*·스크립트 한 번 더 뺌)
function rich(p) {
  const c = W.navigator && W.navigator.clipboard, B = (t, y) => new Blob([t], {type: y});
  if (!c || !c.write || !W.ClipboardItem) return off(p);
  c.write([new W.ClipboardItem({'text/html': B(p.html, 'text/html'), 'text/plain': B(p.text, 'text/plain')})]).then(() => toast('복사했어요'), () => off(p));
}
function off(p) {
  let ok = false;
  try {
    const doc = new DOMParser().parseFromString(p.html, 'text/html'), d = el('div', {contenteditable: 'true',
      style: 'position:fixed;left:-9999px;top:0;width:600px;opacity:0'}), r = D.createRange(), s = W.getSelection();
    doc.querySelectorAll('script,style,iframe,object,embed,link,meta').forEach(x => x.remove());
    doc.querySelectorAll('*').forEach(x => [...x.attributes].forEach(a => /^on/i.test(a.name) && x.removeAttribute(a.name)));
    d.append(...Array.from(doc.body.childNodes, n => D.importNode(n, true)));
    D.body.append(d);
    r.selectNodeContents(d); s.removeAllRanges(); s.addRange(r);
    ok = D.execCommand('copy');
    s.removeAllRanges(); d.remove();
  } catch (e) { ok = false; }
  toast(ok ? '복사했어요' : '복사하지 못했어요 — 잠시 뒤 다시');
}
const big = (label, f) => el('button', {class: 'sm', type: 'button', onclick: f}, label);
// 아직 못 쓰는 묶음 (주인 11/14 '만드는 중인 옛 묶음을 복사하게 두지 않기'): 새 원고 만드는 중·못 만듦(paste.stale) · 자동 점검에 걸림(gate.ok 거짓)
const nr = it => !!it.paste && (!!it.paste.stale || !!(it.gate && it.gate.ok === false));
const OLD = 600000;  // 받은 지 10분 넘은 목록으로는 복사하지 않음 — 그새 묶음이 바뀌었을 수 있어 먼저 새로 받음
async function body(p) {
  if (Date.now() - at <= OLD) return rich(p);
  await load();
  toast(Date.now() - at <= OLD ? '목록을 새로 받았어요 — 한 번 더 눌러 주세요' : '목록을 새로 받지 못했어요 — 인터넷 연결을 확인해 주세요');
}
function paste(it) {
  const p = it.paste, g = it.gate;
  // 못 쓰는 묶음은 누를 수 없는 단추 하나 (본문 복사 없음) · 제목 복사는 그대로
  if (nr(it)) return [el('div', {class: 'bt pp'}, big('제목 복사', () => copy(p.title)), el('button', {class: 'sm', type: 'button', disabled: true},
    p.stale && p.why === 'review' ? p.reason : p.stale && p.why !== 'failed' ? '새 원고 만드는 중 — 잠시 뒤' : '고치는 중 · ' + (p.stale ? p.reason : g.text))),
  el('span', {class: 's'}, '다 되면 본문 복사 단추가 다시 떠요 — 그때까지 이 글은 올리지 않아도 돼요')];
  // 태그는 '꾸미기'가 발행 설정창에 넣어 줘서 따로 복사 단추 없음 (주인 11/06 '태그 복사 안 해도 들어가는데')
  return [el('div', {class: 'bt pp'}, big('제목 복사', () => copy(p.title)), big('본문 복사', () => body(p))),
  el('span', {class: 's'}, "본문은 글쓰기에 바로 붙이지 말고 — 빈 본문을 한 번 누르고 책갈피 '꾸미기' → 뜨는 칸에 붙여넣기 (태그도 저절로)"
    + (it.pubnow && !it.when ? ' · 예약 칸은 그대로(현재) — 지금 바로 발행' : '')
    + (it.when ? ` · 예약 ${it.when.label}${it.when.rule ? ' (새로 고름)' : ''} 도 채워 줘요 — 발행 단추만 직접` : ''))];
}

function item(it) {
  if (by() && it.group === '이웃') return mini(it);
  const m = /^(?:pub|rsv):(\w+):(\d+)$/.exec(it.id), ph = m && (W.SBPh || {})[`post-${m[1]}-${m[2]}`], pk = ph && ph.kind === 'photos' ? ph : null;
  const btns = it.done ? [] : [pk ? el('button', {class: 'sm', type: 'button', onclick: () => { location.hash = '#/i/' + pk.iid; }}, '사진 올리기') : [],
    it.copy.map(c => el('button', {class: 'sm', type: 'button', onclick: () => copy(c.text)}, c.label)),
    it.links.map(l => el('a', {class: 'sm', href: sf(l.url), target: '_blank', rel: 'noopener noreferrer'}, l.label))].flat();
  return el('div', {class: 'it' + (it.done ? ' dn' : ''), 'data-id': it.id},
    el('button', {class: 'cb', type: 'button', role: 'checkbox', 'aria-checked': it.done ? 'true' : 'false', 'aria-label': it.title,
      onclick: () => check(it)}, it.done ? '✓' : ''),
    el('div', {class: 'grow'}, el('span', {class: 't'}, it.pubnow && !it.done ? el('i', {class: 'sc now'}, '⚡ 지금 발행') : null, it.title, it.sc ? el('i', {class: 'sc' + (it.hot ? ' h' : '')}, it.sc) : null,
      typeof it.fresh==='number'&&!it.done?el('i',{class:'sc'},`신선도 ${it.fresh.toFixed(2)}`):null,
      !it.done&&it.when?el('i',{class:'sc h'},`📅 ${it.when.label} 예약`):null,it.paste&&it.gate&&it.gate.ok&&!nr(it)?el('i',{class:'sc ok'},'점검 통과'):null),
      el('span', {class: 's'}, [by() ? it.group : it.tag, `${it.min}분`, it.note, pk && pk.status.split(' · ')[0]].filter(Boolean).join(' · ')),
      it.paste && !it.done ? paste(it) : null, btns.length ? el('div', {class: 'bt'}, btns) : null));
}

const sf = u => (navigator.standalone === true && /^https:\/\/(m\.)?blog\.naver\.com\//.test(u || '')) ? 'x-safari-' + u : u;
const nbUrl = (it, u, msg) => /^https:\/\/(m\.)?blog\.naver\.com\/[\w-]+(\/\d+)?$/.test(u) ? u + '#' + (msg ? 'bmmsg=' + encodeURIComponent(msg) + '&' : '') + 'bmb=' + it.blog : u;
function mini(it) {
  const t = it.title.replace(/^(서로이웃 신청|공감·댓글) · /, ''), nb = it.id.startsWith('nb-add:'),
    why = nb && it.note, msg = nb && (it.copy.find(c => c.label == '멘트') || {}).text;
  return el('div', {class: 'it mi' + (it.done ? ' dn' : ''), 'data-id': it.id},
    el('button', {class: 'cb', type: 'button', role: 'checkbox', 'aria-checked': it.done ? 'true' : 'false', 'aria-label': it.title,
      onclick: () => check(it)}, it.done ? '✓' : ''),
    el('div', {class: 'grow'}, el('span', {class: 't'}, t), why ? el('span', {class: 's'}, why) : null,
      msg && !it.done ? el('span', {class: 's'}, '멘트 · ' + msg) : null, it.done ? null : el('div', {class: 'bt'},
      it.links.map(l => el('a', {class: 'sm', href: sf(nbUrl(it, l.url, msg)), target: '_blank', rel: 'noopener noreferrer'}, l.label + ' ↗')),
      it.copy.map(c => el('button', {class: 'sm', type: 'button', onclick: () => copy(c.text)}, c.label + ' 복사')))));
}

function slot(s) {
  const all = s.total && s.done === s.total;
  const tail = !s.total ? '없음' : `${s.done}/${s.total}` + (all ? ' · 끝' : ` · 약 ${s.min_left}분`) + (s.current ? ' · 지금' : '');
  return [el('button', {class: 'sl' + (s.current ? ' cur' : ''), type: 'button', 'aria-expanded': open[s.key] ? 'true' : 'false',
    onclick: () => { open[s.key] = !open[s.key]; draw(); }}, el('b', {}, `${open[s.key] ? '▾' : '▸'} ${s.label} ${s.at}`), el('span', {}, tail)),
    open[s.key] ? s.items.filter(i => !(i.paste && !i.done)).map(item) : null];
}
const frCmp = (a, b) => (b.fresh ?? -1) - (a.fresh ?? -1);
const BNM = {hotdeal: '라커룸', issue: '데런픽', finance: '트로트'};
function groupNow(ns) {
  const m = new Map();
  ns.forEach(i => { const k = i.blog || ''; (m.get(k) || m.set(k, []).get(k)).push(i); });
  return [...m.entries()].sort((a, b) => frCmp(a[1][0], b[1][0]))
    .flatMap(([b, g]) => [sh(BNM[b] || b || '기타', g.length), g.map(item)]);
}
function pasteBox() {
  const ps = data && data.slots ? data.slots.flatMap(s => s.items.filter(i => i.paste && !i.done)).sort((a, b) => nr(a) - nr(b) || !!b.pubnow - !!a.pubnow || frCmp(a, b)) : [],
    now = ps.filter(i => !nr(i) && i.pubnow), rest = now.length ? ps.filter(i => nr(i) || !i.pubnow) : ps, mk = rest.filter(nr).length, out = [];
  if (now.length) out.push(el('div', {class: 'top', style: 'margin:4px 0 6px'}, el('h2', {}, `⚡ 지금 발행할 글 (${now.length} · 블로그별 신선도순)`),
    el('a', {class: 'lnk', href: '#/connect'}, '꾸미기 설치')), el('div', {class: 'box'}, groupNow(now)));
  if (rest.length) out.push(el('div', {class: 'top', style: 'margin:4px 0 6px'}, el('h2', {}, `붙여넣기 대기 (준비 ${rest.length - mk} · 만드는 중 ${mk})`),
    now.length ? null : el('a', {class: 'lnk', href: '#/connect'}, '꾸미기 설치')), el('div', {class: 'box'}, rest.map(item)));
  return out;
}

function rising() {
  const xs = data && data.rising || [];
  return xs.length ? el('div', {class: 'bn rz', style: 'display:flex;flex-wrap:wrap;gap:6px;align-items:center'}, '⚡ 막 뜨는 중 — 누르면 Pick 글 쓰기', xs.map(k => el('button', {class: 'sm', type: 'button', onclick: e => write(k, e)}, k))) : null;
}
async function write(k, e) {
  e.currentTarget.disabled = true;
  const [s, d] = await send({action: 'blog.issue', args: {keyword: k}, cid: rid(), ctoken: null});
  toast(s === 202 || s === 200 ? `'${k}' Pick 글 쓰기 시작 — 몇 분 뒤 발행 대기에 떠요` : why(s, d, '시작하지 못했어요 — 잠시 뒤 다시'));
}
const by = () => { try { return W.localStorage.getItem('rt-by') !== 'slot'; } catch (e) { return true; } };
function setBy(v) { try { W.localStorage.setItem('rt-by', v); } catch (e) { /* 이번만 */ } draw(); bump(); }
const bump = () => by() && W.dispatchEvent && W.dispatchEvent(new Event('sb-routine'));
const ORD = {'발행': 0, '예약': 1, '이웃': 2, 'SNS': 3};
const mine = k => data && data.slots ? data.slots.flatMap(s => s.items).filter(i => kindOf(i) === k)
  .sort((a, b) => a.done - b.done || nr(a) - nr(b) || (b.sco + 1 || 0) - (a.sco + 1 || 0) || !!b.paste - !!a.paste || ORD[a.group] - ORD[b.group]) : [];
const DOT = {issue: '#F2B400', finance: '#3B82F6', hotdeal: '#EF4444', deals: '#F97316', sns: '#10B981', shorts: '#A855F7', '': '#94A3B8'};
const SEC = [['올리기', i => i.group === '발행' || i.group === '예약'], ['이웃 글 들르기 (공감·댓글)', i => i.id.startsWith('nb-visit')],
  ['서로이웃 신청', i => i.id.startsWith('nb-add')], ['그 밖', i => true]];
const sh = (t, n) => el('p', {class: 'sg'}, t, n ? el('i', {}, n) : null);
const URG_ACT = new Set(['owner_todo', 'upload_error', 'claim_check']);
const urows = () => { const s = sids(); return up && Array.isArray(up.todo_items) ? up.todo_items.filter(x => !x.lb && !s.has(x.id)) : []; };  // 새 칸(sht)에 같은 id 가 있으면 새 칸만 (12/30)
async function udone(x) {
  const v = !x.done;
  x.done = v; bump();
  const [st, d] = await send({action: 'uploads.done', args: {id: x.id, done: v}, cid: rid(), ctoken: null});
  if (!(st === 200 && d.status === 'ok')) { x.done = !v; bump(); toast(why(st, d, '체크하지 못했어요 — 잠시 뒤 다시')); }
}
function vid(x) {
  const acts = Array.isArray(x.actions) ? x.actions : [], manual = x.platform !== 'todo' && !acts.some(a => URG_ACT.has(a.kind));
  const tg = (x.tags || []).map(t => '#' + t).join(' '), d = [x.desc, tg].filter(Boolean).join('\n\n');
  const openU = x.action_url && x.action_url !== x.watch_url && x.action_url !== x.file_url ? x.action_url : '';
  const hint = acts.map(a => a.hint).filter(Boolean).join(' · ') || x.note || '';
  return el('div', {class: 'it mi' + (x.done ? ' dn' : ''), 'data-id': 'up:' + x.id},
    el('button', {class: 'cb', type: 'button', role: 'checkbox', 'aria-checked': x.done ? 'true' : 'false', 'aria-label': x.title || x.what, onclick: () => udone(x)}, x.done ? '✓' : ''),
    el('div', {class: 'grow'}, el('span', {class: 't'}, acts.map(a => el('i', {class: 'sc h'}, a.badge)), x.title || [x.plat, x.what].filter(Boolean).join(' · ')),
      el('span', {class: 's'}, [x.plat, x.what, x.hm || x.when_text, hint].filter(Boolean).join(' · ')),
      x.done ? null : el('div', {class: 'bt'},
        x.watch_url ? el('a', {class: 'sm', href: x.watch_url, target: '_blank', rel: 'noopener noreferrer'}, '유튜브 열기 ↗') : null,
        openU ? el('a', {class: 'sm ac', href: openU, target: '_blank', rel: 'noopener noreferrer'}, '바로 열기 ↗') : null,
        manual && x.file_url ? el('a', {class: 'sm', href: x.file_url, target: '_blank', rel: 'noopener noreferrer'}, '파일 받기 ↗') : null,
        manual && x.title ? el('button', {class: 'sm', type: 'button', onclick: () => copy(x.title)}, '제목 복사') : null,
        manual && d ? el('button', {class: 'sm', type: 'button', onclick: () => copy(d)}, '설명·태그 복사') : null)));
}
function shAuto() {
  if (!up || (!up.auto_summary && !up.inbox_url)) return null;
  const ln = (up.auto_summary && up.auto_summary.line) || (up.err || '자동 발행 정상 · 지금 손댈 영상 없어요');
  return el('div', {class: 'it mi', 'data-id': 'sh-auto'}, el('span', {class: 'cb', style: 'opacity:.35'}),
    el('div', {class: 'grow'}, el('span', {class: 't'}, '🤖 ' + ln),
      el('div', {class: 'bt'},
        up.inbox_url ? el('a', {class: 'sm', href: up.inbox_url, target: '_blank', rel: 'noopener noreferrer'}, '📥 클립 올리기 ↗') : null,
        el('a', {class: 'sm', href: '#/sns/shorts'}, '전체 일정 ›'))));
}
const ytc = () => up && up.yt && up.yt.kind ? up.yt : null;
function pubs() {  // 최근 24시간 올린 영상 (주인 12/11) — uploadplan.published
  const ps = Array.isArray(up.published_24h) ? up.published_24h : [];
  const t = el('button', {class: 'sl', type: 'button', 'aria-expanded': pubO ? 'true' : 'false', onclick: () => { pubO = !pubO; W.dispatchEvent(new Event('sb-routine')); }},
    el('b', {}, `${pubO ? '▾' : '▸'} 오늘 올린 영상 (24시간)`), el('span', {}, ps.length ? `${ps.length}개` : '없음'));  // 기본 접힘 (주인 12/30 — 이것만 길게 보이던 것)
  return [t, !pubO || !ps.length ? null : ps.map(p => el('div', {class: 'it mi', 'data-id': 'pub:' + p.id}, el('span', {class: 'cb', style: 'opacity:.35'}, '▶'),
    el('div', {class: 'grow'}, el('span', {class: 't'}, p.title || '(제목 없음)'), el('span', {class: 's'}, [p.hm, p.ch, p.plat, p.form].filter(Boolean).join(' · ')),
      /^https:\/\//.test(p.url || '') ? el('div', {class: 'bt'}, el('a', {class: 'sm', href: p.url, target: '_blank', rel: 'noopener noreferrer'}, '보기 ↗')) : null)))
];
}
let pubO = false;
function ytcard(y) {
  const ok = y.kind === 'ok', lg = y.kind === 'login', hm = y.hm ? ` · ${y.hm}` : '';
  return el('div', {class: 'it mi', 'data-id': 'yt-alive'}, el('span', {class: 'cb', style: 'opacity:.35'}),
    el('div', {class: 'grow'}, el('span', {class: 't'}, '유튜브 받기 계정'),
      el('span', {class: 's' + (lg ? ' er' : '')}, (ok ? '✅ 정상' : lg ? '❗다시 로그인 필요' : '⚠ 서버 문제 — 총괄이 보고 있어요' + (y.why ? ` (${y.why})` : '')) + hm),
      lg && /^https:\/\//.test(y.login_url || '') ? el('div', {class: 'bt'}, el('a', {class: 'sm', href: y.login_url, target: '_blank', rel: 'noopener noreferrer'}, '다시 로그인')) : null));
}
function nbv(k) {
  const b = data && data.nb && data.nb.by[k];
  return b && b.left ? [b.next ? el('div', {class: 'bt nbv'}, el('a', {class: 'sm ac', href: sf(b.next.url), target: '_blank', rel: 'noopener noreferrer'}, `이웃 글 들르기 시작 (${b.left}) ↗`)) : null,
    el('span', {class: 's'}, "열린 글을 읽고(20초쯤) 책갈피 '이웃 관리' → 공감 + 댓글 초안 · 등록은 직접 · 줄은 저절로 체크")] : null;
}
const TOP = new Set(['issue', 'finance', 'hotdeal']);
const cnt = {};
async function unstop(k) {
  const [s, d] = await send({action: 'seoi.resume', args: {blog: k}, cid: rid(), ctoken: null});
  toast(s === 200 && d.status === 'ok' ? d.text : why(s, d, '풀지 못했어요 — 잠시 뒤 다시'));
  if (s === 200 && d.status === 'ok') load();
}
const seoiRow = (k, sv, v) => el('div', {class: 'it mi', 'data-id': 'seoi:' + k}, el('span', {class: 'cb', style: 'opacity:.35'}),
  el('div', {class: 'grow'}, el('span', {class: 't'}, sv.line), el('span', {class: 's'}, v.how), el('div', {class: 'bt'},
    sv.rest || sv.gfull ? el('button', {class: 'sm', type: 'button', onclick: () => unstop(k)}, '쉼 풀기') : null,
    v.feed ? el('a', {class: 'sm', href: sf(v.feed), target: '_blank', rel: 'noopener noreferrer'}, '이웃새글 열기 ↗') : null, el('a', {class: 'sm', href: '#/connect'}, '책갈피 설치'))));
const apRow = (k, t) => el('div', {class: 'it mi', 'data-id': 'autopub:' + k}, el('span', {class: 'cb', style: 'opacity:.35'}),
  el('div', {class: 'grow'}, el('span', {class: 't'}, t), el('div', {class: 'bt'}, el('a', {class: 'sm', href: '#/connect'}, '책갈피 설치'))));
function part(k, label, extra, hot) {
  hot = hot || [];
  const ur = k === 'shorts' ? urows() : [], ul = ur.filter(x => !x.done), yt = k === 'shorts' && by() ? ytc() : null, yl = yt && yt.kind === 'login' ? 1 : 0;
  const sa = k === 'shorts' && by() ? shAuto() : null, pv = k === 'shorts' && by() && up ? pubs() : null;
  const sl = k === 'shorts' ? sleft() : 0, xs = by() ? mine(k) : [], left = xs.filter(i => !i.done && !nr(i)), w = xs.filter(i => !i.done && nr(i)).length, n = left.length + extra.length + hot.length + ul.length + yl + sl, m = left.reduce((a, i) => a + i.min, 0) + ul.length * 2;
  const hn = hot.length + yl + ul.filter(x => (x.actions || []).some(a => URG_ACT.has(a.kind))).length, rz = k === 'issue' && by() ? rising() : null;
  cnt[k] = {n, m, u: hn, w};
  const sv = data && data.seoi && data.seoi.by && data.seoi.by[k];
  if (sv) cnt[k].v = sv.visit;
  if (!xs.length && !extra.length && !hot.length && !ur.length && !yt && !sa && !rz && !pv) return [];
  const o = W.SBHub || (bo[k] == null ? k === 'issue' : bo[k]), bar = el('i'), all = xs.length + extra.length + hot.length + ur.length + yl + sl || 1, body = [];
  bar.style.width = Math.round(100 * Math.max(0, all - n - w) / all) + '%';
  if (o) {
    const used = new Set(), sec = (t, f, pre) => { const g = xs.filter(i => !used.has(i) && f(i)); g.forEach(i => used.add(i)); const d = g.filter(i => !i.done), q = d.filter(nr).length;
      if (g.length) body.push(sh(t, q ? `준비 ${d.length - q} · 만드는 중 ${q}` : d.length || '끝'), pre ? pre() : null, g.map(item)); };
    if (rz) body.push(rz);
    if (hot.length) body.push(sh('급한 것', hot.length), hot);
    if (yt) body.push(ytcard(yt));
    if (ur.length) body.push(sh('지금 내가 할 일', ul.length || '끝'), ur.map(vid));
    if (sa) body.push(sh('자동 발행 현황', ''), sa);
    if (pv) body.push(pv);
    if (data && data.autopub && data.autopub[k]) body.push(apRow(k, data.autopub[k]));
    const pn = xs.filter(i => i.pubnow && !i.done && !nr(i)).sort(frCmp);
    if (pn.length) { pn.forEach(i => used.add(i)); body.push(sh('⚡ 지금 발행할 글 (신선도순)', pn.length), pn.map(item)); }
    sec(...SEC[0]);
    if (extra.length) body.push(sh('확인할 것', extra.length), extra);
    SEC.slice(1).forEach((x, i) => sec(x[0], x[1], i ? null : () => nbv(k)));
    if (sv) body.push(sh('이웃 들르기 (책갈피)', sv.visit), seoiRow(k, sv, data.seoi), W.SBSeoiRes && W.SBSeoiRes.fold(k, sv.res, sf));
  }
  return [el('div', {class: 'box rt bk' + (o ? ' on' : '') + (TOP.has(k) ? ' tpb' : ''), 'data-k': k}, el('button', {class: 'bh', type: 'button', 'aria-expanded': o ? 'true' : 'false',
    onclick: () => { bo[k] = !o; W.dispatchEvent(new Event('sb-routine')); }}, el('span', {class: 'dt', style: `background:${DOT[k]}`}),
    el('span', {class: 'bn2'}, el('b', {}, label, hn ? el('em', {class: 'hu'}, `급함 ${hn}`) : null), el('span', {}, n ? `남은 일 ${n}` + (m ? ` · 약 ${m}분` : '') : w ? `만드는 중 ${w}` : '오늘 끝 ✓')),
    el('span', {class: 'cv'}, o ? '접기' : '열기')), el('div', {class: 'bar'}, bar), body)];
}

// 영상 올린 뒤 할 일 (주인 12/30 '대시보드 안에서 대시보드 디자인으로 · 한 일은 확인되면 저절로 내려가게') — 쇼츠 총괄 목록(link/state.json)을
// /dashboard/api/shorts_todo 가 읽어 거른 것. 할 일 탭 맨 위(종류 목록 #tdh 안 — todohub.js 가 붙임 · 시간대별 보기면 이 칸 맨 위) · 접지 않음
const sok = () => !!(sq && sq.ok);
const sleft = () => sok() ? sq.items.reduce((a, v) => a + v.todo.filter(t => !t.done).length, 0) : 0;
const sids = () => new Set(sok() ? sq.items.map(v => v.id) : []);
const ssig = () => sq ? '|' + (sok() ? JSON.stringify([sq.items.map(v => [v.id, v.todo.map(t => +t.done)]), sq.ask.map(a => a.id)]) : 'x') : '';
async function sload() {
  let j = null;
  try { const r = await fetch('/dashboard/api/shorts_todo', {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}}); j = r.status === 200 ? await r.json() : null; } catch (e) { j = null; }
  const ok = !!(j && j.ok === true && Array.isArray(j.items) && Array.isArray(j.ask) && j.items.every(v => v && Array.isArray(v.todo)));
  sq = ok ? j : {ok: false, hm: (j && typeof j.hm === 'string' && j.hm) || new Date().toTimeString().slice(0, 5)};
}
// 오늘 온 알림 (주인 01/01 — 블로그·쇼츠·딜·퍼프덱스 분야별 · 급한 것·할 일 먼저 · 분야마다 3줄 + '더 보기' · 해결된 것은 흐리게 아래로)
// GET /dashboard/api/notices_today[?day=] (notices.py). 할 일 탭 맨 위 (#tdh 안 — todohub.js 가 붙임 · 시간대별 보기면 이 칸 맨 위) · 접지 않음
let nq = null, nday = '', nbx = null;
const nmo = {}, NIC = {bad: '⛔', todo: '📌', info: 'ℹ️'};
async function nload() {
  let j = null;
  try { const r = await fetch('/dashboard/api/notices_today' + (nday ? '?day=' + nday : ''), {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}}); j = r.status === 200 ? await r.json() : null; } catch (e) { j = null; }
  if (j && j.ok && Array.isArray(j.areas)) nq = j;
}
async function nsw(d) { nday = d; await nload(); ntc(); if (W.SBHub && W.SBHub.draw) W.SBHub.draw(); else draw(); }
function nrow(x) {
  const t = x.todo ? '할 일: ' + x.todo : x.note, a = {class: 'nl ' + x.level + (x.done ? ' dn' : ''), 'data-k': x.key};
  if (x.url) Object.assign(a, {href: x.url}, x.url[0] === '#' ? {} : {target: '_blank', rel: 'noopener noreferrer'});
  return el(x.url ? 'a' : 'div', a, el('b', {}, `${x.title.startsWith(NIC[x.level]) ? '' : NIC[x.level] + ' '}${x.hm} ${x.title}` + (x.n > 1 ? ` ×${x.n}` : '') + (x.done ? ' ✓' : '')), t ? el('span', {}, t) : null);
}
function ntc() {  // 기록을 못 읽었으면 칸 없이 (다른 칸처럼 조용히 — 다음 load 에 다시)
  if (!nq) return null;
  if (!nbx) nbx = el('section', {id: 'ntc', class: 'rt', 'aria-label': '오늘 온 알림'});
  const as = nq.areas, td = nq.today, nb = (t, f) => el('button', {class: 'lnk', type: 'button', onclick: f}, t), none = as.filter(a => !a.items.length && !a.note);
  nbx.replaceChildren(el('div', {class: 'top', style: 'margin:4px 0 6px'}, el('h2', {}, td ? '오늘 온 알림' : `${+nq.day.slice(5, 7)}/${+nq.day.slice(8)} 온 알림`),
    nq.yday ? nb(td ? '어제 보기' : '그 전날', () => nsw(nq.yday)) : null, td ? null : nb('오늘 보기', () => nsw(''))),
    el('div', {class: 'box'}, as.filter(a => a.items.length).map(a => [el('p', {class: 'na'}, a.label + (a.bad ? ` · 급함 ${a.bad}` : '') + (a.todo ? ` · 할 일 ${a.todo}` : '')),
      a.items.slice(0, nmo[a.k] ? 99 : a.show).map(nrow),
      a.items.length > a.show ? nb(nmo[a.k] ? '접기' : `더 보기 ${a.items.length - a.show}개`, () => { nmo[a.k] = !nmo[a.k]; ntc(); }) : null]),
    as.filter(a => a.note).map(a => el('p', {class: 'nz'}, a.note)),
    none.length ? el('p', {class: 'nz'}, none.map(a => a.label).join(' · ') + ' — 온 알림 없음') : null));
  return nbx;
}
const ext = (u, t, c) => el('a', {class: 'sm' + (c || ''), href: u, target: '_blank', rel: 'noopener noreferrer'}, t);
function svid(v) {
  return el('div', {class: 'it sv', 'data-id': 'sv:' + v.id}, v.thumb ? el('img', {class: 'ath', src: v.thumb, alt: '', loading: 'lazy'}) : el('span', {class: 'ath'}),
    el('div', {class: 'grow'}, el('span', {class: 't'}, v.title || '(제목 없음)'),
      el('span', {class: 's'}, [v.channel, v.login && '🔑 ' + v.login].filter(Boolean).join(' · ')),
      el('div', {class: 'bt'}, v.todo.map(t => t.done ? el('span', {class: 'sc ok'}, '✓ ' + t.label) : t.url ? ext(t.url, t.label + ' ↗', ' ac') : el('span', {class: 'sc h'}, t.label)))));
}
const sask = a => el('div', {class: 'it mi', 'data-id': 'ask:' + a.id}, el('span', {class: 'cb', style: 'opacity:.35'}, '?'),
  el('div', {class: 'grow'}, el('span', {class: 't'}, a.title || a.note), a.title && a.note ? el('span', {class: 's'}, a.note) : null, a.url ? el('div', {class: 'bt'}, ext(a.url, '열기 ↗')) : null));
// 좋아요 누를 댓글 (쇼츠 총괄 6 12/30 — API 로 못 누름, 주인이 유튜브에서 직접) · 기본 접힘 · '눌렀어요' → 그 줄 빠짐 (kv) · 할 일 수에 안 셈
let lkO = false;
const lkd = new Set();
const slk = () => sok() && Array.isArray(sq.likes) ? sq.likes.filter(x => x && x.id && x.url && !lkd.has(x.id)) : [];
async function lkdone(x) {
  lkd.add(x.id); sht();
  const [st, d] = await send({id: x.id}, '/dashboard/api/shorts_todo/like_done');
  if (!(st === 200 && d.status === 'ok')) { lkd.delete(x.id); sht(); toast(why(st, d, '저장하지 못했어요 — 잠시 뒤 다시')); }
}
function slikes() {
  const ls = slk();
  return ls.length ? [el('div', {class: 'box', id: 'shl', style: 'margin:-12px 0 20px'}, el('button', {class: 'sl', type: 'button', 'aria-expanded': lkO ? 'true' : 'false', onclick: () => { lkO = !lkO; sht(); }},
    el('b', {}, `${lkO ? '▾' : '▸'} 좋아요 누를 댓글 ${ls.length}개`), el('span', {}, lkO ? '접기' : '유튜브에서 직접')),
  lkO ? ls.map(x => el('div', {class: 'it mi', 'data-id': 'lk:' + x.id}, el('span', {class: 'cb', style: 'opacity:.35'}, '👍'),
    el('div', {class: 'grow'}, el('span', {class: 't'}, x.title || '(제목 없음)'), x.channel ? el('span', {class: 's'}, x.channel) : null,
      el('div', {class: 'bt'}, ext(x.url, '열기 ↗', ' ac'), el('button', {class: 'sm', type: 'button', role: 'checkbox', 'aria-checked': 'false', onclick: () => lkdone(x)}, '☐ 눌렀어요'))))) : null)] : [];  // sbx.replaceChildren 에 펼쳐 넣음 (null 은 글자로 들어감)
}
function sht() {
  if (!sq) return null;
  if (!sbx) sbx = el('section', {id: 'sht', class: 'rt', 'aria-label': '영상 올린 뒤 할 일'});
  const n = sleft(), vs = sok() ? sq.items : [], as = sok() ? sq.ask : [];
  sbx.replaceChildren(el('div', {class: 'top', style: 'margin:4px 0 6px'}, el('h2', {}, '영상 올린 뒤 할 일' + (n ? ` ${n}개` : '')),
    sq.at ? el('span', {class: 'sub', style: 'flex:none'}, sq.at) : null, el('button', {class: 'lnk', type: 'button', onclick: load}, '다시 보기')),
    el('div', {class: 'box'}, !sok() ? el('p', {class: 'note', style: 'margin:10px 0'}, `목록을 못 읽었어요 (${sq.hm})`)
      : vs.length || as.length ? [vs.map(svid), as.length ? [sh('보고 답할 것', as.length), as.map(sask)] : null] : el('p', {class: 'note', style: 'margin:10px 0'}, '할 일 없음 ✓')), ...slikes());
  return sbx;
}
function pat(id, f) {  // app.js 가 쓴 글(b)에 더한 글(x) — app.js 가 다시 쓰면 그 글에 다시 더함
  const t = D.getElementById(id);
  if (!t) return null;
  const c = t.textContent, b = c === t.getAttribute('data-sp') ? t.getAttribute('data-sb') : c, x = f(b || '');
  if (x == null) return null;
  if (t.getAttribute('data-sb') !== b) t.setAttribute('data-sb', b);
  if (t.getAttribute('data-sp') !== x) t.setAttribute('data-sp', x);
  if (c !== x) t.textContent = x;
  return t;
}
function hdr() {  // 맨 위 '할 일 N개'·아래 할 일 탭 숫자 (app.js head) 에 남은 일 수를 더함 — app.js 는 그대로
  const n = sleft(), g = pat('bdg', b => /^\d+$/.test(b) ? String(+b + n) : null);
  pat('ttl', b => (m => m ? (k => k ? `할 일 ${k}개` : '할 일')((+m[1] || 0) + n) : null)(/^할 일(?: (\d+)개)?$/.exec(b)));
  if (g && g.hidden === !+g.textContent) return;
  if (g) g.hidden = !+g.textContent;
}

function draw() {
  if (!box) return;
  const ok = !!(data && data.slots && data.total), ab = ably(), top = by() ? null : rising(), st = data && data.stats && el('p', {class: 'note'}, '📊 ' + data.stats),
    sd = data && data.stale_dropped && el('p', {class: 'note'}, '🧹 ' + data.stale_dropped),
    cv = data && data.cv && el('p', {class: 'note'}, '🎨 ', el('a', {class: 'lnk', href: data.cv.url}, data.cv.label));
  const sx = !(W.SBHub && W.SBHub.page && W.SBHub.page()) && (sleft() || (sok() && sq.ask.length) || slk().length) ? sht() : null;  // 시간대별 보기: 이 칸 맨 위 (할 일 있을 때만)
  const nx = !(W.SBHub && W.SBHub.page && W.SBHub.page()) ? ntc() : null;  // 오늘 온 알림 (01/01 — 시간대별 보기면 이 칸 맨 위)
  box.hidden = !ok && !ab.length && !top && !st && !sd && !cv && !sx && !nx;
  if (box.hidden) { box.replaceChildren(); return; }
  const bar = el('i');
  if (ok) bar.style.width = Math.round(100 * data.done / data.total) + '%';
  box.replaceChildren(...[top, st, cv, ok ? [...(by() ? [] : pasteBox()), sd,
    el('div', {class: 'top', style: 'margin:4px 0 6px'}, el('h2', {}, by() ? `오늘 손일 ${data.done}/${data.total} 끝냄` : `오늘 할 일 · ${data.done}/${data.total}`),
      el('button', {class: 'lnk', type: 'button', onclick: () => setBy(by() ? 'slot' : 'blog')}, by() ? '시간대별로' : '블로그별로'),
      el('button', {class: 'lnk', type: 'button', onclick: load}, '다시 보기')),
    el('div', {class: 'bar'}, bar),
    data.today ? null : el('p', {class: 'note'}, `${data.day} 목록이에요 — 오늘 목록이 아직 안 왔어요`),
    by() ? null : el('div', {class: 'box'}, data.slots.map(slot)),
    data.overflow ? el('p', {class: 'note', style: 'margin:-6px 0 12px'}, `오늘은 여기까지 — 나머지 ${data.overflow}개는 다음에`) : null] : [sd], ab].flat().filter(Boolean));
  if (sx) box.prepend(sx);
  if (nx) box.prepend(nx);
}

function mount() {
  const m = D.getElementById('main');
  if (!m) return;
  if (!on()) { clearTimeout(timer); return; }
  if (!box) {
    if (!D.getElementById('rt-css')) D.head.append(el('style', {id: 'rt-css', text: CSS}));
    box = el('section', {id: 'rtp', class: 'rt', 'aria-label': '오늘 할 일'});
    box.hidden = true;
    draw();
  }
  const h = m.firstChild && m.firstChild.id === 'tdh' ? m.firstChild : null, f = h ? h.nextSibling : m.firstChild,
    u = f && f !== box && f.className === 'bn bad' ? f : h;
  const tp = [...m.children].filter(c => / tpb/.test(c.className)), a = tp.length ? tp[tp.length - 1] : u;
  if (a ? a.nextSibling !== box : f !== box) a ? a.after(box) : m.prepend(box);
  if (!data || Date.now() - at > 30000) load();
}

function start() {
  const m = D.getElementById('main');
  if (!m) return;
  new MutationObserver(mount).observe(m, {childList: true});
  W.addEventListener('hashchange', mount);
  D.addEventListener('visibilitychange', () => { if (D.visibilityState === 'visible' && on()) load(); });
  ['ttl', 'bdg'].forEach(i => { const t = D.getElementById(i); if (t) new MutationObserver(hdr).observe(t, {childList: true, characterData: true, subtree: true}); });
  const rf = D.getElementById('rf');
  if (rf) rf.addEventListener('click', () => { if (on() && !busy) setTimeout(load, 300); });
  mount();
}
const nowList = () => data && data.slots ? data.slots.flatMap(s => s.items).filter(i => i.pubnow && !i.done && !nr(i)).sort(frCmp).slice(0, 6).map(i => ({blog: i.blog, title: i.title, fresh: i.fresh})) : [];
const meta = () => data ? {day: data.day, today: !!data.today, age_min: data.age_min, gate: data.gate || null, kkumi_new: !!data.kkumi_new, kkumi_v: data.kkumi_v || 0, relay: data.relay || 0, stale_dropped: data.stale_dropped || '', now: nowList(), at} : null;
W.SBRoutine = {load, mount, ids, by, part, cnt, meta};
Object.assign(W.SBRoutine, {sht, sleft});  // 영상 올린 뒤 할 일 (12/30 — todohub.js 가 맨 위에 붙임)
W.SBRoutine.ntc = ntc;  // 오늘 온 알림 (01/01 — todohub.js 가 그 위에 붙임)
if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', start); else start();
})();
