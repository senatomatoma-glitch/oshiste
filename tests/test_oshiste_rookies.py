"""🌟 이달의 신인(rookies.html · data/idol_rookies.json) 오프라인 검증.

- 분류: 제목 근거만 — 데뷔/1st LIVE(`debut`), 신멤버/재시동(`member_restart`),
  기존 팀 기념(周年)·新衣装·1st TOUR·新曲 제외.
- 기간: 오늘 기준 이번 달+다음 달 자동 롤링 · 종료된 공연(end < today) 제외.
- 중복: 같은 날짜·같은 팀·같은 회장(표기 차이 포함) → 1건 병합.
- 검증된 팀 프로필(사진·소개)·대표 영상만 표시, 없으면 생략.
- HTML: KO/JA 쌍 언어 순수성(기본 본문 KO에 일본어 0건 · 토글 후 JA에 한글 0건 · 중첩 쌍 0건),
  월 탭·PR 배너(ads.html)·JSON-LD·sitemap/robots 반영.
- 체크인된 파일이 생성기와 정확히 같은지(결정성) 확인.
표준 라이브러리만 쓴다.
"""
import datetime
import json
import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_rookies as rook  # noqa: E402
import oshiste_sitemap as sitemap  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

TODAY = datetime.date(2026, 12, 27)
NOW = datetime.datetime(2026, 12, 27, 2, 0, 0, tzinfo=rook.JST)
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
CARD_RE = re.compile(r'<article class="rk-card"[^>]*>')
GA_ID = "G-G7CJCNWMYN"
GSC_TOKEN = "sYOV-07I9zbLm1mX8ibwmbPmfDalwxr930BxmKNOGNU"

_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _planner_events():
    return json.loads(read("data/idol_planner_events.json"))["events"]


def _teams():
    return json.loads(read("data/idol_teams.json"))


def _videos():
    return json.loads(read("data/team_videos.json"))


def _ev(start, artist_ja, artist_ko="", venue_ja="心斎橋VARON", venue_ko="신사이바시 VARON", eid=None, **extra):
    rec = {
        "id": eid or ("portal-test-" + re.sub(r"\W+", "", artist_ja)[:12]),
        "cat": "chika", "region": "osaka",
        "start": start, "end": extra.pop("end", start),
        "artistKo": artist_ko or artist_ja, "artistJa": artist_ja,
        "tourKo": "전국 아이돌 일정 포털 자동 수집 (TicketDive)",
        "tourJa": "全国アイドル日程ポータル自動収集（TicketDive）",
        "venueKo": venue_ko, "venueJa": venue_ja,
        "timeKo": "OPEN 17:30 / START 18:00", "timeJa": "OPEN 17:30 / START 18:00", "t0": "18:00",
        "nook": True, "map": "https://www.google.com/maps/search/?api=1&query=test",
    }
    rec.update(extra)
    return rec


class ClassifyTests(unittest.TestCase):
    def test_debut_keywords(self):
        for title, kw in (
            ("SUGAR SPARK -DEBUT ONEMAN LIVE- 【Sparkling! わんだ〜らんど】", "DEBUT"),
            ("I♡DEVIL Debut Live", "Debut"),
            ("『SNiPERデビューLIVE~狙い撃ち~』", "デビュー"),
            ("ケセラブルー デビューライブ 「夜明け前の青」", "デビュー"),
            ("Requiem HARU. 1st LIVE Black Requiem", "1st LIVE"),
            ("G.O.A.T. 1st ONE-MAN LIVE", "1st ONE-MAN"),
            ("新グループ結成ライブ", "新グループ"),
            ("プレデビュー公演", "プレデビュー"),
            ("初ライブ!!", "初ライブ"),
            ("大阪お披露目無銭公演 -黎明-", "お披露目"),
        ):
            got = rook.classify_title(title)
            self.assertEqual((got or {}).get("kind"), "debut", title)
            self.assertEqual(got["badge"], "debut", title)
            self.assertEqual(got["keyword"], kw, title)

    def test_member_restart_keywords(self):
        got = rook.classify_title("LuvHz 年末緊急単独SP公演 新メンバーお披露目")
        self.assertEqual((got["kind"], got["badge"], got["keyword"]), ("member_restart", "new_member", "新メンバーお披露目"))
        got = rook.classify_title("ワッツ◎さーくる 年内ラスト公演！〜新メンバーお披露目スペシャル〜")
        self.assertEqual((got["kind"], got["badge"]), ("member_restart", "new_member"))
        got = rook.classify_title("A 新体制お披露目公演")
        self.assertEqual((got["kind"], got["badge"], got["keyword"]), ("member_restart", "new_member", "新体制"))
        got = rook.classify_title("ZIYOLA再始動主催 「E.D.E.N」")
        self.assertEqual((got["kind"], got["badge"], got["keyword"]), ("member_restart", "restart", "再始動"))

    def test_existing_team_memorials_costume_and_tour_are_excluded(self):
        for title in (
            "イエスハッピー！デビュー15周年記念ワンマンライブ！〜15周年イヤーも輝かなきゃもったいなくない？〜",
            "新衣装お披露目ライブ",
            "AZ-ON新衣装お披露目単独公演「UNKNOWN HARDWARE」",
            "Seven Deuce 1st LIVE TOUR 2027 ~Material~",
            "Rinka 1st One-Man Tour「Symphony」",
            "X 1st TOUR 2027",
            "ACME 1st ONE-MAN TOUR",
            "A 10周年記念ライブ",
            "B 1st Anniversary Live",
            "新曲お披露目ライブ",
        ):
            self.assertIsNone(rook.classify_title(title), title)
        self.assertIsNone(rook.classify_title("サクヤコノハナ 単独定期公演 Vol.325"))
        self.assertEqual(rook.BADGES["debut"], ("데뷔", "デビュー"))
        self.assertEqual(rook.BADGES["new_member"], ("신멤버", "新メンバー"))
        self.assertEqual(rook.BADGES["restart"], ("재시동", "再始動"))


class WindowTests(unittest.TestCase):
    def test_rolling_window_is_this_month_and_next_month(self):
        self.assertEqual(rook.window_months(datetime.date(2026, 12, 27)),
                         (["2026-12", "2027-01"], datetime.date(2026, 12, 1), datetime.date(2027, 1, 31)))
        self.assertEqual(rook.window_months(datetime.date(2027, 1, 15)),
                         (["2027-01", "2027-02"], datetime.date(2027, 1, 1), datetime.date(2027, 2, 28)))
        self.assertEqual(rook.window_months(datetime.date(2027, 12, 31)),
                         (["2027-12", "2028-01"], datetime.date(2027, 12, 1), datetime.date(2028, 1, 31)))
        self.assertEqual(rook.month_key_label("2027-01"), ("2027.1", "2027年1月"))


class CollectTests(unittest.TestCase):
    def _collect(self, events, today=TODAY, teams=None, videos=None):
        doc, evs = rook.collect_rookies(events, today, teams or {"teams": []}, videos or {"teams": []},
                                        base_dir=str(ROOT))
        return doc, evs

    def test_window_ended_exclusion_and_dedupe(self):
        evs = [
            _ev("2026-12-27", "SUGAR SPARK -DEBUT ONEMAN LIVE-", eid="a1"),
            _ev("2026-12-26", "過去デビューライブ", eid="old"),
            _ev("2027-02-05", "あかつきフェス with チアフル☆メルティー DEBUT LIVE!!", eid="feb"),
            _ev("2026-12-20", "周年デビュー15周年記念ライブ", end="2026-12-21", eid="ex1"),
            _ev("2026-12-31", "新衣装お披露目ライブ", venue_ja="246 LIVEHOUSE GABU", eid="ex2"),
            _ev("2027-01-30", "Seven Deuce 1st LIVE TOUR 2027 ~Material~", eid="ex3"),
            # 같은 날짜·같은 팀(ケセラブルー)·같은 회장(표기 차이) — 두 포털
            _ev("2027-01-31", "ケセラブルー デビューライブ 「夜明け前の青」〈大阪公演〉",
                venue_ja="梅田バナナホール(BananaHall)", venue_ko="우메다바나나홀(BananaHall)",
                eid="en1", detailUrl="https://www.eventernote.com/events/503075", walkIn="unknown"),
            _ev("2027-01-31", "【大阪公演】ケセラブルー デビューライブ「夜明け前の青」",
                venue_ja="BananaHall", venue_ko="BananaHall", eid="td1",
                detailUrl="https://ticketdive.com/event/QueSera_Debut_osaka",
                ticketUrl="https://ticketdive.com/event/QueSera_Debut_osaka",
                ticketSales=[{"labelJa": "一般販売", "labelKo": "일반 판매", "kind": "first",
                              "start": "2026-12-18T20:30+09:00", "end": "2027-01-30T23:59+09:00",
                              "status": "open"}], walkIn="ok", walkInNoteKo="당일권 +¥1000", walkInNoteJa="当日券 +¥1000"),
            # 같은 팀이라도 다른 날짜/다른 회장은 합치지 않는다
            _ev("2027-01-31", "ケセラブルー デビューライブ 追加公演", venue_ja="ESAKA MUSE",
                venue_ko="에사카 뮤즈", eid="other-venue"),
        ]
        doc, out = self._collect(evs)
        ids = [e["id"] for e in out]
        self.assertIn("a1", ids)
        self.assertNotIn("old", ids)      # 끝난 공연 제외
        self.assertNotIn("feb", ids)      # 다음 달 밖(2월) 제외
        for x in ("ex1", "ex2", "ex3"):
            self.assertNotIn(x, ids)      # 기념·의상·투어 제외
        kesera = [e for e in out if e.get("teamKey") == rook._norm("ケセラブルー")]
        self.assertEqual(len(kesera), 2)  # 1/31 두 포털 → 1건 + 다른 회장 1건
        merged = next(e for e in kesera if e["venueJa"] == "BananaHall")
        self.assertEqual(sorted(merged["mergedIds"]), ["en1", "td1"])
        # 대표는 정보가 많은 TicketDive 레코드, 빈 칸은 다른 포털 값으로 보충
        self.assertEqual(merged["ticketUrl"], "https://ticketdive.com/event/QueSera_Debut_osaka")
        self.assertEqual(len(merged["ticketSales"]), 1)
        self.assertEqual(merged["walkIn"], "ok")
        self.assertEqual(merged["timeKo"], "OPEN 17:30 / START 18:00")  # EN 레코드의 시간도 보충 가능
        self.assertEqual(doc["window"]["months"], ["2026-12", "2027-01"])
        self.assertEqual(doc["counts"]["total"], len(out))

    def test_team_profile_and_video_only_when_verified(self):
        teams = {"teams": [
            {"name": "SUGAR SPARK", "photo": "assets/teams/sugarspark.webp", "bioJa": "説明", "bio": ""},
            {"name": "LuvHz", "photo": "assets/teams/luvhz.webp",
             "bioJa": "うさぎの穴／ワンダーランドをモチーフにした大阪アイドル",
             "bio": "토끼굴과 원더랜드를 모티프로 한 오사카 아이돌"},
            {"name": "SNiPER"},
        ]}
        videos = {"teams": [
            {"teamKey": rook._norm("LuvHz"), "name": "LuvHz", "url": "https://www.youtube.com/watch?v=otGHkdbfygc",
             "videoKind": "official_live", "title": "【LIVE】PANIC PARADOX / LuvHz", "verified": True},
            {"teamKey": rook._norm("SNiPER"), "name": "SNiPER", "url": "https://www.youtube.com/watch?v=unverified",
             "videoKind": "official_mv", "title": "x", "verified": False},
        ]}
        evs = [
            _ev("2026-12-27", "SUGAR SPARK -DEBUT ONEMAN LIVE-", eid="spark"),
            _ev("2026-12-27", "LuvHz 年末緊急単独SP公演 新メンバーお披露目", eid="luv"),
            _ev("2027-01-16", "『SNiPERデビューLIVE~狙い撃ち~』", eid="sniper"),
        ]
        doc, out = self._collect(evs, teams=teams, videos=videos)
        by = {e["id"]: e for e in out}
        # 사진만 있고 KO 소개가 비면 사진만 (bio 는 생략)
        self.assertEqual(by["spark"]["teamProfile"], {"photo": "assets/teams/sugarspark.webp"})
        self.assertEqual(by["luv"]["teamProfile"]["bioKo"], "토끼굴과 원더랜드를 모티프로 한 오사카 아이돌")
        self.assertEqual(by["luv"]["video"]["videoKind"], "official_live")
        self.assertNotIn("teamProfile", by["sniper"])
        self.assertNotIn("video", by["sniper"])  # verified=False 영상은 표시하지 않는다

    def test_team_extraction_matches_db_and_falls_back_to_prefix(self):
        _, pairs = rook.team_index({"teams": [{"name": "ケセラブルー"}, {"name": "SUGAR SPARK"}]})
        self.assertEqual(rook.extract_team("ケセラブルー デビューライブ", pairs)[1], rook._norm("ケセラブルー"))
        self.assertEqual(rook.extract_team("【大阪公演】ケセラブルー デビューライブ「夜明け前の青」", pairs)[1],
                         rook._norm("ケセラブルー"))
        self.assertEqual(rook.extract_team("SUGAR SPARK -DEBUT ONEMAN LIVE-", pairs)[1], rook._norm("SUGAR SPARK"))
        self.assertEqual(rook.extract_team("『G.O.A.T. 1st ONE-MAN LIVE』", pairs)[1], "goat")
        self.assertEqual(rook.extract_team("『SNiPERデビューLIVE~狙い撃ち~』", pairs)[1], "sniper")


class CheckedInFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("rookies.html")
        cls.doc = json.loads(read("data/idol_rookies.json"))
        m = re.search(r'data-today="(\d{4}-\d{2}-\d{2})"', cls.html)
        assert m, "data-today missing in rookies.html"
        cls.today = datetime.date.fromisoformat(m.group(1))
        cls.gen = datetime.datetime.fromisoformat(cls.doc["generatedAt"])

    def test_checked_in_data_matches_generator_without_team_profiles(self):
        # 팀 사진·소개·대표 영상은 동시에 도는 프로필/MV 병합 작업이 rookies 보다 먼저 바꿀 수 있다.
        # 분류·순서·기간 창·문구는 planner 만으로 결정되므로, 그 부분이 체크인된 산출물과 정확히 같은지 본다.
        names_only = {"teams": [{"name": r["name"]} for r in _teams().get("teams") or [] if r.get("name")]}
        docs = rook.build_all(_planner_events(), self.today, self.gen,
                              names_only, {"teams": []}, base_dir=str(ROOT))
        want = json.loads(docs["data/idol_rookies.json"])
        got = json.loads(read("data/idol_rookies.json"))
        for e in got["events"]:
            e.pop("teamProfile", None)
            e.pop("video", None)
        self.assertEqual(got, want)

    def test_checked_in_team_profile_and_video_are_verified_values(self):
        teams = _teams()
        by_key, _ = rook.team_index(teams)
        videos = {v.get("teamKey"): v for v in (_videos().get("teams") or []) if isinstance(v, dict)}
        for e in self.doc["events"]:
            prof = e.get("teamProfile")
            if prof:
                row = by_key.get(e.get("teamKey")) or {}
                if prof.get("photo"):
                    self.assertEqual(prof["photo"], row.get("photo"), e["id"])
                    if prof["photo"].startswith("assets/"):
                        self.assertTrue((ROOT / prof["photo"]).is_file(), prof["photo"])
                if prof.get("bioKo"):
                    self.assertEqual(prof["bioKo"], row.get("bio"), e["id"])
                    self.assertEqual(prof["bioJa"], row.get("bioJa"), e["id"])
            vid = e.get("video")
            if vid:
                src = videos.get(e.get("teamKey"))
                self.assertIsNotNone(src, e["id"])
                self.assertIs(src.get("verified"), True, e["id"])
                self.assertEqual(vid["url"], src.get("url"), e["id"])
        # HTML 카드의 사진·MV 링크도 JSON 과 1:1
        cards = {re.search(r'data-id="([^"]+)"', t).group(1): t
                 for t in re.findall(r'<article class="rk-card"[^>]*>.*?</article>', self.html, re.S)}
        self.assertEqual(set(cards), {e["id"] for e in self.doc["events"]})
        for e in self.doc["events"]:
            block = cards[e["id"]]
            has_photo = '<img class="rk-photo"' in block
            self.assertEqual(has_photo, bool((e.get("teamProfile") or {}).get("photo")), e["id"])
            has_bio = 'class="rk-bio"' in block
            self.assertEqual(has_bio, bool((e.get("teamProfile") or {}).get("bioKo")), e["id"])
            has_mv = 'class="rk-link mv"' in block
            self.assertEqual(has_mv, bool(e.get("video")), e["id"])

    def test_counts_and_required_examples(self):
        c = self.doc["counts"]
        evs = self.doc["events"]
        self.assertEqual(c["total"], len(evs))
        self.assertEqual(c["debut"] + c["member_restart"], c["total"])
        self.assertEqual(c["new_member"] + c["restart"], c["member_restart"])
        self.assertEqual(sum(c["byMonth"].values()), c["total"])
        self.assertTrue(c["total"] >= 5, c["total"])
        want_months, _, _ = rook.window_months(self.today)
        self.assertEqual(self.doc["window"]["months"], want_months)
        self.assertEqual(self.doc["today"], self.today.isoformat())
        for m in self.doc["window"]["months"]:
            self.assertTrue(any(e["month"] == m for e in evs), m)
        titles = " / ".join(e["titleJa"] for e in evs)
        for needle in ("SUGAR SPARK", "SNiPER", "I♡DEVIL", "ケセラブルー"):
            self.assertIn(needle, titles, needle)
        for bad in ("15周年", "新衣装", "1st LIVE TOUR", "1st One-Man Tour"):
            self.assertNotIn(bad, titles, bad)
        for e in evs:
            self.assertIn(e["kind"], ("debut", "member_restart"), e["id"])
            self.assertIn(e["badge"], ("debut", "new_member", "restart"), e["id"])
            self.assertTrue(e["keyword"], e["id"])
            self.assertGreaterEqual(e["end"], self.doc["today"], e["id"])  # 종료된 공연 없음
        # 케세라부르는 두 포털(이벤타노트+TicketDive)이 1건으로 병합됐다
        kes = [e for e in evs if e.get("teamKey") == rook._norm("ケセラブルー")]
        self.assertEqual(len(kes), 1)
        self.assertEqual(len(kes[0]["mergedIds"]), 2)

    def test_html_cards_and_filters(self):
        cards = CARD_RE.findall(self.html)
        self.assertEqual(len(cards), self.doc["counts"]["total"])
        for e in self.doc["events"]:
            self.assertIn('data-id="%s" data-kind="%s" data-badge="%s" data-month="%s"' % (
                e["id"], e["kind"], e["badge"], e["month"]), self.html, e["id"])
        # 월 탭(전체 + 이번 달 + 다음 달)과 구분 칩
        self.assertIn('data-rk-month-tab="all"', self.html)
        for m in self.doc["window"]["months"]:
            self.assertIn('data-rk-month-tab="%s"' % m, self.html)
            self.assertIn(rook.month_key_label(m)[0], self.html)  # e.g. 2026.12 표기
        for kind in ("debut", "member_restart"):
            self.assertIn('data-rk-kind-chip="%s"' % kind, self.html)
        self.assertIn('<p class="rk-empty" id="rk-empty" hidden', self.html)
        self.assertIn("data-rk-card", self.html)

    def test_pr_banners_top_and_bottom_link_ads(self):
        self.assertEqual(self.html.count('class="pr-banner"'), 2)
        self.assertIn('class="pr-banner" id="pr-banner-top" href="ads.html"', self.html)
        self.assertIn('class="pr-banner" id="pr-banner-bottom" href="ads.html"', self.html)
        top = self.html.index('id="pr-banner-top"')
        first_card = self.html.index('<article class="rk-card"')
        last_card = self.html.rindex("</article>")
        bottom = self.html.index('id="pr-banner-bottom"')
        self.assertLess(top, first_card)
        self.assertGreater(bottom, last_card)
        self.assertIn('data-ko="신청하기 →" data-ja="申し込む →"', self.html)

    def test_head_meta_jsonld_and_assets(self):
        head = self.html.split("</head>", 1)[0]
        self.assertIn("<title>%s</title>" % rook.TITLE_KO, head)
        self.assertIn('<meta name="description" content="%s">' % rook.DESC_KO, head)
        self.assertIn('<link rel="canonical" href="https://oshiste.com/rookies.html">', head)
        self.assertIn('<meta property="og:url" content="https://oshiste.com/rookies.html">', head)
        self.assertIn('assets/lang-detect.js', head)
        self.assertIn('assets/landing.css', self.html)
        self.assertIn('src="assets/landing.js', self.html)
        self.assertEqual(self.html.count("googletagmanager.com/gtag/js?id=%s" % GA_ID), 1)
        self.assertIn('<meta name="google-site-verification" content="%s" />' % GSC_TOKEN, head)
        blocks = LD_RE.findall(self.html)
        self.assertEqual(len(blocks), 1)
        doc = json.loads(blocks[0])
        self.assertEqual(doc["@context"], "https://schema.org")
        types = [n["@type"] for n in doc["@graph"]]
        self.assertEqual(types, ["WebSite", "CollectionPage", "BreadcrumbList", "ItemList"])
        page = doc["@graph"][1]
        self.assertEqual(page["name"], rook.TITLE_KO)
        self.assertEqual(page["description"], rook.DESC_KO)
        self.assertEqual(doc["@graph"][3]["numberOfItems"], self.doc["counts"]["total"])
        for item in doc["@graph"][3]["itemListElement"]:
            self.assertTrue(item["item"]["name"], item["item"]["@id"])
            self.assertEqual(item["item"]["@type"], "MusicEvent")
        # JSON-LD 한국어 문자열에 일본어 0건 (alternateName 제외)
        def walk(o, path=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    yield from walk(v, path + "/" + str(k))
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    yield from walk(v, path + "[%d]" % i)
            elif isinstance(o, str):
                yield path, o
        for path, value in walk(doc):
            if "alternateName" in path:
                continue
            self.assertIsNone(JA.search(value), (path, value[:80]))

    def test_public_safety_guard(self):
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertEqual(idol.public_safety_violations(read("data/idol_rookies.json")), [])

    def test_language_purity_and_toggle(self):
        body = self.html.split("</head>", 1)[1]
        ko_vals = re.findall(r'data-ko="([^"]*)"', body)
        ja_vals = re.findall(r'data-ja="([^"]*)"', body)
        self.assertTrue(ko_vals and len(ko_vals) == len(ja_vals))
        for v in ko_vals:
            self.assertIsNone(JA.search(v), ("data-ko", v[:80]))
        for v in ja_vals:
            self.assertIsNone(HANGUL.search(v), ("data-ja", v[:80]))
        # 토글 후 표시 텍스트 상당: KO 모드 일본어 0건 · JA 모드 한글 0건 · 중첩 쌍 0건
        ko_sim = _LangDom("ko")
        ko_sim.feed(body)
        ja_sim = _LangDom("ja")
        ja_sim.feed(body)
        self.assertEqual(ko_sim.nested_pairs, [])
        self.assertIsNone(JA.search(ko_sim.text), JA.findall(ko_sim.text)[:5])
        self.assertIsNone(HANGUL.search(ja_sim.text), HANGUL.findall(ja_sim.text)[:5])
        # 헤더 h1 · 랭 버튼 · JA 제목/설명
        self.assertIn('<h1 data-ko="🌟 이달의 신인" data-ja="🌟 今月の新人">', body)
        self.assertIn('id="lang-toggle"', body)
        self.assertIn('data-title-ja="%s"' % rook.TITLE_JA, body)
        self.assertIsNone(HANGUL.search(rook.TITLE_JA))
        self.assertIsNone(HANGUL.search(rook.DESC_JA))

    def test_sitemap_robots_and_template_nav(self):
        self.assertIn('data-ko="🌟 이달의 신인" data-ja="🌟 今月の新人"', read("config/idol_stay_template.html"))
        tpl = read("config/idol_stay_template.html")
        self.assertIn('<a class="hero-board" href="rookies.html" data-ko="🌟 이달의 신인" data-ja="🌟 今月の新人"', tpl)
        self.assertIn("Allow: /rookies.html", read("robots.txt"))
        self.assertIn("<loc>https://oshiste.com/rookies.html</loc>", read("sitemap.xml"))
        self.assertIn("<lastmod>%s</lastmod>" % sitemap.data_lastmod_dates()[("rookies.html")], read("sitemap.xml"))
        pairs = dict(sitemap.DATA_DRIVEN_PAGES)
        self.assertTrue(pairs["rookies.html"].endswith("data/idol_rookies.json"))


class _LangDom(HTMLParser):
    """landing.js applyLang() 결과의 표시 텍스트를 흉내 낸다(중첩 쌍 기록)."""

    def __init__(self, lang):
        super().__init__(convert_charrefs=True)
        self.lang = lang
        self.pair_text = []
        self.loose_text = []
        self.nested_pairs = []
        self.stack = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
            return
        is_pair = "data-ko" in d and "data-ja" in d
        if is_pair:
            if any(p for _, p in self.stack):
                self.nested_pairs.append((tag, d.get("data-ko", "")))
            self.pair_text.append(d.get("data-ja" if self.lang == "ja" else "data-ko", ""))
        if tag not in _VOID_TAGS:
            self.stack.append((tag, is_pair))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if tag in _VOID_TAGS:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        if any(p for _, p in self.stack):
            return
        self.loose_text.append(data)

    @property
    def text(self):
        return "\n".join(self.pair_text + self.loose_text)


if __name__ == "__main__":
    unittest.main()
