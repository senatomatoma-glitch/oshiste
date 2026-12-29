"""오시스테 공연 카드 공유 버튼(☆ 옆 ↗) · 작은 공유 시트 · ?event=<id> 딥링크 회귀 검증.

- 카드 오른쪽 위 ☆ 바로 옆에 공유 버튼(↗ SVG · KO/JA aria-label · data-share=<eventId>)
- 작은 공유 시트: 공유하기(navigator.share) / 링크 복사(토스트) / X 공유(x.com/intent · #오시스테·#推しステ)
- ?event=<id> 딥링크: 지연 로딩 청크 카드도 스크롤 + 부드러운 하이라이트(청크 채운 뒤 sync → scroll 순서)

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

try:  # idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML
    from _oshiste_page import full_idol_stay_html as _full_page
    from _oshiste_page import idol_stay_page as _page_only
    from _oshiste_page import card_chunk_docs as _chunk_docs
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html as _full_page
    from tests._oshiste_page import idol_stay_page as _page_only
    from tests._oshiste_page import card_chunk_docs as _chunk_docs

WRAP_OPEN = re.compile(r'<article class="ticket[^"]*"[^>]*data-id="([^"]+)"[^>]*>')
SHARE_BTN = re.compile(r'<button class="share-btn"[^>]*>')
STAR_BTN = re.compile(r'<button class="star-btn"[^>]*>')


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class CardShareButtonTests(unittest.TestCase):
    def setUp(self):
        self.page = _full_page()
        self.tpl = read("config/idol_stay_template.html")
        self.page_only = _page_only()

    def test_every_card_has_share_button_next_to_star(self):
        cards = WRAP_OPEN.findall(self.page)
        self.assertGreater(len(cards), 100)
        self.assertEqual(self.page.count('class="share-btn"'), len(cards))
        self.assertEqual(self.page.count('class="card-tools"'), len(cards))
        # ☆ 바로 옆(왼쪽)에 공유 버튼 — card-tools 안 순서: share-btn → star-btn
        pairs = re.findall(
            r'<div class="card-tools"><button class="share-btn"[^>]*>.*?</button><button class="star-btn"[^>]*>',
            self.page)
        self.assertEqual(len(pairs), len(cards))
        # 인라인 40장 + 지연 로딩 청크 카드 모두
        chunks = _chunk_docs()
        self.assertGreater(len(chunks), 0)
        self.assertEqual(self.page_only.count('class="share-btn"'), 40)
        chunk_cards = sum(len(d.get("html") or []) for d in chunks)
        chunk_btns = sum(h.count('class="share-btn"') for d in chunks for h in (d.get("html") or []))
        self.assertEqual(chunk_btns, chunk_cards)

    def test_share_button_has_event_id_and_ko_ja_aria(self):
        cards = WRAP_OPEN.findall(self.page)
        btns = re.findall(r'<button class="share-btn"[^>]*>', self.page)
        self.assertEqual(len(btns), len(cards))
        for eid, tag in zip(cards, btns):
            self.assertIn('data-share="%s"' % eid, tag)
            self.assertIn('type="button"', tag)
            self.assertIn('data-aria-ko="공연 공유하기"', tag)
            self.assertIn('data-aria-ja="公演をシェア"', tag)
            self.assertIn('aria-label="공연 공유하기"', tag)
            # data-ko/data-ja 를 붙이면 applyLang 의 textContent 치환이 SVG 아이콘을 지운다
            self.assertNotIn('data-ko=', tag)
            self.assertNotIn('data-ja=', tag)
        # 공유 버튼 안에 SVG 아이콘
        self.assertEqual(self.page.count('class="share-btn"'), self.page.count('class="share-btn" type="button" data-share="'))
        self.assertIn('<path d="M12 15V3"></path>', self.page)

    def test_template_has_share_sheet_and_js(self):
        for needle in ('id="share-sheet"', 'id="share-scrim"', 'id="share-close"', 'id="share-copy"',
                       'id="share-native"', 'id="share-x"', 'id="share-toast"',
                       'function buildCardShare(card)', 'function openShareSheet(card)',
                       'function closeShareSheet()', 'function copyShareLink(text)',
                       'function nativeShareCard(data)', 'function shareEventUrl(id, lang)'):
            self.assertIn(needle, self.tpl, needle)
        for needle in ('id="share-sheet"', 'id="share-copy"', 'function buildCardShare(card)'):
            self.assertIn(needle, self.page_only, needle)
        # 모바일 공유 시트 + 링크 복사 토스트 문구
        for needle in ('"링크 복사됐어!"', '"リンクをコピーしました"', 'navigator.share', 'AbortError',
                       'https://x.com/intent/tweet?text=', '"#오시스테"', '"#推しステ"'):
            self.assertIn(needle, self.tpl, needle)
        # 공유 아이콘 버튼·시트 CSS
        for needle in ('.share-btn {', '.card-tools {', '.share-sheet {', '.share-toast {', '.share-action {'):
            self.assertIn(needle, self.tpl, needle)
        self.assertIn('.share-btn { width: 44px; height: 44px;', self.tpl)

    def test_template_url_rules_ko_ja(self):
        tpl = self.tpl
        self.assertIn('"https://oshiste.com/" + (lang === "ja" ? "idol-stay-ja.html?event=" : "idol-stay.html?event=")', tpl)
        self.assertIn('const url = shareEventUrl(id, lang);', tpl)

    def test_deeplink_highlight_and_chunk_scroll_order(self):
        tpl = self.tpl
        # 부드러운 하이라이트 애니메이션 + 접근성
        self.assertIn('.ticket.pinned-focus { border-color: var(--pink);', tpl)
        self.assertIn('animation: pinnedGlow 1.7s ease-out 1;', tpl)
        self.assertIn('@keyframes pinnedGlow', tpl)
        self.assertIn('prefers-reduced-motion: reduce', tpl)
        # 청크로 채운 뒤(숨김 해제 후)에 스크롤 — onChunkInflated 안에서 syncFavsAndFilter 다음에 scrollToPinnedEvent
        m = re.search(r'function onChunkInflated\(ci\) \{([\s\S]*?)\n    \}', tpl)
        self.assertIsNotNone(m)
        body = m.group(1)
        self.assertIn('syncFavsAndFilter();', body)
        self.assertLess(body.index('syncFavsAndFilter();'), body.index('scrollToPinnedEvent();'))
        # 부드러운 스크롤 + pinned-focus 클래스
        self.assertIn('behavior: "smooth", block: "center"', tpl)
        self.assertIn('hit.classList.add("pinned-focus")', tpl)


class StubActionsOneRowTests(unittest.TestCase):
    """하단 버튼 3개(캘린더 · 상세/닫기 · Airbnb) 1줄 정렬 — 중복 𝕏 공유 제거 뒤."""

    def setUp(self):
        self.tpl = read("config/idol_stay_template.html")
        self.page = _full_page()

    def test_css_forces_three_button_row_to_single_line(self):
        for needle in (
            ".stub-actions.row-3 { flex-wrap: nowrap; }",
            ".stub-actions.row-3 .btn-airbnb { flex: 1 1 0; min-width: 0; overflow: hidden; }",
            ".stub-actions.row-3 { gap: 5px; }",
            ".stub-actions.row-3 .btn-ics, .stub-actions.row-3 .btn-detail { padding: 0 8px; }",
            ".stub-actions.row-3 .btn-airbnb { padding: 0 6px; }",
        ):
            self.assertIn(needle, self.tpl, needle)
        # 중복 하단 𝕏 공유 버튼의 CSS 는 남기지 않는다
        self.assertNotIn(".btn-x-share", self.tpl)

    def test_every_stub_actions_row_is_clean_and_three_button_rows_are_marked(self):
        rows = re.findall(r'<div class="stub-actions( row-3)?">(.*?)</div>', self.page, re.S)
        self.assertGreater(len(rows), 100)
        marked = 0
        for cls, inner in rows:
            kids = re.findall(r'<(?:button|a|span) class="btn-', inner)
            self.assertNotIn("btn-x-share", inner)
            self.assertIn("btn-ics", inner)
            self.assertIn("btn-detail", inner)
            if len(kids) == 3:
                marked += 1
                self.assertEqual(cls, " row-3", inner[:160])
            else:
                self.assertEqual(cls, "", inner[:160])
        # 기본 카드(3버튼)가 다수다 — 전부 row-3 로 묶여 한 줄 고정
        self.assertGreater(marked, len(rows) // 2)

    def test_generated_chunk_cards_also_carry_row_3(self):
        chunk_html = "".join(h for d in _chunk_docs() for h in (d.get("html") or []))
        self.assertIn('class="stub-actions row-3"', chunk_html)
        self.assertNotIn("btn-x-share", chunk_html)


class ServerShareHelperTests(unittest.TestCase):
    def test_share_button_html_escapes_id(self):
        html = idol.share_button_html('ev-1"><script>')
        self.assertIn('data-share="ev-1&quot;&gt;&lt;script&gt;"', html)
        self.assertNotIn("<script>", html)


if __name__ == "__main__":
    unittest.main()
