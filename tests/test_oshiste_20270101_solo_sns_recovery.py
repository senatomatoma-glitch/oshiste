# -*- coding: utf-8 -*-
"""오시스테 — 2027-01-01 솔로 SNS 랭킹 누락 복구 + 재발 방지 가드 회귀 테스트.

계기: `idol_team_profiles.json` 솔로 287팀 중 234팀이 X 랭킹(idol_member_followers teams)에 없어,
`data/sns_sources/` 에 이미 실측(ok)이 있어도 `build_sns_totals.py` 의 `not_in_ranking` 규칙으로
통째로 버려졌다. 가드 통과 + 실측 ok 솔로를 `x: null`(0 금지)로 포함하고, 누락 재발 감지 가드
(`scripts/export_missing_solo_sns.py`)를 붙인다.

검증:
1) 합성 데이터 — X 미등록 솔로가 x:null 로 포함되고 가드(K-POP·excludeFromRanking·비아이돌·보호·
   hold kids)는 그대로 막힌다. 비솔로 랭킹 밖은 기존처럼 not_in_ranking 으로 빠진다.
   X 없는 팀은 X 대비 배수(outlier) 가드만 미적용(10만 이상 IG도 포함).
2) 실제 데이터 — soloRecovered 170팀 · x null 0 금지 · 15개 배지 · 가드 팀 미포함 · FLORERISA 오매칭 제외.
3) 감지 가드 — 회귀 알람 0, 남은 대상 64팀(needs 45·guarded 15·quality 1·noLinks 3),
   `data/targets/missing_solo_sns.{json,csv}` 존재, 합성 데이터로 알람 동작 확인.
4) sync_idol_stay 훅 · 문서 존재.
"""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))

import build_sns_totals as bst          # noqa: E402
import export_missing_solo_sns as guard  # noqa: E402


def read_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def synthetic_build():
    members = {"teams": [{"name": "既存チーム", "teamKey": "既存チーム", "followersSum": 1000}]}
    profiles = {"teams": [
        {"name": "既存チーム", "memberCount": 2, "category": "underground", "photo": "", "links": {}},
        {"name": "ソロA", "memberCount": 1, "members": ["ソロA"], "category": "underground",
         "base": "東京", "photo": "assets/teams/a.webp", "links": {"youtube": "https://www.youtube.com/@soloa"}},
        {"name": "ソロB", "members": ["ソロB"], "category": "major", "base": "大阪", "links": {}},
        {"name": "グループC", "memberCount": 3, "category": "underground", "links": {}},
        {"name": "保護ソロ", "memberCount": 1, "privacyNotice": {"ja": "x", "ko": "y"}, "links": {}},
        {"name": "MADAMADA", "memberCount": 1, "links": {}},
        {"name": "아이돌가수", "memberCount": 1, "links": {}},
        {"name": "アーティスト", "memberCount": 1, "category": "artist", "links": {}},
        {"name": "제외솔로", "memberCount": 1, "excludeFromRanking": True, "links": {}},
        {"name": "ゼロソロ", "memberCount": 1, "links": {}},
    ]}
    yt = {"items": [
        {"team": "既存チーム", "status": "ok", "subscribers": 100, "channelId": "c0", "url": "u0"},
        {"team": "ソロA", "status": "ok", "subscribers": 200, "channelId": "c1", "url": "u1"},
        {"team": "グループC", "status": "ok", "subscribers": 300, "channelId": "c3", "url": "u3"},
        {"team": "保護ソロ", "status": "ok", "subscribers": 400, "channelId": "c4", "url": "u4"},
        {"team": "MADAMADA", "status": "ok", "subscribers": 500, "channelId": "c5", "url": "u5"},
        {"team": "아이돌가수", "status": "ok", "subscribers": 600, "channelId": "c6", "url": "u6"},
        {"team": "アーティスト", "status": "ok", "subscribers": 700, "channelId": "c7", "url": "u7"},
        {"team": "제외솔로", "status": "ok", "subscribers": 800, "channelId": "c8", "url": "u8"},
    ]}
    # X 가 없는 팀 — IG 15만(이전 배수 가드라면 ratio_outlier)도 X 대비 배수 판정 불가라 포함된다.
    ig = {"items": [
        {"team": "ソロA", "handle": "soloa", "followers": 150000, "status": "ok",
         "url": "https://instagram.com/soloa"},
    ]}
    tt = {"results": [
        {"team": "ソロB", "tiktok_url": "https://www.tiktok.com/@solob", "followers": 5000, "status": "ok"},
        {"team": "ソロA", "tiktok_url": "https://www.tiktok.com/@soloa", "followers": 400, "status": "ok"},
        {"team": "ゼロソロ", "tiktok_url": "https://www.tiktok.com/@zerosolo", "followers": 0, "status": "ok"},
    ]}
    return bst.build(yt, ig, tt, members, profiles)


class SyntheticSoloRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.report = synthetic_build()
        cls.by = {t["name"]: t for t in cls.doc["teams"]}

    def test_solo_x_null_included_and_never_zero(self):
        a = self.by["ソロA"]
        self.assertIsNone(a["x"])
        self.assertTrue(a.get("soloRecovered"))
        self.assertEqual(a["badge"], "YT+IG+TT")
        self.assertEqual(a["platforms"], ["youtube", "instagram", "tiktok"])
        self.assertEqual(a["uncollected"], ["x"])
        self.assertEqual((a["youtube"], a["instagram"], a["tiktok"]), (200, 150000, 400))
        self.assertEqual(a["total"], 150600)
        self.assertEqual(a["teamKey"], "ソロa")  # norm_name: NFKC 소문자
        self.assertEqual(a["tier"], "underground")
        self.assertEqual(a["region"], "tokyo")
        b = self.by["ソロB"]
        self.assertIsNone(b["x"])
        self.assertEqual(b["badge"], "TT")
        self.assertEqual((b["tier"], b["region"]), ("major", "osaka"))
        self.assertEqual(b["total"], 5000)
        self.assertEqual(self.doc["counts"]["teams"], 3)
        self.assertEqual(self.doc["counts"]["x"], 1)
        self.assertEqual(self.doc["counts"]["soloRecovered"], 2)
        self.assertEqual(self.doc["counts"]["uncollectedTeams"]["x"], 2)
        self.assertEqual(self.doc["counts"]["badges"], {"X+YT": 1, "TT": 1, "YT+IG+TT": 1})
        self.assertEqual(self.doc["sources"]["x"]["file"], "data/idol_member_followers.json")
        # 0 은 절대 숫자로 쓰지 않는다
        for t in self.doc["teams"]:
            for k in ("x", "youtube", "instagram", "tiktok"):
                self.assertTrue(t[k] is None or t[k] > 0, (t["name"], k, t[k]))
        self.assertNotIn("ゼロソロ", self.by)

    def test_guards_still_block(self):
        for name in ("グループC", "保護ソロ", "MADAMADA", "아이돌가수", "アーティスト", "제외솔로"):
            self.assertNotIn(name, self.by, name)
        yc = self.report["youtube"]["excluded_counts"]
        # YT 는 랭킹 밖 팀을 is_blocked_team(excludeFromRanking 포함)으로 먼저 분류한다
        self.assertEqual(yc.get("kpop_guard"), 3)  # 아이돌가수(한글) + アーティスト(artist) + 제외솔로
        self.assertEqual(yc.get("exclude_from_ranking"), None)
        self.assertEqual(yc.get("not_in_ranking"), 3)  # グループC + 保護ソロ + MADAMADA
        self.assertEqual(self.report["soloRecovery"]["recoveredTeams"], 2)
        self.assertEqual(self.report["soloRecovery"]["byPlatform"],
                         {"youtube": 1, "instagram": 1, "tiktok": 2})
        self.assertEqual([x["team"] for x in self.report["soloRecovery"]["xNullLargest"]],
                         ["ソロA"])  # IG 150,000 → X-null 10만 이상 리포트 기록


class CommittedSoloRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_json("data/idol_sns_totals.json")
        cls.report = read_json("data/sns_totals_report.json")
        cls.by = {t["name"]: t for t in cls.doc["teams"]}
        cls.solo = [t for t in cls.doc["teams"] if t.get("soloRecovered")]

    def test_counts_and_x_null_rows(self):
        c = self.doc["counts"]
        live.assert_sns_totals_invariants(self)
        self.assertEqual(len(self.solo), c["soloRecovered"])
        for t in self.solo:
            self.assertIsNone(t["x"], t["name"])
            self.assertNotIn("x", t["platforms"], t["name"])
            self.assertIn("x", t["uncollected"], t["name"])
            self.assertTrue(any(t[k] is not None for k in ("youtube", "instagram", "tiktok")), t["name"])
            self.assertEqual(t["total"], (t["youtube"] or 0) + (t["instagram"] or 0) + (t["tiktok"] or 0))
            self.assertNotIn("X", t["badge"].split("+"), t["name"])
        for t in self.doc["teams"]:
            if not t.get("soloRecovered"):
                self.assertIsNotNone(t["x"], t["name"])

    def test_core_examples_and_guards(self):
        # 松山あおい 는 74a944af 에서 X 랭킹으로 편입됨 — 다른 X 미등록 솔로로 확인한다
        # 2027-01-02 X 실측으로 水木春花(X 17,132) 는 X 랭킹 편입 → X 미등록 솔로 복구 예시는 夏焼雅 로 확인
        mizuki = self.by["水木春花"]
        self.assertEqual(mizuki["badge"], "X+YT+IG+TT")
        self.assertEqual(mizuki["x"], 17132)
        self.assertIsNone(mizuki.get("soloRecovered"))
        miyabi = self.by["夏焼雅"]
        self.assertIsNone(miyabi["x"])
        self.assertEqual(miyabi["badge"], "YT+IG+TT")
        self.assertTrue(miyabi.get("soloRecovered"))
        for k in ("youtube", "instagram", "tiktok"):
            self.assertIsInstance(miyabi[k], int, k)
        aoi = self.by["松山あおい"]
        self.assertEqual(aoi["badge"], "X+YT+IG+TT")
        self.assertIsInstance(aoi["x"], int)
        self.assertTrue(aoi.get("soloRecovered") is not True)
        yuki = self.by["柏木由紀"]
        self.assertIsNone(yuki["x"])
        self.assertEqual(yuki["badge"], "YT")
        # 가드된 솔로·오매칭 제외
        for name in ("태연 (소녀시대)", "아이유", "J.Y. Park", "まあちゃん8歳", "二宮和也",
                     "MADAMADA", "FLORERISA"):
            self.assertNotIn(name, self.by, name)
        sr = self.report["soloRecovery"]
        self.assertEqual(sr["soloProfiles"], 310)  # 2027-01-03 숨은 대어 배치 편입 294→311 → P2 ちくわﾁｬﾝ→ちくわ 병합으로 −1
        self.assertEqual(sr["soloMissingFromXRanking"], 113)  # P2 −1
        live.assert_sns_totals_invariants(self)
        self.assertEqual(sr["byPlatform"], {"youtube": 56, "instagram": 8, "tiktok": 18})  # P2 ちくわﾁｬﾝ YT → ちくわ(X 보유) 이관으로 −1
        self.assertEqual(self.doc["sources"]["youtube"]["solo"]["rows"], 25)
        self.assertEqual(self.doc["sources"]["tiktok"]["solo"]["rows"], 18)  # + 숨은 대어 배치 TikTok 5팀 중 신규 3팀(2027-01-03)
        # FLORERISA 는 YT_MISMATCH 로 기록된다
        fl = [e for e in self.report["youtube"]["excluded"] if e["team"] == "FLORERISA"]
        self.assertEqual(fl[0]["reason"], "mismatch_other_group")


class MissingSoloGuardTests(unittest.TestCase):
    def test_committed_report_no_alarm_and_targets_file(self):
        rep = guard.scan(ROOT)
        c = rep["counts"]
        self.assertEqual(c["soloProfiles"], 310)  # P2 −1 (ちくわﾁｬﾝ 병합)
        self.assertEqual(c["soloWithoutXRanking"], 113)  # P2 −1
        live.assert_sns_totals_invariants(self)
        self.assertEqual(c["remaining"], 52)  # 2027-01-03 숨은 대어 배치 19팀 편입으로 54→52
        self.assertEqual(c["needsMeasurement"], 29)
        self.assertEqual(c["guarded"], 15)
        self.assertEqual(c["excludedByQualityGuard"], 1)
        self.assertEqual(c["noLinks"], 7)
        self.assertEqual(c["alarms"], 0)
        self.assertEqual(rep["alarms"], {"xRankingMissingFromSnsTotals": [], "soloSourceOkNotInTotals": []})
        self.assertEqual(rep["qualityExcludedNames"], ["FLORERISA"])
        self.assertIn("FLORERISA", rep["guardedNames"] + rep["qualityExcludedNames"] + rep["noLinksNames"] + rep["needsMeasurementNames"])
        self.assertEqual(len(rep["byPlatform"]["x"]), 29)
        self.assertEqual({k: len(v) for k, v in rep["byPlatform"].items()},
                         {"youtube": 0, "tiktok": 0, "instagram": 6, "x": 29})
        # 저장된 JSON·CSV 가 scan 결과와 일치
        j = read_json("data/targets/missing_solo_sns.json")
        self.assertEqual(j["counts"], c)
        self.assertEqual(len(j["items"]), 52)
        with (ROOT / "data/targets/missing_solo_sns.csv").open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 29)
        self.assertEqual(rows[0]["status"], "needs_measurement")
        self.assertEqual([r["priority_rank"] for r in rows], [str(i) for i in range(1, 30)])
        # ::warning 한 줄 출력
        lines = guard.emit_warnings(rep)
        self.assertTrue(any(l.startswith("::warning::오시스테 X 미등록 솔로 실측 대상 29팀 남음") for l in lines))

    def test_synthetic_alarm_fires_when_ok_solo_dropped(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            data = tmp / "data"
            (data / "sns_sources").mkdir(parents=True)
            (data / "idol_team_profiles.json").write_text(json.dumps({"teams": [
                {"name": "ソロX", "memberCount": 1, "links": {"youtube": "https://www.youtube.com/@solox"}},
            ]}, ensure_ascii=False), encoding="utf-8")
            (data / "idol_member_followers.json").write_text(json.dumps({"teams": []}), encoding="utf-8")
            (data / "idol_sns_totals.json").write_text(json.dumps({"teams": []}), encoding="utf-8")
            (data / "sns_totals_report.json").write_text(json.dumps({
                "youtube": {"excluded": [{"team": "ソロX", "reason": "not_in_ranking"}]}
            }), encoding="utf-8")
            (data / "sns_sources" / "result_python_yt_2026-12-30.json").write_text(json.dumps({"items": [
                {"team": "ソロX", "status": "ok", "subscribers": 123, "channelId": "UCx", "url": "u"},
            ]}), encoding="utf-8")
            rep = guard.scan(tmp)
            self.assertEqual(rep["counts"]["alarms"], 1)
            self.assertEqual(rep["items"][0]["status"], "alarm_source_ok_not_in_totals")
            lines = guard.emit_warnings(rep)
            self.assertTrue(any("솔로 SNS 누락" in l for l in lines))
            # 품질 가드(mismatch)로 빠진 경우는 알람이 아니다
            (data / "sns_totals_report.json").write_text(json.dumps({
                "youtube": {"excluded": [{"team": "ソロX", "reason": "mismatch_other_group"}]}
            }), encoding="utf-8")
            rep2 = guard.scan(tmp)
            self.assertEqual(rep2["counts"]["alarms"], 0)
            self.assertEqual(rep2["items"][0]["status"], "excluded_by_quality_guard")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class HookAndDocsTests(unittest.TestCase):
    def test_sync_hook_and_docs(self):
        src = (ROOT / "scripts/sync_idol_stay.py").read_text(encoding="utf-8")
        self.assertIn("import export_missing_solo_sns as _missing_solo", src)
        self.assertIn("MISSING_SOLO_SNS", src)
        doc = (ROOT / "docs/solo-sns-recovery-2027-01-01.md").read_text(encoding="utf-8")
        for needle in ("솔로 **287팀**", "**233팀**", "**169팀**", "**1,555**", "export_missing_solo_sns.py"):
            self.assertIn(needle, doc, needle)
        # ranking.js 는 null 미수집 호환 그대로(0 금지)
        js = (ROOT / "assets/ranking.js").read_text(encoding="utf-8")
        self.assertIn("if (v === null || v === undefined) return null;", js)


if __name__ == "__main__":
    unittest.main()
