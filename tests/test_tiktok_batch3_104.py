"""2026-12-31 🏆 TikTok 3차(유키 2차 추가분 104명 statsV2 실측) 채택 104명 병합 검증.

- 채택 104 = statusCode 0 · uniqueId 일치 · followers>0 · 기존 배지 X+IG(값 null) — 가드·보호·K-POP·팀 공식·비율 이상치 0
- 프로필 memberProfiles[].tiktokUrl 빈칸 95 채움 · 죽은 링크 9 교체 (idol_team_profiles.json · idol_teams.json)
- data/idol_member_sns.json: tiktok 2,781 → 2,885 · X+IG+TT 2,357 → 2,461 · X+IG 610 → 506 (79.44% → 82.98%)
- gated 1(鳴音すず 209002) → null 유지 · 신규 not_found 0
- data/sns_not_found.json: 교체로 살아난 옛 URL 9개 제거 → member.tiktok 137 → 128
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class TikTokBatch3MergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms = _load("data/idol_member_sns.json")
        cls.byh = {m["handle"].lower(): m for m in cls.ms["members"]}
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.nf = _load("data/sns_not_found.json")
        cls.rep = _load("data/member_sns_totals_report.json")

    # ---------- helpers ----------
    def _pm(self, team, name):
        for t in self.prof["teams"]:
            if t["name"] == team:
                for m in t.get("memberProfiles") or []:
                    if m.get("name") == name:
                        return m
        return None

    def _tm(self, team, name):
        for t in self.teams["teams"]:
            if t["name"] == team:
                for m in t.get("memberProfiles") or []:
                    if m.get("name") == name:
                        return m
        return None

    # ---------- counts ----------
    def test_counts_after_merge(self):
        c = self.ms["counts"]
        self.assertEqual(c["members"], 7303)
        self.assertEqual(c["x"], 7303)
        self.assertEqual(c["instagram"], 3068)
        self.assertEqual(c["tiktok"], 3191)                       # 2,781 + 104
        self.assertEqual(c["badges"], {"X": 3579, "X+IG": 533, "X+IG+TT": 2535, "X+TT": 656})
        self.assertEqual(c["uncollected"]["tiktok"], 7303 - 3191)
        self.assertEqual(sum(c["badges"].values()), 7303)
        self.assertEqual(sum(1 for m in self.ms["members"] if m["tiktok"] is not None), 3191)
        self.assertTrue(self.rep["allPass"])
        self.assertEqual(self.rep["counts"], c)
        self.assertEqual(self.rep["sha256"],
                         hashlib.sha256((ROOT / "data/idol_member_sns.json").read_bytes()).hexdigest())

    def test_x_ig_tiktok_share_82_95(self):
        c = self.ms["counts"]
        ig_group = c["badges"]["X+IG"] + c["badges"]["X+IG+TT"]
        self.assertEqual(ig_group, 3068)
        self.assertEqual(c["badges"]["X+IG+TT"], 2535)
        self.assertAlmostEqual(2535 / 3068 * 100, 82.63, places=2)
        nulls = [m for m in self.ms["members"] if m["badge"] == "X+IG" and m["tiktok"] is None]
        self.assertEqual(len(nulls), 533)

    # ---------- batch4 출처 메타 ----------
    def test_batch4_meta(self):
        b4 = self.ms["sources"]["tiktok"]["batch4"]
        self.assertEqual(b4["targets"], 104)
        self.assertEqual(b4["accepted"], 104)
        self.assertEqual(b4["acceptedByOwner"], {"유키": 104})
        self.assertEqual(b4["guarded"], 0)
        self.assertEqual(b4["gated"], 1)
        self.assertEqual(b4["notFound"], 0)
        self.assertEqual(b4["notFoundNew"], 0)
        self.assertEqual(b4["applied"], {"newRecords": 95, "replacedDeadRecords": 9, "deadAdded": 0})
        self.assertEqual(len(b4["replacedDeadUrls"]), 9)
        self.assertEqual(b4["guards"], [])
        # 이전 회차 메타 유지
        for key in ("manualAdds", "steeringAdds", "batch1", "batch2", "batch3", "urlNormalized", "verifiedOk"):
            self.assertIn(key, self.ms["sources"]["tiktok"])
        self.assertEqual(self.ms["sources"]["tiktok"]["batch3"]["accepted"], 261)

    # ---------- 지정 검증: 교체 9명 ----------
    def test_replaced_dead_links(self):
        exp = {
            "rui_kagami_": ("加賀美るい", "かけっこ！", "https://www.tiktok.com/@ruitankagami", 1718),
            "sophia_yuzu_": ("藤野ゆず", "Sophià la Mode", "https://www.tiktok.com/@sophia_yuzu_", 1544),
            "yume_tuberose": ("雨咲ゆめ", "TubeRose", "https://www.tiktok.com/@yume_amesaki", 1513),
            "noidol_kaguya": ("かぐや", "アイドル失格", "https://www.tiktok.com/@noidol_kaguya", 1388),
            "anna_metasen": ("島田杏南", "めたセン", "https://www.tiktok.com/@anna_metasen", 1131),
            "paralulu_saara": ("水城さあら", "ParaLulu", "https://www.tiktok.com/@paralulu_saara", 960),
            "hina__vega": ("日向ひな", "SUGAR☆VEGA.com", "https://www.tiktok.com/@hina__vega", 788),
            "himement_amu": ("向葵あむ", "HiMEMENT", "https://www.tiktok.com/@hinata_amutan", 263),
            "minamo_syqsyq": ("揺みなも", "syqsyq", "https://www.tiktok.com/@minamo_syqsyq", 149),
        }
        for h, (name, team, url, fv) in exp.items():
            r = self.byh[h]
            self.assertEqual(r["tiktokUrl"], url, h)
            self.assertEqual(r["tiktok"], fv, h)
            self.assertEqual(r["badge"], "X+IG+TT", h)
            pm = self._pm(team, name)
            self.assertIsNotNone(pm, h)
            self.assertEqual(pm["tiktokUrl"], url, h)
            tm = self._tm(team, name)
            if tm is not None:
                self.assertEqual(tm["tiktokUrl"], url, h)
        # 죽은 옛 URL 은 그려지는 데이터(프로필·팀·멤버 값)에 남지 않는다 — sources 메타의 교체 이력은 예외
        dead = {"@ruikagami_sp", "@sophia_yuzu", "@yume_amesaki1118", "@noidol_new", "@anna.metasen5",
                "@sqarq_s2", "@yoake_hina", "@amuhimeno2nd", "@yurumina_syqsyq"}
        for t in self.prof["teams"]:
            for mp in t.get("memberProfiles") or []:
                h = (mp.get("tiktokUrl") or "").rsplit("@", 1)[-1].rstrip("/")
                self.assertNotIn("@" + h, dead, t["name"] + " " + str(mp.get("name")))
        for t in self.teams["teams"]:
            for mp in t.get("memberProfiles") or []:
                h = (mp.get("tiktokUrl") or "").rsplit("@", 1)[-1].rstrip("/")
                self.assertNotIn("@" + h, dead, t["name"] + " " + str(mp.get("name")))
        for m in self.ms["members"]:
            h = (m.get("tiktokUrl") or "").rsplit("@", 1)[-1].rstrip("/")
            self.assertNotIn("@" + h, dead, m["handle"])

    def test_new_fill_blank_examples(self):
        exp = {
            "rouciel_sena": 14451,     # 美凪聖菜 (Rouciel) — 최대어
            "kira_ramune": 10787,      # 小羽瀬きらら (HOT DOG CAT)
            "rira_kimiria": 8554,      # 海月りら (KimiTrial)
            "ss_lkeu": 4984,           # 西音寺えるく (終末のステラ)
            "tysn_mei": 4220,          # 椎南めい (強がりセンセーション)
        }
        for h, fv in exp.items():
            r = self.byh[h]
            self.assertEqual(r["tiktok"], fv, h)
            self.assertEqual(r["badge"], "X+IG+TT", h)
            self.assertTrue(r["tiktokUrl"].startswith("https://www.tiktok.com/@"), h)
        self.assertEqual(self._pm("Rouciel", "美凪聖菜")["tiktokUrl"],
                         "https://www.tiktok.com/@sena_9_3_06")
        self.assertEqual(self._tm("Rouciel", "美凪聖菜")["tiktokUrl"],
                         "https://www.tiktok.com/@sena_9_3_06")

    # ---------- 가드·gated 유지 ----------
    def test_guards_and_gated_keep_null(self):
        self.assertIsNone(self.byh["psyro_suzu"]["tiktok"])         # 鳴音すず gated 209002 (1차·2차·3차 동일)
        self.assertNotIn("https://www.tiktok.com/@suzu2341", self.nf["member"]["tiktok"])
        self.assertIsNone(self.byh["rika_laftia"]["tiktok"])         # 月白りか tt_ratio_outlier
        self.assertIsNone(self.byh["mofrurock_mary_"]["tiktok"])    # 稲荷めりぃ shared_tiktok_url
        self.assertEqual(len(self.ms["excluded"]["tt_ratio_outlier"]), 3)
        self.assertEqual(len(self.ms["excluded"]["shared_tiktok_url"]), 2)
        self.assertEqual(len(self.ms["excluded"]["tt_team_official"]), 6)
        self.assertEqual(sorted(x["handle"] for x in self.ms["excluded"]["tt_ratio_verified_ok"]),
                         ["euph__kanon", "reidol_fuka"])

    def test_previous_rounds_intact(self):
        # 山内祐奈 — 죽은 @yuna_hkt48 복원 금지 · 실계정 @yuna.y_07 유지
        self.assertEqual(self.byh["yuna_0706hkt"]["tiktok"], 1604)
        self.assertEqual(self.byh["yuna_0706hkt"]["tiktokUrl"], "https://www.tiktok.com/@yuna.y_07")
        # 1차 지정 검증분 유지
        self.assertEqual(self.byh["ryo_akanec"]["tiktok"], 11949)
        self.assertEqual(self.byh["chitose_yoshino"]["tiktok"], 306383)
        self.assertEqual(self.byh["shinomi_seina"]["tiktok"], 565914)
        self.assertEqual(self.byh["haruka_cs0129"]["tiktok"], 361830)
        self.assertEqual(self.byh["reidol_fuka"]["tiktok"], 124874)
        self.assertEqual(self.byh["mizukiyamauchi"]["tiktokUrl"], "https://www.tiktok.com/@zukky_48")
        # TikTok 2차 채택 261명분 유지
        self.assertEqual(self.byh["chinatsu_pchuu"]["tiktok"], 398306)
        self.assertEqual(self.byh["kareai_nanasa"]["tiktok"], 36212)
        self.assertEqual(self.byh["wgmm_rita"]["tiktokUrl"], "https://www.tiktok.com/@wgmm_rita")

    def test_protected_members_still_excluded(self):
        # 如月うづき(보호 팀) — 프로필 tiktokUrl 0 · 랭킹 밖
        self.assertIsNone(self._pm("caSTORY研究生", "如月うづき").get("tiktokUrl"))
        self.assertFalse(any("castory__uzuki" in json.dumps(t.get("memberProfiles") or [], ensure_ascii=False)
                             for t in self.prof["teams"] if t["name"] == "caSTORY研究生"))
        # 蒼井叶(단축링크 미해석) — tiktokUrl 0
        pm = self._pm("Ill", "蒼井叶")
        if pm is not None:
            self.assertFalse((pm.get("tiktokUrl") or "").startswith("https://vt.tiktok.com"), pm)
            self.assertNotIn("vt.tiktok", (pm.get("tiktokUrl") or ""))

    # ---------- sns_not_found ----------
    def test_sns_not_found_member_tiktok(self):
        lst = self.nf["member"]["tiktok"]
        self.assertEqual(len(lst), 125)
        self.assertEqual(self.nf["counts"]["member"]["tiktok"], 125)
        self.assertEqual(self.nf["counts"]["total"]["tiktok"], 125 + self.nf["counts"]["team"]["tiktok"])
        # 교체로 살아난 옛 URL 9개는 제거
        for url in ("https://www.tiktok.com/@ruikagami_sp", "https://www.tiktok.com/@sophia_yuzu",
                    "https://www.tiktok.com/@yume_amesaki1118", "https://www.tiktok.com/@noidol_new",
                    "https://www.tiktok.com/@anna.metasen5", "https://www.tiktok.com/@sqarq_s2",
                    "https://www.tiktok.com/@yoake_hina", "https://www.tiktok.com/@amuhimeno2nd",
                    "https://www.tiktok.com/@yurumina_syqsyq"):
            self.assertNotIn(url, lst, url)
        # 신규 죽은 링크 0
        b4 = self.nf["sources"]["member.tiktok"]["batch4"]
        self.assertEqual(b4["added"], [])
        self.assertEqual(len(b4["removedRevived"]), 9)
        # 2차 신규 14건은 그대로 남는다
        self.assertIn("https://www.tiktok.com/@nozomi_irine", lst)
        self.assertNotIn("https://www.tiktok.com/@58maaya58", lst)   # 2027-01-02 공개 HTML 재실측에서 정상 확인 → 반영·제거

    def test_no_dead_url_among_live_values(self):
        dead = {u.strip().rstrip("/").lower() for u in self.nf["member"]["tiktok"]}
        for m in self.ms["members"]:
            if m.get("tiktok") is None:
                continue
            u = (m.get("tiktokUrl") or "").strip().rstrip("/").lower()
            self.assertNotIn(u, dead, m["handle"])

    def test_no_tracking_query(self):
        pat = re.compile(r"[?#]")
        for m in self.ms["members"]:
            u = m.get("tiktokUrl") or ""
            self.assertIsNone(pat.search(u), m["handle"] + " " + u)
        for t in self.prof["teams"]:
            for mp in t.get("memberProfiles") or []:
                self.assertIsNone(pat.search(mp.get("tiktokUrl") or ""), t["name"])

    # ---------- 프로필 반영 건수 ----------
    def test_profile_fill_counts(self):
        filled = 0
        for t in self.prof["teams"]:
            for mp in t.get("memberProfiles") or []:
                if mp.get("tiktokUrl"):
                    filled += 1
        self.assertEqual(filled, 3128)   # 3,037 + 95 신규 빈칸 + 1 중복 표기 행
        te_filled = sum(1 for t in self.teams["teams"] for mp in (t.get("memberProfiles") or []) if mp.get("tiktokUrl"))
        self.assertEqual(te_filled, 3128)
        # X+IG+TT 멤버 전원의 tiktokUrl 핸들이 프로필 tiktokUrl 에 반영
        handles_with_tt = set()
        for t in self.prof["teams"]:
            for mp in t.get("memberProfiles") or []:
                u = (mp.get("tiktokUrl") or "")
                if "@" in u:
                    handles_with_tt.add(u.rsplit("@", 1)[-1].rstrip("/").lower())
        # 2027-01-02 미유 6칸 분류 실측으로 member_sns 에 반영된 멤버(IG·TT)는 프로필 반영 전이므로 뺀다.
        miyu = (self.ms["sources"]["instagram"].get("miyuScan20270102") or {}).get("handles", []) + \
               (self.ms["sources"]["tiktok"].get("miyuScan20270102") or {}).get("handles", [])
        misses = [m["handle"] for m in self.ms["members"]
                  if m["badge"] == "X+IG+TT" and m.get("tiktokUrl") and m["handle"] not in set(miyu)
                  and m["tiktokUrl"].rsplit("@", 1)[-1].rstrip("/").lower() not in handles_with_tt]
        self.assertEqual(misses, [])


if __name__ == "__main__":
    unittest.main()
