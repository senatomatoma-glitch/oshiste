"""오시스테 완성도 마감 1·2번 검증 — PWA(매니페스트·아이콘·head 연결) · 초기 표시 최적화 ·
전용 공유 썸네일(og-image) · JSON-LD 구조화 데이터(WebSite·ItemList·MusicEvent·EventVenue).

표준 라이브러리만 쓴다(CI 는 cryptography 만 설치한다). PNG 는 헤더+IDAT 를 직접 풀어 검사한다.
"""
import datetime
import json
import re
import struct
import sys
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML (테스트 헬퍼)
    from _oshiste_page import full_idol_stay_html as _full_page
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html as _full_page

BASE = "https://oshiste.com/"
OG_URL = BASE + "assets/og-image.png"
PUBLIC_PAGES = ("idol-stay.html", "planner.html", "venues.html", "top.html", "board.html",
                "oshi-board.html", "shop.html", "groupbuy.html", "anniversary.html",
                "ads.html", "legal.html",
                # SEO 키워드 랜딩 — 장르(1순위) → 지역(2순위) → 오늘/주말 (sitemap 순서와 동일)
                "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html",
                "osaka-artist.html", "osaka-oshi.html",
                "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html", "amemura-beyond.html",
                "osaka-today.html")
TEMPLATE = "config/idol_stay_template.html"
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
MARK_START = "<!-- OSHISTE_JSONLD_START:%s -->"
MARK_END = "<!-- OSHISTE_JSONLD_END:%s -->"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def load_json(name: str):
    return json.loads(read(name))


def walk_strings(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, path + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, path + "[%d]" % i)
    elif isinstance(obj, str):
        yield path, obj


def png_chunks(path: Path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError("not a PNG: %s" % path)
    pos = 8
    ihdr = None
    idat = b""
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
    return ihdr, idat


def png_info(path: Path):
    ihdr, _ = png_chunks(path)
    w, h, depth, color, _comp, _filt, _interlace = ihdr
    return {"width": w, "height": h, "depth": depth, "color": color}


def decode_png_rgb(path: Path):
    """8-bit RGB 비인터레이스 PNG → (w, h, rows[bytearray]). 검사 전용 최소 디코더."""
    ihdr, idat = png_chunks(path)
    w, h, depth, color, _comp, _filt, interlace = ihdr
    if (depth, color, interlace) != (8, 2, 0):
        return None
    data = zlib.decompress(idat)
    bpp = 3
    stride = w * bpp
    rows = []
    prev = bytearray(stride)
    p = 0
    for _y in range(h):
        ft = data[p]
        p += 1
        line = bytearray(data[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        rows.append(line)
        prev = line
    return w, h, rows


def pixel_at(rows, x, y):
    return tuple(rows[y][x * 3:x * 3 + 3])


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest = load_json("manifest.webmanifest")

    def test_manifest_core_fields(self):
        m = self.manifest
        self.assertEqual(m["name"], "오시스테 (Oshiste)")
        self.assertEqual(m["short_name"], "오시스테")
        self.assertEqual(m["start_url"], "./idol-stay.html")
        self.assertEqual(m["display"], "standalone")
        self.assertEqual(m["background_color"], "#FFFDFB")
        self.assertEqual(m["theme_color"], "#F2789B")
        self.assertEqual(m.get("scope"), "./")
        self.assertEqual(m.get("lang"), "ko")

    def test_manifest_icons_exist_with_exact_sizes_and_no_transparency(self):
        icons = {i["sizes"]: i for i in self.manifest["icons"] if i.get("purpose") == "any"}
        self.assertIn("192x192", icons)
        self.assertIn("512x512", icons)
        self.assertEqual(icons["192x192"]["src"], "assets/icons/icon-192.png")
        self.assertEqual(icons["512x512"]["src"], "assets/icons/icon-512.png")
        self.assertTrue(any(i.get("purpose") == "maskable" and i["sizes"] == "512x512"
                            for i in self.manifest["icons"]))
        for src, size in (("assets/icons/icon-192.png", 192),
                          ("assets/icons/icon-512.png", 512),
                          ("assets/icons/apple-touch-icon.png", 180)):
            path = ROOT / src
            self.assertTrue(path.exists(), src)
            info = png_info(path)
            self.assertEqual((info["width"], info["height"]), (size, size), src)
            # color type 2 = RGB(알파 없음) → 투명 여백 0
            self.assertEqual(info["color"], 2, src)
            self.assertEqual(info["depth"], 8, src)

    def test_icons_are_opaque_brand_background_with_centered_character(self):
        bg = (255, 253, 251)  # #FFFDFB
        for src, size in (("assets/icons/icon-192.png", 192),
                          ("assets/icons/icon-512.png", 512),
                          ("assets/icons/apple-touch-icon.png", 180)):
            decoded = decode_png_rgb(ROOT / src)
            self.assertIsNotNone(decoded, src)
            w, h, rows = decoded
            self.assertEqual((w, h), (size, size), src)
            # 네 모서리는 정확히 #FFFDFB (투명 여백·다른 배경 없음)
            for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
                self.assertEqual(pixel_at(rows, x, y), bg, (src, x, y))
            # 중앙에는 캐릭터가 있다 — 한가운데 픽셀이 배경색과 다르다
            mid = pixel_at(rows, w // 2, h // 2)
            self.assertNotEqual(mid, bg, src)
            # 캐릭터(배경·핑크 받침·프레임보다 어두운 픽셀)의 경계 상자가 이미지 중앙
            # 정렬돼 있고 아이콘 크기의 절반 이상을 채운다.
            xs, ys = [], []
            for y in range(h):
                row = rows[y]
                for x in range(w):
                    r, g, b = row[x * 3], row[x * 3 + 1], row[x * 3 + 2]
                    if min(r, g, b) < 205:
                        xs.append(x)
                        ys.append(y)
            self.assertTrue(xs, "%s: 캐릭터가 보이지 않는다" % src)
            cx = (min(xs) + max(xs)) / 2
            cy = (min(ys) + max(ys)) / 2
            self.assertLess(abs(cx - w / 2), w * 0.05, (src, cx))
            self.assertLess(abs(cy - h / 2), h * 0.05, (src, cy))
            self.assertGreaterEqual(max(xs) - min(xs), w * 0.5, src)
            self.assertGreaterEqual(max(ys) - min(ys), h * 0.5, src)
            self.assertLessEqual(max(xs) - min(xs), w * 0.9, src)

    def test_no_service_worker_cache_trap(self):
        # GitHub Pages 수시 갱신 사이트 — 잘못된 SW 캐시를 남기지 않도록 이번 배포는 SW 를 넣지 않는다.
        for name in PUBLIC_PAGES + (TEMPLATE,):
            text = read(name)
            self.assertNotIn("serviceWorker.register", text, name)
            self.assertNotIn("navigator.serviceWorker", text, name)


class OgImageTests(unittest.TestCase):
    def test_og_image_dimensions_and_format(self):
        path = ROOT / "assets/og-image.png"
        self.assertTrue(path.exists())
        info = png_info(path)
        self.assertEqual((info["width"], info["height"]), (1200, 630))
        self.assertEqual(info["color"], 2)  # RGB(알파 없음)
        self.assertGreater(path.stat().st_size, 20000)

    def test_og_and_icon_urls_are_served_by_robots(self):
        rules = {"allow": [], "disallow": []}
        for raw in read("robots.txt").splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, val = [p.strip() for p in line.split(":", 1)]
            if key.lower() in rules:
                rules[key.lower()].append(val)

        def allowed(path):
            best, ok = -1, True
            for rule in rules["allow"]:
                if path.startswith(rule) and len(rule) >= best:
                    best, ok = len(rule), True
            for rule in rules["disallow"]:
                if path.startswith(rule) and len(rule) > best:
                    best, ok = len(rule), False
            return ok

        for path in ("/manifest.webmanifest", "/assets/og-image.png",
                     "/assets/icons/icon-192.png", "/assets/icons/icon-512.png",
                     "/assets/icons/apple-touch-icon.png"):
            self.assertTrue(allowed(path), path)
        # 커스텀 도메인 루트 기준 — 프로젝트 사이트 시절 /oshiste/ 경로를 남기면 안 된다
        self.assertNotIn("/oshiste/", read("robots.txt"))

class HeadConnectionTests(unittest.TestCase):
    def _check_head(self, head: str, name: str):
        self.assertIn('<link rel="manifest" href="manifest.webmanifest">', head, name)
        self.assertIn('<link rel="apple-touch-icon" sizes="180x180" '
                      'href="assets/icons/apple-touch-icon.png">', head, name)
        self.assertIn('<meta name="theme-color" content="#F2789B">', head, name)
        self.assertIn('<meta property="og:image" content="%s">' % OG_URL, head, name)
        self.assertIn('<meta name="twitter:image" content="%s">' % OG_URL, head, name)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', head, name)
        self.assertEqual(head.count('rel="manifest"'), 1, name)
        self.assertEqual(head.count('name="theme-color"'), 1, name)

    def test_all_public_pages_have_manifest_icon_theme_and_og_image(self):
        for name in PUBLIC_PAGES:
            self._check_head(head_of(read(name)), name)

    def test_template_head_has_pwa_and_og_meta(self):
        head = head_of(read(TEMPLATE))
        self._check_head(head, TEMPLATE)
        self.assertIn("<!--IDOL_JSONLD-->", head)

    def test_index_redirect_also_has_pwa_meta(self):
        head = head_of(read("index.html"))
        self._check_head(head, "index.html")

    def test_no_page_still_points_og_image_at_old_wordmark(self):
        for name in PUBLIC_PAGES + ("index.html", TEMPLATE):
            self.assertNotIn("assets/oshiste-wordmark.png", read(name), name)


class InitialRenderOptimizationTests(unittest.TestCase):
    def setUp(self):
        self.tpl = read(TEMPLATE)
        self.page = read("idol-stay.html")

    def test_content_visibility_css_and_pager_markup_in_template_and_page(self):
        for name, text in ((TEMPLATE, self.tpl), ("idol-stay.html", self.page)):
            self.assertRegex(text, r"\.ticket:not\(\[hidden\]\)\s*\{\s*content-visibility:\s*auto;",
                             name)
            self.assertIn("contain-intrinsic-size: auto 300px;", text, name)
            self.assertIn('id="pager"', text, name)
            self.assertIn('id="load-more"', text, name)
            self.assertIn('data-ko="더 보기" data-ja="もっと見る"', text, name)
            self.assertIn("const PAGE_SIZE = 40;", text, name)
            self.assertIn("pageLimit += PAGE_SIZE;", text, name)
            self.assertIn("function refreshPager()", text, name)
            self.assertIn("function currentFilterKey()", text, name)
            self.assertIn("lastFilterKey", text, name)

    def test_pager_labels_ko_ja_are_language_pure(self):
        for ko, ja in (("더 보기", "もっと見る"),
                       ("더 보기 (", "もっと見る (残り"),):
            self.assertIn(ko, self.tpl)
            self.assertIn(ja, self.tpl)
        self.assertIn('"더 보기 (" + remaining + "건 남음)"', self.tpl)
        self.assertIn('"もっと見る (残り" + remaining + "件)"', self.tpl)
        self.assertIsNone(JA.search("더 보기 (12건 남음)"))
        self.assertIsNone(HANGUL.search("もっと見る (残り12件)"))

    def test_generated_page_keeps_all_605_cards_in_dom(self):
        # ① 경량화 이후에도 '인라인 + 지연 로딩 청크' 카드 전체 수 = 공개 이벤트(플래너 JSON) 수
        full = _full_page()
        cards = re.findall(r'<article class="ticket[^"]*"', full)
        # 카드 DOM 수 = 공개 이벤트(플래너 JSON) 수 — 매일 수집·날짜 롤오프로 변하는 수치라 고정하지 않는다
        planner = load_json("data/idol_planner_events.json")
        self.assertEqual(len(cards), len(planner["events"]))
        self.assertGreaterEqual(len(cards), 200)
        # 첫 화면 HTML 에 인라인으로 싣는 카드는 40장(첫 페이지)뿐 — 나머지는 청크 JSON 으로 지연 로딩
        inline = re.findall(r'<article class="ticket[^"]*"', self.page)
        self.assertEqual(len(inline), 40)
        self.assertIn('id="idol-card-index"', self.page)
        self.assertIn("function requestChunk(", self.page)
        # pager 마크업은 카드 목록 밖(#list 바깥) — 카드 DOM 을 건드리지 않는다
        self.assertLess(self.page.index('id="list"'), self.page.index('id="pager"'))
        self.assertLess(self.page.index('id="pager"'), self.page.index('</body>'))

    def test_pager_fires_on_filter_change_and_follows_language_toggle(self):
        # 필터 상태가 바뀌면 40장으로 되돌리고, 언어 전환 때도 버튼 문구를 다시 쓴다.
        self.assertIn("if (filterKey !== lastFilterKey) {\n        lastFilterKey = filterKey;\n        pageLimit = PAGE_SIZE;\n      }", self.tpl)
        self.assertIn('if (typeof refreshPager === "function") refreshPager();', self.tpl)
        # 기존 동작(제휴 스트립 동적 배치·월별 건수·찜 카운트)은 그대로 남아 있다
        for needle in ("function layoutAffiliateStrips()", "const STRIP_AFTER_POSITIONS = [4, 10, 18];",
                       "updateMonthCounts();\n      updateChipCounts();",
                       "ensureChipCounts();\n    syncFavsAndFilter();",
                       "statFavEl.textContent = String(favCount);",
                       "emptyEl.hidden = matched > 0;"):
            self.assertIn(needle, self.tpl, needle)


class JsonLdParseTests(unittest.TestCase):
    def _blocks(self, name):
        return LD_RE.findall(read(name))

    def test_each_page_has_parseable_json_ld(self):
        for name in ("idol-stay.html", "venues.html", "top.html"):
            blocks = self._blocks(name)
            self.assertEqual(len(blocks), 1, name)
            doc = json.loads(blocks[0])
            self.assertEqual(doc.get("@context"), "https://schema.org", name)
        # 템플릿은 자리표시자로 두고 render_page 가 실제 스크립트를 만든다
        self.assertNotIn("application/ld+json", read(TEMPLATE))
        self.assertIn("<!--IDOL_JSONLD-->", read(TEMPLATE))

    def test_idol_stay_jsonld_website_and_top10_real_music_events(self):
        doc = json.loads(self._blocks("idol-stay.html")[0])
        graph = doc.get("@graph") or []
        types = [node.get("@type") for node in graph]
        self.assertIn("WebSite", types)
        self.assertIn("ItemList", types)
        site = next(n for n in graph if n.get("@type") == "WebSite")
        self.assertEqual(site["url"], BASE + "idol-stay.html")
        self.assertEqual(site["name"], "오시스테 (Oshiste)")
        self.assertIn("推しステ", site["alternateName"])
        self.assertEqual(site["inLanguage"], ["ko", "ja"])

        lst = next(n for n in graph if n.get("@type") == "ItemList")
        self.assertLessEqual(lst["numberOfItems"], 10)
        self.assertEqual(lst["numberOfItems"], len(lst["itemListElement"]))
        self.assertEqual([e["position"] for e in lst["itemListElement"]],
                         list(range(1, lst["numberOfItems"] + 1)))

        planner = {e["id"]: e for e in load_json("data/idol_planner_events.json")["events"]}
        top_doc = load_json("data/oshiste_top10.json")
        top_by_id = {e["eventId"]: e for e in top_doc["events"]}
        top_ids = list(top_by_id)
        seen = set()
        for entry in lst["itemListElement"]:
            ev = entry["item"]
            self.assertEqual(ev["@type"], "MusicEvent")
            self.assertTrue(ev["@id"].startswith(BASE + "idol-stay.html#event-"))
            eid = ev["@id"].rsplit("#event-", 1)[1]
            self.assertIn(eid, planner, eid)  # 실제 idol_planner_events.json 기반
            self.assertIn(eid, top_ids, eid)
            self.assertNotIn(eid, seen)
            seen.add(eid)
            real = top_by_id[eid]
            self.assertEqual(ev["name"], idol._jsonld_event_name(real), eid)
            self.assertTrue(ev["startDate"].startswith(real["start"]), eid)
            self.assertTrue(ev["endDate"].startswith(real["end"]), eid)
            self.assertEqual(ev["location"]["@type"], "MusicVenue")
            self.assertEqual(ev["location"]["name"], real["venueKo"], eid)
            self.assertEqual(ev["performer"]["name"], real["artistKo"], eid)
            self.assertEqual(ev["eventAttendanceMode"],
                             "https://schema.org/OfflineEventAttendanceMode")
            self.assertEqual(ev["eventStatus"], "https://schema.org/EventScheduled")
            self.assertEqual(planner[eid]["start"], real["start"], eid)
        self.assertEqual(len(seen), 10)

    def test_venues_jsonld_lists_35_real_event_venues_with_addresses(self):
        doc = json.loads(self._blocks("venues.html")[0])
        self.assertEqual(doc["@type"], "ItemList")
        venues = load_json("data/venue_guides.json")["venues"]
        self.assertEqual(doc["numberOfItems"], 35)
        self.assertEqual(len(doc["itemListElement"]), 35)
        self.assertEqual([e["position"] for e in doc["itemListElement"]], list(range(1, 36)))
        self.assertEqual([e["item"]["name"] for e in doc["itemListElement"]],
                         [v["nameKo"] for v in venues])
        for entry, real in zip(doc["itemListElement"], venues):
            ev = entry["item"]
            self.assertEqual(ev["@type"], "EventVenue")
            self.assertEqual(ev["url"], real["officialUrl"])
            self.assertEqual(ev["alternateName"], real["nameJa"])
            addr = ev["address"]
            self.assertEqual(addr["@type"], "PostalAddress")
            self.assertEqual(addr["addressCountry"], "JP")
            m = re.match(r"^〒?(\d{3}-\d{4})\s+(.+)$", real["addressKo"])
            if m:
                self.assertEqual(addr["postalCode"], m.group(1))
                self.assertEqual(addr["streetAddress"], m.group(2))
            else:
                self.assertEqual(addr["streetAddress"], real["addressKo"])
                self.assertNotIn("postalCode", addr)
            # 회장 이름·주소는 실제 값 그대로 (가짜 데이터 없음)
            self.assertTrue(ev["name"] and addr["streetAddress"])
        self.assertEqual(len({e["item"]["name"] for e in doc["itemListElement"]}), 35)

    def test_top_jsonld_lists_10_real_music_events_with_dates_and_venues(self):
        doc = json.loads(self._blocks("top.html")[0])
        self.assertEqual(doc["@type"], "ItemList")
        top_events = load_json("data/oshiste_top10.json")["events"]
        self.assertEqual(doc["numberOfItems"], 10)
        self.assertEqual(len(doc["itemListElement"]), 10)
        self.assertEqual([e["position"] for e in doc["itemListElement"]], list(range(1, 11)))
        for entry, real in zip(doc["itemListElement"], top_events):
            ev = entry["item"]
            self.assertEqual(ev["@type"], "MusicEvent")
            self.assertEqual(ev["@id"], BASE + "top.html#event-" + real["eventId"])
            self.assertEqual(ev["name"], idol._jsonld_event_name(real))
            self.assertTrue(ev["startDate"].startswith(real["start"]), real["eventId"])
            self.assertTrue(ev["endDate"].startswith(real["end"]), real["eventId"])
            self.assertEqual(ev["location"]["name"], real["venueKo"])
            self.assertEqual(ev["performer"]["name"], real["artistKo"])
            self.assertRegex(ev["startDate"], r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:00\+09:00)?$")
            # url 은 공식 링크만. 제3자 집계 사이트(idol-live.net 등)는 넣지 않는다.
            detail = real.get("detailUrl") or ""
            if detail and not idol.is_aggregator_url(detail):
                self.assertEqual(ev["url"], detail)
            else:
                self.assertNotIn("url", ev)
            self.assertNotIn("idol-live.net", json.dumps(ev), real["eventId"])
            self.assertNotIn("idolgenba.com", json.dumps(ev), real["eventId"])

    def test_event_jsonld_has_console_recommended_fields(self):
        # Search Console 이벤트 구조화 데이터 권장 항목(2026-12-24): location.address·image·description·offers·organizer
        for name in ("idol-stay.html", "top.html"):
            doc = json.loads(self._blocks(name)[0])
            items = []
            for node in doc.get("@graph") or [doc]:
                if node.get("@type") == "ItemList":
                    items += [e["item"] for e in node.get("itemListElement") or []]
            self.assertEqual(len(items), 10, name)
            top_doc = load_json("data/oshiste_top10.json")["events"]
            for ev, real in zip(items, top_doc):
                eid = real["eventId"]
                addr = ev["location"]["address"]
                self.assertEqual(addr["@type"], "PostalAddress", (name, eid))
                self.assertEqual(addr["addressCountry"], "JP", (name, eid))
                self.assertTrue(addr.get("streetAddress") or addr.get("addressRegion"), (name, eid))
                self.assertEqual(ev["image"], BASE + "assets/og-image.png", (name, eid))
                self.assertTrue(ev["description"].strip(), (name, eid))
                self.assertEqual(ev["organizer"]["@type"], "Organization", (name, eid))
                self.assertEqual(ev["organizer"]["name"], real.get("organizerName") or real["artistKo"], (name, eid))
                if real.get("organizerUrl"):
                    self.assertEqual(ev["organizer"]["url"], real["organizerUrl"], (name, eid))
                else:
                    self.assertNotIn("url", ev["organizer"], (name, eid))
                url = real.get("ticketUrl") or real.get("detailUrl") or ""
                official_url = "" if idol.is_aggregator_url(url) else url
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

    def test_offers_only_include_verified_availability_and_valid_from(self):
        # availability: 매진 표기가 확인된 이벤트(SoldOut)만, 그 밖에는 넣지 않는다(검증 안 된 InStock 금지).
        # validFrom: 실제 판매 개시일(ticketSaleStart)이 확인된 경우에만 — 사이트 동기화일을 지어 넣지 않는다.
        today = load_json("data/idol_planner_events.json")["generatedAt"][:10]
        for name in ("idol-stay.html", "top.html"):
            doc = json.loads(self._blocks(name)[0])
            items = []
            for node in doc.get("@graph") or [doc]:
                if node.get("@type") == "ItemList":
                    items += [e["item"] for e in node.get("itemListElement") or []]
            self.assertTrue(items, name)
            for ev in items:
                offer = ev.get("offers")
                if not offer:
                    continue
                self.assertIn(offer.get("availability"),
                              (None, "https://schema.org/SoldOut"),
                              (name, ev.get("@id")))
                self.assertNotEqual(offer.get("validFrom"), today, (name, ev.get("@id")))
                if offer.get("validFrom"):
                    self.assertRegex(offer["validFrom"], r"^\d{4}-\d{2}-\d{2}$", name)
                    self.assertLessEqual(offer["validFrom"], ev["startDate"][:10], (name, ev.get("@id")))
        # 실제로 매진 표기가 있는 이벤트(카운트다운 재팬 등)는 SoldOut 으로 나온다.
        top_doc = load_json("data/oshiste_top10.json")["events"]
        sold = [e["eventId"] for e in top_doc if e.get("soldOut")]
        if sold:
            doc = json.loads(self._blocks("top.html")[0])
            by_id = {e["item"]["@id"].rsplit("#event-", 1)[1]: e["item"]
                     for e in doc["itemListElement"]}
            for eid in sold:
                self.assertEqual(by_id[eid]["offers"]["availability"],
                                 "https://schema.org/SoldOut", eid)

    def test_organizer_url_uses_official_or_event_page_when_present(self):
        # organizer.url 은 데이터에 확인된 URL(팀 프로필 공식 링크·이벤트 상세)만 쓴다.
        top_doc = load_json("data/oshiste_top10.json")["events"]
        doc = json.loads(self._blocks("top.html")[0])
        items = [e["item"] for e in doc["itemListElement"]]
        with_url = 0
        for ev, real in zip(items, top_doc):
            org = ev["organizer"]
            if real.get("organizerUrl"):
                self.assertEqual(org.get("url"), real["organizerUrl"], real["eventId"])
                self.assertTrue(org["url"].startswith(("https://", "http://")), real["eventId"])
                self.assertFalse(idol.is_aggregator_url(org["url"]), real["eventId"])
                with_url += 1
            else:
                self.assertNotIn("url", org, real["eventId"])
        self.assertGreater(with_url, 0)

    def test_event_address_uses_real_venue_guide_address_only(self):
        guides = {v["id"]: v for v in load_json("data/venue_guides.json")["venues"]}
        top_events = load_json("data/oshiste_top10.json")["events"]
        doc = json.loads(self._blocks("top.html")[0])
        for entry, real in zip(doc["itemListElement"], top_events):
            addr = entry["item"]["location"]["address"]
            guide = guides.get(real.get("guideSlug") or "")
            if guide:
                raw = guide["addressKo"]
                m = re.match(r"^(\d{3}-\d{4})\s+(.+)$", raw)
                street = m.group(2) if m else raw
                self.assertEqual(addr.get("streetAddress"), street, real["eventId"])
                self.assertEqual(addr.get("addressRegion"), street.split()[0], real["eventId"])
                if m:
                    self.assertEqual(addr.get("postalCode"), m.group(1), real["eventId"])
            else:
                # 회장 가이드에 주소가 없는 회장은 도도부현·국가만 — 주소를 지어내지 않는다
                self.assertNotIn("streetAddress", addr, real["eventId"])
                self.assertTrue(addr.get("addressRegion"), real["eventId"])

    def test_json_ld_ko_strings_have_no_japanese_characters(self):
        # 한국어 페이지의 구조화 데이터 값에 일본어가 섞이지 않는다(브랜드 alternateName 은 예외).
        for name in ("idol-stay.html", "top.html"):
            doc = json.loads(self._blocks(name)[0])
            for path, s in walk_strings(doc):
                if "alternateName" in path:
                    continue
                self.assertIsNone(JA.search(s), (name, path, s))
        doc = json.loads(self._blocks("venues.html")[0])
        for path, s in walk_strings(doc):
            if "alternateName" in path:
                continue
            self.assertIsNone(JA.search(s), ("venues", path, s))

    def test_public_safety_guard_clean_for_new_pages(self):
        for name in ("idol-stay.html", "venues.html", "top.html", TEMPLATE):
            self.assertEqual(idol.public_safety_violations(read(name)), [], name)


class JsonLdRegenerationTests(unittest.TestCase):
    def test_static_pages_match_generators_and_sync_marks(self):
        top_doc = load_json("data/oshiste_top10.json")
        venue_doc = load_json("data/venue_guides.json")
        top_html = read("top.html")
        venues_html = read("venues.html")
        # 마커 블록 안이 생성기 출력과 정확히 일치 → 재생성해도 그대로 유지된다
        self.assertIn(MARK_START % "top", top_html)
        self.assertIn(MARK_END % "top", top_html)
        self.assertIn(idol.build_top_jsonld(top_doc), top_html)
        self.assertIn(MARK_START % "venues", venues_html)
        self.assertIn(MARK_END % "venues", venues_html)
        self.assertIn(idol.build_venues_jsonld(venue_doc), venues_html)
        # 이미 최신이면 update_static_jsonld 는 아무것도 바꾸지 않는다
        self.assertEqual(idol.update_static_jsonld(top_doc, venue_doc), [])

    def test_update_static_jsonld_rewrites_stale_block(self):
        top_doc = load_json("data/oshiste_top10.json")
        changed = dict(top_doc)
        changed["events"] = top_doc["events"][:3]
        html = ("<head>\n  " + MARK_START % "top" + "\n  <script type=\"application/ld+json\">"
                "{}</script>\n  " + MARK_END % "top" + "\n</head>")
        new_html = idol._replace_jsonld_block(html, "top", idol.build_top_jsonld(changed))
        self.assertIn(idol.build_top_jsonld(changed), new_html)
        self.assertNotIn("{}</script>", new_html)
        doc = json.loads(LD_RE.search(new_html).group(1))
        self.assertEqual(doc["numberOfItems"], 3)

    def test_offer_subfield_helpers_never_invent_data(self):
        # 매진 표기는 데이터 문구가 있을 때만 SoldOut.
        self.assertTrue(idol.event_sold_out({"artist": "【THANK YOU!! SOLD OUT!!】ONLY HOLY NIGHT 2026"}))
        self.assertTrue(idol.event_sold_out({"price": "1일권 ¥15,000 ※전 일정 매진"}))
        self.assertFalse(idol.event_sold_out({"artist": "Xmas LIVE", "ticketNote": "드링크 ¥700 별도"}))
        self.assertFalse(idol.event_sold_out({"artist": "숙소 조기 매진 주의"}))
        # 가격은 티켓 가격 문구만 읽고 굿즈·드링크는 티켓 가격으로 쓰지 않는다.
        self.assertEqual(idol.event_price_jpy({"ticketNote": "지정석 ¥17,000 기준"}), 17000)
        self.assertEqual(idol.event_price_jpy({"ticketNote": "전석 지정 ¥9,800"}), 9800)
        self.assertEqual(idol.event_price_jpy({"ticketNote": "일반 ¥1,000 / 전방 ¥4,000 (+1D)"}), 1000)
        self.assertIsNone(idol.event_price_jpy({"ticketNote": "레트로 한정 아트 굿즈 · ¥3,000+ 스티커 뽑기"}))
        self.assertIsNone(idol.event_price_jpy({"ticketNote": "드링크 ¥700 별도 · TicketDive 예매"}))
        self.assertIsNone(idol.event_price_jpy({"price": "ADV/DOOR ￥--/￥--（入場時別途1Drink代金¥700-必要）"}))
        # 手売(手売り)·当日加算額は基本チケット料金として読まない (T-364 GOD PHAGE 일반권 2,000엔)
        self.assertEqual(idol.event_price_jpy({"price": "特等券15,000円(前方エリア) / 一般券2,000円(後方エリア) / 当日+1,000円 / 手売1,000円/各+1D別"}), 2000)
        self.assertEqual(idol.event_price_jpy({"price": "Sチケット：¥10,000 Aチケット：¥2,000 手売りチケット：¥500別途Drink代¥700"}), 2000)
        # GOD PHAGE 상세 문구 전체(재입장·1D 안내 포함)에서도 일반권 2,000엔
        god = ("特等券15,000円(前方エリア) / 一般券2,000円(後方エリア) / 当日+1,000円 / "
               "手売1,000円/各+1D別 / 再入場可能(1D/将官0D)")
        self.assertEqual(idol.parse_min_jpy_price(god), 2000)
        self.assertEqual(idol.event_price_jpy({"price": god}), 2000)
        # 前売·当日의 정상 가격은 그대로 읽는다(当日+ 가산이 아닌 경우)
        self.assertEqual(idol.parse_min_jpy_price("FIRST CLASS¥5,000 一般¥3,500 当日¥4,000"), 3500)
        self.assertEqual(idol.parse_min_jpy_price("前売：￥2500 当日：￥3000 （1D別）"), 2500)
        # organizer.url: 공식 링크 → 팀 프로필 링크 → sourceUrl → detailUrl → ticketUrl → 없음
        links = idol._team_link_lookup({"teamx": {"name": "TeamX", "links": {"x": "https://x.com/teamx"}}})
        self.assertEqual(idol.event_organizer_url({"artist": "TeamX", "detailUrl": "https://example.test/e"}, links),
                         "https://x.com/teamx")
        self.assertEqual(idol.event_organizer_url({"artist": "Other", "detailUrl": "https://example.test/e"}, links),
                         "https://example.test/e")
        self.assertEqual(idol.event_organizer_url({"artistLinks": [{"site": "https://official.test/"}]}, links),
                         "https://official.test/")
        self.assertEqual(idol.event_organizer_url({"artist": "Other"}, links), "")
        # 제3자 집계 사이트(idol-live.net·idolgenba.com·idolwatch.jp)는 organizer.url 로 쓰지 않는다.
        self.assertTrue(idol.is_aggregator_url("https://idol-live.net/events/82591"))
        self.assertTrue(idol.is_aggregator_url("https://idolgenba.com/events/x"))
        self.assertTrue(idol.is_aggregator_url("https://idolwatch.jp/x"))
        self.assertFalse(idol.is_aggregator_url("https://radiocrazy.fm/ticket/"))
        self.assertEqual(idol.event_organizer_url({"artist": "Other", "detailUrl": "https://idol-live.net/events/1"}), "")
        self.assertEqual(idol.event_organizer_url({"artist": "Other", "detailUrl": "https://idolgenba.com/events/x"}), "")
        self.assertEqual(idol.event_organizer_url({"artist": "Other", "detailUrl": "https://idol-live.net/events/1",
                                                   "ticketUrl": "https://ticket.test/e"}), "https://ticket.test/e")
        # offers: 가격이 없으면 price·priceCurrency 를 넣지 않는다.
        # availability 는 매진 표기(soldOut)만 SoldOut, 검증된 ticketInStock 만 InStock — 확인 안 되면 넣지 않는다.
        offer = idol._jsonld_offers({"detailUrl": "https://example.test/e"})
        self.assertEqual(offer, {"@type": "Offer", "url": "https://example.test/e"})
        offer = idol._jsonld_offers({"detailUrl": "https://example.test/e", "validFrom": "2027-01-24"})
        self.assertEqual(offer, {"@type": "Offer", "url": "https://example.test/e", "validFrom": "2027-01-24"})
        offer = idol._jsonld_offers({"detailUrl": "https://idol-live.net/events/1", "priceJpy": 1000, "soldOut": True})
        self.assertEqual(offer, {"@type": "Offer", "price": 1000, "priceCurrency": "JPY",
                                 "availability": "https://schema.org/SoldOut"})
        offer = idol._jsonld_offers({"detailUrl": "https://example.test/e", "ticketInStock": True})
        self.assertEqual(offer["availability"], "https://schema.org/InStock")
        self.assertIsNone(idol._jsonld_offers({"artist": "no url no price", "validFrom": "2027-01-24"}))

    def test_render_page_injects_json_ld_from_jsonld_events(self):
        template = read(TEMPLATE)
        events = [{
            "id": "ev-1", "cat": "kpop", "catLabel": "K-POP", "region": "osaka", "regionLabel": "난바",
            "nook": True, "artist": "ARTIST", "tour": "TOUR", "venue": "VENUE",
            "start": "2027-01-03", "end": "2027-01-03", "dateLabel": "2027.1.3(일)",
            "time": "18:00", "ticketNote": "note", "tipTitle": "tip", "tip": "tip",
            "transit": "transit", "overlapNote": None,
            "stay": {"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04",
                     "nights": 1, "adults": 2},
            "searchQuery": "Namba Osaka Japan", "search": "artist tour venue",
        }]
        av = [{"id": "ev-1", "status": "na", "stay": events[0]["stay"],
               "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}]
        page = idol.render_page(template, events, av, datetime.date(2026, 12, 22),
                                "2026-12-22 10:00 JST")
        self.assertNotIn("<!--IDOL_JSONLD-->", page)
        blocks = LD_RE.findall(page)
        self.assertEqual(len(blocks), 1)
        doc = json.loads(blocks[0])
        graph = doc["@graph"]
        self.assertEqual([n["@type"] for n in graph], ["WebSite", "WebPage", "ItemList"])
        webpage = graph[1]
        self.assertEqual(webpage["@id"], BASE + "idol-stay.html#webpage")
        self.assertEqual(webpage["isPartOf"], {"@id": BASE + "idol-stay.html#website"})
        self.assertEqual(webpage["mainEntity"], {"@id": BASE + "idol-stay.html#events"})
        item = graph[2]["itemListElement"][0]["item"]
        self.assertEqual(item["@type"], "MusicEvent")
        self.assertEqual(item["name"], "ARTIST — TOUR")
        self.assertEqual(item["location"]["name"], "VENUE")
        self.assertEqual(item["startDate"], "2027-01-03")
        self.assertEqual(idol.public_safety_violations(page), [])

    def test_jsonld_script_escapes_html_breakers(self):
        script = idol._jsonld_script({"name": "</script><b>&x", "n": 1})
        self.assertEqual(script.count("</script>"), 1)
        body = script[len('<script type="application/ld+json">'):-len("</script>")]
        self.assertNotIn("<", body)
        self.assertEqual(json.loads(body)["name"], "</script><b>&x")


if __name__ == "__main__":
    unittest.main()
