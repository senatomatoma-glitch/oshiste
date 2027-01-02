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
const MEMBER_SNS = JSON.parse(read('data/idol_member_sns_web.json'));
const SNS_NOT_FOUND = JSON.parse(read('data/sns_not_found.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));

/*
 * ✨ 팀 모달 멤버 카드 — 개인 SNS 아이콘(X · Instagram · TikTok) + 플랫폼별 팔로워·순위 미니 배지
 *    (2026-12-31 세나님 #118426~#118445 · #118458 · IMG_5569 · IMG_5570)
 *  1. memberProfiles 의 xUrl · instagramUrl · tiktokUrl 중 있는 것만 같은 크기의 아이콘 버튼으로
 *     한 줄(flex-wrap: nowrap; gap: 4px; justify-content: center)에 나란히. 없는 플랫폼은 빈칸 없음.
 *  2. data/idol_member_sns_web.json 전 멤버(6,996명) 기준 플랫폼별 표준 경쟁 순위(동률 공동 · 다음 순위 건너뜀)를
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
    'data/idol_teams_web.json': o.teams || TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL,
    'data/idol_member_followers_web.json': o.followers || FOLLOWERS
  };
  if (!o.noMemberSns) docs['data/idol_member_sns_web.json'] = o.memberSns || MEMBER_SNS;
  if (!o.noSnsNotFound) docs['data/sns_not_found.json'] = o.snsNotFound || SNS_NOT_FOUND;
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

/* 2027-01-02 #126910 — 팀 모달 멤버 표시 순서 = SNS 팔로워 합계(수집된 X + IG + TT) 내림차순,
 * 미수집은 뒤 · 동률은 기존 공식 순서. 테스트에서도 같은 규칙으로 표시 위치를 찾는다(인덱스 고정 제거). */
function xHandleOf(url) {
  const m = String(url || '').match(/^https?:\/\/(?:www\.|mobile\.)?(?:x|twitter)\.com\/([A-Za-z0-9_]{1,30})(?:[\/?#]|$)/i);
  return m ? m[1].toLowerCase() : '';
}
function expectedSnsTotal(mp) {
  if (!mp) return null;
  const h = xHandleOf(mp.xUrl);
  const rec = h ? memberSnsRec(h) : null;
  let sum = 0, any = false;
  if (rec) {
    if (h && String(rec.handle || '').toLowerCase() === h && rec.x > 0) { sum += rec.x; any = true; }
    if (mp.instagramUrl && rec.instagram > 0) { sum += rec.instagram; any = true; }
    if (mp.tiktokUrl && rec.tiktok > 0) { sum += rec.tiktok; any = true; }
  }
  if (any) return sum;
  const fr = FOLLOWERS.members.find((m) => String(m.handle || '').toLowerCase() === h);
  return fr && fr.followers > 0 ? fr.followers : null;
}
function expectedModalNames(team) {
  return team.memberProfiles
    .map((mp, i) => ({ name: mp.name, i, total: expectedSnsTotal(mp) }))
    .sort((a, b) => {
      if (a.total === null && b.total === null) return a.i - b.i;
      if (a.total === null) return 1;
      if (b.total === null) return -1;
      if (b.total !== a.total) return b.total - a.total;
      return a.i - b.i;
    })
    .map((r) => r.name);
}
function itemOfMember(overlay, team, name) {
  const pos = expectedModalNames(team).indexOf(name);
  assert.ok(pos >= 0, 'member in team :: ' + name);
  const it = byClass(overlay, 'tc-mp-item')[pos];
  assert.ok(it, 'member item :: ' + name);
  return it;
}
function itemByName(overlay, name) {
  const it = byClass(overlay, 'tc-mp-item').find((x) => byClass(x, 'tc-mp-name')[0].textContent === name);
  assert.ok(it, 'member item :: ' + name);
  return it;
}

/* ---------- 정적 확인 ---------- */

test('team-card.js: idol_member_sns.json 지연 로드 + 플랫폼별 경쟁 순위 계산 + 멤버 SNS 행 렌더', () => {
  for (const needle of [
    'var MEMBER_SNS_URL = "data/idol_member_sns_web.json"',
    'fetch(MEMBER_SNS_URL, { cache: "no-cache" })',
    'var SNS_NOT_FOUND_URL = "data/sns_not_found.json"',
    'fetch(SNS_NOT_FOUND_URL, { cache: "no-cache" })',
    'loadSnsNotFound', 'isSnsNotFound', 'snsNotFoundMap',
    'MEMBER_TIKTOK_ICON_SVG',
    'loadMemberSns', 'competitionRanks', 'findMemberSnsRecord', 'memberSnsRankOf',
    'memberRankBadges', 'memberSnsIconRow', 'tc-mp-ranks', 'tc-mp-rank', 'tc-mp-sns-row',
    'tc-mp-sns', 'memberSnsAria', 'rankMemberPlatAria', 'data-sns-ranks', 'data-plat'
  ]) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  // std 기반 표준 경쟁 순위(동률 공동 · 다음 순위 건너뜀)
  assert.ok(TEAM_CARD.includes('if (prev === null || vals[i].v !== prev) { rank = i + 1; prev = vals[i].v; }'));
  // 🧹 죽은 링크(not_found 확정) 자동 숨김 — 팀 공식(team) · 멤버 개인(member) 아이콘 모두 같은 목록으로 판정
  assert.ok(TEAM_CARD.includes('if (isSnsNotFound("team", def.key, url)) return;'), '팀 공식 아이콘 숨김');
  assert.ok(TEAM_CARD.includes('if (isSnsNotFound("member", d.key, d.url)) return;'), '멤버 개인 아이콘 숨김');
  assert.ok(TEAM_CARD.includes('if (isSnsNotFound("team", key, url)) return;'), '팀 링크 텍스트 버튼도 숨김');
  // 🎵 멤버 카드 TikTok 아이콘은 흰 바탕에서 사라지던 흰 음표(#FFFFFF)를 진한 검정(#111111)으로 바꾼 변형을 쓴다
  assert.ok(TEAM_CARD.includes('(SNS_ICON_SVG.tiktok || "").replace(\'fill="#FFFFFF"\', \'fill="#111111"\')'));
  assert.ok(TEAM_CARD.includes('d.key === "tiktok" ? MEMBER_TIKTOK_ICON_SVG : (SNS_ICON_SVG[d.key] || "")'));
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
  // idol_member_sns.json 을 고정 ?v= 없이 no-cache(ETag 재검증) 로 지연 로드 — ranking.js 와 같은 캐시 키
  const call = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/idol_member_sns_web.json');
  assert.ok(call, 'idol_member_sns.json fetched lazily');
  assert.equal(call.init.cache, 'no-cache');
  assert.equal(String(call.url), 'data/idol_member_sns_web.json', 'member sns has no ?v= query');

  const items = byClass(overlay, 'tc-mp-item');
  const team = teamOf('=LOVE');
  assert.equal(items.length, team.memberProfiles.length, 'member count');
  // 大谷映美里 = SNS 합계 1위(2,473,237) → 표시 첫 칸
  const otani = itemOfMember(overlay, team, '大谷映美里');
  assert.equal(byClass(otani, 'tc-mp-name')[0].textContent, '大谷映美里');
  assert.equal(items[0], otani, '大谷映美里 is the first member card');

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
  const item = itemOfMember(overlay, teamOf('=LOVE'), '佐々木舞香');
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
  const item = itemOfMember(overlay, teamOf('=LOVE'), '大谷映美里');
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
  team.memberProfiles.forEach((mp) => {
    const h = String(mp.xUrl || '').split('/').pop().toLowerCase();
    const rec = memberSnsRec(h);
    assert.ok(rec, mp.name + ' in idol_member_sns.json');
    const pills = byClass(itemOfMember(overlay, team, mp.name), 'tc-mp-rank');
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
  // 보호 멤버는 SNS 합계 없음 → 뒤로 밀리고, 이름으로 찾는다.
  const restricted = itemByName(overlay, '초등생');
  const normal = itemByName(overlay, '일반');
  assert.equal(byClass(restricted, 'tc-mp-sns').length, 0, 'restricted: no icons');
  assert.equal(byClass(restricted, 'tc-mp-rank').length, 0, 'restricted: no badges');
  assert.equal(byClass(restricted, 'tc-mp-x').length, 0, 'restricted: no X link');
  assert.ok(byClass(normal, 'tc-mp-sns').length >= 1, 'normal member keeps icons');
  assert.ok(byClass(normal, 'tc-mp-rank').length >= 1, 'normal member keeps badges');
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
  // 1인 팀 가운데 정렬(data-count=1) — 멤버명이 팀명과 다른 1인 팀(미라이스커트*)으로 확인한다.
  //   ちっぽけほのか처럼 멤버명 == 팀명 인 1인 팀은 중복 「メンバー 1人」 박스를 접는다(2027-01-01 IMG_5640).
  const solo = await openModal('ja', 'ミライスカート*');
  assert.equal(byClass(solo.overlay, 'tc-mp-grid')[0].getAttribute('data-count'), '1');
  assert.ok(byClass(solo.overlay, 'tc-bio')[0].textContent.includes('ソロアイドル'));
  const soloSelf = await openModal('ja', 'ちっぽけほのか');
  assert.equal(byClass(soloSelf.overlay, 'tc-member-profiles').length, 0, 'solo self: no duplicate member box');
  assert.ok(byClass(soloSelf.overlay, 'tc-bio')[0].textContent.includes('ソロアイドル'));
});

test('모달: 랭킹·SNS 데이터가 모두 없어도 카드 기본 동작(아이콘 버튼 포함)은 그대로 열린다', async () => {
  const { api, document, fetchCalls } = loadTeamCard('ja', { noMemberSns: true });
  api.open('=LOVE', null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(fetchCalls.some((c) => String(c.url).split('?')[0] === 'data/idol_member_sns_web.json'), 'attempted');
  assert.ok(byClass(overlay, 'tc-mp-item').length > 0, 'members still render');
  assert.ok(byClass(overlay, 'tc-mp-sns').length > 0, 'icons still render');
});

/* ---------- 🧹 not_found 확정 죽은 SNS 링크 아이콘 자동 숨김 (2026-12-31 세나님 #118766~#118800 · #118821) ---------- */

const snsKey = (u) => String(u || '').trim().toLowerCase()
  .replace(/^https?:\/\//, '').replace(/^www\./, '').replace(/[?#].*$/, '').replace(/\/+$/, '');

test('데이터: data/sns_not_found.json — not_found 확정 URL만 · 개수·중복·형식 · 교정/gated/failed/private 제외', () => {
  assert.equal(SNS_NOT_FOUND.schema, 'oshiste-sns-not-found/1');
  for (const scope of ['member', 'team']) {
    for (const plat of ['instagram', 'tiktok']) {
      const list = SNS_NOT_FOUND[scope][plat];
      assert.ok(Array.isArray(list) && list.length > 0, scope + '.' + plat);
      assert.equal(SNS_NOT_FOUND.counts[scope][plat], list.length, 'counts ' + scope + '.' + plat);
      const keys = list.map(snsKey);
      assert.equal(new Set(keys).size, keys.length, 'unique ' + scope + '.' + plat);
      for (const u of list) {
        if (plat === 'instagram') assert.ok(/^https:\/\/www\.instagram\.com\/[a-z0-9._]+\/$/.test(u), u);
        else assert.ok(/^https:\/\/www\.tiktok\.com\/@[a-z0-9._]+$/.test(u), u);
      }
    }
  }
  // 織多莉鈴 · 華山あかり (LinQ) — 미유 최종본 not_found
  for (const h of ['orita_rizu0811', 'hanayama_akari0602']) {
    assert.ok(SNS_NOT_FOUND.member.instagram.includes('https://www.instagram.com/' + h + '/'), h);
  }
  // 2026-12-31 IG 미수집 발굴 배치로 海月らな의 죽은 kaizukirana 가 살아있는 rana_kaizuki 로 교체돼 목록에서 빠졌다
  assert.equal(SNS_NOT_FOUND.member.instagram.includes('https://www.instagram.com/kaizukirana/'), false, 'kaizukirana replaced');
  // 같은 멤버의 TikTok 은 ok(팔로워 실측) → dead 목록에 없다(아이콘 유지)
  assert.equal(SNS_NOT_FOUND.member.tiktok.some((u) => /kaizuki|orita_rizu|hanayama/.test(u)), false);
  // 팀 공식 — FLORERISA IG·TT not_found / AISTEAL TT not_found / EURO' N NIGHT IG not_found
  assert.ok(SNS_NOT_FOUND.team.instagram.includes('https://www.instagram.com/florerisa_idol/'));
  assert.ok(SNS_NOT_FOUND.team.tiktok.includes('https://www.tiktok.com/@aisteal_official'));
  assert.ok(SNS_NOT_FOUND.team.instagram.includes('https://www.instagram.com/uron0906/'));
  // 오기 교정으로 살아난 URL(CUTIE STREET @cutie_street · HKT48 @hkt48official)은 dead 목록에 없다
  for (const u of ['https://www.tiktok.com/@cutie_street', 'https://www.tiktok.com/@hkt48official']) {
    assert.equal(SNS_NOT_FOUND.team.tiktok.includes(u), false, 'corrected url kept: ' + u);
  }
  // failed/private 는 숨기지 않는다 — 목록에 없다
  for (const u of ['https://www.instagram.com/4_star5.official/', 'https://www.instagram.com/antares_official0613/']) {
    assert.equal(SNS_NOT_FOUND.team.instagram.includes(u), false, 'not dead (failed/private): ' + u);
  }
  for (const u of ['https://www.instagram.com/kono.ionpw/', 'https://www.instagram.com/hinata_nanoda_1214/']) {
    assert.equal(SNS_NOT_FOUND.member.instagram.includes(u), false, 'not dead (failed/private): ' + u);
  }
  // gated(209002, oEmbed 존재 확인) W.ダブルヴィー @w__official 도 넣지 않는다
  assert.equal(SNS_NOT_FOUND.team.tiktok.includes('https://www.tiktok.com/@w__official'), false);
});

test('모달(JA) LinQ: 織多莉鈴 · 華山あかり IG not_found → IG 아이콘 숨김 (X·TT 유지 · 海月らな 새 IG 유지)', async () => {
  const { overlay, fetchCalls } = await openModal('ja', 'LinQ');
  const nfCall = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/sns_not_found.json');
  assert.ok(nfCall, 'sns_not_found.json fetched lazily');
  assert.equal(nfCall.init.cache, 'no-cache');
  const team = teamOf('LinQ');
  const items = byClass(overlay, 'tc-mp-item');
  assert.equal(items.length, team.memberProfiles.length);
  const deadIg = new Set(['織多莉鈴', '華山あかり']);
  let dead = 0, keptIg = 0;
  team.memberProfiles.forEach((mp) => {
    const item = itemOfMember(overlay, team, mp.name);
    const name = byClass(item, 'tc-mp-name')[0].textContent;
    const row = byClass(item, 'tc-mp-sns-row')[0];
    assert.ok(row, name + ' sns row');
    const keys = byTag(row, 'a').map((a) => a.getAttribute('data-sns'));
    assert.ok(keys.includes('x'), name + ' X kept');
    if (deadIg.has(mp.name)) {
      assert.equal(keys.includes('instagram'), false, name + ' dead IG icon hidden');
      assert.equal(byTag(row, 'a').some((a) => String(a.href).includes('instagram.com')), false, name + ' no dead IG link');
      if (mp.tiktokUrl) assert.ok(keys.includes('tiktok'), name + ' TT kept');
      dead++;
    } else if (mp.instagramUrl) {
      assert.ok(keys.includes('instagram'), name + ' live IG kept');
      keptIg++;
    }
  });
  assert.equal(dead, 2, '2 dead IG icons hidden');
  assert.equal(keptIg, 5, '5 live IG icons kept');
  // 海月らな: 2026-12-31 새 IG(rana_kaizuki) 반영 → X · IG · TikTok 3개 유지
  const rana = itemOfMember(overlay, team, '海月らな');
  const ranaLinks = byTag(byClass(rana, 'tc-mp-sns-row')[0], 'a');
  assert.deepEqual(ranaLinks.map((a) => a.getAttribute('data-sns')), ['x', 'instagram', 'tiktok']);
  assert.ok(String(ranaLinks.find((a) => a.getAttribute('data-sns') === 'instagram').href).includes('rana_kaizuki'));
});

test('숨김은 URL 단위 — 목록에 없는 다른 멤버의 같은 플랫폼(IG) 아이콘은 그대로 유지된다', async () => {
  const doc = {
    schema: 'oshiste-sns-not-found/1',
    member: { instagram: ['https://www.instagram.com/orita_rizu0811/'], tiktok: [] },
    team: { instagram: [], tiktok: [] }
  };
  const { overlay } = await openModal('ja', 'LinQ', { snsNotFound: doc });
  const team = teamOf('LinQ');
  team.memberProfiles.forEach((mp) => {
    if (!mp.instagramUrl) return;
    const keys = byTag(byClass(itemOfMember(overlay, team, mp.name), 'tc-mp-sns-row')[0], 'a').map((a) => a.getAttribute('data-sns'));
    if (mp.name === '織多莉鈴') assert.equal(keys.includes('instagram'), false, '織多莉鈴 hidden');
    else assert.ok(keys.includes('instagram'), mp.name + ' IG kept');
  });
});

test('모달(JA) =LOVE: 멤버 카드 TikTok 아이콘은 진한 검정 음표(#111111) · 팀 공식 버튼(검정 배경)은 흰 음표 유지', async () => {
  const { overlay } = await openModal('ja', '=LOVE');
  const item = itemOfMember(overlay, teamOf('=LOVE'), '大谷映美里');  // 大谷映美里 (X · IG · TT)
  const links = byTag(byClass(item, 'tc-mp-sns-row')[0], 'a');
  assert.deepEqual(links.map((a) => a.getAttribute('data-sns')), ['x', 'instagram', 'tiktok']);
  const tt = links.find((a) => a.getAttribute('data-sns') === 'tiktok');
  assert.ok(String(tt.innerHTML).includes('fill="#111111"'), 'dark note body');
  assert.equal(String(tt.innerHTML).includes('#FFFFFF'), false, 'white note gone (was invisible on white)');
  assert.ok(String(tt.innerHTML).includes('#25F4EE') && String(tt.innerHTML).includes('#FE2C55'), 'neon accents kept');
  // 팀 공식 TikTok 버튼(검정 배경)은 기존 흰 음표 그대로
  const teamTt = byClass(overlay, 'tc-sns-btn--tiktok')[0];
  assert.ok(teamTt && String(teamTt.innerHTML).includes('#FFFFFF'), 'team button keeps white note on black');
  // 팀 공식 X·IG·YouTube·TikTok 4개 유지
  assert.deepEqual(byClass(byClass(overlay, 'tc-sns')[0], 'tc-sns-btn').map((b) => b.getAttribute('data-sns')),
    ['x', 'instagram', 'youtube', 'tiktok']);
});

test('모달: FLORERISA — 팀 공식 IG · TikTok not_found → 아이콘 숨김, X·YouTube 유지 · 텍스트 버튼에도 없음', async () => {
  const { overlay } = await openModal('ja', 'FLORERISA');
  const sns = byClass(overlay, 'tc-sns')[0];
  assert.ok(sns, 'tc-sns row');
  assert.deepEqual(byClass(sns, 'tc-sns-btn').map((b) => b.getAttribute('data-sns')), ['x', 'youtube']);
  assert.equal(byClass(overlay, 'tc-link--instagram').length, 0, 'no IG text link');
  assert.equal(byClass(overlay, 'tc-link--tiktok').length, 0, 'no TikTok text link');
  assert.equal(byTag(sns, 'a').some((a) => /florerisa_idol|flore__risa/.test(String(a.href))), false);
});

test('모달: AISTEAL — 팀 공식 TikTok not_found → TT 아이콘만 숨김 (X·YouTube 유지)', async () => {
  const { overlay } = await openModal('ja', 'AISTEAL');
  assert.deepEqual(byClass(byClass(overlay, 'tc-sns')[0], 'tc-sns-btn').map((b) => b.getAttribute('data-sns')),
    ['x', 'youtube']);
});

test('모달: 교정된 URL(CUTIE STREET TT) · gated(W.ダブルヴィー TT) · failed/private(4×stAr5 · antares IG) 아이콘은 유지', async () => {
  const cutie = await openModal('ja', 'CUTIE STREET');
  assert.deepEqual(byClass(byClass(cutie.overlay, 'tc-sns')[0], 'tc-sns-btn').map((b) => b.getAttribute('data-sns')),
    ['x', 'instagram', 'youtube', 'tiktok']);
  const cutieTt = byClass(cutie.overlay, 'tc-sns-btn--tiktok')[0];
  assert.equal(cutieTt.href, 'https://www.tiktok.com/@cutie_street');
  const w = await openModal('ja', 'W.ダブルヴィー');
  const wKeys = byClass(byClass(w.overlay, 'tc-sns')[0], 'tc-sns-btn').map((b) => b.getAttribute('data-sns'));
  assert.ok(wKeys.includes('tiktok'), 'gated TT kept: ' + wKeys.join(','));
  const star = await openModal('ja', '4×stAr5');
  const starKeys = byClass(byClass(star.overlay, 'tc-sns')[0], 'tc-sns-btn').map((b) => b.getAttribute('data-sns'));
  assert.ok(starKeys.includes('instagram'), 'failed IG kept: ' + starKeys.join(','));
  const antares = await openModal('ja', 'antares');
  const antaresKeys = byClass(byClass(antares.overlay, 'tc-sns')[0], 'tc-sns-btn').map((b) => b.getAttribute('data-sns'));
  assert.ok(antaresKeys.includes('instagram'), 'private IG kept: ' + antaresKeys.join(','));
});

test('모달: 멤버 IG 가 failed(儚寧この · iON!) · private(佐倉ひなた)여도 아이콘은 유지된다 (not_found 만 숨김)', async () => {
  const ion = await openModal('ja', 'iON!');
  const ionItem = byClass(ion.overlay, 'tc-mp-item').find((it) => byClass(it, 'tc-mp-name')[0].textContent === '儚寧この');
  assert.ok(ionItem, '儚寧この card');
  const ionKeys = byTag(byClass(ionItem, 'tc-mp-sns-row')[0], 'a').map((a) => a.getAttribute('data-sns'));
  assert.ok(ionKeys.includes('instagram'), 'failed IG kept: ' + ionKeys.join(','));
  const f = await openModal('ja', 'ふぇありーているず！');
  const fItem = byClass(f.overlay, 'tc-mp-item').find((it) => byClass(it, 'tc-mp-name')[0].textContent === '佐倉ひなた');
  assert.ok(fItem, '佐倉ひなた card');
  const fKeys = byTag(byClass(fItem, 'tc-mp-sns-row')[0], 'a').map((a) => a.getAttribute('data-sns'));
  assert.ok(fKeys.includes('instagram'), 'private IG kept: ' + fKeys.join(','));
});

test('폴백: sns_not_found.json 404 → 숨김 없이 기존처럼 모든 아이콘이 보인다', async () => {
  const { overlay } = await openModal('ja', 'LinQ', { noSnsNotFound: true });
  const team = teamOf('LinQ');
  const items = byClass(overlay, 'tc-mp-item');
  const rana = items[team.memberProfiles.findIndex((m) => m.name === '海月らな')];
  assert.deepEqual(byTag(byClass(rana, 'tc-mp-sns-row')[0], 'a').map((a) => a.getAttribute('data-sns')),
    ['x', 'instagram', 'tiktok']);
});
