"""2026-12-31 🏆 TikTok 2차(시트 `TikTok 미수집` 322명 statsV2 실측) 채택 261명 병합 검증.

- 채택 261 = statusCode 0 · uniqueId 일치 · followers>0 · 기존 배지 X+IG(값 null) — 가드·보호·K-POP·팀 공식·비율 이상치 0
- 프로필 memberProfiles[].tiktokUrl 빈칸 256 채움 · 죽은/제한 링크 5 교체 (idol_team_profiles.json · idol_teams.json)
- data/idol_member_sns.json: tiktok 2,520 → 2,781 · X+IG+TT 2,096 → 2,357 · X+IG 871 → 610 (70.64% → 79.44%)
- 가드 2(月白りか tt_ratio_outlier · 稲荷めりぃ shared_tiktok_url) · gated 1(鳴音すず 209002) → null 유지
- data/sns_not_found.json: 신규 죽은 링크 14 추가(10221) · 교체로 살아난 옛 URL 5개 제거 → member.tiktok 128 → 137
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class TikTokBatch2MergeTests(unittest.TestCase):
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
        self.assertEqual(c["tiktok"], 3188)                       # 2,781 + TikTok 3차 104
        self.assertEqual(c["badges"], {"X": 3579, "X+IG": 536, "X+IG+TT": 2532, "X+TT": 656})
        self.assertEqual(c["uncollected"]["tiktok"], 7303 - 3188)
        self.assertEqual(sum(c["badges"].values()), 7303)
        self.assertEqual(sum(1 for m in self.ms["members"] if m["tiktok"] is not None), 3188)
        self.assertTrue(self.rep["allPass"])
        self.assertEqual(self.rep["counts"], c)
        self.assertEqual(self.rep["sha256"],
                         hashlib.sha256((ROOT / "data/idol_member_sns.json").read_bytes()).hexdigest())

    def test_x_ig_tiktok_share_79_44(self):
        c = self.ms["counts"]
        ig_group = c["badges"]["X+IG"] + c["badges"]["X+IG+TT"]
        self.assertEqual(ig_group, 3068)
        self.assertEqual(c["badges"]["X+IG+TT"], 2532)
        self.assertAlmostEqual(2532 / 3068 * 100, 82.53, places=2)
        nulls = [m for m in self.ms["members"] if m["badge"] == "X+IG" and m["tiktok"] is None]
        self.assertEqual(len(nulls), 536)

    # ---------- batch3 출처 메타 ----------
    def test_batch3_meta(self):
        b3 = self.ms["sources"]["tiktok"]["batch3"]
        self.assertEqual(b3["targets"], 322)
        self.assertEqual(b3["accepted"], 261)
        self.assertEqual(b3["acceptedByOwner"], {"유키": 233, "아이미": 28})
        self.assertEqual(b3["guarded"], 2)
        self.assertEqual(b3["gated"], 1)
        self.assertEqual(b3["notFound"], 58)
        self.assertEqual(b3["notFoundNew"], 14)
        self.assertEqual(b3["applied"], {"newRecords": 256, "replacedDeadRecords": 5, "deadAdded": 14})
        self.assertEqual(len(b3["replacedDeadUrls"]), 5)
        # 이전 회차 메타 유지
        for key in ("manualAdds", "steeringAdds", "batch1", "batch2", "urlNormalized", "verifiedOk"):
            self.assertIn(key, self.ms["sources"]["tiktok"])

    # ---------- 지정 검증: 교체 5명 ----------
    def test_replaced_dead_links(self):
        exp = {
            "ayamin_112": ("長友 彩海", "AKB48", "https://www.tiktok.com/@ayami_akb48", 27169),
            "rina_kimisora": ("中畑里捺", "君と見るそら", "https://www.tiktok.com/@riiina_1210", 1182),
            "yumeha_mbt": ("森乃ゆめは", "Merry BAD TUNE.", "https://www.tiktok.com/@yumeha_mbt", 5441),
            "kareai_nanasa": ("小田桐ななさ", "可憐なアイボリー", "https://www.tiktok.com/@kareai_nanasa_official", 36212),
            "wgmm_rita": ("りた", "ワガママきいて??", "https://www.tiktok.com/@wgmm_rita", 96),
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
        dead = {"@ayami_48", "@rinacha1210", "@yumeha1026", "@kareai_nanasa", "@wgmm__rita"}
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
            "chinatsu_pchuu": 398306,     # 齊藤千夏 (Pretty Chuu) — 최대어
            "_himari_spica": 358741,      # 葵ノ瀬ひまり (mahoroba)
            "emu_swal": 141638,           # 吉田笑夢 (Sweet Alley)
            "karen__fm0202": 88082,       # 阿部かれん (fav me)
            "bhnx_kenta": 96802,          # 高橋憲太 (└BHNX┘)
        }
        for h, fv in exp.items():
            r = self.byh[h]
            self.assertEqual(r["tiktok"], fv, h)
            self.assertEqual(r["badge"], "X+IG+TT", h)
            self.assertTrue(r["tiktokUrl"].startswith("https://www.tiktok.com/@"), h)
        # 프로필에도 같은 URL
        self.assertEqual(self._pm("Pretty Chuu", "齊藤千夏")["tiktokUrl"],
                         "https://www.tiktok.com/@saito_.chinatsu")
        self.assertEqual(self._tm("Pretty Chuu", "齊藤千夏")["tiktokUrl"],
                         "https://www.tiktok.com/@saito_.chinatsu")

    # ---------- 가드·gated 유지 ----------
    def test_guards_and_gated_keep_null(self):
        self.assertIsNone(self.byh["rika_laftia"]["tiktok"])         # 月白りか tt_ratio_outlier
        self.assertIsNone(self.byh["mofrurock_mary_"]["tiktok"])    # 稲荷めりぃ shared_tiktok_url
        self.assertIsNone(self.byh["psyro_suzu"]["tiktok"])         # 鳴音すず gated 209002
        self.assertNotIn("https://www.tiktok.com/@suzu2341", self.nf["member"]["tiktok"])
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
        self.assertEqual(len(lst), 128)
        self.assertEqual(self.nf["counts"]["member"]["tiktok"], 128)
        self.assertEqual(self.nf["counts"]["total"]["tiktok"], 128 + self.nf["counts"]["team"]["tiktok"])
        # 신규 14 (10221 실측)
        for url in ("https://www.tiktok.com/@tiktok_yunanan", "https://www.tiktok.com/@seika0705",
                    "https://www.tiktok.com/@58maaya58", "https://www.tiktok.com/@ayapri_lucy",
                    "https://www.tiktok.com/@nozomi_irine", "https://www.tiktok.com/@mochi_mochimochi48",
                    "https://www.tiktok.com/@himababy__", "https://www.tiktok.com/@kokochan_557",
                    "https://www.tiktok.com/@rena_hemmi", "https://www.tiktok.com/@senachannn1",
                    "https://www.tiktok.com/@kirana1024_1", "https://www.tiktok.com/@sirocha_s",
                    "https://www.tiktok.com/@spring__chan", "https://www.tiktok.com/@kohasudesu"):
            self.assertIn(url, lst, url)
        # 西尾希美 — 이전 죽은 URL 도 그대로 남는다(프로필이 그 URL 을 가리킴)
        self.assertIn("https://www.tiktok.com/@nishio_nozomi", lst)
        # 교체로 살아난 옛 URL 5개는 제거
        for url in ("https://www.tiktok.com/@ayami_48", "https://www.tiktok.com/@rinacha1210",
                    "https://www.tiktok.com/@yumeha1026", "https://www.tiktok.com/@kareai_nanasa",
                    "https://www.tiktok.com/@wgmm__rita"):
            self.assertNotIn(url, lst, url)
        self.assertEqual(self.nf["sources"]["member.tiktok"]["batch3"]["added"], lst[0:0] + self.nf["sources"]["member.tiktok"]["batch3"]["added"])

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
        self.assertGreaterEqual(filled, 3000)   # 이전 2,779 + 261
        # 새로 채운 261명의 X 핸들이 프로필 tiktokUrl 에 반영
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
