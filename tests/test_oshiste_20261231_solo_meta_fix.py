"""2026-12-31 아이미 QA 파트 B(#119142) 남은 P1 데이터 정리 회귀 테스트.

- 1인(솔로) 팀 소개 문구: members/memberProfiles 가 실제 1명이고 bioJa 에 1인 근거
  (現在1人で活動中 · メンバー1人 · 1人組アイドルグループ)가 있을 때만 アイドルグループ → ソロアイドル.
  (2026-12-31 기준 178팀 = 힌트 175 + 공식 확인 3(残響カノン · 津崎真希 · Bless Orchestra))
- 오치환 방지: 다인조 그룹인데 멤버 1명만 DB 에 있는 팀(bae<3 · CoCoRo学園 · 千愛ももこ)은 건드리지 않는다.
- 메타 행 정리: 衣装：羊コーデ · 東京アイドル劇場（アイゲキ） · お目当て無し → 프로필·팀 DB·출연진(lineup)·검색에서 제거 + 재유입 필터.
- オープニングアクト：BLUE DAYS CLUB → 정규 팀 BLUE DAYS CLUB 접두사 정리(별칭 매핑 유지).
"""
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import ticket_performer_parse as tp  # noqa: E402

SOLO_HINT_RE = re.compile(r"現在1人で活動中|メンバー1人|1人組アイドルグループ")
META_ROWS = ("衣装：羊コーデ", "東京アイドル劇場（アイゲキ）", "お目当て無し")
SKIPPED_GROUPS = ("bae<3", "CoCoRo学園", "千愛ももこ")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _mcount(row):
    return len(idol._profile_member_names(row))


class SoloBioDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = _load("data/idol_team_profiles.json")["teams"]
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.p_by = {p["name"]: p for p in cls.profiles}
        cls.t_by = {}
        for t in cls.teams:
            cls.t_by.setdefault(t["name"], t)

    def test_profiles_no_solo_hint_group_mismatch_left(self):
        bad = [p["name"] for p in self.profiles
               if _mcount(p) == 1 and "アイドルグループ" in (p.get("bioJa") or "")
               and SOLO_HINT_RE.search(p.get("bioJa") or "")]
        self.assertEqual(bad, [])

    def test_teams_no_solo_hint_group_mismatch_left(self):
        bad = [t["name"] for t in self.teams
               if _mcount(t) == 1 and "アイドルグループ" in (t.get("bioJa") or "")
               and SOLO_HINT_RE.search(t.get("bioJa") or "")]
        self.assertEqual(bad, [])
        # 1인 팀 표시 소개에 「現在1人で活動中」와 「アイドルグループ」가 같이 남은 행도 0
        for t in self.teams:
            if _mcount(t) == 1 and t.get("bioJa"):
                self.assertIsNone(re.search(r"アイドルグループ。?現在1人で活動中", t["bioJa"]), t["name"])

    def test_converted_examples_ja(self):
        expect = {
            "月雲さくら": "月雲さくらは大阪府を拠点に活動するソロアイドル。",
            "卯月ひなみ": "卯月ひなみは大阪府を拠点に活動するソロアイドル。",
            "ちっぽけほのか": "ちっぽけほのかは大阪府を拠点に活動するソロアイドル。",
            "早乙女麗那": "早乙女麗那は東京都を拠点に活動するソロアイドル。",
            "AMLS": "東京都を拠点に活動するソロアイドルAMLS（アマルス、旧amuLse）。メンバーは水緒みみ。",
            "Lily scall": "東京都を中心に活動するソロアイドル。",
            "残響カノン": "残響カノンは東京都を拠点に活動するソロアイドル。",
            "津崎真希": "津崎真希は東京都を中心に活動するソロアイドル。",
            "Bless Orchestra": "東京都を中心に活動する、バイオリンボーカルのソロアイドル。",
        }
        for name, want in expect.items():
            self.assertEqual(self.p_by[name].get("bioJa"), want, "profile " + name)
            self.assertEqual(self.t_by[name].get("bioJa"), want, "team " + name)
            self.assertNotIn("アイドルグループ", self.t_by[name].get("bioJa") or "", name)

    def test_converted_examples_ko(self):
        self.assertEqual(self.t_by["AMLS"].get("bio"),
                         "도쿄를 거점으로 활동하는 1인 솔로 아이돌 AMLS(아마루스, 구 amuLse). 멤버는 미즈오 미미 1명.")
        self.assertEqual(self.t_by["Lily scall"].get("bio"), "도쿄도를 거점으로 활동하는 1인 솔로 아이돌.")
        self.assertEqual(self.t_by["Bless Orchestra"].get("bio"),
                         "도쿄도를 거점으로 바이올린 보컬이 이끄는 솔로 아이돌.")
        for name in ("AMLS", "Lily scall", "Bless Orchestra"):
            self.assertNotIn("아이돌 그룹", self.t_by[name].get("bio") or "", name)

    def test_skipped_multi_member_groups_untouched(self):
        for name in SKIPPED_GROUPS:
            for label, row in (("profile", self.p_by[name]), ("team", self.t_by[name])):
                bio = row.get("bioJa") or ""
                self.assertIn("アイドルグループ", bio, "%s %s" % (label, name))
                self.assertNotIn("ソロアイドル", bio, "%s %s" % (label, name))
            self.assertEqual(self.p_by[name].get("bioJa"), self.t_by[name].get("bioJa"), name)

    def test_converted_counts(self):
        solo_teams = [t for t in self.teams if "ソロアイドル" in (t.get("bioJa") or "")]
        solo_profiles = [p for p in self.profiles if "ソロアイドル" in (p.get("bioJa") or "")]
        self.assertGreaterEqual(len(solo_teams), 175)
        self.assertGreaterEqual(len(solo_profiles), 220)


class SoloBioHelperTests(unittest.TestCase):
    def test_ja_helper_patterns(self):
        f = idol.solo_idol_bio_ja
        self.assertEqual(f("〇〇は東京都を拠点に活動するアイドルグループ。現在1人で活動中。"),
                         "〇〇は東京都を拠点に活動するソロアイドル。")
        self.assertEqual(f("〇〇は2026年結成、東京都を拠点に活動するアイドルグループ。現在1人で活動中。"),
                         "〇〇は2026年結成、東京都を拠点に活動するソロアイドル。")
        self.assertEqual(f("〇〇は東京都を拠点に活動するアイドルグループ。ひとことで言うと「世界旅行」。現在1人で活動中。"),
                         "〇〇は東京都を拠点に活動するソロアイドル。ひとことで言うと「世界旅行」。")
        self.assertEqual(f("東京都を中心に活動するかわいい・王道系のアイドルグループ。メンバー1人。"),
                         "東京都を中心に活動するかわいい・王道系のソロアイドル。")
        self.assertEqual(f("東京都を拠点に活動する1人組アイドルグループAMLS。メンバーは水緒みみ。"),
                         "東京都を拠点に活動するソロアイドルAMLS。メンバーは水緒みみ。")
        # 1인 근거가 없으면(다인조 그룹 소개 등) 그대로 둔다
        self.assertEqual(f("〇〇は東京都を拠点に活動するアイドルグループ。現在3人で活動中。"),
                         "〇〇は東京都を拠点に活動するアイドルグループ。現在3人で活動中。")
        self.assertEqual(f("CoCoRo学園は群馬県のご当地アイドルグループ。現在は白鳥さきが中心となって活動している。"),
                         "CoCoRo学園は群馬県のご当地アイドルグループ。現在は白鳥さきが中心となって活動している。")
        self.assertEqual(f(""), "")

    def test_ko_helper_patterns(self):
        f = idol.solo_idol_bio_ko
        self.assertEqual(f("도쿄도를 거점으로 활동하는 아이돌 그룹. 멤버 1명."),
                         "도쿄도를 거점으로 활동하는 1인 솔로 아이돌.")
        self.assertEqual(f("도쿄를 거점으로 활동하는 1인 아이돌 그룹 AMLS(아마루스, 구 amuLse). 멤버는 미즈오 미미 1명."),
                         "도쿄를 거점으로 활동하는 1인 솔로 아이돌 AMLS(아마루스, 구 amuLse). 멤버는 미즈오 미미 1명.")
        self.assertEqual(f("3D 아이돌 그룹 '아마이 유메'의 녹색 담당으로 활동한다."),
                         "3D 아이돌 그룹 '아마이 유메'의 녹색 담당으로 활동한다.")

    def test_solo_idol_bio_only_for_one_member(self):
        hint = "〇〇は東京都を拠点に活動するアイドルグループ。現在1人で活動中。"
        one = {"members": ["〇〇"], "memberProfiles": [{"name": "〇〇"}]}
        two = {"members": ["〇〇", "△△"], "memberProfiles": [{"name": "〇〇"}, {"name": "△△"}]}
        self.assertEqual(idol.solo_idol_bio(hint, True, one), "〇〇は東京都を拠点に活動するソロアイドル。")
        self.assertEqual(idol.solo_idol_bio(hint, True, two), hint)
        self.assertEqual(idol.solo_idol_bio("〇〇は東京都を拠点に活動するソロアイドル。", True, one),
                         "〇〇は東京都を拠点に活動するソロアイドル。")

    def test_build_teams_doc_normalizes_generated_solo_bio(self):
        ev = {"id": "ev-solo-1", "cat": "chika", "artist": "テストソロ", "lineup": [],
              "start": "2027-01-03", "end": "2027-01-03"}
        profiles = {
            idol._norm_name("テストソロ"): {
                "name": "テストソロ",
                "bioJa": "テストソロは東京都を拠点に活動するアイドルグループ。現在1人で活動中。",
                "members": ["テストソロ"], "memberProfiles": [{"name": "テストソロ"}],
            },
            idol._norm_name("テスト3人"): {
                "name": "テスト3人",
                "bioJa": "テスト3人は東京都を拠点に活動するアイドルグループ。現在3人で活動中。",
                "members": ["A", "B", "C"], "memberProfiles": [{"name": "A"}, {"name": "B"}, {"name": "C"}],
            },
        }
        ev2 = dict(ev, id="ev-solo-2", artist="テスト3人")
        doc, _ = idol.build_teams_doc([ev, ev2], profiles, datetime.datetime(2026, 12, 31, 9, 0))
        by = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(by["テストソロ"]["bioJa"], "テストソロは東京都を拠点に活動するソロアイドル。")
        self.assertEqual(by["テスト3人"]["bioJa"], "テスト3人は東京都を拠点に活動するアイドルグループ。現在3人で活動中。")

    def test_sync_team_profiles_reuses_same_rule(self):
        try:  # Oshiste Sheet Sync CI 는 requests·Pillow 미설치 → 이 테스트만 건너뜁니다(다른 테스트는 stdlib 만 사용).
            import sync_team_profiles as stp
        except ImportError as exc:
            self.skipTest("sync_team_profiles deps missing: %s" % exc)
        self.assertEqual(stp._solo_idol_bio_ja("月雲さくらは大阪府を拠点に活動するアイドルグループ。現在1人で活動中。"),
                         "月雲さくらは大阪府を拠点に活動するソロアイドル。")
        self.assertEqual(stp._solo_idol_bio_ja("〇〇は東京都を拠点に活動するアイドルグループ。現在2人で活動中。"),
                         "〇〇は東京都を拠点に活動するアイドルグループ。現在2人で活動中。")


class MetaRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = _load("data/idol_team_profiles.json")["teams"]
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.portal_text = (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8")
        cls.planner_text = (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8")
        cls.chunk_text = "\n".join(p.read_text(encoding="utf-8")
                                   for p in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")))

    def test_filters_registered(self):
        for name in META_ROWS:
            self.assertIn(name, idol.ROUND24_NON_TEAM_JUNK, name)
            self.assertIn(name, idol.NON_TEAM_NAME_EXACT, name)
            self.assertTrue(idol.is_placeholder_team_name(name), name)
            self.assertTrue(tp.is_noise_performer(name), name)

    def test_costume_prefix_is_meta(self):
        self.assertTrue(tp.is_noise_performer("衣装：来年の干支 羊コーデ"))
        self.assertTrue(idol.is_placeholder_team_name("衣装：来年の干支 羊コーデ"))
        # 실제 팀명은 걸리지 않는다
        self.assertFalse(tp.is_noise_performer("チームA"))
        self.assertFalse(idol.is_placeholder_team_name("タイトル未定"))

    def test_removed_from_profiles_and_teams(self):
        pnames = {p.get("name") for p in self.profiles}
        tnames = {t.get("name") for t in self.teams}
        for name in META_ROWS:
            self.assertNotIn(name, pnames, name)
            self.assertNotIn(name, tnames, name)

    def test_removed_from_public_portal_planner_and_chunks(self):
        for name in META_ROWS:
            self.assertNotIn(name, self.portal_text, "portal " + name)
            self.assertNotIn(name, self.planner_text, "planner " + name)
            self.assertNotIn(name, self.chunk_text, "chunk " + name)

    def test_strip_placeholder_lineup_drops_meta_rows(self):
        ev = {"lineup": ["ゆとりん", "東京アイドル劇場（アイゲキ）", "お目当て無し", "衣装：羊コーデ"],
              "search": "ゆとりん 東京アイドル劇場（アイゲキ） お目当て無し 衣装：羊コーデ"}
        self.assertTrue(idol.strip_placeholder_lineup(ev))
        self.assertEqual(ev["lineup"], ["ゆとりん"])
        for name in META_ROWS:
            self.assertNotIn(name, ev["search"])


class OpeningActMetaTests(unittest.TestCase):
    def test_team_clean_strips_opening_act_prefix(self):
        self.assertEqual(idol._team_clean("オープニングアクト：BLUE DAYS CLUB"), "BLUE DAYS CLUB")
        self.assertEqual(idol._team_clean("オープニングアクト: テストチーム"), "テストチーム")
        self.assertEqual(idol._team_clean("O.A.：テストチーム"), "テストチーム")
        self.assertEqual(idol._team_clean("BLUE DAYS CLUB"), "BLUE DAYS CLUB")

    def test_blue_days_club_is_canonical_team_not_meta_row(self):
        teams = _load("data/idol_teams.json")["teams"]
        names = [t["name"] for t in teams]
        self.assertNotIn("オープニングアクト：BLUE DAYS CLUB", names)
        row = next(t for t in teams if t["name"] == "BLUE DAYS CLUB")
        self.assertEqual(len(row.get("members") or []), 8)
        self.assertIn("現在8人で活動中", row.get("bioJa") or "")
        # 별칭 매핑은 유지(라운드8) — 정규 팀으로 흡수
        self.assertEqual(idol.TEAM_ALIASES.get("オープニングアクト：BLUE DAYS CLUB"), "BLUE DAYS CLUB")

    def test_auto_snapshot_has_no_opening_act_prefix(self):
        auto = _load("data/idol_events_auto.json")
        for ev in auto.get("events") or []:
            for x in (ev.get("lineup") or []) + (ev.get("lineupJa") or []):
                self.assertNotIn("オープニングアクト：", str(x), ev.get("id") or "")


if __name__ == "__main__":
    unittest.main()
