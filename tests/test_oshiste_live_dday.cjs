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

/* 템플릿 첫 번째 <script>(필터·페이징·실시간 D-Day)를 최소 DOM 스텁 위에서 실행한다.
 * nowMs 를 주면 그 시각을 Date.now() 로 고정한다 — 템플릿이 초기 렌더에서
 * 종료된 카드(종료일 < JST 오늘)를 자동 제외하기 때문. */
function makeFakeDate(nowMs) {
  class FakeDate extends Date {
    constructor(...args) { if (args.length === 0) super(nowMs); else super(...args); }
    static now() { return nowMs; }
  }
  return FakeDate;
}
function loadTemplateRuntime(cardSpecs, nowMs) {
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
    TextEncoder, Date: nowMs == null ? Date : makeFakeDate(nowMs), Math, JSON, String, Number, Array, Object, Set, Map, console,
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
// 템플릿 안의 cards 는 Array.from() 복사본이라, 제외(스플라이스) 후 장수는 VM 안에서 확인한다.
const templateCardCount = (ctx) => vm.runInContext('cards.length', ctx);
// JST 기준: 2026-12-23 00:05 JST = 2026-12-22T15:05:00Z
const NOW_1223 = Date.parse('2026-12-22T15:05:00Z');
const NOW_1222_LATE = Date.parse('2026-12-22T14:59:00Z');  // 2026-12-22 23:59 JST
const NOW_1223_0000 = Date.parse('2026-12-22T15:00:00Z');  // 2026-12-23 00:00 JST

test('live dday: 자정(JST)이 넘으면 어제 단발 공연은 종료 처리되고 목록에서 자동 제외된다', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-1222', { start: '2026-12-22', end: '2026-12-22' }],
  ], NOW_1222_LATE);
  const b = badge(cards[0]);
  ctx.refreshDday(NOW_1222_LATE);
  assert.equal(b.textContent, 'D-DAY');
  assert.ok(b.classList.contains('live'));
  assert.ok(!b.classList.contains('past'));
  // 자정이 넘으면 '종료' 배지를 달지 않고 카드를 통째로 목록·집계에서 뺀다
  const past = ctx.liveDdayLabel('2026-12-22', '2026-12-22', '2026-12-23', false);
  assert.equal(past.text, '종료');
  assert.equal(past.cls, 'past');
  ctx.refreshDday(NOW_1223_0000);
  assert.equal(templateCardCount(ctx), 0);
});

test('live dday: JA 는 終了 / 今日開催 · KO 는 종료 / D-DAY', () => {
  const { ctx, cards, documentElement } = loadTemplateRuntime([
    ['ev-1222', { start: '2026-12-22', end: '2026-12-22' }],
    ['ev-1223', { start: '2026-12-23', end: '2026-12-23' }],
  ], NOW_1222_LATE);
  ctx.refreshDday(NOW_1223);
  assert.equal(templateCardCount(ctx), 1);  // 12-22 카드는 자정 넘김과 동시에 제외
  assert.equal(ctx.liveDdayLabel('2026-12-22', '2026-12-22', '2026-12-23', true).text, '終了');
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshDday(NOW_1223);
  assert.equal(badge(cards[1]).textContent, '今日開催');  // 남은 카드는 ev-1223
  assert.ok(badge(cards[1]).classList.contains('live'));
  documentElement.setAttribute('data-lang', 'ko');
  ctx.refreshDday(NOW_1223);
  assert.equal(ctx.liveDdayLabel('2026-12-22', '2026-12-22', '2026-12-23', false).text, '종료');
  assert.equal(badge(cards[1]).textContent, 'D-DAY');
});

test('live dday: 앞으로의 공연은 정확한 JST D-N (soon 은 14일 이내)', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-d1', { start: '2026-12-24', end: '2026-12-24' }],
    ['ev-d3', { start: '2026-12-26', end: '2026-12-26' }],
    ['ev-d14', { start: '2027-01-06', end: '2027-01-06' }],
    ['ev-d15', { start: '2027-01-07', end: '2027-01-07' }],
  ], NOW_1223);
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
  ], NOW_1222_LATE);
  ctx.refreshDday(NOW_1223);  // 12-23 00:05 JST — 12-22 에 끝난 두 카드는 제외
  assert.equal(templateCardCount(ctx), 2);
  // 남은 카드: ev-date-today(12-23) · ev-span(12-22~12-25, 진행 중)
  assert.equal(badge(cards[1]).textContent, 'D-DAY');
  assert.equal(badge(cards[3]).textContent, '진행 중');
  assert.ok(badge(cards[3]).classList.contains('live'));
  assert.equal(ctx.liveDdayLabel('2026-12-22', '2026-12-22', '2026-12-23', false).text, '종료');
});

test('초기 렌더: JST 오늘보다 전에 끝난 카드는 목록·건수·월 탭에서 자동 제외 (다음 동기화 전 보조 방어)', () => {
  const { ctx } = loadTemplateRuntime([
    ['ev-ended', { start: '2026-12-21', end: '2026-12-22', month: '2026-12' }],
    ['ev-today', { start: '2026-12-23', end: '2026-12-23', month: '2026-12' }],
    ['ev-ongoing', { start: '2026-12-20', end: '2026-12-25', month: '2026-12' }],
    ['ev-future', { start: '2027-01-05', end: '2027-01-05', month: '2027-01' }],
  ], NOW_1223);
  // 종료일(12-22) < JST 오늘(12-23) 인 카드만 빠지고, 오늘·진행 중·미래는 남는다
  assert.equal(templateCardCount(ctx), 3);
  assert.equal(ctx.document.getElementById('stat-total').textContent, '3');
  const tabs = ctx.document.getElementById('month-tabs').children
    .map((b) => b.innerHTML).join(' | ');
  assert.ok(tabs.includes('2026-12') || tabs.includes('12월'), tabs);
  // 12월 칩에는 ev-today·ev-ongoing 2건만 집계된다
  const decChip = ctx.document.getElementById('month-tabs').children.find((b) => b.dataset.month === '2026-12');
  assert.ok(decChip, '12월 월 칩');
  assert.ok(decChip.innerHTML.includes('2건'), decChip.innerHTML);
  const janChip = ctx.document.getElementById('month-tabs').children.find((b) => b.dataset.month === '2027-01');
  assert.ok(janChip && janChip.innerHTML.includes('1건'), janChip && janChip.innerHTML);
});

test('생성 페이지: 실시간 D-Day 스크립트 포함 + 종료(종료일 < 오늘 JST) 카드 0장', () => {
  assert.ok(TPL.includes('OSHISTE_LIVE_DDAY'));
  assert.ok(TPL.includes('OSHISTE_DROP_ENDED'));
  assert.ok(TPL.includes('function refreshDday'));
  assert.ok(TPL.includes('function liveDdayLabel'));
  assert.ok(TPL.includes('ds.endDate || ds.end || start'));
  assert.ok(TPL.includes('function dropEndedCards(todayStr)'));
  assert.ok(PAGE.includes('function refreshDday'));
  assert.ok(PAGE.includes('function dropEndedCards(todayStr)'));
  // 빌드 시점의 today(JST) 기준으로 **실제 종료일**(data-end-at — 자정 넘김 포함)이 지난 카드는 생성 페이지에 한 장도 없다
  const avail = JSON.parse(read('data/idol_availability.json'));
  const todayIso = avail.today;
  const arts = PAGE.match(/<article[^>]*class="ticket[^"]*"[^>]*>/g) || [];
  assert.ok(arts.length > 0);
  for (const tag of arts) {
    const em = tag.match(/data-end(?:-date)?="([^"]*)"/);
    const sm = tag.match(/data-(?:start|date)="([^"]*)"/);
    const end = (em && em[1]) || (sm && sm[1]) || '';
    const am = tag.match(/data-end-at="([^"]*)"/);
    const effEnd = (am && am[1]) ? am[1].slice(0, 10) : end;  // data-end-at(ISO, JST) 우선 — 자정 넘김 공연 유지
    assert.ok(effEnd >= todayIso, [effEnd, end, todayIso, tag.slice(0, 160)]);
  }
});
