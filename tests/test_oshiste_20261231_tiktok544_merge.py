"""2026-12-31 🎵 TikTok 1차 수집(시트 544명) 검증·병합 + 세나님 제보 5명 반영 검증.

- 시트 `TikTok 미수집` N열 URL 544행 중 보호 1(如月うづき caSTORY研究生)·죽은 링크 14(10221 실측)·단축링크 미해석 1(蒼井叶) 제외,
  이미 반영 1(ちとせよしの 306,383 유지) → 527명 + 세나님 제보 2명(篠見星奈·眠岸ぷりん) = 529명 반영.
- 弥山りょう(@mymx.com) 11,949 · 山内祐奈(@yuna.y_07, 1,604 — @yuna_hkt48 은 10221) · セ나님 제보 5명 等 statsV2 정확값.
- 팔로워: 시트 O값 361 + 지정 정확값 7 · O 공란 161명은 null(미수집) 유지.
- profile(memberProfiles[].tiktokUrl) 빈칸 497 채움 · 죽은/공식 오매칭 28 교체 · idol_teams.json 도 같이 반영.
- sns_not_found.json 재빌드(member.tiktok 121 → 96 — 교체된 죽은 URL 25개 제거), 새 TikTok URL 과 충돌 0.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _norm(u):
    return str(u or "").strip().lower().replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")


class TikTok544MergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms = _load("data/idol_member_sns.json")
        cls.byh = {m["handle"].lower(): m for m in cls.ms["members"]}
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams_doc = _load("data/idol_teams.json")
        cls.nf = _load("data/sns_not_found.json")
        cls.followers = _load("data/idol_member_followers.json")

    def _pt(self, team, name):
        for t in self.prof["teams"]:
            if t["name"] == team:
                for m in t.get("memberProfiles") or []:
                    if m.get("name") == name:
                        return m
        return None

    def _teams_pt(self, team, name):
        for t in self.teams_doc["teams"]:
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
        self.assertEqual(c["instagram"], 3068)   # 2026-12-31 IG 미수집 발굴 배치 +68 (2899 → 2957)
        self.assertEqual(c["tiktok"], 3188)   # 2026-12-31 TikTok 3차(유키 2차 추가분) 채택 104명(+104)
        self.assertEqual(c["badges"], {"X": 3579, "X+IG": 536, "X+IG+TT": 2532, "X+TT": 656})
        self.assertEqual(c["uncollected"]["tiktok"], 7303 - 3188)
        self.assertEqual(sum(c["badges"].values()), 7303)
        self.assertEqual(sum(1 for m in self.ms["members"] if m["tiktok"] is not None), 3188)
        # 모든 tiktok 값은 정수 > 0 또는 null (0 금지)
        for m in self.ms["members"]:
            self.assertTrue(m["tiktok"] is None or (isinstance(m["tiktok"], int) and m["tiktok"] > 0), m["handle"])

    def test_x_ig_tiktok_share(self):
        # X+IG 멤버(=X·IG 둘 다 실측) 중 TikTok 까지 값이 있는 비율 — 53.1% → 65.7% → 70.1% → 70.6% → 79.44% → 82.98% (TikTok 3차 104명 반영)
        ig_group = self.ms["counts"]["badges"]["X+IG"] + self.ms["counts"]["badges"]["X+IG+TT"]
        self.assertEqual(ig_group, 3068)
        self.assertEqual(self.ms["counts"]["badges"]["X+IG+TT"], 2532)
        self.assertAlmostEqual(2532 / 3067, 0.8256, places=3)
        nulls = [a for a in self.ms["members"] if a["badge"] == "X+IG" and a["tiktok"] is None]
        self.assertEqual(len(nulls), 536)

    # ---------- 지정 검증 3건 ----------
    def test_miyama_ryo_exact_11949(self):
        m = self.byh["ryo_akanec"]
        self.assertEqual(m["tiktok"], 11949)          # 시트 O 12,000(반올림) → statsV2 정확값
        self.assertEqual(m["tiktokUrl"], "https://www.tiktok.com/@mymx.com")
        self.assertEqual(m["badge"], "X+IG+TT")
        self.assertEqual(self._pt("AKANECLUB.", "弥山りょう")["tiktokUrl"], "https://www.tiktok.com/@mymx.com")

    def test_kirana_excluded_dead(self):
        m = self.byh["kirana0717"]
        self.assertIsNone(m["tiktok"])
        mp = self._pt("Qtwins", "キラナ")
        self.assertFalse((mp or {}).get("tiktokUrl"), "죽은 @kirana1024_1 (10221) 은 프로필에도 넣지 않는다")
        self.assertFalse(any("kirana1024_1" in (x.get("tiktokUrl") or "") for t in self.prof["teams"]
                             for x in (t.get("memberProfiles") or [])))

    def test_yuna_correct_account_not_dead_handle(self):
        m = self.byh["yuna_0706hkt"]
        self.assertEqual(m["tiktok"], 1604)
        self.assertEqual(m["tiktokUrl"], "https://www.tiktok.com/@yuna.y_07")
        # 죽은 @yuna_hkt48 이 TikTok URL 로는 어디에도 없다 (IG 핸들은 yuna_hkt48 이 맞음 — instagramUrl 은 유지)
        self.assertFalse(any("yuna_hkt48" in (x.get("tiktokUrl") or "") for x in self.ms["members"]))
        self.assertFalse(any("yuna_hkt48" in (x.get("tiktokUrl") or "") for t in self.prof["teams"]
                             for x in (t.get("memberProfiles") or [])))
        self.assertEqual(self._pt("HKT48", "山内 祐奈")["tiktokUrl"], "https://www.tiktok.com/@yuna.y_07")

    # ---------- 세나님 제보 5명 ----------
    def test_steering_five(self):
        exp = {
            "nekomii_o": ("かけっこ！", "ねこみ", 228581, "@nekomii_o"),
            "one_sakurako": ("Onephony", "田島櫻子", 233141, "@onephony_sakurako"),
            "haru_nonfic": ("のんふぃく！", "恋星はるか", 385027, "@haruchan__148"),
            "shinomi_seina": ("あまいものつめあわせ", "篠見星奈", 565914, "@shinomi_seina"),
            "nanimono_purin": ("NANIMONO", "眠岸ぷりん", 276113, "@purin_oi4"),
        }
        for h, (team, name, fv, handle) in exp.items():
            m = self.byh[h]
            self.assertEqual(m["tiktok"], fv, h)
            self.assertEqual(m["tiktokUrl"], "https://www.tiktok.com/" + handle, h)
            self.assertEqual(m["badge"], "X+IG+TT", h)
            self.assertEqual(self._pt(team, name)["tiktokUrl"], "https://www.tiktok.com/" + handle, h)
            self.assertEqual(self._teams_pt(team, name)["tiktokUrl"], "https://www.tiktok.com/" + handle, h)
        self.assertEqual([x["handle"] for x in self.ms["sources"]["tiktok"]["steeringAdds"]],
                         ["nekomii_o", "one_sakurako", "haru_nonfic", "shinomi_seina", "nanimono_purin"])

    # ---------- 기존 값 유지 ----------
    def test_chitose_keeps_exact_306383(self):
        m = self.byh["chitose_yoshino"]
        self.assertEqual(m["tiktok"], 306383)   # 시트 O 306,400(반올림) 으로 덮지 않는다
        self.assertEqual(m["total"], 1332298)
        self.assertEqual(self.ms["sources"]["tiktok"]["manualAdds"][0]["handle"], "chitose_yoshino")

    def test_null_followers_stay_null_not_zero(self):
        # O 공란 161명 중 batch2(2026-12-31 11:15~11:26 statsV2 실측): 128명 값 채움 · 32명 죽은 링크(10221) · 1명 gated(209002)
        m = self.byh["momoka_ito1206"]   # 伊藤百花 — null 이었으나 batch2 statsV2 200,730 으로 채워짐
        self.assertEqual(m["tiktok"], 200730)
        self.assertEqual(self._pt("AKB48", "伊藤百花")["tiktokUrl"], "https://www.tiktok.com/@ito_momoka1206")
        self.assertEqual(self._teams_pt("AKB48", "伊藤百花")["tiktokUrl"], "https://www.tiktok.com/@ito_momoka1206")
        # 죽은 링크(10221) — null 유지, member_sns 에 tiktokUrl 없음
        d = self.byh["tws_nanase"]   # 廣川奈々聖 (わーすた) @nanaseven_n
        self.assertIsNone(d["tiktok"])
        self.assertNotIn("tiktokUrl", d)
        # gated(209002, 계정 존재 확인 — 죽은 링크 아님) — null 유지
        g = self.byh["psyro_suzu"]   # 鳴音すず (PSYRO) @suzu2341
        self.assertIsNone(g["tiktok"])
        c = self.ms["counts"]
        self.assertEqual(c["uncollected"]["tiktok"], 7303 - 3188)   # 4,184 → 4,080 (TikTok 3차 104명 반영)
        self.assertEqual(self.ms["sources"]["tiktok"]["batch1"]["nullFollowers"], 161)
        b2 = self.ms["sources"]["tiktok"]["batch2"]
        self.assertEqual(b2["targets"], {"null": 161, "round": 71, "total": 232})
        self.assertEqual(b2["applied"], {"null_ok": 128, "null_not_found": 32, "null_gated": 1, "round_ok": 71, "round_not_found": 0})

    # ---------- 보호 가드 ----------
    def test_protected_minor_not_exposed(self):
        self.assertNotIn("castory_uzuki", self.byh)
        self.assertIsNone(self._pt("caSTORY研究生", "如月うづき").get("tiktokUrl"))
        for t in self.prof["teams"]:
            if t["name"] == "caSTORY研究生":
                self.assertTrue(t.get("hidePhotosAndMemberX"))
                for mp in t.get("memberProfiles") or []:
                    self.assertNotIn("tiktokUrl", mp)
        self.assertFalse(any("castory__uzuki" in json.dumps(t.get("memberProfiles") or [], ensure_ascii=False)
                             for t in self.prof["teams"] if t["name"] == "caSTORY研究生"))

    # ---------- 가드/정제 목록 ----------
    def test_excluded_lists(self):
        ex = self.ms["excluded"]
        self.assertEqual(len(ex["tt_team_official"]), 6)
        self.assertEqual(sorted({x["tiktok_handle"] for x in ex["tt_team_official"]}),
                         ["89hachique", "elevyz_jp", "nogizaka46_official", "nowstorage_", "paralulu_"])
        self.assertEqual(len(ex["tt_ratio_outlier"]), 3)
        self.assertEqual(len(ex["shared_tiktok_url"]), 2)
        self.assertEqual(sorted(x["handle"] for x in ex["tt_ratio_verified_ok"]), ["euph__kanon", "reidol_fuka"])
        # 長池風果 — 비율 이상치 가드 대상(53.9배)이지만 X 프로필 OG 바이오 링크·nickname 으로 본인 확인 → 통과
        self.assertEqual(self.byh["reidol_fuka"]["tiktok"], 124874)   # batch2 statsV2 실측(시트 O 124,900 반올림 → 정확값)
        # 月白りか·稲荷めりぃ — 기존 가드 유지(비율 이상치 · 공유 핸들)
        self.assertIsNone(self.byh["rika_laftia"]["tiktok"])
        self.assertIsNone(self.byh["mofrurock_mary_"]["tiktok"])

    # ---------- sns_not_found 충돌 0 ----------
    def test_no_conflict_with_sns_not_found(self):
        dead = {_norm(u) for u in self.nf["member"]["tiktok"]}
        for m in self.ms["members"]:
            u = m.get("tiktokUrl")
            if u:
                self.assertNotIn(_norm(u), dead, f"{m['handle']} {u}")
        self.assertEqual(self.nf["counts"]["member"]["tiktok"], 128)   # 96 + batch2 32 + 2차 신규 14 − 2차 교체 5 − 3차 교체 9
        # 교체된 죽은 URL 은 프로필에서 사라지고 목록에서도 빠졌다
        for u in ("https://www.tiktok.com/@itomomo_ka1206", "https://www.tiktok.com/@y_karen1116", "https://www.tiktok.com/@kkk_0201"):
            self.assertNotIn(u, self.nf["member"]["tiktok"])
        # 아직 죽은 URL 이 남은 프로필(미반영 11명 등)은 목록에 그대로 있다
        self.assertIn("https://www.tiktok.com/@kano_robin", self.nf["member"]["tiktok"])

    # ---------- 프로필·팀 파일 ----------
    def test_profiles_and_teams_tiktok_counts(self):
        pc = sum(1 for t in self.prof["teams"] for m in (t.get("memberProfiles") or []) if m.get("tiktokUrl"))
        tc = sum(1 for t in self.teams_doc["teams"] for m in (t.get("memberProfiles") or []) if m.get("tiktokUrl"))
        self.assertEqual(pc, 3125)   # 3,037 + 95 신규 빈칸 + 1 중복 표기 행 = 3,133 (교체 9 는 자리 그대로)
        self.assertGreaterEqual(tc, 3125)   # 3,037 + 94 신규 빈칸 + 2 중복 표기 행 = 3,133 (sync 가 다시 만들 때마다 팀 행이 변동 — 3,133±α)
        # 프로필 URL 이 죽은 흔적(@yuna_hkt48)이나 보호 팀에 새 tiktokUrl 0
        for t in self.prof["teams"]:
            for m in t.get("memberProfiles") or []:
                self.assertNotIn("yuna_hkt48", (m.get("tiktokUrl") or ""))
                self.assertNotIn("kirana1024_1", (m.get("tiktokUrl") or ""))
        # 죽은 링크 교체 예: @kkk_0201(팔로워 0, 다른 계정) → @.tsukuha
        self.assertEqual(self._pt("ARA IDOL LAB", "月詠羽ことり")["tiktokUrl"], "https://www.tiktok.com/@.tsukuha")
        self.assertEqual(self.byh["ara__kotori"]["tiktok"], 208)

    def test_batch1_metadata(self):
        b = self.ms["sources"]["tiktok"]["batch1"]
        self.assertEqual(b["sheetN"], 544)
        self.assertEqual(b["excluded"], 16)
        self.assertEqual(b["already"], 1)
        self.assertEqual(b["added"], 529)
        self.assertEqual(b["withFollowers"], 368)
        self.assertEqual(b["nullFollowers"], 161)
        self.assertRegex(b["liveChecks"], r"2026-12-31")


if __name__ == "__main__":
    unittest.main()
