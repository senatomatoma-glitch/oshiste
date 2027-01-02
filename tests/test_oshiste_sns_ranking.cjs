const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const RANKING_JS = read('assets/ranking.js');
const RANKING_HTML = read('ranking.html');
const FOLLOWERS = JSON.parse(read('data/idol_member_followers_web.json'));
const SNS = JSON.parse(read('data/idol_sns_totals.json'));

/*
 * 🌐 오시스테 랭킹 — SNS 합계 탭 + 지역별 1등 순위 (2026-12-30 #116554 · #116625 · #116671 · #116738 · TikTok 통합)
 *  - SNS 합계: X(그룹 멤버 합계) + YouTube 구독자 + Instagram 팔로워 + TikTok 팔로워 실측(4대 SNS).
 *  - 수집 안 된 플랫폼은 0 이 아니라 `미수집 / 未収集` 으로 표시하고 합계에서 뺀다.
 *  - 팀마다 합계에 들어간 SNS 조합 배지(X · X+YT · X+IG · X+TT · X+YT+IG · X+YT+TT · X+IG+TT · X+YT+IG+TT).
 *  - 지역 탭(오사카·도쿄·나고야·후쿠오카·기타) 선택 시 그 지역 안 순위 1,2,3… 을 크게 + 원래 순위를 작게 병기.
 *    검색어·그룹 필터가 들어오면 기존 원칙대로 원래 순위 유지.
 *  - 2026-12-30 #117315~#117365: X·YouTube·Instagram·TikTok 멀티 토글 칩 — 기본은 X만 ON,
 *    선택한 플랫폼만 더해 합계·순위를 실시간 재계산 · 최소 1개 ON 가드 · 리셋 버튼.
 */

function loadRankingCore(search, hash) {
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
    location: { search: search || '', hash: hash || '' },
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
  core.setSort('desc');
  core.setSnsSelection(['x']);   // 2026-12-30 #117365 — 기본은 X만 ON
}
function setAllFour() { core.setSnsSelection(['x', 'youtube', 'instagram', 'tiktok']); }

/* ---------- 정적 마크업 ---------- */

test('ranking.html: 2탭(멤버·그룹 랭킹) · 통합 그룹 패널 · 구 SNS 탭·패널 제거 · 기본 탭은 X 유지 (#117724·#117732)', () => {
  assert.ok(RANKING_HTML.includes('data-rk-tab="members"'));
  assert.ok(RANKING_HTML.includes('data-rk-tab="teams"'));
  assert.ok(RANKING_HTML.includes('data-ko="👥 그룹 랭킹" data-ja="👥 グループランキング"'));
  for (const gone of ['data-rk-tab="sns"', 'id="rk-tab-sns"', 'id="rk-panel-sns"',
                      'id="rk-sns-list"', 'id="rk-sns-result"', 'id="rk-sns-empty"',
                      '🌐 SNS 합계', '🌐 SNS合計']) {
    assert.ok(!RANKING_HTML.includes(gone), 'removed: ' + gone);
  }
  assert.ok(RANKING_HTML.includes('id="rk-panel-teams"'));
  assert.ok(RANKING_HTML.includes('id="rk-team-list"'));
  assert.ok(RANKING_HTML.includes('id="rk-team-result"'));
  assert.ok(RANKING_HTML.includes('id="rk-team-empty"'));
  assert.ok(/<section class="rk-panel" id="rk-panel-teams"[^>]*hidden>/.test(RANKING_HTML), '통합 그룹 패널 hidden by default');
  assert.ok(/<button class="rk-tab active"[^>]*data-rk-tab="members"[^>]*aria-selected="true"/.test(RANKING_HTML), 'X 멤버 탭 기본');
  const order = ['members', 'teams'].map((t) => RANKING_HTML.indexOf('data-rk-tab="' + t + '"'));
  assert.ok(order[0] > 0 && order[1] > order[0], '탭 순서: 멤버 → 그룹 랭킹');
  // 2탭 50:50 한 줄 그리드 · 구 SNS 탭 전용 CSS 제거
  const css = read('assets/ranking.css');
  const tabsRule = /\.rk-tabs\s*\{([^}]*)\}/.exec(css);
  assert.ok(tabsRule && /repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(tabsRule[1]), 'rk-tabs 2열');
  assert.ok(!css.includes('.rk-tab[data-rk-tab="sns"]'));
  // 통합 그룹 패널 안에 플랫폼 4칩 + 안내문 2종
  const pStart = RANKING_HTML.indexOf('id="rk-panel-teams"');
  const panel = RANKING_HTML.slice(pStart, RANKING_HTML.indexOf('</section>', pStart));
  for (const k of ['x', 'youtube', 'instagram', 'tiktok']) assert.ok(panel.includes('data-rk-sns-plat="' + k + '"'), k);
  assert.ok(panel.includes('id="rk-team-note"'));
  assert.ok(panel.includes('id="rk-sns-note"'));
  // 안내문에 미수집(합계 제외) 원칙이 2줄 문구로 적혀 있다 (#117523 · 🌐 이모지 제거 #117536)
  assert.ok(RANKING_HTML.includes("선택한 SNS 실측값만 더해 순위를 계산해요. '미수집'은 합계에서 빠져요."));
  assert.ok(RANKING_HTML.includes('選んだSNSの実測値だけを合計して順位を計算します。「未収集」は合計外です。'));
  // 페이지 상단 1줄 소개문 (#117806)
  assert.ok(RANKING_HTML.includes('data-ko="아이돌·그룹의 SNS 팔로워 랭킹을 한눈에 확인하세요."'));
  assert.ok(RANKING_HTML.includes('data-ja="アイドル・グループのSNSフォロワー数をランキングでチェック！"'));
  assert.ok(!RANKING_HTML.includes('YouTube·Instagram·TikTok 실측값까지'));
  assert.ok(!RANKING_HTML.includes('data-ko="🌐 SNS 합계는'));
});

/* ---------- 🌐 SNS 합계 행 ---------- */

test('SNS 합계: 합계 = X + YT + IG + TT 실측 · 배지 X+YT+IG+TT · 715만 · 0 표기 없음', () => {
  reset();
  setAllFour();
  core.setTab('sns');
  assert.equal(core.visibleSnsTeams().length, SNS.teams.length);
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  // 실측 숫자(YouTube·TikTok·합계)는 자동 실측(oshiste_sns_measure)으로 갱신될 수 있어 값은 데이터에서 계산한다.
  assert.equal(love.x, 4178328);                    // X = idol_member_followers (자동 실측 대상 아님)
  assert.equal(love.total, love.x + love.youtube + love.instagram + love.tiktok);  // 합계 = 실제 값의 합
  assert.ok(love.youtube > 0 && love.instagram > 0 && love.tiktok > 0);
  const row = core.snsRow(love, core.displayRankOf(love));
  assert.ok(row.includes('sns-row'));
  assert.ok(row.includes('data-sns-badge="X+YT+IG+TT"'));
  assert.ok(row.includes('class="rank-badge sns-cov"'));
  assert.ok(row.includes('>X+YT+IG+TT<'));
  assert.ok(row.includes('<b>X</b> ' + core.compactNumber(love.x, 'ko')), 'X 값 표기');
  assert.ok(row.includes('<b>YouTube</b> ' + core.compactNumber(love.youtube, 'ko')));
  assert.ok(row.includes('<b>Instagram</b> ' + core.compactNumber(love.instagram, 'ko')));
  assert.ok(row.includes('<b>TikTok</b> ' + core.compactNumber(love.tiktok, 'ko')), 'TikTok 실측값 표기');
  assert.ok(row.includes(core.compactNumber(love.total, 'ko')), 'KO 합계 표기');
  assert.ok(!row.includes('미수집'), '=LOVE 는 4대 SNS 모두 실측 — 미수집 없음');
  assert.ok(!row.includes('rank-delta'), 'SNS 합계 행에는 X 증감 배지가 없다');
  assert.ok(!row.includes('rank-subrank'), '전체 지역에서는 원래 순위 병기 없음');
  assert.ok(row.includes(core.exactNumber(love.total)), '정확한 합계 숫자');
  // 미수집 플랫폼이 0 으로 보이지 않는다
  const zeroPlat = /<span class="sns-plat[^"]*"[^>]*>[^<]*<b>[^<]+<\/b>\s*0[<\s]/;
  assert.ok(!zeroPlat.test(row), '0 표기 금지');
});

test('SNS 합계: X 전용 팀은 배지 X · YouTube/Instagram/TikTok 모두 미수집', () => {
  reset();
  core.setTab('sns');
  // 2027-01-03 P0·P1: Pixy 공용 X(@PIXY_offcl_JP) 멤버 레코드 삭제 → X 랭킹·SNS 합계에서 제외. X 전용 팀 대표로 UNDO 사용.
  const xonly = SNS.teams.find((t) => t.name === 'UNDO');
  const row = core.snsRow(xonly, core.displayRankOf(xonly));
  assert.ok(row.includes('data-sns-badge="X"'));
  assert.ok(row.includes('<b>YouTube</b> 미수집'));
  assert.ok(row.includes('<b>Instagram</b> 미수집'));
  assert.ok(row.includes('<b>TikTok</b> 미수집'));
  assert.ok(!row.includes('X+YT'));
});

test('SNS 합계: 열세 가지 배지 조합이 실제 데이터에 모두 있다 (X 랭킹 + 2027-01-01 솔로 복구)', () => {
  const badges = new Set(SNS.teams.map((t) => t.badge));
  // 2027-01-02 유키 X 병합으로 IG 단독 배지(1팀)가 X 랭킹으로 편입 → 14조합→13조합
  assert.deepEqual([...badges].sort(),
    ['TT', 'YT', 'YT+IG', 'YT+IG+TT', 'YT+TT',
     'X', 'X+IG', 'X+IG+TT', 'X+TT', 'X+YT', 'X+YT+IG', 'X+YT+IG+TT', 'X+YT+TT'].sort());
  // 모든 팀 — total 은 실제 값 합, 미수집은 null(0 아님), tiktok 미수집이면 uncollected 에 tiktok
  for (const t of SNS.teams) {
    assert.equal(t.total, t.x + (t.youtube || 0) + (t.instagram || 0) + (t.tiktok || 0), t.name);
    for (const k of ['x', 'youtube', 'instagram', 'tiktok']) {
      assert.ok(t[k] === null || t[k] > 0, t.name + ' ' + k);
    }
    if (t.tiktok === null) assert.ok(t.uncollected.includes('tiktok'), t.name);
    else assert.ok(!t.uncollected.includes('tiktok'), t.name);
  }
  // 2027-01-03 숨은 대어 배치2 70팀 편입 → TikTok 실측 830팀 · 총 1,704팀 = X 랭킹 1,641 + X 미등록 솔로 63
  assert.equal(SNS.counts.tiktok, 830);
  assert.equal(SNS.counts.uncollectedTeams.tiktok, 1704 - 830);
  // X 미등록 솔로 복구 — x: null 허용(0 금지), soloRecovered 행은 x 가 없고 다른 실측이 1개 이상
  const soloRows = SNS.teams.filter((t) => t.soloRecovered);
  assert.equal(soloRows.length, SNS.counts.soloRecovered);
  assert.equal(soloRows.length, 63);  // 2027-01-03 숨은 대어 배치2 70팀 편입으로 솔로 복구 61→63
  for (const t of soloRows) {
    assert.equal(t.x, null, t.name);
    assert.ok(!t.platforms.includes('x'), t.name);
    assert.ok(t.uncollected.includes('x'), t.name);
    assert.ok(t.youtube != null || t.instagram != null || t.tiktok != null, t.name);
  }
  for (const t of SNS.teams.filter((t) => !t.soloRecovered)) assert.ok(t.x > 0, t.name);
});

test('SNS 합계 ja: 未収集 표기 · 탭/결과 문구가 일본어', () => {
  reset();
  setAllFour();
  core.setTab('sns');
  core.setLang('ja');
  const xonly = SNS.teams.find((t) => t.name === 'UNDO');  // X 전용 팀 대표(Pixy 는 2027-01-03 P0·P1 로 제외)
  const row = core.snsRow(xonly, core.displayRankOf(xonly));
  assert.ok(row.includes('<b>TikTok</b> 未収集'));
  assert.ok(row.includes('<b>YouTube</b> 未収集'));
  assert.ok(!row.includes('미수집'));
  // JA 에서도 실측 TikTok 은 万 표기
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  const loveRow = core.snsRow(love, core.displayRankOf(love));
  assert.ok(loveRow.includes('<b>TikTok</b> ' + core.compactNumber(love.tiktok, 'ja')));
  assert.ok(loveRow.includes(core.compactNumber(love.total, 'ja')));
  assert.ok(loveRow.includes('>X+YT+IG+TT<'));
  assert.equal(core.STR.ja.snsResult(3), 'SNS合計 3組');
  assert.equal(core.STR.ko.snsResult(3), 'SNS 합계 3팀');
  core.setLang('ko');
});

/* ---------- #116671 지역별 1등 순위 ---------- */

const osakaUg = FOLLOWERS.members.filter((m) => m.tier === 'underground' && m.region === 'osaka' && typeof m.followers === 'number');
const osakaTop = FOLLOWERS.members.find((m) => m.name === '久代梨奈');  // 2027-01-03 숨은 대어 배치2 편입(49,529)으로 오사카 지하 1위 교체(早川夢菜 → 2위)

test('지역 탭 + 지하 + 오사카: 久代梨奈 = 지역 1위 크게 · 원래 `지하 #175` 작게 병기 · 등락 배지 없음', () => {
  reset();
  core.setTier('underground');
  core.setRegion('osaka');
  assert.equal(core.regionRankActive(), true);
  assert.ok(osakaTop, '久代梨奈 exists');
  assert.equal(osakaTop.tierRank, 119);
  assert.equal(osakaTop.rank, 240);
  const map = core.rankMapByDesc(osakaUg, (m) => m.followers);
  assert.equal(map.get(osakaTop), 1, '오사카 지하 1위');
  assert.equal(core.originRankLabel(osakaTop), '지하 #119');
  const row = core.memberRow(osakaTop, 1, core.originRankLabel(osakaTop), true);
  assert.ok(row.includes('class="rank-pos regional"'));
  assert.ok(row.includes('class="rank-no regional top1"'), '지역 1위는 크게(top1)');
  assert.ok(row.includes('class="rank-subrank"'));
  assert.ok(row.includes('지하 #119'));
  assert.ok(row.includes('data-rank="1"'));
  assert.ok(row.includes('data-origin-rank="240"'));
  assert.ok(!row.includes('rank-delta'), '지역 순위 모드에는 tierRankDelta 배지를 붙이지 않는다');
  core.setLang('ja');
  assert.equal(core.originRankLabel(osakaTop), '地下 #119');
  core.setLang('ko');
});

test('지역 탭 + 전체 tier: 원래 순위를 `전체 #240` 로 병기', () => {
  reset();
  core.setRegion('osaka');
  assert.equal(core.regionRankActive(), true);
  assert.equal(core.originRankLabel(osakaTop), '전체 #240');
  core.setLang('ja');
  assert.equal(core.originRankLabel(osakaTop), '全体 #240');
  core.setLang('ko');
  // 전체 순위(tierRank 아님 · rank)
  core.setTier('underground');
  assert.equal(core.displayRankOf(osakaTop), 119);
  core.setTier('all');
  assert.equal(core.displayRankOf(osakaTop), 240);
});

test('지역 순위는 정렬(적은 순)과 무관하게 팔로워 많은 순 기준', () => {
  reset();
  core.setRegion('osaka');
  const map = core.rankMapByDesc(osakaUg.concat(FOLLOWERS.members.filter((m) => m.tier === 'major' && m.region === 'osaka')), (m) => m.followers);
  // osaka 전체에서도 久代梨奈가 1위 (49529명)
  assert.equal(map.get(osakaTop), 1);
});

test('검색어·그룹 필터가 들어오면 지역 순위를 끄고 원래 순위 유지 (#114941 원칙)', () => {
  reset();
  core.setRegion('osaka');
  assert.equal(core.regionRankActive(), true);
  core.setSearch('쿠시로');
  assert.equal(core.regionRankActive(), false, '검색어 입력');
  core.setSearch('');
  core.setTeam('moresisters');
  assert.equal(core.regionRankActive(), false, '그룹 필터');
  core.setTeam('all');
  assert.equal(core.regionRankActive(), true);
  // 필터 걸린 채로는 displayRankOf 그대로(원래 순위)
  core.setTier('underground');
  assert.equal(core.displayRankOf(osakaTop), 119);
  // 원래(비지역) 모드 행은 기존처럼 tierRankDelta 배지를 그린다
  const normal = core.memberRow(osakaTop, core.displayRankOf(osakaTop));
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

test('SNS 합계 지역 순위: 地下+大阪 — 지역 1위를 크게 + 지하 순위를 작게 병기 (선택 플랫폼 기준 재계산)', () => {
  reset();
  setAllFour();
  core.setTab('sns');
  core.setTier('underground');
  core.setRegion('osaka');
  const B = core.snsBoard();
  assert.ok(B.teams.length > 0);
  assert.equal(B.regional, true);
  const top = B.ordered[0];
  assert.equal(top.name, 'にっぽんワチャチャ', '4대 SNS 합계 오사카 지하 1위');
  assert.equal(B.regionRank.get(top), 1);
  const origin = B.scopedRank.get(top);
  // 2027-01-01 솔로 SNS 복구 포함으로 にっぽんワチャチャ 지하 순위 62 (상한만 둔다)
  assert.ok(origin >= 1 && origin <= 80, '지하 안에서 다시 매긴 순위');
  const row = core.snsRow(top, 1, core.snsRankOriginLabel(top, B.scopedRank), true, origin);
  assert.ok(row.includes('class="rank-pos regional"'));
  assert.ok(row.includes('class="rank-no regional top1"'));
  assert.ok(row.includes('class="rank-subrank"'));
  assert.ok(row.includes('지하 #' + origin));
  assert.ok(row.includes('data-origin-rank="' + origin + '"'));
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

test('SNS 패널 안내문 2줄 축약(#117523·#117536) — 한/일 문구 단위 nowrap · 🌐 이모지 제거', () => {
  const m = RANKING_HTML.match(/id="rk-sns-note"[^>]*data-ja="([^"]+)"/);
  assert.ok(m, 'SNS note JA attr');
  const jaNote = m[1];
  assert.equal(jaNote, '選んだSNSの実測値だけを合計して順位を計算します。「未収集」は合計外です。');
  assert.ok(!jaNote.includes('🌐'), '🌐 이모지 없음');
  const h = core.noteWrapHtml(jaNote);
  assert.ok(h.includes('<span class="rk-nb">選んだSNSの</span>'));
  assert.ok(h.includes('<span class="rk-nb">実測値だけを</span>'));
  assert.ok(h.includes('<span class="rk-nb">計算します。</span>'), '문장 끝 통째로 nowrap');
  assert.ok(h.includes('<span class="rk-nb">「未収集」は</span>'));
  assert.ok(h.includes('<span class="rk-nb">合計外です。</span>'));
  assert.equal(h.replace(/<[^>]+>/g, ''), jaNote);
  assert.ok(!jaNote.includes('収集中'), '금지 문구 収集中 없음');
  // KO 안내문도 같은 2줄 문구 · 🌐 없음 · 문구 단위 nowrap
  const mk = RANKING_HTML.match(/id="rk-sns-note"[^>]*data-ko="([^"]+)"/);
  assert.ok(mk && mk[1]);
  const koNote = mk[1];
  assert.equal(koNote, "선택한 SNS 실측값만 더해 순위를 계산해요. '미수집'은 합계에서 빠져요.");
  assert.ok(!koNote.includes('🌐'), '🌐 이모지 없음');
  const hk = core.noteWrapHtml(koNote);
  assert.ok(hk.includes('<span class="rk-nb">선택한 SNS 실측값만</span>'));
  assert.ok(hk.includes('<span class="rk-nb">더해 순위를 계산해요.</span>'));
  assert.ok(hk.includes('<span class="rk-nb">&#39;미수집&#39;은 합계에서 빠져요.</span>'), '따옴표는 HTML escape');
  assert.equal(hk.replace(/<[^>]+>/g, '').replace(/&#39;/g, "'"), koNote);
});

test('applyStaticCopy 가 안내문(분류·지역·패널)을 noteWrapHtml 로 다시 그리도록 연결돼 있다', () => {
  assert.ok(RANKING_JS.includes('document.querySelectorAll(".rk-tier-note[data-ko][data-ja]")'));
  assert.ok(RANKING_JS.includes('document.querySelectorAll(".rk-panel-note[data-ko][data-ja]")'));
  assert.ok(RANKING_JS.includes('el.innerHTML = noteWrapHtml('));
});

/* ---------- 🌐 SNS 합계 플랫폼 멀티 토글 칩 (2026-12-30 #117315~#117365) ---------- */

test('SNS 멀티 토글 칩: 통합 그룹 패널 안에 X·YouTube·Instagram·TikTok 4칩(기본 X만 ON) + 리셋 버튼 (#117724·#117732)', () => {
  for (const k of ['x', 'youtube', 'instagram', 'tiktok']) {
    assert.ok(RANKING_HTML.includes('data-rk-sns-plat="' + k + '"'), k + ' chip');
  }
  assert.ok(/<button class="rk-sns-plat-chip active"[^>]*data-rk-sns-plat="x"[^>]*aria-pressed="true"/.test(RANKING_HTML), 'X 기본 ON');
  for (const k of ['youtube', 'instagram', 'tiktok']) {
    const re = new RegExp('<button class="rk-sns-plat-chip"[^>]*data-rk-sns-plat="' + k + '"[^>]*aria-pressed="false"');
    assert.ok(re.test(RANKING_HTML), k + ' 기본 OFF');
  }
  assert.ok(RANKING_HTML.includes('id="rk-sns-plat-reset"'), '리셋 버튼');
  assert.ok(RANKING_HTML.includes('id="rk-sns-plat-hint"'), '최소 1개 안내 1줄');
  // 칩 바는 통합 그룹 패널 안 · 안내문/리스트보다 위 · 지역/정렬 아래
  const panelStart = RANKING_HTML.indexOf('id="rk-panel-teams"');
  const barPos = RANKING_HTML.indexOf('id="rk-sns-plat-bar"');
  const panelNotePos = RANKING_HTML.indexOf('class="rk-panel-note"', panelStart);
  const listPos = RANKING_HTML.indexOf('id="rk-team-list"');
  const sortPos = RANKING_HTML.indexOf('class="rk-sort-bar"');
  assert.ok(sortPos < panelStart && panelStart < barPos && barPos < panelNotePos && panelNotePos < listPos);
  // 에셋 버전 bump (2탭 통합 → #117937 직행 링크 → #118129 멤버 랭킹 SNS 칩)
  assert.ok(RANKING_HTML.includes('assets/ranking.js?v=20270102b'));
  assert.ok(RANKING_HTML.includes('assets/ranking.css?v=20270101b'));
  // 상태 기본값도 X만 ON
  reset();
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['x']);
  assert.equal(core.snsIsAllSelected(), false);
  assert.equal(core.snsSelectionLabel(), 'X');
  // CSS: 꺼진 플랫폼 흐리게 · 칩 스타일
  const css = read('assets/ranking.css');
  assert.ok(css.includes('.sns-plat.off'));
  assert.ok(css.includes('.rk-sns-plat-chip'));
});

test('SNS 기본 X만 ON: X 랭킹 1,641팀만 표시(X 미등록 솔로 63팀 제외) · X 팔로워 #1 =LOVE · 라벨 `1,704팀 중 1,641팀 표시 · X 기준`', () => {
  reset();
  core.setTab('sns');
  assert.equal(core.visibleSnsTeams().length, 1641);
  const B = core.snsBoard();
  assert.equal(B.teams.length, 1641);
  assert.equal(B.ordered[0].name, '=LOVE');
  assert.equal(core.snsSelectedTotal(B.ordered[0]), 4178328);
  assert.equal(core.snsResultText(1641), '1,704팀 중 1,641팀 표시 · X 기준');
  core.setLang('ja');
  assert.equal(core.snsResultText(1641), '1,704組中 1,641組表示・X基準');
  core.setLang('ko');
  const row = core.snsRow(B.ordered[0], 1, null, false, 1);
  assert.ok(row.includes('data-sns-badge="X"'));
  assert.ok(row.includes('<b>X</b> 418만'));
  assert.ok(row.includes('4,178,328'));
  assert.ok(!row.includes('7,145,359'), '4대 SNS 합계가 아니라 X 만');
  // 선택 X 는 진하게(on) · YouTube·Instagram·TikTok 은 흐리게(off)
  assert.ok(row.includes('class="sns-plat on" data-plat="x" data-on="1"'));
  assert.ok(row.includes('class="sns-plat off" data-plat="youtube" data-on="0"'));
  assert.ok(row.includes('class="sns-plat off" data-plat="instagram" data-on="0"'));
  assert.ok(row.includes('class="sns-plat off" data-plat="tiktok" data-on="0"'));
  assert.ok(row.includes('data-sns-sel="x"'));
});

test('SNS TikTok 단독 ON: 830팀만 표시 · TikTok 1위(최댓값 팀) · 라벨 `1,704팀 중 830팀 표시 · TikTok 기준`', () => {
  reset();
  core.setTab('sns');
  core.setSnsSelection(['tiktok']);
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['tiktok']);
  assert.equal(core.snsSelectionLabel(), 'TikTok');
  const B = core.snsBoard();
  assert.equal(B.teams.length, 830);
  assert.equal(core.visibleSnsTeams().length, 830);
  // 실측 TikTok 숫자는 자동 실측으로 갱신 → 1위 팀 이름을 고정하지 않고 최댓값 팀·값을 데이터에서 확인한다.
  const top = B.ordered[0];
  const maxTt = Math.max(...SNS.teams.filter((t) => t.tiktok != null).map((t) => t.tiktok));
  assert.equal(top.tiktok, maxTt, 'TikTok 팔로워 1위 = 최댓값 팀');
  assert.equal(core.snsSelectedTotal(B.ordered[0]), top.tiktok);
  assert.equal(B.globalRank.get(B.ordered[0]), 1);
  // 830팀이 1…830 로 빈틈없이 재부여
  const ranks = B.teams.map((t) => B.globalRank.get(t)).sort((a, b) => a - b);
  assert.equal(ranks[0], 1);
  assert.equal(ranks[ranks.length - 1], 830);
  assert.equal(new Set(ranks).size, 830);
  assert.equal(core.snsResultText(830), '1,704팀 중 830팀 표시 · TikTok 기준');
  core.setLang('ja');
  assert.equal(core.snsResultText(830), '1,704組中 830組表示・TikTok基準');
  core.setLang('ko');
  const row = core.snsRow(B.ordered[0], 1, null, false, 1);
  assert.ok(row.includes('data-sns-badge="TT"'));
  assert.ok(row.includes('>TT<'));
  assert.ok(/class="sns-plat off(?: uncollected)?" data-plat="x" data-on="0"/.test(row));
  assert.ok(/class="sns-plat off(?: uncollected)?" data-plat="youtube" data-on="0"/.test(row));
  assert.ok(/class="sns-plat off(?: uncollected)?" data-plat="instagram" data-on="0"/.test(row));
  assert.ok(row.includes('class="sns-plat on" data-plat="tiktok" data-on="1"'));
  assert.ok(row.includes(core.exactNumber(top.tiktok)));
  assert.ok(!row.includes('4,178,328'), 'X 값은 합계에 안 들어간다');
  // TikTok 미수집 팀은 아예 빠진다
  const noTt = SNS.teams.find((t) => t.tiktok === null);
  assert.equal(core.snsSelectedTotal(noTt), null);
  assert.ok(!B.teams.includes(noTt));
  // 적은 순 정렬과 조합 — 오름차순으로 뒤집힌다
  core.setSort('asc');
  const BA = core.snsBoard();
  assert.equal(BA.ordered.length, 830);
  assert.ok(core.snsSelectedTotal(BA.ordered[0]) <= core.snsSelectedTotal(BA.ordered[770]));
  assert.equal(core.snsSelectedTotal(BA.ordered[0]), Math.min(...SNS.teams.filter((t) => t.tiktok).map((t) => t.tiktok)));
  core.setSort('desc');
});

test('SNS X + Instagram ON: X+IG 합계 순위 · 라벨 X+IG 기준 · 메이저/지역 필터 조합', () => {
  reset();
  core.setTab('sns');
  core.setSnsSelection(['x', 'instagram']);
  assert.equal(core.snsSelectionLabel(), 'X+IG');
  const B = core.snsBoard();
  assert.equal(B.teams.length, 1649);  // X 랭킹 1,641 + X 미등록 솔로·팀 IG 실측
  assert.equal(B.ordered[0].name, '=LOVE');
  assert.equal(core.snsSelectedTotal(B.ordered[0]), 4178328 + 1011933);
  assert.equal(B.ordered[1].name, 'FRUITS ZIPPER');
  assert.equal(core.snsResultText(1649), '1,704팀 중 1,649팀 표시 · X+IG 기준');
  const row = core.snsRow(B.ordered[0], 1, null, false, 1);
  assert.ok(row.includes('data-sns-badge="X+IG"'));
  assert.ok(row.includes('5,190,261'));
  assert.ok(row.includes('class="sns-plat on" data-plat="x" data-on="1"'));
  assert.ok(row.includes('class="sns-plat on" data-plat="instagram" data-on="1"'));
  assert.ok(row.includes('class="sns-plat off" data-plat="youtube" data-on="0"'));
  assert.ok(row.includes('class="sns-plat off" data-plat="tiktok" data-on="0"'));
  // 메이저 + 도쿄: 지역 순위(1위 크게) + 메이저 안 순위(작게 병기)
  core.setTier('major');
  core.setRegion('tokyo');
  const BT = core.snsBoard();
  assert.equal(BT.regional, true);
  assert.ok(BT.teams.length > 0);
  assert.ok(BT.teams.every((t) => t.tier === 'major' && t.region === 'tokyo'));
  const top = BT.ordered[0];
  assert.equal(BT.regionRank.get(top), 1);
  assert.equal(core.snsRankOriginLabel(top, BT.scopedRank), '메이저 #' + BT.scopedRank.get(top));
  const rrow = core.snsRow(top, 1, core.snsRankOriginLabel(top, BT.scopedRank), true, BT.scopedRank.get(top));
  assert.ok(rrow.includes('class="rank-pos regional"'));
  assert.ok(rrow.includes('class="rank-subrank"'));
  assert.ok(rrow.includes('메이저 #' + BT.scopedRank.get(top)));
  // 메이저만: 62팀 안에서 1…62 재부여 (2027-01-01 솔로 복구 메이저 3팀 포함 59→62)
  core.setRegion('all');
  const BM = core.snsBoard();
  assert.equal(BM.teams.length, 62);
  assert.equal(BM.regional, false);
  assert.equal(Math.max(...BM.teams.map((t) => BM.scopedRank.get(t))), 62);
  assert.equal(core.snsResultText(62), '1,704팀 중 62팀 표시 · X+IG 기준');
});

test('SNS 최소 1개 ON 가드: 마지막 1개 칩은 꺼지지 않고, 빈 선택은 X로 되돌아간다', () => {
  reset();
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['x']);
  assert.equal(core.toggleSnsPlat('x'), false, '마지막 X 는 못 끈다');
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['x']);
  assert.equal(core.toggleSnsPlat('tiktok'), true);
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['x', 'tiktok']);
  assert.equal(core.toggleSnsPlat('x'), true);
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['tiktok']);
  assert.equal(core.toggleSnsPlat('tiktok'), false, '마지막 TikTok 도 못 끈다');
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['tiktok']);
  assert.equal(core.toggleSnsPlat('nope'), false, '없는 플랫폼 무시');
  assert.equal(core.toggleSnsPlat('x'), true);
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['x', 'tiktok']);
  core.setSnsSelection([]);
  assert.deepEqual(Array.from(core.snsSelectedKeys()), ['x'], '빈 선택은 기본 X 로');
  // 가벼운 안내 1줄 · 리셋 버튼 라벨 한/일
  assert.equal(core.STR.ko.snsMinOne, '최소 1개는 켜 둬야 해요.');
  assert.equal(core.STR.ja.snsMinOne, '1つ以上はオンにしてください。');
  assert.equal(core.STR.ko.snsResetAll, '4개 모두 더하기');
  assert.equal(core.STR.ko.snsResetXOnly, 'X만 보기');
  assert.equal(core.STR.ja.snsResetAll, '4つ全部オン');
  assert.equal(core.STR.ja.snsResetXOnly, 'Xだけ表示');
});

test('SNS 선택 변경 시 같은 팀 합계·순위 실시간 재계산 — =LOVE: X → TikTok → 4개 모두', () => {
  reset();
  core.setTab('sns');
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  assert.equal(core.snsSelectedTotal(love), love.x);
  assert.equal(core.snsBoard().globalRank.get(love), 1);
  core.setSnsSelection(['tiktok']);
  assert.equal(core.snsSelectedTotal(love), love.tiktok);
  // TikTok 만 켰을 때 순위는 tiktok 값 내림차순 기준(실측값이 바뀌면 순위도 바뀔 수 있다)
  const ttOrder = SNS.teams.filter((t) => t.tiktok != null).slice().sort((a, b) => b.tiktok - a.tiktok);
  assert.equal(core.snsBoard().globalRank.get(love), ttOrder.findIndex((t) => t.name === '=LOVE') + 1);
  setAllFour();
  assert.equal(core.snsSelectedTotal(love), love.total);
  assert.equal(core.snsBoard().globalRank.get(love), 1);
  // null(미수집)은 합계에서 빠진다 — 乃木坂46 은 Instagram 미수집
  const nogi = SNS.teams.find((t) => t.name === '乃木坂46');
  assert.equal(nogi.instagram, null);
  assert.equal(core.snsSelectedTotal(nogi), nogi.x + nogi.youtube + nogi.tiktok);
  // 1개라도 실측값이 있으면 표시 (예: X만 있는 팀도 4개 선택에서 X 로 합산)
  assert.equal(core.snsSelectedTotal(nogi) > 0, true);
  // 실측값 0 은 없는 것과 같게 취급
  assert.equal(core.snsPlatValue({ x: 0 }, 'x'), null);
  assert.equal(core.snsPlatValue({ x: null }, 'x'), null);
  assert.equal(core.snsPlatValue({ x: 12 }, 'x'), 12);
});

test('SNS 4개 모두 ON: 기존 4대 SNS 합계(total)와 전 팀 동일 · 라벨 X+YT+IG+TT 기준', () => {
  reset();
  core.setTab('sns');
  setAllFour();
  assert.equal(core.snsIsAllSelected(), true);
  assert.equal(core.snsSelectionLabel(), 'X+YT+IG+TT');
  assert.equal(core.visibleSnsTeams().length, SNS.teams.length);
  for (const t of SNS.teams) assert.equal(core.snsSelectedTotal(t), t.total, t.name);
  assert.equal(core.snsResultText(SNS.teams.length), '1,704팀 중 1,704팀 표시 · X+YT+IG+TT 기준');
});

/* ---------- 👥 그룹 랭킹 2탭 통합 (#117724·#117732) ---------- */

test('통합 탭: normalizeTab — 구 ?tab=sns · #sns · #rk-panel-sns · #rk-panel-groups → teams(그룹 랭킹)', () => {
  for (const old of ['sns', '#sns', 'SNS', 'groups', 'group', 'rk-panel-sns', 'rk-panel-groups', 'teams', 'rk-panel-teams', 'rk-tab-teams', 'rk-tab-sns']) {
    assert.equal(core.normalizeTab(old), 'teams', old);
  }
  for (const m of ['members', 'member', 'rk-panel-members', 'rk-tab-members']) {
    assert.equal(core.normalizeTab(m), 'members', m);
  }
  assert.equal(core.normalizeTab('bogus'), '');
  // setTab('sns') 도 호환 — 통합 그룹 랭킹(teams)으로 열린다
  reset();
  core.setTab('sns');
  assert.equal(core.groupIsXOnly(), true);
  core.setTab('members');
});

test('통합 그룹 랭킹 [X] 단독 ON: 기존 그룹 합계 그대로 — 증감 ▼1 · 구성 변경 제외 · 멤버 수 · 라벨 `X 기준`', () => {
  reset();
  core.setTab('teams');
  assert.equal(core.groupIsXOnly(), true);
  assert.equal(core.groupResultText(), '1,641팀 중 1,641팀 표시 · X 기준');
  core.setLang('ja');
  assert.equal(core.groupResultText(), '1,641組中 1,641組表示・X基準');
  core.setLang('ko');
  const me = FOLLOWERS.teams.find((t) => t.name === '≠ME');
  assert.equal(me.memberCompositionChanged, true);
  assert.equal(me.rankDelta, -1);
  const row = core.teamRow(me, core.displayRankOf(me));
  assert.ok(row.includes('rank-delta down') && row.includes('▼ 1'), '그룹 순위 증감 배지 유지');
  assert.ok(row.includes('rank-fdelta'), '팔로워 증감 유지');
  assert.ok(row.includes('rank-badge comp') && row.includes('구성 변경 제외'), '구성 변경 제외 배지 유지');
  assert.ok(row.includes('전체 집계 14/14명'), '전체 집계 배지(≠ME 14/14)');
  assert.ok(row.includes('멤버 14명 중 14명 집계'), '멤버 수 정보 유지');
  assert.ok(row.includes('𝕏 공식 X'), '공식 X 참고값 유지');
  assert.ok(!row.includes('sns-plat'), 'X 단독 모드에서는 SNS 플랫폼 값 줄 없음 (기존 그룹 합계 행 그대로)');
});

test('통합 그룹 랭킹 YT/IG/TT 하나 이상 ON: 발췌 SNS 합계 보드 — 재정렬 · 미수집 · 꺼진 플랫폼 off(opacity 0.36)', () => {
  reset();
  core.setTab('teams');
  core.setSnsSelection(['x', 'youtube', 'instagram', 'tiktok']);
  assert.equal(core.groupIsXOnly(), false);
  assert.equal(core.groupResultText(), '1,704팀 중 1,704팀 표시 · X+YT+IG+TT 기준');
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  const row = core.snsRow(love, 1, null, false, 1);
  assert.ok(row.includes('data-sns-badge="X+YT+IG+TT"'));
  assert.ok(row.includes('class="sns-plat on" data-plat="x" data-on="1"'));
  // X+IG 만 — YT/TT 는 꺼짐(off) → opacity 0.36
  core.setSnsSelection(['x', 'instagram']);
  assert.equal(core.groupResultText(), '1,704팀 중 1,649팀 표시 · X+IG 기준');
  const row2 = core.snsRow(love, 1, null, false, 1);
  assert.ok(row2.includes('class="sns-plat on" data-plat="x" data-on="1"'));
  assert.ok(row2.includes('class="sns-plat on" data-plat="instagram" data-on="1"'));
  assert.ok(/class="sns-plat off(?: uncollected)?" data-plat="youtube" data-on="0"/.test(row2));
  assert.ok(/class="sns-plat off(?: uncollected)?" data-plat="tiktok" data-on="0"/.test(row2));
  const css = read('assets/ranking.css');
  assert.ok(/\.sns-plat\.off\s*\{\s*opacity:\s*0\.36;\s*\}/.test(css), '꺼진 플랫폼 opacity 0.36');
  // TikTok 단독 — 792팀만, 재정렬
  core.setSnsSelection(['tiktok']);
  assert.equal(core.groupIsXOnly(), false);
  assert.equal(core.groupResultText(), '1,704팀 중 830팀 표시 · TikTok 기준');
  // 미수집 플랫폼은 0 이 아니라 미수집 표기
  const xonly = SNS.teams.find((t) => t.name === 'UNDO');  // X 전용 팀 대표(Pixy 는 2027-01-03 P0·P1 로 제외)
  const prow = core.snsRow(xonly, 1, null, false, 1);
  assert.equal((prow.match(/sns-plat (?:on|off) uncollected/g) || []).length, 3);
  // 다시 X 단독으로 돌아오면 그룹 합계 보드
  core.setSnsSelection(['x']);
  assert.equal(core.groupIsXOnly(), true);
  assert.equal(core.groupResultText(), '1,641팀 중 1,641팀 표시 · X 기준');
});

test('통합 그룹 랭킹 기간 컨트롤: 멤버 탭·X 단독이면 표시, YT/IG/TT 를 켜면 숨김', () => {
  reset();
  core.setTab('members');
  assert.equal(core.periodControlsVisible(), true);
  core.setTab('teams');
  assert.equal(core.periodControlsVisible(), true, 'X 단독 — 증감 기간 탭 유효');
  core.setSnsSelection(['x', 'youtube']);
  assert.equal(core.periodControlsVisible(), false, 'YT ON — SNS 합계에는 기간 증감 없음');
  core.setSnsSelection(['instagram']);
  assert.equal(core.periodControlsVisible(), false);
  core.setSnsSelection(['x']);
  assert.equal(core.periodControlsVisible(), true);
});

/* ---------- 🌐 ?tab=sns 직행 링크 — 그룹 랭킹 + 4개 SNS 모두 ON (#117937) ---------- */

test('직행 링크 ?tab=sns: 그룹 랭킹(teams) 탭 + 4개 SNS 전부 ON · =LOVE 7,145,359 · 기간 컨트롤 숨김', () => {
  const c = loadRankingCore('?tab=sns');
  assert.equal(c.getTab(), 'teams');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x', 'youtube', 'instagram', 'tiktok']);
  assert.equal(c.snsIsAllSelected(), true);
  assert.equal(c.snsSelectionLabel(), 'X+YT+IG+TT');
  c.setData(FOLLOWERS);
  c.setSnsData(SNS);
  assert.equal(c.groupIsXOnly(), false);
  assert.equal(c.groupResultText(), '1,704팀 중 1,704팀 표시 · X+YT+IG+TT 기준');
  assert.equal(c.periodControlsVisible(), false, '4개 모두 ON 이면 X 기간 탭은 숨김');
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  assert.equal(c.snsSelectedTotal(love), love.total);
  const B = c.snsBoard();
  assert.equal(B.ordered[0].name, '=LOVE');
  assert.equal(c.snsRow(love, 1, null, false, 1).includes(c.exactNumber(love.total)), true);
  assert.ok(c.snsRow(love, 1, null, false, 1).includes('data-sns-badge="X+YT+IG+TT"'));
  // JA 페이지(ranking-ja.html?tab=sns → ranking.html?tab=sns&lang=ja)
  c.setLang('ja');
  assert.equal(c.groupResultText(), '1,704組中 1,704組表示・X+YT+IG+TT基準');
  c.setLang('ko');
  // ranking-ja.html 은 쿼리(탭·sns)를 lang=ja 와 함께 넘긴다
  const JA = read('ranking-ja.html');
  assert.ok(JA.includes('window.location.search'));
  assert.ok(JA.includes('ranking.html?'));
});

test('직행 링크 #sns 해시 · 구 패널 해시(#rk-panel-sns): 그룹 랭킹 + 4개 SNS 전부 ON', () => {
  const c = loadRankingCore('', '#sns');
  assert.equal(c.getTab(), 'teams');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x', 'youtube', 'instagram', 'tiktok']);
  assert.equal(c.snsIsAllSelected(), true);
  const c2 = loadRankingCore('', '#rk-panel-sns');
  assert.equal(c2.getTab(), 'teams');
  assert.equal(c2.snsIsAllSelected(), true);
});

test('일반 접속(파라미터 없음): 기존 그대로 멤버 랭킹 탭 + X 단독 ON', () => {
  const c = loadRankingCore('');
  assert.equal(c.getTab(), 'members');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x']);
  assert.equal(c.snsIsAllSelected(), false);
  const c2 = loadRankingCore('?lang=ja');
  assert.equal(c2.getTab(), 'members');
  assert.deepEqual(Array.from(c2.snsSelectedKeys()), ['x']);
  const c3 = loadRankingCore('', '#rk-panel-members');
  assert.equal(c3.getTab(), 'members');
  assert.deepEqual(Array.from(c3.snsSelectedKeys()), ['x']);
  // ?tab=teams 는 X 단독 그대로
  const c4 = loadRankingCore('?tab=teams');
  assert.equal(c4.getTab(), 'teams');
  assert.deepEqual(Array.from(c4.snsSelectedKeys()), ['x']);
  assert.equal(c4.groupIsXOnly(), true);
});

test('보조 쿼리: ?tab=teams&sns=all · ?sns=x,yt,ig,tt · ?sns=tiktok', () => {
  let c = loadRankingCore('?tab=teams&sns=all');
  assert.equal(c.getTab(), 'teams');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x', 'youtube', 'instagram', 'tiktok']);

  c = loadRankingCore('?sns=x,yt,ig,tt');
  assert.equal(c.getTab(), 'teams', 'tab 없이 sns 만 있으면 그룹 랭킹을 연다');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x', 'youtube', 'instagram', 'tiktok']);

  c = loadRankingCore('?sns=tiktok');
  assert.equal(c.getTab(), 'teams');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['tiktok']);
  c.setData(FOLLOWERS);
  c.setSnsData(SNS);
  assert.equal(c.groupIsXOnly(), false);
  assert.equal(c.groupResultText(), '1,704팀 중 830팀 표시 · TikTok 기준');

  c = loadRankingCore('?sns=x,instagram');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x', 'instagram']);
  c = loadRankingCore('?sns=IG');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['instagram']);
  c = loadRankingCore('?sns=X%2CYT%2CIG%2CTT');
  assert.equal(c.getTab(), 'teams');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x', 'youtube', 'instagram', 'tiktok']);
  // 명시 tab=members 는 탭을 바꾸지 않고 선택만 적용
  c = loadRankingCore('?tab=members&sns=all');
  assert.equal(c.getTab(), 'members');
  assert.equal(c.snsIsAllSelected(), true);
});

test('sns 파라미터 잘못된 값 → 기본 X 단독 폴백 · parseSnsParam/isSnsTabAlias 단위', () => {
  let c = loadRankingCore('?sns=bogus');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x']);
  assert.equal(c.getTab(), 'members', '잘못된 값은 일반 접속과 같은 상태');
  c = loadRankingCore('?tab=teams&sns=bogus');
  assert.equal(c.getTab(), 'teams');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x']);
  c = loadRankingCore('?sns=');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x']);
  c = loadRankingCore('?tab=sns&sns=bogus');
  assert.deepEqual(Array.from(c.snsSelectedKeys()), ['x'], '명시 sns 값이 잘못되면 tab=sns 기본값보다 X 폴백이 우선');
  // 단위
  assert.deepEqual(Array.from(c.parseSnsParam('all')), ['x', 'youtube', 'instagram', 'tiktok']);
  assert.deepEqual(Array.from(c.parseSnsParam('4개')), ['x', 'youtube', 'instagram', 'tiktok']);
  assert.deepEqual(Array.from(c.parseSnsParam('tt')), ['tiktok']);
  assert.deepEqual(Array.from(c.parseSnsParam('twitter,yt')), ['x', 'youtube']);
  assert.deepEqual(Array.from(c.parseSnsParam('TikTok+X+IG')), ['x', 'instagram', 'tiktok']);
  assert.deepEqual(Array.from(c.parseSnsParam('x,x,yt')), ['x', 'youtube'], '중복 제거 · 키 순서 고정');
  assert.equal(c.parseSnsParam(''), null);
  assert.equal(c.parseSnsParam('bogus'), null);
  assert.equal(c.isSnsTabAlias('sns'), true);
  assert.equal(c.isSnsTabAlias('#sns'), true);
  assert.equal(c.isSnsTabAlias('teams'), false);
});

/* ---------- 🛡️ 2027-01-01 솔로 SNS 복구 — x: null(미수집) 표시 호환 ---------- */

test('솔로 복구 행은 x: null — X 단독 탭에서는 숨고, YT/IG/TT 를 켜면 X 未収集 + 실측 배지로 나온다(0 표기 금지)', () => {
  const mizuki = SNS.teams.find((t) => t.name === '夏焼雅');
  assert.ok(mizuki, '夏焼雅 recovered');
  assert.equal(mizuki.x, null);
  assert.equal(mizuki.badge, 'YT+IG+TT');
  assert.equal(mizuki.total, mizuki.youtube + mizuki.instagram + mizuki.tiktok);
  // X 단독(기본) — X 미등록 솔로는 목록에서 빠진다 (X 랭킹 1,641팀만)
  reset();
  core.setTab('sns');
  assert.equal(core.visibleSnsTeams().length, 1641);
  assert.ok(!core.visibleSnsTeams().includes(mizuki));
  assert.equal(core.snsSelectedTotal(mizuki), null);
  // YT+IG+TT 를 켜면 보인다 — X 는 未収集, 합계는 실측 3개만
  core.setSnsSelection(['youtube', 'instagram', 'tiktok']);
  assert.equal(core.snsSelectedTotal(mizuki), mizuki.youtube + mizuki.instagram + mizuki.tiktok);
  assert.ok(core.visibleSnsTeams().includes(mizuki));
  const row = core.snsRow(mizuki, core.displayRankOf(mizuki), null, false, 1);
  assert.ok(row.includes('data-sns-badge="YT+IG+TT"'));
  assert.ok(row.includes('<b>X</b> 미수집'), 'X 는 0 이 아니라 미수집');
  assert.ok(!/<b>X<\/b>\s*0[<\s]/.test(row), '0 표기 금지');
  assert.ok(row.includes(core.exactNumber(mizuki.total)));
  core.setLang('ja');
  const rowJa = core.snsRow(mizuki, core.displayRankOf(mizuki), null, false, 1);
  assert.ok(rowJa.includes('<b>X</b> 未収集'));
  core.setLang('ko');
  // X+YT — X 가 있어도 YT 만 있는 솔로(柏木由紀)가 함께 표시된다
  core.setSnsSelection(['x', 'youtube']);
  const yuki = SNS.teams.find((t) => t.name === '柏木由紀');
  assert.equal(yuki.x, null);
  assert.equal(yuki.badge, 'YT');
  assert.equal(core.snsSelectedTotal(yuki), yuki.youtube);
  assert.ok(core.visibleSnsTeams().includes(yuki));
  // 松山あおい 는 74a944af 에서 X 랭킹 편입 — x:null 복구 행이 아니라 X 포함 4대 배지
  const aoi = SNS.teams.find((t) => t.name === '松山あおい');
  assert.ok(aoi.x > 0);
  assert.equal(aoi.badge, 'X+YT+IG+TT');
  assert.ok(!aoi.soloRecovered);
  // 선택한 플랫폼 기준 빈틈없는 순위 재부여
  const B = core.snsBoard();
  const ranks = B.teams.map((t) => B.globalRank.get(t)).sort((a, b) => a - b);
  assert.equal(ranks[0], 1);
  assert.equal(ranks[ranks.length - 1], B.teams.length);
  assert.equal(new Set(ranks).size, B.teams.length);
});
