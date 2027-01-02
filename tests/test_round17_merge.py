"""오시스테 라운드17 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 8팀 → artist (target_type·category, artist+underground 금지 가드)
- 별칭 high 4건 → TEAM_ALIASES + 정본 프로필 aliases (NOVEL→NØVEL 등)
- 신규 프로필 high 34팀 — 공식 사진 31장(300×300 VP8 webp) · 초등학생 보호 3팀 사진 빈칸 · 혼합 1팀 privacyNotice
  · 17팀 unavatar.io/x 공식 X 아바타 · 14팀 pbs.twimg.com 공식 X 아바타(unavatar 429 대체, HTTP 200)
  · 34팀 모두 memberProfiles(개인 X·사진) 없음 · members 는 泡沫Lyrics(6)·曇りのち、(3)만
- 커버리지 3,331 / 3,736 = 89.16% (빈 idol 405) · 팀 5,122 · 프로필 2,395
  · 라운드13 예약 별칭 7건(おやまLove it♡·Alice girl'sＦ4 멤버명)도 프로필 신설로 연결(+7)
- 보호: 과거 스냅샷 2026-12-28.json·2026-12-30.json 무변경 · 天神娘·BABY HEART·EBiDAN NEXT·ハロプロ研修生 설정 무변경 ·
  9時間1500円 0건 · Atelier Palette 21명 유지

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

NONIDOL = (
    "ELBRUNCH", "マエノミドリ", "ILL-800", "HOMEY", "銀ゲンタ", "RHYME CHOP", "白羽-Kiyoha-", "Levii",
)
ALIASES = (
    ("NOVEL", "NØVEL"),
    ("ぴゅあふるすくりーむ(ノースサウンド新グループ候補生)", "ぴゅあふるすくりーむ"),
    ("メンバー募集卍(バカは死ぬまでなおらない。)", "バカは死ぬまでなおらない。"),
    ("SYUKASYUN BAND", "新章 大阪☆春夏秋冬"),
)

NEWPROF = (
    "泡沫Lyrics", "泡沫アドラブル", "NEW♡ME (大阪経済大学)", "天谷瑠那", "宮白ゆきの", "わがなま",
    "おやまLove it♡", "卯咲ゆめ", "RiMiSiA", "LUCERA", "Dear≠Nova", "櫻乃ゆうぎ姫", "三咲はる",
    "曇りのち、", "ベイビーウルフ", "ルルメリー", "四葉あみ", "LUMiNOX", "Rainbow_Moon",
    "Alice girl'sＦ4", "AiR", "BISCODE", "ENKA GIRLS REVOLUTION", "Hug Blue Gau", "Picotte",
    "S.B.Q.アイドル部", "Tialiss", "もんしゅしゅ", "カレーガールズ", "スタープラネットアイドルアカデミー",
    "マドロミ・サイドエフェクト", "HEROINES SCHOOL C", "鶴らんたん", "文瀬朱",
)
UNV_PHOTO = (
    "泡沫Lyrics", "泡沫アドラブル", "NEW♡ME (大阪経済大学)", "天谷瑠那", "宮白ゆきの", "わがなま",
    "卯咲ゆめ", "RiMiSiA", "LUCERA", "Dear≠Nova", "櫻乃ゆうぎ姫", "三咲はる", "曇りのち、",
    "ベイビーウルフ", "ルルメリー", "四葉あみ", "S.B.Q.アイドル部",
)
PBS_PHOTO = (
    "LUMiNOX", "Rainbow_Moon", "AiR", "BISCODE", "ENKA GIRLS REVOLUTION", "Hug Blue Gau", "Tialiss",
    "もんしゅしゅ", "カレーガールズ", "スタープラネットアイドルアカデミー", "マドロミ・サイドエフェクト",
    "HEROINES SCHOOL C", "鶴らんたん", "文瀬朱",
)
MINOR_TEAMS = ("おやまLove it♡", "Alice girl'sＦ4", "Picotte")
MIXED_TEAM = "スタープラネットアイドルアカデミー"
BLANK_PHOTO = MINOR_TEAMS
PT_JA = "小学生メンバーのプライバシー保護のため、写真とメンバーのXリンクは掲載していません。"
PT_KO = "초등학생 멤버의 개인정보 보호를 위해 사진과 멤버 X 링크는 싣지 않습니다."
RESERVED7 = {
    "七星あいん(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "桃羽すず(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "空条あかり(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "紫音 りせ(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "Nana(おやまLove it♡)": "おやまLove it♡",
    "Rintan(おやまLove it♡)": "おやまLove it♡",
    "こっちゃん&あーちゃん(おやまLove it♡)": "おやまLove it♡",
}
MEDIUM_NOT_REFLECTED = (
    # 2026-12-30 라운드18 스캔에서 TNP 는 비아이돌 high 승격 → artist 전환.
    # 2026-12-30 라운드20 스캔에서 TOP MODEL SCHOOL(미성년 보호 플래그) · ノーミスガールズ · はーと♡ぶらっつ · 月菜 ·
    # もふる×クロス大阪 는 high 승격 → 프로필 신설(라운드20).
    # 2026-12-31 라운드26 스캔에서 柊木あずみ 는 비아이돌 high 승격 → artist 전환(이 목록에서 제외).
    # 2027-01-01 도쿄 빈 팀 3차 배치에서 れべるあっぷ는 TicketDive 아티스트 페이지 근거로 최소 프로필 반영 → 이 목록에서 제외.
    "Re:ARIA",
    "Lumi Proma", "センゼロランカー", "TEARS",
    "ばっちりすfrom 夏目坂46 （早稲田大学）", "せちかえ", "フェアリーブーケ",
)
SNAPSHOT_SHA256 = {
    "2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
    portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))["events"]
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, planner, portal, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "planner", "portal", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round17NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_artist_8(self):
        self.assertEqual(len(NONIDOL), 8)
        self.assertEqual(len({NORM(n) for n in NONIDOL}), 8)
        self.assertEqual(tuple(idol.ROUND17_NON_IDOL_ARTIST), NONIDOL)
        for n in NONIDOL:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertIsNone(row.get("aliasOf"), n)

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL + tuple(a for a, _ in ALIASES) + NEWPROF}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())

    def test_medium_hold_not_reflected(self):
        # medium/hold 는 이번에도 반영하지 않는다 — 프로필 없음 · artist 전환 없음.
        for n in MEDIUM_NOT_REFLECTED:
            self.assertIsNone(self.pby.get(NORM(n)), n)
            self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM(n)), "artist", n)
            row = self.tby.get(NORM(n))
            if row is not None:
                self.assertNotEqual(row.get("target_type"), "artist", n)


class Round17AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_alias_high_4(self):
        self.assertEqual(len(ALIASES), 4)
        for alias, canon in ALIASES:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            row = self.tby.get(NORM(alias))
            self.assertIsNotNone(row, alias)
            self.assertEqual(row.get("aliasOf"), canon, alias)
            self.assertIsNone(row.get("photo"), alias)
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], alias)
            self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)

    def test_reserved_aliases_7_now_linked(self):
        # 라운드13 정리용 예약 7건 — 라운드17에서 おやまLove it♡ · Alice girl'sＦ4 프로필 신설로 연결.
        for alias, canon in RESERVED7.items():
            row = self.tby.get(NORM(alias))
            self.assertIsNotNone(row, alias)
            self.assertEqual(row.get("aliasOf"), canon, alias)
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], alias)
        # 초등학생 보호 팀의 별칭 행에도 보호 필드가 복사된다
        for alias, canon in RESERVED7.items():
            row = self.tby.get(NORM(alias))
            self.assertIs(row.get("hidePhotosAndMemberX"), True, alias)
            self.assertIs(row.get("excludeFromPromotion"), True, alias)
            self.assertIs(row.get("excludeFromRanking"), True, alias)
            self.assertEqual((row.get("privacyNotice") or {}).get("ja"), PT_JA, alias)


class Round17NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_34_profiles_rows(self):
        self.assertEqual(len(NEWPROF), 34)
        self.assertEqual(len({NORM(n) for n in NEWPROF}), 34)
        self.assertEqual(len(UNV_PHOTO), 17)
        self.assertEqual(len(PBS_PHOTO), 14)
        self.assertEqual(set(UNV_PHOTO) | set(PBS_PHOTO) | set(BLANK_PHOTO), set(NEWPROF))
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            row = self.tby.get(NORM(name))
            # 2026-12-30 밤 자동싱크 롤오버로 12/30 단발 공연 팀(AiR 등 11팀)은 팀 DB 행이 빠질 수 있다
            # (팀 DB 는 공연 라인업 기준 · 프로필 pby 엔 그대로 남는다). 행이 있으면 라운드17 값 그대로 확인.
            if row is not None:
                self.assertEqual(row.get("target_type"), "idol", name)
                self.assertEqual(row.get("category"), "underground", name)
                self.assertIsNone(row.get("aliasOf"), name)
                links = p.get("links") or {}
                # 팀 DB 링크는 프로필 링크에 그대로 보존된다. 프로필에는 2026-12-30 SNS 발굴 반영으로
                # 빈칸(kind)이 더해질 수 있어(예: わがなま youtube) 부분집합 관계로 확인한다.
                for k, u in (row.get("links") or {}).items():
                    self.assertEqual(links.get(k), u, (name, k))
            self.assertTrue(links.get("x", "").startswith("https://x.com/"), name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))

    def test_photo_present_for_31(self):
        photos = []
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            if name in BLANK_PHOTO:
                self.assertNotIn("photo", p, name)
                self.assertNotIn("photoSource", p, name)
                self.assertNotIn("photoSourceUrl", p, name)
                row = self.tby.get(NORM(name))
                if row is not None:
                    self.assertNotIn("photo", row, name)
                continue
            self.assertTrue(str(p.get("photo") or "").startswith("assets/teams/"), name)
            row = self.tby.get(NORM(name))
            if row is not None:
                self.assertEqual(row.get("photo"), p.get("photo"), name)
            fp = ROOT / p["photo"]
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            raw = fp.read_bytes()
            self.assertEqual(raw[:4], b"RIFF", name)
            self.assertEqual(raw[8:12], b"WEBP", name)
            self.assertEqual(raw[12:16], b"VP8 ", name)
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, name)
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, name)
            photos.append(p["photo"])
        self.assertEqual(len(photos), 31)
        self.assertEqual(len(set(photos)), 31)

    def test_photo_sources(self):
        for name in UNV_PHOTO:
            p = self.pby[NORM(name)]
            self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
            handle = p["links"]["x"].rstrip("/").split("/")[-1]
            self.assertEqual(p.get("photoSourceUrl"), "https://unavatar.io/x/" + handle, name)
        for name in PBS_PHOTO:
            p = self.pby[NORM(name)]
            self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
            self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), name)

    def test_minor_protection_3_teams(self):
        for name in MINOR_TEAMS:
            p = self.pby[NORM(name)]
            row = self.tby[NORM(name)]
            for rec in (p, row):
                self.assertIs(rec.get("hidePhotosAndMemberX"), True, name)
                self.assertIs(rec.get("excludeFromPromotion"), True, name)
                self.assertIs(rec.get("excludeFromRanking"), True, name)
                self.assertEqual((rec.get("privacyNotice") or {}).get("ja"), PT_JA, name)
                self.assertEqual((rec.get("privacyNotice") or {}).get("ko"), PT_KO, name)
                self.assertNotIn("photo", rec, name)
                self.assertFalse(rec.get("memberProfiles"), name)
                self.assertFalse(rec.get("members"), name)

    def test_mixed_team_privacy_notice_keeps_team_photo(self):
        p = self.pby[NORM(MIXED_TEAM)]
        row = self.tby[NORM(MIXED_TEAM)]
        for rec in (p, row):
            self.assertEqual((rec.get("privacyNotice") or {}).get("ja"), "小学生メンバーのプライバシー保護のため、メンバー個人の写真とXリンクは掲載していません。")
            self.assertEqual((rec.get("privacyNotice") or {}).get("ko"), "초등학생 멤버의 개인정보 보호를 위해 멤버 개인의 사진과 X 링크는 싣지 않습니다.")
            self.assertIsNot(rec.get("hidePhotosAndMemberX"), True)
            self.assertIsNot(rec.get("excludeFromPromotion"), True)
            self.assertIsNot(rec.get("excludeFromRanking"), True)
            self.assertIn("photo", rec)
            self.assertFalse(rec.get("memberProfiles"))

    def test_members_only_two_teams(self):
        for name, members in {
            "泡沫Lyrics": ["ひばりのあまら", "一ノ瀬ゆい", "奏乃依まや", "心ノ音かな", "結城ゆうか", "風愛ことり"],
            "曇りのち、": ["おと", "かい", "みりん"],
        }.items():
            p = self.pby[NORM(name)]
            self.assertEqual(p.get("members"), members, name)
            self.assertEqual(p.get("memberCount"), len(members), name)
            self.assertEqual(self.tby[NORM(name)].get("members"), members, name)
        for name in NEWPROF:
            if name in ("泡沫Lyrics", "曇りのち、", MIXED_TEAM):
                continue
            p = self.pby[NORM(name)]
            self.assertFalse(p.get("members"), name)
            self.assertFalse(p.get("memberProfiles"), name)
            row = self.tby.get(NORM(name))
            if row is not None:
                self.assertIsNone(row.get("memberProfiles"), name)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), (name, x))

    def test_links_and_base(self):
        # 2026-12-30 SNS 링크 발굴로 youtube·instagram·tiktok 등이 더해질 수 있어
        # 라운드17 이 만든 키(x·link·official)가 그 값 그대로 있는지만 본다.
        def links_of(name):
            return self.tby[NORM(name)].get("links") or {}
        for name, want in (
            ("泡沫Lyrics", {"x": "https://x.com/utakatalyrics", "official": "https://utakata.net/"}),
            ("曇りのち、", {"x": "https://x.com/Kumorinochi2024", "link": "https://lit.link/kmrnc_official",
                         "tiktok": "https://www.tiktok.com/@kumorinochi_official"}),
            ("BISCODE", {"x": "https://x.com/BISCODE_idol", "link": "https://lit.link/biscode_idol",
                         "tiktok": "https://www.tiktok.com/@biscode_idol"}),
            ("ENKA GIRLS REVOLUTION", {"x": "https://x.com/Enkagirls2", "official": "https://enka-girls.jp/"}),
            ("Hug Blue Gau", {"x": "https://x.com/HugBlueGau", "official": "https://hug-blue-gau.bitfan.id/"}),
            ("HEROINES SCHOOL C", {"x": "https://x.com/Heroineschool", "official": "https://myanai.wixsite.com/heroinesschool"}),
        ):
            got = links_of(name)
            for k, v in want.items():
                self.assertEqual(got.get(k), v, (name, k))
        self.assertEqual(self.tby[NORM("泡沫Lyrics")].get("base"), "東京")
        self.assertEqual(self.tby[NORM("泡沫Lyrics")].get("baseKo"), "도쿄")
        self.assertEqual(self.tby[NORM("NEW♡ME (大阪経済大学)")].get("base"), "大阪")
        self.assertEqual(self.tby[NORM("おやまLove it♡")].get("base"), "栃木")
        self.assertEqual(self.tby[NORM("おやまLove it♡")].get("baseKo"), "도치기")
        air_row = self.tby.get(NORM("AiR"))
        if air_row is not None:
            self.assertIsNone(air_row.get("base"))
        # 프로필 JSON 에 'twitter.com/' 문자열 0 (x.com 으로 정규화 — test_oshiste_ranking 가드).
        self.assertNotIn("twitter.com/", (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2623)


class Round17CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round17(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드17 병합 후(기준 origin/main 247fb7a8): 3,331 / 3,736 = 89.16% · 빈 idol 405 · 팀 5,122.
        # 2026-12-30 SUNNY CIRCLE 프로필 정리 뒤 자동싱크로 공연·팀이 계속 늘고 줄어(팀 5,135 · idol 3,749 · 커버 3,330 = 88.82% ·
        #  빈 idol 419) — 이 수치들은 자동 수집에 따라 매일 달라지므로 **하한**만 고정하고, 라운드가 만든 값(프로필 수·별칭 정의)은 그대로 정확히 본다.
        self.assertGreaterEqual(len(teams), 4500)  # (자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정 — 2026-12-31)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2800)
        self.assertGreaterEqual(round(pct, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 800)
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("major"), sum(1 for t in teams if t.get("category") == "major"))
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2623)
        for name in NEWPROF:
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-30 밤 자동싱크 롤오버로 12/30 단발 공연 팀(AiR 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        for alias, canon in ALIASES:
            self.assertTrue(self.tby[NORM(alias)].get("aliasOf"), alias)

    def test_ranking_untouched(self):
        self.assertEqual(self.mf["counts"]["members"], 7303)
        self.assertEqual(self.mf["counts"]["teams"], 1555)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8110)
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6744,
                                                 "teamsMajor": 59, "teamsUnderground": 1496})
        self.assertEqual([m for m in self.mf["members"] if m.get("category") is None], [])
        self.assertEqual([t for t in self.mf["teams"] if t.get("category") is None], [])

    def test_protected_items_preserved(self):
        for fn, exp in SNAPSHOT_SHA256.items():
            fp = ROOT / "data" / "follower_snapshots" / fn
            self.assertTrue(fp.is_file(), fn)
            self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest(), exp, fn)
        for nm in ("天神娘", "BABY HEART"):
            p = self.pby.get(NORM(nm))
            self.assertIsNotNone(p, nm)
            self.assertIs(p.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(p.get("excludeFromPromotion"), True, nm)
            self.assertIs(p.get("excludeFromRanking"), True, nm)
            row = self.tby.get(NORM(nm))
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
