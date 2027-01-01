"""2027-01-01 도쿄 빈 팀 1차 배치(라운드31) 회귀 테스트.

- 멤버명 별칭 27건(7그룹: MixVeil·セツナソウ·いぎなり東北産·ATLEPY·Ma’Scar’Piece·ジエメイ·アイオケ)
- 비아이돌 정정 88팀(artist 87 · character 1) → 분모 −88
- 전원 blank(미커버) · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 · 분모 정직(규칙 25)
- 금지 출처(idol-report.com · liveidol.blog) 0 · 보호 3팀·Cocotte そら 무변경
- 아이돌 커버리지 92.51% → 95.47% (3,498/3,664) · 도쿄 90.91% → 94.53% (2,767/2,927)
"""
import json
import re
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
    "香久耶ゆね": "MixVeil",
    "成瀬ほの": "MixVeil",
    "島津凛々華": "MixVeil",
    "佐野麗奈": "MixVeil",
    "加藤玲菜": "MixVeil",
    "三好麗奈": "MixVeil",
    "涼掛凛": "MixVeil",
    "相楽栞里": "セツナソウ",
    "苑田笑奈": "セツナソウ",
    "結季れおな": "セツナソウ",
    "音羽ひより": "セツナソウ",
    "渋谷とあ": "セツナソウ",
    "橘花怜": "いぎなり東北産",
    "葉月結菜": "いぎなり東北産",
    "伊達花彩": "いぎなり東北産",
    "北美梨寧": "いぎなり東北産",
    "藤谷美海": "いぎなり東北産",
    "桜ひなの": "いぎなり東北産",
    "吉瀬真珠": "いぎなり東北産",
    "安杜羽加": "いぎなり東北産",
    "石山莉々奈": "ATLEPY",
    "那月仁美": "ATLEPY",
    "桜色ここ": "ATLEPY",
    "甘崎結依梨": "Ma’Scar’Piece",
    "咲間なぎ": "Ma’Scar’Piece",
    "黎鮫ワナ": "ジエメイ",
    "根本流風": "アイオケ",
}

ARTIST = (
    "古畑恵介", "矢野奨吾", "中島ヨシキ", "中田祐矢", "伊東健人", "伊瀬結陸",
    "児玉卓也", "千葉翔也", "増元拓也", "宮﨑雅也", "寺島惇太", "小松昌平",
    "小林大紀", "山谷祥生", "榎木淳弥", "比留間俊哉", "永塚拓馬", "永野由祐",
    "汐谷文康", "浦尾岳大", "深町寿成", "渡辺紘", "濱健人", "濱野大輝",
    "熊谷健太郎", "狩野翔", "白井悠介", "益山武明", "神原大地", "笠間淳",
    "菊池勇成", "野上翔", "駒田航", "高塚智人", "バレッタ裕", "七木奏音",
    "高瀬くるみ", "佐當友莉亜", "十味", "水野花梨", "上野未愛", "斎藤愛莉",
    "生田輝", "平田広明", "理名", "夕莉", "朱李", "近藤玲奈",
    "松岡美里", "漆山ゆうき", "宮白桃子", "藤城リエ", "未来みき", "松永あかね",
    "木戸衣吹", "逢来りん", "AIKATSU☆STARS!", "春咲暖", "白石晴香", "河野ひより",
    "風間万裕子", "紫月杏朱彩", "田中那実", "河内美里", "佐倉初", "鶴見萌",
    "安藤千伽奈", "西葉瑞希", "中﨑花音", "井上裕介(NON STYLE)", "岩田絵里奈", "中川紅葉",
    "UVERworld", "GENERATIONS from EXILE TRIBE", "三月のパンタシア", "アイナ・ジ・エンド", "春ねむり", "オワリカラ",
    "NoGoD", "五條真由美", "田中聖a.k.a.JOKER", "ROLLY", "ロボット頭", "葡萄畑バンド",
    "片岡あづさ", "片岡あづさ 他", "HACHI(RK Music)",
)

CHARACTER = (
    "アイドルマスターSideM",
)


class Round31TokyoBatch1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")["teams"]
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.mp = _load("data/targets/missing_profiles.json")
        cls.rank = _load("data/idol_member_followers.json")
        cls.pby = {_norm(p["name"]): p for p in cls.prof if p.get("name")}
        cls.tby = {_norm(t["name"]): t for t in cls.teams if t.get("name")}

    def test_aliases_member_names(self):
        for alias, canon in ALIASES.items():
            t = self.tby[_norm(alias)]
            self.assertEqual(t.get("aliasOf"), canon, alias)
            self.assertEqual(t.get("target_type"), "idol", alias)
            p = self.pby[_norm(canon)]
            self.assertIn(alias, p.get("aliases") or [], (alias, canon))
            self.assertIn(alias, [m.get("name") if isinstance(m, dict) else m for m in (p.get("members") or [])], (alias, canon))
            self.assertIn("2027-01-01 도쿄 빈 팀 1차 배치", p.get("evidence") or "", canon)

    def test_aliases_team_aliases_dict(self):
        for alias, canon in ALIASES.items():
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)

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
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(_norm(name)), "character", name)
            self.assertIsNone(idol.TEAM_CATEGORY_OVERRIDES.get(_norm(name)), name)

    def test_no_ranking_overlap(self):
        rank_teams = {_norm(t.get("name")) for t in self.rank.get("teams") or []}
        rank_members = {_norm(m.get("name")) for m in self.rank.get("members") or []}
        for name in list(ARTIST) + list(CHARACTER):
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
        self.assertGreaterEqual(self.mp["coveragePct"], 95.0)

    def test_artist_teams_have_no_photo(self):
        for name in ARTIST:
            t = self.tby[_norm(name)]
            self.assertNotIn("photo", t, name)


if __name__ == "__main__":
    unittest.main()
