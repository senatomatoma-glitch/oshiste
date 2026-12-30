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
 * ⚡④ 원탭 프리셋 칩 「오늘의 오사카 지하 / 今日の大阪・地下アイドル」 = cat=chika & region=osaka & quick=today
 * 𝕏⑥ 카드 공유 링크(?event=<id>) 로 들어오면 그 공연 카드 1장만 보이고, 다른 필터를 만지면 풀린다.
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
    insertAdjacentElement() {}, remove() {}, click() {}, closest() { return null; },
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
    'sheet-scrim', 'sheet-close', 'sheet-apply', 'sheet-reset', 'pill-preset-osaka-chika-today',
    'region-zero', 'region-zero-chips', 'cat-zero', 'cat-zero-chips', 'format-zero', 'format-zero-chips',
    'quick-zero', 'quick-zero-chips', 'month-zero', 'month-zero-chips'];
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
    setTimeout: () => 0,
  };
  if (opts && opts.search) ctx.location = { search: opts.search };
  ctx.window = ctx;
  vm.createContext(ctx);
  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  vm.runInContext(m[1], ctx);
  return { ctx, cards, els, documentElement };
}

test('⚡ 원탭 프리셋 칩: 오늘의 오사카 지하 = cat=chika · region=osaka · quick=today 한 번에', () => {
  const now = Date.now();
  const today = jstDateStr(now, 0);
  const tomorrow = jstDateStr(now, 1);
  const month = today.slice(0, 7);
  const specs = [
    { id: 'hit', dataset: { cat: 'chika', region: 'osaka', month, start: today, end: today } },
    { id: 'tokyo-chika', dataset: { cat: 'chika', region: 'tokyo', month, start: today, end: today } },
    { id: 'osaka-kpop', dataset: { cat: 'kpop', region: 'osaka', month, start: today, end: today } },
    // 12/31 처럼 내일이 다음 달이어도 기본 월 탭에 남도록 month 사용(날짜 경계 플레이키 방지)
    { id: 'osaka-chika-tomorrow', dataset: { cat: 'chika', region: 'osaka', month, start: tomorrow, end: tomorrow } },
  ];
  const { cards, els } = loadRuntime(specs, { defaultMonth: month });
  const preset = els['pill-preset-osaka-chika-today'];

  // 기본: 프리셋 꺼짐
  assert.equal(preset.classList.contains('on'), false);
  assert.equal(preset.getAttribute('aria-pressed'), 'false');

  // 한 번 누르면 세 조건이 한꺼번에 — 오늘 오사카 지하 1장만 보이고, 다른 달(내일) 카드 때문에 전체 기간으로 전환
  preset.dispatch('click');
  assert.equal(preset.classList.contains('on'), true);
  assert.equal(preset.getAttribute('aria-pressed'), 'true');
  const visible = cards.filter((c) => !c.hidden).map((c) => c.dataset.id);
  assert.deepEqual(visible, ['hit']);
  assert.equal(els['summary-text'].innerHTML.includes('<b>1</b>건 표시'), true);
  // 활성 칩 스트립에 세 조건(cat=chika · region=osaka · quick=today)이 함께 걸린다
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="cat" data-clear-value="chika"'));
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="region" data-clear-value="osaka"'));
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="quick" data-clear-value="today"'));

  // 다시 누르면 프리셋 해제 — 세 조건 풀려 전체(4장)로 복귀
  preset.dispatch('click');
  assert.equal(preset.classList.contains('on'), false);
  assert.equal(cards.filter((c) => !c.hidden).length, 4);
});

test('𝕏⑥ ?event=<id> 공유 링크: 그 공연 카드 1장만 보이고, 다른 필터를 누르면 풀린다', () => {
  const now = Date.now();
  const today = jstDateStr(now, 0);
  const month = today.slice(0, 7);
  const specs = [
    { id: 'ev-a', dataset: { cat: 'chika', region: 'osaka', month, start: today, end: today } },
    { id: 'ev-b', dataset: { cat: 'kpop', region: 'tokyo', month, start: today, end: today } },
    { id: 'ev-c', dataset: { cat: 'chika', region: 'tokyo', month, start: today, end: today } },
  ];
  const { ctx, cards, els } = loadRuntime(specs, { defaultMonth: month, search: '?event=ev-b' });
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id), ['ev-b']);
  assert.equal(els['summary-text'].innerHTML.includes('<b>1</b>건 표시'), true);

  // 다른 필터를 누르면 pinned 해제 — 고른 조건의 일반 목록으로 돌아간다
  ctx.applyCatFilter('chika', false);
  const visible = cards.filter((c) => !c.hidden).map((c) => c.dataset.id);
  assert.ok(visible.includes('ev-a') && visible.includes('ev-c'));
  assert.ok(!visible.includes('ev-b'));
});

test('𝕏⑥ 카드 공유 — 하단 중복 𝕏 버튼 제거, 카드마다 상단 ↗ 공유 버튼(share-btn) 1개 + 시트의 X 공유', () => {
  const arts = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  assert.ok(arts.length > 100);
  assert.equal((PAGE_ALL.match(/class="btn-x-share"/g) || []).length, 0, '카드 하단 중복 𝕏 공유 버튼 없음');
  assert.equal((PAGE_ALL.match(/class="share-btn"/g) || []).length, arts.length, '상단 ↗ 공유 버튼 1개씩');
  assert.equal((PAGE.match(/<article class="ticket[^"]*"[^>]*>/g) || []).length, 40, '인라인 카드 40장');
  assert.ok(!TPL.includes('btn-x-share'), '템플릿에 중복 𝕏 버튼 CSS 없음');
  assert.ok(TPL.includes('id="share-x"'), '공유 시트의 X 공유 링크');
  assert.ok(TPL.includes('https://x.com/intent/tweet?text='), 'X intent 링크 규칙 유지');
  assert.ok(TPL.includes('[data-ko-href][data-ja-href]'));
});
