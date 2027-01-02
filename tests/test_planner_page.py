"""Offline checks for planner.html · data/idol_planner_events.json (내 원정 플래너)."""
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
NOW = datetime.datetime(2026, 12, 22, 20, 15, tzinfo=idol.JST)


class PlannerDocTests(unittest.TestCase):
    def test_build_planner_doc_fields_and_time_range(self):
        ev = {
            "id": "auto-sample-1", "cat": "chika", "catLabel": "지하아이돌",
            "region": "osaka", "regionLabel": "아메무라", "nook": True,
            "artist": "電脳ヒメカ", "tour": "東名阪ONEMAN TOUR", "venue": "아메리카무라 BEYOND",
            "venueJa": "アメリカ村 BEYOND", "start": "2026-12-23", "end": "2026-12-23",
            "time": "OPEN 17:00 / START 17:30", "openTime": "17:00", "startTime": "17:30",
            "searchQuery": "Shinsaibashi--Osaka--Japan", "detailUrl": "https://example.test/e/1",
            "teamAttrs": {"targets": ["idol"]},
        }
        doc = idol.build_planner_doc([ev], NOW)
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["count"], 1)
        self.assertEqual(doc["generatedAt"], "2026-12-22T20:15:00+09:00")
        rec = doc["events"][0]
        self.assertEqual(rec["id"], "auto-sample-1")
        self.assertEqual(rec["catKo"], "지하아이돌")
        self.assertEqual(rec["catJa"], "地下アイドル")
        self.assertEqual(rec["regionKo"], "아메무라")
        self.assertEqual(rec["regionJa"], "アメ村")
        self.assertEqual(rec["t0"], "17:30")
        self.assertEqual(rec["t1"], "19:30")
        self.assertFalse(rec["allday"])
        self.assertTrue(rec["nook"])
        self.assertEqual(rec["cal"]["allday"], False)
        self.assertEqual(rec["cal"]["start"], "20261223T083000Z")
        self.assertEqual(rec["cal"]["end"], "20261223T103000Z")
        self.assertTrue(rec["map"].startswith("https://www.google.com/maps/search/"))
        self.assertEqual(rec["detailUrl"], "https://example.test/e/1")
        # KO 칸에 일본어 0건 · JA 칸에 한글 0건
        for key in ("catKo", "regionKo", "artistKo", "tourKo", "venueKo", "timeKo"):
            self.assertFalse(JA.search(rec[key] or ""), (key, rec[key]))
        for key in ("catJa", "regionJa", "artistJa", "tourJa", "venueJa", "timeJa"):
            self.assertFalse(HANGUL.search(rec[key] or ""), (key, rec[key]))
        self.assertEqual(idol.public_safety_violations(json.dumps(doc, ensure_ascii=False)), [])

    def test_allday_event_has_no_time_range(self):
        ev = {
            "id": "oshi-onstage", "cat": "oshi", "region": "osaka", "regionLabel": "우메다",
            "nook": True, "artist": "&TEAM", "tour": "「on your mark event」",
            "venue": "우메다 스카이빌딩 공중정원 전망대", "venueJa": "梅田スカイビル 空中庭園展望台",
            "start": "2026-12-01", "end": "2026-12-25", "time": "운영시간 내 상시",
            "teamAttrs": {"targets": ["idol"]},
        }
        rec = idol.build_planner_doc([ev], NOW)["events"][0]
        self.assertTrue(rec["allday"])
        self.assertEqual(rec["t0"], "")
        self.assertEqual(rec["t1"], "")
        self.assertEqual(rec["cal"]["allday"], True)
        self.assertEqual(rec["cal"]["start"], "20261201")
        self.assertEqual(rec["cal"]["end"], "20261226")
        self.assertEqual(rec["timeJa"], "営業時間内随時")

    def test_valid_from_sold_out_and_organizer_url_fields(self):
        # validFrom 은 실제 판매 개시일(ticketSaleStart)이 있을 때만 — 동기화 기준일을 지어 넣지 않는다.
        future = {"id": "f1", "cat": "chika", "region": "osaka", "regionLabel": "아메무라", "nook": True,
                  "artist": "TeamX", "tour": "T", "venue": "아메리카무라 BEYOND", "start": "2027-01-05",
                  "end": "2027-01-05", "time": "OPEN 18:00 / START 18:30"}
        ongoing = dict(future, id="f2", start="2026-12-01", end="2026-12-25", artist="Ongoing")
        sold = dict(future, id="f3", artist="【THANK YOU!! SOLD OUT!!】ONLY HOLY NIGHT 2026",
                    price="ADV/DOOR ￥3,000/￥--（別途1Drink代金¥700-必要）")
        priced_note = dict(future, id="f4", artist="Big Act", ticketNote="지정석 ¥17,000 기준")
        sale = dict(future, id="f5", artist="SaleDated", ticketSaleStart="2027-01-24")
        portal = dict(future, id="f6", artist="PortalOnly", detailUrl="https://idol-live.net/events/1")
        official = dict(future, id="f7", artist="OfficialEv", detailUrl="https://official.test/e",
                        organizerName="FM802 / Kyodo Kansai")
        ranged = dict(future, id="f8", artist="Ranged", time="11:00–21:00")
        profiles = {"teamx": {"name": "TeamX", "links": {"site": "https://teamx.test/", "x": "https://x.com/teamx"}}}
        doc = idol.build_planner_doc([future, ongoing, sold, priced_note, sale, portal, official, ranged],
                                     NOW, profiles=profiles)
        by_id = {e["id"]: e for e in doc["events"]}
        for eid in ("f1", "f2", "f3", "f4"):
            self.assertNotIn("validFrom", by_id[eid], eid)
        self.assertEqual(by_id["f5"]["validFrom"], "2027-01-24")
        self.assertNotIn("soldOut", by_id["f1"])
        self.assertTrue(by_id["f3"].get("soldOut"))
        self.assertEqual(by_id["f4"].get("priceJpy"), 17000)
        # 팀 프로필 공식 URL 이 있으면 organizerUrl 로 넣는다(없으면 넣지 않는다 — 가짜 URL 금지).
        self.assertEqual(by_id["f1"].get("organizerUrl"), "https://teamx.test/")
        self.assertNotIn("organizerUrl", by_id["f2"])
        # 제3자 집계 사이트(idol-live.net 등) detailUrl 은 organizerUrl 로 쓰지 않는다.
        self.assertNotIn("organizerUrl", by_id["f6"])
        # 공식 detailUrl·organizerName 은 그대로 옮긴다.
        self.assertEqual(by_id["f7"].get("organizerUrl"), "https://official.test/e")
        self.assertEqual(by_id["f7"].get("organizerName"), "FM802 / Kyodo Kansai")
        # 종료 시각이 데이터에 직접 적힌 경우(t1Verified)에만 JSON-LD endDate 에 시각을 쓴다.
        self.assertNotIn("t1Verified", by_id["f1"])
        self.assertEqual(by_id["f1"]["t1"], "20:30")
        self.assertTrue(by_id["f8"].get("t1Verified"))
        self.assertEqual(by_id["f8"]["t1"], "21:00")

    def test_artist_and_character_target_labels(self):
        base = {"id": "x", "cat": "oshi", "region": "tokyo", "regionLabel": "도쿄", "nook": False,
                "artist": "A", "tour": "T", "venue": "도쿄돔", "start": "2027-02-02",
                "end": "2027-02-02", "time": "START 19:00", "startTime": "19:00"}
        artist = idol.build_planner_doc([dict(base, teamAttrs={"targets": ["artist"]})], NOW)["events"][0]
        self.assertEqual((artist["catKo"], artist["catJa"]), ("아티스트", "アーティスト"))
        char = idol.build_planner_doc([dict(base, teamAttrs={"targets": ["character"]})], NOW)["events"][0]
        self.assertEqual((char["catKo"], char["catJa"]), ("애니·2.5D", "アニメ・2.5D"))


class PlannerDataFileTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / "data" / "idol_planner_events.json"
        self.assertTrue(path.exists(), "data/idol_planner_events.json missing — run sync_idol_stay.py")
        self.doc = json.loads(path.read_text(encoding="utf-8"))
        self.events = self.doc["events"]

    def test_schema_count_and_alignment_with_availability(self):
        self.assertEqual(self.doc["schema"], 1)
        self.assertEqual(self.doc["count"], len(self.events))
        self.assertGreater(len(self.events), 100)
        ids = [e["id"] for e in self.events]
        self.assertEqual(len(ids), len(set(ids)))
        av = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        self.assertEqual(set(ids), {e["id"] for e in av["events"]})

    def test_every_event_is_language_clean_and_has_ics_slot(self):
        for e in self.events:
            for key in ("catKo", "regionKo", "artistKo", "tourKo", "venueKo", "timeKo"):
                self.assertFalse(JA.search(e.get(key) or ""), (e["id"], key, e.get(key)))
            for key in ("catJa", "regionJa", "artistJa", "tourJa", "venueJa", "timeJa"):
                self.assertFalse(HANGUL.search(e.get(key) or ""), (e["id"], key, e.get(key)))
            self.assertRegex(e["start"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertGreaterEqual(e["end"], e["start"])
            self.assertTrue(e["cal"]["start"], e["id"])
            if not e["allday"]:
                self.assertRegex(e["t0"], r"^\d{2}:\d{2}$", e["id"])
                self.assertRegex(e["t1"], r"^\d{2}:\d{2}$", e["id"])

    def test_public_safety_guard_passes(self):
        raw = (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8")
        self.assertEqual(idol.public_safety_violations(raw), [])


class PlannerPageTests(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / "planner.html").read_text(encoding="utf-8")
        self.js = (ROOT / "assets" / "planner.js").read_text(encoding="utf-8")
        self.css = (ROOT / "assets" / "planner.css").read_text(encoding="utf-8")

    def test_static_ko_ja_pairs_are_clean(self):
        ko_vals = re.findall(r'data-ko="([^"]+)"', self.html)
        ja_vals = re.findall(r'data-ja="([^"]+)"', self.html)
        self.assertEqual(len(ko_vals), len(ja_vals))
        for v in ko_vals:
            self.assertFalse(JA.search(v), v)
        for v in ja_vals:
            self.assertFalse(HANGUL.search(v), v)

    def test_local_storage_only_no_server_and_no_miniapp(self):
        self.assertIn('data/idol_planner_events_web.json', self.js)  # 2027-01-02 Phase 3 웹 사본
        self.assertIn('localStorage', self.js)
        self.assertNotIn('miniapp/', self.html + self.js)
        self.assertNotIn('sena-office', self.html + self.js)
        # 찜 키는 idol-stay 와 같은 fav:<id> 를 읽는다
        self.assertIn('indexOf("fav:") === 0', self.js)
        self.assertIn('STORAGE_CHECKS = "planner:checks:v1"', self.js)

    def test_ics_literals_are_assembled_at_runtime(self):
        self.assertEqual(idol.public_safety_violations(self.js), [])
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertNotRegex(self.js, r"(?i)BEGIN:VCALENDAR")
        self.assertNotRegex(self.js, r"(?i)\.ics(?![a-z0-9])")

    def test_planner_has_all_required_ui_regions(self):
        for needle in ('id="planner-app"', 'id="empty-state"', 'id="overlap-banner"',
                       'id="cal-grid"', 'id="day-list"', 'id="checklist-list"',
                       'id="export-all"', 'id="lang-toggle"', 'id="stat-fav"'):
            self.assertIn(needle, self.html, needle)
        # 빈 상태 CTA → idol-stay.html
        self.assertIn('href="idol-stay.html"', self.html)
        # 체크리스트 기본 6종
        for key in ("chkTicket", "chkTransit", "chkStay", "chkGear", "chkId", "chkLocker"):
            self.assertIn(key + ":", self.js)


if __name__ == "__main__":
    unittest.main()
