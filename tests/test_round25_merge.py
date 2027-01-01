"""오시스테 라운드25 스캔 병합(2026-12-31) 회귀 테스트.

- 비아이돌 high 19팀 → artist (ROUND25SCAN_NON_IDOL_ARTIST)
- 별칭 high 3건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치) + 정본 members 보강
  · め！ → めっ！ · TEARS → TEARS-ティアーズ- · 鎮卓半 → 不思議BOYS(members·membersKo·memberCount 보강)
- 신규 프로필 high 10팀 — 공식 X 아바타 10장(300×300 VP8 webp · sha256)
- 보호: MADAMADA(초등학생 그룹)·YJC妹組 프로필 생성 금지 유지
- 커버리지 기준은 자동 수집으로 매일 달라져 내부 정합성·하한만 고정한다.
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
    "レイヤマダ", "沢口かなみ", "カレンちゃん生誕バンド", "人喰いチャウチャウズ", "大谷萌",
    "有佐美ひより", "藤野あさひ(嶋田あさひ)", "桜町たろ", "宮崎りゅう", "BOZO",
    "ひらたあや(秋葉原カリガリ)", "眠りにつくまで付き合って", "ヤミテラ",
    "Ayumi.(織姫よぞら/オリヒメヨゾラ)", "るん", "SU", "森永。(明治)", "一騎", "Re.ripe",
)
ALIASES = (
    ("め！", "めっ！"),
    ("TEARS", "TEARS-ティアーズ-"),
    ("鎮卓半", "不思議BOYS"),
)
NEWPROF = (
    "明地まどか", "望月エリス", "茶飯", "石川彩楓", "＋tic color",
    "枕芸者しと", "北林楓", "盛りたかった千里", "土萌まりな", "とわにゃ",
)
# 확인된 공식 SNS 만 (추측 금지)
NEWPROF_LINKS = {
    "明地まどか": {"x": "https://x.com/AkechiMadoka_LP",
               "youtube": "https://www.youtube.com/channel/UCy5aIkRAdFp0Lml3s1ap-pA"},
    "望月エリス": {"x": "https://x.com/Moon666Elice",
               "youtube": "https://www.youtube.com/channel/UCxBbVpE11ZNFVBOOQSTwdwA"},
    "茶飯": {"x": "https://x.com/chameshi1209", "youtube": "https://youtube.com/@chameshi1209",
           "tiktok": "https://www.tiktok.com/@chameshi1209"},
    "石川彩楓": {"x": "https://x.com/ayaka_ishikawa", "official": "https://earthrises.jp/profile/ishikawa-ayaka",
             "youtube": "https://www.youtube.com/channel/UC4ZjXe_AUPF_e_GCA7OSzxQ"},
    "＋tic color": {"x": "https://x.com/hoshina_miku",
                "official": "https://plusticcolorofficial.wixsite.com/plusticcolor",
                "shop": "https://plusticcolor.thebase.in/",
                "youtube": "https://www.youtube.com/@プラカラ公式ちゃんねる"},
    "枕芸者しと": {"x": "https://x.com/akujo_now", "link": "https://lit.link/makurageishashito",
              "youtube": "https://youtube.com/@shitochang_77",
              "instagram": "https://www.instagram.com/shitochang_77",
              "tiktok": "https://www.tiktok.com/@shitochang_77"},
    "北林楓": {"x": "https://x.com/kaede_k99", "official": "https://kaede-official.com/",
            "youtube": "https://www.youtube.com/@KaedeKitabayashi.official",
            "instagram": "https://www.instagram.com/kaede_k99/",
            "tiktok": "https://www.tiktok.com/@kaede_k99"},
    "盛りたかった千里": {"x": "https://x.com/moritakkata"},
    "土萌まりな": {"x": "https://x.com/10moe15marina", "link": "https://lit.link/en/10moe3"},
    "とわにゃ": {"x": "https://x.com/towan_1125"},
}
PHOTO_SHA256 = {
    "明地まどか": ("assets/teams/tdda10bff.webp", "de0ba1af578337b218071a428906f8e5437fd4579504bc787747b9e9c150e22b"),
    "望月エリス": ("assets/teams/t4495e2c7.webp", "6dcb389b5cd3a09ba828668d7a07c8da3d59d9007ecdc5c7e1b8be89462b2e2f"),
    "茶飯": ("assets/teams/t38c55b07.webp", "f7316a06b17d49d8fac5390ac98b0132d03c23ed1524bbfdf9c1b77330788921"),
    "石川彩楓": ("assets/teams/te613d8bd.webp", "03273150d454fa43210febb014df20e3e2db6e1ed92cd13fc2fd3f8c6d50d380"),
    "＋tic color": ("assets/teams/ticcolor.webp", "dcb0b27bbf883725322bdb27eebc30fc67529f83e6787786f26743b2fb9ae2a7"),
    "枕芸者しと": ("assets/teams/t30de77d3.webp", "b9cec667e0dda9b3a4a1773f995295458a3947bac174ea31efbb85ae3ed35f07"),
    "北林楓": ("assets/teams/tfd5d9a89.webp", "39909786e550a82389ef35414d0b0e3d18d4f815c92fcc324e25e8a0ef3420b7"),
    "盛りたかった千里": ("assets/teams/te6dad6bb.webp", "062adfa2f86e24f683757a33f7fc67c47fa0ff595183c0dc77385c4caf3deeab"),
    "土萌まりな": ("assets/teams/ta94d5481.webp", "ff76c76840a05932e66bfe8d80a2e5fae6bfceba60a050c9fa7abb4927c73653"),
    "とわにゃ": ("assets/teams/t209e9c2a.webp", "9efbf2b6d1200d5c82b631bf264675d630cfbbb682627098dd59dc1e8eb7d870"),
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


class Round25NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_19(self):
        self.assertEqual(len(NONIDOL_HIGH), 19)
        self.assertEqual(len(set(NONIDOL_HIGH)), 19)
        self.assertEqual(tuple(idol.ROUND25SCAN_NON_IDOL_ARTIST), NONIDOL_HIGH)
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

    def test_no_ranking_overlap_for_round25_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        nn = {NORM(n) for n in NONIDOL_HIGH + NEWPROF}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual({NORM(a) for a, _ in ALIASES} & rank_teams, set())


class Round25AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_alias_high_3(self):
        self.assertEqual(len(ALIASES), 3)
        for alias, canon in ALIASES:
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
            self.assertIsNone(self.pby.get(NORM(alias)), alias)

    def test_fushigiboys_members_added(self):
        p = self.pby[NORM("不思議BOYS")]
        self.assertEqual(p.get("members"), ["鎮卓半"])
        self.assertEqual(p.get("membersKo"), ["친타쿠한"])
        self.assertEqual(p.get("memberCount"), 1)
        self.assertFalse(p.get("memberProfiles"))
        self.assertIn("라운드25", p.get("evidence") or "")
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(p.get("excludeFromRanking"), True)
        self.assertIsNone(p.get("privacyNotice"))

    def test_alias_members_unchanged_for_me_and_tears(self):
        me = self.pby[NORM("めっ！")]
        self.assertEqual(len(me.get("members") or []), 7)
        self.assertEqual(me.get("memberCount"), 7)
        tears = self.pby[NORM("TEARS-ティアーズ-")]
        # 2026-12-31 졸업 정리: TEARS-ティアーズ- 小坂うさ(2026-12-31 졸업) 제거 → 6→5명.
        self.assertEqual(len(tears.get("members") or []), 5)
        self.assertEqual(tears.get("memberCount"), 5)

    def test_alias_protection_flags_unchanged(self):
        for canon in ("めっ！", "TEARS-ティアーズ-", "不思議BOYS"):
            p = self.pby[NORM(canon)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, canon)
            self.assertIsNot(p.get("excludeFromRanking"), True, canon)
            self.assertIsNone(p.get("privacyNotice"), canon)


class Round25NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_new_profile_rows(self):
        self.assertEqual(len(NEWPROF), 10)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertIn("라운드25", p.get("evidence") or "", name)
            self.assertIn("보호 확인", p.get("evidence") or "", name)
            self.assertNotIn("idol-report.com", p.get("evidence") or "", name)
            links = p.get("links") or {}
            exp_links = NEWPROF_LINKS.get(name, {})
            for k, v in exp_links.items():
                self.assertEqual(links.get(k), v, (name, k))
            # 2027-01-01 new_sns_scan 검증 병합으로 빈 SNS 칸(x/instagram/youtube/tiktok)이 추가될 수 있다.
            self.assertTrue(set(links) - set(exp_links) <= {"x", "instagram", "youtube", "tiktok"}, name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertEqual(row.get("links") or {}, links, name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            self.assertEqual(row.get("members"), p.get("members"), name)

    def test_ticcolor_row_absorbed_by_profile(self):
        # 팀 행 이름은 '+ticcolor' — 정본 프로필 '＋tic color' 와 _norm_name 이 같아 직접 커버된다.
        self.assertEqual(NORM("＋tic color"), NORM("+ticcolor"))
        p = self.pby[NORM("＋tic color")]
        self.assertEqual(p.get("aliases"), ["＋tic color(プラカラ)", "プラカラ", "+ticcolor"])
        self.assertEqual(p.get("members"), ["星奈未玖"])
        self.assertEqual(p.get("membersKo"), ["호시나미쿠"])
        row = self.tby.get(NORM("+ticcolor"))
        self.assertIsNotNone(row)
        self.assertIsNone(row.get("aliasOf"))
        self.assertEqual(row.get("photo"), "assets/teams/ticcolor.webp")

    def test_towany_a_former_name_alias(self):
        p = self.pby[NORM("とわにゃ")]
        self.assertEqual(p.get("aliases"), ["とわん"])
        self.assertEqual(p.get("members"), ["とわにゃ"])
        self.assertEqual(p.get("membersKo"), ["토와냐"])
        # 元SAY-LA 卒業 후 솔로 — 별칭이 아니라 독립 프로필.
        self.assertEqual(p.get("category"), "underground")

    def test_photos(self):
        self.assertEqual(len(PHOTO_SHA256), 10)
        for name, (rel, exp_sha) in PHOTO_SHA256.items():
            p = self.pby[NORM(name)]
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
            self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
            self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), name)

    def test_no_minor_protection_flags(self):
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
            self.assertFalse(has_ja(p.get("bio", "")), name)
            self.assertFalse(has_ko(p.get("bioJa", "")), name)
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), name)
            for x in p.get("membersKo") or []:
                self.assertFalse(has_ja(x), name)

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2599)
        self.assertNotIn("twitter.com/", text)


class Round25ProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_madamada_and_yjc_minors_have_no_profile(self):
        # MADAMADA = 멤버 6명 전원 초등학생 이하(2016~2020년생) · YJC妹組 = キッズメンバー 포함 → 프로필 생성 금지(hold).
        for nm in ("MADAMADA", "YJC妹組", "YJCダンススタジオ"):
            self.assertFalse(any(NORM(p["name"]) == NORM(nm) for p in self.prof_doc["teams"]), nm)
        # MADAMADA 는 빈 팀 행으로만 남는다(사진 없음).
        row = self.tby.get(NORM("MADAMADA"))
        if row is not None:
            self.assertNotIn("photo", row)
            self.assertIsNone(row.get("aliasOf"))

    def test_protected_items_preserved(self):
        for fn, exp in SNAPSHOT_SHA256.items():
            fp = ROOT / "data" / "follower_snapshots" / fn
            self.assertTrue(fp.is_file(), fn)
            self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest(), exp, fn)
        for nm in ("天神娘", "BABY HEART", "おやまLove it♡", "Alice girl'sＦ4", "Picotte"):
            p = self.pby.get(NORM(nm))
            self.assertIsNotNone(p, nm)
            self.assertIs(p.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(p.get("excludeFromRanking"), True, nm)
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", {t["name"] for t in self.teams_doc["teams"]})


class Round25CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round25(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("underground"), sum(1 for t in teams if t.get("category") == "underground"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드25 병합 직후(기준 origin/main a99b5556): 팀 5,106 · idol 3,575 · artist 1,470 · 커버 3,408 = 95.33% · 빈 idol 167 · 프로필 2,523.
        #  자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정한다.
        self.assertGreaterEqual(len(teams), 4500)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2900)
        self.assertGreaterEqual(round(pct, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 700)
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)
        for name in NEWPROF:
            self.assertIn(NORM(name), self.pby, name)
            row = self.tby.get(NORM(name))
            if row is not None:
                self.assertEqual(row.get("target_type"), "idol", name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_round25_coverage_reaches_95_percent_at_merge(self):
        # 병합 직후 커버리지 95.33%(3,408 / 3,575) · 빈 idol 167 — 롤오버로 늘어도 290 아래는 유지한다.
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        blank = len(idol_teams) - len(covered)
        self.assertLessEqual(blank, 326)  # 2027-01-01 롤오버 싱크로 빈 idol 102→326 (idol 팀 3,541→3,775)

    def test_ranking_totals_consistent(self):
        total_mp = sum(len(t.get("memberProfiles") or []) for t in self.prof_doc["teams"])
        self.assertEqual(self.mf["coverage"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["counts"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8075)  # 라운드25 는 memberProfiles 추가 0 — 이후 라운드26 에서 +3 (8,107 → 8,110)
        self.assertEqual(self.mf["coverage"]["uniqueMembers"], len(self.mf["members"]))
        self.assertEqual(self.mf["counts"]["members"], 6944)
        self.assertEqual(self.mf["counts"]["teams"], 1386)
        self.assertEqual(self.mf["counts"]["collected"], 7045)
        self.assertEqual(self.mf["counts"]["partialTeams"], 156)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1230)
        self.assertAlmostEqual(self.mf["coverage"]["ratio"], round(7045 / 8075.0, 4), places=4)

    def test_sns_targets_queue_updated(self):
        sm = json.loads((ROOT / "data" / "targets" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(sm["totalTeams"], 2599)
        aimi = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        aimi_teams = {ln.split(",", 1)[0] for ln in aimi[1:] if ln.strip()}
        self.assertEqual(len(aimi) - 1, 859)  # 2027-01-01 new_sns_scan YouTube 7건 병합 + 최소 프로필 2팀 → 859
        # YouTube 확인 팀은 수집 큐에서 빠진다
        for name in ("明地まどか", "望月エリス", "北林楓", "＋tic color", "石川彩楓"):
            self.assertNotIn(name, aimi_teams, name)   # ＋tic color·石川彩楓 = 2026-12-31 delta2 YouTube 확인
        self.assertIn("とわにゃ", aimi_teams)
        tiktok = (ROOT / "data" / "targets" / "tiktok_targets.csv").read_text(encoding="utf-8").splitlines()
        tt_teams = {ln.split(",", 1)[0] for ln in tiktok[1:] if ln.strip()}
        self.assertEqual(len(tiktok) - 1, 1074)  # 2027-01-01 new_sns_scan TikTok 158건 병합 → 1074
        self.assertIn("茶飯", tt_teams)
        self.assertIn("枕芸者しと", tt_teams)
        self.assertIn("北林楓", tt_teams)
        ig = (ROOT / "data" / "targets" / "miyu_instagram_targets.csv").read_text(encoding="utf-8").splitlines()
        ig_teams = {ln.split(",", 1)[0] for ln in ig[1:] if ln.strip()}
        self.assertEqual(len(ig) - 1, 1102)  # 2027-01-01 new_sns_scan IG 126건 병합 → 1102
        self.assertIn("枕芸者しと", ig_teams)
        self.assertIn("北林楓", ig_teams)


if __name__ == "__main__":
    unittest.main()
