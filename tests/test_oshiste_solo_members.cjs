const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TEAM_CARD = read('assets/team-card.js');
const CSS = read('assets/team-card.css');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const PAGE_ALL = require('./oshiste_page_helper.js').fullPageHtml();  // ① 인라인 40장 + 지연 로딩 청크 카드 전체
const TEAMS = JSON.parse(read('data/idol_teams.json'));

/*
 * 👥 단독 공연(출연 1팀) — 출연 칩 바로 아래에 멤버 사진·이름·개인 𝕏 버튼을 클릭 없이 바로 노출.
 *  - 출연 팀이 정확히 1팀(team-link 1개)이고 그 팀이 idol_teams.json 의 memberProfiles 를 가질 때만.
 *  - 2팀 이상(합동·서킷·대반)은 기존 그룹명 칩만(클릭 → 팀 팝업).
 *  - 1팀이지만 memberProfiles 가 없으면 빈 영역을 만들지 않는다.
 *  - 멤버 이름은 data-ko/data-ja 로 KO/JA 즉시 전환.
 */

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}
const teamByNorm = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));
const lookup = (name) => teamByNorm.get(normName(name)) || null;

function makeNode(tag) {
  const attrs = {};
  const classes = new Set();
  const node = {
    tagName: String(tag || 'div').toUpperCase(),
    children: [],
    attrs,
    textContent: '',
    href: '',
    src: '',
    alt: '',
    title: '',
    target: '',
    rel: '',
    loading: '',
    decoding: '',
    referrerPolicy: '',
    hidden: false,
    dataset: {},
    get className() { return Array.from(classes).join(' '); },
    set className(v) { classes.clear(); String(v || '').split(/\s+/).filter(Boolean).forEach((c) => classes.add(c)); },
    classList: {
      add(c) { classes.add(c); },
      remove(c) { classes.delete(c); },
      contains(c) { return classes.has(c); }
    },
    setAttribute(k, v) {
      attrs[k] = String(v);
      if (k === 'class') node.className = String(v);
      if (k === 'href') node.href = String(v);
    },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    appendChild(child) { node.children.push(child); child.parentNode = node; return child; },
    addEventListener() {},
    removeEventListener() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
    closest() { return null; }
  };
  return node;
}

function walk(node, out) {
  (out = out || []).push(node);
  (node.children || []).forEach((c) => walk(c, out));
  return out;
}
function byClass(root, cls) {
  return walk(root).filter((n) => String(n.className || '').split(/\s+/).includes(cls));
}

function loadApi(lang) {
  const docEl = makeNode('html');
  docEl.setAttribute('data-lang', lang || 'ko');
  const listeners = {};
  const document = {
    documentElement: docEl,
    readyState: 'complete',
    body: makeNode('body'),
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    removeEventListener() {},
    querySelectorAll() { return []; },
    querySelector() { return null; },
    createElement(tag) { return makeNode(tag); },
    getElementById() { return null; },
    contains() { return false; }
  };
  const store = {};
  const ctx = {
    console,
    document,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); },
      removeItem(k) { delete store[k]; }
    },
    fetch() { return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) }); },
    setTimeout() { return 1; },
    clearTimeout() {},
    MutationObserver: function () { this.observe = () => {}; },
    CustomEvent: function (type, opts) { this.type = type; this.detail = opts && opts.detail; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  return { api: ctx.window.OshisteTeamCard, document, docEl };
}

function makeLineup(teamNames, keyKo) {
  const key = makeNode('span');
  key.className = 'ei-key';
  key.setAttribute('data-ko', keyKo || '출연');
  key.setAttribute('data-ja', '出演');
  key.textContent = keyKo || '출연';
  const val = makeNode('div');
  val.className = 'ei-val';
  const chips = teamNames.map((n) => {
    const c = makeNode('button');
    c.className = 'act-chip team-link';
    c.setAttribute('data-team', n);
    return c;
  });
  chips.forEach((c) => val.appendChild(c));
  const attrs = {};
  const row = {
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    querySelector(sel) {
      if (sel === '.ei-key') return key;
      if (sel === '.ei-val') return val;
      return null;
    },
    querySelectorAll(sel) {
      if (sel === '.act-chip.team-link[data-team]') return chips;
      return [];
    }
  };
  const card = {
    classList: { contains(c) { return c === 'open'; }, add() {}, remove() {} },
    querySelectorAll(sel) { return sel === '.event-info .ei-row' ? [row] : []; }
  };
  return { card, row, val, chips, key };
}

test('단독 판정: 출연 team-link 가 정확히 1개일 때만 팀명을 돌려준다(2팀 이상은 "")', () => {
  const { api } = loadApi('ko');
  const solo = makeLineup(['SPRISE']);
  assert.equal(api._solo.teamName(solo.row), 'SPRISE');
  const joint = makeLineup(['SPRISE', 'GRINOAH']);
  assert.equal(api._solo.teamName(joint.row), '');
  const none = makeLineup([]);
  assert.equal(api._solo.teamName(none.row), '');
});

test('단독 1팀 + memberProfiles 있음 → 출연 칩 바로 아래 멤버 사진·이름·개인 𝕏 블록을 바로 붙인다(KO)', () => {
  const { api } = loadApi('ko');
  const team = lookup('SPRISE');
  assert.ok(team && team.memberProfiles.length >= 3, 'SPRISE memberProfiles');
  const { card, row, val } = makeLineup(['SPRISE']);
  const ok = api._solo.apply(card, lookup);
  assert.equal(ok, true);
  // 그룹명 칩(1개) 뒤에 멤버 블록(1개)이 붙는다
  assert.equal(val.children.length, 2);
  const block = val.children[1];
  assert.equal(block.className, 'solo-members');
  assert.equal(block.getAttribute('role'), 'list');
  const items = byClass(block, 'solo-member');
  assert.equal(items.length, team.memberProfiles.length);
  // 첫 멤버: 원형 사진 · KO 이름(data-ko/data-ja) · 개인 X 버튼(새 탭)
  const first = team.memberProfiles[0];
  const firstItem = items[0];
  const img = walk(firstItem).find((n) => n.tagName === 'IMG');
  assert.ok(img, 'member photo img');
  assert.equal(img.src, first.photo);
  assert.equal(img.loading, 'lazy');
  const nameEl = byClass(firstItem, 'solo-member-name')[0];
  assert.ok(nameEl, 'member name');
  assert.equal(nameEl.textContent, first.nameKo);
  assert.equal(nameEl.getAttribute('data-ko'), first.nameKo);
  assert.equal(nameEl.getAttribute('data-ja'), first.name);
  const x = byClass(firstItem, 'solo-member-x')[0];
  assert.ok(x, 'member X link');
  assert.equal(x.href, first.xUrl);
  assert.equal(x.target, '_blank');
  assert.ok(String(x.rel).includes('noopener'));
  assert.ok(walk(x).some((n) => String(n.textContent).includes('𝕏')), '𝕏 glyph');
  // 처리 표시 — 두 번 붙지 않는다
  assert.equal(row.getAttribute('data-solo-members'), '1');
  assert.equal(api._solo.apply(card, lookup), false);
  assert.equal(val.children.length, 2);
});

test('JA 모드에서는 멤버 이름이 원문(name)으로, data-ko/data-ja 는 그대로다', () => {
  const { api } = loadApi('ja');
  const team = lookup('キラピュアップ');
  assert.equal(team.memberProfiles.length, 7);
  const { card, val } = makeLineup(['キラピュアップ']);
  assert.equal(api._solo.apply(card, lookup), true);
  const block = val.children[1];
  const items = byClass(block, 'solo-member');
  assert.equal(items.length, 7);
  const nameEl = byClass(items[0], 'solo-member-name')[0];
  assert.equal(nameEl.textContent, team.memberProfiles[0].name);
  assert.equal(nameEl.getAttribute('data-ko'), team.memberProfiles[0].nameKo);
  assert.equal(nameEl.getAttribute('data-ja'), team.memberProfiles[0].name);
  const x = byClass(items[0], 'solo-member-x')[0];
  assert.ok(String(x.getAttribute('aria-label')).includes('X プロフィール'));
});

test('합동 2팀 이상은 멤버 블록을 만들지 않는다(기존 그룹명 칩만)', () => {
  const { api } = loadApi('ko');
  const { card, val } = makeLineup(['SPRISE', 'GRINOAH']);
  assert.equal(api._solo.apply(card, lookup), false);
  assert.equal(val.children.length, 2);   // 칩 2개뿐 — 멤버 블록 없음
  assert.equal(byClass(val, 'solo-members').length, 0);
});

test('1팀이지만 memberProfiles 가 없는 팀은 빈 영역 없이 그룹명 칩만 유지한다', () => {
  const { api } = loadApi('ko');
  const team = lookup('ELVA');
  assert.ok(team && !(team.memberProfiles || []).length, 'ELVA has no memberProfiles');
  const { card, val } = makeLineup(['ELVA']);
  assert.equal(api._solo.apply(card, lookup), false);
  assert.equal(val.children.length, 1);
  assert.equal(byClass(val, 'solo-members').length, 0);
});

test('정적 확인: CSS·캐시 버스터·생성 페이지 단독 공연 카드', () => {
  for (const cls of ['.solo-members', '.solo-members-grid', '.solo-member', '.solo-member-ava',
    '.solo-member-name', '.solo-member-x', '.solo-fallback', '.solo-member-initials']) {
    assert.ok(CSS.includes(cls), 'team-card.css :: ' + cls);
  }
  for (const needle of ['buildSoloMemberBlock', 'applySoloMemberBlock', 'renderSoloForOpenCard',
    'data-solo-members', 'solo-members', 'solo-member-x', 'solo-member-name',
    'data-x-ko', 'data-x-ja']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  const jsTpl = (TPL.match(/assets\/team-card\.js\?v=([\w-]+)/) || [])[1];
  const jsPage = (PAGE.match(/assets\/team-card\.js\?v=([\w-]+)/) || [])[1];
  const cssTpl = (TPL.match(/assets\/team-card\.css\?v=([\w-]+)/) || [])[1];
  const cssPage = (PAGE.match(/assets\/team-card\.css\?v=([\w-]+)/) || [])[1];
  assert.ok(jsTpl && jsTpl === jsPage && jsTpl >= '20261227c', `js ${jsTpl} / ${jsPage}`);
  assert.ok(cssTpl && cssTpl === cssPage && cssTpl >= '20261227c', `css ${cssTpl} / ${cssPage}`);
  // 템플릿은 멤버 이름을 data-ko/data-ja 로 바꾼다(언어 전환 연동)
  assert.ok(TPL.includes('document.querySelectorAll("[data-ko][data-ja]")'));
  // 생성 페이지: 단독(출연 1팀) + memberProfiles 보유 카드가 존재
  const arts = PAGE_ALL.match(/<article class="ticket[^"]*"[\s\S]*?<\/article>/g) || [];
  let soloWithProfiles = 0;
  for (const block of arts) {
    const m = block.match(/<span class="ei-key"[^>]*>출연<\/span><div class="ei-val">([\s\S]*?)<\/div><\/div>/);
    if (!m) continue;
    const chips = m[1].match(/class="act-chip team-link"[^>]*data-team="([^"]*)"/g) || [];
    if (chips.length !== 1) continue;
    const name = (chips[0].match(/data-team="([^"]*)"/) || [])[1];
    const team = lookup(name.replace(/&#x27;/g, "'").replace(/&amp;/g, '&'));
    if (team && (team.memberProfiles || []).length) soloWithProfiles += 1;
  }
  assert.ok(soloWithProfiles >= 100, 'soloWithProfiles=' + soloWithProfiles);
});
