"""2026-12-31 #119981 — 지하 TOP25 6팀 공식 IG·TikTok 라이브 실측 반영 + 僕が見たかった青空 major 교정 회귀 테스트.

배경(세나님 확정 #119981 · IMG_5577~5579 지하 TOP25 화면 점검):
 · 지하 TOP25 의 6팀이 공식 Instagram / TikTok 을 이미 갖고 있는데도 랭킹에서 「미수집」으로 빠져 있었다
   → 공식 여부를 확인한 계정만 실측값으로 반영.
 · 僕が見たかった青空(秋元康 프로듀스 · avex trax · 乃木坂46 공식 라이벌)이 「地下」 로 분류돼 있었다 → major 교정.
 · BAD IVY 의 Instagram 을 팀 「IVY」 가 가져가 있던 오매칭(@badivyofficial)도 함께 교정 → IVY 공식 @Ivy_tokyo_.

확인 항목:
 1. 6팀 프로필·팀 DB 링크(Instagram / TikTok) 와 2026-12-31 실측값
 2. 랭킹(SNS 합계) 반영 — 배지 X+YT+IG+TT · 합계 = 실제 값의 합 · 미수집 0건(가짜 0 금지)
 3. 僕が見たかった青空 category·tier = major (프로필 · 팀 DB · 랭킹 멤버·팀 레코드 · SNS 합계) + 재발 방지 오버라이드
 4. IVY Instagram 오매칭 교정
 5. 직사각 스냅샷 해시는 다른 회귀 테스트가 지킨다(여기서는 값만 확인).

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402

NORM = idol._norm_name

# 2026-12-31 라이브 실측 — IG: Social Blade 실측(공개 표시 70.9K·58.1K·2.5K 와 일치) · iON! 만 공개 표시 19.1K 환산.
# TikTok: webapp.user-detail statusCode 0 · statsV2.followerCount 정확값.
SIX = {
    "ふぇありーているず！": {
        "instagram": "https://www.instagram.com/idol_fairy_tales/", "ig": 70932,
        "tiktok": "https://www.tiktok.com/@idol_fairytales", "tt": 444684,
    },
    "のんふぃく！": {
        "instagram": "https://www.instagram.com/nonfic_official/", "ig": 58066,
        "tiktok": "https://www.tiktok.com/@nonfic_official", "tt": 121415,
    },
    "仮面女子": {
        "instagram": "https://www.instagram.com/kamenjoshi/", "ig": 55454,
        "tiktok": "https://www.tiktok.com/@kamenjoshi0219", "tt": 18790,
    },
    "BAD IVY": {
        "instagram": "https://www.instagram.com/badivyofficial/", "ig": 2473,
        "tiktok": "https://www.tiktok.com/@badivyofficial", "tt": 7724,  # 2027-01-02 싱크 실측 7728→7724
    },
    "iON!": {
        "instagram": "https://www.instagram.com/ion.idol/", "ig": 19100,
        "tiktok": "https://www.tiktok.com/@ion_idol_", "tt": 94649,
    },
    "スリジエ": {
        "instagram": "https://www.instagram.com/cerisier_rev/", "ig": 273817,
        "tiktok": "https://www.tiktok.com/@futureidolunit", "tt": 63,
    },
}
BOKUAO = "僕が見たかった青空"
BOKUAO_MEMBERS = ("岩本 理瑚", "金澤 亜美", "須永 心海", "青木 宙帆", "塩釜 菜那")
IVY_IG = "https://www.instagram.com/Ivy_tokyo_/"


class Top25SixTeamsSnsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        cls.teams_db = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        cls.mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
        cls.sns = json.loads((ROOT / "data" / "idol_sns_totals.json").read_text(encoding="utf-8"))
        cls.not_found = json.loads((ROOT / "data" / "sns_not_found.json").read_text(encoding="utf-8"))
        cls.pby = {p["name"]: p for p in cls.profiles["teams"]}
        cls.tby = {}
        for t in cls.teams_db["teams"]:
            cls.tby.setdefault(t["name"], t)
        cls.sby = {t["name"]: t for t in cls.sns["teams"]}

    # ---------------------------------------------------------------- 1) 링크
    def test_profile_links_for_six_teams(self):
        for name, exp in SIX.items():
            p = self.pby[name]
            links = p.get("links") or {}
            self.assertEqual(links.get("instagram"), exp["instagram"], name)
            self.assertEqual(links.get("tiktok"), exp["tiktok"], name)

    def test_team_db_links_mirror_profiles(self):
        for name, exp in SIX.items():
            row = self.tby[name]
            links = row.get("links") or {}
            self.assertEqual(links.get("instagram"), exp["instagram"], name)
            self.assertEqual(links.get("tiktok"), exp["tiktok"], name)

    def test_links_are_not_marked_dead(self):
        dead = set()
        for kind in ("instagram", "tiktok"):
            dead |= {u.rstrip("/").lower() for u in self.not_found["team"][kind]}
        for name, exp in SIX.items():
            self.assertNotIn(exp["instagram"].rstrip("/").lower(), dead, name)
            self.assertNotIn(exp["tiktok"].rstrip("/").lower(), dead, name)

    # ---------------------------------------------------------------- 2) SNS 합계 실측
    def test_sns_totals_values_for_six_teams(self):
        for name, exp in SIX.items():
            t = self.sby[name]
            self.assertEqual(t["instagram"], exp["ig"], name)
            self.assertEqual(t["tiktok"], exp["tt"], name)
            self.assertEqual(t["badge"], "X+YT+IG+TT", name)
            self.assertEqual(t["uncollected"], [], name)
            self.assertEqual(t["total"], t["x"] + t["youtube"] + t["instagram"] + t["tiktok"], name)
            self.assertEqual(t["platforms"], ["x", "youtube", "instagram", "tiktok"], name)

    def test_counts_reflect_four_ig_and_four_tiktok_additions(self):
        self.assertEqual(self.sns["counts"]["instagram"], 746)  # 649 + 솔로 복구 80
        self.assertEqual(self.sns["counts"]["tiktok"], 786)   # 696 + 솔로 복구 75
        self.assertEqual(self.sns["counts"]["teams"], 1616)   # 1555 + 솔로 복구 169
        self.assertEqual(self.sns["counts"]["soloRecovered"], 61)

    def test_never_fake_zero(self):
        for name in list(SIX) + [BOKUAO]:
            t = self.sby[name]
            for k in ("instagram", "tiktok"):
                self.assertIsInstance(t[k], int, (name, k))
                self.assertGreater(t[k], 0, (name, k))

    # ---------------------------------------------------------------- 3) 僕が見たかった青空 major
    def test_bokuao_profile_and_team_db_are_major(self):
        self.assertEqual(self.pby[BOKUAO].get("category"), "major")
        self.assertEqual(self.tby[BOKUAO].get("category"), "major")
        self.assertEqual(self.pby[BOKUAO].get("target_type"), "idol")

    def test_bokuao_ranking_tier_and_members_are_major(self):
        team = next(t for t in self.mf["teams"] if t["name"] == BOKUAO)
        self.assertEqual((team["tier"], team["category"]), ("major", "major"))
        members = [m for m in self.mf["members"] if m["team"] == BOKUAO]
        self.assertEqual(sorted(m["name"] for m in members), sorted(BOKUAO_MEMBERS))
        for m in members:
            self.assertEqual((m["tier"], m["category"]), ("major", "major"), m["name"])
        self.assertEqual(self.sby[BOKUAO]["tier"], "major")
        self.assertEqual(self.sby[BOKUAO]["category"], "major")

    def test_bokuao_major_is_protected_from_resync(self):
        # 자동 싱크(sync_idol_stay)와 랭킹 빌더(sync_member_followers) 둘 다 major 로 못박는다
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(NORM(BOKUAO)), "major")
        self.assertEqual(followers.tier_of(BOKUAO), "major")

    def test_tier_counts_after_major_fix(self):
        tc = self.mf["tierCounts"]
        self.assertEqual(tc["membersMajor"], sum(1 for m in self.mf["members"] if m["tier"] == "major"))
        self.assertEqual(tc["membersUnderground"], sum(1 for m in self.mf["members"] if m["tier"] == "underground"))
        self.assertEqual(tc["teamsMajor"], sum(1 for t in self.mf["teams"] if t["tier"] == "major"))
        self.assertEqual(tc["teamsUnderground"], sum(1 for t in self.mf["teams"] if t["tier"] == "underground"))
        self.assertEqual(tc, {"membersMajor": 559, "membersUnderground": 6744,
                              "teamsMajor": 59, "teamsUnderground": 1496})

    # ---------------------------------------------------------------- 4) IVY IG 오매칭 교정
    def test_ivy_instagram_mismatch_fixed(self):
        self.assertEqual(self.pby["IVY"]["links"].get("instagram"), IVY_IG)
        self.assertEqual(self.tby["IVY"]["links"].get("instagram"), IVY_IG)
        ivy = self.sby["IVY"]
        self.assertEqual(ivy["instagram"], 162)
        # BAD IVY 의 공식 IG 를 IVY 가 쓰지 않는다
        self.assertNotEqual(self.pby["IVY"]["links"].get("instagram"),
                            self.pby["BAD IVY"]["links"].get("instagram"))
        self.assertEqual(self.sby["BAD IVY"]["instagram"], 2473)


if __name__ == "__main__":
    unittest.main()
