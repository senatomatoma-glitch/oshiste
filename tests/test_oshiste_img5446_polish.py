"""IMG_5446 후속 3건 — ① 만실 박스에 실제 Airbnb 주변 숙소 검색 버튼 ② 제목 'SP' 단독 하이라이트 제거
③ 상단 시간 칩 · 상세 OPEN/START · 하단 메모 '시간:' 3중 반복 정리 (2026-12-27 세나님 승인 '개선 보완해줘').

- 만실(full)·확인 범위 밖(unknown) 안내박스(.nook-status) 바로 아래에 실제 Airbnb 주변 숙소 검색 버튼
  (.nook-search-btn · KO href=airbnb.co.kr / JA data-ja-href=airbnb.jp)을 붙이고, 문구를 '옆 버튼' → '아래 버튼'으로 맞춘다.
- 제목 하이라이트(<mark class="kw-mark">)는 'SP' 를 단독으로 강조하지 않는다(키워드 배지·필터 판정은 그대로).
- 시간 칩(.time-chip)이 이미 보여 주는 시간이면 상세의 OPEN/START 줄과 하단 메모의 '시간:' 줄을 뺀다.
   (timeText 가 더 자세한 경우처럼 값이 다르면 상세 OPEN/START 줄은 남긴다.)
"""
import datetime
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
try:
    from _oshiste_page import full_idol_stay_html as _full_page
except ImportError:
    from tests._oshiste_page import full_idol_stay_html as _full_page

TODAY = datetime.date(2026, 12, 27)
AIRBNB_KO = ("https://www.airbnb.co.kr/s/Chuo-Ward--Osaka--Japan/homes"
             "?checkin=2026-12-27&checkout=2026-12-28&adults=2")
AIRBNB_JA = AIRBNB_KO.replace("www.airbnb.co.kr", "www.airbnb.jp")
AIRBNB_KO_ESC = AIRBNB_KO.replace("&", "&amp;")
AIRBNB_JA_ESC = AIRBNB_JA.replace("&", "&amp;")

EV = {
    "id": "x1", "cat": "chika", "catLabel": "지하아이돌", "region": "osaka", "regionLabel": "오사카",
    "artist": "테스트", "venue": "GRAFFY HALL", "start": "2026-12-27", "end": "2026-12-27",
    "dateLabel": "2026.12.27(일)", "time": "OPEN 17:00 / START 17:00",
    "ticketNote": "자동 수집 · 최신 정보는 공식 페이지에서 확인", "nook": True,
}


def _av(status, url=AIRBNB_KO, free=None):
    return {
        "id": "x1", "status": status,
        "stay": {"checkin": "2026-12-27", "checkout": "2026-12-28", "nights": 1},
        "nearbySearchUrl": url,
        "freeRooms": free or [], "freeCount": len(free or []),
    }


class NookSearchButtonTests(unittest.TestCase):
    """만실·확인 범위 밖 박스 — '隣のボタン'만 있고 버튼이 없던 문제 → 실제 Airbnb 검색 버튼을 붙인다."""

    def _assert_search_button(self, html):
        self.assertIn('class="nook-search-btn"', html)
        self.assertIn('href="%s"' % AIRBNB_KO_ESC, html)
        self.assertIn('data-ko-href="%s"' % AIRBNB_KO_ESC, html)
        self.assertIn('data-ja-href="%s"' % AIRBNB_JA_ESC, html)
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn('data-ko="주변 숙소 검색" data-ja="周辺の宿を検索"', html)
        self.assertIn("아래 버튼에서 주변 숙소를 검색하실 수 있습니다.", html)
        self.assertNotIn("옆 버튼", html)

    def test_full_room_box_has_real_airbnb_search_button(self):
        html = idol.render_nook_status(dict(EV), _av("full"), TODAY)
        self.assertIn('<div class="nook-status full-room">', html)
        self.assertIn("예약이 마감되었습니다", html)
        self._assert_search_button(html)
        # 박스 밖(바로 아래 형제)에 둔다 — .nook-status innerHTML 복원이 href 전환을 덮지 않게.
        self.assertNotIn('class="nook-search-btn"', html.split("</div>")[0])

    def test_unknown_room_box_has_real_airbnb_search_button(self):
        html = idol.render_nook_status(dict(EV), _av("unknown"), TODAY)
        self.assertIn('<div class="nook-status unknown-room">', html)
        self.assertIn("아직 확인 범위 밖입니다", html)
        self._assert_search_button(html)

    def test_open_room_box_keeps_room_links_without_extra_search_button(self):
        rooms = [{"label": "누쿠하우스 4 · 달빛 테라스",
                  "bookingUrl": "https://www.airbnb.co.kr/rooms/1738341041853429094"}]
        html = idol.render_nook_status(dict(EV), _av("open", free=rooms), TODAY)
        self.assertIn('class="nook-status open-room"', html)
        self.assertIn('class="mini-room-link"', html)
        self.assertNotIn("nook-search-btn", html)

    def test_mini_skips_search_button_and_button_sentence(self):
        html = idol.render_nook_status(dict(EV), _av("full"), TODAY, mini=True)
        self.assertIn("예약이 마감되었습니다", html)
        self.assertNotIn("nook-search-btn", html)
        self.assertNotIn("아래 버튼", html)

    def test_card_renders_search_button_after_full_box(self):
        card = idol.render_card(dict(EV), _av("full"), TODAY)
        self.assertIn('<div class="nook-status full-room">', card)
        m = re.search(r'</div>\s*<a class="nook-search-btn" [^>]*>주변 숙소 검색</a>', card)
        self.assertIsNotNone(m, "search button must sit right below the full-room box")
        self.assertIn('data-ja-href="%s"' % AIRBNB_JA_ESC, m.group(0))

    def test_template_has_button_styles_and_new_ja_message(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn(".nook-search-btn {", tpl)
        self.assertIn(".nook-search-btn::before", tpl)
        self.assertIn("下のボタンから周辺の宿を検索できます。", tpl)
        self.assertIn("아래 버튼에서 주변 숙소를 검색하실 수 있습니다", tpl)
        self.assertNotIn("隣のボタン", tpl)
        self.assertNotIn("옆 버튼으로", tpl)


class SpHighlightTests(unittest.TestCase):
    """제목 속 'SP' 단독 핑크 하이라이트 제거 — 'スペシャル'의 준말이라 강조하지 않는다."""

    def test_sp_alone_is_not_highlighted(self):
        title = "もあしすと歌い納め大忘年会！ 〜2026年もありがとSP♡〜"
        self.assertEqual(idol.highlight_idol_keyword(title), title)
        self.assertNotIn("kw-mark", idol.highlight_idol_keyword(title))

    def test_other_idol_keywords_still_highlighted_without_sp(self):
        self.assertEqual(idol.highlight_idol_keyword("年末SP ライブ"),
                         '年末SP <mark class="kw-mark">ライブ</mark>')
        self.assertEqual(idol.highlight_idol_keyword("Rinka 1st One-Man Tour"),
                         'Rinka 1st <mark class="kw-mark">One-Man</mark> Tour')

    def test_has_idol_keyword_keeps_sp_for_badge_and_filter(self):
        # 키워드 배지·라이브하우스 필터 판정(_IDOL_KW)은 그대로 SP 를 포함한다.
        self.assertTrue(idol.has_idol_keyword({"artist": "〜2026年もありがとSP♡〜"}))
        self.assertTrue(idol.has_idol_keyword({"artist": "年末SP"}))

    def test_card_title_attr_has_no_sp_mark(self):
        ev = dict(EV, id="x-sp", artist="もあしすと歌い納め大忘年会！ 〜2026年もありがとSP♡〜",
                  tour=None, artwork=None)
        card = idol.render_card(ev, _av("na", url=AIRBNB_KO), TODAY)
        self.assertNotIn('&lt;mark class=&quot;kw-mark&quot;&gt;SP&lt;/mark&gt;', card)
        self.assertIn("〜2026年もありがとSP♡〜", card)


class TimeDedupeTests(unittest.TestCase):
    """상단 시간 칩 · 상세 OPEN/START · 하단 메모 '시간:' 3중 반복 정리."""

    def test_card_with_matching_time_chip_drops_detail_row_and_memo_time(self):
        card = idol.render_card(dict(EV), _av("na"), TODAY)
        self.assertIn('class="time-chip"', card)
        self.assertIn('data-ko="OPEN 17:00 / START 17:00" data-ja="OPEN 17:00 / START 17:00"', card)
        # 상세(event-info) OPEN/START 줄 · 하단 메모 '시간:' 줄 모두 빠진다
        self.assertNotIn('data-ko="OPEN/START" data-ja="OPEN/START">OPEN/START</span>', card)
        self.assertNotIn("<strong>시간:</strong> OPEN 17:00", card)
        self.assertNotIn("時間：&lt;/strong&gt; OPEN 17:00", card)
        # 자동 안내문·연동 숙박 줄은 유지
        self.assertIn("최신 정보는 공식 페이지에서 확인<br>", card)
        self.assertIn("<strong>연동 숙박:</strong>", card)
        # 상단 일정 줄은 그대로
        self.assertIn('class="meta-item date-item"', card)

    def test_detail_row_kept_when_time_text_differs_from_chip(self):
        # timeText 가 time 보다 자세한 경우(포털 'START 12:00' 등)는 상세 OPEN/START 줄을 남긴다.
        ev = dict(EV, id="x2", time="OPEN 12:00 / START 13:00", timeText="START 12:00")
        card = idol.render_card(ev, _av("na"), TODAY)
        self.assertIn('class="time-chip"', card)
        self.assertIn('data-ko="OPEN/START" data-ja="OPEN/START">OPEN/START</span>', card)
        self.assertIn("START 12:00</span>", card)
        # 하단 메모의 '시간:' 줄은 칩이 시간을 보여 주므로 여전히 뺀다
        self.assertNotIn("<strong>시간:</strong>", card)

    def test_card_without_clock_shows_time_in_bottom_memo_only(self):
        ev = dict(EV, id="x3", time="공식 스케줄 확인", ticketNote=None)
        card = idol.render_card(ev, _av("na"), TODAY)
        self.assertNotIn('class="time-chip"', card)
        self.assertIn("<strong>시간:</strong> 공식 스케줄 확인", card)

    def test_korea_card_without_time_or_note_has_no_empty_access_box(self):
        ev = dict(EV, id="x4", region="korea", regionLabel="서울", nook=False, time="", ticketNote=None)
        card = idol.render_card(ev, _av("na"), TODAY)
        self.assertNotIn('class="access-box"', card)


class GeneratedPageTests(unittest.TestCase):
    """생성 페이지(인라인 40장 + 지연 로딩 청크 전체)에서도 같은 규칙이 적용됐는지."""

    @classmethod
    def setUpClass(cls):
        cls.html = _full_page()
        cls.cards = re.findall(r'<article class="ticket[\s\S]*?</article>', cls.html)

    def test_no_card_repeats_time_in_chip_and_bottom_memo(self):
        both = [c for c in self.cards if 'class="time-chip"' in c and "<strong>시간:</strong>" in c]
        self.assertEqual(both, [], "time-chip 이 있는 카드의 하단 메모에 시간 줄이 남아 있다")

    def test_no_sp_only_kw_mark_in_titles(self):
        self.assertNotIn("&lt;mark class=&quot;kw-mark&quot;&gt;SP&lt;/mark&gt;", self.html)
        self.assertNotIn('<mark class="kw-mark">SP</mark>', self.html)

    def test_every_full_room_box_is_followed_by_airbnb_search_button(self):
        boxes = re.findall(r'<div class="nook-status full-room">[\s\S]*?</div>\s*'
                           r'(?:<a class="nook-search-btn"[^>]*>[^<]*</a>)?', self.html)
        self.assertGreater(len(boxes), 20)
        with_btn = [b for b in boxes if "nook-search-btn" in b]
        self.assertEqual(len(with_btn), len(boxes), "만실 박스에 검색 버튼이 없다")
        for b in with_btn:
            self.assertIn("https://www.airbnb.co.kr/", b)
            self.assertIn('data-ja-href="https://www.airbnb.jp/', b)
            self.assertIn('target="_blank"', b)
            self.assertIn('rel="noopener noreferrer"', b)
            self.assertIn("아래 버튼에서 주변 숙소를 검색하실 수 있습니다.", b)

    def test_no_old_neighbor_button_phrase_in_page(self):
        self.assertNotIn("옆 버튼", self.html)
        self.assertNotIn("隣のボタン", self.html)


if __name__ == "__main__":
    unittest.main()
