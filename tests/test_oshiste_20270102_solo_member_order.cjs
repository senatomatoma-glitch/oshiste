/* 2027-01-02 — 이벤트 카드 안 멤버 미리보기 · 팀 모달 멤버 순서 공통 규칙(전수 검증).
 *
 * 규칙(세나님 IMG_5668 · "다른팀들도요"):
 *   팀 멤버를 SNS 합계(X + IG + TT, 링크 있는 플랫폼만) 내림차순.
 *   동률·미실측은 X 팔로워 많은 순 → 랭킹(작은 순) → 원래 공식 순서.
 *
 * 검증 범위:
 *   - 전체 청크(idol_stay_events_chunk_*.json) + idol-stay.html 인라인 카드의 모든 단독(1팀) 카드 팀
 *   - 모든 팀(멤버 2명 이상)의 모달 정렬 결과
 *   - セツナフロート: 饒舌せろり(223) · 夕暮あおい(252) · 凛々りりね(1.9K) → 凛々りりね → 夕暮あおい → 饒舌せろり
 */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const TEAMS_WEB = JSON.parse(read('data/idol_teams_web.json'));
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
const teamByNorm = new Map(TEAMS_WEB.teams.map((t) => [normName(t.name), t]));
const teamOf = (name) => teamByNorm.get(normName(name)) || null;

/* ---------- 독립 구현: 기대 정렬 키(규칙을 테스트 쪽에서 따로 계산) ---------- */

const MS_BY = new Map(MEMBER_SNS.members.map((m) => [String(m.handle || '').toLowerCase(), m]));
function snsUrlKey(url) {
  const s = String(url || '').trim().toLowerCase();
  if (!/^https?:\/\//.test(s)) return '';
  return s.replace(/^https?:\/\//, '').replace(/^www\./, '').replace(/[?#].*$/, '').replace(/\/+$/, '');
}
const MS_BY_IG = new Map(), MS_BY_TT = new Map();
for (const r of MEMBER_SNS.members) {
  const ig = snsUrlKey(r.instagramUrl), tt = snsUrlKey(r.tiktokUrl);
  if (ig && !MS_BY_IG.has(ig)) MS_BY_IG.set(ig, r);
  if (tt && !MS_BY_TT.has(tt)) MS_BY_TT.set(tt, r);
}
function findMemberSnsRecord(m) {
  const h = handleOf(m.xUrl);
  if (h && MS_BY.has(h)) return MS_BY.get(h);
  const ig = snsUrlKey(m.instagramUrl);
  if (ig && MS_BY_IG.has(ig)) return MS_BY_IG.get(ig);
  const tt = snsUrlKey(m.tiktokUrl);
  if (tt && MS_BY_TT.has(tt)) return MS_BY_TT.get(tt);
  return null;
}
const F_BY_H = new Map(FOLLOWERS.members.map((m) => [String(m.handle || '').toLowerCase(), m]));
const F_BY_KEY = new Map();
for (const m of FOLLOWERS.members) {
  if (!m.teamKey) continue;
  if (m.name) F_BY_KEY.set(m.teamKey + '|' + normName(m.name), m);
  if (m.nameKo) F_BY_KEY.set(m.teamKey + '|' + normName(m.nameKo), m);
}
function handleOf(url) {
  const s = String(url || '').trim();
  const mm = s.match(/^https?:\/\/(?:www\.|mobile\.)?(?:x|twitter)\.com\/([A-Za-z0-9_]{1,30})(?:[\/?#]|$)/i);
  if (!mm) return '';
  const h = mm[1].toLowerCase();
  if (['i', 'intent', 'search', 'home', 'share'].includes(h)) return '';
  return h;
}
function findRank(m, team) {
  const h = handleOf(m.xUrl);
  if (h && F_BY_H.has(h)) return F_BY_H.get(h);
  const tk = normName(team.name);
  for (const k of [tk + '|' + normName(m.name), tk + '|' + normName(m.nameKo)]) {
    if (F_BY_KEY.has(k)) return F_BY_KEY.get(k);
  }
  return null;
}
/* team-card.js memberProfilesView 와 같은 규칙(빈 이름 제외 · restricted 시 링크 제거 · 플랫폼 URL 검증) */
function viewProfiles(team) {
  const hideAll = team.hidePhotosAndMemberX === true;
  const out = [];
  for (const m of team.memberProfiles || []) {
    if (!m || typeof m !== 'object') continue;
    const name = String(m.name || '').trim(), nameKo = String(m.nameKo || '').trim();
    if (!name && !nameKo) continue;
    const restricted = hideAll || m.excludeFromRanking === true || m.excludeFromPromotion === true;
    const x = String(m.xUrl || '').trim(), ig = String(m.instagramUrl || '').trim(), tt = String(m.tiktokUrl || '').trim();
    out.push({
      name, nameKo, restricted,
      xUrl: restricted ? '' : (/^https:\/\/(?:www\.)?(?:x|twitter)\.com\//i.test(x) ? x : ''),
      instagramUrl: restricted ? '' : (/^https:\/\/(?:www\.)?instagram\.com\//i.test(ig) ? ig : ''),
      tiktokUrl: restricted ? '' : (/^https:\/\/(?:www\.)?tiktok\.com\//i.test(tt) ? tt : '')
    });
  }
  return out;
}
function expectedTotal(m, team) {
  if (m.restricted) return null;
  const h = handleOf(m.xUrl);
  const rec = findMemberSnsRecord(m);
  let sum = 0, any = false;
  if (rec) {
    if (h && String(rec.handle || '').toLowerCase() === h) {
      const xv = Number(rec.x); if (Number.isFinite(xv) && xv > 0) { sum += xv; any = true; }
    }
    // 2027-01-02 세나님 IMG_5671·5672 — memberProfiles 에 URL 이 없어도 레코드 실측값(>0)을 합계에 넣는다.
    { const iv = Number(rec.instagram); if (Number.isFinite(iv) && iv > 0) { sum += iv; any = true; } }
    { const tv = Number(rec.tiktok); if (Number.isFinite(tv) && tv > 0) { sum += tv; any = true; } }
  }
  if (any) return sum;
  const mr = findRank(m, team);
  if (mr && mr.followers !== null && mr.followers !== undefined) {
    const fv = Number(mr.followers);
    if (Number.isFinite(fv) && fv > 0) return fv;
  }
  return null;
}
function xKey(m, team) {
  if (m.restricted) return null;
  const mr = findRank(m, team);
  if (!mr) return null;
  const f = Number(mr.followers), r = Number(mr.rank);
  const hasF = mr.followers !== null && mr.followers !== undefined && Number.isFinite(f) && f > 0;
  const hasR = mr.rank !== null && mr.rank !== undefined && Number.isFinite(r) && r > 0;
  if (!hasF && !hasR) return null;
  return { followers: hasF ? f : -1, rank: hasR ? r : 9007199254740991 };
}
/* a 가 b 보다 앞서야 하면 > 0, 같으면 0 */
function cmpKeys(a, b) {
  const an = a.total === null, bn = b.total === null;
  if (an !== bn) return an ? -1 : 1;
  if (!an && a.total !== b.total) return a.total > b.total ? 1 : -1;
  if (a.x && b.x) {
    if (a.x.followers !== b.x.followers) return a.x.followers > b.x.followers ? 1 : -1;
    if (a.x.rank !== b.x.rank) return a.x.rank < b.x.rank ? 1 : -1;
  } else if (a.x) return 1;
  else if (b.x) return -1;
  return a.i < b.i ? 1 : (a.i > b.i ? -1 : 0);
}
function assertSortedNames(names, team, label) {
  const view = viewProfiles(team);
  assert.equal(names.length, view.length, `${label}: 멤버 수`);
  assert.deepEqual(names.slice().sort(), view.map((m) => m.name).sort(), `${label}: 멤버 구성`);
  const idxByName = new Map();
  view.forEach((m, i) => { if (!idxByName.has(m.name)) idxByName.set(m.name, i); });
  const keys = names.map((n) => {
    const m = view[idxByName.get(n)];
    return { total: expectedTotal(m, team), x: xKey(m, team), i: idxByName.get(n), name: n };
  });
  for (let k = 0; k + 1 < keys.length; k++) {
    const a = keys[k], b = keys[k + 1];
    assert.ok(cmpKeys(a, b) >= 0,
      `${label}: 순서 위반 — ${a.name}(total ${a.total}, x ${JSON.stringify(a.x)}) 가 ${b.name}(total ${b.total}, x ${JSON.stringify(b.x)}) 보다 뒤여야 함`);
  }
}

/* ---------- 미니 DOM (team-card.js 단독 카드 렌더·재정렬용) ---------- */

function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1, tagName: String(tag || 'div').toUpperCase(), id: '', hidden: false, attrs: {}, dataset: {}, style: {},
    childNodes: [], parentNode: null, _text: text == null ? '' : String(text), _inner: null, href: '', src: '', alt: '',
    target: '', rel: '', loading: '', decoding: '', referrerPolicy: '', offsetWidth: 0,
    classList: {
      add(c) { classes.add(c); }, remove(c) { classes.delete(c); }, contains(c) { return classes.has(c); },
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
    insertBefore(child, ref) { child.parentNode = this; const i = this.childNodes.indexOf(ref); if (i < 0) this.childNodes.push(child); else this.childNodes.splice(i, 0, child); return child; },
    removeChild(child) { const i = this.childNodes.indexOf(child); if (i >= 0) this.childNodes.splice(i, 1); return child; },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'class') node.className = v; if (k === 'href') node.href = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    addEventListener() {}, removeEventListener() {},
    querySelector(sel) { return queryAll(this, sel)[0] || null; },
    querySelectorAll(sel) { return queryAll(this, sel); },
    contains(n) { let p = n; while (p) { if (p === this) return true; p = p.parentNode; } return false; },
    closest(sel) { let p = this; while (p) { if (p.nodeType === 1 && matchCompound(p, sel)) return p; p = p.parentNode; } return null; },
    focus() {}, remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  };
  return node;
}
function matchCompound(node, part) {
  if (!node || node.nodeType !== 1) return false;
  let rest = String(part || '').trim();
  const tagM = rest.match(/^[a-zA-Z][a-zA-Z0-9-]*/);
  if (tagM) { if (node.tagName !== tagM[0].toUpperCase()) return false; rest = rest.slice(tagM[0].length); }
  const re = /\.([A-Za-z0-9_-]+)|\[([A-Za-z0-9_-]+)(?:="([^"]*)")?\]/g;
  let m;
  while ((m = re.exec(rest))) {
    if (m[1]) { if (!node.classList.contains(m[1])) return false; }
    else {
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
  let scope = [root], out = [];
  for (let i = 0; i < parts.length; i++) {
    const seen = new Set(); const next = [];
    for (const s of scope) {
      (function walk(n) {
        for (const c of n.childNodes) {
          if (!c || c.nodeType !== 1) continue;
          if (matchCompound(c, parts[i]) && !seen.has(c)) { seen.add(c); next.push(c); }
          walk(c);
        }
      })(s);
    }
    scope = next; out = next;
  }
  return out;
}
function walk(node, out) { (out = out || []).push(node); (node.childNodes || []).forEach((c) => walk(c, out)); return out; }
function byClass(root, cls) { return walk(root).filter((n) => n.nodeType === 1 && String(n.className || '').split(/\s+/).includes(cls)); }

function loadApi(lang, opts) {
  const o = opts || {};
  const fetchCalls = [];
  const pending = {};
  const docs = {
    'data/idol_teams_web.json': TEAMS_WEB,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL,
    'data/sns_not_found.json': SNS_NOT_FOUND,
    'data/idol_member_followers_web.json': FOLLOWERS,
    'data/idol_member_sns_web.json': MEMBER_SNS
  };
  const deferred = new Set(o.deferred || []);
  const fetchFake = (url, init) => {
    fetchCalls.push({ url: String(url), init: init || {} });
    const base = String(url).split('?')[0];
    if (!Object.prototype.hasOwnProperty.call(docs, base)) {
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) });
    }
    const doc = docs[base];
    if (deferred.has(base)) {
      return new Promise((resolve) => {
        (pending[base] = pending[base] || []).push(() => resolve({ ok: true, status: 200, json: () => Promise.resolve(doc) }));
      });
    }
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(doc) });
  };
  const docEl = makeNode('html'); docEl.setAttribute('data-lang', lang || 'ko');
  const body = makeNode('body'); docEl.appendChild(body);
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
    localStorage: { getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; }, setItem(k, v) { store[k] = String(v); }, removeItem(k) { delete store[k]; } },
    fetch: fetchFake, setTimeout() { return 1; }, clearTimeout() {},
    MutationObserver: function () { this.observe = () => {}; },
    CustomEvent: function (type, o2) { this.type = type; this.detail = o2 && o2.detail; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  assert.ok(ctx.window.OshisteTeamCard, 'OshisteTeamCard exposed');
  return {
    api: ctx.window.OshisteTeamCard, body, document, docEl, fetchCalls,
    resolve(base) { const list = pending[base] || []; delete pending[base]; list.forEach((fn) => fn()); }
  };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 25; i++) await flush(); }

function buildCard(teamName) {
  const card = makeNode('article'); card.className = 'ticket open';
  const info = makeNode('div'); info.className = 'event-info';
  const row = makeNode('div'); row.className = 'ei-row';
  const key = makeNode('span'); key.className = 'ei-key';
  key.setAttribute('data-ko', '출연'); key.setAttribute('data-ja', '出演'); key.textContent = '출연';
  const val = makeNode('div'); val.className = 'ei-val';
  const chip = makeNode('button'); chip.className = 'act-chip team-link';
  chip.setAttribute('data-team', teamName); chip.textContent = teamName;
  val.appendChild(chip);
  row.appendChild(key); row.appendChild(val);
  const row2 = makeNode('div'); row2.className = 'ei-row';
  const key2 = makeNode('span'); key2.className = 'ei-key';
  key2.setAttribute('data-ko', '팀 정보'); key2.setAttribute('data-ja', 'チーム情報'); key2.textContent = '팀 정보';
  const val2 = makeNode('div'); val2.className = 'ei-val';
  row2.appendChild(key2); row2.appendChild(val2);
  info.appendChild(row); info.appendChild(row2); card.appendChild(info);
  return { card, val, val2 };
}
function memberNames(root) {
  return byClass(root, 'solo-member').map((n) => n.getAttribute('data-m-name'));
}

/* ---------- 1. 정적 확인 ---------- */

test('team-card.js: 단독 카드 멤버 블록도 sortMemberProfilesBySns 로 정렬 · 데이터 도착 시 재정렬 배선', () => {
  const start = TEAM_CARD.indexOf('function buildSoloMemberBlock(team)');
  assert.ok(start > 0);
  const head = TEAM_CARD.slice(start, start + 500);
  assert.ok(head.includes('list = sortMemberProfilesBySns(list, team);'), 'buildSoloMemberBlock 정렬 호출');
  for (const needle of ['function resortSoloMemberBlocks', 'function ensureSoloMemberSnsLoaded', 'resort: resortSoloMemberBlocks',
    'function memberXFallbackKey', 'ensureSoloMemberSnsLoaded();', 'resortSoloMemberBlocks();']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  // 공통 정렬 함수(모달·이벤트 카드 같은 기준)
  assert.ok(TEAM_CARD.includes('var an = a.total === null, bn = b.total === null;'));
  // 데이터 도착 시 다시 정렬하는 호출이 renderSoloForOpenCard 경로에 있다
  const rs = TEAM_CARD.indexOf('function renderSoloForOpenCard(card)');
  const re = TEAM_CARD.slice(rs, rs + 4200);
  assert.ok(re.includes('ensureSoloMemberSnsLoaded();'), 'renderSoloForOpenCard → member_sns 로드');
  assert.ok(re.includes('resortSoloMemberBlocks();'), 'renderSoloForOpenCard → 재정렬');
});

/* ---------- 2. セツナフロート (IMG_5668) ---------- */

test('セツナフロート: 멤버 미리보기 순서 = 凛々りりね(1.9K) → 夕暮あおい(252) → 饒舌せろり(223)', async () => {
  const team = teamOf('セツナフロート');
  assert.ok(team, 'セツナフロート team in idol_teams_web.json');
  const { api } = loadApi('ko');
  await api._followers.load();
  await api._memberSns.load();
  const block = api._solo.build(team);
  assert.ok(block, 'solo member block built');
  assert.deepEqual(memberNames(block), ['凛々りりね', '夕暮あおい', '饒舌せろり']);
  assertSortedNames(memberNames(block), team, 'セツナフロート');
});

test('セツナフロート: 이벤트 카드▲데이터 도착 전 원래 순서 → followers/member_sns 도착 후 SNS 합계순으로 재정렬(노드·배지 유지)', async () => {
  const { api, body, resolve } = loadApi('ko', { deferred: ['data/idol_member_followers_web.json', 'data/idol_member_sns_web.json'] });
  const c = buildCard('セツナフロート');
  body.appendChild(c.card);
  api._solo.render(c.card);
  await settle();
  // 팀 DB(웹 사본) 도착 → 멤버 블록 생성. 랭킹/SNS 데이터는 아직 → 원래 순서
  let names = memberNames(c.card);
  assert.deepEqual(names, ['饒舌せろり', '夕暮あおい', '凛々りりね'], '데이터 도착 전에는 원래 순서(안정)');
  // 데이터 도착 → 재정렬
  resolve('data/idol_member_followers_web.json');
  resolve('data/idol_member_sns_web.json');
  await settle();
  names = memberNames(c.card);
  assert.deepEqual(names, ['凛々りりね', '夕暮あおい', '饒舌せろり'], 'SNS 합계(X+IG+TT)·X 팔로워 내림차순으로 재정렬');
  // 재정렬은 노드 이동만 — 멤버별 팔로워 배지 3개가 그대로 붙어 있다
  assert.equal(byClass(c.card, 'solo-member').length, 3);
  assert.equal(byClass(c.card, 'solo-member-followers').length, 3, '배지 3개 유지');
  // 재정렬 후에도 이름과 배지가 같은 멤버에 붙어 있다(凛々りりね = 1.9K)
  const top = byClass(c.card, 'solo-member').find((n) => n.getAttribute('data-m-name') === '凛々りりね');
  assert.ok(top && top.querySelector('.solo-member-followers'), '凛々りりね 배지');
  assert.ok(top.querySelector('.solo-member-followers').textContent.includes('1.9K'), top.querySelector('.solo-member-followers').textContent);
});

/* ---------- 3. 모달 정렬(모든 팀) — 공통 규칙 전수 ---------- */

test('모달 정렬: memberProfiles 2명 이상인 모든 팀이 SNS 합계·X 팔로워 내림차순(동률은 원래 순서)', async () => {
  const { api } = loadApi('ja');
  await api._followers.load();
  await api._memberSns.load();
  let checked = 0;
  for (const team of TEAMS_WEB.teams) {
    const view = viewProfiles(team);
    if (view.length < 2) continue;
    const sorted = api._memberSns.sortProfiles(view, team);
    assertSortedNames(sorted.map((m) => m.name), team, '모달 ' + team.name);
    checked += 1;
  }
  assert.ok(checked > 1000, '모달 정렬 전수 팀 수 ' + checked);
});

/* ---------- 4. 전체 청크 + 인라인 카드의 모든 단독(1팀) 카드 — 전수 검사 ---------- */

function collectSoloTeams() {
  const chunkFiles = fs.readdirSync(path.join(ROOT, 'data'))
    .filter((f) => /^idol_stay_events_chunk_\d+\.json$/.test(f)).sort();
  let articles = [];
  for (const f of chunkFiles) {
    const doc = JSON.parse(read('data/' + f));
    articles = articles.concat(Array.isArray(doc.html) ? doc.html : []);
  }
  const inline = read('idol-stay.html').match(/<article class="ticket[\s\S]*?<\/article>/g) || [];
  articles = articles.concat(inline);
  const solo = new Map();
  let soloCards = 0;
  for (const art of articles) {
    const chips = [...art.matchAll(/class="act-chip team-link"[^>]*data-team="([^"]+)"/g)].map((m) => m[1]);
    if (chips.length !== 1) continue;
    soloCards += 1;
    const name = chips[0];
    if (!solo.has(name)) solo.set(name, 0);
    solo.set(name, solo.get(name) + 1);
  }
  return { solo, soloCards, articles: articles.length };
}

test('전체 청크 + 인라인: 모든 단독 카드 출연 팀의 멤버 미리보기가 공통 내림차순 규칙대로 정렬된다', async () => {
  const { solo, soloCards, articles } = collectSoloTeams();
  assert.ok(articles > 2000, 'cards scanned ' + articles);
  assert.ok(soloCards > 500, 'solo cards ' + soloCards);
  assert.ok(solo.size > 300, 'solo teams ' + solo.size);
  const { api } = loadApi('ko');
  await api._followers.load();
  await api._memberSns.load();
  let checkedTeams = 0, checkedMembers = 0;
  for (const [name] of solo) {
    const team = teamOf(name);
    if (!team) continue;
    const view = viewProfiles(team);
    if (view.length < 2) continue;
    const block = api._solo.build(team);
    assert.ok(block, name + ' block');
    const names = memberNames(block);
    assertSortedNames(names, team, '카드 ' + name);
    checkedTeams += 1; checkedMembers += names.length;
  }
  assert.ok(checkedTeams > 300, '단독 카드 정렬 전수 팀 수 ' + checkedTeams);
  assert.ok(checkedMembers > 1000, '단독 카드 정렬 전수 멤버 수 ' + checkedMembers);
});

test('セツナフロート 인라인 카드(portal-idol-38ad546d07)는 단독 1팀 + 세 멤버(이벤트 종료로 롤오버되면 팀 데이터로만 검증)', async () => {
  const page = read('idol-stay.html');
  const m = page.match(/<article class="ticket[^>]*data-id="portal-idol-38ad546d07"[\s\S]*?<\/article>/);
  if (!m) return;  // 2027-01-02 14:45 JST 공연 종료 → 다음 동기화에서 롤오버(테스트는 팀 데이터로 계속 검증)
  const chips = [...m[0].matchAll(/class="act-chip team-link"[^>]*data-team="([^"]+)"/g)].map((x) => x[1]);
  assert.deepEqual(chips, ['セツナフロート'], '단독 1팀');
});
