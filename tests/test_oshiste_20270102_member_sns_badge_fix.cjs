/* 2027-01-02 세나님 IMG_5671·5672 — 팀 모달 멤버 SNS 정렬·배지가 memberProfiles 의 tiktokUrl/instagramUrl
 * 유무에 의존하지 않고 data/idol_member_sns_web.json 실측값(total · tiktok · instagram)을 쓰는지 회귀.
 *
 *  실측 사례: W.ダブルヴィー らん(@w_ran__) — memberProfiles 엔 xUrl 만 있는데
 *  idol_member_sns.json 에 x=4301 · tiktok=125900 · total=130201 (TT 12.6만) 이라 팀 모달 1등 + TT 배지.
 */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const TEMPLATE = read('config/idol_stay_template.html');
const IDOL_STAY = read('idol-stay.html');
const RANKING = read('ranking.html');
const TEAMS_WEB = JSON.parse(read('data/idol_teams_web.json'));
const MEMBER_SNS = JSON.parse(read('data/idol_member_sns_web.json'));

/* ---------- 미니 DOM (test_oshiste_20270102_p0_light_js.cjs 와 같은 하네스) ---------- */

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
    'data/team_social.json': JSON.parse(read('data/team_social.json')),
    'data/idol_member_followers_web.json': JSON.parse(read('data/idol_member_followers_web.json')),
    'data/idol_member_sns_web.json': MEMBER_SNS,
    'data/sns_not_found.json': JSON.parse(read('data/sns_not_found.json'))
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
  docEl.setAttribute('data-lang', o.lang || 'ko');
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
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  assert.ok(ctx.window.OshisteTeamCard, 'OshisteTeamCard exposed');
  return { api: ctx.window.OshisteTeamCard, ctx, document, fetchCalls };
}

const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 16; i++) await flush(); }

const TEAM = 'W.ダブルヴィー';

function findTeam(name) {
  return TEAMS_WEB.teams.find((t) => t.name === name);
}

/* ---------- 데이터 전제: 실측 버그 재현 조건 ---------- */

test('전제: W.ダブルヴィー らん — idol_member_sns 실측은 x 4,301 + TT 125,900 = 130,201', () => {
  const team = findTeam(TEAM);
  assert.ok(team, 'W.ダブルヴィー 팀 존재');
  const ran = (team.memberProfiles || []).find((m) => String(m.xUrl || '').toLowerCase().includes('w_ran__'));
  assert.ok(ran, 'らん(@w_ran__) memberProfiles 존재');
  // 2027-01-02 Phase 2(member_sns_url_sync) — URL 빈 칸 자동 동기화가 프로필에 tiktokUrl 을 채웠다.
  //   (이 배지 수정 자체는 memberProfiles URL 유무에 의존하지 않는다 — 아래 정적·동작 테스트가 고정.)
  //   동기화 재빌드 전에는 아직 비어 있을 수 있어 '비었거나 레코드 URL 과 같다' 로 둔다.
  assert.ok(!ran.tiktokUrl || ran.tiktokUrl === 'https://www.tiktok.com/@w_ran__', 'tiktokUrl: ' + ran.tiktokUrl);
  const rec = MEMBER_SNS.members.find((m) => String(m.handle || '').toLowerCase() === 'w_ran__');
  assert.ok(rec, 'idol_member_sns.json 레코드 존재');
  assert.equal(Number(rec.tiktok), 125900);
  assert.equal(Number(rec.x), 4301);
  // 웹 사본은 유도 필드(total 등)를 뺐다 — 합계는 x + tiktok 로 직접 검산.
  assert.equal(Number(rec.x) + Number(rec.tiktok), 130201);
  assert.equal(rec.total, undefined, '웹 사본엔 유도 필드 total 없음');
});

/* ---------- 정적: memberProfiles URL 유무에 의존하지 않는다 ---------- */

test('정적: memberRankBadges · memberSnsTotal · memberSnsIconRow 가 레코드 실측값/URL 로 동작한다', () => {
  assert.ok(TEAM_CARD.includes('addMemberRankRow(rows, rec, "instagram");'), 'IG 배지 — m.instagramUrl 조건 제거');
  assert.ok(TEAM_CARD.includes('addMemberRankRow(rows, rec, "tiktok");'), 'TT 배지 — m.tiktokUrl 조건 제거');
  assert.equal(/if \(m\.tiktokUrl\)\s*\{\s*var tv = Number\(rec\.tiktok\)/.test(TEAM_CARD), false, '합계가 m.tiktokUrl 에 의존하지 않음');
  assert.ok(TEAM_CARD.includes('function recordUrl(plat)'), 'SNS 아이콘 링크 — 레코드 URL 폴백');
  assert.ok(TEAM_CARD.includes('rec[plat + "Url"]'), 'idol_member_sns.json 의 instagramUrl/tiktokUrl 사용');
});

test('정적: team-card.js 새 버전(20270102c)을 페이지·템플릿이 함께 쓴다', () => {
  assert.ok(TEMPLATE.includes('assets/team-card.js?v=20270102d'));
  assert.ok(IDOL_STAY.includes('assets/team-card.js?v=20270102d'));
  assert.ok(RANKING.includes('assets/team-card.js?v=20270102d'));
});

/* ---------- 런타임: 정렬·배지 ---------- */

test('정렬: らん(@w_ran__) 이 total 130,201 로 팀 모달 1등 (2등 れな 20,429)', async () => {
  const { api } = loadTeamCard();
  await api._memberSns.load();
  const team = findTeam(TEAM);
  const list = team.memberProfiles.map((m) => ({
    name: m.name, nameKo: m.nameKo, restricted: false, photo: '', xUrl: m.xUrl || '',
    instagramUrl: m.instagramUrl || '', tiktokUrl: m.tiktokUrl || '', showroomUrl: ''
  }));
  const ran = list.find((m) => m.xUrl.includes('w_ran__'));
  assert.equal(api._memberSns.total(ran, team), 130201, 'らん 합계 = X 4,301 + TT 125,900');
  const sorted = api._memberSns.sortProfiles(list, team);
  assert.equal(sorted[0].name, 'らん', 'SNS 합계 1등 = らん');
  assert.ok(api._memberSns.total(sorted[1], team) <= 20429, '2등 이하 합계 ≤ 20,429');
  // 모든 멤버 합계 = 레코드 실측값(x+ig+tt · 웹 사본은 total 유도 필드를 뺐다)과 일치
  sorted.forEach((m) => {
    const h = (m.xUrl || '').split('/').pop().toLowerCase();
    const rec = MEMBER_SNS.members.find((r) => String(r.handle || '').toLowerCase() === h);
    const expect = ['x', 'instagram', 'tiktok'].reduce((s, k) => s + (Number(rec[k]) > 0 ? Number(rec[k]) : 0), 0);
    assert.equal(api._memberSns.total(m, team), expect, m.name + ' total');
  });
});

test('모달 DOM: W.ダブルヴィー 첫 멤버가 란 · TT 12.6만 배지 표시 · SNS 아이콘에 TikTok 링크', async () => {
  const { api, document } = loadTeamCard();
  api.open(TEAM, null, {});
  await settle();

  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay created');
  const items = byClass(overlay, 'tc-mp-item');
  assert.ok(items.length >= 8, '멤버 카드 8명');
  const firstName = byClass(items[0], 'tc-mp-name')[0];
  assert.equal(firstName && firstName.textContent, '란', '첫 멤버 = 란(1등)');

  // らん 카드의 배지: X + TT — TT 수치는 12.6만
  const badges = byClass(items[0], 'tc-mp-rank');
  const tts = badges.filter((b) => b.getAttribute('data-plat') === 'tiktok');
  assert.equal(tts.length, 1, 'TT 배지 1개');
  assert.ok(tts[0].textContent.includes('TT'), 'TT 라벨');
  assert.ok(tts[0].textContent.includes('12.6만'), 'TT 12.6만 표시 (실측 125,900) — 실제: ' + tts[0].textContent);
  const xs = badges.filter((b) => b.getAttribute('data-plat') === 'x');
  assert.equal(xs.length, 1, 'X 배지 1개');
  assert.ok(xs[0].textContent.includes('4.3K'), 'X 4.3K');
  assert.equal(badges.filter((b) => b.getAttribute('data-plat') === 'instagram').length, 0, 'IG 미수집 → 배지 없음');

  // SNS 아이콘 줄: memberProfiles 에 tiktokUrl 이 없어도 레코드 URL 로 TikTok 아이콘 링크
  const ttIcons = byClass(items[0], 'tc-mp-sns--tiktok');
  assert.equal(ttIcons.length, 1, 'TikTok 아이콘 링크');
  assert.equal(ttIcons[0].href, 'https://www.tiktok.com/@w_ran__');
  assert.equal(ttIcons[0].getAttribute('data-sns'), 'tiktok');
  const xIcons = byClass(items[0], 'tc-mp-sns--x');
  assert.equal(xIcons.length, 1, 'X 아이콘 링크');
});

test('JA 모달에서도 らん 1등 · TT 12.6万 표시', async () => {
  const { api, document } = loadTeamCard({ lang: 'ja' });
  api.open(TEAM, null, { lang: 'ja' });
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const items = byClass(overlay, 'tc-mp-item');
  const firstName = byClass(items[0], 'tc-mp-name')[0];
  assert.equal(firstName && firstName.textContent, 'らん');
  const tt = byClass(items[0], 'tc-mp-rank').find((b) => b.getAttribute('data-plat') === 'tiktok');
  assert.ok(tt && tt.textContent.includes('12.6万'), 'JA TT 12.6万 — ' + (tt && tt.textContent));
});
