/* -*- coding: utf-8 -*-
 * 📸 Red Radiance · 東京CuteCute 겸임 3명 단독 사진 교체 + 📊 팀 모달 멤버 SNS 합계순 정렬
 *    (2027-01-02 세나님 #126910 「팀안에서도 에스엔에스 숫자 합이 제일 많은 숫자 순으로 앞에 세워줘」)
 *
 * 1) 사진 교체 — 공식 사이트 gceinc.net(株式会社グッドチョイスエンタテインメント) 멤버 페이지의
 *    単独 아ー写(614×960)에서 얼굴 중심 300×300 정사각 크롭 → WebP(q82).
 *      · Red Radiance: 柚谷双葉 m4 · 西萌葉 m5 · 小見山沙空 m6  (빨간 의상 단독 컷)
 *      · 東京CuteCute: 西萌葉 m4 · 小見山沙空 m5 · 柚谷双葉 m6  (파란/라벤더 의상 단독 컷)
 *    이전의 2분할 콜라주(redradiance-m5/m6 · cutecute-m4/m5/m6)와 흰 의상(m4)이 공식 단독 컷으로 바뀌었다.
 * 2) 데이터: memberProfiles 에 photoSource "official_site" · photoSourceUrl 기록. 원본 배열 순서는 그대로.
 * 3) 정렬: 팀 모달 「メンバー」 그리드 표시 순서만 SNS 팔로워 합계(수집된 X + IG + TT 실측합) 내림차순.
 *    미수집은 뒤 · 동률·전부 미수집은 기존 공식 순서 유지 · 데이터 배열은 불변.
 */

const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const sha256 = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

const TEAM_CARD = read('assets/team-card.js');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const PROFILES = JSON.parse(read('data/idol_team_profiles.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const MEMBER_SNS = JSON.parse(read('data/idol_member_sns_web.json'));
const SNS_NOT_FOUND = JSON.parse(read('data/sns_not_found.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));

/* ---------- 사진 교체 기대값 (2027-01-02, 공식 gceinc.net) ---------- */

const OFFICIAL = 'https://gceinc.net/wp/wp-content/uploads/';
const PHOTO_SPECS = [
  { asset: 'assets/teams/redradiance-m4.webp', team: 'Red Radiance', member: '柚谷双葉',
    url: OFFICIAL + '2025/03/img_red_radiance_futaba_20260512.webp',
    oldSha: '0ca0f2ee2c493df07744071fb03e79b74033acfdbcd4ece500f341e988067df3',
    newSha: '64c2e06187084f5d5e66fb6fa91244084515bc36c83e6d98103ccd443305183c' },
  { asset: 'assets/teams/redradiance-m5.webp', team: 'Red Radiance', member: '西萌葉',
    url: OFFICIAL + '2025/03/img_red_radiance_moeha_20260512.webp',
    oldSha: '9d8a0d308eab25052f69f882b224303a804883954d8a4f49a326713d6151dd73',
    newSha: '180c6ab8478b8771faf0aa4bc68238ea5b96a4bd48ce8455ee829419f19afb04' },
  { asset: 'assets/teams/redradiance-m6.webp', team: 'Red Radiance', member: '小見山沙空',
    url: OFFICIAL + '2025/03/img_red_radiance_sara_20260512.webp',
    oldSha: '735ab9427dd7cc98e7076e1876cf7308c2e5a3cc8d97d4920a2651e1e8cdc135',
    newSha: '77fe7a0e355f8e1d2caddcb972f4952d18bbad0a6f9766b620a81d9f38dac089' },
  { asset: 'assets/teams/cutecute-m4.webp', team: '東京CuteCute', member: '西萌葉',
    url: OFFICIAL + '2024/10/img_tcc_talent_20260910_moeha.webp',
    oldSha: '86fe002b858268153e6366ec8a36a55de1bd1e2dfa0173c6a660e067f2bd134e',
    newSha: 'd83127446ab4e844b815d140b83d10f9b0c8638e0c9e31023c04d2c4f0ec804a' },
  { asset: 'assets/teams/cutecute-m5.webp', team: '東京CuteCute', member: '小見山沙空',
    url: OFFICIAL + '2024/10/img_tcc_talent_20251010_sara.webp',
    oldSha: '607c190258b3252f2bc8e113dca1aeb692821c689f53ad7b352b6e98bf9d9dff',
    newSha: '9c571238a7c81454c648506a9557be1b76d24ffd10058544520dd4611efb764c' },
  { asset: 'assets/teams/cutecute-m6.webp', team: '東京CuteCute', member: '柚谷双葉',
    url: OFFICIAL + '2024/10/img_tcc_talent_20260910_futaba.webp',
    oldSha: '3547fb9ffdb6d9b52300a5c63d23118b6ab13453f3229e41aefff129f7a76fdb',
    newSha: '73f369813acaaad4dabfc069acaecbaf0dd07bf9fc859db226ace3ec1b2f7d80' }
];

/* WebP 컨테이너에서 가로·세로를 읽는다(Pillow 없이, 표준 라이브러리만). */
function webpSize(buf) {
  assert.equal(buf.toString('ascii', 0, 4), 'RIFF', 'RIFF');
  assert.equal(buf.toString('ascii', 8, 12), 'WEBP', 'WEBP');
  const fourcc = buf.toString('ascii', 12, 16);
  let w = 0, h = 0;
  if (fourcc === 'VP8 ') {
    assert.deepEqual([...buf.subarray(23, 26)], [0x9d, 0x01, 0x2a], 'VP8 start code');
    w = buf.readUInt16LE(26) & 0x3fff;
    h = buf.readUInt16LE(28) & 0x3fff;
  } else if (fourcc === 'VP8L') {
    assert.equal(buf[20], 0x2f, 'VP8L signature');
    const bits = buf.readUInt32LE(21);
    w = (bits & 0x3fff) + 1;
    h = ((bits >> 14) & 0x3fff) + 1;
  } else if (fourcc === 'VP8X') {
    w = 1 + buf.readUIntLE(24, 3);
    h = 1 + buf.readUIntLE(27, 3);
  } else {
    assert.fail('unknown WebP chunk ' + fourcc);
  }
  return { fourcc, w, h };
}

function teamOf(teamsDoc, name) {
  const t = teamsDoc.teams.find((x) => x.name === name);
  assert.ok(t, name + ' in idol_teams.json');
  return t;
}
function profOf(name) {
  const t = PROFILES.teams.find((x) => x.name === name);
  assert.ok(t, name + ' in idol_team_profiles.json');
  return t;
}

/* ---------- 1. 사진 에셋: 300×300 WebP · 공식 단독 컷 해시 · 이전 콜라주와 다름 ---------- */

test('사진 에셋 6장: 300×300 WebP · 새 해시(공식 단독 컷) · 이전 콜라주/흰 옷 해시와 다름', () => {
  for (const s of PHOTO_SPECS) {
    const buf = fs.readFileSync(path.join(ROOT, s.asset));
    const size = webpSize(buf);
    assert.equal(size.w, 300, s.asset + ' width');
    assert.equal(size.h, 300, s.asset + ' height');
    const sha = sha256(buf);
    assert.equal(sha, s.newSha, s.asset + ' sha256 = 공식 단독 컷 크롭');
    assert.notEqual(sha, s.oldSha, s.asset + ' replaced (not the old collage / white costume)');
    assert.ok(buf.length > 6000 && buf.length < 60000, s.asset + ' size sane: ' + buf.length);
  }
});

test('데이터: memberProfiles 6명 photoSource=official_site · photoSourceUrl=gceinc.net (idol_teams · idol_team_profiles 동일)', () => {
  for (const s of PHOTO_SPECS) {
    for (const doc of [TEAMS, PROFILES]) {
      const t = (doc === TEAMS ? teamOf(TEAMS, s.team) : profOf(s.team));
      const mp = t.memberProfiles.find((m) => m.name === s.member);
      assert.ok(mp, s.team + ' ' + s.member + ' memberProfile');
      assert.equal(mp.photo, s.asset, s.team + ' ' + s.member + ' photo path');
      assert.equal(mp.photoSource, 'official_site', s.team + ' ' + s.member + ' photoSource');
      assert.equal(mp.photoSourceUrl, s.url, s.team + ' ' + s.member + ' photoSourceUrl');
    }
  }
  // 금지 출처 없음
  for (const s of PHOTO_SPECS) {
    assert.equal(/idol-report\.com|liveidol\.blog/.test(s.url), false, 'no forbidden source');
  }
});

test('데이터: memberProfiles 원본 배열 순서는 그대로(공식 순서) — 정렬은 프론트 렌더링만', () => {
  assert.deepEqual(teamOf(TEAMS, 'Red Radiance').memberProfiles.map((m) => m.name),
    ['Chara', '茉音華', '星宮ほのか', '柚谷双葉', '西萌葉', '小見山沙空']);
  assert.deepEqual(profOf('Red Radiance').memberProfiles.map((m) => m.name),
    ['Chara', '茉音華', '星宮ほのか', '柚谷双葉', '西萌葉', '小見山沙空']);
  assert.deepEqual(teamOf(TEAMS, '東京CuteCute').memberProfiles.map((m) => m.name),
    ['桃宮唯花', '白瀬みれい', '柴田理名', '西萌葉', '小見山沙空', '柚谷双葉', '有栖れる']);
  assert.deepEqual(profOf('東京CuteCute').memberProfiles.map((m) => m.name),
    ['桃宮唯花', '白瀬みれい', '柴田理名', '西萌葉', '小見山沙空', '柚谷双葉', '有栖れる']);
});

/* ---------- 테스트 하네스 (다른 팀 모달 테스트와 같은 vm 스텁) ---------- */

function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1,
    tagName: String(tag || 'div').toUpperCase(),
    id: '', hidden: false, attrs: {}, dataset: {}, style: {}, href: '',
    childNodes: [], parentNode: null,
    _text: text == null ? '' : String(text), _inner: null, offsetWidth: 0,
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
    'data/idol_member_followers_web.json': o.followers || FOLLOWERS,
    'data/idol_member_sns_web.json': o.memberSns || MEMBER_SNS,
    'data/sns_not_found.json': SNS_NOT_FOUND
  };
  const fetchFake = (url) => {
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
  return { api: ctx.window.OshisteTeamCard, document };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 16; i++) await flush(); }

async function openModal(lang, name, opts) {
  const { api, document } = loadTeamCard(lang, opts);
  api.open(name, null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay for ' + name);
  return { api, overlay };
}
const modalNames = (overlay) => byClass(overlay, 'tc-mp-name').map((n) => n.textContent);
const modalImgs = (overlay) => byClass(overlay, 'tc-mp-ava').map((ava) => byTag(ava, 'img')[0].src);

/* ---------- 2. 정적: 정렬 헬퍼가 team-card.js 에 있고 페이지가 최신 버전을 쓴다 ---------- */

test('team-card.js: memberSnsTotal · sortMemberProfilesBySns · renderMemberProfiles 에서 정렬 호출', () => {
  for (const needle of ['function memberSnsTotal', 'function sortMemberProfilesBySns', 'list = sortMemberProfilesBySns(list, team)', 'sortProfiles: sortMemberProfilesBySns']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  for (const rel of ['ranking.html', 'idol-stay.html', 'config/idol_stay_template.html']) {
    assert.ok(read(rel).includes('assets/team-card.js?v=20270102e'), rel + ' :: team-card.js v=20270102a');
  }
});

/* ---------- 3. 렌더: Red Radiance — 西萌葉 1번, 小見山沙空 3번 (Chara 2번) ---------- */

test('모달(JA) Red Radiance: SNS 합계순 — 西萌葉(131,458) → Chara(54,524) → 小見山沙空(20,854) → 星宮ほのか → 柚谷双葉 → 茉音華', async () => {
  const { overlay } = await openModal('ja', 'Red Radiance');
  const names = modalNames(overlay);
  assert.deepEqual(names, ['西萌葉', 'Chara', '小見山沙空', '星宮ほのか', '柚谷双葉', '茉音華']);
  // 西萌葉 1번 · 小見山沙空 3번 (Chara 의 TT 49,482 가 합계 54,524 로 2번)
  assert.equal(names[0], '西萌葉');
  assert.equal(names[2], '小見山沙空');
  // 사진도 같은 순서: m5(西萌葉) · m1(Chara) · m6(小見山沙空) · m3(星宮ほのか) · m4(柚谷双葉) · m2(茉音華)
  assert.deepEqual(modalImgs(overlay), [
    'assets/teams/redradiance-m5.webp', 'assets/teams/redradiance-m1.webp', 'assets/teams/redradiance-m6.webp',
    'assets/teams/redradiance-m3.webp', 'assets/teams/redradiance-m4.webp', 'assets/teams/redradiance-m2.webp'
  ]);
  // 표시 칸 6개 그대로 · 이름과 사진 짝이 맞는다
  assert.equal(byClass(overlay, 'tc-mp-item').length, 6);
  const first = byClass(overlay, 'tc-mp-item')[0];
  assert.equal(byClass(first, 'tc-mp-name')[0].textContent, '西萌葉');
  assert.equal(byTag(byClass(first, 'tc-mp-ava')[0], 'img')[0].src, 'assets/teams/redradiance-m5.webp');
  // 西萌葉 배지 = X 5,573 · IG 2,519 · TT 12.3万 (합계의 근거)
  const pills = byClass(first, 'tc-mp-rank');
  assert.deepEqual(pills.map((p) => p.getAttribute('data-plat')), ['x', 'instagram', 'tiktok']);
  assert.ok(pills[2].textContent.includes('12.3万'), pills[2].textContent);
});

test('모달(KO) Red Radiance: 한국어 이름도 같은 SNS 합계순', async () => {
  const { overlay } = await openModal('ko', 'Red Radiance');
  assert.deepEqual(modalNames(overlay), ['니시모에하', 'Chara', '코미야마사소라', '호시미야호노카', '유즈타니소하', '마츠오토하나']);
});

test('모달(JA) 東京CuteCute: 겸임 3명도 합계순 — 西萌葉 → 小見山沙空 → 桃宮唯花 → 柚谷双葉 → 白瀬みれい → 有栖れる → 柴田理名', async () => {
  const { overlay } = await openModal('ja', '東京CuteCute');
  // 2027-01-02 IMG_5671·5672: 西萌葉(131,458)·小見山沙空(20,854) 은 이 팀 memberProfiles 에 IG/TT URL 이 없어도
  // idol_member_sns.json 실측값으로 합계를 계산해 1·2등이 된다(이전엔 X 값만으로 비교).
  assert.deepEqual(modalNames(overlay), ['西萌葉', '小見山沙空', '桃宮唯花', '柚谷双葉', '白瀬みれい', '有栖れる', '柴田理名']);
  // 새 단독 컷(파란/라벤더 의상) 이걸 그대로 쓴다
  assert.deepEqual(modalImgs(overlay), [
    'assets/teams/cutecute-m4.webp', 'assets/teams/cutecute-m5.webp', 'assets/teams/cutecute-m1.webp',
    'assets/teams/cutecute-m6.webp', 'assets/teams/cutecute-m2.webp', 'assets/teams/cutecute-m7.webp',
    'assets/teams/cutecute-m3.webp'
  ]);
});

/* ---------- 4. 규칙: 동률 · 미수집 · 전부 미수집 팀은 기존 공식 순서 유지 ---------- */

test('모달: 전부 미수집 팀(ARIStoCRAT)은 기존 공식 순서 그대로', async () => {
  const team = teamOf(TEAMS, 'ARIStoCRAT');
  assert.equal(team.memberProfiles.every((m) => { const h = String(m.xUrl || '').toLowerCase().split('/').pop(); return !MEMBER_SNS.members.some((r) => String(r.handle || '').toLowerCase() === h); }), true);
  const { overlay } = await openModal('ja', 'ARIStoCRAT');
  assert.deepEqual(modalNames(overlay), team.memberProfiles.map((m) => m.name));
});

test('정렬 규칙(합성 데이터): 합계 내림차순 · 동률은 공식 순서 · 미수집은 뒤로 · 링크 없어도 레코드 실측값은 합계에 포함', async () => {
  const teams = JSON.parse(JSON.stringify(TEAMS));
  teams.teams.push({
    name: '정렬 테스트 팀', nameKo: '정렬 테스트 팀', base: '東京',
    memberProfiles: [
      { name: 'A', nameKo: 'A', xUrl: 'https://x.com/sort_a' },                                  // 100
      { name: 'B', nameKo: 'B', xUrl: 'https://x.com/sort_b' },                                  // 100 (동률)
      { name: 'C', nameKo: 'C' },                                                                // 미수집
      { name: 'D', nameKo: 'D', xUrl: 'https://x.com/sort_d' },                                  // 300
      { name: 'F', nameKo: 'F', xUrl: 'https://x.com/sort_f' }                                   // 50 + IG 999,999 (링크 없어도 실측값 포함)
    ]
  });
  const memberSns = JSON.parse(JSON.stringify(MEMBER_SNS));
  memberSns.members.push(
    { handle: 'sort_a', x: 100, instagram: null, tiktok: null },
    { handle: 'sort_b', x: 100, instagram: null, tiktok: null },
    { handle: 'sort_d', x: 300, instagram: null, tiktok: null },
    { handle: 'sort_f', x: 50, instagram: 999999, tiktok: null }
  );
  const { overlay } = await openModal('ja', '정렬 테스트 팀', { teams, memberSns });
  assert.deepEqual(modalNames(overlay), ['F', 'D', 'A', 'B', 'C']);
});

test('정렬 규칙(결승): A 가 IG 링크를 가지면 IG 실측값도 합계에 더해진다', async () => {
  const teams = JSON.parse(JSON.stringify(TEAMS));
  teams.teams.push({
    name: '정렬 테스트 팀2', nameKo: '정렬 테스트 팀2', base: '東京',
    memberProfiles: [
      { name: 'A', nameKo: 'A', xUrl: 'https://x.com/sort_a', instagramUrl: 'https://www.instagram.com/sort_a/' },
      { name: 'D', nameKo: 'D', xUrl: 'https://x.com/sort_d' }
    ]
  });
  const memberSns = JSON.parse(JSON.stringify(MEMBER_SNS));
  memberSns.members.push(
    { handle: 'sort_a', x: 100, instagram: 250, tiktok: null },
    { handle: 'sort_d', x: 300, instagram: null, tiktok: null }
  );
  const { overlay } = await openModal('ja', '정렬 테스트 팀2', { teams, memberSns });
  // A = 100 + 250 = 350 > D 300
  assert.deepEqual(modalNames(overlay), ['A', 'D']);
});
