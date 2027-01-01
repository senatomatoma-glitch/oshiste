"""오시스테 라운드13 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 18팀(4클러스터) → artist(target_type·category artist, artist+underground 금지 가드)
- 별칭 high 19건 → TEAM_ALIASES + 정본 프로필 aliases (커버리지 기여 12 + 정리용 예약 7)
- 신규 프로필 high 28팀(idolgenba 19 + 공식·웹 9) — 공식 사진 300×300 webp 27장
  · FILME+ 는 공식 X 계정 삭제로 공식 사진·X 링크 없이 등록
  · リットクロス 는 2026-12-29 졸업 후 4명 체제 · 悪女時代 는 공식 사이트 기준 15명
- 정크 안전 제거 9건(NON_TEAM_NAME_EXACT) — メンバー募集卍(…) 는 보류 유지
- 커버리지 3,230 / 3,831 = 84.31%(빈 idol 601) · 프로필 2,324 · 랭킹 7,000명·1,391팀 무변경

표준 라이브러리만 쓴다(네트워크 없음 · 스캔 산출물이 없어도 내장 표본으로 검증).
"""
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

# ---- 라운드13 스캔 정본(내장) ---------------------------------------------------
NONIDOL = (
    "SUPERKNOVA", "MUJINA", "Me'lock Stock", "DAMNED", "グラビティ", "せだい", "pup", "ガーベラマフラー", "海風邪", "THIS VERY DAY",
    "PHONICLINE", "Requiem HARU.", "Azavana", "音虎とErii", "あくあ ゆい", "心愛 -KOKONA-", "KAYLLY", "大槻ケンヂ(筋肉少女帯",
)
ALIAS = (
    ("ミリオン！～Million Heaven Tokyo～", "MILLION HEAVEN TOKYO"),
    ("uijn", "uijin"),
    ("天ヶ瀬なつ", "Mi'Line Hearts"),
    ("水浦愛心", "Mi'Line Hearts"),
    ("本田ほのか(深月フユ)", "Mi'Line Hearts"),
    ("佐野るか", "ai*ai"),
    ("宮川ももな", "ai*ai"),
    ("成沢くれは", "ai*ai"),
    ("天城芹華", "ai*ai"),
    ("のえ+りせら+なな(放課後アイドルらぼらとりー)", "放課後アイドルらぼらとりー"),
    ("SPRISE-スプライズ-", "SPRISE"),
    ("寿々木はるか(ゆうみ陽)", "寿々木はるか"),
    ("七星あいん(Alice girl'sＦ4)", "Alice girl'sＦ4"),
    ("桃羽すず(Alice girl'sＦ4)", "Alice girl'sＦ4"),
    ("空条あかり(Alice girl'sＦ4)", "Alice girl'sＦ4"),
    ("紫音 りせ(Alice girl'sＦ4)", "Alice girl'sＦ4"),
    ("Nana(おやまLove it♡)", "おやまLove it♡"),
    ("Rintan(おやまLove it♡)", "おやまLove it♡"),
    ("こっちゃん&あーちゃん(おやまLove it♡)", "おやまLove it♡"),
)
# canon 프로필이 있어 aliasOf 로 연결된 19건 — 라운드17에서 おやまLove it♡ · Alice girl'sＦ4 프로필이 신설돼
# 정리용 예약 7건(七星あいん·桃羽すず·空条あかり·紫音 りせ·Nana·Rintan·こっちゃん&あーちゃん)도 함께 연결됐다.
ALIAS_LINKED = 19
ALIAS_RESERVED = ()
NEWPROF = (
    "悪女時代", "Ever After", "Zinnia", "FILME+", "Sunny Smile", "リットクロス", "Unity", "X3NA", "ハレの日チャイム",
    "HEROINES SCHOOL A1", "NEYM", "R.I.P.研究所", "esola", "minipure", "you/17", "∀-Chu☆", "カンロヂ//COOL", "僕は僕だから美しい",
    "寿々木はるか", "Sugar Lily", "Aether Note", "Daisy Noir", "AMBi", "CØDE:LOVER", "Primera", "Miscurrous", "RoseLeum",
    "革命-DOPENESS-",
)
NO_PHOTO = ("FILME+",)   # 공식 X 계정 삭제 — 공식 사진 확보 불가
# 2026-12-31 미성년·주니어 보호 팀 — 사진·멤버 X 비노출(hidePhotosAndMemberX)로 photo 필드가 없다.
PROTECTED_PHOTO_OFF = ("∀-Chu☆",)
JUNK = (
    "特撮)", "あけおめ、今年も頑張るぞSP Day2", "～出会いの記念日～", "BUNFES", "Alice in, Xmas Wonderland", "Kick ass GIG",
    "REBEL REBEL 【NIGHT】：AIMIA", "AMASTAGEなんば店", "AMASATGE",
)
JUNK_HOLD = "メンバー募集卍(バカは死ぬまでなおらない。)"


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, planner, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "planner", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round13ArtistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_18_artist_overrides(self):
        self.assertEqual(len(NONIDOL), 18)
        self.assertEqual(len({NORM(n) for n in NONIDOL}), 18)
        for n in NONIDOL:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(せだい 등)은 팀 행이 빠질 수 있다 — 오버라이드 정의는 그대로 확인.
                continue
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)

    def test_artist_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_and_medium_hold_excluded(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())
        # medium 24 · hold 56 은 artist 로 넣지 않는다(억지 분류 금지)
        for n in ("ネクロイド", "シンギュラリティ", "音喜利", "バトルホビー女子部", "ももいろ歌合戦", "吉田尚記", "蝋燭"):
            self.assertNotIn(NORM(n), nn, n)
        for n in ("ピンク・レディー", "MADAMADA", "VIBY", "ROIROM", "EBiDAN TOKYO", "結城りな", "鈴木萌花"):
            self.assertNotIn(NORM(n), nn, n)


class Round13AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_alias_high_19(self):
        self.assertEqual(len(ALIAS), 19)
        linked = 0
        for alias, canon in ALIAS:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            row = self.tby.get(NORM(alias))
            self.assertIsNotNone(row, alias)
            if alias in ALIAS_RESERVED:
                # canon 프로필이 아직 없어 aliasOf 연결은 되지 않는다(정의만 예약)
                self.assertIsNone(row.get("aliasOf"), alias)
                self.assertIsNone(self.pby.get(NORM(canon)), canon)
                continue
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], alias)
            self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)
            self.assertEqual(row.get("aliasOf"), canon, alias)
            self.assertIsNone(row.get("photo"), alias)
            linked += 1
        self.assertEqual(linked, ALIAS_LINKED)
        self.assertEqual(len(ALIAS_RESERVED), 0)


class Round13NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_28_profiles_rows_and_photos(self):
        self.assertEqual(len(NEWPROF), 28)
        self.assertEqual(len({NORM(n) for n in NEWPROF}), 28)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            if name in NO_PHOTO or name in PROTECTED_PHOTO_OFF:
                self.assertIsNone(p.get("photo"), name)
                self.assertIsNone(row.get("photo"), name)
                if name in PROTECTED_PHOTO_OFF:
                    for flag in ("hidePhotosAndMemberX", "excludeFromRanking", "excludeFromPromotion"):
                        self.assertIs(p.get(flag), True, (name, flag))
                continue
            self.assertTrue(str(p.get("photo") or "").startswith("assets/teams/"), name)
            self.assertTrue(p.get("photoSource"), name)
            self.assertTrue(p.get("photoSourceUrl"), name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            fp = ROOT / p["photo"]
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            links = p.get("links") or {}
            self.assertTrue(links, name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))

    def test_member_count_and_members(self):
        # 悪女時代 — 공식 사이트(akujo.jp) 15명 · idolgenba 15명 일치 (TuneCore '現在メンバー12名'는 구 정보)
        p = self.pby[NORM("悪女時代")]
        self.assertEqual(p.get("memberCount"), 15)
        self.assertEqual(len(p.get("members") or []), 15)
        for m in ("大倉様", "かのん", "みかりん", "ELI先生"):
            self.assertIn(m, p["members"])
        # リットクロス — 2026-12-29 라이브를 마지막으로 茉広めぐみ 졸업 → 4명 체제
        p = self.pby[NORM("リットクロス")]
        self.assertEqual(p.get("memberCount"), 4)
        self.assertEqual(p.get("members"), ["野澤美穂", "明石紬希", "月城遥華", "藤波マリン"])
        self.assertNotIn("茉広めぐみ", p["members"])
        # FILME+ — 해산(2026-11-10) · 공식 X 계정 삭제 → 사진·X·사이트 없이 5명.
        # 2026-12-31 아이미 YouTube 배치4로 공개 채널(@filmeplus0 · 285명)만 더해졌다.
        p = self.pby[NORM("FILME+")]
        self.assertEqual(p.get("memberCount"), 5)
        self.assertEqual(p.get("links"), {"youtube": "https://www.youtube.com/@filmeplus0"})
        self.assertIsNone(p.get("photo"))
        # 공식 X 자기소개로 확인한 KingsCreate 멤버 수·성별
        self.assertEqual(self.pby[NORM("Primera")].get("memberCount"), 4)
        self.assertEqual(self.pby[NORM("Primera")].get("gender"), "male")
        self.assertEqual(self.pby[NORM("RoseLeum")].get("memberCount"), 5)
        self.assertEqual(self.pby[NORM("RoseLeum")].get("gender"), "male")
        self.assertEqual(self.pby[NORM("革命-DOPENESS-")].get("memberCount"), 7)
        self.assertEqual(self.pby[NORM("Miscurrous")].get("members"), ["すい", "りおん", "りつ", "るき", "のあ"])
        # 솔로 3팀
        self.assertEqual(self.pby[NORM("esola")].get("memberCount"), 1)
        self.assertEqual(self.pby[NORM("僕は僕だから美しい")].get("memberCount"), 1)
        self.assertEqual(self.pby[NORM("寿々木はるか")].get("members"), ["寿々木はるか"])

    def test_photos_are_300_square_webp(self):
        n = 0
        for name in NEWPROF:
            if name in NO_PHOTO or name in PROTECTED_PHOTO_OFF:
                continue
            p = self.pby[NORM(name)]
            fp = ROOT / p["photo"]
            raw = fp.read_bytes()
            self.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", p["photo"])
            self.assertEqual(raw[12:16], b"VP8 ", p["photo"])
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, p["photo"])
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, p["photo"])
            n += 1
        self.assertEqual(n, 26)  # 2026-12-31 보호 1팀(∀-Chu☆) photo 비노출 제외

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), (name, x))

    def test_atelier_palette_3groups_share_project_avatar(self):
        photos = [self.pby[NORM(n)].get("photo") for n in ("Sugar Lily", "Aether Note", "Daisy Noir")]
        self.assertEqual(len(set(photos)), 3)
        for n in ("Sugar Lily", "Aether Note", "Daisy Noir"):
            p = self.pby[NORM(n)]
            self.assertEqual(p.get("memberCount"), 7)
            self.assertEqual(p.get("links", {}).get("x"), "https://x.com/_AtelierPalette")
        self.assertNotIn(NORM("Sugar Lily"), {NORM(t["name"]) for t in self.mf["teams"]})


class Round13JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_9_removed_and_hold_kept(self):
        self.assertEqual(len(JUNK), 9)
        names = {t["name"] for t in self.teams_doc["teams"]}
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(n, names, n)
        self.assertEqual(idol.ROUND13_NON_TEAM_JUNK, frozenset(JUNK))
        # メンバー募集卍(…) 는 보류 유지 — 정크 목록에 넣지 않는다
        self.assertNotIn(JUNK_HOLD, idol.NON_TEAM_NAME_EXACT)
        self.assertIn(JUNK_HOLD, names)

    def test_junk_not_in_planner_lineups(self):
        junk = set(JUNK)
        for e in self.planner:
            for x in e.get("lineup") or []:
                self.assertNotIn(x, junk, (e.get("id"), x))


class Round13CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round13(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 2026-12-30 10:08 자동 싱크 직후 기준 3,189 / 3,857 = 82.68% · 빈 idol 668 (분모가 3,857로 커졌다).
        # 라운드13 병합 후 3,230 / 3,831 = 84.31% · 빈 idol 601.
        self.assertGreaterEqual(pct, 84.3, (len(covered), len(idol_teams), pct))
        self.assertLessEqual(len(idol_teams) - len(covered), 605)
        for name in NEWPROF:
            row = self.tby.get(NORM(name))
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        # 2026-12-30 QA 정리: 수집 제외 9時間1500円 프로필 제거. 라운드15 병합으로 신규 프로필 5팀 추가(2339 → 2344) · 라운드16 17팀 추가(2344 → 2361) · 라운드17 34팀 추가(2361 → 2395) ·
        #  라운드18 15팀 추가(2395 → 2410).
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)

    def test_round12_and_ranking_preserved(self):
        # 라운드11·12 신규 프로필·안전 플래그 보존
        self.assertIsNotNone(self.pby.get(NORM("Number_i")))
        self.assertIsNotNone(self.pby.get(NORM("ハロプロ研修生")))
        self.assertIs(self.tby[NORM("天神娘")].get("excludeFromPromotion"), True)
        # 2026-12-30 #114969: EBiDAN NEXT 팀 단위 플래그는 해제 → 초등학생 멤버 개인 플래그로 대체
        self.assertIsNot(self.tby[NORM("EBiDAN NEXT")].get("excludeFromRanking"), True)
        self.assertTrue(any(m.get("excludeFromRanking") is True
                            for m in self.tby[NORM("EBiDAN NEXT")].get("memberProfiles") or []))
        # 랭킹(data/idol_member_followers.json) 무변경 — 7,000명 · 1,391팀
        # 2026-12-30 QA 정리: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) artist 전환 → Buzzer01&. 멤버 4명·1팀 랭킹 제외
        self.assertEqual(self.mf["counts"]["members"], 6944)
        self.assertEqual(self.mf["counts"]["teams"], 1386)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8076)
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 555, "membersUnderground": 6389,
                                                 "teamsMajor": 59, "teamsUnderground": 1327})
        for fn in ("2026-12-28.json", "2026-12-30.json"):
            self.assertTrue((ROOT / "data" / "follower_snapshots" / fn).is_file(), fn)


if __name__ == "__main__":
    unittest.main()
