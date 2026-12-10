/* SNS 탭 '숏폼 / 롱폼' 정리 (Deren님 12/10):
   1) 기본 화면 = 'Deren님이 할 일'만 (인스타·틱톡·네이버 수동 올리기, 댓글 고정, 관련 동영상 연결, 로그인 필요).
      자동 유튜브 예약은 기본 화면에서 숨김(접힘 칸 + 위쪽 7일 달력으로 한눈에).
   2) 카드 한 장 = 한 줄 지시: "[채널 이름] 무엇을 · 언제까지 · 어느 계정으로" (이메일 절대 미노출).
   3) 상태 단어 쉬운 말: 예약됨 / 올리지 않음 / 올라감(비공개) / 공개됨.
   4) 옛 채널(opsfile·animals·lookbook·두부·channel 없음)·교체됨·2주 넘은 보류는 '보관' 접힘 칸으로(삭제 0).
   5) 위쪽 채널별 다음 7일 달력 (예약 있음 ✓ / 빈 칸 ⚠️).
   6) 숏폼 / 롱폼 2탭 나누기 — 롱폼 탭은 사연 한 숟갈 편별(본편 1줄 + 딸린 쇼츠 2~3줄 접힘). */
'use strict';
(() => {
const D = document, W = window;
const CSS = '.upw{display:grid;gap:10px}.upw .itm{padding:12px 14px;min-width:0}.upg{margin:0 0 6px;font-size:14px;font-weight:700;color:var(--sub)}' +
  '.up-subtabs{display:grid;grid-template-columns:1fr 1fr;gap:4px;background:var(--grey);padding:3px;border-radius:11px}' +
  '.up-subtabs button{min-height:40px;border:0;border-radius:9px;background:none;font-size:14px;font-weight:700;color:var(--sub);cursor:pointer}' +
  '.up-subtabs button.on{background:var(--card);color:var(--text);box-shadow:0 1px 2px rgba(0,0,0,.08)}' +
  '.up-cal{overflow-x:auto;-webkit-overflow-scrolling:touch}.up-cal table{width:100%;border-collapse:collapse;font-size:12px;font-variant-numeric:tabular-nums}' +
  '.up-cal th,.up-cal td{padding:5px 3px;text-align:center;border-top:1px solid var(--line);white-space:nowrap}' +
  '.up-cal th{border-top:0;color:var(--sub);font-weight:600;font-size:11px}.up-cal td.ch{text-align:left;font-weight:650;color:var(--text);max-width:96px;overflow:hidden;text-overflow:ellipsis}' +
  '.up-cal td.ok{color:var(--gr,#15803d);font-weight:700}.up-cal td.miss{color:var(--or,#b45309);font-weight:700}' +
  '.up-cal th.tdy{color:var(--text);font-weight:800}' +
  '.upr{padding:10px 0;border-top:1px solid var(--line)}.upr:first-of-type{border-top:0}.upr.d{opacity:.45}' +
  '.up-dir{margin:0;font-size:14px;font-weight:700;line-height:1.4;color:var(--text);overflow-wrap:anywhere}' +
  '.uph{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:4px;font-size:12px;color:var(--sub)}' +
  '.upc{font-size:11px;font-weight:600;border-radius:999px;padding:2px 8px;background:var(--grey);color:var(--text)}' +
  '.upa{font-size:11px;font-weight:700;border-radius:999px;padding:2px 8px;background:rgba(239,68,68,.14);color:var(--red)}' +
  '.upt{margin:4px 0 0;font-size:13px;color:var(--sub);overflow-wrap:anywhere}.upn{margin:3px 0 0;font-size:12px;color:var(--sub);white-space:pre-line}' +
  '.upb{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.upb .pb,.upb a.pb{width:auto;flex:1 1 auto;min-height:44px;padding:0 12px;margin:0;' +
  'display:inline-flex;align-items:center;justify-content:center;text-decoration:none}' +
  '.upk{display:flex;gap:8px;align-items:center;min-height:44px;margin-top:4px;font-size:14px}.upk input{width:22px;height:22px;flex:none}' +
  '.upw details summary{min-height:42px;display:flex;align-items:center;gap:8px;font-weight:650;cursor:pointer}' +
  '.up-ep{padding:10px 0;border-top:1px solid var(--line)}.up-ep:first-of-type{border-top:0}' +
  '.up-ep-main{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}' +
  '.up-ep-sub{margin-top:6px;padding-left:10px;border-left:2px solid var(--line)}';

let H = null, B = null, V = null, BUSY = false, TAB = 'shorts';

const css = () => { if (D.getElementById('up-css')) return; const s = D.createElement('style'); s.id = 'up-css'; s.textContent = CSS; D.head.append(s); };
async function copy(t, what) {
  try { await navigator.clipboard.writeText(t); H.toast(what + ' 복사했어요'); } catch (e) {
    const x = H.el('textarea', {style: 'position:fixed;opacity:0'}); x.value = t; D.body.append(x); x.select();
    try { D.execCommand('copy'); H.toast(what + ' 복사했어요'); } catch (y) { H.toast('길게 눌러 복사해 주세요'); }
    x.remove();
  }
}
const descTags = x => [x.desc, (x.tags || []).length ? x.tags.map(t => '#' + t).join(' ') : ''].filter(Boolean).join('\n\n');

function syncDone(id, v) {
  if (!V) return;
  const sv = V.sns_view || {};
  [...(V.owner_actions || []), ...(sv.owner_cards || []), ...(sv.auto_items || []), ...(sv.archived_items || [])]
    .forEach(it => { if (it && it.id === id) it.done = v; });
  (sv.longform_episodes || []).forEach(ep => {
    if (ep.main && ep.main.id === id) ep.main.done = v;
    (ep.shorts || []).forEach(s => { if (s.id === id) s.done = v; });
  });
  (V.groups || []).forEach(g => (g.items || []).forEach(it => { if (it.id === id) it.done = v; }));
}

async function check(x) {
  const v = !x.done;
  syncDone(x.id, v); draw();
  const cid = 'c_' + Array.from(crypto.getRandomValues(new Uint8Array(10)), n => (n % 36).toString(36)).join('');
  const r = await H.api('/dashboard/api/action', {method: 'POST', body: {action: 'uploads.done', args: {id: x.id, done: v}, cid, ctoken: null}});
  if (r.status === 200 && (r.data || {}).status === 'ok') return;
  syncDone(x.id, !v); draw();
  H.toast((r.data || {}).text || '체크하지 못했어요 — 잠시 뒤 다시');
}

function calendarCard(cal) {
  const {el} = H;
  if (!cal || !(cal.days || []).length || !(cal.channels || []).length) return null;
  const head = el('tr', {}, el('th', {style: 'text-align:left'}, '채널'),
    cal.days.map(d => el('th', {class: d.is_today ? 'tdy' : ''}, `${d.label}(${d.weekday})`)));
  const body = cal.channels.map(ch => el('tr', {},
    el('td', {class: 'ch', title: ch.name}, ch.name),
    ch.cells.map(cell => el('td', {class: cell.ok ? 'ok' : 'miss', title: cell.ok ? `${cell.date} 예약 ${cell.count}편` : `${cell.date} 빈 칸`},
      cell.ok ? (cell.count > 1 ? `✓${cell.count}` : '✓') : '⚠️'))));
  return el('section', {class: 'itm'},
    el('p', {class: 'upg'}, '다음 7일 예약 달력 · 하루 1편 체크 (✓ 예약됨 · ⚠️ 빈 칸)'),
    el('div', {class: 'up-cal'}, el('table', {}, el('thead', {}, head), el('tbody', {}, body))));
}

function ownerCard(x) {
  const {el, btn} = H;
  const acts = Array.isArray(x.sns_actions) && x.sns_actions.length ? x.sns_actions : (Array.isArray(x.actions) ? x.actions : []);
  const openUrl = x.action_url && x.action_url !== x.watch_url && x.action_url !== x.file_url ? x.action_url : '';
  const stLbl = x.status_label || x.status || '';
  const line = x.instruction || `[${x.channel_name || '채널'}] ${x.what || x.title || '확인'} · ${x.when_text || ''} · ${x.account_label || '본 구글'}`;
  const isLogin = !!x.is_login_card;
  const hideCopy = x.platform === 'todo' || x.status === '공개' || isLogin;

  let chk = null;
  if (!isLogin) {
    const box = el('input', {type: 'checkbox'});
    box.checked = !!x.done;
    box.onchange = () => check(x);
    chk = el('label', {class: 'upk'}, box, x.done ? '처리 완료 ✓' : '다 했으면 체크');
  }
  const hints = acts.map(a => a.hint).filter(Boolean);
  return el('div', {class: 'upr' + (x.done ? ' d' : '')},
    el('p', {class: 'up-dir'}, line),
    el('div', {class: 'uph'},
      x.plat ? el('span', {class: 'upc'}, x.plat) : null,
      stLbl ? el('span', {class: 'upc'}, stLbl) : null,
      acts.map(a => el('span', {class: 'upa'}, a.badge))),
    x.title && !line.includes(x.title) ? el('p', {class: 'upt'}, x.title) : null,
    hints.length ? el('p', {class: 'upn'}, hints.join('\n')) : (x.note ? el('p', {class: 'upn'}, x.note) : null),
    el('div', {class: 'upb'},
      isLogin && openUrl ? el('a', {class: 'pb', href: openUrl, target: '_blank', rel: 'noopener noreferrer'}, '다시 로그인') : null,
      !isLogin && x.watch_url ? el('a', {class: 'pb', href: x.watch_url, target: '_blank', rel: 'noopener noreferrer'}, '유튜브 열기') : null,
      !isLogin && openUrl ? el('a', {class: 'pb', href: openUrl, target: '_blank', rel: 'noopener noreferrer'}, '바로 열기') : null,
      x.comment ? btn('pb', '댓글 복사', () => copy(x.comment, '댓글')) : null,
      x.file_url ? el('a', {class: 'pb', href: x.file_url, target: '_blank', rel: 'noopener noreferrer', download: ''}, '파일 받기') : null,
      x.title && !hideCopy ? btn('pb', '제목 복사', () => copy(x.title, '제목')) : null,
      (x.desc || (x.tags || []).length) && !hideCopy ? btn('pb', '설명글+태그 복사', () => copy(descTags(x), '설명글·태그')) : null),
    chk);
}

function compactRow(x) {
  const {el} = H;
  const stLbl = x.status_label || x.status || '';
  const chLbl = x.channel_name || x.channel || '채널 미지정';
  return el('div', {class: 'upr' + (x.done || x.status === '공개' || x.status === '완료' ? ' d' : '')},
    el('div', {class: 'uph'},
      el('b', {}, x.when_text || ''),
      el('span', {class: 'upc'}, chLbl),
      x.plat ? el('span', {class: 'upc'}, x.plat) : null,
      stLbl ? el('span', {class: 'upc'}, stLbl) : null,
      x.archive_reason ? el('span', {class: 'upc'}, x.archive_reason) : null),
    x.title ? el('p', {class: 'upt'}, x.title) : null,
    (x.watch_url || x.file_url) ? el('div', {class: 'upb'},
      x.watch_url ? el('a', {class: 'pb', href: x.watch_url, target: '_blank', rel: 'noopener noreferrer'}, '유튜브 열기') : null,
      !x.watch_url && x.file_url ? el('a', {class: 'pb', href: x.file_url, target: '_blank', rel: 'noopener noreferrer'}, '영상 보기') : null) : null);
}

function longformTab(episodes) {
  const {el} = H;
  if (!episodes.length) {
    return el('section', {class: 'itm'}, el('p', {class: 'note', style: 'margin:0'}, '사연 한 숟갈 롱폼 일정이 아직 없어요.'));
  }
  return el('section', {class: 'itm'},
    el('p', {class: 'upg'}, `사연 한 숟갈 편별 (${episodes.length}편)`),
    episodes.map(ep => {
      const m = ep.main;
      const mSt = m ? (m.status_label || m.status || '예약됨') : '본편 준비 중';
      const mWhen = m ? (m.when_text || '') : '';
      const mTitle = m ? (m.title || `${ep.label} 본편`) : `${ep.label} 본편`;
      const shorts = ep.shorts || [];
      return el('div', {class: 'up-ep'},
        el('div', {class: 'up-ep-main'},
          el('div', {},
            el('p', {class: 'up-dir'}, `[사연 한 숟갈] ${ep.label} 본편 · ${mWhen || '일정 확인'}`),
            el('p', {class: 'upt'}, mTitle)),
          el('span', {class: 'upc'}, mSt)),
        m && (m.watch_url || m.file_url) ? el('div', {class: 'upb'},
          m.watch_url ? el('a', {class: 'pb', href: m.watch_url, target: '_blank', rel: 'noopener noreferrer'}, '본편 열기') : null,
          !m.watch_url && m.file_url ? el('a', {class: 'pb', href: m.file_url, target: '_blank', rel: 'noopener noreferrer'}, '영상 보기') : null) : null,
        shorts.length ? el('details', {style: 'margin-top:6px'},
          el('summary', {}, `딸린 쇼츠 ${shorts.length}개`),
          el('div', {class: 'up-ep-sub'}, shorts.map(s => compactRow(s)))) : null);
    }));
}

function draw() {
  if (!H || !B) return;
  css();
  const {el} = H;
  if (V === null) { B.replaceChildren(el('p', {class: 'note'}, '불러오는 중…')); return; }
  if (V === false) { B.replaceChildren(el('p', {class: 'note'}, '올리기 할 일을 불러오지 못했어요 — 새로고침해 주세요')); return; }

  const sv = V.sns_view || {};
  const ownerCards = Array.isArray(sv.owner_cards) ? sv.owner_cards : [];
  const autoItems = Array.isArray(sv.auto_items) ? sv.auto_items : [];
  const archivedItems = Array.isArray(sv.archived_items) ? sv.archived_items : [];
  const longformEps = Array.isArray(sv.longform_episodes) ? sv.longform_episodes : [];
  const leftCnt = ownerCards.filter(x => !x.done).length;

  const subTabs = el('div', {class: 'up-subtabs', role: 'tablist'},
    (() => { const b = el('button', {type: 'button', class: TAB === 'shorts' ? 'on' : ''}, `숏폼${leftCnt ? ` (${leftCnt})` : ''}`); b.onclick = () => { TAB = 'shorts'; draw(); }; return b; })(),
    (() => { const b = el('button', {type: 'button', class: TAB === 'longform' ? 'on' : ''}, `롱폼 (${longformEps.length})`); b.onclick = () => { TAB = 'longform'; draw(); }; return b; })());

  const quick = (V.inbox_url || V.upload_url)
    ? el('section', {class: 'itm'},
        el('div', {class: 'upb', style: 'margin-top:0'},
          V.inbox_url ? el('a', {class: 'pb', href: V.inbox_url, target: '_blank', rel: 'noopener noreferrer'}, '📥 클립 올리기') : null,
          V.upload_url ? el('a', {class: 'pb', href: V.upload_url, target: '_blank', rel: 'noopener noreferrer'}, '📤 쇼츠 업로드 화면') : null))
    : null;

  const nodes = [
    subTabs,
    V.err ? el('p', {class: 'note', style: 'margin:0;color:var(--red)'}, V.err) : null,
  ];

  if (TAB === 'longform') {
    nodes.push(longformTab(longformEps));
  } else {
    nodes.push(
      calendarCard(sv.calendar_7d),
      el('section', {class: 'itm'},
        el('p', {class: 'upg'}, 'Deren님이 할 일', leftCnt ? ` · ${leftCnt}건` : ' · 모두 완료 ✓'),
        ownerCards.length
          ? ownerCards.map(ownerCard)
          : el('p', {class: 'note', style: 'margin:0'}, '지금 손으로 처리할 일이 없어요. 자동 유튜브 예약은 알아서 올라가요.')),
      autoItems.length ? el('section', {class: 'itm'},
        el('details', {}, el('summary', {}, `자동 예약·공개됨 (${autoItems.length}건)`), autoItems.map(compactRow))) : null,
      archivedItems.length ? el('section', {class: 'itm'},
        el('details', {}, el('summary', {}, `보관 (${archivedItems.length}건 · 지난 것·옛 채널·교체됨·오래된 보류)`), archivedItems.map(compactRow))) : null,
      quick);
  }
  B.replaceChildren(el('div', {class: 'upw'}, ...nodes));
}

async function load() {
  if (BUSY) return;
  BUSY = true;
  const r = await H.api('/dashboard/api/uploads');
  BUSY = false;
  V = r.status === 200 && r.data && Array.isArray(r.data.groups) ? r.data : false;
  draw();
}

W.SBShorts = {view(b, h) { B = b; H = h; if (V === null) draw(); load(); }};
})();
