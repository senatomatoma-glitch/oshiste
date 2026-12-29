const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const TEAM_JS = read('assets/team-card.js');

/*
 * 오시스테 「이 팀의 다른 공연 보기」 — 팀 필터 안내 바 → 팀 공연 달력 → 공연 카드 목록.
 *  - 팀 프로필의 📅 버튼(viewOtherShows)을 누르면 모달을 닫고,
 *    #month-tabs 와 #month-zero-chips 를 포함한 필터를 모두 비운 뒤 팀명으로 필터링한다.
 *  - 화면 위에서부터 팀 필터 안내 바(팀명·공연 N건·전체 보기) → 팀 공연 달력(팀 공연 날짜만 강조) → 목록.
 *  - 「전체 보기」를 누르면 검색어·필터를 비워 기본 월 목록으로 돌아가고 달력은 숨는다.
 * 기존 테스트 스텁은 월 칩 트리를 흉내 낼 수 없어서, 이 테스트만 자식·클래스·data-* 선택자를 다루는 작은 DOM 을 쓴다.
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
function ymLabel(ym) {
  const [y, m] = String(ym).split('-');
  return y + '년 ' + Number(m) + '월';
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
      disabled: false,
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
      get childNodes() { return el.children; },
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
      scrollIntoView() { el.scrolled = true; },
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

/* 템플릿 첫 <script>(필터·달력)와 team-card.js 를 같은 작은 DOM 위에서 실제로 실행한다. */
function loadRuntime(opts) {
  const { months, defaultMonth, cardSpecs } = opts;
  const dom = buildDom();
  const { createEl, createText, queryAll, byId } = dom;
  const body = createEl('body');

  const strips = [0, 1, 2].map((i) => dom.el('strip-' + i, 'div', { hidden: true }));
  const cards = cardSpecs.map((spec) => {
    const star = dom.el('star-' + spec.id, 'button');
    return {
      dataset: {
        id: spec.id, cat: spec.cat || 'chika', target: spec.target || 'idol',
        region: spec.region || 'osaka', month: spec.month, format: spec.format || 'solo',
        auto: spec.auto || '0', user: spec.user || '0',
        search: spec.search || 'artist venue osaka',
        start: spec.start, end: spec.end || spec.start,
      },
      hidden: false,
      stars: [star],
      querySelector(sel) { return sel === '[data-fav]' ? star : null; },
      querySelectorAll() { return []; },
      insertAdjacentElement() {},
      scrollIntoView() { this.scrolled = true; },
    };
  });

  const statLabels = [0, 1, 2, 3].map((i) => createEl('span', { className: 'stat-lbl', id: 'stat-lbl-' + i }));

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
  const monthTabs = dom.el('month-tabs', 'div', { className: 'month-tabs', dataset: { default: defaultMonth } });
  monthTabs.setAttribute('role', 'tablist');
  monthTabs.setAttribute('data-default', defaultMonth);
  monthGroup.appendChild(monthTabs);
  const monthZero = dom.el('month-zero', 'div', { hidden: true });
  const monthZeroChips = dom.el('month-zero-chips', 'div', { className: 'chips zero' });
  monthZero.appendChild(monthZeroChips);
  monthGroup.appendChild(monthZero);

  // 팀 필터 안내 바 + 팀 공연 달력 (page markup 과 같은 id)
  const teamCal = dom.el('team-cal', 'section', { hidden: true });
  const teamCalBar = dom.el('team-cal-bar', 'div');
  const teamCalName = dom.el('team-cal-name', 'strong');
  const teamCalCount = dom.el('team-cal-count', 'span');
  const teamCalClear = dom.el('team-cal-clear', 'button');
  const teamCalBody = dom.el('team-cal-body', 'div');
  const teamCalPrev = dom.el('team-cal-prev', 'button');
  const teamCalMonth = dom.el('team-cal-month', 'span');
  const teamCalNext = dom.el('team-cal-next', 'button');
  const teamCalWeekdays = dom.el('team-cal-weekdays', 'div');
  const teamCalGrid = dom.el('team-cal-grid', 'div');
  const teamCalEmpty = dom.el('team-cal-empty', 'p', { hidden: true });
  body.appendChild(teamCalBar);
  teamCalBar.appendChild(teamCalName);
  teamCalBar.appendChild(teamCalCount);
  teamCalBar.appendChild(teamCalClear);
  teamCalBody.appendChild(teamCalPrev);
  teamCalBody.appendChild(teamCalMonth);
  teamCalBody.appendChild(teamCalNext);
  teamCalBody.appendChild(teamCalWeekdays);
  teamCalBody.appendChild(teamCalGrid);
  teamCal.appendChild(teamCalBar);
  teamCal.appendChild(teamCalBody);
  teamCal.appendChild(teamCalEmpty);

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
    readyState: 'complete',
    documentElement: {
      attrs: { 'data-lang': 'ko' },
      classList: { add() {}, remove() {}, contains() { return false; } },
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
    removeEventListener() {},
  };

  const store = {};
  const localStorage = {
    getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
    setItem(k, v) { store[k] = String(v); },
    removeItem(k) { delete store[k]; },
  };
  const windowObj = { addEventListener() {}, removeEventListener() {}, location: { search: opts.search || '' } };
  // 타이머는 실제로 걸지 않고 기록만 한다 — 자정 D-DAY 타이머(scheduleDdayMidnight)가 살아 있으면 node --test 가 끝나지 않는다
  const timers = [];
  const fakeSetTimeout = (fn, ms) => { timers.push({ fn: fn, ms: ms }); return timers.length; };

  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  const pageFactory = new Function(
    'document', 'window', 'location', 'localStorage', 'TextEncoder', 'console', 'setTimeout',
    m[1] + '\n;return {' +
      '\n  apply: applyTeamShowFilter,' +
      '\n  clear: clearTeamShowFilter,' +
      '\n  active: teamFilterActive,' +
      '\n  state: function () { return { activeMonth: activeMonth, teamFilterName: teamFilterName, teamFilterSource: teamFilterSource, searchTerm: searchTerm, includeUser: includeUser }; }' +
      '\n};'
  );
  const api = pageFactory(document, windowObj, { search: opts.search || '' }, localStorage, TextEncoder, console, fakeSetTimeout);

  // 팀 프로필 모달 스크립트(team-card.js)도 같은 window·document 위에서 실행 — 📅 버튼의 viewOtherShows 경로를 그대로 탄다
  // setTimeout 도 가짜 타이머를 넘겨 모달 숨김(260ms) 후 콜백 순서를 테스트가 직접 확인한다
  const teamFactory = new Function(
    'window', 'document', 'localStorage', 'setTimeout',
    TEAM_JS
  );
  teamFactory(windowObj, document, localStorage, fakeSetTimeout);

  return { api, windowObj, document, cards, dom, store, els: byId, timers };
}

test('「이 팀의 다른 공연 보기」: 안내 바 → 팀 공연 달력 → 목록, 전체 보기로 기본 목록 복귀', () => {
  const now = Date.now();
  const todayStr = jstDateStr(now, 0);
  const m0 = todayStr.slice(0, 7);
  const mA = monthAdd(m0, 1);
  const mB = monthAdd(m0, 2);
  const defaultMonth = m0;
  const months = [m0, mA, mB];
  const d1 = mA + '-10';
  const d2 = mA + '-11';
  const d3 = mB + '-15';
  const specs = [
    { id: 'today', month: m0, start: todayStr, end: todayStr, search: 'today live osaka' },
    { id: 's1', month: mA, start: d1, end: d1, search: 'sugar spark osaka chika' },
    { id: 's2', month: mA, start: d2, end: d2, search: 'sugar spark osaka chika' },
    { id: 's3', month: mB, start: d3, end: d3, search: 'sugar spark osaka chika' },
    { id: 'o1', month: mA, start: d1, end: d1, search: 'other team osaka chika' },
  ];
  const { api, windowObj, cards, els, timers } = loadRuntime({ months, defaultMonth, cardSpecs: specs });

  // 처음에는 팀 필터가 꺼져 있어 달력이 숨겨져 있고 기본 월 탭이 켜져 있다
  assert.equal(els['team-cal'].hidden, true);
  assert.equal(api.state().activeMonth, defaultMonth);
  assert.equal(api.active(), false);

  // 📅 이 팀의 다른 공연 보기 버튼(viewOtherShows)을 누른 것과 같은 경로
  assert.equal(typeof windowObj.OshisteTeamCard.viewOtherShows, 'function');
  windowObj.OshisteTeamCard.viewOtherShows('SUGAR SPARK');
  // 스크롤은 팀 필터 안내 바·달력이 있는 #team-cal 맨 위로(block: start)
  const scrollTimer = timers.filter((t) => t.ms === 60).pop();
  assert.ok(scrollTimer, '팀 달력으로 스크롤하는 타이머');
  scrollTimer.fn();
  assert.equal(els['team-cal'].scrolled, true);

  // 검색어 · 월 필터 초기화(전체 기간) · 팀 필터 활성
  assert.equal(els['search'].value, 'SUGAR SPARK');
  assert.equal(api.state().searchTerm, 'sugar spark');
  assert.equal(api.state().activeMonth, '');
  assert.equal(api.state().teamFilterName, 'SUGAR SPARK');
  assert.equal(api.state().includeUser, true);
  assert.equal(api.active(), true);

  // #month-tabs·#month-zero-chips: 전체 탭 활성 + 0건 월 칩에 active 가 남아 있지 않다
  assert.equal(els['month-tabs'].querySelector('.month-all').classList.contains('active'), true);
  assert.equal(els['month-tabs'].querySelector('.month-all').getAttribute('aria-selected'), 'true');
  const zeroChips = els['month-zero-chips'].querySelectorAll('.month-tab');
  assert.equal(zeroChips.length, 1);
  assert.equal(zeroChips[0].dataset.month, m0);
  zeroChips.forEach((chip) => {
    assert.equal(chip.classList.contains('active'), false);
    assert.equal(chip.getAttribute('aria-selected'), 'false');
  });
  els['month-tabs'].querySelectorAll('.month-tab').forEach((tab) => {
    if (tab.dataset.month === '') return;
    assert.equal(tab.classList.contains('active'), false);
  });

  // 팀 필터 안내 바: 팀명 + 공연 3건 + 전체 보기 버튼
  assert.equal(els['team-cal'].hidden, false);
  assert.equal(els['team-cal-name'].textContent, 'SUGAR SPARK');
  assert.equal(els['team-cal-count'].textContent, ' 공연 3건');
  assert.equal(els['team-cal-clear'].textContent, '전체 보기');

  // 달력: 팀 공연이 있는 첫 달(mA) → 팀 공연 날짜(d1·d2)만 has-show
  assert.equal(els['team-cal-month'].textContent, ymLabel(mA));
  const showDays = els['team-cal-grid'].querySelectorAll('.tc-cell.has-show').map((c) => c.dataset.day).sort();
  assert.deepEqual(showDays, [d1, d2].sort());
  assert.equal(els['team-cal-prev'].disabled, true);
  assert.equal(els['team-cal-next'].disabled, false);
  assert.equal(els['team-cal-next'].dataset.month, mB);
  assert.equal(els['team-cal-weekdays'].children.length, 7);

  // 그 바로 밑 목록: 팀 공연 3건만 보이고 다른 팀·오늘 카드는 숨는다
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id).sort(), ['s1', 's2', 's3']);

  // 다음 달 버튼 → 다음 팀 공연 월(mB)의 팀 공연 날짜(d3)
  els['team-cal-next'].dispatch('click', {});
  assert.equal(els['team-cal-month'].textContent, ymLabel(mB));
  assert.deepEqual(els['team-cal-grid'].querySelectorAll('.tc-cell.has-show').map((c) => c.dataset.day), [d3]);
  assert.equal(els['team-cal-next'].disabled, true);
  assert.equal(els['team-cal-prev'].disabled, false);
  // 이전 버튼으로 되돌아온다
  els['team-cal-prev'].dispatch('click', {});
  assert.equal(els['team-cal-month'].textContent, ymLabel(mA));

  // 「전체 보기」: 검색어·필터를 비워 기본 월 목록으로 복귀, 달력 숨김
  els['team-cal-clear'].dispatch('click', {});
  assert.equal(els['team-cal'].hidden, true);
  assert.equal(els['search'].value, '');
  assert.equal(api.state().teamFilterName, '');
  assert.equal(api.state().searchTerm, '');
  assert.equal(api.state().activeMonth, defaultMonth);
  assert.equal(api.active(), false);
  assert.equal(els['month-tabs'].querySelector('.month-all').classList.contains('active'), false);
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id), ['today']);
});

test('「이 팀의 다른 공연 보기」: 일본어 모드 문구(すべて表示 / の公演 N件)와 검색어를 고치면 팀 필터 해제', () => {
  const now = Date.now();
  const todayStr = jstDateStr(now, 0);
  const m0 = todayStr.slice(0, 7);
  const mA = monthAdd(m0, 1);
  const d1 = mA + '-20';
  const specs = [
    { id: 'today', month: m0, start: todayStr, end: todayStr, search: 'today live osaka' },
    { id: 's1', month: mA, start: d1, end: d1, search: 'sugar spark osaka' },
  ];
  const { api, windowObj, document, els, cards } = loadRuntime({ months: [m0, mA], defaultMonth: m0, cardSpecs: specs });

  // 한국어 모드
  windowObj.OshisteTeamCard.viewOtherShows('SUGAR SPARK');
  assert.equal(els['team-cal-count'].textContent, ' 공연 1건');
  assert.equal(els['team-cal-clear'].textContent, '전체 보기');
  assert.deepEqual(els['team-cal-grid'].querySelectorAll('.tc-cell.has-show').map((c) => c.dataset.day), [d1]);
  assert.equal(els['team-cal-weekdays'].children.map((s) => s.textContent).join(''), '일월화수목금토');

  // 일본어 모드로 다시 그리면(applyLang → refreshFilterUiLang → syncFavsAndFilter 경로) 문구도 일본어
  document.documentElement.setAttribute('data-lang', 'ja');
  api.apply('SUGAR SPARK');
  assert.equal(els['team-cal-count'].textContent, ' の公演 1件');
  assert.equal(els['team-cal-clear'].textContent, 'すべて表示');
  assert.equal(els['team-cal-month'].textContent, mA.slice(0, 4) + '年' + Number(mA.slice(5, 7)) + '月');
  assert.equal(els['team-cal-weekdays'].children.map((s) => s.textContent).join(''), '日月火水木金土');
  document.documentElement.setAttribute('data-lang', 'ko');

  // 검색어를 직접 고치면 팀 안내 바·달력이 접히고 일반 검색 결과로 전환
  els['search'].value = 'today';
  els['search'].dispatch('input', {});
  assert.equal(api.active(), false);
  assert.equal(els['team-cal'].hidden, true);
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id), ['today']);
});

test('템플릿·생성 페이지·team-card.js 에 팀 필터 안내 바와 팀 공연 달력이 실려 있다', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    for (const needle of [
      'class="team-cal" id="team-cal"',
      'id="team-cal-name"',
      'id="team-cal-count"',
      'id="team-cal-clear"',
      'id="team-cal-prev"',
      'id="team-cal-next"',
      'id="team-cal-month"',
      'id="team-cal-weekdays"',
      'id="team-cal-grid"',
      'id="team-cal-empty"',
      '.team-cal {',
      '.tc-cell.has-show',
      'function renderTeamCalendar()',
      'function applyTeamShowFilter(name)',
      'function clearTeamShowFilter()',
      'window.OshisteTeamFilter = {',
      'scrollIntoView({ behavior: "smooth", block: "start" })',
      'renderTeamCalendar();',
      'teamFilterName = "";',
    ]) {
      assert.ok(text.includes(needle), name + ' :: ' + needle);
    }
    // 달력·안내 바는 필터(.controls) 아래, 공연 목록(#list) 위에 온다
    const iControls = text.indexOf('<section class="controls"');
    const iTeamCal = text.indexOf('<section class="team-cal" id="team-cal"');
    const iList = text.indexOf('<main class="list" id="list">');
    assert.ok(iControls >= 0 && iTeamCal > iControls && iList > iTeamCal, name + ' :: 배치 순서');
  }
  for (const needle of [
    'window.OshisteTeamFilter',
    'window.OshisteTeamFilter.apply(name)',
    '#month-tabs .month-tab, #month-zero-chips .month-tab',
    'block: "start"',
    'viewOtherShows: viewOtherShows',
  ]) {
    assert.ok(TEAM_JS.includes(needle), 'team-card.js :: ' + needle);
  }
});

test('상단 메뉴 칩(🌟 이달의 신인): 모바일은 핵심 5탭 + 더보기 3×2 그리드(딱 2줄)이고 ① 랭킹 → ② 이달의 신인 → ③ 뉴스 → ④ 기념일 순서로 앞쪽에 온다', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    // .hero-meta 는 더 이상 display:none 으로 숨기지 않는다 (hero-sub 만 숨김)
    assert.ok(!text.includes('.hero-meta, .hero-sub { display: none; }'), name + ' :: hero-meta 숨김 제거');
    assert.ok(text.includes('.hero-sub { display: none; }'), name + ' :: hero-sub 숨김 유지');
    // 모바일( <900px ) 핵심 5탭 + '더보기' 3×2 그리드, 나머지는 .hero-meta-more 펼침 + 데스크톱 flex-wrap 유지
    assert.ok(text.includes('.hero-meta { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));'), name + ' :: 모바일 3×2 그리드');
    assert.ok(text.includes('.hero-meta > .hero-meta-more { order: 3; grid-column: 1 / -1; display: none;'), name + ' :: 더보기 접힘');
    assert.ok(text.includes('.hero-meta[data-more-open="true"] > .hero-meta-more { display: flex; }'), name + ' :: 더보기 펼침');
    assert.ok(text.includes('<button class="hero-board hero-more-btn"'), name + ' :: 더보기 버튼');
    assert.ok(text.includes('.hero-meta .hero-board { min-height: 28px; height: 28px;'), name + ' :: 컴팩트 높이');
    assert.ok(text.includes('@media (max-width: 899.98px) {'), name);
    assert.ok(text.includes('.hero-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }'), name + ' :: 데스크톱 wrap 유지');
    // 순서(2026-12-28 승인): ① 랭킹 → ② 이달의 신인 → ③ 뉴스 → ④ 기념일 → ⑤ 주목 TOP 10 → ⑥ 회장 가이드 → ⑦ 내 원정
    //   → ⑧ 광고·홍보·배너 → ⑨ 게시판 → ⑩ 굿즈·체키 주문 → ⑪ 공동구매 → ⑫ 오시 게시판
    //       0건인 게시판·굿즈·공동구매·오시 게시판은 삭제하지 않고 맨 뒤로.
    const iRank = text.indexOf('class="hero-board" href="ranking.html"');
    const iRookies = text.indexOf('class="hero-board" href="rookies.html"');
    const iNews = text.indexOf('class="hero-board" href="news.html"');
    const iAnni = text.indexOf('class="hero-board" href="anniversary.html"');
    const iTop = text.indexOf('class="hero-board" href="top.html"');
    const iVenues = text.indexOf('class="hero-board" href="venues.html"');
    const iPlanner = text.indexOf('class="hero-board planner-entry" href="planner.html"');
    const iBoard = text.indexOf('href="board.html" data-ko="🎟️ 게시판"');
    const iShop = text.indexOf('href="shop.html" data-ko="🛍 굿즈·체키 주문"');
    const iGroup = text.indexOf('href="groupbuy.html" data-ko="🎂 공동구매"');
    const iOshi = text.indexOf('href="oshi-board.html" data-ko="👑 오시 게시판"');
    assert.ok(iRank > 0 && iRookies > iRank && iNews > iRookies && iAnni > iNews && iTop > iAnni && iVenues > iTop && iPlanner > iVenues, name + ' :: 인기 메뉴 앞쪽 배치');
    assert.ok(iBoard > iPlanner && iShop > iBoard && iGroup > iShop && iOshi > iGroup, name + ' :: 0건 메뉴 맨 뒤');
    assert.ok(text.includes('data-ko="🌟 이달의 신인" data-ja="🌟 今月の新人"'), name);
  }
});

test('P0-1: 「이 팀의 다른 공연 보기」는 팀 프로필 팝업이 완전히 숨겨진 뒤에 팀 필터를 적용한다', () => {
  const now = Date.now();
  const todayStr = jstDateStr(now, 0);
  const m0 = todayStr.slice(0, 7);
  const mA = monthAdd(m0, 1);
  const d1 = mA + '-10';
  const specs = [
    { id: 's1', month: mA, start: d1, end: d1, search: 'sugar spark osaka chika' },
    { id: 'o1', month: mA, start: d1, end: d1, search: 'other team osaka chika' },
  ];
  const { windowObj, cards, els, timers, document } = loadRuntime({ months: [m0, mA], defaultMonth: m0, cardSpecs: specs });

  // 팀 프로필 팝업을 연다 → .tc-overlay.tc-show 가 보이고 html.tc-open 으로 스크롤이 잠긴다
  windowObj.OshisteTeamCard.open('SUGAR SPARK');
  const overlay = document.body.children.find((c) => c.id === 'team-card-overlay');
  assert.ok(overlay, 'team-card-overlay created');
  assert.equal(overlay.classList.contains('tc-show'), true);
  assert.equal(overlay.hidden, false);
  assert.ok(!els['search'].value, '검색어는 아직 비어 있다');

  // 📅 클릭: 먼저 팝업을 닫기 시작하고, 아직 숨김 전에는 팀 필터·달력을 건드리지 않는다
  windowObj.OshisteTeamCard.viewOtherShows('SUGAR SPARK');
  assert.equal(overlay.classList.contains('tc-show'), false, 'tc-show 제거');
  assert.ok(!els['search'].value, '팝업이 숨겨지기 전에는 필터 적용 안 함');
  assert.equal(els['team-cal'].hidden, true);

  // 260ms 뒤 overlay.hidden = true 가 된 바로 그 시점에 팀 필터 적용(안내 바·달력·목록)
  const hideTimer = timers.filter((t) => t.ms === 260).pop();
  assert.ok(hideTimer, '모달 숨김 타이머');
  hideTimer.fn();
  assert.equal(overlay.hidden, true, 'popup hidden');
  assert.equal(els['search'].value, 'SUGAR SPARK');
  assert.equal(els['team-cal'].hidden, false);
  assert.equal(els['team-cal-name'].textContent, 'SUGAR SPARK');
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id), ['s1']);

  // 그 다음 달력으로 스크롤
  const scrollTimer = timers.filter((t) => t.ms === 60).pop();
  assert.ok(scrollTimer, '스크롤 타이머');
  scrollTimer.fn();
  assert.equal(els['team-cal'].scrolled, true);
});

test('P0-1: 팝업이 이미 닫혀 있으면(오버레이 없음) 「이 팀의 다른 공연 보기」는 즉시 필터를 적용한다', () => {
  const now = Date.now();
  const todayStr = jstDateStr(now, 0);
  const m0 = todayStr.slice(0, 7);
  const specs = [{ id: 's1', month: m0, start: todayStr, end: todayStr, search: 'sugar spark osaka' }];
  const { windowObj, els, cards } = loadRuntime({ months: [m0], defaultMonth: m0, cardSpecs: specs });
  windowObj.OshisteTeamCard.viewOtherShows('SUGAR SPARK');
  assert.equal(els['search'].value, 'SUGAR SPARK');
  assert.equal(els['team-cal'].hidden, false);
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id), ['s1']);
});

test('신인 카드 원탭 연결: idol-stay.html?team=<팀명> 로 들어오면 로드 직후 팀 필터(안내 바 → 달력 → 목록)가 열린다', () => {
  const now = Date.now();
  const todayStr = jstDateStr(now, 0);
  const m0 = todayStr.slice(0, 7);
  const mA = monthAdd(m0, 1);
  const d1 = mA + '-12';
  const specs = [
    { id: 's1', month: mA, start: d1, end: d1, search: 'sugar spark osaka chika' },
    { id: 'o1', month: mA, start: d1, end: d1, search: 'other team osaka chika' },
    { id: 'w1', month: mA, start: d1, end: d1, search: 'ワッツ◎さーくる osaka chika' },
  ];
  // 한글·기호가 있는 팀명(ワッツ◎さーくる)을 encodeURIComponent 로 넣은 실제 링크 모양
  const q = '?team=' + encodeURIComponent('ワッツ◎さーくる');
  const { api, els, cards, timers } = loadRuntime({ months: [m0, mA], defaultMonth: m0, cardSpecs: specs, search: q });
  assert.equal(api.state().teamFilterName, 'ワッツ◎さーくる');
  assert.equal(api.state().activeMonth, '');
  assert.equal(els['search'].value, 'ワッツ◎さーくる');
  assert.equal(els['team-cal'].hidden, false);
  assert.equal(els['team-cal-name'].textContent, 'ワッツ◎さーくる');
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.dataset.id), ['w1']);
  // 로드 직후 달력 위치로 스크롤
  const scrollTimer = timers.filter((t) => t.ms === 60).pop();
  assert.ok(scrollTimer);
  scrollTimer.fn();
  assert.equal(els['team-cal'].scrolled, true);
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    for (const needle of ['function applyTeamQueryParam()', 'queryParam("team")', 'window.OshisteTeamFilter.apply(qTeam)']) {
      assert.ok(text.includes(needle), name + ' :: ' + needle);
    }
  }
});
