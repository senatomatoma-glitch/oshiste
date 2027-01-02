# -*- coding: utf-8 -*-
"""오시스테 — 松山あおい SNS 실측 반영 · 소개글 보강 · 랭킹 복구 (2027-01-01 · IMG_5640).

① X @aoi_15candy 공개 실측(fxtwitter api.fxtwitter.com/aoi_15candy · 2027-01-01 20:31 JST → 26,506)
   → data/idol_member_followers.json (멤버 1명 · 팀 1팀) · data/idol_member_sns.json (X·IG·TT) 신규 등재.
② 이미 data/sns_sources/ 에 실측이 있던 Instagram 63,898(@aoi_oix2) · TikTok 238,672(@aoi_15candy) ·
   YouTube 75,400(@matsuyamaaoi) 이 'X 랭킹 팀이 아니다(not_in_ranking)' 로 버려지던 것을
   X 26,506 등재로 살려 SNS 합계 404,476 (X+YT+IG+TT) · 47위.
③ data/idol_team_profiles.json bioJa 보강 — lit.link 프로필 · 공식 사이트 aoi-15days.com ·
   idolwatch.jp/group/96979 원문에서 검증된 사실만, 일본어 3문장(한글 0자), evidence 유지.
   memberProfiles 에 개인 SNS 3종(팀 공식 링크와 같은 본인 계정 — 솔로).
④ 금지 출처(idol-report.com · liveidol.blog) 0건 · 추정치 없음 — 값은 전부 공개 실측 스냅샷 그대로.

표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

NAME = "松山あおい"
HANDLE = "aoi_15candy"
X = 26506
YT = 75400
IG = 63898
MEMBER_IG = 63927   # 2027-01-02 미유 신규 IG 재실측(63,898 → 63,927)
TT = 238672
TOTAL = 404476
# SNS 합계 랭킹 행은 2027-01-02 싱크의 TikTok 실측 캐시 갱신(238,672 → 238,636)을 반영한다.
TT_TOTALS = 238636


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class AoiSnsRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.mf = _load("data/idol_member_followers.json")
        cls.ms = _load("data/idol_member_sns.json")
        cls.tot = _load("data/idol_sns_totals.json")
        cls.ms_rep = _load("data/member_sns_totals_report.json")
        cls.pby = {t["name"]: t for t in cls.prof["teams"]}
        cls.tby = {t["name"]: t for t in cls.teams["teams"]}
        cls.mf_member = {m["handle"]: m for m in cls.mf["members"]}
        cls.mf_team = {t["name"]: t for t in cls.mf["teams"]}
        cls.ms_by = {m["handle"]: m for m in cls.ms["members"]}
        cls.tot_by = {t["name"]: t for t in cls.tot["teams"]}

    # ---------- ① 프로필 · 소개글 ----------
    def test_profile_bio_and_evidence(self):
        p = self.pby[NAME]
        bio = p["bioJa"]
        self.assertEqual(re.findall(r"[\uac00-\ud7a3]", bio), [], "bioJa 한글 0자")
        self.assertTrue(bio.startswith("松山あおいは東京都を拠点に活動するソロアイドル。"), bio)
        for needle in ("クリエイティブうたのおねえさん", "限界アニメ松山あおい物語", "pop'n music", "GITADORA"):
            self.assertIn(needle, bio)
        self.assertTrue(2 <= bio.count("。") <= 3, "자연스러운 일본어 2~3문장")
        for url in ("https://idolwatch.jp/group/96979", "https://aoi-15days.com/", "https://lit.link/matsuyamaaoi"):
            self.assertIn(url, p["evidence"])
        for bad in ("idol-report.com", "liveidol.blog"):
            self.assertNotIn(bad, p["evidence"])
            self.assertNotIn(bad, json.dumps(p, ensure_ascii=False))

    def test_member_profiles_sns_links(self):
        p = self.pby[NAME]
        self.assertEqual(p["memberCount"], 1)
        self.assertEqual(p["members"], [NAME])
        mp = p["memberProfiles"][0]
        self.assertEqual(mp["xUrl"], "https://x.com/aoi_15candy")
        self.assertEqual(mp["instagramUrl"], "https://www.instagram.com/aoi_oix2/")
        self.assertEqual(mp["tiktokUrl"], "https://www.tiktok.com/@aoi_15candy")
        # 사이트가 실제로 읽는팀 DB(idol_teams.json) 미러도 같다
        t = self.tby[NAME]
        self.assertEqual(t["bioJa"], p["bioJa"])
        self.assertEqual(t["memberProfiles"][0]["xUrl"], mp["xUrl"])
        self.assertEqual(t["memberProfiles"][0]["instagramUrl"], mp["instagramUrl"])
        self.assertEqual(t["memberProfiles"][0]["tiktokUrl"], mp["tiktokUrl"])

    # ---------- ② X 실측 → 멤버·팀 랭킹 ----------
    def test_x_member_and_team_in_followers(self):
        m = self.mf_member[HANDLE]
        self.assertEqual(m["name"], NAME)
        self.assertEqual(m["team"], NAME)
        self.assertEqual(m["followers"], X)
        self.assertTrue(m["isNew"])
        self.assertEqual(m["xUrl"], "https://x.com/aoi_15candy")
        t = self.mf_team[NAME]
        self.assertEqual(t["followersSum"], X)
        self.assertEqual(t["memberCount"], 1)
        self.assertEqual(t["countedMembers"], 1)
        self.assertFalse(t["partial"])
        self.assertEqual(t["memberHandles"], [HANDLE])
        self.assertTrue(t["isNew"])
        self.assertEqual(m["rank"], 420)
        self.assertEqual(t["rank"], 381)

    def test_followers_counts_and_snapshot(self):
        c = self.mf["counts"]
        self.assertEqual(c["members"], 7303)
        self.assertEqual(c["teams"], 1555)
        self.assertEqual(c["collected"], 7414)
        self.assertEqual(c["fullTeams"], 1408)
        self.assertEqual(self.mf["coverage"]["uniqueMembers"], 7303)
        self.assertAlmostEqual(self.mf["coverage"]["ratio"], round(7414 / 8110.0, 4), places=4)
        self.assertEqual(self.mf["tierCounts"]["teamsUnderground"], 1496)
        self.assertIn("2027-01-01", self.mf["availableSnapshots"])
        snap = _load("data/follower_snapshots/2027-01-01.json")
        self.assertEqual(snap["date"], "2027-01-01")
        self.assertIn(HANDLE, snap["members"])
        self.assertEqual(snap["members"][HANDLE]["followers"], X)
        self.assertIn(NAME, snap["teams"])
        self.assertEqual(snap["teams"][NAME]["followersSum"], X)

    # ---------- ③ 멤버 SNS(멀티 토글) ----------
    def test_member_sns_record(self):
        rec = self.ms_by[HANDLE]
        self.assertEqual(rec["x"], X)
        self.assertEqual(rec["instagram"], MEMBER_IG)
        self.assertEqual(rec["tiktok"], TT)
        self.assertEqual(rec["total"], X + MEMBER_IG + TT)
        self.assertEqual(rec["platforms"], ["x", "instagram", "tiktok"])
        self.assertEqual(rec["uncollected"], [])
        self.assertEqual(rec["badge"], "X+IG+TT")
        self.assertEqual(rec["rank"], self.mf_member[HANDLE]["rank"])
        self.assertEqual(rec["instagramUrl"], "https://www.instagram.com/aoi_oix2/")
        self.assertEqual(rec["tiktokUrl"], "https://www.tiktok.com/@aoi_15candy")
        # rank 재매핑 = followers rank 순 · 빈틈없음
        self.assertEqual([m["rank"] for m in self.ms["members"]], list(range(1, 7304)))
        for m in self.ms["members"]:
            self.assertEqual(m["rank"], self.mf_member[m["handle"]]["rank"], m["handle"])
        c = self.ms["counts"]
        self.assertEqual((c["members"], c["x"], c["instagram"], c["tiktok"]), (7303, 7303, 3068, 3191))
        self.assertEqual(c["badges"], {"X": 3579, "X+IG": 533, "X+IG+TT": 2535, "X+TT": 656})

    def test_member_sns_report_sha(self):
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.ms_rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.ms_rep["outBytes"], len(raw))
        self.assertTrue(self.ms_rep.get("allPass"))
        self.assertEqual(self.ms_rep["counts"]["members"], 7303)

    # ---------- ④ SNS 합계 랭킹 복구 ----------
    def test_sns_totals_row_recovered(self):
        t = self.tot_by[NAME]
        self.assertEqual(t["x"], X)
        self.assertEqual(t["youtube"], YT)
        self.assertEqual(t["instagram"], IG)
        self.assertEqual(t["tiktok"], TT_TOTALS)
        self.assertEqual(t["total"], X + YT + IG + TT_TOTALS)
        self.assertEqual(t["badge"], "X+YT+IG+TT")
        self.assertEqual(t["platforms"], ["x", "youtube", "instagram", "tiktok"])
        self.assertEqual(t["uncollected"], [])
        self.assertEqual(t["rank"], 48)  # 2027-01-01 솔로 SNS 복구 행 포함으로 47→48
        self.assertEqual(t["tierRank"], 23)
        c = self.tot["counts"]
        self.assertEqual((c["teams"], c["x"], c["youtube"], c["instagram"], c["tiktok"]), (1617, 1555, 1208, 746, 786))
        self.assertEqual(c["soloRecovered"], 62)
        self.assertEqual(c["badges"]["X+YT+IG+TT"], 471)
        self.assertEqual(c["uncollectedTeams"], {"x": 62, "youtube": 409, "instagram": 871, "tiktok": 831})
        self.assertEqual([r["rank"] for r in self.tot["teams"]], list(range(1, 1618)))

    def test_source_values_unchanged(self):
        """값의 출처는 기존 실측 스냅샷 그대로 — 새 숫자를 지어내지 않았다."""
        ig = _load("data/sns_sources/result_miyu_ig_2026-12-30_v2.json")["items"]
        tt = _load("data/sns_sources/result_python_tiktok_2026-12-30.json")["results"]
        yt = _load("data/sns_sources/result_python_yt_2026-12-30.json")["items"]
        row = [r for r in ig if r.get("team") == NAME][0]
        self.assertEqual((row["handle"], row["followers"], row["status"]), ("aoi_oix2", IG, "ok"))
        row = [r for r in tt if r.get("team") == NAME][0]
        self.assertEqual((row["followers"], row["status"]), (TT, "ok"))
        self.assertIn("aoi_15candy", row["tiktok_url"])
        row = [r for r in yt if r.get("team") == NAME][0]
        self.assertEqual((row["subscribers"], row["status"]), (YT, "ok"))
        self.assertEqual(row["channelId"], "UCU1SKINOqn5EMqxF_8Z0MtQ")


if __name__ == "__main__":
    unittest.main()
