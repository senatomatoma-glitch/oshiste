const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

/** 오시스테 KO/JA 폼 14종 — 공개 viewform URL 정본. */
const URLS = {
  ja: {
    posts: 'https://docs.google.com/forms/d/e/1FAIpQLSc8afR2I_dPYC8W6zALVxEJ_dwZer7N3tW1cKz431Urwb6RBA/viewform',
    submissions: 'https://docs.google.com/forms/d/e/1FAIpQLSfGY_mfImCZCNV07A-0_dr1XdZcYJvfKLwjx_r_TARjZhWDHw/viewform',
    verifications: 'https://docs.google.com/forms/d/e/1FAIpQLSddsVgRpInzW_--TSXSy6kPyzdpRJLAHI9_5oy1zYkBxm5s0Q/viewform',
    reports: 'https://docs.google.com/forms/d/e/1FAIpQLSf6XWtU1sjim3zNu6fh2DbRjeQSvNS-k2shNfx9nbJRNloz7A/viewform',
    orders: 'https://docs.google.com/forms/d/e/1FAIpQLSc9v1S_ISJYsSgstO86ewlGp8vPTCWQ5bZKMYDiH95XYS23Jw/viewform',
    orders_tomohan: 'https://docs.google.com/forms/d/e/1FAIpQLSchj7xxcTorhv-O6_3hhf-BUbFWIzAiatUZscU3SdcFOy8pyQ/viewform',
    groupbuys: 'https://docs.google.com/forms/d/e/1FAIpQLSc060egEL48x_vUPeCA8OPN5cinfUkR3KKy1kF358yXsZ4xkg/viewform',
  },
  ko: {
    posts: 'https://docs.google.com/forms/d/e/1FAIpQLSdpkpQry3GA89FId8qaaoVxSuWMHFWv_iDk1ecBomOru-agQg/viewform',
    submissions: 'https://docs.google.com/forms/d/e/1FAIpQLSd1yY03unu7jd47t-vM6_wJbeZUxZnGIydfYOcnZ_qrkrmQfg/viewform',
    verifications: 'https://docs.google.com/forms/d/e/1FAIpQLSf5_4hQIoaDcHDlXRDOCnIG49pa3ADDqkV8EPfmAnw3Wy1kJQ/viewform',
    reports: 'https://docs.google.com/forms/d/e/1FAIpQLSdoeDLOKrVHHdVbO74CBY2ThHVzALsPbDwlnYn0kLiVnkt8wg/viewform',
    orders: 'https://docs.google.com/forms/d/e/1FAIpQLSebepHCIhuF-L5SAtV3hD1jBQMmhU32fx7Ke5dSxFIaYBLHNw/viewform',
    orders_tomohan: 'https://docs.google.com/forms/d/e/1FAIpQLSdTMQi7WzYly5nVEdcpqG8_9Xb_K716IHeiB7EZbV6YrUGRfw/viewform',
    groupbuys: 'https://docs.google.com/forms/d/e/1FAIpQLSfy32gshQ6agC2DHkgBNR2NnU6uB0raAaqvZjOzmnc8hkdFog/viewform',
  },
};

const HANGUL = /[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]/;

function anchorByAttr(html, needle) {
  const re = /<a\b[^>]*>/g;
  let m;
  while ((m = re.exec(html))) if (m[0].includes(needle)) return m[0];
  return null;
}

test('shop.html: 사전주문·통판 폼 버튼은 JA viewform으로 바로 연결된다(일본어 전용)', () => {
  const html = read('shop.html');
  const anchors = html.match(/<a\b[^>]*href="https:\/\/docs\.google\.com\/forms\/[^"]+"[^>]*>/g) || [];
  assert.equal(anchors.length, 2, '폼 버튼 2개');
  assert.ok(anchors[0].includes(URLS.ja.orders));
  assert.ok(anchors[1].includes(URLS.ja.orders_tomohan));
  assert.ok(!html.includes('data-ko-href'));
  assert.ok(!html.includes('data-ja-href'));
  assert.ok(!html.includes(URLS.ko.orders));
  // 언어 전환 스크립트·KO 문구 없음
  assert.ok(!html.includes('pref:lang'));
  assert.ok(!html.includes('lang-toggle'));
  assert.ok(!HANGUL.test(html));
});

test('groupbuy.html: 공동구매 등록 폼 버튼은 JA viewform 하나다', () => {
  const html = read('groupbuy.html');
  const anchors = html.match(/<a\b[^>]*href="https:\/\/docs\.google\.com\/forms\/[^"]+"[^>]*>/g) || [];
  assert.equal(anchors.length, 1);
  assert.ok(anchors[0].includes(URLS.ja.groupbuys));
  assert.ok(!html.includes('data-ko-href'));
  assert.ok(!html.includes(URLS.ko.groupbuys));
  assert.ok(!HANGUL.test(html));
  assert.ok(html.includes('badge: "公式"'));
  assert.ok(html.includes('esc(t("badge"))'));
});

test('board.html: 폼 링크 4종은 JA viewform으로 고정된다', () => {
  const html = read('board.html');
  for (const key of ['posts', 'submissions', 'verifications', 'reports']) {
    assert.ok(html.includes(URLS.ja[key]), `JA ${key}`);
    assert.ok(!html.includes(URLS.ko[key]), `KO ${key} 없음`);
  }
  assert.match(html, /function activeForms\(\)/);
  assert.match(html, /JA_FORMS\.post/);
  assert.match(html, /JA_FORMS\.submission/);
  assert.match(html, /JA_FORMS\.verify/);
  assert.match(html, /JA_FORMS\.report/);
  assert.ok(html.includes('reportEntryPostId: "283328137"'), 'JA 신고 폼 prefill entry id');
  assert.ok(!html.includes('reportEntryPostId: "7835dde8"'), 'KO 신고 폼 entry id 없음');
  assert.ok(!html.includes('KO_FORMS'));
  assert.ok(!HANGUL.test(html));
  // CTA 버튼 기본 href 는 JA viewform
  for (const id of ['cta-post', 'cta-submit', 'cta-submit2', 'cta-verify', 'cta-verify2', 'footer-report']) {
    const tag = anchorByAttr(html, `id="${id}"`);
    assert.ok(tag, id);
    assert.ok(tag.includes('href="https://docs.google.com/forms/'), `${id} href`);
    assert.ok(!tag.includes('href="#"'), `${id} href="#" 금지`);
  }
  assert.ok(!html.includes('data-ko-href'));
});

test('team-card.js: 팀 정보 제보 폼 링크가 JA 상수 하나다', () => {
  const js = read('assets/team-card.js');
  assert.ok(js.includes(URLS.ja.submissions));
  assert.ok(!js.includes(URLS.ko.submissions));
  assert.match(js, /var SUBMIT_FORM_URL = "/);
  assert.ok(!/var SUBMIT_FORM_URLS = \{/.test(js));
  assert.match(js, /report\.href = submitFormUrl\(\);/);
  assert.ok(!HANGUL.test(js));
});

test('미니앱에는 폼 URL이 직접 없다', () => {
  const mini = read('miniapp/idol-stay/index.html');
  assert.ok(!mini.includes('docs.google.com/forms'));
  assert.ok(!mini.includes('viewform'));
});

test('board.html JA 문구에 한글이 남아 있지 않다', () => {
  const html = read('board.html');
  const leaks = html.split('\n').filter((line) => HANGUL.test(line));
  assert.deepEqual(leaks, []);
});
