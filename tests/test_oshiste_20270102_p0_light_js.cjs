/* 2027-01-02 P0 경량화 — JS 배선·공용 캐시 중복 fetch 0·no-cache(ETag) 회귀.
 *
 *  P0-2  idol_member_followers.json 2회 다운로드 제거 — team-card.js/ranking.js 같은 URL + 공용 캐시
 *  P0-4  ranking.js no-store 3곳 → no-cache(ETag 304 재검증)
 *  P0-1  team-card.js 가 data/idol_teams_web.json 을 읽는다
 *  P0-3  oshi-board.js 가 data/idol_teams_index.json 을 읽는다
 */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const RANKING_JS = read('assets/ranking.js');
const OSHI_BOARD_JS = read('assets/oshi-board.js');
const RANKING_HTML = read('ranking.html');
const OSHI_BOARD_HTML = read('oshi-board.html');
const IDOL_STAY = read('idol-stay.html');
const TEMPLATE = read('config/idol_stay_template.html');

const TEAMS_WEB = JSON.parse(read('data/idol_teams_web.json'));
const TEAMS_INDEX = JSON.parse(read('data/idol_teams_index.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const MEMBER_SNS = JSON.parse(read('data/idol_member_sns_web.json'));
const SNS_NOT_FOUND = JSON.parse(read('data/sns_not_found.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}

/* ---------- 정적 배선 ---------- */

test('P0-2/P0-1: team-card.js — 고정 ?v= 제거 · 웹 사본 · 같은 URL 공용 캐시(sharedJsonDoc) · 전부 no-cache', () => {
  assert.equal(TEAM_CARD.includes('DATA_VER'), false, '고정 DATA_VER 제거');
  assert.equal(TEAM_CARD.includes('dataUrl('), false, 'dataUrl 캐시버스터 제거');
  assert.equal(TEAM_CARD.includes('cache: "no-store"'), false, 'no-store 제거 → no-cache');
  assert.equal((TEAM_CARD.match(/cache: "no-cache"/g) || []).length, 9, '9개 데이터 JSON 모두 no-cache(2027-01-02 team_alias_index 추가)');
  assert.ok(TEAM_CARD.includes('var DATA_URL = "data/idol_teams_web.json";'), 'idol_teams_web.json');
  assert.ok(TEAM_CARD.includes('var FOLLOWERS_URL = "data/idol_member_followers_web.json";'));
  for (const name of ['DATA_URL', 'VIDEOS_URL', 'CHEKI_URL', 'SOCIAL_URL', 'FOLLOWERS_URL', 'ALIAS_URL', 'MEMBER_SNS_URL', 'SNS_NOT_FOUND_URL', 'BOARDS_URL']) {
    assert.ok(TEAM_CARD.includes('sharedJsonDoc(' + name + ', function () {'), name + ' 공용 캐시 경유');
  }
  assert.ok(TEAM_CARD.includes('window.__oshisteJsonCache'), 'ranking.js 와 공유하는 캐시');
});

test('P0-4: ranking.js — no-store 0건 · fetchJsonShared 가 no-cache 로 3개 JSON 을 읽는다', () => {
  assert.equal(RANKING_JS.includes('"no-store"'), false, 'cache:"no-store" 제거');
  assert.equal((RANKING_JS.match(/fetchJsonShared\(/g) || []).length, 4, '정의 1 + 호출 3');
  for (const name of ['MEMBER_SNS_DATA_URL', 'SNS_DATA_URL', 'DATA_URL']) {
    assert.ok(RANKING_JS.includes('fetchJsonShared(' + name + ')'), name + ' 공용 로더');
  }
  assert.ok(RANKING_JS.includes('fetch(url, { cache: "no-cache" })'), 'no-cache ETag 재검증');
  assert.ok(RANKING_JS.includes('window.__oshisteJsonCache'), '공용 캐시에 저장');
  // 기간 스냅샷의 force-cache 는 그대로(정적 스냅샷)
  assert.ok(RANKING_JS.includes('fetch(SNAPSHOTS_BASE + date + ".json", { cache: "force-cache" })'));
  assert.ok(RANKING_JS.includes('var DATA_URL = "data/idol_member_followers_web.json";'));
});

test('P0-3: oshi-board.js — idol_teams_index.json(name·nameKo·photo) 만 읽는다', () => {
  assert.ok(OSHI_BOARD_JS.includes('var TEAMS_URL = "data/idol_teams_index.json";'));
  assert.ok(OSHI_BOARD_JS.includes('fetch(TEAMS_URL, { cache: "no-cache" })'));
  assert.equal(OSHI_BOARD_JS.includes('idol_teams.json'), true, '주석 언급은 남아도 무방');
  assert.equal(/"data\/idol_teams\.json"/.test(OSHI_BOARD_JS), false, '전체 idol_teams.json 요청 없음');
});

test('에셋 버전: team-card.js · ranking.js · oshi-board.js 새 버전을 페이지·템플릿이 함께 쓴다', () => {
  assert.ok(IDOL_STAY.includes('assets/team-card.js?v=20270102e'));
  assert.ok(TEMPLATE.includes('assets/team-card.js?v=20270102e'));
  assert.ok(RANKING_HTML.includes('assets/team-card.js?v=20270102e'));
  assert.ok(RANKING_HTML.includes('assets/ranking.js?v=20270102b'));
  assert.ok(OSHI_BOARD_HTML.includes('assets/oshi-board.js?v=20270102a'));
});

/* ---------- 미니 DOM (team-card.js 모달 1회 열기용) ---------- */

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
    removeChild(child) { const i = this.childNodes.indexOf(child); if (i >= 0) this.childNodes.splice(i, 1); return child; },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); if (k === 'class') this.className = v; },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    addEventListener() {}, removeEventListener() {},
    querySelectorAll() { return []; }, querySelector() { return null; },
    contains() { return false; }, focus() {}, closest() { return null; }, remove() {}
  };
  return node;
}

function walk(node, out) {
  (out = out || []).push(node);
  (node.childNodes || []).forEach((c) => walk(c, out));
  return out;
}
function byClass(root, cls) {
  return walk(root).filter((n) => n.nodeType === 1 && String(n.className || '').split(/\s+/).includes(cls));
}

function loadTeamCard(opts) {
  const o = opts || {};
  const fetchCalls = [];
  const docs = {
    'data/idol_teams_web.json': TEAMS_WEB,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL,
    'data/idol_member_followers_web.json': FOLLOWERS,
    'data/idol_member_sns_web.json': MEMBER_SNS,
    'data/sns_not_found.json': SNS_NOT_FOUND
  };
  const fetchFake = (url, init) => {
    fetchCalls.push({ url: String(url), init: init || {} });
    const base = String(url).split('?')[0];
    if (!Object.prototype.hasOwnProperty.call(docs, base)) {
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) });
    }
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(docs[base]) });
  };
  const body = makeNode('body');
  const docEl = makeNode('html');
  docEl.setAttribute('data-lang', 'ko');
  const document = {
    body, documentElement: docEl, readyState: 'complete',
    getElementById() { return null; }, querySelector() { return null; }, querySelectorAll() { return []; },
    createElement(tag) { return makeNode(tag); }, addEventListener() {}, removeEventListener() {}, contains() { return false; }
  };
  const store = {};
  const ctx = {
    console, document,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); }, removeItem(k) { delete store[k]; }
    },
    fetch: fetchFake, setTimeout() { return 1; }, clearTimeout() {},
    MutationObserver: function () { this.observe = () => {}; },
    CustomEvent: function (type, opts2) { this.type = type; this.detail = opts2 && opts2.detail; }
  };
  ctx.window = ctx;
  if (o.sharedCache) ctx.__oshisteJsonCache = o.sharedCache;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  assert.ok(ctx.window.OshisteTeamCard, 'OshisteTeamCard exposed');
  return { api: ctx.window.OshisteTeamCard, ctx, document, fetchCalls };
}

const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 12; i++) await flush(); }

/* ---------- P0-2: ranking.js 가 받은 doc 을 모달이 재사용 → 중복 fetch 0 ---------- */

test('P0-2: ranking.js 가 이미 받은 idol_member_followers doc 을 모달이 공용 캐시에서 재사용한다(중복 fetch 0)', async () => {
  const teamName = 'びっくえんじぇる';
  const shared = { 'data/idol_member_followers_web.json': Promise.resolve(FOLLOWERS) };   // ranking.js 가 채운 자리
  const { api, ctx, document, fetchCalls } = loadTeamCard({ sharedCache: shared });
  api.open(teamName, null, {});
  await settle();

  const followersCall = fetchCalls.find((c) => c.url.split('?')[0] === 'data/idol_member_followers_web.json');
  assert.equal(followersCall, undefined, 'ranking.js 가 이미 받은 followers JSON 을 다시 fetch 하지 않는다(0건)');
  assert.equal(ctx.__oshisteJsonCache['data/idol_member_followers_web.json'], shared['data/idol_member_followers_web.json'], '같은 캐시 키·같은 Promise');
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay created');
  assert.ok(byClass(overlay, 'tc-badge--rank').length >= 1, '공용 캐시로 받은 랭킹으로 배지가 그대로 그려진다');
  // 웹 사본으로 팀 정보를 읽었다
  const teamCall = fetchCalls.find((c) => c.url.split('?')[0] === 'data/idol_teams_web.json');
  assert.ok(teamCall, 'idol_teams_web.json loaded');
  assert.equal(teamCall.init.cache, 'no-cache');
  assert.equal(fetchCalls.some((c) => c.url.includes('idol_teams.json')), false, '원본 idol_teams.json 요청 없음');
});

test('P0-2: 모달이 먼저 받아도 같은 URL 공용 캐시에 저장되고, 두 번째 소비자는 fetch 0 (ranking.js 쪽 재사용)', async () => {
  const teamName = 'びっくえんじぇる';
  const { api, ctx, fetchCalls } = loadTeamCard();
  api.open(teamName, null, {});
  await settle();
  const calls = fetchCalls.filter((c) => c.url.split('?')[0] === 'data/idol_member_followers_web.json');
  assert.equal(calls.length, 1, '모달 1회 열기 → followers JSON 정확히 1회');
  assert.equal(calls[0].url, 'data/idol_member_followers_web.json', '?v= 없는 URL — ranking.js 와 같은 캐시 키');
  assert.equal(calls[0].init.cache, 'no-cache');
  const cached = ctx.__oshisteJsonCache['data/idol_member_followers_web.json'];
  assert.ok(cached && typeof cached.then === 'function', '공용 캐시에 doc Promise 저장');
  const doc = await cached;
  assert.ok(Array.isArray(doc.members) && Array.isArray(doc.teams), 'ranking.js 가 그대로 읽을 수 있는 doc');
  // 같은 URL 의 member_sns 도 공용 캐시 경유(ranking.js IG/TT 토글과 공유)
  const snsCalls = fetchCalls.filter((c) => c.url.split('?')[0] === 'data/idol_member_sns_web.json');
  assert.equal(snsCalls.length, 1);
  assert.equal(snsCalls[0].url, 'data/idol_member_sns_web.json');
  assert.ok(ctx.__oshisteJsonCache['data/idol_member_sns_web.json'], 'member_sns 공용 캐시 키도 같은 URL');
});

/* ---------- P0-4: ranking.js 런타임 — 초기 로드가 no-cache 로 공용 캐시에 등록 ---------- */

function loadRankingPending() {
  const fetchCalls = [];
  const els = new Map();
  const makeEl = (id) => {
    const el = {
      id, innerHTML: '', textContent: '', hidden: false, value: '', attrs: {}, classSet: new Set(),
      classList: {
        toggle(name, on) { if (on === undefined) { el.classSet.has(name) ? el.classSet.delete(name) : el.classSet.add(name); } else if (on) el.classSet.add(name); else el.classSet.delete(name); },
        add(name) { el.classSet.add(name); }, remove(name) { el.classSet.delete(name); }, contains(name) { return el.classSet.has(name); }
      },
      setAttribute(k, v) { el.attrs[k] = String(v); }, getAttribute(k) { return el.attrs[k] === undefined ? null : el.attrs[k]; },
      addEventListener() {}, querySelector() { return null; }, querySelectorAll() { return []; },
      appendChild(c) { return c; }, parentNode: { querySelector() { return null; } },
      style: {}, dataset: {}
    };
    return el;
  };
  const byId = (id) => { if (!els.has(id)) els.set(id, makeEl(id)); return els.get(id); };
  const doc = {
    readyState: 'complete', title: '',
    documentElement: { getAttribute() { return null; }, setAttribute() {} },
    getElementById: byId, querySelector() { return null; }, querySelectorAll() { return []; }, addEventListener() {}
  };
  const ctx = {
    document: doc,
    fetch: (url, init) => { fetchCalls.push({ url: String(url), init: init || {} }); return new Promise(() => {}); },
    navigator: { language: 'ko' }, location: { search: '', hash: '' }, setTimeout, clearTimeout, console
  };
  ctx.window = ctx;
  ctx.window.OshisteLang = { detect: () => 'ko', save: () => true };
  vm.createContext(ctx);
  vm.runInContext(RANKING_JS, ctx);
  return { ctx, fetchCalls };
}

test('P0-4: ranking.js 초기 로드 fetch 는 no-cache 이고 공용 캐시(window.__oshisteJsonCache)에 Promise 를 남긴다', () => {
  const { ctx, fetchCalls } = loadRankingPending();
  const dataCall = fetchCalls.find((c) => c.url.split('?')[0] === 'data/idol_member_followers_web.json');
  assert.ok(dataCall, '초기 followers JSON 로드');
  assert.equal(dataCall.url, 'data/idol_member_followers_web.json', '?v= 없는 URL');
  assert.equal(dataCall.init.cache, 'no-cache', 'no-store → no-cache (ETag 304 재검증)');
  assert.equal(dataCall.init.cache === 'no-store', false);
  assert.ok(ctx.__oshisteJsonCache, '공용 캐시 초기화');
  assert.ok(ctx.__oshisteJsonCache['data/idol_member_followers_web.json'], 'ranking.js 가 공용 캐시에 등록');
  // SNS 합계 JSON 은 followers 로드가 끝난 뒤 loadSns() 가 같은 fetchJsonShared(no-cache) 로 읽는다(정적 확인)
  assert.ok(RANKING_JS.includes('fetchJsonShared(SNS_DATA_URL)'));
  // 모든 초기 fetch 가 no-store 를 쓰지 않는다
  assert.equal(fetchCalls.some((c) => c.init.cache === 'no-store'), false, 'no-store 요청 0건');
});

test('P0-3: oshi-board.js 팀 인덱스 데이터 모양 — name·nameKo·photo 만 (5,430팀)', () => {
  const teams = TEAMS_INDEX.teams;
  assert.ok(teams.length > 5000);
  assert.equal(teams.length, TEAMS_WEB.teams.length);
  for (const t of teams.slice(0, 50)) {
    for (const k of Object.keys(t)) assert.ok(['name', 'nameKo', 'photo'].includes(k), '허용 밖 ' + k);
  }
});
