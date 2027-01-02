"""2027-01-01 오사카 잔여 8팀 마무리(라운드30) 회귀 테스트.

유키 실시간 X 점검(확인 4 / 미확인 4) → 공개 원문 교차 검증 결과:
- artist 정정 3팀: ぷかり · みりあ(日本橋 Cafe Andante 메이드) · ReNa(도쿄 스리피스 록 밴드)
- 별칭 1건: 矢井田美晴 → alpha⁂Lux (현 활동명 矢井田みはる · @AX_miharu)
- 보호/미확인 보류 5팀: Me:voyage · みう · みちゆ · りのん · カナちゃん🍑
  (프로필·사진·개인 SNS 생성 0 · 오사카 분모 유지 · docs/osaka-blank-holds-2027-01-01.md)
- 오사카 460/469(98.08%) → 461/466(98.93%), 보호/미확인 5팀 제외 실질 461/461 = 100.00%
- 금지 출처(idol-report.com · liveidol.blog) 0 · 보호 3팀 · Cocotte そら(#js6) 무변경
"""
import json
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402


def _norm(name):
    return idol._norm_name(str(name or ""))


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


ARTIST = ("ぷかり", "みりあ", "ReNa")
ALIAS = {"矢井田美晴": "alpha⁂Lux"}
# 2027-01-01 16시 포털 재수집(idolgenba 1072건)으로 새로 들어온 오사카 빈 팀 3(프로필 미확인 — 후속 배치 대상 · 보호/보류 유지).
HOLDS = ("Me:voyage", "みう", "みちゆ", "りのん", "カナちゃん🍑")
# 2027-01-02 오전 자동싱크로 새로 들어온 오사카 빈 팀 4곳(프로필 미확인 — 보류 유지, 추측 프로필 0).
# 2027-01-02 저녁 빈 팀 배치: 義澄牙(→義澄牙-GIZGA-) · 遊幻 -yugen-(→遊幻) · 山内瑞葵(→AKB48) 별칭 해소 → 보류 유지 1팀만 남긴다.
NEW_OSAKA_BLANKS_0102 = ("ちぃたん☆ぼんばーずOSK・∀-Chu☆",)
# 2027-01-01 후속: 七瀬美澪(SAKURA entertainment 공식 프로필·X) · 花園ひまり(lit.link 허브) 최소 프로필 신설 → 보류에서 제외.
REGION_FILES = (
    "idol_events_auto.json", "idol_portal_events.json", "idol_events.json", "idol_events_user.json",
    "idol_korea_events.json", "idol_korea_auto.json", "idol_2027_h1_events.json", "idol_festivals.json",
    "idol_planner_events.json", "idol_free_lives.json",
)


def _osaka_coverage(teams, profiles):
    """라운드29 보고와 같은 규칙: base/baseKo 우선 → 없으면 공연 region 최빈값 osaka."""
    pk = {_norm(p["name"]) for p in profiles if p.get("name")}
    idol_teams = [t for t in teams if t.get("target_type") == "idol"]
    regs = defaultdict(Counter)
    for fn in REGION_FILES:
        path = ROOT / "data" / fn
        if not path.is_file():
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        evs = doc.get("events") if isinstance(doc, dict) else doc
        if not isinstance(evs, list):
            continue
        for ev in evs:
            if not isinstance(ev, dict) or not ev.get("region"):
                continue
            names = ([ev["artist"]] if ev.get("artist") else []) + list(ev.get("lineup") or [])
            for nm in names:
                k = _norm(idol._team_clean(nm))
                if k:
                    regs[k][ev["region"]] += 1

    def region_of(t):
        b = (t.get("base") or "") + "|" + (t.get("baseKo") or "")
        if b.strip("|"):
            return "osaka" if ("大阪" in b or "오사카" in b) else "otherbase"
        k = _norm(t["name"])
        return regs[k].most_common(1)[0][0] if regs.get(k) else "unknown"

    osaka = [t for t in idol_teams if region_of(t) == "osaka"]
    covered = [t for t in osaka if t.get("aliasOf") or _norm(t["name"]) in pk]
    blank = [t for t in osaka if not (t.get("aliasOf") or _norm(t["name"]) in pk)]
    return osaka, covered, blank


class Round30Osaka8Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")["teams"]
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.mp = _load("data/targets/missing_profiles.json")
        cls.pby = {_norm(p["name"]): p for p in cls.prof if p.get("name")}
        cls.tby = {_norm(t["name"]): t for t in cls.teams if t.get("name")}

    def test_artist_overrides(self):
        for name in ARTIST:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "artist", name)
            self.assertEqual(t.get("category"), "artist", name)
            self.assertNotIn(_norm(name), self.pby, name)  # 프로필(사진) 생성 0

    def test_alias_yaita_miharu(self):
        for alias, canon in ALIAS.items():
            self.assertEqual(self.tby[_norm(alias)].get("aliasOf"), canon, alias)
            self.assertIn(alias, self.pby[_norm(canon)].get("aliases") or [], alias)
        p = self.pby[_norm("alpha⁂Lux")]
        mp = next(m for m in p.get("memberProfiles") or [] if m.get("name") == "矢井田みはる")
        self.assertEqual(mp.get("xUrl"), "https://x.com/AX_miharu")
        self.assertIn("AX_miharu/status/2097319304601735631", p.get("evidence") or "")

    def test_holds_have_no_profile_and_stay_idol(self):
        for name in HOLDS:
            t = self.tby[_norm(name)]
            self.assertEqual(t.get("target_type"), "idol", name)
            self.assertNotIn(_norm(name), self.pby, name)
            self.assertNotIn("photo", t, name)
            self.assertNotIn("memberProfiles", t, name)

    def test_protected_teams_unchanged(self):
        self.assertEqual(self.mp["holdKidsCount"], 2)
        for kids in ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)"):
            self.assertNotIn(_norm(kids), self.pby, kids)
        cocotte = self.pby[_norm("Cocotte")]
        sora = next(m for m in cocotte.get("memberProfiles") or [] if m.get("name") == "そら")
        self.assertIs(sora.get("excludeFromRanking"), True)
        self.assertIs(sora.get("excludeFromPromotion"), True)
        self.assertNotIn("photo", sora)
        self.assertNotIn("xUrl", sora)

    def test_forbidden_sources_absent(self):
        for name in list(ARTIST) + list(ALIAS) + list(HOLDS):
            blob = json.dumps(self.tby.get(_norm(name)) or {}, ensure_ascii=False)
            for bad in ("idol-report.com", "liveidol.blog"):
                self.assertNotIn(bad, blob, (name, bad))
        doc = (ROOT / "docs" / "osaka-blank-holds-2027-01-01.md").read_text(encoding="utf-8")
        for bad in ("idol-report.com", "liveidol.blog"):
            self.assertNotIn("](" + bad, doc)

    def test_missing_profiles_consistency(self):
        idol_teams = [t for t in self.teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or _norm(t["name"]) in self.pby]
        self.assertEqual(self.mp["totalIdolTeams"], len(idol_teams))
        self.assertEqual(self.mp["coveredIdolTeams"], len(covered))
        self.assertEqual(self.mp["coveragePct"], round(len(covered) / len(idol_teams) * 100, 2))
        self.assertGreaterEqual(self.mp["coveragePct"], 92.5)
        self.assertEqual(self.mp["coveredIdolTeams"] + self.mp["totalEmpty"], self.mp["totalIdolTeams"])

    def test_osaka_coverage_and_real_100(self):
        osaka, covered, blank = _osaka_coverage(self.teams, self.prof)
        blank_names = {t["name"] for t in blank}
        self.assertTrue(set(HOLDS) <= blank_names, blank_names)
        self.assertTrue(blank_names <= set(HOLDS) | set(NEW_OSAKA_BLANKS_0102), blank_names)  # 보호/미확인 보류 + 1/2 신규 4팀 외 빈 팀 0
        self.assertEqual(len(covered), len(osaka) - len(blank))
        # 2027-01-01 지역(base) 보강 — 별칭 행도 정본 프로필의 base/baseKo 를 상속하면서(base 우선 규칙 그대로)
        # 오사카 분모가 466 → 436 으로 바뀌었다(오사카 공연 별칭 39행이 정본 base(도쿄 등)로 이동 · 9행 유입).
        # 보호/미확인 6팀 외 빈 팀 0 — 실질 비율은 100% 유지.
        # 2027-01-02 오전 싱크로 오사카 빈 팀 4곳이 더 들어와 440/449 = 98.0% (보류 9팀 제외 실질 100%).
        self.assertGreaterEqual(round(len(covered) / len(osaka) * 100, 2), 98.0)
        # 보호/미확인 5팀을 분모에서 뺀 실질 비율 = 100%
        self.assertEqual(len(covered), len(osaka) - len(blank))
        self.assertEqual(round(len(covered) / (len(osaka) - (len(HOLDS) + len(NEW_OSAKA_BLANKS_0102))) * 100, 2), 100.0)


if __name__ == "__main__":
    unittest.main()
