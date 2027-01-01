"""오시스테 라운드21 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 49팀 → artist (ROUND21_NON_IDOL_ARTIST: 신규 blank 44 + 잔여 blank 5)
- 별칭 high 14건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치)
  · TOKYOPINK 8 (ZOCX·MAPA·THE PINK MINDS·絶対少女[반각 가나 NFKC]) · ENGimon 멤버 5 · Catharsis → Catharsis〜カタルシス〜
  · ENGimon 프로필 빈 members → 공식 6명 보강
- 신규 프로필 high 6팀(HOLIDAYS · JAM HEADS · AMLS · 花咲花奈 · ツキ×ツキ · 水玉ストライプ) — 공식 X 아바타 6장(300×300 VP8 webp · sha256)
- 정크 safeRemove 2건(1 · 2Diary) 제거 + 재유입 방지 가드(ROUND21_NON_TEAM_JUNK)
- 커버리지 3,451 / 3,741 = 92.25% (빈 idol 290) · 팀 5,188 · 프로필 2,482 · artist 1,534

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
    "中島一博", "古幡亮", "富田麻帆", "山川ありそ", "廣瀬智紀", "福圓美里",
    "蒼生みなみ", "鈴木祐大", "関谷真由", "鮎川太陽", "一瀬晴来", "田口司",
    "三枝聖", "井川直紀", "佐藤梨菜", "八城怜之祐", "加藤さや花", "土山哲朗",
    "新井舞衣", "片山健", "窪田裕仁郎", "竹田直央", "船津祐太", "荒井日昇",
    "藤澤知香", "藤白結子", "伊地華鈴(幸橋鈴和)", "斉藤まなか", "新田柚花", "河上英里子",
    "花沢詩織", "野村友也", "逢咲日彩", "ガクテンソク", "ザ・パンチ", "そらまふうらさか",
    "吉田拓郎", "上原ひろみ", "C-GATE", "MIRRORS", "View From The Soyuz", "おしりふりふりバンド",
    "陽音アリア", "藤本あかり", "蝋燭", "轍", "月宮うさぎ", "長澤明日香",
    "山末あつみ",
)
ALIASES = (
    ("荼緒あいみ", "ZOCX"),
    ("紫凰ゆすら", "MAPA"),
    ("宇城茉世", "MAPA"),
    ("北川すず奈", "THE PINK MINDS"),
    ("近江環", "THE PINK MINDS"),
    ("苺ﾕﾙ", "絶対少女"),
    ("杏守ｺｺｱ", "絶対少女"),
    ("透泡ｳﾀ", "絶対少女"),
    ("田中涼大", "ENGimon"),
    ("木村昂太", "ENGimon"),
    ("小林裕馬", "ENGimon"),
    ("林出有史", "ENGimon"),
    ("高橋翔吾", "ENGimon"),
    ("Catharsis", "Catharsis〜カタルシス〜"),
)
NEWPROF = ("HOLIDAYS", "JAM HEADS", "AMLS", "花咲花奈", "ツキ×ツキ", "水玉ストライプ")
PHOTO_NAMES = NEWPROF
X_LINK_NAMES = NEWPROF
OFFICIAL_NAMES = ("HOLIDAYS", "JAM HEADS", "花咲花奈", "水玉ストライプ")
MEMBERS = {
    "HOLIDAYS": ["美琴", "苺宮える", "恋桜みるく", "七星せいら"],
    "JAM HEADS": ["WAN", "GAI", "SANI", "HAL", "J-Kid", "RUKA"],
    "AMLS": ["水緒みみ"],
    "花咲花奈": ["花咲花奈"],
    "ツキ×ツキ": ["卯月ひなみ", "月雲さくら"],
    "水玉ストライプ": ["ばんち。", "なすだちか"],
}
ENGIMON_MEMBERS = ["木村昂太", "林出有史", "濱崎勘良", "小林裕馬", "高橋翔吾", "田中涼大"]
JUNK = ("1", "2Diary")
# 저장 webp 의 sha256 (다운로드 원본 jpg HTTP 200 · 원본 sha256 은 merge_report_round21.json 에 기록).
PHOTO_SHA256 = {
    "HOLIDAYS": ("assets/teams/holidays.webp", "e5201f1604189680006af7d1935efe9dc3b11fa6c01d08b1096f4aa166ddc2a8"),
    "JAM HEADS": ("assets/teams/jamheads.webp", "736f8dee3f104f367dbfb7128d057a254633ad87087050b89e4274d40c3ce6d9"),
    "AMLS": ("assets/teams/amls.webp", "3f05fcf344c243b6ba6b0d480f23887e632417db3333636010c22f41e3f98863"),
    "花咲花奈": ("assets/teams/tdba3a815.webp", "e0faab06e852a979413001ef694ffc05a693590169cd4accca9140212b5d0321"),
    "ツキ×ツキ": ("assets/teams/t94814ab8.webp", "4b67258da29b53a63af97e4b633e1b3ba987fc360da2e66e5f1e773d2d1d051e"),
    "水玉ストライプ": ("assets/teams/t4ca66e06.webp", "afee183fe05756c8e489d7dc9c51d4b64712c6c5b1723fd32dce6353046f9ab6"),
}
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


class Round21NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_49(self):
        self.assertEqual(len(NONIDOL_HIGH), 49)
        self.assertEqual(tuple(idol.ROUND21_NON_IDOL_ARTIST), NONIDOL_HIGH)
        for n in NONIDOL_HIGH:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(おしりふりふりバンド 등)은 팀 행이 빠질 수 있다 — 오버라이드 정의는 그대로 확인.
                self.assertIsNone(self.pby.get(k), n)
                continue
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

    def test_no_ranking_overlap_for_round21_non_idol_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL_HIGH + NEWPROF}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        # 花咲花奈 는 Le Siana 멤버(랭킹 개인 레코드)이자 솔로 명의(신규 프로필) — 랭킹 개인명 겹침만 허용.
        self.assertEqual(nn & rank_member_names, {NORM("花咲花奈")})


class Round21AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def _check_alias(self, alias, canon):
        self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
        cp = self.pby.get(NORM(canon))
        self.assertIsNotNone(cp, canon)
        self.assertIn(alias, cp.get("aliases") or [], alias)
        self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)
        self.assertIsNone(self.pby.get(NORM(alias)), alias)
        row = self.tby.get(NORM(alias))
        if row is None:
            # 2026-12-31 자정 롤오버로 12/30 단발 공연 별칭 행(田中涼大 등)은 팀 행이 빠질 수 있다 — 별칭 정의·정본 프로필은 그대로 확인.
            return
        self.assertEqual(row.get("aliasOf"), canon, alias)
        self.assertIsNone(row.get("photo"), alias)
        self.assertEqual(row.get("target_type"), "idol", alias)
        if cp.get("category") is not None:
            self.assertEqual(row.get("category"), cp.get("category"), alias)
        else:
            # 정본 프로필에 category 가 없는 경우(Catharsis〜カタルシス〜)는 포털 기본값 underground.
            self.assertEqual(row.get("category"), "underground", alias)

    def test_alias_high_14(self):
        self.assertEqual(len(ALIASES), 14)
        for alias, canon in ALIASES:
            self._check_alias(alias, canon)

    def test_halfwidth_kana_alias_nfkc(self):
        # 반각 가나 별칭 3건 — NFKC 정규화 키로 프로필 members(전각)와 같은 팀이 된다.
        self.assertEqual(NORM("苺ﾕﾙ"), NORM("苺ユル"))
        self.assertEqual(NORM("杏守ｺｺｱ"), NORM("杏守ココア"))
        self.assertEqual(NORM("透泡ｳﾀ"), NORM("透泡ウタ"))
        p = self.pby[NORM("絶対少女")]
        for m in ("苺ユル", "杏守ココア", "透泡ウタ"):
            self.assertIn(m, p.get("members") or [], m)
        for half, canon in (("苺ﾕﾙ", "絶対少女"), ("杏守ｺｺｱ", "絶対少女"), ("透泡ｳﾀ", "絶対少女")):
            self.assertEqual(self.tby[NORM(half)].get("aliasOf"), canon, half)

    def test_engimon_members_backfilled(self):
        p = self.pby[NORM("ENGimon")]
        self.assertEqual(p.get("members"), ENGIMON_MEMBERS)
        self.assertEqual(p.get("memberCount"), 6)
        self.assertEqual(len(p.get("membersKo") or []), 6)
        for half in ("田中涼大", "木村昂太", "小林裕馬", "林出有史", "高橋翔吾"):
            self.assertIn(half, p.get("aliases") or [])
        row = self.tby[NORM("ENGimon")]
        self.assertEqual(row.get("members"), ENGIMON_MEMBERS)
        self.assertEqual(row.get("aliases"), ["田中涼大", "木村昂太", "小林裕馬", "林出有史", "高橋翔吾"])

    def test_catharsis_canon_profile_keeps_evidence(self):
        p = self.pby[NORM("Catharsis〜カタルシス〜")]
        self.assertIn("Catharsis", p.get("aliases") or [])
        self.assertEqual(self.tby[NORM("Catharsis")].get("aliasOf"), "Catharsis〜カタルシス〜")


class Round21NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_6_profiles_rows(self):
        self.assertEqual(len(NEWPROF), 6)
        self.assertEqual(len(set(NORM(n) for n in NEWPROF)), 6)
        self.assertEqual(set(X_LINK_NAMES), set(NEWPROF))
        self.assertEqual(len(OFFICIAL_NAMES), 4)
        self.assertEqual(set(PHOTO_NAMES), set(NEWPROF))
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertIn("라운드21", p.get("evidence") or "", name)
            links = p.get("links") or {}
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            self.assertTrue(links.get("x", "").startswith("https://x.com/"), name)
            if name in OFFICIAL_NAMES:
                self.assertTrue(str(links.get("official", "")).startswith("https://"), name)
            else:
                self.assertNotIn("official", links, name)
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(ツキ×ツキ 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertEqual(row.get("links") or {}, links, name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            self.assertEqual(row.get("members"), MEMBERS[name], name)

    def test_members(self):
        for name, members in MEMBERS.items():
            p = self.pby[NORM(name)]
            self.assertEqual(p.get("members"), members, name)
            self.assertEqual(p.get("memberCount"), len(members), name)
            self.assertEqual(len(p.get("membersKo") or []), len(members), name)
            self.assertFalse(p.get("memberProfiles"), name)

    def test_photos_6(self):
        photos = []
        for name in PHOTO_NAMES:
            p = self.pby[NORM(name)]
            rel, exp_sha = PHOTO_SHA256[name]
            self.assertEqual(p.get("photo"), rel, name)
            fp = ROOT / rel
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            raw = fp.read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha, name)
            self.assertEqual(raw[:4], b"RIFF", name)
            self.assertEqual(raw[8:12], b"WEBP", name)
            self.assertEqual(raw[12:16], b"VP8 ", name)
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, name)
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, name)
            photos.append(rel)
            self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
            self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), name)
        self.assertEqual(len(set(photos)), 6)

    def test_no_minor_protection_flags_on_other_new_teams(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(p.get("excludeFromRanking"), True, name)
            self.assertIsNot(p.get("excludeFromPromotion"), True, name)
            self.assertIsNone(p.get("privacyNotice"), name)
            self.assertFalse(p.get("memberProfiles"), name)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), (name, x))

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2599)
        self.assertNotIn("twitter.com/", text)


class Round21JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_removed_and_guarded(self):
        self.assertEqual(idol.ROUND21_NON_TEAM_JUNK, frozenset({"1", "2Diary"}))
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(NORM(n), self.tby, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)

    def test_portal_event_lineup_cleaned(self):
        evs = [e for e in self.portal["events"] if e.get("id") == "portal-live-f27dba5834"]
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0].get("lineup"), ["SAI²Rium"])
        for src in (self.portal["events"], self.auto["events"]):
            for e in src:
                for x in (e.get("lineup") or []) + (e.get("lineupJa") or []):
                    self.assertFalse(idol.is_placeholder_team_name(x), (e.get("id"), x))


class Round21CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round21(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드21 병합 뒤(기준 origin/main aa6c52b4): 팀 5,188 · idol 3,741 · 커버 3,451 = 92.25% · 빈 idol 290 · 프로필 2,482.
        #  자동 수집에 따라 매일 달라지는 팀·커버리지 수치는 하한·상한만 고정하고, 라운드가 만든 값은 정확히 본다.
        self.assertGreaterEqual(len(teams), 4500)  # (자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정 — 2026-12-31)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2800)
        self.assertGreaterEqual(round(pct, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 800)
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("underground"), sum(1 for t in teams if t.get("category") == "underground"))
        self.assertEqual(c["category"].get("major"), sum(1 for t in teams if t.get("category") == "major"))
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)
        for name in NEWPROF:
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(ツキ×ツキ 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_exact_coverage_round21(self):
        # 2026-12-31 자정 롤오버로 팀·커버리지 수치는 매일 달라진다 — 정확한 값 대신 내부 정합성과 하한만 고정한다.
        # (라운드21 병합 직후엔 3,451 / 3,741 = 92.25% · 팀 5,188 이었다.)
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        self.assertEqual(self.teams_doc["counts"]["target_type"].get("idol", 0), len(idol_teams))
        self.assertEqual(self.teams_doc["counts"]["teams"], len(teams))
        self.assertGreaterEqual(len(teams), 4500)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2800)
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 800)

    def test_ranking_untouched(self):
        self.assertEqual(self.mf["counts"]["members"], 7211)
        self.assertEqual(self.mf["counts"]["teams"], 1534)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8075)
        self.assertEqual(self.mf["counts"]["totalMembers"], 8075)
        self.assertEqual(self.mf["counts"]["partialTeams"], 157)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1377)
        self.assertEqual(self.mf["coverage"]["ratio"], round(7323 / 8075.0, 4))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6652,
                                                 "teamsMajor": 59, "teamsUnderground": 1475})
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
            row = self.tby.get(NORM(nm))
            if row is not None:
                self.assertIs(row.get("hidePhotosAndMemberX"), True, nm)
                self.assertIs(row.get("excludeFromPromotion"), True, nm)
        ebidan = self.pby.get(NORM("EBiDAN NEXT"))
        self.assertEqual(ebidan.get("category"), "major")
        self.assertIsNot(ebidan.get("excludeFromRanking"), True)
        self.assertEqual(sum(1 for m in ebidan.get("memberProfiles") or [] if m.get("excludeFromRanking") is True), 22)
        hello = self.pby.get(NORM("ハロプロ研修生"))
        self.assertEqual(hello.get("category"), "major")
        self.assertIsNot(hello.get("excludeFromRanking"), True)
        self.assertEqual(sum(1 for m in hello.get("memberProfiles") or [] if m.get("excludeFromRanking") is True), 10)
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", {t["name"] for t in self.teams_doc["teams"]})
        self.assertIsNone(self.pby.get(NORM("9時間1500円")))
        ap = self.pby[NORM("Atelier Palette")]
        self.assertEqual(len(ap.get("members") or []), 21)
        self.assertEqual(ap.get("memberCount"), 21)


if __name__ == "__main__":
    unittest.main()
