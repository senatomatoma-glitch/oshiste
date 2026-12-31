"""오시스테 SNS 링크 3차 무료 발굴 결과 반영(2026-12-30) 회귀 테스트.

정본: discovered_sns_links_batch3_2026-12-30.json 의 `discovered` 16건
      (verified 10 · medium 6 · review_recommended 2 수동 확인 후 포함)을
      data/idol_team_profiles.json 빈칸에만 반영 (9팀 · YouTube +4 · Instagram +6 · TikTok +6).
- 기존 links.youtube / instagram / tiktok 값은 절대 덮어쓰지 않는다.
- 초등학생 보호 팀(privacyNotice · hidePhotosAndMemberX) · excludeFromRanking ·
  artist/character(비아이돌) · 9時間1500円 무변경.
- 커버리지(프로필 전체 2,451팀): youtube 1,054→1,058 · instagram 965→971 · tiktok 897→903
  · 3종 모두 547→550 · 하나 이상 1,382→1,391.
- 彩羽真矢 YouTube 는 수동 교정된 메인 채널 `https://www.youtube.com/c/mayaayahane` (서브 아님).
- data/targets/* 4파일(summary.json 포함)이 같은 프로필 sha256 기준으로 최신화된다.
- 과거 스냅샷(data/follower_snapshots/2026-12-28.json · 2026-12-30.json) 무변경.
- 수동 확인 2건(彩羽真矢 IG · 宮田愛萌 IG)은 merge(..., include_review_recommended=True) 로만 들어간다.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import merge_discovered_sns_links as msns  # noqa: E402
import export_sns_targets as ex  # noqa: E402

APPLIED_16 = """\
日川茉伊子\ttiktok\thttps://www.tiktok.com/@lamaipo01
山岸理子\tinstagram\thttps://www.instagram.com/riko_yamagishi.official/
田中れいな\ttiktok\thttps://www.tiktok.com/@re_na1111
宮田愛萌\tinstagram\thttps://www.instagram.com/manamomiyata_official/
後藤萌咲\tinstagram\thttps://www.instagram.com/moe_goto0520/
後藤萌咲\ttiktok\thttps://www.tiktok.com/@moe_goto0520
平松可奈子\tyoutube\thttps://www.youtube.com/@11kanaco14
平松可奈子\tinstagram\thttps://www.instagram.com/11kanaco14/
平松可奈子\ttiktok\thttps://www.tiktok.com/@11kanaco14
福本大晴\tyoutube\thttps://www.youtube.com/@taiseifukumoto
福本大晴\tinstagram\thttps://www.instagram.com/taisei.f10/
福本大晴\ttiktok\thttps://www.tiktok.com/@taisei_fukumoto
彩羽真矢\tyoutube\thttps://www.youtube.com/c/mayaayahane
彩羽真矢\tinstagram\thttps://www.instagram.com/chami_444/
彩羽真矢\ttiktok\thttps://www.tiktok.com/@chami_444
ピンク・レディー\tyoutube\thttps://www.youtube.com/@PinkLady_VICTOR
"""

# 수동 확인 후 포함된 2건(review_recommended: true)
MANUAL_REVIEW_2 = (
    ("彩羽真矢", "instagram", "https://www.instagram.com/chami_444/"),
    ("宮田愛萌", "instagram", "https://www.instagram.com/manamomiyata_official/"),
)

# 기존에 있어야 하는 링크(덮어쓰기 금지 확인용)
PRESERVED = {
    "日川茉伊子": {"x": "https://x.com/BLT_maiko313", "official": "https://www.showroom-live.com/jdol_2022_66"},
    "山岸理子": {"x": "https://x.com/yamagishi_riko_"},
    "田中れいな": {"x": "https://x.com/ganbareina11", "official": "https://tanaka-reina.com/"},
    "宮田愛萌": {"x": "https://x.com/manamodesuga"},
    "後藤萌咲": {"x": "https://x.com/moe_goto0520"},
    "平松可奈子": {"x": "https://x.com/kanaco1114", "official": "https://hiramatsukanako.bitfan.id/"},
    "福本大晴": {"x": "https://x.com/Taisei_F10", "official": "https://www.taiseifukumoto.net/"},
    "彩羽真矢": {"x": "https://x.com/chami444"},
    "ピンク・レディー": {"official": "https://www.jvcmusic.co.jp/-/Artist/A000429.html"},
}

SNAPSHOT_SHA = {
    "data/follower_snapshots/2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "data/follower_snapshots/2026-12-30.json": "1e9d4c226a5b3f5824ae2d2900946e6817ba32b1ab597cef56e03552ef3d14fd",
}


class SnsDiscoveryMergeBatch3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        cls.doc = json.loads(cls.raw)
        cls.teams = cls.doc["teams"]
        cls.by_name = {t["name"]: t for t in cls.teams}
        cls.applied = [tuple(line.split("\t")) for line in APPLIED_16.strip().split("\n")]

    def test_16_entries_present(self):
        self.assertEqual(len(self.applied), 16)
        kinds = {k: 0 for k in msns.SNS_KINDS}
        for name, kind, url in self.applied:
            kinds[kind] += 1
            team = self.by_name.get(name)
            self.assertIsNotNone(team, name)
            links = team.get("links") or {}
            self.assertEqual(links.get(kind), url, (name, kind))
        self.assertEqual(kinds, {"youtube": 4, "instagram": 6, "tiktok": 6})

    def test_no_duplicate_targets(self):
        keys = [(n, k) for n, k, _ in self.applied]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len({n for n, _, _ in self.applied}), 9)

    def test_manual_review_two_included(self):
        for name, kind, url in MANUAL_REVIEW_2:
            self.assertEqual(((self.by_name[name].get("links") or {}).get(kind)), url, (name, kind))

    def test_existing_links_preserved_not_overwritten(self):
        for name, expect in PRESERVED.items():
            links = self.by_name[name].get("links") or {}
            for k, u in expect.items():
                self.assertEqual(links.get(k), u, (name, k))

    def test_ayahane_main_channel_not_sub(self):
        links = self.by_name["彩羽真矢"].get("links") or {}
        self.assertEqual(links.get("youtube"), "https://www.youtube.com/c/mayaayahane")
        self.assertNotIn("UCwLRiuJ2oQREUoofIp7tJKg", links.get("youtube", ""))
        self.assertNotIn("UCw1TdQX4nrpqZHbt-gIOakA", links.get("youtube", ""))

    def test_coverage_after_merge(self):
        have = {k: 0 for k in msns.SNS_KINDS}
        all3 = any1 = 0
        for t in self.teams:
            links = t.get("links") or {}
            f = [bool((links.get(k) or "").strip()) if isinstance(links.get(k), str) else False for k in msns.SNS_KINDS]
            for k, x in zip(msns.SNS_KINDS, f):
                have[k] += int(x)
            all3 += int(all(f))
            any1 += int(any(f))
        self.assertGreaterEqual(have["youtube"], 1058)
        self.assertGreaterEqual(have["instagram"], 971)
        self.assertGreaterEqual(have["tiktok"], 903)
        self.assertGreaterEqual(all3, 550)
        self.assertGreaterEqual(any1, 1391)
        self.assertGreaterEqual(len(self.teams), 2451)

    def test_applied_teams_never_protected_or_non_idol(self):
        for name, kind, url in self.applied:
            team = self.by_name[name]
            self.assertFalse(msns.is_protected_team(team), name)
            self.assertFalse(msns.is_non_idol_team(team), name)
            self.assertFalse(msns.is_excluded_team_name(name), name)

    def test_protected_and_excluded_untouched(self):
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", self.raw)
        self.assertEqual((self.by_name["天神娘"].get("links") or {}), {"official": "https://spiral-w.jp/tenjinmusume/"})
        self.assertEqual((self.by_name["BABY HEART"].get("links") or {}), {"x": "https://x.com/TOPMODELSCHOOL2"})
        self.assertEqual((self.by_name["EBiDAN NEXT"].get("links") or {}), {"official": "https://ebidan.com/", "x": "https://x.com/ebi_dan"})
        self.assertEqual((self.by_name["ハロプロ研修生"].get("links") or {}), {"x": "https://x.com/kenshusei_uf"})

    def test_one_team_per_line_format_preserved(self):
        lines = self.raw.split("\n")
        self.assertEqual(len(lines), len(self.teams) + 7)
        self.assertEqual(lines[0], "{")
        self.assertEqual(lines[-3], "  ]")
        self.assertEqual(lines[-2], "}")
        self.assertEqual(lines[-1], "")

    def test_snapshots_unchanged(self):
        for rel, sha in SNAPSHOT_SHA.items():
            got = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
            self.assertEqual(got, sha, rel)

    def test_applied_urls_valid(self):
        for name, kind, url in self.applied:
            self.assertTrue(msns.is_valid_url(kind, url), (name, kind, url))

    def test_targets_export_in_sync_with_profiles(self):
        raw = (ROOT / "data" / "idol_team_profiles.json").read_bytes()
        files, summary = ex.generate(raw)
        sha = hashlib.sha256(raw).hexdigest()
        self.assertEqual(summary["profilesSha256"], sha)
        for fname, text in files.items():
            committed = (ROOT / "data" / "targets" / fname).read_text(encoding="utf-8")
            self.assertEqual(committed, text, fname)
        self.assertGreaterEqual(summary["canonicalTeams"], 2425)
        self.assertGreaterEqual(summary["links"]["youtube"]["have"], 1046)
        self.assertGreaterEqual(summary["links"]["instagram"]["have"], 955)  # 2026-12-31 보호 팀 6팀 링크 제외
        self.assertGreaterEqual(summary["links"]["tiktok"]["have"], 898)  # 2026-12-31 보호 팀 제외

    def test_merge_guards_synthetic_and_review_flag(self):
        def fresh():
            return {"version": 1, "note": "n", "teams": [
                {"name": "A", "target_type": "idol", "links": {"youtube": "https://www.youtube.com/@keep"}},
                {"name": "B", "target_type": "idol", "links": {}},
                {"name": "C", "target_type": "idol", "links": {}, "privacyNotice": {"ja": "x"}},
                {"name": "D", "target_type": "idol", "links": {}, "hidePhotosAndMemberX": True},
                {"name": "E", "target_type": "idol", "links": {}, "excludeFromRanking": True},
                {"name": "9時間1500円", "target_type": "idol", "links": {}},
                {"name": "F", "target_type": "artist", "links": {}},
                {"name": "G", "target_type": "idol", "category": "character", "links": {}},
            ]}
        entries = [
            {"team_index": 0, "team": "A", "kind": "youtube", "url": "https://www.youtube.com/@new", "confidence": "verified", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "tiktok", "url": "https://www.tiktok.com/@b", "confidence": "high", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "instagram", "url": "https://www.instagram.com/b/", "confidence": "medium", "review_recommended": True},
            {"team_index": 2, "team": "C", "kind": "youtube", "url": "https://www.youtube.com/@c", "confidence": "verified", "review_recommended": False},
            {"team_index": 3, "team": "D", "kind": "youtube", "url": "https://www.youtube.com/@d", "confidence": "verified", "review_recommended": False},
            {"team_index": 4, "team": "E", "kind": "youtube", "url": "https://www.youtube.com/@e", "confidence": "verified", "review_recommended": False},
            {"team_index": 5, "team": "9時間1500円", "kind": "youtube", "url": "https://www.youtube.com/@x", "confidence": "verified", "review_recommended": False},
            {"team_index": 6, "team": "F", "kind": "youtube", "url": "https://www.youtube.com/@f", "confidence": "verified", "review_recommended": False},
            {"team_index": 7, "team": "G", "kind": "youtube", "url": "https://www.youtube.com/@g", "confidence": "verified", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "youtube", "url": "https://example.com/not-youtube", "confidence": "high", "review_recommended": False},
            {"team_index": 1, "team": "WRONG", "kind": "youtube", "url": "https://www.youtube.com/@b2", "confidence": "high", "review_recommended": False},
            {"team_index": 99, "team": "X", "kind": "youtube", "url": "https://www.youtube.com/@x", "confidence": "high", "review_recommended": False},
        ]
        # 기본값: review_recommended 는 제외(종전 동작 보존)
        doc = fresh()
        stats, applied = msns.merge(doc, entries)
        teams = doc["teams"]
        self.assertEqual(teams[0]["links"]["youtube"], "https://www.youtube.com/@keep")
        self.assertEqual(teams[1]["links"], {"tiktok": "https://www.tiktok.com/@b"})
        for i in (2, 3, 4, 5, 6, 7):
            self.assertEqual(teams[i]["links"], {})
        self.assertEqual(stats["applied"], 1)
        self.assertEqual(stats["skipped"]["occupied"], 1)
        self.assertEqual(stats["skipped"]["review_recommended"], 1)
        self.assertEqual(stats["skipped"]["protected"], 3)
        self.assertEqual(stats["skipped"]["non_idol"], 2)
        self.assertEqual(stats["skipped"]["excluded_team"], 1)
        self.assertEqual(stats["skipped"]["invalid_url"], 1)
        self.assertEqual(stats["skipped"]["name_mismatch"], 1)
        self.assertEqual(stats["skipped"]["bad_index"], 1)
        self.assertEqual(len(applied), 1)

        # include_review_recommended=True: 수동 확인 2건처럼 지정된 review_recommended 도 반영
        doc = fresh()
        stats, applied = msns.merge(doc, entries, include_review_recommended=True)
        teams = doc["teams"]
        self.assertEqual(teams[1]["links"], {"tiktok": "https://www.tiktok.com/@b",
                                             "instagram": "https://www.instagram.com/b/"})
        self.assertEqual(stats["applied"], 2)
        self.assertEqual(stats["skipped"].get("review_recommended", 0), 0)
        for i in (2, 3, 4, 5, 6, 7):
            self.assertEqual(teams[i]["links"], {})
        self.assertEqual(teams[0]["links"]["youtube"], "https://www.youtube.com/@keep")


if __name__ == "__main__":
    unittest.main()
