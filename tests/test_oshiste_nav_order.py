# -*- coding: utf-8 -*-
"""오시스테 전 페이지 공통 상단 탭 순서 (2026-12-28 승인).

① 🏆 랭킹 → ② 🌟 이달의 신인 → ③ 📰 뉴스 → ④ 🎉 기념일 → ⑤ 🔥 주목 TOP 10 → ⑥ 🏟️ 회장 가이드 → ⑦ 🗓️ 내 원정
→ ⑧ 📣 광고·홍보·배너 → ⑨ 🎟️ 게시판 → ⑩ 🛍 굿즈·체키 주문 → ⑪ 🎂 공동구매 → ⑫ 👑 오시 게시판
→ (메인 idol-stay 제외 서브페이지 맨 끝) 🎤 공연 일정

- KO·JA 모두 같은 순서 · 모든 항목이 data-ko / data-ja 쌍을 가진다
- 우측 상단 고정 큰 버튼 🎫 티켓 양도·교환 게시판(top-board)은 그대로 유지
- 생성기(scripts/oshiste_landing.py · scripts/oshiste_rookies.py)와 템플릿도 같은 순서
- 모바일(≤899.98px): 핵심 5탭 + '더보기' 토글이 3×2 그리드(딱 2줄), 나머지 탭은 .hero-meta-more 안에서 펼침 (2026-12-29)
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

ORDER = [
    ("ranking.html", "🏆 랭킹", "🏆 ランキング"),
    ("rookies.html", "🌟 이달의 신인", "🌟 今月の新人"),
    ("news.html", "📰 뉴스", "📰 ニュース"),
    ("anniversary.html", "🎉 기념일", "🎉 記念日"),
    ("free-live.html", "🆓 무료", "🆓 無銭"),
    ("top.html", "🔥 주목 TOP 10", "🔥 注目TOP10"),
    ("venues.html", "🏟️ 회장 가이드", "🏟️ 会場ガイド"),
    ("planner.html", "🗓️ 내 원정", "🗓️ 参戦予定"),
    ("ads.html", "📣 광고·홍보·배너", "📣 広告・PR・バナー"),
    ("board.html", "🎟️ 게시판", "🎟️ 掲示板"),
    ("shop.html", "🛍 굿즈·체키 주문", "🛍 グッズ・チェキ注文"),
    ("groupbuy.html", "🎂 공동구매", "🎂 共同購入"),
    ("oshi-board.html", "👑 오시 게시판", "👑 推し掲示板"),
]

HERO_PAGES = [
    "idol-stay.html", "config/idol_stay_template.html", "ranking.html", "rookies.html",
    "news.html", "anniversary.html", "free-live.html", "top.html", "venues.html", "planner.html",
    "oshi-board.html", "board.html", "osaka-kpop.html", "osaka-jidol.html",
    "osaka-chika-idol.html", "osaka-artist.html", "osaka-oshi.html", "shinsaibashi-idol.html",
    "umeda-idol.html", "namba-idol.html", "amemura-beyond.html", "osaka-today.html",
]
LEGACY_NAV_PAGES = ["ads.html", "shop.html", "groupbuy.html", "legal.html"]
MORE_OPEN_PAGES = ("top.html", "venues.html", "planner.html", "ads.html", "board.html", "shop.html", "groupbuy.html", "oshi-board.html")
MAIN_PAGES = ("idol-stay.html", "config/idol_stay_template.html")
CSS_FILES = ("assets/landing.css", "assets/venues.css", "assets/top.css",
             "assets/planner.css", "assets/anniversary.css", "assets/oshi-board.css")


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


class NavOrderTests(unittest.TestCase):
    def test_hero_meta_pages_follow_new_order(self):
        want_base = [h for h, _, _ in ORDER]
        for name in HERO_PAGES:
            text = read(name)
            m = re.search(r'<div class="hero-meta"[^>]*>(.*?)</div>', text, re.S)
            self.assertIsNotNone(m, name)
            hero = m.group(1)
            hrefs = re.findall(r'<a class="hero-board[^"]*" href="([^"]+)"', hero)
            want = want_base if name in MAIN_PAGES else want_base + ["idol-stay.html"]
            self.assertEqual(hrefs, want, name)
            for href, ko, ja in ORDER:
                self.assertEqual(hero.count('href="%s"' % href), 1, (name, href))
                if name == "top.html" and href == "planner.html":
                    # top.html 은 '내 원정 보기'(mint 강조) 문구를 그대로 유지
                    self.assertIn('class="hero-board planner"', hero, name)
                    self.assertIn('data-ko="🗓️ 내 원정 보기" data-ja="🗓️ 参戦予定を見る"', hero, name)
                    continue
                self.assertIn('data-ko="%s" data-ja="%s"' % (ko, ja), hero, (name, href))

    def test_legacy_nav_pages_follow_new_order(self):
        want = [h for h, _, _ in ORDER] + ["idol-stay.html"]
        for name in LEGACY_NAV_PAGES:
            text = read(name)
            m = re.search(r'<nav class="nav"[^>]*>(.*?)</nav>', text, re.S)
            self.assertIsNotNone(m, name)
            nav = m.group(1)
            hrefs = re.findall(r'<a class="nav-btn[^"]*" href="([^"]+)"', nav)
            self.assertEqual(hrefs, want, name)
            for href, ko, ja in ORDER:
                self.assertIn('data-ko="%s" data-ja="%s"' % (ko, ja), nav, (name, href))

    def test_top_board_button_kept(self):
        for name in MAIN_PAGES:
            read_ = read(name)
            self.assertIn('<a class="hero-board top-board" href="board.html" '
                          'data-ko="🎫 티켓 양도·교환 게시판" data-ja="🎫 チケット譲渡・交換 掲示板">'
                          '🎫 티켓 양도·교환 게시판</a>', read_, name)

    def test_generators_emit_same_order(self):
        import oshiste_rookies as rook
        page = read("rookies.html")
        m = re.search(r'<div class="hero-meta">(.*?)</div>', page, re.S)
        self.assertEqual(m.group(1), rook._hero_meta_html())
        # 랜딩 생성기 hero-meta 블록의 href 순서
        src = read("scripts/oshiste_landing.py")
        block = src.split('<div class="hero-meta">', 1)[1].split("</div>", 1)[0]
        hrefs = re.findall(r'href="([^"]+)"', block)
        self.assertEqual(hrefs, [h for h, _, _ in ORDER] + ["idol-stay.html"])
        # 생성기 출력 == 체크인된 랜딩 10장 (다른 테스트가 날짜 고정으로 재생성해 비교)

    def test_mobile_two_row_grid_css_on_every_page(self):
        # 2026-12-29: 모바일은 핵심 5탭 + '더보기' 토글 = 3×2 그리드(딱 2줄), 나머지 탭은 .hero-meta-more 에서 펼침
        for css in CSS_FILES:
            text = read(css)
            self.assertIn(".hero-meta-more { display: contents; }", text, css)
            self.assertIn(".hero-board.hero-more-btn { display: none; }", text, css)
            self.assertIn(".hero-meta { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));", text, css)
            self.assertIn(".hero-meta > .hero-meta-more { order: 3; grid-column: 1 / -1; display: none;", text, css)
            self.assertIn('.hero-meta[data-more-open="true"] > .hero-meta-more { display: flex; }', text, css)
            self.assertNotIn(".hero-meta { flex-wrap: nowrap", text, css)
            self.assertNotIn(".hero-meta::-webkit-scrollbar", text, css)
        # board.html 은 자체 인라인 CSS
        board = read("board.html")
        self.assertIn(".hero-meta { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));", board)
        self.assertIn(".hero-meta > .hero-meta-more { order: 3; grid-column: 1 / -1; display: none;", board)
        # 광고·쇼핑·공동구매·법적 표시 페이지의 .nav 도 모바일 3×2 그리드
        for name in LEGACY_NAV_PAGES:
            text = read(name)
            self.assertIn(".nav { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));", text, name)
            self.assertIn(".nav > .hero-meta-more { order: 3; grid-column: 1 / -1; display: none;", text, name)
        # idol-stay 도 같은 그리드 규칙
        for name in MAIN_PAGES:
            self.assertIn(".hero-meta { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));", read(name), name)
            self.assertIn(".hero-meta > .hero-meta-more { order: 3; grid-column: 1 / -1; display: none;", read(name), name)

    def test_hero_meta_core5_more_span_and_toggle_button(self):
        """앞 5탭(핵심)은 그리드 칸, 나머지는 .hero-meta-more 안, 바로 뒤에 더보기 토글 버튼(hero-more.js)."""
        core = [h for h, _, _ in ORDER[:5]]
        for name in HERO_PAGES:
            text = read(name)
            m = re.search(r'<div class="hero-meta"[^>]*>(.*?)</div>', text, re.S)
            hero = m.group(1)
            self.assertEqual(len(re.findall(r'class="hero-board hero-more-btn"', hero)), 1, name)
            self.assertIn('aria-controls="hero-meta-more"', hero, name)
            before, rest = hero.split('<span class="hero-meta-more" id="hero-meta-more">', 1)
            more = rest.split("</span>", 1)[0]
            self.assertEqual(re.findall(r'<a class="hero-board[^"]*" href="([^"]+)"', before), core, name)
            more_hrefs = re.findall(r'<a class="hero-board[^"]*" href="([^"]+)"', more)
            want_more = [h for h, _, _ in ORDER[5:]] + ([] if name in MAIN_PAGES else ["idol-stay.html"])
            self.assertEqual(more_hrefs, want_more, name)
            # 현재 페이지가 '더보기' 쪽이면 기본 펼침(data-more-open="true") + '접기 ▴' 문구
            if name in MORE_OPEN_PAGES:
                self.assertIn('<div class="hero-meta" data-more-open="true">', text, name)
                self.assertIn('aria-expanded="true"', hero, name)
            else:
                self.assertNotIn('data-more-open="true"', hero, name)
                self.assertIn('aria-expanded="false"', hero, name)
            for needle in ('data-ko-more="더보기 ▾"', 'data-ja-more="もっと見る ▾"', 'data-ko-less="접기 ▴"', 'data-ja-less="閉じる ▴"'):
                self.assertIn(needle, hero, (name, needle))
            self.assertIn('<script src="assets/hero-more.js?v=20261229a" defer></script>', text, name)

    def test_legacy_nav_core5_more_span_and_toggle_button(self):
        core = [h for h, _, _ in ORDER[:5]]
        for name in LEGACY_NAV_PAGES:
            text = read(name)
            m = re.search(r'<nav class="nav"[^>]*>(.*?)</nav>', text, re.S)
            nav = m.group(1)
            self.assertEqual(len(re.findall(r'class="nav-btn hero-more-btn"', nav)), 1, name)
            before, rest = nav.split('<span class="hero-meta-more" id="hero-meta-more">', 1)
            more = rest.split("</span>", 1)[0]
            self.assertEqual(re.findall(r'<a class="nav-btn[^"]*" href="([^"]+)"', before), core, name)
            self.assertEqual(re.findall(r'<a class="nav-btn[^"]*" href="([^"]+)"', more),
                             [h for h, _, _ in ORDER[5:]] + ["idol-stay.html"], name)
            nav_tag = re.search(r'<nav class="nav"[^>]*>', text).group(0)
            if name in MORE_OPEN_PAGES:
                self.assertIn('data-more-open="true"', nav_tag, name)
                self.assertIn('aria-expanded="true"', nav, name)
            else:
                self.assertNotIn('data-more-open="true"', nav_tag, name)
                self.assertIn('aria-expanded="false"', nav, name)
            self.assertIn('<script src="assets/hero-more.js?v=20261229a" defer></script>', text, name)

    def test_hero_more_js_exists_and_toggles(self):
        js = read("assets/hero-more.js")
        for needle in ("hero-more-btn", "data-more-open", "aria-expanded", "data-ko-less", "data-ja-less", "MutationObserver"):
            self.assertIn(needle, js, needle)
        self.assertTrue((ROOT / "assets" / "hero-more.js").is_file())

    def test_generators_emit_more_span_and_toggle(self):
        import oshiste_rookies as rook
        import oshiste_free_live as fl
        import oshiste_landing as landing
        hero = rook._hero_meta_html()
        self.assertIn('<span class="hero-meta-more" id="hero-meta-more">', hero)
        self.assertIn('class="hero-board hero-more-btn"', hero)
        self.assertIn("assets/landing.css?v=20261230a", read("scripts/oshiste_rookies.py"))
        self.assertIn("assets/hero-more.js?v=20261229a", read("scripts/oshiste_rookies.py"))
        self.assertIn("assets/landing.css?v=20261230a", read("scripts/oshiste_free_live.py"))
        self.assertIn("assets/hero-more.js?v=20261229a", read("scripts/oshiste_free_live.py"))
        self.assertIn("assets/landing.css?v=20261230a", read("scripts/oshiste_landing.py"))
        self.assertIn("assets/hero-more.js?v=20261229a", read("scripts/oshiste_landing.py"))
        self.assertIn('<span class="hero-meta-more" id="hero-meta-more">', read("scripts/oshiste_landing.py"))
        for name in MAIN_PAGES:
            self.assertIn("assets/hero-more.js?v=20261229a", read(name), name)


if __name__ == "__main__":
    unittest.main()
