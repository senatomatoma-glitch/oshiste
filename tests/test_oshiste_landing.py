"""오시스테 SEO 키워드 랜딩 페이지 검증 — 장르(1순위) → 지역(2순위) → 회장·오늘/주말.

- 페이지 존재·순서(장르가 먼저, 지역이 뒤) · 고유 title/description/canonical/OG/Twitter/GA4/GSC
- JSON-LD(CollectionPage + BreadcrumbList + ItemList of MusicEvent)가 실제 공개 데이터(오사카)와 일치
- KO/ JA 언어 분리: data-ko 에는 일본어 0건 · data-ja 에는 한글 0건 · 기본 표시 본문에도 일본어 0건
- 토글 실행 후 DOM 상당: JA 모드 표시 텍스트(회장 칩 포함)에 한글 0건 · KO 모드에 일본어 0건 · data-ko/data-ja 중첩 0건
- 하단 관련 링크: 장르/지역 라벨 그룹 내비 하나만(평면 중복 목록 없음) · 같은 내비 링크는 상단·하단 두 곲만
- 본문 내부 링크(idol-stay · venues · 회장 가이드 앵커) · 내비 순서 · 푸터 전체 페이지 링크
- sitemap.xml/robots.txt 반영과 장르 우선순위 · oshiste_sitemap 자동 lastmod 연계
- thin/doorway 방지: 모든 페이지에 실제 이벤트 1건 이상 · 내부 수집 문구·호실 번호 등 금지 문구 0

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import datetime
import json
import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_landing as landing  # noqa: E402
import oshiste_sitemap as sitemap  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

BASE = "https://oshiste.com/"
GENRE_FILES = ("osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html",
               "osaka-artist.html", "osaka-oshi.html")
AREA_FILES = ("shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html")
VENUE_FILES = ("amemura-beyond.html",)
TODAY_FILES = ("osaka-today.html",)
LANDING_FILES = GENRE_FILES + AREA_FILES + VENUE_FILES + TODAY_FILES
CORE_PAGES = ("idol-stay.html", "planner.html", "venues.html", "top.html", "board.html",
              "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html", "ads.html", "legal.html")
# sitemap.xml 순서 — 핵심 페이지(+🌟 이달의 신인 rookies.html) 다음에 SEO 랜딩.
# 2026-12-28 GSC 중복 canonical 정리 — 홈은 루트 URL("")로 등록하고, ‑ja.html 리다이렉트 스텁은 sitemap 에서 뺸다.
SITEMAP_CORE_PAGES = ("", "planner.html", "venues.html", "top.html", "board.html",
                      "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html", "rookies.html",
                      "news.html", "ranking.html", "free-live.html", "ads.html", "legal.html")
JA_ENTRY_FILES = ("osaka-today-ja.html", "idol-stay-ja.html", "rookies-ja.html", "venues-ja.html", "index-ja.html",
                  "ranking-ja.html", "free-live-ja.html")
ALL_PUBLIC = SITEMAP_CORE_PAGES + LANDING_FILES

JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
H1_RE = re.compile(r'<h1 data-ko="([^"]*)" data-ja="([^"]*)">')
TODAY_RE = re.compile(r'<div class="wrap" data-today="(\d{4}-\d{2}-\d{2})"')
CARD_RE = re.compile(r'<article class="ev-card" data-event="([^"]+)"')
MINI_RE = re.compile(r'<li class="mini-row" data-event="([^"]+)">')
GSC_TOKEN = "sYOV-07I9zbLm1mX8ibwmbPmfDalwxr930BxmKNOGNU"
GA_ID = "G-G7CJCNWMYN"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def body_of(text: str) -> str:
    return text.split("</head>", 1)[1]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


def load_json(name: str):
    return json.loads(read(name))


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, path + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, path + "[%d]" % i)
    elif isinstance(obj, str):
        yield path, obj


def visible_body_text(text: str) -> str:
    """태그·스크립트를 뺀 기본(KO) 표시 텍스트."""
    body = body_of(text)
    body = re.sub(r"<script[\s\S]*?</script>", " ", body)
    body = re.sub(r"<style[\s\S]*?</style>", " ", body)
    body = re.sub(r"<[^>]+>", " ", body)
    return body


def jsonld_of(text: str):
    blocks = LD_RE.findall(text)
    return blocks


_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}


class _LangDom(HTMLParser):
    """landing.js applyLang() 를 실행한 뒤의 표시 텍스트를 흥내 낸다.

    - [data-ko][data-ja] 요소는 data-ja(JA) / data-ko(KO) 로 textContent 가 바뀐다.
    - 그 요소 안쪽에 다른 요소가 들어 있으면 바깥 textContent 가 자식을 지우므로 중첩으로 기록한다.
    - aria-label 은 data-aria-ko/ja, img alt 는 data-alt-ko/ja 쌍으로 바뀐다.
    """

    def __init__(self, lang: str):
        super().__init__(convert_charrefs=True)
        self.lang = lang
        self.pair_text = []
        self.loose_text = []
        self.aria = []
        self.alt = []
        self.nested_pairs = []
        self.stack = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
            return
        is_pair = "data-ko" in d and "data-ja" in d
        if is_pair:
            if any(p for _, p in self.stack):
                self.nested_pairs.append((tag, d.get("data-ko", "")))
            self.pair_text.append(d.get("data-ja" if self.lang == "ja" else "data-ko", ""))
        if "data-aria-ko" in d and "data-aria-ja" in d:
            self.aria.append(d["data-aria-ja" if self.lang == "ja" else "data-aria-ko"])
        elif "aria-label" in d:
            self.aria.append(d["aria-label"])
        if tag == "img":
            if "data-alt-ko" in d and "data-alt-ja" in d:
                self.alt.append(d["data-alt-ja" if self.lang == "ja" else "data-alt-ko"])
            elif "alt" in d:
                self.alt.append(d["alt"])
        if tag not in _VOID_TAGS:
            self.stack.append((tag, is_pair))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if tag in _VOID_TAGS:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        if any(p for _, p in self.stack):
            return  # data-ko/data-ja 요소의 안쪽 글자는 토글 때 덮어써진다
        self.loose_text.append(data)

    @property
    def text(self) -> str:
        return "\n".join(self.pair_text + self.loose_text)


def simulate_lang(name: str, lang: str) -> _LangDom:
    sim = _LangDom(lang)
    sim.feed(body_of(read(name)))
    return sim


def body_attr(text: str, attr: str) -> str:
    body_tag = re.search(r'<body [^>]*>', text).group(0)
    m = re.search(r'%s="([^"]*)"' % attr, body_tag)
    return m.group(1) if m else ""


class LandingPageSetTests(unittest.TestCase):
    def test_landing_pages_exist_in_genre_then_region_order(self):
        self.assertEqual(tuple(landing.LANDING_FILES), LANDING_FILES)
        for name in LANDING_FILES:
            self.assertTrue((ROOT / name).exists(), name)
        # 장르가 1순위, 지역이 2순위 — 정의 순서가 내비 순서와 같다
        kinds = [landing.LANDING_PAGE_BY_FILE[f]["kind"] for f in LANDING_FILES]
        self.assertEqual(kinds[:5], ["genre"] * 5)
        self.assertEqual(kinds[5:8], ["area"] * 3)
        self.assertEqual(kinds[8], "venue")
        self.assertEqual(kinds[9], "today")

    def test_each_page_has_thin_content_guards_and_real_events(self):
        for name in LANDING_FILES:
            text = read(name)
            cards = CARD_RE.findall(text)
            mini = MINI_RE.findall(text)
            self.assertGreaterEqual(len(cards) + len(mini), 1, name)
            # 설명 문단 2개 이상(실제 길이 있는 문장)
            intro = text.split('class="landing-intro"', 1)[1].split("</section>", 1)[0]
            self.assertGreaterEqual(intro.count("<p "), 2, name)
            # 내부 수집 문구·금지 문구·안전 가드
            for banned in ("포털 자동 수집", "ポータル自動収集", "우리 숙소", "막차", "짐 박스",
                           "BEGIN:VCALENDAR", "아이돌라이브포타루",
                           "공식 스케줄 자동 수집", "公式スケジュール自動収集"):
                self.assertNotIn(banned, text, (name, banned))
            self.assertEqual(idol.public_safety_violations(text), [], name)


class LandingHeadMetaTests(unittest.TestCase):
    def test_titles_and_descriptions_are_unique_and_korean_only(self):
        titles, descs = {}, {}
        self.assertEqual(len(LANDING_FILES), 10)
        for name in LANDING_FILES:
            head = head_of(read(name))
            title = TITLE_RE.search(head).group(1)
            desc = meta(head, "name", "description")
            self.assertTrue(title and title.strip(), name)
            self.assertTrue(desc, name)
            self.assertGreaterEqual(len(desc), 40, name)
            self.assertLessEqual(len(desc), 160, name)
            self.assertIsNone(JA.search(desc), (name, desc))
            titles.setdefault(title, []).append(name)
            descs.setdefault(desc, []).append(name)
        self.assertTrue(all(len(v) == 1 for v in titles.values()), titles)
        self.assertTrue(all(len(v) == 1 for v in descs.values()), descs)

    def test_head_social_canonical_pwa_analytics_meta(self):
        for name in LANDING_FILES:
            text = read(name)
            head = head_of(text)
            title = TITLE_RE.search(head).group(1)
            desc = meta(head, "name", "description")
            self.assertEqual(meta(head, "name", "robots"), "index,follow", name)
            self.assertEqual(meta(head, "property", "og:type"), "website", name)
            self.assertEqual(meta(head, "property", "og:title"), title, name)
            self.assertEqual(meta(head, "name", "twitter:title"), title, name)
            self.assertEqual(meta(head, "property", "og:description"), desc, name)
            self.assertEqual(meta(head, "name", "twitter:description"), desc, name)
            self.assertEqual(meta(head, "name", "twitter:card"), "summary_large_image", name)
            self.assertEqual(meta(head, "property", "og:site_name"), "오시스테 (推しステ)", name)
            self.assertEqual(meta(head, "property", "og:locale"), "ko_KR", name)
            self.assertEqual(meta(head, "property", "og:locale:alternate"), "ja_JP", name)
            self.assertEqual(meta(head, "name", "author"), "오시스테 (Oshiste)", name)
            self.assertIn('<link rel="canonical" href="%s%s">' % (BASE, name), head, name)
            self.assertEqual(meta(head, "property", "og:url"), BASE + name, name)
            self.assertEqual(meta(head, "property", "og:image"), BASE + "assets/og-image.png", name)
            self.assertEqual(meta(head, "name", "twitter:image"), BASE + "assets/og-image.png", name)
            self.assertIn('<link rel="manifest" href="manifest.webmanifest">', head, name)
            self.assertIn('<link rel="apple-touch-icon" sizes="180x180" '
                          'href="assets/icons/apple-touch-icon.png">', head, name)
            self.assertEqual(meta(head, "name", "theme-color"), "#F2789B", name)
            self.assertIn('<link rel="stylesheet" href="assets/landing.css', head, name)
            self.assertIn('<script src="assets/landing.js', text, name)
            # GA4 · GSC
            self.assertEqual(text.count("googletagmanager.com/gtag/js?id=%s" % GA_ID), 1, name)
            self.assertEqual(head.count(GA_ID), 2, name)
            # 2026-12-27 P1: send_page_view:false + site_language 를 실은 직접 page_view.
            self.assertIn("gtag('config', '%s');" % GA_ID, head, name)
            self.assertIn("gtag('set', 'send_page_view', false);", head, name)
            self.assertIn("gtag('event', 'page_view', { site_language:", head, name)
            self.assertEqual(head.count("gtag('config',"), 1, name)
            self.assertEqual(head.count("gtag('event', 'page_view'"), 1, name)
            self.assertIn('<meta name="google-site-verification" content="%s" />' % GSC_TOKEN, head, name)
            self.assertEqual(text.count("google-site-verification"), 1, name)
            self.assertNotIn("GTM-K8HPQCZF", text, name)
            self.assertIn('id="lang-toggle"', body_of(text), name)
            self.assertIn('<html lang="ko" data-lang="ko">', text, name)


class LandingJsonLdTests(unittest.TestCase):
    def setUp(self):
        self.planner = load_json("data/idol_planner_events.json")
        self.by_id = {e["id"]: e for e in self.planner["events"]}

    def test_jsonld_graph_matches_real_osaka_events(self):
        for name in LANDING_FILES:
            text = read(name)
            blocks = jsonld_of(text)
            self.assertEqual(len(blocks), 1, name)
            doc = json.loads(blocks[0])
            self.assertEqual(doc.get("@context"), "https://schema.org", name)
            graph = doc.get("@graph") or []
            self.assertEqual([n.get("@type") for n in graph],
                             ["WebSite", "CollectionPage", "BreadcrumbList", "ItemList"], name)
            site, page, crumb, lst = graph
            page_url = BASE + name
            self.assertEqual(site["@id"], BASE + "idol-stay.html#website", name)
            self.assertEqual(site["url"], BASE + "idol-stay.html", name)
            self.assertEqual(page["@id"], page_url + "#webpage", name)
            self.assertEqual(page["url"], page_url, name)
            self.assertEqual(page["name"], TITLE_RE.search(head_of(text)).group(1), name)
            self.assertEqual(page["description"], meta(head_of(text), "name", "description"), name)
            self.assertEqual(page["inLanguage"], ["ko", "ja"], name)  # T-375: KO+JA 토글 페이지
            self.assertEqual(page["isPartOf"], {"@id": BASE + "idol-stay.html#website"}, name)
            self.assertEqual(page["breadcrumb"], {"@id": page_url + "#breadcrumb"}, name)
            self.assertEqual(page["mainEntity"], {"@id": page_url + "#events"}, name)
            self.assertEqual(crumb["@id"], page_url + "#breadcrumb", name)
            items = crumb["itemListElement"]
            self.assertEqual([i["position"] for i in items], [1, 2], name)
            self.assertEqual(items[0]["item"], BASE + "idol-stay.html", name)
            self.assertEqual(items[1]["item"], page_url, name)
            h1_ko, h1_ja = H1_RE.search(text).groups()
            self.assertEqual(items[1]["name"], h1_ko, name)
            self.assertIsNone(JA.search(h1_ko), (name, h1_ko))
            self.assertIsNone(HANGUL.search(h1_ja), (name, h1_ja))

            self.assertEqual(lst["@id"], page_url + "#events", name)
            self.assertEqual(lst["numberOfItems"], len(lst["itemListElement"]), name)
            self.assertGreaterEqual(lst["numberOfItems"], 1, name)
            self.assertEqual([e["position"] for e in lst["itemListElement"]],
                             list(range(1, lst["numberOfItems"] + 1)), name)
            for entry in lst["itemListElement"]:
                ev = entry["item"]
                self.assertEqual(ev["@type"], "MusicEvent", name)
                self.assertTrue(ev["@id"].startswith(page_url + "#event-"), name)
                eid = ev["@id"].rsplit("#event-", 1)[1]
                self.assertIn(eid, self.by_id, (name, eid))
                real = self.by_id[eid]
                self.assertEqual(real["region"], "osaka", (name, eid))  # 오사카 일정만
                # 자정 넘김 공연은 실제 종료 시각(endAt) 기준으로 판정한다(2027-01-01: chika-cd-20261231 end=12-31 · endAt=1/1 01:20).
                self.assertTrue(str(real.get("endAt") or real["end"])[:10] >= self.planner["generatedAt"][:10], (name, eid))
                self.assertEqual(ev["name"], landing._event_name(real), (name, eid))
                self.assertTrue(ev["startDate"].startswith(real["start"]), (name, eid))
                self.assertTrue(ev["endDate"].startswith(real["end"] or real["start"]), (name, eid))
                self.assertEqual(ev["location"]["@type"], "MusicVenue", name)
                self.assertEqual(ev["location"]["name"], real["venueKo"].strip(), (name, eid))
                self.assertEqual(ev["performer"]["@type"], "MusicGroup", name)
                self.assertEqual(ev["performer"]["name"], real["artistKo"].strip(), (name, eid))
                self.assertEqual(ev["eventAttendanceMode"],
                                 "https://schema.org/OfflineEventAttendanceMode", name)
                self.assertEqual(ev["eventStatus"], "https://schema.org/EventScheduled", name)
                # url 은 공식 링크만. 제3자 집계 사이트(idol-live.net·idolgenba.com 등)는 넣지 않는다.
                detail = real.get("detailUrl") or ""
                if detail and not landing.is_aggregator_url(detail):
                    self.assertEqual(ev.get("url"), detail, (name, eid))
                else:
                    self.assertNotIn("url", ev, (name, eid))
                self.assertNotIn("idol-live.net", json.dumps(ev), (name, eid))
                self.assertNotIn("idolgenba.com", json.dumps(ev), (name, eid))

    def test_event_jsonld_has_console_recommended_fields(self):
        # Search Console 이벤트 구조화 데이터 권장 항목(2026-12-24): location.address·image·description·offers·organizer
        for name in LANDING_FILES:
            doc = json.loads(jsonld_of(read(name))[0])
            lst = doc["@graph"][-1]
            for entry in lst["itemListElement"]:
                ev = entry["item"]
                eid = ev["@id"].rsplit("#event-", 1)[1]
                addr = ev["location"]["address"]
                self.assertEqual(addr["@type"], "PostalAddress", (name, eid))
                self.assertEqual(addr["addressCountry"], "JP", (name, eid))
                if "streetAddress" not in addr and "addressRegion" not in addr:
                    # 주소도 도도부현도 확인 못 하는 회장(복수 지역 표기 등)은 국가만 — 주소를 지어내지 않는다
                    self.assertEqual(addr, {"@type": "PostalAddress", "addressCountry": "JP"}, (name, eid))
                self.assertEqual(ev["image"], BASE + "assets/og-image.png", (name, eid))
                self.assertTrue(ev["description"].strip(), (name, eid))
                self.assertEqual(ev["organizer"]["@type"], "Organization", (name, eid))
                self.assertTrue(ev["organizer"]["name"].strip(), (name, eid))
                real = self.by_id[eid]
                self.assertEqual(ev["organizer"]["name"], real.get("organizerName") or real["artistKo"].strip(), (name, eid))
                if real.get("organizerUrl"):
                    self.assertEqual(ev["organizer"].get("url"), real["organizerUrl"], (name, eid))
                else:
                    self.assertNotIn("url", ev["organizer"], (name, eid))
                url = real.get("ticketUrl") or real.get("detailUrl") or ""
                official_url = "" if landing.is_aggregator_url(url) else url
                price = real.get("priceJpy")
                if official_url or price is not None:
                    self.assertIn("offers", ev, (name, eid))
                    self.assertEqual(ev["offers"]["@type"], "Offer", (name, eid))
                    if official_url:
                        self.assertEqual(ev["offers"].get("url"), official_url, (name, eid))
                    else:
                        self.assertNotIn("url", ev["offers"], (name, eid))
                    if price is not None:
                        self.assertEqual(ev["offers"]["price"], price, (name, eid))
                        self.assertEqual(ev["offers"]["priceCurrency"], "JPY", (name, eid))
                    # availability: 매진 표기가 확인된 이벤트만 SoldOut, 확인 안 되면 넣지 않는다.
                    if real.get("soldOut"):
                        self.assertEqual(ev["offers"]["availability"],
                                         "https://schema.org/SoldOut", (name, eid))
                    else:
                        self.assertNotIn("availability", ev["offers"], (name, eid))
                    # validFrom: 실제 판매 개시일 데이터가 있을 때만(동기화 기준일을 지어 넣지 않는다).
                    if real.get("validFrom"):
                        self.assertEqual(ev["offers"].get("validFrom"), real["validFrom"], (name, eid))
                        self.assertLessEqual(ev["offers"]["validFrom"], real["start"], (name, eid))
                    else:
                        self.assertNotIn("validFrom", ev["offers"], (name, eid))
                else:
                    self.assertNotIn("offers", ev, (name, eid))

    def test_jsonld_ko_strings_have_no_japanese_except_alternate_name(self):
        for name in LANDING_FILES:
            doc = json.loads(jsonld_of(read(name))[0])
            for path, value in walk(doc):
                if "alternateName" in path:
                    continue
                self.assertIsNone(JA.search(value), (name, path, value[:80]))


class LandingLanguageTests(unittest.TestCase):
    def test_static_ko_ja_pairs_are_language_pure(self):
        for name in LANDING_FILES:
            text = read(name)
            body = body_of(text)
            ko = re.findall(r'data-ko="([^"]*)"', body)
            ja = re.findall(r'data-ja="([^"]*)"', body)
            self.assertEqual(len(ko), len(ja), name)
            self.assertGreater(len(ko), 60, name)
            for value in ko:
                self.assertIsNone(JA.search(value), (name, "data-ko", value[:80]))
            for value in ja:
                self.assertIsNone(HANGUL.search(value), (name, "data-ja", value[:80]))

    def test_default_visible_body_has_no_japanese(self):
        for name in LANDING_FILES:
            text = visible_body_text(read(name))
            self.assertIsNone(JA.search(text), (name, JA.findall(text)[:5]))

    def test_body_title_ja_and_desc_ja_are_hangul_free(self):
        for name in LANDING_FILES:
            body_tag = re.search(r'<body [^>]*>', read(name)).group(0)
            for attr in ("data-title-ja", "data-desc-ja"):
                m = re.search(r'%s="([^"]*)"' % attr, body_tag)
                self.assertIsNotNone(m, (name, attr))
                self.assertTrue(m.group(1).strip(), (name, attr))
                self.assertIsNone(HANGUL.search(m.group(1)), (name, attr, m.group(1)[:80]))
            for attr in ("data-title-ko", "data-desc-ko"):
                m = re.search(r'%s="([^"]*)"' % attr, body_tag)
                self.assertIsNotNone(m, (name, attr))
                self.assertIsNone(JA.search(m.group(1)), (name, attr, m.group(1)[:80]))

    def test_landing_js_toggles_ko_ja_with_existing_keys(self):
        js = read("assets/landing.js")
        for needle in ('LANG_PREF = "pref:lang"', 'LANG_ALT = "oshiste_lang"',
                       'document.querySelectorAll("[data-ko][data-ja]")',
                       'document.documentElement.setAttribute("lang", lang)',
                       'document.getElementById("lang-toggle")', 'queryParam("lang")'):
            self.assertIn(needle, js, needle)
        self.assertIsNone(HANGUL.search(re.sub(r"/\*[\s\S]*?\*/", "", js)))
        self.assertEqual(idol.public_safety_violations(js), [])

    def test_landing_js_swaps_aria_and_alt_pairs(self):
        js = read("assets/landing.js")
        for needle in ('[data-aria-ko][data-aria-ja]', '"aria-label"',
                       'img[data-alt-ko][data-alt-ja]', '"alt"'):
            self.assertIn(needle, js, needle)

    def test_landing_css_keeps_site_palette_and_fonts(self):
        css = read("assets/landing.css")
        for needle in ("#FFFDFB", "#F2789B", "#A8E6CF", "#4E9C86" if False else "#2E7D64",
                       "Hiragino Maru Gothic ProN", ".footer-card", ".hero-board", ".lang-btn",
                       ".genre-strip" if False else ".landing-nav", ".ev-card"):
            self.assertIn(needle, css, needle)
        self.assertEqual(idol.public_safety_violations(css), [])


class LandingToggleRegressionTests(unittest.TestCase):
    """2026-12-24 회귀: JA 모드 회장 칩 한글 섞임 · 하단 관련 링크 중복."""

    def test_ja_toggle_simulation_has_zero_hangul_on_all_pages(self):
        for name in LANDING_FILES:
            sim = simulate_lang(name, "ja")
            self.assertEqual(sim.nested_pairs, [], name)
            text = sim.text
            self.assertGreater(len(text), 200, name)
            self.assertIsNone(HANGUL.search(text), (name, HANGUL.findall(text)[:5]))
            for value in sim.aria + sim.alt:
                self.assertIsNone(HANGUL.search(value), (name, value))
            text_src = read(name)
            for attr in ("data-title-ja", "data-desc-ja"):
                value = body_attr(text_src, attr)
                self.assertTrue(value.strip(), (name, attr))
                self.assertIsNone(HANGUL.search(value), (name, attr, value[:80]))

    def test_ko_toggle_simulation_has_zero_japanese_on_all_pages(self):
        for name in LANDING_FILES:
            sim = simulate_lang(name, "ko")
            self.assertEqual(sim.nested_pairs, [], name)
            text = sim.text
            self.assertIsNone(JA.search(text), (name, JA.findall(text)[:5]))
            for value in sim.aria + sim.alt:
                self.assertIsNone(JA.search(value), (name, value))
            text_src = read(name)
            for attr in ("data-title-ko", "data-desc-ko"):
                value = body_attr(text_src, attr)
                self.assertIsNone(JA.search(value), (name, attr, value[:80]))

    def test_venue_chips_toggle_to_japanese_names(self):
        guides = load_json("data/venue_guides.json")
        planner = load_json("data/idol_planner_events.json")
        known_ja = {str(e.get("venueJa") or "").strip() for e in planner["events"]}
        known_ja |= {str(v.get("nameJa") or "").strip() for v in guides.get("venues") or []}
        known_ja.discard("")
        name_pair = re.compile(r'<(?:a|span) [^>]*?data-ko="([^"]*)" data-ja="([^"]*)"[^>]*>([^<]*)</(?:a|span)>')
        seen_chips = 0
        for name in LANDING_FILES:
            text = read(name)
            m = re.search(r'<ul class="venue-chips">([\s\S]*?)</ul>', text)
            if not m:
                # 회장 칩 섹션은 장르·지역 페이지에만 있고, 회장 가이드·오늘 페이지에는 없다
                self.assertIn(landing.LANDING_PAGE_BY_FILE[name]["kind"], ("venue", "today"), name)
                continue
            chips = re.findall(r'<li class="venue-chip">([\s\S]*?)</li>', m.group(1))
            self.assertGreaterEqual(len(chips), 1, name)
            for chip in chips:
                seen_chips += 1
                pm = name_pair.match(chip)
                self.assertIsNotNone(pm, (name, chip[:120]))
                ko, ja, shown = pm.groups()
                self.assertTrue(ko.strip() and ja.strip(), (name, chip[:120]))
                self.assertEqual(shown, ko, (name, chip[:120]))
                self.assertIsNone(JA.search(ko), (name, ko))
                self.assertIsNone(HANGUL.search(ja), (name, ko, ja))
                self.assertIn(ja, known_ja, (name, ko, ja))
            self.assertEqual(m.group(1).count('class="venue-cnt" data-ko="'), len(chips), name)
        self.assertGreater(seen_chips, 30)

    def test_osaka_kpop_venue_chips_from_live_capture_are_japanese(self):
        text = read("osaka-kpop.html")
        for ko, ja in (("교세라돔 오사카", "京セラドーム大阪"),
                       ("고릴라 홀 오사카", "GORILLA HALL OSAKA"),
                       ("그랜드 큐브 오사카", "グランキューブ大阪（大阪国際会議場）"),
                       ("얀마 스타디움 나가이", "ヤンマースタジアム長居")):
            self.assertIn('data-ko="%s" data-ja="%s"' % (ko, ja), text, ko)
        sim = simulate_lang("osaka-kpop.html", "ja")
        for ja in ("京セラドーム大阪", "GORILLA HALL OSAKA", "グランキューブ大阪（大阪国際会議場）",
                   "ヤンマースタジアム長居"):
            self.assertIn(ja, sim.text, ja)
            self.assertGreaterEqual(sim.text.count(ja), 2, ja)  # 회장 칩 + 카드/문단에도 보인다

    def test_related_section_has_single_labeled_nav_without_duplicates(self):
        nav_hrefs = [it.get("href") or it["file"] for it in list(landing.GENRE_NAV) + list(landing.AREA_NAV)]
        for name in LANDING_FILES:
            text = read(name)
            body = body_of(text)
            self.assertNotIn("related-chips", body, name)  # 평면 중복 칩 목록 제거
            related = body.split('id="related"', 1)[1].split("</section>", 1)[0]
            self.assertIn('id="nav-genre-bottom"', related, name)
            self.assertIn('id="nav-area-bottom"', related, name)
            self.assertLess(related.index('id="nav-genre-bottom"'),
                            related.index('id="nav-area-bottom"'), name)
            hrefs = re.findall(r'<a [^>]*href="([^"]+)"', related)
            self.assertEqual(len(hrefs), len(set(hrefs)), (name, hrefs))  # 관련 링크 중복 0
            self.assertEqual(hrefs, nav_hrefs, name)  # 모든 장르·지역 링크가 딱 한 번씩, 장르 먼저
            for needle in ('data-ja="すべて"', 'data-ja="アニメ・2.5D"', 'data-ja="推し活"',
                           'data-ja="アメリカ村 BEYOND"', 'data-ja="今日・週末"'):
                self.assertIn(needle, related, (name, needle))
            # 같은 내비 링크는 상단 내비 + 하단 관련 링크, 두 곳에만 나온다
            for href in nav_hrefs:
                self.assertEqual(body.count('href="%s"' % href), 2, (name, href))
            # 상단·하단 내비 id 가 겹치지 않게 페이지 안 id 중복 0
            ids = re.findall(r'\sid="([^"]+)"', text)
            dups = sorted({i for i in ids if ids.count(i) > 1})
            self.assertEqual(dups, [], (name, dups))

    def test_day_head_wraps_date_in_span_so_toggle_keeps_count(self):
        for name in GENRE_FILES + AREA_FILES + VENUE_FILES:
            text = read(name)
            for m in re.finditer(r'<h3 class="day-head">([\s\S]*?)</h3>', text):
                inner = m.group(1)
                self.assertTrue(inner.startswith('<span data-ko='), (name, inner[:100]))
                self.assertIn('<span class="day-cnt" data-ko=', inner, name)


class LandingDataBindingTests(unittest.TestCase):
    def setUp(self):
        self.planner = load_json("data/idol_planner_events.json")
        self.guides = load_json("data/venue_guides.json")
        self.by_id = {e["id"]: e for e in self.planner["events"]}

    def _today(self, text: str) -> datetime.date:
        return datetime.date.fromisoformat(TODAY_RE.search(text).group(1))

    def test_cards_and_jsonld_are_the_real_osaka_events_for_that_day(self):
        for name in LANDING_FILES:
            text = read(name)
            today = self._today(text)
            page = landing.LANDING_PAGE_BY_FILE[name]
            expected = [e["id"] for e in landing.filter_events(self.planner["events"], page, today)]
            self.assertTrue(expected, name)
            cards = CARD_RE.findall(text)
            mini = MINI_RE.findall(text)
            lst = json.loads(jsonld_of(text)[0])["@graph"][-1]
            listed = [e["item"]["@id"].rsplit("#event-", 1)[1] for e in lst["itemListElement"]]
            if page["kind"] == "today":
                # 오늘은 카드, 내일·주말은 컴팩트 목록. 셋의 합집합이 listed
                sat, sun = landing._weekend_days(today)
                tomorrow = today + datetime.timedelta(days=1)
                evs = landing.filter_events(self.planner["events"], page, today)
                t_ids = {e["id"] for e in evs if landing._overlaps(e, today)}
                tm_ids = {e["id"] for e in evs if landing._overlaps(e, tomorrow)}
                w_ids = {e["id"] for e in evs if (landing._overlaps(e, sat) or landing._overlaps(e, sun))
                         and not landing._overlaps(e, today)}
                self.assertEqual(set(cards), t_ids, name)
                self.assertTrue(tm_ids <= set(mini), name)
                self.assertTrue((w_ids - t_ids - tm_ids) <= set(mini), name)
                self.assertEqual(set(listed), t_ids | tm_ids | w_ids, name)
                self.assertEqual(len(listed), len(set(listed)), name)
            else:
                self.assertEqual(listed, expected, name)  # JSON-LD = 그 날 기준 실제 일정
                self.assertEqual(cards, expected, name)
                self.assertTrue(set(mini) <= set(expected), name)

    def test_genre_pages_are_osaka_only_and_keyword_targeted(self):
        keywords = {
            "osaka-kpop.html": ("K-POP", "大阪 K-POP ライブ"),
            "osaka-jidol.html": ("일본 아이돌", "大阪 日本アイドル"),
            "osaka-chika-idol.html": ("지하아이돌", "大阪 地下アイドル"),
            "osaka-artist.html": ("아티스트", "大阪 アーティスト"),
            "osaka-oshi.html": ("오시카츠", "大阪 推し活"),
        }
        for name, (ko_word, ja_keyword) in keywords.items():
            text = read(name)
            page = landing.LANDING_PAGE_BY_FILE[name]
            today = self._today(text)
            evs = landing.filter_events(self.planner["events"], page, today)
            self.assertGreaterEqual(len(evs), 1, name)
            self.assertTrue(all(e["region"] == "osaka" for e in evs), name)
            self.assertTrue(all(e["catKo"] == ko_word for e in evs), name)
            h1_ko, h1_ja = H1_RE.search(text).groups()
            self.assertIn(ko_word, h1_ko, name)
            self.assertIn(ja_keyword, h1_ja, name)

    def test_region_pages_are_osaka_only(self):
        for name in AREA_FILES + VENUE_FILES:
            text = read(name)
            page = landing.LANDING_PAGE_BY_FILE[name]
            evs = landing.filter_events(self.planner["events"], page, self._today(text))
            self.assertGreaterEqual(len(evs), 1, name)
            self.assertTrue(all(e["region"] == "osaka" for e in evs), name)
            self.assertTrue(all(e["region"] == "osaka" for e in evs), name)

    def test_beyond_venue_page_carries_official_guide_info(self):
        text = read("amemura-beyond.html")
        guide = next(v for v in self.guides["venues"] if v["id"] == "americamura-beyond")
        for needle in (guide["nameKo"], guide["addressKo"], guide["accessSummaryKo"],
                       guide["stations"][0]["stationKo"], guide["lockers"]["summaryKo"],
                       guide["tips"]["entryKo"][0], guide["officialUrl"], guide["accessUrl"],
                       'href="venues.html#americamura-beyond"'):
            self.assertIn(needle, text.replace("&amp;", "&"), needle[:40])
        self.assertIn("id=\"venue-guide\"", text)

    def test_venue_guide_links_use_real_slugs(self):
        text = read("shinsaibashi-idol.html")
        self.assertIn('href="venues.html#americamura-beyond"', text)
        self.assertIn('href="venues.html#americamura-drop"', text)

    def test_generation_is_deterministic_and_matches_checked_in_files(self):
        # 기준일은 체크인된 페이지의 data-today(= 그 페이지를 만든 날). 날짜를 상수로 박으면
        # 자정을 넘겨 동기화가 페이지를 새 날짜로 다시 만드는 순간 테스트가 깨진다.
        m = re.search(r'data-today="(\d{4}-\d{2}-\d{2})"', read("osaka-kpop.html"))
        self.assertTrue(m, "data-today missing in osaka-kpop.html")
        today = datetime.date.fromisoformat(m.group(1))
        docs = landing.build_all(self.planner["events"], today, None, self.guides,
                                 guide_slug=idol.venue_guide_slug)
        again = landing.build_all(self.planner["events"], today, None, self.guides,
                                  guide_slug=idol.venue_guide_slug)
        self.assertEqual(list(docs), list(LANDING_FILES))
        self.assertEqual(docs, again)
        # 체크인된 페이지는 같은 날 기준 재생성 결과와 정확히 같다(생성기 = 파일).
        for name in LANDING_FILES:
            self.assertEqual(read(name), docs[name], name)

    def test_no_page_is_built_when_a_page_has_no_events(self):
        # 오사카 일정이 하나도 없으면 빈 랜딩을 만들지 않는다
        self.assertEqual(landing.build_all([], datetime.date(2026, 12, 24), None, self.guides,
                                           guide_slug=idol.venue_guide_slug), {})


class LandingNavigationTests(unittest.TestCase):
    def test_nav_puts_genre_before_region_on_every_page(self):
        for name in LANDING_FILES:
            text = read(name)
            g = text.index('id="nav-genre"')
            a = text.index('id="nav-area"')
            self.assertLess(g, a, name)
            genre_block = text[g:a]
            area_block = text[a:text.index("</nav>", a)]
            for f in GENRE_FILES:
                self.assertIn('href="%s"' % f, genre_block, (name, f))
            for f in AREA_FILES + VENUE_FILES + TODAY_FILES:
                self.assertIn('href="%s"' % f, area_block, (name, f))
            # 애니·2.5D 는 오사카 일정이 없어 랜딩 대신 메인 필터로 연결한다
            self.assertIn('href="idol-stay.html?cat=character"', genre_block, name)
            # 현재 페이지는 aria-current 로 표시된다
            self.assertIn('aria-current="page"', text, name)

    def test_footer_links_every_public_page_and_legal(self):
        for name in LANDING_FILES:
            body = body_of(read(name))
            footer = body.split('class="footer-card"', 1)[1]
            for page in CORE_PAGES:
                href = "legal.html#" if page == "legal.html" else page
                self.assertIn('href="%s' % href, footer, (name, page))
            for anchor in ("terms", "privacy", "tokushoho"):
                self.assertIn('href="legal.html#%s"' % anchor, body, (name, anchor))
            hero = body.split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
            for href in ("idol-stay.html", "venues.html", "planner.html", "top.html"):
                self.assertIn('href="%s"' % href, hero, (name, href))

    def test_related_links_point_to_genre_filter_and_other_pages(self):
        text = read("osaka-kpop.html")
        related = text.split('id="related"', 1)[1].split("</section>", 1)[0]
        self.assertIn('href="idol-stay.html?cat=all"', related)
        self.assertIn('href="osaka-chika-idol.html"', related)
        self.assertIn('href="shinsaibashi-idol.html"', related)
        # 장르가 지역보다 먼저
        self.assertLess(related.index("osaka-chika-idol.html"), related.index("shinsaibashi-idol.html"))

    def test_existing_pages_link_to_landing_pages_genre_first(self):
        for name in ("venues.html", "top.html", "planner.html", "config/idol_stay_template.html"):
            text = read(name)
            for f in LANDING_FILES:
                self.assertIn('href="%s"' % f, text, (name, f))
            for f in GENRE_FILES:
                self.assertLess(text.index('href="%s"' % f),
                                text.index('href="shinsaibashi-idol.html"'), (name, f))
        for name in ("idol-stay.html", "venues.html", "top.html", "planner.html"):
            self.assertIn('href="osaka-kpop.html"', read(name), name)


class LandingRobotsSitemapTests(unittest.TestCase):
    NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

    def test_robots_allows_every_landing_page(self):
        robots = read("robots.txt")
        for name in LANDING_FILES:
            self.assertIn("Allow: /%s" % name, robots, name)
        self.assertIn("Allow: /assets/", robots)

    def test_sitemap_lists_landing_pages_after_core_pages_genre_first(self):
        import xml.etree.ElementTree as ET
        root = ET.fromstring(read("sitemap.xml"))
        urls = root.findall("sm:url", self.NS)
        locs = [u.findtext("sm:loc", namespaces=self.NS) for u in urls]
        self.assertEqual(locs, [BASE + p for p in ALL_PUBLIC])
        prio = {u.findtext("sm:loc", namespaces=self.NS).rsplit("/", 1)[-1]:
                float(u.findtext("sm:priority", namespaces=self.NS)) for u in urls}
        # 장르 페이지가 지역 페이지보다 위(같거나 높은 우선순위)
        self.assertGreaterEqual(min(prio[f] for f in GENRE_FILES),
                                max(prio[f] for f in AREA_FILES + VENUE_FILES + TODAY_FILES))
        for f in GENRE_FILES:
            self.assertGreater(prio[f], prio["legal.html"], f)
        for u in urls:
            lastmod = u.findtext("sm:lastmod", namespaces=self.NS)
            self.assertRegex(lastmod, r"^\d{4}-\d{2}-\d{2}$")

    def test_sitemap_data_driven_pairs_include_landing_pages(self):
        pairs = dict(sitemap.DATA_DRIVEN_PAGES)
        for f in LANDING_FILES:
            self.assertIn(f, pairs, f)
            self.assertTrue(pairs[f].endswith("data/idol_planner_events.json"), f)
        # planner JSON 의 generatedAt 이 새 날짜면 랜딩 lastmod 도 따라 오른다
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp) / "sitemap.xml"
            sample = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                      '  <url>\n    <loc>https://oshiste.com/osaka-kpop.html</loc>\n'
                      '    <lastmod>2026-12-20</lastmod>\n    <changefreq>daily</changefreq>\n'
                      '    <priority>0.9</priority>\n  </url>\n</urlset>\n')
            tmp_path.write_text(sample, encoding="utf-8")
            data = Path(tmp) / "planner.json"
            data.write_text(json.dumps({"generatedAt": "2026-12-25T00:10:00+09:00"}), encoding="utf-8")
            self.assertTrue(sitemap.sync_sitemap(datetime.date(2026, 12, 25),
                                                 sitemap_path=str(tmp_path),
                                                 pairs=(("osaka-kpop.html", str(data)),)))
            last = sitemap.page_lastmods(tmp_path.read_text(encoding="utf-8"))
            self.assertEqual(last["osaka-kpop.html"], "2026-12-25")


class CollectorTourFilterTests(unittest.TestCase):
    """2026-12-27: 라이브하우스 자동 수집 투어명('공식 스케줄 자동 수집')도 내부 문구로 보고 숨긴다."""

    def test_meaningful_tour_drops_auto_collector_phrases(self):
        for tour in ("아메리카무라 DROP 공식 스케줄 자동 수집", "心斎橋VARON 공식 스케줄 자동 수집",
                     "アメリカ村 DROP 公式スケジュール自動収集", "전국 아이돌 일정 포털 자동 수집 (TicketDive)"):
            ev = {"tourKo": tour, "tourJa": tour, "artistKo": "LuvHz 単独公演", "artistJa": "LuvHz 単独公演"}
            self.assertEqual(landing._meaningful_tour(ev), "", tour)
            self.assertEqual(landing._tour_ja(ev), "", tour)
        # 2026-12-27 #107877 새 출처 표기(출처: X / 出典：X · {회장} 공식 스케줄)도 카드 부제목으로 싣지 않는다
        for ko, ja in (("출처: TicketDive", "出典：TicketDive"), ("출처: 아이돌 현장", "出典：アイドル現場"),
                       ("아메리카무라 DROP 공식 스케줄", "アメリカ村 DROP 公式スケジュール")):
            ev = {"tourKo": ko, "tourJa": ja, "artistKo": "LuvHz 単独公演", "artistJa": "LuvHz 単独公演"}
            self.assertEqual(landing._meaningful_tour(ev), "", ko)
            self.assertEqual(landing._tour_ja(ev), "", ja)
        # 진짜 투어명은 그대로 남는다
        ev = {"tourKo": "全国ツアー 2027", "tourJa": "全国ツアー 2027",
              "artistKo": "LuvHz", "artistJa": "LuvHz"}
        self.assertEqual(landing._meaningful_tour(ev), "全国ツアー 2027")


if __name__ == "__main__":
    unittest.main()
