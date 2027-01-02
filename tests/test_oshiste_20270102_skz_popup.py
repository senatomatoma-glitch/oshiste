# -*- coding: utf-8 -*-
"""2027-01-02 Stray Kids WINTER POPUP STORE 2027 (오사카 · 아베노 큐즈몰) 회귀 테스트.

- 신사이바시역 포스터(실물) + SHIBUYA109 공식 페이지(shibuya109.jp/topics/disp-stray-kids-winter2027/)로 확인한
  오사카 팝업을 data/idol_events.json 에 K-POP 이벤트로 추가(2027-01-02~01-17 · 10:00~21:00).
  · OFFICIAL GOODS : SHIBUYA109阿倍野店 DISP!!! (あべのキューズモール 2F) — 전일 입장 사전 예약제
  · LUCKY CHANCE   : あべのキューズモール 1F 吹き抜け北側 — 예약 없이 참가 · 1회 ¥550 · 현금만
- 회장 마스터(주소·가까운 역·지도 링크) + JA 표시(번역표·지역 라벨)가 KO/JA 언어 순수성을 지킨다.
- 🔥 주목 공연 TOP 10 은 팝업스토어를 대상에서 뺀다 — 같은 아티스트(Stray Kids)의 월드투어 카드가
  팝업과 묶여 대표 날짜·회장이 바뀌지 않게 한다.
"""
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
EID = "straykids-osaka-popup-20270102"


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class SkzPopupDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = _load("data/idol_events.json")
        cls.ev = next(e for e in cls.doc["events"] if e["id"] == EID)
        cls.i18n = _load("data/idol_events_i18n.json")

    def test_event_contract(self):
        ev = self.ev
        self.assertEqual(ev["cat"], "kpop")
        self.assertEqual(ev["catLabel"], "K-POP")
        self.assertEqual(ev["region"], "osaka")
        self.assertEqual(ev["regionLabel"], "덴노지·아베노")
        self.assertTrue(ev["nook"])
        self.assertEqual(ev["artist"], "스트레이 키즈")
        self.assertEqual((ev["start"], ev["end"]), ("2027-01-02", "2027-01-17"))
        self.assertEqual(ev["time"], "10:00–21:00")
        self.assertEqual(ev["dateLabel"], "2027.1.2(토)–1.17(일)")
        self.assertEqual(ev["stay"]["mode"], "rolling")
        self.assertEqual(ev["detailUrl"], "https://shibuya109.jp/topics/disp-stray-kids-winter2027/")
        self.assertEqual(ev["ticketLinks"][0]["url"], "https://www.jyp-reserve.jp/fcfs/real_time_event_landing/200/")
        ids = [e["id"] for e in self.doc["events"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(idol.public_safety_violations(json.dumps(ev, ensure_ascii=False)), [])

    def test_ko_ja_display_pairs_are_language_pure(self):
        tx = idol._ics_localized(self.ev)
        self.assertFalse(JA.search(tx["title_ko"]), tx["title_ko"])
        self.assertFalse(JA.search(tx["loc_ko"]), tx["loc_ko"])
        self.assertFalse(HANGUL.search(tx["title_ja"]), tx["title_ja"])
        self.assertFalse(HANGUL.search(tx["loc_ja"]), tx["loc_ja"])
        self.assertEqual(tx["title_ja"], "Stray Kids — WINTER POPUP STORE 2027（あべのキューズモール）")
        self.assertEqual(tx["loc_ja"], "あべのキューズモール 2F SHIBUYA109阿倍野店 DISP!!!")
        # 번역표: 수동 일정 필드 값 → 일본어 표시
        self.assertEqual(self.i18n["artist"]["스트레이 키즈"], "Stray Kids")
        self.assertEqual(self.i18n["tour"][self.ev["tour"]], "WINTER POPUP STORE 2027（あべのキューズモール）")
        self.assertIn(self.ev["ticketNote"], self.i18n["ticketNote"])
        self.assertIn(self.ev["tip"], self.i18n["tip"])
        self.assertEqual(self.i18n["ticketLabel"][self.ev["ticketLinks"][0]["label"]], "JYP RESERVE 予約")

    def test_venue_master_and_map_link(self):
        v = idol.venue_info(self.ev["venue"])
        self.assertIsNotNone(v)
        self.assertEqual(v["name_ja"], "あべのキューズモール 2F SHIBUYA109阿倍野店 DISP!!!")
        self.assertIn("阿倍野筋1-6-1", v["address"])
        self.assertIn("天王寺駅12号出口", v["access_ja"])
        self.assertIn("吹き抜け北側", v["note_ja"])
        self.assertFalse(HANGUL.search(v["note_ja"]))
        url = idol.venue_map_url(self.ev["venue"], self.ev["region"], "", "")
        self.assertIn("google.com/maps/search", url)
        self.assertIn("%E9%98%BF%E5%80%8D%E9%87%8E%E7%AD%8B1-6-1", url)  # 阿倍野筋1-6-1

    def test_planner_region_label_ja(self):
        self.assertEqual(idol._PLANNER_REGION_JA["덴노지·아베노"], "天王寺・阿倍野")
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn('"덴노지·아베노": "天王寺・阿倍野"', tpl)
        self.assertIn('"天王寺・阿倍野": "덴노지·아베노"', tpl)

    def test_popup_is_not_priced_as_a_ticket(self):
        # LUCKY CHANCE ¥550 은 추첨 참가비 — 티켓 최저가(Offer.price)로 읽지 않는다.
        self.assertIsNone(idol.event_price_jpy(self.ev))


class SkzPopupTop10GuardTests(unittest.TestCase):
    TODAY = datetime.date(2027, 1, 2)
    NOW = datetime.datetime(2027, 1, 2, 13, 30, tzinfo=idol.JST)

    def _rec(self, eid, artist, start, venue_ja, venue_ko, tour="월드 투어"):
        return {"id": eid, "cat": "kpop", "catKo": "K-POP", "catJa": "K-POP",
                "region": "osaka", "regionKo": "오사카", "regionJa": "大阪",
                "start": start, "end": start,
                "artistKo": artist, "artistJa": artist, "tourKo": tour, "tourJa": tour,
                "venueKo": venue_ko, "venueJa": venue_ja,
                "timeKo": "", "timeJa": "", "t0": "", "t1": "", "allday": True, "nook": False,
                "map": "", "cal": {}}

    def test_popup_store_events_are_excluded_from_top10(self):
        concert = self._rec("skz-nissan", "Stray Kids", "2027-04-24", "日産スタジアム",
                            "닛산 스타디움 (요코하마 국제종합경기장)")
        popup = self._rec(EID, "Stray Kids", "2027-01-02", "あべのキューズモール 2F SHIBUYA109阿倍野店 DISP!!!",
                          "아베노 큐즈몰 2F SHIBUYA109 아베노점 DISP!!!",
                          tour="WINTER POPUP STORE 2027 (아베노 큐즈몰)")
        ctrl = self._rec("other-hall", "OTHER", "2027-01-10", "大阪城ホール", "오사카조 홀")
        doc = idol.build_top10_doc([concert, popup, ctrl], self.TODAY, festival_ids=set(), now=self.NOW)
        ids = [e["eventId"] for e in doc["events"]]
        self.assertNotIn(EID, ids)
        skz = next(e for e in doc["events"] if e["artistKo"] == "Stray Kids")
        # 팝업이 아니라 실제 월드투어 공연이 대표 날짜·회장으로 남는다
        self.assertEqual(skz["eventId"], "skz-nissan")
        self.assertEqual(skz["start"], "2027-04-24")
        self.assertEqual(skz["tier"], 5)
        self.assertEqual(skz["dates"], [skz["dates"][0]])
        self.assertEqual(skz["dates"][0]["eventId"], "skz-nissan")
        self.assertEqual(doc["candidates"], 2)  # 팝업 1건은 후보에서도 빠진다

    def test_is_popup_store_event_keywords(self):
        self.assertTrue(idol.is_popup_store_event({"tourKo": "WINTER POPUP STORE 2027 (아베노 큐즈몰)"}))
        self.assertTrue(idol.is_popup_store_event({"tourJa": "POP-UP 「Grateful Yesterdays」"}))
        self.assertTrue(idol.is_popup_store_event({"tourKo": "POP UP STAND (난바CITY 한정)"}))
        self.assertTrue(idol.is_popup_store_event({"titleJa": "ポップアップストア"}))
        self.assertFalse(idol.is_popup_store_event({"tourKo": "Stray Kids 월드 투어 <RUN IT JAPAN>"}))
        self.assertFalse(idol.is_popup_store_event({"tourKo": "JAPAN TOUR"}))
        self.assertFalse(idol.is_popup_store_event({}))

    def test_checked_in_top10_has_no_popup_store(self):
        # 체크인된 주목 공연 TOP 10 에는 팝업스토어·아베노 큐즈몰 카드가 없다
        top = _load("data/oshiste_top10.json")
        self.assertEqual(len(top["events"]), 10)
        for row in top["events"]:
            self.assertFalse(idol.is_popup_store_event(row), row.get("eventId"))
            self.assertNotIn("큐즈몰", row.get("venueKo") or "")
            self.assertNotEqual(row.get("eventId"), EID)


if __name__ == "__main__":
    unittest.main()
