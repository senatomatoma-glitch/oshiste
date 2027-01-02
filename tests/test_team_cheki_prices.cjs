const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const CHEKI = JSON.parse(read('data/team_cheki_prices.json'));
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const TEAM_CARD = read('assets/team-card.js');
const CSS = read('assets/team-card.css');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');

const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;
const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;

/*
 * 📸 오시스테 팀별 상시 체키·특전권 요금표 (시범 10~20팀)
 *  - data/team_cheki_prices.json: 공식 1차 출처에서 확인된 금액만 · 출처 URL·checkedAt 필수 · 추정 금지.
 *  - assets/team-card.js: 팀 프로필 모달에 "📸 체키·특전회 요금 / 📸 チェキ・特典会料金" 박스를 지연 로드해 표시.
 *  - fetch 는 data/idol_teams.json·team_videos.json·team_cheki_prices.json 모두 no-cache(ETag 재검증) —
 *    한 번 방문한 브라우저가 옛 캐시(force-cache)를 계속 쓰지 않게 한다.
 */

/* team-card.js 의 normName 과 같은 규칙: NFKC 소문자 + 문자·숫자만 남김 */
function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}

test('team_cheki_prices.json: 시범 10~40팀 · 모든 항목에 출처 URL·checkedAt·정수 가격(>0)', () => {
  assert.equal(CHEKI.updatedAt, '2026-12-28');
  assert.equal(CHEKI.checkedAt, '2026-12-28');
  const keys = Object.keys(CHEKI.teams || {});
  assert.ok(keys.length >= 10 && keys.length <= 40, 'teams=' + keys.length);
  for (const [key, t] of Object.entries(CHEKI.teams)) {
    assert.equal(key, normName(t.name), `key ${key} must equal normName(${t.name})`);
    assert.ok(t.name && t.name.trim(), key + ' name');
    assert.equal(t.currency, 'JPY', t.name);
    assert.ok(/^https:\/\/\S+/.test(t.sourceUrl || ''), `${t.name} sourceUrl=${t.sourceUrl}`);
    assert.ok(['2026-12-27', '2026-12-28'].includes(t.checkedAt), t.name);
    assert.ok(Array.isArray(t.items) && t.items.length > 0, `${t.name} items`);
    for (const it of t.items) {
      assert.ok(Number.isInteger(it.priceJpy) && it.priceJpy > 0, `${t.name} priceJpy=${it.priceJpy}`);
      assert.ok((it.labelJa || '').trim(), `${t.name} labelJa`);
      assert.ok((it.labelKo || '').trim(), `${t.name} labelKo`);
      // KO 문자열엔 일본어 0건, JA 문자열엔 한글 0건
      assert.equal(JA.test(it.labelKo), false, `${t.name} labelKo: ${it.labelKo}`);
      assert.equal(HANGUL.test(it.labelJa), false, `${t.name} labelJa: ${it.labelJa}`);
      if (it.noteKo) assert.equal(JA.test(it.noteKo), false, `${t.name} noteKo: ${it.noteKo}`);
      if (it.noteJa) assert.equal(HANGUL.test(it.noteJa), false, `${t.name} noteJa: ${it.noteJa}`);
    }
    if (t.noteKo) assert.equal(JA.test(t.noteKo), false, `${t.name} noteKo: ${t.noteKo}`);
    if (t.noteJa) assert.equal(HANGUL.test(t.noteJa), false, `${t.name} noteJa: ${t.noteJa}`);
  }
});

test('요금표 팀은 모두 idol_teams.json 의 프로필 팀(idol·photo·links)과 일치한다', () => {
  const byKey = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));
  for (const [key, t] of Object.entries(CHEKI.teams)) {
    const team = byKey.get(key);
    assert.ok(team, `${t.name} (${key}) not in data/idol_teams.json`);
    assert.equal(team.target_type, 'idol', t.name);
    assert.ok(team.photo, `${t.name} photo`);
    assert.ok(team.links && Object.keys(team.links).length > 0, `${t.name} links`);
  }
});

test('team-card.js: fetch 는 모두 no-cache(force-cache 0건) · 체키 데이터는 lazy 로드', () => {
  assert.equal(TEAM_CARD.includes('force-cache'), false, 'force-cache must be gone');
  assert.equal((TEAM_CARD.match(/cache: "no-cache"/g) || []).length, 9, 'teamsweb/videos/cheki/social/followers/alias/member_sns/sns_not_found/boards = 9 no-cache fetch');
  assert.ok(TEAM_CARD.includes('fetch(DATA_URL, { cache: "no-cache" })'));
  assert.ok(TEAM_CARD.includes('fetch(VIDEOS_URL, { cache: "no-cache" })'));
  assert.ok(TEAM_CARD.includes('fetch(CHEKI_URL, { cache: "no-cache" })'));
  assert.ok(TEAM_CARD.includes('fetch(SOCIAL_URL, { cache: "no-cache" })'));
  assert.ok(TEAM_CARD.includes('var CHEKI_URL = "data/team_cheki_prices.json"'));
  for (const u of ['data/idol_teams_web.json', 'data/team_videos.json', 'data/team_cheki_prices.json', 'data/team_social.json', 'data/oshi_boards.json']) {
    assert.ok(TEAM_CARD.includes('"' + u + '"'), '직접 URL(고정 ?v= 없음 — ETag 재검증): ' + u);
  }
  assert.equal(TEAM_CARD.includes('dataUrl('), false, 'dataUrl/?v= 캐시버스터 제거');
  for (const needle of [
    'tc-cheki', 'tc-cheki-price', 'tc-cheki-src', 'chekiTitle', 'chekiSource', 'chekiMeta',
    '📸 체키·특전회 요금', '📸 チェキ・特典会料金', '공식 안내 ↗', '公式案内 ↗',
    '상시 요금 기준 · 공연별 변동 가능', '常時料金基準・公演により変動あり',
    'loadCheki', 'findCheki', 'renderCheki', 'noopener noreferrer'
  ]) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  // I18N: KO 문구에 일본어 0건, JA 문구에 한글 0건
  const koBlock = TEAM_CARD.split('ko: {')[1].split('ja: {')[0];
  const jaBlock = TEAM_CARD.split('ja: {')[1];
  for (const m of koBlock.matchAll(/cheki(?:Title|Source|Meta): "([^"]+)"/g)) assert.equal(JA.test(m[1]), false, m[1]);
  for (const m of jaBlock.matchAll(/cheki(?:Title|Source|Meta): "([^"]+)"/g)) assert.equal(HANGUL.test(m[1]), false, m[1]);
  for (const cls of ['.tc-cheki', '.tc-cheki-row', '.tc-cheki-label', '.tc-cheki-price', '.tc-cheki-src', '.tc-cheki-meta', '.tc-cheki-list']) {
    assert.ok(CSS.includes(cls), 'team-card.css :: ' + cls);
  }
});

test('캐시 버스터: 템플릿과 idol-stay.html 의 team-card.js/css 버전이 같고 갱신됐다', () => {
  const pick = (html, re) => {
    const m = html.match(re);
    return m ? m[1] : '';
  };
  const jsTpl = pick(TPL, /assets\/team-card\.js\?v=([\w-]+)/);
  const jsPage = pick(PAGE, /assets\/team-card\.js\?v=([\w-]+)/);
  const cssTpl = pick(TPL, /assets\/team-card\.css\?v=([\w-]+)/);
  const cssPage = pick(PAGE, /assets\/team-card\.css\?v=([\w-]+)/);
  assert.ok(jsTpl && jsTpl === jsPage, `js ${jsTpl} vs ${jsPage}`);
  assert.ok(cssTpl && cssTpl === cssPage, `css ${cssTpl} vs ${cssPage}`);
  assert.ok(jsTpl >= '20261227b', jsTpl);
  assert.ok(cssTpl >= '20261227a', cssTpl);
});

/* ---------- 작은 가짜 DOM 으로 team-card.js 모달을 실제로 렌더해 본다 ---------- */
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

function loadTeamCard(lang) {
  const fetchCalls = [];
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': CHEKI
  };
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

test('모달: 체키 요금표가 있는 팀은 📸 박스(라벨 | ¥가격 · 공식 안내 링크 · 1줄 메모)를 KO 로 렌더한다', async () => {
  const { api, document, fetchCalls } = loadTeamCard('ko');
  api.open('脳内パステル', null, {});
  await flush(); await flush(); await flush();

  const chekiCall = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/team_cheki_prices.json');
  assert.ok(chekiCall, 'cheki json fetched lazily');
  assert.equal(String(chekiCall.url), 'data/team_cheki_prices.json', 'cheki json has no ?v=');
  assert.equal(chekiCall.init.cache, 'no-cache');
  const teamsCall = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/idol_teams_web.json');
  assert.ok(teamsCall, 'team-card reads the web copy data/idol_teams_web.json');
  assert.equal(teamsCall.init.cache, 'no-cache');
  const videosCall = fetchCalls.find((c) => String(c.url).split('?')[0] === 'data/team_videos.json');
  assert.equal(videosCall.init.cache, 'no-cache');

  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay created');
  assert.equal(overlay.hidden, false);
  const boxes = byClass(overlay, 'tc-cheki');
  assert.equal(boxes.length, 1, 'one cheki section');
  const box = boxes[0];
  const text = box.textContent;
  assert.ok(text.includes('📸 체키·특전회 요금'), text.slice(0, 80));
  for (const needle of ['공통 특전권', '¥1,000', '사인권', '¥500', '60초 촬영권', '¥1,500', '공식 안내 ↗', '상시 요금 기준 · 공연별 변동 가능']) {
    assert.ok(text.includes(needle), 'cheki box :: ' + needle);
  }
  // KO 박스에 일본어 0건
  const labels = byClass(box, 'tc-cheki-label').map((n) => n.textContent);
  assert.ok(labels.length >= 3);
  for (const l of labels) assert.equal(JA.test(l), false, l);
  // 라벨 | 가격 줄 구조
  const rows = byClass(box, 'tc-cheki-row');
  assert.equal(rows.length, CHEKI.teams['脳内パステル'].items.length);
  rows.forEach((row) => {
    assert.ok(byClass(row, 'tc-cheki-label').length === 1);
    assert.ok(byClass(row, 'tc-cheki-price').length === 1);
  });
  // 출처 링크 = 공식 페이지 · 새 탭
  const src = byClass(box, 'tc-cheki-src')[0];
  assert.ok(src, 'source link');
  assert.equal(src.href, CHEKI.teams['脳内パステル'].sourceUrl);
  assert.equal(src.target, '_blank');
  assert.ok(String(src.rel).includes('noopener'));
});

test('모달: JA 모드에서는 📸 チェキ・特典会料金 · 公式案内 ↗ 로 렌더한다', async () => {
  const { api, document } = loadTeamCard('ja');
  api.open('脳内パステル', null, {});
  await flush(); await flush(); await flush();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const box = byClass(overlay, 'tc-cheki')[0];
  assert.ok(box, 'cheki box in ja');
  const text = box.textContent;
  for (const needle of ['📸 チェキ・特典会料金', '共通特典券', '¥1,000', '公式案内 ↗', '常時料金基準・公演により変動あり']) {
    assert.ok(text.includes(needle), 'ja cheki box :: ' + needle);
  }
  for (const l of byClass(box, 'tc-cheki-label').map((n) => n.textContent)) assert.equal(HANGUL.test(l), false, l);
});

test('모달: 요금표가 없는 팀은 📸 박스를 숨긴다', async () => {
  const { api, document } = loadTeamCard('ja');
  api.open('W.ダブルヴィー', null, {});
  await flush(); await flush(); await flush();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay created');
  assert.ok(overlay.textContent.includes('W.ダブルヴィー'));
  assert.equal(byClass(overlay, 'tc-cheki').length, 0, 'no cheki box for team without verified prices');
});
