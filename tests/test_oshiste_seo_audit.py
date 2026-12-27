"""오시스테 SEO 감사 회귀 테스트 — 전 공개 페이지 JSON-LD · OG/Twitter/author 메타 · sitemap 자동 갱신.

- 모든 공개 페이지(11) + index.html: application/ld+json 1블록, json.loads 성공, @context schema.org
- 정적 페이지(8) + index.html: @graph [WebSite, WebPage|CollectionPage, (BreadcrumbList)]
- 머리 메타: description · og:description · twitter:description · og:site_name · og:locale ·
  og:locale:alternate · twitter:title · author
- 설명문은 한국어만(일본어 가나·한자 금지), JSON-LD 문자열도 alternateName 외 일본어 금지
- sitemap.xml lastmod 자동 갱신 헬퍼(scripts/oshiste_sitemap.py) 동작

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import datetime
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_sitemap as sitemap  # noqa: E402

BASE = "https://oshiste.com/"
SITE_NAME = "오시스테 (推しステ)"
AUTHOR = "오시스테 (Oshiste)"
PUBLIC_PAGES = ("idol-stay.html", "planner.html", "venues.html", "top.html", "board.html",
                "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html",
                "ads.html", "legal.html",
                # SEO 키워드 랜딩 — 장르(1순위) → 지역(2순위) → 오늘/주말 (sitemap 순서와 동일)
                "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html",
                "osaka-artist.html", "osaka-oshi.html",
                "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html", "amemura-beyond.html",
                "osaka-today.html")
STATIC_JSONLD_PAGES = ("planner.html", "board.html", "oshi-board.html", "shop.html",
                       "groupbuy.html", "anniversary.html", "ads.html", "legal.html")
COLLECTION_PAGES = ("board.html", "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html")
TEMPLATE = "config/idol_stay_template.html"

LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
WEBSITE_ID = BASE + "idol-stay.html#website"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


def walk_strings(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, "[%d]" % i)
    elif isinstance(obj, str):
        yield obj


class JsonLdAuditTests(unittest.TestCase):
    def test_every_public_page_and_index_has_one_parseable_block(self):
        for name in PUBLIC_PAGES + ("index.html",):
            blocks = LD_RE.findall(read(name))
            self.assertEqual(len(blocks), 1, name)
            doc = json.loads(blocks[0])
            self.assertEqual(doc.get("@context"), "https://schema.org", name)
        # 템플릿은 자리표시자만 둔다(실제 스크립트는 render_page 가 만든다).
        self.assertNotIn("application/ld+json", read(TEMPLATE))
        self.assertIn("<!--IDOL_JSONLD-->", head_of(read(TEMPLATE)))

    def test_static_pages_have_website_page_and_breadcrumb_graph(self):
        for name in STATIC_JSONLD_PAGES:
            doc = json.loads(LD_RE.findall(read(name))[0])
            graph = doc.get("@graph") or []
            expected_type = "CollectionPage" if name in COLLECTION_PAGES else "WebPage"
            self.assertEqual([n.get("@type") for n in graph],
                             ["WebSite", expected_type, "BreadcrumbList"], name)
            site, page, crumb = graph
            self.assertEqual(site["@id"], WEBSITE_ID, name)
            self.assertEqual(site["url"], BASE + "idol-stay.html", name)
            self.assertEqual(page["@id"], BASE + name + "#webpage", name)
            self.assertEqual(page["url"], BASE + name, name)
            self.assertEqual(page["isPartOf"], {"@id": WEBSITE_ID}, name)
            self.assertEqual(page["breadcrumb"], {"@id": BASE + name + "#breadcrumb"}, name)
            items = crumb["itemListElement"]
            self.assertEqual([i["position"] for i in items], [1, 2], name)
            self.assertEqual(items[0]["item"], BASE + "idol-stay.html", name)
            self.assertEqual(items[1]["item"], BASE + name, name)
            self.assertTrue(items[1]["name"].strip(), name)

    def test_index_jsonld_references_the_site_website(self):
        doc = json.loads(LD_RE.findall(read("index.html"))[0])
        graph = doc["@graph"]
        self.assertEqual([n["@type"] for n in graph], ["WebSite", "WebPage"])
        self.assertEqual(graph[0]["@id"], WEBSITE_ID)
        self.assertEqual(graph[1]["isPartOf"], {"@id": WEBSITE_ID})
        self.assertEqual(graph[1]["url"], BASE)

    def test_static_jsonld_name_and_description_match_head(self):
        for name in STATIC_JSONLD_PAGES + ("index.html",):
            head = head_of(read(name))
            title = re.search(r"<title>(.*?)</title>", head, re.S).group(1)
            desc = meta(head, "name", "description")
            doc = json.loads(LD_RE.findall(read(name))[0])
            page = next(n for n in doc["@graph"] if n["@type"] in ("WebPage", "CollectionPage"))
            self.assertEqual(page["name"], title, name)
            self.assertEqual(page["description"], desc, name)

    def test_generated_pages_reference_the_shared_website_node(self):
        graph = json.loads(LD_RE.findall(read("idol-stay.html"))[0])["@graph"]
        self.assertEqual([n["@type"] for n in graph], ["WebSite", "WebPage", "ItemList"])
        self.assertEqual(graph[0]["@id"], WEBSITE_ID)
        self.assertEqual(graph[1]["isPartOf"], {"@id": WEBSITE_ID})
        self.assertEqual(graph[1]["mainEntity"], {"@id": BASE + "idol-stay.html#events"})
        for name in ("top.html", "venues.html"):
            doc = json.loads(LD_RE.findall(read(name))[0])
            self.assertEqual(doc["@type"], "ItemList", name)
            self.assertEqual(doc["isPartOf"], {"@id": WEBSITE_ID}, name)
            self.assertTrue(doc["@id"].startswith(BASE), name)

    def test_static_jsonld_has_no_japanese_except_alternate_name(self):
        for name in STATIC_JSONLD_PAGES + ("index.html",):
            doc = json.loads(LD_RE.findall(read(name))[0])

            def walk(obj, path=""):
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        yield from walk(v, path + "/" + str(k))
                elif isinstance(obj, list):
                    for i, v in enumerate(obj):
                        yield from walk(v, path + "[%d]" % i)
                elif isinstance(obj, str):
                    yield path, obj

            for path, value in walk(doc):
                if "alternateName" in path:
                    continue
                self.assertIsNone(JA.search(value), (name, path, value))


class AnalyticsAndVerificationTests(unittest.TestCase):
    """GA4 gtag.js(G-G7CJCNWMYN) · Google Search Console HTML 확인 메타가 모든 페이지에 1번씩."""
    GA_ID = "G-G7CJCNWMYN"
    GSC_TOKEN = "sYOV-07I9zbLm1mX8ibwmbPmfDalwxr930BxmKNOGNU"
    GSC_META = ('<meta name="google-site-verification" content="%s" />' % GSC_TOKEN)

    def test_every_page_and_template_load_ga4_once_and_have_gsc_meta(self):
        for name in PUBLIC_PAGES + ("index.html", TEMPLATE):
            text = read(name)
            head = head_of(text)
            self.assertEqual(text.count("googletagmanager.com/gtag/js?id=%s" % self.GA_ID), 1, name)
            self.assertEqual(head.count(self.GA_ID), 2, name)  # script src + gtag('config')
            self.assertIn("<!-- Google tag (gtag.js) -->", head, name)
            # 2026-12-27 P1: 자동 page_view 를 끄고(send_page_view:false, gtag('js') 보다 먼저) site_language 를 실은 page_view 를 직접 보낸다.
            self.assertIn("gtag('config', '%s');" % self.GA_ID, head, name)
            self.assertIn("gtag('set', 'send_page_view', false);", head, name)
            self.assertIn("gtag('event', 'page_view', { site_language:", head, name)
            self.assertEqual(head.count("gtag('config',"), 1, name)
            self.assertEqual(head.count("gtag('event', 'page_view'"), 1, name)
            self.assertLess(head.index("gtag('set', 'send_page_view', false)"), head.index("gtag('js', new Date())"), name)
            self.assertEqual(head.count(self.GSC_META), 1, name)
            self.assertEqual(text.count("google-site-verification"), 1, name)
            # GTM 컨테이너를 함께 넣으면 이중 집계가 된다 — 넣지 않는다.
            self.assertNotIn("GTM-K8HPQCZF", text, name)

    def test_gtag_inline_script_keeps_template_main_script_selector_intact(self):
        # CJS 테스트(페이징·D-Day·ICS·공유)는 템플릿의 첫 '<script>…</script>' (속성 없는 태그)를
        # 실행한다. gtag 인라인 블록이 type 속성을 가져야 그 선택자가 본문 스크립트를 계속 잡는다.
        tpl = read(TEMPLATE)
        m = re.search(r"<script>([\s\S]*?)</script>", tpl)
        self.assertIsNotNone(m)
        self.assertIn("PAGE_SIZE", m.group(1))
        self.assertNotIn(self.GA_ID, m.group(1))
        self.assertIn('<script type="text/javascript">', head_of(tpl))


class MetaAuditTests(unittest.TestCase):
    PAGES = PUBLIC_PAGES + ("index.html", TEMPLATE)

    def test_every_page_has_complete_social_and_author_meta(self):
        for name in self.PAGES:
            head = head_of(read(name))
            title = re.search(r"<title>(.*?)</title>", head, re.S).group(1)
            desc = meta(head, "name", "description")
            self.assertTrue(desc and len(desc) >= 40, name)
            self.assertEqual(meta(head, "property", "og:site_name"), SITE_NAME, name)
            self.assertEqual(meta(head, "property", "og:description"), desc, name)
            self.assertEqual(meta(head, "property", "og:locale"), "ko_KR", name)
            self.assertEqual(meta(head, "property", "og:locale:alternate"), "ja_JP", name)
            self.assertEqual(meta(head, "property", "og:title"), title, name)
            self.assertEqual(meta(head, "name", "twitter:title"), title, name)
            self.assertEqual(meta(head, "name", "twitter:description"), desc, name)
            self.assertEqual(meta(head, "name", "twitter:card"), "summary_large_image", name)
            self.assertEqual(meta(head, "name", "author"), AUTHOR, name)
            self.assertEqual(meta(head, "name", "robots"), "index,follow", name)

    def test_description_fields_are_korean_only(self):
        for name in PUBLIC_PAGES + ("index.html",):
            head = head_of(read(name))
            for value in (meta(head, "name", "description"),
                          meta(head, "property", "og:description"),
                          meta(head, "name", "twitter:description")):
                self.assertIsNotNone(value, name)
                self.assertIsNone(JA.search(value), (name, value))

    def test_saitama_venue_uses_current_official_nickname(self):
        # 2026-04-01 부터 사이타마 슈퍼아레나의 공식 애칭은 'GMO아리나 사이타마' — 오타가 아니다.
        doc = json.loads(read("data/venue_guides.json"))
        venue = next(v for v in doc["venues"] if v["id"] == "gmo-arena-saitama")
        self.assertEqual(venue["nameJa"], "GMOアリーナさいたま")
        self.assertEqual(venue["officialUrl"], "https://www.saitama-arena.co.jp/")
        self.assertIn("GMO 아레나 사이타마", meta(head_of(read("venues.html")), "name", "description"))


class SitemapAutomationTests(unittest.TestCase):
    SAMPLE = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <url>\n    <loc>https://oshiste.com/idol-stay.html</loc>\n'
        '    <lastmod>2026-12-01</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>1.0</priority>\n  </url>\n'
        '  <url>\n    <loc>https://oshiste.com/top.html</loc>\n'
        '    <lastmod>2026-12-01</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>0.9</priority>\n  </url>\n'
        '  <url>\n    <loc>https://oshiste.com/legal.html</loc>\n'
        '    <lastmod>2026-12-05</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.3</priority>\n  </url>\n'
        '</urlset>\n'
    )

    def test_set_page_lastmods_touches_only_requested_and_never_goes_back(self):
        new_xml, changed = sitemap.set_page_lastmods(
            self.SAMPLE, {"top.html": "2026-12-23", "legal.html": "2026-12-01"})
        last = sitemap.page_lastmods(new_xml)
        self.assertEqual(last["top.html"], "2026-12-23")
        self.assertEqual(last["idol-stay.html"], "2026-12-01")  # 요청 안 한 페이지 그대로
        self.assertEqual(last["legal.html"], "2026-12-05")      # 뒤로 가는 날짜는 무시
        self.assertEqual(changed, {"top.html": ("2026-12-01", "2026-12-23")})
        # 형식(들여쓰기·태그 순서)이 그대로 유지된다
        self.assertEqual(new_xml.replace("2026-12-23", "2026-12-01"), self.SAMPLE)

    def test_jst_date_from_iso(self):
        self.assertEqual(sitemap.jst_date_from_iso("2026-12-23T18:19:30+09:00"),
                         datetime.date(2026, 12, 23))
        # UTC 자정 직후는 JST 로 다음 날
        self.assertEqual(sitemap.jst_date_from_iso("2026-12-23T16:00:00+00:00"),
                         datetime.date(2026, 12, 24))
        self.assertEqual(sitemap.jst_date_from_iso("2026-12-23T01:00:00"),
                         datetime.date(2026, 12, 23))  # 시간대 없으면 JST
        self.assertIsNone(sitemap.jst_date_from_iso(""))
        self.assertIsNone(sitemap.jst_date_from_iso("not-a-date"))

    def test_sync_sitemap_uses_data_generated_at_and_changed_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            map_path = tmp_path / "sitemap.xml"
            map_path.write_text(self.SAMPLE, encoding="utf-8")
            data_new = tmp_path / "new.json"
            data_new.write_text(json.dumps({"generatedAt": "2026-12-23T18:19:30+09:00"}), encoding="utf-8")
            data_same = tmp_path / "same.json"
            data_same.write_text(json.dumps({"generatedAt": "2026-12-01T00:00:00+09:00"}), encoding="utf-8")
            pairs = (("idol-stay.html", str(data_new)), ("top.html", str(data_same)))

            self.assertTrue(sitemap.sync_sitemap(datetime.date(2026, 12, 24),
                                                 changed_pages=["top.html"],
                                                 sitemap_path=str(map_path), pairs=pairs))
            last = sitemap.page_lastmods(map_path.read_text(encoding="utf-8"))
            self.assertEqual(last["idol-stay.html"], "2026-12-23")  # 데이터 generatedAt 날짜
            self.assertEqual(last["top.html"], "2026-12-24")        # 이번에 바뀐 HTML → 오늘
            self.assertEqual(last["legal.html"], "2026-12-05")      # 손대지 않음

            # 같은 조건으로 다시 돌리면 파일을 쓰지 않는다(멱등)
            before = map_path.read_text(encoding="utf-8")
            self.assertFalse(sitemap.sync_sitemap(datetime.date(2026, 12, 24),
                                                  changed_pages=["top.html"],
                                                  sitemap_path=str(map_path), pairs=pairs))
            self.assertEqual(map_path.read_text(encoding="utf-8"), before)

    def test_missing_sitemap_or_bad_data_is_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad = tmp_path / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertFalse(sitemap.sync_sitemap(datetime.date(2026, 12, 24),
                                                  sitemap_path=str(tmp_path / "nope.xml"),
                                                  pairs=(("idol-stay.html", str(bad)),)))
            self.assertEqual(sitemap.data_lastmod_dates((("idol-stay.html", str(bad)),)), {})


if __name__ == "__main__":
    unittest.main()
