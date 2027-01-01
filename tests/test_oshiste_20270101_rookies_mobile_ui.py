"""2027-01-01 세나님 캡처(IMG_5602) — 오시스테 모바일 UI 4곳 다듬기 회귀 테스트.

1. 제목 끝 `!`/`!!` 한 글자만 다음 줄로 떨어지지 않게 (rookies · free-live · landing · idol-stay 공통 헬퍼)
2. `公式スケジュール確認` 같은 시간 미확인 문구를 지도 버튼 옆이 아닌 깔끔한 보조 메타 줄로 정렬
3. 회장 + Googleマップ 배치를 모든 카드에서 같은 구조로 통일 (rookies · idol-stay)
4. 액션 버튼 줄을 가득 채워 정렬 + 팀 CTA 문구를 실제 링크 동작(공연＋숙소)에 맞게 JA/KO 통일

개별 카드·문구를 하드코딩하지 않고 생성기·공통 CSS·공통 헬퍼가 규칙을 지키는지 확인한다.
표준 라이브러리만 쓴다.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_landing as landing  # noqa: E402
import oshiste_rookies as rook  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

WJ = "\u2060"
NBSP = "\u00a0"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def css_rule(text: str, selector: str) -> str:
    """첫 번째 `selector { ... }` 규칙 본문을 돌려준다(없으면 빈 문자열)."""
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    return m.group(1) if m else ""


class ProtectTitleTests(unittest.TestCase):
    """공통 제목 헬퍼 — `!`/`!!` 는 직전 글자와 붙이고, 끝 영문 두 낱말은 NBSP 로 묶는다."""

    def test_trailing_bang_phrase_glued(self):
        out = landing.protect_title("あかつきフェス with チアフル☆メルティー DEBUT LIVE!!")
        self.assertIn("DEBUT" + NBSP + "LIVE" + WJ + "!" + WJ + "!", out)
        self.assertNotIn("LIVE" + NBSP + "!", out)  # NBSP 는 DEBUT–LIVE 사이만

    def test_bang_is_glued_to_even_korean_title(self):
        out = landing.protect_title("아카츠키페스 with 치아후루☆메루티 DEBUT LIVE!!")
        self.assertIn("DEBUT" + NBSP + "LIVE" + WJ + "!" + WJ + "!", out)

    def test_inner_bang_and_mid_title(self):
        self.assertIn("LEVEL UP" + WJ + "!" + WJ + "!", landing.protect_title("LEVEL UP!!〜ふぁんたす！新体制お披露目対バン〜"))
        self.assertTrue(landing.protect_title("アンスリューム 新体制デビューライブ『にゅ〜あんすっ !』").endswith("すっ" + WJ + "!』"))

    def test_plain_title_unchanged(self):
        self.assertEqual(landing.protect_title("大阪お披露目無銭公演 -黎明-"), "大阪お披露目無銭公演 -黎明-")
        self.assertEqual(landing.protect_title(""), "")

    def test_nowrap_html_wraps_bang_phrase_and_tokens(self):
        # Safari(WKWebView) 는 break-word 에서 WJ 를 무시하고 `!` 를 쪼개므로 nowrap span 으로 묶는다(IMG_5606)
        html = landing.protect_title_html("あかつきフェス with チアフル☆メルティー DEBUT LIVE!!")
        self.assertIn('<span class="nw">DEBUT LIVE!!</span>', html)
        self.assertTrue(html.endswith('<span class="nw">DEBUT LIVE!!</span>'))
        tok = landing.protect_title_html("LEVEL UP!!〜ふぁんたす！新体制お披露目対バン〜")
        self.assertIn('<span class="nw">UP!!</span>', tok)
        self.assertIn('<span class="nw">ふぁんたす！</span>', tok)
        self.assertIn('<span class="nw">無銭！ぷちわんまん！</span>', landing.protect_title_html("無銭！ぷちわんまん！「みんなに会いたくて🐏」"))
        self.assertEqual(landing.protect_title_html("大阪お披露目無銭公演 -黎明-"), "大阪お披露目無銭公演 -黎明-")
        self.assertEqual(landing.protect_title_html(""), "")
        # 너무 긴 토막은 묶지 않는다(좁은 화면 가로 넘침 방지)
        long_bang = "あ" * 30 + "！"
        self.assertNotIn('class="nw"', landing.protect_title_html(long_bang))


class RookiesMobileUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("rookies.html")
        cls.style = cls.html.split("<style>", 1)[1].split("</style>", 1)[0]
        cls.cards = {re.search(r'data-id="([^"]+)"', t).group(1): t
                     for t in re.findall(r'<article class="rk-card"[^>]*>.*?</article>', cls.html, re.S)}

    def test_1_title_wrap_does_not_orphan_exclamation(self):
        rule = css_rule(self.style, ".rk-title")
        self.assertIn("word-break: keep-all", rule)
        self.assertIn("overflow-wrap: break-word", rule)
        self.assertNotIn("overflow-wrap: anywhere", rule)
        # 지금 화면의 문제 제목(あかつきフェス … DEBUT LIVE!!)에는 NBSP·WORD JOINER 와 nowrap span 이 함께 있다
        card = self.cards.get("portal-gori-ab0321035e") or next((t for t in self.cards.values() if "DEBUT LIVE" in t), None)
        self.assertIsNotNone(card)
        self.assertIn("DEBUT" + NBSP + "LIVE" + WJ + "!", card)
        self.assertIn('data-ko-html="', card)
        self.assertIn('data-ja-html="', card)
        self.assertIn('&lt;span class=&quot;nw&quot;&gt;DEBUT LIVE!!&lt;/span&gt;', card)
        self.assertIn('<span class="nw">DEBUT LIVE!!</span></h3>', card)
        # 카드 제목 생성은 공통 헬퍼(protect_title · protect_title_html)를 거친다
        src = read("scripts/oshiste_rookies.py")
        self.assertIn("landing.protect_title(", src)
        self.assertIn("landing.protect_title_html(", src)
        # 공통 CSS nowrap 유틸 + language toggle 도 html 쌍을 반영한다
        self.assertIn(".nw { white-space: nowrap; }", read("assets/landing.css"))
        js = read("assets/landing.js")
        self.assertIn('el.getAttribute(lang === "ja" ? "data-ja-html" : "data-ko-html")', js)
        self.assertIn("el.innerHTML = html;", js)

    def test_2_schedule_text_is_separate_meta_line(self):
        # 시간 문구(.rk-time)는 지도 버튼과 같은 보조 줄(.rk-meta-sub) 안에서 왼쪽, 지도는 오른쪽
        for eid, block in self.cards.items():
            self.assertIn('<div class="rk-meta-sub">', block, eid)
            sub = re.search(r'<div class="rk-meta-sub">(.*?)</div>', block, re.S)
            self.assertTrue(sub, eid)
            self.assertIn('class="rk-time"', sub.group(1), eid)
            self.assertIn('class="rk-link map"', sub.group(1), eid)
            self.assertLess(sub.group(1).index('class="rk-time"'), sub.group(1).index('class="rk-link map"'), eid)
        self.assertIn("flex-direction: column", css_rule(self.style, ".rk-meta"))
        sub_rule = css_rule(self.style, ".rk-meta-sub")
        self.assertIn("display: flex", sub_rule)
        self.assertIn("justify-content: space-between", sub_rule)
        # 공식 스케줄 확인 카드도 같은 구조 안에서 일반 시간 카드와 같은 톤(.rk-time)
        sched_cards = [t for t in self.cards.values() if "公式スケジュール確認" in t]
        self.assertGreaterEqual(len(sched_cards), 1)
        for block in sched_cards:
            self.assertRegex(block, r'<span class="rk-time"[^>]*>공식 스케줄 확인</span>')
            self.assertRegex(block, r'<div class="rk-meta-sub"><span class="rk-time"[^>]*>.*?</span><a class="rk-link map"')

    def test_3_venue_and_map_layout_uniform(self):
        # 회장은 자기 줄(.rk-venue), 아래 보조 줄에 시간 + 지도 칩 — 모든 카드가 같은 순서·구조
        for eid, block in self.cards.items():
            meta = re.search(r'<div class="rk-meta">(.*?)</div></div>', block, re.S)
            self.assertTrue(meta, eid)
            self.assertRegex(block, r'<div class="rk-meta"><span class="rk-venue"[^>]*>[^<]+</span><div class="rk-meta-sub">', eid)
        self.assertIn("margin-left: auto", css_rule(self.style, ".rk-meta .rk-link.map"))
        # 390px 에서도 지도 칩이 다음 줄로 밀리지 않게 회장 줄과 보조 줄을 분리

    def test_4_action_links_fill_rows_and_cta_wording_unified(self):
        link_rule = css_rule(self.style, ".rk-link")
        self.assertIn("min-height: 36px", link_rule)  # 모바일 터치 기준 유지
        self.assertIn("flex: 1 1 auto", link_rule)
        self.assertIn("justify-content: center", link_rule)
        self.assertIn("padding: 0 10px", link_rule)
        self.assertIn("font-size: 11px", link_rule)
        # JA/KO CTA 문구 통일 — 실제 링크(idol-stay.html?team=)는 팀 공연＋그 공연의 숙소 빈방을 함께 연다
        n = 0
        for eid, block in self.cards.items():
            for a in re.findall(r'<a class="rk-link team-cal"[^>]*>', block):
                self.assertIn('data-ko="📅 이 팀 공연·숙소 보기" data-ja="📅 このチームの公演・宿泊を見る"', a, eid)
                n += 1
        self.assertEqual(n, len(self.cards))


class SharedOtherPagesTests(unittest.TestCase):
    """같은 카드/버튼 패턴을 쓰는 다른 페이지에도 같은 규칙이 적용됐는지."""

    def test_landing_pages_titles_break_word_and_protected(self):
        css = read("assets/landing.css")
        rule = css_rule(css, ".ev-artist")
        self.assertIn("overflow-wrap: break-word", rule)
        self.assertNotIn("overflow-wrap: anywhere", rule)
        src = read("scripts/oshiste_landing.py")
        self.assertIn("def protect_title", src)
        self.assertIn("protect_title(ev.get(\"artistKo\")", src)
        # 실제 생성 페이지(osaka-chika-idol)의 あかつきフェス 제목에 보호 문자·nowrap span 이 들어갔다
        page = read("osaka-chika-idol.html")
        self.assertIn("DEBUT" + NBSP + "LIVE" + WJ + "!", page)
        self.assertIn('<span class="nw">DEBUT LIVE!!</span>', page)
        self.assertIn("protect_title_html", src)

    def test_free_live_title_uses_break_word_and_helper(self):
        html = read("free-live.html")
        style = html.split("<style>", 1)[1].split("</style>", 1)[0]
        rule = css_rule(style, ".fl-title")
        self.assertIn("word-break: keep-all", rule)
        self.assertIn("overflow-wrap: break-word", rule)
        self.assertNotIn("overflow-wrap: anywhere", rule)
        self.assertIn(WJ, html)
        self.assertIn('<span class="nw">', html)
        self.assertIn('data-ko-html="', html)
        src = read("scripts/oshiste_free_live.py")
        self.assertIn("landing.protect_title", src)
        self.assertIn("landing.protect_title_html", src)

    def test_idol_stay_artist_protected_and_venue_map_uniform(self):
        src = read("scripts/sync_idol_stay.py")
        self.assertIn("oshiste_landing.protect_title_html(artist_ko)", src)
        self.assertIn("highlight_idol_keyword_nowrap(artist_ja)", src)
        self.assertIn("oshiste_landing.protect_title_html(artist_ja)", src)
        # nowrap+키워드 강조 결합(키워드 없는 제목은 기존 highlight 와 같은 출력)
        self.assertEqual(idol.highlight_idol_keyword_nowrap("天女神樂主催『鳴海旭生誕祭2026』"),
                         "天女神樂主催『鳴海旭<mark class=\"kw-mark\">生誕</mark>祭2026』")
        out = idol.highlight_idol_keyword_nowrap("あかつきフェス with チアフル☆メルティー DEBUT LIVE!!")
        self.assertRegex(out, r'<span class="nw">DEBUT (<mark class="kw-mark">[^<]+</mark> )?.*!!</span>')
        self.assertIn('<div class="meta-item venue-item">', src)
        tpl = read("config/idol_stay_template.html")
        # 2027-01-01 핫픽스(IMG_5609): `flex: 1 1 0` 은 라벨과 같은 줄에 들어가 폭 0 으로 무너졌다 → 회장 줄은 2열 그리드.
        # 상세 가드: tests/test_oshiste_20270101_venue_grid_hotfix.py
        self.assertNotIn(".meta-item.venue-item .meta-val { flex: 1 1 0; }", tpl)
        self.assertIn(".meta-item.venue-item { display: grid; grid-template-columns: minmax(0, 1fr) auto;", tpl)
        self.assertIn(".nw { white-space: nowrap; }", tpl)

    def test_venues_mobile_action_row_fills_rows(self):
        css = read("assets/venues.css")
        tail = css[css.rindex("@media (max-width: 599.98px)"):]
        self.assertIn(".venue-link { flex: 1 1 auto; padding: 0 10px; font-size: 11.8px; min-width: 0; }", tail)

    def test_ranking_team_aria_aligned_to_lodging_wording(self):
        js = read("assets/ranking.js")
        self.assertIn('teamLinkAria: function (team) { return team + " 공연·숙소 보기"; }', js)
        self.assertIn('teamLinkAria: function (team) { return team + " の公演・宿泊を見る"; }', js)


if __name__ == "__main__":
    unittest.main()
