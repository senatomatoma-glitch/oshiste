const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const CHEKI = JSON.parse(read('data/team_cheki_prices.json'));
const BOARDS = JSON.parse(read('data/oshi_boards.json'));
const VIDEOS = JSON.parse(read('data/team_videos.json'));

/*
 * おちゃメンタル☆パーティー 소개글 줄바꿈 (2027-01-01)
 *  - iOS Safari 는 word-break: auto-phrase 미지원 → keep-all 폴백에서 overflow-wrap: break-word 가
 *    「アイドルグルー / プ」「ハイテンショ / ン元気」처럼 글자 중간을 끊었다.
 *  - team-card.js 공통 헬퍼가 같은 문자군(アイドルグループ · ハイテンション · 大阪府)은 통째로 두고
 *    문자군이 바뀌는 낱말 경계에만 <wbr> 를 넣는다.
 *  - 멤버 카드는 공식 6명(마스코트 おちゃめぼしくん·졸업 甘野もも 제외 · 신멤버 椎名みく 포함 · 青羽こすず IG/TT).
 */

const BIO_JA = 'おちゃメンタル☆パーティーは大阪府を拠点に活動するアイドルグループ。ひとことで言うと「楽しいハイテンション元気」。現在6人で活動中。';

function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1, tagName: String(tag || 'div').toUpperCase(), id: '', hidden: false, attrs: {}, dataset: {},
    style: {}, href: '', src: '', childNodes: [], parentNode: null, _text: text == null ? '' : String(text), _inner: null, offsetWidth: 0,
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
    addEventListener() {}, removeEventListener() {}, querySelectorAll() { return []; }, querySelector() { return null; },
    contains() { return false; }, focus() {}, closest() { return null; }, remove() {}
  };
  return node;
}
function walk(node, out) { (out = out || []).push(node); (node.childNodes || []).forEach((c) => walk(c, out)); return out; }
function byClass(root, cls) { return walk(root).filter((n) => n.nodeType === 1 && String(n.className || '').split(/\s+/).includes(cls)); }
function byTag(root, tag) { return walk(root).filter((n) => n.nodeType === 1 && n.tagName === String(tag).toUpperCase()); }

function loadTeamCard(lang) {
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': VIDEOS,
    'data/oshi_boards.json': BOARDS,
    'data/team_cheki_prices.json': CHEKI,
    'data/team_social.json': SOCIAL,
    'data/idol_member_followers_web.json': FOLLOWERS
  };
  const fetchFake = (url) => {
    const base = String(url).split('?')[0];
    if (!Object.prototype.hasOwnProperty.call(docs, base)) return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) });
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(docs[base]) });
  };
  const body = makeNode('body');
  const docEl = makeNode('html');
  docEl.attrs['data-lang'] = lang;
  const document = {
    body, readyState: 'complete', documentElement: docEl,
    getElementById() { return null; }, querySelector() { return null; }, querySelectorAll() { return []; },
    createElement(tag) { return makeNode(tag); },
    createTextNode(t) { return { nodeType: 3, textContent: String(t == null ? '' : t), childNodes: [] }; },
    addEventListener() {}, removeEventListener() {}, contains() { return false; }
  };
  const store = {};
  const ctx = {
    console, document,
    localStorage: { getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; }, setItem(k, v) { store[k] = String(v); }, removeItem(k) { delete store[k]; } },
    fetch: fetchFake, setTimeout() { return 1; }, clearTimeout() {},
    MutationObserver: function () { this.observe = () => {}; },
    CustomEvent: function (type, opts) { this.type = type; this.detail = opts && opts.detail; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  return { api: ctx.window.OshisteTeamCard, document };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 14; i++) await flush(); }

test('protectJaPunctHtml: アイドルグループ·ハイテンション은 통째, 단어 경계에만 <wbr>', () => {
  const { api } = loadTeamCard('ja');
  const html = api.protectJaPunctHtml(BIO_JA);
  // 문제였던 두 곳: 낱말 중간 줄바꿈 기회 0
  assert.ok(!html.includes('アイドル<wbr>'), 'アイドル / グループ 중간 금지: ' + html);
  assert.ok(!html.includes('グルー<wbr>'), 'グルー / プ 금지');
  assert.ok(!html.includes('ハイ<wbr>'), 'ハイ / テンション 금지');
  assert.ok(!html.includes('テンショ<wbr>'), 'テンショ / ン 금지');
  assert.ok(!html.includes('大阪<wbr>府'), '大阪府 통째');
  // 같은 문자군 덩어리
  assert.ok(html.includes('アイドル<span class="nw">グループ。</span>'), 'アイドルグループ。 통째: ' + html);
  assert.ok(html.includes('「楽しい<wbr>ハイテンション<wbr>元気'), '문자군 경계에만 wbr: ' + html);
  // 여는 괄호 뒤·닫는 괄호 앞은 금지, 문장부호 뒤(。|현재)는 허용
  assert.ok(!html.includes('「<wbr>'), '여는 괄호 뒤 금지');
  assert.ok(!html.includes('<wbr>」'), '닫는 괄호 앞 금지');
  assert.ok(html.includes('</span><wbr>現在6人'), '문장부호 뒤 허용: ' + html);
  // 태그를 벗기면 원문 그대로 (텍스트 손실 0)
  assert.equal(html.replace(/<\/?span[^>]*>/g, '').replace(/<wbr>/g, ''), BIO_JA);
  // 한국어 문장은 건드리지 않는다
  assert.ok(!api.protectJaPunctHtml('오사카를 거점으로 활동하는 아이돌 그룹.').includes('<wbr>'));
  // 개별 팀 이름 하드코딩 없음
  assert.ok(!TEAM_CARD.includes('おちゃメンタル'));
});

test('팀 모달(JA) tc-bio: wbr 노드가 들어가고 텍스트는 원문 그대로 · 멤버 6명 · 青羽こすず IG/TT · 椎名みく', async () => {
  const { api, document } = loadTeamCard('ja');
  api.open('おちゃメンタル☆パーティー', null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay opened');
  const bio = byClass(overlay, 'tc-bio');
  assert.equal(bio.length, 1);
  assert.equal(bio[0].textContent, BIO_JA);
  const wbrs = byTag(bio[0], 'wbr');
  assert.ok(wbrs.length > 0, 'wbr 노드 존재');
  assert.ok(!bio[0].textContent.includes('現在7人'));

  const items = byClass(overlay, 'tc-mp-item');
  assert.equal(items.length, 6, '멤버 카드 6명');
  // 2027-01-02 #126910 — 표시 순서는 SNS 팔로워 합계 내림차순(藤宮ゆな 72,147 → 遠山澪香 64,594 → 山川さくら 21,940 → …).
  //   데이터(memberProfiles)의 공식 순서는 그대로고 모달 렌더링만 정렬한다.
  const names = byClass(overlay, 'tc-mp-name').map((n) => n.textContent);
  assert.deepEqual(names, ['藤宮ゆな', '遠山澪香', '山川さくら', '日向めい', '青羽こすず', '椎名みく']);
  assert.ok(!names.includes('おちゃめぼしくん'));
  assert.ok(!names.includes('甘野もも'));
  const imgs = byClass(overlay, 'tc-mp-ava').map((ava) => byTag(ava, 'img')[0].src);
  assert.deepEqual(imgs, [
    'assets/teams/ochamental-m5.webp', 'assets/teams/ochamental-m3.webp', 'assets/teams/ochamental-m2.webp',
    'assets/teams/ochamental-m4.webp', 'assets/teams/ochamental-m7.webp', 'assets/teams/ochamental-m8.webp'
  ]);
  const snsOf = (i) => byTag(byClass(items[i], 'tc-mp-sns-row')[0], 'a').map((a) => a.getAttribute('data-sns'));
  assert.deepEqual(snsOf(4), ['x', 'instagram', 'tiktok'], '青羽こすず X·IG·TT');
  assert.deepEqual(snsOf(5), ['x', 'instagram', 'tiktok'], '椎名みく X·IG·TT');
  assert.deepEqual(snsOf(1), ['x', 'instagram', 'tiktok'], '遠山澪香');
});

test('팀 모달(KO): 멤버 이름 한국어 표기 — 토야마미오카 · 시이나미쿠', async () => {
  const { api, document } = loadTeamCard('ko');
  api.open('おちゃメンタル☆パーティー', null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  const names = byClass(overlay, 'tc-mp-name').map((n) => n.textContent);
  assert.deepEqual(names, ['후지미야유나', '토야마미오카', '야마카와사쿠라', '히나타메이', '아오바코스즈', '시이나미쿠']);
  assert.ok(!names.includes('토야마미오카오리'));
});
