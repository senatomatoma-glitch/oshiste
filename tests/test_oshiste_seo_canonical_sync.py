"""오시스테 — 2026-12-28 GSC 중복 canonical·사이트맵 경고 정리 회귀 테스트.

Search Console '중복 페이지, Google에서 사용자와 다른 표준을 선택함' + 사이트맵 경고 0→4건 대응.
- 홈은 Google 이 선택한 루트 URL(https://oshiste.com/) 하나로 통일:
  index.html·idol-stay.html 둘 다 canonical = 루트, 사이트맵에는 루트만 등록(idol-stay.html 중복 제거).
- ‑ja.html(일본어 OGP 진입 스텁)은 JS 리다이렉트 스텁이라 색인 대상이 아니다:
  사이트맵에서 빼고, hreflang 대체에서 빼고, canonical 은 도착 KO 페이지로 모은다(og:url 은 자기 URL 유지 — X 카드).
- 사이트맵 URL 은 중복이 없고, 각 URL 의 canonical 과 일치한다.
- 루트 사이트맵 URL 의 lastmod 는 data/idol_availability.json(generatedAt) 를 따라간다.

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import datetime
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_sitemap as sitemap  # noqa: E402

BASE = "https://oshiste.com/"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "xhtml": "http://www.w3.org/1999/xhtml"}

# ‑ja.html 스텁 → 도착 KO 페이지의 canonical URL (2026-12-28 정리)
JA_STUB_CANONICAL = {
    "idol-stay-ja.html": BASE,
    "index-ja.html": BASE,
    "osaka-today-ja.html": BASE + "osaka-today.html",
    "rookies-ja.html": BASE + "rookies.html",
    "venues-ja.html": BASE + "venues.html",
    "ranking-ja.html": BASE + "ranking.html",
    "free-live-ja.html": BASE + "free-live.html",
}


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def sitemap_entries():
    root = ET.fromstring(read("sitemap.xml"))
    out = []
    for u in root.findall("sm:url", NS):
        loc = u.findtext("sm:loc", namespaces=NS)
        links = {l.get("hreflang"): l.get("href") for l in u.findall("xhtml:link", NS)}
        out.append((loc, links))
    return out


def loc_to_file(loc: str) -> str:
    if loc == BASE:
        return "index.html"
    return loc[len(BASE):]


class SitemapCanonicalSyncTests(unittest.TestCase):
    def test_sitemap_has_no_duplicates_no_stubs_and_canonical_matches(self):
        entries = sitemap_entries()
        locs = [loc for loc, _links in entries]
        self.assertEqual(len(locs), len(set(locs)), "중복 URL 0건")
        for loc in locs:
            self.assertFalse(loc.endswith("-ja.html"), "리다이렉트 스텁이 사이트맵에 남음: " + loc)
        for loc, links in entries:
            name = loc_to_file(loc)
            self.assertTrue((ROOT / name).exists(), name)
            head = head_of(read(name))
            self.assertIn('<link rel="canonical" href="%s">' % loc, head, name)
            for hreflang, href in links.items():
                self.assertNotIn("-ja.html", href, (loc, hreflang))
                self.assertEqual(href, loc, (loc, hreflang))  # 자기 참조 hreflang 만
        # 홈은 루트 하나만 — idol-stay.html 은 사이트맵 중복으로 다시 들어오지 않는다
        self.assertIn(BASE, locs)
        self.assertNotIn(BASE + "idol-stay.html", locs)

    def test_home_canonical_is_root_on_both_entry_and_body_page(self):
        for name in ("index.html", "idol-stay.html"):
            head = head_of(read(name))
            self.assertIn('<link rel="canonical" href="%s">' % BASE, head, name)
            self.assertNotIn('<link rel="canonical" href="%sidol-stay.html">' % BASE, head, name)
        # og:url 은 idol-stay.html 그대로 유지(공유 카드 경로)
        self.assertIn('<meta property="og:url" content="%sidol-stay.html">' % BASE,
                      head_of(read("idol-stay.html")))

    def test_ja_stubs_canonicalize_to_ko_target_and_keep_og_url_self(self):
        for name, canonical in JA_STUB_CANONICAL.items():
            text = read(name)
            head = head_of(text)
            self.assertIn('lang="ja"', text, name)
            self.assertIn('<link rel="canonical" href="%s">' % canonical, head, name)
            self.assertNotIn("hreflang", head, name)
            # X 카드용 메타는 그대로 — og:url 은 스텁 자기 URL, 일본어 OG 이미지
            self.assertIn('<meta property="og:url" content="%s%s">' % (BASE, name), head, name)
            self.assertIn("assets/og-image-ja.png", head, name)
            self.assertIn("window.location.replace(", text, name)
            self.assertNotIn("http-equiv=\"refresh\"", text, name)
            self.assertNotIn("noindex", text, name)

    def test_no_page_hreflang_points_at_ja_stub(self):
        for path in sorted(ROOT.glob("*.html")):
            head = head_of(path.read_text(encoding="utf-8"))
            for tag in re.findall(r'<link[^>]*hreflang="[^"]+"[^>]*>', head):
                self.assertNotIn("-ja.html", tag, path.name)
                self.assertNotIn("index-ja.html", tag, path.name)

    def test_root_sitemap_lastmod_follows_idol_availability_data(self):
        self.assertEqual(sitemap.page_key_from_loc(BASE), "idol-stay.html")
        self.assertEqual(sitemap.page_key_from_loc("https://oshiste.com/idol-stay.html"), "idol-stay.html")
        last = sitemap.page_lastmods(read("sitemap.xml"))
        expected = sitemap.data_lastmod_dates()[("idol-stay.html")]
        self.assertEqual(last["idol-stay.html"], expected)
        # 루트 URL 블록의 lastmod 도 데이터 날짜를 따라 올라간다
        sample = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                  '  <url>\n    <loc>https://oshiste.com/</loc>\n'
                  '    <lastmod>2026-12-20</lastmod>\n    <changefreq>daily</changefreq>\n'
                  '    <priority>1.0</priority>\n  </url>\n</urlset>\n')
        new_xml, changed = sitemap.set_page_lastmods(sample, {"idol-stay.html": "2026-12-28"})
        self.assertEqual(changed.get("idol-stay.html"), ("2026-12-20", "2026-12-28"))
        self.assertIn("<lastmod>2026-12-28</lastmod>", new_xml)
        # 이미 같거나 더 새 날짜면 뒤로 가지 않는다
        again, changed2 = sitemap.set_page_lastmods(new_xml, {"idol-stay.html": "2026-12-27"})
        self.assertEqual(changed2, {})
        self.assertEqual(again, new_xml)

    def test_stub_urls_stay_allowed_in_robots_for_x_cards(self):
        robots = read("robots.txt")
        for name in JA_STUB_CANONICAL:
            self.assertIn("Allow: /" + name, robots, name)


if __name__ == "__main__":
    unittest.main()
