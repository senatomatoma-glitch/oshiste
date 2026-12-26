const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const CODE = read('assets/lang-detect.js');

function makeEnv({ search = '', saved = {}, languages = [], language = '', href = 'https://oshiste.com/osaka-today.html' } = {}) {
  const store = Object.assign({}, saved);
  const replaced = [];
  const loc = { search, href: href + search };
  const env = {
    localStorage: {
      getItem: (k) => (Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
      removeItem: (k) => { delete store[k]; },
    },
    navigator: { languages, language },
    location: loc,
    history: {
      state: null,
      replaceState: (_s, _t, url) => {
        replaced.push(url);
        loc.href = 'https://oshiste.com' + url;
        const q = url.indexOf('?');
        loc.search = q === -1 ? '' : url.slice(q).split('#')[0];
      },
    },
    URL,
    decodeURIComponent,
  };
  env.window = env;
  vm.createContext(env);
  vm.runInContext(CODE, env);
  return { api: env.OshisteLang, store, replaced, env };
}

test('lang-detect.js: ?lang=ja 가 저장값·브라우저 언어보다 먼저다 (한국어 기기에서도 日本語)', () => {
  const { api, store, replaced } = makeEnv({
    search: '?lang=ja', saved: { 'pref:lang': 'ko' }, languages: ['ko-JP', 'ko'], language: 'ko-KR',
  });
  assert.equal(api.detect(), 'ja');
  assert.equal(store['pref:lang'], 'ja');
  assert.equal(store['oshiste_lang'], 'ja');
  // 주소창에서는 lang 만 빠지고 나머지 파라미터는 남는다
  assert.deepEqual(replaced, ['/osaka-today.html']);
});

test('lang-detect.js: ?lang=ko 는 일본어 브라우저에서도 한국어로 시작한다', () => {
  const { api, store, replaced } = makeEnv({
    search: '?utm_source=x&lang=ko', saved: { 'pref:lang': 'ja' }, languages: ['ja-JP'], language: 'ja-JP',
  });
  assert.equal(api.detect(), 'ko');
  assert.equal(store['pref:lang'], 'ko');
  assert.deepEqual(replaced, ['/osaka-today.html?utm_source=x']);
});

test('lang-detect.js: 저장된 토글 선택이 브라우저 언어보다 먼저다', () => {
  const { api } = makeEnv({ saved: { 'pref:lang': 'ko' }, languages: ['ja-JP'], language: 'ja-JP' });
  assert.equal(api.detect(), 'ko');
  const { api: api2 } = makeEnv({ saved: { oshiste_lang: 'ja' }, languages: ['ko-KR'], language: 'ko-KR' });
  assert.equal(api2.detect(), 'ja');
  const { api: api3 } = makeEnv({ saved: { 'oshiste:board:lang': 'ja' }, languages: ['ko-KR'], language: 'ko-KR' });
  assert.equal(api3.detect(), 'ja');
});

test('lang-detect.js: 저장값이 없으면 브라우저 언어 — ja* → ja, ko* → ko', () => {
  assert.equal(makeEnv({ languages: ['ja-JP', 'en-US'], language: 'ja-JP' }).api.detect(), 'ja');
  assert.equal(makeEnv({ languages: ['en-US', 'ja'], language: 'en-US' }).api.detect(), 'ja');
  assert.equal(makeEnv({ languages: [], language: 'ja' }).api.detect(), 'ja');
  assert.equal(makeEnv({ languages: ['ko-KR', 'en-US'], language: 'ko-KR' }).api.detect(), 'ko');
  // 기존 기본값 유지
  assert.equal(makeEnv({ languages: ['en-US'], language: 'en-US' }).api.detect(), 'ko');
  assert.equal(makeEnv({}).api.detect(), 'ko');
});

test('lang-detect.js: 시간대·IP 로 판단하지 않는다 (오사카의 한국어 기기 = ko 유지)', () => {
  // 주석을 뺀 실제 코드만 본다(주석에는 “Asia/Tokyo 를 보지 않는다”는 설명이 있다).
  const BARE = CODE.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '');
  assert.ok(!/timeZone|Asia\/Tokyo|Intl\.|geoip|country/i.test(BARE));
  const { api } = makeEnv({ languages: ['ko-KR'], language: 'ko-KR' });
  assert.equal(api.detect(), 'ko');
});

test('lang-detect.js: 저장이 막히면(프라이빗 등) ?lang 을 주소에서 지우지 않는다', () => {
  const env = {
    location: { search: '?lang=ja', href: 'https://oshiste.com/osaka-today.html?lang=ja' },
    navigator: { languages: ['ko-KR'], language: 'ko-KR' },
    history: { replaceState: () => { throw new Error('blocked'); } },
    URL,
    decodeURIComponent,
    localStorage: { getItem: () => null, setItem: () => { throw new Error('quota'); } },
  };
  env.window = env;
  vm.createContext(env);
  vm.runInContext(CODE, env);
  assert.equal(env.OshisteLang.detect(), 'ja');
});

test('osaka-today-ja.html: 모든 방문자를 ja 로 저장하고 ?lang=ja 로 보낸다', () => {
  const html = read('osaka-today-ja.html');
  assert.match(html, /OshisteLang\.save\("ja"\)/);
  assert.match(html, /window\.location\.replace\("osaka-today\.html\?" \+ rest\.join\("&"\)\)/);
  assert.match(html, /rest\.push\("lang=ja"\)/);
  // X 카드 크롤러가 따라가 미리보기 카드를 잃던 meta refresh 는 두지 않는다(2026-12-26 제거).
  assert.ok(!/http-equiv=["']refresh["']/i.test(html));
});

test('landing.js / 공용 JS: 첫 언어 판별을 OshisteLang.detect 로 위임한다', () => {
  for (const rel of ['assets/landing.js', 'assets/planner.js', 'assets/top.js', 'assets/venues.js', 'assets/anniversary.js', 'assets/oshi-board.js']) {
    assert.match(read(rel), /OshisteLang\.detect/, rel);
  }
});
