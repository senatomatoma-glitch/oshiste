const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const CODE = fs.readFileSync(path.join(ROOT, 'assets/home-btn.js'), 'utf8');

function makeLink(attrs) {
  const store = Object.assign({}, attrs);
  return {
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
    setAttribute(k, v) { store[k] = String(v); },
    attrs: store,
  };
}

function run(lang, links, readyState) {
  const docAttrs = { 'data-lang': lang, lang };
  const observers = [];
  class MutationObserverStub {
    constructor(cb) { this.cb = cb; observers.push(this); }
    observe() {}
  }
  const document = {
    readyState: readyState || 'complete',
    documentElement: {
      getAttribute(k) { return Object.prototype.hasOwnProperty.call(docAttrs, k) ? docAttrs[k] : null; },
      setAttribute(k, v) { docAttrs[k] = String(v); },
    },
    querySelectorAll(sel) { return sel === 'a.home-btn, a.hero-home-link' ? links : []; },
    addEventListener() {},
  };
  const ctx = { document, MutationObserver: MutationObserverStub };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(CODE, ctx);
  return { docAttrs, observers };
}

function sampleLinks() {
  const home = makeLink({
    href: 'idol-stay.html', 'aria-label': '홈으로',
    'data-aria-ko': '홈으로', 'data-aria-ja': 'トップへ',
  });
  const logo = makeLink({
    href: 'idol-stay.html', 'aria-label': '오시스테 홈으로',
    'data-aria-ko': '오시스테 홈으로', 'data-aria-ja': '推しステ トップへ',
  });
  return { home, logo };
}

test('home-btn.js: KO 모드 — 🏠 버튼·로고 링크 href 는 idol-stay.html, aria-label 은 한국어', () => {
  const { home, logo } = sampleLinks();
  run('ko', [home, logo]);
  assert.equal(home.attrs.href, 'idol-stay.html');
  assert.equal(logo.attrs.href, 'idol-stay.html');
  assert.equal(home.attrs['aria-label'], '홈으로');
  assert.equal(logo.attrs['aria-label'], '오시스테 홈으로');
});

test('home-btn.js: JA 모드 — ?lang=ja 로 언어를 유지하고 aria-label 은 일본어', () => {
  const { home, logo } = sampleLinks();
  run('ja', [home, logo]);
  assert.equal(home.attrs.href, 'idol-stay.html?lang=ja');
  assert.equal(logo.attrs.href, 'idol-stay.html?lang=ja');
  assert.equal(home.attrs['aria-label'], 'トップへ');
  assert.equal(logo.attrs['aria-label'], '推しステ トップへ');
});

test('home-btn.js: KO/JA 토글이 html[data-lang] 을 바꾸면 링크·aria-label 도 따라 바뀐다', () => {
  const { home, logo } = sampleLinks();
  const { docAttrs, observers } = run('ko', [home, logo]);
  assert.equal(home.attrs.href, 'idol-stay.html');
  assert.equal(observers.length, 1);

  docAttrs['data-lang'] = 'ja';
  observers[0].cb();
  assert.equal(home.attrs.href, 'idol-stay.html?lang=ja');
  assert.equal(home.attrs['aria-label'], 'トップへ');
  assert.equal(logo.attrs['aria-label'], '推しステ トップへ');

  docAttrs['data-lang'] = 'ko';
  observers[0].cb();
  assert.equal(home.attrs.href, 'idol-stay.html');
  assert.equal(home.attrs['aria-label'], '홈으로');
});

test('home-btn.js: data-lang 이 아직 없으면(lang 속성만) lang 을 따른다', () => {
  const { home, logo } = sampleLinks();
  const docAttrs = { lang: 'ja' };
  const document = {
    readyState: 'complete',
    documentElement: {
      getAttribute(k) { return Object.prototype.hasOwnProperty.call(docAttrs, k) ? docAttrs[k] : null; },
      setAttribute(k, v) { docAttrs[k] = String(v); },
    },
    querySelectorAll() { return [home, logo]; },
    addEventListener() {},
  };
  const ctx = { document };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(CODE, ctx);
  assert.equal(home.attrs.href, 'idol-stay.html?lang=ja');
});

test('home-btn.js: DOM 파싱 전(loading)에는 DOMContentLoaded 뒤에 동작한다', () => {
  const { home, logo } = sampleLinks();
  let fired = null;
  const docAttrs = { 'data-lang': 'ja' };
  const document = {
    readyState: 'loading',
    documentElement: {
      getAttribute(k) { return Object.prototype.hasOwnProperty.call(docAttrs, k) ? docAttrs[k] : null; },
      setAttribute(k, v) { docAttrs[k] = String(v); },
    },
    querySelectorAll() { return [home, logo]; },
    addEventListener(type, fn) { if (type === 'DOMContentLoaded') fired = fn; },
  };
  const ctx = { document };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(CODE, ctx);
  assert.equal(home.attrs.href, 'idol-stay.html', 'DOMContentLoaded 전에는 아직 그대로');
  assert.ok(fired);
  fired();
  assert.equal(home.attrs.href, 'idol-stay.html?lang=ja');
});
