# -*- coding: utf-8 -*-
"""오시스테 전 페이지 공통 상단 탭 순서 (2026-12-28 승인).

① 🏆 랭킹 → ② 🌟 이달의 신인 → ③ 📰 뉴스 → ④ 🎉 기념일 → ⑤ 🔥 주목 TOP 10 → ⑥ 🏟️ 회장 가이드 → ⑦ 🗓️ 내 원정
→ ⑧ 📣 광고·홍보·배너 → ⑨ 🎟️ 게시판 → ⑩ 🛍 굿즈·체키 주문 → ⑪ 🎂 공동구매 → ⑫ 👑 오시 게시판
→ (메인 idol-stay 제외 서브페이지 맨 끝) 🎤 공연 일정

- KO·JA 모두 같은 순서 · 모든 항목이 data-ko / data-ja 쌍을 가진다
- 우측 상단 고정 큰 버튼 🎫 티켓 양도·교환 게시판(top-board)은 그대로 유지
- 생성기(scripts/oshiste_landing.py · scripts/oshiste_rookies.py)와 템플릿도 같은 순서
- 세로 모바일에서 모든 공개 페이지 상단 탭이 한 줄 가로 스와이프(idol-stay 와 동일)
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

    def test_mobile_horizontal_scroll_tab_bar_on_every_page_css(self):
        for css in CSS_FILES:
            text = read(css)
            self.assertIn(".hero-meta { flex-wrap: nowrap; align-items: center; gap: 6px; overflow-x: auto;", text, css)
            self.assertIn(".hero-meta > * { flex: 0 0 auto; white-space: nowrap; }", text, css)
        # board.html 은 자체 인라인 CSS
        board = read("board.html")
        self.assertIn(".hero-meta { flex-wrap: nowrap; align-items: center; gap: 6px; overflow-x: auto;", board)
        # 광고·쇼핑·공동구매·법적 표시 페이지의 .nav 도 모바일에서 한 줄 스와이프
        for name in LEGACY_NAV_PAGES:
            self.assertIn(".nav { flex-wrap: nowrap; align-items: center; gap: 6px; overflow-x: auto;", read(name), name)
        # idol-stay 는 기존 규칙 유지
        for name in MAIN_PAGES:
            self.assertIn(".hero-meta { display: flex; flex-wrap: nowrap; align-items: center; gap: 6px; overflow-x: auto;", read(name), name)


if __name__ == "__main__":
    unittest.main()
