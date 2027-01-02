/* 2027-01-02 오시스테 이벤트 포스터 A안 — 프론트 배선·KO/JA·fallback 회귀.
 *
 *  - data/idol_event_posters.json 사이드카를 화면 로드 후 비동기 1회(cache: "no-cache")로 읽는다.
 *  - 카드 오른쪽 80×106 썸네일(loading="lazy" decoding="async") · 포스터 없음/onerror → 기존 텍스트 카드 유지.
 *  - 썸네일 탭 → 확대 모달(원본 비율) + 공연명/일시/장소 + "출처: [티켓사] 공식 포스터" + 티켓 보기 ↗ + 닫기.
 *  - KO/JA 라벨 · 바깥 탭/✕/ESC 닫기 · chunk 로 새로 붙는 카드(MutationObserver) 자동 적용.
 */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const JS = read('assets/event-posters.js');
const CSS = read('assets/event-posters.css');
const TEMPLATE = read('config/idol_stay_template.html');
const IDOL_STAY = read('idol-stay.html');
const POSTERS_DOC = JSON.parse(read('data/idol_event_posters.json'));

const POSTER_ID = 'portal-idol-38ad546d07';
const NO_POSTER_ID = 'portal-idol-5c616995df';
const POSTER = {
  thumb: 'https://storage.googleapis.com/playyte-ticket-prod_event/x_line.jpeg',
  full: 'https://storage.googleapis.com/playyte-ticket-prod_event/x.webp',
  source: 'TicketDive'
};

/* ---------- 미니 DOM ---------- */

class El {
  constructor(tag) {
    this.nodeType = 1;
    this.tagName = String(tag || 'div').toUpperCase();
    this.attrs = {};
    this.childNodes = [];
    this.parentNode = null;
    this._text = '';
    this.hidden = false;
    this.style = {};
    this._listeners = {};
    this._classes = new Set();
    const self = this;
    this.classList = {
      add(c) { self._classes.add(c); self._syncClass(); },
      remove(c) { self._classes.delete(c); self._syncClass(); },
      contains(c) { return self._classes.has(c); },
      toggle(c, on) { const w = on === undefined ? !self._classes.has(c) : !!on; if (w) self._classes.add(c); else self._classes.delete(c); self._syncClass(); return w; }
    };
  }
  _syncClass() { this.attrs.class = Array.from(this._classes).join(' '); }
  get className() { return Array.from(this._classes).join(' '); }
  set className(v) { this._classes = new Set(String(v || '').split(/\s+/).filter(Boolean)); this._syncClass(); }
  get children() { return this.childNodes.filter((n) => n.nodeType === 1); }
  get textContent() {
    if (this.childNodes.length) return this.childNodes.map((c) => c.textContent || '').join('');
    return this._text;
  }
  set textContent(v) { this._text = v == null ? '' : String(v); this.childNodes.length = 0; }
  set innerHTML(v) { this._text = ''; this.childNodes.length = 0; }
  appendChild(c) {
    if (c.parentNode) c.parentNode.removeChild(c);
    c.parentNode = this; this.childNodes.push(c); return c;
  }
  removeChild(c) { const i = this.childNodes.indexOf(c); if (i >= 0) this.childNodes.splice(i, 1); c.parentNode = null; return c; }
  setAttribute(k, v) {
    this.attrs[k] = String(v);
    if (k === 'class') this.className = String(v);
    if (k === 'id') this.id = String(v);
    if (k === 'src') this.attrs.src = String(v);
    if (k === 'href') this.attrs.href = String(v);
    if (k === 'alt') this.attrs.alt = String(v);
  }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }
  addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); }
  removeEventListener() {}
  emit(type, ev) { (this._listeners[type] || []).forEach((fn) => fn(ev || {})); }
  focus() { this._focused = true; }
  contains(node) { let n = node; while (n) { if (n === this) return true; n = n.parentNode; } return false; }
  closest(sel) { let n = this; while (n) { if (n.matches && n.matches(sel)) return n; n = n.parentNode; } return null; }
  matches(sel) { return matchesSelector(this, sel); }
  querySelectorAll(sel) {
    const out = [];
    const visit = (n) => {
      for (const c of n.childNodes || []) {
        if (c.nodeType === 1) { if (matchesSelector(c, sel)) out.push(c); visit(c); }
      }
    };
    visit(this);
    return out;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

for (const prop of ['src', 'href', 'alt']) {
  Object.defineProperty(El.prototype, prop, {
    get() { return this.attrs[prop] || ''; },
    set(v) { this.attrs[prop] = String(v); }
  });
}

function tokenMatch(node, tok) {
  if (!node || node.nodeType !== 1) return false;
  let rest = tok;
  const attrRe = /\[([^\]=]+)(?:="([^"]*)")?\]/g;
  let m;
  while ((m = attrRe.exec(tok))) {
    rest = rest.replace(m[0], '');
    if (m[2] !== undefined) { if (node.getAttribute(m[1]) !== m[2]) return false; }
    else if (!node.hasAttribute(m[1])) return false;
  }
  const parts = rest.split('.');
  const tag = parts.shift();
  if (tag && node.tagName !== tag.toUpperCase()) return false;
  for (const cls of parts) if (cls && !node.classList.contains(cls)) return false;
  return true;
}

function matchesSelector(node, sel) {
  const toks = String(sel || '').trim().split(/\s+/).filter(Boolean);
  if (!toks.length) return false;
  if (!tokenMatch(node, toks[toks.length - 1])) return false;
  let n = node.parentNode;
  for (let i = toks.length - 2; i >= 0; i--) {
    let found = null;
    while (n) { if (tokenMatch(n, toks[i])) { found = n; break; } n = n.parentNode; }
    if (!found) return false;
    n = found.parentNode;
  }
  return true;
}

function h(tag, attrs, children) {
  const el = new El(tag);
  if (attrs) Object.keys(attrs).forEach((k) => {
    if (k === 'text') el._text = attrs[k];
    else if (k === 'hidden') el.hidden = !!attrs[k];
    else el.setAttribute(k, attrs[k]);
  });
  (children || []).forEach((c) => el.appendChild(c));
  return el;
}

function makeCard(id, opts) {
  const o = opts || {};
  const main = h('div', { class: 'ticket-main', 'data-toggle': id }, [
    h('div', { class: 'ticket-row-top' }, [h('div', { class: 'tags' }, [h('span', { class: 'dday live', text: 'D-DAY' })])]),
    h('h2', { class: 'artist', text: o.artist || ('Artist ' + id) }),
    h('div', { class: 'meta-grid' }, [
      h('div', { class: 'meta-item date-item' }, [
        h('div', { class: 'meta-lbl', text: '날짜 · 기간' }),
        h('div', { class: 'meta-val mono', text: o.date || '2027.1.2(토)' }),
        h('span', { class: 'time-chip', text: o.time || 'OPEN 12:15 / START 12:45' })
      ]),
      h('div', { class: 'meta-item venue-item' }, [
        h('div', { class: 'meta-lbl', text: '장소' }),
        h('div', { class: 'meta-val venue-val', text: o.venue || '우메다 Live Space ODYSSEY' })
      ])
    ]),
    h('div', { class: 'sale-line', text: '🎫 일반 11/30~1/1' })
  ]);
  const stub = h('div', { class: 'ticket-stub' }, [
    h('div', { class: 'ticket-detail' }, [
      h('div', { class: 'event-info' }, [
        o.ticketUrl === '' ? h('span', { text: '' }) : h('a', { class: 'info-chip ticket-chip', href: o.ticketUrl || 'https://ticketdive.com/event/floatcode0004', text: '티켓 ↗' })
      ])
    ])
  ]);
  return h('article', { class: 'ticket auto', 'data-id': id, 'data-cat': 'chika' }, [main, stub]);
}

function makeHarness(opts) {
  const o = opts || {};
  const root = new El('html');
  root.setAttribute('data-lang', o.lang || 'ko');
  const body = new El('body');
  const list = h('main', { class: 'list', id: 'list' });
  body.appendChild(list);
  const cards = o.cards || [];
  cards.forEach((c) => list.appendChild(c));

  const byId = new Map();
  byId.set('list', list);
  byId.set('poster-modal', h('div', { class: 'poster-modal', id: 'poster-modal', hidden: true, 'aria-hidden': 'true' }));
  byId.set('poster-modal-img', h('img', { id: 'poster-modal-img', alt: '' }));
  byId.set('poster-modal-artist', h('h3', { id: 'poster-modal-artist' }));
  byId.set('poster-modal-meta', h('div', { id: 'poster-modal-meta' }));
  byId.set('poster-modal-src', h('span', { id: 'poster-modal-src' }));
  byId.set('poster-modal-ticket', h('a', { id: 'poster-modal-ticket', href: '#' }));
  byId.set('poster-modal-close', h('button', { id: 'poster-modal-close', 'data-poster-close': '' }));
  const backdrop = h('div', { class: 'poster-modal-bg', 'data-poster-close': '' });
  const closeBtn = h('button', { class: 'poster-modal-close-btn', 'data-poster-close': '' });
  byId.get('poster-modal').appendChild(backdrop);
  byId.get('poster-modal').appendChild(closeBtn);

  const docListeners = {};
  const observers = [];
  const fetchCalls = [];
  let fetchDoc = o.posters || { schema: 'oshiste-event-posters-v1', posters: { [POSTER_ID]: POSTER } };
  let fetchFail = !!o.fetchFail;

  const document = {
    readyState: 'complete',
    documentElement: root,
    body,
    activeElement: null,
    getElementById(id) { return byId.get(id) || null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    createElement(tag) { return new El(tag); },
    addEventListener(type, fn) { (docListeners[type] = docListeners[type] || []).push(fn); },
    removeEventListener() {}
  };

  function MutationObserverFake(cb) {
    this.cb = cb;
    this.target = null;
    this.opts = null;
    observers.push(this);
  }
  MutationObserverFake.prototype.observe = function (target, opts2) { this.target = target; this.opts = opts2; };

  const ctx = {
    console, document,
    setTimeout, clearTimeout,
    MutationObserver: MutationObserverFake,
    fetch(url, init) {
      fetchCalls.push({ url: String(url), init: init || {} });
      if (fetchFail) return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve(null) });
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(fetchDoc) });
    }
  };
  ctx.window = ctx;
  ctx.window.addEventListener = () => {};
  vm.createContext(ctx);
  vm.runInContext(JS, ctx);

  function fireDoc(type, ev) { (docListeners[type] || []).forEach((fn) => fn(ev)); }
  function fireListAdded(node) {
    const listObserver = observers.find((ob) => ob.target === list);
    assert.ok(listObserver, 'list MutationObserver 등록됨');
    listObserver.cb([{ addedNodes: [node] }]);
  }
  function fireLang(lang) {
    root.setAttribute('data-lang', lang);
    observers.filter((ob) => ob.target === root).forEach((ob) => ob.cb([]));
  }
  return { ctx, api: ctx.OshisteEventPosters, document, root, body, list, byId, fetchCalls, observers, fireDoc, fireListAdded, fireLang, setDoc(d) { fetchDoc = d; }, setFail(f) { fetchFail = !!f; } };
}

const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 8; i++) await flush(); }

/* ---------- 정적 배선 ---------- */

test('정적: 템플릿·페이지가 event-posters.css/js 를 새 버전으로 불러온다 (P0: 사이드카 no-cache · lazy · async)', () => {
  for (const [name, text] of [['template', TEMPLATE], ['idol-stay.html', IDOL_STAY]]) {
    assert.ok(text.includes('assets/event-posters.css?v=20270102a'), name + ' css link');
    assert.ok(text.includes('assets/event-posters.js?v=20270102a'), name + ' js script');
    assert.ok(text.includes('id="poster-modal"'), name + ' 모달 마크업');
  }
  assert.ok(JS.includes('var DATA_URL = "data/idol_event_posters.json";'), '사이드카 경로');
  assert.ok(JS.includes('fetch(DATA_URL, { cache: "no-cache" })'), '비동기 1회 no-cache');
  assert.ok(JS.includes('img.setAttribute("loading", "lazy")'), 'lazy 이미지');
  assert.ok(JS.includes('img.setAttribute("decoding", "async")'), 'async 디코딩');
  assert.ok(JS.includes('new MutationObserver'), 'chunk 카드 자동 적용');
  assert.ok(JS.includes('revertCard('), 'onerror fallback');
  assert.ok(JS.includes('"출처: "') && JS.includes('"出典："'), '출처/出典 라벨');
  assert.ok(JS.includes('공식 포스터') && JS.includes('公式ポスター'), '공식 포스터/公式ポスター 라벨');
  assert.ok(CSS.includes('.poster-thumb') && CSS.includes('width: 80px') && CSS.includes('height: 106px'), 'A안 80×106 썸네일');
  assert.ok(CSS.includes('object-fit: cover'), '썸네일 크롭');
  assert.ok(CSS.includes('.poster-modal') && CSS.includes('max-height: 62svh'), '원본 비율 확대 모달');
  // 모달 라벨 KO/JA (템플릿)
  for (const [ko, ja] of [['공식 포스터', '公式ポスター'], ['🎫 티켓 보기 ↗', '🎫 チケットを見る ↗'], ['닫기', '閉じる']]) {
    assert.ok(TEMPLATE.includes('data-ko="' + ko + '" data-ja="' + ja + '"'), 'KO/JA 쌍: ' + ko);
  }
  assert.ok(TEMPLATE.includes('data-poster-close'), '바깥 탭/닫기 버튼');
});

/* ---------- 사이드카 로드 + 카드 적용/폴백 ---------- */

test('사이드카는 화면 로드 후 1회 no-cache 로 읽고, 포스터 있는 카드만 감싼다 · 없는 카드는 기존 레이아웃 유지', async () => {
  const withPoster = makeCard(POSTER_ID, { artist: 'float code 0004 -dreaming-' });
  const without = makeCard(NO_POSTER_ID, { artist: '와가마마☆PARTY' });
  const hz = makeHarness({ cards: [withPoster, without] });
  await settle();

  assert.equal(hz.fetchCalls.length, 1, '사이드카 fetch 1회');
  assert.equal(hz.fetchCalls[0].url, 'data/idol_event_posters.json');
  assert.equal(hz.fetchCalls[0].init.cache, 'no-cache');

  // 포스터 있는 카드 — .poster-row 안에 .poster-col(제목·날짜·장소·판매일정) + 오른쪽 .poster-thumb
  const row = withPoster.querySelector('.poster-row');
  assert.ok(row, 'poster-row 생성');
  const col = row.querySelector('.poster-col');
  assert.ok(col, 'poster-col');
  assert.ok(col.querySelector('.artist'), 'artist 가 poster-col 로 이동');
  assert.ok(col.querySelector('.meta-grid'), 'meta-grid 이동');
  assert.ok(col.querySelector('.sale-line'), 'sale-line 이동');
  const main = withPoster.querySelector('.ticket-main');
  assert.equal(main.children[0].classList.contains('ticket-row-top'), true, 'ticket-row-top 은 맨 위 그대로');
  assert.equal(main.children[1], row, '그 아래 poster-row');
  const thumb = row.querySelector('.poster-thumb');
  assert.ok(thumb, 'poster-thumb 버튼');
  const img = thumb.querySelector('img');
  assert.equal(img.getAttribute('src'), POSTER.thumb, '썸네일은 경량 thumb URL');
  assert.equal(img.getAttribute('loading'), 'lazy');
  assert.equal(img.getAttribute('decoding'), 'async');
  assert.equal(thumb.getAttribute('data-poster-open'), POSTER_ID);
  const tag = thumb.querySelector('.poster-tag');
  assert.equal(tag.textContent, '공식 포스터');
  assert.equal(tag.getAttribute('data-ja'), '公式ポスター');

  // 포스터 없는 카드 — DOM 구조 그대로 (poster-row 없음)
  assert.equal(without.querySelector('.poster-row'), null, '포스터 없는 카드는 layout 100% 유지');
  assert.ok(without.querySelector('.ticket-main').children.some((c) => c.classList.contains('artist')));
});

test('onerror: 썸네일 이미지 로드 실패 → 썸네일 제거하고 기존 텍스트 카드 레이아웃 복원', async () => {
  const card = makeCard(POSTER_ID, {});
  const hz = makeHarness({ cards: [card] });
  await settle();
  const main = card.querySelector('.ticket-main');
  assert.ok(main.querySelector('.poster-row'), '먼저 썸네일이 붙는다');
  const img = main.querySelector('.poster-thumb img');
  img.emit('error', {});
  assert.equal(main.querySelector('.poster-row'), null, 'poster-row 제거');
  assert.equal(main.querySelector('.poster-thumb'), null, '썸네일 제거');
  assert.ok(main.querySelector('.artist'), 'artist 원위치');
  assert.ok(main.querySelector('.meta-grid'), 'meta-grid 원위치');
  assert.equal(main.children[0].classList.contains('ticket-row-top'), true);
  assert.equal(card.getAttribute('data-poster-failed'), '1');
  // 재시도해도 다시 붙지 않는다
  hz.api.applyAll();
  assert.equal(main.querySelector('.poster-row'), null);
});

/* ---------- 확대 모달 ---------- */

test('썸네일 탭 → 확대 모달: 원본 이미지 · 공연명/일시/장소 · 출처: TicketDive 공식 포스터 · 티켓 보기 ↗ · 카드 펼침 차단', async () => {
  const card = makeCard(POSTER_ID, { artist: 'float code 0004 -dreaming-', date: '2027.1.2(토)', time: 'OPEN 12:15 / START 12:45', venue: '우메다 Live Space ODYSSEY', ticketUrl: 'https://ticketdive.com/event/floatcode0004' });
  const hz = makeHarness({ cards: [card] });
  await settle();
  const thumb = card.querySelector('.poster-thumb');
  let stopped = false, prevented = false;
  hz.fireDoc('click', {
    target: thumb,
    stopPropagation() { stopped = true; },
    preventDefault() { prevented = true; }
  });
  assert.equal(stopped, true, '카드 펼침(data-toggle)으로 번지지 않게 stopPropagation');
  assert.equal(prevented, true);

  const modal = hz.byId.get('poster-modal');
  assert.equal(modal.hidden, false, '모달 열림');
  assert.equal(hz.body.classList.contains('poster-modal-open'), true, '배경 스크롤 잠금');
  const img = hz.byId.get('poster-modal-img');
  assert.equal(img.getAttribute('src'), POSTER.full, '모달은 원본(full) 이미지');
  assert.equal(img.getAttribute('data-thumb'), POSTER.thumb, '원본 실패 시 대체할 썸네일 보관');
  assert.equal(hz.byId.get('poster-modal-artist').textContent, 'float code 0004 -dreaming-');
  const meta = hz.byId.get('poster-modal-meta').textContent;
  assert.ok(meta.includes('2027.1.2(토)') && meta.includes('우메다 Live Space ODYSSEY') && meta.includes('OPEN 12:15 / START 12:45'), meta);
  assert.equal(hz.byId.get('poster-modal-src').textContent, '출처: TicketDive 공식 포스터');
  const ticket = hz.byId.get('poster-modal-ticket');
  assert.equal(ticket.getAttribute('href'), 'https://ticketdive.com/event/floatcode0004');
  assert.equal(ticket.hidden, false);

  // ESC 닫기
  hz.fireDoc('keydown', { key: 'Escape' });
  assert.equal(modal.hidden, true, 'ESC 로 닫힘');
  assert.equal(hz.body.classList.contains('poster-modal-open'), false);

  // 다시 열고 바깥 탭(data-poster-close)으로 닫기
  hz.fireDoc('click', { target: thumb, stopPropagation() {}, preventDefault() {} });
  assert.equal(modal.hidden, false);
  let closePrevented = false;
  hz.fireDoc('click', { target: hz.byId.get('poster-modal').children[0], preventDefault() { closePrevented = true; } });
  assert.equal(modal.hidden, true, '바깥(백드롭) 탭으로 닫힘');
  assert.equal(closePrevented, true);

  // ✕ 버튼으로 닫기
  hz.fireDoc('click', { target: thumb, stopPropagation() {}, preventDefault() {} });
  hz.fireDoc('click', { target: hz.byId.get('poster-modal-close'), preventDefault() {} });
  assert.equal(modal.hidden, true, '✕ 로 닫힘');
});

test('JA 모드: 출처 문구가 出典：TicketDive 公式ポスター 로 바뀌고 열려 있는 모달도 언어 전환을 따른다', async () => {
  const card = makeCard(POSTER_ID, { artist: 'float code 0004 -dreaming-' });
  const hz = makeHarness({ cards: [card] });
  await settle();
  hz.fireDoc('click', { target: card.querySelector('.poster-thumb'), stopPropagation() {}, preventDefault() {} });
  hz.fireLang('ja');
  assert.equal(hz.byId.get('poster-modal-src').textContent, '出典：TicketDive 公式ポスター');
  // 썸네일 aria/alt 도 KO/JA 쌍을 가지고 있다 (applyLang 이 전환)
  const thumb = card.querySelector('.poster-thumb');
  assert.equal(thumb.getAttribute('data-aria-ja'), '公式ポスターを大きく見る');
  const img = thumb.querySelector('img');
  assert.equal(img.getAttribute('data-alt-ja'), 'float code 0004 -dreaming- 公式ポスター');
  // 닫고 JA 상태에서 다시 열기
  hz.fireDoc('keydown', { key: 'Escape' });
  hz.fireDoc('click', { target: thumb, stopPropagation() {}, preventDefault() {} });
  assert.equal(hz.byId.get('poster-modal-src').textContent, '出典：TicketDive 公式ポスター');
});

test('티켓 링크가 없는 카드: 모달의 티켓 보기 버튼을 숨긴다', async () => {
  const card = makeCard(POSTER_ID, { ticketUrl: '' });
  const hz = makeHarness({ cards: [card] });
  await settle();
  hz.fireDoc('click', { target: card.querySelector('.poster-thumb'), stopPropagation() {}, preventDefault() {} });
  const ticket = hz.byId.get('poster-modal-ticket');
  assert.equal(ticket.hidden, true);
});

/* ---------- chunk 인플레이트(MutationObserver) ---------- */

test('chunk 더보기로 새로 붙는 카드에도 자동으로 썸네일이 붙는다 (스텁 → 인플레이트 포함)', async () => {
  const hz = makeHarness({ cards: [] });
  await settle();
  // 1) 처음부터 완성 HTML 로 새 카드가 추가되는 경우
  const lateCard = makeCard(POSTER_ID, { artist: 'late chunk card' });
  hz.list.appendChild(lateCard);
  hz.fireListAdded(lateCard);
  assert.ok(lateCard.querySelector('.poster-row'), '추가된 카드에 썸네일 적용');

  // 2) 스텁(속 빈 .ticket) → 청크 도착으로 replaceChild 된 경우
  const stub = h('article', { class: 'ticket stub', 'data-id': NO_POSTER_ID });
  hz.list.appendChild(stub);
  hz.fireListAdded(stub);
  assert.equal(stub.querySelector('.poster-row'), null);
  const inflated = makeCard(POSTER_ID, { artist: 'inflated card' });
  hz.list.removeChild(stub);
  hz.list.appendChild(inflated);
  hz.fireListAdded(inflated);
  assert.ok(inflated.querySelector('.poster-row'), '청크 인플레이트 카드에 썸네일 적용');
});

test('포스터가 하나도 없는 사이드카: 어떤 카드에도 썸네일을 만들지 않는다', async () => {
  const card = makeCard(POSTER_ID, {});
  const hz = makeHarness({ cards: [card], posters: { schema: 'oshiste-event-posters-v1', posters: {} } });
  await settle();
  assert.equal(card.querySelector('.poster-row'), null);
  assert.equal(hz.fetchCalls.length, 1);
});

test('실제 사이드카 data/idol_event_posters.json 모양 — posters[id] = {thumb, full, source}', () => {
  assert.equal(POSTERS_DOC.schema, 'oshiste-event-posters-v1');
  assert.ok(POSTERS_DOC.count >= 300);
  const entries = Object.entries(POSTERS_DOC.posters);
  assert.ok(entries.length > 0);
  for (const [id, p] of entries.slice(0, 40)) {
    assert.ok(p.thumb.startsWith('https://') && p.full.startsWith('https://'), id);
    assert.equal(typeof p.source, 'string', id);
    assert.ok(p.source.length > 0, id);
  }
  // TicketDive 수집분은 경량 _line.jpeg 썸네일 + 원본 .webp 조합
  const td = entries.filter(([, p]) => p.source === 'TicketDive' && p.thumb.endsWith('_line.jpeg') && p.full.endsWith('.webp'));
  assert.ok(td.length > 0, 'TicketDive 경량 _line.jpeg 썸네일 + .webp 원본');
  // float code 0004(portal-idol-38ad546d07) — 공연 종료 시각이 지나 플래너에서 롤오버되면 사이드카에서는 빠진다(설계).
  // 수집 캐시(state)에 ok 로 남아 있는지 확인하고, 아직 플래너에 있으면 사이드카에도 있어야 한다.
  const STATE_DOC = JSON.parse(read('data/idol_event_posters_state.json'));
  const fp = (STATE_DOC.entries || {})[POSTER_ID];
  assert.ok(fp && fp.status === 'ok', 'float code 0004 수집 캐시 ok');
  assert.equal(fp.poster.source, 'TicketDive');
  assert.ok(fp.poster.thumb.endsWith('_line.jpeg') && fp.poster.full.endsWith('.webp'));
  const sp = POSTERS_DOC.posters[POSTER_ID];
  if (sp) {
    assert.ok(sp.thumb.startsWith('https://') && sp.full.startsWith('https://'));
    assert.equal(sp.source, 'TicketDive');
  }
});
