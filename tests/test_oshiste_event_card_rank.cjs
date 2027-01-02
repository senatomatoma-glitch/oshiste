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
const RANKING_HTML = read('ranking.html');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));

/*
 * 🏆 공연 카드 안(펼친 출연 1팀 카드)에도 랭킹·팔로워 배지 (2026-12-28 세나님 IMG_5478 지시)
 *  - 팀 랭킹 배지: 「팀 정보」 줄(없으면 출연 줄) 에 🏆 #순위 · 합계 → ranking.html?team=<teamKey> (JA 는 &lang=ja)
 *  - 멤버 칸: 팔로워 축약(2.4만 · 2.4万) + #순위, 데이터 없는 멤버는 숨김(0 표시 금지)
 *  - data/idol_member_followers_web.json lazy fetch + 캐시, 실패해도 카드 기본 동작 유지
 *  - 언어 전환 시 万/만 · 링크 · aria-label 동기화
 */

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}
const teamByNorm = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));
const lookup = (name) => teamByNorm.get(normName(name)) || null;

/* ---------- 미니 DOM ---------- */
function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1,
    tagName: String(tag || 'div').toUpperCase(),
    attrs: {},
    childNodes: [],
    parentNode: null,
    _text: text == null ? '' : String(text),
    _inner: null,
    href: '',
    src: '',
    alt: '',
    target: '',
    rel: '',
    loading: '',
    decoding: '',
    referrerPolicy: '',
    hidden: false,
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
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'class') node.className = v; if (k === 'href') node.href = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    addEventListener() {}, removeEventListener() {},
    querySelector(sel) { return queryAll(this, sel)[0] || null; },
    querySelectorAll(sel) { return queryAll(this, sel); },
    contains(n) { let p = n; while (p) { if (p === this) return true; p = p.parentNode; } return false; },
    closest(sel) {
      let p = this;
      while (p) { if (p.nodeType === 1 && matchCompound(p, sel)) return p; p = p.parentNode; }
      return null;
    },
    focus() {}, remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  };
  return node;
}

function matchCompound(node, part) {
  if (!node || node.nodeType !== 1) return false;
  let rest = String(part || '').trim();
  const tagM = rest.match(/^[a-zA-Z][a-zA-Z0-9-]*/);
  if (tagM) {
    if (node.tagName !== tagM[0].toUpperCase()) return false;
    rest = rest.slice(tagM[0].length);
  }
  const re = /\.([A-Za-z0-9_-]+)|\[([A-Za-z0-9_-]+)(?:="([^"]*)")?\]/g;
  let m;
  while ((m = re.exec(rest))) {
    if (m[1]) {
      if (!node.classList.contains(m[1])) return false;
    } else {
      const v = node.getAttribute(m[2]);
      if (v === null) return false;
      if (m[3] !== undefined && v !== m[3]) return false;
    }
  }
  return true;
}

function queryAll(root, sel) {
  const parts = String(sel || '').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return [];
  let scope = [root];
  let out = [];
  for (let i = 0; i < parts.length; i++) {
    const seen = new Set();
    const next = [];
    for (const s of scope) {
      (function walk(n) {
        for (const c of n.childNodes) {
          if (!c || c.nodeType !== 1) continue;
          if (matchCompound(c, parts[i]) && !seen.has(c)) { seen.add(c); next.push(c); }
          walk(c);
        }
      })(s);
    }
    scope = next;
    out = next;
  }
  return out;
}

function walk(node, out) { (out = out || []).push(node); (node.childNodes || []).forEach((c) => walk(c, out)); return out; }
function byClass(root, cls) {
  return walk(root).filter((n) => n.nodeType === 1 && String(n.className || '').split(/\s+/).includes(cls));
}

function loadApi(lang, opts) {
  const withFollowers = !(opts && opts.noFollowers);
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL
  };
  if (withFollowers) docs['data/idol_member_followers_web.json'] = FOLLOWERS;
  const fetchCalls = [];
  const fetchFake = (url, init) => {
    fetchCalls.push({ url, init: init || {} });
    const base = String(url).split('?')[0];
    if (!Object.prototype.hasOwnProperty.call(docs, base)) {
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) });
    }
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(docs[base]) });
  };
  const docEl = makeNode('html');
  docEl.setAttribute('data-lang', lang || 'ko');
  const body = makeNode('body');
  docEl.appendChild(body);
  const document = {
    documentElement: docEl, body, readyState: 'complete',
    createElement(tag) { return makeNode(tag); },
    getElementById() { return null; },
    querySelector(sel) { return queryAll(docEl, sel)[0] || null; },
    querySelectorAll(sel) { return queryAll(docEl, sel); },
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
  return { api: ctx.window.OshisteTeamCard, document, docEl, body, fetchCalls };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 30; i++) await flush(); }

/* 펼친 공연 카드(출연 1팀 + 팀 정보 줄) */
function buildCard(teamName, label) {
  const card = makeNode('article');
  card.className = 'ticket open';
  const info = makeNode('div');
  info.className = 'event-info';
  const row = makeNode('div'); row.className = 'ei-row';
  const key = makeNode('span'); key.className = 'ei-key';
  key.setAttribute('data-ko', label || '출연'); key.setAttribute('data-ja', '出演'); key.textContent = label || '출연';
  const val = makeNode('div'); val.className = 'ei-val';
  const chip = makeNode('button'); chip.className = 'act-chip team-link';
  chip.setAttribute('data-team', teamName); chip.textContent = teamName;
  val.appendChild(chip);
  row.appendChild(key); row.appendChild(val);
  const row2 = makeNode('div'); row2.className = 'ei-row';
  const key2 = makeNode('span'); key2.className = 'ei-key';
  key2.setAttribute('data-ko', '팀 정보'); key2.setAttribute('data-ja', 'チーム情報'); key2.textContent = '팀 정보';
  const val2 = makeNode('div'); val2.className = 'ei-val';
  const genre = makeNode('span'); genre.className = 'act-chip team-chip'; genre.textContent = '地下';
  val2.appendChild(genre);
  row2.appendChild(key2); row2.appendChild(val2);
  info.appendChild(row); info.appendChild(row2);
  card.appendChild(info);
  return { card, info, row, val, row2, val2, chip };
}

function memberItem(card, name) {
  return byClass(card, 'solo-member').find((it) => it.getAttribute('data-m-name') === name) || null;
}

/* ---------- 정적 확인 ---------- */

test('team-card.js/css: 공연 카드 랭킹·팔로워 배지 클래스와 버전이 템플릿·페이지와 같다', () => {
  for (const needle of ['solo-rank-badge', 'solo-rank-text', 'solo-rank-partial', 'solo-member-followers',
    'solo-member-followers-n', 'solo-member-followers-r', 'applySoloRankBadge', 'applySoloFollowerBadges',
    'makeSoloRankBadge', 'makeSoloMemberFollowerBadge', 'refreshSoloRankBadges', 'data-solo-rank',
    'data-solo-followers', 'data-m-name', 'data-m-ko', 'data-m-x', 'soloInfoRow']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  for (const sel of ['.solo-rank-badge', '.solo-rank-partial', '.solo-member-followers',
    '.solo-member-followers-n', '.solo-member-followers-r']) {
    assert.ok(CSS.includes(sel), 'team-card.css :: ' + sel);
  }
  const jsTpl = (TPL.match(/assets\/team-card\.js\?v=([\w-]+)/) || [])[1];
  const jsPage = (PAGE.match(/assets\/team-card\.js\?v=([\w-]+)/) || [])[1];
  const cssTpl = (TPL.match(/assets\/team-card\.css\?v=([\w-]+)/) || [])[1];
  const cssPage = (PAGE.match(/assets\/team-card\.css\?v=([\w-]+)/) || [])[1];
  assert.ok(jsTpl && jsTpl === jsPage && jsTpl >= '20261228b', `js ${jsTpl} / ${jsPage}`);
  assert.ok(cssTpl && cssTpl === cssPage && cssTpl >= '20261228b', `css ${cssTpl} / ${cssPage}`);
  assert.ok(RANKING_HTML.includes('assets/team-card.js?v=' + jsTpl), 'ranking.html js version');
  assert.ok(RANKING_HTML.includes('assets/team-card.css?v=' + cssTpl), 'ranking.html css version');
});

/* ---------- KO: びっくえんじぇる ---------- */

test('KO 공연 카드(びっくえんじぇる): 팀 정보 줄에 🏆 #145 · 8.2만 · 멤버 7명 모두 팔로워 배지', async () => {
  const team = lookup('びっくえんじぇる');
  assert.ok(team && team.memberProfiles.length === 7, 'team fixture');
  const rank = FOLLOWERS.teams.find((t) => normName(t.name) === normName('びっくえんじぇる'));
  // 2026-12-30 유키 #114119 랭킹 갱신: 123위·81,597 → 128위·81,626
  //  → 2026-12-30 #114357 二宮和也(artist·랭킹 제외) 제거로 127위
  assert.ok(rank && rank.rank === 145 && rank.followersSum === 81626, 'team rank fixture');  // 2027-01-03 숨은 대어 배치2 68명 편입으로 134→145
  const members = FOLLOWERS.members.filter((m) => m.teamKey === rank.teamKey);
  assert.equal(members.length, 7);

  const { api, body, fetchCalls } = loadApi('ko');
  const c = buildCard('びっくえんじぇる');
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();

  const call = fetchCalls.find((x) => String(x.url).split('?')[0] === 'data/idol_member_followers_web.json');
  assert.ok(call, 'followers lazily fetched');
  assert.equal(call.init.cache, 'no-cache');

  // 팀 랭킹 배지 — 「팀 정보」 줄 안
  const badges = byClass(c.val2, 'solo-rank-badge');
  assert.equal(badges.length, 1, 'one team rank badge in 팀 정보 row');
  const badge = badges[0];
  assert.ok(badge.textContent.includes('🏆'), badge.textContent);
  assert.ok(badge.textContent.includes('#145'), badge.textContent);
  assert.ok(badge.textContent.includes('8.2만'), badge.textContent);
  assert.equal(badge.href, 'ranking.html?team=' + encodeURIComponent(rank.teamKey));
  assert.ok(badge.getAttribute('aria-label').includes('그룹 팔로워 랭킹 145위'));
  assert.equal(byClass(badge, 'solo-rank-partial').length, 0, 'full team has no 일부');

  // 멤버 그리드 — 7명 전원 팔로워 배지
  const block = c.val.querySelector('.solo-members');
  assert.ok(block, 'solo-members block');
  const items = byClass(block, 'solo-member');
  assert.equal(items.length, 7);
  const fb = byClass(block, 'solo-member-followers');
  assert.equal(fb.length, 7, 'all 7 members have follower badges');
  const top = members.slice().sort((a, b) => b.followers - a.followers)[0];
  const topItem = memberItem(c.card, top.name);
  assert.ok(topItem, 'top member item');
  const topBadge = topItem.querySelector('.solo-member-followers');
  assert.ok(topBadge, 'top member badge');
  assert.equal(topBadge.getAttribute('data-rank'), String(top.rank));
  assert.ok(topBadge.textContent.includes('2.4만'), topBadge.textContent);
  assert.ok(topBadge.textContent.includes('#' + top.rank), topBadge.textContent);
  assert.ok(topBadge.getAttribute('aria-label').includes('팔로워 23,505명'));
  // 배지는 이름 아래·𝕏 버튼 위
  const kids = topItem.childNodes.map((n) => n.className);
  assert.ok(kids.indexOf('solo-member-followers') >= 0 && kids.indexOf('solo-member-x') > kids.indexOf('solo-member-followers'));
  // 두 번 불러도 중복 배지 없음
  api._solo.applyRank(c.card); api._solo.applyFollowers(c.card);
  assert.equal(byClass(c.val2, 'solo-rank-badge').length, 1);
  assert.equal(byClass(c.val, 'solo-member-followers').length, 7);
});

/* ---------- JA: 万 표기 · &lang=ja ---------- */

test('JA 공연 카드: 8.2万 표기 · 랭킹 링크에 &lang=ja · 멤버 2.4万', async () => {
  const { api, body } = loadApi('ja');
  const c = buildCard('びっくえんじぇる');
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();
  const badge = byClass(c.val2, 'solo-rank-badge')[0];
  assert.ok(badge, 'rank badge');
  assert.ok(badge.textContent.includes('8.2万'), badge.textContent);
  assert.equal(badge.href, 'ranking.html?team=' + encodeURIComponent('びっくえんじぇる') + '&lang=ja');
  assert.ok(badge.getAttribute('aria-label').includes('グループフォロワーランキング 145位'));
  const top = FOLLOWERS.members.filter((m) => m.teamKey === 'びっくえんじぇる').sort((a, b) => b.followers - a.followers)[0];
  const topBadge = memberItem(c.card, top.name).querySelector('.solo-member-followers');
  assert.ok(topBadge.textContent.includes('2.4万'), topBadge.textContent);
  // 2026-12-28 T-400 신규 306명 병합으로 427位 → 431位 → 2026-12-29 라운드6 ≠ME 菅波 美玲 제거로 430位
  //  → 2026-12-29 라운드7 島村嬉唄(きゅるりんってしてみて · 75位) 탈퇴 제거로 429位
  //  → 2026-12-30 유키 #114119 랭킹 갱신(7,002명)으로 大橋ミチ子 23,505명 그대로 · 전체 457位
  //  → 2026-12-30 #114357 二宮和也 제거로 전체 456位
  //  → 2027-01-01 松山あおい 랭킹 진입(407위)으로 전체 453→454位
  assert.ok(topBadge.getAttribute('aria-label').includes('フォロワー 23,505人・全体 508位'));  // 2027-01-03 숨은 대어 배치2 68명 편입으로 478→508
  // JA 배지에 한글 없음
  const rankText = byClass(badge, 'solo-rank-text')[0].textContent;
  assert.equal(/[\uac00-\ud7a3]/.test(rankText), false, rankText);
});

/* ---------- 언어 전환 ---------- */

test('언어 전환: 배지 숫자(万/만)·링크·aria 가 data-lang 에 맞춰 바뀐다', async () => {
  const { api, body, docEl } = loadApi('ko');
  const c = buildCard('びっくえんじぇる');
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();
  const badge = byClass(c.val2, 'solo-rank-badge')[0];
  assert.ok(badge.textContent.includes('8.2만'));
  docEl.setAttribute('data-lang', 'ja');
  api._solo.refreshBadges();
  assert.ok(badge.textContent.includes('8.2万'), badge.textContent);
  assert.ok(badge.href.endsWith('&lang=ja'), badge.href);
  const top = FOLLOWERS.members.filter((m) => m.teamKey === 'びっくえんじぇる').sort((a, b) => b.followers - a.followers)[0];
  const fb = memberItem(c.card, top.name).querySelector('.solo-member-followers');
  assert.ok(fb.textContent.includes('2.4万'), fb.textContent);
  docEl.setAttribute('data-lang', 'ko');
  api._solo.refreshBadges();
  assert.ok(badge.textContent.includes('8.2만'), badge.textContent);
  assert.equal(badge.href.includes('lang=ja'), false, badge.href);
  assert.ok(fb.textContent.includes('2.4만'), fb.textContent);
});

/* ---------- 팔로워 미확인 멤버는 숨김 · 랭킹 없는 팀 ---------- */

test('팔로워가 확인되지 않은 멤버는 배지를 숨긴다 (FES☆TIVE 9명 중 1명)', async () => {
  const team = lookup('FES☆TIVE');
  assert.ok(team && team.memberProfiles.length === 9);
  const { api, body } = loadApi('ko');
  const c = buildCard('FES☆TIVE');
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();
  const items = byClass(c.card, 'solo-member');
  assert.equal(items.length, 9);
  assert.equal(byClass(c.card, 'solo-member-followers').length, 8, '8 of 9 have badges');
  const hidden = memberItem(c.card, '七瀬あい');
  assert.ok(hidden, 'uncovered member item');
  assert.equal(hidden.querySelector('.solo-member-followers'), null, 'no badge for uncovered member');
  // 팔로워 값이 확인된 배지만 — null·0 을 숫자 배지로 표시하지 않는다
  for (const b of byClass(c.card, 'solo-member-followers')) {
    const f = Number(b.getAttribute('data-followers'));
    assert.ok(Number.isFinite(f) && f > 0, 'followers ' + b.getAttribute('data-followers'));
    assert.ok(b.textContent.includes('#' + b.getAttribute('data-rank')), b.textContent);
  }
  assert.ok(byClass(c.val2, 'solo-rank-badge').length === 1, 'team badge still shown');
});

test('랭킹에 없는 팀은 팀 랭킹 배지·멤버 배지 없이 멤버 그리드만 보인다', async () => {
  // 2027-01-02 유키 X 병합으로 狂鳴-ｷｮｳﾒｲ 가 랭킹에 들어가 랭킹 밖 4인 팀 Lyrical Pop Paradox 로 검증한다.
  const name = 'Straight Angeli';
  const team = lookup(name);
  assert.ok(team && team.memberProfiles.length === 4, 'fixture ' + name);
  const { api, body } = loadApi('ko');
  const c = buildCard(name);
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();
  assert.equal(byClass(c.card, 'solo-member').length, 4);
  assert.equal(byClass(c.card, 'solo-rank-badge').length, 0);
  assert.equal(byClass(c.card, 'solo-member-followers').length, 0);
});

test('랭킹 데이터 로드 실패(404)해도 멤버 그리드는 그대로 뜬다', async () => {
  const { api, body, fetchCalls } = loadApi('ko', { noFollowers: true });
  const c = buildCard('びっくえんじぇる');
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();
  assert.ok(fetchCalls.some((x) => String(x.url).split('?')[0] === 'data/idol_member_followers_web.json'), 'fetch attempted');
  assert.equal(byClass(c.card, 'solo-member').length, 7);
  assert.equal(byClass(c.card, 'solo-rank-badge').length, 0);
  assert.equal(byClass(c.card, 'solo-member-followers').length, 0);
});

/* ---------- 합동 공연(2팀 이상)은 배지 없음 ---------- */

test('합동 2팀 카드에는 단독 전용 배지를 붙이지 않는다', async () => {
  const { api, body } = loadApi('ko');
  const c = buildCard('びっくえんじぇる');
  // 합동 카드처럼 team-link 칩을 하나 더 붙인다
  const chip2 = makeNode('button'); chip2.className = 'act-chip team-link';
  chip2.setAttribute('data-team', 'UtaGe!'); chip2.textContent = 'UtaGe!';
  c.val.appendChild(chip2);
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();
  assert.equal(byClass(c.card, 'solo-members').length, 0);
  assert.equal(byClass(c.card, 'solo-rank-badge').length, 0);
  assert.equal(byClass(c.card, 'solo-member-followers').length, 0);
});

/* ---------- 실제 페이지: まんぷく祭 카드가 단독 びっくえんじぇる 카드다 ---------- */

test('idol-stay.html: まんぷく祭(portal-idol-2a005de762) 카드는 출연 1팀 びっくえんじぇる + 팀 정보 줄을 가진다', (t) => {
  const m = PAGE.match(/<article class="ticket[^"]*"[^>]*data-id="portal-idol-2a005de762"[\s\S]*?<\/article>/);
  if (!m) {
    // 2026-12-28 단발 공연 まんぷく祭 — 자정 롤오버로 공개 페이지에서 빠지면 검사할 카드가 없다
    t.skip('event rolled over (ended)');
    return;
  }
  const html = m[0];
  assert.equal((html.match(/class="act-chip team-link"/g) || []).length, 1, 'single team chip');
  assert.ok(html.includes('data-team="びっくえんじぇる"'));
  assert.ok(html.includes('data-ko="팀 정보" data-ja="チーム情報"'));
  assert.ok(html.includes('assets/team-card.js?v=20270102e') || PAGE.includes('assets/team-card.js?v=20270102e'));
});
