/* '하루치 한 번에' 하나로 (주인 12/28 — '하루치 한 번에 글쓰기랑, 블로그 이웃 추가, 통계 보내기 모두 한 번에 · 책갈피를 합쳐 달라').
   딜봇 dayall.py 가 아래 두 자리에 이미 도는 두 책갈피의 줄인 코드를 통째로 넣는다 (한 글자도 다시 쓰지 않음):
     '@@AP@@'  ← 하루치 한 번에 진행기 (autopub.py 가 만드는 그대로 — 주소·열쇠·블로그 표까지 채운 것)
     '@@ONE@@' ← 이웃 한 번에 (one.py 가 만드는 그대로 — 통계 보내기 + 독자 댓글 + 이웃 관리)
   누른 화면을 보고 하나만 한다:
     PC 글쓰기 화면 (blog.naver.com — 에디터가 보이거나 주소가 글쓰기)  → 하루치 발행 (예전 그대로) → 끝나면 아래 줄에 '① 통계 보내기 · ② 이웃 추가' 링크
     통계 화면 (blog.stat.naver.com · admin.blog.naver.com · 블로그 주소의 통계) → 통계 보내기 (예전 '한 번에' 그대로 — 끝나면 스스로 이웃새글로)
     모바일 블로그 (m.blog.naver.com — 이웃새글·내 블로그)                  → 서이추·들르기 (예전 '한 번에' 그대로)
     그 밖 (PC 블로그 홈·네이버 첫 화면·로그인 화면·다른 사이트)            → 세 갈래 링크만 (스스로 옮기지 않음)
   화면이 바뀌면 책갈피 코드는 사라지고 세 화면은 출처가 달라 한 화면에서 다른 화면을 만질 수 없다 — 그래서 화면마다 같은 책갈피를 한 번씩.
   대시보드에서 코드를 받아 돌리지 않는다 (new Function·eval·바깥 script 없음 — 메인 11/16). 링크는 주인이 누를 때만 새 탭으로 열린다.
   dayall.py 가 kkumi.minify 로 줄이고 한글 글은 Z('…') 로 바꾼다 — 줄마다 문장이 끝나게 (// 주석은 줄 맨 앞에만 · 한글 글 안에 역슬래시 없음). */
(async function () {
const Z = s => s.replace(/([A-I])(..)|J(....)|\.(..)|_/g, (m, a, b, c, d) => a ? String.fromCharCode(44032 + (a.charCodeAt(0) - 65) * 1296 + parseInt(b, 36)) : c || d ? String.fromCharCode(parseInt(c || d, 16)) : ' ');
const W = window, D = document, L = location, BL = JSON.parse('@@DBL@@');
const FEED = 'https://m.blog.naver.com/FeedList.naver', SAPP = 'https://blog.stat.naver.com/m/blog/user/referer/total', GO = 'https://blog.naver.com/GoBlogWrite.naver';
const WRITE = /postwrite|PostWriteForm|GoBlogWrite|Redirect=Write/i;
const sl = t => new Promise(r => setTimeout(r, t));
// 창과 안쪽 창들의 문서 (같은 출처만)
const docs = (w, o = []) => {
  try { const d = w.document; if (d && d.body) { o.push(d); for (const f of d.querySelectorAll('iframe,frame')) docs(f.contentWindow, o); } } catch (e) {}
  return o;
};
const href = d => { try { return d.location.href; } catch (e) { return ''; } };
const isEd = () => docs(W).some(d => d.querySelector('.se-content'));
// 내 블로그 아이디 (글쓰기 주소·blogId·창의 blogId·userId 가운데 우리 블로그 표에 있는 것 하나 — 통계 화면 링크에만 씀)
const me = () => {
  const ids = [];
  for (const d of docs(W)) {
    try {
      const u = new URL(href(d)), m = /^\/([A-Za-z0-9_-]{3,30})(?:\/postwrite|\/?$)/i.exec(u.pathname);
      for (const x of [u.searchParams.get('blogId'), m && m[1], d.defaultView.blogId, d.defaultView.userId]) if (x && typeof x === 'string') ids.push(x.toLowerCase());
    } catch (e) {}
  }
  const h = BL.filter(x => ids.includes(x[0]));
  return h.length === 1 ? h[0][0] : '';
};
const lk = (t, u, nw) => {
  const a = D.createElement('a');
  a.href = u;
  a.textContent = t;
  if (nw) { a.target = '_blank'; a.rel = 'noopener'; }
  a.style.cssText = 'display:inline-block;margin:6px 8px 0 0;padding:10px 14px;border-radius:10px;background:#fff;color:#0b3d2e;font:600 15px/1.3 system-ui;text-decoration:none';
  return a;
};
const card = (id, t, as) => {
  const c = D.createElement('div');
  c.id = id;
  c.style.cssText = 'padding:10px 14px;background:#0b3d2e;color:#fff;font:14px/1.5 system-ui;white-space:pre-line';
  c.append(t, ...as);
  return c;
};
const nexts = b => [lk('① 통계 보내기', SAPP + (b ? '?blogId=' + b : ''), 1), lk('② 이웃 추가', FEED, 1)];
const NXT = '다음: ① 통계 보내기 → (보내고 스스로 이웃새글로) → ② 이웃 추가 — 열린 새 탭에서 이 책갈피를 한 번 더';
const apb = () => docs(W).map(d => d.getElementById('apb')).find(Boolean);
const clr = () => { W.__dabnx = 0; for (const d of docs(W)) { const o = d.getElementById('dabnx'); if (o) o.remove(); } };
// 하루치 발행이 끝난 뒤 다음 할 것 (주인 12/28 18시 — 링크가 안 보였음): 진행기 줄(#apb) 안이 아니라 그 문서 html 바로 아래 따로 뜬 칸 —
// 진행기가 줄·화면을 다시 그려도 30분 동안 1초마다 다시 붙이고 자리를 잡음 (줄이 위면 바로 아래 · 아래면 바로 위). 끝 줄(맨 끝 v숫자)에만 · 멈춘 끝도 · 주인이 누를 때만 새 탭
const xb = f => { const x = D.createElement('button'); x.type = 'button'; x.textContent = '닫기'; x.style.cssText = 'margin:6px 0 0;padding:10px 14px;border:0;border-radius:10px;background:#555;color:#fff;font:15px system-ui'; x.onclick = f; return x; };
const after = b => {
  const ui = apb(), bar = ui && ui.firstChild, t = bar ? bar.textContent : '';
  if (t.endsWith('·전부')) return 1;
  if (!/\sv\d+$/.test(t) || W.__apr) return 0;
  bar.textContent = t + '·전부';
  clr();
  const c = card('dabnx', NXT, nexts(b));
  c.append(xb(clr));
  c.style.cssText += ';position:fixed;left:0;right:0;z-index:2147483647;max-height:60vh;overflow:auto';
  W.__dabnx = c;
  let n = 0;
  const pin = () => {
    if (W.__dabnx !== c || n++ > 1800) return clearInterval(T);
    const u = apb(), d = u ? u.ownerDocument : docs(W).find(z => z.body.tagName !== 'FRAMESET') || D, h = d.documentElement, H = d.defaultView.innerHeight, r = u && u.getBoundingClientRect();
    if (h.lastChild !== c) h.appendChild(c);
    const up = r && r.height && r.top > H / 2, y = up ? H - r.top : Math.max(0, Math.min(r && r.height ? r.bottom : 0, H - c.offsetHeight));
    c.style.top = up ? '' : y + 'px';
    c.style.bottom = up ? y + 'px' : '';
  };
  const T = setInterval(pin, 1000);
  pin();
  return 1;
};
// ── PC 글쓰기 화면 → 하루치 발행 (주소가 글쓰기인데 에디터가 아직 안 떴으면 10초까지 기다림)
if (/(^|\.)blog\.naver\.com$/.test(L.hostname) && L.hostname !== 'm.blog.naver.com' && (isEd() || docs(W).some(d => WRITE.test(href(d))))) {
  for (let i = 0; i < 20 && !isEd() && !W.__apr; i++) await sl(500);
  const b = me();
  clr();
  const P = '@@AP@@', ui = apb();
  // 하나로 책갈피 표시 (발행만 하는 옛 책갈피와 가르기 — 끝 줄도 v숫자·전부)
  if (ui && !ui.querySelector('.dabt')) {
    const g = D.createElement('div');
    g.className = 'dabt';
    g.textContent = '하나로(전부) — 끝나면 ① 통계 · ② 이웃 링크';
    g.style.cssText = 'padding:2px 14px;background:#111;color:#8fd19e;font:12px/1.4 system-ui';
    ui.append(g);
  }
  // 끝 줄을 1초마다도 봄 (진행기 약속이 늦거나 안 끝나도 · 도는 중 다시 누른 것도) · 3시간까지
  let k = 0;
  const T = setInterval(() => { if (after(b) || ++k > 10800) clearInterval(T); }, 1000);
  await P;
  if (after(b)) clearInterval(T);
  return;
}
// 폰 모바일 화면인가 (데스크톱 화면 요청을 켜면 브라우저 이름표에 Android·iPhone 이 빠짐 · 아이패드 사파리는 원래 데스크톱)
const mob = /Android|iPhone|iPod/.test(navigator.userAgent);
const DSK = '데스크톱 화면으로: 갤럭시 Chrome ⋮ → 데스크톱 사이트 · 삼성 인터넷 ≡ → 데스크톱 버전 · 아이폰 사파리 주소창 왼쪽 가가 → 데스크톱 웹사이트 요청';
const NL = String.fromCharCode(10);
// ── 모바일 글쓰기 (주인 12/30 갤럭시 — 폰 기본 화면이면 네이버가 m.blog 글쓰기로 보냄): 하루치는 PC 글쓰기에서만 · 이웃 한 번에로 새지 않고 안내만 (스스로 옮기지 않음)
if (L.hostname === 'm.blog.naver.com' && docs(W).some(d => WRITE.test(href(d)))) {
  const o = D.getElementById('dabmenu');
  if (o) o.remove();
  const g = card('dabmenu', '하루치 한 번에 · 모바일 글쓰기 화면이에요 — 하루치 발행은 PC 글쓰기 화면에서만 돼요' + NL + DSK + NL + '바꾼 뒤 아래 PC 글쓰기를 눌러 연 화면에서 이 책갈피를 한 번 더', [lk('PC 글쓰기 (하루치 발행)', GO)]);
  g.style.cssText += ';position:fixed;left:8px;right:8px;bottom:8px;z-index:2147483647;border-radius:12px';
  g.append(xb(() => g.remove()));
  (D.body || D.documentElement).appendChild(g);
  return;
}
// ── 통계 화면 · 모바일 블로그 → 이웃 한 번에 (통계 화면 조건은 one.js 의 줄 그대로)
if (('@@STATQ@@') || L.hostname === 'm.blog.naver.com') {
  '@@ONE@@';
  return;
}
// ── 그 밖 → 세 갈래 링크 (이 탭에서 엶 · 누를 때만)
const old = D.getElementById('dabmenu');
if (old) old.remove();
const lg = /(^|\.)nid\.naver\.com$/.test(L.hostname);
const m = card('dabmenu', '하루치 한 번에 · ' + (lg ? '네이버 로그인 화면이에요 — 로그인한 뒤 아래에서 고르고, 열린 화면에서 이 책갈피를 한 번 더' : '어디서 할까요? 아래를 눌러 연 화면에서 이 책갈피를 한 번 더') + NL
  + '글쓰기 = 하루치 발행 · 통계 보내기 = 보내고 스스로 이웃새글로 · 이웃 추가 = 서이추·들르기' + (mob ? NL + '폰 모바일 화면이에요 — 글쓰기(하루치 발행)는 PC 화면에서만 · ' + DSK : ''), [lk('글쓰기 (하루치 발행)', GO), lk('통계 보내기', SAPP), lk('이웃 추가', FEED)]);
m.style.cssText += ';position:fixed;left:8px;right:8px;bottom:8px;z-index:2147483647;border-radius:12px';
m.append(xb(() => m.remove()));
(D.body || D.documentElement).appendChild(m);
})();
