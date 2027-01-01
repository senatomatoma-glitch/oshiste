"""오시스테 크레딧 0 자동화 2종 회귀 테스트 (2027-01-01).

1) scripts/oshiste_auto_merge.py — 6시간 프로필 스테이징(enriched_profiles.json) → 라이브 자동 병합.
   · 보호 가드: 키즈 3팀 · Cocotte(개인 보호) · idol-report.com/liveidol.blog 금지 · 동명이인/충돌 보류
   · 확실한 건만: status ok · bioJa(신뢰 출처) · 검증된(linkChecks.verified) 팀 공식 링크 1개 이상
   · 멤버 개인 사진·개인 X/IG/TikTok 은 병합하지 않는다(팀 단위만)
2) scripts/oshiste_sns_measure.py — YouTube·TikTok 팔로워 공개 HTML 실측 + SNS 합계 리빌드.
   · 파서(파싱 실패는 값을 만들지 않는다) · 실패 시 기존 값 보존 · 10배 이상 점프/채널ID 변경 거절
   · counts(유효 팀 수)가 달라지면 쓰지 않는다 · 저장소 스냅샷 재빌드가 현재 합계와 같다(재현성)

표준 라이브러리만 쓴다. 네트워크·실제 파일 쓰기 없음(임시 폴더 사용).
"""
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_auto_merge as am  # noqa: E402
import oshiste_sns_measure as sm  # noqa: E402


# --------------------------------------------------------------------------- 자동 병합
def _team_row(name, **extra):
    row = {"name": name, "category": "underground", "target_type": "idol", "eventCount": 2}
    row.update(extra)
    return row


def _rec(name, **extra):
    rec = {
        "name": name, "teamKey": am.norm_name(name), "slug": "goodteam",
        "status": "ok",
        "bioJa": f"{name}は東京都を拠点に活動するアイドルグループ。",
        "bioJaSource": "https://idolwatch.jp/group/12345",
        "photo": "images/goodteam.webp", "photoSource": "idolwatch_og",
        "photoSourceUrl": "https://idolwatch.jp/wp-content/uploads/2026/11/profile_goodteam.webp",
        "base": "東京", "baseKo": "도쿄", "memberCount": 2,
        "members": [
            {"name": "花子", "xUrl": "https://x.com/hanako_member", "photo": "images/goodteam-m1.webp",
             "photoSourceUrl": "https://idolwatch.jp/x1.jpg", "nameKo": "하나코"},
            {"name": "太郎", "xUrl": "https://x.com/tarou_member", "photo": "images/goodteam-m2.webp",
             "photoSourceUrl": "https://idolwatch.jp/x2.jpg", "nameKo": "타로"},
        ],
        "membersKo": ["하나코", "타로"],
        "links": {"x": "https://x.com/goodteam_official"},
        "linkChecks": {"x": {"url": "https://x.com/goodteam_official", "ok": True, "status": 200, "verified": True}},
        "evidence": "idolwatch 프로필 https://idolwatch.jp/group/12345",
        "sources": ["idolwatch.jp"],
    }
    rec.update(extra)
    return rec


class AutoMergeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "data" / "team_profiles_state" / "images").mkdir(parents=True)
        (root / "assets" / "teams").mkdir(parents=True)
        self.root = root
        # 라이브: 기존 프로필 2팀(그중 하나는 초등학생 개인 보호 Cocotte 모양)
        self.live = [
            {"name": "Cocotte", "bioJa": "Cocotteは…", "members": ["あやか", "そら"],
             "memberProfiles": [{"name": "そら", "excludeFromRanking": True, "excludeFromPromotion": True}],
             "links": {"x": "https://x.com/CocotteOfficial"}, "privacyNotice": {"ja": "…", "ko": "…"}},
            {"name": "Existing Team", "bioJa": "…", "links": {"x": "https://x.com/existing"}},
        ]
        self.teams = [
            _team_row("Cocotte"), _team_row("Existing Team"), _team_row("Good Team"),
            _team_row("Alias Row", aliasOf="Good Team"),
            _team_row("MADAMADA"), _team_row("YJC妹組(YJCダンススタジオ)"), _team_row("奈代るな(TNG撮影会)"),
            _team_row("Bad Source Team"), _team_row("Related Team"),
            _team_row("Member Name Row"), _team_row("Artist Team", target_type="artist"),
            _team_row("Protected Flags Team", excludeFromRanking=True),
        ]
        self.staged = {"goodteam": _rec("Good Team")}
        (root / "data" / "idol_team_profiles.json").write_text(
            am.dump_profiles({"version": 1, "note": "t", "teams": self.live}), encoding="utf-8")
        (root / "data" / "idol_teams.json").write_text(
            json.dumps({"teams": self.teams}, ensure_ascii=False), encoding="utf-8")
        (root / "data" / "team_social.json").write_text(json.dumps({"teams": {}}), encoding="utf-8")
        (root / "data" / "team_profiles_state" / "images" / "goodteam.webp").write_bytes(b"RIFF-webp-bytes")

    def tearDown(self):
        self.tmp.cleanup()

    def _write_stage(self):
        (self.root / "data" / "team_profiles_state" / "enriched_profiles.json").write_text(
            json.dumps({"schema": 1, "teams": self.staged}, ensure_ascii=False), encoding="utf-8")

    def _run(self, dry=False):
        self._write_stage()
        return am.apply_staged(str(self.root), dry_run=dry)

    def _live_teams(self):
        return json.loads((self.root / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))["teams"]

    def test_accepts_certain_official_profile_and_copies_only_team_photo(self):
        rep = self._run()
        self.assertEqual([m["name"] for m in rep["merged"]], ["Good Team"])
        teams = self._live_teams()
        self.assertEqual(len(teams), 3)
        row = teams[-1]
        self.assertEqual(row["name"], "Good Team")
        self.assertEqual(row["photo"], "assets/teams/goodteam.webp")
        self.assertTrue((self.root / "assets" / "teams" / "goodteam.webp").is_file())
        self.assertEqual(row["members"], ["花子", "太郎"])
        self.assertEqual(row["membersKo"], ["하나코", "타로"])
        self.assertEqual(row["links"], {"x": "https://x.com/goodteam_official"})
        self.assertNotIn("memberProfiles", row)          # 멤버 개인 사진·X 는 병합하지 않는다
        self.assertNotIn("hanako_member", json.dumps(row, ensure_ascii=False))
        self.assertTrue(row.get("bioKoPending"))
        self.assertIn("자동 병합", row["evidence"])
        # 멤버 사진 파일은 assets 로 복사되지 않는다
        self.assertFalse((self.root / "assets" / "teams" / "goodteam-m1.webp").exists())
        log = json.loads((self.root / "data" / "team_profiles_state" / "auto_merge_log.json").read_text(encoding="utf-8"))
        self.assertEqual(log["events"][-1]["merged"][0]["name"], "Good Team")

    def test_second_run_is_idempotent(self):
        self._run()
        rep2 = self._run()
        self.assertEqual(rep2["merged"], [])
        self.assertEqual(len(self._live_teams()), 3)
        self.assertIn("already_profile", {h["reason"] for h in rep2["held"]})

    def test_dry_run_writes_nothing(self):
        rep = self._run(dry=True)
        self.assertEqual([m["name"] for m in rep["merged"]], ["Good Team"])
        self.assertEqual(len(self._live_teams()), 2)
        self.assertFalse((self.root / "assets" / "teams" / "goodteam.webp").exists())
        self.assertFalse((self.root / "data" / "team_profiles_state" / "auto_merge_log.json").exists())

    def test_holds_protected_kids_and_cocotte_and_protected_flags(self):
        self.staged = {
            "madamada": _rec("MADAMADA", slug="madamada"),
            "yjc": _rec("YJC妹組(YJCダンススタジオ)", slug="yjc"),
            "nayoruna": _rec("奈代るな(TNG撮影会)", slug="nayoruna"),
            "cocottesora": _rec("Cocotte そら", slug="cocottesora"),
            "protectedflagsteam": _rec("Protected Flags Team", slug="protectedflagsteam"),
            "cocotte": _rec("Cocotte", slug="cocotte"),
        }
        rep = self._run()
        self.assertEqual(rep["merged"], [])
        reasons = {h["name"]: h["reason"] for h in rep["held"]}
        self.assertEqual(reasons["Cocotte"], "protected_personal")
        self.assertEqual(reasons["Protected Flags Team"], "protected_flags")
        for kids in am.PROTECTED_KIDS_TEAM_NAMES:
            self.assertEqual(reasons[kids], "protected_kids", kids)
        # Cocotte そら 는 そら 이름 매칭으로 이미 보호된 개인 — 이름 자체가 Cocotte 계열이라 개인 보호
        self.assertIn(reasons["Cocotte そら"], ("protected_personal", "name_is_member_of_live_profile"))
        self.assertEqual(len(self._live_teams()), 2)
        # 보호 3팀 상수는 sync_idol_stay · export_missing_profiles 와 같다
        import export_missing_profiles as emp
        self.assertEqual(tuple(am.PROTECTED_KIDS_TEAM_NAMES), tuple(emp.HOLD_KIDS_TEAM_NAMES))
        import sync_idol_stay as sid
        self.assertEqual(tuple(am.PROTECTED_KIDS_TEAM_NAMES), tuple(sid.PROTECTED_KIDS_TEAM_NAMES))

    def test_protected_kids_names_are_held_even_with_perfect_record(self):
        for name in am.PROTECTED_KIDS_TEAM_NAMES:
            self.assertTrue(am.is_protected_kids(name))
            ok, reason, _ = am.evaluate(_rec(name), {
                "live_keys": set(), "teams_by_key": {am.norm_name(name): _team_row(name)},
                "member_keys": {}, "alias_keys": {}, "link_owners": {}})
            self.assertFalse(ok, name)
            self.assertEqual(reason, "protected_kids")
        self.assertTrue(am.is_protected_kids("madamada"))
        self.assertFalse(am.is_protected_kids("MADAMADA2"))

    def test_holds_forbidden_source_even_in_evidence_text(self):
        self.staged = {"goodteam": _rec("Good Team", evidence="근거 https://idol-report.com/x/1")}
        rep = self._run()
        self.assertEqual(rep["merged"], [])
        self.assertTrue(rep["held"][0]["reason"].startswith("forbidden_source"))

    def test_holds_alias_row_member_name_artist_and_unknown_team(self):
        self.staged = {
            "aliasrow": _rec("Alias Row", slug="aliasrow"),
            "membernamerow": _rec("Member Name Row", slug="membernamerow"),
            "artistteam": _rec("Artist Team", slug="artistteam"),
            "ghost": _rec("Ghost Team", slug="ghost"),
        }
        # Member Name Row 가 라이브 프로필(Existing Team)의 멤버 이름과 같다고 가정
        live = self._live_teams()
        live[1]["members"] = ["Member Name Row"]
        (self.root / "data" / "idol_team_profiles.json").write_text(
            am.dump_profiles({"version": 1, "note": "t", "teams": live}), encoding="utf-8")
        rep = self._run()
        reasons = {h["name"]: h["reason"] for h in rep["held"]}
        self.assertEqual(reasons["Alias Row"], "alias_row")
        self.assertEqual(reasons["Member Name Row"], "name_is_member_of_live_profile")
        self.assertEqual(reasons["Artist Team"], "not_idol")
        self.assertEqual(reasons["Ghost Team"], "no_team_row")
        self.assertEqual(rep["merged"], [])

    def test_holds_unverified_or_missing_link_and_partial_status(self):
        self.staged = {
            "goodteam": _rec("Good Team", links={}, linkChecks={}),
        }
        rep = self._run()
        self.assertEqual(rep["merged"], [])
        self.assertEqual(rep["held"][0]["reason"], "no_verified_link")
        self.staged = {"goodteam": _rec("Good Team", linkChecks={"x": {"ok": False, "status": 403, "verified": False}})}
        rep = self._run()
        self.assertEqual(rep["held"][0]["reason"], "link_unverified:x")
        self.staged = {"goodteam": _rec("Good Team", status="partial")}
        rep = self._run()
        self.assertEqual(rep["held"][0]["reason"], "status_partial")

    def test_holds_when_handle_used_by_another_live_team_or_team_row_conflicts(self):
        # 다른 라이브 팀이 같은 X 핸들을 씀(대소문자만 다름)
        self.staged = {"goodteam": _rec("Good Team", links={"x": "https://x.com/Existing"},
                                        linkChecks={"x": {"verified": True}})}
        rep = self._run()
        self.assertEqual(rep["held"][0]["reason"], "handle_used_by_other_team:x:existing")
        # 팀 행(idol_teams)에 이미 다른 X 링크
        for t in self.teams:
            if t["name"] == "Good Team":
                t["links"] = {"x": "https://x.com/something_else"}
        (self.root / "data" / "idol_teams.json").write_text(json.dumps({"teams": self.teams}, ensure_ascii=False), encoding="utf-8")
        self.staged = {"goodteam": _rec("Good Team")}
        rep = self._run()
        self.assertEqual(rep["held"][0]["reason"], "link_conflict_team_row:x")

    def test_holds_two_staging_candidates_sharing_one_handle(self):
        self.staged = {
            "goodteam": _rec("Good Team", slug="goodteam"),
            "relatedteam": _rec("Related Team", slug="relatedteam"),
        }
        rep = self._run()
        self.assertEqual(rep["merged"], [])
        self.assertTrue(all(h["reason"].startswith("shared_handle_in_staging") for h in rep["held"]))

    def test_rebuild_totals_no_cache_is_noop(self):
        res = sm.rebuild_totals(str(self.root), write=False)
        self.assertEqual(res["changed"], False)
        self.assertEqual(res.get("skipped"), "no_cache")


# --------------------------------------------------------------------------- 실측 파서
YT_HTML = (
    '<html><script>var ytInitialData = {"metadata":{"channelMetadataRenderer":'
    '{"title":"Test Channel","externalId":"UC1234567890abcdefghij"}},"header":{"pageHeaderRenderer":'
    '{"content":{"pageHeaderViewModel":{"metadata":{"contentMetadataViewModel":{"metadataRows":'
    '[{"metadataParts":[{"accessibilityLabel":"チャンネル登録者数 1.23万人、339 本の動画"}]}]}}}}}}};</script></html>'
)


def _tt_html(unique_id="good_idol", followers="12345", status_code=0):
    data = {"__DEFAULT_SCOPE__": {"webapp.user-detail": {
        "statusCode": status_code,
        "userInfo": {"user": {"uniqueId": unique_id, "nickname": "N"},
                     "statsV2": {"followerCount": followers}}}}}
    return '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">%s</script>' % json.dumps(data)


class SnsMeasureParseTests(unittest.TestCase):
    def test_youtube_channel_parse_万_rounding_and_channel_id(self):
        out = sm.parse_yt_channel(YT_HTML)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["subscribers"], 12300)
        self.assertEqual(out["channelId"], "UC1234567890abcdefghij")
        self.assertEqual(out["channelTitle"], "Test Channel")

    def test_youtube_parse_never_invents_number(self):
        self.assertEqual(sm.parse_yt_channel("<html>no data</html>")["status"], "failed")
        self.assertIsNone(sm.parse_yt_channel("<html>no data</html>")["subscribers"])
        self.assertEqual(sm.parse_yt_label("チャンネル登録者数 非公開"), (None, None))

    def test_tiktok_profile_parse_statsV2(self):
        out = sm.parse_tiktok_profile(_tt_html(), "good_idol")
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["followers"], 12345)
        # 핸들이 다르면 오매칭 → 값 없음
        self.assertEqual(sm.parse_tiktok_profile(_tt_html(unique_id="other"), "good_idol")["status"], "mismatch")
        self.assertIsNone(sm.parse_tiktok_profile(_tt_html(unique_id="other"), "good_idol")["followers"])
        # 없는 계정
        self.assertEqual(sm.parse_tiktok_profile(_tt_html(followers="0", status_code=10201), "good_idol")["status"], "not_found")
        # 캡차는 blocked
        self.assertEqual(sm.parse_tiktok_profile("<html>tiktok-verify-page</html>", "good_idol")["status"], "blocked")

    def test_measure_records_cache_and_preserves_on_failure(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "data").mkdir()
        (root / "data" / "idol_sns_totals.json").write_text(json.dumps({"teams": [
            {"name": "Alpha", "youtube": 1000, "tiktok": 500},
        ]}), encoding="utf-8")
        (root / "data" / "idol_team_profiles.json").write_text(json.dumps({"teams": [
            {"name": "Alpha", "links": {"youtube": "https://www.youtube.com/@alpha_ch",
                                        "tiktok": "https://www.tiktok.com/@alpha_tt"}}]}), encoding="utf-8")

        def fake_http(url, headers, **kw):
            if "youtube.com" in url:
                return 200, YT_HTML
            return 200, _tt_html("alpha_tt", "777")

        rep = sm.measure(str(root), budget_s=999, sleep_fn=lambda s: None, http_fn=fake_http)
        self.assertEqual(rep["youtube"]["ok"], 1)
        self.assertEqual(rep["tiktok"]["ok"], 1)
        cache = json.loads((root / "data" / "team_profiles_state" / "sns_measure" / "cache.json").read_text(encoding="utf-8"))
        self.assertEqual(cache["youtube"]["Alpha"]["subscribers"], 12300)
        self.assertEqual(cache["tiktok"]["Alpha"]["followers"], 777)
        # 이번엔 전부 실패 — 기존에 잡아 둔 값이 지워지지 않는다
        sm.measure(str(root), budget_s=999, sleep_fn=lambda s: None, http_fn=lambda url, headers, **kw: (503, None))
        cache2 = json.loads((root / "data" / "team_profiles_state" / "sns_measure" / "cache.json").read_text(encoding="utf-8"))
        self.assertEqual(cache2["youtube"]["Alpha"]["subscribers"], 12300)
        self.assertEqual(cache2["tiktok"]["Alpha"]["followers"], 777)
        self.assertNotEqual(cache2["youtube"]["Alpha"]["status"], "ok")

    def test_overlay_guards_ratio_jump_channel_change_url_change(self):
        items = [{"team": "Alpha", "url": "https://www.youtube.com/@alpha_ch", "channelId": "UCold",
                  "subscribers": 1000, "status": "ok"}]
        stats = {"url_changed": 0, "channel_changed": 0, "ratio_jump": 0}
        base = {"team": "Alpha", "url": "https://www.youtube.com/@alpha_ch", "status": "ok", "subscribers": 20000,
                "channelId": "UCold", "checkedAt": "2027-01-01T12:00:00+09:00"}
        # 10배 점프
        n = sm._apply_youtube_overlay(copy.deepcopy(items), {"Alpha": dict(base, subscribers=999999)}, stats)
        self.assertEqual(n, 0)
        self.assertEqual(stats["ratio_jump"], 1)
        # 채널ID 변경
        n = sm._apply_youtube_overlay(copy.deepcopy(items), {"Alpha": dict(base, subscribers=1500, channelId="UCnew")}, stats)
        self.assertEqual(n, 0)
        self.assertEqual(stats["channel_changed"], 1)
        # 링크 변경
        n = sm._apply_youtube_overlay(copy.deepcopy(items), {"Alpha": dict(base, subscribers=1500, url="https://www.youtube.com/@other")}, stats)
        self.assertEqual(n, 0)
        self.assertEqual(stats["url_changed"], 1)
        # 정상 갱신
        upd = copy.deepcopy(items)
        n = sm._apply_youtube_overlay(upd, {"Alpha": dict(base, subscribers=1500)}, stats)
        self.assertEqual(n, 1)
        self.assertEqual(upd[0]["subscribers"], 1500)
        self.assertEqual(upd[0]["measuredBy"], "oshiste_sns_measure")
        # 실패 상태는 아무것도 바꾸지 않는다
        upd2 = copy.deepcopy(items)
        n = sm._apply_youtube_overlay(upd2, {"Alpha": dict(base, status="http_503")}, stats)
        self.assertEqual(n, 0)
        self.assertEqual(upd2[0]["subscribers"], 1000)


class SnsTotalsSnapshotReproTests(unittest.TestCase):
    """data/sns_sources 스냅샷(2026-12-30)으로 현재 idol_sns_totals.json 이 재현되고, cache 없이는 바뀌지 않는다."""

    def test_sources_snapshot_matches_totals_and_rebuild_with_empty_cache_is_noop(self):
        cur = json.loads((ROOT / "data" / "idol_sns_totals.json").read_text(encoding="utf-8"))
        res = sm.rebuild_totals(str(ROOT), write=False)   # 저장소 캐시가 있으면 덮어씌워 계산만 한다(쓰기 없음)
        self.assertNotIn("no_sources", str(res.get("skipped")), res)
        self.assertEqual(res["changed"], False)           # write=False 이므로 파일은 그대로
        cur2 = json.loads((ROOT / "data" / "idol_sns_totals.json").read_text(encoding="utf-8"))
        self.assertEqual(cur, cur2)
        # 스냅샷 파일이 모두 있다
        for name in [sm.SNAPSHOT_FILES["yt"], sm.SNAPSHOT_FILES["yt_batch2"], sm.SNAPSHOT_FILES["ig"],
                     sm.SNAPSHOT_FILES["tt"], sm.SNAPSHOT_FILES["tt_batch2"]] + sm.SNAPSHOT_FILES["yt_aimi"]:
            self.assertTrue((ROOT / "data" / "sns_sources" / name).is_file(), name)
        # counts(유효 팀 수)는 자동 실측으로 바뀌지 않는다 — 5분 CI 테스트의 고정값
        # 2027-01-01 솔로 SNS 복구: X 미등록 솔로 169팀(x: null) 포함 → teams 1,555
        self.assertEqual(cur["counts"]["youtube"], 1182)
        self.assertEqual(cur["counts"]["tiktok"], 771)
        self.assertEqual(cur["counts"]["instagram"], 729)
        self.assertEqual(cur["counts"]["teams"], 1555)
        self.assertEqual(cur["counts"]["x"], 1386)
        self.assertEqual(cur["counts"]["soloRecovered"], 169)


class PortalDuplicateDropTests(unittest.TestCase):
    """2027-01-01 12:10 JST — 1/1 「IDOL LIVE JAPAN 年越しSP」 중복 행(portal-idol-c644b32331) 드롭."""

    def test_1_1_duplicate_event_is_dropped(self):
        import sync_idol_stay as sid
        self.assertIn("portal-idol-c644b32331", sid.DROPPED_EVENT_IDS)
        kept, dropped = sid.drop_duplicate_events([{"id": "portal-idol-c644b32331"}, {"id": "keep-me"}])
        self.assertEqual(dropped, 1)
        self.assertEqual([e["id"] for e in kept], ["keep-me"])


if __name__ == "__main__":
    unittest.main()
