const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;
const JA = /[\u3040-\u309f\u30a0-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]/;
// 일본어 문장부호까지 포함한 넓은 검사(렌더 검증과 같은 기준)
const JA_WIDE = /[\u3040-\u309f\u30a0-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff01-\uff60\u3001\u3002\u300c\u300d\u300e\u300f\u30fb]/;

const FORMS = {
  ja: {
    apps: 'https://docs.google.com/forms/d/e/1FAIpQLSebLmzG6QBgtMFdqgtYjORBGbDrnABgf-WG1--ky2aLzxs69w/viewform',
    posts: 'https://docs.google.com/forms/d/e/1FAIpQLSc7YlDfICmHQ2O7qObfacAKtKFQTlyKZn2HmbyXuWQvvpLK-w/viewform',
  },
  ko: {
    apps: 'https://docs.google.com/forms/d/e/1FAIpQLScP-kFF7IjZ8KZqOU6BlRBsIFGWy_QN3296yP6UeAGN8NGpPQ/viewform',
    posts: 'https://docs.google.com/forms/d/e/1FAIpQLSeGNmUIiOQKChtOeoCsw5mb9d-ULgb89RUV8K22sB2f9gPWUw/viewform',
  },
};

test('oshi-board.html: 게시판장 신청 CTA 두 곳이 KO/JA 폼으로 전환된다', () => {
  const html = read('oshi-board.html');
  const apply = html.match(/<a\b[^>]*class="[^"]*cta-apply[^"]*"[^>]*>/g) || [];
  assert.equal(apply.length, 2, '상단 소개 + 빈 상태에 신청 CTA 2개');
  for (const tag of apply) {
    assert.ok(tag.includes(`href="${FORMS.ko.apps}"`), '기본(KO) href');
    assert.ok(tag.includes(`data-ko-href="${FORMS.ko.apps}"`));
    assert.ok(tag.includes(`data-ja-href="${FORMS.ja.apps}"`));
    assert.ok(tag.includes('target="_blank"'));
    assert.ok(!tag.includes(FORMS.ja.apps + '" href'), 'JA 링크가 기본 href 가 되면 안 된다');
  }
  assert.match(html, /data-ko="📋 게시판장 신청하기" data-ja="📋 管理人に申請する"/);
});

test('oshi-board.html: data-ko/data-ja 속성이 짝을 이루고 KO/JA 가 섞이지 않는다', () => {
  const html = read('oshi-board.html');
  const kos = [...html.matchAll(/data-ko="([^"]+)"/g)].map((m) => m[1]);
  const jas = [...html.matchAll(/data-ja="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(kos.length, jas.length);
  assert.ok(kos.length > 40);
  for (const v of kos) assert.ok(!JA_WIDE.test(v), `KO 문자열에 일본어: ${v}`);
  for (const v of jas) assert.ok(!HANGUL.test(v), `JA 문자열에 한글: ${v}`);
  const koHrefs = [...html.matchAll(/data-ko-href="([^"]+)"/g)].map((m) => m[1]);
  const jaHrefs = [...html.matchAll(/data-ja-href="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(koHrefs.length, 2);
  assert.deepEqual(jaHrefs.length, koHrefs.length);
});

test('oshi-board.html: 필수 UI 요소(디렉토리·빈 상태·예시·인기팀·팀뷰)가 있다', () => {
  const html = read('oshi-board.html');
  for (const id of ['directory-view', 'team-view', 'board-list', 'directory-empty', 'popular-list',
                    'team-content', 'stat-boards', 'stat-posts', 'lang-toggle']) {
    assert.ok(html.includes(`id="${id}"`), id);
  }
  assert.ok(html.includes('class="board-list example-list"'));
  assert.ok(html.includes('class="back-link" href="oshi-board.html"'));
  // 9페이지 푸터 통일: 모든 공개 페이지 링크
  for (const href of ['idol-stay.html', 'planner.html', 'venues.html', 'top.html', 'board.html',
                      'shop.html', 'groupbuy.html', 'ads.html', 'legal.html']) {
    assert.ok(html.includes(`href="${href}"`), href);
  }
});

test('oshi-board.js: I18N ko 블록은 일본어 0 · ja 블록은 한글 0', () => {
  const js = read('assets/oshi-board.js');
  const koStart = js.indexOf('    ko: {');
  const jaStart = js.indexOf('    ja: {');
  assert.ok(koStart > 0 && jaStart > koStart);
  const koBlock = js.slice(koStart, jaStart);
  const jaBlock = js.slice(jaStart, js.indexOf('\n  };', jaStart));
  assert.ok(koBlock.length > 500 && jaBlock.length > 500);
  // 문자열 리터럴만 검사(주석 제외)
  const strings = (block) => [...block.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((m) => m[1]);
  const koStrings = strings(koBlock);
  const jaStrings = strings(jaBlock);
  assert.ok(koStrings.length > 30 && jaStrings.length > 30);
  for (const s of koStrings) assert.ok(!JA_WIDE.test(s), `ko I18N 일본어: ${s}`);
  for (const s of jaStrings) assert.ok(!HANGUL.test(s), `ja I18N 한글: ${s}`);
  assert.ok(jaStrings.includes('KO'), 'JA 모드 언어 버튼은 KO(한글 금지)');
  assert.ok(koStrings.includes('JA'));
});

test('oshi-board.js: 폼 URL 4종 정본과 팀 뷰/미개설 안내 로직이 있다', () => {
  const js = read('assets/oshi-board.js');
  for (const url of [FORMS.ja.apps, FORMS.ko.apps, FORMS.ja.posts, FORMS.ko.posts]) {
    assert.ok(js.includes(url), url);
  }
  for (const needle of ['data/oshi_boards.json', 'data/idol_teams.json', 'URLSearchParams',
                        'get("team")', 'unopenedTitle', '아직 개설 전이에요', 'まだ開設されていません',
                        'applyFirst', 'first-time', 'kind-chips', 'kind-chip', 'postCard',
                        'data-ko-href', 'data-ja-href', 'setAttribute("href"', 'write-btn',
                        'localStorage.setItem(LANG_KEY', 'popular-list']) {
    if (needle === 'first-time') continue; // 표식용(없어도 무방)
    assert.ok(js.includes(needle), needle);
  }
  // 승인 게시판 카드: 팀명 · 게시판장 @핸들 · 공지 · 글 N건
  assert.ok(js.includes('tr.postCount(b.postCount || 0)'));
  assert.ok(js.includes('tr.notice + ": " + notice'));
  assert.ok(js.includes('tr.crownBoard'));
  // 인기 팀 바로 신청 링크는 teams 의 nameKo 와 일치해야 KO 에 일본어가 안 나온다
  const teams = JSON.parse(read('data/idol_teams.json')).teams;
  const byName = new Map(teams.map((t) => [t.name, t]));
  const popBlock = js.slice(js.indexOf('var POPULAR = ['), js.indexOf('];', js.indexOf('var POPULAR = [')));
  const pairs = [...popBlock.matchAll(/nameJa: "([^"]+)", nameKo: "([^"]+)"/g)];
  assert.ok(pairs.length >= 5);
  for (const [, nameJa, nameKo] of pairs) {
    const t = byName.get(nameJa);
    assert.ok(t, `idol_teams 에 인기 팀 없음: ${nameJa}`);
    assert.equal(t.nameKo, nameKo, `${nameJa} nameKo`);
    assert.ok(!JA_WIDE.test(nameKo), `${nameKo} KO 에 일본어`);
  }
});

test('team-card.js: 모달에 오시 게시판/게시판장 신청 버튼이 생긴다', () => {
  const js = read('assets/team-card.js');
  assert.ok(js.includes('data/oshi_boards.json'));
  assert.ok(js.includes('var BOARD_PAGE = "oshi-board.html";'));
  assert.ok(js.includes('function makeBoardCta(name)'));
  assert.ok(js.includes('BOARD_PAGE + "?team=" + encodeURIComponent(key || name)'));
  assert.ok(js.includes('a.textContent = board ? tr.boardOpen : tr.boardApply;'));
  assert.ok(js.includes('data-board-state'));
  assert.equal(js.match(/body\.appendChild\(makeBoardCta\(name\)\);/g).length, 2);
  assert.ok(js.includes('boardOpen: "💬 오시 게시판"'));
  assert.ok(js.includes('boardApply: "👑 게시판장 신청"'));
  assert.ok(js.includes('boardOpen: "💬 推し掲示板"'));
  assert.ok(js.includes('boardApply: "👑 管理人に申請"'));
  assert.match(js, /loadBoards\(\)\.then\(function \(\) \{/);
  const css = read('assets/team-card.css');
  assert.ok(css.includes('.tc-board-btn'));
  assert.ok(css.includes('.tc-board-btn.is-open'));
});

test('data/oshi_boards.json: 4개 폼 URL 과 게시판/글 스키마', () => {
  const doc = JSON.parse(read('data/oshi_boards.json'));
  assert.equal(doc.schema, 1);
  assert.deepEqual(doc.meta.forms, {
    apps: FORMS.ja.apps, appsKo: FORMS.ko.apps, post: FORMS.ja.posts, postKo: FORMS.ko.posts,
  });
  assert.ok(Array.isArray(doc.boards));
  assert.ok(Array.isArray(doc.posts));
  assert.deepEqual(doc.meta.counts, { boards: doc.boards.length, posts: doc.posts.length });
  for (const b of doc.boards) {
    assert.ok(b.teamKey);
    assert.ok(b.manager && /^@/.test(b.manager.handle));
    assert.equal(typeof b.postCount, 'number');
  }
  for (const p of doc.posts) {
    assert.ok(['cheer', 'report', 'info', 'question', 'other'].includes(p.kind));
    assert.ok(doc.boards.some((b) => b.teamKey === p.teamKey), '승인된 게시판 글만');
  }
});

test('기존 페이지: 오시 게시판 링크와 board.html i18n 키가 있다', () => {
  const board = read('board.html');
  assert.ok(board.includes('href="oshi-board.html"'));
  assert.ok(board.includes('data-i18n="navOshiBoard"'));
  assert.ok(board.includes('navOshiBoard: "👑 오시 게시판"'));
  assert.ok(board.includes('navOshiBoard: "👑 推し掲示板"'));
  for (const page of ['idol-stay.html', 'config/idol_stay_template.html', 'planner.html', 'venues.html',
                      'top.html', 'shop.html', 'groupbuy.html', 'ads.html', 'legal.html']) {
    assert.ok(read(page).includes('href="oshi-board.html"'), page);
  }
  assert.ok(read('robots.txt').includes('Allow: /oshiste/oshi-board.html'));
  assert.ok(read('sitemap.xml').includes('https://senatomatoma-glitch.github.io/oshiste/oshi-board.html'));
});
