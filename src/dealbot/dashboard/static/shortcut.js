(function () {
  'use strict';

  const MAIN = document.getElementById('s-main');
  const TOAST = document.getElementById('toast');
  const RF = document.getElementById('s-rf');
  const BOOT_EL = document.getElementById('s-boot');
  const BLOG_LABEL = { issue: '데런픽', finance: '트로트', hotdeal: '라커룸', unknown: '기타' };

  let CSRF = '';
  let DATA = null;
  let toastTimer = null;

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  function showToast(msg) {
    if (!TOAST) return;
    TOAST.textContent = String(msg || '');
    TOAST.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { TOAST.hidden = true; }, 2600);
  }

  async function copyText(text, okMsg) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
      }
      showToast(okMsg);
    } catch (e) {
      showToast('복사에 실패했어요 — 권한을 확인해 주세요');
    }
  }

  async function postDiet(payload) {
    const res = await fetch('/dashboard/api/shortcut/diet', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Dash-Token': CSRF,
      },
      body: JSON.stringify(payload),
    });
    const out = await res.json().catch(() => ({}));
    if (!res.ok || !out.ok) {
      showToast(out.text || out.message || '저장에 실패했어요');
      return;
    }
    if (DATA) DATA.diet = out.diet;
    render();
    showToast(out.diet.summary || '저장했어요');
  }

  async function refresh() {
    if (RF) RF.disabled = true;
    try {
      const res = await fetch('/dashboard/api/shortcut/state', { cache: 'no-store' });
      const out = await res.json().catch(() => ({}));
      if (res.ok && out.ok) {
        if (out.csrf) CSRF = out.csrf;
        DATA = out.data;
        render();
        showToast('새로고침 완료');
      } else {
        showToast('불러오지 못했어요');
      }
    } catch (e) {
      showToast('네트워크 오류');
    } finally {
      if (RF) RF.disabled = false;
    }
  }

  function renderSafetyList(rules) {
    if (!rules || !rules.length) return null;
    const ul = el('ul', 's-safe');
    for (const r of rules) ul.appendChild(el('li', '', r));
    return ul;
  }

  function renderDietCard(diet, rules) {
    const card = el('section', 's-card');
    const head = el('div', 's-head');
    head.appendChild(el('h2', '', '1. 작업 다이어트 · 보호조치 안전장치'));
    const bdgCls = diet.run_today ? 's-badge ok' : 's-badge rest';
    head.appendChild(el('span', bdgCls, diet.run_today ? '오늘 실행' : '오늘 쉼'));
    card.appendChild(head);
    card.appendChild(el('p', 's-sub', diet.summary));

    const grid = el('div', 's-modes');
    for (const m of (diet.modes || [])) {
      const btn = el('button', 's-mode' + (m.id === diet.mode ? ' on' : ''));
      btn.type = 'button';
      btn.setAttribute('aria-pressed', m.id === diet.mode ? 'true' : 'false');
      btn.appendChild(el('strong', '', m.label));
      btn.appendChild(el('span', '', m.desc));
      btn.addEventListener('click', () => postDiet({ mode: m.id, force_today: false }));
      grid.appendChild(btn);
    }
    card.appendChild(grid);

    if (!diet.scheduled_today) {
      const row = el('div', 's-row');
      const ft = el('button', 's-btn', diet.force_today ? '오늘만 실행 끄기' : '오늘만 서이추·통계 실행 허용');
      ft.type = 'button';
      ft.addEventListener('click', () => postDiet({ force_today: !diet.force_today }));
      row.appendChild(ft);
      card.appendChild(row);
    }
    const safe = renderSafetyList(rules);
    if (safe) card.appendChild(safe);
    return card;
  }

  function renderShortcutCard(bundle, bundleError) {
    const card = el('section', 's-card');
    const head = el('div', 's-head');
    head.appendChild(el('h2', '', '2. 아이패드 사파리 — Apple 단축어 1개'));
    if (bundle) head.appendChild(el('span', 's-badge ok', 'v' + bundle.version));
    card.appendChild(head);
    card.appendChild(el('p', 's-sub', '글쓰기(하루치 발행) · 통계 · 이웃새글(댓글·서이추) · 사후검수를 사파리 공유 단추(↑) 1개로 통합합니다. 다음 화면 원탭 버튼과 24시간 보호조치 자동 잠금이 들어 있어요.'));

    if (bundleError) {
      card.appendChild(el('p', 's-err', bundleError));
      return card;
    }
    if (!bundle) return card;

    const row = el('div', 's-row');
    const cp = el('button', 's-btn pri', '아이패드 단축어 코드 복사');
    cp.type = 'button';
    cp.addEventListener('click', () => copyText(bundle.script, '아이패드 단축어 코드를 복사했어요'));
    row.appendChild(cp);
    card.appendChild(row);

    const kb = (bundle.bytes / 1024).toFixed(1);
    card.appendChild(el('p', 's-meta', '판 v' + bundle.version + ' · 크기 ' + kb + ' KB · 검증 ' + bundle.sha256));

    const ol = el('ol', 's-steps');
    for (const s of (bundle.steps || [])) ol.appendChild(el('li', '', s));
    card.appendChild(ol);
    return card;
  }

  function renderGalaxyCard(us, bundleError) {
    const card = el('section', 's-card');
    const head = el('div', 's-head');
    head.appendChild(el('h2', '', '3. 갤럭시폰 Firefox — Tampermonkey 1탭'));
    if (us) head.appendChild(el('span', 's-badge ok', 'v' + us.version + ' · 무료'));
    card.appendChild(head);
    card.appendChild(el('p', 's-sub', 'PC 없이 갤럭시 파이어폭스(공식 Tampermonkey 확장)에서 버튼 1번으로 통계 → 댓글·서이추를 7~18초 랜덤 사람 속도로 순회합니다. 첫 설치 시 워밍업 모드(읽기 전용)가 기본 켜져 있어요.'));

    if (bundleError) {
      card.appendChild(el('p', 's-err', bundleError));
      return card;
    }
    if (!us) return card;

    const row = el('div', 's-row');
    const link = el('a', 's-btn pri', '1탭 설치 (galaxy.user.js)');
    link.href = us.download_url || '/dashboard/shortcut/galaxy.user.js';
    row.appendChild(link);
    const cp = el('button', 's-btn', '갤럭시 코드 복사');
    cp.type = 'button';
    cp.addEventListener('click', () => copyText(us.script, '갤럭시용 유저스크립트 코드를 복사했어요'));
    row.appendChild(cp);
    card.appendChild(row);

    const kb = (us.bytes / 1024).toFixed(1);
    card.appendChild(el('p', 's-meta', '판 v' + us.version + ' · 크기 ' + kb + ' KB · 검증 ' + us.sha256 + ' · 글쓰기 제외(아이패드 전용)'));

    const ol = el('ol', 's-steps');
    for (const s of (us.steps || [])) ol.appendChild(el('li', '', s));
    card.appendChild(ol);
    return card;
  }

  function renderSnapshotsCard(snaps) {
    const card = el('section', 's-card');
    const head = el('div', 's-head');
    head.appendChild(el('h2', '', '4. 최근 발행 글 사후검수 스냅샷'));
    head.appendChild(el('span', 's-badge', (snaps || []).length + '건'));
    card.appendChild(head);
    card.appendChild(el('p', 's-sub', '발행된 내 글 화면에서 단축어 · 갤럭시 도우미 · PC 확장을 누르면 읽기 전용 구조 지표만 기록합니다. 글 수정·삭제 없음.'));

    if (!snaps || !snaps.length) {
      card.appendChild(el('p', 's-empty', '아직 받은 스냅샷이 없어요. 발행된 내 블로그 글에서 한 번 눌러 보세요.'));
      return card;
    }
    const ul = el('ul', 's-list');
    for (const s of snaps) {
      const li = el('li', 's-item');
      const top = el('div', 's-item-top');
      const lbl = (BLOG_LABEL[s.blog] || s.blog) + ' #' + s.log_no + (s.title ? ' · ' + s.title : '');
      top.appendChild(el('span', 's-item-title', lbl));
      const ok = s.grade === 'ok';
      top.appendChild(el('span', 's-badge ' + (ok ? 'ok' : 'warn'), ok ? '통과' : '주의'));
      li.appendChild(top);
      const warns = (s.warns && s.warns.length) ? ' · ' + s.warns.join(', ') : '';
      const meta = '사진 ' + s.img_count + '장(연속 ' + s.max_consec_imgs + ') · 글벽 ' + s.max_text_wall_paras + '문단/' + s.max_text_wall_chars + '자' + warns;
      li.appendChild(el('span', 's-item-meta', meta));
      ul.appendChild(li);
    }
    card.appendChild(ul);
    return card;
  }

  function renderChromeCard(bundle) {
    const card = el('section', 's-card');
    const head = el('div', 's-head');
    head.appendChild(el('h2', '', '5. 윈도우 PC 크롬 확장 (예비 · 무료)'));
    head.appendChild(el('span', 's-badge', 'Manifest V3 · v1.1'));
    card.appendChild(head);
    card.appendChild(el('p', 's-sub', '가끔 PC 크롬을 쓰실 때 저장소 tools/chrome-ext/ 폴더를 압축해제된 확장으로 불러오고, 아래 설정 JSON을 팝업에 붙여 넣으세요. 랜덤 8~18초 안전 순회·24시간 보호조치 잠금이 들어 있어요.'));
    if (bundle && bundle.chrome_config) {
      const row = el('div', 's-row');
      const cp = el('button', 's-btn', 'PC 확장 설정 JSON 복사');
      cp.type = 'button';
      cp.addEventListener('click', () => copyText(JSON.stringify(bundle.chrome_config, null, 2), 'PC 확장 설정을 복사했어요'));
      row.appendChild(cp);
      card.appendChild(row);
    }
    return card;
  }

  // 12/22 시험판 (주인 '글마다 제목 칸·본문을 누르지 않게'): 탭 없이 넣기 시험 책갈피 — 빈 새 글에 시험 글만 넣고 멈춤 (발행·저장 없음)
  function renderTapfreeCard(tf) {
    const card = el('section', 's-card');
    const head = el('div', 's-head');
    head.appendChild(el('h2', '', '6. (시험) 탭 없이 제목·본문 넣기'));
    if (tf) head.appendChild(el('span', 's-badge', 'v' + tf.version + ' · 시험'));
    card.appendChild(head);
    card.appendChild(el('p', 's-sub', '아이패드에서 글마다 제목 칸·본문을 누르지 않아도 되는지 한 번만 시험해요. 빈 새 글쓰기 화면에 시험 글을 넣어 보고 결과만 적어요 — 발행·저장은 하지 않아요. 하루치 한 번에는 그대로예요.'));
    if (!tf) return card;
    const row = el('div', 's-row');
    const cp = el('button', 's-btn pri', '시험 코드 복사');
    cp.type = 'button';
    cp.addEventListener('click', () => copyText(tf.code, '탭 없이 넣기 시험 코드를 복사했어요'));
    row.appendChild(cp);
    card.appendChild(row);
    card.appendChild(el('p', 's-meta', '판 v' + tf.version + ' · 크기 ' + (tf.len / 1024).toFixed(1) + ' KB · 검증 ' + tf.sha256));
    const ol = el('ol', 's-steps');
    for (const s of (tf.steps || [])) ol.appendChild(el('li', '', s));
    card.appendChild(ol);
    return card;
  }

  function render() {
    if (!MAIN || !DATA) return;
    MAIN.replaceChildren(
      renderDietCard(DATA.diet, DATA.safety_rules),
      renderShortcutCard(DATA.bundle, DATA.bundle_error),
      renderGalaxyCard(DATA.userscript, DATA.bundle_error),
      renderSnapshotsCard(DATA.snapshots),
      renderChromeCard(DATA.bundle),
      renderTapfreeCard(DATA.tapfree)
    );
  }

  try {
    const boot = JSON.parse((BOOT_EL && BOOT_EL.textContent) || '{}');
    CSRF = boot.csrf || '';
    DATA = boot.data || null;
    render();
  } catch (e) {
    if (MAIN) MAIN.replaceChildren(el('p', 's-err', '화면을 불러오지 못했어요'));
  }
  if (RF) RF.addEventListener('click', refresh);
})();
