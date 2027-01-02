# -*- coding: utf-8 -*-
"""오시스테 신멤버 5명 추가(2026-12-31) 회귀 테스트 — あいすなっつ 3 · オカシリゾート 1 · Dr.CUTTER 1.

직전 6d4de2bc(졸업·탈퇴·활동종료 멤버 20명 정리)에서 공식 현원 7/5/7명보다 프로필 목록이 적어
partial=true(신규 멤버 DB 미등재)로 남았던 3팀에, 공개 공식 출처(공식 X 게시·공식 사이트·본인 lit.link)로
검증한 신멤버 5명을 추가했다.

- あいすなっつ: げきあつぽめ @pome_icenuts · あまねえる @eru_icenuts · おとはねね @nene_icenuts
  (공식 X @ice_nuts_ 2026-12-07 https://x.com/ice_nuts_/status/2129937352114262021 「新メンバー3名を迎えた…」)
- オカシリゾート: 高松あいり @okashi_re_airi (공식 사이트 studio-lis.com/okashi-resort MEMBER · 멤버 페이지)
- Dr.CUTTER: ぼく @dr_boku (공식 X @Dr___info 2026-12-09 「新メンバー『ぼく』加え12月27日より新体制スタート」)

· 3팀 모두 members == memberCount == 7/5/7 · bioJa 「現在N人で活動中」 복원 · KO bio 도 N인조 · partial=false(full 전환).
· 공식 X 아바타 5장(300×300 webp) — assets/teams/{icenuts-m6,m7,m8,okashistaff-m6,drcutter-m9}.webp.
· 확인된 SNS 만: X 5명 + TikTok 5명 · Instagram·YouTube 0건(추측 링크 없음).
· 랭킹: members 6,944→6,949 · collected 7,045→7,050 · totalMembers 8,083→8,088 · partialTeams 161→158 ·
  fullTeams 1,224→1,227 · tiktok 2,876→2,881 · X+TT 419→424.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

NORM = idol._norm_name

TEAMS = {
    "あいすなっつ": {
        "members": ["ゆめぴりか", "ぱちぱちらむね", "たるるまの", "しらたましゅ", "げきあつぽめ", "あまねえる", "おとはねね"],
        "membersKo": ["유메피리카", "파치파치라무네", "타루루마노", "시라타마슈", "게키아츠포메", "아마네에루", "오토하네네"],
        "memberCount": 7,
        "bioJa": "あいすなっつは東京都を拠点に活動するアイドルグループ。現在7人で活動中。",
        "bio": "도쿄를 거점으로 활동하는 7인조 아이돌 그룹.",
    },
    "オカシリゾート": {
        "members": ["佐藤ふう", "白夢さゆ", "花園さくら", "咲月すい", "高松あいり"],
        "membersKo": ["사토후우", "시로유메사유", "하나조노사쿠라", "사츠키스이", "타카마츠아이리"],
        "memberCount": 5,
        "bioJa": "オカシリゾートは東京都を拠点に活動するアイドルグループ。ひとことで言うと「王道系」。現在5人で活動中。",
        "bio": "도쿄를 거점으로 활동하는 5인조 아이돌 그룹. 한마디로 '왕도계'.",
    },
    "Dr.CUTTER": {
        "members": ["毒喰 病", "堕天使=憂憂", "可哀 よごれ", "ルカ", "Nekkkky", "週休七日", "ぼく"],
        "membersKo": ["도쿠쇼쿠 뵤우", "다텐시=유우유우", "카아이 요고레", "루카", "Nekkkky", "슈우큐시치니치", "보쿠"],
        "memberCount": 7,
        "bioJa": "Dr.CUTTERは東京都を拠点に活動するアイドルグループ。ひとことで言うと「Neo原宿毒Kawaii」。現在7人で活動中。",
        "bio": "도쿄를 거점으로 활동하는 7인조 아이돌 그룹. 한마디로 'Neo 하라주쿠 독 Kawaii'.",
    },
}

# 신멤버 5명 — (팀, 이름, nameKo, xUrl, tiktokUrl, photo, photo sha256)
NEW_MEMBERS = [
    ("あいすなっつ", "げきあつぽめ", "게키아츠포메", "https://x.com/pome_icenuts",
     "https://www.tiktok.com/@po_pome_", "assets/teams/icenuts-m6.webp",
     "ac029c66b2b03a0e2926ad53740a552177ba27d6ad106feb951c57389e6a4364"),
    ("あいすなっつ", "あまねえる", "아마네에루", "https://x.com/eru_icenuts",
     "https://www.tiktok.com/@eru_icenuts", "assets/teams/icenuts-m7.webp",
     "6092dc1cf3e8bef4124f6f2e76445a167aafed51d4b10a903eeea8542bdbaed3"),
    ("あいすなっつ", "おとはねね", "오토하네네", "https://x.com/nene_icenuts",
     "https://www.tiktok.com/@nene_icenuts", "assets/teams/icenuts-m8.webp",
     "d7c939494a7668c5562312b42d9bfbe7513fcd133ba7975a61235f007ff08f14"),
    ("オカシリゾート", "高松あいり", "타카마츠아이리", "https://x.com/okashi_re_airi",
     "https://www.tiktok.com/@takamatsuairi", "assets/teams/okashistaff-m6.webp",
     "628900ceced34d1285d94fc0cd9e8b0a5ce9caa5fbce10aec3bfbce43228356b"),
    ("Dr.CUTTER", "ぼく", "보쿠", "https://x.com/dr_boku",
     "https://www.tiktok.com/@dr_boku", "assets/teams/drcutter-m9.webp",
     "40e211670623418a0fb4382de09715098323522308fc7dda87287da060ef4787"),
]
# X 팔로워 실측(fxtwitter 2026-12-31) · TikTok 실측(statsV2 2026-12-31)
# 2027-01-01 유키 배치 4·6 정리(졸업·탈퇴 19명 제거·신멤버 7명 추가) 뒤 재정렬된 순위.
EXPECT_RANK = {
    # 2027-01-01 松山あおい(X 26,506 · 407위) 랭킹 진입으로 407위 이하 전원 +1.
    # 2027-01-01 椎名みく(X 383 · 6,195위) 랭킹 진입으로 6,195위 이하 전원 +1.
    "okashi_re_airi": (2214, 4188, 8409),
    "pome_icenuts": (2977, 2708, 1918),
    "dr_boku": (6675, 317, 7097),
    "eru_icenuts": (6736, 295, 104),
    "nene_icenuts": (7116, 160, 72),
}
EXPECT_X_SUM = {"あいすなっつ": 53269, "オカシリゾート": 19615, "Dr.CUTTER": 4019}
KIDS = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class NewMembers5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.mf = _load("data/idol_member_followers.json")
        cls.ms = _load("data/idol_member_sns.json")
        cls.rep = _load("data/member_sns_totals_report.json")
        cls.tot = _load("data/idol_sns_totals.json")
        cls.pby = {t["name"]: t for t in cls.prof["teams"]}
        cls.tby = {t["name"]: t for t in cls.teams["teams"]}
        cls.mby = {t["name"]: t for t in cls.mf["teams"]}
        cls.sby = {t["name"]: t for t in cls.tot["teams"]}
        cls.mf_by_h = {m["handle"]: m for m in cls.mf["members"]}
        cls.ms_by_h = {m["handle"]: m for m in cls.ms["members"]}

    def test_profiles_full_and_bio_restored(self):
        for name, e in TEAMS.items():
            rec = self.pby[name]
            self.assertEqual(rec["members"], e["members"], name)
            self.assertEqual([m["name"] for m in rec["memberProfiles"]], e["members"], name)
            self.assertEqual(rec["membersKo"], e["membersKo"], name)
            self.assertEqual(rec["memberCount"], e["memberCount"], name)
            self.assertEqual(len(rec["members"]), rec["memberCount"], name)
            self.assertEqual(rec["bioJa"], e["bioJa"], name)
            self.assertEqual(rec["bio"], e["bio"], name)

    def test_new_member_profiles_and_photos(self):
        for team, name, name_ko, x_url, tt_url, photo, sha in NEW_MEMBERS:
            rec = self.pby[team]
            mp = next(m for m in rec["memberProfiles"] if m["name"] == name)
            self.assertEqual(mp, {"name": name, "nameKo": name_ko, "photo": photo,
                                  "xUrl": x_url, "tiktokUrl": tt_url}, name)
            self.assertNotIn("instagramUrl", mp, name)   # IG 확인 0건 — 추측 링크 없음
            self.assertNotIn("excludeFromRanking", mp, name)
            self.assertNotIn("excludeFromPromotion", mp, name)
            f = ROOT / photo
            self.assertTrue(f.is_file(), photo)
            raw = f.read_bytes()
            self.assertGreater(len(raw), 1000, photo)
            self.assertEqual(raw[:4], b"RIFF")
            self.assertEqual(raw[8:12], b"WEBP")
            self.assertEqual(hashlib.sha256(raw).hexdigest(), sha, photo)

    def test_teams_doc_mirrors_profiles(self):
        for name, e in TEAMS.items():
            row = self.tby[name]
            self.assertEqual(row["members"], e["members"], name)
            self.assertEqual(row["membersKo"], e["membersKo"], name)
            self.assertEqual(row["bioJa"], e["bioJa"], name)
            self.assertEqual(row["bio"], e["bio"], name)
            self.assertEqual([m["name"] for m in row["memberProfiles"]], e["members"], name)

    def test_ranking_counts_and_three_teams_full(self):
        c, cov = self.mf["counts"], self.mf["coverage"]
        self.assertEqual(c["members"], 7303)
        self.assertEqual(c["teams"], 1555)
        self.assertEqual(c["partialTeams"], 147)   # 161 → 158 (3팀 full 전환)
        self.assertEqual(c["fullTeams"], 1408)     # 1,224 → 1,227
        self.assertEqual(c["collected"], 7414)     # 7,045 → 7,050 (+5 실측)
        self.assertEqual(c["totalMembers"], 8110)
        self.assertEqual(c["quarantined"], 1)
        self.assertEqual(cov["uniqueMembers"], 7303)
        self.assertEqual(cov["totalMembers"], 8110)
        self.assertEqual(cov["collected"], 7414)
        self.assertEqual(cov["ratio"], round(7414 / 8110.0, 4))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6744,
                                                 "teamsMajor": 59, "teamsUnderground": 1496})
        self.assertEqual([m["rank"] for m in self.mf["members"]], list(range(1, 7304)))
        self.assertEqual([t["rank"] for t in self.mf["teams"]], list(range(1, 1556)))
        for name, s in EXPECT_X_SUM.items():
            row = self.mby[name]
            self.assertEqual(row["followersSum"], s, name)
            self.assertFalse(row["partial"], name)
            self.assertEqual(row["countedMembers"], TEAMS[name]["memberCount"], name)
            self.assertEqual(row["memberCount"], TEAMS[name]["memberCount"], name)
        self.assertEqual(self.mby["あいすなっつ"]["rank"], 203)  # 2027-01-02 유키 X 62명·T-460/463 병합으로 202→203
        self.assertEqual(self.mby["オカシリゾート"]["rank"], 490)
        self.assertEqual(self.mby["Dr.CUTTER"]["rank"], 1156)

    def test_ranking_new_member_rows(self):
        for handle, (rank, x, tt) in EXPECT_RANK.items():
            m = self.mf_by_h[handle]
            self.assertEqual(m["rank"], rank, handle)
            self.assertEqual(m["followers"], x, handle)
            self.assertTrue(m["isNew"], handle)
            self.assertTrue((ROOT / m["photo"]).is_file(), m["photo"])
            s = self.ms_by_h[handle]
            self.assertEqual(s["rank"], rank, handle)
            self.assertEqual(s["x"], x, handle)
            self.assertEqual(s["tiktok"], tt, handle)
            self.assertIsNone(s["instagram"], handle)
            self.assertEqual(s["total"], x + tt, handle)
            self.assertEqual(s["badge"], "X+TT", handle)
            self.assertEqual(s["platforms"], ["x", "tiktok"], handle)
            self.assertEqual(s["uncollected"], ["instagram"], handle)
            self.assertTrue(s.get("tiktokUrl", "").startswith("https://www.tiktok.com/@"), handle)

    def test_member_sns_counts_and_report(self):
        c = self.ms["counts"]
        self.assertEqual(c["members"], 7303)
        self.assertEqual(c["x"], 7303)
        self.assertEqual(c["instagram"], 2957)
        self.assertEqual(c["tiktok"], 3021)
        self.assertEqual(c["badges"], {"X": 3779, "X+IG": 503, "X+IG+TT": 2454, "X+TT": 567})
        self.assertEqual(sum(c["badges"].values()), 7303)
        self.assertEqual(c["uncollected"], {"instagram": 4346, "tiktok": 4282})
        self.assertEqual([m["rank"] for m in self.ms["members"]], list(range(1, 7304)))
        rank = {m["handle"]: m["rank"] for m in self.mf["members"]}
        for m in self.ms["members"]:
            self.assertEqual(m["rank"], rank[m["handle"]], m["handle"])
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.rep["counts"], c)
        self.assertEqual(self.rep["sources"]["x"]["members"], 7303)
        self.assertTrue(all(ch["pass"] for ch in self.rep["checks"]))
        # TikTok manualAdds — 신멤버 5명 statsV2 실측 기록
        man_handles = {m.get("handle") for m in self.ms["sources"]["tiktok"].get("manualAdds", [])}
        for h in EXPECT_RANK:
            self.assertIn(h, man_handles, h)

    def test_sns_totals_and_snapshot(self):
        for name, x in EXPECT_X_SUM.items():
            self.assertEqual(self.sby[name]["x"], x, name)
        self.assertEqual(self.tot["counts"]["teams"], 1616)  # 1555 + 2027-01-01 솔로 SNS 복구 169
        self.assertEqual(self.tot["counts"]["youtube"], 1206)
        self.assertEqual(self.tot["counts"]["instagram"], 746)
        self.assertEqual(self.tot["counts"]["tiktok"], 786)
        self.assertEqual(self.tot["counts"]["x"], 1555)
        self.assertEqual(self.tot["counts"]["soloRecovered"], 61)
        self.assertEqual(self.sby["あいすなっつ"]["rank"], 272)  # 2027-01-01 솔로 SNS 복구 포함 반영
        self.assertEqual(self.sby["オカシリゾート"]["rank"], 576)  # 2027-01-01 솔로 SNS 복구 포함 반영
        self.assertEqual(self.sby["Dr.CUTTER"]["rank"], 1277)  # 2027-01-01 솔로 SNS 복구 포함 반영
        snaps = ROOT / "data" / "follower_snapshots"
        self.assertTrue((snaps / "2026-12-31.json").is_file())
        self.assertIn("2026-12-31", self.mf["availableSnapshots"])
        snap = json.loads((snaps / "2026-12-31.json").read_text(encoding="utf-8"))
        for h in EXPECT_RANK:
            self.assertIn(h, snap["members"])

    def test_targets_queue_and_missing_profiles(self):
        sm = _load("data/targets/summary.json")
        self.assertEqual(sm["targets"]["miyu_member_ig_targets"]["rows"], 3183)  # IG 링크 보유 멤버만 대상
        self.assertEqual(sm["memberInstagramTargets"]["membersConsidered"], 7303)
        mp = _load("data/targets/missing_profiles.json")
        # 2027-01-01 자정 롤오버 자동싱크: 신규 idol 팀 234개(3,541→3,775) · 커버 3,449 = 91.36% · 빈 팀 326.
        # 팀 목록은 자동싱크마다 늘 수 있다(2027-01-01 10:21 싱크: 팀 5,324→5,325) — idol_teams.json 과 정합성으로 확인한다.
        idol_teams = [t for t in _load("data/idol_teams.json")["teams"] if t.get("target_type") == "idol"]
        self.assertEqual(mp["totalIdolTeams"], len(idol_teams))
        self.assertEqual(mp["coveredIdolTeams"] + mp["totalEmpty"], mp["totalIdolTeams"])
        self.assertEqual(mp["coveragePct"], round(mp["coveredIdolTeams"] / mp["totalIdolTeams"] * 100, 2))
        self.assertGreaterEqual(mp["coveragePct"], 91.3)
        self.assertEqual(mp["holdKidsCount"], 2)

    def test_evidence_and_protections(self):
        ev_ice = self.pby["あいすなっつ"]["evidence"]
        self.assertIn("https://x.com/ice_nuts_/status/2129937352114262021", ev_ice)
        for tok in ("pome_icenuts", "eru_icenuts", "nene_icenuts", "po_pome_", "@nene_icenuts"):
            self.assertIn(tok, ev_ice, tok)
        ev_os = self.pby["オカシリゾート"]["evidence"]
        self.assertIn("studio-lis.com/okashi-resort/member/高松あいり", ev_os)
        self.assertIn("okashi_re_airi", ev_os)
        self.assertIn("takamatsuairi", ev_os)
        ev_dr = self.pby["Dr.CUTTER"]["evidence"]
        self.assertIn("https://x.com/Dr___info/status/2137096356573687975", ev_dr)
        self.assertIn("lit.link/boku1118", ev_dr)
        self.assertIn("dr_boku", ev_dr)
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json",
                    "data/idol_member_sns.json", "data/idol_sns_totals.json", "data/targets/miyu_member_ig_targets.csv"):
            self.assertNotIn("idol-report.com", (ROOT / rel).read_text(encoding="utf-8"), rel)
        pnames = set(self.pby)
        for kids in KIDS:
            self.assertNotIn(kids, pnames, kids)
            row = self.tby.get(kids)
            # 2027-01-01 롤오버로 MADAMADA 는 공개 팀 목록에서 빠졌다 — 목록에 남은 키즈 팀은 memberProfiles 0건 유지.
            self.assertEqual((row or {}).get("memberProfiles") or [], [], kids)
        sora = next(m for m in self.pby["Cocotte"]["memberProfiles"] if m["name"] == "そら")
        self.assertEqual(sora, {"name": "そら", "nameKo": "소라",
                                "excludeFromRanking": True, "excludeFromPromotion": True})

    def test_kids_and_minor_policy_untouched(self):
        # おとはねね — 초등학생 아님(Wikipedia 生年月日 2009-11-11 → 17세·중학생 이상) → 제외 플래그 없음
        nene = next(m for m in self.pby["あいすなっつ"]["memberProfiles"] if m["name"] == "おとはねね")
        self.assertNotIn("excludeFromRanking", nene)
        self.assertNotIn("excludeFromPromotion", nene)
        for name in ("天神娘", "BABY HEART"):
            self.assertTrue(self.pby[name].get("excludeFromRanking"), name)
            self.assertTrue(self.pby[name].get("excludeFromPromotion"), name)


if __name__ == "__main__":
    unittest.main()
