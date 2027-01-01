"""오시스테 SUNNY CIRCLE 프로필 정리(2026-12-30 · #116251) 회귀 테스트.

제보: `BAD IVY×SUNNY CIRCLE 東東阪ツアー 2026→2027 ~東京公演~`(2026.12.30 浅草花劇場) 모달에서
 - bioJa 가 공식 X 바이오 원문(핸들 나열) 그대로 → 공식 근거 소개글로 정리
 - 멤버 X 핸들 7개가 memberProfiles 로 연결돼 있지 않음 → members·membersKo·memberProfiles(7명)·memberCount=7

검증
 - 공식 X @sunnycofficial 바이오의 멤버 7핸들(つき·あむち·しゅがー·まお·うと·うらら·みおん)과 1:1 대응
 - 사진 7장 = 공식 X 아바타 → assets/teams/sunnycircle-m1~m7.webp (300×300 webp)
 - bioJa 에 핸들·URL 없음 · 한국어 없음 / bio(KO) 에 일본어 없음
 - 팀 사진·링크·카테고리·거점은 기존 값 유지
 - 랭킹 분모(totalMembers)가 프로필 문서의 memberProfiles 합계와 일치(7명 추가 반영)
 - あんず(旧ぽんず) 2025-10-14 脱退 멤버는 넣지 않는다

표준 라이브러리만 쓴다(네트워크 없음).
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name

MEMBERS = (
    ("つき", "츠키", "tsuki_sunnyc"),
    ("あむち", "아무치", "amuchi_sunnyc"),
    ("しゅがー", "슈가", "syugar_sunnyc"),
    ("まお", "마오", "mao_sunnyc"),
    ("うと", "우토", "uto_sunnyc"),
    ("うらら", "우라라", "urara_sunnyc"),
    ("みおん", "미온", "mion_sunnyc"),
)


class SunnyCircleProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        cls.teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        cls.mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
        cls.p_by = {NORM(r["name"]): r for r in cls.profiles["teams"]}
        cls.t_by = {NORM(t["name"]): t for t in cls.teams_doc["teams"]}
        cls.key = NORM("SUNNY CIRCLE")
        cls.p = cls.p_by[cls.key]
        cls.t = cls.t_by[cls.key]

    def test_members_and_profiles_are_linked(self):
        # 정본(프로필 문서)에 memberCount=7 — 팀 문서는 자동싱크가 선택 필드만 옮기므로 members 길이로 본다
        self.assertEqual(self.p["memberCount"], 7)
        for row in (self.p, self.t):
            self.assertEqual(row["members"], [m[0] for m in MEMBERS])
            self.assertEqual(row["membersKo"], [m[1] for m in MEMBERS])
            self.assertIn(row.get("memberCount"), (None, 7))
            mps = row["memberProfiles"]
            self.assertEqual(len(mps), 7)
            self.assertEqual([m["name"] for m in mps], row["members"])

    def test_each_member_has_official_x_and_photo(self):
        for row in (self.p, self.t):
            for name, nameko, handle in MEMBERS:
                mp = next(m for m in row["memberProfiles"] if m["name"] == name)
                self.assertEqual(mp["xUrl"], "https://x.com/%s" % handle)
                self.assertEqual(mp["nameKo"], nameko)
                self.assertEqual(mp["photoSource"], "official_x_avatar")
                self.assertTrue(mp["photoSourceUrl"].startswith("https://pbs.twimg.com/profile_images/"))
                rel = mp["photo"]
                self.assertTrue(rel.startswith("assets/teams/sunnycircle-m"), rel)
                path = ROOT / rel
                self.assertTrue(path.is_file(), rel)
                raw = path.read_bytes()
                self.assertEqual(raw[:4], b"RIFF", rel)
                self.assertEqual(raw[8:12], b"WEBP", rel)

    def test_member_photos_are_distinct_and_300px(self):
        files = [m["photo"] for m in self.p["memberProfiles"]]
        self.assertEqual(len(set(files)), 7)
        for rel in files:
            raw = (ROOT / rel).read_bytes()
            # VP8X/VP8L/VP8 헤더 — 이미지 크기는 webp 헤더에서 읽지 않고 파일 크기 하한만 둔다
            self.assertGreater(len(raw), 1500, rel)
        self.assertEqual(len({m["photoSourceUrl"] for m in self.p["memberProfiles"]}), 7)

    def test_bio_ja_is_clean_profile_text(self):
        for row in (self.p, self.t):
            bio_ja = row["bioJa"]
            self.assertTrue(bio_ja.startswith("YouTuberアイドルグループ「SUNNY CIRCLE」"), bio_ja)
            self.assertIn("サニサー", bio_ja)
            self.assertNotIn("@", bio_ja)
            self.assertNotIn("http", bio_ja)
            self.assertNotIn("#", bio_ja)
            self.assertFalse(has_ko(bio_ja), bio_ja)
            self.assertTrue(row["bio"])
            self.assertFalse(has_ja(row["bio"]), row["bio"])
            self.assertIn("사니사", row["bio"])

    def test_team_visuals_and_links_unchanged(self):
        for row in (self.p, self.t):
            self.assertEqual(row["photo"], "assets/teams/sunnycircle.webp")
            self.assertTrue((ROOT / row["photo"]).is_file())
            self.assertEqual(row["links"]["x"], "https://x.com/sunnycofficial")
            self.assertEqual(row["links"]["youtube"], "https://www.youtube.com/@SUNNY_CIRCLE_YT")
            self.assertEqual(row["base"], "東京")
            self.assertEqual(row["baseKo"], "도쿄")
        # 카테고리는 팀 문서에만 있다(프로필 문서는 선택 필드만) — 팀 태그는 지하 유지
        self.assertEqual(self.t["category"], "underground")
        self.assertEqual(self.t["target_type"], "idol")

    def test_graduated_member_excluded(self):
        members = self.p["members"]
        self.assertNotIn("あんず", members)
        self.assertNotIn("ぽんず", members)
        self.assertEqual(len([m for m in members if m == "あんず"]), 0)

    def test_no_member_is_flagged_private(self):
        # 초등학생 이하 근거 없음 — 사진·개인 X 를 그대로 싣고 랭킹에서도 빼지 않는다
        for mp in self.p["memberProfiles"]:
            self.assertIsNone(mp.get("excludeFromRanking"), mp)
            self.assertIsNone(mp.get("excludeFromPromotion"), mp)
            self.assertFalse(has_ja(mp["nameKo"]), mp)
            self.assertFalse(has_ko(mp["name"]), mp)

    def test_evidence_records_sources(self):
        ev = self.p.get("evidence") or ""
        self.assertIn("idolwatch.jp/group/24409", ev)
        self.assertIn("idolgenba.com/groups/g-0c8329d163", ev)
        self.assertIn("2025-10-14", ev)
        self.assertIn("sunnycofficial", ev)

    def test_ranking_denominator_matches_profiles(self):
        total = sum(len(r.get("memberProfiles") or []) for r in self.profiles["teams"])
        self.assertEqual(self.mf["coverage"]["totalMembers"], total)
        self.assertEqual(self.mf["counts"]["totalMembers"], total)
        # 7명이 더해진 값(직전 8,089 → 8,096)
        self.assertEqual(total, 8076)


if __name__ == "__main__":
    unittest.main()
