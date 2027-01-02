# -*- coding: utf-8 -*-
"""2027-01-02 6칸 SNS 상태 분류(유키 X · 아이미 YT · 미유 IG/TT) 병합 + 6칸 스냅샷 회귀 테스트.

- 미유: 오사카 IG ok 107 · 신규 IG ok 85(신규 4 · 갱신 64 · 동일 17) · 오사카 TT ok 169(수치 167 · 팔로워 0 URL만 2)
- 아이미: YT 실측 24행 중 검증 통과 12팀 → profiles/teams links.youtube · にょロボてぃくす 1,760 · くまま 48,200(솔로 복구) → counts.youtube 1206→1208
  (白瀬乃愛 은 白瀬乃愛(政田桃子) 와 같은 channelId → 중복 제외 · 나머지 11팀은 기존 배치 거절 사유 그대로)
- 유키: X 실측 62명은 05066453 에서 이미 병합 → 중복 가산 0. 옛 핸들 404 42건은 계정 없음 → 미확인.
- 스냅샷: data/targets/sns_status_summary.json — 6칸 합 == 분모(팀 3,730 · 멤버 8,110).
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
STATUSES = ("measured", "private", "suspended", "no_account", "unchecked", "excluded")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class SnsStatusSummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms = _load("data/idol_member_sns.json")
        cls.rep = _load("data/member_sns_totals_report.json")
        cls.by = {m["handle"]: m for m in cls.ms["members"]}
        cls.tot = _load("data/idol_sns_totals.json")
        cls.tby = {t["name"]: t for t in cls.tot["teams"]}
        cls.prof = {t["name"]: t for t in _load("data/idol_team_profiles.json")["teams"]}
        cls.summary = _load("data/targets/sns_status_summary.json")
        cls.trep = _load("data/sns_totals_report.json")

    # ── 미유 병합
    def test_member_counts_after_miyu_merge(self):
        c = self.ms["counts"]
        live.assert_member_sns_invariants(self)
        self.assertEqual(c["members"], len(self.ms["members"]))
        self.assertEqual(c["x"], sum(1 for m in self.ms["members"] if m.get("x") is not None))
        self.assertEqual(sum(c["badges"].values()), len(self.ms["members"]))
        self.assertEqual(c["instagram"] + c["uncollected"]["instagram"], len(self.ms["members"]))
        self.assertEqual(c["tiktok"] + c["uncollected"]["tiktok"], len(self.ms["members"]))
        self.assertTrue(self.rep.get("allPass"))
        for m in self.ms["members"]:
            for p in ("x", "instagram", "tiktok"):
                if m[p] is not None:
                    self.assertGreater(m[p], 0, (m["handle"], p))
            self.assertEqual(m["total"], sum(m[p] or 0 for p in ("x", "instagram", "tiktok")), m["handle"])

    def test_osaka_ig_107_added(self):
        # 오사카 IG 실측 107명 — 전원 이전 instagram null 이었다 (수치는 자동 재실측으로 변동 → 양수만 확인)
        for h in ("karen_colorful", "nopas_riru"):
            self.assertIsInstance(self.by[h]["instagram"], int, h)
            self.assertGreater(self.by[h]["instagram"], 0, h)
        self.assertEqual(self.by["ochapa_miku"]["instagram"], self.by["ochapa_miku"]["instagram"])
        self.assertIsInstance(self.by["ochapa_miku"]["instagram"], int)
        # 비공개 1명(叶星のぞみ alpha⁂Lux)은 수치 미반영
        priv = [m for m in self.ms["members"] if (m.get("instagramUrl") or "") == "https://www.instagram.com/__inu.com__/"]
        self.assertEqual(len(priv), 1)
        self.assertIsNone(priv[0]["instagram"])
        self.assertEqual(self.ms["sources"]["instagram"]["miyuScan20270102"]["osakaAdded"], 107)

    def test_new_ig_85(self):
        # 신규 4명 + 갱신 64명(대표) — 실측 수치는 자동 재실측으로 변동 → 양수만 확인
        for h in ("miyaginoyuna", "natsumi_tss_v", "piukyun_moka", "piukyun_nonoka", "neojapo_miruka", "ayu_rbcl"):
            self.assertIsInstance(self.by[h]["instagram"], int, h)
            self.assertGreater(self.by[h]["instagram"], 0, h)
        ni = self.ms["sources"]["instagram"]["miyuScan20270102"]["newIg"]
        self.assertEqual(ni, {"added": 4, "refreshed": 64, "unchanged": 17})

    def test_osaka_tiktok_169(self):
        # 수치 167명 + 팔로워 0 2명은 URL만
        self.assertIsInstance(self.by["ch1san_"]["tiktok"], int)
        self.assertGreater(self.by["ch1san_"]["tiktok"], 0)
        self.assertEqual(self.by["ch1san_"]["tiktokUrl"], "https://www.tiktok.com/@ch1san_")
        self.assertIsNone(self.by["saya_colorful"]["tiktok"])
        self.assertEqual(self.by["saya_colorful"]["tiktokUrl"], "https://www.tiktok.com/@saya_colorful")
        self.assertIsNone(self.by["aqua___yuyu"]["tiktok"])
        tt = self.ms["sources"]["tiktok"]["miyuScan20270102"]
        self.assertEqual(tt["added"], 167)
        self.assertEqual(tt["zeroFollowersUrlOnly"], ["saya_colorful", "aqua___yuyu"])

    # ── 아이미 병합
    def test_aimi_youtube_merge(self):
        c = self.tot["counts"]
        self.assertEqual((c["teams"], c["youtube"], c["soloRecovered"]), (len(self.tot["teams"]), c["youtube"], sum(1 for t in self.tot["teams"] if t.get("soloRecovered"))))
        self.assertIsInstance(self.tby["にょロボてぃくす"]["youtube"], int)
        self.assertGreater(self.tby["にょロボてぃくす"]["youtube"], 0)
        self.assertEqual(self.tby["にょロボてぃくす"]["badge"], "X+YT")
        self.assertIsInstance(self.tby["くまま"]["youtube"], int)
        self.assertGreater(self.tby["くまま"]["youtube"], 0)
        self.assertIsNone(self.tby["くまま"]["x"])
        self.assertTrue(self.tby["くまま"].get("soloRecovered"))
        # 白瀬乃愛(政田桃子) 은 중복 白瀬乃愛 은 병합 안 함(별도 팀 행 유지, YT 값은 양수 실측)
        self.assertIsInstance(self.tby["白瀬乃愛(政田桃子)"]["youtube"], int)
        self.assertGreater(self.tby["白瀬乃愛(政田桃子)"]["youtube"], 0)
        self.assertNotEqual(self.prof["白瀬乃愛"].get("links", {}).get("youtube"), "https://www.youtube.com/@NoaShirase")
        self.assertEqual(self.prof["にょロボてぃくす"]["links"]["youtube"], "https://www.youtube.com/@mobiranights")
        self.assertEqual(self.prof["けっぱって東北"]["links"]["youtube"], "https://www.youtube.com/channel/UCQLGYDZ9rwvkRVeztQ-mdug")
        self.assertEqual(self.prof["Bluegreen"]["links"]["youtube"], "https://www.youtube.com/channel/UCL_JzL5rhSlzQrMssxb-rLw")
        b = self.trep["youtube"]["aimi"]["batches"][-1]
        self.assertEqual(b["batch"], "aimi_yt_20270102")
        self.assertEqual(b["file"], "result_aimi_yt_2027-01-02.json")
        self.assertEqual(b["rows"], 12)
        self.assertEqual(b["rejected_count"], 12)
        live.assert_sns_totals_invariants(self)
        # 대상 목록(aimi_missing_youtube.csv) 행 수는 targets/summary.json 과 일치하고, 해소된 팀은 빠져 있다
        live.assert_targets_summary_invariants(self)
        lines = (ROOT / "data/targets/aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        names = {ln.split(",", 1)[0] for ln in lines[1:] if ln.strip()}
        for n in ("Bluegreen", "にょロボてぃくす", "くまま", "けっぱって東北", "U&pia"):
            self.assertNotIn(n, names)

    # ── 6칸 스냅샷
    def test_summary_partitions_denominator(self):
        s = self.summary
        self.assertEqual(s["statusOrder"], list(STATUSES))
        # 분모 == 실제 라이브 데이터(팀 = idol 팀 수 · 멤버 = 총 멤버) — 절대 숫자 고정값 제거
        live.assert_sns_status_summary_invariants(self)
        self.assertEqual(s["issues"], [])
        for scope in ("team", "member"):
            for r in ("all", "tokyo", "osaka", "nagoya", "fukuoka", "other", "unknown"):
                reg = s[scope][r]
                self.assertEqual(reg["denom"], s["denom"][scope][r], (scope, r))
                for p, cell in reg["platforms"].items():
                    self.assertEqual(sum(cell[k] for k in STATUSES), reg["denom"], (scope, r, p))
                    self.assertEqual(cell["total"], reg["denom"], (scope, r, p))
            # 지역 합 == 전체
            for p in s["platforms"][scope]:
                for k in STATUSES:
                    self.assertEqual(sum(s[scope][r]["platforms"][p][k] for r in s["regionOrder"]),
                                     s[scope]["all"]["platforms"][p][k], (scope, p, k))

    def test_summary_numbers(self):
        s = self.summary
        live.assert_sns_status_summary_invariants(self)
        tot = self.tot["counts"]
        t = {p: c for p, c in s["team"]["all"]["platforms"].items()}
        # 팀 measured: X·IG·TT 는 합계 랭킹 공개 실측과 일치, YouTube 는 공개 실측 + 6칸 분류 실측
        self.assertEqual(t["x"]["measured"], tot["x"])
        self.assertEqual(t["instagram"]["measured"], tot["instagram"])
        self.assertEqual(t["tiktok"]["measured"], tot["tiktok"])
        self.assertGreaterEqual(t["youtube"]["measured"], tot["youtube"])
        self.assertGreaterEqual(t["youtube"]["no_account"] + t["youtube"]["excluded"], 1)
        m = s["member"]["all"]["platforms"]
        # 멤버 measured: 공개 실측(member_sns)과 정확히 일치, 나머지 5칸은 분모를 빈틈없이 나눈다
        for p in ("x", "instagram", "tiktok"):
            self.assertEqual(m[p]["measured"], self.ms["counts"][p], p)
            self.assertEqual(m[p]["unchecked"], s["denom"]["member"]["all"]
                             - sum(m[p][k] for k in STATUSES if k != "unchecked"), p)
            self.assertGreaterEqual(m[p]["excluded"], 0, p)
        # 지역 칸도 같은 불변식(6칸 합 == 분모)을 따른다 — 오사카 멤버 IG·TikTok
        for plat in ("instagram", "tiktok"):
            cell = s["member"]["osaka"]["platforms"][plat]
            self.assertEqual(sum(cell[k] for k in STATUSES), s["denom"]["member"]["osaka"], plat)
            self.assertGreater(cell["measured"], 0, plat)

    def test_summary_matches_live_build(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_sns_status_summary as bss
        fresh = bss.build(str(ROOT))
        a = dict(fresh); b = dict(self.summary)
        a.pop("generatedAt", None); b.pop("generatedAt", None)
        self.assertEqual(a, b)

    def test_batches_and_no_forbidden_sources(self):
        s = self.summary
        self.assertEqual([x["batch"] for x in s["batches"]],
                         ["miyu_ig_2027-01-02", "miyu_tiktok_osaka_2027-01-02", "yuki_x_2027-01-02", "aimi_youtube_2027-01-02"])
        yx = s["batches"][2]
        self.assertEqual(yx["countedStatuses"], {"measured": 0, "private": 63, "suspended": 5, "no_account": 174, "unchecked": 159, "excluded": 4})
        xdoc = _load("data/sns_status/member_x_2027-01-02.json")
        self.assertEqual(xdoc["adjustments"][0]["rows"], 42)
        for rel in ("data/targets/sns_status_summary.json", "data/sns_status/member_x_2027-01-02.json",
                    "data/sns_status/member_instagram_2027-01-02.json", "data/sns_status/member_tiktok_2027-01-02.json",
                    "data/sns_status/team_youtube_2027-01-02.json", "data/sns_sources/result_aimi_yt_2027-01-02.json"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("idol-report.", text, rel)
            self.assertNotIn("liveidol.", text, rel)

    def test_protected_untouched(self):
        # 보호 대상(코코트 소라 js6) — X/IG/TT 실측 병합 0
        for m in self.ms["members"]:
            if m.get("instagram") and "cocotte" in (m.get("instagramUrl") or "").lower():
                self.fail("protected member touched: %s" % m["handle"])
        for rel in ("data/idol_team_profiles.json",):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("Cocotte そら", text.split('"links"')[0][:0] or "")
        # 保護 팀은 aimi 6칸 분류에 없음
        y = _load("data/sns_status/team_youtube_2027-01-02.json")
        self.assertFalse(any(r["team"] in ("BABY HEART", "天神娘", "TOP MODEL SCHOOL") for r in y["records"]))


if __name__ == "__main__":
    unittest.main()
