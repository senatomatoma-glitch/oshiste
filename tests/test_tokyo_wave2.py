"""도쿄 2차 대확장(2026-12-27) 오프라인 검증 — A급 11곳 직수집·포털 전면 개방·병렬 수집·제외 확정.

모두 실제 응답에서 딱 필요한 만큼만 잘라 만든 오프라인 표본이다(네트워크 없음).
"""
import datetime
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_extra_sources as ex  # noqa: E402

TODAY = datetime.date(2026, 12, 27)
NOW = datetime.datetime(2026, 12, 27, 13, 0, tzinfo=idol.JST)


# --- 실제 마크업을 줄인 표본들 ---------------------------------------------------------
DEEPA = (
    '<table><tr>'
    '<td class="" data-date="20261230">'
    '<a href="https://www.otsukadeepa.jp/schedule/detail/54911" '
    'class="schedule schedule_category_2 subject">Dolly Kiss主催対バン【Dolly Tea Party Vol.5】</a>'
    '</td><td class="empty" data-date="20261231"><span>&nbsp;</span></td>'
    '</tr></table>'
)

LDK = (
    '<div id="post-25810" class="post-25810 post type-post status-publish format-standard hentry category-1">'
    '<div class="post-content no-thumbnail"><div class="post-title-wrapper">'
    '<h2 class="post-title">\n1/3(日)</h2><div class="clear"></div></div>'
    '<div class="post-content-content">\n'
    '<p><strong>「You Make Lucia vol.2 〜New Year Special〜」</strong><br />\n&nbsp;<br />\n'
    '<a href="https://x.com/Innocent_Lucia_" target="_blank" rel="noopener">Innocent Lucia</a><br />\n'
    '&nbsp;<br />\nOPEN12:40/START13:00<br />\n優先￥3000/通常￥0<br />\n(1ドリンク代￥700別)</p>\n'
    '<p><a href="https://ticketdive.com/event/lucia_0103" target="_blank">Ticket Dive</a></p>\n'
    '\t<div class="clear"></div>\n</div></div></div>'
    '<div id="post-25821" class="post-25821 post type-post status-publish format-standard hentry category-1">'
    '<div class="post-content no-thumbnail"><div class="post-title-wrapper">'
    '<h2 class="post-title">\n1/22(金) ALL NIGHT</h2><div class="clear"></div></div>'
    '<div class="post-content-content">\n<p>PRIVATE PARTY</p>\n'
    '\t<div class="clear"></div>\n</div></div></div>'
    '<div id="post-25999" class="post-25999 post type-post status-publish format-standard hentry category-1">'
    '<div class="post-content no-thumbnail"><div class="post-title-wrapper">'
    '<h2 class="post-title">\n2/1(月)</h2><div class="clear"></div></div>'
    '<div class="post-content-content">\n<p><strong>別月イベント</strong></p>\n'
    '\t<div class="clear"></div>\n</div></div></div>'
    '<div id="blog_nav_buttons" class="navigation"><div class="alignright">'
    '<a href="https://starlounge.jp/2027/01/page/2/" >Next <span>&raquo;</span></a></div></div>'
)

HEARTS = (
    '<section id="schedule-head"><h3>2026.12</h3></section>'
    '<div class="liveSpec" ><div class="artistImg one-fifth">'
    '<a href="https://hearts-web.net/next/live-schedule/12-1-4/" title="Little Reward">'
    '<p class="theDay">01 </p><p class="theWeek">Tue</p></a></div>'
    '<div class="three-fifth last"><a href="https://hearts-web.net/next/live-schedule/12-1-4/">'
    '<p class="theSubTitle">Tribu presents</p><h4 class="theTitle">Little Reward</h4></a>'
    '<ul class="list liveSpec"><li>nem仔\n / RICEMOSH!?\n / SAKA-SAMA</li>'
    '<li>\nopen 18:20 / \nstart 18:40　|　\nadv ¥2,900 / \ndoor ¥3,400</li></ul></div>'
    '<div class="clear"></div></div>'
    '<div class="liveSpec" ><div class="artistImg one-fifth">'
    '<a href="https://hearts-web.net/next/live-schedule/12-30-1/"><p class="theDay">30 </p>'
    '<p class="theWeek">Wed</p></a></div>'
    '<div class="three-fifth last"><a href="https://hearts-web.net/next/live-schedule/12-30-1/">'
    '<h4 class="theTitle">ホールレンタル</h4></a>'
    '<ul class="list liveSpec"><li>詳細未定</li><li>open 00:00 / start 00:00</li></ul></div>'
    '<div class="clear"></div></div>'
)

OMATSURI = (
    '<div class="blog-entry event-wrap row" event-date="2027-01-05">'
    '<div class="col-sm-4 col-xs-12"><div class="blog-img"><a href="/events/48577">'
    '<div class="image-bg" style=\'background-image: url("https://ems.omatsuri.tech/x.png");\'></div>'
    '</a></div></div>'
    '<div class="col-sm-8 col-xs-12 event-info"><div class="desc"><div class="flex-child-group">'
    '<div class="date"><span class="month">1 /</span><span class="day">05</span>'
    '<span class="week ">火</span></div></div>'
    '<div class="flex-child-group"><div class="meta"></div>'
    '<h2><a href="/events/48577">ゆるメェ〜るモ！〜ゆるめるモ！新年一発目ライブ〜</a></h2></div></div>'
    '<div class="info"><p class="act">\n<span>ゆるめるモ！</span>\n</p>'
    '<p class="time">\nOPEN 19:00\n/\nSTART 19:30\n</p>'
    '<p><span class="ticket-price__label">Aチケット￥3,000 (+1drink¥600) </span></p>'
    '<p>2027/1/5(火)\nopen 19:00 / start 19:30\nチケットはこちら\n'
    'https://ticketdive.com/event/ylmlm2027</p></div></div></div>'
    '<div class="blog-entry event-wrap row" event-date="2027-01-06">'
    '<div class="blog-img"><a href="/events/48580"><div></div></a></div>'
    '<div class="event-info"><div class="desc"><h2><a href="/events/48580">PRIVATE RENTAL</a></h2></div>'
    '<div class="info"><p class="act"></p><p class="time">OPEN 00:00 / START 00:00</p></div></div></div>'
)

PIGOO = json.dumps({"results": {"paged": 1, "max_paged": 1, "items": [
    {"Event": {"id": 9835, "status": 1, "start_date": "2026-12-28 18:30:00",
               "end_date": "2026-12-28 22:00:00", "title": "ArcJewelコンフィズールLIVE！2026 Winter",
               "reservation_url": "", "open_date": "2026-12-28 18:00:00", "price": 3000,
               "1drink": 1, "drink_price": 600, "day_price": 3500,
               "reserve_start_date": "2026-12-08 21:00:00", "reserve_end_date": "2026-12-26 21:00:00"},
     "Artists": [{"Artist": {"id": 1112, "name": "Ange☆Reve"}},
                 {"Artist": {"id": 2639, "name": "Gran☆Ciel"}}]},
    {"Event": {"id": 9900, "status": 1, "start_date": "2027-04-01 18:30:00",
               "title": "遠い月の公演", "open_date": "2027-04-01 18:00:00", "price": 0,
               "day_price": 0, "1drink": 0, "drink_price": 0},
     "Artists": [{"Artist": {"id": 1, "name": "遠いチーム"}}]},
]}}, ensure_ascii=False)


class TokyoWave2LivehouseListTests(unittest.TestCase):
    """A급 11곳 등록 값 — region=tokyo·nook=False·파서·URL."""

    NEW = {"deepa": "bassontop", "seata": "bassontop", "vampkin": "bassontop",
           "akibacultures": "pigoo", "shangrila": "ldk", "starlounge": "ldk",
           "heartsnext": "hearts", "heartsplus": "hearts",
           "marz": "omatsuri", "grit": "omatsuri", "goodman": "omatsuri"}

    def test_eleven_new_tokyo_venues_registered(self):
        keys = {v["key"] for v in idol.LIVEHOUSES}
        for k, parser in self.NEW.items():
            self.assertIn(k, keys)
            site = idol.LIVEHOUSE_BY_KEY[k]
            self.assertEqual(site.get("parser"), parser, k)
            self.assertEqual(site.get("region"), "tokyo", k)
            self.assertEqual(site.get("region_label"), "도쿄·요코하마", k)
            self.assertTrue(site.get("venue_ja"), k)
            if parser in ("pigoo", "ldk", "hearts", "omatsuri"):
                # 목록·API 안에 출연진·시간·가격이 있어 개별 상세 요청이 없다
                self.assertEqual(site.get("detail_mode"), "month", k)
            if parser == "pigoo":
                self.assertIn("map.pigoo.jp", site["single_url"])
            else:
                self.assertIn("{year}", site["calendar_url"])
        # 밴드·클럽 공연이 섞이는 회장(Bass On Top 3·GRIT·GOODMAN)은 제목 아이돌 키워드 필터를 건다
        for k in ("deepa", "seata", "vampkin", "grit", "goodman"):
            self.assertTrue(idol.LIVEHOUSE_BY_KEY[k].get("keyword_filter"), k)
        # 순수 아이돌 회장은 키워드 필터 없이 전부 받는다
        for k in ("akibacultures", "shangrila", "starlounge", "heartsnext", "heartsplus", "marz"):
            self.assertFalse(idol.LIVEHOUSE_BY_KEY[k].get("keyword_filter"), k)

    def test_deepa_bassontop_calendar_and_detail(self):
        site = idol.LIVEHOUSE_BY_KEY["deepa"]
        got = idol.parse_livehouse_month(DEEPA, 2026, 12, site,
                                         "https://www.otsukadeepa.jp/schedule/calendar/2026/12/")
        self.assertEqual([(g["date"], g["title"], g["detailId"]) for g in got],
                         [("2026-12-30", "Dolly Kiss主催対バン【Dolly Tea Party Vol.5】", "54911")])
        self.assertEqual(got[0]["detailUrl"],
                         "https://www.otsukadeepa.jp/schedule/detail/54911")

    def test_ldk_month_parses_detail_and_skips_placeholders_and_other_months(self):
        site = idol.LIVEHOUSE_BY_KEY["starlounge"]
        got = idol.parse_livehouse_month(LDK, 2027, 1, site, "https://starlounge.jp/2027/01/")
        self.assertEqual([(g["date"], g["title"], g["detailId"]) for g in got],
                         [("2027-01-03", "「You Make Lucia vol.2 〜New Year Special〜」", "25810")])
        d = got[0]["detail"]
        self.assertEqual(d["lineup"], ["Innocent Lucia"])
        self.assertEqual((d["openTime"], d["startTime"]), ("12:40", "13:00"))
        self.assertIn("優先￥3000", d["price"])
        self.assertEqual(d["ticketLinks"], [{"label": "TicketDive",
                                             "url": "https://ticketdive.com/event/lucia_0103"}])
        # 다른 달(2/1) 포스트는 섞이지 않는다(위 목록에 없음) + 'Next »' 링크 → 다음 페이지 URL
        self.assertEqual(idol._ldk_next_page(LDK, "https://starlounge.jp/2027/01/"),
                         "https://starlounge.jp/2027/01/page/2/")

    def test_ldk_midnight_start(self):
        html = LDK.replace("OPEN12:40/START13:00", "OPEN 23:45 / START 0:15")
        site = idol.LIVEHOUSE_BY_KEY["shangrila"]
        got = idol.parse_livehouse_month(html, 2027, 1, site, "https://www.shan-gri-la.jp/tokyo/2027/01/")
        self.assertEqual((got[0]["detail"]["openTime"], got[0]["detail"]["startTime"]),
                         ("23:45", "24:15"))

    def test_hearts_month_parses_lineup_time_price_and_skips_rental(self):
        site = idol.LIVEHOUSE_BY_KEY["heartsnext"]
        got = idol.parse_livehouse_month(HEARTS, 2026, 12, site)
        self.assertEqual([(g["date"], g["title"]) for g in got],
                         [("2026-12-01", "Little Reward")])
        d = got[0]["detail"]
        self.assertEqual(d["lineup"], ["nem仔", "RICEMOSH!?", "SAKA-SAMA"])
        self.assertEqual((d["openTime"], d["startTime"]), ("18:20", "18:40"))
        self.assertEqual(d["price"], "adv ¥2,900 / door ¥3,400")
        self.assertEqual(got[0]["detailUrl"], "https://hearts-web.net/next/live-schedule/12-1-4/")
        # 월 헤더가 다른 달이면 받지 않는다
        self.assertEqual(idol.parse_livehouse_month(HEARTS, 2027, 1, site), [])

    def test_omatsuri_month_parses_detail_and_skips_private_rental(self):
        site = idol.LIVEHOUSE_BY_KEY["marz"]
        got = idol.parse_livehouse_month(OMATSURI, 2027, 1, site, "https://www.marz.jp/events?date=2027%2F01")
        self.assertEqual([(g["date"], g["title"], g["detailId"]) for g in got],
                         [("2027-01-05", "ゆるメェ〜るモ！〜ゆるめるモ！新年一発目ライブ〜", "48577")])
        d = got[0]["detail"]
        self.assertEqual(d["lineup"], ["ゆるめるモ！"])
        self.assertEqual((d["openTime"], d["startTime"]), ("19:00", "19:30"))
        self.assertIn("Aチケット￥3,000", d["price"])
        self.assertEqual(d["ticketLinks"], [{"label": "TicketDive",
                                             "url": "https://ticketdive.com/event/ylmlm2027"}])
        self.assertEqual(got[0]["detailUrl"], "https://www.marz.jp/events/48577")

    def test_pigoo_events_parse_lineup_price_sales_and_horizon(self):
        got = idol.parse_pigoo_events(PIGOO, TODAY, 64, "akibacultures")
        self.assertEqual(len(got), 1)                      # 2027-04-01 은 창(64일) 밖
        e = got[0]
        self.assertEqual((e["date"], e["title"], e["detailId"]),
                         ("2026-12-28", "ArcJewelコンフィズールLIVE！2026 Winter", "9835"))
        self.assertEqual(e["detailUrl"], "https://map.pigoo.jp/events/view/9835")
        d = e["detail"]
        self.assertEqual(d["lineup"], ["Ange☆Reve", "Gran☆Ciel"])
        self.assertEqual((d["openTime"], d["startTime"]), ("18:00", "18:30"))
        self.assertEqual(d["price"], "前売 ¥3,000 / 当日 ¥3,500 / 1ドリンク ¥600別")
        self.assertEqual(d["ticketSales"][0]["start"], "2026-12-08T21:00+09:00")
        self.assertEqual(d["saleEnd"], "2026-12-26T21:00+09:00")

    def test_build_auto_events_new_venues_tokyo_nook_false_and_detail(self):
        entries = [dict(g) for g in idol.parse_livehouse_month(
            LDK, 2027, 1, idol.LIVEHOUSE_BY_KEY["starlounge"], "u")]
        entries += [dict(g) for g in idol.parse_pigoo_events(PIGOO, TODAY, 64, "akibacultures")]
        entries += [dict(g) for g in idol.parse_livehouse_month(
            OMATSURI, 2027, 1, idol.LIVEHOUSE_BY_KEY["marz"], "u")]
        events, stats = idol.build_auto_events(entries, [], TODAY, NOW)
        self.assertEqual(stats["kept"], 3)
        for ev in events:
            self.assertEqual(ev["region"], "tokyo")
            self.assertFalse(ev["nook"])
            self.assertIn("tokyo", ev["search"])
            self.assertNotIn("osaka", ev["search"])
        ldk_ev = next(e for e in events if e["sourceSite"] == "starlounge")
        self.assertEqual(ldk_ev["time"], "OPEN 12:40 / START 13:00")
        self.assertEqual(ldk_ev["lineup"], ["Innocent Lucia"])
        pigoo_ev = next(e for e in events if e["sourceSite"] == "akibacultures")
        self.assertEqual(pigoo_ev["ticketSales"][0]["labelJa"], "予約")
        self.assertEqual(pigoo_ev["venue"], "아키하바라 AKIBAカルチャーズ劇場")
        self.assertEqual(idol.airbnb_search_query(ldk_ev), "Shibuya--Tokyo--Japan")
        self.assertEqual(idol.airbnb_search_query(pigoo_ev), "Taito--Tokyo--Japan")

    def test_venue_key_merges_new_venue_spellings(self):
        pairs = [
            ("오츠카 Deepa", "大塚Deepa"),
            ("키치조지 CLUB SEATA", "CLUB SEATA"),
            ("아사쿠사 VAMPKIN", "浅草VAMPKIN"),
            ("아키하바라 AKIBAカルチャーズ劇場", "AKIBAカルチャーズ劇場"),
            ("시모키타자와 샹그리라", "下北沢シャングリラ"),
            ("시부야 Star Lounge", "Star Lounge"),
            ("오츠카 Hearts Next", "大塚Hearts Next"),
            ("오츠카 Hearts +", "大塚Hearts+"),
            ("신주쿠 MARZ", "新宿MARZ"),
            ("GRIT at Shibuya", "GRIT at Shibuya"),
            ("아키하바라 CLUB GOODMAN", "秋葉原CLUB GOODMAN"),
        ]
        for a, b in pairs:
            self.assertEqual(idol._venue_key(a), idol._venue_key(b), (a, b))

    def test_region_rules_cover_new_tokyo_venues(self):
        for venue in ("大塚Deepa", "吉祥寺CLUB SEATA", "浅草VAMPKIN", "AKIBAカルチャーズ劇場",
                      "下北沢シャングリラ", "渋谷Star Lounge", "大塚Hearts Next", "大塚Hearts+",
                      "新宿MARZ", "GRIT at Shibuya", "秋葉原CLUB GOODMAN"):
            self.assertEqual(idol.classify_region(venue), "tokyo", venue)
            self.assertEqual(ex.classify_region_local(venue), "tokyo", venue)


class PlaceholderAndNonIdolTests(unittest.TestCase):
    """'詳細画像をご確認下さい。' 같은 안내문 차단 + 사용자 확정 비아이돌·아티스트 분류."""

    def test_livehouse_detail_and_portal_lineup_drop_placeholder_teams(self):
        detail_html = (
            '<dl class="act"><dt>出演</dt><dd>詳細画像をご確認下さい。 / 本物のアイドル</dd></dl>'
            '<dl class="openTime"><dt>時間</dt><dd>OPEN 18:00 / START 18:30</dd></dl>'
        )
        d = idol.parse_livehouse_detail(detail_html)
        self.assertEqual(d["lineup"], ["本物のアイドル"])
        rec = {"source": "idolgenba", "date": "2026-12-28", "title": "忘年会ライブ", "venue": "アメリカ村 DROP",
               "lineup": ["詳細画像をご確認下さい。", "Aチーム"]}
        ev = idol._portal_to_event(rec)
        self.assertEqual(ev["lineup"], ["Aチーム"])

    def test_user_confirmed_non_idol_names(self):
        # 2026-12-27 세나님 확정 — まみれた(V系 록밴드) · 架乃ゆら(배우·모델) · 斉藤雪乃(철도·라디오 탤런트)
        for nm in ("まみれた", "架乃ゆら", "斉藤雪乃"):
            self.assertIn(nm, ex.NON_IDOL_NAMES)
            self.assertTrue(ex.is_non_idol_band_text("アイドルフェス " + nm), nm)
        # 朝練ガールズ·哲誠는 비아이돌 제외가 아니라 artist 분류다
        for nm in ("朝練ガールズ", "哲誠"):
            self.assertFalse(ex.is_non_idol_band_text(nm), nm)
            self.assertNotIn(nm, ex.NON_IDOL_NAMES)

    def test_user_confirmed_artists_are_target_type_artist(self):
        events = [
            {"id": "e1", "cat": "chika", "region": "tokyo", "auto": True, "portal": True,
             "artist": "朝練ガールズ 定期公演", "lineup": ["朝練ガールズ"],
             "stay": {"checkin": "2027-01-10", "checkout": "2027-01-11"}},
            {"id": "e2", "cat": "chika", "region": "tokyo", "auto": True, "portal": True,
             "artist": "哲誠 ワンマンライブ", "lineup": ["哲誠"],
             "stay": {"checkin": "2027-01-11", "checkout": "2027-01-12"}},
        ]
        doc, index = idol.build_teams_doc(events, {}, NOW)
        by = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(by["朝練ガールズ"]["target_type"], "artist")
        self.assertEqual(by["哲誠"]["target_type"], "artist")
        self.assertGreaterEqual(doc["counts"]["target_type"]["artist"], 2)


class TokyoPortalWave2Tests(unittest.TestCase):
    """포털 전면 개방 — 예산·키워드·Eventernote 하루 검색·병렬 상한."""

    def test_budgets_fully_opened(self):
        self.assertEqual(ex.LP_DETAIL_BUDGET_TOKYO, 397)
        import inspect
        self.assertEqual(inspect.signature(ex.collect).parameters["tiget_detail_budget_tokyo"].default, 134)
        self.assertEqual(ex.EN_DAY_LIMIT, 100)
        self.assertEqual(ex.EN_DAY_TOKYO_MAX_PAGES, 2)
        for kw in ("五反田", "六本木", "上野", "中野", "高円寺", "吉祥寺", "代官山", "神田",
                   "水道橋", "高田馬場", "目黒", "赤坂", "大塚", "横浜", "川崎"):
            self.assertIn(kw, ex.TD_KEYWORDS, kw)
        for kw in ("Spotify O-EAST", "O-WEST", "duo MUSIC EXCHANGE", "SHIBUYA RING", "渋谷近未来会館",
                   "AKIBAカルチャーズ劇場", "神田スクエアホール", "Veats Shibuya", "新宿MARZ", "GRIT at Shibuya"):
            self.assertIn(kw, ex.TD_VENUE_KEYWORDS, kw)
        # 키워드 중복 없음
        self.assertEqual(len(ex.TD_SEARCH_KEYWORDS), len(set(ex.TD_SEARCH_KEYWORDS)))

    def test_parallel_helpers_host_cap_and_order(self):
        self.assertEqual(ex._host_key("https://example.com/a/b?x=1"), "example.com")
        sem = ex.host_semaphore("https://example.com/1")
        self.assertIs(sem, ex.host_semaphore("https://example.com/2?q=3"))
        self.assertIsNot(sem, ex.host_semaphore("https://other.example.org/x"))
        self.assertEqual(ex.map_parallel(lambda x: x * 2, [1, 2, 3, 4], workers=4), [2, 4, 6, 8])
        self.assertEqual(ex.map_parallel(lambda x: x + 1, [], workers=4), [])

    def test_tokyo_portal_two_sources_and_required_keys(self):
        self.assertIn("idol_live_tokyo", idol.PORTAL_SOURCES)
        self.assertIn("idolwatch_tokyo", idol.PORTAL_SOURCES)
        for k in ("idol_live_tokyo", "idolwatch_tokyo"):
            self.assertIn(k, idol.PORTAL_REQUIRED_SOURCES)
        # idolwatch 도쿄는 pg=2 페이지까지, idol_live 도쿄는 /events/tokyo
        seen = []

        def fake_get(url, timeout=25):
            seen.append(url)
            return "<html></html>"

        orig = idol._http_get_text
        orig_sleep = idol.time.sleep
        orig_collect = ex.collect
        idol._http_get_text = fake_get
        idol.time.sleep = lambda *_: None
        ex.collect = lambda *a, **k: ([], {"sources": {}, "records_total": 0})
        try:
            recs, report = idol.collect_portal_sources(TODAY, NOW, ("tokyo",))
        finally:
            idol._http_get_text = orig
            idol.time.sleep = orig_sleep
            ex.collect = orig_collect
        self.assertTrue(any(u == "https://idol-live.net/events/tokyo" for u in seen), seen[:5])
        self.assertTrue(any("idolwatch.jp/live/tokyo?es=all" in u for u in seen))
        self.assertTrue(any("idolwatch.jp/live/tokyo?es=all&pg=2" in u for u in seen))
        self.assertIn("idol_live_tokyo", report["sources"])
        self.assertIn("idolwatch_tokyo", report["sources"])

    def test_eventernote_uses_tokyo_day_search_and_drops_tokyo_places_words(self):
        calls = []

        def fake_get(url, timeout=20, encoding=None):
            calls.append(url)
            return "<html></html>"

        fake_td = lambda *a, **k: ([], {"status": "collected", "pages_ok": 0, "pages_failed": 0,
                                         "records": 0, "kept": 0}, None)
        orig_get, orig_sleep = ex.http_get, ex.time.sleep
        orig_td = ex.load_ticketdive_search
        ex.http_get = fake_get
        ex.time.sleep = lambda *_: None
        ex.load_ticketdive_search = fake_td
        try:
            ex.collect(TODAY, ("osaka", "kobe", "tokyo"), long_horizon=64, now=NOW)
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep
            ex.load_ticketdive_search = orig_td
        en = [u for u in calls if "eventernote.com" in u]
        day_urls = [u for u in en if "day=" in u]
        # 오늘부터 64일 뒤까지 하루 1요청 × 65
        self.assertEqual(len(day_urls), 65)
        self.assertIn("prefecture_id=13", day_urls[0])
        self.assertIn("limit=100", day_urls[0])
        self.assertIn("year=2026", day_urls[0])
        self.assertIn("month=12", day_urls[0])
        self.assertIn("day=27", day_urls[0])
        # 도쿄 장소 페이지·도쿄 월 검색·도쿄 키워드 검색은 일별 검색이 덮으므로 부르지 않는다
        self.assertFalse(any("/places/884/" in u or "/places/7880/" in u or "/places/200/" in u for u in en))
        self.assertFalse(any("month=" in u and "prefecture_id=13" in u and "day=" not in u for u in en))
        self.assertFalse(any("keyword=" in u and "prefecture_id=13" in u for u in en))
        # 오사카 월 검색·키워드 검색은 그대로
        self.assertTrue(any("month=" in u and "prefecture_id=27" in u and "day=" not in u for u in en))
        self.assertTrue(any("keyword=" in u and "prefecture_id=27" in u for u in en))

    def test_eventernote_day_search_paginates_only_when_100_rows(self):
        rows = "".join(
            '<li class="clearfix"><span class="day1">2026-12-28</span>'
            '<h4><a href="/events/%d">東京アイドル定期公演%d</a></h4>会場: <a href="/places/1">会場</a></li>'
            % (i, i) for i in range(100))
        html = '<div class="gb_event_list clearfix"><ul>' + rows + '</ul></div>'
        calls = []

        def fake_get(url, timeout=20, encoding=None):
            calls.append(url)
            return html

        orig_get, orig_sleep = ex.http_get, ex.time.sleep
        ex.http_get = fake_get
        ex.time.sleep = lambda *_: None
        try:
            # 하루만 있는 도쿄 일별 검색을 직접 흉내낸다(collect 전체 대신 헬퍼 경유)
            tasks = [datetime.date(2026, 12, 28)]
            def _day(d):
                got = []
                page = 1
                while page <= ex.EN_DAY_TOKYO_MAX_PAGES:
                    url = ("https://www.eventernote.com/events/search?year=%d&month=%d&day=%d"
                           "&prefecture_id=%d&limit=%d&page=%d") % (
                        d.year, d.month, d.day, ex.EVENTENTERNOTE_TOKYO_PREF, ex.EN_DAY_LIMIT, page)
                    text = ex.http_get_limited(url, timeout=20)
                    rows_ = ex._eventernote_rows(text)
                    if len(rows_) < ex.EN_DAY_LIMIT:
                        break
                    page += 1
                return page
            pages = ex.map_parallel(_day, tasks, workers=1)[0]
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1].endswith("&page=2"))


if __name__ == "__main__":
    unittest.main()
