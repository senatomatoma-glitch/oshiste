const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const PAGE = read('rookies.html');
const DOC = JSON.parse(read('data/idol_rookies.json'));

const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;
const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;

const cardTags = () => PAGE.match(/<article class="rk-card"[^>]*>/g) || [];
const attrOf = (tag, name) => {
  const m = tag.match(new RegExp(name + '="([^"]*)"'));
  return m ? m[1] : '';
};

function makeEl(attrs) {
  const listeners = {};
  const el = {
    hidden: false,
    attrs: Object.assign({}, attrs),
    classes: {},
    getAttribute(n) { return Object.prototype.hasOwnProperty.call(el.attrs, n) ? el.attrs[n] : null; },
    setAttribute(n, v) { el.attrs[n] = String(v); },
    classList: { toggle(n, force) { el.classes[n] = !!force; } },
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    click() { (listeners.click || []).forEach((fn) => fn()); },
  };
  return el;
}

function loadPageControls() {
  const scripts = [...PAGE.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const code = scripts.find((s) => s.includes('data-rk-month-tab') && s.includes('data-rk-card'));
  assert.ok(code, 'inline rookies filter script missing');

  const cards = cardTags().map((tag) => makeEl({
    'data-rk-card': '', 'data-id': attrOf(tag, 'data-id'), 'data-kind': attrOf(tag, 'data-kind'),
    'data-badge': attrOf(tag, 'data-badge'), 'data-month': attrOf(tag, 'data-month'),
  }));
  const tabs = [...PAGE.matchAll(/<button[^>]*data-rk-month-tab="([^"]*)"[^>]*>/g)].map((m) => makeEl({ 'data-rk-month-tab': m[1] }));
  const kinds = [...PAGE.matchAll(/<button[^>]*data-rk-kind-chip="([^"]*)"[^>]*>/g)].map((m) => makeEl({ 'data-rk-kind-chip': m[1] }));
  const empty = makeEl({ id: 'rk-empty' });
  empty.hidden = true;

  const document = {
    querySelectorAll(sel) {
      if (sel === '[data-rk-month-tab]') return tabs;
      if (sel === '[data-rk-kind-chip]') return kinds;
      if (sel === '[data-rk-card]') return cards;
      return [];
    },
    getElementById(id) { return id === 'rk-empty' ? empty : null; },
  };
  const ctx = { document };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  return { cards, tabs, kinds, empty };
}

test('data/idol_rookies.json: 이번 달·다음 달 창, 건수 일관성, 데모 예시 포함/제외', () => {
  const c = DOC.counts;
  assert.equal(c.total, DOC.events.length);
  assert.equal(c.debut + c.member_restart, c.total);
  assert.equal(c.new_member + c.restart, c.member_restart);
  assert.equal(Object.values(c.byMonth).reduce((a, b) => a + b, 0), c.total);
  assert.equal(DOC.window.months.length, 2);
  assert.ok(c.total >= 5, 'total=' + c.total);
  const titles = DOC.events.map((e) => e.titleJa).join(' / ');
  for (const needle of ['SUGAR SPARK', 'SNiPER', 'I♡DEVIL', 'ケセラブルー']) assert.ok(titles.includes(needle), needle);
  for (const bad of ['15周年', '新衣装', '1st LIVE TOUR', '1st One-Man Tour']) assert.ok(!titles.includes(bad), bad);
  for (const e of DOC.events) {
    assert.ok(['debut', 'member_restart'].includes(e.kind), e.id);
    assert.ok(['debut', 'new_member', 'restart'].includes(e.badge), e.id);
    assert.ok(e.keyword, e.id);
    assert.ok(e.end >= DOC.today, e.id + ' ended');
  }
  const kes = DOC.events.filter((e) => e.titleJa.includes('ケセラブルー'));
  assert.equal(kes.length, 1, 'ケセラブルー 두 포털은 1건으로 병합');
  assert.equal(kes[0].mergedIds.length, 2);
});

test('rookies.html: 카드 DOM 이 JSON 과 1:1 (id·구분·배지·월)', () => {
  const tags = cardTags();
  assert.equal(tags.length, DOC.events.length);
  assert.equal(PAGE.split('class="rk-badge ').length - 1, DOC.events.length);
  for (const e of DOC.events) {
    const found = tags.find((t) => attrOf(t, 'data-id') === e.id);
    assert.ok(found, e.id);
    assert.equal(attrOf(found, 'data-kind'), e.kind, e.id);
    assert.equal(attrOf(found, 'data-badge'), e.badge, e.id);
    assert.equal(attrOf(found, 'data-month'), e.month, e.id);
  }
  // 배지 문구 KO/JA 쌍
  assert.ok(PAGE.includes('data-ko="데뷔" data-ja="デビュー"'));
  assert.ok(PAGE.includes('data-ko="신멤버" data-ja="新メンバー"'));
  assert.ok(PAGE.includes('data-ko="재시동" data-ja="再始動"'));
});

test('rookies.html: 월 탭 두 달 + 구분 칩, 건수 표기 일치', () => {
  for (const m of DOC.window.months) {
    assert.ok(PAGE.includes(`data-rk-month-tab="${m}"`), m);
    const label = m.slice(0, 4) + '.' + Number(m.slice(5, 7));
    assert.ok(PAGE.includes(label), label);
  }
  assert.ok(PAGE.includes('data-rk-month-tab="all"'));
  assert.ok(PAGE.includes('data-rk-kind-chip="debut"'));
  assert.ok(PAGE.includes('data-rk-kind-chip="member_restart"'));
});

test('rookies.html: 상단·하단 PR 배너가 ads.html 로 연결', () => {
  assert.equal(PAGE.split('class="pr-banner"').length - 1, 2);
  const top = PAGE.indexOf('id="pr-banner-top"');
  const bottom = PAGE.indexOf('id="pr-banner-bottom"');
  const firstCard = PAGE.indexOf('<article class="rk-card"');
  const lastCard = PAGE.lastIndexOf('</article>');
  assert.ok(top >= 0 && bottom >= 0);
  assert.ok(top < firstCard && bottom > lastCard);
  assert.ok(PAGE.includes('id="pr-banner-top" href="ads.html"'));
  assert.ok(PAGE.includes('id="pr-banner-bottom" href="ads.html"'));
});

test('인라인 필터: 월 탭·구분 칩으로 카드가 걸러지고 빈 결과는 안내를 보인다', () => {
  const { cards, tabs, kinds, empty } = loadPageControls();
  assert.equal(cards.length, DOC.events.length);
  assert.ok(cards.every((c) => c.hidden === false), '기본은 전체 표시');
  assert.equal(empty.hidden, true);

  const [m1, m2] = DOC.window.months;
  const tabFor = (m) => tabs.find((t) => t.getAttribute('data-rk-month-tab') === m);
  const kindFor = (k) => kinds.find((t) => t.getAttribute('data-rk-kind-chip') === k);

  tabFor(m1).click();
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.getAttribute('data-month')), cards
    .filter((c) => c.getAttribute('data-month') === m1).map((c) => c.getAttribute('data-month')));
  assert.equal(cards.filter((c) => !c.hidden).length, DOC.counts.byMonth[m1]);
  assert.equal(tabFor(m1).getAttribute('aria-selected'), 'true');

  kindFor('debut').click();
  const visible = cards.filter((c) => !c.hidden);
  assert.ok(visible.every((c) => c.getAttribute('data-kind') === 'debut'));
  assert.equal(visible.length, DOC.events.filter((e) => e.month === m1 && e.kind === 'debut').length);

  tabFor(m2).click(); // 구분 칩 'debut' 유지 상태에서 다음 달로
  const v2 = cards.filter((c) => !c.hidden);
  assert.equal(v2.length, DOC.events.filter((e) => e.month === m2 && e.kind === 'debut').length);

  tabFor('all').click();
  kindFor('all').click();
  assert.equal(cards.filter((c) => !c.hidden).length, DOC.events.length);
  assert.equal(empty.hidden, true);
});

test('rookies.html: KO/JA 쌍에 다른 언어 0건 · 헤더/타이틀 전환 요소', () => {
  const body = PAGE.split('</head>')[1];
  const kos = [...body.matchAll(/data-ko="([^"]*)"/g)].map((m) => m[1]);
  const jas = [...body.matchAll(/data-ja="([^"]*)"/g)].map((m) => m[1]);
  assert.ok(kos.length > 50 && kos.length === jas.length);
  for (const v of kos) assert.ok(!JA.test(v), 'data-ko has JA: ' + v);
  for (const v of jas) assert.ok(!HANGUL.test(v), 'data-ja has Hangul: ' + v);
  assert.ok(body.includes('<h1 data-ko="🌟 이달의 신인" data-ja="🌟 今月の新人">'));
  assert.ok(body.includes('id="lang-toggle"'));
  assert.ok(PAGE.includes('assets/landing.js'));
  assert.ok(PAGE.includes('assets/lang-detect.js'));
});
