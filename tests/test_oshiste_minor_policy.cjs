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
 * 🔒 미성년 멤버 기준 · 초등학생 개인정보 보호 (#114969 · #114992) — 2026-12-30
 *  - hidePhotosAndMemberX 팀(天神娘 · BABY HEART): 팀 사진 · 멤버 사진 · 멤버 X 링크를 모달에서 싣지 않는다.
 *  - 혼합 팀(ハロプロ研修生 · EBiDAN NEXT): 초등학생 멤버 개인만 사진 · X 링크를 싣지 않는다.
 *  - 초등학생 멤버가 1명 이상 있는 팀 모달에는 보호 안내 문구(.tc-privacy-notice)를 보여 준다.
 */

const PT_JA = '小学生メンバーのプライバシー保護のため、写真とメンバーのXリンクは掲載していません。';
const PT_KO = '초등학생 멤버의 개인정보 보호를 위해 사진과 멤버 X 링크는 싣지 않습니다.';
const PT_MIX_JA = '小学生メンバーのプライバシー保護のため、メンバー個人の写真とXリンクは掲載していません。';
const PT_MIX_KO = '초등학생 멤버의 개인정보 보호를 위해 멤버 개인의 사진과 X 링크는 싣지 않습니다.';

function normName(text) {
  return String(text || '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
}
const teamByNorm = new Map(TEAMS.teams.map((t) => [normName(t.name), t]));
const lookup = (name) => teamByNorm.get(normName(name)) || null;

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
function byTag(root, tag) {
  return walk(root).filter((n) => n.nodeType === 1 && n.tagName === tag.toUpperCase());
}

function loadTeamCard(lang) {
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': SOCIAL,
    'data/idol_member_followers_web.json': JSON.parse(read('data/idol_member_followers_web.json'))
  };
  const fetchFake = (url) => {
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
  return { api: ctx.window.OshisteTeamCard, document };
}

const flush = () => new Promise((resolve) => setImmediate(resolve));

async function openModal(api, document, name) {
  api.open(name, null, {});
  await flush(); await flush(); await flush(); await flush(); await flush(); await flush();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'team-card-overlay');
  return overlay;
}

/* ---------- 정적 확인 ---------- */

test('team-card.js: 초등학생 보호 안내 문구 · 필터 로직이 있다', () => {
  for (const needle of [PT_JA, PT_KO, 'tc-privacy-notice', 'privacyNoticeText', 'data-privacy-notice',
    'hidePhotosAndMemberX', 'excludeFromRanking === true', 'excludeFromPromotion === true']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  assert.ok(CSS.includes('.tc-privacy-notice'), 'team-card.css :: .tc-privacy-notice');
  // 캐시 버스터: 템플릿·페이지·랭킹 모두 ≥ 20261230a
  const RANKING = read('ranking.html');
  for (const html of [TPL, PAGE, RANKING]) {
    const js = (html.match(/assets\/team-card\.js\?v=([\w-]+)/) || [])[1];
    const css = (html.match(/assets\/team-card\.css\?v=([\w-]+)/) || [])[1];
    assert.ok(js && js >= '20261230a', 'team-card.js v ' + js);
    assert.ok(css && css >= '20261230a', 'team-card.css v ' + css);
  }
});

test('데이터: 天神娘 · BABY HEART · ハロプロ研修生 · EBiDAN NEXT 보호 스키마', () => {
  for (const name of ['天神娘', 'BABY HEART']) {
    const t = lookup(name);
    assert.ok(t, name);
    assert.equal(t.hidePhotosAndMemberX, true, name + ' hidePhotosAndMemberX');
    assert.equal(t.photo || '', '', name + ' team photo');
    assert.equal(t.privacyNotice.ja, PT_JA, name);
    assert.equal(t.privacyNotice.ko, PT_KO, name);
    for (const m of t.memberProfiles || []) {
      assert.equal(m.excludeFromRanking, true, name + ' ' + m.name);
      assert.equal(m.excludeFromPromotion, true, name + ' ' + m.name);
      assert.equal(m.photo || '', '', name + ' ' + m.name + ' photo');
      assert.equal(m.xUrl || '', '', name + ' ' + m.name + ' xUrl');
    }
  }
  for (const name of ['ハロプロ研修生', 'EBiDAN NEXT']) {
    const t = lookup(name);
    assert.ok(t, name);
    assert.notEqual(t.hidePhotosAndMemberX, true, name);
    assert.equal(t.privacyNotice.ja, PT_MIX_JA, name);
    assert.equal(t.privacyNotice.ko, PT_MIX_KO, name);
    const flagged = (t.memberProfiles || []).filter((m) => m.excludeFromRanking === true);
    assert.ok(flagged.length > 0, name + ' has elementary members');
    for (const m of flagged) {
      assert.equal(m.excludeFromPromotion, true, name + ' ' + m.name);
      assert.equal(m.photo || '', '', name + ' ' + m.name + ' photo');
      assert.equal(m.xUrl || '', '', name + ' ' + m.name + ' xUrl');
    }
  }
});

/* ---------- 모달: 초등학생 팀(天神娘 · BABY HEART) ---------- */

test('모달(天神娘 · KO): 팀 사진·멤버 사진·멤버 X 링크 없음 + 보호 안내 문구', async () => {
  const { api, document } = loadTeamCard('ko');
  const overlay = await openModal(api, document, '天神娘');
  const notice = byClass(overlay, 'tc-privacy-notice');
  assert.equal(notice.length, 1, 'privacy notice shown once');
  assert.equal(notice[0].textContent, PT_KO);
  assert.equal(notice[0].getAttribute('data-privacy-notice'), '1');
  // 팀 사진 없음(tc-ava img 에 src 없음 · 폴백 이니셜)
  const ava = byClass(overlay, 'tc-ava')[0];
  assert.ok(ava, 'tc-ava');
  assert.equal(byTag(ava, 'img').filter((i) => i.src).length, 0, 'no team photo img src');
  // 멤버 5명 · 사진·X 링크 없음
  const items = byClass(overlay, 'tc-mp-item');
  assert.equal(items.length, 5);
  for (const it of items) {
    assert.equal(byTag(it, 'img').filter((i) => i.src).length, 0, 'no member photo');
    assert.equal(byClass(it, 'tc-mp-x').length, 0, 'no member X link');
  }
  // 멤버 이름은 그대로 보인다(팀 이름·명단은 노출)
  const names = byClass(overlay, 'tc-mp-name').map((n) => n.textContent);
  assert.deepEqual(names, ['고지마 카에데', '노노시타 리코', '미야지마 히나', '나기사 코코나', '하나판만']);
  // 개인 X 링크(x.com/<handle>)가 모달 어디에도 없다
  const hrefs = walk(overlay).map((n) => n.href || '').filter(Boolean);
  assert.equal(hrefs.some((h) => /^https:\/\/(x|twitter)\.com\/(?!search)/i.test(h)), false, 'no member X profile href');
});

test('모달(天神娘 · JA): 일본어 보호 안내 문구', async () => {
  const { api, document } = loadTeamCard('ja');
  const overlay = await openModal(api, document, '天神娘');
  const notice = byClass(overlay, 'tc-privacy-notice');
  assert.equal(notice.length, 1);
  assert.equal(notice[0].textContent, PT_JA);
  assert.equal(byClass(overlay, 'tc-mp-x').length, 0);
  assert.equal(byTag(byClass(overlay, 'tc-ava')[0], 'img').filter((i) => i.src).length, 0);
});

test('모달(BABY HEART): 멤버 개인 X 링크·사진 없음 + 보호 안내 문구', async () => {
  for (const lang of ['ko', 'ja']) {
    const { api, document } = loadTeamCard(lang);
    const overlay = await openModal(api, document, 'BABY HEART');
    const notice = byClass(overlay, 'tc-privacy-notice');
    assert.equal(notice.length, 1, lang + ' notice');
    assert.equal(notice[0].textContent, lang === 'ja' ? PT_JA : PT_KO);
    const items = byClass(overlay, 'tc-mp-item');
    assert.equal(items.length, 4, lang + ' member grid');
    for (const it of items) {
      assert.equal(byTag(it, 'img').filter((i) => i.src).length, 0, lang + ' no member photo');
      assert.equal(byClass(it, 'tc-mp-x').length, 0, lang + ' no member X link');
    }
    assert.equal(byClass(overlay, 'tc-ava').length, 1);
    assert.equal(byTag(byClass(overlay, 'tc-ava')[0], 'img').filter((i) => i.src).length, 0);
    // 멤버 개인 X 핸들 4건(miyuyun2424 등)이 모달에 없다
    const html = walk(overlay).map((n) => (n.href || '') + ' ' + (n.textContent || '')).join('\n');
    for (const h of ['miyuyun2424', 'y_u_r_a1118', 'ochui_channel', 'yua19127']) {
      assert.equal(html.includes(h), false, lang + ' ' + h);
    }
  }
});

/* ---------- 모달: 혼합 팀(ハロプロ研修生 · EBiDAN NEXT) ---------- */

test('모달(ハロプロ研修生): 팀 사진은 유지 · 초등학생 멤버 개인만 제외 표시 + 보호 안내 문구', async () => {
  const { api, document } = loadTeamCard('ja');
  const overlay = await openModal(api, document, 'ハロプロ研修生');
  const notice = byClass(overlay, 'tc-privacy-notice');
  assert.equal(notice.length, 1);
  assert.equal(notice[0].textContent, PT_MIX_JA);
  // 혼합 팀은 팀 사진 유지(hidePhotosAndMemberX 아님)
  const avaImg = byTag(byClass(overlay, 'tc-ava')[0], 'img').filter((i) => i.src);
  assert.equal(avaImg.length, 1, 'team photo kept for mixed team');
  assert.ok(avaImg[0].src.includes('assets/teams/'));
  const items = byClass(overlay, 'tc-mp-item');
  assert.equal(items.length, 19);
  // 초등학생 멤버는 이니셜 아바타(사진 없음), 중학생 이상 멤버도 사진 데이터 없음
  for (const it of items) {
    assert.equal(byTag(it, 'img').filter((i) => i.src).length, 0);
    assert.equal(byClass(it, 'tc-mp-x').length, 0);
  }
});

test('모달(EBiDAN NEXT): 149명 전원 · 초등학생 22명 표시 · 보호 안내 문구', async () => {
  const { api, document } = loadTeamCard('ko');
  const overlay = await openModal(api, document, 'EBiDAN NEXT');
  const notice = byClass(overlay, 'tc-privacy-notice');
  assert.equal(notice.length, 1);
  assert.equal(notice[0].textContent, PT_MIX_KO);
  const items = byClass(overlay, 'tc-mp-item');
  assert.equal(items.length, 149);
  assert.equal(byClass(overlay, 'tc-mp-x').length, 0);
  for (const it of items) {
    assert.equal(byTag(it, 'img').filter((i) => i.src).length, 0);
  }
  // 별칭 행(Not Found) 모달에도 같은 보호 안내
  await openModal(api, document, 'Not Found');
  const notice2 = byClass(overlay, 'tc-privacy-notice');
  assert.equal(notice2.length, 1);
  assert.equal(notice2[0].textContent, PT_MIX_KO);
});

test('모달(대조군): 초등학생 멤버가 없는 팀은 보호 안내 문구가 없다', async () => {
  const control = TEAMS.teams.find((t) => (t.memberProfiles || []).length > 0 && !t.privacyNotice &&
    !t.hidePhotosAndMemberX && !(t.memberProfiles || []).some((m) => m.excludeFromRanking === true || m.excludeFromPromotion === true));
  assert.ok(control, 'control team without elementary members');
  const { api, document } = loadTeamCard('ko');
  const overlay = await openModal(api, document, control.name);
  assert.equal(byClass(overlay, 'tc-privacy-notice').length, 0, control.name);
});

/* ---------- 단독 카드 멤버 블록: 필터 방어(데이터에 남아도 싣지 않는다) ---------- */

test('solo-members: 초등학생 표시 멤버는 photo·xUrl 이 있어도 싣지 않는다', () => {
  const { api } = loadTeamCard('ko');
  const team = {
    name: '테스트팀',
    memberProfiles: [
      { name: '초등생', nameKo: '초등생', photo: 'assets/teams/should-not-show.webp', xUrl: 'https://x.com/elem_kid', excludeFromRanking: true, excludeFromPromotion: true },
      { name: '중학생', nameKo: '중학생', photo: 'assets/teams/ok.webp', xUrl: 'https://x.com/mid_ok' }
    ]
  };
  const box = api._solo.build(team);
  assert.ok(box, 'solo member block');
  const items = byClass(box, 'solo-member');
  assert.equal(items.length, 2);
  assert.equal(byTag(items[0], 'img').filter((i) => i.src).length, 0, 'elementary photo dropped');
  assert.equal(byClass(items[0], 'solo-member-x').length, 0, 'elementary xUrl dropped');
  assert.equal(items[0].getAttribute('data-m-x'), '');
  const imgs = byTag(items[1], 'img').filter((i) => i.src);
  assert.equal(imgs.length, 1);
  assert.equal(imgs[0].src, 'assets/teams/ok.webp');
  const xs = byClass(items[1], 'solo-member-x');
  assert.equal(xs.length, 1);
  assert.equal(xs[0].href, 'https://x.com/mid_ok');
  // hidePhotosAndMemberX 팀은 전원 사진·X 링크를 싣지 않는다
  const hidden = api._solo.build({
    name: '전체초등팀', hidePhotosAndMemberX: true,
    memberProfiles: [{ name: '아이', photo: 'assets/teams/kid.webp', xUrl: 'https://x.com/kid_x' }]
  });
  const hi = byClass(hidden, 'solo-member');
  assert.equal(byTag(hi[0], 'img').filter((i) => i.src).length, 0);
  assert.equal(byClass(hi[0], 'solo-member-x').length, 0);
});
