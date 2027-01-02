"""오시스테 — 일본어 전용 진입 페이지(osaka-today-ja.html) + 일본어 OG 카드(og-image-ja.png) 검증.

- @oshiste_jp 같은 일본어 링크용 진입 페이지: <head>·OG/Twitter 메타·본문 전부 일본어(한글 글자 0건).
- og:title / og:description / og:image 는 요청한 일본어 문구·일본어 전용 카드 그대로.
- 방문자는 즉시 osaka-today.html?lang=ja 로 이동(JS + 링크). meta refresh 는 두지 않는다 — X 카드 크롤러가
  meta refresh 를 따라가면 한국어 도착 페이지(og:url=osaka-today.html)에서 끝나 일본어 카드가 빠진다.
  KO 토글은 도착 페이지에서 그대로 동작.
- 생성기(oshiste_landing.build_ja_entry)가 체크인된 파일과 정확히 같다(CI 가 덮어써도 유지).
- robots.txt 가 이 페이지와 일본어 카드 이미지를 허용한다(X 크롤러가 카드를 읽을 수 있어야 함).
- 공용 언어 판별 스크립트(assets/lang-detect.js)가 모든 공개 페이지에 먼저 로드된다.

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import datetime
import json
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_landing as landing  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

BASE = "https://oshiste.com/"
JA_FILE = "osaka-today-ja.html"
JA_TITLE = "推しステ · 今日の大阪アイドルライブ・公演日程"
JA_DESC = "今日・今週末の大阪アイドル＆K-POPのライブ日程と、会場アクセス・終電・周辺のおすすめ宿をまとめてチェック。"
JA_IMG = BASE + "assets/og-image-ja.png"
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

ALL_WEB_PAGES = (
    "idol-stay.html", "planner.html", "venues.html", "top.html", "board.html", "oshi-board.html",
    "shop.html", "groupbuy.html", "anniversary.html", "ads.html", "legal.html",
    "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html", "osaka-artist.html",
    "osaka-oshi.html", "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html",
    "amemura-beyond.html", "osaka-today.html", JA_FILE, "index.html",
)


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


def png_size(path: Path):
    raw = path.read_bytes()
    width, height = struct.unpack(">II", raw[16:24])
    bit_depth, color_type = raw[24], raw[25]
    return width, height, bit_depth, color_type


class JaEntryHeadTests(unittest.TestCase):
    def setUp(self):
        self.text = read(JA_FILE)
        self.head = head_of(self.text)

    def test_html_lang_is_japanese(self):
        self.assertTrue(self.text.startswith('<!DOCTYPE html>\n<html lang="ja" data-lang="ja">'))

    def test_no_hangul_anywhere_in_the_page(self):
        hits = sorted(set(HANGUL.findall(self.text)))
        self.assertEqual(hits, [], hits)

    def test_title_and_description_are_exact_japanese(self):
        m = re.search(r"<title>(.*?)</title>", self.head, re.S)
        self.assertEqual(m.group(1), JA_TITLE)
        self.assertEqual(meta(self.head, "name", "description"), JA_DESC)
        self.assertTrue(JA_RE.search(JA_TITLE) and JA_RE.search(JA_DESC))

    def test_open_graph_and_twitter_tags_are_100_percent_japanese(self):
        self.assertEqual(meta(self.head, "property", "og:title"), JA_TITLE)
        self.assertEqual(meta(self.head, "property", "og:description"), JA_DESC)
        self.assertEqual(meta(self.head, "property", "og:image"), JA_IMG)
        self.assertEqual(meta(self.head, "property", "og:image:width"), "1200")
        self.assertEqual(meta(self.head, "property", "og:image:height"), "630")
        self.assertEqual(meta(self.head, "property", "og:image:alt"),
                         "推しステ（オシステ） — アイドル公演日程 × ライブ周辺のおすすめ宿")
        self.assertEqual(meta(self.head, "property", "og:locale"), "ja_JP")
        self.assertEqual(meta(self.head, "property", "og:site_name"), "推しステ（オシステ）")
        self.assertEqual(meta(self.head, "property", "og:url"), BASE + JA_FILE)
        self.assertEqual(meta(self.head, "property", "og:type"), "website")
        self.assertEqual(meta(self.head, "name", "twitter:card"), "summary_large_image")
        self.assertEqual(meta(self.head, "name", "twitter:title"), JA_TITLE)
        self.assertEqual(meta(self.head, "name", "twitter:description"), JA_DESC)
        self.assertEqual(meta(self.head, "name", "twitter:image"), JA_IMG)
        self.assertEqual(meta(self.head, "name", "twitter:image:alt"),
                         "推しステ（オシステ） — アイドル公演日程 × ライブ周辺のおすすめ宿")
        # <head> 안의 모든 메타 content 에 한글 0건
        for content in re.findall(r'<meta [^>]*content="([^"]*)"', self.head):
            self.assertIsNone(HANGUL.search(content), content)
        # 기존 한국어 og-image.png 를 가리키지 않는다
        self.assertNotIn("assets/og-image.png", self.text)

    def test_page_is_a_japanese_redirect_entry_with_ko_toggle_still_available(self):
        # X 카드가 붙으려면 크롤러가 이 페이지의 og/twitter 메타를 그대로 읽어야 한다 → meta refresh 금지
        self.assertNotIn("http-equiv", self.head)
        self.assertNotIn("refresh", self.text)
        self.assertIn('window.location.replace("osaka-today.html?" + rest.join("&"))', self.text)
        self.assertIn('window.OshisteLang.save("ja")', self.text)
        self.assertIn('href="osaka-today.html?lang=ja"', self.text)
        # 이동 후 도착 페이지에는 KO 토글 버튼이 그대로 있다
        today = read("osaka-today.html")
        self.assertIn('id="lang-toggle"', today)
        self.assertIn('<script src="assets/lang-detect.js?v=20261226"></script>', today)

    def test_entry_has_no_robots_directives_and_canonical_to_ko_target(self):
        # X 카드 크롤러를 막는 단서(noindex)는 두지 않는다.
        # 2026-12-28 GSC 중복 canonical 경고 뒤 — JS 리다이렉트 스텁은 도착 KO 페이지의 중복이므로
        # canonical 은 도착 페이지(osaka-today.html)로 모으고, hreflang 은 두지 않는다.
        self.assertIsNone(meta(self.head, "name", "robots"))
        self.assertIn('<link rel="canonical" href="%sosaka-today.html">' % BASE, self.head)
        self.assertNotIn("hreflang", self.head)
        self.assertNotIn("noindex", self.text)

    def test_manifest_and_icon_links(self):
        self.assertIn('<link rel="manifest" href="manifest.webmanifest">', self.head)
        self.assertIn('<link rel="icon" type="image/png" href="assets/oshiste-mark.png">', self.head)


class JaEntryGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.planner = json.loads(read("data/idol_planner_events.json"))
        m = re.search(r'data-today="(\d{4}-\d{2}-\d{2})"', read("osaka-kpop.html"))
        self.today = datetime.date.fromisoformat(m.group(1))

    def test_generator_matches_checked_in_page(self):
        self.assertEqual(landing.build_ja_entry(self.planner["events"], self.today), read(JA_FILE))

    def test_no_entry_when_no_events(self):
        self.assertEqual(landing.build_ja_entry([], datetime.date(2026, 12, 24)), "")

    def test_sync_hook_builds_the_japanese_entry(self):
        src = (ROOT / "scripts/sync_idol_stay.py").read_text(encoding="utf-8")
        self.assertIn("oshiste_landing.build_ja_entry(", src)
        self.assertIn("oshiste_landing.JA_ENTRY_FILE", src)


class JaOgImageTests(unittest.TestCase):
    def test_og_image_ja_exists_1200x630_rgb(self):
        path = ROOT / "assets/og-image-ja.png"
        self.assertTrue(path.exists())
        width, height, bit_depth, color_type = png_size(path)
        self.assertEqual((width, height), (1200, 630))
        self.assertEqual((bit_depth, color_type), (8, 2))  # RGB, 알파 없음
        self.assertGreater(path.stat().st_size, 20000)

    def test_korean_og_image_is_untouched(self):
        self.assertTrue((ROOT / "assets/og-image.png").exists())

    def test_builder_has_the_japanese_titles_and_no_hangul(self):
        src = (ROOT / "scripts/build_oshiste_assets.py").read_text(encoding="utf-8")
        for needle in ("推しステ", "（オシステ）", "アイドル公演日程 × ライブ周辺のおすすめ宿",
                       "assets\", \"og-image-ja.png"):
            self.assertIn(needle, src)
        start = src.index("def make_og_image_ja")
        body = src[start:src.index("def main()")]
        # 함수 설명(한국어 주석)을 빼고, 실제로 그릴 문구 문자열에 한글이 없는지 본다.
        strings = re.findall(r'(?:title_main|title_suffix|kicker|sub|url_text)\s*=\s*"([^"]*)"', body)
        self.assertEqual(len(strings), 5)
        for value in strings:
            self.assertIsNone(HANGUL.search(value), value)


class RobotsAllowsJaEntryTests(unittest.TestCase):
    def test_robots_allows_entry_page_and_ja_image(self):
        robots = read("robots.txt")
        self.assertIn("Allow: /osaka-today-ja.html", robots)
        self.assertIn("Allow: /assets/", robots)


class LangDetectScriptIncludedTests(unittest.TestCase):
    def test_every_web_page_loads_lang_detect_before_other_scripts(self):
        for name in ALL_WEB_PAGES:
            if name == "index.html":
                continue  # 루트는 idol-stay.html 로 즉시 이동하는 페이지만 있다
            text = read(name)
            self.assertIn('<script src="assets/lang-detect.js?v=20261226"></script>', text, name)
            self.assertIn("assets/lang-detect.js", head_of(text), name)

    def test_lang_detect_is_first_script_in_head(self):
        tag = '<script src="assets/lang-detect.js?v=20261226"></script>'
        for name in ALL_WEB_PAGES:
            if name == "index.html":
                continue
            head = head_of(read(name))
            first = head.find("<script src=")
            self.assertNotEqual(first, -1, name)
            self.assertTrue(head[first:].startswith(tag), name)

    def test_shared_js_and_static_pages_delegate_to_lang_detect(self):
        for name in ("assets/landing.js", "assets/planner.js", "assets/top.js", "assets/venues.js",
                     "assets/anniversary.js", "assets/oshi-board.js"):
            self.assertIn("OshisteLang.detect", read(name), name)
        for name in ("legal.html", "shop.html", "groupbuy.html", "ads.html", "board.html",
                     "config/idol_stay_template.html", "idol-stay.html"):
            self.assertIn("OshisteLang.detect", read(name), name)


if __name__ == "__main__":
    unittest.main()
