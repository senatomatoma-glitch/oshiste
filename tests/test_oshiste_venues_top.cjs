const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;
const JA = /[\u3040-\u30ff\u4e00-\u9fff]/;

function loadCore(rel, name) {
  const ctx = { console, Date, Math, JSON, String, Number, Array, Object, Set, parseInt, isNaN, RegExp, decodeURIComponent, encodeURIComponent };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(read(rel), ctx);
  assert.ok(ctx[name], `${name} should be exposed`);
  return ctx[name];
}

const top = loadCore('assets/top.js', 'TopCore');
const venues = loadCore('assets/venues.js', 'VenuesCore');

test('top.js STR: 일본어 전용 하나 (한글 0건, 함수 포함)', () => {
  // 2026-12-24 일본어 전용화: STR.ko/ja 쌍이 사라지고 일본어 문자열만 남는다
  assert.equal(top.STR.ko, undefined);
  assert.equal(top.STR.ja, undefined);
  assert.ok(top.STR.fav);
  for (const [k, v] of Object.entries(top.STR)) {
    if (typeof v === 'string') assert.equal(HANGUL.test(v), false, `${k}: ${v}`);
    if (typeof v === 'function') {
      const out = k === 'criteriaCount' ? v(10, 500) : v('テスト');
      assert.equal(HANGUL.test(out), false, `${k}(): ${out}`);
    }
  }
});

test('top.js 날짜 유틸: JST 오늘·표기·기간', () => {
  assert.equal(top.jstTodayStr(Date.parse('2026-12-22T14:59:59Z')), '2026-12-22');
  assert.equal(top.jstTodayStr(Date.parse('2026-12-22T15:00:00Z')), '2026-12-23');
  // 일본어 전용: 날짜 표기는 항상 일본어(요일 괄호·한국어 요일 없음)
  assert.equal(top.formatDate('2026-12-26'), '2026.12.26（土）');
  assert.equal(top.formatDate('2026-12-26', 'ja'), '2026.12.26（土）');
  assert.equal(top.formatRange('2026-12-26', '2027-01-01'), '2026.12.26（土） – 2027.1.1（金）');
  assert.equal(top.formatRange('2027-01-05', '2027-01-05'), '2027.1.5（火）');
  assert.equal(HANGUL.test(top.formatRange('2026-12-26', '2026-12-27')), false);
});

test('top.js D-day: 임박·오늘·개최 중·종료 (일본어)', () => {
  const tr = top.STR;
  assert.equal(top.ddayInfo('2026-12-26', '2026-12-26', '2026-12-22', tr), 'D-4');
  assert.equal(top.ddayInfo('2026-12-22', '2026-12-22', '2026-12-22', tr), '今日');
  assert.equal(top.ddayInfo('2026-12-21', '2026-12-23', '2026-12-22', tr), '開催中');
  assert.equal(top.ddayInfo('2026-12-20', '2026-12-21', '2026-12-22', tr), '終了');
});

test('top.js 공개 규칙 점수 구성: 규모 + 페스티벌 + 임박도', () => {
  assert.deepEqual([...top.scoreParts({ tier: 5, festival: true, daysUntil: 10 })], [120, 25, 25]);
  assert.deepEqual([...top.scoreParts({ tier: 4, festival: false, daysUntil: 4 })], [95, 25]);
  assert.deepEqual([...top.scoreParts({ tier: 4, festival: false, daysUntil: 42 })], [95, 12]);
  assert.deepEqual([...top.scoreParts({ tier: 3, festival: true, daysUntil: 200 })], [70, 25]);
  assert.deepEqual([...top.scoreParts({ tier: 1, festival: false, daysUntil: 1000 })], [30]);
});

test('venues.js STR: 일본어 전용 하나 (한글 0건)', () => {
  assert.equal(venues.STR.ko, undefined);
  assert.equal(venues.STR.ja, undefined);
  for (const [k, v] of Object.entries(venues.STR)) {
    if (typeof v === 'string') assert.equal(HANGUL.test(v), false, `${k}: ${v}`);
    if (typeof v === 'function') assert.equal(HANGUL.test(v(2)), false, `${k}(): ${v(2)}`);
  }
});

test('venues.js 지역 버킷·지도 링크·언어 필드 선택', () => {
  assert.equal(venues.bucket('osaka'), 'kansai');
  assert.equal(venues.bucket('kansai'), 'kansai');
  assert.equal(venues.bucket('tokyo'), 'shutoken');
  assert.equal(venues.bucket('yokohama'), 'shutoken');
  assert.equal(venues.bucket('saitama'), 'shutoken');
  assert.equal(venues.bucket('chiba'), 'shutoken');
  assert.equal(venues.bucket('nagoya'), 'other');
  assert.equal(venues.bucket('fukuoka'), 'other');

  const url = venues.mapUrl({ addressJa: '〒550-0023 大阪市西区千代崎3-中2-1', nameJa: '京セラドーム大阪' });
  assert.ok(url.startsWith('https://www.google.com/maps/search/?api=1&query='));
  assert.ok(decodeURIComponent(url.split('query=')[1]).includes('京セラドーム大阪'));
  assert.equal(venues.mapUrl({}), '');

  // 일본어 전용: JA 필드(nameJa/addressJa …)만 읽고, 없으면 빈 값
  assert.equal(venues.pick({ nameKo: '교세라돔 오사카' }, 'name'), '');
  assert.equal(venues.pick({ nameJa: '京セラドーム大阪', nameKo: '교세라돔 오사카' }, 'name'), '京セラドーム大阪');
  assert.equal(venues.esc('<a href="x">&</a>'), '&lt;a href=&quot;x&quot;&gt;&amp;&lt;/a&gt;');
});
