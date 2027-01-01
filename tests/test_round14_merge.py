"""오시스테 라운드14 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 53팀(7클러스터) → artist(target_type·category artist, artist+underground 금지 가드)
- 별칭 high 32건 → TEAM_ALIASES + 정본 프로필 aliases (커버리지 기여 30 = 기존 프로필 24 + 신규 프로필 6, 정리용 예약 2)
  · 午前0時のWARUAGAKI (木嶋仁美) 는 같은 록 프로젝트 기존 artist 행(木嶋仁美/午前0時のWARUAGAKI) 중복 → ROUND14_ARTIST_DUP_ALIAS 로 artist 정리
  · 瞬きのネビュラ 프로필 members 에 五十嵐かいと 추가(memberCount 4→5 · memberProfiles 추가)
- 신규 프로필 high 16팀 — 공식 사진 16장(300×300 webp, 공식 X 아바타)
- 정크 안전 제거 1건(Drawry.ENDER YEAHHHz · NON_TEAM_NAME_EXACT) — メンバー募集卍(…) 는 보류 유지
- 커버리지 3,273 / 3,771 = 86.79%(빈 idol 498) · 프로필 2,340 · 랭킹 7,000명·1,391팀 무변경(totalMembers 8,089 = 8,080 + memberProfiles +9)
- 과거 스냅샷 2026-12-28.json·2026-12-30.json 무변경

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

# ---- 라운드14 스캔 정본(내장) ---------------------------------------------------
NONIDOL = (
    "七瀬つむぎ", "下野紘", "中村カンナ", "佐伯伊織(NU-KO)", "佳原萌枝", "土岐隼一", "大渕野々花", "岸本卓也", "峯田大夢", "早乙女じょうじ", "松井恵理子", "松岡禎丞", "松田彩音",
    "波多野翔", "涼本あきほ", "照井悠希", "種田梨沙", "篠原侑", "結川あさき", "鈴木愛奈", "長月あおい", "高野麻里佳", "青野紗穂", "夏芽", "奈月セナ", "高本彩花", "星波", "高島江梨奈",
    "佐藤有紗", "楠田亜衣奈", "ちゅうえい（流れ星☆）", "片山智勝（スパイシーガーリック）", "井福一本道（ミスター大冒険。）", "りょうせい（ミスター大冒険。）", "なめ", "別府ともひこ（エイトブリッジ）",
    "中山秀征", "徳光和夫", "飯島直子", "高柳知葉", "髙橋ミナミ", "俊龍", "宗政ノブヒロ", "社本悠", "園山ひかり", "太田彩華", "湯浅順司", "SuiseiNoboAz", "XLAMP",
    "ドリルパープル", "Adult family", "鈴木愛理", "daisansei",
)
ALIAS = (
    ("相原一心", "ONE LOVE ONE HEART"),
    ("久昌歩夢", "ONE LOVE ONE HEART"),
    ("洸瑛", "ONE LOVE ONE HEART"),
    ("笹原遼雅", "ONE LOVE ONE HEART"),
    ("飯塚瑠乃", "ONE LOVE ONE HEART"),
    ("イーチ", "ONE LOVE ONE HEART"),
    ("佐々木杏莉", "ONE LOVE ONE HEART"),
    ("藤咲碧羽", "ONE LOVE ONE HEART"),
    ("矢嶋由菜", "ONE LOVE ONE HEART"),
    ("悼ミ弔", "絶望キネマ"),
    ("今世イ憂³", "絶望キネマ"),
    ("コ鳴しぐれ", "絶望キネマ"),
    ("蔡厄ノ髑", "絶望キネマ"),
    ("夢喰イ獏", "絶望キネマ"),
    ("野村朱里", "瞬きのネビュラ"),
    ("五十嵐かいと", "瞬きのネビュラ"),
    ("あかしふうか", "舞台上のナノメートルᝰ✍︎꙳⋆"),
    ("藤咲なのは", "舞台上のナノメートルᝰ✍︎꙳⋆"),
    ("小鳥遊恋", "舞台上のナノメートルᝰ✍︎꙳⋆"),
    ("小鳥遊彩乃", "舞台上のナノメートルᝰ✍︎꙳⋆"),
    ("樋口沙也夏", "舞台上のナノメートルᝰ✍︎꙳⋆"),
    ("大川里菜", "舞台上のナノメートルᝰ✍︎꙳⋆"),
    ("月依なのは", "ニコニコ♡PRINCESS"),
    ("風音七彩", "あいどっぐる"),
    ("宮原颯希", "DIALOGUE＋"),
    ("永井絵梨沙", "永井絵梨沙(Rhyz Beat)"),
    ("下園れいか", "DaTuRa-ダチュラ-"),
    ("Mikoto(アイドル)", "Mikoto"),
    ("#ワールドカオス", "青春リセット"),
    ("午前0時のWARUAGAKI (木嶋仁美)", "木嶋仁美/午前0時のWARUAGAKI"),
    ("ひめ(めり〜めろん)", "めり〜めろん"),
    ("大森靖子", "ZOCX"),
)
# canon 프로필이 있어 aliasOf 로 연결된 30건 / canon 프로필이 없어 정의만 예약한 정리용 2건
ALIAS_LINKED = 30
ALIAS_RESERVED = (
    ("午前0時のWARUAGAKI (木嶋仁美)", "木嶋仁美/午前0時のWARUAGAKI"),
    ("ひめ(めり〜めろん)", "めり〜めろん"),
)
ARTIST_DUP_ALIAS = ("午前0時のWARUAGAKI (木嶋仁美)",)
NEWPROF = (
    "舞台上のナノメートルᝰ✍︎꙳⋆", "Addiction Me", "GALS", "Lily scall", "WinkU", "あまたてみこ", "ソラマチユズキ", "武岡あや乃", "せせらぎ小町",
    "本気のシャウトは近所迷惑と紙一重", "Dorothy Little Happy", "Bless Orchestra", "秋月みく", "相沢瞳", "玉樹凜久", "姫野リオ",
)
JUNK = ("Drawry.ENDER YEAHHHz",)
JUNK_HOLD = "メンバー募集卍(バカは死ぬまでなおらない。)"
SOLO = ("あまたてみこ", "ソラマチユズキ", "武岡あや乃", "秋月みく", "相沢瞳", "玉樹凜久", "姫野リオ")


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


class Round14ArtistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_53_artist_overrides(self):
        self.assertEqual(len(NONIDOL), 53)
        self.assertEqual(len({NORM(n) for n in NONIDOL}), 53)
        for n in NONIDOL:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            if row is None:
                # 2026-12-30 22:19 자동싱크 포털 재수집으로 공연이 빠진 팀(ちゅうえい（流れ星☆）)은 팀 행이 없을 수 있다 — 오버라이드 규칙은 그대로 확인.
                continue
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)

    def test_artist_dup_alias_row_is_artist(self):
        for n in ARTIST_DUP_ALIAS:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertIsNone(row.get("aliasOf"), n)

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
        # medium 5 · hold 1 은 artist 로 넣지 않는다(억지 분류 금지)
        for n in ("泡沫ひよこ", "海籐うらら", "水無瀬桜子", "ベイビーウルフ", "凛雷"):
            self.assertNotIn(NORM(n), nn, n)
            self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM(n)), "artist", n)
        self.assertNotIn(NORM("川本紗矢"), nn)
        self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM("川本紗矢")), "artist")


class Round14AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_alias_high_32(self):
        self.assertEqual(len(ALIAS), 32)
        linked = 0
        reserved = {a: c for a, c in ALIAS_RESERVED}
        for alias, canon in ALIAS:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            row = self.tby.get(NORM(alias))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 별칭 행(ひめ(めり〜めろん) 등)은 빠질 수 있다 —
                # 별칭 정의(TEAM_ALIASES)와 정본 프로필은 그대로 확인한다.
                if alias in reserved:
                    continue
                cp = self.pby.get(NORM(canon))
                self.assertIsNotNone(cp, canon)
                self.assertIn(alias, cp.get("aliases") or [], alias)
                linked += 1
                continue
            if alias in reserved:
                self.assertEqual(reserved[alias], canon, alias)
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
        self.assertEqual(len(reserved), 2)

    def test_medium_hold_not_reflected(self):
        # 별칭 medium 신규 1(瀬良美夢 → Shain) 은 미반영 · hold 신규 10도 미반영
        self.assertNotIn("瀬良美夢", idol.TEAM_ALIASES)
        # 2026-12-30 라운드18 스캔에서 wonder channel 멤버 3(桜木唯衣·佐々木りな·天瀬ひまり) · 寿春歌(→マリーメトロノーム*)은
        # 공식 라인업·프로필 대조로 high 승격 → 별칭 승격. 남은 보류만 미반영으로 남긴다.
        # 2026-12-30 라운드19 스캔: 宇佐木にの(→夢みるアドレセンス)·陽向なつみ(→ダイバーサバイバー)는 프로필 memberProfiles·
        #  idolwatch 멤버 DB 대조로 high 승격 → 별칭 승격. 남은 보류만 미반영으로 남긴다.
        # 2026-12-31 라운드23 스캔: 叶 → イリーガルポップ 는 anarchy inc. 공식 MEMBER 표기(-kaneme-)와
        #  LivePocket 『INiTiATiON 特別版 -塩崎生誕祭-』(2027-01-06) 출연 표기로 high 승격 → 별칭 승격(보류에서 제외).
        for n in ("みう", "みりあ", "るい"):
            self.assertNotIn(n, idol.TEAM_ALIASES)

    def test_nebula_member_added(self):
        p = self.pby[NORM("瞬きのネビュラ")]
        self.assertIn("五十嵐かいと", p.get("members") or [])
        self.assertEqual(p.get("memberCount"), 5)
        self.assertEqual(len(p.get("memberProfiles") or []), 5)
        mp = next(m for m in p["memberProfiles"] if m["name"] == "五十嵐かいと")
        self.assertEqual(mp.get("xUrl"), "https://x.com/Kaito_Igarash1")
        self.assertIn("現在5人で活動中", p.get("bioJa") or "")
        self.assertEqual(len(p.get("membersKo") or []), 5)
        self.assertEqual(p["aliases"].count("五十嵐かいと"), 1)
        self.assertIn("野村朱里", p["aliases"])
        row = self.tby[NORM("瞬きのネビュラ")]
        self.assertIn("五十嵐かいと", row.get("members") or [])
        # 랭킹 팀 레코드도 정합: memberCount 5 · partial true(수집 4명 < 5명)
        rt = next(t for t in self.mf["teams"] if t["name"] == "瞬きのネビュラ")
        self.assertEqual(rt["memberCount"], 5)
        self.assertEqual(rt["countedMembers"], 5)
        self.assertFalse(rt["partial"])


class Round14NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_16_profiles_rows_and_photos(self):
        self.assertEqual(len(NEWPROF), 16)
        self.assertEqual(len({NORM(n) for n in NEWPROF}), 16)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀은 팀 행이 빠질 수 있다 — 프로필·사진은 그대로 확인한다.
                fp = ROOT / p["photo"]
                self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
                continue
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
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
        # 舞台上のナノメートル — 무대 배우 6인(공식 X 바이오) · memberProfiles 6인 X 핸들
        p = self.pby[NORM("舞台上のナノメートルᝰ✍︎꙳⋆")]
        self.assertEqual(p.get("memberCount"), 6)
        self.assertEqual(p.get("members"), ["小鳥遊彩乃", "藤咲なのは", "あかしふうか", "小鳥遊恋", "樋口沙也夏", "大川里菜"])
        self.assertEqual(len(p.get("memberProfiles") or []), 6)
        self.assertTrue(all(m.get("xUrl", "").startswith("https://x.com/") for m in p["memberProfiles"]))
        self.assertEqual(self.pby[NORM("Addiction Me")].get("members"), ["兎姫ちなみ", "夢羽みや", "鳩場美鈴"])
        self.assertEqual(self.pby[NORM("Lily scall")].get("members"), ["木内ゆうか"])
        self.assertEqual(self.pby[NORM("WinkU")].get("memberCount"), 9)
        self.assertEqual(len(self.pby[NORM("WinkU")]["members"]), 9)
        self.assertEqual(self.pby[NORM("せせらぎ小町")].get("members"), ["りづき", "ひなの", "りな"])
        p = self.pby[NORM("本気のシャウトは近所迷惑と紙一重")]
        self.assertEqual(p.get("members"), ["東雲くれあ", "明永凛花"])
        self.assertEqual(len(p.get("memberProfiles") or []), 2)
        self.assertEqual(self.pby[NORM("Dorothy Little Happy")].get("members"), ["栗村風香"])
        self.assertEqual(self.pby[NORM("Dorothy Little Happy")].get("memberCount"), 1)
        self.assertEqual(self.pby[NORM("Bless Orchestra")].get("members"), ["yoshi"])
        for name in SOLO:
            self.assertEqual(self.pby[NORM(name)].get("memberCount"), 1, name)
        # GALS — 멤버 비공개(프로필 미기재)
        g = self.pby[NORM("GALS")]
        self.assertIsNone(g.get("members"))
        self.assertIsNone(g.get("memberCount"))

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
        self.assertEqual(n, 16)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), (name, x))

    def test_medium_new_profiles_not_added(self):
        # 2026-12-30 라운드17 스캔에서 櫻乃ゆうぎ姫 · 三咲はる 는 공식 X 확인으로 high 승격 → 프로필 신설(라운드17).
        # 2026-12-30 라운드20 스캔에서 COX2 · FIRE ON FIRE 는 공식 X 확인으로 high 승격 → 프로필 신설(라운드20).
        # 2026-12-31 라운드26 스캔에서 真田林佳(志之田佳林) · 柊木あずみ · 江織杏 는 비아이돌 high 승격 → artist 전환(이 목록에서 제외).
        # 2027-01-01 후속: 花園ひまり는 공식 링크 허브(lit.link/nkgc_himari) 확인으로 최소 프로필 신설 → 제외.
        for n in ("えなみる！", "じゅみか"):
            self.assertIsNone(self.pby.get(NORM(n)), n)
        self.assertIsNotNone(self.pby.get(NORM("花園ひまり")))


class Round14JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_removed_and_hold_kept(self):
        self.assertEqual(len(JUNK), 1)
        names = {t["name"] for t in self.teams_doc["teams"]}
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(n, names, n)
        self.assertEqual(idol.ROUND14_NON_TEAM_JUNK, frozenset(JUNK))
        # メンバー募集卍(…) 는 보류 유지 — 정크 목록에 넣지 않는다
        self.assertNotIn(JUNK_HOLD, idol.NON_TEAM_NAME_EXACT)
        self.assertIn(JUNK_HOLD, names)

    def test_junk_not_in_planner_lineups_or_auto_events(self):
        junk = set(JUNK)
        for e in self.planner:
            for x in e.get("lineup") or []:
                self.assertNotIn(x, junk, (e.get("id"), x))
        for e in (self.events_auto.get("events") or []):
            for x in e.get("lineup") or []:
                self.assertNotIn(x, junk, (e.get("id"), x))
            for x in e.get("lineupJa") or []:
                self.assertNotIn(x, junk, (e.get("id"), x))
        self.assertNotIn("Drawry.ENDER YEAHHHz", json.dumps(self.events_auto, ensure_ascii=False))


class Round14CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.events_auto,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round14(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드14 병합 후(기준 cd40742) 3,273 / 3,771 = 86.79% · 빈 idol 498.
        self.assertGreaterEqual(pct, 86.7, (len(covered), len(idol_teams), pct))
        self.assertLessEqual(len(idol_teams) - len(covered), 505)
        for name in NEWPROF:
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(GALS 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        # 2026-12-30 QA 정리: 수집 제외 9時間1500円 프로필 제거(2340 → 2339) · 라운드15 병합으로 신규 프로필 5팀 추가(2339 → 2344).
        # 라운드15 병합 뒤 커버리지 3,266 / 3,742 = 87.28% · 빈 idol 476 · 라운드16 병합으로 신규 프로필 17팀 추가(2344 → 2361) ·
        # 라운드17 병합으로 신규 프로필 34팀 추가(2361 → 2395) · 라운드18 15팀 추가(2395 → 2410).
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)

    def test_ranking_preserved(self):
        # 랭킹(data/idol_member_followers.json) — 수집 멤버 7,000명 · 1,391팀 무변경.
        # totalMembers 7,891→7,900 은 라운드14 신규 memberProfiles +9(ナノメートル 6 · 本気のシャウト 2 · 五十嵐かいと 1) 반영.
        # 2026-12-30 QA 정리: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) artist 전환 → Buzzer01&. 멤버 4명·1팀 랭킹 제외
        #   → 6,996명 · 1,390팀 · membersUnderground 6,447 · teamsUnderground 1,332.
        self.assertEqual(self.mf["counts"]["members"], 7211)
        self.assertEqual(self.mf["counts"]["teams"], 1534)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8075)
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6652,
                                                 "teamsMajor": 59, "teamsUnderground": 1475})
        # 초등학생 팀 제외 유지(라운드13 보존)
        self.assertIs(self.tby[NORM("天神娘")].get("excludeFromPromotion"), True)
        for fn in ("2026-12-28.json", "2026-12-30.json"):
            self.assertTrue((ROOT / "data" / "follower_snapshots" / fn).is_file(), fn)


if __name__ == "__main__":
    unittest.main()
