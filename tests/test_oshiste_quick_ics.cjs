const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const PAGE_ALL = require('./oshiste_page_helper.js').fullPageHtml();  // ① 인라인 40장 + 지연 로딩 청크 카드 전체

function fakeEl() {
  const cls = new Set();
  return {
    hidden: false, dataset: {}, style: {}, innerHTML: '', textContent: '', value: '',
    classList: {
      toggle(c, on) {
        const want = on === undefined ? !cls.has(c) : !!on;
        if (want) cls.add(c); else cls.delete(c);
        return want;
      },
      add(c) { cls.add(c); },
      remove(c) { cls.delete(c); },
      contains(c) { return cls.has(c); },
    },
    setAttribute() {}, getAttribute() { return null; }, addEventListener() {},
    querySelector() { return null; }, querySelectorAll() { return []; },
    appendChild() {}, remove() {}, click() {}, closest() { return null; },
  };
}

/** 템플릿의 필터 스크립트를 최소 DOM 스텁 위에서 실행해 순수 함수들에 접근한다. */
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
      body: fakeEl(),
    },
    localStorage: { getItem() { return null; }, setItem() {}, removeItem() {} },
    TextEncoder, Date, Math, JSON, String, Number, Array, Object, Set, Map, console,
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(m[1], ctx);
  return ctx;
}

const rt = loadTemplateRuntime();
const UTC = (s) => Date.parse(s);

function unfold(raw) {
  const out = [];
  for (const line of raw.split('\r\n')) {
    if (line.startsWith(' ') && out.length) out[out.length - 1] += line.slice(1);
    else out.push(line);
  }
  return out;
}

test('JST 오늘 날짜: 브라우저 타임존과 무관하게 Asia/Tokyo 기준', () => {
  assert.equal(rt.jstToday(UTC('2026-12-22T07:53:00Z')), '2026-12-22'); // 12-22 16:53 JST
  assert.equal(rt.jstToday(UTC('2026-12-22T14:59:59Z')), '2026-12-22'); // 12-22 23:59:59 JST
  assert.equal(rt.jstToday(UTC('2026-12-22T15:00:00Z')), '2026-12-23'); // 12-23 00:00 JST
  assert.equal(rt.jstToday(UTC('2026-12-22T23:30:00Z')), '2026-12-23'); // 12-23 08:30 JST
});

test('이번 주말 범위: 월~일 어느 요일이든 다가오거나 진행 중인 토·일', () => {
  const span = (iso) => {
    const w = rt.jstWeekendRange(UTC(iso));
    return [w.start, w.end];
  };
  // 2026-12-22 화 16:53 JST → 12/26(토)~12/27(일)
  assert.deepEqual(span('2026-12-22T07:53:00Z'), ['2026-12-26', '2026-12-27']);
  // 금 12/25 정오 → 내일 토~일
  assert.deepEqual(span('2026-12-25T03:00:00Z'), ['2026-12-26', '2026-12-27']);
  // 토 12/26 00:30 JST (UTC로는 12/25 15:30) → 오늘 토~내일 일
  assert.deepEqual(span('2026-12-25T15:30:00Z'), ['2026-12-26', '2026-12-27']);
  // 일 12/27 23:30 JST → 진행 중인 주말(어제 토~오늘 일)
  assert.deepEqual(span('2026-12-27T14:30:00Z'), ['2026-12-26', '2026-12-27']);
  // 월 12/28 00:05 JST → 다음 주 토·일 (연도 경계 포함)
  assert.deepEqual(span('2026-12-27T15:05:00Z'), ['2027-01-02', '2027-01-03']);
  // 목 12/31 23:59 JST → 1/2~1/3
  assert.deepEqual(span('2026-12-31T14:59:00Z'), ['2027-01-02', '2027-01-03']);
});

test('quickMatches: 오늘은 진행 중인 기간 공연 포함, 주말은 토·일과 겹치면 매칭', () => {
  const tue = UTC('2026-12-22T07:53:00Z');
  // 오늘
  assert.equal(rt.quickMatches('2026-12-22', '2026-12-22', 'today', tue), true);
  assert.equal(rt.quickMatches('2026-12-01', '2026-12-25', 'today', tue), true);  // 진행 중 기간
  assert.equal(rt.quickMatches('2026-12-21', '2026-12-21', 'today', tue), false);
  assert.equal(rt.quickMatches('2026-12-26', '2026-12-26', 'today', tue), false);
  // 이번 주말(12/26~12/27)
  assert.equal(rt.quickMatches('2026-12-26', '2026-12-26', 'weekend', tue), true);
  assert.equal(rt.quickMatches('2026-12-27', '2026-12-27', 'weekend', tue), true);
  assert.equal(rt.quickMatches('2026-12-26', '2026-12-27', 'weekend', tue), true);
  assert.equal(rt.quickMatches('2026-12-22', '2027-01-03', 'weekend', tue), true);  // 주말 걸치는 장기 공연
  assert.equal(rt.quickMatches('2026-12-20', '2026-12-25', 'weekend', tue), false); // 금요일 마감
  assert.equal(rt.quickMatches('2026-12-28', '2026-12-28', 'weekend', tue), false); // 월요일
  assert.equal(rt.quickMatches('', '', 'weekend', tue), false);
  // 해제(빈 값)면 항상 통과
  assert.equal(rt.quickMatches('', '', '', tue), true);
  // 일요일에는 어제(토) 공연도 이번 주말로 포함
  const sun = UTC('2026-12-27T14:30:00Z');
  assert.equal(rt.quickMatches('2026-12-26', '2026-12-26', 'weekend', sun), true);
  assert.equal(rt.quickMatches('2026-12-28', '2026-12-28', 'weekend', sun), false);
});

test('buildIcsText: 시간 있는 공연 — UTC DTSTART/DTEND + SUMMARY·LOCATION·DESCRIPTION', () => {
  const text = rt.buildIcsText({
    lang: 'ko', id: 'ev-1', start: '20270103T090000Z', end: '20270103T110000Z', allday: false,
    title: 'ARTIST — TOUR', location: '교세라돔 오사카',
    description: '🎤 공연: ARTIST — TOUR\n📍 회장: 교세라돔 오사카\n🔗 지도: https://maps.example/x?a=1&b=2',
  }, UTC('2026-12-22T10:00:00Z'));
  assert.ok(text.startsWith('BEGIN:VCALENDAR\r\n'));
  assert.ok(text.endsWith('END:VCALENDAR\r\n'));
  assert.equal(text.replace(/\r\n/g, '').includes('\n'), false, 'CRLF only');
  const lines = unfold(text);
  for (const want of [
    'VERSION:2.0', 'PRODID:-//Oshiste//idol-stay//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
    'BEGIN:VEVENT', 'UID:ev-1@oshiste', 'DTSTAMP:20261222T100000Z',
    'DTSTART:20270103T090000Z', 'DTEND:20270103T110000Z',
    'SUMMARY:ARTIST — TOUR', 'LOCATION:교세라돔 오사카',
    'DESCRIPTION:🎤 공연: ARTIST — TOUR\\n📍 회장: 교세라돔 오사카\\n🔗 지도: https://maps.example/x?a=1&b=2',
    'END:VEVENT', 'END:VCALENDAR',
  ]) assert.ok(lines.includes(want), want);
  assert.equal(lines.filter((l) => l === 'BEGIN:VEVENT').length, 1);
});

test('buildIcsText: 날짜만 있는 공연 — VALUE=DATE 종일 이벤트', () => {
  const text = rt.buildIcsText({
    lang: 'ja', id: 'ev-2', start: '20261201', end: '20261226', allday: true,
    title: '&TEAM — 「on your mark event」', location: '梅田スカイビル 空中庭園展望台',
    description: '🎤 公演: &TEAM\n📍 会場: 梅田スカイビル 空中庭園展望台',
  }, UTC('2026-12-22T10:00:00Z'));
  const lines = unfold(text);
  assert.ok(lines.includes('DTSTART;VALUE=DATE:20261201'));
  assert.ok(lines.includes('DTEND;VALUE=DATE:20261226'));
  assert.ok(lines.includes('PRODID:-//Oshiste//idol-stay//JA'));
  assert.ok(!lines.some((l) => l.startsWith('DTSTART:')));
});

test('icsEscape: RFC 5545 이스케이프(역슬래시·세미콜론·쉼표·줄바꿈)', () => {
  assert.equal(rt.icsEscape('A, B; C\nD\\E'), 'A\\, B\\; C\\nD\\\\E');
  assert.equal(rt.icsEscape(null), '');
});

test('icsFold: UTF-8 75옥텟 이하로 접고(다음 줄 공백) 펼치면 원문 그대로', () => {
  const desc = '👥 出演: ' + Array.from({ length: 24 }, (_, i) => `アイドル${i + 1}号`).join(', ');
  assert.ok(Buffer.byteLength(desc, 'utf8') > 300);
  const text = rt.buildIcsText({
    lang: 'ja', id: 'ev-3', start: '20270103T090000Z', end: '20270103T110000Z', allday: false,
    title: '長いタイトルの公演 — テスト', location: '梅田スカイビル 空中庭園展望台', description: desc,
  }, UTC('2026-12-22T10:00:00Z'));
  const rawLines = text.split('\r\n');
  assert.ok(rawLines.length > 8, 'description folded into several lines');
  for (const l of rawLines) assert.ok(Buffer.byteLength(l, 'utf8') <= 75, `line too long: ${Buffer.byteLength(l, 'utf8')}`);
  // 첫 줄 이후 접힌 줄은 공백으로 시작한다
  let cont = 0;
  for (let i = 1; i < rawLines.length; i++) {
    if (!rawLines[i]) break;
    if (rawLines[i].startsWith(' ')) cont += 1;
  }
  assert.ok(cont > 2, `continuation lines=${cont}`);
  // 접힌 줄이 이어붙어 원래 DESCRIPTION 이 된다
  const unfolded = unfold(text).find((l) => l.startsWith('DESCRIPTION:'));
  assert.equal(unfolded, 'DESCRIPTION:' + rt.icsEscape(desc));
  // 어떤 물리 줄도 깨진 UTF-8 없이 디코드된다
  for (const l of rawLines) assert.ok(!Buffer.from(l, 'utf8').toString('utf8').includes('\uFFFD'), l);
});

test('템플릿: 오늘/이번 주말 원탭 필터와 캘린더 저장 배선', () => {
  assert.match(TPL, /id="quick-filters"/);
  assert.ok(TPL.includes('data-quick="today" aria-pressed="false" data-ko="오늘" data-ja="今日"'));
  assert.ok(TPL.includes('data-quick="weekend" aria-pressed="false" data-ko="이번 주말" data-ja="今週末"'));
  assert.match(TPL, /quickMatches\(card\.dataset\.start, card\.dataset\.end, activeQuick, Date\.now\(\)\)/);
  assert.ok(TPL.includes('activeQuick = activeQuick === chip.dataset.quick ? "" : chip.dataset.quick;'));
  assert.ok(TPL.includes('if (!quickMatches(card.dataset.start, card.dataset.end, activeQuick, Date.now())) return false;'));
  // 제휴 스트립은 보이는 카드 기준 동적 재배치(서울·부산 필터에서 전부 숨김)
  assert.ok(TPL.includes('function layoutAffiliateStrips()'));
  assert.ok(TPL.includes('const STRIP_AFTER_POSITIONS = [4, 10, 18];'));
  assert.ok(TPL.includes('.replace(/\\\\/g, "\\\\\\\\")'));
  assert.ok(TPL.includes('data-ics-save'));
  // 공개 안전 가드가 찾는 iCal 흔적 문자열이 템플릿에 그대로 박혀 있지 않다
  assert.ok(!/BEGIN:VCALENDAR/i.test(TPL));
  assert.ok(!/\.ics(?![a-z0-9])/i.test(TPL));
});

test('템플릿: 필터 칩 실시간 건수(.chip-cnt) — 칩 래핑·갱신·KO/JA 전환 유지', () => {
  // CSS
  assert.ok(TPL.includes('.chip .chip-cnt { margin-left:4px;'));
  assert.ok(TPL.includes('.chip.active .chip-cnt { color:inherit; opacity:.85; }'));
  // 칩 축: 카테고리·지역 + 오늘/주말 + 형식(단독/합동/페스티벌). 대상 행은 카테고리로 통일해 없앴다
  assert.ok(TPL.includes('#quick-filters [data-quick]'));
  assert.ok(TPL.includes('#format-filters [data-format]'));
  assert.ok(TPL.includes('#cat-filters [data-cat]'));
  assert.ok(!TPL.includes('target-filters'), '대상 필터 행은 제거됐다');
  assert.ok(!TPL.includes('activeTargets'));
  assert.ok(!TPL.includes('gender-filters'), '성별 필터 행은 제거됐다');
  assert.ok(!TPL.includes('activeGenders'));
  assert.ok(TPL.includes('activeFormats'));
  for (const f of ['solo', 'multi', 'fes']) assert.ok(TPL.includes(`data-format="${f}"`));
  assert.ok(TPL.includes('data-format="solo" data-ko="단독" data-ja="単独"'));
  assert.ok(TPL.includes('data-format="multi" data-ko="합동" data-ja="対バン"'));
  assert.ok(TPL.includes('data-format="fes" data-ko="페스티벌" data-ja="フェス"'));
  for (const chip of [
    'data-cat="all" data-ko="전체" data-ja="すべて"',
    'data-cat="kpop" data-ko="K-POP" data-ja="K-POP"',
    'data-cat="jidol" data-ko="일본아이돌" data-ja="日本アイドル"',
    'data-cat="chika" data-ko="지하아이돌" data-ja="地下アイドル"',
    'data-cat="artist" data-ko="아티스트" data-ja="アーティスト"',
    'data-cat="character" data-ko="애니·2.5D" data-ja="アニメ・2.5D"',
    'data-cat="oshi" data-ko="오시카츠" data-ja="推し活"',
  ]) assert.ok(TPL.includes(chip), chip);
  assert.ok(!TPL.includes('준비 중'));
  // 미니앱도 같은 형식 필터 · 성별 행 없음
  const MINI = read('miniapp/idol-stay/index.html');
  assert.ok(!MINI.includes('id="gender-filters"'));
  assert.ok(MINI.includes('id="format-filters"'));
  assert.ok(!MINI.includes('activeGenders'));
  assert.ok(MINI.includes('activeFormats'));
  assert.ok(MINI.includes('#format-filters [data-format]'));
  // 칩 래핑(1회) + 월별 건수 직후 실시간 갱신
  assert.ok(TPL.includes('function ensureChipCounts()'));
  assert.ok(TPL.includes('function updateChipCounts()'));
  assert.ok(TPL.includes('updateMonthCounts();\n      updateChipCounts();'));
  assert.ok(TPL.includes('ensureChipCounts();\n    syncFavsAndFilter();'));
  // KO/JA 전환은 .chip-lbl만 교체해 숫자 배지를 유지한다
  const lblSwaps = TPL.match(/const lbl = el\.querySelector\("\.chip-lbl"\);\n\s+if \(lbl\) lbl\.textContent = lang === "ja" \? el\.dataset\.ja : el\.dataset\.ko;/g) || [];
  assert.ok(lblSwaps.length >= 1, 'data-ko/data-ja chip label swap keeps .chip-cnt');
  const catLbl = TPL.match(/const lbl = el\.querySelector\("\.chip-lbl"\);\n\s+if \(t\.cats\[k\]\)/g) || [];
  const regLbl = TPL.match(/const lbl = el\.querySelector\("\.chip-lbl"\);\n\s+if \(t\.regs\[k\]\)/g) || [];
  assert.equal(catLbl.length, 1);
  assert.equal(regLbl.length, 1);
  // 생성 페이지에도 반영
  assert.ok(PAGE.includes('function updateChipCounts()'));
  assert.ok(PAGE.includes('.chip .chip-cnt {'));
  assert.ok(PAGE.includes('id="format-filters"'));
  assert.ok(!PAGE.includes('id="gender-filters"'));
  // 생성 페이지 카드에는 형식(data-format)이 붙는다
  const pcards = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  assert.ok(pcards.length && pcards.every((t) => t.includes('data-format="')));
});

test('템플릿: 카테고리 단일 체계(7칩) · 전체(全期間) 월별 탭 · 중복 집계 없음', () => {
  // 카테고리 매칭: artist/character 는 data-target, oshi 는 artist·character 를 뺸 기존 오시카츠만
  const card = (o) => ({ dataset: Object.assign({ target: 'idol' }, o) });
  assert.equal(rt.catMatches(card({ cat: 'oshi', target: 'artist' }), 'artist'), true);
  assert.equal(rt.catMatches(card({ cat: 'oshi', target: 'artist' }), 'oshi'), false);
  assert.equal(rt.catMatches(card({ cat: 'oshi', target: 'character' }), 'character'), true);
  assert.equal(rt.catMatches(card({ cat: 'oshi', target: 'character' }), 'oshi'), false);
  assert.equal(rt.catMatches(card({ cat: 'oshi', target: 'idol' }), 'oshi'), true);
  assert.equal(rt.catMatches(card({ cat: 'oshi', target: 'idol' }), 'artist'), false);
  assert.equal(rt.catMatches(card({ cat: 'oshi', target: 'idol' }), 'character'), false);
  assert.equal(rt.catMatches(card({ cat: 'chika', target: 'idol' }), 'chika'), true);
  assert.equal(rt.catMatches(card({ cat: 'kpop', target: 'idol' }), 'kpop'), true);
  assert.equal(rt.catMatches(card({ cat: 'jidol', target: 'idol' }), 'jidol'), true);
  assert.equal(rt.catMatches(card({ cat: 'chika', target: 'idol' }), 'all'), true);
  assert.equal(rt.catMatches(card({ cat: 'chika', target: 'idol' }), ''), true);
  // 전체(全期間) 탭은 맨 앞에 데이터월 "" 로 만들고, 기본 월 탭은 기존대로 유지
  assert.ok(TPL.includes('function allMonthsLabel()'));
  assert.ok(TPL.includes('? "全期間" : "전체"'));
  assert.ok(TPL.includes('allBtn.dataset.month = ""'));
  assert.ok(TPL.includes('allBtn.innerHTML = allMonthsLabel()'));
  assert.ok(TPL.includes('if (activeMonth && months.length && months.indexOf(activeMonth) < 0) activeMonth = months[0];'));
  // 0건인 카테고리 칩을 현재 월에서 누르면 전체(全期間) 탭으로 자동 전환
  assert.ok(TPL.includes('!cards.some(card => cardMatchesFilters(card, false))'));
  assert.ok(TPL.includes('cards.some(card => cardMatchesFilters(card, true))'));
  // 생성 페이지에도 대상 행이 없고 전체 탭 로직이 들어간다
  assert.ok(!PAGE.includes('target-filters'));
  assert.ok(!PAGE.includes('activeTargets'));
  assert.ok(PAGE.includes('function allMonthsLabel()'));
  assert.ok(PAGE.includes('function catMatches(card, value)'));
  // 실제 카드 기준: 카테고리 칩 합산이 0건 중복 없이 기대 건수와 맞는다(수치는 공개 이벤트 수에서 나온다)
  const pcards = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  const planner = JSON.parse(read('data/idol_planner_events.json'));
  assert.equal(pcards.length, planner.events.length);  // 카드 수 = 공개 이벤트 수(날짜 롤오프로 변한다)
  const attr = (tag, name) => (tag.match(new RegExp(name + '="([^"]*)"')) || [])[1] || '';
  const dc = (tag, v) => rt.catMatches({ dataset: { cat: attr(tag, 'data-cat'), target: attr(tag, 'data-target') || 'idol' } }, v);
  const count = (v) => pcards.filter((t) => dc(t, v)).length;
  assert.equal(count('all'), pcards.length);
  // 대상(target) 칩 집계는 카드의 data-target 표기와 일치한다
  assert.equal(count('artist'), pcards.filter((t) => (attr(t, 'data-target') || 'idol') === 'artist').length);
  assert.equal(count('character'), pcards.filter((t) => (attr(t, 'data-target') || 'idol') === 'character').length);
  // H1 110건(artist 58·character 8) + 페스티벌 39건(artist 27·character 3)에서 오는 만큼은 항상 있다
  assert.ok(count('artist') >= 58 + 27);
  assert.ok(count('character') >= 8 + 3);
  // 오시카츠 카드는 artist·character·idol 세 칩 중 꼭 하나에만 들어간다 — 중복·누락 0
  const oshiCat = pcards.filter((t) => attr(t, 'data-cat') === 'oshi');
  assert.ok(oshiCat.length >= 50);
  for (const t of oshiCat) {
    const hits = ['oshi', 'artist', 'character'].filter((v) => dc(t, v)).length;
    assert.equal(hits, 1, `oshi 카드가 여러 칩에 집계됨: ${attr(t, 'data-id')}`);
  }
  assert.equal(count('oshi'), oshiCat.filter((t) => dc(t, 'oshi')).length);
  assert.ok(count('oshi') >= 1);
});

test('생성 페이지: 모든 공연 카드에 필터용 날짜와 캘린더 저장 버튼이 있다', () => {
  const cards = PAGE_ALL.match(/<article class="ticket[^"]*"[^>]*>/g) || [];
  assert.ok(cards.length > 100, `cards=${cards.length}`);
  assert.equal((PAGE_ALL.match(/data-ics-save="/g) || []).length, cards.length);
  assert.equal((PAGE_ALL.match(/class="btn-ics"/g) || []).length, cards.length);
  for (const tag of cards) {
    for (const attr of ['data-start="', 'data-end="', 'data-ics-start="', 'data-ics-end="',
      'data-ics-allday="', 'data-ics-title-ko="', 'data-ics-title-ja="', 'data-ics-loc-ko="',
      'data-ics-loc-ja="', 'data-ics-desc-ko="', 'data-ics-desc-ja="']) {
      assert.ok(tag.includes(attr), `${attr} missing in card`);
    }
    const m = tag.match(/data-ics-allday="(0|1)" data-ics-start="([^"]+)"/) || tag.match(/data-ics-start="([^"]+)"/);
    assert.ok(m, 'ics start present');
  }
  const timed = cards.find((t) => t.includes('data-ics-allday="0"'));
  const allday = cards.find((t) => t.includes('data-ics-allday="1"'));
  assert.ok(timed && /data-ics-start="\d{8}T\d{6}Z" data-ics-end="\d{8}T\d{6}Z"/.test(timed));
  assert.ok(allday && /data-ics-start="\d{8}" data-ics-end="\d{8}"/.test(allday));
  assert.ok(PAGE.includes('data-ko="📅 캘린더" data-ja="📅 カレンダー"'));
  assert.ok(!/BEGIN:VCALENDAR/i.test(PAGE));
  assert.ok(!/\.ics(?![a-z0-9])/i.test(PAGE));
});
