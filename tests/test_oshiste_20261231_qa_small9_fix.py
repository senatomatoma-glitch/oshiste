"""2026-12-31 소규모 잔여 QA 9종 일괄 정리 — 회귀 테스트.

① ranking.html 하단 idot_team_profiles.json 파일명 노출 제거(KO/JA 자연문)
② Instagram URL 정형화(비www·@·#·추적 쿼리) + clean_instagram_url()/export_sns_targets 가드
③ 정크 정리 — etc... 프로필 제거 · ユニット)/ふぃるすふれっと 조각 팀 제거(괄호 안 '/' 분리 수정)
④ 혼합 3팀(EBiDAN NEXT · ハロプロ研修生 · スタープラネットアイドルアカデミー) 보호 안내 문구 정정
⑤ rookies — G.O.A.T.(1/13)·Lastmira 打ち上げ(1/17) 제외, Lastmira 데뷔(1/16) 유지
⑥ 제외 추천 공연 — 菅原龍平 1/11 · さるハゲロックフェス 1/16 · 123ワンマンフラスタ企画 1/23 정리
⑦ 夢喰NEON 1/22 중복 — 구회장(豊洲PIT) 행 제거, 立川ステージガーデン 행 유지
⑧ 동일 팀 사진 해시 4그룹 점검 — 공식 X 공용 아바타라 유지 + docs/duplicate-team-photos.md 기록
⑨ Cocotte — 초등학생 そら 공개 출처 확정 → 혼합 팀 규칙(そら 개인만 보호, 팀 사진·나머지 멤버 유지) · GLUES 현행 유지
"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import oshiste_rookies as rook  # noqa: E402

NORM = idol._norm_name


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class RankingFooterNoteTests(unittest.TestCase):
    def test_no_internal_filename_in_ranking_html(self):
        html = (ROOT / "ranking.html").read_text(encoding="utf-8")
        self.assertNotIn("idol_team_profiles.json", html)
        m = re.search(r'<p class="note" data-ko="(출처: X 공개 프로필[^"]*)" data-ja="([^"]*)"[^>]*>([^<]*)</p>', html)
        self.assertIsNotNone(m)
        ko, ja, body = m.groups()
        self.assertNotIn("idol_team_profiles", ko + ja + body)
        self.assertIn("오시스테 팀·멤버 프로필 기준", ko)
        self.assertIn("推しステのチーム・メンバープロフィール基準", ja)
        self.assertEqual(body, ko)


class InstagramUrlNormalizeTests(unittest.TestCase):
    def test_sync_clean_instagram_url(self):
        cases = {
            "https://instagram.com/neobreak_official": "https://www.instagram.com/neobreak_official",
            "https://instagram.com/angerme_official/": "https://www.instagram.com/angerme_official/",
            "https://www.instagram.com/@anzu_nyankoneko/": "https://www.instagram.com/anzu_nyankoneko/",
            "https://www.instagram.com/@sugu4nu_o": "https://www.instagram.com/sugu4nu_o",
            "https://www.instagram.com/tsumiki_oinu/#": "https://www.instagram.com/tsumiki_oinu/",
            "https://www.instagram.com/610610_/#": "https://www.instagram.com/610610_/",
            "https://www.instagram.com/yuachan_0e0?igsh=abc": "https://www.instagram.com/yuachan_0e0",
            "https://www.instagram.com/maika_sasaki_/": "https://www.instagram.com/maika_sasaki_/",
            "https://x.com/foo?utm_source=x": "https://x.com/foo?utm_source=x",
        }
        for src, want in cases.items():
            self.assertEqual(idol.clean_instagram_url(src), want, src)

    def test_export_sns_targets_has_same_cleaner(self):
        import export_sns_targets as ex
        self.assertEqual(ex.clean_instagram_url("https://instagram.com/cygt_nao_k"),
                         "https://www.instagram.com/cygt_nao_k")
        self.assertEqual(ex.clean_instagram_url("https://www.instagram.com/asahi_rin61/#"),
                         "https://www.instagram.com/asahi_rin61/")
        self.assertEqual(ex.clean_instagram_url("https://x.com/foo"), "https://x.com/foo")

    def test_deployed_data_has_no_malformed_instagram_url(self):
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json",
                    "data/idol_member_sns.json", "data/idol_sns_totals.json",
                    "data/idol_member_followers.json", "data/team_social.json"):
            txt = (ROOT / rel).read_text(encoding="utf-8")
            for m in re.finditer(r"https?://[A-Za-z0-9.\-]*instagram\.com/[^\s\"'\\,}]*", txt):
                u = m.group(0)
                self.assertNotIn("@", u.split("instagram.com/", 1)[1][:1], (rel, u))
                self.assertNotIn("#", u, (rel, u))
                self.assertNotIn("?", u, (rel, u))
                self.assertTrue(u.startswith("https://www.instagram.com/"), (rel, u))


class JunkCleanupTests(unittest.TestCase):
    def setUp(self):
        self.prof = {t["name"]: t for t in _load("data/idol_team_profiles.json")["teams"]}
        self.teams = {t["name"]: t for t in _load("data/idol_teams.json")["teams"]}

    def test_etc_profile_removed(self):
        self.assertNotIn("etc...", self.prof)
        self.assertNotIn("etc...", self.teams)

    def test_unit_fragment_removed_and_paren_slash_parser(self):
        for name in ("ユニット)", "ふぃるすふれっと (オリジナル ソロ"):
            self.assertNotIn(name, self.prof, name)
            self.assertNotIn(name, self.teams, name)
            self.assertIn(name, idol.NON_TEAM_NAME_EXACT, name)
            self.assertTrue(idol.is_placeholder_team_name(name), name)
        # 2026-12-31 22:29 자동싱크로 포털 라인업 표기가 공백 없는 'ソロ/ユニット' 로 바뀌어 행 이름이 그대로 들어옴(조각 행 없음).
        merged = self.teams.get("ふぃるすふれっと (オリジナル ソロ/ユニット)") or self.teams.get("ふぃるすふれっと (オリジナル ソロ ユニット)")
        self.assertIsNotNone(merged)
        self.assertEqual(merged.get("target_type"), "artist")
        # 괄호 안 '/' 는 나누지 않는다
        self.assertEqual(idol._split_lineup_slashes("A / B / ふぃるすふれっと (オリジナル ソロ / ユニット) / C"),
                         ["A ", " B ", " ふぃるすふれっと (オリジナル ソロ / ユニット) ", " C"])


class MixedTeamNoticeTests(unittest.TestCase):
    OLD_JA = "小学生メンバーのプライバシー保護のため、写真とメンバーのXリンクは掲載していません。"

    def test_mixed_three_teams_text(self):
        pby = {t["name"]: t for t in _load("data/idol_team_profiles.json")["teams"]}
        tby = {t["name"]: t for t in _load("data/idol_teams.json")["teams"]}
        for name in ("EBiDAN NEXT", "ハロプロ研修生", "スタープラネットアイドルアカデミー"):
            for rec in (pby[name], tby[name]):
                self.assertEqual(rec["privacyNotice"]["ja"],
                                 "小学生メンバーのプライバシー保護のため、メンバー個人の写真とXリンクは掲載していません。", name)
                self.assertEqual(rec["privacyNotice"]["ko"],
                                 "초등학생 멤버의 개인정보 보호를 위해 멤버 개인의 사진과 X 링크는 싣지 않습니다.", name)
            self.assertNotEqual(pby[name]["privacyNotice"]["ja"], self.OLD_JA)
        # 별칭 행(Not Found 등)도 같은 문구
        self.assertIn("メンバー個人", tby["Not Found"]["privacyNotice"]["ja"])
        # 초등학생 전원 팀 문구는 그대로
        for name in ("天神娘", "BABY HEART"):
            self.assertEqual(pby[name]["privacyNotice"]["ja"], self.OLD_JA, name)


class RookieExclusionTests(unittest.TestCase):
    def test_goat_and_lastmira_afterparty_removed(self):
        doc = _load("data/idol_rookies.json")
        ids = {e["id"] for e in doc["events"]}
        for eid in ("portal-live-0d5defb29d", "portal-even-fef18c6327"):
            self.assertNotIn(eid, ids, eid)
            self.assertIn(eid, rook._EXCLUDED_ROOKIE_EVENT_IDS, eid)
        # Lastmira 정식 데뷔 라이브(1/16)는 유지
        self.assertIn("portal-even-775f204168", ids)
        # G.O.A.T. 팀·공연 자체는 일반 일정에 유지
        pl = {e["id"]: e for e in _load("data/idol_planner_events.json")["events"]}
        self.assertIn("portal-live-0d5defb29d", pl)


class ExcludedRecommendationEventsTests(unittest.TestCase):
    def test_drop_sets_and_planner(self):
        self.assertIn("portal-tick-a65e321ded", idol.MANUAL_DROP_EVENT_IDS)   # 菅原龍平 弾き語り 1/11
        self.assertIn("portal-tick-1d7ca686de", idol.MANUAL_DROP_EVENT_IDS)   # さるハゲロックフェス 1/16
        self.assertIn("portal-live-0c63f61d76", idol.NON_ADMISSION_DROP_IDS)  # 123ワンマンフラスタ企画 1/23 (カンパ)
        self.assertIn("portal-live-f9d4b2e494", idol.DUPLICATE_EVENT_DROP_IDS) # 夢喰NEON 1/22 豊洲PIT(구회장)
        pl = {e["id"]: e for e in _load("data/idol_planner_events.json")["events"]}
        for eid in ("portal-tick-a65e321ded", "portal-tick-1d7ca686de",
                    "portal-live-0c63f61d76", "portal-live-f9d4b2e494"):
            self.assertNotIn(eid, pl, eid)
            self.assertIn(eid, idol.DROPPED_EVENT_IDS, eid)

    def test_yumekuineon_single_survivor_at_tachikawa(self):
        pl = _load("data/idol_planner_events.json")["events"]
        hits = [e for e in pl if "夢喰NEON" in (str(e.get("artistJa") or "") + str(e.get("artistKo") or ""))
                and str(e.get("start")) == "2027-01-22"]
        self.assertEqual(len(hits), 1, [e["id"] for e in hits])
        ev = hits[0]
        self.assertEqual(ev["id"], "portal-live-a9ecd10198")
        self.assertEqual(ev.get("venueJa"), "立川ステージガーデン")


class DuplicateTeamPhotoTests(unittest.TestCase):
    GROUPS = {
        ("キミイロプロジェクト", "キミイロユース"),
        ("Jewel☆Garden", "Jewel☆Garden-Sprout!!"),
        ("HEROINES SCHOOL A1", "HEROINES SCHOOL A2", "HEROINES SCHOOL A3", "HEROINES SCHOOL B1", "HEROINES SCHOOL C"),
        ("Sugar Lily", "Aether Note", "Daisy Noir"),
    }

    def test_duplicate_photo_groups_are_official_shared_accounts(self):
        pby = {t["name"]: t for t in _load("data/idol_team_profiles.json")["teams"]}
        groups = {}
        for name, t in pby.items():
            ph = t.get("photo") or ""
            if ph.startswith("assets/"):
                f = ROOT / ph
                if f.exists():
                    h = hashlib.sha256(f.read_bytes()).hexdigest()
                    groups.setdefault(h, set()).add(name)
        dups = {frozenset(v) for v in groups.values() if len(v) > 1}
        self.assertEqual(dups, {frozenset(g) for g in self.GROUPS})
        for grp in self.GROUPS:
            xs = {pby[n]["links"]["x"] for n in grp}
            self.assertEqual(len(xs), 1, (grp, xs))
        doc = (ROOT / "docs" / "duplicate-team-photos.md").read_text(encoding="utf-8")
        for n in set().union(*self.GROUPS):
            self.assertIn(n, doc, n)


class CocotteGluesAgeTests(unittest.TestCase):
    def setUp(self):
        self.prof = {t["name"]: t for t in _load("data/idol_team_profiles.json")["teams"]}
        self.teams = {t["name"]: t for t in _load("data/idol_teams.json")["teams"]}

    def test_cocotte_mixed_team_rule(self):
        for rec in (self.prof["Cocotte"], self.teams["Cocotte"]):
            self.assertIsNot(rec.get("hidePhotosAndMemberX"), True)   # 혼합 팀 — 팀 사진 유지
            self.assertIsNot(rec.get("excludeFromRanking"), True)
            self.assertIsNot(rec.get("excludeFromPromotion"), True)
            self.assertTrue(str(rec.get("photo") or "").startswith("assets/teams/cocotte"))
            self.assertIn("メンバー個人", rec["privacyNotice"]["ja"])
            mps = {m["name"]: m for m in rec["memberProfiles"]}
            self.assertEqual(sorted(mps), sorted(["あやか", "まなな", "そら"]))  # 2026-12-31 탈퇴·졸업 정리로 Ruu 제거(공식 X 2026-06-02 졸업 공지)
            sora = mps["そら"]
            self.assertIs(sora.get("excludeFromRanking"), True)
            self.assertIs(sora.get("excludeFromPromotion"), True)
            for k in ("photo", "xUrl", "instagramUrl", "tiktokUrl"):
                self.assertNotIn(k, sora, k)
            # 나머지 멤버는 유지
            self.assertTrue(mps["あやか"].get("xUrl"))
            self.assertTrue(mps["あやか"].get("photo"))

    def test_cocotte_sole_member_excluded_from_ranking(self):
        mf = _load("data/idol_member_followers.json")
        self.assertNotIn("sora201407", {m["handle"] for m in mf["members"]})
        team = next(t for t in mf["teams"] if t["name"] == "Cocotte")
        self.assertTrue(team["partial"])
        self.assertEqual(team["countedMembers"], 2)  # 2026-12-31 Ruu 제거 → あやか·まなな 2명(そら 보호 제외)
        self.assertNotIn("sora201407", json.dumps(team, ensure_ascii=False))
        ms = _load("data/idol_member_sns.json")
        self.assertNotIn("sora201407", {m["handle"] for m in ms["members"]})
        self.assertIn("cocotte1227", {m["handle"] for m in ms["members"]})

    def test_glues_unchanged_no_protection(self):
        # GLUES — 공개 프로필로 전원 중학생 이상 확인(こはたん 2013-03-15 · こころ 2014-01-20 · しおりん 2011-12-20 · りおぴー 2014-02-24)
        for rec in (self.prof["GLUES"], self.teams["GLUES"]):
            self.assertIsNot(rec.get("hidePhotosAndMemberX"), True)
            self.assertIsNot(rec.get("excludeFromRanking"), True)
            self.assertIsNot(rec.get("excludeFromPromotion"), True)
            self.assertNotIn("privacyNotice", rec)
            self.assertTrue(rec.get("photo"))
            mps = rec.get("memberProfiles") or []
            self.assertEqual(len(mps), 4)
            self.assertTrue(all(m.get("photo") and m.get("xUrl") for m in mps))
            self.assertFalse(any(m.get("excludeFromRanking") is True for m in mps))


class KpiRegressionTests(unittest.TestCase):
    def test_coverage_floor_maintained(self):
        teams = _load("data/idol_teams.json")["teams"]
        prof = _load("data/idol_team_profiles.json")["teams"]
        pby = {NORM(t["name"]) for t in prof}
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in pby]
        # 2027-01-01 자정 롤오버 자동싱크: 신규 idol 팀 234개(3,541→3,775) · 커버 3,449 = 91.36%.
        # 팀 목록은 자동싱크마다 늘 수 있다 — missing_profiles 계약 데이터와 정합성으로 확인한다.
        mp = _load("data/targets/missing_profiles.json")
        self.assertEqual(len(idol_teams), mp["totalIdolTeams"])
        self.assertEqual(len(covered), mp["coveredIdolTeams"])
        self.assertEqual(round(len(covered) / len(idol_teams) * 100, 2), mp["coveragePct"])
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 91.3)
        # 2027-01-01 Auto sync(49f0b7d7) 로 百桜えりか 프로필 1건 추가(2,553→2,554) — 하한선만 지킨다.
        self.assertGreaterEqual(len(prof), 2553)

    def test_tiktok_floor_and_kids_hold(self):
        ms = _load("data/idol_member_sns.json")
        live.assert_member_sns_invariants(self)
        xig = [m for m in ms["members"] if m.get("x") is not None and m.get("instagram") is not None]
        with_tt = [m for m in xig if m.get("tiktok") is not None]
        badges = ms["counts"]["badges"]
        self.assertEqual(round(len(with_tt) / len(xig) * 100, 2),
                         round(badges["X+IG+TT"] / (badges["X+IG"] + badges["X+IG+TT"]) * 100, 2))
        pby = {t["name"]: t for t in _load("data/idol_team_profiles.json")["teams"]}
        for kids in ("MADAMADA", "YJC妹組", "奈代るな"):
            self.assertNotIn(kids, pby, kids)
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json"):
            self.assertNotIn("idol-report.com", (ROOT / rel).read_text(encoding="utf-8"), rel)

    def test_vol629_regressions_zero(self):
        # vol.629 정리 — kw-mark 반복 0 · Googleマップ 중복 0 · 公式ページでご確認 중복 0 은 기존 테스트가 지킨다.
        # 여기서는 정리 대상 팀이 다시 생기지 않았는지만 확인한다.
        names = {t["name"] for t in _load("data/idol_teams.json")["teams"]}
        self.assertNotIn("ユニット)", names)
        self.assertNotIn("etc...", names)


if __name__ == "__main__":
    unittest.main()
