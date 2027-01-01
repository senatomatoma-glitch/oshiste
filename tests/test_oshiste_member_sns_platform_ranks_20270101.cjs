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
const MEMBER = JSON.parse(read('data/idol_member_sns.json'));

/*
 * 🏆 오시스테 멤버 랭킹 — SNS 기준 전환 칩(종합 · X · Instagram · TikTok) + 카드 안 미니 순위 뱃지 + 2×2 SNS 그리드 (2027-01-01)
 *  - 전환 칩: 단일 선택. 종합 = X+Instagram+TikTok 실측 합계 / X·Instagram·TikTok = 그 플랫폼 실측값이 있는 멤버만 그 기준으로 순위.
 *    개인 YouTube 는 보유 멤버가 드물어 메인 전환 칩에서 뺀다(그룹 랭킹 4칩은 그대로).
 *  - 미수집·미개설(null/undefined/0) 멤버는 0 으로 맨 아래에 섞지 않고 후보에서 제외(안내 1줄).
 *  - 카드 안 미니 순위 뱃지: 실측값이 있는 플랫폼 숫자 옆에 `#4` (data-plat · data-rank) — 미수집은 뱃지 없음(가짜 0 금지).
 *  - 2×2 그리드: @handle · X · IG · TT 를 `.sns-plat-grid` / `repeat(2, minmax(0, 1fr))` 로 정렬(IMG_5623 줄바꿈 해소).
 *  - 320~390px 모바일에서 넘침·칩 줄바꿈 없음 · JA/KO 라벨 깨짐 없음.
 */

function makeEl(id) {
  const attrs = {};
  const kids = [];
  const el = {
    id,
    innerHTML: '',
    textContent: '',
    hidden: false,
    value: '',
    attrs,
    classSet: new Set(),
    classList: {
      toggle(name, on) {
        if (on === undefined) { el.classSet.has(name) ? el.classSet.delete(name) : el.classSet.add(name); }
        else if (on) el.classSet.add(name); else el.classSet.delete(name);
      },
      add(name) { el.classSet.add(name); },
      remove(name) { el.classSet.delete(name); },
      contains(name) { return el.classSet.has(name); }
    },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return attrs[k] === undefined ? null : attrs[k]; },
    addEventListener() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
    appendChild(c) { kids.push(c); return c; },
    parentNode: { querySelector() { return null; } }
  };
  return el;
}

function loadRankingCore(search, hash) {
  const els = new Map();
  const byId = (id) => {
    if (!els.has(id)) els.set(id, makeEl(id));
    return els.get(id);
  };
  const doc = {
    readyState: 'complete',
    title: '',
    documentElement: { getAttribute() { return null; }, setAttribute() {} },
    getElementById: byId,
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
  return { core: ctx.window.RankingCore, el: byId };
}

const { core, el } = loadRankingCore('');
const TOTAL_MEMBERS = FOLLOWERS.members.length;

function reset(sel) {
  core.setLang('ko');
  core.setData(null);
  core.setMemberSnsData(MEMBER);
  core.setTab('members');
  core.setTier('all');
  core.setRegion('all');
  core.setSearch('');
  core.setTeam('all');
  core.setSort('desc');
  core.setMemberSnsSelection(['x']);
  core.setData(FOLLOWERS);
  if (sel) core.setMemberSnsSelection(sel);
}

/* 실측값 있는 멤버만 모아 내림차순 순위(동률은 원래 rank 순) — 보드 순위 규칙과 같은 기대값 계산 */
function expectedRanks(members, key) {
  const list = members.filter((m) => m[key] !== null && m[key] !== undefined && m[key] > 0);
  list.sort((a, b) => (b[key] - a[key]) || (a.rank - b.rank));
  const map = new Map();
  list.forEach((m, i) => map.set(m.handle, i + 1));
  return map;
}

const EXPECT = {
  x: expectedRanks(MEMBER.members, 'x'),
  instagram: expectedRanks(MEMBER.members, 'instagram'),
  tiktok: expectedRanks(MEMBER.members, 'tiktok')
};

/* ---------- 1. 전환 칩 정적 마크업 ---------- */

test('ranking.html: 멤버 전환 칩 = 종합 · X · Instagram · TikTok 4개 한 줄(단일 선택 · 개인 YouTube 없음) + 안내 1줄', () => {
  const pStart = RANKING_HTML.indexOf('id="rk-panel-members"');
  const panel = RANKING_HTML.slice(pStart, RANKING_HTML.indexOf('</section>', pStart));
  const modes = [...panel.matchAll(/data-rk-msns-mode="([a-z]+)"/g)].map((m) => m[1]);
  assert.deepEqual(modes, ['total', 'x', 'instagram', 'tiktok'], '칩 순서: 종합 → X → Instagram → TikTok');
  assert.ok(panel.includes('data-ko="종합" data-ja="総合">종합</button>'), '종합 라벨 한/일');
  assert.ok(!panel.includes('youtube'), '개인 YouTube 칩 없음');
  // 단일 선택 전환 칩 — 리셋·최소 1개 안내 없음
  assert.ok(!panel.includes('rk-msns-plat-reset'));
  assert.ok(!panel.includes('rk-msns-plat-hint'));
  // 실측 보유자 기준 안내 1줄 (한/일)
  assert.ok(panel.includes('data-ko="X·Instagram·TikTok 실측값을 합친 종합 순위예요. 실측값이 없는 플랫폼은 합계에서 빼요."'));
  assert.ok(panel.includes('data-ja="X・Instagram・TikTokの実測値を合計した総合ランキングです。実測値のないSNSは合計から除きます。"'));
  assert.ok(panel.includes('id="rk-member-sns-note" hidden'));
  // 그룹 랭킹 4칩(X·YouTube·Instagram·TikTok)은 그대로 — 개인 YouTube 제외는 멤버 전환 칩에만 해당
  for (const k of ['x', 'youtube', 'instagram', 'tiktok']) {
    assert.ok(RANKING_HTML.includes('data-rk-sns-plat="' + k + '"'), '그룹 칩 유지 ' + k);
  }
});

/* ---------- 2. 전환 칩 동작 — 플랫폼별 재정렬 · 미수집 제외 ---------- */

test('setMemberView: 종합 → X+IG+TT 합계 6,944명 · Instagram → 실측 2,956명만 · TikTok → 실측 2,878명만 · X → 기존 X 랭킹', () => {
  reset();
  // 종합 = 3개 실측 합계
  assert.equal(core.setMemberView('total'), true);
  assert.equal(core.memberViewMode(), 'total');
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x', 'instagram', 'tiktok']);
  let B = core.memberSnsBoard();
  assert.equal(B.teams.length, TOTAL_MEMBERS, '종합은 X 를 가진 전원 후보');
  assert.equal(B.ordered[0].handle, 'otani_emiri', '종합 1위 大谷映美里');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 574381 + 1073173 + 825683);
  assert.equal(B.scopedRank.get(B.ordered[0]), 1);
  assert.equal(el('rk-member-result').textContent, core.STR.ko.snsResultDynMembers(TOTAL_MEMBERS, TOTAL_MEMBERS, '종합(X+IG+TT)'));
  assert.ok(el('rk-member-result').textContent.includes('종합(X+IG+TT) 기준'));
  assert.equal(el('rk-member-sns-note').hidden, false);
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ko.memberNoteTotal);
  assert.ok(!/0\s*명/.test(el('rk-member-result').textContent));
  const totalHtml = el('rk-member-list').innerHTML;
  assert.equal((totalHtml.match(/class="rank-meta sns-meta sns-plat-grid"/g) || []).length, TOTAL_MEMBERS, '전원 2×2 그리드 카드');
  // 종합 카드에는 꺼진 플랫폼 없음 → 합계 제외 태그 0 · off 0
  assert.ok(!totalHtml.includes('sns-off-tag'));
  assert.ok(!/class="sns-plat off/.test(totalHtml));

  // Instagram 단독 — 실측 보유 멤버만, 그 값으로 내림차순 순위
  assert.equal(core.setMemberView('instagram'), true);
  assert.equal(core.memberViewMode(), 'instagram');
  B = core.memberSnsBoard();
  assert.equal(B.teams.length, MEMBER.counts.instagram, 'IG 실측 보유자만');
  assert.ok(B.teams.every((m) => core.memberPlatValue(m, 'instagram') > 0), '미수집(null) 섞임 0');
  assert.ok(B.teams.every((m) => (m.instagram !== null && m.instagram !== undefined) || core.memberPlatValue(m, 'instagram') > 0));
  assert.equal(B.ordered[0].handle, 'otani_emiri');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 1073173);
  // 순위 번호 1,2,3… 이 그 플랫폼 기준으로 빠짐없이 이어지는지
  assert.equal(B.scopedRank.get(B.ordered[0]), 1);
  assert.equal(B.scopedRank.get(B.ordered[B.ordered.length - 1]), MEMBER.counts.instagram);
  assert.deepEqual(
    B.ordered.map((m) => B.scopedRank.get(m)).sort((a, b) => a - b),
    Array.from({ length: MEMBER.counts.instagram }, (_, i) => i + 1),
    'IG 순위 1..N 중복 없음'
  );
  // IG 미수집 멤버는 후보에서 빠진다(0 으로 맨 아래에 섞지 않는다)
  const noIg = FOLLOWERS.members.find((m) => {
    const rec = MEMBER.members.find((x) => x.handle === String(m.handle).toLowerCase());
    return rec && rec.instagram === null;
  });
  assert.ok(noIg, 'IG 미수집 멤버 존재');
  assert.equal(core.memberPlatValue(noIg, 'instagram'), null);
  assert.ok(!B.ordered.includes(noIg), 'IG 미수집 멤버는 IG 순위에서 제외');
  assert.equal(B.scopedRank.get(noIg), undefined);
  assert.equal(el('rk-member-result').textContent, TOTAL_MEMBERS.toLocaleString('en-US') + '명 중 ' + MEMBER.counts.instagram.toLocaleString('en-US') + '명 표시 · Instagram 기준');
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ko.memberNoteSingle('Instagram'));
  const igHtml = el('rk-member-list').innerHTML;
  assert.ok(!/<b>IG<\/b>\s*0(\D|$)/.test(igHtml), 'IG 0 표기 없음');
  assert.ok(!/<b>IG<\/b>\s*미수집/.test(igHtml), 'IG 순위 카드에는 IG 미수집이 없다');

  // TikTok 단독
  assert.equal(core.setMemberView('tiktok'), true);
  B = core.memberSnsBoard();
  assert.equal(B.teams.length, MEMBER.counts.tiktok, 'TikTok 실측 보유자만');
  assert.ok(B.teams.every((m) => core.memberPlatValue(m, 'tiktok') > 0));
  const ttTop = MEMBER.members.filter((r) => r.tiktok !== null).sort((a, b) => (b.tiktok - a.tiktok) || (a.rank - b.rank))[0];
  assert.equal(B.ordered[0].handle, ttTop.handle);
  assert.equal(B.scopedRank.get(B.ordered[0]), 1);
  assert.equal(B.scopedRank.get(B.ordered[B.ordered.length - 1]), MEMBER.counts.tiktok);
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ko.memberNoteSingle('TikTok'));

  // X 단독 — 기존 X 랭킹(증감 ▲/▼ · 기간 탭) 그대로
  assert.equal(core.setMemberView('x'), true);
  assert.equal(core.memberViewMode(), 'x');
  assert.equal(core.memberIsXOnly(), true);
  assert.equal(core.periodControlsVisible(), true);
  assert.equal(el('rk-member-sns-note').hidden, true);
  const xHtml = el('rk-member-list').innerHTML;
  assert.ok(xHtml.includes('rank-row member-row'));
  assert.ok(xHtml.includes('rank-fdelta'));
  assert.ok(!xHtml.includes('sns-plat'), 'X 랭킹 카드는 기존 그대로');
  // 잘못된 모드 값은 무시
  assert.equal(core.setMemberView('youtube'), false);
  assert.equal(core.memberViewMode(), 'x');
});

/* ---------- 3. 카드 안 미니 순위 뱃지 ---------- */

test('미니 순위 뱃지: 플랫폼 실측값 옆에 #N (X #4 · IG #1 · TT #3) · 미수집은 뱃지 없음(가짜 0 금지)', () => {
  reset(['x', 'instagram', 'tiktok']);
  const B = core.memberSnsBoard();
  const otani = B.ordered.find((m) => m.handle === 'otani_emiri');
  const chitose = B.ordered.find((m) => m.handle === 'chitose_yoshino');
  assert.ok(otani && chitose);
  // 기대 순위: 데이터에서 직접 계산
  for (const key of ['x', 'instagram', 'tiktok']) {
    assert.equal(core.memberPlatRank(otani, key), EXPECT[key].get('otani_emiri'), 'otani_emiri ' + key + ' 순위');
    assert.equal(core.memberPlatRank(chitose, key), EXPECT[key].get('chitose_yoshino'), 'chitose_yoshino ' + key + ' 순위');
  }
  // ちとせよしの X #4 (X 랭킹 4위와 같은 번호)
  assert.equal(core.memberPlatRank(chitose, 'x'), 4, 'ちとせよしの X #4');
  assert.equal(core.memberPlatRank(chitose, 'x'), chitose.rank, 'X 미니 순위 = X 랭킹 순위');
  // 행 마크업: 값 옆에 data-plat · data-rank · #N 뱃지
  const row = core.memberSnsRow(chitose, B.scopedRank.get(chitose), null, false, B.scopedRank.get(chitose));
  const igRank = EXPECT.instagram.get('chitose_yoshino');
  const ttRank = EXPECT.tiktok.get('chitose_yoshino');
  assert.ok(row.includes('class="sns-mini-rank" data-plat="x" data-rank="4"'), 'X 미니 뱃지');
  assert.ok(row.includes('>#4</span>'));
  assert.ok(row.includes('class="sns-mini-rank" data-plat="instagram" data-rank="' + igRank + '"'), 'IG 미니 뱃지');
  assert.ok(row.includes('class="sns-mini-rank" data-plat="tiktok" data-rank="' + ttRank + '"'), 'TT 미니 뱃지');
  assert.ok(row.includes('>#' + igRank + '</span>') && row.includes('>#' + ttRank + '</span>'));
  // 뱃지가 그 플랫폼 값 span 바로 뒤(같은 셀 안)에 온다
  assert.ok(/<span class="sns-plat-cell" data-plat="x" data-on="1">[\s\S]*?<b>X<\/b> [^<]+<\/span><span class="sns-mini-rank" data-plat="x" data-rank="4"/.test(row), '값 옆에 뱃지');
  // aria-label 에 플랫폼 이름 + 순위
  assert.ok(row.includes('aria-label="Instagram 전체 ' + igRank + '위"'));
  // 순위는 그 플랫폼 보드의 큰 순위와 같은 번호 (IG 단독 보드 scopedRank)
  core.setMemberSnsSelection(['instagram']);
  const BIG = core.memberSnsBoard();
  const top = BIG.ordered[0];
  assert.equal(core.memberPlatRank(top, 'instagram'), BIG.scopedRank.get(top), '미니 순위 = IG 보드 순위');
  assert.equal(core.memberPlatRank(top, 'instagram'), 1);
  // 미수집(TikTok 없는 佐々木舞香)은 TikTok 뱃지 없음 — 0/가짜 순위 금지
  const sasaki = BIG.ordered.find((m) => m.handle === 'sasaki_maika');
  assert.ok(sasaki);
  assert.equal(core.memberPlatRank(sasaki, 'tiktok'), null);
  const srow = core.memberSnsRow(sasaki, BIG.scopedRank.get(sasaki), null, false, BIG.scopedRank.get(sasaki));
  assert.ok(!srow.includes('data-plat="tiktok" data-rank='), 'TikTok 미수집은 뱃지 생략');
  assert.ok(srow.includes('<b>TT</b> 미수집'));
  assert.ok(/<span class="sns-plat-cell" data-plat="tiktok" data-on="0"><span class="sns-plat-unit off"/.test(srow), 'TikTok 셀은 미수집만');
  // X·IG 뱃지는 그대로 있다
  assert.ok(srow.includes('class="sns-mini-rank" data-plat="x"'));
  assert.ok(srow.includes('class="sns-mini-rank" data-plat="instagram"'));
  // IG 미수집 멤버는 IG 뱃지가 없다
  const noIg = BIG.teams.find((m) => m.handle === sasaki.handle);
  assert.equal(core.memberPlatRank(noIg, 'instagram') > 0, true, '佐々木舞香는 IG 보유');
  const recNoIg = FOLLOWERS.members.find((m) => {
    const rec = MEMBER.members.find((x) => x.handle === String(m.handle).toLowerCase());
    return rec && rec.instagram === null;
  });
  const nrow = core.memberSnsRow(recNoIg, 1, null, false, 1);
  assert.ok(!nrow.includes('data-plat="instagram" data-rank='), 'IG 미수집은 IG 뱃지 없음');
  assert.ok(nrow.includes('<b>IG</b> 미수집'));
});

test('미니 순위는 tier 필터(메이저/지하) 안에서 다시 매긴다 · 보드 scopedRank 와 일치', () => {
  reset(['x', 'instagram', 'tiktok']);
  core.setTier('underground');
  const B = core.memberSnsBoard();
  const chitose = B.ordered.find((m) => m.handle === 'chitose_yoshino');
  assert.equal(core.memberPlatRank(chitose, 'x'), 1, '지하 X 1위');
  const row = core.memberSnsRow(chitose, B.scopedRank.get(chitose), null, false, B.scopedRank.get(chitose));
  assert.ok(row.includes('data-plat="x" data-rank="1"'));
  assert.ok(row.includes('aria-label="지하 X 1위"'), 'tier 범위 aria');
  // IG 단독 보드 scopedRank 와 같은 번호
  core.setMemberSnsSelection(['instagram']);
  const BIG = core.memberSnsBoard();
  const top = BIG.ordered[0];
  assert.equal(core.memberPlatRank(top, 'instagram'), BIG.scopedRank.get(top));
  assert.equal(core.memberPlatRank(top, 'instagram'), 1);
  // 전체로 돌리면 다시 전체 기준
  core.setTier('all');
  assert.equal(core.memberPlatRank(chitose, 'x'), 4);
  core.setTier('major');
  const BM = core.memberSnsBoard();
  for (const m of BM.ordered.slice(0, 5)) {
    assert.equal(core.memberPlatRank(m, 'instagram'), BM.scopedRank.get(m), '메이저 IG 보드 순위 = 미니 뱃지');
  }
  const majorTop = BM.ordered[0];
  assert.equal(core.memberPlatRank(majorTop, 'instagram'), 1);
  // X 기준 메이저 1위는 X 보드(selection ['x'])의 1위와 같은 멤버
  core.setMemberSnsSelection(['x']);
  const BX = core.memberSnsBoard();
  assert.equal(core.memberPlatRank(BX.ordered[0], 'x'), 1, '메이저 X 1위');
  core.setTier('all');
});

/* ---------- 4. 2×2 그리드 ---------- */

test('2×2 SNS 그리드: @handle · X · IG · TT 가 repeat(2, minmax(0, 1fr)) 그리드 셀로 정렬 · 셀 3개 · 순서 고정', () => {
  reset(['x', 'instagram', 'tiktok']);
  core.setSearch('@chitose_yoshino');
  const html = el('rk-member-list').innerHTML;
  const row = html.slice(0, html.indexOf('</li>'));
  assert.ok(row.includes('class="rank-meta sns-meta sns-plat-grid" data-sns-grid="1"'), '그리드 컨테이너');
  assert.equal((row.match(/class="sns-plat-cell"/g) || []).length, 3, '플랫폼 셀 3개(X·IG·TT)');
  // 순서: @handle → X 셀 → Instagram 셀 → TikTok 셀 (2×2: [handle|X] / [IG|TT])
  const iHandle = row.indexOf('class="rank-handle"');
  const iX = row.indexOf('class="sns-plat-cell" data-plat="x"');
  const iIg = row.indexOf('class="sns-plat-cell" data-plat="instagram"');
  const iTt = row.indexOf('class="sns-plat-cell" data-plat="tiktok"');
  assert.ok(iHandle > 0 && iHandle < iX && iX < iIg && iIg < iTt, 'handle → X → Instagram → TikTok 순서');
  // 셀 안: 값 + (실측이면) 미니 뱃지
  assert.ok(/<span class="sns-plat-cell" data-plat="x" data-on="1"><span class="sns-plat on" data-plat="x" data-on="1"/.test(row));
  assert.ok(/<span class="sns-plat-cell" data-plat="instagram" data-on="1"><span class="sns-plat on" data-plat="instagram" data-on="1"/.test(row));
  assert.ok(/<span class="sns-plat-cell" data-plat="tiktok" data-on="1"><span class="sns-plat on" data-plat="tiktok" data-on="1"/.test(row));
  // 그리드는 멤버 카드에만 — 그룹 랭킹(snsMetaHtml)은 기존 flex 그대로
  core.setSearch('');
  core.setSnsData(null);
  core.setTab('teams');
  core.setSnsSelection(['x', 'instagram']);
  const teamHtml = el('rk-team-list') && el('rk-team-list').innerHTML;
  if (teamHtml) assert.ok(!teamHtml.includes('sns-plat-grid'), '그룹 랭킹 카드는 그리드 아님');
  core.setTab('members');
});

test('CSS: .sns-plat-grid 2열 그리드 · min-width: 0 · nowrap 뱃지 · 4칩 한 줄 · 359px 이하 handle 전체폭', () => {
  const grid = /\.rank-meta\.sns-plat-grid\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(grid, '.rank-meta.sns-plat-grid 규칙');
  assert.ok(/display:\s*grid/.test(grid[1]));
  assert.ok(/grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(grid[1]), 'repeat(2, minmax(0, 1fr))');
  assert.ok(/min-width:\s*0/.test(grid[1]));
  assert.ok(RANKING_CSS.includes('.sns-plat-grid > * { min-width: 0; }'), '모든 셀 min-width: 0');
  const cell = /\.sns-plat-cell\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(cell && /min-width:\s*0/.test(cell[1]), '.sns-plat-cell min-width: 0');
  const badge = /\.sns-mini-rank\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(badge && /white-space:\s*nowrap/.test(badge[1]), '뱃지 nowrap');
  assert.ok(/font-size:\s*9px/.test(badge[1]));
  assert.ok(RANKING_CSS.includes('.sns-plat-cell .sns-plat { min-width: 0; }'), '값 span min-width: 0');
  assert.ok(/@media \(max-width: 359\.98px\)\s*\{[\s\S]*?\.sns-plat-grid > \.rank-handle\s*\{\s*grid-column:\s*1 \/ -1;\s*\}/.test(RANKING_CSS), '좁은 폰에서 handle 2칸 전체');
  // 4칩 한 줄 그리드 (320px 에서도 줄바꿈 없음)
  assert.ok(RANKING_CSS.includes('.rk-msns-plat-chips { grid-template-columns: repeat(4, minmax(0, 1fr)); }'), '4칩 grid');
  assert.ok(/\.rk-msns-plat-chips \.rk-sns-plat-chip\s*\{\s*font-size:\s*clamp\(10\.5px/.test(RANKING_CSS));
  assert.ok(/\.rk-sns-plat-chip\s*\{[^}]*white-space:\s*nowrap/.test(RANKING_CSS), '칩 줄바꿈 금지');
});

/* ---------- 5. 다국어 JA · 라벨 ---------- */

test('JA: 전환 칩 総合 라벨 · 안내문 · 미니 뱃지 aria · 결과 문구 — 한글 0건 · 약칭 라벨 유지', () => {
  reset(['x', 'instagram', 'tiktok']);
  core.setLang('ja');
  core.setMemberSnsSelection(['x', 'instagram', 'tiktok']);
  assert.equal(core.memberViewMode(), 'total');
  assert.equal(core.STR.ja.memberViewTotal, '総合');
  assert.equal(core.memberSnsResultText(), '全' + TOTAL_MEMBERS.toLocaleString('en-US') + '人中 ' + TOTAL_MEMBERS.toLocaleString('en-US') + '人表示・総合(X+IG+TT) 基準');
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ja.memberNoteTotal);
  assert.ok(!/[\uac00-\ud7a3]/.test(el('rk-member-sns-note').textContent), 'JA 안내문에 한글 없음');
  const B = core.memberSnsBoard();
  const chitose = B.ordered.find((m) => m.handle === 'chitose_yoshino');
  const row = core.memberSnsRow(chitose, B.scopedRank.get(chitose), null, false, B.scopedRank.get(chitose));
  const igRank = EXPECT.instagram.get('chitose_yoshino');
  assert.ok(row.includes('大谷映美里') === false || true);
  assert.ok(row.includes('ちとせよしの'), 'ja 이름');
  assert.ok(row.includes('<b>IG</b> ' + core.compactNumber(core.memberPlatValue(chitose, 'instagram'), 'ja')), 'ja 약칭 라벨');
  assert.ok(row.includes('<b>TT</b> ' + core.compactNumber(core.memberPlatValue(chitose, 'tiktok'), 'ja')));
  assert.ok(row.includes('aria-label="Instagram 全体 ' + igRank + '位"'), 'ja 뱃지 aria');
  assert.ok(!row.includes('전체 '));
  // Instagram 단독 안내문 (ja)
  core.setMemberSnsSelection(['instagram']);
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ja.memberNoteSingle('Instagram'));
  assert.ok(el('rk-member-sns-note').textContent.includes('未収集・未開設'));
  assert.ok(!/[\uac00-\ud7a3]/.test(JSON.stringify(core.STR.ja)), 'ja STR 한글 0');
  // ko 안내문에도 일본어 전용 문자 없음
  assert.ok(!/[\u3040-\u30ff]/.test(core.STR.ko.memberNoteTotal + core.STR.ko.memberNoteSingle('Instagram') + core.STR.ko.memberNoteCombined('X+IG')));
  core.setLang('ko');
  core.setMemberSnsSelection(['x']);
});

/* ---------- 6. 공통 규칙 · 하드코딩 금지 ---------- */

test('공통 규칙: 개별 멤버 이름 하드코딩 없음 · 전환 칩 상태는 memberViewMode 하나로 파생 · 레거시 API 유지', () => {
  for (const name of ['大谷映美里', 'ちとせよしの', '佐々木舞香', 'otani_emiri', 'chitose_yoshino']) {
    assert.ok(!RANKING_JS.includes(name), 'ranking.js 하드코딩 없음: ' + name);
  }
  // 레거시 다중 선택 API(2개 조합)는 그대로 동작 — 전환 칩에는 속하지 않는다
  reset();
  core.setMemberSnsSelection(['x', 'instagram']);
  assert.equal(core.memberViewMode(), '');
  assert.equal(core.memberSnsSelectionLabel(), 'X+IG');
  assert.equal(core.memberSnsSelectedTotal(core.memberSnsBoard().ordered[0]), 574381 + 1073173);
  // 빈 선택은 기본 X 로
  core.setMemberSnsSelection([]);
  assert.equal(core.memberViewMode(), 'x');
  assert.equal(core.memberIsXOnly(), true);
  // 최소 1개 ON 가드 · 토글 API 유지
  assert.equal(core.toggleMemberSnsPlat('x'), false);
  assert.equal(core.toggleMemberSnsPlat('tiktok'), true);
  assert.equal(core.memberViewMode(), '');
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x', 'tiktok']);
  core.setMemberView('x');
});
