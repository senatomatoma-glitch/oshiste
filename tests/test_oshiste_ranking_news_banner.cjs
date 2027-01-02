const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const RANKING_JS = read('assets/ranking.js');
const RANKING_HTML = read('ranking.html');
const RANKING_CSS = read('assets/ranking.css');
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const SNAPSHOT_1228 = JSON.parse(read('data/follower_snapshots/2026-12-28.json'));
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const PROFILES = JSON.parse(read('data/idol_team_profiles.json'));

/*
 * 📰 ranking.html 최상단 급변 뉴스 배너 (2026-12-30 세나님 지시 #114296·#114310·#114322·#114380·#114399)
 *  - data/idol_member_followers_web.json 의 quarantine(격리) + members(정상 랭킹)를 JS 가 읽어 그린다(하드코딩 금지 · 0건/기간 만료면 자동 숨김).
 *  - 3관문(AND): prev >= 100 · |delta| >= 100 · |deltaPct| >= 10%  — 배너 표시 전용(#114811), 랭킹 자동 보류(quarantine) 기준은 그대로.
 *  - 정렬: |deltaPct| 큰 순 → 동률이면 |delta| 큰 순 · 최대 10명(초과 시 외 N명 / ほかN名)
 *  - 상승 🔺 급증 / 하락 🔻 급감 색 구분
 *  - 라벨: 격리 항목만 「급증/급감 계정 자동 보류 확인 중」, 정상 랭킹 멤버는 「급상승 화제/급감 확인 중」.
 *  - 행 클릭(#114765·#114768·#114770): idol-stay.html?team=… 이동 대신 같은 페이지에서 해당 팀 프로필 모달
 *    (랭킹 행 클릭과 같은 [data-team-card] 핸들러 → window.OshisteTeamCard.open)을 연다. 팀이 없을 때만 X 폴백.
 *
 * 📈 tier 필터 등락 모순 수정 (#114452)
 *  - 「메이저/지하」 필터 탭에서는 같은 tier 안 순위 등락(tierRankDelta)을 표시 — '지하 1위 ▼1' 모순 0건.
 */

function loadRankingCore(search) {
  const doc = {
    readyState: 'complete',
    title: '',
    documentElement: { getAttribute() { return null; }, setAttribute() {} },
    getElementById() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    addEventListener() {}
  };
  const ctx = {
    document: doc,
    fetch: () => Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) }),
    navigator: { language: 'ko' },
    location: { search: search || '' },
    setTimeout, clearTimeout, console
  };
  ctx.window = ctx;
  ctx.window.OshisteLang = { detect: () => 'ko', save: () => true };
  vm.createContext(ctx);
  vm.runInContext(RANKING_JS, ctx);
  assert.ok(ctx.window.RankingCore, 'RankingCore exposed');
  return ctx.window.RankingCore;
}

const core = loadRankingCore('');

/* ---------- 정적 마크업·스타일·문구 ---------- */

test('ranking.html: 최상단 급변 뉴스 배너가 hero·탭보다 위에 있고 KO/JA 문구 쌍이 맞다', () => {
  const bannerIdx = RANKING_HTML.indexOf('id="rk-news-banner"');
  assert.ok(bannerIdx > 0, 'rk-news-banner present');
  assert.ok(bannerIdx < RANKING_HTML.indexOf('<header class="hero">'), 'banner above hero');
  assert.ok(bannerIdx < RANKING_HTML.indexOf('class="rk-tabs"') && bannerIdx < RANKING_HTML.indexOf('data-rk-tab="members"'), 'banner above tabs');
  for (const needle of ['class="rk-news-banner"', 'role="status"', 'aria-live="polite"', 'hidden>',
    'id="rk-news-list"', 'id="rk-news-more"', 'id="rk-news-until"', 'class="rk-news-tag"', 'class="rk-news-title"',
    // 2026-12-30 #114941 — 제목(태그)이 「팔로워 급변 / フォロワー急変動」 (정상 급상승 5명이 보류 계정처럼 보이지 않게)
    'data-ko="📰 팔로워 급변" data-ja="📰 フォロワー急変動"',
    'class="rk-news-period" id="rk-news-period"',
    'data-ko="다음 주 업데이트까지 · 팔로워 급변 TOP 10" data-ja="次回更新まで・フォロワー急変動 TOP 10"']) {
    assert.ok(RANKING_HTML.includes(needle), 'ranking.html :: ' + needle);
  }
  // 옛 제목 「급변 확인 중 / 急変動確認中」은 완전히 사라졌다
  assert.ok(!RANKING_HTML.includes('급변 확인 중'), 'old tag KO gone');
  assert.ok(!RANKING_HTML.includes('急変動確認中'), 'old tag JA gone');
  // 배너는 기본 hidden(서버 렌더 시 자리만 두고 JS 가 채운다) — 데이터 0건이면 이대로 숨김 유지
  const tag = RANKING_HTML.slice(bannerIdx - 120, bannerIdx + 200);
  assert.ok(/hidden\b/.test(tag), 'hidden attribute on banner');
});

test('ranking.js/css: 뉴스 배너 문자열·규칙·3관문 상수·방향 색 구분이 있다', () => {
  for (const needle of ['quarantineNews', 'isNewsWorthy', 'newsValidUntil', 'renderNewsBanner', 'newsItemHtml',
    'NEWS_MAX = 10', 'NEWS_MIN_PREV = 100', 'NEWS_MIN_DELTA = 100', 'NEWS_MIN_PCT = 0.10', 'NEWS_VALID_MS',
    'newsWhyUp', 'newsWhyDown', 'newsHotUp', 'newsHotDown', 'newsUp', 'newsDown', 'newsMore', 'newsUntil',
    'rk-news-banner', 'rk-news-item', 'data-dir',
    'newsCandidates', 'memberNewsCandidates', 'isQuarantinedNews', 'data-team-card', 'data-x-fallback',
    'readonly', 'tierScopedItem', 'tierRankDelta']) {
    if (needle === 'readonly') continue;
    assert.ok(RANKING_JS.includes(needle), 'ranking.js :: ' + needle);
  }
  for (const needle of ['🔺 급증', '🔻 급감', '외 " + n + "명', '🔺 急増', '🔻 急減', 'ほか" + n + "名',
    '급증 계정 자동 보류 확인 중', '급감 계정 자동 보류 확인 중',
    '急増アカウント自動保留・確認中', '急減アカウント自動保留・確認中',
    '급상승 화제', '급감 확인 중', '急上昇注目', '急減確認中']) {
    assert.ok(RANKING_JS.includes(needle), 'ranking.js text :: ' + needle);
  }
  // 정상 멤버에게 「자동 보류」라고 잘못 표시하지 않는다 — newsHotUp 은 「급상승 화제」
  assert.ok(RANKING_JS.includes('newsHotUp: "급상승 화제"'), 'newsHotUp');
  assert.ok(RANKING_JS.includes('newsHotUp: "急上昇注目"'), 'newsHotUp ja');
  for (const sel of ['.rk-news-banner', '.rk-news-head', '.rk-news-tag', '.rk-news-title', '.rk-news-list',
    '.rk-news-item', '.rk-news-dir', '.rk-news-dir.up', '.rk-news-dir.down', '.rk-news-item.up',
    '.rk-news-item.down', '.rk-news-name', '.rk-news-num', '.rk-news-why', '.rk-news-foot',
    '.rk-news-more', '.rk-news-until', 'button.rk-news-link', 'button.rk-news-link:hover',
    'button.rk-news-link:focus-visible']) {
    assert.ok(RANKING_CSS.includes(sel), 'ranking.css :: ' + sel);
  }
  // 상승·하락 색이 서로 다르다(핑크 vs 블루슬레이트)
  const up = (RANKING_CSS.match(/\.rk-news-dir\.up\s*\{([^}]*)\}/) || [])[1] || '';
  const down = (RANKING_CSS.match(/\.rk-news-dir\.down\s*\{([^}]*)\}/) || [])[1] || '';
  assert.ok(up && down && up !== down, 'up/down colors differ');
});

/* ---------- 3관문 필터 · 정렬 · 상한 ---------- */

test('quarantineNews: 3관문(AND) ±10% — 1→2 소수 · 500,000→500,100 대형 평범 변동 · 467→524(+12.2%·+57명)는 빼고 262→366 은 통과', () => {
  assert.equal(core.NEWS_MIN.pct, 0.10, 'banner threshold ±10% (#114811)');
  assert.equal(core.isNewsWorthy({ previous: 1, current: 2, delta: 1, deltaPct: 1.0 }), false, '1→2 소수 노이즈 제외');
  assert.equal(core.isNewsWorthy({ previous: 99, current: 150, delta: 51, deltaPct: 0.515 }), false, 'prev<100 제외');
  assert.equal(core.isNewsWorthy({ previous: 50, current: 90, delta: 40, deltaPct: 0.8 }), false, '±100명 미만 제외');
  assert.equal(core.isNewsWorthy({ previous: 500000, current: 500100, delta: 100, deltaPct: 0.0002 }), false,
    '대형 계정 평범 변동(|deltaPct|<10%) 제외');
  // +12.2% 라도 +57명(<100명)이면 제외 — ニコニコ♡STARS 藤咲こはる 467→524 · 水瀬るみか 466→519
  assert.equal(core.isNewsWorthy({ previous: 467, current: 524, delta: 57, deltaPct: 0.1221 }), false, '+12.2%·+57명 제외');
  assert.equal(core.isNewsWorthy({ previous: 466, current: 519, delta: 53, deltaPct: 0.1137 }), false, '+11.4%·+53명 제외');
  assert.equal(core.isNewsWorthy({ previous: 943, current: 1040, delta: 97, deltaPct: 0.1029 }), false, '+10.3%·+97명 제외');
  assert.equal(core.isNewsWorthy({ previous: 262, current: 366, delta: 104, deltaPct: 0.3969 }), true,
    '262→366(+104, +39.7%) 통과');
  // 하락도 같은 3관문 — 1,000→700 (−30% · −300명) 통과, 1,000→950 (−5%) 제외
  assert.equal(core.isNewsWorthy({ previous: 1000, current: 700, delta: -300, deltaPct: -0.30 }), true);
  assert.equal(core.isNewsWorthy({ previous: 1000, current: 950, delta: -50, deltaPct: -0.05 }), false);
  // 경계값: prev=100 · |delta|=100 · |pct|=0.10 모두 통과 — 10% 경계 바로 아래(9.9%)는 제외
  assert.equal(core.isNewsWorthy({ previous: 100, current: 200, delta: 100, deltaPct: 1.0 }), true);
  assert.equal(core.isNewsWorthy({ previous: 500, current: 600, delta: 100, deltaPct: 0.20 }), true);
  assert.equal(core.isNewsWorthy({ previous: 1000, current: 1100, delta: 100, deltaPct: 0.10 }), true, '+10.0% 경계 통과');
  assert.equal(core.isNewsWorthy({ previous: 1000, current: 1099, delta: 99, deltaPct: 0.099 }), false, '9.9% 제외');
  assert.equal(core.isNewsWorthy({ previous: 1000, current: 900, delta: -100, deltaPct: -0.10 }), true, '-10.0% 하락 경계 통과');
});

test('quarantineNews: |deltaPct| 큰 순 → 동률이면 |delta| 큰 순 정렬 · 최대 10명 캡 + 초과 건수', () => {
  const q = (handle, previous, current) => ({ handle, previous, current, delta: current - previous, deltaPct: (current - previous) / previous });
  const doc = {
    quarantine: [
      q('b', 100, 250),    // +150% · delta 150
      q('d', 300, 400),    // +33.3% · delta 100
      q('a', 500, 800),    // +60% · delta 300
      q('c', 1000, 1300),  // +30% · delta 300
      q('t2', 500, 650),   // +30% · delta 150 (c 와 동률 → |delta| 큰 c 먼저)
      q('t1', 100, 130),   // +30% 지만 delta 30 < 100 → 탈락
      q('small', 1, 2),    // 제외
      q('big', 500000, 500100), // 제외
    ]
  };
  const news = core.quarantineNews(doc);
  assert.equal(news.total, 5);
  assert.equal(news.hidden, 0);
  assert.deepEqual(Array.from(news.shown.map((x) => x.handle)), ['b', 'a', 'd', 'c', 't2']); // |pct| 순, c·t2 동률(30%)은 |delta| 큰 c 먼저
  assert.ok(news.shown.every((x) => x.quarantined === true && x.source === 'quarantine'), 'quarantine 후보는 격리 표시');
  assert.equal(news.shown[0].handle, 'b');
  // 12건 → 상위 10건만 + hidden 2
  const many = [];
  for (let i = 1; i <= 12; i++) many.push(q('h' + i, 1000, 1000 + 300 * i)); // +30%,+60%,...,+360% → 모두 통과
  const capped = core.quarantineNews({ quarantine: many });
  assert.equal(capped.total, 12);
  assert.equal(capped.shown.length, core.NEWS_MAX);
  assert.equal(core.NEWS_MAX, 10);
  assert.equal(capped.hidden, 2);
  assert.equal(capped.shown[0].handle, 'h12');
  assert.equal(capped.shown[9].handle, 'h3');
  // 0건·없음 → 빈 목록(배너 숨김)
  assert.equal(core.quarantineNews({ quarantine: [] }).shown.length, 0);
  assert.equal(core.quarantineNews({}).shown.length, 0);
  assert.equal(core.quarantineNews({ quarantine: [q('small', 1, 2)] }).shown.length, 0);
});

test('newsItemHtml: 라벨 — 격리 항목만 「자동 보류 확인 중」, 정상 랭킹 멤버는 「급상승 화제 / 급감 확인 중」로 나뉜다', () => {
  const T = core.STR.ko;
  const heldUp = { handle: 'ic_usagi', name: 'サラ', team: 'アイコノクラズム', previous: 262, current: 383, delta: 121, deltaPct: 0.4618, reason: 'sudden_change_guard' };
  const up = core.newsItemHtml(heldUp, T);
  assert.ok(up.includes('rk-news-item up') && up.includes('data-dir="up"'), up);
  assert.ok(up.includes('rk-news-dir up') && up.includes('🔺 급증'), up);
  assert.ok(up.includes('アイコノクラズム サラ (@ic_usagi)'), up);
  // #115013 — 증감 숫자도 함께: 262 → 383 (+121 / +46.2%)
  assert.ok(up.includes('262 → 383 (+121 / +46.2%)'), up);
  assert.ok(up.includes('급증 계정 자동 보류 확인 중'), up);
  // 정상 랭킹 멤버(급상승 화제) — 「자동 보류」 금지
  const hotItem = { handle: 'mion12mi20on', name: 'みおん', team: 'himawari（船橋）', previous: 18146, current: 21105, delta: 2959, deltaPct: 2959 / 18146, source: 'members', quarantined: false };
  const hot = core.newsItemHtml(hotItem, T);
  assert.ok(hot.includes('🔺 급증') && hot.includes('급상승 화제'), hot);
  assert.ok(!hot.includes('보류') && !hot.includes('급증 계정'), hot);
  const down = core.newsItemHtml({ handle: 'x_test', name: 'テスト', team: 'チーム', previous: 1000, current: 700, delta: -300, deltaPct: -0.30, reason: 'sudden_change_guard' }, T);
  assert.ok(down.includes('rk-news-item down') && down.includes('data-dir="down"'), down);
  assert.ok(down.includes('rk-news-dir down') && down.includes('🔻 급감'), down);
  assert.ok(down.includes('1,000 → 700 (-300 / -30.0%)'), down);
  assert.ok(down.includes('급감 계정 자동 보류 확인 중'), down);
  assert.ok(!down.includes('🔺'), down);
  assert.ok(!down.includes('급증 계정'), down);
  const hotDown = core.newsItemHtml({ handle: 'x_test2', name: 'テスト2', team: 'チーム', previous: 1000, current: 850, delta: -150, deltaPct: -0.15, source: 'members', quarantined: false }, T);
  assert.ok(hotDown.includes('🔻 급감') && hotDown.includes('급감 확인 중') && !hotDown.includes('보류'), hotDown);
  const Tj = core.STR.ja;
  const upJa = core.newsItemHtml(heldUp, Tj);
  assert.ok(upJa.includes('🔺 急増') && upJa.includes('急増アカウント自動保留・確認中'), upJa);
  const hotJa = core.newsItemHtml(hotItem, Tj);
  assert.ok(hotJa.includes('急上昇注目') && !hotJa.includes('保留'), hotJa);
  const downJa = core.newsItemHtml({ handle: 'x_test', name: 'テスト', team: 'チーム', previous: 1000, current: 700, delta: -300, deltaPct: -0.3, reason: 'sudden_change_guard' }, Tj);
  assert.ok(downJa.includes('🔻 急減') && downJa.includes('急減アカウント自動保留・確認中'), downJa);
  const hotDownJa = core.newsItemHtml({ handle: 'x_test2', name: 'テスト2', team: 'チーム', previous: 1000, current: 850, delta: -150, deltaPct: -0.15, source: 'members', quarantined: false }, Tj);
  assert.ok(hotDownJa.includes('急減確認中') && !hotDownJa.includes('保留'), hotDownJa);
});

test('newsDeltaText (#115013): 증감 숫자에 +/− 부호 · 천단위 콤마 — % 와 함께 行에 병기된다', () => {
  assert.equal(core.newsDeltaText(2959), '+2,959');
  assert.equal(core.newsDeltaText(104), '+104');
  assert.equal(core.newsDeltaText(-300), '-300');
  assert.equal(core.newsDeltaText(-120576), '-120,576');
  assert.equal(core.newsDeltaText(0), '+0');
  assert.equal(core.newsDeltaText(NaN), '');
  // 하락 행 — 숫자/ % 병기
  const down = core.newsItemHtml({ handle: 'x_test2', name: 'テスト2', team: 'チーム', previous: 1000, current: 850, delta: -150, deltaPct: -0.15, source: 'members', quarantined: false }, core.STR.ko);
  assert.ok(down.includes('1,000 → 850 (-150 / -15.0%)'), down);
  // delta 필드 없이 previous/current 만 있어도 숫자를 계산해 적는다
  const noDelta = core.newsItemHtml({ handle: 'x3', name: 'テスト3', team: 'チーム', previous: 2000, current: 2500, source: 'members' }, core.STR.ko);
  assert.ok(noDelta.includes('2,000 → 2,500 (+500 / +25.0%)'), noDelta);
});

/* ---------- #114941 배너 — 실제 비교 기간 표시 ---------- */

test('comparisonRange (#114941): comparedTo → asOf 로 실제 비교 기간 — KO 12/28 → 01/03 00:40 기준 / JA 12/28〜01/03 00:40 比較', () => {
  assert.equal(core.comparisonRange(FOLLOWERS, 'ko'), '12/28 → 01/03 00:40');
  assert.equal(core.comparisonRange(FOLLOWERS, 'ja'), '12/28〜01/03 00:40');
  assert.equal(core.STR.ko.newsPeriod('12/28 → 12/31 23:55'), '12/28 → 12/31 23:55 기준');
  assert.equal(core.STR.ja.newsPeriod('12/28〜12/31 23:55'), '12/28〜12/31 23:55 比較');
  // 통째로 조립
  assert.equal(core.STR.ko.newsPeriod(core.comparisonRange(FOLLOWERS, 'ko')), '12/28 → 01/03 00:40 기준');
  assert.equal(core.STR.ja.newsPeriod(core.comparisonRange(FOLLOWERS, 'ja')), '12/28〜01/03 00:40 比較');
  // 비교 기준일이 없으면 빈 문자열(지어내지 않는다)
  assert.equal(core.comparisonRange({ checkedAt: '2026-12-30' }, 'ko'), '');
  // checkedAtLabel 이 없으면 checkedAtLatest(ISO) 로
  assert.equal(core.comparisonRange({ comparedTo: '2026-12-28', checkedAtLatest: '2026-12-30T00:06:39+09:00' }, 'ko'), '12/28 → 12/30 00:06');
  // 배너 마크업·스타일·JS 배선
  for (const needle of ['rk-news-period', 'newsPeriod', 'comparisonRange']) {
    assert.ok(RANKING_JS.includes(needle) || RANKING_HTML.includes(needle), needle);
  }
  for (const sel of ['.rk-news-period', 'html[data-lang="ja"] .rk-news-period']) {
    assert.ok(RANKING_CSS.includes(sel), 'ranking.css :: ' + sel);
  }
  assert.ok(/id="rk-news-period"[^>]*hidden/.test(RANKING_HTML), 'period hidden by default');
});

test('newsValidUntil: checkedAt 기준 7일 뒤가 표시 기한(다음 업데이트까지)', () => {
  const doc = { checkedAt: '2026-12-30', checkedAtLatest: '2026-12-30T00:06:39+09:00' };
  const until = core.newsValidUntil(doc);
  assert.equal(until, Date.parse('2026-12-30T00:06:39+09:00') + 7 * 24 * 60 * 60 * 1000);
  assert.equal(new Date(until).toISOString(), '2027-01-05T15:06:39.000Z'); // = 2027-01-06 00:06:39 JST
  assert.equal(core.newsValidUntil({ checkedAt: '2026-12-30' }) !== null, true);
  assert.equal(core.newsValidUntil({}), null);
});

/* ---------- 라이브 데이터 ---------- */

test('라이브 데이터: 배너 6명 — 격리 サラ(+46.2%) + 정상 랭킹 급상승 5명(±10% 표시 기준, 랭킹 자동 보류 기준은 그대로)', () => {
  const news = core.quarantineNews(FOLLOWERS);
  assert.equal(news.total, 6);
  assert.equal(news.hidden, 0);
  assert.equal(news.shown.length, 6);
  assert.deepEqual(Array.from(news.shown.map((x) => x.handle)),
    ['ic_usagi', 'mion12mi20on', 'jyapon_sara', 'nina_ttc', 'mo_sumiresmile', 'mai__ttc']);
  const [sara, mion, seirei, niina, sumire, mai] = news.shown;
  // ① 격리(quarantine) — アイコノクラズム サラ 262→366 (+39.7%)
  assert.equal(sara.handle, 'ic_usagi');
  assert.equal(sara.previous, 262);
  assert.equal(sara.current, 383);
  assert.equal(sara.delta, 121);
  assert.equal(sara.deltaPct, 0.4618);
  assert.equal(sara.reason, 'sudden_change_guard');
  assert.equal(sara.team, 'アイコノクラズム');
  assert.equal(sara.name, 'サラ');
  assert.equal(sara.quarantined, true);
  assert.equal(sara.source, 'quarantine');
  // ②~⑥ 정상 랭킹(members) 급상승 5명
  const rows = [
    [mion, 'himawari（船橋）', 'みおん', 18146, 21105, 2959, '+16.3%'],
    [seirei, 'SUPER JYAPON', '星泉咲麗', 1177, 1337, 160, '+13.6%'],
    [niina, 'tune time capsule', '西谷にいな', 1400, 1550, 150, '+10.7%'],
    [sumire, '100-YOKAI', 'SUMIRE', 5596, 6194, 598, '+10.7%'],
    [mai, 'tune time capsule', '佐野まい', 1509, 1670, 161, '+10.7%'],
  ];
  for (const [it, team, name, prev, cur, delta, pctText] of rows) {
    assert.equal(it.team, team, it.handle + ' team');
    assert.equal(it.name, name, it.handle + ' name');
    assert.equal(it.previous, prev, it.handle + ' prev');
    assert.equal(it.current, cur, it.handle + ' cur');
    assert.equal(it.delta, delta, it.handle + ' delta');
    assert.ok(Math.abs(it.deltaPct - delta / prev) < 1e-9, it.handle + ' pct');
    assert.ok(Math.abs(it.deltaPct) >= 0.10 && Math.abs(it.delta) >= 100 && it.previous >= 100, it.handle + ' threshold');
    assert.equal(it.quarantined, false, it.handle + ' not quarantined');
    assert.equal(it.source, 'members', it.handle + ' source');
    const h = core.newsItemHtml(it, core.STR.ko);
    assert.ok(h.includes(team + ' ' + name + ' (@' + it.handle + ')'), h);
    // #115013 — 증감 숫자 / % 병기 (천단위 콤마)
    assert.ok(h.includes(core.exactNumber(prev) + ' → ' + core.exactNumber(cur) + ' (+' + core.exactNumber(delta) + ' / ' + pctText + ')'), h);
    assert.ok(h.includes('급상승 화제') && !h.includes('보류'), h);
  }
  // ±10% 라도 변동 100명 미만(藤咲こはる +57 · 水瀬るみか +53 · みつば +16 · 櫻井あかね +97)은 빠진다
  const shownHandles = Array.from(news.shown.map((x) => x.handle));
  for (const h of ['huzisaki_koharu', 'rumika_minase', 'luvhz_mitsuba', 'akane_imew']) assert.ok(!shownHandles.includes(h), h);
  // 랭킹 자동 보류(quarantine) 기준은 그대로 — 격리는 サラ 1건뿐이고, 정상 급상승 5명은 랭킹 members 에 그대로 남아 있다
  assert.equal(FOLLOWERS.quarantine.length, 1);
  assert.equal(FOLLOWERS.quarantine[0].handle, 'ic_usagi');
  const inRanking = new Set(FOLLOWERS.members.map((m) => m.handle));
  for (const h of ['mion12mi20on', 'jyapon_sara', 'nina_ttc', 'mo_sumiresmile', 'mai__ttc']) assert.ok(inRanking.has(h), 'ranking keeps ' + h);
  assert.ok(!inRanking.has('ic_usagi'), 'quarantined サラ stays out of ranking');
  // 라벨 분리 — サラ만 자동 보류 라벨
  const htmlSara = core.newsItemHtml(sara, core.STR.ko);
  assert.ok(htmlSara.includes('アイコノクラズム サラ (@ic_usagi)') && htmlSara.includes('262 → 383 (+121 / +46.2%)'), htmlSara);
  assert.ok(htmlSara.includes('급증 계정 자동 보류 확인 중'), htmlSara);
  const htmlMion = core.newsItemHtml(mion, core.STR.ko);
  assert.ok(htmlMion.includes('himawari（船橋） みおん (@mion12mi20on)') && htmlMion.includes('18,146 → 21,105 (+2,959 / +16.3%)'), htmlMion);
  // 중복 handle 없음
  assert.equal(new Set(shownHandles).size, shownHandles.length);
});

/* ---------- #114452 tier 필터 등락 모순 ---------- */

test('tier 필터 탭: 같은 tier 안 순위 등락(tierRankDelta)을 쓰고 — 지하/메이저 1위에 ▼가 붙지 않는다', () => {
  const members = FOLLOWERS.members;
  const teams = FOLLOWERS.teams;
  // 전체 탭: 기존 rankDelta (佐々木舞香 1위 · rankDelta 0)
  core.setTier('all');
  assert.equal(core.tierScopedItem(members[0]), null);
  const top = members[0];
  assert.equal(top.name, '佐々木舞香')
  assert.equal(top.tier, 'major');
  assert.equal(top.rankDelta, 0);
  // 메이저 탭: 1위 = 佐々木舞香 · tierRank 1 · tierRankDelta 0 → ▼ 없음
  core.setTier('major');
  const majorTop = members.filter((m) => m.tier === 'major').sort((a, b) => a.rank - b.rank)[0];
  assert.equal(majorTop.name, '佐々木舞香');
  assert.equal(core.tierScopedItem(majorTop).rankDelta, 0);
  assert.ok(!core.rankPosHtml(1, majorTop).includes('rank-delta down'), core.rankPosHtml(1, majorTop));
  // 지하 탭: 1위 = ちとせよしの(전체 4위 · 전체 기준 rankDelta 0) · tierRank 1 · tierRankDelta 0
  core.setTier('underground');
  const ugTop = members.filter((m) => m.tier === 'underground').sort((a, b) => a.rank - b.rank)[0];
  assert.equal(ugTop.name, 'ちとせよしの');
  assert.equal(ugTop.tierRank, 1);
  assert.equal(ugTop.tierRankDelta, 0);
  assert.equal(core.tierScopedItem(ugTop).rankDelta, 0);
  const ugHtml = core.rankPosHtml(1, ugTop);
  assert.ok(!ugHtml.includes('rank-delta down'), ugHtml);
  // 모든 tier 1위(멤버·팀)에 ▼가 없다
  for (const tier of ['major', 'underground']) {
    const mt = members.filter((m) => m.tier === tier).sort((a, b) => a.rank - b.rank)[0];
    const tt = teams.filter((t) => t.tier === tier).sort((a, b) => a.rank - b.rank)[0];
    assert.equal(mt.tierRank, 1, mt.name);
    assert.equal(tt.tierRank, 1, tt.name);
    assert.ok(!(mt.tierRankDelta < 0), mt.name + ' delta ' + mt.tierRankDelta);
    assert.ok(!(tt.tierRankDelta < 0), tt.name + ' delta ' + tt.tierRankDelta);
    core.setTier(tier);
    assert.ok(!core.rankPosHtml(1, mt).includes('rank-delta down'), mt.name);
    assert.ok(!core.rankPosHtml(1, tt).includes('rank-delta down'), tt.name);
  }
});

test('라이브 데이터: tierRankDelta 는 2026-12-28 스냅샷에서 같은 tier 안 순위를 다시 매긴 값과 모든 레코드에서 일치한다', () => {
  // 2026-12-28 스냅샷에는 tier 가 없다 — 그 주 문서 기준 tier 복원용으로 현재 문서의 tier(동일 팀 tier 는 불변) +
  // 아래 예외(그 주 랭킹에 있던 뒤 졸업/제외 멤버)를 쓴다. 검증 목적의 독립 계산.
  const prevTierOf = {};
  for (const m of FOLLOWERS.members) prevTierOf[m.handle] = m.tier;
  for (const t of FOLLOWERS.teams) prevTierOf['team:' + t.teamKey] = t.tier;
  Object.assign(prevTierOf, {
    // 2026-12-28 스냅샷 시점에는 있었지만 그 뒤 졸업·제외된 멤버(그 주 문서 기준 tier)
    '13mizuki_5': 'underground', nino_honmono: 'major',
    suganami_mirei: 'major', uta__0624: 'underground', ufk_yeshappy: 'underground',
    jiemei_tsumugi: 'underground', bavorock0223: 'underground', ikuro9: 'underground', yamaga_jr_gong: 'underground',
    arisa_rabbitbit: 'underground', sugoigasuto: 'underground', kousukeusemusic: 'underground', boasenpai: 'underground',
    mby_ruru_: 'underground', momose_sena: 'underground', tsi_999: 'underground', livreal_fuyumu: 'underground',
    more_mio_m: 'underground', buchi_sugoi_usa: 'underground', mby_mei: 'underground', mint_icenuts: 'underground',
    yokoyama_hiyori: 'underground', asagiri_s2: 'underground', ic_usagi: 'underground', lilia_hns: 'underground',
    melnoir_nana: 'underground',
  });
  for (const k of ['朝練ガールズ', 'すごいバンド名にしたかった', '哲誠']) prevTierOf['team:' + k] = 'underground';

  const prevMemberTierRank = {};
  const counters = { major: 0, underground: 0 };
  for (const [h, rec] of Object.entries(SNAPSHOT_1228.members).sort((a, b) => a[1].rank - b[1].rank)) {
    const t = prevTierOf[h];
    if (t !== 'major' && t !== 'underground') continue;
    counters[t] += 1;
    prevMemberTierRank[h] = counters[t];
  }
  const prevTeamTierRank = {};
  const tcounters = { major: 0, underground: 0 };
  for (const [k, rec] of Object.entries(SNAPSHOT_1228.teams).sort((a, b) => a[1].rank - b[1].rank)) {
    const t = prevTierOf['team:' + k];
    if (t !== 'major' && t !== 'underground') continue;
    tcounters[t] += 1;
    prevTeamTierRank[k] = tcounters[t];
  }
  let checkedM = 0;
  for (const m of FOLLOWERS.members) {
    assert.ok(Number.isInteger(m.tierRank), m.name);
    const prev = prevMemberTierRank[m.handle];
    if (prev === undefined) {
      // 이전 스냅샷에 없던 멤버 → NEW 이고 tierRankDelta 없음
      assert.equal(m.isNew, true, m.handle);
      assert.equal(m.tierRankDelta, null, m.handle);
    } else {
      assert.equal(m.tierRankDelta, prev - m.tierRank, m.handle);
      checkedM += 1;
    }
  }
  let checkedT = 0;
  for (const t of FOLLOWERS.teams) {
    assert.ok(Number.isInteger(t.tierRank), t.name);
    const prev = prevTeamTierRank[t.teamKey];
    if (prev === undefined) {
      assert.equal(t.isNew, true, t.teamKey);
      assert.equal(t.tierRankDelta, null, t.teamKey);
    } else {
      assert.equal(t.tierRankDelta, prev - t.tierRank, t.teamKey);
      checkedT += 1;
    }
  }
  assert.ok(checkedM > 6000 && checkedT > 1200, `checked ${checkedM} / ${checkedT}`);
  // 지하 1위 ちとせよしの · 지하 1위 팀 ZOCX 는 tierRankDelta 0 (전체 기준으로는 rankDelta 0 / 팀 -1 이 아님)
  const zocx = FOLLOWERS.teams.find((t) => t.name === 'ZOCX');
  assert.equal(zocx.tier, 'underground');
  assert.equal(zocx.tierRank, 1);
  assert.equal(zocx.tierRankDelta, 0);
  const amatsume = FOLLOWERS.teams.find((t) => t.name === 'あまいものつめあわせ');
  assert.equal(amatsume.tierRank, 2);
  assert.equal(amatsume.tierRankDelta, 0); // 2026-12-28 스냅샷에서도 지하 2위(전체 11위 → 13위 → 지금 12위) 였다
});

/* ---------- #114765·#114768·#114770 급변 배너 행 → 팀 프로필 모달 / #114811 ±10% 선정 기준 1줄 ---------- */

/* 클릭 위임 핸들러를 잡기 위해 document.addEventListener 를 기록하는 래퍼. */
function loadRankingWithClick(teamCard, openFn) {
  const listeners = {};
  const doc = {
    readyState: 'complete',
    title: '',
    documentElement: { getAttribute() { return null; }, setAttribute() {} },
    getElementById() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); }
  };
  const ctx = {
    document: doc,
    fetch: () => Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) }),
    navigator: { language: 'ko' },
    location: { search: '', href: '' },
    setTimeout, clearTimeout, console
  };
  ctx.window = ctx;
  ctx.window.OshisteLang = { detect: () => 'ko', save: () => true };
  if (teamCard) ctx.window.OshisteTeamCard = teamCard;
  if (openFn) ctx.window.open = openFn;
  vm.createContext(ctx);
  vm.runInContext(RANKING_JS, ctx);
  assert.ok(listeners.click && listeners.click.length >= 1, 'delegated click listener registered');
  return { ctx, click: (ev) => listeners.click.forEach((fn) => fn(ev)) };
}

function fakeBannerButton(team, xFallback) {
  const node = {
    closest(sel) {
      if (sel === 'a.rank-handle') return null;
      if (sel === '[data-team-card]') return node;
      return null;
    },
    getAttribute(name) {
      if (name === 'data-team-card') return team;
      if (name === 'data-x-fallback') return xFallback || null;
      return null;
    }
  };
  return node;
}

test('급변 배너 행 클릭 → 랭킹 행과 같은 팀 카드 모달(OshisteTeamCard.open)을 같은 페이지에서 연다', () => {
  const calls = [];
  const teamCard = { open(name, trigger) { calls.push({ name, trigger }); } };
  const { click } = loadRankingWithClick(teamCard);
  const node = fakeBannerButton('アイコノクラズム', 'https://x.com/ic_usagi');
  // 버튼 안쪽 span 을 눌렀을 때 — closest('[data-team-card]') 가 버튼을 찾는다
  const childSpan = { closest: (sel) => node.closest(sel) };
  let prevented = 0;
  click({ target: childSpan, preventDefault() { prevented += 1; } });
  assert.equal(calls.length, 1, 'open called once');
  assert.equal(calls[0].name, 'アイコノクラズム', 'opens アイコノクラズム team profile modal');
  assert.equal(calls[0].trigger, node, 'trigger is the banner button (focus returns here)');
  assert.equal(prevented, 1, 'default prevented');
  // 𝕏 @handle 링크(a.rank-handle) 클릭은 기존대로 X 로 이동 — 모달을 열지 않는다
  const handleLink = { closest: (sel) => (sel === 'a.rank-handle' ? {} : null) };
  click({ target: handleLink, preventDefault() { prevented += 1; } });
  assert.equal(calls.length, 1);
  assert.equal(prevented, 1);
});

test('급변 배너 행 예외 폴백: 팀 카드 스크립트가 없으면 data-x-fallback → @handle X 프로필', () => {
  const opened = [];
  const { click } = loadRankingWithClick(null, (url) => { opened.push(url); });
  const node = fakeBannerButton('アイコノクラズム', 'https://x.com/ic_usagi');
  let prevented = 0;
  click({ target: node, preventDefault() { prevented += 1; } });
  assert.deepEqual(opened, ['https://x.com/ic_usagi']);
  assert.equal(prevented, 1);
  // 폴백 URL 도 team 도 없는 노드 — 아무 일도 하지 않는다
  click({ target: fakeBannerButton('', null), preventDefault() { prevented += 1; } });
  assert.equal(opened.length, 1);
  assert.equal(prevented, 1);
});

test('급변 배너 행 마크업: 팀이 있으면 <button data-team-card> 모달 · idol-stay 링크 없음 · aria-label KO/JA · 아이콘 › · 팀이 없을 때만 X 링크/비클릭', () => {
  const item = FOLLOWERS.quarantine[0]; // アイコノクラズム サラ (@ic_usagi)
  assert.equal(item.team, 'アイコノクラズム');
  const ko = core.newsItemHtml(item, core.STR.ko, 'ko');
  assert.ok(ko.includes('<button type="button" class="rk-news-link rk-news-team" data-team-card="アイコノクラズム"'), ko);
  assert.ok(ko.includes('data-x-fallback="https://x.com/ic_usagi"'), ko);
  assert.ok(ko.includes('aria-haspopup="dialog" aria-label="アイコノクラズム 팀 프로필 보기"'), ko);
  assert.ok(ko.includes('rk-news-go') && ko.includes('›'), ko);
  assert.ok(ko.includes('アイコノクラズム サラ (@ic_usagi)'), ko);
  assert.ok(!ko.includes('idol-stay.html'), 'no idol-stay navigation from banner');
  assert.ok(!ko.includes('<a '), 'team banner row is a button, not an anchor');
  assert.ok(!ko.includes('↗'), 'team row uses › not ↗');
  const ja = core.newsItemHtml(item, core.STR.ja, 'ja');
  assert.ok(ja.includes('aria-label="アイコノクラズム チームプロフィールを見る"'), ja);
  assert.ok(ja.includes('›') && !ja.includes('関連公演'), ja);
  // 정상 랭킹 멤버 행도 같은 팀 모달 버튼(팀명이 data-team-card) — 팀이 없는 항목만 @handle X 프로필 링크
  const mion = core.quarantineNews(FOLLOWERS).shown[1];
  const mionHtml = core.newsItemHtml(mion, core.STR.ko, 'ko');
  assert.ok(mionHtml.includes('data-team-card="himawari（船橋）"'), mionHtml);
  assert.ok(mionHtml.includes('aria-label="himawari（船橋） 팀 프로필 보기"'), mionHtml);
  assert.ok(mionHtml.includes('급상승 화제'), mionHtml);
  const noTeam = { ...item, team: '', teamKey: '' };
  const xOnly = core.newsItemHtml(noTeam, core.STR.ko, 'ko');
  assert.ok(xOnly.includes('<a class="rk-news-link" href="https://x.com/' + item.handle + '"'), xOnly);
  assert.ok(xOnly.includes('target="_blank" rel="noopener noreferrer"'), xOnly);
  assert.ok(xOnly.includes('↗'), xOnly);
  // 팀·핸들 둘 다 없으면 비클릭 폴백
  const neither = { ...item, team: '', teamKey: '', handle: '' };
  const plain = core.newsItemHtml(neither, core.STR.ko, 'ko');
  assert.ok(!plain.includes('<a ') && !plain.includes('<button'), plain);
  assert.ok(plain.includes('rk-news-plain'), plain);
  // 링크·버튼 스타일 — 클릭 가능·호버·포커스 피드백
  for (const sel of ['.rk-news-link', 'a.rk-news-link', 'button.rk-news-link', 'button.rk-news-link:hover',
    'button.rk-news-link:focus-visible', '.rk-news-go', 'cursor: pointer']) {
    assert.ok(RANKING_CSS.includes(sel), 'ranking.css :: ' + sel);
  }
});

test('급변 배너 클릭 대상 アイコノクラズム 은 팀 프로필 DB(idol_teams.json)에 있다 — 推し登録·멤버 얼굴·X·다른 공연 보기', () => {
  // 2027-01-01 자정 롤오버로 이벤트가 없어 idol_teams.json 에서 빠진 팀은 프로필 원본 DB(idol_team_profiles.json)로 확인한다(급변 보류 サラ 의 팀).
  const team = TEAMS.teams.find((t) => t.name === 'アイコノクラズム') || PROFILES.teams.find((t) => t.name === 'アイコノクラズム');
  assert.ok(team, 'アイコノクラズム team in idol_teams.json or profiles');
  assert.ok(Array.isArray(team.memberProfiles) && team.memberProfiles.length >= 4, 'member profiles');
  const sara = team.memberProfiles.find((m) => m.name === 'サラ');
  assert.ok(sara && sara.photo && sara.xUrl === 'https://x.com/ic_usagi', 'サラ member profile with photo + X');
  assert.ok(typeof team.bioJa === 'string' && team.bioJa.length > 10, 'bio');
  assert.ok(team.links && /^https:\/\/x\.com\//.test(team.links.x), 'official X');
  // 팀 카드 모달이 같은 함수로 열린다 — 推し登録 · このチームの他の公演を見る 문구가 team-card.js 에 있다
  const TEAM_CARD = read('assets/team-card.js');
  for (const needle of ['推し登録', 'このチームの他の公演を見る', 'window.OshisteTeamCard = {', 'open: openTeamCard']) {
    assert.ok(TEAM_CARD.includes(needle), 'team-card.js :: ' + needle);
  }
  // 랭킹.html 은 team-card.js(모달) 다음에 ranking.js 를 싣는다 — [data-team-card] 핸들러는 같은 파일에서 위임
  const tcIdx = RANKING_HTML.indexOf('assets/team-card.js?v=');
  const rkIdx = RANKING_HTML.indexOf('assets/ranking.js?v=');
  assert.ok(tcIdx > 0 && rkIdx > tcIdx, 'team-card.js before ranking.js');
});

test('급변 배너 선정 기준 1줄: KO/JA 문구(±10%)가 ranking.html 에 있고 스타일이 있다', () => {
  const koline = '기준: 이전 100명 이상 · 변동 ±100명 이상 · ±10% 이상 (상위 10명)';
  const jaline = '基準: 前回100人以上・増減±100人以上・±10%以上（上位10名）';
  assert.ok(RANKING_HTML.includes('class="rk-news-criteria"'), 'criteria element');
  assert.ok(RANKING_HTML.includes('data-ko="' + koline + '"'), 'KO data-ko');
  assert.ok(RANKING_HTML.includes('data-ja="' + jaline + '"'), 'JA data-ja');
  assert.ok(RANKING_HTML.includes('>' + koline + '<'), 'KO text');
  // 배너 안(리스트 아래·foot 위)에 위치
  const banner = RANKING_HTML.indexOf('id="rk-news-banner"');
  const crit = RANKING_HTML.indexOf('class="rk-news-criteria"');
  assert.ok(banner > 0 && crit > banner && crit < RANKING_HTML.indexOf('<header class="hero">'), 'criteria inside banner');
  assert.ok(crit > RANKING_HTML.indexOf('id="rk-news-list"'), 'criteria below list');
  for (const sel of ['.rk-news-criteria', 'html[data-lang="ja"] .rk-news-criteria']) {
    assert.ok(RANKING_CSS.includes(sel), 'ranking.css :: ' + sel);
  }
});
