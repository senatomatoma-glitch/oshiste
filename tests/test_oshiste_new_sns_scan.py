"""오시스테 신규 SNS 개설 감지 1차 공개 HTML 스캔 회귀 테스트 (2027-01-01).

`scripts/oshiste_new_sns_scan.py` — 정본 팀의 '미개설 칸'만 공개 공식 페이지(hub·site·YouTube·TikTok)로
한 번씩 읽어 새 공식 SNS 링크 후보를 모으는 크레딧 0 스캔.

  · 정본 필터: 비아이돌(artist/character) · 보호 플래그 · 9時間1500円 제외
  · 소스: hub 는 링크 모음 호스트만, X·Instagram 프로필은 소스로 쓰지 않는다, 금지 출처는 아예 안 읽는다
  · 링크 정규화: 예약어(share·intent·p …) 거부, 인코딩(`\\/`, %3A%2F%2F) 해제 후 추출
  · 집계: 슬롯당 후보 1개 → confirmed, 2개 이상 → conflicts(확정 안 함), 다른 팀이 쓰는 링크 → conflicts
  · 게이트: 사이클 month = (지금 + 7일)의 달, 월 25일경~ 시작, done 이면 다시 안 돈다
  · 재개: doneKeys 로 이미 본 단위는 다시 요청하지 않는다

표준 라이브러리만 쓴다. 네트워크 없음(fetch 주입). 실제 저장소 파일은 읽지 않는다(임시 폴더에 가짜 데이터).
"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_new_sns_scan as sc  # noqa: E402

JST = dt.timezone(dt.timedelta(hours=9))


def _team(name, links=None, **extra):
    t = {"name": name, "target_type": "idol", "category": "underground", "links": links or {}}
    t.update(extra)
    return t


class CanonicalAndMissingTests(unittest.TestCase):
    def test_canonical_excludes_protected_and_non_idol(self):
        self.assertTrue(sc.is_canonical(_team("A", {"x": "https://x.com/a"})))
        self.assertFalse(sc.is_canonical(_team("B", {"x": "https://x.com/b"}, target_type="artist")))
        self.assertFalse(sc.is_canonical(_team("C", {"x": "https://x.com/c"}, category="character")))
        self.assertFalse(sc.is_canonical(_team("D", {"x": "https://x.com/d"}, hidePhotosAndMemberX=True)))
        self.assertFalse(sc.is_canonical(_team("E", {"x": "https://x.com/e"}, privacyNotice=True)))
        self.assertFalse(sc.is_canonical(_team("F", {"x": "https://x.com/f"}, excludeFromRanking=True)))
        self.assertFalse(sc.is_canonical(_team("G", {"x": "https://x.com/g"}, excludeFromPromotion=True)))
        self.assertFalse(sc.is_canonical(_team("9時間1500円", {"x": "https://x.com/h"})))

    def test_missing_accepts_twitter_alias(self):
        t = _team("A", {"twitter": "https://twitter.com/a", "instagram": "https://www.instagram.com/a/"})
        self.assertEqual(sc.team_missing(t), ["youtube", "tiktok"])

    def test_build_units_types_and_skips(self):
        teams = [
            _team("hubteam", {"link": "https://lit.link/hubteam", "x": "https://x.com/hubteam"}),
            _team("siteteam", {"official": "https://site.example.jp/", "instagram": "https://www.instagram.com/siteteam/"}),
            _team("ytteam", {"youtube": "https://www.youtube.com/@ytteam", "x": "https://x.com/ytteam"}),
            _team("ttteam", {"tiktok": "https://www.tiktok.com/@ttteam", "x": "https://x.com/ttteam"}),
            _team("fullteam", {"x": "https://x.com/f", "instagram": "https://www.instagram.com/f/",
                               "youtube": "https://www.youtube.com/@f", "tiktok": "https://www.tiktok.com/@f"}),
            _team("bad", {"official": "https://idol-report.com/foo"}),
        ]
        units = sc.build_units(teams)
        by_team = {}
        for u in units:
            by_team.setdefault(u["team"], []).append(u["sourceType"])
        self.assertEqual(by_team.get("fullteam"), None)          # 미개설 칸 없음 → 대상 아님
        self.assertIn("hub", by_team["hubteam"])                 # lit.link → hub 소스
        self.assertIn("site", by_team["siteteam"])               # 공식 사이트 → site 소스
        self.assertIn("youtube", by_team["ytteam"])              # YouTube 보유 팀 → youtube 소스
        self.assertIn("tiktok", by_team["ttteam"])               # TikTok 보유 팀 → tiktok 소스
        self.assertNotIn("site", by_team.get("bad", []))         # 금지 출처는 소스로도 안 쓴다
        # X·Instagram 프로필은 소스로 쓰지 않는다
        for u in units:
            self.assertNotIn("x.com", u["url"])
            self.assertNotIn("instagram.com", u["url"])
        # 같은 팀·같은 URL 은 한 번만
        self.assertEqual(len(units), len({(u["team"], u["url"]) for u in units}))


class ExtractTests(unittest.TestCase):
    def test_canonical_link_reserved_and_valid(self):
        self.assertEqual(sc.canonical_link("x", "https://x.com/team_idol"), "https://x.com/team_idol")
        self.assertIsNone(sc.canonical_link("x", "https://x.com/intent/follow?screen_name=a"))
        self.assertIsNone(sc.canonical_link("x", "https://x.com/share"))
        self.assertEqual(sc.canonical_link("instagram", "https://www.instagram.com/team.idol_/"),
                         "https://www.instagram.com/team.idol_/")
        self.assertIsNone(sc.canonical_link("instagram", "https://www.instagram.com/p/ABC123/"))
        self.assertEqual(sc.canonical_link("youtube", "https://www.youtube.com/@teamch"),
                         "https://www.youtube.com/@teamch")
        self.assertEqual(sc.canonical_link("youtube", "https://www.youtube.com/channel/UCabcdefghijklmnopqrstuv"),
                         "https://www.youtube.com/channel/UCabcdefghijklmnopqrstuv")
        self.assertIsNone(sc.canonical_link("youtube", "https://www.youtube.com/watch?v=xxxx"))
        self.assertEqual(sc.canonical_link("tiktok", "https://www.tiktok.com/@team.tt"),
                         "https://www.tiktok.com/@team.tt")
        self.assertIsNone(sc.canonical_link("tiktok", "https://www.tiktok.com/video/123"))

    def test_extract_handles_escaped_slash_and_encoding(self):
        html = (
            '<a href="https:\\/\\/www.tiktok.com\\/@sweet_frill">tt</a>'
            '<div data-url="https%3A%2F%2Fx.com%2Fteam_x">x</div>'
            '<a href="https://www.instagram.com/team_ig/">ig</a>'
            '<img src="https://x.com/share">'
        )
        out = sc.extract_links(html, ["x", "instagram", "tiktok"])
        self.assertEqual(list(out["x"].keys()), ["https://x.com/team_x"])
        self.assertEqual(list(out["instagram"].keys()), ["https://www.instagram.com/team_ig/"])
        self.assertEqual(list(out["tiktok"].keys()), ["https://www.tiktok.com/@sweet_frill"])


class ScanOnceTests(unittest.TestCase):
    def _teams(self):
        return [
            _team("T1", {"x": "https://x.com/t1", "youtube": "https://www.youtube.com/@t1"}),   # ig·tt 미개설
            _team("T2", {"x": "https://x.com/t2", "instagram": "https://www.instagram.com/t2/"}),
            _team("T3", {"x": "https://x.com/t3", "youtube": "https://www.youtube.com/@t3"}),
        ]

    def test_single_candidate_confirmed_multiple_conflict(self):
        teams = self._teams()
        units = sc.build_units(teams)
        bodies = {
            "https://www.youtube.com/@t1": '<a href="https://www.tiktok.com/@t1_tt">tt</a>'
                                           '<a href="https://www.tiktok.com/@t1_tt">again</a>',
            "https://www.youtube.com/@t3": '<a href="https://www.instagram.com/t3_a/">a</a>'
                                           '<a href="https://www.instagram.com/t3_b/">b</a>'
                                           '<a href="https://x.com/otherteam">other</a>',
        }
        calls = []

        def fake_fetch(url, timeout=12):
            calls.append(url)
            if url in bodies:
                return {"ok": True, "status": 200, "text": bodies[url], "error": ""}
            return {"ok": True, "status": 200, "text": "", "error": ""}

        doc = sc._new_state("2027-01", dt.datetime(2027, 1, 1, 18, 0, tzinfo=JST), units)
        doc = sc.scan_once(doc, units, teams, max_seconds=60, workers=2, fetch=fake_fetch, log=lambda *a: None)
        conf = {(c["team"], c["platform"]): c for c in doc["confirmed"]}
        self.assertIn(("T1", "tiktok"), conf)
        self.assertEqual(conf[("T1", "tiktok")]["url"], "https://www.tiktok.com/@t1_tt")
        self.assertEqual(conf[("T1", "tiktok")]["sourceType"], "youtube")
        # 후보 2개 → 확정하지 않고 충돌 보류
        self.assertNotIn(("T3", "instagram"), conf)
        self.assertTrue(any(c["team"] == "T3" and c["platform"] == "instagram"
                            and c["reason"] == "multiple_candidates" for c in doc["conflicts"]))
        # 다른 팀이 이미 쓰는 x 링크는 후보로도 안 잡는다
        self.assertFalse(any(c["team"] == "T3" and c["platform"] == "x" for c in doc["conflicts"]))
        self.assertEqual(doc["status"], "done")
        self.assertEqual(doc["unitsDone"], doc["unitsTotal"])
        self.assertEqual(doc["counts"]["confirmedByPlatform"]["tiktok"], 1)
        self.assertEqual(doc["counts"]["teamMissingAfter"]["tiktok"],
                         doc["counts"]["teamMissingBefore"]["tiktok"] - 1)
        self.assertEqual(len(calls), len(units))

    def test_resume_does_not_refetch_done_units(self):
        teams = self._teams()
        units = sc.build_units(teams)
        calls = []

        def fake_fetch(url, timeout=12):
            calls.append(url)
            return {"ok": True, "status": 200, "text": "", "error": ""}

        doc = sc._new_state("2027-01", dt.datetime(2027, 1, 1, 18, 0, tzinfo=JST), units)
        doc = sc.scan_once(doc, units, teams, max_seconds=60, workers=1, limit=1, fetch=fake_fetch,
                           log=lambda *a: None)
        self.assertEqual(doc["status"], "scanning")
        done1 = len(doc["doneKeys"])
        self.assertEqual(done1, 1)
        doc = sc.scan_once(doc, units, teams, max_seconds=60, workers=1, fetch=fake_fetch,
                           log=lambda *a: None)
        self.assertEqual(doc["status"], "done")
        self.assertEqual(len(calls), len(units))
        self.assertEqual(len(set(calls)), len(units))

    def test_http_error_counted_and_unit_marked_done(self):
        teams = self._teams()
        units = sc.build_units(teams)

        def fake_fetch(url, timeout=12):
            return {"ok": False, "status": 404, "text": "", "error": "http:404"}

        doc = sc._new_state("2027-01", dt.datetime(2027, 1, 1, 18, 0, tzinfo=JST), units)
        doc = sc.scan_once(doc, units, teams, max_seconds=60, workers=2, fetch=fake_fetch,
                           log=lambda *a: None)
        self.assertEqual(doc["status"], "done")
        self.assertEqual(doc["stats"]["httpError"], len(units))
        self.assertEqual(doc["confirmed"], [])


class GateTests(unittest.TestCase):
    def _write_repo(self, tmp, teams):
        os.makedirs(os.path.join(tmp, "data", "targets"), exist_ok=True)
        with open(os.path.join(tmp, "data", "idol_team_profiles.json"), "w", encoding="utf-8") as fh:
            json.dump({"teams": teams}, fh, ensure_ascii=False)

    def test_cycle_month_rolls_on_25th(self):
        self.assertEqual(sc.cycle_month(dt.datetime(2027, 1, 1, 9, 0, tzinfo=JST)), "2027-01")
        self.assertEqual(sc.cycle_month(dt.datetime(2027, 1, 24, 23, 0, tzinfo=JST)), "2027-01")
        self.assertEqual(sc.cycle_month(dt.datetime(2027, 1, 25, 0, 30, tzinfo=JST)), "2027-02")
        self.assertEqual(sc.cycle_month(dt.datetime(2027, 2, 1, 12, 0, tzinfo=JST)), "2027-02")
        self.assertEqual(sc.cycle_month(dt.datetime(2027, 2, 25, 0, 0, tzinfo=JST)), "2027-03")

    def test_gate_closed_mid_month_then_force_runs_and_done_skips(self):
        teams = [_team("T1", {"x": "https://x.com/t1"})]
        with tempfile.TemporaryDirectory() as tmp:
            self._write_repo(tmp, teams)

            def fake_fetch(url, timeout=12):
                return {"ok": True, "status": 200, "text": "", "error": ""}

            mid = dt.datetime(2027, 1, 10, 9, 0, tzinfo=JST)
            self.assertIsNone(sc.maybe_run(base=tmp, now=mid, fetch=fake_fetch, log=lambda *a: None))
            out = sc.maybe_run(base=tmp, now=mid, force=True, fetch=fake_fetch, log=lambda *a: None)
            self.assertEqual(out["status"], "done")
            self.assertEqual(out["month"], "2027-01")
            # 같은 사이클에서 이미 done → 다시 안 돈다
            self.assertIsNone(sc.maybe_run(base=tmp, now=mid, fetch=fake_fetch, log=lambda *a: None))
            # 25일 이후 → 다음 달 사이클 새로 시작
            out2 = sc.maybe_run(base=tmp, now=dt.datetime(2027, 1, 25, 9, 0, tzinfo=JST),
                                fetch=fake_fetch, log=lambda *a: None)
            self.assertEqual(out2["month"], "2027-02")
            self.assertEqual(out2["status"], "done")


if __name__ == "__main__":
    unittest.main()
