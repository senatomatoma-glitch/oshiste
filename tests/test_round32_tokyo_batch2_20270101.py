# -*- coding: utf-8 -*-
"""2027-01-01 도쿄 빈 팀 2차 배치(라운드32) 회귀 테스트.

- 별칭 2건(팀명·멤버명 표기 변형): ヒトノユメ-Hitonoyume- → ヒトノユメ · ダイバーサバイバー日向なつみ → ダイバーサバイバー
- 비아이돌 정정 25팀(artist) → 분모 −25 (전원 blank · 랭킹 팀·멤버명 겹침 0 · 분모 정직 규칙 25)
- 보류: 葡萄畑 라인업 'むい'는 랭킹 멤버(きゅんﾀﾋに一生を!? @ne_mui_mui_)와 동명 → idol 유지 · 보호 3팀·Cocotte そら·오사카 보류 5팀 무변경
- 금지 출처(idol-report.com · liveidol.blog) 0 · artist 팀 사진 0
- 아이돌 커버리지 95.47%(3,497/3,663) → 96.18%(3,499/3,638) · 도쿄 94.53%(2,766/2,926) → 95.42%(2,768/2,901) · 빈 160 → 133
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402


def _norm(name):
    return idol._norm_name(str(name or ""))


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


ALIASES = {
    "ヒトノユメ-Hitonoyume-": "ヒトノユメ",
    "ダイバーサバイバー日向なつみ": "ダイバーサバイバー",
}

ARTIST = (
    "伊藤賢治", "ロマンシング サガ3", "Seventh Son", "The Art of Mankind", "The Oath of the Wolves",
    "VRAIN", "たけに変わりました。（主催者）", "ゆうかﾁｬﾝ", "コユキ", "ｷﾞｽｷﾞｽ", "つくし", "ねぎぽぽ",
    "かのんちゃん", "西嵜", "らこ", "我生", "音羽-otoha-", "LOCO", "Have a Nice Day!", "MAMA.",
    "呼魂ひかり", "望月琉叶", "御庭番", "響", "中西彩乃",
)

CHARACTER = ()

# 같은 라인업이지만 동명이인 가능성이 있어 보류한 이름(artist 아님·idol 유지)
HOLD_SAME_NAME = ("むい",)


class Round32TokyoBatch2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")["teams"]
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.mp = _load("data/targets/missing_profiles.json")
        cls.rank = _load("data/idol_member_followers.json")
        cls.pby = {_norm(p["name"]): p for p in cls.prof if p.get("name")}
        cls.tby = {_norm(t["name"]): t for t in cls.teams if t.get("name")}

    def test_aliases_team_names(self):
        for alias, canon in ALIASES.items():
            t = self.tby[_norm(alias)]
            self.assertEqual(t.get("aliasOf"), canon, alias)
            self.assertEqual(t.get("target_type"), "idol", alias)
            p = self.pby[_norm(canon)]
            self.assertIn(alias, p.get("aliases") or [], (alias, canon))
            self.assertIn("2027-01-01 도쿄 빈 팀 2차 배치", p.get("evidence") or "", canon)
            self.assertNotIn(_norm(alias), self.pby, alias)

    def test_aliases_team_aliases_dict(self):
        for alias, canon in ALIASES.items():
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)

    def test_alias_canon_members_intact(self):
        # ヒトノユメ 5명 · ダイバーサバイバー 陽向なつみ(4명) 정본 멤버는 그대로.
        self.assertEqual(self.pby[_norm("ヒトノユメ")].get("members"),
                         ["立花みか", "彗羅なごみ", "空音ふさ", "萌結こゆ", "鈴宮みり"])
        self.assertIn("陽向なつみ", self.pby[_norm("ダイバーサバイバー")].get("members") or [])

    def test_non_idol_overrides(self):
        for name in ARTIST:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "artist", name)
            self.assertEqual(t.get("category"), "artist", name)
            self.assertNotIn(_norm(name), self.pby, name)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(_norm(name)), "artist", name)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(_norm(name)), "artist", name)
        for name in CHARACTER:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "character", name)
            self.assertIsNone(t.get("category"), name)
            self.assertNotIn(_norm(name), self.pby, name)

    def test_hold_same_name_stays_idol(self):
        # むい — 葡萄畑(メイドバー) 라인업과 랭킹 멤버 きゅんﾀﾋに一生を!? 'むい'(@ne_mui_mui_)가 동명 → artist 정정 보류(분모 유지).
        for name in HOLD_SAME_NAME:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "idol", name)
            self.assertNotEqual(t.get("category"), "artist", name)
            self.assertIsNone(idol.TEAM_TARGET_OVERRIDES.get(_norm(name)), name)

    def test_no_ranking_overlap(self):
        rank_teams = {_norm(t.get("name")) for t in self.rank.get("teams") or []}
        rank_members = {_norm(m.get("name")) for m in self.rank.get("members") or []}
        for name in list(ARTIST) + list(CHARACTER) + list(ALIASES):
            self.assertNotIn(_norm(name), rank_teams, name)
            self.assertNotIn(_norm(name), rank_members, name)

    def test_forbidden_sources_absent(self):
        banned = ("idol-report.com", "liveidol.blog")
        for canon in set(ALIASES.values()):
            ev = self.pby[_norm(canon)].get("evidence") or ""
            for b in banned:
                self.assertNotIn(b, ev, canon)
        for name in list(ARTIST) + list(CHARACTER) + list(ALIASES):
            blob = json.dumps(self.tby.get(_norm(name)) or {}, ensure_ascii=False)
            for b in banned:
                self.assertNotIn(b, blob, name)

    def test_protected_teams_unchanged(self):
        self.assertEqual(self.mp["holdKidsCount"], 2)
        for kids in ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)"):
            self.assertNotIn(_norm(kids), self.pby, kids)
        for hold in ("Me:voyage", "みう", "みちゆ", "りのん", "カナちゃん🍑"):
            self.assertNotIn(_norm(hold), self.pby, hold)
            self.assertEqual(self.tby[_norm(hold)].get("target_type"), "idol", hold)
        cocotte = self.pby[_norm("Cocotte")]
        sora = next(m for m in cocotte.get("memberProfiles") or [] if m.get("name") == "そら")
        self.assertIs(sora.get("excludeFromRanking"), True)
        self.assertIs(sora.get("excludeFromPromotion"), True)
        self.assertNotIn("photo", sora)
        self.assertNotIn("xUrl", sora)

    def test_missing_profiles_consistency(self):
        idol_teams = [t for t in self.teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or _norm(t["name"]) in self.pby]
        self.assertEqual(self.mp["totalIdolTeams"], len(idol_teams))
        self.assertEqual(self.mp["coveredIdolTeams"], len(covered))
        self.assertEqual(self.mp["coveragePct"], round(len(covered) / len(idol_teams) * 100, 2))
        self.assertEqual(self.mp["coveredIdolTeams"] + self.mp["totalEmpty"], self.mp["totalIdolTeams"])
        self.assertGreaterEqual(self.mp["coveragePct"], 96.1)
        # 2027-01-01 도쿄 빈 팀 3차 배치로 빈 팀이 더 줄었다 — 2차 배치 시점(137) 이하 유지(회귀 방지).
        self.assertLessEqual(self.mp["totalEmpty"], 137)
        self.assertEqual(self.mp["holdKidsCount"], 2)

    def test_artist_teams_have_no_photo(self):
        for name in ARTIST:
            t = self.tby[_norm(name)]
            self.assertNotIn("photo", t, name)


if __name__ == "__main__":
    unittest.main()
