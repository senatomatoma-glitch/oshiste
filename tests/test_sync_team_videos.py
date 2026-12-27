"""오프라인 단위 테스트: 오시스테 YouTube MV 파이프라인(sync_team_videos).

- @handle → 채널 ID 캐시
- RSS 15건 → MV 정규식(Teaser/Shorts/オフショット 제외) → 없으면 /videos 탭(Shorts 제외)
- YouTube oEmbed(200·제목 일치·채널 일치) 최종 검증 → 검증된 MV 만 병합(기존 레코드 불변)
네트워크는 쓰지 않는다(http_get·oembed 전부 mock).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect_team_videos as cv  # noqa: E402
import sync_team_videos as sv  # noqa: E402

CID = "UCsample" + "0" * 16
HANDLE = "samplegirls"
NAME = "サンプルガールズ"


def rss_xml(entries, feed_title=NAME):
    body = ""
    for e in entries:
        link = e.get("link") or f"https://www.youtube.com/watch?v={e['vid']}"
        body += (f"<entry><id>yt:video:{e['vid']}</id><yt:videoId>{e['vid']}</yt:videoId>"
                 f"<title>{e['title']}</title><link rel=\"alternate\" href=\"{link}\"/>"
                 f"<published>{e.get('published', '2026-12-20T00:00:00+00:00')}</published>"
                 f"<media:statistics views=\"{e.get('views', 1000)}\"/></entry>")
    return ('<?xml version="1.0" encoding="UTF-8"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
            'xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">'
            f"<title>{feed_title}</title>" + body + "</feed>")


def handle_html(cid=CID, title=NAME, handle=HANDLE):
    return ('<html><head><link rel="canonical" href="https://www.youtube.com/channel/' + cid + '">'
            '<meta property="og:title" content="' + title + '"></head><body></body></html>')


def lockup(video_id, title, dur_text="4:12", views=1000):
    return {"contentId": video_id,
            "metadata": {"lockupMetadataViewModel": {"title": {"content": title},
                "metadata": {"contentMetadataViewModel": {"metadataRows": [{"metadataParts": [
                    {"text": {"content": str(views), "accessibilityLabel": f"{views:,}回視聴"}}]}]}}}},
            "contentImage": {"thumbnailViewModel": {"overlays": [{"thumbnailBottomOverlayViewModel": {
                "badges": [{"thumbnailBadgeViewModel": {"text": dur_text}}]}}]}}}


def channel_html(locks, cid=CID, title=NAME, handle=HANDLE):
    data = {"metadata": {"channelMetadataRenderer": {
        "externalId": cid, "title": title, "vanityChannelUrl": f"https://www.youtube.com/@{handle}",
        "description": "", "keywords": ""}},
        "contents": [{"lockupViewModel": x} for x in locks]}
    return "<html><script>var ytInitialData = " + json.dumps(data, ensure_ascii=False) + ";</script></html>"


class MvKindTests(unittest.TestCase):
    def test_mv_titles_accepted(self):
        for t in ("アルテマ【MV】", "[MV] Gimme!×Gimme! - Mirrors", "新曲MV サンプルガールズ",
                  "公式MV", "Music Video / Sample", "ミュージックビデオ", "Official Video"):
            self.assertIn(sv.mv_kind(t), ("official_mv", "official_live_mv"), t)

    def test_non_mv_and_excluded_rejected(self):
        for t in ("【MVオフショット】撮影の裏側", "新曲ティザー【MV】", "Teaser MV", "新曲MV #shorts",
                  "ダンスプラクティス", "踊ってみた", "LIVE映像", "ラジオ", "デモ音源"):
            self.assertIsNone(sv.mv_kind(t), t)


class UrlAndRssTests(unittest.TestCase):
    def test_url_key_and_handle(self):
        self.assertEqual(sv.url_key("https://www.youtube.com/@SampleGirls?si=abc"), "youtube.com/@samplegirls")
        self.assertEqual(sv.url_key("youtube.com/c/Foo/videos"), "youtube.com/c/foo")
        self.assertEqual(sv.channel_id_from_url("https://www.youtube.com/channel/" + CID), CID)
        self.assertEqual(sv.handle_from_url("https://www.youtube.com/@samplegirls"), "samplegirls")

    def test_parse_rss_entries(self):
        xml = rss_xml([
            {"vid": "VIDMV000001", "title": "サンプルガールズ【MV】新曲", "views": 5000,
             "published": "2026-12-01T00:00:00+00:00"},
            {"vid": "VIDSHORT001", "title": "サンプルガールズ #shorts",
             "link": "https://www.youtube.com/shorts/VIDSHORT001"},
        ])
        doc = sv.parse_rss_entries(xml)
        self.assertEqual(doc["title"], NAME)
        self.assertEqual(len(doc["entries"]), 2)
        self.assertFalse(doc["entries"][0]["isShort"])
        self.assertEqual(doc["entries"][0]["views"], 5000)
        self.assertTrue(doc["entries"][1]["isShort"])


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.state = {"channelIds": {}, "byTeam": {}, "checkedAt": {}, "results": {}, "pendingRecords": {}}
        self.team = {"name": NAME, "teamKey": cv._norm_name(NAME),
                     "youtube": "https://www.youtube.com/@samplegirls", "aliases": []}

    def _run(self, pages, oembed_map, team=None, state=None):
        def fake_get(url, timeout=30, retries=3):
            for prefix, body in pages.items():
                if url.startswith(prefix):
                    return 200, body
            raise cv.FetchError("http 404", 404)

        def fake_oembed(vid):
            return oembed_map.get(vid, (200, {"title": "x", "author_name": "AUTHOR",
                                               "author_url": "https://www.youtube.com/@other"}))

        with mock.patch.object(cv, "http_get", side_effect=fake_get), \
             mock.patch.object(cv, "oembed", side_effect=fake_oembed), \
             mock.patch.object(sv.time, "sleep", return_value=None):
            return sv.process_team(team or self.team, state or self.state, [], sleep=0)

    def _oembed_ok(self, vid, title):
        return {"title": title, "author_name": NAME,
                "author_url": f"https://www.youtube.com/@samplegirls"}

    def test_handle_to_rss_mv_verified(self):
        title = "サンプルガールズ【MV】新曲"
        pages = {
            "https://www.youtube.com/@samplegirls": handle_html(),
            "https://www.youtube.com/feeds/videos.xml": rss_xml([{"vid": "VIDMV000001", "title": title}]),
        }
        entry = self._run(pages, {"VIDMV000001": (200, self._oembed_ok("VIDMV000001", title))})
        self.assertEqual(entry["status"], "ok")
        self.assertEqual(entry["channelId"], CID)
        self.assertEqual(entry["foundVia"], "rss")
        rec = entry["record"]
        self.assertEqual(rec["videoId"], "VIDMV000001")
        self.assertEqual(rec["videoKind"], "official_mv")
        self.assertTrue(rec["verified"])
        self.assertEqual(rec["oembedHttp"], 200)
        self.assertEqual(rec["teamKey"], self.team["teamKey"])
        # 채널 ID 캐시가 저장된다
        self.assertEqual(self.state["channelIds"]["youtube.com/@samplegirls"]["channelId"], CID)

    def test_rss_without_mv_falls_back_to_videos_tab(self):
        title = "[MV] サンプルガールズ - 新曲"
        pages = {
            "https://www.youtube.com/@samplegirls": handle_html(),
            "https://www.youtube.com/feeds/videos.xml": rss_xml([
                {"vid": "VIDLIVE0001", "title": "サンプルガールズ ワンマンライブ"}]),
            f"https://www.youtube.com/channel/{CID}/videos": channel_html([
                lockup("VIDSHORT001", "サンプルガールズ【MV】#shorts", dur_text="0:45"),
                lockup("VIDTEASER01", "サンプルガールズ【MV】ティザー"),
                lockup("VIDMV000002", title),
            ]),
        }
        entry = self._run(pages, {"VIDMV000002": (200, self._oembed_ok("VIDMV000002", title))})
        self.assertEqual(entry["status"], "ok")
        self.assertEqual(entry["foundVia"], "videos")
        self.assertEqual(entry["record"]["videoId"], "VIDMV000002")

    def test_no_mv_anywhere_is_no_candidate(self):
        pages = {
            "https://www.youtube.com/@samplegirls": handle_html(),
            "https://www.youtube.com/feeds/videos.xml": rss_xml([
                {"vid": "VIDLIVE0001", "title": "サンプルガールズ ワンマンライブ"}]),
            f"https://www.youtube.com/channel/{CID}/videos": channel_html([
                lockup("VIDPRACT01", "サンプルガールズ ダンスプラクティス"),
                lockup("VIDTEASER01", "サンプルガールズ【MV】ティザー")]),
        }
        entry = self._run(pages, {})
        self.assertEqual(entry["status"], "no_candidate")
        self.assertEqual(entry["reason"], "no_mv_in_rss_or_videos")
        self.assertIsNone(entry["record"])

    def test_oembed_mismatch_is_rejected(self):
        title = "サンプルガールズ【MV】新曲"
        pages = {
            "https://www.youtube.com/@samplegirls": handle_html(),
            "https://www.youtube.com/feeds/videos.xml": rss_xml([{"vid": "VIDMV000001", "title": title}]),
        }
        entry = self._run(pages, {"VIDMV000001": (200, {"title": title, "author_name": "OTHER",
                                                         "author_url": "https://www.youtube.com/@other"})})
        self.assertEqual(entry["status"], "no_candidate")
        self.assertEqual(entry["reason"], "oembed_verify_failed")

    def test_channel_id_cache_skips_handle_fetch(self):
        self.state["channelIds"]["youtube.com/@samplegirls"] = {"channelId": CID, "handle": HANDLE}
        title = "サンプルガールズ【MV】新曲"
        pages = {"https://www.youtube.com/feeds/videos.xml": rss_xml([{"vid": "VIDMV000001", "title": title}])}
        entry = self._run(pages, {"VIDMV000001": (200, self._oembed_ok("VIDMV000001", title))})
        self.assertEqual(entry["status"], "ok")

    def test_topic_channel_is_skipped(self):
        pages = {
            "https://www.youtube.com/@samplegirls": handle_html(title=NAME + " - トピック"),
            "https://www.youtube.com/feeds/videos.xml": rss_xml([], feed_title=NAME + " - トピック"),
        }
        entry = self._run(pages, {})
        self.assertEqual(entry["status"], "no_candidate")
        self.assertEqual(entry["reason"], "topic_channel")


class MergeAndSeedTests(unittest.TestCase):
    def test_merge_pending_adds_only_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            vp = Path(d) / "team_videos.json"
            vp.write_text(json.dumps({"schema": 1, "generatedAt": "x", "note": "n", "count": 1,
                                      "teams": [{"teamKey": "old", "name": "OLD", "verified": True,
                                                 "oembedHttp": 200, "videoKind": "official_mv",
                                                 "videoId": "OLDDDDDDDDD", "url": "https://www.youtube.com/watch?v=OLDDDDDDDDD",
                                                 "embedUrl": "https://www.youtube.com/embed/OLDDDDDDDDD",
                                                 "title": "old", "author": "A", "verifiedAt": "t"}]},
                                     ensure_ascii=False), encoding="utf-8")
            rec = {"teamKey": "newteam", "name": "NEW TEAM", "videoId": "NEWMV000001",
                   "url": "https://www.youtube.com/watch?v=NEWMV000001",
                   "embedUrl": "https://www.youtube.com/embed/NEWMV000001",
                   "title": "NEW TEAM【MV】", "author": "NEW", "verified": True, "verifiedAt": "t2",
                   "videoKind": "official_mv", "authorUrl": "https://www.youtube.com/@new", "channelId": CID,
                   "oembedHttp": 200, "titleMatch": True, "channelMatch": True, "titleHasTeamName": True,
                   "officialChannelSource": "profile.links.youtube", "evidence": None}
            state = {"pendingRecords": {"newteam": rec, "old": dict(rec, teamKey="old", name="OLD")}}
            added = sv.merge_pending(state, vp)
            self.assertEqual([a["teamKey"] for a in added], ["newteam"])
            doc = json.loads(vp.read_text(encoding="utf-8"))
            self.assertEqual(doc["count"], 2)
            self.assertEqual(doc["teams"][0]["teamKey"], "old")
            self.assertEqual(doc["teams"][1]["teamKey"], "newteam")
            self.assertEqual(state["pendingRecords"], {})

            # 검증 실패 레코드는 병합하지 않는다
            bad = dict(rec, teamKey="bad", videoId="BADBADBADB", verified=False)
            state["pendingRecords"] = {"bad": bad}
            self.assertEqual(sv.merge_pending(state, vp), [])

    def test_seed_from_csv(self):
        with tempfile.TemporaryDirectory() as d:
            cp = Path(d) / "targets.csv"
            cp.write_text("team,youtube_url,channel_id\nA,https://www.youtube.com/@a_handle," + CID + "\n", encoding="utf-8")
            state = {"channelIds": {}}
            n = sv.seed_state_from_csv(state, cp)
            self.assertEqual(n, 1)
            self.assertEqual(state["channelIds"]["youtube.com/@a_handle"]["channelId"], CID)


if __name__ == "__main__":
    unittest.main()
