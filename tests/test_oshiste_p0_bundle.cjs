const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const TEAM_JS = read('assets/team-card.js');
const TEAMS = JSON.parse(read('data/idol_teams.json'));
const BOARD = read('board.html');

/* 2026-12-27 P0/P1 묶음: 팀 카드 링크 'site' 번역 · board 모바일 헤더 버튼 잘림 수정. */

test('team-card.js: 링크 key "site" 를 KO "공식 사이트" / JA "公式サイト" 로 번역한다', () => {
  // I18N.ko.links / I18N.ja.links 의 site 라벨
  const koBlock = TEAM_JS.split('ko: {')[1].split('links: {')[1].split('}')[0];
  const jaBlock = TEAM_JS.split('ja: {')[1].split('links: {')[1].split('}')[0];
  assert.match(koBlock, /site:\s*"공식 사이트"/);
  assert.match(jaBlock, /site:\s*"公式サイト"/);
  assert.match(TEAM_JS, /var LINK_ORDER = \["x", "official", "site",/);

  // 데이터의 모든 링크 key 가 번역표에 있다 — site 링크 팀 수는 팀 DB 롤오버(더보이즈 등)로 변한다
  const siteTeams = TEAMS.teams.filter((t) => t.links && t.links.site);
  assert.ok(siteTeams.length > 0, 'site 링크 팀이 있어야 site 번역을 검증한다');
  const keys = new Set();
  for (const t of TEAMS.teams) for (const k of Object.keys(t.links || {})) keys.add(k);
  for (const k of keys) {
    assert.ok(koBlock.includes(k + ':'), 'ko links missing ' + k);
    assert.ok(jaBlock.includes(k + ':'), 'ja links missing ' + k);
  }
});

test('board.html: 모바일 헤더 .hero-right 가 줄어들며 줄바꿈돼 JA 모드 KO 버튼이 잘리지 않는다', () => {
  const i = BOARD.indexOf('@media (max-width: 600px) {');
  assert.ok(i > 0, 'mobile media query');
  const seg = BOARD.slice(i, i + 500);
  assert.ok(seg.includes('.hero-right { flex-wrap: wrap; flex-shrink: 1; min-width: 0; max-width: 100%; }'), seg);
});
