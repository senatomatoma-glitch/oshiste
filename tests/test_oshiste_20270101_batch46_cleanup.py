# -*- coding: utf-8 -*-
"""오시스테 — 유키 배치 4·6 졸업·탈퇴 정리 + 신멤버 8명 반영 (2027-01-01) 회귀 테스트.

공식 X 원문(fxtwitter) · 공식 사이트만 사용(idol-report 계열 출처 0건).
배치 4 (151~200위): 졸업 11명 + 羽桜いちか(실효 11월 하순) 제거 · 신멤버 4명(あまの·朝日奈愛·上川真凜·彩凪渚).
  · 大スッキ♡新党！ 개명 예고 — 새 이름 미확정 → 변경 없음(메모만).
배치 6 (251~300위): 졸업 6명(櫻井さり·弥羅愛華·百合乃心花·夏音れいら·熊乃しおん·春夏秋冬サラ) + AOI 탈퇴 제거 · 신멤버 4명(微睡ねむ·汐見なの·優木ちひろ·睡星ねむこ).
  · 市ノ瀬律(大宮I☆DOLL)은 2027-06-17 졸업 예정(Office DMW 공식) → 유지.
  · 2027-01-01 이후 졸업 예정(若林春来 2027-04-04 · 須藤あすか 2027-01-17 · 藍沢あい 2027-02-18 · 宇佐こもも 2027-01-21) → 유지.
보호: Cocotte そら #js6 유지 · 키즈 3팀(MADAMADA·YJC妹組(YJCダンススタジオ)·奈代るな(TNG撮影会)) 프로필 0건 유지.
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEAMS = {
    "戦国アニマル極楽浄土": {
        "members": ["花菱瑠璃", "杜野ここあ", "火蜥蜴いず", "蒼蝶莉奈", "緋狼紫稀", "きさきさき"],
        "memberCount": None,
        "bioJa": "「個性派アニマルダンス＆ボーカル」を掲げる東京拠点の6人組アイドル",
        "bio": "‘개성파 애니멀 댄스&보컬’을 내건 도쿄 거점 6인조 아이돌",
    },
    "As a Cutie Pomeranian": {
        "members": ["渡辺みくる", "柊七海", "宮苑みゆ", "星乃りり", "あまの"],
        "memberCount": 5,
        "bioJa": "As a Cutie Pomeranianは東京都を拠点に活動するアイドルグループ。ひとことで言うと「可愛い」。現在5人で活動中。",
        "bio": None,
    },
    "UPローチ": {
        "members": ["月乃ゆあ", "神楽のあ", "藤城りこ", "兎月みう", "姫宮れむ", "水沢永愛"],
        "memberCount": 6,
        "bioJa": "UPローチは東京都を拠点に活動するアイドルグループ。ひとことで言うと「楽しい笑顔ハイテンション」。現在6人で活動中。",
        "bio": None,
    },
    "シンデレラ宣言！": {
        "members": ["KANON", "KUTSUSHI", "RON", "HINATA", "NANA"],
        "memberCount": 5,
        "bioJa": "シンデレラ宣言！は2020年結成、東京都を拠点に活動するアイドルグループ。ひとことで言うと「王道系」。現在5人で活動中。",
        "bio": None,
    },
    "フルコース": {
        "members": ["水上凜巳花", "桜咲みはね", "金城まき", "小葉こな", "鈴木遥夏", "中川心"],
        "memberCount": 6,
        "bioJa": "フルコースは2026年結成、東京都を拠点に活動するアイドルグループ。現在6人で活動中。",
        "bio": None,
    },
    "RiNCENT♯": {
        "members": ["伏見りほ", "雪乃椛鈴", "小松せな", "加山三稀", "本気すず", "森本栞菜", "琴吹ゆず"],
        "memberCount": 7,
        "bioJa": "RiNCENT♯は東京都を拠点に活動するアイドルグループ。ひとことで言うと「王道系」。現在7人で活動中。",
        "bio": None,
    },
    "FLORERISA": {
        "members": ["朝日奈愛"],
        "memberCount": 5,
        "bioJa": "2021年3月6日elseedとしてデビュー 2022年1月みんなの笑顔を咲かせますをコンセプトに 『FloreRisa-フロレリーサ-』として生まれ変わり活動中！",
        "bio": None,
    },
    "フィルフェリーチェ": {
        "members": ["小牧さゆ", "渡邊由依", "音海りむ", "立花すずか", "松本恵舞"],
        "memberCount": 5,
        "bioJa": "フィルフェリーチェは2025年結成、東京都を拠点に活動するアイドルグループ。ひとことで言うと「幸せ可愛い愛」。現在5人で活動中。",
        "bio": None,
    },
    "MORE*": {
        "members": ["都木渚沙", "田原和夏", "恋羽りんか", "汐森すみれ"],
        "memberCount": 4,
        "bioJa": "MORE*は2022年結成、東京都を拠点に活動するアイドルグループ。ひとことで言うと「王道系マリン」。現在4人で活動中。",
        "bio": None,
    },
    "アイドルカレッジ": {
        "members": ["志賀乃愛", "熊里あかり", "伊藤歌音", "高橋舞夏", "今野穂乃花", "石塚 汐花", "若林春来", "峯島叶夢",
                    "島田詩音", "藤代梨々花", "石井千鶴", "三ツ矢真歩", "上川真凜", "彩凪渚"],
        "memberCount": 17,
        "bioJa": "アイドルカレッジは2009年結成、東京都を拠点に活動するアイドルグループ。ひとことで言うと「育成型正統派王道系」。",
        "bio": None,
    },
    "サクヤコノハナ": {
        "members": ["チェヨン", "山田雛", "星川せれな", "神楽いのり", "七瀬美桜", "結城なお", "月宮なこ"],
        "memberCount": None,
        "bioJa": "サクヤコノハナは大阪府を拠点に活動するアイドルグループ。ひとことで言うと「可愛い」。現在7人で活動中。",
        "bio": None,
    },
    "ヴィランの掟": {
        "members": ["平野愛茉", "藍河なずな", "月詠姫乃", "微睡ねむ"],
        "memberCount": 5,
        "bioJa": "ヴィランの掟は東京都を拠点に活動するアイドルグループ。ひとことで言うと「悪魔闇」。",
        "bio": None,
    },
    "ネコプラpixx.": {
        "members": ["佐藤りりな", "白石すい", "奏歌らら", "月野るる", "増田みい", "小梨さわ", "那都奈つな"],
        "memberCount": 8,
        "bioJa": "ネコプラpixx.は2016年結成、東京都を拠点に活動するアイドルグループ。ひとことで言うと「ダークファンタジー個性派」。",
        "bio": None,
    },
    "大宮I☆DOLL": {
        "members": ["市ノ瀬律", "桜井ひとみ", "檽汐目", "九十九かんな", "双葉美咲"],
        "memberCount": 5,
        "bioJa": "大宮I☆DOLLは東京都を拠点に活動するアイドルグループ。ひとことで言うと「エモーショナル地域発信」。現在5人で活動中。",
        "bio": None,
    },
    "シュレーディンガーの犬": {
        "members": ["なのみゅー", "るるか", "いち", "ALM", "ELU"],
        "memberCount": 5,
        "bioJa": "シュレーディンガーの犬は2020年結成、東京都を拠点に活動するアイドルグループ。現在5人で活動中。",
        "bio": None,
    },
    "ワッツ◎さーくる": {
        "members": ["宇佐こもも", "廣瀬ぴぃ", "涼風ねる", "須藤あすか", "夢乃きらり", "春瀬わかな", "藍沢あい", "汐見なの", "優木ちひろ"],
        "memberCount": 9,
        "bioJa": "ワッツ◎さーくるは2020年結成、大阪府を拠点に活動するアイドルグループ。ひとことで言うと「ポップ個性派楽しい」。現在9人で活動中。",
        "bio": "2020년 결성, 오사카를 거점으로 활동하는 9인조 아이돌 그룹. 한마디로 '팝·개성파·즐거움'.",
    },
    "るるぱにっく!!": {
        "members": ["夢月るあ", "御天羽えるは", "芽々実みる", "凛乃めあり", "睡星ねむこ"],
        "memberCount": 5,
        "bioJa": "るるぱにっく!!は東京都を拠点に活動するアイドルグループ。現在5人で活動中。",
        "bio": None,
    },
}

# 제거 19명 — (팀, 이름, 랭킹 핸들 or None)
REMOVED = [
    # 배치 4 (12)
    ("戦国アニマル極楽浄土", "豹真恋鈴", "senkyoku_korin"),
    ("As a Cutie Pomeranian", "二階堂まりぃ", "aacp_marii"),
    ("As a Cutie Pomeranian", "瀬良みむ", "aacp_mimu"),
    ("As a Cutie Pomeranian", "羽桜いちか", "aacp_ichika"),
    ("UPローチ", "夢日りか", "uproach_rika"),
    ("シンデレラ宣言！", "RINA", "rina_nyanyanya"),
    ("フルコース", "阿部菜々実", "fullco_nanami"),
    ("RiNCENT♯", "萌乃ゆき", "rincent_yuki"),
    ("FLORERISA", "三夜しゆり", None),
    ("フィルフェリーチェ", "本多りこ", "fulufuli_rico"),
    ("フィルフェリーチェ", "兎牙ハナ", "fulufuli_hana"),
    ("MORE*", "水瀬みお", None),
    # 배치 6 (7)
    ("サクヤコノハナ", "櫻井さり", None),
    ("ヴィランの掟", "弥羅愛華", "aika_villain"),
    ("ヴィランの掟", "百合乃心花", None),
    ("ネコプラpixx.", "夏音れいら", None),
    ("ネコプラpixx.", "熊乃しおん", None),
    ("大宮I☆DOLL", "春夏秋冬サラ", None),
    ("シュレーディンガーの犬", "AOI", "ao_nyaoo"),
]

# 신멤버 8명 — (팀, 프로필 dict, photo sha256)
NEW_MEMBERS = [
    ("As a Cutie Pomeranian", {"name": "あまの", "nameKo": "아마노", "photo": "assets/teams/asacutiepomeranian-m8.webp",
                               "xUrl": "https://x.com/aacp_amano", "tiktokUrl": "https://www.tiktok.com/@dameidoldesu"},
     "0f2cbe0fa83770778730c506dfaae1d184814fe704922638468d4e4b233d2b5f"),
    ("FLORERISA", {"name": "朝日奈愛", "nameKo": "아사히나 아이", "photo": "assets/teams/florerisa-m1.webp"},
     "13f135aeed0db10dc6aa39e6c6e3e715e68b3015ad8abc1c05f55e586f9b690a"),
    ("アイドルカレッジ", {"name": "上川真凜", "nameKo": "카미카와 마린", "photo": "assets/teams/icidolcollege-m13.webp",
                       "xUrl": "https://x.com/marin_chan_dayo"},
     "571d25d86287710f894d149f85557be54e4b6b72b3a7fab920271721ef83449f"),
    ("アイドルカレッジ", {"name": "彩凪渚", "nameKo": "나기나기", "photo": "assets/teams/icidolcollege-m14.webp",
                      "xUrl": "https://x.com/naginagi__0926"},
     "e9c1ca383ed0c79d1fa60911cc2decd6a99c5a38cb73f4c3cb65f612d79178ee"),
    ("ヴィランの掟", {"name": "微睡ねむ", "nameKo": "마도로미 네무", "photo": "assets/teams/villainnookite-m6.webp",
                   "xUrl": "https://x.com/nemu_villain", "tiktokUrl": "https://www.tiktok.com/@_oyasuminemu"},
     # 2027-01-01 — 배치 6 때는 인형 이미지가 잘못 매칭돼 있었음. 공식 X @nemu_villain 프사로 교체(steering 항목 4).
     "f7842ec6f3f6146dfd34309eb88f4bb041812dc5c02c4662df2a449ef4462d88"),
    ("ワッツ◎さーくる", {"name": "汐見なの", "nameKo": "시오미 나노", "photo": "assets/teams/whatscircle-m8.webp",
                       "xUrl": "https://x.com/nano_shiomi"},
     "d1465ef1b9c90e157db5f3c44ac0aa9185a9dbe1422a45c978500a42c6a47a8e"),
    ("ワッツ◎さーくる", {"name": "優木ちひろ", "nameKo": "유우키 치히로", "photo": "assets/teams/whatscircle-m9.webp",
                       "xUrl": "https://x.com/chihiro__yuki"},
     "dc8c96956ecd5ab00f0e7700a062a3c5f0b638ed5cc99b490cce4d3b980a9cee"),
    ("るるぱにっく!!", {"name": "睡星ねむこ", "nameKo": "스이세이 네무코", "photo": "assets/teams/rurupanicoffic-m5.webp",
                     "xUrl": "https://x.com/nemco_Gj"},
     "a910a810aff57f00fdeeaa0aa966b661755b37cf0e4a8ba46d34abd8f51f33ae"),
]

# 랭킹 등재 신멤버 7명 — (handle, rank, followers, tiktok or None)
NEW_RANK = {
    # 2027-01-01 松山あおい(X 26,506 · 407위) 랭킹 진입으로 407위 이하 전원 +1.
    # 2027-01-01 椎名みく(X 383 · 6,195위) 랭킹 진입으로 6,195위 이하 전원 +1.
    "aacp_amano": (3840, 1564, 523),
    "marin_chan_dayo": (3387, 2016, None),
    "naginagi__0926": (5897, 488, None),
    "nemu_villain": (6771, 162, 248),
    "nano_shiomi": (6309, 341, None),
    "chihiro__yuki": (6409, 302, None),
    "nemco_gj": (788, 13957, None),
}

OFFICIAL_EVIDENCE = {
    "戦国アニマル極楽浄土": ["x.com/senkyoku_info/status/2118372855889183176"],
    "As a Cutie Pomeranian": ["x.com/aacp_official/status/2127769684175188066", "x.com/aacp_official/status/2132489734773690786",
                              "x.com/aacp_official/status/2121196391611437138", "x.com/aacp_official/status/2125595604357399030",
                              "@aacp_amano", "tiktok.com/@dameidoldesu"],
    "UPローチ": ["x.com/uproach_0411/status/2136807293157294243"],
    "シンデレラ宣言！": ["x.com/cinsen_official/status/2117210140697096337"],
    "フルコース": ["x.com/FullCourse_idol/status/2134628747299193258"],
    "RiNCENT♯": ["x.com/rincent_idol/status/2130692660164001860"],
    "FLORERISA": ["x.com/FLORE_RISA/status/2104894022359937179", "x.com/FLORE_RISA/status/2112780916510876073", "oxroproject.com/assets/ai.webp"],
    "フィルフェリーチェ": ["x.com/fulufuli_info/status/2116181509325652046"],
    "MORE*": ["x.com/_MORE_official/status/2132822995186160096"],
    "アイドルカレッジ": ["x.com/ic_idolcollege/status/2126239628348850242", "x.com/ic_idolcollege/status/2128051556759068998"],
    "サクヤコノハナ": ["x.com/SKKH_official/status/2107455863007109274"],
    "ヴィランの掟": ["x.com/villainnookite/status/2114688680212516949", "x.com/villainnookite/status/2133932008778949037"],
    "ネコプラpixx.": ["x.com/NECOPLASTIC/status/2124090274762969307", "x.com/NECOPLASTIC/status/2134665182807036079"],
    "大宮I☆DOLL": ["x.com/idoll_omiya/status/2110362607802884305", "officedmw.com/info/6895333", "officedmw.com/info/6886382"],
    "シュレーディンガーの犬": ["x.com/schro_official/status/2130860868565086555"],
    "ワッツ◎さーくる": ["x.com/whatscircle/status/2130279484746351050"],
    "るるぱにっく!!": ["x.com/ruruPanicOffic/status/2118304569428152706"],
}
KIDS = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class Batch46Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.mf = _load("data/idol_member_followers.json")
        cls.ms = _load("data/idol_member_sns.json")
        cls.rep = _load("data/member_sns_totals_report.json")
        cls.tot = _load("data/idol_sns_totals.json")
        cls.snap = _load("data/follower_snapshots/2026-12-31.json")
        cls.pby = {t["name"]: t for t in cls.prof["teams"]}
        cls.tby = {t["name"]: t for t in cls.teams["teams"]}
        cls.mby = {t["name"]: t for t in cls.mf["teams"]}
        cls.sby = {t["name"]: t for t in cls.tot["teams"]}
        cls.mf_by_h = {m["handle"]: m for m in cls.mf["members"]}
        cls.ms_by_h = {m["handle"]: m for m in cls.ms["members"]}

    # ---------- 프로필 ----------
    def test_profiles_members_and_counts(self):
        for name, e in TEAMS.items():
            rec = self.pby[name]
            self.assertEqual(rec["members"], e["members"], name)
            self.assertEqual([m["name"] for m in rec["memberProfiles"]], e["members"], name)
            self.assertEqual(len(rec["membersKo"]), len(e["members"]), name)
            self.assertEqual(rec.get("memberCount"), e["memberCount"], name)
            self.assertEqual(rec.get("bioJa"), e["bioJa"], name)
            self.assertEqual(rec.get("bio"), e["bio"], name)
            if e["memberCount"] is not None:
                self.assertLessEqual(len(e["members"]), e["memberCount"], name)

    def test_teams_doc_mirrors_profiles(self):
        for name, e in TEAMS.items():
            row = self.tby[name]
            self.assertEqual(row["members"], e["members"], name)
            self.assertEqual([m["name"] for m in row["memberProfiles"]], e["members"], name)
            self.assertEqual(row.get("bioJa"), e["bioJa"], name)

    def test_removed_absent_everywhere(self):
        self.assertEqual(len(REMOVED), 19)
        self.assertEqual(sum(1 for r in REMOVED if r[2] is not None), 12)  # 랭킹 등재 핸들 12명
        for team, name, handle in REMOVED:
            rec = self.pby[team]
            self.assertNotIn(name, rec["members"], (team, name))
            self.assertNotIn(name, [m["name"] for m in rec["memberProfiles"]], (team, name))
            trow = self.tby.get(team)
            if trow is not None:
                self.assertNotIn(name, trow["members"], (team, name))
            if handle:
                self.assertNotIn(handle.lower(), {m["handle"] for m in self.mf["members"]}, handle)
                self.assertNotIn(handle.lower(), {m["handle"] for m in self.ms["members"]}, handle)
                self.assertNotIn(handle.lower(), self.snap["members"], handle)

    def test_new_member_profiles_and_avatars(self):
        self.assertEqual(len(NEW_MEMBERS), 8)
        for team, expected, sha in NEW_MEMBERS:
            rec = self.pby[team]
            mp = next(m for m in rec["memberProfiles"] if m["name"] == expected["name"])
            self.assertEqual(mp, expected, expected["name"])
            self.assertNotIn("instagramUrl", mp, expected["name"])
            self.assertNotIn("excludeFromRanking", mp, expected["name"])
            self.assertNotIn("excludeFromPromotion", mp, expected["name"])
            f = ROOT / expected["photo"]
            self.assertTrue(f.is_file(), expected["photo"])
            raw = f.read_bytes()
            self.assertEqual(raw[:4], b"RIFF")
            self.assertEqual(raw[8:12], b"WEBP")
            self.assertEqual(hashlib.sha256(raw).hexdigest(), sha, expected["photo"])
        # 朝日奈愛 — X 계정 @Flore_AsahinaAi 404 → 죽은 xUrl 넣지 않음
        asahina = self.pby["FLORERISA"]["memberProfiles"][0]
        self.assertNotIn("xUrl", asahina)

    def test_upcoming_2027_graduations_kept(self):
        self.assertIn("市ノ瀬律", self.pby["大宮I☆DOLL"]["members"])        # Office DMW 공식 2027-06-17 졸업 예정
        self.assertIn("若林春来", self.pby["アイドルカレッジ"]["members"])     # 2027-04-04
        self.assertIn("須藤あすか", self.pby["ワッツ◎さーくる"]["members"])     # 2027-01-17
        self.assertIn("藍沢あい", self.pby["ワッツ◎さーくる"]["members"])       # 2027-02-18
        self.assertIn("宇佐こもも", self.pby["ワッツ◎さーくる"]["members"])     # 2027-01-21

    def test_evidence_official_sources_only(self):
        for name, needles in OFFICIAL_EVIDENCE.items():
            ev = self.pby[name].get("evidence") or ""
            for needle in needles:
                self.assertIn(needle, ev, (name, needle))
            self.assertIn("2027-01-01 유키 배치", ev, name)
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json",
                    "data/idol_member_sns.json", "data/idol_sns_totals.json", "data/targets/miyu_member_ig_targets.csv",
                    "data/targets/missing_profiles.json", "data/targets/summary.json"):
            self.assertNotIn("idol-report.com", (ROOT / rel).read_text(encoding="utf-8"), rel)

    # ---------- 랭킹 ----------
    def test_ranking_counts_after_cleanup(self):
        c, cov = self.mf["counts"], self.mf["coverage"]
        self.assertEqual(c["members"], 6945)       # 6,949 − 12 + 7
        self.assertEqual(c["collected"], 7046)     # 7,050 − 12 + 7
        self.assertEqual(c["totalMembers"], 8075)  # 8,088 − 19 + 8
        self.assertEqual(c["teams"], 1386)
        self.assertEqual(c["partialTeams"], 155)
        self.assertEqual(c["fullTeams"], 1231)
        self.assertEqual(c["quarantined"], 1)
        self.assertEqual(cov["uniqueMembers"], 6945)
        self.assertEqual(cov["totalMembers"], 8075)
        self.assertEqual(cov["collected"], 7046)
        self.assertEqual(cov["ratio"], round(7046 / 8075.0, 4))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 555, "membersUnderground": 6390,
                                                 "teamsMajor": 59, "teamsUnderground": 1327})
        self.assertEqual([m["rank"] for m in self.mf["members"]], list(range(1, 6946)))
        self.assertEqual([t["rank"] for t in self.mf["teams"]], list(range(1, 1387)))

    def test_new_member_ranking_rows(self):
        for handle, (rank, x, tt) in NEW_RANK.items():
            m = self.mf_by_h[handle]
            self.assertEqual(m["rank"], rank, handle)
            self.assertEqual(m["followers"], x, handle)
            self.assertTrue((ROOT / m["photo"]).is_file(), m["photo"])
            s = self.ms_by_h[handle]
            self.assertEqual(s["rank"], rank, handle)
            self.assertEqual(s["x"], x, handle)
            self.assertEqual(s["tiktok"], tt, handle)
            self.assertIsNone(s["instagram"], handle)
            self.assertEqual(s["total"], x + (tt or 0), handle)
            expect_badge = "X+TT" if tt is not None else "X"
            self.assertEqual(s["badge"], expect_badge, handle)
            self.assertEqual(s["platforms"], ["x", "tiktok"] if tt is not None else ["x"], handle)
            self.assertEqual(s["uncollected"], ["instagram"] if tt is not None else ["instagram", "tiktok"], handle)
            if tt is not None:
                self.assertTrue(s.get("tiktokUrl", "").startswith("https://www.tiktok.com/@"), handle)
            self.assertIn(handle, self.snap["members"])

    def test_team_aggregates(self):
        # 공식 현원과 DB 목록이 일치하는 팀 full · 미등재 멤버가 남은 팀 partial
        full = {"戦国アニマル極楽浄土": 14462, "As a Cutie Pomeranian": 11221, "UPローチ": 12954, "シンデレラ宣言！": 168717,
                "フルコース": 194420, "RiNCENT♯": 228360, "フィルフェリーチェ": 15883, "MORE*": 8052,
                "サクヤコノハナ": 16753, "大宮I☆DOLL": 15687, "シュレーディンガーの犬": 89359, "るるぱにっく!!": 23737}
        for name, s in full.items():
            row = self.mby[name]
            self.assertEqual(row["followersSum"], s, name)
            self.assertFalse(row["partial"], name)
            self.assertEqual(row["countedMembers"], len(TEAMS[name]["members"]), name)
            self.assertEqual(row["memberCount"], len(TEAMS[name]["members"]), name)
        # 공식 현원 > DB 목록(미등재 멤버) → memberCount 는 공식 현원·partial=true
        partial = {"アイドルカレッジ": (17, 14, 14), "ヴィランの掟": (5, 4, 4), "ネコプラpixx.": (8, 7, 7),
                   "ワッツ◎さーくる": (9, 7, 9)}
        for name, (mc, counted, listn) in partial.items():
            row = self.mby[name]
            self.assertEqual(row["memberCount"], mc, name)
            self.assertEqual(row["countedMembers"], counted, name)
            self.assertTrue(row["partial"], name)
            self.assertEqual(len(self.pby[name]["members"]), listn, name)
        self.assertEqual(self.mby["アイドルカレッジ"]["followersSum"], 54943)
        self.assertEqual(self.mby["ヴィランの掟"]["followersSum"], 2670)
        self.assertEqual(self.mby["ネコプラpixx."]["followersSum"], 32565)
        self.assertEqual(self.mby["ワッツ◎さーくる"]["followersSum"], 41805)
        # FLORERISA — 유일 멤버 朝日奈愛 X 계정 404(핸들 없음) → X 랭킹·합계 팀 목록에 없다
        self.assertNotIn("FLORERISA", self.mby)
        self.assertNotIn("FLORERISA", self.sby)

    # ---------- member_sns / 합계 ----------
    def test_member_sns_counts_and_report(self):
        c = self.ms["counts"]
        self.assertEqual(c["members"], 6945)
        self.assertEqual(c["x"], 6945)
        self.assertEqual(c["instagram"], 2957)
        self.assertEqual(c["tiktok"], 2880)
        self.assertEqual(c["badges"], {"X": 3562, "X+IG": 503, "X+IG+TT": 2454, "X+TT": 426})
        self.assertEqual(c["uncollected"], {"instagram": 3988, "tiktok": 4065})
        self.assertEqual(sum(c["badges"].values()), 6945)
        self.assertEqual([m["rank"] for m in self.ms["members"]], list(range(1, 6946)))
        rank = {m["handle"]: m["rank"] for m in self.mf["members"]}
        for m in self.ms["members"]:
            self.assertEqual(m["rank"], rank[m["handle"]], m["handle"])
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.rep["counts"], c)
        self.assertTrue(all(ch["pass"] for ch in self.rep["checks"]), [ch for ch in self.rep["checks"] if not ch["pass"]])
        man = {m.get("handle") for m in self.ms["sources"]["tiktok"].get("manualAdds", [])}
        self.assertIn("aacp_amano", man)
        self.assertIn("nemu_villain", man)
        self.assertEqual(self.ms["sources"]["x"]["members"], 6945)

    def test_sns_totals_and_snapshot(self):
        self.assertEqual(self.sby["As a Cutie Pomeranian"]["x"], 11221)
        self.assertEqual(self.sby["るるぱにっく!!"]["x"], 23737)
        self.assertEqual(self.tot["counts"]["teams"], 1555)  # 1386 + 솔로 복구 169
        self.assertEqual(self.tot["counts"]["youtube"], 1182)
        self.assertEqual(self.tot["counts"]["instagram"], 729)
        self.assertEqual(self.tot["counts"]["tiktok"], 771)
        self.assertEqual(self.tot["counts"]["x"], 1386)
        self.assertEqual(self.tot["counts"]["soloRecovered"], 169)
        snap = self.snap
        self.assertEqual(snap["checkedAt"], "2026-12-31")
        # 스냅샷(2026-12-31)은 그날 기준 기록 — 2027-01-01 星花すみれ 제거 전 값 6,944 그대로.
        self.assertEqual(len(snap["members"]), 6944)
        for h in NEW_RANK:
            self.assertIn(h, snap["members"])
        for q in self.mf.get("quarantine", []):
            self.assertEqual(q["handle"], "ic_usagi")   # サラ 급변 보류 유지

    # ---------- 보호 ----------
    def test_protections_kept(self):
        sora = next(m for m in self.pby["Cocotte"]["memberProfiles"] if m["name"] == "そら")
        self.assertEqual(sora, {"name": "そら", "nameKo": "소라",
                                "excludeFromRanking": True, "excludeFromPromotion": True})
        pnames = set(self.pby)
        for kids in KIDS:
            self.assertNotIn(kids, pnames, kids)
        for kids in KIDS:
            trow = self.tby.get(kids)
            if trow is not None:
                self.assertEqual(trow.get("memberProfiles") or [], [], kids)
        # 大スッキ♡新党！ — 개명 예고만 있고 새 이름 미확정 → 팀명 변경 없음
        self.assertIn("大スッキ♡新党！", pnames)


if __name__ == "__main__":
    unittest.main()
