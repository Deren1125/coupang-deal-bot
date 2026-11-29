(function () {
  'use strict';

  const STORAGE_KEY = 'dealbot_ext_cfg_v1';
  const MODE_TAG = document.getElementById('mode-tag');
  const TAB_STATUS = document.getElementById('tab-status');
  const DIET_STATUS = document.getElementById('diet-status');
  const RUN_BTN = document.getElementById('run-btn');
  const RUN_MSG = document.getElementById('run-msg');
  const CFG_BOX = document.getElementById('cfg-box');
  const CFG_JSON = document.getElementById('cfg-json');
  const SAVE_CFG = document.getElementById('save-cfg');
  const CLEAR_CFG = document.getElementById('clear-cfg');
  const CFG_MSG = document.getElementById('cfg-msg');

  let currentTab = null;
  let currentKind = 'other';
  let cfg = null;

  function classifyUrl(raw) {
    try {
      const u = new URL(raw || '');
      const h = u.hostname;
      const p = u.pathname;
      if (h === 'blog.naver.com' && /(postwrite|GoBlogWrite|PostWriteForm)/i.test(p + u.search)) {
        return { kind: 'write', label: '네이버 글쓰기 화면' };
      }
      if (/(^|\.)stat\.naver\.com$/.test(h) || h === 'admin.blog.naver.com') {
        return { kind: 'stat', label: '네이버 내 통계 화면' };
      }
      if (/(^|\.)blog\.naver\.com$/.test(h) && (/^\/[A-Za-z0-9_-]+\/\d{4,20}(\/|$)/.test(p) || (/PostView\.naver/i.test(p) && u.searchParams.get('logNo')))) {
        return { kind: 'post', label: '발행된 블로그 글 (읽기 전용 사후검수)' };
      }
      if (h === 'm.blog.naver.com') {
        return { kind: 'feed', label: '모바일 이웃새글 · 블로그 화면' };
      }
      return { kind: 'other', label: '네이버 블로그 화면이 아니에요' };
    } catch (e) {
      return { kind: 'other', label: '주소를 확인할 수 없어요' };
    }
  }

  function validCfg(obj) {
    if (!obj || typeof obj !== 'object') return null;
    const base = String(obj.dashboard_url || '').trim().replace(/\/+$/, '');
    const key = String(obj.audit_key || '').trim();
    if (!/^https:\/\/[A-Za-z0-9.\-:]+(\/[A-Za-z0-9_/\-]*)?$/.test(base)) return null;
    if (!/^[A-Za-z0-9_\-]{8,}$/.test(key)) return null;
    const blogs = Array.isArray(obj.blogs) ? obj.blogs : [];
    return { dashboard_url: base, audit_key: key, blogs };
  }

  async function loadCfg() {
    const got = await chrome.storage.local.get(STORAGE_KEY);
    cfg = validCfg(got[STORAGE_KEY]);
    if (cfg) {
      CFG_JSON.value = JSON.stringify(cfg, null, 2);
      MODE_TAG.textContent = '연결됨';
    } else {
      MODE_TAG.textContent = '미설정';
      CFG_BOX.open = true;
    }
  }

  async function checkDiet() {
    if (!cfg) {
      DIET_STATUS.textContent = '아래 연결 설정을 먼저 저장해 주세요.';
      return null;
    }
    try {
      const res = await fetch(cfg.dashboard_url + '/dashboard/api/shortcut/diet_check', {
        method: 'POST',
        body: new URLSearchParams({ k: cfg.audit_key }),
      });
      const out = await res.json().catch(() => ({}));
      if (res.ok && out.ok) {
        DIET_STATUS.textContent = '작업 다이어트: ' + (out.summary || out.mode);
        return out;
      }
      DIET_STATUS.textContent = '다이어트 확인 실패: ' + (out.text || res.status);
    } catch (e) {
      DIET_STATUS.textContent = '대시보드에 연결하지 못했어요';
    }
    return null;
  }

  async function runAuditOnTab() {
    if (!cfg || !currentTab || !currentTab.id) return;
    RUN_BTN.disabled = true;
    RUN_MSG.textContent = '발행 글 구조 지표를 읽는 중…';
    try {
      const [{ result }] = await chrome.scripting.executeScript({
        target: { tabId: currentTab.id },
        files: ['scripts/post_audit.js'],
      });
      if (!result || !result.ok) {
        RUN_MSG.textContent = (result && result.error) || '글 구조를 읽지 못했어요';
        return;
      }
      const hit = (cfg.blogs || []).find((x) => String(x[0] || '').toLowerCase() === String(result.blogId || '').toLowerCase());
      const blogKey = hit ? hit[1] : 'unknown';
      const body = new URLSearchParams({
        k: cfg.audit_key,
        blog: blogKey,
        log_no: result.logNo,
        title: result.title || '',
        img_count: String(result.img_count || 0),
        broken_imgs: String(result.broken_imgs || 0),
        max_consec_imgs: String(result.max_consec_imgs || 0),
        para_count: String(result.para_count || 0),
        max_text_wall_paras: String(result.max_text_wall_paras || 0),
        max_text_wall_chars: String(result.max_text_wall_chars || 0),
        text_chars: String(result.text_chars || 0),
        has_quote: result.has_quote ? '1' : '0',
        has_link_card: result.has_link_card ? '1' : '0',
        align_center: result.align_center ? '1' : '0',
      });
      const res = await fetch(cfg.dashboard_url + '/dashboard/api/post_audit_snapshot', {
        method: 'POST',
        body,
      });
      const out = await res.json().catch(() => ({}));
      if (!res.ok || !out.ok) {
        RUN_MSG.textContent = '전송 실패: ' + (out.text || res.status);
        return;
      }
      const warns = (out.snapshot && out.snapshot.warns) || [];
      RUN_MSG.textContent =
        '사후검수 저장 완료 ✓ (사진 ' +
        result.img_count +
        '장' +
        (warns.length ? ' · 주의: ' + warns.join(', ') : ' · 모두 통과') +
        ')';
    } catch (e) {
      RUN_MSG.textContent = '실행 오류: ' + String((e && e.message) || e).slice(0, 120);
    } finally {
      RUN_BTN.disabled = false;
    }
  }

  RUN_BTN.addEventListener('click', async () => {
    if (!cfg) {
      CFG_BOX.open = true;
      RUN_MSG.textContent = '먼저 연결 설정 JSON을 저장해 주세요.';
      return;
    }
    if (currentKind === 'post') {
      await runAuditOnTab();
      return;
    }
    if (currentKind === 'stat' || currentKind === 'feed') {
      const diet = await checkDiet();
      if (diet && diet.run_today === false) {
        RUN_MSG.textContent = '오늘은 작업 다이어트 쉬는 날이에요. 발행만 하셔도 됩니다.';
      } else {
        RUN_MSG.textContent = '오늘 실행 대상입니다. 크롬 북마크바의 "한 번에" 책갈피를 눌러 진행해 주세요.';
      }
      return;
    }
    if (currentKind === 'write') {
      RUN_MSG.textContent = '글쓰기 화면입니다. 크롬 북마크바의 "하루치 한 번에" 책갈피를 눌러 발행해 주세요.';
      return;
    }
    RUN_MSG.textContent = '아래 빠른 열기 버튼으로 글쓰기·통계·이웃새글 화면을 먼저 열어 주세요.';
  });

  document.querySelectorAll('[data-open]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const url = btn.getAttribute('data-open');
      if (url) chrome.tabs.create({ url });
    });
  });

  SAVE_CFG.addEventListener('click', async () => {
    try {
      const parsed = JSON.parse(CFG_JSON.value || '{}');
      const ok = validCfg(parsed);
      if (!ok) {
        CFG_MSG.textContent = 'dashboard_url(https://…)과 audit_key 형식을 확인해 주세요.';
        return;
      }
      const originPattern = new URL(ok.dashboard_url).origin + '/*';
      if (chrome.permissions && chrome.permissions.request) {
        const granted = await chrome.permissions.request({ origins: [originPattern] });
        if (!granted) {
          CFG_MSG.textContent = '대시보드 주소 접근 권한이 거부되어 연결할 수 없어요.';
          return;
        }
      }
      await chrome.storage.local.set({ [STORAGE_KEY]: ok });
      cfg = ok;
      MODE_TAG.textContent = '연결됨';
      CFG_MSG.textContent = '저장했어요 ✓';
      await checkDiet();
    } catch (e) {
      CFG_MSG.textContent = 'JSON 형식이 올바르지 않아요.';
    }
  });

  CLEAR_CFG.addEventListener('click', async () => {
    await chrome.storage.local.remove(STORAGE_KEY);
    cfg = null;
    CFG_JSON.value = '';
    MODE_TAG.textContent = '미설정';
    CFG_MSG.textContent = '설정을 초기화했어요.';
  });

  async function init() {
    await loadCfg();
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    currentTab = tabs[0] || null;
    const info = classifyUrl(currentTab && currentTab.url);
    currentKind = info.kind;
    TAB_STATUS.textContent = info.label;
    if (currentKind === 'post') RUN_BTN.textContent = '이 글 사후검수 보내기 (읽기 전용)';
    else if (currentKind === 'stat' || currentKind === 'feed') RUN_BTN.textContent = '작업 다이어트 확인';
    else if (currentKind === 'write') RUN_BTN.textContent = '글쓰기 상태 확인';
    await checkDiet();
  }

  init();
})();
