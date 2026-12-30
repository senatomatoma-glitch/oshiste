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
const FOLLOWERS = JSON.parse(read('data/idol_member_followers.json'));
const SNAPSHOT_1228 = JSON.parse(read('data/follower_snapshots/2026-12-28.json'));

/*
 * 📰 ranking.html 최상단 급변 뉴스 배너 (2026-12-30 세나님 지시 #114296·#114310·#114322·#114380·#114399)
 *  - data/idol_member_followers.json 의 quarantine 를 JS 가 읽어 그린다(하드코딩 금지 · 0건/기간 만료면 자동 숨김).
 *  - 3관문(AND): prev >= 100 · |delta| >= 100 · |deltaPct| >= 20%  (소수·대형 계정의 평범한 변동 차단)
 *  - 정렬: |deltaPct| 큰 순 → 동률이면 |delta| 큰 순 · 최대 10명(초과 시 외 N명 / ほかN名)
 *  - 상승 🔺 급증 / 하락 🔻 급감 색 구분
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
    'data-ko="📰 급변 확인 중" data-ja="📰 急変動確認中"',
    'data-ko="다음 주 업데이트까지 · 급변 계정 자동 보류" data-ja="次回更新まで・急変動アカウントは一時保留"']) {
    assert.ok(RANKING_HTML.includes(needle), 'ranking.html :: ' + needle);
  }
  // 배너는 기본 hidden(서버 렌더 시 자리만 두고 JS 가 채운다) — 데이터 0건이면 이대로 숨김 유지
  const tag = RANKING_HTML.slice(bannerIdx - 120, bannerIdx + 200);
  assert.ok(/hidden\b/.test(tag), 'hidden attribute on banner');
});

test('ranking.js/css: 뉴스 배너 문자열·규칙·3관문 상수·방향 색 구분이 있다', () => {
  for (const needle of ['quarantineNews', 'isNewsWorthy', 'newsValidUntil', 'renderNewsBanner', 'newsItemHtml',
    'NEWS_MAX = 10', 'NEWS_MIN_PREV = 100', 'NEWS_MIN_DELTA = 100', 'NEWS_MIN_PCT = 0.20', 'NEWS_VALID_MS',
    'newsWhyUp', 'newsWhyDown', 'newsUp', 'newsDown', 'newsMore', 'newsUntil', 'rk-news-banner', 'rk-news-item', 'data-dir',
    'readonly', 'tierScopedItem', 'tierRankDelta']) {
    if (needle === 'readonly') continue;
    assert.ok(RANKING_JS.includes(needle), 'ranking.js :: ' + needle);
  }
  for (const needle of ['🔺 급증', '🔻 급감', '외 " + n + "명', '🔺 急増', '🔻 急減', 'ほか" + n + "名',
    '급증 계정 자동 보류 확인 중', '급감 계정 자동 보류 확인 중', '急増のため一時保留・確認中', '急減のため一時保留・確認中']) {
    assert.ok(RANKING_JS.includes(needle), 'ranking.js text :: ' + needle);
  }
  for (const sel of ['.rk-news-banner', '.rk-news-head', '.rk-news-tag', '.rk-news-title', '.rk-news-list',
    '.rk-news-item', '.rk-news-dir', '.rk-news-dir.up', '.rk-news-dir.down', '.rk-news-item.up',
    '.rk-news-item.down', '.rk-news-name', '.rk-news-num', '.rk-news-why', '.rk-news-foot',
    '.rk-news-more', '.rk-news-until']) {
    assert.ok(RANKING_CSS.includes(sel), 'ranking.css :: ' + sel);
  }
  // 상승·하락 색이 서로 다르다(핑크 vs 블루슬레이트)
  const up = (RANKING_CSS.match(/\.rk-news-dir\.up\s*\{([^}]*)\}/) || [])[1] || '';
  const down = (RANKING_CSS.match(/\.rk-news-dir\.down\s*\{([^}]*)\}/) || [])[1] || '';
  assert.ok(up && down && up !== down, 'up/down colors differ');
});

/* ---------- 3관문 필터 · 정렬 · 상한 ---------- */

test('quarantineNews: 3관문(AND) — 1→2 소수 노이즈 · 500,000→500,100 대형 평범 변동은 빼고 262→366 은 통과', () => {
  assert.equal(core.isNewsWorthy({ previous: 1, current: 2, delta: 1, deltaPct: 1.0 }), false, '1→2 소수 노이즈 제외');
  assert.equal(core.isNewsWorthy({ previous: 99, current: 150, delta: 51, deltaPct: 0.515 }), false, 'prev<100 제외');
  assert.equal(core.isNewsWorthy({ previous: 50, current: 90, delta: 40, deltaPct: 0.8 }), false, '±100명 미만 제외');
  assert.equal(core.isNewsWorthy({ previous: 500000, current: 500100, delta: 100, deltaPct: 0.0002 }), false,
    '대형 계정 평범 변동(|deltaPct|<20%) 제외');
  assert.equal(core.isNewsWorthy({ previous: 262, current: 366, delta: 104, deltaPct: 0.3969 }), true,
    '262→366(+104, +39.7%) 통과');
  // 하락도 같은 3관문 — 1,000→700 (−30% · −300명) 통과, 1,000→950 (−5%) 제외
  assert.equal(core.isNewsWorthy({ previous: 1000, current: 700, delta: -300, deltaPct: -0.30 }), true);
  assert.equal(core.isNewsWorthy({ previous: 1000, current: 950, delta: -50, deltaPct: -0.05 }), false);
  // 경계값: prev=100 · |delta|=100 · |pct|=0.20 모두 통과
  assert.equal(core.isNewsWorthy({ previous: 100, current: 200, delta: 100, deltaPct: 1.0 }), true);
  assert.equal(core.isNewsWorthy({ previous: 500, current: 600, delta: 100, deltaPct: 0.20 }), true);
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
  assert.deepEqual(news.shown.map((x) => x.handle), ['b', 'a', 'd', 'c', 't2']); // |pct| 순, c·t2 동률(30%)은 |delta| 큰 c 먼저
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

test('newsItemHtml: 상승은 🔺 급증(up), 하락은 🔻 급감(down) 으로 색·라벨을 구분한다', () => {
  const T = core.STR.ko;
  const up = core.newsItemHtml({ handle: 'ic_usagi', name: 'サラ', team: 'アイコノクラズム', previous: 262, current: 366, delta: 104, deltaPct: 0.3969 }, T);
  assert.ok(up.includes('rk-news-item up') && up.includes('data-dir="up"'), up);
  assert.ok(up.includes('rk-news-dir up') && up.includes('🔺 급증'), up);
  assert.ok(up.includes('アイコノクラズム サラ (@ic_usagi)'), up);
  assert.ok(up.includes('262 → 366 (+39.7%)'), up);
  assert.ok(up.includes('급증 계정 자동 보류 확인 중'), up);
  const down = core.newsItemHtml({ handle: 'x_test', name: 'テスト', team: 'チーム', previous: 1000, current: 700, delta: -300, deltaPct: -0.30 }, T);
  assert.ok(down.includes('rk-news-item down') && down.includes('data-dir="down"'), down);
  assert.ok(down.includes('rk-news-dir down') && down.includes('🔻 급감'), down);
  assert.ok(down.includes('1,000 → 700 (-30.0%)'), down);
  assert.ok(down.includes('급감 계정 자동 보류 확인 중'), down);
  assert.ok(!down.includes('🔺'), down);
  assert.ok(!down.includes('급증 계정'), down);
  const Tj = core.STR.ja;
  const upJa = core.newsItemHtml({ handle: 'ic_usagi', name: 'サラ', team: 'アイコノクラズム', previous: 262, current: 366, delta: 104, deltaPct: 0.3969 }, Tj);
  assert.ok(upJa.includes('🔺 急増') && upJa.includes('急増のため一時保留・確認中'), upJa);
  const downJa = core.newsItemHtml({ handle: 'x_test', name: 'テスト', previous: 1000, current: 700, delta: -300, deltaPct: -0.3 }, Tj);
  assert.ok(downJa.includes('🔻 急減'), downJa);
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

test('라이브 데이터: quarantine 1건(アイコノクラズム サラ 262→366)이 배너에 그대로 잡힌다', () => {
  const news = core.quarantineNews(FOLLOWERS);
  assert.equal(news.total, 1);
  assert.equal(news.hidden, 0);
  const item = news.shown[0];
  assert.equal(item.handle, 'ic_usagi');
  assert.equal(item.previous, 262);
  assert.equal(item.current, 366);
  assert.equal(item.delta, 104);
  assert.equal(item.deltaPct, 0.3969);
  assert.equal(item.reason, 'sudden_change_guard');
  assert.equal(item.team, 'アイコノクラズム');
  assert.equal(item.name, 'サラ');
  const html = core.newsItemHtml(item, core.STR.ko);
  assert.ok(html.includes('アイコノクラズム サラ (@ic_usagi)') && html.includes('262 → 366 (+39.7%)'), html);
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

/* ---------- #114553 급변 배너 행 → 관련 공연 링크 / #114601 선정 기준 1줄 ---------- */

test('급변 배너 행: 팀 공연 필터 링크(idol-stay.html?team=팀명) · JA 는 &lang=ja · 없으면 X/비클릭 폴백', () => {
  const item = FOLLOWERS.quarantine[0]; // アイコノクラズム サラ (@ic_usagi)
  assert.equal(item.team, 'アイコノクラズム');
  const teamHref = 'idol-stay.html?team=' + encodeURIComponent(item.team);
  const ko = core.newsItemHtml(item, core.STR.ko, 'ko');
  assert.ok(ko.includes('<a class="rk-news-link" href="' + teamHref + '">'), ko);
  assert.ok(ko.includes('rk-news-go') && ko.includes('↗'), ko);
  assert.ok(ko.includes('アイコノクラズム サラ (@ic_usagi)'), ko);
  assert.ok(!ko.includes('target="_blank"'), 'internal team link stays in same tab');
  const ja = core.newsItemHtml(item, core.STR.ja, 'ja');
  assert.ok(ja.includes('href="' + teamHref + '&amp;lang=ja"'), ja);
  assert.ok(ja.includes('関連公演を見る'), ja);
  // 팀 키가 없으면 @handle X 프로필 링크
  const noTeam = { ...item, team: '', teamKey: '' };
  const xOnly = core.newsItemHtml(noTeam, core.STR.ko, 'ko');
  assert.ok(xOnly.includes('<a class="rk-news-link" href="https://x.com/' + item.handle + '"'), xOnly);
  assert.ok(xOnly.includes('target="_blank" rel="noopener noreferrer"'), xOnly);
  // 팀·핸들 둘 다 없으면 비클릭 폴백
  const neither = { ...item, team: '', teamKey: '', handle: '' };
  const plain = core.newsItemHtml(neither, core.STR.ko, 'ko');
  assert.ok(!plain.includes('<a '), plain);
  assert.ok(plain.includes('rk-news-plain'), plain);
  // 링크 스타일 — 클릭 가능·호버 피드백
  for (const sel of ['.rk-news-link', 'a.rk-news-link', 'a.rk-news-link:hover', '.rk-news-go', 'cursor: pointer']) {
    assert.ok(RANKING_CSS.includes(sel), 'ranking.css :: ' + sel);
  }
});

test('급변 배너 선정 기준 1줄: KO/JA 문구가 ranking.html 에 있고 스타일이 있다', () => {
  const koline = '기준: 이전 100명 이상 · 변동 ±100명 이상 · ±20% 이상 (상위 10명)';
  const jaline = '基準: 前回100人以上・増減±100人以上・±20%以上（上位10名）';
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
