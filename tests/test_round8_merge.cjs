const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const PROFILES = JSON.parse(read('data/idol_team_profiles.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));

/*
 * 오시스테 라운드8 병합(2026-12-29) Node 회귀 테스트.
 *  - 랭킹에만 있고 idol_teams.json 행이 없어 모달이 비어 보이던 64팀 → PROFILE_ONLY_TEAM_KEYS 로 팀 행 생성.
 *    랭킹에서 팀 카드를 누르면 이름·사진·멤버·팔로워(랭킹 배지)가 보여야 한다.
 *  - =LOVE 표시명 정리(LO×VE → =LOVE) — 기존 매칭(normName 'love' · 랭킹 1위)이 그대로 동작한다.
 */

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}
const teamByNorm = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));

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
    'data/team_social.json': JSON.parse(read('data/team_social.json')),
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
    addEventListener() {}, removeEventListener() {}, contains() { return false; }, dispatchEvent() {}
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
  return { api: ctx.window.OshisteTeamCard, document };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 12; i++) await flush(); }

/* ---------- 랭킹 64팀 모달 폴백 ---------- */

test('랭킹 64팀: idol_teams.json 에 팀 행이 있고 랭킹 팀 전원이 팀 DB 와 매칭된다', () => {
  const byNorm = new Set(TEAMS.teams.map((t) => normName(t.name)));
  for (const t of FOLLOWERS.teams) {
    assert.ok(byNorm.has(normName(t.name)), 'missing team row for ranking team: ' + t.name);
  }
  // 2027-01-03 P2: サークルライチ塾生 은 サークルライチ塾生三期 로 병합(aliasOf 행) — 정본 행 검사에서 제외
  for (const n of ['サークルライチ塾生三期', 'More Sisters', 'ふぇありーているず！']) {
    const team = teamByNorm.get(normName(n));
    assert.ok(team, n);
    // 2026-12-29 라운드10: 604adc0 라인업 절단 확장으로 More Sisters 가 포털 이벤트 라인업에 들어와 eventCount 1.
    //   프로필 전용(0) 또는 실제 이벤트(≥1) 모두 허용 — 팀 행·사진·멤버가 있는지만 확인한다.
    assert.ok(Number(team.eventCount) >= 0, n);
    assert.ok(String(team.photo || '').startsWith('assets/teams/'), n);
    assert.ok((team.members || []).length > 0, n);
  }
});

test('모달(KO): ふぇありーているず！ — 이름·사진·멤버·팔로워 랭킹이 보인다', async () => {
  const name = 'ふぇありーているず！';
  const team = teamByNorm.get(normName(name));
  const rank = FOLLOWERS.teams.find((t) => normName(t.name) === normName(name));
  assert.ok(team && rank);
  // 2026-12-30 유키 #114119 랭킹 갱신: 245위 → 259위
  //  → 2026-12-30 #114357 二宮和也(artist·랭킹 제외) 제거로 258위
  assert.equal(rank.rank, 273);  // 2027-01-03 숨은 대어 배치 19명 편입 265→274 → P2 −1

  const { api, document } = loadTeamCard('ko');
  api.open(name, null, {});
  await settle();

  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay');
  const title = byClass(overlay, 'tc-name');
  assert.equal(title.length, 1, 'team name rendered');
  assert.equal(title[0].textContent, team.nameKo || name);
  const img = walk(overlay).find((n) => n.tagName === 'IMG');
  assert.ok(img, 'team photo img');
  assert.equal(img.src, team.photo);
  const cells = byClass(overlay, 'tc-mp-item');
  assert.equal(cells.length, team.memberProfiles.length, 'member cells');
  assert.equal(cells.length, 7);
  const rankBadge = byClass(overlay, 'tc-badge--rank');
  assert.equal(rankBadge.length, 1, 'group rank badge');
  assert.ok(rankBadge[0].textContent.includes('#273'), rankBadge[0].textContent);
  assert.equal(rankBadge[0].href, 'ranking.html?team=' + encodeURIComponent(rank.teamKey));
  assert.ok(byClass(overlay, 'tc-mp-followers').length > 0, 'member follower badges');
});

test('모달(JA): More Sisters — 랭킹 2인 팀도 빈 모달이 아니다', async () => {
  const name = 'More Sisters';
  const team = teamByNorm.get(normName(name));
  const rank = FOLLOWERS.teams.find((t) => normName(t.name) === normName(name));
  assert.ok(team && rank);
  // 2026-12-30 유키 #114119 랭킹 갱신: 228위 → 241위
  //  → 2026-12-30 #114357 二宮和也(artist·랭킹 제외) 제거로 240위
  assert.equal(rank.rank, 256);  // 2027-01-03 숨은 대어 배치 19명 편입 249→257 → P2 −1

  const { api, document } = loadTeamCard('ja');
  api.open(name, null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const title = byClass(overlay, 'tc-name');
  assert.equal(title[0].textContent, 'More Sisters');
  assert.equal(byClass(overlay, 'tc-mp-item').length, 2);
  const rankBadge = byClass(overlay, 'tc-badge--rank');
  assert.ok(rankBadge[0].textContent.includes('#256'), rankBadge[0].textContent);
});

/* ---------- =LOVE 표시명 · 매칭 회귀 ---------- */

test('=LOVE: 팀 행 이름이 =LOVE — 랭킹 1위·사진·멤버 10명 모달이 그대로 열린다', async () => {
  const row = TEAMS.teams.find((t) => t.name === '=LOVE');
  assert.ok(row, 'team row =LOVE');
  assert.ok(!row.aliasOf, 'canonical row');
  assert.equal(row.category, 'major');
  assert.equal(row.target_type, 'idol');
  assert.ok(row.eventCount >= 1, 'eventCount ' + row.eventCount);
  assert.ok(!TEAMS.teams.some((t) => t.name === 'LO×VE'), 'no LO×VE display row');
  const prof = PROFILES.teams.find((p) => normName(p.name) === normName('=LOVE'));
  assert.ok(prof && prof.photo);
  assert.equal(row.photo, prof.photo);

  const rank = FOLLOWERS.teams.find((t) => t.rank === 1);
  assert.equal(rank.name, '=LOVE');
  assert.equal(rank.teamKey, 'love');
  assert.equal(rank.followersSum, 4178328);  // 2026-12-30 유키 #114119 랭킹 갱신: 4,176,275 → 4,178,328

  const { api, document } = loadTeamCard('ja');
  api.open('=LOVE', null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const title = byClass(overlay, 'tc-name');
  assert.equal(title[0].textContent, '=LOVE');
  const img = walk(overlay).find((n) => n.tagName === 'IMG');
  assert.equal(img.src, prof.photo);
  assert.equal(byClass(overlay, 'tc-mp-item').length, 10);
  const rankBadge = byClass(overlay, 'tc-badge--rank');
  assert.equal(rankBadge.length, 1);
  assert.ok(rankBadge[0].textContent.includes('#1'), rankBadge[0].textContent);
});

test('=LOVE: 이벤트 라인업의 옛 표기 LO×VE 로 열어도 같은 카드(=LOVE)로 매칭된다', async () => {
  assert.equal(normName('LO×VE'), normName('=LOVE'));
  assert.equal(teamByNorm.get(normName('LO×VE')).name, '=LOVE');
  const { api, document } = loadTeamCard('ko');
  api.open('LO×VE', null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const title = byClass(overlay, 'tc-name');
  assert.equal(title[0].textContent, '=LOVE');
  assert.equal(byClass(overlay, 'tc-mp-item').length, 10);
});
