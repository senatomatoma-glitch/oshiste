# -*- coding: utf-8 -*-
"""2027-01-02 T-380 잔여 — 5개 페이지(venues·anniversary·board·ads·shop) 모바일 44px 터치 보완 가드.

Chromium 390×844 실측(Playwright)에서 44px 미만이던 터치 타깃을 페이지별 모바일(≤899.98px) 규칙으로 보완했다.
공통 CSS(landing.css 등)는 건드리지 않는다(다른 페이지의 컴팩트 규칙·기존 테스트 유지).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def tail_block(text, marker="T-380 — 모바일"):
    i = text.index(marker)
    j = text.index("@media (max-width: 899.98px)", i)
    # take the block until matching closing brace of the media query
    depth = 0
    start = text.index("{", j)
    for k in range(start, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[start:k + 1]
    raise AssertionError("unterminated block")


class T380Touch44Tests(unittest.TestCase):
    def test_venues_and_anniversary_css_have_mobile_44px_block(self):
        venues = tail_block(read("assets/venues.css"))
        for sel in (".hero-meta .hero-board", ".chip", ".venue-link", ".btn-prompt.secondary",
                    ".hero-right .home-btn", ".lang-btn", ".hero-brand.hero-home-link", ".footer-legal a"):
            self.assertIn(sel, venues, sel)
        self.assertRegex(venues, r"\.venue-link[^{]*\{[^}]*min-height:\s*44px")
        self.assertRegex(venues, r"\.chip\s*\{[^}]*min-height:\s*44px")
        self.assertIn(".stay-airbnb", read("assets/venues.css"))

        anniv = tail_block(read("assets/anniversary.css"))
        for sel in (".month-tab", ".btn-add", ".btn-gb", ".btn-mini", ".btn-prompt.secondary",
                    ".link-src", ".link-perf", ".footer-legal a"):
            self.assertIn(sel, anniv, sel)
        self.assertRegex(anniv, r"\.link-src,\s*\.link-perf\s*\{[^}]*min-height:\s*44px")

    def test_board_ads_shop_inline_css_have_mobile_44px_block(self):
        board = tail_block(read("board.html"))
        for sel in (".hero-meta .hero-board", ".chip", ".link-chip", ".tab-btn", ".search-clear",
                    ".lang-btn", ".hero-right .home-btn"):
            self.assertIn(sel, board, sel)
        for name in ("ads.html", "shop.html"):
            t = tail_block(read(name))
            for sel in (".nav > .nav-btn", ".lang-btn", ".hero-right .home-btn", ".foot a"):
                self.assertIn(sel, t, (name, sel))
            self.assertRegex(t, r"\.foot a\s*\{[^}]*min-height:\s*44px")

    def test_shared_landing_css_untouched_by_44px_override(self):
        # 공통 landing.css 의 컴팩트 규칙(루키즈 테스트가 고정)을 덮지 않는다
        landing = read("assets/landing.css")
        self.assertNotIn("T-380 — 모바일", landing)
        self.assertIn(".btn-prompt.secondary", landing)

    def test_doc_records_measurement(self):
        doc = read("docs/mobile-ux-rules.md")
        self.assertIn("T-380", doc)
        self.assertIn("390×844", doc)
        for name in ("venues.html", "anniversary.html", "board.html", "ads.html", "shop.html"):
            self.assertIn(name, doc)


if __name__ == "__main__":
    unittest.main()
