"""오시스테 SNS 대상 목록 0크레딧 자동 갱신(scripts/export_sns_targets.py) 단위·계약 테스트.

검증:
- 정본 필터: aliasOf · artist/character · 초등학생 보호(privacyNotice / hidePhotosAndMemberX)
  · excludeFromRanking · excludeFromPromotion · 9時間1500円 제외
- 대상 CSV 컬럼·내용(IG 보유 / YT 미보유 / TikTok 보유) 과 team 오름차순 정렬
- 멤버 개인 IG 대상(miyu_member_ig_targets.csv): rank,name,team,x_handle,instagram_url,source
  컬럼 · followers 내림차순 정렬 · 초등학생 보호(팀/멤버) 제외 · 멤버 매칭(X 핸들 우선·이름 폴백)
- 결정론: 입력 순서가 달라도 출력 동일, 두 번 돌리면 git diff 0(바뀐 파일 없음)
- summary.json: 정본 수·보유/미보유 수·profilesSha256 · memberInstagramTargets 행 수·sha256
- 저장소 실데이터: 보호·제외 팀/멤버가 어떤 CSV 에도 없고, 헤더·정렬·요약 행 수가 맞는다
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
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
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


def _mp(name, x=None, **extra):
    m = {"name": name}
    if x:
        m["xUrl"] = "https://x.com/" + x
    m.update(extra)
    return m


def _follower(rank, name, team, handle, followers):
    return {"rank": rank, "name": name, "team": team, "handle": handle,
            "xUrl": "https://x.com/" + handle, "followers": followers}


def _sample_member_teams():
    """멤버 개인 IG 대상 필터·매칭·정렬 확인용 합성 팀(뒤섞인 순서)."""
    return [
        _team("Team B", category="underground", target_type="idol",
              memberProfiles=[
                  _mp("Fallback Name", x="old_handle", instagramUrl="https://www.instagram.com/fallback/"),
                  _mp("Ambiguous", instagramUrl="https://www.instagram.com/amb1/"),
                  _mp("Ambiguous", instagramUrl="https://www.instagram.com/amb2/"),
              ]),
        _team("Team A", category="major", target_type="idol",
              memberProfiles=[
                  _mp("Member One", x="m1", instagramUrl="https://www.instagram.com/m1/"),
                  _mp("Member Two", x="m2", instagram="https://www.instagram.com/m2/"),
                  _mp("Member Three", x="m3", ig="https://www.instagram.com/m3/"),
                  _mp("Member Four", x="m4"),  # IG 없음 → 대상 아님
                  _mp("Member Five", x="m5", instagramUrl="https://www.instagram.com/m5/", excludeFromRanking=True),
                  _mp("Member Six", x="m6", instagramUrl="https://www.instagram.com/m6/", excludeFromPromotion=True),
                  # 동명이인: 핸들로 구분(잘못 엮지 않는다)
                  _mp("Same Name", x="same_one", instagramUrl="https://www.instagram.com/same_one/"),
                  _mp("Same Name", x="same_two"),
              ]),
        _team("Hidden Team", category="underground", hidePhotosAndMemberX=True,
              memberProfiles=[_mp("Hidden Kid", x="kid1", instagramUrl="https://www.instagram.com/kid1/")]),
        _team("Privacy Team", category="major", privacyNotice={"ja": "x", "ko": "y"},
              memberProfiles=[_mp("Notice Kid", x="kid2", instagramUrl="https://www.instagram.com/kid2/")]),
        _team("Rank Out Team", category="major", excludeFromRanking=True,
              memberProfiles=[_mp("Rank Out", x="ro1", instagramUrl="https://www.instagram.com/ro1/")]),
        _team("Promo Out Team", category="major", excludeFromPromotion=True,
              memberProfiles=[_mp("Promo Out", x="po1", instagramUrl="https://www.instagram.com/po1/")]),
        _team("Artist Team", category="artist", target_type="artist",
              memberProfiles=[_mp("Artist Guy", x="ar1", instagramUrl="https://www.instagram.com/ar1/")]),
    ]


def _sample_followers():
    """합성 팔로워 멤버 목록 — 일부러 뒤섞인 순서."""
    return [
        _follower(7, "Member Two", "Team A", "m2", 500),
        _follower(1, "Member One", "Team A", "m1", 900),
        _follower(5, "Same Name", "Team A", "same_two", 600),   # IG 없는 동명이인 → 대상 아님
        _follower(4, "Same Name", "Team A", "same_one", 700),
        _follower(6, "Member Three", "Team A", "M3", 550),      # 핸들 대소문자 차이
        _follower(8, "Member Four", "Team A", "m4", 400),       # IG 없음
        _follower(9, "Member Five", "Team A", "m5", 300),       # 멤버 excludeFromRanking
        _follower(10, "Member Six", "Team A", "m6", 200),       # 멤버 excludeFromPromotion
        _follower(11, "Hidden Kid", "Hidden Team", "kid1", 150),  # hidePhotosAndMemberX 팀
        _follower(12, "Notice Kid", "Privacy Team", "kid2", 140),  # privacyNotice 보호 팀
        _follower(13, "Rank Out", "Rank Out Team", "ro1", 130),
        _follower(14, "Promo Out", "Promo Out Team", "po1", 120),
        _follower(15, "Artist Guy", "Artist Team", "ar1", 110),
        _follower(3, "Fallback Name", "Team B", "fallback_handle", 800),  # 핸들 불일치 → 이름 폴백
        _follower(16, "Ambiguous", "Team B", "amb_x", 100),      # 동명이인 2명 → 엮지 않음
        _follower(17, "No Team Guy", "Unknown Team", "nt1", 90),  # 팀 프로필 없음
        _follower(1, "Member One", "Team A", "m1", 900),        # 중복 입력 → 한 번만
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
        live.assert_sns_totals_invariants(self)
        self.assertEqual(links["tiktok"], {"have": 2, "missing": 2})


class MemberInstagramTargetsTest(unittest.TestCase):
    def setUp(self):
        self.built = ex.build_member_ig_targets(_sample_member_teams(), _sample_followers())
        self.rows = self.built["rows"]

    def test_columns_and_guard_exclusions(self):
        self.assertEqual(ex.MEMBER_IG_FIELDS,
                         ["rank", "name", "team", "x_handle", "instagram_url", "source"])
        self.assertEqual(list(self.rows[0].keys()), ex.MEMBER_IG_FIELDS)
        # followers 내림차순(= rank 오름차순)
        self.assertEqual([r["name"] for r in self.rows],
                         ["Member One", "Fallback Name", "Same Name", "Member Three", "Member Two"])
        self.assertEqual([r["rank"] for r in self.rows], ["1", "3", "4", "6", "7"])
        self.assertEqual([r["instagram_url"] for r in self.rows], [
            "https://www.instagram.com/m1/",
            "https://www.instagram.com/fallback/",
            "https://www.instagram.com/same_one/",
            "https://www.instagram.com/m3/",
            "https://www.instagram.com/m2/",
        ])
        # 핸들은 멤버 원본(X 핸들), 출처는 memberProfile
        self.assertEqual([r["x_handle"] for r in self.rows], ["m1", "fallback_handle", "same_one", "M3", "m2"])
        self.assertEqual({r["source"] for r in self.rows}, {"memberProfile"})
        # 초등학생 보호 팀·보호 멤버·비아이돌·랭킹/홍보 제외는 하나도 없다
        names = {r["name"] for r in self.rows}
        for bad in ("Member Four", "Member Five", "Member Six", "Hidden Kid", "Notice Kid",
                    "Rank Out", "Promo Out", "Artist Guy", "No Team Guy", "Ambiguous"):
            self.assertNotIn(bad, names)
        teams = {r["team"] for r in self.rows}
        for bad in ("Hidden Team", "Privacy Team", "Rank Out Team", "Promo Out Team", "Artist Team"):
            self.assertNotIn(bad, teams)
        # 동명이인은 핸들로만 엮는다(IG 없는 same_two 는 빠지고 same_one 만)
        self.assertEqual([r["x_handle"] for r in self.rows if r["name"] == "Same Name"], ["same_one"])
        # 중복 입력은 한 번만
        self.assertEqual(len(self.rows), len({(r["team"], r["name"], r["x_handle"]) for r in self.rows}))
        # 제외 집계
        self.assertEqual(self.built["excluded"]["memberProtected"], 2)
        self.assertEqual(self.built["excluded"]["minorProtected"], 2)
        self.assertEqual(self.built["excluded"]["excludeFromRanking"], 1)
        self.assertEqual(self.built["excluded"]["excludeFromPromotion"], 1)
        self.assertEqual(self.built["excluded"]["nonIdol"], 1)
        self.assertEqual(self.built["excluded"]["noProfile"], 2)  # Ambiguous + No Team Guy

    def test_ig_key_variants(self):
        self.assertEqual(ex._ig_url({"instagram": "https://www.instagram.com/a/"}), "https://www.instagram.com/a/")
        self.assertEqual(ex._ig_url({"ig": "https://www.instagram.com/b/"}), "https://www.instagram.com/b/")
        self.assertEqual(ex._ig_url({"instagramUrl": {"url": "https://www.instagram.com/c/"}}), "https://www.instagram.com/c/")
        self.assertEqual(ex._ig_url({"instagramUrl": "  ", "ig": "https://www.instagram.com/d/"}), "https://www.instagram.com/d/")
        self.assertEqual(ex._ig_url({"name": "x"}), "")

    def test_team_exclude_from_promotion_flag(self):
        self.assertEqual(ex.exclusion_reason({"name": "X", "excludeFromPromotion": True}), "excludeFromPromotion")
        self.assertIn("excludeFromPromotion", ex.EXCLUSION_REASONS)

    def test_member_csv_is_deterministic_and_timestamp_free(self):
        teams_a = _sample_member_teams()
        teams_b = list(reversed(_sample_member_teams()))
        followers_a = _sample_followers()
        followers_b = list(reversed(_sample_followers()))
        prof_a = json.dumps({"version": 1, "teams": teams_a}, ensure_ascii=False).encode("utf-8")
        prof_b = json.dumps({"version": 1, "teams": teams_b}, ensure_ascii=False).encode("utf-8")
        fol_a = json.dumps({"members": followers_a}, ensure_ascii=False).encode("utf-8")
        fol_b = json.dumps({"members": followers_b}, ensure_ascii=False).encode("utf-8")
        files_a, summary_a = ex.generate(prof_a, fol_a)
        files_b, _ = ex.generate(prof_b, fol_b)
        self.assertEqual(files_a[ex.MEMBER_IG_FILE], files_b[ex.MEMBER_IG_FILE])
        self.assertNotIn("\r", files_a[ex.MEMBER_IG_FILE])
        self.assertTrue(files_a[ex.MEMBER_IG_FILE].endswith("\n"))
        self.assertEqual(files_a[ex.MEMBER_IG_FILE].splitlines()[0], ",".join(ex.MEMBER_IG_FIELDS))
        info = summary_a["memberInstagramTargets"]
        self.assertEqual(info["file"], ex.MEMBER_IG_FILE)
        self.assertEqual(info["rows"], 5)
        self.assertEqual(info["sha256"], hashlib.sha256(files_a[ex.MEMBER_IG_FILE].encode("utf-8")).hexdigest())
        self.assertEqual(summary_a["targets"]["miyu_member_ig_targets"]["sha256"], info["sha256"])
        # 프로필·팔로워 해시만 다르고 CSV 는 같은 바이트 → 타임스탬프 없음
        with tempfile.TemporaryDirectory() as tmp:
            ex.write_outputs(tmp, files_a)
            self.assertEqual(ex.write_outputs(tmp, files_a), [])
            self.assertEqual(ex.diff_outputs(tmp, files_b), [ex.SUMMARY_FILE])

    def test_generate_without_followers_arg_reads_repo_file(self):
        """sync_idol_stay 훅은 generate(profiles_bytes) 한 인자로 부른다 → 기본 followers 파일을 읽는다."""
        raw = json.dumps({"version": 1, "teams": _sample_teams()}, ensure_ascii=False).encode("utf-8")
        files, summary = ex.generate(raw)
        self.assertIn(ex.MEMBER_IG_FILE, files)
        self.assertEqual(summary["memberInstagramTargets"]["file"], ex.MEMBER_IG_FILE)
        self.assertEqual(files[ex.MEMBER_IG_FILE], ex.render_csv(ex.MEMBER_IG_FIELDS, []))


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
        for key in ("miyu_instagram_targets", "aimi_missing_youtube", "tiktok_targets",
                    "miyu_member_ig_targets"):
            info = s["targets"][key]
            self.assertEqual(info["sha256"], hashlib.sha256(files[info["file"]].encode("utf-8")).hexdigest())
        self.assertIn("memberInstagramTargets", s)
        self.assertEqual(s["memberInstagramTargets"]["rows"],
                         s["targets"]["miyu_member_ig_targets"]["rows"])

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
        for fname in (ex.MIYU_FILE, ex.AIMI_FILE, ex.TIKTOK_FILE, ex.MEMBER_IG_FILE):
            text = (TARGETS / fname).read_text(encoding="utf-8")
            cls.csvs[fname] = text
        cls.member_csv = cls.csvs[ex.MEMBER_IG_FILE]
        cls.member_rows = list(csv.DictReader(io.StringIO(cls.member_csv)))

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

    def test_member_ig_targets_contract(self):
        """멤버 개인 IG 대상 CSV: 컬럼 · rank 오름차순 · 중복 없음 · 요약 일치 · 초등학생/제외 멤버 없음."""
        text = self.member_csv
        self.assertTrue(text.endswith("\n"))
        self.assertNotIn("\r", text)
        self.assertEqual(text.splitlines()[0].split(","), ex.MEMBER_IG_FIELDS)
        rows = self.member_rows
        self.assertGreaterEqual(len(rows), 3000)  # 하한 고정
        ranks = [int(r["rank"]) for r in rows]
        self.assertEqual(ranks, sorted(ranks))  # followers 내림차순 = rank 오름차순
        self.assertEqual(len(ranks), len(set(ranks)))
        for r in rows:
            self.assertEqual(list(r.keys()), ex.MEMBER_IG_FIELDS)
            self.assertTrue(all(v.strip() for v in r.values()), r)
            self.assertTrue(r["instagram_url"].startswith("https://"), r)
            self.assertEqual(r["source"], ex.MEMBER_IG_SOURCE)
            self.assertNotIn(" ", r["x_handle"])
            self.assertFalse(r["x_handle"].startswith("@"), r)
        info = self.summary["memberInstagramTargets"]
        self.assertEqual(info["file"], ex.MEMBER_IG_FILE)
        self.assertEqual(info["rows"], len(rows))
        self.assertEqual(info["sha256"], hashlib.sha256(text.encode("utf-8")).hexdigest())
        self.assertEqual(self.summary["targets"]["miyu_member_ig_targets"]["rows"], len(rows))
        self.assertEqual(self.summary["targets"]["miyu_member_ig_targets"]["sha256"], info["sha256"])
        # 보호·제외 팀/멤버는 멤버 CSV 에도 없다
        teams = {r["team"] for r in rows}
        for name in ("BABY HEART", "天神娘", "おやまLove it♡", "Alice girl'sＦ4", "Picotte",
                     "EBiDAN NEXT", "ハロプロ研修生", "スタープラネットアイドルアカデミー", "9時間1500円"):
            self.assertNotIn(name, teams)
        for name in ("J.Y. Park", "아이유", "二宮和也", "朝練ガールズ"):
            self.assertNotIn(name, {r["team"] for r in rows})
        # 2026-12-30 발굴 파일럿 신규 3명도 프로필 JSON 반영으로 포함된다
        by_name = {r["name"]: r for r in rows}
        for name, ig in (("松本ももな", "https://www.instagram.com/momona.1012/"),
                         ("月野もあ", "https://www.instagram.com/moa_tsukino/"),
                         ("大信田美月", "https://www.instagram.com/oshida_mitsuki/")):
            self.assertIn(name, by_name)
            self.assertEqual(by_name[name]["instagram_url"], ig)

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
        self.assertEqual(sorted(files), sorted(self.csvs.keys() | {ex.SUMMARY_FILE, ex.MEMBER_IG_FILE}))
        for fname in (ex.MIYU_FILE, ex.AIMI_FILE, ex.TIKTOK_FILE):
            self.assertEqual(files[fname].splitlines()[0].split(","), ex.FIELDS[fname])
        self.assertEqual(files[ex.MEMBER_IG_FILE].splitlines()[0].split(","), ex.MEMBER_IG_FIELDS)
        # 저장소 커밋본이 지금 프로필로 만든 것과 바이트 동일(결정론)
        self.assertEqual(files[ex.MEMBER_IG_FILE], self.member_csv)
        self.assertEqual(len(summary["profilesSha256"]), 64)
        # 보호 팀은 현재 프로필에서도 정본으로 안 잡힌다
        self.assertFalse(ex.is_canonical({"name": "BABY HEART", "hidePhotosAndMemberX": True}))
        self.assertFalse(ex.is_canonical({"name": "EBiDAN NEXT", "privacyNotice": "x"}))
        self.assertFalse(ex.is_canonical({"name": "9時間1500円"}))
        self.assertTrue(ex.is_canonical({"name": "普通のアイドル", "target_type": "idol", "category": "underground"}))


if __name__ == "__main__":
    unittest.main()
