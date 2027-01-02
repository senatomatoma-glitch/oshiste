# -*- coding: utf-8 -*-
"""오시스테 — 오사카 멤버 TikTok·Instagram 미수집 크레딧 0 스캔 (2027-01-02, X +266명 반영 후).

스코프: 활동 거점(base) 大阪 인 X 랭킹 등재 멤버 792명(팀 중복 등재 12행 병합) 중
· TikTok 미수집 585명 → 프로필 tiktokUrl 실측 2명 + X 공개 바이오(fxtwitter/x.com OG)·
  본인 lit.link/1link 허브 발굴 75명 + 팀 공식 사이트 발굴 6명 = 83명 추가
  statsV2.followerCount 정확값 · uniqueId 일치 · nickname/signature 본인 교차확인
  (팀 공식·타인 계정 URL 제외 · 죽은 링크 20건(10221)은 반영 안 함 · 추정치·0 채우기 0)
· Instagram 미수집 597명 → 로그인 벽으로 팔로워 수는 null 유지,
  공식 소스(memberProfiles.instagramUrl 14 · 본인 X 바이오/허브 104 · 팀 공식 사이트 7)에서
  확인된 instagramUrl 124명 보강 (+ 기존 보유 1명) → 미유 배치용 data/targets/osaka_member_ig_targets.csv

counts(전체): tiktok 2880→3021 · badges X 3828→3745 · X+TT 426→509 · uncollected tiktok 4331→4248
(instagram 2957 · uncollected instagram 4346 · X+IG 503 · X+IG+TT 2454 · members 7303 그대로).
금지 출처 0 · 보호 대상(カナちゃん🍑·みう·Cocotte そら #js6) 무변경.

표준 라이브러리만 쓴다(네트워크 없음).
"""
import csv
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TT_ADDED = 83
IG_URL_ADDED = 124


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class OsakaTtIgScanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms = _load("data/idol_member_sns.json")
        cls.rep = _load("data/member_sns_totals_report.json")
        cls.by = {m["handle"]: m for m in cls.ms["members"]}
        cls.mf = _load("data/idol_member_followers.json")
        cls.summary = _load("data/targets/osaka_ttig_scan_summary.json")

    def test_counts_and_badges(self):
        c = self.ms["counts"]
        self.assertEqual((c["members"], c["x"], c["instagram"], c["tiktok"]), (7303, 7303, 3068, 3191))
        self.assertEqual(c["badges"], {"X": 3579, "X+IG": 533, "X+IG+TT": 2535, "X+TT": 656})
        self.assertEqual(c["uncollected"], {"instagram": 4235, "tiktok": 4112})
        self.assertEqual(sum(c["badges"].values()), c["members"])
        self.assertEqual(c["tiktok"] + c["uncollected"]["tiktok"], c["members"])
        self.assertEqual(len(self.mf["members"]), 7303)

    def test_report_sha_and_scan_meta(self):
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.rep["outBytes"], len(raw))
        self.assertTrue(self.rep.get("allPass"))
        self.assertEqual(self.rep["counts"]["tiktok"], 3191)
        scan = self.ms["sources"]["tiktok"]["osakaScan"]
        self.assertEqual(scan["accepted"]["total"], TT_ADDED)
        self.assertEqual(scan["targets"]["osakaRankedMembers"], 792)
        self.assertEqual(scan["targets"]["ttUncollected"], 585)
        ig = self.ms["sources"]["instagram"]["osakaUrlBoost"]
        self.assertEqual(ig["urlsAdded"], IG_URL_ADDED)
        self.assertEqual(ig["sources"], {"bio_hub_official": 104, "memberProfile": 13, "team_site_hub": 7})

    def test_tiktok_added_spot_checks(self):
        # 프로필 tiktokUrl 실측 2명
        self.assertEqual(self.by["ochapa_kosuzu"]["tiktok"], 552)
        self.assertEqual(self.by["ochapa_kosuzu"]["tiktokUrl"], "https://www.tiktok.com/@ochapa_kosuzu")
        self.assertEqual(self.by["nopas_rara"]["tiktok"], 4893)
        self.assertEqual(self.by["nopas_rara"]["tiktokUrl"], "https://www.tiktok.com/@yakiimo75")
        # X 바이오·허브 발굴 statsV2 실측
        self.assertEqual(self.by["sanu_nemu"]["tiktok"], 191)
        self.assertEqual(self.by["ndia_aera"]["tiktok"], 13773)
        self.assertEqual(self.by["cocona_tp"]["tiktok"], 46)
        self.assertEqual(self.by["cocona_tp"]["tiktokUrl"], "https://www.tiktok.com/@maratan._.557")
        self.assertEqual(self.by["gri_hitori"]["tiktok"], 698)
        self.assertEqual(self.by["ax_miharu"]["tiktok"], 12233)
        # 팀 공식 사이트 멤버 블록에서 발굴 (matatabi · 神薙-時うさぎ-)
        self.assertEqual(self.by["matatabi_koyagi"]["tiktok"], 199)
        self.assertEqual(self.by["tokiusa_naru"]["tiktok"], 49247)
        self.assertEqual(self.by["tokiusa_naru"]["tiktokUrl"], "https://www.tiktok.com/@naru_00cha")
        self.assertEqual(self.by["tokiusa_rui"]["tiktok"], 594)
        # fxtwitter 재시도로 찾은 후보 + X +266 신규 오사카 멤버
        self.assertEqual(self.by["kamuro_kanade"]["tiktok"], 3186)
        self.assertEqual(self.by["nopas_riru"]["tiktok"], 21643)
        self.assertEqual(self.by["rize_lilial"]["tiktok"], 776)
        self.assertEqual(self.by["sanu_taiga"]["tiktok"], 1047)
        self.assertEqual(self.by["tsukumo___s108"]["tiktok"], 1187)
        self.assertEqual(self.by["hinamiuzuki__"]["tiktok"], 326)
        self.assertEqual(self.by["lull_chippoke"]["tiktok"], 612)
        self.assertEqual(self.by["voakie426"]["tiktok"], 232)

    def test_member_records_consistent(self):
        for m in self.ms["members"]:
            vals = {p: m.get(p) for p in ("x", "instagram", "tiktok")}
            self.assertEqual(m["total"], sum(v or 0 for v in vals.values()), m["handle"])
            self.assertEqual(m["platforms"], [p for p in ("x", "instagram", "tiktok") if vals[p] is not None], m["handle"])
            self.assertEqual(m["uncollected"], [p for p in ("instagram", "tiktok") if vals[p] is None], m["handle"])
            for p in ("instagram", "tiktok"):
                if vals[p] is not None:
                    self.assertGreater(vals[p], 0, m["handle"])   # 0 채우기 금지
            if m.get("tiktokUrl"):
                self.assertEqual(m["tiktokUrl"], re.sub(r"\?.*$", "", m["tiktokUrl"]), m["handle"])
        self.assertEqual(len(self.by), 7303)

    def test_instagram_url_boost_keeps_followers_null(self):
        # 2027-01-02 미유 오사카 IG 실측(107명) — URL 보강분 중 실측된 멤버는 양수 팔로워가 들어왔다
        for h in ("ndia_kohana", "karen_colorful", "gri_hitori", "sanu_yuu", "tokiusa_rui",
                  "matatabi_amika", "tsukumo___s108", "yugoku_ruka"):
            self.assertIsInstance(self.by[h]["instagram"], int, h)
            self.assertGreater(self.by[h]["instagram"], 0, h)
            self.assertTrue(self.by[h].get("instagramUrl", "").startswith("https://www.instagram.com/"), h)
        # kanjosen_sara — URL 보강만 된 미실측(not_found 17명 중 하나) → null 유지
        self.assertEqual(self.by["kanjosen_sara"]["instagramUrl"], "https://www.instagram.com/sara_hasumi_331/")
        self.assertIsNone(self.by["kanjosen_sara"]["instagram"])
        # IG 보유 수(팔로워 숫자) = 2,957 + 미유 오사카 107 + 신규 4
        self.assertEqual(sum(1 for m in self.ms["members"] if m.get("instagram") is not None), 3068)

    def test_osaka_residual_csvs(self):
        d = ROOT / "data/targets"
        ig_rows = list(csv.DictReader((d / "osaka_member_ig_targets.csv").open(encoding="utf-8")))
        tt_rows = list(csv.DictReader((d / "osaka_member_tiktok_residual.csv").open(encoding="utf-8")))
        self.assertEqual(len(ig_rows), 597)
        self.assertEqual(len(tt_rows), 502)
        self.assertEqual(list(ig_rows[0].keys()), ["rank", "name", "team", "x_handle", "instagram_url", "source"])
        self.assertEqual([int(r["rank"]) for r in ig_rows], sorted(int(r["rank"]) for r in ig_rows))
        self.assertEqual([int(r["rank"]) for r in tt_rows], sorted(int(r["rank"]) for r in tt_rows))
        with_url = [r for r in ig_rows if r["instagram_url"]]
        self.assertEqual(len(with_url), 125)
        self.assertTrue(all(r["instagram_url"].startswith("https://www.instagram.com/") for r in with_url))
        self.assertTrue(all(r["source"] in ("memberProfile", "x_bio_hub", "team_site_hub") for r in with_url))
        self.assertTrue(all(r["instagram_url"] == "" and r["source"] == "" for r in ig_rows if not r["instagram_url"]))
        # 2027-01-02 미유 실측 병합 뒤 — TT 잔여 CSV 중 실측 167명은 값이 있고, 나머지는 null 유지
        tt_measured = [r for r in tt_rows if self.by[r["x_handle"]]["tiktok"] is not None]
        self.assertEqual(len(tt_measured), 167)
        self.assertTrue(all(self.by[r["x_handle"]].get("tiktokUrl") for r in tt_measured))
        self.assertTrue(all(self.by[r["x_handle"]]["tiktok"] is None for r in tt_rows if self.by[r["x_handle"]].get("tiktokUrl") is None))
        ig_measured = [r for r in ig_rows if self.by[r["x_handle"]]["instagram"] is not None]
        self.assertEqual(len(ig_measured), 107)
        prot = {"BABY HEART", "天神娘", "EBiDAN NEXT", "ハロプロ研修生", "おやまLove it♡", "Alice girl'sＦ4", "Picotte"}
        self.assertFalse(prot & ({r["team"] for r in ig_rows} | {r["team"] for r in tt_rows}))
        for p in (d / "osaka_member_ig_targets.csv", d / "osaka_member_tiktok_residual.csv"):
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), p.name)   # BOM 없음
            self.assertNotIn(b"\r", raw)
        self.assertEqual(self.summary["tiktok"]["added"], TT_ADDED)
        self.assertEqual(self.summary["tiktok"]["residual"], 502)
        self.assertEqual(self.summary["tiktok"]["collectedAfter"], 290)
        self.assertEqual(self.summary["instagram"]["withUrl"], 125)
        self.assertEqual(self.summary["instagram"]["urlFromTeamSiteHub"], 7)
        self.assertEqual(self.summary["instagram"]["needUrlDiscovery"], 472)

    def test_no_forbidden_source_urls(self):
        for rel in ("data/targets/osaka_member_ig_targets.csv", "data/targets/osaka_member_tiktok_residual.csv",
                    "data/targets/osaka_ttig_scan_summary.json"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("idol-report.", text, rel)
            self.assertNotIn("liveidol.", text, rel)
        scan = json.dumps(self.ms["sources"]["tiktok"]["osakaScan"], ensure_ascii=False)
        self.assertNotIn("idol-report.", scan)
        self.assertNotIn("liveidol.", scan)


if __name__ == "__main__":
    unittest.main()
