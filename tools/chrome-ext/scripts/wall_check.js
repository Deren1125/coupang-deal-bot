/* 읽기 전용 네이버 보호조치·보안문자·이용제한 감지기 (DOM 수정 0 · 원격 요청 0). */
(function () {
  'use strict';

  const PHRASES = [
    '자동입력 방지',
    '자동 입력 방지',
    '보안문자',
    '로봇이 아닙니다',
    '회원님의 아이디를 보호하고 있습니다',
    '아이디를 보호하고 있습니다',
    '보호조치',
    '보호 조치',
    '이용이 제한',
    '일시적으로 제한',
    '발행 한도',
    '등록 한도',
    '한도를 초과',
    '더 이상 등록할 수 없',
  ];

  try {
    const h = String(location.hostname || '').toLowerCase();
    const p = String(location.pathname || '');
    if (h === 'nid.naver.com' || /(nidlogin|captcha|protect)/i.test(p)) {
      return { blocked: true, reason: '네이버 로그인·보호 화면' };
    }
    if (document.querySelector('#captchaimg, #captcha_wrap, .captcha_area, input[name="chptcha"]')) {
      return { blocked: true, reason: '자동입력 방지(캡차)' };
    }
    const title = String(document.title || '');
    for (const w of PHRASES) {
      if (title.includes(w)) return { blocked: true, reason: w };
    }
    const modals = document.querySelectorAll('[role="dialog"], [role="alertdialog"], .ly_alert, .popup_layer, .layer_popup, .se-popup-alert');
    for (const m of modals) {
      if (m && m.offsetParent !== null) {
        const mt = String(m.innerText || '').slice(0, 800);
        for (const w of PHRASES) {
          if (mt.includes(w)) return { blocked: true, reason: w };
        }
      }
    }
    const isArticle = !!document.querySelector('.se-main-container, #postViewArea, .se_component_wrap');
    if (!isArticle && document.body) {
      const bt = String(document.body.innerText || '').slice(0, 2500);
      for (const w of PHRASES) {
        if (bt.includes(w)) return { blocked: true, reason: w };
      }
    }
    return { blocked: false, reason: '' };
  } catch (e) {
    return { blocked: false, reason: '' };
  }
})();
