"""오프라인 단위 테스트: 오시스테 대표곡 MV 증분 수집(collect_team_videos).

- 신규 팀은 추가만 하고 기존 레코드는 건드리지 않는다.
- 기존 팀은 checkedAt 오래된 순으로 재확인하고, 신작 MV(newer_mv)·더 나은 종류(better_kind)만
  교체한다. 같은 종류의 비-신작·다운그레이드·미검증 레코드는 보존한다.
- 네트워크는 쓰지 않는다(http_get·oembed 는 전부 mock).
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

CID = "UCtesttesttesttesttest01"
CUR = "CURCURCURCU"
NEW = "NEWNEWNEWNE"


def rec(team_key, name, video_id, kind, verified_at="2026-12-20T10:00:00+09:00", channel_id=CID):
    return {"teamKey": team_key, "name": name, "videoId": video_id,
            "url": "https://www.youtube.com/watch?v=" + video_id,
            "embedUrl": "https://www.youtube.com/embed/" + video_id,
            "title": "old " + name, "author": "AUTHOR", "verified": True, "verifiedAt": verified_at,
            "videoKind": kind, "authorUrl": "https://www.youtube.com/@samplegirls", "channelId": channel_id,
            "oembedHttp": 200, "titleMatch": True, "channelMatch": True, "titleHasTeamName": True,
            "officialChannelSource": "profile.links.youtube", "evidence": None}


def vid(title, duration=240, views=1000, video_id=NEW):
    return {"videoId": video_id, "title": title, "duration": duration, "views": views, "source": "videos"}


def lockup(video_id, title, dur_text="4:12", views=1000):
    return {
        "contentId": video_id,
        "metadata": {"lockupMetadataViewModel": {
            "title": {"content": title},
            "metadata": {"contentMetadataViewModel": {"metadataRows": [{"metadataParts": [
                {"text": {"content": str(views), "accessibilityLabel": f"{views:,}回視聴"}},
                {"text": {"content": "2 日前"}}]}]}}}},
        "contentImage": {"thumbnailViewModel": {"overlays": [{"thumbnailBottomOverlayViewModel": {
            "badges": [{"thumbnailBadgeViewModel": {"text": dur_text}}]}}]}},
    }


def channel_html(locks, cid=CID, title="サンプルガールズ OFFICIAL", handle="samplegirls"):
    data = {"metadata": {"channelMetadataRenderer": {
        "externalId": cid, "title": title,
        "vanityChannelUrl": f"https://www.youtube.com/@{handle}", "description": "", "keywords": ""}},
        "contents": [{"lockupViewModel": x} for x in locks]}
    return "<html><script>var ytInitialData = " + json.dumps(data, ensure_ascii=False) + ";</script></html>"


def rss_xml(entries):
    body = "".join(
        f"<entry><id>yt:video:{v}</id><yt:videoId>{v}</yt:videoId><title>t</title>"
        f"<published>{p}</published></entry>" for v, p in entries.items())
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015">' + body + "</feed>")


class RssAndOrderTests(unittest.TestCase):
    def test_parse_rss_feed_maps_video_id_to_published(self):
        xml = rss_xml({NEW: "2026-12-20T00:00:00+00:00", CUR: "2026-01-01T00:00:00+00:00"})
        self.assertEqual(cv.parse_rss_feed(xml),
                         {NEW: "2026-12-20T00:00:00+00:00", CUR: "2026-01-01T00:00:00+00:00"})
        self.assertEqual(cv.parse_rss_feed("not xml"), {})

    def test_order_existing_for_refresh_oldest_checked_first(self):
        existing = [rec("b", "B", "BBBBBBBBBBB", "official_mv", verified_at="2026-12-22T00:00:00+09:00"),
                    rec("a", "A", "AAAAAAAAAAA", "official_mv", verified_at="2026-12-24T00:00:00+09:00"),
                    rec("c", "C", "CCCCCCCCCCC", "official_mv", verified_at="2026-12-25T00:00:00+09:00")]
        state = {"checkedAt": {"a": "2026-12-21T00:00:00+09:00", "c": "2026-12-26T00:00:00+09:00"}}
        order = [r["teamKey"] for r in cv.order_existing_for_refresh(existing, state)]
        # a(checked 12-21) → b(state 없음 → verifiedAt 12-22) → c(12-26)
        self.assertEqual(order, ["a", "b", "c"])
        self.assertEqual([r["teamKey"] for r in cv.order_existing_for_refresh(existing, state, only={"c", "b"})],
                         ["b", "c"])


class RefreshCandidatesTests(unittest.TestCase):
    NAME = "サンプルガールズ"

    def test_newer_mv_is_candidate_and_older_or_unknown_is_not(self):
        cur = rec("samplegirls", self.NAME, CUR, "official_mv")
        rss = {CUR: "2026-01-01T00:00:00+00:00", NEW: "2026-12-20T00:00:00+00:00"}
        newer = vid(self.NAME + " 新曲MV", video_id=NEW)
        older = vid(self.NAME + " 昔のMV", video_id="OLDLDLDLDLD")
        unknown = vid(self.NAME + " 別のMV", video_id="UNKNUNKNUNK")
        rss_older = dict(rss); rss_older["OLDLDLDLDLD"] = "2025-01-01T00:00:00+00:00"
        cands = cv.refresh_candidates(self.NAME, cur, [newer, older, unknown], rss_older, True, False)
        self.assertEqual([(c["c"]["videoId"], c["upgradeReason"]) for c in cands], [(NEW, "newer_mv")])
        # 현재 영상이 RSS(최신 15개)에 없으면(=더 오래됨) RSS 에 있는 MV 후보는 모두 신작
        cands2 = cv.refresh_candidates(self.NAME, cur, [unknown], {unknown["videoId"]: "2026-12-01T00:00:00+00:00"},
                                       True, False)
        self.assertEqual([(c["c"]["videoId"], c["upgradeReason"]) for c in cands2],
                         [("UNKNUNKNUNK", "newer_mv")])

    def test_same_video_and_downgrade_are_not_candidates(self):
        cur = rec("samplegirls", self.NAME, CUR, "official_mv")
        rss = {CUR: "2026-01-01T00:00:00+00:00", NEW: "2026-12-20T00:00:00+00:00"}
        same = vid(self.NAME + " 新曲MV", video_id=CUR)
        live = vid(self.NAME + " 新曲 LIVE", video_id="LIVELIVELIV")
        live_mv = vid(self.NAME + " 新曲 Live MV", video_id="LMVLMVLMVLM")
        cands = cv.refresh_candidates(self.NAME, cur, [same, live, live_mv], rss, True, False)
        self.assertEqual(cands, [])

    def test_better_kind_requires_newer_publish(self):
        cur = rec("samplegirls", self.NAME, CUR, "official_live")
        mv = vid(self.NAME + " 新曲MV", video_id=NEW)
        # RSS 로 새 게시임을 확인 못 하면 승격하지 않는다(보존)
        self.assertEqual(cv.refresh_candidates(self.NAME, cur, [mv], {}, True, False), [])
        # 현재 영상이 RSS 에 없으면(더 오래됨) RSS 에 있는 MV 후보는 신작 → 승격
        cands = cv.refresh_candidates(self.NAME, cur, [mv], {NEW: "2026-12-20T00:00:00+00:00"}, True, False)
        self.assertEqual([(c["c"]["videoId"], c["kind"], c["upgradeReason"]) for c in cands],
                         [(NEW, "official_mv", "better_kind")])
        # 현재보다 오래된 후보(같은 종류·더 나은 종류 무관)는 승격하지 않는다
        rss = {CUR: "2026-02-13T00:00:00+00:00", NEW: "2026-02-12T00:00:00+00:00"}
        self.assertEqual(cv.refresh_candidates(self.NAME, cur, [mv], rss, True, False), [])

    def test_shared_channel_requires_team_name_and_shorts_excluded(self):
        cur = rec("samplegirls", self.NAME, CUR, "official_live")
        no_name = vid("新曲MV", video_id=NEW)
        rss = {NEW: "2026-12-20T00:00:00+00:00"}
        self.assertEqual(cv.refresh_candidates(self.NAME, cur, [no_name], rss, True, True), [])
        self.assertEqual(len(cv.refresh_candidates(self.NAME, cur, [no_name], rss, True, False)), 1)
        short = vid(self.NAME + " 新曲MV", duration=45, video_id="SHORTSHORTS")
        self.assertEqual(cv.refresh_candidates(self.NAME, cur, [short],
                                               {"SHORTSHORTS": "2026-12-20T00:00:00+00:00"}, True, False), [])


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.videos = d / "team_videos.json"
        self.profiles = d / "idol_team_profiles.json"
        self.teams = d / "idol_teams.json"
        doc = {"schema": 1, "generatedAt": "2026-12-24T14:34:08+09:00", "note": "n", "count": 2,
               "teams": [rec("alpha", "Alpha", "AAAAAAAAAAA", "official_mv"),
                         rec("beta", "Beta", "BBBBBBBBBBB", "official_live")]}
        self.videos.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.profiles.write_text(json.dumps({"teams": [
            {"name": "Alpha", "links": {"youtube": "https://www.youtube.com/@alpha"}},
            {"name": "Beta", "links": {"youtube": "https://www.youtube.com/@beta"}},
            {"name": "NewTeam", "links": {"youtube": "https://www.youtube.com/@newteam"}},
        ]}, ensure_ascii=False), encoding="utf-8")
        self.teams.write_text(json.dumps({"teams": [{"name": "Alpha"}, {"name": "Beta"}, {"name": "NewTeam"}]},
                                         ensure_ascii=False), encoding="utf-8")
        self.patches = [mock.patch.object(cv, "VIDEOS", self.videos),
                        mock.patch.object(cv, "PROFILES", self.profiles),
                        mock.patch.object(cv, "TEAMS", self.teams)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def _doc(self):
        return json.loads(self.videos.read_text(encoding="utf-8"))

    def test_adds_new_upgrades_newer_mv_and_never_downgrades(self):
        cache = {"byKey": {
            "alpha": {"mode": "refresh", "action": "upgrade", "upgradeReason": "newer_mv", "status": "ok",
                      "teamKey": "alpha", "record": rec("alpha", "Alpha", NEW, "official_mv")},
            "beta": {"mode": "refresh", "action": "upgrade", "upgradeReason": "newer_mv", "status": "ok",
                     "teamKey": "beta", "record": rec("beta", "Beta", "CCCCCCCCCCC", "official_lyric_video")},
            "newteam": {"status": "ok", "record": rec("newteam", "NewTeam", "ZZZZZZZZZZZ", "official_mv")},
        }}
        existing, added, updated, skipped, targets, by_key = cv.merge(cache)
        self.assertEqual([a["teamKey"] for a in added], ["newteam"])
        self.assertEqual([u["teamKey"] for u in updated], ["alpha"])
        doc = self._doc()
        self.assertEqual(doc["count"], 3)
        self.assertEqual([t["teamKey"] for t in doc["teams"]], ["alpha", "beta", "newteam"])
        self.assertEqual(doc["teams"][0]["videoId"], NEW)
        self.assertEqual(doc["teams"][1]["videoId"], "BBBBBBBBBBB")  # 다운그레이드 시도 → 보존
        self.assertNotEqual(doc["generatedAt"], "2026-12-24T14:34:08+09:00")
        # 같은 캐시로 다시 병합해도 변화 없음(멱등) → 파일 내용 그대로
        before = self.videos.read_bytes()
        existing, added, updated, *_ = cv.merge(cache)
        self.assertEqual((len(added), len(updated)), (0, 0))
        self.assertEqual(self.videos.read_bytes(), before)

    def test_same_kind_without_newer_and_unverified_are_rejected(self):
        cache = {"byKey": {
            "alpha": {"mode": "refresh", "action": "upgrade", "upgradeReason": "better_kind", "status": "ok",
                      "teamKey": "alpha", "record": rec("alpha", "Alpha", NEW, "official_mv")},
            "newteam": {"status": "ok", "record": dict(rec("newteam", "NewTeam", "ZZZZZZZZZZZ", "official_mv"),
                                                       oembedHttp=403)},
        }}
        before = self.videos.read_bytes()
        existing, added, updated, *_ = cv.merge(cache)
        self.assertEqual((len(added), len(updated)), (0, 0))
        self.assertEqual(self.videos.read_bytes(), before)

    def test_dry_merge_does_not_write(self):
        cache = {"byKey": {"newteam": {"status": "ok",
                                       "record": rec("newteam", "NewTeam", "ZZZZZZZZZZZ", "official_mv")}}}
        before = self.videos.read_bytes()
        existing, added, updated, *_ = cv.merge(cache, dry=True)
        self.assertEqual(len(added), 1)
        self.assertEqual(self.videos.read_bytes(), before)


class RefreshTeamTests(unittest.TestCase):
    """refresh_team 을 mock HTTP 로 끝까지: 신작 MV 갱신 / 후보 없음 보존."""

    NAME = "サンプルガールズ"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.videos = Path(self.tmp.name) / "team_videos.json"
        doc = {"schema": 1, "count": 1, "teams": [rec("samplegirls", self.NAME, CUR, "official_mv")]}
        self.videos.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        self.patch = mock.patch.object(cv, "VIDEOS", self.videos)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def _run(self, locks, rss):
        def fake_get(url, timeout=30, retries=3):
            if "feeds/videos.xml" in url:
                return 200, rss_xml(rss)
            return 200, channel_html(locks)

        def fake_oembed(video_id):
            title = next((l["metadata"]["lockupMetadataViewModel"]["title"]["content"]
                          for l in locks if l["contentId"] == video_id), "")
            return 200, {"title": title, "author_name": self.NAME + " OFFICIAL",
                         "author_url": "https://www.youtube.com/@samplegirls"}

        cache = {"byKey": {}, "channelByKey": {}}
        with mock.patch.object(cv, "http_get", side_effect=fake_get), \
                mock.patch.object(cv, "oembed", side_effect=fake_oembed):
            return cv.refresh_team(rec("samplegirls", self.NAME, CUR, "official_mv"), cache, sleep_s=0)

    def test_newer_mv_upgrades_record(self):
        locks = [lockup(NEW, self.NAME + " 新曲MV"), lockup(CUR, self.NAME + " 旧MV", "4:00")]
        rss = {CUR: "2026-01-01T00:00:00+00:00", NEW: "2026-12-20T00:00:00+00:00"}
        entry = self._run(locks, rss)
        self.assertEqual((entry["status"], entry["action"], entry["upgradeReason"]),
                         ("ok", "upgrade", "newer_mv"))
        new_rec = entry["record"]
        self.assertEqual(new_rec["videoId"], NEW)
        self.assertEqual(new_rec["videoKind"], "official_mv")
        self.assertEqual(new_rec["teamKey"], "samplegirls")
        self.assertEqual(new_rec["name"], self.NAME)
        self.assertTrue(new_rec["verified"])
        self.assertEqual(new_rec["oembedHttp"], 200)
        self.assertEqual(new_rec["url"], "https://www.youtube.com/watch?v=" + NEW)
        self.assertEqual(entry["previousVideoId"], CUR)
        self.assertTrue(entry["checkedAt"])

    def test_no_candidate_keeps_record_and_marks_checked(self):
        locks = [lockup(CUR, self.NAME + " 旧MV", "4:00")]
        rss = {CUR: "2026-01-01T00:00:00+00:00"}
        entry = self._run(locks, rss)
        self.assertEqual((entry["status"], entry["action"]), ("no_candidate", "keep"))
        self.assertIsNone(entry["record"])
        self.assertEqual(entry["reason"], "no_newer_or_better_candidate")
        self.assertTrue(entry["checkedAt"])

    def test_oembed_failure_keeps_record(self):
        locks = [lockup(NEW, self.NAME + " 新曲MV"), lockup(CUR, self.NAME + " 旧MV", "4:00")]
        rss = {CUR: "2026-01-01T00:00:00+00:00", NEW: "2026-12-20T00:00:00+00:00"}

        def fake_get(url, timeout=30, retries=3):
            if "feeds/videos.xml" in url:
                return 200, rss_xml(rss)
            return 200, channel_html(locks)

        cache = {"byKey": {}}
        with mock.patch.object(cv, "http_get", side_effect=fake_get), \
                mock.patch.object(cv, "oembed", return_value=(404, {"error": "http 404"})):
            entry = cv.refresh_team(rec("samplegirls", self.NAME, CUR, "official_mv"), cache, sleep_s=0)
        self.assertEqual((entry["status"], entry["action"], entry["record"]),
                         ("no_candidate", "keep", None))
        self.assertEqual(entry["reason"], "oembed_or_match_failed")


class AliasMatchingTests(unittest.TestCase):
    """프로필 aliases(확인된 다른 표기) — 한국어 팀명 + 영어권 채널/제목 매칭."""

    NAME = "스트레이 키즈"
    ALIASES = ["Stray Kids", "SKZ"]

    def test_title_has_team_accepts_aliases_only_when_given(self):
        title = 'Stray Kids "특(S-Class)" M/V'
        self.assertFalse(cv.title_has_team(self.NAME, title))
        self.assertTrue(cv.title_has_team(self.NAME, title, self.ALIASES))

    def test_looks_like_team_and_pick_best_accept_aliases(self):
        self.assertFalse(cv.looks_like_team(self.NAME, "Stray Kids", "StrayKids"))
        self.assertTrue(cv.looks_like_team(self.NAME, "Stray Kids", "StrayKids", "", "", self.ALIASES))
        vids = [vid('Stray Kids "특(S-Class)" M/V', video_id=NEW),
                vid("SEUNGMIN SONG by 2 S#3 - 일종의 고백", video_id="OTHEROTHERO")]
        c, kind = cv.pick_best(self.NAME, vids, self.ALIASES)
        self.assertEqual((c["videoId"], kind), (NEW, "official_mv"))
        # 별칭 없이는 제목에 팀 이름이 없는 후보로 본다(title_has_team=False → score 1)
        self.assertEqual(cv.score_candidate(self.NAME, vids[0], self.ALIASES)[1], 0)
        self.assertEqual(cv.score_candidate(self.NAME, vids[0])[1], 1)

    def test_alias_map_by_key_reads_profile_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "profiles.json"
            p.write_text(json.dumps({"teams": [
                {"name": self.NAME, "aliases": self.ALIASES},
                {"name": "별칭없음"}]}, ensure_ascii=False), encoding="utf-8")
            with mock.patch.object(cv, "PROFILES", p):
                self.assertEqual(cv.alias_map_by_key(), {cv._norm_name(self.NAME): self.ALIASES})


if __name__ == "__main__":
    unittest.main()
