"""2027-01-02 오시스테 DB 교통정리 Phase 1 — 불변 teamId 레지스트리 회귀 테스트.

- teamId = "t" + base32(sha1(normKey))[:6] — 정규화 키에서만 유도(표기 차이로 신원이 갈라지지 않는다).
- 한 번 발급한 teamId 는 다시 계산하지 않는다(불변) · 충돌 0 · 파생 teamId ⊆ data/team_ids.json.
- 파생 파일(8종)의 모든 레코드에 teamId 가 복사돼 있고, merged(별칭) 키는 정본 teamId 로 해석된다.
"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import team_ids as T  # noqa: E402
import build_team_ids  # noqa: E402
import check_team_ids  # noqa: E402


class TeamIdHashTests(unittest.TestCase):
    def test_deterministic_hash_and_design_examples(self):
        # 설계안 §4 Phase 1 실측 예시 그대로
        self.assertEqual(T.team_id_for_key(T.norm_key("SAI²Rium")), "tcd27sa")
        self.assertEqual(T.team_id_for_key(T.norm_key("SAI ²Rium")), "tcd27sa")
        self.assertEqual(T.team_id_for_key(T.norm_key("W.ダブルヴィー")), "tfzkhve")
        self.assertEqual(T.team_id_for_key(T.norm_key("乃木坂46")), "t34zcpp")
        self.assertEqual(T.team_id_for_key(T.norm_key("姫野リオ")), "tvy5ehm")
        self.assertEqual(T.team_id_for_key(T.norm_key("えまにゃす")), "t4cgmyl")
        self.assertEqual(T.team_id_for_key(T.norm_key("松山あおい")), "tachooz")
        self.assertEqual(T.team_id_for_key(T.norm_key("＋tic color")), "toqx4fy")
        # 표기만 다른 이름 → 같은 normKey → 같은 teamId
        self.assertEqual(T.norm_key("SAI ²Rium"), T.norm_key("SAI²Rium"))
        self.assertEqual(T.norm_key("＋tic color"), T.norm_key("+ticcolor"))
        for key in ("sai2rium", "wダブルヴィー", "乃木坂46", "ticcolor"):
            self.assertRegex(T.team_id_for_key(key), T.TEAM_ID_RE)

    def test_allocate_extends_hash_on_collision(self):
        # 6자 해시가 이미 쓰이면 1글자 늘려 충돌을 피한다(결정적).
        key = "alpha"
        six = T.team_id_for_key(key, 6)
        got = T.allocate_team_id(key, {six})
        self.assertEqual(len(got), 8)
        self.assertTrue(got.startswith(T.team_id_for_key(key, 7)))
        self.assertNotIn(got, {six})


class RegistryDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg_doc = T.load_registry(str(ROOT))
        cls.reg = T.load(str(ROOT))
        cls.ids = {e["teamId"] for e in cls.reg_doc["teams"]}
        cls.by_key = {e["key"]: e for e in cls.reg_doc["teams"]}

    def test_registry_exists_and_shape(self):
        self.assertIsNotNone(self.reg_doc, "data/team_ids.json 이 있어야 한다")
        self.assertEqual(self.reg_doc["schema"], 1)
        self.assertEqual(self.reg_doc["count"], len(self.reg_doc["teams"]))
        self.assertGreaterEqual(self.reg_doc["count"], 5000)
        self.assertRegex(self.reg_doc["generatedAt"], r"^\d{4}-\d{2}-\d{2}T")

    def test_team_ids_unique_and_well_formed(self):
        ids = [e["teamId"] for e in self.reg_doc["teams"]]
        self.assertEqual(len(ids), len(set(ids)), "teamId 중복 0")
        for tid in ids:
            self.assertRegex(tid, T.TEAM_ID_RE)
        keys = [e["key"] for e in self.reg_doc["teams"]]
        self.assertEqual(len(keys), len(set(keys)), "key 중복 0")

    def test_no_hash_collision_over_all_keys(self):
        # 레지스트리 키 전수에 대해 6자 해시 충돌 0(설계안 실측: 6자 0건)
        six = [T.team_id_for_key(k, 6) for k in self.by_key]
        self.assertEqual(len(six), len(set(six)))

    def test_key_equals_norm_of_name_or_alias(self):
        for e in self.reg_doc["teams"]:
            names = [e.get("name") or ""] + list(e.get("aliases") or [])
            self.assertTrue(any(T.norm_key(n) == e["key"] for n in names if n), (e["teamId"], e["key"]))

    def test_display_name_canonical_is_profile_master(self):
        # SAI ²Rium(프로필) ↔ SAI²Rium(idol_teams) — 정본 표시명은 프로필 이름, 다른 표기는 aliases 로 흡수
        e = self.by_key["sai2rium"]
        self.assertEqual(e["name"], "SAI ²Rium")
        self.assertIn("SAI²Rium", e.get("aliases") or [])
        self.assertEqual(e["status"], "active")
        self.assertEqual(e["teamId"], "tcd27sa")

    def test_profile_only_and_merged_statuses(self):
        # 姫野リオ·えまにゃす — 프로필엔 있고 idol_teams 행이 없음(sns_totals 에만) → profile_only
        for name in ("姫野リオ", "えまにゃす"):
            self.assertEqual(self.by_key[name]["status"], "profile_only", name)
        # 별칭 행(aliasOf)은 merged + mergedInto(정본 teamId)
        merged = [e for e in self.reg_doc["teams"] if e["status"] == "merged"]
        self.assertGreater(len(merged), 500)
        for e in merged:
            self.assertIn(e["mergedInto"], self.ids)
            self.assertNotIn(e.get("mergedInto"), (e["teamId"],))
        # らん(W.) → W.ダブルヴィー(tfzkhve) 로 해석
        lan = self.by_key.get(T.norm_key("らん(W.)"))
        self.assertIsNotNone(lan)
        self.assertEqual(lan["status"], "merged")
        self.assertEqual(self.reg.resolve_team_id(lan["key"]), "tfzkhve")
        self.assertEqual(self.reg.resolve_team_id("wダブルヴィー"), "tfzkhve")

    def test_protected_flag_is_boolean_only(self):
        for e in self.reg_doc["teams"]:
            if "protected" in e:
                self.assertIs(e["protected"], True)
                self.assertNotIn("privacyNotice", e, "보호 안내 내용은 레지스트리에 싣지 않는다")
        self.assertTrue(any(e.get("protected") for e in self.reg_doc["teams"]))

    def test_resolve_cycle_safe(self):
        doc = {"teams": [
            {"teamId": "taaaaaa", "key": "a", "status": "merged", "mergedInto": "tbbbbbb"},
            {"teamId": "tbbbbbb", "key": "b", "status": "merged", "mergedInto": "taaaaaa"},
        ]}
        reg = T.Registry(doc)
        self.assertIn(reg.resolve_team_id("a"), {"taaaaaa", "tbbbbbb"})

    def test_invariant_check_passes_on_live_data(self):
        r = check_team_ids.check(str(ROOT))
        self.assertEqual(r["violations"], [], r["violations"][:10])
        self.assertTrue(r["ok"])
        self.assertGreaterEqual(r["derived_checked"], 10)

    def test_every_idol_teams_row_has_team_id(self):
        teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        rows = teams_doc["teams"]
        self.assertGreater(len(rows), 5000)
        for row in rows:
            self.assertRegex(str(row.get("teamId") or ""), T.TEAM_ID_RE, row.get("name"))
            want = self.reg.resolve_team_id(T.norm_key(row["name"]))
            self.assertEqual(row["teamId"], want, row["name"])

    def test_derived_files_carry_team_id_and_keep_team_key(self):
        for name, pkey in (("idol_member_followers.json", ("teams", "members")),
                           ("idol_sns_totals.json", ("teams",)),
                           ("team_videos.json", ("teams",)),
                           ("idol_rookies.json", ("events",))):
            doc = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
            for p in pkey:
                for rec in doc[p]:
                    self.assertIn("teamId", rec, "%s %s" % (name, p))
                    self.assertIn("teamKey", rec, "%s %s" % (name, p))
                    self.assertEqual(rec["teamId"], self.reg.resolve_team_id(T.norm_key(rec["teamKey"])), name)
        for name in ("team_social.json", "team_cheki_prices.json", "anniversary_team_perf.json"):
            doc = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
            for k, rec in doc["teams"].items():
                self.assertEqual(rec["teamId"], self.reg.resolve_team_id(T.norm_key(k)), (name, k))

    def test_today_snapshot_has_team_id_legacy_snapshots_untouched(self):
        snap_dir = ROOT / "data" / "follower_snapshots"
        for path in sorted(snap_dir.glob("*.json")):
            snap = json.loads(path.read_text(encoding="utf-8"))
            need = T.snapshot_needs_team_id(snap, path.stem)
            sample_m = next(iter(snap["members"].values()))
            if need:
                self.assertIn("teamId", sample_m, path.name)
            elif path.stem < T.SNAPSHOT_TEAMID_FROM:
                self.assertNotIn("teamId", sample_m, path.name)


class RebuildTests(unittest.TestCase):
    """재실행 멱등 · 새 키는 해시 발급 · 기존 teamId 불변 · 사라진 키는 retired."""

    def _facts(self, names_sources):
        facts = {}
        for key, (name, sources) in names_sources.items():
            facts[key] = {"names": {"idol_teams": name} if "idol_teams" in sources else {"profiles": name},
                          "aliases": [], "aliasOf": "", "nameKo": "", "protected": False,
                          "sources": list(sources)}
        return facts

    def test_rebuild_is_idempotent_and_keeps_issued_ids(self):
        prev = {"k1": {"teamId": "tzzzzzz", "key": "k1", "name": "K1", "status": "active", "sources": ["idol_teams"]}}
        facts = self._facts({"k1": ("K1", ["idol_teams"])})
        doc1, changed1 = build_team_ids.build_document(str(ROOT), facts=facts, prev=prev)
        self.assertEqual(doc1["teams"][0]["teamId"], "tzzzzzz", "기존 teamId 는 다시 계산하지 않는다")
        self.assertEqual(doc1["teams"][0]["status"], "active")

    def test_new_key_gets_hash_and_missing_prev_becomes_retired(self):
        prev = {"gone": {"teamId": "tgggggg", "key": "gone", "name": "Gone", "status": "active", "sources": ["idol_teams"]}}
        facts = self._facts({"newkey": ("NewKey", ["idol_teams"])})
        doc, _ = build_team_ids.build_document(str(ROOT), facts=facts, prev=prev)
        by = {e["key"]: e for e in doc["teams"]}
        self.assertEqual(by["newkey"]["teamId"], T.team_id_for_key("newkey"))
        self.assertEqual(by["gone"]["status"], "retired", "사라진 키도 teamId 를 유지한다")
        self.assertEqual(by["gone"]["teamId"], "tgggggg")

    def test_merged_alias_row_resolves_to_canonical(self):
        prev = {"canon": {"teamId": "tcanona", "key": "canon", "name": "Canon", "status": "active", "sources": ["idol_teams"]}}
        # 실데이터 파일이 영향을 주지 않도록 최소 facts 로만 검증한다.
        facts = {
            "canon": {"names": {"idol_teams": "Canon", "profiles": "Canon"}, "aliases": [], "aliasOf": "",
                      "nameKo": "", "protected": False, "sources": ["idol_teams", "profiles"]},
            "aliasrow": {"names": {"idol_teams": "ALIAS (Canon)"}, "aliases": [], "aliasOf": "Canon",
                         "nameKo": "", "protected": False, "sources": ["idol_teams"]},
        }
        doc, _ = build_team_ids.build_document(str(ROOT), facts=facts, prev=prev)
        reg = T.Registry(doc)
        by = {e["key"]: e for e in doc["teams"]}
        self.assertEqual(by["aliasrow"]["status"], "merged")
        self.assertEqual(by["aliasrow"]["mergedInto"], "tcanona")
        self.assertEqual(reg.resolve_team_id("aliasrow"), "tcanona")

    def test_stamp_records_keeps_key_field_and_inserts_after(self):
        reg = T.Registry({"teams": [{"teamId": "tabcdef", "key": "x", "status": "active"}]})
        rows = [{"name": "X", "teamKey": "x", "v": 1}, {"name": "Y", "teamKey": "unknown", "v": 2}]
        n = T.stamp_records(rows, reg, "teamKey")
        self.assertEqual(n, 1)
        self.assertEqual(list(rows[0].keys()), ["name", "teamKey", "teamId", "v"])
        self.assertNotIn("teamId", rows[1], "레지스트리에 없는 키는 건드리지 않는다")
        self.assertEqual(T.stamp_records(rows, reg, "teamKey"), 0, "멱등")

    def test_backfill_is_noop_on_current_data(self):
        reg = T.load(str(ROOT))
        res = build_team_ids.stamp_derived_files(str(ROOT), reg, dry_run=True)
        self.assertTrue(res, "파생 파일을 하나 이상 찾아야 한다")
        self.assertEqual({k: v for k, v in res.items() if v}, {}, "이미 teamId 가 다 붙어 있으면 0건")


if __name__ == "__main__":
    unittest.main()
