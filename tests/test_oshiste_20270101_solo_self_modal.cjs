/* -*- coding: utf-8 -*-
 * 🧍 오시스테 1인 솔로 본인 팀(멤버명 == 팀명) 모달 — 중복 「👥 メンバー 1人」 박스 접기
 *    (2027-01-01 세나님 IMG_5640 `松山あおい`)
 *
 *  - 1인 팀(memberCount === 1 · memberProfiles 1명)이면서 멤버명이 팀명과 같은 팀은
 *    헤더(프사·이름)와 똑같은 「👥 メンバー 1人」 박스(사진·이름)를 반복하지 않는다.
 *  - 헤더에 없는 정보 — 멤버 순위 뱃지(X · IG · TT)와 팀 공식 SNS 아이콘에 없는 개인 SNS 링크 — 는
 *    `.tc-solo-extra` 한 줄로 남긴다(생략하지 않는다). 팀 아이콘에 이미 있는 같은 URL 은 반복하지 않는다.
 *  - 2명 이상 그룹 · 1인 팀이지만 멤버명 ≠ 팀명(ミライスカート* · AMLS) · 초등학생 보호는 기존 그대로.
 */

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



/* ---------- 1. 데이터: 松山あおい 프로필 보강 · 실측 반영 ---------- */

const PROFILES = JSON.parse(read('data/idol_team_profiles.json'));
const profOf = (name) => PROFILES.teams.find((t) => t.name === name);
const SNS_TOTALS = JSON.parse(read('data/idol_sns_totals.json'));

test('데이터: 松山あおい bioJa 보강 — 일본어 2~3문장 · 한글 0자 · 근거 3곳 · 개인 SNS 3종', () => {
  const p = profOf('松山あおい');
  assert.ok(p, 'profile');
  const bio = p.bioJa;
  assert.equal(/[\uac00-\ud7a3]/.test(bio), false, 'bioJa 한글 0자');
  assert.ok(bio.startsWith('松山あおいは東京都を拠点に活動するソロアイドル。'), bio);
  for (const needle of ['クリエイティブうたのおねえさん', '限界アニメ松山あおい物語', "pop'n music", 'GITADORA']) {
    assert.ok(bio.includes(needle), 'bioJa :: ' + needle);
  }
  assert.ok((bio.match(/。/g) || []).length >= 2 && (bio.match(/。/g) || []).length <= 3, '2~3문장');
  for (const u of ['https://idolwatch.jp/group/96979', 'https://aoi-15days.com/', 'https://lit.link/matsuyamaaoi']) {
    assert.ok(p.evidence.includes(u), 'evidence :: ' + u);
  }
  const mp = p.memberProfiles[0];
  assert.equal(mp.xUrl, 'https://x.com/aoi_15candy');
  assert.equal(mp.instagramUrl, 'https://www.instagram.com/aoi_oix2/');
  assert.equal(mp.tiktokUrl, 'https://www.tiktok.com/@aoi_15candy');
  // idol_teams.json (사이트가 읽는 팀 DB) 미러도 같다
  const t = teamOf('松山あおい');
  assert.equal(t.bioJa, bio);
  assert.equal(t.memberProfiles[0].xUrl, mp.xUrl);
});

test('데이터: 松山あおい 실측 반영 — X 26,506 · IG 63,898 · TT 238,672 · YT 75,400 → 합계 404,476 (SNS 합계 랭킹 진입)', () => {
  const m = FOLLOWERS.members.find((x) => x.handle === 'aoi_15candy');
  assert.ok(m, 'member in idol_member_followers');
  assert.equal(m.followers, 26506);
  assert.equal(m.name, '松山あおい');
  const mt = FOLLOWERS.teams.find((x) => x.name === '松山あおい');
  assert.ok(mt, 'team in followers');
  assert.equal(mt.followersSum, 26506);
  assert.equal(mt.partial, false);
  const st = SNS_TOTALS.teams.find((x) => x.name === '松山あおい');
  assert.ok(st, 'team in idol_sns_totals');
  assert.equal(st.x, 26506);
  assert.equal(st.youtube, 75400);
  assert.equal(st.instagram, 63898);
  // SNS 합계 랭킹 행은 2027-01-02 싱크의 TikTok 실측 캐시 갱신(238,672 → 238,636)을 반영
  assert.equal(st.tiktok, 238636);
  assert.equal(st.total, 404440);
  assert.equal(st.badge, 'X+YT+IG+TT');
  const rec = memberSnsRec('aoi_15candy');
  assert.ok(rec, 'member in idol_member_sns');
  assert.equal(rec.x, 26506);
  assert.equal(rec.instagram, 63927);  // 2027-01-02 미유 신규 IG 재실측(63,898 → 63,927)
  assert.equal(rec.tiktok, 238672);
  // 2027-01-02 Phase 3 — 웹 사본은 유도 필드(badge·total·platforms·uncollected)를 뺐다(프런트가 값에서 직접 계산).
  assert.equal(rec.badge, undefined, '웹 사본엔 badge 없음');
  assert.ok(rec.x > 0 && rec.instagram > 0 && rec.tiktok > 0, 'X+IG+TT 모두 실측');
  // 랭킹 순서 = followers rank 순
  assert.equal(rec.rank, FOLLOWERS.members.find((x) => x.handle === 'aoi_15candy').rank);
});

/* ---------- 2. 정적: 규칙이 team-card.js · css · 문서에 있다 ---------- */

test('team-card.js · css: soloSelfMember · soloSelfExtra · .tc-solo-extra 규칙', () => {
  for (const needle of ['function soloSelfMember', 'function soloSelfExtra', 'data-solo-self', 'snsUrlKey']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  assert.ok(CSS.includes('.tc-solo-extra {'), 'css .tc-solo-extra');
  assert.ok(CSS.includes('.tc-solo-extra .tc-mp-ranks {'), 'css row of ranks');
});

/* ---------- 3. 렌더: 松山あおい(솔로 본인 팀) ---------- */

function badgePlats(root) {
  return byClass(root, 'tc-mp-rank').map((p) => p.getAttribute('data-plat'));
}

test('모달(JA) 松山あおい: 중복 「メンバー 1人」 박스 없음 · 순위 뱃지 X/IG/TT 보존 · 팀 아이콘과 같은 개인 SNS 는 반복하지 않음', async () => {
  const team = teamOf('松山あおい');
  assert.equal(team.memberProfiles.length, 1);
  assert.equal(team.memberProfiles[0].name, team.name, '멤버명 == 팀명');
  const { overlay } = await openModal('ja', '松山あおい');
  assert.equal(byClass(overlay, 'tc-member-profiles').length, 0, 'no member box');
  assert.equal(byClass(overlay, 'tc-mp-head').length, 0, 'no 「メンバー 1人」 head');
  assert.equal(byClass(overlay, 'tc-mp-grid').length, 0, 'no duplicated photo grid');
  assert.equal(byClass(overlay, 'tc-mp-name').length, 0, 'no duplicated member name');
  const extra = byClass(overlay, 'tc-solo-extra');
  assert.equal(extra.length, 1, 'solo extra strip');
  assert.equal(extra[0].getAttribute('data-solo-self'), '1');
  // 순위 뱃지 3개 — 데이터에서 다시 계산한 경쟁 순위와 일치
  assert.deepEqual(badgePlats(extra[0]), ['x', 'instagram', 'tiktok']);
  const pills = byClass(extra[0], 'tc-mp-rank');
  assert.equal(Number(pills[0].getAttribute('data-rank')), RANKS.x.get('aoi_15candy'));
  assert.equal(Number(pills[1].getAttribute('data-rank')), RANKS.instagram.get('aoi_15candy'));
  assert.equal(Number(pills[2].getAttribute('data-rank')), RANKS.tiktok.get('aoi_15candy'));
  // 개인 SNS 링크 3종은 모두 팀 공식 아이콘 줄과 같은 URL → 반복하지 않는다
  assert.equal(byClass(extra[0], 'tc-mp-sns').length, 0, 'no duplicated member SNS icons');
  const teamIcons = byClass(overlay, 'tc-sns')[0];
  assert.deepEqual(byTag(teamIcons, 'a').map((a) => a.getAttribute('data-sns')), ['x', 'instagram', 'youtube', 'tiktok']);
  // 소개글 = 새 bioJa
  assert.equal(byClass(overlay, 'tc-bio')[0].textContent, profOf('松山あおい').bioJa);
});

test('모달(KO) 松山あおい: 순위 뱃지 KO 표기(만) · 중복 박스 없음', async () => {
  const { overlay } = await openModal('ko', '松山あおい');
  assert.equal(byClass(overlay, 'tc-member-profiles').length, 0);
  const extra = byClass(overlay, 'tc-solo-extra')[0];
  assert.ok(extra, 'solo extra');
  const pills = byClass(extra, 'tc-mp-rank');
  assert.equal(pills.length, 3);
  assert.ok(pills[0].textContent.includes('만'), pills[0].textContent);
  assert.ok(pills[0].textContent.includes('#' + RANKS.x.get('aoi_15candy')), pills[0].textContent);
});

/* ---------- 4. 렌더: 개인 SNS 링크가 팀 아이콘에 없으면 남긴다 ---------- */

test('모달 折原伊桜(솔로 본인 팀 · 개인 X 가 팀 공식 X 와 다름): 박스 없음 · 순위 뱃지 + 개인 X 아이콘 보존', async () => {
  const team = teamOf('折原伊桜');
  assert.equal(team.memberProfiles[0].name, team.name);
  const personalX = team.memberProfiles[0].xUrl;
  assert.ok(personalX, 'fixture personal X');
  const { overlay } = await openModal('ja', '折原伊桜');
  assert.equal(byClass(overlay, 'tc-member-profiles').length, 0, 'no member box');
  const extra = byClass(overlay, 'tc-solo-extra')[0];
  assert.ok(extra, 'solo extra');
  const sns = byClass(extra, 'tc-mp-sns');
  assert.equal(sns.length, 1, 'only the personal X not shown among team icons');
  assert.equal(sns[0].href, personalX);
  const teamIconHrefs = byTag(byClass(overlay, 'tc-sns')[0], 'a').map((a) => a.href);
  assert.equal(teamIconHrefs.includes(personalX), false, 'team icons do not include personal X');
});

/* ---------- 5. 렌더: 남길 정보가 없으면 strip 자체가 없다 ---------- */

test('모달 ももにゃん(솔로 본인 팀 · 순위·개인 SNS 없음): 박스도 strip 도 없음 — 개인 정보만 사라지지 않음', async () => {
  const { overlay } = await openModal('ja', 'ももにゃん');
  assert.equal(byClass(overlay, 'tc-member-profiles').length, 0, 'no member box');
  assert.equal(byClass(overlay, 'tc-solo-extra').length, 0, 'no empty strip');
  assert.ok(byClass(overlay, 'tc-bio')[0].textContent.includes('ソロアイドル'));
  assert.ok(byClass(overlay, 'tc-sns')[0], 'team SNS icons remain');
});

/* ---------- 6. 비회귀: 1인 팀 멤버명 != 팀명 · 2명 이상 그룹은 기존 그대로 ---------- */

test('모달 ミライスカート*(1인 · 멤버명 != 팀명): 「メンバー 1人」 박스 유지 · 개인 프로필 사진·이름 그대로', async () => {
  const team = teamOf('ミライスカート*');
  assert.equal(team.memberProfiles.length, 1);
  assert.notEqual(team.memberProfiles[0].name, team.name);
  const { overlay } = await openModal('ja', 'ミライスカート*');
  assert.equal(byClass(overlay, 'tc-member-profiles').length, 1, 'member box kept');
  assert.equal(byClass(overlay, 'tc-mp-grid')[0].getAttribute('data-count'), '1');
  assert.deepEqual(byClass(overlay, 'tc-mp-name').map((n) => n.textContent), [team.memberProfiles[0].name]);
  assert.equal(byClass(overlay, 'tc-solo-extra').length, 0, 'no solo strip');
});

test('모달 =LOVE(10인) · ARIStoCRAT(2인): 멤버 박스·그리드 그대로 · solo strip 없음', async () => {
  for (const name of ['=LOVE', 'ARIStoCRAT']) {
    const team = teamOf(name);
    const { overlay } = await openModal('ja', name);
    assert.equal(byClass(overlay, 'tc-member-profiles').length, 1, name + ' member box');
    assert.equal(byClass(overlay, 'tc-mp-item').length, team.memberProfiles.length, name + ' items');
    assert.equal(byClass(overlay, 'tc-solo-extra').length, 0, name + ' no solo strip');
  }
});
