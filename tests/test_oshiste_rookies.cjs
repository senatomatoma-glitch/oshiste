const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const PAGE = read('rookies.html');
const DOC = JSON.parse(read('data/idol_rookies.json'));
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const PLANNER = JSON.parse(read('data/idol_planner_events.json')).events;

const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;
const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;

const cardTags = () => PAGE.match(/<article class="rk-card"[^>]*>/g) || [];
const attrOf = (tag, name) => {
  const m = tag.match(new RegExp(name + '="([^"]*)"'));
  return m ? m[1] : '';
};
const attrsOfTag = (tag) => {
  const out = {};
  for (const m of tag.matchAll(/([a-zA-Z][a-zA-Z0-9-]*)="([^"]*)"/g)) out[m[1]] = m[2];
  return out;
};
const buttonDefs = (attr) => [...PAGE.matchAll(new RegExp('<button[^>]*' + attr + '="[^"]*"[^>]*>', 'g'))]
  .map((m) => attrsOfTag(m[0]));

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
  const tabs = (opts.tabs || buttonDefs('data-rk-month-tab')).map((attrs) => makeEl(attrs));
  const kinds = (opts.kinds || buttonDefs('data-rk-kind-chip')).map((attrs) => makeEl(attrs));
  const regions = (opts.regions || buttonDefs('data-rk-region-tab')).map((attrs) => makeEl(attrs));
  const statDefs = opts.stats || [...PAGE.matchAll(/<span[^>]*data-rk-stat-v="([^"]*)"[^>]*>([^<]*)<\/span>/g)]
    .map((m) => ({ 'data-rk-stat-v': m[1], _text: m[2] }));
  const stats = statDefs.map((d) => { const el = makeEl({ 'data-rk-stat-v': d['data-rk-stat-v'] }); el.textContent = d._text || ''; return el; });
  const empty = makeEl({ id: 'rk-empty' });
  empty.hidden = true;
  const result = makeEl({ id: 'rk-result' });
  const secCount = makeEl({ id: 'rk-sec-count' });
  const documentElement = makeEl({ lang: opts.lang || 'ko', 'data-lang': opts.lang || 'ko' });
  const langToggle = makeEl({ id: 'lang-toggle' });

  const document = {
    documentElement,
    querySelectorAll(sel) {
      if (sel === '[data-rk-month-tab]') return tabs;
      if (sel === '[data-rk-kind-chip]') return kinds;
      if (sel === '[data-rk-region-tab]') return regions;
      if (sel === '[data-rk-card]') return cards;
      if (sel === '[data-rk-stat-v]') return stats;
      return [];
    },
    getElementById(id) {
      if (id === 'rk-empty') return empty;
      if (id === 'rk-result') return result;
      if (id === 'rk-sec-count') return secCount;
      if (id === 'lang-toggle') return langToggle;
      return null;
    },
  };
  const ctx = { document };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  return { cards, tabs, kinds, regions, stats, empty, result, secCount, documentElement, langToggle };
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
  // 종료된 공연은 자정 롤오버로 창에서 정상 제외된다 — 창에 남아 있는 공연이 있는 예시만 필수로 확인한다.
  const ROOKIE_RE = /(DEBUT|Debut|デビュー|お披露目|新メンバー|新体制|再始動)/;
  for (const needle of ['SUGAR SPARK', 'SNiPER', 'I♡DEVIL', 'ケセラブルー']) {
    const scheduled = PLANNER.some((e) => {
      const title = String(e.artistJa || e.titleJa || '');
      const end = String(e.end || e.start || '').slice(0, 10);
      const month = String(e.start || '').slice(0, 7);
      return title.includes(needle) && ROOKIE_RE.test(title) && end >= DOC.today && DOC.window.months.includes(month);
    });
    if (scheduled) assert.ok(titles.includes(needle), needle);
  }
  for (const bad of ['15周年', '新衣装', '1st LIVE TOUR', '1st One-Man Tour']) assert.ok(!titles.includes(bad), bad);
  for (const e of DOC.events) {
    assert.ok(['debut', 'member_restart'].includes(e.kind), e.id);
    assert.ok(['debut', 'new_member', 'restart'].includes(e.badge), e.id);
    assert.ok(e.keyword, e.id);
    assert.ok(e.end >= DOC.today, e.id + ' ended');
  }
  // 도쿄 확장(2026-12-27) 후 케세라부르는 도쿄(1/18)·오사카(1/31) 2회차 — 각각 1건, 오사카 쪽 mergedIds 1개.
  // 날짜가 지나 자정 롤오버로 빠지는 회차가 있어도 창에 남은 회차만 확인한다.
  const kes = DOC.events.filter((e) => e.titleJa.includes('ケセラブルー'));
  for (const e of kes) assert.ok(['2027-01-18', '2027-01-31'].includes(e.start), e.id);
  const osakaKes = kes.find((e) => e.start === '2027-01-31');
  if (osakaKes) {
    assert.equal(osakaKes.id, 'portal-tick-af5c103835');
    assert.deepEqual(osakaKes.mergedIds, ['portal-tick-af5c103835']);
  }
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
  assert.ok(body.includes('<h1><span class="hero-emoji">🌟</span><span class="hero-title" data-ko="이달의 신인" data-ja="今月の新人">이달의 신인</span></h1>'));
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
  assert.ok(withMembers >= 6, 'SUGAR SPARK · ワッツ◎さーくる · LuvHz · SNiPER · I♡DEVIL · ケセラブルー (+ 도쿄 확장 팀) — G.O.A.T. 는 2026-12-31 제외');
  // 12/27 공연이 지난 뒤 자정 롤오버로 신인 목록에서 빠진 팀은 팀 DB(profile) 검증값으로 같은 내용을 확인한다.
  const teamRow = (name) => TEAMS.teams.find((t) => t.name === name) || {};
  const sparkEv = DOC.events.find((e) => e.teamKey === 'sugarspark');
  const sparkRow = teamRow('SUGAR SPARK');
  const spark = (sparkEv && sparkEv.teamProfile) || {
    members: sparkRow.memberProfiles || [], bioJa: sparkRow.bioJa || '', bioKo: sparkRow.bio || '',
  };
  assert.equal(spark.members.length, 5);
  assert.ok(spark.bioJa && spark.bioKo);
  if (sparkEv) assert.ok(cards[sparkEv.id].includes('data-ko="' + spark.bioKo + '"'));   // 2026-12-27 KO 소개 보강
  const luvEv = DOC.events.find((e) => e.teamKey === 'luvhz');
  const luvRow = teamRow('LuvHz');
  const luv = (luvEv && luvEv.teamProfile) || {
    members: luvRow.memberProfiles || [], bioJa: luvRow.bioJa || '', bioKo: luvRow.bio || '',
  };
  assert.equal(luv.members.length, 5);                  // 12/27 新멤버 みつば 포함
  assert.ok(luv.members.every((m) => m.photo && m.xUrl));
  if (luvEv) assert.ok(cards[luvEv.id].includes('href="https://x.com/LuvHz_mitsuba"'));
  assert.equal(luv.members.find((m) => m.name === '小鞠もあ').nameKo, '코마리 모아');
  const sniper = DOC.events.find((e) => e.teamKey === 'sniper');
  assert.equal(sniper.teamProfile.members.length, 7);
  assert.ok(sniper.teamProfile.members.every((m) => m.photo && m.xUrl));
  assert.equal(sniper.teamProfile.members.find((m) => m.name === '二階堂むぎ').nameKo, '니카이도 무기');
  // 2026-12-31 — G.O.A.T. 1st ONE-MAN LIVE 는 아이돌·데뷔 근거 없음(Performer 표기)으로 신인 목록에서 뺐다. 팀 행·프로필은 유지.
  const goatEv = DOC.events.find((e) => e.teamKey === 'goat');
  assert.equal(goatEv, undefined, 'G.O.A.T. 신인 목록 제외');
  const goatRow = teamRow('G.O.A.T.');
  assert.equal((goatRow.memberProfiles || []).length, 4);
  assert.equal((goatRow.memberProfiles || []).filter((m) => m.photo).length, 1);
  assert.equal((goatRow.memberProfiles || []).filter((m) => m.xUrl).length, 1);
  for (const key of ['requiemharu', 'ziyola']) {
    const band = DOC.events.find((e) => e.teamKey === key);
    assert.equal(band, undefined, key + ' — 비아이돌 밴드는 신인 목록에서 제외');
  }
});

// ---------------------------------------------------------------------------
// 2026-12-27 세나님 지시: 🌟 이달의 신인 지역 탭 (전체 · 도쿄 · 오사카 · 그 외)
// ---------------------------------------------------------------------------

test('rookies.html: 지역 탭 — 전체·도쿄·오사카·나고야·후쿠오카·그 외 6칩(0건은 zero 로 흐리게 보임), 카드 data-region-group', () => {
  const total = DOC.counts.total;
  assert.equal(sumOf(DOC.counts.byRegion), total);
  assert.deepEqual(Object.keys(DOC.counts.byRegion).sort(), ['fukuoka', 'nagoya', 'osaka', 'other', 'tokyo']);
  const regionTabs = [...PAGE.matchAll(/<button[^>]*data-rk-region-tab="([^"]*)"[^>]*>/g)].map((m) => m[1]);
  assert.deepEqual(regionTabs, ['all', 'tokyo', 'osaka', 'nagoya', 'fukuoka', 'other']);
  assert.ok(PAGE.includes(`data-rk-region-tab="all" data-ko="전체 ${total}건" data-ja="すべて ${total}件"`));
  for (const [key, ko, ja] of [['tokyo', '도쿄', '東京'], ['osaka', '오사카', '大阪'], ['nagoya', '나고야', '名古屋'], ['fukuoka', '후쿠오카', '福岡'], ['other', '그 외', 'その他']]) {
    const n = DOC.counts.byRegion[key];
    assert.ok(PAGE.includes(`data-rk-region-tab="${key}" data-ko="${ko} ${n}건" data-ja="${ja} ${n}件"`), key);
    const tag = PAGE.match(new RegExp(`<button[^>]*data-rk-region-tab="${key}"[^>]*>`))[0];
    assert.equal(/class="rk-region[^"]*\bzero\b/.test(tag), n === 0, key + ' zero class');
  }
  // 카드 data-region-group — JSON region 필드(+회장·제목 단서)에서 결정 (tokyo·osaka 외에는 나고야·후쿠오카 또는 other)
  const regionOf = (e) => {
    if (['tokyo', 'osaka', 'nagoya', 'fukuoka'].includes(e.region)) return e.region;
    const text = [e.venueJa, e.venueKo, e.titleJa].filter(Boolean).join(' ');
    if (/名古屋|ナゴヤ|今池|大須|金山|愛知|バンテリン|나고야/i.test(text)) return 'nagoya';
    if (/福岡|博多|天神|唐人町|みずほPayPay|マリンメッセ|후쿠오카|fukuoka/i.test(text)) return 'fukuoka';
    return 'other';
  };
  const tags = cardTags();
  for (const e of DOC.events) {
    const found = tags.find((t) => attrOf(t, 'data-id') === e.id);
    assert.ok(found, e.id);
    assert.equal(attrOf(found, 'data-region-group'), regionOf(e), e.id + ' region=' + e.region);
  }
  // 건수 안내 문구 (KO/JA)
  assert.ok(PAGE.includes(`id="rk-result"`));
  assert.ok(PAGE.includes(`data-ko="전체 ${total}건 중 ${total}건 표시" data-ja="全${total}件中 ${total}件表示"`));
  // 상단 KPI 3칸 — JS 가 선택 지역 기준으로 다시 쓰도록 data-rk-stat-v 를 단다
  for (const [key, n] of [['all', DOC.counts.total], ['debut', DOC.counts.debut], ['member_restart', DOC.counts.member_restart]]) {
    assert.ok(PAGE.includes(`<span class="stat-v" data-rk-stat-v="${key}">${n}</span>`), key);
  }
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
  const regionLabels = [['all', '전체', 'すべて'], ['tokyo', '도쿄', '東京'], ['osaka', '오사카', '大阪'],
    ['nagoya', '나고야', '名古屋'], ['fukuoka', '후쿠오카', '福岡'], ['other', '그 외', 'その他']];
  const regions = regionLabels.map(([k, ko, ja]) => ({ 'data-rk-region-tab': k, 'data-rk-chip-label-ko': ko, 'data-rk-chip-label-ja': ja }));
  const tabs = ['all', '2026-12', '2027-01'].map((k) => ({ 'data-rk-month-tab': k }));
  const kinds = ['all', 'debut', 'member_restart'].map((k) => ({ 'data-rk-kind-chip': k }));
  const { cards: cs, regions: rs, tabs: ts, kinds: ks, stats, empty, result } = loadPageControls({ cards, tabs, kinds, regions });
  const statsNow = () => Object.fromEntries(stats.map((s) => [s.getAttribute('data-rk-stat-v'), s.textContent]));
  const visibleIds = () => cs.filter((c) => !c.hidden).map((c) => c.getAttribute('data-id'));
  const regionFor = (k) => rs.find((t) => t.getAttribute('data-rk-region-tab') === k);
  const tabFor = (m) => ts.find((t) => t.getAttribute('data-rk-month-tab') === m);
  const kindFor = (k) => ks.find((t) => t.getAttribute('data-rk-kind-chip') === k);

  assert.deepEqual(visibleIds(), ['t-dec-d', 't-jan-m', 'o-dec-d', 'o-jan-m', 'x-jan-d']);
  assert.equal(result.textContent, '전체 5건 중 5건 표시');
  assert.deepEqual(statsNow(), { all: '5', debut: '3', member_restart: '2' });
  assert.equal(regionFor('all').getAttribute('aria-selected'), 'true');

  // 지역 = 도쿄 → 카드·건수 안내·상단 KPI 3칸이 모두 도쿄 기준으로 바뀐다
  regionFor('tokyo').click();
  assert.deepEqual(visibleIds(), ['t-dec-d', 't-jan-m']);
  assert.equal(regionFor('tokyo').getAttribute('aria-selected'), 'true');
  assert.equal(regionFor('all').getAttribute('aria-selected'), 'false');
  assert.equal(regionFor('tokyo').classes.on, true);
  assert.equal(result.textContent, '도쿄 2건 중 2건 표시');
  assert.deepEqual(statsNow(), { all: '2', debut: '1', member_restart: '1' });
  assert.equal(empty.hidden, true);

  // 도쿄 + 이번 달(2026-12) — KPI 는 지역 기준 그대로, 건수 안내는 도쿄 2건 중 1건
  tabFor('2026-12').click();
  assert.deepEqual(visibleIds(), ['t-dec-d']);
  assert.equal(result.textContent, '도쿄 2건 중 1건 표시');
  assert.deepEqual(statsNow(), { all: '2', debut: '1', member_restart: '1' });

  // 도쿄 + 2026-12 + 신멤버·재시동 → 0건 → 빈 결과 안내
  kindFor('member_restart').click();
  assert.deepEqual(visibleIds(), []);
  assert.equal(empty.hidden, false);
  assert.equal(result.textContent, '도쿄 2건 중 0건 표시');

  // 2027-01 로 바꾸면 t-jan-m 하나
  tabFor('2027-01').click();
  assert.deepEqual(visibleIds(), ['t-jan-m']);
  assert.equal(empty.hidden, true);
  assert.equal(result.textContent, '도쿄 2건 중 1건 표시');

  // 그 외 지역 + 2027-01 + 신멤버·재시동 → 0건
  regionFor('other').click();
  assert.deepEqual(visibleIds(), []);
  assert.equal(result.textContent, '그 외 1건 중 0건 표시');
  assert.deepEqual(statsNow(), { all: '1', debut: '1', member_restart: '0' });
  kindFor('all').click();
  assert.deepEqual(visibleIds(), ['x-jan-d']);
  assert.equal(result.textContent, '그 외 1건 중 1건 표시');

  // 오사카 + 2027-01 + 전체 구분 → o-jan-m
  regionFor('osaka').click();
  assert.deepEqual(visibleIds(), ['o-jan-m']);
  assert.equal(result.textContent, '오사카 2건 중 1건 표시');

  // 전체로 되돌리기
  regionFor('all').click();
  tabFor('all').click();
  kindFor('all').click();
  assert.equal(cs.filter((c) => !c.hidden).length, 5);
  assert.equal(result.textContent, '전체 5건 중 5건 표시');
  assert.deepEqual(statsNow(), { all: '5', debut: '3', member_restart: '2' });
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

// ---------------------------------------------------------------------------
// 2026-12-27 세나님 지시 4건: 섹션 배지 동기화 · 필터 칩 동적 교차(AND) 건수 · KO/JA
// ---------------------------------------------------------------------------

function syntheticChips() {
  const mk = (attr, key, ko, ja) => Object.assign({ [attr]: key }, {
    'data-rk-chip-label-ko': ko, 'data-rk-chip-label-ja': ja,
  });
  return {
    cards: [
      { 'data-rk-card': '', 'data-id': 't-dec-d', 'data-kind': 'debut', 'data-month': '2026-12', 'data-region-group': 'tokyo' },
      { 'data-rk-card': '', 'data-id': 't-jan-m', 'data-kind': 'member_restart', 'data-month': '2027-01', 'data-region-group': 'tokyo' },
      { 'data-rk-card': '', 'data-id': 'o-dec-d', 'data-kind': 'debut', 'data-month': '2026-12', 'data-region-group': 'osaka' },
      { 'data-rk-card': '', 'data-id': 'o-jan-m', 'data-kind': 'member_restart', 'data-month': '2027-01', 'data-region-group': 'osaka' },
      { 'data-rk-card': '', 'data-id': 'x-jan-d', 'data-kind': 'debut', 'data-month': '2027-01', 'data-region-group': 'other' },
    ],
    tabs: [
      mk('data-rk-month-tab', 'all', '전체', 'すべて'),
      mk('data-rk-month-tab', '2026-12', '이번 달 · 2026.12', '今月・2026年12月'),
      mk('data-rk-month-tab', '2027-01', '다음 달 · 2027.1', '来月・2027年1月'),
    ],
    regions: [
      mk('data-rk-region-tab', 'all', '전체', 'すべて'),
      mk('data-rk-region-tab', 'tokyo', '도쿄', '東京'),
      mk('data-rk-region-tab', 'osaka', '오사카', '大阪'),
      mk('data-rk-region-tab', 'other', '그 외', 'その他'),
    ],
    kinds: [
      mk('data-rk-kind-chip', 'all', '전체', 'すべて'),
      mk('data-rk-kind-chip', 'debut', '데뷔', 'デビュー'),
      mk('data-rk-kind-chip', 'member_restart', '신멤버·재시동', '新メンバー・再始動'),
    ],
  };
}

test('rookies.html: 초기 칩 건수·섹션 배지가 데이터 counts 와 일치하고 sec-count 에 id 가 있다', () => {
  const c = DOC.counts;
  const m = DOC.window.months;
  assert.ok(PAGE.includes(`<span class="sec-count" id="rk-sec-count" data-ko="${c.total}건" data-ja="${c.total}件">${c.total}건</span>`));
  const { tabs, regions, kinds, stats, secCount, result } = loadPageControls();
  assert.equal(secCount.textContent, `${c.total}건`);
  assert.equal(secCount.getAttribute('data-ko'), `${c.total}건`);
  assert.equal(secCount.getAttribute('data-ja'), `${c.total}件`);
  assert.equal(result.textContent, `전체 ${c.total}건 중 ${c.total}건 표시`);
  // 상단 KPI 3칸 초기값 = 전체 건수
  assert.deepEqual(Object.fromEntries(stats.map((s) => [s.getAttribute('data-rk-stat-v'), s.textContent])),
    { all: String(c.total), debut: String(c.debut), member_restart: String(c.member_restart) });
  const koLabel = (k) => k.slice(0, 4) + '.' + Number(k.slice(5, 7));
  const jaLabel = (k) => `${Number(k.slice(0, 4))}年${Number(k.slice(5, 7))}月`;
  const tabBy = (k) => tabs.find((t) => t.getAttribute('data-rk-month-tab') === k);
  const regBy = (k) => regions.find((t) => t.getAttribute('data-rk-region-tab') === k);
  const kindBy = (k) => kinds.find((t) => t.getAttribute('data-rk-kind-chip') === k);
  // 전부 "라벨 N건 / ラベル N件" — 괄호 없음
  assert.equal(tabBy('all').textContent, `전체 ${c.total}건`);
  assert.equal(tabBy(m[0]).textContent, `이번 달 · ${koLabel(m[0])} ${c.byMonth[m[0]]}건`);
  assert.equal(tabBy(m[1]).textContent, `다음 달 · ${koLabel(m[1])} ${c.byMonth[m[1]]}건`);
  assert.equal(tabBy(m[1]).getAttribute('data-ja'), `来月・${jaLabel(m[1])} ${c.byMonth[m[1]]}件`);
  assert.equal(regBy('all').textContent, `전체 ${c.total}건`);
  for (const [k, ko, ja] of [['tokyo', '도쿄', '東京'], ['osaka', '오사카', '大阪'], ['nagoya', '나고야', '名古屋'],
    ['fukuoka', '후쿠오카', '福岡'], ['other', '그 외', 'その他']]) {
    assert.equal(regBy(k).textContent, `${ko} ${c.byRegion[k]}건`, k);
    assert.equal(regBy(k).getAttribute('data-ja'), `${ja} ${c.byRegion[k]}件`, k);
    assert.equal(regBy(k).classes.zero, c.byRegion[k] === 0, k);
  }
  assert.equal(kindBy('all').textContent, `전체 ${c.total}건`);
  assert.equal(kindBy('debut').textContent, `데뷔 ${c.debut}건`);
  assert.equal(kindBy('member_restart').textContent, `신멤버·재시동 ${c.member_restart}건`);
  assert.equal(kindBy('debut').getAttribute('data-ja'), `デビュー ${c.debut}件`);
  assert.equal(kindBy('member_restart').getAttribute('data-ja'), `新メンバー・再始動 ${c.member_restart}件`);
});

test('인라인 필터: 필터 칩 숫자가 위→아래 단계별(cascade)로 재계산되고 섹션 배지도 따라 바뀐다', () => {
  const f = syntheticChips();
  const { cards, tabs, regions, kinds, stats, empty, result, secCount } = loadPageControls(f);
  const statsNow = () => Object.fromEntries(stats.map((s) => [s.getAttribute('data-rk-stat-v'), s.textContent]));
  const tabBy = (k) => tabs.find((t) => t.getAttribute('data-rk-month-tab') === k);
  const regBy = (k) => regions.find((t) => t.getAttribute('data-rk-region-tab') === k);
  const kindBy = (k) => kinds.find((t) => t.getAttribute('data-rk-kind-chip') === k);
  const texts = (els, attr) => Object.fromEntries(els.map((e) => [e.getAttribute(attr), e.textContent]));

  // 초기: 지역 = 전체 기준 · 월 = 선택 지역(전체) 기준 · 유형 = 선택 지역+월(전체) 기준 → 모두 전역 건수
  assert.deepEqual(texts(tabs, 'data-rk-month-tab'), {
    all: '전체 5건', '2026-12': '이번 달 · 2026.12 2건', '2027-01': '다음 달 · 2027.1 3건',
  });
  assert.deepEqual(texts(regions, 'data-rk-region-tab'), { all: '전체 5건', tokyo: '도쿄 2건', osaka: '오사카 2건', other: '그 외 1건' });
  assert.deepEqual(texts(kinds, 'data-rk-kind-chip'), { all: '전체 5건', debut: '데뷔 3건', member_restart: '신멤버·재시동 2건' });
  assert.equal(secCount.textContent, '5건');
  assert.equal(result.textContent, '전체 5건 중 5건 표시');
  assert.deepEqual(statsNow(), { all: '5', debut: '3', member_restart: '2' });

  // 지역 = 오사카 → 1줄 지역 칩은 여전히 전체 기준, 2줄 월·3줄 유형 칩은 오사카 기준, KPI 3칸도 오사카 기준
  regBy('osaka').click();
  assert.equal(cards.filter((c) => !c.hidden).length, 2);
  assert.equal(result.textContent, '오사카 2건 중 2건 표시');
  assert.deepEqual(statsNow(), { all: '2', debut: '1', member_restart: '1' });
  assert.deepEqual(texts(regions, 'data-rk-region-tab'), { all: '전체 5건', tokyo: '도쿄 2건', osaka: '오사카 2건', other: '그 외 1건' });
  assert.deepEqual(texts(tabs, 'data-rk-month-tab'), {
    all: '전체 2건', '2026-12': '이번 달 · 2026.12 1건', '2027-01': '다음 달 · 2027.1 1건',
  });
  assert.deepEqual(texts(kinds, 'data-rk-kind-chip'), { all: '전체 2건', debut: '데뷔 1건', member_restart: '신멤버·재시동 1건' });
  assert.equal(secCount.textContent, '2건');

  // + 이번 달(2026-12) → 지역 칩 그대로(전체 기준), 월 칩 그대로(오사카 기준), 유형 칩만 오사카×12월 기준
  tabBy('2026-12').click();
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.getAttribute('data-id')), ['o-dec-d']);
  assert.deepEqual(texts(regions, 'data-rk-region-tab'), { all: '전체 5건', tokyo: '도쿄 2건', osaka: '오사카 2건', other: '그 외 1건' });
  assert.deepEqual(texts(tabs, 'data-rk-month-tab'), {
    all: '전체 2건', '2026-12': '이번 달 · 2026.12 1건', '2027-01': '다음 달 · 2027.1 1건',
  });
  assert.deepEqual(texts(kinds, 'data-rk-kind-chip'), { all: '전체 1건', debut: '데뷔 1건', member_restart: '신멤버·재시동 0건' });
  assert.equal(secCount.textContent, '1건');
  assert.equal(secCount.getAttribute('data-ja'), '1件');
  assert.equal(result.textContent, '오사카 2건 중 1건 표시');
  assert.deepEqual(statsNow(), { all: '2', debut: '1', member_restart: '1' });
  // 0건 유형 칩은 zero 클래스로 흐리게 — 숨기지 않고 클릭(선택)도 그대로 된다
  assert.equal(kindBy('member_restart').classes.zero, true);
  assert.equal(kindBy('debut').classes.zero, false);
  assert.equal(kindBy('all').classes.zero, false);

  // + 신멤버·재시동(0건) → 화면은 0건 안내, 유형 칩 숫자는 그대로(선택한 유형에 영향받지 않음)
  kindBy('member_restart').click();
  assert.equal(kindBy('member_restart').getAttribute('aria-pressed'), 'true');
  assert.equal(kindBy('member_restart').classes.on, true);
  assert.equal(kindBy('member_restart').classes.zero, true);
  assert.equal(cards.filter((c) => !c.hidden).length, 0);
  assert.equal(empty.hidden, false);
  assert.equal(secCount.textContent, '0건');
  assert.equal(result.textContent, '오사카 2건 중 0건 표시');
  assert.deepEqual(texts(kinds, 'data-rk-kind-chip'), { all: '전체 1건', debut: '데뷔 1건', member_restart: '신멤버·재시동 0건' });
  assert.deepEqual(texts(tabs, 'data-rk-month-tab'), {
    all: '전체 2건', '2026-12': '이번 달 · 2026.12 1건', '2027-01': '다음 달 · 2027.1 1건',
  });
  // 0건이었던 칩을 다시 눌러 선택 해제(전체로) → 결과 복귀
  kindBy('all').click();
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.getAttribute('data-id')), ['o-dec-d']);

  // 도쿄 + 2027-01 + 전체 유형 → 도쿄 1월만. 월 칩은 도쿄 기준, 유형 칩은 도쿄×1월 기준
  regBy('tokyo').click();
  tabBy('2027-01').click();
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.getAttribute('data-id')), ['t-jan-m']);
  assert.equal(result.textContent, '도쿄 2건 중 1건 표시');
  assert.deepEqual(statsNow(), { all: '2', debut: '1', member_restart: '1' });
  assert.deepEqual(texts(regions, 'data-rk-region-tab'), { all: '전체 5건', tokyo: '도쿄 2건', osaka: '오사카 2건', other: '그 외 1건' });
  assert.deepEqual(texts(tabs, 'data-rk-month-tab'), {
    all: '전체 2건', '2026-12': '이번 달 · 2026.12 1건', '2027-01': '다음 달 · 2027.1 1건',
  });
  assert.deepEqual(texts(kinds, 'data-rk-kind-chip'), { all: '전체 1건', debut: '데뷔 0건', member_restart: '신멤버·재시동 1건' });
  assert.equal(kindBy('debut').classes.zero, true);
  assert.equal(kindBy('member_restart').classes.zero, false);
  assert.equal(secCount.textContent, '1건');

  // 지역 = 그 외(1건, 2027-01 데뷔) → 월 칩: 12월 0건(숨기지 않고 0건 + zero), 1월 1건
  regBy('other').click();
  assert.deepEqual(texts(tabs, 'data-rk-month-tab'), {
    all: '전체 1건', '2026-12': '이번 달 · 2026.12 0건', '2027-01': '다음 달 · 2027.1 1건',
  });
  assert.deepEqual(statsNow(), { all: '1', debut: '1', member_restart: '0' });
  assert.equal(tabBy('2026-12').classes.zero, true);
  assert.equal(tabBy('2027-01').classes.zero, false);
  // 0건 월 칩도 그대로 눌러 선택할 수 있다(빈 결과 안내)
  tabBy('2026-12').click();
  assert.equal(tabBy('2026-12').getAttribute('aria-selected'), 'true');
  assert.equal(tabBy('2026-12').classes.zero, true);
  assert.equal(empty.hidden, false);
  assert.equal(result.textContent, '그 외 1건 중 0건 표시');
  tabBy('2027-01').click();
  assert.deepEqual(cards.filter((c) => !c.hidden).map((c) => c.getAttribute('data-id')), ['x-jan-d']);

  // 전체로 되돌리면 초기 숫자로 복귀
  regBy('all').click();
  tabBy('all').click();
  kindBy('all').click();
  assert.deepEqual(texts(tabs, 'data-rk-month-tab'), {
    all: '전체 5건', '2026-12': '이번 달 · 2026.12 2건', '2027-01': '다음 달 · 2027.1 3건',
  });
  assert.deepEqual(texts(regions, 'data-rk-region-tab'), { all: '전체 5건', tokyo: '도쿄 2건', osaka: '오사카 2건', other: '그 외 1건' });
  assert.deepEqual(texts(kinds, 'data-rk-kind-chip'), { all: '전체 5건', debut: '데뷔 3건', member_restart: '신멤버·재시동 2건' });
  assert.equal(kinds.filter((k) => k.classes.zero).length, 0);
  assert.equal(tabs.filter((k) => k.classes.zero).length, 0);
  assert.equal(secCount.textContent, '5건');
  assert.equal(result.textContent, '전체 5건 중 5건 표시');
  assert.deepEqual(statsNow(), { all: '5', debut: '3', member_restart: '2' });
});

test('필터 칩·섹션 배지: JA 전환 후에도 숫자와 단위(건/件)가 깨지지 않는다', () => {
  const f = syntheticChips();
  const { tabs, regions, kinds, stats, secCount, result, documentElement, langToggle } = loadPageControls(f);
  const statsNow = () => Object.fromEntries(stats.map((s) => [s.getAttribute('data-rk-stat-v'), s.textContent]));
  const tabBy = (k) => tabs.find((t) => t.getAttribute('data-rk-month-tab') === k);
  const regBy = (k) => regions.find((t) => t.getAttribute('data-rk-region-tab') === k);
  const kindBy = (k) => kinds.find((t) => t.getAttribute('data-rk-kind-chip') === k);
  regBy('osaka').click();
  tabBy('2026-12').click();
  // KO 상태
  assert.equal(secCount.textContent, '1건');
  assert.equal(tabBy('2026-12').textContent, '이번 달 · 2026.12 1건');
  assert.equal(tabBy('all').textContent, '전체 2건');
  assert.equal(regBy('tokyo').textContent, '도쿄 2건');
  assert.equal(result.textContent, '오사카 2건 중 1건 표시');
  // JA 로 전환 — landing.js applyLang 이 documentElement data-lang 을 바꾼 뒤 토글 클릭
  documentElement.setAttribute('data-lang', 'ja');
  langToggle.click();
  assert.equal(secCount.textContent, '1件');
  assert.equal(secCount.getAttribute('data-ja'), '1件');
  assert.equal(result.textContent, '大阪 2件中 1件表示');
  assert.equal(result.getAttribute('data-ko'), '오사카 2건 중 1건 표시');
  assert.deepEqual(statsNow(), { all: '2', debut: '1', member_restart: '1' });
  assert.equal(tabBy('2026-12').textContent, '今月・2026年12月 1件');
  assert.equal(tabBy('2027-01').textContent, '来月・2027年1月 1件');
  assert.equal(tabBy('all').textContent, 'すべて 2件');
  assert.equal(regBy('tokyo').textContent, '東京 2件');
  assert.equal(regBy('osaka').textContent, '大阪 2件');
  assert.equal(regBy('other').textContent, 'その他 1件');
  assert.equal(kindBy('debut').textContent, 'デビュー 1件');
  assert.equal(kindBy('member_restart').textContent, '新メンバー・再始動 0件');
  assert.equal(kindBy('member_restart').getAttribute('data-ko'), '신멤버·재시동 0건');
  assert.equal(kindBy('member_restart').classes.zero, true);
  // JA 상태에서 필터를 바꿔도 JA 문구·단위가 유지된다
  regBy('all').click();
  assert.equal(tabBy('2026-12').textContent, '今月・2026年12月 2件');
  assert.equal(regBy('tokyo').textContent, '東京 2件');
  assert.equal(secCount.textContent, '2件');
  assert.equal(result.textContent, '全5件中 2件表示');
  assert.deepEqual(statsNow(), { all: '5', debut: '3', member_restart: '2' });
  // data-ko/data-ja 둘 다 최신 숫자로 갱신 (KO 로 되돌려도 맞다)
  assert.equal(tabBy('2026-12').getAttribute('data-ko'), '이번 달 · 2026.12 2건');
  assert.equal(regBy('other').getAttribute('data-ja'), 'その他 1件');
  documentElement.setAttribute('data-lang', 'ko');
  langToggle.click();
  assert.equal(secCount.textContent, '2건');
  assert.equal(tabBy('2026-12').textContent, '이번 달 · 2026.12 2건');
  assert.equal(regBy('other').textContent, '그 외 1건');
});

// ---------------------------------------------------------------------------
// 2026-12-27 캡처(IMG_5443): 필터 줄 라벨 + 건/件 단위 통일 + 0건 칩 흐리게
// ---------------------------------------------------------------------------

test('rookies.html: 필터 3줄에 지역/월/유형 라벨이 KO·JA 쌍으로 붙는다', () => {
  const controls = PAGE.split('class="rk-controls"')[1].split('</section>')[0];
  assert.equal((controls.match(/class="rk-row"/g) || []).length, 3);
  const labels = [['지역', '地域'], ['월', '月'], ['유형', 'タイプ']];
  let at = 0;
  for (const [ko, ja] of labels) {
    const needle = `<span class="rk-row-label" aria-hidden="true" data-ko="${ko}" data-ja="${ja}">${ko}</span>`;
    const i = controls.indexOf(needle, at);
    assert.ok(i >= at, `row label missing or out of order: ${ko}`);
    at = i + needle.length;
  }
  const order = ['data-ko="지역"', 'class="rk-regions"', 'data-ko="월"', 'class="rk-tabs"', 'data-ko="유형"', 'class="rk-kinds"']
    .map((s) => controls.indexOf(s));
  assert.ok(order.every((v, i) => v >= 0 && (i === 0 || v > order[i - 1])), JSON.stringify(order));
});

test('rookies.html: 칩 문구는 전부 "라벨 N건/N件"(괄호 없음) · 0건 칩은 opacity 0.45 로 흐리되 클릭 가능', () => {
  const controls = PAGE.split('class="rk-controls"')[1].split('</section>')[0];
  const buttons = [...controls.matchAll(/<button class="rk-(?:region|tab|kind)[^"]*"[^>]*>([^<]*)<\/button>/g)];
  assert.ok(buttons.length >= 9, 'chips=' + buttons.length);
  for (const [, text] of buttons) assert.match(text, /^.+ \d+건$/, text);
  const jaTexts = [...controls.matchAll(/<button class="rk-(?:region|tab|kind)[^"]*"[^>]*data-ja="([^"]*)"/g)];
  assert.equal(jaTexts.length, buttons.length);
  for (const [, text] of jaTexts) assert.match(text, /^.+ \d+件$/, text);
  assert.ok(!controls.includes('（'));
  assert.ok(!PAGE.includes('data-rk-chip-fmt'));
  // 0건 칩 CSS — opacity 0.45 만, pointer-events/display:none 없음
  assert.ok(PAGE.includes('.rk-tab.zero, .rk-kind.zero, .rk-region.zero { opacity: 0.45; }'));
  const zeroRule = PAGE.match(/\.rk-tab\.zero[^{]*\{([^}]*)\}/)[1];
  assert.ok(zeroRule.includes('opacity: 0.45'));
  assert.ok(!zeroRule.includes('pointer-events'));
  assert.ok(!zeroRule.includes('display: none'));
  // 인라인 스크립트는 zero 클래스만 토글하고 버튼을 비활성화하지 않는다
  const scripts = [...PAGE.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const code = scripts.find((s) => s.includes('data-rk-month-tab') && s.includes('data-rk-card'));
  assert.ok(code.includes('btn.classList.toggle("zero", n === 0)'));
  assert.ok(!code.includes('disabled'));
  assert.ok(!code.includes('pointerEvents'));
});
