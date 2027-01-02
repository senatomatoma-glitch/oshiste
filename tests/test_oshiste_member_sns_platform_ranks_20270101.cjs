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
const MEMBER = JSON.parse(read('data/idol_member_sns_web.json'));

/*
 * 🏆 오시스테 멤버 랭킹 — SNS 멀티 토글 복원 + 미니 순위 뱃지 + 2×2 그리드 + 合計外 미꺾임 + 뱃지 색 (2027-01-01)
 *  - 칩: 2026-12-31 #118129 그대로 [X] [Instagram] [TikTok] 자유 토글 + [3개 모두 더하기] 리셋 (개인 YouTube 없음).
 *    단독(X/IG/TT)은 그 플랫폼 실측 보유자만, 2개 이상 ON 이면 선택 실측값 합산·재순위.
 *  - 카드 안 미니 순위 뱃지 `#N`(data-plat · data-rank) — 실측값 있는 플랫폼만(미수집은 생략, 가짜 0 금지).
 *  - IMG_5634: 멤버 카드 2×2 칸에서 꺼진 플랫폼의 `合計外 / 합계 제외` 알약을 뺐다(알약이 #3 을 다음 줄로 꺾던 원인).
 *    대신 흐림(off) + title/aria-label 로 합계 제외를 알리고 값+뱃지는 한 줄(nowrap). 그룹 랭킹 알약은 유지.
 *  - 상단 안내문 `掲載しま / す。` 외톨이 줄바꿈 — noteWrapHtml 문구 단위 nowrap span(NOTE_PHRASES)으로 방지.
 *  - 미니 뱃지 플랫폼별 파스텔 색: X=슬레이트 · Instagram=로즈 핑크 · TikTok=민트/틸 + 꺼진 칸은 grayscale 감쇄.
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

/* ---------- 1. 멀티 토글 칩 복원 · 정적 마크업 ---------- */

test('ranking.html: 멤버 SNS 칩 = 멀티 토글 [X][Instagram][TikTok](기본 X만 ON) + [3개 모두 더하기] 리셋 · 단일 선택(종합 칩) 아님 · 그룹 4칩 그대로', () => {
  const pStart = RANKING_HTML.indexOf('id="rk-panel-members"');
  const panel = RANKING_HTML.slice(pStart, RANKING_HTML.indexOf('</section>', pStart));
  // 3칩 — 자유 토글(단일 선택 아님): X 기본 ON, Instagram/TikTok 기본 OFF
  assert.ok(/<button class="rk-sns-plat-chip active" type="button" data-rk-msns-plat="x" aria-pressed="true">X<\/button>/.test(panel), 'X 기본 ON');
  for (const k of ['instagram', 'tiktok']) {
    const re = new RegExp('<button class="rk-sns-plat-chip" type="button" data-rk-msns-plat="' + k + '" aria-pressed="false">', 'i');
    assert.ok(re.test(panel), k + ' 기본 OFF');
  }
  assert.equal((panel.match(/data-rk-msns-plat="/g) || []).length, 3, '멤버 칩은 딱 3개(개인 YouTube 없음)');
  assert.ok(!panel.includes('data-rk-msns-mode='), '단일 선택 전환 칩(종합 등) 없음');
  assert.ok(!panel.includes('>종합<') && !panel.includes('>総合<'), '종합 칩 없음');
  // 리셋 + 최소 1개 안내
  assert.ok(panel.includes('id="rk-msns-plat-reset"'), '3개 모두 더하기 리셋 버튼');
  assert.ok(panel.includes('>3개 모두 더하기</button>'), '리셋 라벨');
  assert.ok(panel.includes('id="rk-msns-plat-hint"'));
  assert.ok(panel.includes('id="rk-msns-plat-bar"'));
  assert.ok(panel.includes('class="rk-sns-plat-chips rk-msns-plat-chips"'));
  assert.ok(panel.includes('id="rk-member-sns-note" hidden'));
  // 안내문(조합) — 2026-12-31 그대로
  assert.ok(RANKING_HTML.includes("data-ko=\"선택한 SNS 실측값만 더해 순위를 계산해요. '미수집'은 합계에서 빠져요.\""));
  assert.ok(RANKING_HTML.includes('data-ja="選んだSNSの実測値だけを合計して順位を計算します。「未収集」は合計外です。"'));
  // 칩 바는 멤버 패널 최상단(.rk-controls 위)
  const barPos = RANKING_HTML.indexOf('id="rk-msns-plat-bar"');
  const ctrlPos = RANKING_HTML.indexOf('class="rk-controls"');
  assert.ok(pStart < barPos && barPos < ctrlPos);
  // 그룹 랭킹 4칩(data-rk-sns-plat)은 그대로
  for (const k of ['x', 'youtube', 'instagram', 'tiktok']) {
    assert.ok(RANKING_HTML.includes('data-rk-sns-plat="' + k + '"'), 'group chip ' + k);
  }
  // 에셋 버전 bump
  assert.ok(RANKING_HTML.includes('assets/ranking.js?v=20270102b'));
  assert.ok(RANKING_HTML.includes('assets/ranking.css?v=20270101b'));
  assert.ok(!RANKING_HTML.includes('assets/ranking.js?v=20270101a'));
  // 상태 기본값 X만 ON
  const c = loadRankingCore('').core;
  assert.deepEqual(Array.from(c.memberSnsSelectedKeys()), ['x']);
  assert.equal(c.memberIsXOnly(), true);
  assert.equal(c.memberSnsSelectionLabel(), 'X');
  // 단일 선택 헬퍼 잔재 없음
  assert.ok(!RANKING_JS.includes('data-rk-msns-mode'));
  assert.ok(!RANKING_JS.includes('MEMBER_VIEW_MODES'));
  assert.ok(!RANKING_JS.includes('memberViewMode'));
  assert.ok(!RANKING_JS.includes('memberNoteTotal'));
});

/* ---------- 2. 멀티 토글 조합 — 전부 가능·정확 합산·미수집 제외 ---------- */

test('멀티 토글: X+IG · X+TT · IG+TT · X+IG+TT 전부 가능 — 선택 실측값 합산·재순위 · 단독 IG/TT 는 실측 보유자만', () => {
  reset();
  // X + Instagram
  core.setMemberSnsSelection(['x', 'instagram']);
  let B = core.memberSnsBoard();
  assert.equal(B.teams.length, TOTAL_MEMBERS);
  assert.equal(B.ordered[0].handle, 'otani_emiri');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 574381 + 1073173);
  assert.equal(el('rk-member-result').textContent, TOTAL_MEMBERS.toLocaleString('en-US') + '명 중 ' + TOTAL_MEMBERS.toLocaleString('en-US') + '명 표시 · X+IG 기준');
  assert.equal(el('rk-member-sns-note').hidden, false);
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ko.memberNoteCombined());
  assert.ok(/X\+IG/.test(el('rk-member-result').textContent));

  // X + TikTok — 내림차순 정렬·합산 확인(값은 데이터에서 동적 계산)
  core.setMemberSnsSelection(['x', 'tiktok']);
  B = core.memberSnsBoard();
  assert.equal(B.teams.length, TOTAL_MEMBERS, 'X 는 전원 보유');
  const xt = MEMBER.members.filter((r) => r.tiktok !== null)
    .map((r) => ({ handle: r.handle, sum: r.x + r.tiktok }))
    .sort((a, b) => b.sum - a.sum);
  assert.equal(B.ordered[0].handle, xt[0].handle, 'X+TT 1위');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), xt[0].sum);
  assert.equal(core.memberSnsSelectionLabel(), 'X+TT');
  assert.ok(el('rk-member-result').textContent.includes('· X+TT 기준'));

  // Instagram + TikTok (X 꺼짐) — IG 또는 TT 실측이 하나라도 있는 멤버만 후보
  core.setMemberSnsSelection(['instagram', 'tiktok']);
  B = core.memberSnsBoard();
  const measuredEither = MEMBER.members.filter((r) => r.instagram !== null || r.tiktok !== null);
  assert.equal(B.teams.length, measuredEither.length, 'IG·TT 둘 중 하나라도 실측 있는 멤버만');
  assert.ok(B.teams.every((m) => core.memberPlatValue(m, 'instagram') !== null || core.memberPlatValue(m, 'tiktok') !== null));
  const itTop = measuredEither.map((r) => ({ h: r.handle, sum: (r.instagram || 0) + (r.tiktok || 0) })).sort((a, b) => b.sum - a.sum)[0];
  assert.equal(B.ordered[0].handle, itTop.h, 'IG+TT 1위');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), itTop.sum);
  assert.equal(core.memberSnsSelectionLabel(), 'IG+TT');
  assert.equal(core.memberSnsResultLabel(), 'IG+TT');
  assert.ok(el('rk-member-result').textContent.includes('· IG+TT 기준'));
  // IG+TT 카드: X 칸은 꺼짐(off), IG 칸은 실측 없으면 미수집 — IG 1위(大谷映美里)는 셋 다 실측 보유
  const rowIT = core.memberSnsRow(B.ordered[0], 1, null, false, 1);
  assert.ok(rowIT.includes('data-sns-badge="IG+TT"'));
  assert.ok(rowIT.includes('data-sns-sel="instagram+tiktok"'));
  assert.ok(rowIT.includes('class="sns-plat-cell" data-plat="x" data-on="0"'));
  assert.ok(rowIT.includes('class="sns-plat on" data-plat="instagram" data-on="1"'));
  assert.ok(rowIT.includes('class="sns-plat on" data-plat="tiktok" data-on="1"'));

  // X+Instagram+TikTok — 3개 모두 더하기
  core.setMemberSnsSelection(['x', 'instagram', 'tiktok']);
  assert.equal(core.memberSnsIsAllSelected(), true);
  assert.equal(core.memberSnsSelectionLabel(), 'X+IG+TT');
  B = core.memberSnsBoard();
  assert.equal(B.teams.length, TOTAL_MEMBERS);
  assert.equal(B.ordered[0].handle, 'otani_emiri');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 574381 + 1073173 + 825683);
  assert.equal(core.memberSnsSelectedBadge(B.ordered[0]), 'X+IG+TT');
  assert.equal(el('rk-member-result').textContent, TOTAL_MEMBERS.toLocaleString('en-US') + '명 중 ' + TOTAL_MEMBERS.toLocaleString('en-US') + '명 표시 · X+IG+TT 기준');
  assert.equal(core.memberSnsResultLabel(), 'X+IG+TT');
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ko.memberNoteCombined());
  assert.ok(!el('rk-member-result').textContent.includes('종합'), '종합 라벨 없음(멀티 토글)');

  // Instagram 단독 — IG 실측 보유자만, IG 값으로 순위
  core.setMemberSnsSelection(['instagram']);
  assert.equal(core.memberSnsSelectionLabel(), 'Instagram');
  B = core.memberSnsBoard();
  assert.equal(B.teams.length, MEMBER.counts.instagram, 'IG 실측 보유자만');
  assert.ok(B.teams.every((m) => core.memberPlatValue(m, 'instagram') > 0), '미수집(null) 섞임 0');
  assert.equal(B.ordered[0].handle, 'otani_emiri');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 1073173);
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
  core.setMemberSnsSelection(['tiktok']);
  B = core.memberSnsBoard();
  assert.equal(B.teams.length, MEMBER.counts.tiktok, 'TikTok 실측 보유자만');
  assert.ok(B.teams.every((m) => core.memberPlatValue(m, 'tiktok') > 0));
  const ttTop = MEMBER.members.filter((r) => r.tiktok !== null).sort((a, b) => (b.tiktok - a.tiktok) || (a.rank - b.rank))[0];
  assert.equal(B.ordered[0].handle, ttTop.handle);
  assert.equal(B.scopedRank.get(B.ordered[0]), 1);
  assert.equal(B.scopedRank.get(B.ordered[B.ordered.length - 1]), MEMBER.counts.tiktok);
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ko.memberNoteSingle('TikTok'));
  assert.equal(el('rk-member-result').textContent, TOTAL_MEMBERS.toLocaleString('en-US') + '명 중 ' + MEMBER.counts.tiktok.toLocaleString('en-US') + '명 표시 · TikTok 기준');

  // X 단독 — 기존 X 랭킹(증감 ▲/▼ · 기간 탭) 그대로
  core.setMemberSnsSelection(['x']);
  assert.equal(core.memberIsXOnly(), true);
  assert.equal(core.periodControlsVisible(), true);
  assert.equal(el('rk-member-sns-note').hidden, true);
  const xHtml = el('rk-member-list').innerHTML;
  assert.ok(xHtml.includes('rank-row member-row'));
  assert.ok(xHtml.includes('rank-fdelta'));
  assert.ok(!xHtml.includes('sns-plat'), 'X 랭킹 카드는 기존 그대로');
});

/* ---------- 3. 카드 안 미니 순위 뱃지 ---------- */

test('미니 순위 뱃지: 플랫폼 실측값 옆에 #N (X · IG · TT) · 미수집은 뱃지 없음(가짜 0 금지)', () => {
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
  assert.ok(/<span class="sns-plat-cell" data-plat="tiktok" data-on="0"><span class="sns-plat off uncollected" data-plat="tiktok" data-on="0" title="TikTok 미수집"><b>TT<\/b> 미수집<\/span><\/span>/.test(srow), 'TikTok 셀은 미수집만(알약·단위 랩 없음)');
  // X·IG 뱃지는 그대로 있다
  assert.ok(srow.includes('class="sns-mini-rank" data-plat="x"'));
  assert.ok(srow.includes('class="sns-mini-rank" data-plat="instagram"'));
  // IG 미수집 멤버는 IG 뱃지가 없다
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

/* ---------- 4. 2×2 그리드 + 合計外 미꺾임 (IMG_5634) ---------- */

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

test('IMG_5634 合計外 미꺾임: 멤버 카드 꺼진 칸은 알약 없이 값+미니 뱃지 한 줄(nowrap) · 흐림 + title/aria-label 합계 제외 · 그룹 알약은 유지', () => {
  // Instagram 단독(IMG_5634 와 같은 화면)
  reset(['instagram']);
  const B = core.memberSnsBoard();
  const top = B.ordered[0];
  assert.equal(top.handle, 'otani_emiri');
  const row = core.memberSnsRow(top, 1, null, false, 1);
  assert.ok(!row.includes('sns-off-tag'), '멤버 카드에 合計外 알약 없음');
  assert.ok(!row.includes('sns-plat-unit'), '멤버 카드에 알약 단위 랩 없음');
  assert.ok(!row.includes('data-sns-off='));
  // 꺼진 X: 흐림(off) + title/aria-label 에 합계 제외 — 값 span 바로 뒤에 #N 뱃지가 같은 셀 안에 붙는다
  const xv = core.memberPlatValue(top, 'x');
  const xRank = core.memberPlatRank(top, 'x');
  const xTitle = 'X ' + core.exactNumber(xv) + ' · 합계 제외';
  assert.ok(row.includes(
    '<span class="sns-plat-cell" data-plat="x" data-on="0">' +
    '<span class="sns-plat off" data-plat="x" data-on="0" title="' + xTitle + '" aria-label="' + xTitle + '"><b>X</b> ' + core.compactNumber(xv, 'ko') + '</span>' +
    '<span class="sns-mini-rank" data-plat="x" data-rank="' + xRank + '"'
  ), 'X 값(off·title/aria 합계 제외) + #N 뱃지가 한 셀에 바로 붙는다');
  // 꺼진 TT 도 같다 — 大谷映美里는 TT 값이 있어 off(미수집 아님)
  const tv = core.memberPlatValue(top, 'tiktok');
  const tRank = core.memberPlatRank(top, 'tiktok');
  const tTitle = 'TikTok ' + core.exactNumber(tv) + ' · 합계 제외';
  assert.ok(row.includes(
    '<span class="sns-plat-cell" data-plat="tiktok" data-on="0">' +
    '<span class="sns-plat off" data-plat="tiktok" data-on="0" title="' + tTitle + '" aria-label="' + tTitle + '"><b>TT</b> ' + core.compactNumber(tv, 'ko') + '</span>' +
    '<span class="sns-mini-rank" data-plat="tiktok" data-rank="' + tRank + '"'
  ), 'TT 값 + #N 뱃지 한 셀');
  // 켜진 IG 칸은 title 에 합계 제외 없음
  assert.ok(row.includes('<span class="sns-plat on" data-plat="instagram" data-on="1" title="Instagram ' + core.exactNumber(core.memberPlatValue(top, 'instagram')) + '">'), '켜진 IG title 그대로');
  assert.ok(!row.includes('data-sns-off="instagram"'));
  assert.ok(row.includes('class="sns-plat-cell" data-plat="instagram" data-on="1"'));

  // TikTok 단독에서도 꺼진 X·IG 모두 알약 0
  reset(['tiktok']);
  const BT = core.memberSnsBoard();
  const trow = core.memberSnsRow(BT.ordered[0], 1, null, false, 1);
  assert.ok(!trow.includes('sns-off-tag') && !trow.includes('sns-plat-unit'));
  assert.equal((trow.match(/data-sns-off=/g) || []).length, 0);
  // X+IG 조합에서도 꺼진 TT 알약 0
  reset(['x', 'instagram']);
  const B2 = core.memberSnsBoard();
  const r2 = core.memberSnsRow(B2.ordered[0], 1, null, false, 1);
  assert.ok(!r2.includes('sns-off-tag'));
  assert.ok(r2.includes(' · 합계 제외"'), '조합에서도 꺼진 플랫폼 title 에 합계 제외');

  // JA — 合計外 를 title/aria-label 로
  reset(['instagram']);
  core.setLang('ja');
  core.setMemberSnsSelection(['instagram']);
  const J = core.memberSnsBoard();
  const jTop = J.ordered[0];
  const jrow = core.memberSnsRow(jTop, 1, null, false, 1);
  assert.ok(!jrow.includes('sns-off-tag') && !jrow.includes('합계 제외'));
  const jx = core.memberPlatValue(jTop, 'x');
  assert.ok(jrow.includes('title="X ' + core.exactNumber(jx) + ' · 合計外"'), 'JA title 合計外');
  assert.ok(jrow.includes('aria-label="X ' + core.exactNumber(jx) + ' · 合計外"'), 'JA aria-label 合計外');
  assert.ok(jrow.includes('<b>X</b> ' + core.compactNumber(jx, 'ja')));
  core.setLang('ko');
  core.setMemberSnsSelection(['x']);

  // 그룹 랭킹(opts 없음)은 기존처럼 값 옆에 合計外/합계 제외 알약 유지 — 회귀 없음
  core.setLang('ko');
  const pTt = { key: 'tiktok', label: 'TikTok', field: 'tiktok' };
  const groupOff = core.snsPlatHtml(pTt, 825683, false, core.STR.ko);
  assert.ok(groupOff.includes('<span class="sns-off-tag" data-sns-off="tiktok">합계 제외</span>'), '그룹 알약 유지(ko)');
  assert.ok(core.snsPlatHtml(pTt, 825683, false, core.STR.ja).includes('<span class="sns-off-tag" data-sns-off="tiktok">合計外</span>'), '그룹 알약 유지(ja)');

  // CSS — 셀은 한 줄 고정(nowrap), 알약은 그룹용 규칙으로만 남는다
  const cell = /\.sns-plat-cell\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(cell, '.sns-plat-cell 규칙');
  assert.ok(/display:\s*flex/.test(cell[1]) && /flex-wrap:\s*nowrap/.test(cell[1]), 'flex-wrap: nowrap — 값+뱃지 한 줄');
  assert.ok(/white-space:\s*nowrap/.test(cell[1]), '셀 white-space: nowrap');
  assert.ok(/min-height:\s*15px/.test(cell[1]), '셀 min-height: 15px — 미수집(뱃지 없는) 칸도 같은 높이(높이 칼정렬)');
  // 미수집 점선 밑줄은 border-bottom 이 아니라 배경 점선 — 1px 테두리가 행 높이를 키워 카드 높이가 엇갈리던 것을 막는다
  const unc = /\.sns-plat\.uncollected\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(unc && /background-image:\s*repeating-linear-gradient/.test(unc[1]), '미수집 밑줄 = 배경 점선');
  assert.ok(unc && !/border-bottom/.test(unc[1]), '미수집 border-bottom 제거(행 높이 고정)');
  assert.ok(!/\.sns-plat-cell\s*\{[^}]*flex-wrap:\s*wrap/.test(RANKING_CSS), '멤버 셀 flex-wrap: wrap 없음');
  assert.ok(/\.sns-plat-cell \.sns-plat \{ min-width: 0; \}/.test(RANKING_CSS), '값 span min-width: 0');
  assert.ok(/@media \(max-width: 359\.98px\)\s*\{[\s\S]*?\.sns-plat-cell \{ gap: 0 2px; \}/.test(RANKING_CSS), '좁은 폰에서도 nowrap 유지·간격만 축소');
  assert.ok(/@media \(max-width: 359\.98px\)\s*\{[\s\S]*?\.sns-mini-rank \{ font-size: 8px; padding: 0 3px; \}/.test(RANKING_CSS));
});

/* ---------- 5. 상단 안내문 줄바꿈 (IMG_5634) ---------- */

test('안내문 줄바꿈: JA 단독 안내문 `掲載します。` 외톨이 방지 — noteWrapHtml 문구 단위 nowrap · 동적 안내문에도 적용', () => {
  // JA 단독 문구가 NOTE_PHRASES 에 문구 단위로 등록 — `掲載しま / す。` 로 갈라지지 않는다
  for (const label of ['Instagram', 'TikTok']) {
    const jaText = core.STR.ja.memberNoteSingle(label);
    const jaHtml = core.noteWrapHtml(jaText);
    assert.ok(jaHtml.includes('<span class="rk-nb">掲載します。</span>'), label + ' JA — 掲載します。 한 덩어리');
    assert.ok(jaHtml.includes('<span class="rk-nb">' + label + 'の</span>'), label + ' JA — 첫 문구 nowrap');
    assert.ok(jaHtml.includes('<span class="rk-nb">メンバーは除きます。</span>'), label + ' JA — 끝 문구 nowrap');
    assert.equal(jaHtml.replace(/<[^>]+>/g, ''), jaText, label + ' JA — 원문 텍스트 보존');
    // 한글 없음
    assert.ok(!/[\uac00-\ud7a3]/.test(jaText));
    // KO 단독 문구도 문구 단위
    const koText = core.STR.ko.memberNoteSingle(label);
    const koHtml = core.noteWrapHtml(koText);
    assert.ok(koHtml.includes('<span class="rk-nb">' + label + '</span>'));
    assert.equal(koHtml.replace(/<[^>]+>/g, '').replace(/&#39;/g, "'"), koText, label + ' KO — 원문 텍스트 보존');
    assert.ok(!/[\u3040-\u30ff]/.test(koText));
  }
  // 조합 안내문도 문구 단위(부모 #118129 그대로)
  const jaCombined = core.STR.ja.memberNoteCombined();
  assert.ok(core.noteWrapHtml(jaCombined).includes('<span class="rk-nb">計算します。</span>'));
  assert.equal(core.noteWrapHtml(jaCombined).replace(/<[^>]+>/g, ''), jaCombined);
  const koCombined = core.STR.ko.memberNoteCombined();
  assert.ok(core.noteWrapHtml(koCombined).includes('<span class="rk-nb">'));
  assert.equal(core.noteWrapHtml(koCombined).replace(/<[^>]+>/g, '').replace(/&#39;/g, "'"), koCombined);
  assert.equal(core.STR.ko.memberNoteCombined(), "선택한 SNS 실측값만 더해 순위를 계산해요. '미수집'은 합계에서 빠져요.");
  assert.equal(core.STR.ja.memberNoteCombined(), '選んだSNSの実測値だけを合計して順位を計算します。「未収集」は合計外です。');

  // 실제 동적 안내문 — IG 단독(JA)이면 innerHTML 이 문구 단위 span 으로 그려지고 textContent 는 원문
  reset(['instagram']);
  core.setLang('ja');
  core.setMemberSnsSelection(['instagram']);
  const note = el('rk-member-sns-note');
  assert.equal(note.hidden, false);
  assert.equal(note.textContent, core.STR.ja.memberNoteSingle('Instagram'));
  assert.equal(note.innerHTML, core.noteWrapHtml(core.STR.ja.memberNoteSingle('Instagram')));
  assert.ok(note.innerHTML.includes('<span class="rk-nb">掲載します。</span>'));
  assert.ok(!note.innerHTML.endsWith('す。'), 'す。 외톨이 아님(문구 단위 span)');
  // TikTok 단독(JA)
  core.setMemberSnsSelection(['tiktok']);
  assert.equal(note.textContent, core.STR.ja.memberNoteSingle('TikTok'));
  assert.ok(note.innerHTML.includes('<span class="rk-nb">掲載します。</span>'));
  // 조합(JA) — 부모 안내문
  core.setMemberSnsSelection(['x', 'instagram']);
  assert.equal(note.textContent, core.STR.ja.memberNoteCombined());
  assert.equal(note.innerHTML, core.noteWrapHtml(core.STR.ja.memberNoteCombined()));
  // KO 동적 안내문도 same
  core.setLang('ko');
  core.setMemberSnsSelection(['instagram']);
  assert.equal(note.textContent, core.STR.ko.memberNoteSingle('Instagram'));
  assert.ok(note.innerHTML.includes('<span class="rk-nb">Instagram</span>'));
  // CSS — nowrap 헬퍼
  assert.ok(RANKING_CSS.includes('.rk-nb { white-space: nowrap; }'), '.rk-nb nowrap 유지');
  core.setMemberSnsSelection(['x']);
});

/* ---------- 6. 플랫폼별 미니 뱃지 색 (#125506~) ---------- */

function relLum(hex) {
  const h = String(hex).replace('#', '');
  const v = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)));
  return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
}
function contrast(a, b) {
  const la = relLum(a), lb = relLum(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

test('미니 뱃지 색: X=슬레이트 · Instagram=로즈 핑크 · TikTok=민트/틸 — 서로 다른 파스텔 + 명암비 ≥ 4.5 + 꺼진 칸 감쇄', () => {
  const rules = {};
  for (const k of ['x', 'instagram', 'tiktok']) {
    const re = new RegExp('\\.sns-mini-rank\\[data-plat="' + k + '"\\]\\s*\\{([^}]*)\\}');
    const m = re.exec(RANKING_CSS);
    assert.ok(m, '.sns-mini-rank[data-plat="' + k + '"] 규칙');
    const decls = m[1].split(';').map((d) => d.trim());
    const pick = (prop) => { const d = decls.find((x) => x.indexOf(prop + ':') === 0); return d ? (/#[0-9A-Fa-f]{6}/.exec(d) || [null])[0] : null; };
    const bg = pick('background') ? [null, pick('background')] : null;
    const fg = pick('color') ? [null, pick('color')] : null;
    const bd = pick('border-color') ? [null, pick('border-color')] : null;
    assert.ok(bg && fg && bd, k + ' 배경·글자·테두리 색');
    rules[k] = { bg: bg[1].toUpperCase(), fg: fg[1].toUpperCase(), bd: bd[1].toUpperCase(), body: m[1] };
    // 텍스트 명암비 ≥ 4.5 (작은 글자 9px 기준)
    const ratio = contrast(rules[k].fg, rules[k].bg);
    assert.ok(ratio >= 4.5, k + ' 명암비 ' + ratio.toFixed(2) + ' ≥ 4.5');
  }
  // 세 플랫폼이 서로 다른 색(배경·글자 모두 다름)
  assert.equal(new Set([rules.x.bg, rules.instagram.bg, rules.tiktok.bg]).size, 3, '배경색 3종 서로 다름');
  assert.equal(new Set([rules.x.fg, rules.instagram.fg, rules.tiktok.fg]).size, 3, '글자색 3종 서로 다름');
  // 톤 방향: X=슬레이트(푸른 회색) · IG=핑크/로즈(R 최대) · TT=민트/틸(G 최대)
  assert.ok(parseInt(rules.x.bg.slice(1, 3), 16) * 0.8 < parseInt(rules.x.bg.slice(5, 7), 16) + 12, 'X 배경 슬레이트(B 우세)');
  assert.ok(parseInt(rules.x.fg.slice(1, 3), 16) < parseInt(rules.x.fg.slice(5, 7), 16) + 30, 'X 글자 슬레이트');
  assert.ok(parseInt(rules.instagram.bg.slice(1, 3), 16) === 255 && parseInt(rules.instagram.bg.slice(3, 5), 16) < parseInt(rules.instagram.bg.slice(1, 3), 16) - 20, 'IG 배경 연한 핑크(R > G)');
  assert.ok(parseInt(rules.instagram.fg.slice(1, 3), 16) > parseInt(rules.instagram.fg.slice(3, 5), 16), 'IG 글자 로즈(R > G)');
  assert.ok(parseInt(rules.tiktok.bg.slice(3, 5), 16) >= parseInt(rules.tiktok.bg.slice(1, 3), 16) && parseInt(rules.tiktok.bg.slice(3, 5), 16) >= parseInt(rules.tiktok.bg.slice(5, 7), 16), 'TT 배경 민트(G 우세)');
  assert.ok(parseInt(rules.tiktok.fg.slice(3, 5), 16) > parseInt(rules.tiktok.fg.slice(1, 3), 16), 'TT 글자 틸(G > R)');
  // 꺼진 칸은 채도를 낮춰 흐리게 — 켜진 플랫폼 뱃지가 또렷하게 돋보인다
  const dim = /\.sns-plat-cell\[data-on="0"\] \.sns-mini-rank\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(dim, '꺼진 칸 뱃지 규칙');
  assert.ok(/filter:\s*grayscale/.test(dim[1]), '꺼진 칸 뱃지 grayscale 감쇄');
  const op = /opacity:\s*([0-9.]+)/.exec(dim[1]);
  assert.ok(op && Number(op[1]) < 1, '꺼진 칸 뱃지 opacity < 1');
  // HTML 마크업에 data-plat 이 있어 CSS 색이 먹는다
  reset(['x', 'instagram', 'tiktok']);
  const html = el('rk-member-list').innerHTML;
  for (const k of ['x', 'instagram', 'tiktok']) {
    assert.ok(html.includes('class="sns-mini-rank" data-plat="' + k + '"'), k + ' 뱃지 data-plat');
  }
});

/* ---------- 7. CSS ---------- */

test('CSS: .sns-plat-grid 2열 그리드 · min-width: 0 · nowrap 뱃지 · 3칩 한 줄 · 359px 이하 handle 전체폭', () => {
  const grid = /\.rank-meta\.sns-plat-grid\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(grid, '.rank-meta.sns-plat-grid 규칙');
  assert.ok(/display:\s*grid/.test(grid[1]));
  assert.ok(/grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(grid[1]), 'repeat(2, minmax(0, 1fr))');
  assert.ok(/min-width:\s*0/.test(grid[1]));
  assert.ok(RANKING_CSS.includes('.sns-plat-grid > * { min-width: 0; }'), '모든 셀 min-width: 0');
  const badge = /\.sns-mini-rank\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(badge && /white-space:\s*nowrap/.test(badge[1]), '뱃지 nowrap');
  assert.ok(/font-size:\s*9px/.test(badge[1]));
  assert.ok(/border-radius:\s*999px/.test(badge[1]), '알약 모양');
  // 3칩 한 줄 그리드 (320px 에서도 줄바꿈 없음) — 4칩 단일 선택 덮어쓰기 없음
  assert.ok(RANKING_CSS.includes('.rk-msns-plat-chips { grid-template-columns: repeat(3, minmax(0, 1fr)); }'), '3칩 grid');
  assert.ok(!RANKING_CSS.includes('rk-msns-plat-chips { grid-template-columns: repeat(4'), '4칩 규칙 덮어쓰기 없음');
  assert.ok(/\.rk-msns-plat-chips \.rk-sns-plat-chip\s*\{\s*font-size:\s*clamp\(11px/.test(RANKING_CSS));
  assert.ok(/\.rk-sns-plat-chip\s*\{[^}]*white-space:\s*nowrap/.test(RANKING_CSS), '칩 줄바꿈 금지');
  // 꺼진 플랫폼 흐림 규칙은 그대로
  assert.ok(/\.sns-plat\.off\s*\{\s*opacity:\s*0\.36;\s*\}/.test(RANKING_CSS), 'off opacity 0.36 유지');
  assert.ok(RANKING_CSS.includes('.sns-plat.off { filter: grayscale(1); color: #9C9096; }'), 'off 회색 톤 유지');
  // 리셋 버튼·힌트 스타일 유지
  assert.ok(RANKING_CSS.includes('.rk-sns-plat-reset'), '리셋 버튼 스타일');
  assert.ok(RANKING_CSS.includes('.rk-sns-plat-hint'), '힌트 스타일');
});

/* ---------- 8. JA · 라벨 · 공통 규칙 ---------- */

test('JA: 미니 뱃지 aria · 약칭 라벨 · 단독/조합 안내문 — 한글 0건', () => {
  reset(['x', 'instagram', 'tiktok']);
  core.setLang('ja');
  core.setMemberSnsSelection(['x', 'instagram', 'tiktok']);
  assert.equal(core.memberSnsResultLabel(), 'X+IG+TT');
  assert.equal(core.memberSnsResultText(), '全' + TOTAL_MEMBERS.toLocaleString('en-US') + '人中 ' + TOTAL_MEMBERS.toLocaleString('en-US') + '人表示・X+IG+TT 基準');
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ja.memberNoteCombined());
  assert.ok(!/[\uac00-\ud7a3]/.test(el('rk-member-sns-note').textContent), 'JA 안내문에 한글 없음');
  const B = core.memberSnsBoard();
  const chitose = B.ordered.find((m) => m.handle === 'chitose_yoshino');
  const row = core.memberSnsRow(chitose, B.scopedRank.get(chitose), null, false, B.scopedRank.get(chitose));
  const igRank = EXPECT.instagram.get('chitose_yoshino');
  assert.ok(row.includes('ちとせよしの'), 'ja 이름');
  assert.ok(row.includes('<b>IG</b> ' + core.compactNumber(core.memberPlatValue(chitose, 'instagram'), 'ja')), 'ja 약칭 라벨');
  assert.ok(row.includes('<b>TT</b> ' + core.compactNumber(core.memberPlatValue(chitose, 'tiktok'), 'ja')));
  assert.ok(row.includes('aria-label="Instagram 全体 ' + igRank + '位"'), 'ja 뱃지 aria');
  assert.ok(!row.includes('전체 '));
  // JA STR 전체 한글 0 (ko STR 에는 가나 없음)
  assert.ok(!/[\uac00-\ud7a3]/.test(JSON.stringify(core.STR.ja)), 'ja STR 한글 0');
  assert.ok(!/[\u3040-\u30ff]/.test(core.STR.ko.memberNoteCombined() + core.STR.ko.memberNoteSingle('Instagram') + core.STR.ko.memberNoteSingle('TikTok')), 'ko 안내문에 가나 없음');
  // Instagram 단독 안내문 (ja)
  core.setMemberSnsSelection(['instagram']);
  assert.equal(el('rk-member-sns-note').textContent, core.STR.ja.memberNoteSingle('Instagram'));
  assert.ok(el('rk-member-sns-note').textContent.includes('未収集・未開設'));
  core.setLang('ko');
  core.setMemberSnsSelection(['x']);
});

test('공통 규칙: 개별 멤버 이름 하드코딩 없음 · 멀티 토글 API 유지 · 리셋 라벨 · 최소 1개 가드', () => {
  for (const name of ['大谷映美里', 'ちとせよしの', '佐々木舞香', 'otani_emiri', 'chitose_yoshino']) {
    assert.ok(!RANKING_JS.includes(name), 'ranking.js 하드코딩 없음: ' + name);
  }
  // STR 리셋 라벨 (한/일)
  assert.equal(core.STR.ko.snsResetAllMembers, '3개 모두 더하기');
  assert.equal(core.STR.ja.snsResetAllMembers, '3つ全部オン');
  assert.equal(core.STR.ko.snsResetXOnly, 'X만 보기');
  assert.equal(core.STR.ja.snsResetXOnly, 'Xだけ表示');
  // 토글 API — 자유 조합
  reset();
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x']);
  assert.equal(core.toggleMemberSnsPlat('x'), false, '마지막 X 는 못 끈다(최소 1개 가드)');
  assert.equal(core.toggleMemberSnsPlat('instagram'), true);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x', 'instagram']);
  assert.equal(core.toggleMemberSnsPlat('tiktok'), true);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x', 'instagram', 'tiktok']);
  assert.equal(core.memberSnsIsAllSelected(), true);
  assert.equal(core.toggleMemberSnsPlat('x'), true);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['instagram', 'tiktok'], 'X 를 꺼도 IG+TT 유지');
  assert.equal(core.memberSnsIsAllSelected(), false);
  assert.equal(core.toggleMemberSnsPlat('nope'), false, '없는 플랫폼 무시');
  // 빈 선택은 기본 X 로 · 리셋(모두 더하기 ↔ X만 보기) 토글 라벨
  core.setMemberSnsSelection([]);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x']);
  assert.equal(core.memberSnsIsAllSelected(), false);
  core.setMemberSnsSelection(['x', 'instagram', 'tiktok']);
  assert.equal(core.memberSnsIsAllSelected(), true);
  core.setMemberSnsSelection(['x']);
});
