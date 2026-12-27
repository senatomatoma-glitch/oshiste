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
const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;
const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;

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

/* 템플릿 첫 번째 <script>(필터·페이징)를 최소 DOM 스텁 위에서 실행한다. */
function loadTemplateRuntime(cardCount) {
  const cards = [];
  for (let i = 0; i < cardCount; i++) {
    const star = makeEl('star-' + i);
    cards.push({
      dataset: {
        id: 'ev-' + i, cat: 'kpop', target: 'idol', region: 'osaka', month: '2026-12', format: 'solo',
        auto: '0', user: '0', search: 'artist venue osaka', start: '2099-12-01', end: '2099-12-01',
      },
      hidden: false,
      querySelector(sel) { return sel === '[data-fav]' ? star : null; },
      querySelectorAll() { return []; },
      insertAdjacentElement(pos, strip) { this._stripAfter = strip; strip._afterCard = this; },
    });
  }
  const strips = [0, 1, 2].map((i) => makeEl('strip-' + i, { _afterCard: null }));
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
  return { ctx, cards, strips, els, documentElement };
}

test('pager: 초기 40장 + 더 보기 (N건 남음), 40장씩 펼침 · 제휴 스트립 동적 배치 유지', () => {
  const { cards, strips, els } = loadTemplateRuntime(100);
  const visible = () => cards.filter((c) => !c.hidden).length;
  assert.equal(visible(), 40);
  assert.equal(cards[0].hidden, false);
  assert.equal(cards[39].hidden, false);
  assert.equal(cards[40].hidden, true);
  assert.equal(els.pager.hidden, false);
  assert.equal(els['load-more'].textContent, '더 보기 (60건 남음)');
  // 제휴 스트립은 보이는 카드 기준 4·10·18번째 뒤에 그대로 배치된다
  assert.equal(strips[0].hidden, false);
  assert.equal(strips[0]._afterCard, cards[3]);
  assert.equal(strips[1]._afterCard, cards[9]);
  assert.equal(strips[2]._afterCard, cards[17]);
  assert.equal(els['load-more']._listeners.click.length, 1);
  els['load-more'].dispatch('click');
  assert.equal(visible(), 80);
  assert.equal(els['load-more'].textContent, '더 보기 (20건 남음)');
  els['load-more'].dispatch('click');
  assert.equal(visible(), 100);
  assert.equal(els.pager.hidden, true);
});

test('pager: 검색 필터가 바뀌면 첫 40장으로 되돌아가고 0건이면 empty 표시', () => {
  const { cards, els } = loadTemplateRuntime(100);
  els['load-more'].dispatch('click');
  assert.equal(cards.filter((c) => !c.hidden).length, 80);
  const input = els.search;
  const handler = input._listeners.input[0];
  assert.ok(handler, 'search input handler');
  input.value = 'artist';
  handler();
  assert.equal(cards.filter((c) => !c.hidden).length, 40);
  assert.equal(els['load-more'].textContent, '더 보기 (60건 남음)');
  input.value = 'zzz-nothing';
  handler();
  assert.equal(cards.filter((c) => !c.hidden).length, 0);
  assert.equal(els.pager.hidden, true);
  assert.equal(els.empty.hidden, false);
  assert.equal(els['stat-fav'].textContent, '0');
  input.value = '';
  handler();
  assert.equal(cards.filter((c) => !c.hidden).length, 40);
  assert.equal(els.empty.hidden, true);
  assert.equal(els['load-more'].textContent, '더 보기 (60건 남음)');
});

test('pager: 언어 라벨 KO/JA + 언어 전환 시 버튼 문구 갱신', () => {
  const { ctx, els, documentElement } = loadTemplateRuntime(100);
  assert.equal(ctx.pagerLabel(60), '더 보기 (60건 남음)');
  documentElement.setAttribute('data-lang', 'ja');
  assert.equal(ctx.pagerLabel(60), 'もっと見る (残り60件)');
  ctx.refreshPager();
  assert.equal(els['load-more'].textContent, 'もっと見る (残り60件)');
  assert.equal(JA.test('더 보기 (60건 남음)'), false);
  assert.equal(HANGUL.test('もっと見る (残り60件)'), false);
  documentElement.setAttribute('data-lang', 'ko');
  ctx.refreshPager();
  assert.equal(els['load-more'].textContent, '더 보기 (60건 남음)');
});

test('생성 페이지: pager·content-visibility·카드 DOM 유지', () => {
  const cards = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  // 카드 수 = 공개 이벤트(플래너 JSON) 수 — 매일 수집·날짜 롤오프로 변하는 수치라 고정하지 않는다
  const planner = JSON.parse(read('data/idol_planner_events.json'));
  assert.equal(cards.length, planner.events.length);
  assert.ok(cards.length >= 200);
  assert.ok(PAGE.includes('id="pager"'));
  assert.ok(PAGE.includes('id="load-more"'));
  assert.ok(PAGE.includes('data-ko="더 보기" data-ja="もっと見る"'));
  assert.ok(PAGE.includes('const PAGE_SIZE = 40;'));
  assert.ok(PAGE.includes('content-visibility: auto;'));
  assert.ok(PAGE.includes('contain-intrinsic-size: auto 300px;'));
});
