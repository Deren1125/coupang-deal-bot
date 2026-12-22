/* 탭 없이 넣기 시험 책갈피 v1 (주인 12/22 — '글마다 제목 칸·본문을 누르지 않고 책갈피 한 번으로'). 하루치 한 번에(autopub.js)와 따로 도는 시험판 — 기본 길은 그대로.
   빈 새 글쓰기 화면(PC 글쓰기 GoBlogWrite)에서 한 번 누르면: 시험 제목 한 줄 · 시험 본문 두 줄을 사람 손 없이 넣어 보고, 어느 길로 들어갔는지 화면 아래 한 줄에 적고 멈춘다.
   발행·저장 단추는 누르지 않는다 (그런 단추를 찾는 코드도 없음). 바깥 요청 없음 · 원격 코드 없음 · 에디터 글을 스크립트로 지우거나 고치지 않음 (넣기만).
   근거 (12/22 조사): 공개 크롬 확장 두 개(boksajang/naverblog-extention 20261007 · hewan-ryu Good Navers)가 SE ONE 은 화면 글 줄이 아니라 숨은 입력 창(iframe)으로 글을 받는다고 적음 —
   글 줄 안 글자(span)에 좌표를 실은 mousedown·mouseup·click 을 보내면 에디터가 그 줄을 고르고(.se-is-selected) 포커스가 숨은 창으로 감 → 그 창 문서에 insertText.
   10/29 아이패드 시험 6가지는 모두 화면 편집 칸(host)에 붙여넣기를 보냈고 숨은 창은 보지 않았음 → 아이패드에서 이 길이 되는지는 아직 모름. 그래서 길마다 결과를 적는다.
   아이패드 사파리는 사람 손 없는 포커스를 막는다(WebKit 195884) → 첫 누르기는 기다림 없이 책갈피를 누른 손 안에서 보내고, 그 손이 살아 있었는지도 적는다.
   길 차례: 누르기(마우스 신호 → 안 되면 터치 신호도) → 받는 곳(숨은 창 · 없으면 같은 문서)에 ① insertText ② beforeinput ③ 붙여넣기 신호 → 마지막에 꾸미기와 같은 편집 칸 붙여넣기.
   한 길마다 2.5초 기다려 제목·본문이 바뀌었는지 보고, 엉뚱한 곳에 들어가면 바로 멈춤 (더 넣지 않음). tapfree.py 가 줄여 책갈피 주소로 만든다 (// 주석은 줄 맨 앞에만 · 정규식 안에 공백·따옴표 없음). */
(async () => {
const V = 1;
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
const selT = () => { const c = tP() && tP().closest(TT); return !!c && /se-is-selected/.test(c.className); };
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
// 누르기: 글 줄 안 마지막 글자 칸(안내 글 칸 빼고 · 없으면 줄)에 좌표를 실은 신호 (touch=1 이면 터치 신호를 먼저)
const hit = async (p, touch) => {
  p.scrollIntoView({block: 'center'});
  const n = qa(p, 'span').filter(s => s.textContent && !/placeholder/.test(s.className)).pop() || p, w = n.ownerDocument.defaultView, r = n.getClientRects()[0] || p.getBoundingClientRect();
  const x = r.left + Math.max(1, r.width - 2), y = r.top + Math.max(1, r.height / 2), o = {bubbles: true, cancelable: true, view: w, clientX: x, clientY: y, screenX: x, screenY: y, button: 0, pointerId: 1, isPrimary: true};
  if (touch && w.TouchEvent && w.Touch) {
    try {
      const t = new w.Touch({identifier: 1, target: n, clientX: x, clientY: y, pageX: x + w.scrollX, pageY: y + w.scrollY});
      n.dispatchEvent(new w.TouchEvent('touchstart', {bubbles: true, cancelable: true, view: w, touches: [t], targetTouches: [t], changedTouches: [t]}));
      n.dispatchEvent(new w.TouchEvent('touchend', {bubbles: true, cancelable: true, view: w, touches: [], targetTouches: [], changedTouches: [t]}));
    } catch (e) { log.push('터치 신호 못 만듦'); }
  }
  for (const [ty, bt] of [['pointerdown', 1], ['mousedown', 1], ['pointerup', 0], ['mouseup', 0], ['click', 0]]) {
    const C = ty.startsWith('pointer') ? w.PointerEvent : w.MouseEvent;
    if (C) n.dispatchEvent(new C(ty, {...o, buttons: bt, pointerType: touch ? 'touch' : 'mouse'}));
  }
  await S(500);
};
// 넣는 길 (받는 곳 문서 d · 포커스 칸 e): ① insertText ② beforeinput ③ 붙여넣기 신호 · ④ 꾸미기와 같은 편집 칸 붙여넣기 (받는 곳과 상관없이)
const host = () => { const c = D.querySelector('.se-content'); return c && (c.closest('[contenteditable=true]') || c.querySelector('[contenteditable=true]')); };
const pasteTo = (t, s, h) => { const w = t.ownerDocument.defaultView, dt = new w.DataTransfer(); dt.setData('text/plain', s); if (h) dt.setData('text/html', h); t.dispatchEvent(new w.ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: dt})); };
const ways = (s, h) => [
  ['insertText', (d, e) => { if (!d.execCommand('insertText', false, s)) throw 0; }],
  ['beforeinput', (d, e) => { const w = d.defaultView; (e || d.body).dispatchEvent(new w.InputEvent('beforeinput', {inputType: 'insertText', data: s, bubbles: true, cancelable: true, composed: true})); }],
  ['paste', (d, e) => pasteTo(e || d.body, s, h)],
  ['hostPaste', () => { const t = host(); if (!t) throw 0; pasteTo(t, s, h); }]
];
// 칸 하나 채우기 → 들어간 길 이름 | '' (어느 길로도 안 들어감) · 엉뚱한 곳에 들어가면 throw (더 넣지 않음)
const fill = async (name, p, ok, s, h) => {
  for (const touch of [0, 1]) {
    const t0 = tT(), b0 = bT(), q = p();
    if (!q) throw name + ' 칸을 못 찾음';
    await hit(q, touch);
    const [d, e] = recv();
    log.push(name + (touch ? ' 터치' : ' 마우스') + ': 받는 곳 ' + (d === D ? '같은 문서' : '숨은 창') + ' ' + desc(e) + (selT() ? ' · 제목 고름' : ''));
    for (const [wn, f] of ways(s, h)) {
      if (wn === 'hostPaste' && !touch) continue;
      try { f(d, e); } catch (x) { log.push(wn + ' 못 보냄'); continue; }
      const ch = await wait(() => tT() !== t0 || bT() !== b0, 2500);
// 에디터 모형에 없는 글(화면에만 든 글)은 곧 다시 그려져 사라짐 (11/23 v2·v3) — 1.5초 뒤 다시 읽어 그대로일 때만 됨
      await S(1500);
      if (!ch) { log.push(wn + ' 안 들어감'); continue; }
      if (ok()) { log.push(wn + ' 들어감 · 글자 칸 ' + (qa(q.isConnected ? q : p() || q, '.__se-node').length ? '__se-node' : '그냥 글')); return wn + (touch ? '+터치' : ''); }
      if (tT() === t0 && bT() === b0) { log.push(wn + ' 들어갔다 사라짐'); continue; }
      throw name + ': ' + wn + ' 로 보냈는데 다른 곳에 들어갔어요';
    }
  }
  return '';
};
const WALL = /자동입력|보안문자|보호조치|보호하고|이용이제한|captcha/i;
let res = '';
try {
  if (WALL.test(nz(D.body.innerText))) throw '네이버 안내가 보여요 — 아무것도 하지 않았어요';
  if (qa(D, '.se-popup').some(x => x.offsetParent !== null)) throw '에디터 안내 창(이어 쓰기 등)을 먼저 닫고 다시 눌러 주세요';
  if (!tP()) throw '제목 칸을 못 찾았어요';
  if (tT() || bT()) throw '빈 새 글쓰기 화면에서 눌러 주세요 — 쓰던 글은 건드리지 않아요';
  note('제목 넣는 중 — 손대지 마세요');
  const a = await fill('제목', tP, () => tT() === nz(TITLE) && !bT(), TITLE, '');
  if (!a) throw '제목이 어느 길로도 안 들어갔어요 (이 기기는 손으로 눌러야 해요)';
  note('본문 넣는 중 — 손대지 마세요');
  const b = await fill('본문', () => bPs().find(p => !real(p)) || bPs().pop(), () => bT().includes(nz(L1)) && tT() === nz(TITLE), L1 + '\n' + L2, '<p>' + L1 + '</p><p>' + L2 + '</p>');
  if (!b) throw '제목은 됐는데(' + a + ') 본문이 어느 길로도 안 들어갔어요';
  res = '✓ 제목(' + a + ') · 본문(' + b + ') 모두 손 없이 들어갔어요';
} catch (e) { res = '✗ ' + (typeof e === 'string' ? e : '오류 ' + e); }
const ua = navigator.userAgent, dev = /iPad|Macintosh/.test(ua) && 'ontouchend' in document ? 'iPad' : /iPhone/.test(ua) ? 'iPhone' : /Android/.test(ua) ? 'Android' : 'PC';
const gl = Object.keys(W).filter(k => /^(se[A-Z_]|SE|__se|smart|Smart|editor|Editor)/.test(k)).slice(0, 12).join(',');
const diag = [res, 'v' + V + ' · ' + dev + ' · ' + D.location.pathname + ' · 편집 칸 ' + (host() ? '있음' : '없음') + ' · 에디터 iframe ' + qa(D, 'iframe').length + ' · 누른 손 ' + UA0 + ' · 전역 ' + (gl || '-'), ...log].join('\n');
W.__tapfreeReport = diag;
say(res + ' — 발행·저장은 누르지 않았어요. 이 글은 지워 주세요 · v' + V);
cp.style.display = 'block';
cp.onclick = async () => { let ok = 0; try { await navigator.clipboard.writeText(diag); ok = 1; } catch (e) {} cp.textContent = ok ? '복사했어요 — 대화창에 붙여 주세요' : diag; };
W.__tft = 0;
})().catch(e => { try { alert('탭 없이 넣기 시험 오류: ' + e); } catch (x) {} });
