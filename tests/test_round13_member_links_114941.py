"""✨ #114941 (6) — 라운드13 3팀(革命-DOPENESS- 7명 · RoseLeum 5명 · Primera 4명) 멤버 X 핸들 연결 회귀 테스트.

evidence 메모에 적혀 있던 멤버 X 핸들을 members / membersKo / memberProfiles 에 정식 연결했는지,
memberCount 와 인원이 맞는지, 중복·오타가 없는지 확인한다. (프로필 문서 + 팀 DB 둘 다)
"""
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EXPECTED = {
    "革命-DOPENESS-": {
        "handles": ["yua_kkmk", "haru_kkmk", "minato_kkmk", "kenta_kkmk", "satsuki_ax", "taijyu__error", "hiyori__error"],
        "members": ["ゆあ", "はる", "立華みなと", "ケンタ", "さつき", "たいじゅ", "ひより"],
    },
    "RoseLeum": {
        "handles": ["rosematsuri___", "RL__karen", "blackj_mu_too", "blackj__vambi", "ayato_cx"],
        "members": ["まつり", "カレン", "むーと", "ヴァンビ", "あやと"],
    },
    "Primera": {
        "handles": ["Renn_primera", "Riu_primera", "Seikun_primera", "akiki_pm"],
        "members": ["レン", "りう", "星来", "亜輝"],
    },
}
HANGUL = re.compile(r"[\uac00-\ud7a3]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def _load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


class Round13MemberLinksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")

    def _by_name(self, doc):
        return {t["name"]: t for t in doc["teams"] if t.get("name")}

    def test_profiles_have_members_and_member_profiles(self):
        pby = self._by_name(self.prof)
        for name, exp in EXPECTED.items():
            t = pby[name]
            self.assertEqual(t.get("memberCount"), len(exp["handles"]), name + " memberCount")
            self.assertEqual(t.get("members"), exp["members"], name + " members")
            mps = t.get("memberProfiles") or []
            self.assertEqual(len(mps), len(exp["handles"]), name + " memberProfiles")
            self.assertEqual(len(t.get("membersKo") or []), len(exp["handles"]), name + " membersKo")
            self.assertEqual([m["name"] for m in mps], exp["members"], name + " mp names")
            handles = [m.get("xUrl", "").rsplit("/", 1)[-1] for m in mps]
            self.assertEqual([h.lower() for h in handles], [h.lower() for h in exp["handles"]], name + " handles")
            # 중복·오타 방지: 핸들·이름 전부 유일, 이름에 한글 없음, nameKo 에 일본어 없음
            self.assertEqual(len(set(h.lower() for h in handles)), len(handles), name + " duplicate handles")
            self.assertEqual(len(set(exp["members"])), len(exp["members"]), name + " duplicate names")
            for mp, ko in zip(mps, t["membersKo"]):
                self.assertTrue(mp.get("xUrl", "").startswith("https://x.com/"), name + " x url")
                self.assertFalse(HANGUL.search(mp["name"]), name + " name has hangul: " + mp["name"])
                self.assertFalse(JA.search(ko), name + " nameKo has ja: " + ko)
                self.assertTrue(mp.get("photo", "").startswith("assets/teams/"), name + " photo")
                self.assertTrue(os.path.isfile(os.path.join(ROOT, mp["photo"])), name + " photo file " + mp["photo"])
            self.assertIn("#114941", t.get("evidence", ""), name + " evidence tag")

    def test_teams_db_rows_have_same_member_profiles(self):
        tby = self._by_name(self.teams)
        for name, exp in EXPECTED.items():
            t = tby[name]
            self.assertEqual(t.get("members"), exp["members"], name + " teams members")
            self.assertEqual(len(t.get("memberProfiles") or []), len(exp["handles"]), name + " teams mp")
            self.assertEqual([m["name"] for m in t["memberProfiles"]], exp["members"], name + " teams mp names")
            self.assertEqual([m["xUrl"] for m in t["memberProfiles"]],
                             ["https://x.com/" + h for h in exp["handles"]], name + " teams mp xUrl")
            # team-card 모달이 읽는 값: 멤버마다 이름·사진·X 가 있다
            for mp in t["memberProfiles"]:
                self.assertTrue(mp.get("name") and mp.get("photo") and mp.get("xUrl"), name + " mp fields")

    def test_evidence_memo_handles_match_connected_handles(self):
        """evidence 메모에 적힌 핸들 목록(괄호 안 '멤버 계정 N개: @...')과 연결한 핸들이 같은지."""
        pby = self._by_name(self.prof)
        for name, exp in EXPECTED.items():
            ev = pby[name].get("evidence", "")
            listed = re.findall(r"(?:멤버 계정|계정)[^\@]*((?:@[A-Za-z0-9_]+[·\s]*)+)", ev)
            if listed:
                found = [h.lstrip("@").lower() for h in re.findall(r"@[A-Za-z0-9_]+", listed[0])]
                self.assertEqual(found, [h.lower() for h in exp["handles"]], name + " evidence handles")


if __name__ == "__main__":
    unittest.main()
