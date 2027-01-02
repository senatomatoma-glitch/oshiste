const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const CSS = read('assets/team-card.css');
const RANKING_JS = read('assets/ranking.js');
const RANKING_HTML = read('ranking.html');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));

/*
 * 🏆 팀 카드 팝업에 랭킹·팔로워 배지 (2026-12-28 세나님 IMG_5472 지시)
 *  - 팀 헤더: 🏆 #순위 · 합계 배지(일부 집계면 '일부') → ranking.html?team=<team> (JA 는 &lang=ja)
 *  - 멤버 칸: 팔로워 축약(4.2K · 46만) · #순위 배지 — 데이터 없으면 숨김(0 표시 금지)
 *  - data/idol_member_followers_web.json 은 lazy fetch + 캐시, 실패해도 카드 기본 동작 유지
 *  - ranking.html 행 클릭 → 팀 카드 팝업, 𝕏 @handle 링크는 기존대로 X 로 이동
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

function loadTeamCard(lang, opts) {
  const withFollowers = !(opts && opts.noFollowers);
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL
  };
  if (withFollowers) docs['data/idol_member_followers_web.json'] = (opts && opts.followersOverride) || FOLLOWERS;
  const fetchCalls = [];
  const fetchFake = (url, init) => {
    fetchCalls.push({ url, init: init || {} });
    const base = String(url).split('?')[0];
    if (!Object.prototype.hasOwnProperty.call(docs, base)) {
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) });
    }
    const doc = docs[base];
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(doc) });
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
  return { api: ctx.window.OshisteTeamCard, document, docEl, fetchCalls };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 10; i++) await flush(); }

/* ---------- 정적 확인 ---------- */

test('team-card.js: 랭킹 데이터를 lazy fetch + no-cache 로 캐시한다', () => {
  assert.ok(TEAM_CARD.includes('var FOLLOWERS_URL = "data/idol_member_followers_web.json"'));
  assert.ok(TEAM_CARD.includes('fetch(FOLLOWERS_URL, { cache: "no-cache" })'));
  assert.ok(TEAM_CARD.includes('sharedJsonDoc(FOLLOWERS_URL, function ()'), '같은 URL 은 공용 캐시로 1회만 fetch(ranking.js 와 공유)');
  for (const needle of ['loadFollowers', 'findTeamRank', 'findMemberRank', 'compactFollowers', 'exactFollowers',
    'handleFromXUrl', 'makeTeamRankBadge', 'tc-badge--rank', 'tc-mp-followers', 'tc-rank-partial',
    'ranking.html?team=', '&lang=ja', 'data-rank-team', 'data-rank',
    '🏆', 'rankTeamAria', 'rankMemberAria', 'rankPartial',
    // 📈 전주 대비 등락 — comparedTo 가 있을 때만 ▲3/▼2/—/NEW
    'followerComparedTo', 'teamRankDeltaEl', 'tc-rank-delta', 'rankDeltaUp', 'rankDeltaDown', 'rankDeltaSame', 'rankDeltaNew']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  // I18N: KO 에 일본어 금지 / JA 에 한글 금지
  const koBlock = TEAM_CARD.split('ko: {')[1].split('ja: {')[0];
  const jaBlock = TEAM_CARD.split('ja: {')[1];
  assert.equal(/[\u3040-\u30ff\u4e00-\u9fff]/.test(koBlock), false, 'KO block has JA');
  assert.equal(/[\uac00-\ud7a3]/.test(jaBlock.split('};')[0]), false, 'JA block has HANGUL');
  for (const sel of ['.tc-badge--rank', '.tc-rank-partial', '.tc-mp-followers', '.tc-mp-followers-n', '.tc-mp-followers-r',
    '.tc-rank-delta', '.tc-rank-delta.up', '.tc-rank-delta.down', '.tc-rank-delta.same', '.tc-rank-delta.new']) {
    assert.ok(CSS.includes(sel), 'team-card.css :: ' + sel);
  }
});

test('ranking.html: 팀 카드 자산을 싣고, 랭킹 행을 누르면 팀 카드가 열리게 연결한다', () => {
  assert.ok(/<link rel="stylesheet" href="assets\/team-card\.css\?v=[\w-]+">/.test(RANKING_HTML));
  assert.ok(/<script src="assets\/team-card\.js\?v=[\w-]+" defer><\/script>/.test(RANKING_HTML));
  // data-team-card 속성 + 팀 카드 오픈 호출 + 𝕏 핸들 링크 제외
  for (const needle of ['data-team-card', 'data-team-card="\' + esc(m.team || ""', 'data-team-card="\' + esc(t.name || ""',
    'window.OshisteTeamCard.open(', 'a.rank-handle', 'queryParam("team")', 'resolveTeamKey', 'rank-name-btn']) {
    assert.ok(RANKING_JS.includes(needle), 'ranking.js :: ' + needle);
  }
  assert.ok(RANKING_HTML.includes('assets/ranking.js?v='), 'ranking.js link');
});

/* ---------- 🌏 지역 필터 · ↕ 정렬 ---------- */

function loadRankingCore(search) {
  const doc = {
    readyState: 'complete',
    title: '',
    documentElement: { getAttribute() { return null; }, setAttribute() {} },
    getElementById() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    addEventListener() {}
  };
  const ctx = {
    document: doc,
    fetch: () => Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) }),
    navigator: { language: 'ko' },
    location: { search: search || '' },
    setTimeout, clearTimeout, console
  };
  ctx.window = ctx;
  ctx.window.OshisteLang = { detect: () => 'ko', save: () => true };
  vm.createContext(ctx);
  vm.runInContext(RANKING_JS, ctx);
  assert.ok(ctx.window.RankingCore, 'RankingCore exposed');
  return ctx.window.RankingCore;
}

test('ranking.html: 지역 필터 칩(전체/오사카/도쿄/기타) · 정렬 셀렉트(많은 순/적은 순)가 있다', () => {
  for (const needle of ['data-rk-region="all"', 'data-rk-region="osaka"', 'data-rk-region="tokyo"', 'data-rk-region="other"',
    'data-ko="오사카" data-ja="大阪"', 'data-ko="도쿄" data-ja="東京"', 'data-ko="기타" data-ja="その他"',
    'data-ko="전체" data-ja="すべて"', 'id="rk-sort"', 'value="desc"', 'value="asc"',
    'data-ko="많은 순" data-ja="多い順"', 'data-ko="적은 순" data-ja="少ない順"']) {
    assert.ok(RANKING_HTML.includes(needle), 'ranking.html :: ' + needle);
  }
  // 정렬 옵션은 딱 2개(많은 순 / 적은 순) — 이름순·멤버 많은 순은 넣지 않는다
  const sortBlock = RANKING_HTML.split('id="rk-sort"')[1].split('</select>')[0];
  assert.equal((sortBlock.match(/<option /g) || []).length, 2, 'two sort options');
  assert.equal(RANKING_HTML.includes('이름순'), false);
  assert.equal(RANKING_HTML.includes('멤버 수 많은 순'), false);
  for (const needle of ['regionAllows', 'regionOf', 'ranking_region', 'data-rk-region',
    'rk-sort', 'ranking_sort', 'rankMapByDesc', 'state.sort === "asc"']) {
    assert.ok(RANKING_JS.includes(needle), 'ranking.js :: ' + needle);
  }
  const css = read('assets/ranking.css');
  for (const sel of ['.rk-region-chips', '.rk-region-chip', '.rk-region-chip.active', '.rk-sort-bar', '.rk-sort-select']) {
    assert.ok(css.includes(sel), 'ranking.css :: ' + sel);
  }
  // 지역 칩·정렬 셀렉트 높이 44px 이상
  for (const cls of ['.rk-region-chip', '.rk-select']) {
    const m = css.match(new RegExp('\\' + cls + '\\s*\\{([^}]*)\\}'));
    assert.ok(m, cls + ' rule');
    const heights = [...m[1].matchAll(/(?:min-height|height)\s*:\s*(\d+)px/g)].map((x) => Number(x[1]));
    assert.ok(heights.some((h) => h >= 44), cls + ' >= 44px');
  }
});

test('ranking.js: ?region= 필터가 osaka/tokyo/other(unknown 포함)를 AND 조건으로 거른다', () => {
  const all = loadRankingCore('');
  assert.equal(all.regionOf({ region: 'osaka' }), 'osaka');
  assert.equal(all.regionOf({ region: 'unknown' }), 'unknown');
  assert.equal(all.regionOf({}), 'unknown');
  assert.equal(all.regionAllows({ region: 'tokyo' }), true);

  const osaka = loadRankingCore('?region=osaka');
  assert.equal(osaka.regionAllows({ region: 'osaka' }), true);
  assert.equal(osaka.regionAllows({ region: 'tokyo' }), false);
  assert.equal(osaka.regionAllows({ region: 'unknown' }), false);

  const other = loadRankingCore('?region=other');
  assert.equal(other.regionAllows({ region: 'other' }), true);
  assert.equal(other.regionAllows({ region: 'unknown' }), true);
  assert.equal(other.regionAllows({ region: 'osaka' }), false);

  // 필터 + 정렬: 순위 배지는 값 내림차순 등수를 유지한다
  const list = [{ followers: 10, rank: 9 }, { followers: 30, rank: 2 }, { followers: 20, rank: 5 }];
  const map = all.rankMapByDesc(list, (m) => m.followers);
  assert.equal(map.get(list[1]), 1);
  assert.equal(map.get(list[2]), 2);
  assert.equal(map.get(list[0]), 3);
});

/* ---------- 모달: 그룹 배지 · 멤버 배지 ---------- */

test('모달(KO): まいどあり！ 그룹 헤더에 🏆 #순위 · 합계 배지 + 멤버별 팔로워 · #순위 배지', async () => {
  const team = teamByNorm.get(normName('まいどあり！'));
  assert.ok(team, 'まいどあり！ team in idol_teams.json');
  const rank = FOLLOWERS.teams.find((t) => normName(t.name) === normName('まいどあり！'));
  assert.ok(rank, 'まいどあり！ in ranking');
  const members = FOLLOWERS.members.filter((m) => m.teamKey === rank.teamKey);

  const { api, document, fetchCalls } = loadTeamCard('ko');
  api.open('まいどあり！', null, {});
  await settle();

  const followersCall = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/idol_member_followers_web.json');
  assert.ok(followersCall, 'followers fetched lazily');
  assert.equal(followersCall.init.cache, 'no-cache');
  assert.equal(String(followersCall.url), 'data/idol_member_followers_web.json', 'followers 는 ?v= 없는 URL — ranking.js 와 같은 캐시 키');

  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const rankBadges = byClass(overlay, 'tc-badge--rank');
  assert.equal(rankBadges.length, 1, 'one group rank badge');
  const badge = rankBadges[0];
  assert.ok(badge.textContent.includes('🏆'), badge.textContent);
  assert.ok(badge.textContent.includes('#' + rank.rank), badge.textContent);
  // 2026-12-30 유키 #114119 랭킹 갱신: まいどあり！ 296위 · 35,134 → 3.5만
  assert.ok(badge.textContent.includes('3.5만'), badge.textContent);   // 35,134 → 3.5만
  assert.equal(badge.href, 'ranking.html?team=' + encodeURIComponent(rank.teamKey));
  assert.ok(badge.getAttribute('aria-label').includes('그룹 팔로워 랭킹 ' + rank.rank + '위'));
  assert.equal(byClass(badge, 'tc-rank-partial').length, 0, 'full team has no 일부');

  const cells = byClass(overlay, 'tc-mp-item');
  assert.equal(cells.length, team.memberProfiles.length);
  const badges = byClass(overlay, 'tc-mp-followers');
  assert.equal(badges.length, members.length, 'all 7 members have follower badges');
  const byHandle = new Map(members.map((m) => [m.handle, m]));
  for (const b of badges) {
    const handle = b.getAttribute('data-rank');
    assert.ok(handle && /^\d+$/.test(handle), 'data-rank');
    assert.ok(b.textContent.includes('#' + handle), b.textContent);
  }
  // 夏井ちひろ(25,260 → 2.5만 · #425) 이 포함된다
  const top = members.slice().sort((a, b) => b.followers - a.followers)[0];
  const topBadge = badges.find((b) => b.getAttribute('data-rank') === String(top.rank));
  assert.ok(topBadge, 'top member badge');
  assert.ok(topBadge.textContent.includes('2.5만'), topBadge.textContent);
  assert.ok(topBadge.getAttribute('aria-label').includes('팔로워 25,260명'));
  assert.ok(byHandle.size > 0);
});

test('모달(JA): 万 표기 · JA 링크(&lang=ja) · 일부 집계 팀에는 一部 배지', async () => {
  const partialTeam = FOLLOWERS.teams.find((t) => t.partial && teamByNorm.has(normName(t.name)) &&
    (teamByNorm.get(normName(t.name)).memberProfiles || []).length > 0);
  assert.ok(partialTeam, 'partial team with profiles');
  const { api, document } = loadTeamCard('ja');
  api.open(partialTeam.name, null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const badge = byClass(overlay, 'tc-badge--rank')[0];
  assert.ok(badge, 'rank badge');
  assert.ok(badge.href.startsWith('ranking.html?team=') && badge.href.endsWith('&lang=ja'), badge.href);
  assert.equal(byClass(badge, 'tc-rank-partial').length, 1, '一部 for partial team');
  assert.ok(byClass(badge, 'tc-rank-partial')[0].textContent.includes('一部'));
  assert.ok(badge.textContent.includes('万'), badge.textContent);
});

test('모달: follower 수가 확인되지 않은 멤버는 배지를 숨긴다(0 으로 표시 금지)', async () => {
  const { api } = loadTeamCard('ko');
  api.open('まいどあり！', null, {});
  await settle();
  assert.equal(api._followers.member({ name: '없는사람', nameKo: '', xUrl: 'https://x.com/never_seen_zzz9' }, null, null), null);
  assert.equal(api._followers.compact(25290, 'ko'), '2.5만');
  assert.equal(api._followers.compact(25290, 'ja'), '2.5万');
  assert.equal(api._followers.compact(4778, 'ko'), '4.8K');
  assert.equal(api._followers.compact(999, 'ko'), '999');
  assert.equal(api._followers.compact(0, 'ko'), '0');
  assert.equal(api._followers.compact(null, 'ko'), '');
});

test('모달: 랭킹 데이터 로드 실패(404)해도 팀 카드는 그대로 열린다', async () => {
  const { api, document, fetchCalls } = loadTeamCard('ko', { noFollowers: true });
  api.open('まいどあり！', null, {});
  await settle();
  assert.ok(fetchCalls.some((c) => String(c.url).split('?')[0] === 'data/idol_member_followers_web.json'), 'followers fetch attempted');
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.equal(byClass(overlay, 'tc-badge--rank').length, 0, 'no rank badge without data');
  assert.equal(byClass(overlay, 'tc-mp-followers').length, 0, 'no member badges without data');
  assert.ok(byClass(overlay, 'tc-mp-item').length > 0, 'member profiles still render');
  assert.ok(byClass(overlay, 'tc-name').length === 1, 'team name still renders');
});

/* ---------- 📈 전주 대비 등락 (comparedTo 가 있을 때만) ---------- */

test('ranking.js: comparedTo 가 있을 때만 ▲/▼/—/NEW 와 (+1.2K)/(-50) 를 그리고 없으면 아무것도 그리지 않는다', () => {
  const core = loadRankingCore('');
  const d = core.delta;
  assert.ok(d && typeof d.rank === 'function' && typeof d.followers === 'function' && typeof d.compact === 'function');
  // 비교 기준이 없으면(null) 화살표를 지어내지 않는다
  assert.equal(d.rank({ rankDelta: 3 }, null, 'ko'), '');
  assert.equal(d.followers({ followersDelta: 1200 }, null, 'ko'), '');
  assert.equal(d.rank({ rankDelta: 0 }, '', 'ja'), '');
  // 상승 ▲ 민트/초록 · 하락 ▼ 코랄/빨강 · 유지 — 회색 · 신규 NEW
  const up = d.rank({ rankDelta: 3, isNew: false }, '2026-12-21', 'ko');
  assert.ok(up.includes('▲ 3') && up.includes('rank-delta up'), up);
  assert.ok(up.includes('전주 대비 3위 상승'), up);
  const down = d.rank({ rankDelta: -2, isNew: false }, '2026-12-21', 'ko');
  assert.ok(down.includes('▼ 2') && down.includes('rank-delta down'), down);
  const same = d.rank({ rankDelta: 0, isNew: false }, '2026-12-21', 'ko');
  assert.ok(same.includes('—') && same.includes('rank-delta same'), same);
  const fresh = d.rank({ rankDelta: null, isNew: true }, '2026-12-21', 'ko');
  assert.ok(fresh.includes('NEW') && fresh.includes('rank-delta new'), fresh);
  // 값이 없으면(비교는 있는데 rankDelta null) 그리지 않는다
  assert.equal(d.rank({ rankDelta: null, isNew: false }, '2026-12-21', 'ko'), '');
  // 팔로워 델타 컴팩트 표기 (+1.2K) / (-50)
  assert.equal(d.compact(1200, 'ko'), '1.2K');
  assert.equal(d.compact(50, 'ko'), '50');
  assert.equal(d.compact(12345, 'ko'), '1.2만');
  assert.equal(d.compact(12345, 'ja'), '1.2万');
  const fup = d.followers({ followersDelta: 1200, isNew: false }, '2026-12-21', 'ko');
  assert.ok(fup.includes('(+1.2K)') && fup.includes('rank-fdelta up'), fup);
  const fdown = d.followers({ followersDelta: -50, isNew: false }, '2026-12-21', 'ko');
  assert.ok(fdown.includes('(-50)') && fdown.includes('rank-fdelta down'), fdown);
  const fsame = d.followers({ followersDelta: 0, isNew: false }, '2026-12-21', 'ko');
  assert.ok(fsame.includes('(±0)') && fsame.includes('rank-fdelta same'), fsame);
  // 신규 멤버는 팔로워 델타 없음(이전 값이 없으므로)
  assert.equal(d.followers({ followersDelta: 100, isNew: true }, '2026-12-21', 'ko'), '');
  // JA 표기
  assert.ok(d.rank({ rankDelta: 1 }, '2026-12-21', 'ja').includes('▲ 1'));
  assert.ok(d.followers({ followersDelta: 25000 }, '2026-12-21', 'ja').includes('(+2.5万)'));
});

test('모달: comparedTo 가 있으면 🏆 배지에 ▲/▼/—/NEW 가 붙고, 없으면(comparedTo null) 붙지 않는다', async () => {
  const rank = FOLLOWERS.teams.find((t) => normName(t.name) === normName('まいどあり！'));
  assert.ok(rank, 'まいどあり！ in ranking');

  // 2026-12-30 유키 #114119 랭킹 갱신으로 라이브 데이터에도 comparedTo(2026-12-28)와 등락이 들어왔다.
  assert.equal(FOLLOWERS.comparedTo, '2026-12-28');
  {
    const { api, document } = loadTeamCard('ko');
    api.open('まいどあり！', null, {});
    await settle();
    const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
    const badge = byClass(overlay, 'tc-badge--rank')[0];
    assert.ok(badge, 'rank badge');
    const liveDelta = byClass(overlay, 'tc-rank-delta');
    assert.equal(liveDelta.length, 1, 'live delta shown when comparedTo exists');
    // まいどあり！ 296위(직전 310위 → rankDelta 음수 = ▼)
    assert.ok(Number(rank.rankDelta) < 0, 'rankDelta ' + rank.rankDelta);
    assert.ok(liveDelta[0].textContent.includes('▼' + Math.abs(Math.round(Number(rank.rankDelta)))), liveDelta[0].textContent);
  }

  // comparedTo 가 없으면(null) 등락 배지를 지어내지 않는다
  {
    const { api, document } = loadTeamCard('ko', {
      followersOverride: { ...FOLLOWERS, comparedTo: null, prevSnapshot: null }
    });
    api.open('まいどあり！', null, {});
    await settle();
    const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
    const badge = byClass(overlay, 'tc-badge--rank')[0];
    assert.ok(badge, 'rank badge');
    assert.equal(byClass(overlay, 'tc-rank-delta').length, 0, 'no delta without comparedTo');
    assert.ok(!badge.textContent.includes('▲') && !badge.textContent.includes('▼'));
  }

  const withDelta = (delta) => ({
    ...FOLLOWERS,
    comparedTo: '2026-12-21',
    teams: FOLLOWERS.teams.map((t) => (t.teamKey === rank.teamKey
      ? { ...t, rankDelta: delta.rankDelta, followersDelta: delta.followersDelta, isNew: delta.isNew }
      : t)),
    members: FOLLOWERS.members.map((m) => (m.teamKey === rank.teamKey
      ? { ...m, rankDelta: 0, followersDelta: 0, isNew: false }
      : m))
  });

  const cases = [
    [{ rankDelta: 3, followersDelta: 1200, isNew: false }, '▲3', 'up'],
    [{ rankDelta: -2, followersDelta: -50, isNew: false }, '▼2', 'down'],
    [{ rankDelta: 0, followersDelta: 0, isNew: false }, '—', 'same'],
    [{ rankDelta: null, followersDelta: null, isNew: true }, 'NEW', 'new']
  ];
  for (const [delta, text, cls] of cases) {
    const { api, document } = loadTeamCard('ko', { followersOverride: withDelta(delta) });
    api.open('まいどあり！', null, {});
    await settle();
    const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
    const badges = byClass(overlay, 'tc-badge--rank');
    assert.equal(badges.length, 1, 'one rank badge');
    const de = byClass(badges[0], 'tc-rank-delta');
    assert.equal(de.length, 1, 'delta element for ' + cls);
    assert.ok(de[0].textContent.includes(text), cls + ' :: ' + de[0].textContent);
    assert.ok(String(de[0].className).includes(cls), 'class ' + cls + ' :: ' + de[0].className);
    // 기존 배지 텍스트(#순위 · 합계)는 그대로 남는다
    assert.ok(badges[0].textContent.includes('#' + rank.rank), badges[0].textContent);
    assert.ok(badges[0].textContent.includes('3.5만'), badges[0].textContent);
  }

  // JA: 前週比 aria · &lang=ja 링크 유지
  {
    const { api, document } = loadTeamCard('ja', { followersOverride: withDelta({ rankDelta: 3, followersDelta: 1200, isNew: false }) });
    api.open('まいどあり！', null, {});
    await settle();
    const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
    const de = byClass(overlay, 'tc-rank-delta')[0];
    assert.ok(de && de.textContent.includes('▲3'), de && de.textContent);
    assert.ok(de.getAttribute('aria-label').includes('前週比'));
    const badge = byClass(overlay, 'tc-badge--rank')[0];
    assert.ok(badge.href.endsWith('&lang=ja'), badge.href);
    assert.ok(badge.textContent.includes('万'), badge.textContent);
  }
});
