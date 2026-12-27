"""📰 오시스테 아이돌 뉴스 — 토큰 0 자동 수집(scripts/fetch_idol_news.py) · news.html 회귀 테스트.

네트워크 없이 저장소만 읽는다. RSS 파싱 · 팀 매칭(오매칭 방지) · 중복 제거 · 페이지/네비 연결을 본다.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_idol_news as news  # noqa: E402


RSS_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel><title>sample</title>
<item>
  <title>乃木坂46が新曲を発表</title>
  <link>https://example.com/news/1</link>
  <pubDate>Sun, 27 Dec 2026 16:00:00 +0000</pubDate>
  <description><![CDATA[<p>乃木坂46が新曲「テスト」を発表した。&amp; 詳細はこちら。</p><p>続き</p>]]></description>
  <enclosure url="https://example.com/img/1.jpg" type="image/jpeg" length="0"/>
</item>
<item>
  <title>日付が壊れた記事</title>
  <link>https://example.com/news/bad-date</link>
  <pubDate>not a date</pubDate>
  <description>skip me</description>
</item>
<item>
  <title>画像も説明もない記事</title>
  <link>https://example.com/news/2</link>
  <pubDate>2026-12-27T10:30:00+09:00</pubDate>
</item>
</channel></rss>
"""

RDF_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/"
         xmlns:dc="http://purl.org/dc/elements/1.1/">
<channel rdf:about="https://example.com/rss"><title>ORICON NEWS 芸能</title>
<items><rdf:Seq><rdf:li rdf:resource="https://example.com/oricon/1"/></rdf:Seq></items></channel>
<item rdf:about="https://example.com/oricon/1">
  <title>AKB48が新公演を発表</title>
  <link>https://example.com/oricon/1</link>
  <description></description>
  <dc:date>2026-12-27T22:52:00+09:00</dc:date>
</item>
</rdf:RDF>
"""


class FeedParseTests(unittest.TestCase):
    def test_rss_item_fields_summary_image_and_bad_date_skipped(self):
        source = {"key": "sample", "name": "Sample News", "url": "https://example.com/rss", "kind": "idol"}
        items = news.parse_feed(RSS_SAMPLE, source)
        self.assertEqual([i["url"] for i in items],
                         ["https://example.com/news/1", "https://example.com/news/2"])
        first = items[0]
        self.assertEqual(first["title"], "乃木坂46が新曲を発表")
        self.assertEqual(first["source"], "Sample News")
        self.assertEqual(first["publishedAt"], "2026-12-28T01:00:00+09:00")  # UTC 16:00 → JST
        self.assertIn("乃木坂46が新曲「テスト」を発表した。", first["summary"])
        self.assertNotIn("<p>", first["summary"])
        self.assertIn("&", first["summary"])
        self.assertEqual(first["image"], "https://example.com/img/1.jpg")
        self.assertEqual(first["id"], news.make_id("https://example.com/news/1"))
        second = items[1]
        self.assertNotIn("image", second)  # 이미지가 없으면 키도 없다
        self.assertEqual(second["summary"], "")
        self.assertEqual(second["publishedAt"], "2026-12-27T10:30:00+09:00")
        # RSS 1.0(RDF) 도 읽는다 · 설명이 비면 빈 문자열
        rdf = news.parse_feed(RDF_SAMPLE, {"key": "oricon", "name": "ORICON NEWS"})
        self.assertEqual(len(rdf), 1)
        self.assertEqual(rdf[0]["title"], "AKB48が新公演を発表")
        self.assertEqual(rdf[0]["summary"], "")

    def test_sources_exclude_legal_blocked_idol_report(self):
        # 2026-12-28 세나님 결정·아이미 T-388: IDOL REPORT.com 은 약관 제2조(저작권 침해·상업적 이용 금지) → 자동 수집 소스에서 제외
        keys = [s["key"] for s in news.SOURCES]
        names = [s["name"] for s in news.SOURCES]
        self.assertNotIn("idolreport", keys)
        self.assertNotIn("IDOL REPORT.com", names)
        self.assertEqual(len(news.SOURCES), 7)

    def test_summary_is_trimmed_and_idol_report_tail_removed(self):
        raw = ("<p>本文の抜粋です。</p> The post <a href=\"https://idol-report.com/x\">見出し</a> "
               "appeared first on IDOL REPORT.com.</a>")
        summary = news.clean_summary(raw, limit=40)
        self.assertEqual(summary, "本文の抜粋です。")
        long_summary = news.clean_summary("<p>" + "あ" * 200 + "</p>", limit=40)
        self.assertEqual(len(long_summary), 40)
        self.assertTrue(long_summary.endswith("…"))


class TeamMatchTests(unittest.TestCase):
    def setUp(self):
        self.teams = [
            {"name": "乃木坂46", "category": "major"},
            {"name": "BLUEGOATS"},
            {"name": "きゅるりんってしてみて", "aliases": ["きゅるりん"]},
            {"name": "S"},                       # 2자 이하 → 제외
            {"name": "RAY"},                     # 로마자 경계 확인용
            {"name": "主催ライブ"},               # 범용어 → 제외
            {"name": "Gran☆Ciel"},
            {"name": "Gran☆Ciel(dup)", "aliasOf": "Gran☆Ciel"},
        ]
        self.match = news.build_team_matcher(self.teams)

    def test_team_name_alias_and_boundary(self):
        self.assertEqual(self.match("乃木坂46が新曲を発表"), ["乃木坂46"])
        self.assertEqual(self.match("きゅるりん 新曲"), ["きゅるりんってしてみて"])  # 별칭 → 정본 이름
        self.assertEqual(self.match("BLUEGOATS──ライブレポート"), ["BLUEGOATS"])
        # 로마자 이름은 단어 경계 확인: Blu-ray 안의 ray 는 RAY 가 아니다
        self.assertEqual(self.match("Blu-ray特典付き"), [])
        self.assertEqual(self.match("RAY 新曲"), ["RAY"])

    def test_short_names_and_generic_words_are_never_matched(self):
        self.assertEqual(self.match("SNSで話題"), [])
        self.assertEqual(self.match("主催ライブに出演"), [])
        self.assertEqual(self.match("Gran☆Ciel"), ["Gran☆Ciel"])
        self.assertNotIn("S", self.match("S 新曲"))
        self.assertNotIn("主催ライブ", self.match("主催ライブに出演"))
        # 아이돌 키워드 필터 — 범용어만으로는 일반 피드에서 통과하지 않는다
        self.assertTrue(news.is_idol_title("Snow Man、新曲を発表"))
        self.assertTrue(news.is_idol_title("アイドルフェス開催決定"))
        self.assertFalse(news.is_idol_title("人気グループが新アルバムを発売"))


class MergeAndLimitTests(unittest.TestCase):
    def test_dedupe_newest_first_and_limit(self):
        existing = [
            {"id": news.make_id("https://example.com/old"), "title": "old", "url": "https://example.com/old",
             "source": "A", "publishedAt": "2026-12-20T09:00:00+09:00", "summary": "", "teams": []},
            {"id": news.make_id("https://example.com/dup"), "title": "dup-old", "url": "https://example.com/dup",
             "source": "A", "publishedAt": "2026-12-21T09:00:00+09:00", "summary": "", "teams": []},
        ]
        fresh = [
            {"id": news.make_id("https://example.com/dup"), "title": "dup-new", "url": "https://example.com/dup",
             "source": "A", "publishedAt": "2026-12-27T09:00:00+09:00", "summary": "", "teams": []},
            {"id": news.make_id("https://example.com/new"), "title": "new", "url": "https://example.com/new",
             "source": "B", "publishedAt": "2026-12-28T09:00:00+09:00", "summary": "", "teams": []},
        ]
        merged = news.merge_items(existing, fresh, limit=10)
        self.assertEqual([i["title"] for i in merged], ["new", "dup-new", "old"])  # 중복은 새 수집본만
        self.assertEqual(len(news.merge_items(existing, fresh, limit=2)), 2)

    def test_unchanged_items_keep_existing_updated_at_logic(self):
        # 소스 하나가 실패해도 나머지 소스 기사로 문서를 만든다
        items = [{"id": "n1", "title": "t", "url": "https://example.com/1", "source": "BARKS",
                  "publishedAt": "2026-12-28T00:00:00+09:00", "summary": "", "teams": []}]
        import datetime
        now = datetime.datetime(2026, 12, 28, 5, 0, 0, tzinfo=news.JST)
        doc, counts = news.build_doc({"BARKS": items, "音楽ナタリー": []}, [], now)
        self.assertEqual(doc["version"], 1)
        self.assertEqual(doc["updatedAt"], "2026-12-28T05:00:00+09:00")
        self.assertEqual(counts["BARKS"], 1)
        self.assertEqual(len(doc["items"]), 1)


class NewsPageWiringTests(unittest.TestCase):
    def read(self, name):
        return (ROOT / name).read_text(encoding="utf-8")

    def test_news_page_has_required_ui_and_seo(self):
        html = self.read("news.html")
        self.assertIn("最終更新:", html)
        self.assertIn('id="source-filter"', html)
        self.assertIn("data/idol_news.json", html)
        self.assertIn("idol-stay.html?team=", html)  # 매칭 팀 → 오시스테 팀 페이지
        self.assertIn("min-height: 44px", html)     # 모바일 터치 44px
        self.assertIn("G-G7CJCNWMYN", html)
        self.assertIn("gtag('event', 'page_view', { site_language:", html)
        self.assertIn('<link rel="canonical" href="https://oshiste.com/news.html">', html)
        block = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
        doc = json.loads(block)
        self.assertEqual([n["@type"] for n in doc["@graph"]], ["WebSite", "CollectionPage", "BreadcrumbList"])
        self.assertEqual(doc["@graph"][1]["isPartOf"], {"@id": "https://oshiste.com/idol-stay.html#website"})

    def test_news_data_has_no_idol_report_items(self):
        doc = json.loads(self.read("data/idol_news.json"))
        self.assertTrue(doc["items"])
        self.assertNotIn("IDOL REPORT.com", {i.get("source") for i in doc["items"]})
        self.assertNotIn("IDOL REPORT", self.read("news.html"))  # 출처 안내 문구에서도 제거

    def test_news_link_is_in_shared_top_nav_and_sitemap(self):
        pages = ("idol-stay.html", "venues.html", "top.html", "rookies.html", "osaka-kpop.html",
                 "osaka-today.html", "ads.html", "legal.html")
        for name in pages:
            self.assertIn('href="news.html"', self.read(name), name)
            self.assertIn("📰 ニュース", self.read(name), name)
        # 생성기(템플릿·랜딩·신인)에도 있어 다음 자동 동기화 때도 유지된다
        for name in ("config/idol_stay_template.html", "scripts/oshiste_landing.py", "scripts/oshiste_rookies.py"):
            self.assertIn("news.html", self.read(name), name)
        # 기존 네비 항목 문구는 그대로
        self.assertIn('data-ko="🎉 기념일" data-ja="🎉 記念日"', self.read("config/idol_stay_template.html"))
        # sitemap · robots
        self.assertIn("<loc>https://oshiste.com/news.html</loc>", self.read("sitemap.xml"))
        self.assertIn("Allow: /news.html", self.read("robots.txt"))

    def test_generated_landing_and_rookies_nav_include_news(self):
        # generator 출력 형식이 페이지에 들어간 것과 같은 모양인지(회귀 방지)
        html = self.read("osaka-kpop.html")
        self.assertIn('<a class="hero-board" href="news.html" data-ko="📰 뉴스" data-ja="📰 ニュース">📰 뉴스</a>', html)
        self.assertIn('<a class="hero-board" href="news.html" data-ko="📰 뉴스" data-ja="📰 ニュース">📰 뉴스</a>',
                      self.read("rookies.html"))

    def test_workflow_runs_every_3_hours_without_llm(self):
        wf = self.read(".github/workflows/update-idol-news.yml")
        self.assertIn("cron: \"0 */3 * * *\"", wf)
        self.assertIn("workflow_dispatch", wf)
        self.assertIn("python3 scripts/fetch_idol_news.py", wf)
        self.assertIn("data/idol_news.json", wf)
        self.assertTrue((ROOT / "data" / "idol_news.json").exists())


if __name__ == "__main__":
    unittest.main()
