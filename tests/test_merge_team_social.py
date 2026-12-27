"""오프라인 단위 테스트: 팀 소셜 취합 시트 병합(merge_team_social).

- 정규 URL 검증(X · Instagram · YouTube MV/채널)·메모 제외 키워드
- 시트 탭 파싱(열 자동 탐지·무효 URL·제외 메모·중복 행 충돌)
- data/team_social.json 우선순위(새 시트 > 프로필 기존값 > 참고 열), 기존값 불변·충돌 보고
- 프로필 빈 links.x / links.instagram 보강(기존값 덮어쓰기 금지, 1팀 1줄 서식 유지)
- team_videos.json 은 YouTube oEmbed HTTP 200 검증 통과 건만 추가(기존 팀 불변)
- --export-missing: 비어 있는 팀 목록 JSON·CSV(eventCount 내림차순)
네트워크·실제 시트·실제 데이터 파일은 쓰지 않는다(oEmbed 는 mock).
"""
import argparse
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import merge_team_social as mts  # noqa: E402

X_HEADER = ["No", "팀명", "teamKey", "기존 X 링크 (참고)", "새 X URL (여기에 입력)", "메모"]
IG_HEADER = ["No", "팀명", "teamKey", "기존 인스타 링크 (참고)", "새 인스타 URL (여기에 입력)", "메모"]
MV_HEADER = ["No", "팀명", "teamKey", "기존 공식 YouTube (참고)", "기존 대표 MV (참고)",
             "새 MV URL (여기에 입력)", "메모"]

VID1 = "AAAAAAAAAAA"
VID2 = "BBBBBBBBBBB"
VID3 = "CCCCCCCCCCC"


def x_tab(*rows):
    return [X_HEADER] + [list(r) for r in rows]


def ig_tab(*rows):
    return [IG_HEADER] + [list(r) for r in rows]


def mv_tab(*rows):
    return [MV_HEADER] + [list(r) for r in rows]


def x_row(no, name, key, ref="", new="", memo=""):
    return [str(no), name, key, ref, new, memo]


def ig_row(no, name, key, ref="", new="", memo=""):
    return [str(no), name, key, ref, new, memo]


def mv_row(no, name, key, yt_ref="", mv_ref="", new="", memo=""):
    return [str(no), name, key, yt_ref, mv_ref, new, memo]


def oembed_ok(video_id):
    return 200, {"title": "【MV】TeamA テストソング %s" % video_id, "author_name": "テスト公式",
                 "author_url": "https://www.youtube.com/@test_official"}


class UrlValidatorTests(unittest.TestCase):
    def test_x_url_canonical(self):
        self.assertEqual(mts.norm_x_url("https://x.com/ClaireDolls2024"), "https://x.com/ClaireDolls2024")
        self.assertEqual(mts.norm_x_url("https://twitter.com/foo_bar/"), "https://x.com/foo_bar")
        self.assertEqual(mts.norm_x_url("https://mobile.twitter.com/Abc_1?s=20"), "https://x.com/Abc_1")
        self.assertEqual(mts.norm_x_url("x.com/foo"), "https://x.com/foo")
        for bad in ("https://x.com/", "https://x.com/home", "https://x.com/i/status/1",
                    "https://x.com/foo/status/123", "https://x.com/too_long_handle_1234",
                    "https://instagram.com/foo", "not a url", "", None):
            self.assertIsNone(mts.norm_x_url(bad), bad)

    def test_instagram_url_canonical(self):
        self.assertEqual(mts.norm_instagram_url("https://www.instagram.com/claire_dolls2024/"),
                         "https://www.instagram.com/claire_dolls2024/")
        self.assertEqual(mts.norm_instagram_url("https://instagram.com/neobreak_official"),
                         "https://www.instagram.com/neobreak_official/")
        self.assertEqual(mts.norm_instagram_url("https://www.instagram.com/w.__official/?igsh=1"),
                         "https://www.instagram.com/w.__official/")
        for bad in ("https://www.instagram.com/p/ABC123/", "https://www.instagram.com/explore/",
                    "https://www.instagram.com/reel/XYZ/", "https://x.com/foo", "https://www.instagram.com/"):
            self.assertIsNone(mts.norm_instagram_url(bad), bad)

    def test_youtube_mv_url_canonical(self):
        self.assertEqual(mts.norm_mv_url("https://www.youtube.com/watch?v=" + VID1),
                         "https://www.youtube.com/watch?v=" + VID1)
        self.assertEqual(mts.norm_mv_url("https://youtu.be/" + VID2 + "?t=10"),
                         "https://www.youtube.com/watch?v=" + VID2)
        self.assertEqual(mts.mv_video_id("https://www.youtube.com/watch?v=" + VID1 + "&list=PL1"), VID1)
        for bad in ("https://www.youtube.com/shorts/" + VID1, "https://www.youtube.com/@channel",
                    "https://www.youtube.com/watch?v=short", "https://example.com/watch?v=" + VID1):
            self.assertIsNone(mts.norm_mv_url(bad), bad)

    def test_youtube_channel_url(self):
        self.assertEqual(mts.norm_youtube_channel("https://www.youtube.com/@PaletteParade/"),
                         "https://www.youtube.com/@PaletteParade")
        self.assertEqual(mts.norm_youtube_channel("https://youtube.com/channel/UC1234567890123456789012"),
                         "https://www.youtube.com/channel/UC1234567890123456789012")
        for bad in ("https://www.youtube.com/watch?v=" + VID1, "https://www.youtube.com/@x/videos",
                    "https://example.com/@x", ""):
            self.assertIsNone(mts.norm_youtube_channel(bad), bad)

    def test_memo_excluded_tokens(self):
        for memo in ("미확인", "비아이돌", "합동 공연", "비공식 계정", "팬 계정만 있음"):
            self.assertTrue(mts.memo_excluded(memo), memo)
        for memo in ("", "공식 X 프로필 확인", "공식 YouTube 채널 MV"):
            self.assertFalse(mts.memo_excluded(memo), memo)


class ParseTabTests(unittest.TestCase):
    def test_parse_x_tab_valid_invalid_excluded(self):
        vals = x_tab(
            x_row(1, "TeamA", "teama", ref="https://x.com/old", new="https://x.com/TeamA", memo="X 프로필 확인"),
            x_row(2, "TeamB", "teamb", new="not-a-url", memo="확인 필요"),
            x_row(3, "TeamC", "teamc", new="https://x.com/teamc", memo="미확인"),
            x_row(4, "TeamD", "teamd", new="https://twitter.com/TeamD/"),
        )
        res = mts.parse_tab(vals, "x")
        st = res["stats"]
        self.assertEqual(st["filled"], 4)
        self.assertEqual(st["valid"], 2)
        self.assertEqual(st["invalid"], 1)
        self.assertEqual(st["excluded"], 1)
        self.assertEqual(res["rows"]["teama"]["new"], "https://x.com/TeamA")
        self.assertIsNone(res["rows"]["teamb"]["new"])
        self.assertTrue(res["rows"]["teamc"]["excluded"])
        self.assertIsNone(res["rows"]["teamc"]["new"])
        self.assertEqual(res["rows"]["teamd"]["new"], "https://x.com/TeamD")

    def test_parse_mv_tab_refs_and_columns(self):
        vals = mv_tab(
            mv_row(1, "TeamA", "teama", yt_ref="https://www.youtube.com/@teama",
                   mv_ref="https://www.youtube.com/watch?v=" + VID1, new=""),
            mv_row(2, "TeamB", "teamb", new="https://youtu.be/" + VID2, memo="공식 채널 MV"),
        )
        res = mts.parse_tab(vals, "mv")
        self.assertEqual(res["rows"]["teama"]["refs"]["youtube"], "https://www.youtube.com/@teama")
        self.assertEqual(res["rows"]["teama"]["refs"]["mv"], "https://www.youtube.com/watch?v=" + VID1)
        self.assertEqual(res["rows"]["teamb"]["new"], "https://www.youtube.com/watch?v=" + VID2)

    def test_parse_duplicate_conflicting_rows_hold_both(self):
        vals = x_tab(
            x_row(1, "TeamA", "teama", new="https://x.com/teama1"),
            x_row(2, "Team A", "teama", new="https://x.com/teama2"),
        )
        res = mts.parse_tab(vals, "x")
        self.assertIsNone(res["rows"]["teama"]["new"])
        self.assertEqual(res["stats"]["duplicateConflicts"], 1)
        self.assertEqual(res["conflicts"][0]["reason"], "duplicate_rows")

    def test_detect_columns_requires_new_column(self):
        with self.assertRaises(ValueError):
            mts.detect_columns(["No", "팀명", "teamKey", "메모"], "x")


class MergeSocialTests(unittest.TestCase):
    def setUp(self):
        self.teams = {"teams": [
            {"name": "TeamA", "eventCount": 5},
            {"name": "TeamB", "eventCount": 3},
            {"name": "TeamC", "eventCount": 1},
            {"name": "TeamZ", "eventCount": 0},
        ]}
        self.profiles = {"version": 1, "teams": [
            {"name": "TeamA", "links": {"x": "https://x.com/teamA", "instagram": ""}},
            {"name": "TeamB", "links": {"youtube": "https://www.youtube.com/@teamb"}},
            {"name": "TeamZ", "photo": "assets/teams/z.webp"},
        ]}
        self.videos = {"schema": 1, "count": 1, "teams": [
            {"teamKey": "teamc", "name": "TeamC", "videoId": VID3,
             "url": "https://www.youtube.com/watch?v=" + VID3, "videoKind": "official_mv",
             "verified": True, "oembedHttp": 200},
        ]}
        self.now = "2026-12-27T18:00:00+09:00"

    def _tabs(self, xrows=(), igrows=(), mvrows=()):
        return {
            "x": mts.parse_tab(x_tab(*xrows), "x"),
            "instagram": mts.parse_tab(ig_tab(*igrows), "instagram"),
            "mv": mts.parse_tab(mv_tab(*mvrows), "mv"),
        }

    def test_priority_new_sheet_over_profile_and_ref(self):
        tabs = self._tabs(
            xrows=[x_row(1, "TeamA", "teama", ref="https://x.com/teama_ref", new="https://x.com/TeamA"),
                   x_row(2, "TeamC", "teamc", ref="https://x.com/teamc_ref")],
            igrows=[ig_row(1, "TeamA", "teama", new="https://www.instagram.com/team_a/"),
                    ig_row(2, "TeamB", "teamb", ref="https://www.instagram.com/teamb_ref/")],
            mvrows=[mv_row(1, "TeamB", "teamb", yt_ref="https://www.youtube.com/@teamb_ref",
                           mv_ref="https://www.youtube.com/watch?v=" + VID1,
                           new="https://youtu.be/" + VID2, memo="공식 채널 MV")],
        )
        res = mts.merge_social(tabs, self.teams, self.profiles, self.videos, None, self.now)
        t = res["doc"]["teams"]
        # 프로필 기존 x(teama_old)와 대소문자만 다른 새 X 는 충돌 아님 → 새 시트 값
        self.assertEqual(t["teama"]["x"], "https://x.com/TeamA")
        self.assertEqual(t["teama"]["sources"]["x"], "sheet:X (유키)")
        self.assertEqual(t["teama"]["instagram"], "https://www.instagram.com/team_a/")
        self.assertEqual(t["teamc"]["x"], "https://x.com/teamc_ref")
        self.assertEqual(t["teamc"]["sources"]["x"], "sheet:기존 X 링크 (참고)")
        self.assertEqual(t["teamc"]["mv"], "https://www.youtube.com/watch?v=" + VID3)
        self.assertEqual(t["teamc"]["sources"]["mv"], "team_videos")
        self.assertEqual(t["teamb"]["youtube"], "https://www.youtube.com/@teamb")
        self.assertEqual(t["teamb"]["instagram"], "https://www.instagram.com/teamb_ref/")
        # 새 MV 시트가 기존 team_videos 와 다르면 기존값 유지 + 충돌 보고
        self.assertEqual(t["teamb"]["mv"], "https://www.youtube.com/watch?v=" + VID2)
        self.assertEqual(t["teamb"]["sources"]["mv"], "sheet:YouTube MV (아이미)")
        # 링크가 하나도 없는 TeamZ 는 team_social 에 넣지 않는다
        self.assertNotIn("teamz", t)
        self.assertEqual(res["counts"]["teams"], 3)
        self.assertEqual(res["counts"]["x"], 2)
        self.assertEqual(res["counts"]["instagram"], 2)
        self.assertEqual(res["counts"]["youtube"], 1)
        self.assertEqual(res["counts"]["mv"], 2)

    def test_conflict_keeps_existing_confirmed_value(self):
        tabs = self._tabs(xrows=[x_row(1, "TeamA", "teama", new="https://x.com/diff_handle")])
        res = mts.merge_social(tabs, self.teams, self.profiles, self.videos, None, self.now)
        t = res["doc"]["teams"]["teama"]
        self.assertEqual(t["x"], "https://x.com/teamA")
        self.assertEqual(t["sources"]["x"], "profile:idol_team_profiles")
        self.assertEqual(len(res["conflicts"]), 1)
        self.assertEqual(res["conflicts"][0]["reason"], "kept_existing")

    def test_updated_at_preserved_when_unchanged(self):
        tabs = self._tabs(xrows=[x_row(1, "TeamA", "teama", new="https://x.com/TeamA")])
        first = mts.merge_social(tabs, self.teams, self.profiles, self.videos, None, self.now)["doc"]
        again = mts.merge_social(tabs, self.teams, self.profiles, self.videos, first,
                                 "2026-12-28T09:00:00+09:00")["doc"]
        self.assertEqual(again["teams"]["teama"]["updatedAt"], self.now)
        self.assertEqual(again["teams"]["teamc"]["updatedAt"], self.now)
        # 새 링크가 생기면 그 팀만 updatedAt 이 갱신된다
        tabs2 = self._tabs(xrows=[x_row(1, "TeamA", "teama", new="https://x.com/TeamA")],
                           igrows=[ig_row(1, "TeamA", "teama", new="https://www.instagram.com/team_a/")])
        third = mts.merge_social(tabs2, self.teams, self.profiles, self.videos, again,
                                 "2026-12-28T10:00:00+09:00")["doc"]
        self.assertEqual(third["teams"]["teama"]["updatedAt"], "2026-12-28T10:00:00+09:00")
        self.assertEqual(third["teams"]["teamc"]["updatedAt"], self.now)


class ProfileAugmentTests(unittest.TestCase):
    def test_fills_only_empty_links_and_never_overwrites(self):
        profiles = {"version": 1, "note": "n", "teams": [
            {"name": "TeamA", "links": {"x": "https://x.com/teama_old"}},
            {"name": "TeamB"},
            {"name": "TeamC", "links": {}},
        ]}
        parsed = {
            "x": mts.parse_tab(x_tab(
                x_row(1, "TeamA", "teama", new="https://x.com/teama_new"),
                x_row(2, "TeamB", "teamb", new="https://twitter.com/TeamB/"),
            ), "x"),
            "instagram": mts.parse_tab(ig_tab(
                ig_row(1, "TeamA", "teama", new="https://www.instagram.com/team_a/"),
                ig_row(2, "TeamC", "teamc", new="https://instagram.com/team_c"),
            ), "instagram"),
        }
        res = mts.augment_profiles(profiles, parsed, "2026-12-27T18:00:00+09:00")
        by = {p["name"]: p for p in profiles["teams"]}
        # 기존 x 는 덮어쓰지 않고 그대로, 빈 instagram 만 채운다
        self.assertEqual(by["TeamA"]["links"]["x"], "https://x.com/teama_old")
        self.assertEqual(by["TeamA"]["links"]["instagram"], "https://www.instagram.com/team_a/")
        self.assertEqual(by["TeamB"]["links"]["x"], "https://x.com/TeamB")
        self.assertEqual(by["TeamC"]["links"]["instagram"], "https://www.instagram.com/team_c/")
        self.assertEqual(res["filledCounts"], {"x": 1, "instagram": 2})
        self.assertEqual(res["keptExisting"], {"x": 1, "instagram": 0})
        self.assertEqual(res["conflicts"][0]["teamKey"], "teama")

    def test_dump_profiles_doc_keeps_one_team_per_line_format(self):
        doc = {"version": 1, "note": "메모", "teams": [{"name": "TeamA", "links": {"x": "https://x.com/a"}},
                                                     {"name": "TeamB"}]}
        text = mts.dump_profiles_doc(doc)
        lines = text.splitlines()
        self.assertEqual(lines[0], "{")
        self.assertEqual(lines[3], '  "teams": [')
        self.assertTrue(lines[4].startswith('    {"name": "TeamA"'))
        self.assertTrue(lines[4].endswith(","))
        self.assertEqual(json.loads(text), doc)
        # 실제 프로필 파일도 이 서식으로 바이트 그대로 왕복한다
        real = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        self.assertEqual(mts.dump_profiles_doc(json.loads(real)), real)


class MergeVideosTests(unittest.TestCase):
    def setUp(self):
        self.teams = {"teams": [{"name": "TeamA"}, {"name": "TeamB"}, {"name": "TeamC"}]}
        self.profiles = {"teams": [
            {"name": "TeamA", "links": {"youtube": "https://www.youtube.com/@test_official"}},
        ]}
        self.videos = {"schema": 1, "generatedAt": "old", "count": 1, "teams": [
            {"teamKey": "teamc", "name": "TeamC", "videoId": VID3,
             "url": "https://www.youtube.com/watch?v=" + VID3, "videoKind": "official_mv",
             "verified": True, "oembedHttp": 200},
        ]}
        self.now = "2026-12-27T18:00:00+09:00"

    def _mv(self, *rows):
        return mts.parse_tab(mv_tab(*rows), "mv")

    def test_adds_only_oembed_200_verified_new_teams(self):
        calls = []

        def fake_oembed(video_id):
            calls.append(video_id)
            if video_id == VID2:
                return 404, {"error": "http 404"}
            return oembed_ok(video_id)

        parsed = self._mv(
            mv_row(1, "TeamA", "teama", new="https://www.youtube.com/watch?v=" + VID1, memo="공식 채널 MV"),
            mv_row(2, "TeamB", "teamb", new="https://youtu.be/" + VID2),
            mv_row(3, "TeamC", "teamc", new="https://www.youtube.com/watch?v=" + VID2),
        )
        res = mts.merge_videos(self.videos, parsed, self.teams, self.profiles, self.now,
                               oembed_fn=fake_oembed, sleep_s=0)
        st = res["stats"]
        self.assertEqual(st["candidates"], 3)
        self.assertEqual(st["alreadyPresent"], 1)   # teamc 는 기존 영상 보존 → oEmbed 호출 안 함
        self.assertEqual(st["oembedVerified"], 1)
        self.assertEqual(st["oembedExcluded"], 1)
        self.assertEqual(st["added"], 1)
        self.assertTrue(res["changed"])
        self.assertEqual(calls, [VID1, VID2])
        teams = res["doc"]["teams"]
        self.assertEqual(len(teams), 2)
        self.assertEqual(res["doc"]["count"], 2)
        rec = teams[1]
        self.assertEqual(rec["teamKey"], "teama")
        self.assertEqual(rec["videoId"], VID1)
        self.assertEqual(rec["url"], "https://www.youtube.com/watch?v=" + VID1)
        self.assertEqual(rec["embedUrl"], "https://www.youtube.com/embed/" + VID1)
        self.assertEqual(rec["oembedHttp"], 200)
        self.assertTrue(rec["verified"])
        self.assertIn(rec["videoKind"], ("official_mv", "official_live_mv", "official_song_video"))
        self.assertTrue(rec["titleHasTeamName"])
        self.assertTrue(rec["channelMatch"])       # 프로필 @test_official == oEmbed author_url
        self.assertIsNone(rec["titleMatch"])       # oEmbed 제목뿐이라 독립 제목 대조 불가 → null
        self.assertEqual(rec["evidence"], "공식 채널 MV")
        self.assertTrue(mts._valid_video_record(rec))
        # 기존 teamc 레코드는 그대로
        self.assertEqual(teams[0]["videoId"], VID3)
        self.assertEqual(teams[0]["url"], "https://www.youtube.com/watch?v=" + VID3)

    def test_skips_unknown_team_and_dry_run_does_not_add(self):
        parsed = self._mv(mv_row(1, "TeamX", "teamx", new="https://www.youtube.com/watch?v=" + VID1))
        res = mts.merge_videos(self.videos, parsed, self.teams, self.profiles, self.now,
                               oembed_fn=lambda v: oembed_ok(v), sleep_s=0)
        self.assertEqual(res["stats"]["skippedUnknownTeam"], 1)
        self.assertEqual(res["stats"]["added"], 0)
        self.assertFalse(res["changed"])
        self.assertEqual(res["doc"]["count"], 1)

        parsed2 = self._mv(mv_row(1, "TeamA", "teama", new="https://www.youtube.com/watch?v=" + VID1))
        dry = mts.merge_videos(self.videos, parsed2, self.teams, self.profiles, self.now,
                               oembed_fn=lambda v: self.fail("dry-run 에서 oEmbed 를 부르면 안 된다"),
                               sleep_s=0, do_oembed=False)
        self.assertEqual(dry["stats"]["candidates"], 1)
        self.assertEqual(dry["stats"]["added"], 0)
        self.assertFalse(dry["changed"])


class ExportMissingTests(unittest.TestCase):
    def setUp(self):
        self.teams = {"teams": [
            {"name": "TeamA", "eventCount": 1},
            {"name": "TeamB", "eventCount": 9},
            {"name": "TeamC", "eventCount": 5},
            {"name": "TeamD", "eventCount": 5},
        ]}
        self.social = {"teams": {
            "teama": {"name": "TeamA", "x": "https://x.com/a", "instagram": "https://www.instagram.com/a/",
                      "youtube": "", "mv": "https://www.youtube.com/watch?v=" + VID1},
            "teamb": {"name": "TeamB", "x": "https://x.com/b", "instagram": "", "youtube": "", "mv": ""},
            "teamc": {"name": "TeamC", "x": "https://x.com/c", "instagram": "https://www.instagram.com/c/",
                      "youtube": "https://www.youtube.com/@c", "mv": "https://www.youtube.com/watch?v=" + VID2},
            # teamd 는 team_social 에 아예 없음 → x·instagram·mv 모두 비어 있음
        }}

    def test_collect_missing_sorted_by_event_count_desc(self):
        rows, counts = mts.collect_missing(self.teams, self.social)
        self.assertEqual([r["teamKey"] for r in rows], ["teamb", "teamd"])
        self.assertEqual(rows[0]["missing"], ["instagram", "mv"])
        self.assertEqual(rows[1]["missing"], ["x", "instagram", "mv"])
        self.assertEqual(counts["totalTeams"], 4)
        self.assertEqual(counts["missingAny"], 2)
        self.assertEqual(counts["missingX"], 1)
        self.assertEqual(counts["missingInstagram"], 2)
        self.assertEqual(counts["missingMv"], 2)

    def test_write_json_csv_and_fields_limit(self):
        with tempfile.TemporaryDirectory() as td:
            prefix = os.path.join(td, "out", "missing")
            res = mts.write_missing_exports(self.teams, self.social, prefix, fields=("x", "instagram"),
                                            limit=1, now="2026-12-27T18:00:00+09:00")
            self.assertEqual(res["exported"], 1)
            self.assertEqual(res["totalMatching"], 2)  # teamb(Instagram 없음) · teamd(X·Instagram 없음)
            doc = json.loads(Path(prefix + ".json").read_text(encoding="utf-8"))
            self.assertEqual(doc["teams"][0]["teamKey"], "teamb")
            self.assertEqual(doc["fields"], ["x", "instagram"])
            with open(prefix + ".csv", encoding="utf-8") as fh:
                rows = list(csv.reader(fh))
            self.assertEqual(rows[0], ["teamKey", "name", "eventCount", "missing", "x", "instagram",
                                       "youtube", "mv"])
            self.assertEqual(rows[1][0], "teamb")
            self.assertEqual(rows[1][3], "instagram")


class SheetInputTests(unittest.TestCase):
    def test_load_values_file_plain_and_gog_envelope(self):
        vals = x_tab(x_row(1, "TeamA", "teama", new="https://x.com/TeamA"))
        with tempfile.TemporaryDirectory() as td:
            p1 = os.path.join(td, "plain.json")
            Path(p1).write_text(json.dumps(vals, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(mts.load_values_file(p1), vals)

            saved_dir = os.path.join(td, "tool-results")
            os.makedirs(saved_dir)
            saved_name = "gog-test.txt"
            inner = {"ok": True, "data": {"values": vals}}
            Path(os.path.join(saved_dir, saved_name)).write_text(
                "<<<EXTERNAL_UNTRUSTED_CONTENT id=\"x\">>>\nSource: gog\n---\n"
                + json.dumps(inner, ensure_ascii=False) + "\n<<<END_EXTERNAL_UNTRUSTED_CONTENT id=\"x\">>>\n",
                encoding="utf-8")
            env = {"ok": True, "data": {"saved_to": "tool-results/" + saved_name, "values": {"omitted": "list"}}}
            p2 = os.path.join(td, "env.json")
            Path(p2).write_text(json.dumps(env), encoding="utf-8")
            self.assertEqual(mts.load_values_file(p2), vals)

    def test_fetch_tab_with_gog_reads_envelope(self):
        vals = ig_tab(ig_row(1, "TeamA", "teama", new="https://www.instagram.com/team_a/"))
        proc = mock.Mock(returncode=0, stderr="",
                         stdout=json.dumps({"ok": True, "data": {"values": vals}}, ensure_ascii=False))
        with mock.patch.object(mts.subprocess, "run", return_value=proc) as run:
            got = mts.fetch_tab_with_gog("SHEETID", "Instagram (미유)")
        self.assertEqual(got, vals)
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[:4], ["gog", "--readonly", "sheets", "get"])
        self.assertEqual(cmd[4], "SHEETID")
        self.assertIn("Instagram (미유)", cmd[5])


class RunMergeIntegrationTests(unittest.TestCase):
    def test_run_merge_writes_outputs_and_is_idempotent(self):
        teams = {"schema": 1, "generatedAt": "2026-12-27T17:59:51+09:00", "counts": {}, "teams": [
            {"name": "TeamA", "eventCount": 4},
            {"name": "TeamB", "eventCount": 2},
        ]}
        profiles = {"version": 1, "note": "n", "teams": [
            {"name": "TeamA", "links": {"x": "https://x.com/teama_old"}},
            {"name": "TeamB"},
        ]}
        videos = {"schema": 1, "generatedAt": "old", "count": 0, "teams": []}
        tabs = {
            "x": x_tab(x_row(1, "TeamA", "teama", new="https://x.com/TeamA")),
            "ig": ig_tab(ig_row(1, "TeamA", "teama", new="https://www.instagram.com/team_a/"),
                         ig_row(2, "TeamB", "teamb", new="https://www.instagram.com/team_b/")),
            "mv": mv_tab(mv_row(1, "TeamB", "teamb", new="https://www.youtube.com/watch?v=" + VID1,
                                memo="공식 채널 MV")),
        }
        with tempfile.TemporaryDirectory() as td:
            sheet_dir = os.path.join(td, "sheet")
            os.makedirs(sheet_dir)
            for k, v in tabs.items():
                Path(os.path.join(sheet_dir, k + ".json")).write_text(json.dumps(v, ensure_ascii=False),
                                                                       encoding="utf-8")
            paths = {k: os.path.join(td, f) for k, f in (
                ("teams", "idol_teams.json"), ("profiles", "idol_team_profiles.json"),
                ("videos", "team_videos.json"), ("social", "team_social.json"))}
            Path(paths["teams"]).write_text(json.dumps(teams, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")
            Path(paths["profiles"]).write_text(mts.dump_profiles_doc(profiles), encoding="utf-8")
            Path(paths["videos"]).write_text(json.dumps(videos, ensure_ascii=False, indent=1) + "\n",
                                             encoding="utf-8")
            args = argparse.Namespace(dry_run=False, sleep=0, max_row=5000, gog="gog", sheet_id="",
                                      sheet_dir=sheet_dir, x_json="", ig_json="", mv_json="",
                                      fetch_gog=False)
            with mock.patch.multiple(mts, TEAMS_JSON=paths["teams"], PROFILES_JSON=paths["profiles"],
                                     VIDEOS_JSON=paths["videos"], SOCIAL_JSON=paths["social"]):
                first = mts.run_merge(args, oembed_fn=oembed_ok)
                self.assertTrue(first["teamSocial"]["changed"])
                self.assertTrue(first["profiles"]["changed"])
                self.assertTrue(first["idolTeams"]["changed"])
                self.assertTrue(first["videos"]["changed"])
                self.assertEqual(first["teamSocial"]["teams"], 2)
                social = json.loads(Path(paths["social"]).read_text(encoding="utf-8"))
                self.assertEqual(social["schema"], 1)
                # 기존 확인값(teama_old)과 다른 새 X 는 덮어쓰지 않고 충돌로 보고
                self.assertEqual(social["teams"]["teama"]["x"], "https://x.com/teama_old")
                self.assertEqual(social["teams"]["teama"]["sources"]["x"], "profile:idol_team_profiles")
                self.assertTrue(any(c["kind"] == "x" and c["teamKey"] == "teama" for c in first["conflicts"]))
                self.assertEqual(social["teams"]["teamA".lower()]["instagram"],
                                 "https://www.instagram.com/team_a/")
                self.assertEqual(social["teams"]["teamb"]["mv"], "https://www.youtube.com/watch?v=" + VID1)

                prof = json.loads(Path(paths["profiles"]).read_text(encoding="utf-8"))
                pb = {p["name"]: p for p in prof["teams"]}
                self.assertEqual(pb["TeamA"]["links"]["x"], "https://x.com/teama_old")
                self.assertEqual(pb["TeamA"]["links"]["instagram"], "https://www.instagram.com/team_a/")
                self.assertEqual(pb["TeamB"]["links"]["instagram"], "https://www.instagram.com/team_b/")

                idt = json.loads(Path(paths["teams"]).read_text(encoding="utf-8"))
                it = {t["name"]: t for t in idt["teams"]}
                self.assertEqual(it["TeamB"]["links"], {"instagram": "https://www.instagram.com/team_b/"})

                vdoc = json.loads(Path(paths["videos"]).read_text(encoding="utf-8"))
                self.assertEqual(vdoc["count"], 1)
                self.assertEqual(vdoc["teams"][0]["teamKey"], "teamb")
                self.assertEqual(vdoc["teams"][0]["oembedHttp"], 200)

                # 한 번 더 실행하면 아무 파일도 바뀌지 않는다(멱등) — oEmbed 재호출도 없다
                second = mts.run_merge(args, oembed_fn=lambda v: self.fail("이미 있는 팀은 oEmbed 안 함"))
                self.assertFalse(second["teamSocial"]["changed"])
                self.assertFalse(second["profiles"]["changed"])
                self.assertFalse(second["idolTeams"]["changed"])
                self.assertFalse(second["videos"]["changed"])
                self.assertEqual(second["videos"]["alreadyPresent"], 1)


if __name__ == "__main__":
    unittest.main()
