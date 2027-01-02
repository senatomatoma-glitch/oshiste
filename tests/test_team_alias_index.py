# -*- coding: utf-8 -*-
"""team_alias_index.json — 출연 칩 랭킹 배지 별칭 인덱스 (2027-01-02 배지 누락 수정)."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import idol_teams_web as itw  # noqa: E402
import team_ids  # noqa: E402


class TeamAliasIndexTest(unittest.TestCase):
    def test_alias_rows_and_aliases_map_to_canonical_normalized_key(self):
        doc = {"generatedAt": "2027-01-02T22:00:00+09:00", "teams": [
            {"name": "大阪24区ガールズ", "aliases": ["大阪24区ガールズ～2027お正月特別編成～"]},
            {"name": "大阪24区ガールズ〜お正月編成〜", "aliasOf": "大阪24区ガールズ"},
            {"name": "Charlotte", "aliases": ["Charlotte(関西アイドル)"]},
        ]}
        idx = itw.build_team_alias_index(doc)
        al = idx["aliases"]
        canon = team_ids.norm_key("大阪24区ガールズ")
        self.assertEqual(al[team_ids.norm_key("大阪24区ガールズ～2027お正月特別編成～")], canon)
        self.assertEqual(al[team_ids.norm_key("大阪24区ガールズ〜お正月編成〜")], canon)
        # 〜(U+301C) 와 ～(U+FF5E) 는 NFKC 정규화 후 같은 키다
        self.assertEqual(team_ids.norm_key("大阪24区ガールズ～お正月編成～"), team_ids.norm_key("大阪24区ガールズ〜お正月編成〜"))
        self.assertEqual(al[team_ids.norm_key("Charlotte(関西アイドル)")], team_ids.norm_key("Charlotte"))
        self.assertEqual(idx["count"], 3)
        self.assertNotIn(canon, al)  # 정본 이름 자신은 별칭에 없다

    def test_generated_file_matches_generator_and_has_circuit_aliases(self):
        teams = json.load(open(os.path.join(ROOT, "data", "idol_teams.json"), encoding="utf-8"))
        saved = json.load(open(os.path.join(ROOT, "data", "team_alias_index.json"), encoding="utf-8"))
        fresh = itw.build_team_alias_index(teams)
        self.assertEqual(saved["count"], fresh["count"])
        self.assertEqual(saved["aliases"], fresh["aliases"])
        al = saved["aliases"]
        self.assertEqual(al.get(team_ids.norm_key("大阪24区ガールズ～2027お正月特別編成～")),
                         team_ids.norm_key("大阪24区ガールズ"))
        for k, v in al.items():
            self.assertNotEqual(k, v, "self alias: " + k)

    def test_alias_index_covers_circuit_chip_names(self):
        saved = json.load(open(os.path.join(ROOT, "data", "team_alias_index.json"), encoding="utf-8"))
        al = saved["aliases"]
        followers = json.load(open(os.path.join(ROOT, "data", "idol_member_followers_web.json"), encoding="utf-8"))
        keys = set()
        for t in followers.get("teams") or []:
            for nm in (t.get("name"), t.get("teamKey")):
                if nm:
                    keys.add(team_ids.norm_key(nm))
        for chip in ("大阪24区ガールズ～2027お正月特別編成～",):
            canon = al.get(team_ids.norm_key(chip))
            self.assertIn(canon, keys, chip + " 가 정본 랭킹 팀으로 이어져야 한다")


if __name__ == "__main__":
    unittest.main()
