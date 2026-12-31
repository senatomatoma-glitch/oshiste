"""오시스테 라운드10 스캔 병합(2026-12-29) 회귀 테스트.

- 비아이돌 high 140팀 artist 분리(52클러스터 · 랭킹 겹침 0 · 실제 아이돌 보호)
- 별칭 high 7건(기존 프로필 2 · HANA 보존 1 · 신규 프로필 Aぇ! group 멤버 4)
- 신규 프로필 high 6그룹(Aぇ! group · Hey! Say! JUMP · ILLIT · Lienel · DIALOGUE＋ · ACEes)
  + 공식 사진/로고 300×300 webp — HANA 는 유키 b7e97104 보존
- 라운드10 후속: 자동싱크 라인업 확장으로 생긴 artist/character 地下 배지 7팀 정합 ·
  椿あやね(유키 보존) 프로필 전용 팀 행
- 커버리지 하한(라운드10 병합 뒤 아이돌 72.6% · 자동싱크 변동 감안)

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

NORM = idol._norm_name

REAL_IDOLS = ["EBiDAN TOKYO", "ILLIT", "HANA", "Number_i", "Aぇ! group", "Hey! Say! JUMP", "ACEes", "4EVE", "BINI",
              "DIALOGUE＋", "Lienel", "iLOUZ", "つぶつぶ★DOLL", "MAX"]

# 라운드10 스캔 별칭 high 7건 — (별칭, 정본)
ALIAS7 = [
    ("感情線は時を越えて", "感情線は時をこえて"),
    ("宮原あこ(立花あこ(ex.ひめもすオーケストラ))", "泡沫パーティーズ"),
    ("HANA(B-RAVE所属ガールズグループ)", "HANA"),
    ("佐野晶哉", "Aぇ! group"),
    ("小島健", "Aぇ! group"),
    ("末澤誠也", "Aぇ! group"),
    ("正門良規", "Aぇ! group"),
]

# 신규 프로필 6그룹(HANA 는 b7e97104 보존) — 멤버·인원·사진·분류
NEW6 = {
    "Aぇ! group": {
        "photo": "assets/teams/agroup.webp", "category": "major", "gender": "male",
        "members": ["正門良規", "末澤誠也", "小島健", "佐野晶哉"],
        "aliases": ["佐野晶哉", "小島健", "末澤誠也", "正門良規"],
        "links": {"official": "https://starto.jp/s/p/artist/157"},
    },
    "Hey! Say! JUMP": {
        "photo": "assets/teams/heysayjump.webp", "category": "major", "gender": "male",
        "members": ["山田涼介", "知念侑李", "有岡大貴", "髙木雄也", "伊野尾慧", "八乙女光", "薮宏太"],
        "aliases": [],
        "links": {"official": "https://starto.jp/s/p/artist/15"},
    },
    "ILLIT": {
        "photo": "assets/teams/illit.webp", "category": "major", "gender": "female",
        "members": ["YUNAH", "MINJU", "MOKA", "WONHEE", "IROHA"],
        "aliases": [],
        "links": {"x": "https://x.com/ILLITjpofficial", "official": "https://illit-official.jp/"},
    },
    "Lienel": {
        "photo": "assets/teams/lienel.webp", "category": "major", "gender": "male",
        "members": ["芳賀柊斗", "近藤駿太", "高岡ミロ", "森田璃空", "武田創世", "高桑真之"],
        "aliases": [],
        "links": {"official": "https://lienel.jp/profiles"},
    },
    "DIALOGUE＋": {
        "photo": "assets/teams/dialogue.webp", "category": "major", "gender": "female",
        "members": ["内山悠里菜", "稗田寧々", "守屋亨香", "緒方佑奈", "鷹村彩花", "宮原颯希", "飯塚麻結", "村上まなつ"],
        "aliases": ["宮原颯希"],
        "links": {"x": "https://x.com/DIALOGUE_staff", "official": "https://dialogue-music.jp/members/"},
    },
    "ACEes": {
        "photo": "assets/teams/acees.webp", "category": "major", "gender": "male",
        "members": ["浮所飛貴", "那須雄登", "作間龍斗", "深田竜生", "佐藤龍我"],
        "aliases": [],
        "links": {"official": "https://jr-official.starto.jp/s/jr/groups/21"},
    },
}

# 라운드10 후속 정리 — 자동싱크 라인업 확장(紅白歌合戦·ももいろ歌合戦 라인업 98·124명)으로 새로 들어온 아티스트
ARTIST_BADGE6 = ["ヤバイTシャツ屋さん", "King Gnu", "キタニタツヤ", "かりゆし58", "ゆず", "稲葉浩志"]
CHARACTER_NULL1 = "森口博子"


def _load():
    return _load_cached()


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


class Round10ArtistSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_140_teams_artist(self):
        r10 = list(idol.ROUND10_NON_IDOL_ARTIST)
        self.assertEqual(len(r10), 140)
        self.assertEqual(len({NORM(n) for n in r10}), 140)
        present = [n for n in r10 if NORM(n) in self.tby]
        self.assertGreaterEqual(len(present), 120)   # 자동싱크로 일부 공연이 끝나면 팀 행이 사라질 수 있다
        for n in present:
            row = self.tby[NORM(n)]
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)

    def test_ranking_overlap_zero_and_real_idols_protected(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        r10n = {NORM(n) for n in idol.ROUND10_NON_IDOL_ARTIST}
        self.assertEqual(r10n & rank_teams, set())
        self.assertEqual(r10n & rank_member_teams, set())
        self.assertEqual(r10n & rank_member_names, set())
        for n in REAL_IDOLS:
            self.assertNotIn(NORM(n), r10n, n)
            row = self.tby.get(NORM(n))
            if row is not None:
                self.assertNotEqual(row.get("target_type"), "artist", n)

    def test_no_collision_with_profile_members(self):
        r10n = {NORM(n) for n in idol.ROUND10_NON_IDOL_ARTIST}
        for p in self.prof_doc["teams"]:
            for m in (p.get("members") or []):
                self.assertNotIn(NORM(m), r10n, (p["name"], m))
        # 동명 충돌로 high 에서 제외된 이름들은 artist 목록에 없다
        for hold in ("AI", "HINA", "hono", "Rina", "Ayaka", "古川未鈴", "福本大晴"):
            self.assertNotIn(NORM(hold), r10n, hold)


class Round10AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_alias_map_and_profile_aliases(self):
        for alias, canon in ALIAS7:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], alias)
            # HANA 별칭은 b7e97104 에서 이미 등록된 것 — 중복 없이 1회만
            self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)

    def test_alias_rows_linked(self):
        for alias, canon in ALIAS7:
            row = self.tby.get(NORM(alias))
            self.assertIsNotNone(row, alias)
            self.assertEqual(row.get("aliasOf"), canon, alias)


class Round10NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_profiles_and_rows(self):
        for name, spec in NEW6.items():
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), spec["category"], name)
            self.assertEqual(p.get("gender"), spec["gender"], name)
            self.assertEqual(p.get("photo"), spec["photo"], name)
            self.assertEqual(p.get("photoSource"), "official_site", name)
            self.assertEqual(p.get("members"), spec["members"], name)
            self.assertEqual(len(p.get("membersKo") or []), len(spec["members"]), name)
            self.assertEqual(p.get("memberCount"), len(spec["members"]), name)
            self.assertEqual(p.get("aliases") or [], spec["aliases"], name)
            # 라운드10 시점에 확인한 링크는 그대로 보존된다(2026-12-30 SNS 발굴 반영으로 빈칸 kind 추가 가능).
            for k, u in spec["links"].items():
                self.assertEqual((p.get("links") or {}).get(k), u, (name, k))
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("evidence"), name)
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(Hey! Say! JUMP)은 팀 행이 빠질 수 있다 — 프로필은 위에서 확인.
                continue
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), spec["category"], name)
            self.assertEqual(row.get("photo"), spec["photo"], name)
            self.assertEqual(row.get("members"), spec["members"], name)
            # 2026-12-31 — 업커밍 공연이 없어도 정본(프로필) 캐리오버로 팀 행은 유지된다(eventCount 0 허용: ILLIT).
            #  종전에는 공연이 있을 때만 행이 생겨 eventCount >= 1 을 요구했다.

    def test_photos_are_300_square_webp(self):
        for name, spec in NEW6.items():
            fp = ROOT / spec["photo"]
            self.assertTrue(fp.is_file(), spec["photo"])
            raw = fp.read_bytes()
            self.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", spec["photo"])
            self.assertGreater(len(raw), 1000, spec["photo"])
            self.assertEqual(raw[12:16], b"VP8 ", spec["photo"])
            self.assertEqual(raw[23:26], b"\x9d\x01\x2a", spec["photo"])
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, spec["photo"])
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, spec["photo"])

    def test_dialogue_official_spelling(self):
        # 스캔 보고서의 '守屋香' 표기는 오타 — 공식 사이트 표기 守屋亨香 로 정정해 넣었다
        p = self.pby[NORM("DIALOGUE＋")]
        self.assertIn("守屋亨香", p["members"])
        self.assertNotIn("守屋香", p["members"])

    def test_member_alias_rows(self):
        for alias in NEW6["Aぇ! group"]["aliases"]:
            row = self.tby.get(NORM(alias))
            self.assertIsNotNone(row, alias)
            self.assertEqual(row.get("aliasOf"), "Aぇ! group", alias)
            self.assertEqual(row.get("category"), "major", alias)

    def test_hana_and_yuki_b7e97104_preserved(self):
        h = self.pby.get(NORM("HANA"))
        self.assertIsNotNone(h)
        self.assertEqual(h.get("members"), ["CHIKA", "NAOKO", "JISOO", "YURI", "MOMOKA", "KOHARU", "MAHINA"])
        self.assertEqual(h.get("category"), "major")
        self.assertIn("HANA(B-RAVE所属ガールズグループ)", h.get("aliases") or [])
        self.assertEqual(self.tby[NORM("HANA(B-RAVE所属ガールズグループ)")].get("aliasOf"), "HANA")
        # 二宮和也 major idol · 天神娘 랭킹·홍보 제외 — 유키 보완 보존
        # 2026-12-30 #114357: 二宮和也 → artist·excludeFromRanking=true(아라시 해체·솔로 가수·배우)
        self.assertEqual(self.tby[NORM("二宮和也")].get("category"), "artist")
        self.assertEqual(self.tby[NORM("二宮和也")].get("target_type"), "artist")
        self.assertIs(self.tby[NORM("二宮和也")].get("excludeFromRanking"), True)
        ten = self.tby[NORM("天神娘")]
        self.assertTrue(ten.get("excludeFromRanking"))
        self.assertTrue(ten.get("excludeFromPromotion"))
        # 椿あやね — 자동싱크 갱신으로 공연 이벤트가 빠져도 프로필 전용 팀 행으로 보존(라운드10)
        self.assertIn(NORM("椿あやね"), idol.PROFILE_ONLY_TEAM_KEYS)
        ay = self.tby.get(NORM("椿あやね"))
        self.assertIsNotNone(ay)
        self.assertEqual(ay.get("eventCount"), 0)
        self.assertEqual(ay.get("members"), ["椿あやね"])
        self.assertEqual((ay.get("memberProfiles") or [{}])[0].get("xUrl"), "https://x.com/ayane_tty")


class Round10PostSyncFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_artist_badge_consistency_after_lineup_expansion(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])
        for n in ARTIST_BADGE6:
            row = self.tby.get(NORM(n))
            if row is not None:
                self.assertEqual((row.get("target_type"), row.get("category")), ("artist", "artist"), n)
        row = self.tby.get(NORM(CHARACTER_NULL1))
        if row is not None:
            self.assertEqual(row.get("target_type"), "character")
            self.assertIsNone(row.get("category"))


class Round10CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_team_counts_and_coverage(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["category"]["artist"], sum(1 for t in teams if t.get("category") == "artist"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드10 병합 직후 2,974 / 4,096 = 72.61%.
        # ※ 604adc0(라인업 30팀 절단 캐시 확장) 반영 자동싱크로 분모가 3,558→4,234(idol)로 커졌다 —
        #   확장 전 분모 기준이면 2,941/3,417 = 86.07%. 자동싱크 변동을 감안해 하한만 확인한다.
        self.assertGreater(pct, 70.0, (len(covered), len(idol_teams), pct))
        self.assertLess(len(idol_teams) - len(covered), 1300)
        alias_rows = [t for t in teams if t.get("aliasOf")]
        direct = [t for t in teams if not t.get("aliasOf") and NORM(t["name"]) in self.pby]
        self.assertGreater((len(direct) + len(alias_rows)) / float(len(teams)), 0.55)


if __name__ == "__main__":
    unittest.main()
