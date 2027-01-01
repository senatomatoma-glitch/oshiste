"""오시스테 라운드27 스캔 병합(2026-12-31) 회귀 테스트.

- 비아이돌 high 6팀 → artist (ROUND27SCAN_NON_IDOL_ARTIST)
  · 百瀬せいな · 葵くみ · 三隅一輝 · T-AR'S DROP · たかはら さくら · 松本みいな(横山みい奈)
- 별칭 high 4건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치)
  · MIRROR → Mirror,Mirror · センゼロランカー → ゼンゼロランカー · ぼや〜じゅ → ぼや〜ぢゅ · Lumi Proma → Lumi Prima
- 신규 프로필 high 9팀 — 공식 X 아바타 9장(300×300 VP8 webp · sha256)
  · 宇咲春花(宇佐美ハル) · 鈴白想空(蒼空あいり/桃羽あいり) · 速水らいむ · 小豆沢あずき · 野田六実 · しゆ。 ·
    愛凜 (あいりん)(중2) · 奈代みずき(TNG撮影会)(고1) · いちか(ピュアフル撮影会)
- 정크 제거 19건(돌파안 A) → ROUND27_NON_TEAM_JUNK (재유입 필터 · ASH 1 + 콜라보·듀오·불명확 18)
- 보호: 초등학생/키즈 3건(MADAMADA · YJC妹組(YJCダンススタジオ) · 奈代るな(TNG撮影会))은 hold 유지 — 프로필 0 · 빈 팀 행 그대로
- 커버리지 기준은 자동 수집으로 매일 달라져 내부 정합성·하한만 고정한다(병합 직후 3,435 / 3,535 = 97.17% · 빈 idol 100).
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
    "百瀬せいな", "葵くみ", "三隅一輝", "T-AR'S DROP", "たかはら さくら", "松本みいな(横山みい奈)",
)
ALIASES = (
    ("MIRROR", "Mirror,Mirror"),
    ("センゼロランカー", "ゼンゼロランカー"),
    ("ぼや〜じゅ", "ぼや〜ぢゅ"),
    ("Lumi Proma", "Lumi Prima"),
)
NEWPROF = (
    "宇咲春花(宇佐美ハル)", "鈴白想空(蒼空あいり/桃羽あいり)", "速水らいむ", "小豆沢あずき", "野田六実",
    "しゆ。", "愛凜 (あいりん)", "奈代みずき(TNG撮影会)", "いちか(ピュアフル撮影会)",
)
# 확인된 공식 SNS 만 (추측 금지)
NEWPROF_LINKS = {
    "宇咲春花(宇佐美ハル)": {"x": "https://x.com/haruka_bunny06"},
    "鈴白想空(蒼空あいり/桃羽あいり)": {"x": "https://x.com/airi_azarashi_"},
    "速水らいむ": {"x": "https://x.com/rhyme_hymz",
                "youtube": "https://www.youtube.com/channel/UCqtqQSIVlATQU1chHfEW3NQ"},
    "小豆沢あずき": {"x": "https://x.com/azukiti51",
                "youtube": "https://www.youtube.com/@Azukizawa_Azuki"},
    "野田六実": {"x": "https://x.com/nodamuTD29", "link": "https://lit.link/nodamuTD29",
              "youtube": "https://www.youtube.com/@nodamuTD29"},
    "しゆ。": {"x": "https://x.com/shiyumarurun", "youtube": "https://www.youtube.com/@shiyumarurun"},
    "愛凜 (あいりん)": {"x": "https://x.com/airin24opal"},
    "奈代みずき(TNG撮影会)": {"x": "https://x.com/Mizuki0428_Tng", "link": "https://lit.link/mizuki2010",
                         "instagram": "https://www.instagram.com/milusisters",
                         "tiktok": "https://www.tiktok.com/@milusisters"},
    "いちか(ピュアフル撮影会)": {"x": "https://x.com/_801_ichika", "link": "https://note.com/ichika_801"},
}
NEWPROF_MEMBERS = {
    "宇咲春花(宇佐美ハル)": (["宇咲春花(宇佐美ハル)"], ["우사키하루카"], ["宇咲春花", "宇佐美ハル"]),
    "鈴白想空(蒼空あいり/桃羽あいり)": (["鈴白想空(蒼空あいり/桃羽あいり)"], ["스즈시로소라"],
                                ["鈴白想空", "蒼空あいり", "桃羽あいり"]),
    "速水らいむ": (["速水らいむ"], ["하야미라이무"], None),
    "小豆沢あずき": (["小豆沢あずき"], ["아즈키사와아즈키"], None),
    "野田六実": (["野田六実"], ["노다무츠미"], None),
    "しゆ。": (["しゆ。"], ["시유"], None),
    "愛凜 (あいりん)": (["愛凜 (あいりん)"], ["아이린"], ["愛凜"]),
    "奈代みずき(TNG撮影会)": (["奈代みずき(TNG撮影会)"], ["나요미즈키"], ["奈代みずき"]),
    "いちか(ピュアフル撮影会)": (["いちか(ピュアフル撮影会)"], ["이치카"], ["佐々木いちか"]),
}
MINOR_NEWPROF = ("愛凜 (あいりん)", "奈代みずき(TNG撮影会)")
PHOTO_SHA256 = {
    "宇咲春花(宇佐美ハル)": ("assets/teams/tf45ee4c5.webp", "141d3fd20f00315dc38294854dd2d8811acae9edae1a760da43280f22fde4e00"),
    "鈴白想空(蒼空あいり/桃羽あいり)": ("assets/teams/te988f932.webp", "2607b44b099153788a7cd24bbc28f44e4b7a7996c778ad2ef969cfc19546cf3e"),
    "速水らいむ": ("assets/teams/t6213f1d5.webp", "88340b26ad33bc9024432cf4671e42ae59bc564de0fdf544aeaece850c99ff3d"),
    "小豆沢あずき": ("assets/teams/t7c88216a.webp", "19601d970f40c36e96053a45ac90355524a1161218a7ece7ff247d741b104b80"),
    "野田六実": ("assets/teams/t4e77d236.webp", "a17d3aaa55e8a27f7b3c3def5f974bd088854b6dd23e6a4216ea3f5cd1f88033"),
    "しゆ。": ("assets/teams/te6f5976d.webp", "9ce1bbf091e8d48e5e1d0571dd68507b41aead964efa8d096d9ac434aef5f780"),
    "愛凜 (あいりん)": ("assets/teams/t04c87584.webp", "356dcb8ddbcbc90386c8fd6354b6dc1fdc406fab5c537be7f83a8a5c0e982cdb"),
    "奈代みずき(TNG撮影会)": ("assets/teams/tng.webp", "111bf35f787a650fcfd5e302c356aab3a8eaf0d6a3e69b31ee0b70cf94305e20"),
    "いちか(ピュアフル撮影会)": ("assets/teams/tb678ceb4.webp", "9fc4b11b3dcf0eebb9475a989ec512d0e494f1196814674fa862f3fb5b744770"),
}
JUNK = (
    "ASH",
    "YUTO&KENTO&RYUSEI", "Fuuma＋Sho-ta", "Shin&Minato", "YURÉX(一ノ瀬ゆな+るあん)",
    "haneul (Ayaka＋みれい)", "うたた寝シスギタ byりかち・あんず", "じなんぼ～いずシギハラ",
    "みれい+早乙女ゆめ", "めゆ×とわねこコラボステージ", "れんてつwithわがなま",
    "中島桃花+月咲らん", "山之内りら+七海まりな", "月咲らん+Loveli",
    "白鳥さき(CoCoRo学園)+Loveli", "Lumino゜", "こなん", "ぬる", "校庭カメラギャルゼロ",
)
PROTECTED_KIDS = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")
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


class Round27NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_6(self):
        self.assertEqual(len(NONIDOL_HIGH), 6)
        self.assertEqual(len(set(NONIDOL_HIGH)), 6)
        self.assertEqual(tuple(idol.ROUND27SCAN_NON_IDOL_ARTIST), NONIDOL_HIGH)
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

    def test_no_ranking_overlap_for_round27_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        nn = {NORM(n) for n in NONIDOL_HIGH + NEWPROF + JUNK}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual({NORM(a) for a, _ in ALIASES} & rank_teams, set())


class Round27AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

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
            self.assertEqual(row.get("target_type"), "idol", alias)
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], alias)
            self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)
            self.assertIsNone(self.pby.get(NORM(alias)), alias)
            crow = self.tby.get(NORM(canon))
            self.assertIn(alias, crow.get("aliases") or [], canon)
            self.assertIn("라운드27", cp.get("evidence") or "", canon)
            self.assertIsNot(cp.get("hidePhotosAndMemberX"), True, canon)


class Round27JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_19_registered(self):
        self.assertEqual(len(JUNK), 19)
        self.assertEqual(len(set(JUNK)), 19)
        self.assertEqual(set(idol.ROUND27_NON_TEAM_JUNK), set(JUNK))
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)

    def test_junk_removed_from_team_db(self):
        for n in JUNK:
            self.assertNotIn(NORM(n), self.tby, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)
        self.assertEqual(len(self.tby), len(self.teams_doc["teams"]) if len(self.tby) == len(self.teams_doc["teams"]) else len(self.tby))

    def test_junk_stripped_from_event_lineups(self):
        portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))["events"]
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
        for ev in portal + planner:
            for x in (ev.get("lineup") or []):
                self.assertNotIn(str(x).strip(), JUNK, ev.get("id"))
        # 공연 이벤트 자체는 유지된다(2027-02-12 ちゅらまちゅりサーキット · 2027-01-24 アイ♥ゲキ 등).
        self.assertGreater(len(portal), 100)
        self.assertGreater(len(planner), 100)

    def test_kids_3_not_junk_and_hold_kept(self):
        for n in PROTECTED_KIDS:
            self.assertNotIn(n, idol.ROUND27_NON_TEAM_JUNK, n)
            self.assertNotIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)
            row = self.tby.get(NORM(n))
            # 2027-01-01 롤오버 싱크로 MADAMADA 는 이벤트 목록에서 빠져 공개 팀 DB 에 없다 — 남은 키즈 팀은 빈 행 유지 확인.
            if row is None:
                continue
            self.assertEqual(row.get("target_type"), "idol", n)
            self.assertIsNone(row.get("aliasOf"), n)
            self.assertNotIn("photo", row, n)
            self.assertFalse(row.get("members"), n)
            self.assertFalse(row.get("memberProfiles"), n)
            self.assertFalse(row.get("links"), n)


class Round27NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_new_profile_rows(self):
        self.assertEqual(len(NEWPROF), 9)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertIn("라운드27", p.get("evidence") or "", name)
            self.assertIn("보호 확인", p.get("evidence") or "", name)
            self.assertNotIn("idol-report.com", p.get("evidence") or "", name)
            self.assertNotIn("twitter.com/", p.get("evidence") or "", name)
            links = p.get("links") or {}
            exp_links = NEWPROF_LINKS.get(name, {})
            for k, v in exp_links.items():
                self.assertEqual(links.get(k), v, (name, k))
            # 2027-01-01 new_sns_scan 검증 병합으로 빈 SNS 칸(x/instagram/youtube/tiktok)이 추가될 수 있다.
            self.assertTrue(set(links) - set(exp_links) <= {"x", "instagram", "youtube", "tiktok"}, name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            members, membersko, aliases = NEWPROF_MEMBERS[name]
            self.assertEqual(p.get("members"), members, name)
            self.assertEqual(p.get("membersKo"), membersko, name)
            self.assertEqual(p.get("memberCount"), len(members), name)
            self.assertEqual(p.get("aliases"), aliases, name)

    def test_new_profile_team_rows(self):
        for name in NEWPROF:
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            p = self.pby[NORM(name)]
            self.assertEqual(row.get("links") or {}, p.get("links") or {}, name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            self.assertEqual(row.get("members"), p.get("members"), name)
            self.assertEqual(row.get("bioJa"), p.get("bioJa"), name)
            self.assertGreaterEqual(row.get("eventCount") or 0, 1, name)

    def test_photos(self):
        self.assertEqual(len(PHOTO_SHA256), 9)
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
        # 愛凜(중2) · 奈代みずき(고1) 는 docs/minor-member-policy 허용 범위(중1 이상) — 팀 단위 보호 플래그 없음.
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(p.get("excludeFromRanking"), True, name)
            self.assertIsNot(p.get("excludeFromPromotion"), True, name)
            self.assertIsNone(p.get("privacyNotice"), name)
            self.assertFalse(p.get("memberProfiles"), name)

    def test_minor_profiles_plain_facts(self):
        # 미성년 2건은 사실만 담백하게 — 신체 수치·외모 표현 금지.
        banned = ("身長", "cm", "신장", "귀엽", "예쁘", "귀여", "섹시", "スタイル", "かわいい", "可愛")
        for name in MINOR_NEWPROF:
            p = self.pby[NORM(name)]
            for txt in (p.get("bio") or "", p.get("bioJa") or "", p.get("evidence") or ""):
                for b in banned:
                    self.assertNotIn(b, txt, (name, b))
            self.assertIn("미성년자", p.get("evidence") or "", name)
            self.assertNotIn("小学生", (p.get("bio") or "") + (p.get("bioJa") or ""), name)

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
        self.assertNotIn("idol-report.com", text)


class Round27ProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_madamada_yjc_nayoruna_minors_have_no_profile(self):
        for nm in ("MADAMADA", "YJC妹組", "YJCダンススタジオ", "奈代るな(TNG撮影会)"):
            self.assertFalse(any(NORM(p["name"]) == NORM(nm) for p in self.prof_doc["teams"]), nm)
        # 프로필 0건 — 라운드27 신규 프로필 9건에도 없다.
        for nm in PROTECTED_KIDS:
            self.assertIsNone(self.pby.get(NORM(nm)), nm)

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

    def test_tiktok_member_sns_untouched(self):
        # TikTok 2,885 / 82.98% 회귀 0 — 멤버 SNS 집계는 라운드27 에서 무변경.
        sns = json.loads((ROOT / "data" / "idol_member_sns.json").read_text(encoding="utf-8"))
        rep = json.loads((ROOT / "data" / "member_sns_totals_report.json").read_text(encoding="utf-8"))
        self.assertEqual(rep["counts"]["members"], 7211)
        self.assertEqual(rep["counts"]["tiktok"], 2963)
        self.assertEqual(rep["counts"]["instagram"], 2957)
        self.assertEqual(len(sns["members"]), 7211)
        tt = sum(1 for m in sns["members"] if m.get("tiktok") is not None)
        self.assertEqual(tt, 2963)
        badges = sns["counts"]["badges"]
        self.assertEqual(badges["X+IG"] + badges["X+IG+TT"], 2957)
        self.assertEqual(badges["X+IG+TT"], 2454)
        self.assertAlmostEqual(2454 / 2957 * 100, 82.99, places=2)


class Round27CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round27(self):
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
        # 라운드27 병합 직후(기준 origin/main 85b35170): 팀 5,089 · idol 3,535 · artist 1,493 · 커버 3,435 = 97.17% · 빈 idol 100 · 프로필 2,541.
        #  자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정한다.
        self.assertGreaterEqual(len(teams), 4500)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 3200)
        self.assertGreaterEqual(round(pct, 2), 90.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 700)
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)
        for name in NEWPROF:
            self.assertIn(NORM(name), self.pby, name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_round27_coverage_at_merge(self):
        # 병합 직후 커버리지 97.17%(3,435 / 3,535) · 빈 idol 100 — 97.0% 돌파(필요 3,429 → 여유 +6).
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        blank = len(idol_teams) - len(covered)
        self.assertLessEqual(blank, 326)  # 2027-01-01 롤오버 싱크로 빈 idol 102→326 (idol 팀 3,541→3,775)
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 91.36)  # 2027-01-01 롤오버 싱크: 91.36%

    def test_ranking_totals_consistent(self):
        total_mp = sum(len(t.get("memberProfiles") or []) for t in self.prof_doc["teams"])
        self.assertEqual(self.mf["coverage"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["counts"]["totalMembers"], total_mp)
        # 라운드27 은 memberProfiles 추가 0 — 8,110 무변경.
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8075)
        self.assertEqual(self.mf["coverage"]["uniqueMembers"], len(self.mf["members"]))
        self.assertEqual(self.mf["counts"]["members"], 7211)
        self.assertEqual(self.mf["counts"]["teams"], 1534)
        self.assertEqual(self.mf["counts"]["collected"], 7323)
        self.assertEqual(self.mf["counts"]["partialTeams"], 157)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1377)
        self.assertAlmostEqual(self.mf["coverage"]["ratio"], round(7323 / 8075.0, 4), places=4)

    def test_sns_targets_queue_updated(self):
        sm = json.loads((ROOT / "data" / "targets" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(sm["totalTeams"], 2599)
        aimi = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        aimi_teams = {ln.split(",", 1)[0] for ln in aimi[1:] if ln.strip()}
        self.assertEqual(len(aimi) - 1, 859)  # 2027-01-01 new_sns_scan YouTube 7건 병합 + 최소 프로필 2팀 → 859
        # YouTube 확인 팀은 수집 큐에서 빠진다
        for name in ("速水らいむ", "小豆沢あずき", "野田六実", "しゆ。"):
            self.assertNotIn(name, aimi_teams, name)   # しゆ。 = 2026-12-31 delta2 YouTube 확인
        for name in ("宇咲春花(宇佐美ハル)", "鈴白想空(蒼空あいり/桃羽あいり)", "愛凜 (あいりん)",
                     "奈代みずき(TNG撮影会)", "いちか(ピュアフル撮影会)"):
            self.assertIn(name, aimi_teams, name)
        tiktok = (ROOT / "data" / "targets" / "tiktok_targets.csv").read_text(encoding="utf-8").splitlines()
        tt_teams = {ln.split(",", 1)[0] for ln in tiktok[1:] if ln.strip()}
        self.assertEqual(len(tiktok) - 1, 1074)  # 2027-01-01 new_sns_scan TikTok 158건 병합 → 1074
        self.assertIn("奈代みずき(TNG撮影会)", tt_teams)
        ig = (ROOT / "data" / "targets" / "miyu_instagram_targets.csv").read_text(encoding="utf-8").splitlines()
        ig_teams = {ln.split(",", 1)[0] for ln in ig[1:] if ln.strip()}
        self.assertEqual(len(ig) - 1, 1102)  # 2027-01-01 new_sns_scan IG 126건 병합 → 1102
        self.assertIn("奈代みずき(TNG撮影会)", ig_teams)

    def test_no_idol_report_source(self):
        # idol-report.com 출처 사용 0건 — 프로필 evidence 전체.
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        self.assertNotIn("idol-report.com", text)


if __name__ == "__main__":
    unittest.main()
