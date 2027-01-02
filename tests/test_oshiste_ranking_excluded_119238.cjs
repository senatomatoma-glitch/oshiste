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
const SNS = JSON.parse(read('data/idol_sns_totals.json'));

/*
 * #119238 (2026-12-31) — 랭킹 카드 안 꺼진(비선택) 플랫폼 표시 개선.
 *  - 켜진 플랫폼: `.sns-plat.on` (진하게) — 합계에 들어간다.
 *  - 꺼진 플랫폼(값 있음): `.sns-plat.off` 흐림(opacity 0.36) + 회색 톤(grayscale + #9C9096)
 *    + 작은 `合計外`(JA) / `합계 제외`(KO) 태그 — 합계에 안 들어감을 한눈에.
 *  - 꺼진 플랫폼(미수집): `.sns-plat.off.uncollected` + `未収集 / 미수집` — 이미 합계 밖 표기라 태그 생략.
 *  - 멤버 랭킹(snsMetaHtml/memberSnsMetaHtml)과 그룹 랭킹(snsMetaHtml) 모두 공통 함수 snsPlatHtml 하나가 그린다.
 *  - 개별 이름 하드코딩 금지(공통 규칙).
 */

function makeEl(id) {
  const attrs = {};
  const el = {
    id,
    innerHTML: '',
    textContent: '',
    hidden: false,
    value: '',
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
    appendChild() {},
    parentNode: { querySelector() { return null; } }
  };
  return el;
}

function loadRankingCore() {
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
    location: { search: '', hash: '' },
    setTimeout, clearTimeout, console
  };
  ctx.window = ctx;
  ctx.window.OshisteLang = { detect: () => 'ko', save: () => true };
  vm.createContext(ctx);
  vm.runInContext(RANKING_JS, ctx);
  assert.ok(ctx.window.RankingCore, 'RankingCore exposed');
  return { core: ctx.window.RankingCore, el: byId };
}

const { core, el } = loadRankingCore();

function resetMember(sel) {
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

function resetGroup(sel) {
  core.setLang('ko');
  core.setData(null);
  core.setSnsData(SNS);
  core.setTab('teams');
  core.setTier('all');
  core.setRegion('all');
  core.setSearch('');
  core.setTeam('all');
  core.setSort('desc');
  core.setSnsSelection(['x']);
  core.setData(FOLLOWERS);
  if (sel) { core.setSnsSelection(sel); core.setTab('teams'); core.renderTeams(); }
}

function firstRow(html) { return html.slice(0, html.indexOf('</li>')); }
function tagsIn(html) {
  return [...html.matchAll(/<span class="sns-off-tag" data-sns-off="([a-z]+)">([^<]+)<\/span>/g)]
    .map((m) => ({ plat: m[1], text: m[2] }));
}

/* ---------- 1. 정적 마크업 · CSS ---------- */

test('#119238 asset versions: ranking.css v=20270101b · ranking.js v=20270101b (2027-01-01 복원·수정 bump)', () => {
  assert.ok(RANKING_HTML.includes('assets/ranking.css?v=20270101b'));
  assert.ok(RANKING_HTML.includes('assets/ranking.js?v=20270102b'));
  assert.ok(!RANKING_HTML.includes('assets/ranking.css?v=20270101a'));
  assert.ok(!RANKING_HTML.includes('assets/ranking.js?v=20270101a'));
});

test('CSS: 꺼진 플랫폼 = opacity 0.36 유지 + 회색 톤(grayscale + #9C9096) + 合計外 태그 알약 + 단위 묶음', () => {
  // 기존 흐림 규칙 유지
  assert.ok(/\.sns-plat\.off\s*\{\s*opacity:\s*0\.36;\s*\}/.test(RANKING_CSS), '기존 off opacity 0.36 규칙 유지');
  assert.ok(/\.sns-plat\.uncollected\.off\s*\{\s*opacity:\s*0\.3;\s*\}/.test(RANKING_CSS), '미수집 off opacity 0.3 유지');
  // 회색 톤
  assert.ok(RANKING_CSS.includes('.sns-plat.off { filter: grayscale(1); color: #9C9096; }'), '꺼진 플랫폼 회색 톤');
  assert.ok(RANKING_CSS.includes('.sns-plat.off b { color: #9C9096; }'), '꺼진 플랫폼 라벨도 회색 톤');
  // 태그 알약 + 값/태그 한 덩어리
  assert.ok(/\.sns-plat-unit\s*\{[^}]*display:\s*inline-flex[^}]*white-space:\s*nowrap/.test(RANKING_CSS), '값+태그 줄바꿈 방지 단위');
  const tagRule = /\.sns-off-tag\s*\{([^}]*)\}/.exec(RANKING_CSS);
  assert.ok(tagRule, '.sns-off-tag rule');
  assert.ok(/font-size:\s*9px/.test(tagRule[1]), '작은 태그 글자');
  assert.ok(/border-radius:\s*999px/.test(tagRule[1]), '알약 모양');
  assert.ok(/white-space:\s*nowrap/.test(tagRule[1]), '태그 줄바꿈 금지');
  assert.ok(RANKING_CSS.includes('html[data-lang="ja"] .sns-off-tag'), 'JA 폰트 규칙');
  // 태그는 흐림 opacity 와 별개(부모 opacity 영향 밖의 형제) — .sns-off-tag 안에 opacity 0.36 이 없어야 읽힌다
  assert.ok(!/\.sns-off-tag\s*\{[^}]*opacity/.test(tagRule[0]), '태그 자체는 흐리지 않는다');
});

/* ---------- 2. 공통 규칙 (개별 이름 하드코딩 없음) ---------- */

test('공통 규칙: snsPlatHtml 하나를 멤버 랭킹·그룹 랭킹이 같이 쓴다 · 개별 이름 하드코딩 없음', () => {
  assert.equal((RANKING_JS.match(/function snsPlatHtml\(/g) || []).length, 1, 'snsPlatHtml 정의 1곳');
  const snsMeta = RANKING_JS.slice(RANKING_JS.indexOf('function snsMetaHtml(t) {'), RANKING_JS.indexOf('function snsBadgeHtml(t) {'));
  const memMeta = RANKING_JS.slice(RANKING_JS.indexOf('function memberSnsMetaHtml(m) {'), RANKING_JS.indexOf('function memberSnsBadgeHtml(m) {'));
  assert.ok(snsMeta.includes('snsPlatHtml(p, v,'), '그룹 랭킹 = snsPlatHtml 호출');
  assert.ok(memMeta.includes('snsPlatHtml(p, v,'), '멤버 랭킹 = snsPlatHtml 호출');
  assert.ok(!snsMeta.includes('sns-off-tag') && !memMeta.includes('sns-off-tag'), '태그 마크업은 공통 함수 안에만');
  assert.equal((RANKING_JS.match(/class="sns-off-tag"/g) || []).length, 1, '태그 마크업 1곳');
  assert.equal(typeof core.snsPlatHtml, 'function', 'RankingCore.snsPlatHtml 노출');
  // 개별 멤버·팀 이름 하드코딩 금지
  for (const name of ['姫野ひなの', '大谷映美里', '佐々木舞香', '=LOVE', 'FRUITS ZIPPER']) {
    assert.ok(!RANKING_JS.includes(name), 'ranking.js 에 이름 하드코딩 없음: ' + name);
  }
  // 라벨 STR — 한/일
  assert.equal(core.STR.ko.snsExcluded, '합계 제외');
  assert.equal(core.STR.ja.snsExcluded, '合計外');
  assert.ok(!/[\uac00-\ud7a3]/.test(JSON.stringify(core.STR.ja)), 'ja STR 에 한글 0');
});

test('snsPlatHtml 단위: on=태그 없음 · off+값=단위+태그 · off+미수집=단위만(未収集) · title 유지', () => {
  core.setLang('ko');
  const pTt = { key: 'tiktok', label: 'TikTok', field: 'tiktok' };
  const T = core.STR.ko;
  const on = core.snsPlatHtml(pTt, 825683, true, T);
  assert.equal(on, '<span class="sns-plat on" data-plat="tiktok" data-on="1" title="TikTok 825,683"><b>TikTok</b> 82.6만</span>');
  assert.ok(!on.includes('sns-plat-unit') && !on.includes('sns-off-tag'));
  const off = core.snsPlatHtml(pTt, 825683, false, T);
  assert.equal(off, '<span class="sns-plat-unit off" data-plat="tiktok"><span class="sns-plat off" data-plat="tiktok" data-on="0" title="TikTok 825,683"><b>TikTok</b> 82.6만</span><span class="sns-off-tag" data-sns-off="tiktok">합계 제외</span></span>');
  const unc = core.snsPlatHtml(pTt, null, false, T);
  assert.equal(unc, '<span class="sns-plat-unit off" data-plat="tiktok"><span class="sns-plat off uncollected" data-plat="tiktok" data-on="0" title="TikTok 미수집"><b>TikTok</b> 미수집</span></span>');
  assert.ok(!unc.includes('sns-off-tag'), '미수집은 이미 합계 밖 표기라 태그 생략');
  // 2027-01-01 IMG_5634 — opts.noTag: 멤버 카드 2×2 칸용. 알약 없이 흐림 + title/aria-label `합계 제외`.
  const offNoTag = core.snsPlatHtml(pTt, 825683, false, T, { short: true, noTag: true });
  assert.equal(offNoTag, '<span class="sns-plat off" data-plat="tiktok" data-on="0" title="TikTok 825,683 · 합계 제외" aria-label="TikTok 825,683 · 합계 제외"><b>TT</b> 82.6만</span>');
  assert.ok(!offNoTag.includes('sns-off-tag') && !offNoTag.includes('sns-plat-unit'));
  // noTag + 켜짐/미수집은 기존과 동일
  assert.equal(core.snsPlatHtml(pTt, 825683, true, T, { short: true, noTag: true }),
    '<span class="sns-plat on" data-plat="tiktok" data-on="1" title="TikTok 825,683"><b>TT</b> 82.6만</span>');
  assert.equal(core.snsPlatHtml(pTt, null, false, T, { short: true, noTag: true }),
    '<span class="sns-plat off uncollected" data-plat="tiktok" data-on="0" title="TikTok 미수집"><b>TT</b> 미수집</span>');
  // 0 은 없는 것(미수집)과 같다 — 0 표기 금지
  assert.ok(!/sns-off-tag[^>]*>0</.test(core.snsPlatHtml(pTt, 0, false, T)));
  core.setLang('ja');
  assert.ok(core.snsPlatHtml(pTt, 825683, false, core.STR.ja).includes('<span class="sns-off-tag" data-sns-off="tiktok">合計外</span>'));
  core.setLang('ko');
});

/* ---------- 3. 멤버 랭킹 ---------- */

test('멤버 랭킹 X+IG: 꺼진 TikTok(값 있음)만 흐림+합계 제외 태그 · 켜진 X·IG 는 태그 없음 · 미수집은 미수집만', () => {
  resetMember(['x', 'instagram']);
  const html = el('rk-member-list').innerHTML;
  const B = core.memberSnsBoard();
  const top = B.ordered[0];
  assert.equal(top.handle, 'otani_emiri');
  const row = firstRow(html);
  // 켜진 X·Instagram — 태그 없음
  assert.ok(row.includes('class="sns-plat on" data-plat="x" data-on="1"'));
  assert.ok(row.includes('class="sns-plat on" data-plat="instagram" data-on="1"'));
  assert.ok(!row.includes('data-sns-off="x"') && !row.includes('data-sns-off="instagram"'), '켜진 플랫폼엔 합계 제외 태그 없음');
  // 꺼진 TikTok — 2027-01-01 IMG_5634: 멤버 카드 2×2 칸에서는 `합계 제외` 알약을 붙이지 않는다.
  //  (알약이 미니 순위 뱃지 #3 을 다음 줄로 밀어내던 원인) 흐림 + title/aria-label 로만 합계 제외를 알린다.
  const tt = core.memberPlatValue(top, 'tiktok');
  assert.ok(tt > 0);
  const ttTitle = 'TikTok ' + core.exactNumber(tt) + ' · 합계 제외';
  assert.ok(row.includes('<span class="sns-plat off" data-plat="tiktok" data-on="0" title="' + ttTitle + '" aria-label="' + ttTitle + '"><b>TT</b> ' + core.compactNumber(tt, 'ko') + '</span>'), '꺼진 TikTok — 흐림 + title/aria-label 합계 제외');
  assert.ok(!row.includes('sns-plat-unit'), '멤버 카드 칸에는 합계 제외 단위 랩 없음');
  assert.ok(!row.includes('sns-off-tag'), '멤버 카드 칸에는 합계 제외 알약 없음(미니 뱃지 줄바꿈 방지)');
  assert.deepEqual(tagsIn(row), [], '첫 행 태그 0');
  // 합계에는 TikTok 이 안 들어간다
  assert.equal(core.memberSnsSelectedTotal(top), core.memberPlatValue(top, 'x') + core.memberPlatValue(top, 'instagram'));
  // 미수집 off(佐々木舞香 TikTok) — 태그 없음, 未収集/미수집 표기 유지
  const sasaki = B.ordered.find((m) => m.handle === 'sasaki_maika');
  assert.equal(core.memberPlatValue(sasaki, 'tiktok'), null);
  const srow = core.memberSnsRow(sasaki, B.scopedRank.get(sasaki), null, false, B.scopedRank.get(sasaki));
  assert.ok(srow.includes('class="sns-plat off uncollected" data-plat="tiktok" data-on="0"'));
  assert.ok(srow.includes('<b>TT</b> 미수집'));
  assert.ok(!srow.includes('data-sns-off="tiktok"'), '미수집엔 합계 제외 태그 없음');
  // 멤버 목록 전체에도 합계 제외 알약 0 (알약은 그룹 랭킹 카드에만 남는다)
  assert.equal(tagsIn(html).length, 0, '멤버 목록 전체 태그 0');
  assert.ok(!html.includes('sns-off-tag'));
});

test('멤버 랭킹 3개 모두 ON: 꺼진 플랫폼 0 → 태그 0 · off 0 · 합계는 X+IG+TT', () => {
  resetMember(['x', 'instagram', 'tiktok']);
  const html = el('rk-member-list').innerHTML;
  assert.equal(tagsIn(html).length, 0, '태그 0');
  assert.ok(!html.includes('sns-off-tag'));
  assert.ok(!html.includes('sns-plat-unit'));
  assert.ok(!/class="sns-plat off/.test(html), 'off 플랫폼 없음');
  const B = core.memberSnsBoard();
  const top = B.ordered[0];
  assert.equal(top.handle, 'otani_emiri');
  assert.equal(core.memberSnsSelectedTotal(top),
    core.memberPlatValue(top, 'x') + core.memberPlatValue(top, 'instagram') + core.memberPlatValue(top, 'tiktok'));
  assert.ok(firstRow(html).includes('data-sns-badge="X+IG+TT"'));
});

test('멤버 랭킹 X 단독: 기존 X 랭킹 행 그대로 — 플랫폼 줄·태그 없음', () => {
  resetMember(['x']);
  const html = el('rk-member-list').innerHTML;
  assert.ok(html.includes('rank-row member-row'));
  assert.ok(!html.includes('sns-off-tag'));
  assert.ok(!html.includes('sns-plat'), 'X 단독에는 플랫폼 값 줄 없음');
  assert.ok(html.includes('rank-fdelta'), '기존 증감 유지');
});

test('멤버 랭킹 Instagram 단독: 꺼진 X·TikTok 은 흐림 + title/aria 합계 제외(알약 0) · Instagram 은 진하게', () => {
  resetMember(['instagram']);
  const B = core.memberSnsBoard();
  const top = B.ordered[0];
  assert.equal(top.handle, 'otani_emiri');
  const row = core.memberSnsRow(top, 1, null, false, 1);
  assert.equal(tagsIn(row).length, 0, '멤버 카드 合計外 알약 0 — 미니 뱃지 한 줄 유지');
  assert.ok(!row.includes('data-sns-off='));
  for (const k of ['x', 'tiktok']) {
    const v = core.memberPlatValue(top, k);
    assert.ok(v > 0);
    const t = (k === 'x' ? 'X' : 'TikTok') + ' ' + core.exactNumber(v) + ' · 합계 제외';
    assert.ok(row.includes('class="sns-plat off" data-plat="' + k + '" data-on="0" title="' + t + '" aria-label="' + t + '"'), k + ' 꺼짐 — title/aria-label 합계 제외');
  }
  assert.ok(!row.includes('data-sns-off="instagram"'));
  assert.ok(row.includes('class="sns-plat on" data-plat="instagram" data-on="1"'));
  assert.equal(core.memberSnsSelectedTotal(top), core.memberPlatValue(top, 'instagram'));
  // 미수집 off (TikTok 없는 멤버) — 알약 없음, 未収集 유지
  const noTt = B.ordered.find((m) => core.memberPlatValue(m, 'tiktok') === null);
  if (noTt) {
    const nrow = core.memberSnsRow(noTt, B.scopedRank.get(noTt), null, false, B.scopedRank.get(noTt));
    assert.ok(!nrow.includes('data-sns-off="tiktok"'));
    assert.ok(nrow.includes('<b>TT</b> 미수집'));
    assert.equal(tagsIn(nrow).length, 0);
  }
});

test('JA: 멤버 카드 꺼진 플랫폼 = 合計外 알약 없이 title/aria-label 合計外 · 한글 없음', () => {
  resetMember(['x', 'instagram']);
  core.setLang('ja');
  core.setMemberSnsSelection(['x', 'instagram']);
  const html = el('rk-member-list').innerHTML;
  const row = firstRow(html);
  assert.equal(tagsIn(row).length, 0, '멤버 카드 合計外 알약 0');
  assert.ok(!row.includes('합계 제외'));
  const B = core.memberSnsBoard();
  const top = B.ordered[0];
  const tt = core.memberPlatValue(top, 'tiktok');
  assert.ok(row.includes('<b>TT</b> ' + core.compactNumber(tt, 'ja') + '</span>'), 'TT 값 유지');
  assert.ok(row.includes('title="TikTok ' + core.exactNumber(tt) + ' · 合計外"'), 'title 에 合計外');
  assert.ok(row.includes('aria-label="TikTok ' + core.exactNumber(tt) + ' · 合計外"'), 'aria-label 에 合計外');
  assert.ok(!html.includes('합계 제외'));
  // 미수집은 未収集 그대로, 태그 없음
  const sasaki = B.ordered.find((m) => m.handle === 'sasaki_maika');
  const srow = core.memberSnsRow(sasaki, B.scopedRank.get(sasaki), null, false, B.scopedRank.get(sasaki));
  assert.ok(srow.includes('<b>TT</b> 未収集'));
  assert.ok(!srow.includes('data-sns-off="tiktok"'));
  core.setLang('ko');
  core.setMemberSnsSelection(['x']);
});

/* ---------- 4. 그룹 랭킹 — 같은 규칙 ---------- */

test('그룹 랭킹 X+IG: 꺼진 YouTube·TikTok 에 같은 단위+합계 제외 태그 · 켜진 X·IG 는 태그 없음 · 미수집은 태그 없음', () => {
  resetGroup(['x', 'instagram']);
  const B = core.snsBoard();
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  const row = core.snsRow(love, 1, null, false, 1);
  assert.deepEqual(tagsIn(row).map((t) => t.plat).sort(), ['tiktok', 'youtube'], '=LOVE 꺼진 YT·TT 둘 다 태그');
  for (const k of ['x', 'instagram']) assert.ok(!row.includes('data-sns-off="' + k + '"'), k + ' 켜짐 → 태그 없음');
  for (const k of ['youtube', 'tiktok']) {
    assert.ok(row.includes('<span class="sns-plat-unit off" data-plat="' + k + '"><span class="sns-plat off" data-plat="' + k + '" data-on="0"'), k + ' 단위');
    assert.ok(row.includes('<span class="sns-off-tag" data-sns-off="' + k + '">합계 제외</span>'));
  }
  assert.equal(core.snsSelectedTotal(love), love.x + love.instagram, '꺼진 YT·TT 는 합계 밖');
  // 미수집 off 팀(YouTube 미수집) — 태그 없이 미수집만
  const noYt = B.teams.find((t) => core.snsPlatValue(t, 'youtube') === null && core.snsPlatValue(t, 'tiktok') !== null);
  assert.ok(noYt, 'YouTube 미수집 + TikTok 값 있는 팀 존재');
  const nrow = core.snsRow(noYt, 1, null, false, 1);
  assert.ok(!nrow.includes('data-sns-off="youtube"'), '미수집엔 태그 없음');
  assert.ok(nrow.includes('<b>YouTube</b> 미수집'));
  assert.ok(nrow.includes('data-sns-off="tiktok"'), '값 있는 꺼진 TikTok 은 태그');
  // 공통 함수 snsPlatHtml 하나 — 그룹은 알약 유지(opts 없음), 멤버 카드는 noTag 로 알약 없이 흐림+title/aria
  resetMember(['x', 'instagram']);
  const mrow = firstRow(el('rk-member-list').innerHTML);
  assert.ok(row.includes('<span class="sns-plat-unit off" data-plat="tiktok"><span class="sns-plat off" data-plat="tiktok" data-on="0"'), '그룹 랭킹은 단위+알약 유지');
  assert.ok(mrow.includes('<span class="sns-plat off" data-plat="tiktok" data-on="0"'), '멤버 랭킹은 같은 off 값 span');
  assert.ok(!mrow.includes('sns-off-tag') && !mrow.includes('sns-plat-unit'), '멤버 카드 칸은 알약 생략(IMG_5634)');
  resetMember(['x']);
});

test('그룹 랭킹 4개 모두 ON: 태그 0 · 그룹 랭킹 X 단독(레거시 행): 플랫폼 줄 없음', () => {
  resetGroup(['x', 'youtube', 'instagram', 'tiktok']);
  const html = el('rk-team-list').innerHTML;
  assert.equal(tagsIn(html).length, 0);
  assert.ok(!html.includes('sns-off-tag'));
  assert.ok(!/class="sns-plat off/.test(html));
  // X 단독 → 기존 그룹 합계 행 그대로
  resetGroup(['x']);
  const xhtml = el('rk-team-list').innerHTML;
  assert.equal(xhtml.includes('sns-off-tag'), false);
  assert.equal(xhtml.includes('sns-plat'), false);
  assert.ok(xhtml.includes('rank-row team-row'));
});

test('그룹 랭킹 JA: 꺼진 플랫폼 태그 = 合計外', () => {
  resetGroup(['x', 'instagram']);
  core.setLang('ja');
  const love = SNS.teams.find((t) => t.name === '=LOVE');
  const row = core.snsRow(love, 1, null, false, 1);
  assert.deepEqual(tagsIn(row), [{ plat: 'youtube', text: '合計外' }, { plat: 'tiktok', text: '合計外' }]);
  assert.ok(!row.includes('합계 제외'));
  core.setLang('ko');
  resetGroup(['x']);
});
