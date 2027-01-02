"""2027-01-01 오사카 빈 프로필 50팀 보강(라운드29) 회귀 테스트.

- 신규 프로필 10팀(9 X 아바타 .webp + SnowDream 사진 빈칸) · 별칭 8건(RiiNA→彩月莉愛, chuLa 멤버 7명)
- 비아이돌 정정 22팀(artist 18 · character 4) → 분모 −22
- 금지 출처 0 · 초등학생 이하 신규 프로필 0 · missing_profiles 정합성
"""
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import sys  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402


def _norm(name):
    return idol._norm_name(str(name or ""))


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


NEW_PROFILES = {
    "にょロボてぃくす": {"photo": True, "base": "大阪"},
    "菖蒲ル子": {"photo": True, "base": None},
    "藤本あん": {"photo": True, "base": "大阪"},
    "大福あん": {"photo": True, "base": None},
    "KiMiNiAiTAi": {"photo": True, "base": "大阪"},
    "ちぇりーぱれっと": {"photo": True, "base": "大阪"},
    "テンゴクカルテ": {"photo": True, "base": None},
    "有村彩杏": {"photo": True, "base": "大阪"},
    "CHiYO": {"photo": True, "base": "大阪"},
    "SnowDream": {"photo": False, "base": None},
    "苺ねむ": {"photo": False, "base": "大阪"},
}
ARTIST = (
    "あかね", "たかりな", "蟹江敬子", "尾形春水", "LYL", "Eye(@_Eye_0_)", "川村玲奈",
    "橘めい", "涼泉桜花", "薬師寺李有", "仲町あられ", "宮永ののか", "峰月律", "藤都子", "千石ユノ",
    "ようよう", "Lisa", "環",
)
CHARACTER = ("DOLLCHESTRA", "みらくらぱーく！", "一家Dumb Rock!", "millsage")
ALIASES = {"RiiNA": "彩月莉愛"}
CHULA = ("飴色りんご", "紫藤らら", "陽咲みお", "明鏡みらの", "世野つばさ", "茉野ゆに", "白神れべる")


class Round29Osaka50Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")["teams"]
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.mp = _load("data/targets/missing_profiles.json")
        cls.pby = {_norm(p["name"]): p for p in cls.prof if p.get("name")}
        cls.tby = {_norm(t["name"]): t for t in cls.teams if t.get("name")}

    def test_profile_count_and_new_profiles(self):
        self.assertGreaterEqual(len(self.prof), 2623)  # 프로필 팀 수 하한(자동 증가만 허용)
        for name, exp in NEW_PROFILES.items():
            p = self.pby.get(_norm(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type", "idol"), "idol", name)
            self.assertTrue(p.get("bio") and p.get("bioJa") and p.get("evidence"), name)
            self.assertEqual(p.get("base"), exp["base"], name)
            if exp["photo"]:
                self.assertTrue(str(p.get("photo") or "").startswith("assets/teams/"), name)
                self.assertTrue((ROOT / p["photo"]).is_file(), name)
            else:
                self.assertNotIn("photo", p, name)

    def test_aliases(self):
        for a, canon in list(ALIASES.items()) + [(n, "chuLa") for n in CHULA]:
            self.assertEqual(self.tby[_norm(a)].get("aliasOf"), canon, a)
            self.assertIn(a, self.pby[_norm(canon)].get("aliases") or [], (a, canon))

    def test_non_idol_overrides(self):
        for name in ARTIST:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "artist", name)
            self.assertEqual(t.get("category"), "artist", name)
        for name in CHARACTER:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "character", name)
            self.assertIsNone(t.get("category"), name)

    def test_forbidden_sources_and_room_numbers(self):
        banned = ("idol-report.com", "liveidol.blog")
        room = re.compile(r"(?<![0-9A-Za-z,])(?:70[25]|80[235])(?![0-9A-Za-z])")
        for name in NEW_PROFILES:
            ev = self.pby[_norm(name)].get("evidence") or ""
            for b in banned:
                self.assertNotIn(b, ev, name)
            self.assertIsNone(room.search(ev), name)

    def test_missing_profiles_consistency(self):
        idol = [t for t in self.teams if t.get("target_type") == "idol"]
        covered = [t for t in idol if t.get("aliasOf") or _norm(t["name"]) in self.pby]
        self.assertEqual(self.mp["totalIdolTeams"], len(idol))
        self.assertEqual(self.mp["coveredIdolTeams"], len(covered))
        self.assertEqual(self.mp["coveragePct"], round(len(covered) / len(idol) * 100, 2))
        self.assertGreaterEqual(self.mp["coveragePct"], 92.3)


class Round29AmutaRookieTests(unittest.TestCase):
    """rookies.html 3번 카드(2027.2.11 大阪お披露目無銭公演 -黎明- @アメリカ村 DROP) = AMUTA 보강."""

    def test_amuta_rookie_card_profile(self):
        rk = _load("data/idol_rookies.json")
        ev = next(e for e in rk["events"] if e.get("id") == "auto-clubdrop-57326")
        self.assertEqual(ev.get("team"), "AMUTA")
        self.assertEqual(ev.get("teamKey"), "amuta")
        tp = ev.get("teamProfile") or {}
        self.assertEqual(tp.get("photo"), "assets/teams/amuta.webp")
        self.assertTrue((ROOT / tp["photo"]).is_file())
        self.assertEqual(tp.get("xUrl"), "https://x.com/amuta_ofc")
        self.assertTrue(tp.get("bioKo") and tp.get("bioJa"))
        ms = tp.get("members") or []
        self.assertEqual(len(ms), 7)
        for m in ms:
            self.assertTrue((ROOT / m["photo"]).is_file(), m)
            self.assertTrue(str(m.get("xUrl") or "").startswith("https://x.com/"), m)

    def test_amuta_member_photos_unique(self):
        import hashlib
        hs = []
        for i in range(1, 8):
            f = ROOT / ("assets/teams/amuta-m%d.webp" % i)
            self.assertTrue(f.is_file())
            hs.append(hashlib.sha256(f.read_bytes()).hexdigest())
        self.assertEqual(len(set(hs)), 7)


if __name__ == "__main__":
    unittest.main()
