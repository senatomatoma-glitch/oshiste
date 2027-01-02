"""2026-12-31 🎵 TikTok null 161 + 시트 O 반올림 71 — 무료 statsV2 실측 반영 + tiktokUrl 추적 쿼리 정규화(#119718) 검증.

- null 161: statsV2 정확값 128명 채움 · 죽은 링크 32명(10221) · gated 1명(209002, null 유지)
- 반올림 71: 전원 statsV2 정확값 교체 (시트 O 100단위 표시값 → 정확값)
- tiktok 2,392 → 2,520 · X+IG+TT 1,905 → 2,033 · X+IG 994 → 866 (65.71% → 70.13%)
- memberProfiles[].tiktokUrl 추적 쿼리(?is_from_webapp / ?_t&_r / ?lang / #) 32명 제거 — 팔로워·status 무변경
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class TikTokStatsV2Batch2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms = _load("data/idol_member_sns.json")
        cls.byh = {m["handle"].lower(): m for m in cls.ms["members"]}
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.nf = _load("data/sns_not_found.json")
        cls.rep = _load("data/member_sns_totals_report.json")

    def test_counts_and_report(self):
        c = self.ms["counts"]
        self.assertEqual(c["tiktok"], 3188)   # 2026-12-31 TikTok 3차(유키 2차 추가분) 채택 104명 반영(+104)
        # 2026-12-31 IG 미수집 발굴 배치(+68) 반영 후 배지 (TikTok 3차 104명 반영)
        self.assertEqual(c["badges"], {"X": 3579, "X+IG": 536, "X+IG+TT": 2532, "X+TT": 656})
        self.assertEqual(c["uncollected"]["tiktok"], 7303 - 3188)
        self.assertTrue(self.rep["allPass"])
        self.assertEqual(self.rep["counts"], c)
        self.assertEqual(self.rep["sha256"], __import__("hashlib").sha256((ROOT / "data/idol_member_sns.json").read_bytes()).hexdigest())

    def test_batch2_meta(self):
        b2 = self.ms["sources"]["tiktok"]["batch2"]
        self.assertEqual(b2["targets"], {"null": 161, "round": 71, "total": 232})
        self.assertEqual(b2["applied"], {"null_ok": 128, "null_not_found": 32, "null_gated": 1, "round_ok": 71, "round_not_found": 0})

    def test_rounding_replaced_with_exact_statsv2(self):
        # 시트 O 100단위 반올림 → statsV2 정확값 (2026-12-31 11:15~11:26 JST 실측)
        exp = {
            "kotomi_ct0525": (461495, "https://www.tiktok.com/@kotomi_5chan"),        # 461,500 → 461,495
            "momonamatsumoto": (392989, "https://www.tiktok.com/@momona.1012"),       # 393,000 → 392,989
            "oshida_mitsuki": (85574, "https://www.tiktok.com/@nearlyequal_joy_mitsuki"),  # 85,600 → 85,574
            "kawaguchi_natsu": (39248, "https://www.tiktok.com/@notequal_me_natsune"),     # 39,200 → 39,248
        }
        for h, (fv, url) in exp.items():
            self.assertEqual(self.byh[h]["tiktok"], fv, h)
            self.assertEqual(self.byh[h]["tiktokUrl"], url, h)
            self.assertEqual(self.byh[h]["badge"], "X+IG+TT", h)

    def test_null_filled_examples(self):
        # null 이었던 멤버 statsV2 채움
        self.assertEqual(self.byh["haruka_cs0129"]["tiktok"], 361830)   # 桜庭遥花 @sakuraba_haruka
        self.assertEqual(self.byh["momoka_ito1206"]["tiktok"], 200730)  # 伊藤百花 @ito_momoka1206

    def test_dead_links_and_gated(self):
        # 10221 죽은 링크 → null 유지 + sns_not_found 등재
        self.assertIsNone(self.byh["tws_nanase"]["tiktok"])
        self.assertIn("https://www.tiktok.com/@nanaseven_n", self.nf["member"]["tiktok"])
        # 209002 gated(계정 존재 확인, 죽은 링크 아님) → null 유지, sns_not_found 미등재
        self.assertIsNone(self.byh["psyro_suzu"]["tiktok"])
        self.assertNotIn("https://www.tiktok.com/@suzu2341", self.nf["member"]["tiktok"])
        self.assertEqual(self.nf["counts"]["member"]["tiktok"], 128)   # 137 − 3차 교체 9

    def test_tiktok_url_tracking_query_stripped(self):
        # #119718 — 모든 tiktokUrl 에 추적 쿼리·fragment 없음
        pat = re.compile(r"[?#]")
        for m in self.ms["members"]:
            u = m.get("tiktokUrl") or ""
            self.assertIsNone(pat.search(u), m["handle"] + " " + u)
        for t in self.prof["teams"]:
            for mp in t.get("memberProfiles") or []:
                u = mp.get("tiktokUrl") or ""
                self.assertIsNone(pat.search(u), t.get("name") + " " + str(mp.get("name")) + " " + u)
        for t in self.teams["teams"]:
            for mp in t.get("memberProfiles") or []:
                u = mp.get("tiktokUrl") or ""
                self.assertIsNone(pat.search(u), t.get("name") + " " + str(mp.get("name")) + " " + u)
        # 대표 예: 山内瑞葵(AKB48) ?is_from_webapp=1&sender_device=pc 제거
        mp = next(m for t in self.prof["teams"] if t["name"] == "AKB48"
                  for m in (t.get("memberProfiles") or []) if m.get("name") == "山内瑞葵")
        self.assertEqual(mp["tiktokUrl"], "https://www.tiktok.com/@zukky_48")
        self.assertEqual(self.byh["mizukiyamauchi"]["tiktokUrl"], "https://www.tiktok.com/@zukky_48")
        self.assertEqual(self.byh["mizukiyamauchi"]["tiktok"], 56243)   # 같은 계정 · 팔로워 무변경
        self.assertEqual(self.ms["sources"]["tiktok"]["urlNormalized"]["count"], 32)


if __name__ == "__main__":
    unittest.main()
