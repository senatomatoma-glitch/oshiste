const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const PAGE_ALL = require('./oshiste_page_helper.js').fullPageHtml();  // ① 인라인 40장 + 지연 로딩 청크 카드 전체
const DATA = JSON.parse(read('data/idol_planner_events.json'));

const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;
const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;

/*
 * 🎫 카드 티켓 판매 일정(ticketSales)·당일권(워크인) 표시 + PR 신청 배너 회귀 테스트.
 *  - 카드 본문 1줄 요약 + 「상세 · 팁」 판매 일정 블록이 실제 HTML 에 렌더된다.
 *  - 정직 원칙: 확인된 값만. 미확인(unknown) 카드가 가능/불가를 단정하지 않는다.
 *  - PR 배너는 필터 바(active-strip) 아래 · 첫 카드 위에, 같은 탭 ads.html 링크로 놓인다.
 */

const cards = () => PAGE_ALL.match(/<article class="ticket[\s\S]*?<\/article>/g) || [];
function cardById(id) {
  return cards().find((b) => b.includes(`data-id="${id}"`)) || '';
}
// 2026-12-28 T-402: 판매 상태 배지는 생성 시각(JST) 기준으로 바뀐다(예: 12/28 19:00 일반 판매 개시 → upcoming→open,
// 선행 추첨 17:59 마감 → open→closed). 시각이 지나면 깨지던 고정 문자열 대신 현재 시각 기준 기대 배지를 계산한다.
function saleBadge(startIso, endIso) {
  const t = Date.now();
  const st = t < Date.parse(startIso) ? 'upcoming' : (t <= Date.parse(endIso) ? 'open' : 'closed');
  const label = { open: ['판매 중', '受付中'], upcoming: ['예정', '開始前'], closed: ['마감', '終了'] }[st];
  return `<span class="sale-badge ${st}" data-ko="${label[0]}" data-ja="${label[1]}">`;
}

test('모든 카드에 판매 1줄(sale-line)이 하나씩 · walkIn 칩이 데이터와 정확히 일치', () => {
  const list = cards();
  assert.equal(list.length, DATA.count);
  assert.ok(list.length > 100, 'count=' + list.length);
  assert.equal(PAGE_ALL.split('class="sale-line"').length - 1, list.length);
  for (const ev of DATA.events) {
    assert.ok(['ok', 'ng', 'unknown'].includes(ev.walkIn), ev.id + ' walkIn=' + ev.walkIn);
  }
  const countIn = (state) => DATA.events.filter((e) => e.walkIn === state).length;
  assert.equal(PAGE_ALL.split('class="sale-walkin ok"').length - 1, countIn('ok'));
  assert.equal(PAGE_ALL.split('class="sale-walkin ng"').length - 1, countIn('ng'));
  assert.equal(PAGE_ALL.split('class="sale-walkin unknown"').length - 1, countIn('unknown'));
  // 카드마다 sale-line 이 정확히 하나
  for (const block of list) {
    assert.equal(block.split('class="sale-line"').length - 1, 1, block.slice(0, 80));
  }
});

test('dcandy13: 카드 1줄(선행·일반) + 상세 팝업 전체 일정·상태 배지·당일권 미확인', (t) => {
  const ev = DATA.events.find((e) => e.id === 'portal-tick-2d5131c440');
  if (!ev) {
    // 2026-12-28 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠지면 검사할 카드가 없다.
    t.skip('event rolled over (ended)');
    return;
  }
  assert.ok(ev, 'dcandy13 event in data');
  assert.equal(ev.artistJa, 'デスキャンディpresents『その飴を舐めたら死ぬ。』');
  const card = cardById('portal-tick-2d5131c440');
  assert.ok(card, 'dcandy13 card in idol-stay.html');
  // 카드 1줄
  assert.ok(card.includes('class="sale-line" data-walkin="unknown"'));
  assert.ok(card.includes('data-ko="🎫 선행 12/26~12/28 · 일반 12/28~1/14"'));
  assert.ok(card.includes('data-ja="🎫 先行 12/26~12/28・一般 12/28~1/14"'));
  assert.ok(card.includes('class="sale-walkin unknown" data-ko="당일권 확인 필요" data-ja="当日券要確認"'));
  // 상세 팝업: 판매 일정 섹션
  assert.ok(card.includes('class="sale-box" data-walkin="unknown"'));
  assert.ok(card.includes('data-ko="🎫 티켓 판매 일정" data-ja="🎫 チケット販売日程"'));
  assert.ok(card.includes('data-ko="선행 추첨" data-ja="先行抽選"'));
  assert.ok(card.includes(saleBadge('2026-12-26T22:00:00+09:00', '2026-12-28T17:59:00+09:00')));
  assert.ok(card.includes('<span class="sale-row-time">2026/12/26 22:00 ~ 2026/12/28 17:59</span>'));
  assert.ok(card.includes('data-ko="일반 판매" data-ja="一般販売"'));
  assert.ok(card.includes(saleBadge('2026-12-28T19:00:00+09:00', '2027-01-14T18:00:00+09:00')));
  assert.ok(card.includes('<span class="sale-row-time">2026/12/28 19:00 ~ 2027/1/14 18:00</span>'));
  // 당일권(워크인) 행: 언급이 없으므로 '공식 확인 필요'
  assert.ok(card.includes('data-ko="당일권(워크인)" data-ja="当日券（当日入場）"'));
  assert.ok(card.includes('class="sale-walkin-val unknown" data-ko="공식 확인 필요" data-ja="公式情報で要確認"'));
  // 2026-12-31: 당일권 미확인은 위 walkin 행(公式情報で要確認)이 말하므로 안내문은 반복하지 않는다
  assert.ok(!card.includes('data-ko="당일권 여부는 공식 페이지에서 확인해 주세요."'));
  assert.ok(!card.includes('data-ja="当日券の有無は公式ページでご確認ください。"'));
  // 미확인인데 가능/불가로 단정하지 않는다
  assert.ok(!card.includes('당일권 가능'));
  assert.ok(!card.includes('당일권 없음'));
  // 기존 티켓 링크 버튼은 그대로 유지
  assert.ok(card.includes('href="https://ticketdive.com/event/dcandy13"'));
});

test('정직 원칙: 미확인 카드는 단정 없음 · 확인된 카드만 근거(note)를 싣는다', () => {
  const list = cards();
  const unknownCards = list.filter((b) => b.includes('class="sale-line" data-walkin="unknown"'));
  const okCards = list.filter((b) => b.includes('class="sale-line" data-walkin="ok"'));
  const ngCards = list.filter((b) => b.includes('class="sale-line" data-walkin="ng"'));
  assert.equal(unknownCards.length + okCards.length + ngCards.length, list.length);

  for (const block of unknownCards) {
    assert.ok(!block.includes('data-ko="당일권 가능"'), 'unknown 카드에 가능 표시');
    assert.ok(!block.includes('data-ko="당일권 없음"'), 'unknown 카드에 불가 표시');
    assert.ok(!block.includes('sale-walkin-note'), 'unknown 카드에 근거 없음');
  }
  // ok/ng 카드는 확인된 짧은 근거(ja/ko)를 반드시 동반한다
  const withNote = DATA.events.filter((e) => e.walkIn === 'ok' || e.walkIn === 'ng');
  for (const ev of withNote) {
    assert.ok(ev.walkInNoteJa, ev.id + ' noteJa missing');
  }
  for (const block of okCards.concat(ngCards)) {
    assert.ok(block.includes('sale-walkin-note'), 'note missing');
    assert.ok(block.includes('data-ja="根拠: '), 'ja note prefix missing');
  }
  // 판매 일정이 전혀 없는 카드는 '공식 페이지 확인' 1줄
  const none = DATA.events.filter((e) => !e.ticketSales && !e.validFrom);
  assert.ok(none.length > 0);
  assert.equal(PAGE_ALL.split('data-ko="🎫 공식 페이지 확인" data-ja="🎫 公式ページで確認"').length - 1, none.length);
  // 판매 회차가 있는 카드는 모두 회차 줄을 렌더한다
  const withSales = DATA.events.filter((e) => e.ticketSales && e.ticketSales.length);
  assert.ok(withSales.length > 100);
  for (const ev of withSales.slice(0, 40)) {
    const card = cardById(ev.id);
    assert.ok(card.includes('class="sale-box"'), ev.id);
    assert.ok(card.includes('class="sale-row"'), ev.id);
  }
});

test('KO/JA 쌍 언어 순도 — KO에 일본어 0건 · JA에 한글 0건', () => {
  let pairs = 0;
  for (const m of PAGE_ALL.matchAll(/data-ko="([^"]*)" data-ja="([^"]*)"/g)) {
    pairs += 1;
    assert.ok(!JA.test(m[1]), 'KO has JA: ' + m[1]);
    assert.ok(!HANGUL.test(m[2]), 'JA has Hangul: ' + m[2]);
  }
  assert.ok(pairs > 500, 'pairs=' + pairs);
  // 새 UI 문구의 JA 표기 (데이터에 해당 상태가 있을 때만)
  const pairsByState = [
    ['ok', '당일권 가능', '当日券あり'],
    ['ng', '당일권 없음', '当日券なし'],
    ['unknown', '당일권 확인 필요', '当日券要確認'],
  ];
  for (const [state, ko, ja] of pairsByState) {
    if (!DATA.events.some((e) => e.walkIn === state)) continue;
    assert.ok(PAGE_ALL.includes(`data-ko="${ko}" data-ja="${ja}"`), `${ko}/${ja}`);
  }
  if (DATA.events.some((e) => e.walkIn === 'unknown')) {
    assert.ok(PAGE_ALL.includes('data-ko="공식 확인 필요" data-ja="公式情報で要確認"'));
  }
  if (DATA.events.some((e) => e.walkIn === 'ok')) {
    assert.ok(PAGE_ALL.includes('data-ko="가능" data-ja="あり"'));
  }
});

test('템플릿: 판매 일정·PR 배너 스타일 + data-ko/data-ja 언어 전환 경로', () => {
  for (const needle of ['.sale-line {', '.sale-walkin.ok', '.sale-walkin.ng', '.sale-walkin.unknown',
    '.sale-box {', '.sale-row-time', '.sale-walkin-note', '.pr-banner {', '.pr-badge', '.pr-title', '.pr-cta',
    'document.querySelectorAll("[data-ko][data-ja]")']) {
    assert.ok(TPL.includes(needle), needle);
  }
  // 새 스타일은 미니앱 동기화 블록(IDOL_EVENT_INFO) 바깥 — 덮어쓰이지 않는다
  assert.ok(TPL.indexOf('/* OSHISTE_TICKET_SALES') > TPL.indexOf('/* /IDOL_EVENT_INFO */'));
  assert.ok(TPL.indexOf('/* OSHISTE_PR_BANNER') > TPL.indexOf('/* /IDOL_EVENT_INFO */'));
  // 모바일 폭 보정 미디어쿼리 + 한글 단어 중간 줄바꿈 방지(keep-all)
  assert.ok(TPL.includes('.sale-line { font-size: 10.5px; padding: 4px 8px;'));
  assert.ok(TPL.includes('.pr-title { order: 3; flex: 1 1 100%; font-size: 13px; line-height: 1.45; }'));
  assert.ok(TPL.includes('.pr-badge { order: 1; font-size: 11px; padding: 4px 10px; }'));
  assert.ok(TPL.includes('.pr-cta { order: 2; margin-left: auto; font-size: 12.5px; padding: 3px 11px; border-radius: 999px; border: 1.5px solid #f2789b; background: #fff; }'));
  assert.ok(TPL.includes('word-break: keep-all;'));
});

test('PR 배너: 필터 바(active-strip) 아래 · 첫 카드 위 · 같은 탭 ads.html 링크', () => {
  // 템플릿
  const iFilters = TPL.indexOf('id="active-strip"');
  const iBanner = TPL.indexOf('class="pr-banner"');
  const iCards = TPL.indexOf('<!--IDOL_CARDS-->');
  const iMain = TPL.indexOf('<main class="list" id="list">');
  const iSectionEnd = TPL.indexOf('</section>', iFilters);
  assert.ok(iFilters > 0 && iSectionEnd > iFilters && iBanner > iSectionEnd && iMain > iBanner && iCards > iMain,
    [iFilters, iSectionEnd, iBanner, iMain, iCards].join(','));
  // 페이지: 배너 1개, active-strip 뒤 · 첫 카드 앞
  assert.equal(PAGE_ALL.split('class="pr-banner"').length - 1, 1);
  const pBanner = PAGE_ALL.indexOf('class="pr-banner"');
  const pStrip = PAGE_ALL.indexOf('id="active-strip"');
  const pFirstCard = PAGE_ALL.indexOf('<article class="ticket');
  assert.ok(pStrip > 0 && pBanner > pStrip && pFirstCard > pBanner, [pStrip, pBanner, pFirstCard].join(','));
  // 배너와 첫 카드 사이에 다른 카드가 끼지 않는다
  assert.ok(PAGE_ALL.slice(pBanner, pFirstCard).includes('href="ads.html"'));
  // 같은 탭 이동(새 창 아님) + 문구 KO/JA
  const anchor = PAGE_ALL.match(/<a class="pr-banner"[\s\S]*?<\/a>/)[0];
  assert.ok(anchor.includes('href="ads.html"'));
  assert.ok(!anchor.includes('target="_blank"'));
  for (const needle of [
    'data-ko="PR · 홍보" data-ja="PR · 広告"',
    'data-ko="공연·이벤트 홍보 신청 — 목록 상위에 배치해 드립니다" data-ja="公演・イベントPR掲載 — 一覧の上位に固定表示します"',
    'data-ko="신청하기 →" data-ja="申し込む →"',
  ]) assert.ok(anchor.includes(needle), needle);
  // 배너는 카드 수(#list .ticket)에 끼지 않는다 — <main id="list"> 바깥
  assert.ok(pBanner < PAGE_ALL.indexOf('<main class="list" id="list">'));
});
