"""오시스테 라운드10 — 전 포털 가격 자동 채우기 + 30팀 절단 캐시 확장 회귀 테스트 (2026-12-29).

- TicketDive ticketTypes[].price → 이벤트 price (단일가/복수 가격대/0원 이름 보조/無料/누락)
- TIGET JSON-LD offers[].price → 이벤트 price
- 빈 price 에만 채움 — 수동 패치·기존 값은 덮어쓰지 않는다
- merge_ticketdive_refresh · build_portal_events 중복 병합: 더 긴 lineup 이 이긴다 (30 → 35)
- 상세 캐시(priceAware)의 가격을 검색 레코드 단계에서 빈 칸에만 붙인다

표준 라이브러리만 쓴다(네트워크 없음).
"""
import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_extra_sources as ex  # noqa: E402

TODAY = datetime.date(2026, 12, 29)
NOW = datetime.datetime(2026, 12, 29, 21, 0, tzinfo=ex.JST)


def _td_html(infos, detail=""):
    doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventDetail": {
        "event": {"name": "テスト公演", "detail": detail},
        "ticketInfoList": infos,
    }}}}}}
    return '<script id="__NEXT_DATA__">%s</script>' % json.dumps(doc, ensure_ascii=False)


def _tg_html(offers, desc=""):
    doc = {"@context": "http://schema.org/", "@type": "Event", "name": "テスト",
           "location": {"name": "心斎橋SUNHALL"}, "description": desc, "offers": offers}
    return ('<script type="application/ld+json">%s</script>'
            % json.dumps(doc, ensure_ascii=False))


class TicketDivePriceTests(unittest.TestCase):
    def _fetch(self, html):
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: html
        try:
            return ex.fetch_ticketdive_detail("https://ticketdive.com/event/x")
        finally:
            ex.http_get = orig

    def test_detail_extracts_min_price_from_ticket_types(self):
        html = _td_html([
            {"name": "一般販売", "receptionType": "first", "ticketTypes": [
                {"name": "前方エリアチケット", "price": 4000},
                {"name": "一般エリアチケット", "price": 2500}]},
            {"name": "先行抽選", "receptionType": "lottery", "ticketTypes": [
                {"name": "前方エリアチケット", "price": 4000}]},
        ])
        info = self._fetch(html)
        self.assertEqual(info["priceText"], "¥2,500〜")

    def test_single_price_has_no_tilde(self):
        html = _td_html([{"name": "一般販売", "ticketTypes": [{"name": "前売券", "price": 4500}]}])
        self.assertEqual(self._fetch(html)["priceText"], "¥4,500")

    def test_zero_price_falls_back_to_official_ticket_name_amount(self):
        html = _td_html([
            {"name": "予約受付", "ticketTypes": [
                {"name": "一般 ¥1,000 (予約)", "price": 0},
                {"name": "優先 ¥2,000 (予約)", "price": 0}]},
        ])
        self.assertEqual(self._fetch(html)["priceText"], "¥1,000〜")
        html2 = _td_html([{"name": "予約", "ticketTypes": [{"name": "前方1600円", "price": 0}]}])
        self.assertEqual(self._fetch(html2)["priceText"], "¥1,600")

    def test_free_only_when_name_says_free_and_blank_when_unknown(self):
        free = _td_html([{"name": "入場", "ticketTypes": [
            {"name": "入場無料(1ドリンク別)", "price": 0}]}])
        self.assertEqual(self._fetch(free)["priceText"], "無料")
        unknown = _td_html([{"name": "予約", "ticketTypes": [{"name": "通常", "price": 0}]}])
        self.assertEqual(self._fetch(unknown)["priceText"], "")

    def test_positive_price_wins_over_zero_tier(self):
        # 9時間1500円처럼 0원(현장결제) 티켓과 유료 티켓이 섞여도 양의 공식 가격만 쓴다.
        html = _td_html([{"name": "前売販売", "ticketTypes": [
            {"name": "V-VIP", "price": 10000},
            {"name": "VIP", "price": 5000},
            {"name": "優先", "price": 2000},
            {"name": "優先(女性、新規、新規紹介者限定)", "price": 0},
            {"name": "通常", "price": 0}]}])
        self.assertEqual(self._fetch(html)["priceText"], "¥2,000〜")

    def test_enrichment_fills_only_empty_price_and_keeps_manual_patch(self):
        ev_empty = {"start": "2027-01-10", "price": "",
                    "ticketLinks": [{"label": "티켓", "url": "https://ticketdive.com/event/a"}]}
        ev_manual = {"start": "2027-01-10", "price": "前売 ¥4,500 / 当日 ¥5,500 (+1D ¥700)",
                     "ticketLinks": [{"label": "티켓", "url": "https://ticketdive.com/event/b"}]}
        orig_fetch, orig_sleep = ex.fetch_ticketdive_detail, ex.time.sleep
        ex.fetch_ticketdive_detail = lambda url, timeout=20: {"priceText": "¥2,500〜"}
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td.json")
                st, text = ex.apply_ticketdive_enrichment(
                    [ev_empty, ev_manual], TODAY, NOW, cache, budget=5, days=60)
                self.assertEqual(st["price_set"], 1)
                self.assertEqual(ev_empty["price"], "¥2,500〜")
                self.assertEqual(ev_manual["price"], "前売 ¥4,500 / 当日 ¥5,500 (+1D ¥700)")
                saved = json.loads(text)["entries"]["https://ticketdive.com/event/a"]
                self.assertEqual(saved["price"], "¥2,500〜")
                self.assertTrue(saved["priceAware"])
                # 가격 키가 없는 옛 스키마 캐시는 신선해도 다시 받는다
                ev3 = {"start": "2027-01-10", "price": "",
                       "ticketLinks": [{"label": "티켓", "url": "https://ticketdive.com/event/c"}]}
                ent = dict(saved)
                ent.pop("priceAware")
                doc = json.loads(text)
                doc["entries"][ev3["ticketLinks"][0]["url"]] = ent
                Path(cache).write_text(json.dumps(doc), encoding="utf-8")
                calls = []
                ex.fetch_ticketdive_detail = lambda url, timeout=20: (
                    calls.append(url) or {"priceText": "¥2,500〜"})
                st2, _ = ex.apply_ticketdive_enrichment([ev3], TODAY, NOW, cache, budget=5, days=60)
                self.assertEqual(st2["fetched"], 1)
                self.assertEqual(ev3["price"], "¥2,500〜")
        finally:
            ex.fetch_ticketdive_detail, ex.time.sleep = orig_fetch, orig_sleep

    def test_cached_portal_price_fills_only_empty_record_price(self):
        orig_base = ex.BASE
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "data").mkdir()
            (Path(td) / "data" / "idol_ticketdive_cache.json").write_text(json.dumps({
                "schema": 1, "entries": {
                    "https://ticketdive.com/event/x": {"price": "¥3,000〜", "priceAware": True},
                    "https://ticketdive.com/event/old": {"price": "¥1,000"},
                }}), encoding="utf-8")
            ex.BASE = td
            try:
                recs = [
                    {"source": "ticketdive", "detailUrl": "https://ticketdive.com/event/x",
                     "title": "A", "price": ""},
                    {"source": "ticketdive", "detailUrl": "https://ticketdive.com/event/x",
                     "title": "B", "price": "前売 ¥4,500"},
                    {"source": "ticketdive", "detailUrl": "https://ticketdive.com/event/old",
                     "title": "C", "price": ""},
                    {"source": "eventernote", "detailUrl": "https://example.com/e/1",
                     "title": "D", "price": ""},
                ]
                filled = ex.apply_cached_portal_prices(recs)
                self.assertEqual(filled, 1)
                self.assertEqual(recs[0]["price"], "¥3,000〜")
                self.assertEqual(recs[1]["price"], "前売 ¥4,500")
                self.assertEqual(recs[2]["price"], "")   # priceAware 없는 옛 캐시는 쓰지 않는다
                self.assertEqual(recs[3]["price"], "")   # 캐시에 없는 링크는 건드리지 않는다
            finally:
                ex.BASE = orig_base


    def test_cached_price_applied_through_ticket_link_on_other_source(self):
        orig_base = ex.BASE
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "data").mkdir()
            (Path(td) / "data" / "idol_ticketdive_cache.json").write_text(json.dumps({
                "schema": 1, "entries": {
                    "https://ticketdive.com/event/linked": {"price": "¥1,500", "priceAware": True},
                    "https://t-dv.com/short": {"price": "¥2,000", "priceAware": True},
                }}), encoding="utf-8")
            ex.BASE = td
            try:
                recs = [
                    {"source": "idolgenba", "detailUrl": "https://idolgenba.com/events/x",
                     "title": "A", "price": "", "ticketLinks": [
                         {"label": "チケット", "url": "https://ticketdive.com/event/linked"}]},
                    {"source": "idolgenba", "detailUrl": "https://idolgenba.com/events/y",
                     "title": "B", "price": "", "ticketLinks": [
                         {"label": "チケット", "url": "https://t-dv.com/short?x=1"}]},
                ]
                filled = ex.apply_cached_portal_prices(recs)
                self.assertEqual(filled, 2)
                self.assertEqual(recs[0]["price"], "¥1,500")
                self.assertEqual(recs[1]["price"], "¥2,000")
            finally:
                ex.BASE = orig_base


class TigetPriceTests(unittest.TestCase):
    def test_detail_price_from_offers(self):
        html = _tg_html([{"price": "4720"}, {"price": "2720"}, {"price": "2220"}])
        self.assertEqual(ex.parse_tiget_detail(html)["priceText"], "¥2,220〜")
        single = _tg_html([{"price": "3000"}])
        self.assertEqual(ex.parse_tiget_detail(single)["priceText"], "¥3,000")
        only_zero = _tg_html([{"price": "0"}, {"price": "0"}])
        self.assertEqual(ex.parse_tiget_detail(only_zero)["priceText"], "")

    def test_enrichment_fills_only_empty_price(self):
        html = _tg_html([{"price": "4720", "validFrom": "2026-12-01T10:00:00+09:00"},
                         {"price": "2220"}])
        ev_empty = {"start": "2027-01-10", "price": "",
                    "detailUrl": "https://tiget.net/events/548386"}
        ev_manual = {"start": "2027-01-10", "price": "前売 ¥4,500 / 当日 ¥5,500 (+1D ¥700)",
                     "detailUrl": "https://tiget.net/events/548387"}
        orig_get, orig_sleep = ex.http_get, ex.time.sleep
        ex.http_get = lambda url, timeout=20, encoding=None: html
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "tg.json")
                st, text = ex.apply_tiget_enrichment(
                    [ev_empty, ev_manual], TODAY, NOW, cache, budget=5, days=60)
                self.assertEqual(st["price_set"], 1)
                self.assertEqual(ev_empty["price"], "¥2,220〜")
                self.assertEqual(ev_manual["price"], "前売 ¥4,500 / 当日 ¥5,500 (+1D ¥700)")
                saved = json.loads(text)["entries"]["https://tiget.net/events/548386"]
                self.assertEqual(saved["price"], "¥2,220〜")
                self.assertTrue(saved["priceAware"])
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep


class LineupExpansionTests(unittest.TestCase):
    def _lu(self, n, prefix="チーム"):
        return ["%s%d" % (prefix, i) for i in range(n)]

    def test_merge_ticketdive_refresh_expands_30_to_longer(self):
        cached = [{"id": "portal-tick-a", "start": "2027-01-03", "end": "2027-01-03",
                   "artist": "大型フェス", "venue": "心斎橋JANUS", "lineup": self._lu(30),
                   "price": "", "time": "START 10:00", "search": ""}]
        fresh = [dict(cached[0], lineup=self._lu(35), price="¥3,000〜")]
        merged, st = idol.merge_ticketdive_refresh(cached, fresh)
        self.assertEqual(len(merged[0]["lineup"]), 35)
        self.assertEqual(st["td_expanded"], 1)
        self.assertEqual(merged[0]["price"], "¥3,000〜")     # 빈 price 는 채운다

    def test_merge_does_not_shorten_longer_lineup_or_override_price(self):
        cached = [{"id": "portal-tick-b", "start": "2027-01-31", "end": "2027-01-31",
                   "artist": "ASTROFES", "venue": "心斎橋JANUS", "lineup": self._lu(55),
                   "price": "前売 ¥4,500 / 当日 ¥5,500 (+1D ¥700)", "time": "START 10:00",
                   "search": ""}]
        fresh = [dict(cached[0], lineup=self._lu(30), price="¥1,000")]
        merged, st = idol.merge_ticketdive_refresh(cached, fresh)
        self.assertEqual(len(merged[0]["lineup"]), 55)
        self.assertEqual(st["td_expanded"], 0)
        self.assertEqual(merged[0]["price"], "前売 ¥4,500 / 当日 ¥5,500 (+1D ¥700)")

    def test_build_portal_events_duplicate_merge_keeps_longer_lineup_and_price(self):
        base = {"date": "2027-01-03", "title": "大型フェス", "venue": "心斎橋JANUS"}
        records = [
            dict(base, source="idolgenba", detailUrl="https://idolgenba.com/events/x",
                 lineup=self._lu(5)),
            dict(base, source="ticketdive", detailUrl="https://ticketdive.com/event/x",
                 lineup=self._lu(35, "出演"), price="¥3,000〜"),
        ]
        events, _ = idol.build_portal_events(records, TODAY, horizon_days=60, long_horizon_days=60)
        self.assertEqual(len(events), 1)
        self.assertEqual(len(events[0]["lineup"]), 35)
        self.assertEqual(events[0]["lineup"][-1], "出演34")
        self.assertEqual(events[0]["price"], "¥3,000〜")


if __name__ == "__main__":
    unittest.main()
