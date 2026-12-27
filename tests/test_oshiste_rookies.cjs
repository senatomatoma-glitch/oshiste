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
  assert.equal(kes.length, 1, 'ケセラブルー 중복 정리 후 1건');
  assert.equal(kes[0].id, 'portal-tick-af5c103835');
  assert.deepEqual(kes[0].mergedIds, ['portal-tick-af5c103835']);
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
  assert.equal(withMembers, 7, 'SUGAR SPARK · ワッツ◎さーくる · LuvHz · SNiPER · I♡DEVIL · ケセラブルー · G.O.A.T.');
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
