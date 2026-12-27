"""추가 자동 수집 소스(TicketDive·TIGET·회장 공식 스케줄) 파서 오프라인 검증."""
import datetime
import json
import os
import sys
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_extra_sources as ex  # noqa: E402

TODAY = datetime.date(2026, 12, 25)


class TicketDiveTests(unittest.TestCase):
    def _html(self, events):
        doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventList": events}}}}}
        return '<script id="__NEXT_DATA__" type="application/json">%s</script>' % json.dumps(doc)

    def test_parse_filters_region_horizon_and_hidden_venue(self):
        html = self._html([
            {"id": "a", "url": "osaka-yes", "title": "みんがる 新春ライブ",
             "startEventDate": "2027-01-03T09:00:00.000Z", "venueName": "梅田amHALL",
             "performers": [{"name": "あおぞらをキミに"}]},
            {"id": "b", "url": "tokyo-no", "title": "アイドル東京",
             "startEventDate": "2027-01-03T09:00:00.000Z", "venueName": "高田馬場BSホール",
             "performers": []},
            {"id": "c", "url": "hidden-no", "title": "アイドル撮影会",
             "startEventDate": "2027-01-03T09:00:00.000Z", "venueName": "大阪・心斎橋付近",
             "performers": []},
            {"id": "d", "url": "far-no", "title": "アイドル遠い",
             "startEventDate": "2027-03-03T09:00:00.000Z", "venueName": "梅田amHALL",
             "performers": []},
            {"id": "e", "url": "past-no", "title": "アイドル過去",
             "startEventDate": "2026-12-20T09:00:00.000Z", "venueName": "梅田amHALL",
             "performers": []},
        ])
        got = ex.parse_ticketdive_search(html, TODAY, 45, ("osaka", "kobe"))
        self.assertEqual([r["detailUrl"] for r in got], ["https://ticketdive.com/event/osaka-yes"])
        r = got[0]
        self.assertEqual(r["date"], "2027-01-03")
        # UTC 09:00 → JST 18:00
        self.assertEqual(r["startTime"], "18:00")
        self.assertEqual(r["venue"], "梅田amHALL")
        self.assertEqual(r["lineup"], ["あおぞらをキミに"])
        self.assertTrue(r["long"])

    def test_detail_uses_only_first_come_sale_start(self):
        doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventDetail": {
            "event": {"name": "テスト"},
            "stages": [{"stageName": "Day 1", "openVenue": "2027-01-16T02:30:00.000Z",
                        "startStage": "2027-01-16T03:00:00.000Z", "venue": {"name": "テレビ大阪"}}],
            "ticketInfoList": [
                {"receptionType": "lottery", "startApply": "2026-12-18T09:00:00.000Z"},
                {"receptionType": "first", "startApply": "2026-12-26T03:00:00.000Z"},
            ],
        }}}}}}
        html = '<script id="__NEXT_DATA__">%s</script>' % json.dumps(doc)

        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: html
        try:
            info = ex.fetch_ticketdive_detail("https://ticketdive.com/event/x")
        finally:
            ex.http_get = orig
        self.assertEqual(info["saleStart"], "2026-12-26")
        self.assertEqual(info["stages"][0]["venue"], "テレビ大阪")

    def test_parse_open_and_start_from_display_stage_date(self):
        # TicketDive 검색 JSON: startEventDate=開場, displayStageDate=開演 (상세 openVenue/startStage 와 일치).
        html = self._html([{"id": "x", "url": "DREAMIDOL_2027_0111", "title": "DREAMIDOL in梅田BANGBOO",
                            "startEventDate": "2027-01-11T00:00:00.000Z",
                            "displayStageDate": "2027-01-11T00:30:00.000Z",
                            "venueName": "梅田BANGBOO", "performers": []}])
        got = ex.parse_ticketdive_search(html, TODAY, 45, ("osaka", "kobe"))
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual((r["openTime"], r["startTime"]), ("09:00", "09:30"))
        self.assertEqual(r["timeText"], "OPEN 09:00 / START 09:30")
        ev, _ = idol.build_portal_events(got, TODAY, horizon_days=14, long_horizon_days=64)
        self.assertEqual(ev[0]["time"], "OPEN 09:00 / START 09:30")
        self.assertEqual(ev[0]["startTime"], "09:30")

    def test_parse_habatake_vol32_bananahall_region_and_times(self):
        # 2026-12-26 빠졌던 HABATAKE! IDOL!! Vol.32 — 도시 표기 없는 회장명 BananaHall,
        # 검색 20건 상한 밖 날짜(2027-01-31), OPEN 16:45 / START 17:05.
        html = self._html([{"id": "SZtI7X0me9bsGDgcZVyQ", "url": "habatakeidol_vol32",
                            "title": "HABATAKE! IDOL!! Vol.32",
                            "startEventDate": "2027-01-31T07:45:00.000Z",
                            "displayStageDate": "2027-01-31T08:05:00.000Z",
                            "venueName": "BananaHall",
                            "performers": [{"name": "脳内パステル"}]}])
        got = ex.parse_ticketdive_search(html, TODAY, 64, ("osaka", "kobe"))
        self.assertEqual([r["detailUrl"] for r in got],
                         ["https://ticketdive.com/event/habatakeidol_vol32"])
        r = got[0]
        self.assertEqual(r["date"], "2027-01-31")
        self.assertEqual(r["region"], "osaka")
        self.assertEqual((r["openTime"], r["startTime"]), ("16:45", "17:05"))
        self.assertEqual(r["timeText"], "OPEN 16:45 / START 17:05")
        # 'ミュージアムホール' 안의 'アムホール', 다른 도시의 '京都FANJ' 는 오사카로 보지 않는다.
        self.assertFalse(ex.TD_OSAKA_VENUE_ONLY.match("ミュージアムホール"))
        self.assertFalse(ex.TD_OSAKA_VENUE_ONLY.match("京都FANJ"))
        self.assertTrue(ex.TD_OSAKA_VENUE_ONLY.match("アムホール"))
        self.assertTrue(ex.TD_OSAKA_VENUE_ONLY.match("FANJ twice"))

    def test_parse_single_time_when_open_equals_start_or_no_display_stage(self):
        html = self._html([
            {"id": "s", "url": "same-time", "title": "アイドル同刻",
             "startEventDate": "2027-01-03T09:00:00.000Z",
             "displayStageDate": "2027-01-03T09:00:00.000Z",
             "venueName": "梅田amHALL", "performers": []},
            {"id": "d", "url": "other-day", "title": "アイドル別日",
             "startEventDate": "2027-01-04T09:00:00.000Z",
             "displayStageDate": "2027-01-05T09:00:00.000Z",
             "venueName": "梅田amHALL", "performers": []},
        ])
        got = ex.parse_ticketdive_search(html, TODAY, 45, ("osaka", "kobe"))
        by = {r["detailUrl"]: r for r in got}
        same = by["https://ticketdive.com/event/same-time"]
        self.assertNotIn("openTime", same)
        self.assertEqual((same["startTime"], same["timeText"]), ("18:00", "START 18:00"))
        other = by["https://ticketdive.com/event/other-day"]
        self.assertEqual(other["date"], "2027-01-04")
        self.assertNotIn("openTime", other)
        self.assertEqual(other["startTime"], "18:00")

    def test_parse_normalizes_nfd_title_to_nfc(self):
        # 2026-12-26 TicketDive 원문 제목이 NFD('ムケ\u3099ン・Q・ハ\u309aーク')로 와 한국어 음역에
        # 결합 문자가 남아 언어 순도 검사가 깨졌다 — NFC 로 모아서 보관한다.
        nfd = "ムケ\u3099ン・Q・ハ\u309aーク"
        html = self._html([{"id": "n", "url": "mugen_Q_park_0116", "title": nfd,
                            "startEventDate": "2027-01-16T04:30:00.000Z",
                            "displayStageDate": "2027-01-16T05:00:00.000Z",
                            "venueName": "アメリカ村 FANJ twice",
                            "performers": [{"name": nfd}]}])
        got = ex.parse_ticketdive_search(html, TODAY, 45, ("osaka", "kobe"))
        self.assertEqual(got[0]["title"], "ムゲン・Q・パーク")
        self.assertEqual(got[0]["lineup"], ["ムゲン・Q・パーク"])
        self.assertFalse(idol.has_ja(idol.ja_to_ko(got[0]["title"])))

    def test_collect_queries_area_and_venue_keywords(self):
        self.assertIn("BananaHall", ex.TD_VENUE_KEYWORDS)
        self.assertIn("神戸", ex.TD_KEYWORDS)
        html = self._html([])
        calls = []

        def fake_get(url, timeout=20, encoding=None):
            calls.append(url)
            if url.startswith("https://ticketdive.com/search?q="):
                return html
            raise RuntimeError("offline test")

        orig_get, orig_sleep = ex.http_get, ex.time.sleep
        ex.http_get, ex.time.sleep = fake_get, (lambda *_: None)
        try:
            recs, report = ex.collect(TODAY, ("osaka", "kobe"), long_horizon=45,
                                      now=datetime.datetime(2026, 12, 25, 12, 0, tzinfo=ex.JST))
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep
        td_urls = [u for u in calls if u.startswith("https://ticketdive.com/search?q=")]
        td_total = len(ex.TD_SEARCH_KEYWORDS)
        self.assertEqual(len(td_urls), td_total)
        self.assertEqual(td_total, len(set(ex.TD_SEARCH_KEYWORDS)))  # 중복 키워드로 두 번 묻지 않는다
        self.assertTrue(any("q=%E6%A2%85%E7%94%B0" in u for u in td_urls))
        self.assertTrue(any("banana" in u.lower() for u in td_urls))
        self.assertTrue(any(u.endswith("q=" + urllib.parse.quote("握手会")) for u in td_urls))
        # 신인·데뷔 키워드 — TicketDive(q=)·TIGET(q[words]=)·LivePocket(word=) 모두 같은 목록으로 묻는다
        for kw in ex.ROOKIE_KEYWORDS:
            self.assertTrue(any(u.endswith("q=" + urllib.parse.quote(kw)) for u in td_urls), kw)
            self.assertTrue(any("tiget.net/events" in u and urllib.parse.quote(kw) in u for u in calls), kw)
            self.assertTrue(any("livepocket.jp/event/search" in u and "word=" + urllib.parse.quote(kw) in u
                                for u in calls), kw)
        self.assertEqual(report["sources"]["ticketdive"]["pages_ok"], td_total)
        # 팬 접촉형 키워드는 LivePocket(word=)·Eventernote(keyword=)에도 레고 확인
        self.assertTrue(any("livepocket.jp/event/search" in u and "word=" in u for u in calls))
        self.assertTrue(any("eventernote.com/events/search?keyword=" in u for u in calls))
        self.assertIn("特典会", ex.TIGET_KEYWORDS)

    def test_goods_listing_is_not_an_idol_event(self):
        # TIGET '朝練ガールズ５周年記念スウェット予約' 처럼 굿즈 예약 페이지만 공연 이름에 섎인 것은 뺀다.
        team_names = {"朝練ガールズ"}
        self.assertFalse(ex.is_idol_relevant("朝練ガールズ５周年記念スウェット予約 朝練ガールズ", team_names))
        self.assertTrue(ex.is_idol_relevant("朝練ガールズ５周年記念ワンマン！ 朝練ガールズ", team_names))

    def test_fanmeet_keywords_list_and_regex(self):
        for w in ("握手会", "サイン会", "お渡し会", "お話会", "お話し会", "特典会", "チェキ会", "撮影会", "物販",
                  "ミートグリート", "ミニライブ"):
            self.assertIn(w, ex.FANMEET_KEYWORDS)
            self.assertRegex(w, ex._FANMEET_RE)

    def test_rookie_keywords_list_and_filter(self):
        # 이달의 신인 수집 키워드 — 2026-12-27 확장
        for w in ("デビュー", "プレデビュー", "お披露目", "新グループ", "結成", "初ライブ"):
            self.assertIn(w, ex.ROOKIE_KEYWORDS)
            self.assertIn(w, ex.TIGET_KEYWORDS)
            self.assertIn(w, ex.TD_SEARCH_KEYWORDS)

        def rec(title, lineup=None):
            return {"title": title, "lineup": lineup or []}

        team_names = {"SUGAR SPARK", "SNiPER"}
        # 데뷔·신멤버·재시동 — 받는다
        self.assertTrue(ex.is_rookie_idol(rec("SUGAR SPARK -DEBUT ONEMAN LIVE-"), team_names=team_names))
        self.assertTrue(ex.is_rookie_idol(rec("『SNiPERデビューLIVE~狙い撃ち~』"), team_names=team_names))
        self.assertTrue(ex.is_rookie_idol(rec("I♡DEVIL Debut Live")))
        self.assertTrue(ex.is_rookie_idol(rec("ケセラブルー デビューライブ「夜明け前の青」")))
        self.assertTrue(ex.is_rookie_idol(rec("G.O.A.T. 1st ONE-MAN LIVE")))
        self.assertTrue(ex.is_rookie_idol(rec("新グループ結成ライブ")))
        self.assertTrue(ex.is_rookie_idol(rec("LuvHz 年末緊急単独SP公演 新メンバーお披露目")))
        self.assertTrue(ex.is_rookie_idol(rec("A 再始動ライブ")))
        # 2026-12-27 아카네 T-363 「제외 추천」: ZIYOLA 는 LOUD 록 밴드 — 신인 수집에서도 막는다
        self.assertFalse(ex.is_rookie_idol(rec("ZIYOLA再始動主催 「E.D.E.N」")))
        # 기존 팀 기념·의상·투어, 노이즈, 신인 키워드 없는 일반 라이브 — 받지 않는다
        self.assertFalse(ex.is_rookie_idol(rec("イエスハッピー！デビュー15周年記念ワンマンライブ！")))
        self.assertFalse(ex.is_rookie_idol(rec("新衣装お披露目ライブ")))
        self.assertFalse(ex.is_rookie_idol(rec("AZ-ON新衣装お披露目単独公演「UNKNOWN HARDWARE」")))
        self.assertFalse(ex.is_rookie_idol(rec("Seven Deuce 1st LIVE TOUR 2027 ~Material~")))
        self.assertFalse(ex.is_rookie_idol(rec("大阪お披露目無銭公演 -黎明-【お笑い演芸大会】")))
        self.assertFalse(ex.is_rookie_idol(rec("新曲お披露目ライブ")))
        self.assertFalse(ex.is_rookie_idol(rec("サクヤコノハナ 単独定期公演 Vol.325")))
        # 팀 DB 매처 경로
        m = {"norm": {ex._norm("SNiPER")}, "trusted": set(), "ja": []}
        self.assertTrue(ex.is_rookie_idol(rec("SNiPERデビューLIVE", ["SNiPER"]), matcher=m))

    def test_fanmeet_idol_requires_team_or_strong_signal(self):
        def rec(title, lineup=None):
            return {"title": title, "lineup": lineup or []}
        team_names = {"Onephony", "Charlotte"}
        # 팀 DB 일치 · 강한 아이돌 키워드(ミニライブ) → 받는다
        self.assertTrue(ex.is_fanmeet_idol(rec("【大阪】Onephony 4周年記念特典会"), team_names=team_names))
        self.assertTrue(ex.is_fanmeet_idol(rec("正月ミニライブ&特典会")))
        self.assertTrue(ex.is_fanmeet_idol(rec("12/26 (土) Charlotte <ネットチェキ> 心斎橋KuRaGe",
                                               ["Charlotte"]), team_names=team_names))
        # 달력·사진집·울트라맨·개인 촬영회 → 뺀다
        self.assertFalse(ex.is_fanmeet_idol(rec("桜妃あず 2026年ラスト！チェキ会")))
        self.assertFalse(ex.is_fanmeet_idol(rec("ウルトラアスレチック大阪 ウルトラヒーロー撮影会")))
        self.assertFalse(ex.is_fanmeet_idol(rec("内木志カレンダー2027お渡し会")))
        self.assertFalse(ex.is_fanmeet_idol(rec("1月11日東堂とも撮影会＠大阪")))
        # 팬 접촉형 키워드가 제목에 없으면 이 판정 대상이 아니다
        self.assertFalse(ex.is_fanmeet_idol(rec("【大阪】Onephony 4周年記念ライブ"), team_names=team_names))
        # matcher(팀 이름 정확 일치·일본어 팀명 부분 일치) 경로
        m = {"norm": {ex._norm("Charlotte")}, "trusted": set(), "ja": ["神薙-時うさぎ-"]}
        self.assertTrue(ex.is_fanmeet_idol(rec("12/26 (土) Charlotte <ネットチェキ> 心斎橋KuRaGe", ["Charlotte"]),
                                           matcher=m))
        self.assertTrue(ex.is_fanmeet_idol(rec("12/26 神薙-時うさぎ- <ネットチェキ>" ), matcher=m))
        # Eventernote 팬 접촉형 — trusted 팀 또는 강한 키워드만
        em = {"norm": {ex._norm("Onephony")}, "trusted": {ex._norm("Onephony")}, "ja": []}
        self.assertTrue(ex.is_eventernote_fanmeet_idol(rec("【大阪】Onephony 4周年記念特典会", ["Onephony"]), em))
        self.assertFalse(ex.is_eventernote_fanmeet_idol(rec("【大阪】Onephony 4周年記念特典会", ["Onephony"]),
                                                          {"norm": {ex._norm("Onephony")}, "trusted": set(), "ja": []}))
        self.assertFalse(ex.is_eventernote_fanmeet_idol(rec("佐藤日向 カレンダー発売記念 お渡し会", []), em))
        self.assertTrue(ex.is_eventernote_fanmeet_idol(rec("わーすた リリース記念ミニライブ&特典会", []), em))

    def test_enrichment_days_window_reaches_far_ticketdive_events(self):
        import tempfile
        ev = {"start": "2027-01-31", "detailUrl": "https://ticketdive.com/event/habatakeidol_vol32",
              "ticketLinks": [{"label": "티켓", "url": "https://ticketdive.com/event/habatakeidol_vol32"}]}
        now = datetime.datetime(2026, 12, 25, 12, 0, tzinfo=ex.JST)
        orig_fetch, orig_sleep = ex.fetch_ticketdive_detail, ex.time.sleep
        ex.fetch_ticketdive_detail = lambda url, timeout=20: {"saleStart": "2026-12-26"}
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td.json")
                st30, _ = ex.apply_ticketdive_enrichment([dict(ev)], TODAY, now, cache, budget=10, days=30)
                self.assertEqual((st30["fetched"], st30["enriched"]), (0, 0))
                self.assertNotIn("ticketSaleStart", ev)
                st65, _ = ex.apply_ticketdive_enrichment([dict(ev)], TODAY, now, cache, budget=10, days=65)
                self.assertEqual((st65["fetched"], st65["enriched"]), (1, 1))
        finally:
            ex.fetch_ticketdive_detail, ex.time.sleep = orig_fetch, orig_sleep


class TigetTests(unittest.TestCase):
    CARD = ('<a class="c-event-card c-event-card--panel pg-events-index__card" href="/events/545145">'
            '<div class="c-event-card__body"><div class="c-event-card__title">RING IDOL CIRCUS -Part.2-</div>'
            '<div class="c-event-card__meta"><div class="c-event-card__meta-label">開催</div>'
            '<div class="c-event-card__meta-value">2026年12月29日(火)</div></div>'
            '<div class="c-event-card__meta"><div class="c-event-card__meta-label">出演</div>'
            '<div class="c-event-card__meta-value">AIMIA / meluQ / KAMuRO</div></div>'
            '<div class="c-event-card__meta"><div class="c-event-card__meta-label">場所</div>'
            '<div class="c-event-card__meta-value">大阪府</div></div></div></a>')

    def test_list_keeps_osaka_and_kobe_only(self):
        other = self.CARD.replace("大阪府", "東京都").replace("/events/545145", "/events/999")
        got = ex.parse_tiget_list(self.CARD + other, TODAY, 45, ("osaka", "kobe"))
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2026-12-29")
        self.assertEqual(r["detailUrl"], "https://tiget.net/events/545145")
        self.assertEqual(r["lineup"], ["AIMIA", "meluQ", "KAMuRO"])
        self.assertEqual(r["region"], "osaka")

    def test_detail_reads_venue_and_times_even_with_newline_in_jsonld(self):
        html = ('<script type="application/ld+json">{"@type": "Event", "name": "X",'
                '"startDate": "2027-01-24T10:00:00+09:00", "location": {"name": "心斎橋SUNHALL"},'
                '"description": "line1\nline2"}</script>'
                '<dd>2027年01月24日(日) 10:00開場 / 10:20開演</dd>')
        info = ex.parse_tiget_detail(html)
        self.assertEqual(info["venue"], "心斎橋SUNHALL")
        self.assertEqual(info["openTime"], "10:00")
        self.assertEqual(info["startTime"], "10:20")


class VenueParserTests(unittest.TestCase):
    def test_gorilla_month(self):
        html = ('<li id="post-3179" class="article-clm_lists__item article-schedule_lists__item">'
                '<time class="date">2027.01.16<small>SAT</small></time>'
                '<h3 class="post_title"><a href="https://gorillahall.jp/archives/schedule/2026/10/3179">'
                'Myth フェス-アイドル花火- SATELLITE vol.1<span>STU48 / 脳内パステル</span></a></h3>'
                '<dl><dt class="en">OPEN</dt><dd class="en">10:30</dd>'
                '<dt class="en">START</dt><dd class="en">11:00</dd></dl></li>')
        got = ex.parse_gorilla_month(html, 2027, 1)
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-16")
        self.assertEqual(r["title"], "Myth フェス-アイドル花火- SATELLITE vol.1")
        self.assertEqual(r["lineup"], ["STU48", "脳内パステル"])
        self.assertEqual((r["openTime"], r["startTime"]), ("10:30", "11:00"))
        self.assertEqual(r["venue"], "GORILLA HALL OSAKA")

    def test_zepp_month(self):
        html = ('<a class="sch-content " href="https://www.zepp.co.jp/hall/namba/schedule/single/?rid=153217">'
                '<div class="sch-content-date"><p class="sch-content-date__year">2026</p>'
                '<p class="sch-content-date__month">12.27</p></div>'
                '<h2 class="sch-content-text__performer">Shibu3project</h2>'
                '<h3 class="sch-content-text__ttl">YOTTETTE Namba！</h3>'
                '<span class="sch-content-text-date__status">[OPEN]</span>'
                '<span class="sch-content-text-date__open">11:00</span>'
                '<span class="sch-content-text-date__status">[START]</span>'
                '<span class="sch-content-text-date__start">11:30</span></a>')
        got = ex.parse_zepp_month(html, "Zepp Namba(OSAKA)")
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2026-12-27")
        self.assertEqual(r["title"], "Shibu3project — YOTTETTE Namba！")
        self.assertEqual((r["openTime"], r["startTime"]), ("11:00", "11:30"))
        self.assertEqual(r["region"], "osaka")

    def test_namba_hatch_month(self):
        html = ('<table class="scheduleInfo"><tr><th>1/11<br>（月）</th><td></td><td class="bgBlack">'
                '<div class="eventArtist">カラフルスクリーム10周年ツアー『祝彩』</div>'
                '<div class="eventTitle">カラフルスクリーム</div>'
                '<div class="eventOpen">《時間》15:00 Open / 16:00 Start</div>'
                '<div class="eventAdvance">《料金》前売- 優先￥6,000</div></td></tr>'
                '<tr><th>12/3<br>（木）</th><td></td><td class="bgBlack"><div class="eventArtist"></div>'
                '<div class="eventTitle">FC公演</div><div class="eventOpen"></div></td></tr></table>')
        got = ex.parse_namba_hatch(html, 2027, 1)
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-11")
        self.assertEqual(r["venue"], "なんばHatch")
        self.assertEqual((r["openTime"], r["startTime"]), ("15:00", "16:00"))

    def test_sunhall_skips_hall_rental(self):
        rent = ('<article id="post-1" itemscope itemtype="http://schema.org/Event">'
                '<span class="yaer_text">2027</span><span class="month_text">1/17</span>'
                '<h1 class="entry-title font_g"><a href="https://sunhall.jp/events/event/x/">ホールレンタル</a></h1>'
                '</article>')
        ev = ('<article id="post-2" itemscope itemtype="http://schema.org/Event">'
              '<span class="yaer_text">2027</span><span class="month_text">1/9</span>'
              '<h1 class="entry-title font_g"><a href="https://sunhall.jp/events/event/y/">'
              'プラ祭Osaka〜超新春SP!!〜</a></h1><p>OPEN11:00 / START11:20</p></article>')
        got = ex.parse_sunhall(rent + ev)
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-09")
        self.assertEqual((r["openTime"], r["startTime"]), ("11:00", "11:20"))
        self.assertEqual(r["venue"], "心斎橋SUNHALL")

    def test_esaka_muse(self):
        html = ('<div class="schedule"><div class="live_date"><p class="day">11</p><p class="week">Mon</p></div>'
                '<dl><dd><h3>ESAKA MUSE×新章 大阪☆春夏秋冬『BAND×IDOL -FUSION-』</h3>'
                '<h4>新章 大阪☆春夏秋冬 / KRD8</h4>'
                '<p>open：11:00 / start：11:30<br>ADV ￥3,000 1D別￥700</p></dd></dl></div>')
        got = ex.parse_esaka_muse(html, 2027, 1)
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-11")
        self.assertEqual((r["openTime"], r["startTime"]), ("11:00", "11:30"))
        self.assertEqual(r["lineup"], ["新章 大阪☆春夏秋冬", "KRD8"])

    def test_kobe_world(self):
        html = ('<ul><li><span>NEXZ 1ST ASIA TOUR <br /> IN JAPAN</span>'
                '<span><span class="Sat">1月16日(土)</span><span><span class="Sat">17:00</span>～</span>'
                '<span class="Sun">1月17日(日)</span><span>16:00～</span></span>'
                '<span>ｷｮｰﾄﾞｰｲﾝﾌｫﾒｰｼｮﾝ</span></li></ul>')
        got = ex.parse_kobe_world(html, 2027, 1)
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-16")
        self.assertEqual(r["startTime"], "17:00")
        self.assertEqual(r["region"], "kobe")
        self.assertEqual(r["venue"], "神戸ワールド記念ホール")


class IdolgenbaExpandTests(unittest.TestCase):
    def test_detail_lineup_from_jsonld(self):
        doc = {"@context": "https://schema.org", "@type": "MusicEvent", "name": "X",
               "performer": [{"@type": "MusicGroup", "name": "A"}, {"@type": "MusicGroup", "name": "B"},
                             {"@type": "MusicGroup", "name": "A"}]}
        html = '<script type="application/ld+json">%s</script>' % json.dumps(doc)
        self.assertEqual(ex.parse_idolgenba_detail_lineup(html), ["A", "B"])

    def test_truncated_card_sets_more_lineup_url(self):
        art = ('<article><a href="/events/9bd92ff4-3970-473d-be98-4efb91bbb392">'
               '<h3><a href="/events/9bd92ff4-3970-473d-be98-4efb91bbb392">超！聖夜祭</a></h3></a>'
               '<a href="/venues/v1">梅田amHALL</a>'
               '<ul><li><a href="/groups/g-1">A</a></li>'
               '<li><a class="x" href="/events/9bd92ff4-3970-473d-be98-4efb91bbb392">ほか8組 →</a></li></ul>'
               '<p>OPEN 15:00 START 15:20</p></article>')
        got = idol.parse_idolgenba_page(art, "2026-12-25", ("osaka", "kobe"))
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["moreLineupUrl"],
                         "https://idolgenba.com/events/9bd92ff4-3970-473d-be98-4efb91bbb392")


class LongHorizonAndAliasTests(unittest.TestCase):
    def test_long_sources_kept_past_default_horizon(self):
        recs = [
            {"source": "idolgenba", "date": "2027-02-10", "title": "멀리 포털", "venue": "梅田amHALL",
             "region": "osaka", "detailUrl": "https://idolgenba.com/events/u1"},
            {"source": "gorilla", "date": "2027-01-16", "title": "Myth フェス-アイドル花火-",
             "venue": "GORILLA HALL OSAKA", "region": "osaka", "long": True,
             "detailUrl": "https://gorillahall.jp/archives/schedule/2026/10/3179"},
            {"source": "idolgenba", "date": "2026-12-26", "title": "가까운 포털", "venue": "梅田amHALL",
             "region": "osaka", "detailUrl": "https://idolgenba.com/events/u2"},
        ]
        events, dropped = idol.build_portal_events(recs, TODAY, horizon_days=14, long_horizon_days=45)
        ids = {e["id"] for e in events}
        self.assertEqual(len(events), 2)
        self.assertTrue(any("gorilla" in e.get("detailUrl", "") for e in events))
        self.assertFalse(any("멀리 포털" in e["artist"] for e in events))
        self.assertEqual(len(ids), 2)

    def test_venue_key_aliases(self):
        self.assertEqual(idol._venue_key("GORILLA HALL OSAKA"), "gorilla")
        self.assertEqual(idol._venue_key("Zepp Namba(OSAKA)"), "zeppnamba")
        self.assertEqual(idol._venue_key("Zepp Osaka Bayside"), "zeppbayside")
        self.assertEqual(idol._venue_key("なんばHatch"), idol._venue_key("なんばhatch"))
        self.assertEqual(idol._venue_key("心斎橋SUNHALL"), idol._venue_key("SUNHALL"))
        self.assertEqual(idol._venue_key("ESAKA MUSE"), idol._venue_key("江坂MUSE"))
        self.assertEqual(idol._venue_key("KYOTO MUSE"), "kyotomuse")

    def test_name_normalization_handles_spacing_and_symbols(self):
        n = idol._norm_name
        self.assertEqual(n("W.ダブルヴィー"), n("W. ダブルヴィー"))
        self.assertEqual(n("#PANnana"), n("PANnana"))
        self.assertEqual(n("カラフルスクリーム！"), n("ｶﾗﾌﾙｽｸﾘｰﾑ"))

    def test_alias_table_matches_canonical_team(self):
        self.assertEqual(idol.TEAM_ALIASES["カラスク"], "カラフルスクリーム")
        self.assertEqual(idol.TEAM_ALIASES["サクハナ"], "サクヤコノハナ")
        index = {idol._norm_name("カラフルスクリーム"): {"gender": "female", "category": "major",
                                                     "genres": ["かわいい・王道"], "target_type": "idol"}}
        attrs = idol.event_team_attrs({"artist": "カラスク 定期公演", "lineup": ["カラスク"]}, index)
        self.assertIn("female", attrs["genders"])
        self.assertIn("major", attrs["categories"])


LP_CARD = ('<li class="event-card-list__item">\n'
           '  <a class="event-card event-card" data-turbo="false" href="/e/%(id)s">\n'
           '    <div class="event-card__image-box"><span class="tag-primary event-card__tag">%(tag)s</span></div>\n'
           '    <div class="event-card__info">\n'
           '      <h3 class="event-card__title">%(title)s</h3>\n'
           '      <p class="event-card__text event-card__text--date">\n'
           '        <span class="event-card__date">日程</span>\n        %(date)s\n      </p>\n'
           '      <p class="event-card__text"><span class="event-card__time">時間</span> %(time)s</p>\n'
           '      <p class="event-card__text"><span class="event-card__place">会場</span> %(venue)s（%(pref)s）</p>\n'
           '      <p class="event-card__text event-card__text--cast">\n'
           '        <span class="event-card__cast">出演者</span> %(cast)s\n      </p>\n'
           '    </div>\n  </a>\n</li>')


def _lp_card(**kw):
    d = {"id": "live01", "tag": "販売中", "title": "『GIRLS☆DELIGHT#428』",
         "date": "2027年1月10日(日)", "time": "17:00〜", "venue": "北堀江 club vijon",
         "pref": "大阪府", "cast": "サクヤコノハナ / W.ダブルヴィー"}
    d.update(kw)
    return LP_CARD % d


class LivePocketTests(unittest.TestCase):
    def test_search_cards_parse_fields_and_skip_related_column(self):
        html = ('<ul class="event-card-list">' + _lp_card()
                + _lp_card(id="past01", title="過去", date="2026年12月20日(日)")
                + '</ul>'
                + '<a class="event-card event-card event-card--sp-column" href="/e/rel01">'
                  '<h3 class="event-card__title">関連</h3>'
                  '<p class="event-card__text event-card__text--date"><span class="event-card__date">日程</span>'
                  '2027年1月12日(火)</p></a>')
        got = ex.parse_livepocket_search(html, TODAY, 45, "osaka")
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-10")
        self.assertEqual(r["detailUrl"], "https://livepocket.jp/e/live01")
        self.assertEqual(r["venue"], "北堀江 club vijon")
        self.assertEqual(r["startTime"], "17:00")
        self.assertEqual(r["lineup"], ["サクヤコノハナ", "W.ダブルヴィー"])
        self.assertEqual(r["region"], "osaka")
        self.assertTrue(r["long"])
        n, mind = ex.livepocket_page_state(html)
        self.assertEqual(n, 2)
        self.assertEqual(mind, "2026-12-20")

    def test_search_horizon_and_prefecture_region(self):
        kobe = _lp_card(id="kb01", title="まねきケチャ 兵庫公演", date="2027年2月5日(金)", pref="兵庫県")
        far = _lp_card(id="far01", title="遠いライブ", date="2027年4月3日(土)")
        got = ex.parse_livepocket_search("<ul class=\"event-card-list\">" + kobe + far + "</ul>",
                                         TODAY, 45, "osaka")
        self.assertEqual([r["lpId"] for r in got], ["kb01"])
        self.assertEqual(got[0]["region"], "kobe")

    def test_noise_filter_keeps_live_and_team_match_only(self):
        matcher = {"norm": {ex._norm("Lumi7's")}, "trusted": set(), "ja": []}
        live = {"title": "『サクヤコノハナ 単独定期公演 Vol.325』", "lineup": ["サクヤコノハナ"]}
        shot = {"title": "1月11日東堂とも撮影会＠大阪", "lineup": []}
        fanmeet = {"title": "あやのん関西初ファンミ♡2027あけおめSP", "lineup": []}
        offkai = {"title": "1/23.24根尾あかり新年オフ会in大阪", "lineup": []}
        goods = {"title": "#PANnana東名阪ツアー2027 ロングTシャツ", "lineup": []}
        talklive = {"title": "刊行記念トークライブ『だからきっと大丈夫』", "lineup": []}
        team_only = {"title": "Lumi7's Valentine 2027", "lineup": ["Lumi7's"]}
        self.assertTrue(ex.is_livepocket_idol(live, {}))
        self.assertFalse(ex.is_livepocket_idol(shot, matcher))
        self.assertFalse(ex.is_livepocket_idol(fanmeet, matcher))
        self.assertFalse(ex.is_livepocket_idol(offkai, matcher))
        self.assertFalse(ex.is_livepocket_idol(goods, matcher))
        self.assertFalse(ex.is_livepocket_idol(talklive, matcher))
        self.assertTrue(ex.is_livepocket_idol(team_only, matcher))
        self.assertFalse(ex.is_livepocket_idol(team_only, {}))

    def test_detail_jsonld_uses_only_verified_fields(self):
        doc = {"@context": "http://schema.org", "@type": "Event",
               "name": "【大阪公演】春のもちっとツアー",
               "startDate": "2027-04-03T00:00", "endDate": "2027-04-03T00:00",
               "location": {"@type": "Place", "name": "北堀江 club vijon"},
               "offers": [{"@type": "Offer", "price": 13000, "priceCurrency": "JPY",
                           "url": "https://livepocket.jp/e/wk150"},
                          {"@type": "Offer", "price": 2000, "priceCurrency": "JPY",
                           "url": "https://livepocket.jp/e/wk150"}],
               "performer": {"@type": "PerformingGroup", "name": "OKINI☆PARTY’S / OMOCHI組"},
               "organizer": {"@type": "Organization", "name": "株式会社イルカ",
                             "url": "https://livepocket.jp/p/kgh5u"}}
        html = ('<script type="application/ld+json">%s</script>'
                '<dl><dt>開演時間</dt><dd>17:00</dd><dt>開場時間</dt><dd>16:20</dd></dl>'
                % json.dumps(doc, ensure_ascii=False))
        info = ex.parse_livepocket_detail(html)
        self.assertEqual(info["venue"], "北堀江 club vijon")
        self.assertEqual(info["prices"], [2000, 13000])
        self.assertEqual(info["performer"], ["OKINI☆PARTY’S", "OMOCHI組"])
        self.assertEqual(info["organizerName"], "株式会社イルカ")
        self.assertEqual(info["organizerUrl"], "https://livepocket.jp/p/kgh5u")
        self.assertEqual((info["openTime"], info["startTime"]), ("16:20", "17:00"))
        self.assertNotIn("availability", info)

    def test_detail_enrichment_sets_price_and_caches(self):
        import tempfile
        html = ('<script type="application/ld+json">%s</script><p>開演時間 17:00 開場時間 16:20</p>' %
                json.dumps({"@type": "Event", "name": "X", "location": {"name": "北堀江 club vijon"},
                            "offers": [{"@type": "Offer", "price": 2000}],
                            "organizer": {"name": "株式会社イルカ"}},
                           ensure_ascii=False))
        calls = []
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: (calls.append(url), html)[1]
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = Path(td) / "lp.json"
                recs = [{"source": "livepocket", "date": "2027-01-10",
                         "detailUrl": "https://livepocket.jp/e/live01", "title": "T",
                         "venue": "v", "lineup": []}]
                now = datetime.datetime(2026, 12, 25, 12, 0, tzinfo=ex.JST)
                st, text = ex.apply_livepocket_details(recs, str(cache), now, budget=5)
                self.assertEqual(st["fetched"], 1)
                self.assertEqual(recs[0]["price"], "¥2,000〜")
                self.assertEqual(recs[0]["openTime"], "16:20")
                self.assertEqual(recs[0]["ticketLinks"][0]["url"], "https://livepocket.jp/e/live01")
                cache.write_text(text, encoding="utf-8")
                recs2 = [dict(recs[0], price="")]
                st2, _ = ex.apply_livepocket_details(recs2, str(cache), now + datetime.timedelta(hours=1), budget=5)
                self.assertEqual(st2["cached"], 1)
                self.assertEqual(st2["fetched"], 0)
                self.assertEqual(len(calls), 1)
                self.assertEqual(recs2[0]["price"], "¥2,000〜")
                recs3 = [dict(recs[0], price="")]
                st3, _ = ex.apply_livepocket_details(recs3, str(cache), now + datetime.timedelta(hours=25), budget=0)
                self.assertEqual(st3["fetched"], 0)
                self.assertEqual(len(calls), 1)
        finally:
            ex.http_get = orig


EN_BLOCK = ('<li class="clearfix ">\n'
            '  <div class="date"><p class="day0">%(date)s (<span class="wday0">日</span>)</p></div>\n'
            '  <div class="event">\n'
            '    <h4><a href="/events/%(id)s">%(title)s</a></h4>\n'
            '    <div class="place">会場: <a href="/places/821">%(venue)s</a></div>\n'
            '    <div class="place"><span class="s">開場 %(open)s 開演 %(start)s 終演 20:30</p></div>\n'
            '    <div class="actor"><ul><li>出演者:</li>%(actors)s</ul></div>\n'
            '  </div>\n'
            '  <div class="note_count"><p title="参加者数">0</p></div>\n'
            '</li>')


def _en_block(date, eid, title, actors, venue="梅田amHALL(アムホール)", open_t="18:30", start="19:00"):
    links = "".join('<li><a href="/actors/x/%d">%s</a></li>' % (i, a) for i, a in enumerate(actors))
    return EN_BLOCK % {"date": date, "id": eid, "title": title, "venue": venue,
                       "open": open_t, "start": start, "actors": links}


class EventernoteTests(unittest.TestCase):
    def _html(self, *blocks):
        return '<div class="gb_event_list clearfix"><ul>' + "".join(blocks) + '</ul></div>'

    def test_list_parsing_and_date_window(self):
        html = self._html(
            _en_block("2027-01-20", "497151", "あおぞらをキミに定期公演（2027/1/20）",
                      ["あおぞらをキミに", "ほのり(あおぞらをキミに)"]),
            _en_block("2026-12-20", "490000", "過去の公演", ["あおぞらをキミに"]),
            _en_block("2027-05-01", "498000", "遠い公演", ["あおぞらをキミに"]),
        )
        rows = ex._eventernote_rows(html)
        self.assertEqual(len(rows), 3)
        got = ex.parse_eventernote_events(html, TODAY, 45, region="osaka")
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-20")
        self.assertEqual(r["detailUrl"], "https://www.eventernote.com/events/497151")
        self.assertEqual(r["venue"], "梅田amHALL(アムホール)")
        self.assertEqual((r["openTime"], r["startTime"]), ("18:30", "19:00"))
        self.assertEqual(r["lineup"], ["あおぞらをキミに", "ほのり(あおぞらをキミに)"])
        self.assertEqual(r["region"], "osaka")

    def test_strict_idol_filter(self):
        # trusted: 수동 큐레이션 근거가 있는 팀만. 자동 기본값(idol)만 붙은 밴드는 뺀다.
        matcher = {"norm": {ex._norm("あおぞらをキミに"), ex._norm("EGG BRAIN")},
                   "trusted": {ex._norm("あおぞらをキミに")}, "ja": []}
        idol_ev = {"title": "あおぞらをキミに定期公演", "lineup": ["あおぞらをキミに"]}
        band_ev = {"title": "DAI暴NEN会 −2026 FINAL SHOW−", "lineup": ["EGG BRAIN"]}
        noise_ev = {"title": "年越しそばオフ会", "lineup": ["あおぞらをキミに"]}
        rock_ev = {"title": "FM802 ROCK FESTIVAL RADIO CRAZY 2026", "lineup": ["あおぞらをキミに"]}
        kw_ev = {"title": "大阪紅牛會ワンマンライブ DEEP RED EVOLUTION", "lineup": []}
        self.assertTrue(ex.is_eventernote_idol(idol_ev, matcher))
        self.assertFalse(ex.is_eventernote_idol(band_ev, matcher))
        self.assertFalse(ex.is_eventernote_idol(noise_ev, matcher))
        self.assertFalse(ex.is_eventernote_idol(rock_ev, matcher))
        self.assertTrue(ex.is_eventernote_idol(kw_ev, matcher))
        # ASCII 팀명 부분 일치 오탐 방지: 'Unity' 가 다른 배우명 안에 있어도 안 걸린다.
        uni = {"norm": {ex._norm("Unity")}, "trusted": {ex._norm("Unity")}, "ja": []}
        self.assertFalse(ex.is_eventernote_idol(
            {"title": "Community Live", "lineup": ["Community Band"]}, uni))


LF_FULL = ('<div class="whiteBack midBox tour">\n'
           '<a href="/events/%(id)s" ><img src="x.jpg" alt="" /></a>\n'
           '<h3 class="artistName"><a href="/events/%(id)s" >%(title)s</a></h3>\n'
           '<p class="date">%(date)s (%(dow)s) %(time)s\n'
           '<br><span class="address">＠%(venue)s (%(pref)s)</span>\n</p>\n'
           '<p class="guestArtist">[出演] %(guest)s</a></p>\n'
           '<p class="attribute">レビュー：--件\n</p>\n'
           '%(genres)s'
           '</div>')


def _lf_block(eid, title, date, venue, pref, guest, genres="アイドル", time="13:00", dow="土"):
    g = '<div class="genres" ><span>%s</span></div>' % genres if genres is not None else ""
    return LF_FULL % {"id": eid, "title": title, "date": date, "dow": dow, "time": time,
                      "venue": venue, "pref": pref, "guest": guest, "genres": g}


class LiveFansTests(unittest.TestCase):
    def test_full_format_block_parsing(self):
        html = _lf_block("2041414", "UP-T FESTIVAL WEST Vol.3", "2027/01/30", "amHALL", "大阪府",
                         "KRD8, カラフルスクリーム, 大阪☆春夏秋冬")
        got = ex.parse_livefans_venue_page(html, venue="amHALL", region="osaka")
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-01-30")
        self.assertEqual(r["detailUrl"], "https://www.livefans.jp/events/2041414")
        self.assertEqual(r["title"], "UP-T FESTIVAL WEST Vol.3")
        self.assertEqual(r["venue"], "amHALL")
        self.assertEqual(r["startTime"], "13:00")
        self.assertEqual(r["lineup"][:2], ["KRD8", "カラフルスクリーム"])
        self.assertEqual(r["lfGenres"], "アイドル")
        self.assertEqual(r["region"], "osaka")

    def test_light_format_block_parsing(self):
        html = ('<div class="midBox liveBox ">\n<a href="/events/1981890"><img alt="" /></a>\n'
                '<p class="title"><a href="/events/1981890">STARGLOW</a></p>\n'
                '<p class="date"><time datetime="2027-02-03T18:00">2027/02/03 (水) 18:00</time></p>\n'
                '<address>＠GLION ARENA KOBE (兵庫県)</address>\n'
                '<p class="artist">STARGLOW</p>\n</div>')
        got = ex.parse_livefans_venue_page(html, venue="GLION ARENA KOBE", region="kobe")
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["date"], "2027-02-03")
        self.assertEqual(r["startTime"], "18:00")
        self.assertEqual(r["venue"], "GLION ARENA KOBE")
        self.assertEqual(r["region"], "kobe")
        self.assertEqual(r["lineup"], ["STARGLOW"])

    def test_livefans_strict_filter(self):
        matcher = {"norm": {ex._norm("STARGLOW"), ex._norm("DEVILOOF")},
                   "trusted": {ex._norm("STARGLOW")}, "ja": []}
        idol_genre = {"title": "KAWAII LAB. 5th ANNIVERSARY TOUR", "lineup": ["FRUITS ZIPPER"],
                      "lfGenres": "アイドル"}
        rock_idol = {"title": "ホ。フェス 2027", "lineup": ["きのホ。"],
                     "lfGenres": "ロック アイドル オルタナティブ/パンク"}
        rock = {"title": "FLOW", "lineup": ["FLOW"], "lfGenres": "ロック"}
        band_untrusted = {"title": "暗黒系ROCK BAR MiDiAN 20周年記念イベント", "lineup": ["DEVILOOF"],
                          "lfGenres": "ハードロック/メタルヴィジュアル系"}
        team_no_genre = {"title": "STARGLOW", "lineup": ["STARGLOW"], "lfGenres": "ポップス"}
        self.assertTrue(ex.is_livefans_idol(idol_genre, matcher))
        self.assertTrue(ex.is_livefans_idol(rock_idol, matcher))
        self.assertFalse(ex.is_livefans_idol(rock, matcher))
        self.assertFalse(ex.is_livefans_idol(band_untrusted, matcher))
        self.assertTrue(ex.is_livefans_idol(team_no_genre, matcher))
        self.assertFalse(ex.is_livefans_idol(team_no_genre, {"norm": set(), "trusted": set(), "ja": []}))


class AggregatorAndHorizonTests(unittest.TestCase):
    def test_new_aggregators_are_never_jsonld_urls(self):
        for u in ("https://www.eventernote.com/events/497151", "https://eventernote.com/events/1",
                  "https://www.livefans.jp/events/2041414", "https://livefans.jp/search/venue/6796"):
            self.assertTrue(idol.is_aggregator_url(u), u)
        self.assertFalse(idol.is_aggregator_url("https://livepocket.jp/e/wk150"))
        self.assertEqual(idol.event_organizer_url(
            {"artist": "X", "detailUrl": "https://www.eventernote.com/events/497151"}), "")
        self.assertEqual(idol.event_organizer_url(
            {"artist": "X", "detailUrl": "https://www.livefans.jp/events/2041414"}), "")
        self.assertIsNone(idol._jsonld_offers({"detailUrl": "https://www.eventernote.com/events/1"}))
        self.assertIsNone(idol._jsonld_offers({"detailUrl": "https://www.livefans.jp/events/2041414"}))
        offer = idol._jsonld_offers({"detailUrl": "https://livepocket.jp/e/wk150", "priceJpy": 2000})
        self.assertEqual(offer, {"@type": "Offer", "url": "https://livepocket.jp/e/wk150",
                                 "price": 2000, "priceCurrency": "JPY"})
        self.assertNotIn("availability", offer)
        self.assertNotIn("validFrom", offer)
        self.assertEqual(idol.event_organizer_url(
            {"artist": "X", "organizerUrl": "https://livepocket.jp/p/kgh5u"}),
            "https://livepocket.jp/p/kgh5u")
        self.assertEqual(idol.event_organizer_url(
            {"artist": "X", "organizerUrl": "https://www.eventernote.com/x"}), "")
        import oshiste_landing as landing
        self.assertTrue(landing.is_aggregator_url("https://www.eventernote.com/events/1"))
        self.assertTrue(landing.is_aggregator_url("https://www.livefans.jp/events/2041414"))
        self.assertFalse(landing.is_aggregator_url("https://livepocket.jp/e/wk150"))

    def test_venue_aliases_and_portal_long_horizon(self):
        self.assertEqual(idol._venue_key("梅田amHALL(アムホール)"), "amhall")
        self.assertEqual(idol._venue_key("amHALL"), "amhall")
        self.assertEqual(idol._venue_key("梅田バナナホール(BananaHall)"), "bananahall")
        self.assertEqual(idol._venue_key("BananaHall"), "bananahall")
        self.assertEqual(idol._venue_key("大阪城音楽堂"), "ongakudo")
        self.assertEqual(idol._venue_key("京都KBSホール"), "kbshall")
        self.assertEqual(idol._venue_key("GLION ARENA KOBE(ジーライオンアリーナ神戸)"), "glion")
        self.assertEqual(idol._venue_key("阿倍野ROCKTOWN"), idol._venue_key("ROCKTOWN"))
        self.assertEqual(idol._venue_key("梅田LIVESPACE ODYSSEY"), idol._venue_key("梅田ODYSSEY"))
        # 이번 달 + 다음 2개월 말일까지 (최소 45일)
        self.assertEqual(idol.portal_long_horizon_days(datetime.date(2026, 12, 25)), 65)
        self.assertEqual(idol.portal_long_horizon_days(datetime.date(2026, 12, 31)), 59)
        self.assertEqual(idol.portal_long_horizon_days(datetime.date(2027, 3, 1)), 91)


class TicketDiveRefreshTests(unittest.TestCase):
    """2026-12-26 dcandy13 누락 재발 방지 — 판매 공개 시각 이후 짧은 주기 갱신 + 변형 표기 키워드."""

    DCANDY13 = {"id": "AiIZqeU3oWdokKD6MIgK", "url": "dcandy13",
                "title": "デスキャンディpresents『その飴を舐めたら死ぬ。』",
                "startEventDate": "2027-01-14T08:40:00.000Z",
                "displayStageDate": "2027-01-14T09:00:00.000Z",
                "venueName": "アメリカ村 FANJ twice", "salesStatus": "applied",
                "performers": [{"name": n} for n in (
                    "デスキャンディ", "ココロシンドローム", "絶望キネマ", "DIAVEL",
                    "カミサマパレード", "MIRA DOLL", "白黒アリス", "KAMuRO")]}

    def _html(self, events):
        doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventList": events}}}}}
        return '<script id="__NEXT_DATA__" type="application/json">%s</script>' % json.dumps(doc)

    def test_dcandy13_parse_time_region_and_team_match(self):
        got = ex.parse_ticketdive_search(self._html([self.DCANDY13]), TODAY, 45, ("osaka", "kobe"))
        self.assertEqual(len(got), 1)
        r = got[0]
        self.assertEqual(r["detailUrl"], "https://ticketdive.com/event/dcandy13")
        self.assertEqual(r["date"], "2027-01-14")
        self.assertEqual(r["venue"], "アメリカ村 FANJ twice")
        self.assertEqual(r["region"], "osaka")
        self.assertEqual((r["openTime"], r["startTime"]), ("17:40", "18:00"))
        self.assertEqual(r["timeText"], "OPEN 17:40 / START 18:00")
        self.assertEqual(r["lineup"][0], "デスキャンディ")
        # 제목에는 아이돌 키워드가 없어도 출연진 8팀이 모두 팀 DB(target_type=idol)에 있어 통과해야 한다.
        text2 = r["title"] + " " + " ".join(r["lineup"])
        self.assertTrue(ex.is_idol_relevant(text2, ex._load_team_names()))
        ev, _ = idol.build_portal_events(got, TODAY, horizon_days=14, long_horizon_days=64)
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["time"], "OPEN 17:40 / START 18:00")
        self.assertEqual(ev[0]["sourceSite"], "ticketdive")

    def test_venue_spelling_variants_are_queried(self):
        for kw in ("FANJ", "FANJ twice", "FANJtwice", "心斎橋FANJ", "アメリカ村FANJ"):
            self.assertIn(kw, ex.TD_VENUE_KEYWORDS)
        # 20건 상한에 밀린 회장의 먼 날짜 공연을 위해 주요 하우스의 '지역명+회장명' 표기도 묻는다.
        self.assertIn("梅田BANGBOO", ex.TD_VENUE_KEYWORDS)
        self.assertIn("心斎橋SUNHALL", ex.TD_VENUE_KEYWORDS)

    def test_short_ttl_cache_reuses_then_refreshes_and_keeps_previous_on_failure(self):
        import tempfile
        now = datetime.datetime(2026, 12, 26, 22, 30, tzinfo=ex.JST)
        html = self._html([self.DCANDY13])
        calls = []
        orig_get, orig_sleep = ex.http_get, ex.time.sleep

        def fake_get(url, timeout=20, encoding=None):
            calls.append(url)
            if url.startswith("https://ticketdive.com/search?q="):
                return html
            raise RuntimeError("offline test")

        ex.http_get, ex.time.sleep = fake_get, (lambda *_: None)
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td_search.json")
                recs, st, text = ex.load_ticketdive_search(TODAY, ("osaka", "kobe"), cache, now, 45)
                self.assertEqual(st["status"], "collected")
                self.assertIsNotNone(text)
                self.assertTrue(any("q=" + urllib.parse.quote("FANJ twice") in u for u in calls))
                self.assertEqual({r["detailUrl"] for r in recs}, {"https://ticketdive.com/event/dcandy13"})
                Path(cache).write_text(text, encoding="utf-8")
                n_calls = len(calls)
                # 30분 뒤(1시간 TTL 안) → 네트워크 없이 캐시 재사용
                recs2, st2, text2 = ex.load_ticketdive_search(
                    TODAY, ("osaka", "kobe"), cache, now + datetime.timedelta(minutes=30), 45)
                self.assertEqual(st2["status"], "cached")
                self.assertIsNone(text2)
                self.assertEqual(len(calls), n_calls)
                self.assertEqual({r["detailUrl"] for r in recs2}, {"https://ticketdive.com/event/dcandy13"})
                # 2시간 뒤 → 다시 받는다(force=False). 이번엔 전부 실패 → 직전 기록 유지
                def failing_get(url, timeout=20, encoding=None):
                    raise RuntimeError("down")
                ex.http_get = failing_get
                recs3, st3, text3 = ex.load_ticketdive_search(
                    TODAY, ("osaka", "kobe"), cache, now + datetime.timedelta(hours=2), 45)
                self.assertEqual(st3["status"], "failed_keep_previous")
                self.assertIsNone(text3)
                self.assertEqual({r["detailUrl"] for r in recs3}, {"https://ticketdive.com/event/dcandy13"})
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep

    def test_cached_portal_refreshes_ticketdive_between_full_collections(self):
        # 2026-12-26: 포털 캐시(19:10 생성)는 신선한 채로 12시간 유지됐고, 그 사이 22:00 에 공개된
        # dcandy13 이 빠졌다. 캐시 재사용 중에도 TicketDive 검색분은 짧은 TTL 로 새로 합쳐야 한다.
        import tempfile
        now = datetime.datetime(2026, 12, 26, 23, 0, tzinfo=ex.JST)
        today = datetime.date(2026, 12, 26)
        doc = {"schema": 1, "generatedAt": "2026-12-26T19:10:53+09:00", "regions": ["osaka"],
               "report": {"status": "collected"}, "events": [
                   {"id": "portal-idol-x", "start": "2026-12-27", "end": "2026-12-27", "region": "osaka",
                    "artist": "既存公演", "venue": "心斎橋BIGCAT", "lineup": [], "time": "START 18:00",
                    "search": "既存公演"}]}
        got = ex.parse_ticketdive_search(self._html([self.DCANDY13]), today, 45, ("osaka", "kobe"))
        orig = (idol.PORTAL_PATH, idol.load_portal_manual, ex.load_ticketdive_search, ex.TD_SEARCH_CACHE_REL)
        calls = []

        def fake_td(today_, regions_, cache_path_, now_, horizon_, **kw):
            calls.append(horizon_)
            return got, {"status": "collected"}, None

        try:
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "portal.json"
                p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                idol.PORTAL_PATH = str(p)
                idol.load_portal_manual = lambda: {"events": [], "patches": {}}
                ex.load_ticketdive_search = fake_td
                ex.TD_SEARCH_CACHE_REL = os.path.join("data", "__td_refresh_test_absent__.json")
                events, rep, text = idol.load_portal_events(today, now, dry=True)
                self.assertEqual(rep["status"], "cached")
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(events), 2)
                self.assertTrue(any(e.get("detailUrl") == "https://ticketdive.com/event/dcandy13"
                                    for e in events))
                self.assertEqual(rep["ticketdive_refresh"]["td_added"], 1)
                self.assertIsNone(text)  # dry run 은 쓰지 않는다
        finally:
            idol.PORTAL_PATH, idol.load_portal_manual, ex.load_ticketdive_search, ex.TD_SEARCH_CACHE_REL = orig

    def test_merge_ticketdive_refresh_appends_once_and_patches_duplicates(self):
        got = ex.parse_ticketdive_search(self._html([self.DCANDY13]), TODAY, 45, ("osaka", "kobe"))
        td_events, _ = idol.build_portal_events(got, TODAY, horizon_days=14, long_horizon_days=64)
        cached = [{"id": "portal-idol-other", "start": "2027-01-14", "end": "2027-01-14",
                   "artist": "別の公演", "venue": "アメリカ村 RUIDO", "lineup": ["X"], "time": "START 19:00",
                   "search": "x"}]
        merged, st = idol.merge_ticketdive_refresh(cached, td_events)
        self.assertEqual(st["td_added"], 1)
        self.assertEqual(len(merged), 2)
        dc = next(e for e in merged if e.get("sourceSite") == "ticketdive")
        self.assertEqual((dc["start"], dc["time"]), ("2027-01-14", "OPEN 17:40 / START 18:00"))
        # 두 번 돌려도 중복이 생기지 않는다
        merged2, st2 = idol.merge_ticketdive_refresh(merged, td_events)
        self.assertEqual((st2["td_added"], st2["td_patched"]), (0, 0))
        self.assertEqual(len(merged2), 2)
        # 같은 공연이 다른 소스로 이미 있으면 새로 넣지 않고 빈 칸(출연진·시간)만 채운다
        dup = [{"id": "portal-idol-dup", "start": "2027-01-14", "end": "2027-01-14",
                "artist": "デスキャンディpresents『その飴を舐めたら死ぬ。』", "venue": "アメリカ村FANJ twice",
                "lineup": [], "time": "공식 스케줄 확인", "search": ""}]
        merged3, st3 = idol.merge_ticketdive_refresh(dup, td_events)
        self.assertEqual((st3["td_added"], st3["td_patched"]), (0, 1))
        self.assertEqual(len(merged3), 1)
        self.assertEqual(merged3[0]["time"], "OPEN 17:40 / START 18:00")
        self.assertIn("デスキャンディ", merged3[0]["lineup"])
        self.assertIn("デスキャンディ", merged3[0]["search"])


class NonIdolBandRuleTests(unittest.TestCase):
    """비아이돌 밴드 제외 규칙 (2026-12-27) — 포털 필터가 밴드를 아이돌로 받지 않고
    'I♡DEVIL'·'Devil ANTHEM.' 같은 실제 아이돌은 그대로 통과시키는지 확인한다."""

    def test_band_record_detected_with_word_boundary(self):
        self.assertTrue(ex.is_non_idol_band_record(
            {"title": "「桂佑生誕ワンマン BIRTHDAY LIVE2026」", "lineup": ["DEVILOOF"]}))
        self.assertTrue(ex.is_non_idol_band_record({"title": "EGG BRAIN 20th ANNIVERSARY", "lineup": []}))
        self.assertFalse(ex.is_non_idol_band_record({"title": "I♡DEVIL Debut Live", "lineup": ["I♡DEVIL"]}))
        self.assertFalse(ex.is_non_idol_band_record({"title": "Devil ANTHEM. 定期公演", "lineup": ["Devil ANTHEM."]}))

    def test_portal_filters_reject_deviloof_but_keep_idol_lookalikes(self):
        band = {"title": "DEVILOOF 生誕祭", "lineup": ["DEVILOOF"]}
        band_fm = {"title": "DEVILOOF 生誕祭 握手会", "lineup": ["DEVILOOF"]}
        band_rookie = {"title": "DEVILOOF デビューライブ", "lineup": ["DEVILOOF"]}
        band_lf = dict(band, lfGenres="アイドル")
        idol_rec = {"title": "I♡DEVIL 生誕祭", "lineup": ["I♡DEVIL"]}
        idol_fm = {"title": "I♡DEVIL 生誕祭 握手会", "lineup": ["I♡DEVIL"]}
        idol_rookie = {"title": "I♡DEVIL デビューライブ", "lineup": ["I♡DEVIL"]}
        idol_lf = dict(idol_rec, lfGenres="アイドル")
        empty = {"norm": set(), "trusted": set(), "ja": []}
        self.assertFalse(ex.is_idol_relevant("「桂佑生誕ワンマン BIRTHDAY LIVE2026」 DEVILOOF", set()))
        self.assertTrue(ex.is_idol_relevant("I♡DEVIL Debut Live", set()))
        self.assertTrue(ex.is_idol_relevant("Devil ANTHEM. 定期公演", set()))
        self.assertFalse(ex.is_livepocket_idol(band, empty))
        self.assertTrue(ex.is_livepocket_idol(idol_rec, empty))
        self.assertFalse(ex.is_eventernote_idol(band, empty))
        self.assertTrue(ex.is_eventernote_idol(idol_rec, empty))
        self.assertFalse(ex.is_livefans_idol(band_lf, empty))
        self.assertTrue(ex.is_livefans_idol(idol_lf, empty))
        self.assertFalse(ex.is_fanmeet_idol(band_fm))
        self.assertTrue(ex.is_fanmeet_idol(idol_fm))
        self.assertFalse(ex.is_rookie_idol(band_rookie, empty))
        self.assertTrue(ex.is_rookie_idol(idol_rookie, empty))

    def test_second_batch_artists_and_club_patterns_rejected(self):
        for rec in (
            {"title": "【昼公演】松岡英明生誕祭《Happy 59th Birthday》東名阪ツアー_大阪公演", "lineup": ["松岡英明"]},
            {"title": "THE冠「新春大独演会〜笑う門には鉄兜ツアー2027〜」", "lineup": ["THE冠"]},
            {"title": "草野華余子 Band Oneman Live 2027 「Reboot on the Deadline」", "lineup": ["草野華余子"]},
            {"title": "TANAKA EXPLOSION", "lineup": ["メルトタイマー", "シナリオアート"]},
            {"title": "RETALIATORY ATTACK", "lineup": ["GASTUNK", "DOOM"]},
            {"title": "Counterfeit Killers Syndikate showcase 2027", "lineup": ["KRUELTY"]},
            {"title": "京産OBOG年末ライブ", "lineup": []},
            {"title": "SOMETHING NEW vol.2", "lineup": ["大和大学軽音楽部", "大阪経済大学軽音楽部"]},
        ):
            self.assertTrue(ex.is_non_idol_band_record(rec), rec)
            self.assertFalse(ex.is_fanmeet_idol(dict(rec, title=rec["title"] + " 握手会")))
            self.assertFalse(ex.is_rookie_idol(dict(rec, title=rec["title"] + " デビューライブ")))
            self.assertFalse(ex.is_idol_relevant(rec["title"] + " " + " ".join(rec["lineup"]), set()))

    def test_second_batch_keeps_real_idols(self):
        for rec in (
            {"title": "I♡DEVIL Debut Live", "lineup": ["I♡DEVIL"]},
            {"title": "Devil ANTHEM. 定期公演", "lineup": ["Devil ANTHEM."]},
            {"title": "冬子・REX生誕祭", "lineup": ["ディノゾール(BAND SET)"]},
            {"title": "超生誕祭 -YUSUKE/KENTO/TAICHI BIRTHDAY LIVE-", "lineup": ["VELLE.J"]},
            {"title": "超Eden2027 Day1", "lineup": ["タイトル未定", "Kolokol"]},
            {"title": "UNISTAGE 〜あけおめ！〜 関西編",
             "lineup": ["ars puella (大阪芸術大学)", "おとめ座のスピカ (武庫川女子大学)"]},
        ):
            self.assertFalse(ex.is_non_idol_band_record(rec), rec)

    def test_zizyola_band_rejected_but_requiem_haru_event_kept(self):
        # 2026-12-27 아카네 T-363 「제외 추천」: ZIYOLA 는 LOUD 록 밴드 — 공연(1/29 DROP) 자체를 chika 에서 뺀다.
        ziyola = {"title": "ZIYOLA再始動主催 「E.D.E.N」", "lineup": ["ZIYOLA"]}
        self.assertTrue(ex.is_non_idol_band_record(ziyola))
        self.assertFalse(ex.is_idol_relevant("ZIYOLA再始動主催 「E.D.E.N」", set()))
        # Requiem HARU. 는 밴드지만 12/30 DROP 공연 자체는 혼합 공연 가능성이 있어 남기고 신인 목록에서만 뺀다.
        requiem = {"title": "Requiem HARU. 1st LIVE Black Requiem ― 狂乱、解禁。― BURNING SAD MAN PR",
                   "lineup": ["Requiem HARU."]}
        self.assertFalse(ex.is_non_idol_band_record(requiem))
        # 단어 경계: ASCII 이름은 다른 단어 안에서 걸리지 않는다
        self.assertFalse(ex.is_non_idol_band_text("ZIYOLAX デビューライブ"))


class TokyoPortalExpansionTests(unittest.TestCase):
    """도쿄 포털 확장(2026-12-27): LivePocket·TicketDive·TIGET·Eventernote 도쿄 권역 수집 규칙."""

    def test_livepocket_tokyo_pref_double_paren_and_other_pref(self):
        # 도쿄 카드는 'BAZZ Live 渋谷 (東京都)（東京都）'처럼 괄호가 겹쳐 붙는다.
        # (LP_CARD 가 회장 뒤에 （pref） 를 붙이므로 venue 에 '(東京都)' 를 남긴다)
        tokyo = _lp_card(id="tk01", title="渋谷アイドルフェス", date="2027年1月10日(日)",
                         venue="BAZZ Live 渋谷 (東京都)", pref="東京都")
        aichi = _lp_card(id="ai01", title="名古屋アイドル", date="2027年1月11日(月)",
                         venue="岡崎市民会館", pref="愛知県")
        html = '<ul class="event-card-list">' + tokyo + aichi + '</ul>'
        recs = ex.parse_livepocket_search(html, TODAY, 64, "tokyo")
        self.assertEqual(len(recs), 2)
        tk = next(r for r in recs if r["lpId"] == "tk01")
        self.assertEqual(tk["region"], "tokyo")
        self.assertEqual(tk["venue"], "BAZZ Live 渋谷")
        self.assertEqual(tk["venuePrefecture"], "東京都")
        # 요청 권역이 도쿄여도 다른 도(愛知県) 카드는 tokoyo 로 물려주지 않는다(other → regions 밖).
        ai = next(r for r in recs if r["lpId"] == "ai01")
        self.assertEqual(ai["region"], "other")
        # 요청 목록에 東京都·도쿄 페이지 상한이 있다
        self.assertIn(("東京都", "tokyo"), ex.LP_PREFS)
        self.assertGreaterEqual(ex.LP_MAX_PAGES_TOKYO, 45)
        self.assertGreater(ex.LP_DETAIL_BUDGET_TOKYO, 0)
        # 카드 파서 자체가 겹친 괄호를 모두 뗀다
        cards = ex._lp_card_records(html)
        self.assertEqual(cards[0]["pref"], "東京都")
        self.assertEqual(cards[0]["venue"], "BAZZ Live 渋谷")

    def test_livepocket_tokyo_binary_search_reads_only_window_pages(self):
        # sort=1 은 먼 날짜 → 가까운 날짜. 50페이지 중 1~34페이지는 지평선(64일) 밖,
        # 35~44페이지는 창 안, 45페이지부터는 과거라고 가정한다.
        def page_html(page):
            if page <= 34:
                d = "2027年6月1日(火)"
            elif page <= 44:
                d = "2027年2月1日(月)"
            else:
                d = "2026年12月1日(火)"
            cards = "".join(_lp_card(id="p%02d_%02d" % (page, i), title="東京アイドルライブ", date=d,
                                     venue="渋谷WWW", pref="東京都") for i in range(20))
            return '<ul class="event-card-list">' + cards + '</ul>'
        calls = []
        orig_get, orig_sleep = ex.http_get, ex.time.sleep

        def fake_get(url, timeout=20, encoding=None):
            calls.append(url)
            page = int(url.rsplit("page=", 1)[1])
            return page_html(page)
        ex.http_get, ex.time.sleep = fake_get, (lambda *_: None)
        try:
            st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
            got = ex.collect_livepocket_tokyo("東京都", TODAY, 64, st, {})
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep
        pages = [int(u.rsplit("page=", 1)[1]) for u in calls]
        # 이진 탐색(≤6) + 창 안 구간(35~46, 3장씩) — 48페이지를 전부 읽지 않는다
        self.assertLessEqual(len(pages), 18, pages)
        self.assertIn(35, pages)
        self.assertIn(45, pages)
        self.assertNotIn(1, pages)
        self.assertEqual(len(got), 10 * 20)   # 35~44페이지 10페이지 × 20카드 = 창 안 카드만
        self.assertEqual(st["pages_failed"], 0)
        self.assertEqual({r["region"] for r in got}, {"tokyo"})

    def test_livepocket_detail_budget_tokyo_is_separate(self):
        import tempfile
        html = ('<script type="application/ld+json">%s</script>' % json.dumps(
            {"@type": "Event", "name": "X", "location": {"name": "渋谷 duo"},
             "offers": [{"@type": "Offer", "price": 2500}]}, ensure_ascii=False))
        calls = []
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: (calls.append(url), html)[1]
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = Path(td) / "lp.json"
                recs = [
                    {"source": "livepocket", "date": "2027-01-10", "detailUrl": "https://livepocket.jp/e/os",
                     "title": "T", "venue": "v", "lineup": [], "region": "osaka"},
                    {"source": "livepocket", "date": "2027-01-10", "detailUrl": "https://livepocket.jp/e/tk",
                     "title": "T", "venue": "v", "lineup": [], "region": "tokyo"},
                ]
                now = datetime.datetime(2026, 12, 27, 12, 0, tzinfo=ex.JST)
                st, _ = ex.apply_livepocket_details(recs, str(cache), now, budget=1, budget_tokyo=1)
                self.assertEqual((st["fetched"], st["fetched_tokyo"]), (2, 1))
                self.assertEqual(len(calls), 2)
                # 오사카 예산이 0이어도 도쿄 몫은 따로 쓴다
                recs2 = [{"source": "livepocket", "date": "2027-01-10",
                          "detailUrl": "https://livepocket.jp/e/os", "title": "T",
                          "venue": "v", "lineup": [], "region": "osaka"},
                         {"source": "livepocket", "date": "2027-01-10",
                          "detailUrl": "https://livepocket.jp/e/tk", "title": "T",
                          "venue": "v", "lineup": [], "region": "tokyo"}]
                st2, _ = ex.apply_livepocket_details(recs2, str(cache), now + datetime.timedelta(hours=25),
                                                    budget=0, budget_tokyo=1)
                self.assertEqual(st2["fetched"], 1)
                self.assertEqual(calls[-1], "https://livepocket.jp/e/tk")
                self.assertEqual(recs2[1]["price"], "¥2,500〜")
                self.assertNotIn("price", recs2[0])
        finally:
            ex.http_get = orig

    def test_ticketdive_tokyo_keywords_and_region(self):
        self.assertIn("渋谷", ex.TD_KEYWORDS)
        self.assertIn("新宿", ex.TD_KEYWORDS)
        self.assertIn("Zirco Tokyo", ex.TD_VENUE_KEYWORDS)
        self.assertIn("池袋リヴォイス", ex.TD_VENUE_KEYWORDS)
        doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventList": [
            {"id": "t", "url": "tokyo-yes", "title": "渋谷アイドルフェス",
             "startEventDate": "2027-01-10T09:00:00.000Z", "venueName": "SHIBUYA DESEO",
             "performers": [{"name": "あおぞらをキミに"}]},
            {"id": "z", "url": "zirco-yes", "title": "BRIGHT FUTURE IDOL",
             "startEventDate": "2027-01-10T09:00:00.000Z", "venueName": "Zirco Tokyo", "performers": []},
            {"id": "n", "url": "nagoya-no", "title": "名古屋アイドル",
             "startEventDate": "2027-01-10T09:00:00.000Z", "venueName": "名古屋ReNY", "performers": []},
        ]}}}}}
        html = '<script id="__NEXT_DATA__">%s</script>' % json.dumps(doc, ensure_ascii=False)
        got = ex.parse_ticketdive_search(html, TODAY, 64, ("osaka", "kobe", "tokyo"))
        self.assertEqual({r["detailUrl"]: r["region"] for r in got},
                         {"https://ticketdive.com/event/tokyo-yes": "tokyo",
                          "https://ticketdive.com/event/zirco-yes": "tokyo"})
        # 지역 목록이 간사이만이면 도쿄는 여전히 빠진다
        got2 = ex.parse_ticketdive_search(html, TODAY, 64, ("osaka", "kobe"))
        self.assertEqual(got2, [])

    def test_tiget_tokyo_pref_accepted_only_when_region_enabled(self):
        card = ('<a class="c-event-card c-event-card--panel pg-events-index__card" href="/events/545145">'
                '<div class="c-event-card__body"><div class="c-event-card__title">RING IDOL CIRCUS</div>'
                '<div class="c-event-card__meta"><div class="c-event-card__meta-label">開催</div>'
                '<div class="c-event-card__meta-value">2026年12月29日(火)</div></div>'
                '<div class="c-event-card__meta"><div class="c-event-card__meta-label">出演</div>'
                '<div class="c-event-card__meta-value">AIMIA / meluQ</div></div>'
                '<div class="c-event-card__meta"><div class="c-event-card__meta-label">場所</div>'
                '<div class="c-event-card__meta-value">%s</div></div></div></a>')
        tokyo = card % "東京都"
        osaka = card % "大阪府"
        aichi = card % "愛知県"
        html = tokyo + osaka + aichi
        got = ex.parse_tiget_list(html, TODAY, 45, ("osaka", "kobe", "tokyo"))
        self.assertEqual([(r["region"], r["venuePrefecture"]) for r in got],
                         [("tokyo", "東京都"), ("osaka", "大阪府")])
        got2 = ex.parse_tiget_list(html, TODAY, 45, ("osaka", "kobe"))
        self.assertEqual([r["region"] for r in got2], ["osaka"])
        # 가나가와도 도쿄 권역(도쿄·요코하마)으로 받는다
        self.assertEqual(ex.TIGET_PLACE_REGION["神奈川県"], "tokyo")

    def test_eventernote_tokyo_places_pref_and_region(self):
        places = {(pid, region) for pid, _name, region in ex.EVENTENTERNOTE_PLACES}
        self.assertIn((884, "tokyo"), places)     # 秋葉原P.A.R.M.S
        self.assertIn((7880, "tokyo"), places)    # 白金高輪SELENE b2
        self.assertIn((200, "tokyo"), places)     # HOLIDAY SHINJUKU
        self.assertEqual(ex.EVENTENTERNOTE_TOKYO_PREF, 13)
        html = '<div class="gb_event_list clearfix"><ul>' + _en_block(
            "2027-01-20", "497151", "東京アイドル定期公演", ["あおぞらをキミに"],
            venue="白金高輪SELENE b2") + '</ul></div>'
        got = ex.parse_eventernote_events(html, TODAY, 45, region="tokyo", venue_fallback="白金高輪SELENE b2")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["region"], "tokyo")

    def test_region_rules_cover_tokyo_venues_and_keep_osaka(self):
        for venue in ("SHIBUYA DESEO", "Zirco Tokyo", "恵比寿CreAto", "白金高輪SELENE b2",
                      "池袋リヴォイス", "池袋Re:Voice", "duo MUSIC EXCHANGE", "Spotify O-EAST",
                      "新宿ReNY", "渋谷REX", "池袋BlackHole", "新宿MARZ"):
            self.assertEqual(ex.classify_region_local(venue), "tokyo", venue)
        for venue in ("梅田BANGBOO", "心斎橋VARON", "なんばHatch", "神戸ワールド記念ホール"):
            self.assertNotEqual(ex.classify_region_local(venue), "tokyo", venue)


if __name__ == "__main__":
    unittest.main()
