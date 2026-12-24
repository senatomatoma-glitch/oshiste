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
    title: '', className: '', children: [],
    classList: {
      toggle(c, on) { const want = on === undefined ? !cls.has(c) : !!on; if (want) cls.add(c); else cls.delete(c); return want; },
      add(c) { cls.add(c); }, remove(c) { cls.delete(c); }, contains(c) { return cls.has(c); },
    },
    setAttribute() {}, getAttribute() { return null; }, removeAttribute() {},
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    _listeners: listeners,
    dispatch(type, ev) { (listeners[type] || []).forEach((fn) => fn(ev || {})); },
    querySelector() { return null; }, querySelectorAll() { return []; },
    appendChild(child) { el.children.push(child); return child; },
    insertAdjacentElement() {}, remove() {}, click() {}, closest() { return null; },
  };
  return Object.assign(el, extra || {});
}

function makeCard(id, dataset) {
  const star = makeEl('star-' + id);
  const badge = makeEl('dday-' + id, { textContent: 'D-DAY' });
  return {
    dataset: Object.assign({
      id: id, cat: 'kpop', target: 'idol', region: 'osaka', month: '2026-12',
      format: 'solo', auto: '0', user: '0', search: 'artist venue osaka',
    }, dataset || {}),
    hidden: false,
    querySelector(sel) {
      if (sel === '.dday') return badge;
      if (sel === '[data-fav]') return star;
      return null;
    },
    querySelectorAll() { return []; },
    insertAdjacentElement() {},
  };
}

/* 템플릿 첫 번째 <script>(필터·페이징·실시간 D-Day)를 최소 DOM 스텁 위에서 실행한다. */
function loadTemplateRuntime(cardSpecs) {
  const cards = (cardSpecs || []).map(([id, ds]) => makeCard(id, ds));
  const strips = [0, 1, 2].map((i) => makeEl('strip-' + i));
  const els = {};
  const ids = ['list', 'empty', 'stat-fav', 'stat-total', 'stat-osaka', 'stat-chika', 'auto-toggle',
    'user-toggle', 'fav-toggle', 'quick-filters', 'format-filters', 'cat-filters', 'region-filters',
    'oshi-bar', 'oshi-chips', 'search', 'clear-search', 'pager', 'load-more', 'lang-toggle'];
  ids.forEach((id) => { els[id] = makeEl(id); });
  els['load-more'].dataset = { ko: '더 보기', ja: 'もっと見る' };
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
  return { ctx, cards, documentElement };
}

const badge = (card) => card.querySelector('.dday');
// JST 기준: 2026-12-23 00:05 JST = 2026-12-22T15:05:00Z
const NOW_1223 = Date.parse('2026-12-22T15:05:00Z');
const NOW_1222_LATE = Date.parse('2026-12-22T14:59:00Z');  // 2026-12-22 23:59 JST
const NOW_1223_0000 = Date.parse('2026-12-22T15:00:00Z');  // 2026-12-23 00:00 JST

test('live dday: 자정(JST)이 넘으면 어제 단발 공연은 今日開催 → 終了(종료 스타일)', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-1222', { start: '2026-12-22', end: '2026-12-22' }],
  ]);
  const b = badge(cards[0]);
  ctx.refreshDday(NOW_1222_LATE);
  assert.equal(b.textContent, '今日開催');
  assert.ok(b.classList.contains('live'));
  assert.ok(!b.classList.contains('past'));
  ctx.refreshDday(NOW_1223_0000);
  assert.equal(b.textContent, '終了');
  assert.ok(b.classList.contains('past'));
  assert.ok(!b.classList.contains('live'));
  assert.ok(!b.classList.contains('soon'));
});

test('live dday: 일본어 전용 — 終了 / 今日開催 (data-lang 과 무관)', () => {
  const { ctx, cards, documentElement } = loadTemplateRuntime([
    ['ev-1222', { start: '2026-12-22', end: '2026-12-22' }],
    ['ev-1223', { start: '2026-12-23', end: '2026-12-23' }],
  ]);
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshDday(NOW_1223);
  assert.equal(badge(cards[0]).textContent, '終了');
  assert.equal(badge(cards[1]).textContent, '今日開催');
  assert.ok(badge(cards[1]).classList.contains('live'));
  // KO 모드 전환은 없다 — 같은 값이 유지된다
  documentElement.setAttribute('data-lang', 'ko');
  ctx.refreshDday(NOW_1223);
  assert.equal(badge(cards[0]).textContent, '終了');
  assert.equal(badge(cards[1]).textContent, '今日開催');
});

test('live dday: 앞으로의 공연은 정확한 JST D-N (soon 은 14일 이내)', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-d1', { start: '2026-12-24', end: '2026-12-24' }],
    ['ev-d3', { start: '2026-12-26', end: '2026-12-26' }],
    ['ev-d14', { start: '2027-01-06', end: '2027-01-06' }],
    ['ev-d15', { start: '2027-01-07', end: '2027-01-07' }],
  ]);
  ctx.refreshDday(NOW_1223);
  assert.equal(badge(cards[0]).textContent, 'D-1');
  assert.ok(badge(cards[0]).classList.contains('soon'));
  assert.equal(badge(cards[1]).textContent, 'D-3');
  assert.equal(badge(cards[2]).textContent, 'D-14');
  assert.ok(badge(cards[2]).classList.contains('soon'));
  assert.equal(badge(cards[3]).textContent, 'D-15');
  assert.ok(!badge(cards[3]).classList.contains('soon'));
});

test('live dday: data-end-date 가 없는 단발 공연은 data-date(또는 data-start)만으로 계산', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-date', { date: '2026-12-22' }],                 // data-date 만 (data-start·data-end 없음)
    ['ev-date-today', { date: '2026-12-23' }],
    ['ev-end-date', { date: '2026-12-22', endDate: '2026-12-22' }],
    ['ev-span', { date: '2026-12-22', endDate: '2026-12-25' }],  // 진행 중 다일 공연
  ]);
  ctx.refreshDday(NOW_1223);
  assert.equal(badge(cards[0]).textContent, '終了');
  assert.ok(badge(cards[0]).classList.contains('past'));
  assert.equal(badge(cards[1]).textContent, '今日開催');
  assert.equal(badge(cards[2]).textContent, '終了');
  assert.equal(badge(cards[3]).textContent, '開催中');
  assert.ok(badge(cards[3]).classList.contains('live'));
});

test('생성 페이지: 실시간 D-Day 스크립트 포함 + 2026.12.22 카드 정적 배지 종료', () => {
  assert.ok(TPL.includes('OSHISTE_LIVE_DDAY'));
  assert.ok(TPL.includes('function refreshDday'));
  assert.ok(TPL.includes('function liveDdayLabel'));
  assert.ok(TPL.includes('ds.endDate || ds.end || start'));
  assert.ok(PAGE.includes('function refreshDday'));
  const m = PAGE.match(/<article[^>]*data-id="chika-beyond-20261222".*?<\/article>/s);
  assert.ok(m, 'Alice in, Xmas Wonderland 카드');
  assert.ok(m[0].includes('<span class="dday past">終了</span>'));
  assert.ok(m[0].includes('data-start="2026-12-22"'), 'data-start 유지');
  assert.ok(m[0].includes('data-end="2026-12-22"'), '단발 공연 data-end 유지');
});
