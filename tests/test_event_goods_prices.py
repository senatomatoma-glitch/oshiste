# -*- coding: utf-8 -*-
"""🛍️ 공연별 물판·체키·특전권 가격 자동 추출 — 오프라인 회귀 테스트.

- 공식 페이지 본문에 실제로 적힌 물판·체키 가격만 잡는다(추정 0건).
- 티켓 가격(前売·当日·VIP·S席·優先入場·1D·ドリンク …)은 물판 키워드가 섞여도 버린다.
- TicketDive·TIGET·LivePocket·라이브하우스 상세 파서 → goodsPrices → 카드 상세 팝업까지.
"""
import datetime
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_extra_sources as ex  # noqa: E402
import event_goods_prices as gp  # noqa: E402

TODAY = datetime.date(2026, 12, 27)
JA_RE = idol.re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL_RE = idol.re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")


class ExtractorTests(unittest.TestCase):
    def test_required_positive_cases(self):
        got = gp.extract_goods_prices("チェキ券 ¥1,000")
        self.assertEqual(got, [{"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1000}])
        got = gp.extract_goods_prices("サインありチェキ 2,000円")
        self.assertEqual(got, [{"labelJa": "チェキ", "labelKo": "체키", "priceJpy": 2000}])
        got = gp.extract_goods_prices("写メ ¥500")
        self.assertEqual(got, [{"labelJa": "写メ", "labelKo": "셀카", "priceJpy": 500}])

    def test_required_negative_case_ticket_price(self):
        self.assertEqual(gp.extract_goods_prices("前売¥3,000 +1D¥600"), [])
        self.assertEqual(gp.extract_goods_prices("前売 ¥3,000 / 当日 ¥3,500 (1D ¥700 別途)"), [])
        self.assertEqual(gp.extract_goods_prices("VIP ¥5,000(優先入場・囲み写メ付き)"), [])

    def test_ticket_lines_with_goods_keywords_are_rejected(self):
        for line in (
            "Sチケット ¥8,000(優先入場・囲みチェキ・限定Tシャツ付き)",
            "① 優先エリア(集合写メ付き) 2000円",
            "【Sチケット】優先入場+囲みチェキ付き ¥3,000",
            "・S席:10,000円(限定タオル付き/レプリカチケット)",
            "Tシャツ付き通しチケット¥8500 (2Drink¥1200別)",
            "前売 ¥3,900(+1D) ※特典グッズ付き",
            "特等観覧券5,000円【各会場30枚限定】(前方エリア+サイン有チェキ券2枚)",
            "SSチケット:¥20,000(SS限定グッズ・メンバー分チェキ券・囲みチェキ券1枚)",
            "1 前売一般(紅組or白組の集合写メ付き) 2027円",
        ):
            self.assertEqual(gp.extract_goods_prices(line), [], line)

    def test_non_price_or_approx_mentions_are_ignored(self):
        self.assertEqual(gp.extract_goods_prices("総額¥7,000相当のグッズや特典が詰まった"), [])
        self.assertEqual(gp.extract_goods_prices("Palpitinkお目当て入場で集合ブロマイド＆物販ポイント2倍"), [])
        self.assertEqual(gp.extract_goods_prices("チェキ券は当日のみ使用可能となります。"), [])
        self.assertEqual(gp.extract_goods_prices("チェキ券 ¥50"), [])       # 하한 밖
        self.assertEqual(gp.extract_goods_prices("チェキ券 ¥120,000"), [])  # 상한 밖

    def test_heading_line_pairs_with_next_line_price(self):
        text = "▼物販メニューにつきまして\n〈特典券〉\n　1,000円/1枚\n〈動画券〉1,500円/15秒\n"
        self.assertEqual(gp.extract_goods_prices(text), [
            {"labelJa": "特典券", "labelKo": "특전권", "priceJpy": 1000},
            {"labelJa": "動画券", "labelKo": "영상권", "priceJpy": 1500},
        ])

    def test_livepocket_birthday_goods_heading_with_ryoukin_line(self):
        text = "《うる生誕グッズ》\nうる生誕Tシャツ\n料金:1枚4,400円(税込)\n生誕限定デコチェキ\n料金:3,300円(税込)\n生誕限定ステッカー(2種)\n料金:1,500円 (税込)"
        self.assertEqual(gp.extract_goods_prices(text), [
            {"labelJa": "Tシャツ", "labelKo": "T셔츠", "priceJpy": 4400},
            {"labelJa": "チェキ", "labelKo": "체키", "priceJpy": 3300},
            {"labelJa": "ステッカー", "labelKo": "스티커", "priceJpy": 1500},
        ])

    def test_real_page_phrases(self):
        self.assertEqual(gp.extract_goods_prices("<世界に一つだけのランダムチェキ:1,500円>"), [
            {"labelJa": "ランダムチェキ", "labelKo": "랜덤 체키", "priceJpy": 1500}])
        self.assertEqual(gp.extract_goods_prices("<描き下ろしミニキャラアクリルスタンド:2,000円>"), [
            {"labelJa": "アクリルスタンド", "labelKo": "아크릴 스탠드", "priceJpy": 2000}])
        self.assertEqual(gp.extract_goods_prices("・ライブ撮影券(動画NG):スマートフォン以外のカメラ撮影 1,000円 ※当日販売"), [
            {"labelJa": "撮影券", "labelKo": "촬영권", "priceJpy": 1000}])
        self.assertEqual(gp.extract_goods_prices("※オフ会はチェキ撮影1枚1000円で可能です!"), [
            {"labelJa": "チェキ撮影", "labelKo": "체키 촬영", "priceJpy": 1000}])
        self.assertEqual(gp.extract_goods_prices("チェキ券1枚 1,500円(税込)"), [
            {"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1500}])
        self.assertEqual(gp.extract_goods_prices("〈ペアチェキ券〉3,000円/トーク1分（サインあり）"), [
            {"labelJa": "ペアチェキ券", "labelKo": "2샷 체키권", "priceJpy": 3000}])

    def test_html_lines_preserved(self):
        html = ('<div><p>チェキ券</p><p>1,000円</p><p>Sチケット 3,000円(囲み写メ付き)</p></div>')
        self.assertEqual(gp.extract_goods_from_html(html), [
            {"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1000}])

    def test_label_dictionary_language_purity(self):
        for _pat, ja, ko in gp._ITEM_PATTERNS:
            self.assertFalse(JA_RE.search(ko), ko)
            self.assertFalse(HANGUL_RE.search(ja), ja)

    def test_merge_dedupes_and_attaches_source(self):
        ev = {"goodsPrices": [{"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1000,
                               "sourceUrl": "https://a.example/1"}]}
        n = gp.attach_goods(ev, [{"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1000},
                                 {"labelJa": "写メ", "labelKo": "셀카", "priceJpy": 500}],
                            source_url="https://b.example/2")
        self.assertEqual(n, 2)
        self.assertEqual([(x["labelJa"], x["priceJpy"]) for x in ev["goodsPrices"]],
                         [("チェキ券", 1000), ("写メ", 500)])
        self.assertEqual(ev["goodsPrices"][0]["sourceUrl"], "https://a.example/1")
        self.assertEqual(ev["goodsPrices"][1]["sourceUrl"], "https://b.example/2")


class SourceParserTests(unittest.TestCase):
    def test_ticketdive_detail_extracts_goods_from_event_detail_only(self):
        detail = "▼物販メニュー\n〈特典券〉\n1,000円/1枚\n〈ペアチェキ券〉3,000円/トーク1分\n【チケット】Sチケット¥8,000(囲みチェキ付き)"
        doc = {"props": {"pageProps": {"__superjsonProps": {"json": {"eventDetail": {
            "event": {"name": "テスト", "detail": detail},
            "stages": [], "ticketInfoList": []}}}}}}
        html = '<script id="__NEXT_DATA__">%s</script>' % json.dumps(doc, ensure_ascii=False)
        orig = ex.http_get
        ex.http_get = lambda url, timeout=20, encoding=None: html
        try:
            info = ex.fetch_ticketdive_detail("https://ticketdive.com/event/x")
        finally:
            ex.http_get = orig
        self.assertEqual([(x["labelJa"], x["priceJpy"]) for x in info["goodsPrices"]],
                         [("特典券", 1000), ("ペアチェキ券", 3000)])

    def test_tiget_detail_goods_from_jsonld_description(self):
        doc = {"@type": "Event", "name": "X", "location": {"name": "会場"},
               "description": "※オフ会はチェキ撮影1枚1000円で可能です！\nSチケット¥5,000(囲み写メ付き)"}
        html = '<script type="application/ld+json">%s</script>' % json.dumps(doc, ensure_ascii=False)
        info = ex.parse_tiget_detail(html)
        self.assertEqual(info["goodsPrices"],
                         [{"labelJa": "チェキ撮影", "labelKo": "체키 촬영", "priceJpy": 1000}])

    def test_livepocket_detail_uses_detail_section_not_ticket_section(self):
        html = (
            '<!-- ### 詳細情報 start ### -->'
            '<p>料金:前売3,000円/当日3,500円</p>'
            '<p>チェキ券1枚 1,500円(税込)</p>'
            '<!-- ### 詳細情報 end ### -->'
            '<!-- ### 受付・チケット情報 start ### -->'
            '<div>囲み写メ付き優先チケット 5,000円</div>'
            '<!-- ### 受付・チケット情報 end ### -->')
        info = ex.parse_livepocket_detail(html)
        self.assertEqual(info["goodsPrices"],
                         [{"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1500}])

    def test_livehouse_detail_goods_and_ticket_reject(self):
        html = ('<div>[料金] Sチケット ¥3,000(優先入場+囲みチェキ付き) / 一般 ¥1,500 +1D</div>'
                '<div>〈チェキ券〉</div><div>1,000円/1枚</div>')
        d = idol.parse_livehouse_detail(html)
        self.assertEqual(d["goodsPrices"],
                         [{"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1000}])

    def test_ticketdive_enrichment_attaches_goods_and_refreshes_old_cache(self):
        import tempfile
        ev = {"start": "2027-01-10", "ticketLinks": [
            {"label": "TicketDive", "url": "https://ticketdive.com/event/goods01"}]}
        now = datetime.datetime(2026, 12, 27, 12, 0, tzinfo=ex.JST)
        calls = []
        orig_fetch, orig_sleep = ex.fetch_ticketdive_detail, ex.time.sleep
        ex.fetch_ticketdive_detail = lambda url, timeout=20: (
            calls.append(url), {"saleStart": "2026-12-20", "ticketSales": [],
                                "goodsPrices": [{"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1000}]})[1]
        ex.time.sleep = lambda *_: None
        try:
            with tempfile.TemporaryDirectory() as td:
                cache = str(Path(td) / "td.json")
                # 옛 캐시(24h 내·ticketSales 있음·goodsPrices 키 없음)는 한 번 더 읽어 goodsPrices 를 채운다.
                old = {"schema": 1, "entries": {ev["ticketLinks"][0]["url"]: {
                    "fetchedAt": now.isoformat(timespec="seconds"), "ticketSales": [{"labelJa": "一般"}]}}}
                Path(cache).write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
                st, text = ex.apply_ticketdive_enrichment([ev], TODAY, now, cache, budget=5)
                self.assertEqual(st["fetched"], 1)
                self.assertEqual(ev["goodsPrices"][0]["priceJpy"], 1000)
                self.assertEqual(ev["goodsPrices"][0]["sourceUrl"],
                                 "https://ticketdive.com/event/goods01")
                saved = json.loads(text)["entries"]["https://ticketdive.com/event/goods01"]
                self.assertIn("goodsPrices", saved)
                # 방금 저장한 신선한 캐시(goodsPrices 키 있음)는 다시 요청하지 않는다.
                Path(cache).write_text(text, encoding="utf-8")
                ev2 = {"start": "2027-01-10", "ticketLinks": ev["ticketLinks"]}
                st2, _ = ex.apply_ticketdive_enrichment([ev2], TODAY, now + datetime.timedelta(minutes=5), cache, budget=5)
                self.assertEqual(st2["fetched"], 0)
                self.assertEqual(len(calls), 1)
                self.assertEqual(ev2["goodsPrices"][0]["labelJa"], "チェキ券")
        finally:
            ex.fetch_ticketdive_detail, ex.time.sleep = orig_fetch, orig_sleep


EV = {
    "id": "ev-goods-1", "cat": "chika", "catLabel": "지하아이돌", "region": "osaka", "regionLabel": "아메무라",
    "nook": True, "artist": "テストアイドル", "venue": "大阪 MUSE", "start": "2027-01-03", "end": "2027-01-03",
    "dateLabel": "2027.1.3(일)", "time": "18:00", "ticketNote": "note", "overlapNote": None,
    "stay": {"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1, "adults": 2},
    "searchQuery": "Namba Osaka Japan", "search": "artist venue", "detailUrl": "https://ticketdive.com/event/x",
}
AV = {"id": "ev-goods-1", "stay": {"checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1},
      "status": "na", "nearbySearchUrl": "https://www.airbnb.co.kr/s/Namba", "freeCount": 0}


class RenderTests(unittest.TestCase):
    GOODS = [
        {"labelJa": "チェキ券", "labelKo": "체키권", "priceJpy": 1000,
         "sourceUrl": "https://ticketdive.com/event/x"},
        {"labelJa": "サイン券", "labelKo": "사인권", "priceJpy": 500,
         "sourceUrl": "https://ticketdive.com/event/x"},
    ]

    def test_detail_popup_shows_goods_box_only_when_prices_exist(self):
        html = idol.render_card(dict(EV, goodsPrices=self.GOODS), AV, TODAY)
        self.assertIn('class="goods-box"', html)
        self.assertIn('data-ko="🛍️ 물판·체키 가격" data-ja="🛍️ 物販・チェキ料金"', html)
        self.assertIn('data-ko="체키권" data-ja="チェキ券"', html)
        self.assertIn('data-ko="사인권" data-ja="サイン券"', html)
        self.assertIn('<span class="goods-price">¥1,000</span>', html)
        self.assertIn('data-ko="공식 페이지 ↗" data-ja="公式ページ ↗"', html)
        self.assertIn('href="https://ticketdive.com/event/x"', html)
        self.assertIn('data-ko="공식 텍스트 기준 · 현장 변동 가능"', html)
        self.assertIn('data-ja="公式テキスト基準・現地で変動あり"', html)
        # 장식 섹션 제목·안내는 KO 에 일본어, JA 에 한글 금지(기존 페이지 언어 순도 기준과 동일)
        for m in idol.re.finditer(r'data-ko="([^"]*)" data-ja="([^"]*)"', html):
            self.assertFalse(JA_RE.search(m.group(1)), m.group(1))
            self.assertFalse(HANGUL_RE.search(m.group(2)), m.group(2))

    def test_no_goods_prices_no_box(self):
        html = idol.render_card(dict(EV), AV, TODAY)
        self.assertNotIn("goods-box", html)
        self.assertNotIn("물판·체키 가격", html)

    def test_render_guard_drops_impure_labels(self):
        bad = [{"labelJa": "チェキ券", "labelKo": "チェキ券", "priceJpy": 1000},   # KO 에 일본어
               {"labelJa": "체키", "labelKo": "체키권", "priceJpy": 1000}]         # JA 에 한글
        html = idol.render_card(dict(EV, goodsPrices=bad), AV, TODAY)
        self.assertNotIn("goods-box", html)

    def test_template_has_goods_box_styles(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        for sel in (".goods-box {", ".goods-box-title", ".goods-rows", ".goods-row {",
                    ".goods-label", ".goods-price", ".goods-foot", ".goods-src", ".goods-note"):
            self.assertIn(sel, tpl)

    def test_build_goods_doc(self):
        now = datetime.datetime(2026, 12, 27, 12, 0, tzinfo=idol.JST)
        doc, text = gp.build_goods_doc([dict(EV, goodsPrices=self.GOODS), dict(EV, id="ev-2")], now)
        self.assertEqual(doc["count"], 1)
        self.assertIn("ev-goods-1", doc["events"])
        self.assertEqual(doc["events"]["ev-goods-1"]["sourceUrl"], "https://ticketdive.com/event/x")
        self.assertEqual(json.loads(text)["count"], 1)


if __name__ == "__main__":
    unittest.main()
