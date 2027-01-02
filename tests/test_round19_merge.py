"""오시스테 라운드19 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 5팀(吉田裕·谷口慶介 (Playwright)·高崎"ヘラクライスト"竜爾·omeme tenten·へなぎ) → artist
- 별칭 high 8건(おばち→Seirius · 蓼丸いちれん→幽世脅嚇 · 末原千早里·井手璃夏→MONODOLL · 齋藤有紗→ラフ×ラフ ·
  橘彩音→Onephony · 宇佐木にの→夢みるアドレセンス · 陽向なつみ→ダイバーサバイバー)
- 신규 프로필 41팀(위키 + 공식 X oembed 200 28팀 + 위키 근거 13팀) — 공식 사진 29장(공식 X 아바타 27 · Wikimedia 1 · 공식 사이트 1) · 빈칸 12
- MONODOLL members 2명(末原千早里·井手璃夏) · Re:CØRE members 5명(Neko·Rena·Ema·Yuna·Fuu) 보강
- 초등학생 이하 멤버: 신규 41팀 없음(팀 단위 보호 플래그 0 · memberProfiles 없음)
- 커버리지 3,408 / 3,737 = 91.20% (빈 idol 329) · 팀 5,143 · 프로필 2,451 · artist 1,345 · 랭킹 totalMembers 8,104

표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name

NONIDOL_HIGH = ("吉田裕", "谷口慶介 (Playwright)", '高崎"ヘラクライスト"竜爾', "omeme tenten", "へなぎ")
ALIASES = (
    ("おばち", "Seirius"),
    ("蓼丸いちれん", "幽世脅嚇"),
    ("末原千早里", "MONODOLL"),
    ("井手璃夏", "MONODOLL"),
    ("齋藤有紗", "ラフ×ラフ"),
    ("橘彩音", "Onephony"),
    ("宇佐木にの", "夢みるアドレセンス"),
    ("陽向なつみ", "ダイバーサバイバー"),
)

# 2027-01-03 숨은 대어 배치(미배정 T2/T3) X 실측 반영으로 memberProfiles·members 보강된 라운드19 팀.
HIDDENGEM_20270103 = ("古川未鈴", "森のんの", "彩羽真矢", "宮田愛萌")
# 2027-01-03 숨은 대어 배치2(미배정 잔여 솔로 68팀) X 실측 반영으로 memberProfiles·X 링크·사진 보강된 라운드19 팀.
HIDDENGEM2_20270103 = ("松井珠理奈", "田中れいな", "川本紗矢", "後藤萌咲", "平松可奈子", "奥津マリリ", "小鳥遊るい", "椿野ゆうこ",
                       "石川夏海", "神村風子", "福本大晴", "辻本達規", "長月翠", "間島和奏", "佐藤遥", "尾崎礼香", "逢沢みゆ", "安達夕莉",
                       "一条ゆう", "畑美紗起")
NEWPROF = (
    "松井珠理奈", "田中れいな", "宮田愛萌", "川本紗矢", "後藤萌咲", "古川未鈴", "平松可奈子", "村田寛奈", "奥津マリリ", "小鳥遊るい", "椿野ゆうこ", "森のんの", "白川愛梨",
    "石川夏海", "神村風子", "福本大晴", "辻本達規", "長月翠", "間島和奏", "佐藤遥", "東江ひかり", "尾崎礼香", "彩羽真矢", "未依", "逢沢みゆ", "安達夕莉", "大藤みら",
    "CLASS SEVEN", "まりなす", "SAWAGE", "SEVEN4", "一条ゆう", "雨宮みき", "畑美紗起", "藤井美音", "藤城京", "柚乃りか", "星野琴", "愛来", "安田愛里",
    "ピンク・レディー",
)
PHOTO_NAMES = (
    "松井珠理奈", "田中れいな", "宮田愛萌", "川本紗矢", "後藤萌咲", "古川未鈴", "平松可奈子", "奥津マリリ", "小鳥遊るい", "椿野ゆうこ", "森のんの", "石川夏海", "神村風子",
    "福本大晴", "辻本達規", "長月翠", "間島和奏", "佐藤遥", "尾崎礼香", "彩羽真矢", "未依", "逢沢みゆ", "安達夕莉", "大藤みら", "CLASS SEVEN", "まりなす",
    "SAWAGE", "SEVEN4", "ピンク・レディー",
)
BLANK_PHOTO = (
    "村田寛奈", "白川愛梨", "東江ひかり", "一条ゆう", "雨宮みき", "畑美紗起", "藤井美音", "藤城京", "柚乃りか", "星野琴", "愛来", "安田愛里",
)
X_AVATAR_PHOTO = tuple(n for n in PHOTO_NAMES if n not in ("椿野ゆうこ", "ピンク・レディー"))
X_HANDLE_NAMES = (
    "松井珠理奈", "田中れいな", "宮田愛萌", "川本紗矢", "後藤萌咲", "古川未鈴", "平松可奈子", "奥津マリリ", "小鳥遊るい", "椿野ゆうこ", "森のんの", "石川夏海", "神村風子",
    "福本大晴", "辻本達規", "長月翠", "間島和奏", "佐藤遥", "尾崎礼香", "彩羽真矢", "未依", "逢沢みゆ", "安達夕莉", "大藤みら", "CLASS SEVEN", "まりなす",
    "SAWAGE", "SEVEN4",
)
OFFICIAL_NAMES = (
    "田中れいな", "宮田愛萌", "平松可奈子", "福本大晴", "CLASS SEVEN", "まりなす", "SEVEN4", "ピンク・レディー",
)
NO_LINK_NAMES = BLANK_PHOTO
# 2026-12-31 아이미 YouTube 배치4 — 빈 링크였던 라운드19 프로필 5팀에 공개 YouTube 채널이 더해졌다(재조회 실측).
YT_BATCH4_LINKS = {
    "村田寛奈": "https://www.youtube.com/channel/UC9Xvkrvbt9J6iAKNmjeOVtQ",
    "白川愛梨": "https://www.youtube.com/channel/UC_rgA7DRwfFJepl2NKbYi4Q",
    "一条ゆう": "https://www.youtube.com/@yuuichijo",
    "雨宮みき": "https://www.youtube.com/@miki_amamiya",
    "畑美紗起": "https://www.youtube.com/@HataMisaki",
}
WIKIMEDIA_PHOTO = "椿野ゆうこ"
OFFICIAL_SITE_PHOTO = "ピンク・レディー"
MONODOLL_MEMBERS = ("末原千早里", "井手璃夏")
RECORE_MEMBERS = ("Neko", "Rena", "Ema", "Yuna", "Fuu")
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


class Round19NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_5(self):
        self.assertEqual(len(NONIDOL_HIGH), 5)
        self.assertEqual(tuple(idol.ROUND19_NON_IDOL_ARTIST), NONIDOL_HIGH)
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

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_for_non_idol(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL_HIGH}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())


class Round19AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def _check_alias(self, alias, canon):
        self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
        row = self.tby.get(NORM(alias))
        if alias == "蓼丸いちれん" and row is None:
            # 2026-12-31 회장 별칭 중복 정리로 蓼丸いちれん 이 들어 있던 라인업 이벤트(ZKS WORLD TOUR 중복 쪽)가 빠지며 별칭 행이 사라짐 — 매핑·정본 aliases 는 유지.
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], alias)
            self.assertIsNone(self.pby.get(NORM(alias)), alias)
            return
        self.assertIsNotNone(row, alias)
        self.assertEqual(row.get("aliasOf"), canon, alias)
        self.assertIsNone(row.get("photo"), alias)
        self.assertEqual(row.get("target_type"), "idol", alias)
        cp = self.pby.get(NORM(canon))
        self.assertIsNotNone(cp, canon)
        self.assertIn(alias, cp.get("aliases") or [], alias)
        self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)

    def test_alias_high_8(self):
        self.assertEqual(len(ALIASES), 8)
        for alias, canon in ALIASES:
            self._check_alias(alias, canon)

    def test_alias_row_inherits_canon_category(self):
        # ラフ×ラフ = major → 齋藤有紗 별칭 행도 major. 나머지는 underground 정본.
        self.assertEqual(self.tby[NORM("齋藤有紗")].get("category"), "major")
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is None:
                self.assertEqual(alias, "蓼丸いちれん")
            else:
                self.assertEqual(row.get("category"), self.pby[NORM(canon)].get("category"), alias)
            self.assertIsNone(self.pby.get(NORM(alias)), alias)

    def test_monodoll_members_filled(self):
        p = self.pby[NORM("MONODOLL")]
        self.assertEqual(p.get("members"), list(MONODOLL_MEMBERS))
        self.assertEqual(p.get("memberCount"), 2)
        self.assertEqual(len(p.get("membersKo") or []), 2)
        mp = p.get("memberProfiles") or []
        self.assertEqual([m["name"] for m in mp], list(MONODOLL_MEMBERS))
        self.assertTrue(all(m.get("photo") for m in mp))
        self.assertTrue(all(m.get("xUrl", "").startswith("https://x.com/") for m in mp))
        for m in mp:
            self.assertTrue((ROOT / m["photo"]).is_file(), m["photo"])
            self.assertTrue(str(m.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), m)
        row = self.tby[NORM("MONODOLL")]
        self.assertEqual(row.get("members"), list(MONODOLL_MEMBERS))
        self.assertEqual(len(row.get("memberProfiles") or []), 2)

    def test_recore_members_filled(self):
        p = self.pby[NORM("Re:CØRE")]
        self.assertEqual(p.get("members"), list(RECORE_MEMBERS))
        self.assertEqual(p.get("memberCount"), 5)
        self.assertEqual(len(p.get("membersKo") or []), 5)
        mp = p.get("memberProfiles") or []
        self.assertEqual([m["name"] for m in mp], list(RECORE_MEMBERS))
        self.assertTrue(all(m.get("photo") for m in mp))
        for m in mp:
            self.assertTrue((ROOT / m["photo"]).is_file(), m["photo"])
        row = self.tby[NORM("Re:CØRE")]
        self.assertEqual(row.get("members"), list(RECORE_MEMBERS))
        self.assertEqual(len(row.get("memberProfiles") or []), 5)


class Round19NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_41_profiles_rows(self):
        self.assertEqual(len(NEWPROF), 41)
        self.assertEqual(len(X_HANDLE_NAMES), 28)
        self.assertEqual(len(OFFICIAL_NAMES), 8)
        self.assertEqual(len(NO_LINK_NAMES), 12)
        self.assertEqual(len({NORM(n) for n in NEWPROF}), 41)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertIn("라운드19", p.get("evidence") or "", name)
            links = p.get("links") or {}
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            if name in X_HANDLE_NAMES:
                self.assertTrue(links.get("x", "").startswith("https://x.com/"), name)
            elif name in ("畑美紗起", "ピンク・レディー"):
                # 2027-01-01 new_sns_scan 검증 병합: 공식 X 확인 → x 추가(畑美紗起 @misaki_hata · ピンク・レディー @PinkLady_VICTOR).
                self.assertIn(links.get("x"), ("https://x.com/misaki_hata", "https://x.com/PinkLady_VICTOR"), name)
            elif name not in HIDDENGEM2_20270103:
                self.assertNotIn("x", links, name)
            if name in OFFICIAL_NAMES:
                self.assertTrue(str(links.get("official", "")).startswith("https://"), name)
            if name in YT_BATCH4_LINKS:
                # 2027-01-01 new_sns_scan 검증 병합으로 다른 SNS 칸이 함께 채워질 수 있다 — YouTube 값만 대조.
                self.assertEqual(links.get("youtube"), YT_BATCH4_LINKS[name], name)
            elif name in NO_LINK_NAMES:
                self.assertEqual(links, {}, name)
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            # 팀 DB 링크는 프로필 링크에 그대로 보존된다. 프로필에는 2026-12-30 SNS 발굴 반영으로
            # 빈칸(kind)이 더해질 수 있어(예: 田中れいな tiktok · 後藤萌咲/平松可奈子/福本大晴/彩羽真矢/宮田愛萌/ピンク・レディー)
            # 부분집합 관계로 확인한다.
            for k, u in (row.get("links") or {}).items():
                self.assertEqual(links.get(k), u, (name, k))

    def test_photos_29(self):
        self.assertEqual(len(PHOTO_NAMES), 29)
        self.assertEqual(len(BLANK_PHOTO), 12)
        photos = []
        for name in PHOTO_NAMES:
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
            self.assertEqual(self.tby[NORM(name)].get("photo"), p["photo"], name)
            if name == WIKIMEDIA_PHOTO:
                self.assertTrue(str(p.get("photoSource") or "").startswith("Wikimedia Commons (File:"), name)
                self.assertEqual(p.get("photoLicense"), "CC BY 4.0", name)
                self.assertTrue(p.get("photoCredit"), name)
                self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://commons.wikimedia.org/wiki/File:"), name)
            elif name == OFFICIAL_SITE_PHOTO:
                self.assertEqual(p.get("photoSource"), "official_site", name)
                self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://www.jvcmusic.co.jp/"), name)
            else:
                self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
                self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), name)
        self.assertEqual(len(X_AVATAR_PHOTO), 27)
        self.assertEqual(len(set(photos)), 29)
        # 공식 사진 미확인 12팀은 빈칸(가짜 금지) — 프로필·팀 행 모두 photo 키 없음
        for name in BLANK_PHOTO:
            if name in HIDDENGEM2_20270103:
                continue  # 2027-01-03 숨은 대어 배치2 X 아바타로 사진 보강
            p = self.pby[NORM(name)]
            self.assertNotIn("photo", p, name)
            self.assertNotIn("photoSource", p, name)
            self.assertNotIn("photo", self.tby[NORM(name)], name)

    def test_no_minor_protection_flags_on_new_teams(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(p.get("excludeFromRanking"), True, name)
            self.assertIsNot(p.get("excludeFromPromotion"), True, name)
            self.assertIsNone(p.get("privacyNotice"), name)
            if name not in HIDDENGEM_20270103 and name not in HIDDENGEM2_20270103:
                self.assertFalse(p.get("memberProfiles"), name)
            row = self.tby[NORM(name)]
            self.assertIsNot(row.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(row.get("excludeFromRanking"), True, name)
            self.assertIsNot(row.get("excludeFromPromotion"), True, name)
            self.assertIsNone(row.get("privacyNotice"), name)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(has_ko(p.get("bioJa", "")), (name, "bioJa"))
            if name == "まりなす":
                # 2026-12-31 라운드23 별칭 승격으로 빈 members 보강(燈舞りん·鈴鳴すばる — VEXZ 공식 二人組).
                self.assertEqual(p.get("members"), ["燈舞りん", "鈴鳴すばる"])
                continue
            if name not in HIDDENGEM_20270103 and name not in HIDDENGEM2_20270103:
                self.assertFalse(p.get("members"), name)

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), len(live.load("data/idol_team_profiles.json")["teams"]), "팀당 한 줄 == 프로필 팀 수")
        self.assertNotIn("twitter.com/", text)


class Round19CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round19(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드19 병합 후(기준 origin/main f1f1e6b5): 팀 5,143 · idol 3,737 · 커버 3,408 = 91.20% · 빈 idol 329 · 프로필 2,451.
        # 2026-12-30 라운드20 병합 뒤(기준 origin/main d4549a50 · 자동싱크 22:19 포털 재수집 뒤): 팀 5,186 · idol 3,788 · 커버 3,427 = 90.47% ·
        #  빈 idol 361 · 프로필 2,476 · artist 1,337 · artist(category) 1,147 · major 486.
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
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-30 밤 자동싱크 롤오버로 12/30 단발 공연 팀(AiR 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is None:
                self.assertEqual(alias, "蓼丸いちれん")
                continue
            self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_ranking_untouched_except_membercounts(self):
        live.assert_member_followers_invariants(self)
        self.assertEqual([m for m in self.mf["members"] if m.get("category") is None], [])
        self.assertEqual([t for t in self.mf["teams"] if t.get("category") is None], [])
        # MONODOLL(1,258위) · Re:CØRE(152위) — 2027-01-02 X 미수집 멤버 실측으로 둘 다 X 랭킹 편입.
        rank_names = {NORM(t["name"]) for t in self.mf["teams"]}
        self.assertIn(NORM("MONODOLL"), rank_names)
        self.assertIn(NORM("Re:CØRE"), rank_names)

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
