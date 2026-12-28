const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const TPL = fs.readFileSync(path.join(ROOT, 'config/idol_stay_template.html'), 'utf8');

/*
 * OSHISTE_CARD_SHARE — 카드 오른쪽 위 ↗ 공유 버튼 · 작은 공유 시트(공유하기/링크 복사/X 공유) · 토스트
 * ?event=<id> 딥링크 — 지연 로딩 청크 카드도 sync 뒤 스크롤·하이라이트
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
    _listeners: listeners,
    dispatch(type, ev) { (listeners[type] || []).forEach((fn) => fn(ev || {})); },
    querySelector() { return null; }, querySelectorAll() { return []; },
    appendChild(child) { el.children.push(child); if (child) child.parentNode = el; return child; },
    removeChild(child) { const i = el.children.indexOf(child); if (i >= 0) el.children.splice(i, 1); return child; },
    insertAdjacentElement() {}, remove() {}, click() {}, closest() { return null; },
    select() {},
  };
  return Object.assign(el, extra || {});
}

const JST_OFFSET_MS = 9 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;
function jstDateStr(nowMs, offsetDays) {
  const d = new Date(nowMs + JST_OFFSET_MS + (offsetDays || 0) * DAY_MS);
  const p = (n) => (n < 10 ? '0' : '') + n;
  return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate());
}

function loadRuntime(cardSpecs, opts) {
  const scrolled = [];
  const cards = (cardSpecs || []).map((spec) => {
    const id = spec.id;
    const star = makeEl('star-' + id);
    const card = {
      dataset: Object.assign({
        id: id, cat: 'chika', target: 'idol', region: 'osaka', month: '2026-12', format: 'solo',
        auto: '0', user: '0', search: 'idoорloves janus osaka', start: '2099-12-01', end: '2099-12-01',
      }, spec.dataset || {}),
      hidden: false,
      classList: {
        _s: new Set(),
        add(c) { this._s.add(c); }, remove(c) { this._s.delete(c); },
        contains(c) { return this._s.has(c); }, toggle(c, on) { const w = on === undefined ? !this._s.has(c) : !!on; if (w) this._s.add(c); else this._s.delete(c); return w; },
      },
      scrollIntoView(o) { scrolled.push({ id, opts: o || null }); },
      querySelector(sel) {
        if (sel === '[data-fav]') return star;
        if (spec.query && Object.prototype.hasOwnProperty.call(spec.query, sel)) return spec.query[sel];
        return null;
      },
      querySelectorAll() { return []; },
      insertAdjacentElement() {},
    };
    return card;
  });
  const strips = [0, 1, 2].map((i) => makeEl('strip-' + i));
  const els = {};
  const ids = ['list', 'empty', 'stat-fav', 'stat-total', 'stat-osaka', 'stat-chika', 'auto-toggle',
    'user-toggle', 'fav-toggle', 'quick-filters', 'format-filters', 'cat-filters', 'region-filters',
    'oshi-bar', 'oshi-chips', 'search', 'clear-search', 'pager', 'load-more', 'lang-toggle',
    'pill-row', 'active-strip', 'summary-text', 'sheet-sub', 'sheet-apply-label', 'filter-sheet',
    'sheet-scrim', 'sheet-close', 'sheet-apply', 'sheet-reset', 'pill-preset-osaka-chika-today',
    'region-zero', 'region-zero-chips', 'cat-zero', 'cat-zero-chips', 'format-zero', 'format-zero-chips',
    'quick-zero', 'quick-zero-chips', 'month-zero', 'month-zero-chips',
    'share-sheet', 'share-scrim', 'share-close', 'share-copy', 'share-native', 'share-x', 'share-toast',
    'share-title-text', 'share-event', 'share-native-label', 'share-copy-label', 'share-x-label'];
  ids.forEach((id) => { els[id] = makeEl(id); });
  els['load-more'].dataset = { ko: '더 보기', ja: 'もっと見る' };
  const autoSub = makeEl('auto-toggle-sub');
  const userSub = makeEl('user-toggle-sub');
  els['auto-toggle'].dataset = { autoCount: '3' };
  els['user-toggle'].dataset = { userCount: '1' };
  els['auto-toggle'].querySelector = (sel) => (sel === '.t-sub' ? autoSub : null);
  els['user-toggle'].querySelector = (sel) => (sel === '.t-sub' ? userSub : null);
  els['active-strip'].hidden = true;
  els['month-tabs'] = makeEl('month-tabs');
  els['month-tabs'].dataset = { default: (opts && opts.defaultMonth) || '2026-12' };
  els['pager'].hidden = true;
  const statLabels = [0, 1, 2, 3].map((i) => makeEl('stat-lbl-' + i));
  const store = {};
  const documentElement = {
    attrs: { 'data-lang': (opts && opts.lang) || 'ko' },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
  };
  const body = makeEl('body');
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
    execCommand() { return true; },
    documentElement,
    body,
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
    setTimeout: () => 0, clearTimeout: () => {},
  };
  if (opts && opts.search) ctx.location = { search: opts.search };
  if (opts && opts.navigator) ctx.navigator = opts.navigator;
  ctx.window = ctx;
  vm.createContext(ctx);
  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  vm.runInContext(m[1], ctx);
  return { ctx, cards, els, documentElement, scrolled, body, store };
}

function cardMock(id, lang) {
  const artist = makeEl('artist');
  artist.attrs = {
    'data-ko-html': 'IDOORLOVES -2026<a class="kw-mark">종료</a>',
    'data-ja-html': 'IDOORLOVES -2026終わらせへんでぇ祭-',
  };
  artist.textContent = lang === 'ja' ? 'IDOORLOVES -2026終わらせへんでぇ祭-' : 'IDOORLOVES -2026 종료';
  const date = makeEl('date');
  date.textContent = lang === 'ja' ? '2026.12.29（火）' : '2026.12.29(화)';
  const venue = makeEl('venue');
  venue.attrs = { 'data-ko': '신사이바시Music Club JANUS', 'data-ja': '心斎橋Music Club JANUS' };
  venue.textContent = lang === 'ja' ? '心斎橋Music Club JANUS' : '신사이바시Music Club JANUS';
  const map = {
    '.artist': artist,
    '.date-item .meta-val': date,
    '.venue-val': venue,
  };
  return {
    dataset: { id },
    querySelector(sel) { return Object.prototype.hasOwnProperty.call(map, sel) ? map[sel] : null; },
  };
}

test('OSHISTE_CARD_SHARE: KO 공유 데이터 — 링크·X 문구(공연명·날짜·회장·#오시스테)', () => {
  const { ctx } = loadRuntime([{ id: 'ev-a' }]);
  assert.equal(typeof ctx.OshisteShare.build, 'function');
  const d = ctx.OshisteShare.build(cardMock('ev-a', 'ko'));
  assert.equal(d.lang, 'ko');
  assert.equal(d.url, 'https://oshiste.com/idol-stay.html?event=ev-a');
  assert.equal(d.artist, 'IDOORLOVES -2026 종료');            // <mark> 태그는 벗긴다
  assert.equal(d.date, '2026.12.29(화)');
  assert.equal(d.venue, '신사이바시Music Club JANUS');
  assert.equal(d.title, 'IDOORLOVES -2026 종료 · 오시스테');
  assert.equal(d.text, '🎤 IDOORLOVES -2026 종료｜2026.12.29(화) 신사이바시Music Club JANUS｜#오시스테 @oshiste_jp');
  assert.ok(d.xUrl.startsWith('https://x.com/intent/tweet?text='));
  assert.ok(d.xUrl.includes('&url=' + encodeURIComponent('https://oshiste.com/idol-stay.html?event=ev-a')));
  assert.ok(decodeURIComponent(d.xUrl).includes('#오시스테 @oshiste_jp'));
});

test('OSHISTE_CARD_SHARE: JA 공유 데이터 — 일본어 링크(idol-stay-ja.html) + #推しステ', () => {
  const { ctx } = loadRuntime([{ id: 'ev-a' }], { lang: 'ja' });
  const d = ctx.OshisteShare.build(cardMock('ev-a', 'ja'));
  assert.equal(d.lang, 'ja');
  assert.equal(d.url, 'https://oshiste.com/idol-stay-ja.html?event=ev-a');
  assert.equal(d.artist, 'IDOORLOVES -2026終わらせへんでぇ祭-');
  assert.equal(d.date, '2026.12.29（火）');
  assert.equal(d.venue, '心斎橋Music Club JANUS');
  assert.equal(d.text, '🎤 IDOORLOVES -2026終わらせへんでぇ祭-｜2026.12.29（火） 心斎橋Music Club JANUS｜#推しステ @oshiste_jp');
  assert.equal(ctx.OshisteShare.eventUrl('id with space', 'ko'), 'https://oshiste.com/idol-stay.html?event=id%20with%20space');
});

test('OSHISTE_CARD_SHARE: 시트 열기 — KO/JA 라벨 · X href · navigator.share 유무로 공유하기 버튼 표시', () => {
  const { ctx, els, documentElement } = loadRuntime([{ id: 'ev-a' }], { navigator: {} });
  const card = cardMock('ev-a', 'ko');
  ctx.OshisteShare.open(card);
  assert.equal(els['share-sheet'].classList.contains('open'), true);
  assert.equal(els['share-scrim'].classList.contains('open'), true);
  assert.equal(els['share-title-text'].textContent, '공유하기');
  assert.equal(els['share-copy-label'].textContent, '링크 복사');
  assert.equal(els['share-x-label'].textContent, 'X 공유');
  assert.equal(els['share-native'].hidden, true, 'navigator.share 없으면 공유하기 버튼 숨김');
  assert.ok(els['share-x'].getAttribute('href').startsWith('https://x.com/intent/tweet?text='));
  assert.ok(els['share-event'].textContent.includes('2026.12.29(화)'));

  documentElement.attrs['data-lang'] = 'ja';
  ctx.OshisteShare.open(cardMock('ev-a', 'ja'));
  assert.equal(els['share-title-text'].textContent, 'シェア');
  assert.equal(els['share-copy-label'].textContent, 'リンクをコピー');
  assert.equal(els['share-x-label'].textContent, 'Xでシェア');
  assert.ok(els['share-x'].getAttribute('href').includes('idol-stay-ja.html'));

  els['share-close'].dispatch('click');
  assert.equal(els['share-sheet'].classList.contains('open'), false);
  assert.equal(els['share-scrim'].classList.contains('open'), false);
});

test('OSHISTE_CARD_SHARE: 링크 복사 → 클립보드 + "링크 복사됐어!" / "リンクをコピーしました" 토스트', async () => {
  const copied = [];
  const { ctx, els } = loadRuntime([{ id: 'ev-a' }], {
    navigator: { clipboard: { writeText(t) { copied.push(t); return Promise.resolve(); } } },
  });
  ctx.OshisteShare.open(cardMock('ev-a', 'ko'));
  els['share-copy'].dispatch('click');
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(copied, ['https://oshiste.com/idol-stay.html?event=ev-a']);
  assert.equal(els['share-toast'].textContent, '링크 복사됐어!');
  assert.equal(els['share-toast'].hidden, false);
  assert.equal(els['share-sheet'].classList.contains('open'), false);

  // JA — 토스트 문구가 일본어
  const { ctx: ctxJa, els: elsJa } = loadRuntime([{ id: 'ev-a' }], {
    lang: 'ja', navigator: { clipboard: { writeText() { return Promise.resolve(); } } },
  });
  ctxJa.OshisteShare.open(cardMock('ev-a', 'ja'));
  elsJa['share-copy'].dispatch('click');
  await new Promise((r) => setImmediate(r));
  assert.equal(elsJa['share-toast'].textContent, 'リンクをコピーしました');
});

test('OSHISTE_CARD_SHARE: 공유하기(navigator.share) — 호출 + 성공/취소(AbortError) 시 조용히 닫힘', async () => {
  const shared = [];
  const nav = { share(p) { shared.push(p); return Promise.resolve(); } };
  const { ctx, els } = loadRuntime([{ id: 'ev-a' }], { navigator: nav });
  ctx.OshisteShare.open(cardMock('ev-a', 'ko'));
  assert.equal(els['share-native'].hidden, false);
  els['share-native'].dispatch('click');
  await new Promise((r) => setImmediate(r));
  assert.equal(shared.length, 1);
  assert.equal(shared[0].url, 'https://oshiste.com/idol-stay.html?event=ev-a');
  assert.equal(shared[0].title, 'IDOORLOVES -2026 종료 · 오시스테');
  assert.ok(shared[0].text.includes('#오시스테'));
  assert.equal(els['share-sheet'].classList.contains('open'), false);

  // 취소(AbortError) — 조용히 닫힌다
  nav.share = () => Promise.reject(Object.assign(new Error('cancel'), { name: 'AbortError' }));
  ctx.OshisteShare.open(cardMock('ev-a', 'ko'));
  els['share-native'].dispatch('click');
  await new Promise((r) => setImmediate(r));
  assert.equal(els['share-sheet'].classList.contains('open'), false);

  // 다른 실패 — 링크 복사·X를 고를 수 있게 시트를 열어 둔다
  nav.share = () => Promise.reject(Object.assign(new Error('nope'), { name: 'NotAllowedError' }));
  ctx.OshisteShare.open(cardMock('ev-a', 'ko'));
  els['share-native'].dispatch('click');
  await new Promise((r) => setImmediate(r));
  assert.equal(els['share-sheet'].classList.contains('open'), true);
});

test('OSHISTE_CARD_SHARE: ?event=<id> 딥링크 — 청크 카드를 채운 뒤(sync 뒤) 스크롤·하이라이트', () => {
  const now = Date.now();
  const today = jstDateStr(now, 0);
  const month = today.slice(0, 7);
  const specs = [
    { id: 'ev-a', dataset: { month, start: today, end: today } },
    { id: 'ev-b', dataset: { month, start: today, end: today }, query: {} }, // 청크 전 스텁: .ticket-main 없음
  ];
  const { ctx, cards, scrolled } = loadRuntime(specs, { defaultMonth: month, search: '?event=ev-b' });
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id), ['ev-b']);
  assert.equal(scrolled.length, 0, '스텁 시점에는 .ticket-main 이 없어 스크롤 보류');
  assert.equal(cards[1].classList.contains('pinned-focus'), false);

  // 청크 도착: inflateCardNode 는 hidden 을 그대로 두고 .ticket-main 이 생긴 카드로 교체한다
  cards[1].hidden = true;
  cards[1].query = undefined;
  cards[1].querySelector = (sel) => (sel === '.ticket-main' ? {} : (sel === '[data-fav]' ? null : null));
  ctx.onChunkInflated(0);
  assert.equal(cards[1].hidden, false, 'syncFavsAndFilter 가 숨김을 푼다');
  assert.equal(cards[1].classList.contains('pinned-focus'), true);
  assert.equal(scrolled.length, 1);
  assert.equal(scrolled[0].id, 'ev-b');
  assert.equal(scrolled[0].opts.behavior, 'smooth');
  assert.equal(scrolled[0].opts.block, 'center');
});
