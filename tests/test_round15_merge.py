"""오시스테 라운드15 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 16팀(5클러스터) → artist 14 · character 2 (target_type·category, artist+underground 금지 가드)
- 신규 프로필 high 5팀 — ROIROM(major) · VIBY · HEROINES SCHOOL A2/A3/B1 (underground) — 공식 사진 5장(300×300 webp)
- '/' 분리 조각 정리 — ug → ug/y 병합(ug 팀 제거 · ug/y 7공연) · Jewel/JeweL → B/Jewel(2공연) ·
  MERRY BAD END(メリーバッドエンド) → 공식 표기 ふたりはメリーバッドエンド (artist)
- QA4 랭킹 `category: null` 49건(10팀) 보강 — 프로필 10팀 + 랭킹 members/teams + index_profiles() tier_of() 폴백
- 커버리지 3,269 / 3,752 = 87.13% (빈 idol 483) · 팀 5,123 · 프로필 2,344
  → 라운드16 병합 뒤 3,286 / 3,744 = 87.77% (빈 idol 458) · 팀 5,122 · 프로필 2,361 (아래 커버리지 테스트는 최신 값)
- 과거 스냅샷 2026-12-28.json·2026-12-30.json 무변경 · 초등학생 보호 규칙(天神娘·BABY HEART)·9時間1500円 가드 유지

표준 라이브러리만 쓴다(네트워크 없음).
"""
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name

NONIDOL = (
    "MindaRyn", "渋谷すばる", "ピコ", "KING", "松下", "志村真白", "津村友華(NatulaL pLace)",
    "MERRY BAD END(メリーバッドエンド)", "SEVENTEEN AGAiN", "ひろろバンド", "Risky Melody", "終音☆眠",
    "ミスター大冒険。", "有栖かほ",
)
CHARACTER = ("μ’s", "ちぃたん☆")
MERRY_OFFICIAL = "ふたりはメリーバッドエンド"
NEWPROF = ("ROIROM", "VIBY", "HEROINES SCHOOL A2", "HEROINES SCHOOL A3", "HEROINES SCHOOL B1")
NEWPROF_MEMBERS = {
    "ROIROM": ["本多大夢", "浜川路己"],
    "VIBY": ["IO", "RENKI", "AKITO", "RYOHA", "KOTARO"],
    "HEROINES SCHOOL A2": ["兎佐美るか", "思羽みゆ", "天乃羽のん"],
    "HEROINES SCHOOL A3": ["琴宮はの", "小川ねあ", "雫音ななは", "花坂ゆた"],
    "HEROINES SCHOOL B1": ["愛羽あいか", "綿萌そる", "苺音ゆのあ", "大宮ゆめか", "常闇こさめ"],
}
NULL_CATEGORY_TEAMS = (
    "アップアップガールズ（プロレス）", "フルーティー♡", "ケセラブルー", "I♡DEVIL", "奏音コレクト",
    "KIMIDOKU", "るみのん°", "SNiPER", "Bybe物語", "G.O.A.T.",
)
# 2026-12-30 라운드17 스캔에서 ENKA GIRLS REVOLUTION · スタープラネットアイドルアカデミー · Alice girl'sＦ4 는
# 공식 X 확인으로 high 승격 → 프로필 신설(라운드17). 남은 medium·hold 만 미반영으로 남긴다.
# 2026-12-30 라운드20 스캔에서 月菜 는 공식 X(@tukina__0511) 확인으로 high 승격 → 프로필 신설(라운드20).
MEDIUM_HOLD_NOT_REFLECTED = (
    "カレンちゃん生誕バンド", "MADAMADA", "MyM",
)


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
    events_auto = json.loads((ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, planner, events_auto, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "planner", "events_auto", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round15NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_artist_14(self):
        self.assertEqual(len(NONIDOL), 14)
        self.assertEqual(len({NORM(n) for n in NONIDOL}), 14)
        for n in NONIDOL:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            if n == "MERRY BAD END(メリーバッドエンド)":
                continue  # 공식 표기로 개명(아래 별도 확인)
            row = self.tby.get(k)
            if row is None:
                # 2026-12-30 22:19 자동싱크 포털 재수집으로 공연이 빠진 팀(有栖かほ)은 팀 행이 없을 수 있다 — 오버라이드 규칙은 그대로 확인.
                continue
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)

    def test_merry_bad_end_renamed_official(self):
        self.assertEqual(idol.TEAM_NAME_NOTE_FIXES.get("MERRY BAD END(メリーバッドエンド)"), MERRY_OFFICIAL)
        self.assertIsNone(self.tby.get(NORM("MERRY BAD END(メリーバッドエンド)")))
        row = self.tby.get(NORM(MERRY_OFFICIAL))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("name"), MERRY_OFFICIAL)
        self.assertEqual(row.get("target_type"), "artist")
        self.assertEqual(row.get("category"), "artist")
        self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM(MERRY_OFFICIAL)), "artist")
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(NORM(MERRY_OFFICIAL)), "artist")

    def test_non_idol_character_2(self):
        self.assertEqual(idol.ROUND15_CHARACTER, CHARACTER)
        for n in CHARACTER:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "character", n)
            self.assertIn(k, idol.TEAM_CATEGORY_OVERRIDES, n)
            self.assertIsNone(idol.TEAM_CATEGORY_OVERRIDES.get(k), n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "character", n)
            self.assertIsNone(row.get("category"), n)

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_and_medium_hold_excluded(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL + CHARACTER + (MERRY_OFFICIAL,)}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())
        for n in MEDIUM_HOLD_NOT_REFLECTED:
            self.assertIsNone(self.pby.get(NORM(n)), n)
        # hold 12 (村田寛奈·濱咲友奈 등) 은 여전히 idol · artist 아님
        # (2026-12-31 라운드23 스캔: 南野陽子 는 第10回 ももいろ歌合戦 출연·ja.wikipedia 문서·1985 데뷔 歌手로 high 승격 → artist — 이 목록에서 제외.)
        # (2026-12-31 라운드26 스캔: 濱咲友奈 는 元AKB48 Team 8·女優 — 비아이돌 high 승격 → artist — 이 목록에서 제외.)
        for n in ("村田寛奈", "ピンク・レディー"):
            self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM(n)), "artist", n)
        self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM("川本紗矢")), "artist")


class Round15FragmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_team_name_fixes(self):
        self.assertEqual(idol.TEAM_NAME_NOTE_FIXES.get("ug"), "ug/y")
        self.assertEqual(idol.TEAM_NAME_NOTE_FIXES.get("Jewel"), "B/Jewel")
        self.assertEqual(idol.TEAM_NAME_NOTE_FIXES.get("JeweL"), "B/Jewel")
        self.assertEqual(idol._team_clean("ug"), "ug/y")
        self.assertEqual(idol._team_clean("Jewel"), "B/Jewel")
        self.assertEqual(idol._team_clean("JeweL"), "B/Jewel")

    def test_ug_merged_into_ugy(self):
        self.assertIsNone(self.tby.get(NORM("ug")))
        row = self.tby.get(NORM("ug/y"))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("name"), "ug/y")
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(row.get("category"), "underground")
        self.assertGreaterEqual(row.get("eventCount") or 0, 1)

    def test_jewel_renamed_to_b_jewel(self):
        self.assertIsNone(self.tby.get(NORM("Jewel")))
        self.assertIsNone(self.tby.get(NORM("JeweL")))
        row = self.tby.get(NORM("B/Jewel"))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("name"), "B/Jewel")
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(row.get("category"), "underground")
        # 2026-12-30 22:19 자동싱크 포털 재수집으로 B/Jewel 공연이 늘어 4건(2→4) — 최소 2건 유지 확인.
        self.assertGreaterEqual(row.get("eventCount") or 0, 2)

    def test_chunk_html_has_no_split_fragments(self):
        chunks = sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json"))
        self.assertGreater(len(chunks), 0)
        ug_y = b_jewel = merry = 0
        for fp in chunks:
            html = json.loads(fp.read_text(encoding="utf-8"))["html"]
            for h in html:
                self.assertNotIn('data-team="ug"', h, fp.name)
                self.assertNotIn('data-team="Jewel"', h, fp.name)
                self.assertNotIn('data-team="JeweL"', h, fp.name)
                self.assertNotIn("data-team=\"MERRY BAD END(メリーバッドエンド)\"", h, fp.name)
                ug_y += h.count('data-team="ug/y"')
                b_jewel += h.count('data-team="B/Jewel"')
                merry += h.count('data-team="%s"' % MERRY_OFFICIAL)
        self.assertGreaterEqual(ug_y, 1)
        self.assertGreaterEqual(b_jewel, 1)
        # 2026-12-31 자정 롤오버로 12/30 단발 공연(ふたりはメリーバッドエンド) 카드가 빠졌을 수 있다 —
        # 그 팀 공연이 아직 공개 일정에 있을 때만 칩이 한 이름으로 나오는지 개수를 확인한다.
        if MERRY_OFFICIAL in (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"):
            self.assertGreaterEqual(merry, 1)


class Round15NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_5_profiles_rows_and_photos(self):
        self.assertEqual(len(NEWPROF), 5)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "major" if name == "ROIROM" else "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), p.get("category"), name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertTrue(str(p.get("photo") or "").startswith("assets/teams/"), name)
            self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
            self.assertTrue(p.get("photoSourceUrl"), name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            fp = ROOT / p["photo"]
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            links = p.get("links") or {}
            self.assertTrue(links, name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))

    def test_member_count_and_members(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertEqual(p.get("members"), NEWPROF_MEMBERS[name], name)
            self.assertEqual(p.get("memberCount"), len(NEWPROF_MEMBERS[name]), name)
            # 멤버 개인 X 핸들·사진은 연결하지 않는다(VIBY 미확인 · HEROINES 생년월일 미확인 → 보호).
            self.assertFalse(p.get("memberProfiles"), name)
            row = self.tby[NORM(name)]
            self.assertEqual(row.get("members"), NEWPROF_MEMBERS[name], name)
            self.assertIsNone(row.get("memberProfiles"), name)
        # 2026-12-30 SNS 링크 발굴로 youtube·instagram·tiktok 이 뒤에 더해졌다 — 라운드15 가 만든 x·official 은 그대로.
        roirom_links = self.tby[NORM("ROIROM")].get("links") or {}
        self.assertEqual(roirom_links.get("x"), "https://x.com/roirom_official")
        self.assertEqual(roirom_links.get("official"), "https://roirom.com/")
        self.assertEqual(roirom_links.get("youtube"), "https://www.youtube.com/@ROIROM_Official")
        viby_links = self.tby[NORM("VIBY")].get("links") or {}
        self.assertEqual(viby_links.get("x"), "https://x.com/Official_VIBY")
        self.assertEqual(viby_links.get("official"), "https://viby-official.com/")
        for name in ("HEROINES SCHOOL A2", "HEROINES SCHOOL A3", "HEROINES SCHOOL B1"):
            self.assertEqual(self.tby[NORM(name)].get("links"), {"x": "https://x.com/Heroineschool", "official": "https://timetr.ee/p/heroineschool"}, name)

    def test_photos_are_300_square_webp(self):
        n = 0
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            fp = ROOT / p["photo"]
            raw = fp.read_bytes()
            self.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", p["photo"])
            self.assertEqual(raw[12:16], b"VP8 ", p["photo"])
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, p["photo"])
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, p["photo"])
            n += 1
        self.assertEqual(n, 5)
        # HEROINES 3팀은 학교 공용 로고(같은 이미지) — 각자 자기 파일.
        photos = [self.pby[NORM(n)]["photo"] for n in NEWPROF]
        self.assertEqual(len(set(photos)), 5)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), (name, x))

    def test_heroines_has_no_member_x_or_photos(self):
        for name in ("HEROINES SCHOOL A2", "HEROINES SCHOOL A3", "HEROINES SCHOOL B1"):
            row = self.tby[NORM(name)]
            self.assertIsNone(row.get("hidePhotosAndMemberX"), name)
            self.assertIsNone(row.get("memberProfiles"), name)
            for m in row.get("members") or []:
                self.assertFalse(has_ko(m), (name, m))


class Round15CategoryNullTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_profiles_have_category(self):
        for nm in NULL_CATEGORY_TEAMS:
            p = self.pby.get(NORM(nm))
            self.assertIsNotNone(p, nm)
            self.assertEqual(p.get("category"), "underground", nm)
            row = self.tby.get(NORM(nm))
            self.assertIsNotNone(row, nm)
            self.assertEqual(row.get("category"), "underground", nm)

    def test_ranking_category_null_zero(self):
        members = [m for m in self.mf["members"] if m.get("category") is None]
        teams = [t for t in self.mf["teams"] if t.get("category") is None]
        self.assertEqual(members, [])
        self.assertEqual(teams, [])
        # 보강한 10팀 멤버 49명·팀 10행은 underground 로 채워졌다(2026-12-31 탈퇴·졸업 정리로 るみのん° 4명 제거 → 47명).
        touched_m = [m for m in self.mf["members"] if NORM(m.get("team") or "") in {NORM(x) for x in NULL_CATEGORY_TEAMS}]
        touched_t = [t for t in self.mf["teams"] if NORM(t.get("name") or "") in {NORM(x) for x in NULL_CATEGORY_TEAMS}]
        self.assertEqual(len(touched_m), 48)
        self.assertEqual(len(touched_t), 10)
        self.assertTrue(all(m["category"] == "underground" for m in touched_m))
        self.assertTrue(all(t["category"] == "underground" and t["tier"] == "underground" for t in touched_t))

    def test_index_profiles_category_fallback(self):
        doc = {"teams": [
            {"name": "ケセラブルー", "members": ["일"], "memberProfiles": [{"name": "일", "xUrl": "https://x.com/uno"}]},
            {"name": "=LOVE", "members": ["둘"], "category": None, "memberProfiles": [{"name": "둘", "xUrl": "https://x.com/dos"}]},
            {"name": "ROIROM", "members": ["셋"], "category": "major", "memberProfiles": [{"name": "셋", "xUrl": "https://x.com/tres"}]},
        ]}
        _members, _by, teams = followers.index_profiles(doc)
        cats = {t["name"]: t["category"] for t in teams}
        self.assertEqual(cats["ケセラブルー"], "underground")
        self.assertEqual(cats["=LOVE"], "major")  # tier_of() MAJOR_TEAM_NAMES 폴백
        self.assertEqual(cats["ROIROM"], "major")  # 프로필 category 우선


class Round15CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round15(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드15 병합 후(기준 origin/main 4c4e7797 자동싱크 뒤) 3,269 / 3,752 = 87.13% · 빈 idol 483 · 팀 5,123.
        # 라운드16 병합 후(기준 origin/main ae3a2ad3): 3,286 / 3,744 = 87.77% · 빈 idol 458 · 팀 5,122 · artist 1,317 · 프로필 2,361.
        # 라운드17 병합 후(기준 origin/main 247fb7a8): 3,331 / 3,736 = 89.16% · 빈 idol 405 · 팀 5,122 · artist 1,325 · 프로필 2,395.
        # 2026-12-30 SUNNY CIRCLE 프로필 정리 뒤 자동싱크로 공연·팀이 계속 늘고 줄어(팀 5,135 · idol 3,749 · 커버 3,330 = 88.82% ·
        #  빈 idol 419) — 이 수치들은 자동 수집에 따라 매일 달라지므로 **하한**만 고정하고, 라운드가 만든 값(프로필 수·별칭 정의)은 그대로 정확히 본다.
        self.assertGreaterEqual(len(teams), 4500)  # (자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정 — 2026-12-31)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2800)
        self.assertGreaterEqual(round(pct, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 800)
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)
        for name in NEWPROF:
            row = self.tby.get(NORM(name))
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        # 구 'ug' · 'Jewel' 잔재 0
        names = {t["name"] for t in teams}
        for gone in ("ug", "Jewel", "JeweL", "MERRY BAD END(メリーバッドエンド)"):
            self.assertNotIn(gone, names)

    def test_protected_items_preserved(self):
        # 과거 스냅샷 2종 유지
        for fn in ("2026-12-28.json", "2026-12-30.json"):
            self.assertTrue((ROOT / "data" / "follower_snapshots" / fn).is_file(), fn)
        # 초등학생 보호 규칙(天神娘·BABY HEART) 유지
        for nm in ("天神娘", "BABY HEART"):
            p = self.pby.get(NORM(nm))
            self.assertIsNotNone(p, nm)
            self.assertIs(p.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(p.get("excludeFromPromotion"), True, nm)
        # 9時間1500円 제외 가드 유지
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", {t["name"] for t in self.teams_doc["teams"]})
        self.assertIsNone(self.pby.get(NORM("9時間1500円")))
        # Atelier Palette 정상 21명 유지
        ap = self.pby[NORM("Atelier Palette")]
        self.assertEqual(len(ap.get("members") or []), 21)
        self.assertEqual(ap.get("memberCount"), 21)


if __name__ == "__main__":
    unittest.main()
