# -*- coding: utf-8 -*-
"""무료 야외·인스토어 1·2순위 자동 수집 (2026-12-27 확장) — 오프라인 픽스처 검증.

- タワーレコード渋谷店 S3 JSON (events_YYYY-MM_.json): 아이돌·프리라이브만 수용, VINYL·CLASSICAL·토크 제외
- 湊町リバープレイス プラザ1/3: 아이돌·음악 페스만, 프리마켓·고스펠 제외, 연도 오타(2027年12月11日) 가드
- あべの/もりのみや キューズモール: 芸能 카테고리만 → 상세에서 시각·층·관람무료 확인, 전시는 제외
- Eventernote 장소 430(도쿄)·704(오사카), TicketDive 키워드 押忍フェス·無銭
"""
import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import idol_extra_sources as ex  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

TODAY = datetime.date(2026, 12, 27)
HORIZON = 63


def _tw_post(day, time, title, tags=None, cats=None, bid=100):
    return {
        "databaseId": bid,
        "title": title,
        "eventACF": {"eventDate": day, "eventTime": time, "eventTimeDetail": (time + "~ミニライブ") if time else None},
        "tags": {"nodes": [{"name": t} for t in (tags or [])]},
        "categories": {"nodes": [{"name": c} for c in (cats or ["5F イベントスペース"])]},
    }


def _tw_doc(posts):
    return {"data": {"posts": {"nodes": posts}}}


class TowerShibuyaTests(unittest.TestCase):
    """タワーレコード渋谷店 S3 JSON 파서·아이돌 필터."""

    def setUp(self):
        self.matcher = ex._load_team_matcher()
        self.posts = [
            # 받는다: 5F 미니라이브＆특전회
            _tw_post("2027-01-10", "13:00", "【コングラッチェ！】シングル『ビビビっとビート』 ミニライブ＆特典会",
                     ["コングラッチェ！"], ["5F イベントスペース"], 1001),
            # 받는다: 屋上 フリーライブ → 관람무료 표기
            _tw_post("2027-01-11", "19:30", "【最終未来少女】フリーライブ",
                     ["最終未来少女"], ["屋上イベントスペース"], 1002),
            # 받는다: ミニライブ＆トークショー (토크가 있어도 라이브가 있으면 살린다)
            _tw_post("2027-01-22", "19:00", "【Baby DONT Cry】Debut MINI ALBUM ミニライブ＆トークショー",
                     ["Baby DONT Cry"], ["B1F CUTUP STUDIO"], 1003),
            # 받는다: 시각 미정 — eventTimeDetail 에서 첫 시각
            _tw_post("2027-01-11", None, "【龍宮城】リリースイベント開催決定！",
                     ["龍宮城"], ["5F イベントスペース"], 1004),
            # 뺀다: 6F TOWER VINYL DJ
            _tw_post("2027-01-12", "19:00", "【KITAMI】リリース記念DJイベント ミニライブ",
                     ["KITAMI"], ["TOWER VINYL SHIBUYA（タワーレコード渋谷店6F）"], 1005),
            # 뺀다: 8F TOWER CLASSICAL
            _tw_post("2027-01-15", "19:00", "【長富彩】ミニライブ 発売記念イベント",
                     ["長富彩"], ["8F TOWER CLASSICAL"], 1006),
            # 뺀다: 토크쇼＆특전회 (라이브 없음)
            _tw_post("2027-01-07", "19:00", "【CASIOPEA】リリース記念インストアイベント『トークショー＆特典会』",
                     ["CASIOPEA"], ["5F イベントスペース"], 1007),
            # 뺀다: 비아이돌 밴드 (DEVILOOF) 생誕
            _tw_post("2027-01-08", "19:00", "【DEVILOOF】桂佑生誕ワンマン BIRTHDAY LIVE 2026",
                     ["DEVILOOF"], ["B1F CUTUP STUDIO"], 1008),
            # 뺀다: 写真集
            _tw_post("2027-01-09", "12:00", "【豊島心桜】2nd写真集発売記念イベント ミニライブ",
                     ["豊島心桜"], ["5F イベントスペース"], 1009),
            # 뺀다: 지난 날짜 / 창 밖
            _tw_post("2026-12-20", "13:00", "【なみだ色の消しごむ】ミニライブ＆特典会", ["なみだ色の消しごむ"], None, 1010),
            _tw_post("2027-03-20", "13:00", "【なみだ色の消しごむ】ミニライブ＆特典会", ["なみだ色の消しごむ"], None, 1011),
        ]
        self.recs = ex.parse_tower_shibuya_posts(_tw_doc(self.posts), TODAY, HORIZON)
        self.kept = [r for r in self.recs if ex.is_tower_shibuya_idol(r, self.matcher)]

    def test_window_and_parse_fields(self):
        days = sorted(r["date"] for r in self.recs)
        self.assertEqual(days, ["2027-01-07", "2027-01-08", "2027-01-09", "2027-01-10", "2027-01-11",
                                "2027-01-11", "2027-01-12", "2027-01-15", "2027-01-22"])
        first = next(r for r in self.recs if r["date"] == "2027-01-10")
        self.assertEqual(first["source"], "tower_shibuya")
        self.assertEqual(first["region"], "tokyo")
        self.assertTrue(first["long"])
        self.assertEqual(first["venue"], "タワーレコード渋谷店")
        self.assertEqual(first["startTime"], "13:00")
        self.assertEqual(first["lineup"], ["コングラッチェ！"])
        # 공식 SPA 상세 라우트 /history/{YYYY}/{M}/{D}/{databaseId} (0 패딩 없음)
        self.assertEqual(first["detailUrl"], "https://www.towershibuya.jp/history/2027/1/10/1001")

    def test_idol_filter_keeps_only_idol_and_free_live(self):
        titles = [r["title"] for r in self.kept]
        self.assertEqual(len(self.kept), 4, titles)
        self.assertTrue(any("コングラッチェ" in t for t in titles))
        self.assertTrue(any("最終未来少女" in t for t in titles))
        self.assertTrue(any("Baby DONT Cry" in t for t in titles))
        self.assertTrue(any("龍宮城" in t for t in titles))
        joined = " ".join(titles)
        for bad in ("KITAMI", "長富彩", "CASIOPEA", "DEVILOOF", "豊島心桜"):
            self.assertNotIn(bad, joined)
        # cats(내부 필터용)는 수집 레코드에서 빠지지 않지만 최종 저장 시 collector 가 지운다
        free = next(r for r in self.kept if "最終未来少女" in r["title"])
        self.assertEqual(free["price"], "観覧無料")
        self.assertEqual((free["walkIn"], free["walkInNoteJa"], free["walkInNoteKo"]), ("ok", "観覧無料", "관람 무료"))
        paid = next(r for r in self.kept if "コングラッチェ" in r["title"])
        self.assertNotIn("price", paid)
        self.assertNotIn("walkIn", paid)

    def test_missing_time_falls_back_to_detail_text(self):
        doc = _tw_doc([{**_tw_post("2027-01-11", None, "【wish me luck】release live", ["wish me luck"], None, 2001),
                        "eventACF": {"eventDate": "2027-01-11", "eventTime": None,
                                     "eventTimeDetail": "1部 :14:30～,2部:18:30～"}}])
        got = ex.parse_tower_shibuya_posts(doc, TODAY, HORIZON)
        self.assertEqual(got[0]["startTime"], "14:30")

    def test_collector_two_months_and_404_month_skipped(self):
        months = {"2026-12": _tw_doc([_tw_post("2026-12-28", "13:00", "【STARCORE】フリーライブ", ["STARCORE"], None, 3001)]),
                  "2027-01": _tw_doc([_tw_post("2027-01-10", "13:00", "【コングラッチェ！】ミニライブ＆特典会",
                                               ["コングラッチェ！"], None, 3002)])}
        calls = []

        def fake_get(url, timeout=20, encoding=None):
            calls.append(url)
            ym = url.rsplit("events_", 1)[1].split("_")[0]
            if ym not in months:
                err = ex.urllib.error.HTTPError(url, 404, "Not Found", None, None)
                raise err
            return json.dumps(months[ym], ensure_ascii=False)

        orig_get, orig_sleep = ex.http_get, ex.time.sleep
        ex.http_get, ex.time.sleep = fake_get, (lambda *_: None)
        try:
            recs, st = ex.collect_tower_shibuya(TODAY, HORIZON, ex._load_team_matcher())
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep
        self.assertEqual(len(calls), 2)          # 이번 달 + 다음 달 2 GET
        self.assertIn("events_2026-12_.json", calls[0])
        self.assertIn("events_2027-01_.json", calls[1])
        self.assertEqual((st["pages_ok"], st["pages_failed"], st["kept"]), (2, 0, 2))
        self.assertEqual(sorted(r["date"] for r in recs), ["2026-12-28", "2027-01-10"])
        # cats 는 저장 레코드에서 지워진다
        self.assertTrue(all("cats" not in r for r in recs))


def _rv_li(date_text, title, href=None):
    a = ('<a href="%s" target="_blank">' % href) if href else ""
    end = "</a>" if href else ""
    return ('<li class="font_mplusone">%s<div class="eventinfo_list_inner"><time>%s</time>'
            '<div class="ctg_info-plaza1">プラザ１</div><p class="subpage_txt">%s</p></div>%s</li>'
            % (a, date_text, title, end))


class RiverplaceTests(unittest.TestCase):
    """湊町リバープレイス プラザ1/3 목록 파서."""

    def setUp(self):
        html = (
            '<ul class="eventinfo_list">'
            + _rv_li("2026年12月27日", "押忍フェス", "https://x.com/office_M_J_T_")
            + _rv_li("2027年1月24日", "オトハレFes＃90@湊町リバープレイス", "https://x.com/kagayakifes/status/1")
            + _rv_li("2027年1月30日", "イサミッチフェス", "https://suzukitaro133ent.jp/2027-01-30/")
            + _rv_li("2027年1月31日", "VIVID SOUND CIRCUIT", "https://suzukitaro133ent.jp/2027-01-30/")
            + _rv_li("2027年2月1日", "湊町リバープレイスフリーマーケット", "http://freemarket-go.com/a.html")
            + _rv_li("2027年2月2日", "ジーザス クリスマス ゴスペルコンサート", "https://example.com/gospel")
            + _rv_li("2027年2月3日", "Urahara vol.60", None)
            # 연도 오타 — 링크 URL 이 /2026-12-11/ 이라 2026 년으로 보정 → 지난 날짜로 빠진다
            + _rv_li("2027年12月11日", "イサミッチフェス", "https://suzukitaro133ent.jp/2026-12-11/")
            # 연도 오타(링크 없음) — 180일 초과 미래 가드로 빠진다
            + _rv_li("2027年12月20日", "押忍フェス", None)
            + _rv_li("11月8日", "華友祭", "https://www.instagram.com/p/x/")
            + _rv_li("2026年11月21日～22日", "COMFES", "https://comfes.site/")
            + "</ul>"
        )
        self.recs = ex.parse_riverplace_list(html, "湊町リバープレイス プラザ1", TODAY, HORIZON)

    def test_only_idol_music_fes_in_window(self):
        self.assertEqual([r["title"] for r in self.recs],
                         ["押忍フェス", "オトハレFes＃90@湊町リバープレイス", "イサミッチフェス", "VIVID SOUND CIRCUIT"])
        self.assertEqual(self.recs[0]["date"], "2026-12-27")
        self.assertEqual(self.recs[0]["venue"], "湊町リバープレイス プラザ1")
        self.assertEqual(self.recs[0]["region"], "osaka")
        self.assertTrue(self.recs[0]["long"])

    def test_typo_years_and_noise_are_dropped(self):
        dates = [r["date"] for r in self.recs]
        self.assertNotIn("2027-12-11", dates)
        self.assertNotIn("2027-12-20", dates)
        joined = " ".join(r["title"] for r in self.recs)
        for bad in ("フリーマーケット", "ゴスペル", "Urahara", "COMFES", "華友祭"):
            self.assertNotIn(bad, joined)

    def test_social_links_are_not_used_as_detail_url_and_duplicate_links_only_once(self):
        by = {r["title"]: r for r in self.recs}
        # x.com 링크(계정·게시물)는 행사별 고유 페이지가 아니므로 detailUrl 비움 → id 해시는 날짜+제목
        self.assertEqual(by["押忍フェス"]["detailUrl"], "")
        self.assertEqual(by["オトハレFes＃90@湊町リバープレイス"]["detailUrl"], "")
        # 같은 비-SNS 링크가 두 행사에 반복되면 첫 행사만 쓴다(해시 충돌 방지)
        self.assertEqual(by["イサミッチフェス"]["detailUrl"], "https://suzukitaro133ent.jp/2027-01-30/")
        self.assertEqual(by["VIVID SOUND CIRCUIT"]["detailUrl"], "")
        # 목록에 무료 표기가 없다 — 가격·워크인을 지어내지 않는다
        for r in self.recs:
            self.assertNotIn("price", r)
            self.assertNotIn("walkIn", r)


class QsMallTests(unittest.TestCase):
    """あべの/もりのみや キューズモール 목록·상세 파서."""

    LIST_HTML = (
        '<div class="l-content-list js-fillter" id="more_list">'
        '<div class="l-content-item -new"><a href="/abeno/event/detail/1261?publish_begin=26-12-21">'
        '<div class="content"><p class="event_cat ">芸能</p>'
        '<p class="title -limit-2line">龍宮城EP 「EDGE」リリースイベント詳細決定！</p>'
        '<p class="text ff-en"><span>2027年1月11日</span></p></div></a></div>'
        '<div class="l-content-item "><a href="/abeno/event/detail/1234?publish_begin=26-11-24">'
        '<div class="content"><p class="event_cat ">芸能</p>'
        '<p class="title -limit-2line">≒JOY ソロポスター展示</p>'
        '<p class="text ff-en"><span>2026年11月24日～2027年1月10日</span></p></div></a></div>'
        '<div class="l-content-item "><a href="/abeno/event/detail/1258">'
        '<div class="content"><p class="event_cat ">キャンぺーン</p>'
        '<p class="title -limit-2line">サンキューニューイヤー2027！</p>'
        '<p class="text ff-en"><span>2027年1月2日～1月3日</span></p></div></a></div>'
        '</div>'
    )

    DETAIL_HTML = (
        '<article class="article">\n<div class="event-title">\n'
        '<p class="event-category ">芸能</p>\n'
        '<h1 class="l-title-line">逢田梨香子 5th EP 『midnight』 発売記念ミニライブ＆特典会[大阪会場]詳細決定！</h1>\n'
        '<div class="info"><dl><dt>日程</dt>\n<dd><span>2027年1月23日（土）</span><br>[1部]13:00～、[2部]15:30～</dd></dl></div>\n'
        '</div>\n<div class="event-detail"><div class="content">\n'
        '<p>ミニライブはフリー観覧となりますが、ステージ前には優先観覧エリアを設けさせていただきます。</p><br />\n'
        '【会場】 あべのキューズモール 3F スカイコート<br />\n'
        '※観覧無料（優先観覧エリア有り）<br />\n'
        '</div>\n<div class="related-keywords"><p class="heading">関連キーワード</p></div>\n</div>\n'
        '</article>'
    )

    EXHIBIT_HTML = (
        '<article class="article">\n<div class="event-title">\n'
        '<p class="event-category ">芸能</p>\n'
        '<h1 class="l-title-line">≒JOY あべのキューズモール限定 プロフィール付きソロポスター展示</h1>\n'
        '<div class="info"><dl><dt>日程</dt>\n<dd><span>2026年11月24日（火）～2027年1月10日（日）</span><br></dd></dl></div>\n'
        '</div>\n<div class="event-detail"><div class="content">\n'
        '<p>プロフィール付きソロポスターを展示いたします！</p><br />\n'
        '【展示場所】 B1F：3coins＋plus前<br />\n'
        '</div>\n</div>\n</article>'
    )

    SHY_HTML = (
        '<article class="article">\n<div class="event-title">\n'
        '<p class="event-category ">芸能</p>\n'
        '<h1 class="l-title-line">『SHY スペシャルイベント January』Day1＠もりのみやキューズモールBASE（大阪）</h1>\n'
        '<div class="info"><dl><dt>日程</dt>\n<dd><span>2027年1月10日（日）</span><br>14:00～</dd></dl></div>\n'
        '</div>\n<div class="event-detail"><div class="content">\n'
        'ライブ開演：14:00（予定）<br />\n'
        '会場：もりのみやキューズモールBASE　1F BASEパーク<br />\n'
        '<p>※イベント当日フリー観覧エリアもございますが、観覧場所には限りがございます。</p>\n'
        '</div>\n</div>\n</article>'
    )

    def test_list_parser_reads_category_title_and_canonical_href(self):
        cards = ex.parse_qs_event_list(self.LIST_HTML)
        self.assertEqual(len(cards), 3)
        self.assertEqual([c["category"] for c in cards], ["芸能", "芸能", "キャンぺーン"])
        self.assertEqual(cards[0]["href"], "/abeno/event/detail/1261")  # 쿼리 제거한 정본 상세 경로
        self.assertEqual(cards[0]["title"], "龍宮城EP 「EDGE」リリースイベント詳細決定！")

    def test_detail_parser_gets_time_venue_free_and_live(self):
        info = ex.parse_qs_event_detail(self.DETAIL_HTML)
        self.assertEqual(info["category"], "芸能")
        self.assertEqual(info["date"], "2027-01-23")
        self.assertEqual(info["endDate"], "")
        self.assertEqual(info["startTime"], "13:00")        # [1部]13:00～、[2部]15:30～ → 첫 시각
        self.assertEqual(info["venue"], "あべのキューズモール 3F スカイコート")
        self.assertTrue(info["free"])
        self.assertTrue(info["live"])
        shy = ex.parse_qs_event_detail(self.SHY_HTML)
        self.assertEqual((shy["date"], shy["startTime"], shy["venue"]),
                         ("2027-01-10", "14:00", "もりのみやキューズモールBASE 1F BASEパーク"))
        self.assertTrue(shy["free"])
        self.assertTrue(shy["live"])
        exh = ex.parse_qs_event_detail(self.EXHIBIT_HTML)
        self.assertFalse(exh["live"])       # 전시는 라이브가 아니다
        self.assertFalse(exh["free"])
        self.assertEqual(exh["endDate"], "2027-01-10")

    def test_collector_fetches_only_gyouno_details_and_builds_records(self):
        urls = {"https://qs-mall.jp/abeno/event/": self.LIST_HTML,
                "https://qs-mall.jp/abeno/event/detail/1261": self.DETAIL_HTML}
        calls = []

        def fake_get(url, timeout=20, encoding=None):
            calls.append(url)
            if url in urls:
                return urls[url]
            raise RuntimeError("offline test")

        orig_get, orig_sleep = ex.http_get, ex.time.sleep
        ex.http_get, ex.time.sleep = fake_get, (lambda *_: None)
        try:
            recs, st = ex.collect_qs_mall("abeno", "あべのキューズモール", "https://qs-mall.jp/abeno/event/",
                                          "qs_abeno", TODAY, HORIZON)
        finally:
            ex.http_get, ex.time.sleep = orig_get, orig_sleep
        # 芸能 2건 중 'ポスター展示'는 제목 단계에서 제외 → 상세는 1건만 요청
        self.assertEqual(calls, ["https://qs-mall.jp/abeno/event/", "https://qs-mall.jp/abeno/event/detail/1261"])
        self.assertEqual((st["cards"], st["candidates"], st["detail_ok"], st["kept"]), (3, 1, 1, 1))
        self.assertEqual(len(recs), 1)
        r = recs[0]
        self.assertEqual((r["source"], r["date"], r["startTime"], r["region"]), ("qs_abeno", "2027-01-23", "13:00", "osaka"))
        self.assertEqual(r["venue"], "あべのキューズモール 3F スカイコート")
        self.assertEqual(r["detailUrl"], "https://qs-mall.jp/abeno/event/detail/1261")
        self.assertEqual(r["price"], "観覧無料")
        self.assertEqual((r["walkIn"], r["walkInNoteKo"]), ("ok", "관람 무료"))
        self.assertTrue(r["long"])


class EventernoteAndTicketDiveLinesTests(unittest.TestCase):
    def test_eventernote_places_430_and_704(self):
        places = {(pid, region) for pid, _n, region in ex.EVENTENTERNOTE_PLACES}
        self.assertIn((430, "tokyo"), places)   # 池袋サンシャインシティ アルパB1F 噴水広場
        self.assertIn((704, "osaka"), places)   # タワーレコード梅田NU茶屋町店
        names = {pid: n for pid, n, _r in ex.EVENTENTERNOTE_PLACES}
        self.assertIn("サンシャインシティ", names[430])
        self.assertIn("梅田NU茶屋町", names[704])

    def test_ticketdive_free_keywords_are_in_search_keywords_once(self):
        self.assertEqual(ex.TD_FREE_KEYWORDS, ("押忍フェス", "無銭"))
        for kw in ("押忍フェス", "無銭"):
            self.assertIn(kw, ex.TD_SEARCH_KEYWORDS)
        self.assertEqual(len(ex.TD_SEARCH_KEYWORDS), len(set(ex.TD_SEARCH_KEYWORDS)))


class PortalIntegrationTests(unittest.TestCase):
    """새 소스 레코드 → build_portal_events 이벤트·중복·워크인 처리."""

    def test_new_sources_build_events_with_ids_region_and_walkin(self):
        recs = [
            {"source": "tower_shibuya", "date": "2027-01-10", "title": "【豆柴の大群】1/10(日)イベント開催決定！",
             "venue": "タワーレコード渋谷店", "lineup": ["豆柴の大群"], "startTime": "13:00", "region": "tokyo",
             "long": True, "detailUrl": "https://www.towershibuya.jp/history/2027/1/10/239385"},
            {"source": "riverplace", "date": "2026-12-27", "title": "押忍フェス",
             "venue": "湊町リバープレイス プラザ1", "lineup": [], "region": "osaka", "long": True, "detailUrl": ""},
            {"source": "qs_abeno", "date": "2027-01-11", "title": "龍宮城EP 「EDGE」リリースイベント詳細決定！",
             "venue": "あべのキューズモール 3Fスカイコート", "lineup": [], "startTime": "13:00", "region": "osaka",
             "long": True, "detailUrl": "https://qs-mall.jp/abeno/event/detail/1261",
             "price": "観覧無料", "walkIn": "ok", "walkInNoteJa": "観覧無料", "walkInNoteKo": "관람 무료"},
        ]
        events, dropped = idol.build_portal_events(recs, TODAY, horizon_days=14, long_horizon_days=HORIZON)
        self.assertEqual(len(events), 3)
        by_src = {e["sourceSite"]: e for e in events}
        self.assertTrue(by_src["tower_shibuya"]["id"].startswith("portal-towe-"))
        self.assertEqual((by_src["tower_shibuya"]["region"], by_src["tower_shibuya"]["nook"]), ("tokyo", False))
        self.assertEqual(by_src["tower_shibuya"]["searchQuery"], "Shibuya--Tokyo--Japan")
        self.assertTrue(by_src["riverplace"]["id"].startswith("portal-rive-"))
        self.assertEqual((by_src["riverplace"]["region"], by_src["riverplace"]["nook"]), ("osaka", True))
        self.assertEqual(by_src["riverplace"]["time"], "공식 스케줄 확인")   # 시각 없음 — 지어내지 않는다
        qs = by_src["qs_abeno"]
        self.assertTrue(qs["id"].startswith("portal-qs_a-"))
        self.assertEqual((qs["price"], qs["walkIn"], qs["walkInNoteKo"]), ("観覧無料", "ok", "관람 무료"))
        self.assertIn("タワーレコード渋谷店", idol.PORTAL_SOURCES["tower_shibuya"])
        self.assertIn("tower_shibuya", idol.PORTAL_LONG_SOURCES)
        # 같은 입력이면 id 가 같고 서로 겹치지 않는다
        events2, _ = idol.build_portal_events(recs, TODAY, horizon_days=14, long_horizon_days=HORIZON)
        self.assertEqual([e["id"] for e in events], [e["id"] for e in events2])
        self.assertEqual(len({e["id"] for e in events}), 3)

    def test_qs_abeno_record_dedupes_eventernote_duplicate(self):
        # Eventernote: '逢田梨香子 5th EP『midnight』発売記念ミニライブ＆特典会[大阪会場] @あべのキューズモール'
        # qs_abeno:  '逢田梨香子 5th EP 『midnight』 発売記念ミニライブ＆特典会[大阪会場]詳細決定！'
        recs = [
            {"source": "eventernote", "date": "2027-01-23",
             "title": "逢田梨香子 5th EP『midnight』発売記念ミニライブ＆特典会[大阪会場] @あべのキューズモール",
             "venue": "あべのキューズモール 3Fスカイコート", "lineup": ["逢田梨香子"], "startTime": "13:00",
             "region": "osaka", "long": True, "detailUrl": "https://www.eventernote.com/events/500001"},
            {"source": "qs_abeno", "date": "2027-01-23",
             "title": "逢田梨香子 5th EP 『midnight』 発売記念ミニライブ＆特典会[大阪会場]詳細決定！",
             "venue": "あべのキューズモール 3F スカイコート", "lineup": [], "startTime": "13:00",
             "region": "osaka", "long": True, "detailUrl": "https://qs-mall.jp/abeno/event/detail/1262",
             "price": "観覧無料", "walkIn": "ok", "walkInNoteJa": "観覧無料", "walkInNoteKo": "관람 무료"},
        ]
        events, dropped = idol.build_portal_events(recs, TODAY, horizon_days=14, long_horizon_days=HORIZON)
        self.assertEqual((len(events), dropped), (1, 1))
        ev = events[0]
        self.assertEqual(ev["sourceSite"], "qs_abeno")       # 공식 상세(무료·시각) 쪽이 남는다
        self.assertEqual(ev["alsoFrom"], ["eventernote"])
        self.assertEqual(ev["lineup"], ["逢田梨香子"])         # 빈 출연진은 eventernote 에서 채운다
        self.assertEqual(ev["detailUrl"], "https://qs-mall.jp/abeno/event/detail/1262")

    def test_title_similar_handles_at_venue_suffix_and_declaration_tail(self):
        self.assertTrue(idol._title_similar("アイドル定期公演 @会場", "アイドル定期公演 詳細決定！"))
        self.assertTrue(idol._title_similar("アイドル定期公演 @会場", "アイドル定期公演 開催決定！"))
        self.assertFalse(idol._title_similar("アイドル定期公演", "別のアイドルフェス"))
        # 지나치게 짧은 이름은 포함 관계로 보지 않는다
        self.assertFalse(idol._title_similar("祭", "音楽祭"))

    def test_venue_keys_merge_variants(self):
        self.assertEqual(idol._venue_key("タワーレコード渋谷店"), "towershibuya")
        self.assertEqual(idol._venue_key("あべのキューズモール 3Fスカイコート"), "qsabeno")
        self.assertEqual(idol._venue_key("あべのキューズモール3Fスカイコート"), "qsabeno")
        self.assertEqual(idol._venue_key("もりのみやキューズモールBASE 1F BASEパーク"), "qsmorinomiya")
        self.assertEqual(idol._venue_key("湊町リバープレイス プラザ1"), "riverplace")
        self.assertEqual(idol._venue_key("湊町リバープレイス プラザ3"), "riverplace")

    def test_walkin_note_ko_for_free_viewing(self):
        self.assertEqual(idol.walkin_note_ko_from_ja("観覧無料"), "관람 무료")
        self.assertEqual(idol.walkin_note_ko_from_ja("入場無料"), "입장 무료")


class PortalCacheCompletenessTests(unittest.TestCase):
    """소스 정의가 늘어난 직후: 예전 포털 캐시에 새 소스 키가 없으면 한 번은 다시 수집한다."""

    def _run(self, report_sources):
        now = datetime.datetime(2026, 12, 27, 15, 0, tzinfo=ex.JST)
        doc = {"schema": 1, "generatedAt": "2026-12-27T14:00:00+09:00", "regions": ["osaka", "kobe", "tokyo"],
               "sources": report_sources, "report": {"status": "collected", "sources": report_sources},
               "events": [{"id": "portal-idol-x", "start": "2027-01-10", "end": "2027-01-10", "region": "osaka",
                           "artist": "既存公演", "venue": "心斎橋BIGCAT", "lineup": [], "time": "START 18:00",
                           "search": "既存公演"}]}
        calls = []

        def fake_collect(today, now_, regions):
            calls.append(regions)
            return [], {"sources": {k: {"records": 0} for k in idol.PORTAL_REQUIRED_SOURCES}}

        orig = (idol.PORTAL_PATH, idol.collect_portal_sources, idol.load_portal_manual, os.environ.get("IDOL_TICKETDIVE_REFRESH"))
        try:
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "portal.json"
                p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                idol.PORTAL_PATH = str(p)
                idol.collect_portal_sources = fake_collect
                idol.load_portal_manual = lambda: {"events": [], "patches": {}}
                os.environ["IDOL_TICKETDIVE_REFRESH"] = "0"
                events, rep, _text = idol.load_portal_events(datetime.date(2026, 12, 27), now, dry=True)
        finally:
            (idol.PORTAL_PATH, idol.collect_portal_sources, idol.load_portal_manual) = orig[:3]
            if orig[3] is None:
                os.environ.pop("IDOL_TICKETDIVE_REFRESH", None)
            else:
                os.environ["IDOL_TICKETDIVE_REFRESH"] = orig[3]
        return rep, calls

    def test_old_cache_without_new_sources_triggers_recollect(self):
        rep, calls = self._run({"idolgenba": {"records": 3}, "ticketdive": {"records": 1}})
        self.assertEqual(rep["status"], "collected")
        self.assertEqual(len(calls), 1)

    def test_cache_with_all_required_sources_is_reused(self):
        srcs = {k: {"records": 0} for k in idol.PORTAL_REQUIRED_SOURCES}
        srcs["idolgenba"] = {"records": 3}
        rep, calls = self._run(srcs)
        self.assertEqual(rep["status"], "cached")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
