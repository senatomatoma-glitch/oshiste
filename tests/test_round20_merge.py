"""오시스테 라운드20 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 5팀(Turtle Frog·山田太郎（Pororoca）·ティンカーベル初野·kikato(色々な十字架)·ささかまリス子(安藤紗々)) → artist
- 별칭 high 3건(-天架-tenka(-天- ten)→天架 · クスノキロア(楠ろあ)→THE ORCHESTRA TOKYO · 星宮ひかる(HIKARU(ex.QUEENS))→マリークラウン)
  + 별칭 1건(天音啓 from とこらび→永久のLovin'Struck（とこらび）)
- 신규 프로필 25팀(팀 행이 사라진 COX2 프로필 포함) — 공식 X 아바타 19장(300×300 VP8 webp) · 빈칸 6(TOP MODEL SCHOOL 보호 · ノーミスガールズ · 永宮よる · 永久のLovin'Struck（とこらび） · はーと♡ぶらっつ · NANAMI(ex.QUEENS))
- TOP MODEL SCHOOL 미성년 보호: hidePhotosAndMemberX · privacyNotice(ja/ko) · excludeFromRanking · excludeFromPromotion · 사진·멤버 X 없음
- 정크 MOSAiC 1건 제거(서킷 공연장명 오분리) + 재유입 방지 가드(ROUND20_NON_TEAM_JUNK)
- 커버리지 3,431 / 3,792 = 90.48% (빈 idol 361) · 팀 5,190 · 프로필 2,476 · artist 1,337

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

NONIDOL_HIGH = ("Turtle Frog", "山田太郎（Pororoca）", "ティンカーベル初野", "kikato(色々な十字架)", "ささかまリス子(安藤紗々)")
ALIASES = (
    ("-天架-tenka(-天- ten)", "天架"),
    ("クスノキロア(楠ろあ)", "THE ORCHESTRA TOKYO"),
    ("星宮ひかる(HIKARU(ex.QUEENS))", "マリークラウン"),
    ("天音啓 from とこらび", "永久のLovin'Struck（とこらび）"),
)
# 스캔 high 25의 이름(빈 행 기준) — 프로필 이름은 天音啓 from とこらび 만 그룹 정본 永久のLovin'Struck（とこらび） 로 세운다.
SCAN_NEW = (
    "AA-aces-", "ailly", "FIRE ON FIRE", "イリーガルポップ", "ネクロイド", "メイビスレーヌ", "COX2", "もふる×クロス大阪", "PAZ", "BISCUIT",
    "TOP MODEL SCHOOL", "POPCOORN", "月菜", "ノーミスガールズ", "IKOTEN", "Re:clock", "Chao’s Mall", "BABY BOYZ", "宮原梓", "宮澤舞雪",
    "星宮りほ", "永宮よる", "天音啓 from とこらび", "はーと♡ぶらっつ", "NANAMI(ex.QUEENS)",
)
NEWPROF = tuple(n for n in SCAN_NEW if n != "天音啓 from とこらび") + ("永久のLovin'Struck（とこらび）",)
PHOTO_NAMES = (
    "AA-aces-", "ailly", "FIRE ON FIRE", "イリーガルポップ", "ネクロイド", "メイビスレーヌ", "COX2", "もふる×クロス大阪",
    "PAZ", "BISCUIT", "POPCOORN", "月菜", "IKOTEN", "Re:clock", "Chao’s Mall", "BABY BOYZ", "宮原梓", "宮澤舞雪", "星宮りほ",
)
BLANK_PHOTO = ("TOP MODEL SCHOOL", "ノーミスガールズ", "永宮よる", "永久のLovin'Struck（とこらび）", "はーと♡ぶらっつ", "NANAMI(ex.QUEENS)")
X_HANDLE_NAMES = PHOTO_NAMES  # 19 (TOP MODEL SCHOOL 은 공식 X 가 있지만 보호 팀이라 사진 없음)
X_LINK_NAMES = PHOTO_NAMES + ("TOP MODEL SCHOOL",)  # 공식 X 링크 보유 20 (사진은 19)
OFFICIAL_NAMES = (
    "ailly", "イリーガルポップ", "メイビスレーヌ", "もふる×クロス大阪", "PAZ", "TOP MODEL SCHOOL", "ノーミスガールズ",
    "永久のLovin'Struck（とこらび）",
)
LINK_ONLY_NAMES = ("COX2",)
NO_LINK_NAMES = ("永宮よる", "はーと♡ぶらっつ", "NANAMI(ex.QUEENS)")
PROTECTED = "TOP MODEL SCHOOL"
PT_JA = "未成年メンバーのプライバシー保護のため、写真とメンバーのXリンクは掲載していません。"
PT_KO = "미성년 멤버의 개인정보 보호를 위해 사진과 멤버 X 링크는 싣지 않습니다."
SNAPSHOT_SHA256 = {
    "2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    auto = json.loads((ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, auto, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "auto", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round20NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_5(self):
        self.assertEqual(len(NONIDOL_HIGH), 5)
        self.assertEqual(tuple(idol.ROUND20_NON_IDOL_ARTIST), NONIDOL_HIGH)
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

    def test_auto_sync_band_paledusk_category_artist(self):
        # 2026-12-30 22:19 자동싱크 포털 재수집으로 새로 들어온 비아이돌 밴드 Paledusk(福岡発 4th metalcore band) — artist + category artist 가드.
        k = NORM("Paledusk")
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist")
        row = self.tby.get(k)
        if row is not None:
            self.assertEqual(row.get("target_type"), "artist")
            self.assertEqual(row.get("category"), "artist")

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_for_round20_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL_HIGH + tuple(NEWPROF) + tuple(a for a, _ in ALIASES)}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())


class Round20AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def _check_alias(self, alias, canon):
        self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
        cp = self.pby.get(NORM(canon))
        self.assertIsNotNone(cp, canon)
        self.assertIn(alias, cp.get("aliases") or [], alias)
        self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)
        row = self.tby.get(NORM(alias))
        if row is None:
            # 2026-12-31 자정 롤오버로 12/30 단발 공연 별칭 행(クスノキロア(楠ろあ) 등)은 팀 행이 빠질 수 있다 —
            # 별칭 정의·정본 프로필(aliases)은 그대로 확인하고 행 속성만 건너뛴다.
            return
        self.assertEqual(row.get("aliasOf"), canon, alias)
        self.assertIsNone(row.get("photo"), alias)
        self.assertEqual(row.get("target_type"), "idol", alias)

    def test_alias_high_3_plus_group_alias(self):
        self.assertEqual(len(ALIASES), 4)
        for alias, canon in ALIASES:
            self._check_alias(alias, canon)

    def test_alias_row_inherits_canon_category(self):
        # THE ORCHESTRA TOKYO = major → クスノキロア(楠ろあ) 별칭 행도 major. 나머지는 underground 정본.
        row = self.tby.get(NORM("クスノキロア(楠ろあ)"))
        if row is not None:
            self.assertEqual(row.get("category"), "major")
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:  # 2026-12-31 롤오버로 12/30 단발 별칭 행은 빠질 수 있다
                self.assertEqual(row.get("category"), self.pby[NORM(canon)].get("category"), alias)
            self.assertIsNone(self.pby.get(NORM(alias)), alias)

    def test_canon_profiles_keep_members(self):
        self.assertEqual(self.pby[NORM("天架")].get("members"), ["紫夕さえ", "三澄美晴"])
        self.assertIn("楠ろあ", self.pby[NORM("THE ORCHESTRA TOKYO")].get("members") or [])
        self.assertIn("星宮ひかる", self.pby[NORM("マリークラウン")].get("members") or [])


class Round20NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_25_profiles_rows(self):
        self.assertEqual(len(SCAN_NEW), 25)
        self.assertEqual(len(NEWPROF), 25)
        self.assertEqual(len({NORM(n) for n in NEWPROF}), 25)
        self.assertEqual(len(X_HANDLE_NAMES), 19)
        self.assertEqual(len(OFFICIAL_NAMES), 8)
        self.assertEqual(len(NO_LINK_NAMES), 3)
        self.assertEqual(len(PHOTO_NAMES), 19)
        self.assertEqual(len(BLANK_PHOTO), 6)
        self.assertEqual(set(PHOTO_NAMES) | set(BLANK_PHOTO), set(NEWPROF))
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertIn("라운드20", p.get("evidence") or "", name)
            links = p.get("links") or {}
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            if name in X_LINK_NAMES:
                self.assertTrue(links.get("x", "").startswith("https://x.com/"), name)
            elif name == "永久のLovin'Struck（とこらび）":
                # 2027-01-01 new_sns_scan 검증 병합: 공식 X(@LovinStruck) 확인 → x 추가.
                self.assertEqual(links.get("x"), "https://x.com/LovinStruck", name)
            else:
                self.assertNotIn("x", links, name)
            if name in OFFICIAL_NAMES:
                self.assertTrue(str(links.get("official", "")).startswith("https://"), name)
            if name in LINK_ONLY_NAMES:
                self.assertTrue(str(links.get("link", "")).startswith("https://lit.link/"), name)
            if name in NO_LINK_NAMES:
                self.assertEqual(links, {}, name)
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀은 팀 행이 빠질 수 있다 — 프로필·사진은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertEqual(row.get("links") or {}, links, name)

    def test_yongumi_yoru_x404_has_no_x_link(self):
        p = self.pby.get(NORM("永宮よる"))
        self.assertIsNotNone(p)
        self.assertNotIn("x", p.get("links") or {})
        self.assertNotIn("photo", p)
        row = self.tby.get(NORM("永宮よる"))
        self.assertEqual(row.get("links") or {}, {})

    def test_tokorabi_group_profile_linked_by_alias(self):
        p = self.pby.get(NORM("永久のLovin'Struck（とこらび）"))
        self.assertIsNotNone(p)
        self.assertEqual(p.get("members"), ["天音 啓", "金子 春輝", "岡田 莉空"])
        self.assertEqual(p.get("memberCount"), 3)
        self.assertEqual(len(p.get("membersKo") or []), 3)
        self.assertEqual((p.get("links") or {}).get("official"), "https://tocolovi.com/")
        self.assertIn("天音啓 from とこらび", p.get("aliases") or [])
        self.assertNotIn("photo", p)
        row = self.tby.get(NORM("天音啓 from とこらび"))
        self.assertEqual(row.get("aliasOf"), "永久のLovin'Struck（とこらび）")
        # 그룹 정본 프로필은 프로필 전용(eventCount 0) 팀 행으로도 포함 — 팀 행의 aliases 로 카드 모달이 정본을 연다.
        g = self.tby.get(NORM("永久のLovin'Struck（とこらび）"))
        self.assertIsNotNone(g)
        self.assertEqual(g.get("eventCount"), 0)
        self.assertEqual(g.get("aliases"), ["天音啓 from とこらび"])
        self.assertEqual(g.get("members"), ["天音 啓", "金子 春輝", "岡田 莉空"])

    def test_nomissgirls_members(self):
        p = self.pby.get(NORM("ノーミスガールズ"))
        self.assertEqual(p.get("members"), ["ミスエミリ", "かぐらむく", "なせばなる", "こいしろみゆ", "ことりのあ"])
        self.assertEqual(p.get("memberCount"), 5)
        self.assertEqual(len(p.get("membersKo") or []), 5)
        self.assertEqual((p.get("links") or {}).get("official"), "https://myfairgirl.ryzm.jp/")
        self.assertNotIn("photo", p)

    def test_photos_19(self):
        photos = []
        for name in PHOTO_NAMES:
            p = self.pby[NORM(name)]
            if name in ("PAZ", "BISCUIT", "宮澤舞雪"):
                # 2026-12-31 미성년·주니어 보호 팀 — 사진 비노출(hidePhotosAndMemberX)로 photo 제거
                self.assertNotIn("photo", p, name)
                self.assertIs(p.get("hidePhotosAndMemberX"), True, name)
                continue
            self.assertTrue(str(p.get("photo") or "").startswith("assets/teams/"), name)
            fp = ROOT / p["photo"]
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            raw = fp.read_bytes()
            self.assertEqual(raw[:4], b"RIFF", name)
            self.assertEqual(raw[8:12], b"WEBP", name)
            self.assertEqual(raw[12:16], b"VP8 ", name)
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, name)
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, name)
            photos.append(p["photo"])
            row = self.tby.get(NORM(name))
            if row is not None:
                self.assertEqual(row.get("photo"), p["photo"], name)
            # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(COX2 등)은 팀 행이 없을 수 있다 — 프로필·사진 파일은 그대로 확인.
            self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
            self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), name)
        self.assertEqual(len(set(photos)), 16)  # 2026-12-31 보호 3팀(PAZ·BISCUIT·宮澤舞雪) photo 비노출 제외
        for name in BLANK_PHOTO:
            p = self.pby[NORM(name)]
            self.assertNotIn("photo", p, name)
            self.assertNotIn("photoSource", p, name)
            if NORM(name) in self.tby:
                self.assertNotIn("photo", self.tby[NORM(name)], name)

    def test_top_model_school_minor_protection(self):
        p = self.pby[NORM(PROTECTED)]
        self.assertIsNotNone(p)
        self.assertIs(p.get("hidePhotosAndMemberX"), True)
        self.assertIs(p.get("excludeFromRanking"), True)
        self.assertIs(p.get("excludeFromPromotion"), True)
        self.assertEqual(p.get("privacyNotice"), {"ja": PT_JA, "ko": PT_KO})
        self.assertNotIn("photo", p)
        self.assertFalse(p.get("memberProfiles"))
        self.assertEqual((p.get("links") or {}).get("x"), "https://x.com/TOPMODELSCHOOL2")
        row = self.tby[NORM(PROTECTED)]
        self.assertIs(row.get("hidePhotosAndMemberX"), True)
        self.assertIs(row.get("excludeFromRanking"), True)
        self.assertIs(row.get("excludeFromPromotion"), True)
        self.assertEqual(row.get("privacyNotice"), {"ja": PT_JA, "ko": PT_KO})
        self.assertNotIn("photo", row)

    def test_no_minor_protection_flags_on_other_new_teams(self):
        for name in NEWPROF:
            if name == PROTECTED or name in ("PAZ", "BISCUIT", "宮澤舞雪"):  # 2026-12-31 미성년·주니어 보호 팀으로 추가
                continue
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


class Round20JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_mosaic_removed_and_guarded(self):
        self.assertEqual(idol.ROUND20_NON_TEAM_JUNK, frozenset({"MOSAiC"}))
        self.assertIn("MOSAiC", idol.NON_TEAM_NAME_EXACT)
        self.assertTrue(idol.is_placeholder_team_name("MOSAiC"))
        self.assertNotIn(NORM("MOSAiC"), self.tby)
        self.assertIsNone(self.pby.get(NORM("MOSAiC")))

    def test_auto_event_keeps_venue_circuit_but_not_mosaic(self):
        evs = [e for e in self.auto["events"] if e.get("id") == "auto-shangrila-9941"]
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0].get("lineup"), ["ERA", "WAVER"])
        for e in self.auto["events"]:
            for x in (e.get("lineup") or []) + (e.get("lineupJa") or []):
                self.assertFalse(idol.is_placeholder_team_name(x), (e.get("id"), x))


class Round20CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round20(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드20 병합 뒤(기준 origin/main d4549a50 · 자동싱크 22:19 포털 재수집 뒤): 팀 5,190 · idol 3,792 · 커버 3,431 = 90.48% · 빈 idol 361 · 프로필 2,476.
        # 2026-12-30 라운드21 병합 뒤(기준 origin/main aa6c52b4): 팀 5,188 · idol 3,741 · 커버 3,451 = 92.25% · 빈 idol 290 · 프로필 2,482 ·
        #  artist 1,386 · artist(category) 1,197 · underground 3,256 · major 486.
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
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(COX2·AA-aces- 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_round20_profile_only_ranking_tables(self):
        # 2026-12-30 22:19 자동싱크 포털 재수집에서 공연이 빠진 랭킹 3팀 — 프로필 전용(eventCount 0) 팀 행 폴백.
        self.assertEqual(tuple(idol.ROUND20_PROFILE_ONLY_RANKING_TEAMS), ("fairy☆elements", "アイドル失格", "ときめき♡えもーしょん"))
        self.assertEqual(tuple(idol.ROUND20_PROFILE_ONLY_TEAM_NAMES), ("永久のLovin'Struck（とこらび）",))
        for n in idol.ROUND20_PROFILE_ONLY_RANKING_TEAMS:
            row = self.tby.get(NORM(n))
            self.assertIsNotNone(row, n)
            # 2026-12-31 — 프로필 전용 팀에 새 공연이 붙으면 eventCount 가 1 이상이 된다(アイドル失格 = 2027-01-03 portal-idol-36f3e60c01).
            self.assertEqual(row.get("target_type"), "idol", n)
            self.assertEqual(row.get("category"), "underground", n)
            self.assertTrue(row.get("photo"), n)
        missing = [t["name"] for t in self.mf["teams"] if NORM(t["name"]) not in self.tby]
        self.assertEqual(missing, [])

    def test_ranking_untouched(self):
        self.assertEqual(self.mf["counts"]["members"], 6943)
        self.assertEqual(self.mf["counts"]["teams"], 1385)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8076)
        self.assertEqual(self.mf["counts"]["totalMembers"], 8076)
        self.assertEqual(self.mf["counts"]["partialTeams"], 156)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1229)
        self.assertEqual(self.mf["coverage"]["ratio"], round(7044 / 8076.0, 4))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 555, "membersUnderground": 6388,
                                                 "teamsMajor": 59, "teamsUnderground": 1326})
        self.assertEqual([m for m in self.mf["members"] if m.get("category") is None], [])
        self.assertEqual([t for t in self.mf["teams"] if t.get("category") is None], [])
        rank_names = {NORM(t["name"]) for t in self.mf["teams"]}
        self.assertNotIn(NORM(PROTECTED), rank_names)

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
