"""오시스테 졸업·탈퇴·활동종료 멤버 20명 정합 정리(2026-12-31) 회귀 테스트 — 유키 배치 1·2·3.

공개 공식 출처(공식 X 게시·공식 사이트만, idol-report.com 0건)로 확인된 졸업·탈퇴·활동종료 멤버 20명을
17개 팀에서 제거하고 인원·bio·랭킹·SNS·타깃 큐를 맞췄다.

배치 1 (6명)
- かすみ草とステラ 福井ひより 卒業 2026-11-30 — 공식 X @Kastella_OFC 「福井ひより 卒業式」
- TEARS-ティアーズ- 小坂うさ 卒業 2026-12-31 — 공식 X @TEARS2022 「小坂うさラストライブ」
- あいすなっつ すいむみんと 卒業 2026-12-27 — 공식 X @ice_nuts_ 「すいむみんと卒業のお知らせ」
- アルテミスの翼 ライブラ・ヒナ 卒業 2026-10-09 — 공식 X @artemis_idol7 「ライブラ・ヒナ 卒業公演」
- HIBANA 叶雫由依 脱退 2026-12-01 — 공식 X @HBN_187 「叶雫由依 脱退のご報告」
- iRiNE 林茜実里 卒業 2026-11-20 — 공식 X @iRiNE_official · 공식 사이트 irine.ryzm.jp
배치 2 (6명)
- PATI PATI CANDY...☆ りんか 卒業 2026-12-27 — 공식 X @pati_pati_candy
- オカシリゾート 地主おとは 卒業 2026-11-28 — 공식 X @okashi_staff
- スリジエ 青葉えいか 卒業 2026-11-05 — 공식 X @cerisier_Rev (春木さち는 졸업 철회로 유지)
- BANZAI JAPAN 安堂舞花 卒業 2026-11-03 — 공식 X @BANZAIJAPANPJT (神坂優羽는 2027-01-31 예정으로 유지)
- SEKAIE☆ 中村美結·真白りりあ 活動終了 2026-12-29 — 공식 X @SEKAIEofficial
배치 3 (8명)
- パラディーク 水野めい 卒業 2026-12-14 — 공식 X @para_deeq
- AIMIA おのせりちゃん。 卒業 2026-12-26 — 공식 X @aimia_official (白瀬リア는 2027-01-30 예정으로 유지)
- Dr.CUTTER 十アルタ·眠夢 活動終了 2026-12-04 — 공식 X @Dr___info
- SAI ²Rium 朝比奈 花帆 卒業 2026-12-27 — 공식 X @SAI2Rium (月乃 りりか는 2027-01-22 예정으로 유지)
- むげんこんぜ 桃瀬夢似 脱退 2026-12-29 — 공식 X @comze_FPE
- ミルフィオーレ 藍音ふみな(11-28)·姫野愛雪(12-07) 졸업 — 공식 X @milfi_info

인원수가 프로필 목록과 어긋나는 3팀(あいすなっつ 공식 7명 / オカシリゾート 공식 5명 / Dr.CUTTER 공식 7명 —
모두 신규 멤버가 DB 미등재)은 이 정리 시점에 bioJa 인원수 문구를 지우고(숫자 단정 안 함) memberCount 에는 공식 현원을 남겼다(partial=true).
같은 날 후속 작업(2026-12-31 신멤버 5명 추가: げきあつぽめ·あまねえる·おとはねね · 高松あいり · ぼく)으로
3팀 모두 members == memberCount == 7/5/7 · bioJa 「現在N人で活動中」 복원 · partial=false 로 full 전환됐다.

랭킹 수치는 실제 제거 인원만큼만 감소: members 6,954→6,944 · collected 7,055→7,045 · totalMembers 8,103→8,083 ·
member_sns instagram 2,963→2,961 · tiktok 2,879→2,876 · X+IG+TT 2,459→2,457 · IG 타깃 3,174→3,172.
(신멤버 5명 추가 후: members 6,949 · collected 7,050 · totalMembers 8,088 · tiktok 2,881 · X+TT 424 · partialTeams 158 · fullTeams 1,227.)
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

# 팀별: 제거 후 members 목록, memberCount(공식 현원), bioJa 에 있어야 하는 인원 문구(None 이면 인원수 단정 금지)
EXPECT = {
    "かすみ草とステラ": (["石間実咲", "川菜光", "立花杏", "市川こころ", "佐藤心遥", "大原誉", "花井詩", "平瀬なごみ", "谷菜乃花", "星川美優"], 10, "現在10人で活動中"),
    "TEARS-ティアーズ-": (["秋葉レイ", "葉山あゆり", "虹音ねね", "篠宮優佳", "水星鈴"], 5, "現在5人で活動中"),
    "あいすなっつ": (["ゆめぴりか", "ぱちぱちらむね", "たるるまの", "しらたましゅ", "げきあつぽめ", "あまねえる", "おとはねね"], 7, "現在7人で活動中"),
    "アルテミスの翼": (["ユニコーン・リョーカ", "ペルセウス・ツカサ", "カシオペア・キアラ", "アテナ・シオリ", "セリナ・エンジェル", "美波那緒", "ヴィエルジュ・ミユ", "アクエリアス・イオリ"], 8, "現在8人で活動中"),
    "HIBANA": (["湊川未唯", "七星なな", "藤咲もも", "丸岡由茉"], 4, "現在4人で活動中"),
    "iRiNE": (["宮本菜那", "西尾希美", "目黒萌結", "渡辺優奈", "白崎凪"], 5, "現在5人で活動中"),
    "PATI PATI CANDY...☆": (["ひまわり", "さくら", "おと"], 3, "現在3人で活動中"),
    "オカシリゾート": (["佐藤ふう", "白夢さゆ", "花園さくら", "咲月すい", "高松あいり"], 5, "現在5人で活動中"),
    "スリジエ": (["恋羽咲希", "神崎結菜", "綾瀬未桜", "春木さち", "歌田麗菜", "宮丸ありす", "星乃虹心", "櫻井すず"], 8, "現在8人で活動中"),
    "BANZAI JAPAN": (["神坂優羽", "九十九愛桜", "藤崎ふみ", "天海ゆきね", "妃咲あんな", "喜瀬マリア", "朝日奈みみ"], 7, "現在7人で活動中"),
    "SEKAIE☆": (["柚木毬乃", "三好りん", "仲原芙海", "立華みくる", "桜井愛莉", "齋藤なな", "相葉はる"], 7, "現在7人で活動中"),
    "パラディーク": (["浜辺しす\u3099く", "灯田にし\u3099", "新木るの", "来栖ゆる", "桜空ちゅいん", "雛月ひな", "楪みかん"], 7, "現在7人で活動中"),
    "AIMIA": (["白瀬リア", "世界めると"], 2, "現在2人で活動中"),
    "Dr.CUTTER": (["毒喰 病", "堕天使=憂憂", "可哀 よごれ", "ルカ", "Nekkkky", "週休七日", "ぼく"], 7, "現在7人で活動中"),
    "SAI ²Rium": (["あずき はな", "七宮 はるひ", "入間 るる", "早乙女 ゆゆ", "月乃 りりか", "楠 こはる"], 6, None),
    "むげんこんぜ": (["雛森翠", "雪城葵", "遥恋こはく", "春乃愛音", "桜羽唯愛", "日向美咲"], 6, None),
    "ミルフィオーレ": (["茉白まろ", "天満凛", "菜乃美沙", "彩羽すい", "紡希るる"], 5, "現在5人で活動中"),
}
# 팀명, 제거된 멤버 이름, 개인 X 핸들(없으면 None)
REMOVED = [
    ("かすみ草とステラ", "福井ひより", "kastella_hiyori"),
    ("TEARS-ティアーズ-", "小坂うさ", "usa_tears"),
    ("あいすなっつ", "すいむみんと", "mint_icenuts"),
    ("アルテミスの翼", "ライブラ・ヒナ", "hina_nico0927"),
    ("HIBANA", "叶雫由依", "hbn_yui"),
    ("iRiNE", "林茜実里", "amiri_irine"),
    ("PATI PATI CANDY...☆", "りんか", "rinka_ppc"),
    ("オカシリゾート", "地主おとは", "okashi_re_otoha"),
    ("スリジエ", "青葉えいか", "eika_cer"),
    ("BANZAI JAPAN", "安堂舞花", "maika_a_bj"),
    ("SEKAIE☆", "中村美結", "miyu_sekaie"),
    ("SEKAIE☆", "真白りりあ", "riria_sekaie"),
    ("パラディーク", "水野めい", "para_mei"),
    ("AIMIA", "おのせりちゃん。", "aimia_seri"),
    ("Dr.CUTTER", "十アルタ", "dr_aruta"),
    ("Dr.CUTTER", "眠夢", "dr__nemu"),
    ("SAI ²Rium", "朝比奈 花帆", None),
    ("むげんこんぜ", "桃瀬夢似", "mugen_yuni"),
    ("ミルフィオーレ", "藍音ふみな", "milfi_fumina"),
    ("ミルフィオーレ", "姫野愛雪", "milfi_ayu"),
]
# 랭킹(X 수집)에서 빠진 10명 핸들(나머지 10명은 랭킹 미등재)
RANKED_REMOVED = ["kastella_hiyori", "usa_tears", "amiri_irine", "rinka_ppc", "eika_cer",
                  "maika_a_bj", "miyu_sekaie", "riria_sekaie", "para_mei", "mugen_yuni"]
KIDS_HOLD = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")
PHOTO_RE = re.compile(r"assets/teams/[\w.-]+-m\d+\.webp$")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class WithdrawnMembers20CleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.mf = _load("data/idol_member_followers.json")
        cls.ms = _load("data/idol_member_sns.json")
        cls.rep = _load("data/member_sns_totals_report.json")
        cls.tot = _load("data/idol_sns_totals.json")
        cls.pby = {t["name"]: t for t in cls.prof["teams"]}
        cls.tby = {t["name"]: t for t in cls.teams["teams"]}
        cls.mby = {t["name"]: t for t in cls.mf["teams"]}
        cls.sby = {t["name"]: t for t in cls.tot["teams"]}

    def test_profiles_members_and_bio(self):
        rx = re.compile(r"現在(\d+)人で活動中")
        for name, (members, mc, bio) in EXPECT.items():
            rec = self.pby[name]
            self.assertEqual(rec["members"], members, name)
            self.assertEqual([m["name"] for m in rec["memberProfiles"]], members, name)
            self.assertEqual(len(rec["membersKo"]), len(members), name)
            self.assertEqual(rec["memberCount"], mc, name)
            m = rx.search(rec["bioJa"])
            if bio:
                self.assertIn(bio, rec["bioJa"], name)
            else:
                # 공식 현원과 프로필 목록이 어긋나는 팀은 인원수를 단정하지 않는다.
                self.assertIsNone(m, (name, rec["bioJa"]))
            self.assertEqual(bool(m) and int(m.group(1)) == len(members) or not bio, True, name)

    def test_teams_mirror_profiles(self):
        for name, (members, mc, bio) in EXPECT.items():
            # teams 문서는 팀명 표기를 정규화한다(PATI PATI CANDY...☆ → PATI PATI CANDY…☆)
            # 2027-01-01 싱크부터 teams 문서 팀명 표기는 "..." 그대로(PATI PATI CANDY...☆) — 두 표기 모두 대조한다.
            row = self.tby.get(name.replace("...", "…")) or self.tby.get(name) or next(r for r in self.teams["teams"] if r["name"] == name)
            self.assertEqual(row["members"], members, name)
            self.assertEqual([m["name"] for m in row["memberProfiles"]], members, name)
            if bio:
                self.assertIn(bio, row["bioJa"], name)
            else:
                self.assertIsNone(re.search(r"現在\d+人で活動中", row["bioJa"]), name)

    def test_bio_ko_and_ja_other_counts(self):
        self.assertIn("2인조", self.pby["AIMIA"]["bio"])
        self.assertNotIn("3인조", self.pby["AIMIA"]["bio"])
        self.assertIn("6人組アイドルグループ", self.pby["SAI ²Rium"]["bioJa"])
        self.assertNotIn("7人組", self.pby["SAI ²Rium"]["bioJa"])
        self.assertIn("6人組アイドル", self.pby["むげんこんぜ"]["bioJa"])
        self.assertNotIn("7人組", self.pby["むげんこんぜ"]["bioJa"])
        self.assertIn("6인조 아이돌", self.pby["むげんこんぜ"]["bio"])
        self.assertNotIn("7인조", self.pby["むげんこんぜ"]["bio"])

    def test_removed_members_absent_everywhere(self):
        names = {n for _, n, _ in REMOVED}
        self.assertEqual(len(REMOVED), 20)
        prof_text = (ROOT / "data/idol_team_profiles.json").read_text(encoding="utf-8")
        for team, name, handle in REMOVED:
            rec = self.pby[team]
            self.assertNotIn(name, rec["members"], (team, name))
            self.assertNotIn(name, [m["name"] for m in rec["memberProfiles"]], (team, name))
            trow = self.tby.get(team.replace("...", "…")) or self.tby.get(team) or next(r for r in self.teams["teams"] if r["name"] == team)
            self.assertNotIn(name, trow["members"], (team, name))
            if handle:
                for doc_teams in (self.prof["teams"], self.teams["teams"]):
                    for t in doc_teams:
                        for mp in t.get("memberProfiles") or []:
                            if handle == "hina_nico0927" and t["name"] == "INSPIRE":
                                continue  # 공유 핸들(陽菜/INSPIRE)은 다른 팀 멤버로 유지
                            blob = json.dumps(mp, ensure_ascii=False).lower()
                            self.assertNotIn("/" + handle.lower(), blob, (t["name"], mp.get("name")))
                if handle != "hina_nico0927":  # INSPIRE 陽菜 프로필에는 그대로 남는다
                    self.assertNotIn('x.com/' + handle + '"', prof_text, handle)
        mfh = {m["handle"].lower() for m in self.mf["members"]}
        msh = {m["handle"].lower() for m in self.ms["members"]}
        for h in RANKED_REMOVED:
            self.assertNotIn(h, mfh, h)
            self.assertNotIn(h, msh, h)
        for h in ("mint_icenuts", "hbn_yui", "okashi_re_otoha", "aimia_seri", "dr_aruta", "dr__nemu",
                  "milfi_fumina", "milfi_ayu"):
            self.assertNotIn(h, mfh, h)
        # 동명이인(Girls be bad りんか @gbb_rinka)만 남는다 — 제거 대상 りんか(@rinka_ppc)는 없다.
        self.assertEqual([(m["handle"], m["team"]) for m in self.mf["members"] if m["name"] in names],
                         [("gbb_rinka", "Girls be bad")])
        # 공유 핸들(陽菜/INSPIRE)은 다른 팀 멤버로 그대로 남는다 — アルテミスの翼 쪽 프로필만 빠진다.
        hina = [m for m in self.mf["members"] if m["handle"] == "hina_nico0927"]
        self.assertEqual([(m["team"], m["followers"]) for m in hina], [("INSPIRE", 2397)])
        self.assertNotIn("hina_nico0927", [h.lower() for h in self.mby["アルテミスの翼"]["memberHandles"]])
        self.assertIn("hina_nico0927", [h.lower() for h in self.mby["INSPIRE"]["memberHandles"]])

    def test_protected_and_future_graduates_kept(self):
        # 2027년 졸업 예정자는 유지
        for team, keep in (("かすみ草とステラ", ["市川こころ", "佐藤心遥", "立花杏"]),
                           ("BANZAI JAPAN", ["神坂優羽"]), ("AIMIA", ["白瀬リア"]),
                           ("SAI ²Rium", ["月乃 りりか"])):
            for n in keep:
                self.assertIn(n, self.pby[team]["members"], (team, n))
        # 졸업 철회는 유지
        self.assertIn("春木さち", self.pby["スリジエ"]["members"])
        # 조사 메모만 남긴 2건은 손대지 않는다
        self.assertIn("花宮るい", self.pby["メモワールパルファム"]["members"])
        self.assertEqual(len(self.pby["メモワールパルファム"]["members"]), 5)
        self.assertEqual(self.pby["ドレスコード"]["members"],
                         ["御伽りるむ", "百宮みも", "秋田こまち", "早坂わむ", "月野あのん"])
        # 신규 멤버 5명은 같은 날 후속 작업(2026-12-31)으로 추가됐다 — 이제 members 에 있다.
        for team, mn in (("あいすなっつ", "げきあつぽめ"), ("あいすなっつ", "あまねえる"), ("あいすなっつ", "おとはねね"),
                         ("オカシリゾート", "高松あいり"), ("Dr.CUTTER", "ぼく")):
            self.assertIn(mn, self.pby[team]["members"], (team, mn))
        self.assertIn("高松あいり", self.pby["オカシリゾート"]["evidence"])
        self.assertIn("ぼく", self.pby["Dr.CUTTER"]["evidence"])
        self.assertIn("げきあつぽめ", self.pby["あいすなっつ"]["evidence"])

    def test_member_profile_photos_still_resolve(self):
        for name, (members, _, _) in EXPECT.items():
            for mp in self.pby[name]["memberProfiles"]:
                self.assertTrue(PHOTO_RE.match(mp.get("photo") or ""), (name, mp.get("name"), mp.get("photo")))
                self.assertTrue((ROOT / mp["photo"]).is_file(), mp["photo"])

    def test_team_x_sums_after_removal(self):
        want = {"かすみ草とステラ": 18990, "TEARS-ティアーズ-": 6222, "あいすなっつ": 53269,
                "アルテミスの翼": 70187, "HIBANA": 13649, "iRiNE": 34082, "PATI PATI CANDY...☆": 4109,
                "オカシリゾート": 19615, "スリジエ": 99055, "BANZAI JAPAN": 23179,
                "SEKAIE☆": 62109, "パラディーク": 30687, "AIMIA": 2355, "Dr.CUTTER": 4019,
                "むげんこんぜ": 6804, "ミルフィオーレ": 7897}
        for name, s in want.items():
            row = self.mby[name]
            self.assertEqual(row["followersSum"], s, name)
            self.assertEqual(row["countedMembers"], len(EXPECT[name][0]), name)
            self.assertEqual(row["memberCount"], EXPECT[name][1], name)
        # 신멤버 5명 추가 후 3팀 모두 전체 집계(partial=false) — 나머지도 전체 집계
        for name in ("あいすなっつ", "オカシリゾート", "Dr.CUTTER",
                     "HIBANA", "ミルフィオーレ", "AIMIA", "SEKAIE☆", "かすみ草とステラ"):
            self.assertFalse(self.mby[name]["partial"], name)
        # SAI ²Rium — 2027-01-02 X 미수집 멤버 실측으로 X 랭킹 편입(같은 날 유키 X 병합으로 285→286위 · 37,424)
        self.assertEqual(self.mby["SAI ²Rium"]["rank"], 286)

    def test_ranking_counts_exact_delta(self):
        c = self.mf["counts"]
        self.assertEqual(c["members"], 7303)
        self.assertEqual(c["teams"], 1555)
        self.assertEqual(c["partialTeams"], 147)
        self.assertEqual(c["fullTeams"], 1408)
        self.assertEqual(c["collected"], 7414)
        self.assertEqual(c["totalMembers"], 8110)
        cov = self.mf["coverage"]
        self.assertEqual(cov["uniqueMembers"], 7303)
        self.assertEqual(cov["totalMembers"], 8110)
        self.assertEqual(cov["collected"], 7414)
        self.assertEqual(cov["ratio"], round(7414 / 8110.0, 4))
        self.assertEqual([m["rank"] for m in self.mf["members"]], list(range(1, 7304)))
        self.assertEqual([t["rank"] for t in self.mf["teams"]], list(range(1, 1556)))
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6744,
                                                 "teamsMajor": 59, "teamsUnderground": 1496})

    def test_member_sns_counts_and_report(self):
        c = self.ms["counts"]
        self.assertEqual(c["members"], 7303)
        self.assertEqual(c["x"], 7303)
        self.assertEqual(c["instagram"], 2957)
        self.assertEqual(c["tiktok"], 3021)
        self.assertEqual(c["badges"], {"X": 3779, "X+IG": 503, "X+IG+TT": 2454, "X+TT": 567})
        self.assertEqual(sum(c["badges"].values()), 7303)
        self.assertEqual(c["uncollected"], {"instagram": 4346, "tiktok": 4282})
        self.assertEqual([m["rank"] for m in self.ms["members"]], list(range(1, 7304)))
        rank = {m["handle"]: m["rank"] for m in self.mf["members"]}
        for m in self.ms["members"]:
            self.assertEqual(m["rank"], rank[m["handle"]], m["handle"])
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.rep["counts"], c)
        self.assertEqual(self.rep["sources"]["x"]["members"], 7303)
        self.assertTrue(all(ch["pass"] for ch in self.rep["checks"]))

    def test_sns_totals_teams_after_removal(self):
        want_x = {"スリジエ": 99055, "アルテミスの翼": 70187, "SEKAIE☆": 62109, "iRiNE": 34082,
                  "パラディーク": 30687, "BANZAI JAPAN": 23179, "かすみ草とステラ": 18990,
                  "PATI PATI CANDY...☆": 4109, "むげんこんぜ": 6804, "TEARS-ティアーズ-": 6222}
        for name, x in want_x.items():
            self.assertEqual(self.sby[name]["x"], x, name)
        self.assertEqual(self.sby["スリジエ"]["total"], 99055 + 16400 + 273817 + 63)  # 2027-01-02 싱크 실측 갱신 YouTube 16300→16400
        self.assertEqual(self.tot["counts"]["teams"], 1616)  # 1555 + 솔로 복구 169
        self.assertEqual(self.tot["counts"]["youtube"], 1206)
        self.assertEqual(self.tot["counts"]["instagram"], 746)
        self.assertEqual(self.tot["counts"]["tiktok"], 786)
        self.assertEqual(self.tot["counts"]["x"], 1555)
        self.assertEqual(self.tot["counts"]["soloRecovered"], 61)
        self.assertEqual([t["rank"] for t in self.tot["teams"]], list(range(1, 1617)))

    def test_targets_queue_updated(self):
        sm = _load("data/targets/summary.json")
        self.assertEqual(sm["targets"]["miyu_member_ig_targets"]["rows"], 3183)
        self.assertEqual(sm["memberInstagramTargets"]["membersConsidered"], 7303)
        ig = (ROOT / "data/targets/miyu_member_ig_targets.csv").read_text(encoding="utf-8")
        for h in ("amiri_irine", "miyu_sekaie", "para_mei", "eika_cer", "maika_a_bj", "rinka_ppc",
                  "kastella_hiyori", "usa_tears", "riria_sekaie", "mugen_yuni"):
            self.assertNotIn(h, ig, h)
        mp = _load("data/targets/missing_profiles.json")
        # 팀 목록은 자동싱크마다 늘 수 있다 — missing_profiles 내부 정합성으로 확인한다.
        self.assertEqual(mp["coveredIdolTeams"] + mp["totalEmpty"], mp["totalIdolTeams"])
        self.assertEqual(mp["coveragePct"], round(mp["coveredIdolTeams"] / mp["totalIdolTeams"] * 100, 2))
        self.assertGreaterEqual(mp["coveragePct"], 91.3)
        self.assertEqual(mp["totalIdolTeams"], len([t for t in self.teams["teams"] if t.get("target_type") == "idol"]))

    def test_protected_sets_and_sources(self):
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json",
                    "data/idol_member_followers.json", "data/idol_member_sns.json",
                    "data/idol_sns_totals.json", "data/targets/miyu_member_ig_targets.csv"):
            self.assertNotIn("idol-report.com", (ROOT / rel).read_text(encoding="utf-8"), rel)
        pnames = set(self.pby)
        for kids in KIDS_HOLD:
            self.assertNotIn(kids, pnames, kids)
        for t in self.teams["teams"]:
            if t["name"] in KIDS_HOLD:
                self.assertEqual(t.get("memberProfiles") or [], [], t["name"])
        idol_teams = [t for t in self.teams["teams"] if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or idol._norm_name(t["name"]) in {idol._norm_name(n) for n in pnames}]
        # 2027-01-01 자정 롤오버 자동싱크: 신규 idol 팀 234개(3,541→3,775) · 커버 3,449 = 91.36%.
        mp = _load("data/targets/missing_profiles.json")
        self.assertEqual(len(covered), mp["coveredIdolTeams"])
        self.assertEqual(len(idol_teams), mp["totalIdolTeams"])
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 91.3)

    def test_cocotte_sora_protection_kept(self):
        for rec in (self.pby["Cocotte"], self.tby["Cocotte"]):
            sora = next(m for m in rec["memberProfiles"] if m["name"] == "そら")
            self.assertEqual(sora, {"name": "そら", "nameKo": "소라",
                                    "excludeFromRanking": True, "excludeFromPromotion": True})


if __name__ == "__main__":
    unittest.main()
