// idol-stay.html + 지연 로딩 카드 청크(data/idol_stay_events_chunk_XX.json) 합치기 (테스트 전용).
// ① 경량화(2026-12-27) 이후 idol-stay.html 에는 첫 화면 카드 40장만 인라인이고, 나머지 카드 HTML 은
// 청크 JSON 에 들어 있다. 카드 전체를 보던 기존 테스트는 fullPageHtml() 로 이어 붙인 문자열을 읽는다.
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');

function pageHtml() {
  return fs.readFileSync(path.join(ROOT, 'idol-stay.html'), 'utf8');
}

function chunkDocs() {
  const dir = path.join(ROOT, 'data');
  return fs.readdirSync(dir)
    .filter((f) => /^idol_stay_events_chunk_\d+\.json$/.test(f))
    .sort()
    .map((f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')));
}

function fullPageHtml() {
  const parts = [];
  chunkDocs().forEach((doc) => { (doc.html || []).forEach((h) => parts.push(h)); });
  return pageHtml() + '\n' + parts.join('\n');
}

module.exports = { pageHtml, chunkDocs, fullPageHtml };
