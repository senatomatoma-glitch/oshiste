const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

function makeLangDetect({ search, href, saved = {}, languages = ['ko-KR'], language = 'ko-KR' }) {
  const store = Object.assign({}, saved);
  const replaced = [];
  const loc = { search, href };
  const env = {
    localStorage: {
      getItem: (k) => (Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
      removeItem: (k) => { delete store[k]; },
    },
    navigator: { languages, language },
    location: loc,
    history: { state: null, replaceState: (_s, _t, url) => { replaced.push(url); } },
    URL,
    decodeURIComponent,
  };
  env.window = env;
  vm.createContext(env);
  vm.runInContext(read('assets/lang-detect.js'), env);
  return { api: env.OshisteLang, replaced, store };
}

test('T-362 #28: ads.html?lang=ja 는 한국어 기기에서도 ja 로 판별된다', () => {
  const { api, replaced } = makeLangDetect({
    search: '?lang=ja', href: 'https://oshiste.com/ads.html?lang=ja',
  });
  assert.equal(api.detect(), 'ja');
  assert.deepEqual(replaced, ['/ads.html']);
});

test('T-362 #28: rookies.html?lang=ko 는 일본어 기기에서도 ko 로 판별된다', () => {
  const { api, replaced } = makeLangDetect({
    search: '?lang=ko', href: 'https://oshiste.com/rookies.html?lang=ko',
    saved: { 'pref:lang': 'ja' }, languages: ['ja-JP'], language: 'ja-JP',
  });
  assert.equal(api.detect(), 'ko');
  assert.deepEqual(replaced, ['/rookies.html']);
});

test('T-362 #28: ads.html 은 lang-detect 뒤에 ?lang= 결과로 data-ja 를 적용한다', () => {
  const html = read('ads.html');
  const head = html.slice(0, html.indexOf('</head>'));
  assert.match(head, /<script src="assets\/lang-detect\.js\?v=\d+"><\/script>/);
  assert.match(html, /OshisteLang\.detect\(\)/);
  assert.match(html, /el\.getAttribute\(lang === "ko" \? "data-ko" : "data-ja"\)/);
  assert.ok(html.includes('id="lang-toggle"'));
  // data-ko / data-ja 짝이 맞아야 ?lang=ja 에서 빠지는 문구가 없다
  assert.equal(html.split('data-ko="').length, html.split('data-ja="').length);
});

test('T-362 #28: rookies.html 은 lang-detect + landing.js 로 data-ja 화면을 그린다', () => {
  const html = read('rookies.html');
  const head = html.slice(0, html.indexOf('</head>'));
  assert.match(head, /<script src="assets\/lang-detect\.js\?v=\d+"><\/script>/);
  assert.match(html, /<script src="assets\/landing\.js\?v=\d+" defer><\/script>/);
  assert.ok(html.includes('id="lang-toggle"'));
  assert.equal(html.split('data-ko="').length, html.split('data-ja="').length);
  const landing = read('assets/landing.js');
  assert.match(landing, /OshisteLang\.detect/);
  assert.match(landing, /lang === "ja" \? "data-ja" : "data-ko"/);
});

test('T-362 #27: index.html 은 한 화면에 JA·KO 를 동시에 병기하지 않는다', () => {
  const html = read('index.html');
  const head = html.slice(0, html.indexOf('</head>'));
  assert.match(head, /<script src="assets\/lang-detect\.js\?v=\d+"><\/script>/);
  // html[data-lang] 에 따라 반대 언어를 숨긴다
  assert.match(html, /html\[data-lang="ko"\] \[data-only="ja"\], html\[data-lang="ja"\] \[data-only="ko"\]\s*\{\s*display:\s*none/);
  const body = html.slice(html.indexOf('<body>'));
  assert.ok(body.includes('data-only="ko"'));
  assert.ok(body.includes('data-only="ja"'));
  // 목적지로 같은 언어를 들고 간다(?lang=)
  assert.match(html, /idol-stay\.html\?lang=/);
  // 본문의 보이는 문구는 모두 data-only 로 한 언어씩만 감싼다
  const main = body.slice(body.indexOf('<main>'), body.indexOf('</main>'));
  const stripped = main.replace(/<[^>]*data-only="(ko|ja)"[^>]*>[\s\S]*?<\/[a-z0-9]+>/gi, '');
  assert.ok(!/[\uac00-\ud7a3]/.test(stripped.replace(/<[^>]*>/g, '')), stripped);
  assert.ok(!/[\u3040-\u30ff\u4e00-\u9fff]/.test(stripped.replace(/<[^>]*>/g, '')), stripped);
});
