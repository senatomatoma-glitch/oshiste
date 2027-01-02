# -*- coding: utf-8 -*-
"""오시스테 SNS 합계 누락 자동 감지 훅 — tests (2027-01-02 배지 누락 재발 방지)."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import export_missing_sns_totals as emst  # noqa: E402


def _write(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False)


class MissingSnsTotalsTest(unittest.TestCase):
    def _fixture(self, profiles, totals, teams=None, team_ids=None):
        tmp = tempfile.mkdtemp(prefix="oshiste-mst-")
        data = os.path.join(tmp, "data")
        _write(os.path.join(data, "idol_team_profiles.json"), {"teams": profiles})
        _write(os.path.join(data, "idol_sns_totals.json"), {"teams": totals})
        _write(os.path.join(data, "idol_teams.json"), {"teams": teams or []})
        if team_ids is not None:
            _write(os.path.join(data, "team_ids.json"), team_ids)
        return tmp

    def test_links_but_not_in_totals_is_caught_and_guarded_teams_separated(self):
        tmp = self._fixture(
            profiles=[
                {"name": "Charlotte", "category": "underground", "base": "大阪",
                 "links": {"x": "https://x.com/Charlote2025", "tiktok": "https://www.tiktok.com/@charlotte_debut0208"}},
                {"name": "ranked_team", "links": {"x": "https://x.com/ranked"}},
                {"name": "방탄소년단", "category": "major", "links": {"x": "https://x.com/bts"}},
                {"name": "youtube_only", "links": {"youtube": "https://www.youtube.com/@yt"}},
                {"name": "no_links", "links": {}},
            ],
            totals=[{"name": "ranked_team", "teamKey": "rankedteam", "x": 100}],
        )
        rep = emst.scan(tmp)
        c = rep["counts"]
        self.assertEqual(c["profilesWithXigTtLinks"], 3)
        self.assertEqual(c["inTotals"], 1)
        self.assertEqual(c["missing"], 1)
        self.assertEqual(c["guarded"], 1)
        self.assertEqual(c["youtubeOnlyProfiles"], 1)
        self.assertEqual(rep["missingNames"], ["Charlotte"])
        self.assertEqual(rep["guardedNames"], ["방탄소년단"])
        item = next(it for it in rep["items"] if it["name"] == "Charlotte")
        self.assertEqual(item["status"], "missing")
        self.assertEqual(item["linkPlatforms"], ["x", "tiktok"])
        self.assertEqual(item["links"]["x"], "https://x.com/Charlote2025")
        guarded = next(it for it in rep["items"] if it["name"] == "방탄소년단")
        self.assertEqual(guarded["status"], "guarded")
        self.assertEqual(guarded["guard"], "kpop")

    def test_tilde_alias_mapped_to_canonical_in_totals_is_not_a_false_positive(self):
        # 〜(U+301C) · ～(U+FF5E) 어느 표기여도 정본 大阪24区ガールズ(합계 있음)로 매핑 → 누락 아님.
        tmp = self._fixture(
            profiles=[
                {"name": "大阪24区ガールズ", "category": "major", "links": {"x": "https://x.com/osaka24girls"}},
                {"name": "大阪24区ガールズ～2027お正月特別編成～", "category": "major",
                 "links": {"x": "https://x.com/osaka24girls"}},
                {"name": "大阪24区ガールズ〜お正月編成〜", "category": "major",
                 "links": {"x": "https://x.com/osaka24girls"}},
            ],
            totals=[{"name": "大阪24区ガールズ", "teamKey": "大阪24区ガールズ", "x": 11377}],
            teams=[
                {"name": "大阪24区ガールズ", "aliases": ["大阪24区ガールズ～2027お正月特別編成～"]},
                {"name": "大阪24区ガールズ〜お正月編成〜", "aliasOf": "大阪24区ガールズ"},
            ],
        )
        rep = emst.scan(tmp)
        self.assertEqual(rep["counts"]["missing"], 0)
        self.assertEqual(rep["counts"]["guarded"], 0)
        self.assertEqual(rep["counts"]["aliasMapped"], 2)
        self.assertEqual(sorted(a["name"] for a in rep["aliasMapped"]),
                         ["大阪24区ガールズ〜お正月編成〜", "大阪24区ガールズ～2027お正月特別編成～"])
        self.assertTrue(all(a["mappedTo"] == "大阪24区ガールズ" for a in rep["aliasMapped"]))

    def test_alias_mapping_from_profiles_aliases_and_team_ids_merged(self):
        tmp = self._fixture(
            profiles=[
                {"name": "本チーム", "aliases": ["別名チーム"], "links": {"instagram": "https://instagram.com/hon"}},
                {"name": "別名チーム", "links": {"instagram": "https://instagram.com/hon"}},
                {"name": "吸収された名前", "links": {"x": "https://x.com/old"}},
            ],
            totals=[{"name": "本チーム", "teamKey": "本チーム", "x": 10, "instagram": 50}],
            team_ids={"teams": [
                {"teamId": "taaaaaa", "key": "本チーム", "name": "本チーム", "status": "active"},
                {"teamId": "tbbbbbb", "key": "吸収された名前", "name": "吸収された名前", "status": "merged",
                 "mergedInto": "taaaaaa"},
            ]},
        )
        rep = emst.scan(tmp)
        self.assertEqual(rep["counts"]["missing"], 0)
        self.assertEqual(rep["counts"]["aliasMapped"], 2)
        mapped = {a["name"]: a["mappedTo"] for a in rep["aliasMapped"]}
        self.assertEqual(mapped["別名チーム"], "本チーム")
        self.assertEqual(mapped["吸収された名前"], "本チーム")

    def test_alias_duplicate_candidate_is_reported_separately_not_missing(self):
        tmp = self._fixture(
            profiles=[
                {"name": "Charlotte", "links": {"x": "https://x.com/Charlote2025"}},
                {"name": "Charlotte(関西アイドル)", "links": {"x": "https://x.com/Charlotte_ljus_"}},
            ],
            totals=[{"name": "Charlotte", "teamKey": "charlotte", "x": 6137}],
        )
        rep = emst.scan(tmp)
        self.assertEqual(rep["counts"]["missing"], 0)
        self.assertEqual(rep["counts"]["aliasDuplicateCandidates"], 1)
        self.assertEqual(rep["aliasDuplicateCandidates"][0]["name"], "Charlotte(関西アイドル)")
        self.assertEqual(rep["aliasDuplicateCandidates"][0]["candidateOf"], "Charlotte")

    def test_run_writes_json_to_targets_and_is_idempotent(self):
        tmp = self._fixture(
            profiles=[{"name": "Charlotte", "links": {"x": "https://x.com/Charlote2025"}}],
            totals=[],
        )
        rep = emst.run(tmp, emit=False)
        out = os.path.join(tmp, "data", "targets", "missing_sns_totals.json")
        self.assertTrue(os.path.exists(out))
        self.assertEqual(rep["_changed"], ["missing_sns_totals.json"])
        saved = json.load(open(out, encoding="utf-8"))
        self.assertEqual(saved["counts"]["missing"], 1)
        rep2 = emst.run(tmp, emit=False)
        self.assertEqual(rep2["_changed"], [])

    def test_live_repo_report_shape_and_known_teams(self):
        """실데이터 스모크 — Charlotte · Love U 는 반영 후 누락이 아니어야 한다(회귀)."""
        rep = emst.scan(ROOT)
        c = rep["counts"]
        self.assertGreater(c["profilesWithXigTtLinks"], 0)
        self.assertGreater(c["inTotals"], 0)
        self.assertEqual(c["missing"], len(rep["missingNames"]))
        self.assertNotIn("Charlotte", rep["missingNames"])
        self.assertNotIn("Love U", rep["missingNames"])
        self.assertNotIn("Love U", rep["guardedNames"])


if __name__ == "__main__":
    unittest.main()
