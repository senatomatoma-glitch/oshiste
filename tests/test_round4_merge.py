"""오시스테 라운드4 스캔 병합(2026-12-29) 오프라인 검증.

- 별칭 승격 37건(다중 그룹 4건 포함) + ゆるっと革命団 멤버 5명 → 정본 aliases / 팀 행 aliasOf
- 명백 비아이돌 100팀 → target_type·category artist override, 보수 제외 16팀은 건드리지 않음
- 신규 4팀(ゆるっと革命団·藍色アステリズム·恋情アークライト·PRECODE) 프로필·사진·팀 행
- Bybe物語 멤버 4명 보강
"""
import datetime
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

NORM = idol._norm_name


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class Round4MergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = {NORM(p["name"]): p for p in _load("data/idol_team_profiles.json")["teams"]}
        cls.teams = {}
        for t in _load("data/idol_teams.json")["teams"]:
            cls.teams.setdefault(NORM(t["name"]), t)

    def test_alias_promotions_for_multi_group_items(self):
        pairs = [("小毬零", "ponderosa may bloom"), ("山岸奈津美", "虹色の飛行少女"),
                 ("一ノ瀬ひかり", "まいどあり！"), ("佐藤らら", "きゃらめるもんすたーず"),
                 ("乃咲菜那", "Jewel☆Garden"), ("和田輪", "demipogune"),
                 ("八田 晴", "ラプラス"), ("甘糖いちご", "純真アムレット")]
        for alias, canon in pairs:
            cp = self.profiles.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], canon)
            row = self.teams.get(NORM(alias))
            if row is not None:
                self.assertEqual(NORM(row.get("aliasOf") or ""), NORM(canon), alias)
                self.assertNotIn("photo", row)

    def test_yuru_member_aliases(self):
        cp = self.profiles[NORM("ゆるっと革命団")]
        for m in ("伊森ゆき", "黒乃りか", "天野なな", "永井ここ", "神崎らら"):
            self.assertIn(m, cp.get("aliases") or [])
            row = self.teams.get(NORM(m))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), "ゆるっと革命団", m)
        # 다중 그룹(小日向ゆめ·細谷要凪)은 보류 — 별칭으로 접지 않는다
        for m in ("小日向ゆめ", "細谷要凪"):
            self.assertNotIn(m, cp.get("aliases") or [])

    def test_non_idol_100_artist_overrides(self):
        names = ("真白ゆう", "MAHO", "久遠", "アルルカン", "HoneyHoney", "山根綺", "Eye",
                 "HIDE", "ANTHEM", "杏里", "三木眞一郎", "能登麻美子", "をとは", "前澤",
                 "29+dimensioN.", "Rorschach.inc", "佐倉絆", "桃白美沙", "比留川マイ")
        for n in names:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            t = self.teams.get(k)
            if t is not None:
                self.assertEqual(t.get("target_type"), "artist", n)
                self.assertEqual(t.get("category"), "artist", n)

    def test_non_idol_conservative_exclusions_kept_idol(self):
        # 2026-12-29 라운드5 스캔 재확인으로 artist 확정 4팀(人人オピトピア·イロムク·ハタガヤシロメ·センチネル)은
        #   비아이돌 22팀 분리에 포함됐다 — 나머지 12팀은 그대로 idol 유지.
        # 2026-12-29 라운드10 — Mio 는 ECLAT Vol.2 / BUZZ JAM 댄스 쇼케이스 출연 댄서로 확인돼 artist 로 확정(ROUND10_NON_IDOL_ARTIST).
        self.assertIn(NORM("Mio"), {NORM(x) for x in idol.ROUND10_NON_IDOL_ARTIST})
        # 2026-12-30 라운드12 — momoca 는 PiAまつり 출연 싱어송라이터(공식 사이트 '1人Aco'·TIGET 532926)로 확인돼 artist 확정(ROUND12_NON_IDOL_ARTIST).
        self.assertIn(NORM("momoca"), {NORM(x) for x in idol.ROUND12_NON_IDOL_ARTIST})
        # 2026-12-30 라운드13 — グラビティ(2017 도쿄 V-Rock 4인 @official_gravi · TuneCore 아티스트 215912)는 비주얼계 밴드로 확인돼 artist 확정(ROUND13_NON_IDOL_ARTIST).
        self.assertIn(NORM("グラビティ"), {NORM(x) for x in idol.ROUND13_NON_IDOL_ARTIST})
        # 2026-12-31 라운드28 — スウィーティ！는 오사카 싱어송라이터(X @sweetie_genki 200 '作詞作曲')로 확인돼 artist 확정(ROUND28SCAN_NON_IDOL_ARTIST).
        self.assertIn(NORM("スウィーティ！"), {NORM(x) for x in idol.ROUND28SCAN_NON_IDOL_ARTIST})
        for n in ("Aぇ! group", "まりなす", "アイデス", "Unity", "Jewel", "あまね",
                  "Shun", "北林楓"):
            k = NORM(n)
            self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            t = self.teams.get(k)
            if t is not None:
                self.assertEqual(t.get("target_type"), "idol", n)
        self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM("Aぇ! group")), "idol")
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(NORM("Aぇ! group")), "major")

    def test_no_artist_with_underground_badge(self):
        bad = [t["name"] for t in self.teams.values()
               if t.get("category") == "underground" and t.get("target_type") in ("artist", "character")]
        self.assertEqual(bad, [])

    def test_new_teams_profiles_photos_and_rows(self):
        # 2026-12-29 라운드5 멤버 정정: 藍色アステリズム 3→2(三森みな 2025-09-15 탈퇴),
        #   恋情アークライト 4→2(藍川さゆ 2026-11-07 卒業·兎乃みみ 2025-09-15 탈퇴).
        for n, n_members, has_photo in (("ゆるっと革命団", 8, True), ("藍色アステリズム", 2, True),
                                        ("恋情アークライト", 2, True), ("PRECODE", 3, False)):
            p = self.profiles.get(NORM(n))
            self.assertIsNotNone(p, n)
            self.assertEqual(len(p.get("members") or []), n_members, n)
            self.assertEqual(len(p.get("memberProfiles") or []), n_members, n)
            self.assertEqual(p.get("target_type"), "idol", n)
            t = self.teams.get(NORM(n))
            self.assertIsNotNone(t, n)
            self.assertEqual(t.get("target_type"), "idol", n)
            if has_photo:
                self.assertTrue(p.get("photo", "").startswith("assets/teams/"), n)
                self.assertEqual(p.get("photoSource"), "official_site_main", n)
                self.assertTrue(str(p.get("photoSourceUrl", "")).startswith("https://gravity.co.jp/"), n)
                self.assertTrue((ROOT / p["photo"]).is_file(), p["photo"])
            else:
                self.assertNotIn("photo", p, n)

    def test_profile_only_teams_survive_auto_sync(self):
        doc, index = idol.build_teams_doc([], idol.load_team_profiles(),
                                          datetime.datetime(2026, 12, 29, 12, 0, tzinfo=idol.JST))
        names = {t["name"] for t in doc["teams"]}
        for n in ("ゆるっと革命団", "藍色アステリズム", "恋情アークライト"):
            self.assertIn(n, names)
            self.assertEqual(index[NORM(n)]["eventCount"], 0)

    def test_bybe_members_enriched(self):
        p = self.profiles[NORM("Bybe物語")]
        self.assertEqual(p.get("members"), ["一ノ瀬莉里歌", "堀田怜愛", "桜羽紗矢", "結城仁湖"])
        mps = p.get("memberProfiles") or []
        self.assertEqual(len(mps), 4)
        self.assertEqual(sum(1 for m in mps if m.get("xUrl")), 3)
        t = self.teams.get(NORM("Bybe物語"))
        if t is not None:
            self.assertEqual(t.get("members"), p.get("members"))


if __name__ == "__main__":
    unittest.main()
