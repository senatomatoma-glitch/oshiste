/* 오시스테 GA4 맞춤 이벤트(assets/ga4-events.js) · P0-2 리다이렉트(UTM·해시 보존) 런타임 검증.
 * 표준 node:test + vm 만 쓴다(브라우저·네트워크 없음). */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const CODE = read('assets/ga4-events.js');

const EVENT_NAMES = [
  'stay_outbound_click', 'ticket_click', 'team_popup_open', 'language_toggle',
  'x_share_click', 'search_use', 'filter_use', 'event_deeplink_open',
];

/* gtag 호출을 기록하는 가짜 창 — setTimeout 은 즉시 실행한다. */
function makeEnv({ pathname = '/idol-stay.html', search = '', hash = '', lang = 'ko', gtag = true, deferTimers = false } = {}) {
  const listeners = {};
  const calls = [];
  const timers = [];
  const docEl = {
    attrs: { 'data-lang': lang, lang },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
  };
  const doc = {
    documentElement: docEl,
    readyState: 'complete',
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    querySelector() { return null; },
    querySelectorAll() { return []; },
  };
  const loc = { href: 'https://oshiste.com' + pathname + search + hash, pathname, search, hash, replace() {} };
  const env = {
    document: doc,
    location: loc,
    URL,
    decodeURIComponent,
    setTimeout: (fn) => { if (deferTimers) { timers.push(fn); return timers.length; } fn(); return 1; },
    clearTimeout: () => {},
  };
  if (gtag === true) env.gtag = (...args) => calls.push(args);
  else if (typeof gtag === 'function') env.gtag = gtag;
  env.window = env;
  vm.createContext(env);
  vm.runInContext(CODE, env);
  const runTimers = () => { while (timers.length) timers.shift()(); };
  return { env, api: env.OshisteGA4, calls, listeners, docEl, runTimers };
}

function makeCard(id, cat) {
  return { getAttribute(k) { return k === 'data-id' ? id : (k === 'data-cat' ? cat : null); } };
}
function makeStrip(name) {
  return { getAttribute(k) { return k === 'data-aff-strip' ? name : null; } };
}
function makeAnchor({ href = '', className = '', id = '', text = '', attrs = {}, card = null, strip = null } = {}) {
  return {
    id,
    className,
    textContent: text,
    getAttribute(k) {
      if (k === 'href') return href;
      return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null;
    },
    closest(sel) {
      if (sel.indexOf('.ticket') >= 0) return card;
      if (sel === '[data-aff-strip]') return strip;
      if (sel === '#filter-sheet') return null;
      return null;
    },
  };
}

function clickTarget({ langBtn = false, onLang = null, filter = null, anchor = null } = {}) {
  return {
    closest(sel) {
      if (sel === '#lang-toggle, .lang-btn') {
        if (!langBtn) return null;
        if (onLang) onLang();
        return {};
      }
      if (filter && filter.match(sel)) return filter.el;
      if (anchor && sel === 'a[href]') return anchor;
      return null;
    },
  };
}

test('ga4-events.js: 맞춤 이벤트 8종 이름이 모두 있다', () => {
  const { api } = makeEnv();
  assert.deepEqual([...api.EVENT_NAMES], EVENT_NAMES);
  assert.equal(typeof api.event, 'function');
});

test('ga4-events.js: gtag 가 없으면 조용히 아무것도 보내지 않는다(안전 가드)', () => {
  const { api, calls } = makeEnv({ gtag: false });
  assert.equal(api.event('ticket_click', { ticket_site: 'LivePocket' }), false);
  assert.equal(calls.length, 0);
  const thrown = makeEnv({ gtag: () => { throw new Error('blocked'); } });
  assert.equal(thrown.api.event('search_use', { search_term: 'x' }), false);
});

test('ga4-events.js: 모든 이벤트에 site_language 와 page_name 이 붙는다', () => {
  const ja = makeEnv({ lang: 'ja' });
  assert.equal(ja.api.event('ticket_click', { ticket_site: 'TIGET', link_url: 'https://tiget.net/events/1' }), true);
  assert.equal(ja.calls[0][0], 'event');
  assert.equal(ja.calls[0][1], 'ticket_click');
  assert.equal(ja.calls[0][2].site_language, 'ja');
  assert.equal(ja.calls[0][2].page_name, 'idol-stay.html');
  assert.equal(ja.calls[0][2].ticket_site, 'TIGET');

  const root = makeEnv({ pathname: '/', lang: 'ko' });
  root.api.event('x_share_click', { share_surface: 'card' });
  assert.equal(root.calls[0][2].site_language, 'ko');
  assert.equal(root.calls[0][2].page_name, 'index.html');
  // undefined/null/빈 문자열 파라미터는 싣지 않는다
  root.api.event('search_use', { search_term: '', search_length: undefined });
  assert.equal(Object.prototype.hasOwnProperty.call(root.calls[1][2], 'search_term'), false);
});

test('ga4-events.js: currentLang 은 html[data-lang] → __oshBootLang → OshisteLang → ko', () => {
  const fromDoc = makeEnv({ lang: 'ja' });
  assert.equal(fromDoc.api.currentLang(), 'ja');
  const ko = makeEnv({ lang: 'ko' });
  assert.equal(ko.api.currentLang(), 'ko');
});

test('ga4-events.js: stay_outbound_click — Airbnb 직링크·주변 검색·제휴 스트립', () => {
  const { api } = makeEnv();
  const nook = api.classifyAnchor(makeAnchor({
    className: 'btn-airbnb nook-direct',
    href: 'https://www.airbnb.co.kr/rooms/1738341041853429094?check_in=2027-01-01#photos',
    text: '★ 라이브 이벤트 주변 추천 숙소 (2실 가능)',
    card: makeCard('ev-1', 'chika'),
  }));
  assert.equal(nook.name, 'stay_outbound_click');
  assert.equal(nook.params.link_kind, 'nook_room_direct');
  assert.equal(nook.params.link_host, 'airbnb.co.kr');
  assert.equal(nook.params.link_url, 'https://www.airbnb.co.kr/rooms/1738341041853429094?check_in=2027-01-01');
  assert.equal(nook.params.event_id, 'ev-1');
  assert.equal(nook.params.event_category, 'chika');

  const search = api.classifyAnchor(makeAnchor({
    className: 'nook-search-btn', href: 'https://www.airbnb.jp/s/Osaka/homes', text: '周辺の宿を検索',
  }));
  assert.equal(search.name, 'stay_outbound_click');
  assert.equal(search.params.link_kind, 'nook_search');

  const aff = api.classifyAnchor(makeAnchor({
    className: 'aff-btn', attrs: { 'data-aff': 'ohotel' },
    href: 'https://tp.media/r?campaign_id=137&u=https%3A%2F%2Fwww.klook.com%2Fko%2Fhotels%2Fcity%2F28-osaka%2F',
    text: 'Klook 오사카 호텔', strip: makeStrip('hotel'),
  }));
  assert.equal(aff.name, 'stay_outbound_click');
  assert.equal(aff.params.link_kind, 'affiliate');
  assert.equal(aff.params.affiliate_key, 'ohotel');
  assert.equal(aff.params.affiliate_strip, 'hotel');
  assert.equal(aff.params.link_host, 'tp.media');

  const esim = api.classifyAnchor(makeAnchor({
    className: 'aff-btn esim', attrs: { 'data-aff': 'airalo' },
    href: 'https://airalo.tpx.lu/uiZa2jXY', text: 'Airalo 일본 eSIM', strip: makeStrip('esim'),
  }));
  assert.equal(esim.name, 'stay_outbound_click');
  assert.equal(esim.params.affiliate_strip, 'esim');
});

test('ga4-events.js: ticket_click — LivePocket·TicketDive·TIGET·eplus 등', () => {
  const { api } = makeEnv();
  const btn = api.classifyAnchor(makeAnchor({
    className: 'btn-ticket', href: 'https://livepocket.jp/e/sgsp1227', text: '🎫 티켓 예매', card: makeCard('ev-2', 'kpop'),
  }));
  assert.equal(btn.name, 'ticket_click');
  assert.equal(btn.params.ticket_site, 'LivePocket');
  assert.equal(btn.params.link_kind, 'ticket_button');
  assert.equal(btn.params.event_id, 'ev-2');

  const official = api.classifyAnchor(makeAnchor({ href: 'https://ticketdive.com/event/x', text: '공식 정보 ↗' }));
  assert.equal(official.name, 'ticket_click');
  assert.equal(official.params.ticket_site, 'TicketDive');
  assert.equal(official.params.link_kind, 'official_link');

  assert.equal(api.classifyAnchor(makeAnchor({ href: 'https://tiget.net/events/546090' })).params.ticket_site, 'TIGET');
  assert.equal(api.classifyAnchor(makeAnchor({ href: 'https://t-dv.com/uzasuki_debut1227' })).params.ticket_site, 'TicketDive');
  assert.equal(api.classifyAnchor(makeAnchor({ href: 'https://eplus.jp/sf/detail/1' })).params.ticket_site, 'eplus');
  assert.equal(api.classifyAnchor(makeAnchor({ href: 'https://l-tike.com/st1/akmu-os' })).params.ticket_site, 'LawsonTicket');

  const chip = api.classifyAnchor(makeAnchor({ className: 'ticket-chip', href: 'https://livepocket.jp/e/abc', text: 'LivePocket' }));
  assert.equal(chip.name, 'ticket_click');
  assert.equal(chip.params.link_kind, 'event_info_chip');
});

test('ga4-events.js: x_share_click — 카드 𝕏 공유 · 플래너 공유', () => {
  const { api } = makeEnv();
  const card = api.classifyAnchor(makeAnchor({
    className: 'btn-x-share', href: 'https://twitter.com/intent/tweet?text=hi&url=https%3A%2F%2Foshiste.com',
    text: '𝕏 공유', card: makeCard('ev-3', 'jidol'),
  }));
  assert.equal(card.name, 'x_share_click');
  assert.equal(card.params.share_surface, 'card');
  assert.equal(card.params.event_id, 'ev-3');

  const planner = api.classifyAnchor(makeAnchor({
    id: 'share-x', href: 'https://twitter.com/intent/tweet?text=plan', text: '𝕏 공유',
  }));
  assert.equal(planner.name, 'x_share_click');
  assert.equal(planner.params.share_surface, 'planner');
});

test('ga4-events.js: 내부 링크·해시·일반 외부 링크는 이벤트를 보내지 않는다', () => {
  const { api } = makeEnv();
  assert.equal(api.classifyAnchor(makeAnchor({ href: 'idol-stay.html?cat=kpop', className: 'chip', text: 'K-POP' })), null);
  assert.equal(api.classifyAnchor(makeAnchor({ href: '#top', className: 'go', text: '위로' })), null);
  assert.equal(api.classifyAnchor(makeAnchor({ href: 'https://example.com/x', className: 'ev-link' })), null);
  assert.equal(api.classifyAnchor(makeAnchor({ href: '', className: 'btn-airbnb' })), null);
});

test('ga4-events.js: filter_use — 장르·지역·형식·빠른날짜·월 탭·필터 시트', () => {
  const { api } = makeEnv();
  const at = (attrs, match) => ({
    closest(sel) { return match(sel) ? { getAttribute: (k) => (Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null) } : null; },
  });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-cat': 'chika' }, (s) => s.indexOf('data-cat') >= 0)) },
    { filter_type: 'category', filter_value: 'chika' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-region': 'osaka' }, (s) => s.indexOf('data-region]') >= 0)) },
    { filter_type: 'region', filter_value: 'osaka' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-format': 'solo' }, (s) => s.indexOf('data-format') >= 0)) },
    { filter_type: 'format', filter_value: 'solo' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-quick': 'today' }, (s) => s.indexOf('data-quick') >= 0)) },
    { filter_type: 'quick', filter_value: 'today' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-month': '' }, (s) => s.indexOf('data-month') >= 0)) },
    { filter_type: 'month', filter_value: 'all' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-month': '2027-01' }, (s) => s.indexOf('data-month') >= 0)) },
    { filter_type: 'month', filter_value: '2027-01' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-region-filter': 'kansai' }, (s) => s.indexOf('data-region-filter') >= 0)) },
    { filter_type: 'region', filter_value: 'kansai' });
  assert.deepEqual({ ...api.classifyFilter(at({}, (s) => s === '#sheet-apply')) },
    { filter_type: 'sheet_apply', filter_value: 'apply' });
  assert.deepEqual({ ...api.classifyFilter(at({}, (s) => s === '#sheet-reset')) },
    { filter_type: 'reset', filter_value: 'all' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-clear-kind': 'cat', 'data-clear-value': 'chika' }, (s) => s === '[data-clear-kind]')) },
    { filter_type: 'remove_cat', filter_value: 'chika' });
  assert.deepEqual({ ...api.classifyFilter(at({ 'data-clear-kind': 'reset', 'data-clear-value': '' }, (s) => s === '[data-clear-kind]')) },
    { filter_type: 'reset', filter_value: '' });
  assert.deepEqual({ ...api.classifyFilter(at({}, (s) => s === '#pill-preset-osaka-chika-today')) },
    { filter_type: 'preset', filter_value: 'osaka-chika-today' });
  assert.equal(api.classifyFilter(at({}, () => false)), null);
});

test('ga4-events.js: 클릭 위임 — 필터·공유·숙소·언어 토글', () => {
  const { listeners, calls, docEl } = makeEnv({ lang: 'ko' });
  const click = listeners.click[0];

  click({ target: clickTarget({ filter: { match: (s) => s.indexOf('data-cat') >= 0, el: { getAttribute: () => 'chika' } } }) });
  assert.equal(calls[0][1], 'filter_use');
  assert.equal(calls[0][2].filter_type, 'category');
  assert.equal(calls[0][2].site_language, 'ko');

  click({ target: clickTarget({ anchor: makeAnchor({ className: 'btn-x-share', href: 'https://twitter.com/intent/tweet?text=x' }) }) });
  assert.equal(calls[1][1], 'x_share_click');

  click({ target: clickTarget({ anchor: makeAnchor({ className: 'btn-airbnb', href: 'https://www.airbnb.co.kr/rooms/1' }) }) });
  assert.equal(calls[2][1], 'stay_outbound_click');

  // 언어 토글 — 클릭 시점엔 아직 KO, 60ms 뒤(=타이머 실행 시) JA 로 바뀐 상태를 읽는다
  const tEnv = makeEnv({ lang: 'ko', deferTimers: true });
  tEnv.listeners.click[0]({ target: clickTarget({ langBtn: true }) });
  assert.equal(tEnv.calls.length, 0);
  tEnv.docEl.setAttribute('data-lang', 'ja');
  tEnv.runTimers();
  assert.equal(tEnv.calls[0][1], 'language_toggle');
  assert.equal(tEnv.calls[0][2].language_from, 'ko');
  assert.equal(tEnv.calls[0][2].language_to, 'ja');
  assert.equal(tEnv.calls[0][2].site_language, 'ja');
});

test('ga4-events.js: search_use — #search 입력 디바운스, 빈 값·합성 이벤트는 무시', () => {
  const { listeners, calls } = makeEnv();
  const input = listeners.input[0];
  input({ target: { id: 'search', value: '  아메무라  ' }, isTrusted: true });
  assert.equal(calls.length, 1);
  assert.equal(calls[0][1], 'search_use');
  assert.equal(calls[0][2].search_term, '아메무라');
  assert.equal(calls[0][2].search_length, 4);
  input({ target: { id: 'search', value: '   ' }, isTrusted: true });
  input({ target: { id: 'search', value: '合成' }, isTrusted: false });
  input({ target: { id: 'other', value: 'x' }, isTrusted: true });
  assert.equal(calls.length, 1);
});

test('ga4-events.js: team_popup_open — team-card.js 의 oshiste:team-card-open 수신', () => {
  const { listeners, calls } = makeEnv({ lang: 'ja' });
  assert.equal(typeof listeners['oshiste:team-card-open'][0], 'function');
  listeners['oshiste:team-card-open'][0]({ detail: { name: 'テストチーム' } });
  assert.equal(calls[0][1], 'team_popup_open');
  assert.equal(calls[0][2].team_name, 'テストチーム');
  assert.equal(calls[0][2].site_language, 'ja');
  listeners['oshiste:team-card-open'][0]({ detail: { name: '  ' } });
  assert.equal(calls.length, 1);
});

test('ga4-events.js: event_deeplink_open — ?event= / ?team= 진입', () => {
  const ev = makeEnv({ search: '?event=portal-idol-abc&lang=ja', lang: 'ja' });
  assert.equal(ev.calls.length, 1);
  assert.equal(ev.calls[0][1], 'event_deeplink_open');
  assert.equal(ev.calls[0][2].deeplink_type, 'event');
  assert.equal(ev.calls[0][2].event_id, 'portal-idol-abc');

  const team = makeEnv({ search: '?team=sisters%E3%81%82%E3%81%AB%E3%81%BE' });
  assert.equal(team.calls[0][1], 'event_deeplink_open');
  assert.equal(team.calls[0][2].deeplink_type, 'team');
  assert.equal(team.calls[0][2].team_name, 'sistersあにま');

  const plain = makeEnv({ search: '?utm_source=x' });
  assert.equal(plain.calls.length, 0);
});

/* ---------- index.html 리다이렉트 스크립트 (P0-1 · P0-2) ---------- */
function indexRedirectScript() {
  const html = read('index.html');
  const blocks = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const script = blocks.find((s) => s.includes('__oshDest') && s.includes('location.replace'));
  assert.ok(script, 'index.html 리다이렉트 스크립트를 찾지 못함');
  return script;
}

function runIndexRedirect({ search = '', hash = '', detected = 'ko', searchAfterDetect = null } = {}) {
  const replaced = [];
  const meta = { content: '', setAttribute(k, v) { if (k === 'content') this.content = v; } };
  const metas = [];
  const docEl = { attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] || null; } };
  const loc = { search, hash, href: 'https://oshiste.com/' + search + hash, replace(u) { replaced.push(u); } };
  const env = {
    document: {
      documentElement: docEl,
      title: '',
      querySelector(sel) { return sel.indexOf('refresh') >= 0 ? meta : null; },
      querySelectorAll() { return []; },
    },
    location: loc,
    OshisteLang: {
      detect() {
        if (searchAfterDetect !== null) loc.search = searchAfterDetect;
        return detected;
      },
    },
  };
  env.window = env;
  vm.createContext(env);
  vm.runInContext(indexRedirectScript(), env);
  return { replaced, meta, env, docEl, metas };
}

test('index.html P0-2: /?utm_source=x&utm_medium=social → 리다이렉트 후에도 UTM 이 그대로 남는다', () => {
  const r = runIndexRedirect({ search: '?utm_source=x&utm_medium=social' });
  assert.deepEqual(r.replaced, ['idol-stay.html?utm_source=x&utm_medium=social']);
  assert.equal(r.meta.content, '0; url=idol-stay.html?utm_source=x&utm_medium=social');
  assert.equal(r.env.__oshDest, 'idol-stay.html?utm_source=x&utm_medium=social');
});

test('index.html P0-2: 해시(#)·team·event 파라미터도 유지한다', () => {
  const r = runIndexRedirect({ search: '?team=ABC&event=ev-9&utm_campaign=spring', hash: '#live' });
  assert.deepEqual(r.replaced, ['idol-stay.html?team=ABC&event=ev-9&utm_campaign=spring#live']);
  const h = runIndexRedirect({ search: '', hash: '#top' });
  assert.deepEqual(h.replaced, ['idol-stay.html#top']);
});

test('index.html P0-2: 기본 한국어에는 ?lang=ko 를 붙이지 않는다(canonical URL 그대로)', () => {
  const r = runIndexRedirect({ search: '', detected: 'ko' });
  assert.deepEqual(r.replaced, ['idol-stay.html']);
  // ?lang=ko 로 들어오면 lang-detect 가 주소에서 lang 을 빼고(저장값 ko) 목적지는 canonical 그대로
  const ko = runIndexRedirect({ search: '?lang=ko', detected: 'ko', searchAfterDetect: '' });
  assert.deepEqual(ko.replaced, ['idol-stay.html']);
  // 다른 파라미터가 있으면 lang 만 빼고 나머지는 유지
  const keep = runIndexRedirect({ search: '?utm_source=x&lang=ko', detected: 'ko', searchAfterDetect: '?utm_source=x' });
  assert.deepEqual(keep.replaced, ['idol-stay.html?utm_source=x']);
});

test('index.html P0-2: 일본어(?lang=ja)는 lang=ja 를 붙이고 UTM·해시를 유지한다', () => {
  const r = runIndexRedirect({ search: '?utm_source=x&utm_medium=social&lang=ja', detected: 'ja', searchAfterDetect: '?utm_source=x&utm_medium=social' });
  assert.deepEqual(r.replaced, ['idol-stay.html?lang=ja&utm_source=x&utm_medium=social']);
  const h = runIndexRedirect({ search: '?lang=ja', hash: '#ev-1', detected: 'ja', searchAfterDetect: '' });
  assert.deepEqual(h.replaced, ['idol-stay.html?lang=ja#ev-1']);
});

test('index.html P0-1: 검색용 KO/JA 제목·설명으로 바꾼다 — "이동" 안내 문구가 아니다', () => {
  const ko = runIndexRedirect({});
  assert.doesNotMatch(ko.env.document.title, /이동/);
  assert.match(ko.env.document.title, /오시스테/);
  assert.match(ko.env.document.title, /공연 일정/);
  assert.doesNotMatch(ko.env.document.title, /[\u3040-\u30ff\u4e00-\u9fff]/);
  const ja = runIndexRedirect({ detected: 'ja' });
  assert.match(ja.env.document.title, /推しステ/);
  assert.doesNotMatch(ja.env.document.title, /移動/);
});

/* ---------- JA 진입 스텁 리다이렉트 (해시 보존) ---------- */
function runJaStub(file, { search = '', hash = '' } = {}) {
  const html = read(file);
  const blocks = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const script = blocks.find((s) => s.includes('rest.push') && s.includes('location.replace'));
  assert.ok(script, file + ' 리다이렉트 스크립트 없음');
  const replaced = [];
  const loc = { search, hash, replace(u) { replaced.push(u); } };
  const env = { location: loc, OshisteLang: { save() {} } };
  env.window = env;
  vm.createContext(env);
  vm.runInContext(script, env);
  return replaced;
}

test('JA 진입 스텁 5장: 리다이렉트가 쿼리와 해시를 유지한다(GA4 태그 없음)', () => {
  const targets = {
    'index-ja.html': 'idol-stay.html',
    'idol-stay-ja.html': 'idol-stay.html',
    'rookies-ja.html': 'rookies.html',
    'venues-ja.html': 'venues.html',
    'osaka-today-ja.html': 'osaka-today.html',
  };
  for (const [file, target] of Object.entries(targets)) {
    const html = read(file);
    assert.ok(!html.includes('googletagmanager.com/gtag'), file + ' 스텁에 GA4 로더가 있으면 안 된다');
    assert.ok(!html.includes('ga4-events.js'), file + ' 스텁에 이벤트 스크립트가 있으면 안 된다');
    const got = runJaStub(file, { search: '?utm_source=x&event=ev-1', hash: '#sec' });
    assert.deepEqual(got, [target + '?utm_source=x&event=ev-1&lang=ja#sec'], file);
    const plain = runJaStub(file, { search: '' });
    assert.deepEqual(plain, [target + '?lang=ja'], file);
  }
});
