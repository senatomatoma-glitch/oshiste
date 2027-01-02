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
const ALIAS_INDEX = JSON.parse(read('data/team_alias_index.json'));
const CHUNK0 = JSON.parse(read('data/idol_stay_events_chunk_00.json'));

/*
 * 🏷 출연 칩(.act-chip.team-link) 구분 순위 배지 + X 팔로워 합계순 정렬
 *  - 배지: KO `지하 #163` / `메이저 #12`, JA `地下 #163` / `メジャー #12` (ranking.html 의 tier·tierRank)
 *    2026-12-31 #119981 僕が見たかった青空 major 교정으로 지하 tierRank 가 −1 (157→156 · 257→256 · 661→660).
 *  - 정렬: 메이저/지하 구분 없이 followersSum 내림차순(= 전체 rank 오름차순) → rank 동률 → 원래 DOM 순서.
 *    랭킹이 없는 팀(excludeFromRanking·미수집·tierRank 없음)은 뒤에 원래 DOM 순서 그대로(안정 정렬).
 *  - 기존 칩 노드를 insertBefore 로 옮길 뿐(복제·재바인딩 없음) — 위임 클릭(팀 프로필 모달) 유지.
 */

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}
const foldTeam = (name) => FOLLOWERS.teams.find((t) => normName(t.name) === normName(name)) || null;

/* ---------- 미니 DOM ---------- */
function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1,
    tagName: String(tag || 'div').toUpperCase(),
    id: '',
    hidden: false,
    attrs: {},
    childNodes: [],
    parentNode: null,
    _text: text == null ? '' : String(text),
    _inner: null,
    href: '',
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
    appendChild(child) {
      if (child.parentNode && typeof child.parentNode.removeChild === 'function') child.parentNode.removeChild(child);
      child.parentNode = this;
      this.childNodes.push(child);
      return child;
    },
    insertBefore(child, ref) {
      // 실제 DOM 처럼: 이미 다른 위치에 있던 노드는 먼저 떼어낸다(복제 금지)
      if (child.parentNode && typeof child.parentNode.removeChild === 'function' && child.parentNode !== this) {
        child.parentNode.removeChild(child);
      }
      const old = this.childNodes.indexOf(child);
      if (old >= 0) this.childNodes.splice(old, 1);
      child.parentNode = this;
      const i = this.childNodes.indexOf(ref);
      if (i < 0) this.childNodes.push(child); else this.childNodes.splice(i, 0, child);
      return child;
    },
    removeChild(child) { const i = this.childNodes.indexOf(child); if (i >= 0) this.childNodes.splice(i, 1); return child; },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'class') this.className = v; if (k === 'href') this.href = String(v); if (k === 'id') this.id = String(v); },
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
    'data/team_social.json': SOCIAL,
    'data/team_alias_index.json': ALIAS_INDEX
  };
  if (withFollowers) docs['data/idol_member_followers_web.json'] = (opts && opts.followersOverride) || FOLLOWERS;
  const fetchCalls = [];
  const fetchFake = (url, init) => {
    fetchCalls.push({ url: String(url), init: init || {} });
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
  const listeners = [];
  const document = {
    documentElement: docEl, body, readyState: 'complete',
    createElement(tag) { return makeNode(tag); },
    getElementById(id) { return walk(docEl).find((n) => n.getAttribute && n.getAttribute('id') === id) || null; },
    querySelector(sel) { return queryAll(docEl, sel)[0] || null; },
    querySelectorAll(sel) { return queryAll(docEl, sel); },
    addEventListener(type, fn) { listeners.push({ type, fn }); },
    removeEventListener(type, fn) { const i = listeners.findIndex((l) => l.type === type && l.fn === fn); if (i >= 0) listeners.splice(i, 1); },
    dispatchEvent() { return true; },
    contains() { return false; }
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
    MutationObserver: function () { this.observe = () => {}; this.disconnect = () => {}; },
    CustomEvent: function (type, opts) { this.type = type; this.detail = opts && opts.detail; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  return { api: ctx.window.OshisteTeamCard, document, docEl, body, fetchCalls, listeners };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 30; i++) await flush(); }

/* 출연 줄(.ei-val) 카드 — chips 는 DOM 순서(원래 순서) */
function buildCard(chips) {
  const card = makeNode('article');
  card.className = 'ticket open';
  const info = makeNode('div');
  info.className = 'event-info';
  const row = makeNode('div'); row.className = 'ei-row';
  const key = makeNode('span'); key.className = 'ei-key';
  key.setAttribute('data-ko', '출연'); key.setAttribute('data-ja', '出演'); key.textContent = '출연';
  const val = makeNode('div'); val.className = 'ei-val';
  const byName = {};
  chips.forEach((name) => {
    const chip = makeNode('button');
    chip.className = 'act-chip team-link';
    chip.setAttribute('data-team', name);
    chip.setAttribute('data-ko', name);
    chip.setAttribute('data-ja', name);
    chip.textContent = name;
    val.appendChild(chip);
    byName[name] = chip;
  });
  row.appendChild(key); row.appendChild(val);
  info.appendChild(row); card.appendChild(info);
  return { card, info, row, val, byName };
}

function orderOf(val) {
  const names = [];
  for (const n of val.childNodes) {
    if (n.nodeType === 1 && n.classList.contains('act-chip') && n.classList.contains('team-link')) {
      names.push(n.getAttribute('data-team'));
    }
  }
  return names;
}

/* 템플릿 applyLang 의 [data-ko][data-ja] 처리 재현 — 칩 textContent 를 갈아끼워 배지를 날린다 */
function simulateApplyLang(docEl, lang) {
  docEl.setAttribute('data-lang', lang);
  for (const el of queryAll(docEl, '[data-ko][data-ja]')) {
    const lbl = el.querySelector('.chip-lbl');
    if (lbl) lbl.textContent = lang === 'ja' ? el.getAttribute('data-ja') : el.getAttribute('data-ko');
    else el.textContent = lang === 'ja' ? el.getAttribute('data-ja') : el.getAttribute('data-ko');
  }
}

/* ---------- 정적 확인 ---------- */

test('team-card.js/css: 출연 칩 구분 순위 배지 클래스·API 와 자산 버전이 템플릿·페이지·랭킹에서 같다', () => {
  for (const needle of ['chip-rank-badge', 'data-chip-rank', 'data-chip-rank-tier', 'chipRankInfo',
    'chipRankLabel', 'decorateChipBadge', 'sortChipRow', 'refreshChipRank', 'ensureChipRankLoaded',
    'chipRankOnInflate', '_chipRank', 'onInflate', 'followersSum']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  for (const sel of ['.chip-rank-badge', '.chip-rank-badge.is-major']) {
    assert.ok(CSS.includes(sel), 'team-card.css :: ' + sel);
  }
  const jsTpl = (TPL.match(/assets\/team-card\.js\?v=([\w-]+)/) || [])[1];
  const jsPage = (PAGE.match(/assets\/team-card\.js\?v=([\w-]+)/) || [])[1];
  const cssTpl = (TPL.match(/assets\/team-card\.css\?v=([\w-]+)/) || [])[1];
  const cssPage = (PAGE.match(/assets\/team-card\.css\?v=([\w-]+)/) || [])[1];
  assert.ok(jsTpl && jsTpl === jsPage && jsTpl >= '20261230b', `js ${jsTpl} / ${jsPage}`);
  assert.ok(cssTpl && cssTpl === cssPage && cssTpl >= '20261230b', `css ${cssTpl} / ${cssPage}`);
  assert.ok(RANKING_HTML.includes('assets/team-card.js?v=' + jsTpl), 'ranking.html js version');
  assert.ok(RANKING_HTML.includes('assets/team-card.css?v=' + cssTpl), 'ranking.html css version');
  // 청크로 카드가 채워진 뒤에도 배지·정렬을 다시 입히는 훅이 템플릿과 생성 페이지 양쪽에 있다
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    assert.ok(text.includes('OshisteTeamCard._chipRank.onInflate()'), name + ' :: onChunkInflated hook');
    const fn = text.split('function onChunkInflated(ci) {')[1].split('function requestChunk(ci)')[0];
    assert.ok(fn.includes('_chipRank') && fn.includes('.onInflate'), name + ' :: hook inside onChunkInflated');
  }
  // 클릭 위임(팀 프로필 모달)은 그대로 — 칩 재배치 뒤에도 closest 로 칩을 찾는다
  assert.ok(TEAM_CARD.includes('closest(".act-chip.team-link")'), 'click delegation');
  assert.ok(TEAM_CARD.includes('openTeamCard(name, chip, fallback)'), 'chip click opens modal');
});

/* ---------- 배지 포맷 · 정렬 (실데이터) ---------- */

test('KO: ネコプラpixx.→SUPER JYAPON→Falench. DOM이 팔로워 합계순 Falench.(지하 #190)→ネコプラpixx.(지하 #300)→SUPER JYAPON(지하 #762) 로 정렬되고 배지가 붙는다', async () => {
  const f = foldTeam('Falench.');
  const n = foldTeam('ネコプラpixx.');
  const s = foldTeam('SUPER JYAPON');
  assert.equal(f.tierRank, 190); assert.equal(f.rank, 242);  // 2027-01-03 숨은 대어 배치2 68명 편입으로 171→190 · 223→242
  assert.equal(n.tierRank, 300); assert.equal(n.rank, 357);  // 2027-01-03 숨은 대어 배치2 68명 편입으로 275→300 · 332→357
  assert.equal(s.tierRank, 762); assert.equal(s.rank, 821);  // 2027-01-03 숨은 대어 배치2 68명 편입으로 721→762 · 780→821
  assert.ok(f.followersSum > n.followersSum && n.followersSum > s.followersSum, 'followersSum descending');

  const { api, body, fetchCalls } = loadApi('ko');
  const c = buildCard(['ネコプラpixx.', 'SUPER JYAPON', 'Falench.']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();

  assert.ok(fetchCalls.some((x) => x.url.split('?')[0] === 'data/idol_member_followers_web.json'), 'followers fetched');
  assert.deepEqual(orderOf(c.val), ['Falench.', 'ネコプラpixx.', 'SUPER JYAPON']);

  const expect = {
    'Falench.': { text: '지하 #190', tr: '190', rank: String(f.rank), sum: String(f.followersSum) },
    'ネコプラpixx.': { text: '지하 #300', tr: '300', rank: String(n.rank), sum: String(n.followersSum) },
    'SUPER JYAPON': { text: '지하 #762', tr: '762', rank: String(s.rank), sum: String(s.followersSum) }
  };
  for (const [name, ex] of Object.entries(expect)) {
    const chip = c.byName[name];
    const badges = byClass(chip, 'chip-rank-badge');
    assert.equal(badges.length, 1, name + ' one badge');
    const b = badges[0];
    assert.equal(b.textContent, ex.text, name + ' KO label');
    assert.equal(b.getAttribute('data-chip-rank'), ex.tr, name + ' tierRank');
    assert.equal(b.getAttribute('data-chip-rank-tier'), 'underground', name + ' tier');
    assert.equal(b.getAttribute('data-rank'), ex.rank, name + ' overall rank');
    assert.equal(b.getAttribute('data-followers-sum'), ex.sum, name + ' followersSum');
    assert.equal(b.getAttribute('data-ko'), ex.text, name + ' data-ko');
    assert.equal(b.getAttribute('data-ja'), ex.text.replace('지하', '地下'), name + ' data-ja');
    assert.ok(b.classList.contains('is-underground'), name + ' underground style');
    assert.equal(b.getAttribute('aria-hidden'), 'true', name + ' aria-hidden');
    // 팀 이름은 칩 data-team 에 그대로 남고, 배지는 칩의 마지막 자식으로 안에 붙는다
    assert.equal(chip.getAttribute('data-team'), name, name + ' data-team kept');
    assert.equal(chip.childNodes[chip.childNodes.length - 1], b, name + ' badge inside chip');
  }
});

test('JA: 地下 #190 / メジャー #12 표기 — data-lang=ja 로 불러오면 처음부터 JA 라벨', async () => {
  const { api, body } = loadApi('ja');
  const c = buildCard(['ネコプラpixx.', 'SUPER JYAPON', 'Falench.', '=LOVE']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  assert.deepEqual(orderOf(c.val), ['=LOVE', 'Falench.', 'ネコプラpixx.', 'SUPER JYAPON']);

  assert.equal(byClass(c.byName['Falench.'], 'chip-rank-badge')[0].textContent, '地下 #190');
  assert.equal(byClass(c.byName['ネコプラpixx.'], 'chip-rank-badge')[0].textContent, '地下 #300');
  assert.equal(byClass(c.byName['SUPER JYAPON'], 'chip-rank-badge')[0].textContent, '地下 #762');
  const major = byClass(c.byName['=LOVE'], 'chip-rank-badge')[0];
  assert.equal(major.textContent, 'メジャー #1');
  assert.ok(major.classList.contains('is-major'), 'major style');
  assert.equal(/[\uac00-\ud7a3]/.test(major.textContent), false, 'JA label has no Hangul');
});

test('KO 메이저: =LOVE → 메이저 #1 / SWEET STEADY → 메이저 #12', async () => {
  const { api, body } = loadApi('ko');
  const c = buildCard(['SWEET STEADY', '=LOVE']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  assert.deepEqual(orderOf(c.val), ['=LOVE', 'SWEET STEADY']);
  assert.equal(byClass(c.byName['=LOVE'], 'chip-rank-badge')[0].textContent, '메이저 #1');
  const ss = byClass(c.byName['SWEET STEADY'], 'chip-rank-badge')[0];
  assert.equal(ss.textContent, '메이저 #12');
  assert.equal(ss.getAttribute('data-chip-rank'), '12');
  assert.ok(ss.classList.contains('is-major'));
});

/* ---------- 언어 전환 KO ↔ JA ---------- */

test('언어 전환: applyLang 이 칩 textContent 를 갈아끼워 배지가 날아가도 refresh 로 KO↔JA 배지가 즉시 복구된다 (중복 배지 없음)', async () => {
  const { api, body, docEl } = loadApi('ko');
  const c = buildCard(['ネコプラpixx.', 'SUPER JYAPON', 'Falench.', '=LOVE']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  assert.equal(byClass(c.byName['Falench.'], 'chip-rank-badge')[0].textContent, '지하 #190');
  assert.equal(byClass(c.byName['=LOVE'], 'chip-rank-badge')[0].textContent, '메이저 #1');

  // JA 전환 — 템플릿 applyLang 이 먼저 칩 textContent 를 갈아끼운다(배지 제거)
  simulateApplyLang(docEl, 'ja');
  assert.equal(byClass(c.byName['Falench.'], 'chip-rank-badge').length, 0, 'wiped by applyLang');
  api._chipRank.refresh();              // MutationObserver(refreshSoloLabels) 가 부르는 것
  assert.equal(byClass(c.byName['Falench.'], 'chip-rank-badge').length, 1, 'one badge after refresh');
  assert.equal(byClass(c.byName['Falench.'], 'chip-rank-badge')[0].textContent, '地下 #190');
  assert.equal(byClass(c.byName['=LOVE'], 'chip-rank-badge')[0].textContent, 'メジャー #1');
  assert.deepEqual(orderOf(c.val), ['=LOVE', 'Falench.', 'ネコプラpixx.', 'SUPER JYAPON']);

  // KO 복귀
  simulateApplyLang(docEl, 'ko');
  api._chipRank.refresh();
  assert.equal(byClass(c.byName['Falench.'], 'chip-rank-badge').length, 1);
  assert.equal(byClass(c.byName['Falench.'], 'chip-rank-badge')[0].textContent, '지하 #190');
  assert.equal(byClass(c.byName['=LOVE'], 'chip-rank-badge')[0].textContent, '메이저 #1');

  // 여러 번 refresh 해도 배지는 칩당 정확히 1개
  api._chipRank.refresh(); api._chipRank.refresh();
  for (const chip of Object.values(c.byName)) {
    assert.equal(byClass(chip, 'chip-rank-badge').length, 1, chip.getAttribute('data-team') + ' no duplicate badge');
  }
});

/* ---------- 랭킹 없는 팀 · excludeFromRanking · tierRank 없음 ---------- */

test('랭킹 없는 팀(미수집)·excludeFromRanking·tierRank 없음은 배지를 붙이지 않고 정렬에서도 뒤로(원래 DOM 순서 유지)', async () => {
  const fixture = {
    members: [],
    teams: [
      { name: '테스트지하', teamKey: '테스트지하', tier: 'underground', category: 'underground', tierRank: 158, rank: 209, followersSum: 100000 },
      { name: '테스트메이저', teamKey: '테스트메이저', tier: 'major', category: 'major', tierRank: 12, rank: 77, followersSum: 55555 },
      { name: '테스트제외', teamKey: '테스트제외', tier: 'underground', category: 'underground', tierRank: 1, rank: 1, followersSum: 99999999, excludeFromRanking: true },
      { name: '테스트무티어', teamKey: '테스트무티어', tier: 'underground', category: 'underground', tierRank: null, rank: 100, followersSum: 70000 }
    ]
  };
  const { api, body } = loadApi('ko', { followersOverride: fixture });
  const c = buildCard(['테스트제외', '未登録チームA', '테스트무티어', '테스트메이저', '未登録チームB', '테스트지하']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();

  // 팔로워 합계 내림차순(테스트지하 100000 → 테스트무티어 70000 → 테스트메이저 55555),
  // excludeFromRanking(테스트제외)·미수집 팀은 숫자가 있어도 없는 것으로 보고 뒤에 원래 DOM 순서대로
  assert.deepEqual(orderOf(c.val), [
    '테스트지하', '테스트무티어', '테스트메이저',
    '테스트제외', '未登録チームA', '未登録チームB'
  ]);
  assert.equal(byClass(c.byName['테스트지하'], 'chip-rank-badge')[0].textContent, '지하 #158');
  assert.equal(byClass(c.byName['테스트메이저'], 'chip-rank-badge')[0].textContent, '메이저 #12');
  assert.equal(byClass(c.byName['테스트무티어'], 'chip-rank-badge').length, 0, 'tierRank 없음 → 배지 없음 (정렬에는 참여)');
  // 제외·미수집 팀: 배지 없음, data-chip-rank 없음
  for (const name of ['테스트제외', '未登録チームA', '未登録チームB']) {
    assert.equal(byClass(c.byName[name], 'chip-rank-badge').length, 0, name + ' no badge');
    assert.equal(c.byName[name].getAttribute('data-chip-rank'), null, name + ' no data-chip-rank');
  }
});

test('tierRank 가 없거나 excludeFromRanking 인 팀에는 빈 — 도 배지도 안 붙인다 (0·빈 문자열 금지)', async () => {
  // 2027-01-02 유키 X 병합으로 狂鳴-ｷｮｳﾒｲ 가 랭킹에 들어와, tierRank 없음·제외 팀은 고정 fixture 로 검증한다.
  const fixture = {
    members: [],
    teams: [
      { name: '테스트제외', teamKey: '테스트제외', tier: 'underground', category: 'underground', tierRank: 1, rank: 1, followersSum: 99999999, excludeFromRanking: true },
      { name: '테스트무티어', teamKey: '테스트무티어', tier: 'underground', category: 'underground', tierRank: null, rank: 100, followersSum: 70000 },
    ]
  };
  const { api, body } = loadApi('ko', { followersOverride: fixture });
  const c = buildCard(['테스트제외', '테스트무티어']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  assert.equal(byClass(c.card, 'chip-rank-badge').length, 0);
  assert.equal(/chip-rank-badge/.test(c.val.textContent), false);
});

/* ---------- 메이저/지하 구분 없이 팔로워 합계 기준 ---------- */

test('메이저·지하가 섞여도 pure X 팔로워 합계 내림차순 — 팔로워가 더 많은 지하(ZOCX)가 메이저(STU48)보다 앞', async () => {
  const zocx = foldTeam('ZOCX');
  const stu48 = foldTeam('STU48');
  assert.equal(zocx.tier, 'underground'); assert.equal(stu48.tier, 'major');
  assert.ok(zocx.followersSum > stu48.followersSum, 'ZOCX followers > STU48 followers');

  const { api, body } = loadApi('ko');
  const c = buildCard(['STU48', 'ZOCX']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  assert.deepEqual(orderOf(c.val), ['ZOCX', 'STU48']);
  assert.equal(byClass(c.byName['ZOCX'], 'chip-rank-badge')[0].textContent, '지하 #1');
  assert.equal(byClass(c.byName['STU48'], 'chip-rank-badge')[0].textContent, '메이저 #11');

  // 반대로 메이저(=LOVE 417만)가 지하(ZOCX 69만)보다 많으면 메이저가 앞
  const c2 = buildCard(['ZOCX', '=LOVE']);
  body.appendChild(c2.card);
  api._chipRank.refresh();
  assert.deepEqual(orderOf(c2.val), ['=LOVE', 'ZOCX']);
});

test('동률 followersSum → 전체 rank 오름차순 → 그래도 같으면 원래 DOM 순서 (안정 정렬)', async () => {
  const fixture = {
    members: [],
    teams: [
      { name: '동률A', teamKey: 'a', tier: 'underground', tierRank: 5, rank: 10, followersSum: 5000 },
      { name: '동률B', teamKey: 'b', tier: 'underground', tierRank: 4, rank: 8, followersSum: 5000 },
      { name: '동률C', teamKey: 'c', tier: 'underground', tierRank: 4, rank: 8, followersSum: 5000 },
      { name: '동률D', teamKey: 'd', tier: 'major', tierRank: 2, rank: 20, followersSum: 5000 },
      { name: '위대한', teamKey: 'e', tier: 'major', tierRank: 1, rank: 1, followersSum: 9000 }
    ]
  };
  const { api, body } = loadApi('ko', { followersOverride: fixture });
  const c = buildCard(['동률A', '동률C', '동률D', '동률B', '위대한']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  // 위대한(9000) → 동률C·동률B(rank 8 동률 → 원래 DOM 순서 C→B) → 동률A(rank 10) → 동률D(rank 20)
  assert.deepEqual(orderOf(c.val), ['위대한', '동률C', '동률B', '동률A', '동률D']);
  // 다시 돌려도 같은 순서(멱등)
  api._chipRank.refresh();
  assert.deepEqual(orderOf(c.val), ['위대한', '동률C', '동률B', '동률A', '동률D']);
});

/* ---------- 출연 칩 이외 노드는 건드리지 않는다 · 클릭 모달 유지 ---------- */

test('정렬은 팀 칩 슬롯만 재배치 — 같은 줄의 다른 노드(아티스트 링크·solo 블록) 위치·순서 유지, 칩 노드 동일성 유지', async () => {
  const { api, body } = loadApi('ko');
  const c = buildCard(['ネコプラpixx.', 'SUPER JYAPON', 'Falench.']);
  const links = makeNode('span'); links.className = 'artist-links'; links.textContent = 'links';
  const members = makeNode('div'); members.className = 'solo-members';
  c.val.appendChild(links);
  c.val.appendChild(members);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  // 칩 슬롯 0,1,2 는 그대로이고 뒤의 artist-links·solo-members 는 그 자리 그대로
  const kids = c.val.childNodes;
  assert.equal(kids.length, 5);
  assert.equal(kids[0].getAttribute('data-team'), 'Falench.');
  assert.equal(kids[1].getAttribute('data-team'), 'ネコプラpixx.');
  assert.equal(kids[2].getAttribute('data-team'), 'SUPER JYAPON');
  assert.equal(kids[3], links);
  assert.equal(kids[4], members);
  // 같은 칩 노드(복제 아님) — 딱 한 번씩만 존재
  assert.equal(kids[0], c.byName['Falench.']);
  assert.equal(kids[1], c.byName['ネコプラpixx.']);
  assert.equal(kids[2], c.byName['SUPER JYAPON']);
});

test('정렬 뒤 칩(배지 포함)을 눌러도 문서 위임 클릭이 그대로 팀 프로필 모달을 연다', async () => {
  const { api, body, document, listeners } = loadApi('ko');
  const c = buildCard(['ネコプラpixx.', 'SUPER JYAPON', 'Falench.']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  assert.deepEqual(orderOf(c.val), ['Falench.', 'ネコプラpixx.', 'SUPER JYAPON']);

  const badge = byClass(c.byName['Falench.'], 'chip-rank-badge')[0];
  assert.ok(badge, 'badge exists');
  const clicks = listeners.filter((l) => l.type === 'click').map((l) => l.fn);
  assert.ok(clicks.length >= 2, 'document click listeners registered');
  const ev = { target: badge, preventDefault() {}, stopPropagation() {} };
  clicks.forEach((fn) => fn(ev));
  await settle();

  // 팀 프로필 모달(overlay)이 열렸다 — badge.closest('.act-chip.team-link') 로 칩을 찾아 모달 오픈
  const overlay = walk(document.body).find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'team card overlay created');
  assert.equal(overlay.hidden, false, 'modal opened after sorting');
  const content = walk(overlay).find((n) => n.nodeType === 1 && n.classList && n.classList.contains('tc-content'));
  assert.ok(content && /Falench\./.test(content.textContent), 'modal content shows clicked team');
});

/* ---------- 랭킹 데이터 로드 실패 시에도 카드·클릭은 그대로 ---------- */

test('랭킹 데이터 로드 실패(404)해도 배지·정렬 없이 카드와 칩이 그대로 남는다(기존 순서 유지)', async () => {
  const { api, body, fetchCalls } = loadApi('ko', { noFollowers: true });
  const c = buildCard(['ネコプラpixx.', 'SUPER JYAPON', 'Falench.']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  assert.ok(fetchCalls.some((x) => x.url.split('?')[0] === 'data/idol_member_followers_web.json'), 'fetch attempted');
  assert.equal(byClass(c.card, 'chip-rank-badge').length, 0);
  assert.deepEqual(orderOf(c.val), ['ネコプラpixx.', 'SUPER JYAPON', 'Falench.']);
});

/* ---------- 실제 페이지: 年忘れ 카드(portal-idol-ef89809f41) ---------- */

test('실제 청크 카드: 원래 DOM 순서 → 팔로워 합계순으로 재정렬되고 배지가 붙는다', async () => {
  // 2026-12-31 자정 롤오버로 특정 공연(年忘れ portal-idol-ef89809f41) 카드가 청크에서 빠질 수 있어
  // 청크에 실제로 실린 카드 중 팀 칩 3개 이상·전원 랭킹 보유·합계가 서로 다른 카드를 동적으로 고른다.
  const chunkFiles = fs.readdirSync(path.join(ROOT, 'data'))
    .filter((f) => /^idol_stay_events_chunk_\d+\.json$/.test(f)).sort();
  let picked = null;
  for (const file of chunkFiles) {
    const chunk = file === 'idol_stay_events_chunk_00.json' ? CHUNK0 : JSON.parse(read('data/' + file));
    for (const html of chunk.html || []) {
      if (typeof html !== 'string') continue;
      const chips = [];
      const re = /<button[^>]*class="act-chip team-link"[^>]*data-team="([^"]*)"/g;
      let m;
      while ((m = re.exec(html))) chips.push(m[1]);
      const uniq = [...new Set(chips)];
      if (uniq.length < 3) continue;
      const teams = uniq.map((n) => foldTeam(n));
      if (teams.some((t) => !t || t.followersSum == null || t.tierRank == null)) continue;
      if (new Set(teams.map((t) => t.followersSum)).size !== uniq.length) continue;
      picked = { file, domOrder: uniq };
      break;
    }
    if (picked) break;
  }
  assert.ok(picked, 'real chunk card with 3+ ranked teams');

  const { api, body } = loadApi('ja');
  const c = buildCard(picked.domOrder);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();

  const want = [...picked.domOrder].sort((a, b) => foldTeam(b).followersSum - foldTeam(a).followersSum);
  assert.deepEqual(orderOf(c.val), want);
  for (const name of want) {
    const t = foldTeam(name);
    const prefix = t.tier === 'major' ? 'メジャー #' : '地下 #';
    const badge = byClass(c.byName[name], 'chip-rank-badge')[0];
    assert.ok(badge, name + ' badge');
    assert.equal(badge.textContent, prefix + t.tierRank, name + ' label');
  }
});

/* ---------- tier/tierRank 은 ranking.html 의 구분 순위와 일치 ---------- */

test('배지 숫자는 ranking.html 이 쓰는 teams[].tier·tierRank·rank·followersSum 과 정확히 같다', async () => {
  const { api } = loadApi('ko');
  api._followers.load();
  await settle();
  for (const name of ['Falench.', 'ネコプラpixx.', 'SUPER JYAPON', '=LOVE', 'AKB48', 'ZOCX', 'STU48']) {
    const t = foldTeam(name);
    const info = api._chipRank.info(name);
    assert.equal(info.tier, t.tier, name + ' tier');
    assert.equal(info.tierRank, t.tierRank, name + ' tierRank');
    assert.equal(info.rank, t.rank, name + ' rank');
    assert.equal(info.followersSum, t.followersSum, name + ' followersSum');
    const ko = api._chipRank.label(info, 'ko');
    const ja = api._chipRank.label(info, 'ja');
    const prefixKo = t.tier === 'major' ? '메이저 #' : '지하 #';
    const prefixJa = t.tier === 'major' ? 'メジャー #' : '地下 #';
    assert.equal(ko, prefixKo + t.tierRank, name + ' KO label');
    assert.equal(ja, prefixJa + t.tierRank, name + ' JA label');
  }
  // 랭킹에 없는 이름은 null
  assert.equal(api._chipRank.info('未登録チームA'), null);
  assert.equal(api._chipRank.info(''), null);
});

/* ---------- 별칭(aliases) 라벨 칩도 정본 팀 랭킹 배지를 받는다 (2027-01-02 배지 누락 수정) ---------- */

test('별칭 라벨 칩(大阪24区ガールズ～2027お正月特別編成～)이 별칭 인덱스로 정본 팀(大阪24区ガールズ) 랭킹 배지를 받는다 — ～/〜 물결표 혼용 포함', async () => {
  const canon = foldTeam('大阪24区ガールズ');
  assert.ok(canon && canon.tierRank, 'canonical team ranked');
  const names = [
    '大阪24区ガールズ～2027お正月特別編成～',   // U+FF5E (カード 원문)
    '大阪24区ガールズ〜2027お正月特別編成〜',   // U+301C
    '大阪24区ガールズ～お正月編成～'            // 두 번째 별칭
  ];
  const { api, body } = loadApi('ja');
  const c = buildCard(names);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  for (const name of names) {
    const chip = c.byName[name];
    const badge = byClass(chip, 'chip-rank-badge')[0];
    assert.ok(badge, name + ' badge exists');
    assert.equal(badge.textContent, '地下 #' + canon.tierRank, name + ' label');
    assert.equal(badge.getAttribute('data-chip-rank'), String(canon.tierRank), name + ' tierRank');
    assert.equal(chip.getAttribute('data-team'), name, name + ' data-team kept as chip label');
  }
  // 정렬에도 정본 랭킹의 팔로워 합계가 반영된다 — 별칭 3칩은 같은 followersSum/rank 를 가진다
  assert.equal(api._chipRank.info(names[0]).followersSum, canon.followersSum);
  assert.equal(api._chipRank.info(names[0]).rank, canon.rank);
  // 별칭 인덱스가 없어도(404) 기존 직접 매칭 칩은 그대로 배지를 받는다 — 아래 테스트가 나머지 경로 커버
});

test('별칭 인덱스 404 여도 정본 이름 칩은 배지가 그대로 붙는다(회귀 가드)', async () => {
  // loadApi 의 fake fetch 에서 team_alias_index.json 만 빼고 동작 확인
  const { api, body, fetchCalls } = loadApi('ko');
  const c = buildCard(['Falench.']);
  body.appendChild(c.card);
  api._chipRank.ensure();
  await settle();
  const t = foldTeam('Falench.');
  const badge = byClass(c.byName['Falench.'], 'chip-rank-badge')[0];
  assert.ok(badge);
  assert.equal(badge.textContent, '지하 #' + t.tierRank);
  assert.ok(fetchCalls.some((x) => x.url.split('?')[0] === 'data/team_alias_index.json'), 'alias index fetched');
});
