"""Offline checks for venues.html · top.html · data/venue_guides.json · data/team_videos.json."""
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

HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
TODAY = datetime.date(2026, 12, 22)
NOW = datetime.datetime(2026, 12, 22, 20, 40, tzinfo=idol.JST)


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, path + "/" + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, path + "[%d]" % i)
    elif isinstance(obj, str):
        yield path, obj


def lang_violations(doc):
    bad = []
    for path, s in walk(doc):
        keys = re.findall(r"/([A-Za-z0-9_]+)", path)
        last = keys[-1] if keys else ""
        if (last.endswith("Ko") or last == "ko") and JA.search(s):
            bad.append(("KO has JP", path, s[:80]))
        if (last.endswith("Ja") or last == "ja") and HANGUL.search(s):
            bad.append(("JA has KR", path, s[:80]))
    return bad


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


class VenueGuidesDataTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(read("data/venue_guides.json"))
        self.venues = self.doc["venues"]

    def test_schema_count_and_slug_map_alignment(self):
        self.assertEqual(self.doc["schema"], 1)
        self.assertEqual(self.doc["count"], 35)
        self.assertEqual(len(self.venues), 35)
        ids = [v["id"] for v in self.venues]
        self.assertEqual(len(ids), len(set(ids)))
        # 2026-12-27 오사카 3곳(우메다amHALL·신사이바시 VARON·우메다 BANGBOO),
        # 2026-12-28 도쿄·오사카 라이브하우스 12곳(T-386)을 추가했다(23→35곳).
        self.assertLessEqual(set(idol.GUIDE_SLUG_VENUES), set(ids))
        self.assertEqual(set(idol.GUIDE_SLUG_VENUES), set(ids))
        for vid in ("umeda-amhall", "shinsaibashi-varon", "umeda-bangboo",
                    "shimokitazawa-shangri-la", "shinjuku-marz", "shibuya-star-lounge",
                    "shibuya-kinmirai-kaikan", "ebisu-creato", "spotify-o-west",
                    "shinsaibashi-clapper", "rocktown", "umeda-banana-hall",
                    "osaka-ruido", "umeda-zeela", "shinsaibashi-sunhall"):
            self.assertIn(vid, ids, vid)

    def test_ko_ja_fields_are_clean(self):
        self.assertEqual(lang_violations(self.venues), [])
        self.assertEqual(idol.public_safety_violations(read("data/venue_guides.json")), [])

    def test_groups_split_twenty_kansai_thirteen_shutoken_two_other(self):
        groups = [v["group"] for v in self.venues]
        kansai = [g for g in groups if g in ("osaka", "kansai")]
        shutoken = [g for g in groups if g in ("tokyo", "yokohama", "saitama", "chiba")]
        other = [g for g in groups if g in ("nagoya", "fukuoka")]
        self.assertEqual(len(kansai), 20)   # 오사카 19 + 고베 1
        self.assertEqual(len(shutoken), 13)  # 도쿄 9 + 요코하마 2 + 사이타마 1 + 지바 1
        self.assertEqual(len(other), 2)
        self.assertEqual(len(kansai) + len(shutoken) + len(other), 35)
        # 신규 8곳 + 2026-12-27 추가 오사카 3곳 + 2026-12-28 라이브하우스 12곳 포함 확인
        for vid in ("bigcat", "namba-hatch", "gorilla-hall-osaka", "nippon-budokan",
                    "gmo-arena-saitama", "mizuho-paypay-dome-fukuoka",
                    "vantelin-dome-nagoya", "makuhari-messe",
                    "umeda-amhall", "shinsaibashi-varon", "umeda-bangboo",
                    "shimokitazawa-shangri-la", "shinjuku-marz", "shibuya-star-lounge",
                    "shibuya-kinmirai-kaikan", "ebisu-creato", "spotify-o-west",
                    "shinsaibashi-clapper", "rocktown", "umeda-banana-hall",
                    "osaka-ruido", "umeda-zeela", "shinsaibashi-sunhall"):
            self.assertIn(vid, [v["id"] for v in self.venues], vid)

    def test_stay_link_only_for_kansai_venues_and_no_room_numbers(self):
        # 2026-12-28 T-386: 간사이 20곳 + 도쿄 라이브하우스 6곳은 숙소 연계 문구를 싣고,
        # 기존 도쿄·수도권 7곳(도쿄돔 등)·나고야·후쿠오카 2곳은 싣지 않는다.
        new_tokyo = {"shimokitazawa-shangri-la", "shinjuku-marz", "shibuya-star-lounge",
                     "shibuya-kinmirai-kaikan", "ebisu-creato", "spotify-o-west"}
        west = [v for v in self.venues if v["group"] in ("osaka", "kansai")]
        east = [v for v in self.venues if v["group"] not in ("osaka", "kansai")]
        east_no_stay = [v for v in east if v["id"] not in new_tokyo]
        east_new = [v for v in east if v["id"] in new_tokyo]
        self.assertEqual(len(west), 20)
        self.assertEqual(len(east), 15)
        self.assertEqual(len(east_new), 6)
        self.assertEqual(len(east_no_stay), 9)
        for v in west + east_new:
            self.assertTrue(v.get("stayLinkKo"), v["id"])
            self.assertTrue(v.get("stayLinkJa"), v["id"])
        for v in east_no_stay:
            self.assertFalse(v.get("stayLinkKo"), v["id"])
            self.assertFalse(v.get("stayLinkJa"), v["id"])
        for v in self.venues:
            for key in ("stayLinkKo", "stayLinkJa", "accessSummaryKo", "accessSummaryJa"):
                self.assertIsNone(idol._ROOM_NO.search(v.get(key) or ""), v["id"])

    def test_official_links_and_facts_present(self):
        for v in self.venues:
            for key in ("officialUrl", "accessUrl"):
                self.assertRegex(v[key], r"^https?://", (v["id"], key))
            if v["id"] == "umeda-banana-hall":
                # 공식 사이트가 자동 접속을 거부(HTTP 403)해 직접 확인하지 못했다 — 기록 그대로 403.
                self.assertEqual(v.get("officialHttp"), 403, v["id"])
                self.assertEqual(v.get("accessHttp"), 403, v["id"])
            else:
                self.assertEqual(v.get("officialHttp"), 200, v["id"])
                self.assertEqual(v.get("accessHttp"), 200, v["id"])
            self.assertTrue(v.get("nameKo") and v.get("nameJa") and v.get("addressKo") and v.get("addressJa"))
            self.assertIn("lockers", v)
            self.assertIn("tips", v)
            for k in ("entryKo", "entryJa", "exitKo", "exitJa"):
                self.assertIsInstance(v["tips"].get(k), list, (v["id"], k))
            self.assertEqual(lang_violations(v.get("lockers") or {}), [], v["id"])
            self.assertEqual(lang_violations(v.get("tips") or {}), [], v["id"])
            self.assertEqual(lang_violations(v.get("stations") or []), [], v["id"])

    def test_venue_guide_slug_exact_matches_only(self):
        for slug, names in idol.GUIDE_SLUG_VENUES.items():
            for name in names:
                self.assertEqual(idol.venue_guide_slug(name), slug, name)
        # 복수 회장 표기·다른 회장은 붙이지 않는다(엉뚱한 가이드 금지).
        self.assertEqual(idol.venue_guide_slug("アメリカ村 DROP / FANJ twice / BEYOND"), "")
        self.assertEqual(idol.venue_guide_slug("大阪城野外音楽堂"), "")
        self.assertEqual(idol.venue_guide_slug("ESAKA MUSE"), "")
        self.assertEqual(idol.venue_guide_slug("Kanadevia Hall（東京ドームシティ）"), "")
        self.assertEqual(idol.venue_guide_slug("아메리카무라 BEYOND 외"), "")
        # 신규 8곳 — 공연 데이터에 실제로 나오는 표기(신구 명칭 포함)가 같은 슬러그로 붙는다.
        self.assertEqual(idol.venue_guide_slug("신사이바시 BIGCAT"), "bigcat")
        self.assertEqual(idol.venue_guide_slug("心斎橋 BIGCAT"), "bigcat")
        self.assertEqual(idol.venue_guide_slug("난바Hatch"), "namba-hatch")
        self.assertEqual(idol.venue_guide_slug("なんばHatch"), "namba-hatch")
        self.assertEqual(idol.venue_guide_slug("고릴라 홀 오사카"), "gorilla-hall-osaka")
        self.assertEqual(idol.venue_guide_slug("GORILLA HALL OSAKA"), "gorilla-hall-osaka")
        self.assertEqual(idol.venue_guide_slug("일본 무도관"), "nippon-budokan")
        self.assertEqual(idol.venue_guide_slug("日本武道館"), "nippon-budokan")
        self.assertEqual(idol.venue_guide_slug("GMO 아레나 사이타마"), "gmo-arena-saitama")
        self.assertEqual(idol.venue_guide_slug("GMOアリーナさいたま"), "gmo-arena-saitama")
        self.assertEqual(idol.venue_guide_slug("さいたまスーパーアリーナ"), "gmo-arena-saitama")
        self.assertEqual(idol.venue_guide_slug("사이타마 슈퍼 아레나"), "gmo-arena-saitama")
        self.assertEqual(idol.venue_guide_slug("미즈호 PayPay 돔 후쿠오카"), "mizuho-paypay-dome-fukuoka")
        self.assertEqual(idol.venue_guide_slug("みずほPayPayドーム福岡"), "mizuho-paypay-dome-fukuoka")
        self.assertEqual(idol.venue_guide_slug("반테린 돔 나고야"), "vantelin-dome-nagoya")
        self.assertEqual(idol.venue_guide_slug("バンテリンドーム ナゴヤ"), "vantelin-dome-nagoya")
        self.assertEqual(idol.venue_guide_slug("마쿠하리 멧세"), "makuhari-messe")
        self.assertEqual(idol.venue_guide_slug("幕張メッセ"), "makuhari-messe")
        self.assertEqual(idol.venue_guide_slug("幕張メッセ 国際展示場1～11ホール・イベントホール"), "makuhari-messe")
        # 2026-12-28 라이브하우스 12곳(T-386) — 공연 데이터에 실제로 나오는 표기가 같은 슬러그로 붙는다.
        self.assertEqual(idol.venue_guide_slug("下北沢シャングリラ"), "shimokitazawa-shangri-la")
        self.assertEqual(idol.venue_guide_slug("시모키타자와 샹그리라"), "shimokitazawa-shangri-la")
        self.assertEqual(idol.venue_guide_slug("新宿MARZ"), "shinjuku-marz")
        self.assertEqual(idol.venue_guide_slug("신주쿠 MARZ"), "shinjuku-marz")
        self.assertEqual(idol.venue_guide_slug("渋谷Star Lounge"), "shibuya-star-lounge")
        self.assertEqual(idol.venue_guide_slug("시부야 Star Lounge"), "shibuya-star-lounge")
        self.assertEqual(idol.venue_guide_slug("渋谷近未来会館"), "shibuya-kinmirai-kaikan")
        self.assertEqual(idol.venue_guide_slug("시부야 킨미라이 회관"), "shibuya-kinmirai-kaikan")
        self.assertEqual(idol.venue_guide_slug("恵比寿CreAto"), "ebisu-creato")
        self.assertEqual(idol.venue_guide_slug("에비스 CreAto"), "ebisu-creato")
        self.assertEqual(idol.venue_guide_slug("Spotify O-WEST"), "spotify-o-west")
        self.assertEqual(idol.venue_guide_slug("Spotify O-WEST(Shibuya O-WEST)"), "spotify-o-west")
        self.assertEqual(idol.venue_guide_slug("心斎橋CLAPPER"), "shinsaibashi-clapper")
        self.assertEqual(idol.venue_guide_slug("신사이바시CLAPPER"), "shinsaibashi-clapper")
        self.assertEqual(idol.venue_guide_slug("ROCKTOWN"), "rocktown")
        self.assertEqual(idol.venue_guide_slug("阿倍野ROCKTOWN"), "rocktown")
        self.assertEqual(idol.venue_guide_slug("梅田BananaHall"), "umeda-banana-hall")
        self.assertEqual(idol.venue_guide_slug("梅田バナナホール"), "umeda-banana-hall")
        self.assertEqual(idol.venue_guide_slug("OSAKA RUIDO"), "osaka-ruido")
        self.assertEqual(idol.venue_guide_slug("大阪RUIDO"), "osaka-ruido")
        self.assertEqual(idol.venue_guide_slug("梅田 Zeela"), "umeda-zeela")
        self.assertEqual(idol.venue_guide_slug("우메다 Zeela"), "umeda-zeela")
        self.assertEqual(idol.venue_guide_slug("心斎橋SUNHALL"), "shinsaibashi-sunhall")
        self.assertEqual(idol.venue_guide_slug("신사이바시SUNHALL"), "shinsaibashi-sunhall")
        # 다른 회장·복수 회장 표기·옛 이름은 붙이지 않는다(엉뚱한 가이드 금지).
        self.assertEqual(idol.venue_guide_slug("梅田シャングリラ"), "")
        self.assertEqual(idol.venue_guide_slug("新栄シャングリラ"), "")
        self.assertEqual(idol.venue_guide_slug("原宿RUIDO"), "")
        self.assertEqual(idol.venue_guide_slug("下北沢シャングリラ・MOSAiC・ERA・WAVER"), "")
        self.assertEqual(idol.venue_guide_slug("心斎橋JANUS / MUSE / SOMA / CLAPPER"), "")
        self.assertEqual(idol.venue_guide_slug("SHIBUYA THE GAME & Star Lounge"), "")
        self.assertEqual(idol.venue_guide_slug("BANANA HALL / amhall / BANGBOO / Zeela"), "")


class VenuePageTests(unittest.TestCase):
    def setUp(self):
        self.html = read("venues.html")
        self.js = read("assets/venues.js")
        self.css = read("assets/venues.css")

    def test_static_ko_ja_pairs_are_clean(self):
        ko = re.findall(r'data-ko="([^"]+)"', self.html)
        ja = re.findall(r'data-ja="([^"]+)"', self.html)
        self.assertEqual(len(ko), len(ja))
        for v in ko:
            self.assertFalse(JA.search(v), v)
        for v in ja:
            self.assertFalse(HANGUL.search(v), v)

    def test_required_ui_regions_and_filters(self):
        for needle in ('id="venue-list"', 'id="region-filter"', 'id="lang-toggle"',
                       'id="loading"', 'id="load-error"', 'data-region-filter="all"',
                       'data-region-filter="kansai"', 'data-region-filter="shutoken"',
                       'data-region-filter="other"'):
            self.assertIn(needle, self.html, needle)
        for needle in ('data-ko="전체 35곳" data-ja="すべて35会場"',
                       'data-ko="오사카·간사이 20곳" data-ja="大阪・関西20会場"',
                       'data-ko="도쿄·수도권 13곳" data-ja="東京・首都圏13会場"',
                       'data-ko="나고야·후쿠오카 2곳" data-ja="名古屋・福岡2会場"'):
            self.assertIn(needle, self.html, needle)
            self.assertIn(needle, self.html, needle)
        for href in ('href="idol-stay.html"', 'href="planner.html"', 'href="top.html"',
                     'href="board.html"', 'href="shop.html"', 'href="groupbuy.html"',
                     'href="anniversary.html"', 'href="ads.html"', 'href="legal.html"'):
            self.assertIn(href, self.html, href)

    def test_js_reads_data_and_builds_maps_links_without_leaking(self):
        self.assertIn('data/venue_guides.json', self.js)
        self.assertIn('https://www.google.com/maps/search/?api=1&query=', self.js)
        self.assertNotIn("miniapp/", self.html + self.js)
        self.assertNotIn("sena-office", self.html + self.js)
        # 지도 링크는 공식 주소(addressJa) + 회장명(nameJa)으로만 만든다.
        self.assertIn("addressJa", self.js)
        self.assertIn("nameJa", self.js)
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertEqual(idol.public_safety_violations(self.js), [])

    def test_css_has_ja_font_and_palette(self):
        self.assertIn("Hiragino Maru Gothic ProN", self.css)
        self.assertIn("ヒラギノ丸ゴ ProN", self.css)
        for color in ("#FFFDFB", "#F2789B", "#A8E6CF"):
            self.assertIn(color, self.css)


class TeamVideosDataTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(read("data/team_videos.json"))
        self.teams = self.doc["teams"]
        self.idol_teams = json.loads(read("data/idol_teams.json"))

    def test_schema_count_and_verified_fields(self):
        self.assertEqual(self.doc["schema"], 1)
        self.assertEqual(self.doc["count"], len(self.teams))
        self.assertGreaterEqual(self.doc["count"], 40)
        keys = [t["teamKey"] for t in self.teams]
        self.assertEqual(len(keys), len(set(keys)))
        for t in self.teams:
            self.assertEqual(t["teamKey"], idol._norm_name(t["name"]), t["name"])
            self.assertRegex(t["videoId"], r"^[A-Za-z0-9_-]{6,20}$", t["name"])
            self.assertEqual(t["url"], "https://www.youtube.com/watch?v=" + t["videoId"])
            self.assertTrue(t["verified"], t["name"])
            self.assertEqual(t["oembedHttp"], 200, t["name"])

    def test_every_team_key_is_a_known_team(self):
        # idol_teams.json 은 앞으로 예정된 공연 라인업에서 만들어지므로, 마지막 공연이 끝난 팀은
        # 거기서 빠진다(2026-12-24 22:41 동기화에서 LunouirTiara의 12/26 공연 라인업이 비어 들어오자
        # 누락). 동영상은 검증된 자산이라 지우지 않고, 등록 프로필(idol_team_profiles.json)에
        # 있으면 알려진 팀으로 본다. 둘 다에 없는 키만 이름 정규화 오류로 잡는다.
        names = {idol._norm_name(t["name"]) for t in self.idol_teams["teams"]}
        profiles = json.loads(read("data/idol_team_profiles.json")).get("teams") or []
        names |= {idol._norm_name(t["name"]) for t in profiles}
        missing = [t["name"] for t in self.teams if t["teamKey"] not in names]
        self.assertEqual(missing, [])
        self.assertEqual(idol.public_safety_violations(read("data/team_videos.json")), [])


class TeamCardVideoTests(unittest.TestCase):
    def setUp(self):
        self.js = read("assets/team-card.js")
        self.css = read("assets/team-card.css")

    def test_video_section_is_lazy_youtube_nocookie(self):
        self.assertIn('VIDEOS_URL = dataUrl("data/team_videos.json")', self.js)
        self.assertIn('YT_EMBED = "https://www.youtube-nocookie.com/embed/"', self.js)
        self.assertIn('+ "?rel=0"', self.js)
        self.assertIn("loadVideos", self.js)
        self.assertIn("renderVideoSection", self.js)
        # iframe 은 클릭(videoOpen) 때만 만든다 — 초기 렌더는 썸네일 버튼.
        self.assertIn('document.createElement("iframe")', self.js)
        self.assertIn("current.videoOpen = true", self.js)
        self.assertLess(self.js.index("if (current && current.videoOpen) {"), self.js.index('document.createElement("iframe")'))
        self.assertIn("i.ytimg.com/vi/", self.js)
        self.assertIn(r"youtube\.com\/watch\?v=", self.js)

    def test_video_i18n_strings_are_language_clean(self):
        for needle in ('videoTitle: "🎬 대표곡 미리보기"', 'videoPlay: "여기서 재생"',
                       'videoOpen: "▶ YouTube에서 열기"'):
            self.assertIn(needle, self.js)
        for needle in ('videoTitle: "🎬 代表曲MV"', 'videoPlay: "ここで再生"',
                       'videoOpen: "▶ YouTubeで開く"'):
            self.assertIn(needle, self.js)
        # KO·JA 각 문자열에 다른 언어 문자가 섞이지 않는다.
        for m in re.finditer(r'video(?:Title|Play|Open|Note): "([^"]*)"', self.js):
            s = m.group(1)
            self.assertFalse(JA.search(s) and HANGUL.search(s), s)
        ko_block = self.js.split("ko: {", 1)[1].split("ja: {", 1)[0]
        ja_block = self.js.split("ja: {", 1)[1]
        for m in re.finditer(r'video(?:Title|Play|Open|Note|Kinds):?\s*"([^"]+)"', ko_block):
            self.assertFalse(JA.search(m.group(1)), m.group(1))
        for m in re.finditer(r'video(?:Title|Play|Open|Note|Kinds):?\s*"([^"]+)"', ja_block):
            self.assertFalse(HANGUL.search(m.group(1)), m.group(1))

    def test_css_has_video_styles(self):
        for cls in (".tc-video", ".tc-video-thumb", ".tc-video-frame", ".tc-video-fallback",
                    ".tc-video-open"):
            self.assertIn(cls, self.css)
        self.assertEqual(idol.public_safety_violations(self.js), [])


class IdolStayGuideChipTests(unittest.TestCase):
    def _render_card(self, venue):
        ev = {
            "id": "ev-guide-1", "cat": "oshi", "catLabel": "오시카츠", "region": "osaka",
            "regionLabel": "난바", "nook": True, "artist": "TEST ARTIST", "tour": "TOUR",
            "venue": venue, "start": "2027-01-03", "end": "2027-01-03", "time": "18:00",
            "ticketNote": "note", "tipTitle": "tip", "tip": "tip", "transit": "transit",
            "overlapNote": None,
            "stay": {"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04",
                     "nights": 1, "adults": 2},
            "searchQuery": "Namba Osaka Japan", "search": "artist tour venue",
        }
        av = {"id": ev["id"], "status": "na", "stay": ev["stay"],
              "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}
        return idol.render_card(ev, av, TODAY)

    def test_guide_chip_only_for_listed_venues(self):
        ka = self._render_card("교세라돔 오사카")
        self.assertIn('class="venue-guide-link meta-map" href="venues.html#kyocera-dome-osaka"', ka)
        self.assertIn('data-ko="🏟️ 가이드" data-ja="🏟️ ガイド"', ka)
        drop = self._render_card("アメリカ村 DROP")
        self.assertIn('href="venues.html#americamura-drop"', drop)
        other = self._render_card("우메다 스카이빌딩 공중정원 전망대")
        self.assertNotIn("venue-guide-link", other)
        self.assertFalse(re.search(r'class="venue-map-link venue-guide-link', ka))

    def test_template_and_generated_page_have_entry_links_and_chips(self):
        tpl = read("config/idol_stay_template.html")
        self.assertIn('href="venues.html"', tpl)
        self.assertIn('href="top.html"', tpl)
        self.assertIn('data-ko="🏟️ 회장 가이드" data-ja="🏟️ 会場ガイド"', tpl)
        self.assertIn('data-ko="🔥 주목 TOP 10" data-ja="🔥 注目TOP10"', tpl)
        html = _full_page()  # ① 인라인 40장 + 지연 로딩 청크 카드 전체
        self.assertGreater(html.count("venue-guide-link"), 100)
        self.assertIn('href="venues.html#tokyo-dome"', html)
        self.assertIn('href="top.html"', html)
        self.assertEqual(idol.public_safety_violations(tpl), [])


class Top10BuilderTests(unittest.TestCase):
    def _ev(self, eid, artist, start, venue, region="osaka", **extra):
        ja = extra.pop("artistJa", "公演" + eid)
        rec = {
            "id": eid, "cat": "oshi", "catKo": "오시카츠", "catJa": "推し活",
            "region": region, "regionKo": "오사카", "regionJa": "大阪",
            "start": start, "end": start,
            "artistKo": artist, "artistJa": ja, "tourKo": "투어", "tourJa": "ツアー",
            "venueKo": venue, "venueJa": venue, "timeKo": "", "timeJa": "",
            "t0": "18:00", "t1": "20:00", "allday": False, "nook": False, "map": "", "cal": {},
        }
        rec.update(extra)
        return rec

    def test_ranking_rules_and_grouping(self):
        events = [
            self._ev("a", "스타디움 페스", "2027-01-01", "MUFGスタジアム（国立競技場）", venueKo="MUFG 스타디움(국립경기장)"),
            self._ev("b", "돔 임박", "2026-12-24", "東京ドーム", venueKo="도쿄돔"),
            self._ev("c", "아레나", "2027-01-11", "大阪城ホール", venueKo="오사카조 홀"),
            self._ev("d", "서울 공연", "2026-12-23", "KSPOドーム", region="korea", venueKo="KSPO 돔"),
            self._ev("e1", "그룹", "2027-03-01", "京セラドーム大阪", venueKo="교세라돔 오사카", artistJa="グループ"),
            self._ev("e2", "그룹", "2027-04-01", "MUFGスタジアム（国立競技場）", venueKo="MUFG 스타디움(국립경기장)", artistJa="グループ"),
            self._ev("f", "홀", "2026-12-23", "フェスティバルホール", venueKo="페스티벌 홀"),
        ]
        doc = idol.build_top10_doc(events, TODAY, festival_ids={"a"}, now=NOW)
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["count"], 5)
        self.assertEqual(doc["candidates"], 5)  # 한국(korea) 1건 제외 · 같은 아티스트 2일정은 1개로 묶음
        by_id = {e["eventId"]: e for e in doc["events"]}
        self.assertNotIn("d", by_id)
        # 스타디움(120)+페스(25)+10일 이내(25) = 170
        self.assertEqual(by_id["a"]["score"], 170)
        self.assertEqual(by_id["a"]["tier"], 5)
        # 돔(95)+14일 이내(25) = 120
        self.assertEqual(by_id["b"]["score"], 120)
        # 같은 아티스트 2일정은 한 카드로 묶고, 가장 빠른 날짜·가장 큰 회장 규모를 쓴다.
        # 스타디움(120)+69일 이내(6) = 126
        self.assertEqual(by_id["e1"]["score"], 126)
        self.assertEqual(by_id["e1"]["tier"], 5)
        self.assertEqual(len(by_id["e1"]["dates"]), 2)
        self.assertEqual([e["eventId"] for e in doc["events"]][:2], ["a", "e1"])
        self.assertEqual(by_id["b"]["guideSlug"], "tokyo-dome")
        self.assertEqual(by_id["c"]["guideSlug"], "osaka-jo-hall")
        self.assertEqual(by_id["e1"]["guideSlug"], "kyocera-dome-osaka")
        # 이유 문구는 KO/JA 언어가 서로 섞이지 않는다.
        self.assertEqual(lang_violations(doc["events"]), [])
        self.assertEqual(idol.public_safety_violations(json.dumps(doc, ensure_ascii=False)), [])

    def test_venue_tier_keywords(self):
        self.assertEqual(idol.top10_venue_tier("MUFGスタジアム（国立競技場）")[0], 5)
        self.assertEqual(idol.top10_venue_tier("大和ハウス プレミストドーム (札幌ドーム)")[0], 5)
        self.assertEqual(idol.top10_venue_tier("東京ドーム")[0], 4)
        self.assertEqual(idol.top10_venue_tier("Kanadevia Hall（東京ドームシティ）")[0], 1)
        self.assertEqual(idol.top10_venue_tier("Kアリーナ横浜")[0], 3)
        self.assertEqual(idol.top10_venue_tier("幕張メッセ 国際展示場1～11ホール")[0], 3)
        self.assertEqual(idol.top10_venue_tier("大阪城ホール")[0], 3)
        self.assertEqual(idol.top10_venue_tier("フェスティバルホール")[0], 2)
        self.assertEqual(idol.top10_venue_tier("梅田amHALL")[0], 1)
        self.assertEqual(idol.top10_venue_tier("Zepp Namba (OSAKA)")[0], 1)


class Top10DataFileTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(read("data/oshiste_top10.json"))
        self.events = self.doc["events"]

    def test_schema_count_ranks_and_unique_ids(self):
        self.assertEqual(self.doc["schema"], 1)
        self.assertEqual(self.doc["count"], 10)
        self.assertEqual(len(self.events), 10)
        self.assertEqual([e["rank"] for e in self.events], list(range(1, len(self.events) + 1)))
        ids = [e["eventId"] for e in self.events]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertRegex(self.doc["today"], r"^\d{4}-\d{2}-\d{2}$")

    def test_scores_follow_published_rule_and_dates_are_upcoming(self):
        base = {5: 120, 4: 95, 3: 70, 2: 55, 1: 30}
        today = datetime.date.fromisoformat(self.doc["today"])
        for e in self.events:
            # 진행 중인 다일 공연(start <= today <= end)도 대상이다 — 종료일이 오늘 이상이면 된다.
            self.assertGreaterEqual(e["end"], self.doc["today"], e["eventId"])
            self.assertGreaterEqual(e["end"], e["start"])
            self.assertLessEqual(len(e["dates"]), 3 + 10)
            self.assertGreaterEqual(len(e["dates"]), 1)
            self.assertEqual(e["daysUntil"], (datetime.date.fromisoformat(e["start"]) - today).days)
            bonus = 25 if e["daysUntil"] <= 14 else 20 if e["daysUntil"] <= 30 else \
                12 if e["daysUntil"] <= 60 else 6 if e["daysUntil"] <= 90 else 0
            self.assertEqual(e["score"], base[e["tier"]] + (25 if e["festival"] else 0) + bonus, e["eventId"])
            self.assertTrue(e["reasonsKo"] and e["reasonsJa"])
        scores = [e["score"] for e in self.events]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_language_clean_and_public_safety(self):
        self.assertEqual(lang_violations(self.events), [])
        self.assertEqual(lang_violations({"criteriaKo": [self.doc["criteriaKo"]], "criteriaJa": [self.doc["criteriaJa"]]}), [])
        self.assertEqual(lang_violations({}), [])
        for e in self.events:
            self.assertNotIn(e["regionKo"], ("서울", "부산"), e["eventId"])  # 한국 일정 제외
            self.assertTrue(e["artistKo"] and e["artistJa"] and e["venueKo"] and e["venueJa"])
            self.assertRegex(e["artistKo"], r"[\w\uac00-\ud7a3]")
        self.assertEqual(idol.public_safety_violations(read("data/oshiste_top10.json")), [])
        self.assertTrue(any("조회수" in c for c in self.doc["criteriaKo"]))
        self.assertTrue(any("再生数" in c for c in self.doc["criteriaJa"]))

    def test_guide_slugs_are_valid_venue_ids(self):
        venue_ids = {v["id"] for v in json.loads(read("data/venue_guides.json"))["venues"]}
        for e in self.events:
            if e.get("guideSlug"):
                self.assertIn(e["guideSlug"], venue_ids, e["eventId"])
            for d in e["dates"]:
                if d.get("guideSlug"):
                    self.assertIn(d["guideSlug"], venue_ids, d["eventId"])


class TopPageTests(unittest.TestCase):
    def setUp(self):
        self.html = read("top.html")
        self.js = read("assets/top.js")
        self.css = read("assets/top.css")

    def test_static_ko_ja_pairs_are_clean(self):
        ko = re.findall(r'data-ko="([^"]+)"', self.html)
        ja = re.findall(r'data-ja="([^"]+)"', self.html)
        self.assertEqual(len(ko), len(ja))
        for v in ko:
            self.assertFalse(JA.search(v), v)
        for v in ja:
            self.assertFalse(HANGUL.search(v), v)

    def test_required_ui_and_transparent_label(self):
        for needle in ('id="top-list"', 'id="stat-cheer"', 'id="criteria"', 'id="criteria-body"',
                       'id="lang-toggle"', 'id="loading"', 'id="load-error"'):
            self.assertIn(needle, self.html, needle)
        self.assertIn("에디터 픽", self.html)
        self.assertIn("가짜", self.html)
        for href in ('href="idol-stay.html"', 'href="venues.html"', 'href="planner.html"',
                     'href="board.html"', 'href="shop.html"', 'href="groupbuy.html"',
                     'href="anniversary.html"', 'href="ads.html"', 'href="legal.html"'):
            self.assertIn(href, self.html, href)

    def test_js_cheer_button_is_localstorage_only(self):
        self.assertIn('data/oshiste_top10.json', self.js)
        self.assertIn('CHEER_KEY = "top:cheer:v1"', self.js)
        self.assertIn("localStorage", self.js)
        self.assertIn('aria-pressed', self.js)
        self.assertIn("data-cheer", self.js)
        self.assertIn("window.TopCore", self.js)
        self.assertNotIn("miniapp/", self.html + self.js)
        self.assertNotIn("sena-office", self.html + self.js)
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertEqual(idol.public_safety_violations(self.js), [])

    def test_css_has_ja_font_and_palette(self):
        self.assertIn("Hiragino Maru Gothic ProN", self.css)
        self.assertIn("ヒラギノ丸ゴ ProN", self.css)
        for color in ("#FFFDFB", "#F2789B", "#A8E6CF"):
            self.assertIn(color, self.css)


if __name__ == "__main__":
    unittest.main()
