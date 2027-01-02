"""자동 갱신 라이브 데이터 전수 불변식 테스트 (고정값 스냅샷 대신 정합성 검증).

2027-01-01 `Oshiste Sheet Sync` 장애(#527 팀수 고정값 · #544 팔로워 합계 고정값 · #558 Pillow 누락)의
재발 방지 P1 — 시트 싱크·자동 수집으로 숫자가 바뀌어도 깨지지 않도록, 라이브 데이터의
'합계 일치 · 분모 == 구성 합 · 음수 없음 · 스키마 · 중복 없음 · 정렬' 불변식을 한곳에서 검사한다.

개별 병합 테스트들도 각자의 회귀 가드(보호 대상 Cocotte そら #js6 · 금지 출처 · 버그 픽스 로직)는
그대로 두고, 시점 고정 집계 숫자만 이 헬퍼(tests/_live_invariants.py) 호출로 바꿨다.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
try:
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live


class LiveDataInvariantTests(unittest.TestCase):
    def test_idol_teams_invariants(self):
        live.assert_teams_invariants(self)

    def test_member_followers_invariants(self):
        live.assert_member_followers_invariants(self)

    def test_member_sns_invariants(self):
        live.assert_member_sns_invariants(self, report=live.member_sns_report())

    def test_sns_totals_invariants(self):
        live.assert_sns_totals_invariants(self, followers=live.followers_doc())

    def test_sns_totals_report_invariants(self):
        live.assert_sns_totals_report_invariants(self)

    def test_missing_profiles_invariants(self):
        live.assert_missing_profiles_invariants(self)

    def test_targets_summary_invariants(self):
        live.assert_targets_summary_invariants(self)

    def test_sns_status_summary_invariants(self):
        live.assert_sns_status_summary_invariants(self)

    def test_protected_cocotte_guard_intact(self):
        # 진짜 회귀 가드 — 보호 대상(Cocotte そら #js6, 핸들 sora201407)이 자동 병합으로 뚫리지 않았는지
        mf = live.followers_doc()
        self.assertNotIn("sora201407", {m["handle"] for m in mf["members"]})
        cocotte = next(t for t in mf["teams"] if t["name"] == "Cocotte")
        self.assertTrue(cocotte["partial"])
        self.assertNotIn("sora201407", cocotte.get("memberHandles", []))
        ms = live.member_sns_doc()
        self.assertNotIn("sora201407", {m["handle"] for m in ms["members"]})
        for rec in (live.profiles_doc(), live.teams_doc()):
            t = next(x for x in rec["teams"] if x.get("name") == "Cocotte")
            sora = next(m for m in t["memberProfiles"] if m["name"] == "そら")
            self.assertIs(sora.get("excludeFromRanking"), True)
            for k in ("photo", "xUrl", "instagramUrl", "tiktokUrl"):
                self.assertNotIn(k, sora, k)

    def test_no_forbidden_sources_in_live_docs(self):
        # 금지 출처 가드 — 자동 수집 문서에 금지 출처 표기가 섞이지 않았다
        for rel in ("data/idol_sns_totals.json", "data/idol_member_sns.json", "data/idol_member_followers.json"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for bad in ("idol-report.", "liveidol."):
                self.assertNotIn(bad, text, f"{rel} 에 금지 출처 {bad}")


if __name__ == "__main__":
    unittest.main()
