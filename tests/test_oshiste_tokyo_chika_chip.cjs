const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');

/*
 * ⚡ 원탭 프리셋 칩 「오늘의 도쿄 지하 / 今日の東京・地下アイドル」 = cat=chika & region=tokyo & quick=today
 * - 오사카 ↔ 도쿄 칩 상호 배타 전환, 같은 칩 재클릭 시 해제
 * - 딥링크 ?cat=chika&region=tokyo&quick=today&lang=ja 진입 시 활성 표시
 * - 모바일(390px) 필터 2줄 정렬: 윗줄 프리셋 2개 · 아랫줄 드롭다운 4개(地域·形式·時期·詳細)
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
    const star = makeEl('star-' + spec.id);
    return {
      dataset: Object.assign({
        id: spec.id, cat: 'kpop', target: 'idol', region: 'osaka', month: '2026-12', format: 'solo',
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
    'pill-row', 'pill-presets', 'active-strip', 'summary-text', 'sheet-sub', 'sheet-apply-label',
    'filter-sheet', 'sheet-scrim', 'sheet-close', 'sheet-apply', 'sheet-reset',
    'pill-preset-osaka-chika-today', 'pill-preset-tokyo-chika-today',
    'region-zero', 'region-zero-chips', 'cat-zero', 'cat-zero-chips', 'format-zero', 'format-zero-chips',
    'quick-zero', 'quick-zero-chips', 'month-zero', 'month-zero-chips'];
  ids.forEach((id) => { els[id] = makeEl(id); });
  els['load-more'].dataset = { ko: '더 보기', ja: 'もっと見る' };
  els['auto-toggle'].dataset = { autoCount: '3' };
  els['user-toggle'].dataset = { userCount: '1' };
  els['auto-toggle'].querySelector = () => makeEl('auto-toggle-sub');
  els['user-toggle'].querySelector = () => makeEl('user-toggle-sub');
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

function tokyoSpecs() {
  const now = Date.now();
  const today = jstDateStr(now, 0);
  const tomorrow = jstDateStr(now, 1);
  const month = today.slice(0, 7);
  return {
    month, today, tomorrow,
    specs: [
      { id: 'osaka-hit', dataset: { cat: 'chika', region: 'osaka', month, start: today, end: today } },
      { id: 'tokyo-hit', dataset: { cat: 'chika', region: 'tokyo', month, start: today, end: today } },
      { id: 'tokyo-kpop', dataset: { cat: 'kpop', region: 'tokyo', month, start: today, end: today } },
      // 12/31 처럼 내일이 다음 달이어도 기본 월 탭에 남도록 month 사용(날짜 경계 플레이키 방지)
      { id: 'tokyo-chika-tomorrow', dataset: { cat: 'chika', region: 'tokyo', month, start: tomorrow, end: tomorrow } },
    ],
  };
}
const visibleIds = (cards) => cards.filter((c) => !c.hidden).map((c) => c.dataset.id);

test('⚡ 도쿄 원탭 칩: 한 번 누르면 cat=chika · region=tokyo · quick=today 한꺼번에', () => {
  const { month, specs } = tokyoSpecs();
  const { cards, els, ctx } = loadRuntime(specs, { defaultMonth: month });
  const osaka = els['pill-preset-osaka-chika-today'];
  const tokyo = els['pill-preset-tokyo-chika-today'];

  assert.equal(tokyo.classList.contains('on'), false);
  assert.equal(tokyo.getAttribute('aria-pressed'), 'false');

  tokyo.dispatch('click');
  assert.equal(tokyo.classList.contains('on'), true);
  assert.equal(tokyo.getAttribute('aria-pressed'), 'true');
  assert.equal(osaka.classList.contains('on'), false);
  assert.equal(vm.runInContext('activeCat', ctx), 'chika');
  assert.equal(vm.runInContext('activeRegion', ctx), 'tokyo');
  assert.equal(vm.runInContext('activeQuick', ctx), 'today');
  assert.deepEqual(visibleIds(cards), ['tokyo-hit']);
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="cat" data-clear-value="chika"'));
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="region" data-clear-value="tokyo"'));
  assert.ok(els['active-strip'].innerHTML.includes('data-clear-kind="quick" data-clear-value="today"'));

  // 다시 누르면 해제 — 세 조건이 풀려 전체(4장) 복귀
  tokyo.dispatch('click');
  assert.equal(tokyo.classList.contains('on'), false);
  assert.equal(tokyo.getAttribute('aria-pressed'), 'false');
  assert.equal(vm.runInContext('activeRegion', ctx), 'all');
  assert.equal(cards.filter((c) => !c.hidden).length, 4);
});

test('⚡ 오사카 ↔ 도쿄 원탭 칩 상호 배타 전환', () => {
  const { month, specs } = tokyoSpecs();
  const { cards, els } = loadRuntime(specs, { defaultMonth: month });
  const osaka = els['pill-preset-osaka-chika-today'];
  const tokyo = els['pill-preset-tokyo-chika-today'];

  osaka.dispatch('click');
  assert.equal(osaka.classList.contains('on'), true);
  assert.equal(tokyo.classList.contains('on'), false);
  assert.deepEqual(visibleIds(cards), ['osaka-hit']);

  // 도쿄를 누르면 오사카가 꺼지고 도쿄만 켜진다
  tokyo.dispatch('click');
  assert.equal(tokyo.classList.contains('on'), true);
  assert.equal(osaka.classList.contains('on'), false);
  assert.deepEqual(visibleIds(cards), ['tokyo-hit']);

  // 다시 오사카 — 도쿄 꺼짐
  osaka.dispatch('click');
  assert.equal(osaka.classList.contains('on'), true);
  assert.equal(tokyo.classList.contains('on'), false);
  assert.deepEqual(visibleIds(cards), ['osaka-hit']);
});

test('⚡ 딥링크 ?cat=chika&region=tokyo&quick=today&lang=ja 진입 시 도쿄 칩이 활성 표시된다', () => {
  const { month, specs } = tokyoSpecs();
  const { cards, els, ctx } = loadRuntime(specs, {
    defaultMonth: month,
    search: '?cat=chika&region=tokyo&quick=today&lang=ja',
  });
  const osaka = els['pill-preset-osaka-chika-today'];
  const tokyo = els['pill-preset-tokyo-chika-today'];
  assert.equal(tokyo.classList.contains('on'), true);
  assert.equal(tokyo.getAttribute('aria-pressed'), 'true');
  assert.equal(osaka.classList.contains('on'), false);
  assert.deepEqual(visibleIds(cards), ['tokyo-hit']);
  assert.equal(vm.runInContext('activeRegion', ctx), 'tokyo');

  // 딥링크로 켜진 칩을 다시 누르면 해제된다
  tokyo.dispatch('click');
  assert.equal(tokyo.classList.contains('on'), false);
  assert.equal(cards.filter((c) => !c.hidden).length, 4);
});

test('모바일 필터 2줄 정렬 마크업·CSS: 윗줄 프리셋 2개 · 아랫줄 드롭다운 4개', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    assert.ok(text.includes('<div class="pill-presets" id="pill-presets"'), name);
    assert.ok(text.includes('id="pill-preset-osaka-chika-today"'), name);
    assert.ok(text.includes('id="pill-preset-tokyo-chika-today"'), name);
    assert.ok(text.includes('data-ko="⚡ 오늘의 도쿄 지하" data-ja="⚡ 今日の東京・地下アイドル"'), name);
    assert.ok(text.includes('data-ko="⚡ 오늘의 오사카 지하" data-ja="⚡ 今日の大阪・地下アイドル"'), name);
    assert.equal(text.split('id="pill-preset-osaka-chika-today"').length - 1, 1, name);
    assert.equal(text.split('id="pill-preset-tokyo-chika-today"').length - 1, 1, name);

    // 순서: 프리셋 그룹(오사카 → 도쿄) → 地域 → 形式 → 時期 → 詳細
    const presets = text.indexOf('id="pill-presets"');
    const osaka = text.indexOf('id="pill-preset-osaka-chika-today"');
    const tokyo = text.indexOf('id="pill-preset-tokyo-chika-today"');
    const region = text.indexOf('id="pill-region"');
    const format = text.indexOf('id="pill-format"');
    const month = text.indexOf('id="pill-month"');
    const more = text.indexOf('id="pill-more"');
    assert.ok(presets > 0 && presets < osaka && osaka < tokyo && tokyo < region, [name, 'order']);
    assert.ok(region < format && format < month && month < more, [name, 'pills']);

    // 두 프리셋은 pill-presets 안에, 드롭다운 4개는 pill-dropdowns 안에
    const presetsBlock = text.slice(presets, text.indexOf('</div>', presets));
    assert.ok(presetsBlock.includes('pill-preset-osaka-chika-today'), name);
    assert.ok(presetsBlock.includes('pill-preset-tokyo-chika-today'), name);
    assert.ok(!presetsBlock.includes('pill-region'), name);
    const dropdowns = text.indexOf('id="pill-dropdowns"');
    assert.ok(presets < dropdowns && dropdowns < region, [name, 'dropdowns wrapper']);
    const dropBlock = text.slice(dropdowns, text.indexOf('</nav>', dropdowns));
    for (const id of ['pill-region', 'pill-format', 'pill-month', 'pill-more']) {
      assert.ok(dropBlock.includes('id="' + id + '"'), [name, id]);
    }
  }

  // 모바일 2줄 CSS: pill-row 세로 2줄, 아랫줄 pill-dropdowns 는 nowrap 한 줄
  assert.ok(TPL.includes('.pill-row { display: flex; flex-direction: column; align-items: stretch; gap: 6px; min-width: 0; }'));
  assert.ok(TPL.includes('.pill-presets { display: flex; align-items: center; gap: 6px; min-width: 0; }'));
  assert.ok(TPL.includes('.pill-presets .pill.preset { flex: 1 1 0; min-width: 0; justify-content: center; padding: 0 8px; }'));
  assert.ok(TPL.includes('.pill-dropdowns { display: flex; align-items: center; gap: 3px; flex-wrap: nowrap; min-width: 0; }'));
  assert.ok(TPL.includes('.pill.more { margin-left: 0; flex: 1 1 auto; justify-content: center; }'));
  assert.ok(TPL.includes('.pill-row .pill { flex: 1 1 auto; justify-content: center; min-width: 0; }'));
  // 데스크톱은 한 줄 필 바로 복귀
  const desktop = TPL.slice(TPL.indexOf('@media (min-width: 900px) {'));
  assert.ok(desktop.includes('.pill-row { flex-direction: row; align-items: center; gap: 3px; }'));
  assert.ok(desktop.includes('.pill-presets { flex: 0 1 auto; }'));
  assert.ok(desktop.includes('.pill-row .pill.more { margin-left: auto; flex: 0 0 auto; }'));
  // JS
  assert.ok(TPL.includes('function presetChipActive(region)'));
  assert.ok(TPL.includes('applyPresetChip("tokyo")'));
  assert.ok(PAGE.includes('applyPresetChip("tokyo")'));
});
