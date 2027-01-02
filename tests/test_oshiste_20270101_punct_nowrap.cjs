const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const TEAM_CSS = read('assets/team-card.css');
const LANDING_CSS = read('assets/landing.css');
const IDOL_STAY = read('idol-stay.html');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const SOCIAL = JSON.parse(read('data/team_social.json'));
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));

/*
 * ✂️ 문장부호 외톨이 줄바꿈 방지 (2027-01-01 · IMG_5626)
 *  - iOS Safari(WKWebView)는 WORD JOINER(U+2060)를 무시하므로, 앞 낱말 + 뒤따르는 문장부호
 *    (。 、 ！ ？ ! ? ） )) 를 <span class="nw">(white-space: nowrap)</span> 로 묶는다.
 *  - 팀 모달 소개(tc-bio)·개인정보 보호 안내(tc-privacy-notice)가 공통 헬퍼 protectJaPunctHtml 를 거친다.
 *  - 팀 소개 예: ヴィランの掟 「…活動するアイドルグループ。ひとことで言うと…」 — `。` 가 다음 줄 맨 앞에 혼자
 *    떨어지지 않게 `グループ。` 를 nw 로 묶는다.
 */

function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1, tagName: String(tag || 'div').toUpperCase(), id: '', hidden: false, attrs: {}, dataset: {},
    style: {}, href: '', childNodes: [], parentNode: null, _text: text == null ? '' : String(text), _inner: null, offsetWidth: 0,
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

function loadTeamCard(lang) {
  const docs = {
    'data/idol_teams.json': TEAMS,
    'data/idol_teams_web.json': TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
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

test('protectJaPunctHtml: 앞 낱말 + 문장부호(。 、 ！ ？ ! ? ） )) 를 nw span 으로 묶는다', () => {
  const { api } = loadTeamCard('ja');
  const f = api.protectJaPunctHtml;
  assert.equal(typeof f, 'function', 'protectJaPunctHtml 노출');
  // ヴィランの掟 소개 — `アイドルグループ。` 의 `。` 가 혼자 다음 줄로 떨어지지 않게
  const bio = 'ヴィランの掟は東京都を拠点に活動するアイドルグループ。ひとことで言うと「悪魔闇」。';
  const html = f(bio);
  assert.ok(html.includes('<span class="nw">グループ。</span>'), 'グループ。 를 nw 로: ' + html);
  assert.ok(html.endsWith('「悪魔闇」。</span>') || /<span class="nw">[^<]*」。<\/span>$/.test(html), '문장 끝 구두점도 nw');
  // 태그를 벗기면 원문 그대로 (텍스트 손실 0) — 단어 경계 <wbr> 는 글자가 아니라 줄바꿈 기회라 함께 벗긴다(2027-01-01)
  assert.equal(html.replace(/<\/?span[^>]*>/g, '').replace(/<wbr>/g, ''), bio);
  // 영문 느낌표·물음표
  assert.ok(f('DEBUT LIVE!!').includes('<span class="nw">LIVE!!</span>'));
  assert.ok(f('本当に？').includes('<span class="nw">本当に？</span>'));
  // 쉼표·괄호
  assert.ok(f('東京、大阪').includes('<span class="nw">東京、</span>'));
  assert.ok(f('大人2名基本）').includes('<span class="nw">基本）</span>'));
  // 구두점이 문장 맨 앞에 오면 건드리지 않는다
  assert.equal(f('。はじめ'), '。はじめ');
  // HTML 이스케이프 + 빈 값
  const esc = f('A&B<C>！');
  assert.ok(esc.includes('&amp;'), '& 이스케이프');
  assert.ok(!/[<>]/.test(esc.replace(/<\/?span[^>]*>/g, '')), '꾸미기 태그 밖의 원문 < > 는 이스케이프');
  assert.ok(esc.includes('！</span>'), '！ 는 nw span 안');
  assert.equal(f(''), '');
  assert.equal(f(null), '');
  // 구두점 없는 보통 문장은 span 0
  assert.ok(!f('ヴィランの掟は東京都を拠点に活動するアイドルグループ').includes('nw'));
  // 아주 긴 앞 낱말은 잘라서 묶어 좁은 화면 넘침을 막는다(반각 24 단위 상한)
  const long = 'あ'.repeat(40) + '。';
  const lh = f(long);
  const wrapped = (lh.match(/<span class="nw">([^<]*)<\/span>/) || [])[1] || '';
  assert.ok(wrapped.length <= 12, 'nw 토막 길이 상한: ' + wrapped.length);
  assert.ok(wrapped.endsWith('。'));
});

test('팀 모달 소개(tc-bio)는 protectJaPunctHtml 로 그린다 — ヴィランの掟 소개의 `。` 외톨이 방지', async () => {
  const { api, document } = loadTeamCard('ja');
  api.open('ヴィランの掟', null, {});
  await settle();
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'overlay opened');
  const bios = byClass(overlay, 'tc-bio');
  assert.equal(bios.length, 1, 'tc-bio 1개');
  // 텍스트는 원문 그대로(줄바꿈 보호 span 때문에 글자가 사라지지 않는다)
  assert.equal(bios[0].textContent, 'ヴィランの掟は東京都を拠点に活動するアイドルグループ。ひとことで言うと「悪魔闇」。');
  const nwSpans = byClass(bios[0], 'nw');
  assert.ok(nwSpans.length > 0, 'nw span 존재');
  assert.ok(nwSpans.some((s) => s.textContent === 'グループ。'), 'グループ。 가 nw span: ' + nwSpans.map((s) => s.textContent).join(' / '));
  // 모든 nw 토막은 구두점으로 끝난다
  for (const s of nwSpans) assert.ok(/[。、！？!?）)]$/.test(s.textContent), 'nw 끝 = 구두점: ' + s.textContent);
  // 소스가 공통 헬퍼를 거친다
  assert.ok(TEAM_CARD.includes('appendJaPunct(bioEl, bio)'), 'tc-bio 가 헬퍼 사용');
  assert.ok(TEAM_CARD.includes('appendJaPunct(pn, privacyNotice)'), '보호 안내도 헬퍼 사용');
  // 함수 정의는 한 곳
  assert.equal((TEAM_CARD.match(/function protectJaPunctHtml\(/g) || []).length, 1, 'protectJaPunctHtml 정의 1곳');
  assert.equal((TEAM_CARD.match(/function jaPunctGroups\(/g) || []).length, 1, 'jaPunctGroups 정의 1곳');
  // 개별 팀 이름 하드코딩 없음
  assert.ok(!TEAM_CARD.includes('ヴィランの掟'), 'ranking/team-card.js 에 팀 이름 하드코딩 없음');
});

test('CSS: .tc-bio 줄바꿈 규칙(overflow-wrap · line-break: strict) + .nw { white-space: nowrap } 존재', () => {
  const idx = TEAM_CSS.indexOf('.tc-bio {');
  assert.notEqual(idx, -1);
  const rule = TEAM_CSS.slice(idx, TEAM_CSS.indexOf('}', idx));
  assert.match(rule, /line-break:\s*strict\s*;/);
  assert.match(rule, /overflow-wrap:\s*break-word\s*;/);
  assert.match(rule, /word-break:\s*keep-all\s*;/);
  assert.match(TEAM_CSS, /html\[data-lang="ja"\] \.tc-bio\s*\{[^}]*word-break:\s*auto-phrase/);
  // nw 토막이 Safari 포함 어느 브라우저에서도 줄바꿈되지 않게 하는 공통 규칙
  assert.ok(LANDING_CSS.includes('.nw { white-space: nowrap; }'), 'landing.css .nw');
  assert.ok(IDOL_STAY.includes('.nw { white-space: nowrap; }'), 'idol-stay.html .nw');
  // 페이지가 team-card.js / css 최신 버전을 쓴다 (2027-01-01 bump)
  assert.ok(IDOL_STAY.includes('assets/team-card.js?v=20270102e'));
  assert.ok(IDOL_STAY.includes('assets/team-card.css?v=20270101b'));
});
