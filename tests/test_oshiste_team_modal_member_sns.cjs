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
const FOLLOWERS = JSON.parse(read('data/idol_member_followers.json'));
const MEMBER_SNS = JSON.parse(read('data/idol_member_sns.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));

/*
 * ✨ 팀 모달 멤버 카드 — 개인 SNS 아이콘(X · Instagram · TikTok) + 플랫폼별 팔로워·순위 미니 배지
 *    (2026-12-31 세나님 #118426~#118445 · #118458 · IMG_5569 · IMG_5570)
 *  1. memberProfiles 의 xUrl · instagramUrl · tiktokUrl 중 있는 것만 같은 크기의 아이콘 버튼으로
 *     한 줄(flex-wrap: nowrap; gap: 4px; justify-content: center)에 나란히. 없는 플랫폼은 빈칸 없음.
 *  2. data/idol_member_sns.json 전 멤버(6,996명) 기준 플랫폼별 표준 경쟁 순위(동률 공동 · 다음 순위 건너뜀)를
 *     계산해 한 플랫폼당 한 줄: X 57.4万 #3 / IG 107万 #1 / TT 82.6万 #4 (수집된 플랫폼만, 미수집 생략).
 *  3. X 랭킹에 미수록이어도 링크가 있으면 아이콘 버튼은 보인다.
 *  4. hidePhotosAndMemberX · 제외 멤버(초등학생 보호)는 아이콘·배지 전부 숨김.
 *  5. 103px 3열 칸에서 넘침(overflowX) 없도록 9.5px · 패딩 6px · nowrap.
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
function byTag(root, tag) {
  const t = String(tag).toUpperCase();
  return walk(root).filter((n) => n.nodeType === 1 && n.tagName === t);
}

function loadTeamCard(lang, opts) {
  const o = opts || {};
  const docs = {
    'data/idol_teams.json': o.teams || TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL,
    'data/idol_member_followers.json': o.followers || FOLLOWERS
  };
  if (!o.noMemberSns) docs['data/idol_member_sns.json'] = o.memberSns || MEMBER_SNS;
  const fetchCalls = [];
  const fetchFake = (url, init) => {
    fetchCalls.push({ url, init: init || {} });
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
  return { api: ctx.window.OshisteTeamCard, document, docEl, fetchCalls };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 14; i++) await flush(); }

async function openModal(lang, name, opts) {
  const { api, document, fetchCalls } = loadTeamCard(lang, opts);
  api.open(name, null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay for ' + name);
  return { api, overlay, fetchCalls };
}

/* ---------- 기대 순위(데이터에서 직접 같은 규칙으로 계산) ---------- */
function expectedRanks(plat) {
  const items = MEMBER_SNS.members
    .filter((m) => m && m[plat] !== null && m[plat] !== undefined && Number(m[plat]) > 0 && m.handle)
    .map((m) => ({ h: String(m.handle).toLowerCase(), v: Number(m[plat]) }));
  items.sort((a, b) => (b.v - a.v) || (a.h < b.h ? -1 : a.h > b.h ? 1 : 0));
  const map = new Map();
  let prev = null, rank = 0;
  items.forEach((it, i) => {
    if (prev === null || it.v !== prev) { rank = i + 1; prev = it.v; }
    if (!map.has(it.h)) map.set(it.h, rank);
  });
  return map;
}
const RANKS = { x: expectedRanks('x'), instagram: expectedRanks('instagram'), tiktok: expectedRanks('tiktok') };

function memberSnsRec(handle) {
  return MEMBER_SNS.members.find((m) => String(m.handle || '').toLowerCase() === handle.toLowerCase());
}

/* ---------- 정적 확인 ---------- */

test('team-card.js: idol_member_sns.json 지연 로드 + 플랫폼별 경쟁 순위 계산 + 멤버 SNS 행 렌더', () => {
  for (const needle of [
    'var MEMBER_SNS_URL = dataUrl("data/idol_member_sns.json")',
    'fetch(MEMBER_SNS_URL, { cache: "no-cache" })',
    'loadMemberSns', 'competitionRanks', 'findMemberSnsRecord', 'memberSnsRankOf',
    'memberRankBadges', 'memberSnsIconRow', 'tc-mp-ranks', 'tc-mp-rank', 'tc-mp-sns-row',
    'tc-mp-sns', 'memberSnsAria', 'rankMemberPlatAria', 'data-sns-ranks', 'data-plat'
  ]) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  // std 기반 표준 경쟁 순위(동률 공동 · 다음 순위 건너뜀)
  assert.ok(TEAM_CARD.includes('if (prev === null || vals[i].v !== prev) { rank = i + 1; prev = vals[i].v; }'));
});

test('team-card.css: 아이콘 줄은 flex-wrap nowrap · gap 4px · 가운데 정렬, 미니 배지는 103px 칸용 9.5px', () => {
  const idx = CSS.indexOf('.tc-mp-sns-row {');
  assert.notEqual(idx, -1, '.tc-mp-sns-row');
  const row = CSS.slice(CSS.indexOf('{', idx), CSS.indexOf('}', idx));
  assert.match(row, /display:\s*flex\s*;/);
  assert.match(row, /flex-wrap:\s*nowrap\s*;/);
  assert.match(row, /gap:\s*4px\s*;/);
  assert.match(row, /justify-content:\s*center\s*;/);
  const pIdx = CSS.indexOf('.tc-mp-rank {');
  assert.notEqual(pIdx, -1, '.tc-mp-rank');
  const pill = CSS.slice(CSS.indexOf('{', pIdx), CSS.indexOf('}', pIdx));
  assert.match(pill, /font-size:\s*9\.5px\s*;/);
  assert.match(pill, /white-space:\s*nowrap\s*;/);
  for (const sel of ['.tc-mp-sns {', '.tc-mp-sns svg', '.tc-mp-rank-plat', '.tc-mp-rank-n', '.tc-mp-rank-r',
    '.tc-mp-rank--ig', '.tc-mp-rank--tt', '.tc-mp-ranks {']) {
    assert.ok(CSS.includes(sel), 'team-card.css :: ' + sel);
  }
  // 아이콘 버튼은 X·IG·TT 모두 같은 크기(26×22)
  const sIdx = CSS.indexOf('.tc-mp-sns {');
  const btn = CSS.slice(CSS.indexOf('{', sIdx), CSS.indexOf('}', sIdx));
  assert.match(btn, /width:\s*26px\s*;/);
  assert.match(btn, /height:\s*22px\s*;/);
});

test('competitionRanks: 동률은 공동 순위, 다음 순위는 건너뛴다 (1 · 2 · 2 · 4)', async () => {
  const { api } = await openModal('ja', '=LOVE');
  const f = api._memberSns.competitionRanks;
  assert.equal(typeof f, 'function');
  const list = [
    { handle: 'a', x: 100 }, { handle: 'b', x: 90 }, { handle: 'c', x: 90 },
    { handle: 'd', x: 80 }, { handle: 'e', x: null }, { handle: 'f', x: 0 }
  ];
  const map = f(list, 'x');
  assert.equal(map.get('a'), 1);
  assert.equal(map.get('b'), 2);
  assert.equal(map.get('c'), 2);
  assert.equal(map.get('d'), 4);
  assert.equal(map.has('e'), false, '미수집(null)은 순위 없음');
  assert.equal(map.has('f'), false, '0 은 순위 없음');
  const tieTop = f([{ handle: 'a', x: 50 }, { handle: 'b', x: 50 }, { handle: 'c', x: 40 }], 'x');
  assert.equal(tieTop.get('a'), 1);
  assert.equal(tieTop.get('b'), 1);
  assert.equal(tieTop.get('c'), 3);
});

/* ---------- 렌더: =LOVE (大谷映美里 · 佐々木舞香) ---------- */

test('모달(JA) =LOVE: 大谷映美里 → X 57.4万 #3 · IG 107万 #1 · TT 82.6万 #<TT순위> 3줄 + X·IG·TT 아이콘 3개 한 줄', async () => {
  const { overlay, fetchCalls } = await openModal('ja', '=LOVE');
  // idol_member_sns.json 을 ?v= 캐시버스터 + no-cache 로 지연 로드
  const call = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/idol_member_sns.json');
  assert.ok(call, 'idol_member_sns.json fetched lazily');
  assert.equal(call.init.cache, 'no-cache');
  assert.ok(/\?v=\d+$/.test(String(call.url)), 'member sns ?v= cache buster');

  const items = byClass(overlay, 'tc-mp-item');
  const team = teamOf('=LOVE');
  assert.equal(items.length, team.memberProfiles.length, 'member count');
  // 大谷映美里 = index 1 (2번째 멤버)
  const otani = items[1];
  assert.equal(byClass(otani, 'tc-mp-name')[0].textContent, '大谷映美里');

  const rec = memberSnsRec('otani_emiri');
  const ranks = byClass(otani, 'tc-mp-rank');
  assert.equal(ranks.length, 3, '3 platform pills (X · IG · TT)');
  assert.deepEqual(ranks.map((p) => p.getAttribute('data-plat')), ['x', 'instagram', 'tiktok']);
  assert.equal(ranks[0].textContent, 'X57.4万#3');
  assert.equal(ranks[1].textContent, 'IG107万#1');
  assert.equal(ranks[2].textContent, 'TT82.6万#' + RANKS.tiktok.get('otani_emiri'));
  assert.equal(ranks[0].getAttribute('data-rank'), '3');
  assert.equal(ranks[1].getAttribute('data-rank'), '1');
  assert.equal(ranks[2].getAttribute('data-rank'), String(RANKS.tiktok.get('otani_emiri')));
  // 수집값과 일치
  assert.equal(rec.x, 574381);
  assert.equal(rec.instagram, 1073173);
  assert.equal(rec.tiktok, 825683);
  // X 행은 기존 배지 클래스(tc-mp-followers)도 유지 · aria 는 플랫폼별 전체 순위
  assert.ok(ranks[0].className.includes('tc-mp-followers'), 'X row keeps tc-mp-followers');
  assert.ok(ranks[0].getAttribute('aria-label').includes('フォロワー 574,381人'), ranks[0].getAttribute('aria-label'));
  assert.ok(ranks[0].getAttribute('aria-label').includes('X 全体 3位'), ranks[0].getAttribute('aria-label'));

  // 개인 SNS 아이콘 버튼 3개(X · Instagram · TikTok) — 한 줄(flex-wrap: nowrap) 컨테이너 1개
  const rows = byClass(otani, 'tc-mp-sns-row');
  assert.equal(rows.length, 1, 'one icon row');
  assert.equal(rows[0].getAttribute('data-member-sns'), '1');
  const links = byTag(rows[0], 'a');
  assert.equal(links.length, 3, '3 icon buttons');
  assert.deepEqual(links.map((a) => a.getAttribute('data-sns')), ['x', 'instagram', 'tiktok']);
  assert.ok(links.every((a) => String(a.className).includes('tc-mp-sns')), 'same-size icon button class');
  assert.equal(links[0].href, 'https://x.com/otani_emiri');
  assert.equal(links[1].href, 'https://www.instagram.com/otani_emiri/');
  assert.equal(links[2].href, 'https://www.tiktok.com/@equal_love_emiri');
  assert.ok(links.every((a) => a.target === '_blank' && a.rel === 'noopener noreferrer'), 'safe external links');
  assert.ok(links.every((a) => /<svg/i.test(a.innerHTML)), 'icon svg in each button');
  assert.ok(links[0].getAttribute('aria-label').includes('大谷映美里 X プロフィール'), links[0].getAttribute('aria-label'));
  assert.ok(links[1].getAttribute('aria-label').includes('大谷映美里 Instagram プロフィール'));
});

test('모달(JA) =LOVE: 佐々木舞香 → X 58.6万 #1 · IG 89.7万 #2 (TT 미수집·링크 없음 → 생략) + 아이콘 2개', async () => {
  const { overlay } = await openModal('ja', '=LOVE');
  const item = byClass(overlay, 'tc-mp-item')[0];
  assert.equal(byClass(item, 'tc-mp-name')[0].textContent, '佐々木舞香');
  const ranks = byClass(item, 'tc-mp-rank');
  assert.equal(ranks.length, 2, 'X + IG only (no TT)');
  assert.deepEqual(ranks.map((p) => p.getAttribute('data-plat')), ['x', 'instagram']);
  assert.equal(ranks[0].textContent, 'X58.6万#1');
  assert.equal(ranks[1].textContent, 'IG89.7万#2');
  const links = byTag(byClass(item, 'tc-mp-sns-row')[0], 'a');
  assert.deepEqual(links.map((a) => a.getAttribute('data-sns')), ['x', 'instagram']);
  // 링크 없는 플랫폼은 빈칸·버튼 없음
  assert.equal(links.some((a) => a.getAttribute('data-sns') === 'tiktok'), false);
});

test('모달(KO) =LOVE: 万 → 만 표기 · KO aria 라벨', async () => {
  const { overlay } = await openModal('ko', '=LOVE');
  const item = byClass(overlay, 'tc-mp-item')[1];
  const ranks = byClass(item, 'tc-mp-rank');
  assert.equal(ranks[0].textContent, 'X57.4만#3');
  assert.equal(ranks[1].textContent, 'IG107만#1');
  assert.ok(ranks[0].getAttribute('aria-label').includes('팔로워 574,381명'), ranks[0].getAttribute('aria-label'));
  assert.ok(ranks[0].getAttribute('aria-label').includes('X 전체 3위'), ranks[0].getAttribute('aria-label'));
  const links = byTag(byClass(item, 'tc-mp-sns-row')[0], 'a');
  assert.ok(links[0].getAttribute('aria-label').includes(' X 프로필'), links[0].getAttribute('aria-label'));
  assert.ok(links[1].getAttribute('aria-label').includes(' Instagram 프로필'), links[1].getAttribute('aria-label'));
});

test('전 멤버 스윕(=LOVE): 표시된 플랫폼별 순위가 데이터에서 계산한 표준 경쟁 순위와 100% 일치한다', async () => {
  const { overlay } = await openModal('ja', '=LOVE');
  const team = teamOf('=LOVE');
  const items = byClass(overlay, 'tc-mp-item');
  assert.equal(items.length, team.memberProfiles.length);
  let checked = 0;
  team.memberProfiles.forEach((mp, i) => {
    const h = String(mp.xUrl || '').split('/').pop().toLowerCase();
    const rec = memberSnsRec(h);
    assert.ok(rec, mp.name + ' in idol_member_sns.json');
    const pills = byClass(items[i], 'tc-mp-rank');
    const want = [];
    if (rec.x) want.push(['x', RANKS.x.get(h)]);
    if (mp.instagramUrl && rec.instagram) want.push(['instagram', RANKS.instagram.get(h)]);
    if (mp.tiktokUrl && rec.tiktok) want.push(['tiktok', RANKS.tiktok.get(h)]);
    assert.deepEqual(pills.map((p) => p.getAttribute('data-plat')), want.map((w) => w[0]), mp.name + ' platforms');
    pills.forEach((p, k) => {
      assert.equal(Number(p.getAttribute('data-rank')), want[k][1], mp.name + ' ' + want[k][0] + ' rank');
      assert.ok(p.textContent.includes('#' + want[k][1]), mp.name + ' text ' + p.textContent);
      checked++;
    });
  });
  assert.ok(checked >= 20, 'checked ' + checked + ' platform ranks');
});

/* ---------- X 랭킹 미수록이어도 아이콘은 보인다 · 링크 있는 플랫폼만 ---------- */

test('모달: X 랭킹·SNS 데이터에 없는 멤버도 instagramUrl·tiktokUrl 이 있으면 아이콘 버튼은 바로 보인다', async () => {
  const teams = JSON.parse(JSON.stringify(TEAMS));
  teams.teams.push({
    name: '테스트 SNS 팀',
    nameKo: '테스트 SNS 팀',
    base: '東京',
    members: ['신규 멤버'],
    memberProfiles: [{
      name: '신규 멤버', nameKo: '신규 멤버',
      xUrl: 'https://x.com/zzz_not_ranked_9999',
      instagramUrl: 'https://www.instagram.com/new_member_ig/',
      tiktokUrl: 'https://www.tiktok.com/@new_member_tt'
    }]
  });
  const { overlay } = await openModal('ja', '테스트 SNS 팀', { teams });
  const item = byClass(overlay, 'tc-mp-item')[0];
  assert.ok(item, 'member item');
  // 랭킹 미수록 → 배지 0
  assert.equal(byClass(item, 'tc-mp-rank').length, 0, 'no rank pills for unranked member');
  assert.equal(byClass(item, 'tc-mp-ranks').length, 0, 'no badge box');
  // 아이콘은 3개 모두 보인다
  const links = byTag(byClass(item, 'tc-mp-sns-row')[0], 'a');
  assert.deepEqual(links.map((a) => a.getAttribute('data-sns')), ['x', 'instagram', 'tiktok']);
  assert.equal(links[1].href, 'https://www.instagram.com/new_member_ig/');
  assert.equal(links[2].href, 'https://www.tiktok.com/@new_member_tt');
});

/* ---------- 데이터 없음 폴백 ---------- */

test('폴백: SNS 데이터 404 → 예전처럼 FOLLOWERS X 배지 1개 + 개인 SNS 아이콘은 그대로', async () => {
  const { overlay } = await openModal('ja', '=LOVE', { noMemberSns: true });
  const item = byClass(overlay, 'tc-mp-item')[0];
  const pills = byClass(item, 'tc-mp-rank');
  assert.equal(pills.length, 1, 'fallback X badge only');
  assert.equal(pills[0].getAttribute('data-plat'), 'x');
  assert.ok(pills[0].className.includes('tc-mp-followers'), 'fallback keeps tc-mp-followers');
  assert.ok(pills[0].textContent.includes('58.6万'), pills[0].textContent);
  assert.ok(pills[0].textContent.includes('#1'), pills[0].textContent);
  // 아이콘은 memberProfiles 만으로 그대로 렌더(佐々木舞香 = X · Instagram)
  const links = byTag(byClass(item, 'tc-mp-sns-row')[0], 'a');
  assert.deepEqual(links.map((a) => a.getAttribute('data-sns')), ['x', 'instagram']);
});

/* ---------- 초등학생 보호(hidePhotosAndMemberX · 제외 멤버) ---------- */

test('모달(天神娘 · hidePhotosAndMemberX): 멤버 SNS 아이콘·플랫폼 배지 전부 숨김', async () => {
  const team = teamOf('天神娘');
  assert.equal(team.hidePhotosAndMemberX, true);
  for (const lang of ['ja', 'ko']) {
    const { overlay } = await openModal(lang, '天神娘');
    const items = byClass(overlay, 'tc-mp-item');
    assert.equal(items.length, (team.memberProfiles || []).length, lang + ' member count');
    assert.equal(byClass(overlay, 'tc-mp-sns').length, 0, lang + ' no member SNS icons');
    assert.equal(byClass(overlay, 'tc-mp-sns-row').length, 0, lang + ' no icon row');
    assert.equal(byClass(overlay, 'tc-mp-rank').length, 0, lang + ' no platform badges');
    assert.equal(byClass(overlay, 'tc-mp-ranks').length, 0, lang + ' no badge box');
    assert.equal(byClass(overlay, 'tc-mp-x').length, 0, lang + ' no member X link');
  }
});

test('모달: 제외 플래그(excludeFromRanking) 멤버는 데이터에 링크가 있어도 아이콘·배지를 싣지 않는다', async () => {
  const teams = JSON.parse(JSON.stringify(TEAMS));
  teams.teams.push({
    name: '테스트 보호 팀',
    base: '東京',
    memberProfiles: [
      { name: '초등생', nameKo: '초등생', xUrl: 'https://x.com/otani_emiri',
        instagramUrl: 'https://www.instagram.com/otani_emiri/', excludeFromRanking: true },
      { name: '일반', nameKo: '일반', xUrl: 'https://x.com/otani_emiri' }
    ]
  });
  const { overlay } = await openModal('ja', '테스트 보호 팀', { teams });
  const items = byClass(overlay, 'tc-mp-item');
  assert.equal(items.length, 2);
  assert.equal(byClass(items[0], 'tc-mp-sns').length, 0, 'restricted: no icons');
  assert.equal(byClass(items[0], 'tc-mp-rank').length, 0, 'restricted: no badges');
  assert.equal(byClass(items[0], 'tc-mp-x').length, 0, 'restricted: no X link');
  assert.ok(byClass(items[1], 'tc-mp-sns').length >= 1, 'normal member keeps icons');
  assert.ok(byClass(items[1], 'tc-mp-rank').length >= 1, 'normal member keeps badges');
});

/* ---------- 팀 모달 공통 UI 규칙 4종 비회귀 ---------- */

test('공통 규칙 비회귀: 1~2인 가운데 정렬 · 1인 ソロアイドル · 活動拠点 10px 는 그대로다', async () => {
  const { overlay } = await openModal('ja', 'ARIStoCRAT');
  const grid = byClass(overlay, 'tc-mp-grid')[0];
  assert.equal(grid.getAttribute('data-count'), '2', '2인 data-count');
  assert.match(CSS, /\.tc-mp-grid\[data-count="1"\],\s*\.tc-mp-grid\[data-count="2"\]\s*\{[^}]*justify-content:\s*center/);
  assert.match(CSS, /\.tc-meta-row\s*\{[^}]*gap:\s*10px/);
  assert.match(CSS, /\.tc-bio\s*\{[^}]*word-break:\s*keep-all/);
  assert.match(CSS, /html\[data-lang="ja"\] \.tc-bio\s*\{[^}]*word-break:\s*auto-phrase/);
  const solo = await openModal('ja', 'ちっぽけほのか');
  assert.equal(byClass(solo.overlay, 'tc-mp-grid')[0].getAttribute('data-count'), '1');
  assert.ok(byClass(solo.overlay, 'tc-bio')[0].textContent.includes('ソロアイドル'));
});

test('모달: 랭킹·SNS 데이터가 모두 없어도 카드 기본 동작(아이콘 버튼 포함)은 그대로 열린다', async () => {
  const { api, document, fetchCalls } = loadTeamCard('ja', { noMemberSns: true });
  api.open('=LOVE', null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(fetchCalls.some((c) => String(c.url).split('?')[0] === 'data/idol_member_sns.json'), 'attempted');
  assert.ok(byClass(overlay, 'tc-mp-item').length > 0, 'members still render');
  assert.ok(byClass(overlay, 'tc-mp-sns').length > 0, 'icons still render');
});
