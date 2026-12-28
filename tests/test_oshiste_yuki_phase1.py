"""오시스테 유키 점검 1단계(②④⑤⑥⑦⑨) 회귀 검증.

② 일본어 전용 OGP 진입 URL(‑ja.html) + og:locale=ja_JP · 일본어 og/title
④ 「오늘의 오사카 지하 / 今日の大阪・地下アイドル」 원탭 칩 (cat=chika & region=osaka & quick=today)
⑤ 추천 숙소 직링크(nook-direct) airbnb.jp 분기
⑥ 공연 카드 𝕏 공유 버튼(+ @oshiste_jp 멘션 · ?event=<id> 링크) · planner.js @oshiste_jp 멘션
⑦ 0건 메뉴(게시판·굿즈·공동구매·오시 게시판) 상단 메뉴 맨 뒤로
⑨ 2026-12-28 GSC 중복 canonical 정리: ‑ja.html 은 JS 리다이렉트 스텁이라 sitemap 에서 빼고,
  canonical 은 도착 KO 페이지로 모으며, KO 페이지 hreflang ja(스텁 지목)는 두지 않는다.
  ・홈은 https://oshiste.com/ (Google 선택 canonical) 하나로 통일.

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_landing as landing  # noqa: E402
import sync_idol_stay as idol  # noqa: E402
try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML (테스트 헬퍼)
    from _oshiste_page import full_idol_stay_html as _full_page
    from _oshiste_page import idol_stay_page as _page_only
    from _oshiste_page import card_index as _card_index
    from _oshiste_page import card_chunk_docs as _chunk_docs
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html as _full_page
    from tests._oshiste_page import idol_stay_page as _page_only
    from tests._oshiste_page import card_index as _card_index
    from tests._oshiste_page import card_chunk_docs as _chunk_docs

BASE = "https://oshiste.com/"
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "xhtml": "http://www.w3.org/1999/xhtml"}

# 파일 → (도착 KO 페이지, 제목) — 5장 모두 일본어 전용 OGP 진입 페이지
JA_ENTRIES = {
    "osaka-today-ja.html": ("osaka-today.html", "推しステ · 今日の大阪アイドル公演日程"),
    "idol-stay-ja.html": ("idol-stay.html", "推しステ · アイドル公演日程 × ライブ周辺のおすすめ宿"),
    "rookies-ja.html": ("rookies.html", "推しステ · 今月の新人アイドル公演"),
    "venues-ja.html": ("venues.html", "推しステ · 会場ガイド（ライブハウス・ホール）"),
    "index-ja.html": ("idol-stay.html", "推しステ（オシステ） — アイドル公演日程 × おすすめ宿"),
}
KO_WITH_JA = {
    "idol-stay.html": "idol-stay-ja.html",
    "osaka-today.html": "osaka-today-ja.html",
    "rookies.html": "rookies-ja.html",
    "index.html": "index-ja.html",
}
# index.html·idol-stay.html 은 canonical 이 루트 https://oshiste.com/ — hreflang ko/x-default 도 루트.
# 2026-12-28 GSC 중복 canonical 정리로 ‑ja 스텁은 canonical을 도착 KO 페이지로 모은다(자기 URL canonical 아님).
JA_CANONICAL = {
    "osaka-today-ja.html": BASE + "osaka-today.html",
    "idol-stay-ja.html": BASE,
    "rookies-ja.html": BASE + "rookies.html",
    "venues-ja.html": BASE + "venues.html",
    "index-ja.html": BASE,
}


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


class JaOgpEntryPagesTests(unittest.TestCase):
    def test_every_ja_entry_is_japanese_only_with_og_locale_ja_jp(self):
        for name, (target, title) in JA_ENTRIES.items():
            text = read(name)
            head = head_of(text)
            self.assertTrue(text.startswith('<!DOCTYPE html>\n<html lang="ja" data-lang="ja">'), name)
            self.assertEqual(re.search(r"<title>(.*?)</title>", head, re.S).group(1), title, name)
            self.assertIn('lang="ja"', text)
            self.assertEqual(meta(head, "property", "og:locale"), "ja_JP", name)
            self.assertEqual(meta(head, "property", "og:title"), title, name)
            self.assertEqual(meta(head, "name", "twitter:title"), title, name)
            self.assertEqual(meta(head, "property", "og:image"), BASE + "assets/og-image-ja.png", name)
            self.assertEqual(meta(head, "name", "twitter:image"), BASE + "assets/og-image-ja.png", name)
            self.assertEqual(meta(head, "property", "og:site_name"), "推しステ（オシステ）", name)
            self.assertEqual(meta(head, "property", "og:url"), BASE + name, name)
            self.assertEqual(meta(head, "property", "og:type"), "website", name)
            self.assertEqual(meta(head, "name", "twitter:card"), "summary_large_image", name)
            desc = meta(head, "name", "description")
            self.assertTrue(desc and JA_RE.search(desc), name)
            self.assertEqual(meta(head, "property", "og:description"), desc, name)
            # 한글 0건 · 한국어 og-image.png 를 가리키지 않는다 · meta refresh 금지(X 카드 크롤러)
            self.assertIsNone(HANGUL.search(text), name)
            self.assertNotIn("assets/og-image.png", text, name)
            self.assertNotIn("http-equiv", head, name)
            self.assertNotIn("refresh", text, name)
            # canonical 은 자기 URL 이 아니라 도착 KO 페이지(의 canonical URL)를 가리킨다 · noindex 없음
            self.assertIn('<link rel="canonical" href="%s">' % JA_CANONICAL[name], head, name)
            self.assertNotIn('<link rel="canonical" href="%s%s">' % (BASE, name), head, name)
            self.assertNotIn("hreflang", head, name)
            self.assertIsNone(meta(head, "name", "robots"), name)
            self.assertNotIn("noindex", text, name)
            # 日本語に切り替えてから 〈도착 페이지〉?…&lang=ja 로 이동한다(쿼리 보존)
            self.assertIn("window.OshisteLang.save(\"ja\")", text, name)
            self.assertIn('window.location.replace("%s?" + rest.join("&"))' % target, text, name)
            self.assertIn('rest.push("lang=ja")', text, name)
            self.assertIn('href="%s?lang=ja"' % target, text, name)
            self.assertIn('<script src="assets/lang-detect.js?v=20261226"></script>', head, name)
            self.assertIn('<link rel="manifest" href="manifest.webmanifest">', head, name)

    def test_ja_entry_canonical_points_to_ko_target_without_hreflang(self):
        # JS 리다이렉트 스텁은 색인할 별도 페이지가 아니라 도착 KO 페이지의 중복이다 —
        # canonical 을 도착 KO 페이지로 모으고, hreflang(ja=자기 자신)은 두지 않는다.
        for name, (_target, _title) in JA_ENTRIES.items():
            head = head_of(read(name))
            self.assertIn('<link rel="canonical" href="%s">' % JA_CANONICAL[name], head, name)
            self.assertNotIn("hreflang", head, name)

    def test_ko_pages_do_not_point_hreflang_at_ja_stubs(self):
        for ko in KO_WITH_JA:
            head = head_of(read(ko))
            self.assertNotIn('hreflang="ja"', head, ko)
            canonical = BASE if ko in ("index.html", "idol-stay.html") else BASE + ko
            self.assertIn('<link rel="canonical" href="%s">' % canonical, head, ko)

    def test_ja_entry_generator_matches_checked_in_files(self):
        docs = landing.build_ja_entries()
        self.assertEqual(set(docs), {"idol-stay-ja.html", "rookies-ja.html", "venues-ja.html", "index-ja.html"})
        for name, html in docs.items():
            self.assertEqual(html, read(name), name)
        # 기존 osaka-today-ja.html 도 같은 형식(제네레이터 출력 == 체크인 파일)
        self.assertTrue(read("osaka-today-ja.html").startswith('<!DOCTYPE html>\n<html lang="ja" data-lang="ja">'))

    def test_sync_hook_builds_all_ja_entries(self):
        src = (ROOT / "scripts/sync_idol_stay.py").read_text(encoding="utf-8")
        self.assertIn("oshiste_landing.build_ja_entries(", src)


class SitemapRobotsHreflangTests(unittest.TestCase):
    def test_sitemap_excludes_ja_stubs_and_lists_root_home(self):
        root = ET.fromstring(read("sitemap.xml"))
        urls = root.findall("sm:url", NS)
        by_loc = {}
        for u in urls:
            loc = u.findtext("sm:loc", namespaces=NS)
            links = {l.get("hreflang"): l.get("href") for l in u.findall("xhtml:link", NS)}
            by_loc[loc] = links
        # 리다이렉트 스텁(‑ja.html)은 sitemap 에서 뺄 것 — 색인 대상 페이지가 아니다
        for name in JA_ENTRIES:
            self.assertNotIn(BASE + name, by_loc, name)
            self.assertNotIn("ranking-ja.html", " ".join(by_loc), name)
        # 홈은 Google 선택 canonical 인 루트 URL 하나로 등록
        self.assertIn(BASE, by_loc)
        self.assertEqual(by_loc[BASE].get("ko"), BASE)
        self.assertEqual(by_loc[BASE].get("x-default"), BASE)
        self.assertNotIn(BASE + "idol-stay.html", by_loc)
        # sitemap 어디에도 ‑ja 스텁을 가리키는 hreflang 은 없다
        for loc, links in by_loc.items():
            self.assertNotIn("ja", links, loc)
            self.assertNotIn("-ja.html", " ".join(str(v) for v in links.values()), loc)

    def test_robots_allows_every_ja_entry_page(self):
        robots = read("robots.txt")
        for name in JA_ENTRIES:
            self.assertIn("Allow: /" + name, robots, name)


class NookDirectJaLinkTests(unittest.TestCase):
    def test_every_nook_direct_link_has_ko_and_ja_href(self):
        page = _full_page()  # 인라인 40장 + 지연 로딩 청크 카드 전체
        tags = re.findall(r'<a class="btn-airbnb nook-direct" [^>]*>', page)
        self.assertGreater(len(tags), 100)
        for tag in tags:
            self.assertIn('data-ko-href="https://www.airbnb.co.kr/rooms/', tag)
            self.assertIn('data-ja-href="https://www.airbnb.jp/rooms/', tag)
            self.assertIn('target="_blank"', tag)
            self.assertIn('rel="noopener noreferrer"', tag)
            ko = re.search(r'data-ko-href="([^"]+)"', tag).group(1)
            ja = re.search(r'data-ja-href="([^"]+)"', tag).group(1)
            # 같은 객실·같은 체크인/아웃 — 도메인만 airbnb.jp 로 바뀐다
            self.assertEqual(ja.replace("www.airbnb.jp/", "www.airbnb.co.kr/"), ko)

    def test_airbnb_ja_url_switches_room_booking_url(self):
        url = "https://www.airbnb.co.kr/rooms/1738341041853429094?check_in=2027-01-01&check_out=2027-01-02&adults=2"
        self.assertEqual(idol.airbnb_ja_url(url),
                         "https://www.airbnb.jp/rooms/1738341041853429094?check_in=2027-01-01&check_out=2027-01-02&adults=2")


class CardXShareTests(unittest.TestCase):
    def setUp(self):
        self.page = _full_page()  # 인라인 40장 + 지연 로딩 청크 카드 전체

    def test_every_card_has_one_x_share_button(self):
        cards = re.findall(r'<article class="ticket[^"]*"[^>]*>', self.page)
        self.assertGreater(len(cards), 0)
        self.assertEqual(self.page.count('class="btn-x-share"'), len(cards))
        self.assertEqual(self.page.count('data-ko="𝕏 공유" data-ja="𝕏 シェア"'), len(cards))

    def test_share_button_has_ko_and_ja_intent_urls_with_mention(self):
        anchors = re.findall(r'<a class="btn-x-share" [^>]*>', self.page)
        self.assertGreater(len(anchors), 0)
        seen_ja = 0
        for tag in anchors:
            self.assertIn('target="_blank"', tag)
            self.assertIn('rel="noopener noreferrer"', tag)
            ko = unquote(re.search(r'data-ko-href="([^"]+)"', tag).group(1)).replace("&amp;", "&")
            ja = unquote(re.search(r'data-ja-href="([^"]+)"', tag).group(1)).replace("&amp;", "&")
            self.assertTrue(ko.startswith("https://x.com/intent/tweet?text="), ko)
            self.assertTrue(ja.startswith("https://x.com/intent/tweet?text="), ja)
            self.assertIn("@oshiste_jp", ko)
            self.assertIn("@oshiste_jp", ja)
            self.assertIn("#오시스테", ko)
            self.assertIn("#推しステ", ja)
            self.assertIn("url=https://oshiste.com/idol-stay.html?event=", ko)
            self.assertIn("url=https://oshiste.com/idol-stay-ja.html?event=", ja)
            # KO 문구에는 한글, JA 문구에는 일본어가 실제로 들어 있다
            ko_text = ko.split("text=", 1)[1].split("&url=", 1)[0]
            ja_text = ja.split("text=", 1)[1].split("&url=", 1)[0]
            self.assertRegex(ko_text, HANGUL)
            self.assertRegex(ja_text, JA_RE)
            self.assertNotRegex(ko_text, JA_RE)
            self.assertNotRegex(ja_text, HANGUL)
            if "2026." in ja_text or "2027." in ja_text:
                seen_ja += 1
        self.assertGreater(seen_ja, 0)

    def test_share_intent_urls_helper(self):
        ev = {"id": "ev-1", "start": "2026-12-27", "end": "2026-12-27", "dateLabel": "2026.12.27(일)"}
        ko, ja = idol.share_intent_urls(ev, "아사7시다요！쿄센슈우고", "朝7時だョ！強セン集合", "신주쿠WALLY", "新宿WALLY")
        self.assertIn("idol-stay.html%3Fevent%3Dev-1", ko)
        self.assertIn("idol-stay-ja.html%3Fevent%3Dev-1", ja)
        self.assertIn("%40oshiste_jp", ko)
        self.assertIn("%40oshiste_jp", ja)
        self.assertEqual(idol.share_date_ja("2026.12.27(일)"), "2026.12.27（日）")
        self.assertEqual(idol.share_date_ja("2026.12.10(목)–12.27(일)"), "2026.12.10（木）〜12.27（日）")

    def test_planner_share_tweet_mentions_oshiste_jp(self):
        js = read("assets/planner.js")
        lines = [ln for ln in js.splitlines() if "shareTweet: function (n)" in ln]
        self.assertEqual(len(lines), 2)
        self.assertIn("@oshiste_jp", lines[0])
        self.assertIn("@oshiste_jp", lines[1])
        self.assertRegex(lines[0], HANGUL)
        self.assertRegex(lines[1], JA_RE)


class QuickPresetAndMenuOrderTests(unittest.TestCase):
    def test_quick_preset_chip_exists_in_template_and_page(self):
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            text = read(name)
            self.assertIn('id="pill-preset-osaka-chika-today"', text, name)
            self.assertIn('data-ko="⚡ 오늘의 오사카 지하" data-ja="⚡ 今日の大阪・地下アイドル"', text, name)
            self.assertIn("function syncPresetChip()", text, name)
            self.assertIn("function presetChipOn()", text, name)
            # 한 번 누르면 cat=chika · region=osaka · quick=today 3조건이 걸린다
            self.assertIn('activeCat = off ? "all" : "chika"', text, name)
            self.assertIn('activeRegion = off ? "all" : "osaka"', text, name)
            self.assertIn('activeQuick = off ? "" : "today"', text, name)

    def test_empty_menus_are_moved_to_the_back_of_hero_menu(self):
        # 2026-12-28 승인 순서: ① 랭킹 → ② 이달의 신인 → ③ 뉴스 → ④ 기념일 → ⑤ 주목 TOP 10 → ⑥ 회장 가이드 → ⑦ 내 원정
        #   → ⑧ 광고·홍보·배너 → ⑨ 게시판 → ⑩ 굿즈·체키 주문 → ⑪ 공동구매 → ⑫ 오시 게시판
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            text = read(name)
            hero = text.split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
            idx = [hero.index('href="%s"' % h) for h in (
                "ranking.html", "rookies.html", "news.html", "anniversary.html", "top.html",
                "venues.html", "planner.html", "ads.html", "board.html", "shop.html",
                "groupbuy.html", "oshi-board.html")]
            self.assertEqual(idx, sorted(idx), name)
            # 삭제하지 않는다 — 4개 0건 메뉴 모두 남아 있다
            self.assertIn('data-ko="🎟️ 게시판" data-ja="🎟️ 掲示板"', text)
            self.assertIn('data-ko="👑 오시 게시판" data-ja="👑 推し掲示板"', text)
            self.assertIn('data-ko="🛍 굿즈·체키 주문" data-ja="🛍 グッズ・チェキ注文"', text)
            self.assertIn('data-ko="🎂 공동구매" data-ja="🎂 共同購入"', text)


if __name__ == "__main__":
    unittest.main()
