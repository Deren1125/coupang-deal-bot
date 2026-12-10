/* 딜 탭 '릴스 만들기' 칸 (주인 12/10 결정 · @oneul_hot_deal).
   app.js 예산 보호를 위해 셸이 defer 로 받고 #/deal 화면에 스스로 붙는다.
   글은 textContent 로만 · 바깥 주소 없음 · 입력 16px 이상(iOS 확대 방지). */
'use strict';
(() => {
const D = document, W = window;
const MAX_BYTES = 100 * 1024 * 1024;
const BLOCKED_RE = /^(?:[a-z0-9-]+\.)?(?:instagram\.com|instagr\.am|tiktok\.com|threads\.net|facebook\.com|fb\.watch|x\.com|twitter\.com)$/i;
const CSS =
  '#drp{margin:0 0 18px}' +
  '#drp .dr-card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;display:grid;gap:12px}' +
  '#drp .dr-hd{display:flex;align-items:center;justify-content:space-between;gap:8px}' +
  '#drp .dr-hd h2{margin:0;font-size:17px}' +
  '#drp .dr-sub{margin:0;font-size:13px;color:var(--sub);line-height:1.45}' +
  '#drp .dr-lbl{display:grid;gap:5px;font-size:13px;font-weight:600}' +
  '#drp select,#drp input[type=text],#drp textarea{width:100%;box-sizing:border-box;font-size:16px;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--fg)}' +
  '#drp textarea{min-height:68px;resize:vertical;font-family:inherit}' +
  '#drp .dr-seg{display:grid;grid-template-columns:1fr 1fr;gap:6px}' +
  '#drp .dr-seg button{min-height:42px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--fg);font-size:14px;font-weight:600;cursor:pointer}' +
  '#drp .dr-seg button.on{background:var(--ac,#2563eb);color:#fff;border-color:transparent}' +
  '#drp .dr-warn{padding:10px 12px;border-radius:10px;background:rgba(239,68,68,.12);border:1px solid rgba(239,68,68,.45);color:#dc2626;font-size:13px;line-height:1.45}' +
  '#drp .dr-ok{padding:10px 12px;border-radius:10px;background:rgba(16,185,129,.12);border:1px solid rgba(16,185,129,.4);font-size:13px;line-height:1.45}' +
  '#drp .dr-btn{min-height:46px;padding:10px 14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--fg);font-size:15px;font-weight:700;cursor:pointer}' +
  '#drp .dr-btn.pr{background:var(--ac,#2563eb);color:#fff;border-color:transparent}' +
  '#drp .dr-btn.dn{color:#dc2626;border-color:rgba(239,68,68,.45)}' +
  '#drp .dr-btn[disabled]{opacity:.45;cursor:not-allowed}' +
  '#drp .dr-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}' +
  '#drp .dr-tabs{display:flex;gap:6px;flex-wrap:wrap}' +
  '#drp .dr-tabs button{min-height:36px;padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:var(--bg);color:var(--fg);font-size:13px;cursor:pointer}' +
  '#drp .dr-tabs button.on{background:var(--fg);color:var(--bg);border-color:transparent}' +
  '#drp .dr-item{border-top:1px solid var(--line);padding-top:12px;display:grid;gap:8px}' +
  '#drp video{width:100%;max-width:300px;border-radius:12px;background:#000;justify-self:center}' +
  '#drp .dr-meta{font-size:13px;color:var(--sub);line-height:1.45}' +
  '#drp .dr-file{font-size:15px;padding:8px 0}';

let box = null, data = null, at = 0, busy = false, tt = null;
let openMaker = true;
let tabFilter = 'made';
let inputMode = 'file';  // 'file' | 'url'
let selectedDealId = '';
let uploaded = null;     // {upload_id, filename, bytes}
let videoUrl = '';
let sourceCredit = '';
let highlightsText = '';
let previewReel = null;
let uploading = false, making = false, publishingId = '';

function el(t, a, ...kids) {
  const e = D.createElement(t);
  for (const n in a || {}) {
    const v = a[n];
    if (v == null || v === false) continue;
    if (n === 'class') e.className = v;
    else if (n === 'text') e.textContent = v;
    else if (n.startsWith('on')) e.addEventListener(n.slice(2), v);
    else e.setAttribute(n, v === true ? '' : v);
  }
  for (const c of kids.flat(9)) if (c != null && c !== false) e.append(c.nodeType ? c : String(c));
  return e;
}

const on = () => /^#\/deal(\/|$)/.test(location.hash);
const fmtWon = n => (Number(n || 0)).toLocaleString('ko-KR') + '원';
const normKey = s => String(s || '').trim().replace(/^영상\s*[:：]\s*/, '').replace(/^@+/, '').toLowerCase();

function toast(text) {
  const t = D.getElementById('toast');
  if (!t) return;
  t.replaceChildren(el('span', {text}));
  t.hidden = false;
  clearTimeout(tt);
  tt = setTimeout(() => { t.hidden = true; }, 5000);
}

function csrf() {
  try { return JSON.parse(D.getElementById('boot').textContent).me.csrf || ''; } catch (e) { return ''; }
}

function checkBlockedUrl(raw) {
  const s = String(raw || '').trim();
  if (!s) return '';
  try {
    const u = new URL(s);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return '올바른 영상 주소를 넣어 주세요';
    if (BLOCKED_RE.test(u.hostname)) {
      return '인스타·틱톡 등은 로그인·차단이 필요해 서버에서 받지 않아요 — 폰에 저장해서 "폰 파일 올리기"로 올려 주세요';
    }
    return '';
  } catch (e) {
    return '올바른 영상 주소 형식이 아니에요';
  }
}

function reportedHit(credit) {
  const k = normKey(credit);
  if (!k || !data || !Array.isArray(data.reported_sources)) return null;
  return data.reported_sources.find(x => normKey(x.credit || x.key) === k) || null;
}

async function load() {
  if (busy) return;
  busy = true;
  try {
    const r = await fetch('/dashboard/api/dealreel/state', {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}});
    if (r.status === 200) {
      data = await r.json();
      at = Date.now();
      if (!selectedDealId && data.deals && data.deals.length) selectedDealId = data.deals[0].deal_id;
    } else if (r.status === 401) {
      toast('다시 로그인해 주세요');
    }
  } catch (e) { /* 다음 새로고침 때 다시 */ }
  busy = false;
  draw();
}

async function handleFilePick(ev) {
  const f = ev.target.files && ev.target.files[0];
  if (!f) return;
  if (f.size > MAX_BYTES) {
    toast('영상 파일이 100MB 를 넘어요 — 100MB 이하로 골라 주세요');
    ev.target.value = '';
    return;
  }
  const low = (f.name || '').toLowerCase();
  if (!low.endsWith('.mp4') && !low.endsWith('.mov') && !low.endsWith('.m4v') && f.type !== 'video/mp4' && f.type !== 'video/quicktime') {
    toast('mp4 또는 mov 영상 파일만 올릴 수 있어요');
    ev.target.value = '';
    return;
  }
  uploading = true;
  uploaded = null;
  draw();
  try {
    const r = await fetch('/dashboard/api/dealreel/upload', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'X-Dash-Token': csrf(),
        'X-File-Name': encodeURIComponent(f.name || 'clip.mp4'),
        'Content-Type': f.type || 'video/mp4',
      },
      body: f,
    });
    const d = await r.json().catch(() => ({}));
    if (r.status === 200 && d.ok) {
      uploaded = d;
      toast('영상을 올렸어요 — 출처 적고 "만들기"를 눌러 주세요');
    } else {
      toast(d.text || '영상 올리기에 실패했어요');
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  uploading = false;
  draw();
}

async function makeReel() {
  if (making) return;
  if (!selectedDealId) return toast('딜을 먼저 골라 주세요');
  const hasVid = (inputMode === 'file' && uploaded) || (inputMode === 'url' && videoUrl.trim());
  if (inputMode === 'url' && videoUrl.trim()) {
    const msg = checkBlockedUrl(videoUrl);
    if (msg) return toast(msg);
  }
  if (hasVid && !sourceCredit.trim()) return toast('영상을 넣을 때는 출처(@원계정)를 꼭 적어 주세요');
  const rep = reportedHit(sourceCredit);
  if (rep) return toast(`신고된 출처(${sourceCredit})는 다시 쓸 수 없어요`);

  making = true;
  draw();
  try {
    const body = {
      deal_id: selectedDealId,
      upload_id: inputMode === 'file' && uploaded ? uploaded.upload_id : '',
      video_url: inputMode === 'url' ? videoUrl.trim() : '',
      source_credit: sourceCredit.trim(),
      highlights: highlightsText.split(/\r?\n/).map(s => s.trim()).filter(Boolean).slice(0, 3),
    };
    const r = await fetch('/dashboard/api/dealreel/make', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'X-Dash-Token': csrf()},
      body: JSON.stringify(body),
    });
    const d = await r.json().catch(() => ({}));
    if (r.status === 200 && d.ok && d.reel) {
      previewReel = d.reel;
      tabFilter = 'made';
      toast('릴스를 만들었어요 — 아래에서 미리보고 "올리기"를 눌러 주세요');
      await load();
    } else {
      toast(d.text || '릴스 만들기에 실패했어요');
    }
  } catch (e) {
    toast('쇼츠 서버와 연결하지 못했어요');
  }
  making = false;
  draw();
}

async function publishReel(reelId) {
  if (publishingId) return;
  if (!W.confirm('이 릴스를 @oneul_hot_deal 에 바로 올리고 댓글→DM 자동 답장을 켤까요?')) return;
  publishingId = reelId;
  draw();
  try {
    const r = await fetch('/dashboard/api/dealreel/publish', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'X-Dash-Token': csrf()},
      body: JSON.stringify({reel_id: reelId}),
    });
    const d = await r.json().catch(() => ({}));
    if (r.status === 200 && d.ok) {
      toast('올렸어요 · 댓글→DM 자동 답장도 켰어요');
      if (previewReel && previewReel.id === reelId) previewReel = d.reel;
      tabFilter = 'published';
      await load();
    } else {
      toast(d.text || '올리기에 실패했어요');
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  publishingId = '';
  draw();
}

async function markReported(reel, newStatus) {
  const label = newStatus === 'reported' ? '신고됨' : '삭제됨';
  const reason = W.prompt(`"${label}" 사유를 짧게 적어 주세요 (비워도 돼요)`);
  if (reason === null) return;
  try {
    const r = await fetch('/dashboard/api/dealreel/status', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'X-Dash-Token': csrf()},
      body: JSON.stringify({reel_id: reel.id, status: newStatus, reason: reason || ''}),
    });
    const d = await r.json().catch(() => ({}));
    if (r.status === 200 && d.ok) {
      toast(d.blocked_credit ? `${label} 처리 · 출처(${d.blocked_credit}) 재사용 차단됨` : `${label} 처리했어요`);
      if (previewReel && previewReel.id === reel.id) previewReel = null;
      await load();
    } else {
      toast(d.text || '상태를 바꾸지 못했어요');
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
}

function renderReelCard(r) {
  const deal = r.deal || {};
  const stMap = {made: '만듦', published: '올림 · 댓글DM 켜짐', reported: '신고됨', deleted: '삭제됨'};
  const stTxt = stMap[r.status] || r.status;
  const modeTxt = r.video_mode === 'photo' ? '상품 사진형' : '영상 재편집';
  const creditTxt = r.source_credit ? `영상: ${r.source_credit}` : '상품 사진 사용';
  const isPub = publishingId === r.id;
  return el('div', {class: 'dr-item'},
    el('div', {class: 'dr-row'},
      el('strong', {text: deal.title || r.id}),
      el('span', {class: 'dr-meta', text: `[${stTxt} · ${modeTxt}]`})),
    el('div', {class: 'dr-meta', text: `${deal.mall || ''} · ${fmtWon(deal.price)}${deal.discount_pct ? ` (-${deal.discount_pct}%)` : ''} · ${creditTxt}${r.duration_sec ? ` · ${r.duration_sec}초` : ''}`}),
    r.report_reason ? el('div', {class: 'dr-warn', text: `사유: ${r.report_reason}`}) : null,
    r.mp4_url ? el('video', {controls: true, playsinline: true, preload: 'metadata', src: r.mp4_url}) : null,
    el('div', {class: 'dr-row'},
      r.status === 'made' ? el('button', {
        class: 'dr-btn pr',
        type: 'button',
        disabled: !!publishingId,
        onclick: () => publishReel(r.id),
      }, isPub ? '올리는 중…' : '올리기 (@oneul_hot_deal + 댓글DM)') : null,
      r.status !== 'reported' && r.status !== 'deleted' ? el('button', {
        class: 'dr-btn dn',
        type: 'button',
        onclick: () => markReported(r, 'reported'),
      }, '신고·삭제 처리') : null)
  );
}

function draw() {
  if (!box) return;
  const deals = (data && data.deals) || [];
  const reels = (data && data.reels) || [];
  const counts = (data && data.counts) || {made: 0, published: 0, reported: 0};
  const selDeal = deals.find(d => d.deal_id === selectedDealId) || deals[0] || null;
  if (selDeal && !selectedDealId) selectedDealId = selDeal.deal_id;

  const urlErr = inputMode === 'url' ? checkBlockedUrl(videoUrl) : '';
  const repHit = reportedHit(sourceCredit);
  const filtered = reels.filter(r => tabFilter === 'reported' ? (r.status === 'reported' || r.status === 'deleted') : r.status === tabFilter);

  const hd = el('div', {class: 'dr-hd'},
    el('h2', {text: '릴스 만들기 (@oneul_hot_deal)'}),
    el('button', {class: 'lnk', type: 'button', onclick: () => { openMaker = !openMaker; draw(); }}, openMaker ? '접기' : '펼치기'));

  if (!openMaker) {
    box.replaceChildren(el('div', {class: 'dr-card'}, hd,
      el('p', {class: 'dr-sub', text: `만든 것 ${counts.made} · 올린 것 ${counts.published} · 신고/삭제 ${counts.reported}`})));
    return;
  }

  // 1) 딜 고르기
  const sel = el('select', {onchange: e => { selectedDealId = e.target.value; draw(); }},
    deals.length
      ? deals.map(d => el('option', {
          value: d.deal_id,
          selected: d.deal_id === selectedDealId ? 'selected' : null,
          text: `[${d.mall}] ${d.title} · ${fmtWon(d.price)}${d.discount_pct ? ` (-${d.discount_pct}%)` : ''}`,
        }))
      : el('option', {value: '', text: '고를 수 있는 딜이 아직 없어요'}));

  // 2) 영상 넣기 (선택)
  const seg = el('div', {class: 'dr-seg'},
    el('button', {type: 'button', class: inputMode === 'file' ? 'on' : '', onclick: () => { inputMode = 'file'; draw(); }}, '폰 파일 올리기'),
    el('button', {type: 'button', class: inputMode === 'url' ? 'on' : '', onclick: () => { inputMode = 'url'; draw(); }}, '영상 주소 붙여넣기'));

  const vidPane = inputMode === 'file'
    ? el('div', {},
        el('input', {class: 'dr-file', type: 'file', accept: 'video/mp4,video/quicktime,.mp4,.mov', disabled: uploading, onchange: handleFilePick}),
        uploading ? el('p', {class: 'dr-sub', text: '영상 올리는 중…'}) : null,
        uploaded ? el('div', {class: 'dr-ok'},
          `올린 파일: ${uploaded.filename} (${Math.max(0.1, uploaded.bytes / 1048576).toFixed(1)} MB) `,
          el('button', {class: 'lnk', type: 'button', onclick: () => { uploaded = null; draw(); }}, '지우기'))
          : el('p', {class: 'dr-sub', text: 'mp4·mov 100MB 안 · 비우면 상품 사진으로 8~12초 릴스를 만들어요'}))
    : el('div', {},
        el('input', {
          type: 'text',
          value: videoUrl,
          placeholder: '로그인 없이 열리는 공개 영상 주소 붙여넣기',
          oninput: e => { videoUrl = e.target.value; draw(); },
        }),
        urlErr ? el('div', {class: 'dr-warn', text: urlErr})
          : el('p', {class: 'dr-sub', text: '인스타·틱톡은 폰에 저장해서 "폰 파일 올리기"로 올려 주세요'}));

  // 3) 출처 + 설명
  const creditInput = el('input', {
    type: 'text',
    value: sourceCredit,
    placeholder: '원 계정·채널 이름 (예: @daisolife) — 영상 넣을 때 필수',
    oninput: e => { sourceCredit = e.target.value; draw(); },
  });
  const hlInput = el('textarea', {
    placeholder: '우리 설명 자막 2~3줄 (쓰임새·장점, 줄바꿈 구분 · 비우면 자동 작성)',
    oninput: e => { highlightsText = e.target.value; },
  });
  hlInput.value = highlightsText;

  // 4) 목록 탭
  const tabs = el('div', {class: 'dr-tabs'},
    el('button', {type: 'button', class: tabFilter === 'made' ? 'on' : '', onclick: () => { tabFilter = 'made'; draw(); }}, `만든 것 (${counts.made})`),
    el('button', {type: 'button', class: tabFilter === 'published' ? 'on' : '', onclick: () => { tabFilter = 'published'; draw(); }}, `올린 것 (${counts.published})`),
    el('button', {type: 'button', class: tabFilter === 'reported' ? 'on' : '', onclick: () => { tabFilter = 'reported'; draw(); }}, `신고·삭제 (${counts.reported})`));

  box.replaceChildren(
    el('div', {class: 'dr-card'},
      hd,
      el('p', {class: 'dr-sub', text: '실사용 영상(또는 상품 사진)에 우리 설명 자막·가격 비교·광고 띠·출처를 입혀 새 양식으로 만들어요'}),
      !data ? el('p', {class: 'dr-sub', text: '불러오는 중…'}) : null,
      el('label', {class: 'dr-lbl'}, '1. 딜 고르기', sel),
      selDeal ? el('div', {class: 'dr-meta', text: `평소가 ${fmtWon(selDeal.regular_price)} → 지금가 ${fmtWon(selDeal.price)} · 최저가 ${fmtWon(selDeal.lowest_price)} · 링크 ${selDeal.link_id}`}) : null,
      el('div', {class: 'dr-lbl'}, '2. 영상 넣기 (선택)', seg, vidPane),
      el('label', {class: 'dr-lbl'}, '3. 출처 (화면 아래 "영상: @원계정" 표시)', creditInput),
      repHit ? el('div', {class: 'dr-warn', text: `⚠ 신고된 출처예요 (${repHit.credit}: ${repHit.reason || '신고/삭제 이력'}) — 이 출처는 다시 쓸 수 없어요`}) : null,
      el('label', {class: 'dr-lbl'}, '4. 우리 설명 자막 (선택 · 2~3줄)', hlInput),
      el('div', {class: 'dr-row'},
        el('button', {
          class: 'dr-btn pr',
          type: 'button',
          disabled: making || uploading || !selDeal || !!urlErr || !!repHit,
          onclick: makeReel,
        }, making ? '만드는 중… (약 10초)' : '만들기'),
        el('button', {class: 'dr-btn', type: 'button', onclick: load}, '새로고침')),
      previewReel ? el('div', {class: 'dr-ok'}, '방금 만든 릴스 미리보기', renderReelCard(previewReel)) : null,
      el('div', {class: 'dr-lbl'}, '릴스 목록', tabs),
      filtered.length ? filtered.map(renderReelCard) : el('p', {class: 'dr-sub', text: '이 칸에 릴스가 없어요'})
    )
  );
}

function mount() {
  const m = D.getElementById('main');
  if (!m) return;
  if (!on()) return;
  if (!box) {
    if (!D.getElementById('dr-css')) D.head.append(el('style', {id: 'dr-css', text: CSS}));
    box = el('section', {id: 'drp', 'aria-label': '릴스 만들기'});
    draw();
  }
  if (m.firstChild !== box) m.prepend(box);
  if (!data || Date.now() - at > 30000) load();
}

function start() {
  const m = D.getElementById('main');
  if (!m) return;
  new MutationObserver(mount).observe(m, {childList: true});
  W.addEventListener('hashchange', mount);
  const rf = D.getElementById('rf');
  if (rf) rf.addEventListener('click', () => { if (on() && !busy) setTimeout(load, 300); });
  mount();
}

W.SBDealReel = {load, mount};
if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', start); else start();
})();
