# -*- coding: utf-8 -*-
"""오시스테 — 서브페이지 상단 🏠 메인 버튼 + 왼쪽 위 로고 홈 링크 (2026-12-28).

- 모든 공개 서브페이지 23장: 우측 상단 KO/JA 버튼 바로 옆(같은 .hero-right 안)에 🏠 a.home-btn.
  href="idol-stay.html" · aria-label="홈으로" · data-aria-ko="홈으로" data-aria-ja="トップへ"
- 메인 idol-stay.html · 템플릿: 🏠 버튼 중복 없음(추가하지 않는다).
- 모든 페이지: 왼쪽 위 로고+제목(.hero-brand)을 <a class="hero-brand hero-home-link" href="idol-stay.html"> 로 감쌌다.
- assets/home-btn.css · assets/home-btn.js 를 모든 페이지가 로드하고, 생성기 템플릿에도 반영돼 있다.
- 토글용 상단 탭(hero-meta) 순서는 건드리지 않는다(별도 test_oshiste_nav_order.py 가 검증).
- 리다이렉트 전용 스텁(index.html · *-ja.html)은 헤더·KO/JA 버튼이 없는 이동 페이지라 대상이 아니다.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SUB_PAGES = (
    "ranking.html", "news.html", "rookies.html", "venues.html", "planner.html", "top.html",
    "anniversary.html", "free-live.html", "oshi-board.html", "board.html",
    # SEO 랜딩 10장
    "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html", "osaka-artist.html",
    "osaka-oshi.html", "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html",
    "amemura-beyond.html", "osaka-today.html",
    # 레거시
    "ads.html", "shop.html", "groupbuy.html", "legal.html",
)
MAIN_PAGES = ("idol-stay.html", "config/idol_stay_template.html")
ALL_PAGES = SUB_PAGES + MAIN_PAGES
LEGACY_PAGES = ("ads.html", "shop.html", "groupbuy.html", "legal.html")

HOME_BTN = ('<a class="home-btn" href="idol-stay.html" aria-label="홈으로" '
            'data-aria-ko="홈으로" data-aria-ja="トップへ">🏠</a>')
BRAND_OPEN_PREFIX = '<a class="hero-brand hero-home-link" href="idol-stay.html"'
CSS_TAG = '<link rel="stylesheet" href="assets/home-btn.css?v=20261228a">'
JS_TAG = '<script src="assets/home-btn.js?v=20261228a" defer></script>'


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


class HomeButtonMarkupTests(unittest.TestCase):
    def test_each_sub_page_has_one_home_button_next_to_lang_toggle(self):
        self.assertEqual(len(SUB_PAGES), 24)
        for name in SUB_PAGES:
            text = read(name)
            self.assertEqual(text.count('class="home-btn"'), 1, name)
            m = re.search(r'<div class="hero-right">(.*?)</div>', text, re.S)
            self.assertIsNotNone(m, name)
            block = m.group(1)
            self.assertIn(HOME_BTN, block, name)
            self.assertIn('<button id="lang-toggle"', block, name)
            self.assertLess(block.index('class="home-btn"'), block.index('id="lang-toggle"'), name)

    def test_home_button_attributes(self):
        for name in SUB_PAGES:
            text = read(name)
            self.assertIn('href="idol-stay.html" aria-label="홈으로" data-aria-ko="홈으로" '
                          'data-aria-ja="トップへ">🏠</a>', text, name)
            # aria-label 이 홈 버튼 자체에 있어야 한다(장식 이모지 링크가 이름 없는 링크가 되지 않게)
            m = re.search(r'<a class="home-btn"[^>]*>', text)
            self.assertIsNotNone(m, name)
            self.assertIn('aria-label="홈으로"', m.group(0), name)

    def test_main_page_has_no_duplicate_home_button(self):
        for name in MAIN_PAGES:
            text = read(name)
            self.assertNotIn('class="home-btn"', text, name)
            self.assertNotIn('id="home-btn"', text, name)

    def test_legacy_pages_wrap_lang_toggle_in_hero_right(self):
        for name in LEGACY_PAGES:
            text = read(name)
            self.assertIn(".hero-right { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }", text, name)
            self.assertRegex(text, r'<div class="hero-right">\s*' + re.escape(HOME_BTN)
                             + r'\s*<button id="lang-toggle"', name)

    def test_language_attributes_are_pure(self):
        hangul = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
        kana = re.compile(r"[\u3040-\u30ff]")
        for name in ALL_PAGES:
            text = read(name)
            for ko, ja in re.findall(r'data-aria-ko="([^"]*)" data-aria-ja="([^"]*)"', text):
                self.assertEqual(hangul.search(ja), None, (name, ja))
                if ko in ("홈으로", "오시스테 홈으로"):
                    self.assertEqual(kana.search(ko), None, (name, ko))


class LogoHomeLinkTests(unittest.TestCase):
    def test_every_page_wraps_logo_and_title_in_home_link(self):
        for name in ALL_PAGES:
            text = read(name)
            self.assertIn(BRAND_OPEN_PREFIX, text, name)
            self.assertNotIn('<div class="hero-brand">', text, name)
            m = re.search(r'<a class="hero-brand hero-home-link" href="idol-stay\.html"[^>]*>(.*?)</a>', text, re.S)
            self.assertIsNotNone(m, name)
            inner = m.group(1)
            self.assertIn('<img class="hero-logo"', inner, name)
            self.assertIn("<h1", inner, name)

    def test_logo_link_targets_main_with_language_aria(self):
        for name in ALL_PAGES:
            text = read(name)
            m = re.search(r'<a class="hero-brand hero-home-link"[^>]*>', text)
            tag = m.group(0)
            self.assertIn('href="idol-stay.html"', tag, name)
            self.assertIn('data-aria-ko="오시스테 홈으로"', tag, name)
            self.assertIn('data-aria-ja="推しステ トップへ"', tag, name)


class HomeButtonAssetTests(unittest.TestCase):
    def test_every_page_loads_home_button_css_and_js(self):
        for name in ALL_PAGES:
            head = head_of(read(name))
            self.assertIn(CSS_TAG, head, name)
            self.assertIn(JS_TAG, head, name)
            # lang-detect 가 head 첫 스크립트라는 규칙은 그대로
            first = head.find("<script src=")
            self.assertTrue(head[first:].startswith('<script src="assets/lang-detect.js?v=20261226"></script>'), name)

    def test_css_gives_touchable_circular_button(self):
        css = read("assets/home-btn.css")
        self.assertIn(".home-btn {", css)
        block = css.split(".home-btn {", 1)[1].split("}", 1)[0]
        width = int(re.search(r"min-width:\s*(\d+)px", block).group(1))
        height = int(re.search(r"min-height:\s*(\d+)px", block).group(1))
        self.assertGreaterEqual(width, 40)
        self.assertGreaterEqual(height, 40)
        self.assertIn("border-radius: 999px", block)
        self.assertIn("a.hero-home-link", css)

    def test_js_keeps_language_on_home_href(self):
        js = read("assets/home-btn.js")
        self.assertIn('var HOME = "idol-stay.html"', js)
        self.assertIn('HOME + "?lang=ja"', js)
        self.assertIn("a.home-btn, a.hero-home-link", js)
        self.assertIn("MutationObserver", js)

    def test_generators_keep_home_button_on_rebuild(self):
        for rel in ("scripts/oshiste_landing.py", "scripts/oshiste_rookies.py"):
            src = read(rel)
            self.assertIn("hero-brand hero-home-link", src, rel)
            self.assertIn("idol-stay.html", src, rel)
            self.assertIn("home-btn", src, rel)
            self.assertIn("assets/home-btn.css?v=20261228a", src, rel)
            self.assertIn("assets/home-btn.js?v=20261228a", src, rel)


class RankingNoteWrapTests(unittest.TestCase):
    def test_ranking_css_keeps_japanese_note_from_orphan_line(self):
        css = read("assets/ranking.css")
        self.assertIn('html[data-lang="ja"] .note {', css)
        block = css.split('html[data-lang="ja"] .note {', 1)[1].split("}", 1)[0]
        self.assertIn("text-wrap: pretty", block)
        self.assertIn("text-wrap: balance", block)


if __name__ == "__main__":
    unittest.main()
