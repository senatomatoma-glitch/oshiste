"""Offline checks for the Oshiste legal page, footers and SEO basics.

No network, no Sheets, no iCal. Only repository files.
"""
import datetime
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

BASE = "https://oshiste.com/"
PUBLIC_PAGES = ("idol-stay.html", "planner.html", "venues.html", "top.html", "board.html",
                "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html",
                "rookies.html", "news.html", "ranking.html", "free-live.html", "ads.html", "legal.html",
                # SEO 키워드 랜딩 — 장르(1순위) → 지역(2순위) → 오늘/주말 (sitemap 순서와 동일)
                "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html",
                "osaka-artist.html", "osaka-oshi.html",
                "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html", "amemura-beyond.html",
                "osaka-today.html")
# sitemap.xml 끝에 붙는 일본어 전용 OGP 진입 스텁 7장 — robots 에서는 크롤러( X 카드)를 허용하지만,
# 2026-12-28 GSC 중복 canonical 정리 뒤로는 색인 대상이 아니라 sitemap 에 넣지 않는다.
JA_ENTRY_PAGES = ("osaka-today-ja.html", "idol-stay-ja.html", "rookies-ja.html", "venues-ja.html", "index-ja.html",
                  "ranking-ja.html", "free-live-ja.html")
# 2026-12-28 이후 sitemap: 홈은 루트 URL(""), 본문 페이지 idol-stay.html 은 중복이라 뺐다.
SITEMAP_PAGES = ("",) + tuple(p for p in PUBLIC_PAGES if p != "idol-stay.html")
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def parse_robots():
    rules = {"allow": [], "disallow": [], "sitemap": [], "agents": []}
    for raw in read("robots.txt").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = [part.strip() for part in line.split(":", 1)]
        key = key.lower()
        if key == "user-agent":
            rules["agents"].append(value)
        elif key in rules:
            rules[key].append(value)
    return rules


def _robots_match(rule: str, path: str) -> bool:
    """robots 규칙 매칭 — 끝의 '$'는 경로 끝 고정(정확 일치)."""
    if rule.endswith("$"):
        return path == rule[:-1]
    return path.startswith(rule)


def robots_allows(rules, path: str) -> bool:
    """Longest-prefix match, Allow wins ties (RFC 9309)."""
    best_len = -1
    verdict = True
    for rule in rules["allow"]:
        if _robots_match(rule, path) and len(rule) >= best_len:
            best_len = len(rule)
            verdict = True
    for rule in rules["disallow"]:
        if _robots_match(rule, path) and len(rule) > best_len:
            best_len = len(rule)
            verdict = False
    return verdict


class LegalPageTests(unittest.TestCase):
    def setUp(self):
        self.html = read("legal.html")
        self.head = head_of(self.html)
        self.body = self.html.split("</head>", 1)[1]

    def test_three_sections_and_anchors(self):
        for anchor in ("terms", "privacy", "tokushoho"):
            self.assertIn('id="%s"' % anchor, self.body)
            self.assertIn('href="#%s"' % anchor, self.body)
        self.assertEqual(self.body.count("<!-- =============================="), 3)

    def test_terms_cover_service_nature_anti_resale_and_liability(self):
        self.assertIn("결제를 직접 받지 않습니다", self.html)
        self.assertIn("チケット不正転売禁止法", self.html)
        self.assertIn("무단 스크래핑", self.html)
        self.assertIn("위조·허위 정보", self.html)
        self.assertIn("외부 공연의 변경·연기·취소", self.html)
        self.assertIn("팬 간 거래", self.html)
        self.assertIn("제3자가 개설한 모금", self.html)

    def test_privacy_covers_collection_purpose_private_json_and_affiliate(self):
        for phrase in ("이름, 주소, 우편번호, 전화번호, SNS 핸들", "이용 목적",
                       "공개 JSON(data/*.json)", "절대 노출하지 않습니다",
                       "해당 아이돌 팀", "삭제를 요청할 수 있습니다",
                       "제휴 링크(PR)", "쿠키", "Klook", "Airalo", "Yesim"):
            self.assertIn(phrase, self.html)

    def test_tokushoho_marks_service_as_intake_only_and_no_fake_contact(self):
        self.assertIn("판매자·결제 대행자가 아닌 정보·접수 창구", self.html)
        self.assertIn("특정상거래법", self.html)
        # Unconfirmed phone number stays a placeholder.
        self.assertIn("확정 후 기재 예정", self.html)
        # Only the user-confirmed public inquiry email is published (KO/JA label + mailto link).
        self.assertIn('data-ko="공개 문의 메일:" data-ja="公開お問い合わせメール："', self.html)
        self.assertIn('<a href="mailto:senatomatoma@gmail.com">senatomatoma@gmail.com</a>', self.html)
        # Any other address or extra mailto link would be a made-up/personal contact.
        emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", self.html)
        self.assertEqual(set(emails), {"senatomatoma@gmail.com"})
        self.assertEqual(len(emails), 2)  # mailto href + visible link text
        self.assertEqual(self.html.count("mailto:"), 1)
        # Phone contact is still unconfirmed: no tel link, no phone-number digits invented.
        self.assertNotIn("tel:", self.html)
        self.assertNotRegex(self.html, r"0\d{1,4}-\d{1,4}-\d{3,4}")

    def test_oshite_style_logo_font_and_ko_ja_toggle(self):
        self.assertIn('src="assets/oshiste-mark.png"', self.body)
        self.assertIn("Hiragino Maru Gothic ProN", self.head)
        self.assertIn("#FFFDFB", self.head)
        self.assertIn("#F2789B", self.head)
        self.assertIn("#A8E6CF", self.head)
        self.assertIn('id="lang-toggle"', self.body)
        self.assertIn('data-ko="', self.body)
        self.assertIn('data-ja="', self.body)
        # Every KO/JA pair must be complete so applyLang never blanks a label.
        ko = len(re.findall(r'data-ko="[^"]+"', self.body))
        ja = len(re.findall(r'data-ja="[^"]+"', self.body))
        self.assertEqual(ko, ja)
        self.assertGreater(ko, 50)

    def test_legal_head_meta(self):
        self.assertIn('<meta name="robots" content="index,follow">', self.head)
        self.assertIn('<link rel="canonical" href="%slegal.html">' % BASE, self.head)
        self.assertIn('<meta property="og:type" content="website">', self.head)
        self.assertIn('<meta property="og:url" content="%slegal.html">' % BASE, self.head)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', self.head)
        desc = re.search(r'<meta name="description" content="([^"]+)">', self.head)
        self.assertIsNotNone(desc)
        self.assertGreaterEqual(len(desc.group(1)), 40)


class FooterLinkTests(unittest.TestCase):
    def _assert_legal_links(self, text: str):
        for anchor in ("terms", "privacy", "tokushoho"):
            self.assertIn('href="legal.html#%s"' % anchor, text)

    def test_board_footer_links_and_i18n_keys(self):
        html = read("board.html")
        self._assert_legal_links(html)
        for key in ("legalTerms", "legalPrivacy", "legalTokushoho"):
            self.assertIn(key + ":", html)

    def test_shop_and_groupbuy_footer_links(self):
        for name in ("shop.html", "groupbuy.html"):
            html = read(name)
            self._assert_legal_links(html)
            self.assertIn('data-ko="이용약관" data-ja="利用規約"', html)

    def test_idol_stay_template_footer_links(self):
        tpl = read("config/idol_stay_template.html")
        self._assert_legal_links(tpl)
        self.assertIn('data-ko="이용약관" data-ja="利用規約"', tpl)

    def test_planner_footer_links_and_public_pages_link_to_planner(self):
        planner = read("planner.html")
        self._assert_legal_links(planner)
        self.assertIn('data-ko="이용약관" data-ja="利用規約"', planner)
        # 8개 공개 페이지 + idol-stay 템플릿 모두 플래너로 가는 링크가 있다.
        for name in ("config/idol_stay_template.html", "idol-stay.html", "venues.html", "top.html", "board.html",
                     "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html", "ads.html", "legal.html"):
            self.assertIn('href="planner.html"', read(name), name)

    def test_every_public_page_links_to_venues_and_top10(self):
        for name in ("config/idol_stay_template.html", "idol-stay.html", "planner.html", "venues.html", "top.html",
                     "board.html", "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html",
                     "ads.html", "legal.html"):
            html = read(name)
            if name != "venues.html":
                self.assertIn('href="venues.html', html, name)
            if name != "top.html":
                self.assertIn('href="top.html"', html, name)


class HeadMetaTests(unittest.TestCase):
    def _check_page(self, name: str, page: str = None):
        page = page or name
        head = head_of(read(name))
        self.assertIn('<meta name="robots" content="index,follow">', head, name)
        canonical = BASE if page == "idol-stay.html" else BASE + page
        self.assertIn('<link rel="canonical" href="%s">' % canonical, head, name)
        self.assertIn('<meta property="og:url" content="%s%s">' % (BASE, page), head, name)
        self.assertIn('<meta property="og:type" content="website">', head, name)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', head, name)
        desc = re.search(r'<meta name="description" content="([^"]+)">', head)
        self.assertIsNotNone(desc, name)
        self.assertGreaterEqual(len(desc.group(1)), 40, name)
        self.assertLessEqual(len(desc.group(1)), 160, name)

    def test_board_shop_groupbuy_meta(self):
        for name in ("board.html", "shop.html", "groupbuy.html"):
            self._check_page(name)

    def test_planner_meta_and_tokens(self):
        self._check_page("planner.html")
        html = read("planner.html")
        head = head_of(html)
        self.assertIn("Hiragino Maru Gothic ProN", read("assets/planner.css"))  # JA 폰트
        self.assertIn("#FFFDFB", read("assets/planner.css"))
        self.assertIn("#F2789B", read("assets/planner.css"))
        self.assertIn("#A8E6CF", read("assets/planner.css"))
        self.assertIn('src="assets/oshiste-mark.png"', html)
        self.assertIn('id="lang-toggle"', html)
        self.assertIn('assets/planner.js', html)
        self.assertIn('assets/planner.css', html)
        ko = len(re.findall(r'data-ko="[^"]+"', html))
        ja = len(re.findall(r'data-ja="[^"]+"', html))
        self.assertEqual(ko, ja)
        self.assertGreater(ko, 15)
        self.assertEqual(idol.public_safety_violations(html), [])
        self.assertEqual(idol.public_safety_violations(read("assets/planner.js")), [])

    def test_venues_and_top_meta_and_tokens(self):
        for page, css in (("venues.html", "assets/venues.css"), ("top.html", "assets/top.css")):
            self._check_page(page)
            html = read(page)
            css_text = read(css)
            self.assertIn("Hiragino Maru Gothic ProN", css_text)
            self.assertIn("ヒラギノ丸ゴ ProN", css_text)  # JA 폰트
            self.assertIn("#FFFDFB", css_text)
            self.assertIn("#F2789B", css_text)
            self.assertIn("#A8E6CF", css_text)
            self.assertIn('src="assets/oshiste-mark.png"', html)
            self.assertIn('id="lang-toggle"', html)
            self.assertIn("assets/%s.js" % page.split(".")[0], html)
            self.assertIn(css, html)
            ko = len(re.findall(r'data-ko="[^"]+"', html))
            ja = len(re.findall(r'data-ja="[^"]+"', html))
            self.assertEqual(ko, ja)
            self.assertGreater(ko, 10)
            self.assertEqual(idol.public_safety_violations(html), [])
            self.assertEqual(idol.public_safety_violations(read("assets/%s.js" % page.split(".")[0])), [])
            for anchor in ("terms", "privacy", "tokushoho"):
                self.assertIn('href="legal.html#%s"' % anchor, html)

    def test_idol_stay_template_head_meta_and_render_keeps_them(self):
        tpl = read("config/idol_stay_template.html")
        self._check_page("config/idol_stay_template.html", "idol-stay.html")
        self.assertEqual(idol.public_safety_violations(tpl), [])
        self.assertIn('<meta name="description"', head_of(tpl))
        self.assertIn("<title>", head_of(tpl))
        # Render keeps the head meta once and survives the public safety guard.
        import datetime
        av = [{
            "id": "ev-1", "status": "open",
            "stay": {"checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1},
            "freeCount": 0, "freeRooms": [],
            "bookingUrl": None, "nearbySearchUrl": None,
        }]
        ev = {
            "id": "ev-1", "cat": "kpop", "catLabel": "K-POP", "region": "osaka", "regionLabel": "난바",
            "nook": True, "artist": "ARTIST", "tour": "TOUR", "venue": "VENUE",
            "start": "2027-01-03", "end": "2027-01-03", "dateLabel": "2027.1.3(일)",
            "time": "18:00", "ticketNote": "note", "tipTitle": "tip", "tip": "tip",
            "transit": "transit", "overlapNote": None,
            "stay": {"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04",
                     "nights": 1, "adults": 2},
            "searchQuery": "Namba Osaka Japan", "search": "artist tour venue",
        }
        page = idol.render_page(tpl, [ev], av, datetime.date(2026, 12, 22), "2026-12-22 10:00 JST")
        self.assertEqual(page.count('rel="canonical"'), 1)
        self.assertEqual(page.count('name="robots"'), 1)
        self.assertIn('<meta property="og:url" content="%sidol-stay.html">' % BASE, page)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', page)
        self.assertIn('href="legal.html#terms"', page)
        self.assertEqual(idol.public_safety_violations(page), [])


class RobotsSitemapTests(unittest.TestCase):
    def test_root_index_redirects_to_idol_stay(self):
        html = read("index.html")
        head = head_of(html)
        self.assertIn('<meta http-equiv="refresh" content="0; url=idol-stay.html">', head)
        # 2026-12-28 GSC 중복 canonical 정리 — Google  선택인 루트 / 가 canonical
        self.assertIn('<link rel="canonical" href="%s">' % BASE, head)
        self.assertNotIn('hreflang="ja"', head)
        self.assertIn('<meta name="robots" content="index,follow">', head)
        self.assertIn('href="idol-stay.html" lang="ko"', html)
        self.assertIn('href="idol-stay.html" lang="ja"', html)
        # 루트/index.html이 robots.txt의 Disallow에 막히지 않아야 한다.
        rules = parse_robots()
        self.assertTrue(robots_allows(rules, "/"))
        self.assertTrue(robots_allows(rules, "/index.html"))

    def test_robots_allows_only_public_oshite_and_blocks_internal(self):
        rules = parse_robots()
        self.assertIn("*", rules["agents"])
        self.assertIn(BASE + "sitemap.xml", rules["sitemap"])
        # 커스텀 도메인(https://oshiste.com/) 루트 기준 경로 — 프로젝트 사이트 접두사(/oshiste/) 금지
        self.assertNotIn("/oshiste/", read("robots.txt"))
        for page in PUBLIC_PAGES:
            self.assertTrue(robots_allows(rules, "/" + page), page)
        for page in JA_ENTRY_PAGES:
            self.assertTrue(robots_allows(rules, "/" + page), page)
        for data in ("data/board.json", "data/shop.json", "data/groupbuys.json",
                     "data/idol_availability.json", "data/idol_events.json",
                     "data/idol_events_auto.json", "data/idol_teams.json"):
            self.assertTrue(robots_allows(rules, "/" + data), data)
        self.assertTrue(robots_allows(rules, "/assets/oshiste-mark.png"))
        for private in ("config/nook_listings.json", "scripts/sync_idol_stay.py",
                        "tests/test_idol_stay.py", "docs/board-sync.md",
                        "miniapp/idol-stay/index.html", ".github/workflows/oshiste-sync.yml"):
            self.assertFalse(robots_allows(rules, "/" + private), private)
        joined = "\n".join(rules["disallow"])
        for named in ("/config/", "/scripts/", "/tests/", "/docs/", "/miniapp/", "/.github/"):
            self.assertIn(named, joined)

    def test_sitemap_lists_public_pages_with_fresh_lastmod(self):
        root = ET.fromstring(read("sitemap.xml"))
        urls = root.findall("sm:url", NS)
        locs = [u.findtext("sm:loc", namespaces=NS) for u in urls]
        self.assertEqual(len(locs), len(SITEMAP_PAGES))
        self.assertEqual(locs, [BASE + page for page in SITEMAP_PAGES])
        # ‑ja 스텁은 sitemap 에 없다
        for name in JA_ENTRY_PAGES:
            self.assertNotIn(BASE + name, locs, name)
        # lastmod 는 sync_idol_stay.py 가 데이터·페이지 변경에 맞춰 자동으로 올린다(고정 날짜 하드코딩 금지).
        # 날짜 형식은 YYYY-MM-DD, 하한은 SEO 최적화 배포일, 상한은 오늘(JST).
        today_jst = datetime.datetime.now(
            datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
        for url in urls:
            lastmod = url.findtext("sm:lastmod", namespaces=NS)
            self.assertRegex(lastmod, r"^\d{4}-\d{2}-\d{2}$")
            self.assertGreaterEqual(lastmod, "2026-12-23")
            self.assertLessEqual(lastmod, today_jst)
        raw = read("sitemap.xml")
        for private in ("index.html", "living.html", "docs/", "config/", "scripts/", "work/"):
            self.assertNotIn(private, raw)


if __name__ == "__main__":
    unittest.main()
