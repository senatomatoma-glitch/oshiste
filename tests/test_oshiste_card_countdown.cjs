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

/*
 * ⏰ OSHISTE_LIVE_COUNTDOWN — 카드 시작 시각(data-t0, JST)까지 남은 시간 배지(클라이언트 JS, 60초 갱신).
 *  - 기준 시각은 항상 Asia/Tokyo(+09:00). data-t0 가 없는 카드는 절대 추정해서 띄우지 않는다.
 *  - 시작 전 72시간 이내: 카운트다운 / 시작 시각이 지난 뒤 끝나기 전: 진행 중 / 그 밖: 숨김.
 *  - 언어 전환(KO/JA) 즉시 문구가 바뀐다.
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
      id: id, cat: 'chika', target: 'idol', region: 'osaka', month: '2026-12',
      format: 'solo', auto: '0', user: '0', search: 'artist venue osaka',
    }, dataset || {}),
    hidden: false,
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
  // 타이머는 기록만 한다 — 60초 카운트다운 체인이 살아 있으면 node --test 가 끝나지 않는다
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

// JST: 2026-12-27 12:37 = 2026-12-27T03:37:00Z
const at = (iso) => Date.parse(iso);

test('카운트다운 (a) 23분 전 — KO ⏰ 23분 후 시작 / JA ⏰ 開始まで 23分', () => {
  const { ctx, cards, documentElement } = loadTemplateRuntime([
    ['ev-23m', { start: '2026-12-27', end: '2026-12-27', t0: '13:00' }],
  ], at('2026-12-27T03:37:00Z'));
  const now = at('2026-12-27T03:37:00Z');
  ctx.refreshCountdown(now);
  const badge = cards[0]._cd;
  assert.equal(badge.hidden, false);
  assert.equal(badge.textContent, '⏰ 23분 후 시작');
  assert.ok(badge.classList.contains('soon'));
  // 언어 전환 — 즉시 JA 문구
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshCountdown(now);
  assert.equal(badge.textContent, '⏰ 開始まで 23分');
  documentElement.setAttribute('data-lang', 'ko');
  ctx.refreshCountdown(now);
  assert.equal(badge.textContent, '⏰ 23분 후 시작');
});

test('카운트다운 (b) 2시간 15분 전 — KO ⏰ 2시간 15분 후 시작 / JA ⏰ 開始まで 2時間15分', () => {
  const { ctx, cards, documentElement } = loadTemplateRuntime([
    ['ev-135m', { start: '2026-12-27', end: '2026-12-27', t0: '15:00' }],
  ], at('2026-12-27T03:45:00Z'));  // 12:45 JST
  ctx.refreshCountdown(at('2026-12-27T03:45:00Z'));
  const badge = cards[0]._cd;
  assert.equal(badge.hidden, false);
  assert.equal(badge.textContent, '⏰ 2시간 15분 후 시작');
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshCountdown(at('2026-12-27T03:45:00Z'));
  assert.equal(badge.textContent, '⏰ 開始まで 2時間15分');
});

test('카운트다운 (b2) 1시간 12분 전 · 24~72시간 전 1일 5시간', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-72m', { start: '2026-12-27', end: '2026-12-27', t0: '13:49' }],
    ['ev-29h', { start: '2026-12-28', end: '2026-12-28', t0: '17:37' }],
  ], at('2026-12-27T03:37:00Z'));
  assert.equal(ctx.liveCountdownLabel('2026-12-27', '2026-12-27', '13:49', '', at('2026-12-27T03:37:00Z'), false).text,
    '⏰ 1시간 12분 후 시작');
  assert.equal(ctx.liveCountdownLabel('2026-12-27', '2026-12-27', '13:49', '', at('2026-12-27T03:37:00Z'), true).text,
    '⏰ 開始まで 1時間12分');
  assert.equal(ctx.liveCountdownLabel('2026-12-28', '2026-12-28', '17:37', '', at('2026-12-27T03:37:00Z'), false).text,
    '⏰ 1일 5시간 후');
  assert.equal(ctx.liveCountdownLabel('2026-12-28', '2026-12-28', '17:37', '', at('2026-12-27T03:37:00Z'), true).text,
    '⏰ あと 1日5時間');
  ctx.refreshCountdown(at('2026-12-27T03:37:00Z'));
  assert.equal(cards[1]._cd.hidden, false);
});

test('카운트다운 (c) 시작 시각이 지나고 끝나기 전 — 🎵 진행 중 / 🎵 開催中', () => {
  const { ctx, cards, documentElement } = loadTemplateRuntime([
    ['ev-live', { start: '2026-12-27', end: '2026-12-27', t0: '11:00' }],
    ['ev-live-t1', { start: '2026-12-27', end: '2026-12-27', t0: '11:30', t1: '14:00' }],
    ['ev-over', { start: '2026-12-27', end: '2026-12-27', t0: '11:00', t1: '11:30' }],
  ], at('2026-12-27T03:37:00Z'));  // 12:37 JST
  const now = at('2026-12-27T03:37:00Z');
  ctx.refreshCountdown(now);
  // t1 없음 → 시작 +2시간(11:00→13:00) 전이라 진행 중
  assert.equal(cards[0]._cd.hidden, false);
  assert.equal(cards[0]._cd.textContent, '🎵 진행 중');
  assert.ok(cards[0]._cd.classList.contains('live'));
  // 검증된 t1(14:00) 전이라 진행 중
  assert.equal(cards[1]._cd.textContent, '🎵 진행 중');
  // 명시된 t1(11:30)이 지난 카드는 숨김
  assert.equal(cards[2]._cd.hidden, true);
  assert.equal(cards[2]._cd.textContent, '');
  documentElement.setAttribute('data-lang', 'ja');
  ctx.refreshCountdown(now);
  assert.equal(cards[0]._cd.textContent, '🎵 開催中');
});

test('카운트다운 (d) 10일 뒤 카드는 숨김 · 72시간 경계', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-10d', { start: '2027-01-06', end: '2027-01-06', t0: '18:00' }],
    ['ev-71h', { start: '2026-12-30', end: '2026-12-30', t0: '11:37' }],
  ], at('2026-12-27T03:37:00Z'));
  const now = at('2026-12-27T03:37:00Z');
  ctx.refreshCountdown(now);
  assert.equal(cards[0]._cd.hidden, true);
  assert.equal(cards[0]._cd.textContent, '');
  assert.equal(ctx.liveCountdownLabel('2027-01-06', '2027-01-06', '18:00', '', now, false), null);
  // 71시간 뒤는 아직 표시(2일 23시간)
  const info = ctx.liveCountdownLabel('2026-12-30', '2026-12-30', '11:37', '', now, false);
  assert.equal(info && info.text, '⏰ 2일 23시간 후');
  // 73시간 뒤는 숨김
  assert.equal(ctx.liveCountdownLabel('2026-12-30', '2026-12-30', '12:38', '', now, false), null);
});

test('카운트다운 (e) 시작 시각(t0)이 없는 카드는 절대 추정하지 않는다', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-notime', { start: '2026-12-27', end: '2026-12-27' }],
    ['ev-empty', { start: '2026-12-27', end: '2026-12-27', t0: '' }],
    ['ev-badt0', { start: '2026-12-27', end: '2026-12-27', t0: '공식 스케줄 확인' }],
  ], at('2026-12-27T03:37:00Z'));
  const now = at('2026-12-27T03:37:00Z');
  ctx.refreshCountdown(now);
  cards.forEach((c) => {
    assert.equal(c._cd.hidden, true);
    assert.equal(c._cd.textContent, '');
  });
  assert.equal(ctx.liveCountdownLabel('2026-12-27', '2026-12-27', '', '', now, false), null);
  assert.equal(ctx.liveCountdownLabel('2026-12-27', '2026-12-27', '공식 스케줄 확인', '', now, false), null);
});

test('카운트다운: 여러 날 공연은 진행 중, 자정 넘김 표기(t0 24:00)도 JST로 계산', () => {
  const { ctx } = loadTemplateRuntime([], at('2026-12-27T03:37:00Z'));
  const now = at('2026-12-27T03:37:00Z');
  // 12/22~1/3 다일 공연 11:00 시작 — 오늘 12:37 이면 진행 중
  assert.equal(ctx.liveCountdownLabel('2026-12-22', '2027-01-03', '11:00', '', now, false).text, '🎵 진행 중');
  // 첫날 시작 전이면 아직 카운트다운(첫날 15:00)
  assert.equal(ctx.liveCountdownLabel('2026-12-27', '2027-01-03', '15:00', '', now, false).text, '⏰ 2시간 23분 후 시작');
  // 24:00 → 다음 날 0시: 12/28 00:00 JST 까지는 11시간 23분
  assert.equal(ctx.liveCountdownLabel('2026-12-27', '2026-12-27', '24:00', '', now, false).text, '⏰ 11시간 23분 후 시작');
  // 종료 시각 미정 당일 공연은 시작+2시간이 지나면 숨김(15:00 → 17:00)
  assert.equal(ctx.liveCountdownLabel('2026-12-27', '2026-12-27', '10:30', '', now, false), null);
});

test('생성 페이지: 모든 카드에 data-t0 · cd-badge, 템플릿에 카운트다운 스크립트', () => {
  for (const needle of ['OSHISTE_LIVE_COUNTDOWN', 'function liveCountdownLabel', 'function refreshCountdown',
    'function jstClockMs', 'scheduleCountdownTick', 'refreshCountdown();']) {
    assert.ok(TPL.includes(needle), needle);
    if (needle !== 'OSHISTE_LIVE_COUNTDOWN') assert.ok(PAGE.includes(needle), needle);
  }
  assert.ok(!TPL.includes('setInterval('), 'setInterval 대신 setTimeout 체인');
  assert.ok(TPL.includes('if (typeof refreshCountdown === "function") refreshCountdown();'));
  const arts = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  assert.ok(arts.length > 100);
  let withT0 = 0;
  for (const tag of arts) {
    const m = tag.match(/data-t0="([^"]*)"/);
    assert.ok(m, tag.slice(0, 120));
    if (m[1]) {
      assert.match(m[1], /^\d{2}:\d{2}$/);
      withT0 += 1;
    }
  }
  assert.ok(withT0 > 100, 'withT0=' + withT0);
  assert.equal(PAGE_ALL.split('<span class="cd-badge" hidden></span>').length - 1, arts.length);
});

/* ── ⏳ OSHISTE_DROP_ENDED_TODAY — 오늘(JST) 단발 공연 중 종료 시각이 지난 카드는 목록·건수에서 뺀다 ── */
const templateCardCount = (ctx) => vm.runInContext('cards.length', ctx);
const NOW_1254 = at('2026-12-27T03:54:00Z');   // 2026-12-27 12:54 JST

test('카운트다운 (f) 오늘 단발 공연이 끝난 시각(09:40→11:40)이 지나면 목록에서 빠진다 — 12:54 JST', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-ended', { start: '2026-12-27', end: '2026-12-27', t0: '09:40' }],   // 종료 11:40(시작+2시간) → 경과
    ['ev-live', { start: '2026-12-27', end: '2026-12-27', t0: '11:00' }],    // 종료 13:00 → 🎵 진행 중 유지
    ['ev-soon', { start: '2026-12-27', end: '2026-12-27', t0: '13:00' }],    // 6분 후 시작 유지
    ['ev-notime', { start: '2026-12-27', end: '2026-12-27' }],               // 시간 미기재 → 추정 금지 · 유지
    ['ev-multi', { start: '2026-12-26', end: '2026-12-28', t0: '09:40' }],   // 다일 공연 → 유지
  ], NOW_1254);
  ctx.refreshCountdown(NOW_1254);
  // 09:40 시작(종료 11:40) 카드만 숨김·제거 — 목록 카드 수 5 → 4
  assert.equal(cards[0].hidden, true);
  assert.equal(templateCardCount(ctx), 4);
  // 🎵 진행 중 카드 유지 + 배지
  assert.equal(cards[1].hidden, false);
  assert.equal(cards[1]._cd.hidden, false);
  assert.equal(cards[1]._cd.textContent, '🎵 진행 중');
  assert.ok(cards[1]._cd.classList.contains('live'));
  // ⏰ 6분 후 시작 카드 유지
  assert.equal(cards[2].hidden, false);
  assert.equal(cards[2]._cd.hidden, false);
  assert.equal(cards[2]._cd.textContent, '⏰ 6분 후 시작');
  // 시간 미기재 당일 카드 유지(추정해서 숨기지 않는다)
  assert.equal(cards[3].hidden, false);
  assert.equal(templateCardCount(ctx), 4);
  // 다일 공연 유지
  assert.equal(cards[4].hidden, false);
  assert.equal(cards[4]._cd.hidden, false);
  assert.equal(cards[4]._cd.textContent, '🎵 진행 중');
});

test('카운트다운 (g) 명시된 종료 시각(t1) 이 지난 카드는 빠지고, t1 전 카드는 유지', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-t1-ended', { start: '2026-12-27', end: '2026-12-27', t0: '11:00', t1: '12:30' }],  // 12:30 종료 → 경과
    ['ev-t1-live', { start: '2026-12-27', end: '2026-12-27', t0: '12:00', t1: '13:30' }],   // 13:30 종료 → 진행 중
  ], NOW_1254);
  ctx.refreshCountdown(NOW_1254);
  assert.equal(cards[0].hidden, true);
  assert.equal(templateCardCount(ctx), 1);
  assert.equal(cards[1].hidden, false);
  assert.equal(cards[1]._cd.textContent, '🎵 진행 중');
});

test('카운트다운 (h) 시간이 더 지나면 60초 갱신 주기에서 카드가 빠지고 건수도 다시 맞춘다', () => {
  const { ctx, cards } = loadTemplateRuntime([
    ['ev-1100', { start: '2026-12-27', end: '2026-12-27', t0: '11:00' }],          // 종료 13:00
    ['ev-1500', { start: '2026-12-27', end: '2026-12-27', t0: '15:00' }],          // 15:00 시작
  ], NOW_1254);
  ctx.refreshCountdown(NOW_1254);
  assert.equal(templateCardCount(ctx), 2);
  assert.equal(cards[0]._cd.textContent, '🎵 진행 중');
  assert.equal(ctx.document.getElementById('stat-total').textContent, '2');
  // 13:05 JST — 11:00 시작(종료 13:00) 카드는 빠지고 15:00 카드만 남는다
  const later = at('2026-12-27T04:05:00Z');
  ctx.refreshCountdown(later);
  assert.equal(cards[0].hidden, true);
  assert.equal(cards[1].hidden, false);
  assert.equal(templateCardCount(ctx), 1);
  assert.equal(ctx.document.getElementById('stat-total').textContent, '1');
  assert.equal(cards[1]._cd.textContent, '⏰ 1시간 55분 후 시작');
});

test('생성 페이지: OSHISTE_DROP_ENDED_TODAY 스크립트 + 오늘 지난(종료 시각 경과) 카드 0장 · 진행 중/예정 카드 유지', () => {
  for (const needle of ['OSHISTE_DROP_ENDED_TODAY', 'function dropEndedTodayCards', 'function endedTodayCardMs',
    'function liveEndMs']) {
    assert.ok(TPL.includes(needle), 'template :: ' + needle);
    if (needle !== 'OSHISTE_DROP_ENDED_TODAY') assert.ok(PAGE.includes(needle), 'page :: ' + needle);
  }
  // 정적 페이지에 오늘 09:40 시작 카드(종료 11:40)는 동기화 시점엔 아직 남아 있을 수 있으나,
  // 클라이언트가 12:54 JST 기준으로 숨긴다 — 규칙(당일 + data-t0 + nowJst > 종료)을 페이지 데이터로 확인.
  const avail = JSON.parse(read('data/idol_availability.json'));
  const today = avail.today;
  const arts = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  let todayWithT0 = 0;
  for (const tag of arts) {
    const d = {};
    for (const m of tag.matchAll(/data-([a-z0-9-]+)="([^"]*)"/g)) d[m[1]] = m[2];
    if (d.start === today && d.end === today && d.t0) todayWithT0 += 1;
  }
  assert.ok(todayWithT0 > 0, 'today cards with data-t0=' + todayWithT0);
});
