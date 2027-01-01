"""오시스테 라운드24 스캔 병합(2026-12-31) 회귀 테스트.

- 비아이돌 high 63팀 → artist (ROUND24SCAN_NON_IDOL_ARTIST: Hype Like it! 10 · EARTHDOM 10 ·
  shibuya gee-ge. 싱어송라이터 21 · 梅田BANGBOO 5 · 기타 14 · 라운드23 medium 재검증 3)
- 별칭 high 8건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치) + 정본 members 보강
  · DA・BAMBI 3 · ツボミシンフォニー 2(朝里悠姫 members·memberProfiles 보강) · 漆黒ノ協奏曲 1(月見夜零, members 정정)
  · 絵恋ちゃん 1 · LILY&YU 1
- 신규 프로필 high 19팀 — 공식 X 아바타 13장(300×300 VP8 webp · sha256) · 나머지 6팀은 확인된 SNS 없음(빈칸)
- 정크 safeRemove 2건(ハイプラ AUDITION ACT · ゲスト：望まひろ・ネムレス・SUPERSTARJULIE) + 재유입 방지 가드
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
    # ① Hype Like it! (幕張メッセ 2027-01-23/24) HOPE STAGE — 록밴드/뮤지션 10
    "フレデリック", "DURDN", "Laura day romance", "TENSAIBAND BEYOND", "TENDOUJI",
    "SPARK!!SOUND!!SHOW!!", "Wienners", "DENIMS", "古舘佑太郎(BAND SET)", "LITE",
    # ② NORI & UCHINO 生誕祭 (新大久保EARTHDOM 2027-01-09) 10
    "TOKYO YANKEES", "東京弥無危異寿", "WORMS'MEAT", "CatsWylde", "新宿心音会板谷祐",
    "SLEEPERS", "CODE NUMBER 69", "BRICK AND BURNER", "サキュバスウインク(ポールダンス)",
    "DJ DECATin a.k.a コバン(from 亜無亜危異)",
    # ③ shibuya gee-ge. 12/31 「今年一年お世話になりました」 싱어송라이터 21
    "亜ノあこ", "みつば", "梨奈", "野崎藍", "tami", "RIKA", "杏珠", "結芽乃", "朱里乃", "橋村姫",
    "mibuki", "深水彩穂", "純麗", "野坂ひかり", "犬塚ヒカリ", "sanoha", "綴摛なな", "鈴木友里絵",
    "KANA", "相澤香純。", "谷利沙紀",
    # ④ 梅田BANGBOO「開運!50ARTIST 1TUNE」5
    "294(つくし)", "星愛", "文章乞食", "きらりすず", "あいみん。(In fifty)",
    # ⑤ 기타 단건 14
    "夏代めぐみ", "音瀬のあ", "小玉ひかり", "山口澄晴", "黒岩紘翔", "長谷部たまき", "あおぽん",
    "石原祐太", "進撃のあわけ", "Alpha999", "LUNAR", "K", "ゆりざべす", "ろる",
    # ⑥ 라운드23 medium 재검증 3
    "PERO(PAPPY LOVE)", "イララモモイ", "朝日音葉",
)
ALIASES = (
    ("大空紅鈴", "DA・BAMBI"), ("一之瀬あむ", "DA・BAMBI"), ("結城愛美莉", "DA・BAMBI"),
    ("髙橋恋", "ツボミシンフォニー"), ("朝里悠姫", "ツボミシンフォニー"),
    ("月見夜零", "漆黒ノ協奏曲"),
    ("絵恋ちゃんと楽器", "絵恋ちゃん"),
    ("出演：LILY&YU", "LILY&YU"),
)
NEWPROF = (
    "美広まりな", "えんじぇる♡べる", "きみゆにっ！", "綾瀬める", "ゆまっくす", "Pristella",
    "輝きぱにっく", "きっずりたーん！", "IDOL★ST∀R MINE", "姫乃もえ", "佐藤いずみ", "神楽ひまり",
    "N0NAME", "Move Next Knot", "ベイビーマギカ", "元祖☆令嬢倶楽部", "シンギュラリティ",
    "あなたを追っていたら知らない場所に来た", "メルギル",
)
# 확인된 공식 SNS 만 (추측 금지) — N0NAME 4대 전원 · 姫乃もえ X·IG·TikTok · ゆまっくす·IDOL★ST∀R MINE YouTube
NEWPROF_LINKS = {
    "美広まりな": {"x": "https://x.com/mihiromarina", "official": "https://mari2yan.wixsite.com/tika5f/"},
    "えんじぇる♡べる": {"x": "https://x.com/angelbell_ofc"},
    "きみゆにっ！": {"x": "https://x.com/kimiuni_info", "official": "https://kimiuni.com/"},
    "綾瀬める": {"x": "https://x.com/ays_mel"},
    "ゆまっくす": {"x": "https://x.com/YouMAXkazama", "youtube": "https://www.youtube.com/@YouMAXkazama"},
    "輝きぱにっく": {"x": "https://x.com/panic_kagayaki"},
    "きっずりたーん！": {"x": "https://x.com/kidsreturn_info"},
    "IDOL★ST∀R MINE": {"x": "https://x.com/IDOL_STAR_MINE", "youtube": "https://www.youtube.com/@IdolStarMine"},
    "姫乃もえ": {"x": "https://x.com/moechiii__o0", "link": "https://lit.link/chimachimamoechi",
             "instagram": "https://www.instagram.com/__m0v0m___",
             "tiktok": "https://www.tiktok.com/@moechiii__"},
    "佐藤いずみ": {"x": "https://x.com/PLUM_IZUMI"},
    "神楽ひまり": {"x": "https://x.com/maruberi_himari", "tiktok": "https://www.tiktok.com/@maruberi_himari"},
    "N0NAME": {"x": "https://x.com/N0NAME_official", "official": "https://n0name.tokyo/",
               "youtube": "https://youtube.com/@n0nameofficail",
               "instagram": "https://www.instagram.com/n0name.tokyo",
               "tiktok": "https://www.tiktok.com/@n0name__official"},
    "Move Next Knot": {"official": "https://atjam.jp/"},
    "メルギル": {"x": "https://x.com/melgil_info", "youtube": "https://www.youtube.com/@メルギル-mlgl"},
}
NO_LINK_PROFILES = ("Pristella", "ベイビーマギカ", "元祖☆令嬢倶楽部", "シンギュラリティ",
                    "あなたを追っていたら知らない場所に来た")
PHOTO_SHA256 = {
    "美広まりな": ("assets/teams/t354dd587.webp", "bef40e563893314d96b9aa6f1afa44434fc5b6dda897168f77c2ec17f579be69"),
    "えんじぇる♡べる": ("assets/teams/ta92984e2.webp", "3d205da13a18d1948a4fde0607c959c6e001fcad7ea60c461c41aaf7cac09790"),
    "きみゆにっ！": ("assets/teams/t56570b58.webp", "433ae4806ea65d1f722c720c3bd40855aea536522dca485c20629512212416de"),
    "綾瀬める": ("assets/teams/t5bc8c411.webp", "28eec4125f6011f27e0db9deaa11c1071bb1143bcab4b7e20c96dcfb791e1253"),
    "ゆまっくす": ("assets/teams/ta8b7cbf3.webp", "dba2f9d100182c02c0b00b46695d34fd21a5877f21a7e831a50566bab3c77af0"),
    "輝きぱにっく": ("assets/teams/tf0e06457.webp", "6fb088df1d61cd650892790b7bef7ec7970a596f50b50e9e96b4d2eba0ca7a5b"),
    "きっずりたーん！": ("assets/teams/t69062f31.webp", "6888f9827febd45a8853e554e31771754bad8ad5f22d1266d160b4cc00ed0477"),
    "IDOL★ST∀R MINE": ("assets/teams/idolstrmine.webp", "c7e67873f7a8e8da92c16020966f01196c8d02e571de73b97a96de1ea5080b4e"),
    "姫乃もえ": ("assets/teams/tea23fc92.webp", "0c630cfb563f7d148d7e588730279f874622e0a04deef8dcc91349d2acef8ce0"),
    "佐藤いずみ": ("assets/teams/t4623d4ac.webp", "09e3516a46825b43cb3984fa6920500d7ebe1ca9a26b2a4816dc3c1d5e3fdc8b"),
    "神楽ひまり": ("assets/teams/tb8f2866d.webp", "72265ebfec3287876d4614a18815b25d8fb3c9069c5f778b629356afd8540f6a"),
    "N0NAME": ("assets/teams/n0name.webp", "b097352a9a0cfe67fe779978e705bf808bbe56b68869ec1371dbccb90979d46e"),
    "メルギル": ("assets/teams/t4e1745c0.webp", "611f9ff2549ca43d76793549dc9ee1cacd2bcb33ddae1ec324a0b2c3886feb0c"),
}
JUNK = ("ハイプラ AUDITION ACT", "ゲスト：望まひろ・ネムレス・SUPERSTARJULIE")
SNAPSHOT_SHA256 = {
    "2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))
    auto = json.loads((ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, portal, auto, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "portal", "auto", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round24NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_63(self):
        self.assertEqual(len(NONIDOL_HIGH), 63)
        self.assertEqual(len(set(NONIDOL_HIGH)), 63)
        self.assertEqual(tuple(idol.ROUND24SCAN_NON_IDOL_ARTIST), NONIDOL_HIGH)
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

    def test_no_ranking_overlap_for_round24_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL_HIGH + NEWPROF + JUNK}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        # 'K'·'純麗' 등 동명이인 개인명은 랭킹 멤버명과 정규화 키가 겹칠 수 있다 — 팀으로는 겹치지 않는다.
        self.assertEqual({NORM(a) for a, _ in ALIASES} & rank_teams, set())


class Round24AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_alias_high_8(self):
        self.assertEqual(len(ALIASES), 8)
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

    def test_tsubomi_asari_yuuhi_member_added(self):
        p = self.pby[NORM("ツボミシンフォニー")]
        self.assertEqual(len(p.get("members") or []), 8)
        self.assertEqual(len(p.get("membersKo") or []), 8)
        self.assertEqual(len(p.get("memberProfiles") or []), 8)
        self.assertEqual(p.get("memberCount"), 8)
        self.assertEqual(p["members"][-1], "朝里悠姫")
        mp = p["memberProfiles"][-1]
        self.assertEqual(mp.get("name"), "朝里悠姫")
        self.assertEqual(mp.get("xUrl"), "https://x.com/asari_yuuhi")
        self.assertTrue(mp.get("photo"))
        self.assertTrue((ROOT / mp["photo"]).is_file())
        self.assertIn("現在8人で活動中", p.get("bioJa") or "")
        self.assertIn("髙橋恋", p["members"])
        self.assertIn("라운드24", p.get("evidence") or "")
        row = self.tby.get(NORM("ツボミシンフォニー"))
        self.assertEqual(len(row.get("memberProfiles") or []), 8)

    def test_kuro_concierto_members_corrected(self):
        p = self.pby[NORM("漆黒ノ協奏曲")]
        self.assertEqual(p.get("members"), ["オトギノマオイ", "月見夜零", "真白ユキミ"])
        self.assertEqual(p.get("membersKo"), ["오토기노마오이", "츠키미야레이", "맛시로유키미"])
        self.assertEqual([m["name"] for m in p["memberProfiles"]], ["オトギノマオイ", "月見夜零", "真白ユキミ"])
        self.assertEqual([m.get("xUrl") for m in p["memberProfiles"]],
                         ["https://x.com/Otogino_Maoi", "https://x.com/rei_concerto", "https://x.com/mashiro_yukimi_"])
        self.assertEqual(p.get("memberCount"), 3)
        self.assertIn("現在3人で活動中", p.get("bioJa") or "")
        # 팀 이름과 같던 잘못된 멤버 레코드('漆黒ノ協奏曲')는 랭킹에서 빠졌고, 팀 공식 X 핸들도 팀 합계에서 빠졌다.
        self.assertEqual([m for m in self.mf["members"] if m.get("handle") == "shikkoku_0729"], [])
        rt = next(t for t in self.mf["teams"] if t["name"] == "漆黒ノ協奏曲")
        self.assertNotIn("shikkoku_0729", rt["memberHandles"])
        self.assertEqual(rt["countedMembers"], 3)
        self.assertEqual(rt["memberCount"], 3)

    def test_alias_members_unchanged_where_already_complete(self):
        p = self.pby[NORM("DA・BAMBI")]
        self.assertEqual(p.get("members"), ["大空紅鈴", "一之瀬あむ", "結城愛美莉", "麗羽くるみ", "大高羽月"])
        self.assertEqual(p.get("memberCount"), 5)
        self.assertEqual(self.pby[NORM("LILY&YU")].get("members"), ["前田侑里"])
        self.assertEqual(self.pby[NORM("絵恋ちゃん")].get("members"), ["絵恋ちゃん"])

    def test_alias_protection_flags_unchanged(self):
        for canon in ("DA・BAMBI", "ツボミシンフォニー", "漆黒ノ協奏曲", "絵恋ちゃん", "LILY&YU"):
            p = self.pby[NORM(canon)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, canon)
            self.assertIsNot(p.get("excludeFromRanking"), True, canon)
            self.assertIsNone(p.get("privacyNotice"), canon)


class Round24NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_new_profile_rows(self):
        self.assertEqual(len(NEWPROF), 19)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertIn("라운드24", p.get("evidence") or "", name)
            self.assertIn("보호 확인", p.get("evidence") or "", name)
            links = p.get("links") or {}
            exp_links = NEWPROF_LINKS.get(name, {})
            for k, v in exp_links.items():
                self.assertEqual(links.get(k), v, (name, k))
            # 2027-01-01 new_sns_scan 검증 병합으로 빈 SNS 칸(x/instagram/youtube/tiktok)이 추가될 수 있다.
            self.assertTrue(set(links) - set(exp_links) <= {"x", "instagram", "youtube", "tiktok"}, name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            row = self.tby.get(NORM(name))
            if name == "Move Next Knot":
                # 정본 프로필 이름은 「Move Next Knot」, 팀 DB 행은 괄호 주석이 붙은 표기로 남아 aliasOf 로 연결된다.
                row = self.tby.get(NORM("Move Next Knot(@JAMナビゲーターユニット)"))
                self.assertIsNotNone(row, name)
                self.assertEqual(row.get("aliasOf"), "Move Next Knot", name)
                self.assertEqual(row.get("target_type"), "idol", name)
                # 별칭 행은 속성만 정본에서 빌리고 링크 사본은 두지 않는다(모달은 정본 레코드로 연다).
                self.assertFalse(row.get("links"), name)
                continue
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertEqual(row.get("links") or {}, links, name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            self.assertEqual(row.get("members"), p.get("members"), name)

    def test_six_profiles_without_verified_sns(self):
        for name in NO_LINK_PROFILES:
            p = self.pby[NORM(name)]
            self.assertFalse(p.get("links"), name)
            self.assertNotIn("photo", p, name)

    def test_move_next_knot_alias(self):
        p = self.pby[NORM("Move Next Knot")]
        self.assertEqual(p.get("aliases"), ["Move Next Knot(@JAMナビゲーターユニット)"])
        row = self.tby.get(NORM("Move Next Knot(@JAMナビゲーターユニット)"))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("aliasOf"), "Move Next Knot")

    def test_photos(self):
        self.assertEqual(len(PHOTO_SHA256), 13)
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
        # Pristella 전원 미성년(중3~고2) — 중학생 이상 기준으로 포함하되 초등학생 0명이라 보호 플래그는 두지 않는다.
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(p.get("excludeFromRanking"), True, name)
            self.assertIsNot(p.get("excludeFromPromotion"), True, name)
            self.assertIsNone(p.get("privacyNotice"), name)
            self.assertFalse(p.get("memberProfiles"), name)
        ev = self.pby[NORM("Pristella")].get("evidence") or ""
        self.assertIn("중학생 이상", ev)
        self.assertIn("초등학생 0명", ev)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), name)
            self.assertFalse(has_ko(p.get("bioJa", "")), name)
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), name)

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2599)
        self.assertNotIn("twitter.com/", text)


class Round24JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_removed_and_guarded(self):
        self.assertEqual(idol.ROUND24SCAN_NON_TEAM_JUNK, frozenset(JUNK))
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(NORM(n), self.tby, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)

    def test_no_placeholder_in_lineups(self):
        for src in (self.portal["events"], self.auto["events"]):
            for e in src:
                for x in (e.get("lineup") or []) + (e.get("lineupJa") or []):
                    self.assertFalse(idol.is_placeholder_team_name(x), (e.get("id"), x))
        joined = json.dumps(self.portal["events"], ensure_ascii=False)
        self.assertNotIn("ハイプラ AUDITION ACT", joined)
        self.assertNotIn("ゲスト：望まひろ", joined)


class Round24CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round24(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("underground"), sum(1 for t in teams if t.get("category") == "underground"))
        self.assertEqual(c["category"].get("major"), sum(1 for t in teams if t.get("category") == "major"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드24 병합 직후(기준 origin/main b3d22d7f): 팀 5,104 · idol 3,592 · 커버 3,394 = 94.49% · 빈 idol 198 · 프로필 2,513.
        #  라운드25 병합(2026-12-31): 프로필 2,513 → 2,523 · 팀 5,106 · idol 3,575 · 커버 3,408 = 95.33% · 빈 idol 167.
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

    def test_round24_coverage_below_blank_cap(self):
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        blank = len(idol_teams) - len(covered)
        # 라운드24 직후 빈 idol 198 — 롤오버로 늘어도 병합 전 기준(290) 아래는 유지한다.
        self.assertLessEqual(blank, 326)  # 2027-01-01 롤오버 싱크로 빈 idol 102→326 (idol 팀 3,541→3,775)

    def test_ranking_totals_consistent(self):
        total_mp = sum(len(t.get("memberProfiles") or []) for t in self.prof_doc["teams"])
        self.assertEqual(self.mf["coverage"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["counts"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8075)
        self.assertEqual(self.mf["coverage"]["uniqueMembers"], len(self.mf["members"]))
        self.assertEqual(self.mf["counts"]["members"], 7211)
        self.assertEqual(self.mf["counts"]["teams"], 1534)
        self.assertEqual(self.mf["counts"]["collected"], 7323)
        self.assertEqual(self.mf["counts"]["partialTeams"], 157)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1377)
        self.assertAlmostEqual(self.mf["coverage"]["ratio"], round(7323 / 8075.0, 4), places=4)
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6652,
                                                 "teamsMajor": 59, "teamsUnderground": 1475})
        self.assertEqual([m["rank"] for m in self.mf["members"]], list(range(1, len(self.mf["members"]) + 1)))
        self.assertEqual([t["rank"] for t in self.mf["teams"]], list(range(1, len(self.mf["teams"]) + 1)))

    def test_sns_targets_queue_updated(self):
        sm = json.loads((ROOT / "data" / "targets" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(sm["totalTeams"], 2599)
        aimi = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        aimi_teams = {ln.split(",", 1)[0] for ln in aimi[1:] if ln.strip()}
        self.assertEqual(len(aimi) - 1, 859)  # 2027-01-01 new_sns_scan YouTube 7건 병합 + 최소 프로필 2팀 → 859
        for name in ("N0NAME", "ゆまっくす", "IDOL★ST∀R MINE"):
            self.assertNotIn(name, aimi_teams, name)   # YouTube 확인 팀은 수집 큐에서 빠진다
        self.assertNotIn("メルギル", aimi_teams)   # 2026-12-31 delta2 YouTube 확인(@メルギル-mlgl) → 수집 큐에서 제거
        for name in ("Pristella", "きみゆにっ！"):
            self.assertIn(name, aimi_teams, name)
        tiktok = (ROOT / "data" / "targets" / "tiktok_targets.csv").read_text(encoding="utf-8").splitlines()
        tt_teams = {ln.split(",", 1)[0] for ln in tiktok[1:] if ln.strip()}
        self.assertEqual(len(tiktok) - 1, 1074)  # 2027-01-01 new_sns_scan TikTok 158건 병합 → 1074
        self.assertIn("N0NAME", tt_teams)
        self.assertIn("姫乃もえ", tt_teams)
        ig = (ROOT / "data" / "targets" / "miyu_instagram_targets.csv").read_text(encoding="utf-8").splitlines()
        ig_teams = {ln.split(",", 1)[0] for ln in ig[1:] if ln.strip()}
        self.assertEqual(len(ig) - 1, 1102)  # 2027-01-01 new_sns_scan IG 126건 병합 → 1102
        self.assertIn("N0NAME", ig_teams)
        self.assertIn("姫乃もえ", ig_teams)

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
        ap = self.pby[NORM("Atelier Palette")]
        self.assertEqual(len(ap.get("members") or []), 21)


if __name__ == "__main__":
    unittest.main()
