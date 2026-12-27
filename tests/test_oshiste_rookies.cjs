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

function loadPageControls(opts) {
  opts = opts || {};
  const scripts = [...PAGE.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const code = scripts.find((s) => s.includes('data-rk-month-tab') && s.includes('data-rk-card'));
  assert.ok(code, 'inline rookies filter script missing');

  const cardDefs = opts.cards || cardTags().map((tag) => ({
    'data-rk-card': '', 'data-id': attrOf(tag, 'data-id'), 'data-kind': attrOf(tag, 'data-kind'),
    'data-badge': attrOf(tag, 'data-badge'), 'data-month': attrOf(tag, 'data-month'),
    'data-region-group': attrOf(tag, 'data-region-group'),
  }));
  const cards = cardDefs.map((attrs) => makeEl(attrs));
  const tabs = (opts.tabs || [...PAGE.matchAll(/<button[^>]*data-rk-month-tab="([^"]*)"[^>]*>/g)].map((m) => ({ 'data-rk-month-tab': m[1] })))
    .map((attrs) => makeEl(attrs));
  const kinds = (opts.kinds || [...PAGE.matchAll(/<button[^>]*data-rk-kind-chip="([^"]*)"[^>]*>/g)].map((m) => ({ 'data-rk-kind-chip': m[1] })))
    .map((attrs) => makeEl(attrs));
  const regions = (opts.regions || [...PAGE.matchAll(/<button[^>]*data-rk-region-tab="([^"]*)"[^>]*>/g)].map((m) => ({ 'data-rk-region-tab': m[1] })))
    .map((attrs) => makeEl(attrs));
  const empty = makeEl({ id: 'rk-empty' });
  empty.hidden = true;
  const result = makeEl({ id: 'rk-result' });
  const documentElement = makeEl({ lang: opts.lang || 'ko', 'data-lang': opts.lang || 'ko' });
  const langToggle = makeEl({ id: 'lang-toggle' });

  const document = {
    documentElement,
    querySelectorAll(sel) {
      if (sel === '[data-rk-month-tab]') return tabs;
      if (sel === '[data-rk-kind-chip]') return kinds;
      if (sel === '[data-rk-region-tab]') return regions;
      if (sel === '[data-rk-card]') return cards;
      return [];
    },
    getElementById(id) {
      if (id === 'rk-empty') return empty;
      if (id === 'rk-result') return result;
      if (id === 'lang-toggle') return langToggle;
      return null;
    },
  };
  const ctx = { document };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  return { cards, tabs, kinds, regions, empty, result, documentElement, langToggle };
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
  // 도쿄 확장(2026-12-27) 후 케세라부르는 도쿄(1/18)·오사카(1/31) 2회차 — 각각 1건, 오사카 쪽 mergedIds 1개.
  const kes = DOC.events.filter((e) => e.titleJa.includes('ケセラブルー'));
  assert.deepEqual(kes.map((e) => e.start).sort(), ['2027-01-18', '2027-01-31']);
  const osakaKes = kes.find((e) => e.start === '2027-01-31');
  assert.equal(osakaKes.id, 'portal-tick-af5c103835');
  assert.deepEqual(osakaKes.mergedIds, ['portal-tick-af5c103835']);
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
  // 배지 문구 KO/JA 쌍 (비아이돌 밴드 ZIYOLA 제외 뒤로는 재시동 배지가 없다 — 데뷔·신멤버 배지만)
  assert.ok(PAGE.includes('data-ko="데뷔" data-ja="デビュー"'));
  assert.ok(PAGE.includes('data-ko="신멤버" data-ja="新メンバー"'));
  assert.ok(!PAGE.includes('data-ko="재시동" data-ja="再始動"'));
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

const cardsById = () => {
  const out = {};
  for (const m of PAGE.matchAll(/<article class="rk-card"[^>]*>.*?<\/article>/gs)) {
    out[attrOf(m[0].slice(0, m[0].indexOf('>') + 1), 'data-id')] = m[0];
  }
  return out;
};

test('rookies.html: 👥 멤버 블록 — 검증된 팀만, 사진·이름·X 는 JSON 과 1:1', () => {
  const cards = cardsById();
  let withMembers = 0;
  for (const e of DOC.events) {
    const block = cards[e.id];
    assert.ok(block, e.id);
    const members = (e.teamProfile && e.teamProfile.members) || [];
    const has = block.includes('class="rk-members"');
    assert.equal(has, members.length > 0, e.id);
    if (!has) continue;
    withMembers += 1;
    assert.ok(block.includes(`data-rk-members="${members.length}"`), e.id);
    assert.ok(block.includes('data-ko="👥 멤버" data-ja="👥 メンバー"'), e.id);
    assert.ok(block.includes(`data-ko="${members.length}명" data-ja="${members.length}人"`), e.id);
    const xLinks = members.filter((m) => m.xUrl).length;
    assert.equal((block.match(/class="rk-mem-x"/g) || []).length, xLinks, e.id);
    const photos = members.filter((m) => m.photo).length;
    assert.equal((block.match(/class="rk-mem-photo"/g) || []).length, photos, e.id);
    for (const m of members) {
      // T-362: 독음 미확정 멤버(甘追いちご)는 nameKo 없이 KO 칸을 비운다 (小鞠もあ는 12/27 공식 표기로 nameKo 생김)
      const ko = m.nameKo || '';
      assert.ok(block.includes(`data-ko="${ko}" data-ja="${m.name}"`), e.id + ' ' + m.name);
      if (m.xUrl) assert.ok(block.includes(`href="${m.xUrl}"`), m.xUrl);
      if (m.photo) assert.ok(block.includes(`src="${m.photo}"`), m.photo);
    }
    // X 버튼은 data-ko/data-ja 텍스트 쌍을 달면 applyLang 이 𝕏 글자를 덮어쓴다 — aria 전용만
    for (const a of block.match(/<a class="rk-mem-x"[^>]*>/g) || []) {
      assert.ok(!a.includes('data-ko='), a);
      assert.ok(a.includes('data-aria-ko='), a);
      assert.ok(a.includes('data-aria-ja='), a);
    }
    // 사진·X 가 모두 없는 멤버만 있는 팀은 텍스트 칩만
    if (xLinks === 0 && photos === 0) {
      assert.equal((block.match(/class="rk-mem-chip"/g) || []).length, members.length, e.id);
      assert.ok(!block.includes('class="rk-mem-x"'), e.id);
    }
  }
  assert.equal(withMembers, DOC.events.filter((e) => ((e.teamProfile || {}).members || []).length).length);
  assert.ok(withMembers >= 7, 'SUGAR SPARK · ワッツ◎さーくる · LuvHz · SNiPER · I♡DEVIL · ケセラブルー · G.O.A.T. (+ 도쿄 확장 팀)');
  const spark = DOC.events.find((e) => e.teamKey === 'sugarspark');
  assert.equal(spark.teamProfile.members.length, 5);
  assert.ok(spark.teamProfile.bioJa && !spark.teamProfile.bioKo);
  assert.ok(cards[spark.id].includes('data-ko="" data-ja="'));   // JA 소개만 있는 팀은 KO 칸을 비운다
  const luv = DOC.events.find((e) => e.teamKey === 'luvhz');
  assert.equal(luv.teamProfile.members.length, 5);                  // 12/27 新멤버 みつば 포함
  assert.ok(luv.teamProfile.members.every((m) => m.photo && m.xUrl));
  assert.ok(cards[luv.id].includes('href="https://x.com/LuvHz_mitsuba"'));
  assert.equal(luv.teamProfile.members.find((m) => m.name === '小鞠もあ').nameKo, '코마리 모아');
  const sniper = DOC.events.find((e) => e.teamKey === 'sniper');
  assert.equal(sniper.teamProfile.members.length, 7);
  assert.ok(sniper.teamProfile.members.every((m) => m.photo && m.xUrl));
  assert.equal(sniper.teamProfile.members.find((m) => m.name === '二階堂むぎ').nameKo, '니카이도 무기');
  const goat = DOC.events.find((e) => e.teamKey === 'goat');
  assert.equal(goat.teamProfile.members.length, 4);
  assert.equal(goat.teamProfile.members.filter((m) => m.photo).length, 1);
  assert.equal(goat.teamProfile.members.filter((m) => m.xUrl).length, 1);
  for (const key of ['requiemharu', 'ziyola']) {
    const band = DOC.events.find((e) => e.teamKey === key);
    assert.equal(band, undefined, key + ' — 비아이돌 밴드는 신인 목록에서 제외');
  }
});

// ---------------------------------------------------------------------------
// 2026-12-27 세나님 지시: 🌟 이달의 신인 지역 탭 (전체 · 도쿄 · 오사카 · 그 외)
// ---------------------------------------------------------------------------

test('rookies.html: 지역 탭 — 전체·오사카에 실제 건수, 0건(도쿄·그 외)은 숨김, 카드 data-region-group', () => {
  const total = DOC.counts.total;
  assert.equal(sumOf(DOC.counts.byRegion), total);
  assert.deepEqual(Object.keys(DOC.counts.byRegion).sort(), ['osaka', 'other', 'tokyo']);
  const regionTabs = [...PAGE.matchAll(/<button[^>]*data-rk-region-tab="([^"]*)"[^>]*>/g)].map((m) => m[1]);
  const expected = ['all'].concat(['tokyo', 'osaka', 'other'].filter((k) => DOC.counts.byRegion[k] > 0));
  assert.deepEqual(regionTabs, expected);
  assert.ok(PAGE.includes(`data-rk-region-tab="all" data-ko="전체 ${total}" data-ja="すべて ${total}"`));
  if (DOC.counts.byRegion.osaka > 0) {
    assert.ok(PAGE.includes(`data-rk-region-tab="osaka" data-ko="오사카 ${DOC.counts.byRegion.osaka}" data-ja="大阪 ${DOC.counts.byRegion.osaka}"`));
  }
  // 0건인 지역 탭은 버튼 자체를 그리지 않는다 (수집이 올라와 재생성하면 자동 노출)
  for (const key of ['tokyo', 'other']) {
    if (DOC.counts.byRegion[key] === 0) assert.ok(!PAGE.includes(`data-rk-region-tab="${key}"`), key);
  }
  // 카드 data-region-group — JSON region 필드에서 결정 (tokyo·osaka 외에는 모두 other)
  const tags = cardTags();
  for (const e of DOC.events) {
    const found = tags.find((t) => attrOf(t, 'data-id') === e.id);
    assert.ok(found, e.id);
    const want = e.region === 'tokyo' ? 'tokyo' : (e.region === 'osaka' ? 'osaka' : 'other');
    assert.equal(attrOf(found, 'data-region-group'), want, e.id + ' region=' + e.region);
  }
  // 건수 안내 문구 (KO/JA)
  assert.ok(PAGE.includes(`id="rk-result"`));
  assert.ok(PAGE.includes(`data-ko="전체 ${total}건 중 ${total}건 표시" data-ja="全${total}件中 ${total}件表示"`));
});

function sumOf(obj) {
  return Object.values(obj).reduce((a, b) => a + b, 0);
}

test('인라인 필터: 지역 탭이 월·구분과 AND로 교차 필터링하고 건수 안내가 갱신된다', () => {
  const cards = [
    { 'data-rk-card': '', 'data-id': 't-dec-d', 'data-kind': 'debut', 'data-badge': 'debut', 'data-month': '2026-12', 'data-region-group': 'tokyo' },
    { 'data-rk-card': '', 'data-id': 't-jan-m', 'data-kind': 'member_restart', 'data-badge': 'new_member', 'data-month': '2027-01', 'data-region-group': 'tokyo' },
    { 'data-rk-card': '', 'data-id': 'o-dec-d', 'data-kind': 'debut', 'data-badge': 'debut', 'data-month': '2026-12', 'data-region-group': 'osaka' },
    { 'data-rk-card': '', 'data-id': 'o-jan-m', 'data-kind': 'member_restart', 'data-badge': 'new_member', 'data-month': '2027-01', 'data-region-group': 'osaka' },
    { 'data-rk-card': '', 'data-id': 'x-jan-d', 'data-kind': 'debut', 'data-badge': 'debut', 'data-month': '2027-01', 'data-region-group': 'other' },
  ];
  const regions = ['all', 'tokyo', 'osaka', 'other'].map((k) => ({ 'data-rk-region-tab': k }));
  const tabs = ['all', '2026-12', '2027-01'].map((k) => ({ 'data-rk-month-tab': k }));
  const kinds = ['all', 'debut', 'member_restart'].map((k) => ({ 'data-rk-kind-chip': k }));
  const { cards: cs, regions: rs, tabs: ts, kinds: ks, empty, result } = loadPageControls({ cards, tabs, kinds, regions });
  const visibleIds = () => cs.filter((c) => !c.hidden).map((c) => c.getAttribute('data-id'));
  const regionFor = (k) => rs.find((t) => t.getAttribute('data-rk-region-tab') === k);
  const tabFor = (m) => ts.find((t) => t.getAttribute('data-rk-month-tab') === m);
  const kindFor = (k) => ks.find((t) => t.getAttribute('data-rk-kind-chip') === k);

  assert.deepEqual(visibleIds(), ['t-dec-d', 't-jan-m', 'o-dec-d', 'o-jan-m', 'x-jan-d']);
  assert.equal(result.textContent, '전체 5건 중 5건 표시');
  assert.equal(regionFor('all').getAttribute('aria-selected'), 'true');

  // 지역 = 도쿄
  regionFor('tokyo').click();
  assert.deepEqual(visibleIds(), ['t-dec-d', 't-jan-m']);
  assert.equal(regionFor('tokyo').getAttribute('aria-selected'), 'true');
  assert.equal(regionFor('all').getAttribute('aria-selected'), 'false');
  assert.equal(regionFor('tokyo').classes.on, true);
  assert.equal(result.textContent, '전체 5건 중 2건 표시');
  assert.equal(empty.hidden, true);

  // 도쿄 + 이번 달(2026-12)
  tabFor('2026-12').click();
  assert.deepEqual(visibleIds(), ['t-dec-d']);
  assert.equal(result.textContent, '전체 5건 중 1건 표시');

  // 도쿄 + 2026-12 + 신멤버·재시동 → 0건 → 빈 결과 안내
  kindFor('member_restart').click();
  assert.deepEqual(visibleIds(), []);
  assert.equal(empty.hidden, false);
  assert.equal(result.textContent, '전체 5건 중 0건 표시');

  // 2027-01 로 바꾸면 t-jan-m 하나
  tabFor('2027-01').click();
  assert.deepEqual(visibleIds(), ['t-jan-m']);
  assert.equal(empty.hidden, true);

  // 그 외 지역 + 2027-01 + 신멤버·재시동 → 0건
  regionFor('other').click();
  assert.deepEqual(visibleIds(), []);
  kindFor('all').click();
  assert.deepEqual(visibleIds(), ['x-jan-d']);
  assert.equal(result.textContent, '전체 5건 중 1건 표시');

  // 오사카 + 2027-01 + 전체 구분 → o-jan-m
  regionFor('osaka').click();
  assert.deepEqual(visibleIds(), ['o-jan-m']);

  // 전체로 되돌리기
  regionFor('all').click();
  tabFor('all').click();
  kindFor('all').click();
  assert.equal(cs.filter((c) => !c.hidden).length, 5);
  assert.equal(result.textContent, '전체 5건 중 5건 표시');
});

test('건수 안내·지역 탭 이름: JA 모드에서는 즉시 JA 문구로 바뀐다', () => {
  const total = DOC.counts.total;
  const { result, documentElement, langToggle } = loadPageControls({ lang: 'ja' });
  assert.equal(result.textContent, `全${total}件中 ${total}件表示`);
  assert.equal(result.getAttribute('data-ko'), `전체 ${total}건 중 ${total}건 표시`);
  assert.equal(result.getAttribute('data-ja'), `全${total}件中 ${total}件表示`);

  // KO 로 전환 — landing.js applyLang 이 documentElement 의 data-lang 을 바꾼 뒤 토글 클릭
  documentElement.setAttribute('data-lang', 'ko');
  langToggle.click();
  assert.equal(result.textContent, `전체 ${total}건 중 ${total}건 표시`);

  // 다시 JA
  documentElement.setAttribute('data-lang', 'ja');
  langToggle.click();
  assert.equal(result.textContent, `全${total}件中 ${total}件表示`);

  // 지역 탭 버튼은 data-ko/data-ja 쌍을 달아 applyLang 이 탭 이름을 즉시 바꾼다
  for (const m of PAGE.matchAll(/<button[^>]*data-rk-region-tab="([^"]+)"[^>]*>/g)) {
    const tag = m[0];
    assert.ok(/data-ko="[^"]+"/.test(tag), tag);
    assert.ok(/data-ja="[^"]+"/.test(tag), tag);
    assert.ok(!JA.test(attrOf(tag, 'data-ko')), tag);
    assert.ok(!HANGUL.test(attrOf(tag, 'data-ja')), tag);
  }
});
