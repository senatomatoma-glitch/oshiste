const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const BASE = 'https://oshiste.com/';

const KO = read('ranking-sns.html');
const JA = read('ranking-sns-ja.html');
const ROBOTS = read('robots.txt');
const SITEMAP = read('sitemap.xml');
const DOC = read('docs/seo-ja-og-policy.md');
const headOf = (text) => text.split('</head>')[0];

/* 2027-01-02 유키 QA 파트D P2(4) — ?tab=sns 공유 미리보기가 일반 랭킹 문구이던 문제.
 * SNS 합계(그룹 랭킹) 전용 정적 OG 진입 페이지 2장(ranking-sns.html · ranking-sns-ja.html)을 두고
 * T-395 스텁 정책(canonical → 도착 KO 페이지 · hreflang 없음 · sitemap 미등재 · robots Allow)대로 둔다. */

function runRedirect(html, search, hash) {
  const m = html.match(/<script>\s*\(function \(\) \{[\s\S]*?\}\)\(\);\s*<\/script>/);
  assert.ok(m, 'inline redirect script missing');
  let replaced = null;
  const sandbox = {
    window: {
      location: { search: search || '', hash: hash || '', replace: (u) => { replaced = u; } },
      OshisteLang: { save: () => {} }
    }
  };
  sandbox.window.window = sandbox.window;
  vm.runInNewContext(m[0].replace(/<\/?script>/g, ''), sandbox);
  return replaced;
}

test('ranking-sns.html (KO) — SNS 합계 전용 OG 메타 + T-395 스텁 정책', () => {
  const head = headOf(KO);
  assert.ok(head.includes('<html lang="ko"'));
  assert.ok(head.includes('<title>오시스테 · 📊 그룹 SNS 합계 랭킹'));
  assert.ok(head.includes('<meta property="og:title" content="오시스테 · 📊 그룹 SNS 합계 랭킹 (X·YouTube·Instagram·TikTok)">'));
  assert.ok(head.includes('SNS 합계 순위'));
  assert.ok(head.includes('<meta name="twitter:title" content="오시스테 · 📊 그룹 SNS 합계 랭킹'));
  assert.ok(head.includes('<meta property="og:image" content="https://oshiste.com/assets/og-image.png">'));
  assert.ok(head.includes('<meta property="og:image:width" content="1200">'));
  assert.ok(head.includes('<meta property="og:image:height" content="630">'));
  assert.ok(head.includes('<meta property="og:locale" content="ko_KR">'));
  assert.ok(head.includes('<meta property="og:url" content="https://oshiste.com/ranking-sns.html">'));
  assert.ok(head.includes('<link rel="canonical" href="https://oshiste.com/ranking.html">'));
  assert.ok(!head.includes('hreflang'));
  assert.ok(!KO.includes('noindex'));
  assert.ok(KO.includes('href="ranking.html?tab=sns"'));
  assert.ok(KO.includes('window.location.replace("ranking.html?"'));
  assert.ok(!/그룹 랭킹.*X 팔로워 수를 멤버별/.test(head), '일반 랭킹 og:description 이 아님');
});

test('ranking-sns-ja.html (JA) — 일본어 SNS 합계 전용 OG + T-395 스텁 정책', () => {
  const head = headOf(JA);
  assert.ok(head.includes('<html lang="ja" data-lang="ja">'));
  assert.ok(head.includes('<meta property="og:title" content="推しステ · 📊 グループSNS合計ランキング（X・YouTube・Instagram・TikTok）">'));
  assert.ok(head.includes('グループSNS合計ランキング'));
  assert.ok(head.includes('<meta name="twitter:title" content="推しステ · 📊 グループSNS合計ランキング'));
  assert.ok(head.includes('<meta property="og:image" content="https://oshiste.com/assets/og-image-ja.png">'));
  assert.ok(head.includes('<meta property="og:locale" content="ja_JP">'));
  assert.ok(head.includes('<meta property="og:url" content="https://oshiste.com/ranking-sns-ja.html">'));
  assert.ok(head.includes('<link rel="canonical" href="https://oshiste.com/ranking.html">'));
  assert.ok(!head.includes('hreflang'));
  assert.ok(!JA.includes('noindex'));
  assert.ok(JA.includes('href="ranking.html?tab=sns&amp;lang=ja"'));
  assert.ok(JA.includes('window.location.replace("ranking.html?"'));
});

test('리다이렉트 — tab=sns 로 보내고 다른 쿼리는 보존 · JA 는 lang=ja', () => {
  assert.equal(runRedirect(KO, '', ''), 'ranking.html?tab=sns');
  assert.equal(runRedirect(KO, '?tab=teams&sns=x,yt', ''), 'ranking.html?sns=x,yt&tab=sns');
  assert.equal(runRedirect(JA, '', ''), 'ranking.html?tab=sns&lang=ja');
  assert.equal(runRedirect(JA, '?sns=all&lang=ko', '#rk-panel-teams'), 'ranking.html?sns=all&tab=sns&lang=ja#rk-panel-teams');
});

test('robots Allow · sitemap 미등재(스텁 정책) · 정책 문서 기록', () => {
  assert.ok(ROBOTS.includes('Allow: /ranking-sns.html'));
  assert.ok(ROBOTS.includes('Allow: /ranking-sns-ja.html'));
  assert.ok(!SITEMAP.includes('ranking-sns'), 'sitemap 에는 스텁을 넣지 않는다(T-395)');
  assert.ok(DOC.includes('ranking-sns.html') && DOC.includes('ranking-sns-ja.html'));
  assert.ok(DOC.includes('P2(4)'));
});

test('기존 랭킹 페이지들의 OG 정책은 그대로 (일반 랭킹 og:title 유지)', () => {
  const RANKING = read('ranking.html');
  assert.ok(RANKING.includes('<meta property="og:title" content="오시스테 · 🏆 멤버·그룹 X 팔로워 랭킹">'));
  const RANKING_JA = read('ranking-ja.html');
  assert.ok(RANKING_JA.includes('推しステ · メンバー・グループ フォロワーランキング'));
  assert.ok(RANKING_JA.includes('<link rel="canonical" href="https://oshiste.com/ranking.html">'));
});
