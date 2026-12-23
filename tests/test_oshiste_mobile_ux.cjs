const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');

function makeEl(id, extra) {
  const cls = new Set();
  const listeners = {};
  const el = {
    id: id || '', hidden: false, dataset: {}, style: {}, innerHTML: '', textContent: '', value: '',
    title: '', className: '', children: [], parentNode: null,
    classList: {
      toggle(c, on) { const want = on === undefined ? !cls.has(c) : !!on; if (want) cls.add(c); else cls.delete(c); return want; },
      add(c) { cls.add(c); }, remove(c) { cls.delete(c); }, contains(c) { return cls.has(c); },
    },
    setAttribute() {}, getAttribute() { return null; }, removeAttribute() {},
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    _listeners: listeners,
    dispatch(type, ev) { (listeners[type] || []).forEach((fn) => fn(ev || {})); },
    querySelector() { return null; }, querySelectorAll() { return []; },
    appendChild(child) { el.children.push(child); if (child) child.parentNode = el; return child; },
    insertAdjacentElement() {}, remove() {}, click() {}, closest() { return null; },
  };
  return Object.assign(el, extra || {});
}

/* 템플릿 첫 번째 <script>(필터·페이징·모바일 필터 UX)를 최소 DOM 스텁 위에서 실행한다. */
function loadRuntime(cardSpecs) {
  const cards = (cardSpecs || []).map((spec) => {
    const id = spec.id;
    const star = makeEl('star-' + id);
    return {
      dataset: Object.assign({
        id: id, cat: 'kpop', target: 'idol', region: 'osaka', month: '2026-12', format: 'solo',
        auto: '0', user: '0', search: 'artist venue osaka', start: '2026-12-01', end: '2026-12-01',
      }, spec.dataset || {}),
      hidden: false,
      querySelector(sel) { return sel === '[data-fav]' ? star : null; },
      querySelectorAll() { return []; },
      insertAdjacentElement() {},
    };
  });
  const strips = [0, 1, 2].map((i) => makeEl('strip-' + i));
  const els = {};
  const ids = ['list', 'empty', 'stat-fav', 'stat-total', 'stat-osaka', 'stat-chika', 'auto-toggle',
    'user-toggle', 'fav-toggle', 'quick-filters', 'format-filters', 'cat-filters', 'region-filters',
    'oshi-bar', 'oshi-chips', 'search', 'clear-search', 'pager', 'load-more', 'lang-toggle',
    'pill-row', 'active-strip', 'summary-text', 'sheet-sub', 'sheet-apply-label', 'filter-sheet',
    'sheet-scrim', 'sheet-close', 'sheet-apply', 'sheet-reset',
    'region-zero', 'region-zero-chips', 'cat-zero', 'cat-zero-chips', 'format-zero', 'format-zero-chips',
    'quick-zero', 'quick-zero-chips', 'month-zero', 'month-zero-chips'];
  ids.forEach((id) => { els[id] = makeEl(id); });
  els['load-more'].dataset = { ko: '더 보기', ja: 'もっと見る' };
  els['active-strip'].hidden = true;
  els['month-tabs'] = makeEl('month-tabs');
  els['month-tabs'].dataset = { default: '2026-12' };
  els['pager'].hidden = true;
  const statLabels = [0, 1, 2, 3].map((i) => makeEl('stat-lbl-' + i));
  const store = {};
  const documentElement = {
    attrs: { 'data-lang': 'ko' },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
  };
  const document = {
    getElementById(id) { return els[id] || (els[id] = makeEl(id)); },
    querySelectorAll(sel) {
      if (sel === '#list .ticket') return cards;
      if (sel === '#list .aff-inline') return strips;
      if (sel === '.stats .stat-lbl') return statLabels;
      return [];
    },
    querySelector() { return null; },
    createElement(tag) { return makeEl(tag); },
    addEventListener() {},
    documentElement,
    body: makeEl('body'),
  };
  const ctx = {
    document,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); },
      removeItem(k) { delete store[k]; },
    },
    TextEncoder, Date, Math, JSON, String, Number, Array, Object, Set, Map, console,
    parseInt, isNaN, RegExp, decodeURIComponent, encodeURIComponent,
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  vm.runInContext(m[1], ctx);
  return { ctx, cards, els, documentElement, store };
}

test('모바일 필터 UX 마크업·CSS: 요약 바 · 필 1행 · 활성 칩 스트립 · 바텀시트 드로어', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    for (const needle of [
      'id="summary-bar"', 'id="summary-text"', 'id="fav-toggle" class="fav-toggle summary-fav"',
      'class="hero-board top-board" href="board.html"', 'data-ko="🎫 티켓 양도·교환 게시판" data-ja="🎫 チケット譲渡・交換 掲示板"',
      'id="pill-row"', 'id="pill-region"', 'id="pill-genre"', 'id="pill-month"', 'id="pill-more"',
      'data-open-sheet="region"', 'data-open-sheet="genre"', 'data-open-sheet="month"', 'data-open-sheet="more"',
      'id="active-strip"', 'id="filter-sheet" role="dialog"', 'id="sheet-scrim"', 'id="sheet-close"',
      'id="sheet-reset"', 'id="sheet-apply"', 'id="sheet-apply-label"', 'id="sheet-sub"',
      'id="fgroup-region"', 'id="fgroup-genre"', 'id="fgroup-month"', 'id="fgroup-format"', 'id="fgroup-more"',
      'id="region-zero"', 'id="region-zero-chips"', 'id="cat-zero"', 'id="cat-zero-chips"',
      'id="format-zero"', 'id="format-zero-chips"', 'id="quick-zero"', 'id="quick-zero-chips"',
      'id="month-zero"', 'id="month-zero-chips"', 'class="zero-lbl" data-ko="0건" data-ja="0件"',
      'data-ko="필터" data-ja="絞り込み"', 'data-ko="초기화" data-ja="リセット"',
      'data-ko="지역" data-ja="地域"', 'data-ko="장르" data-ja="ジャンル"', 'data-ko="시기" data-ja="時期"',
      'data-ko="형식" data-ja="形式"', 'data-ko="취향" data-ja="こだわり"',
      'class="toggles" id="source-filters"',
    ]) assert.ok(text.includes(needle), [name, needle]);

    // CSS
    for (const needle of [
      '.summary-bar {', '.pill-row {', '.pill.on {', '.active-strip {', '.achip {', '.reset-chip {',
      '.filter-sheet {', 'body.sheet-open .filter-sheet { transform: translateY(0);',
      '.chips.zero .chip', '.fg-zero[hidden] { display: none !important; }',
      '@media (min-width: 900px) {', 'body.sheet-open .filter-sheet { transform: translate(-50%, 0); }',
    ]) assert.ok(text.includes(needle), [name, needle]);

    // 시트 안에 필터 칩·월별 탭이 들어간다(위쪽 컨트롤에는 검색·필·활성 칩만)
    const sheetAt = text.indexOf('id="filter-sheet"');
    assert.ok(sheetAt > 0, name);
    for (const id of ['id="region-filters"', 'id="cat-filters"', 'id="quick-filters"', 'id="month-tabs"',
      'id="format-filters"', 'id="source-filters"', 'id="auto-toggle"', 'id="user-toggle"']) {
      assert.ok(text.indexOf(id) > sheetAt, [name, id]);
    }
    // 티켓 게시판 링크는 필터 칩에서 헤더로 옮겼다
    assert.ok(!text.includes('class="chip board-link"'), name);
  }
  // 상단 컨트롤(.controls)에는 검색·필 1행·활성 칩 스트립만 남는다
  const controls = TPL.split('<section class="controls"')[1].split('</section>')[0];
  assert.ok(controls.includes('id="search"'));
  assert.ok(controls.includes('id="pill-row"'));
  assert.ok(controls.includes('id="active-strip"'));
  assert.ok(!controls.includes('id="cat-filters"'));
  assert.ok(!controls.includes('id="region-filters"'));
  assert.ok(!controls.includes('id="month-tabs"'));
});

test('모바일 필터 UX 런타임: 요약 바·활성 칩·시트 문구·리셋·언어 전환', () => {
  const cards = [];
  for (let i = 0; i < 20; i++) cards.push({ id: 'ev-' + i });
  const { ctx, els, documentElement } = loadRuntime(cards);
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>20</b>건 표시');
  assert.equal(els['fav-toggle'].textContent, '♡ 즐겨찾기 0');
  assert.equal(els['active-strip'].hidden, false);
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="month"'));
  assert.ok(els['active-strip'].innerHTML.includes('<span class="x" aria-hidden="true">×</span>'));
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="reset"'));
  assert.equal(els['sheet-sub'].innerHTML, '1개 조건 적용 · <b>20</b>건');
  assert.equal(els['sheet-apply-label'].innerHTML, '<b>20</b>건 보기');

  // 바텀시트 열기/닫기
  ctx.setSheetOpen(true);
  assert.equal(ctx.document.body.classList.contains('sheet-open'), true);
  ctx.setSheetOpen(false);
  assert.equal(ctx.document.body.classList.contains('sheet-open'), false);

  // 필터 적용 → 활성 칩·시트 문구 갱신
  ctx.applyRegionFilter('kobe');
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="region"'));
  assert.ok(els['sheet-sub'].innerHTML.startsWith('2개 조건 적용'));
  ctx.applyCatFilter('kpop', true);
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="cat"'));
  assert.equal(els['sheet-sub'].innerHTML, '3개 조건 적용 · <b>0</b>건');
  assert.equal(els['empty'].hidden, false);

  // 초기화 → 기본 월 필터까지 모두 풀고 전체 표시
  ctx.resetAllFilters();
  assert.equal(els['active-strip'].hidden, true);
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>20</b>건 표시');
  assert.equal(els['sheet-sub'].innerHTML, '0개 조건 적용 · <b>20</b>건');

  // JA 전환 → 문구가 전부 일본어
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshFilterUiLang();
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>20</b>件表示');
  assert.equal(els['fav-toggle'].textContent, '♡ お気に入り 0');
  assert.equal(els['sheet-apply-label'].innerHTML, '<b>20</b>件を表示');
  assert.ok(els['sheet-sub'].innerHTML.includes('つの条件に一致'));
  assert.ok(!/[가-힣]/.test(els['summary-text'].innerHTML + els['sheet-sub'].innerHTML + els['sheet-apply-label'].innerHTML));
});

test('모바일 필터 UX 생성 페이지: 상단 요약 바와 시트가 실제로 실려 있다', () => {
  const cards = PAGE.match(/<article class="ticket[^\"]*"[^>]*>/g) || [];
  assert.ok(cards.length >= 200);
  // 시트는 .wrap 바깥(카드 목록·푸터 뒤)에 있고, 아이디는 한 번만 나온다
  for (const id of ['summary-bar', 'pill-row', 'active-strip', 'filter-sheet', 'month-tabs', 'cat-filters',
    'region-filters', 'format-filters', 'quick-filters', 'source-filters']) {
    assert.equal(PAGE.split('id="' + id + '"').length - 1, 1, id);
  }
  assert.ok(PAGE.indexOf('id="filter-sheet"') > PAGE.indexOf('class="footer-card"'));
  assert.ok(PAGE.includes('function updateZeroGroups()'));
  assert.ok(PAGE.includes('function renderActiveStrip(shown)'));
  assert.ok(PAGE.includes('function refreshFilterPills()'));
  assert.ok(PAGE.includes('function resetAllFilters()'));
  assert.ok(PAGE.includes('if (typeof refreshFilterUiLang === "function") refreshFilterUiLang();'));
});
