/* 탭 없이 넣기 시험 책갈피 v2 (주인 12/22 — '글마다 제목 칸·본문을 누르지 않고 책갈피 한 번으로'). 하루치 한 번에(autopub.js)와 따로 도는 시험판 — 기본 길은 그대로.
   빈 새 글쓰기 화면(PC 글쓰기 GoBlogWrite → PostWriteForm)에서 한 번 누르면: 시험 제목 한 줄 · 시험 본문 두 줄을 사람 손 없이 넣어 보고, 어느 길로 들어갔는지 화면 아래 줄에 적고 멈춘다.
   발행·저장 단추는 누르지 않는다 (그런 단추를 찾는 코드도 없음). 바깥 요청 없음 · 원격 코드 없음 · 에디터 글을 스크립트로 지우거나 고치지 않음 (넣기만).
   v1 아이패드 결과 (12/22): '누른 손 있음' · 마우스 신호로 숨은 창 BODY/ce 를 잡았는데 insertText 가 제목이 아닌 다른 곳에 들어감 → 에디터 모형의 고른 줄이 제목이 아니었음.
   전역 SE · SmartEditor · __se_editor_jsonp 가 보임 → 에디터 속 API 실마리일 수 있음.
   v2 에서 바뀐 것:
   ① 모양 적기 (읽기만): 위 창 · 에디터 창 · 같은 출처 iframe 의 SE · SmartEditor · __se_editor_jsonp (와 비슷한 이름) 를 세 겹까지 — 키 이름 · 종류(함수·객체…) · 함수 이름/인자 수만.
      함수는 부르지 않고 값은 읽지 않는다 (속성 설명서만 보고 getter 는 'get' 으로만 적음). 6,000자에서 자름. '진단 복사'에 들어감.
   ② 제목 겨누기: 제목 칸(안내 글 칸 · .se-title-text · 글 줄)의 진짜 가운데 좌표로 pointerdown·mousedown·mouseup·click → 안 되면 그 좌표의 elementFromPoint 에 → 안 되면 Touch 신호(touchstart·touchend) 도.
      한 번마다 제목에 .se-is-selected · 커서 · 숨은 창 포커스를 보고, 셋 다 없으면 넣지 않는다.
   ③ 엉뚱한 곳 지킴: 넣은 뒤 글이 어디 나타났는지(제목 · 본문 몇째 줄 · 다른 칸 · 숨은 창에 남음) 읽어 제목이 아니면 바로 멈추고 그 자리를 적는다. 아무것도 지우지 않음 (시험 글은 주인이 버림).
   아이패드 사파리는 사람 손 없는 포커스를 막는다(WebKit 195884) → 첫 누르기는 기다림 없이 책갈피를 누른 손 안에서 보내고, 그 손이 살아 있었는지도 적는다.
   tapfree.py 가 줄여 책갈피 주소로 만든다 (// 주석은 줄 맨 앞에만 · 정규식 안에 공백·따옴표 없음 · 줄을 ( [ 로 시작하지 않음). */
(async () => {
const V = 2;
const S = m => new Promise(r => setTimeout(r, m));
const qa = (e, q) => [...e.querySelectorAll(q)];
const look = d => {
  if (d.querySelector('.se-content')) return d;
  for (const f of qa(d, 'iframe,frame')) {
    try { const x = f.contentDocument, r = x && look(x); if (r) return r; } catch (e) {}
  }
  return null;
};
// 책갈피를 누른 손이 아직 살아 있나 (사파리 16.4+ · 아이패드는 손 없는 포커스를 막음 — 첫 누르기는 기다림 없이 이 손 안에서 보냄)
const UA0 = navigator.userActivation ? (navigator.userActivation.isActive ? '손 있음' : '손 없음') : '모름';
const D = look(document);
const B = document.body && document.body.tagName !== 'FRAMESET' ? document : D || document;
const bar = B.createElement('div'), msg = B.createElement('p'), cp = B.createElement('button');
bar.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:2147483647;padding:10px 14px;background:#111;color:#fff;font:600 15px/1.5 system-ui;box-shadow:0 -2px 12px rgba(0,0,0,.3)';
msg.style.margin = '0';
cp.type = 'button';
cp.textContent = '진단 복사';
cp.style.cssText = 'display:none;margin-top:8px;width:100%;min-height:44px;border:0;border-radius:10px;background:#1b64da;color:#fff;font:600 16px system-ui';
bar.append(msg, cp);
(B.body || B.documentElement).appendChild(bar);
const say = t => { msg.textContent = '탭 없이 넣기 시험 · ' + t; };
if (!D) { say('블로그 글쓰기 화면에서 눌러 주세요'); setTimeout(() => bar.remove(), 9000); return; }
const W = D.defaultView;
if (W.__tft) { say('도는 중이에요'); return; }
W.__tft = 1;
const TITLE = '탭 없이 넣기 시험 (지울 글)', L1 = '탭 없이 넣기 시험 본문 첫 줄이에요.', L2 = '두 번째 줄 — 발행하지 않아요.';
const nz = t => (t || '').replace(/[\s\u200b-\u200d\ufeff]/g, '');
const real = e => { if (!e) return ''; const k = e.cloneNode(true); qa(k, '[class*=placeholder]').forEach(x => x.remove()); return nz(k.textContent); };
const TT = '.se-documentTitle,.se-section-documentTitle,.se-title-text';
const tP = () => D.querySelector('.se-documentTitle .se-text-paragraph,.se-section-documentTitle .se-text-paragraph,.se-title-text .se-text-paragraph');
const bPs = () => qa(D, '.se-text-paragraph').filter(p => !p.closest(TT));
const tT = () => real(tP()), bT = () => bPs().map(real).join('');
const wait = async (f, ms) => { const t = Date.now(); while (Date.now() - t < ms) { if (f()) return true; await S(200); } return !!f(); };
const log = [];
const note = t => { log.push(t); say(t); };
const desc = e => e ? e.tagName + (e.isContentEditable ? '/ce' : '') + (typeof e.className === 'string' && e.className ? '.' + e.className.split(' ')[0].slice(0, 28) : '') : '-';
// 받는 곳: 에디터 문서의 포커스가 iframe 이면 그 안으로 (다섯 겹까지) → [문서, 포커스 칸]
const recv = () => {
  let d = D;
  for (let i = 0; i < 5; i++) {
    const a = d.activeElement;
    if (!a || a.tagName !== 'IFRAME') return [d, a];
    let n = null;
    try { n = a.contentDocument; } catch (e) {}
    if (!n) return [d, a];
    d = n;
  }
  return [d, d.activeElement];
};
// 칸(component) · 겨눌 곳 (안내 글 칸 → .se-title-text → 글 줄 → 칸 · 크기 있는 것 먼저) · 고름 신호 (.se-is-selected · 커서 · 숨은 창)
const comp = p => p && (p.closest('.se-component') || p.closest(TT) || p);
const box = e => { const r = e && e.getBoundingClientRect(); return r && r.width > 0 && r.height > 0 ? r : null; };
const aimEl = p => { const c = comp(p); return qa(c, '[class*=placeholder]').concat(qa(c, '.se-title-text'), [p, c]).find(box) || p; };
const sig = p => {
  const c = comp(p), [d, e] = recv(), s = D.getSelection && D.getSelection(), a = s && s.anchorNode;
  return {sel: !!c && /se-is-selected/.test(c.className), caret: !!a && !!c && c.contains(a), frame: d !== D, d, e};
};
const BAD = 'button,a,input,select,textarea,[role=button]';
const okPt = (n, c) => !!n && !bar.contains(n) && (c.contains(n) || (!!n.closest('[class*=se-]') && !n.closest(BAD)));
const mouse = (n, x, y, touch) => {
  const w = n.ownerDocument.defaultView, o = {bubbles: true, cancelable: true, view: w, clientX: x, clientY: y, screenX: x, screenY: y, button: 0, pointerId: 1, isPrimary: true};
  for (const [ty, bt] of [['pointerdown', 1], ['mousedown', 1], ['pointerup', 0], ['mouseup', 0], ['click', 0]]) {
    const C = ty.startsWith('pointer') ? w.PointerEvent : w.MouseEvent;
    if (C) n.dispatchEvent(new C(ty, {...o, buttons: bt, pointerType: touch ? 'touch' : 'mouse'}));
  }
};
// 터치 신호: Touch 생성자 → 안 되면 옛 iOS 꼴(createTouch · initTouchEvent) → 만든 꼴 이름 | ''
const touchSeq = (n, x, y) => {
  const d = n.ownerDocument, w = d.defaultView, px = x + w.scrollX, py = y + w.scrollY;
  try {
    const t = new w.Touch({identifier: 1, target: n, clientX: x, clientY: y, pageX: px, pageY: py, screenX: x, screenY: y});
    n.dispatchEvent(new w.TouchEvent('touchstart', {bubbles: true, cancelable: true, view: w, touches: [t], targetTouches: [t], changedTouches: [t]}));
    n.dispatchEvent(new w.TouchEvent('touchend', {bubbles: true, cancelable: true, view: w, touches: [], targetTouches: [], changedTouches: [t]}));
    return 'Touch';
  } catch (e) {}
  try {
    const t = d.createTouch(w, n, 1, px, py, x, y), L = d.createTouchList(t), E = d.createTouchList();
    for (const [ty, a] of [['touchstart', L], ['touchend', E]]) { const v = d.createEvent('TouchEvent'); v.initTouchEvent(ty, true, true, w, 0, x, y, x, y, false, false, false, false, a, a, L, 1, 0); n.dispatchEvent(v); }
    return 'iOS옛꼴';
  } catch (e) {}
  return '';
};
const HOW = {el: '칸', pt: '좌표', touch: '터치'};
// 겨누기 한 번: el = 칸에 · pt = 그 좌표의 elementFromPoint 에 · touch = 터치 신호 + 마우스 신호 → 적을 글 | null (이 길은 보낼 곳이 없음)
const aim = async (p, how) => {
  const c = comp(p);
  c.scrollIntoView({block: 'center'});
  const n = aimEl(p), r = n.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, pt = n.ownerDocument.elementFromPoint(x, y);
  const at = ' @' + Math.round(x) + ',' + Math.round(y);
  let to = n, ex = '';
  if (how !== 'el' && pt && pt !== n && okPt(pt, c)) to = pt;
  if (how === 'pt') {
    if (!pt || pt === n) { log.push('좌표 자리 = 겨눈 칸 (' + desc(n) + ') — 칸 누르기와 같아 건너뜀'); return null; }
    if (to !== pt) { log.push('좌표 자리 ' + desc(pt) + ' — 단추·바깥이라 안 누름'); return null; }
  }
  if (how === 'touch') ex = ' 터치 ' + (touchSeq(to, x, y) || '못 만듦') + ' +';
  mouse(to, x, y, how === 'touch');
  await S(500);
  return desc(to) + at + ex;
};
// 글이 어디 나타났나 (probe = 넣은 글 한 조각 · 띄어 쓰기 없음) → '제목' · '본문 N째 줄' · '다른 칸 …' · '숨은 창에 남음' · ''
const inBar = e => bar.contains(e);
const cnt = pr => { const t = nz(D.body.textContent), b = D.body.contains(bar) ? nz(bar.textContent) : ''; return t.split(pr).length - b.split(pr).length; };
const frames = () => { const a = []; for (const f of qa(D, 'iframe')) { try { if (f.contentDocument && f.contentDocument.body) a.push(f); } catch (e) {} } return a; };
const where = pr => {
  const a = [];
  if (tT().includes(pr)) a.push('제목');
  bPs().forEach((p, i) => { if (real(p).includes(pr)) a.push('본문 ' + (i + 1) + '째 줄'); });
  if (!a.length) {
    const h = qa(D.body, '*').filter(e => !inBar(e) && nz(e.textContent).includes(pr)).sort((u, v) => u.textContent.length - v.textContent.length)[0];
    if (h) a.push('다른 칸 ' + desc(h) + (h.closest('.se-component') ? ' 안 ' + desc(h.closest('.se-component')) : ''));
  }
  for (const f of frames()) if (nz(f.contentDocument.body.textContent).includes(pr)) a.push('숨은 창에 남음(' + desc(f) + ')');
  return a.join(' + ');
};
// 넣는 길 (받는 곳 문서 d · 포커스 칸 e): ① insertText ② beforeinput ③ 붙여넣기 신호 · ④ 꾸미기와 같은 편집 칸 붙여넣기 (받는 곳과 상관없이 · 터치 차례에만)
const host = () => { const c = D.querySelector('.se-content'); return c && (c.closest('[contenteditable=true]') || c.querySelector('[contenteditable=true]')); };
const pasteTo = (t, s, h) => { const w = t.ownerDocument.defaultView, dt = new w.DataTransfer(); dt.setData('text/plain', s); if (h) dt.setData('text/html', h); t.dispatchEvent(new w.ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: dt})); };
const ways = (s, h) => [
  ['insertText', (d, e) => { if (!d.execCommand('insertText', false, s)) throw 0; }],
  ['beforeinput', (d, e) => { const w = d.defaultView; (e || d.body).dispatchEvent(new w.InputEvent('beforeinput', {inputType: 'insertText', data: s, bubbles: true, cancelable: true, composed: true})); }],
  ['paste', (d, e) => pasteTo(e || d.body, s, h)],
  ['hostPaste', () => { const t = host(); if (!t) throw 0; pasteTo(t, s, h); }]
];
// 칸 하나 채우기 → 들어간 길 이름 | '' (어느 길로도 안 들어감) · 고르지 못한 차례는 넣지 않음 · 제목/본문 아닌 곳에 들어가면 throw (더 넣지 않음)
let picked = 0;
const fill = async (name, p, ok, s, h, pr) => {
  for (const how of ['el', 'pt', 'touch']) {
    const q = p();
    if (!q) throw name + ' 칸을 못 찾음';
// 숨은 창 포커스는 이 겨누기로 새로 생겼을 때만 신호로 셈 (앞 칸에서 이미 잡힌 창은 고른 줄이 그 앞 칸일 수 있음)
    const t0 = tT(), b0 = bT(), n0 = cnt(pr), f0 = recv()[0] !== D, a = await aim(q, how);
    if (a === null) continue;
    const g = sig(q);
    log.push(name + ' ' + HOW[how] + ': ' + a + ' → ' + (g.sel ? '고름 표시 있음' : '고름 표시 없음') + (g.caret ? ' · 커서 있음' : '') + ' · 받는 곳 ' + (g.frame ? '숨은 창' + (f0 ? '(전부터)' : '') : '같은 문서') + ' ' + desc(g.e));
    if (!g.sel && !g.caret && !(g.frame && !f0)) { log.push('→ 고르지 못해 넣지 않음'); continue; }
    picked = 1;
    if (!g.sel && !g.caret) log.push('→ 숨은 창만 잡힘 (고름 표시 없음) — 한 번 넣어 보고 자리를 봄');
    for (const [wn, f] of ways(s, h)) {
      if (wn === 'hostPaste' && how !== 'touch') continue;
      try { f(g.d, g.e); } catch (x) { log.push(wn + ' 못 보냄'); continue; }
      const ch = await wait(() => tT() !== t0 || bT() !== b0 || cnt(pr) !== n0, 2500);
// 에디터 모형에 없는 글(화면에만 든 글)은 곧 다시 그려져 사라짐 (11/23 v2·v3) — 1.5초 뒤 다시 읽어 그대로일 때만 됨
      await S(1500);
      if (!ch) { log.push(wn + ' 안 들어감'); continue; }
      if (ok()) { log.push(wn + ' 들어감 · 글자 칸 ' + (qa(q.isConnected ? q : p() || q, '.__se-node').length ? '__se-node' : '그냥 글')); return wn + '·' + HOW[how]; }
      const at = where(pr);
      if (!at && tT() === t0 && bT() === b0) { log.push(wn + ' 들어갔다 사라짐'); continue; }
      throw name + ': ' + wn + ' 로 보냈는데 ' + (at || '알 수 없는 곳') + '에 들어갔어요 — 멈춤 (지운 것 없음)';
    }
  }
  return '';
};
// 모양 적기 (읽기만): 이름 · 종류 · 함수 이름/인자 수 — 함수는 부르지 않고 getter 는 'get' 으로만 · 세 겹 · 6,000자
const own = (o, k) => { try { return Object.getOwnPropertyDescriptor(o, k); } catch (e) { return null; } };
const tag = v => { try { return Object.prototype.toString.call(v).slice(8, -1); } catch (e) { return '?'; } };
const fnS = f => { const n = own(f, 'name'), l = own(f, 'length'); return 'fn ' + (n && typeof n.value === 'string' ? n.value.slice(0, 30) : '') + '/' + (l && typeof l.value === 'number' ? l.value : '?'); };
const kind = d => {
  if (!d) return '?';
  if (d.get || d.set) return 'get';
  const v = d.value;
  if (v === null) return 'null';
  if (typeof v === 'function') return fnS(v);
  if (typeof v !== 'object') return typeof v;
  const t = tag(v);
  return t === 'Array' ? 'arr' : t === 'Object' ? 'obj' : 'obj ' + t;
};
const plainProto = r => { let u = null; try { u = Object.getPrototypeOf(r); } catch (e) {} return u === null || typeof r === 'function' || Array.isArray(r); };
const emptyProto = f => { const d = own(f, 'prototype'); let n = []; try { n = d && d.value ? Object.getOwnPropertyNames(d.value) : []; } catch (e) {} return n.length <= 1 && (!n.length || n[0] === 'constructor'); };
const shape = (o, dep, seen, ind) => {
  const out = [];
  let ks = [];
  try { ks = Object.getOwnPropertyNames(o); } catch (e) { return [ind + '(키 못 읽음)']; }
// 함수의 length·name 과 빈 prototype(constructor 하나뿐) · 배열 length 는 뺌 (배열은 길이 한 줄 + 앞 세 칸)
  if (typeof o === 'function') ks = ks.filter(k => !/^(length|name|arguments|caller)$/.test(k) && !(k === 'prototype' && emptyProto(o)));
  if (Array.isArray(o)) { out.push(ind + '길이 ' + ks.filter(k => /^\d+$/.test(k)).length); ks = ks.filter(k => k !== 'length' && (!/^\d+$/.test(k) || +k < 3)); }
  ks = ks.filter(k => k !== 'constructor');
  for (const k of ks.slice(0, 40)) {
    const d = own(o, k), v = d && !d.get && !d.set ? d.value : undefined, t = kind(d);
    out.push(ind + k + ': ' + t);
    if (dep < 3 && v && (typeof v === 'object' || typeof v === 'function') && !/Window|Document|Element|Node|Event|Storage|Location/.test(tag(v))) {
      if (seen.has(v)) out.push(ind + ' (앞에 나옴)');
      else { seen.add(v); out.push(...shape(v, dep + 1, seen, ind + ' ')); }
    }
  }
  if (ks.length > 40) out.push(ind + '… 키 ' + ks.length + '개 중 40개');
  let r = null;
  try { r = Object.getPrototypeOf(o); } catch (e) {}
  if (r && !plainProto(r) && !seen.has(r)) {
    seen.add(r);
    let pk = [];
    try { pk = Object.getOwnPropertyNames(r).filter(k => k !== 'constructor'); } catch (e) {}
    if (pk.length) out.push(ind + '[proto] ' + pk.slice(0, 40).map(k => k + ':' + kind(own(r, k))).join(', '));
  }
  return out;
};
const NAMES = ['SE', 'SmartEditor', '__se_editor_jsonp'];
const dump = () => {
  const wins = [[window, '위 창'], [W, '에디터 창']];
  for (const d of [document, D]) for (const f of qa(d, 'iframe,frame')) {
    try { const w = f.contentWindow; if (w && w.document) wins.push([w, 'iframe ' + (f.id || f.name || (typeof f.className === 'string' && f.className.split(' ')[0]) || '-').slice(0, 24)]); } catch (e) {}
  }
  const seen = new Set(), out = ['— 모양 (이름·종류만, 부르지 않음) —'];
  wins.forEach(([w, lb], i) => {
    if (wins.findIndex(x => x[0] === w) !== i) return;
    let ks = [];
    try { ks = Object.keys(w).filter(k => /^(SE|__se|[Ss]mart[Ee]ditor|se[A-Z_])/.test(k) && !NAMES.includes(k)).slice(0, 6); } catch (e) {}
    for (const k of NAMES.concat(ks)) {
      const d = own(w, k);
      if (!d) continue;
      out.push(lb + ' ' + k + ': ' + kind(d));
      const v = d.get || d.set ? undefined : d.value;
      if (v && (typeof v === 'object' || typeof v === 'function')) {
        if (seen.has(v)) out.push(' (앞에 나옴)');
        else { seen.add(v); out.push(...shape(v, 1, seen, ' ')); }
      }
    }
  });
  if (out.length < 2) out.push('없음');
  const t = out.join('\n');
  return t.length > 6000 ? t.slice(0, 6000) + '\n…(6,000자에서 자름)' : t;
};
const WALL = /자동입력|보안문자|보호조치|보호하고|이용이제한|captcha/i;
let res = '';
try {
  if (WALL.test(nz(D.body.innerText))) throw '네이버 안내가 보여요 — 아무것도 하지 않았어요';
  if (qa(D, '.se-popup').some(x => x.offsetParent !== null)) throw '에디터 안내 창(이어 쓰기 등)을 먼저 닫고 다시 눌러 주세요';
  if (!tP()) throw '제목 칸을 못 찾았어요';
  if (tT() || bT()) throw '빈 새 글쓰기 화면에서 눌러 주세요 — 쓰던 글은 건드리지 않아요';
  note('제목 넣는 중 — 손대지 마세요');
  log.push('제목 칸: ' + desc(comp(tP())) + ' · 겨눌 곳 ' + desc(aimEl(tP())));
  const a = await fill('제목', tP, () => tT() === nz(TITLE) && !bT(), TITLE, '', '(지울');
  if (!a) throw picked ? '제목이 어느 길로도 안 들어갔어요 (이 기기는 손으로 눌러야 해요)' : '제목 칸을 고르지 못했어요 (칸·좌표·터치 모두) — 아무것도 넣지 않았어요';
  note('본문 넣는 중 — 손대지 마세요');
  const b = await fill('본문', () => bPs().find(p => !real(p)) || bPs().pop(), () => bT().includes(nz(L1)) && tT() === nz(TITLE), L1 + '\n' + L2, '<p>' + L1 + '</p><p>' + L2 + '</p>', '줄이에요');
  if (!b) throw '제목은 됐는데(' + a + ') 본문이 어느 길로도 안 들어갔어요';
  res = '✓ 제목(' + a + ') · 본문(' + b + ') 모두 손 없이 들어갔어요';
} catch (e) { res = '✗ ' + (typeof e === 'string' ? e : '오류 ' + e); }
let shp = '';
try { shp = dump(); } catch (e) { shp = '모양 적기 오류 ' + e; }
const ua = navigator.userAgent, dev = /iPad|Macintosh/.test(ua) && 'ontouchend' in document ? 'iPad' : /iPhone/.test(ua) ? 'iPhone' : /Android/.test(ua) ? 'Android' : 'PC';
const gl = Object.keys(W).filter(k => /^(se[A-Z_]|SE|__se|smart|Smart|editor|Editor)/.test(k)).slice(0, 12).join(',');
const fr = W === window ? '같은 창' : '프레임 안(' + ((W.frameElement && (W.frameElement.id || W.frameElement.name)) || '-') + ')';
const diag = [res, 'v' + V + ' · ' + dev + ' · ' + D.location.pathname + ' · 에디터 ' + fr + ' · 편집 칸 ' + (host() ? '있음' : '없음') + ' · 에디터 iframe ' + qa(D, 'iframe').length + ' · 누른 손 ' + UA0 + ' · 전역 ' + (gl || '-'), ...log, shp].join('\n');
W.__tapfreeReport = diag;
say(res + ' — 발행·저장은 누르지 않았어요. 이 글은 지워 주세요 · v' + V);
cp.style.display = 'block';
cp.onclick = async () => { let ok = 0; try { await navigator.clipboard.writeText(diag); ok = 1; } catch (e) {} cp.textContent = ok ? '복사했어요 — 대화창에 붙여 주세요' : diag; };
W.__tft = 0;
})().catch(e => { try { alert('탭 없이 넣기 시험 오류: ' + e); } catch (x) {} });
