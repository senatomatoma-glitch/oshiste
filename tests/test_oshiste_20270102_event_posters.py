# -*- coding: utf-8 -*-
"""2027-01-02 오시스테 이벤트 포스터 A안 — 수집기(도메인별 추출·공용 로고 필터·증분 캐시·사이드카 스키마) 회귀.

- scripts/collect_event_posters.py: 순수 함수(extract_poster · select_targets · needs_check · build_sidecar)와
  네트워크 없는 mock 세션으로 캐시/중복 URL 공유를 검증한다(실제 HTTP 0건).
- data/idol_event_posters.json: 사이드카 스키마 + P0 경량화(메인 JSON·청크·HTML 페이로드에 포스터 데이터 0).
"""
import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collect_event_posters as C  # noqa: E402

JST = C.JST
NOW = datetime.datetime(2027, 1, 2, 15, 0, 0, tzinfo=JST)


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class ExtractPosterTests(unittest.TestCase):
    def test_ticketdive_full_and_line_thumb(self):
        html = ('<meta property="og:image" content="https://storage.googleapis.com/ticketdive/ogp.webp">'
                '<div style="background:url(&quot;https://storage.googleapis.com/playyte-ticket-prod_event/'
                'Taq9TZOhYYdWL4LtgwrR_164877_1795708883865.webp&quot;)"></div>'
                '<img src="https://storage.googleapis.com/playyte-ticket-prod_event/'
                'Taq9TZOhYYdWL4LtgwrR_164877_1795708883865_line.jpeg">')
        got, note = C.extract_poster("https://ticketdive.com/event/floatcode0004", html)
        self.assertEqual(got["source"], "TicketDive")
        self.assertTrue(got["full"].endswith("Taq9TZOhYYdWL4LtgwrR_164877_1795708883865.webp"))
        self.assertTrue(got["thumb"].endswith("Taq9TZOhYYdWL4LtgwrR_164877_1795708883865_line.jpeg"))
        self.assertEqual(note, "playyte-ticket-prod_event")

    def test_ticketdive_generic_og_is_not_used_and_line_thumb_derived(self):
        # og:image 공용 ogp.webp 뿐이고 _line URL 은 HTML 에 없어도 full 에서 _line.jpeg 를 유도한다
        html = ('<meta property="og:image" content="https://storage.googleapis.com/ticketdive/ogp.webp">'
                '<script>var p="https:\\/\\/storage.googleapis.com\\/playyte-ticket-prod_event\\/'
                'abcDEF_123_999.webp";</script>')
        got, _ = C.extract_poster("https://t-dv.com/abc123", html)
        self.assertEqual(got["thumb"], "https://storage.googleapis.com/playyte-ticket-prod_event/abcDEF_123_999_line.jpeg")
        self.assertEqual(got["full"], "https://storage.googleapis.com/playyte-ticket-prod_event/abcDEF_123_999.webp")

    def test_ticketdive_no_fv_image_is_none(self):
        got, note = C.extract_poster("https://ticketdive.com/event/x",
                                     '<meta property="og:image" content="https://storage.googleapis.com/ticketdive/ogp.webp">')
        self.assertIsNone(got)
        self.assertEqual(note, "no_poster_image")

    def test_livepocket_og_image(self):
        html = ('<meta property="og:image" content="https://livepocket.jp/public/event_image/filename/737512/abc.webp">')
        got, note = C.extract_poster("https://livepocket.jp/e/abcde", html)
        self.assertEqual(got, {"thumb": "https://livepocket.jp/public/event_image/filename/737512/abc.webp",
                               "full": "https://livepocket.jp/public/event_image/filename/737512/abc.webp",
                               "source": "LivePocket"})
        self.assertEqual(note, "og:image")

    def test_livepocket_generic_og_falls_back_to_event_image_in_html(self):
        html = ('<meta property="og:image" content="https://livepocket.jp/packs/user/media/images/'
                'ogp_image-7753424e3d1955f54264.jpg">'
                '<div data-bg="https://livepocket.jp/public/event_image/filename/738913/xyz.webp"></div>')
        got, note = C.extract_poster("https://livepocket.jp/e/ryilp", html)
        self.assertEqual(got["full"], "https://livepocket.jp/public/event_image/filename/738913/xyz.webp")
        self.assertEqual(note, "page:event_image")
        # 공용 ogp 뿐이고 이벤트 이미지도 없으면 포스터 없음
        got2, note2 = C.extract_poster("https://livepocket.jp/e/none",
                                       '<meta property="og:image" content="https://livepocket.jp/packs/user/media/images/ogp_image-7753424e3d1955f54264.jpg">')
        self.assertIsNone(got2)
        self.assertEqual(note2, "no_poster_image")

    def test_tiget_og_and_protocol_relative_and_audience_page_excluded(self):
        html = ('<meta property="og:image" content="//d13rtcers002cb.cloudfront.net/images/333727fc-ac03-40e4-bb11-352ef6211d50">')
        got, _ = C.extract_poster("https://tiget.net/events/12345", html)
        self.assertEqual(got["full"], "https://d13rtcers002cb.cloudfront.net/images/333727fc-ac03-40e4-bb11-352ef6211d50")
        self.assertEqual(got["source"], "TIGET")
        # /audiences/new?ticket_type_id= 신청 페이지 → 제외
        got2, note2 = C.extract_poster("https://tiget.net/audiences/new?ticket_type_id=1054150", html)
        self.assertIsNone(got2)
        self.assertEqual(note2, "audience_page")
        # 로그인 리다이렉트(/users/sign_in)도 제외
        got3, _ = C.extract_poster("https://tiget.net/users/sign_in", html)
        self.assertIsNone(got3)
        # 공용 ogimage-… 해시 png → 포스터 아님
        got4, note4 = C.extract_poster("https://tiget.net/events/1",
                                       '<meta property="og:image" content="//d13rtcers002cb.cloudfront.net/assets/ogimage-64b99dc24a.png">')
        self.assertIsNone(got4)
        self.assertEqual(note4, "no_poster_image")

    def test_korean_ticket_sites_and_eplus_og(self):
        cases = [
            ("https://ticketlink.co.kr/product/1",
             '<meta property="og:image" content="https://image.toast.com/aaaaab/ticketlink/TKL_4/pst.jpg">', "Ticketlink"),
            ("https://world.nol.com/en/ticket/1",
             '<meta property="og:image" content="https://ticketimage.interpark.com/Play/image/large/26/26016892_p.gif">', "NOL World"),
            ("https://ticket.melon.com/performance/index.htm?prodId=1",
             '<meta property="og:image" content="https://cdnticket.melon.co.kr/resource/image/upload/p/a.jpg">', "Melon Ticket"),
            ("https://eplus.jp/sf/detail/4598410001",
             '<meta property="og:image" content="https://eplus.jp/s/image/459841/0001/000/4598410001_1.jpg">', "e+"),
        ]
        for url, html, source in cases:
            got, note = C.extract_poster(url, html)
            self.assertIsNotNone(got, url)
            self.assertEqual(got["source"], source)
            self.assertEqual(note, "og:image")
            self.assertEqual(got["thumb"], got["full"])

    def test_generic_og_markers_are_filtered(self):
        for bad in ("https://storage.googleapis.com/ticketdive/ogp.webp",
                    "https://livepocket.jp/packs/user/media/images/ogp_image-7753424e3d1955f54264.jpg",
                    "https://d13rtcers002cb.cloudfront.net/assets/ogimage-64b99dc.png",
                    "https://eplus.jp/s/eplus/img/webclip.png", ""):
            self.assertTrue(C.is_generic_og(bad), bad)
        self.assertFalse(C.is_generic_og("https://eplus.jp/s/image/459841/0001/000/4598410001_1.jpg"))

    def test_eplus_generic_og_falls_back_to_page_image(self):
        html = ('<meta property="og:image" content="https://eplus.jp/s/eplus/img/webclip.png">'
                '<img src="https://eplus.jp/s/image/435869/0001/000/4358690001_4.jpg">')
        got, note = C.extract_poster("https://eplus.jp/diig/", html)
        self.assertIsNotNone(got)
        self.assertTrue(got["full"].endswith("4358690001_4.jpg"))
        self.assertEqual(note, "page:image")

    def test_unsupported_host_is_none(self):
        got, note = C.extract_poster("https://example.com/e/1",
                                     '<meta property="og:image" content="https://example.com/p.jpg">')
        self.assertIsNone(got)
        self.assertEqual(note, "unsupported")

    def test_pia_blocked_without_http(self):
        session = mock.Mock()
        session.get.side_effect = AssertionError("w.pia.jp 는 요청하면 안 된다")
        res = C.resolve_url(session, "https://w.pia.jp/t/foo/", img_delay=0)
        self.assertEqual(res["status"], "blocked")
        session.get.assert_not_called()


class SelectTargetsTests(unittest.TestCase):
    def _ev(self, eid, start, *, end=None, cat="chika", region="tokyo", url=None, ticket=True):
        ev = {"id": eid, "start": start, "end": end or start, "cat": cat, "region": region}
        if ticket:
            ev["ticketUrl"] = url if url is not None else ("https://ticketdive.com/event/" + eid)
        return ev

    def test_priority_tiers_and_exclusions(self):
        today = "2027-01-02"
        evs = [
            self._ev("ended", "2027-01-01", end="2027-01-01"),
            self._ev("other-nonkpop", "2027-02-01", region="kobe"),
            self._ev("no-ticket", "2027-01-02", ticket=False),
            self._ev("unsupported", "2027-01-02", url="https://example.com/e/1"),
            self._ev("d3", "2027-01-05"),
            self._ev("d7", "2027-01-09"),
            self._ev("kpop-far", "2027-03-01", cat="kpop", region="korea"),
            self._ev("osaka-far", "2027-02-10", region="osaka"),
            self._ev("tokyo-far", "2027-02-11", region="tokyo"),
            self._ev("today", "2027-01-02"),
            self._ev("today-pia", "2027-01-02", url="https://w.pia.jp/t/foo/"),
            self._ev("d1-kpop", "2027-01-03", cat="kpop"),
            self._ev("d1-chika", "2027-01-03"),
            self._ev("ongoing", "2027-01-01", end="2027-01-03"),
        ]
        out = [e["id"] for e in C.select_targets(evs, today, budget=0)]
        self.assertNotIn("ended", out)
        self.assertNotIn("other-nonkpop", out)
        self.assertNotIn("no-ticket", out)
        self.assertNotIn("unsupported", out)
        tier0 = {"today", "today-pia", "ongoing"}
        self.assertEqual(set(out[:3]), tier0, "① 오늘(진행 중 포함)이 맨 앞")
        # ② 오늘~+7일: 같은 날짜면 K-POP 먼저
        self.assertLess(out.index("d1-kpop"), out.index("d1-chika"))
        self.assertLess(out.index("d1-chika"), out.index("d3"))
        self.assertLess(out.index("d3"), out.index("d7"))
        # ③ K-POP(나머지) 이 ④ 오사카·도쿄(나머지) 보다 먼저
        self.assertLess(out.index("d7"), out.index("kpop-far"))
        self.assertLess(out.index("kpop-far"), out.index("osaka-far"))
        self.assertLess(out.index("osaka-far"), out.index("tokyo-far"))
        # budget 적용
        self.assertEqual(len(C.select_targets(evs, today, budget=4)), 4)

    def test_window_includes_events_starting_today_plus_7_days(self):
        today = "2027-01-02"
        evs = [self._ev("in", "2027-01-09"), self._ev("out", "2027-01-10")]
        out = [e["id"] for e in C.select_targets(evs, today, budget=0)]
        self.assertEqual(out[0], "in")
        self.assertIn("out", out)  # 도쿄 이벤트 → ④ 로 들어옴(범위 밖은 아님)


class CacheAndSidecarTests(unittest.TestCase):
    def test_needs_check_cooldown(self):
        ok = {"status": "ok", "checkedAt": NOW.isoformat(), "poster": {"thumb": "https://x/t.jpg"}}
        self.assertFalse(C.needs_check(ok, NOW + datetime.timedelta(days=30)))
        self.assertTrue(C.needs_check(ok, NOW, force=True))
        recent_fail = {"status": "failed", "checkedAt": (NOW - datetime.timedelta(hours=5)).isoformat()}
        self.assertFalse(C.needs_check(recent_fail, NOW))
        old_fail = {"status": "no_poster", "checkedAt": (NOW - datetime.timedelta(hours=73)).isoformat()}
        self.assertTrue(C.needs_check(old_fail, NOW))
        blocked_recent = {"status": "blocked", "checkedAt": (NOW - datetime.timedelta(days=2)).isoformat()}
        self.assertFalse(C.needs_check(blocked_recent, NOW), "blocked 는 30일 쿨다운")
        self.assertTrue(C.needs_check(None, NOW))

    def test_build_sidecar_only_ok_and_sorted(self):
        events = [{"id": "b"}, {"id": "a"}, {"id": "c"}]
        state = {
            "b": {"status": "ok", "url": "https://livepocket.jp/e/x",
                  "poster": {"thumb": "https://livepocket.jp/t.webp", "full": "https://livepocket.jp/f.webp", "source": "LivePocket"}},
            "a": {"status": "ok", "url": "https://ticketdive.com/event/x",
                  "poster": {"thumb": "https://storage.googleapis.com/t_line.jpeg", "full": "https://storage.googleapis.com/t.webp", "source": "TicketDive"}},
            "c": {"status": "no_poster", "url": "https://tiget.net/events/1"},
            "gone": {"status": "ok", "url": "https://tiget.net/events/2",
                     "poster": {"thumb": "https://t/f", "full": "https://t/f", "source": "TIGET"}},
        }
        doc = C.build_sidecar(state, events, NOW)
        self.assertEqual(doc["schema"], C.SCHEMA_OUT)
        self.assertEqual(doc["count"], 2)
        self.assertEqual(list(doc["posters"].keys()), ["a", "b"], "이벤트 id 사전순 · ok 만 · 없는 이벤트 제외")
        self.assertEqual(doc["generatedAt"], "2027-01-02T15:00:00+09:00")
        self.assertEqual(set(doc["posters"]["a"].keys()), {"thumb", "full", "source"})
        # source 가 비어 있으면 URL 도메인으로 채운다
        state["a"]["poster"]["source"] = ""
        doc2 = C.build_sidecar(state, events, NOW)
        self.assertEqual(doc2["posters"]["a"]["source"], "TicketDive")

    def test_prune_sidecar_drops_rolled_over_and_skips_rewrite_when_same(self):
        """sync_idol_stay 가 매 동기화마다 사이드카를 플래너 기준으로 정리한다.

        롤오버된 id 는 사이드카에서 빠지고(수집 캐시 state 는 유지), posters 맵이 같으면 generatedAt 을
        바꿔 다시 쓰지 않는다(불필요한 커밋 0).
        """
        import os
        import tempfile
        state = {
            "a": {"status": "ok", "url": "https://livepocket.jp/e/x",
                  "poster": {"thumb": "https://livepocket.jp/t.webp", "full": "https://livepocket.jp/f.webp", "source": "LivePocket"}},
            "gone": {"status": "ok", "url": "https://ticketdive.com/event/x",
                     "poster": {"thumb": "https://storage.googleapis.com/t_line.jpeg", "full": "https://storage.googleapis.com/t.webp", "source": "TicketDive"}},
            "c": {"status": "no_poster", "url": "https://tiget.net/events/1"},
        }
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "data"))
            state_path = os.path.join(td, "data", "idol_event_posters_state.json")
            out_path = os.path.join(td, "data", "idol_event_posters.json")
            with open(state_path, "w", encoding="utf-8") as fh:
                json.dump({"schema": C.SCHEMA_STATE, "entries": state}, fh)
            # state 의 ok 전체가 들어 있는 옛 사이드카(롤오버 포함)
            with open(out_path, "w", encoding="utf-8") as fh:
                json.dump(C.build_sidecar(state, [{"id": "a"}, {"id": "gone"}, {"id": "c"}], NOW), fh)
            events = [{"id": "a"}, {"id": "c"}]
            self.assertTrue(C.prune_sidecar(td, events, NOW), "롤오버 id 가 있으면 정리한다")
            doc = json.loads(open(out_path, encoding="utf-8").read())
            self.assertEqual(list(doc["posters"].keys()), ["a"])
            self.assertEqual(doc["count"], 1)
            before = open(out_path, encoding="utf-8").read()
            later = NOW + datetime.timedelta(hours=6)
            self.assertFalse(C.prune_sidecar(td, events, later), "변동 없으면 다시 쓰지 않는다")
            self.assertEqual(open(out_path, encoding="utf-8").read(), before, "generatedAt 유지")
            # state 캐시는 그대로(롤오버된 gone 도 ok 기록 유지 → 플래너에 돌아오면 재사용)
            st = json.loads(open(state_path, encoding="utf-8").read())["entries"]
            self.assertEqual(st["gone"]["status"], "ok")

    def test_collect_shares_one_page_economy_across_events_with_same_url(self):
        url = "https://ticketdive.com/event/shared"
        events = [
            {"id": "e1", "start": "2027-01-02", "end": "2027-01-02", "cat": "chika", "region": "osaka", "ticketUrl": url},
            {"id": "e2", "start": "2027-01-02", "end": "2027-01-02", "cat": "chika", "region": "osaka", "ticketUrl": url},
        ]
        state = {}
        calls = []

        def fake_resolve(session, u, img_delay=0.0):
            calls.append(u)
            return {"status": "ok", "poster": {"thumb": "https://t/t_line.jpeg", "full": "https://t/t.webp",
                                                "source": "TicketDive"}, "reason": "playyte-ticket-prod_event"}

        saved = []
        with mock.patch.object(C, "resolve_url", side_effect=fake_resolve):
            stats = C.collect(events, state, object(), NOW, budget=0, delay=0, img_delay=0,
                              on_state_change=lambda s: saved.append(dict(s)))
        self.assertEqual(calls, [url], "같은 URL 은 페이지 1회 요청")
        self.assertEqual(stats["ok"], 1)
        self.assertEqual(stats["fetched"], 1)
        self.assertEqual(state["e1"]["status"], "ok")
        self.assertEqual(state["e2"]["status"], "ok")
        self.assertEqual(state["e1"]["attempts"], 1)
        self.assertEqual(state["e2"]["poster"]["full"], "https://t/t.webp")
        self.assertTrue(saved, "상태 변경 콜백(파일 저장 훅) 호출")

    def test_collect_skips_ok_and_recent_failures(self):
        events = [
            {"id": "ok1", "start": "2027-01-02", "end": "2027-01-02", "cat": "chika", "region": "osaka",
             "ticketUrl": "https://ticketdive.com/event/ok1"},
            {"id": "fail1", "start": "2027-01-02", "end": "2027-01-02", "cat": "chika", "region": "osaka",
             "ticketUrl": "https://ticketdive.com/event/fail1"},
        ]
        state = {
            "ok1": {"status": "ok", "checkedAt": NOW.isoformat(), "attempts": 1,
                    "poster": {"thumb": "https://t/t_line.jpeg", "full": "https://t/t.webp", "source": "TicketDive"}},
            "fail1": {"status": "failed", "checkedAt": (NOW - datetime.timedelta(hours=1)).isoformat(), "attempts": 1},
        }
        with mock.patch.object(C, "resolve_url", side_effect=AssertionError("쿨다운 중에는 요청하면 안 된다")):
            stats = C.collect(events, state, object(), NOW, budget=0, delay=0, img_delay=0)
        self.assertEqual(stats["fetched"], 0)
        self.assertEqual(stats["skipped"], 2)

    def test_image_magic_and_verify_poster_fallbacks(self):
        jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 16
        webp = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 8
        html_bytes = b"<!DOCTYPE html><html>" + b" " * 20
        self.assertTrue(C._is_image_magic(jpeg))
        self.assertTrue(C._is_image_magic(webp))
        self.assertFalse(C._is_image_magic(html_bytes))
        self.assertFalse(C._is_image_magic(b""))

        session = object()
        poster = {"thumb": "https://i/thumb.jpeg", "full": "https://i/full.webp", "source": "TicketDive"}
        with mock.patch.object(C, "probe_image", side_effect=[{"ok": True, "bytes": 100}, {"ok": False, "status": 404}]):
            got, note = C.verify_poster(session, poster, img_delay=0)
        self.assertEqual(note, "ok")
        self.assertEqual(got["full"], poster["thumb"], "원본 실패 시 원본=썸네일로 대체")
        with mock.patch.object(C, "probe_image", side_effect=[{"ok": False, "status": 404}, {"ok": True, "bytes": 900}]):
            got2, note2 = C.verify_poster(session, poster, img_delay=0)
        self.assertEqual(note2, "thumb_fallback_full")
        self.assertEqual(got2["thumb"], poster["full"], "썸네일 실패 시 원본으로 대체")
        with mock.patch.object(C, "probe_image", side_effect=[{"ok": False}, {"ok": False}]):
            got3, note3 = C.verify_poster(session, poster, img_delay=0)
        self.assertIsNone(got3)
        self.assertEqual(note3, "image_unreachable")
        single = {"thumb": "https://i/only.webp", "full": "https://i/only.webp", "source": "LivePocket"}
        with mock.patch.object(C, "probe_image", side_effect=[{"ok": True, "bytes": 50}]):
            got4, _ = C.verify_poster(session, single, img_delay=0)
        self.assertEqual(got4["full"], "https://i/only.webp")


class SidecarFileTests(unittest.TestCase):
    """실제 커밋된 사이드카 data/idol_event_posters.json 의 스키마·P0 경량화 불변식."""

    @classmethod
    def setUpClass(cls):
        cls.doc = load("data/idol_event_posters.json")
        cls.events = load("data/idol_planner_events.json")["events"]
        cls.ids = {e["id"] for e in cls.events}

    def test_sidecar_schema_and_entries_valid(self):
        doc = self.doc
        self.assertEqual(doc["schema"], "oshiste-event-posters-v1")
        self.assertEqual(doc["count"], len(doc["posters"]))
        self.assertGreaterEqual(doc["count"], 300, "1차 배포 실측 300건 이상")
        stale = []
        for eid, p in doc["posters"].items():
            if eid not in self.ids:
                stale.append(eid)
            self.assertEqual(set(p.keys()), {"thumb", "full", "source"})
            for k in ("thumb", "full"):
                self.assertTrue(p[k].startswith("https://"), "%s %s" % (eid, k))
            self.assertTrue(p["source"], eid)
        # 2027-01-02 — 당일 공연이 실제 종료 시각을 지나 플래너에서 롤오버되면 사이드카에만 남는다(당일 5건).
        # 사이드카는 이벤트 id 키의 핫링크 보관소라 롤오버된 소수는 허용하되, planner 에 있는 비율은 95% 이상이어야 한다.
        self.assertLessEqual(len(stale), 20, stale)
        self.assertGreaterEqual(len(doc["posters"]) - len(stale), int(len(doc["posters"]) * 0.95), stale)
        # 1/2 핵심 공연 float code 0004 포스터 수집 + TicketDive 경량 _line.jpeg 썸네일.
        # 공연 종료 시각이 지나 플래너에서 롤오버되면 build_sidecar 가 플래너 밖 id 를 빼므로(설계)
        # 사이드카에서는 사라진다 → 수집 캐시(state)에서 확인하고, 아직 플래너에 있으면 사이드카에도 있어야 한다.
        state = load("data/idol_event_posters_state.json").get("entries") or {}
        fe = state.get("portal-idol-38ad546d07") or {}
        self.assertEqual(fe.get("status"), "ok", "float code 0004 수집 캐시 ok")
        fposter = fe.get("poster") or {}
        self.assertEqual(fposter.get("source"), "TicketDive")
        self.assertTrue(fposter.get("thumb", "").endswith("_line.jpeg"))
        self.assertTrue(fposter.get("full", "").endswith(".webp"))
        if "portal-idol-38ad546d07" in self.ids:
            fp = doc["posters"].get("portal-idol-38ad546d07")
            self.assertIsNotNone(fp, "오늘(1/2) float code 0004 포스터 수집")
            self.assertEqual(fp["source"], "TicketDive")
            self.assertTrue(fp["thumb"].endswith("_line.jpeg"))
            self.assertTrue(fp["full"].endswith(".webp"))
        # TicketDive 수집분은 경량 _line.jpeg 썸네일 + 원본 .webp 조합을 쓴다(실제 사이드카에 존재)
        td = [p for p in doc["posters"].values() if p["source"] == "TicketDive"]
        self.assertTrue(any(p["thumb"].endswith("_line.jpeg") and p["full"].endswith(".webp") for p in td))

    def test_p0_no_poster_data_in_main_payloads(self):
        # 메인 JSON·청크·HTML 페이로드에 포스터 URL 이 새지 않는다(사이드카 전용).
        planner_text = (ROOT / "data/idol_planner_events.json").read_text(encoding="utf-8")
        self.assertNotIn("playyte-ticket-prod_event", planner_text)
        self.assertNotIn("idol_event_posters", planner_text)
        chunks = sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json"))
        self.assertTrue(chunks)
        for cp in chunks[:3]:
            txt = cp.read_text(encoding="utf-8")
            self.assertNotIn("playyte-ticket-prod_event", txt, cp.name)
            self.assertNotIn("poster-thumb", txt, cp.name)
        html = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        self.assertNotIn("playyte-ticket-prod_event", html[:400000])
        self.assertNotIn("poster-thumb", html[:20000], "상단 HTML 에 썸네일 마크업 인라인 없음")


class SyncHookTests(unittest.TestCase):
    """Sheet Sync(POSTER_COLLECT 훅) — opt-out · pending 0 무요청 · 예외 격리 · 상한 전달.

    전부 mock 세션/가짜 temp 디렉터리로 돌린다(실제 HTTP 0건 · 레포 파일 수정 0).
    """

    OK_E1 = {"status": "ok", "checkedAt": "2027-01-02T10:00:00+09:00", "attempts": 1,
             "url": "https://livepocket.jp/e/x",
             "poster": {"thumb": "https://livepocket.jp/t.webp", "full": "https://livepocket.jp/t.webp",
                        "source": "LivePocket"}}

    @staticmethod
    def _ev(eid, url, start="2027-01-03"):
        return {"id": eid, "start": start, "end": start, "cat": "chika", "region": "osaka",
                "ticketUrl": url}

    def _mkbase(self, td, state=None, sidecar=None):
        data = os.path.join(td, "data")
        os.makedirs(data, exist_ok=True)
        state_path = os.path.join(data, "idol_event_posters_state.json")
        out_path = os.path.join(data, "idol_event_posters.json")
        if state is not None:
            with open(state_path, "w", encoding="utf-8") as fh:
                json.dump({"schema": C.SCHEMA_STATE, "updatedAt": "2027-01-02T10:00:00+09:00",
                           "entries": state}, fh)
        if sidecar is not None:
            with open(out_path, "w", encoding="utf-8") as fh:
                json.dump(sidecar, fh)
        return state_path, out_path

    @staticmethod
    def _read(path):
        return Path(path).read_text(encoding="utf-8")

    def test_opt_out_env_skips_without_request_or_write(self):
        with tempfile.TemporaryDirectory() as td:
            state_path, out_path = self._mkbase(
                td, {"e1": self.OK_E1},
                {"schema": C.SCHEMA_OUT, "generatedAt": "old", "count": 0, "posters": {}})
            before = (self._read(state_path), self._read(out_path))
            events = [self._ev("new1", "https://livepocket.jp/e/new1")]
            with mock.patch.object(C, "make_session", side_effect=AssertionError("opt-out 인데 세션 생성")), \
                    mock.patch.object(C, "resolve_url", side_effect=AssertionError("opt-out 인데 요청")):
                res = C.collect_for_sync(td, events, now=NOW, session=None,
                                         env={"OSHISTE_SKIP_POSTER_COLLECT": "1"})
            self.assertEqual(res["status"], "skipped")
            self.assertEqual(res["reason"], "opt_out")
            self.assertFalse(res["changed"])
            self.assertEqual((self._read(state_path), self._read(out_path)), before, "opt-out 이면 파일 그대로")

    def test_nothing_pending_makes_no_request_and_keeps_files(self):
        """needs_check=0(ok 기존 · 쿨다운 중 실패)이면 세션도 요청도 파일 재쓰기도 없다."""
        with tempfile.TemporaryDirectory() as td:
            state = {
                "e1": self.OK_E1,
                "e2": {"status": "failed", "checkedAt": (NOW - datetime.timedelta(hours=1)).isoformat(),
                       "url": "https://ticketdive.com/event/x", "attempts": 1},
                "e3": {"status": "blocked", "checkedAt": (NOW - datetime.timedelta(days=2)).isoformat(),
                       "url": "https://w.pia.jp/t/x/", "attempts": 1},
            }
            sidecar = C.build_sidecar(state, [{"id": "e1"}], NOW)
            state_path, out_path = self._mkbase(td, state, sidecar)
            before = (self._read(state_path), self._read(out_path))
            events = [self._ev("e1", "https://livepocket.jp/e/x"),
                      self._ev("e2", "https://ticketdive.com/event/x"),
                      self._ev("e3", "https://w.pia.jp/t/x/")]
            with mock.patch.object(C, "make_session", side_effect=AssertionError("대기 0인데 세션 생성")), \
                    mock.patch.object(C, "resolve_url", side_effect=AssertionError("대기 0인데 요청")):
                res = C.collect_for_sync(td, events, now=NOW, session=None, env={})
            self.assertEqual(res["status"], "noop")
            self.assertFalse(res["changed"])
            self.assertEqual(res["pending"], 0)
            self.assertEqual(res["stats"]["fetched"], 0)
            self.assertEqual((self._read(state_path), self._read(out_path)), before,
                             "변동 없으면 state updatedAt · sidecar generatedAt 유지")
            self.assertEqual(json.loads(self._read(out_path))["generatedAt"], "2027-01-02T15:00:00+09:00")

    def test_new_event_poster_filled_and_saved_once(self):
        """신규 공연 1건만 요청해 state·sidecar 에 반영하고, 다음 실행은 대기 0으로 지나간다."""
        with tempfile.TemporaryDirectory() as td:
            state = {"e1": self.OK_E1}
            sidecar = C.build_sidecar(state, [{"id": "e1"}], NOW)
            state_path, out_path = self._mkbase(td, state, sidecar)
            events = [self._ev("e1", "https://livepocket.jp/e/x"),
                      self._ev("new1", "https://ticketdive.com/event/new1")]
            calls = []

            def fake_resolve(session, u, img_delay=0.0):
                calls.append(u)
                return {"status": "ok", "reason": "playyte-ticket-prod_event",
                        "poster": {"thumb": "https://storage.googleapis.com/t_line.jpeg",
                                   "full": "https://storage.googleapis.com/t.webp", "source": "TicketDive"}}

            with mock.patch.object(C, "resolve_url", side_effect=fake_resolve):
                res = C.collect_for_sync(td, events, now=NOW, session=object(), env={}, delay=0, img_delay=0)
            self.assertEqual(res["status"], "ok")
            self.assertTrue(res["changed"])
            self.assertEqual(calls, ["https://ticketdive.com/event/new1"], "기존 ok 이벤트는 다시 요청하지 않는다")
            self.assertEqual(res["pending"], 1)
            self.assertEqual(res["stats"]["fetched"], 1)
            self.assertEqual(res["stats"]["ok"], 1)
            self.assertEqual(res["sidecar"], 2)
            st = json.loads(self._read(state_path))["entries"]
            self.assertEqual(st["new1"]["status"], "ok")
            self.assertEqual(st["new1"]["checkedAt"], NOW.isoformat())
            doc = json.loads(self._read(out_path))
            self.assertEqual(doc["count"], 2)
            self.assertIn("new1", doc["posters"])
            self.assertEqual(doc["posters"]["new1"]["source"], "TicketDive")
            # 두 번째 실행 — 대기 0 → 요청·재쓰기 0
            before = (self._read(state_path), self._read(out_path))
            with mock.patch.object(C, "make_session", side_effect=AssertionError("대기 0인데 세션 생성")), \
                    mock.patch.object(C, "resolve_url", side_effect=AssertionError("대기 0인데 요청")):
                res2 = C.collect_for_sync(td, events, now=NOW, session=None, env={})
            self.assertEqual(res2["status"], "noop")
            self.assertEqual((self._read(state_path), self._read(out_path)), before)

    def test_resolve_exception_isolated_as_error_status(self):
        """외부 티켓 사이트 예외가 밖으로 던져지지 않고 status=error 로만 돌아온다(동기화 안 깨짐)."""
        with tempfile.TemporaryDirectory() as td:
            sidecar = {"schema": C.SCHEMA_OUT, "generatedAt": "old", "count": 0, "posters": {}}
            state_path, out_path = self._mkbase(td, {}, sidecar)
            before = (self._read(state_path), self._read(out_path))
            events = [self._ev("new1", "https://livepocket.jp/e/new1")]
            with mock.patch.object(C, "resolve_url", side_effect=RuntimeError("ticket site exploded")):
                res = C.collect_for_sync(td, events, now=NOW, session=object(), env={}, delay=0, img_delay=0)
            self.assertEqual(res["status"], "error")
            self.assertEqual(res["reason"], "RuntimeError")
            self.assertFalse(res["changed"])
            self.assertEqual((self._read(state_path), self._read(out_path)), before)

    def test_caps_passed_to_collect_defaults_and_override(self):
        with tempfile.TemporaryDirectory() as td:
            self._mkbase(td, {}, {"schema": C.SCHEMA_OUT, "generatedAt": "old", "count": 0, "posters": {}})
            events = [self._ev("n%d" % i, "https://livepocket.jp/e/n%d" % i) for i in range(3)]
            seen = []

            def fake_collect(events, state, session, now, **kw):
                seen.append(kw)
                return {"targets": 3, "groups": 3, "fetched": 0, "skipped": 3, "ok": 0,
                        "no_poster": 0, "failed": 0, "blocked": 0, "stopped": ""}

            with mock.patch.object(C, "collect", side_effect=fake_collect):
                res = C.collect_for_sync(td, events, now=NOW, session=object(), env={})
                C.collect_for_sync(td, events, now=NOW, session=object(), env={},
                                   max_fetch=3, time_budget=5.5, delay=0.1, img_delay=0.05)
            self.assertEqual(res["status"], "ok")
            self.assertEqual(C.SYNC_COLLECT_MAX_FETCH, 12)
            self.assertEqual(C.SYNC_COLLECT_TIME_BUDGET, 40.0)
            self.assertEqual(seen[0]["max_fetch"], C.SYNC_COLLECT_MAX_FETCH)
            self.assertEqual(seen[0]["time_budget"], C.SYNC_COLLECT_TIME_BUDGET)
            self.assertEqual(seen[0]["budget"], 0)
            self.assertEqual((seen[0]["delay"], seen[0]["img_delay"]),
                             (C.DEFAULT_DELAY, C.DEFAULT_IMG_DELAY))
            self.assertEqual((seen[1]["max_fetch"], seen[1]["time_budget"], seen[1]["delay"],
                              seen[1]["img_delay"]), (3, 5.5, 0.1, 0.05))

    def test_collect_max_fetch_and_time_budget_caps(self):
        events = [self._ev("c%d" % i, "https://livepocket.jp/e/c%d" % i) for i in range(5)]
        calls = []

        def fake_resolve(session, u, img_delay=0.0):
            calls.append(u)
            return {"status": "ok", "reason": "og:image",
                    "poster": {"thumb": "https://livepocket.jp/t.webp",
                               "full": "https://livepocket.jp/t.webp", "source": "LivePocket"}}

        with mock.patch.object(C, "resolve_url", side_effect=fake_resolve):
            stats = C.collect(events, {}, object(), NOW, budget=0, max_fetch=2, delay=0, img_delay=0)
        self.assertEqual(stats["fetched"], 2)
        self.assertEqual(stats["stopped"], "max_fetch")
        self.assertEqual(len(calls), 2)
        # 예산 0 → 첫 요청 전에 멈춘다
        calls.clear()
        with mock.patch.object(C, "resolve_url", side_effect=fake_resolve):
            stats0 = C.collect(events, {}, object(), NOW, budget=0, delay=0, img_delay=0, time_budget=0)
        self.assertEqual(stats0["fetched"], 0)
        self.assertEqual(stats0["stopped"], "time_budget")
        self.assertEqual(calls, [])
        # 시계가 호출마다 25초씩 흐르면 40초 예산에서 1건만 요청하고 멈춘다
        ticks = {"t": 1000.0}

        def fake_time():
            ticks["t"] += 25.0
            return ticks["t"]

        calls.clear()
        with mock.patch.object(C, "resolve_url", side_effect=fake_resolve), \
                mock.patch.object(C.time, "time", side_effect=fake_time):
            stats1 = C.collect(events, {}, object(), NOW, budget=0, delay=0, img_delay=0, time_budget=40.0)
        self.assertEqual(stats1["fetched"], 1)
        self.assertEqual(stats1["stopped"], "time_budget")

    def test_sync_idol_stay_wires_collect_before_prune_in_try_guard(self):
        """sync_idol_stay.main() 이 prune 앞에서 collect_for_sync 를 try/except 로 감싸 부른다."""
        src = (ROOT / "scripts" / "sync_idol_stay.py").read_text(encoding="utf-8")
        self.assertIn("OSHISTE_SKIP_POSTER_COLLECT=1", src)
        call = "_posters.collect_for_sync(BASE, planner_doc[\"events\"], now=now)"
        self.assertIn(call, src)
        self.assertLess(src.index("POSTER_COLLECT status="), src.index("POSTER_PRUNE changed="))
        self.assertIn("POSTER_COLLECT error %s", src)
        idx = src.index("_posters.collect_for_sync(")
        head = src[max(0, idx - 1200):idx]
        self.assertIn("try:\n                import collect_event_posters as _posters", head)
        self.assertIn("except Exception as exc:  # noqa: BLE001 — 포스터 수집 실패가 메인 동기화를 막지 않는다", src)
        # 워크플로는 `git add -A` 라 포스터 사이드카·상태 파일도 함께 커밋된다(워크플로 파일은 수정하지 않음)
        wf = (ROOT / ".github" / "workflows" / "oshiste-sync.yml").read_text(encoding="utf-8")
        self.assertIn("git add -A", wf)
        self.assertIn("cron: '2-59/5 * * * *'", wf)


if __name__ == "__main__":
    unittest.main()
