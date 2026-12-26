"""포털 수동 보강(data/idol_portal_manual.json)이 자동 수집에 지워지지 않는지 검증.

2026-12-23 사고: 12-22 수동 보강한 도쿄·지방 71건이 09:25 자동 sync(기본 수집 지역 osaka,kobe)에
통째로 사라졌다(팀 DB 1,207→930·사진 198→167·링크 471→327·이벤트 586→542).
sync_idol_stay.load_portal_events 가 수집·캐시 읽기 때마다 수동 보강 이벤트와 필드 패치를
다시 덮어쓰고, 직전 캐시의 지역 밖 이벤트도 기간 안이면 이어받는다.
"""
import datetime
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

TODAY = datetime.date(2026, 12, 23)


class PortalManualTests(unittest.TestCase):
    def test_manual_file_holds_tokyo_other_events_and_sakuya_patches(self):
        manual = idol.load_portal_manual()
        regions = {e.get("region") for e in manual["events"]}
        self.assertTrue({"tokyo", "other"} <= regions, regions)
        self.assertGreaterEqual(len(manual["events"]), 60)
        for e in manual["events"]:
            for k in ("id", "start", "end", "region", "artist", "venue", "stay"):
                self.assertIn(k, e)
        self.assertEqual(manual["patches"]["portal-idol-6d404c4f41"]["lineup"], ["サクヤコノハナ"])
        self.assertEqual(manual["patches"]["portal-idol-23f33bfd27"]["lineup"], ["サクヤコノハナ"])
        self.assertEqual(idol.public_safety_violations(json.dumps(manual, ensure_ascii=False)), [])

    def test_apply_portal_manual_readds_tokyo_events_and_patches_lineup(self):
        manual = idol.load_portal_manual()
        fresh = [
            {"id": "portal-idol-osaka-1", "start": "2026-12-24", "end": "2026-12-24",
             "region": "osaka", "artist": "오사카 공연", "venue": "난바"},
            {"id": "portal-idol-6d404c4f41", "start": "2026-12-25", "end": "2026-12-25",
             "region": "osaka", "artist": "サクヤコノハナ 単独定期公演", "venue": "OSAKA MUSE",
             "lineup": []},
        ]
        events, stats = idol.apply_portal_manual(fresh, manual, TODAY, horizon_days=14)
        ids = {e["id"] for e in events}
        self.assertIn("portal-idol-osaka-1", ids)
        # 12-23~01-06 기간 안의 수동 보강 도쿄·지방 이벤트가 다시 들어온다
        self.assertGreaterEqual(stats["manual_added"], 60)
        self.assertEqual(stats["manual_patched"], 1)
        patched = next(e for e in events if e["id"] == "portal-idol-6d404c4f41")
        self.assertEqual(patched["lineup"], ["サクヤコノハナ"])
        self.assertIn("サクヤコノハナ", patched["search"])
        self.assertTrue(any(e.get("region") == "tokyo" for e in events))
        # 기간이 지난 이벤트는 다시 넣지 않는다
        events2, stats2 = idol.apply_portal_manual([], manual, datetime.date(2027, 2, 1), horizon_days=14)
        self.assertEqual(stats2["manual_added"], 0)
        self.assertEqual(events2, [])

    def test_carry_over_keeps_prev_extra_region_events_until_they_end(self):
        prev = [
            {"id": "portal-idol-tokyo-1", "start": "2026-12-25", "end": "2026-12-25",
             "region": "tokyo", "artist": "도쿄 공연", "venue": "SHIBUYA RING"},
            {"id": "portal-idol-tokyo-old", "start": "2026-12-22", "end": "2026-12-22",
             "region": "tokyo", "artist": "지난 도쿄 공연", "venue": "SHIBUYA RING"},
            {"id": "portal-idol-osaka-x", "start": "2026-12-24", "end": "2026-12-24",
             "region": "osaka", "artist": "오사카", "venue": "난바"},
        ]
        fresh = [{"id": "portal-idol-osaka-new", "start": "2026-12-24", "end": "2026-12-24",
                  "region": "osaka", "artist": "새 오사카", "venue": "난바"}]
        merged, carried = idol.carry_over_extra_region_events(prev, fresh, ("osaka", "kobe"), TODAY, 14)
        ids = [e["id"] for e in merged]
        self.assertIn("portal-idol-tokyo-1", ids)
        self.assertNotIn("portal-idol-tokyo-old", ids)   # 날짜가 지난 이벤트는 이어받지 않는다
        self.assertNotIn("portal-idol-osaka-x", ids)     # 이번에 다시 수집한 지역은 새 결과만 쓴다
        self.assertEqual([e["id"] for e in carried], ["portal-idol-tokyo-1"])
        # 같은 공연이 새 수집분에 이미 있으면 중복으로 넣지 않는다
        dup = [{"id": "portal-idol-tokyo-1b", "start": "2026-12-25", "end": "2026-12-25",
                "region": "tokyo", "artist": "도쿄 공연", "venue": "SHIBUYA RING"}]
        merged2, carried2 = idol.carry_over_extra_region_events(prev, fresh + dup, ("osaka", "kobe"), TODAY, 14)
        self.assertNotIn("portal-idol-tokyo-1", [e["id"] for e in merged2])
        self.assertEqual(carried2, [])

    def test_live_portal_doc_keeps_restored_tokyo_and_manual_events(self):
        doc = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))
        regs = {e.get("region") for e in doc["events"]}
        self.assertTrue({"osaka", "kobe", "tokyo", "other"} <= regs, regs)
        self.assertIn("tokyo", doc.get("regions", []))
        manual = idol.load_portal_manual()
        # 포털 문서는 수집일 기준 end < 오늘 이벤트를 버린다 — 기준일도 문서 생성일·TicketDive 갱신일로 맞춰
        # 날짜가 넘어가도 지난 이벤트 때문에 실패하지 않게 한다.
        ref_day = TODAY
        for key in ("generatedAt", "ticketdiveRefreshedAt"):
            try:
                ref_day = max(ref_day, datetime.date.fromisoformat(str(doc.get(key) or "")[:10]))
            except ValueError:
                pass
        upcoming = {e["id"] for e in manual["events"] if e["end"] >= ref_day.isoformat()}
        ids = {e["id"] for e in doc["events"]}
        # 수동 보강 이벤트가 현재 포털 문서에 그대로 살아 있다
        self.assertEqual(len(upcoming - ids), 0)
        # 패치 대상 이벤트가 날짜 지나 문서에서 빠지는 롤오버가 있다(예: 12-25 공연) —
        # 지금 문서에 살아 있는 패치 대상 이벤트는 패치 필드가 적용돼야 한다.
        for e in [x for x in doc["events"] if x["id"] in manual["patches"]]:
            for k, v in manual["patches"][e["id"]].items():
                self.assertEqual(e.get(k), v, e["id"])
        if any(e["id"] == "portal-idol-6d404c4f41" for e in doc["events"]):
            sakuya = next(e for e in doc["events"] if e["id"] == "portal-idol-6d404c4f41")
            self.assertEqual(sakuya["lineup"], ["サクヤコノハナ"])
        self.assertEqual(idol.public_safety_violations(
            (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
