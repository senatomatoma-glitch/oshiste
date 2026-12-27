const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;
const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;

const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const TEAM_CARD = read('assets/team-card.js');
const TOP_JS = read('assets/top.js');
const PLANNER_JS = read('assets/planner.js');

function loadCore(rel, name) {
  const ctx = {
    console, TextEncoder, Date, Math, JSON, String, Number, Array, Object, Set, Map,
    parseInt, isNaN, RegExp, decodeURIComponent, encodeURIComponent
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(read(rel), ctx);
  assert.ok(ctx[name], `${name} should be exposed`);
  return ctx[name];
}
const planner = loadCore('assets/planner.js', 'PlannerCore');
const top = loadCore('assets/top.js', 'TopCore');
const plain = (x) => JSON.parse(JSON.stringify(x));

/* ---------- 1) 내 오시: team-card.js 모달 토글 + oshi:v1 ---------- */
function loadTeamCard() {
  const store = {};
  const fires = [];
  const ctx = {
    console,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); },
      removeItem(k) { delete store[k]; },
      get length() { return Object.keys(store).length; },
      key(i) { return Object.keys(store)[i]; }
    },
    document: {
      addEventListener() {},
      dispatchEvent(ev) { fires.push(ev); },
      readyState: 'complete',
      documentElement: { getAttribute() { return 'ko'; }, setAttribute() {} },
      getElementById() { return null; },
      querySelector() { return null; },
      querySelectorAll() { return []; },
      createElement() {
        return {
          classList: { toggle() {}, add() {}, remove() {} },
          setAttribute() {}, appendChild() {}, addEventListener() {}, style: {}
        };
      },
      body: { appendChild() {} }
    },
    CustomEvent: function (type, opts) { this.type = type; this.detail = opts && opts.detail; },
    MutationObserver: function () { this.observe = () => {}; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  assert.ok(ctx.window.OshisteTeamCard, 'OshisteTeamCard exposed');
  return { api: ctx.window.OshisteTeamCard, store, fires };
}

test('team-card.js: oshi:v1 키와 정규화 teamKey(team_videos teamKey 와 동일 규칙)', () => {
  const { api } = loadTeamCard();
  assert.equal(api.OSHI_KEY, 'oshi:v1');
  assert.equal(api._norm('Mrs. GREEN APPLE'), 'mrsgreenapple');
  assert.equal(api._norm('宇宙∞プラネクシア'), '宇宙プラネクシア');
  assert.equal(api._norm('W.ダブルヴィー'), 'wダブルヴィー');
  assert.equal(api.oshiKeyOf('Mrs. GREEN APPLE', null), 'mrsgreenapple');
  assert.equal(api.oshiKeyOf('별칭', { name: 'Chance Movement' }), 'chancemovement');
});

test('team-card.js: 💗 오시 등록 토글이 oshi:v1 JSON 배열을 쓰고 변경 이벤트를 보낸다', () => {
  const { api, store, fires } = loadTeamCard();
  assert.deepEqual(plain(api.readOshi()), []);
  assert.equal(api.readOshi.call ? true : false, true);
  assert.equal(api.toggleOshi('mrsgreenapple'), true);
  assert.equal(store['oshi:v1'], '["mrsgreenapple"]');
  assert.deepEqual(plain(api.readOshi()), ['mrsgreenapple']);
  assert.ok(fires.some((e) => e.type === 'oshiste:oshi-change'));
  // 중복 등록 없음
  api.toggleOshi('mrsgreenapple');
  api.toggleOshi('mrsgreenapple');
  assert.deepEqual(plain(api.readOshi()), ['mrsgreenapple']);
  assert.equal(api.toggleOshi('mrsgreenapple'), false);
  assert.equal(store['oshi:v1'], '[]');
});

test('team-card.js: 오시 등록/중 버튼 문구가 KO·JA 언어에 맞게 있다', () => {
  assert.ok(TEAM_CARD.includes('oshiAdd: "💗 오시 등록"'));
  assert.ok(TEAM_CARD.includes('oshiOn: "💗 오시 중"'));
  assert.ok(TEAM_CARD.includes('oshiAdd: "💗 推し登録"'));
  assert.ok(TEAM_CARD.includes('oshiOn: "💗 推し中"'));
  assert.ok(TEAM_CARD.includes('data-oshi-team'));
  assert.ok(TEAM_CARD.includes('tc-oshi-btn'));
  const koBlock = TEAM_CARD.split('ko: {')[1].split('ja: {')[0];
  const jaBlock = TEAM_CARD.split('ja: {')[1];
  for (const m of koBlock.matchAll(/oshi(?:Add|On): "([^"]+)"/g)) assert.equal(JA.test(m[1]), false, m[1]);
  for (const m of jaBlock.matchAll(/oshi(?:Add|On): "([^"]+)"/g)) assert.equal(HANGUL.test(m[1]), false, m[1]);
});

/* ---------- 2) idol-stay.html 💗 내 오시 바 ---------- */
function fakeEl() {
  const cls = new Set();
  return {
    hidden: false, dataset: {}, style: {}, innerHTML: '', textContent: '', value: '', title: '',
    classList: {
      toggle(c, on) { const w = on === undefined ? !cls.has(c) : !!on; if (w) cls.add(c); else cls.delete(c); return w; },
      add(c) { cls.add(c); }, remove(c) { cls.delete(c); }, contains(c) { return cls.has(c); }
    },
    setAttribute() {}, getAttribute() { return null; }, addEventListener() {},
    querySelector() { return null; }, querySelectorAll() { return []; },
    appendChild() {}, remove() {}, click() {}, closest() { return null; }
  };
}
function loadTemplateRuntime() {
  const m = TPL.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(m, 'template filter script');
  const ctx = {
    document: {
      querySelectorAll() { return []; },
      getElementById() { return fakeEl(); },
      querySelector() { return null; },
      createElement() { return fakeEl(); },
      documentElement: { getAttribute() { return 'ko'; }, setAttribute() {} },
      body: fakeEl()
    },
    localStorage: { getItem() { return null; }, setItem() {}, removeItem() {} },
    TextEncoder, Date, Math, JSON, String, Number, Array, Object, Set, Map, console
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(m[1], ctx);
  return ctx;
}
const rt = loadTemplateRuntime();

test('idol-stay 템플릿/生成页: oshi:v1 · 내 오시 바 · D-Day 라벨 배선', () => {
  for (const [name, text] of [['template', TPL], ['idol-stay.html', PAGE]]) {
    assert.ok(text.includes('id="oshi-bar"'), name);
    assert.ok(text.includes('id="oshi-chips"'), name);
    assert.ok(text.includes('const OSHI_KEY = "oshi:v1";'), name);
    assert.ok(text.includes('function renderOshiBar()'), name);
    assert.ok(text.includes('function oshiNextLabelFrom('), name);
    assert.ok(text.includes('data-oshi-team'), name);
    assert.ok(text.includes('data-oshi-remove'), name);
    assert.ok(text.includes('oshiste:oshi-change'), name);
    assert.ok(text.includes('CARD_TEAM_KEYS') && text.includes('activeOshi'), name);
    assert.ok(text.includes('if (activeOshi && !(CARD_TEAM_KEYS.get(card) && CARD_TEAM_KEYS.get(card).has(activeOshi))) return false;'), name);
    // 오시 0팀이면 hidden — 초기 마크업에서 숨김
    assert.ok(/<section class="oshi-bar" id="oshi-bar"[^>]*hidden/.test(text), name);
    // 바 제목/버튼 KO·JA 쌍
    assert.ok(text.includes('data-ko="💗 내 오시" data-ja="💗 推し"'), name);
    assert.ok(text.includes('data-ko="+ 오시 추가" data-ja="+ 推し追加"'), name);
  }
});

test('idol-stay 템플릿 런타임: teamKey 정규화 + 다음 공연 D-Day 라벨(오늘·진행 중·예정 없음)', () => {
  assert.equal(rt.normTeam('Mrs. GREEN APPLE'), 'mrsgreenapple');
  assert.equal(rt.normTeam('宇宙∞プラネクシア'), '宇宙プラネクシア');
  assert.equal(rt.normTeam('W.ダブルヴィー'), 'wダブルヴィー');
  assert.equal(rt.oshiNextLabelFrom([{ start: '2027-01-03', end: '2027-01-03' }], '2026-12-22', false), 'D-12');
  assert.equal(rt.oshiNextLabelFrom([{ start: '2027-01-03', end: '2027-01-03' }], '2026-12-22', true), 'D-12');
  // 가장 가까운 공연을 고른다
  assert.equal(rt.oshiNextLabelFrom([
    { start: '2027-02-10', end: '2027-02-11' }, { start: '2026-12-31', end: '2026-12-31' }
  ], '2026-12-22', false), 'D-9');
  assert.equal(rt.oshiNextLabelFrom([{ start: '2026-12-22', end: '2026-12-22' }], '2026-12-22', false), 'D-DAY');
  assert.equal(rt.oshiNextLabelFrom([{ start: '2026-12-20', end: '2026-12-23' }], '2026-12-22', false), '진행 중');
  assert.equal(rt.oshiNextLabelFrom([{ start: '2026-12-20', end: '2026-12-23' }], '2026-12-22', true), '開催中');
  // 끝난 공연만 → 예정 없음 / 予定なし
  assert.equal(rt.oshiNextLabelFrom([{ start: '2026-12-01', end: '2026-12-10' }], '2026-12-22', false), '예정 없음');
  assert.equal(rt.oshiNextLabelFrom([{ start: '2026-12-01', end: '2026-12-10' }], '2026-12-22', true), '予定なし');
  assert.equal(rt.oshiNextLabelFrom([], '2026-12-22', false), '예정 없음');
  assert.equal(rt.oshiNextLabelFrom([], '2026-12-22', true), '予定なし');
  // 라벨 언어 순수성
  assert.equal(JA.test(rt.oshiNextLabelFrom([], '2026-12-22', false)), false);
  assert.equal(HANGUL.test(rt.oshiNextLabelFrom([], '2026-12-22', true)), false);
});

/* ---------- 3) planner.html 원정 링크 공유 ---------- */
test('planner.js: #share= 해시 인코딩·파싱·30건 상한·중복/불량 제거', () => {
  assert.equal(planner.SHARE_MAX, 30);
  assert.deepEqual(plain(planner.sanitizeShareIds(['a', 'b', 'a', '', 'bad id!', '../x'])), ['a', 'b']);
  const many = Array.from({ length: 45 }, (_, i) => 'ev-' + i);
  assert.equal(planner.sanitizeShareIds(many).length, 30);
  assert.equal(planner.buildShareHash(['a', 'b']), '#share=a,b');
  assert.equal(planner.buildShareHash([]), '');
  assert.deepEqual(plain(planner.parseShareHash('#share=a,b,c')), ['a', 'b', 'c']);
  assert.deepEqual(plain(planner.parseShareHash('share=a%2Cb')), ['a', 'b']);
  assert.deepEqual(plain(planner.parseShareHash('#other=1&share=a,b')), ['a', 'b']);
  assert.deepEqual(plain(planner.parseShareHash('#')), []);
  assert.deepEqual(plain(planner.parseShareHash('')), []);
  // sanitize 왕복
  assert.deepEqual(plain(planner.parseShareHash(planner.buildShareHash(many))), many.slice(0, 30));
  // 기존 해시는 지우고 새로 붙인다
  assert.equal(planner.buildShareUrl('https://x.test/planner.html#share=old', ['n1', 'n2']),
    'https://x.test/planner.html#share=n1,n2');
  assert.equal(planner.buildShareUrl('https://x.test/planner.html', []), 'https://x.test/planner.html');
});

test('planner.js: 𝕏 인텐트 URL과 내 찜 보존 병합', () => {
  const url = planner.buildTweetIntent('오시스테 🎤 2건', 'https://x.test/planner.html#share=a,b');
  assert.ok(url.startsWith('https://twitter.com/intent/tweet?text='));
  assert.ok(url.includes('&url=' + encodeURIComponent('https://x.test/planner.html#share=a,b')));
  assert.ok(decodeURIComponent(url.split('text=')[1].split('&url=')[0]).includes('오시스테'));
  // 기존 찜은 그대로 두고 없는 것만 추가한다
  assert.deepEqual(plain(planner.shareIdsToAdd(['mine-1', 'a'], ['a', 'b', 'c'])), ['b', 'c']);
  assert.deepEqual(plain(planner.shareIdsToAdd([], ['a', 'b'])), ['a', 'b']);
  assert.deepEqual(plain(planner.shareIdsToAdd(['a'], ['a'])), []);
});

test('planner: 새 공유 문구 KO·JA 언어 순수성 + KR/JA 키 일치', () => {
  assert.deepEqual(Object.keys(planner.STR.ko).sort(), Object.keys(planner.STR.ja).sort());
  for (const key of ['shareCopy', 'shareX', 'shareCopied', 'shareFailed', 'shareEmpty',
    'shareTweet', 'shareBadge', 'shareMeta', 'shareBannerTitle', 'shareBannerSub',
    'shareAddBtn', 'shareAdded', 'shareAddedNone']) {
    const ko = planner.STR.ko[key], ja = planner.STR.ja[key];
    assert.ok(ko !== undefined && ja !== undefined, key);
    const koOut = typeof ko === 'function' ? ko(3) : ko;
    const jaOut = typeof ja === 'function' ? ja(3) : ja;
    assert.equal(JA.test(koOut), false, `ko.${key}: ${koOut}`);
    assert.equal(HANGUL.test(jaOut), false, `ja.${key}: ${jaOut}`);
  }
  assert.equal(planner.STR.ko.shareCopied, '복사 완료!');
  assert.equal(planner.STR.ja.shareCopied, 'コピーしました！');
  assert.equal(planner.STR.ko.shareAddBtn, '내 플래너에 추가하기');
  assert.equal(planner.STR.ja.shareAddBtn, 'マイプランナーに追加する');
  assert.equal(planner.STR.ko.shareBannerTitle, '공유받은 원정 일정');
  assert.equal(planner.STR.ja.shareBannerTitle, '共有された参戦予定');
});

test('planner.html/planner.js: 공유 버튼·배너·토스트·해시 배선', () => {
  const html = read('planner.html');
  assert.ok(html.includes('id="share-copy"'));
  assert.ok(html.includes('data-ko="🔗 내 원정 링크 복사" data-ja="🔗 参戦予定をシェア"'));
  assert.ok(html.includes('id="share-x"'));
  assert.ok(html.includes('data-ko="𝕏 공유" data-ja="𝕏 シェア"'));
  assert.ok(html.includes('id="share-banner"'));
  assert.ok(html.includes('data-ko="공유받은 원정 일정" data-ja="共有された参戦予定"'));
  assert.ok(html.includes('id="share-add-btn"'));
  assert.ok(html.includes('id="toast"'));
  for (const needle of ['function parseShareHash', 'function buildShareHash', 'function buildShareUrl',
    'function buildTweetIntent', 'function shareIdsToAdd', 'function copyShareLink', 'function addSharedToPlanner',
    'shareIdsToAdd(readFavIds(), valid)', 'localStorage.setItem("fav:" + id, "1")',
    'history.replaceState', 'hashchange', 'twitter.com/intent/tweet']) {
    assert.ok(PLANNER_JS.includes(needle), needle);
  }
  // 기존 내 찜을 지우지 않는다 — 추가 함수 안에 removeItem 없이 추가만 한다
  const addFn = PLANNER_JS.slice(PLANNER_JS.indexOf('function addSharedToPlanner()'), PLANNER_JS.indexOf('function renderOverlapBanner()'));
  assert.ok(addFn.includes('localStorage.setItem("fav:" + id, "1")'));
  assert.ok(!addFn.includes('removeItem'));
});

/* ---------- 4) top.html ☆ 찜 토글이 fav:<id> 공유 ---------- */
test('top.js: favIdsForEvent — 단일/여러 날짜 카드의 eventIds 전부, fav:<id> 키', () => {
  assert.equal(top.FAV_PREFIX, 'fav:');
  assert.equal(top.favKey('abc'), 'fav:abc');
  assert.deepEqual(plain(top.favIdsForEvent({ eventId: 'solo' })), ['solo']);
  const multi = {
    eventId: 'bts-tokyo-20270408',
    dates: [{ eventId: 'bts-sapporo-20270327' }, { eventId: 'bts-tokyo-20270408' }, { eventId: 'bts-tokyo-20270424' }]
  };
  assert.deepEqual(plain(top.favIdsForEvent(multi)), ['bts-sapporo-20270327', 'bts-tokyo-20270408', 'bts-tokyo-20270424']);
  // 중복 제거
  assert.deepEqual(plain(top.favIdsForEvent({ eventId: 'a', dates: [{ eventId: 'a' }, { eventId: 'a' }] })), ['a']);
});

test('top.js: ★ 찜 문구 KO·JA 언어 순수성 (단일/여러 일정)', () => {
  for (const key of ['fav', 'faved', 'favMulti', 'favedMulti', 'favAria', 'favAriaOn', 'favAriaMulti', 'favAriaMultiOn']) {
    const ko = top.STR.ko[key], ja = top.STR.ja[key];
    const koOut = typeof ko === 'function' ? (key.endsWith('Multi') || key.endsWith('MultiOn') ? ko('팀', 3) : ko('팀')) : ko;
    const jaOut = typeof ja === 'function' ? (key.endsWith('Multi') || key.endsWith('MultiOn') ? ja('チーム', 3) : ja('チーム')) : ja;
    assert.equal(JA.test(koOut), false, `ko.${key}: ${koOut}`);
    assert.equal(HANGUL.test(jaOut), false, `ja.${key}: ${jaOut}`);
  }
  assert.equal(top.STR.ko.fav, '☆ 찜');
  assert.equal(top.STR.ja.fav, '☆ 保存');
  assert.equal(top.STR.ko.favedMulti(3), '★ 찜 3일정');
  assert.equal(top.STR.ja.favedMulti(3), '★ 保存 3日程');
});

test('top.js/top.html: ☆ 찜 버튼·aria-pressed·fav:<id>·내 원정 보기 배선', () => {
  for (const needle of ['data-fav-toggle', 'fav-btn', 'aria-pressed', 'favKey(id)', 'FAV_PREFIX',
    'toggleFavByEventId', 'updateFavUi', 'writeFavId']) {
    assert.ok(TOP_JS.includes(needle), needle);
  }
  const html = read('top.html');
  assert.ok(html.includes('href="planner.html"'));
  assert.ok(html.includes('data-ko="🗓️ 내 원정 보기" data-ja="🗓️ 参戦予定を見る"'));
  assert.ok(read('assets/top.css').includes('.fav-btn'));
});

test('top10 모든 카드의 찜 id 가 planner 색인·idol-stay 카드에 모두 존재한다', () => {
  const topDoc = JSON.parse(read('data/oshiste_top10.json'));
  const plannerIds = new Set(JSON.parse(read('data/idol_planner_events.json')).events.map((e) => e.id));
  const page = require('./oshiste_page_helper.js').fullPageHtml();  // ① 인라인 40장 + 지연 로딩 청크 카드 전체
  for (const ev of topDoc.events) {
    const ids = top.favIdsForEvent(ev);
    assert.ok(ids.length >= 1, ev.eventId);
    if (Array.isArray(ev.dates) && ev.dates.length) assert.equal(ids.length, ev.dates.length, ev.eventId);
    for (const id of ids) {
      assert.ok(plannerIds.has(id), `planner missing ${id}`);
      assert.ok(page.includes('data-id="' + id + '"'), `idol-stay missing ${id}`);
    }
  }
});

/* ---------- 5) 템플릿 자동 생성 일치 ---------- */
test('idol-stay 템플릿과 생성 페이지의 오시 바 블록이 동일하다', () => {
  const grab = (s, a, b) => { const i = s.indexOf(a); const j = s.indexOf(b, i); assert.ok(i >= 0 && j > i, a); return s.slice(i, j); };
  const ranges = [
    ['    /* OSHISTE_OSHI_BAR', '    /* /OSHISTE_OSHI_BAR */'],
    ['    <section class="oshi-bar"', '    <section class="controls"'],
    ['    // OSHISTE_OSHI_BAR —', '    function syncFavToggle'],
    ['    {\n      const oshiBar =', '    function currentLang']
  ];
  for (const [a, b] of ranges) assert.equal(grab(TPL, a, b), grab(PAGE, a, b), a.slice(0, 40));
});
