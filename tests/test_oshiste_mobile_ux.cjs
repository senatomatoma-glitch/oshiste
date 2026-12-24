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
    attrs: {},
    setAttribute(k, v) { el.attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(el.attrs, k) ? el.attrs[k] : null; },
    removeAttribute(k) { delete el.attrs[k]; },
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
  // 토글 카드: data-auto-count / data-user-count + .t-sub 서브라벨 노드
  const autoSub = makeEl('auto-toggle-sub');
  const userSub = makeEl('user-toggle-sub');
  els['auto-toggle'].dataset = { autoCount: '3' };
  els['user-toggle'].dataset = { userCount: '1' };
  els['auto-toggle'].querySelector = (sel) => (sel === '.t-sub' ? autoSub : null);
  els['user-toggle'].querySelector = (sel) => (sel === '.t-sub' ? userSub : null);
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
  return { ctx, cards, els, subs: { autoSub, userSub }, documentElement, store };
}

test('こだわり 토글: 기본 OFF(회색·왼쪽) · 라벨 엄선만/팬 제보 · 클릭 시 ON(핑크)과 결과 갱신', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    for (const needle of [
      'id="auto-toggle" role="switch" aria-checked="false" aria-pressed="false"',
      'id="user-toggle" role="switch" aria-checked="false" aria-pressed="false"',
      '>厳選のみ</span>', '>編集部おすすめ</span>', '>ファン情報</span>',
      '.toggles .chip.toggle.on { border-color: var(--pink); background: var(--pink-soft);',
      '.toggles .chip.toggle.on::before { background-color: var(--accent); background-position: right 3px center; }',
    ]) assert.ok(text.includes(needle), [name, needle]);
    // 기본 상태에서 두 스위치 모두 OFF — ON 클래스가 마크업에 박혀 있지 않다
    assert.ok(!text.includes('chip toggle on toggle-card'), name);
    assert.ok(!text.includes('data-on-ja="全日程'), name);
    assert.ok(!text.includes('data-ko='), name);
  }

  // 자동 수집 5장 + 팬 제보 1장 + 엄선 14장 = 20장 (모두 2026-12)
  const specs = [];
  for (let i = 0; i < 20; i++) specs.push({ id: 't-' + i, dataset: i < 5 ? { auto: '1' } : (i === 5 ? { user: '1' } : {}) });
  const { ctx, els, subs, documentElement } = loadRuntime(specs);

  // 기본: 둘 다 OFF, 팬 제보 1장은 기본 숨김 → 19건 · 조건 1개(월)
  assert.equal(els['auto-toggle'].classList.contains('on'), false);
  assert.equal(els['user-toggle'].classList.contains('on'), false);
  assert.equal(els['auto-toggle'].getAttribute('aria-checked'), 'false');
  assert.equal(els['user-toggle'].getAttribute('aria-pressed'), 'false');
  assert.equal(subs.autoSub.textContent, '編集部おすすめ');
  assert.equal(subs.userSub.textContent, 'いまはオフ');
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>19</b>件表示');
  assert.equal(els['sheet-sub'].innerHTML, '1つの条件に一致 · <b>19</b>件');

  // 엄선만 ON → 자동 수집 5장 숨김 → 14건, 핑크 ON 상태·aria true·활성 칩 ‘엄선만’
  els['auto-toggle'].dispatch('click');
  assert.equal(els['auto-toggle'].classList.contains('on'), true);
  assert.equal(els['auto-toggle'].getAttribute('aria-checked'), 'true');
  assert.equal(els['auto-toggle'].getAttribute('aria-pressed'), 'true');
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>14</b>件表示');
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="auto"'));
  assert.ok(els['active-strip'].innerHTML.includes('厳選のみ'));
  assert.ok(els['sheet-sub'].innerHTML.startsWith('2つの条件'));
  // 엄선만 다시 OFF → 19건으로 복귀
  els['auto-toggle'].dispatch('click');
  assert.equal(els['auto-toggle'].classList.contains('on'), false);
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>19</b>件表示');

  // 팬 제보 ON → 엄선만 OFF 상태(19건)에 팬 제보 1장이 더해져 20건
  els['user-toggle'].dispatch('click');
  assert.equal(els['user-toggle'].classList.contains('on'), true);
  assert.equal(els['user-toggle'].getAttribute('aria-checked'), 'true');
  assert.equal(subs.userSub.textContent, 'オン・1件');
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>20</b>件表示');

  // 엄선만 ON + 팬 제보 ON → 자동 5장만 숨겨 15건
  els['auto-toggle'].dispatch('click');
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>15</b>件表示');

  // 초기화 → 기본 OFF 둘 다 · 19건 · 서브라벨 いまはオフ
  ctx.resetAllFilters();
  assert.equal(els['auto-toggle'].classList.contains('on'), false);
  assert.equal(els['user-toggle'].classList.contains('on'), false);
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>19</b>件表示');
  assert.equal(subs.userSub.textContent, 'いまはオフ');
});

test('모바일 필터 UX 마크업·CSS: 요약 바 · 필 1행 · 활성 칩 스트립 · 바텀시트 드로어', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    for (const needle of [
      'id="summary-bar"', 'id="summary-text"', 'id="fav-toggle" class="fav-toggle summary-fav"',
      'class="hero-board top-board" href="board.html"', '🎫 チケット譲渡・交換 掲示板',
      'id="pill-row"', 'id="pill-region"', 'id="pill-month"', 'id="pill-more"',
      'data-open-sheet="region"', 'data-open-sheet="month"', 'data-open-sheet="more"',
      'id="genre-strip"', 'id="cat-filters"', 'class="genre-lbl">ジャンル',
      'id="active-strip"', 'id="filter-sheet" role="dialog"', 'id="sheet-scrim"', 'id="sheet-close"',
      'id="sheet-reset"', 'id="sheet-apply"', 'id="sheet-apply-label"', 'id="sheet-sub"',
      'id="fgroup-region"', 'id="fgroup-month"', 'id="fgroup-format"', 'id="fgroup-more"',
      'id="region-zero"', 'id="region-zero-chips"', 'id="cat-zero"', 'id="cat-zero-chips"',
      'id="format-zero"', 'id="format-zero-chips"', 'id="quick-zero"', 'id="quick-zero-chips"',
      'id="month-zero"', 'id="month-zero-chips"', 'class="zero-lbl">0件',
      '絞り込み', 'リセット',
      '>地域<', '>ジャンル<', '>時期<', '>形式<', '>こだわり<',
      'class="toggles" id="source-filters"',
      'function queryParam(name)', 'function applyQueryFilters()',
    ]) assert.ok(text.includes(needle), [name, needle]);

    // CSS
    for (const needle of [
      '.summary-bar {', '.pill-row {', '.pill.on {', '.active-strip {', '.achip {', '.reset-chip {',
      '.filter-sheet {', 'body.sheet-open .filter-sheet { transform: translateY(0);',
      '.chips.zero .chip', '.fg-zero[hidden] { display: none !important; }',
      '.genre-strip {', '.genre-strip .chips-main {', '.genre-strip .chip.active {',
      '@media (min-width: 900px) {', 'body.sheet-open .filter-sheet { transform: translate(-50%, 0); }',
    ]) assert.ok(text.includes(needle), [name, needle]);

    // 장르 7칩은 시트 밖(메인 컨트롤)에 항상 펼쳐 있고, 시트에는 나머지(지역·시기·형식·취향)만 남는다.
    const sheetAt = text.indexOf('id="filter-sheet"');
    const genreAt = text.indexOf('id="cat-filters"');
    assert.ok(sheetAt > 0, name);
    assert.ok(genreAt > 0 && genreAt < sheetAt, name);
    assert.ok(!text.includes('id="fgroup-genre"'), name);
    assert.ok(!text.includes('id="pill-genre"'), name);
    for (const id of ['id="region-filters"', 'id="quick-filters"', 'id="month-tabs"',
      'id="format-filters"', 'id="source-filters"', 'id="auto-toggle"', 'id="user-toggle"']) {
      assert.ok(text.indexOf(id) > sheetAt, [name, id]);
    }
    // 티켓 게시판 링크는 필터 칩에서 헤더로 옮겼다
    assert.ok(!text.includes('class="chip board-link"'), name);
  }
  // 상단 컨트롤(.controls)에는 검색·장르 스트립·필 1행·활성 칩 스트립만 남는다(지역·시기는 접힌 시트 안)
  const controls = TPL.split('<section class="controls"')[1].split('</section>')[0];
  assert.ok(controls.includes('id="search"'));
  assert.ok(controls.includes('id="pill-row"'));
  assert.ok(controls.includes('id="active-strip"'));
  assert.ok(controls.includes('id="genre-strip"'));
  assert.ok(controls.includes('id="cat-filters"'));
  assert.ok(controls.indexOf('id="genre-strip"') < controls.indexOf('id="pill-row"'));
  assert.ok(!controls.includes('id="region-filters"'));
  assert.ok(!controls.includes('id="month-tabs"'));
});

test('모바일 필터 UX 런타임: 요약 바·활성 칩·시트 문구·리셋·언어 전환', () => {
  const cards = [];
  for (let i = 0; i < 20; i++) cards.push({ id: 'ev-' + i });
  const { ctx, els, documentElement } = loadRuntime(cards);
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>20</b>件表示');
  assert.equal(els['fav-toggle'].textContent, '♡ お気に入り 0');
  assert.equal(els['active-strip'].hidden, false);
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="month"'));
  assert.ok(els['active-strip'].innerHTML.includes('<span class="x" aria-hidden="true">×</span>'));
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="reset"'));
  assert.equal(els['sheet-sub'].innerHTML, '1つの条件に一致 · <b>20</b>件');
  assert.equal(els['sheet-apply-label'].innerHTML, '<b>20</b>件を表示');

  // 바텀시트 열기/닫기
  ctx.setSheetOpen(true);
  assert.equal(ctx.document.body.classList.contains('sheet-open'), true);
  ctx.setSheetOpen(false);
  assert.equal(ctx.document.body.classList.contains('sheet-open'), false);

  // 필터 적용 → 활성 칩·시트 문구 갱신
  ctx.applyRegionFilter('kobe');
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="region"'));
  assert.ok(els['sheet-sub'].innerHTML.startsWith('2つの条件に一致'));
  ctx.applyCatFilter('kpop', true);
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="cat"'));
  assert.equal(els['sheet-sub'].innerHTML, '3つの条件に一致 · <b>0</b>件');
  assert.equal(els['empty'].hidden, false);

  // 초기화 → 기본 월 필터까지 모두 풀고 전체 표시
  ctx.resetAllFilters();
  assert.equal(els['active-strip'].hidden, true);
  assert.equal(els['summary-text'].innerHTML, '全<b>20</b>件中 <b>20</b>件表示');
  assert.equal(els['sheet-sub'].innerHTML, '0つの条件に一致 · <b>20</b>件');
  // 일본어 전용: 모든 문구에 한글이 없다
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
  assert.ok(PAGE.includes('function refreshFilterUiLang()'));
  assert.ok(!PAGE.includes('lang-toggle'));
});
