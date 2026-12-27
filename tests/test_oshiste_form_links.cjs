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

test('shop.html: 사전주문·통판 폼 버튼이 KO/JA 각각의 viewform으로 전환된다', () => {
  const html = read('shop.html');
  const pickup = anchorByAttr(html, 'data-ko-href');
  const anchors = html.match(/<a\b[^>]*data-ko-href="[^"]+"[^>]*>/g) || [];
  assert.equal(anchors.length, 2, '폼 버튼 2개에 data-ko-href가 있어야 한다');
  assert.ok(pickup && pickup.includes(URLS.ko.orders));
  assert.ok(anchors[0].includes(`data-ja-href="${URLS.ja.orders}"`));
  assert.ok(anchors[0].includes(`href="${URLS.ko.orders}"`), '기본(KO) href');
  assert.ok(anchors[1].includes(`data-ko-href="${URLS.ko.orders_tomohan}"`));
  assert.ok(anchors[1].includes(`data-ja-href="${URLS.ja.orders_tomohan}"`));
  // applyLang 이 언어에 맞춰 href 를 바꾼다
  assert.match(html, /data-ko-href/);
  assert.match(html, /data-ja-href/);
  assert.match(html, /el\.setAttribute\("href", href\)/);
  assert.ok(!html.includes('data-ko-href="' + URLS.ja.orders + '"'));
});

test('groupbuy.html: 공동구매 등록 폼 버튼이 KO/JA 각각의 viewform으로 전환된다', () => {
  const html = read('groupbuy.html');
  const anchors = html.match(/<a\b[^>]*data-ko-href="[^"]+"[^>]*>/g) || [];
  assert.equal(anchors.length, 1);
  assert.ok(anchors[0].includes(`data-ko-href="${URLS.ko.groupbuys}"`));
  assert.ok(anchors[0].includes(`data-ja-href="${URLS.ja.groupbuys}"`));
  assert.ok(anchors[0].includes(`href="${URLS.ko.groupbuys}"`));
  assert.match(html, /el\.setAttribute\("href", href\)/);
  // KO 모드 배지도 한국어("공식")
  assert.ok(html.includes('badge: "공식"'));
  assert.ok(html.includes('esc(t("badge"))'));
});

test('board.html: KO/JA 폼 링크 4종이 언어에 따라 바뀐다', () => {
  const html = read('board.html');
  for (const key of ['posts', 'submissions', 'verifications', 'reports']) {
    assert.ok(html.includes(URLS.ja[key]), `JA ${key}`);
    assert.ok(html.includes(URLS.ko[key]), `KO ${key}`);
  }
  assert.match(html, /function activeForms\(\)/);
  assert.match(html, /f\.postKo \|\| KO_FORMS\.post/);
  assert.match(html, /f\.submissionKo \|\| KO_FORMS\.submission/);
  assert.match(html, /f\.verifyKo \|\| KO_FORMS\.verify/);
  assert.match(html, /f\.reportKo \|\| KO_FORMS\.report/);
  assert.match(html, /reportEntryPostIdKo/);
  assert.ok(html.includes('reportEntryPostId: "7835dde8"'), 'KO 신고 폼 prefill entry id');
  assert.ok(html.includes('reportEntryPostId: "283328137"'), 'JA 신고 폼 prefill entry id');
  assert.match(html, /state\.lang === "ja"/);
  // CTA 버튼 기본 href 는 KO(문서 기본 언어 lang="ko")
  for (const id of ['cta-post', 'cta-submit', 'cta-submit2', 'cta-verify', 'cta-verify2', 'footer-report']) {
    const tag = anchorByAttr(html, `id="${id}"`);
    assert.ok(tag, id);
    assert.ok(tag.includes('href="https://docs.google.com/forms/'), `${id} 기본 href`);
    assert.ok(!tag.includes('href="#"'), `${id} href="#" 금지`);
  }
  // 신고 버튼도 언어별 report URL·entry id 를 쓴다
  assert.match(html, /var rid = activeForms\(\)\.reportEntryPostId/);
  assert.match(html, /var reportUrl = activeForms\(\)\.report/);
});

test('team-card.js: 팀 정보 제보 폼 링크가 데이터 언어(data-lang)를 따른다', () => {
  const js = read('assets/team-card.js');
  assert.ok(js.includes(URLS.ja.submissions));
  assert.ok(js.includes(URLS.ko.submissions));
  assert.match(js, /var SUBMIT_FORM_URLS = \{/);
  assert.match(js, /return SUBMIT_FORM_URLS\[getLang\(\)\] \|\| SUBMIT_FORM_URLS\.ja;/);
  assert.match(js, /report\.href = submitFormUrl\(\);/);
  assert.ok(!/var SUBMIT_FORM_URL =\n/.test(js), '단일 JA 상수는 제거되어야 한다');
});

test('ads.html: 3개 구좌 버튼이 해당 구좌가 선택된 KO/JA 폼(prefill)으로 연결된다', () => {
  const html = read('ads.html');
  const koBase = 'https://docs.google.com/forms/d/e/1FAIpQLSdGtL8ygegDSsr1xwbmWayYZyX8_xrcFuCCZ22KRJLIr_nFOg/viewform?usp=pp_url&amp;entry.2036727436=';
  const jaBase = 'https://docs.google.com/forms/d/e/1FAIpQLScQg6CZzr4uX1-O8iRJSnPmXW6f1Q9UXRPV3ykwgPyiqbmo9g/viewform?usp=pp_url&amp;entry.2058343806=';
  const anchors = html.match(/<a class="btn primary" href="https:\/\/docs\.google\.com\/forms[^>]*>/g) || [];
  assert.equal(anchors.length, 3, '구좌 카드 버튼 3개');
  const want = [
    ['%EC%83%81%EB%8B%A8%20%EB%9D%A0%EB%B0%B0%EB%84%88',
     '%E3%83%98%E3%83%83%E3%83%80%E3%83%BC%E5%B8%AF%E3%83%90%E3%83%8A%E3%83%BC%EF%BC%88%E6%9C%80%E4%B8%8A%E9%83%A8%EF%BC%89'],
    ['%EA%B3%B5%EC%97%B0%20%EB%AA%A9%EB%A1%9D%20%EC%9D%B8%EB%9D%BC%EC%9D%B8%20%EB%B0%B0%EB%84%88',
     '%E5%85%AC%E6%BC%94%E4%B8%80%E8%A6%A7%E3%82%A4%E3%83%B3%E3%83%A9%E3%82%A4%E3%83%B3%E3%83%90%E3%83%8A%E3%83%BC'],
    ['%EC%9D%B4%EB%B2%A4%ED%8A%B8%C2%B7%EC%8B%A0%EA%B3%A1%20PR',
     '%E3%82%A4%E3%83%99%E3%83%B3%E3%83%88%E3%83%BB%E6%96%B0%E6%9B%B2PR'],
  ];
  anchors.forEach((tag, i) => {
    assert.ok(tag.includes(`href="${koBase}${want[i][0]}"`), `KO href ${i + 1}`);
    assert.ok(tag.includes(`data-ko-href="${koBase}${want[i][0]}"`), `data-ko-href ${i + 1}`);
    assert.ok(tag.includes(`data-ja-href="${jaBase}${want[i][1]}"`), `data-ja-href ${i + 1}`);
    assert.ok(tag.includes('target="_blank"'), `new tab ${i + 1}`);
  });
  // 하단 공통 CTA는 구좌 지정 없는 기본 폼 그대로
  const cta = anchorByAttr(html, 'id="ads-form-link"');
  assert.ok(cta && !cta.includes('entry.'));
});

test('미니앱에는 폼 URL이 직접 없다', () => {
  const mini = read('miniapp/idol-stay/index.html');
  assert.ok(!mini.includes('docs.google.com/forms'));
  assert.ok(!mini.includes('viewform'));
});

test('board.html JA 문구에 한글이 남아 있지 않다', () => {
  const html = read('board.html');
  const start = html.indexOf('\n      ja: {');
  const end = html.indexOf('\n    };\n\n    function t(key)', start);
  assert.ok(start > 0 && end > start);
  const jaBlock = html.slice(start, end);
  const leaks = jaBlock.split('\n').filter((line) => HANGUL.test(line));
  assert.deepEqual(leaks, []);
  const script = html.slice(end);
  // 화면에 찍히는 하드코딩 한국어(제보: / 확인 게시물)는 i18n 키로 분리
  assert.ok(!script.includes('"제보: "'));
  assert.ok(!script.includes('"확인 게시물 ↗"'));
});
