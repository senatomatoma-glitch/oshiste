"""2027-01-02 DB 교통정리 Phase 2 — idol_member_sns → memberProfiles URL 자동 동기화 회귀 테스트.

- 빈 칸만 채운다(이미 값 있으면 절대 덮지 않음 · 다르면 conflicts 로만).
- 가드: 팀 보호(hidePhotosAndMemberX·privacyNotice) · 멤버/팀 excludeFromRanking·excludeFromPromotion ·
  K-POP·비아이돌 팀 · REMOVED_HANDLES · sns_not_found · URL 형식.
- 실데이터: 누락 455 → 0 (오늘 `란` 사고의 구조적 0건).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import member_sns_url_sync as S  # noqa: E402


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class SyntheticPlanTests(unittest.TestCase):
    def _docs(self):
        profiles = {"teams": [
            {"name": "チームA", "memberProfiles": [
                {"name": "あい", "xUrl": "https://x.com/a_x", "photo": "assets/teams/a.webp"},
                {"name": "まい", "xUrl": "https://x.com/m_x",
                 "instagramUrl": "https://www.instagram.com/m_other/",
                 "tiktokUrl": "https://www.tiktok.com/@m_keep"},
                {"name": "りお", "xUrl": "https://x.com/r_x", "tiktokUrl": "https://www.tiktok.com/@rio_keep"},
                {"name": "そら", "tiktokUrl": "https://www.tiktok.com/@sora_tt"},
                {"name": "つき", "xUrl": "https://x.com/t_x"},
                {"name": "はる", "xUrl": "https://x.com/h_x"},
            ]},
            {"name": "保護チーム", "privacyNotice": {"ja": "x"}, "memberProfiles": [
                {"name": "ぴよ", "xUrl": "https://x.com/p_x"},
            ]},
            {"name": "除外チーム", "excludeFromRanking": True, "memberProfiles": [
                {"name": "えっくす", "xUrl": "https://x.com/e_x"},
            ]},
            {"name": "케이팝팀", "memberProfiles": [  # K-POP(한글 팀명)
                {"name": "케이", "xUrl": "https://x.com/k_x"},
            ]},
        ]}
        sns = {"members": [
            {"handle": "a_x", "x": 100, "instagram": 500, "tiktok": None,
             "instagramUrl": "https://www.instagram.com/a_ig/?igsh=zzz", "tiktokUrl": "https://www.tiktok.com/@a_tt"},
            {"handle": "m_x", "x": 100, "instagram": 300, "tiktok": 200,
             "instagramUrl": "https://www.instagram.com/m_new/",
             "tiktokUrl": "https://www.tiktok.com/@m_tt"},
            {"handle": "r_x", "x": 100, "instagram": None, "tiktok": 900,
             "instagramUrl": "https://www.instagram.com/r_ig/",
             "tiktokUrl": "https://www.tiktok.com/@rio_other"},
            {"handle": "sora_tt", "x": 10, "instagram": 20, "tiktok": 30,
             "instagramUrl": "https://www.instagram.com/sora_ig/", "tiktokUrl": "https://www.tiktok.com/@sora_tt"},
            {"handle": "t_x", "x": 10, "instagram": 44, "tiktok": None,
             "instagramUrl": "https://www.instagram.com/t_ig/", "tiktokUrl": "https://www.tiktok.com/@t_tt"},
            {"handle": "h_x", "x": 10, "instagram": 77, "tiktok": None,
             "instagramUrl": "https://www.instagram.com/dead_link/"},      # sns_not_found
            {"handle": "p_x", "x": 10, "instagram": 88, "tiktok": None,
             "instagramUrl": "https://www.instagram.com/p_ig/"},
            {"handle": "e_x", "x": 10, "instagram": 99, "tiktok": None,
             "instagramUrl": "https://www.instagram.com/e_ig/"},
            {"handle": "k_x", "x": 10, "instagram": 55, "tiktok": None,
             "instagramUrl": "https://www.instagram.com/k_ig/"},
        ]}
        not_found = {"member": {"instagram": ["https://www.instagram.com/dead_link/"], "tiktok": []}}
        return profiles, sns, not_found

    def test_fill_only_empty_and_guard(self):
        profiles, sns, nf = self._docs()
        rep, fills = S.plan(profiles, sns, nf, removed_handles={"removed_one"})
        filled = {(f["member"], f["platform"]): f["url"] for f in fills}
        # 빈 칸만 채운다 — IG 는 추적 쿼리(igsh) 뗀 정규형
        self.assertEqual(filled[("あい", "instagram")], "https://www.instagram.com/a_ig/")
        self.assertEqual(filled[("つき", "instagram")], "https://www.instagram.com/t_ig/")
        # X 핸들이 없어도 TikTok URL 로 조인 → IG 빈 칸을 채운다
        self.assertEqual(filled[("そら", "instagram")], "https://www.instagram.com/sora_ig/")
        # tiktok 값이 null 이면 URL 이 있어도 넣지 않는다(nullValueUrls 로만)
        self.assertNotIn(("あい", "tiktok"), filled)
        self.assertNotIn(("つき", "tiktok"), filled)
        self.assertEqual(rep["nullValueUrls"], 3)  # あい TT · つき TT · りお IG(값 null + URL 있음)
        # 이미 값이 있으면 덮지 않는다 — 다르면 충돌로만 리포트(まい IG·TT · りお TT)
        self.assertEqual({(c["member"], c["platform"]) for c in rep["conflicts"]},
                         {("まい", "instagram"), ("まい", "tiktok"), ("りお", "tiktok")})
        # そら TT 는 프로필 값 == 레코드 값 → 채우지도 충돌하지도 않는다
        self.assertNotIn(("そら", "tiktok"), filled)
        # 가드 — 보호 팀 · 제외 팀 · K-POP · sns_not_found
        reasons = {(s["member"], s["platform"]): s["reason"] for s in rep["skipped"]}
        self.assertEqual(reasons[("ぴよ", "instagram")], "team_protected")
        self.assertEqual(reasons[("えっくす", "instagram")], "team_excludeFromRanking")
        self.assertEqual(reasons[("케이", "instagram")], "team_kpop")
        self.assertEqual(reasons[("はる", "instagram")], "sns_not_found")
        self.assertEqual(rep["filled"], {"instagram": 3, "tiktok": 0})
        self.assertEqual(rep["rows"], 3)

    def test_removed_handle_and_invalid_url_are_skipped(self):
        profiles = {"teams": [{"name": "チームB", "memberProfiles": [
            {"name": "れむ", "xUrl": "https://x.com/removed_one"},
            {"name": "ばっど", "xUrl": "https://x.com/bad_x"},
        ]}]}
        sns = {"members": [
            {"handle": "removed_one", "x": 1, "instagram": 5, "tiktok": None,
             "instagramUrl": "https://www.instagram.com/removed_one/"},
            {"handle": "bad_x", "x": 1, "instagram": 6, "tiktok": None,
             "instagramUrl": "https://example.com/not_instagram"},
        ]}
        rep, fills = S.plan(profiles, sns, {"member": {}}, removed_handles={"removed_one"})
        self.assertEqual(fills, [])
        self.assertEqual({s["reason"] for s in rep["skipped"]}, {"removed_handle", "invalid_url"})

    def test_member_level_exclude_is_skipped(self):
        profiles = {"teams": [{"name": "チームC", "memberProfiles": [
            {"name": "きっず", "xUrl": "https://x.com/kid_x", "excludeFromRanking": True},
        ]}]}
        sns = {"members": [{"handle": "kid_x", "x": 1, "instagram": 9, "tiktok": None,
                            "instagramUrl": "https://www.instagram.com/kid_ig/"}]}
        rep, fills = S.plan(profiles, sns, {"member": {}}, removed_handles=set())
        self.assertEqual(fills, [])
        self.assertEqual(rep["skipped"][0]["reason"], "member_excludeFromRanking")

    def test_apply_is_idempotent_and_inserts_in_field_order(self):
        profiles, sns, nf = self._docs()
        rep, fills = S.plan(profiles, sns, nf, removed_handles=set())
        n = S.apply_fills(profiles, fills)
        self.assertEqual(n, 3)  # あい · そら · つき
        a = profiles["teams"][0]["memberProfiles"][0]
        self.assertEqual(list(a.keys())[:3], ["name", "xUrl", "instagramUrl"])
        self.assertEqual(a["instagramUrl"], "https://www.instagram.com/a_ig/")
        # そら — tiktokUrl 뒤에 instagramUrl (정규 필드 순서)
        sora = profiles["teams"][0]["memberProfiles"][3]
        self.assertEqual(list(sora.keys()), ["name", "tiktokUrl", "instagramUrl"])
        # 이미 값이 있는 まい 는 그대로 — 충돌은 덮지 않는다
        mai = profiles["teams"][0]["memberProfiles"][1]
        self.assertEqual(mai["instagramUrl"], "https://www.instagram.com/m_other/")
        self.assertEqual(mai["tiktokUrl"], "https://www.tiktok.com/@m_keep")
        rep2, fills2 = S.plan(profiles, sns, nf, removed_handles=set())
        self.assertEqual(rep2["rows"], 0, "멱등 — 채운 뒤 다시 돌리면 빈 칸 0")
        self.assertEqual(rep2["conflicts"], rep["conflicts"], "충돌은 그대로 리포트만")

    def test_run_dry_then_apply_writes_only_when_changed(self):
        profiles, sns, nf = self._docs()
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "data"
            d.mkdir()
            (d / "idol_team_profiles.json").write_text(
                json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
            (d / "idol_member_sns.json").write_text(
                json.dumps(sns, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "sns_not_found.json").write_text(json.dumps(nf), encoding="utf-8")
            before = (d / "idol_team_profiles.json").read_text(encoding="utf-8")
            dry = S.run(tmp, apply=False)
            self.assertFalse(dry["changed"])
            self.assertEqual(dry["rows"], 3)
            self.assertEqual((d / "idol_team_profiles.json").read_text(encoding="utf-8"), before)
            ap = S.run(tmp, apply=True)
            self.assertTrue(ap["changed"])
            self.assertEqual(ap["missingAfter"], 0)
            again = S.run(tmp, apply=True)
            self.assertFalse(again["changed"], "두 번째 실행은 파일을 다시 쓰지 않는다")


class LiveDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = _load("data/idol_team_profiles.json")
        cls.sns = _load("data/idol_member_sns.json")
        cls.nf = _load("data/sns_not_found.json")

    def test_no_missing_url_left_in_live_data(self):
        rep, fills = S.plan(self.profiles, self.sns, self.nf)
        self.assertEqual(rep["rows"], 0, "실측>0 인데 memberProfiles 에 URL 이 빈 칸인 행이 0 이어야 한다")
        self.assertEqual(fills, [])
        self.assertEqual(rep["skippedCount"], 0)

    def test_conflicts_are_reported_not_overwritten(self):
        rep, _ = S.plan(self.profiles, self.sns, self.nf)
        # 2027-01-03 P2: Hi-Fi GIRLs PROJECT osaka Morpho(중복 프로필) 如月 桃花 충돌은 프로필 병합으로 사라져 3→2
        self.assertGreaterEqual(len(rep["conflicts"]), 2)
        by_member = {(c["team"], c["member"]): c for c in rep["conflicts"]}
        # 프로필 값 유지(레코드 값으로 덮지 않았다)
        self.assertEqual(by_member[("グットクルー", "星月れみな")]["profileUrl"],
                         "https://www.tiktok.com/@remina_minicrew")
        for c in rep["conflicts"]:
            team = next(t for t in self.profiles["teams"] if t.get("name") == c["team"])
            m = next(x for x in team["memberProfiles"] if x.get("name") == c["member"])
            self.assertEqual(m["tiktokUrl"], c["profileUrl"])

    def test_ran_incident_fixed(self):
        # W.ダブルヴィー らん(@w_ran__ · TT 125,900) — memberProfiles 에 tiktokUrl 이 붙었다.
        team = next(t for t in self.profiles["teams"] if t.get("name") == "W.ダブルヴィー")
        m = next(x for x in team["memberProfiles"] if x.get("name") == "らん")
        self.assertEqual(m.get("tiktokUrl"), "https://www.tiktok.com/@w_ran__")
        self.assertEqual(m.get("xUrl"), "https://x.com/w_ran__")
        rec = next(r for r in self.sns["members"] if r["handle"] == "w_ran__")
        self.assertEqual(rec["tiktok"], 125900)

    def test_protected_teams_have_no_blank_measured_url(self):
        # 보호 팀(privacyNotice·hidePhotosAndMemberX) 멤버도 "실측>0 인데 URL 빈 칸" 이 남아 있지 않다
        # (스킵 0 — 채울 후보 자체가 없다). 가드가 없었다면 채워졌을 행이 남아 있지 않음을 확인한다.
        rep, _ = S.plan(self.profiles, self.sns, self.nf)
        self.assertEqual(rep["skippedCount"], 0)
        for t in self.profiles["teams"]:
            if not (t.get("privacyNotice") or t.get("hidePhotosAndMemberX") is True):
                continue
            for m in t.get("memberProfiles") or []:
                h = S.handle_from_x_url(m.get("xUrl"))
                rec = next((r for r in self.sns["members"] if r.get("handle") == h), None) if h else None
                if not rec:
                    continue
                for plat, field in (("instagram", "instagramUrl"), ("tiktok", "tiktokUrl")):
                    val = rec.get(plat)
                    if isinstance(val, int) and val > 0 and not m.get(field):
                        self.fail("보호 팀 멤버에 빈 URL 이 남음: %s %s %s" % (t.get("name"), m.get("name"), plat))


if __name__ == "__main__":
    unittest.main()
