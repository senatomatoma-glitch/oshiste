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
 * 時期(월) 필터 0件 고착 버그 재발 방지 테스트.
 *  - 0件 칩이 #month-tabs ↔ #month-zero-chips 로 옮겨 다녀도 건수 갱신·클릭·정렬이 유지돼야 한다.
 *  - 한 번 0件으로 옮겨간 월 칩이 필터 해제 뒤에도 0件으로 얼어붙던 버그(2026-12-26 제보).
 * 기존 테스트 스텁은 querySelectorAll 이 항상 [] 라 월 칩 트리를 흉내 낼 수 없어서,
 * 이 테스트만 자식·클래스·data-* 선택자를 실제로 다루는 작은 DOM을 쓴다.
 */

function jstDateStr(nowMs, offsetDays) {
  const d = new Date(nowMs + 9 * 60 * 60 * 1000 + offsetDays * 24 * 60 * 60 * 1000);
  const p = (n) => (n < 10 ? '0' : '') + n;
  return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate());
}
function monthAdd(ym, n) {
  const [y, m] = ym.split('-').map(Number);
  const d = new Date(Date.UTC(y, m - 1 + n, 1));
  const p = (x) => (x < 10 ? '0' : '') + x;
  return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1);
}

function matchSimple(el, tok) {
  if (!el || el.nodeType === 3) return false;
  const attrRe = /\[([^\]=]+)(?:="([^"]*)")?\]/g;
  let am;
  let rest = tok;
  while ((am = attrRe.exec(tok))) {
    const name = am[1].trim();
    const val = am[2];
    if (name.startsWith('data-')) {
      const key = name.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      if (!Object.prototype.hasOwnProperty.call(el.dataset, key)) return false;
      if (val !== undefined && String(el.dataset[key]) !== val) return false;
    } else if (!Object.prototype.hasOwnProperty.call(el.attrs, name)) {
      return false;
    } else if (val !== undefined && el.attrs[name] !== val) {
      return false;
    }
  }
  rest = tok.replace(attrRe, '');
  const idm = rest.match(/#([\w-]+)/);
  if (idm && el.id !== idm[1]) return false;
  const classes = (rest.match(/\.([\w-]+)/g) || []).map((s) => s.slice(1));
  for (const c of classes) if (!el.classList.contains(c)) return false;
  const tagm = rest.match(/^([a-zA-Z][\w-]*)/);
  if (tagm && el.tagName !== tagm[1].toUpperCase()) return false;
  return true;
}

function matchComplex(el, tokens) {
  if (!matchSimple(el, tokens[tokens.length - 1])) return false;
  let node = el.parentNode;
  for (let i = tokens.length - 2; i >= 0; i--) {
    let found = false;
    while (node) {
      if (matchSimple(node, tokens[i])) { found = true; break; }
      node = node.parentNode;
    }
    if (!found) return false;
    node = node.parentNode;
  }
  return true;
}

function buildDom() {
  const all = [];
  const byId = {};

  function createText(text) {
    return { nodeType: 3, textContent: String(text == null ? '' : text), parentNode: null };
  }

  function createEl(tag, opts) {
    const o = opts || {};
    const classes = new Set((o.className || '').split(/\s+/).filter(Boolean));
    const listeners = {};
    const el = {
      nodeType: 1,
      tagName: String(tag).toUpperCase(),
      id: o.id || '',
      dataset: Object.assign({}, o.dataset || {}),
      attrs: Object.assign({}, o.attrs || {}),
      style: {},
      hidden: !!o.hidden,
      children: [],
      parentNode: null,
      _text: '',
      _html: '',
      listeners,
      classList: {
        add(c) { classes.add(c); },
        remove(c) { classes.delete(c); },
        contains(c) { return classes.has(c); },
        toggle(c, on) {
          const want = on === undefined ? !classes.has(c) : !!on;
          if (want) classes.add(c); else classes.delete(c);
          return want;
        },
      },
      get className() { return Array.from(classes).join(' '); },
      set className(v) {
        classes.clear();
        String(v || '').split(/\s+/).filter(Boolean).forEach((c) => classes.add(c));
      },
      setAttribute(k, v) {
        if (k === 'id') { el.id = String(v); return; }
        el.attrs[k] = String(v);
      },
      getAttribute(k) {
        if (k === 'id') return el.id || null;
        return Object.prototype.hasOwnProperty.call(el.attrs, k) ? el.attrs[k] : null;
      },
      removeAttribute(k) { delete el.attrs[k]; },
      addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
      dispatch(type, ev) {
        (listeners[type] || []).forEach((fn) => fn(ev || {}));
      },
      get firstChild() { return el.children[0] || null; },
      appendChild(child) {
        if (!child) return child;
        if (child.parentNode) child.parentNode.removeChild(child);
        child.parentNode = el;
        el.children.push(child);
        return child;
      },
      removeChild(child) {
        const i = el.children.indexOf(child);
        if (i >= 0) el.children.splice(i, 1);
        child.parentNode = null;
        return child;
      },
      remove() { if (el.parentNode) el.parentNode.removeChild(el); },
      // innerHTML 은 <span class="...">텍스트</span> 조각만 실제 자식 노드로 파싱한다(월 칩의 .m-count 용).
      get innerHTML() { return el._html; },
      set innerHTML(v) {
        el.children.forEach((c) => { c.parentNode = null; });
        el.children = [];
        const html = String(v == null ? '' : v);
        el._html = html;
        const re = /<span class="([^"]*)">([^<]*)<\/span>/g;
        let last = 0;
        let m;
        while ((m = re.exec(html))) {
          if (m.index > last) el.appendChild(createText(html.slice(last, m.index)));
          const sp = createEl('span', { className: m[1] });
          if (m[2]) sp.appendChild(createText(m[2]));
          el.appendChild(sp);
          last = re.lastIndex;
        }
        if (last < html.length) el.appendChild(createText(html.slice(last)));
      },
      get textContent() {
        if (!el.children.length) return el._text;
        return el.children.map((c) => c.textContent).join('');
      },
      set textContent(v) {
        el.children.forEach((c) => { c.parentNode = null; });
        el.children = [];
        el._text = '';
        if (v !== '' && v != null) el.appendChild(createText(v));
      },
      querySelectorAll(sel) { return queryAll(el, sel); },
      querySelector(sel) { return queryAll(el, sel)[0] || null; },
      closest(sel) {
        let node = el;
        while (node && node.nodeType === 1) {
          if (matchComplex(node, String(sel).trim().split(/\s+/))) return node;
          node = node.parentNode;
        }
        return null;
      },
      insertAdjacentElement() {},
      click() {},
    };
    all.push(el);
    if (el.id) byId[el.id] = el;
    return el;
  }

  function descendants(root) {
    const out = [];
    (function walk(node) {
      (node.children || []).forEach((c) => {
        if (c.nodeType === 1) { out.push(c); walk(c); }
      });
    })(root);
    return out;
  }

  function queryAll(root, sel) {
    const parts = String(sel).split(',').map((s) => s.trim()).filter(Boolean);
    const seen = new Set();
    const out = [];
    parts.forEach((p) => {
      const tokens = p.split(/\s+/).filter(Boolean);
      descendants(root).forEach((el) => {
        if (seen.has(el)) return;
        if (matchComplex(el, tokens)) { seen.add(el); out.push(el); }
      });
    });
    return out;
  }

  function el(id, tag, opts) {
    const o = Object.assign({ id: id || '' }, opts || {});
    return createEl(tag || 'div', o);
  }

  return { createEl, createText, queryAll, descendants, byId, all, el };
}

function loadRuntime(opts) {
  const { months, todayStr, cardSpecs } = opts;
  const dom = buildDom();
  const { createEl, createText, queryAll, byId } = dom;
  const body = createEl('body');

  // 카드 — hidden 여부·dataset 만 쓰는 가벼운 객체
  const strips = [0, 1, 2].map((i) => dom.el('strip-' + i, 'div', { hidden: true }));
  const cards = cardSpecs.map((spec) => {
    const star = dom.el('star-' + spec.id, 'button');
    return {
      dataset: {
        id: spec.id, cat: spec.cat || 'kpop', target: spec.target || 'idol',
        region: spec.region || 'osaka', month: spec.month, format: spec.format || 'solo',
        auto: spec.auto || '0', user: spec.user || '0',
        search: spec.search || 'artist venue osaka',
        start: spec.start || (spec.month + '-15'), end: spec.end || (spec.start || (spec.month + '-15')),
      },
      hidden: false,
      stars: [star],
      querySelector(sel) { return sel === '[data-fav]' ? star : null; },
      querySelectorAll() { return []; },
      insertAdjacentElement() {},
    };
  });

  // stats
  const statLabels = [0, 1, 2, 3].map((i) => createEl('span', { className: 'stat-lbl', id: 'stat-lbl-' + i }));

  // 필터 그룹 트리 (실제 HTML 구조와 같은 부모-자식)
  const regionFilters = dom.el('region-filters', 'div', { className: 'fgroup-body' });
  const regionMain = createEl('div', { className: 'chips-main' });
  regionFilters.appendChild(regionMain);
  ['osaka', 'kobe', 'tokyo', 'other', 'korea'].forEach((v) => {
    const chip = createEl('button', { className: 'chip sub fchip', dataset: { region: v } });
    chip.appendChild(createText(v));
    regionMain.appendChild(chip);
  });
  const regionZero = dom.el('region-zero', 'div', { hidden: true });
  const regionZeroChips = dom.el('region-zero-chips', 'div', { className: 'chips zero' });
  regionZero.appendChild(regionZeroChips);
  regionFilters.appendChild(regionZero);

  const catFilters = dom.el('cat-filters', 'div', { className: 'fgroup-body' });
  const catMain = createEl('div', { className: 'chips-main' });
  catFilters.appendChild(catMain);
  ['all', 'kpop', 'jidol', 'chika', 'artist', 'character', 'oshi'].forEach((v) => {
    const chip = createEl('button', { className: 'chip sub fchip' + (v === 'all' ? ' active' : ''), dataset: { cat: v } });
    chip.appendChild(createText(v));
    catMain.appendChild(chip);
  });
  const catZero = dom.el('cat-zero', 'div', { hidden: true });
  const catZeroChips = dom.el('cat-zero-chips', 'div', { className: 'chips zero' });
  catZero.appendChild(catZeroChips);
  catFilters.appendChild(catZero);

  const formatFilters = dom.el('format-filters', 'div', { className: 'fgroup-body' });
  const formatMain = createEl('div', { className: 'chips-main' });
  formatFilters.appendChild(formatMain);
  ['solo', 'multi', 'fes'].forEach((v) => {
    const chip = createEl('button', { className: 'chip multi fchip', dataset: { format: v } });
    chip.appendChild(createText(v));
    formatMain.appendChild(chip);
  });
  const formatZero = dom.el('format-zero', 'div', { hidden: true });
  const formatZeroChips = dom.el('format-zero-chips', 'div', { className: 'chips zero' });
  formatZero.appendChild(formatZeroChips);
  formatFilters.appendChild(formatZero);

  const quickFilters = dom.el('quick-filters', 'div', { className: 'fgroup-body' });
  const quickMain = createEl('div', { className: 'chips-main' });
  quickFilters.appendChild(quickMain);
  ['today', 'weekend'].forEach((v) => {
    const chip = createEl('button', { className: 'chip quick fchip', dataset: { quick: v }, attrs: { 'aria-pressed': 'false' } });
    chip.appendChild(createText(v));
    quickMain.appendChild(chip);
  });
  const quickZero = dom.el('quick-zero', 'div', { hidden: true });
  const quickZeroChips = dom.el('quick-zero-chips', 'div', { className: 'chips zero' });
  quickZero.appendChild(quickZeroChips);
  quickFilters.appendChild(quickZero);

  const monthGroup = dom.el('month-group', 'div', { className: 'fgroup-body' });
  const monthTabs = dom.el('month-tabs', 'div', { className: 'month-tabs', dataset: { default: months[0] } });
  monthTabs.setAttribute('role', 'tablist');
  monthGroup.appendChild(monthTabs);
  const monthZero = dom.el('month-zero', 'div', { hidden: true });
  const monthZeroChips = dom.el('month-zero-chips', 'div', { className: 'chips zero' });
  monthZero.appendChild(monthZeroChips);
  monthGroup.appendChild(monthZero);

  const search = dom.el('search', 'input');
  const clearSearch = dom.el('clear-search', 'button');
  const autoToggle = dom.el('auto-toggle', 'button', { dataset: { autoCount: '3' }, className: 'chip toggle toggle-card' });
  const autoSub = dom.el('auto-toggle-sub', 'span', { className: 't-sub' });
  autoToggle.appendChild(autoSub);
  const userToggle = dom.el('user-toggle', 'button', { dataset: { userCount: '1' }, className: 'chip toggle toggle-card' });
  const userSub = dom.el('user-toggle-sub', 'span', { className: 't-sub' });
  userToggle.appendChild(userSub);

  const list = dom.el('list', 'main');
  const filterSheet = dom.el('filter-sheet', 'section');
  const sheetBody = dom.el('sheet-body', 'div');
  const sheetTitleText = dom.el('sheet-title-text', 'span');
  const sheetSub = dom.el('sheet-sub', 'p');
  const sheetApplyLabel = dom.el('sheet-apply-label', 'span');
  const sheetApply = dom.el('sheet-apply', 'button');
  const sheetClose = dom.el('sheet-close', 'button');
  const sheetReset = dom.el('sheet-reset', 'button');
  const sheetScrim = dom.el('sheet-scrim', 'div');
  const activeStrip = dom.el('active-strip', 'div', { hidden: true });
  const summaryText = dom.el('summary-text', 'div');
  const pillRow = dom.el('pill-row', 'nav');
  const oshiBar = dom.el('oshi-bar', 'div', { hidden: true });
  const oshiChips = dom.el('oshi-chips', 'div');
  const favToggle = dom.el('fav-toggle', 'button', { className: 'fav-toggle summary-fav' });
  const empty = dom.el('empty', 'div', { hidden: true });
  const statFav = dom.el('stat-fav', 'span');
  const statTotal = dom.el('stat-total', 'span');
  const statOsaka = dom.el('stat-osaka', 'span');
  const statChika = dom.el('stat-chika', 'span');
  const pager = dom.el('pager', 'div', { hidden: true });
  const loadMore = dom.el('load-more', 'button', { dataset: { ko: '더 보기', ja: 'もっと見る' } });
  const langToggle = dom.el('lang-toggle', 'button');

  [list, search, clearSearch, autoToggle, userToggle, favToggle, empty, statFav, statTotal, statOsaka, statChika,
    pager, loadMore, langToggle, oshiBar, oshiChips, activeStrip, summaryText, pillRow,
    filterSheet, sheetBody, sheetTitleText, sheetSub, sheetApplyLabel, sheetApply, sheetReset, sheetClose, sheetScrim,
    regionFilters, catFilters, formatFilters, quickFilters, monthGroup].forEach((e) => body.appendChild(e));
  filterSheet.appendChild(sheetTitleText);
  filterSheet.appendChild(sheetSub);
  filterSheet.appendChild(sheetApplyLabel);
  filterSheet.appendChild(sheetApply);
  filterSheet.appendChild(sheetClose);
  filterSheet.appendChild(sheetReset);
  filterSheet.appendChild(sheetBody);
  body.appendChild(sheetScrim);

  const document = {
    body,
    documentElement: {
      attrs: { 'data-lang': 'ko' },
      getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
      setAttribute(k, v) { this.attrs[k] = String(v); },
    },
    getElementById(id) { return byId[id] || null; },
    querySelectorAll(sel) {
      if (sel === '#list .ticket') return cards;
      if (sel === '#list .aff-inline') return strips;
      if (sel === '.stats .stat-lbl') return statLabels;
      return queryAll(body, sel);
    },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    createElement(tag) { return createEl(tag); },
    createTextNode(text) { return createText(text); },
    addEventListener() {},
  };

  const store = {};
  const ctx = {
    document,
    location: { search: '' },
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); },
      removeItem(k) { delete store[k]; },
    },
    TextEncoder, Date, Math, JSON, String, Number, Array, Object, Set, Map, console,
    parseInt, isNaN, RegExp, decodeURIComponent, encodeURIComponent,
  };
  ctx.window = ctx;
  ctx.addEventListener = () => {};
  vm.createContext(ctx);
  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  vm.runInContext(m[1], ctx);
  return { ctx, cards, dom, store, els: byId };
}

function buildCards(months, todayStr) {
  const specs = [];
  let n = 0;
  // 첫 달의 일반 카드(오늘 날짜 2장과 따로)는 아직 끝나지 않은 날짜로 둔다 — 템플릿이 초기 렌더에서
  // 종료된 카드(종료일 < JST 오늘)를 자동 제외하기 때문. 월말이면 어쩔 수 없이 오늘로 둔다.
  const tomorrowStr = jstDateStr(Date.now(), 1);
  const m0Day = tomorrowStr.slice(0, 7) === months[0] ? tomorrowStr : todayStr;
  months.forEach((ym, idx) => {
    let count = idx === 0 ? 5 : 3;
    if (idx === 0) count = 3; // +2 today cards below ⇒ 5
    for (let i = 0; i < count; i++) {
      const region = idx === 0 ? (i < 2 ? 'osaka' : 'kobe') : 'tokyo';
      const day = idx === 0 ? m0Day : ym + '-15';
      specs.push({ id: 'c' + (n++), month: ym, region, start: day, end: day });
    }
  });
  specs.push({ id: 'today-1', month: todayStr.slice(0, 7), region: 'osaka', start: todayStr, end: todayStr });
  specs.push({ id: 'today-2', month: todayStr.slice(0, 7), region: 'osaka', start: todayStr, end: todayStr });
  return specs;
}

const monthOrder = (els) => els.map((x) => x.dataset.month);
const countTextOf = (chip) => {
  const s = chip.querySelector('.m-count');
  return s ? s.textContent : '';
};

test('時期 필터: 0件 월 칩이 #month-zero-chips 로 옮겨가도 건수·정렬이 유지되고 필터 해제 시 전부 복구된다', () => {
  const todayStr = jstDateStr(Date.now(), 0);
  const m0 = todayStr.slice(0, 7);
  // 데이터처럼 이번 달 + 다음 7개월 (8개월) — 全期間 + 8 = 9칩
  const months = Array.from({ length: 8 }, (_, i) => monthAdd(m0, i));
  const specs = buildCards(months, todayStr);
  const { ctx, els } = loadRuntime({ months, todayStr, cardSpecs: specs });

  const monthTabs = els['month-tabs'];
  const monthZero = els['month-zero'];
  const monthZeroChips = els['month-zero-chips'];
  const total = specs.length; // m0 5 + 7개월*3 = 26

  // 첫 로드: 全期間 맨 앞 + 8개월 오름차순, 0件 그룹 없음
  assert.equal(els['month-tabs'].querySelectorAll('.month-tab').length, 9);
  assert.deepEqual(monthOrder(monthTabs.querySelectorAll('.month-tab')), ['', ...months]);
  assert.equal(monthZeroChips.querySelectorAll('.month-tab').length, 0);
  assert.equal(monthZero.hidden, true);
  assert.equal(countTextOf(monthTabs.querySelector('.month-all')), '(' + total + '건)');
  months.forEach((ym, i) => {
    const chip = monthTabs.querySelectorAll('.month-tab')[i + 1];
    assert.equal(countTextOf(chip), (ym === months[0] ? 5 : 3) + '건', ym);
  });

  // 오늘 필터 → 이번 달 말고는 전부 0件 → 오름차순으로 zero-chips 로 이동
  ctx.applyQuickFilter('today');
  assert.equal(monthZero.hidden, false);
  assert.deepEqual(monthOrder(monthZeroChips.querySelectorAll('.month-tab')), months.slice(1));
  assert.deepEqual(monthOrder(monthTabs.querySelectorAll('.month-tab')), ['', months[0]]);
  monthZeroChips.querySelectorAll('.month-tab').forEach((chip) => {
    assert.equal(countTextOf(chip), '0건');
  });
  const todayCount = specs.filter((s) => s.month === months[0] && s.start <= todayStr && todayStr <= s.end).length;
  assert.equal(countTextOf(monthTabs.querySelectorAll('.month-tab')[1]), todayCount + '건');

  // 오늘 필터 해제 → zero-chips 에 있던 월 칩 건수가 다시 계산되어 전부 #month-tabs 로 복귀 (고착 버그 재현 지점)
  ctx.applyQuickFilter('');
  assert.equal(monthZero.hidden, true);
  assert.equal(monthZeroChips.querySelectorAll('.month-tab').length, 0);
  assert.deepEqual(monthOrder(monthTabs.querySelectorAll('.month-tab')), ['', ...months]);
  months.forEach((ym, i) => {
    const chip = monthTabs.querySelectorAll('.month-tab')[i + 1];
    assert.equal(countTextOf(chip), (ym === months[0] ? 5 : 3) + '건', ym + ' 복구');
  });
  assert.equal(countTextOf(monthTabs.querySelector('.month-all')), '(' + total + '건)');
});

test('時期 필터: 전체 0件(스크린샷 상황) 뒤 검색 해제 → 8개월 칩이 정상 건수로 오름차순 복귀 (7月·12月·5月… 뒤섞임 없음)', () => {
  const todayStr = jstDateStr(Date.now(), 0);
  const m0 = todayStr.slice(0, 7);
  const months = ['2026-12', '2027-01', '2027-02', '2027-03', '2027-04', '2027-05', '2027-06', '2027-07'];
  const specs = buildCards(months, todayStr);
  const { ctx, els } = loadRuntime({ months, todayStr, cardSpecs: specs });
  const monthTabs = els['month-tabs'];
  const monthZeroChips = els['month-zero-chips'];

  // 스크린샷과 같은 상태: 全期間(activeMonth="") 선택 → 어느 달도 active 가 아니다
  ctx.setActiveMonth('');
  assert.equal(monthTabs.querySelector('.month-all').classList.contains('active'), true);

  // 검색어로 전부 0件 → 全期間 빼고 8개월 칩 전부 0件 그룹으로 (오름차순 유지)
  const input = els['search'];
  input.value = 'zzz-no-match';
  input.listeners.input[0]();
  assert.equal(els['empty'].hidden, false);
  assert.deepEqual(monthOrder(monthZeroChips.querySelectorAll('.month-tab')), months);
  assert.deepEqual(monthOrder(monthTabs.querySelectorAll('.month-tab')), ['']);
  assert.equal(countTextOf(monthTabs.querySelectorAll('.month-tab')[0]), '(0건)');
  monthZeroChips.querySelectorAll('.month-tab').forEach((chip) => assert.equal(countTextOf(chip), '0건'));

  // 검색 해제 → 8개월 칩이 전부 정상 건수·오름차순으로 #month-tabs 복귀
  input.value = '';
  input.listeners.input[0]();
  assert.deepEqual(monthOrder(monthTabs.querySelectorAll('.month-tab')), ['', ...months]);
  assert.equal(monthZeroChips.querySelectorAll('.month-tab').length, 0);
  const got = monthTabs.querySelectorAll('.month-tab').slice(1).map(countTextOf);
  const want = months.map((ym) => (ym === '2026-12' ? 5 : 3) + '건');
  assert.deepEqual(got, want);

  // 여러 번 오갔다 와도 순서가 절대 흐트러지지 않는다
  ctx.applyQuickFilter('today');
  ctx.applyQuickFilter('');
  ctx.applyQuickFilter('weekend');
  ctx.applyQuickFilter('');
  assert.deepEqual(monthOrder(monthTabs.querySelectorAll('.month-tab')), ['', ...months]);
  assert.deepEqual(monthTabs.querySelectorAll('.month-tab').slice(1).map(countTextOf), want);
});

test('時期 필터: #month-zero-chips 안의 월 칩도 클릭으로 선택된다 (month-group 위임)', () => {
  const todayStr = jstDateStr(Date.now(), 0);
  const m0 = todayStr.slice(0, 7);
  const months = Array.from({ length: 8 }, (_, i) => monthAdd(m0, i));
  const specs = buildCards(months, todayStr);
  const { ctx, els } = loadRuntime({ months, todayStr, cardSpecs: specs });
  const monthGroup = els['month-group'];
  const monthZeroChips = els['month-zero-chips'];

  ctx.applyQuickFilter('today');
  const zeroChip = monthZeroChips.querySelectorAll('.month-tab').find((c) => c.dataset.month === months[3]);
  assert.ok(zeroChip, '0件 그룹의 3번째 달 칩');
  monthGroup.dispatch('click', { target: zeroChip });
  assert.equal(vm.runInContext('activeMonth', ctx), months[3]);
  assert.equal(zeroChip.classList.contains('active'), true);
  assert.equal(zeroChip.getAttribute('aria-selected'), 'true');
  // 활성 칩은 0件 그룹에 남지 않고 #month-tabs 로 돌아온다
  assert.equal(zeroChip.parentNode, els['month-tabs']);
  // 활성 월 칩 클릭으로 전체(全期間) 복귀
  const allChip = els['month-tabs'].querySelector('.month-all');
  monthGroup.dispatch('click', { target: allChip });
  assert.equal(vm.runInContext('activeMonth', ctx), '');
  assert.equal(allChip.classList.contains('active'), true);
  // 초기화 버튼 경로도 0件 그룹 칩까지 활성 표시를 맞춘다
  ctx.resetAllFilters();
  assert.equal(vm.runInContext('activeMonth', ctx), '');
  assert.equal(els['month-tabs'].querySelector('.month-all').classList.contains('active'), true);
});

test('다른 필터 축(지역·형식·장르) zero-chips: 칩 클릭·건수 갱신·원래 순서 복귀', () => {
  const todayStr = jstDateStr(Date.now(), 0);
  const m0 = todayStr.slice(0, 7);
  const months = Array.from({ length: 8 }, (_, i) => monthAdd(m0, i));
  const specs = buildCards(months, todayStr);
  const { ctx, els } = loadRuntime({ months, todayStr, cardSpecs: specs });
  const order = (container) => container.querySelectorAll('.chip').map((c) => c.dataset.region || c.dataset.format || c.dataset.cat);

  // 기본 활성 월(m0) 기준: 도쿄 카드는 다른 달에만 있어 0件 → zero-chips 로, 나머지는 원래 순서
  assert.deepEqual(order(els['region-filters'].querySelector('.chips-main')), ['osaka', 'kobe']);
  assert.deepEqual(order(els['region-zero-chips']), ['tokyo', 'other', 'korea']);
  // zero-chips 에 있던 칩의 건수도 필터 변화에 따라 갱신된다
  const regionCount = (box, region) => ctx.document.querySelector('#region-filters [data-region="' + region + '"]').querySelector('.chip-cnt').textContent;
  assert.equal(regionCount(els['region-filters'], 'tokyo'), '0');
  assert.equal(regionCount(els['region-filters'], 'osaka'), '4');

  // 全期間으로 바꾸면 도쿄가 21건으로 복귀 — 원래 자리(오사카·고베 다음, 나고야 앞)에 들어간다
  ctx.setActiveMonth('');
  assert.deepEqual(order(els['region-filters'].querySelector('.chips-main')), ['osaka', 'kobe', 'tokyo']);
  assert.deepEqual(order(els['region-zero-chips']), ['other', 'korea']);
  assert.equal(regionCount(els['region-filters'], 'tokyo'), '21');

  // 0件 그룹의 지역 칩 클릭도 동작 (region-filters 위임)
  const otherChip = els['region-zero-chips'].querySelector('[data-region="other"]');
  els['region-filters'].dispatch('click', { target: otherChip });
  assert.equal(vm.runInContext('activeRegion', ctx), 'other');
  assert.equal(otherChip.classList.contains('active'), true);
  ctx.applyRegionFilter('all');
  assert.deepEqual(order(els['region-zero-chips']), ['other', 'korea']);

  // 형식: 0件 그룹(multi·fes) 칩 클릭 → 활성화 + main 복귀, 해제하면 원래 순서 유지
  const formatZero = els['format-zero-chips'];
  assert.deepEqual(order(formatZero), ['multi', 'fes']);
  const fesChip = formatZero.querySelector('[data-format="fes"]');
  els['format-filters'].dispatch('click', { target: fesChip });
  assert.equal(vm.runInContext("activeFormats.has('fes')", ctx), true);
  assert.equal(fesChip.parentNode, els['format-filters'].querySelector('.chips-main'));
  ctx.clearFormatFilter('fes');
  assert.deepEqual(order(els['format-filters'].querySelector('.chips-main')), ['solo']);
  assert.deepEqual(order(formatZero), ['multi', 'fes']);

  // 장르: 0件 그룹 칩(예: jidol) 클릭 → 활성화, 초기화하면 전체 칩이 원래 순서대로
  const catZero = els['cat-zero-chips'];
  const jidolChip = catZero.querySelector('[data-cat="jidol"]');
  els['cat-filters'].dispatch('click', { target: jidolChip });
  assert.equal(vm.runInContext('activeCat', ctx), 'jidol');
  ctx.resetAllFilters();
  assert.deepEqual(order(els['cat-filters'].querySelector('.chips-main')), ['all', 'kpop']);
  assert.deepEqual(order(catZero), ['jidol', 'chika', 'artist', 'character', 'oshi']);
});

test('생성 페이지 idol-stay.html 에도 월 칩 수정이 그대로 실려 있다', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    assert.ok(text.includes('function monthTabEls()'), name);
    assert.ok(text.includes('monthTabEls().forEach'), name);
    assert.ok(text.includes('const mg = document.getElementById("month-group") || document.getElementById("month-tabs");'), name);
    assert.ok(text.includes('const cur = container.children ? Array.from(container.children) : [];'), name);
    assert.ok(text.includes('if (ka === "") return -1;'), name);
  }
});
