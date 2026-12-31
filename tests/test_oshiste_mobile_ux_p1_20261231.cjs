const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TPL = read('config/idol_stay_template.html');
const PAGE = read('idol-stay.html');
const RCSS = read('assets/ranking.css');
const RHTML = read('ranking.html');
const DOC = read('docs/mobile-ux-rules.md');

/*
 * 🎨 QA 파트 D(접수 큐 2026-12-31 02:42) 모바일 UX P1 2건 — 390×844
 *  P1-1 홈 활성 조건 칩 줄: 「오늘」 프리셋 적용 시 칩 5개(4칩 + ↺ 리셋)가 되며 리셋 칩 오른쪽이 잘림
 *       → .active-strip flex-wrap: wrap · overflow: visible (가로 스크롤 숨김 금지)
 *  P1-2 멤버 랭킹 東京 639위 愛瀬ゆめ: 긴 팀명 칩이 팔로워 수 위로 겹침
 *       → .rank-team 공통 max-width: 100% · overflow: hidden · text-overflow: ellipsis (이름 하드코딩 금지)
 */

function ruleBody(css, selector) {
  const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const m = css.match(new RegExp(esc + '\\s*\\{([^}]*)\\}'));
  assert.ok(m, 'missing CSS rule: ' + selector);
  return m[1].replace(/\s+/g, ' ').trim();
}

test('P1-1 모바일 활성 조건 칩 스트립: 「↺ 초기화/リセット」 잘림 방지 — 줄바꿈 허용(가로 스크롤 숨김 금지)', () => {
  for (const [name, html] of [['config/idol_stay_template.html', TPL], ['idol-stay.html', PAGE]]) {
    const strip = ruleBody(html, '.active-strip');
    assert.ok(/flex-wrap:\s*wrap/.test(strip), [name, 'flex-wrap', strip]);
    assert.ok(/overflow:\s*visible/.test(strip), [name, 'overflow', strip]);
    assert.ok(!/overflow-x:\s*(auto|hidden|scroll)/.test(strip), [name, 'no hidden horizontal scroll', strip]);
    assert.ok(/min-width:\s*0/.test(strip), [name, 'min-width', strip]);
    const reset = ruleBody(html, '.reset-chip');
    assert.ok(/flex:\s*0 0 auto/.test(reset), [name, 'reset flex', reset]);
    assert.ok(/margin-left:\s*auto/.test(reset), [name, 'reset margin-left', reset]);
    assert.ok(/white-space:\s*nowrap/.test(reset), [name, 'reset nowrap', reset]);
  }
  // 템플릿과 생성 페이지의 규칙이 같아야 재생성(sync_idol_stay.py) 때 되돌아가지 않는다.
  assert.equal(ruleBody(TPL, '.active-strip'), ruleBody(PAGE, '.active-strip'));
  // 프리셋 적용 시 활성 칩 4개 + 리셋 칩 1개 = 5개를 그리는 마크업이 유지된다.
  assert.ok(PAGE.includes('id="active-strip"'));
  assert.ok(PAGE.includes('class="reset-chip" type="button" data-clear-kind="reset"'), 'reset chip rendered after active chips');
  assert.ok(PAGE.includes('filterUiT().reset'));
  assert.ok(PAGE.includes('id="pill-preset-osaka-chika-today"') && PAGE.includes('id="pill-preset-tokyo-chika-today"'));
});

test('P1-2 멤버 랭킹 긴 팀명 칩: 팔로워 수 위로 겹치지 않게 공통 max-width·말줄임(이름 하드코딩 금지)', () => {
  const team = ruleBody(RCSS, '.rank-team');
  assert.ok(/max-width:\s*100%/.test(team), ['max-width', team]);
  assert.ok(/min-width:\s*0/.test(team), ['min-width', team]);
  assert.ok(/overflow:\s*hidden/.test(team), ['overflow', team]);
  assert.ok(/text-overflow:\s*ellipsis/.test(team), ['text-overflow', team]);
  assert.ok(/white-space:\s*nowrap/.test(team), ['nowrap', team]);
  // 개별 이름을 하드코딩하지 않는다 — 모든 긴 팀명에 공통 적용.
  assert.ok(!/愛瀬|恋に落ちる/.test(RCSS), 'no per-team hardcoding in ranking.css');
  assert.ok(!/愛瀬|恋に落ちる/.test(RHTML), 'no per-team hardcoding in ranking.html');
  const line = ruleBody(RCSS, '.rank-line');
  assert.ok(/flex-wrap:\s*wrap/.test(line), ['rank-line wrap', line]);
  const body = ruleBody(RCSS, '.rank-body');
  assert.ok(/min-width:\s*0/.test(body), ['rank-body min-width', body]);
  // 캐시 무효화 버전 쿼리 + 공통 규칙 문서.
  assert.ok(RHTML.includes('assets/ranking.css?v=20261231e'), 'ranking.css version query');
  assert.ok(DOC.includes('.active-strip') && DOC.includes('.rank-team'), 'docs/mobile-ux-rules.md');
});
