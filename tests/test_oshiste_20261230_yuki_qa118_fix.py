"""2026-12-30 23:15 유키 전체 QA (접수 큐 118행 · #117937) 보완 3종 회귀 테스트.

1) 오늘(12/30) 오사카 공연 중복 2쌍 제거 — 회장 표기만 다른 같은 공연(공식 TicketDive 확인).
   - SHOW IN OSAKA 16:20: portal-idol-f8e5a40d81 유지 (idolgenba · Music&Sound Live Bar BK ·
     OPEN 16:00 / START 16:20 · ¥1,500 · https://t-dv.com/SHOWINOSAKA1230) /
     portal-idol-65558afdf4 제거 (idolwatch · Live Bar BK · 가격·개장 시각·티켓 링크 없음).
   - BACK LUCK 19:35: portal-idol-cbeabcc24a 유지 (idolgenba · 心斎橋Bigtwin Diner SHOVEL ·
     OPEN 19:20 / START 19:35 · ¥1,500〜 · https://t-dv.com/BACKLUCK1230) /
     portal-tick-b7f6335ec9 제거 (ticketdive · 心斎橋SHOVEL 표기만).
2) 공용 Instagram 계정 제외 — 같은 핸들을 2팀 이상이 공유하면 공유 팀 모두 제외(YT 공용 채널·TikTok 공용 URL 과 같은 원칙).
   - 유키 QA 3쌍: @official_cindog(シンデレラ宣言！·シュレーディンガーの犬) · @upupgirlsofficial(アップアップガールズ(仮)·
     アップアップガールズ（プロレス）) · @gmg_nagoya(STARRY×NIGHT↗︎·ぜろから☆すた→と) — 계정 성격 웹 확인(공용/소속사 공식).
   - 같은 원칙으로 스냅샷 전체 8그룹 · 랭킹 안 10팀 제외 (유효 IG 657 → 647).
3) prologue — 액세서리 숍이 아니라 oAno entertainment 소속 5인조 여성 아이돌 그룹(2026-04-29 신체제 데뷔).
   idol 유지 · 공식 근거로 bioJa 정정.

표준 라이브러리만 쓴다(네트워크 없음).
"""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import sync_idol_stay as idol  # noqa: E402
import build_sns_totals as sns  # noqa: E402

DROPPED = ("portal-idol-65558afdf4", "portal-tick-b7f6335ec9")
KEPT = ("portal-idol-f8e5a40d81", "portal-idol-cbeabcc24a")
TODAY = "2026-12-30"

# 유키 QA B3 가 지적한 공용 IG 3쌍 (핸들 → 두 팀)
SHARED_IG_PAIRS = {
    "@official_cindog": ("シンデレラ宣言！", "シュレーディンガーの犬"),
    "@upupgirlsofficial": ("アップアップガールズ(仮)", "アップアップガールズ（プロレス）"),
    "@gmg_nagoya": ("STARRY×NIGHT↗︎", "ぜろから☆すた→と"),
}
# 같은 원칙(스냅샷 전체에서 핸들 공유)으로 랭킹 안에서 함께 빠지는 나머지 4팀 — YT·TikTok 에서는 이미 빠져 있던 팀.
SHARED_IG_SINGLE_TEAMS = ("シャルロット", "お願い!!フルハウス", "クモリノチ。", "リリシック学園")
ALL_SHARED_IG_TEAMS = tuple(n for pair in SHARED_IG_PAIRS.values() for n in pair) + SHARED_IG_SINGLE_TEAMS


def _load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


def _planner(eid):
    for e in _load("data/idol_planner_events.json")["events"]:
        if e.get("id") == eid:
            return e
    return None


class TodayOsakaDuplicatePairTests(unittest.TestCase):
    def test_drop_ids_registered(self):
        for eid in DROPPED:
            self.assertIn(eid, idol.DUPLICATE_EVENT_DROP_IDS, eid)

    def test_kept_ids_not_dropped(self):
        for eid in KEPT:
            self.assertNotIn(eid, idol.DROPPED_EVENT_IDS, eid)

    def test_drop_duplicate_events_removes_only_the_duplicates(self):
        evs = [{"id": eid} for eid in DROPPED + KEPT]
        kept, dropped = idol.drop_duplicate_events(evs)
        self.assertEqual(dropped, len(DROPPED))
        self.assertEqual(sorted(e["id"] for e in kept), sorted(KEPT))

    def test_dropped_ids_absent_from_portal_and_planner(self):
        portal_ids = {e.get("id") for e in _load("data/idol_portal_events.json")["events"]}
        planner_ids = {e.get("id") for e in _load("data/idol_planner_events.json")["events"]}
        for eid in DROPPED:
            self.assertNotIn(eid, portal_ids, eid)
            self.assertNotIn(eid, planner_ids, eid)

    def _today_osaka(self):
        evs = [e for e in _load("data/idol_planner_events.json")["events"]
               if e.get("start") == TODAY and e.get("region") == "osaka"]
        if not evs:
            # 12/30 이 지나 자동 삭제된 뒤에는 오늘 목록 검사는 건너뛴다(등록·제거 검사는 위에서 항상 실행).
            self.skipTest("12/30 오사카 공연이 종료되어 자동 삭제됨")
        return evs

    def test_kept_canonical_events_have_official_fields(self):
        evs = self._today_osaka()
        ids = {e.get("id"): e for e in evs}
        show = ids.get("portal-idol-f8e5a40d81")
        back = ids.get("portal-idol-cbeabcc24a")
        self.assertIsNotNone(show)
        self.assertIsNotNone(back)
        self.assertEqual(show.get("artistJa"), "SHOW IN OSAKA")
        self.assertEqual(show.get("venueJa"), "Music&Sound Live Bar BK")
        self.assertEqual(show.get("timeJa"), "OPEN 16:00 / START 16:20")
        self.assertEqual(show.get("t0"), "16:20")
        self.assertEqual(show.get("priceJpy"), 1500)
        self.assertEqual(show.get("ticketUrl"), "https://t-dv.com/SHOWINOSAKA1230")
        self.assertEqual(back.get("artistJa"), "BACK LUCK")
        self.assertEqual(back.get("venueJa"), "心斎橋Bigtwin Diner SHOVEL")
        self.assertEqual(back.get("timeJa"), "OPEN 19:20 / START 19:35")
        self.assertEqual(back.get("t0"), "19:35")
        self.assertEqual(back.get("priceJpy"), 1500)
        self.assertEqual(back.get("ticketUrl"), "https://t-dv.com/BACKLUCK1230")

    def test_1230_osaka_has_no_duplicate_titles_and_31_events(self):
        evs = self._today_osaka()
        self.assertEqual(len(evs), 31)
        norm = lambda s: re.sub(r"[\s\W_]+", "", str(s or "")).lower()  # noqa: E731
        seen = {}
        for e in evs:
            key = norm(e.get("artistJa"))
            self.assertNotIn(key, seen, "duplicate title %r: %s ~ %s" % (e.get("artistJa"), seen.get(key), e.get("id")))
            seen[key] = e.get("id")


class SharedInstagramHandleTests(unittest.TestCase):
    def test_shared_handle_both_teams_excluded_unit(self):
        members = {"teams": [
            {"name": "Alpha", "followersSum": 1000},
            {"name": "Beta", "followersSum": 2000},
            {"name": "Gamma", "followersSum": 3000},
            {"name": "Delta", "followersSum": 4000},   # 랭킹 밖 짝(OutOfRank)과 핸들 공유
        ]}
        profiles = {"teams": [{"name": n, "category": "underground"} for n in ("Alpha", "Beta", "Gamma", "Delta")]}
        ig = {"platform": "instagram", "collectedAt": "2026-12-30T20:45:29+09:00", "items": [
            {"team": "Alpha", "status": "ok", "handle": "agency_ig", "followers": 50000},
            {"team": "Beta", "status": "ok", "handle": "agency_ig", "followers": 50000},
            {"team": "Gamma", "status": "ok", "handle": "gamma_own", "followers": 700},
            {"team": "Delta", "status": "ok", "handle": "delta_shared", "followers": 300},
            {"team": "OutOfRank", "status": "ok", "handle": "delta_shared", "followers": 300},
        ]}
        yt = {"platform": "youtube", "collectedAt": "2026-12-30T14:28:29+09:00", "items": []}
        doc, report = sns.build(yt, ig, None, members, profiles)
        by = {t["name"]: t for t in doc["teams"]}
        self.assertIsNone(by["Alpha"]["instagram"])
        self.assertIsNone(by["Beta"]["instagram"])
        self.assertEqual(by["Gamma"]["instagram"], 700)
        self.assertIsNone(by["Delta"]["instagram"])  # 랭킹 밖 짝과 공유 → 스냅샷 전체 판정으로 제외
        ig_rep = report["instagram"]
        self.assertEqual(ig_rep["excluded_counts"].get("shared_instagram_handle"), 3)  # Alpha·Beta·Delta
        groups = {g["handle"]: g for g in ig_rep["shared_handle_groups"]}
        self.assertEqual(groups["@agency_ig"]["in_ranking_teams"], ["Alpha", "Beta"])
        self.assertEqual(groups["@delta_shared"]["in_ranking_teams"], ["Delta"])
        self.assertEqual(sorted(ig_rep["verified_ok"]), [])

    def test_qa_three_pairs_have_no_instagram_in_totals(self):
        doc = _load("data/idol_sns_totals.json")
        by = {t["name"]: t for t in doc["teams"]}
        for handle, (a, b) in SHARED_IG_PAIRS.items():
            for n in (a, b):
                self.assertIn(n, by, n)
                self.assertIsNone(by[n]["instagram"], "%s (%s)" % (n, handle))
                self.assertNotIn("instagram", by[n]["platforms"], n)
                self.assertIn("instagram", by[n]["uncollected"], n)

    def test_all_shared_teams_excluded_and_counts_consistent(self):
        doc = _load("data/idol_sns_totals.json")
        report = _load("data/sns_totals_report.json")
        by = {t["name"]: t for t in doc["teams"]}
        for n in ALL_SHARED_IG_TEAMS:
            self.assertIsNone(by[n]["instagram"], n)
        self.assertEqual(doc["counts"]["instagram"], 746)  # 2027-01-01 솔로 SNS 복구 +80 (649 → 746)
        # 2026-12-30 23:45 아이미 YouTube 검증 배치3(478팀) → 2026-12-31 00:40 배치4(115팀) 반영 — YT 748→1,005→1,032
        self.assertEqual(doc["counts"]["youtube"], 1208)  # 2027-01-01 솔로 SNS 복구 +149 (1033 → 1206)
        self.assertEqual(doc["counts"]["tiktok"], 786)  # 2027-01-01 솔로 SNS 복구 +75 (696 → 786)
        self.assertEqual(doc["counts"]["badges"], {
            "TT": 5, "YT": 41, "YT+IG": 3, "YT+IG+TT": 5, "YT+TT": 8,
            "X": 256, "X+IG": 47, "X+IG+TT": 50, "X+TT": 51,
            "X+YT": 314, "X+YT+IG": 170, "X+YT+IG+TT": 471, "X+YT+TT": 196,
        })
        self.assertEqual(doc["counts"]["uncollectedTeams"]["instagram"], 1617 - 746)
        ig_rep = report["instagram"]
        self.assertEqual(ig_rep["valid_teams"], 746)
        self.assertEqual(ig_rep["excluded_counts"].get("shared_instagram_handle"), 10)
        self.assertTrue(report["rules"].get("instagram_shared_handle_all_excluded"))
        self.assertEqual(len(ig_rep["shared_handle_groups"]), 8)
        in_rank = sorted(n for g in ig_rep["shared_handle_groups"] for n in g["in_ranking_teams"])
        # 2027-01-02 유키 X 확인으로 MeMeQ(공용 IG @memeq_info)가 X 랭킹에 편입 → in_ranking_teams +1 (IG 측정 스냅샷 없음 → excluded 10 그대로)
        self.assertEqual(in_rank, sorted(ALL_SHARED_IG_TEAMS + ("MeMeQ",)))
        shared_ex = {e["team"] for e in ig_rep["excluded"] if e["reason"] == "shared_instagram_handle"}
        self.assertEqual(shared_ex, set(ALL_SHARED_IG_TEAMS))
        self.assertEqual(sum(ig_rep["excluded_counts"].values()) + ig_rep["valid_teams"], ig_rep["total_items"])

    def test_qa_three_pairs_specific_handles_in_report(self):
        report = _load("data/sns_totals_report.json")
        groups = {g["handle"]: g for g in report["instagram"]["shared_handle_groups"]}
        for handle, pair in SHARED_IG_PAIRS.items():
            self.assertIn(handle, groups, handle)
            self.assertEqual(sorted(groups[handle]["in_ranking_teams"]), sorted(pair), handle)
        # 계정 성격(공용/소속사 공식) — 웹 확인 근거를 report 에 남긴다.
        notes = report["rules"].get("instagram_shared_handle_notes") or {}
        for handle in SHARED_IG_PAIRS:
            self.assertIn(handle, notes, handle)

    def test_shared_teams_badge_and_total_exclude_instagram(self):
        doc = _load("data/idol_sns_totals.json")
        by = {t["name"]: t for t in doc["teams"]}
        for n in ALL_SHARED_IG_TEAMS:
            t = by[n]
            real = (t["x"] or 0) + (t["youtube"] or 0) + (t["instagram"] or 0) + (t["tiktok"] or 0)
            self.assertEqual(t["total"], real, n)
            self.assertNotIn("IG", t["badge"].split("+"), n)


class PrologueIdentityTests(unittest.TestCase):
    def test_prologue_is_idol_not_artist(self):
        teams = {t["name"]: t for t in _load("data/idol_teams.json")["teams"]}
        p = teams.get("prologue")
        self.assertIsNotNone(p)
        self.assertEqual(p.get("target_type"), "idol")
        self.assertEqual(p.get("category"), "underground")
        self.assertNotIn("aliasOf", p)

    def test_prologue_bio_and_evidence_corrected(self):
        prof = {p["name"]: p for p in _load("data/idol_team_profiles.json")["teams"]}
        p = prof.get("prologue")
        self.assertIsNotNone(p)
        self.assertEqual(p.get("target_type"), "idol")
        bio = p.get("bioJa") or ""
        self.assertIn("oAno entertainment", bio)
        self.assertIn("2026年4月29日", bio)
        self.assertNotIn("accessory shop", bio)
        self.assertIn("oano-et.jp/talent/prologue/", p.get("evidence") or "")
        teams = {t["name"]: t for t in _load("data/idol_teams.json")["teams"]}
        self.assertEqual(teams["prologue"].get("bioJa"), bio)

    def test_prologue_still_in_ranking_and_sns_totals(self):
        mf = _load("data/idol_member_followers.json")
        self.assertIn("prologue", {t.get("name") for t in mf["teams"]})
        sns_doc = {t["name"]: t for t in _load("data/idol_sns_totals.json")["teams"]}
        self.assertIn("prologue", sns_doc)
        self.assertEqual(sns_doc["prologue"]["badge"], "X+YT+IG+TT")


if __name__ == "__main__":
    unittest.main()
