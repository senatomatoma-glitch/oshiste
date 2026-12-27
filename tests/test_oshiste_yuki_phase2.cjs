const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');

/*
 * ① 경량화 — 인라인 JSON 색인(#idol-card-index)의 rows 로 나머지 카드를 '스텁'(dataset 만 있는 빈 article)으로
 *    세우고, 화면에 보이는 자리(pageLimit 안)에 든 스텁만 청크 JSON 을 요청한다.
 *    VM 스텁 DOM 에는 innerHTML 파서가 없으므로 여기서는 '스텁 생성·dataset·팀 키·청크 요청' 까지만 본다
 *    (실제 카드 교체·JA 번역·D-Day 재적용은 브라우저에서 확인).
 */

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
    dispatch(type, ev) { (listeners[type] || []).forEach((fn) => fn(ev || {})); },
    querySelector() { return null; }, querySelectorAll() { return []; },
    appendChild(child) { el.children.push(child); if (child) child.parentNode = el; return child; },
    insertAdjacentElement() {}, remove() {}, click() {}, closest() { return null; },
  };
  return Object.assign(el, extra || {});
}

function loadRuntime(cardSpecs, indexDoc, fetchMock, defaultMonth) {
  const cards = (cardSpecs || []).map((spec) => ({
    dataset: Object.assign({
      id: spec.id, cat: 'kpop', target: 'idol', region: 'osaka', month: '2026-12', format: 'solo',
      auto: '0', user: '0', search: 'artist venue osaka', start: '2099-12-10', end: '2099-12-10',
    }, spec.dataset || {}),
    hidden: false,
    querySelector() { return null; }, querySelectorAll() { return []; },
    insertAdjacentElement() {},
  }));
  const strips = [0, 1, 2].map((i) => makeEl('strip-' + i));
  const els = {};
  const ids = ['list', 'empty', 'stat-fav', 'stat-total', 'stat-osaka', 'stat-chika', 'auto-toggle',
    'user-toggle', 'fav-toggle', 'quick-filters', 'format-filters', 'cat-filters', 'region-filters',
    'oshi-bar', 'oshi-chips', 'search', 'clear-search', 'pager', 'load-more', 'lang-toggle',
    'pill-row', 'active-strip', 'summary-text', 'sheet-sub', 'sheet-apply-label', 'filter-sheet',
    'sheet-scrim', 'sheet-close', 'sheet-apply', 'sheet-reset', 'pill-preset-osaka-chika-today',
    'region-zero', 'region-zero-chips', 'cat-zero', 'cat-zero-chips', 'format-zero', 'format-zero-chips',
    'quick-zero', 'quick-zero-chips', 'month-zero', 'month-zero-chips'];
  ids.forEach((id) => { els[id] = makeEl(id); });
  els['load-more'].dataset = { ko: '더 보기', ja: 'もっと見る' };
  els['auto-toggle'].querySelector = () => makeEl('sub');
  els['user-toggle'].querySelector = () => makeEl('sub');
  els['active-strip'].hidden = true;
  els['month-tabs'] = makeEl('month-tabs');
  els['month-tabs'].dataset = { default: defaultMonth || '2026-12' };
  els['pager'].hidden = true;
  els['idol-card-index'] = makeEl('idol-card-index');
  els['idol-card-index'].textContent = JSON.stringify(indexDoc);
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
    TextEncoder, Date, Math, JSON, String, Number, Array, Object, Set, Map, console, Promise,
    parseInt, isNaN, RegExp, decodeURIComponent, encodeURIComponent,
    setTimeout: () => 0,
  };
  if (fetchMock) ctx.fetch = fetchMock;
  ctx.window = ctx;
  vm.createContext(ctx);
  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  vm.runInContext(m[1], ctx);
  return { ctx, cards, els, documentElement };
}

function sampleIndex() {
  // 인라인 2장 + 스텁 3장(총 5) · 청크 100장 단위 대신 2장 단위로 경계 확인
  const rows = [
    ['ev-1', 'chika', 'osaka', 'idol', 'solo', '0', '0', '2099-12-10', '2099-12-10', '18:00', '', 'alpha osaka', []],
    ['ev-2', 'chika', 'tokyo', 'idol', 'solo', '0', '0', '2099-12-11', '2099-12-11', '', '', 'beta tokyo', ['強がりセンセーション']],
    ['ev-3', 'kpop', 'osaka', 'idol', 'solo', '1', '0', '2099-12-12', '2099-12-13', '19:30', '21:00', 'gamma osaka', ['sugar spark']],
    ['ev-4', 'jidol', 'osaka', 'artist', 'solo', '0', '1', '2099-12-15', '2099-12-15', '', '', 'delta osaka', []],
    ['ev-5', 'chika', 'osaka', 'idol', 'solo', '0', '0', '2099-12-20', '2099-12-20', '12:00', '', 'epsilon osaka', ['強がりセンセーション', 'sugar spark']],
  ];
  return {
    inline: 2, chunkSize: 2, chunkPrefix: 'data/idol_stay_events_chunk_', total: 5,
    teams: { '強がりセンセーション': ['쿄가리센세숀', '強がりセンセーション'], 'sugar spark': ['슈가스파크', 'SUGAR SPARK'] },
    rows,
  };
}

test('① 청크 스텁: 색인 rows 로 나머지 카드를 스텁으로 만들고 dataset·월·팀 키를 채운다', () => {
  const idx = sampleIndex();
  const specs = [
    { id: 'ev-1', dataset: { cat: 'chika', region: 'osaka', month: '2099-12', start: '2099-12-10', end: '2099-12-10', search: 'alpha osaka' } },
    { id: 'ev-2', dataset: { cat: 'chika', region: 'tokyo', month: '2099-12', start: '2099-12-11', end: '2099-12-11', search: 'beta tokyo' } },
  ];
  const { ctx, els } = loadRuntime(specs, idx, null, '2099-12');
  assert.equal(vm.runInContext('cards.length', ctx), 5);
  // 스텁 3장은 hidden 이고 dataset 이 rows 와 같다 (Array.from 이 복사본을 만들므로 문맥 안 cards 를 읽는다)
  const allCards = vm.runInContext('cards', ctx);
  const stubs = allCards.slice(2);
  assert.deepEqual(stubs.map((c) => c.dataset.id), ['ev-3', 'ev-4', 'ev-5']);
  assert.deepEqual(stubs.map((c) => c.hidden), [true, true, true]);
  assert.equal(stubs[0].dataset.month, '2099-12');
  assert.equal(stubs[1].dataset.target, 'artist');
  assert.equal(stubs[1].dataset.user, '1');
  assert.equal(stubs[0].dataset.t0, '19:30');
  assert.equal(stubs[0].dataset.t1, '21:00');
  assert.equal(stubs[0].dataset.idx, '2');
  assert.equal(stubs[2].dataset.idx, '4');
  // 색인 teams 로 OSHI_NAMES 가 채워진다(스텁 출연 팀)
  const names = vm.runInContext('OSHI_NAMES', ctx);
  assert.equal(names['sugar spark'].ko, '슈가스파크');
  assert.equal(names['sugar spark'].ja, 'SUGAR SPARK');
  assert.equal(names['強がりセンセーション'].ja, '強がりセンセーション');
  // CARD_TEAM_KEYS — 스텁 카드도 팀 키를 갖는다(내 오시 필터)
  const keys = vm.runInContext('CARD_TEAM_KEYS.get(cards[4])', ctx);
  assert.deepEqual(Array.from(keys).sort(), ['sugar spark', '強がりセンセーション'].sort());
  // list 에 스텁 3장이 append 되었다(제휴 스트립 3개는 별도로 움직인다)
  assert.equal(els['list'].children.filter((c) => /\bstub\b/.test(c.className || '')).length, 3);
});

test('① 청크 요청: 화면에 보이는 자리(pageLimit 안)의 스텁만 청크 파일을 부르고, 이미 받은 청크는 다시 안 부른다', async () => {
  const idx = sampleIndex();
  const specs = [
    { id: 'ev-1', dataset: { cat: 'chika', region: 'osaka', month: '2099-12', start: '2099-12-10', end: '2099-12-10', search: 'alpha osaka' } },
    { id: 'ev-2', dataset: { cat: 'chika', region: 'tokyo', month: '2099-12', start: '2099-12-11', end: '2099-12-11', search: 'beta tokyo' } },
  ];
  const calls = [];
  const fetchMock = (url) => {
    calls.push(url);
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ schema: 1, html: ['<article>A</article>', '<article>B</article>'] }) });
  };
  const { ctx } = loadRuntime(specs, idx, fetchMock, '2099-12');
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  // idx 2·3 → 청크 0, idx 4 → 청크 1 (chunkSize 2)
  assert.deepEqual(calls.slice().sort(), ['data/idol_stay_events_chunk_00.json', 'data/idol_stay_events_chunk_01.json']);
  // 청크는 캐시에 들어간다
  assert.equal(vm.runInContext('Object.keys(chunkCache).length', ctx), 2);
  // 다시 필터를 돌려도 이미 받은 청크는 재요청하지 않는다
  vm.runInContext('syncFavsAndFilter()', ctx);
  await new Promise((r) => setImmediate(r));
  assert.equal(calls.length, 2);
  // 전체 기간(month "")으로 바꿔도 이미 받은 청크라 새 요청 없음
  vm.runInContext('activeMonth = ""; syncFavsAndFilter()', ctx);
  await new Promise((r) => setImmediate(r));
  assert.equal(calls.length, 2);
  assert.equal(vm.runInContext('cards.length', ctx), 5);
});

test('① 청크 요청: 색인이 없으면(인라인만 있는 테스트 DOM) 전부 그대로 동작한다', () => {
  const specs = [{ id: 'only-1', dataset: { start: '2099-12-10', end: '2099-12-10' } }];
  const { ctx } = loadRuntime(specs, null, null, '2099-12');
  assert.equal(vm.runInContext('CARD_META', ctx), null);
  assert.equal(vm.runInContext('cards.length', ctx), 1);
  assert.equal(vm.runInContext('cards[0].hidden', ctx), false);
});
