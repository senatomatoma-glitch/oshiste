# -*- coding: utf-8 -*-
"""한국 K-POP 자동 수집 소스(Ticketlink·NOL·KSPO·INSPIRE) 파서·필터·중복·캐시 오프라인 검증."""
import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_korea_sources as kr  # noqa: E402

JST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.date(2026, 12, 26)
NOW = datetime.datetime(2026, 12, 26, 1, 0, tzinfo=JST)


def _ms(y, m, d):
    return int(datetime.datetime(y, m, d, tzinfo=JST).timestamp() * 1000)


def _rsc_html(buf: str) -> str:
    """Next.js RSC 페이로드(self.__next_f.push) HTML 한 조각."""
    return '<html><body><script>self.__next_f.push([1,%s])</script></body></html>' % json.dumps(buf, ensure_ascii=False)


def _compact(obj) -> str:
    """실제 RSC 페이로드처럼 공백 없는 JSON 조각."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


# --------------------------------------------------------------------------- Ticketlink

TL_SAMPLE = {
    "data": {
        "paging": {"page": 1, "pageCount": 2, "totalItemCount": 3},
        "result": [
            {"productId": 67789, "productName": "2027 Awesome Stage [ SF9 ]", "locationName": "서울",
             "hallName": "KBS아레나", "startDate": _ms(2027, 1, 1), "endDate": _ms(2027, 1, 2),
             "productClassType": "CONCERT", "category2Name": "콘서트"},
            {"productId": 66847, "productName": "워터밤 서울 2027", "locationName": "서울",
             "hallName": "킨텍스 야외 글로벌 스테이지(킨텍스 제2전시장)",
             "startDate": _ms(2027, 7, 24), "endDate": _ms(2027, 7, 25),
             "productClassType": "CONCERT", "category2Name": "콘서트"},
            {"productId": 66697, "productName": "2026-27 박서진 전국투어 콘서트", "locationName": "서울",
             "hallName": "코엑스 D홀", "startDate": _ms(2026, 12, 25), "endDate": _ms(2026, 12, 26),
             "productClassType": "CONCERT", "category2Name": "콘서트"},
        ],
    },
    "success": True,
}


class TicketlinkTests(unittest.TestCase):
    def test_parse_list_fields_and_kst_dates(self):
        got = kr.parse_ticketlink_products(TL_SAMPLE)
        self.assertEqual([c["sourceId"] for c in got], ["67789", "66847", "66697"])
        c = got[0]
        self.assertEqual(c["title"], "2027 Awesome Stage [ SF9 ]")
        self.assertEqual((c["start"], c["end"]), ("2027-01-01", "2027-01-02"))
        self.assertEqual(c["venueRaw"], "KBS아레나")
        self.assertEqual(c["area"], "서울")
        self.assertEqual(c["ticketLinks"][0]["url"], "https://www.ticketlink.co.kr/product/67789")

    def test_filter_keeps_kpop_drops_trot_and_canonicalizes_venues(self):
        got = kr.parse_ticketlink_products(TL_SAMPLE)
        events, stats = kr.build_auto_events(got, TODAY)
        self.assertEqual(stats["kept"], 2)
        by_id = {e["id"]: e for e in events}
        sf9 = by_id["kr-auto-ticketlink-67789"]
        self.assertEqual(sf9["venue"], "KBS ARENA")
        self.assertEqual(sf9["region"], "korea")
        self.assertFalse(sf9["nook"])
        self.assertEqual(sf9["cat"], "kpop")
        self.assertEqual(sf9["regionLabel"], "서울")
        self.assertEqual(sf9["dateLabel"], "2027.1.1(금)–1.2(토)")
        self.assertEqual(sf9["stay"]["checkout"], "2027-01-03")
        self.assertEqual(sf9["stay"]["nights"], 2)
        self.assertTrue(sf9["auto"])
        self.assertEqual(sf9["ticketLinks"][0]["url"], "https://www.ticketlink.co.kr/product/67789")
        water = by_id["kr-auto-ticketlink-66847"]
        self.assertEqual(water["venue"], "일산 킨텍스 (KINTEX)")
        self.assertEqual(water["regionLabel"], "경기")
        self.assertNotIn("kr-auto-ticketlink-66697", by_id)  # 트로트 제외


# --------------------------------------------------------------------------- NOL KR

NOL_KR_ITEMS = [
    {"type": "PRODUCT_ITEM", "data": {
        "id": "26016723:26001459",
        "action": {"web": "https://nol.yanolja.com/ticket/places/26001459/products/26016723"},
        "title": "2026 BOYFRIEND FAN-CONCERT IN SEOUL ENCORE ［Our 15th Season］",
        "locationDetails": ["큐브컨벤션센터"], "dateInfo": "26.12.31 ~ 26.12.31"}},
    {"type": "PRODUCT_ITEM", "data": {
        "id": "26016656:26001474",
        "action": {"web": "https://nol.yanolja.com/ticket/places/26001474/products/26016656"},
        "title": "2027 SUPER JUNIOR-D＆E LIVE TOUR D＆ESTIVAL: The 15/15",
        "locationDetails": ["네이버 아레나 앳 인스파이어"], "dateInfo": "27.01.09 ~ 27.01.10"}},
    {"type": "PRODUCT_ITEM", "data": {
        "id": "26015783:26001381",
        "action": {"web": "https://nol.yanolja.com/ticket/places/26001381/products/26015783"},
        "title": "2026 성시경 연말 콘서트 〈성시경〉",
        "locationDetails": ["KSPO DOME"], "dateInfo": "26.12.31 ~ 27.01.03"}},
]


def _nol_kr_html():
    buf = ('["$","$L2d",null,{"state":{"queries":[{"state":{"data":{"pages":[{"items":['
           + ",".join(_compact(x) for x in NOL_KR_ITEMS)
           + ']}]}}}]}}]')
    return _rsc_html(buf)


class NolKrTests(unittest.TestCase):
    def test_parse_rsc_payload(self):
        got = kr.parse_nol_kr_list(_nol_kr_html())
        self.assertEqual([c["sourceId"] for c in got], ["26016723", "26016656", "26015783"])
        first = got[0]
        self.assertEqual(first["start"], "2026-12-31")
        self.assertEqual(first["end"], "2026-12-31")
        self.assertEqual(first["venueRaw"], "큐브컨벤션센터")
        self.assertEqual(first["ticketLinks"][0]["url"], "https://nol.yanolja.com/ticket/products/26016723")
        self.assertEqual(got[1]["start"], "2027-01-09")
        self.assertEqual(got[1]["end"], "2027-01-10")

    def test_build_events_maps_venue_and_drops_non_idol(self):
        got = kr.parse_nol_kr_list(_nol_kr_html())
        events, stats = kr.build_auto_events(got, TODAY)
        by_id = {e["id"]: e for e in events}
        self.assertEqual(set(by_id), {"kr-auto-nol_kr-26016723", "kr-auto-nol_kr-26016656"})
        sj = by_id["kr-auto-nol_kr-26016656"]
        self.assertEqual(sj["venue"], "인스파이어 아레나 (INSPIRE Arena)")
        self.assertEqual(sj["regionLabel"], "인천")
        self.assertEqual(stats["filtered_out"], 1)  # 성시경(비아이돌)

    def test_parse_nol_date_info(self):
        self.assertEqual(kr.parse_nol_date_info("27.01.01 ~ 27.01.02"), ("2027-01-01", "2027-01-02"))
        self.assertEqual(kr.parse_nol_date_info("26.12.31"), ("2026-12-31", "2026-12-31"))
        self.assertEqual(kr.parse_nol_date_info("모름"), ("", ""))


# --------------------------------------------------------------------------- NOL World

NOL_WORLD_ITEMS = [
    {"goodsKey": "26017699:26001235", "goodsCode": "26017699",
     "goodsName": "ALPHA DRIVE ONE 1ST ANNIVERSARY 〈ALLYZ BASECAMP〉",
     "placeName": "Coex Artium WOORI BANK Hall", "regionName": "Seoul",
     "playStartDate": "2027-01-17", "playEndDate": "2027-01-17", "subGenreName": "팬미팅"},
    {"goodsKey": "26017756:26001236", "goodsCode": "26017756",
     "goodsName": "［Play＆Stay］2027 ZEROBASEONE WORLD TOUR ［INTO THE V］ IN SEOUL+Hotels",
     "placeName": "HWAJEONG GYMNASIUM", "regionName": "Seoul",
     "playStartDate": "2027-02-05", "playEndDate": "2027-02-07", "subGenreName": "Concerts"},
    {"goodsKey": "26017599:24000001", "goodsCode": "26017599",
     "goodsName": "［Global］EVAN FAN LIVE 'EVERLASTING' IN JAPAN",
     "placeName": "TOYOTA ARENA TOKYO", "regionName": "etc.",
     "playStartDate": "2027-01-21", "playEndDate": "2027-01-22", "subGenreName": "Concerts"},
]


def _nol_world_html():
    buf = ('["$","$L37",null,{"state":{"queries":[{"state":{"data":{"pages":[{"data":{"content":['
           + ",".join(_compact(x) for x in NOL_WORLD_ITEMS)
           + '],"totalElements":113}}]}}}]}}]')
    return _rsc_html(buf)


class NolWorldTests(unittest.TestCase):
    def test_parse_extracts_all_goods(self):
        got = kr.parse_nol_world_list(_nol_world_html())
        self.assertEqual([c["sourceId"] for c in got], ["26017699", "26017756", "26017599"])
        self.assertEqual(got[0]["ticketLinks"][0]["url"], "https://world.nol.com/en/ticket/products/26017699")
        self.assertEqual(got[1]["area"], "Seoul")

    def test_build_cleans_package_title_and_drops_japan_venue(self):
        got = kr.parse_nol_world_list(_nol_world_html())
        events, stats = kr.build_auto_events(got, TODAY)
        by_id = {e["id"]: e for e in events}
        self.assertEqual(set(by_id), {"kr-auto-nol_world-26017699", "kr-auto-nol_world-26017756"})
        self.assertEqual(by_id["kr-auto-nol_world-26017699"]["venue"], "코엑스 아티움")
        zb1 = by_id["kr-auto-nol_world-26017756"]
        self.assertEqual(zb1["artist"], "2027 ZEROBASEONE WORLD TOUR ［INTO THE V］ IN SEOUL")
        self.assertEqual(zb1["venue"], "고려대학교 화정체육관")
        self.assertEqual((zb1["start"], zb1["end"]), ("2027-02-05", "2027-02-07"))
        self.assertNotIn("kr-auto-nol_world-26017599", by_id)  # 일본 회장·비한국


# --------------------------------------------------------------------------- KSPO

KSPO_SAMPLE = [
    [{"evtSeq": 5176, "title": "2027 에픽하이 콘서트", "plc": "KSPO DOME ",
      "beginDt": "2027-01-22", "endDt": "2027-01-24", "tm": "금 오후 8시 / 토 오후 6시 / 일 오후 4시",
      "tktPrc": " R석176,000원  S석165,000원 ", "evtLink": "https://ticket.melon.com/performance/index.htm?prodId=213943",
      "rsvLink": ""},
     {"evtSeq": 5184, "title": "HYUKOH [33] TOUR - SEOUL", "plc": "올림픽홀",
      "beginDt": "2027-01-16", "endDt": "2027-01-17", "tm": "토 오후 6시",
      "evtLink": "https://ticket.melon.com/performance/index.htm?prodId=214266"}],
    [{"evtSeq": 5173, "title": "2026 박진영 콘서트 〈WET〉", "plc": "올림픽홀",
      "beginDt": "2026-12-24", "endDt": "2026-12-26", "tm": "",
      "evtLink": "https://nol.yanolja.com/ticket/products/26014222"}],
]


class KspoTests(unittest.TestCase):
    def test_parse_ajax_json(self):
        got = kr.parse_kspo_month(KSPO_SAMPLE)
        self.assertEqual([c["sourceId"] for c in got], ["5176", "5184", "5173"])
        e = got[0]
        self.assertEqual(e["venueRaw"], "KSPO DOME")
        self.assertEqual((e["start"], e["end"]), ("2027-01-22", "2027-01-24"))
        self.assertEqual(e["time"], "금 오후 8시 / 토 오후 6시 / 일 오후 4시")
        self.assertEqual(e["price"], "R석176,000원 S석165,000원")
        self.assertEqual(e["ticketLinks"][0]["label"], "Melon Ticket")
        self.assertIn("evtSeq=5176", e["detailUrl"])

    def test_filter_keeps_idol_band_drops_indie_band(self):
        got = kr.parse_kspo_month(KSPO_SAMPLE)
        events, stats = kr.build_auto_events(got, TODAY)
        by_id = {e["id"]: e for e in events}
        self.assertIn("kr-auto-kspo-5176", by_id)
        self.assertNotIn("kr-auto-kspo-5184", by_id)  # HYUKOH — 비아이돌 밴드
        e = by_id["kr-auto-kspo-5176"]
        self.assertEqual(e["venue"], "올림픽공원 KSPO DOME")
        self.assertEqual(e["regionLabel"], "서울")
        self.assertEqual(e["ticketLinks"][0]["url"],
                         "https://ticket.melon.com/performance/index.htm?prodId=213943")
        self.assertEqual(e["price"], "R석176,000원 S석165,000원")

    def test_past_events_are_dropped_by_build(self):
        got = kr.parse_kspo_month(KSPO_SAMPLE)[2:]  # 12-24~26 박진영(오늘까지)
        events, _ = kr.build_auto_events(got, TODAY)
        self.assertEqual([e["id"] for e in events], ["kr-auto-kspo-5173"])
        later, _ = kr.build_auto_events(got, datetime.date(2026, 12, 27))
        self.assertEqual(later, [])


# --------------------------------------------------------------------------- INSPIRE

INSPIRE_SAMPLE = [
    {"nid": "1912", "field_artist_name": "2027 ATEEZ WORLD TOUR [ZERO TO ALL] IN INCHEON",
     "field_date": "2027-01-22", "field_to_": "2027-01-24",
     "field_book_ticket_link": "https://world.nol.com/en/ticket/products/26015983",
     "url_alias": "/2027-ateez-world-tour-zero-to-all-in-incheon",
     "field_time": "Jan 22 (Fri.) 7:00pm / Jan 23 (Sat.) 5:00pm / Jan 24 (Sun.) 4:00pm"},
    {"nid": "9999", "field_artist_name": "2027 TEST TOUR",
     "field_date": "2027-02-01", "field_to_": None,
     "field_book_ticket_link": "https://nol.yanolja.com/ticket/products/26000001",
     "url_alias": "/test", "field_time": "February 1, 2027 (Mon.) 6:00 PM / February 3, 2027 (Wed.) 5:00 PM"},
    {"nid": "1030", "field_artist_name": "NAVER ARENA at INSPIRE Backstage Tour",
     "field_date": "2027-01-04", "field_to_": "2027-04-19",
     "field_book_ticket_link": "https://www.globalinterpark.com/en/product/24017212",
     "url_alias": "/naver-arena-backstage-tour", "field_time": ""},
]


class InspireTests(unittest.TestCase):
    def test_parse_dates_and_links(self):
        got = kr.parse_inspire_performances(INSPIRE_SAMPLE)
        self.assertEqual([c["sourceId"] for c in got], ["1912", "9999", "1030"])
        self.assertEqual((got[0]["start"], got[0]["end"]), ("2027-01-22", "2027-01-24"))
        # field_to_ 가 비면 field_time 의 마지막 날짜로 끝일을 잡는다
        self.assertEqual((got[1]["start"], got[1]["end"]), ("2027-02-01", "2027-02-03"))
        self.assertTrue(got[0]["detailUrl"].endswith("/2027-ateez-world-tour-zero-to-all-in-incheon"))
        self.assertEqual(got[0]["ticketLinks"][0]["label"], "NOL World")

    def test_build_keeps_ateez_only(self):
        got = kr.parse_inspire_performances(INSPIRE_SAMPLE)
        events, _ = kr.build_auto_events(got, TODAY)
        self.assertEqual([e["id"] for e in events], ["kr-auto-inspire-1912"])
        e = events[0]
        self.assertEqual(e["venue"], "인스파이어 아레나 (INSPIRE Arena)")
        self.assertEqual(e["regionLabel"], "인천")
        self.assertEqual(e["artist"], "2027 ATEEZ WORLD TOUR [ZERO TO ALL] IN INCHEON")
        self.assertEqual(e["ticketLinks"][0]["url"], "https://world.nol.com/en/ticket/products/26015983")


# --------------------------------------------------------------------------- K-POP 필터

class KpopFilterTests(unittest.TestCase):
    def test_kpop_titles_pass(self):
        matcher = kr.get_matcher()
        ok = [
            "2026 IDID FAN PARTY < PUSH BACK X-MAS >",
            "2026-2027 설아 팬미팅 투어 : 설아와 현정",
            "2027 Awesome Stage [ SF9 ]",
            "2027 CITY OF ONF : DAY and NIGHT",
            "2027 KIM JAE JOONG J-Party Asia Tour Concert \"RE:AL\" in Seoul",
            "2027 fromis_9 2nd FANMEETING [FROMIS ON AIR : 친구]",
            "KINO 1st Fanmeeting < KINOVEL >",
            "2027 KickFlip the 1st Tour < KICK OFF THE WALL > in SEOUL",
            "2027 CNBLUE LIVE '에바뛰콘 - KEEP DREAMIN'",
            "워터밤 서울 2027",
            "2027 에픽하이 콘서트",
            "2027 SUPER JUNIOR-D＆E LIVE TOUR D＆ESTIVAL: The 15/15",
            "2026 BOYFRIEND FAN-CONCERT IN SEOUL ENCORE ［Our 15th Season］",
            "2027 ATEEZ WORLD TOUR [ZERO TO ALL] IN INCHEON",
            "ALPHA DRIVE ONE 1ST ANNIVERSARY 〈ALLYZ BASECAMP〉",
            "［Play＆Stay］2027 ZEROBASEONE WORLD TOUR ［INTO THE V］ IN SEOUL+Hotels",
            "2026 HA SUNG WOON FANMEETING 'See you again'",
            "2027 YOUNGHOON FANMEETING〈NOT GOODBYE, GOOD NIGHT〉",
            "2026 FTISLAND CONCERT ‘FTSODE’",
            "2027 First Track #1 [ AxMxP & LUCY ]",
            "2027 First Track #1 [ Redoor & N.Flying ]",
            "K-POP 콘서트 2027",
        ]
        for t in ok:
            self.assertTrue(kr.is_kpop_text(t, matcher), t)

    def test_noise_titles_are_rejected(self):
        matcher = kr.get_matcher()
        noise = [
            "2026-27 박서진 전국투어 콘서트 < MY NAME IS SEOJIN:갓 >",
            "2027 임창정 콘서트 : 트롯플래닛",
            "2026 성시경 연말 콘서트 〈성시경〉",
            "2027 손태진 전국투어 콘서트 'Bon Voyage' - 서울",
            "2027 뮤지컬 〈사랑의 하츄핑: 고래보석의 전설〉",
            "2026 XIA Musical Concert with Orchestra Vol.9",
            "이은미 콘서트 with 오케스트라 : 추억이 핀다",
            "이제규 STAND-UP COMEDY TOUR 2027 - 서울",
            "이국주 스탠드업 코미디쇼 <잔치국주> - 서울",
            "2026 김동하 Stand-up Comedy Encore Tour",
            "HYUKOH [33] TOUR - SEOUL",
            "2027 First Track #1 [ Redoor ]",
            "2027 2Z(투지) 10th EP [Being]앨범 발매 기념 콘서트 [환복]",
            "2027 KIM JAE WON WORLD TOUR FANMEETING",
            "2027 NAYOUNG'S RE:SIGNAL IN SEOUL",
            "2027 타테이시 린 팬미팅 'Valenta-Rin♡'",
            "2026 DK 콘서트 “POLARIS”",
            "2027 오카시 단독 콘서트 〈THE FIRST〉",
            "2027 LEE YOUNGJI WORLD TOUR 〈2.0〉 IN SEOUL ENCORE",
            "2026 카즈미 타테이시 트리오 내한공연",
            "2027 경북대학교 신년음악회 - 대구",
            "EPEX(이펙스) 공식 팬클럽 ZENITH 5기 모집",
        ]
        for t in noise:
            self.assertFalse(kr.is_kpop_text(t, matcher), t)

    def test_candidate_requires_real_korea_venue(self):
        matcher = kr.get_matcher()
        base = {"title": "2027 ATEEZ WORLD TOUR", "start": "2027-01-22", "end": "2027-01-24",
                "venueRaw": "인스파이어 아레나"}
        self.assertTrue(kr.is_kpop_candidate(base, matcher))
        self.assertFalse(kr.is_kpop_candidate(dict(base, venueRaw="해당 없음"), matcher))
        self.assertFalse(kr.is_kpop_candidate(dict(base, venueRaw="TOYOTA ARENA TOKYO"), matcher))
        self.assertFalse(kr.is_kpop_candidate(dict(base, venueRaw=""), matcher))


# --------------------------------------------------------------------------- 중복 제거

class DedupTests(unittest.TestCase):
    def test_same_ticket_id_across_nol_and_inspire_merges(self):
        nol = [{"source": "nol_kr", "sourceId": "26016656", "title": "2027 SUPER JUNIOR-D＆E LIVE TOUR",
                "venueRaw": "네이버 아레나 앳 인스파이어", "area": "",
                "start": "2027-01-09", "end": "2027-01-10", "time": "",
                "ticketLinks": [{"label": "NOL 티켓",
                                 "url": "https://nol.yanolja.com/ticket/products/26016656"}],
                "detailUrl": "", "sourceUrl": "", "lineup": []}]
        insp = [{"source": "inspire", "sourceId": "1915", "title": "2027 SUPER JUNIOR-D&E LIVE TOUR",
                 "venueRaw": "인스파이어 아레나", "area": "인천",
                 "start": "2027-01-09", "end": "2027-01-10", "time": "",
                 "ticketLinks": [{"label": "NOL World",
                                  "url": "https://world.nol.com/en/ticket/products/26016656"}],
                 "detailUrl": "", "sourceUrl": "", "lineup": []}]
        events, stats = kr.build_auto_events(nol + insp, TODAY)
        self.assertEqual(len(events), 1)
        self.assertEqual(stats["duplicates"], 1)
        e = events[0]
        self.assertEqual(e["id"], "kr-auto-nol_kr-26016656")  # NOL 한국판이 주 소스
        urls = {l["url"] for l in e["ticketLinks"]}
        self.assertIn("https://nol.yanolja.com/ticket/products/26016656", urls)
        self.assertIn("https://world.nol.com/en/ticket/products/26016656", urls)

    def test_same_team_date_venue_across_ticketlink_and_kspo_merges(self):
        tl = kr.parse_ticketlink_products({"data": {"result": [
            {"productId": 66731, "productName": "2027 CNBLUE LIVE '에바뛰콘'", "locationName": "서울",
             "hallName": "KSPO DOME(올림픽공원 체조경기장)",
             "startDate": _ms(2027, 2, 20), "endDate": _ms(2027, 2, 21)}]}})
        ks = kr.parse_kspo_month([[{"evtSeq": 5187, "title": "2027 CNBLUE LIVE '에바뛰콘'", "plc": "KSPO DOME",
                                     "beginDt": "2027-02-20", "endDt": "2027-02-21", "tm": "토 오후 6시",
                                     "evtLink": "https://www.ticketlink.co.kr/product/66731"}]])
        events, stats = kr.build_auto_events(tl + ks, TODAY)
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual(e["id"], "kr-auto-ticketlink-66731")
        self.assertEqual(e["venue"], "올림픽공원 KSPO DOME")
        self.assertEqual(e["time"], "토 오후 6시")  # KSPO 의 시간 정보를 채워 넣는다

    def test_different_acts_same_date_venue_are_not_merged(self):
        # 2027-01-17 벡스코: [Redoor & N.Flying] 와 [AxMxP & LUCY] 는 다른 공연이다
        tl = kr.parse_ticketlink_products({"data": {"result": [
            {"productId": 67626, "productName": "2027 First Track #1 [ Redoor & N.Flying ]",
             "locationName": "부산", "hallName": "벡스코 오디토리움",
             "startDate": _ms(2027, 1, 17), "endDate": _ms(2027, 1, 17)},
            {"productId": 67627, "productName": "2027 First Track #1 [ AxMxP & LUCY ]",
             "locationName": "부산", "hallName": "벡스코 오디토리움",
             "startDate": _ms(2027, 1, 17), "endDate": _ms(2027, 1, 17)}]}})
        events, stats = kr.build_auto_events(tl, TODAY)
        self.assertEqual(sorted(e["artist"] for e in events),
                         ["2027 First Track #1 [ AxMxP & LUCY ]", "2027 First Track #1 [ Redoor & N.Flying ]"])
        self.assertEqual(stats["duplicates"], 0)

    def test_merge_against_curated_drops_duplicates_by_ticket_id_and_team(self):
        curated = json.loads((ROOT / "data" / "idol_korea_events.json").read_text(encoding="utf-8"))["events"]
        cands = [
            # iKON — 큐레이션 정본과 같은 NOL 상품(26017099)
            {"source": "nol_kr", "sourceId": "26017099", "title": "iKON FANCONCERT in SEOUL",
             "venueRaw": "세종대학교 대양홀", "area": "", "start": "2027-01-09", "end": "2027-01-10",
             "ticketLinks": [{"label": "NOL 티켓",
                              "url": "https://nol.yanolja.com/ticket/products/26017099"}]},
            # THE BOYZ — 티켓 ID는 다르지만(멜론 vs NOL) 팀·날짜·회장이 겹친다
            {"source": "kspo", "sourceId": "5179", "title": "2026 THE BOYZ CONCERT : ZENERATION III",
             "venueRaw": "KSPO DOME", "area": "서울", "start": "2026-12-24", "end": "2026-12-27",
             "ticketLinks": [{"label": "Melon Ticket",
                              "url": "https://ticket.melon.com/performance/index.htm?prodId=214321"}]},
            # ATEEZ — 정본에 없는 새 공연
            {"source": "inspire", "sourceId": "1912", "title": "2027 ATEEZ WORLD TOUR [ZERO TO ALL] IN INCHEON",
             "venueRaw": "인스파이어 아레나", "area": "인천", "start": "2027-01-22", "end": "2027-01-24",
             "ticketLinks": [{"label": "NOL World",
                              "url": "https://world.nol.com/en/ticket/products/26015983"}]},
        ]
        auto_events, _ = kr.build_auto_events(cands, TODAY)
        merged, stats = kr.merge_korea_auto_events(curated, auto_events, TODAY)
        self.assertEqual(stats["korea_auto_kept"], 1)
        self.assertEqual(stats["korea_auto_dropped"], 2)
        new = [e for e in merged if e.get("koreaAuto")]
        self.assertEqual([e["id"] for e in new], ["kr-auto-inspire-1912"])
        self.assertEqual(len([e for e in merged if e["region"] == "korea"]), len(curated) + 1)


# --------------------------------------------------------------------------- JSON-LD·회장 마스터·캐시

class GuardsAndVenueMasterTests(unittest.TestCase):
    def test_no_invented_jsonld_offer_fields(self):
        got = kr.parse_ticketlink_products(TL_SAMPLE)
        events, _ = kr.build_auto_events(got, TODAY)
        for e in events:
            self.assertNotIn("validFrom", e)
            self.assertNotIn("ticketSaleStart", e)
            self.assertNotIn("ticketInStock", e)
            self.assertNotIn("soldOut", e)
            self.assertNotIn("endTime", e)
            for link in e["ticketLinks"]:
                self.assertFalse(idol.is_aggregator_url(link["url"]), link["url"])

    def test_korea_venue_master_has_kintex_and_inspire(self):
        m = idol.KOREA_VENUE_MASTER
        kin = m["일산 킨텍스 (KINTEX)"]
        self.assertEqual(kin["address"], "경기도 고양시 일산서구 킨텍스로 217-60")
        self.assertEqual(kin["name_ja"], "KINTEX（韓国・高陽）")
        insp = m["인스파이어 아레나 (INSPIRE Arena)"]
        self.assertEqual(insp["address"], "인천광역시 영종구 공항문화로 127")
        self.assertEqual(insp["name_ja"], "INSPIREアリーナ（仁川）")
        # 2026년 인천 중구→영종구 분구 이전 표기와 아레나 별칭도 같은 안내로 이어진다
        self.assertIn("중구", insp["note_ko"])
        self.assertIn("네이버 아레나", insp["note_ko"])
        # 자동 수집이 만드는 모든 한국 회장은 마스터에 있고 주소가 비어 있지 않다
        for key in ("연세대학교 대강당", "큐브컨벤션센터", "경희대학교 평화의전당", "가빈아트홀",
                    "코엑스 아티움", "블루스퀘어", "명화라이브홀", "올림픽공원 올림픽홀"):
            self.assertIn(key, m)
            self.assertTrue(m[key]["address"], key)
            self.assertEqual(idol.venue_info(key)["name_ja"], m[key]["name_ja"])
        self.assertIn("KINTEX", idol.venue_map_query("일산 킨텍스 (KINTEX)", "korea"))
        self.assertIn("인스파이어 아레나", idol.venue_map_query("인스파이어 아레나 (INSPIRE Arena)", "korea"))

    def test_ticket_keys_from_url(self):
        self.assertEqual(kr.ticket_keys_from_url("https://www.ticketlink.co.kr/product/67527"), {"ticketlink:67527"})
        self.assertEqual(kr.ticket_keys_from_url("https://nol.yanolja.com/ticket/products/26016656"), {"nol:26016656"})
        self.assertEqual(kr.ticket_keys_from_url("https://world.nol.com/en/ticket/products/26016656"), {"nol:26016656"})
        self.assertEqual(kr.ticket_keys_from_url("https://tickets.interpark.com/goods/26017443"), {"nol:26017443"})
        self.assertEqual(kr.ticket_keys_from_url("https://ticket.melon.com/performance/index.htm?prodId=214353"),
                         {"melon:214353"})
        self.assertEqual(kr.ticket_keys_from_url("https://weverse.io/x/notice/1"), set())

    def test_ttl_cache_reuses_fresh_file_without_network(self):
        got = kr.parse_ticketlink_products(TL_SAMPLE)
        events, _ = kr.build_auto_events(got, TODAY)
        doc = {"schema": 1, "generatedAt": (NOW - datetime.timedelta(hours=2)).isoformat(timespec="seconds"),
               "report": {"status": "collected", "sources": {}}, "events": events}
        orig_collect = kr.collect_all

        def boom(*_a, **_k):
            raise AssertionError("fresh cache must not hit the network")

        kr.collect_all = boom
        try:
            with tempfile.TemporaryDirectory() as td:
                path = os.path.join(td, "idol_korea_auto.json")
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(doc, fh, ensure_ascii=False)
                out_events, report, text = kr.load_korea_auto(TODAY, NOW, path)
                self.assertEqual(report["status"], "cached")
                self.assertIsNone(text)
                self.assertEqual([e["id"] for e in out_events], [e["id"] for e in events])
                # 24시간 넘은 캐시는 다시 수집한다
                kr.collect_all = lambda today, now: ([], {"sources": {}})
                stale_events, stale_report, stale_text = kr.load_korea_auto(
                    TODAY, NOW + datetime.timedelta(hours=25), path)
                self.assertEqual(stale_report["status"], "fallback_empty")
                self.assertIsNone(stale_text)
                self.assertEqual(len(stale_events), len(events))
        finally:
            kr.collect_all = orig_collect

    def test_load_collects_and_returns_cache_text_when_no_cache(self):
        got = kr.parse_ticketlink_products(TL_SAMPLE)
        # 큐레이션 정본과 같은 티켓 ID(iKON 26017099)는 저장 전에 걸러진다
        got.append({"source": "nol_kr", "sourceId": "26017099", "title": "iKON FANCONCERT in SEOUL",
                    "venueRaw": "세종대학교 대양홀", "area": "", "start": "2027-01-09", "end": "2027-01-10",
                    "time": "", "ticketLinks": [{"label": "NOL 티켓",
                                                 "url": "https://nol.yanolja.com/ticket/products/26017099"}],
                    "detailUrl": "", "sourceUrl": "", "lineup": []})
        orig_collect = kr.collect_all
        kr.collect_all = lambda today, now: (got, {"sources": {"ticketlink": {"records": 3}, "nol_kr": {"records": 1}}})
        try:
            with tempfile.TemporaryDirectory() as td:
                path = os.path.join(td, "idol_korea_auto.json")
                events, report, text = kr.load_korea_auto(TODAY, NOW, path)
                self.assertEqual(report["status"], "collected")
                self.assertEqual(report.get("duplicates_curated"), 1)
                self.assertIsNotNone(text)
                saved = json.loads(text)
                self.assertEqual(saved["report"]["sources"]["ticketlink"]["accepted"], 2)
                self.assertEqual(len(saved["events"]), 2)
                self.assertEqual([e["id"] for e in events], [e["id"] for e in saved["events"]])
                self.assertNotIn("kr-auto-nol_kr-26017099", [e["id"] for e in saved["events"]])
        finally:
            kr.collect_all = orig_collect


if __name__ == "__main__":
    unittest.main()
