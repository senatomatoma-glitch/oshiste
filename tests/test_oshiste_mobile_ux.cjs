const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const PAGE_ALL = require('./oshiste_page_helper.js').fullPageHtml();  // ① 인라인 40장 + 지연 로딩 청크 카드 전체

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
        auto: '0', user: '0', search: 'artist venue osaka', start: '2099-12-01', end: '2099-12-01',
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
      'data-ko="엄선만" data-ja="厳選のみ"', 'data-ko="에디터 추천" data-ja="編集部おすすめ"',
      'data-ko="팬 제보" data-ja="ファン情報"',
      '.toggles .chip.toggle.on { border-color: var(--pink); background: var(--pink-soft);',
      '.toggles .chip.toggle.on::before { background-color: var(--accent); background-position: right 3px center; }',
    ]) assert.ok(text.includes(needle), [name, needle]);
    // 기본 상태에서 두 스위치 모두 OFF — ON 클래스가 마크업에 박혀 있지 않다
    assert.ok(!text.includes('chip toggle on toggle-card'), name);
    assert.ok(!text.includes('data-on-ja="全日程'), name);
    assert.ok(!text.includes('data-on-ko="전체 일정'), name);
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
  assert.equal(subs.autoSub.textContent, '에디터 추천');
  assert.equal(subs.userSub.textContent, '지금은 꺼짐');
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>19</b>건 표시');
  assert.equal(els['sheet-sub'].innerHTML, '1개 조건 적용 · <b>19</b>건');

  // 엄선만 ON → 자동 수집 5장 숨김 → 14건, 핑크 ON 상태·aria true·활성 칩 ‘엄선만’
  els['auto-toggle'].dispatch('click');
  assert.equal(els['auto-toggle'].classList.contains('on'), true);
  assert.equal(els['auto-toggle'].getAttribute('aria-checked'), 'true');
  assert.equal(els['auto-toggle'].getAttribute('aria-pressed'), 'true');
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>14</b>건 표시');
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="auto"'));
  assert.ok(els['active-strip'].innerHTML.includes('엄선만'));
  assert.ok(els['sheet-sub'].innerHTML.startsWith('2개 조건'));
  // 엄선만 다시 OFF → 19건으로 복귀
  els['auto-toggle'].dispatch('click');
  assert.equal(els['auto-toggle'].classList.contains('on'), false);
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>19</b>건 표시');

  // 팬 제보 ON → 엄선만 OFF 상태(19건)에 팬 제보 1장이 더해져 20건
  els['user-toggle'].dispatch('click');
  assert.equal(els['user-toggle'].classList.contains('on'), true);
  assert.equal(els['user-toggle'].getAttribute('aria-checked'), 'true');
  assert.equal(subs.userSub.textContent, '켬 · 1건');
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>20</b>건 표시');

  // 엄선만 ON + 팬 제보 ON → 자동 5장만 숨겨 15건
  els['auto-toggle'].dispatch('click');
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>15</b>건 표시');

  // JA 전환 → 서브라벨·활성 칩 일본어, 스위치 상태 유지
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshFilterUiLang();
  assert.equal(subs.autoSub.textContent, '編集部おすすめ');
  assert.equal(subs.userSub.textContent, 'オン・1件');
  assert.ok(els['active-strip'].innerHTML.includes('厳選のみ'));

  // KO로 되돌린 뒤 초기화 → 기본 OFF 둘 다 · 19건 · 서브라벨 지금은 꺼짐
  documentElement.setAttribute('data-lang', 'ko');
  ctx.refreshFilterUiLang();
  ctx.resetAllFilters();
  assert.equal(els['auto-toggle'].classList.contains('on'), false);
  assert.equal(els['user-toggle'].classList.contains('on'), false);
  assert.equal(els['summary-text'].innerHTML, '전체 <b>20</b>건 중 <b>19</b>건 표시');
  assert.equal(subs.userSub.textContent, '지금은 꺼짐');
});

test('모바일 필터 UX 마크업·CSS: 요약 바 · 필 1행 · 활성 칩 스트립 · 바텀시트 드로어', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    for (const needle of [
      'id="summary-bar"', 'id="summary-text"', 'id="fav-toggle" class="fav-toggle summary-fav"',
      'class="hero-board top-board" href="board.html"', 'data-ko="🎫 티켓 양도·교환 게시판" data-ja="🎫 チケット譲渡・交換 掲示板"',
      'id="pill-row"', 'id="pill-region"', 'id="pill-month"', 'id="pill-more"',
      'data-open-sheet="region"', 'data-open-sheet="period"', 'data-open-sheet="more"',
      'id="genre-strip"', 'id="cat-filters"', 'class="genre-lbl" data-ko="장르" data-ja="ジャンル"',
      'id="active-strip"', 'id="filter-sheet" role="dialog"', 'id="sheet-scrim"', 'id="sheet-close"',
      'id="sheet-reset"', 'id="sheet-apply"', 'id="sheet-apply-label"', 'id="sheet-sub"',
      'id="fgroup-region"', 'id="fgroup-month"', 'id="fgroup-format"', 'id="fgroup-more"',
      'id="region-zero"', 'id="region-zero-chips"', 'id="cat-zero"', 'id="cat-zero-chips"',
      'id="format-zero"', 'id="format-zero-chips"', 'id="quick-zero"', 'id="quick-zero-chips"',
      'id="month-zero"', 'id="month-zero-chips"', 'class="zero-lbl" data-ko="0건" data-ja="0件"',
      'data-ko="필터" data-ja="絞り込み"', 'data-ko="초기화" data-ja="リセット"',
      'data-ko="지역" data-ja="地域"', 'data-ko="장르" data-ja="ジャンル"', 'data-ko="시기" data-ja="時期"',
      'data-ko="형식" data-ja="形式"', 'data-ko="취향" data-ja="こだわり"',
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

test('形式 필: 地域·形式·時期·詳細 순서 · 形式 전용 시트 · 상세 시트에서 形式 숨김 · 필 라벨', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    const a = text.indexOf('id="pill-region"');
    const f = text.indexOf('id="pill-format"');
    const m = text.indexOf('id="pill-month"');
    const more = text.indexOf('id="pill-more"');
    assert.ok(a > 0 && a < f && f < m && m < more, [name, 'pill order']);
    assert.ok(text.includes('id="pill-format" type="button" data-open-sheet="format"'), name);
    assert.ok(text.includes('data-ko="형식" data-ja="形式"'), name);
    assert.ok(text.includes('id="pill-format-val"'), name);
    assert.ok(text.includes('#filter-sheet[data-mode="format"] #fgroup-format { display: block; }'), name);
    assert.ok(text.includes('#filter-sheet[data-mode="all"] #fgroup-format { display: none; }'), name);
  }
  const { ctx, els, documentElement } = loadRuntime([{ id: 'x' }]);
  ctx.setSheetOpen(true, 'format');
  assert.equal(els['filter-sheet'].getAttribute('data-mode'), 'format');
  assert.equal(els['sheet-title-text'].textContent, '형식');
  ctx.setSheetOpen(true, 'more');
  assert.equal(els['filter-sheet'].getAttribute('data-mode'), 'more');
  assert.equal(els['sheet-title-text'].textContent, '상세');
  documentElement.setAttribute('data-lang', 'ja');
  ctx.setSheetOpen(true, 'format');
  assert.equal(els['sheet-title-text'].textContent, '形式');
  vm.runInContext("activeFormats.add('solo'); activeFormats.add('fes'); refreshFilterPills();", ctx);
  assert.equal(els['pill-format-val'].textContent, 'solo+1');
  assert.equal(els['pill-format'].classList.contains('on'), true);
  assert.equal(els['pill-more'].classList.contains('on'), false);
  vm.runInContext('activeFormats.clear(); refreshFilterPills();', ctx);
  assert.equal(els['pill-format-val'].textContent, 'すべて');
  assert.equal(els['pill-format'].classList.contains('on'), false);
});

test('필별 전용 시트 4모드: 地域·形式·時期·詳細 각자 그룹 하나만 · 제목 · 중복 없음', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    assert.ok(text.includes('id="pill-region" type="button" data-open-sheet="region"'), name);
    assert.ok(text.includes('id="pill-format" type="button" data-open-sheet="format"'), name);
    assert.ok(text.includes('id="pill-month" type="button" data-open-sheet="period"'), name);
    assert.ok(text.includes('id="pill-more" type="button" data-open-sheet="more"'), name);
    // 각 모드에서 .fgroup 은 전부 숨기고 해당 그룹 하나만 block 으로 되살린다
    for (const mode of ['region', 'format', 'period', 'more']) {
      if (mode === 'more') {
        assert.ok(text.includes('#filter-sheet[data-mode="more"] .fgroup { display: none; }'), name);
      } else {
        assert.ok(text.includes('#filter-sheet[data-mode="' + mode + '"] .fgroup,'), [name, mode]);
      }
    }
    assert.ok(text.includes('#filter-sheet[data-mode="region"] #fgroup-region { display: block; }'), name);
    assert.ok(text.includes('#filter-sheet[data-mode="format"] #fgroup-format { display: block; }'), name);
    assert.ok(text.includes('#filter-sheet[data-mode="period"] #fgroup-month { display: block; }'), name);
    assert.ok(text.includes('#filter-sheet[data-mode="more"] #fgroup-more { display: block; }'), name);
    // 각 그룹은 시트 안에 정확히 한 번만 존재(필 사이 중복 없음)
    for (const g of ['fgroup-region', 'fgroup-format', 'fgroup-month', 'fgroup-more']) {
      assert.equal(text.split('id="' + g + '"').length - 1, 1, [name, g]);
    }
  }
  const { ctx, els, documentElement } = loadRuntime([{ id: 'x' }]);
  const expectTitles = [
    ['region', '지역', '地域'], ['format', '형식', '形式'], ['period', '시기', '時期'], ['more', '상세', '詳細']
  ];
  for (const [mode, ko, ja] of expectTitles) {
    documentElement.setAttribute('data-lang', 'ko');
    ctx.setSheetOpen(true, mode);
    assert.equal(els['filter-sheet'].getAttribute('data-mode'), mode, mode);
    assert.equal(els['sheet-title-text'].textContent, ko, mode + ' ko');
    documentElement.setAttribute('data-lang', 'ja');
    ctx.setSheetOpen(true, mode);
    assert.equal(els['sheet-title-text'].textContent, ja, mode + ' ja');
  }
  // 열려 있는 시트 제목은 언어 전환(refreshFilterUiLang)을 따라간다
  ctx.setSheetOpen(true, 'period');
  documentElement.setAttribute('data-lang', 'ko');
  ctx.refreshFilterUiLang();
  assert.equal(els['sheet-title-text'].textContent, '시기');
  // 예전 month 값도 時期 시트로 이어진다
  ctx.setSheetOpen(true, 'month');
  assert.equal(els['filter-sheet'].getAttribute('data-mode'), 'period');
  // 알 수 없는 모드는 예전 통합(all) 시트로
  ctx.setSheetOpen(true, 'zzz');
  assert.equal(els['filter-sheet'].getAttribute('data-mode'), 'all');
  assert.equal(els['sheet-title-text'].textContent, '필터');
});

test('모바일 필터 UX 생성 페이지: 상단 요약 바와 시트가 실제로 실려 있다', () => {
  const cards = PAGE_ALL.match(/<article class="ticket[^\"]*"[^>]*>/g) || [];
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

test('P0-2/P1: 지역 필터 시트 「N건 보기」는 필터를 적용하고 시트를 닫는다 · 닫기 버튼은 인라인 SVG X + aria-label', () => {
  const { ctx, els, documentElement } = loadRuntime([{ id: 'x' }]);
  ctx.setSheetOpen(true, 'region');
  assert.equal(ctx.document.body.classList.contains('sheet-open'), true);
  assert.equal(els['filter-sheet'].getAttribute('aria-hidden'), 'false');

  // 「N건 보기」 클릭 → 시트가 확실히 닫힌다 (필터 재적용은 syncFavsAndFilter 경로)
  els['sheet-apply'].dispatch('click');
  assert.equal(ctx.document.body.classList.contains('sheet-open'), false);
  assert.equal(els['filter-sheet'].getAttribute('aria-hidden'), 'true');

  // 시트를 다시 열고 「초기화」를 누른 뒤에도 「747건 보기」 클릭으로 닫힌다
  ctx.setSheetOpen(true, 'region');
  els['sheet-reset'].dispatch('click');
  assert.equal(ctx.document.body.classList.contains('sheet-open'), true);
  els['sheet-apply'].dispatch('click');
  assert.equal(ctx.document.body.classList.contains('sheet-open'), false);

  // 닫기 버튼: 깨진 문자(토푸 □) 대신 인라인 SVG X + aria-label="닫기" (JA에선 閉じる)
  ctx.refreshFilterUiLang();
  assert.equal(els['sheet-close'].getAttribute('aria-label'), '닫기');
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshFilterUiLang();
  assert.equal(els['sheet-close'].getAttribute('aria-label'), '閉じる');
  documentElement.setAttribute('data-lang', 'ko');
  ctx.refreshFilterUiLang();
  assert.equal(els['sheet-close'].getAttribute('aria-label'), '닫기');

  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    assert.ok(text.includes('id="sheet-close" type="button" aria-label="닫기" data-aria-ko="닫기" data-aria-ja="閉じる"><svg'), name + ' :: SVG X');
    assert.ok(!text.includes('aria-label="닫기">✕'), name + ' :: 깨진 ✕ 문자 제거');
    assert.ok(text.includes('function applySheetFiltersAndClose()'), name);
    assert.ok(text.includes('applyBtn.addEventListener("click", applySheetFiltersAndClose)'), name);
    assert.ok(text.includes('.sheet-close svg {'), name);
  }
});
