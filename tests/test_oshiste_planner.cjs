const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const CODE = read('assets/planner.js');
const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;
const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;

function loadCore() {
  const ctx = { console, TextEncoder, Date, Math, JSON, String, Number, Array, Object, Set, parseInt, isNaN, RegExp };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(CODE, ctx);
  assert.ok(ctx.PlannerCore, 'PlannerCore should be exposed');
  return ctx.PlannerCore;
}
const core = loadCore();
const plain = (x) => JSON.parse(JSON.stringify(x));

const ev = (o) => Object.assign({
  id: 'ev-a', regionKo: '난바', regionJa: '難波', start: '2026-12-31', end: '2026-12-31',
  t0: '19:00', t1: '21:00', allday: false,
  artistKo: '아티스트', artistJa: 'アーティスト', tourKo: '', tourJa: '',
  venueKo: '난바 홀', venueJa: '難波ホール', timeKo: 'START 19:00', timeJa: 'START 19:00',
  map: 'https://www.google.com/maps/search/?api=1&query=test',
  cal: { allday: false, start: '20261231T100000Z', end: '20261231T120000Z' }
}, o);

function unfold(raw) {
  const out = [];
  for (const line of raw.split('\r\n')) {
    if (line.startsWith(' ') && out.length) out[out.length - 1] += line.slice(1);
    else out.push(line);
  }
  return out;
}

test('planner.js 공개 안전: iCal 헤더·확장자 리터럴 없음', () => {
  assert.ok(!/BEGIN:VCALENDAR/i.test(CODE));
  assert.ok(!/\.ics(?![a-z0-9])/i.test(CODE));
});

test('KO/JA 문자열 사전: KO 에 일본어 0건, JA 에 한글 0건', () => {
  assert.deepEqual(Object.keys(core.STR.ko).sort(), Object.keys(core.STR.ja).sort());
  for (const [k, v] of Object.entries(core.STR.ko)) {
    if (typeof v === 'string') assert.equal(JA.test(v), false, `ko.${k}: ${v}`);
  }
  for (const [k, v] of Object.entries(core.STR.ja)) {
    if (typeof v === 'string') assert.equal(HANGUL.test(v), false, `ja.${k}: ${v}`);
  }
});

test('기본 체크리스트: 6개 항목, 언어별로만 깨끗한 라벨', () => {
  const ko = core.defaultChecklist('ko');
  const ja = core.defaultChecklist('ja');
  assert.equal(ko.length, 6);
  assert.deepEqual(plain(ko.map((x) => x.key)), plain(core.CHECK_KEYS));
  assert.deepEqual(plain(ja.map((x) => x.key)), plain(core.CHECK_KEYS));
  assert.equal(ko[0].text, '티켓 발권');
  assert.equal(ja[0].text, 'チケット発券');
  for (const x of ko) assert.equal(JA.test(x.text), false, x.text);
  for (const x of ja) assert.equal(HANGUL.test(x.text), false, x.text);
});

test('날짜 유틸: JST 오늘·날짜 포맷·월 그리드·월 범위', () => {
  assert.equal(core.jstTodayStr(Date.parse('2026-12-22T14:59:59Z')), '2026-12-22');
  assert.equal(core.jstTodayStr(Date.parse('2026-12-22T15:00:00Z')), '2026-12-23');
  assert.equal(core.formatDate('2026-12-31', 'ko'), '2026.12.31(목)');
  assert.equal(core.formatDate('2026-12-31', 'ja'), '2026.12.31（木）');
  assert.equal(core.formatRange(ev({ start: '2026-12-26', end: '2026-12-31' }), 'ko'), '2026.12.26(토) – 2026.12.31(목)');
  assert.equal(core.formatRange(ev({ start: '2027-01-05', end: '2027-01-05' }), 'ja'), '2027.1.5（火）');
  assert.deepEqual(plain(core.monthRange('2026-12', '2027-06')), ['2026-12', '2027-01', '2027-02', '2027-03', '2027-04', '2027-05', '2027-06']);
  const grid = core.monthGrid('2026-12');
  assert.equal(grid[0], null); // 12/1 화요일 → 일·월 두 칸 비움
  assert.equal(grid[1], null);
  assert.equal(grid[2], '2026-12-01');
  assert.equal(grid[32], '2026-12-31');
  assert.equal(grid.length % 7, 0);
  assert.equal(core.monthTitle('2026-12', 'ko'), '2026년 12월');
  assert.equal(core.monthTitle('2027-01', 'ja'), '2027年1月');
  assert.equal(core.monthChip('2027-01', 'ja'), '1月');
});

test('겹침 판정: 시간 겹침 · 같은 시간대 다른 지역 · 같은 날 시간 미확인', () => {
  const a = ev({ id: 'a', t0: '19:00', t1: '21:00' });
  assert.deepEqual(plain(core.pairOverlapReasons(a, ev({ id: 'b', t0: '20:00', t1: '22:00' }))), ['time']);
  assert.deepEqual(plain(core.pairOverlapReasons(a, ev({ id: 'b', regionKo: '우메다', t0: '19:30', t1: '21:30' }))), ['time', 'area']);
  // 시간은 안 겹치지만 같은 시간대(시작 2시간 차)·다른 지역
  assert.deepEqual(plain(core.pairOverlapReasons(ev({ id: 'a', t0: '18:00', t1: '19:30' }),
    ev({ id: 'b', regionKo: '우메다', t0: '20:00', t1: '21:30' }))), ['area']);
  // 같은 지역, 시간 떨어짐 → 경고 없음
  assert.deepEqual(plain(core.pairOverlapReasons(ev({ id: 'a', t0: '13:00', t1: '15:00' }),
    ev({ id: 'b', t0: '19:00', t1: '21:00' }))), []);
  // 다른 지역이어도 시간이 충분히 떨어지면(6시간) 경고 없음
  assert.deepEqual(plain(core.pairOverlapReasons(ev({ id: 'a', t0: '12:00', t1: '14:00' }),
    ev({ id: 'b', regionKo: '도쿄', t0: '19:00', t1: '21:00' }))), []);
  // 시간 미확인(전시·상시) 이 같은 날 2건 → 같은 날 2건 이상 주의
  assert.deepEqual(plain(core.pairOverlapReasons(ev({ id: 'a', t0: '', t1: '', allday: true }), ev({ id: 'b' }))), ['date']);
});

test('buildPlannerState: 날짜별 시작·기간중 점, 겹침 쌍과 warnIds', () => {
  const events = [
    ev({ id: 'a', start: '2026-12-31', end: '2026-12-31', t0: '19:00', t1: '21:00', regionKo: '난바' }),
    ev({ id: 'b', start: '2026-12-31', end: '2026-12-31', t0: '20:00', t1: '22:00', regionKo: '난바' }),
    ev({ id: 'c', start: '2027-01-02', end: '2027-01-04', t0: '18:00', t1: '20:00', regionKo: '우메다' })
  ];
  const plan = core.buildPlannerState(events);
  assert.equal(plan.byDate['2026-12-31'].events.length, 2);
  assert.equal(plan.byDate['2026-12-31'].pairs.length, 1);
  assert.deepEqual(plain(plan.byDate['2026-12-31'].pairs[0].reasons), ['time']);
  assert.ok(plan.byDate['2026-12-31'].warnIds.a);
  assert.ok(plan.byDate['2026-12-31'].warnIds.b);
  assert.equal(plan.byDate['2026-12-31'].startCount, 2);
  // 1/2 시작(pink), 1/3·1/4 기간 중(mint)
  assert.equal(plan.byDate['2027-01-02'].startCount, 1);
  assert.equal(plan.byDate['2027-01-02'].contCount, 0);
  assert.equal(plan.byDate['2027-01-03'].startCount, 0);
  assert.equal(plan.byDate['2027-01-03'].contCount, 1);
  assert.equal(plan.byDate['2027-01-04'].contCount, 1);
  assert.equal(plan.byDate['2027-01-02'].pairs.length, 0);
  assert.deepEqual(plain(core.reasonsForEventOnDate(plan, '2026-12-31', 'a')), ['time']);
  assert.deepEqual(plain(core.reasonsForEventOnDate(plan, '2026-12-31', 'c')), []);
  assert.deepEqual(plain(core.eventActiveDates(ev({ start: '2027-01-01', end: '2027-01-03' }))),
    ['2027-01-01', '2027-01-02', '2027-01-03']);
});

test('checksFor / checklistCounts: 기본·직접 항목 완료 수', () => {
  const store = {};
  const cs = core.checksFor(store, 'ev-a');
  cs.done.ticket = true;
  cs.custom.push({ id: 'c1', text: '배터리', done: true });
  assert.deepEqual(plain(core.checklistCounts('ko', cs)), { done: 2, total: 7 });
  assert.equal(store['ev-a'].custom.length, 1);
});

test('buildVCalendar: 여러 VEVENT 묶음 .ics — CRLF·폴딩·요약·장소·설명', () => {
  const timed = ev({
    id: 'ev-ko', artistKo: '뉴진스', tourKo: '투어 2027', venueKo: '교세라돔 오사카',
    timeKo: 'START 19:00', regionKo: '오사카',
    cal: { allday: false, start: '20270103T100000Z', end: '20270103T120000Z' }
  });
  const allday = ev({
    id: 'ev-ja', artistKo: '&TEAM', tourKo: '「on your mark event」', venueKo: '우메다 스카이빌딩 공중정원 전망대', timeKo: '운영시간 내 상시',
    artistJa: '&TEAM', tourJa: '「on your mark event」', venueJa: '梅田スカイビル 空中庭園展望台',
    timeJa: '営業時間内随時', start: '2026-12-01', end: '2026-12-25',
    cal: { allday: true, start: '20261201', end: '20261226' }
  });
  const koText = core.buildVCalendar([timed, allday], 'ko', Date.parse('2026-12-22T10:00:00Z'));
  assert.ok(koText.startsWith('BEGIN:VCALENDAR\r\n'));
  assert.ok(koText.endsWith('END:VCALENDAR\r\n'));
  assert.equal(koText.replace(/\r\n/g, '').includes('\n'), false, 'CRLF only');
  assert.equal(unfold(koText).filter((l) => l === 'BEGIN:VEVENT').length, 2);
  const koLines = unfold(koText);
  for (const want of [
    'VERSION:2.0', 'PRODID:-//Oshiste//planner//KO', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
    'UID:ev-ko@oshiste', 'DTSTAMP:20261222T100000Z',
    'DTSTART:20270103T100000Z', 'DTEND:20270103T120000Z',
    'SUMMARY:뉴진스 — 투어 2027', 'LOCATION:교세라돔 오사카',
    'UID:ev-ja@oshiste', 'DTSTART;VALUE=DATE:20261201', 'DTEND;VALUE=DATE:20261226',
    'SUMMARY:&TEAM — 「on your mark event」', 'LOCATION:우메다 스카이빌딩 공중정원 전망대', 'END:VEVENT', 'END:VCALENDAR'
  ]) assert.ok(koLines.includes(want), want);
  const desc = koLines.find((l) => l.startsWith('DESCRIPTION:'));
  assert.ok(desc.includes('🎤 공연: 뉴진스 — 투어 2027\\n📍 회장: 교세라돔 오사카\\n🕒 시간: START 19:00'));
  assert.ok(desc.includes('🔗 지도: https://www.google.com/maps/search/?api=1&query=test'));

  const jaText = core.buildVCalendar([timed, allday], 'ja', Date.parse('2026-12-22T10:00:00Z'));
  assert.ok(jaText.includes('PRODID:-//Oshiste//planner//JA'));
  const jaLines = unfold(jaText);
  assert.ok(jaLines.includes('LOCATION:梅田スカイビル 空中庭園展望台'));
  assert.ok(jaLines.some((l) => l.startsWith('DESCRIPTION:') && l.includes('🎤 公演: &TEAM — 「on your mark event」\\n📍 会場: 梅田スカイビル 空中庭園展望台')));
  // 75옥텟 폴딩: 모든 물리 줄 ≤ 75 UTF-8 바이트
  for (const line of koText.split('\r\n')) assert.ok(Buffer.byteLength(line, 'utf8') <= 75, line);
  // 이벤트가 없으면 빈 VCALENDAR
  const empty = core.buildVCalendar([], 'ko', Date.parse('2026-12-22T10:00:00Z'));
  assert.equal(unfold(empty).filter((l) => l === 'BEGIN:VEVENT').length, 0);
});

test('buildVCalendar: 종료 시각 미정(t1Verified 아님)이면 ICS 설명에 임시 2시간 메모', () => {
  const est = ev({ id: 'ev-est', start: '2027-01-09', end: '2027-01-09', t0: '17:30', t1: '19:30',
    timeKo: 'OPEN 16:30 / START 17:30', timeJa: 'OPEN 16:30 / START 17:30' });
  delete est.t1Verified;
  const ko = unfold(core.buildVCalendar([est], 'ko', Date.parse('2026-12-22T10:00:00Z')));
  assert.ok(ko.some((l) => l.startsWith('DESCRIPTION:') && l.includes('종료 시각 미정(임시 2시간) — 공식 안내 확인')), ko.join('\n'));
  const ja = unfold(core.buildVCalendar([est], 'ja', Date.parse('2026-12-22T10:00:00Z')));
  assert.ok(ja.some((l) => l.startsWith('DESCRIPTION:') && l.includes('終了時刻未定（仮2時間）— 公式案内確認')), ja.join('\n'));
  // t1Verified=true(종료 시각이 데이터에 직접 있음)면 메모를 붙이지 않는다
  const known = ev({ id: 'ev-known', t1Verified: true });
  assert.ok(!unfold(core.buildVCalendar([known], 'ko', 0)).some((l) => l.includes('종료 시각 미정')));
  // 날짜만 있는 종일 공연(시간 미확인)에도 붙이지 않는다
  const onlyDay = ev({ id: 'ev-day', allday: true, t0: '', t1: '',
    cal: { allday: true, start: '20270103', end: '20270104' } });
  assert.ok(!unfold(core.buildVCalendar([onlyDay], 'ko', 0)).some((l) => l.includes('종료 시각 미정')));
});

test('buildVCalendar: 여러 날 공연은 종일(DATE) 범위 + 기간 안내 메모', () => {
  const multi = ev({ id: 'ev-multi', start: '2027-02-13', end: '2027-02-14', t0: '17:30', t1: '19:30',
    timeKo: '2/13 OPEN 16:30 / START 17:30 · 2/14 OPEN 14:30 / START 15:30',
    timeJa: '2/13 OPEN 16:30 / START 17:30 · 2/14 OPEN 14:30 / START 15:30',
    cal: { allday: true, start: '20270213', end: '20270215' } });
  const ko = unfold(core.buildVCalendar([multi], 'ko', 0));
  assert.ok(ko.includes('DTSTART;VALUE=DATE:20270213'));
  assert.ok(ko.includes('DTEND;VALUE=DATE:20270215'));
  assert.ok(ko.some((l) => l.startsWith('DESCRIPTION:') && l.includes('여러 날 공연')), ko.join('\n'));
  assert.ok(!ko.some((l) => l.includes('종료 시각 미정')));
  const ja = unfold(core.buildVCalendar([multi], 'ja', 0));
  assert.ok(ja.some((l) => l.startsWith('DESCRIPTION:') && l.includes('複数日公演')));
  // 공개 안전 가드: 새 문구에도 iCal 흔적 리터럴은 없다
  assert.equal(require('node:vm').runInNewContext('/BEGIN:VCALENDAR/i.test(x)', { x: read('assets/planner.js') }), false);
});

test('icsEscape / icsFold: RFC 5545 이스케이프와 75옥텟 접기', () => {
  assert.equal(core.icsEscape('A, B; C\nD\\E'), 'A\\, B\\; C\\nD\\\\E');
  const long = '📍 회장: ' + 'ながーい会場名'.repeat(20);
  const folded = core.icsFold('LOCATION:' + long);
  const lines = folded.split('\r\n');
  assert.ok(lines.length > 1);
  assert.ok(lines[0].startsWith('LOCATION:'));
  assert.ok(lines.slice(1).every((l) => l.startsWith(' ')));
  const back = lines.map((l, i) => (i === 0 ? l : l.slice(1))).join('');
  assert.equal(back, 'LOCATION:' + long);
});

test('내부 수집 문구("공식 스케줄 자동 수집"·포털 자동 수집)는 카드 부제목(evTour)으로 노출하지 않는다', () => {
  const e = ev({
    tourKo: '아메리카무라 DROP 공식 스케줄 자동 수집', tourJa: 'アメリカ村 DROP 公式スケジュール自動収集',
  });
  assert.equal(core.evTour(e, 'ko'), '');
  assert.equal(core.evTour(e, 'ja'), '');
  for (const t of ['전국 아이돌 일정 포털 자동 수집 (TicketDive)', '全国アイドル日程ポータル自動収集（TicketDive）']) {
    assert.equal(core.evTour(ev({ tourKo: t, tourJa: t }), 'ko'), '');
    assert.equal(core.evTour(ev({ tourKo: t, tourJa: t }), 'ja'), '');
  }
  // 2026-12-27 #107877 새 출처 표기(출처: X / 出典：X · {회장} 공식 스케줄)도 카드 부제목으로 보여 주지 않는다
  for (const [ko, ja] of [['출처: TicketDive', '出典：TicketDive'], ['출처: 아이돌 현장', '出典：アイドル現場'],
                          ['아메리카무라 DROP 공식 스케줄', 'アメリカ村 DROP 公式スケジュール']]) {
    assert.equal(core.evTour(ev({ tourKo: ko, tourJa: ja }), 'ko'), '');
    assert.equal(core.evTour(ev({ tourKo: ko, tourJa: ja }), 'ja'), '');
  }
  // 진짜 투어명은 그대로
  const real = ev({ tourKo: '전국 투어 2027', tourJa: '全国ツアー 2027' });
  assert.equal(core.evTour(real, 'ko'), '전국 투어 2027');
  assert.equal(core.evTour(real, 'ja'), '全国ツアー 2027');
});

test('oshi-board.js 의 팀 목록 fetch 는 no-cache (force-cache 잔존 0)', () => {
  const ob = read('assets/oshi-board.js');
  assert.ok(!ob.includes('force-cache'), 'force-cache 잔존');
  assert.ok(ob.includes('fetch(TEAMS_URL, { cache: "no-cache" })'));
});
