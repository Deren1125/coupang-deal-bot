/* 탭 없이 넣기 시험 책갈피 v3 (주인 12/22 — '글마다 제목 칸·본문을 누르지 않고 책갈피 한 번으로'). 하루치 한 번에(autopub.js)와 따로 도는 시험판 — 기본 길은 그대로.
   빈 새 글쓰기 화면(PC 글쓰기 GoBlogWrite → PostWriteForm)에서 한 번 누르면: 시험 제목 한 줄 · 시험 본문 두 줄을 사람 손 없이 넣어 보고, 어느 길로 들어갔는지 화면 아래 줄에 적고 멈춘다.
   발행·저장 단추는 누르지 않는다 (그런 단추를 찾는 코드도 없음). 바깥 요청 없음 · 원격 코드 없음 · 에디터 글을 스크립트로 지우거나 고치지 않음 (넣기만).
   v2 아이패드 결과 (12/22): 스크립트 누름·좌표·터치 모두 제목을 못 고름 (고름 표시 없음) → 화면 신호 길은 아이패드에서 막힘.
   대신 에디터 객체가 SE.launcher._editors.blogpc001 에 보이고 SE.COMMAND.COMMON 에 명령 표가 있음.
   공개 SE ONE 2.21.0 (editor-static.pstatic.net basic.desktop — SE.launcher === SmartEditor, _editors.blogpc001) 을 우리 모의 환경(빈 로컬 화면 · 로그인 없음)에 띄워 본 것:
     에디터 prototype 에 setDocumentTitle(t) · getDocumentTitle() · execCommand(name, payload) · getContentText() · isEmptyDocumentContent() 가 있고
     COMMON = {INSERT_COMPONENTS, PREPEND_COMPONENTS, APPEND_COMPONENTS}. setDocumentTitle 은 문서 모형에 바로 넣고(누름·포커스 없음),
     execCommand('appendComponentsCommand', {data: {components: [글 칸]}}) 은 빈 본문 칸 자리에 글 칸을 넣음 — 화면·모형 모두 들어가고 3초 뒤에도 그대로 (크롬 · 아이패드 흉내).
   v3 에서 바뀐 것:
   ① 에디터 속 적기 (읽기만): 에디터 객체를 네 겹 · 객체마다 60키 · prototype 세 층 메서드 이름/인자 수 · 9,000자 + 명령 표 COMMON·IMAGE·OPTION.REGION_TYPE 는 글·숫자 값까지 (상수 표).
      적는 동안 함수·getter 는 하나도 부르지 않는다 (속성 설명서만).
   ② 에디터 속 길 (이름이 정확히 같을 때만): 제목 = setDocumentTitle|setTitle(시험 제목) · 본문 = execCommand|executeCommand|execute|exec|runCommand(COMMON.APPEND_COMPONENTS 값, 글 칸 하나).
      읽기 확인용으로 getDocumentTitle · getContentText · isEmptyDocumentContent 만 더 부름. 부르기 전: 화면·모형 모두 빈 글 · 같은 에디터(_editors 에서 다시 읽어 같은 객체) · 그 에디터 칸 안에 제목.
      부른 뒤: 제목/본문 화면 · 모형 모두 시험 글 · 한 곳에만 · 1.5초 뒤 다시 보아 그대로일 때만 됨 — 아니면 그 자리를 적고 바로 멈춤.
      save·publish·submit·temp·post·upload·delete·destroy·remove·clear·reset·setDocument(Data)·load 가 든 이름은 목록에만 적고 절대 부르지 않음 (NO).
   ③ 옛 누르기 시험(v1·v2)은 OLD = 0 으로 꺼 둠 (아이패드에서 안 되는 것으로 앎).
   tapfree.py 가 줄여 책갈피 주소로 만든다 (// 주석은 줄 맨 앞에만 · 정규식 안에 공백·따옴표 없음 · 줄을 ( [ 로 시작하지 않음). */
(async () => {
const V = 3;
// 옛 누르기 시험 (v1·v2 칸·좌표·터치) — 아이패드에선 안 되는 것으로 앎 · 시험에서만 1
const OLD = 0;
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
// 모양 적기 (읽기만): 이름 · 종류 · 함수 이름/인자 수 — 함수는 부르지 않고 getter 는 'get' 으로만 (값은 명령 표의 글·숫자만)
const own = (o, k) => { try { return Object.getOwnPropertyDescriptor(o, k); } catch (e) { return null; } };
const val = (o, k) => { const d = o && (typeof o === 'object' || typeof o === 'function') ? own(o, k) : null; return d && !d.get && !d.set ? d.value : undefined; };
// Symbol.toStringTag 가 getter 인 객체는 '?' (Object.prototype.toString 이 그 getter 를 부르지 않게)
const tag = v => {
  let r = v;
  for (let i = 0; i < 8 && r; i++) {
    const d = own(r, Symbol.toStringTag);
    if (d) { if (d.get || d.set) return '?'; break; }
    try { r = Object.getPrototypeOf(r); } catch (e) { return '?'; }
  }
  try { return Object.prototype.toString.call(v).slice(8, -1); } catch (e) { return '?'; }
};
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
const names = o => { try { return Object.getOwnPropertyNames(o); } catch (e) { return []; } };
const DOMT = /Window|Document|Element|Node|Event|Storage|Location/;
// 기본 prototype (Object · Function · Array) 인가
const builtin = r => !!own(r, 'isPrototypeOf') || (!!own(r, 'apply') && !!own(r, 'bind')) || (!!own(r, 'splice') && !!own(r, 'push'));
const protos = o => { const a = []; let r = o; for (let i = 0; i < 3; i++) { try { r = Object.getPrototypeOf(r); } catch (e) { break; } if (!r || builtin(r)) break; a.push(r); } return a; };
const protoLines = (o, ind, mx) => protos(o).map((r, i) => {
  const c = val(r, 'constructor'), pk = names(r).filter(k => k !== 'constructor');
  return ind + '[proto' + (i + 1) + (typeof c === 'function' ? ' ' + fnS(c) : '') + '] ' + pk.slice(0, mx).map(k => k + ':' + kind(own(r, k)).replace(/^fn [^/]*/, 'fn')).join(', ') + (pk.length > mx ? ' … ' + pk.length + '개' : '');
});
const emptyProto = f => { const p = val(f, 'prototype'), n = p ? names(p) : []; return n.length <= 1 && (!n.length || n[0] === 'constructor'); };
const shape = (o, dep, seen, ind, max, mx) => {
  const out = [];
  let ks = names(o);
// 함수의 length·name 과 빈 prototype(constructor 하나뿐) · 배열 length 는 뺌 (배열은 길이 한 줄 + 앞 세 칸)
  if (typeof o === 'function') ks = ks.filter(k => !/^(length|name|arguments|caller)$/.test(k) && !(k === 'prototype' && emptyProto(o)));
  if (Array.isArray(o)) { out.push(ind + '길이 ' + ks.filter(k => /^\d+$/.test(k)).length); ks = ks.filter(k => k !== 'length' && (!/^\d+$/.test(k) || +k < 3)); }
  ks = ks.filter(k => k !== 'constructor');
  for (const k of ks.slice(0, mx)) {
    const d = own(o, k), v = d && !d.get && !d.set ? d.value : undefined;
    out.push(ind + k + ': ' + kind(d));
    if (v && (typeof v === 'object' || typeof v === 'function') && !DOMT.test(tag(v))) {
      if (seen.has(v)) out.push(ind + ' (앞에 나옴)');
      else if (dep < max) { seen.add(v); out.push(...shape(v, dep + 1, seen, ind + ' ', max, mx)); }
    }
  }
  if (ks.length > mx) out.push(ind + '… 키 ' + ks.length + '개 중 ' + mx + '개');
  if (typeof o === 'object' && !Array.isArray(o)) out.push(...protoLines(o, ind, mx));
  return out;
};
const cap = (t, n) => t.length > n ? t.slice(0, n) + '\n…(' + n + '자에서 자름)' : t;
// 명령 표 (SE.COMMAND.COMMON · IMAGE · OPTION.REGION_TYPE): 상수 표라 글·숫자 값까지 적음 · 함수는 부르지 않음
const table = (o, dep, ind, out, acc, pre) => {
  for (const k of names(o).slice(0, 200)) {
    const d = own(o, k);
    if (!d) continue;
    if (d.get || d.set) { out.push(ind + k + ': get'); continue; }
    const v = d.value;
    if (typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean') { out.push(ind + k + ' = ' + JSON.stringify(typeof v === 'string' ? v.slice(0, 80) : v)); acc.push([pre + k, v]); }
    else { out.push(ind + k + ': ' + kind(d)); if (v && typeof v === 'object' && dep < 3) table(v, dep + 1, ind + ' ', out, acc, pre + k + '.'); }
  }
};
// 위 창 → 에디터 창 → 같은 출처 iframe 차례
const wins = () => {
  const a = [[window, '위 창'], [W, '에디터 창']];
  for (const d of [document, D]) for (const f of qa(d, 'iframe,frame')) {
    try { const w = f.contentWindow; if (w && w.document) a.push([w, 'iframe ' + (f.id || f.name || (typeof f.className === 'string' && f.className.split(' ')[0]) || '-').slice(0, 24)]); } catch (e) {}
  }
  return a.filter((x, i) => a.findIndex(y => y[0] === x[0]) === i);
};
// 에디터 찾기: SE.launcher._editors · SmartEditor._editors (blogpc001 · 하나뿐이면 그것)
const findEd = () => {
  for (const [w, lb] of wins()) for (const g of ['SE', 'SmartEditor']) {
    const se = val(w, g);
    for (const [la, path] of [[val(se, 'launcher'), g + '.launcher'], [se, g]]) {
      const eds = val(la, '_editors');
      if (!eds || typeof eds !== 'object') continue;
      const ids = names(eds), id = ids.includes('blogpc001') ? 'blogpc001' : ids.length === 1 ? ids[0] : '';
      const ed = id ? val(eds, id) : null;
      if (ed && typeof ed === 'object') return {w, lb, se, la, eds, id, ed, path: path + '._editors.' + id, cmd: val(la, 'COMMAND') || val(se, 'COMMAND'), opt: val(la, 'OPTION') || val(se, 'OPTION'), cont: val(val(la, '_containers'), id)};
    }
  }
  return null;
};
const NAMES = ['SE', 'SmartEditor', '__se_editor_jsonp'];
const dump = () => {
  const seen = new Set(), out = ['— 모양 (이름·종류만, 부르지 않음) —'];
  for (const [w, lb] of wins()) {
    let ks = [];
    try { ks = Object.keys(w).filter(k => /^(SE|__se|[Ss]mart[Ee]ditor|se[A-Z_])/.test(k) && !NAMES.includes(k)).slice(0, 6); } catch (e) {}
    for (const k of NAMES.concat(ks)) {
      const d = own(w, k);
      if (!d) continue;
      out.push(lb + ' ' + k + ': ' + kind(d));
      const v = d.get || d.set ? undefined : d.value;
      if (v && (typeof v === 'object' || typeof v === 'function')) {
        if (seen.has(v)) out.push(' (앞에 나옴)');
        else { seen.add(v); out.push(...shape(v, 1, seen, ' ', 3, 40)); }
      }
    }
  }
  if (out.length < 2) out.push('없음');
  return cap(out.join('\n'), 6000);
};
// 에디터 속 (읽기만): 네 겹 · 객체마다 60키 · prototype 세 층 메서드 이름/인자 수 · 9,000자
const edDump = E => cap(['— 에디터 속 ' + E.path + ' (이름·종류만, 부르지 않음) —', ...protoLines(E.ed, '', 80), ...shape(E.ed, 1, new Set([E.ed]), ' ', 4, 60)].join('\n'), 9000);
const cmdDump = (E, acc) => {
  const out = ['— 명령 표 (상수 값까지) —'];
  for (const [o, p] of [[val(E.cmd, 'COMMON'), 'COMMAND.COMMON'], [val(E.cmd, 'IMAGE'), 'COMMAND.IMAGE'], [val(E.opt, 'REGION_TYPE'), 'OPTION.REGION_TYPE']]) {
    if (!o || typeof o !== 'object') { out.push(p + ': 없음'); continue; }
    out.push(p + ':');
    table(o, 1, ' ', out, p === 'COMMAND.COMMON' ? acc : [], '');
  }
  return cap(out.join('\n'), 5000);
};
// 부르는 이름: 허용 목록과 정확히 같을 때만 (대소문자 무시) · 금지 낱말이 든 이름은 적기만 하고 절대 부르지 않음
const NO = /save|publish|submit|temp|autosave|post|upload|delete|destroy|remove|clear|reset|setdocument(?!title)|load/i;
const TITLE_OK = /^(setTitle|setDocumentTitle)$/i, EXEC_OK = /^(execCommand|executeCommand|execute|exec|runCommand)$/i, READ_OK = /^(getDocumentTitle|getContentText|isEmptyDocumentContent)$/i;
const methods = ed => {
  const m = [];
  for (const [o, at] of [[ed, '자기'], ...protos(ed).map((r, i) => [r, 'proto' + (i + 1)])]) for (const k of names(o)) {
    if (k === 'constructor' || m.some(x => x.k === k)) continue;
    const f = val(o, k);
    if (typeof f === 'function') m.push({k, f, at, n: (own(f, 'length') || {}).value});
  }
  return m;
};
const pickM = (ms, re) => ms.find(x => re.test(x.k) && !NO.test(x.k));
const uid = () => 'SE-' + (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2));
const para = v => ({id: uid(), nodes: [{id: uid(), value: v, '@ctype': 'textNode'}], '@ctype': 'paragraph'});
// 부르기 한 번 (실패는 throw) · 돌려준 Promise 는 3초까지 기다림
const call = async (E, x, args) => {
  if (val(E.eds, E.id) !== E.ed) throw '에디터가 바뀌었어요 (' + E.id + ') — 부르지 않음';
  if (NO.test(x.k)) throw '금지 이름 ' + x.k + ' — 부르지 않음';
  log.push('부름: ' + x.k + '(' + args.map(a => typeof a === 'string' ? JSON.stringify(a.slice(0, 40)) : '{…}').join(', ') + ')');
  calls.push(x.k);
  const r = x.f.apply(E.ed, args);
  if (r && typeof r === 'object' && tag(r) === 'Promise') await Promise.race([r.catch(e => log.push(x.k + ' 거절 ' + String(e).slice(0, 80))), S(3000)]);
};
const rd = (E, x) => { if (!x) return null; calls.push(x.k); try { return x.f.call(E.ed); } catch (e) { return '오류'; } };
const calls = [];
// 에디터 속 길: 제목 = setDocumentTitle · 본문 = execCommand(COMMON.APPEND_COMPONENTS, 글 한 칸) — 넣은 뒤 화면·모형 모두 보고 1.5초 뒤 다시
const api = async (E, acc) => {
  const ms = methods(E.ed), bad = ms.filter(x => NO.test(x.k)).map(x => x.k);
  log.push('에디터 ' + E.path + ' · 메서드 ' + ms.length + '개 · 부르지 않는 이름 ' + (bad.length ? bad.slice(0, 40).join(',') : '없음'));
  const mt = pickM(ms, TITLE_OK), mx = pickM(ms, EXEC_OK), rt = pickM(ms, /^getDocumentTitle$/i), rc = pickM(ms, /^getContentText$/i), re = pickM(ms, /^isEmptyDocumentContent$/i);
  const ap = acc.find(([k, v]) => k === 'APPEND_COMPONENTS' && typeof v === 'string' && !NO.test(v));
  log.push('제목 길 ' + (mt ? mt.k + '(' + mt.at + '/' + mt.n + ')' : '없음') + ' · 본문 길 ' + (mx && ap ? mx.k + '(' + mx.at + ') + COMMON.APPEND_COMPONENTS="' + ap[1] + '"' : (mx ? mx.k : '실행 함수 없음') + (ap ? '' : ' · APPEND_COMPONENTS 없음')));
  if (!mt) return '';
  if (E.cont && /Element/.test(tag(E.cont)) && !E.cont.contains(tP())) throw '에디터 ' + E.id + ' 의 칸 안에 제목이 없어요 — 부르지 않음';
  const t0 = rd(E, rt), e0 = rd(E, re);
  log.push('넣기 전 모형: 제목 ' + JSON.stringify(t0) + ' · 본문 빔 ' + e0);
  if ((rt && t0) || (re && e0 === false) || tT() || bT()) throw '빈 새 글쓰기 화면에서 눌러 주세요 — 쓰던 글은 건드리지 않아요';
  await call(E, mt, [TITLE]);
  await wait(() => tT() === nz(TITLE), 2500);
  await S(1500);
  const tm = rd(E, rt), tok = tT() === nz(TITLE) && !bT() && cnt('(지울') === 1 && (!rt || tm === TITLE);
  log.push('제목 뒤: 화면 ' + (tT() === nz(TITLE) ? '맞음' : '다름') + ' · 모형 ' + JSON.stringify(tm) + ' · 나온 곳 ' + (where('(지울') || '없음'));
  if (!tok) throw '제목: ' + mt.k + ' 를 불렀는데 ' + (where('(지울') || '아무 데도 안 나타남') + (tT() === nz(TITLE) ? ' (모형 ' + JSON.stringify(tm) + ')' : '') + ' — 멈춤 (지운 것 없음)';
  if (!mx || !ap) return mt.k + '·모형';
  await call(E, mx, [ap[1], {data: {components: [{id: uid(), layout: 'default', value: [para(L1), para(L2)], '@ctype': 'text'}]}}]);
  await wait(() => bT().includes(nz(L1)), 2500);
  await S(1500);
  const bm = rd(E, rc), bok = bT().includes(nz(L1)) && bT().includes(nz(L2)) && tT() === nz(TITLE) && cnt('줄이에요') === 1 && (!rc || (typeof bm === 'string' && bm.includes(L1) && bm.includes(L2)));
  log.push('본문 뒤: 화면 ' + (bT().includes(nz(L1)) ? '맞음' : '다름') + ' · 모형 ' + JSON.stringify(typeof bm === 'string' ? bm.slice(0, 80) : bm) + ' · 나온 곳 ' + (where('줄이에요') || '없음'));
  if (!bok) throw '제목은 됐는데(' + mt.k + ') 본문: ' + mx.k + ' 를 불렀는데 ' + (where('줄이에요') || '아무 데도 안 나타남') + ' — 멈춤 (지운 것 없음)';
  return [mt.k + '·모형', mx.k + ' ' + ap[1] + '·모형'];
};
const WALL = /자동입력|보안문자|보호조치|보호하고|이용이제한|captcha/i;
let res = '', ed = '-', shp = '', eds = '', cds = '';
const acc = [];
try {
  if (WALL.test(nz(D.body.innerText))) throw '네이버 안내가 보여요 — 아무것도 하지 않았어요';
  const E = findEd();
  ed = E ? E.path + ' (' + E.lb + ')' : '못 찾음';
  try { eds = E ? edDump(E) : '— 에디터 속 — 못 찾음'; } catch (e) { eds = '에디터 속 적기 오류 ' + e; }
  try { cds = E ? cmdDump(E, acc) : ''; } catch (e) { cds = '명령 표 적기 오류 ' + e; }
  if (qa(D, '.se-popup').some(x => x.offsetParent !== null)) throw '에디터 안내 창(이어 쓰기 등)을 먼저 닫고 다시 눌러 주세요';
  if (!tP()) throw '제목 칸을 못 찾았어요';
  if (tT() || bT()) throw '빈 새 글쓰기 화면에서 눌러 주세요 — 쓰던 글은 건드리지 않아요';
  note('에디터 속 길로 넣는 중 — 손대지 마세요');
  const r = E ? await api(E, acc) : '';
  if (Array.isArray(r)) res = '✓ 제목(' + r[0] + ') · 본문(' + r[1] + ') 모두 손 없이 들어갔어요';
  else if (r) res = '✗ 제목은 됐는데(' + r + ') 본문 길(실행 함수 + COMMON.APPEND_COMPONENTS)이 없어요';
  else if (OLD) {
// 옛 누르기 시험 (v1·v2 — 아이패드에선 안 됨 · OLD 가 1일 때만)
    note('제목 넣는 중 — 손대지 마세요');
    log.push('제목 칸: ' + desc(comp(tP())) + ' · 겨눌 곳 ' + desc(aimEl(tP())));
    const a = await fill('제목', tP, () => tT() === nz(TITLE) && !bT(), TITLE, '', '(지울');
    if (!a) throw picked ? '제목이 어느 길로도 안 들어갔어요 (이 기기는 손으로 눌러야 해요)' : '제목 칸을 고르지 못했어요 (칸·좌표·터치 모두) — 아무것도 넣지 않았어요';
    note('본문 넣는 중 — 손대지 마세요');
    const b = await fill('본문', () => bPs().find(p => !real(p)) || bPs().pop(), () => bT().includes(nz(L1)) && tT() === nz(TITLE), L1 + '\n' + L2, '<p>' + L1 + '</p><p>' + L2 + '</p>', '줄이에요');
    if (!b) throw '제목은 됐는데(' + a + ') 본문이 어느 길로도 안 들어갔어요';
    res = '✓ 제목(' + a + ') · 본문(' + b + ') 모두 손 없이 들어갔어요';
  } else res = '○ 아무것도 부르거나 넣지 않았어요 — 에디터 속 허용 이름(setDocumentTitle·setTitle)이 없어 모양만 적었어요';
} catch (e) { res = '✗ ' + (typeof e === 'string' ? e : '오류 ' + e); }
try { shp = dump(); } catch (e) { shp = '모양 적기 오류 ' + e; }
const ua = navigator.userAgent, dev = /iPad|Macintosh/.test(ua) && 'ontouchend' in document ? 'iPad' : /iPhone/.test(ua) ? 'iPhone' : /Android/.test(ua) ? 'Android' : 'PC';
const fr = W === window ? '같은 창' : '프레임 안(' + ((W.frameElement && (W.frameElement.id || W.frameElement.name)) || '-') + ')';
const diag = [res, 'v' + V + ' · ' + dev + ' · ' + D.location.pathname + ' · 에디터 ' + fr + ' · ' + ed + ' · 부른 것 ' + (calls.length ? calls.join(',') : '없음') + ' · 옛 누르기 ' + (OLD ? '켬' : '끔') + ' · 누른 손 ' + UA0, ...log, eds, cds, shp].filter(x => x).join('\n');
W.__tapfreeReport = diag;
say(res + ' — 발행·저장은 누르지 않았어요. 이 글은 지워 주세요 · v' + V);
cp.style.display = 'block';
cp.onclick = async () => { let ok = 0; try { await navigator.clipboard.writeText(diag); ok = 1; } catch (e) {} cp.textContent = ok ? '복사했어요 — 대화창에 붙여 주세요' : diag; };
W.__tft = 0;
})().catch(e => { try { alert('탭 없이 넣기 시험 오류: ' + e); } catch (x) {} });
