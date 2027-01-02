"""오시스테 한·일 SEO TOP 3 도약 패키지 (2027-01-03) 회귀 테스트.

- 사이트맵 25개 색인 URL 전부: canonical 자기 자신 · hreflang ko/x-default 자기 자신 · sitemap xhtml:link 도 같은 값.
- ‑ja.html 스텁은 T-395 정책 유지(자기 hreflang 없음 · 사이트맵 미등재 · canonical → 도착 KO).
- 홈(index.html·idol-stay.html·template) 과 랜딩 10장, 오늘 JA 진입 스텁에 핵심 검색어를 자연스럽게 반영.
- robots.txt 가 사이트맵 25개 URL 과 ads-ja.html 스텁을 모두 허용.
- 모든 공개 HTML 의 JSON-LD 는 파싱 성공 · @context schema.org.

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import json
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://oshiste.com/"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "xhtml": "http://www.w3.org/1999/xhtml"}
LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")

JA_STUBS = ("index-ja.html", "idol-stay-ja.html", "rookies-ja.html", "venues-ja.html",
            "ranking-ja.html", "free-live-ja.html", "osaka-today-ja.html", "ads-ja.html",
            "ranking-sns-ja.html")


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


def sitemap_entries():
    root = ET.fromstring(read("sitemap.xml"))
    out = []
    for u in root.findall("sm:url", NS):
        loc = u.findtext("sm:loc", namespaces=NS)
        links = {l.get("hreflang"): l.get("href") for l in u.findall("xhtml:link", NS)}
        out.append((loc, links, u.findtext("sm:lastmod", namespaces=NS)))
    return out


def loc_to_file(loc: str) -> str:
    return "index.html" if loc == BASE else loc[len(BASE):]


class SelfHreflangAndSitemapTests(unittest.TestCase):
    def test_every_sitemap_url_has_self_canonical_and_self_hreflang_in_html_and_sitemap(self):
        entries = sitemap_entries()
        self.assertEqual(len(entries), 25)
        for loc, links, lastmod in entries:
            name = loc_to_file(loc)
            head = head_of(read(name))
            self.assertIn('<link rel="canonical" href="%s">' % loc, head, name)
            self.assertEqual(links, {"ko": loc, "x-default": loc}, (loc, links))
            self.assertIn('<link rel="alternate" hreflang="ko" href="%s">' % loc, head, name)
            self.assertIn('<link rel="alternate" hreflang="x-default" href="%s">' % loc, head, name)
            self.assertNotIn('hreflang="ja"', head, name)
            self.assertRegex(lastmod, r"^\d{4}-\d{2}-\d{2}$", name)

    def test_ja_stubs_keep_t395_policy_no_self_hreflang(self):
        for name in JA_STUBS:
            head = head_of(read(name))
            self.assertNotIn("hreflang", head, name)
            self.assertNotIn(name, read("sitemap.xml"), name)

    def test_robots_allows_every_sitemap_url_and_ads_ja(self):
        robots = read("robots.txt")
        for loc, _links, _lm in sitemap_entries():
            if loc == BASE:
                self.assertIn("Allow: /$", robots)
            else:
                self.assertIn("Allow: /" + loc_to_file(loc), robots, loc)
        self.assertIn("Allow: /ads-ja.html", robots)


class HomeKeywordMetaTests(unittest.TestCase):
    def test_home_title_and_description_carry_core_keywords(self):
        for name in ("index.html", "idol-stay.html", "config/idol_stay_template.html"):
            head = head_of(read(name))
            title = re.search(r"<title>(.*?)</title>", head, re.S).group(1)
            desc = meta(head, "name", "description")
            self.assertTrue(title.startswith("오시스테 — "), (name, title))
            for kw in ("오사카 지하아이돌", "도쿄 아이돌", "공연 일정", "오늘", "추천 숙소"):
                self.assertIn(kw, title, (name, kw))
            self.assertLessEqual(len(title), 60, name)
            for kw in ("공연 일정", "오늘 아이돌 라이브", "추천 숙소", "지하아이돌"):
                self.assertIn(kw, desc, (name, kw))
            self.assertGreaterEqual(len(desc), 40)
            self.assertLessEqual(len(desc), 160, name)
            self.assertIsNone(JA_RE.search(title), name)
            self.assertIsNone(JA_RE.search(desc), name)
            self.assertEqual(meta(head, "property", "og:title"), title, name)
            self.assertEqual(meta(head, "name", "twitter:title"), title, name)

    def test_home_ja_copy_targets_japanese_queries(self):
        html = read("index.html")
        self.assertIn("推しステ — 大阪・東京アイドル ライブ日程 今日・週末 × 遠征 宿泊", html)
        m = re.search(r"ja:\s*\{\s*title:\s*\"([^\"]+)\",\s*desc:\s*\"([^\"]+)\"", html)
        self.assertTrue(m, "COPY.ja")
        title, desc = m.group(1), m.group(2)
        for kw in ("大阪", "東京", "アイドル", "ライブ", "今日", "遠征", "宿泊"):
            self.assertTrue(kw in title or kw in desc, kw)
        self.assertIsNone(HANGUL.search(title))
        self.assertIsNone(HANGUL.search(desc))
        tpl = read("config/idol_stay_template.html")
        self.assertIn('lang === "ja" ? "%s"' % title, tpl)


class LandingKeywordMetaTests(unittest.TestCase):
    def test_landing_titles_lead_with_search_phrase(self):
        expect = {
            "osaka-chika-idol.html": ("오사카 지하아이돌", "오늘·주말"),
            "osaka-kpop.html": ("오사카 K-POP", "오늘·주말"),
            "osaka-jidol.html": ("오사카 일본 아이돌", "오늘·주말"),
            "osaka-today.html": ("오늘 오사카 아이돌 라이브", "이번 주말"),
            "shinsaibashi-idol.html": ("신사이바시·아메무라 아이돌 공연 일정", "오늘·주말"),
            "umeda-idol.html": ("우메다 아이돌 공연 일정", "오늘·주말"),
            "namba-idol.html": ("난바 아이돌 공연 일정", "오늘·주말"),
        }
        for name, kws in expect.items():
            head = head_of(read(name))
            title = re.search(r"<title>(.*?)</title>", head, re.S).group(1)
            self.assertTrue(title.startswith(kws[0]), (name, title))
            for kw in kws:
                self.assertIn(kw, title, (name, kw))
            self.assertIn("오시스테", title, name)
            desc = meta(head, "name", "description")
            self.assertIn("오늘", desc, name)
            self.assertIn("라이브", desc, name)
            self.assertLessEqual(len(desc), 160, name)
            self.assertIsNone(JA_RE.search(desc), name)
            # JA 모드 제목(data-title-ja)에도 今日가 들어간다
            body_tag = re.search(r"<body [^>]*>", read(name)).group(0)
            self.assertIn("今日", body_tag, name)

    def test_today_h1_and_ja_stub_title(self):
        html = read("osaka-today.html")
        self.assertIn('data-ko="오늘의 오사카 아이돌 라이브"', html)
        self.assertIn('data-ja="今日の大阪 アイドルライブ"', html)
        ja_head = head_of(read("osaka-today-ja.html"))
        self.assertIn("<title>推しステ · 今日の大阪アイドルライブ・公演日程</title>", ja_head)
        self.assertIn('name="description" content="今日・今週末の大阪アイドル＆K-POPのライブ日程', ja_head)


class JsonLdParseTests(unittest.TestCase):
    def test_every_public_html_jsonld_parses(self):
        for path in sorted(ROOT.glob("*.html")):
            blocks = LD_RE.findall(path.read_text(encoding="utf-8"))
            self.assertTrue(blocks, path.name)
            for block in blocks:
                doc = json.loads(block)
                self.assertEqual(doc.get("@context"), "https://schema.org", path.name)


if __name__ == "__main__":
    unittest.main()
