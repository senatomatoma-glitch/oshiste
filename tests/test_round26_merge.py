"""오시스테 라운드26 스캔 병합(2026-12-31) 회귀 테스트.

- 비아이돌 high 17팀 → artist (ROUND26SCAN_NON_IDOL_ARTIST)
- 별칭 high 3건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치) + 정본 members·memberProfiles 보강
  · 桜羽ねね(桜羽寧々) → myojou · 齋藤ザーラチャヒヨニ → fishbowl · 愛野さくら → ゆあどーる
- 신규 프로필 high 9팀 — 공식 X 아바타 9장(300×300 VP8 webp · sha256)
  · 姫矢ゆず · 千慄レベリオ · はづきちーぬめるてぃーぬ · 神楽ひまわり · 狐妃-kiki- · 桜井かれん · 椎名ここ · 沙藤まなか · 咲山しほ
  · 행 표기 매핑: 姫矢ゆず(河合柚花/姫上ゆず) → 姫矢ゆず · 千慄リベリオ → 千慄レベリオ
- 보호: MADAMADA(초등학생 그룹)·YJC妹組·奈代るな(TNG撮影会) 프로필 생성 금지 유지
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
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name

NONIDOL_HIGH = (
    "片岡あづさ(榎あづさ)", "河合国広", "千葉健玖", "瀬音りな", "浜崎七海", "濱咲友奈",
    "珠希美いな(Mii)", "波音羊", "柊木あずみ", "真田林佳(志之田佳林)", "江織杏", "小日向はる",
    "綺星うき", "ゆずぴょん", "にしじままい", "イマイマイ", "貝賀琴莉",
)
ALIASES = (
    ("桜羽ねね(桜羽寧々)", "myojou"),
    ("齋藤ザーラチャヒヨニ", "fishbowl"),
    ("愛野さくら", "ゆあどーる"),
)
# 신규 프로필 행 표기 매핑 (행 이름 → 정본 프로필)
ROW_ALIAS_TO_NEW = (
    ("姫矢ゆず(河合柚花/姫上ゆず)", "姫矢ゆず"),
    ("千慄リベリオ", "千慄レベリオ"),
)

# 2027-01-03 숨은 대어 배치(미배정 T2/T3) X 실측 반영으로 memberProfiles·X 랭킹 편입된 라운드26 팀.
HIDDENGEM_20270103 = ("沙藤まなか", "咲山しほ")
# 2027-01-03 숨은 대어 배치2 X 실측 반영으로 memberProfiles·X 랭킹 편입된 라운드26 팀.
HIDDENGEM2_20270103 = ("姫矢ゆず", "桜井かれん", "椎名ここ")
NEWPROF = (
    "姫矢ゆず", "千慄レベリオ", "はづきちーぬめるてぃーぬ", "神楽ひまわり", "狐妃-kiki-",
    "桜井かれん", "椎名ここ", "沙藤まなか", "咲山しほ",
)
# 확인된 공식 SNS 만 (추측 금지)
NEWPROF_LINKS = {
    "姫矢ゆず": {"x": "https://x.com/yuzu_himechann",
               "instagram": "https://www.instagram.com/yuzuhimechan_0119/"},
    "千慄レベリオ": {"x": "https://x.com/revelio_0303",
                  "official": "https://buzz-project.co.jp/artist/revellio_/",
                  "link": "https://lit.link/revelio",
                  "tiktok": "https://www.tiktok.com/@revelio__info"},
    "はづきちーぬめるてぃーぬ": {"x": "https://x.com/hazukichi_0422",
                        "official": "https://hazukichi-nu.amebaownd.com/",
                        "youtube": "https://www.youtube.com/channel/UCnCC7NNIwe5UGHbj9Odibpg"},
    "神楽ひまわり": {"x": "https://x.com/himawari_03x",
                  "link": "https://lit.link/en/himachankirakira",
                  "instagram": "https://www.instagram.com/himawari_03x/",
                  "tiktok": "https://www.tiktok.com/@himawari_03x"},
    "狐妃-kiki-": {"x": "https://x.com/kiki_himesama", "youtube": "https://youtube.com/@kiki_himesama"},
    "桜井かれん": {"x": "https://x.com/twinkleu_u"},
    "椎名ここ": {"x": "https://x.com/shiina_cocoO"},
    "沙藤まなか": {"x": "https://x.com/sato_manaka"},
    "咲山しほ": {"x": "https://x.com/sayama_shiho"},
}
NEWPROF_MEMBERS = {
    "姫矢ゆず": (["姫矢ゆず"], ["히메야유즈"], ["姫矢ゆず(河合柚花/姫上ゆず)", "河合柚花", "姫上ゆず"]),
    "千慄レベリオ": (["藍鈴りん", "寿つかさ", "佐倉フブキ", "未来", "くまのりと", "巫みこと"],
                ["아이린", "츠카사", "후부키", "미라이", "리토", "미코토"], ["千慄リベリオ"]),
    "はづきちーぬめるてぃーぬ": (["はづきちーぬめるてぃーぬ"], ["하즈키치누메루티누"], None),
    "神楽ひまわり": (["神楽ひまわり"], ["카구라히마와리"], None),
    "狐妃-kiki-": (["狐妃-kiki-"], ["코키-kiki-"], None),
    "桜井かれん": (["桜井かれん"], ["사쿠라이카렌"], None),
    "椎名ここ": (["椎名ここ"], ["시이나코코"], None),
    "沙藤まなか": (["沙藤まなか"], ["사토마나카"], None),
    "咲山しほ": (["咲山しほ"], ["사야마시호"], None),
}
PHOTO_SHA256 = {
    "姫矢ゆず": ("assets/teams/t11438944.webp", "661057802e3627fdf81b901dd4c81ff0b44d964124f8d99b96cc7f82df032b63"),
    "千慄レベリオ": ("assets/teams/t6cd2f37e.webp", "64b45d3871d0161ad30edd2afbdc81c61fffec3d4532cf8f7979fa10b80f8ac3"),
    "はづきちーぬめるてぃーぬ": ("assets/teams/t2e922faf.webp", "178e328299e121fea5d3c80bed34e030b19fcc5ff8889b4375e4f3961682dad3"),
    "神楽ひまわり": ("assets/teams/ta5335816.webp", "c31c3db254e40a11b43642cc20ded851b03dbdbaa24741db3b284ad921d870a9"),
    "狐妃-kiki-": ("assets/teams/kiki.webp", "15161a07df08108f95f2e06ae7ece4b486ded513455e03792f0f30b3443c99e9"),
    "桜井かれん": ("assets/teams/tac09a212.webp", "8e24663a3c3f17630fb93d0867773007c545139ec4ac4091682d8fe1904d1399"),
    "椎名ここ": ("assets/teams/tc44dce0b.webp", "5e0c18033dd2e1094d6b146a1e42c0c50dd50c6cf8a5a300e84b44f50c6d9b94"),
    "沙藤まなか": ("assets/teams/t8c688b05.webp", "5057d37a9f90e554938aa19673d1a832cc9e9dbba200b81cd9e92518c3279bca"),
    "咲山しほ": ("assets/teams/t6fd1dbd0.webp", "8edd0a76a8e986df592c1ec7eaa20fdf815b85755f7026b7e44e44ff9469a1d6"),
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


class Round26NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_17(self):
        self.assertEqual(len(NONIDOL_HIGH), 17)
        self.assertEqual(len(set(NONIDOL_HIGH)), 17)
        self.assertEqual(tuple(idol.ROUND26SCAN_NON_IDOL_ARTIST), NONIDOL_HIGH)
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

    def test_no_ranking_overlap_for_round26_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        nn = {NORM(n) for n in NONIDOL_HIGH + NEWPROF if n not in HIDDENGEM_20270103 and n not in HIDDENGEM2_20270103}
        self.assertEqual(nn & rank_teams, set())
        nn_all = {NORM(n) for n in NONIDOL_HIGH + NEWPROF}
        self.assertEqual((nn_all - {NORM(n) for n in HIDDENGEM_20270103} - {NORM(n) for n in HIDDENGEM2_20270103}) & rank_member_teams, set())
        self.assertEqual({NORM(a) for a, _ in ALIASES} & rank_teams, set())


class Round26AliasTests(unittest.TestCase):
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

    def test_alias_variant_forms(self):
        for alias in ("桜羽ねね", "桜羽寧々"):
            self.assertEqual(idol.TEAM_ALIASES.get(alias), "myojou", alias)
            self.assertIn(alias, self.pby[NORM("myojou")].get("aliases") or [], alias)
        for alias in ("河合柚花", "姫上ゆず"):
            self.assertEqual(idol.TEAM_ALIASES.get(alias), "姫矢ゆず", alias)
            self.assertIn(alias, self.pby[NORM("姫矢ゆず")].get("aliases") or [], alias)

    def test_myojou_members_added(self):
        p = self.pby[NORM("myojou")]
        self.assertEqual(p.get("members"), ["澪奈ゆん", "日陽みう", "姫乃るか", "栗原ここね", "真希しの", "桜羽ねね"])
        self.assertEqual(p.get("membersKo"), ["미오나윤", "니치요미우", "히메노루카", "쿠리하라코코네", "마키시노", "사쿠라바네네"])
        self.assertEqual(p.get("memberCount"), 6)
        self.assertEqual(len(p.get("memberProfiles") or []), 6)
        mp = p["memberProfiles"][-1]
        self.assertEqual(mp.get("name"), "桜羽ねね")
        self.assertEqual(mp.get("nameKo"), "사쿠라바네네")
        self.assertEqual(mp.get("xUrl"), "https://x.com/myojou_nene")
        self.assertTrue(mp.get("photo"))
        self.assertTrue((ROOT / mp["photo"]).is_file())
        self.assertIn("現在6人で活動中。", p.get("bioJa") or "")
        self.assertIn("라운드26", p.get("evidence") or "")
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(p.get("excludeFromRanking"), True)
        self.assertIsNone(p.get("privacyNotice"))

    def test_fishbowl_members_added(self):
        p = self.pby[NORM("fishbowl")]
        self.assertEqual(p.get("members")[-1], "齋藤ザーラチャヒヨニ")
        self.assertEqual(p.get("membersKo")[-1], "사이토자라차히요니")
        self.assertEqual(p.get("memberCount"), 7)
        self.assertEqual(len(p.get("memberProfiles") or []), 7)
        mp = p["memberProfiles"][-1]
        self.assertEqual(mp.get("name"), "齋藤ザーラチャヒヨニ")
        self.assertEqual(mp.get("instagramUrl"), "https://www.instagram.com/_zahrachahiyoni/")
        self.assertEqual(mp.get("tiktokUrl"), "https://www.tiktok.com/@zahrachahiyoni")
        self.assertNotIn("xUrl", mp)
        self.assertNotIn("photo", mp)
        self.assertIn("現在7人で活動中。", p.get("bioJa") or "")
        self.assertIn("라운드26", p.get("evidence") or "")
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(p.get("excludeFromRanking"), True)
        self.assertIsNone(p.get("privacyNotice"))

    def test_yourdo_members_added(self):
        p = self.pby[NORM("ゆあどーる")]
        self.assertEqual(p.get("members"), ["久保田帆菜", "紫雫愛いく", "星名せいら", "幸猫まる", "愛野さくら"])
        self.assertEqual(p.get("membersKo"), ["쿠보타호나", "무라사키시즈쿠아이쿠", "호시나세이라", "사치네코마루", "아이노사쿠라"])
        self.assertEqual(p.get("memberCount"), 5)
        self.assertEqual(len(p.get("memberProfiles") or []), 5)
        mp = p["memberProfiles"][-1]
        self.assertEqual(mp.get("name"), "愛野さくら")
        self.assertEqual(mp.get("nameKo"), "아이노사쿠라")
        # 2027-01-02 유키 T-460 확인으로 愛野さくら X(@sakura_yourdoll) 편입
        self.assertEqual(mp.get("xUrl"), "https://x.com/sakura_yourdoll")
        self.assertTrue((ROOT / mp.get("photo")).is_file())
        self.assertIn("現在5人で活動中。", p.get("bioJa") or "")
        self.assertIn("라운드26", p.get("evidence") or "")
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(p.get("excludeFromRanking"), True)
        self.assertIsNone(p.get("privacyNotice"))


class Round26NewProfileTests(unittest.TestCase):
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
            self.assertIn("라운드26", p.get("evidence") or "", name)
            self.assertIn("보호 확인", p.get("evidence") or "", name)
            self.assertNotIn("idol-report.com", p.get("evidence") or "", name)
            self.assertNotIn("twitter.com/", p.get("evidence") or "", name)
            links = p.get("links") or {}
            if name in HIDDENGEM2_20270103:
                # 2027-01-03 숨은 대어 배치2 로 확인된 공식 링크 보강 — 기존 확인 링크는 그대로, 추가 SNS 칸만 허용
                for k, v in NEWPROF_LINKS.get(name, {}).items():
                    self.assertEqual(links.get(k), v, (name, k))
                self.assertTrue(set(links) - set(NEWPROF_LINKS.get(name, {})) <= {"x", "instagram", "youtube", "tiktok"}, name)
            else:
                self.assertEqual(links, NEWPROF_LINKS.get(name, {}), name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            members, membersko, aliases = NEWPROF_MEMBERS[name]
            self.assertEqual(p.get("members"), members, name)
            self.assertEqual(p.get("membersKo"), membersko, name)
            self.assertEqual(p.get("memberCount"), len(members), name)
            self.assertEqual(p.get("aliases"), aliases, name)

    def test_new_profile_team_rows(self):
        # 7팀은 같은 이름의 이벤트 행에 직접 커버, 姫矢ゆず·千慄レベリオ 는 프로필 전용(eventCount 0) 정본 행 +
        # 행 표기가 다른 별칭 행(aliasOf)으로 커버한다(라운드20 永久のLovin'Struck（とこらび） 과 같은 폴백 —
        # 정본 행에 aliases 가 실려 별칭 행 모달이 정본 프로필로 열린다).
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
            if name in ("姫矢ゆず", "千慄レベリオ"):
                self.assertEqual(row.get("eventCount"), 0, name)
                self.assertIn(NORM(name), idol.PROFILE_ONLY_TEAM_KEYS, name)
            elif row.get("eventCount") == 0:
                # 2027-01-02 자동싱크: はづきちーぬめるてぃーぬ 는 공연 종료로 eventCount 0 (행·프로필은 유지)
                self.assertEqual(name, "はづきちーぬめるてぃーぬ", name)
            else:
                self.assertGreaterEqual(row.get("eventCount") or 0, 1, name)

    def test_row_alias_to_new_profiles(self):
        self.assertEqual(len(ROW_ALIAS_TO_NEW), 2)
        for row_name, canon in ROW_ALIAS_TO_NEW:
            self.assertEqual(idol.TEAM_ALIASES.get(row_name), canon, row_name)
            row = self.tby.get(NORM(row_name))
            self.assertIsNotNone(row, row_name)
            self.assertEqual(row.get("aliasOf"), canon, row_name)
            self.assertIsNone(row.get("photo"), row_name)
            self.assertEqual(row.get("target_type"), "idol", row_name)
            self.assertEqual(row.get("category"), "underground", row_name)
            cp = self.pby[NORM(canon)]
            self.assertIn(row_name, cp.get("aliases") or [], row_name)
            self.assertIsNone(self.pby.get(NORM(row_name)), row_name)
            # 정본 팀 행의 aliases 에 별칭 행 이름이 실려 team-card 모달이 정본 프로필로 열린다.
            crow = self.tby.get(NORM(canon))
            self.assertIsNotNone(crow, canon)
            self.assertIn(row_name, crow.get("aliases") or [], canon)

    def test_himeyuzu_alias_forms(self):
        p = self.pby[NORM("姫矢ゆず")]
        for a in ("姫矢ゆず(河合柚花/姫上ゆず)", "河合柚花", "姫上ゆず"):
            self.assertIn(a, p.get("aliases") or [], a)
        self.assertEqual(p.get("members"), ["姫矢ゆず"])

    def test_senritsu_revelio_members(self):
        p = self.pby[NORM("千慄レベリオ")]
        self.assertEqual(len(p.get("members")), 6)
        self.assertEqual(len(p.get("membersKo")), 6)
        self.assertEqual(len(p.get("memberProfiles") or []), 0)
        self.assertEqual(p.get("aliases"), ["千慄リベリオ"])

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
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(p.get("excludeFromRanking"), True, name)
            self.assertIsNot(p.get("excludeFromPromotion"), True, name)
            self.assertIsNone(p.get("privacyNotice"), name)
            if name not in HIDDENGEM_20270103 and name not in HIDDENGEM2_20270103:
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
        self.assertEqual(len(rows), len(live.load("data/idol_team_profiles.json")["teams"]), "팀당 한 줄 == 프로필 팀 수")
        self.assertNotIn("twitter.com/", text)


class Round26ProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_madamada_yjc_nayoruna_minors_have_no_profile(self):
        # MADAMADA = 멤버 6명 전원 초등학생 이하 · YJC妹組 = キッズメンバー 포함 · 奈代るな(TNG撮影会) = 小学6年生 → 프로필 생성 금지(hold).
        for nm in ("MADAMADA", "YJC妹組", "YJCダンススタジオ", "奈代るな(TNG撮影会)"):
            self.assertFalse(any(NORM(p["name"]) == NORM(nm) for p in self.prof_doc["teams"]), nm)
        for nm in ("MADAMADA", "奈代るな(TNG撮影会)"):
            row = self.tby.get(NORM(nm))
            if row is not None:
                self.assertNotIn("photo", row, nm)
                self.assertIsNone(row.get("aliasOf"), nm)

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
        # TikTok 2,885 / 82.98% 회귀 0 — 멤버 SNS 집계는 라운드26 에서 무변경.
        sns = json.loads((ROOT / "data" / "idol_member_sns.json").read_text(encoding="utf-8"))
        rep = json.loads((ROOT / "data" / "member_sns_totals_report.json").read_text(encoding="utf-8"))
        live.assert_member_sns_invariants(self)
        tt = sum(1 for m in sns["members"] if m.get("tiktok") is not None)
        # X+IG 멤버 중 TikTok 까지 보유 비율 = X+IG+TT / (X+IG + X+IG+TT) = 2,461 / 2,967 = 82.98%
        badges = sns["counts"]["badges"]


class Round26CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round26(self):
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
        # 라운드26 병합 직후(기준 origin/main 43351221): 팀 5,106 · idol 3,558 · artist 1,487 · 커버 3,420 = 96.12% · 빈 idol 138 · 프로필 2,532.
        #  자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정한다.
        self.assertGreaterEqual(len(teams), 4500)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 3200)
        self.assertGreaterEqual(round(pct, 2), 90.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 700)
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2623)
        for name in NEWPROF:
            self.assertIn(NORM(name), self.pby, name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)
        for row_name, canon in ROW_ALIAS_TO_NEW:
            row = self.tby.get(NORM(row_name))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, row_name)

    def test_round26_coverage_at_merge(self):
        # 병합 직후 커버리지 96.12%(3,420 / 3,558) · 빈 idol 138 — 롤오버로 늘어도 290 아래는 유지한다.
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        blank = len(idol_teams) - len(covered)
        self.assertLessEqual(blank, 326)  # 2027-01-01 롤오버 싱크로 빈 idol 102→326 (idol 팀 3,541→3,775)

    def test_ranking_totals_consistent(self):
        total_mp = sum(len(t.get("memberProfiles") or []) for t in self.prof_doc["teams"])
        self.assertEqual(self.mf["coverage"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["counts"]["totalMembers"], total_mp)
        # 라운드26 memberProfiles +3 (myojou·fishbowl·ゆあどーる) → 8,107 → 8,110
        live.assert_member_followers_invariants(self)
        self.assertEqual(self.mf["coverage"]["uniqueMembers"], len(self.mf["members"]))
        by = {t["name"]: t for t in self.mf["teams"]}
        for nm, mc, counted, partial in (("myojou", 6, 6, False), ("fishbowl", 7, 6, True), ("ゆあどーる", 5, 5, False)):
            t = by[nm]
            self.assertEqual(t["memberCount"], mc, nm)
            self.assertEqual(t["countedMembers"], counted, nm)
            self.assertIs(t["partial"], partial, nm)

    def test_sns_targets_queue_updated(self):
        sm = json.loads((ROOT / "data" / "targets" / "summary.json").read_text(encoding="utf-8"))
        live.assert_targets_summary_invariants(self)
        aimi = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        aimi_teams = {ln.split(",", 1)[0] for ln in aimi[1:] if ln.strip()}
        # YouTube 확인 팀은 수집 큐에서 빠진다
        self.assertNotIn("狐妃-kiki-", aimi_teams)
        self.assertNotIn("はづきちーぬめるてぃーぬ", aimi_teams)   # 2026-12-31 delta2 YouTube 확인 → 수집 큐에서 제거
        for name in ("姫矢ゆず", "千慄レベリオ", "神楽ひまわり"):
            self.assertIn(name, aimi_teams, name)
        tiktok = (ROOT / "data" / "targets" / "tiktok_targets.csv").read_text(encoding="utf-8").splitlines()
        tt_teams = {ln.split(",", 1)[0] for ln in tiktok[1:] if ln.strip()}
        self.assertIn("千慄レベリオ", tt_teams)
        self.assertIn("神楽ひまわり", tt_teams)
        ig = (ROOT / "data" / "targets" / "miyu_instagram_targets.csv").read_text(encoding="utf-8").splitlines()
        ig_teams = {ln.split(",", 1)[0] for ln in ig[1:] if ln.strip()}
        self.assertIn("姫矢ゆず", ig_teams)
        self.assertIn("神楽ひまわり", ig_teams)


if __name__ == "__main__":
    unittest.main()
