"""단독 공연 멤버 노출 + 카드 문구 3건 정리 회귀 테스트 (2026-12-27 세나님 지시 · IMG_5417).

1) 숙소 안내문 반말 → 존댓말 (숙소 마감 · 빈방 확인 범위 밖)
2) 내부 문구 '메모: 자동 수집 · …' 제거 — 기본 안내문은 '메모:' 라벨 없이 시간 줄 뒤에 자연스럽게
3) キラピュアップ KO 표기 '키라퓨압푸' → '키라퓨업'
"""
import datetime
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_ja_ko as ja_ko  # noqa: E402

TODAY = datetime.date(2026, 12, 27)

EV = {
    "id": "x1", "cat": "chika", "catLabel": "지하아이돌", "region": "osaka", "regionLabel": "오사카",
    "artist": "테스트", "venue": "GRAFFY HALL", "start": "2026-12-27", "end": "2026-12-27",
    "dateLabel": "2026.12.27(일)", "time": "OPEN 12:45 / START 13:00",
    "ticketNote": "자동 수집 · 최신 정보는 공식 페이지에서 확인", "nook": False,
}


def _av(status, checkin="2026-12-27", checkout="2026-12-28"):
    return {
        "id": "x1", "status": status,
        "stay": {"checkin": checkin, "checkout": checkout, "nights": 1},
        "nearbySearchUrl": "https://example.test",
        "freeRooms": [], "freeCount": 0,
    }


class NookPhraseTests(unittest.TestCase):
    def test_full_room_message_is_polite(self):
        html = idol.render_nook_status(dict(EV), _av("full"), TODAY)
        self.assertIn("예약이 마감되었습니다", html)
        self.assertIn("아래 버튼에서 주변 숙소를 검색하실 수 있습니다.", html)
        self.assertIn("(12/27~12/28)", html)
        for informal in ("마감됐어", "볼 수 있어", "볼 수 있습니다"):
            self.assertNotIn(informal, html)

    def test_unknown_room_message_is_polite(self):
        html = idol.render_nook_status(dict(EV), _av("unknown"), TODAY)
        self.assertIn("아직 확인 범위 밖입니다", html)
        self.assertIn("아래 버튼에서 주변 숙소를 검색하실 수 있습니다.", html)
        for informal in ("범위 밖이야", "볼 수 있어"):
            self.assertNotIn(informal, html)

    def test_card_render_has_no_informal_nook_sentences(self):
        card = idol.render_card(dict(EV), _av("full"), TODAY)
        self.assertIn("예약이 마감되었습니다", card)
        self.assertNotIn("예약 마감됐어", card)
        self.assertNotIn("볼 수 있어.", card)

    def test_template_ja_regex_matches_new_polite_ko(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn("예약이 마감되었습니다", tpl)
        self.assertIn("확인 범위 밖입니다", tpl)
        self.assertIn("아래 버튼에서 주변 숙소를 검색하실 수 있습니다", tpl)
        for old in ("예약 마감됐어", "확인 범위 밖이야", "볼 수 있어\\.", "확인범위 밖이야", "옆 버튼으로", "隣のボタン", "確認範囲外だよ"):
            self.assertNotIn(old, tpl)


class AutoNoteTests(unittest.TestCase):
    def test_clean_ticket_note_strips_internal_phrase(self):
        self.assertEqual(idol.clean_ticket_note("자동 수집 · 최신 정보는 공식 페이지에서 확인"),
                         "최신 정보는 공식 페이지에서 확인")
        self.assertEqual(idol.clean_ticket_note("자동 수집·최신 정보는 공식 페이지에서 확인"),
                         "최신 정보는 공식 페이지에서 확인")
        self.assertEqual(idol.clean_ticket_note("自動収集・最新情報は公式ページで確認"),
                         "最新情報は公式ページで確認")
        self.assertEqual(idol.clean_ticket_note("전석 자유"), "전석 자유")
        self.assertEqual(idol.clean_ticket_note(""), "")

    def test_generic_note_detection(self):
        self.assertTrue(idol.is_generic_ticket_note("최신 정보는 공식 페이지에서 확인", "最新情報は公式ページで確認"))
        self.assertFalse(idol.is_generic_ticket_note("전석 자유", "全席自由"))

    def test_card_detail_box_drops_auto_phrase_and_memo_label(self):
        card = idol.render_card(dict(EV), _av("na"), TODAY)
        self.assertNotIn("자동 수집 · 최신", card)
        self.assertNotIn("自動収集・最新", card)
        # 2026-12-27: 상단 시간 칩(time-chip)이 시간을 이미 보여 주므로 하단 메모의 '시간:' 줄은 뺐다.
        self.assertIn("time-chip", card)
        self.assertNotIn("시간:</strong> OPEN 12:45 / START 13:00", card)
        self.assertNotIn("時間：&lt;/strong&gt; OPEN 12:45 / START 13:00", card)
        # 남은 것은 자동 안내문과 연동 숙박 줄
        self.assertIn("최신 정보는 공식 페이지에서 확인<br>", card)
        self.assertIn("最新情報は公式ページで確認&lt;br&gt;", card)
        self.assertNotIn("메모:</strong> 자동 수집", card)
        self.assertNotIn("메모:</strong> 최신 정보는", card)
        # 연동 숙박 줄은 그대로
        self.assertIn("연동 숙박:</strong>", card)
        self.assertIn("宿泊日程：&lt;/strong&gt;", card)

    def test_custom_ticket_note_keeps_memo_label(self):
        ev = dict(EV, ticketNote="드링크 ¥700 별도 · TicketDive 예매")
        card = idol.render_card(ev, _av("na"), TODAY)
        self.assertIn("메모:</strong> 드링크 ¥700 별도 · TicketDive 예매", card)

    def test_auto_sources_use_clean_note(self):
        import idol_korea_sources
        self.assertEqual(idol.AUTO_TICKET_NOTE_KO, "최신 정보는 공식 페이지에서 확인")
        self.assertEqual(idol_korea_sources.AUTO_TICKET_NOTE, "최신 정보는 공식 페이지에서 확인")
        self.assertNotIn("자동 수집", idol_korea_sources.AUTO_TICKET_NOTE)

    def test_built_page_has_no_memo_auto_phrase(self):
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        for bad in ("자동 수집 · 최신 정보는 공식 페이지에서 확인",
                    "자동 수집 · 최신 정보는 공식 페이지에서 확인&lt;",
                    "自動収集・最新情報は公式ページで確認",
                    "메모:</strong> 자동 수집"):
            self.assertNotIn(bad, page)
        self.assertIn("최신 정보는 공식 페이지에서 확인", page)
        self.assertIn("最新情報は公式ページで確認", page)
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertNotIn("자동 수집 · 최신 정보는 공식 페이지에서 확인", tpl)
        self.assertIn('["최신 정보는 공식 페이지에서 확인", "最新情報は公式ページで確認"]', tpl)


class KirapyuupSpellingTests(unittest.TestCase):
    def test_ja_to_ko_names_team(self):
        self.assertEqual(ja_ko.ja_to_ko("キラピュアップ"), "키라퓨업")
        self.assertEqual(ja_ko.ja_to_ko("キラピュアップ 出演"), "키라퓨업 출연")
        self.assertEqual(ja_ko.ja_to_ko("キラピュアップ・CLANCROWN"), "키라퓨업·CLANCROWN")

    def test_teams_json_and_page_use_new_spelling(self):
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))["teams"]
        row = next(t for t in teams if t["name"] == "キラピュアップ")
        self.assertEqual(row.get("nameKo"), "키라퓨업")
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        self.assertNotIn("키라퓨압푸", page)
        self.assertIn("키라퓨업", page)

    def test_built_page_has_no_informal_nook_phrases(self):
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        for bad in ("예약 마감됐어", "확인 범위 밖이야", "볼 수 있어."):
            self.assertNotIn(bad, page)
        self.assertIn("예약이 마감되었습니다", page)
        self.assertIn("확인 범위 밖입니다", page)


class SoloMemberSourceTests(unittest.TestCase):
    def test_team_card_script_has_solo_member_block(self):
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        for needle in ("buildSoloMemberBlock", "applySoloMemberBlock", "renderSoloForOpenCard",
                       "solo-members", "solo-member-x", "data-solo-members",
                       'data-ko", m.nameKo || m.name', 'data-ja", m.name || m.nameKo'):
            self.assertIn(needle, js)
        css = (ROOT / "assets" / "team-card.css").read_text(encoding="utf-8")
        for cls in (".solo-members", ".solo-members-grid", ".solo-member-ava", ".solo-member-name", ".solo-member-x"):
            self.assertIn(cls, css)

    def test_member_profiles_data_exists_for_solo_cards(self):
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))["teams"]
        with_profiles = [t for t in teams if t.get("memberProfiles")]
        self.assertGreaterEqual(len(with_profiles), 20)
        for t in with_profiles:
            for m in t["memberProfiles"]:
                self.assertTrue(m.get("name"), t["name"])
                if m.get("photo"):
                    self.assertTrue(str(m["photo"]).startswith(("assets/", "https://")), t["name"])
                if m.get("xUrl"):
                    self.assertTrue(m["xUrl"].startswith(("https://x.com/", "https://twitter.com/")), m["xUrl"])


if __name__ == "__main__":
    unittest.main()
