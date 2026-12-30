/* 딜 탭 '릴스 후보 · 만들기 · 자동 발행' 칸 (주인 12/10 결정 · @oneul_hot_deal).
   app.js 예산 보호를 위해 셸이 defer 로 받고 #/deal 화면에 스스로 붙는다.
   - 사진 릴스 중단(영상만) · 주인 레퍼럴 없으면 차단 · 올리기/DM 완전 자동
   - ② 릴스 후보 카드: 썸네일·조회수·원본 열기·연결 상품·가격·레퍼럴✓ · 저장 영상 공유/바로 올리기→자동 편집·검사·발행
   - ① 완전 자동(합법 무료/공식 영상) 실행 버튼 + 저녁 하루 요약 한 줄
   - 12/23 주인 결정: 받기·편집 뒤 미리보기(영상·캡션·가격 카드) → '발행'을 눌러야 올라감 · '버리기'
     · 신고 릴스는 인스타에서도 지우기(안 되면 빨간 알림 + 게시물 바로 가기) · 인스타 공개 릴스 후보(출처 표시)
     · 한 번 실패한 유튜브 후보도 '서버로 다시 받기' (인스타 받기 실패만 '폰에서 저장')
   - 12/24 주인 결정: 두 형식(한 상품 15~25초 · 3가지 리스트 40~60초) · 오늘 계획 한 줄 · '리스트 릴스 만들기'(뒤에서 돎)
     · 미리보기에 형식·댓글 낱말·가격 확인 시각 (가격 띠 첫 3초·광고 고지 시작·끝은 쇼츠 서버가 그림)
   - 12/25 주인 결정(상품 고르는 새 기준): '새 기준 후보 표'를 먼저 보여 주고 주인이 'OK' 한 후보만 릴스로 만듦
     · 표 = 짜증 하나·후기·3초 효과·판매처·1~7만 원·영상 깨끗함 6칸 (✓ 맞음 · ✗ 아님 · ? 확인) · 이번 주 OK n/3
     · OK 전·기준 밖 후보는 아래 후보 카드에 안 나옴 (서버도 OK 없이는 받기·올리기·공유·리스트를 거절)
   - 12/29 주인 결정('나는 풀자동을 원해 발행까지 전부'): 완전 자동 칸 — 켜짐·꺼짐 · 만들기 줄·만드는 중·올리기 기다림·최근 올림 ·
     '자동 끄기' 단추 하나 · 켜져 있으면 후보 표는 정보로만(OK 단추 없음) · 알림 '내리기' → #/deal/takedown/<id> 한 번 확인 뒤 삭제 처리
   - 글은 textContent 로만 · 바깥 주소 없음 · 입력 16px 이상(iOS 확대 방지). */
'use strict';
(() => {
const D = document, W = window;
const MAX_BYTES = 100 * 1024 * 1024;
const BLOCKED_RE = /^(?:[a-z0-9-]+\.)?(?:tiktok\.com|threads\.net|facebook\.com|fb\.watch|x\.com|twitter\.com)$/i;
const CSS =
  '#drp{margin:0 0 18px}' +
  '#drp .dr-card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;display:grid;gap:12px}' +
  '#drp .dr-hd{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}' +
  '#drp .dr-hd h2{margin:0;font-size:17px}' +
  '#drp .dr-sub{margin:0;font-size:13px;color:var(--sub);line-height:1.45}' +
  '#drp .dr-sum{padding:10px 12px;border-radius:10px;background:rgba(37,99,235,.09);border:1px solid rgba(37,99,235,.25);font-size:13px;font-weight:600;line-height:1.45}' +
  '#drp .dr-lbl{display:grid;gap:5px;font-size:13px;font-weight:600}' +
  '#drp select,#drp input[type=text],#drp textarea{width:100%;box-sizing:border-box;font-size:16px;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--fg)}' +
  '#drp textarea{min-height:68px;resize:vertical;font-family:inherit}' +
  '#drp .dr-seg{display:grid;grid-template-columns:1fr 1fr;gap:6px}' +
  '#drp .dr-seg button{min-height:44px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--fg);font-size:14px;font-weight:600;cursor:pointer}' +
  '#drp .dr-seg button.on{background:var(--ac,#2563eb);color:#fff;border-color:transparent}' +
  '#drp .dr-warn{padding:10px 12px;border-radius:10px;background:rgba(239,68,68,.12);border:1px solid rgba(239,68,68,.45);color:#dc2626;font-size:13px;line-height:1.45}' +
  '#drp .dr-ok{padding:10px 12px;border-radius:10px;background:rgba(16,185,129,.12);border:1px solid rgba(16,185,129,.4);font-size:13px;line-height:1.45}' +
  '#drp .dr-btn{min-height:44px;padding:10px 14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--fg);font-size:14px;font-weight:700;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box}' +
  '#drp .dr-btn.pr{background:var(--ac,#2563eb);color:#fff;border-color:transparent}' +
  '#drp .dr-btn.go{background:#15803d;color:#fff;border-color:transparent}' +
  '#drp .dr-btn.dn{color:#dc2626;border-color:rgba(239,68,68,.45)}' +
  '#drp .dr-btn[disabled]{opacity:.45;cursor:not-allowed}' +
  '#drp .dr-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}' +
  '#drp .dr-tabs{display:flex;gap:6px;flex-wrap:wrap}' +
  '#drp .dr-tabs button{min-height:38px;padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:var(--bg);color:var(--fg);font-size:13px;cursor:pointer}' +
  '#drp .dr-tabs button.on{background:var(--fg);color:var(--bg);border-color:transparent}' +
  '#drp .dr-item{border-top:1px solid var(--line);padding-top:12px;display:grid;gap:8px}' +
  '#drp .dr-cand{border:1px solid var(--line);border-radius:12px;padding:12px;display:grid;gap:8px}' +
  '#drp .dr-cand.wait{background:rgba(127,127,127,.08);border-style:dashed;opacity:.9}' +
  '#drp .dr-chd{display:flex;gap:10px;align-items:flex-start}' +
  '#drp .dr-th{width:72px;height:96px;border-radius:10px;object-fit:cover;background:#111;flex-shrink:0}' +
  '#drp .dr-bdg{display:inline-block;font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(127,127,127,.14)}' +
  '#drp .dr-bdg.ref{background:#dcfce7;color:#166534}' +
  '#drp .dr-bdg.gl{background:#dbeafe;color:#1e40af}' +
  '#drp .dr-bdg.wait{background:rgba(127,127,127,.22);color:var(--sub)}' +
  '#drp .dr-bdg.warn{background:rgba(239,68,68,.16);color:#b91c1c}' +
  '#drp .dr-chk{display:flex;gap:8px;align-items:center;font-size:14px;min-height:36px}' +
  '#drp video{width:100%;max-width:300px;border-radius:12px;background:#000;justify-self:center}' +
  '#drp .dr-meta{font-size:13px;color:var(--sub);line-height:1.45;overflow-wrap:anywhere}' +
  '#drp .dr-file{font-size:15px;padding:8px 0}' +
  '#drp .dr-bdg.ig{background:#fce7f3;color:#9d174d}' +
  '#drp .dr-bdg.yt{background:#fee2e2;color:#991b1b}' +
  '#drp .dr-pv{border:2px solid var(--ac,#2563eb);border-radius:12px;padding:12px;display:grid;gap:10px}' +
  '#drp .dr-cap{white-space:pre-wrap;font-size:13px;line-height:1.5;padding:10px 12px;border-radius:10px;background:rgba(127,127,127,.1);overflow-wrap:anywhere}' +
  '#drp .dr-pc{padding:10px 12px;border-radius:10px;border:1px solid var(--line);display:grid;gap:2px;font-size:13px}' +
  '#drp .dr-pc b{font-size:20px}' +
  '#drp .dr-alarm{padding:12px;border-radius:12px;background:#dc2626;color:#fff;font-size:14px;font-weight:700;line-height:1.5;display:grid;gap:8px}' +
  '#drp .dr-alarm .dr-btn{background:#fff;color:#b91c1c;border-color:transparent}' +
  '#drp .dr-pick{border:2px solid #15803d;border-radius:12px;padding:12px;display:grid;gap:10px}' +
  '#drp .dr-prow{border-top:1px solid var(--line);padding-top:10px;display:grid;gap:6px}' +
  '#drp .dr-pchk{display:grid;grid-template-columns:1fr 1fr;gap:2px 10px;font-size:12px;line-height:1.4}' +
  '#drp .dr-pchk .y{color:#15803d}#drp .dr-pchk .n{color:#b91c1c}#drp .dr-pchk .q{color:var(--sub)}' +
  '#drp .dr-plan{border:1px dashed #15803d;border-radius:10px;padding:10px;display:grid;gap:8px}' +
  '#drp .dr-shots{width:100%;border-collapse:collapse;font-size:12px;line-height:1.4}' +
  '#drp .dr-shots th,#drp .dr-shots td{border-top:1px solid var(--line);padding:4px;text-align:left;vertical-align:top}' +
  '#drp .dr-auto{border:2px solid #7c3aed;border-radius:12px;padding:12px;display:grid;gap:8px}' +
  '#drp .dr-auto.off{border-color:var(--line);opacity:.95}' +
  '#drp .dr-auto ul{margin:0;padding-left:18px;font-size:13px;line-height:1.5}';

let box = null, data = null, at = 0, busy = false, tt = null;
let openMaker = true;
let showDirect = false;
let tabFilter = 'published';
let inputMode = 'file';
let selectedDealId = '';
let uploaded = null;
let videoUrl = '';
let sourceCredit = '';
let highlightsText = '';
let uploading = false, making = false, finding = false, autoRunning = false, publishingId = '', candBusyId = '', discardingId = '';
let listStarting = false, listTimer = null;
let pickBusyId = '';
let planBusyId = '';
let autoBusy = false;
let takedownAsked = '';

function el(t, a, ...kids) {
  const e = D.createElement(t);
  for (const n in a || {}) {
    const v = a[n];
    if (v == null || v === false) continue;
    if (n === 'class') e.className = v;
    else if (n === 'text') e.textContent = v;
    else if (n === 'checked') e.checked = !!v;
    else if (n.startsWith('on')) e.addEventListener(n.slice(2), v);
    else e.setAttribute(n, v === true ? '' : v);
  }
  for (const c of kids.flat(9)) if (c != null && c !== false) e.append(c.nodeType ? c : String(c));
  return e;
}

const on = () => /^#\/deal(\/|$)/.test(location.hash);
const fmtWon = n => (Number(n || 0)).toLocaleString('ko-KR') + '원';
const fmtViews = n => {
  const v = Number(n || 0);
  if (v >= 10000) return (v / 10000).toFixed(v >= 100000 ? 0 : 1) + '만회';
  return v.toLocaleString('ko-KR') + '회';
};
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

async function postJson(path, body) {
  const r = await fetch('/dashboard/api/dealreel/' + path, {
    method: 'POST',
    credentials: 'same-origin',
    headers: {'Content-Type': 'application/json', 'X-Dash-Token': csrf()},
    body: JSON.stringify(body || {}),
  });
  const d = await r.json().catch(() => ({}));
  return {s: r.status, d};
}

async function uploadRawVideo(file) {
  if (file.size > MAX_BYTES) return {ok: false, text: '영상 파일이 100MB 를 넘어요'};
  const low = (file.name || '').toLowerCase();
  if (!low.endsWith('.mp4') && !low.endsWith('.mov') && !low.endsWith('.m4v') && file.type !== 'video/mp4' && file.type !== 'video/quicktime') {
    return {ok: false, text: 'mp4 또는 mov 영상 파일만 올릴 수 있어요'};
  }
  const r = await fetch('/dashboard/api/dealreel/upload', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'X-Dash-Token': csrf(),
      'X-File-Name': encodeURIComponent(file.name || 'clip.mp4'),
      'Content-Type': file.type || 'video/mp4',
    },
    body: file,
  });
  const d = await r.json().catch(() => ({}));
  return r.status === 200 && d.ok ? d : {ok: false, text: d.text || '영상 올리기에 실패했어요'};
}

async function load() {
  if (busy) return;
  busy = true;
  try {
    const r = await fetch('/dashboard/api/dealreel/state', {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}});
    if (r.status === 200) {
      data = await r.json();
      at = Date.now();
      if (!selectedDealId && data.deals && data.deals.length) {
        const refDeal = data.deals.find(x => x.has_referral) || data.deals[0];
        if (refDeal) selectedDealId = refDeal.deal_id;
      }
    } else if (r.status === 401) {
      toast('다시 로그인해 주세요');
    }
  } catch (e) { /* 다음 새로고침 때 다시 */ }
  busy = false;
  if (data) setTimeout(takedownFromHash, 0);
  // 리스트 릴스를 뒤에서 만드는 동안만 12초마다 다시 읽는다 (끝나면 미리보기에 뜸)
  if (listTimer) { clearTimeout(listTimer); listTimer = null; }
  if (data && data.list_job && data.list_job.state === 'running' && box && box.isConnected) listTimer = setTimeout(load, 12000);
  draw();
}

async function makeList() {
  const plan = (data && data.format_plan) || {};
  if (listStarting || !plan.list_ready) return;
  listStarting = true;
  draw();
  try {
    const {d} = await postJson('list_make', {candidate_ids: plan.candidate_ids || []});
    toast(d.text || '리스트 릴스를 만들지 못했어요');
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  listStarting = false;
  draw();
}

function formatFindResult(d) {
  if (!d) return '';
  if (d.summary_text) return d.summary_text;
  if (d.text) return d.text;
  const r = d.drop_reasons || {};
  const map = [['no_video', '영상 없음'], ['compilation', '모음 영상'], ['budget', '예산'], ['zero', '0건'], ['price', '가격'], ['referral', '레퍼럴'], ['mismatch', '불일치']];
  const parts = map.filter(([k]) => Number(r[k] || 0) > 0).map(([k, lbl]) => `${lbl} ${r[k]}`);
  const head = [`추가 ${d.added || 0}개`];
  if (d.waiting) head.push(`대기 ${d.waiting}개`);
  if (parts.length) head.push(`사유(${parts.join(' · ')})`);
  else if (d.dropped_no_referral) head.push(`제외 ${d.dropped_no_referral}개`);
  return head.join(' · ');
}

async function findCandidates() {
  if (finding) return;
  finding = true;
  draw();
  try {
    const {s, d} = await postJson('find', {});
    if (s === 200 && d.ok) {
      toast('후보 찾기: ' + formatFindResult(d));
      await load();
    } else {
      toast(d.text || '후보를 찾지 못했어요');
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  finding = false;
  draw();
}

async function runAutoLegal() {
  if (autoRunning) return;
  autoRunning = true;
  draw();
  try {
    const {s, d} = await postJson('auto_run', {});
    if (s === 200 && d.published) {
      toast('완전 자동 릴스를 올리고 댓글→DM 을 켰어요');
      await load();
    } else if (s === 200 && d.preview) {
      toast('편집까지 끝났어요 — 미리보기에서 확인하고 "발행"을 눌러 주세요');
      await load();
    } else {
      toast(d.reason || d.text || '퀄리티 기준을 넘는 합법 영상이 없어 올리지 않았어요');
    }
  } catch (e) {
    toast('연결을 확인해 주세요');
  }
  autoRunning = false;
  draw();
}

async function openCandidateSource(c) {
  postJson('candidate_open', {candidate_id: c.id}).catch(() => {});
  toast('영상 저장 뒤 "공유 → Deren" 하시면 이 후보에 자동 연결돼요');
}

async function fetchCandidate(c) {
  if (!c || candBusyId) return;
  candBusyId = c.id;
  draw();
  try {
    toast('쇼츠 서버에서 영상을 받아 편집·검사하는 중…');
    const {s, d} = await postJson('candidate_fetch', {candidate_id: c.id, auto_publish: false});
    if (s === 200 && d.preview) {
      toast('받기·편집 끝 — 미리보기에서 확인하고 "발행"을 눌러 주세요');
      await load();
    } else if (s === 200 && d.published) {
      toast('자동 받기·검사 통과 → 바로 발행하고 댓글→DM 을 켰어요!');
      await load();
    } else {
      toast(d.text || '받기 실패 — 다시 받거나 저장한 영상을 올려 주세요');
      await load();
    }
  } catch (e) {
    toast('쇼츠 서버와 연결하지 못했어요');
  }
  candBusyId = '';
  draw();
}

async function retryCandidate(c) {
  if (!c || candBusyId) return;
  try {
    const {s, d} = await postJson('candidate_retry', {candidate_id: c.id});
    toast(s === 200 && d.ok ? '실패 표시를 지웠어요 — 다시 받을 수 있어요' : (d.text || '되돌리지 못했어요'));
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
}

async function discardReel(r) {
  if (!r || discardingId || publishingId) return;
  if (!W.confirm('이 미리보기를 버릴까요? (올리지 않아요 · 후보는 다시 받을 수 있어요)')) return;
  discardingId = r.id;
  draw();
  try {
    const {s, d} = await postJson('discard', {reel_id: r.id});
    toast(s === 200 && d.ok ? '미리보기를 버렸어요 (올리지 않음)' : (d.text || '버리지 못했어요'));
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  discardingId = '';
  draw();
}

async function takedownDone(t) {
  if (!W.confirm('인스타 앱에서 이 릴스를 지우셨나요?')) return;
  try {
    const {s, d} = await postJson('takedown_done', {reel_id: t.reel_id});
    toast(s === 200 && d.ok ? '확인했어요 — 알림을 내렸어요' : (d.text || '처리하지 못했어요'));
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
}

async function handleCandidateFile(c, ev) {
  const f = ev.target.files && ev.target.files[0];
  ev.target.value = '';
  if (!f || candBusyId) return;
  candBusyId = c.id;
  draw();
  try {
    toast('영상 올리는 중…');
    const up = await uploadRawVideo(f);
    if (!up.ok) {
      toast(up.text);
    } else {
      toast('편집하는 중…');
      const {s, d} = await postJson('candidate_upload', {candidate_id: c.id, upload_id: up.upload_id});
      if (s === 200 && d.preview) {
        toast('편집 끝 — 미리보기에서 확인하고 "발행"을 눌러 주세요');
        await load();
      } else if (s === 200 && d.published) {
        toast('자동 검사 통과 → 바로 발행하고 댓글→DM 을 켰어요!');
        await load();
      } else {
        toast(d.text || '자동 검사에서 막혀 발행하지 않았어요');
        await load();
      }
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  candBusyId = '';
  draw();
}

async function skipCandidate(cid) {
  const {s} = await postJson('candidate_skip', {candidate_id: cid});
  if (s === 200) await load();
}

async function handleFilePick(ev) {
  const f = ev.target.files && ev.target.files[0];
  if (!f) return;
  uploading = true;
  uploaded = null;
  draw();
  try {
    const res = await uploadRawVideo(f);
    if (res.ok) {
      uploaded = res;
      toast('영상을 올렸어요 — 출처 적고 "편집 → 미리보기"를 눌러 주세요');
    } else {
      toast(res.text);
      ev.target.value = '';
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  uploading = false;
  draw();
}

async function makeReel() {
  if (making) return;
  if (!selectedDealId) return toast('레퍼럴이 있는 상품을 먼저 골라 주세요');
  const hasVid = (inputMode === 'file' && uploaded) || (inputMode === 'url' && videoUrl.trim());
  if (!hasVid) return toast('사진 릴스는 중단했어요 — 영상 파일이나 공개 영상 주소를 넣어 주세요');
  if (inputMode === 'url' && videoUrl.trim()) {
    const msg = checkBlockedUrl(videoUrl);
    if (msg) return toast(msg);
  }
  if (!sourceCredit.trim()) return toast('출처(@원계정)를 꼭 적어 주세요');
  const rep = reportedHit(sourceCredit);
  if (rep) return toast(`신고된 출처(${sourceCredit})는 다시 쓸 수 없어요`);

  making = true;
  draw();
  try {
    const {s, d} = await postJson('make', {
      deal_id: selectedDealId,
      upload_id: inputMode === 'file' && uploaded ? uploaded.upload_id : '',
      video_url: inputMode === 'url' ? videoUrl.trim() : '',
      source_credit: sourceCredit.trim(),
      highlights: highlightsText.split(/\r?\n/).map(x => x.trim()).filter(Boolean).slice(0, 3),
      auto_publish: false,
    });
    if (s === 200 && d.ok) {
      uploaded = null;
      toast(d.published ? '자동 검사 통과 → 바로 발행하고 댓글→DM 을 켰어요!' : '편집 끝 — 미리보기에서 확인하고 "발행"을 눌러 주세요');
      if (d.published) tabFilter = 'published';
      await load();
    } else {
      toast(d.text || '릴스 만들기/자동 검사에 실패했어요');
    }
  } catch (e) {
    toast('쇼츠 서버와 연결하지 못했어요');
  }
  making = false;
  draw();
}

async function publishReel(reelId) {
  if (publishingId) return;
  publishingId = reelId;
  draw();
  try {
    const {s, d} = await postJson('publish', {reel_id: reelId});
    if (s === 200 && d.ok) {
      toast('자동 검사 통과 → 올렸어요 · 댓글→DM 자동 답장도 켰어요');
      tabFilter = 'published';
      await load();
    } else {
      // 하루 상한(daily_cap)·가격 바뀜·번호 못 받음(published_unconfirmed) 등은 서버 글 그대로
      toast(d.text || '자동 검사에서 막혀 올리지 않았어요');
      if (d.code === 'published_unconfirmed') tabFilter = 'published';
      await load();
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
    const {s, d} = await postJson('status', {reel_id: reel.id, status: newStatus, reason: reason || ''});
    if (s === 200 && d.ok) {
      const td = d.takedown || null;
      const tdTxt = !td ? '' : (td.state === 'api_deleted' ? ' · 인스타에서도 지웠어요' : ' · 인스타에서는 직접 지워 주세요 (위 빨간 알림)');
      toast((d.blocked_credit ? `${label} 처리 · 출처(${d.blocked_credit}) 재사용 차단됨` : `${label} 처리했어요`) + tdTxt);
      await load();
    } else {
      toast(d.text || '상태를 바꾸지 못했어요');
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
}

function candThumbSrc(c) {
  if (!c || c.platform === 'instagram') return '';
  if (c.thumb_proxy_url && String(c.thumb_proxy_url).startsWith('/')) return String(c.thumb_proxy_url);
  const vid = String(c.video_id || '').trim();
  if (/^[A-Za-z0-9_-]{6,20}$/.test(vid)) return `/dashboard/api/dealreel/thumb?vid=${encodeURIComponent(vid)}`;
  const u = String(c.thumbnail_url || '').trim();
  return (u.startsWith('/') || u.startsWith('data:')) ? u : '';
}

function renderCandidateCard(c) {
  const isWaiting = c.status === 'waiting';
  const deal = c.deal || {};
  const isBusy = candBusyId === c.id;
  const fid = 'dr-cf-' + c.id;
  const thumbSrc = candThumbSrc(c);
  if (isWaiting) {
    return el('div', {class: 'dr-cand wait', 'data-cid': c.id, 'data-status': 'waiting'},
      el('div', {class: 'dr-chd'},
        thumbSrc ? el('img', {class: 'dr-th', src: thumbSrc, alt: '후보 썸네일', loading: 'lazy'}) : null,
        el('div', {style: 'flex:1;min-width:0;display:grid;gap:4px'},
          el('div', {class: 'dr-row'},
            el('span', {class: 'dr-bdg' + (c.region === 'global' ? ' gl' : ''), text: c.region === 'global' ? '해외 바이럴' : '국내 인기'}),
            el('span', {class: 'dr-bdg', text: `점수 ${Math.round(c.score || 0)}`}),
            el('span', {class: 'dr-bdg wait', text: '검색 차례 기다림'}),
          ),
          el('strong', {text: c.title || c.id}),
          el('div', {class: 'dr-meta', text: `조회수 ${fmtViews(c.views)} · ${c.source_credit || c.channel_title || ''}`}),
          el('div', {class: 'dr-meta', text: '검색 차례 기다림 — 쿠팡 검색 몫이 비면 자동으로 상품을 연결해요'}),
        ),
      ),
      el('div', {class: 'dr-row'},
        c.source_url ? el('a', {
          class: 'dr-btn',
          href: c.source_url,
          target: '_blank',
          rel: 'noopener noreferrer',
          onclick: () => openCandidateSource(c),
        }, '원본 열기') : null,
        el('button', {
          class: 'dr-btn',
          type: 'button',
          disabled: !!candBusyId,
          onclick: () => skipCandidate(c.id),
        }, '건너뛰기'),
      ),
    );
  }
  // 12/23: '폰에서 저장'은 서버가 표시한 것(manual_upload_needed)이나 인스타 받기 실패일 때만 — 유튜브 실패 문구에 같은 말이 있어도 단추를 숨기지 않음
  const isIg = c.platform === 'instagram';
  const isFailed = c.status === 'failed';
  // 인스타 후보는 한 번 실패하면(까닭 무관) 서버로 다시 받지 않는다 — '서버로 받기'·'실패 표시 지우기' 단추 없음 (주인 12/23)
  const needManual = !!(c.manual_upload_needed || (isIg && isFailed) || (c.note && String(c.note).includes('받기 실패(인스타)')));
  const noteText = c.note || (needManual ? '받기 실패(인스타) — 폰에서 저장해 직접 올리기' : '');
  const noteWarn = isFailed || needManual;
  const fi = el('input', {
    id: fid,
    type: 'file',
    accept: 'video/mp4,video/quicktime,.mp4,.mov',
    style: 'display:none',
    onchange: ev => handleCandidateFile(c, ev),
  });
  return el('div', {class: 'dr-cand', 'data-cid': c.id},
    el('div', {class: 'dr-chd'},
      thumbSrc ? el('img', {class: 'dr-th', src: thumbSrc, alt: '후보 썸네일', loading: 'lazy'}) : null,
      el('div', {style: 'flex:1;min-width:0;display:grid;gap:4px'},
        el('div', {class: 'dr-row'},
          el('span', {class: 'dr-bdg ' + (isIg ? 'ig' : 'yt'), text: isIg ? '인스타 릴스' : '유튜브 쇼츠'}),
          isIg ? null : el('span', {class: 'dr-bdg' + (c.region === 'global' ? ' gl' : ''), text: c.region === 'global' ? '해외 바이럴' : '국내 인기'}),
          isIg ? null : el('span', {class: 'dr-bdg', text: `점수 ${Math.round(c.score || 0)}`}),
          el('span', {class: 'dr-bdg ref', text: '레퍼럴 ✓'}),
          needManual ? el('span', {class: 'dr-bdg warn', text: '폰에서 저장해 직접 올리기'}) : null,
        ),
        el('strong', {text: c.title || c.id}),
        el('div', {class: 'dr-meta', text: isIg ? `출처 ${c.source_credit || c.channel_title || ''}` : `조회수 ${fmtViews(c.views)} · ${c.source_credit || c.channel_title || ''}`}),
        el('div', {class: 'dr-meta', text: `연결 상품: [${deal.mall || ''}] ${deal.title || ''} · ${fmtWon(deal.price)}`}),
      ),
    ),
    noteText ? el('div', {class: noteWarn ? 'dr-warn' : 'dr-meta', text: noteText}) : null,
    fi,
    el('div', {class: 'dr-row'},
      c.source_url ? el('a', {
        class: 'dr-btn',
        href: c.source_url,
        target: '_blank',
        rel: 'noopener noreferrer',
        onclick: () => openCandidateSource(c),
      }, '원본 열기') : null,
      (c.source_url && !needManual) ? el('button', {
        class: 'dr-btn pr',
        type: 'button',
        disabled: !!candBusyId,
        onclick: () => fetchCandidate(c),
      }, isBusy ? '받기·편집 중…' : (isFailed ? '서버로 다시 받기' : '서버로 받기')) : null,
      el('button', {
        class: 'dr-btn go',
        type: 'button',
        disabled: !!candBusyId,
        onclick: () => fi.click(),
      }, isBusy ? '편집 중…' : '저장 영상 올리기 (미리보기)'),
      (isFailed && !needManual) ? el('button', {
        class: 'dr-btn',
        type: 'button',
        disabled: !!candBusyId,
        onclick: () => retryCandidate(c),
      }, '실패 표시 지우기') : null,
      el('button', {
        class: 'dr-btn',
        type: 'button',
        disabled: !!candBusyId,
        onclick: () => skipCandidate(c.id),
      }, '건너뛰기'),
    ),
  );
}

async function pickAct(kind, cid) {
  if (pickBusyId) return;
  pickBusyId = cid;
  draw();
  try {
    const {s, d} = await postJson(kind === 'ok' ? 'pick_approve' : 'pick_skip', {candidate_id: cid});
    toast(s === 200 && d.ok ? (d.text || (kind === 'ok' ? 'OK 했어요' : '표에서 뺐어요')) : (d.text || '바꾸지 못했어요'));
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  pickBusyId = '';
  draw();
}

// 12/28 시험안 장면표 (벤치마크 ig_shopping_reels_bench_1228) — OK 한 후보 밑에, 만들기 전에 주인이 먼저 봄
async function planAct(kind, cid, extra) {
  if (planBusyId) return;
  planBusyId = cid;
  draw();
  try {
    const {s, d} = await postJson(kind === 'request' ? 'plan_request' : 'plan_rewrite', Object.assign({candidate_id: cid}, extra || {}));
    toast(s === 200 && d.ok ? (d.text || '바꿨어요') : (d.text || '바꾸지 못했어요'));
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  planBusyId = '';
  draw();
}

function clipText(c) {
  if (!c) return '— (우리 카드)';
  return (c.start == null ? '' : `${c.start}~${c.end}초 · `) + (c.note || '');
}

function renderPlan(p, cid) {
  if (!p) return null;
  const req = p.state === 'requested';
  const busy = planBusyId === cid;
  const probs = Array.isArray(p.problems) ? p.problems : [];
  return el('div', {class: 'dr-plan', 'data-plan': cid},
    el('div', {class: 'dr-row'},
      el('span', {class: 'dr-bdg' + (req ? ' ref' : ' wait'), text: req ? '제작 부탁함' : '시험안 장면표'}),
      el('strong', {text: `${p.format_label || ''} · ${p.duration_sec || 0}초`})),
    el('div', {class: 'dr-meta', text: `${p.format_why || ''} · 위쪽 '${p.overlay_top || '광고'}' 띠 · ${p.audio || ''}`}),
    (p.products && p.products.length > 1) ? el('div', {class: 'dr-meta', text: p.products.map((x, i) => `${i + 1}. ${x}`).join(' / ')}) : null,
    el('table', {class: 'dr-shots'},
      el('tr', {}, el('th', {text: '시간'}), el('th', {text: '장면 · 원본 구간'}), el('th', {text: '화면 글'})),
      (p.shots || []).map(sh => el('tr', {},
        el('td', {text: sh.range || ''}),
        el('td', {text: `${sh.scene || ''} — ${clipText(sh.clip)}`}),
        el('td', {text: (sh.text || []).join(' / ')})))),
    el('div', {class: 'dr-meta', text: `소리: ${p.audio || ''} · ${p.overlay_bottom || ''}`}),
    (p.sources && p.sources.length) ? el('div', {class: 'dr-meta', text: '원본 채널: ' + p.sources.join(' / ')}) : null,
    el('div', {class: 'dr-cap', text: (p.caption || []).join('\n')}),
    el('div', {class: 'dr-cap', text: 'DM 초안 (링크는 보낼 때 자동으로 들어가요)\n' + (p.dm_text || '')}),
    probs.length ? el('div', {class: 'dr-warn', text: '장면표 검사: ' + probs.join(' · ')}) : null,
    req && p.board_line ? el('div', {class: 'dr-meta', text: '보드 줄: ' + p.board_line}) : null,
    el('div', {class: 'dr-meta', text: p.note || ''}),
    el('div', {class: 'dr-row'},
      req ? null : el('button', {class: 'dr-btn go', type: 'button', disabled: !!planBusyId, onclick: () => planAct('request', cid)}, busy ? '적는 중…' : '이대로 제작 부탁'),
      el('button', {class: 'dr-btn', type: 'button', disabled: !!planBusyId, onclick: () => planAct('rewrite', cid)}, busy ? '쓰는 중…' : '다시 쓰기'),
      p.format === 'pack3' ? el('button', {class: 'dr-btn', type: 'button', disabled: !!planBusyId, onclick: () => planAct('rewrite', cid, {format: 'single'})}, '한 상품 틀로') : null,
      (p.want === 'single') ? el('button', {class: 'dr-btn', type: 'button', disabled: !!planBusyId, onclick: () => planAct('rewrite', cid, {format: 'auto'})}, '틀 다시 고르기') : null,
    ),
  );
}

// 12/29 완전 자동 — 끄기 스위치 하나
async function autoSwitch(turnOn) {
  if (autoBusy) return;
  if (!turnOn && !W.confirm('완전 자동을 끌까요? 끄면 미리보기는 다시 "발행"을 눌러야 올라가요')) return;
  autoBusy = true;
  draw();
  try {
    const {s, d} = await postJson('auto_switch', {on: !!turnOn});
    toast(s === 200 && d.ok ? (d.text || (turnOn ? '켰어요' : '껐어요')) : (d.text || '바꾸지 못했어요'));
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  autoBusy = false;
  draw();
}

// 주인 12/30 계정 보호 — 인스타 저작권·커뮤니티 경고를 받으면 '경고 받음' 한 번 → 자동 발행 멈춤 (서버 kv · 주인만 지움)
async function strikeAct(action) {
  if (autoBusy) return;
  const ask = action === 'clear'
    ? '인스타 경고 기록을 지울까요? (경고가 풀렸을 때만 — 지우면 자동 발행 멈춤 하나가 풀려요)'
    : '인스타에서 저작권·커뮤니티 경고를 받았나요? 기록하면 자동 발행을 멈춰요 (미리보기는 그대로)';
  if (!W.confirm(ask)) return;
  autoBusy = true;
  draw();
  try {
    const {s, d} = await postJson('strike', {action, kind: 'other'});
    toast(s === 200 && d.ok ? (d.text || '바꿨어요') : (d.text || '바꾸지 못했어요'));
    await load();
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  autoBusy = false;
  draw();
}

// 알림 '내리기' → #/deal/takedown/<릴스 번호> : 한 번 확인 뒤 기존 '삭제됨' 처리 (댓글DM 끔 · 출처 제외 · 인스타 지우기 시도)
async function takedownFromHash() {
  const m = /^#\/deal\/takedown\/(rl_[a-z0-9]{8,32})$/.exec(location.hash || '');
  if (!m || takedownAsked === m[1]) return;
  takedownAsked = m[1];
  const rid = m[1];
  const reel = ((data && data.reels) || []).find(r => r.id === rid);
  const title = reel ? ((reel.deal || {}).title || rid) : rid;
  if (!W.confirm(`이 릴스를 내릴까요?\n${title}\n(댓글DM 끄기 · 이 영상 출처 다시 안 씀 · 인스타에서 지우기 시도)`)) { location.hash = '#/deal'; return; }
  try {
    const {s, d} = await postJson('status', {reel_id: rid, status: 'deleted', reason: '주인 내리기 (자동 발행 알림)'});
    if (s === 200 && d.ok) {
      const td = d.takedown || null;
      toast('내렸어요' + (!td ? '' : (td.state === 'api_deleted' ? ' · 인스타에서도 지웠어요' : ' · 인스타에서는 직접 지워 주세요 (위 빨간 알림)')));
    } else {
      toast(d.text || '내리지 못했어요');
    }
  } catch (e) {
    toast('인터넷 연결을 확인해 주세요');
  }
  location.hash = '#/deal';
  await load();
}

function renderAuto(a) {
  if (!a) return null;
  const job = a.job || {};
  const fmtAt = t => String(t || '').slice(5, 16).replace('T', ' ');
  const lines = [];
  if (job.text) lines.push(el('div', {class: job.state === 'rendering' || job.state === 'publishing' ? 'dr-ok' : 'dr-meta', text: '지금: ' + job.text}));
  const q = a.queue || [], rd = a.ready || [], pub = a.published || [];
  return el('div', {class: 'dr-auto' + (a.on ? '' : ' off'), 'data-auto': a.on ? 'on' : 'off'},
    el('div', {class: 'dr-row'},
      el('span', {class: 'dr-bdg' + (a.on ? ' ref' : ' warn'), text: a.on ? '완전 자동 켜짐' : '완전 자동 꺼짐'}),
      a.on ? el('button', {class: 'dr-btn dn', type: 'button', disabled: autoBusy, onclick: () => autoSwitch(false)}, autoBusy ? '바꾸는 중…' : '자동 끄기')
        : (a.cfg_enabled ? el('button', {class: 'dr-btn go', type: 'button', disabled: autoBusy, onclick: () => autoSwitch(true)}, autoBusy ? '바꾸는 중…' : '자동 다시 켜기') : null)),
    el('div', {class: 'dr-meta', text: String(a.text || '')}),
    // 주인 12/30 — 새 틀 전까지 자동 발행 멈춤 (서버 코드 상수 · 후보 찾기·미리보기는 그대로)
    a.publish_paused ? el('div', {class: 'dr-warn dr-pub-paused', text: '⏸ ' + String(a.paused_text || '자동 발행 멈춤(주인 12/30)')}) : null,
    // 주인 12/30 계정 보호 — 인스타 경고 기록 (한 번이라도 있으면 자동 발행 멈춤)
    a.strike ? el('div', {class: 'dr-warn dr-strike', text: String(a.strike_text || '⛔ 인스타 경고 기록됨 — 자동 발행 멈춤')}) : null,
    el('div', {class: 'dr-row'},
      a.strike ? el('button', {class: 'dr-btn', type: 'button', disabled: autoBusy, onclick: () => strikeAct('clear')}, '경고 기록 지우기')
        : el('button', {class: 'dr-btn dn', type: 'button', disabled: autoBusy, onclick: () => strikeAct('record')}, '인스타 경고 받음')),
    lines,
    a.on ? el('div', {class: 'dr-meta', text: `다음 찾기 ${a.next_find || '-'} · 오늘 자동 OK ${(a.today || {}).approved || 0}/${(a.today || {}).max || 0} · 제작 시도 ${(a.today || {}).attempts || 0}/${(a.today || {}).attempts_max || 0} · 이번 주 ${(a.week || {}).used || 0}/${(a.week || {}).cap || 0} · 유튜브 몫 ${(a.today || {}).yt_units || 0}/${(a.today || {}).yt_cap || 0}`}) : null,
    q.length ? el('div', {class: 'dr-lbl'}, `만들기 줄 (${q.length})`, el('ul', {}, q.map(x => el('li', {text: `${x.title} · ${fmtWon(x.price)}${x.status === 'preview' ? ' — 만들어짐, 올리기 기다림' : ''}`})))) : null,
    // 12/29 쇼츠 총괄 6 약속: 쇼츠 판정 auto_publish_ok === true 일 때만 자동 발행 — 칸이 없으면 '쇼츠 약속 기다림'
    (a.contract && a.contract.state === 'waiting') ? el('div', {class: 'dr-warn dr-wait-contract', text: '⏳ ' + String(a.contract.text || '쇼츠 서버 약속 칸 기다림')})
      : (a.contract && a.contract.text ? el('div', {class: 'dr-meta', text: String(a.contract.text)}) : null),
    rd.length ? el('div', {class: 'dr-lbl'}, `올리기 기다림 (${rd.length})`, el('ul', {}, rd.map(x => el('li', {text: x.paused ? `${x.title} — 자동 발행 멈춤(주인 12/30), 올리려면 "발행"` : `${x.title}${x.wait_contract ? ' — 쇼츠 약속 칸 기다림 (직접 올리려면 "발행")' : ''}${x.blocked ? ' — 자동 발행 막힘: ' + x.blocked : (x.wait_day ? ' — 하루 상한, 내일 올림' : (x.next_at ? ' — 잠시 뒤 다시' : ' — 검사 뒤 곧 올림'))}`})))) : null,
    pub.length ? el('div', {class: 'dr-lbl'}, '최근 자동으로 올린 것', el('ul', {}, pub.map(x => el('li', {},
      `${fmtAt(x.published_at)} ${x.title} `,
      x.permalink ? el('a', {href: x.permalink, target: '_blank', rel: 'noopener noreferrer'}, '보기') : null)))) : null,
    a.week_line ? el('div', {class: 'dr-meta', text: a.week_line}) : null,
    (a.score_dist && a.score_dist.text) ? el('div', {class: 'dr-meta', text: a.score_dist.text}) : null,
    (a.log && a.log.length) ? el('details', {}, el('summary', {class: 'dr-meta', text: '자동 기록'}),
      el('ul', {}, a.log.map(x => el('li', {text: `${fmtAt(x.at)} ${x.text}`})))) : null,
  );
}

const PICK_CHECKS = [['problem', '① 짜증 하나'], ['verified', '② 후기·평점'], ['wow', '③ 3초 효과'], ['trust', '④ 판매처'], ['price', '④ 가격'], ['video', '⑥ 영상'], ['source', '⑥ 출처 채널'], ['fresh', '큰 계정 최근']];

function pickFacts(f) {
  f = f || {};
  const rv = f.review_count == null ? '후기 수 모름' : `후기 ${Number(f.review_count).toLocaleString('ko-KR')}개`;
  const rt = f.rating == null ? '평점 모름' : `평점 ${Number(f.rating).toFixed(1)}`;
  return [rv, rt, f.brand ? `브랜드 ${f.brand}` : '브랜드 모름', f.is_rocket ? '로켓배송' : ''].filter(Boolean).join(' · ');
}

function renderPickTable(pt) {
  if (!pt) return null;
  const rows = pt.rows || [];
  const capFull = !!pt.cap_full;
  const autoOn = !!pt.auto_on;  // 12/29 완전 자동: 표는 정보로만 (서버가 골라 OK)
  return el('div', {class: 'dr-pick'},
    el('strong', {text: '★ ' + String(pt.text || '새 기준 후보 표')}),
    el('div', {class: 'dr-meta', text: (pt.criteria || []).join(' · ')}),
    pt.criteria_1230 ? el('div', {class: 'dr-meta', text: String(pt.criteria_1230)}) : null,
    capFull ? el('div', {class: 'dr-warn', text: `이번 주 OK ${pt.approved_week}/${pt.cap} — 다음 주(월요일)부터 다시 OK 할 수 있어요`}) : null,
    rows.length ? rows.map(r => {
      const ok = r.state === 'approved';
      const chk = r.checks || {};
      return el('div', {class: 'dr-prow', 'data-pick': r.id},
        el('div', {class: 'dr-row'},
          el('span', {class: 'dr-bdg' + (ok ? ' ref' : ''), text: ok ? 'OK ✓' : '주인 OK 전'}),
          el('span', {class: 'dr-bdg', text: `기준 ${Math.round(r.score || 0)}`}),
          el('span', {class: 'dr-bdg ' + (r.platform === 'instagram' ? 'ig' : 'yt'), text: r.platform === 'instagram' ? '인스타' : '유튜브'}),
        ),
        el('strong', {text: `[${r.mall || ''}] ${r.product || ''} · ${fmtWon(r.price)}`}),
        el('div', {class: 'dr-meta dr-pfacts', text: pickFacts(r.facts)}),
        el('div', {class: 'dr-meta', text: `영상: ${r.video_title || ''} · ${r.source_credit || ''}${r.channel_text ? ` (${r.channel_text})` : ''}`}),
        el('div', {class: 'dr-pchk'}, PICK_CHECKS.map(([k, lbl]) => {
          const c = chk[k] || {};
          const cls = c.ok === true ? 'y' : (c.ok === false ? 'n' : 'q');
          const mark = c.ok === true ? '✓' : (c.ok === false ? '✗' : '?');
          return el('span', {class: cls, text: `${mark} ${lbl}: ${c.text || ''}`});
        })),
        // 12/30 — 영상 속 물건 = 연결 상품 근거 · 앞 3초 '불편→해결' · 같은 출처 계정 되풀이
        r.match ? el('div', {class: 'dr-meta dr-pmatch', text: `${r.match.ok === true ? '✓' : (r.match.ok === false ? '✗' : '?')} 영상 물건 = 상품: ${r.match.text || ''}`}) : null,
        r.hook ? el('div', {class: 'dr-meta dr-phook', text: `${r.hook.ok === true ? '✓' : '?'} 앞 3초 불편→해결: ${r.hook.text || ''}`}) : null,
        r.repeat_block ? el('div', {class: 'dr-warn', text: r.repeat_block}) : null,
        (r.flags && r.flags.length) ? el('div', {class: 'dr-meta', text: '참고: ' + r.flags.join(' · ')}) : null,
        ok ? renderPlan(r.plan, r.id) : null,
        el('div', {class: 'dr-row'},
          r.source_url ? el('a', {class: 'dr-btn', href: r.source_url, target: '_blank', rel: 'noopener noreferrer'}, '원본 열기') : null,
          autoOn ? el('span', {class: 'dr-meta', text: ok ? '완전 자동 OK — 서버가 만들고 검사 뒤 올려요' : '완전 자동 — 정보만 (서버가 기준 통과 후보를 골라요)'})
          : ok ? el('span', {class: 'dr-meta', text: "아래 후보 카드에서 '서버로 받기' 또는 '저장 영상 올리기'"})
            : el('button', {class: 'dr-btn go', type: 'button', disabled: !!pickBusyId || capFull, onclick: () => pickAct('ok', r.id)}, pickBusyId === r.id ? '바꾸는 중…' : 'OK (릴스 만들기 허락)'),
          (ok || autoOn) ? null : el('button', {class: 'dr-btn', type: 'button', disabled: !!pickBusyId, onclick: () => pickAct('skip', r.id)}, '빼기'),
        ),
      );
    }) : el('p', {class: 'dr-sub', text: autoOn ? '새 기준을 넘은 후보가 아직 없어요 — 완전 자동이 정해진 시각에 다시 찾아요' : '새 기준을 넘은 후보가 아직 없어요 — "후보 새로 찾기"를 눌러 주세요'}),
    pt.excluded_n ? el('div', {class: 'dr-meta', text: `기준 밖이라 뺀 후보 ${pt.excluded_n}개 (${pt.excluded_text || ''})`}) : null,
  );
}

function renderPreviewCard(r) {
  const deal = r.deal || {};
  const isPub = publishingId === r.id;
  const isDis = discardingId === r.id;
  const probs = Array.isArray(r.qc_problems) ? r.qc_problems : [];
  const src = (r.preview_url && String(r.preview_url).startsWith('/')) ? String(r.preview_url) : '';
  const isList = r.reel_format === 'list';
  const items = isList && Array.isArray(r.items) ? r.items : [];
  const fmtTxt = isList ? '3가지 리스트 (40~60초)' : (r.reel_format === 'single' ? '한 상품 (15~25초)' : '옛 틀');
  const kwTxt = `댓글 낱말 '${r.comment_keyword || '링크'}'${(r.comment_keyword && r.comment_keyword !== '링크') ? " (‘링크’도 받음)" : ''}`;
  const age = Number(r.price_check_age_h || 0);
  const bgTxt = r.card_bg_applied === true ? '상품 사진 배경(선명하게)'
    : (r.card_bg_requested ? '상품 사진 배경 부탁함 (영상에서 확인)' : '단색 배경');
  return el('div', {class: 'dr-pv', 'data-rid': r.id, 'data-status': r.status},
    el('div', {class: 'dr-row'},
      el('span', {class: 'dr-bdg wait', text: '미리보기 · 아직 안 올림'}),
      el('strong', {text: (isList && r.list_title) || deal.title || r.id})),
    el('div', {class: 'dr-meta dr-fmt', text: `${fmtTxt} · ${kwTxt}`}),
    age >= 24 ? el('div', {class: 'dr-warn dr-age', text: `가격을 본 지 ${age}시간 됐어요 — 지금 가격이 같은지 보고 발행해 주세요 (영상·캡션에 확인 시각이 적혀 있어요)`}) : null,
    items.length ? el('div', {class: 'dr-meta', text: items.map((p, i) => `${i + 1}. ${(p.deal || {}).title || ''} ${fmtWon((p.deal || {}).price)} (영상: ${p.source_credit || ''})`).join(' / ')}) : null,
    src ? el('video', {src, controls: true, playsinline: true, preload: 'metadata'}) : el('div', {class: 'dr-meta', text: '영상 미리보기를 불러올 수 없어요'}),
    el('div', {class: 'dr-pc'},
      el('span', {class: 'dr-meta', text: `가격 카드 · ${deal.mall || ''}`}),
      el('b', {text: r.rendered_price || fmtWon(deal.price)}),
      // 형식 릴스는 30일 가격 기록이 있을 때만 평소가를 그린다 (없으면 지금 가격만)
      r.reel_format
        ? el('span', {text: (String(deal.regular_price_source || '').includes('30일') && deal.regular_price > deal.price)
            ? `최근 30일 평균가 ${fmtWon(deal.regular_price)} · ${fmtWon(deal.regular_price - deal.price)} 낮음` : '평소가 표시 없음 (가격 기록 없음)'})
        : el('span', {text: `${deal.regular_price_source || '평소가'} ${fmtWon(deal.regular_price)}${deal.discount_pct ? ` · -${deal.discount_pct}%` : ''}`}),
      el('span', {class: 'dr-meta', text: `${bgTxt} · 영상: ${r.source_credit || ''}${r.duration_sec ? ` · ${r.duration_sec}초` : ''}`})),
    el('div', {class: 'dr-lbl'}, '캡션', el('div', {class: 'dr-cap', text: r.caption || ''})),
    probs.length
      ? el('div', {class: 'dr-warn', text: '자동 검사에서 걸린 것 (이대로는 발행이 막혀요): ' + probs.slice(0, 4).join(' · ')})
      : el('div', {class: 'dr-ok', text: (data && data.auto && data.auto.on && !data.auto.publish_paused) ? '완전 자동 — 검사 7가지 통과, 곧 저절로 올라가요 (지금 올리려면 "발행")' : '자동 검사 7가지 통과 — "발행"을 누르면 한 번 더 검사하고 올려요'}),
    el('div', {class: 'dr-row'},
      el('button', {
        class: 'dr-btn go',
        type: 'button',
        disabled: !!publishingId || !!discardingId,
        onclick: () => publishReel(r.id),
      }, isPub ? '검사·올리는 중…' : '발행 (+ 댓글DM)'),
      el('button', {
        class: 'dr-btn dn',
        type: 'button',
        disabled: !!publishingId || !!discardingId,
        onclick: () => discardReel(r),
      }, isDis ? '버리는 중…' : '버리기')),
  );
}

function renderTakedown(t) {
  const link = String(t.permalink || '');
  return el('div', {class: 'dr-alarm', 'data-takedown': t.reel_id},
    el('div', {text: `🚨 신고된 릴스를 인스타에서 직접 지워 주세요 — ${t.title || t.reel_id}`}),
    el('div', {text: '인스타 API 로는 지울 수 없었어요 (지금 연결 방식은 삭제 미지원). 아래 단추로 게시물을 열어 ⋯ → 삭제를 눌러 주세요.'}),
    el('div', {class: 'dr-row'},
      link ? el('a', {class: 'dr-btn', href: link, target: '_blank', rel: 'noopener noreferrer'}, '인스타에서 열기') : null,
      el('button', {class: 'dr-btn', type: 'button', onclick: () => takedownDone(t)}, '지웠어요')),
  );
}

function renderReelCard(r) {
  const deal = r.deal || {};
  const stMap = {made: '만듦', published: r.dm_enabled === false ? '올림 · 댓글DM 꺼짐' : '올림 · 댓글DM 켜짐',
    published_unconfirmed: '발행 보냄 · 인스타에서 확인 필요 · 댓글DM 꺼짐', reported: '신고됨', deleted: '삭제됨',
    rendering: '쇼츠 서버에서 만드는 중'};
  const stTxt = stMap[r.status] || r.status;
  const trackTxt = (r.track === 'auto' || r.track === 'auto_pick') ? '완전 자동' : '공유·편집';
  const creditTxt = r.source_credit ? `영상: ${r.source_credit}` : '';
  return el('div', {class: 'dr-item'},
    el('div', {class: 'dr-row'},
      el('strong', {text: (r.reel_format === 'list' && r.list_title) || deal.title || r.id}),
      el('span', {class: 'dr-meta', text: `[${stTxt} · ${r.track === 'list' ? '3가지 리스트' : trackTxt}${r.comment_keyword && r.comment_keyword !== '링크' ? ` · 댓글 '${r.comment_keyword}'` : ''}]`})),
    el('div', {class: 'dr-meta', text: `${deal.mall || ''} · ${fmtWon(deal.price)}${deal.discount_pct ? ` (-${deal.discount_pct}%)` : ''} · ${creditTxt}${r.duration_sec ? ` · ${r.duration_sec}초` : ''}`}),
    r.report_reason ? el('div', {class: 'dr-warn', text: `사유: ${r.report_reason}`}) : null,
    el('div', {class: 'dr-row'},
      r.takedown && r.takedown.state === 'api_deleted' ? el('span', {class: 'dr-meta', text: '인스타에서도 지움'}) : null,
      r.takedown && r.takedown.state === 'manual_needed' ? el('span', {class: 'dr-bdg warn', text: '인스타에서 직접 지워야 함'}) : null,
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
  const allCands = (data && data.candidates) || [];
  // 12/25: 주인 OK 한 후보(또는 새 기준을 아직 안 본 옛 후보)만 카드로 — 표에 있는 것·기준 밖은 카드 없음
  const candidates = allCands.filter(c => (c.status === 'pending' || c.status === 'failed') && (c.pick_state == null || c.pick_state === 'approved'));
  const waitingCands = allCands.filter(c => c.status === 'waiting');
  const visibleCands = candidates.concat(waitingCands);
  const reels = (data && data.reels) || [];
  const previews = reels.filter(r => r.status === 'preview' || r.status === 'made');
  const takedowns = (data && data.takedown_pending) || [];
  const counts = (data && data.counts) || {made: 0, published: 0, reported: 0, candidates: 0, waiting: 0};
  const dmPause = (data && data.dm_pause) || null;
  const selDeal = deals.find(d => d.deal_id === selectedDealId) || deals[0] || null;
  if (selDeal && !selectedDealId) selectedDealId = selDeal.deal_id;

  const urlErr = inputMode === 'url' ? checkBlockedUrl(videoUrl) : '';
  const repHit = reportedHit(sourceCredit);
  const noRef = !!(selDeal && selDeal.has_referral === false);
  const filtered = reels.filter(r => tabFilter === 'reported' ? (r.status === 'reported' || r.status === 'deleted')
    : (r.status === tabFilter || (tabFilter === 'published' && r.status === 'published_unconfirmed')));
  const cap = (data && data.daily_cap) || null;
  const capTxt = cap ? `오늘 올린 릴스 ${cap.used}/${cap.cap}편${cap.used >= cap.cap ? ' — 오늘은 더 올릴 수 없어요 (하루 최대 ' + cap.cap + '편)' : ''}` : '';
  const waitCnt = Math.max(Number(counts.waiting || 0), waitingCands.length);
  const plan = (data && data.format_plan) || null;
  const listJob = (data && data.list_job) || {};
  const listRunning = listJob.state === 'running';
  const planEl = plan ? el('div', {class: 'dr-row dr-plan'},
    el('span', {class: 'dr-meta', text: String(plan.text || '')}),
    (plan.list_ready || listRunning) ? el('button', {class: 'dr-btn', type: 'button', disabled: listStarting || listRunning || !plan.list_ready, onclick: makeList},
      (listStarting || listRunning) ? '리스트 만드는 중…' : '리스트 릴스 만들기 (3개)') : null) : null;
  const listJobEl = listJob.text ? el('div', {class: (listJob.state === 'failed' ? 'dr-warn' : 'dr-ok') + ' dr-listjob', text: String(listJob.text)}) : null;

  const hd = el('div', {class: 'dr-hd'},
    el('h2', {text: '릴스 후보 · 자동 발행 (@oneul_hot_deal)'}),
    el('button', {class: 'lnk', type: 'button', onclick: () => { openMaker = !openMaker; draw(); }}, openMaker ? '접기' : '펼치기'));

  if (!openMaker) {
    box.replaceChildren(el('div', {class: 'dr-card'}, hd,
      takedowns.map(renderTakedown),
      el('p', {class: 'dr-sub', text: `후보 ${candidates.length}${waitCnt ? ` (대기 ${waitCnt})` : ''} · 미리보기 ${previews.length} · 올린 것 ${counts.published} · 신고/삭제 ${counts.reported}`})));
    return;
  }

  // ② 릴스 후보 섹션
  const candBar = el('div', {class: 'dr-row'},
    el('button', {class: 'dr-btn pr', type: 'button', disabled: finding, onclick: findCandidates}, finding ? '바이럴 후보 찾는 중…' : '후보 새로 찾기'),
    // '① 완전 자동 1회'(무료 허가 영상) — 서버가 stock_auto 를 켰다고 할 때만 보임 (주인 12/30 켬 · 12/15·12/23 접음을 바꿈)
    (data && data.stock_auto) ? el('button', {class: 'dr-btn', type: 'button', disabled: autoRunning, onclick: runAutoLegal}, autoRunning ? '합법 영상 확인 중…' : '① 완전 자동 1회') : null,
    el('button', {class: 'dr-btn', type: 'button', onclick: () => { showDirect = !showDirect; draw(); }}, showDirect ? '직접 올리기 닫기' : '직접 영상 올리기'),
  );

  // 직접 영상 올리기 (영상 전용 — 사진 릴스 중단)
  let directPane = null;
  if (showDirect) {
    const sel = el('select', {onchange: e => { selectedDealId = e.target.value; draw(); }},
      deals.length
        ? deals.map(d => el('option', {
            value: d.deal_id,
            selected: d.deal_id === selectedDealId ? 'selected' : null,
            text: `${d.has_referral ? '[레퍼럴✓] ' : '[레퍼럴 없음] '}[${d.mall}] ${d.title} · ${fmtWon(d.price)}`,
          }))
        : el('option', {value: '', text: '레퍼럴이 있는 상품이 아직 없어요'}));

    const seg = el('div', {class: 'dr-seg'},
      el('button', {type: 'button', class: inputMode === 'file' ? 'on' : '', onclick: () => { inputMode = 'file'; draw(); }}, '폰 파일 올리기'),
      el('button', {type: 'button', class: inputMode === 'url' ? 'on' : '', onclick: () => { inputMode = 'url'; draw(); }}, '공개 영상 주소'));

    const vidPane = inputMode === 'file'
      ? el('div', {},
          el('input', {class: 'dr-file', type: 'file', accept: 'video/mp4,video/quicktime,.mp4,.mov', disabled: uploading, onchange: handleFilePick}),
          uploading ? el('p', {class: 'dr-sub', text: '영상 올리는 중…'}) : null,
          uploaded ? el('div', {class: 'dr-ok'},
            `올린 파일: ${uploaded.filename} (${Math.max(0.1, uploaded.bytes / 1048576).toFixed(1)} MB) `,
            el('button', {class: 'lnk', type: 'button', onclick: () => { uploaded = null; draw(); }}, '지우기'))
            : el('p', {class: 'dr-sub', text: '사진 릴스는 중단했어요 — mp4·mov 영상 파일(100MB 안)을 꼭 넣어 주세요'}))
      : el('div', {},
          el('input', {
            type: 'text',
            value: videoUrl,
            placeholder: '유튜브 쇼츠·인스타 공개 릴스 주소 붙여넣기',
            oninput: e => { videoUrl = e.target.value; draw(); },
          }),
          urlErr ? el('div', {class: 'dr-warn', text: urlErr})
            : el('p', {class: 'dr-sub', text: '틱톡 등 로그인·차단이 필요한 영상은 폰에 저장해서 "폰 파일 올리기"로 올려 주세요'}));

    const creditInput = el('input', {
      type: 'text',
      value: sourceCredit,
      placeholder: '원 계정·채널 이름 필수 (예: @daisolife)',
      oninput: e => { sourceCredit = e.target.value; draw(); },
    });
    const hlInput = el('textarea', {
      placeholder: '우리 설명 자막 2~3줄 (비우면 자동 작성)',
      oninput: e => { highlightsText = e.target.value; },
    });
    hlInput.value = highlightsText;

    directPane = el('div', {class: 'dr-cand'},
      el('strong', {text: '직접 영상 올리기 (영상 전용 · 레퍼럴 필수)'}),
      el('label', {class: 'dr-lbl'}, '1. 상품 고르기', sel),
      noRef ? el('div', {class: 'dr-warn', text: '주인 레퍼럴 링크(쿠팡 파트너스·토스 쉐어·링크프라이스)가 없는 상품은 만들 수 없어요'}) : null,
      el('div', {class: 'dr-lbl'}, '2. 영상 넣기 (필수)', seg, vidPane),
      el('label', {class: 'dr-lbl'}, '3. 출처 (필수 · 화면 아래 "영상: @원계정" 표시)', creditInput),
      repHit ? el('div', {class: 'dr-warn', text: `⚠ 신고된 출처예요 (${repHit.credit}: ${repHit.reason || '신고/삭제 이력'}) — 이 출처는 다시 쓸 수 없어요`}) : null,
      el('label', {class: 'dr-lbl'}, '4. 우리 설명 자막 (선택)', hlInput),
      el('p', {class: 'dr-sub', text: '편집이 끝나면 미리보기에 뜹니다 — 확인하고 "발행"을 눌러야 올라가요'}),
      el('button', {
        class: 'dr-btn pr',
        type: 'button',
        disabled: making || uploading || !selDeal || noRef || !!urlErr || !!repHit,
        onclick: makeReel,
      }, making ? '편집 중…' : '편집 → 미리보기'),
    );
  }

  const tabs = el('div', {class: 'dr-tabs'},
    el('button', {type: 'button', class: tabFilter === 'published' ? 'on' : '', onclick: () => { tabFilter = 'published'; draw(); }}, `올린 것 (${counts.published})`),
    el('button', {type: 'button', class: tabFilter === 'reported' ? 'on' : '', onclick: () => { tabFilter = 'reported'; draw(); }}, `신고·삭제 (${counts.reported})`));

  const lastFind = data && data.last_find_summary;
  const lastFindTxt = lastFind ? ('최근 찾기: ' + formatFindResult(lastFind) + (lastFind.search_budget ? ` (검색 ${lastFind.search_budget.daily_used || 0}/${lastFind.search_budget.daily_cap || 8})` : '')) : '';
  const candHdr = waitCnt > 0 ? `② 릴스 후보 (${candidates.length} · 예산 대기 ${waitCnt})` : `② 릴스 후보 (${candidates.length})`;
  const dmPauseEl = dmPause && dmPause.line
    ? el('div', {class: (dmPause.paused ? 'dr-warn' : 'dr-meta') + ' dr-dm-pause', text: dmPause.paused ? ('⚠ ' + dmPause.line) : dmPause.line})
    : null;

  box.replaceChildren(
    el('div', {class: 'dr-card'},
      hd,
      data && data.today_summary ? el('div', {class: 'dr-sum', text: data.today_summary}) : null,
      dmPauseEl,
      data && data.last_share_notice ? el('div', {class: 'dr-ok', text: data.last_share_notice}) : null,
      takedowns.map(renderTakedown),
      renderAuto(data && data.auto),
      el('p', {class: 'dr-sub', text: (data && data.auto && data.auto.on && !data.auto.publish_paused)
        ? '영상만 올림 · 레퍼럴 없는 물건 자동 차단 · 완전 자동: 만들어지면 검사(광고 고지·안 쓰는 말·레퍼럴·7가지) 뒤 저절로 올라가요 · 올릴 때마다 알림("내리기")'
        : '영상만 올림 · 레퍼럴 없는 물건 자동 차단 · 받기·편집이 끝나면 미리보기 → "발행"을 눌러야 올라갑니다 · 원본 저장 뒤 "공유 → Deren" 하면 해당 후보에 자동 연결돼요'}),
      previews.length ? el('div', {class: 'dr-lbl'}, (data && data.auto && data.auto.on && !data.auto.publish_paused) ? `미리보기 — 검사 뒤 저절로 올라감 (${previews.length})` : `미리보기 — 확인 뒤 발행 (${previews.length})`) : null,
      capTxt ? el('div', {class: (cap.used >= cap.cap ? 'dr-warn' : 'dr-meta') + ' dr-cap', text: capTxt}) : null,
      // 12/23: 오늘 인스타 받기가 한 번 막힘 → 내일까지 인스타 영상은 서버로 안 받음 (서버 글 그대로 한 줄)
      (data && data.ig_day_stop && data.ig_day_stop.on) ? el('div', {class: 'dr-warn dr-igstop', text: String(data.ig_day_stop.text || '')}) : null,
      previews.map(renderPreviewCard),
      renderPickTable(data && data.pick_table),
      planEl,
      listJobEl,
      candBar,
      lastFindTxt ? el('div', {class: 'dr-meta dr-find-res', text: lastFindTxt}) : null,
      directPane,
      el('div', {class: 'dr-lbl'}, candHdr),
      visibleCands.length ? visibleCands.slice(0, 12).map(renderCandidateCard) : el('p', {class: 'dr-sub', text: '주인 OK 한 후보가 없어요 — 위 "새 기준 후보 표"에서 OK 를 누르거나 "후보 새로 찾기"를 눌러 주세요'}),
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
    box = el('section', {id: 'drp', 'aria-label': '릴스 후보 및 만들기'});
    draw();
  }
  if (m.firstChild !== box) m.prepend(box);
  if (!data || Date.now() - at > 30000 || /^#\/deal\/takedown\//.test(location.hash)) load();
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
