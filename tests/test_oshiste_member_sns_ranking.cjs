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
 * 👤 오시스테 멤버 랭킹 — SNS 멀티 토글 칩 [X] [Instagram] [TikTok] (2026-12-31 #118129)
 *  - [X] 단독(기본): 기존 멤버 랭킹 100% 그대로 — 증감 ▲/▼ · (+18) · 기간 탭(주/월/분기/반년/연도).
 *  - Instagram/TikTok 을 하나 이상 켜면: data/idol_member_sns.json(조인 키 = X 핸들)을 지연 로드해
 *    선택한 플랫폼 실측값만 합산 · 순위 1,2,3… 실시간 재부여 · 미수집 표기 · 꺼진 플랫폼 opacity 0.36.
 *  - 최소 1개 ON 가드 · 리셋(3개 모두 더하기 ↔ X만 보기) · tier(메이저/지하)·지역·검색·그룹 필터 AND.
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

function reset() {
  core.setLang('ko');
  core.setData(null);                 // 무거운 렌더 없이 선택·필터 상태만 초기화
  core.setMemberSnsData(MEMBER);
  core.setTab('members');
  core.setTier('all');
  core.setRegion('all');
  core.setSearch('');
  core.setTeam('all');
  core.setSort('desc');
  core.setMemberSnsSelection(['x']);
  core.setData(FOLLOWERS);
}

/* ---------- 1. 정적 마크업 ---------- */

test('ranking.html: 멤버 패널 안에 종합·X·Instagram·TikTok 전환 칩 4개(기본 X) + 안내문 · 그룹 4칩은 그대로 (#118129 → 2027-01-01)', () => {
  const pStart = RANKING_HTML.indexOf('id="rk-panel-members"');
  assert.ok(pStart > 0);
  const panel = RANKING_HTML.slice(pStart, RANKING_HTML.indexOf('</section>', pStart));
  // 4칩 — 종합 · X(기본) · Instagram · TikTok (단일 선택 전환 칩 · 개인 YouTube 없음)
  const order = ['total', 'x', 'instagram', 'tiktok'].map((m) => panel.indexOf('data-rk-msns-mode="' + m + '"'));
  assert.ok(order.every((i) => i > 0), '4칩 존재');
  assert.deepEqual(order, order.slice().sort((a, b) => a - b), '칩 순서: 종합 → X → Instagram → TikTok');
  assert.ok(/<button class="rk-sns-plat-chip" type="button" data-rk-msns-mode="total" aria-pressed="false" data-ko="종합" data-ja="総合">종합<\/button>/.test(panel), '종합 칩(한/일)');
  assert.ok(/<button class="rk-sns-plat-chip active" type="button" data-rk-msns-mode="x" aria-pressed="true">X<\/button>/.test(panel), 'X 기본 ON');
  for (const k of ['instagram', 'tiktok']) {
    const re = new RegExp('<button class="rk-sns-plat-chip" type="button" data-rk-msns-mode="' + k + '" aria-pressed="false">', 'i');
    assert.ok(re.test(panel), k + ' 칩');
  }
  assert.equal((panel.match(/data-rk-msns-mode="/g) || []).length, 4, '멤버 전환 칩은 딱 4개(개인 YouTube 없음)');
  assert.ok(!panel.includes('data-rk-msns-mode="youtube"') && !panel.includes('data-rk-msns-plat="'), 'YouTube 칩·레거시 멀티 토글 칩 없음');
  assert.ok(!panel.includes('id="rk-msns-plat-reset"'), '리셋 버튼 없음(단일 선택 전환 칩)');
  assert.ok(!panel.includes('id="rk-msns-plat-hint"'), '최소 1개 안내 없음(단일 선택)');
  assert.ok(panel.includes('id="rk-msns-plat-bar"'));
  assert.ok(panel.includes('class="rk-sns-plat-chips rk-msns-plat-chips"'));
  assert.ok(panel.includes('id="rk-member-sns-note" hidden'));
  assert.ok(RANKING_HTML.includes('data-ko="X·Instagram·TikTok 실측값을 합친 종합 순위예요. 실측값이 없는 플랫폼은 합계에서 빼요."'));
  assert.ok(RANKING_HTML.includes('data-ja="X・Instagram・TikTokの実測値を合計した総合ランキングです。実測値のないSNSは合計から除きます。"'));
  // 칩 바는 멤버 패널 최상단(.rk-controls 위)
  const barPos = RANKING_HTML.indexOf('id="rk-msns-plat-bar"');
  const ctrlPos = RANKING_HTML.indexOf('class="rk-controls"');
  assert.ok(pStart < barPos && barPos < ctrlPos);
  // 그룹 랭킹 4칩(data-rk-sns-plat)은 그대로
  for (const k of ['x', 'youtube', 'instagram', 'tiktok']) {
    assert.ok(RANKING_HTML.includes('data-rk-sns-plat="' + k + '"'), 'group chip ' + k);
  }
  // 에셋 버전 bump
  assert.ok(RANKING_HTML.includes('assets/ranking.js?v=20270101a'));
  assert.ok(RANKING_HTML.includes('assets/ranking.css?v=20270101a'));
  // 상태 기본값 X
  const c = loadRankingCore('').core;
  assert.deepEqual(Array.from(c.memberSnsSelectedKeys()), ['x']);
  assert.equal(c.memberIsXOnly(), true);
  assert.equal(c.memberSnsSelectionLabel(), 'X');
  assert.equal(c.memberViewMode(), 'x');
  assert.deepEqual(Array.from(c.MEMBER_VIEW_MODES), ['total', 'x', 'instagram', 'tiktok']);
});

/* ---------- 2. 데이터 ---------- */

test('data/idol_member_sns.json: 6,943명 · handle 유일 · null 또는 >0 · platforms∪uncollected 3키 · badge 4종', () => {
  assert.equal(MEMBER.schema, 'oshiste-member-sns-totals/1');
  assert.equal(MEMBER.status, 'final');
  assert.equal(MEMBER.isSample, false);
  assert.deepEqual(Array.from(MEMBER.platformKeys), ['x', 'instagram', 'tiktok']);
  assert.equal(MEMBER.members.length, TOTAL_MEMBERS);
  const fh = new Set(FOLLOWERS.members.map((m) => String(m.handle).toLowerCase()));
  const handles = new Set(MEMBER.members.map((m) => m.handle));
  assert.equal(handles.size, TOTAL_MEMBERS, 'handle 유일');
  assert.equal(MEMBER.members.length, fh.size);
  for (const h of fh) assert.ok(handles.has(h), 'followers handle ' + h);
  // 같은 순서(rank 오름차순) · X 값 == followers
  const followersByHandle = new Map(FOLLOWERS.members.map((m) => [String(m.handle).toLowerCase(), m]));
  const badges = new Set();
  for (let i = 0; i < MEMBER.members.length; i++) {
    const r = MEMBER.members[i];
    assert.equal(r.rank, FOLLOWERS.members[i].rank, 'same order by rank');
    for (const k of ['x', 'instagram', 'tiktok']) {
      assert.ok(r[k] === null || (Number.isInteger(r[k]) && r[k] > 0), r.handle + ' ' + k + ' = ' + r[k]);
    }
    assert.equal(r.x, followersByHandle.get(r.handle).followers, 'x == followers');
    const plats = ['x', 'instagram', 'tiktok'].filter((k) => r[k] !== null);
    assert.deepEqual(r.platforms, plats, r.handle + ' platforms');
    assert.deepEqual(r.uncollected, ['x', 'instagram', 'tiktok'].filter((k) => r[k] === null), r.handle + ' uncollected');
    assert.equal(r.total, plats.reduce((s, k) => s + r[k], 0), r.handle + ' total');
    assert.equal(r.badge, plats.map((k) => ({ x: 'X', instagram: 'IG', tiktok: 'TT' }[k])).join('+'), r.handle + ' badge');
    badges.add(r.badge);
  }
  assert.deepEqual([...badges].sort(), ['X', 'X+IG', 'X+IG+TT', 'X+TT']);
  // counts
  assert.equal(MEMBER.counts.members, TOTAL_MEMBERS);
  assert.equal(MEMBER.counts.x, TOTAL_MEMBERS);
  assert.equal(MEMBER.counts.instagram, MEMBER.members.filter((r) => r.instagram !== null).length);
  assert.equal(MEMBER.counts.tiktok, MEMBER.members.filter((r) => r.tiktok !== null).length);
  assert.equal(MEMBER.counts.instagram, 2956, '2026-12-31 2,961 → 2027-01-01 유키 배치4·6 제거 12명 중 IG 보유 5명 감소 · 신규 0');
  assert.equal(MEMBER.counts.tiktok, 2878, '2026-12-31 2,881 → 2027-01-01 제거 12명 중 TT 보유 3명 감소 + 신멤버 2명(あまの 523 · 微睡ねむ 248) statsV2 실측');
  assert.equal(MEMBER.counts.uncollected.instagram, TOTAL_MEMBERS - MEMBER.counts.instagram);
  assert.equal(MEMBER.counts.uncollected.tiktok, TOTAL_MEMBERS - MEMBER.counts.tiktok);
  assert.equal(Object.values(MEMBER.counts.badges).reduce((a, b) => a + b, 0), TOTAL_MEMBERS);
  assert.deepEqual(MEMBER.counts.badges, {
    X: MEMBER.members.filter((r) => r.badge === 'X').length,
    'X+IG': MEMBER.members.filter((r) => r.badge === 'X+IG').length,
    'X+IG+TT': MEMBER.members.filter((r) => r.badge === 'X+IG+TT').length,
    'X+TT': MEMBER.members.filter((r) => r.badge === 'X+TT').length
  });
  // 정제 내역 — 공유 IG(팀 계정 7핸들 17명) · 팀 공식 TikTok 오매칭(5핸들 6레코드 — 櫻井みお·さたん은 개인 계정으로 교체돼 빠짐) · 공유 TikTok(MofruRock 2) · 비율 이상치
  assert.equal(MEMBER.excluded.shared_instagram_url.length, 17, '공유 IG(팀 계정) 17명');
  assert.equal(new Set(MEMBER.excluded.shared_instagram_url.map((x) => x.team)).size, 7, '공유 IG 팀 7팀');
  assert.deepEqual(MEMBER.excluded.shared_instagram_url.map((x) => x.name).sort(),
    ['えめ', 'かれん', '七瀬めい', '佐伯澪', '堕天ひよこ', '夏目せな', '安南琴', '心酔のの', '星ノ藍海', '望月のん', '朝霧めぐ', '板花実音里', '椎名みあ', '猫音ゆの', '蒼羽そあ', '谷井ほの', '陰気屋なのは'].sort());
  for (const x of MEMBER.excluded.shared_instagram_url) {
    const r = MEMBER.members.find((m) => m.handle === x.handle);
    assert.equal(r.instagram, null, 'shared instagram → null');
  }
  assert.equal(MEMBER.excluded.tt_team_official.length, 6, '팀 공식 TikTok 6레코드');
  assert.deepEqual([...new Set(MEMBER.excluded.tt_team_official.map((x) => x.tiktok_handle))].sort(),
    ['89hachique', 'elevyz_jp', 'nogizaka46_official', 'nowstorage_', 'paralulu_'].sort(), '팀 공식 핸들 5개');
  for (const x of MEMBER.excluded.tt_team_official) {
    assert.equal(MEMBER.members.find((m) => m.handle === x.handle).tiktok, null, 'team official tiktok → null');
  }
  assert.deepEqual(MEMBER.excluded.shared_tiktok_url.map((x) => x.team).sort(), ['MofruRock', 'MofruRock'], '공유 TikTok URL 은 모두 제외');
  assert.ok(MEMBER.excluded.shared_tiktok_url.some((x) => x.name === '稲荷めりぃ' && x.team === 'MofruRock'));
  for (const x of MEMBER.excluded.shared_tiktok_url) {
    assert.equal(MEMBER.members.find((m) => m.handle === x.handle).tiktok, null, 'shared tiktok → null');
  }
  for (const x of MEMBER.excluded.tt_ratio_outlier || []) {
    assert.equal(MEMBER.members.find((m) => m.handle === x.handle).tiktok, null, 'tt outlier → null');
  }
  // 大谷映美里 3플랫폼 합 2,473,237
  const otani = MEMBER.members.find((m) => m.handle === 'otani_emiri');
  assert.deepEqual([otani.x, otani.instagram, otani.tiktok, otani.total, otani.badge],
    [574381, 1073173, 825683, 2473237, 'X+IG+TT']);
});

/* ---------- 3. [X] 단독 — 기존 그대로 ---------- */

test('[X] 단독(기본): 기존 renderMembers 경로 그대로 — 증감 ▲/▼·(+18)·기간 탭 · memberSnsRow 없음', () => {
  reset();
  core.setMemberSnsSelection(['x']);   // 렌더 + 결과 문구 갱신
  const list = el('rk-member-list');
  const res = el('rk-member-result');
  const empty = el('rk-member-empty');
  const note = el('rk-member-sns-note');
  assert.equal(core.memberIsXOnly(), true);
  assert.equal(core.periodControlsVisible(), true, 'X 단독이면 기간 칩 표시');
  assert.equal(list.getAttribute('data-member-mode'), 'x');
  assert.equal(list.classList.contains('sns-rank-list'), false);
  assert.equal(note.hidden, true, 'SNS 안내문은 X 단독에서 숨김');
  assert.equal(res.textContent, core.STR.ko.result(TOTAL_MEMBERS, TOTAL_MEMBERS));
  assert.ok(res.textContent.includes('전체'), '전체 …명 중 …명 표시');
  assert.equal(empty.hidden, true);
  // 렌더 결과: 기존 member-row(증감 포함) 만 — SNS 보드 행(sns-row / data-sns-badge / sns-plat) 없음
  const html = list.innerHTML;
  assert.ok(html.includes('rank-row member-row'), '기존 member-row');
  assert.ok(html.includes('rank-fdelta'), '팔로워 증감 (+18) 유지');
  assert.ok(html.includes('rank-delta'), '순위 증감 ▲/▼ 유지');
  assert.ok(html.includes('(+') || html.includes('(-') || html.includes('(±0)'), '증감 괄호 표기');
  assert.ok(!html.includes('sns-row'), 'SNS 보드 행 아님');
  assert.ok(!html.includes('data-sns-badge'), 'SNS 커버리지 배지 없음');
  assert.ok(!html.includes('sns-plat'), '플랫폼 값 줄 없음');
  // 첫 행 = X 1위 佐々木舞香 (기존 X 랭킹 그대로)
  const firstLi = html.slice(0, html.indexOf('</li>'));
  assert.ok(firstLi.includes('data-rank="1"'));
  assert.ok(firstLi.includes('佐々木舞香') || firstLi.includes('사사키마이카'));
  // 기존 memberRow() 와 같은 마크업 규칙(증감 포함)
  const top = FOLLOWERS.members.find((m) => m.handle === 'sasaki_maika');
  const row = core.memberRow(top, core.displayRankOf(top));
  assert.ok(row.includes('rank-delta'));
});

/* ---------- 4. X + Instagram ---------- */

test('[X]+[Instagram] ON: 실측 합산·재순위 · 大谷映美里 1,647,554 1위 · 라벨 X+IG · 증감 없음', () => {
  reset();
  core.setMemberSnsSelection(['x', 'instagram']);
  assert.equal(core.memberIsXOnly(), false);
  assert.equal(core.periodControlsVisible(), false, 'IG 를 켜면 기간 칩 숨김');
  assert.equal(core.memberSnsSelectionLabel(), 'X+IG');
  const B = core.memberSnsBoard();
  assert.equal(B.teams.length, TOTAL_MEMBERS, 'X 는 전원 보유 → 전원 후보');
  assert.equal(B.ordered[0].handle, 'otani_emiri', 'IG 1위 大谷映美里가 X+IG 1위');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 574381 + 1073173);
  assert.equal(B.scopedRank.get(B.ordered[0]), 1);
  assert.equal(B.ordered[1].handle, 'sasaki_maika');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[1]), 585807 + 896506);
  assert.equal(B.ordered[2].handle, 'noguchi_iori');
  // 결과 문구 · 목록 · 안내문
  const list = el('rk-member-list');
  const res = el('rk-member-result');
  const note = el('rk-member-sns-note');
  assert.equal(core.memberSnsResultText(), core.STR.ko.snsResultDynMembers(TOTAL_MEMBERS, TOTAL_MEMBERS, 'X+IG'));
  assert.equal(res.textContent, core.memberSnsResultText());
  assert.ok(res.textContent.includes('명 표시 · X+IG 기준'));
  assert.equal(note.hidden, false, 'IG 를 켜면 SNS 안내문 표시');
  assert.equal(list.getAttribute('data-member-mode'), 'sns');
  assert.equal(list.classList.contains('sns-rank-list'), true);
  const html = list.innerHTML;
  const rows = html.split('</li>');
  assert.ok(rows[0].includes('data-rank="1"'));
  assert.ok(rows[0].includes('data-sns-badge="X+IG"'));
  assert.ok(rows[0].includes('data-sns-sel="x+instagram"'));
  assert.ok(rows[0].includes('data-origin-rank="1"'));
  assert.ok(rows[0].includes('1,647,554'), 'X+IG 합계 정확값');
  assert.ok(rows[0].includes('165만'), '합계 큰 숫자(1,647,554 → 165만)');
  assert.ok(rows[0].includes('class="sns-plat on" data-plat="x" data-on="1"'));
  assert.ok(rows[0].includes('<b>X</b> 57.4만'));
  assert.ok(rows[0].includes('class="sns-plat on" data-plat="instagram" data-on="1"'));
  assert.ok(rows[0].includes('<b>IG</b> 107만'));
  assert.ok(rows[0].includes('class="sns-plat off" data-plat="tiktok" data-on="0"'), '꺼진 플랫폼 off(opacity 0.36)');
  assert.ok(rows[0].includes('<b>TT</b> 82.6만'));
  assert.ok(!rows[0].includes('rank-delta'), 'SNS 보드에는 증감 배지 없음');
  assert.ok(!rows[0].includes('rank-fdelta'), 'SNS 보드에는 팔로워 증감 없음');
  // TikTok 미수집 멤버(佐々木舞香)는 `sns-plat off uncollected`
  const sasakiRow = core.memberSnsRow(B.ordered[1], B.scopedRank.get(B.ordered[1]), null, false, B.scopedRank.get(B.ordered[1]));
  assert.ok(sasakiRow.includes('class="sns-plat off uncollected" data-plat="tiktok" data-on="0"'));
  assert.ok(sasakiRow.includes('<b>TT</b> 미수집'));
  assert.ok(!/<b>TT<\/b>\s*0</.test(sasakiRow), '0 표기 금지');
  // 메이저/지하 — tier 안에서 다시 매긴 순위
  core.setTier('underground');
  const BU = core.memberSnsBoard();
  const ugCount = FOLLOWERS.members.filter((m) => (m.tier === 'major' ? 'major' : 'underground') === 'underground').length;
  assert.equal(BU.teams.length, ugCount);
  assert.equal(Math.max(...BU.teams.map((m) => BU.scopedRank.get(m))), ugCount);
  assert.equal(BU.scopedRank.get(BU.ordered[0]), 1);
  core.setTier('major');
  const BM = core.memberSnsBoard();
  const mjCount = FOLLOWERS.members.filter((m) => m.tier === 'major').length;
  assert.equal(BM.teams.length, mjCount);
  assert.equal(Math.max(...BM.teams.map((m) => BM.scopedRank.get(m))), mjCount);
  assert.equal(BM.scopedRank.get(BM.ordered[0]), 1);
  assert.equal(BM.ordered[0].tier, 'major');
  core.setTier('all');
});

/* ---------- 5. Instagram 단독 ---------- */

test('[Instagram] 단독 ON: IG 실측 2,956명만 · 大谷映美里 1,073,173 · X 스팬 off(0.36)', () => {
  reset();
  core.setMemberSnsSelection(['instagram']);
  assert.equal(core.memberSnsSelectionLabel(), 'Instagram');
  const B = core.memberSnsBoard();
  assert.equal(B.teams.length, MEMBER.counts.instagram);
  assert.equal(B.teams.length, 2956);
  assert.ok(B.teams.every((m) => core.memberPlatValue(m, 'instagram') > 0));
  assert.equal(B.ordered[0].handle, 'otani_emiri');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 1073173);
  assert.equal(core.memberSnsSelectedBadge(B.ordered[0]), 'IG');
  const res = el('rk-member-result');
  assert.equal(res.textContent, '6,943명 중 2,956명 표시 · Instagram 기준');
  const row = core.memberSnsRow(B.ordered[0], 1, null, false, 1);
  assert.ok(row.includes('data-sns-badge="IG"'));
  assert.ok(row.includes('data-sns-sel="instagram"'));
  assert.ok(row.includes('1,073,173'));
  assert.ok(row.includes('class="sns-plat off" data-plat="x" data-on="0"'), 'X 꺼짐 — 값은 있지만 off');
  assert.ok(row.includes('class="sns-plat on" data-plat="instagram" data-on="1"'));
  assert.ok(row.includes('class="sns-plat off" data-plat="tiktok" data-on="0"'), 'TikTok 꺼짐 — 大谷映美里는 값이 있어 off(미수집 아님)');
  assert.ok(row.includes('<b>TT</b> 82.6만'));
  // 미수집 멤버는 off uncollected
  const B2 = core.memberSnsBoard();
  const sasaki = B2.ordered.find((m) => m.handle === 'sasaki_maika');
  const srow = core.memberSnsRow(sasaki, B2.scopedRank.get(sasaki), null, false, B2.scopedRank.get(sasaki));
  assert.ok(srow.includes('class="sns-plat off uncollected" data-plat="tiktok" data-on="0"'));
  assert.ok(srow.includes('<b>TT</b> 미수집'));
  // IG 미수집 멤버는 후보에서 빠진다
  const noIg = FOLLOWERS.members.find((m) => {
    const r = MEMBER.members.find((x) => x.handle === String(m.handle).toLowerCase());
    return r && r.instagram === null;
  });
  assert.ok(noIg);
  assert.equal(core.memberSnsSelectedTotal(noIg), null);
  assert.ok(!B.teams.includes(noIg));
  // 적은 순 정렬 · 동률은 원래 rank 순
  core.setSort('asc');
  const BA = core.memberSnsBoard();
  assert.ok(core.memberSnsSelectedTotal(BA.ordered[0]) <= core.memberSnsSelectedTotal(BA.ordered[BA.ordered.length - 1]));
  core.setSort('desc');
});

/* ---------- 6. 최소 1개 ON 가드 · 리셋 · TikTok ---------- */

test('최소 1개 ON 가드: 마지막 1개 칩은 안 꺼짐 · 빈 선택은 X 로 · toggleMemberSnsPlat 동작', () => {
  reset();
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x']);
  assert.equal(core.toggleMemberSnsPlat('x'), false, '마지막 X 는 못 끈다');
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x']);
  assert.equal(core.toggleMemberSnsPlat('instagram'), true);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x', 'instagram']);
  assert.equal(core.toggleMemberSnsPlat('x'), true);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['instagram']);
  assert.equal(core.toggleMemberSnsPlat('instagram'), false, '마지막 Instagram 도 못 끈다');
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['instagram']);
  assert.equal(core.toggleMemberSnsPlat('nope'), false, '없는 플랫폼 무시');
  assert.equal(core.toggleMemberSnsPlat('tiktok'), true);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['instagram', 'tiktok']);
  core.setMemberSnsSelection([]);
  assert.deepEqual(Array.from(core.memberSnsSelectedKeys()), ['x'], '빈 선택은 기본 X 로');
  // 3개 모두 ON
  core.setMemberSnsSelection(core.MEMBER_SNS_PLAT_KEYS);
  assert.equal(core.memberSnsIsAllSelected(), true);
  assert.equal(core.memberSnsSelectionLabel(), 'X+IG+TT');
  const B = core.memberSnsBoard();
  assert.equal(B.teams.length, TOTAL_MEMBERS);
  assert.equal(B.ordered[0].handle, 'otani_emiri');
  assert.equal(core.memberSnsSelectedTotal(B.ordered[0]), 2473237);
  assert.equal(core.memberSnsSelectedBadge(B.ordered[0]), 'X+IG+TT');
  const html = el('rk-member-list').innerHTML;
  const rows = html.split('</li>');
  assert.ok(rows[0].includes('247만'), '大谷映美里 247만+ 1위');
  assert.ok(rows[0].includes('2,473,237'));
  assert.ok(rows[0].includes('data-sns-badge="X+IG+TT"'));
  assert.ok(rows[0].includes('data-sns-sel="x+instagram+tiktok"'));
  for (const k of ['x', 'instagram', 'tiktok']) {
    assert.ok(rows[0].includes('class="sns-plat on" data-plat="' + k + '" data-on="1"'), k + ' on');
  }
  // 리셋 버튼 라벨 (한/일)
  assert.equal(core.STR.ko.snsResetAllMembers, '3개 모두 더하기');
  assert.equal(core.STR.ja.snsResetAllMembers, '3つ全部オン');
  assert.equal(core.STR.ko.snsResetXOnly, 'X만 보기');
  assert.equal(core.STR.ja.snsResetXOnly, 'Xだけ表示');
  assert.equal(core.STR.ko.snsMinOne, '최소 1개는 켜 둬야 해요.');
  assert.equal(core.STR.ja.snsMinOne, '1つ以上はオンにしてください。');
  // TikTok 단독 — TikTok 실측값이 있는 멤버만 (1위는 데이터에서 동적으로 확인)
  core.setMemberSnsSelection(['tiktok']);
  const BT = core.memberSnsBoard();
  assert.equal(BT.teams.length, MEMBER.counts.tiktok);
  const ttTop = MEMBER.members.filter((r) => r.tiktok !== null)
    .sort((a, b) => (b.tiktok - a.tiktok) || (a.rank - b.rank))[0];
  assert.equal(BT.ordered[0].handle, ttTop.handle);
  assert.equal(core.memberSnsSelectedTotal(BT.ordered[0]), ttTop.tiktok);
  const trow = core.memberSnsRow(BT.ordered[0], 1, null, false, 1);
  assert.ok(trow.includes('data-sns-badge="TT"'));
  assert.ok(/class="sns-plat off(?: uncollected)?" data-plat="x" data-on="0"/.test(trow));
  assert.ok(/class="sns-plat off(?: uncollected)?" data-plat="instagram" data-on="0"/.test(trow));
  assert.ok(trow.includes('class="sns-plat on" data-plat="tiktok" data-on="1"'));
  assert.equal(el('rk-member-result').textContent, core.STR.ko.snsResultDynMembers(MEMBER.counts.tiktok, TOTAL_MEMBERS, 'TikTok'));
});

/* ---------- 7. 지역 순위 · tier 병기 ---------- */

test('지역 탭 + IG ON: 지역 안 순위 1위 크게 + 보드 순위(전체 #N / 지하 #N) 작게 병기 · 검색·팀 필터 시 원래 순위', () => {
  reset();
  core.setMemberSnsSelection(['x', 'instagram']);
  core.setRegion('osaka');
  const B = core.memberSnsBoard();
  assert.equal(B.regional, true);
  assert.ok(B.teams.length > 0);
  assert.ok(B.teams.every((m) => m.region === 'osaka'));
  const top = B.ordered[0];
  assert.equal(B.regionRank.get(top), 1);
  const origin = B.scopedRank.get(top);
  assert.ok(origin >= 1);
  assert.equal(core.memberSnsSelectedTotal(top), Math.max(...B.teams.map((m) => core.memberSnsSelectedTotal(m))));
  assert.equal(core.snsRankOriginLabel(top, B.scopedRank), '전체 #' + origin);
  const rrow = core.memberSnsRow(top, 1, core.snsRankOriginLabel(top, B.scopedRank), true, origin);
  assert.ok(rrow.includes('class="rank-pos regional"'));
  assert.ok(rrow.includes('class="rank-no regional top1"'));
  assert.ok(rrow.includes('class="rank-subrank"'));
  assert.ok(rrow.includes('전체 #' + origin));
  assert.ok(rrow.includes('data-origin-rank="' + origin + '"'));
  assert.ok(!rrow.includes('rank-delta'), '지역 순위 모드에는 증감 배지 없음');
  // tier 필터 + 지역 → `메이저 #N` / `지하 #N`
  core.setTier('underground');
  const BU = core.memberSnsBoard();
  assert.equal(BU.regional, true);
  assert.ok(BU.teams.every((m) => m.region === 'osaka' && m.tier !== 'major'));
  assert.equal(core.snsRankOriginLabel(BU.ordered[0], BU.scopedRank), '지하 #' + BU.scopedRank.get(BU.ordered[0]));
  // 검색어·그룹 필터가 걸리면 지역 순위를 끄고 보드 순위 유지
  core.setTier('all');
  core.setRegion('osaka');
  const BO = core.memberSnsBoard();
  const topO = BO.ordered[0];
  core.setSearch('@' + topO.handle);
  const BS = core.memberSnsBoard();
  assert.equal(BS.regional, false);
  assert.ok(BS.teams.length >= 1 && BS.teams.some((m) => m.handle === topO.handle));
  core.setSearch('');
  core.setTeam(topO.teamKey);
  const BTM = core.memberSnsBoard();
  assert.equal(BTM.regional, false);
  assert.ok(BTM.teams.every((m) => m.teamKey === topO.teamKey));
  assert.equal(core.regionRankActive(), false, '팀 필터 중에는 지역 순위 끔');
  core.setTeam('all');
  core.setTier('all');
  core.setRegion('all');
  assert.equal(core.regionRankActive(), false, '전체 지역은 지역 순위 아님');
});

/* ---------- 8. 검색 · 그룹 필터 · 로드 실패 ---------- */

test('검색(@handle·이름·한글 이름)과 그룹 필터가 SNS 보드에서도 적용 · memberSns 없으면 목록 비움 + 안내', () => {
  reset();
  core.setMemberSnsSelection(['x', 'instagram']);
  core.setSearch('@otani_emiri');
  let B = core.memberSnsBoard();
  assert.equal(B.teams.length, 1);
  assert.equal(B.teams[0].handle, 'otani_emiri');
  core.setSearch('오타니');
  B = core.memberSnsBoard();
  assert.ok(B.teams.some((m) => m.handle === 'otani_emiri'), '한글 이름(nameKo) 검색');
  core.setSearch('');
  core.setTeam('love');
  B = core.memberSnsBoard();
  assert.ok(B.teams.length > 0);
  assert.ok(B.teams.every((m) => m.teamKey === 'love'));
  assert.ok(B.ordered[0].handle === 'otani_emiri', '=LOVE 안에서 X+IG 1위는 大谷映美里');
  core.setTeam('all');
  // 데이터가 아직/실패(null) → 목록 비우고 안내문, X 단독으로 되돌리지 않는다
  core.setMemberSnsData(null);
  core.renderMembers();
  assert.equal(el('rk-member-list').innerHTML, '');
  assert.equal(el('rk-member-empty').hidden, false);
  assert.equal(el('rk-member-empty').textContent, core.STR.ko.snsEmptyMembers);
  assert.equal(el('rk-member-result').textContent, '');
  assert.equal(core.memberIsXOnly(), false, 'X 단독으로 자동 복귀하지 않는다');
  // X 단독으로 돌아오면 로드 없이 즉시 정상
  core.setMemberSnsSelection(['x']);
  assert.equal(el('rk-member-list').innerHTML.includes('rank-row member-row'), true);
  assert.equal(el('rk-member-empty').hidden, true);
  core.setMemberSnsData(MEMBER);
});

/* ---------- 9. CSS · 10. ja ---------- */

test('CSS: .sns-plat.off opacity 0.36 재사용 + 4칩 그리드(.rk-msns-plat-chips) + 2×2 그리드(.sns-plat-grid)', () => {
  assert.ok(/\.sns-plat\.off\s*\{\s*opacity:\s*0\.36;\s*\}/.test(RANKING_CSS), '기존 off 흐리게 규칙');
  assert.ok(RANKING_CSS.includes('.rk-msns-plat-chips { grid-template-columns: repeat(4, minmax(0, 1fr)); }'), '4칩 grid');
  assert.ok(/\.rk-msns-plat-chips \.rk-sns-plat-chip\s*\{\s*font-size:/.test(RANKING_CSS));
  assert.ok(/\.rank-meta\.sns-plat-grid\s*\{[^}]*display:\s*grid;[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/.test(RANKING_CSS), '2×2 그리드');
  assert.ok(/\.sns-plat-grid > \*\s*\{\s*min-width:\s*0;\s*\}/.test(RANKING_CSS), 'min-width: 0');
  assert.ok(RANKING_CSS.includes('.sns-mini-rank'), '미니 순위 뱃지 스타일');
});

test('ja: メンバーSNS 結果文 · 未収集 · リセットラベル · 万 표기', () => {
  reset();
  core.setMemberSnsSelection(['x', 'instagram', 'tiktok']);
  core.setLang('ja');
  assert.equal(core.STR.ja.snsResultDynMembers(1624, 6966, 'Instagram'), '全6,966人中 1,624人表示・Instagram 基準');
  assert.equal(core.memberSnsResultText(), '全6,943人中 6,943人表示・総合(X+IG+TT) 基準');
  const B = core.memberSnsBoard();
  assert.equal(B.ordered[0].handle, 'otani_emiri');
  const row = core.memberSnsRow(B.ordered[0], 1, null, false, 1);
  assert.ok(row.includes('大谷映美里'), 'ja 이름');
  assert.ok(row.includes('<b>IG</b> 107万'));
  assert.ok(row.includes('247万'), 'ja 万 표기');
  // 未収集 표기 — X+IG 에서 TikTok 미수집 멤버(佐々木舞香)
  core.setMemberSnsSelection(['x', 'instagram']);
  const B2 = core.memberSnsBoard();
  const sasaki = B2.ordered.find((m) => m.handle === 'sasaki_maika');
  const srow = core.memberSnsRow(sasaki, B2.scopedRank.get(sasaki), null, false, B2.scopedRank.get(sasaki));
  assert.ok(srow.includes('<b>TT</b> 未収集'));
  assert.ok(!srow.includes('미수집'));
  assert.equal(core.STR.ja.snsEmptyMembers, 'まだメンバーSNS合計を出せません。');
  assert.equal(core.STR.ja.snsResetAllMembers, '3つ全部オン');
  assert.equal(core.STR.ja.snsResetXOnly, 'Xだけ表示');
  assert.equal(core.STR.ko.snsEmptyMembers, '아직 멤버 SNS 합계를 낼 수 없어요.');
  // ja STR 안에 한글 없음
  assert.ok(!/[\uac00-\ud7a3]/.test(JSON.stringify(core.STR.ja)));
  core.setLang('ko');
  core.setMemberSnsSelection(['x']);
});
