# -*- coding: utf-8 -*-
"""2027-01-02 P0 경량화 — 웹 파생 JSON 정합성 회귀.

- data/idol_teams_web.json   : team-card.js 모달용 웹 사본(원본 idol_teams.json 에서 웹 미사용 필드 제거)
- data/idol_teams_index.json : oshi-board.js 용 초경량 팀 인덱스(name · nameKo · photo)

원본 data/idol_teams.json 은 그대로 둔다(evidence·photoSourceUrl 등을 스크립트 3곳이 읽는다).
"""
import gzip
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import idol_teams_web as tvw  # noqa: E402

WEB_ALLOWED = set(tvw.WEB_TEAM_FIELDS)
MEMBER_ALLOWED = set(tvw.WEB_MEMBER_FIELDS)
INDEX_ALLOWED = {"name", "nameKo", "photo"}
FORBIDDEN_TEAM_FIELDS = {"evidence", "photoSource", "photoSourceUrl", "aliasOf", "subUnits",
                         "excludeFromRanking", "excludeFromPromotion"}
FORBIDDEN_MEMBER_FIELDS = {"photoSource", "photoSourceUrl", "role"}


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class TeamsWebCopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master = load("data/idol_teams.json")
        cls.web = load("data/idol_teams_web.json")

    def test_web_copy_matches_master_for_every_team_and_allowed_fields_only(self):
        mteams = self.master["teams"]
        wteams = self.web["teams"]
        self.assertEqual(len(wteams), len(mteams), "팀 수 일치")
        self.assertEqual(self.web["counts"]["teams"], len(wteams), "counts.teams")
        for m, w in zip(mteams, wteams):
            self.assertEqual(w["name"], m["name"], "팀 순서·이름")
            extra = set(w) - WEB_ALLOWED
            self.assertFalse(extra, "%s: 허용 밖 필드 %s" % (m["name"], sorted(extra)))
            forbidden = set(w) & FORBIDDEN_TEAM_FIELDS
            self.assertFalse(forbidden, "%s: 금지 필드 %s" % (m["name"], sorted(forbidden)))
            for k, v in w.items():
                if k == "memberProfiles":
                    continue
                self.assertEqual(v, m[k], "%s.%s" % (m["name"], k))
            wmp = w.get("memberProfiles") or []
            mmp = m.get("memberProfiles") or []
            self.assertEqual(len(wmp), len(mmp), "%s memberProfiles 수" % m["name"])
            for wm, mm in zip(wmp, mmp):
                bad = set(wm) - MEMBER_ALLOWED
                self.assertFalse(bad, "%s %s: 허용 밖 멤버 필드 %s" % (m["name"], mm.get("name"), sorted(bad)))
                self.assertFalse(set(wm) & FORBIDDEN_MEMBER_FIELDS, "%s %s" % (m["name"], mm.get("name")))
                for mk, mv in wm.items():
                    self.assertEqual(mv, mm[mk], "%s %s.%s" % (m["name"], mm.get("name"), mk))

    def test_web_copy_has_no_unused_heavy_fields_in_text(self):
        text = (ROOT / "data" / "idol_teams_web.json").read_text(encoding="utf-8")
        for bad in ('"evidence"', '"photoSource"', '"photoSourceUrl"', '"aliasOf"', '"subUnits"'):
            self.assertNotIn(bad, text, bad)

    def test_web_copy_is_exactly_the_generator_output(self):
        raw = (ROOT / "data" / "idol_teams_web.json").read_text(encoding="utf-8")
        self.assertEqual(raw, tvw.dump_teams_web(self.master), "idol_teams_web.json 이 생성기 출력과 일치")
        # team-card.js 가 실제로 읽는 핵심 필드는 남아 있다(기능 무변화)
        sample = next(t for t in self.web["teams"] if t.get("aliases") is not None)
        self.assertIn("aliases", sample)
        self.assertTrue(any("privacyNotice" in t for t in self.web["teams"]))
        self.assertTrue(any("hidePhotosAndMemberX" in t for t in self.web["teams"]))
        self.assertTrue(any("memberProfiles" in t for t in self.web["teams"]))
        self.assertTrue(any("sources" in t and "eventCount" in t for t in self.web["teams"]))

    def test_web_copy_is_meaningfully_lighter_than_master(self):
        m = gzip.compress((ROOT / "data" / "idol_teams.json").read_bytes(), 9)
        w = gzip.compress((ROOT / "data" / "idol_teams_web.json").read_bytes(), 9)
        self.assertLess(len(w), len(m) * 0.8, "웹 사본 gz < 원본의 80%% (실측 %.1f%%)" % (len(w) * 100.0 / len(m)))


class TeamsIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master = load("data/idol_teams.json")
        cls.index = load("data/idol_teams_index.json")

    def test_index_has_only_name_nameko_photo_for_every_team(self):
        mteams = self.master["teams"]
        iteams = self.index["teams"]
        self.assertEqual(len(iteams), len(mteams), "팀 수 일치")
        for m, i in zip(mteams, iteams):
            self.assertEqual(i["name"], m["name"], "팀 순서·이름")
            self.assertLessEqual(set(i), INDEX_ALLOWED, "%s: 인덱스 허용 밖 필드 %s" % (i["name"], sorted(set(i) - INDEX_ALLOWED)))
            self.assertLessEqual(set(i), set(m), i["name"])
            for k, v in i.items():
                self.assertEqual(v, m[k], "%s.%s" % (m["name"], k))
        self.assertEqual(sum(1 for t in iteams if "photo" in t), sum(1 for t in mteams if "photo" in t), "photo 보유 팀 수")
        self.assertEqual(sum(1 for t in iteams if "nameKo" in t), sum(1 for t in mteams if "nameKo" in t), "nameKo 보유 팀 수")

    def test_index_is_exactly_the_generator_output_and_tiny(self):
        raw = (ROOT / "data" / "idol_teams_index.json").read_text(encoding="utf-8")
        self.assertEqual(raw, tvw.dump_teams_index(self.master), "idol_teams_index.json 이 생성기 출력과 일치")
        m = gzip.compress((ROOT / "data" / "idol_teams.json").read_bytes(), 9)
        i = gzip.compress((ROOT / "data" / "idol_teams_index.json").read_bytes(), 9)
        self.assertLess(len(i), len(m) * 0.15, "인덱스 gz < 원본의 15%% (실측 %.1f%%)" % (len(i) * 100.0 / len(m)))


class SyncPipelineWiringTests(unittest.TestCase):
    def test_sync_idol_stay_regenerates_web_copy_and_index_every_sync(self):
        src = (ROOT / "scripts" / "sync_idol_stay.py").read_text(encoding="utf-8")
        for needle in ("import idol_teams_web", "TEAMS_WEB_PATH", "TEAMS_INDEX_PATH", "TEAM_ALIAS_INDEX_PATH",
                       "teams_web_text = idol_teams_web.dump_teams_web(teams_doc)",
                       "teams_index_text = idol_teams_web.dump_teams_index(teams_doc)",
                       "team_alias_text = idol_teams_web.dump_team_alias_index(teams_doc)",
                       "write_if_changed(TEAMS_WEB_PATH, teams_web_text)",
                       "write_if_changed(TEAMS_INDEX_PATH, teams_index_text)",
                       "write_if_changed(TEAM_ALIAS_INDEX_PATH, team_alias_text)",
                       'checks.append(("data/idol_teams_web.json", teams_web_text))',
                       'checks.append(("data/idol_teams_index.json", teams_index_text))',
                       'checks.append(("data/team_alias_index.json", team_alias_text))'):
            self.assertIn(needle, src, needle)
        # 2027-01-02 Phase 3: plannerweb + 멤버 웹 사본 2종 라벨이 planner 와 top/html 사이에 끼어 줄이 나뉘었다
        # 2027-01-02 배지 누락 수정: team_alias_index(teamalias) 가 teamsindex 뒤에 추가됐다
        self.assertIn('["goods", "teams", "teamsweb", "teamsindex", "teamalias", "json", "planner", "plannerweb"]', src)
        self.assertIn('+ [os.path.splitext(_n)[0] for _n in member_web_texts]', src)
        self.assertIn('+ ["top", "html"]', src)

    def test_master_idol_teams_is_untouched_with_evidence_and_photo_sources(self):
        # 원본은 그대로 — evidence 를 읽는 스크립트 3곳이 계속 동작한다
        master = load("data/idol_teams.json")
        self.assertGreater(sum(1 for t in master["teams"] if t.get("evidence")), 1000, "evidence 보존")
        self.assertTrue(any("photoSourceUrl" in t for t in master["teams"]), "photoSourceUrl 보존")
        self.assertTrue(any("photoSource" in t for t in master["teams"]), "photoSource 보존")
        for script in ("connect_litlink_links.py", "idol_extra_sources.py", "idol_korea_sources.py"):
            text = (ROOT / "scripts" / script).read_text(encoding="utf-8")
            self.assertIn("idol_teams.json", text, script)

    def test_frontend_reads_the_derived_files_not_master(self):
        card = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        self.assertIn('var DATA_URL = "data/idol_teams_web.json";', card)
        self.assertNotIn('"data/idol_teams.json"', card)
        board = (ROOT / "assets" / "oshi-board.js").read_text(encoding="utf-8")
        self.assertIn('var TEAMS_URL = "data/idol_teams_index.json";', board)
        self.assertNotIn('"data/idol_teams.json"', board)


if __name__ == "__main__":
    unittest.main()
