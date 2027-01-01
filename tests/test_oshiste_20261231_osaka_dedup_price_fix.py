"""2026-12-30 유키 18:30 X 게시물 사전 검수(접수 큐 116행) — 2026-12-31 오사카 중복 3쌍 + 같은 날 추가 2건 + 가격 오류 2건.

1) 중복 5쌍: DUPLICATE_EVENT_DROP_IDS 제거 · 정본 유지 · 공식값 패치(제목·회장·시간·가격·티켓 링크)
   - auto-varon-57584 (風神・雷神年末SP)  = portal-idol-80d12d0c7d (chemical reaction 番外編 XmasS)
   - portal-idol-4aa8858f7a (サウドノート…) = portal-idol-d8d574ee62 (サウンドノート大阪 12:45 오류)
   - portal-idol-e5085d5b98 (少女再生~柊ゆう復活祭~) = portal-idol-be33bde798
   - portal-idol-1c1e398670 (さんきゅー2026→うぇるかむ2027) = portal-idol-91b253f3e4  ← 같은 날 추가 발견
   - auto-clubdrop-53347 (Dromatsuri pre COUNTDOWN DROP 26/27) = portal-idol-5ee8381f7a (にゃんにゃん倶楽部) ← 추가 발견
2) 가격 오류
   - auto-creato-22189: '通常：¥2.000' 을 2엔으로 잘라 읽음 → 마침표 천 단위 파서 수정 후 2000엔
   - portal-tige-090d3b948f (ANIMA LIVE vol.5): TIGET JSON-LD offers[].price 는 システム利用料 220円/枚 포함 +
     中学生以下 230+220=450 이 최저로 잡힘 → 券種 목록의 額面을 읽고 할인券種은 최저가에서 제외 → 공식 패치
"""
import datetime
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_extra_sources as ex  # noqa: E402

NOW = datetime.datetime(2026, 12, 30, 15, 0, tzinfo=ex.JST)

DROPPED = (
    "portal-idol-80d12d0c7d",
    "portal-idol-d8d574ee62",
    "portal-idol-be33bde798",
    "portal-idol-91b253f3e4",
    "portal-idol-5ee8381f7a",
)
KEPT = (
    "auto-varon-57584",
    "portal-idol-4aa8858f7a",
    "portal-idol-e5085d5b98",
    "portal-idol-1c1e398670",
    "auto-clubdrop-53347",
)


def _load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


def _planner(eid):
    for e in _load("data/idol_planner_events.json")["events"]:
        if e.get("id") == eid:
            return e
    return None


def _card_html(eid):
    """idol-stay 카드 청크에서 그 이벤트 카드 HTML 하나(없으면 "")."""
    import glob
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "idol_stay_events_chunk_*.json"))):
        with open(f, encoding="utf-8") as fh:
            doc = json.load(fh)
        for h in doc.get("html") or []:
            if 'data-id="%s"' % eid in h:
                return h
    return ""


def _tg_page(offers, ticket_blocks=(), desc=""):
    """TIGET 상세 페이지 모형 — JSON-LD Event + 券種 목록(<h6 …ticket__title>券種名</h6><p>料金N 円…</p>)."""
    doc = {"@context": "http://schema.org/", "@type": "Event", "name": "テスト",
           "location": {"name": "テスト会場"}, "description": desc,
           "offers": [{"price": str(p)} for p in offers]}
    rows = ""
    for name, price in ticket_blocks:
        rows += ('<dl><dd><h6 class="pg-event__detail__ticket__title">%s</h6>'
                 '<p>料金%s 円<span>(＋1ドリンク)</span></p></dd></dl>' % (name, price))
    return ('<script type="application/ld+json">%s</script><section>%s</section>'
            % (json.dumps(doc, ensure_ascii=False), rows))


class DotThousandsPriceTests(unittest.TestCase):
    """'¥2.000' (마침표 천 단위) 을 '2' 로 잘라 읽던 버그 — CreAto 공식 通常：¥2.000."""

    CREATO_PRICE = "優先：¥3,500 / 通常：¥2.000 / + drink（¥700）"

    def test_dot_thousands_reads_two_thousand(self):
        self.assertEqual(idol.parse_min_jpy_price("¥2.000"), 2000)
        self.assertEqual(idol.parse_min_jpy_price(self.CREATO_PRICE), 2000)

    def test_event_price_jpy_of_creato_text_is_2000(self):
        self.assertEqual(idol.event_price_jpy({"price": self.CREATO_PRICE}), 2000)
        self.assertEqual(idol.event_price_jpy({"priceJa": self.CREATO_PRICE}), 2000)

    def test_fullwidth_digits_and_commas(self):
        self.assertEqual(idol.parse_min_jpy_price("￥２，０００"), 2000)
        self.assertEqual(idol.parse_min_jpy_price("通常：２，５００円"), 2500)

    def test_comma_prices_unchanged(self):
        self.assertEqual(idol.parse_min_jpy_price("前売：￥2500 当日：￥3000 （1D別）"), 2500)
        self.assertEqual(idol.parse_min_jpy_price("FIRST CLASS¥5,000 一般¥3,500 当日¥4,000"), 3500)
        self.assertEqual(idol.parse_min_jpy_price("特等券15,000円(前方エリア) / 一般券2,000円(後方エリア) / 当日+1,000円"), 2000)

    def test_drink_fee_not_taken_as_ticket_price(self):
        # 드링크 대금은 티켓 가격에서 뺀다.
        self.assertEqual(idol.parse_min_jpy_price("前売 ¥1,500 / + drink ¥700"), 1500)
        self.assertIsNone(idol.parse_min_jpy_price("ドリンク ¥700"))

    def test_planner_creato_event_price_jpy_is_2000(self):
        ev = _planner("auto-creato-22189")
        self.assertIsNotNone(ev, "auto-creato-22189 must be in planner")
        self.assertEqual(ev.get("priceJpy"), 2000)
        self.assertNotEqual(ev.get("priceJpy"), 2)


class TigetTicketListPriceTests(unittest.TestCase):
    """TIGET JSON-LD offers[].price = 額面 + システム利用料 220円/枚 · 最安が中学生以下 230+220=450 이 되던 문제."""

    ANIMA_BLOCKS = (
        ("●前売りチケット(前方チケット　※クレカ決済のみ・分配不可)", "3,500"),
        ("●前売りチケット(後方チケット　※クレカ・コンビニ決済可)", "3,000"),
        ("●前売りチケット(中学生以下チケット)", "230"),
    )

    def test_ticket_list_prices_reads_face_values(self):
        html = _tg_page([3720, 3220, 450], self.ANIMA_BLOCKS)
        items = ex.tiget_ticket_list_prices(html)
        self.assertEqual([v for _, v in items], [3500, 3000, 230])
        self.assertIn("中学生以下", items[-1][0])

    def test_fee_inclusive_offers_not_used_when_ticket_list_exists(self):
        html = _tg_page([3720, 3720, 3220, 450], self.ANIMA_BLOCKS)
        info = ex.parse_tiget_detail(html)
        # 中学生以下 230 은 할인券種이라 최저가에서 빼고 後方 3,000〜 (額面, 수수료 220 제외)
        self.assertEqual(info["priceText"], "¥3,000〜")
        self.assertNotIn("450", info["priceText"])

    def test_cheapest_general_ticket_wins(self):
        blocks = (("●前売りチケット(イベント来場特典付き優先S)", "3,000"), ("●予約(一般チケット)", "1,300"))
        html = _tg_page([3220, 1300], blocks)
        self.assertEqual(ex.parse_tiget_detail(html)["priceText"], "¥1,300〜")

    def test_single_face_price_has_no_tilde(self):
        html = _tg_page([1000], (("●予約", "1,000"),))
        self.assertEqual(ex.parse_tiget_detail(html)["priceText"], "¥1,000")

    def test_falls_back_to_offers_without_ticket_list(self):
        html = _tg_page([4720, 2720, 2220])
        self.assertEqual(ex.parse_tiget_detail(html)["priceText"], "¥2,220〜")
        self.assertEqual(ex.parse_tiget_detail(_tg_page([3000]))["priceText"], "¥3,000")
        self.assertEqual(ex.parse_tiget_detail(_tg_page([0, 0]))["priceText"], "")

    def test_planner_anima_live_is_official_price_not_450(self):
        ev = _planner("portal-tige-090d3b948f")
        self.assertIsNotNone(ev)
        self.assertEqual(ev.get("priceJpy"), 2300)          # 手売り ¥2,300 이 일반 최저가
        self.assertEqual(ev.get("t0"), "18:10")              # 공식 OPEN 17:50 / START 18:10
        self.assertEqual(ev.get("timeJa"), "OPEN 17:50 / START 18:10")
        card = _card_html("portal-tige-090d3b948f")
        self.assertTrue(card)
        self.assertIn("전방 ¥3,500 / 후방 ¥3,000 / 현장 ¥2,300 / 당일 ¥4,000 (+1D)", card)
        for tok in ("前方 ¥3,500", "後方 ¥3,000", "手売り ¥2,300", "当日 ¥4,000"):
            self.assertIn(tok, card)
        self.assertNotIn("450", json.dumps(ev, ensure_ascii=False))
        self.assertNotIn("¥450", card)


class DuplicateDropTests(unittest.TestCase):
    def test_drop_ids_registered(self):
        for eid in DROPPED:
            self.assertIn(eid, idol.DUPLICATE_EVENT_DROP_IDS, eid)

    def test_kept_ids_not_dropped(self):
        for eid in KEPT:
            self.assertNotIn(eid, idol.DROPPED_EVENT_IDS, eid)

    def test_drop_duplicate_events_removes_only_the_duplicates(self):
        evs = [{"id": eid} for eid in DROPPED + KEPT]
        kept, dropped = idol.drop_duplicate_events(evs)
        self.assertEqual(dropped, len(DROPPED))
        self.assertEqual(sorted(e["id"] for e in kept), sorted(KEPT))

    def test_planner_has_kept_and_no_dropped(self):
        ids = {e.get("id") for e in _load("data/idol_planner_events.json")["events"]}
        for eid in DROPPED:
            self.assertNotIn(eid, ids, eid)
        # 2026-12-31 공연(KEPT)은 2027-01-01 자정 롤오버로 공개 일정에서 빠질 수 있다 — 남아 있는 것만 확인하고, 드롭 목록에는 없어야 한다.
        for eid in KEPT:
            if eid in ids:
                self.assertNotIn(eid, idol.DUPLICATE_EVENT_DROP_IDS, eid)

    def test_1231_osaka_has_no_duplicate_titles(self):
        evs = [e for e in _load("data/idol_planner_events.json")["events"]
               if e.get("start") == "2026-12-31" and e.get("region") == "osaka"]
        norm = lambda s: re.sub(r"[\s\W_]+", "", str(s or "")).lower()  # noqa: E731
        seen = {}
        for e in evs:
            key = norm(e.get("artistJa"))
            self.assertNotIn(key, seen, "duplicate title %r: %s ~ %s" % (e.get("artistJa"), seen.get(key), e.get("id")))
            seen[key] = e.get("id")


class OfficialValuePatchTests(unittest.TestCase):
    def test_saudonote_kept_card_uses_official_fairy_tales_1300(self):
        # 공식 TIGET 550539: Fairy-Tales大阪 · ¥1,000+1D · 12:45 OPEN / 13:00 START
        ev = _planner("portal-idol-4aa8858f7a")
        if ev is None:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        self.assertEqual(ev.get("artistJa"), "｢サウドノート年末わっしょい！フェアテやけど！｣")
        self.assertEqual(ev.get("venueJa"), "フェアリーテイルズ大阪")
        self.assertEqual(ev.get("timeJa"), "OPEN 12:45 / START 13:00")
        self.assertEqual(ev.get("t0"), "13:00")
        self.assertEqual(ev.get("priceJpy"), 1000)
        self.assertEqual(ev.get("ticketUrl"), "https://tiget.net/events/550539")
        self.assertNotIn("サウンドノート", ev.get("venueJa") or "")
        self.assertFalse(ev.get("allday"))

    def test_otome_saisei_kept_card(self):
        # 공식 TIGET 547725: OPEN 14:15 / START 14:30 · 一般 ¥1,300+1D / 優先 ¥3,000+1D
        ev = _planner("portal-idol-e5085d5b98")
        if ev is None:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        self.assertEqual(ev.get("timeJa"), "OPEN 14:15 / START 14:30")
        self.assertEqual(ev.get("t0"), "14:30")
        self.assertEqual(ev.get("priceJpy"), 1300)
        self.assertEqual(ev.get("ticketUrl"), "https://tiget.net/events/547725")
        card = _card_html("portal-idol-e5085d5b98")
        self.assertIn("일반 ¥1,300 / 우선 ¥3,000 (+1D)", card)
        self.assertIn("一般 ¥1,300 / 優先 ¥3,000（+1D）", card)

    def test_varon_kept_card_keeps_tiget_546003_link(self):
        ev = _planner("auto-varon-57584")
        if ev is None:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        self.assertEqual(ev.get("artistJa"), "風神・雷神年末SP")
        self.assertEqual(ev.get("timeJa"), "OPEN 11:00 / START 11:30")
        self.assertEqual(ev.get("priceJpy"), 2500)
        self.assertEqual(ev.get("ticketUrl"), "https://tiget.net/events/546003")

    def test_sankyu_kept_card_uses_official_ruido_values(self):
        # 공식 https://ruido.org/osaka/2026/sche-12/12-31mn.html · TIGET 540402
        ev = _planner("portal-idol-1c1e398670")
        if ev is None:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        self.assertEqual(ev.get("timeJa"), "OPEN 21:45 / START 22:15")
        self.assertEqual(ev.get("t0"), "22:15")
        self.assertEqual(ev.get("priceJpy"), 4000)
        self.assertEqual(ev.get("ticketUrl"), "https://tiget.net/events/540402")
        self.assertEqual(ev.get("walkIn"), "ok")
        card = _card_html("portal-idol-1c1e398670")
        self.assertTrue(card)
        for name in ("イエスハッピー！", "ミライスカート*", "スワンスワンズ", "LILY&amp;YU"):
            self.assertIn('data-team="%s"' % name, card)
        self.assertIn("사전 판매 ¥4,000 / 당일 ¥4,500 (+2D 별도)", card)

    def test_no_pricejpy_2_or_450_anywhere_in_planner(self):
        evs = _load("data/idol_planner_events.json")["events"]
        bad = [e.get("id") for e in evs if e.get("priceJpy") in (2, 450)]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
