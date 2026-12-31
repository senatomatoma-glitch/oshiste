"""🎫 카드 티켓 판매 일정(ticketSales)·당일권(워크인) 표시 — 오프라인 회귀 테스트.

- ticketSales 파싱: TicketDive(先行抽選+一般販売 같은 다중 회차), TIGET(JSON-LD offers), LivePocket(受付・チケット情報)
- walkIn 판정: 명확한 근거 문구가 있을 때만 ok/ng, 언급이 없으면 반드시 unknown (추정 금지)
- 카드 1줄 요약 + 「상세 · 팁」 판매 일정 블록 렌더, KO/JA 쌍의 언어 순도
- 종료 이벤트 제외(drop_ended_events)와 충돌 없음
"""
import datetime
import json
import os
import re
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML (테스트 헬퍼)
    from _oshiste_page import full_idol_stay_html as _full_page
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html as _full_page
import idol_extra_sources as ex  # noqa: E402

TODAY = datetime.date(2026, 12, 26)
NOW = datetime.datetime(2026, 12, 26, 23, 56, tzinfo=idol.JST)
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

SALES_DCANDY = [
    {"labelJa": "先行抽選", "labelKo": "선행 추첨", "kind": "lottery",
     "start": "2026-12-26T22:00+09:00", "end": "2026-12-28T17:59+09:00", "status": ""},
    {"labelJa": "一般販売", "labelKo": "일반 판매", "kind": "first",
     "start": "2026-12-28T19:00+09:00", "end": "2027-01-14T18:00+09:00", "status": ""},
]

EV = {
    "id": "ev-1", "cat": "kpop", "catLabel": "K-POP", "region": "osaka", "regionLabel": "난바",
    "nook": True, "artist": "ARTIST", "tour": "TOUR", "venue": "VENUE",
    "start": "2027-01-03", "end": "2027-01-03", "dateLabel": "2027.1.3(일)",
    "time": "18:00", "ticketNote": "note", "tipTitle": "", "tip": "", "overlapNote": None,
    "stay": {"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1, "adults": 2},
    "searchQuery": "Namba Osaka Japan",
    "search": "artist tour venue 난바 osaka 2027-01-03 k-pop",
}
AV = {"id": "ev-1", "status": "na", "stay": {"checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1},
      "nearbySearchUrl": "https://www.airbnb.co.kr/s/Namba/homes"}


def _td_html(detail_text="", infos=None):
    default_infos = [
        {"name": "先行抽選", "receptionType": "lottery", "status": "applied",
         "startApply": "2026-12-26T13:00:00.000Z", "endApply": "2026-12-28T08:59:00.000Z",
         "ticketTypes": [{"name": "優先Sチケット", "detail": "整理番号順入場、1ドリンク別"}]},
        {"name": "一般販売", "receptionType": "first", "status": "coming",
         "startApply": "2026-12-28T10:00:00.000Z", "endApply": "2027-01-14T09:00:00.000Z",
         "ticketTypes": [{"name": "一般Aチケット", "detail": "整理番号順入場、1ドリンク別"}]},
    ]
    event_detail = {
        "event": {"name": "デスキャンディpresents『その飴を舐めたら死ぬ。』", "detail": detail_text},
        "stages": [{"stageName": "心斎橋FANJtwice",
                    "openVenue": "2027-01-14T08:40:00.000Z",
                    "startStage": "2027-01-14T09:00:00.000Z",
                    "venue": {"name": "アメリカ村 FANJ twice"}}],
        "ticketInfoList": infos if infos is not None else default_infos,
    }
    doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventDetail": event_detail}}}}}
    return '<script id="__NEXT_DATA__">%s</script>' % json.dumps(doc, ensure_ascii=False)


class WalkInVerdictTests(unittest.TestCase):
    """당일권(워크인) — 명확한 근거가 없으면 절대 가능/불가를 단정하지 않는다."""

    def test_clear_ok_evidence(self):
        cases = [
            ("③ 当日券 各+1000円", "当日券 +¥1000"),
            ("当日券あり +500円", "当日券 +¥500"),
            ("前売 ¥3,000 / 当日 ¥3,500", "当日券 ¥3,500"),
            ("※各1D別 ※当日各＋500円", "当日券 +¥500"),
            ("優先チケット/一般チケット ¥5,000/¥2,000 当日券 前方・一般チケット＋1,000円", "当日券あり"),
            ("前売/当日 ¥3,000(+1ドリンク）", "当日券 ¥3,000"),
            ("※開場時は整理番号(前売→当日)順で入場", "前売→当日"),
            ("ADV/DOOR ¥3,500/¥4,000(+1D)", "ADV/DOOR"),
            ("当日券は残席がある場合のみ販売", "当日券あり"),
        ]
        for text, want_note in cases:
            st, ja, ko = ex.walkin_from_text(text)
            self.assertEqual(st, "ok", (text, ja))
            self.assertEqual(ja, want_note, text)
            self.assertFalse(JA.search(ko), ko)          # KO 근거에 일본어가 남지 않는다
            self.assertFalse(HANGUL.search(ja), ja)

    def test_clear_ng_evidence(self):
        cases = [
            ("当日券なし", "当日券なし"),
            ("当日券の販売はありません", "当日券なし"),
            ("当日券はございません。", "当日券なし"),
            ("当日券：なし", "当日券なし"),
            ("前売りのみ販売", "前売のみ"),
            ("【SOLD OUT】", "SOLD OUT"),
            ("チケット完売しました", "完売"),
        ]
        for text, want_note in cases:
            st, ja, ko = ex.walkin_from_text(text)
            self.assertEqual(st, "ng", (text, ja))
            self.assertEqual(ja, want_note, text)
            self.assertFalse(JA.search(ko), ko)

    def test_no_mention_is_unknown_never_guessed(self):
        for text in ("整理番号順入場、1ドリンク別、6歳以上チケット必要",
                     "ご来場ありがとうございました",
                     "当日はご購入のチケットの番号順にお呼び致します",
                     "昼12:00～当日08:00まで",          # 시각일 뿐 당일권 얘기가 아니다
                     "※購入済みの方は当日+1Dのみお支払いください",   # 1D = ドリンク
                     "当日会場払い時のチケット料金お支払い方法",        # 예약 티켓의 당일 결제
                     "1パック1,000円・完全予約制で、ご来場者お一人につき1パックまでです。",  # 물판 예약
                     "集客70人SOLD OUT目指します!!",   # 목표일 뿐 매진이 아니다
                     "一部商品が完売となる場合がございます。",
                     "売切間近 ¥5,000",
                     "前売券が完売した場合、当日券の販売はございません。",  # 조건부 부재
                     ""):
            st, ja, ko = ex.walkin_from_text(text)
            self.assertEqual((st, ja, ko), ("unknown", "", ""), text)

    def test_no_text_is_unknown(self):
        self.assertEqual(ex.walkin_from_text(None, ""), ("unknown", "", ""))


class TicketDiveSalesTests(unittest.TestCase):
    def test_multi_round_dcandy13_like(self):
        html = _td_html()
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: html
        try:
            info = ex.fetch_ticketdive_detail("https://ticketdive.com/event/dcandy13")
        finally:
            ex.http_get = orig
        sales = info["ticketSales"]
        self.assertEqual(len(sales), 2)
        self.assertEqual((sales[0]["labelJa"], sales[0]["labelKo"], sales[0]["kind"]),
                         ("先行抽選", "선행 추첨", "lottery"))
        self.assertEqual((sales[0]["start"], sales[0]["end"]),
                         ("2026-12-26T22:00+09:00", "2026-12-28T17:59+09:00"))
        self.assertEqual((sales[1]["labelJa"], sales[1]["labelKo"], sales[1]["kind"]),
                         ("一般販売", "일반 판매", "first"))
        self.assertEqual((sales[1]["start"], sales[1]["end"]),
                         ("2026-12-28T19:00+09:00", "2027-01-14T18:00+09:00"))
        # 기존 saleStart(일반 선착 시작일 — validFrom 용) 의미는 유지
        self.assertEqual(info["saleStart"], "2026-12-28")
        self.assertEqual(info["saleEnd"], "2027-01-14T18:00+09:00")
        # 당일권 언급이 없는 공식 설명 → 단정하지 않는다
        self.assertEqual((info["walkIn"], info["walkInNoteJa"], info["walkInNoteKo"]), ("unknown", "", ""))

    def test_status_follows_now(self):
        before = ex.finalize_ticket_sales(SALES_DCANDY, NOW)
        self.assertEqual([s["status"] for s in before], ["open", "upcoming"])
        during = ex.finalize_ticket_sales(SALES_DCANDY, datetime.datetime(2027, 1, 2, 12, 0, tzinfo=idol.JST))
        self.assertEqual([s["status"] for s in during], ["closed", "open"])
        after = ex.finalize_ticket_sales(SALES_DCANDY, datetime.datetime(2027, 1, 15, 0, 1, tzinfo=idol.JST))
        self.assertEqual([s["status"] for s in after], ["closed", "closed"])
        self.assertEqual(ex.ticket_sale_status("", "", NOW), "")

    def test_walkin_from_ticket_detail_text(self):
        html = _td_html(detail_text="・入場順: 優先→一般→当日\n③ 当日券 各+1000円（別途1ドリンク）")
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: html
        try:
            info = ex.fetch_ticketdive_detail("https://ticketdive.com/event/x")
        finally:
            ex.http_get = orig
        self.assertEqual(info["walkIn"], "ok")
        self.assertEqual(info["walkInNoteJa"], "当日券 +¥1000")
        self.assertEqual(info["walkInNoteKo"], "당일권 +¥1000")

    def test_apply_enrichment_caches_and_reuses(self):
        ev = {"id": "portal-tick-x", "start": "2027-01-14", "end": "2027-01-14",
              "ticketUrl": "https://ticketdive.com/event/dcandy13"}
        calls = []
        orig_fetch, orig_sleep = ex.fetch_ticketdive_detail, ex.time.sleep
        ex.fetch_ticketdive_detail = lambda url, timeout=20: (
            calls.append(url) or {"saleStart": "2026-12-28", "saleEnd": "2027-01-14T18:00+09:00",
                                  "ticketSales": SALES_DCANDY, "walkIn": "ok",
                                  "walkInNoteJa": "当日券 +¥500", "walkInNoteKo": "당일권 +¥500"})
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td.json")
                st, text = ex.apply_ticketdive_enrichment([ev], TODAY, NOW, cache, budget=5, days=60)
                self.assertEqual((st["fetched"], st["failed"], st["sales"], st["walkin_ok"]), (1, 0, 1, 1))
                self.assertEqual(ev["ticketSaleStart"], "2026-12-28")
                self.assertEqual([s["labelJa"] for s in ev["ticketSales"]], ["先行抽選", "一般販売"])
                self.assertEqual((ev["walkIn"], ev["walkInNoteJa"], ev["walkInNoteKo"]),
                                 ("ok", "当日券 +¥500", "당일권 +¥500"))
                Path(cache).write_text(text, encoding="utf-8")
                # 두 번째 실행: 같은 TTL 안이면 캐시 재사용(요청 없음)
                ev2 = dict(ev)
                for k in ("ticketSales", "walkIn", "walkInNoteJa", "walkInNoteKo", "ticketSaleStart"):
                    ev2.pop(k, None)
                st2, _ = ex.apply_ticketdive_enrichment([ev2], TODAY, NOW, cache, budget=5, days=60)
                self.assertEqual((st2["fetched"], st2["cached"], st2["enriched"]), (0, 1, 1))
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(ev2["ticketSales"]), 2)
                # 옛 스키마 캐시(ticketSales 키 없음)는 신선해도 다시 받는다
                doc = json.loads(Path(cache).read_text(encoding="utf-8"))
                doc["entries"][ev["ticketUrl"]] = {"fetchedAt": NOW.isoformat(timespec="seconds"),
                                                   "saleStart": "2026-12-28"}
                Path(cache).write_text(json.dumps(doc), encoding="utf-8")
                st3, _ = ex.apply_ticketdive_enrichment([dict(ev)], TODAY, NOW, cache, budget=5, days=60)
                self.assertEqual(st3["fetched"], 1)
        finally:
            ex.fetch_ticketdive_detail, ex.time.sleep = orig_fetch, orig_sleep

    def test_old_urls_are_rejected(self):
        # 깨진·잘린 TicketDive URL 을 요청하지 않는다 (2026-12-27 실패 5건)
        for bad in ("https://ticketdive.com/event/", "https://ticketdive.com/event/2026than…",
                    "https://tiramis-official.com/x, https://ticketdive.com/event/abc"):
            ev = {"ticketLinks": [{"label": "티켓", "url": bad}]}
            self.assertEqual(ex._ticketdive_url(ev), "", bad)
        self.assertEqual(ex._ticketdive_url({"ticketUrl": "https://t-dv.com/kanonricca261226?x=1"}),
                         "https://t-dv.com/kanonricca261226")


class TicketDiveStageFilterTests(unittest.TestCase):
    """🎭 투어 한 장에 섞인 다른 도시 회차 티켓 — 이 공연 날짜의 stage 판매만 남긴다.

    2027-01-09 アルルカン (東名阪 3도시), 2027-01-10 カイジューバイミー (전국 7도시),
    2027-01-11 GOD PHAGE (関東名阪 6도시) 처럼 TicketDive 상세 한 장에 여러 회차가 실려
    saleEnd 가 마지막 도시(2/4·6/12·5/26)로 튀던 문제.
    """

    STAGES = [
        {"id": "st-osaka", "stageName": "大阪公演", "openVenue": "2027-01-09T07:00:00.000Z",
         "startStage": "2027-01-09T08:00:00.000Z", "venue": {"name": "梅田 BananaHall"}},
        {"id": "st-nagoya", "stageName": "名古屋公演", "openVenue": "2027-01-31T07:00:00.000Z",
         "startStage": "2027-01-31T08:00:00.000Z", "venue": {"name": "名古屋 Electric Lady Land"}},
        {"id": "st-tokyo", "stageName": "東京公演", "openVenue": "2027-02-05T09:00:00.000Z",
         "startStage": "2027-02-05T10:00:00.000Z", "venue": {"name": "Spotify O-EAST"}},
    ]

    def _infos(self):
        return [
            {"name": "前売", "receptionType": "first", "status": "closed",
             "startApply": "2026-11-28T01:00:00.000Z", "endApply": "2027-01-08T14:59:59.000Z",
             "ticketTypes": [{"name": "前売", "stageIds": ["st-osaka"], "price": 0}]},
            {"name": "前売", "receptionType": "first", "status": "closed",
             "startApply": "2026-11-28T01:00:00.000Z", "endApply": "2027-01-30T14:59:59.000Z",
             "ticketTypes": [{"name": "前売", "stageIds": ["st-nagoya"], "price": 0}]},
            {"name": "前売", "receptionType": "first", "status": "applied",
             "startApply": "2026-11-28T01:00:00.000Z", "endApply": "2027-02-04T14:59:59.000Z",
             "ticketTypes": [{"name": "前売", "stageIds": ["st-tokyo"], "price": 0}]},
        ]

    def _html(self):
        doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventDetail": {
            "event": {"name": "東名阪ツアー", "detail": ""},
            "stages": self.STAGES, "ticketInfoList": self._infos()}}}}}}
        return '<script id="__NEXT_DATA__">%s</script>' % json.dumps(doc)

    def _fetch(self):
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: self._html()
        try:
            return ex.fetch_ticketdive_detail("https://ticketdive.com/event/tour")
        finally:
            ex.http_get = orig

    def test_fetch_keeps_all_sales_with_stage_ids_and_stage_dates(self):
        info = self._fetch()
        self.assertEqual(len(info["ticketSales"]), 3)
        self.assertEqual([s["stageIds"] for s in info["ticketSales"]], [["st-osaka"], ["st-nagoya"], ["st-tokyo"]])
        self.assertEqual([st["date"] for st in info["stages"]], ["2027-01-09", "2027-01-31", "2027-02-05"])
        self.assertEqual(info["stages"][0]["venue"], "梅田 BananaHall")
        self.assertEqual(info["saleEnd"], "2027-02-04T23:59+09:00")

    def test_apply_keeps_only_same_day_stage_sales(self):
        info = self._fetch()
        orig_fetch, orig_sleep = ex.fetch_ticketdive_detail, ex.time.sleep
        ex.fetch_ticketdive_detail = lambda url, timeout=20: info
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td.json")
                osaka = {"id": "ev-osaka", "start": "2027-01-09", "end": "2027-01-09",
                         "ticketUrl": "https://ticketdive.com/event/tour"}
                tokyo = {"id": "ev-tokyo", "start": "2027-02-05", "end": "2027-02-05",
                         "ticketUrl": "https://ticketdive.com/event/tour"}
                st, text = ex.apply_ticketdive_enrichment([osaka, tokyo], TODAY, NOW, cache, budget=5, days=90)
                self.assertEqual((st["fetched"], st["failed"]), (1, 0))
                # 오사카 1/9 이벤트 — 오사카 회차 1개만(마감 1/8), saleEnd 도 오사카 기준
                self.assertEqual(len(osaka["ticketSales"]), 1)
                self.assertEqual(osaka["ticketSales"][0]["end"], "2027-01-08T23:59+09:00")
                self.assertEqual(osaka["saleEnd"], "2027-01-08T23:59+09:00")
                self.assertEqual(osaka["ticketSaleStart"], "2026-11-28")
                # 공개 ticketSales 에 내부 키(stageIds·receptionType)가 새지 않는다
                self.assertEqual(set(osaka["ticketSales"][0]),
                                 {"labelJa", "labelKo", "kind", "start", "end", "status"})
                # 같은 캐시·같은 페이지라도 도쿄 이벤트는 도쿄 회차만
                self.assertEqual(len(tokyo["ticketSales"]), 1)
                self.assertEqual(tokyo["ticketSales"][0]["end"], "2027-02-04T23:59+09:00")
                self.assertEqual(tokyo["saleEnd"], "2027-02-04T23:59+09:00")
                # 캐시에는 회차 정보가 남는다(stageAware)
                doc = json.loads(text)
                ent = doc["entries"]["https://ticketdive.com/event/tour"]
                self.assertTrue(ent.get("stageAware"))
                self.assertEqual(len(ent["stages"]), 3)
                # 날짜가 어떤 stage 와도 안 겹치면 필터하지 않고 원본을 둔다(빈 값 방지)
                weird = {"id": "ev-x", "start": "2027-03-01", "end": "2027-03-01",
                         "ticketUrl": "https://ticketdive.com/event/tour"}
                Path(cache).write_text(text, encoding="utf-8")
                st2, _ = ex.apply_ticketdive_enrichment([weird], TODAY, NOW, cache, budget=5, days=90)
                self.assertEqual(st2["cached"], 1)
                self.assertEqual(len(weird["ticketSales"]), 3)
        finally:
            ex.fetch_ticketdive_detail, ex.time.sleep = orig_fetch, orig_sleep

    def test_legacy_cache_without_stage_aware_is_refetched(self):
        ev = {"id": "ev-legacy", "start": "2027-01-09", "end": "2027-01-09",
              "ticketUrl": "https://ticketdive.com/event/tour"}
        calls = []
        fetched = self._fetch()
        orig_fetch, orig_sleep = ex.fetch_ticketdive_detail, ex.time.sleep

        def _fake(url, timeout=20):
            calls.append(url)
            return fetched

        ex.fetch_ticketdive_detail = _fake
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td.json")
                legacy = {"schema": 1, "entries": {"https://ticketdive.com/event/tour": {
                    "fetchedAt": NOW.isoformat(timespec="seconds"), "saleStart": "2026-11-28",
                    "saleEnd": "2027-02-04T23:59+09:00",
                    "ticketSales": [{"labelJa": "前売", "labelKo": "사전", "kind": "first",
                                     "start": "2026-11-28T10:00+09:00", "end": "2027-02-04T23:59+09:00", "status": ""}],
                    "walkIn": "ok", "goodsPrices": []}}}
                Path(cache).write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
                st, _ = ex.apply_ticketdive_enrichment([ev], TODAY, NOW, cache, budget=5, days=90)
                # 회차 정보 없는 옛 캐시는 TTL 안이어도 한 번 다시 읽는다
                self.assertEqual(st["fetched"], 1)
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(ev["ticketSales"]), 1)
                self.assertEqual(ev["saleEnd"], "2027-01-08T23:59+09:00")
        finally:
            ex.fetch_ticketdive_detail, ex.time.sleep = orig_fetch, orig_sleep


class TigetLivePocketSalesTests(unittest.TestCase):
    def _tiget(self, desc, offers=None):
        ld = {"@type": "Event", "name": "テスト公演", "startDate": "2026-12-26T18:00:00+09:00",
              "location": {"name": "サイエンス"},
              "description": desc,
              "offers": offers if offers is not None else
              [{"@type": "Offer", "price": "3500", "availability": "http://schema.org/InStock",
                "validFrom": "2026-12-11T07:26:35+09:00"}]}
        html = ('<script type="application/ld+json">%s</script>'
                ' 13:00開場 / 13:30開演' % json.dumps(ld, ensure_ascii=False))
        return ex.parse_tiget_detail(html)

    def test_tiget_offer_and_description(self):
        info = self._tiget("OPEN 13:00\n●予約(A) 前売券：3,500 円 当日券：3,500 円 (別途ドリンク代¥700)")
        self.assertEqual(len(info["ticketSales"]), 1)
        self.assertEqual(info["ticketSales"][0]["start"], "2026-12-11T07:26+09:00")
        self.assertEqual(info["ticketSales"][0]["end"], "")
        self.assertEqual(info["ticketSaleStart"], "2026-12-11")
        self.assertEqual((info["walkIn"], info["walkInNoteJa"]), ("ok", "当日券 ¥3,500"))

    def test_tiget_unknown_and_ng(self):
        self.assertEqual(self._tiget("OPEN 18:00 / START 18:30 全席自由")["walkIn"], "unknown")
        ng = self._tiget("当日券の販売はありません")
        self.assertEqual((ng["walkIn"], ng["walkInNoteJa"], ng["walkInNoteKo"]),
                         ("ng", "当日券なし", "당일권 없음"))
        sold = self._tiget("OPEN 18:00", offers=[{"availability": "http://schema.org/SoldOut",
                                                  "validFrom": "2026-12-01T10:00:00+09:00"}])
        self.assertEqual((sold["walkIn"], sold["walkInNoteJa"]), ("ng", "完売"))

    LP_HTML = (
        '<!-- ### 詳細情報 start ### --><section id="detail"><p>%s</p></section><!-- ### 詳細情報 end ### -->'
        '<!-- ### 受付・チケット情報 start ### --><section id="ticket"><ul class="event-detail-ticket">'
        '<li class="event-detail-ticket__item js-toggle ">'
        '<div class="event-detail-ticket-head__status"><span class="tag-normal-secondary">販売終了</span></div>'
        '<h3 class="event-detail-ticket-head__title"><span class="label-order">先着</span>先着販売受付</h3>'
        '<dl class="event-detail-ticket-head__list"><dt class="event-detail-ticket-head__list-title">販売受付期間</dt>'
        '<dd class="event-detail-ticket-head__list-data">'
        '2026年10月28日(水) 20:00<br class="only-sp" />〜2026年12月26日(土) 18:00</dd></dl></li>'
        '</ul></section><!-- ### 受付・チケット情報 end ### -->'
        '<script type="application/ld+json">%s</script>'
    )

    def _lp(self, desc):
        ld = {"@type": "Event", "name": "テスト", "startDate": "2026-12-26T00:00",
              "location": {"name": "アメリカ村BEYOND"}, "offers": [{"price": 3500}]}
        return ex.parse_livepocket_detail(self.LP_HTML % (desc, json.dumps(ld, ensure_ascii=False)))

    def test_livepocket_period_block(self):
        info = self._lp("OPEN 17:00 / START 18:00 全席自由")
        sales = info["ticketSales"]
        self.assertEqual(len(sales), 1)
        self.assertEqual((sales[0]["labelJa"], sales[0]["labelKo"], sales[0]["kind"]),
                         ("先着販売受付", "선착 판매 접수", "first"))
        self.assertEqual((sales[0]["start"], sales[0]["end"]),
                         ("2026-10-28T20:00+09:00", "2026-12-26T18:00+09:00"))
        self.assertEqual(info["walkIn"], "unknown")   # 언급 없음 → 단정 금지

    def test_livepocket_walkin_from_detail_section(self):
        ok = self._lp("OPEN 17:00 入場順：優先→一般→当日券 チケットは当日券あり")
        self.assertEqual(ok["walkIn"], "ok")
        ng = self._lp("当日券なし。事前予約のみ")
        self.assertEqual((ng["walkIn"], ng["walkInNoteJa"]), ("ng", "当日券なし"))


class PlannerDocTicketSalesTests(unittest.TestCase):
    def test_planner_fields_and_defaults(self):
        with_sales = dict(EV, id="with-sales", cat="chika", region="osaka", regionLabel="아메무라",
                          start="2027-01-14", end="2027-01-14", artist="デスキャンディpresents『その飴を舐めたら死ぬ。』",
                          tour="", ticketSales=SALES_DCANDY, walkIn="unknown",
                          ticketSaleStart="2026-12-28")
        with_ok = dict(EV, id="with-ok", artist="TeamOK", walkIn="ok",
                       walkInNoteJa="当日券 +¥500", walkInNoteKo="당일권 +¥500",
                       ticketSales=SALES_DCANDY[:1])
        bare = dict(EV, id="bare", artist="Bare")
        doc = idol.build_planner_doc([with_sales, with_ok, bare], NOW)
        by = {e["id"]: e for e in doc["events"]}
        a = by["with-sales"]
        self.assertEqual([s["status"] for s in a["ticketSales"]], ["open", "upcoming"])
        self.assertEqual(a["saleStart"], "2026-12-26T22:00+09:00")
        self.assertEqual(a["saleEnd"], "2027-01-14T18:00+09:00")
        self.assertEqual(a["validFrom"], "2026-12-28")   # 기존 필드 유지(상위 호환)
        self.assertEqual(a["walkIn"], "unknown")
        self.assertNotIn("walkInNoteJa", a)
        b = by["with-ok"]
        self.assertEqual((b["walkIn"], b["walkInNoteJa"], b["walkInNoteKo"]),
                         ("ok", "当日券 +¥500", "당일권 +¥500"))
        c = by["bare"]
        self.assertEqual(c["walkIn"], "unknown")
        self.assertNotIn("ticketSales", c)
        self.assertNotIn("saleStart", c)
        # KO 라벨·JA 근거의 언어 순도
        for s in a["ticketSales"]:
            self.assertFalse(JA.search(s["labelKo"]), s)
            self.assertFalse(HANGUL.search(s["labelJa"]), s)
        self.assertFalse(HANGUL.search(b["walkInNoteJa"]))
        self.assertFalse(JA.search(b["walkInNoteKo"]))
        self.assertEqual(idol.public_safety_violations(json.dumps(doc, ensure_ascii=False)), [])

    def test_drop_ended_events_keeps_sales_fields_on_live_events(self):
        ended = dict(EV, id="ended", start="2026-12-25", end="2026-12-25",
                     stay={"mode": "fixed", "checkin": "2026-12-25", "checkout": "2026-12-26",
                           "nights": 1, "adults": 2},
                     ticketSales=SALES_DCANDY, walkIn="ok", walkInNoteJa="当日券 +¥500")
        live = dict(EV, id="live", start="2026-12-26", end="2026-12-26",
                    stay={"mode": "fixed", "checkin": "2026-12-26", "checkout": "2026-12-27",
                          "nights": 1, "adults": 2},
                    ticketSales=SALES_DCANDY, walkIn="ok", walkInNoteJa="当日券 +¥500")
        kept, dropped = idol.drop_ended_events([ended, live], TODAY)
        self.assertEqual(dropped, 1)
        self.assertEqual([e["id"] for e in kept], ["live"])
        self.assertEqual(len(kept[0]["ticketSales"]), 2)
        self.assertEqual(kept[0]["walkIn"], "ok")


class TicketDiveReceptionClosedTests(unittest.TestCase):
    """🚫 TicketDive 공식 접수 상태 closed(受付終了) — 마감 시각(endApply) 전이라도 status=closed.

    예: アルルカン 東名阪FREE LIVE「NEW DAWN」大阪公演(2027-01-09) — endApply 는 1/8 23:59 이지만
    ticketInfoList.status 가 "closed" 라 실제로는 受付終了. 東京公演(status=applied)은 시각대로.
    """

    STAGES = [
        {"id": "st-osaka", "stageName": "大阪公演", "openVenue": "2027-01-09T07:00:00.000Z",
         "startStage": "2027-01-09T08:00:00.000Z", "venue": {"name": "梅田 BananaHall"}},
        {"id": "st-tokyo", "stageName": "東京公演", "openVenue": "2027-02-05T09:00:00.000Z",
         "startStage": "2027-02-05T10:00:00.000Z", "venue": {"name": "Spotify O-EAST"}},
    ]

    def _infos(self):
        return [
            {"name": "前売", "receptionType": "first", "status": "closed",
             "startApply": "2026-11-28T01:00:00.000Z", "endApply": "2027-01-08T14:59:59.000Z",
             "ticketTypes": [{"name": "前売", "stageIds": ["st-osaka"], "price": 0}]},
            {"name": "前売", "receptionType": "first", "status": "applied",
             "startApply": "2026-11-28T01:00:00.000Z", "endApply": "2027-02-04T14:59:59.000Z",
             "ticketTypes": [{"name": "前売", "stageIds": ["st-tokyo"], "price": 0}]},
        ]

    def _fetch(self):
        doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventDetail": {
            "event": {"name": "東名阪ツアー", "detail": ""},
            "stages": self.STAGES, "ticketInfoList": self._infos()}}}}}}
        html = '<script id="__NEXT_DATA__">%s</script>' % json.dumps(doc)
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: html
        try:
            return ex.fetch_ticketdive_detail("https://ticketdive.com/event/tour")
        finally:
            ex.http_get = orig

    def test_fetch_keeps_reception_status_but_public_hides_it(self):
        info = self._fetch()
        self.assertEqual([s["receptionStatus"] for s in info["ticketSales"]], ["closed", "applied"])
        pub = [ex._td_public_sale(s) for s in info["ticketSales"]]
        # 공식 closed 만 공개 status 에 바로 실린다 — applied 는 시각 계산에 맡긴다(빈 값).
        self.assertEqual([p["status"] for p in pub], ["closed", ""])
        for p in pub:
            self.assertEqual(set(p), {"labelJa", "labelKo", "kind", "start", "end", "status"})
            self.assertNotIn("receptionStatus", p)

    def test_finalize_keeps_official_closed_before_sale_end(self):
        # 2026-12-27 시점: 마감 시각(1/8) 전이지만 공식 receptionStatus=closed → closed
        sales = ex.finalize_ticket_sales([
            {"labelJa": "前売", "labelKo": "사전", "kind": "first",
             "start": "2026-11-28T10:00+09:00", "end": "2027-01-08T23:59+09:00",
             "status": "", "receptionStatus": "closed"},
            {"labelJa": "前売", "labelKo": "사전", "kind": "first",
             "start": "2026-11-28T10:00+09:00", "end": "2027-02-04T23:59+09:00",
             "status": "", "receptionStatus": "applied"},
        ], NOW)
        self.assertEqual([s["status"] for s in sales], ["closed", "open"])
        # 공개 형식(receptionStatus 없이 status="closed")으로 넘어와도 시각 계산이 덮지 않는다
        pub = [{"labelJa": "前売", "labelKo": "사전", "kind": "first",
                "start": "2026-11-28T10:00+09:00", "end": "2027-01-08T23:59+09:00", "status": "closed"}]
        self.assertEqual([s["status"] for s in ex.finalize_ticket_sales(pub, NOW)], ["closed"])
        # upcoming 이어야 할 회차가 official closed 로 바뀌지는 않는다
        self.assertEqual([s["status"] for s in ex.finalize_ticket_sales(
            [{"start": "2027-01-05T10:00+09:00", "end": "2027-01-20T23:59+09:00",
              "status": "", "receptionStatus": "coming"}], NOW)], ["upcoming"])

    def test_apply_marks_closed_before_end_and_renders_closed_badge(self):
        info = self._fetch()
        orig_fetch, orig_sleep = ex.fetch_ticketdive_detail, ex.time.sleep
        ex.fetch_ticketdive_detail = lambda url, timeout=20: info
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td.json")
                osaka = {"id": "ev-osaka", "cat": "chika", "region": "osaka", "regionLabel": "오사카",
                         "start": "2027-01-09", "end": "2027-01-09", "dateLabel": "2027.1.9(토)",
                         "venue": "梅田 BananaHall", "time": "OPEN 16:00 / START 17:00",
                         "stay": {"mode": "fixed", "checkin": "2027-01-09", "checkout": "2027-01-10",
                                  "nights": 1, "adults": 2},
                         "ticketUrl": "https://ticketdive.com/event/tour"}
                tokyo = dict(osaka, id="ev-tokyo", start="2027-02-05", end="2027-02-05",
                             dateLabel="2027.2.5(금)")
                _, text = ex.apply_ticketdive_enrichment([osaka, tokyo], TODAY, NOW, cache, budget=5, days=90)
                Path(cache).write_text(text, encoding="utf-8")
                # 오사카: 마감 시각 전이지만 공식 closed
                self.assertEqual(len(osaka["ticketSales"]), 1)
                self.assertEqual(osaka["ticketSales"][0]["status"], "closed")
                self.assertEqual(osaka["ticketSales"][0]["end"], "2027-01-08T23:59+09:00")
                # 도쿄: applied → 시각 기준 open, status="closed" 가 아니다
                self.assertEqual(tokyo["ticketSales"][0]["status"], "")
                box = idol.render_ticket_sale_box(dict(osaka, walkIn="unknown"), NOW)
                self.assertIn('class="sale-badge closed" data-ko="마감" data-ja="終了"', box)
                # 캐시 항목은 receptionAware 로 표시된다
                doc = json.loads(Path(cache).read_text(encoding="utf-8"))
                ent = doc["entries"]["https://ticketdive.com/event/tour"]
                self.assertTrue(ent.get("receptionAware"))
                # stageAware 는 있지만 receptionAware 가 없는 옛 캐시는 신선해도 다시 읽는다
                ent.pop("receptionAware")
                Path(cache).write_text(json.dumps(doc), encoding="utf-8")
                ev3 = dict(osaka, ticketSales=[], ticketSaleStart="")
                st3, _ = ex.apply_ticketdive_enrichment([ev3], TODAY, NOW, cache, budget=5, days=90)
                self.assertEqual(st3["fetched"], 1)
        finally:
            ex.fetch_ticketdive_detail, ex.time.sleep = orig_fetch, orig_sleep


class CardTicketSalesRenderTests(unittest.TestCase):
    def _card(self, ev, now=NOW, today=TODAY):
        av = dict(AV, id=ev["id"], stay=ev["stay"])
        return idol.render_card(ev, av, today, now=now)

    def test_card_line_and_detail_for_dcandy13(self):
        ev = dict(EV, id="portal-tick-2d5131c440", cat="chika", region="osaka", regionLabel="아메무라",
                  start="2027-01-14", end="2027-01-14", dateLabel="2027.1.14(목)",
                  artist="데스캰디presents『소노아메오시메타라시누. 』", artistJa="デスキャンディpresents『その飴を舐めたら死ぬ。』",
                  artistKo="데스캰디presents『소노아메오시메타라시누. 』",
                  tour="전국 아이돌 일정 포털 자동 수집 (TicketDive)", auto=True, portal=True,
                  ticketSales=SALES_DCANDY, walkIn="unknown", ticketSaleStart="2026-12-28",
                  detailUrl="https://ticketdive.com/event/dcandy13",
                  ticketLinks=[{"label": "티켓", "url": "https://ticketdive.com/event/dcandy13"}],
                  stay={"mode": "fixed", "checkin": "2027-01-14", "checkout": "2027-01-15",
                        "nights": 1, "adults": 2})
        html = self._card(ev)
        # 카드 본문 1줄 — KO/JA 쌍
        self.assertIn('class="sale-line" data-walkin="unknown"', html)
        self.assertIn('data-ko="🎫 선행 12/26~12/28 · 일반 12/28~1/14"', html)
        self.assertIn('data-ja="🎫 先行 12/26~12/28・一般 12/28~1/14"', html)
        self.assertIn('class="sale-walkin unknown" data-ko="당일권 확인 필요" data-ja="当日券要確認"', html)
        # 상세 팝업 — 회차별 일정·상태 배지·당일권 행
        self.assertIn('class="sale-box" data-walkin="unknown"', html)
        self.assertIn('data-ko="🎫 티켓 판매 일정" data-ja="🎫 チケット販売日程"', html)
        self.assertIn('data-ko="선행 추첨" data-ja="先行抽選"', html)
        self.assertIn('class="sale-badge open" data-ko="판매 중" data-ja="受付中"', html)
        self.assertIn('<span class="sale-row-time">2026/12/26 22:00 ~ 2026/12/28 17:59</span>', html)
        self.assertIn('data-ko="일반 판매" data-ja="一般販売"', html)
        self.assertIn('class="sale-badge upcoming" data-ko="예정" data-ja="開始前"', html)
        self.assertIn('<span class="sale-row-time">2026/12/28 19:00 ~ 2027/1/14 18:00</span>', html)
        self.assertIn('data-ko="당일권(워크인)" data-ja="当日券（当日入場）"', html)
        self.assertIn('class="sale-walkin-val unknown" data-ko="공식 확인 필요" data-ja="公式情報で要確認"', html)
        # 2026-12-31: 당일권 미확인은 바로 위 walkin 행이 말하므로 '당일권 여부는…' 안내문은 반복하지 않는다.
        self.assertNotIn('data-ko="당일권 여부는 공식 페이지에서 확인해 주세요."', html)
        # 당일권은 미확인이므로 가능/불가를 단정하지 않는다
        self.assertNotIn("당일권 가능", html)
        self.assertNotIn("당일권 없음", html)

    def test_walkin_ok_and_ng_with_evidence(self):
        ok = dict(EV, walkIn="ok", walkInNoteJa="当日券 +¥500", walkInNoteKo="당일권 +¥500")
        html = self._card(ok)
        self.assertIn('class="sale-walkin ok" data-ko="당일권 가능" data-ja="当日券あり"', html)
        self.assertIn('data-ko="🎫 공식 페이지 확인" data-ja="🎫 公式ページで確認"', html)
        self.assertIn('data-ko="근거: 당일권 +¥500" data-ja="根拠: 当日券 +¥500"', html)
        self.assertIn('data-ko="판매 일정은 공식 페이지에서 확인해 주세요."', html)
        ng = dict(EV, walkIn="ng", walkInNoteJa="当日券なし", walkInNoteKo="당일권 없음")
        html = self._card(ng)
        self.assertIn('class="sale-walkin ng" data-ko="당일권 없음" data-ja="当日券なし"', html)
        self.assertIn('class="sale-walkin-val ng" data-ko="불가" data-ja="なし"', html)
        self.assertIn('data-ko="근거: 당일권 없음" data-ja="根拠: 当日券なし"', html)

    def test_valid_from_only_and_sold_out_note(self):
        only_start = dict(EV, ticketSaleStart="2026-12-28", walkIn="unknown")
        html = self._card(only_start)
        self.assertIn('data-ko="🎫 판매 12/28~"', html)
        sold = dict(EV, artist="【SOLD OUT】ONLY HOLY NIGHT", walkIn="unknown")
        html = self._card(sold)
        self.assertIn('class="sale-soldout" data-ko="매진" data-ja="完売"', html)
        # 2026-12-31: 당일권은 바로 위 walkin 행이 말하므로 '공식 페이지에서 확인' 꼬리는 반복하지 않는다.
        self.assertIn("⚠️ 매진 표기가 있는 공연이에요.", html)
        self.assertIn("⚠️ 完売の表記がある公演です。", html)
        self.assertNotIn("당일권은 공식 페이지에서 확인해 주세요.", html)

    def test_too_many_rounds_are_capped_with_more_hint(self):
        sales = SALES_DCANDY + [
            {"labelJa": "当日券", "labelKo": "당일권", "kind": "other",
             "start": "2027-01-14T10:00+09:00", "end": "2027-01-14T17:00+09:00", "status": ""}]
        html = self._card(dict(EV, ticketSales=sales))
        self.assertIn('data-ko="🎫 선행 12/26~12/28 · 일반 12/28~1/14 · 외 1"', html)
        self.assertIn('data-ja="🎫 先行 12/26~12/28・一般 12/28~1/14・他1"', html)
        # 상세에는 3회차 모두 싣는다
        self.assertIn('data-ko="당일권" data-ja="当日券"', html)
        self.assertIn('<span class="sale-row-time">2027/1/14 10:00 ~ 2027/1/14 17:00</span>', html)


class TemplateTicketSalesUiTests(unittest.TestCase):
    def test_template_has_sale_styles_and_data_pair_switching(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        for needle in (".sale-line {", ".sale-walkin.ok", ".sale-walkin.ng", ".sale-walkin.unknown",
                       ".sale-box {", ".sale-row-time", ".sale-walkin-note",
                       'document.querySelectorAll("[data-ko][data-ja]")'):
            self.assertIn(needle, tpl, needle)
        # 새 스타일은 미니앱 동기화 블록(IDOL_EVENT_INFO) 바깥에 있어야 덮어쓰이지 않는다
        i_ev = tpl.index("/* IDOL_EVENT_INFO */")
        i_sale = tpl.index("/* OSHISTE_TICKET_SALES")
        self.assertGreater(i_sale, tpl.index("/* /IDOL_EVENT_INFO */", i_ev))

    def test_live_page_cards_carry_sale_line_and_pairs_are_language_clean(self):
        page = _full_page()
        cards = re.findall(r'<article class="ticket.*?</article>', page, re.S)
        self.assertGreater(len(cards), 100)
        self.assertEqual(len(cards), page.count('class="sale-line"'))
        for m in re.finditer(r'data-ko="([^"]*)" data-ja="([^"]*)"', page):
            ko, ja = m.group(1), m.group(2)
            self.assertFalse(JA.search(ko), ko)
            self.assertFalse(HANGUL.search(ja), ja)


if __name__ == "__main__":
    unittest.main()
