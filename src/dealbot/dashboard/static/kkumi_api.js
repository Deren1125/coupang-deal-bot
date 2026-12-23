/* 꾸미기 에디터 속 길 (주인 12/23 — 탭 없이 넣기 v3 가 진짜 아이패드에서 됨: setDocumentTitle · execCommand appendComponents).
   딜봇 kkumi.py·autopub.py 가 설정 kkumi_api 가 켜졌을 때만 kkumi.js 의 'const API = null;' 자리에 이 식을 통째로 넣는다 (꺼져 있으면 책갈피는 예전과 같음).
   원격 코드·eval 없음 · 에디터 글을 지우거나 바꾸지 않음 (넣기만 — appendComponents 는 맨 끝에 붙임) · setDocument(Data)·저장·발행 이름은 부르지 않음.
   꾸미기 조각(pieces) 하나를 SE ONE 부품 JSON 으로 바꿔 맨 끝에 붙인다:
     글 조각 → text (문단마다 paragraph · 글자 꾸밈 → nodeStyle bold·italic·underline·strikethrough·fontSizeCode(fsNN)·fontFamily·fontColor·backgroundColor · 가운데 → align)
     인용구 → quotation (첫 줄 앞 \u2061 = 큰 따옴표 소제목 'default' · 아니면 포스트잇 'quotation_postit')
     구분선 → horizontalLine (표시 줄 \u2063\u2061 = 긴 선 'line1' · 아니면 짧은 선 'default')
   사진·링크 카드·태그는 꾸미기 원래 길 그대로 (사진은 파일 붙여넣기 — 네이버 사진 서버로 올라가 대표 사진이 됨).
   부품 JSON 꼴은 공개 SE ONE 2.21.0 묶음을 우리 모의 화면에 띄워 확인 (12/23 — 툴바로 만든 부품의 getDocumentData 와 같은 꼴).
   돌려주는 값: 이 식 = null (에디터 객체가 없음) 또는 함수 f(조각) → 넣었으면 true (꾸미기는 다음 조각으로) · 아니면 false (꾸미기 원래 붙여넣기 길).
   f.t(제목) → 빈 글에서 setDocumentTitle 로 제목을 넣고 모형·화면 모두 그 제목이면 true (하루치 한 번에가 제목 칸·본문 누름을 건너뜀). */
(() => {
let E = null;
try {
  const es = W.SE && W.SE.launcher && W.SE.launcher._editors || {}, ks = Object.keys(es);
  const e = es.blogpc001 || (ks.length === 1 ? es[ks[0]] : null);
  if (e && [e.execCommand, e.getDocumentData, e.setDocumentTitle, e.getDocumentTitle, e.isEmptyDocumentContent].every(x => typeof x === 'function')) E = e;
} catch (e) {}
if (!E) return null;
const AP = 'appendComponentsCommand';
const FS = [11, 13, 15, 16, 19, 24, 28, 30, 34, 38];
const FF = /nanum(gothic|myeongjo|barungothic|square|maruburi|uriddalsongeulssi|dasisijaghae|bareunhipi)/;
const id = () => 'SE-' + (W.crypto && W.crypto.randomUUID ? W.crypto.randomUUID() : Date.now().toString(16) + '-' + Math.random().toString(16).slice(2));
const hex = c => { const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)(,\s*0(\.0*)?\))?/.exec(c || ''); return m ? (m[4] ? '' : '#' + m.slice(1, 4).map(x => (+x).toString(16).padStart(2, '0')).join('')) : /^#[0-9a-f]{3,6}$/i.test(c || '') ? c.toLowerCase() : ''; };
// 글자 하나의 꾸밈: 그 글자에서 문단(p)까지 감싼 칸을 거슬러 올라가며 가장 안쪽 값
const st = (n, p) => {
  const o = {'@ctype': 'nodeStyle'};
  for (let e = n.parentElement; e; e = e === p ? null : e.parentElement) {
    const s = e.style || {}, t = e.tagName;
    if (!o.bold && (/^(B|STRONG)$/.test(t) || /bold|[6-9]00/.test(s.fontWeight || ''))) o.bold = true;
    if (!o.italic && /^(I|EM)$/.test(t)) o.italic = true;
    if (!o.underline && t === 'U') o.underline = true;
    if (!o.strikethrough && /^(S|DEL|STRIKE)$/.test(t)) o.strikethrough = true;
    const px = parseFloat(s.fontSize || '');
    if (!o.fontSizeCode && px) o.fontSizeCode = 'fs' + FS.reduce((a, b) => Math.abs(b - px) < Math.abs(a - px) ? b : a);
    const f = FF.exec((s.fontFamily || '') + ' ' + (G(e, 'class') || ''));
    if (!o.fontFamily && f) o.fontFamily = f[0];
    if (!o.fontColor && hex(s.color)) o.fontColor = hex(s.color);
    if (!o.backgroundColor && hex(s.backgroundColor)) o.backgroundColor = hex(s.backgroundColor);
  }
  return o;
};
// 문단 하나 → paragraph (같은 꾸밈이 이어지면 한 글자 조각으로 · 안 보이는 표시 글자는 뺌 · 빈 문단은 빈 글자 하나)
const par = (p, mid) => {
  const ns = [], w = p.ownerDocument.createTreeWalker(p, 4), ps = {'@ctype': 'paragraphStyle'};
  while (w.nextNode()) {
    const v = w.currentNode.data.replace(/[\u2061-\u2064\u200b\ufeff]/g, '').replace(/\u00a0/g, ' '), s = st(w.currentNode, p), l = ns[ns.length - 1];
    if (!v) continue;
    if (l && JSON.stringify(l.style) === JSON.stringify(s)) l.value += v;
    else ns.push({id: id(), value: v, style: s, '@ctype': 'textNode'});
  }
  if (!ns.length) ns.push({id: id(), value: '', style: {'@ctype': 'nodeStyle'}, '@ctype': 'textNode'});
  const a = (p.style && p.style.textAlign || G(p, 'align') || '').toLowerCase();
  if (a === 'center' || !a && mid) ps.align = 'center';
  return {id: id(), nodes: ns, style: ps, '@ctype': 'paragraph'};
};
const cs = () => E.getDocumentData().document.components;
const kids = h => [...new DOMParser().parseFromString(h, 'text/html').body.children];
// 화면 글 세기 (빈칸·안 보이는 글자 모두 빼고 — SE ONE 은 글자 조각마다 \ufeff 를 붙임)
const cnt = s => tz(content().textContent).split(tz(s)).length - 1;
const g = async p => {
  let c;
  if (p.k === 'text') {
    const ch = kids(p.html);
    if (!ch.length || ch.some(e => !/^(P|H[1-6]|DIV)$/.test(e.tagName) || e.querySelector('img,table,iframe,video'))) return false;
    c = {id: id(), layout: 'default', value: ch.map(e => par(e, p.align === 'center')), '@ctype': 'text'};
  } else if (p.k === 'quote') c = {id: id(), layout: p.h ? 'default' : 'quotation_postit', value: kids(p.html).map(e => par(e)), '@ctype': 'quotation'};
  else if (p.k === 'rule') c = {id: id(), layout: p.L ? 'line1' : 'default', '@ctype': 'horizontalLine'};
  else {
// 사진·카드는 꾸미기 원래 길 (파일 붙여넣기·툴바) — 그 전에 에디터 커서를 맨 끝 부품으로 (focusComponentById · 글은 안 바꿈 — 제목 칸에 붙지 않게)
    try { const a = cs(), l = a[a.length - 1]; if (l && l['@ctype'] !== 'documentTitle' && typeof E.focusComponentById === 'function') E.focusComponentById(l.id); } catch (e) {}
    return false;
  }
  const q0 = quotes(), l0 = lines(), pr = p.k === 'text' ? (p.lines[p.lines.length - 1] || '').slice(0, 20) : '', n0 = pr && cnt(pr), i0 = new Set(cs().map(x => x.id));
  try { E.execCommand(AP, {data: {components: [c]}}); } catch (e) { return false; }
// 모형에 들어갔는지 — 에디터는 부품 id 를 새로 매기므로 '전에 없던 id + 같은 종류' 부품이 생겼는지 (안 생겼으면 꾸미기 원래 길로)
  if (!await wait(() => cs().some(x => !i0.has(x.id) && x['@ctype'] === c['@ctype']), 3000)) return false;
  const ok = await wait(() => p.k === 'quote' ? newOf(quotes, q0) : p.k === 'rule' ? newOf(lines, l0) : !pr || cnt(pr) > n0, 4000);
  if (p.k === 'quote') { R.quotes[1]++; if (ok) R.quotes[0]++; }
  if (p.k === 'rule') { R.lines[1]++; if (ok) R.lines[0]++; }
  if (!ok) R.bad.push('에디터 속 ' + p.k + ' 화면에 안 보임');
  R.api = (R.api || 0) + 1;
  await S(200);
  return true;
};
// 못 넣은 큰 따옴표 소제목은 꾸미기 원래 길(포스트잇)로 가므로 원래 차례(R.want)도 포스트잇으로
const f = async p => { const ok = await g(p); if (!ok && p.h) { p.h = 0; R.want = want(ps); } return ok; };
// 제목: 빈 글(모형 제목·본문 모두 빈)에서만 · 넣은 뒤 모형·화면 모두 그 제목일 때만 true
f.t = async t => {
  const dt = () => tz((D.querySelector('.se-documentTitle') || {}).textContent || '');
  try {
    if (E.getDocumentTitle() || !E.isEmptyDocumentContent()) return false;
    E.setDocumentTitle(t);
  } catch (e) { return false; }
  return !!await wait(() => E.getDocumentTitle() === t && dt() === tz(t), 3000);
};
return f;
})()
