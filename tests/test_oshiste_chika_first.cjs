const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const PAGE = read('idol-stay.html');
const PAGE_ALL = require('./oshiste_page_helper.js').fullPageHtml();  // ① 인라인 40장 + 지연 로딩 청크 카드 전체
const DATA = JSON.parse(read('data/idol_planner_events.json'));

/*
 * 지하 아이돌(cat == "chika") 목록 맨 위 우선 정렬 + 날짜·빠른 시간 순 정렬
 * (2026-12-27 세나님 지시: "지하 아이돌 걸 먼저 제일 위로" → "카드 순서도 날짜 그리고 빠른 시간 순서 대로").
 *  - 정적 카드 DOM 순서와 data/idol_planner_events.json 순서가 같은 규칙이어야 한다:
 *      chika 먼저 → start 오름차순 → 시작 시각(t0, 없으면 '99:99') → id 순.
 *  - 필터(월·카테고리 칩·검색)는 hidden 토글만 하고 순서를 바꾸지 않는다.
 */

const cards = PAGE_ALL.match(/<article class="ticket[\s\S]*?<\/article>/g) || [];
const cardMeta = cards.map((block) => {
  const id = (block.match(/data-id="([^"]+)"/) || [])[1];
  const cat = (block.match(/data-cat="([^"]*)"/) || [])[1];
  const start = (block.match(/data-start="([^"]*)"/) || [])[1];
  const t0 = (block.match(/data-t0="([^"]*)"/) || [])[1] || '';
  return { id, cat, start, t0 };
});
const listKey = (m) => [m.start, m.t0 || '99:99', m.id];
const ordered = (arr) => arr.every((x, i) => i === 0 || JSON.stringify(listKey(arr[i - 1])) <= JSON.stringify(listKey(x)));

test('첫 카드들이 지하 아이돌(chika) — chika 전부가 다른 카테고리보다 앞에 온다', () => {
  assert.equal(cardMeta.length, DATA.count);
  const chika = DATA.events.filter((e) => e.cat === 'chika').length;
  assert.ok(chika > 0, 'no chika events');
  assert.deepEqual(cardMeta.slice(0, chika).map((c) => c.cat), Array(chika).fill('chika'));
  assert.ok(cardMeta.slice(chika).every((c) => c.cat !== 'chika'));
  assert.equal(cardMeta[0].cat, 'chika');
  assert.ok(DATA.events.slice(0, chika).every((e) => e.cat === 'chika'));
  assert.ok(DATA.events.slice(chika).every((e) => e.cat !== 'chika'));
});

test('chika 내부 · 비-chika 내부 모두 start → 시작 시각(t0) → id 순으로 오름차순', () => {
  const chikaCount = cardMeta.filter((c) => c.cat === 'chika').length;
  assert.ok(ordered(cardMeta.slice(0, chikaCount)));
  assert.ok(ordered(cardMeta.slice(chikaCount)));
  const docChika = DATA.events.filter((e) => e.cat === 'chika').map((e) => ({ id: e.id, start: e.start, t0: e.t0 }));
  const docOther = DATA.events.filter((e) => e.cat !== 'chika').map((e) => ({ id: e.id, start: e.start, t0: e.t0 }));
  assert.ok(ordered(docChika));
  assert.ok(ordered(docOther));
  // 비-chika 그룹도 시작일이 가장 이른 것부터 시작
  assert.equal(docOther[0].start, docOther.map((e) => e.start).sort()[0]);
  // 같은 날 카드 안에서는 시각이 있는 카드가 시각 없는 카드('99:99')보다 앞에 온다
  const sameDay = docChika.filter((e) => e.start === docChika[0].start);
  const firstMissing = sameDay.findIndex((e) => !e.t0);
  if (firstMissing >= 0) assert.ok(sameDay.slice(firstMissing).every((e) => !e.t0));
});

test('DOM 카드 순서 == planner JSON 순서 (data-t0 까지 일치)', () => {
  assert.deepEqual(cardMeta.map((c) => c.id), DATA.events.map((e) => e.id));
  assert.deepEqual(cardMeta.map((c) => c.t0), DATA.events.map((e) => e.t0 || ''));
});

test('월·카테고리 필터 스크립트는 hidden 토글만 — 정렬을 다시 바꾸지 않는다', () => {
  const tpl = read('config/idol_stay_template.html');
  assert.ok(!tpl.includes('cards.sort('));
  assert.ok(!tpl.includes('list.appendChild(card)'));
  // 월 필터 칩·카테고리 칩·활성 칩 영역은 그대로 존재
  for (const needle of ['id="month-tabs"', 'id="cat-filters"', 'id="active-strip"', 'id="region-filters"']) {
    assert.ok(PAGE.includes(needle), needle);
  }
});
