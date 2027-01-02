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
const SNAP_1228 = JSON.parse(read('data/follower_snapshots/2026-12-28.json'));

/*
 * 📅 오시스테 랭킹 — 증감 기간 탭 (주 / 월 / 분기 / 반년 / 연도)
 *  2026-12-30 세나님 확정 #114489·#114494
 *  - 기본 선택: 주(7일) — 기존 comparedTo(가장 가까운 과거 스냅샷 = 2026-12-28) 그대로.
 *  - 월(30)·분기(90)·반년(180)·연도(365) — 「오늘 - 기간일」 이전 스냅샷 중 가장 최근 것을 골라
 *    data/follower_snapshots/<날짜>.json 을 동적으로 읽어 followersDelta · rankDelta · tierRankDelta 를 재계산.
 *  - 아직 그 기간 스냅샷이 없으면(현재 월/분기/반년/연도) 숫자를 지어내지 않고
 *    「데이터 축적 중 · 집계 시작: 2026-12-28 (약 YYYY-MM부터 표시 예정)」 안내만 보여 준다.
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
const PERIOD_KEYS = ['week', 'month', 'quarter', 'half', 'year'];

function cssRule(selector) {
  const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const m = RANKING_CSS.match(new RegExp(esc + '\\s*\\{([^}]*)\\}'));
  assert.ok(m, 'css rule ' + selector);
  return m[1];
}

/* ---------- 정적 마크업 · 스타일 ---------- */

test('ranking.html: 주/월/분기/반년/연도 기간 탭 5개 · KO/JA 라벨 · 주 기본 선택', () => {
  const labels = {
    week: ['주', '週'], month: ['월', '月'], quarter: ['분기', '四半期'], half: ['반년', '半年'], year: ['연도', '年']
  };
  let last = -1;
  for (const key of PERIOD_KEYS) {
    const m = RANKING_HTML.match(new RegExp('<button[^>]*data-rk-period="' + key + '"[^>]*>[^<]*</button>'));
    assert.ok(m, 'period button ' + key);
    const btn = m[0];
    assert.ok(btn.includes('data-ko="' + labels[key][0] + '"'), key + ' KO label');
    assert.ok(btn.includes('data-ja="' + labels[key][1] + '"'), key + ' JA label');
    assert.ok(btn.includes('type="button"'), key + ' type');
    const idx = RANKING_HTML.indexOf(btn);
    assert.ok(idx > last, 'button order ' + key);
    last = idx;
    if (key === 'week') {
      assert.ok(/class="rk-period-chip active"/.test(btn) && btn.includes('aria-pressed="true"'), 'week default active');
    } else {
      assert.ok(!/active/.test(btn) && btn.includes('aria-pressed="false"'), key + ' not default');
    }
  }
  // 안내 문구(rk-delta-note) 바로 위, asof 아래에 5버튼 그룹
  assert.ok(RANKING_HTML.includes('id="rk-period-chips"'));
  assert.ok(RANKING_HTML.includes('data-aria-ko="증감 기간 선택" data-aria-ja="増減期間の選択"'));
  const chips = RANKING_HTML.indexOf('id="rk-period-chips"');
  assert.ok(chips > RANKING_HTML.indexOf('class="rk-asof"'), 'period tabs below asof');
  assert.ok(chips < RANKING_HTML.indexOf('id="rk-delta-note"'), 'period tabs above delta note');
  assert.ok(chips < RANKING_HTML.indexOf('class="rk-tabs"'), 'period tabs above member/team tabs');
  // 캐시 버스팅 갱신 (2026-12-30 #117724·#117732 2탭 통합 → #117937 ?tab=sns 직행 링크 → #118129 멤버 랭킹 SNS 칩)
  assert.ok(RANKING_HTML.includes('<link rel="stylesheet" href="assets/ranking.css?v=20270101b">'));
  assert.ok(RANKING_HTML.includes('<script src="assets/ranking.js?v=20270102b" defer></script>'));
});

test('ranking.css: 5버튼 한 줄 그리드 · 슬림 pill · 소프트 화이트 + 핑크 액티브 · 모바일 34px', () => {
  const chips = cssRule('.rk-period-chips');
  assert.ok(/display:\s*grid/.test(chips) && /grid-template-columns:\s*repeat\(5,\s*minmax\(0,\s*1fr\)\)/.test(chips), chips);
  const chip = cssRule('.rk-period-chip');
  assert.ok(/white-space:\s*nowrap/.test(chip));
  assert.ok(/border-radius:\s*999px/.test(chip));
  assert.ok(/background:\s*#FFFFFF/.test(chip), 'soft white pill');
  assert.ok(/min-height:\s*44px/.test(chip) && /height:\s*44px/.test(chip), 'desktop 44px touch target');
  assert.ok(/font-size:\s*clamp\(/.test(chip), 'scales so 5 labels fit 390px');
  const activeMatch = RANKING_CSS.match(/\.rk-period-chip\.active[^{]*\{([^}]*)\}/);
  assert.ok(activeMatch, 'active rule');
  const active = activeMatch[1];
  assert.ok(active.includes('var(--accent)') && active.includes('#FFFFFF'), 'pink active');
  assert.ok(RANKING_CSS.includes('html[data-lang="ja"] .rk-period-chip'), 'JA label sizing');
  assert.ok(RANKING_CSS.includes('.rk-delta-note.is-pending'), 'pending note style');
  // 모바일 슬림(기존 칩과 같은 34px)
  const mobile = RANKING_CSS.slice(RANKING_CSS.indexOf('@media (max-width: 899.98px)'));
  assert.ok(mobile.includes('.rk-period-chip { min-height: 34px; height: 34px; }'), 'mobile slim');
});

test('ranking.js: 기간 정의(7/30/90/180/365일) · KO/JA 라벨 · 축적 중 문구', () => {
  assert.deepEqual(Array.from(core.periods.map((p) => p.key)), PERIOD_KEYS);
  assert.deepEqual(Array.from(core.periods.map((p) => p.days)), [7, 30, 90, 180, 365]);
  const ko = { week: '주', month: '월', quarter: '분기', half: '반년', year: '연도' };
  const ja = { week: '週', month: '月', quarter: '四半期', half: '半年', year: '年' };
  for (const k of PERIOD_KEYS) {
    assert.equal(core.periodLabel(k, 'ko'), ko[k], 'ko ' + k);
    assert.equal(core.periodLabel(k, 'ja'), ja[k], 'ja ' + k);
  }
  assert.equal(core.STR.ko.accumulating('2026-12-28', '2027-01'),
    '데이터 축적 중 · 집계 시작: 2026-12-28 (약 2027-01부터 표시 예정)');
  assert.equal(core.STR.ja.accumulating('2026-12-28', '2027-01'),
    'データ蓄積中・集計開始: 2026-12-28（2027-01頃から表示予定）');
  for (const needle of ['data-rk-period', 'ranking_period', 'periodDeltas', 'SNAPSHOTS_BASE', 'availableSnapshots',
    'pickSnapshotDate', 'computePeriodDeltas', 'deltaNoteState', 'fetch(SNAPSHOTS_BASE + date + ".json"']) {
    assert.ok(RANKING_JS.includes(needle), 'ranking.js :: ' + needle);
  }
});

/* ---------- 라이브 데이터: 주 = 기존값, 월~연도 = 축적 중 ---------- */

test('라이브 데이터: 주는 comparedTo 2026-12-28, 월/분기/반년/연도는 스냅샷이 없어 데이터 축적 중 안내', () => {
  assert.deepEqual(FOLLOWERS.availableSnapshots, ['2026-12-28', '2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02', '2027-01-03']);
  assert.equal(FOLLOWERS.comparedTo, '2026-12-28');
  assert.equal(core.pickSnapshotDate(FOLLOWERS, 'week'), '2026-12-28');
  assert.equal(core.accumulationStart(FOLLOWERS), '2026-12-28');
  const expectedYM = { month: '2027-01', quarter: '2027-03', half: '2027-06', year: '2027-12' };

  core.setLang('ko');
  core.setPeriodView('week', null, '');
  const wk = core.deltaNoteState(FOLLOWERS);
  // #114941 — 실제 비교 간격이 약 4일(12/28 → 12/31 23:55)이라 「전주 대비」 대신 실제 비교 기간을 적는다.
  assert.equal(wk.text, '📈 전주 대비 등락 (2026-12-28 기준)');
  assert.equal(wk.pending, false);
  assert.equal(wk.hidden, false);
  core.setLang('ja');
  const wkJa = core.deltaNoteState(FOLLOWERS);
  assert.equal(wkJa.text, '📈 前週比の変動（2026-12-28 基準）');
  core.setLang('ko');

  for (const key of ['month', 'quarter', 'half', 'year']) {
    assert.equal(core.pickSnapshotDate(FOLLOWERS, key), '', key + ' no snapshot yet');
    assert.equal(core.expectedAvailableMonth(FOLLOWERS, key), expectedYM[key], key + ' expected month');
    core.setLang('ko');
    core.setPeriodView(key, null, '');
    const ko = core.deltaNoteState(FOLLOWERS);
    assert.equal(ko.text, '데이터 축적 중 · 집계 시작: 2026-12-28 (약 ' + expectedYM[key] + '부터 표시 예정)', key);
    assert.equal(ko.pending, true);
    assert.equal(ko.hidden, false);
    core.setLang('ja');
    core.setPeriodView(key, null, '');
    const ja = core.deltaNoteState(FOLLOWERS);
    assert.equal(ja.text, 'データ蓄積中・集計開始: 2026-12-28（' + expectedYM[key] + '頃から表示予定）', key);
    assert.equal(ja.pending, true);
  }
  core.setLang('ko');
  core.setPeriodView('week', null, '');
});

test('미보유 기간(월): 가짜 숫자 0건 — 주간 등락을 복제하지 않고 배지 없음, 팔로워 수·순위는 그대로', () => {
  const top = FOLLOWERS.members[0];
  const topTeam = FOLLOWERS.teams[0];
  core.setLang('ko');
  core.setTier('all');
  core.setData(FOLLOWERS);
  // 먼저 주(기본)에서는 문서의 주간 등락이 그대로 보인다
  core.setPeriodView('week', null, '');
  const weekRow = core.memberRow(top, 1);
  assert.ok(weekRow.includes('rank-delta') || weekRow.includes('NEW'), 'week row has delta: ' + weekRow);
  // 월 — 스냅샷 없음(overlay null). 문서의 주간 followersDelta/rankDelta 가 있더라도 절대 쓰면 안 된다.
  assert.notEqual(top.followersDelta, undefined);
  core.setPeriodView('month', null, '');
  const monthRow = core.memberRow(top, 1);
  assert.ok(!monthRow.includes('rank-delta'), 'no rank delta badge: ' + monthRow);
  assert.ok(!monthRow.includes('rank-fdelta'), 'no follower delta: ' + monthRow);
  assert.ok(!monthRow.includes('▲') && !monthRow.includes('▼') && !monthRow.includes('NEW'), 'no fake arrows');
  assert.ok(monthRow.includes(core.compactNumber(top.followers, 'ko')), 'follower count kept');
  assert.ok(monthRow.includes(core.exactNumber(top.followers)), 'exact follower count kept');
  assert.ok(monthRow.includes('data-rank="1"'), 'rank kept');
  const monthTeam = core.teamRow(topTeam, 1);
  assert.ok(!monthTeam.includes('rank-delta') && !monthTeam.includes('rank-fdelta'), 'team no delta: ' + monthTeam);
  assert.ok(monthTeam.includes(core.compactNumber(topTeam.followersSum, 'ko')), 'team sum kept');
  // 메이저/지하 필터에서도 마찬가지
  core.setTier('major');
  assert.ok(!core.memberRow(top, 1).includes('rank-delta'));
  core.setTier('all');
  core.setPeriodView('week', null, '');
  core.setData(null);
});

/* ---------- 이미 있는 스냅샷 재계산 일치 (2026-12-28) ---------- */

test('2026-12-28 스냅샷으로 다시 계산한 등락이 라이브 문서의 주간 등락과 전수 일치한다', () => {
  const ov = core.computePeriodDeltas(FOLLOWERS, SNAP_1228, '2026-12-28');
  let m = 0, t = 0;
  for (const mem of FOLLOWERS.members) {
    const o = ov.members[core.memberKeyOf(mem)];
    assert.ok(o, 'overlay ' + mem.handle);
    assert.equal(o.rankDelta, mem.rankDelta, mem.handle + ' rankDelta');
    assert.equal(o.followersDelta, mem.followersDelta, mem.handle + ' followersDelta');
    assert.equal(o.tierRankDelta, mem.tierRankDelta, mem.handle + ' tierRankDelta');
    assert.equal(o.isNew, mem.isNew, mem.handle + ' isNew');
    m += 1;
  }
  for (const team of FOLLOWERS.teams) {
    const o = ov.teams[core.teamKeyOf(team)];
    assert.ok(o, 'overlay ' + team.name);
    assert.equal(o.rankDelta, team.rankDelta, team.name + ' rankDelta');
    assert.equal(o.followersDelta, team.followersDelta, team.name + ' followersDelta');
    assert.equal(o.tierRankDelta, team.tierRankDelta, team.name + ' tierRankDelta');
    assert.equal(o.isNew, team.isNew, team.name + ' isNew');
    t += 1;
  }
  assert.ok(m > 6000 && t > 1200, `checked ${m}/${t}`);
});

test('週 탭 문구 정직화 (#114941): 비교 간격 6일 미만은 실제 기간, 6일 이상은 「전주 대비 등락」으로 자동 복귀', () => {
  assert.equal(core.HONEST_WEEK_MIN_DAYS, 6);
  const mk = (comparedTo, checkedAt) => ({ comparedTo, checkedAt, checkedAtLabel: checkedAt + ' 00:06 JST',
    availableSnapshots: [comparedTo, checkedAt], comparedToIsPrev: true });
  core.setLang('ko');
  core.setPeriodView('week', null, '');
  // 1일·2일·5일 → 실제 비교 기간
  for (const [from, to, text] of [
    ['2026-12-29', '2026-12-30', '📈 12/29 → 12/30 00:06 비교'],
    ['2026-12-28', '2026-12-30', '📈 12/28 → 12/30 00:06 비교'],
    ['2026-12-25', '2026-12-30', '📈 12/25 → 12/30 00:06 비교']]) {
    const n = core.deltaNoteState(mk(from, to));
    assert.equal(n.text, text, from);
    assert.equal(n.pending, false);
  }
  // 6일·7일(주 1회 축적) → 기존 「전주 대비 등락」 문구
  assert.equal(core.deltaNoteState(mk('2026-12-24', '2026-12-30')).text, '📈 전주 대비 등락 (2026-12-24 기준)');
  assert.equal(core.deltaNoteState(mk('2026-12-23', '2026-12-30')).text, '📈 전주 대비 등락 (2026-12-23 기준)');
  // JA
  core.setLang('ja');
  assert.equal(core.deltaNoteState(mk('2026-12-28', '2026-12-30')).text, '📈 12/28〜12/30 00:06 比較');
  assert.equal(core.deltaNoteState(mk('2026-12-23', '2026-12-30')).text, '📈 前週比の変動（2026-12-23 基準）');
  core.setLang('ko');
  // 간격 계산
  assert.equal(core.periodSpanDays(mk('2026-12-28', '2026-12-30')), 2);
  assert.equal(core.periodSpanDays(mk('2026-12-23', '2026-12-30')), 7);
  assert.equal(core.periodSpanDays({ comparedTo: null, checkedAt: '2026-12-30' }), null);
  core.setPeriodView('week', null, '');
});

/* ---------- #114941 그룹 합계 증감 — 양쪽 스냅샷 공통 멤버(both snapshots) 기준 ---------- */

test('#114941: 라이브 문서 + 2026-12-28 스냅샷 — 팀 증감이 모두 공통 멤버 기준과 일치(≠ME +1,763 · きゅるりん +342 · あまいもの -155)', () => {
  const snap = SNAP_1228;
  const byHandle = new Map(FOLLOWERS.members.map((m) => [m.handle, m.followers]));
  const ov = core.computePeriodDeltas(FOLLOWERS, snap, '2026-12-28');
  const teamsByName = new Map(FOLLOWERS.teams.map((t) => [t.name, t]));
  // 화면에 보이는 ≠ME/きゅるりん 폭락(졸업 멤버 포함 차이) 소멸
  assert.equal(teamsByName.get('≠ME').followersDelta, 1763);
  assert.equal(teamsByName.get('≠ME').memberCompositionChanged, true);
  assert.equal(teamsByName.get('≠ME').membersRemovedCount, 1);
  assert.equal(teamsByName.get('≠ME').membersComparedCount, 11);
  assert.equal(teamsByName.get('きゅるりんってしてみて').followersDelta, 342);
  assert.equal(teamsByName.get('あまいものつめあわせ').followersDelta, -155);
  assert.ok(teamsByName.get('≠ME').followersDelta > -100000, 'no -136,330 collapse');
  let checked = 0, composed = 0;
  for (const t of FOLLOWERS.teams) {
    const o = ov.teams[t.teamKey];
    if (!o || o.isNew) continue;
    const cm = (t.memberHandles || []).filter((h) => byHandle.has(h));
    const pm = snap.teams[t.teamKey].members;
    const common = cm.filter((h) => pm.includes(h));
    const exp = common.length ? common.reduce((s, h) => s + byHandle.get(h), 0) - common.reduce((s, h) => s + snap.members[h].followers, 0) : null;
    assert.equal(o.followersDelta, exp, t.name);
    assert.equal(o.followersDelta, t.followersDelta, t.name + ' (문서 주간값 = 기간 오버레이)');
    const added = cm.filter((h) => !pm.includes(h)).length;
    const removed = pm.filter((h) => !cm.includes(h)).length;
    assert.equal(o.membersAddedCount, added, t.name);
    assert.equal(o.membersRemovedCount, removed, t.name);
    assert.equal(o.memberCompositionChanged, (added + removed) > 0, t.name);
    assert.equal(o.memberCompositionChanged, t.memberCompositionChanged, t.name);
    assert.equal(o.membersComparedCount, common.length, t.name);
    if (o.memberCompositionChanged) composed += 1;
    checked += 1;
  }
  assert.ok(checked > 1200, `checked ${checked}`);
  assert.ok(composed >= 15, `composition-changed teams ${composed}`);
});

function makeTeamFixture(snapDate, checkedAt) {
  const doc = {
    checkedAt, comparedTo: snapDate,
    members: [
      { rank: 1, name: 'A', nameKo: '에이', team: 'T1', teamKey: 't1', tier: 'major', handle: 'a_m', followers: 110, photo: '' },
      { rank: 2, name: 'B', nameKo: '비', team: 'T1', teamKey: 't1', tier: 'major', handle: 'b_m', followers: 40, photo: '' },
      { rank: 3, name: 'N', nameKo: '엔', team: 'T2', teamKey: 't2', tier: 'major', handle: 'n_m', followers: 30, photo: '' }
    ],
    teams: [
      { rank: 1, name: 'T1', teamKey: 't1', tier: 'major', followersSum: 150, memberCount: 2, countedMembers: 2, partial: false, officialX: '', officialXFollowers: null, photo: '', memberHandles: ['a_m', 'b_m'] },
      { rank: 2, name: 'T2', teamKey: 't2', tier: 'major', followersSum: 30, memberCount: 2, countedMembers: 1, partial: true, officialX: '', officialXFollowers: null, photo: '', memberHandles: ['n_m'] },
      { rank: 3, name: 'T3', teamKey: 't3', tier: 'major', followersSum: 5, memberCount: 1, countedMembers: 1, partial: false, officialX: '', officialXFollowers: null, photo: '', memberHandles: ['old_only'] }
    ]
  };
  const snap = {
    date: snapDate,
    members: {
      a_m: { rank: 1, followers: 100, tier: 'major' }, b_m: { rank: 2, followers: 50, tier: 'major' },
      gone_m: { rank: 3, followers: 900, tier: 'major' }, old_only: { rank: 4, followers: 9, tier: 'major' }, n_m: { rank: 5, followers: 20, tier: 'major' }
    },
    teams: {
      t1: { rank: 1, followersSum: 1050, tier: 'major', members: ['a_m', 'b_m', 'gone_m'] },
      t2: { rank: 2, followersSum: 29, tier: 'major', members: ['n_m', 'old_only'] },
      t3: { rank: 3, followersSum: 9, tier: 'major', members: ['old_only'] },
      t9: { rank: 4, followersSum: 500, tier: 'major' }
    }
  };
  return { doc, snap };
}

test('#114941 모의 스냅샷: computePeriodDeltas 가 공통 멤버만 비교하고 구성 변경 플래그·배지를 붙인다', () => {
  const { doc, snap } = makeTeamFixture('2026-11-30', '2026-12-30');
  const ov = core.computePeriodDeltas(doc, snap, '2026-11-30');
  // T1: 공통 a_m·b_m → (110+40) − (100+50) = 0 · gone_m(900) 제외 · 제외 1명
  assert.equal(ov.teams.t1.followersDelta, 0);
  assert.equal(ov.teams.t1.memberCompositionChanged, true);
  assert.equal(ov.teams.t1.membersRemovedCount, 1);
  assert.equal(ov.teams.t1.membersAddedCount, 0);
  assert.equal(ov.teams.t1.membersComparedCount, 2);
  // T2: 공통 n_m 20→30 (+10) · old_only(9) 제외 · n_m 외 추가 0
  assert.equal(ov.teams.t2.followersDelta, 10);
  assert.equal(ov.teams.t2.memberCompositionChanged, true);
  // T3: 공통 멤버 0명 → 숫자를 지어내지 않는다(null)
  assert.equal(ov.teams.t3.followersDelta, null);
  assert.equal(ov.teams.t3.memberCompositionChanged, true);
  assert.equal(ov.teams.t3.membersComparedCount, 0);
  // members 목록이 없는 스냅샷은 예전 공식(followersSum 차이)으로 폴백
  for (const k of ['t1', 't2']) delete snap.teams[k].members;
  const ov2 = core.computePeriodDeltas(doc, snap, '2026-11-30');
  assert.equal(ov2.teams.t1.followersDelta, 150 - 1050);
  assert.equal(ov2.teams.t2.followersDelta, 30 - 29);
  assert.equal(ov2.teams.t1.memberCompositionChanged, false);

  // 화면 배지 — 기간 오버레이(월)에서도 구성 변경이 있으면 「구성 변경 제외 / メンバー変動除く」
  const { doc: doc2, snap: snap2 } = makeTeamFixture('2026-11-30', '2026-12-30');
  const ov3 = core.computePeriodDeltas(doc2, snap2, '2026-11-30');
  core.setTier('all');
  core.setLang('ko');
  core.setPeriodView('month', ov3, '2026-11-30');
  const rowKo = core.teamRow(doc2.teams[0], 1);
  assert.ok(rowKo.includes('rank-badge comp') && rowKo.includes('구성 변경 제외'), rowKo);
  assert.ok(rowKo.includes('(±0)'), rowKo);
  core.setLang('ja');
  const rowJa = core.teamRow(doc2.teams[0], 1);
  assert.ok(rowJa.includes('メンバー変動除く'), rowJa);
  core.setLang('ko');
  // 구성 변경 없는 팀(T4)에는 배지가 없다
  const t4doc = JSON.parse(JSON.stringify(doc2));
  t4doc.teams.push({ rank: 4, name: 'T4', teamKey: 't4', tier: 'major', followersSum: 100, memberCount: 1, countedMembers: 1, partial: false, officialX: '', officialXFollowers: null, photo: '', memberHandles: ['only_m'] });
  t4doc.members.push({ rank: 4, name: 'O', nameKo: '오', team: 'T4', teamKey: 't4', tier: 'major', handle: 'only_m', followers: 100, photo: '' });
  const snap4 = JSON.parse(JSON.stringify(snap2));
  snap4.members.only_m = { rank: 4, followers: 90, tier: 'major' };
  snap4.teams.t4 = { rank: 4, followersSum: 90, tier: 'major', members: ['only_m'] };
  core.setPeriodView('month', core.computePeriodDeltas(t4doc, snap4, '2026-11-30'), '2026-11-30');
  const rowNoComp = core.teamRow(t4doc.teams[3], 4);
  assert.ok(!rowNoComp.includes('rank-badge comp') && rowNoComp.includes('(+10)'), rowNoComp);
  core.setPeriodView('week', null, '');
});


function makeFixture(snapDate, checkedAt) {
  const doc = {
    checkedAt,
    comparedTo: null,
    prevSnapshot: null,
    availableSnapshots: [snapDate, checkedAt],
    members: [
      // 문서에 남아 있는 주간 등락(99·999)은 다른 기간에 절대 새면 안 된다
      { rank: 1, name: 'A', nameKo: '에이', team: 'T1', teamKey: 't1', tier: 'major', handle: 'a_m',
        xUrl: 'https://x.com/a_m', followers: 1010, photo: '', rankDelta: 99, followersDelta: 999, tierRankDelta: 99, isNew: false },
      { rank: 2, name: 'C', nameKo: '씨', team: 'T1', teamKey: 't1', tier: 'underground', handle: 'c_m',
        xUrl: 'https://x.com/c_m', followers: 800, photo: '' },
      { rank: 3, name: 'B', nameKo: '비', team: 'T2', teamKey: 't2', tier: 'major', handle: 'b_m',
        xUrl: 'https://x.com/b_m', followers: 790, photo: '' },
      { rank: 4, name: 'N', nameKo: '엔', team: 'T2', teamKey: 't2', tier: 'underground', handle: 'new_m',
        xUrl: 'https://x.com/new_m', followers: 50, photo: '' }
    ],
    teams: [
      { rank: 1, name: 'T1', teamKey: 't1', tier: 'major', followersSum: 1810, memberCount: 2, countedMembers: 2,
        partial: false, officialX: '', officialXFollowers: null, photo: '' },
      { rank: 2, name: 'T2', teamKey: 't2', tier: 'major', followersSum: 840, memberCount: 2, countedMembers: 2,
        partial: false, officialX: '', officialXFollowers: null, photo: '' }
    ]
  };
  const snap = {
    date: snapDate,
    members: {
      a_m: { rank: 1, followers: 1000, tier: 'major' },
      b_m: { rank: 2, followers: 800, tier: 'major' },
      c_m: { rank: 3, followers: 500, tier: 'underground' }
    },
    teams: {
      t1: { rank: 2, followersSum: 1500, tier: 'major' },
      t2: { rank: 1, followersSum: 900, tier: 'major' }
    }
  };
  return { doc, snap };
}

test('모의 스냅샷(30/90/180/365일): pickSnapshotDate 가 해당 기간 스냅샷을 고르고 delta·rankDelta·tierRankDelta 를 다시 계산한다', () => {
  const today = '2027-12-31';
  const dayBefore = (n) => core.addDaysYmd(today, -n);
  core.setLang('ko');

  for (const key of ['month', 'quarter', 'half', 'year']) {
    const days = core.periods.find((p) => p.key === key).days;
    const snapDate = dayBefore(days);
    const { doc, snap } = makeFixture(snapDate, today);
    assert.equal(core.pickSnapshotDate(doc, key), snapDate, key + ' picks snapshot ' + days + ' days back');

    const ov = core.computePeriodDeltas(doc, snap, snapDate);
    assert.equal(ov.date, snapDate);
    // 멤버 재계산
    assert.deepEqual([ov.members.a_m.rankDelta, ov.members.a_m.followersDelta, ov.members.a_m.tierRankDelta, ov.members.a_m.isNew],
      [0, 10, 0, false]);
    assert.deepEqual([ov.members.c_m.rankDelta, ov.members.c_m.followersDelta, ov.members.c_m.tierRankDelta, ov.members.c_m.isNew],
      [1, 300, 0, false], 'c_m underground tier rank stays 1 → tierRankDelta 0');
    assert.deepEqual([ov.members.b_m.rankDelta, ov.members.b_m.followersDelta, ov.members.b_m.tierRankDelta, ov.members.b_m.isNew],
      [-1, -10, 0, false], 'b_m major tier rank stays 2 → tierRankDelta 0');
    assert.equal(ov.members.new_m.isNew, true);
    assert.equal(ov.members.new_m.rankDelta, null);
    assert.equal(ov.members.new_m.followersDelta, null);
    assert.equal(ov.members.new_m.tierRankDelta, null);
    // 팀 재계산
    assert.deepEqual([ov.teams.t1.rankDelta, ov.teams.t1.followersDelta, ov.teams.t1.tierRankDelta, ov.teams.t1.isNew],
      [1, 310, 1, false]);
    assert.deepEqual([ov.teams.t2.rankDelta, ov.teams.t2.followersDelta, ov.teams.t2.tierRankDelta, ov.teams.t2.isNew],
      [-1, -60, -1, false]);

    // 화면 렌더 — 재계산 값이 배지로 나오고 문서의 주간 값(99·999)은 새지 않는다
    core.setTier('all');
    core.setPeriodView(key, ov, snapDate);
    const aRow = core.memberRow(doc.members[0], 1);
    assert.ok(aRow.includes('rank-delta same') && aRow.includes('(+10)'), aRow);
    assert.ok(!aRow.includes('999') && !aRow.includes('▲ 99'), 'weekly deltas must not leak: ' + aRow);
    const cRow = core.memberRow(doc.members[1], 2);
    assert.ok(cRow.includes('▲ 1') && cRow.includes('(+300)'), cRow);
    const bRow = core.memberRow(doc.members[2], 3);
    assert.ok(bRow.includes('▼ 1') && bRow.includes('(-10)'), bRow);
    const nRow = core.memberRow(doc.members[3], 4);
    assert.ok(nRow.includes('NEW') && !nRow.includes('rank-fdelta'), nRow);
    const t1Row = core.teamRow(doc.teams[0], 1);
    assert.ok(t1Row.includes('▲ 1') && t1Row.includes('(+310)'), t1Row);
    const t2Row = core.teamRow(doc.teams[1], 2);
    assert.ok(t2Row.includes('▼ 1') && t2Row.includes('(-60)'), t2Row);

    // 기간 스냅샷이 있으면 안내 문구도 기준일을 보여 준다
    const note = core.deltaNoteState(doc);
    assert.equal(note.pending, false);
    assert.ok(note.text.includes(snapDate), note.text);
    assert.ok(note.text.includes('📈'), note.text);

    // 메이저/지하 필터에서는 같은 tier 안 순위 등락(tierRankDelta)을 쓴다
    core.setTier('major');
    const bMajor = core.memberRow(doc.members[2], 3);
    assert.ok(bMajor.includes('rank-delta same') && !bMajor.includes('▼ 1'), 'tier-scoped major: ' + bMajor);
    core.setTier('underground');
    const cUg = core.memberRow(doc.members[1], 2);
    assert.ok(cUg.includes('rank-delta same') && !cUg.includes('▲ 1'), 'tier-scoped underground: ' + cUg);
    core.setTier('all');
  }
  core.setPeriodView('week', null, '');
});

test('한 기간 안에 스냅샷이 여러 개면 목표일(오늘 - 기간일) 이전의 가장 최근 스냅샷을 고른다 · 없으면 ""', () => {
  const today = '2027-12-31';
  const snap30 = core.addDaysYmd(today, -30);   // 목표일 정확히
  const snap90 = core.addDaysYmd(today, -90);
  const snap120 = core.addDaysYmd(today, -120);
  const snap1 = core.addDaysYmd(today, -1);
  const oldest = '2027-01-05';
  const doc = {
    checkedAt: today,
    comparedTo: snap1,
    prevSnapshot: snap1,
    availableSnapshots: [oldest, snap120, snap90, snap30, snap1, today]
  };
  assert.equal(core.pickSnapshotDate(doc, 'week'), snap1, 'week keeps comparedTo');
  assert.equal(core.pickSnapshotDate(doc, 'month'), snap30);
  assert.equal(core.pickSnapshotDate(doc, 'quarter'), snap90);
  assert.equal(core.pickSnapshotDate(doc, 'half'), oldest, '-120 snapshot is newer than the 180d target → skipped');
  assert.equal(core.pickSnapshotDate(doc, 'year'), '', 'no snapshot a year old');
  assert.equal(core.expectedAvailableMonth(doc, 'year'), core.addDaysYmd(oldest, 365).slice(0, 7));
  // 미래·당일 스냅샷은 비교 대상이 아니다
  assert.equal(core.pickSnapshotDate({ checkedAt: today, availableSnapshots: [today] }, 'month'), '');
  assert.equal(core.pickSnapshotDate({ checkedAt: today, availableSnapshots: [] }, 'week'), '');
});

test('tier 필드가 없는 옛 스냅샷은 현재 tier 보완표로 tierRankDelta 를 다시 매긴다', () => {
  const snapDate = '2027-12-01';
  const doc = {
    checkedAt: '2027-12-31',
    availableSnapshots: [snapDate],
    members: [
      { rank: 1, tier: 'major', handle: 'x1', name: 'X1', nameKo: '엑스1', followers: 300, team: 'TT', teamKey: 'tt', photo: '' },
      { rank: 2, tier: 'underground', handle: 'x2', name: 'X2', nameKo: '엑스2', followers: 200, team: 'TT', teamKey: 'tt', photo: '' }
    ],
    teams: []
  };
  const snap = {
    date: snapDate,
    members: { x1: { rank: 2, followers: 250 }, x2: { rank: 1, followers: 210 } },
    teams: {}
  };
  const ov = core.computePeriodDeltas(doc, snap, snapDate);
  // x1 major: 지난 major 순번 1(본인뿐), 지금 1 → tierRankDelta 0, 전체 rankDelta = 2 - 1 = +1
  assert.equal(ov.members.x1.tierRankDelta, 0);
  assert.equal(ov.members.x1.rankDelta, 1);
  assert.equal(ov.members.x1.followersDelta, 50);
  // x2 underground: 지난 순번 1, 지금 1 → 0, 전체 rankDelta = 1 - 2 = -1
  assert.equal(ov.members.x2.tierRankDelta, 0);
  assert.equal(ov.members.x2.rankDelta, -1);
  assert.equal(ov.members.x2.followersDelta, -10);
});

/* ---------- #114941 팀 필터 시에도 멤버 원래 순위 유지 ---------- */

test('#114941: 팀 필터·검색으로 걸러도 1,2,3 으로 다시 매기지 않고 원래 순위(전체 rank · tier 필터면 tierRank)를 유지한다', () => {
  core.setData(FOLLOWERS);
  core.setTier('all');
  const meTeam = FOLLOWERS.members.filter((m) => m.teamKey === 'me' && typeof m.followers === 'number');
  assert.ok(meTeam.length >= 10, 'me team members');
  // ≠ME 멤버의 전체 순위는 4위부터 — 팀 필터에서 1위로 다시 매겨지지 않는다
  assert.ok(meTeam.some((m) => m.rank > 1));
  for (const m of meTeam) assert.equal(core.displayRankOf(m), m.rank, m.handle);
  assert.ok(Math.min(...meTeam.map((m) => core.displayRankOf(m))) > 1, 'filtered team members keep global rank (>1)');
  // row 마크업도 넘겨준 순위를 그대로 그린다
  const sample = meTeam[0];
  const row = core.memberRow(sample, core.displayRankOf(sample));
  assert.ok(row.includes('data-rank="' + sample.rank + '"'), row);
  // 메이저/지하 탭이면 같은 tier 안 순위(tierRank)
  core.setTier('major');
  const topMajor = FOLLOWERS.members[0];
  assert.equal(core.displayRankOf(topMajor), topMajor.tierRank);
  assert.equal(core.displayRankOf(topMajor), 1);
  core.setTier('underground');
  const topUg = FOLLOWERS.members.filter((m) => m.tier === 'underground').sort((a, b) => a.rank - b.rank)[0];
  assert.equal(core.displayRankOf(topUg), topUg.tierRank);
  assert.equal(core.displayRankOf(topUg), 1);
  assert.ok(topUg.rank > 1, 'underground tier rank 1 is not global rank 1');
  // 팀 행도 같은 규칙
  core.setTier('all');
  const meTeamRow = FOLLOWERS.teams.find((t) => t.teamKey === 'me');
  assert.equal(core.displayRankOf(meTeamRow), meTeamRow.rank);
  core.setTier('underground');
  const ugTeam = FOLLOWERS.teams.filter((t) => t.tier === 'underground').sort((a, b) => a.rank - b.rank)[0];
  assert.equal(core.displayRankOf(ugTeam), ugTeam.tierRank);
  core.setTier('all');
  // 렌더는 팀·검색 필터에서는 rankMapByDesc 로 다시 매기지 않고 displayRankOf 를 쓴다.
  // 2026-12-30 #116671 — 지역 탭 + 검색·그룹 필터 없음일 때만 지역 내 순위(regionRankActive)로 다시 매긴다.
  assert.ok(RANKING_JS.includes('memberRowHtml(m, displayRankOf(m))'));
  assert.ok(RANKING_JS.includes('teamRowHtml(t, displayRankOf(t))'));
  const renderMembers = RANKING_JS.slice(RANKING_JS.indexOf('function renderMembers()'), RANKING_JS.indexOf('function renderTeams()'));
  assert.ok(renderMembers.includes('regionRankActive'));
  core.setTab('members');
  core.setRegion('all'); core.setSearch(''); core.setTeam('all');
  assert.equal(core.regionRankActive(), false, '전체 지역은 지역 순위 아님');
  core.setRegion('osaka');
  assert.equal(core.regionRankActive(), true, '지역 탭 + 검색·그룹 필터 없음 → 지역 순위');
  core.setSearch('하야카와');
  assert.equal(core.regionRankActive(), false, '검색어 입력 시 원래 순위 유지');
  core.setSearch(''); core.setTeam('me');
  assert.equal(core.regionRankActive(), false, '그룹 필터 시 원래 순위 유지');
  core.setTeam('all'); core.setRegion('all');
  core.setData(null);
});
