# -*- coding: utf-8 -*-
"""2027-01-01 도쿄 빈 팀 3차 배치(라운드33B) 회귀 테스트.

- 별칭 32건: BLUE PRINCIPAL（青山学院大学） 21명 · 狂愛 4명 · いとうあいか → アミューズLaLa♪ハッピーランド · KNIGHT of ROUND → ~ KNIGHT of ROUND'z ~ ·
  READYKIITY → READY KITTY · ハロプロ部from和娘。《なごむすめ》（和洋女子大学） → 和娘。《なごむすめ》（和洋女子大学） · 綾瀬さな → IDOLHOUSE · 晴翔 → 花と風 · JJ(Def Class) → Def Class
- 신규 프로필 43개(별칭 정본 6 + 직접 37) · 비아이돌 artist 6팀: Sleepless Endorphine·アモロゼシア·ガラクタ·高嶺百合·NICOLAS·pod'z
- 해결 75팀 = 별칭 32 + 직접 신규 37 + artist 6. 보호 3팀·Cocotte そら·오사카 보류 5팀·'むい' 보류 무변경.
- 금지 출처(idol-report.com · liveidol.blog) 0 · 프로필 bioJa 에 한글 0.
- 도쿄 95.59%(2,773/2,901) → 98.07%(2,841/2,897) · 전체 96.24%(3,504/3,641) → 98.21%(3,574/3,639) · 빈 128 → 56.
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


TAG = "2027-01-01 도쿄 빈 팀 3차 배치"

ALIASES = {
    "さえ": "BLUE PRINCIPAL（青山学院大学）",
    "すず": "BLUE PRINCIPAL（青山学院大学）",
    "なーたん": "BLUE PRINCIPAL（青山学院大学）",
    "のあん": "BLUE PRINCIPAL（青山学院大学）",
    "はるる": "BLUE PRINCIPAL（青山学院大学）",
    "ほのぴ": "BLUE PRINCIPAL（青山学院大学）",
    "まぁぴ": "BLUE PRINCIPAL（青山学院大学）",
    "もあち": "BLUE PRINCIPAL（青山学院大学）",
    "ゆうこ": "BLUE PRINCIPAL（青山学院大学）",
    "うい": "BLUE PRINCIPAL（青山学院大学）",
    "くるたん": "BLUE PRINCIPAL（青山学院大学）",
    "めぐ": "BLUE PRINCIPAL（青山学院大学）",
    "もしも": "BLUE PRINCIPAL（青山学院大学）",
    "るじゅ": "BLUE PRINCIPAL（青山学院大学）",
    "つき": "BLUE PRINCIPAL（青山学院大学）",
    "はなの": "BLUE PRINCIPAL（青山学院大学）",
    "みかん": "BLUE PRINCIPAL（青山学院大学）",
    "めろ": "BLUE PRINCIPAL（青山学院大学）",
    "るる": "BLUE PRINCIPAL（青山学院大学）",
    "ろん": "BLUE PRINCIPAL（青山学院大学）",
    "みりにゃ": "BLUE PRINCIPAL（青山学院大学）",
    "いと": "狂愛",
    "ユニ": "狂愛",
    "ルウ": "狂愛",
    "アオト": "狂愛",
    "いとうあいか": "アミューズLaLa♪ハッピーランド",
    "KNIGHT of ROUND": "~ KNIGHT of ROUND'z ~",
    "READYKIITY": "READY KITTY",
    "ハロプロ部from和娘。《なごむすめ》（和洋女子大学）": "和娘。《なごむすめ》（和洋女子大学）",
    "綾瀬さな": "IDOLHOUSE",
    "晴翔": "花と風",
    "JJ(Def Class)": "Def Class",
}

NEW_DIRECT = (
    "LNGSHOT", "U&pia", "Last Prince", "X8EE",
    "Lovlis", "Märmi", "Descris.", "LABOnes.",
    "SKY×RAINBOW", "きゅーとらぶれっしょん", "BxB", "白瀬乃愛",
    "ぴえんBRASH", "アズラ＝メレク", "反幸声明", "恋家桃音",
    "鈴音ひとみ", "うさぎみく", "Bluegreen", "熊井友理奈",
    "須藤茉麻", "木下綾菜", "由良朱合", "のいちご",
    "れべるあっぷ", "Regulus nova", "M&N", "LILIA.",
    "リリーシュガー", "日野七海(日色七海)", "ぽてと", "みこたん",
    "ネネ", "紗愛", "めろん", "THE BunnyUnites",
    "シン忍者クライシス",
)

NEW_CANON = (
    "BLUE PRINCIPAL（青山学院大学）", "狂愛", "和娘。《なごむすめ》（和洋女子大学）", "IDOLHOUSE", "花と風", "Def Class",
)

ARTIST = (
    "Sleepless Endorphine", "アモロゼシア", "ガラクタ", "高嶺百合",
    "NICOLAS", "pod'z",
)

# 랭킹 멤버(다른 팀)와 동명이지만 팀 별칭 행으로만 등록(랭킹 데이터 무변경) — 4명
RANK_NAME_COINCIDENCE = ("うい", "つき", "めろ", "いと")

RESOLVED = list(ALIASES) + list(NEW_DIRECT) + list(ARTIST)


class Round33BTokyoBatch3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")["teams"]
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.mp = _load("data/targets/missing_profiles.json")
        cls.rank = _load("data/idol_member_followers.json")
        cls.pby = {_norm(p["name"]): p for p in cls.prof if p.get("name")}
        cls.tby = {_norm(t["name"]): t for t in cls.teams if t.get("name")}

    def test_resolved_count(self):
        self.assertEqual(len(ALIASES), 32)
        self.assertEqual(len(NEW_DIRECT), 37)
        self.assertEqual(len(NEW_CANON), 6)
        self.assertEqual(len(ARTIST), 6)
        self.assertEqual(len(RESOLVED), 75)

    def test_aliases_team_names(self):
        for alias, canon in ALIASES.items():
            t = self.tby[_norm(alias)]
            self.assertEqual(t.get("aliasOf"), canon, alias)
            self.assertEqual(t.get("target_type"), "idol", alias)
            p = self.pby[_norm(canon)]
            self.assertIn(alias, p.get("aliases") or [], (alias, canon))
            self.assertIn(TAG, p.get("evidence") or "", canon)
            self.assertNotIn(_norm(alias), self.pby, alias)

    def test_aliases_team_aliases_dict(self):
        for alias, canon in ALIASES.items():
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)

    def test_blue_principal_members(self):
        p = self.pby[_norm("BLUE PRINCIPAL（青山学院大学）")]
        members = ["さえ", "すず", "なーたん", "のあん", "はるる", "ほのぴ", "まぁぴ", "もあち", "ゆうこ",
                   "うい", "くるたん", "めぐ", "もしも", "るじゅ", "つき", "はなの", "みかん", "めろ", "るる", "ろん", "みりにゃ"]
        for m in members:
            self.assertIn(m, p.get("aliases") or [], m)
        self.assertEqual(p.get("links", {}).get("x"), "https://x.com/BluePri_AGU")
        self.assertIn(_norm("BLUE PRINCIPAL 8期生"), self.pby)

    def test_kyoai_members(self):
        p = self.pby[_norm("狂愛")]
        for m in ("いと", "ユニ", "ルウ", "アオト"):
            self.assertIn(m, p.get("aliases") or [], m)

    def test_new_profiles_present(self):
        for name in list(NEW_DIRECT) + list(NEW_CANON):
            p = self.pby.get(_norm(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertIn(TAG, p.get("evidence") or "", name)
            self.assertEqual(p.get("base"), "千葉" if name == "Bluegreen" else "東京", name)

    def test_no_korean_in_bio_ja(self):
        for name in list(NEW_DIRECT) + list(NEW_CANON):
            p = self.pby[_norm(name)]
            self.assertFalse(idol.has_ko(p.get("bioJa") or ""), name)

    def test_artist_overrides(self):
        for name in ARTIST:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "artist", name)
            self.assertEqual(t.get("category"), "artist", name)
            self.assertNotIn(_norm(name), self.pby, name)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(_norm(name)), "artist", name)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(_norm(name)), "artist", name)
            self.assertNotIn("photo", t, name)

    def test_all_resolved_covered(self):
        for name in list(ALIASES) + list(NEW_DIRECT):
            row = self.tby.get(_norm(name))
            self.assertIsNotNone(row, name)
            self.assertTrue(row.get("aliasOf") or _norm(name) in self.pby, name)
        for name in ARTIST:
            self.assertEqual(self.tby[_norm(name)].get("target_type"), "artist", name)

    def test_ranking_data_untouched(self):
        self.assertEqual(idol.TEAM_ALIASES.get("うい"), "BLUE PRINCIPAL（青山学院大学）")
        self.assertEqual(idol.TEAM_ALIASES.get("いと"), "狂愛")
        rank_teams = {_norm(t.get("name")) for t in self.rank.get("teams") or []}
        for name in RESOLVED:
            if name == "うさぎみく":
                continue  # 2027-01-02 공식 X @usagimikuinfo 실측 1,126 → X 랭킹 편입
            if name == "由良朱合":
                continue  # 2027-01-03 숨은 대어 배치 — 공식 X @yura0312akari 실측 40,925 → X 랭킹 편입
            if name == "鈴音ひとみ":
                continue  # 2027-01-03 숨은 대어 배치2 — 공식 X @artisthitomi 실측 14,468 → X 랭킹 편입
            self.assertNotIn(_norm(name), rank_teams, name)

    def test_forbidden_sources_absent(self):
        banned = ("idol-report.com", "liveidol.blog")
        for name in list(NEW_DIRECT) + list(NEW_CANON) + list(ALIASES.values()):
            ev = self.pby[_norm(name)].get("evidence") or ""
            for b in banned:
                self.assertNotIn(b, ev, name)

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

    def test_hold_same_name_stays_idol(self):
        for name in ("むい",):
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "idol", name)
            self.assertNotIn(_norm(name), self.pby, name)

    def test_missing_profiles_consistency(self):
        idol_teams = [t for t in self.teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or _norm(t["name"]) in self.pby]
        self.assertEqual(self.mp["totalIdolTeams"], len(idol_teams))
        self.assertEqual(self.mp["coveredIdolTeams"], len(covered))
        self.assertEqual(self.mp["coveragePct"], round(len(covered) / len(idol_teams) * 100, 2))
        self.assertEqual(self.mp["coveredIdolTeams"] + self.mp["totalEmpty"], self.mp["totalIdolTeams"])
        # 2027-01-02 오전 자동싱크로 새 팀이 유입돼 97.67% 로 내려갔다(기존 프로필 공백은 해소 유지) — 하한만 조정.
        self.assertGreaterEqual(self.mp["coveragePct"], 97.5)
        self.assertEqual(self.mp["holdKidsCount"], 2)


if __name__ == "__main__":
    unittest.main()
