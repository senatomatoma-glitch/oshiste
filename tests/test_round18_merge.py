"""오시스테 라운드18 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 2팀(TNP·吉田尚記) + 자동싱크 드리프트 비아이돌 13팀 → artist
- 별칭 high 17건 + MILLION HEAVEN → MILLION HEAVEN TOKYO + Ui(アイドル) → Ui + 蛍(アイドル) → 蛍
- 신규 프로필 15행(스캔 high 14행: 13팀 + canon 전용 さとりモンスター, 추가 石田みなみ) — 공식 사진 15장
- Aurora members 6명 보강 · ワンダーウィード 天 members에 柏木あずさ 추가(5→6) · B/JeweL 별칭(B/Jewel·B/J𝐞w𝐞L)
- 초등학생 이하 멤버: 신규 팀 없음(팀 단위 보호 플래그 0) · EBiDAN TOKYO 별칭 행은 정본 privacyNotice 상속
- 커버리지 3,359 / 3,732 = 90.01% (빈 idol 373) · 팀 5,133 · 프로필 2,410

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

NONIDOL_HIGH = ("TNP", "吉田尚記")
AUTOSYNC_ARTIST = (
    "流田Project", "Nuz", "Parallel Frank(大阪)", "惡抱味", "アイリスアウト(新潟)", "mira&影わさび",
    "黒木隆弘", "啓太", "レミド", "優矢", "10ripeeee", "VoLCANO", "清水貴光",
)
ALIASES = (
    ("天海りん", "Aurora"),
    ("小夏ゆめ", "Aurora"),
    ("小宵ほたる", "Aurora"),
    ("想音みや(想﨑みや)", "Aurora"),
    ("愛月ぱう", "Aurora"),
    ("柑凪ゆうり", "Aurora"),
    ("桜木唯衣", "wonder channel"),
    ("佐々木りな", "wonder channel"),
    ("天瀬ひまり", "wonder channel"),
    ("寿春歌", "マリーメトロノーム*"),
    ("上花楓裏", "QUIN ARIA"),
    ("松岡ななせ", "QUIN ARIA"),
    ("森崎璃音", "さとりモンスター"),
    ("羽衣のん", "さとりモンスター"),
    ("柏木あずさ", "ワンダーウィード 天"),
    ("日向あいる", "MARUKADO"),
    ("EBiDAN TOKYO", "EBiDAN NEXT"),
)
EXTRA_ALIASES = (
    ("MILLION HEAVEN", "MILLION HEAVEN TOKYO"),
    ("Ui(アイドル)", "Ui"),
    ("蛍(アイドル)", "蛍"),
)
# 스캔 high 14행(13커버 팀 + canon 전용 さとりモンスター) + 추가 石田みなみ
NEWPROF = (
    "さとりモンスター", "Patisserie星城", "日川茉伊子", "B/JeweL", "水湊まり花", "久代梨奈", "山内つばさ",
    "植田碧麗", "黒川葉月", "しおたん", "山岸理子", "湯本亜美", "結城りな", "鈴木萌花", "石田みなみ",
)
CANON_ONLY = "さとりモンスター"
OFFICIAL_SITE_PHOTO = "鈴木萌花"
AURORA_MEMBERS = ("天海りん", "小夏ゆめ", "小宵ほたる", "想音みや", "愛月ぱう", "柑凪ゆうり")
PT_JA = "小学生メンバーのプライバシー保護のため、メンバー個人の写真とXリンクは掲載していません。"
PT_KO = "초등학생 멤버의 개인정보 보호를 위해 멤버 개인의 사진과 X 링크는 싣지 않습니다."
SNAPSHOT_SHA256 = {
    "2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round18NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_2(self):
        self.assertEqual(len(NONIDOL_HIGH), 2)
        self.assertEqual(tuple(idol.ROUND18_NON_IDOL_ARTIST), NONIDOL_HIGH)
        for n in NONIDOL_HIGH:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertIsNone(row.get("aliasOf"), n)

    def test_autosync_non_idol_artist_13(self):
        self.assertEqual(len(AUTOSYNC_ARTIST), 13)
        self.assertEqual(tuple(idol.ROUND18_AUTOSYNC_NON_IDOL_ARTIST), AUTOSYNC_ARTIST)
        for n in AUTOSYNC_ARTIST:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertIsNone(row.get("aliasOf"), n)
            self.assertIsNone(self.pby.get(k), n)

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_for_non_idol(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL_HIGH + AUTOSYNC_ARTIST}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())


class Round18AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def _check_alias(self, alias, canon):
        self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
        row = self.tby.get(NORM(alias))
        self.assertIsNotNone(row, alias)
        self.assertEqual(row.get("aliasOf"), canon, alias)
        self.assertIsNone(row.get("photo"), alias)
        cp = self.pby.get(NORM(canon))
        self.assertIsNotNone(cp, canon)
        self.assertIn(alias, cp.get("aliases") or [], alias)
        self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)

    def test_alias_high_17(self):
        self.assertEqual(len(ALIASES), 17)
        for alias, canon in ALIASES:
            self._check_alias(alias, canon)

    def test_extra_aliases(self):
        for alias, canon in EXTRA_ALIASES:
            self._check_alias(alias, canon)

    def test_bjewel_official_spelling_aliases(self):
        p = self.pby.get(NORM("B/JeweL"))
        self.assertIsNotNone(p)
        self.assertIn("B/Jewel", p.get("aliases") or [])
        self.assertIn("B/J𝐞w𝐞L", p.get("aliases") or [])
        self.assertEqual(idol.TEAM_ALIASES.get("B/Jewel"), "B/JeweL")
        self.assertEqual(idol.TEAM_ALIASES.get("B/J𝐞w𝐞L"), "B/JeweL")
        row = self.tby.get(NORM("B/Jewel"))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("name"), "B/Jewel")
        self.assertTrue(row.get("photo"))

    def test_ebidan_alias_inherits_privacy_notice(self):
        row = self.tby.get(NORM("EBiDAN TOKYO"))
        canon = self.pby.get(NORM("EBiDAN NEXT"))
        self.assertEqual(row.get("aliasOf"), "EBiDAN NEXT")
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(row.get("category"), "major")
        self.assertEqual((row.get("privacyNotice") or {}).get("ja"), PT_JA)
        self.assertEqual((row.get("privacyNotice") or {}).get("ko"), PT_KO)
        # 팀 단위 제외 플래그는 정본(EBiDAN NEXT)과 동일하게 없다 — 초등학생 개인 22명에게만 적용.
        self.assertIsNot(canon.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(row.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(row.get("excludeFromRanking"), True)
        self.assertIsNot(row.get("excludeFromPromotion"), True)
        self.assertEqual(sum(1 for m in canon.get("memberProfiles") or [] if m.get("excludeFromRanking") is True), 22)
        self.assertEqual(sum(1 for m in canon.get("memberProfiles") or [] if m.get("excludeFromPromotion") is True), 22)


class Round18NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_15_profiles_rows(self):
        self.assertEqual(len(NEWPROF), 15)
        self.assertEqual(len({NORM(n) for n in NEWPROF}), 15)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            links = p.get("links") or {}
            self.assertTrue(links.get("x", "").startswith("https://x.com/"), name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            if name == CANON_ONLY:
                self.assertIsNone(self.tby.get(NORM(name)), name)
                continue
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-30 22:19 자동싱크 포털 재수집으로 공연이 빠진 팀(日川茉伊子 등)은 팀 행이 없을 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            # 팀 DB 링크는 프로필 링크에 그대로 보존된다. 프로필에는 2026-12-30 SNS 발굴 반영으로
            # 빈칸(kind)이 더해질 수 있어(예: 山岸理子 instagram · 日川茉伊子 tiktok) 부분집합 관계로 확인한다.
            for k, u in (row.get("links") or {}).items():
                self.assertEqual(links.get(k), u, (name, k))
        # B/Jewel 행은 프로필 B/JeweL 과 같은 정규화 키로 직접 연결된다
        self.assertEqual(self.tby[NORM("B/Jewel")].get("links"), self.pby[NORM("B/JeweL")].get("links"))

    def test_photos_15(self):
        photos = []
        for name in NEWPROF:
            p = self.pby[NORM(name)]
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
            if name != CANON_ONLY and NORM(name) in self.tby:
                self.assertEqual(self.tby[NORM(name)].get("photo"), p["photo"], name)
            if name == OFFICIAL_SITE_PHOTO:
                self.assertEqual(p.get("photoSource"), "official_site", name)
                self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://www.stardust.co.jp/"), name)
            else:
                self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
                self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), name)
        self.assertEqual(len(set(photos)), 15)

    def test_no_minor_protection_flags_on_new_teams(self):
        # 라운드18 신규 15행(13커버 팀 + 石田みなみ + canon 전용 さとりモンスター)에는 초등학생 이하 멤버가 확인되지 않았다
        # → 팀 단위 보호 플래그 없음 · 개인 X·사진(memberProfiles)도 넣지 않음.
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(p.get("excludeFromRanking"), True, name)
            self.assertIsNot(p.get("excludeFromPromotion"), True, name)
            self.assertIsNone(p.get("privacyNotice"), name)
            self.assertFalse(p.get("memberProfiles"), name)
            row = self.tby.get(NORM(name))
            if row is not None and not row.get("aliasOf"):
                self.assertIsNot(row.get("hidePhotosAndMemberX"), True, name)
                self.assertIsNot(row.get("excludeFromRanking"), True, name)
                self.assertIsNot(row.get("excludeFromPromotion"), True, name)
                self.assertIsNone(row.get("privacyNotice"), name)

    def test_members_and_canon_fixes(self):
        aur = self.pby[NORM("Aurora")]
        self.assertEqual(aur.get("members"), list(AURORA_MEMBERS))
        self.assertEqual(aur.get("memberCount"), 6)
        self.assertEqual(len(aur.get("membersKo") or []), 6)
        ww = self.pby[NORM("ワンダーウィード 天")]
        self.assertEqual(ww.get("members"), ["悠月れいあ", "羽根ことみ", "千堂すずか", "東雲しおり", "白川ゆめか", "柏木あずさ"])
        self.assertEqual(ww.get("memberCount"), 6)
        self.assertEqual(len(ww.get("membersKo") or []), 6)
        self.assertEqual([m["name"] for m in ww.get("memberProfiles") or []], ww["members"])
        self.assertIn("現在6人で活動中", ww.get("bioJa") or "")
        wrow = self.tby[NORM("ワンダーウィード 天")]
        self.assertEqual(len(wrow.get("memberProfiles") or []), 6)
        self.assertIn("柏木あずさ", wrow.get("members") or [])
        sm = self.pby[NORM("さとりモンスター")]
        self.assertEqual(sm.get("members"), ["三栗なの", "空中つき", "高橋あず", "森崎璃音", "羽衣のん"])
        self.assertEqual(sm.get("memberCount"), 5)
        pt = self.pby[NORM("Patisserie星城")]
        self.assertEqual(pt.get("members"), ["星羽心藍", "城下まち子"])
        self.assertEqual(pt.get("memberCount"), 2)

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
        self.assertEqual(len(rows), 2623)
        self.assertNotIn("twitter.com/", text)


class Round18CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round18(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드18 병합 후(기준 origin/main 4d0db759): 팀 5,130 · idol 3,732 · 커버 3,359 = 90.01% · 빈 idol 373 · 프로필 2,410.
        # 2026-12-30 20:13 JST 자동싱크 뒤: 팀 5,143 · idol 3,742 · 커버 3,359 = 89.76% · 빈 idol 383 · artist 1,340 · artist(category) 1,150.
        #  자동 수집에 따라 매일 달라지는 팀·커버리지 수치는 하한·상한만 고정하고, 라운드가 만든 값은 정확히 본다.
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
            if name != CANON_ONLY:
                row = self.tby.get(NORM(name))
                if row is None:
                    # 2026-12-30 22:19 자동싱크 포털 재수집으로 공연이 빠진 팀(日川茉伊子 등)은 팀 행이 없을 수 있다 — 프로필은 보존.
                    self.assertIn(NORM(name), self.pby, name)
                    continue
                self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        for alias, canon in ALIASES + EXTRA_ALIASES:
            self.assertEqual(self.tby[NORM(alias)].get("aliasOf"), canon, alias)

    def test_ranking_untouched_except_wonderweed_membercount(self):
        self.assertEqual(self.mf["counts"]["members"], 7303)
        self.assertEqual(self.mf["counts"]["teams"], 1555)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8110)
        self.assertEqual(self.mf["counts"]["totalMembers"], 8110)
        self.assertEqual(self.mf["counts"]["partialTeams"], 147)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1408)
        self.assertEqual(self.mf["coverage"]["ratio"], round(7414 / 8110.0, 4))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6744,
                                                 "teamsMajor": 59, "teamsUnderground": 1496})
        ww = next(t for t in self.mf["teams"] if t["name"] == "ワンダーウィード 天")
        self.assertEqual(ww["memberCount"], 6)
        # 2027-01-02 유키 T-460 확인으로 柏木あずさ X 편입 → countedMembers 5→6 · partial True→False
        self.assertEqual(ww["countedMembers"], 6)
        self.assertIs(ww["partial"], False)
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
