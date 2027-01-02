const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const load = (rel) => JSON.parse(read(rel));

const VENUES_JS = read('assets/venues.js');
const ANNIV_JS = read('assets/anniversary.js');
const VENUES = load('data/venue_guides.json').venues;
const AVAIL = load('data/idol_availability.json').events;
const ANNIV = load('data/idol_anniversaries.json').anniversaries;
const PERF = load('data/anniversary_team_perf.json');
const PLANNER = load('data/idol_planner_events.json').events;

/* 2027-01-02 T-380 잔여 코드 항목.
 * ① venues.html — 회장 카드마다 주변 Airbnb 숙소 검색 링크(기존 official nearbySearchUrl 의 지역 쿼리 재사용)
 * ② anniversary.html — 카드별 팀 공연 링크(data/anniversary_team_perf.json 에 있는 팀만)
 */

function loadCore(file, key) {
  const ctx = { window: {} };
  ctx.window.window = ctx.window;
  vm.runInNewContext(file, ctx);
  return ctx.window[key];
}

test('venues: 35곳 전부 airbnbQuery 를 가지며 값은 기존 official nearbySearchUrl 쿼리에서만 나온다', () => {
  const queries = new Set();
  for (const e of AVAIL) {
    const u = e.nearbySearchUrl || '';
    const m = u.match(/\/s\/([^/]+)\/homes/);
    if (m) queries.add(decodeURIComponent(m[1]));
  }
  assert.ok(queries.size > 10);
  assert.equal(VENUES.length, 35);
  for (const v of VENUES) {
    assert.ok(v.airbnbQuery, v.id);
    assert.ok(queries.has(v.airbnbQuery), v.id + ' :: ' + v.airbnbQuery);
  }
});

test('venues.js: airbnbUrl 은 lang 별 호스트(ko=airbnb.co.kr · ja=airbnb.jp)로 검색 URL 을 만든다', () => {
  const core = loadCore(VENUES_JS, 'VenuesCore');
  assert.equal(core.airbnbUrl({ airbnbQuery: 'Chuo-Ward--Osaka--Japan' }, 'ko'),
    'https://www.airbnb.co.kr/s/Chuo-Ward--Osaka--Japan/homes');
  assert.equal(core.airbnbUrl({ airbnbQuery: 'Chuo-Ward--Osaka--Japan' }, 'ja'),
    'https://www.airbnb.jp/s/Chuo-Ward--Osaka--Japan/homes');
  assert.equal(core.airbnbUrl({}, 'ko'), '');
  assert.equal(core.airbnbUrl(null, 'ja'), '');
  // 렌더 코드에 stay-airbnb 링크와 KO/JA 문구가 있다
  assert.ok(VENUES_JS.includes('stay-airbnb'));
  assert.ok(VENUES_JS.includes('주변 Airbnb 숙소 찾기'));
  assert.ok(VENUES_JS.includes('周辺のAirbnb宿を探す'));
  assert.ok(core.STR.ko.airbnb && core.STR.ja.airbnb);
  assert.ok(!/[\u3040-\u30ff\u4e00-\u9fff]/.test(core.STR.ko.airbnb), 'KO 문구에 일본어 없음');
  assert.ok(!/[\uac00-\ud7a3]/.test(core.STR.ja.airbnb), 'JA 문구에 한글 없음');
  // CSS 에 링크 스타일(44px 터치) 존재
  const css = read('assets/venues.css');
  assert.ok(css.includes('.stay-airbnb'));
  assert.ok(/\.stay-airbnb\s*\{[^}]*min-height:\s*44px/.test(css));
});

test('anniversary_team_perf.json: 기념일 팀 중 다음 공연이 있는 팀만 담는다', () => {
  assert.equal(PERF.schema, 1);
  assert.ok(PERF.count > 0);
  assert.equal(PERF.count, Object.keys(PERF.teams).length);
  const keys = new Set(ANNIV.map((a) => a.teamKey));
  for (const [k, v] of Object.entries(PERF.teams)) {
    assert.ok(keys.has(k), 'anniversary teamKey only: ' + k);
    assert.ok(v.search && typeof v.search === 'string', k);
    assert.ok(Number.isInteger(v.events) && v.events > 0, k);
  }
  // 오탐 방지 — IVE 가 LIVE 에 걸려 수백 건으로 부풀지 않는다
  assert.ok(PERF.teams['아이브'] && PERF.teams['아이브'].events <= 5, 'IVE events ' + JSON.stringify(PERF.teams['아이브']));
  assert.ok(PERF.teams['ray'].events < 25, 'RAY events ' + PERF.teams['ray'].events);
  // 실제 다음 공연이 있는 팀(乃木坂46) · 없는 팀(TWICE)은 항목 없음
  assert.equal(PERF.teams['乃木坂46'].search, '乃木坂46');
  assert.equal(PERF.teams['twice'], undefined);
  // 모든 search 는 planner 이벤트 텍스트에 실제로 등장한다
  const blob = PLANNER.map((e) => [e.artistJa, e.artistKo, e.tourJa, e.tourKo].join(' ').toLowerCase()).join('\n');
  for (const [k, v] of Object.entries(PERF.teams)) {
    assert.ok(blob.includes(v.search.toLowerCase()), k + ' :: ' + v.search);
  }
});

test('anniversary.js: perfLinkHtml 은 perf 가 있을 때만 idol-stay.html?team= 링크를 만든다', () => {
  const core = loadCore(ANNIV_JS, 'AnniversaryCore');
  assert.ok(ANNIV_JS.includes('data/anniversary_team_perf.json'));
  assert.ok(ANNIV_JS.includes('state.perf'));
  const ko = core.STR.ko, ja = core.STR.ja;
  assert.ok(ko.perf && ja.perf);
  assert.ok(!/[\u3040-\u30ff\u4e00-\u9fff]/.test(ko.perf), 'KO 문구에 일본어 없음');
  assert.ok(!/[\uac00-\ud7a3]/.test(ja.perf), 'JA 문구에 한글 없음');
  const html = core.perfLinkHtml({ search: 'RAY' }, ko);
  assert.ok(html.includes('href="idol-stay.html?team=RAY"'), html);
  assert.ok(html.includes('class="link-perf"'), html);
  assert.equal(core.perfLinkHtml(null, ko), '');
  assert.equal(core.perfLinkHtml({}, ko), '');
  // 특수문자 인코딩(&TEAM)
  assert.ok(core.perfLinkHtml({ search: '&TEAM' }, ja).includes('idol-stay.html?team=%26TEAM'));
});

test('anniversary: perfFor 는 state.perf 의 teamKey 만 돌려준다', () => {
  const core = loadCore(ANNIV_JS, 'AnniversaryCore');
  core.state.perf = { ray: { search: 'RAY', events: 3, next: '2027-01-03' } };
  assert.deepEqual(core.perfFor('ray'), { search: 'RAY', events: 3, next: '2027-01-03' });
  assert.equal(core.perfFor('nope'), null);
  assert.equal(core.perfFor(''), null);
  core.state.perf = {};
});

test('sync 훅: sync_idol_stay 이 anniversary_team_perf.json 을 검사·기록 대상에 넣는다', () => {
  const sync = read('scripts/sync_idol_stay.py');
  assert.ok(sync.includes('oshiste_anniversary_perf'));
  assert.ok(sync.includes('data/anniversary_team_perf.json'));
});
