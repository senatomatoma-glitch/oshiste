"""T-375(아카네 QA) 2026-12-28 오늘 공연 데이터 오류 3건 + team-card.js JSON ?v= 캐시 버스터 검증."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402


class T375TodayEventFixTests(unittest.TestCase):
    def setUp(self):
        self.planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        self.p_by = {e["id"]: e for e in self.planner["events"]}
        self.availability = {r["id"]: r for r in json.loads(
            (ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))["events"]}

    def test_harajuku_event_patch_config_is_persistent(self):
        patch = idol.EVENT_FIELD_PATCHES.get("portal-idol-145ae55f55")
        self.assertIsNotNone(patch, "portal-idol-145ae55f55 patch")
        self.assertEqual(patch["region"], "tokyo")
        self.assertEqual(patch["regionLabel"], "도쿄·요코하마")
        self.assertFalse(patch["nook"])
        self.assertEqual(patch["endTime"], "18:30")
        self.assertIn("神宮前3-21-8", patch["venueJa"])
        self.assertIn("ASOBI FACTORY", patch["venueJa"])
        self.assertIn("ticketdive.com/event/L8Q8ku6veWDVvoztiMm4", patch["ticketLinks"][0]["url"])
        for token in ("1,000", "1,500", "2,000", "3,000"):
            self.assertIn(token, patch["price"])
            self.assertIn(token, patch["price_ja"])

    def test_harajuku_event_fixed_on_public_outputs_if_still_listed(self):
        ev = self.p_by.get("portal-idol-145ae55f55")
        if ev is None:
            self.skipTest("event rolled over (ended)")
        self.assertEqual(ev["region"], "tokyo")
        self.assertEqual(ev["regionKo"], "도쿄·요코하마")
        self.assertFalse(ev["nook"])
        self.assertEqual(ev["t0"], "11:00")
        self.assertEqual(ev["t1"], "18:30")
        self.assertTrue(ev.get("t1Verified"))
        self.assertIn("神宮前3-21-8", ev["venueJa"])
        self.assertIn("ASOBI FACTORY", ev["venueJa"])
        self.assertIn("OPEN 10:50 / START 11:00", ev["timeKo"])
        self.assertEqual(ev.get("ticketUrl"), "https://ticketdive.com/event/L8Q8ku6veWDVvoztiMm4")
        self.assertEqual(ev.get("priceJpy"), 1000)
        rec = self.availability.get("portal-idol-145ae55f55") or {}
        self.assertEqual(rec.get("status"), "na", "도쿄라 난바 연계 아님")
        self.assertIn("Shibuya--Tokyo--Japan", rec.get("nearbySearchUrl", ""))
        self.assertNotIn("Osaka", rec.get("nearbySearchUrl", ""))
        # 중복 행(ASOBIFACTORY 표기)은 공개 목록에서 빠진다.
        self.assertNotIn("portal-idol-210306936e", self.p_by)
        self.assertTrue(any(e.get("start") == "2026-12-28"
                            and ("過去衣装特典会" in (e.get("artistJa") or "") or "카코이쇼특전회" in (e.get("artistKo") or ""))
                            for e in self.planner["events"]))

    def test_mampuku_matsuri_duplicate_removed(self):
        self.assertIn("portal-idol-440a38a9bb", idol.DROPPED_EVENT_IDS)
        self.assertNotIn("portal-idol-2a005de762", idol.DROPPED_EVENT_IDS)
        hits = [e for e in self.planner["events"]
                if e.get("start") == "2026-12-28" and "まんぷく祭" in (e.get("artistJa") or "")]
        if not hits:
            self.skipTest("event rolled over (ended)")
        self.assertEqual([e["id"] for e in hits], ["portal-idol-2a005de762"])
        self.assertEqual(hits[0].get("ticketUrl"), "https://ticketdive.com/event/thankyou2026")
        self.assertNotIn("portal-idol-440a38a9bb", self.p_by)


class TeamCardCacheBusterTests(unittest.TestCase):
    """2027-01-02 P0-2 · P0-4 — 고정 DATA_VER(?v=) 제거, 모든 데이터 JSON 은 cache:"no-cache" ETag 재검증."""

    def test_json_urls_have_no_fixed_v_query_and_rely_on_etag_revalidation(self):
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        # 고정 버전 상수·dataUrl() 캐시버스터 제거(2027-01-02)
        self.assertNotIn("DATA_VER", js)
        self.assertNotIn("dataUrl(", js)
        for name, path in (("DATA_URL", "data/idol_teams_web.json"),
                           ("VIDEOS_URL", "data/team_videos.json"),
                           ("CHEKI_URL", "data/team_cheki_prices.json"),
                           ("SOCIAL_URL", "data/team_social.json"),
                           ("FOLLOWERS_URL", "data/idol_member_followers_web.json"),
                           ("ALIAS_URL", "data/team_alias_index.json"),
                           ("MEMBER_SNS_URL", "data/idol_member_sns_web.json"),
                           ("SNS_NOT_FOUND_URL", "data/sns_not_found.json"),
                           ("BOARDS_URL", "data/oshi_boards.json")):
            self.assertIn('var %s = "%s"' % (name, path), js)
            self.assertIn('fetch(%s, { cache: "no-cache" })' % name, js)
        # no-store(매번 전체 재다운로드) → no-cache(ETag 조건부 재검증) 로 통일
        self.assertNotIn('cache: "no-store"', js)
        self.assertEqual(js.count('cache: "no-cache"'), 9)
        # 같은 URL 은 페이지 안에서 한 번만 — ranking.js 와 공유하는 공용 캐시
        self.assertIn("function sharedJsonDoc(url, startFetch)", js)
        self.assertIn("window.__oshisteJsonCache", js)
class HeroinesCountdownEnhanceTests(unittest.TestCase):
    """2026-12-31 HEROINES COUNTDOWN 26/27 타임테이블 보강(IMG_5468) + 12/30 EVE labelKo 오타 1줄 수정."""

    def test_patch_config_and_calendar_end(self):
        patch = idol.EVENT_FIELD_PATCHES.get("portal-idol-ce2b554019")
        self.assertIsNotNone(patch, "HEROINES COUNTDOWN patch")
        self.assertEqual(patch["endTime"], "27:30")
        self.assertIn("CLOSE 27:30", patch["timeText"])
        self.assertEqual(len(patch["lineup"]), 28)
        for name in ("iLiFE!", "夜光性アミューズ", "MEGAFON", "TENRIN", "AdamLilith", "iON!", "のんふぃく！",
                     "LADYBABY", "chuLa", "ZUTTOMOTTO", "パラディーク", "Pastel Closet", "アキシブproject",
                     "パラレルサイダー", "ポンコツコンポ", "ナナコロビヤオキ", "ラストシーン", "ドレスコード",
                     "テンシンランマン", "III", "フルコース", "CAL&RES", "ウメコマチ", "ハルカエコー",
                     "ガガピエロ", "iMiN!", "なう♡すとれーじ", "あんふぃる！"):
            self.assertIn(name, patch["lineup"], name)
        ev = dict(patch, start="2026-12-31", end="2026-12-31", openTime="17:00", startTime="18:00")
        sched = idol.ics_schedule(ev)
        self.assertFalse(sched["allday"])
        self.assertEqual(sched["dtstart"], "20261231T090000Z")   # 18:00 JST
        self.assertEqual(sched["dtend"], "20261231T183000Z")     # 1/1 03:30 JST
        self.assertEqual(idol._explicit_end_clock(ev), "27:30")

    def test_planner_event_reflects_enhancement(self):
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        ev = next((e for e in planner["events"] if e["id"] == "portal-idol-ce2b554019"), None)
        if ev is None:
            self.skipTest("event rolled over")
        self.assertEqual(ev["t0"], "18:00")
        self.assertEqual(ev["t1"], "27:30")
        self.assertTrue(ev.get("t1Verified"))
        self.assertEqual(ev["cal"]["end"], "20261231T183000Z")
        self.assertIn("HEROINES LEAGUE", ev["tourJa"])
        self.assertIn("iLiFE!", ev["tourJa"])
        page = _full_page() if "_full_page" in globals() else None
        if page is None:
            try:
                from _oshiste_page import full_idol_stay_html
            except ImportError:
                from tests._oshiste_page import full_idol_stay_html
            page = full_idol_stay_html()
        self.assertIn("夜光性アミューズ", page)
        self.assertIn("あんふぃる！", page)

    def test_eve_label_ko_typo_fixed(self):
        import idol_extra_sources as extra
        self.assertEqual(extra.ticket_sales_label_ko("プレイガイド一般販売", "first"), "플레이가이드 일반 판매")
        cache = (ROOT / "data" / "idol_ticketdive_cache.json").read_text(encoding="utf-8")
        self.assertNotIn("푸레이가이드", cache)
        # 공개 산출물(카드 청크 전체)에 오타가 남지 않는다.
        for p in list(ROOT.glob("data/idol_stay_events_chunk_*.json")) + [ROOT / "idol-stay.html"]:
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn("푸레이가이드", txt, p.name)
        # 2026-12-31 자정 롤오버로 12/30 공연(EVE 라벨이 붙던 카드)이 공개 청크에서 빠졌을 수 있다 —
        # 아직 プレイガイド一般販売 표기가 공개 일정에 있으면 수정된 한글 라벨이 그대로 나와야 한다.
        if "プレイガイド一般販売" in (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"):
            self.assertIn("플레이가이드 일반 판매", _joined_chunks())
        # 캐시에 남은 プレイガイド一般販売 라벨의 한글 표기도 오타 없이 저장돼 있다.
        cache_doc = json.loads(cache)
        for entry in (cache_doc.get("entries") or {}).values():
            for ts in entry.get("ticketSales") or []:
                if ts.get("labelJa") == "プレイガイド一般販売":
                    self.assertEqual(ts.get("labelKo"), "플레이가이드 일반 판매")


def _joined_chunks():
    try:
        from _oshiste_page import full_idol_stay_html
    except ImportError:
        from tests._oshiste_page import full_idol_stay_html
    return full_idol_stay_html()


if __name__ == "__main__":
    unittest.main()
