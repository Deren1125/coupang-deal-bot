// 읽기 전용 발행 글 DOM 분석기 (Manifest V3 로컬 번들 — DOM 수정·삭제 0건 · 쿠키 접근 0건)
(() => {
  const pickDoc = () => {
    try {
      const f = document.querySelector('#mainFrame');
      if (f && f.contentDocument && f.contentDocument.body) return f.contentDocument;
    } catch (e) {}
    return document;
  };
  const doc = pickDoc();
  const root =
    doc.querySelector('.se-main-container') ||
    doc.querySelector('.se_component_wrap') ||
    doc.querySelector('#postViewArea') ||
    doc.querySelector('article') ||
    doc.body;
  if (!root) return { ok: false, error: '본문을 찾지 못했어요' };

  const imgs = Array.from(root.querySelectorAll('img')).filter((im) => {
    const meta = String(im.className || '') + ' ' + String(im.currentSrc || im.src || '');
    return !/sticker|oglink|map|profile|emoticon/i.test(meta);
  });
  const broken = imgs.filter((im) => im.complete && im.naturalWidth === 0).length;
  const comps = Array.from(root.querySelectorAll('.se-component'));

  let maxConsec = 0;
  let curConsec = 0;
  let maxWallParas = 0;
  let curWallParas = 0;
  let maxWallChars = 0;
  let curWallChars = 0;
  let paraCount = 0;
  let textChars = 0;
  let alignCenter = false;

  for (const c of comps) {
    const cl = String(c.className || '');
    if (cl.includes('se-image') || cl.includes('se-imageGroup') || cl.includes('se-imageStrip')) {
      const n = Math.max(1, c.querySelectorAll('img').length);
      curConsec += n;
      if (curConsec > maxConsec) maxConsec = curConsec;
      curWallParas = 0;
      curWallChars = 0;
    } else if (cl.includes('se-text')) {
      const ps = Array.from(c.querySelectorAll('p.se-text-paragraph'))
        .map((p) => (p.textContent || '').trim())
        .filter(Boolean);
      if (ps.length) {
        curConsec = 0;
        paraCount += ps.length;
        const chars = ps.reduce((a, b) => a + b.length, 0);
        textChars += chars;
        curWallParas += ps.length;
        curWallChars += chars;
        if (curWallParas > maxWallParas) maxWallParas = curWallParas;
        if (curWallChars > maxWallChars) maxWallChars = curWallChars;
        if (c.querySelector('.se-text-paragraph-align-center')) alignCenter = true;
      }
    } else if (
      cl.includes('se-quotation') ||
      cl.includes('se-sectionTitle') ||
      cl.includes('se-horizontalLine') ||
      cl.includes('se-oglink')
    ) {
      curConsec = 0;
      curWallParas = 0;
      curWallChars = 0;
    }
  }

  if (!comps.length) {
    const txt = (root.innerText || '').trim();
    const ps = txt.split(/\n+/).map((s) => s.trim()).filter(Boolean);
    paraCount = ps.length;
    textChars = txt.length;
    maxWallParas = ps.length;
    maxWallChars = textChars;
  }

  const titleEl = doc.querySelector('.se-title-text, .pcol1, h3.tit_h3, .se_textarea');
  const title = ((titleEl && titleEl.textContent) || doc.title || '').trim().slice(0, 200);
  let blogId = '';
  let logNo = '';
  const mPath = location.pathname.match(/^\/([A-Za-z0-9_-]+)\/(\d{4,20})(?:\/|$)/);
  if (mPath) {
    blogId = mPath[1];
    logNo = mPath[2];
  } else {
    const sp = new URLSearchParams(location.search);
    blogId = sp.get('blogId') || '';
    logNo = sp.get('logNo') || '';
  }

  return {
    ok: Boolean(logNo),
    error: logNo ? '' : '발행 글 번호를 찾지 못했어요',
    blogId,
    logNo,
    title,
    img_count: imgs.length,
    broken_imgs: broken,
    max_consec_imgs: maxConsec,
    para_count: paraCount,
    max_text_wall_paras: maxWallParas,
    max_text_wall_chars: maxWallChars,
    text_chars: textChars,
    has_quote: Boolean(root.querySelector('.se-quotation, blockquote')),
    has_link_card: Boolean(root.querySelector('.se-oglink, a[href*="coupang"], a[href*="naver.me"]')),
    align_center: alignCenter,
  };
})();
