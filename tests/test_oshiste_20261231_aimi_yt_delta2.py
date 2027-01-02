"""2026-12-31 22:13 아이미 YouTube delta2(ok 9팀) 검증·병합 회귀 테스트.

- 아이미 `result_아이미_yt_2026-12-31_delta2.json` 의 ok 9팀을 공개 HTML 재조회(hl=ja)로 검증한 뒤
  `data/idol_team_profiles.json` 빈 links.youtube 를 채우고 `data/idol_teams.json` 링크를 동기했다.
- 9팀 전원 X 랭킹(1,385팀) 밖 → SNS 합계 유효 YouTube 1,031 그대로 · 스냅샷 1,648→1,657항목.
- not_found 36팀은 URL 자체가 없어 아무것도 쓰지 않았다(연령 보호 팀 Pristella·奈代みずき(TNG撮影会) 포함).
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live

DELTA2 = {
    "しゆ。": ("https://www.youtube.com/@shiyumarurun", "UC9b76pk9Re-focJF7X5GtKQ", 4020),
    "はづきちーぬめるてぃーぬ": ("https://www.youtube.com/channel/UCnCC7NNIwe5UGHbj9Odibpg", "UCnCC7NNIwe5UGHbj9Odibpg", 115),
    "ツキマチ アス": ("https://www.youtube.com/@tsukimachiasu", "UC6zoP-kDA-r-G4hAfk1LnQQ", 289),
    "メルギル": ("https://www.youtube.com/@メルギル-mlgl", "UCZ9d5nf8dUBFcYN-kvh2Q9Q", 65),
    "桃崎あやか": ("https://www.youtube.com/channel/UCA8_dRUq4BZhP8fx3WX3jFg", "UCA8_dRUq4BZhP8fx3WX3jFg", 321),
    "白瀬乃愛(政田桃子)": ("https://www.youtube.com/@NoaShirase", "UCtRLssxAg_qDiakcoB-LOyA", 220),
    "石川彩楓": ("https://www.youtube.com/channel/UC4ZjXe_AUPF_e_GCA7OSzxQ", "UC4ZjXe_AUPF_e_GCA7OSzxQ", 497),
    "鹿目凛（ぺろりん先生）": ("https://www.youtube.com/channel/UC7S0hgqh_7uZadf_shmOruQ", "UC7S0hgqh_7uZadf_shmOruQ", 39900),
    "＋tic color": ("https://www.youtube.com/@プラカラ公式ちゃんねる", "UCpmo84IgLe_12N52U0pIV_g", 140),
}
# 9팀 중 8팀은 idol_teams.json 정본 이름과 같고, '＋tic color' 는 별칭 행 '+ticcolor' 로 존재한다.
TEAMS_ROW = {
    "＋tic color": "+ticcolor",
}
PROTECTED_OR_NOT_FOUND = ("Pristella", "奈代みずき(TNG撮影会)", "AYAKA", "CHEERFUL", "メトロポリス")


class AimiYoutubeDelta2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))["teams"]
        cls.teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))["teams"]
        cls.report = json.loads((ROOT / "data" / "sns_totals_report.json").read_text(encoding="utf-8"))
        cls.totals = json.loads((ROOT / "data" / "idol_sns_totals.json").read_text(encoding="utf-8"))
        cls.pby = {p["name"]: p for p in cls.profiles}
        cls.tby = {}
        for t in cls.teams:
            cls.tby.setdefault(t["name"], t)
        cls.aimi_targets = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()

    def test_profiles_have_verified_youtube(self):
        for name, (url, _cid, _subs) in DELTA2.items():
            p = self.pby.get(name)
            self.assertIsNotNone(p, name)
            self.assertEqual((p.get("links") or {}).get("youtube"), url, name)

    def test_no_search_wrapped_url_anywhere(self):
        for name, (url, _cid, _subs) in DELTA2.items():
            self.assertTrue(url.startswith("https://www.youtube.com/"), url)
            self.assertNotIn("google.com/search", url)
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        self.assertNotIn("google.com/search?q=", text)
        self.assertNotIn("idol-report.com", text)

    def test_idol_teams_links_synced(self):
        for name, (url, _cid, _subs) in DELTA2.items():
            row = self.tby.get(TEAMS_ROW.get(name, name))
            self.assertIsNotNone(row, name)
            self.assertEqual((row.get("links") or {}).get("youtube"), url, name)

    def test_batch_report_counts(self):
        yt = self.report["youtube"]
        aimi = yt["aimi"]
        self.assertEqual(aimi["batches"][-2]["batch"], "aimi_yt_delta2")
        self.assertEqual(aimi["batches"][-2]["file"], "result_aimi_yt_delta2_2026-12-31.json")
        self.assertEqual(aimi["batches"][-2]["rows"], 9)
        self.assertEqual(aimi["batches"][-2]["collectedAt"], "2026-12-31T22:13:50+09:00")
        self.assertEqual(aimi["batches"][-2]["counts"], {"accepted_ok": 9})
        self.assertEqual(aimi["rows"], 615)
        self.assertEqual(aimi["meta"]["file"], "result_aimi_yt_2027-01-02.json")
        self.assertEqual(yt["total_items"], 1695)  # 2027-01-03 숨은 대어 배치 YT 신규 1팀(上枝恵美加 10,900) 편입으로 1694→1695
        self.assertEqual(yt["excluded_counts"]["not_in_ranking"], 370)  # 2027-01-03 숨은 대어 배치 19팀 랭킹 편입(YT 12팀 포함)으로 381→370
        live.assert_sns_totals_invariants(self)

    def test_targets_queue_dropped_nine(self):
        teams = {ln.split(",", 1)[0] for ln in self.aimi_targets[1:] if ln.strip()}
        # 2027-01-01 오사카 빈 프로필 50팀 보강: YouTube 링크 없는 신규 프로필 3팀(にょロボてぃくす·藤本あん·ちぇりーぱれっと) 추가 → 817→820행
        live.assert_targets_summary_invariants(self)
        for name in DELTA2:
            self.assertNotIn(name, teams, name)

    def test_not_found_and_protected_untouched(self):
        report_teams = {e["team"] for e in self.report["youtube"]["excluded"] if e["reason"] == "not_in_ranking"}
        for name in PROTECTED_OR_NOT_FOUND:
            p = self.pby.get(name)
            if p is not None:
                self.assertIsNone((p.get("links") or {}).get("youtube"), name)
        # not_found 36팀 중 대표 — 프로필 links.youtube 없음(미반영) · 랭킹 밖이면 excluded not_in_ranking 에 남는다
        self.assertIsNone((self.pby["AYAKA"].get("links") or {}).get("youtube"))
        if "AYAKA" in self.tby:
            self.assertIsNone((self.tby["AYAKA"].get("links") or {}).get("youtube"))
        # 채택 9팀 — X 랭킹 밖 솔로는 2027-01-01 솔로 SNS 복구로 x: null 포함되거나,
        #   X 랭킹 팀은 그대로 포함되므로 not_in_ranking 제외 목록에는 남지 않는다(가드 로 제외된 팀만 예외).
        total_rows = {t["name"]: t for t in self.totals["teams"]}
        for name in DELTA2:
            if name in total_rows:
                self.assertNotIn(name, report_teams, name)
                self.assertIsNotNone(total_rows[name]["youtube"], name)
            else:
                self.assertIn(name, report_teams, name)


if __name__ == "__main__":
    unittest.main()
