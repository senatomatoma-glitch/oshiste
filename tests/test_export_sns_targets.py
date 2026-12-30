"""오시스테 SNS 대상 목록 0크레딧 자동 갱신(scripts/export_sns_targets.py) 단위·계약 테스트.

검증:
- 정본 필터: aliasOf · artist/character · 초등학생 보호(privacyNotice / hidePhotosAndMemberX)
  · excludeFromRanking · 9時間1500円 제외
- 대상 CSV 컬럼·내용(IG 보유 / YT 미보유 / TikTok 보유) 과 team 오름차순 정렬
- 결정론: 입력 순서가 달라도 출력 동일, 두 번 돌리면 git diff 0(바뀐 파일 없음)
- summary.json: 정본 수·보유/미보유 수·profilesSha256 이 프로필 원문과 일치
- 저장소 실데이터: 보호·제외 팀이 어떤 CSV 에도 없고, 헤더·정렬·요약 행 수가 맞는다
표준 라이브러리만 쓴다(네트워크 없음).
"""
import contextlib
import csv
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import export_sns_targets as ex  # noqa: E402

PROFILES = ROOT / "data" / "idol_team_profiles.json"
TARGETS = ROOT / "data" / "targets"


def _team(name, **extra):
    return {"name": name, **extra}


def _sample_teams():
    """필터·정렬을 확인할 합성 팀 목록(의도적으로 뒤섞인 순서)."""
    return [
        _team("Zeta Idol", category="underground", target_type="idol",
              links={"instagram": "https://www.instagram.com/zeta/", "tiktok": "https://www.tiktok.com/@zeta",
                     "x": "https://x.com/zeta"}),
        _team("Alpha Idol", category="major", target_type="idol",
              links={"instagram": "https://www.instagram.com/alpha/", "official": "https://alpha.example/"}),
        _team("Mid Idol", category=None,
              links={"site": "https://mid.example/", "twitter": "https://x.com/mid_tw",
                     "tiktok": "https://www.tiktok.com/@mid"}),
        _team("Link Only", category="underground",
              links={"link": "https://lit.link/linkonly", "youtube": "https://www.youtube.com/@linkonly"}),
        _team("Alias Twin", aliasOf="Alpha Idol", category="major",
              links={"instagram": "https://www.instagram.com/alias/", "tiktok": "https://www.tiktok.com/@alias"}),
        _team("Artist Person", target_type="artist", category="artist",
              links={"instagram": "https://www.instagram.com/artist/"}),
        _team("Character Guy", target_type="character",
              links={"youtube": "https://www.youtube.com/@character"}),
        _team("Category Artist", category="artist",
              links={"instagram": "https://www.instagram.com/catart/"}),
        _team("Protected Minor", category="underground", hidePhotosAndMemberX=True,
              links={"instagram": "https://www.instagram.com/minor/", "tiktok": "https://www.tiktok.com/@minor"}),
        _team("Privacy Notice Team", category="major", privacyNotice={"ja": "x", "ko": "y"},
              links={"x": "https://x.com/privacy_team"}),
        _team("Rank Excluded", category="major", excludeFromRanking=True,
              links={"instagram": "https://www.instagram.com/rankx/", "x": "https://x.com/rankx"}),
        _team("9時間1500円", category="underground",
              links={"instagram": "https://www.instagram.com/9hours/"}),
    ]


class FilterAndColumnsTest(unittest.TestCase):
    def setUp(self):
        self.built = ex.build_targets(_sample_teams())
        self.rows = self.built["rows"]

    def test_canonical_filter_excludes_every_guard(self):
        excluded = self.built["excluded"]
        self.assertEqual(excluded["alias"], 1)
        self.assertEqual(excluded["nonIdol"], 3)  # artist target_type · character · category artist
        self.assertEqual(excluded["minorProtected"], 2)  # hidePhotosAndMemberX + privacyNotice
        self.assertEqual(excluded["excludeFromRanking"], 1)
        self.assertEqual(excluded["excludedTeamName"], 1)
        self.assertEqual(self.built["canonicalTeams"], 4)

        names = {r["team"] for f in self.rows.values() for r in f}
        for bad in ("Alias Twin", "Artist Person", "Character Guy", "Category Artist",
                    "Protected Minor", "Privacy Notice Team", "Rank Excluded", "9時間1500円"):
            self.assertNotIn(bad, names)

    def test_miyu_instagram_targets(self):
        rows = self.rows[ex.MIYU_FILE]
        self.assertEqual([r["team"] for r in rows], ["Alpha Idol", "Zeta Idol"])
        self.assertEqual(rows[0], {"team": "Alpha Idol", "category": "major",
                                   "instagram_url": "https://www.instagram.com/alpha/", "x_url": ""})
        self.assertEqual(rows[1]["x_url"], "https://x.com/zeta")

    def test_aimi_missing_youtube(self):
        rows = self.rows[ex.AIMI_FILE]
        # YouTube 보유 팀(Link Only)은 빠지고, 빈칸·공백도 미보유로 잡힌다.
        self.assertEqual([r["team"] for r in rows], ["Alpha Idol", "Mid Idol", "Zeta Idol"])
        mid = rows[1]
        self.assertEqual(mid["category"], "")  # 프로필 category 원문(없으면 빈칸)
        self.assertEqual(mid["x_url"], "https://x.com/mid_tw")  # twitter 폴백
        self.assertEqual(mid["site_url"], "https://mid.example/")  # official 없으면 site
        self.assertEqual(mid["ig_url"], "")
        self.assertEqual(rows[0]["site_url"], "https://alpha.example/")  # official 우선

    def test_site_url_falls_back_to_link_hub(self):
        teams = [_team("Hub Team", links={"link": "https://lit.link/hubteam", "youtube": "  "})]
        built = ex.build_targets(teams)
        rows = built["rows"][ex.AIMI_FILE]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["site_url"], "https://lit.link/hubteam")

    def test_tiktok_targets(self):
        rows = self.rows[ex.TIKTOK_FILE]
        self.assertEqual([r["team"] for r in rows], ["Mid Idol", "Zeta Idol"])
        self.assertEqual(rows[0]["tiktok_url"], "https://www.tiktok.com/@mid")
        self.assertEqual(rows[1]["x_url"], "https://x.com/zeta")

    def test_links_coverage_counts(self):
        links = self.built["links"]
        self.assertEqual(links["instagram"], {"have": 2, "missing": 2})
        self.assertEqual(links["youtube"], {"have": 1, "missing": 3})
        self.assertEqual(links["tiktok"], {"have": 2, "missing": 2})


class DeterminismTest(unittest.TestCase):
    def test_order_independent_and_byte_identical_on_rerun(self):
        teams = _sample_teams()
        doc_a = json.dumps({"version": 1, "teams": teams}, ensure_ascii=False).encode("utf-8")
        doc_b = json.dumps({"version": 1, "teams": list(reversed(teams))}, ensure_ascii=False).encode("utf-8")

        files_a, summary_a = ex.generate(doc_a)
        files_b, _ = ex.generate(doc_b)
        # 프로필 해시만 다르고 CSV 3종은 입력 순서와 무관하게 바이트 동일.
        for fname in (ex.MIYU_FILE, ex.AIMI_FILE, ex.TIKTOK_FILE):
            self.assertEqual(files_a[fname], files_b[fname], fname)
        self.assertEqual(summary_a["profilesSha256"], hashlib.sha256(doc_a).hexdigest())

        with tempfile.TemporaryDirectory() as tmp:
            changed_first = ex.write_outputs(tmp, files_a)
            self.assertEqual(sorted(changed_first), sorted(files_a))
            before = {n: os.stat(os.path.join(tmp, n)).st_mtime_ns for n in files_a}
            changed_second = ex.write_outputs(tmp, files_a)
            self.assertEqual(changed_second, [])
            after = {n: os.stat(os.path.join(tmp, n)).st_mtime_ns for n in files_a}
            self.assertEqual(before, after)  # 같은 내용이면 다시 쓰지 않는다

    def test_summary_matches_csv_and_has_required_keys(self):
        doc = json.dumps({"version": 1, "teams": _sample_teams()}, ensure_ascii=False).encode("utf-8")
        files, summary = ex.generate(doc)
        s = json.loads(files[ex.SUMMARY_FILE])
        self.assertEqual(s, summary)
        self.assertEqual(s["profilesSha256"], hashlib.sha256(doc).hexdigest())
        self.assertEqual(s["canonicalTeams"], 4)
        self.assertEqual(s["links"]["instagram"], {"have": 2, "missing": 2})
        self.assertEqual(s["targets"]["miyu_instagram_targets"]["rows"], 2)
        self.assertEqual(s["targets"]["aimi_missing_youtube"]["rows"], 3)
        self.assertEqual(s["targets"]["tiktok_targets"]["rows"], 2)
        for key in ("miyu_instagram_targets", "aimi_missing_youtube", "tiktok_targets"):
            info = s["targets"][key]
            self.assertEqual(info["sha256"], hashlib.sha256(files[info["file"]].encode("utf-8")).hexdigest())

    def test_csv_header_and_line_endings(self):
        doc = json.dumps({"version": 1, "teams": _sample_teams()}, ensure_ascii=False).encode("utf-8")
        files, _ = ex.generate(doc)
        for fname in (ex.MIYU_FILE, ex.AIMI_FILE, ex.TIKTOK_FILE):
            text = files[fname]
            self.assertTrue(text.endswith("\n"))
            self.assertNotIn("\r", text)
            header = text.splitlines()[0].split(",")
            self.assertEqual(header, ex.FIELDS[fname])
            rows = list(csv.DictReader(io.StringIO(text)))
            self.assertEqual([r["team"] for r in rows], sorted(r["team"] for r in rows))

    def test_check_mode_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            prof = os.path.join(tmp, "profiles.json")
            out = os.path.join(tmp, "targets")
            with open(prof, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "teams": _sample_teams()}, fh, ensure_ascii=False)
            self.assertEqual(ex.main(["--profiles", prof, "--out-dir", out, "--check"]), 1)  # 아직 없음
            self.assertEqual(ex.main(["--profiles", prof, "--out-dir", out]), 0)
            self.assertEqual(ex.main(["--profiles", prof, "--out-dir", out, "--check"]), 0)  # 최신


class RepoOutputsContractTest(unittest.TestCase):
    """저장소에 커밋된 data/targets/* 가 스크립트 계약을 지키는지(수치 상한 아닌 하한·불변만)."""

    @classmethod
    def setUpClass(cls):
        cls.summary = json.loads((TARGETS / ex.SUMMARY_FILE).read_text(encoding="utf-8"))
        cls.csvs = {}
        for fname in (ex.MIYU_FILE, ex.AIMI_FILE, ex.TIKTOK_FILE):
            text = (TARGETS / fname).read_text(encoding="utf-8")
            cls.csvs[fname] = text

    def test_files_exist_with_expected_headers_and_sorted_teams(self):
        for fname, fields in ex.FIELDS.items():
            lines = self.csvs[fname].splitlines()
            self.assertEqual(lines[0].split(","), fields, fname)
            rows = list(csv.DictReader(io.StringIO(self.csvs[fname])))
            teams = [r["team"] for r in rows]
            self.assertEqual(teams, sorted(teams), fname)  # team 오름차순
            self.assertEqual(len(teams), len(set(teams)), fname)  # 중복 없음
            self.assertEqual(self.summary["targets"][fname.split(".")[0]]["rows"], len(rows), fname)
            self.assertEqual(
                self.summary["targets"][fname.split(".")[0]]["sha256"],
                hashlib.sha256(self.csvs[fname].encode("utf-8")).hexdigest(), fname)

    def test_summary_required_fields_and_floor_counts(self):
        for key in ("profilesSha256", "canonicalTeams", "totalTeams", "links", "targets"):
            self.assertIn(key, self.summary)
        self.assertEqual(len(self.summary["profilesSha256"]), 64)
        self.assertGreaterEqual(self.summary["canonicalTeams"], 2000)  # 하한 고정(드리프트 방지)
        self.assertGreaterEqual(self.summary["links"]["instagram"]["have"], 800)
        self.assertGreaterEqual(self.summary["links"]["youtube"]["have"], 900)
        self.assertGreaterEqual(self.summary["links"]["tiktok"]["have"], 700)
        for kind in ("instagram", "youtube", "tiktok"):
            link = self.summary["links"][kind]
            self.assertEqual(link["have"] + link["missing"], self.summary["canonicalTeams"])
        self.assertEqual(self.summary["canonicalTeams"] + sum(self.summary["excluded"].values()),
                         self.summary["totalTeams"])

    def test_protected_and_excluded_teams_absent(self):
        all_teams = set()
        for text in self.csvs.values():
            all_teams.update(r["team"] for r in csv.DictReader(io.StringIO(text)))
        for name in ("BABY HEART", "天神娘", "おやまLove it♡", "Alice girl'sＦ4", "Picotte",
                     "EBiDAN NEXT", "ハロプロ研修生", "スタープラネットアイドルアカデミー"):
            self.assertNotIn(name, all_teams)
        self.assertNotIn("9時間1500円", all_teams)
        # excludeFromRanking · artist/character 비아이돌도 없음
        for name in ("J.Y. Park", "아이유", "二宮和也", "朝練ガールズ"):
            self.assertNotIn(name, all_teams)

    def test_sheet_sync_hook_present(self):
        """워크플로 파일 권한이 막혀도 기존 Sheet Sync(sync_idol_stay)가 data/targets 를 이어받는다."""
        src = (ROOT / "scripts" / "sync_idol_stay.py").read_text(encoding="utf-8")
        for needle in ("import export_sns_targets as _sns_targets",
                       'print("SNS_TARGETS %s"',
                       '"changed=" + ",".join(_sns_changed)',
                       'os.path.join(BASE, "data", "targets")',
                       '"idol_team_profiles.json"'):
            self.assertTrue(needle in src, "sync_idol_stay 훅 누락: %s" % needle)

    def test_repo_profiles_generate_same_schema(self):
        raw = PROFILES.read_bytes()
        files, summary = ex.generate(raw)
        self.assertEqual(sorted(files), sorted(self.csvs.keys() | {ex.SUMMARY_FILE}))
        for fname in (ex.MIYU_FILE, ex.AIMI_FILE, ex.TIKTOK_FILE):
            self.assertEqual(files[fname].splitlines()[0].split(","), ex.FIELDS[fname])
        self.assertEqual(len(summary["profilesSha256"]), 64)
        # 보호 팀은 현재 프로필에서도 정본으로 안 잡힌다
        self.assertFalse(ex.is_canonical({"name": "BABY HEART", "hidePhotosAndMemberX": True}))
        self.assertFalse(ex.is_canonical({"name": "EBiDAN NEXT", "privacyNotice": "x"}))
        self.assertFalse(ex.is_canonical({"name": "9時間1500円"}))
        self.assertTrue(ex.is_canonical({"name": "普通のアイドル", "target_type": "idol", "category": "underground"}))


if __name__ == "__main__":
    unittest.main()
