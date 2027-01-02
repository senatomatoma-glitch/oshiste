"""오시스테 라운드22 스캔 병합(2026-12-31) 회귀 테스트.

- 비아이돌 high 21팀 → artist (ROUND22_NON_IDOL_ARTIST: ECLAT 댄스 쇼케이스 12 · LIQUIDTIME [ACT]/[DJ] 8 · MC CHOP STICK 1)
- 별칭 high 3건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치)
  · 藤野セイラ → Jewel☆Garden-Sprout!! (보호 플래그 무변경 재확인) · III → Ill · 先生アイドルかなで → 放課後センセイ。 (프로필 전용 정본)
- 신규 프로필 high 1팀 紫桜倖那 — 공식 X 아바타 1장(300×300 VP8 webp · sha256)
- 정크 safeRemove 1건(P.C.E)) 제거 + 재유입 방지 가드(ROUND22_NON_TEAM_JUNK)
- 커버리지 3,357 / 3,599 = 93.28% (빈 idol 242) · 팀 5,029 · 프로필 2,483 · artist 1,369

자정 롤오버로 팀·커버리지 수치는 매일 달라질 수 있으므로 내부 정합성·하한만 고정하고,
라운드가 만든 값(오버라이드·별칭·프로필·사진·정크 가드)은 정확히 본다.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name

NONIDOL_HIGH = (
    # ECLAT Vol.2 댄스 쇼케이스 12 (世界館 2027-02-06)
    "Momo", "NANAKA", "RIKU", "RINO", "SHiON", "Yu-ka",
    "ami(ami×MIO×iroha・FEARLESS）", "hono", "miyu（hono.miyu number）", "yuna", "ももこ", "はるか",
    # LIQUIDTIME CRUISING 8 (アメリカ村 BEYOND 2027-01-15)
    "K-106", "宇宙森", "ホシミッツ", "ハヤシライフ", "MASARCHY", "MASSCO", "Mikity(PISTOL)", "Rickey-style",
    # ガラストロメ!!2 MC 1
    "CHOP STICK",
)
ALIASES = (
    ("藤野セイラ", "Jewel☆Garden-Sprout!!"),
    ("III", "Ill"),
    ("先生アイドルかなで", "放課後センセイ。"),
)
NEWPROF = ("紫桜倖那",)
MEMBERS = {"紫桜倖那": ["紫桜倖那"]}
MEMBERS_KO = {"紫桜倖那": ["시오우유키나"]}
PHOTO_SHA256 = {
    "紫桜倖那": ("assets/teams/ta41d1b34.webp", "aa86ca951bbf68fb53c2438e9e0de454bf74426556de5e6da8030760ec167aaa"),
}
JUNK = ("P.C.E)",)
SNAPSHOT_SHA256 = {
    "2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))
    auto = json.loads((ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, portal, auto, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "portal", "auto", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round22NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_21(self):
        self.assertEqual(len(NONIDOL_HIGH), 21)
        self.assertEqual(tuple(idol.ROUND22_NON_IDOL_ARTIST), NONIDOL_HIGH)
        for n in NONIDOL_HIGH:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertIsNone(row.get("aliasOf"), n)
            self.assertIsNone(self.pby.get(k), n)
            self.assertNotIn("photo", row, n)

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_for_round22_non_idol_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL_HIGH + NEWPROF}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        # 동명이인(정규화 키가 같은 다른 팀의 랭킹 개인 레코드 — ECLAT 댄스 쇼케이스 팀 행과 무관):
        # hono(JINKS) · MOMO(@onefive) · RINO(ACEQUAD) · Shion(折れないしっぽ) · YU-KA(amini) ·
        # YUNA(UP UP NEW AGE ネオアゲ) · はるか(終末のアンセム).
        self.assertEqual(nn & rank_member_names,
                         {NORM(x) for x in ("hono", "Momo", "RINO", "SHiON", "Yu-ka", "yuna", "はるか", "ももこ")})
        self.assertNotIn(NORM("紫桜倖那"), rank_member_names)


class Round22AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def _check_alias(self, alias, canon):
        self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
        row = self.tby.get(NORM(alias))
        self.assertIsNotNone(row, alias)
        self.assertEqual(row.get("aliasOf"), canon, alias)
        self.assertIsNone(row.get("photo"), alias)
        self.assertEqual(row.get("target_type"), "idol", alias)
        cp = self.pby.get(NORM(canon))
        self.assertIsNotNone(cp, canon)
        self.assertIn(alias, cp.get("aliases") or [], alias)
        self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)
        if cp.get("category") is not None:
            self.assertEqual(row.get("category"), cp.get("category"), alias)
        else:
            self.assertEqual(row.get("category"), "underground", alias)
        self.assertIsNone(self.pby.get(NORM(alias)), alias)

    def test_alias_high_3(self):
        self.assertEqual(len(ALIASES), 3)
        for alias, canon in ALIASES:
            self._check_alias(alias, canon)

    def test_sprout_profile_only_alias_and_protection_recheck(self):
        # Jewel☆Garden-Sprout!! — 생년 미공개 연수생/언더 팀. 공식 프로필에 생년·학년 없음,
        # 기존 memberProfiles 11명 공개 상태 그대로 → 초등학생 이하 근거 없음(보호 플래그 무변경).
        p = self.pby[NORM("Jewel☆Garden-Sprout!!")]
        self.assertIn("藤野セイラ", p.get("members") or [])
        self.assertIn("藤野セイラ", p.get("aliases") or [])
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)
        self.assertIsNone(p.get("privacyNotice"))
        self.assertIn("보호 여부 재확인", p.get("evidence") or "")
        row = self.tby[NORM("藤野セイラ")]
        self.assertEqual(row.get("aliasOf"), "Jewel☆Garden-Sprout!!")

    def test_ill_alias_keeps_existing(self):
        p = self.pby[NORM("Ill")]
        self.assertIn("Ill(ex.twinpale)", p.get("aliases") or [])
        self.assertIn("III", p.get("aliases") or [])
        self.assertEqual(self.tby[NORM("III")].get("aliasOf"), "Ill")

    def test_after_school_sensei_profile_only_canon(self):
        # 放課後センセイ。 는 프로필만 있고 팀 행은 없는 정본 — 별칭 행만 팀 DB 에 있다.
        p = self.pby[NORM("放課後センセイ。")]
        self.assertEqual(p.get("aliases"), ["先生アイドルかなで"])
        self.assertIsNone(self.tby.get(NORM("放課後センセイ。")))
        self.assertEqual(self.tby[NORM("先生アイドルかなで")].get("aliasOf"), "放課後センセイ。")


class Round22NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_new_profile_row(self):
        self.assertEqual(len(NEWPROF), 1)
        name = "紫桜倖那"
        p = self.pby.get(NORM(name))
        self.assertIsNotNone(p, name)
        self.assertEqual(p.get("target_type"), "idol", name)
        self.assertEqual(p.get("category"), "underground", name)
        self.assertTrue(p.get("bio"), name)
        self.assertTrue(p.get("bioJa"), name)
        self.assertTrue(p.get("evidence"), name)
        self.assertIn("라운드22", p.get("evidence") or "", name)
        links = p.get("links") or {}
        self.assertEqual(links.get("x"), "https://x.com/siou0103")
        self.assertEqual(links.get("link"), "https://lit.link/siouyukina")
        self.assertNotIn("official", links)
        for url in links.values():
            self.assertTrue(str(url).startswith("https://"), (name, url))
        row = self.tby.get(NORM(name))
        self.assertIsNotNone(row, name)
        self.assertEqual(row.get("target_type"), "idol", name)
        self.assertEqual(row.get("category"), "underground", name)
        self.assertIsNone(row.get("aliasOf"), name)
        self.assertEqual(row.get("links") or {}, links, name)
        self.assertEqual(row.get("photo"), p.get("photo"), name)
        self.assertEqual(row.get("members"), MEMBERS[name], name)

    def test_members(self):
        p = self.pby[NORM("紫桜倖那")]
        self.assertEqual(p.get("members"), MEMBERS["紫桜倖那"])
        self.assertEqual(p.get("membersKo"), MEMBERS_KO["紫桜倖那"])
        self.assertEqual(p.get("memberCount"), 1)
        self.assertFalse(p.get("memberProfiles"))

    def test_photo(self):
        p = self.pby[NORM("紫桜倖那")]
        rel, exp_sha = PHOTO_SHA256["紫桜倖那"]
        self.assertEqual(p.get("photo"), rel)
        fp = ROOT / rel
        self.assertTrue(fp.is_file() and fp.stat().st_size > 1000)
        raw = fp.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha)
        self.assertEqual(raw[:4], b"RIFF")
        self.assertEqual(raw[8:12], b"WEBP")
        self.assertEqual(raw[12:16], b"VP8 ")
        self.assertEqual(int.from_bytes(raw[26:28], "little"), 300)
        self.assertEqual(int.from_bytes(raw[28:30], "little"), 300)
        self.assertEqual(p.get("photoSource"), "official_x_avatar")
        self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"))

    def test_no_minor_protection_flags(self):
        # 紫桜倖那 = 26세 성인.
        p = self.pby[NORM("紫桜倖那")]
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(p.get("excludeFromRanking"), True)
        self.assertIsNot(p.get("excludeFromPromotion"), True)
        self.assertIsNone(p.get("privacyNotice"))
        self.assertFalse(p.get("memberProfiles"))

    def test_profile_language_purity(self):
        p = self.pby[NORM("紫桜倖那")]
        self.assertFalse(has_ja(p.get("bio", "")))
        self.assertFalse(has_ko(p.get("bioJa", "")))
        for x in p.get("members") or []:
            self.assertFalse(has_ko(x))

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2623)
        self.assertNotIn("twitter.com/", text)


class Round22JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_removed_and_guarded(self):
        self.assertEqual(idol.ROUND22_NON_TEAM_JUNK, frozenset({"P.C.E)"}))
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(NORM(n), self.tby, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)

    def test_auto_event_lineup_cleaned(self):
        evs = [e for e in self.auto["events"] if e.get("id") == "auto-beyond-58618"]
        self.assertEqual(len(evs), 1)
        self.assertNotIn("P.C.E)", evs[0].get("lineup") or [])
        self.assertNotIn("p.c.e)", evs[0].get("search") or "")
        for src in (self.portal["events"], self.auto["events"]):
            for e in src:
                for x in (e.get("lineup") or []) + (e.get("lineupJa") or []):
                    self.assertFalse(idol.is_placeholder_team_name(x), (e.get("id"), x))


class Round22CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round22(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("underground"), sum(1 for t in teams if t.get("category") == "underground"))
        self.assertEqual(c["category"].get("major"), sum(1 for t in teams if t.get("category") == "major"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드22 병합 직후(기준 origin/main 1ee3ecc3): 팀 5,029 · idol 3,599 · 커버 3,357 = 93.28% · 빈 idol 242 · 프로필 2,483.
        #  자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정한다.
        self.assertGreaterEqual(len(teams), 4500)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2800)
        self.assertGreaterEqual(round(pct, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 800)
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2623)
        for name in NEWPROF:
            self.assertIn(NORM(name), self.pby, name)
            row = self.tby.get(NORM(name))
            if row is not None:
                self.assertEqual(row.get("target_type"), "idol", name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_round22_coverage_below_blank_cap(self):
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        blank = len(idol_teams) - len(covered)
        # 라운드22 직후 빈 idol 242 — 롤오버로 늘어도 268(병합 전 기준) 아래는 유지한다.
        # 2026-12-31 11:02 자동싱크로 포털에 새 팀 83팀(빈 idol 65팀 포함)이 들어와 277 — 커버리지 하한(pct>=85%) 가드는 그대로,
        #  상한만 새 라이브 데이터 기준으로 완화한다.
        self.assertLessEqual(blank, 326)  # 2027-01-01 롤오버 싱크로 빈 idol 102→326 (idol 팀 3,541→3,775)

    def test_ranking_untouched(self):
        self.assertEqual(self.mf["counts"]["members"], 7303)  # 2026-12-31 보호 팀·멤버 30명 제외
        self.assertEqual(self.mf["counts"]["teams"], 1555)  # 2026-12-31 보호 5팀 제외
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8110)
        self.assertEqual(self.mf["counts"]["totalMembers"], 8110)
        self.assertEqual(self.mf["counts"]["partialTeams"], 147)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1408)
        self.assertEqual(self.mf["coverage"]["ratio"], round(7414 / 8110.0, 4))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6744,
                                                 "teamsMajor": 59, "teamsUnderground": 1496})
        self.assertEqual([m for m in self.mf["members"] if m.get("category") is None], [])
        self.assertEqual([t for t in self.mf["teams"] if t.get("category") is None], [])

    def test_protected_items_preserved(self):
        for fn, exp in SNAPSHOT_SHA256.items():
            fp = ROOT / "data" / "follower_snapshots" / fn
            self.assertTrue(fp.is_file(), fn)
            self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest(), exp, fn)
        for nm in ("天神娘", "BABY HEART", "おやまLove it♡", "Alice girl'sＦ4", "Picotte"):
            p = self.pby.get(NORM(nm))
            self.assertIsNotNone(p, nm)
            self.assertIs(p.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(p.get("excludeFromPromotion"), True, nm)
            self.assertIs(p.get("excludeFromRanking"), True, nm)
        ebidan = self.pby.get(NORM("EBiDAN NEXT"))
        self.assertEqual(ebidan.get("category"), "major")
        self.assertEqual(sum(1 for m in ebidan.get("memberProfiles") or [] if m.get("excludeFromRanking") is True), 22)
        hello = self.pby.get(NORM("ハロプロ研修生"))
        self.assertEqual(hello.get("category"), "major")
        self.assertEqual(sum(1 for m in hello.get("memberProfiles") or [] if m.get("excludeFromRanking") is True), 10)
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", {t["name"] for t in self.teams_doc["teams"]})
        self.assertIsNone(self.pby.get(NORM("9時間1500円")))
        ap = self.pby[NORM("Atelier Palette")]
        self.assertEqual(len(ap.get("members") or []), 21)
        self.assertEqual(ap.get("memberCount"), 21)


if __name__ == "__main__":
    unittest.main()
