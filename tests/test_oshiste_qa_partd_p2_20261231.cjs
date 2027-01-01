const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const BASE = 'https://oshiste.com/';

const CSS = read('assets/team-card.css');
const INDEX = read('index.html');
const IDOL = read('idol-stay.html');
const TPL = read('config/idol_stay_template.html');
const RANKING = read('ranking.html');
const SITEMAP = read('sitemap.xml');
const LANG_DETECT = read('assets/lang-detect.js');
const DOC_MODAL = read('docs/team-modal-ui-rules.md');
const DOC_SEO = read('docs/seo-ja-og-policy.md');

/*
 * 🔍 오시스테 QA 파트D(접수 큐 2026-12-31 02:42 · 유키) P2 대응 — 2026-12-31.
 *  1) -ja.html 7장은 JS 리다이렉트 스텁(실본문 일본어 전용 아님) → 2026-12-28 T-395 정책 유지:
 *     canonical 은 도착 KO 페이지 · hreflang 없음 · sitemap.xml 미등재. 회귀 방지 가드.
 *  2) 루트 `/` OG — 언어 기본 정책은 ko(lang-detect ④ 기본 ko) → 정적 OG 는 KO 유지.
 *     ja 로 판별된 경우에만 JS 가 og:locale·og:image 를 일본어 카드로 맞춘다.
 *  3) 줄바꿈 3군데(공통 CSS 규칙): メ/ンバー · クログ/ラ- · クリスティー/ィー · 모달 하단 「い。」 외톨이 줄.
 */

const JA_STUB_CANONICAL = {
  'idol-stay-ja.html': BASE,
  'index-ja.html': BASE,
  'osaka-today-ja.html': BASE + 'osaka-today.html',
  'rookies-ja.html': BASE + 'rookies.html',
  'venues-ja.html': BASE + 'venues.html',
  'ranking-ja.html': BASE + 'ranking.html',
  'free-live-ja.html': BASE + 'free-live.html'
};
const KO_PAIRED = ['index.html', 'idol-stay.html', 'osaka-today.html', 'rookies.html', 'venues.html', 'ranking.html', 'free-live.html'];

const headOf = (text) => text.split('</head>')[0];
const allHtml = () => fs.readdirSync(ROOT).filter((f) => f.endsWith('.html'));

function ruleBody(css, selector) {
  const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const m = css.match(new RegExp(esc + '\\s*\\{([^}]*)\\}'));
  assert.ok(m, 'missing CSS rule: ' + selector);
  return m[1].replace(/\s+/g, ' ').trim();
}
const stripComments = (css) => css.replace(/\/\*[\s\S]*?\*\//g, '');

test('T-395 유지: ‑ja.html 7장은 JS 리다이렉트 스텁 — canonical 은 도착 KO 페이지 · hreflang 없음 · og:url 자기 URL', () => {
  for (const [name, canonical] of Object.entries(JA_STUB_CANONICAL)) {
    const text = read(name);
    const head = headOf(text);
    assert.ok(head.includes('<html lang="ja"'), name + ' :: lang=ja');
    assert.ok(head.includes('<link rel="canonical" href="' + canonical + '">'), name + ' :: canonical → KO ' + canonical);
    assert.ok(!/rel="canonical" href="[^"]*-ja\.html"/.test(head), name + ' :: self canonical 금지(T-395)');
    assert.ok(!head.includes('hreflang'), name + ' :: 스텁에 hreflang 없음');
    assert.ok(head.includes('<meta property="og:url" content="' + BASE + name + '">'), name + ' :: og:url 자기 URL');
    assert.ok(head.includes('assets/og-image-ja.png'), name + ' :: og-image-ja');
    assert.ok(text.includes('window.location.replace('), name + ' :: JS 리다이렉트');
    assert.ok(!text.includes('noindex'), name + ' :: noindex 없음(X 카드)');
    // 스텁 본문엔 독립된 일본어 콘텐츠 페이지가 없다 — h1 1개 + 짧은 안내뿐(실본문화 전).
    assert.ok(text.length < 7000, name + ' :: 스텁 크기(실본문화 전)');
  }
});

test('T-395 유지: sitemap.xml 에 -ja 없음 · 어떤 페이지의 hreflang 도 스텁을 가리키지 않음 · KO 쌍 페이지엔 hreflang ja 없음', () => {
  assert.ok(!/-ja\.html/.test(SITEMAP), 'sitemap 에 -ja URL 없음');
  const locs = [...SITEMAP.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  assert.ok(locs.length >= 25, 'sitemap loc count ' + locs.length);
  for (const page of allHtml()) {
    const head = headOf(read(page));
    for (const tag of head.match(/<link[^>]*hreflang="[^"]+"[^>]*>/g) || []) {
      assert.ok(!/-ja\.html/.test(tag), page + ' :: hreflang 이 -ja 스텁을 가리킴: ' + tag);
    }
  }
  for (const page of KO_PAIRED) {
    const head = headOf(read(page));
    assert.ok(head.includes('hreflang="ko"'), page + ' :: hreflang ko');
    assert.ok(head.includes('hreflang="x-default"'), page + ' :: hreflang x-default');
    assert.ok(!head.includes('hreflang="ja"'), page + ' :: hreflang ja 없음');
  }
  assert.ok(DOC_SEO.includes('T-395') && DOC_SEO.includes('-ja.html'), 'docs/seo-ja-og-policy.md');
});

test('루트 `/` OG: 정적 기본은 KO(기본 언어 정책) · ja 판별 때만 JS 가 og:locale·og:image 를 일본어로', () => {
  const head = headOf(INDEX);
  // 기본 언어 정책: lang-detect ④ ko
  assert.ok(LANG_DETECT.includes('return browser() || "ko"'), 'lang-detect 기본값 ko');
  assert.ok(INDEX.includes('<html lang="ko" data-lang="ko">'));
  // 정적 OG 는 KO 그대로
  assert.ok(head.includes('<meta property="og:locale" content="ko_KR">'));
  assert.ok(head.includes('<meta property="og:locale:alternate" content="ja_JP">'));
  assert.ok(head.includes('<meta property="og:image" content="' + BASE + 'assets/og-image.png">'));
  assert.ok(head.includes('<meta property="og:title" content="오시스테 — '), '정적 og:title 은 KO');
  // 루트는 KO 표준 URL 하나 — hreflang ja 없음(T-395)
  assert.ok(head.includes('<link rel="canonical" href="' + BASE + '">'));
  assert.ok(!head.includes('hreflang="ja"'));
  // ja 판별 시 JS 가 OG 도 일본어 카드로 맞춘다
  const m = INDEX.match(/if \(lang === "ja"\) \{[\s\S]*?\n\s*\}/);
  assert.ok(m, 'index.html :: if (lang === "ja") OG 분기');
  const block = m[0];
  assert.ok(block.includes("setMeta('meta[property=\"og:locale\"]', \"ja_JP\")"), 'og:locale → ja_JP');
  assert.ok(block.includes("setMeta('meta[property=\"og:locale:alternate\"]', \"ko_KR\")"), 'og:locale:alternate → ko_KR');
  assert.ok(block.includes('assets/og-image-ja.png'), 'og:image → og-image-ja.png');
  assert.ok(block.includes('meta[name="twitter:image"]'), 'twitter:image → og-image-ja.png');
  assert.ok(block.includes('setMeta(\'meta[property="og:image:alt"]\''), 'og:image:alt 일본어');
  // JS 를 실행하지 않는 SNS 크롤러는 정적 KO 메타를 읽는다 — 일본어 공유는 -ja 링크가 정본(문서).
  assert.ok(DOC_SEO.includes('?tab=sns') && DOC_SEO.includes('X/Twitterbot'), 'docs 에 정적 한계 명시');
});

test('줄바꿈 P2: 팀명·멤버명·보호 안내문·하단 안내 공통 CSS 규칙 (keep-all + JA auto-phrase + balance)', () => {
  for (const sel of ['.tc-name', '.tc-mp-name', '.tc-member-chip', '.tc-privacy-notice', '.tc-note']) {
    const body = ruleBody(CSS, sel);
    assert.ok(/word-break:\s*keep-all/.test(body), sel + ' :: word-break keep-all');
    assert.ok(/line-break:\s*strict/.test(body), sel + ' :: line-break strict');
  }
  // JA 는 文節 단위 — 다섯 선택자 모두 auto-phrase
  const jaBlock = CSS.match(/html\[data-lang="ja"\] \.tc-name,\n(?:html\[data-lang="ja"\] \.[\w-]+,\n)*html\[data-lang="ja"\] \.[\w-]+ \{ word-break: auto-phrase; \}/);
  assert.ok(jaBlock, 'html[data-lang="ja"] auto-phrase 블록');
  for (const sel of ['.tc-name', '.tc-mp-name', '.tc-member-chip', '.tc-privacy-notice', '.tc-note']) {
    assert.ok(jaBlock[0].includes('html[data-lang="ja"] ' + sel), 'ja block :: ' + sel);
  }
  assert.ok(/word-break:\s*auto-phrase/.test(jaBlock[0]), 'ja block :: word-break auto-phrase');
  // 하단 안내 외톨이 줄 — text-wrap: balance
  assert.ok(/text-wrap:\s*balance/.test(ruleBody(CSS, '.tc-note')), '.tc-note :: text-wrap balance');
  // 개별 팀명·이름을 선택자/속성으로 하드코딩하지 않는다(주석 제외).
  const code = stripComments(CSS);
  assert.ok(!/クログラ|クリスティー|メンバー|Croire|乃木坂/.test(code), 'no per-team hardcoding in team-card.css');
  // 캐시 버스터: team-card.css/js 버전이 템플릿·페이지·랭킹에서 같다
  for (const [name, text] of [['idol-stay.html', IDOL], ['config/idol_stay_template.html', TPL], ['ranking.html', RANKING]]) {
    assert.ok(text.includes('assets/team-card.css?v=20270101a'), name + ' :: team-card.css?v=20270101a');
    assert.ok(text.includes('assets/team-card.js?v=20270101a'), name + ' :: team-card.js?v=20270101a');
  }
  // 공통 규칙 문서
  assert.ok(DOC_MODAL.includes('.tc-privacy-notice') && DOC_MODAL.includes('auto-phrase') && DOC_MODAL.includes('text-wrap: balance'));
});
