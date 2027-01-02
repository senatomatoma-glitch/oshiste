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
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));

/*
 * 🔗 팀 공식 SNS 아이콘 버튼 (X · Instagram · YouTube) — 2026-12-27 세나님 승인('개선 보완해줘', IMG_5446)
 *  - assets/team-card.js: data/team_social.json 을 cache:"no-cache" 로 lazy fetch → 모달의 공식 아이콘 버튼
 *    (팀 팝업) + 단독 출연 카드의 그룹명 칩 옆 미니 아이콘. 로드 실패 시 기존 team.links 폴백.
 *  - 기존 tc-link 텍스트 버튼(X·Instagram·YouTube)은 아이콘 버튼과 중복되지 않게 빠진다.
 */

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}
const teamByNorm = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));
const lookup = (name) => teamByNorm.get(normName(name)) || null;
// 공식 SNS 가 X 하나뿐이고 팀 DB 에 현재 남아 있는 팀 — 특정 팀이 날짜 롤오버로 빠져도 같은 조건으로 검증한다.
const X_ONLY_TEAM = TEAMS.teams.find((t) => {
  const s = SOCIAL.teams[normName(t.name)];
  const l = t.links || {};
  return s && s.x && !s.instagram && !s.youtube && l.x && !l.instagram && !l.youtube && !l.tiktok;
});
const X_ONLY_SOCIAL = X_ONLY_TEAM ? SOCIAL.teams[normName(X_ONLY_TEAM.name)] : null;
// 공식 SNS(X·IG·YT·TT) 링크가 하나도 없는 팀 — 2026-12-30 아이미 YouTube 검증 배치로 ELVA 에 YouTube 가
// 붙어서(profile → idol_teams.json) 동적 선택으로 바꿈. 같은 조건이면 어느 팀이든 검증한다.
// 2026-12-31 — team-card.js 의 loadTeams 처럼 정본 aliases 로 매칭되는 행(예: 小野瑞歩 → つばきファクトリー)은
// 모달이 정본 레코드(team.links)로 열리므로, 정본까지 합쳐 SNS 가 0인 팀만 고른다.
const hasHttpUrl = (o, k) => !!(o && /^https?:\/\//i.test(String(o[k] || '')));
const resolvedTeamMap = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));
TEAMS.teams.forEach((canon) => {
  if (!Array.isArray(canon.aliases)) return;
  canon.aliases.forEach((a) => { const k = normName(a); if (k) resolvedTeamMap.set(k, canon); });
});
const SNS_KEYS = ['x', 'instagram', 'youtube', 'tiktok'];
const noSns = (o) => SNS_KEYS.every((k) => !hasHttpUrl(o, k));
const NO_SNS_TEAM = TEAMS.teams.find((t) => {
  const resolved = resolvedTeamMap.get(normName(t.name)) || t;
  if (!noSns(t.links || {}) || !noSns(resolved.links || {})) return false;
  const names = [t.name, resolved.name, ...(t.aliases || []), ...(resolved.aliases || [])];
  return names.every((n) => noSns(SOCIAL.teams[normName(n)] || {}));
});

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
    get textContent() {
      if (this.childNodes.length) return this.childNodes.map((c) => c.textContent).join('');
      return this._text;
    },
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
    addEventListener() {},
    removeEventListener() {},
    querySelectorAll() { return []; },
    querySelector() { return null; },
    contains() { return false; },
    focus() {},
    closest() { return null; },
    remove() {}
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

function loadTeamCard(lang, opts) {
  const withSocial = !(opts && opts.noSocial);
  const fetchCalls = [];
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json'))
  };
  if (withSocial) docs['data/team_social.json'] = SOCIAL;
  const fetchFake = (url, init) => {
    fetchCalls.push({ url, init: init || {} });
    const base = String(url).split('?')[0];  // ?v= 캐시 버스터(T-375) 제외한 경로로 문서 조회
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
    body,
    readyState: 'complete',
    documentElement: docEl,
    getElementById() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    createElement(tag) { return makeNode(tag); },
    addEventListener() {},
    removeEventListener() {},
    contains() { return false; }
  };
  const store = {};
  const ctx = {
    console,
    document,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); },
      removeItem(k) { delete store[k]; }
    },
    fetch: fetchFake,
    setTimeout() { return 1; },
    clearTimeout() {},
    MutationObserver: function () { this.observe = () => {}; },
    CustomEvent: function (type, opts) { this.type = type; this.detail = opts && opts.detail; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  assert.ok(ctx.window.OshisteTeamCard, 'OshisteTeamCard exposed');
  return { api: ctx.window.OshisteTeamCard, document, docEl, fetchCalls };
}

const flush = () => new Promise((resolve) => setImmediate(resolve));

function makeLineup(teamNames) {
  const key = makeNode('span');
  key.className = 'ei-key';
  key.setAttribute('data-ko', '출연');
  key.setAttribute('data-ja', '出演');
  key.textContent = '출연';
  const val = makeNode('div');
  val.className = 'ei-val';
  const chips = teamNames.map((n) => {
    const c = makeNode('button');
    c.className = 'act-chip team-link';
    c.setAttribute('data-team', n);
    return c;
  });
  chips.forEach((c) => val.appendChild(c));
  val.querySelector = (sel) => (sel === '.solo-members' ? val.childNodes.find((c) => String(c.className).includes('solo-members')) || null : null);
  val.insertBefore = (child, ref) => {
    child.parentNode = val;
    const i = val.childNodes.indexOf(ref);
    if (i < 0) val.childNodes.push(child); else val.childNodes.splice(i, 0, child);
    return child;
  };
  const attrs = {};
  const row = {
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    querySelector(sel) {
      if (sel === '.ei-key') return key;
      if (sel === '.ei-val') return val;
      return null;
    },
    querySelectorAll(sel) {
      if (sel === '.act-chip.team-link[data-team]') return chips;
      return [];
    }
  };
  const card = {
    classList: { contains(c) { return c === 'open'; }, add() {}, remove() {} },
    querySelectorAll(sel) { return sel === '.event-info .ei-row' ? [row] : []; }
  };
  return { card, row, val, chips, key };
}

/* ---------- 정적 확인 ---------- */

test('team-card.js: team_social.json 을 no-cache 로 lazy fetch 하고 아이콘 버튼을 렌더한다', () => {
  for (const needle of [
    'var SOCIAL_URL = "data/team_social.json"',
    'var DATA_URL = "data/idol_teams_web.json"',
    'var VIDEOS_URL = "data/team_videos.json"',
    'var CHEKI_URL = "data/team_cheki_prices.json"',
    'var BOARDS_URL = "data/oshi_boards.json"',
    'function sharedJsonDoc(url, startFetch)',
    'fetch(SOCIAL_URL, { cache: "no-cache" })',
    'loadSocial', 'findSocial', 'snsLinksFor', 'renderSnsLinks',
    'tc-sns-btn', 'tc-sns-btn--', 'solo-sns', 'solo-sns-btn', 'buildSoloSnsBlock', 'applySoloSnsBlock',
    'data-solo-sns', 'SNS_DEFS', 'SNS_ICON_SVG', 'aria-hidden="true"'
  ]) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  // 공식 브랜드 3종 (X · Instagram · YouTube) 이 정의돼 있다
  assert.ok(TEAM_CARD.includes('{ key: "x", label: "X" }'));
  assert.ok(TEAM_CARD.includes('{ key: "instagram", label: "Instagram" }'));
  assert.ok(TEAM_CARD.includes('{ key: "youtube", label: "YouTube" }'));
  // 2026-12-30 #117551·#117554 — TikTok 도 같은 정사각형 아이콘 버튼(검정 배경 + 시안/핑크 음표)
  assert.ok(TEAM_CARD.includes('{ key: "tiktok", label: "TikTok" }'));
  assert.ok(TEAM_CARD.includes('#25F4EE') && TEAM_CARD.includes('#FE2C55'), 'TikTok 시안/핑크 포인트');
  assert.equal(TEAM_CARD.includes('force-cache'), false, 'force-cache must be gone');
  // no-cache fetch: teams(web) · videos · cheki · social · followers · member_sns · sns_not_found · boards = 8
  // (고정 ?v= 쿼리 없이 ETag 재검증 — boards 도 no-store 에서 no-cache 로 통일)
  assert.equal((TEAM_CARD.match(/cache: "no-cache"/g) || []).length, 9, 'teamsweb/videos/cheki/social/followers/alias/member_sns/sns_not_found/boards = 9 no-cache fetch');
  assert.equal((TEAM_CARD.match(/cache: "no-store"/g) || []).length, 0, 'no-store 0 in team-card.js');
  assert.equal(TEAM_CARD.includes('DATA_VER'), false, '고정 DATA_VER 제거');
  assert.equal(/(?:\?|&)v=/.test(TEAM_CARD.slice(TEAM_CARD.indexOf('var DATA_URL'), TEAM_CARD.indexOf('var MEMBER_SNS_PLATS'))), false, 'data URL 에 ?v= 없음');
});

test('team-card.css: 공식 SNS 아이콘 버튼(모달·단독 카드) 스타일이 있다', () => {
  for (const sel of ['.tc-sns ', '.tc-sns-btn ', '.tc-sns-btn--x ', '.tc-sns-btn--instagram ', '.tc-sns-btn--youtube ', '.tc-sns-btn--tiktok ',
    '.solo-sns ', '.solo-sns-btn ', '.solo-sns-btn--x ', '.solo-sns-btn--instagram ', '.solo-sns-btn--youtube ', '.solo-sns-btn--tiktok ']) {
    assert.ok(CSS.includes(sel), 'team-card.css :: ' + sel.trim());
  }
  // TikTok 은 다른 3개와 같은 44px 정사각형 · 검정 배경
  assert.ok(/\.tc-sns-btn--tiktok\s*\{[^}]*background:\s*#010101/.test(CSS));
  // 모달은 터치 44px, 단독 카드 미니 아이콘은 26px(터치는 크게 키우지 않음)
  assert.ok(/\.tc-sns-btn\s*\{[^}]*width: 44px/.test(CSS));
  assert.ok(/\.solo-sns-btn\s*\{[^}]*width: 26px/.test(CSS));
});

test('캐시 버스터: 템플릿과 idol-stay.html 의 team-card.js/css 버전이 같고 이전보다 새롭다', () => {
  const pick = (html, re) => { const m = html.match(re); return m ? m[1] : ''; };
  const jsTpl = pick(TPL, /assets\/team-card\.js\?v=([\w-]+)/);
  const jsPage = pick(PAGE, /assets\/team-card\.js\?v=([\w-]+)/);
  const cssTpl = pick(TPL, /assets\/team-card\.css\?v=([\w-]+)/);
  const cssPage = pick(PAGE, /assets\/team-card\.css\?v=([\w-]+)/);
  assert.ok(jsTpl && jsTpl === jsPage, `js ${jsTpl} vs ${jsPage}`);
  assert.ok(cssTpl && cssTpl === cssPage, `css ${cssTpl} vs ${cssPage}`);
  assert.ok(jsTpl >= '20261227d', jsTpl);
  assert.ok(cssTpl >= '20261227d', cssTpl);
});

/* ---------- 모달: team_social.json → 공식 아이콘 버튼 ---------- */

test('모달: X 만 있는 팀 — team_social.json 의 X 공식 아이콘 버튼이 뜬다(있는 것만)', async () => {
  assert.ok(X_ONLY_TEAM, 'X 만 있는 팀 후보');
  const { api, document, fetchCalls } = loadTeamCard('ja');
  api.open(X_ONLY_TEAM.name, null, {});
  await flush(); await flush(); await flush(); await flush();

  const socialCall = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/team_social.json');
  assert.ok(socialCall, 'team_social.json fetched lazily');
  assert.equal(String(socialCall.url), 'data/team_social.json', 'team_social.json has no ?v= — ETag revalidation: ' + socialCall.url);
  assert.equal(socialCall.init.cache, 'no-cache');

  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const sns = byClass(overlay, 'tc-sns');
  assert.equal(sns.length, 1, 'one tc-sns row');
  const btns = byClass(sns[0], 'tc-sns-btn');
  assert.equal(btns.length, 1, X_ONLY_TEAM.name + ' 는 X 만 (instagram/youtube 없음)');
  const x = btns[0];
  assert.equal(x.className, 'tc-sns-btn tc-sns-btn--x');
  assert.equal(x.href, X_ONLY_SOCIAL.x);
  assert.equal(x.target, '_blank');
  assert.ok(String(x.rel).includes('noopener'));
  assert.ok(String(x.getAttribute('aria-label')).includes(X_ONLY_TEAM.name));
  assert.ok(String(x.getAttribute('aria-label')).includes('公式X'));
  assert.ok(String(x.innerHTML).includes('<svg'), 'official icon svg');
  // 같은 X 가 tc-link 텍스트 버튼으로 또 나오지 않는다
  assert.equal(byClass(overlay, 'tc-link--x').length, 0);
});

test('모달: 脳内パステル — X · Instagram · YouTube 3개 공식 아이콘 버튼 · 기타 링크는 텍스트 버튼 유지', async () => {
  const { api, document } = loadTeamCard('ko');
  api.open('脳内パステル', null, {});
  await flush(); await flush(); await flush(); await flush();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const sns = byClass(overlay, 'tc-sns')[0];
  assert.ok(sns, 'tc-sns row');
  const btns = byClass(sns, 'tc-sns-btn');
  assert.deepEqual(btns.map((b) => b.className.split(' ').pop()), ['tc-sns-btn--x', 'tc-sns-btn--instagram', 'tc-sns-btn--youtube']);
  assert.equal(btns[0].href, SOCIAL.teams['脳内パステル'].x);
  assert.equal(btns[1].href, SOCIAL.teams['脳内パステル'].instagram);
  assert.equal(btns[2].href, SOCIAL.teams['脳内パステル'].youtube);
  for (const b of btns) {
    assert.equal(b.target, '_blank');
    assert.ok(String(b.rel).includes('noopener'));
    assert.ok(String(b.getAttribute('aria-label')).includes('脳内パステル'));
    assert.ok(String(b.getAttribute('aria-label')).includes('공식 계정'));
    assert.ok(String(b.innerHTML).includes('<svg'));
  }
  // 텍스트 버튼 쪽에 x/instagram/youtube 중복 없음
  for (const cls of ['tc-link--x', 'tc-link--instagram', 'tc-link--youtube']) {
    assert.equal(byClass(overlay, cls).length, 0, 'duplicate ' + cls);
  }
  // 공식 사이트 등 다른 링크는 기존처럼 텍스트 버튼
  const { api: api2, document: doc2 } = loadTeamCard('ko');
  api2.open('SPRISE', null, {});
  await flush(); await flush(); await flush(); await flush();
  const overlay2 = doc2.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.equal(byClass(overlay2, 'tc-sns-btn').length, 3);
  assert.equal(byClass(overlay2, 'tc-link--x').length, 0);
  assert.equal(byClass(overlay2, 'tc-link--official').length, 1, '공식 사이트 링크는 그대로');
});

test('모달: =LOVE — X·Instagram·YouTube·TikTok 4개 아이콘 버튼이 한 줄에 (#117551·#117554)', async () => {
  const { api, document } = loadTeamCard('ko');
  api.open('=LOVE', null, {});
  await flush(); await flush(); await flush(); await flush();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const sns = byClass(overlay, 'tc-sns')[0];
  assert.ok(sns, 'tc-sns row');
  const btns = byClass(sns, 'tc-sns-btn');
  assert.deepEqual(btns.map((b) => b.className.split(' ').pop()),
    ['tc-sns-btn--x', 'tc-sns-btn--instagram', 'tc-sns-btn--youtube', 'tc-sns-btn--tiktok']);
  const love = TEAMS.teams.find((t) => t.name === '=LOVE');
  assert.equal(btns[3].href, love.links.tiktok);
  assert.equal(btns[3].target, '_blank');
  assert.ok(String(btns[3].rel).includes('noopener'));
  assert.ok(String(btns[3].getAttribute('aria-label')).includes('=LOVE'));
  assert.ok(String(btns[3].getAttribute('aria-label')).includes('TikTok'));
  const svg = String(btns[3].innerHTML);
  assert.ok(svg.includes('<svg') && svg.includes('#25F4EE') && svg.includes('#FE2C55'), 'TikTok SVG 아이콘');
  // TikTok 이 tc-link 텍스트 버튼(`TikTok ↗`)으로 다음 줄에 또 나오지 않는다
  assert.equal(byClass(overlay, 'tc-link--tiktok').length, 0, 'no duplicate TikTok text button');
});

test('모달: team_social.json 로드 실패 시 기존 team.links 폴백으로 아이콘 버튼이 뜬다', async () => {
  assert.ok(X_ONLY_TEAM, 'X 만 있는 팀 후보');
  const { api, document, fetchCalls } = loadTeamCard('ko', { noSocial: true });
  api.open(X_ONLY_TEAM.name, null, {});
  await flush(); await flush(); await flush(); await flush();
  assert.ok(fetchCalls.some((c) => String(c.url).split('?')[0] === 'data/team_social.json'), 'social fetch attempted');
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const sns = byClass(overlay, 'tc-sns')[0];
  assert.ok(sns, 'fallback tc-sns row');
  const btns = byClass(sns, 'tc-sns-btn');
  assert.equal(btns.length, 1);
  assert.equal(btns[0].href, X_ONLY_TEAM.links.x);
});

test('모달: SNS 링크가 하나도 없는 팀은 tc-sns 줄을 만들지 않는다', async () => {
  assert.ok(NO_SNS_TEAM, 'SNS 링크 없는 팀 후보');
  const { api, document } = loadTeamCard('ko');
  api.open(NO_SNS_TEAM.name, null, {});
  await flush(); await flush(); await flush(); await flush();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.equal(byClass(overlay, 'tc-sns').length, 0);
});

/* ---------- 단독 출연 카드: 그룹명 칩 옆 미니 아이콘 ---------- */

test('단독 카드: 그룹명 칩 옆에 미니 공식 SNS 아이콘 — 있는 것만 · 멤버 블록 앞에 끼운다', async () => {
  assert.ok(X_ONLY_TEAM, 'X 만 있는 팀 후보');
  const { api } = loadTeamCard('ja');
  await api._social.load();
  const { card, row, val } = makeLineup([X_ONLY_TEAM.name]);
  // 멤버 블록이 이미 붙어 있는 상태를 가정
  const members = makeNode('div');
  members.className = 'solo-members';
  val.appendChild(members);
  const ok = api._solo.applySns(card, lookup);
  assert.equal(ok, true);
  assert.equal(row.getAttribute('data-solo-sns'), '1');
  assert.equal(val.childNodes.indexOf(members), 2, 'sns block inserted before solo-members');
  const box = byClass(val, 'solo-sns')[0];
  assert.ok(box, 'solo-sns span');
  const btns = byClass(box, 'solo-sns-btn');
  assert.equal(btns.length, 1);
  assert.equal(btns[0].className, 'solo-sns-btn solo-sns-btn--x');
  assert.equal(btns[0].href, X_ONLY_SOCIAL.x); // 1차 출처 team_social.json (링크 폴백은 225 테스트)
  assert.equal(btns[0].target, '_blank');
  assert.ok(String(btns[0].rel).includes('noopener'));
  assert.ok(String(btns[0].getAttribute('aria-label')).includes(X_ONLY_TEAM.name));
  assert.ok(String(btns[0].getAttribute('aria-label')).includes('公式X'));
  assert.ok(String(btns[0].innerHTML).includes('<svg'));
  // 두 번 붙지 않는다
  assert.equal(api._solo.applySns(card, lookup), false);
  assert.equal(byClass(box, 'solo-sns-btn').length, 1);
});

test('단독 카드: 脳内パステル 는 X·Instagram·YouTube 3개 미니 아이콘', async () => {
  const { api } = loadTeamCard('ko');
  await api._social.load();
  const { card, val } = makeLineup(['脳内パステル']);
  assert.equal(api._solo.applySns(card, lookup), true);
  const box = byClass(val, 'solo-sns')[0];
  const btns = byClass(box, 'solo-sns-btn');
  assert.deepEqual(btns.map((b) => b.className.split(' ').pop()), ['solo-sns-btn--x', 'solo-sns-btn--instagram', 'solo-sns-btn--youtube']);
  assert.equal(btns[0].href, SOCIAL.teams['脳内パステル'].x);
  assert.equal(btns[1].href, SOCIAL.teams['脳内パステル'].instagram);
  assert.equal(btns[2].href, SOCIAL.teams['脳内パステル'].youtube);
  assert.ok(String(btns[0].getAttribute('aria-label')).includes('공식 계정'));
  assert.equal(btns[0].getAttribute('data-sns-ko'), '脳内パステル X 공식 계정');
  assert.equal(btns[0].getAttribute('data-sns-ja'), '脳内パステル 公式X');
});

test('단독 카드: 합동(2팀 이상)·SNS 링크 없는 팀은 미니 아이콘을 만들지 않는다', async () => {
  const { api } = loadTeamCard('ko');
  await api._social.load();
  const joint = makeLineup(['SPRISE', 'GRINOAH']);
  assert.equal(api._solo.applySns(joint.card, lookup), false);
  assert.equal(byClass(joint.val, 'solo-sns').length, 0);
  assert.ok(NO_SNS_TEAM, 'SNS 링크 없는 팀 후보');
  const none = makeLineup([NO_SNS_TEAM.name]);
  assert.equal(api._solo.applySns(none.card, lookup), false);
  assert.equal(byClass(none.val, 'solo-sns').length, 0);
});

test('데이터: team_social.json 은 1,825팀 · X/Instagram/YouTube 정규 URL', () => {
  assert.equal(SOCIAL.schema, 1);
  const keys = Object.keys(SOCIAL.teams);
  // 2026-12-28 새 소스(idolgenba·TuneCore·liveidol·lit.link) 131팀 병합 후 merge_team_social 재실행: 1,413→1,551팀
  // 2026-12-28 T-399 티켓 3사 출연진 보강(LivePocket オフィシャルリンク 공식 X 24팀): 1,551→1575팀 · X 1,493→1517
  // 2026-12-28 T-397 실사 반영: 月深乃絢 별칭 통합(-1팀) · 창민/태용 오연결 X 제거(-2 X) → 1574팀 · X 1514
  // 2026-12-28 T-402: テディアンドロイド(X·YouTube) · ジグソウ(X) · 月時雨に花束を(X·Instagram) · FUR(X·YouTube) · 蜈蚣(X) · ミスイ(X) = +6팀 → 1580팀 · X 1520 · IG 796 · YT 803
  // 2026-12-29 야간 스캔 고신뢰 214+중간 13팀 프로필 병합 → merge_team_social 재실행: 1580→1727팀 · X 1673 · IG 859 · YT 872
  // 2026-12-29 유키 X22+P1 622팀 확정분 병합(아이돌 59팀 X·bio·아바타) → merge_team_social 재실행: 1727→1764팀 · X 1724 · IG 862 · YT 878
  // 2026-12-29 Historia·Love Holic(오사카 Sugar Fairy) 공식 프로필 보강: +2팀 · X +2 → 1766팀 · X 1726
  // 2026-12-29 라운드2 스캔 신규 43팀 프로필 반영 → merge_team_social 재실행(시트 3탭): 1766→1808팀 · X 1767 · IG 887 · YT 902 (+42팀 · 빈칸 5건 보강 · 기존값 덮어쓰기 0)
  // 2026-12-29 별칭 정리(佐伯七海→AVAM · 같은 공식 X 중복 6쌍 → aliases/aliasOf): 별칭 키 7개 제거 → 1801팀 · X 1760 · IG 887 · YT 901
  // 2026-12-29 라운드3 스캔 신규 프로필 18팀 반영: 공식 X/IG/YouTube 있는 6팀 추가 → 1807팀 · X 1766 · IG 889 · YT 902 (덮어쓰기 0)
  // 2026-12-29 라운드4 스캔 신규 4팀(ゆるっと革命団·藍色アステリズム·恋情アークライト·PRECODE) 공식 X/YouTube 추가 → 1811팀 · X 1770 · IG 889 · YT 904
  assert.equal(keys.length, 1820);  // 2027-01-03 숨은 대어 배치 19팀 중 신규 12팀 + 빈칸 보강 → P2 병합 별칭 5키 제거 1825→1820
  assert.equal(SOCIAL.counts.x, 1779);  // P2 별칭 5키 제거로 1784→1779
  assert.equal(SOCIAL.counts.instagram, 895);  // P2 MeMeQ(→±♡) 키 제거로 896→895
  assert.equal(SOCIAL.counts.youtube, 918);
  let withAny = 0;
  for (const [key, t] of Object.entries(SOCIAL.teams)) {
    assert.equal(key, normName(t.name), `key ${key}`);
    if (t.x) { withAny += 1; assert.ok(/^https:\/\/(?:www\.)?(?:x|twitter)\.com\//.test(t.x), t.name + ' x ' + t.x); }
    if (t.instagram) assert.ok(/^https:\/\/www\.instagram\.com\//.test(t.instagram), t.name + ' ig ' + t.instagram);
    if (t.youtube) assert.ok(/^https:\/\/(?:www\.)?youtube\.com\//.test(t.youtube), t.name + ' yt ' + t.youtube);
  }
  assert.ok(withAny > 900);
  assert.equal(SOCIAL.teams['moresisters'].x, 'https://x.com/moresisOfficial');
  // 2026-12-28 T-402 — テディアンドロイド(공식 X·YouTube) · V계 밴드 5팀 공식 X
  assert.equal(SOCIAL.teams['テディアンドロイド'].x, 'https://x.com/Teddy_Android');
  assert.equal(SOCIAL.teams['テディアンドロイド'].youtube, 'https://www.youtube.com/@Teddy_Android');
  for (const [key, url] of [['ジグソウ', 'https://x.com/jigsaw_offi'], ['月時雨に花束を', 'https://x.com/tksg_info'], ['fur', 'https://x.com/FUR_OFFICIAL_X'], ['蜈蚣', 'https://x.com/Status_Unknown4'], ['ミスイ', 'https://x.com/misui_official']]) {
    assert.equal(SOCIAL.teams[key].x, url, key);
  }
});
