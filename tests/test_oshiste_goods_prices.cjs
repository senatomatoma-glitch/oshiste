const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

/*
 * 🛍️ 물판·체키 가격 블록(상세 팝업) 프론트 회귀 + oshi-board.js 캐시 고착 수정.
 *  - 템플릿에 goods-box 스타일이 있어야 하고(서버 렌더 블록은 sync_idol_stay.py 가 만든다),
 *  - 게시판(oshi-board.js)의 팀 목록 fetch 는 no-cache 여야 한다(옛 force-cache 잔존 금지).
 */

test('idol_stay_template: 물판·체키 가격 블록(goods-box) 스타일이 있다', () => {
  const tpl = read('config/idol_stay_template.html');
  for (const sel of ['.goods-box {', '.goods-box-title', '.goods-rows', '.goods-row {', '.goods-label', '.goods-price', '.goods-foot', '.goods-src', '.goods-note']) {
    assert.ok(tpl.includes(sel), 'missing style: ' + sel);
  }
  assert.ok(tpl.includes('OSHISTE_GOODS_PRICES'));
});

test('oshi-board.js: fetch 는 모두 no-cache/ no-store(force-cache 0건)', () => {
  const js = read('assets/oshi-board.js');
  assert.equal(js.includes('force-cache'), false, 'force-cache must be gone');
  assert.ok(js.includes('fetch(TEAMS_URL, { cache: "no-cache" })'));
  const page = read('oshi-board.html');
  assert.ok(page.includes('assets/oshi-board.js?v=20270102a'));
});
