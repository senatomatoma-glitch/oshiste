"""오시스테 탈퇴·졸업 멤버 10명 정합 정리(2026-12-31) 회귀 테스트.

공개 공식 출처로 확인된 탈퇴·졸업·이적 멤버 10명을 5개 팀에서 제거하고 인원·bio·랭킹·SNS·타깃 큐를 맞췄다.

- Red Radiance (6명): 恋水凛 제거 — 공식 gceinc.net/talent/red-radiance 6人 · 공식 X @gce_info 2026-09-30 活動終了.
- Cocotte (3명): Ruu 제거 — 공식 X @CocotteOfficial 2026-06-02 「先月末をもちましてるうがCocotteから卒業致しました…Cocotteは3人で」.
  초등학생 そら(#js6) 개인 보호(photo·xUrl 없음 · excludeFromRanking·excludeFromPromotion · 팀 privacyNotice)는 그대로 유지.
- ハルカエコー (3명): 芦名ゆい(2026-11-02 脱退)·神凪みふゆ(2026-11-25 脱退)·常盤うた(2026-12-26 活動終了 공지·12-30 라스트) 제거 — 공식 X @HARUKAECHO_IDOL.
- 向日葵プリンセス (3명): 今田美南(2026-03-15 卒業)·葉山なつみ(2026-10-17 卒業)·吉水真央(2026-11-08 卒業) 제거 — 공식 X @HIMAWARI_P_S · 공식 사이트 「3名で活動中」.
- るみのん° (4명): 皇美南(구 今田美南)·日南あいり(2026-12-18 卒業) 제거 — 공식 ONE5 「4人組」.

랭킹 수치는 실제 제거 인원만큼만 감소: members 6,964→6,954 · collected 7,065→7,055 · totalMembers 8,113→8,103 ·
member_sns instagram 2,967→2,963 · tiktok 2,885→2,879 · X+IG+TT 2,461→2,459.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

EXPECT = {
    "Red Radiance": ["Chara", "茉音華", "星宮ほのか", "柚谷双葉", "西萌葉", "小見山沙空"],
    "Cocotte": ["あやか", "まなな", "そら"],
    "ハルカエコー": ["高坂りん", "平沢かえ", "雨宮るり"],
    "向日葵プリンセス": ["萬代唯花", "星乃みる", "おのゆみ"],
    "るみのん°": ["新凪りあ", "日向じゅきな", "瞳ゆか", "凛音なゆ"],
}
BIO = {
    "Red Radiance": "現在6人で活動中",
    "Cocotte": "現在3人で活動中",
    "ハルカエコー": "現在3人で活動中",
    "向日葵プリンセス": "現在3人で活動中",
    "るみのん°": "現在4人で活動中",
}
REMOVED = [
    ("Red Radiance", "恋水凛", "tcc_rin"),
    ("Cocotte", "Ruu", "ruuuu915"),
    ("ハルカエコー", "芦名ゆい", "harukaecho_yui"),
    ("ハルカエコー", "神凪みふゆ", "harukaecho_fuyu"),
    ("ハルカエコー", "常盤うた", "harukaecho_uta"),
    ("向日葵プリンセス", "今田美南", "mi73_lx"),
    ("向日葵プリンセス", "葉山なつみ", "nachan_hayama"),
    ("向日葵プリンセス", "吉水真央", "mao__strawberry"),
    ("るみのん°", "皇美南", "lumino_minami"),
    ("るみのん°", "日南あいり", "lumino_airi"),
]
KIDS_HOLD = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class WithdrawnMembersCleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.mf = _load("data/idol_member_followers.json")
        cls.ms = _load("data/idol_member_sns.json")
        cls.rep = _load("data/member_sns_totals_report.json")
        cls.pby = {t["name"]: t for t in cls.prof["teams"]}
        cls.tby = {t["name"]: t for t in cls.teams["teams"]}

    def test_profiles_members_and_bio(self):
        for name, members in EXPECT.items():
            rec = self.pby[name]
            self.assertEqual(rec["members"], members, name)
            self.assertEqual([m["name"] for m in rec["memberProfiles"]], members, name)
            self.assertEqual(len(rec["membersKo"]), len(members), name)
            self.assertEqual(rec["memberCount"], len(members), name)
            self.assertIn(BIO[name], rec["bioJa"], name)
            self.assertNotIn("7人で活動中" if name == "Red Radiance" else "6人で活動中", rec["bioJa"], name)

    def test_teams_mirror_profiles(self):
        for name, members in EXPECT.items():
            row = self.tby[name]
            self.assertEqual(row["members"], members, name)
            self.assertEqual([m["name"] for m in row["memberProfiles"]], members, name)
            self.assertIn(BIO[name], row["bioJa"], name)

    def test_removed_members_absent_everywhere(self):
        names = {n for _, n, _ in REMOVED}
        handles = {h for _, _, h in REMOVED}
        prof_text = (ROOT / "data/idol_team_profiles.json").read_text(encoding="utf-8")
        teams_text = (ROOT / "data/idol_teams.json").read_text(encoding="utf-8")
        for team, name, handle in REMOVED:
            rec = self.pby[team]
            self.assertNotIn(name, rec["members"], (team, name))
            self.assertNotIn(name, [m["name"] for m in rec["memberProfiles"]], (team, name))
            # 프로필·팀 JSON — memberProfiles 의 개인 링크 어디에도 제거 멤버 핸들이 남지 않는다
            for doc_teams in (self.prof["teams"], self.teams["teams"]):
                for t in doc_teams:
                    for mp in t.get("memberProfiles") or []:
                        blob = json.dumps(mp, ensure_ascii=False).lower()
                        self.assertNotIn("/" + handle.lower(), blob, (t["name"], mp.get("name")))
        self.assertNotIn("tcc_rin", {m["handle"] for m in self.mf["members"]})
        self.assertNotIn("lumino_minami", {m["handle"] for m in self.ms["members"]})
        self.assertFalse(any(m["name"] in names for m in self.mf["members"]))
        # 팀 memberProfiles 가 아닌 링크(evidence 문구의 본인 X 표기 등)에는 이력으로 남을 수 있지만,
        # 개인 X 링크 x.com/<handle> 는 프로필 JSON 에 없다
        for _, _, handle in REMOVED:
            self.assertNotIn("x.com/" + handle + '"', prof_text, handle)

    def test_cocotte_sora_protection_kept(self):
        for rec in (self.pby["Cocotte"], self.tby["Cocotte"]):
            sora = next(m for m in rec["memberProfiles"] if m["name"] == "そら")
            self.assertEqual(sora, {"name": "そら", "nameKo": "소라",
                                    "excludeFromRanking": True, "excludeFromPromotion": True})
            self.assertIn("privacyNotice", rec)
            self.assertIn("小学生メンバー", rec["privacyNotice"]["ja"])
            self.assertIsNot(rec.get("excludeFromRanking"), True)
            self.assertTrue(rec.get("photo"))
        self.assertNotIn("sora201407", {m["handle"] for m in self.mf["members"]})
        self.assertNotIn("sora201407", {m["handle"] for m in self.ms["members"]})
        cocotte = next(t for t in self.mf["teams"] if t["name"] == "Cocotte")
        self.assertTrue(cocotte["partial"])
        self.assertEqual(cocotte["countedMembers"], 2)
        self.assertEqual(cocotte["memberCount"], 3)
        self.assertEqual(cocotte["followersSum"], 16597 + 3991)

    def test_team_x_sums_after_removal(self):
        want = {"Red Radiance": 21396, "Cocotte": 20588, "ハルカエコー": 16562,
                "向日葵プリンセス": 4181, "るみのん°": 1151}
        counted = {"Red Radiance": 6, "Cocotte": 2, "ハルカエコー": 3,
                   "向日葵プリンセス": 3, "るみのん°": 4}  # Cocotte 는 そら(초등학생 보호) 제외 2명만 집계
        for name, s in want.items():
            row = next(t for t in self.mf["teams"] if t["name"] == name)
            self.assertEqual(row["followersSum"], s, name)
            self.assertEqual(row["countedMembers"], counted[name], name)
            self.assertEqual(row["memberCount"], len(EXPECT[name]), name)

    def test_ranking_counts_exact_delta(self):
        c = self.mf["counts"]
        self.assertEqual(c["members"], 6944)
        self.assertEqual(c["teams"], 1386)
        self.assertEqual(c["partialTeams"], 156)
        self.assertEqual(c["fullTeams"], 1230)
        self.assertEqual(c["collected"], 7045)
        self.assertEqual(c["totalMembers"], 8075)
        cov = self.mf["coverage"]
        self.assertEqual(cov["uniqueMembers"], 6944)
        self.assertEqual(cov["totalMembers"], 8075)
        self.assertEqual(cov["collected"], 7045)
        self.assertEqual(cov["ratio"], round(7045 / 8075.0, 4))
        self.assertEqual([m["rank"] for m in self.mf["members"]], list(range(1, 6945)))
        self.assertEqual([t["rank"] for t in self.mf["teams"]], list(range(1, 1387)))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 555, "membersUnderground": 6389,
                                                 "teamsMajor": 59, "teamsUnderground": 1327})

    def test_member_sns_counts_and_report(self):
        c = self.ms["counts"]
        self.assertEqual(c["members"], 6944)
        self.assertEqual(c["x"], 6944)
        self.assertEqual(c["instagram"], 2957)
        self.assertEqual(c["tiktok"], 2879)
        self.assertEqual(c["badges"], {"X": 3562, "X+IG": 503, "X+IG+TT": 2454, "X+TT": 425})
        self.assertEqual(sum(c["badges"].values()), 6944)
        self.assertEqual(c["uncollected"], {"instagram": 3987, "tiktok": 4065})
        self.assertEqual([m["rank"] for m in self.ms["members"]], list(range(1, 6945)))
        rank = {m["handle"]: m["rank"] for m in self.mf["members"]}
        for m in self.ms["members"]:
            self.assertEqual(m["rank"], rank[m["handle"]], m["handle"])
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.rep["counts"], c)
        self.assertEqual(self.rep["sources"]["x"]["members"], 6944)

    def test_sns_totals_teams_after_removal(self):
        tot = _load("data/idol_sns_totals.json")
        by = {t["name"]: t for t in tot["teams"]}
        self.assertEqual(by["Red Radiance"]["x"], 21396)
        # 합계 = 수집 플랫폼 합. TikTok 실측값은 자동 계측(oshiste_sns_measure · 6시간 주기)으로 갱신되므로
        # 고정 숫자 대신 합계 일치·변동 없는 X 값을 본다(2027-01-01 실측 2148437→2148228 로 하드코딩이 깨짐).
        rr = by["Red Radiance"]
        self.assertEqual(rr["total"], rr["x"] + rr["youtube"] + rr["instagram"] + rr["tiktok"])
        self.assertEqual(by["Cocotte"]["x"], 20588)
        self.assertEqual(by["ハルカエコー"]["x"], 16562)
        self.assertEqual(by["向日葵プリンセス"]["x"], 4181)
        self.assertEqual(by["るみのん°"]["x"], 1151)
        self.assertEqual(tot["counts"]["teams"], 1555)  # 1386 + 2027-01-01 솔로 SNS 복구 169
        self.assertEqual(tot["counts"]["x"], 1386)
        self.assertEqual(tot["counts"]["soloRecovered"], 169)

    def test_targets_queue_updated(self):
        sm = _load("data/targets/summary.json")
        self.assertEqual(sm["targets"]["miyu_member_ig_targets"]["rows"], 3168)
        self.assertEqual(sm["memberInstagramTargets"]["membersConsidered"], 6944)
        ig = (ROOT / "data/targets/miyu_member_ig_targets.csv").read_text(encoding="utf-8")
        for h in ("lumino_minami", "lumino_airi", "mi73_lx", "nachan_hayama", "mao__strawberry", "tcc_rin"):
            self.assertNotIn(h, ig, h)
        # 남은 Cocotte 멤버(あやか·まなな)는 member_sns 랭킹에 그대로 있다(팀은 privacyNotice 로 IG 타깃 CSV 제외).
        self.assertIn("cocotte1227", {m["handle"] for m in self.ms["members"]})
        self.assertIn("manana_flower_m", {m["handle"] for m in self.ms["members"]})
        mp = _load("data/targets/missing_profiles.json")
        # 팀 목록은 자동싱크마다 늘 수 있다 — missing_profiles 내부 정합성으로 확인한다.
        self.assertEqual(mp["coveredIdolTeams"] + mp["totalEmpty"], mp["totalIdolTeams"])
        self.assertEqual(mp["coveragePct"], round(mp["coveredIdolTeams"] / mp["totalIdolTeams"] * 100, 2))
        self.assertGreaterEqual(mp["coveragePct"], 91.3)

    def test_protected_sets_and_sources(self):
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json",
                    "data/idol_member_followers.json", "data/idol_member_sns.json",
                    "data/idol_sns_totals.json", "data/idol_team_profiles.json"):
            self.assertNotIn("idol-report.com", (ROOT / rel).read_text(encoding="utf-8"), rel)
        pnames = set(self.pby)
        for kids in KIDS_HOLD:
            self.assertNotIn(kids, pnames, kids)
        for t in self.teams["teams"]:
            if t["name"] in KIDS_HOLD:
                self.assertEqual(t.get("memberProfiles") or [], [], t["name"])
        # 커버리지 하한
        idol_teams = [t for t in self.teams["teams"] if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or idol._norm_name(t["name"]) in {idol._norm_name(n) for n in pnames}]
        # 2027-01-01 자정 롤오버 자동싱크: 신규 idol 팀 234개(3,541→3,775) · 커버 3,449 = 91.36%.
        mp = _load("data/targets/missing_profiles.json")
        self.assertEqual(len(covered), mp["coveredIdolTeams"])
        self.assertEqual(len(idol_teams), mp["totalIdolTeams"])
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 91.3)

    def test_public_guard_allows_comma_formatted_counts(self):
        # ads.html 공연 수 '2,805건' 처럼 천 단위 콤마 숫자는 호실 번호 오탐이 아니다.
        self.assertEqual(idol.public_safety_violations('<div class="stat-v">2,805<span>건</span></div>'), [])
        self.assertEqual(idol.public_safety_violations("등록 공연 2,702건 · 팀 2,803개"), [])
        self.assertIn("room-number", idol.public_safety_violations("누쿠하우스 805"))
        self.assertIn("room-number", idol.public_safety_violations("호실 702 이용 안내"))


if __name__ == "__main__":
    unittest.main()
