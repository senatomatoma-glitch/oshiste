"""오시스테 SEO·GA4 P0·P1 (유키 요청 · 2026-12-27) 회귀 검증.

- P0-1: /(index.html) 의 안내용 title·description → 검색 클릭용 KO 문구.
        2026-12-28 GSC 중복 canonical 정리: 홈 canonical 을 Google 선택인 https://oshiste.com/ 로 통일
        (index.html·idol-stay.html 둘 다 canonical=/, ‑ja 스텁에 대한 hreflang ja 없음).
- P0-2: / → idol-stay.html 리다이렉트가 쿼리(UTM)와 해시를 유지(location.search·location.hash).
        JA 진입 스텁 5장도 해시 유지, 스텁에는 GA4 태그 없음.
- P1: gtag 로더가 있는 공개 페이지 전부 + 템플릿에 assets/ga4-events.js 1회 · page_view(site_language) ·
      venues.html hreflang ko/x-default 2줄 · ga4-events.js 맞춤 이벤트 8종 · team-card.js 의 team_popup_open 이벤트.

런타임 동작(이벤트 분류·리다이렉트 목적지)은 tests/test_oshiste_ga4_events.cjs 가 본다.
표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://oshiste.com/"
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

# gtag 로더(googletagmanager.com/gtag/js?id=G-G7CJCNWMYN)가 있는 공개 페이지 23장
GA_PAGES = (
    "ads.html", "amemura-beyond.html", "anniversary.html", "board.html", "groupbuy.html",
    "idol-stay.html", "index.html", "legal.html", "namba-idol.html", "osaka-artist.html",
    "osaka-chika-idol.html", "osaka-jidol.html", "osaka-kpop.html", "osaka-oshi.html",
    "osaka-today.html", "oshi-board.html", "planner.html", "rookies.html",
    "shinsaibashi-idol.html", "shop.html", "top.html", "umeda-idol.html", "venues.html",
)
TEMPLATE = "config/idol_stay_template.html"
JA_STUBS = ("index-ja.html", "idol-stay-ja.html", "rookies-ja.html", "venues-ja.html", "osaka-today-ja.html")
LANDING_FILES = (
    "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html", "osaka-artist.html", "osaka-oshi.html",
    "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html", "amemura-beyond.html", "osaka-today.html",
)
GA_ID = "G-G7CJCNWMYN"
GA_SCRIPT_TAG = '<script src="assets/ga4-events.js?v=20261227" defer></script>'
EVENT_NAMES = (
    "stay_outbound_click", "ticket_click", "team_popup_open", "language_toggle",
    "x_share_click", "search_use", "filter_use", "event_deeplink_open",
)

LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


class IndexP0Tests(unittest.TestCase):
    """P0-1 — / 의 검색 노출(title·description·canonical)."""

    def setUp(self):
        self.html = read("index.html")
        self.head = head_of(self.html)
        self.title = re.search(r"<title>(.*?)</title>", self.head, re.S).group(1)
        self.desc = meta(self.head, "name", "description")

    def test_title_is_search_facing_not_navigation_copy(self):
        self.assertNotIn("이동", self.title)
        self.assertIn("오시스테", self.title)
        self.assertIn("공연 일정", self.title)
        # 한국어 페이지 제목·설명에는 일본어 문자가 없다
        self.assertIsNone(JA.search(self.title), self.title)
        # og/Twitter 카드 제목도 같은 문구
        self.assertEqual(meta(self.head, "property", "og:title"), self.title)
        self.assertEqual(meta(self.head, "name", "twitter:title"), self.title)

    def test_description_is_search_facing_and_korean_only(self):
        self.assertGreaterEqual(len(self.desc), 40)
        self.assertIn("공연 일정", self.desc)
        self.assertIn("추천 숙소", self.desc)
        self.assertIsNone(JA.search(self.desc), self.desc)
        self.assertEqual(meta(self.head, "property", "og:description"), self.desc)
        self.assertEqual(meta(self.head, "name", "twitter:description"), self.desc)

    def test_canonical_is_root_and_hreflang_matches(self):
        # 2026-12-28 GSC 중복 canonical 정리 — Google 이 루트 / 를 표준으로 선택한 것에 맞춰
        # index.html·idol-stay.html 모두 canonical = https://oshiste.com/ (루트).
        self.assertIn('<link rel="canonical" href="%s">' % BASE, self.head)
        self.assertIn('<link rel="alternate" hreflang="ko" href="%s">' % BASE, self.head)
        self.assertIn('<link rel="alternate" hreflang="x-default" href="%s">' % BASE, self.head)
        # ‑ja 리다이렉트 스텁을 지목하는 hreflang ja 는 두지 않는다
        self.assertNotIn('hreflang="ja"', self.head)
        # idol-stay.html 도 같은 루트 canonical 을 선언한다(충돌 없음)
        self.assertIn('<link rel="canonical" href="%s">' % BASE, head_of(read("idol-stay.html")))

    def test_index_jsonld_matches_title_and_description(self):
        doc = json.loads(LD_RE.findall(self.html)[0])
        graph = doc["@graph"]
        self.assertEqual([n["@type"] for n in graph], ["WebSite", "WebPage"])
        page = graph[1]
        self.assertEqual(page["url"], BASE)
        self.assertEqual(page["name"], self.title)
        self.assertEqual(page["description"], self.desc)
        self.assertEqual(page["mainEntity"], {"@id": BASE + "idol-stay.html#webpage"})

    def test_redirect_script_keeps_query_and_hash_and_noscript_fallback(self):
        script = self.html.split("<script>", 2)[1]
        self.assertIn("window.location.search", script)
        self.assertIn("window.location.hash", script)
        self.assertIn("window.location.replace", script)
        self.assertIn("<noscript>", self.html)
        self.assertIn('href="idol-stay.html"', self.html)

    def test_index_loads_ga4_events_and_site_language_on_page_view(self):
        self.assertEqual(self.head.count(GA_SCRIPT_TAG), 1)
        self.assertIn("site_language", self.head)
        self.assertEqual(self.head.count(GA_ID), 2)  # script src + config


class VenuesHreflangTests(unittest.TestCase):
    def test_venues_head_has_ko_self_hreflang_without_ja_stub(self):
        head = head_of(read("venues.html"))
        self.assertIn('<link rel="alternate" hreflang="ko" href="%svenues.html">' % BASE, head)
        self.assertIn('<link rel="alternate" hreflang="x-default" href="%svenues.html">' % BASE, head)
        self.assertNotIn('hreflang="ja"', head)  # venues-ja.html 리다이렉트 스텁은 색인 대체가 아님
        # 스텁(venues-ja.html)은 자기 URL 이 아니라 도착 KO 페이지를 canonical 로 가진다(og:url 은 자기 URL)
        ja = read("venues-ja.html")
        self.assertIn('<link rel="canonical" href="%svenues.html">' % BASE, ja)
        self.assertIn('<meta property="og:url" content="%svenues-ja.html">' % BASE, ja)
        self.assertNotIn("hreflang", ja)


class Ga4EventWiringTests(unittest.TestCase):
    def test_every_gtag_page_and_template_loads_events_script_once_after_gtag(self):
        for name in GA_PAGES + (TEMPLATE,):
            text = read(name)
            head = head_of(text)
            self.assertEqual(text.count("assets/ga4-events.js"), 1, name)
            self.assertEqual(head.count(GA_SCRIPT_TAG), 1, name)
            # gtag 로더 다음에 실린다(gtag 가 먼저 정의돼야 이벤트가 버퍼에 쌓인다)
            self.assertLess(head.find("googletagmanager.com/gtag/js"), head.find("assets/ga4-events.js"), name)
            # 자동 page_view 를 끄고(gtag('js') 보다 먼저 set) site_language 를 실은 page_view 를 직접 보낸다
            self.assertIn("gtag('set', 'send_page_view', false);", head, name)
            self.assertIn("gtag('event', 'page_view', { site_language:", head, name)
            self.assertEqual(head.count("gtag('event', 'page_view'"), 1, name)
            self.assertEqual(head.count("gtag('config',"), 1, name)
            self.assertLess(head.index("gtag('set', 'send_page_view', false)"),
                            head.index("gtag('js', new Date())"), name)
            self.assertLess(head.index("gtag('js', new Date())"),
                            head.index("gtag('event', 'page_view'"), name)
            # 검색 결과 카드에 뜨는 페이지 제목과 별개로 page_view 의 site_language 는 페이지 언어를 따른다
            if name in ("index.html", "idol-stay.html", TEMPLATE):
                self.assertIn("window.__oshBootLang === 'ja' ? 'ja' : 'ko'", head, name)
            else:
                self.assertIn("window.OshisteLang.detect() === 'ja'", head, name)

    def test_ja_stubs_have_no_ga4_tag_and_keep_hash_on_redirect(self):
        for name in JA_STUBS:
            text = read(name)
            self.assertNotIn("googletagmanager.com/gtag", text, name)
            self.assertNotIn("assets/ga4-events.js", text, name)
            self.assertIn("window.location.hash", text, name)

    def test_events_script_defines_all_event_names_with_safe_gtag_guard(self):
        js = read("assets/ga4-events.js")
        for ev in EVENT_NAMES:
            self.assertIn('"%s"' % ev, js, ev)
        self.assertIn('typeof global.gtag !== "function"', js)
        self.assertIn("site_language", js)
        self.assertIn("global.gtag(\"event\", name, payload)", js)
        # 스텁·서버로 보내는 코드가 없다(gtag 이벤트만)
        self.assertNotIn("fetch(", js)
        self.assertNotIn("XMLHttpRequest", js)

    def test_team_card_dispatches_popup_open_event(self):
        js = read("assets/team-card.js")
        self.assertIn('CustomEvent("oshiste:team-card-open"', js)
        self.assertIn("function openTeamCard(", js)
        self.assertLess(js.index("function openTeamCard("), js.index('CustomEvent("oshiste:team-card-open"'))

    def test_generated_pages_match_generator_head(self):
        # 생성기(랜딩·신인) 출력이 체크인된 파일과 같은 gtag/이벤트 블록을 만든다
        for script in ("scripts/oshiste_landing.py", "scripts/oshiste_rookies.py"):
            src = read(script)
            self.assertIn("gtag('set', 'send_page_view', false);", src, script)
            self.assertIn("gtag('event', 'page_view', { site_language:", src, script)
            self.assertIn('assets/ga4-events.js?v=20261227', src, script)


class OsakaOshiInternalLinkCheck(unittest.TestCase):
    """유키 요청 — 미색인 osaka-oshi.html 내부 링크 읽기 점검(현 상태 고정)."""

    def test_osaka_oshi_is_in_sitemap_and_linked_from_sibling_landing_pages(self):
        sitemap = read("sitemap.xml")
        self.assertIn("<loc>%sosaka-oshi.html</loc>" % BASE, sitemap)
        for name in LANDING_FILES:
            if name == "osaka-oshi.html":
                continue
            self.assertIn('href="osaka-oshi.html"', read(name), name)
        page = read("osaka-oshi.html")
        for name in LANDING_FILES:
            if name == "osaka-oshi.html":
                continue
            self.assertIn('href="%s"' % name, page, name)
        self.assertIn('href="idol-stay.html"', page)
        self.assertIn('href="venues.html"', page)
        self.assertNotIn('rel="nofollow"', page)
        self.assertIn('<meta name="robots" content="index,follow">', page)


if __name__ == "__main__":
    unittest.main()
