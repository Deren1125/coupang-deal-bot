/* 꾸미기 에디터 속 길 (주인 12/23 — 탭 없이 넣기 v3 가 진짜 아이패드에서 됨: setDocumentTitle · execCommand appendComponents).
   딜봇 kkumi.py·autopub.py 가 설정 kkumi_api 가 켜졌을 때(12/24 부터 기본 켜짐 · kv "0" 이면 끔) kkumi.js 의 'const API = null;' 자리에 이 식을 통째로 넣는다 (꺼져 있으면 책갈피는 예전과 같음).
   원격 코드·eval 없음 · 에디터 글을 지우거나 바꾸지 않음 (넣기만 — appendComponents 는 맨 끝에 붙임) · setDocument(Data)·저장·발행 이름은 부르지 않음.
   꾸미기 조각(pieces) 하나를 SE ONE 부품 JSON 으로 바꿔 맨 끝에 붙인다:
     글 조각 → text (문단마다 paragraph · 글자 꾸밈 → nodeStyle bold·italic·underline·strikethrough·fontSizeCode(fsNN)·fontFamily·fontColor·backgroundColor · 가운데 → align)
     인용구 → quotation (첫 줄 앞 \u2061 = 큰 따옴표 소제목 'default' · 아니면 포스트잇 'quotation_postit')
     구분선 → horizontalLine (표시 줄 \u2063\u2061 = 긴 선 'line1' · 아니면 짧은 선 'default')
   사진 (v21 · 하루치 v18) → 받은 사진 파일을 에디터 사진 넣기 명령(INSERT_IMAGE_FILES = insertImagesByFileCommand {data: [{file}]} · 없으면 INSERT_IMAGES = insertImagesCommand {type: 'file', …})에 넘김 —
     에디터 자기 업로더로 네이버 사진 서버에 올라감 (주소로 넣는 사진 명령 INSERT_IMAGE_URLS 는 쓰지 않음).
   링크 카드·태그는 꾸미기 원래 길 그대로 (툴바·발행창).
   부품 JSON 꼴은 공개 SE ONE 2.21.0 묶음을 우리 모의 화면에 띄워 확인 (12/23 — 툴바로 만든 부품의 getDocumentData 와 같은 꼴).
   돌려주는 값: 이 식 = 함수 f(조각) (v17 부터 늘 함수 — 전에는 에디터 객체가 없으면 null) → 넣었으면 true (꾸미기는 다음 조각으로) · 아니면 false (꾸미기 원래 붙여넣기 길).
   f.t(제목) → 빈 글에서 setDocumentTitle 로 제목을 넣고 모형·화면 모두 그 제목이면 true (하루치 한 번에가 제목 칸·본문 누름을 건너뜀).
   await f.i(사진 파일) → 커서를 본문 맨 끝에 두고 에디터 사진 넣기 명령에 넘겼으면 1 (v21 · 하루치 v18 부터 Promise · 0·2 는 아래) · f.f() → 에디터 커서를 제목 칸으로 (v21 — 제목 가운데용 · 됐으면 1 · 아니면 undefined).
   하루치 v23 (12/27 13:0x — 주인 아이패드 v22 'TX:W5;n=appendComponents;x=?;b=1.81.0' · 포스트잇 「마감 시계」 두 번): 주인 블로그 에디터는 SE ONE 1.81.0 (2.21.0 이 아님).
     공개 묶음 editor-static.pstatic.net/e/basic.desktop/1.81.0 을 모의 화면에 띄워 봄 — 붙이기는 들어갔는데 우리가 못 셌음: 1.81.0 은 넘긴 부품 JSON 을 그 자리에서 바꿈('@ctype' → 'ctype') →
     새 인용구·선 셈(c['@ctype'])이 늘 0 → 10초 뒤 같은 부품을 또 넣음 (두 번) · 빈 줄만인 글 조각은 사진 뒤 빈 글에 합쳐져 새 id 없음 (TX:W4) · 글 부품은 넣는 자리 꾸밈을 물려받음.
     → 복사본을 넘김 · 인용구도 끝 줄로 셈 · 빈 줄 조각은 던지지 않았으면 들어간 것 · 넓은 확인(첫·끝 줄 뒤 12자가 화면 전체·모형에 늘었나) · 같은 조각을 에디터 길로 다시 넣지 않음
     (v20~v22 꾸밈 뺀 다시 넣기 뺌 — 10초+4초 뒤에도 없으면 ② 본문 한 번 누름 길) · 1.81.0 꼴 표(N)면 글자 꾸밈 기본값 RS·followCurrentAlign 끔 · 진단은 ;n=…;b=… (x·에디터 오류 글은 뺌).
   하루치 v22 (12/27 11:3x — 주인 아이패드 v21 'TX:W2' · 에디터 오류 글 없음): 붙이기 명령 이름을 탭 없이 넣기 v3 처럼 에디터 명령 표 COMMAND.COMMON.APPEND_COMPONENTS 에서 (없으면 글자 그대로) ·
     TX 까닭 뒤 진단 ;n=<표 이름 · 같으면 0>;x=<명령 관리자에 있나 1·0·?>;b=<에디터 판 · 없으면 -> (아래 dg — v23 에서 x 뺌).
   하루치 v20 (12/26 오후 — 주인 아이패드 v19 가 데런픽 글에서 '② 본문 … · 에디터 길 TX:W'): 진짜 SE ONE 2.21.0 모의 화면에서 appendComponents 로 글 부품을 이어 붙이면 앞 부품이 글일 때 그 부품에 합쳐져
     (문단만 늘고 id 그대로) 새 id 가 안 생김 · 빈 첫 칸에 붙는 첫 조각은 2.21.0 에서는 새 id 로 바뀌지만 진짜 빌드가 빈 칸 id 를 남기면 첫 조각부터 TX:W.
     → g 는 '새 id' 또는 조각 끝 줄(빈칸 빼고 20자)이 모형(mc)·화면(cnt)에 늘었으면 들어간 것 · 7초까지 (검수 뒤 10초) · 안 들어갔으면 글자 꾸밈을 뺀 같은 부품(pl — 문단 정렬은 남김)으로 한 번 더 →
     되면 메모 '에디터 길 TX:W>P'(또는 TX:<오류>>P — 진짜 빌드가 어떤 꾸밈을 안 받는지) · 그래도 안 되면 v19 처럼 ② 본문 한 번 누름 뒤 붙여넣기 (넣기 전마다 들어왔는지 다시 봄 — 두 번 넣지 않음).
   하루치 v20 검수: 늦은 부품과 안 받은 부품은 구별이 안 됨 → 첫 부품은 10초까지 기다림 · 꾸밈 뺀 다시 넣기가 들어가면 2초 뒤 두 벌(조각 끝 줄이 2번 넘게 늚 · 같은 종류 새 부품 2개)인지 보고
     두 벌이면 R.bad '같은 글 두 번 들어감' (그 글 멈춤 — 발행 안 함) · ② 본문 누름을 기다리는 사이 늦게 들어왔으면 붙여넣지 않음 (L — 두 벌이면 같은 멈춤) ·
     글 조각은 새 id 만으로는 들어간 것으로 안 봄 (조각 끝 줄이 모형·화면에 늘어야 — 에디터가 스스로 붙이는 빈 글 등).
   하루치 v19 (12/26 13:10 — 주인 아이패드 v18 이 제목 칸에 본문 첫 문단 · 본문 빈 칸 · '제목 칸에 들어감'): 글 조각을 안 받은 까닭을 Y 에 — TX:<맨 위 칸 이름(P·H·DIV 밖) 또는 사진·표가 든 칸> ·
     TX:<appendComponents 오류> · TX:W (3초 안에 모형에 새 부품이 안 생김) · (에디터를 못 찾으면 seek 의 SE·FN:…) · 누름 없는 길(T)이면 붙여넣기 전에 본문 한 번 누름 (아래 f 위 풀이).
   하루치 v18 (12/26 — 주인 아이패드 v17 이 '① 제목 칸을 한 번 눌러 주세요 · 에디터 길 IM:INSERT_IMAGES,INSERT_IMAGE_FILES,INSERT_IMAGE_URLS'): 진짜 에디터의 IMAGE 표에 INSERT_IMAGES_TYPE 이 없음 → 아래 f.i 위 풀이.
   하루치 v17 (12/25 — 주인 아이패드 v16 이 '① 제목 칸을 한 번 눌러 주세요': 에디터 속 길을 안 탔는데 까닭이 어디에도 안 남음):
     ① 에디터 객체를 처음 한 번만 보던 것 → 쓸 때마다 찾음 (seek) · f.t 는 8초까지 기다림 (하루치는 글마다 글쓰기 화면을 새로 열어 .se-content 가 보이자마자 돎 — 에디터 등록이 늦으면 못 찾던 것)
     ② 찾는 곳을 탭 없이 넣기 v3 (진짜 아이패드에서 됨)와 같게: 에디터 창의 SE · 책갈피를 누른 창의 SE × launcher · 자기 (전에는 에디터 창의 SE.launcher 만)
     ③ 넣은 뒤 화면 제목은 제목 글 줄만 (안내 글 빼고 — 전에는 제목 칸 통째라 칸 안 단추 글자가 있으면 달랐음) · 모형 제목은 빈칸 빼고 견줌
     ④ 이 식은 늘 함수 (에디터가 없으면 f(조각)=false · f.t=false · f.i=0 · f.f=0 — 예전 길 그대로) · f.y() = 에디터 속 길을 못 탄 까닭 (하루치가 화면 한 줄·요약·대시보드 메모에 적음):
        SE 에디터 전역 없음 · FN:ED<n> _editors 는 있는데 blogpc001 도 하나뿐인 에디터도 아님(n개) · FN:<없는 메서드>1 · (IM:<IMAGE 표 열쇠> 는 v17 까지 — v18 부터 사진 명령이 없어도 제목·글은 에디터 길) · TT 모형 제목이 이미 있음 · BD 모형 본문이 안 빔 ·
        X:<오류> · SC:<모형 제목이 맞나><화면 제목이 맞나> 넣었는데 다름 (SC:truefalse = 모형은 맞고 화면이 다름) · '' 됨
   v17 검수 고침 (12/25):
     ① 하루치 이어가기 길(글쓰기를 새 iframe 으로 엶)은 f.o = 1 → 글을 쓰는 창(W)의 SE 만 봄. 책갈피를 누른 창이 글쓰기 화면이면 그 창의 SE 는 이미 비운 옛 화면의 에디터 —
        새 창 에디터가 늦게 등록되면 옛 에디터를 먼저 잡아 글이 옛 모형으로 들어가던 것 (발행 0편). 꾸미기 책갈피·글마다 한 번 길은 그대로 두 창 모두.
     ② 제목을 넣었는데 화면(D)에 안 보이면(SC) 그 에디터는 이 문서 것이 아님 → 버리고 다시 찾지 않음 (X) — 그 글은 본문·사진도 예전 두 번 누름 길.
     ③ 모형이 빈 글이 아니면(TT·BD) 8초 기다리지 않고 바로 예전 길. */
(() => {
let E = null, IM = 0, Y = '', T = 0, X = 0, C, AP;
// 에디터 찾기 (찾았으면 1 · 못 찾았으면 까닭을 Y 에) — 명령 표는 빌드에 따라 SE.launcher.COMMAND (2.21.0) 또는 SE.COMMAND (주인 12/22 진단)
// 책갈피 주소에서 { } [ ] 는 세 글자라 되도록 안 씀 (IM 처음 값 0 — 0.이름 은 undefined · Object.keys(0) 은 빈 목록)
const seek = () => {
  if (E) return 1;
  if (X) return;
  Y = 'SE';
  try {
    for (const s of [W.SE, f.o ? 0 : window.SE]) for (const l of [s?.launcher, s]) {
      const es = l?._editors, ks = Object.keys(es ?? 0), e = es && (es.blogpc001 ?? (ks[1] ? 0 : es[ks[0]]));
      const m = e ? '' + ['execCommand', 'getDocumentData', 'getDocumentTitle'].filter(k => !e[k]) : 'ED';
      if (!m) return E = e, IM = (C = l.COMMAND ?? s.COMMAND ?? 0).IMAGE ?? 0, AP = C.COMMON?.APPEND_COMPONENTS ?? AL, 1;
      if (es) Y = 'FN:' + m + ks.length;
    }
  } catch (e) {}
};
// v22 (주인 12/27 11:3x 진짜 아이패드 v21 'TX:W2' — 10초 동안 아무것도 안 들어가고 에디터 오류 글도 없음): 붙이기 명령 이름을 12/22 탭 없이 넣기 v3 (진짜 아이패드에서 글이 들어감)처럼
//   에디터 명령 표 COMMAND.COMMON.APPEND_COMPONENTS 값에서 읽음 (seek — 없으면 글자 그대로 AL) · SE ONE execCommand 는 모르는 이름이면 말없이 아무것도 안 함
const AL = 'appendComponentsCommand';
// v22: TX 까닭 뒤 진단 (책갈피 주소에서 안 늘어나는 ; =) — ;n= 명령 표 이름(AL 과 같으면 0) ;x= 에디터 명령 관리자에 그 이름이 있나 (1·0 · 못 봄 ?) ;b= 에디터 정적 파일 주소의 판 (못 찾으면 -)
// (v23: 진단 x 는 뺌 — 1.81.0 에는 명령 관리자 get 이 없어 늘 '?' · 명령은 _commandManager)
const dg = () => ';n=' + (AP == AL ? 0 : AP) + ';b=' + (/r-static[^,]*?\/(\d[\d.]+)\//.exec(W.performance.getEntries().map(r => r.name))?.[1] ?? '-');
const FS = [11, 13, 15, 16, 19, 24, 28, 30, 34, 38];
const FF = /nanum[a-z]+/;
// 하루치 v20: 에디터가 부품 id 를 새로 매김 (진짜 SE ONE 2.21.0 — 보낸 id 는 모형에 안 남음) · 겹치지만 않으면 됨
const id = () => 'SE-' + Math.random().toString(36).slice(2);
// 맨 끝에 부품 하나 붙이기 (v22: 이름은 명령 표에서 — AP) · 글·인용구 부품 (문단 목록 v · 모양 l · 종류 t) · 글자 조각 (글 v · 꾸밈 s)
// v23 (주인 12/27 13:0x 'TX:W5;n=appendComponents;x=?;b=1.81.0 · 마감 시계 두 번'): 주인 블로그 빌드 SE ONE 1.81.0 (공개 묶음 basic.desktop/1.81.0 을 모의 화면에 띄워 봄) —
//   ① convertComponents 가 넘긴 부품 JSON 을 그 자리에서 바꿈 ('@ctype' → 'ctype') → 그 뒤 c['@ctype'] 로 새 인용구·선을 세던 것이 늘 0 → 들어간 인용구를 또 넣음 (마감 시계 두 번)
//      → 넘길 때 복사본 (JSON) · ② 글 부품은 앞 글 부품에 합쳐지고 (새 id 없음) 넣는 자리의 글자 꾸밈을 물려받음 (굵게·형광·24px 가 다음 글 전체로 · 문단 가운데도 안 먹음)
//      → 1.81.0 꼴 표(이름이 'appendComponents' — N)면 글자 조각마다 꾸밈 기본값을 적고 (RS · 크기는 fs15 — '' 는 안 지워짐 · 기울임·밑줄·취소선은 Blog-Auto 글에 없음) · option followCurrentAlign 끔 (문단 정렬 그대로)
const N = () => AP != AL, RS = {bold: false, fontColor: '', backgroundColor: '', fontFamily: '', fontSizeCode: 'fs15'};
const add = x => E.execCommand(AP, {data: {components: [JSON.parse(JSON.stringify(x))]}, option: N() && {followCurrentAlign: false}}), tc = (v, l = 'default', t = 'text') => ({id: id(), layout: l, value: v, '@ctype': t}),
  tn = (v, s) => ({id: id(), value: v, style: s, '@ctype': 'textNode'});
const hex = c => { const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)(,\s*0(\.0*)?\))?/.exec(c ?? ''); return m ? (m[4] ? '' : '#' + m.slice(1, 4).map(x => (+x).toString(16).padStart(2, '0')).join('')) : /^#[0-9a-f]{3,6}$/i.test(c ?? '') ? c.toLowerCase() : ''; };
// 글자 하나의 꾸밈: 그 글자에서 문단(p)까지 감싼 칸을 거슬러 올라가며 가장 안쪽 값 (굵게·기울임·밑줄·취소선은 어느 칸이든 켜져 있으면)
const st = (n, p) => {
  const o = {'@ctype': 'nodeStyle'};
  for (let e = n.parentElement; e; e = e == p ? null : e.parentElement) {
    let s = e.style ?? {}, t = e.tagName, h;
    if (/^(B|STRONG)$/.test(t) || /bold|[6-9]00/.test(s.fontWeight)) o.bold = true;
    if (/^(I|EM)$/.test(t)) o.italic = true;
    if (t == 'U') o.underline = true;
    if (/^(S|DEL|STRIKE)$/.test(t)) o.strikethrough = true;
    const px = parseFloat(s.fontSize);
    if (!o.fontSizeCode && px) o.fontSizeCode = 'fs' + FS.reduce((a, b) => Math.abs(b - px) < Math.abs(a - px) ? b : a);
    const f = FF.exec(s.fontFamily + ' ' + (G(e, 'class') ?? ''));
    if (!o.fontFamily && f) o.fontFamily = f[0];
    if (!o.fontColor && (h = hex(s.color))) o.fontColor = h;
    if (!o.backgroundColor && (h = hex(s.backgroundColor))) o.backgroundColor = h;
  }
  return N() ? {...o, ...RS, ...o} : o;
};
// 문단 하나 → paragraph (같은 꾸밈이 이어지면 한 글자 조각으로 · 안 보이는 표시 글자는 뺌 · 빈 문단은 빈 글자 하나)
const par = (p, mid) => {
  const ns = [], w = p.ownerDocument.createTreeWalker(p, 4), ps = {'@ctype': 'paragraphStyle'};
  while (w.nextNode()) {
    const v = w.currentNode.data.replace(/[\u2061-\u2064\u200b\ufeff]/g, '').replace(/\u00a0/g, ' '), s = st(w.currentNode, p), l = ns.at(-1);
    if (!v) continue;
    if (l && JSON.stringify(l.style) == JSON.stringify(s)) l.value += v;
    else ns.push(tn(v, s));
  }
  if (!ns.length) ns.push(tn('', {'@ctype': 'nodeStyle'}));
  const a = (p.style?.textAlign || G(p, 'align') || '').toLowerCase();
  if (a == 'center' || !a && mid) ps.align = 'center';
  return {id: id(), nodes: ns, style: ps, '@ctype': 'paragraph'};
};
const cs = () => E.getDocumentData().document.components;
// 하루치 v20: 모형에서 s 세기 (빈칸 빼고 · 모형 JSON 글 — 글자 꾸밈이 바뀌는 자리를 걸친 s 는 못 셈: 그때는 화면 세기 cnt 가 봄) ·
//   글자 꾸밈을 뺀 같은 부품 pl (글자 조각의 꾸밈만 빈 것으로 · 문단 정렬은 그대로 — 가운데 글이 가운데 점검에 걸리지 않게 · id 는 에디터가 새로 매김)
// 글 t 안에 s 가 몇 번 (빈칸 빼고 — 모형 세기 mc · 화면 세기 cnt · 한 벌 줄 수 k 가 같이 씀)
const cn = (t, s) => tz(t).split(tz(s)).length - 1, mc = s => cn(JSON.stringify(cs()), s);
// (JSON 으로: 글자 조각 꾸밈은 늘 '@ctype' 이 첫 열쇠 — st · 글 속 따옴표는 \" 라 안 걸림)
// (v21 맨 모양 다시 넣기 pl 은 v23 에서 뺌 — 아래 g)
// v21 (주인 12/24 '전부 자동'): 에디터 커서를 본문 맨 끝으로 (사진·링크 카드는 커서 자리에 들어감) — 진짜 SE ONE 2.21.0 모의 화면에서 확인한 것만:
//   맨 끝 부품이 빈 글(빈 본문 · 사진 뒤)이면 focusComponentById (부품 '처음'에 커서 — 빈 글이면 곧 맨 끝) ·
//   맨 끝이 글이고 커서가 이미 그 글 끝이면(appendComponents 바로 뒤) 그대로 ·
//   아니면(선·인용구 뒤 · 커서가 다른 곳) 빈 글 부품을 맨 끝에 붙여 커서를 끝으로 (빈 글은 앞 글에 합쳐지거나 사진이 그 자리를 차지 — 줄이 늘지 않음) 한 번 더 봄.
// 커서가 본문 맨 끝에 있으면 true (아니면 false — 사진을 에디터 명령으로 넣지 않음)
// 하루치 v24 (주인 12/27 16:1x 굿파트너2 — 「함께 보면」 링크 카드가 앞 글 줄 가운데 들어가 그 줄이 끊김 · '글 차례가 원고와 달라요'): 1.81.0 의 focusComponentById 는 화면만 옮기고 커서는 그대로 →
//   맨 끝이 빈 글(사진 뒤)인데 focusComponentById 로 커서가 안 오면 · 또는 빈 글을 붙여도 커서가 끝이 아니면 마지막 글 줄 오른쪽 끝을 한 번 누름 (1.81.0·2.21.0 모두 눌린 자리로 커서를 옮김 — 모의 화면에서 확인) 뒤 다시 봄 (볼 때마다 0.4초 먼저 기다림 — 붙인 뒤 늦게 옮겨 가는 커서까지) ·
//   그래도 끝이 아니면 거짓 (카드는 넣지 않고 건너뜀 — 글 줄 가운데 들어가지 않게 · 사진은 원래 길)
const end = async () => {
  for (let n = 0; n < 3; n++) try {
    await S(400);
    const l = cs().at(-1), v = l['@ctype'] == 'text' && l.value, x = v && v.at(-1).nodes.at(-1), e = v && !v.some(q => q.nodes.some(y => y.value));
    e && E.focusComponentById(l.id);
    const s = E.getSelection().focus;
    if (e ? s.compId == l.id : x && s.nodeId == x.id && s.offset == x.value.length) return 1;
    n || e ? press(body_().at(-1), 1) : add(tc([par(kids('<p>')[0])]));
  } catch (r) {}
};
const kids = h => [...new DOMParser().parseFromString(h, 'text/html').body.children];
// 화면 글 세기 (빈칸·안 보이는 글자 모두 빼고 — SE ONE 은 글자 조각마다 \ufeff 를 붙임)
const cnt = s => cn(content().textContent, s);
// 하루치 v20 검수: 못 넣은 조각의 '들어왔나' (g 가 남김 — f 가 ② 본문 누름 뒤 붙여넣기 전에 다시 봄 · 늦게 들어왔으면 붙이지 않음 · 두 벌이면 멈춤)
// 12/26 밤 검수: Q = 이 글에서 글 조각 하나가 에디터 길로 끝내 안 들어감(② 본문 누름으로 감) → 남은 글 조각은 10초씩 기다리지 않고 바로 누른 뒤 붙여넣기 길
let L, Q;
const g = async p => {
  let c;
  L = 0;
  if (!seek() || Q && p.k == 'text') return false;
  if (p.k == 'text') {
    const ch = kids(p.html);
    const b = ch.find(e => !/^(P|H[1-6]|DIV)$/.test(e.tagName) || e.querySelector('img,table,iframe,video'));
    if (!ch.length || b) return Y = 'TX:' + b?.tagName, false;
    c = tc(ch.map(e => par(e, p.align == 'center')));
  } else if (p.k == 'quote') c = tc(kids(p.html).map(e => par(e)), p.h ? 'default' : 'quotation_postit', 'quotation');
  else if (p.k == 'rule') c = {id: id(), layout: p.L ? 'line1' : 'default', align: 'center', '@ctype': 'horizontalLine'};
// 링크 카드는 꾸미기 원래 길(툴바) — 그 전에 에디터 커서를 맨 끝으로 (v21 · 사진은 꾸미기 pic 이 f.i 로)
  else return p.k == 'card' && !await end() && (p.x = 1), false;
// v23: 인용구도 끝 줄로 셈 (1.81.0 에서 새 id 를 못 셌음 · 인용구가 글로 바뀌어 들어가도 또 넣지 않게) · 빈 줄만인 글 조각(보이는 글 없음)은 던지지 않았으면 들어간 것 (1.81.0 은 사진 뒤 빈 글에 합침 — 새 id 가 없어 TX:W4 · 빈 줄은 다시 넣거나 붙일 것이 없음)
//   넓은 확인 bc: 조각 첫 줄·끝 줄의 뒤 12자가 화면 전체 글(D.body)·모형에 늘었나 — 다시 넣기 전에 한 번 더 봄 (어디든 들어갔으면 또 넣지 않음)
  const q0 = quotes(), l0 = lines(), ln = (p.lines ?? []).filter(tz), pr = ln.at(-1)?.slice(0, 20) ?? '', n0 = pr && cnt(pr), m0 = pr && mc(pr), i0 = new Set(cs().map(x => x.id)),
    ws = ln[0] ? [ln[0], ln.at(-1)].map(s => tz(s).slice(-12)) : [], bc = () => ws.map(s => cn(D.body.textContent, s) + mc(s)), b0 = bc();
// 들어간 벌 수 d — 글 조각은 조각 끝 줄이 모형(mc)·화면(cnt)에 는 수 (하루치 v20: 앞 글 부품·빈 첫 칸에 합쳐져 새 id 가 없어도 · v20 검수: 새 id 만으로는 안 셈 —
//   에디터가 스스로 붙이는 부품(사진 뒤 빈 글 등)을 글이 들어간 것으로 보지 않게) · 인용구·선은 전에 없던 id 의 같은 종류 부품 수
  const d = o => pr ? Math.max(o ? 0 : mc(pr) - m0, cnt(pr) - n0) : cs().filter(x => !i0.has(x.id) && x['@ctype'] == c['@ctype']).length || p.k == 'text',
    has = () => d() > 0 || bc().some((v, i) => v > b0[i]),
// 한 벌에 든 그 줄 수 (조각 안에 같은 끝 줄이 또 있으면 한 벌로도 2번 늚 — 두 벌로 잘못 보지 않게)
    k = pr ? cn(ln + '', pr) : 1;
  let y;
  const ap = async x => { let e = 'W'; try { add(x); } catch (r) { e = r; } return await wait(has, e == 'W' ? 1e4 : 9) || (y ??= 'TX:' + e + cs().length + dg(), !1); };
// 들어왔나 (두 벌 셈은 화면(cnt)만 — 12/26 밤 검수: 모형 JSON 셈은 꾸밈 자리에서 어긋날 수 있음 · 두 벌이면 멈춤 — 늦게 들어온 첫 부품 + 꾸밈 뺀 부품 · 또는 + 붙여넣기 · 발행 안 함) — 꾸밈 뺀 다시 넣기 뒤 · f 의 ② 본문 누름 뒤 (L)
  L = () => d(1) > k && R.bad.push('같은 글 두 번 들어감') || has();
// 10초 안에 안 들어갔으면 (v20 검수: 7 → 10초 — 늦은 것과 안 받은 것은 구별이 안 됨 · 늦은 첫 부품 위에 또 넣지 않게 · 던졌으면 한 번만 다시 봄)
//   글자 꾸밈을 뺀 같은 글(문단 정렬만 남김 — pl)로 한 번 더 · 들어가면 메모 'TX:…>P' · 2초 뒤 두 벌인지 봄 (첫 부품이 그 사이 늦게 들어왔으면 멈춤)
// v23 (주인 12/27 13:0x '마감 시계 두 번'): 같은 조각을 에디터 길로 다시 넣지 않음 — 1.81.0 의 TX:W 는 안 받은 것이 아니라 들어간 것을 못 센 것이었음 (꾸밈 거절 아님) ·
//   10초 뒤 4초 더 봄 (넓은 확인까지 — 어디든 들어갔으면 들어간 것) · 그래도 없으면 다시 넣기 대신 ② 본문 한 번 누름 길 (f — 누른 뒤 붙이기 전에 L 로 또 봄 · 두 벌이면 멈춤)
  if (!await ap(c) && !await wait(has, 4e3)) return Y = y, Q = pr, false;
  const ok = await wait(() => p.k == 'quote' ? newOf(quotes, q0) : p.k == 'rule' ? newOf(lines, l0) : !pr || cnt(pr) > n0, 4000);
  if (p.k == 'quote') R.quotes[1]++, ok && R.quotes[0]++;
  if (p.k == 'rule') R.lines[1]++, ok && R.lines[0]++;
  if (!ok) R.bad.push('에디터 속 ' + p.k + ' 화면에 안 보임');
  R.api = (R.api || 0) + 1;
  await S(200);
  return true;
};
// 못 넣은 큰 따옴표 소제목은 꾸미기 원래 길(포스트잇)로 가므로 원래 차례(R.want)도 포스트잇으로
// 하루치 v19 (주인 12/26 13:10 진짜 아이패드 v18 — 제목 칸에 본문 첫 문단 · 본문 빈 칸 · '제목 칸에 들어감'): f.t 로 제목을 넣은 글(T)에서 글 조각을 에디터 길이 안 받으면
//   꾸미기 원래 붙여넣기로 가는데, 그때 에디터 커서는 아직 제목 칸(setDocumentTitle 뒤) · 누른 적 없는 화면이라 붙여넣기는 제목으로 가거나 버려짐.
//   → (글·포스트잇 조각) 붙여넣기 전에 사진과 같은 ② 본문 한 번 누름(bd — 그 글에서 한 번 · 누른 뒤 커서를 본문 끝으로 end) · 까닭은 메모 '에디터 길 TX:…' (안 누르면 붙이지 않고 '글 안 들어감: TX:…' — 그 글은 멈춤)
//   (두 번 누름 길·꾸미기 책갈피는 T 가 없어 그대로)
// v20 검수: 누름을 기다리는 사이(10분까지) 에디터 길 부품이 늦게 들어왔으면(L) 붙여넣지 않음 (두 벌이면 멈춤 — g 의 L)
const f = async p => { const ok = await g(p); if (!ok && p.h) p.h = 0, R.want = want(ps); return ok || /xt|qu/.test(p.k) && T && (H ? 0 : R.notes.push('에디터 길 ' + Y), await bd() ? L && L() : R.bad.push('글 안 들어감: ' + Y)); };
// 제목: 빈 글(모형 제목·본문 모두 빈)에서만 · 넣은 뒤 모형·화면 모두 그 제목일 때만 true
// (v21~v17 은 사진 넣기 명령·INSERT_IMAGES_TYPE 이 없는 에디터면 false 였음 — v18 부터 안 봄: 사진은 f.i 가 장마다 길을 고름)
// v17: 에디터가 늦게 생기면 8초까지 기다림 · 못 탄 까닭은 Y (f.y) · 빈 글이 아니면 바로 false · 화면에 안 보이면 그 에디터를 버림 (E = null · X)
f.t = async t => {
  const z = tz(t), m = () => tz(E.getDocumentTitle()), d = () => tz(qa(D, '.se-text-paragraph').filter(inTitle).map(real).join(''));
  try {
    if (!await wait(seek, 8e3) || (Y = m() ? 'TT' : E.isEmptyDocumentContent() ? '' : 'BD')) return false;
    E.setDocumentTitle(t);
    T = await wait(() => m() == z && d() == z, 4e3);
    if (!T) Y = 'SC:' + (m() == z) + (d() == z), E = null, X = 1;
  } catch (e) { Y = 'X:' + e, E = null, X = 1; }
  return !!T;
};
// v24: 60자 자르기 뺌 (주소 자리 — 하루치가 메모·멈춤 글을 300자로 자름)
f.y = () => Y;
// v21: 에디터 커서를 제목 칸으로 (focusTitle — 누름 없이) → 꾸미기 titleMid 의 도구줄 '가운데'가 제목에 먹음 (진짜 SE ONE 2.21.0 모의 화면: 제목 부품 align center)
f.f = () => { try { return E.focusTitle(), 1; } catch (e) {} };
// v18 (주인 12/26 03:04 진짜 아이패드 v17 — '① 제목 칸을 한 번 눌러 주세요 · 에디터 길 IM:INSERT_IMAGES,INSERT_IMAGE_FILES,(주소로 넣는 명령)' — 머리말):
//   진짜 에디터의 IMAGE 표에는 INSERT_IMAGES_TYPE 이 없음 — v17 f.t 가 그 열쇠가 없다고 글 전체를 예전 두 번 누름으로 돌렸음. v18: 사진 명령 표가 어떻든 제목·글은 에디터 길 (f.t 는 표를 안 봄).
//   사진 한 장: ① INSERT_IMAGE_FILES 에 {data: [{file}]} — 공개 2.21.0 묶음에서 insertImagesCommand 가 type file 일 때 {data} 만 그대로 넘기는 바로 그 명령 (insertImagesByFileCommand · 옛·새 표 모두에 있음)
//     ② (그 열쇠가 없거나 안 들어갔으면) INSERT_IMAGES 에 {type: 'file', data: [{file}]} — v21 꼴 ('file' 은 INSERT_IMAGES_TYPE.FILE 의 값).
//   그 글에서 처음 쓰는 명령은 사진 칸(.se-component.se-image — 에디터가 모형의 사진 부품을 그린 것)이 늘었는지 10초까지 보고, 늘었으면 그 명령을 기억(P) → 다음 사진은 넘기고 바로 1 (올라가기는 꾸미기 pic 이 기다림).
//     명령이 오류(던짐·거절)면 바로 다음 것 · 10초 뒤에도 사진 칸이 그대로일 때만 다음 것 (다음 것으로 가기 전에 한 번 더 셈 — 늦게 들어온 사진 위에 또 넣지 않게).
//   둘 다 안 되면 그 사진만 꾸미기 원래 파일 붙여넣기 (0 — 커서는 end() 로 본문 맨 끝 · P = 1 이라 그 글의 다음 사진은 명령을 다시 부르지 않고 바로 붙여넣기) — 글 전체를 두 번 누름으로 돌리지 않음.
//     누름 없는 길(f.t 로 제목을 넣은 글)이면 붙여넣기 전에 하루치가 본문을 한 번만 눌러 달라고 함 (f.h = 하루치의 '② 본문을 한 번 눌러 주세요' — 누른 적 없는 화면의 붙여넣기는 에디터가 버림 · 그 글에서 한 번).
//   탄 길은 메모에 (R.notes '에디터 길 IMAGE_FILES' · 'IMAGES' · 'IMP …' → 하루치 done 메모 · 할 일 탭 '하루치 끝 (에디터 길 …)') — 다음 진짜 기기 시험에서 어느 길이었는지 보이게.
// v18 검수 (12/26): 붙여넣기로 간 까닭도 남김 — 'IMP F:<INSERT_IMAGE_FILES 오류 글 24자 · 0 = 오류 없이 10초 동안 사진 칸이 안 생김> I:<INSERT_IMAGES 같은 꼴>' (표에 없는 명령은 안 적음 · 표가 아예 없으면 'IMP').
//   이 글은 f.y 로도 읽힘 (하루치가 ② 본문 누름 안내 줄·멈춤 줄·못 넣음 메모·끝 요약에 붙임 — 붙여넣기도 안 됐거나 글이 보류돼도 까닭이 화면에 남게).
//   본문 누름을 10분 동안 안 했으면(f.h 가 false) 그 사진과 그 글의 다음 사진은 붙여넣지 않음 (2 — 누른 적 없는 화면에 붙여넣지 않음) ·
//   누른 뒤에는 커서를 다시 본문 맨 끝으로 (end — 주인이 누른 자리가 글 가운데일 수 있음) · 누르는 사이 늦게 들어온 사진이 있으면 붙여넣지 않음 (1) ·
//   기억한 명령이 나중에 던지면 그때 (아직 안 눌렀으면) 본문 누름을 부탁하고 붙여넣기.
// v18 검수 2: 커서를 본문 끝에 못 두면(end — getSelection·focusComponentById 가 진짜 기기에서 안 돌 수 있음) 명령은 건너뛰고 까닭 'IMP E' → 같은 ② 본문 누름 → 붙여넣기 (누름 없는 길만 · 누른 길은 0)
// 돌려주는 값: 1 (true) 넘김 · 0 못 넘김 → 꾸미기 원래 길(파일 붙여넣기) · 2 붙여넣지도 않음 ('사진 안 들어감' — 커서를 본문 끝에 못 뒀고 누름 없는 길 · 본문 누름을 안 함)
let P, H;
// 붙여넣기 전 본문 누름 (누름 없는 길만 · 그 글에서 한 번 — H 1 누름 · 2 안 누름) → 붙여도 되면 1 (커서를 본문 끝으로)
const bd = async () => (H ??= !f.h || await f.h() ? 1 : 2) < 2 && (await end(), 1);
f.i = async file => {
  const e = seek() && await end(), data = [{file}], n = nImg();
  if (!e && !T) return !1;
  Y = e ? 'IMP' : 'IMP E';
  for (const k of ['INSERT_IMAGE_FILES', 'INSERT_IMAGES']) if (e && (P ? P == k : IM[k])) {
    let b = 0;
    try { Promise.resolve(E.execCommand(IM[k], k[13] ? {data} : {type: 'file', data})).catch(e => b = e); } catch (e) { b = e; }
    if (P ? !b : (await wait(() => b || nImg() > n, 1e4), nImg() > n && R.notes.push('에디터 길 ' + (P = k).slice(7)))) return !0;
    Y += ' ' + (k[13] || 'I') + ':' + (b?.message || '' + b).slice(0, 24);
  }
  if (!+P) R.notes.push('에디터 길 ' + Y), P = 1;
  return await bd() ? nImg() > n : 2;
};
return f;
})()
