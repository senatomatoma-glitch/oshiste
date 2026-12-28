"""Offline checks for Oshiste `🎉 오시 기념일 캘린더` (anniversary.html).

- head meta / PWA / design tokens (same Oshiste design system)
- KO/JA static pair purity (data-ko / data-ja, placeholder, alt, aria)
- KO/JA dynamic STR blocks in assets/anniversary.js
- data/idol_anniversaries.json schema, counts, dates, language purity
- cross-navigation links (all public pages ↔ anniversary.html)
- no forbidden references (miniapp/, sena-office)

No network, no browser. Standard library only.
"""
import collections
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

BASE = "https://oshiste.com/"
OG_URL = BASE + "assets/og-image.png"
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

PUBLIC_PAGES = ("idol-stay.html", "planner.html", "venues.html", "top.html", "board.html",
                "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html",
                "ads.html", "legal.html",
                # SEO 키워드 랜딩 — 장르(1순위) → 지역(2순위) → 오늘/주말 (sitemap 순서와 동일)
                "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html",
                "osaka-artist.html", "osaka-oshi.html",
                "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html", "amemura-beyond.html",
                "osaka-today.html")


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


class AnniversaryPageTests(unittest.TestCase):
    def setUp(self):
        self.html = read("anniversary.html")
        self.head = head_of(self.html)
        self.body = self.html.split("</head>", 1)[1]
        self.js = read("assets/anniversary.js")
        self.css = read("assets/anniversary.css")

    def test_head_meta_pwa_and_canonical(self):
        head = self.head
        self.assertIn('<meta name="robots" content="index,follow">', head)
        self.assertIn('<link rel="canonical" href="%sanniversary.html">' % BASE, head)
        self.assertIn('<meta property="og:type" content="website">', head)
        self.assertIn('<meta property="og:url" content="%sanniversary.html">' % BASE, head)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', head)
        self.assertIn('<meta property="og:image" content="%s">' % OG_URL, head)
        self.assertIn('<meta name="twitter:image" content="%s">' % OG_URL, head)
        self.assertIn('<meta name="theme-color" content="#F2789B">', head)
        self.assertIn('<link rel="manifest" href="manifest.webmanifest">', head)
        self.assertIn('<link rel="apple-touch-icon" sizes="180x180" '
                      'href="assets/icons/apple-touch-icon.png">', head)
        desc = re.search(r'<meta name="description" content="([^"]+)">', head)
        self.assertIsNotNone(desc)
        self.assertGreaterEqual(len(desc.group(1)), 40)
        self.assertLessEqual(len(desc.group(1)), 160)
        self.assertIn("<title>", head)

    def test_oshite_design_tokens_and_assets(self):
        self.assertIn('src="assets/oshiste-mark.png"', self.body)
        self.assertIn('id="lang-toggle"', self.body)
        self.assertIn('href="assets/anniversary.css?v=', self.head)
        self.assertIn('src="assets/anniversary.js', self.body)
        for color in ("#FFFDFB", "#F2789B", "#A8E6CF"):
            self.assertIn(color, self.css)
        for font in ("Hiragino Maru Gothic ProN", "ヒラギノ丸ゴ ProN"):
            self.assertIn(font, self.css)
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertEqual(idol.public_safety_violations(self.js), [])
        self.assertEqual(idol.public_safety_violations(self.css), [])
        blob = self.html + self.js + self.css
        self.assertNotIn("sena-office", blob)
        self.assertNotIn("miniapp/", blob)

    def test_required_ui_regions_and_features(self):
        for needle in ('id="upcoming-list"', 'id="month-tabs"', 'id="month-calendar"',
                       'id="month-list"', 'id="mine-list"', 'id="anniv-form"',
                       'id="add-toggle"', 'id="f-team"', 'id="f-kind"', 'id="f-month"',
                       'id="f-day"', 'id="today-label"', 'id="loading"', 'id="load-error"'):
            self.assertIn(needle, self.body, needle)
        # 자동 계산 + 저장 + 공동구매 연결
        self.assertIn("data/idol_anniversaries.json", self.js)
        self.assertIn('STORAGE_KEY = "anniv:v1"', self.js)
        self.assertIn("groupbuy.html", self.js)
        self.assertIn('href="groupbuy.html"', self.body)
        # D-DAY / D-N 배지 문자열
        self.assertIn('dday: "D-DAY"', self.js)
        self.assertIn('ddayN: function (n) { return "D-" + n; }', self.js)

    def test_static_ko_ja_pairs_are_language_pure(self):
        def check(attr_ko, attr_ja, label):
            ko = re.findall(attr_ko + r'="([^"]*)"', self.body)
            ja = re.findall(attr_ja + r'="([^"]*)"', self.body)
            self.assertEqual(len(ko), len(ja), label)
            self.assertGreater(len(ko), 0, label)
            for value in ko:
                self.assertIsNone(JA.search(value), (label, value))
            for value in ja:
                self.assertIsNone(HANGUL.search(value), (label, value))
            return len(ko)

        self.assertGreaterEqual(check("data-ko", "data-ja", "text"), 40)
        self.assertEqual(check("data-ko-placeholder", "data-ja-placeholder", "placeholder"), 2)
        self.assertEqual(check("data-ko-alt", "data-ja-alt", "alt"), 1)
        # 2026-12-28: 상단 🏠 홈 버튼 + 왼쪽 위 로고 홈 링크가 늘어 2 → 4
        self.assertEqual(check("data-aria-ko", "data-aria-ja", "aria"), 4)

    def test_js_str_blocks_are_language_pure(self):
        m = re.search(r"var STR = \{\s*ko: \{(.*?)\n    \},\s*\n    ja: \{(.*?)\n    \}\s*\n  \};",
                      self.js, re.S)
        self.assertIsNotNone(m, "STR ko/ja blocks not found")
        ko_block, ja_block = m.group(1), m.group(2)
        literal = re.compile(r'"((?:[^"\\]|\\.)*)"')
        for value in literal.findall(ko_block):
            self.assertIsNone(JA.search(value), "JS STR.ko has JP: %r" % value)
        for value in literal.findall(ja_block):
            self.assertIsNone(HANGUL.search(value), "JS STR.ja has KR: %r" % value)
        # language preference keys follow the other pages
        self.assertIn('LANG_PREF = "pref:lang"', self.js)
        self.assertIn('LANG_ALT = "oshiste_lang"', self.js)

    def test_footer_links_to_every_public_page_and_legal(self):
        footer = self.body.split('class="footer-card"', 1)[1]
        for name in PUBLIC_PAGES:
            if name == "anniversary.html":
                continue
            self.assertIn('href="%s"' % name, footer, name)
        for anchor in ("terms", "privacy", "tokushoho"):
            self.assertIn('href="legal.html#%s"' % anchor, self.body)


class AnniversaryCrossNavigationTests(unittest.TestCase):
    def test_every_public_page_links_to_anniversary(self):
        for name in PUBLIC_PAGES + ("config/idol_stay_template.html",):
            if name == "anniversary.html":
                continue
            self.assertIn('href="anniversary.html"', read(name), name)

    def test_idol_stay_template_hero_and_footer_labels(self):
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            html = read(name)
            self.assertIn('<a class="hero-board" href="anniversary.html" '
                          'data-ko="🎉 기념일" data-ja="🎉 記念日">🎉 기념일</a>', html, name)
            self.assertIn('<a class="btn-prompt secondary" href="anniversary.html" '
                          'data-ko="🎉 기념일" data-ja="🎉 記念日">🎉 기념일</a>', html, name)

    def test_groupbuy_nav_and_footer_links(self):
        html = read("groupbuy.html")
        self.assertIn('<a class="nav-btn" href="anniversary.html" '
                      'data-ko="🎉 기념일" data-ja="🎉 記念日">🎉 기념일</a>', html)
        self.assertIn('<a href="anniversary.html" data-ko="🎉 기념일" data-ja="🎉 記念日">'
                      '🎉 기념일</a>', html)

    def test_board_i18n_key_for_anniversary(self):
        board = read("board.html")
        self.assertIn('data-i18n="navAnniversary"', board)
        self.assertIn('navAnniversary: "🎉 기념일 →"', board)
        self.assertIn('navAnniversary: "🎉 記念日 →"', board)

    def test_robots_allows_anniversary(self):
        robots = read("robots.txt")
        self.assertIn("Allow: /anniversary.html", robots)


class AnniversaryDataTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(read("data/idol_anniversaries.json"))
        self.items = self.doc.get("anniversaries") or []

    def test_schema_counts_and_kinds(self):
        doc = self.doc
        self.assertEqual(doc.get("schema"), 1)
        self.assertEqual(doc.get("count"), len(self.items))
        self.assertEqual(len(self.items), 71)
        self.assertEqual(len({it["teamKey"] for it in self.items}), 62)
        kinds = collections.Counter(it["kind"] for it in self.items)
        self.assertEqual(kinds, {"debut": 47, "formation": 24})
        self.assertTrue(all(isinstance(it["year"], int) for it in self.items))

    def test_record_fields_ranges_and_source_urls(self):
        want = {"id", "teamKey", "teamKo", "teamJa", "kind", "month", "day", "year",
                "titleKo", "titleJa", "sourceUrl"}
        ids = set()
        for it in self.items:
            self.assertEqual(set(it.keys()), want, it.get("id"))
            self.assertNotIn(it["id"], ids)
            ids.add(it["id"])
            self.assertIn(it["kind"], {"debut", "formation", "birthday", "anniversary"})
            self.assertIn(it["month"], range(1, 13), it["id"])
            # 2/29 같은 실존 날짜만 허용 (윤년 기준 달력)
            datetime.date(2024, it["month"], it["day"])
            self.assertTrue(it["teamKey"].strip(), it["id"])
            self.assertRegex(it["sourceUrl"], r"^https://")

    def test_month_distribution(self):
        monthly = [sum(1 for it in self.items if it["month"] == m) for m in range(1, 13)]
        self.assertEqual(monthly, [4, 3, 7, 8, 8, 9, 4, 3, 7, 6, 8, 4])
        self.assertEqual(sum(monthly), 71)

    def test_data_language_purity(self):
        for it in self.items:
            self.assertIsNone(JA.search(it["teamKo"]), (it["id"], it["teamKo"]))
            self.assertIsNone(JA.search(it["titleKo"]), (it["id"], it["titleKo"]))
            self.assertIsNone(HANGUL.search(it["teamJa"]), (it["id"], it["teamJa"]))
            self.assertIsNone(HANGUL.search(it["titleJa"]), (it["id"], it["titleJa"]))
        self.assertIsNone(JA.search(self.doc.get("sourceNoteKo", "")))
        self.assertIsNone(HANGUL.search(self.doc.get("sourceNoteJa", "")))


if __name__ == "__main__":
    unittest.main()
