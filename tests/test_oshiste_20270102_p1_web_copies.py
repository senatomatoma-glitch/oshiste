"""2027-01-02 DB 교통정리 Phase 3 — P1 경량화(웹 사본 3종) + 스테이징 이미지 중복 정리 회귀 테스트.

- data/idol_planner_events_web.json ← planner.js (원본 38필드 → 플래너가 읽는 22필드)
- data/idol_member_sns_web.json ← ranking.js · team-card.js (유도 4필드 제거)
- data/idol_member_followers_web.json ← ranking.js · team-card.js (members[].xUrl · checkedAt 제거 · team/tier/category/region/base 유지)
- 원본 3종은 불변. 프런트 fetch URL 은 사본으로 교체.
- oshiste_auto_merge 는 move(성공적으로 라이브에 쓴 뒤 스테이징 원본 삭제) · prune 스크립트는 md5 동일 사본 정리.
"""
import gzip
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import idol_teams_web as W  # noqa: E402
import idol_member_web as MW  # noqa: E402
import prune_profile_staging_images as PR  # noqa: E402


def _doc(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _txt(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


PLANNER_KEEP = {"id", "catKo", "catJa", "regionKo", "regionJa", "start", "end", "artistKo", "artistJa",
                "tourKo", "tourJa", "venueKo", "venueJa", "timeKo", "timeJa", "t0", "t1", "allday",
                "nook", "map", "cal", "t1Verified"}
PLANNER_DROP = {"cat", "region", "endAt", "detailUrl", "organizerUrl", "organizerName", "priceJpy",
                "ticketUrl", "saleStart", "ticketSales", "saleEnd", "validFrom", "walkIn",
                "walkInNoteJa", "walkInNoteKo", "soldOut"}


class PlannerWebCopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = _doc("data/idol_planner_events.json")
        cls.web = _doc("data/idol_planner_events_web.json")
        cls.web_txt = _txt("data/idol_planner_events_web.json")

    def test_exact_field_set_and_nothing_dropped_leaks(self):
        self.assertEqual(len(PLANNER_KEEP), 22)
        all_keys = set()
        for ev in self.src["events"]:
            all_keys |= set(ev.keys())
        self.assertEqual(len(all_keys), 38)
        self.assertEqual(PLANNER_KEEP | PLANNER_DROP, all_keys, "원본 38필드 = 유지 22 + 제외 16")
        self.assertEqual(self.web["count"], len(self.src["events"]))
        self.assertEqual(len(self.web["events"]), len(self.src["events"]))
        for ev in self.web["events"]:
            self.assertLessEqual(set(ev.keys()), PLANNER_KEEP)
            self.assertIn("id", ev)
        for dropped in PLANNER_DROP:
            self.assertNotIn('"%s":' % dropped, self.web_txt, "제외 필드가 사본에 남았다: " + dropped)

    def test_kept_values_equal_source(self):
        for a, b in zip(self.src["events"], self.web["events"]):
            self.assertEqual(a["id"], b["id"])
            for k, v in b.items():
                self.assertEqual(a[k], v, "%s %s" % (a["id"], k))
        # id 유일
        self.assertEqual(len({e["id"] for e in self.web["events"]}), len(self.web["events"]))

    def test_generated_matches_dump_and_is_smaller(self):
        self.assertEqual(self.web_txt, W.dump_planner_web(self.src), "sync 가 만드는 사본과 커밋본이 바이트 일치")
        raw_src = (ROOT / "data/idol_planner_events.json").read_bytes()
        raw_web = self.web_txt.encode("utf-8")
        self.assertLess(len(gzip.compress(raw_web, 9)), len(gzip.compress(raw_src, 9)) * 0.75)


class MemberWebCopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sns_src = _doc("data/idol_member_sns.json")
        cls.sns_web = _doc("data/idol_member_sns_web.json")
        cls.fol_src = _doc("data/idol_member_followers.json")
        cls.fol_web = _doc("data/idol_member_followers_web.json")

    def test_member_sns_web_drops_derived_only(self):
        self.assertEqual(_txt("data/idol_member_sns_web.json"), MW.dump_member_sns_web(self.sns_src))
        self.assertEqual(len(self.sns_web["members"]), len(self.sns_src["members"]))
        self.assertEqual(set(self.sns_web.keys()), set(self.sns_src.keys()))
        for a, b in zip(self.sns_src["members"], self.sns_web["members"]):
            for k in ("total", "platforms", "uncollected", "badge"):
                self.assertNotIn(k, b, "%s 웹 사본에 유도 필드 %s" % (a.get("handle"), k))
            for k, v in b.items():
                self.assertEqual(a[k], v, "%s %s" % (a.get("handle"), k))
            for k in ("handle", "x", "instagram", "tiktok"):
                self.assertIn(k, b)
        # 상위 메타(counts·platformLabels·excluded …)는 그대로
        self.assertEqual(self.sns_web["counts"], self.sns_src["counts"])
        raw_s = (ROOT / "data/idol_member_sns.json").read_bytes()
        raw_w = (ROOT / "data/idol_member_sns_web.json").read_bytes()
        self.assertLess(len(gzip.compress(raw_w, 9)), len(gzip.compress(raw_s, 9)))

    def test_member_followers_web_keeps_ranking_fields(self):
        self.assertEqual(_txt("data/idol_member_followers_web.json"), MW.dump_member_followers_web(self.fol_src))
        self.assertEqual(len(self.fol_web["members"]), len(self.fol_src["members"]))
        self.assertEqual(self.fol_web["teams"], self.fol_src["teams"], "teams[] 는 원본 그대로")
        for a, b in zip(self.fol_src["members"], self.fol_web["members"]):
            self.assertNotIn("xUrl", b)
            self.assertNotIn("checkedAt", b)
            for k in ("team", "tier", "category", "region", "base", "handle", "name", "nameKo", "followers", "rank", "teamKey"):
                self.assertEqual(a.get(k), b.get(k), "%s %s" % (a.get("handle"), k))
        for k in ("checkedAt", "comparedTo", "counts", "availableSnapshots", "quarantine"):
            if k in self.fol_src:
                self.assertEqual(self.fol_web.get(k), self.fol_src[k], k)
        raw_s = (ROOT / "data/idol_member_followers.json").read_bytes()
        raw_w = (ROOT / "data/idol_member_followers_web.json").read_bytes()
        self.assertLess(len(gzip.compress(raw_w, 9)), len(gzip.compress(raw_s, 9)))

    def test_frontend_fetches_web_copies(self):
        planner = _txt("assets/planner.js")
        self.assertIn('fetch("data/idol_planner_events_web.json"', planner)
        self.assertNotIn('fetch("data/idol_planner_events.json"', planner)
        ranking = _txt("assets/ranking.js")
        self.assertIn('var DATA_URL = "data/idol_member_followers_web.json";', ranking)
        self.assertIn('var MEMBER_SNS_DATA_URL = "data/idol_member_sns_web.json";', ranking)
        card = _txt("assets/team-card.js")
        self.assertIn('var FOLLOWERS_URL = "data/idol_member_followers_web.json";', card)
        self.assertIn('var MEMBER_SNS_URL = "data/idol_member_sns_web.json";', card)
        # 캐시 버스터
        self.assertIn("assets/planner.js?v=20270102a", _txt("planner.html"))
        self.assertIn("assets/ranking.js?v=20270102b", _txt("ranking.html"))
        self.assertIn("assets/team-card.js?v=20270102d", _txt("ranking.html"))
        self.assertIn("assets/team-card.js?v=20270102d", _txt("idol-stay.html"))

    def test_sync_wiring(self):
        src = _txt("scripts/sync_idol_stay.py")
        for needle in ("OUT_PLANNER_WEB_JSON = os.path.join(BASE, \"data\", \"idol_planner_events_web.json\")",
                       "planner_web_text = idol_teams_web.dump_planner_web(planner_doc)",
                       "member_web_texts = idol_member_web.dump_all(BASE)",
                       "write_if_changed(OUT_PLANNER_WEB_JSON, planner_web_text)",
                       "\"plannerweb\""):
            self.assertIn(needle, src, needle)
        self.assertIn("_member_web.write_all(", _txt("scripts/sync_member_followers.py"))


class AutoMergeMoveAndPruneTests(unittest.TestCase):
    def test_auto_merge_removes_staging_src_after_live_write(self):
        src = _txt("scripts/oshiste_auto_merge.py")
        self.assertIn("os.remove(src_img)", src)
        self.assertLess(src.index("os.remove(src_img)"), src.index("report[\"merged\"] = applied"),
                        "라이브 쓰기 뒤 · merged 확정 전에 스테이징 원본을 지운다")

    def test_real_repo_has_no_duplicate_staging_images_left(self):
        rep = PR.scan(str(ROOT))
        self.assertEqual([c["name"] for c in rep["candidates"]], [], "md5 동일 스테이징 사본 0")
        self.assertEqual(PR.dup_after(str(ROOT)), 0)
        on_disk = sorted(os.listdir(ROOT / "data/team_profiles_state/images"))
        self.assertEqual(sorted(k["name"] for k in rep["kept"]), on_disk)
        reasons = {k["reason"] for k in rep["kept"]}
        self.assertLessEqual(reasons, {"not_in_live_assets", "md5_differs", "pending_staged_payload"})

    def test_prune_logic_and_pending_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "assets", "teams"))
            st = os.path.join(tmp, "data", "team_profiles_state")
            os.makedirs(os.path.join(st, "images"))
            with open(os.path.join(tmp, "assets/teams/dup.webp"), "wb") as f:
                f.write(b"SAMEBYTES")
            with open(os.path.join(st, "images/dup.webp"), "wb") as f:
                f.write(b"SAMEBYTES")
            with open(os.path.join(tmp, "assets/teams/diff.webp"), "wb") as f:
                f.write(b"NEW")
            with open(os.path.join(st, "images/diff.webp"), "wb") as f:
                f.write(b"OLD")
            with open(os.path.join(tmp, "assets/teams/pend.webp"), "wb") as f:
                f.write(b"PENDING")
            with open(os.path.join(st, "images/pend.webp"), "wb") as f:
                f.write(b"PENDING")
            with open(os.path.join(st, "images/only.webp"), "wb") as f:
                f.write(b"ONLY")
            with open(os.path.join(tmp, "data/idol_team_profiles.json"), "w", encoding="utf-8") as f:
                json.dump({"teams": [{"name": "dup"}, {"name": "diff"}]}, f, ensure_ascii=False)
            with open(os.path.join(st, "enriched_profiles.json"), "w", encoding="utf-8") as f:
                json.dump({"teams": {"pend": {"name": "pend", "photo": "images/pend.webp"}}}, f, ensure_ascii=False)
            rep = PR.scan(tmp)
            self.assertEqual([c["name"] for c in rep["candidates"]], ["dup.webp"])
            kept = {k["name"]: k["reason"] for k in rep["kept"]}
            self.assertEqual(kept, {"diff.webp": "md5_differs", "pend.webp": "pending_staged_payload",
                                    "only.webp": "not_in_live_assets"})
            done = PR.apply(tmp)
            self.assertEqual(done["deleted"], 1)
            self.assertEqual(done["dupAfter"], 0)
            self.assertEqual(sorted(os.listdir(os.path.join(st, "images"))), ["diff.webp", "only.webp", "pend.webp"])


if __name__ == "__main__":
    unittest.main()
