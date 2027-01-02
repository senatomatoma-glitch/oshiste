const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const PAGE_ALL = require('./oshiste_page_helper.js').fullPageHtml();

/*
 * 🌙 OSHISTE_OVERNIGHT — 자정(2027-01-01 00:00 JST)을 넘겨 이어지는 연말 카운트다운 공연이
 * 자정과 함께 목록에서 사라지던 버그의 회귀 테스트.
 *  - HEROINES COUNTDOWN 26/27: 12/31 18:00 ~ 1/1 03:30 (t1 27:30)
 *  - COUNTDOWN PARTY SOMO     : 12/31 26:20(=1/1 02:20) ~ 1/1 03:50 (t1 27:50)
 *  - 판정은 종료 날짜(data-end)가 아니라 실제 종료 시각(data-end-at 또는 t0·t1 규칙) 기준.
 */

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
    querySelector() { return null; }, querySelectorAll() { return []; },
    appendChild(child) { el.children.push(child); return child; },
    insertAdjacentElement() {}, remove() {}, click() {}, closest() { return null; },
  };
  return Object.assign(el, extra || {});
}

function makeCard(id, dataset) {
  const dday = makeEl('dday-' + id, { textContent: 'D-DAY' });
  const star = makeEl('star-' + id);
  const cd = makeEl('cd-' + id, { hidden: true, textContent: '' });
  const card = {
    dataset: Object.assign({
      id: id, cat: 'chika', target: 'idol', region: 'tokyo', month: '2026-12',
      format: 'solo', auto: '1', user: '0', search: 'artist venue tokyo',
    }, dataset || {}),
    hidden: false,
    parentNode: null,
    querySelector(sel) {
      if (sel === '.dday') return dday;
      if (sel === '[data-fav]') return star;
      if (sel === '.cd-badge') return cd;
      return null;
    },
    querySelectorAll() { return []; },
    insertAdjacentElement() {},
  };
  card._cd = cd;
  card.parentNode = { removeChild() { card._removed = true; } };
  return card;
}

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
  const timers = [];
  const fakeSetTimeout = (fn, ms) => { timers.push({ fn: fn, ms: ms }); return timers.length; };
  const ctx = {
    document,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); },
      removeItem(k) { delete store[k]; },
    },
    TextEncoder, Date: nowMs == null ? Date : makeFakeDate(nowMs), Math, JSON, String, Number, Array, Object, Set, Map, console,
    parseInt, isNaN, RegExp, decodeURIComponent, encodeURIComponent, setTimeout: fakeSetTimeout,
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  vm.runInContext(m[1], ctx);
  return { ctx, cards, documentElement, timers };
}

// JS 안의 cards 는 스플라이스로 줄어들 수 있으므로 VM 안에서 확인한다.
const cardCount = (ctx) => vm.runInContext('cards.length', ctx);
const visibleIds = (ctx) => vm.runInContext('cards.filter(c => !c.hidden).map(c => c.dataset.id)', ctx);

const HEROINES = ['heroines', {
  start: '2026-12-31', end: '2026-12-31', t0: '18:00', t1: '27:30',
  endAt: '2027-01-01T03:30+09:00', month: '2026-12',
  search: 'heroines countdown 26/27 kanadevia hall tokyo',
}];
const SOMO = ['somo', {
  start: '2026-12-31', end: '2026-12-31', t0: '26:20', t1: '27:50',
  endAt: '2027-01-01T03:50+09:00', month: '2026-12',
  search: 'countdown party somo 四谷lotus tokyo',
}];

const at = (iso) => Date.parse(iso);
const T_0030 = at('2026-12-31T15:30:00Z');   // 2027-01-01 00:30 JST
const T_0230 = at('2026-12-31T17:30:00Z');   // 2027-01-01 02:30 JST
const T_0320 = at('2026-12-31T18:20:00Z');   // 2027-01-01 03:20 JST
const T_0400 = at('2026-12-31T19:00:00Z');   // 2027-01-01 04:00 JST
const T_2330_DEC31 = at('2026-12-31T14:30:00Z'); // 2026-12-31 23:30 JST

test('자정 넘김 공연: 1/1 00:30 · 02:30 · 03:20 JST 에 HEROINES·SOMO 가 계속 보인다', () => {
  const { ctx } = loadTemplateRuntime([HEROINES, SOMO], T_2330_DEC31);
  for (const [now, label] of [[T_0030, '00:30'], [T_0230, '02:30'], [T_0320, '03:20']]) {
    ctx.refreshCountdown(now);
    assert.deepEqual(visibleIds(ctx), ['heroines', 'somo'], label + ' 에 두 공연이 보여야 한다');
    assert.equal(cardCount(ctx), 2, label);
  }
});

test('자정 넘김 공연: 실제 종료 시각(HEROINES 03:30 · SOMO 03:50)이 지나면 각각 숨긴다', () => {
  const at0320 = loadTemplateRuntime([HEROINES, SOMO], T_0320);
  at0320.ctx.refreshCountdown(T_0320);
  assert.deepEqual(visibleIds(at0320.ctx), ['heroines', 'somo']);
  // 03:31 — HEROINES(03:30 종료)는 빠지고 SOMO(03:50 종료)는 남는다
  at0320.ctx.refreshCountdown(at('2026-12-31T18:31:00Z'));
  assert.deepEqual(visibleIds(at0320.ctx), ['somo']);
  // 04:00 — SOMO 도 03:50 에 끝나 숨김
  at0320.ctx.refreshCountdown(T_0400);
  assert.deepEqual(visibleIds(at0320.ctx), []);
  assert.equal(cardCount(at0320.ctx), 0);
});

test('자정 넘김 공연: t0·t1 이 없어도 data-end-at 만으로 종료 시각을 지킨다', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['only-endat', { start: '2026-12-31', end: '2026-12-31', endAt: '2027-01-01T02:00+09:00', t0: '21:00', t1: '' }],
  ], T_0030);
  ctx.refreshCountdown(T_0030);              // 00:30 — 아직 진행 중
  assert.equal(cards[0].hidden, false);
  ctx.refreshCountdown(at('2026-12-31T17:01:00Z')); // 02:01 — 종료
  assert.equal(cards[0].hidden, true);
});

test('자정 넘김 공연: 종료일이 지나도 실제 종료일이 오늘이면 dropEndedCards 가 남긴다 (1/1 00:05 JST)', () => {
  const { ctx, cards } = loadTemplateRuntime([HEROINES, SOMO], at('2026-12-31T15:05:00Z'));
  const dropped = ctx.dropEndedCards('2027-01-01');
  assert.equal(dropped, 0, 'HEROINES·SOMO 는 1/1 00:05 에 아직 진행 중');
  assert.equal(cards[0].hidden, false);
  // 1/2 00:05 가 되면 실제 종료일(1/1)이 지나 목록에서 빠진다
  assert.equal(ctx.dropEndedCards('2027-01-02'), 2);
  assert.equal(cardCount(ctx), 0);
});

test('자정 넘김 공연: 1/1 ' + '월 탭과 오늘 필터에서도 잡힌다', () => {
  const { ctx, cards } = loadTemplateRuntime([HEROINES, SOMO], T_0030);
  assert.equal(ctx.cardMonthMatches(cards[0], '2027-01'), true);
  assert.equal(ctx.cardMonthMatches(cards[0], '2026-12'), true);
  assert.equal(cards[0].dataset.month, '2026-12');
  const counts = ctx.monthCounts();
  assert.equal(counts['2026-12'], 2);
  assert.equal(counts['2027-01'], 2);
  assert.equal(ctx.cardSpansToday(cards[0], T_0030), true);
  // 날짜만 보는 quickMatches 는 '오늘'(1/1)에 잡히지 않는다 — 카드 필터가 cardSpansToday 로 이어 준다
  assert.equal(ctx.quickMatches(cards[0].dataset.start, cards[0].dataset.end, 'today', T_0030), false);
  vm.runInContext('activeQuick = "today"; activeMonth = "";', ctx);
  assert.equal(ctx.cardMatchesFilters(cards[0], false), true, '오늘 필터에서 자정 넘김 공연 유지');
  vm.runInContext('activeMonth = "2027-01";', ctx);
  assert.equal(ctx.cardMatchesFilters(cards[0], false), true, '1월 탭에서도 유지');
});

test('자정 넘김 공연: 여러 날 공연·낮 공연 동작은 그대로다', () => {
  const { ctx } = loadTemplateRuntime([], T_0030);
  // 여러 날 공연 — 마지막 날 23:59:59
  const multi = ctx.eventEndMs('2026-12-31', '2027-01-02', '18:00', '');
  assert.equal(ctx.jstDateStr(multi, 0), '2027-01-02');
  // 낮 공연 + 종료 시각 없음 — 시작+2시간, 당일 23:59 상한
  assert.equal(ctx.eventEndMs('2026-12-31', '2026-12-31', '14:00', ''),
    Date.parse('2026-12-31T16:00:00+09:00'));
  assert.equal(ctx.eventEndMs('2026-12-31', '2026-12-31', '21:30', ''),
    Date.parse('2026-12-31T23:30:00+09:00'));
  // 자정 롤오버 표기: START 23:00 / CLOSE 00:30 → 다음 날 00:30
  assert.equal(ctx.eventEndMs('2026-12-31', '2026-12-31', '23:00', '00:30'),
    Date.parse('2027-01-01T00:30:00+09:00'));
  // START 26:20 / CLOSE 03:30 → 27:30 이 아니라 다음 날 03:30
  assert.equal(ctx.eventEndMs('2026-12-31', '2026-12-31', '26:20', '03:30'),
    Date.parse('2027-01-01T03:30:00+09:00'));
  // 24시+ 표기 종료(27:50) = 다음 날 03:50
  assert.equal(ctx.eventEndMs('2026-12-31', '2026-12-31', '26:20', '27:50'),
    Date.parse('2027-01-01T03:50:00+09:00'));
});

function cardIndexRows() {
  const m = PAGE.match(/<script type="application\/json" id="idol-card-index">([\s\S]*?)<\/script>/);
  assert.ok(m, 'idol-card-index');
  return JSON.parse(m[1].replace(/<\\\//g, '</')).rows;
}

function upcomingOvernightRow() {
  // 오늘(생성 시점) 이후로 남아 있는 자정 넘김 단발 공연 색인 행 — 종료된 회차가 빠져도 규칙을 검증한다.
  const rows = cardIndexRows().filter((r) => r[13] && r[8] === r[7] && r[13].slice(0, 10) > r[7]);
  assert.ok(rows.length >= 1, '자정 넘김 공연 색인 행이 있어야 한다');
  return rows[0];
}

test('생성 페이지: 자정 넘김 공연 카드에 data-end-at 과 🌙 종료 칩이 있다', () => {
  assert.ok(TPL.includes('OSHISTE_OVERNIGHT'));
  assert.ok(TPL.includes('function eventEndMs'));
  assert.ok(TPL.includes('function cardEffectiveEndMs'));
  assert.ok(TPL.includes('function cardMonthMatches'));
  assert.ok(PAGE.includes('function eventEndMs'));
  assert.ok(TPL.includes('el.dataset.endAt = r[13] || "";'));
  const tags = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  const byId = {};
  for (const t of tags) {
    const m = t.match(/data-id="([^"]+)"/);
    if (m) byId[m[1]] = t;
  }
  // 2027-01-02 오전 싱크: 12/31→1/1 HEROINES(03:30 종료)·12/31→1/2 SOMO(03:50 종료) 모두 종료 시각이 지나 드롭됐다.
  assert.ok(!byId['portal-idol-ce2b554019'], 'HEROINES 카드는 종료 드롭');
  assert.ok(!byId['portal-idol-f4560e74e9'], 'SOMO 카드는 종료 드롭');
  const r = upcomingOvernightRow();
  const eid = r[0];
  const endAt = r[13];
  assert.ok(byId[eid], eid + ' 카드가 생성 페이지에 있다');
  assert.ok(byId[eid].includes('data-end-at="' + endAt + '"'), byId[eid].slice(0, 400));
  assert.ok(byId[eid].includes('data-t0="'), eid);
  assert.ok(PAGE_ALL.includes('class="night-chip"'), '🌙 종료 칩');
  const p = endAt.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
  const ko = '🌙 ' + Number(p[2]) + '/' + Number(p[3]) + ' ' + p[4] + ':' + p[5] + ' 종료';
  const ja = '🌙 ' + Number(p[2]) + '/' + Number(p[3]) + ' ' + Number(p[4]) + ':' + p[5] + ' 終了';
  assert.ok(PAGE_ALL.includes('data-ko="' + ko + '" data-ja="' + ja + '"'), ko + ' / ' + ja);
});

test('생성 페이지의 실제 카드 데이터로 종료 30분 전엔 보이고 종료 5분 뒤엔 숨는다 (시각 고정 시뮬레이션)', () => {
  const idx = { rows: cardIndexRows() };
  const r = upcomingOvernightRow();
  const cardSpec = [r[0], {
    start: r[7], end: r[8], t0: r[9], t1: r[10], month: String(r[7] || '').slice(0, 7),
    search: r[11], endAt: r[13] || '',
  }];
  const endMs = Date.parse(r[13]);
  const before = at(new Date(endMs - 30 * 60 * 1000).toISOString());
  const after = at(new Date(endMs + 5 * 60 * 1000).toISOString());
  const { ctx } = loadTemplateRuntime([cardSpec], before);
  ctx.refreshCountdown(before);
  assert.deepEqual(visibleIds(ctx), [r[0]], '종료 30분 전에는 보인다');
  // 시작 월 탭 집계에도 이 공연이 들어간다(종료 뒤 카드가 빠지기 전에 확인)
  assert.equal(ctx.monthCounts()[cardSpec[1].month], 1);
  ctx.refreshCountdown(after);
  assert.deepEqual(visibleIds(ctx), [], '종료 5분 뒤에는 숨김');
});
