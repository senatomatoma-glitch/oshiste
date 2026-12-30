const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const RANKING_JS = read('assets/ranking.js');
const RANKING_HTML = read('ranking.html');
const FOLLOWERS = JSON.parse(read('data/idol_member_followers.json'));
const SNS = JSON.parse(read('data/idol_sns_totals.json'));

/*
 * 🌐 오시스테 랭킹 — SNS 합계 탭 + 지역별 1등 순위 (2026-12-30 #116554 · #116625 · #116671 · #116738 · TikTok 통합)
 *  - SNS 합계: X(그룹 멤버 합계) + YouTube 구독자 + Instagram 팔로워 + TikTok 팔로워 실측(4대 SNS).
 *  - 수집 안 된 플랫폼은 0 이 아니라 `미수집 / 未収集` 으로 표시하고 합계에서 뺀다.
 *  - 팀마다 합계에 들어간 SNS 조합 배지(X · X+YT · X+IG · X+TT · X+YT+IG · X+YT+TT · X+IG+TT · X+YT+IG+TT).
 *  - 지역 탭(오사카·도쿄·나고야·후쿠오카·기타) 선택 시 그 지역 안 순위 1,2,3… 을 크게 + 원래 순위를 작게 병기.
 *    검색어·그룹 필터가 들어오면 기존 원칙대로 원래 순위 유지.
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

function reset() {
  core.setLang('ko');
  core.setData(FOLLOWERS);
  core.setSnsData(SNS);
  core.setTab('members');
  core.setTier('all');
  core.setRegion('all');
  core.setSearch('');
  core.setTeam('all');
}

/* ---------- 정적 마크업 ---------- */

test('ranking.html: 세 번째 탭 `🌐 SNS 합계` · 전용 패널 · 한/일 라벨 · 기본 탭은 X 유지', () => {
  assert.ok(RANKING_HTML.includes('data-rk-tab="sns"'));
  assert.ok(RANKING_HTML.includes('data-ko="🌐 SNS 합계" data-ja="🌐 SNS合計"'));
  assert.ok(RANKING_HTML.includes('id="rk-panel-sns"'));
  assert.ok(RANKING_HTML.includes('id="rk-sns-list"'));
  assert.ok(RANKING_HTML.includes('id="rk-sns-result"'));
  assert.ok(RANKING_HTML.includes('id="rk-sns-empty"'));
  assert.ok(/<section class="rk-panel" id="rk-panel-sns"[^>]*hidden>/.test(RANKING_HTML), 'SNS panel hidden by default');
  assert.ok(/<button class="rk-tab active"[^>]*data-rk-tab="members"[^>]*aria-selected="true"/.test(RANKING_HTML), 'X 멤버 탭 기본');
  const order = ['members', 'teams', 'sns'].map((t) => RANKING_HTML.indexOf('data-rk-tab="' + t + '"'));
  assert.deepEqual(order, order.slice().sort((a, b) => a - b));
  // 안내문에 미수집(0 아님) 원칙이 적혀 있다
  assert.ok(RANKING_HTML.includes("'미수집'으로 표시하고 합계에서 빼요"));
  assert.ok(RANKING_HTML.includes('「未収集」と表示し、合計には含めません'));
});

/* ---------- 🌐 SNS 합계 행 ---------- */

test('SNS 합계: 합계 = X + YT + IG + TT 실측 · 배지 X+YT+IG+TT · 715만 · 0 표기 없음', () => {
  reset();
  core.setTab('sns');
  assert.equal(core.visibleSnsTeams().length, SNS.teams.length);
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  assert.deepEqual([love.x, love.youtube, love.instagram, love.tiktok, love.total],
    [4178328, 935000, 1011933, 1020098, 7145359]);
  const row = core.snsRow(love, core.displayRankOf(love));
  assert.ok(row.includes('sns-row'));
  assert.ok(row.includes('data-sns-badge="X+YT+IG+TT"'));
  assert.ok(row.includes('class="rank-badge sns-cov"'));
  assert.ok(row.includes('>X+YT+IG+TT<'));
  assert.ok(row.includes('<b>X</b> 418만'), 'X 값 표기');
  assert.ok(row.includes('<b>YouTube</b> 93.5만'));
  assert.ok(row.includes('<b>Instagram</b> 101만'));
  assert.ok(row.includes('<b>TikTok</b> 102만'), 'TikTok 실측값 표기');
  assert.ok(row.includes('715만'), 'KO 715만');
  assert.ok(!row.includes('미수집'), '=LOVE 는 4대 SNS 모두 실측 — 미수집 없음');
  assert.ok(!row.includes('rank-delta'), 'SNS 합계 행에는 X 증감 배지가 없다');
  assert.ok(!row.includes('rank-subrank'), '전체 지역에서는 원래 순위 병기 없음');
  assert.ok(row.includes('7,145,359'), '정확한 합계 숫자');
  // 미수집 플랫폼이 0 으로 보이지 않는다
  const zeroPlat = /<span class="sns-plat[^"]*"[^>]*>[^<]*<b>[^<]+<\/b>\s*0[<\s]/;
  assert.ok(!zeroPlat.test(row), '0 표기 금지');
});

test('SNS 합계: X 전용 팀은 배지 X · YouTube/Instagram/TikTok 모두 미수집', () => {
  reset();
  core.setTab('sns');
  const pixy = SNS.teams.find((t) => t.name === 'Pixy'); // K-POP 채널 오매칭 제외 → X 만
  const row = core.snsRow(pixy, core.displayRankOf(pixy));
  assert.ok(row.includes('data-sns-badge="X"'));
  assert.ok(row.includes('<b>YouTube</b> 미수집'));
  assert.ok(row.includes('<b>Instagram</b> 미수집'));
  assert.ok(row.includes('<b>TikTok</b> 미수집'));
  assert.ok(!row.includes('X+YT'));
});

test('SNS 합계: 여덟 가지 배지 조합이 실제 데이터에 모두 있다 (4대 SNS 완성)', () => {
  const badges = new Set(SNS.teams.map((t) => t.badge));
  assert.deepEqual([...badges].sort(),
    ['X', 'X+IG', 'X+IG+TT', 'X+TT', 'X+YT', 'X+YT+IG', 'X+YT+IG+TT', 'X+YT+TT']);
  // 모든 팀 — total 은 실제 값 합, 미수집은 null(0 아님), tiktok 미수집이면 uncollected 에 tiktok
  for (const t of SNS.teams) {
    assert.equal(t.total, t.x + (t.youtube || 0) + (t.instagram || 0) + (t.tiktok || 0), t.name);
    for (const k of ['x', 'youtube', 'instagram', 'tiktok']) {
      assert.ok(t[k] === null || t[k] > 0, t.name + ' ' + k);
    }
    if (t.tiktok === null) assert.ok(t.uncollected.includes('tiktok'), t.name);
    else assert.ok(!t.uncollected.includes('tiktok'), t.name);
  }
  // TikTok 실측 632팀(배치2 병합 후) · 미수집 758팀
  assert.equal(SNS.counts.tiktok, 632);
  assert.equal(SNS.counts.uncollectedTeams.tiktok, 758);
});

test('SNS 합계 ja: 未収集 표기 · 탭/결과 문구가 일본어', () => {
  reset();
  core.setTab('sns');
  core.setLang('ja');
  const pixy = SNS.teams.find((t) => t.name === 'Pixy');
  const row = core.snsRow(pixy, core.displayRankOf(pixy));
  assert.ok(row.includes('<b>TikTok</b> 未収集'));
  assert.ok(row.includes('<b>YouTube</b> 未収集'));
  assert.ok(!row.includes('미수집'));
  // JA 에서도 실측 TikTok 은 万 표기
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  const loveRow = core.snsRow(love, core.displayRankOf(love));
  assert.ok(loveRow.includes('<b>TikTok</b> 102万'));
  assert.ok(loveRow.includes('715万'));
  assert.ok(loveRow.includes('>X+YT+IG+TT<'));
  assert.equal(core.STR.ja.snsResult(3), 'SNS合計 3組');
  assert.equal(core.STR.ko.snsResult(3), 'SNS 합계 3팀');
  core.setLang('ko');
});

/* ---------- #116671 지역별 1등 순위 ---------- */

const osakaUg = FOLLOWERS.members.filter((m) => m.tier === 'underground' && m.region === 'osaka' && typeof m.followers === 'number');
const hayakawa = FOLLOWERS.members.find((m) => m.name === '早川夢菜');

test('지역 탭 + 지하 + 오사카: 早川夢菜 = 지역 1위 크게 · 원래 `지하 #138` 작게 병기 · 등락 배지 없음', () => {
  reset();
  core.setTier('underground');
  core.setRegion('osaka');
  assert.equal(core.regionRankActive(), true);
  assert.ok(hayakawa, '早川夢菜 exists');
  assert.equal(hayakawa.tierRank, 138);
  assert.equal(hayakawa.rank, 281);
  const map = core.rankMapByDesc(osakaUg, (m) => m.followers);
  assert.equal(map.get(hayakawa), 1, '오사카 지하 1위');
  assert.equal(core.originRankLabel(hayakawa), '지하 #138');
  const row = core.memberRow(hayakawa, 1, core.originRankLabel(hayakawa), true);
  assert.ok(row.includes('class="rank-pos regional"'));
  assert.ok(row.includes('class="rank-no regional top1"'), '지역 1위는 크게(top1)');
  assert.ok(row.includes('class="rank-subrank"'));
  assert.ok(row.includes('지하 #138'));
  assert.ok(row.includes('data-rank="1"'));
  assert.ok(row.includes('data-origin-rank="281"'));
  assert.ok(!row.includes('rank-delta'), '지역 순위 모드에는 tierRankDelta 배지를 붙이지 않는다');
  core.setLang('ja');
  assert.equal(core.originRankLabel(hayakawa), '地下 #138');
  core.setLang('ko');
});

test('지역 탭 + 전체 tier: 원래 순위를 `전체 #281` 로 병기', () => {
  reset();
  core.setRegion('osaka');
  assert.equal(core.regionRankActive(), true);
  assert.equal(core.originRankLabel(hayakawa), '전체 #281');
  core.setLang('ja');
  assert.equal(core.originRankLabel(hayakawa), '全体 #281');
  core.setLang('ko');
  // 전체 순위(tierRank 아님 · rank)
  core.setTier('underground');
  assert.equal(core.displayRankOf(hayakawa), 138);
  core.setTier('all');
  assert.equal(core.displayRankOf(hayakawa), 281);
});

test('지역 순위는 정렬(적은 순)과 무관하게 팔로워 많은 순 기준', () => {
  reset();
  core.setRegion('osaka');
  const map = core.rankMapByDesc(osakaUg.concat(FOLLOWERS.members.filter((m) => m.tier === 'major' && m.region === 'osaka')), (m) => m.followers);
  // osaka 전체에서도 早川夢菜가 1위 (37309명)
  assert.equal(map.get(hayakawa), 1);
});

test('검색어·그룹 필터가 들어오면 지역 순위를 끄고 원래 순위 유지 (#114941 원칙)', () => {
  reset();
  core.setRegion('osaka');
  assert.equal(core.regionRankActive(), true);
  core.setSearch('하야카와');
  assert.equal(core.regionRankActive(), false, '검색어 입력');
  core.setSearch('');
  core.setTeam('moresisters');
  assert.equal(core.regionRankActive(), false, '그룹 필터');
  core.setTeam('all');
  assert.equal(core.regionRankActive(), true);
  // 필터 걸린 채로는 displayRankOf 그대로(원래 순위)
  core.setTier('underground');
  assert.equal(core.displayRankOf(hayakawa), 138);
  // 원래(비지역) 모드 행은 기존처럼 tierRankDelta 배지를 그린다
  const normal = core.memberRow(hayakawa, core.displayRankOf(hayakawa));
  assert.ok(normal.includes('rank-delta'), '비지역 모드 등락 배지 유지');
  assert.ok(!normal.includes('regional'));
});

test('그룹 합계 탭 · SNS 합계 탭에서도 지역 탭이면 지역 순위 모드', () => {
  reset();
  core.setTab('teams');
  core.setRegion('tokyo');
  assert.equal(core.regionRankActive(), true, '그룹 탭 지역 순위');
  core.setTab('sns');
  assert.equal(core.regionRankActive(), true, 'SNS 탭 지역 순위');
  core.setRegion('all');
  assert.equal(core.regionRankActive(), false);
});

test('SNS 합계 지역 순위: 地下+大阪 1위 にっぽんワチャチャ · 원래 `지하 #50` 병기', () => {
  reset();
  core.setTab('sns');
  core.setTier('underground');
  core.setRegion('osaka');
  const list = core.visibleSnsTeams();
  assert.ok(list.length > 0);
  const map = core.rankMapByDesc(list, (t) => t.total);
  const top = list.slice().sort((a, b) => b.total - a.total)[0];
  assert.equal(map.get(top), 1);
  const row = core.snsRow(top, 1, core.originRankLabel(top), true);
  assert.ok(row.includes('class="rank-pos regional"'));
  assert.ok(row.includes('class="rank-no regional top1"'));
  assert.ok(row.includes('class="rank-subrank"'));
  assert.ok(row.includes('지하 #' + top.tierRank));
  assert.ok(row.includes('data-origin-rank="' + top.rank + '"'));
  assert.ok(!row.includes('rank-delta'));
});

/* ---------- 안내문 줄바꿈 (IMG_5556 · IMG_5557) ---------- */

test('noteWrapHtml: `今後見直す場合があります。` 는 한 덩어리 · `東京` 가 東/京 로 갈라지지 않는다', () => {
  const jaMajor = 'ℹ️ メジャー分類の基準は推しステ独自の基準で、今後見直す場合があります。';
  const h = core.noteWrapHtml(jaMajor);
  assert.ok(h.includes('<span class="rk-nb">今後見直す場合があります。</span>'));
  assert.equal(h.replace(/<[^>]+>/g, ''), jaMajor);
  const jaRegion = 'ℹ️ 地域はチームプロフィールの活動拠点表記に基づきます。（大阪・東京・名古屋・福岡以外はその他・未記載を含む）';
  const hr = core.noteWrapHtml(jaRegion);
  assert.ok(hr.includes('<span class="rk-nb">東京・</span>'), '東京 는 한 span 안에 있어 중간에서 끊기지 않는다');
  assert.ok(hr.includes('<span class="rk-nb">名古屋・</span>'));
  assert.ok(hr.includes('<span class="rk-nb">福岡以外は</span>'));
  assert.ok(!/東<\/span>\s*<span class="rk-nb">京/.test(hr), '東 / 京 분리 금지');
  assert.equal(hr.replace(/<[^>]+>/g, ''), jaRegion);
  // 한글 문장도 문구 단위로 감싸고 원문 그대로
  const koMajor = 'ℹ️ 메이저 분류 기준은 오시스테 자체 기준이며 추후 보정될 수 있어요.';
  const hk = core.noteWrapHtml(koMajor);
  assert.ok(hk.includes('<span class="rk-nb">오시스테 자체 기준이며</span>'));
  assert.equal(hk.replace(/<[^>]+>/g, ''), koMajor);
  // 모르는 문장은 그대로 escape
  assert.equal(core.noteWrapHtml('<b>x</b>'), '&lt;b&gt;x&lt;/b&gt;');
});

test('SNS 패널 일본어 안내문도 문구 단위 nowrap — 마지막 `す。` 외톨이 줄 방지 · 4大SNS 배지 8종', () => {
  const m = RANKING_HTML.match(/id="rk-panel-sns"[\s\S]*?data-ja="([^"]+)"/);
  assert.ok(m, 'SNS panel JA note attr');
  const jaNote = m[1];
  assert.ok(jaNote.includes('TikTokフォロワーまで4大SNSの実測値'));
  assert.ok(jaNote.includes('X・X+YT・X+IG・X+TT・X+YT+IG・X+YT+TT・X+IG+TT・X+YT+IG+TT'));
  assert.ok(!jaNote.includes('TikTokはまだ未収集です'), '낡은 TikTok 미수집 문구 없음');
  const h = core.noteWrapHtml(jaNote);
  assert.ok(h.includes('<span class="rk-nb">SNSの組み合わせです。</span>'), '마지막 문구가 통째로 nowrap');
  assert.ok(h.includes('<span class="rk-nb">「未収集」と表示し、</span>'));
  assert.ok(h.includes('<span class="rk-nb">TikTokフォロワーまで</span>'));
  assert.ok(h.includes('<span class="rk-nb">4大SNSの</span>'));
  assert.ok(h.includes('<span class="rk-nb">X+YT+IG+TT）は</span>'), '마지막 배지+）는 한 덩어리');
  // 배지 목록은 조합 단위로 끊겨 줄바꿈 가능(태그 span 이 조합을 쪼개지 않는다)
  for (const combo of ['X+YT・', 'X+IG・', 'X+TT・', 'X+YT+TT・', 'X+IG+TT・']) {
    assert.ok(h.includes('<span class="rk-nb">' + combo + '</span>'), combo);
  }
  assert.equal(h.replace(/<[^>]+>/g, ''), jaNote);
  assert.ok(!jaNote.includes('収集中'), '금지 문구 収集中 없음');
});

test('applyStaticCopy 가 안내문(분류·지역·패널)을 noteWrapHtml 로 다시 그리도록 연결돼 있다', () => {
  assert.ok(RANKING_JS.includes('document.querySelectorAll(".rk-tier-note[data-ko][data-ja]")'));
  assert.ok(RANKING_JS.includes('document.querySelectorAll(".rk-panel-note[data-ko][data-ja]")'));
  assert.ok(RANKING_JS.includes('el.innerHTML = noteWrapHtml('));
});
