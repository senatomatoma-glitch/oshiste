"""오시스테 라운드7 스캔 병합(2026-12-29) 회귀 테스트.

- きゅるりんってしてみて 島村嬉唄 탈퇴(2026-12-27) — 프로필 3명 · 랭킹 재계산 · 팀 12→13위
- ハイシーユース 11명 교체 — エンジェルリリア 제거 + 桜乃いち葉 추가(랭킹 재계산 · 팀 372→375위)
- bioJa 인원 문구 2건 — the Nulls 現在4人 · ハイシーユース 現在11人
- メジャー/地下 배지 정합화 — A 7 · C 10 · E 3 · B 42 · i☆Ris(character→idol · major)
- 신규 프로필 high 23팀 — 300×300 webp 사진(X 아바타 20 + OTOTOY 재킷 3)
- 신규 비아이돌 +28팀 · artist medium 8팀 → artist (A-beck→AIBECK 별칭은 보류 유지)
- free-live-ja.html 한글 메타 3줄 → 일본어(한글 0줄)

표준 라이브러리만 쓴다(네트워크 없음).
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402
import oshiste_landing as landing  # noqa: E402

NORM = idol._norm_name
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3131-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

A7 = ["≠ME", "≒JOY", "CUTIE STREET", "SWEET STEADY", "AKB48", "STU48", "私立恵比寿中学"]
C10 = ["モーニング娘。'27", "アンジュルム(ex.スマイレージ)", "Juice=Juice", "つばきファクトリー",
       "BEYOOOOONDS", "OCHA NORMA", "ロージークロニクル", "Hey! Say! JUMP", "iLiFE!", "高嶺のなでしこ"]
E3 = ["FRUITS ZIPPER", "乃木坂46", "超ときめき♡宣伝部"]
B42 = ["Root mimi", "fav me", "JamsCollection", "わーすた", "Sweet Alley", "Rain Tree", "虹のコンキスタドール",
       "THE ORCHESTRA TOKYO", "MORE STAR", "ラフ×ラフ", "FES☆TIVE", "NEO JAPONISM", "WHITE SCORPION",
       "Peel the Apple", "AOAO", "INUWASI", "ドラマチックレコード", "MyDearDarlin’", "RE-GE", "メイビーME",
       "Appare!", "UtaGe!", "タイトル未定", "Task have Fun", "Devil ANTHEM.", "カラフルスクリーム",
       "衛星とカラテア", "マジカル・パンチライン", "なみだ色の消しごむ", "CYNHN", "SUPER☆GiRLS", "fishbowl",
       "Palette Parade", "ほくりくアイドル部", "アイドルカレッジ", "アップアップガールズ（２）", "AsIs",
       "手羽先センセーション", "二丁目の魁カミングアウト", "まねきケチャ", "@onefive", "かすみ草とステラ"]

NEW_HIGH_23 = ["キミトソラ", "幽獄パレード", "19Si.", "FUN×FUN", "GOODNESS", "MELT THE BULLET",
               "Mashiro Yukiya", "Next:GEM!", "Sanctum:404", "YikeS", "さのもりの", "とらぶるめいと",
               "りりり工房", "レミニセンスパレード", "三島京華", "加藤結", "夜も眠れない", "嫉兎のアリバイ",
               "安城夢那", "平日管理委員会", "晴れのち恋", "月とソーダ", "篠原望"]
OTOTOY_FALLBACK_3 = ("晴れのち恋", "月とソーダ", "篠原望")

NEW_ARTIST_28 = ("Jien Takahashi", "Mats Leven", "Kohta", "Kota Mikawa", "Ollie Bernstein",
                 "<BAND>チャミラビッツ", "DJ ナツキ・オバナ", "DJ 筋肉", "JUU", "OMANKO MANKO Ⅱ",
                 "UxMxE(DROP)", "tanki∞machi", "your the END", "ごま油師匠&マッチョ高倉", "せりな。",
                 "だいそん(来れたら来る)", "ちびっ子ひろし(BOT)", "ちんぽーず", "アイドルマネージャー恭平",
                 "タイキマタマックス", "ペロペロ！おきゃん玉！", "ポセイドン奥田", "マツモ・デラックス",
                 "ラルクアンディシエル", "ロットンぽいグラフティー <SHOW CASE> ハイサイ大阪", "天髙恵咲fr.北新地",
                 "山口健人(猥談) <DJ>たにちゃんのおことばbot", "輝 from キングダム")
NEW_ARTIST_8 = ("純烈", "星川サラ", "ONIGAWARA", "稲場愛香", "矢口真里", "KAJI", "日髙大介", "矢野了平")


def _load():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, pby, tby


class Round7ProfileFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_kyurushite_shimamura_withdrawal(self):
        p = self.pby[NORM("きゅるりんってしてみて")]
        self.assertEqual(p["members"], ["環やね", "逃げ水あむ", "チバゆな"])
        self.assertEqual(p["memberCount"], 3)
        self.assertEqual(len(p["memberProfiles"]), 3)
        self.assertEqual(len(p["membersKo"]), 3)
        self.assertNotIn("島村嬉唄", p["members"])
        self.assertNotIn("島村嬉唄", [m["name"] for m in p["memberProfiles"]])
        self.assertIn("現在3人で活動中。", p["bioJa"])
        self.assertNotIn("現在4人", p["bioJa"])
        self.assertIn("2026-12-27", p["evidence"])
        row = self.tby[NORM("きゅるりんってしてみて")]
        self.assertEqual(row["members"], p["members"])
        self.assertEqual(row["bioJa"], p["bioJa"])
        self.assertEqual(len(row["memberProfiles"]), 3)
        # 랭킹: 멤버 행 제거 · 팀 합계/순위 재계산
        self.assertEqual([m["handle"] for m in self.mf["members"] if m["handle"] == "uta__0624"], [])
        t = next(x for x in self.mf["teams"] if x["name"] == "きゅるりんってしてみて")
        # 2026-12-30 유키 #114119 랭킹 갱신: followersSum 528,697→529,039 · 순위 13→15위(新楛1位 二宮和也·AKB48 진입).
        self.assertEqual(t["followersSum"], 529039)
        self.assertEqual(t["countedMembers"], 3)
        self.assertEqual(t["memberCount"], 3)
        self.assertIs(t["partial"], False)
        # 2026-12-30 #114357 二宮和也(artist·랭킹 제외) 제거로 15→14위
        self.assertEqual(t["rank"], 14)
        self.assertNotIn(("きゅるりんってしてみて", "島村嬉唄"),
                         {(m["team"], m["name"]) for m in self.mf["members"]})
        # 13위 #よーよーよー · 15위 のんふぃく！ 521,301
        by_rank = {x["rank"]: x["name"] for x in self.mf["teams"]}
        self.assertEqual(by_rank[13], "#よーよーよー")
        self.assertEqual(by_rank[15], "のんふぃく！")

    def test_hishiyouth_member_swap(self):
        p = self.pby[NORM("ハイシーユース")]
        expected = ["十南りお", "花咲ゆゆ", "華山結名", "マチカネアオイ", "虹花まる", "星沢玲衣",
                    "真白モカ", "天乃みりおん", "千斗星愛莉", "久保田もも", "桜乃いち葉"]
        self.assertEqual(p["members"], expected)
        self.assertEqual(p["memberCount"], 11)
        self.assertEqual(len(p["memberProfiles"]), 11)
        self.assertEqual(len(p["membersKo"]), 11)
        self.assertNotIn("エンジェルリリア", p["members"])
        self.assertEqual(p["memberProfiles"][-1]["name"], "桜乃いち葉")
        # 2026-12-31 미성년·주니어 보호 팀 — 멤버 사진·개인 X 비노출(hidePhotosAndMemberX): xUrl 제거
        self.assertNotIn("xUrl", p["memberProfiles"][-1])
        self.assertEqual(p["memberProfiles"][-1]["nameKo"], "사쿠라노이치하")
        self.assertIs(p.get("hidePhotosAndMemberX"), True)
        self.assertEqual(p["memberProfiles"][-1]["nameKo"], "사쿠라노이치하")
        self.assertIn("現在11人で活動中。", p["bioJa"])
        self.assertNotIn("現在10人", p["bioJa"])
        row = self.tby[NORM("ハイシーユース")]
        self.assertEqual(row["members"], expected)
        self.assertEqual(row["bioJa"], p["bioJa"])
        # 2026-12-31 보호 팀은 랭킹·홍보 제외(excludeFromRanking·excludeFromPromotion)
        self.assertFalse(any(x["name"] == "ハイシーユース" for x in self.mf["teams"]))
        self.assertIs(p.get("excludeFromRanking"), True)
        self.assertIs(p.get("excludeFromPromotion"), True)
        return
        t = next(x for x in self.mf["teams"] if x["name"] == "ハイシーユース")
        # 2026-12-30 유키 #114119 랭킹 갱신: 桜乃いち葉 팔로워 수집 포함 counted 9→10 · followersSum 23,848→24,273 · 순위 375→396.
        self.assertEqual(t["followersSum"], 24273)
        self.assertEqual(t["countedMembers"], 10)
        self.assertEqual(t["memberCount"], 11)
        self.assertIs(t["partial"], True)
        # 2026-12-30 #114357 二宮和也(artist·랭킹 제외) 제거로 396→395위
        self.assertEqual(t["rank"], 395)
        by_rank = {x["rank"]: x["name"] for x in self.mf["teams"]}
        self.assertEqual(by_rank[390], "LIT MOON")
        self.assertEqual(by_rank[391], "DIAVEL")
        self.assertEqual(by_rank[392], "NEOTOKYO-TRIBE")
        self.assertEqual([m["handle"] for m in self.mf["members"] if m["handle"] == "lilia_hns"], [])
        self.assertNotIn(("ハイシーユース", "エンジェルリリア"),
                         {(m["team"], m["name"]) for m in self.mf["members"]})

    def test_bioja_current_count_matches_members_everywhere(self):
        rx = re.compile(r"現在(\d+)人で活動中")
        bad = []
        for p in self.prof_doc["teams"]:
            m = rx.search(p.get("bioJa") or "")
            if m and p.get("members") is not None and len(p["members"]) != int(m.group(1)):
                bad.append((p["name"], m.group(0), len(p["members"])))
        self.assertEqual(bad, [])
        self.assertIn("現在4人で活動中。", self.pby[NORM("the Nulls")]["bioJa"])
        self.assertEqual(self.tby[NORM("the Nulls")]["bioJa"], self.pby[NORM("the Nulls")]["bioJa"])


class Round7BadgeAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_a7_c10_e3_i_ris_category_major(self):
        for n in A7 + C10 + ["i☆Ris"]:
            row = self.tby.get(NORM(n))
            if row is not None:
                self.assertEqual(row.get("category"), "major", n)
            p = self.pby.get(NORM(n))
            if p is not None:
                self.assertEqual(p.get("category"), "major", n)
        for n in E3:
            self.assertEqual(self.pby[NORM(n)].get("category"), "major", n)
            self.assertEqual(self.tby[NORM(n)].get("category"), "major", n)
        # Hey! Say! JUMP 도 팀 행은 major — 2026-12-31 자정 롤오버로 12/30 단발 공연 팀 행이 빠졌을 수 있어 행이 있으면 확인하고,
        # 없으면 프로필 category 로 대신 확인한다.
        hsj = self.tby.get(NORM("Hey! Say! JUMP"))
        if hsj is not None:
            self.assertEqual(hsj.get("category"), "major")
        else:
            self.assertEqual(self.pby[NORM("Hey! Say! JUMP")].get("category"), "major")
        # ロージークロニクル 별칭 행도 정본 category(major) 를 따른다
        alias = self.tby[NORM("ロージークロニクル(ex.ハロプロ研修生ユニット’24)")]
        self.assertTrue(alias.get("aliasOf"))
        self.assertEqual(alias.get("category"), "major")

    def test_i_ris_major_idol(self):
        p = self.pby[NORM("i☆Ris")]
        row = self.tby[NORM("i☆Ris")]
        for d in (p, row):
            self.assertEqual(d.get("category"), "major")
            self.assertEqual(d.get("target_type"), "idol")
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(NORM("i☆Ris")), "major")
        self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM("i☆Ris")), "idol")
        self.assertEqual(followers.tier_of("i☆Ris"), "major")
        t = next(x for x in self.mf["teams"] if x["name"] == "i☆Ris")
        # 2026-12-30 유키 #114119 랭킹 갱신: 二宮和也·AKB48·SKE48 등 신규 메이저 유입으로 9→11위 · followersSum 743,328.
        #  → 2026-12-30 #114357 二宮和也 제거로 11→10위
        self.assertEqual((t["tier"], t["category"], t["rank"], t["followersSum"]), ("major", "major", 10, 743328))
        iris_members = [m for m in self.mf["members"] if m["team"] == "i☆Ris"]
        self.assertEqual(len(iris_members), 5)
        self.assertTrue(all(m["tier"] == "major" and m["category"] == "major" for m in iris_members))

    def test_b42_tier_major_synced(self):
        self.assertEqual(len(B42), 42)
        for n in B42:
            self.assertEqual(followers.tier_of(n), "major", n)
            t = next(x for x in self.mf["teams"] if x["name"] == n)
            self.assertEqual(t["tier"], "major", n)
            self.assertEqual(t["category"], "major", n)
        b_members = [m for m in self.mf["members"] if NORM(m["team"]) in {NORM(n) for n in B42}]
        self.assertEqual(len(b_members), 313)  # 2027-01-01 신멤버 7명 중 2명(ワッツ◎さーくる 등 B42 팀) 합류 → 311→313
        self.assertTrue(all(m["tier"] == "major" for m in b_members))
        for n in ("iLiFE!", "高嶺のなでしこ"):
            self.assertEqual(next(x for x in self.mf["teams"] if x["name"] == n)["tier"], "major", n)

    def test_tier_counts_and_rank_invariants(self):
        mf = self.mf
        # 2026-12-29 유키 #114084: artist 3팀(멤버 9명) 제거 → membersUnderground 5,973 · teamsUnderground 1,208.
        # 2026-12-30 유키 #114119 랭킹 갱신: 7,002명·1,392팀 — membersMajor 550 · membersUnderground 6,452 ·
        #  teamsMajor 59 · teamsUnderground 1,333 (신규 유입 중 메이저: 二宮和也·SKE48 등).
        # → 2026-12-30 #114278/#114357: 中村みずき 졸업·二宮和也 artist 제외·サラ 보류 유지
        #   → membersMajor 549 · membersUnderground 6,451 · teamsMajor 58 · teamsUnderground 1,333.
        # 2026-12-30 QA 정리: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) artist 전환 → Buzzer01&. 멤버 4명·1팀 랭킹 제외
        #   → membersUnderground 6,447 · teamsUnderground 1,332 · fullTeams 1,233.
        self.assertEqual(mf["tierCounts"], {"membersMajor": 555, "membersUnderground": 6389,
                                            "teamsMajor": 59, "teamsUnderground": 1327})
        self.assertEqual(mf["tierCounts"]["membersMajor"],
                         sum(1 for m in mf["members"] if m["tier"] == "major"))
        self.assertEqual(mf["tierCounts"]["teamsMajor"],
                         sum(1 for t in mf["teams"] if t["tier"] == "major"))
        team_tier = {NORM(t["name"]): t["tier"] for t in mf["teams"]}
        team_cat = {NORM(t["name"]): t["category"] for t in mf["teams"]}
        for t in mf["teams"]:
            self.assertEqual(t["tier"], followers.tier_of(t["name"], t.get("teamKey", "")), t["name"])
        for m in mf["members"]:
            self.assertEqual(m["tier"], team_tier[NORM(m["team"])], m["handle"])
            self.assertEqual(m["category"], team_cat[NORM(m["team"])], m["handle"])
        self.assertEqual([t["rank"] for t in mf["teams"]], list(range(1, 1387)))
        self.assertEqual([m["rank"] for m in mf["members"]], list(range(1, 6945)))
        self.assertEqual(mf["counts"]["partialTeams"], 156)
        # 2026-12-29 유키 #114084: artist 3팀(전원 full) 제거로 fullTeams 1,132→1,129.
        # 2026-12-30 유키 #114119 랭킹 갱신: partialTeams 135→155 · fullTeams 1,129→1,237 · members 6,450→7,002 · collected 6,510→7,103.
        self.assertEqual(mf["counts"]["fullTeams"], 1230)
        self.assertEqual(mf["counts"]["members"], 6944)
        self.assertEqual(mf["coverage"]["collected"], 7045)
        # 2026-12-29 라운드9: 晴れのち恋 memberProfiles 7명 보완(+5)으로 totalMembers 7,870→7,875.
        # 2026-12-29 유키 1/4 조회 전 보완: memberProfiles +16(SIR 7·椿あやね 1·HANA 7·二宮和也 1) → 7,891.
        self.assertEqual(mf["coverage"]["totalMembers"], 8076)
        self.assertAlmostEqual(mf["coverage"]["ratio"], round(7045 / 8076.0, 4), places=4)
    def test_underground_top5(self):
        ug = sorted([t for t in self.mf["teams"] if t["tier"] != "major"], key=lambda t: t["rank"])[:5]
        # 2026-12-30 유키 #114119 랭킹 갱신 — 지하 TOP5 순서는 그대로(유키 확인), 합계만 갱신.
        # → 2026-12-30 #114278 あまいものつめあわせ 中村みずき(22,131) 졸업 제거 → 합계 691,026→668,895(4/5 partial).
        #   지하 TOP5 멤버 순서는 변동 없음(ZOCX · あまいものつめあわせ · #よーよーよー · きゅるりんってしてみて · のんふぃく！).
        self.assertEqual([(t["name"], t["followersSum"]) for t in ug], [
            ("ZOCX", 693182), ("あまいものつめあわせ", 668895), ("#よーよーよー", 557501),
            ("きゅるりんってしてみて", 529039), ("のんふぃく！", 521301)])
        # i☆Ris · iLiFE! · 高嶺のなでしこ 는 지하 TOP5 에서 빠졌다(메이저)
        ug_names = {t["name"] for t in ug}
        for n in ("i☆Ris", "iLiFE!", "高嶺のなでしこ"):
            self.assertNotIn(n, ug_names)


class Round7NewProfilesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_high_23_profiles_added_with_photo(self):
        self.assertEqual(len(NEW_HIGH_23), 23)
        for n in NEW_HIGH_23:
            k = NORM(n)
            p = self.pby.get(k)
            self.assertIsNotNone(p, n)
            self.assertEqual(p.get("target_type"), "idol", n)
            self.assertEqual(p.get("category"), "underground", n)
            self.assertTrue(p.get("bioJa") and JA.search(p["bioJa"]), n)
            self.assertFalse(idol.has_ko(p.get("bioJa", "")), n)
            photo = str(p.get("photo") or "")
            self.assertTrue(photo.startswith("assets/teams/") and photo.endswith(".webp"), n)
            fp = ROOT / photo
            self.assertTrue(fp.is_file(), photo)
            raw = fp.read_bytes()
            self.assertEqual(raw[:4], b"RIFF")
            self.assertEqual(raw[8:12], b"WEBP")
            self.assertGreater(len(raw), 500)
            # 팀 행에도 같은 프로필이 반영돼 있다 — 날짜 롤오버로 업커밍 공연이 없는 팀(FUN×FUN·加藤結·篠原望)은
            # 행이 팀 DB 에서 빠질 수 있어 있으면 확인한다.
            row = self.tby.get(k)
            if row is None:
                continue
            self.assertEqual(row.get("photo"), photo, n)
            self.assertEqual(row.get("bioJa"), p.get("bioJa"), n)
            self.assertEqual((row.get("links") or {}).get("x"), (p.get("links") or {}).get("x"), n)
            if p.get("members") is not None:
                self.assertEqual(len(row.get("members") or []), len(p["members"]), n)
                self.assertEqual(len(row.get("membersKo") or []), len(p["members"]), n)
                self.assertEqual(len(row.get("memberProfiles") or []), len(p["members"]), n)
                for m in row["memberProfiles"]:
                    self.assertFalse(idol.has_ja(m.get("nameKo", "")), (n, m))

    def test_photo_sources_and_partial_members(self):
        for n in NEW_HIGH_23:
            p = self.pby[NORM(n)]
            if n in OTOTOY_FALLBACK_3:
                self.assertEqual(p.get("photoSource"), "ototoy_artist_image", n)
                self.assertIn("ototoy.jp", p.get("photoSourceUrl", ""), n)
            else:
                self.assertEqual(p.get("photoSource"), "official_x_avatar", n)
                self.assertEqual(p.get("photoSourceUrl"), p["links"]["x"], n)
        # GOODNESS — 후보 목록이 핸들뿐이라 members 를 넣지 않는다
        g = self.pby[NORM("GOODNESS")]
        self.assertNotIn("members", g)
        self.assertEqual(g["links"]["x"], "https://x.com/GOODNESS__39")
        # 晴れのち恋 — 라운드9(2026-12-29)에서 공식 X @harekoi_info 근거로 7명 명단 보완(기존 확인분 2명만 기재).
        # (memberCount 는 여전히 넣지 않는다 — 라운드7 규칙.)
        h = self.pby[NORM("晴れのち恋")]
        self.assertEqual(h["members"][:2], ["久白れん", "陽向れお"])
        self.assertEqual(len(h["members"]), 7)
        self.assertNotIn("memberCount", h)
        self.assertEqual(len(h["memberProfiles"]), 7)


class Round7ArtistSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_artist_36_split(self):
        self.assertEqual(len(idol.ROUND7_ARTIST_NEW), 28)
        self.assertEqual(len(idol.ROUND7_ARTIST_MEDIUM), 8)
        for n in NEW_ARTIST_28:
            self.assertIn(n, idol.ROUND7_ARTIST_NEW)
        for n in NEW_ARTIST_8:
            self.assertIn(n, idol.ROUND7_ARTIST_MEDIUM)
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"]}
        for n in idol.ROUND7_ARTIST_NEW + idol.ROUND7_ARTIST_MEDIUM:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            if row is None:
                # 2026-12-30 22:19 자동싱크 포털 재수집으로 공연이 빠진 팀(稲場愛香)은 팀 행이 없을 수 있다 — 오버라이드 규칙은 그대로 확인.
                continue
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertNotIn(k, rank_teams, n)
            self.assertNotIn(k, rank_member_teams, n)

    def test_a_beck_alias_still_held(self):
        row = self.tby.get(NORM("A-beck"))
        if row is not None:
            self.assertIsNone(row.get("aliasOf"))
        # AIBECK 정본 프로필 aliases 에 A-beck 이 들어가지 않았다
        ai = self.pby.get(NORM("AIBECK"))
        if ai is not None:
            self.assertNotIn("A-beck", ai.get("aliases") or [])


class Round7FreeLiveJaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / "free-live-ja.html").read_text(encoding="utf-8")
        cls.head = cls.text.split("</head>", 1)[0]

    def _meta(self, head, attr, name):
        m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
        return m.group(1) if m else None

    def test_free_live_ja_has_no_hangul(self):
        hits = sorted(set(HANGUL.findall(self.text)))
        self.assertEqual(hits, [], hits)
        self.assertEqual(len([ln for ln in self.text.splitlines() if HANGUL.search(ln)]), 0)

    def test_ja_meta_uses_landing_ja_entry_values(self):
        self.assertEqual(self._meta(self.head, "property", "og:image:alt"), landing.JA_ENTRY_ALT)
        self.assertEqual(self._meta(self.head, "name", "twitter:image:alt"), landing.JA_ENTRY_ALT)
        self.assertEqual(self._meta(self.head, "property", "og:site_name"), landing.JA_ENTRY_SITE_NAME)
        self.assertEqual(landing.JA_ENTRY_ALT, "推しステ（オシステ） — アイドル公演日程 × ライブ周辺のおすすめ宿")
        self.assertEqual(landing.JA_ENTRY_SITE_NAME, "推しステ（オシステ）")
        src = (ROOT / "scripts" / "oshiste_free_live.py").read_text(encoding="utf-8")
        self.assertIn("JA_OG_ALT = landing.JA_ENTRY_ALT", src)
        self.assertIn("JA_SITE_NAME = landing.JA_ENTRY_SITE_NAME", src)
        self.assertIn('"og_alt": esc(JA_OG_ALT), "site_name": esc(JA_SITE_NAME)', src)

    def test_ko_free_live_still_korean_meta(self):
        ko = (ROOT / "free-live.html").read_text(encoding="utf-8").split("</head>", 1)[0]
        self.assertEqual(self._meta(ko, "property", "og:site_name"), landing.SITE_NAME)
        self.assertEqual(self._meta(ko, "property", "og:image:alt"), landing.OG_ALT)


if __name__ == "__main__":
    unittest.main()
