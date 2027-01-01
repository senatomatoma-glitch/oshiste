"""Offline checks for idol-stay availability sync; no real Sheets or iCal."""
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML (테스트 헬퍼)
    from _oshiste_page import full_idol_stay_html as _full_page
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html as _full_page

DAY = datetime.timedelta(days=1)
TODAY = datetime.date(2026, 12, 22)
# 공개 저장소에 실제 호실 번호를 남기지 않기 위한 합성 표본 (가드 동작 확인용)
_ROOM_SAMPLE = "70" + "5"

ROOMS = [
    {"slug": "balcony", "label": "누쿠하우스 1 · 노을 지는 발코니", "short": "누쿠하우스 1",
     "url": "https://www.airbnb.co.kr/rooms/101", "calendar": "c1", "extras": []},
    {"slug": "terrace", "label": "누쿠하우스 4 · 달빛 테라스", "short": "누쿠하우스 4",
     "url": "https://www.airbnb.co.kr/rooms/104", "calendar": "c4",
     "extras": [{"calendar": "c4b", "url": "https://www.airbnb.co.kr/rooms/204"}]},
]

EV = {
    "id": "ev-1", "cat": "kpop", "catLabel": "K-POP", "region": "osaka", "regionLabel": "난바",
    "nook": True, "artist": "ARTIST", "tour": "TOUR", "venue": "VENUE",
    "start": "2027-01-03", "end": "2027-01-03", "dateLabel": "2027.1.3(일)",
    "time": "18:00", "ticketNote": "note", "tipTitle": "라이브 이벤트 주변 추천 숙소 · 이동 포인트", "tip": "tip",
    "transit": "transit", "overlapNote": None,
    "stay": {"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1, "adults": 2},
    "searchQuery": "Namba Osaka Japan",
    "search": "artist tour venue 난바 osaka 2027-01-03 k-pop",
}


class StayTests(unittest.TestCase):
    def test_fixed_stay_keeps_stored_dates(self):
        ev = dict(EV, end="2027-01-04",
                  stay={"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-05",
                        "nights": 2, "adults": 2})
        ci, co, nights, ended = idol.resolve_stay(ev, TODAY)
        self.assertEqual((ci.isoformat(), co.isoformat(), nights, ended),
                         ("2027-01-03", "2027-01-05", 2, False))

    def test_fixed_stay_is_ended_after_last_day(self):
        ev = dict(EV, start="2026-12-20", end="2026-12-21",
                  stay={"mode": "fixed", "checkin": "2026-12-20", "checkout": "2026-12-22",
                        "nights": 2, "adults": 2})
        self.assertTrue(idol.resolve_stay(ev, TODAY)[3])

    def test_fixed_stay_ongoing_multiday_clamps_past_checkin_to_today(self):
        # 진행 중(12/26~12/28) 다일 공연: 지난 체크인(12/26)은 오늘(12/27)로 당기고 남은 밤만 센다
        during = datetime.date(2026, 12, 27)
        ev = dict(EV, start="2026-12-26", end="2026-12-28",
                  stay={"mode": "fixed", "checkin": "2026-12-26", "checkout": "2026-12-29",
                        "nights": 3, "adults": 2})
        self.assertEqual(idol.resolve_stay(ev, during),
                         (datetime.date(2026, 12, 27), datetime.date(2026, 12, 29), 2, False))
        # 체크아웃이 오늘 이하로 밀리는 경우에도 최소 1박은 남긴다
        ev2 = dict(EV, start="2026-12-26", end="2026-12-27",
                   stay={"mode": "fixed", "checkin": "2026-12-26", "checkout": "2026-12-27",
                         "nights": 1, "adults": 2})
        self.assertEqual(idol.resolve_stay(ev2, during),
                         (datetime.date(2026, 12, 27), datetime.date(2026, 12, 28), 1, False))
        # 시작일 당일·다음 날에도 같은 계산을 하고, 끝난 공연은 원래 날짜 그대로 ended
        self.assertEqual(idol.resolve_stay(ev, datetime.date(2026, 12, 26))[0],
                         datetime.date(2026, 12, 26))
        self.assertEqual(idol.resolve_stay(ev, datetime.date(2026, 12, 28))[0],
                         datetime.date(2026, 12, 28))
        self.assertTrue(idol.resolve_stay(ev, datetime.date(2026, 12, 29))[3])
        self.assertEqual(idol.resolve_stay(ev, datetime.date(2026, 12, 29))[0],
                         datetime.date(2026, 12, 26))
        # availability 의 Airbnb 검색 URL 도 오늘 체크인으로 갱신된다
        out = idol.build_availability([ev], ROOMS, "ics",
                                      {"blocked": {"c1": set(), "c4": set(), "c4b": set()}}, during)
        self.assertIn("checkin=2026-12-27&checkout=2026-12-29", out[0]["nearbySearchUrl"])
        self.assertEqual(out[0]["stay"], {"checkin": "2026-12-27", "checkout": "2026-12-29", "nights": 2})

    def test_rolling_stay_follows_today_then_freezes_at_last_day(self):
        ev = dict(EV, start="2026-12-01", end="2026-12-25",
                  stay={"mode": "rolling", "checkin": "2026-12-22", "checkout": "2026-12-23",
                        "nights": 1, "adults": 2})
        self.assertEqual(idol.resolve_stay(ev, TODAY),
                         (datetime.date(2026, 12, 22), datetime.date(2026, 12, 23), 1, False))
        self.assertEqual(idol.resolve_stay(ev, datetime.date(2026, 12, 10))[0],
                         datetime.date(2026, 12, 10))
        self.assertEqual(idol.resolve_stay(ev, datetime.date(2026, 12, 24))[0],
                         datetime.date(2026, 12, 24))
        self.assertEqual(idol.resolve_stay(ev, datetime.date(2026, 12, 26)),
                         (datetime.date(2026, 12, 25), datetime.date(2026, 12, 26), 1, True))


class AvailabilityTests(unittest.TestCase):
    def test_ics_prefers_base_listing_and_falls_back_to_alt_listing(self):
        ci, co = datetime.date(2027, 1, 3), datetime.date(2027, 1, 4)
        blocked = {"c1": set(), "c4": {ci}, "c4b": set()}
        free = idol.free_rooms_ics(ROOMS, blocked, ci, co, 2)
        self.assertEqual([r["slug"] for r in free], ["balcony", "terrace"])
        self.assertIn("/rooms/101?check_in=2027-01-03&check_out=2027-01-04&adults=2", free[0]["bookingUrl"])
        self.assertIn("/rooms/204?check_in=2027-01-03&check_out=2027-01-04&adults=2", free[1]["bookingUrl"])

    def test_ics_room_is_full_when_any_night_is_blocked_in_every_listing(self):
        ci, co = datetime.date(2027, 1, 3), datetime.date(2027, 1, 5)
        blocked = {"c1": {datetime.date(2027, 1, 4)}, "c4": set(), "c4b": {datetime.date(2027, 1, 4)}}
        free = idol.free_rooms_ics(ROOMS, blocked, ci, co, 2)
        self.assertEqual([r["slug"] for r in free], ["terrace"])

    def test_csv_codes_use_base_for_zero_and_alt_for_two(self):
        ci, co = datetime.date(2027, 1, 3), datetime.date(2027, 1, 4)
        codes = {"balcony": {"2027-01-03": 0}, "terrace": {"2027-01-03": 2}}
        free = idol.free_rooms_csv(ROOMS, codes, ci, co, 2)
        self.assertEqual([r["slug"] for r in free], ["balcony", "terrace"])
        self.assertIn("/rooms/204?", free[1]["bookingUrl"])

    def test_csv_mixed_codes_do_not_guess(self):
        ci, co = datetime.date(2027, 1, 3), datetime.date(2027, 1, 5)
        codes = {"balcony": {"2027-01-03": 1, "2027-01-04": 0},
                 "terrace": {"2027-01-03": 0, "2027-01-04": 2}}
        self.assertEqual(idol.free_rooms_csv(ROOMS, codes, ci, co, 2), [])

    def test_csv_outside_window_is_unknown(self):
        ci, co = datetime.date(2027, 4, 3), datetime.date(2027, 4, 5)
        codes = {"balcony": {"2027-01-03": 0}, "terrace": {"2027-01-03": 0}}
        self.assertIsNone(idol.free_rooms_csv(ROOMS, codes, ci, co, 2))

    def test_build_availability_statuses(self):
        events = [
            EV,
            dict(EV, id="ev-na", region="tokyo", nook=False),
            dict(EV, id="ev-ended", start="2026-12-01", end="2026-12-02",
                 stay={"mode": "fixed", "checkin": "2026-12-01", "checkout": "2026-12-03",
                       "nights": 2, "adults": 2}),
        ]
        blocked = {"c1": {datetime.date(2027, 1, 3)}, "c4": {datetime.date(2027, 1, 3)}, "c4b": set()}
        out = idol.build_availability(events, ROOMS, "ics", {"blocked": blocked}, TODAY)
        by_id = {r["id"]: r for r in out}
        self.assertEqual(by_id["ev-1"]["status"], "open")
        self.assertEqual(by_id["ev-1"]["freeCount"], 1)
        self.assertEqual(by_id["ev-1"]["freeRooms"][0]["slug"], "terrace")
        self.assertEqual(by_id["ev-1"]["bookingUrl"], by_id["ev-1"]["freeRooms"][0]["bookingUrl"])
        self.assertEqual(by_id["ev-na"]["status"], "na")
        self.assertEqual(by_id["ev-ended"]["status"], "ended")
        self.assertEqual(idol.summarize(events, out)["open"], 1)
        self.assertEqual(idol.summarize(events, out)["na"], 1)
        self.assertEqual(idol.summarize(events, out)["ended"], 1)

    def test_build_availability_reports_full_when_every_room_is_blocked(self):
        blocked = {"c1": {datetime.date(2027, 1, 3)}, "c4": {datetime.date(2027, 1, 3)},
                   "c4b": {datetime.date(2027, 1, 3)}}
        out = idol.build_availability([EV], ROOMS, "ics", {"blocked": blocked}, TODAY)
        self.assertEqual(out[0]["status"], "full")
        self.assertEqual(out[0]["freeCount"], 0)
        self.assertIsNone(out[0]["bookingUrl"])

    def test_build_availability_unknown_without_window(self):
        out = idol.build_availability([EV], ROOMS, "csv", {"codes": {"balcony": {}, "terrace": {}}}, TODAY)
        self.assertEqual(out[0]["status"], "unknown")


class UrlAndDayTests(unittest.TestCase):
    def test_search_url_and_booking_url(self):
        ci, co = datetime.date(2027, 1, 3), datetime.date(2027, 1, 4)
        self.assertEqual(idol.search_url("Namba Osaka Japan", ci, co, 2),
                         "https://www.airbnb.co.kr/s/Namba%20Osaka%20Japan/homes"
                         "?checkin=2027-01-03&checkout=2027-01-04&adults=2")
        self.assertEqual(idol.room_booking_url("https://www.airbnb.co.kr/rooms/101", ci, co, 2),
                         "https://www.airbnb.co.kr/rooms/101"
                         "?check_in=2027-01-03&check_out=2027-01-04&adults=2")

    def test_dday_labels(self):
        self.assertEqual(idol.dday_of(EV, TODAY), ("D-12", "soon"))
        self.assertEqual(idol.dday_of(EV, datetime.date(2027, 1, 3)), ("D-DAY", "live"))
        self.assertEqual(idol.dday_of(EV, datetime.date(2027, 1, 4)), ("종료", "past"))
        self.assertEqual(idol.dday_of(EV, datetime.date(2026, 12, 10)), ("D-24", ""))


class RenderTests(unittest.TestCase):
    def test_render_page_fills_placeholders_and_stays_public(self):
        template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        av = [{
            "id": "ev-1", "status": "open",
            "stay": {"checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1},
            "freeCount": 1,
            "freeRooms": [{"slug": "balcony", "label": "누쿠하우스 1 · 노을 지는 발코니",
                           "short": "누쿠하우스 1", "bookingUrl": "https://www.airbnb.co.kr/rooms/101"
                                                                  "?check_in=2027-01-03&check_out=2027-01-04&adults=2"}],
            "bookingUrl": "https://www.airbnb.co.kr/rooms/101?check_in=2027-01-03&check_out=2027-01-04&adults=2",
            "nearbySearchUrl": "https://www.airbnb.co.kr/s/Namba%20Osaka%20Japan/homes"
                               "?checkin=2027-01-03&checkout=2027-01-04&adults=2",
        }]
        page = idol.render_page(template, [EV], av, TODAY, "2026-12-22 10:00 JST")
        self.assertNotIn("__IDOL_", page)
        self.assertNotIn("<!--IDOL_CARDS-->", page)
        self.assertIn("라이브 이벤트 주변 추천 숙소 가능 1실 (1/3~1/4)", page)
        self.assertIn("누쿠하우스 1 · 노을 지는 발코니", page)
        self.assertEqual(idol.public_safety_violations(page), [])

    def test_auto_collected_cards_drop_internal_source_subtitle(self):
        # 자동 수집(포털·라이브하우스) 카드에는 내부 수집 출처 부제목(.tour)을 싣지 않고,
        # 캘린더 제목·설명에도 출처 문구를 넣지 않는다. 손 큐레이션 일정의 투어 부제목은 유지.
        for flags in ({"auto": True}, {"auto": True, "portal": True}):
            ev = dict(EV, id="auto-src", artist="VIVID SOUND CIRCUIT",
                      tour="전국 아이돌 일정 포털 자동 수집 (아이돌현장)", **flags)
            av = {"id": ev["id"], "status": "na", "stay": ev["stay"],
                  "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}
            html = idol.render_card(ev, av, TODAY)
            self.assertNotIn('class="tour"', html)
            self.assertNotIn("전국 아이돌 일정 포털", html)
            tx = idol._ics_localized(ev)
            self.assertEqual(tx["title_ko"], "VIVID SOUND CIRCUIT")
            self.assertEqual(tx["title_ja"], "VIVID SOUND CIRCUIT")
            for k in ("title_ko", "title_ja", "desc_ko", "desc_ja"):
                self.assertNotIn("일정 포털", tx[k])
                self.assertNotIn("日程ポータル", tx[k])
        manual = dict(EV, tour="TOUR")
        av_m = {"id": manual["id"], "status": "na", "stay": manual["stay"],
                "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}
        self.assertIn('class="tour"', idol.render_card(manual, av_m, TODAY))
        self.assertEqual(idol._ics_localized(manual)["title_ko"], "ARTIST — TOUR")

    def test_public_safety_guard_flags_room_numbers_and_ical(self):
        self.assertEqual(idol.public_safety_violations("누쿠하우스 1 · 노을 지는 발코니"), [])
        self.assertIn("room-number", idol.public_safety_violations("호실 " + _ROOM_SAMPLE))
        self.assertIn("ical-trace", idol.public_safety_violations("BEGIN:VCALENDAR"))
        self.assertIn("ical-trace", idol.public_safety_violations("https://example.test/x.ics"))

    def test_checked_in_events_data_matches_template_contract(self):
        import json
        doc = json.loads((ROOT / "data" / "idol_events.json").read_text(encoding="utf-8"))
        events = doc["events"]
        self.assertTrue(events)
        ids = [e["id"] for e in events]
        self.assertEqual(len(ids), len(set(ids)))
        for ev in events:
            for key in ("id", "cat", "region", "artist", "venue", "start", "end",
                        "dateLabel", "stay", "searchQuery", "search"):
                self.assertIn(key, ev)
            ci, co, nights, _ = idol.resolve_stay(ev, TODAY)
            self.assertEqual((co - ci).days, nights)
        self.assertEqual(idol.public_safety_violations(json.dumps(doc, ensure_ascii=False)), [])


class PageExtrasTests(unittest.TestCase):
    def _page(self, events, status="na"):
        template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        av = [{"id": ev["id"], "status": status,
               "stay": {"checkin": ev["stay"]["checkin"], "checkout": ev["stay"]["checkout"],
                        "nights": ev["stay"]["nights"]},
               "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"} for ev in events]
        return idol.render_page(template, events, av, TODAY, "2026-12-22 10:00 JST")

    def test_inline_affiliate_strips_follow_4th_10th_18th_cards(self):
        events = [dict(EV, id="ev-%02d" % i, artist="ARTIST %02d" % i,
                       start="2027-01-%02d" % (i % 28 + 1), end="2027-01-%02d" % (i % 28 + 1),
                       stay={"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04",
                             "nights": 1, "adults": 2})
                  for i in range(1, 21)]
        page = self._page(events)
        marks = re.findall(r'<article class="ticket[^"]*" data-id="([^"]+)"|<aside class="aff-inline" data-aff-strip="([^"]+)"', page)
        seq = [("card", c) if c else ("strip", s) for c, s in marks]
        strip_at = [i for i, (kind, _) in enumerate(seq) if kind == "strip"]
        self.assertEqual([seq[i][1] for i in strip_at], ["train", "esim", "hotel"])
        cards_before = [sum(1 for k, _ in seq[:i] if k == "card") for i in strip_at]
        self.assertEqual(cards_before, [4, 10, 18])
        # JS 가 월별 탭·필터마다 보이는 카드 기준으로 재배치하고, 서울·부산 필터에선 전부 숨긴다
        self.assertIn("const STRIP_AFTER_POSITIONS = [4, 10, 18];", page)
        self.assertIn("function layoutAffiliateStrips()", page)
        self.assertIn('if (activeRegion === "korea") return;', page)
        self.assertIn("layoutAffiliateStrips();", page)
        self.assertNotIn("strips.forEach(strip => { strip.hidden = filtering; });", page)
        # 미니앱에서 검증한 Travelpayouts 링크 7종 그대로 (Klook 5 + eSIM 2)
        # 2026-12-27 P0-1: 링크 7개 모두 새 창(target="_blank" rel="sponsored nofollow noopener noreferrer") + JA 는 /ja/ URL(data-ja-href)
        self.assertEqual(page.count('rel="sponsored nofollow noopener noreferrer"'), 7)
        self.assertEqual(page.count('<a class="aff-btn'), 7)
        self.assertEqual(page.count('target="_blank" rel="sponsored nofollow noopener noreferrer"'), 7)
        # href·data-ko-href·data-ja-href 가 링크마다 한 벌씩 3회씩 들어간다
        self.assertEqual(page.count("marker=810526"), 15)
        self.assertEqual(page.count("sub_id=idol-stay"), 15)
        self.assertEqual(page.count("airalo.tpx.lu"), 3)
        self.assertEqual(page.count("yesim.tpx.lu"), 3)
        self.assertEqual(len(set(re.findall(r'data-aff="([^"]+)"', page))), 7)
        # 2026-12-31 아카네 QA Part C — Klook 깨진 링크 7개(404 5 + 잘못된 도시 2)를 실제 열리는 도시 페이지로 교체:
        #   오사카 호텔 /destination/c29-osaka/3-hotel/, 도쿄 호텔 /destination/c28-tokyo/3-hotel/,
        #   오사카 교통 /destination/c29-osaka/4-transport/ (JA 라피트는 JA 오사카 교통 목록으로 폴백).
        for host in ("airalo.tpx.lu", "yesim.tpx.lu", "klook.com%2Fko%2Fdestination%2Fc29-osaka%2F3-hotel",
                     "klook.com%2Fko%2Fdestination%2Fc28-tokyo%2F3-hotel", "599-kansai-airport-namba-train-ticket-osaka",
                     "klook.com%2Fko%2Fjapan-rail%2Fkansai-airport-station%2F29-osaka",
                     "klook.com%2Fko%2Fdestination%2Fc29-osaka%2F4-transport",
                     # JA 모드용 /ja/ 링크가 data-ja-href 에 들어 있다
                     "klook.com%2Fja%2Fdestination%2Fc29-osaka%2F3-hotel", "klook.com%2Fja%2Fdestination%2Fc28-tokyo%2F3-hotel",
                     "klook.com%2Fja%2Fdestination%2Fc29-osaka%2F4-transport",
                     "klook.com%2Fja%2Fjapan-rail%2Fkansai-airport-station%2F29-osaka",
                     "airalo.com%2Fja%2Fjapan-esim", "yesim.tech%2Fja%2Fcountry%2Fjapan"):
            self.assertIn(host, page)
        # 깨진 옛 경로(404·도쿄 오연결)가 남지 않는다
        for old in ("klook.com%2Fko%2Fhotels%2Fcity%2F28-osaka", "klook.com%2Fko%2Fhotels%2Fcity%2F26-tokyo",
                    "klook.com%2Fja%2Fhotels%2Fcity%2F28-osaka", "klook.com%2Fja%2Fhotels%2Fcity%2F26-tokyo",
                    "klook.com%2Fja%2Factivity%2F599-kansai-airport-namba-train-ticket-osaka",
                    "klook.com%2Fko%2Fcity%2F28-osaka-things-to-do%2Fcate%2F1-transport",
                    "klook.com%2Fja%2Fcity%2F28-osaka-things-to-do%2Fcate%2F1-transport"):
            self.assertNotIn(old, page)
        # applyLang 이 data-ko-href / data-ja-href 를 href 로 옫기므로 모든 aff-btn 에 쌍이 있어야 한다
        self.assertEqual(page.count('data-ko-href="https://tp.media'), 5)
        self.assertEqual(page.count('data-ja-href="https://tp.media'), 5)
        # 스트립마다 KO/JA 제목·PR·고지문 + aria-label 쌍
        for kind in ("train", "esim", "hotel"):
            self.assertIn('data-aff-strip="%s"' % kind, page)
        self.assertEqual(page.count('data-aria-ja="🚄 関空 → 市内 空港特急"'), 1)
        self.assertEqual(page.count('data-aria-ja="📶 会場でも快適 · 日本eSIM"'), 1)
        self.assertEqual(page.count('data-aria-ja="🏨 満室時の予備プラン · ホテル＆パス"'), 1)
        self.assertIn('data-ja="提携リンク経由のご予約で報酬を受け取る場合があります。"', page)
        self.assertEqual(idol.public_safety_violations(page), [])

    def test_auto_toggle_keyword_marks_and_auto_card_style(self):
        ev = dict(EV, id="auto-clubdrop-1", auto=True, artist="天女神樂主催『鳴海旭生誕祭2026』",
                  tour="아메무라 라이브하우스 공식 스케줄 자동 수집",
                  detailUrl="https://www.clubdrop.jp/schedule/detail/1")
        page = self._page([ev])
        self.assertIn('class="ticket auto"', page)
        self.assertIn('data-auto="1"', page)
        # 2026-12-27 세나님 지시: 자동 수집 배지는 카드 화면에 싣지 않는다(아이돌 키워드 배지는 유지)
        self.assertNotIn('class="auto-pill"', page)
        self.assertNotIn('data-ja="自動収集"', page)
        self.assertIn('class="kw-pill"', page)
        # JA 표시(아티스트 원문)는 data-ja-html 속성에 이스케이프되어 담긴다
        self.assertIn('data-ja-html="天女神樂主催『鳴海旭&lt;mark class=&quot;kw-mark&quot;&gt;生誕&lt;/mark&gt;祭2026』"', page)
        self.assertIn('class="official-link"', page)
        self.assertIn('id="auto-toggle"', page)
        # 토글은 기본 OFF(thumb 왼쪽·회색) — 스위치 라벨은 켜는 필터 이름(엄선만/팬 제보)
        self.assertIn('role="switch" aria-checked="false" aria-pressed="false" data-auto-count="1"', page)
        self.assertIn('data-ko="엄선만" data-ja="厳選のみ"', page)
        self.assertIn('data-ko="에디터 추천" data-ja="編集部おすすめ"', page)
        self.assertIn('data-ko="팬 제보" data-ja="ファン情報"', page)
        self.assertNotIn('data-on-ja="全日程', page)
        self.assertNotIn('data-on-ko="전체 일정', page)
        # 지역 필터는 4개만(전체 지역·라이브 이벤트 주변 추천 숙소 연계 칩 없음)
        self.assertIn('data-region="osaka"', page)
        self.assertIn('data-region="other"', page)
        self.assertNotIn('data-region="nook"', page)
        self.assertNotIn('data-region="all"', page)
        self.assertEqual(idol.public_safety_violations(page), [])

    def _card(self, ev):
        av = {"id": ev["id"], "status": "na",
              "stay": {"checkin": ev["stay"]["checkin"], "checkout": ev["stay"]["checkout"],
                       "nights": ev["stay"]["nights"]},
              "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}
        return idol.render_card(ev, av, TODAY)

    def test_transit_box_is_never_rendered(self):
        # 모든 카드에서 🚇 막차·짐 박스(div.transit-box)를 그리지 않는다
        ev = dict(EV, id="ev-transit", transit="🚇 막차·짐: 미도스지선 막차 23:45~23:55")
        html = self._card(ev)
        self.assertNotIn("transit-box", html)
        self.assertNotIn("막차·짐", html)
        # 수동 카드의 이동 포인트 팁은 그대로 유지
        self.assertIn('class="access-box namba"', html)
        self.assertIn("라이브 이벤트 주변 추천 숙소 · 이동 포인트", html)

    def test_auto_and_user_cards_drop_generic_tip_box(self):
        # 자동 수집(포털·라이브하우스)·팬 제보 카드의 출처 설명·일반론 박스는 싣지 않는다
        for flags in ({"auto": True}, {"user": True}):
            ev = dict(EV, id="ev-generic", tipTitle="라이브 이벤트 주변 추천 숙소 · 이동 포인트",
                      tip="전국 아이돌 일정 포털에서 자동 수집한 일정이야. 오사카 공연은 난바 숙소에서 도보·전철로!",
                      transit="🚇 막차·짐: 미도스지선", **flags)
            html = self._card(ev)
            self.assertNotIn("access-box namba", html)
            self.assertNotIn("access-title", html)
            self.assertNotIn("전국 아이돌 일정 포털", html)
            self.assertNotIn("transit-box", html)

    def test_date_range_is_split_into_nowrap_parts(self):
        ev = dict(EV, id="ev-date", dateLabel="2026.12.31(목)–1.1(금)")
        html = self._card(ev)
        self.assertIn('<span class="nw">2026.12.31(목)</span><span class="nw">–1.1(금)</span>', html)
        single = self._card(dict(EV, id="ev-date1", dateLabel="2026.12.22(화)"))
        self.assertIn('<span class="nw">2026.12.22(화)</span>', single)

    def test_keyword_highlight_escapes_html(self):
        self.assertEqual(idol.highlight_idol_keyword("<b>IDOL</b> & LIVE"),
                         "&lt;b&gt;<mark class=\"kw-mark\">IDOL</mark>&lt;/b&gt; &amp; <mark class=\"kw-mark\">LIVE</mark>")
        self.assertFalse(idol.has_idol_keyword({"artist": "THA BLUE HERB YEAR END TOUR 2026"}))
        self.assertTrue(idol.has_idol_keyword({"artist": "Rinka 1st One-Man Tour"}))
        self.assertTrue(idol.has_idol_keyword({"artist": "年末SP ライブ"}))


class NookListingsPrivacyTests(unittest.TestCase):
    # calendar 열쇠는 테스트용 합성 이름이다(실제 호실 번호는 공개 저장소에 두지 않는다).
    ICS_MAP = {
        "cal-a": "https://www.airbnb.jp/calendar/ical/1738341041853429094.ics?t=aaa",
        "cal-b": "https://www.airbnb.jp/calendar/ical/1738345955780694881.ics?t=aaa",
        "cal-c": "https://www.airbnb.jp/calendar/ical/1738343738871886345.ics?t=aaa",
        "cal-d": "https://www.airbnb.jp/calendar/ical/1738348983031069227.ics?t=aaa",
        "cal-d2": "https://www.airbnb.jp/calendar/ical/1806245840550890923.ics?t=aaa",
        "cal-e": "https://www.airbnb.jp/calendar/ical/1738338540034444815.ics?t=aaa",
    }

    def test_public_config_exposes_no_room_numbers(self):
        import json
        raw = (ROOT / "config" / "nook_listings.json").read_text(encoding="utf-8")
        cfg = json.loads(raw)
        self.assertIsNone(idol._ROOM_NO.search(raw))
        for room in cfg["rooms"]:
            self.assertNotIn("room", room)
            self.assertNotIn("extra_calendars", room)
        self.assertNotIn('"room"', raw)
        self.assertNotIn("ics_sheet_id", cfg)

    def test_calendar_keys_resolve_from_public_listing_ids(self):
        import json
        import sync_blog_calendar as nook
        cfg = json.loads((ROOT / "config" / "nook_listings.json").read_text(encoding="utf-8"))
        got = {room["slug"]: nook.room_calendar_names(room, self.ICS_MAP) for room in cfg["rooms"]}
        self.assertEqual(got, {"balcony": ["cal-a"], "america": ["cal-b"], "paper": ["cal-c"],
                               "terrace": ["cal-d", "cal-d2"], "morning": ["cal-e"]})
        # 옛 config 처럼 room 키가 남아 있어도 그대로 동작한다.
        legacy = {"slug": "balcony", "room": "cal-a",
                  "rooms_url": "https://www.airbnb.co.kr/rooms/1738341041853429094"}
        self.assertEqual(nook.room_calendar_names(legacy, self.ICS_MAP), ["cal-a"])

    def test_load_blocked_ics_uses_roomless_config(self):
        import json
        import os
        from unittest import mock
        import sync_blog_calendar as nook
        cfg = json.loads((ROOT / "config" / "nook_listings.json").read_text(encoding="utf-8"))
        rooms = idol.load_rooms(cfg)
        with mock.patch.dict(os.environ, {"GOOGLE_SA_JSON": '{"client_email": "x"}',
                                          "ICS_SHEET_ID": "sheet"}):
            with mock.patch.object(nook, "get_token", return_value="t"), \
                 mock.patch.object(nook, "load_ics_map", return_value=self.ICS_MAP), \
                 mock.patch.object(nook, "fetch_ics", return_value="BEGIN:VCALENDAR\nEND:VCALENDAR"), \
                 mock.patch.object(nook, "parse_ics", return_value=[]):
                avail = idol.load_blocked_ics(rooms, datetime.date(2026, 12, 1), datetime.date(2027, 5, 1))
        self.assertEqual(set(avail["blocked"]), set(self.ICS_MAP))
        self.assertEqual([r["calendar"] for r in rooms], ["cal-a", "cal-b", "cal-c", "cal-d", "cal-e"])
        self.assertEqual([x["calendar"] for x in rooms[3]["extras"]], ["cal-d2"])


class LivehouseTests(unittest.TestCase):
    SAMPLE = (
        '<table><tr>'
        '<td class="" data-date="20261212">'
        '<a href="https://www.clubdrop.jp/schedule/detail/58039" '
        'class="schedule schedule_category_1 subject">アイドル好きで何がわるい</a>'
        '<a href="https://www.clubdrop.jp/schedule/detail/50528" '
        'class="schedule schedule_category_4 subject night">HIPHOP DANCE BATTLE</a>'
        '<a href="https://www.clubdrop.jp/schedule/detail/58040" '
        'class="schedule schedule_category_2 subject">MONAKA &quot;東奔西走&quot;</a>'
        '</td>'
        '<td class="empty" data-date="20261213"><span>&nbsp;</span></td>'
        '</tr></table>'
    )

    def test_parse_calendar_takes_day_links_and_skips_night(self):
        got = idol.parse_livehouse_calendar(self.SAMPLE, "clubdrop")
        self.assertEqual([g["title"] for g in got],
                         ["アイドル好きで何がわるい", 'MONAKA "東奔西走"'])
        self.assertEqual(got[0]["date"], "2026-12-12")
        self.assertEqual(got[0]["detailUrl"], "https://www.clubdrop.jp/schedule/detail/58039")
        self.assertEqual(got[0]["detailId"], "58039")

    def test_build_auto_events_dedupes_curated_past_and_same_title(self):
        curated = [
            dict(EV, id="cur-azon", cat="chika", artist="AZ-ON", start="2026-12-25", end="2026-12-25",
                 stay={"mode": "fixed", "checkin": "2026-12-25", "checkout": "2026-12-26",
                       "nights": 1, "adults": 2}),
            dict(EV, id="cur-astro", cat="chika", artist="ASTROFES 2027 -OSAKA-",
                 start="2027-01-31", end="2027-01-31",
                 stay={"mode": "fixed", "checkin": "2027-01-31", "checkout": "2027-02-01",
                       "nights": 1, "adults": 2}),
        ]
        entries = [
            {"site": "clubdrop", "date": "2026-12-25", "title": "AZ-ON pre.『遊戯祭』AZ-ONサンタ襲来編",
             "detailUrl": "https://www.clubdrop.jp/schedule/detail/1", "detailId": "1"},
            {"site": "beyond", "date": "2027-01-31", "title": "Counterfeit Killers Syndikate showcase 2027",
             "detailUrl": "https://www.beyond-osaka.jp/schedule/detail/2", "detailId": "2"},
            {"site": "clubdrop", "date": "2027-01-10", "title": "VIVID SOUND CIRCUIT",
             "detailUrl": "https://www.clubdrop.jp/schedule/detail/3", "detailId": "3"},
            {"site": "beyond", "date": "2027-01-10", "title": "VIVID SOUND CIRCUIT",
             "detailUrl": "https://www.beyond-osaka.jp/schedule/detail/4", "detailId": "4"},
            {"site": "clubdrop", "date": "2026-12-01", "title": "MONAKA",
             "detailUrl": "https://www.clubdrop.jp/schedule/detail/5", "detailId": "5"},
        ]
        now = datetime.datetime(2026, 12, 22, 10, 0, tzinfo=idol.JST)
        events, stats = idol.build_auto_events(entries, curated, TODAY, now)
        self.assertEqual([e["id"] for e in events], ["auto-clubdrop-3", "auto-beyond-2"])
        self.assertEqual(stats, {"dropped_past": 1, "dropped_curated": 1, "dropped_same": 1, "kept": 2})
        first = events[0]
        self.assertTrue(first["auto"])
        self.assertEqual(first["cat"], "chika")
        self.assertEqual(first["region"], "osaka")
        self.assertEqual(first["stay"], {"mode": "fixed", "checkin": "2027-01-10",
                                          "checkout": "2027-01-11", "nights": 1, "adults": 2})
        self.assertEqual(first["dateLabel"], "2027.1.10(일)")
        # 자동 수집 카드에는 출처 일반론 팁·막차 박스 데이터를 싣지 않는다
        self.assertNotIn("tipTitle", first)
        self.assertNotIn("tip", first)
        self.assertNotIn("transit", first)

    def test_portal_events_carry_no_generic_tip_or_transit(self):
        rec = {"date": "2027-01-10", "title": "VIVID SOUND CIRCUIT", "venue": "아메리카무라 DROP",
               "detailUrl": "https://example.test/event/1", "source": "idolgenba", "region": "osaka"}
        ev = idol._portal_to_event(rec)
        self.assertTrue(ev.get("auto"))
        self.assertNotIn("tipTitle", ev)
        self.assertNotIn("tip", ev)
        self.assertNotIn("transit", ev)

    def test_inputs_hash_never_looks_like_room_number(self):
        self.assertIsNone(idol._ROOM_NO.search(idol.inputs_hash()))

    def test_merge_events_puts_curated_first_on_same_day(self):
        auto = [{"id": "auto-1", "start": "2027-01-03", "auto": True},
                {"id": "auto-0", "start": "2027-01-01", "auto": True}]
        curated = [dict(EV, id="cur-1", start="2027-01-03"), dict(EV, id="cur-0", start="2027-01-01")]
        merged = idol.merge_events(curated, auto)
        self.assertEqual([e["id"] for e in merged], ["cur-0", "auto-0", "cur-1", "auto-1"])

    def test_gate_reads_last_generation_time(self):
        import json
        import tempfile
        from unittest import mock
        now = datetime.datetime(2026, 12, 22, 10, 0, tzinfo=idol.JST)
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "idol_availability.json")
            Path(path).write_text(json.dumps({"generatedAt": "2026-12-22T09:45:00+09:00"}), encoding="utf-8")
            with mock.patch.object(idol, "OUT_JSON", path):
                self.assertAlmostEqual(idol._gate_age_minutes(now), 15.0, places=3)
            Path(path).write_text("not json", encoding="utf-8")
            with mock.patch.object(idol, "OUT_JSON", path):
                self.assertIsNone(idol._gate_age_minutes(now))


class TokyoLivehouseTests(unittest.TestCase):
    """도쿄 지하아이돌 A급 라이브하우스 5곳(2026-12-27 확장) 오프라인 파서·분류 검증."""

    ZIRCO = (
        '<table><tr>'
        '<td class="" data-date="20261230">'
        '<a href="https://www.zirco-tokyo.jp/schedule/detail/54330" '
        'class="schedule schedule_category_2 subject unfinished">BRIGHT FUTURE IDOL Vol.16</a>'
        '</td><td class="empty" data-date="20261231"><span>&nbsp;</span></td>'
        '</tr></table>'
    )
    DESEO = (
        '<h2>2026.12 Live Schedule</h2>'
        '<article class="schedule-box"><h3>12/1(TUE)</h3><section class="schedule-inner">'
        '<section class="sched-width-100"><h4><img alt="night" /><span class="title">'
        'Sophià la Mode定期公演『Three à la Mode』</span></h4>'
        '<p>Sophià la Mode/Bunny La Crew/未完成パズル</p>'
        '<p class="schedule-detail">Open/Start:18:30/19:00<br />\n'
        'Ticket:adv 前方 3,500YEN/一般 1,500YEN/door +500YEN<br />\n'
        '<a href="https://t-dv.com/three" target="_blank">https://t-dv.com/three</a></p>'
        '</section></section></article>'
        '<article class="schedule-box"><h3>12/9(WED)</h3><section class="schedule-inner">'
        '<section class="sched-width-100"><h4><img alt="all night" /><span class="title">'
        '長男生誕〜オトナのお誕生日会〜</span></h4>'
        '<p>Daisy745</p><p class="schedule-detail">Open/Start:23:30/0:00<br />\n'
        'Ticket:adv 4,000YEN/door 4,500YEN<br />\n'
        '<a href="https://livepocket.jp/e/0mczb">https://livepocket.jp/e/0mczb</a></p>'
        '</section></section></article>'
        '<article class="schedule-box"><h3>12/12(SAT)</h3><h4><span class="title">HALL RENTAL</span></h4>'
        '<p></p><p class="schedule-detail">Open/Start:10:00/10:00</p></article>'
    )
    CREATO = (
        '<dl id="callenderDate"><dt class="ox_Month">12</dt><dd class="ox_Year">December 2026</dd></dl>'
        '<div id="callender"><ul id="dayTile">'
        '<li class="exMonth"><div class="ox_Day">30</div></li>'
        '<li><div class="ox_Day">5</div><p class="note">'
        '<a href="#"></a>'
        '<a href="/schedule/events/index.html?r=20642">ポラリスマイル初舞台記念！ぬかどこライブ</a>'
        '</p></li>'
        '<li><div class="ox_Day">9</div><p class="note">'
        '<a href="/schedule/events/index.html?r=22225">コングラッチェ！12月定期公演</a></p></li>'
        '</ul></div>'
    )
    CREATO_DETAIL = (
        '<div id="infoDate"><div class="ox_Date Weekend">12.5</div></div>'
        '<div id="infoBody"><h2>ポラリスマイル初舞台記念！ぬかどこライブ</h2>'
        '<p class="performer">\nポラリスマイル / iCON! / UPローチ\n</p>'
        '<div class="timeTable"><p class="evOpen">12:30</p><p class="evStart">13:00</p></div>'
        '<p class="tiketPrice">\n前方：\\6,000 / 一般：\\1,000 / + drink（¥700）</p>'
        '<p class="tiketInfo"><a href="https://ticketdive.com/event/C4y5" target="_blank">'
        'チケットの購入はこちらから（外部リンク）</a></p></div>'
    )
    REVOICE = (
        '<div class="schedule-ym"><strong>2026-12</strong></div>'
        '<div class="schedule-date-wrap">'
        '<time class="schedule-date" datetime="2026-12-03">12.3<span>Thu</span></time>'
        '<div class="schedule-date-box"><dl class="schedule-list">'
        '<dt><a href="https://re-voice.tokyo/schedule/post-7227/"><img src="x.jpg" alt=""></a></dt>'
        '<dd><a href="https://re-voice.tokyo/schedule/post-7227/">空音くるみ生誕祭2026</a>'
        '<p>OPEN 19:00 / START 19:30</p>'
        '<p>チケット料金<br>優先入場 ¥7,000 / 一般 ¥2,000</p></dd>'
        '<dt><a href="https://re-voice.tokyo/schedule/post-7219/"><img src="y.jpg" alt=""></a></dt>'
        '<dd><a href="https://re-voice.tokyo/schedule/post-7219/">IDOL SODA Stream!!</a>'
        '<p>OPEN 11:45 / START 12:00</p>'
        '<p>チケット料金<br>前方 4,000円 / 一般 2,000円</p></dd>'
        '</dl></div></div>'
    )
    REVOICE_DETAIL = (
        '<h1 class="section-lv2-title">空音くるみ生誕祭2026</h1>'
        '<dl class="schedule-single-list">'
        '<dt>出演</dt><dd>彗星♩dropTune°</dd>'
        '<dt>開場 / 開演</dt><dd>19:00 / 19:30</dd>'
        '<dt>チケット料金</dt><dd>優先入場 ¥7,000 / 一般 ¥2,000</dd>'
        '<dt>INFO</dt><dd><div class="gl-post-content"><p>'
        '<a href="https://ticketdive.com/event/kurumi-sorane">https://ticketdive.com/event/kurumi-sorane</a>'
        '</p></div></dd></dl>'
    )

    def test_zirco_uses_bassontop_calendar(self):
        site = idol.LIVEHOUSE_BY_KEY["zirco"]
        self.assertEqual((site["region"], site["parser"]), ("tokyo", "bassontop"))
        got = idol.parse_livehouse_month(self.ZIRCO, 2026, 12, site, "https://www.zirco-tokyo.jp/schedule/calendar/2026/12/")
        self.assertEqual([(g["date"], g["title"], g["detailId"]) for g in got],
                         [("2026-12-30", "BRIGHT FUTURE IDOL Vol.16", "54330")])

    def test_deseo_month_parses_lineup_time_price_tickets_and_midnight(self):
        site = idol.LIVEHOUSE_BY_KEY["deseo"]
        self.assertEqual(site.get("detail_mode"), "month")
        got = idol.parse_livehouse_month(self.DESEO, 2026, 12, site, "http://www.deseo.co.jp/schedule/2026-12")
        self.assertEqual([g["title"] for g in got],
                         ["Sophià la Mode定期公演『Three à la Mode』", "長男生誕〜オトナのお誕生日会〜"])
        first = got[0]
        self.assertEqual(first["date"], "2026-12-01")
        self.assertEqual(first["detailUrl"], "http://www.deseo.co.jp/schedule/2026-12")
        d = first["detail"]
        self.assertEqual(d["lineup"], ["Sophià la Mode", "Bunny La Crew", "未完成パズル"])
        self.assertEqual((d["openTime"], d["startTime"]), ("18:30", "19:00"))
        self.assertIn("3,500YEN", d["price"])
        self.assertEqual(d["ticketLinks"][0]["label"], "TicketDive")
        # 자정을 넘긴 all night 공연: START 0:00 → 24:00 (날짜는 12/9 그대로)
        mid = got[1]["detail"]
        self.assertEqual((got[1]["date"], mid["openTime"], mid["startTime"]), ("2026-12-09", "23:30", "24:00"))
        self.assertEqual(mid["ticketLinks"][0]["label"], "LivePocket")
        # HALL RENTAL 은 공연이 아니므로 뺴다
        self.assertNotIn("HALL RENTAL", [g["title"] for g in got])
        # 다른 달 페이지를 돌려받으면(헤더 불일치) 빈 목록
        self.assertEqual(idol.parse_livehouse_month(self.DESEO, 2027, 3, site, "u"), [])

    def test_creato_selene_month_and_detail(self):
        for key, base, href_prefix in (("creato", "https://www.creato.bz", "/schedule/"),
                                       ("selene", "https://www.selene.studio", "/hall/schedule/")):
            site = idol.LIVEHOUSE_BY_KEY[key]
            self.assertEqual((site["region"], site["parser"]), ("tokyo", "creato"))
            html = self.CREATO.replace('href="/schedule/', 'href="%s' % href_prefix)
            got = idol.parse_livehouse_month(html, 2026, 12, site, "u")
            self.assertEqual([(g["date"], g["title"], g["detailId"]) for g in got],
                             [("2026-12-05", "ポラリスマイル初舞台記念！ぬかどこライブ", "20642"),
                              ("2026-12-09", "コングラッチェ！12月定期公演", "22225")])
            self.assertTrue(got[0]["detailUrl"].startswith(base + href_prefix), got[0]["detailUrl"])
            # 이 CMS 는 없는 먼 달 요청에 이번 달 페이지를 돌려준다 → 헤더 달이 다르면 받지 않는다
            self.assertEqual(idol.parse_livehouse_month(html, 2027, 2, site, "u"), [])
        d = idol.parse_creato_detail(self.CREATO_DETAIL)
        self.assertEqual(d["lineup"], ["ポラリスマイル", "iCON!", "UPローチ"])
        self.assertEqual((d["openTime"], d["startTime"]), ("12:30", "13:00"))
        self.assertEqual(d["price"], "前方：¥6,000 / 一般：¥1,000 / + drink（¥700）")
        self.assertEqual(d["ticketLinks"], [{"label": "TicketDive", "url": "https://ticketdive.com/event/C4y5"}])

    def test_revoice_month_and_detail(self):
        site = idol.LIVEHOUSE_BY_KEY["revoice"]
        self.assertEqual((site["region"], site["parser"]), ("tokyo", "revoice"))
        got = idol.parse_livehouse_month(self.REVOICE, 2026, 12, site, "u")
        self.assertEqual([(g["date"], g["detailId"], g["detail"]["openTime"], g["detail"]["startTime"])
                          for g in got],
                         [("2026-12-03", "7227", "19:00", "19:30"), ("2026-12-03", "7219", "11:45", "12:00")])
        self.assertEqual(got[0]["detailUrl"], "https://re-voice.tokyo/schedule/post-7227/")
        self.assertIn("7,000", got[0]["detail"]["price"])
        d = idol.parse_revoice_detail(self.REVOICE_DETAIL)
        self.assertEqual(d["lineup"], ["彗星♩dropTune°"])
        self.assertEqual((d["openTime"], d["startTime"]), ("19:00", "19:30"))
        self.assertEqual(d["price"], "優先入場 ¥7,000 / 一般 ¥2,000")
        self.assertEqual(d["ticketLinks"], [{"label": "TicketDive", "url": "https://ticketdive.com/event/kurumi-sorane"}])

    def test_build_auto_events_tokyo_region_nook_and_search(self):
        entries = [
            {"site": "zirco", "date": "2026-12-30", "title": "BRIGHT FUTURE IDOL Vol.16",
             "detailUrl": "https://www.zirco-tokyo.jp/schedule/detail/54330", "detailId": "54330"},
            {"site": "deseo", "date": "2026-12-30", "title": "DESEO 年末スペシャル",
             "detailUrl": "http://www.deseo.co.jp/schedule/2026-12", "detailId": "deseohash1",
             # 2026-12-30 QA: 'B' 는 '/' 분리 조각 정크(ROUND15_NON_TEAM_JUNK)라 픽스처 라인업을 실제 팀명 모양으로.
             "detail": {"lineup": ["ALPHA", "BETA"], "openTime": "18:30", "startTime": "19:00", "timeText": "",
                        "price": "adv 3,000YEN", "ticketLinks": [{"label": "TicketDive", "url": "https://t-dv.com/x"}],
                        "goodsPrices": []}},
            {"site": "creato", "date": "2026-12-31", "title": "CreAto カウントダウン",
             "detailUrl": "https://www.creato.bz/schedule/events/index.html?r=99999", "detailId": "99999"},
        ]
        today = datetime.date(2026, 12, 27)
        events, stats = idol.build_auto_events(entries, [], today,
                                               datetime.datetime(2026, 12, 27, 13, 0, tzinfo=idol.JST))
        self.assertEqual(stats["kept"], 3)
        for ev in events:
            self.assertEqual(ev["region"], "tokyo")
            self.assertEqual(ev["regionLabel"], "도쿄·요코하마")
            self.assertFalse(ev["nook"])            # 난바 연계 배지가 붙지 않는다
            self.assertNotIn("osaka", ev["search"])
            self.assertIn("tokyo", ev["search"])
            self.assertIn("venueJa", ev)
            self.assertIn("tourJa", ev)
            self.assertIn(idol.airbnb_search_query(ev),
                          ("Shinjuku--Tokyo--Japan", "Shibuya--Tokyo--Japan", "Tokyo--Japan"))
        self.assertEqual(idol.planner_region_pair(events[0]), ("도쿄·요코하마", "東京・横浜"))
        deseo = next(e for e in events if e["sourceSite"] == "deseo")
        self.assertEqual(deseo["time"], "OPEN 18:30 / START 19:00")
        self.assertEqual(deseo["lineup"], ["ALPHA", "BETA"])
        self.assertTrue(deseo.get("detailParsed"))
        z = next(e for e in events if e["sourceSite"] == "zirco")
        self.assertEqual(z["venue"], "신주쿠 Zirco Tokyo")
        self.assertEqual(z["venueJa"], "新宿Zirco Tokyo")
        self.assertEqual(z["venueQuery"], "新宿Zirco Tokyo")

    def test_osaka_livehouse_still_nook_true(self):
        entries = [{"site": "clubdrop", "date": "2026-12-30", "title": "アイドル忘年会",
                    "detailUrl": "https://www.clubdrop.jp/schedule/detail/1", "detailId": "1"}]
        events, _ = idol.build_auto_events(entries, [], datetime.date(2026, 12, 27),
                                           datetime.datetime.now(idol.JST))
        self.assertEqual(events[0]["region"], "osaka")
        self.assertTrue(events[0]["nook"])
        self.assertIn("osaka", events[0]["search"])
        self.assertNotIn("venueQuery", events[0])

    def test_venue_key_merges_tokyo_official_and_portal_spellings(self):
        pairs = [
            ("신주쿠 Zirco Tokyo", "Zirco Tokyo"),
            ("시부야 DESEO", "SHIBUYA DESEO"),
            ("에비스 CreAto", "恵比寿CreAto"),
            ("시로카네다카나와 SELENE b2", "白金高輪SELENE b2"),
            ("이케부쿠로 Re:voice", "池袋リヴォイス 東京都豊島区池袋2-12-9 広瀬ビルB1"),
            ("이케부쿠로 Re:voice", "池袋Re:Voice"),
        ]
        for a, b in pairs:
            self.assertEqual(idol._venue_key(a), idol._venue_key(b), (a, b))

    def test_midnight_start_and_ticket_links_helper(self):
        self.assertEqual(idol._midnight_start("23:30", "00:00"), "24:00")
        self.assertEqual(idol._midnight_start("18:30", "00:00"), "00:00")
        links = idol._livehouse_ticket_links(
            '<a href="https://t-dv.com/a">x</a><a href="https://twitter.com/x">t</a>'
            '<a href="https://www.deseo.co.jp/schedule/2026-12">m</a><a href="https://t-dv.com/a">dup</a>')
        self.assertEqual(links, [{"label": "TicketDive", "url": "https://t-dv.com/a"}])


class VenueMapTests(unittest.TestCase):
    """회장 → Google Maps 검색 링크(주소 우선 · 없으면 회장명+지역 · 지도 불가 항목은 생략)."""

    def _query(self, url):
        from urllib.parse import unquote
        self.assertTrue(url.startswith("https://www.google.com/maps/search/?api=1&query="), url)
        return unquote(url.split("query=", 1)[1])

    def test_master_venue_uses_address_plus_name(self):
        q = self._query(idol.venue_map_url("아메리카무라 DROP", "osaka"))
        self.assertIn("大阪市中央区西心斎橋2-18-9", q)
        self.assertIn("アメリカ村 DROP", q)
        q = self._query(idol.venue_map_url("교세라돔 오사카", "osaka"))
        self.assertIn("大阪市西区千代崎3-中2-1", q)
        self.assertIn("京セラドーム大阪", q)

    def test_unknown_venue_falls_back_to_name_and_region(self):
        self.assertEqual(self._query(idol.venue_map_url("梅田amHALL", "osaka")), "梅田amHALL 大阪")
        self.assertEqual(self._query(idol.venue_map_url("神戸Harbor Studio", "kobe")), "神戸Harbor Studio 兵庫")
        # 이벤트 분류가 틀려도 회장 이름의 지역 단서를 우선한다
        self.assertEqual(self._query(idol.venue_map_url("原宿AF GALLERY", "osaka")), "原宿AF GALLERY 東京")
        self.assertEqual(self._query(idol.venue_map_url("秋葉原ハンドレッド2", "osaka")), "秋葉原ハンドレッド2 東京")
        # 주소 자체가 회장 문자열이면 그대로
        self.assertEqual(self._query(idol.venue_map_url("大阪府大阪市浪速区元町1-2-2", "kobe")),
                         "大阪府大阪市浪速区元町1-2-2")

    def test_unmappable_venues_are_skipped(self):
        for venue, region in (
            ("회장 미확인", "osaka"),
            ("大阪・心斎橋付近", "osaka"),
            ("大阪・心斎橋 ※会場詳細は参加者のみにお知らせいたします。", "osaka"),
            ("!_大阪府内某所", "osaka"),
            ("なんば付近（参加者にのみ連絡）", "osaka"),
            ("고베 (세부 공연장 추후 발표)", "kobe"),
            ("아메리카무라 BEYOND 외", "osaka"),
            ("DROP · FANJ twice · BEYOND", "osaka"),
            ("JANUS · MUSE · SOMA · CLAPPER", "osaka"),
            ("스위파라 우메다점 등 전국 10점", "osaka"),
            ("타워레코드 카페 (오사카/이케부쿠로)", "osaka"),
            ("", "osaka"),
        ):
            self.assertEqual(idol.venue_map_url(venue, region), "", venue)

    def test_card_and_event_info_carry_map_chip(self):
        template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        ev = dict(EV, venue="교세라돔 오사카")
        av = [{"id": ev["id"], "status": "na",
               "stay": {"checkin": ev["stay"]["checkin"], "checkout": ev["stay"]["checkout"],
                        "nights": ev["stay"]["nights"]},
               "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}]
        page = idol.render_page(template, [ev], av, TODAY, "2026-12-22 10:00 JST")
        self.assertIn('class="venue-map-link meta-map"', page)
        self.assertIn('target="_blank" rel="noopener noreferrer"', page)
        self.assertIn('data-ko="📍 지도" data-ja="🗺️ Googleマップ"', page)
        self.assertIn("api=1&amp;query=", page)
        # 2026-12-31: 상세 회장 줄의 Googleマップ 칩 제거 — 카드 장소 줄 1곳에만 남는다(전 카드 공통).
        self.assertEqual(page.count('class="venue-map-link'), 1)  # 카드 장소 줄만

        ev2 = dict(EV, venue="회장 미확인")
        av2 = [dict(av[0], id=ev2["id"])]
        page2 = idol.render_page(template, [ev2], av2, TODAY, "2026-12-22 10:00 JST")
        self.assertNotIn('class="venue-map-link', page2)
        self.assertNotIn("google.com/maps", page2)


class PreservedAvailabilityTests(unittest.TestCase):
    """GOOGLE_SA_JSON 없는 수동 배포에서 csv 강등 없이 직전 빈방을 보존한다."""

    def test_preserves_previous_room_status_and_marks_new_events_unknown(self):
        prev_doc = {
            "source": "ics",
            "sourceWindow": {"from": "2026-12-22", "to": "2027-04-27"},
            "events": [{
                "id": "ev-1",
                "stay": {"checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1},
                "status": "open", "freeCount": 1,
                "freeRooms": [{"slug": "balcony", "bookingUrl": "https://www.airbnb.co.kr/rooms/101?check_in=2027-01-03&check_out=2027-01-04&adults=2"}],
                "bookingUrl": "https://www.airbnb.co.kr/rooms/101?check_in=2027-01-03&check_out=2027-01-04&adults=2",
            }],
        }
        new_ev = dict(EV, id="ev-new")
        moved_ev = dict(EV, id="ev-1-moved", stay={"mode": "fixed", "checkin": "2027-02-03",
                                                       "checkout": "2027-02-04", "nights": 1, "adults": 2})
        non_nook = dict(EV, id="ev-na", region="tokyo", nook=False)
        avail = idol.build_availability_preserved([EV, new_ev, moved_ev, non_nook], ROOMS, TODAY, prev_doc)
        by_id = {a["id"]: a for a in avail}
        self.assertEqual(by_id["ev-1"]["status"], "open")
        self.assertEqual(by_id["ev-1"]["freeCount"], 1)
        self.assertEqual(by_id["ev-1"]["freeRooms"][0]["slug"], "balcony")
        self.assertEqual(by_id["ev-new"]["status"], "unknown")
        self.assertEqual(by_id["ev-1-moved"]["status"], "unknown")
        self.assertEqual(by_id["ev-na"]["status"], "na")
        self.assertTrue(by_id["ev-1"]["nearbySearchUrl"].startswith("https://www.airbnb.co.kr/s/"))

    def test_stale_cached_record_for_changed_dates_is_not_reused(self):
        prev_doc = {"events": [{"id": "ev-1",
                              "stay": {"checkin": "2027-01-01", "checkout": "2027-01-02", "nights": 1},
                              "status": "open", "freeCount": 2}]}
        avail = idol.build_availability_preserved([EV], ROOMS, TODAY, prev_doc)
        self.assertEqual(avail[0]["status"], "unknown")
        self.assertNotIn("freeCount", avail[0])


class QuickFilterCalendarTests(unittest.TestCase):
    """오늘/이번 주말 빠른 필터(data-start·data-end) + 카드별 캘린더 저장 데이터."""

    def _page(self, events):
        template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        av = [{"id": ev["id"], "status": "na",
               "stay": {"checkin": ev["stay"]["checkin"], "checkout": ev["stay"]["checkout"],
                        "nights": ev["stay"]["nights"]},
               "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"} for ev in events]
        return idol.render_page(template, events, av, TODAY, "2026-12-22 10:00 JST")

    def test_template_has_today_and_weekend_quick_filters(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn('id="quick-filters"', tpl)
        self.assertIn('data-quick="today" aria-pressed="false" data-ko="오늘" data-ja="今日"', tpl)
        self.assertIn('data-quick="weekend" aria-pressed="false" data-ko="이번 주말" data-ja="今週末"', tpl)
        # 다른 필터와 AND 결합, 재클릭 해제
        self.assertIn("quickMatches(card.dataset.start, card.dataset.end, activeQuick, Date.now())", tpl)
        self.assertIn('activeQuick = activeQuick === chip.dataset.quick ? "" : chip.dataset.quick;', tpl)
        self.assertIn("if (!quickMatches(card.dataset.start, card.dataset.end, activeQuick, Date.now())) return false;", tpl)
        # 공개 안전 가드(iCal 흔적)는 그대로 — iCal 헤더 문자열이 템플릿에 그대로 박히면 안 된다.
        self.assertEqual(idol.public_safety_violations(tpl), [])
        self.assertNotIn("BEGIN:VCALENDAR", tpl)

    def test_template_has_calendar_export_button(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn(".btn-ics {", tpl)
        self.assertIn("function buildIcsText", tpl)
        self.assertIn('"BEGIN:" + "VCALENDAR"', tpl)
        self.assertIn('".i" + "cs"', tpl)
        self.assertIn("[data-ics-save]", tpl)
        self.assertIn("text/calendar", tpl)
        self.assertIn("VALUE=DATE:", tpl)

    def test_ics_timed_single_day_is_utc(self):
        s = idol.ics_schedule(dict(EV))  # 2027-01-03 18:00 JST
        self.assertEqual(s, {"allday": False, "dtstart": "20270103T090000Z", "dtend": "20270103T110000Z"})

    def test_ics_prefers_start_time_over_open_time(self):
        ev = dict(EV, start="2026-12-23", end="2026-12-23", time="OPEN 17:00 / START 17:30",
                  openTime="17:00", startTime="17:30")
        s = idol.ics_schedule(ev)
        self.assertEqual((s["dtstart"], s["dtend"], s["allday"]),
                         ("20261223T083000Z", "20261223T103000Z", False))

    def test_ics_past_midnight_start_time_spills_to_next_day(self):
        ev = dict(EV, start="2026-12-31", end="2026-12-31", time="OPEN 26:20 / START 26:30",
                  openTime="26:20", startTime="26:30")
        s = idol.ics_schedule(ev)
        self.assertEqual((s["dtstart"], s["dtend"]), ("20261231T173000Z", "20261231T193000Z"))

    def test_ics_date_only_event_is_all_day_with_exclusive_end(self):
        ev = dict(EV, start="2026-12-01", end="2026-12-25", time="운영시간 내 상시",
                  openTime=None, startTime=None, timeText=None)
        self.assertEqual(idol.ics_schedule(ev),
                         {"allday": True, "dtstart": "20261201", "dtend": "20261226"})
        single = dict(ev, start="2027-01-03", end="2027-01-03", time="공식 안내 확인")
        self.assertEqual(idol.ics_schedule(single),
                         {"allday": True, "dtstart": "20270103", "dtend": "20270104"})

    def test_ics_multiday_event_is_all_day_range(self):
        # 여러 날 공연은 시각이 있어도 첫날 시작~막날 종료를 시각 하나로 잇지 않는다 —
        # 종일(DATE) 범위로 적고, 회차별 시간은 설명의 시간 줄을 본다.
        ev = dict(EV, start="2027-01-30", end="2027-01-31", time="토 17:00 / 일 16:00",
                  openTime=None, startTime=None, timeText=None)
        s = idol.ics_schedule(ev)
        self.assertEqual(s, {"allday": True, "dtstart": "20270130", "dtend": "20270201"})
        # 같은 날 안의 두 파트(1부·2부)는 기존대로 시각 일정
        two = dict(EV, start="2027-01-09", end="2027-01-09",
                   time="1부 OPEN 12:00 / START 12:30 · 2부 OPEN 17:30 / START 18:00",
                   timeText="1부 OPEN 12:00 / START 12:30 · 2부 OPEN 17:30 / START 18:00",
                   openTime=None, startTime=None)
        s2 = idol.ics_schedule(two)
        self.assertEqual((s2["dtstart"], s2["dtend"], s2["allday"]),
                         ("20270109T033000Z", "20270109T110000Z", False))

    def test_ics_opening_hours_range_is_all_day(self):
        ev = dict(EV, start="2026-12-02", end="2026-12-25", time="11:00–21:00",
                  openTime=None, startTime=None, timeText=None)
        # 기간 행사(팝업·박람회)는 종일 범위로 적는다(DTEND = 마지막 날 다음 날)
        self.assertEqual(idol.ics_schedule(ev),
                         {"allday": True, "dtstart": "20261202", "dtend": "20261226"})

    def test_ics_description_notes_for_estimated_end_and_multiday(self):
        # 종료 시각이 데이터에 없으면 기본 2시간 추정임을 설명에 밝힌다(KO/JA 각자 자기 언어만).
        est = dict(EV, openTime=None, startTime=None, time="OPEN 17:00 / START 17:30", timeText="")
        tx = idol._ics_localized(est)
        self.assertIn("종료 시각 미정(임시 2시간) — 공식 안내 확인", tx["desc_ko"])
        self.assertIn("終了時刻未定（仮2時間）— 公式案内確認", tx["desc_ja"])
        self.assertFalse(idol.has_ja(tx["desc_ko"]), tx["desc_ko"])
        self.assertFalse(idol.has_ko(tx["desc_ja"]), tx["desc_ja"])
        # 종료 시각이 데이터에 직접 있으면 그 메모를 붙이지 않는다
        known = dict(EV, openTime=None, startTime=None, time="OPEN 17:00 / START 17:30 CLOSE 20:00", timeText="")
        tx2 = idol._ics_localized(known)
        self.assertNotIn("종료 시각 미정", tx2["desc_ko"])
        # 여러 날 공연 → 종일 일정 안내
        multi = dict(EV, start="2027-01-30", end="2027-01-31", time="토 17:00 / 일 16:00",
                     openTime=None, startTime=None, timeText=None)
        tx3 = idol._ics_localized(multi)
        self.assertIn("여러 날 공연", tx3["desc_ko"])
        self.assertIn("複数日公演", tx3["desc_ja"])
        self.assertNotIn("종료 시각 미정", tx3["desc_ko"])
        self.assertFalse(idol.has_ja(tx3["desc_ko"]), tx3["desc_ko"])
        self.assertFalse(idol.has_ko(tx3["desc_ja"]), tx3["desc_ja"])

    def test_render_card_exposes_filter_dates_and_calendar_data(self):
        ev = dict(EV, start="2027-01-03", end="2027-01-03", venue="교세라돔 오사카", region="osaka")
        page = self._page([ev])
        self.assertIn('data-start="2027-01-03" data-end="2027-01-03"', page)
        self.assertIn('data-ics-start="20270103T090000Z"', page)
        self.assertIn('data-ics-end="20270103T110000Z"', page)
        self.assertIn('data-ics-allday="0"', page)
        self.assertIn('data-ics-title-ko="ARTIST — TOUR"', page)
        self.assertIn('data-ics-loc-ko="교세라돔 오사카"', page)
        self.assertIn('class="btn-ics"', page)
        self.assertIn('data-ics-save="ev-1"', page)
        self.assertIn('data-ko="📅 캘린더" data-ja="📅 カレンダー"', page)
        self.assertIn("🔗 지도", page)
        self.assertIn("google.com/maps", page)
        self.assertEqual(idol.public_safety_violations(page), [])

    def test_calendar_texts_are_language_pure_and_complete(self):
        import json
        events = []
        for path in (idol.EVENTS_PATH, idol.AUTO_EVENTS_PATH, idol.PORTAL_PATH):
            events.extend(json.loads(Path(path).read_text(encoding="utf-8")).get("events") or [])
        self.assertGreater(len(events), 100)
        for ev in events:
            tx = idol._ics_localized(ev)
            self.assertFalse(idol.has_ja(tx["title_ko"]), ev["id"])
            self.assertFalse(idol.has_ja(tx["loc_ko"]), ev["id"])
            self.assertFalse(idol.has_ja(tx["desc_ko"]), ev["id"])
            self.assertFalse(idol.has_ko(tx["title_ja"]), ev["id"])
            self.assertFalse(idol.has_ko(tx["loc_ja"]), ev["id"])
            self.assertFalse(idol.has_ko(tx["desc_ja"]), ev["id"])
            if tx["title_ko"]:
                self.assertIn(tx["title_ko"], tx["desc_ko"])
            if tx["loc_ko"]:
                self.assertIn(tx["loc_ko"], tx["desc_ko"])
            if [a for a in (ev.get("lineup") or []) if str(a).strip()]:
                self.assertIn("출연", tx["desc_ko"])
                self.assertIn("出演", tx["desc_ja"])
            url = idol.venue_map_url(ev.get("venue") or "", ev.get("region"), ev.get("city") or "",
                                     ev.get("venueQuery") or "")
            if url:
                self.assertIn(url, tx["desc_ko"])
                self.assertIn(url, tx["desc_ja"])

    def test_built_page_has_calendar_data_on_every_card(self):
        page = _full_page()
        cards = re.findall(r'<article class="ticket[^"]*"[^>]*>', page)
        self.assertGreater(len(cards), 0)
        self.assertEqual(page.count('data-ics-save="'), len(cards))
        self.assertEqual(page.count('class="btn-ics"'), len(cards))
        for tag in cards:
            for attr in ('data-start="', 'data-end="', 'data-ics-start="', 'data-ics-end="',
                         'data-ics-allday="', 'data-ics-title-ko="', 'data-ics-title-ja="',
                         'data-ics-loc-ko="', 'data-ics-loc-ja="', 'data-ics-desc-ko="',
                         'data-ics-desc-ja="'):
                self.assertIn(attr, tag)
        self.assertIn('id="quick-filters"', page)
        self.assertIn('data-quick="weekend"', page)
        self.assertEqual(idol.public_safety_violations(page), [])


class KoreaPilotTests(unittest.TestCase):
    """🇰🇷 서울·부산 K-POP 시범 탭 — 데이터 계약·필터 칩·na 처리·언어 분리·모바일 겹침 가드."""

    def setUp(self):
        import json
        self.doc = json.loads((ROOT / "data" / "idol_korea_events.json").read_text(encoding="utf-8"))
        self.events = self.doc["events"]
        self.template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")

    def _page(self, events):
        av = [{"id": ev["id"], "status": "na",
               "stay": {"checkin": ev["stay"]["checkin"], "checkout": ev["stay"]["checkout"],
                        "nights": ev["stay"]["nights"]},
               "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"} for ev in events]
        return idol.render_page(self.template, events, av, TODAY, "2026-12-22 10:00 JST")

    def test_korea_events_data_contract(self):
        self.assertGreaterEqual(len(self.events), 12)
        self.assertLessEqual(len(self.events), 20)
        ids = [e["id"] for e in self.events]
        self.assertEqual(len(ids), len(set(ids)))
        for ev in self.events:
            for key in ("id", "cat", "region", "regionLabel", "artist", "venue", "start", "end",
                        "dateLabel", "ticketLinks", "stay", "searchQuery", "search"):
                self.assertIn(key, ev, ev.get("id"))
            self.assertEqual(ev["region"], "korea")
            self.assertEqual(ev["cat"], "kpop")
            self.assertFalse(ev["nook"])
            self.assertIn(ev["regionLabel"], ("서울", "부산"))
            self.assertGreaterEqual(ev["start"], "2026-12-22")
            self.assertLessEqual(ev["end"], "2027-03-31")
            self.assertLessEqual(ev["start"], ev["end"])
            links = ev["ticketLinks"]
            self.assertTrue(links, ev["id"])
            self.assertTrue(str(links[0].get("url") or "").startswith("https://"), ev["id"])
            ci, co, nights, _ = idol.resolve_stay(ev, TODAY)
            self.assertEqual((co - ci).days, nights)
        self.assertEqual(idol.public_safety_violations(json.dumps(self.doc, ensure_ascii=False)), [])

    def test_region_filter_has_korea_chip_and_labels(self):
        self.assertIn('data-region="korea"', self.template)
        self.assertIn('data-ko="🇰🇷 서울·부산" data-ja="🇰🇷 ソウル・釜山"', self.template)
        self.assertIn('korea: "🇰🇷 서울·부산"', self.template)
        self.assertIn('korea: "🇰🇷 ソウル・釜山"', self.template)
        # JA 표시에서 지역 필(region-pill)이 한글로 남지 않게 서울·부산도 번역표에 있다
        self.assertIn('"서울": "ソウル"', self.template)
        self.assertIn('"부산": "釜山"', self.template)

    def test_availability_is_na_and_no_namba_buttons(self):
        ev = self.events[0]
        rooms = [{"slug": "balcony", "label": "x", "short": "x", "url": "https://www.airbnb.co.kr/rooms/1",
                  "calendar": "c1", "extras": []}]
        av = idol.build_availability([ev], rooms, "ics", {"blocked": {}}, TODAY)
        self.assertEqual(av[0]["status"], "na")
        # 서울(ev[0]) 카드는 난바가 아니라 서울 도시 Airbnb 검색으로 연결한다
        self.assertIn("/s/Seoul--South-Korea/homes", av[0]["nearbySearchUrl"])
        self.assertNotIn("Namba", av[0]["nearbySearchUrl"])
        self.assertNotIn("Osaka", av[0]["nearbySearchUrl"])
        page = idol.render_page(self.template, [ev], av, TODAY, "2026-12-22 10:00 JST")
        card = re.search(r'<article[^>]*data-id="%s".*?</article>' % re.escape(ev["id"]), page, re.S).group(0)
        self.assertIn('data-region="korea"', card)
        self.assertIn('data-nook="0"', card)
        # 라이브 이벤트 주변 추천 숙소(누쿠하우스) 직링크·빈방 블록은 없다
        self.assertNotIn("nook-direct", card)
        self.assertNotIn("nook-status", card)
        self.assertNotIn("연동 숙박", card)
        self.assertNotIn("첫날 1박", card)
        self.assertIn('class="btn-ticket"', card)
        self.assertIn(ev["ticketLinks"][0]["url"], card)
        self.assertIn('class="btn-ics"', card)
        self.assertIn('class="venue-map-link meta-map"', card)
        self.assertIn("google.com/maps/search/?api=1", card)
        self.assertIn('data-ko="🎫 티켓 예매" data-ja="🎫 チケット予約"', card)
        # 그 도시(서울) Airbnb 검색 버튼은 둔다 — 난바·누쿠하우스 혼입 0
        m = re.search(r'<a class="btn-airbnb" href="([^"]+)"[^>]*>', card)
        self.assertTrue(m)
        self.assertIn("Seoul--South-Korea", m.group(1))
        self.assertNotIn("Namba", m.group(1))
        self.assertNotIn("Osaka", m.group(1))

    def test_korea_cards_are_language_pure(self):
        for ev in self.events:
            tx = idol._ics_localized(ev)
            self.assertFalse(idol.has_ja(tx["title_ko"]), ev["id"])
            self.assertFalse(idol.has_ja(tx["loc_ko"]), ev["id"])
            self.assertFalse(idol.has_ja(tx["desc_ko"]), ev["id"])
            self.assertFalse(idol.has_ko(tx["title_ja"]), ev["id"])
            self.assertFalse(idol.has_ko(tx["loc_ja"]), ev["id"])
            self.assertFalse(idol.has_ko(tx["desc_ja"]), ev["id"])
            for field in ("artist", "tour", "ticketNote"):
                ko, ja = idol._pair(ev.get(field) or "", field)
                self.assertFalse(idol.has_ja(ko), (ev["id"], field, ko))
                self.assertFalse(idol.has_ko(ja), (ev["id"], field, ja))
            url = idol.venue_map_url(ev["venue"], ev["region"])
            self.assertTrue(url.startswith("https://www.google.com/maps/search/?api=1"), ev["id"])
            self.assertIn(url, tx["desc_ko"])
            self.assertIn(url, tx["desc_ja"])

    def test_korea_events_merge_keeps_existing_events(self):
        base = [dict(EV)]
        korea = idol.load_korea_events(TODAY)
        self.assertEqual(len(korea), len(self.events))
        merged, rep = idol.merge_korea_events(base, korea)
        self.assertEqual(rep["korea_kept"], len(korea))
        self.assertIn("ev-1", [e["id"] for e in merged])
        self.assertEqual(sum(1 for e in merged if idol._is_korea_event(e)), len(korea))

    def test_public_safety_ignores_json_count_numbers(self):
        # 집계값(예: 성별 미분류 팀 수 805)은 호실 번호가 아니다
        self.assertEqual(idol.public_safety_violations('{\n "counts": {\n  "null": 805\n },\n "teams": []\n}'), [])
        # 값 안에 호실 번호가 있으면 그대로 잡는다
        self.assertIn("room-number", idol.public_safety_violations('{"label": "누쿠하우스 ' + _ROOM_SAMPLE + '"}'))

    def test_public_safety_ignores_percent_encoded_share_link_false_positive(self):
        # 2026-12-29 CI 공유링크 오탐 — quote('...쇼홀2') = '...%ED%99%802' 안의 '802' 는 호실 번호가 아니다
        from urllib.parse import quote
        enc = quote("도쿄게이주츠극장 시어터우에스토(쇼홀2)", safe="")
        self.assertIn("802", enc)
        page = '{"href": "https://twitter.com/intent/tweet?text=%s"}' % enc
        self.assertEqual(idol.public_safety_violations(page), [])
        # 진짜 호실 번호는 그대로 잡는다
        self.assertIn("room-number", idol.public_safety_violations("누쿠하우스 805"))


    def test_mobile_meta_grid_single_column_guard(self):
        # 좁은 화면에서 날짜·장소는 1열로 쌓여 긴 날짜가 회장 칼럼과 겹치지 않는다
        self.assertIn("@media (max-width: 599.98px)", self.template)
        self.assertIn("grid-template-columns: minmax(0, 1fr);", self.template)
        self.assertIn(".meta-val .nw { white-space: normal; overflow-wrap: anywhere; }", self.template)
        self.assertIn("@media (min-width: 1040px)", self.template)


class H1EventsTests(unittest.TestCase):
    """2027년 2~6월 확정 대형 공연 110건 — 데이터 계약·병합·대상·형식·월 탭 계약."""

    def setUp(self):
        self.doc = json.loads((ROOT / "data" / "idol_2027_h1_events.json").read_text(encoding="utf-8"))
        self.raw = self.doc["events"]
        self.events = idol.load_h1_events(TODAY)
        self.template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")

    def test_dataset_contract_110_events(self):
        from collections import Counter
        from idol_ja_ko import has_ja, has_ko
        self.assertEqual(len(self.raw), 110)
        months = Counter(e["start"][:7] for e in self.raw)
        self.assertEqual(months, {"2027-02": 21, "2027-03": 26, "2027-04": 25, "2027-05": 21, "2027-06": 17})
        self.assertEqual(Counter(e["targetType"] for e in self.raw),
                         {"idol": 44, "artist": 58, "character": 8})
        self.assertEqual(sum(1 for e in self.raw if e.get("nook")), 38)
        korea = [e for e in self.raw if e["region"] == "korea"]
        self.assertEqual(len(korea), 2)
        self.assertTrue(all(e["cat"] == "kpop" and not e.get("nook") for e in korea))
        ids = [e["id"] for e in self.raw]
        self.assertEqual(len(ids), len(set(ids)))
        for ev in self.raw:
            for key in ("id", "region", "regionLabel", "start", "end", "dateLabel", "artistJa", "artistKo",
                        "titleKo", "titleJa", "venueKo", "venueJa", "cat", "catLabel", "targetType",
                        "nook", "lineup", "searchQuery", "sourceUrl"):
                self.assertIn(key, ev, ev.get("id"))
            self.assertLessEqual(ev["start"], ev["end"])
            for f in ("artistKo", "titleKo", "venueKo", "priceKo", "noteKo"):
                self.assertFalse(has_ja(ev.get(f) or ""), (ev["id"], f))
            for f in ("artistJa", "titleJa", "venueJa", "priceJa"):
                self.assertFalse(has_ko(ev.get(f) or ""), (ev["id"], f))
        self.assertEqual(idol.public_safety_violations(json.dumps(self.doc, ensure_ascii=False)), [])

    def test_no_overlap_with_curated_or_korea_lists(self):
        ids = {e["id"] for e in self.raw}
        for name in ("idol_events.json", "idol_korea_events.json"):
            other = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))["events"]
            self.assertEqual(ids & {e["id"] for e in other}, set(), name)

    def test_loader_produces_card_fields_and_pure_language(self):
        from collections import Counter
        self.assertEqual(len(self.events), 110)
        self.assertEqual(Counter(e["targetType"] for e in self.events),
                         {"idol": 44, "artist": 58, "character": 8})
        self.assertEqual(Counter(idol.event_format(e) for e in self.events),
                         {"solo": 105, "multi": 4, "fes": 1})
        for ev in self.events:
            ci, co, nights, ended = idol.resolve_stay(ev, TODAY)
            self.assertFalse(ended)
            self.assertEqual((co - ci).days, nights)
            self.assertEqual(ev["lineup"], [ev["artist"]])
            self.assertTrue(ev["searchQuery"])
            self.assertTrue(ev["detailUrl"].startswith("https://"))
            self.assertTrue(idol.venue_map_url(ev["venue"], ev["region"]).startswith("https://www.google.com/maps/"))
            tx = idol._ics_localized(ev)
            for k in ("title_ko", "loc_ko", "desc_ko"):
                self.assertFalse(idol.has_ja(tx[k]), (ev["id"], k, tx[k]))
            for k in ("title_ja", "loc_ja", "desc_ja"):
                self.assertFalse(idol.has_ko(tx[k]), (ev["id"], k, tx[k]))

    def test_format_classifier_rules(self):
        f = idol.event_format
        self.assertEqual(f({"artist": "초! Lovely", "tour": "초! Lovely 신춘 CIRCUIT SP", "lineup": ["A", "B"]}), "multi")
        self.assertEqual(f({"artist": "A", "tour": "すこフェス 2026", "lineup": ["A", "B"]}), "fes")
        self.assertEqual(f({"artist": "A", "tour": "mini TIF in Osaka Vol.17", "lineup": ["A"]}), "fes")
        self.assertEqual(f({"artist": "A", "tour": "合同ライブ", "lineup": ["A"]}), "multi")
        self.assertEqual(f({"artist": "HANA", "tour": "HANA LIVE TOUR 2027", "lineup": ["HANA"]}), "solo")
        self.assertEqual(f({"artist": "A", "tour": "LIVE", "lineup": []}), "")
        # 라이브하우스 [ACT] 가 괄호 안 '/' 로 쪼개진 경우는 한 팀으로 본다
        self.assertEqual(f({"artist": "X", "tour": "〜あなたに贈る、少し早いクリスマス〜",
                           "lineup": ["イロハサクラ(菅原にこ", "芹沢愛桜", "白羽兎早)"]}), "solo")

    def test_merge_keeps_existing_and_targets_are_typed(self):
        merged, rep = idol.merge_h1_events([dict(EV)], self.events)
        self.assertEqual(rep["h1_kept"], 110)
        self.assertIn("ev-1", [e["id"] for e in merged])
        teams_doc, index = idol.build_teams_doc(self.events, idol.load_team_profiles(),
                                               datetime.datetime(2026, 12, 22, 20, 0, tzinfo=idol.JST))
        self.assertGreater(teams_doc["counts"]["target_type"]["artist"], 0)
        self.assertGreater(teams_doc["counts"]["target_type"]["character"], 0)
        for eid, want in (("maroon5-tokyo-20270202", "artist"), ("lovelive-tokyo-20270213", "character"),
                          ("laposta-osaka-20270206", "idol")):
            ev = next(e for e in self.events if e["id"] == eid)
            self.assertEqual(idol.event_team_attrs(ev, index)["targets"], [want])

    def test_new_card_renders_target_format_map_and_ics(self):
        ev = next(e for e in self.events if e["id"] == "maroon5-tokyo-20270202")
        ev["teamAttrs"] = {"genders": [], "categories": [], "genres": [], "targets": ["artist"]}
        av = {"id": ev["id"], "status": "na",
              "stay": {"checkin": ev["stay"]["checkin"], "checkout": ev["stay"]["checkout"],
                       "nights": ev["stay"]["nights"]},
              "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}
        card = idol.render_card(ev, av, TODAY)
        self.assertIn('data-target="artist"', card)
        self.assertIn('data-format="solo"', card)
        self.assertIn('data-month="2027-02"', card)
        self.assertIn('data-ics-save="maroon5-tokyo-20270202"', card)
        self.assertIn('class="venue-map-link meta-map"', card)
        self.assertIn('data-ko-html="마룬 5" data-ja-html="マルーン5"', card)
        self.assertIn('data-ko="Maroon 5 아시아 투어 2027" data-ja="Maroon 5 Asia 2027"', card)
        self.assertIn('data-ko="도쿄돔" data-ja="東京ドーム"', card)
        self.assertIn('class="official-link"', card)
        self.assertEqual(idol.public_safety_violations(card), [])

    def test_template_has_format_and_target_filters_without_gender(self):
        tpl = self.template
        self.assertNotIn('id="gender-filters"', tpl)
        self.assertNotIn("activeGenders", tpl)
        self.assertNotIn("#gender-filters", tpl)
        self.assertNotIn("준비 중", tpl)
        self.assertIn('id="format-filters"', tpl)
        self.assertIn('data-format="solo" data-ko="단독" data-ja="単独"', tpl)
        self.assertIn('data-format="multi" data-ko="합동" data-ja="対バン"', tpl)
        self.assertIn('data-format="fes" data-ko="페스티벌" data-ja="フェス"', tpl)
        self.assertIn("#format-filters [data-format]", tpl)
        self.assertIn("activeFormats", tpl)
        # 대상(#target-filters) 행은 사라지고 카테고리(#cat-filters) 7칩 단일 체계로 통일
        self.assertNotIn('id="target-filters"', tpl)
        self.assertNotIn("target-filters", tpl)
        self.assertNotIn("activeTargets", tpl)
        for chip in (
            'data-cat="all" data-ko="전체" data-ja="すべて"',
            'data-cat="kpop" data-ko="K-POP" data-ja="K-POP"',
            'data-cat="jidol" data-ko="일본아이돌" data-ja="日本アイドル"',
            'data-cat="chika" data-ko="지하아이돌" data-ja="地下アイドル"',
            'data-cat="artist" data-ko="아티스트" data-ja="アーティスト"',
            'data-cat="character" data-ko="애니·2.5D" data-ja="アニメ・2.5D"',
            'data-cat="oshi" data-ko="오시카츠" data-ja="推し活"',
        ):
            self.assertIn(chip, tpl)
        # 카테고리 매칭: artist/character 는 카드의 data-target, oshi 는 artist·character 를 뺸 기존 오시카츠
        self.assertIn('if (value === "artist") return target === "artist";', tpl)
        self.assertIn('if (value === "character") return target === "character";', tpl)
        self.assertIn('return card.dataset.cat === "oshi" && target !== "artist" && target !== "character";', tpl)
        # 월별 탭 맨 앞에 전체(全期間) 탭
        self.assertIn('function allMonthsLabel()', tpl)
        self.assertIn('? "全期間" : "전체"', tpl)
        self.assertIn('allBtn.dataset.month = ""', tpl)
        self.assertIn('allBtn.innerHTML = allMonthsLabel()', tpl)
        # 미니앱도 성별 행 없이 같은 형식 필터
        mini = (ROOT / "miniapp" / "idol-stay" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('id="gender-filters"', mini)
        self.assertIn('id="format-filters"', mini)
        self.assertIn('data-format="fes"', mini)
        self.assertIn("activeFormats", mini)
        self.assertNotIn("activeGenders", mini)
        # 미니앱도 옛 대상(#target-filters) 행·로직 제거 — 카테고리 칩 실시간 건수는 유지
        self.assertNotIn('id="target-filters"', mini)
        self.assertNotIn("target-filters", mini)
        self.assertNotIn("activeTargets", mini)
        self.assertIn('id="cat-filters"', mini)
        self.assertIn("updateChipCounts", mini)

    def test_built_page_has_new_months_and_targets(self):
        page = _full_page()
        cards = re.findall(r'<article class="ticket[^"]*"[^>]*>', page)
        # 카드 수는 공개 데이터의 이벤트 수와 정확히 같다(매일 수집·날짜 롤오프로 변하는 수치라
        # 고정 상수 대신 실제 JSON과 맞춘다).
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cards), len(planner["events"]))
        self.assertGreaterEqual(len(cards), 110 + 40)  # 2027 상반기 110건 + 페스티벌 40건 이상
        for month in ("2027-05", "2027-06"):
            self.assertTrue(any('data-month="%s"' % month in c for c in cards), month)
        # 110건(artist 58·character 8) + 페스티벌 40건(artist 27·character 3·idol 10) 이상이 대상 태그를 단다
        self.assertGreaterEqual(sum(1 for c in cards if 'data-target="artist"' in c), 58 + 27)
        self.assertGreaterEqual(sum(1 for c in cards if 'data-target="character"' in c), 8 + 3)
        self.assertTrue(all('data-format="' in c for c in cards))
        self.assertNotIn('id="gender-filters"', page)
        self.assertIn('id="format-filters"', page)
        # 대상 행 제거·카테고리 7칩 통일·전체(全期間) 월 탭
        self.assertNotIn('id="target-filters"', page)
        self.assertNotIn("activeTargets", page)
        self.assertIn('data-cat="artist" data-ko="아티스트" data-ja="アーティスト"', page)
        self.assertIn('data-cat="character" data-ko="애니·2.5D" data-ja="アニメ・2.5D"', page)
        self.assertIn('function catMatches(card, value)', page)
        self.assertIn('function allMonthsLabel()', page)



class FestivalsTests(unittest.TestCase):
    """2026.12~2027.06 확정 페스티벌 40건 — 데이터 계약·병합·형식·도시·언어·빌드 페이지."""

    def setUp(self):
        from collections import Counter  # noqa: F401
        self.doc = json.loads((ROOT / "data" / "idol_festivals.json").read_text(encoding="utf-8"))
        self.raw = self.doc["events"]
        self.events = idol.load_festivals_events(TODAY)
        self.template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")

    def test_dataset_contract_40_festivals(self):
        from collections import Counter
        self.assertEqual(len(self.raw), 40)
        self.assertEqual(self.doc.get("format"), "fes")
        self.assertTrue(all(e.get("format") == "fes" for e in self.raw))
        self.assertEqual(Counter(e["start"][:7] for e in self.raw),
                         {"2026-12": 2, "2027-01": 6, "2027-02": 2, "2027-03": 11,
                          "2027-04": 10, "2027-05": 7, "2027-06": 2})
        self.assertEqual(Counter(e["region"] for e in self.raw),
                         {"tokyo": 20, "osaka": 2, "kobe": 4, "other": 14})
        self.assertEqual(Counter(e["targetType"] for e in self.raw), {"artist": 27, "idol": 10, "character": 3})
        ids = [e["id"] for e in self.raw]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(idol.public_safety_violations(json.dumps(self.doc, ensure_ascii=False)), [])

    def test_dataset_copy_matches_work_original(self):
        src = Path("/workspace/work/oshiste-festivals/festivals_2027_h1.json")
        if src.exists():
            self.assertEqual(src.read_bytes(), (ROOT / "data" / "idol_festivals.json").read_bytes())

    def test_no_overlap_with_existing_lists(self):
        ids = {e["id"] for e in self.raw}
        for name in ("idol_events.json", "idol_korea_events.json", "idol_2027_h1_events.json"):
            other = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))["events"]
            self.assertEqual(ids & {e["id"] for e in other}, set(), name)

    def test_loader_marks_all_as_fes_and_keeps_city_and_maps(self):
        from collections import Counter
        from urllib.parse import quote
        self.assertEqual(len(self.events), 40)
        self.assertEqual(Counter(idol.event_format(e) for e in self.events), {"fes": 40})
        for ev in self.events:
            self.assertEqual(ev["format"], "fes")
            self.assertTrue(ev.get("city"), ev["id"])
            self.assertEqual(ev["lineup"], [str(x).strip() for x in ev["lineup"] if str(x).strip()])
            ci, co, nights, ended = idol.resolve_stay(ev, TODAY)
            self.assertFalse(ended)
            self.assertEqual((co - ci).days, nights)
            self.assertTrue(ev["detailUrl"].startswith(("https://", "http://")), ev["id"])
            self.assertTrue(ev["searchQuery"])
            url = idol.venue_map_url(ev["venue"], ev["region"], ev["city"], ev["venueQuery"])
            if any(w in ev["venue"] for w in ("추후", "미정", "미확인")):
                self.assertEqual(url, "", ev["id"])  # 회장 미정 카드는 지도 링크를 만들지 않는다
            else:
                self.assertTrue(url.startswith("https://www.google.com/maps/"), ev["id"])
                self.assertIn(quote(ev["venueQuery"], safe=""), url)
            tx = idol._ics_localized(ev)
            for k in ("title_ko", "loc_ko", "desc_ko"):
                self.assertFalse(idol.has_ja(tx[k]), (ev["id"], k, tx[k]))
            for k in ("title_ja", "loc_ja", "desc_ja"):
                self.assertFalse(idol.has_ko(tx[k]), (ev["id"], k, tx[k]))

    def test_loader_display_pairs_are_pure_language(self):
        for ev in self.events:
            for field, ja_key in (("artist", "artistJa"), ("tour", "tourJa"), ("venue", "venueJa"),
                                  ("ticketNote", "ticketNoteJa")):
                ko, ja = idol._pair(ev.get(field) or "", field, ja=ev.get(ja_key))
                self.assertFalse(idol.has_ja(ko), (ev["id"], field, ko))
                self.assertFalse(idol.has_ko(ja), (ev["id"], ja_key, ja))
            for i, nm in enumerate(ev.get("lineup") or []):
                ko, ja = idol._lineup_pair(ev, i, nm)
                self.assertFalse(idol.has_ja(ko), (ev["id"], nm, ko))
                self.assertFalse(idol.has_ko(ja), (ev["id"], nm, ja))
            self.assertTrue(ev.get("ticketNoteJa"), ev["id"])
            self.assertFalse(idol.has_ko(ev["ticketNoteJa"]), ev["id"])

    def test_format_explicit_field_wins_over_classifier(self):
        f = idol.event_format
        self.assertEqual(f({"format": "fes", "artist": "A", "tour": "LIVE", "lineup": ["A"],
                            "ticketNote": "ワンマン"}), "fes")
        self.assertEqual(f({"format": "solo", "artist": "A", "tour": "FESTIVAL", "lineup": ["A", "B"]}), "solo")
        self.assertEqual(f({"format": "multi", "artist": "A", "tour": "LIVE", "lineup": ["A"]}), "multi")
        # 알 수 없는 값은 기존 규칙으로 떨어진다
        self.assertEqual(f({"format": "bogus", "artist": "A", "tour": "FESTIVAL", "lineup": ["A"]}), "fes")

    def test_merge_keeps_existing_and_dedupes(self):
        merged, rep = idol.merge_festivals_events([dict(EV)], self.events)
        self.assertEqual(rep["festivals_kept"], 40)
        self.assertEqual(rep["festivals_dropped"], 0)
        self.assertIn("ev-1", [e["id"] for e in merged])
        self.assertEqual(len(merged), 41)
        again, rep2 = idol.merge_festivals_events(merged, self.events)
        self.assertEqual(rep2["festivals_kept"], 0)
        self.assertEqual(rep2["festivals_dropped"], 40)
        self.assertEqual(len(again), 41)

    def test_new_city_slugs_region_filter_maps_and_language(self):
        cities = {e["city"] for e in self.raw}
        for c in ("kawasaki", "aichi", "sendai", "shizuoka", "takamatsu", "okinawa", "oita", "miyagi", "kanazawa"):
            self.assertIn(c, cities)
            self.assertIn(c, idol.CITY_MAP_HINT)
        # region 은 기존 5분류 유지
        self.assertTrue({e["region"] for e in self.raw} <= {"osaka", "kobe", "tokyo", "other", "korea"})
        # 신규 도시 슬러그 → 지도 질의 지역 힌트
        for c, hint in (("kawasaki", "川崎"), ("aichi", "愛知"), ("sendai", "仙台"), ("shizuoka", "静岡"),
                        ("takamatsu", "香川"), ("okinawa", "沖縄"), ("oita", "大分"), ("miyagi", "宮城"),
                        ("kanazawa", "石川")):
            self.assertEqual(idol.venue_map_query("테스트 회장", "other", c), "테스트 회장 " + hint)
        # venueQuery(영어 회장 질의)가 있으면 그것이 최우선
        self.assertEqual(idol.venue_map_query("幕張メッセ", "tokyo", "chiba", "Makuhari Messe Chiba Japan"),
                         "Makuhari Messe Chiba Japan")
        # exactMap: 신규 지역 표시 KO↔JA
        for ko, ja in (("가와사키", "川崎"), ("아이치", "愛知"), ("센다이", "仙台"), ("시즈오카", "静岡"),
                       ("다카마쓰", "高松"), ("오키나와", "沖縄"), ("오이타", "大分"), ("미야기", "宮城"),
                       ("가나자와", "金沢")):
            self.assertIn('"%s": "%s"' % (ko, ja), self.template)
            self.assertIn('"%s": "%s"' % (ja, ko), self.template)

    def test_built_page_605_cards_59_festivals(self):
        from collections import Counter
        page = _full_page()
        cards = re.findall(r'<article class="ticket[^"]*"[^>]*>', page)
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        avail = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        # 카드 수 = 공개 JSON의 이벤트 수 — 날짜 롤오프·자동 수집으로 매일 변하는 수치라
        # 고정 상수 대신 실제 데이터와 맞춘다.
        self.assertEqual(len(cards), len(planner["events"]))
        self.assertEqual(len(cards), avail["summary"]["events"])
        fes = [c for c in cards if 'data-format="fes"' in c]
        self.assertGreaterEqual(len(fes), 40)  # 확정 페스티벌 40건은 모두 페스티벌 카드
        fes_months = Counter(re.search(r'data-month="([^"]*)"', c).group(1) for c in fes)
        # 2027-01-01 롤오버로 2026-12 페스티벌 카드는 빠졌다 — 남은 달만 확인.
        for month in ("2027-01", "2027-02", "2027-03", "2027-04", "2027-05", "2027-06"):
            self.assertIn(month, fes_months)
        by_id = {re.search(r'data-id="([^"]*)"', c).group(1): c for c in cards}
        arts = {re.search(r'data-id="([^"]*)"', a).group(1): a
                for a in re.findall(r'<article class="ticket.*?</article>', page, re.S)}
        today_iso = avail["today"]
        for ev in self.raw:
            if ev["end"] < today_iso:
                continue  # 날짜가 지나 공개 목록에서 빠진 페스티벌
            card = by_id.get(ev["id"])
            self.assertIsNotNone(card, ev["id"])
            self.assertIn('data-format="fes"', card)
            self.assertIn('data-city="%s"' % ev["city"], card)
            self.assertIn('data-month="%s"' % ev["start"][:7], card)
            self.assertIn('data-ics-save="%s"' % ev["id"], arts[ev["id"]])
            if not any(w in ev["venueKo"] for w in ("추후", "미정", "미확인")):
                self.assertIn("venue-map-link", arts[ev["id"]])
        # 12월 페스티벌 대표 2건 · 5월 대표 3건 — 아직 시작 전인 것만 카드로 확인한다
        for eid in ("cdj2627-chiba-20261226", "radiocrazy-osaka-20261226",
                    "japanjam-chiba-20270501", "vivalarock-saitama-20270502", "kconjapan-chiba-20270507"):
            ev = next((e for e in self.raw if e["id"] == eid), None)
            if ev is not None and ev["end"] >= today_iso:
                self.assertIn(eid, by_id)

    def test_built_festival_cards_language_pure(self):
        import html as html_mod
        page = _full_page()
        arts = re.findall(r'<article class="ticket.*?</article>', page, re.S)
        avail = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        ids = {e["id"] for e in self.raw}
        got = 0
        for art in arts:
            m = re.search(r'data-id="([^"]*)"', art)
            if not m or m.group(1) not in ids:
                continue
            got += 1
            for a in re.finditer(r'data-ja(?:-html)?="([^"]*)"', art):
                v = html_mod.unescape(a.group(1))
                self.assertFalse(idol.has_ko(v), (m.group(1), v[:120]))
            for a in re.finditer(r'data-ko(?:-html)?="([^"]*)"', art):
                v = html_mod.unescape(a.group(1))
                self.assertFalse(idol.has_ja(v), (m.group(1), v[:120]))
        # 아직 시작 전인 확정 페스티벌 수와 카드 수가 같다(날짜 롤오프로 줄어든다)
        expected = sum(1 for e in self.raw if e["end"] >= avail["today"])
        self.assertEqual(got, expected)
        self.assertGreaterEqual(got, 1)

    def test_availability_preserved_for_new_festivals(self):
        doc = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        # 이벤트 수는 날짜 롤오프·자동 수집으로 매일 변한다 — 공개 JSON 간 정합성으로 검증한다.
        self.assertEqual(len(doc["events"]), doc["summary"]["events"])
        self.assertEqual(len(doc["events"]), len(planner["events"]))
        self.assertEqual(doc["summary"]["events"],
                         sum(doc["summary"][k] for k in ("open", "full", "unknown", "ended", "na")))
        self.assertEqual(len({e["id"] for e in doc["events"]}), len(doc["events"]))
        by_id = {e["id"]: e for e in doc["events"]}
        planner_by = {e["id"]: e for e in planner["events"]}
        for eid, rec in by_id.items():
            self.assertIn(rec["status"], ("open", "full", "unknown", "ended", "na"), eid)
            pl = planner_by.get(eid) or {}
            if not (pl.get("nook") and pl.get("region") == "osaka"):
                self.assertEqual(rec["status"], "na", eid)  # 오사카 nook 이 아니면 빈방 계산 대상 아님
            elif rec["status"] in ("open", "full"):
                self.assertEqual(rec["status"] == "open", (rec.get("freeCount") or 0) > 0, eid)
        # 고베 nook 은 빈방 계산 대상이 아니므로 na
        self.assertEqual(by_id["megavegas-kobe-20270320"]["status"], "na")
        # 오사카 nook(라디오 크레이지)은 빈방 상태를 계산해 둔다(unknown/open/full 중 하나, na 아님)
        if "radiocrazy-osaka-20261226" in by_id:
            self.assertIn(by_id["radiocrazy-osaka-20261226"]["status"], ("unknown", "open", "full"))


class AirbnbRegionLinkTests(unittest.TestCase):
    """Airbnb (1박/1泊) 버튼이 그 공연 도시·회장 권역의 숙소 검색으로 연결되는지 검증.

    - 오사카(nook)는 기존 난바/누쿠하우스 링크 유지
    - 오사카 밖 원정은 그 도시(시부야·신주쿠·요코하마·나고야·후쿠오카·고베·서울·부산)
      검색으로 연결하고 오사카/난바/일본 전역(/s/Japan/) 혼입은 0건
    - KO 기본 href=airbnb.co.kr · JA 모드 data-ja-href=airbnb.jp
    """

    @classmethod
    def setUpClass(cls):
        import html as html_mod
        cls.html_mod = html_mod
        cls.page = _full_page()
        cls.av = {e["id"]: e for e in json.loads(
            (ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))["events"]}
        cls.planner = {e["id"]: e for e in json.loads(
            (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]}

    def _card(self, eid):
        m = re.search(r'<article[^>]*data-id="%s".*?</article>' % re.escape(eid), self.page, re.S)
        self.assertTrue(m, eid)
        return m.group(0)

    def _airbnb_hrefs(self, card):
        out = []
        for m in re.finditer(r'<a[^>]*class="btn-airbnb(?! nook-direct)[^"]*"[^>]*>', card):
            h = re.search(r'href="([^"]+)"', m.group(0))
            if h:
                out.append(self.html_mod.unescape(h.group(1)))
        return out

    def test_shibuya_ring_card_links_shibuya_tokyo(self):
        # 도쿄 시부야 권역 대표(예: SHIBUYA RING) — 이벤트는 날짜가 지나면 빠지므로
        # 고정 id 대신 지금 공개 목록에 있는 시부야 권역 이벤트를 골라 검증한다.
        eid = self._pick_query("Shibuya--Tokyo--Japan")
        self.assertIsNotNone(eid, "시부야 권역 이벤트가 공개 목록에 없다")
        card = self._card(eid)
        rec = self.av[eid]
        ci, co = rec["stay"]["checkin"], rec["stay"]["checkout"]
        hrefs = self._airbnb_hrefs(card)
        self.assertTrue(hrefs)
        for url in hrefs:
            self.assertIn("Shibuya--Tokyo--Japan", url)
            self.assertIn("checkin=%s" % ci, url)
            self.assertIn("checkout=%s" % co, url)
            self.assertIn("https://www.airbnb.co.kr/", url)
            for bad in ("Osaka", "Namba", "Nuku", "/s/Japan/"):
                self.assertNotIn(bad, url)
        # JA 모드 버튼은 airbnb.jp 로 같은 권역(체크인/체크아웃 유지)
        self.assertIn('data-ja-href="https://www.airbnb.jp/s/Shibuya--Tokyo--Japan/homes'
                      '?checkin=%s&amp;checkout=%s&amp;adults=2"' % (ci, co), card)

    def _pick_query(self, query):
        for eid, ev in self.planner.items():
            if ev.get("nook") or eid not in self.av:
                continue
            url = self.av[eid]["nearbySearchUrl"]
            if "/s/" in url and url.split("/s/")[1].split("/homes")[0] == query:
                return eid
        return None

    def test_representative_cards_by_region(self):
        # 오사카 밖 대표 권역 — 그 도시 공연이 지금 공개 목록에 있으면 카드의 Airbnb 검색이 그 권역으로 향한다
        queries = ("Shibuya--Tokyo--Japan", "Yokohama--Kanagawa--Japan", "Nagoya--Aichi--Japan",
                   "Fukuoka--Japan", "Kobe--Hyogo--Japan", "Seoul--South-Korea", "Busan--South-Korea")
        by_query = {q: self._pick_query(q) for q in queries}
        self.assertGreaterEqual(sum(1 for v in by_query.values() if v), 5, by_query)
        for region_q, eid in by_query.items():
            if eid is None:
                continue  # 지금 그 도시 공연이 없으면 건너뛴다(날짜 롤오프)
            card = self._card(eid)
            hrefs = self._airbnb_hrefs(card)
            self.assertTrue(hrefs, eid)
            for url in hrefs:
                self.assertIn(region_q, url, (eid, url))
                for bad in ("/s/Japan/", "Namba", "Osaka", "airbnb.jp"):
                    self.assertNotIn(bad, url, (eid, url))
                self.assertIn("checkin=", url)
                self.assertIn("checkout=", url)

    def test_no_japan_wide_or_osaka_leak_for_non_osaka_events(self):
        non_nook_ids = [eid for eid, ev in self.planner.items() if not ev.get("nook")]
        self.assertGreater(len(non_nook_ids), 100)
        for eid in non_nook_ids:
            url = self.av[eid]["nearbySearchUrl"]
            self.assertIn("https://www.airbnb.co.kr/s/", url, eid)
            for bad in ("/s/Japan/", "Osaka", "Namba", "Shinsaibashi"):
                self.assertNotIn(bad, url, (eid, url))
        # 페이지 전체에도 일본 전역 검색(/s/Japan/homes)이나 난바로 향하는 오사카 밖 카드가 없다
        self.assertNotIn("/s/Japan/homes", self.page)
        # 도쿄 권역 이벤트의 검색은 도시·구 단위 — 일본 전역 폴백이 없고 시부야 표준 질의가 있다
        tokyo = [eid for eid, ev in self.planner.items()
                 if ev.get("region") == "tokyo" and eid in self.av and "/s/" in self.av[eid]["nearbySearchUrl"]]
        self.assertGreater(len(tokyo), 0)
        qs = [self.av[eid]["nearbySearchUrl"].split("/s/")[1].split("/homes")[0] for eid in tokyo]
        self.assertNotIn("Japan", qs)
        self.assertTrue(all(q.endswith("--Japan") for q in qs))

    def test_osaka_nook_cards_keep_namba_and_nook_room_links(self):
        osaka = [eid for eid, ev in self.planner.items() if ev.get("nook") and ev.get("region") == "osaka"]
        self.assertGreater(len(osaka), 300)
        open_cards = 0
        for eid in osaka:
            rec = self.av[eid]
            url = rec["nearbySearchUrl"]
            self.assertTrue(any(tok in url for tok in ("Osaka", "Namba", "Shinsaibashi", "Amerikamura", "Umeda")),
                            (eid, url))
            if rec.get("status") == "open":
                open_cards += 1
        self.assertGreater(open_cards, 0)
        # nook-direct(누쿠하우스 객실 직링크) — KO 기본 href=airbnb.co.kr 그대로 + JA 모드 data-ja-href=airbnb.jp
        # (일반 Airbnb 버튼과 같은 airbnb.jp 전환을 2026-12-27 부터 함께 단다).
        m = re.search(r'<a class="btn-airbnb nook-direct" [^>]*>', self.page)
        self.assertTrue(m)
        self.assertIn("https://www.airbnb.co.kr/rooms/", m.group(0))
        self.assertIn('data-ko-href="https://www.airbnb.co.kr/rooms/', m.group(0))
        self.assertIn('data-ja-href="https://www.airbnb.jp/rooms/', m.group(0))

    def test_korea_cards_have_airbnb_search_buttons_but_no_nook_blocks(self):
        korea = [eid for eid, ev in self.planner.items() if ev.get("region") == "korea"]
        self.assertGreaterEqual(len(korea), 20)
        for eid in korea:
            card = self._card(eid)
            hrefs = self._airbnb_hrefs(card)
            self.assertTrue(hrefs, eid)
            for url in hrefs:
                self.assertTrue("Seoul--South-Korea" in url or "Busan--South-Korea" in url, (eid, url))
                self.assertNotIn("Osaka", url)
                self.assertNotIn("Namba", url)
            self.assertNotIn("nook-direct", card)
            self.assertNotIn("nook-status", card)

    def test_airbnb_links_open_in_new_tab(self):
        # T-364 P1: 공연 카드의 Airbnb 링크(btn-airbnb · mini-room-link)는 새 탭으로 열린다
        anchors = re.findall(r'<a class="(?:btn-airbnb[^"]*|mini-room-link)" [^>]*>', self.page)
        self.assertGreater(len(anchors), 1000)
        for tag in anchors:
            self.assertIn('target="_blank"', tag)
            self.assertIn('rel="noopener noreferrer"', tag)

    def test_ja_links_use_airbnb_jp_and_template_switches_href(self):
        m = re.search(r'<a class="btn-airbnb" href="(https://www\.airbnb\.co\.kr/[^"]+)" '
                      r'data-ko-href="[^"]+" data-ja-href="([^"]+)"', self.page)
        self.assertTrue(m)
        self.assertTrue(self.html_mod.unescape(m.group(2)).startswith("https://www.airbnb.jp/"))
        # 모든 Airbnb 검색 링크가 KO/JA 쌍을 갖는다
        anchors = re.findall(r'<a class="btn-airbnb(?! nook-direct)[^"]*"[^>]*>', self.page)
        self.assertGreater(len(anchors), 300)
        for tag in anchors:
            self.assertIn("data-ko-href=", tag)
            self.assertIn("data-ja-href=\"https://www.airbnb.jp/", tag)
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn("[data-ko-href][data-ja-href]", tpl)
        self.assertIn('lang === "ja" ? "data-ja-href" : "data-ko-href"', tpl)
        self.assertIn("airbnb.jp", tpl)

    def test_airbnb_search_query_helper_derives_city_for_non_osaka(self):
        cases = [
            # 도쿄는 동네가 아니라 구(Ward/City) 단위로 넓힌다
            ({"region": "tokyo", "nook": False, "venue": "SHIBUYA RING", "searchQuery": "Japan"}, "Shibuya--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "新宿WALLY", "searchQuery": "Japan"}, "Shinjuku--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "秋葉原TwinBox GARAGE", "searchQuery": "Japan"}, "Taito--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "池袋Re:Voice", "searchQuery": "Japan"}, "Toshima-City--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "AOHARIUM TOKYO", "searchQuery": "Japan"}, "Taito--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "DESEO mini with VILLAGE VANGUARD", "searchQuery": "Japan"}, "Shibuya--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "初台DOORS", "searchQuery": "Hatsudai--Tokyo--Japan"}, "Shibuya--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "代官山SPACE ODD", "searchQuery": "Daikanyama--Tokyo--Japan"}, "Shibuya--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "大塚 Live House Hearts+", "searchQuery": "Otsuka--Tokyo--Japan"}, "Toshima-City--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "高田馬場BSホール", "searchQuery": "Japan"}, "Shinjuku--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "浅草VAMPKIN", "searchQuery": "Japan"}, "Taito--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "EXシアター六本木", "searchQuery": "Japan"}, "Minato--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "有明アリーナ", "searchQuery": "Ariake Arena Tokyo"}, "Koto--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "東京ドーム", "searchQuery": "Tokyo Dome Bunkyo Japan"}, "Bunkyo--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "日本武道館", "searchQuery": "Japan"}, "Chiyoda--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "両国国技館", "searchQuery": "Japan"}, "Sumida--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "下北沢シャングリラ", "searchQuery": "Japan"}, "Setagaya--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "吉祥寺CLUB SEATA", "searchQuery": "Kichijoji--Tokyo--Japan"}, "Musashino--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "京王アリーナTOKYO", "searchQuery": "Musashino Forest Sport Plaza Tokyo"}, "Chofu--Tokyo--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "YOKOHAMA COAST garage+", "searchQuery": "Japan"}, "Yokohama--Kanagawa--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "Kアリーナ横浜", "searchQuery": "K-Arena Yokohama Japan"}, "Yokohama--Kanagawa--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "幕張メッセ イベントホール", "searchQuery": "Japan"}, "Chiba--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "ZOZOマリンスタジアム", "searchQuery": "ZOZO Marine Stadium Chiba Japan"}, "Chiba--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "ららアリーナ 東京ベイ", "searchQuery": "LaLa arena TOKYO-BAY Funabashi Chiba Japan"}, "Funabashi--Chiba--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "さいたまスーパーアリーナ", "searchQuery": "Japan"}, "Saitama--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "ベルーナドーム", "searchQuery": "Japan"}, "Tokorozawa--Saitama--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "東扇島東公園特設会場（神奈川県川崎市）", "searchQuery": "Japan"}, "Kawasaki--Kanagawa--Japan"),
            ({"region": "tokyo", "nook": False, "venue": "XYZ HALL", "searchQuery": "Japan"}, "Tokyo--Japan"),
            ({"region": "kobe", "nook": False, "venue": "神戸Harbor Studio", "searchQuery": "Japan"}, "Kobe--Hyogo--Japan"),
            ({"region": "kobe", "nook": False, "venue": "GLION ARENA KOBE", "searchQuery": "GLION Arena Kobe Japan"}, "Kobe--Hyogo--Japan"),
            ({"region": "kobe", "nook": False, "venue": "尼崎Scope", "searchQuery": "Japan"}, "Amagasaki--Hyogo--Japan"),
            ({"region": "other", "nook": False, "venue": "NAGOYA ReNY limited", "searchQuery": "Japan"}, "Nagoya--Aichi--Japan"),
            ({"region": "other", "nook": False, "venue": "SOUND SPACE DEEP", "searchQuery": "Japan"}, "Nagoya--Aichi--Japan"),
            ({"region": "other", "nook": False, "venue": "シアターZONE", "searchQuery": "Japan"}, "Nagoya--Aichi--Japan"),
            ({"region": "other", "nook": False, "venue": "반테린 돔 나고야", "searchQuery": "Vantelin Dome Nagoya Japan"}, "Nagoya--Aichi--Japan"),
            ({"region": "other", "nook": False, "venue": "masurao fukuoka", "searchQuery": "Japan"}, "Fukuoka--Japan"),
            ({"region": "other", "nook": False, "venue": "福岡トヨタホール スカラエスパシオ", "searchQuery": "Japan"}, "Fukuoka--Japan"),
            ({"region": "other", "nook": False, "venue": "미즈호 PayPay 돔 후쿠오카", "searchQuery": "Mizuho PayPay Dome Fukuoka Japan"}, "Fukuoka--Japan"),
            ({"region": "other", "nook": False, "venue": "Zepp Sapporo", "searchQuery": "Japan"}, "Sapporo--Hokkaido--Japan"),
            ({"region": "other", "nook": False, "venue": "Aichi Sky Expo（愛知県国際展示場）展示ホールA", "searchQuery": "Aichi Sky Expo Tokoname Japan"}, "Nagoya--Aichi--Japan"),
            ({"region": "other", "nook": False, "venue": "石川県産業展示館", "searchQuery": "Ishikawa Industrial Exhibition Hall Kanazawa Japan"}, "Kanazawa--Ishikawa--Japan"),
            ({"region": "korea", "nook": False, "regionLabel": "서울", "venue": "올림픽공원", "searchQuery": "Seoul"}, "Seoul--South-Korea"),
            ({"region": "korea", "nook": False, "regionLabel": "부산", "venue": "벡스코", "searchQuery": "Busan"}, "Busan--South-Korea"),
            # 오사카: 아메무라·신사이바시·난바 → 중앙구(Chuo-Ward), 우메다 → 기타구(Kita-Ward)
            ({"region": "osaka", "nook": True, "venue": "아메리카무라 BEYOND", "searchQuery": "Amerikamura Shinsaibashi Osaka Japan"},
             "Chuo-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "신사이바시 VARON", "searchQuery": "Shinsaibashi Osaka Japan"},
             "Chuo-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "난바 마루이 1F", "searchQuery": "Namba Marui Osaka Japan"},
             "Chuo-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "大阪城ホール", "searchQuery": "Osaka-jo Hall Osaka Japan"},
             "Chuo-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "우메다 Zeela", "searchQuery": "Umeda Osaka Japan"},
             "Kita-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "우메다 스카이빌딩 공중정원 전망대", "searchQuery": "Umeda Osaka Japan"},
             "Kita-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "グランキューブ大阪（大阪国際会議場）", "searchQuery": "Grand Cube Osaka Japan"},
             "Kita-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "フェスティバルホール", "searchQuery": "Festival Hall Osaka Japan"},
             "Kita-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "기타호리에 club vijon", "searchQuery": "Kitahorie Osaka Japan"},
             "Nishi-Ward--Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "교세라돔 오사카", "searchQuery": "Kyocera Dome Osaka Japan"},
             "Nishi-Ward--Osaka--Japan"),
            # 동네를 알 수 없는 오사카 공연은 오사카시 전체(Osaka--Japan)로 넓힌다
            ({"region": "osaka", "nook": True, "venue": "V", "searchQuery": ""}, "Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "GORILLA HALL OSAKA", "searchQuery": "Namba Osaka Japan"},
             "Osaka--Japan"),
            ({"region": "osaka", "nook": True, "venue": "インテックス大阪", "searchQuery": "Intex Osaka Japan"}, "Osaka--Japan"),
        ]
        for ev, expected in cases:
            self.assertEqual(idol.airbnb_search_query(ev), expected, ev)
        # 도쿄 이벤트에 오사카 검색어가 잘못 물려 있어도 다시 도쿄 권역으로 고친다
        self.assertEqual(idol.airbnb_search_query(
            {"region": "tokyo", "nook": False, "venue": "SHIBUYA RING", "searchQuery": "Namba Osaka Japan"}),
            "Shibuya--Tokyo--Japan")
        # build_availability 도 같은 규칙으로 nearbySearchUrl 을 만든다
        ev = dict(EV, id="x", region="tokyo", nook=False, venue="SHIBUYA RING", searchQuery="Japan")
        av = idol.build_availability([ev], ROOMS, "ics", {"blocked": {}}, TODAY)
        self.assertEqual(av[0]["nearbySearchUrl"],
                         "https://www.airbnb.co.kr/s/Shibuya--Tokyo--Japan/homes?checkin=2027-01-03&checkout=2027-01-04&adults=2")
        # JA 도메인은 airbnb.jp
        self.assertEqual(idol.search_url("Shibuya--Tokyo--Japan", datetime.date(2027, 1, 3),
                                         datetime.date(2027, 1, 4), 2, lang="ja"),
                         "https://www.airbnb.jp/s/Shibuya--Tokyo--Japan/homes?checkin=2027-01-03&checkout=2027-01-04&adults=2")


class AirbnbWideAreaRegressionTests(unittest.TestCase):
    """2026-12-23 제보 회귀: 'Amerikamura Shinsaibashi Osaka Japan'·'Hatsudai--Tokyo--Japan' 처럼
    좁은 동네·회장 검색어가 Airbnb '이 지역에는 숙소가 없습니다'(0건)로 이어지지 않도록
    산출물(idol_availability.json · idol-stay.html)이 구(Ward/City)·도시 단위 넓은 검색만
    쓰는지 검증한다."""

    WIDE_OSAKA = {"Chuo-Ward--Osaka--Japan", "Kita-Ward--Osaka--Japan",
                  "Nishi-Ward--Osaka--Japan", "Osaka--Japan"}
    WIDE_ALL = WIDE_OSAKA | {
        "Yokohama--Kanagawa--Japan", "Kawasaki--Kanagawa--Japan", "Tokorozawa--Saitama--Japan",
        "Saitama--Japan", "Funabashi--Chiba--Japan", "Chiba--Japan", "Bunkyo--Tokyo--Japan",
        "Shibuya--Tokyo--Japan", "Shinjuku--Tokyo--Japan", "Toshima-City--Tokyo--Japan",
        "Taito--Tokyo--Japan", "Minato--Tokyo--Japan", "Koto--Tokyo--Japan", "Chiyoda--Tokyo--Japan",
        "Sumida--Tokyo--Japan", "Setagaya--Tokyo--Japan", "Meguro--Tokyo--Japan",
        "Musashino--Tokyo--Japan", "Chofu--Tokyo--Japan", "Tokyo--Japan",
        "Nagoya--Aichi--Japan", "Fukuoka--Japan", "Sapporo--Hokkaido--Japan", "Sendai--Miyagi--Japan",
        "Okinawa--Japan", "Kyoto--Japan", "Takamatsu--Kagawa--Japan", "Shizuoka--Japan", "Oita--Japan",
        "Kanazawa--Ishikawa--Japan", "Kobe--Hyogo--Japan", "Amagasaki--Hyogo--Japan",
        "Seoul--South-Korea", "Busan--South-Korea",
    }
    NARROW = ("Amerikamura", "Shinsaibashi", "Namba", "Umeda", "Kitahorie", "Hatsudai", "Daikanyama",
              "Otsuka--Tokyo", "Akihabara--Tokyo", "Ikebukuro--Tokyo", "Kichijoji--Tokyo",
              "Shimokitazawa--Tokyo", "Takadanobaba--Tokyo", "Ebisu--Tokyo", "Omotesando--Tokyo",
              "Asakusa--Tokyo", "Suidobashi", "Roppongi--Tokyo", "Ariake--Tokyo--Japan")

    @classmethod
    def setUpClass(cls):
        cls.html = _full_page()
        cls.doc = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        cls.tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")

    def _query(self, url):
        from urllib.parse import unquote
        return unquote(url.split("/s/")[1].split("/homes")[0])

    def test_every_airbnb_search_is_wide_ward_or_city(self):
        self.assertGreater(len(self.doc["events"]), 500)
        for rec in self.doc["events"]:
            q = self._query(rec["nearbySearchUrl"])
            self.assertIn(q, self.WIDE_ALL, (rec["id"], q))
            for bad in ("Amerikamura", "Shinsaibashi", "Namba", "Umeda", "Kitahorie"):
                self.assertNotIn(bad, q, (rec["id"], q))
            self.assertNotEqual(q.strip().lower(), "japan", rec["id"])

    def test_page_has_zero_narrow_search_urls(self):
        # 제보에 나온 'Amerikamura+Shinsaibashi' / 'Amerikamura Shinsaibashi' URL 0건
        for bad in ("Amerikamura+Shinsaibashi", "Amerikamura%20Shinsaibashi", "Shinsaibashi%20Osaka",
                    "Namba%20Osaka", "Umeda%20Osaka", "Kitahorie%20Osaka"):
            self.assertNotIn(bad, self.html, bad)
        for bad in self.NARROW:
            self.assertNotIn("/s/" + bad, self.html, bad)
            self.assertNotIn(bad + "/homes", self.html, bad)

    def test_osaka_events_use_ward_then_osaka_city(self):
        av = {e["id"]: e for e in self.doc["events"]}
        # 아메리카무라 BEYOND → 중앙구 / 우메다 → 기타구 / 기타호리에 → 니시구 / 그 밖 → 오사카시
        # 날짜가 지나 공개 목록에서 빠질 수 있으므로(롤오버), 검증 대상 id 가 있으면 그 id 로,
        # 없으면 현재 일정 중 같은 규칙을 쓰는 일정으로 확인한다.
        groups = {}
        for rec in self.doc["events"]:
            groups.setdefault(self._query(rec["nearbySearchUrl"]), []).append(rec["id"])
        for q in ("Chuo-Ward--Osaka--Japan", "Kita-Ward--Osaka--Japan",
                  "Nishi-Ward--Osaka--Japan", "Osaka--Japan"):
            self.assertTrue(groups.get(q), q)
        if "chika-beyond-20261222" in av:
            self.assertEqual(self._query(av["chika-beyond-20261222"]["nearbySearchUrl"]), "Chuo-Ward--Osaka--Japan")
        if "oshi-andteam-20261201" in av:
            self.assertEqual(self._query(av["oshi-andteam-20261201"]["nearbySearchUrl"]), "Kita-Ward--Osaka--Japan")
        nishi_src = next(r for r in self.doc["events"] if self._query(r["nearbySearchUrl"]) == "Nishi-Ward--Osaka--Japan")
        self.assertIn(self._query(nishi_src["nearbySearchUrl"]), {"Nishi-Ward--Osaka--Japan"})
        for rec in self.doc["events"]:
            self.assertNotIn("Amerikamura", rec["nearbySearchUrl"])
            self.assertNotIn("Shinsaibashi", rec["nearbySearchUrl"])

    def test_ended_alice_card_dropped_and_chuo_ward_links_kept(self):
        # 2026-12-22 에 끝난 Alice in, Xmas Wonderland 카드는 공개 목록에서 자동 제외된다
        self.assertIsNone(re.search(r'<article[^>]*data-id="chika-beyond-20261222"', self.html))
        # 아메무라(중앙구) 공연 카드는 지금 공개 목록에 남은 카드 중 하나로 중앙구 넓은 검색 링크 유지
        av = {e["id"]: e for e in self.doc["events"]}
        eid = next(eid for eid, rec in av.items()
                   if self._query(rec["nearbySearchUrl"]) == "Chuo-Ward--Osaka--Japan")
        m = re.search(r'<article[^>]*data-id="%s".*?</article>' % re.escape(eid), self.html, re.S)
        self.assertTrue(m)
        card = m.group(0)
        hrefs = re.findall(r'<a[^>]*class="btn-airbnb[^"]*"[^>]*>', card)
        self.assertTrue(hrefs)
        joined = " ".join(hrefs)
        self.assertIn("/s/Chuo-Ward--Osaka--Japan/homes", joined)
        self.assertIn("checkin=", joined)
        self.assertIn("checkout=", joined)
        self.assertIn("data-ja-href=\"https://www.airbnb.jp/s/Chuo-Ward--Osaka--Japan/homes", joined)

    def test_template_has_live_dday_refresh_js(self):
        for needle in ("OSHISTE_LIVE_DDAY", "function refreshDday", "function liveDdayLabel",
                       "function cardDateRange", "ds.date || ds.start", "ds.endDate || ds.end || start",
                       "jstToday(nowMs == null ? Date.now() : nowMs)", "visibilitychange",
                       "終了", "今日開催", "D-DAY", "D-\" + ds"):
            self.assertIn(needle, self.tpl, needle)
        # 생성 페이지에도 같은 스크립트가 실렸는지
        self.assertIn("function refreshDday", self.html)
        self.assertIn("if (typeof refreshDday === \"function\") refreshDday();", self.tpl)


class EndedEventDropTests(unittest.TestCase):
    """종료된 공연(end < today, JST) 자동 제외 — 빌드 헬퍼 계약 + 공개 산출물 계약."""

    @staticmethod
    def _rolling(eid, start, end):
        return {"id": eid, "start": start, "end": end,
                "stay": {"mode": "rolling", "checkin": start, "checkout": end,
                         "nights": 1, "adults": 2}}

    def test_drop_ended_events_drops_only_events_that_ended_before_today(self):
        today = datetime.date(2026, 12, 26)
        events = [
            self._rolling("ended-1225", "2026-12-25", "2026-12-25"),
            self._rolling("ended-range", "2026-12-01", "2026-12-25"),
            self._rolling("end-is-today", "2026-12-26", "2026-12-26"),
            self._rolling("ongoing", "2026-12-24", "2026-12-27"),
            self._rolling("upcoming", "2026-12-27", "2026-12-27"),
            # fixed stay 도 같은 규칙 (종료일 < today → 제외)
            dict(EV, id="fixed-ended", start="2026-12-20", end="2026-12-21",
                 stay={"mode": "fixed", "checkin": "2026-12-20", "checkout": "2026-12-22",
                       "nights": 2, "adults": 2}),
            dict(EV, id="fixed-today", start="2026-12-26", end="2026-12-26",
                 stay={"mode": "fixed", "checkin": "2026-12-26", "checkout": "2026-12-27",
                       "nights": 1, "adults": 2}),
        ]
        kept, dropped = idol.drop_ended_events(events, today)
        self.assertEqual(dropped, 3)
        self.assertEqual([e["id"] for e in kept],
                         ["end-is-today", "ongoing", "upcoming", "fixed-today"])
        self.assertTrue(idol.is_ended_event(events[0], today))
        self.assertFalse(idol.is_ended_event(events[2], today))
        self.assertFalse(idol.is_ended_event(events[3], today))

    def test_built_outputs_exclude_ended_events_and_keep_today(self):
        avail = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        today_iso = avail["today"]
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        self.assertEqual(planner["count"], len(planner["events"]))
        # 실제 종료 시각(자정 넘김 포함)이 오늘 이전이면 종료 — 12/31 18:00~27:30 공연은 1/1 03:30 까지 남는다
        for ev in planner["events"]:
            end_at = str(ev.get("endAt") or "")[:10]
            eff_end = end_at or ev["end"]
            self.assertGreaterEqual(eff_end, today_iso, ev["id"])
        # 오늘 진행 중(자정 넘김 포함)·오늘 끝나는 공연은 그대로 남는다
        self.assertTrue(any(str(ev.get("endAt") or "")[:10] == today_iso or ev["end"] == today_iso
                            for ev in planner["events"]))
        self.assertTrue(any(ev["start"] <= today_iso <= (str(ev.get("endAt") or "")[:10] or ev["end"])
                            for ev in planner["events"]))
        # availability 도 같은 목록 · 종료(ended) 0건
        # 2027-01-01 10:00 기준: 12/31→1/1 자정 넘김 공연(chika-cd-20261231 · 01:20 종료) 1건만 ended 로 남는다(종료 공연은 목록에서 빠짐).
        self.assertLessEqual(avail["summary"]["ended"], 1)
        self.assertEqual(len(avail["events"]), len(planner["events"]))
        self.assertEqual(avail["summary"]["events"], len(planner["events"]))
        # HTML 카드도 전부 종료일 >= today — 종료된 카드(&TEAM on your mark·MOMOREI 등) 없음
        page = _full_page()
        cards = re.findall(r'<article class="ticket[^"]*"[^>]*>', page)
        self.assertEqual(len(cards), len(planner["events"]))
        for tag in cards:
            m = re.search(r'data-end="([^"]*)"', tag)
            self.assertTrue(m, tag[:160])
            am = re.search(r'data-end-at="([^"]*)"', tag)
            eff_end = am.group(1)[:10] if am and am.group(1) else m.group(1)
            self.assertGreaterEqual(eff_end, today_iso, tag[:160])
        for eid in ("oshi-andteam-20261201", "oshi-momorei-20261202", "chika-beyond-20261222"):
            self.assertNotIn('data-id="%s"' % eid, page)


class IdolgenbaParserTests(unittest.TestCase):
    def test_card_group_anchor_with_time_span_keeps_lineup(self):
        # 2026-12-24 밤 이후 アイドル現場 카드 앵커는 팀명 뒤에 출연 시각 <span> 을 품는다.
        art = (
            '<article data-imp="x">'
            '<span class="inline-flex rounded border px-1.5 py-0.5">対バン</span>'
            '<span>OPEN 09:35<!-- --> / <!-- -->START 09:45</span>'
            '<h3><a href="/events/08c7b77d-9591-4b5c-8427-91e87df7cce9">アナフェス大阪mini vol.179【1部】</a></h3>'
            '<p><a class="hover:text-ink" href="/venues/umeda-amhall">＠<!-- -->梅田amHALL</a>'
            '<span class="ml-1 text-xs">（<!-- -->東梅田<!-- -->）</span></p>'
            '<ul>'
            '<li><a data-ga-group="g-1" data-ga-name="LunouirTiara" href="/groups/g-1">'
            'LunouirTiara<span class="font-normal text-muted">10:05</span></a></li>'
            '<li><a href="/groups/g-2">妄想ヒロイン<span class="font-normal text-muted">10:25</span></a></li>'
            '<li><a href="/groups/g-3">旧マークアップ</a></li>'
            '<li><a href="/events/08c7b77d-9591-4b5c-8427-91e87df7cce9">ほか3組 →</a></li>'
            '</ul></article>'
        )
        recs = idol.parse_idolgenba_page(art, "2026-12-26")
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["title"], "アナフェス大阪mini vol.179【1部】")
        self.assertEqual(recs[0].get("lineup"), ["LunouirTiara", "妄想ヒロイン", "旧マークアップ"])
        self.assertEqual(recs[0].get("openTime"), "09:35")
        self.assertEqual(recs[0].get("startTime"), "09:45")


class NonIdolBandExclusionTests(unittest.TestCase):
    """비아이돌 밴드 제외 규칙 (2026-12-27) — DEVILOOF·EGG BRAIN은 빼고 I♡DEVIL·Devil ANTHEM.은 남긴다."""

    def test_band_names_blocked_and_similar_idol_names_kept(self):
        for text in ("「桂佑生誕ワンマン BIRTHDAY LIVE2026」 DEVILOOF", "deviloof",
                     "DAI暴NEN会 −2026 FINAL SHOW− / EGG BRAIN", "egg  brain"):
            self.assertTrue(idol.extra_sources.is_non_idol_band_text(text), text)
        for text in ("I♡DEVIL Debut Live", "Devil ANTHEM. 定期公演", "DESCENDANT DEVIL",
                     "EGG BRAINER", "GOLDEN DEVILS"):
            self.assertFalse(idol.extra_sources.is_non_idol_band_text(text), text)

    def test_drop_non_idol_band_events_keeps_idol_groups(self):
        events = [
            {"id": "auto-beyond-50701", "artist": "「桂佑生誕ワンマン BIRTHDAY LIVE2026」", "lineup": ["DEVILOOF"]},
            {"id": "auto-vijon-56036", "artist": "I♡DEVIL Debut Live", "lineup": ["I♡DEVIL"]},
            {"id": "cur-devil-anthem", "artist": "Devil ANTHEM.", "lineup": ["Devil ANTHEM."]},
            {"id": "auto-x", "artist": "EGG BRAIN 20th Anniversary", "lineup": ["EGG BRAIN"]},
        ]
        kept, dropped = idol.drop_non_idol_band_events(events)
        self.assertEqual(dropped, 2)
        self.assertEqual([e["id"] for e in kept], ["auto-vijon-56036", "cur-devil-anthem"])

    def test_build_portal_events_skips_non_idol_band_record(self):
        recs = [
            {"source": "idol_live", "date": "2026-12-27", "title": "「桂佑生誕ワンマン BIRTHDAY LIVE2026」",
             "venue": "アメリカ村BEYOND", "lineup": ["DEVILOOF"],
             "detailUrl": "https://idol-live.net/events/49880", "region": "osaka"},
            {"source": "idol_live", "date": "2026-12-27", "title": "I♡DEVIL Debut Live",
             "venue": "北堀江club vijon", "lineup": ["I♡DEVIL"],
             "detailUrl": "https://idol-live.net/events/1", "region": "osaka"},
        ]
        events, dropped = idol.build_portal_events(
            recs, datetime.date(2026, 12, 27), horizon_days=14, long_horizon_days=45)
        self.assertEqual(dropped, 1)
        self.assertEqual([e["artist"] for e in events], ["I♡DEVIL Debut Live"])

    def test_load_auto_events_filters_saved_snapshot(self):
        import tempfile
        from unittest import mock
        doc = {"events": [
            {"id": "auto-beyond-50701", "artist": "「桂佑生誕ワンマン BIRTHDAY LIVE2026」",
             "lineup": ["DEVILOOF"]},
            {"id": "auto-vijon-56036", "artist": "I♡DEVIL Debut Live", "lineup": ["I♡DEVIL"]},
        ]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "auto.json"
            path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            with mock.patch.object(idol, "AUTO_EVENTS_PATH", str(path)):
                self.assertEqual([e["id"] for e in idol.load_auto_events()], ["auto-vijon-56036"])

    def test_public_artifacts_have_no_deviloof_and_keep_similar_idols(self):
        files = {
            "idol-stay.html": _full_page(),
            "data/idol_planner_events.json": (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"),
            "data/idol_events_auto.json": (ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"),
            "data/idol_portal_events.json": (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"),
            "data/idol_teams.json": (ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"),
        }
        for name, text in files.items():
            for banned in ("DEVILOOF", "auto-beyond-50701", "桂佑生誕"):
                self.assertFalse(banned in text, "%s contains %s" % (name, banned))
        page = files["idol-stay.html"]
        self.assertIn("I♡DEVIL", page)
        self.assertIn("Devil ANTHEM.", page)
        planner = json.loads(files["data/idol_planner_events.json"])
        self.assertTrue(any(ev["id"] == "auto-vijon-56036" for ev in planner["events"]))
        teams = json.loads(files["data/idol_teams.json"])
        names = {t["name"] for t in teams["teams"]}
        self.assertIn("I♡DEVIL", names)
        self.assertIn("Devil ANTHEM.", names)

    def test_second_batch_non_idol_names_and_club_patterns_blocked(self):
        for text in ("RETALIATORY ATTACK A DAY OF … 報復攻撃 GASTUNK DOOM", "gastunk",
                     "Counterfeit Killers Syndikate showcase 2027 KRUELTY MIRRORS", "kruelty",
                     "TANAKA EXPLOSION メルトタイマー シナリオアート the blah blahs",
                     "【昼公演】松岡英明生誕祭《Happy 59th Birthday》東名阪ツアー_大阪公演",
                     "THE冠「新春大独演会〜笑う門には鉄兜ツアー2027〜」",
                     "草野華余子 Band Oneman Live 2027 「Reboot on the Deadline」",
                     "goodtimes 草野華余子(band style) urio band",
                     "大和大学軽音楽部", "軽音部ライブ", "京産OBOG年末ライブ"):
            self.assertTrue(idol.extra_sources.is_non_idol_band_text(text), text)

    def test_second_batch_keeps_real_idols_and_university_idol_teams(self):
        for text in ("I♡DEVIL Debut Live", "Devil ANTHEM. 定期公演", "ディノゾール(BAND SET)",
                     "VELLE.J 超生誕祭", "タイトル未定 定期公演", "ya!ya?",
                     "UNISTAGE 関西編 ars puella (大阪芸術大学) おとめ座のスピカ (武庫川女子大学)",
                     "THE 冠", "冠徹弥", "DESCENDANT DEVIL", "EGG BRAINER"):
            self.assertFalse(idol.extra_sources.is_non_idol_band_text(text), text)

    def test_placeholder_team_names_filtered_only_in_team_db(self):
        for name in ("詳細画像をご確認下さい。", "詳細欄をご確認下さい", "coming soon...", "comig soon!!",
                     "wTBA", "TBA", "TBC", "a…", "…", "???", "詳細画像", "詳細画像参照",
                     "後日発表", "出演者後日発表", "随時更新", "画像参照", "フライヤー参照",
                     "チラシ参照", "タイムテーブル参照", "タイムテーブルをご確認ください"):
            self.assertTrue(idol.is_placeholder_team_name(name), name)
        for name in ("タイトル未定", "ディノゾール(BAND SET)", "ya!ya?", "ワガママきいて??",
                     "僕と契約して狂依存してよ…", "シンガーズハイ and more…", "I♡DEVIL", "Devil ANTHEM.",
                     "[Guest] ちっぽけほのか", "マシンガンエチケット", "大石裕太郎(BAND SET)",
                     "タイムテーブル", "TBA友の会"):
            self.assertFalse(idol.is_placeholder_team_name(name), name)
        events = [
            {"id": "auto-clubdrop-45490", "artist": "新神楽忘年会 愛と誠2026 4th Day",
             "lineup": ["詳細画像をご確認下さい。"], "auto": True, "cat": "chika"},
            {"id": "auto-sample-53417", "artist": "SAMPLE STAGE 2027",
             "lineup": ["SAMPLE", "wTBA"], "auto": True, "cat": "chika"},
            {"id": "auto-vijon-56036", "artist": "I♡DEVIL Debut Live",
             "lineup": ["I♡DEVIL"], "auto": True, "cat": "chika"},
        ]
        doc, index = idol.build_teams_doc(events, {}, datetime.datetime(2026, 12, 27, 9, 0))
        names = {t["name"] for t in doc["teams"]}
        self.assertNotIn("詳細画像をご確認下さい。", names)
        self.assertNotIn("wTBA", names)
        self.assertIn("I♡DEVIL", names)
        self.assertIn("SAMPLE", names)
        # 팀 DB에서만 빼고 공연(이벤트) 자체는 날리지 않는다.
        kept, dropped = idol.drop_non_idol_band_events(events)
        self.assertEqual(dropped, 0)
        self.assertEqual(len(kept), 3)

    def test_placeholder_lineup_stripped_from_event_chips_and_cache(self):
        # 공연 카드 '출연' 칩에서 안내문을 뺀다 — 같은 이벤트의 진짜 출연팀은 그대로 둔다.
        ev = {"id": "auto-clubdrop-45490", "artist": "新神楽忘年会 愛と誠2026 4th Day",
              "lineup": ["詳細画像をご確認下さい。", "I♡DEVIL"],
              "search": "新神楽忘年会 愛と誠2026 4th day 아메무라 osaka 2026-12-28 詳細画像をご確認下さい。 i♡devil"}
        self.assertTrue(idol.strip_placeholder_lineup(ev))
        self.assertEqual(ev["lineup"], ["I♡DEVIL"])
        self.assertNotIn("詳細画像", ev["search"])
        self.assertIn("i♡devil", ev["search"])
        # 後日発表·フライヤー参照·タイムテーブル参照 등 비슷한 안내문도 출연 칩에서만 뺀다(진짜 팀명은 유지).
        ev2 = {"lineup": ["後日発表", "随時更新", "フライヤー参照", "チラシ参照", "タイムテーブル参照", "マシンガンエチケット"],
               "search": "x 2026-12-28 後日発表 フライヤー参照 マシンガンエチケット"}
        self.assertTrue(idol.strip_placeholder_lineup(ev2))
        self.assertEqual(ev2["lineup"], ["マシンガンエチケット"])
        self.assertEqual(ev2["search"], "x 2026-12-28 マシンガンエチケット")
        # 캐시 히트 경로(attach_livehouse_details)·스냅샷 로드(load_auto_events)에서도 옛 안내문 출연진이 되살아나지 않는다.
        prev = [{"detailUrl": "https://www.clubdrop.jp/schedule/detail/45490", "detailParsed": True,
                 "goodsPrices": [], "lineup": ["詳細画像をご確認下さい。"],
                 "search": "x 2026-12-28 詳細画像をご確認下さい。", "openTime": "12:30"}]
        events = [{"id": "auto-clubdrop-45490", "sourceSite": "clubdrop",
                   "detailUrl": "https://www.clubdrop.jp/schedule/detail/45490"}]
        stats = idol.attach_livehouse_details(events, prev_events=prev)
        self.assertEqual(stats["detail_cached"], 1)
        self.assertEqual(events[0]["lineup"], [])
        self.assertNotIn("詳細画像", events[0].get("search", ""))
        # 스냅샷 파일과 공개 산출물에도 안내문 출연 버튼이 없어야 한다.
        auto = json.loads((ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"))
        for e in auto["events"]:
            for x in (e.get("lineup") or []) + (e.get("lineupJa") or []):
                self.assertFalse(idol.is_placeholder_team_name(x), (e.get("id"), x))
        page = _full_page()
        self.assertNotIn('data-team="詳細画像をご確認下さい。"', page)
        self.assertNotIn("詳細画像", page)

    def test_public_artifacts_clear_of_second_batch_non_idol_and_placeholders(self):
        files = {
            "idol-stay.html": _full_page(),
            "data/idol_planner_events.json": (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"),
            "data/idol_events_auto.json": (ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"),
            "data/idol_portal_events.json": (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"),
            "data/idol_teams.json": (ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"),
        }
        banned_events = ("auto-vijon-56585", "auto-vijon-58422", "portal-tige-0b1c1a4aed",
                         "auto-bangboo-53898", "auto-zeela-52271", "auto-zeela-50504", "auto-zeela-55202",
                         "auto-beyond-52403", "auto-beyond-55465", "auto-varon-56260", "auto-clubdrop-54936")
        for name, text in files.items():
            for banned in ("松岡英明", "GASTUNK", "KRUELTY", "THE冠", "シナリオアート", "草野華余子",
                           "軽音楽部", "京産OBOG年末ライブ") + banned_events:
                self.assertFalse(banned in text, "%s contains %s" % (name, banned))
        teams = json.loads(files["data/idol_teams.json"])
        names = {t["name"] for t in teams["teams"]}
        for ph in ("詳細画像をご確認下さい。", "coming soon...", "comig soon!!", "wTBA", "a…"):
            self.assertNotIn(ph, names)
        # 플레이스홀더 팀명이 있던 공연 자체는 팀 DB에서만 빼고 이벤트로 유지한다.
        planner = json.loads(files["data/idol_planner_events.json"])
        ids = {ev["id"] for ev in planner["events"]}
        for kept_id in ("auto-beyond-53139",):
            self.assertIn(kept_id, ids)
        # auto-clubdrop-45490(新神楽忘年会 愛と誠2026 4th Day)은 2026-12-28 아카네 전수 QA 확정분으로 제외됐다.
        # 실제 아이돌은 그대로 남긴다.
        page = files["idol-stay.html"]
        for keep in ("I♡DEVIL", "Devil ANTHEM.", "ディノゾール"):
            self.assertIn(keep, page)
        for keep_name in ("I♡DEVIL", "Devil ANTHEM.", "ディノゾール(BAND SET)", "VELLE.J", "タイトル未定"):
            # 프로필 없는 팀(ディノゾール(BAND SET))은 그 날 공연이 끝나면 팀 DB 에서 빠진다(2026-12-31 롤오버) —
            # 프로필이 있는 팀만 날짜와 무관하게 팀 행을 확인한다.
            if idol._norm_name(keep_name) not in idol.load_team_profiles():
                continue
            self.assertIn(keep_name, names)

    # ---- 3차 (2026-12-27 T-363): 비아이돌 17건·가짜 팀·확정 중복 ----
    def test_third_batch_non_idol_names_blocked(self):
        for text in (
            "BLOODAXE TOUR COUNTERPARTS JAPAN TOUR 2027",
            "BLOODAXE TOUR DRAIN JAPAN TOUR 2027",
            "NETH PRIERE CAIN 新春単独公演TOUR2027「新春祈願-大阪編DAY1-」",
            "the paddles FC限定ライブツアー “フアンクラブ感謝祭vol.1”",
            "Amber's LIVE 2027「Dead Stock」対バンTOUR",
            "Crab 蟹 Club LIVE TOUR 「From C to YOU」",
            "超☆社会的サンダル 2027FCライブ「歯恋汰陰♡彡 楽園、此処二有リ。其之二」",
            "soratobiwo 15th Anniversary 「soratobiwo with FRIENDS」one-man live",
            "畑歩 Birthday One-man live 「ORBIT」",
            "Adam's miss 2nd mini album 「MY ANATOMY」release -PSYCHE CYCLE TOUR-",
            "Adam’s miss 他",
            "OneOnceOver presents『Magic Glow Live Tour 2026』－Tour Final－",
            "ベリーグッドマン メジャーデビュー10周年記念 ツアー2027",
            "大野瞬『First Light』【神戸ワンマンライブ】",
            "トッポギ侍 〜大阪公演〜【1部】",
        ):
            self.assertTrue(idol.extra_sources.is_non_idol_band_text(text), text)

    def test_third_batch_keeps_real_idols_and_coldrain(self):
        for text in ("I♡DEVIL Debut Live", "Devil ANTHEM. 定期公演", "coldrain", "MEGA VEGAS 2027",
                     "SOOPIN 生誕ライブ", "久遠 生誕祭"):
            self.assertFalse(idol.extra_sources.is_non_idol_band_text(text), text)

    def test_oshi_category_events_are_not_dropped_by_non_idol_rule(self):
        events = [
            {"id": "mihoudai-tokyo-20270306", "cat": "oshi", "artist": "見放題東京2027",
             "lineup": ["超☆社会的サンダル", "the paddles"]},
            {"id": "auto-zeela-56384", "cat": "chika",
             "artist": "the paddles FC限定ライブツアー", "lineup": ["the paddles"]},
        ]
        kept, dropped = idol.drop_non_idol_band_events(events)
        self.assertEqual(dropped, 1)
        self.assertEqual([e["id"] for e in kept], ["mihoudai-tokyo-20270306"])

    def test_manual_drop_ids_exact(self):
        events = [
            {"id": "auto-clubdrop-58179", "artist": "久遠 3rd EP「万華鏡」Release Tour 大阪編", "lineup": ["久遠"]},
            {"id": "auto-clubdrop-99999", "artist": "久遠 生誕祭", "lineup": ["久遠"]},
            {"id": "portal-tick-3c098e5c8c", "artist": "ちょこみんと初単独公演"},
            {"id": "portal-idol-e6b9b8c95c", "artist": "ちょこみんと初単独公演"},
        ]
        kept, dropped = idol.drop_duplicate_events(events)
        self.assertEqual(dropped, 2)
        self.assertEqual([e["id"] for e in kept], ["auto-clubdrop-99999", "portal-idol-e6b9b8c95c"])
        self.assertIn("auto-clubdrop-58179", idol.MANUAL_DROP_EVENT_IDS)
        self.assertIn("auto-clubdrop-58179", idol.DROPPED_EVENT_IDS)
        # 중복 쌍: 버릴 id 목록에 있고, 남길 id(유지 쪽)는 그 목록에 없어야 한다.
        self.assertTrue(set(idol.DUPLICATE_EVENT_DROP_IDS) <= idol.DROPPED_EVENT_IDS)
        for keep_id in ("portal-idol-e6b9b8c95c", "portal-idol-a577aae8bb", "portal-idol-3647496e31",
                        "portal-tick-034f5a002d", "portal-live-54dea76015", "portal-idol-8de3d5bebb",
                        "portal-idol-79eddc3036", "portal-tick-af5c103835", "portal-live-e5b5d871ce",
                        "ateez-kobe-20270213", "andteam-kobe-20270203", "portal-tick-a0b5236f4f",
                        "cnblue-seoul-20270220"):
            self.assertNotIn(keep_id, idol.DROPPED_EVENT_IDS, keep_id)

    def test_andmore_suffix_cleaned_from_team_names(self):
        self.assertEqual(idol._team_clean("andmore"), "")
        self.assertEqual(idol._team_clean("and more!!"), "")
        self.assertEqual(idol._team_clean("Calls Name Again andmore!!"), "Calls Name Again")
        self.assertEqual(idol._team_clean("シンガーズハイ and more…"), "シンガーズハイ")
        self.assertEqual(idol._team_clean("SKILL of light andmore!!"), "SKILL of light")
        # 출연 칩에서도 같은 규칙으로 안내문만 뗀다.
        self.assertEqual(idol._clean_andmore_name("andmore"), "")
        self.assertEqual(idol._clean_andmore_name("Calls Name Again andmore!!"), "Calls Name Again")
        self.assertEqual(idol._clean_andmore_name("超！Lovely 新春 CIRCUIT SP"), "超！Lovely 新春 CIRCUIT SP")
        # 복합 표기는 건드리지 않는다.
        self.assertEqual(idol._team_clean("ODMR andmore!! 【DJ】Shige-Bitch"), "ODMR andmore!! 【DJ】Shige-Bitch")
        events = [
            {"id": "auto-clubdrop-55218", "artist": "ABSOLUTE ZERO TOUR2026-2027",
             "lineup": ["Calls Name Again andmore!!"], "auto": True, "cat": "chika"},
            {"id": "auto-clubdrop-54384", "artist": "HATENO 東名阪神対バンツアー2027",
             "lineup": ["HATENO", "and more!!"], "auto": True, "cat": "chika"},
            {"id": "portal-gori-ce69a180e9", "artist": "ゼロフェス2027",
             "lineup": ["Dannie May", "シンガーズハイ and more…"], "portal": True, "cat": "chika"},
            {"id": "portal-gori-ab0321035e", "artist": "あかつきフェス",
             "lineup": ["チアフル☆メルティー", "andmore"], "portal": True, "cat": "chika"},
        ]
        doc, _ = idol.build_teams_doc(events, {}, datetime.datetime(2026, 12, 27, 9, 0))
        names = {t["name"] for t in doc["teams"]}
        self.assertNotIn("andmore", names)
        self.assertNotIn("and more!!", names)
        self.assertIn("Calls Name Again", names)
        self.assertIn("シンガーズハイ", names)
        self.assertIn("HATENO", names)

    def test_festival_name_not_team_for_idol_festivals(self):
        events = [
            {"id": "chika-minitif-20270109", "cat": "chika", "artist": "mini TIF in Osaka Vol.17",
             "start": "2027-01-09", "lineup": ["【1部】あおぞらをキミに", "POLARiS"]},
            {"id": "idorise-tokyo-20270313", "cat": "jidol", "targetType": "idol", "format": "fes",
             "artist": "IDORISE!! FESTIVAL 2027", "start": "2027-03-13", "lineup": ["Appare!"]},
            {"id": "arabaki-miyagi-20270424", "cat": "oshi", "targetType": "artist", "format": "fes",
             "artist": "ARABAKI ROCK FEST.27", "start": "2027-04-24", "lineup": []},
        ]
        doc, _ = idol.build_teams_doc(events, {}, datetime.datetime(2026, 12, 27, 9, 0))
        names = {t["name"] for t in doc["teams"]}
        self.assertNotIn("mini TIF in Osaka Vol.17", names)
        self.assertNotIn("IDORISE!! FESTIVAL 2027", names)
        self.assertIn("あおぞらをキミに", names)
        self.assertIn("Appare!", names)
        # oshi(아티스트 대상) 페스티벌도 행사명을 팀으로 등록하지 않는다 — 2026-12-28 아카네 전수 QA 확정
        # (ARABAKI ROCK FEST.27 같은 페스티벌 브랜드명 팀 엔트리 15개 제거. 행사 이벤트 자체는 유지).
        self.assertNotIn("ARABAKI ROCK FEST.27", names)

    def test_public_artifacts_clear_of_third_batch(self):
        files = {
            "idol-stay.html": _full_page(),
            "data/idol_planner_events.json": (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"),
            "data/idol_availability.json": (ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"),
            "data/idol_events_auto.json": (ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"),
            "data/idol_portal_events.json": (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"),
            "data/idol_teams.json": (ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"),
        }
        banned_events = ("auto-clubdrop-55850", "auto-clubdrop-53417", "auto-zeela-54420", "auto-zeela-54421",
                         "auto-zeela-56384", "auto-beyond-56376", "auto-clubdrop-55079", "auto-vijon-56261",
                         "auto-vijon-56961", "auto-bangboo-55873", "auto-clubdrop-58179", "auto-beyond-56676",
                         "auto-varon-51962", "portal-idol-388a543c06", "portal-tige-f88d883631",
                         "portal-live-6e5104975f", "portal-live-3a302290d9")
        dup_dropped = ("portal-tick-3c098e5c8c", "portal-tick-56423fdde8", "portal-tick-321549d1e7",
                       "portal-even-5fa0410aa0", "portal-even-e1d8c7ad9e", "portal-idol-098da0bf17",
                       "portal-even-265052a174", "portal-zepp-13fe56bc23", "portal-live-933803f33e",
                       "portal-live-12d5169415", "portal-live-fc1ed07733", "portal-idol-726df056de",
                       "portal-idol-9af47a8d9e", "kr-auto-ticketlink-66731")
        for name, text in files.items():
            for banned in banned_events + dup_dropped:
                self.assertNotIn(banned, text, "%s contains %s" % (name, banned))
        teams = json.loads(files["data/idol_teams.json"])
        names = {t["name"] for t in teams["teams"]}
        for fake in ("andmore", "Calls Name Again andmore!!", "シンガーズハイ and more…",
                     "ASIA POP GIRL FEST 2027", "IDORISE!! FESTIVAL 2027", "KCON JAPAN 2027", "NIG FES 2027",
                     "ASTROFES 2027 -OSAKA-", "mini TIF in Osaka Vol.17", "mini TIF in Osaka Vol.18"):
            self.assertNotIn(fake, names, fake)
        # 이벤트 자체(페스티벌)는 유지한다.
        planner = json.loads(files["data/idol_planner_events.json"])
        ids = {ev["id"] for ev in planner["events"]}
        for kept_id in ("chika-minitif-20270109", "chika-astrofes-20270131", "chika-minitif-20270211",
                        "asiapopgirl-chiba-20270122", "idorise-tokyo-20270313", "nigfes-tokyo-20270325",
                        "kconjapan-chiba-20270507", "mihoudai-tokyo-20270306"):
            self.assertIn(kept_id, ids)
        # 중복 쌍에서 남긴 쪽과 실제 아이돌·K-POP 원본은 유지한다.
        # 2026-12-27 21:22 자동 sync: 1/6 星宙きらり生誕LIVE《単独編》은 VARON 공식 스케줄(auto-varon-58583)이
        # 추가되면서 공식 쪽을 남기고 portal-idol-8de3d5bebb 을 병합 제거했다 → 그 공식 id 로 확인한다.
        # 2027-01-01 롤오버로 12/31·1/1 공연 일부(portal-idol-a577aae8bb 등)는 공개 목록에서 빠졌다 — 남은 유지 행으로 확인.
        # 2027-01-01 P1: 종료 '시각' 기준 드롭으로 바뀌면서, 1/1 02:00~05:00 새벽 공연 RISING 2027(portal-tick-a0b5236f4f)도
        # 05:00 종료 뒤에는 빠진다 → kept 목록에서 빼고 별도로 not-in 을 확인한다.
        for kept_id in ("portal-idol-3647496e31",
                        "portal-tick-034f5a002d", "portal-live-54dea76015", "auto-varon-58583",
                        "portal-tick-af5c103835", "portal-live-e5b5d871ce",
                        "ateez-kobe-20270213", "andteam-kobe-20270203", "cnblue-seoul-20270220",
                        "auto-varon-51862"):
            self.assertIn(kept_id, ids)
        # 새벽 종료 공연 — 날짜(1/1)는 오늘과 같지만 종료 시각(05:00)이 지났으므로 정적 산출물에 없어야 한다.
        self.assertNotIn("portal-tick-a0b5236f4f", ids)
        # 12/28 단발 공연 ちょこみんと初単独公演(portal-idol-e6b9b8c95c)은 자정 롤오버로 공개 일정에서 빠질 수 있다 —
        # 12/28 일정이 아직 남아 있을 때만 유지 여부를 확인한다(6fb8d15 롤오버 가드와 같은 방식).
        has_dec28 = any(str(ev.get("start") or "")[:10] == "2026-12-28" for ev in planner["events"])
        if has_dec28:
            self.assertIn("portal-idol-e6b9b8c95c", ids)
        else:
            self.assertNotIn("portal-idol-e6b9b8c95c", ids)
        page = files["idol-stay.html"]
        for keep in ("I♡DEVIL", "Devil ANTHEM.", "ATEEZ", "&amp;TEAM", "CNBLUE"):
            self.assertIn(keep, page)
        # 추가출연자 안내문은 카드 출연 칩에서도 뺐다.
        self.assertNotIn('data-team="andmore"', page)
        self.assertNotIn('data-team="and more!!"', page)
        self.assertIn('data-team="Calls Name Again"', page)
        # ゼロフェス2027(portal-gori-ce69a180e9)은 2026-12-28 아카네 전수 QA 확정분으로 제외돼 シンガーズハイ 칩도 빠졌다.
        self.assertIn('data-team="SKILL of light"', page)
        # 공식 확인된 GLION ARENA KOBE·날짜별 시간 보존
        ateez = next(ev for ev in planner["events"] if ev["id"] == "ateez-kobe-20270213")
        self.assertEqual(ateez["venueJa"], "GLION ARENA KOBE")
        self.assertIn("17:30", ateez["timeJa"])
        self.assertIn("15:30", ateez["timeJa"])
        andteam = next(ev for ev in planner["events"] if ev["id"] == "andteam-kobe-20270203")
        self.assertIn("18:00", andteam["timeJa"])
        self.assertIn("17:30", andteam["timeJa"])
        cnblue = next(ev for ev in planner["events"] if ev["id"] == "cnblue-seoul-20270220")
        self.assertEqual(cnblue.get("ticketUrl"), "https://www.ticketlink.co.kr/product/66731")


class EscapeRoomAndVoiceActorTests(unittest.TestCase):
    """2026-12-28 세나님 캡처(IMG_5484~5490) — 脱出ゲーム 제외 · （声のみ） 주석 괄호 · 성우 地下 해제 · ルートプリュフォール 별칭."""

    ESCAPE_ID = "portal-tick-7b1a1586bc"
    ESCAPE_TITLE = "脱出ゲーム『囚われた親友と未来への手紙』"
    VOICE_ACTORS = ("鶴野有紗", "実波真白", "濵川明那", "東雲はる")

    def test_escape_room_event_blocked_and_dropped(self):
        for text in (self.ESCAPE_TITLE,
                     self.ESCAPE_TITLE + " grit at shibuya 東雲はる 柊優花（声のみ） dj shotac"):
            self.assertTrue(idol.extra_sources.is_non_idol_band_text(text), text)
        # 방탈출과 무관한 아이돌 공연 표기는 그대로 둔다.
        for text in ("I♡DEVIL Debut Live", "KoeLaLa Vol.5 1部", "【2部】ライブ×ファンミーティング",
                     "「囚われた親友と未来への手紙」トークショー"):
            self.assertFalse(idol.extra_sources.is_non_idol_band_text(text), text)
        events = [
            {"id": self.ESCAPE_ID, "cat": "chika", "artist": self.ESCAPE_TITLE,
             "lineup": ["東雲はる", "柊優花（声のみ）", "DJ shotac"]},
            {"id": "portal-idol-434d05b410", "cat": "chika", "artist": "【2部】ライブ×ファンミーティング",
             "lineup": ["東雲はる"]},
        ]
        kept, dropped = idol.drop_non_idol_band_events(events)
        self.assertEqual(dropped, 1)
        self.assertEqual([e["id"] for e in kept], ["portal-idol-434d05b410"])
        # 포털 레코드 경로(build_portal_events)에서도 같은 규칙으로 빠진다.
        recs = [
            {"source": "ticketdive", "date": "2026-12-28", "title": self.ESCAPE_TITLE,
             "venue": "GRIT at Shibuya", "lineup": ["東雲はる", "柊優花（声のみ）", "DJ shotac"],
             "detailUrl": "https://ticketdive.com/event/nazotoki-toramira", "region": "tokyo"},
            {"source": "idol_live", "date": "2026-12-28", "title": "【2部】ライブ×ファンミーティング",
             "venue": "GRIT at Shibuya", "lineup": ["東雲はる"],
             "detailUrl": "https://idol-live.net/events/107875", "region": "tokyo"},
        ]
        evs, dropped_n = idol.build_portal_events(recs, datetime.date(2026, 12, 28),
                                                 horizon_days=14, long_horizon_days=45)
        self.assertEqual(dropped_n, 1)
        self.assertEqual([e["artist"] for e in evs], ["【2部】ライブ×ファンミーティング"])

    def test_cast_note_parenthesis_stripped_from_team_names(self):
        self.assertEqual(idol._team_clean("柊優花（声のみ）"), "柊優花")
        self.assertEqual(idol._team_clean("柊優花(声のみ)"), "柊優花")
        # 실제 팀명의 괄호(별칭·구분 표기)는 그대로 둔다.
        for name in ("Appare!(天晴れ！原宿)", "アブソプ(Absopetus)", "J.Y. Park (박진영)"):
            self.assertEqual(idol._team_clean(name), name)
        events = [{"id": "x-1", "cat": "chika", "artist": "KoeLaLa Vol.5 1部",
                   "lineup": ["柊優花（声のみ）", "鶴野有紗"]}]
        doc, _ = idol.build_teams_doc(events, {}, datetime.datetime(2026, 12, 28, 9, 0))
        names = {t["name"] for t in doc["teams"]}
        self.assertNotIn("柊優花（声のみ）", names)
        self.assertIn("柊優花", names)

    def test_voice_actors_category_artist_not_underground(self):
        events = [
            {"id": "portal-idol-fcf768df11", "cat": "chika", "portal": True, "auto": True,
             "artist": "KoeLaLa Vol.5 1部", "lineup": ["鶴野有紗", "濵川明那", "実波真白"]},
            {"id": "portal-idol-434d05b410", "cat": "chika", "portal": True, "auto": True,
             "artist": "【2部】ライブ×ファンミーティング", "lineup": ["東雲はる"]},
        ]
        doc, _ = idol.build_teams_doc(events, {}, datetime.datetime(2026, 12, 28, 9, 0))
        by = {t["name"]: t for t in doc["teams"]}
        for name in self.VOICE_ACTORS:
            self.assertEqual(by[name]["category"], "artist", name)
            self.assertEqual(by[name]["target_type"], "artist", name)

    def test_public_artifacts_clear_of_escape_room_and_voice_actors_not_underground(self):
        files = {
            "idol-stay.html": _full_page(),
            "data/idol_planner_events.json": (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"),
            "data/idol_availability.json": (ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"),
            "data/idol_portal_events.json": (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"),
            "data/idol_teams.json": (ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"),
        }
        for name, text in files.items():
            for banned in ("脱出ゲーム", "囚われた親友と未来への手紙", self.ESCAPE_ID, "DJ shotac", "柊優花（声のみ）"):
                self.assertNotIn(banned, text, "%s contains %s" % (name, banned))
        teams = json.loads(files["data/idol_teams.json"])
        by = {t["name"]: t for t in teams["teams"]}
        # 12/28 하루 한정 팀 — 날짜가 지나 팀 DB에서 빠질 수 있어(롤오버) 살아 있을 때만 값을 확인한다.
        for name in self.VOICE_ACTORS:
            t = by.get(name)
            if t is not None:
                self.assertEqual(t.get("category"), "artist", name)
                self.assertEqual(t.get("target_type"), "artist", name)
        # 별칭 병합: 기호 표기 팀은 정본 ルートプリュフォール 행에 aliasOf 로 붙고 프로필 사본은 없다.
        alias = by.get("≪√PlusF✯rt≫~ルートプリュフォール~")
        canon = by.get("ルートプリュフォール")
        if alias is not None and canon is not None:
            self.assertEqual(alias.get("aliasOf"), "ルートプリュフォール")
            self.assertNotIn("photo", alias)
            self.assertIn("≪√PlusF✯rt≫~ルートプリュフォール~", canon.get("aliases") or [])


class DuplicateEventDropTests(unittest.TestCase):
    """2026-12-27 중복 4쌍 정리 + seven♡Loves 회장 오기재 수정 (아카네 T-363)."""

    DUP_IDS = ("portal-idol-80668cb083", "portal-even-748b7b66a0",
               "portal-even-207145caa2", "portal-even-61bdce09f3")
    KEPT_IDS = ("auto-varon-58035", "portal-idol-537c98d45c",
                "portal-idol-2e9e93015a", "portal-zepp-5fad5c0ee3")

    def test_drop_duplicate_events_removes_only_the_redundant_side(self):
        events = [{"id": i} for i in self.DUP_IDS + self.KEPT_IDS + ("other-1",)]
        kept, dropped = idol.drop_duplicate_events(events)
        self.assertEqual(dropped, 4)
        self.assertEqual(sorted(e["id"] for e in kept), sorted(self.KEPT_IDS + ("other-1",)))
        self.assertEqual(idol.drop_duplicate_events([]), ([], 0))

    def test_checked_in_planner_has_no_duplicate_pair_left(self):
        doc = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        ids = {e["id"] for e in doc["events"]}
        for i in self.DUP_IDS:
            self.assertNotIn(i, ids, i)
        # 12/27 공연은 자정 롤오버로 공개 일정에서 통째로 빠질 수 있다 — 그 날짜 일정이 남아 있을 때만 남긴 쪽의 존재를 확인한다.
        has_dec27 = any(str(e.get("start") or "")[:10] == "2026-12-27" for e in doc["events"])
        for i in self.KEPT_IDS:
            if has_dec27:
                self.assertIn(i, ids, i)
            else:
                self.assertNotIn(i, ids, i)
        # ZIYOLA(록 밴드) 공연 자체는 chika 제외 — Requiem HARU. 공연은 혼합 공연 가능성이 있어 유지
        self.assertNotIn("auto-clubdrop-58428", ids)
        # 12/30 단발 공연이라 자정 롤오버로 공개 일정에서 빠질 수 있다 — 남는 것은 자정을 넘긴 심야 공연뿐이다.
        # (12/30→12/31 걸친 공연은 롤오버 뒤에도 남으므로 실제 종료일로 판단한다.)
        if any(str(e.get("start") or "")[:10] == "2026-12-30" and str(e.get("end") or e.get("start") or "")[:10] == "2026-12-30"
               and str(e.get("endAt") or "")[:10] in ("", "2026-12-30")
               for e in doc["events"]):
            self.assertIn("auto-clubdrop-56344", ids)
        else:
            self.assertNotIn("auto-clubdrop-56344", ids)
        # 같은 공연(같은 날짜·회장·제목)이 두 장으로 남지 않는다 (12/27 공연은 롤오버로 빠지면 생략)
        if has_dec27:
            by_start = [e for e in doc["events"] if e["start"] == "2026-12-27" and e["venueJa"].startswith("梅田amHALL")
                        and "みんがる" in e["artistJa"]]
            self.assertEqual(sorted(e["id"] for e in by_start), ["portal-idol-2e9e93015a", "portal-idol-537c98d45c"])
            luv = [e for e in doc["events"] if e["start"] == "2026-12-27" and "LuvHz" in e["artistJa"]]
            self.assertEqual([e["id"] for e in luv], ["auto-varon-58035"])
            hero = [e for e in doc["events"] if e["start"] == "2026-12-27" and "HEROINES" in e["artistJa"]
                    and "整理券" not in e["artistJa"]]
            self.assertEqual([e["id"] for e in hero], ["portal-zepp-5fad5c0ee3"])
        # seven♡Loves 2027-01-09: 잘못된 회장(Viblue EBISU) → 梅田ODYSSEY, 같은 공연은 1장만
        # (2027-01-01 재싱크: 수동 패치 행(portal-idol-896a2bc6e7 · 梅田ODYSSEY)이 정본으로 남고 TicketDive 중복 행이 빠졌다.)
        seven = [e for e in doc["events"] if e["start"] == "2027-01-09" and "seven♡Loves" in e["artistJa"]]
        self.assertEqual([e["id"] for e in seven], ["portal-idol-896a2bc6e7"])
        self.assertEqual(seven[0]["venueJa"], "梅田ODYSSEY")
        self.assertEqual(seven[0]["venueKo"], "우메다ODYSSEY")
        self.assertNotIn("Viblue", json.dumps(seven[0], ensure_ascii=False))
        self.assertIn("ODYSSEY", seven[0]["map"])

    def test_manual_patches_fix_seven_loves_venue_and_heroines_lineup(self):
        manual = idol.load_portal_manual()
        patch = manual["patches"]["portal-idol-896a2bc6e7"]
        self.assertEqual(patch["venue"], "梅田ODYSSEY")
        self.assertEqual(patch["station"], "")
        self.assertEqual(patch["searchQuery"], "Kita-Ward--Osaka--Japan")
        self.assertNotIn("viblue", patch["search"].lower())
        self.assertIn("梅田odyssey", patch["search"])
        self.assertEqual(patch["lineup"], ["Beloved", "きっと大切だった", "ハピネスクラッカー"])
        # HEROINES X'mas: 남긴 Zepp 공식 이벤트에 출연진 12팀을 병합
        zepp = manual["patches"]["portal-zepp-5fad5c0ee3"]["lineup"]
        self.assertEqual(len(zepp), 12)
        self.assertIn("夜光性アミューズ", zepp)
        # 실제 적용되면 값이 같은 이벤트는 다시 패치하지 않는다(캐시 문서 재기록 방지)
        ev = {"id": "portal-idol-896a2bc6e7", "venue": "梅田ODYSSEY", "station": "",
              "searchQuery": "Kita-Ward--Osaka--Japan", "search": patch["search"], "lineup": patch["lineup"]}
        _out, stats = idol.apply_portal_manual([ev], {"events": [], "patches": {"portal-idol-896a2bc6e7": patch}},
                                               datetime.date(2026, 12, 27))
        self.assertEqual(stats["manual_patched"], 0)


class CircuitVenuePatchTests(unittest.TestCase):
    """OSAKA GIRLS GIRLS circuit!! (2027-02-21) — 4개 회장·제1탄 16팀 보강.

    공식 TicketDive https://t-dv.com/ogg_0221 / Zeela 상세 https://osaka-zeela.jp/schedule/detail/50854 확인값.
    """

    EID = "auto-zeela-50854"
    VENUES_KO = "BANANA HALL · amhall · BANGBOO · Zeela"
    VENUES_JA = "BANANA HALL / amhall / BANGBOO / Zeela"
    LINEUP = [
        "AQUAPLANET", "君に、胸キュン。", "サクヤコノハナ", "シンデレラ宣言！",
        "SPRISE", "W.ダブルヴィー", "NANIWA NOISE", "虹色の飛行少女",
        "ヒロインズ研究生大阪", "Fille mimi", "メイビーME", "metarium",
        "Melty BeaR", "RAViDAVi", "ルルネージュ", "ワッツ◎さーくる",
    ]

    def test_patch_applies_to_auto_event(self):
        ev = {"id": self.EID, "venue": "우메다 Zeela", "tour": "梅田Zeela 공식 스케줄 자동 수집",
              "lineup": ["【第一弾】AQUAPLANET", "FIlle mimi"]}
        self.assertEqual(idol.apply_event_patches([ev]), 1)
        self.assertEqual(ev["venue"], self.VENUES_KO)
        self.assertEqual(ev["venueJa"], self.VENUES_JA)
        self.assertEqual(ev["lineup"], self.LINEUP)
        self.assertEqual(len(ev["lineup"]), 16)
        # 같은 값을 다시 적용하면 바뀌는 게 없다(캐시 문서 재기록 방지)
        self.assertEqual(idol.apply_event_patches([ev]), 0)
        # 모듈 상수에도 같은 보강이 들어 있다
        self.assertEqual(idol.EVENT_FIELD_PATCHES[self.EID]["venue"], self.VENUES_KO)

    def test_planner_data_has_four_venues_and_official_ticket_schedule(self):
        doc = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        ev = next(e for e in doc["events"] if e["id"] == self.EID)
        for name in ("BANANA HALL", "amhall", "BANGBOO", "Zeela"):
            self.assertIn(name, ev["venueKo"])
            self.assertIn(name, ev["venueJa"])
        self.assertEqual(ev["venueKo"], self.VENUES_KO)
        self.assertEqual(ev["venueJa"], self.VENUES_JA)
        self.assertEqual(ev["priceJpy"], 4000)
        self.assertEqual(ev["timeKo"], "OPEN 10:30 / START 11:00")
        self.assertEqual(ev["ticketSales"][0]["start"], "2026-12-26T20:00+09:00")
        self.assertEqual(ev["ticketSales"][0]["end"], "2027-01-04T23:59+09:00")
        self.assertEqual(ev["ticketSales"][1]["start"], "2027-01-05T20:00+09:00")
        self.assertEqual(ev["ticketSales"][1]["end"], "2027-02-21T23:59+09:00")
        self.assertEqual(ev["walkIn"], "ok")
        self.assertEqual(ev["walkInNoteKo"], "당일권 +¥1,000")
        # 내부 수집 문구가 아니라 서킷 안내로 교체됐다
        self.assertNotIn("자동 수집", ev["tourKo"])
        self.assertNotIn("自動収集", ev["tourJa"])
        self.assertIn("4개 회장", ev["tourKo"])

    def test_lineup_teams_match_team_db_and_card_chips(self):
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))["teams"]
        exact = {t["name"] for t in teams}
        by_norm = {idol._norm_name(t["name"]): t for t in teams}
        page = _full_page()
        start = page.find('data-id="%s"' % self.EID)
        self.assertGreater(start, 0)
        card = page[start:page.find("</article>", start)]
        for name in self.LINEUP:
            # 팀 DB 정본 표기와 공백만 다를 수 있다(MeltyBeaR ↔ 공식 'Melty BeaR') — 정규화 이름으로 같은 레코드에 연결된다
            self.assertTrue(name in exact or idol._norm_name(name) in by_norm, name)
            self.assertIn(idol._norm_name(name), by_norm, name)
            self.assertIn('data-team="%s"' % name, card)  # 출연 칩 → 팀 팝업(.team-link)
        self.assertEqual(card.count('class="act-chip team-link"'), 16)
        self.assertIn('data-ko="%s"' % self.VENUES_KO, card)
        self.assertNotIn("우메다 Zeela", card)

    def test_venue_master_entry_shows_all_four_venues(self):
        v = idol.venue_info(self.VENUES_KO)
        self.assertIsNotNone(v)
        self.assertEqual(v["name_ja"], self.VENUES_JA)
        self.assertTrue(v["address"])
        self.assertEqual(v["address"], "大阪市北区堂山町・曽根崎2（4会場）")


class AirFesOsakaPatchTests(unittest.TestCase):
    """AIR FES OSAKA 2027 -新春SP- (portal-idol-1dc6d74210) — 공식 플라이어 기준 시간·요금·당일권·문구 정리.

    공식 플라이어(うぃるめり！ @willmerry_idol 2027-01-03 포스트 이미지): OPEN 10:50 / START 11:20 ·
    優先 ¥5,000 / 一般 ¥2,500 · 当日 各+¥500（1D別途+drink）· TicketDive https://ticketdive.com/event/AIRFES20270103.
    TicketDive 상세 stage 도 open 10:50 / start 11:20 으로 일치한다.
    """

    EID = "portal-idol-1dc6d74210"

    def test_patch_applies_to_auto_event(self):
        ev = {"id": self.EID, "time": "OPEN 11:00 / START 11:30", "openTime": "11:00",
              "startTime": "11:30", "timeText": "", "price": "",
              "tour": "전국 아이돌 일정 포털 자동 수집 (아이돌현장)", "walkIn": "unknown"}
        self.assertEqual(idol.apply_event_patches([ev]), 1)
        self.assertEqual(ev["time"], "OPEN 10:50 / START 11:20")
        self.assertEqual(ev["timeJa"], "OPEN 10:50 / START 11:20")
        self.assertEqual(ev["openTime"], "10:50")
        self.assertEqual(ev["startTime"], "11:20")
        self.assertEqual(ev["timeText"], "OPEN 10:50 / START 11:20")
        self.assertEqual(ev["price"], "우선 ¥5,000 / 일반 ¥2,500 (+1D)")
        self.assertEqual(ev["price_ja"], "優先 ¥5,000 / 一般 ¥2,500（+1D）")
        self.assertEqual(ev["tour"], "신춘 SP · 우선 ¥5,000 / 일반 ¥2,500 (+1D)")
        self.assertEqual(ev["tourJa"], "新春SP · 優先 ¥5,000 / 一般 ¥2,500（+1D）")
        self.assertEqual(ev["walkIn"], "ok")
        self.assertEqual(ev["walkInNoteKo"], "당일권 +¥500")
        self.assertEqual(ev["walkInNoteJa"], "当日券 +¥500")
        self.assertNotIn("자동 수집", ev["tour"] + ev["tourJa"])
        # 같은 값을 다시 적용하면 바뀌는 게 없다(캐시 문서 재기록 방지)
        self.assertEqual(idol.apply_event_patches([ev]), 0)
        # 최저 가격은 일반 ¥2,500 (우선 ¥5,000 보다 낮다)
        self.assertEqual(idol.event_price_jpy(ev), 2500)

    def test_patch_overrides_unknown_walkin_from_enrichment(self):
        # TicketDive 캐시의 walkIn="unknown" 이 보강 단계에서 패치값을 되돌려도
        # 뒤이은 재적용으로 공식 확인값(ok +¥500)이 유지돼야 한다.
        ev = {"id": self.EID}
        idle = [dict(ev)]
        self.assertEqual(idol.apply_event_patches(idle), 1)
        idle[0].update({"walkIn": "unknown"})
        self.assertEqual(idol.apply_event_patches(idle), 1)
        self.assertEqual(idle[0]["walkIn"], "ok")
        self.assertEqual(idle[0]["walkInNoteKo"], "당일권 +¥500")

    def test_planner_data_has_official_time_price_and_walkin(self):
        doc = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        ev = next(e for e in doc["events"] if e["id"] == self.EID)
        self.assertEqual(ev["timeKo"], "OPEN 10:50 / START 11:20")
        self.assertEqual(ev["timeJa"], "OPEN 10:50 / START 11:20")
        self.assertEqual(ev["t0"], "11:20")
        self.assertEqual(ev["t1"], "13:20")
        self.assertEqual(ev["cal"]["start"], "20270103T022000Z")
        self.assertEqual(ev["priceJpy"], 2500)
        self.assertEqual(ev["walkIn"], "ok")
        self.assertEqual(ev["walkInNoteKo"], "당일권 +¥500")
        self.assertEqual(ev["walkInNoteJa"], "当日券 +¥500")
        self.assertEqual(ev["tourKo"], "신춘 SP · 우선 ¥5,000 / 일반 ¥2,500 (+1D)")
        self.assertEqual(ev["tourJa"], "新春SP · 優先 ¥5,000 / 一般 ¥2,500（+1D）")
        self.assertNotIn("자동 수집", ev["tourKo"])
        self.assertNotIn("自動収集", ev["tourJa"])
        self.assertEqual(ev["ticketUrl"], "https://ticketdive.com/event/AIRFES20270103")
        self.assertEqual(ev["ticketSales"][0]["start"], "2026-12-27T20:00+09:00")
        self.assertEqual(ev["ticketSales"][0]["end"], "2027-01-03T22:00+09:00")

    def test_card_reflects_new_time_price_and_walkin(self):
        page = _full_page()
        start = page.find('data-id="%s"' % self.EID)
        self.assertGreater(start, 0)
        card = page[start:page.find("</article>", start)]
        self.assertIn('data-t0="11:20"', card)
        self.assertIn('data-ics-start="20270103T022000Z"', card)
        self.assertIn('<span class="time-chip" data-ko="OPEN 10:50 / START 11:20" '
                      'data-ja="OPEN 10:50 / START 11:20">OPEN 10:50 / START 11:20</span>', card)
        self.assertIn('data-ko="우선 ¥5,000 / 일반 ¥2,500 (+1D)" data-ja="優先 ¥5,000 / 一般 ¥2,500（+1D）"', card)
        self.assertIn('class="sale-line" data-walkin="ok"', card)
        self.assertIn('data-ko="당일권 가능" data-ja="当日券あり"', card)
        self.assertIn('data-ko="근거: 당일권 +¥500" data-ja="根拠: 当日券 +¥500"', card)
        self.assertNotIn("자동 수집", card)
        self.assertNotIn("自動収集", card)
        self.assertNotIn("OPEN 11:00 / START 11:30", card)

    def test_rising_miko_duplicate_dropped_and_dinozoru_two_shows_kept(self):
        # RISING 巫女公演: 같은 공연(idolgenba vs TicketDive) 1쌍 → TicketDive 쪽만 정리
        self.assertIn("portal-tick-0dc337793f", idol.DUPLICATE_EVENT_DROP_IDS)
        self.assertNotIn("portal-idol-30a88ae011", idol.DROPPED_EVENT_IDS)
        doc = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        ids = {e["id"] for e in doc["events"]}
        self.assertNotIn("portal-tick-0dc337793f", ids)
        self.assertIn("portal-idol-30a88ae011", ids)
        # 도쿄 확장(2026-12-27)으로 'COUNTER FES - NEW RISING -'(아사쿠사 하카게키죠) 가 생겨
        # 제목의 RISING 만 보면 걸린다 — 공연명 'RISING 巫女公演' 으로 좁힌다.
        rising = [e for e in doc["events"] if e["start"] == "2027-01-03" and "RISING 巫女公演" in e["artistJa"]]
        self.assertEqual([e["id"] for e in rising], ["portal-idol-30a88ae011"])
        # ディノゾール 冬子・REX生誕: 昼 対バン編(11:40/12:10, TIGET 548241) vs 夜 生誕クエスト(17:30, TIGET 543273)
        # — TIGET 이벤트 ID·개장 시각이 달라 별개 공연 → 둘 다 유지
        self.assertIn("auto-varon-58550", ids)
        self.assertIn("portal-tige-4851eafbdc", ids)
        self.assertNotIn("auto-varon-58550", idol.DROPPED_EVENT_IDS)
        self.assertNotIn("portal-tige-4851eafbdc", idol.DROPPED_EVENT_IDS)


class AkaneQa20261228BatchTests(unittest.TestCase):
    """2026-12-28 아카네 전수 QA(akane_qa_20261228.csv) 확정 174건 — 공연 33 · 팀 76 · 별칭 65 회귀."""

    # 공연 「지하 제외/재분류 추천」 33건 중 이미 빠진 脱出ゲーム(portal-tick-7b1a1586bc)을 뺀 32건 (+ auto-beyond-56137 과
    # 같은 공연의 TicketDive 중복 행 portal-tick-918d6d5c74).
    DROPPED_EVENT_IDS = (
        "portal-even-a2368aeba2", "portal-even-83c911bba3", "portal-even-f9fa18b0a3", "portal-even-e1a10784bb",
        "portal-even-80ee32f000", "auto-clubdrop-45490", "auto-starlounge-25862", "auto-heartsplus-3cff006906",
        "portal-idol-0bd7eb99ae", "auto-starlounge-25682", "auto-marz-44913", "auto-beyond-56137",
        "auto-marz-48236", "auto-shangrila-9852", "portal-even-39b0abbc31", "portal-gori-ce69a180e9",
        "auto-starlounge-25753", "auto-goodman-47290", "auto-starlounge-25839", "auto-deseo-e07a647adb",
        "portal-idol-fcf768df11", "portal-idol-f6025e141b", "portal-even-5e7fd75c1b", "portal-even-04343fd42c",
        "portal-even-5b1f02d548", "portal-live-8e357b285c", "portal-even-265e783d06", "portal-even-00ddb0eb5b",
        "portal-even-27fad8bdf6", "portal-even-0151439b2b", "portal-even-345b9b819c", "auto-heartsnext-5028223405",
    )
    # 같은 공연·시리즈의 중복/형제 회차 6건 — 같은 제외 판단이 적용돼야 하는 행: auto-beyond-56137 의 TicketDive 중복 1건 +
    # 성우 이벤트 시리즈의 숨은 1부/2부·2회째·3회째 5건(빼지 않으면 merge 중복 규칙이 가렸던 회차가 드러난다).
    SIBLING_EVENT_IDS = (
        "portal-tick-918d6d5c74", "portal-even-8d4ddb7f77", "portal-even-9d5b6931ad",
        "portal-even-47f8b2e4b4", "portal-even-84d52d183f", "portal-even-c5aba55a93",
    )
    # 팀 「지하 팀 제외/재분류 추천」 33개 — 전부 artist (category · target_type)
    RECLASS_ARTIST = (
        "DJ EVANGELION", "DJ Noriken", "DJ Shimamura", "DJシーザー",
        "DJダイノジ", "DJ和", "DJ後藤まりこ", "Days,near LAND",
        "電脳ヒメカ", "DeNeel", "Lavt", "NEE",
        "muque", "実波真白", "吉武千颯", "濵川明那",
        "鶴野有紗", "中井和哉", "入野自由", "古川慎",
        "大橋誉志光", "天﨑滉平", "小澤亜李", "川島零士",
        "斉藤壮馬", "緑川光", "蒼井翔太", "豊永利行",
        "近藤孝行", "野島健児", "野島裕史", "阪口大助",
        "雨宮天",
    )
    # 팀 「DB 제외 25개 + DB 제외/정규화 18개」 43개 — 팀 이름이 아닌 행사명·플레이스홀더·역할 주석
    NON_TEAM_NAMES = (
        "ANISAMA FUKUOKA 2027", "ARABAKI ROCK FEST.27", "COMING KOBE27",
        "COUNTDOWN＋Alpha 2026→2027", "DEAD POP FESTiVAL 2027", "GMO SONIC 2027",
        "GO OUT JAMBOREE 2027", "KOBE MELLOW CRUISE 2027", "LISANI! TOKYO 2027",
        "MEGA VEGAS 2027", "SAKAE SP-RING 2027", "STARCORE MUSIC 年末感謝祭",
        "SYNCHRONICITY'27", "VIVA LA ROCK 2027", "docomo presents THE MUSIC STADIUM 2027",
        "その他", "and more...?", "《DJ》",
        "《客演》", "なし", "シークレットゲスト",
        "ワンマンライブ", "主催ライブ", "他",
        "定期ライブ", "B. 和佐田達彦 / Ds. ファンキー末吉", "Ba. 永田雄樹 (JABBERLOOP / POLYPLUS)",
        "Ba.IKUO", "Cl. Akane", "Cl. 辻本美博 (POLYPLUS / Calmera)",
        "DJ shotac", "Dr. 横田誓哉 (chang Project)", "Gt. 橋本孝太",
        "Gt.Kenshiro", "MC Kai", "O.A. ミズキ弾き語り(仮)",
        "Shom [DJ] Kimists(THE GAME SHOP", "UNVEIL【DJ】Kimists(THE GAME SHOP)", "Vo. 二井原実 / G. 橘高文彦",
        "dj: PMcK/bodymovers", "ビンゴ大会 (やすだ司会)", "枕芸者しと ワンマンライブ",
        "柊優花（声のみ）",
    )
    # 별칭 「병합 추천」 65개 중 이번에 새로 aliasOf 로 연결한 16쌍 (나머지 49쌍은 이미 연결돼 있었다)
    NEW_ALIASES = {
        "DA•BAMBI": "DA・BAMBI",
        "虹色幻想曲〜プリズムファンタジア〜": "虹色幻想曲～プリズム・ファンタジア～",
        "まちだガールズクワイア": "まちだガールズ・クワイア",
        "Re:♡": "Re:♡【りらいく】",
        "べロティカ": "ベロティカ",
        "MOZU": "MØZU",
        "#PANnana": "#PANnana-パンダの指は実は7本ある。-",
        ".BPM": "ドットビーピーエム",
        "Sophia la Mode": "Sophià la Mode",
        "spiralia": "spiralia【スピラリア】",
        "ELEVYZ [ONEMAN]": "ELEVYZ",
        "きのホ｡(kinopo)": "きのホ。",
        "ミスティア!(Mystear)": "ミスティア！",
        "うゆみゆう(兎遊みゆう)": "うゆみゆう",
        "ウイバナ Webana. (We=MUKASHIBANASHI)": "ウイバナ         webana.",
        "中夢結（なかゆめり）": "中夢結",
    }


    def test_event_exclusions_registered_and_absent_from_public_artifacts(self):
        for eid in self.DROPPED_EVENT_IDS:
            self.assertIn(eid, idol.MANUAL_DROP_EVENT_IDS)
            self.assertIn(eid, idol.DROPPED_EVENT_IDS)
        for eid in self.SIBLING_EVENT_IDS:
            self.assertIn(eid, idol.MANUAL_DROP_EVENT_IDS)
            self.assertIn(eid, idol.DROPPED_EVENT_IDS)
        # 脱出ゲーム(portal-tick-7b1a1586bc)은 앞선 규칙으로 이미 빠졌다 — 수동 목록에 또 넣지 않는다.
        self.assertNotIn("portal-tick-7b1a1586bc", idol.MANUAL_DROP_EVENT_IDS)
        # 33건(및 같은 공연·시리즈 6건) 밖의 이벤트는 이 목록으로 지우지 않는다.
        self.assertNotIn("auto-shangrila-9847", idol.MANUAL_DROP_EVENT_IDS)  # HITORI-ATELIER = 확인 필요(보류)
        kept, dropped = idol.drop_duplicate_events([{"id": i} for i in self.DROPPED_EVENT_IDS])
        self.assertEqual(kept, [])
        self.assertEqual(dropped, len(self.DROPPED_EVENT_IDS))
        for rel in ("data/idol_planner_events.json", "data/idol_portal_events.json",
                    "data/idol_events_auto.json", "data/idol_availability.json"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for eid in self.DROPPED_EVENT_IDS + self.SIBLING_EVENT_IDS:
                self.assertNotIn(eid, text, "%s still contains %s" % (rel, eid))
        page = _full_page()
        for eid in self.DROPPED_EVENT_IDS + self.SIBLING_EVENT_IDS:
            self.assertNotIn('data-id="%s"' % eid, page)

    def test_non_team_names_filtered_from_team_db_only(self):
        for name in self.NON_TEAM_NAMES:
            self.assertTrue(idol.is_placeholder_team_name(name), name)
        # 실제 활동 아이돌·기존 정상 팀명은 그대로 둔다(오탐 0).
        for name in ("タイトル未定", "I♡DEVIL", "Devil ANTHEM.", "Dr.CUTTER", "G.O.A.T.",
                     "マシンガンエチケット", "Appare!(天晴れ！原宿)", "アブソプ(Absopetus)", "TBA友の会"):
            self.assertFalse(idol.is_placeholder_team_name(name), name)
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        names = {t["name"] for t in teams["teams"]}
        for name in self.NON_TEAM_NAMES:
            self.assertNotIn(name, names)
        # 행사명·플레이스홀더를 빼도 공연(이벤트) 자체는 유지한다.
        events = [{"id": "qa-20261228-1", "cat": "oshi", "targetType": "artist", "format": "fes",
                   "artist": "ARABAKI ROCK FEST.27", "start": "2027-04-24",
                   "lineup": ["その他", "《DJ》", "B. 和佐田達彦 / Ds. ファンキー末吉", "I♡DEVIL"]}]
        doc, _ = idol.build_teams_doc(events, {}, datetime.datetime(2026, 12, 28, 9, 0))
        self.assertEqual({t["name"] for t in doc["teams"]}, {"I♡DEVIL"})
        kept, dropped = idol.drop_non_idol_band_events(events)
        self.assertEqual((len(kept), dropped), (1, 0))

    def test_reclassified_teams_follow_artist_badge_rule(self):
        events = [{"id": "qa-20261228-2", "cat": "chika", "portal": True, "auto": True,
                   "artist": "QA 声優·DJ·バンド", "lineup": list(self.RECLASS_ARTIST)}]
        doc, _ = idol.build_teams_doc(events, {}, datetime.datetime(2026, 12, 28, 9, 0))
        by = {t["name"]: t for t in doc["teams"]}
        for name in self.RECLASS_ARTIST:
            self.assertEqual(by[name]["category"], "artist", name)
            self.assertEqual(by[name]["target_type"], "artist", name)
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        pub = {t["name"]: t for t in teams["teams"]}
        for name in self.RECLASS_ARTIST:
            row = pub.get(name)   # 날짜 롤오버로 팀 DB에서 빠졌으면 건너뜀
            if row is not None:
                self.assertEqual(row.get("category"), "artist", name)
                self.assertEqual(row.get("target_type"), "artist", name)

    def test_alias_merges_link_alias_of_without_cycles_or_profile_overwrite(self):
        profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        pnorm = {idol._norm_name(p["name"]): p for p in profiles["teams"]}
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        by = {t["name"]: t for t in teams["teams"]}
        for alias, canon in self.NEW_ALIASES.items():
            canon_prof = pnorm.get(idol._norm_name(canon))
            self.assertIsNotNone(canon_prof, canon)
            self.assertIn(alias, canon_prof.get("aliases") or [], canon)
            self.assertNotIn(idol._norm_name(alias), pnorm, alias)  # 별칭 중복 프로필은 정본으로 합쳤다
            self.assertNotEqual(idol._norm_name(alias), idol._norm_name(canon), alias)
            row = by.get(alias)
            if row is not None:  # 공개 팀 DB 별칭 행
                self.assertEqual(idol._norm_name(row.get("aliasOf") or ""), idol._norm_name(canon), alias)
                self.assertNotIn("photo", row, alias)  # 정본 프로필 사본 없음
            canon_row = by.get(canon)
            if canon_row is not None:
                self.assertIn(alias, canon_row.get("aliases") or [], canon)
        # 순환 별칭 0 — 새로 연결한 정본이 다시 다른 별칭의 alias 가 되지 않는다.
        alias_keys = {idol._norm_name(a) for a in self.NEW_ALIASES}
        for canon in self.NEW_ALIASES.values():
            self.assertNotIn(idol._norm_name(canon), alias_keys, canon)
        # 합성 이벤트로도 build_teams_doc 이 aliasOf 를 붙이는지 확인한다.
        ev = dict(EV)
        ev["artist"] = "QA alias check"
        ev["lineup"] = ["MOZU", "MØZU", "Re:♡", "Re:♡【りらいく】", "うゆみゆう(兎遊みゆう)", "うゆみゆう"]
        now = datetime.datetime(2026, 12, 28, 0, 0, tzinfo=idol.JST)
        doc, _ = idol.build_teams_doc([ev], idol.load_team_profiles(), now)
        row = next(t for t in doc["teams"] if t["name"] == "MOZU")
        self.assertEqual(row.get("aliasOf"), "MØZU")
        self.assertNotIn("photo", row)
        row2 = next(t for t in doc["teams"] if t["name"] == "うゆみゆう(兎遊みゆう)")
        self.assertEqual(row2.get("aliasOf"), "うゆみゆう")



class AkaneQa20261228ConfirmBatchTests(unittest.TestCase):
    """2026-12-28 아카네 전수 QA(akane_qa_20261228.csv) '확인 필요' 중 팀 49건 · 별칭 24쌍 근거 검증 후 확정 정리."""

    # 「메이저 아이돌 분류」 15건 중 팀 DB에 남아 있는 8팀 — category=major · target_type=idol
    MAJOR = (
        "FRUITS ZIPPER", "Snow Man", "Aぇ! group", "HANA(B-RAVE所属ガールズグループ)",
        "ILLIT", "乃木坂46", "超ときめき♡宣伝部", "ももいろクローバーZ",
    )
    # 비아이돌 확정 — 밴드·솔로 아티스트·성우·DJ 11 (category·target_type 모두 artist)
    ARTIST = (
        "前澤(@maezawa_lab)", "前田佳織里", "ウルトラ寿司ふぁいやー", "JILUKA", "サカナクション",
        "すごいバンド名にしたかった。", "Goo Goo Goo", "Jo(ex.SOLZICK)",
        "ハヤシケイ", "三島想平", "大石裕太郎",
    )
    # 출연 형태 주석((O.A)/(BAND SET))만 붙어 있던 5개 → 주석을 떼고 실제 이름으로 정리
    NOTE_FIXES = {
        "Goo Goo Goo (O.A)": "Goo Goo Goo",
        "あま神まりあ(BAND SET)": "あま神まりあ",
        "ハヤシケイ(BAND SET)": "ハヤシケイ",
        "三島想平(BAND SET)": "三島想平",
        "大石裕太郎(BAND SET)": "大石裕太郎",
    }
    # 별칭 24쌍 중 이번에 근거로 확정해 정본 profiles.aliases 에 넣은 15쌍 (이하 「이미 연결 10쌍」 외)
    NEW_ALIASES = {
        "±♡(ex.MeMeQ)": "±♡（プラマイハート）",
        "ベンジャス!(ex.BenjaminJasmine)": "ベンジャス！",
        "逆転ねこぱんちっ！(ex.#あんのわーるど)": "逆転ねこぱんちっ！",
        "Lily(アイドル)": "Lily",
        "Magi(アイドル)": "Magi",
        "zocx（荼緒あいみ・天國３ゅ姫・千椿真夢)": "ZOCX",
        "Aurora(アイドル)": "Aurora",
        "Cotton Candy (京都女子大学)": "Cotton Candy",
        "SUZUNE(鈴音)": "SUZUNE",
        "松永天馬(アーバンギャルド)": "松永天馬",
        "西尾桃子（Mi'Line Hearts）": "西尾桃子",
        "日向坂46": "히나타자카46 (日向坂46)",
        "櫻坂46": "사쿠라자카46 (櫻坂46)",
        "ワガマき": "ワガママきいて??",
        "來未あい": "来未あい",
    }
    # 확인 결과 별개 팀/별개 활동이라 병합하지 않은 2쌍
    # · シャルロット(유스프로덕션·도쿄·7인) vs Charlotte(오사카·다른 멤버 5인) — 동명이인
    # · Lexari♡R vs PRiYAnCeR — Kwan 이 두 팀에 兼任하는 별개 그룹
    HELD = {
        "シャルロット": "Charlotte",
        "Lexari♡R": "PRiYAnCeR",
    }

    def test_major_and_artist_classification(self):
        for n in self.MAJOR:
            k = idol._norm_name(n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "major", n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "idol", n)
        for n in self.ARTIST:
            k = idol._norm_name(n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        pub = {t["name"]: t for t in teams["teams"]}
        for n in self.MAJOR:
            row = pub.get(n)
            if row is not None:   # 날짜 롤오버로 팀 DB에서 빠졌으면 건너뜀
                self.assertEqual(row.get("category"), "major", n)
                self.assertEqual(row.get("target_type"), "idol", n)
        for n in self.ARTIST:
            row = pub.get(n)
            if row is not None:
                self.assertEqual(row.get("category"), "artist", n)
                self.assertEqual(row.get("target_type"), "artist", n)

    def test_merry_pop_excluded_and_note_suffix_cleaned(self):
        self.assertTrue(idol.is_placeholder_team_name("MERRY POP (GRINOAH · Lumi Prima 외)"))
        for old, new in self.NOTE_FIXES.items():
            self.assertEqual(idol._team_clean(old), new, old)
            self.assertFalse(idol.is_placeholder_team_name(new), new)
        events = [{"id": "qa-confirm-1", "cat": "chika", "auto": True, "portal": True,
                   "artist": "QA 확인 필요 배치",
                   "lineup": list(self.NOTE_FIXES) + ["MERRY POP (GRINOAH · Lumi Prima 외)", "GRINOAH", "Lumi Prima"]}]
        doc, _ = idol.build_teams_doc(events, idol.load_team_profiles(), datetime.datetime(2026, 12, 28, 9, 0))
        # 2026-12-29 라운드4 — 프로필만 있는 3팀(PROFILE_ONLY_TEAM_KEYS)은 이벤트가 없어도 팀 행으로 포함되므로 비교에서 뺀다.
        # 2026-12-31 롤오버 수리 — PROFILE_ONLY_TEAM_KEYS 에 랭킹 프로필 보유 팀(동적 유지 목록)이 더해져 GRINOAH · Lumi Prima 도
        #  합성 이벤트 없이 팀 행으로 포함된다. 라인업 팀 행이 만들어졌는지는 PROFILE_ONLY 가 아닌 이름으로 확인한다.
        by = {t["name"]: t for t in doc["teams"]
              if idol._norm_name(t["name"]) not in idol.PROFILE_ONLY_TEAM_KEYS}
        self.assertEqual(set(by), {"Goo Goo Goo", "あま神まりあ", "ハヤシケイ", "三島想平", "大石裕太郎"})
        all_names = {t["name"] for t in doc["teams"]}
        for n in ("GRINOAH", "Lumi Prima"):
            self.assertIn(n, all_names, n)
        self.assertEqual(by["あま神まりあ"]["target_type"], "idol")       # あま神まりあ = 오사카 아이돌 그룹
        for n in ("Goo Goo Goo", "ハヤシケイ", "三島想平", "大石裕太郎"):
            self.assertEqual(by[n]["category"], "artist", n)
            self.assertEqual(by[n]["target_type"], "artist", n)
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        names = {t["name"] for t in teams["teams"]}
        self.assertNotIn("MERRY POP (GRINOAH · Lumi Prima 외)", names)
        for old in self.NOTE_FIXES:
            self.assertNotIn(old, names)
        # 같은 공연의 다른 출연진(GRINOAH·Lumi Prima)은 팀 DB에 그대로 남는다(행사명만 뺐다).
        self.assertIn("GRINOAH", names)
        self.assertIn("Lumi Prima", names)

    def test_alias_merges_without_cycles_or_overwrite(self):
        profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        pnorm = {idol._norm_name(p["name"]): p for p in profiles["teams"]}
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        by = {t["name"]: t for t in teams["teams"]}
        for alias, canon in self.NEW_ALIASES.items():
            cp = pnorm.get(idol._norm_name(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], canon)
            self.assertNotIn(idol._norm_name(alias), pnorm, alias)   # 별칭 중복 프로필은 정본으로 합쳤다
            self.assertNotEqual(idol._norm_name(alias), idol._norm_name(canon), alias)
            row = by.get(alias)
            if row is not None:
                self.assertEqual(idol._norm_name(row.get("aliasOf") or ""), idol._norm_name(canon), alias)
                self.assertNotIn("photo", row, alias)
            crow = by.get(canon)
            if crow is not None:
                self.assertIn(alias, crow.get("aliases") or [], canon)
        # 병합한 중복 프로필 2개(ワガマき·來未あい)는 목록에서 사라지고 멤버 정보는 정본에만 남는다.
        self.assertNotIn(idol._norm_name("ワガマき"), pnorm)
        self.assertNotIn(idol._norm_name("來未あい"), pnorm)
        self.assertEqual(len(pnorm[idol._norm_name("ワガママきいて??")].get("memberProfiles") or []), 5)
        # 순환 별칭 0 — 정본이 다른 별칭의 alias 가 되지 않는다.
        for alias, canon in self.NEW_ALIASES.items():
            self.assertNotIn(idol._norm_name(canon), {idol._norm_name(a) for a in self.NEW_ALIASES})
            cur = canon
            seen = set()
            while True:
                k = idol._norm_name(cur)
                self.assertNotIn(k, seen, canon)
                seen.add(k)
                nxt = None
                for p in profiles["teams"]:
                    if k in [idol._norm_name(a) for a in (p.get("aliases") or [])] and idol._norm_name(p["name"]) != k:
                        nxt = p["name"]
                        break
                if not nxt:
                    break
                cur = nxt
        # 보류 2쌍은 병합하지 않는다.
        for alias, canon in self.HELD.items():
            cp = pnorm.get(idol._norm_name(canon))
            if cp is not None:
                self.assertNotIn(alias, cp.get("aliases") or [], alias)
            row = by.get(alias)
            if row is not None:
                self.assertIsNone(row.get("aliasOf"), alias)
        # 기존 별칭(シャルロット(ユースプロダクション) → シャルロット)은 그대로 유지된다.
        cp = pnorm.get(idol._norm_name("シャルロット"))
        self.assertIn("シャルロット(ユースプロダクション)", cp.get("aliases") or [])
        # 합성 이벤트로도 build_teams_doc 이 새 aliasOf 를 붙이는지 확인한다.
        ev = dict(EV)
        ev["artist"] = "QA alias confirm check"
        ev["lineup"] = ["Aurora(アイドル)", "Aurora", "Cotton Candy (京都女子大学)", "Cotton Candy",
                        "ワガマき", "ワガママきいて??", "MERRY POP (GRINOAH · Lumi Prima 외)"]
        now = datetime.datetime(2026, 12, 28, 0, 0, tzinfo=idol.JST)
        doc, _ = idol.build_teams_doc([ev], idol.load_team_profiles(), now)
        rows = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(rows["Aurora(アイドル)"].get("aliasOf"), "Aurora")
        self.assertEqual(rows["Cotton Candy (京都女子大学)"].get("aliasOf"), "Cotton Candy")
        self.assertEqual(rows["ワガマき"].get("aliasOf"), "ワガママきいて??")
        self.assertNotIn("MERRY POP (GRINOAH · Lumi Prima 외)", rows)
        self.assertNotIn("photo", rows["Aurora(アイドル)"])



class T402VkeiTeddyTests(unittest.TestCase):
    """2026-12-28 T-402 세나님 제보 정리 — テディアンドロイド 보강 · V계 밴드 5팀 artist 분리 · THE SPOOKY#6 공연 제외."""

    VKEI = ("ジグソウ", "月時雨に花束を", "FUR", "蜈蚣", "ミスイ")
    DROP_ID = "auto-zirco-53468"
    TEDDY_MEMBERS = ("なき", "らい", "桜 れき", "甘宮 ねむ", "おず", "りきや", "そら")
    TEDDY_HANDLES = ("_naki_q", "AT_FlELD", "reki_tibibou", "l1lnemu", "__oz__y", "Rikiya_TA", "Sora_Teddy_")
    BAND_LINKS = {
        "ジグソウ": ("https://x.com/jigsaw_offi", "https://jigsaw-official.jp/"),
        "月時雨に花束を": ("https://x.com/tksg_info", None),
        "FUR": ("https://x.com/FUR_OFFICIAL_X", "https://fur-official.com/"),
        "蜈蚣": ("https://x.com/Status_Unknown4", None),
        "ミスイ": ("https://x.com/misui_official", "https://www.misui-official.com/"),
    }
    BAND_MEMBERS = {"ジグソウ": 4, "月時雨に花束を": 4, "FUR": 5, "蜈蚣": 5, "ミスイ": 5}

    @classmethod
    def setUpClass(cls):
        cls.profiles = {t["name"]: t for t in json.loads(
            (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))["teams"]}
        cls.teams = {t["name"]: t for t in json.loads(
            (ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))["teams"]}
        cls.social = json.loads((ROOT / "data" / "team_social.json").read_text(encoding="utf-8"))["teams"]
        cls.planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        cls.avail = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        cls.html = _full_page()

    def test_ko_readings_fixed(self):
        self.assertEqual(idol.ja_to_ko("月時雨に花束を"), "쓰키시구레니 하나타바오")
        self.assertEqual(idol.ja_to_ko("テディアンドロイド"), "테디 안드로이드")

    def test_vkei_overrides_and_event_drop(self):
        for n in self.VKEI:
            k = idol._norm_name(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
        self.assertIn(self.DROP_ID, idol.MANUAL_DROP_EVENT_IDS)
        self.assertIn(self.DROP_ID, idol.DROPPED_EVENT_IDS)
        # 자동 동기화로 artist 가 된 ゴスペラーズ 도 category artist (아티스트 地下 배지 금지 가드)
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(idol._norm_name("ゴスペラーズ")), "artist")
        # 같은 밴드의 다른 V계 공연(1/7 ジグソウ 원맨 등)은 이름 규칙으로 지우지 않는다 — 팀의 artist 분리가 남도록.
        self.assertNotIn("ジグソウ", idol.extra_sources.NON_IDOL_BAND_NAMES if hasattr(idol, "extra_sources") else ())

    def test_spooky_event_removed_from_idol_outputs(self):
        for doc in (self.planner, self.avail):
            ids = [e.get("id") for e in doc.get("events") or []]
            self.assertNotIn(self.DROP_ID, ids)
            self.assertFalse(any("THE SPOOKY" in json.dumps(e, ensure_ascii=False) for e in doc.get("events") or []))
        self.assertNotIn("THE SPOOKY#6", self.html)

    def test_teddy_android_profile_and_team_card(self):
        p = self.profiles["テディアンドロイド"]
        self.assertEqual(p.get("gender"), "male")
        self.assertEqual(p.get("category"), "underground")
        self.assertEqual(p.get("target_type"), "idol")
        self.assertEqual(p["links"].get("x"), "https://x.com/Teddy_Android")
        self.assertEqual(p["links"].get("youtube"), "https://www.youtube.com/@Teddy_Android")
        self.assertIn("2027년 1월 8일", p["bio"])
        self.assertIn("Good-bye Teddy.", p["bio"])
        self.assertIn("2027年1月8日", p["bioJa"])
        self.assertIn("解散", p["bioJa"])
        self.assertTrue((ROOT / p["photo"]).is_file(), p["photo"])
        self.assertEqual(p["members"], list(self.TEDDY_MEMBERS))
        self.assertEqual(len(p["membersKo"]), 7)
        mp = p["memberProfiles"]
        self.assertEqual(len(mp), 7)
        self.assertEqual([m["name"] for m in mp], list(self.TEDDY_MEMBERS))
        self.assertEqual([m["xUrl"] for m in mp], ["https://x.com/" + h for h in self.TEDDY_HANDLES])
        for m in mp:
            self.assertTrue((ROOT / m["photo"]).is_file(), m["photo"])
            self.assertFalse(idol.has_ja(m["nameKo"]), m["nameKo"])
        row = self.teams.get("テディアンドロイド")
        if row is not None:   # 날짜 롤오버로 팀 DB에서 빠질 수 있음(이벤트 12/28 하루)
            self.assertEqual(row.get("category"), "underground")
            self.assertEqual(row.get("target_type"), "idol")
            self.assertEqual(row.get("nameKo"), "테디 안드로이드")
            self.assertEqual(len(row.get("memberProfiles") or []), 7)
            self.assertTrue((ROOT / row["photo"]).is_file(), row["photo"])

    def test_vkei_band_profiles_links_members(self):
        for n, (x, official) in self.BAND_LINKS.items():
            p = self.profiles[n]
            self.assertEqual(p.get("category"), "artist", n)
            self.assertEqual(p.get("target_type"), "artist", n)
            self.assertEqual(p["links"].get("x"), x, n)
            if official:
                self.assertEqual(p["links"].get("official"), official, n)
            self.assertTrue((ROOT / p["photo"]).is_file(), n)
            self.assertTrue(p.get("bio") and p.get("bioJa"), n)
            self.assertEqual(len(p.get("memberProfiles") or []), self.BAND_MEMBERS[n], n)
            self.assertEqual(len(p.get("membersKo") or []), self.BAND_MEMBERS[n], n)
            for m in p.get("memberProfiles") or []:
                self.assertFalse(idol.has_ja(m.get("nameKo", "")), (n, m))
                if "photo" in m:
                    self.assertTrue((ROOT / m["photo"]).is_file(), (n, m["photo"]))
            row = self.teams.get(n)
            if row is not None:   # 날짜 롤오버로 팀 DB에서 빠질 수 있음
                self.assertEqual(row.get("category"), "artist", n)
                self.assertEqual(row.get("target_type"), "artist", n)

    def test_team_social_entries(self):
        want = {
            "テディアンドロイド": {"x": "https://x.com/Teddy_Android", "youtube": "https://www.youtube.com/@Teddy_Android"},
            "ジグソウ": {"x": "https://x.com/jigsaw_offi"},
            "月時雨に花束を": {"x": "https://x.com/tksg_info", "instagram": "https://www.instagram.com/tksg_official/"},
            "fur": {"x": "https://x.com/FUR_OFFICIAL_X", "youtube": "https://www.youtube.com/@FUR_OFFICIAL"},
            "蜈蚣": {"x": "https://x.com/Status_Unknown4"},
            "ミスイ": {"x": "https://x.com/misui_official"},
        }
        for key, fields in want.items():
            rec = self.social.get(key)
            self.assertIsNotNone(rec, key)
            for k, v in fields.items():
                self.assertEqual(rec.get(k), v, (key, k))


if __name__ == "__main__":
    unittest.main()
