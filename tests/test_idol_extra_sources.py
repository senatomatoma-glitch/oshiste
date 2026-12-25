"""추가 자동 수집 소스(TicketDive·TIGET·회장 공식 스케줄) 파서 오프라인 검증."""
import datetime
import json
import sys
import unittest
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


if __name__ == "__main__":
    unittest.main()
