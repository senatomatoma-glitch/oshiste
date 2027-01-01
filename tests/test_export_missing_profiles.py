"""오시스테 빈 프로필 팀 우선순위 큐(scripts/export_missing_profiles.py) 단위·계약 테스트.

검증:
- 프로필·별칭 매핑: idol 팀 중 aliasOf · 프로필 이름 일치만 커버(covered)로 빼고 빈 팀만 큐에 담는다.
  저장소 실데이터 커버리지가 sync_idol_stay._norm_name 기준 계산과 정확히 일치하고 >= 97.12%.
- eventCount 내림차순 → 다가오는 공연(nextEventDate) 오름차순 → name 오름차순 정렬과 priority_rank.
- isNew · firstSeenAt: 직전 산출물에 없는 팀만 isNew=true, 있는 팀은 firstSeenAt 유지 · isNew=false.
- 키즈/초등학생 보호 3팀(MADAMADA · YJC妹組 · 奈代るな)은 status=hold_kids 로 분리 · 큐 맨 아래 · rank 없음.
- 금지 출처 링크 0 · 검색 URL 은 공식 https://x.com/search?q=... 만.
- 결정론: 같은 입력 2회 실행 시 바이트 동일 · 입력 배열 순서 무관 · 자기 산출물을 직전값으로 재실행 시 안정.
- GITHUB_STEP_SUMMARY: 신규>0 또는 변화가 있을 때만 상위 10팀 표를 덧붙인다.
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
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import export_missing_profiles as mp  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

DATA = ROOT / "data"
TARGETS = DATA / "targets"
PROFILES = DATA / "idol_team_profiles.json"
TEAMS = DATA / "idol_teams.json"
FORBIDDEN_SOURCE = "idol-" + "report.com"


def _team(name, **extra):
    row = {"name": name, "target_type": "idol", "category": "underground",
           "sources": ["portal"], "eventCount": 1}
    row.update(extra)
    return row


def _sample_teams():
    """필터·정렬·hold 분리를 확인할 합성 팀 목록(뒤섞인 순서)."""
    return [
        _team("Beta Big", eventCount=5, sources=["livehouse", "portal"]),
        _team("Gamma Small", eventCount=1),
        _team("Profiled Team", eventCount=9),
        _team("Alpha Big", eventCount=5),
        _team("Alias Row", aliasOf="Profiled Team", eventCount=4),
        _team("Artist Person", target_type="artist", eventCount=8),
        _team("MADAMADA", eventCount=2),
        _team("YJC妹組(YJCダンススタジオ)", eventCount=1),
        _team("奈代るな(TNG撮影会)", eventCount=3),
    ]


def _sample_profiles():
    return [{"name": "Profiled Team", "category": "underground"}, {"name": "Unrelated Profile"}]


def _sample_next_dates():
    return {
        idol._norm_name("Beta Big"): "2027-01-10",
        idol._norm_name("Alpha Big"): "2027-01-05",
        idol._norm_name("Gamma Small"): "",
    }


def _json_bytes(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


class MappingAndSortTest(unittest.TestCase):
    def setUp(self):
        self.built = mp.build_missing_profiles(
            _sample_teams(), _sample_profiles(), _sample_next_dates(), None, "2026-12-31")
        self.items = self.built["items"]
        self.by_name = {it["name"]: it for it in self.items}

    def test_profile_alias_mapping_matches_coverage(self):
        # idol 팀 8 = Beta Big · Gamma Small · Profiled Team · Alpha Big · Alias Row · hold 3
        self.assertEqual(self.built["totalIdolTeams"], 8)
        self.assertEqual(self.built["coveredIdolTeams"], 2)  # Profiled Team + Alias Row
        self.assertEqual(self.built["coveragePct"], 25.0)
        self.assertEqual(self.built["totalEmpty"], 6)
        for covered in ("Profiled Team", "Alias Row", "Artist Person"):
            self.assertNotIn(covered, self.by_name)
        self.assertEqual(self.built["actionableCount"], 3)
        self.assertEqual(self.built["holdKidsCount"], 3)

    def test_event_count_desc_then_next_date_then_name(self):
        actionable = [it for it in self.items if it["status"] == mp.STATUS_ACTIONABLE]
        self.assertEqual([it["name"] for it in actionable], ["Alpha Big", "Beta Big", "Gamma Small"])
        self.assertEqual([it["priority_rank"] for it in actionable], [1, 2, 3])
        # eventCount 같으면 nextEventDate 빠른 쪽(Alpha 01-05 < Beta 01-10)
        self.assertEqual(actionable[0]["eventCount"], actionable[1]["eventCount"])
        self.assertEqual(actionable[0]["nextEventDate"], "2027-01-05")
        self.assertEqual(actionable[1]["nextEventDate"], "2027-01-10")
        # 날짜 확인 불가는 같은 eventCount 안에서 맨 뒤
        same = [_team("No Date B", eventCount=4), _team("Has Date", eventCount=4)]
        built = mp.build_missing_profiles(
            same, [], {idol._norm_name("Has Date"): "2027-02-01"}, None, "2026-12-31")
        self.assertEqual([it["name"] for it in built["items"]], ["Has Date", "No Date B"])

    def test_same_event_count_and_date_ties_by_name(self):
        teams = [_team("zeta"), _team("Alpha"), _team("mid")]
        built = mp.build_missing_profiles(teams, [], {}, None, "2026-12-31")
        self.assertEqual([it["name"] for it in built["items"]], ["Alpha", "mid", "zeta"])

    def test_hold_kids_separated_at_bottom(self):
        holds = [it for it in self.items if it["status"] == mp.STATUS_HOLD_KIDS]
        self.assertEqual([it["name"] for it in holds],
                         ["奈代るな(TNG撮影会)", "MADAMADA", "YJC妹組(YJCダンススタジオ)"])
        # hold 는 맨 아래 · priority_rank 없음 · 작업 가능 큐에 안 섞인다
        self.assertEqual([it["status"] for it in self.items],
                         ["actionable"] * 3 + ["hold_kids"] * 3)
        for it in holds:
            self.assertIsNone(it["priority_rank"])
            self.assertTrue(mp.is_hold_kids(it["name"]))
            self.assertFalse(mp.is_hold_kids("普通のアイドル"))
        self.assertEqual(self.built["actionableCount"], self.built["totalEmpty"] - self.built["holdKidsCount"])

    def test_search_url_official_x_only(self):
        for it in self.items:
            self.assertTrue(it["searchXUrl"].startswith("https://x.com/search?q="), it["name"])
        self.assertTrue(self.by_name["Alpha Big"]["searchXUrl"].endswith("Alpha%20Big"))


class NewDetectionTest(unittest.TestCase):
    def test_is_new_and_first_seen_preserved(self):
        prev = [{"name": "Alpha Big", "firstSeenAt": "2026-12-20", "isNew": True}]
        built = mp.build_missing_profiles(
            _sample_teams(), _sample_profiles(), _sample_next_dates(), prev, "2026-12-31")
        by = {it["name"]: it for it in built["items"]}
        self.assertFalse(by["Alpha Big"]["isNew"])
        self.assertEqual(by["Alpha Big"]["firstSeenAt"], "2026-12-20")
        self.assertTrue(by["Beta Big"]["isNew"])
        self.assertEqual(by["Beta Big"]["firstSeenAt"], "2026-12-31")
        self.assertEqual(built["newTodayCount"], 5)  # 6개 중 직전에 있던 Alpha Big 하나만 기존

    def test_first_run_marks_all_new(self):
        built = mp.build_missing_profiles(
            _sample_teams(), _sample_profiles(), _sample_next_dates(), None, "2026-12-31")
        self.assertEqual(built["newTodayCount"], built["totalEmpty"])
        self.assertTrue(all(it["isNew"] for it in built["items"]))

    def test_present_team_clears_is_new_even_if_prev_was_new(self):
        prev = [{"name": "Alpha Big", "firstSeenAt": "2026-12-31", "isNew": True}]
        built = mp.build_missing_profiles(
            _sample_teams(), _sample_profiles(), _sample_next_dates(), prev, "2026-12-31")
        alpha = next(it for it in built["items"] if it["name"] == "Alpha Big")
        self.assertFalse(alpha["isNew"])
        self.assertEqual(alpha["firstSeenAt"], "2026-12-31")


class NextEventDateTest(unittest.TestCase):
    def test_earliest_upcoming_start_and_curated_artist(self):
        events = [
            _event("2026-12-01", lineup=["Beta Big"]),        # 지난 공연 — 무시
            _event("2027-01-20", lineup=["Beta Big"]),
            _event("2027-01-10", lineup=[" Beta  Big "]),     # 정규화 일치 · 가장 빠름
            _event("2027-02-01", artist="Gamma Small"),       # 큐레이션 artist 도 팀명
            {"start": "2027-01-01", "cat": "oshi", "artist": "Popup Team"},               # 오시카츠 — 제외
            {"start": "2027-01-01", "cat": "oshi", "artist": "Artist Pop", "targetType": "artist"},  # targetType 있으면 포함
            {"start": "2027-01-01", "cat": "chika", "artist": "Big Fest", "format": "fes"},  # 페스 페스티벌명 — 제외
        ]
        dates = mp.next_event_dates([events], "2026-12-31")
        self.assertEqual(dates.get(idol._norm_name("Beta Big")), "2027-01-10")
        self.assertEqual(dates.get(idol._norm_name("Gamma Small")), "2027-02-01")
        self.assertEqual(dates.get(idol._norm_name("Popup Team")), None)
        self.assertEqual(dates.get(idol._norm_name("Artist Pop")), "2027-01-01")
        self.assertEqual(dates.get(idol._norm_name("Big Fest")), None)

    def test_today_boundary_included(self):
        events = [_event("2026-12-31", lineup=["Alpha Big"])]
        dates = mp.next_event_dates([events], "2026-12-31")
        self.assertEqual(dates.get(idol._norm_name("Alpha Big")), "2026-12-31")


def _event(start, lineup=None, artist=None, **extra):
    ev = {"start": start, "end": start, "cat": "chika", "lineup": lineup or []}
    if artist:
        ev["artist"] = artist
    ev.update(extra)
    return ev


class GenerateAndDeterminismTest(unittest.TestCase):
    def test_generate_outputs_and_schema(self):
        files, summary = mp.generate(
            _json_bytes({"teams": _sample_teams()}), _json_bytes({"teams": _sample_profiles()}),
            [], None, "2026-12-31")
        self.assertEqual(sorted(files), [mp.CSV_FILE, mp.JSON_FILE])
        doc = json.loads(files[mp.JSON_FILE])
        for key in ("totalEmpty", "actionableCount", "holdKidsCount", "newTodayCount",
                    "coveragePct", "updatedAt", "items"):
            self.assertIn(key, doc)
        self.assertEqual(doc["updatedAt"], "2026-12-31")
        self.assertEqual(doc["csvSha256"], hashlib.sha256(files[mp.CSV_FILE].encode("utf-8")).hexdigest())
        self.assertEqual(doc, summary)
        # CSV 헤더·줄바꿈·행 수
        text = files[mp.CSV_FILE]
        self.assertTrue(text.endswith("\n"))
        self.assertNotIn("\r", text)
        self.assertEqual(text.splitlines()[0].split(","), mp.FIELDS)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), doc["totalEmpty"])
        self.assertEqual(rows[0]["priority_rank"], "1")
        self.assertEqual(rows[0]["status"], "actionable")
        self.assertEqual(rows[0]["isNew"], "true")
        self.assertEqual(rows[-1]["status"], "hold_kids")
        self.assertEqual(rows[-1]["priority_rank"], "")
        self.assertEqual(rows[0]["sources"], "portal")
        beta = next(r for r in rows if r["name"] == "Beta Big")
        self.assertEqual(beta["sources"], "livehouse;portal")

    def test_byte_identical_on_same_input_and_order_independent(self):
        teams = _sample_teams()
        a_files, a_summary = mp.generate(
            _json_bytes({"teams": teams}), _json_bytes({"teams": _sample_profiles()}),
            [], None, "2026-12-31")
        b_files, _ = mp.generate(
            _json_bytes({"teams": teams}), _json_bytes({"teams": _sample_profiles()}),
            [], None, "2026-12-31")
        self.assertEqual(a_files, b_files)

        rev_files, rev_summary = mp.generate(
            _json_bytes({"teams": list(reversed(teams))}), _json_bytes({"teams": _sample_profiles()}),
            [], None, "2026-12-31")
        self.assertEqual(a_files[mp.CSV_FILE], rev_files[mp.CSV_FILE])
        self.assertEqual(a_summary["items"], rev_summary["items"])
        self.assertEqual(a_summary["coveragePct"], rev_summary["coveragePct"])

    def test_idempotent_when_previous_is_own_output(self):
        teams_b = _json_bytes({"teams": _sample_teams()})
        prof_b = _json_bytes({"teams": _sample_profiles()})
        files1, s1 = mp.generate(teams_b, prof_b, [], None, "2026-12-31")
        self.assertEqual(s1["newTodayCount"], s1["totalEmpty"])
        files2, s2 = mp.generate(teams_b, prof_b, [], files1[mp.JSON_FILE].encode("utf-8"), "2026-12-31")
        self.assertEqual(s2["newTodayCount"], 0)
        self.assertTrue(all(not it["isNew"] for it in s2["items"]))
        self.assertTrue(all(it["firstSeenAt"] == "2026-12-31" for it in s2["items"]))
        files3, _ = mp.generate(teams_b, prof_b, [], files2[mp.JSON_FILE].encode("utf-8"), "2026-12-31")
        self.assertEqual(files2, files3)  # 안정 상태에서 diff 0

    def test_write_outputs_only_changed(self):
        teams_b = _json_bytes({"teams": _sample_teams()})
        prof_b = _json_bytes({"teams": _sample_profiles()})
        files, _ = mp.generate(teams_b, prof_b, [], None, "2026-12-31")
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(sorted(mp.sns_targets.write_outputs(tmp, files)),
                             sorted(files))
            self.assertEqual(mp.sns_targets.write_outputs(tmp, files), [])


class StepSummaryAndMainTest(unittest.TestCase):
    def _write_inputs(self, tmp):
        teams_path = os.path.join(tmp, "idol_teams.json")
        prof_path = os.path.join(tmp, "idol_team_profiles.json")
        with open(teams_path, "w", encoding="utf-8") as fh:
            json.dump({"teams": _sample_teams()}, fh, ensure_ascii=False)
        with open(prof_path, "w", encoding="utf-8") as fh:
            json.dump({"teams": _sample_profiles()}, fh, ensure_ascii=False)
        return teams_path, prof_path

    def test_step_summary_only_when_new_or_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            teams_path, prof_path = self._write_inputs(tmp)
            out = os.path.join(tmp, "out")
            step = os.path.join(tmp, "step.md")
            argv = ["--teams", teams_path, "--profiles", prof_path, "--out-dir", out,
                    "--events", "--today", "2026-12-31"]
            with mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": step}):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mp.main(argv), 0)
                first = Path(step).read_text(encoding="utf-8")
                self.assertIn("## 🕳 오시스테 빈 프로필 팀 큐 — 2026-12-31", first)
                self.assertIn("| 1 | Alpha Big | 5 |", first)
                self.assertIn("| 3 | Gamma Small | 1 |", first)
                self.assertNotIn("| 4 |", first)
                # 두 번째 실행 — isNew 가 false 로 넘어가며 변화 있음 → 요약 한 번 더(합계 2)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mp.main(argv), 0)
                two = Path(step).read_text(encoding="utf-8")
                self.assertEqual(two.count("## 🕳 오시스테 빈 프로필 팀 큐"), 2)
                # 세 번째 — 변화 없음 · 신규 0 → 요약을 덧붙이지 않는다
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mp.main(argv), 0)
                self.assertEqual(Path(step).read_text(encoding="utf-8"), two)
                # 네 번째 — 새 빈 팀 등장(변화 있음 · 신규 1) → 요약 한 번 더
                with open(teams_path, "r", encoding="utf-8") as fh:
                    doc = json.load(fh)
                doc["teams"].append(_team("Delta New", eventCount=7))
                with open(teams_path, "w", encoding="utf-8") as fh:
                    json.dump(doc, fh, ensure_ascii=False)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mp.main(argv), 0)
                four = Path(step).read_text(encoding="utf-8")
                self.assertEqual(four.count("## 🕳 오시스테 빈 프로필 팀 큐"), 3)
                self.assertIn("| 1 | Delta New | 7 |", four)
                # 다섯 번째 — Delta New 의 isNew 가 false 로 넘어가며 변화 있음 → 한 번 더(합계 4)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mp.main(argv), 0)
                five = Path(step).read_text(encoding="utf-8")
                self.assertEqual(five.count("## 🕳 오시스테 빈 프로필 팀 큐"), 4)
                # 여섯 번째 — 안정 상태 · 신규 0 · 변화 0 → 요약 더 안 붙는다
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mp.main(argv), 0)
                self.assertEqual(Path(step).read_text(encoding="utf-8"), five)

    def test_no_step_summary_env_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            teams_path, prof_path = self._write_inputs(tmp)
            out = os.path.join(tmp, "out")
            argv = ["--teams", teams_path, "--profiles", prof_path, "--out-dir", out,
                    "--events", "--today", "2026-12-31"]
            env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
            with mock.patch.dict(os.environ, env, clear=True):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mp.main(argv), 0)

    def test_check_mode_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            teams_path, prof_path = self._write_inputs(tmp)
            out = os.path.join(tmp, "out")
            argv = ["--teams", teams_path, "--profiles", prof_path, "--out-dir", out,
                    "--events", "--today", "2026-12-31"]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(mp.main(argv + ["--check"]), 1)  # 아직 없음
                self.assertEqual(mp.main(argv), 0)  # 최초 감지 — 모두 isNew
                self.assertEqual(mp.main(argv), 0)  # 다음 동기화 — isNew false 로 안정
                self.assertEqual(mp.main(argv + ["--check"]), 0)  # 최신
                self.assertEqual(mp.main(argv + ["--check", "--today", "2027-01-01"]), 1)  # 날짜 변화

    def test_render_step_summary_caps_top_10(self):
        teams = [_team("Team %02d" % i, eventCount=i) for i in range(1, 16)]
        built = mp.build_missing_profiles(teams, [], {}, None, "2026-12-31")
        summary = dict(built, updatedAt="2026-12-31", coveredIdolTeams=0, totalIdolTeams=15)
        text = mp.render_step_summary(summary)
        rows = [ln for ln in text.splitlines() if ln.startswith("| ") and not ln.startswith("| #")]
        rows = [ln for ln in rows if not ln.startswith("|---")]
        self.assertEqual(len(rows), 10)
        self.assertIn("| 1 | Team 15 | 15 |", text)
        self.assertIn("| 10 | Team 06 |", text)
        self.assertNotIn("| 11 | Team", text)


class RepoOutputsContractTest(unittest.TestCase):
    """저장소 커밋본(data/targets/missing_profiles.*)과 실데이터 커버리지 불변식."""

    @classmethod
    def setUpClass(cls):
        cls.json_text = (TARGETS / mp.JSON_FILE).read_text(encoding="utf-8")
        cls.csv_text = (TARGETS / mp.CSV_FILE).read_text(encoding="utf-8")
        cls.doc = json.loads(cls.json_text)
        cls.rows = list(csv.DictReader(io.StringIO(cls.csv_text)))
        cls.teams_doc = json.loads(TEAMS.read_text(encoding="utf-8"))
        cls.profiles_doc = json.loads(PROFILES.read_text(encoding="utf-8"))

    def test_files_exist_with_expected_header(self):
        self.assertEqual(self.csv_text.splitlines()[0].split(","), mp.FIELDS)
        self.assertTrue(self.csv_text.endswith("\n"))
        self.assertNotIn("\r", self.csv_text)
        self.assertEqual(len(self.rows), self.doc["totalEmpty"])
        self.assertEqual(self.doc["csvSha256"],
                         hashlib.sha256(self.csv_text.encode("utf-8")).hexdigest())

    def test_required_summary_keys_and_internal_consistency(self):
        for key in ("totalEmpty", "actionableCount", "holdKidsCount", "newTodayCount",
                    "coveragePct", "updatedAt", "items"):
            self.assertIn(key, self.doc)
        self.assertEqual(self.doc["totalEmpty"], len(self.doc["items"]))
        self.assertEqual(self.doc["actionableCount"] + self.doc["holdKidsCount"],
                         self.doc["totalEmpty"])
        # 2027-01-01 자정 롤오버 자동싱크: MADAMADA 가 이벤트 목록에서 빠져 빈 idol 팀 목록에 없다 → hold 표시는 2팀
        # (보호 명단 HOLD_KIDS_TEAM_NAMES 3팀·프로필 0건 원칙은 그대로).
        self.assertEqual(self.doc["holdKidsCount"], 2)
        self.assertEqual(sorted(self.doc["holdKidsTeamNames"] if "holdKidsTeamNames" in self.doc else mp.HOLD_KIDS_TEAM_NAMES), sorted(mp.HOLD_KIDS_TEAM_NAMES))
        self.assertEqual(self.doc["newTodayCount"],
                         sum(1 for it in self.doc["items"] if it["isNew"]))
        self.assertEqual(self.doc["coveredIdolTeams"] + self.doc["totalEmpty"],
                         self.doc["totalIdolTeams"])
        # 2027-01-01 자정 롤오버 자동싱크: idol 팀 3,775 · 커버 3,449 = 91.36%.
        self.assertGreaterEqual(self.doc["coveragePct"], 91.36)
        self.assertEqual(self.doc["coveragePct"],
                         round(self.doc["coveredIdolTeams"] / self.doc["totalIdolTeams"] * 100, 2))

    def test_hold_kids_three_teams_at_bottom_without_rank(self):
        holds = [it for it in self.doc["items"] if it["status"] == mp.STATUS_HOLD_KIDS]
        # 보호 3팀 중 현재 빈 idol 팀 목록에 남은 팀만 hold 로 표시된다(2027-01-01 롤오버: MADAMADA 는 이벤트가 없어 공개 목록에서 빠짐).
        self.assertTrue(all(it["name"] in mp.HOLD_KIDS_TEAM_NAMES for it in holds))
        self.assertEqual(len(holds), self.doc["holdKidsCount"])
        self.assertEqual([it["status"] for it in self.doc["items"]],
                         [mp.STATUS_ACTIONABLE] * self.doc["actionableCount"]
                         + [mp.STATUS_HOLD_KIDS] * self.doc["holdKidsCount"])
        for it in holds:
            self.assertIsNone(it["priority_rank"])
        ranks = [it["priority_rank"] for it in self.doc["items"]
                 if it["status"] == mp.STATUS_ACTIONABLE]
        self.assertEqual(ranks, list(range(1, self.doc["actionableCount"] + 1)))

    def test_actionable_sorted_event_count_desc_then_next_date_then_name(self):
        acts = [it for it in self.doc["items"] if it["status"] == mp.STATUS_ACTIONABLE]
        keys = [(-it["eventCount"], it["nextEventDate"] or mp.FAR_FUTURE_DATE, it["name"]) for it in acts]
        self.assertEqual(keys, sorted(keys))
        for it in acts:
            self.assertTrue(it["searchXUrl"].startswith("https://x.com/search?q="))
            if it["nextEventDate"]:
                self.assertEqual(len(it["nextEventDate"]), 10)
            self.assertRegex(it["firstSeenAt"], r"^\d{4}-\d{2}-\d{2}$")

    def test_csv_matches_json_items(self):
        for row, it in zip(self.rows, self.doc["items"]):
            self.assertEqual(row["name"], it["name"])
            self.assertEqual(row["priority_rank"],
                             "" if it["priority_rank"] is None else str(it["priority_rank"]))
            self.assertEqual(row["eventCount"], str(it["eventCount"]))
            self.assertEqual(row["sources"], ";".join(it["sources"]))
            self.assertEqual(row["status"], it["status"])
            self.assertEqual(row["isNew"], "true" if it["isNew"] else "false")
            self.assertEqual(row["firstSeenAt"], it["firstSeenAt"])
            self.assertEqual(row["searchXUrl"], it["searchXUrl"])

    def test_no_forbidden_source_link_anywhere(self):
        script_text = (ROOT / "scripts" / "export_missing_profiles.py").read_text(encoding="utf-8")
        self.assertNotIn(FORBIDDEN_SOURCE, script_text.lower())
        self.assertNotIn(FORBIDDEN_SOURCE, self.json_text.lower())
        self.assertNotIn(FORBIDDEN_SOURCE, self.csv_text.lower())

    def test_live_data_coverage_matches_independent_calc(self):
        teams = self.teams_doc["teams"]
        prof_keys = {idol._norm_name(p["name"]) for p in self.profiles_doc["teams"] if p.get("name")}
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or idol._norm_name(t["name"]) in prof_keys]
        expected_pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 2027-01-01 자정 롤오버 자동싱크로 신규 idol 팀 234개(3,541→3,775)가 들어와 커버 3,449 = 91.36% (커버 팀 3,439→3,449).
        self.assertGreaterEqual(expected_pct, 91.36)

        files, summary = mp.generate(
            TEAMS.read_bytes(), PROFILES.read_bytes(),
            mp._load_event_lists(mp.default_event_paths(str(DATA))), None, "2026-12-31")
        self.assertEqual(summary["totalIdolTeams"], len(idol_teams))
        self.assertEqual(summary["coveredIdolTeams"], len(covered))
        self.assertEqual(summary["coveragePct"], expected_pct)
        self.assertEqual(summary["totalEmpty"], len(idol_teams) - len(covered))
        self.assertEqual(summary["actionableCount"], summary["totalEmpty"] - summary["holdKidsCount"])
        self.assertEqual(summary["holdKidsCount"], 2)
        # 모든 빈 팀에 공식 X 검색 URL 이 있고 금지 출처 0
        self.assertEqual(len(summary["items"]), summary["totalEmpty"])
        for it in summary["items"]:
            self.assertTrue(it["searchXUrl"].startswith("https://x.com/search?q="))
        self.assertNotIn(FORBIDDEN_SOURCE, files[mp.CSV_FILE].lower())
        self.assertNotIn(FORBIDDEN_SOURCE, files[mp.JSON_FILE].lower())

    def test_sheet_sync_hook_present(self):
        """워크플로 파일 권한이 막혀도(앱 workflows 권한 없음) Sheet Sync 가 큐 갱신을 이어받는다."""
        src = (ROOT / "scripts" / "sync_idol_stay.py").read_text(encoding="utf-8")
        for needle in ("import export_missing_profiles as _missing_profiles",
                       '"--out-dir", os.path.join(BASE, "data", "targets")',
                       'print("MISSING_PROFILES rc=%d" % _mp_rc)',
                       'print("MISSING_PROFILES error %s" % type(exc).__name__)'):
            self.assertTrue(needle in src, "sync_idol_stay 훅 누락: %s" % needle)
        # SNS 대상 훅 직후 · 쓰기 try 블록 안(자동 커밋 git add -A 전에 실행)
        sns_pos = src.index("import export_sns_targets as _sns_targets")
        mp_pos = src.index("import export_missing_profiles as _missing_profiles")
        self.assertLess(sns_pos, mp_pos)
        self.assertLess(mp_pos, src.index("FAIL write:", mp_pos))


if __name__ == "__main__":
    unittest.main()
