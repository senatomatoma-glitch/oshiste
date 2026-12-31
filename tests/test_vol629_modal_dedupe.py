# -*- coding: utf-8 -*-
"""🛠️ 오시스테 vol.629 — 반복 키워드 하이라이트 1회 · 상세 모달 중복 정리 회귀 테스트 (2026-12-31).

세나님 캡처(IMG_5586 · ガールズ×ガールズ×ガールズ vol.629 상세 모달) 기준:
1) highlight_idol_keyword(): 같은 키워드(대소문자 무시)는 제목당 첫 1회만 <mark class="kw-mark">.
   - 'ガールズ×ガールズ×ガールズ vol.629' → ガールズ 마크 1개
   - 'LIVE PARTY No Live, No Life' → LIVE 마크 1개 (대소문자 무시)
   - 서로 다른 키워드(生誕·LIVE 등)는 그대로 모두 강조
2) 상세(event-info) 会場 줄은 상단 카드(meta-grid)와 중복이라 Googleマップ 칩을 다시 그리지 않는다.
   - 지도 링크(venue-map-link)는 카드당 0 또는 1개 (주소·메모 있는 회장만 상세 회장 줄 유지)
3) '公式ページでご確認' 계열 안내문은 카드당 1회 이하.
   - walkin unknown 행이 이미 '公式確認要/公式情報で要確認' 이라 별도 안내문을 반복하지 않는다.
   - 完売 경고 꼬리도 반복하지 않는다.
4) 공식 링크 버튼(official-link)이 바로 위에 있으면 포괄 안내문 '최신 정보는 공식 페이지에서 확인' 은 뺀다.
   (detailUrl 없는 카드는 기존처럼 유지)
5) 생성물(idol-stay.html 인라인 + chunk 29) 전 카드 불변식 — 반복 0.
"""
import datetime
import glob
import html as html_mod
import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

TODAY = datetime.date(2026, 12, 31)
EV = {
    "id": "x-vol629", "cat": "chika", "catLabel": "지하아이돌", "region": "tokyo", "regionLabel": "도쿄·요코하마",
    "artist": "ガールズ×ガールズ×ガールズvol.629", "artistJa": "ガールズ×ガールズ×ガールズvol.629",
    "artistKo": "걸즈×걸즈×걸즈vol.629",
    "venue": "中目黒SPARK JOY", "start": "2026-12-31", "end": "2026-12-31",
    "dateLabel": "2026.12.31(목)", "time": "START 18:00",
    "ticketNote": "자동 수집 · 최신 정보는 공식 페이지에서 확인",
    "detailUrl": "https://idol-live.net/events/91976",
    "walkIn": "unknown", "nook": False,
}


def _av(state="na"):
    return {"id": "x-vol629", "status": state,
            "stay": {"checkin": "2026-12-31", "checkout": "2027-01-01", "nights": 1},
            "nearbySearchUrl": "https://example.test", "freeRooms": [], "freeCount": 0}


class KeywordHighlightOnceTests(unittest.TestCase):
    def test_repeated_same_keyword_marked_once(self):
        self.assertEqual(idol.highlight_idol_keyword("ガールズ×ガールズ×ガールズvol.629"),
                         '<mark class="kw-mark">ガールズ</mark>×ガールズ×ガールズvol.629')

    def test_case_insensitive_repeat_marked_once(self):
        out = idol.highlight_idol_keyword("LIVE PARTY No Live, No Life")
        self.assertEqual(out.count('class="kw-mark"'), 1)
        self.assertEqual(out.count('<mark class="kw-mark">LIVE</mark>'), 1)
        self.assertIn("No Live, No Life", out)

    def test_distinct_keywords_all_marked(self):
        out = idol.highlight_idol_keyword("年末SP ライブ 生誕")
        self.assertEqual(re.findall(r'<mark class="kw-mark">(.*?)</mark>', out), ["ライブ", "生誕"])
        self.assertNotIn("SP</mark>", out)

    def test_existing_escape_behaviour_unchanged(self):
        self.assertEqual(idol.highlight_idol_keyword("<b>IDOL</b> & LIVE"),
                         "&lt;b&gt;<mark class=\"kw-mark\">IDOL</mark>&lt;/b&gt; &amp; <mark class=\"kw-mark\">LIVE</mark>")


class ModalDedupeTests(unittest.TestCase):
    def test_vol629_card_has_single_map_and_single_official_confirm(self):
        card = idol.render_card(dict(EV), _av(), TODAY)
        # ① 제목 하이라이트 1개
        self.assertIn('data-ja-html="&lt;mark class=&quot;kw-mark&quot;&gt;ガールズ&lt;/mark&gt;×ガールズ×ガールズvol.629"', card)
        self.assertEqual(card.count("kw-mark"), 1)
        # ② Googleマップ 1개 (상세 会場 줄 없음)
        self.assertEqual(card.count('class="venue-map-link'), 1)
        self.assertEqual(card.count('data-ja="会場"'), 0)
        # ③ '公式ページでご確認' 1회 (walkin 행이 당일권 안내를 이미 함)
        self.assertEqual(card.count("公式ページでご確認"), 1)
        self.assertNotIn("当日券の有無は公式ページでご確認ください。", card)
        # ④ 공식 링크 버튼은 유지, 포괄 안내문은 중복이라 제거
        self.assertIn('class="official-link"', card)
        self.assertIn('data-ja="🔗 公式スケジュールページで確認"', card)
        self.assertNotIn("最新情報は公式ページで確認", card)
        # detailUrl 폴백 チケット 칩은 비미니에서 제거(버튼이 같은 URL 을 맡음)
        self.assertNotIn('class="info-chip ticket-chip"', card)

    def test_card_without_detail_url_keeps_generic_note(self):
        ev = dict(EV, id="x-nodetail", detailUrl=None)
        card = idol.render_card(ev, _av(), TODAY)
        self.assertIn("최신 정보는 공식 페이지에서 확인", card)
        self.assertNotIn('class="official-link"', card)

    def test_mini_keeps_detail_url_fallback_ticket_chip(self):
        html = idol.render_event_info(dict(EV), mini=True)
        self.assertIn('class="info-chip ticket-chip"', html)

    def test_sold_out_warning_has_no_repeated_confirm_tail(self):
        ev = dict(EV, artist="【SOLD OUT】ONLY HOLY NIGHT")
        card = idol.render_card(ev, _av(), TODAY)
        self.assertIn("⚠️ 完売の表記がある公演です。", card)
        self.assertNotIn("当日券は公式ページでご確認ください。", card)


class BuiltCardsInvariantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        cls.cards = re.findall(r'<article class="ticket.*?</article>', page, re.S)
        for f in sorted(glob.glob(str(ROOT / "data" / "idol_stay_events_chunk_*.json"))):
            cls.cards += json.loads(Path(f).read_text(encoding="utf-8")).get("html") or []

    def test_cards_present(self):
        self.assertGreater(len(self.cards), 2000)

    def test_no_repeated_same_keyword_highlight(self):
        bad = []
        for c in self.cards:
            m = re.search(r'data-ja-html="(.*?)"', c, re.S)
            h = html_mod.unescape(m.group(1)) if m else ""
            marks = [x.casefold() for x in re.findall(r'<mark class="kw-mark">(.*?)</mark>', h)]
            if any(v >= 2 for v in Counter(marks).values()):
                bad.append(re.search(r'data-id="([^"]+)"', c).group(1))
        self.assertEqual(bad[:5], [])

    def test_every_card_has_at_most_one_map_link(self):
        bad = [re.search(r'data-id="([^"]+)"', c).group(1)
               for c in self.cards if c.count('class="venue-map-link') >= 2]
        self.assertEqual(bad[:5], [])

    def test_every_card_has_at_most_one_official_confirm_phrase(self):
        bad = [re.search(r'data-id="([^"]+)"', c).group(1)
               for c in self.cards if c.count("公式ページでご確認") >= 2]
        self.assertEqual(bad[:5], [])

    def test_generic_auto_note_not_duplicated_behind_official_link(self):
        bad = [re.search(r'data-id="([^"]+)"', c).group(1)
               for c in self.cards if 'class="official-link"' in c and "最新情報は公式ページで確認" in c]
        self.assertEqual(bad[:5], [])


if __name__ == "__main__":
    unittest.main()
