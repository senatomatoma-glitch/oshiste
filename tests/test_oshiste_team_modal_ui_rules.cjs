const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const CSS = read('assets/team-card.css');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));
const DOC = read('docs/team-modal-ui-rules.md');

/*
 * ✨ 팀 모달 UI 공통 규칙 (2026-12-31 세나님 #118216 IMG_5564 · #118239 IMG_5566)
 *  1. 소개글 줄바꿈: .tc-bio = keep-all(한국어 어절)·break-word·line-break strict / JA = word-break: auto-phrase (グルー/プ 방지)
 *  2. 1인 팀 소개 정규화: memberCount === 1 인데 「アイドルグループ。現在1人で活動中。」 → 「ソロアイドル」 (KO 「1인 솔로 아이돌」)
 *  3. 멤버 그리드: 1~2명(data-count 1/2) 가운데 정렬 · 3명 이상은 기존 3열 그리드 그대로
 *  4. 메타 행: 活動拠点 ↔ 東京 사이 gap 10px (dd 기본 margin-inline-start 40px 제거 · 과다 min-width 제거)
 */

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}
const teamByNorm = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));
const teamOf = (name) => {
  const t = teamByNorm.get(normName(name));
  assert.ok(t, name + ' in idol_teams.json');
  return t;
};

function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1,
    tagName: String(tag || 'div').toUpperCase(),
    id: '',
    hidden: false,
    attrs: {},
    dataset: {},
    style: {},
    href: '',
    childNodes: [],
    parentNode: null,
    _text: text == null ? '' : String(text),
    _inner: null,
    offsetWidth: 0,
    classList: {
      add(c) { classes.add(c); },
      remove(c) { classes.delete(c); },
      contains(c) { return classes.has(c); },
      toggle(c, on) { const w = on === undefined ? !classes.has(c) : !!on; if (w) classes.add(c); else classes.delete(c); return w; }
    },
    get className() { return Array.from(classes).join(' '); },
    set className(v) { classes.clear(); String(v || '').split(/\s+/).filter(Boolean).forEach((c) => classes.add(c)); },
    get children() { return this.childNodes; },
    get textContent() { if (this.childNodes.length) return this.childNodes.map((c) => c.textContent).join(''); return this._text; },
    set textContent(v) { this._text = String(v == null ? '' : v); this.childNodes.length = 0; },
    get innerHTML() { return this._inner || ''; },
    set innerHTML(v) { this._inner = String(v == null ? '' : v); this.childNodes.length = 0; this._text = ''; },
    appendChild(child) { child.parentNode = this; this.childNodes.push(child); return child; },
    insertBefore(child, ref) {
      child.parentNode = this;
      const i = this.childNodes.indexOf(ref);
      if (i < 0) this.childNodes.push(child); else this.childNodes.splice(i, 0, child);
      return child;
    },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); if (k === 'class') this.className = v; },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    addEventListener() {}, removeEventListener() {},
    querySelectorAll() { return []; }, querySelector() { return null; },
    contains() { return false; }, focus() {}, closest() { return null; }, remove() {}
  };
  return node;
}
function walk(node, out) { (out = out || []).push(node); (node.childNodes || []).forEach((c) => walk(c, out)); return out; }
function byClass(root, cls) {
  return walk(root).filter((n) => n.nodeType === 1 && String(n.className || '').split(/\s+/).includes(cls));
}

function loadTeamCard(lang) {
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL,
    'data/idol_member_followers_web.json': FOLLOWERS
  };
  const fetchFake = (url) => {
    const base = String(url).split('?')[0];
    if (!Object.prototype.hasOwnProperty.call(docs, base)) {
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) });
    }
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(docs[base]) });
  };
  const body = makeNode('body');
  const docEl = makeNode('html');
  docEl.attrs['data-lang'] = lang;
  const document = {
    body, readyState: 'complete', documentElement: docEl,
    getElementById() { return null; }, querySelector() { return null; }, querySelectorAll() { return []; },
    createElement(tag) { return makeNode(tag); },
    addEventListener() {}, removeEventListener() {}, contains() { return false; }
  };
  const store = {};
  const ctx = {
    console, document,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); }, removeItem(k) { delete store[k]; }
    },
    fetch: fetchFake,
    setTimeout() { return 1; }, clearTimeout() {},
    MutationObserver: function () { this.observe = () => {}; },
    CustomEvent: function (type, opts) { this.type = type; this.detail = opts && opts.detail; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  return { api: ctx.window.OshisteTeamCard, document, docEl };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 10; i++) await flush(); }

async function openModal(lang, name) {
  const { api, document } = loadTeamCard(lang);
  api.open(name, null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay for ' + name);
  return { api, overlay };
}

/* ---------- 정적 CSS 규칙 ---------- */

function ruleBody(selector) {
  const idx = CSS.indexOf(selector);
  assert.notEqual(idx, -1, 'team-card.css :: ' + selector);
  const open = CSS.indexOf('{', idx);
  const close = CSS.indexOf('}', open);
  return CSS.slice(open + 1, close);
}

test('CSS ① 소개글 줄바꿈: KO 어절(keep-all) · JA 文節(auto-phrase) · overflow-wrap/line-break', () => {
  const bio = ruleBody('.tc-bio {');
  assert.match(bio, /word-break:\s*keep-all\s*;/, '.tc-bio keep-all');
  assert.match(bio, /overflow-wrap:\s*break-word\s*;/, '.tc-bio break-word');
  assert.match(bio, /line-break:\s*strict\s*;/, '.tc-bio line-break strict');
  assert.equal(/overflow-wrap:\s*anywhere/.test(bio), false, '.tc-bio 과거 anywhere 제거');
  const ja = ruleBody('html[data-lang="ja"] .tc-bio');
  assert.match(ja, /word-break:\s*auto-phrase\s*;/, 'JA auto-phrase');
});

test('CSS ② 메타 행: justify-content flex-start · gap 10~12px · dd 기본 margin 제거 · 과다 min-width 제거', () => {
  const row = ruleBody('.tc-meta-row {');
  assert.match(row, /justify-content:\s*flex-start\s*;/, '.tc-meta-row justify-content');
  const gap = Number((row.match(/gap:\s*(\d+)px/) || [])[1]);
  assert.ok(gap >= 10 && gap <= 12, 'gap ' + gap + 'px (10~12)');
  const val = ruleBody('.tc-meta-val {');
  assert.match(val, /margin:\s*0\s*;/, '.tc-meta-val margin 0 (dd 기본 40px 제거)');
  assert.equal(/\bmargin(-left|-inline-start)?:\s*[1-9]/.test(val), false, 'no positive margin on meta val');
  const key = ruleBody('.tc-meta-key {');
  assert.equal(/\bmin-width\s*:/.test(key), false, '.tc-meta-key 과다 min-width 제거');
  assert.equal(CSS.includes('min-width: 4.9em'), false, '4.9em min-width gone');
});

test('CSS ③ 멤버 그리드: 1~2명 data-count 가운데 정렬 · 3명 이상은 기존 3열(auto-fill) 유지', () => {
  const grid = ruleBody('.tc-mp-grid {');
  assert.match(grid, /display:\s*grid\s*;/, '.tc-mp-grid stays grid');
  assert.match(grid, /grid-template-columns:\s*repeat\(auto-fill,\s*minmax\(94px,\s*1fr\)\)\s*;/, '3열 auto-fill 유지');
  // 1~2명: flex 가운데 정렬
  const fewIdx = CSS.indexOf('.tc-mp-grid[data-count="1"],');
  assert.notEqual(fewIdx, -1, 'data-count="1" selector');
  assert.ok(CSS.indexOf('.tc-mp-grid[data-count="2"]', fewIdx) !== -1, 'data-count="2" selector');
  const fewBlock = CSS.slice(CSS.indexOf('{', fewIdx), CSS.indexOf('}', fewIdx));
  assert.match(fewBlock, /display:\s*flex\s*;/, 'few: flex');
  assert.match(fewBlock, /flex-wrap:\s*wrap\s*;/, 'few: flex-wrap');
  assert.match(fewBlock, /justify-content:\s*center\s*;/, 'few: center');
  // 칸 너비는 3열과 동일
  const itemIdx = CSS.indexOf('.tc-mp-grid[data-count="1"] .tc-mp-item,');
  assert.notEqual(itemIdx, -1, 'data-count item selector');
  const itemBlock = CSS.slice(CSS.indexOf('{', itemIdx), CSS.indexOf('}', itemIdx));
  assert.match(itemBlock, /flex:\s*0 0 calc\(\(100% - 16px\) \/ 3\)\s*;/, 'item width = 3열 칸 너비');
  // JS 가 인원 수를 data-count 로 넘긴다
  assert.ok(TEAM_CARD.includes('grid.setAttribute("data-count", String(list.length))'), 'data-count in team-card.js');
});

/* ---------- 정적: 버전 bump · 문서 ---------- */

test('team-card.css / js 참조 버전이 idol-stay.html · 템플릿 · ranking.html 에서 모두 20261231d 로 같다', () => {
  const files = {
    'idol-stay.html': read('idol-stay.html'),
    'config/idol_stay_template.html': read('config/idol_stay_template.html'),
    'ranking.html': read('ranking.html')
  };
  for (const [name, text] of Object.entries(files)) {
    assert.ok(text.includes('assets/team-card.css?v=20270101b'), name + ' :: team-card.css?v=20270101b');
    assert.ok(text.includes('assets/team-card.js?v=20270102e'), name + ' :: team-card.js?v=20270102e');
    assert.equal(text.includes('team-card.css?v=20261231a'), false, name + ' :: old css version 20261231a gone');
    assert.equal(text.includes('team-card.js?v=20261231a'), false, name + ' :: old js version 20261231a gone');
    assert.equal(text.includes('team-card.css?v=20261230c'), false, name + ' :: old css version gone');
    assert.equal(text.includes('team-card.js?v=20261230c'), false, name + ' :: old js version gone');
  }
});

test('docs/team-modal-ui-rules.md: 공통 UI 규칙 3줄(줄바꿈 · 1인 소개 · 가운데 정렬 · 메타 간격)가 기록돼 있다', () => {
  for (const needle of ['word-break: auto-phrase', 'word-break: keep-all', 'ソロアイドル', '1인 솔로 아이돌',
    'data-count', 'justify-content: center', 'margin: 0', 'gap: 10px', 'ARIStoCRAT', 'ちっぽけほのか']) {
    assert.ok(DOC.includes(needle), 'docs/team-modal-ui-rules.md :: ' + needle);
  }
});

/* ---------- 렌더: ARIStoCRAT(2인) · ちっぽけほのか(1인) · 다인원(3열) ---------- */

test('모달(JA) ARIStoCRAT(2인): data-count=2 가운데 정렬 · 活動拠点 ↔ 東京 각각 렌더 · 소개는 2인이라 그대로', async () => {
  const { overlay } = await openModal('ja', 'ARIStoCRAT');
  const grid = byClass(overlay, 'tc-mp-grid')[0];
  assert.ok(grid, 'tc-mp-grid');
  assert.equal(grid.getAttribute('data-count'), '2', 'data-count 2');
  assert.equal(byClass(grid, 'tc-mp-item').length, 2, '2 member items');
  const keys = byClass(overlay, 'tc-meta-key');
  const vals = byClass(overlay, 'tc-meta-val');
  assert.equal(keys.length, 1, 'one meta row (活動拠点)');
  assert.equal(keys[0].textContent, '活動拠点');
  assert.equal(vals[0].textContent, '東京');
  const bio = byClass(overlay, 'tc-bio')[0];
  assert.ok(bio, 'bio');
  assert.equal(bio.textContent, 'ARIStoCRATは東京都を拠点に活動するアイドルグループ。現在2人で活動中。', '2인 팀은 문구 유지');
});

test('모달(JA) ちっぽけほのか(1인 · 멤버명 == 팀명): ソロアイドル 정규화 · 1人+グループ 모순 0 · 活動拠点 大阪 · 중복 「メンバー 1人」 박스 없음', async () => {
  const team = teamOf('ちっぽけほのか');
  assert.equal(team.memberProfiles.length, 1, 'fixture 1 member');
  const { overlay } = await openModal('ja', 'ちっぽけほのか');
  // 🧍 1인 · 멤버명 == 팀명(솔로 본인 팀) — 헤더(프사·이름)와 같은 「👥 メンバー 1人」 박스를 반복하지 않는다(IMG_5640).
  assert.equal(byClass(overlay, 'tc-member-profiles').length, 0, 'no duplicate member box');
  assert.equal(byClass(overlay, 'tc-mp-grid').length, 0, 'no duplicate member grid');
  const bio = byClass(overlay, 'tc-bio')[0];
  assert.equal(bio.textContent, 'ちっぽけほのかは大阪府を拠点に活動するソロアイドル。');
  assert.equal(bio.textContent.includes('1人'), false, 'no 1人');
  assert.equal(bio.textContent.includes('グループ'), false, 'no グループ');
  assert.equal(byClass(overlay, 'tc-meta-key')[0].textContent, '活動拠点');
  assert.equal(byClass(overlay, 'tc-meta-val')[0].textContent, '大阪');
});

test('모달(JA) 1인 팀 멤버명 != 팀명(ミライスカート*): 멤버 박스 유지 · data-count=1 가운데 정렬 · ソロアイドル', async () => {
  const team = teamOf('ミライスカート*');
  assert.equal(team.memberProfiles.length, 1, 'fixture 1 member');
  assert.notEqual(team.memberProfiles[0].name, team.name, '멤버명 != 팀명');
  const { overlay } = await openModal('ja', 'ミライスカート*');
  const grid = byClass(overlay, 'tc-mp-grid')[0];
  assert.ok(grid, 'tc-mp-grid 유지');
  assert.equal(grid.getAttribute('data-count'), '1', 'data-count 1');
  assert.equal(byClass(grid, 'tc-mp-item').length, 1, '1 member item');
  const bio = byClass(overlay, 'tc-bio')[0];
  assert.ok(bio.textContent.includes('ソロアイドル'), bio.textContent);
});

test('모달(JA) 絶対少女(9인): data-count=9 · 3열 그리드 유지 · 소개 정규화 없음', async () => {
  const team = teamOf('絶対少女');
  const n = team.memberProfiles.length;
  assert.ok(n >= 3, 'fixture 3+ members (' + n + ')');
  const { overlay } = await openModal('ja', '絶対少女');
  const grid = byClass(overlay, 'tc-mp-grid')[0];
  assert.equal(grid.getAttribute('data-count'), String(n), 'data-count ' + n);
  assert.equal(byClass(grid, 'tc-mp-item').length, n, n + ' items');
  assert.ok(!['1', '2'].includes(grid.getAttribute('data-count')), '3+ not centered');
  assert.equal(TEAM_CARD.includes('data-count="3"'), false, '3인 이상에 별도 정렬 규칙 없음');
});

test('모달(KO) 1인 팀 소개: 「1인 아이돌 그룹」 → 「1인 솔로 아이돌」 (AMLS) · 프로필 1인 팀 data-count=1', async () => {
  const team = teamOf('AMLS');
  assert.ok(countOf(team) === 1, 'AMLS fixture 1 member');
  const { overlay } = await openModal('ko', 'AMLS');
  const bio = byClass(overlay, 'tc-bio')[0];
  assert.ok(bio, 'bio');
  assert.ok(bio.textContent.includes('1인 솔로 아이돌'), bio.textContent);
  assert.equal(bio.textContent.includes('1인 아이돌 그룹'), false);
  // 프로필 사진 그리드가 있는 1인 팀(KO 모달)도 data-count=1 로 가운데 정렬 대상이다 — 멤버명이 팀명과 다른 1인 팀
  const ko = await openModal('ko', 'ミライスカート*');
  const grid = byClass(ko.overlay, 'tc-mp-grid')[0];
  assert.ok(grid, 'tc-mp-grid');
  assert.equal(grid.getAttribute('data-count'), '1');
  assert.equal(byClass(grid, 'tc-mp-item').length, 1);
});

/* ---------- 전 팀 스윕: 1인 팀 소개에 「1人」+「グループ」 모순 0 ---------- */

function countOf(team) {
  if (Array.isArray(team.memberProfiles) && team.memberProfiles.length) return team.memberProfiles.length;
  if (Array.isArray(team.members) && team.members.length) return team.members.length;
  if (Array.isArray(team.membersKo) && team.membersKo.length) return team.membersKo.length;
  if (typeof team.members === 'number' && team.members > 0) return team.members;
  return null;
}

test('전 1인 팀: 표시 소개(JA/KO)에 「アイドルグループ。現在1人で活動中。」 모순이 0건이다', async () => {
  const { api } = await openModal('ja', 'ARIStoCRAT');
  const soloBio = api._ui.soloBio;
  assert.equal(typeof soloBio, 'function', '_ui.soloBio');
  const solo = TEAMS.teams.filter((t) => countOf(t) === 1);
  assert.ok(solo.length >= 100, 'solo teams in data: ' + solo.length);
  const badJa = [];
  const badKo = [];
  for (const t of solo) {
    const ja = t.bioJa ? soloBio(t.bioJa, 'ja', t) : '';
    if (/1人/.test(ja) && /グループ/.test(ja)) badJa.push(t.name + ' :: ' + ja);
    assert.equal(/アイドルグループ。?現在1人で活動中/.test(ja), false, t.name + ' :: 現在1人で活動中 + アイドルグループ');
    const ko = t.bio ? soloBio(t.bio, 'ko', t) : '';
    if (/그룹/.test(ko) && /(1인|1명)/.test(ko)) badKo.push(t.name + ' :: ' + ko);
  }
  assert.deepEqual(badJa, [], '1인 팀 JA 모순');
  assert.deepEqual(badKo, [], '1인 팀 KO 모순');
  // 다인원 팀 소개는 건드리지 않는다
  const multi = TEAMS.teams.filter((t) => (countOf(t) || 0) >= 2 && t.bioJa);
  for (const t of multi.slice(0, 300)) {
    assert.equal(soloBio(t.bioJa, 'ja', t), t.bioJa, 'multi ' + t.name + ' unchanged');
  }
});

test('_ui.soloBio 직접 단언: 生成文 · メンバー1人 · ひとこと付き · KO 문장', async () => {
  const { api } = await openModal('ja', 'ARIStoCRAT');
  const f = api._ui.soloBio;
  const one = { memberProfiles: [{ name: 'x' }] };
  assert.equal(
    f('〇〇は東京都を拠点に活動するアイドルグループ。現在1人で活動中。', 'ja', one),
    '〇〇は東京都を拠点に活動するソロアイドル。'
  );
  assert.equal(
    f('〇〇は2026年結成、東京都を拠点に活動するアイドルグループ。現在1人で活動中。', 'ja', one),
    '〇〇は2026年結成、東京都を拠点に活動するソロアイドル。'
  );
  assert.equal(
    f('〇〇は東京都を拠点に活動するアイドルグループ。ひとことで言うと「世界旅行」。現在1人で活動中。', 'ja', one),
    '〇〇は東京都を拠点に活動するソロアイドル。ひとことで言うと「世界旅行」。'
  );
  assert.equal(
    f('〇〇は東京都を中心に活動するかわいい・王道系のアイドルグループ。メンバー1人。', 'ja', one),
    '〇〇は東京都を中心に活動するかわいい・王道系のソロアイドル。'
  );
  assert.equal(
    f('東京都を拠点に活動する1人組アイドルグループAMLS。メンバーは水緒みみ。', 'ja', one),
    '東京都を拠点に活動するソロアイドルAMLS。メンバーは水緒みみ。'
  );
  assert.equal(
    f('도쿄를 거점으로 활동하는 아이돌 그룹. 멤버 1명.', 'ko', one),
    '도쿄를 거점으로 활동하는 1인 솔로 아이돌.'
  );
  // 2인 이상은 절대 바꾸지 않는다
  const two = { memberProfiles: [{ name: 'a' }, { name: 'b' }] };
  assert.equal(
    f('〇〇は東京都を拠点に活動するアイドルグループ。現在1人で活動中。', 'ja', two),
    '〇〇は東京都を拠点に活動するアイドルグループ。現在1人で活動中。'
  );
  assert.equal(f('', 'ja', one), '');
});
