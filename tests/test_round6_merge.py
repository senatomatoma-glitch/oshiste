"""오시스테 라운드6 스캔 병합(2026-12-29) 회귀 테스트.

- 별칭 전환 high 37건(이름 변형 22 · 공식 멤버 목록 11 · スプラウト学園 研修生 4) — Lua-fllory 정본명 오타 정정 포함
- 비아이돌 artist high 180건(target_type·category artist · 랭킹 겹침 0)
- bioJa 오타·사실 오류 3건(≠ME 2019年結成 · kimikara 괄호 · THE TRAINTRAINS 괄호)
- members 보강(the Nulls 4 · ハイシーユース 11 · RAD SUPERIORS 5 · Sakura Bloom Superiors 5 · スプラウト学園 5)
- ≠ME 菅波 美玲 졸업 정리(커밋 2) — 14명 · 랭킹 재계산 결과(members 6,461 · ≠ME 팀 랭킹 4위)

표준 라이브러리만 쓴다(네트워크 없음).
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402

NORM = idol._norm_name

ALIAS_37 = [
    # (a) 이름 변형 22 — (별칭 행, 정본)
    ("Highspec BaKa", "Highspec Ba【Z∞】Ka"),
    ("Lily's Dolls", "Lily's Doll"),
    ("Lua-fllory", "Lua-flory"),  # 정본명 오타 정정 — 기존 Lua-flory 빈 행이 정본, Lua-fllory 가 별칭
    ("LってなんのLですか？", "Lって何のLですか？"),
    ("Maid in Maiden", "Made in Maiden"),
    ("Misty Serena", "Misty Syrena"),
    ("MyDearDalrin'", "MyDearDarlin’"),
    ("PUREMOROH", "PUREMORPH"),
    ("ROY Limited GIIRFRIEND", "ROY Limited GIRLFRIEND"),
    ("SOCIALxMATCH", "SOCIAL×MATCH"),
    ("USHIMITSU", "丑03-USHIMITSU-"),
    ("スパンコールグットタイムズ", "スパンコールグッドタイムズ"),
    ("僕が見たかった⻘空(⻘空組)", "僕が見たかった青空"),
    ("僕と契約して共依存してよ…", "僕と契約して狂依存してよ…"),
    ("大阪☆春夏秋冬", "新章 大阪☆春夏秋冬"),
    ("あおぞらをきみに", "あおぞらをキミに"),
    ("あかぎ団-AKAGIDAN-", "あかぎ団"),
    ("泡沫リリックス(泡沫Lyrics)", "泡沫リリックス"),
    ("ЯiＭ:MiR(リムミル)", "ЯiM:MiR"),
    ("FLORERISA(ex.elseed)", "FLORERISA"),
    ("AVAM(ex.MiKiOdA IDOL PROJECT)", "AVAM"),
    ("RURU:MERRY(ex.グラたまneo)", "RURU:MERRY"),
    # (b) 공식 멤버 목록 11
    ("ANJU(RAD SUPERIORS)", "RAD SUPERIORS"),
    ("YUI(RAD SUPERIORS)", "RAD SUPERIORS"),
    ("YURI(RAD SUPERIORS)", "RAD SUPERIORS"),
    ("SARA(RAD SUPERIORS)", "RAD SUPERIORS"),
    ("COCO(RAD SUPERIORS)", "RAD SUPERIORS"),
    ("miko(Sakur Bloom Superiors)", "Sakura Bloom Superiors"),
    ("sa-ra(Sakur Bloom Superiors)", "Sakura Bloom Superiors"),
    ("sana(Sakur Bloom Superiors)", "Sakura Bloom Superiors"),
    ("cocco(Sakur Bloom Superiors)", "Sakura Bloom Superiors"),
    ("にべ子（the Nulls）", "the Nulls"),
    ("久保田もも(ハイシーユース)", "ハイシーユース"),
    # (c) スプラウト学園 研修生 4
    ("あかり(スプラウト学園)", "スプラウト学園"),
    ("いちの(スプラウト学園)", "スプラウト学園"),
    ("かな(スプラウト学園)", "スプラウト学園"),
    ("すいね(スプラウト学園)", "スプラウト学園"),
]

MEMBER_ENRICHED = {
    "the Nulls": ["みにゅん", "ナツミエマ", "オクヤマウイ", "にべ子"],
    "ハイシーユース": ["十南りお", "花咲ゆゆ", "華山結名", "マチカネアオイ", "虹花まる", "星沢玲衣",
                     "真白モカ", "天乃みりおん", "千斗星愛莉", "久保田もも", "桜乃いち葉"],
    "RAD SUPERIORS": ["ANJU", "YUI", "YURI", "SARA", "COCO"],
    "Sakura Bloom Superiors": ["miko", "sa-ra", "sana", "nami", "cocco"],
    "スプラウト学園": ["あかり", "いちの", "かな", "すいね", "しほ"],
}

# 메이저·STARTO 아이돌 오분류 0 가드
# (2026-12-29 라운드7 — 純烈은 ja.wikipedia 확인으로 artist medium 8팀에 포함돼 artist 로 분리 — 이 가드에서 제외.)
MAJOR_IDOLS_KEEP_IDOL = (
    "Aぇ! group", "Hey! Say! JUMP", "Number_i", "&TEAM", "King & Prince", "EBiDAN TOKYO",
    "乃木坂46", "ILLIT", "Snow Man", "FRUITS ZIPPER", "ME:I", "超ときめき♡宣伝部",
    "ももいろクローバーZ", "=LOVE", "≒JOY", "AKB48", "STU48",
)


def _load():
    prof = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))["teams"]
    teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))["teams"]
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof}
    tby = {}
    for t in teams:
        tby.setdefault(NORM(t["name"]), t)
    return pby, tby, mf


class Round6MergeDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pby, cls.tby, cls.mf = _load()

    # ---- 별칭 37건 ------------------------------------------------------------
    def test_alias_37_converted(self):
        self.assertEqual(len(ALIAS_37), 37)
        # 별칭 행은 그 표기가 이벤트 라인업에 있을 때만 팀 DB 에 생긴다 — 자동싱크가 이벤트를 갱신하며
        # 그 표기가 사라진 건은 팀 행이 없을 수 있다(라운드10: Lua-fllory). 별칭 정의(TEAM_ALIASES·프로필 aliases)는 유지 확인.
        missing_rows = []
        for alias, canon in ALIAS_37:
            row = self.tby.get(NORM(alias))
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], canon)
            self.assertIn(alias, (self.tby.get(NORM(canon)) or {}).get("aliases") or [], canon)
            self.assertNotIn(NORM(alias), self.pby, alias)  # 별칭 중복 프로필 없음
            if row is None:
                missing_rows.append(alias)
                continue
            self.assertEqual(row.get("aliasOf"), canon, alias)
            self.assertNotIn("photo", row, alias)
        # 2026-12-31 회장 별칭 중복 정리·비입장권 카드 제거로 라인업이 사라진 별칭 행 3건은 팀 행 없음(매핑 유지):
        # Lua-fllory(자동싱크) · USHIMITSU·あかぎ団-AKAGIDAN-(중복 이벤트 정리로 라인업 출처 행 제거).
        self.assertEqual(missing_rows, ["Lua-fllory", "USHIMITSU", "あかぎ団-AKAGIDAN-"])
        # TEAM_ALIASES 수동 매핑에도 같은 37건
        for alias, canon in ALIAS_37:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)

    def test_lua_flory_canonical_name_fixed(self):
        self.assertIn("Lua-flory", [p["name"] for p in self.pby.values()])
        self.assertNotIn("Lua-fllory", [p["name"] for p in self.pby.values()])
        prof = self.pby[NORM("Lua-flory")]
        self.assertIn("Lua-fllory", prof.get("aliases") or [])
        row = self.tby.get(NORM("Lua-flory"))
        self.assertIsNotNone(row)
        self.assertIsNone(row.get("aliasOf"))
        self.assertIn("Lua-fllory", row.get("aliases") or [])
        # 오타 표기(Lua-fllory) 행은 자동싱크 이벤트 갱신으로 사라졌을 수 있다 — 정의는 TEAM_ALIASES 에 남는다.
        alias_row = self.tby.get(NORM("Lua-fllory"))
        if alias_row is not None:
            self.assertEqual(alias_row.get("aliasOf"), "Lua-flory")
        self.assertEqual(idol.TEAM_ALIASES.get("Lua-fllory"), "Lua-flory")

    def test_alias_medium_not_touched(self):
        row = self.tby.get(NORM("A-beck"))
        if row is not None:
            self.assertIsNone(row.get("aliasOf"))

    # ---- 비아이돌 180건 --------------------------------------------------------
    def test_artist_180_high_all_artist(self):
        self.assertEqual(len(idol.ROUND6_ARTIST_HIGH), 180)
        for n in idol.ROUND6_ARTIST_HIGH:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            if row is not None:  # 날짜 롤오버로 빠질 수 있어 존재할 때만
                self.assertEqual(row.get("target_type"), "artist", n)
                self.assertEqual(row.get("category"), "artist", n)

    def test_artist_180_no_ranking_overlap(self):
        art = {NORM(n) for n in idol.ROUND6_ARTIST_HIGH}
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"]}
        self.assertEqual(sorted(art & rank_teams), [])
        self.assertEqual(sorted(art & rank_member_teams), [])

    def test_major_idols_stay_idol_and_no_artist_underground(self):
        for n in MAJOR_IDOLS_KEEP_IDOL:
            k = NORM(n)
            self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            if row is not None:
                self.assertEqual(row.get("target_type"), "idol", n)
        bad = [t["name"] for t in self.tby.values()
               if t.get("category") == "underground" and t.get("target_type") in ("artist", "character")]
        self.assertEqual(bad, [])

    # ---- bioJa 오타 3건 -------------------------------------------------------
    def test_bioja_three_fixes(self):
        p = self.pby[NORM("≠ME")]
        self.assertIn("≠MEは2019年結成、", p.get("bioJa", ""))
        self.assertNotIn("≠MEは2025年結成", p.get("bioJa", ""))
        self.assertEqual(self.tby[NORM("≠ME")].get("bioJa"), p.get("bioJa"))

        p = self.pby[NORM("kimikara（きみから)")]
        self.assertIn("kimikara（きみから）は", p.get("bioJa", ""))
        self.assertNotIn("kimikara（きみから)は", p.get("bioJa", ""))
        self.assertEqual(self.tby[NORM("kimikara（きみから)")].get("bioJa"), p.get("bioJa"))

        p = self.pby[NORM("THE TRAINTRAINS")]
        self.assertNotIn("愛(らぶ）", p.get("bioJa", ""))
        self.assertIn("愛（らぶ）", p.get("bioJa", ""))
        self.assertEqual(self.tby[NORM("THE TRAINTRAINS")].get("bioJa"), p.get("bioJa"))

    # ---- members 보강 ---------------------------------------------------------
    def test_member_enrichment_consistent(self):
        for name, members in MEMBER_ENRICHED.items():
            k = NORM(name)
            p = self.pby[k]
            row = self.tby.get(k)
            self.assertEqual(p.get("members"), members, name)
            self.assertEqual(p.get("memberCount"), len(members), name)
            self.assertEqual(len(p.get("memberProfiles") or []), len(members), name)
            self.assertEqual(len(p.get("membersKo") or []), len(members), name)
            self.assertEqual([m["name"] for m in p["memberProfiles"]], members, name)
            for m in p["memberProfiles"]:
                self.assertFalse(idol.has_ja(m.get("nameKo", "")), (name, m))
            if row is not None:
                self.assertEqual(row.get("members"), members, name)
                self.assertEqual(row.get("membersKo"), p.get("membersKo"), name)
                self.assertEqual(len(row.get("memberProfiles") or []), len(members), name)


class Round6NeqMeCleanupTests(unittest.TestCase):
    """≠ME 菅波 美玲 졸업 정리(커밋 2) — 프로필 14명 · 랭킹 재계산."""

    @classmethod
    def setUpClass(cls):
        cls.pby, cls.tby, cls.mf = _load()

    def test_neqme_profile_and_row_14_members(self):
        p = self.pby[NORM("≠ME")]
        self.assertEqual(p.get("memberCount"), 14)
        self.assertEqual(len(p.get("members") or []), 14)
        self.assertEqual(len(p.get("memberProfiles") or []), 14)
        self.assertEqual(len(p.get("membersKo") or []), 14)
        self.assertNotIn("菅波 美玲", p.get("members") or [])
        self.assertNotIn("菅波 美玲", [m.get("name") for m in p.get("memberProfiles") or []])
        self.assertIn("卒業", p.get("evidence", ""))
        self.assertIn("2026-06-12", p.get("evidence", ""))
        row = self.tby.get(NORM("≠ME"))
        if row is not None:
            self.assertEqual(row.get("members"), p.get("members"))
            self.assertNotIn("菅波 美玲", row.get("members") or [])
            self.assertEqual(len(row.get("memberProfiles") or []), 14)

    def test_ranking_member_removed_and_reranked(self):
        # 2026-12-29 라운드7 추가: 島村嬉唄(きゅるりんってしてみて) · エンジェルリリア(ハイシーユース) 제거로
        #  6,461→6,459 · collected 6,521→6,519 · totalMembers 7,795→7,864(신규 프로필 high 23팀 +70 · 島村 −1) ·
        #  membersMajor 145→477(B 42팀 · i☆Ris · iLiFE! · 高嶺のなでしこ) · membersUnderground 6,316→5,982.
        members = self.mf["members"]
        # 2026-12-29 유키 #114084: artist 3팀 멤버 9명 제거 → 6,459→6,450 · collected 6,519→6,510.
        # 2026-12-30 유키 #114119 전수 재조회 반영 → 멤버 7,002 · collected 7,103 · ratio 0.9001.
        #  → 2026-12-30 #114278/#114357: 中村みずき 졸업·二宮和也 artist 제외·サラ 보류 유지 → 멤버 7,000 · collected 7,101.
        # 2026-12-30 QA 정리: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) artist 전환 → Buzzer01&. 멤버 4명·1팀 랭킹 제외
        self.assertEqual(len(members), 7211)
        self.assertEqual(self.mf["coverage"]["uniqueMembers"], 7211)
        self.assertEqual(self.mf["counts"]["members"], 7211)
        self.assertEqual(self.mf["coverage"]["collected"], 7323)
        self.assertEqual(self.mf["counts"]["collected"], 7323)
        # 2026-12-29 라운드9: 晴れのち恋 memberProfiles 7명 보완(+5)으로 totalMembers 7,870→7,875.
        # 2026-12-29 유키 1/4 조회 전 보완: memberProfiles +16(SIR 7·椿あやね 1·HANA 7·二宮和也 1) → 7,891.
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8075)
        self.assertEqual(self.mf["counts"]["totalMembers"], 8075)
        self.assertAlmostEqual(self.mf["coverage"]["ratio"],
                               round(7323 / 8075.0, 4), places=4)
        self.assertEqual([m["rank"] for m in members], list(range(1, 7212)))
        handles = {m["handle"] for m in members}
        self.assertNotIn("suganami_mirei", handles)
        self.assertNotIn("uta__0624", handles)
        self.assertNotIn("lilia_hns", handles)
        names = {(m["team"], m["name"]) for m in members}
        self.assertNotIn(("≠ME", "菅波 美玲"), names)
        self.assertNotIn(("きゅるりんってしてみて", "島村嬉唄"), names)
        self.assertNotIn(("ハイシーユース", "エンジェルリリア"), names)
        self.assertEqual(self.mf["tierCounts"]["membersMajor"], 559)
        self.assertEqual(self.mf["tierCounts"]["membersUnderground"], 6652)
        self.assertEqual(self.mf["tierCounts"]["membersMajor"], sum(1 for m in members if m["tier"] == "major"))
        self.assertEqual(self.mf["tierCounts"]["membersUnderground"],
                         sum(1 for m in members if m["tier"] == "underground"))
        # 랭킹 멤버 전원이 팀 프로필 memberProfiles 에 남아 있어야 한다(고아 행 0)
        for m in members:
            team = self.pby.get(NORM(m["team"]))
            self.assertIsNotNone(team, m["team"])
            hs = {followers.norm_handle(mp.get("xUrl")) for mp in team.get("memberProfiles") or [] if mp.get("xUrl")}
            self.assertIn(m["handle"], hs, (m["team"], m["handle"]))

    def test_neqme_team_rank_4(self):
        teams = self.mf["teams"]
        self.assertEqual([t["rank"] for t in teams], list(range(1, len(teams) + 1)))
        sums = [t["followersSum"] for t in teams]
        self.assertEqual(sums, sorted(sums, reverse=True))
        ne = next(t for t in teams if t["name"] == "≠ME")
        # 2026-12-30 유키 #114119 랭킹 갱신: 二宮和也(2위)·AKB48(3위)이 새로 앞에 들어와 ≠ME 4→5위.
        #  followersSum 1,809,784(1,808,021 에서 +1,763) · counted 11/14 partial 그대로.
        #  → 2026-12-30 #114357 二宮和也(artist·랭킹 제외) 제거로 ≠ME 5→4위(3위 FRUITS ZIPPER · 5위 iLiFE!).
        self.assertEqual(ne["rank"], 4)
        self.assertEqual(ne["followersSum"], 1900447)   # 2027-01-02 X 미수집 멤버 3명 실측 반영(+91,000)
        self.assertEqual(ne["countedMembers"], 14)
        self.assertEqual(ne["memberCount"], 14)
        self.assertFalse(ne["partial"])
        by_rank = {t["rank"]: t["name"] for t in teams}
        self.assertEqual(by_rank[3], "FRUITS ZIPPER")
        self.assertEqual(by_rank[5], "iLiFE!")
        self.assertEqual(self.mf["counts"]["partialTeams"], sum(1 for t in teams if t.get("partial")))
        self.assertEqual(self.mf["counts"]["fullTeams"], sum(1 for t in teams if not t.get("partial")))


if __name__ == "__main__":
    unittest.main()
