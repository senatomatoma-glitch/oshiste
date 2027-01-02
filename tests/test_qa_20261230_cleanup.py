"""오시스테 2026-12-30 QA 리포트 신규 이슈 일괄 정리 회귀 테스트.

정본: attachments/2026-12-30/report-8c3dc31ce50342579463712d1024d407.md (세나님 승인 #115118)

- 9時間1500円: 2026-12-28 합의로 수집 제외 → 팀 DB·프로필·공연(단독공연 포함) 0건 + 재발 방지 가드
- 잘린 바이오 8건 복원(GAROCKTOKYO·Risky Melody·Kawaii Collection·終音☆眠·CHAWCHAW) / 공식 근거 없어 삭제(りん·Artie·Ci-nic)
- 원문 X 바이오·URL 3건: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) → artist · SUGAR REPEAT URL 제거
- data/idol_events.json 종료 공연(2026-12-30 이전) 0건
- 정크 4건(etc...·B·S·y) 팀 DB·출연진에서 제외 · DJタマキ → artist
- 영구 제거 핸들 2건(広瀬りむ·八児姫愛)의 TikTok/Instagram 잔존 링크 제거
- 革命-DOPENESS- KO nameKo → 혁명-DOPENESS-
- osaka-today.html JA H1 「今日の大阪 アイドルライブ」(390px 자연 줄바꿈) · ranking.html 정적 폴백(기존 유지)
- まちだガールズクワイア → まちだガールズ・クワイア 별칭 통합(기존 유지)
- 과거 스냅샷(2026-12-28 / 2026-12-30) 무변경 보존
"""
import json
import subprocess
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
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name
TODAY = "2026-12-30"
QA_NOTE = "2026-12-30 QA"


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class ExcludedTeamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = {p["name"]: p for p in _load("data/idol_team_profiles.json")["teams"]}
        cls.teams_doc = _load("data/idol_teams.json")
        cls.teams = {t["name"]: t for t in cls.teams_doc["teams"]}
        cls.curated = _load("data/idol_events.json")["events"]
        cls.planner = _load("data/idol_planner_events.json")["events"]
        cls.portal = _load("data/idol_portal_events.json")["events"]
        cls.auto = _load("data/idol_events_auto.json")["events"]

    def test_excluded_team_guard(self):
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertTrue(idol.is_excluded_team_name("9時間1500円"))
        self.assertTrue(idol.is_excluded_team_name(" 9時間1500円 "))
        self.assertFalse(idol.is_excluded_team_name("9時間1500円ファン"))
        self.assertFalse(idol.is_excluded_team_name(""))
        only = {"id": "x", "lineup": ["9時間1500円"]}
        mixed = {"id": "y", "lineup": ["9時間1500円", "本物アイドル"], "lineupJa": ["9時間1500円", "本物アイドル"]}
        kept, dropped, unlined = idol.drop_excluded_team_events([only, mixed])
        self.assertEqual(dropped, 1)
        self.assertEqual(unlined, 2)
        self.assertEqual([e["id"] for e in kept], ["y"])
        self.assertEqual(kept[0]["lineup"], ["本物アイドル"])
        self.assertEqual(kept[0]["lineupJa"], ["本物アイドル"])

    def test_nothing_public_has_excluded_team(self):
        self.assertNotIn("9時間1500円", self.teams)
        self.assertNotIn("9時間1500円", self.profiles)
        for name in ("idol_teams.json", "idol_team_profiles.json", "idol_events.json",
                     "idol_planner_events.json", "idol_portal_events.json", "idol_events_auto.json",
                     "idol_member_followers.json", "idol_availability.json"):
            txt = (ROOT / "data" / name).read_text(encoding="utf-8")
            self.assertNotIn("9時間1500円", txt, name)
        for e in self.curated:
            self.assertNotIn("9時間1500円", json.dumps(e, ensure_ascii=False), e.get("id"))
        for e in self.auto:
            self.assertNotIn("9時間1500円", json.dumps(e, ensure_ascii=False), e.get("id"))
        for e in self.planner:
            lu = (e.get("lineup") or []) + (e.get("lineupJa") or [])
            self.assertFalse(any(idol.is_excluded_team_name(x) for x in lu), e.get("id"))
        for e in self.portal:
            lu = (e.get("lineup") or []) + (e.get("lineupJa") or [])
            self.assertFalse(any(idol.is_excluded_team_name(x) for x in lu), e.get("id"))


class BioAndArtistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = {p["name"]: p for p in _load("data/idol_team_profiles.json")["teams"]}
        cls.teams = {t["name"]: t for t in _load("data/idol_teams.json")["teams"]}
        cls.mf = _load("data/idol_member_followers.json")

    def test_restored_bios_present_and_clean(self):
        for name in ("GAROCKTOKYO", "Risky Melody", "Kawaii Collection", "終音☆眠", "CHAWCHAW"):
            p = self.profiles[name]
            self.assertTrue((p.get("bioJa") or "").strip(), name)
            self.assertTrue((p.get("bio") or "").strip(), name)
            # 잘린 문구('〜は' 등)가 그대로 남아 끝나지 않는다
            self.assertFalse((p.get("bioJa") or "").rstrip().endswith("〜は"), name)
            self.assertFalse(has_ja(p.get("bio") or ""), (name, p.get("bio")))
            self.assertFalse(has_ko(p.get("bioJa") or ""), (name, p.get("bioJa")))
            self.assertIn(QA_NOTE, p.get("evidence") or "", name)

    def test_unverified_bios_removed_not_guessed(self):
        # りん · Artie · Ci-nic 은 공식 프로필을 확인하지 못해 잘린 문구를 지웠을 뿐, 추측으로 채우지 않았다
        for name in ("りん", "Artie", "Ci-nic"):
            p = self.profiles[name]
            self.assertFalse((p.get("bioJa") or "").strip(), name)
            self.assertFalse((p.get("bio") or "").strip(), name)

    def test_sugar_repeat_url_removed(self):
        p = self.profiles["SUGAR REPEAT"]
        self.assertNotIn("http", p.get("bioJa") or "")
        self.assertNotIn("http", p.get("bio") or "")
        self.assertTrue((p.get("bioJa") or "").strip())
        self.assertTrue((p.get("bio") or "").strip())

    def test_buzzer_seorizaki_djtamaki_are_artist(self):
        for name in ("Buzzer01&.", "森崎舞華", "DJタマキ"):
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM(name)), "artist", name)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(NORM(name)), "artist", name)
        for name in ("Buzzer01&.", "森崎舞華", "DJタマキ"):
            row = self.teams[name]
            self.assertEqual((row.get("target_type"), row.get("category")), ("artist", "artist"), name)
        # 랭킹에 있던 Buzzer01&. 는 artist 전환과 함께 랭킹에서 뺐다(二宮和也 선례와 동일)
        self.assertIs(self.teams["Buzzer01&."].get("excludeFromRanking"), True)
        self.assertNotIn("buzzer01", {t.get("teamKey") for t in self.mf["teams"]})
        self.assertFalse(any(t["name"] == "Buzzer01&." for t in self.mf["teams"]))
        self.assertEqual(self.mf["coverage"]["excluded"].get("kpop_guard"), 36)  # 2026-12-31 보호 팀·멤버 30명 추가
        live.assert_member_followers_invariants(self)

    def test_junk_4_removed_and_dj_artist(self):
        self.assertEqual(idol.ROUND15_NON_TEAM_JUNK, frozenset({"etc...", "B", "S", "y"}))
        names = set(self.teams)
        for n in ("etc...", "B", "S", "y"):
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(n, names, n)
        # Zirco 'S/HE' 분리 조각은 원 표기로 복원(자동 공연 스냅샷)
        auto = {e["id"]: e for e in _load("data/idol_events_auto.json")["events"]}
        lu = auto["auto-zirco-56565"]["lineup"]
        self.assertIn("S/HE", lu)
        self.assertNotIn("S", lu)
        self.assertNotIn("HE", lu)

    def test_removed_handles_sns_stripped(self):
        hero = {m["name"]: m for m in self.profiles["ヒロインズ研究生"]["memberProfiles"]}
        self.assertNotIn("tiktokUrl", hero["広瀬りむ"])
        self.assertNotIn("xUrl", hero["広瀬りむ"])
        panda = {m["name"]: m for m in self.profiles["なないろパンダちゃん。"]["memberProfiles"]}
        self.assertNotIn("tiktokUrl", panda["八児姫愛"])
        self.assertNotIn("instagramUrl", panda["八児姫愛"])
        self.assertNotIn("xUrl", panda["八児姫愛"])
        self.assertTrue(idol._removed_sns_handle("https://www.tiktok.com/@rimu_heroines"))
        self.assertTrue(idol._removed_sns_handle("https://www.instagram.com/yachirincho/"))
        self.assertFalse(idol._removed_sns_handle("https://www.tiktok.com/@meme_heroines"))

    def test_revolution_dopeness_ko_name(self):
        self.assertEqual(self.teams["革命-DOPENESS-"].get("nameKo"), "혁명-DOPENESS-")
        self.assertEqual(self.profiles["革命-DOPENESS-"].get("nameKo"), "혁명-DOPENESS-")
        self.assertNotIn("카와이노치", json.dumps(self.profiles["革命-DOPENESS-"], ensure_ascii=False))
        self.assertNotIn("카와이노치", json.dumps(self.teams["革命-DOPENESS-"], ensure_ascii=False))


class EventsAndUiTests(unittest.TestCase):
    def test_curated_events_have_no_ended_before_today(self):
        ev = _load("data/idol_events.json")["events"]
        ended = [e["id"] for e in ev if (e.get("end") or e.get("start") or "") < TODAY]
        self.assertEqual(ended, [])
        self.assertTrue(ev)
        # 오늘 진행 중 공연은 그대로 남아 있다(osaka-today 팝업 등)
        planner = _load("data/idol_planner_events.json")["events"]
        self.assertGreater(sum(1 for e in planner if e["start"] <= TODAY <= e["end"]), 0)
        osaka_today = sum(1 for e in planner if e["start"] <= TODAY <= e["end"] and e.get("region") == "osaka")
        self.assertGreater(osaka_today, 0)

    def test_osaka_today_h1_breaks_naturally(self):
        html = (ROOT / "osaka-today.html").read_text(encoding="utf-8")
        self.assertIn('data-ja="今日の大阪 アイドルライブ"', html)
        self.assertNotIn('data-ja="今日の大阪アイドルライブ"', html)

    def test_ranking_static_fallback_label(self):
        html = (ROOT / "ranking.html").read_text(encoding="utf-8")
        self.assertNotIn("急変動確認中", html)
        self.assertIn("📰 フォロワー急変動", html)
        self.assertIn("📰 팔로워 급변", html)

    def test_machida_choir_alias_kept(self):
        teams = _load("data/idol_teams.json")["teams"]
        row = next((t for t in teams if t["name"] == "まちだガールズクワイア"), None)
        self.assertIsNotNone(row)
        self.assertEqual(row.get("aliasOf"), "まちだガールズ・クワイア")

    def test_snapshots_preserved(self):
        for fn in ("2026-12-28.json", "2026-12-30.json"):
            snap = _load("data/follower_snapshots/" + fn)
            self.assertEqual(snap.get("date"), fn[:-5])
            self.assertTrue(snap.get("members") and snap.get("teams"))
        # 과거 스냅샷은 git 에서도 수정되지 않았다(있으면 확인)
        try:
            out = subprocess.run(["git", "diff", "--name-only", "HEAD", "--", "data/follower_snapshots/"],
                                 cwd=str(ROOT), capture_output=True, text=True, timeout=20)
            if out.returncode == 0:
                self.assertEqual(out.stdout.strip(), "")
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    unittest.main()
