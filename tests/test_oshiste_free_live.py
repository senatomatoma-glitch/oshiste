# -*- coding: utf-8 -*-
"""오시스테 🆓 무료 라이브(無銭ライブ) — 분류·오탐 필터·페이지·사이트맵 검증.

- 오탐 방지: 실제 유료 공연(ADV ¥3,500 등) + 부가 안내(小学生·中学生以下無料 / 再入場無料 / ドリンク無料)는
  complete 로 절대 오분류하지 않는다(excluded).
- 観覧無料·入場無料·一般 ¥0·無銭 → complete / 女性 ¥0·新規 ¥0·学生 ¥0·後方無銭·先着N名限定 → conditional.
- 페이지: data/idol_free_lives.json 이 단일 출처이고 free-live.html · free-live-ja.html 은 같은 build_all 결과다.
- KO 칸에 일본어 0건 · JA 칸에 한글 0건 · data-ko/data-ja 중첩 0건.
- sitemap.xml · robots.txt · oshiste_sitemap.DATA_DRIVEN_PAGES 등록 · sync_idol_stay 파이프라인 연결.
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
import oshiste_free_live as fl  # noqa: E402
import oshiste_sitemap as sitemap  # noqa: E402

BASE = "https://oshiste.com/"
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def load_json(name: str):
    return json.loads(read(name))


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}


class _LangDom(HTMLParser):
    """landing.js applyLang() 실행 뒤의 표시 텍스트를 흉내 내고 data-ko/data-ja 중첩을 센다."""

    def __init__(self, lang: str):
        super().__init__(convert_charrefs=True)
        self.lang = lang
        self.stack = []
        self.nested = 0
        self.pair_text = []
        self.loose_text = []
        self.aria = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
            return
        if tag in _VOID_TAGS:
            if "data-aria-ko" in d and "data-aria-ja" in d:
                self.aria.append(d["data-aria-ja" if self.lang == "ja" else "data-aria-ko"])
            return
        is_pair = ("data-ko" in d and "data-ja" in d)
        if is_pair:
            if any(p for _, p in self.stack):
                self.nested += 1
            self.pair_text.append(d["data-ja" if self.lang == "ja" else "data-ko"])
        if "data-aria-ko" in d and "data-aria-ja" in d:
            self.aria.append(d["data-aria-ja" if self.lang == "ja" else "data-aria-ko"])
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
    def text(self) -> str:
        return "\n".join(self.pair_text + self.loose_text)


def simulate(name: str, lang: str) -> _LangDom:
    text = read(name)
    sim = _LangDom(lang)
    sim.feed(text.split("</head>", 1)[1])
    return sim


class ClassificationFalsePositiveTests(unittest.TestCase):
    """오탐 필터 — 실제 유료 공연의 부가 안내만 있는 건은 complete 가 되면 안 된다."""

    def test_paid_show_with_reentry_or_drink_free_is_excluded(self):
        for price in ("ADV ¥3,500 / 再入場無料", "前売 ¥3,000 / ドリンク無料",
                      "ADV ¥3,500 / ドリンク代無料"):
            res = fl.classify_event("通常の有料公演", price)
            self.assertEqual(res[0] if res else None, "excluded", price)

    def test_paid_show_with_minor_free_is_excluded(self):
        for price in ("ADV ¥3,500 (小学生以下無料)", "ADV ¥3,500 / 中学生以下無料",
                      "18歳以上1000円（ﾜﾝﾄﾞﾘ付き） 18歳未満0円（ﾜﾝﾄﾞﾘ付き）",
                      "ADV./DOOR ¥3,500/¥4,000別途Drink代¥700 https://livepocket.jp/e/x【中学生以下の方は入場無料】"):
            res = fl.classify_event("通常の有料公演", price)
            self.assertEqual(res[0] if res else None, "excluded", price)

    def test_actual_bangboo_event_is_not_complete(self):
        # 2027-01-10 砂利BoyZ 3rd Live at 梅田BANGBOO — ADV ¥3,500 + 中学生以下無料
        price = ("ADV./DOOR ¥3,500/¥4,000別途Drink代¥700 https://livepocket.jp/e/jariboyz_3rd_live"
                 "【中学生以下の方は入場無料】 中学生以下のお客様は入場無料です。")
        res = fl.classify_event("砂利BoyZ 3rd Live at 梅田BANGBOO", price, "当日券 ¥4,000")
        self.assertEqual(res[0], "excluded")

    def test_drink_fee_700yen_is_not_matched_as_zero_yen(self):
        self.assertIsNone(fl.classify_event("通常の有料公演", "D代700円"))
        self.assertIsNone(fl.classify_event("通常の有料公演", "前売 ¥3,000 / 当日 ¥3,500 (1D ¥700 別途)"))


class ClassificationPositiveTests(unittest.TestCase):
    def test_kanran_muryo_and_nyujo_muryo_are_complete(self):
        self.assertEqual(fl.classify_event("【H!☆7】 フリーライブ", "観覧無料"), ("complete", []))
        self.assertEqual(fl.classify_event("リリースイベント", "入場無料"), ("complete", []))
        self.assertEqual(fl.classify_event("リリースイベント", "観覧無料"), ("complete", []))

    def test_general_yen0_is_complete(self):
        self.assertEqual(fl.classify_event("単独公演", "一般 ¥0 / 優先 ¥3,000"), ("complete", []))
        self.assertEqual(fl.classify_event("単独公演", "adv ¥0 / door ¥1,000"), ("complete", []))
        self.assertEqual(fl.classify_event("単独公演", "前売 ￥0 / 当日 ￥1,000"), ("complete", []))
        self.assertEqual(fl.classify_event("単独公演", "FC最優先入場￥3,000/優先入場￥3,000/一般￥0"), ("complete", []))

    def test_mushin_title_is_complete(self):
        self.assertEqual(fl.classify_event("ハルニシオン年末感謝祭 無銭ライブ", "D代600円"), ("complete", []))
        self.assertEqual(fl.classify_event("謹賀新年初無銭", "D代700円"), ("complete", []))
        self.assertEqual(fl.classify_event("全員無料ライブ", ""), ("complete", []))
        self.assertEqual(fl.classify_event("New Year Free LIVE", "D代700円"), ("complete", []))

    def test_female_yen0_is_conditional(self):
        self.assertEqual(fl.classify_event("単独公演", "女性 ¥0 / 一般 ¥1,500"), ("conditional", ["female"]))
        self.assertEqual(fl.classify_event("単独公演", "料金：前方 ￥4,000 / 一般 ￥2,000 / 女性 ￥0"),
                         ("conditional", ["female"]))

    def test_new_student_birthday_are_conditional(self):
        self.assertEqual(fl.classify_event("単独公演", "新規無料 ¥0"), ("conditional", ["new"]))
        self.assertEqual(fl.classify_event("単独公演", "学生 ¥0"), ("conditional", ["student"]))
        self.assertEqual(fl.classify_event("単独公演", "お誕生日無料チケット；¥0"), ("conditional", ["birthday"]))
        self.assertEqual(fl.classify_event("単独公演", "新規・学生エリア:¥0"), ("conditional", ["new", "student"]))

    def test_slash_label_list_keeps_condition(self):
        # 우선티켓/일반티켓/신규·여성·학생티켓 ¥5,000/¥2,000/¥0 — ¥0 앞 라벨이 조건
        res = fl.classify_event("ROAD TO 3rd ANNIVERSARY",
                                "優先チケット/一般チケット/新規・女性・学生チケット ¥5,000/¥2,000/¥0（別途1Drink代金¥700-必要）")
        self.assertEqual(res, ("conditional", ["female", "new", "student"]))

    def test_title_conditions(self):
        self.assertEqual(fl.classify_event("キミトライブ!!~後方無銭！年末スペシャル~", "D代600円"),
                         ("conditional", ["rear"]))
        self.assertEqual(fl.classify_event("先着150名限定無料ワンマン", "ADV/DOOR ￥0"), ("conditional", ["first_n"]))
        self.assertEqual(fl.classify_event("2027/1/23 MEN'S FREE LIVE", "¥2,000〜"), ("conditional", ["mens"]))

    def test_bare_yen0_price_is_conditional_unknown(self):
        self.assertEqual(fl.classify_event("単独公演", "¥0〜"), ("conditional", ["unknown0"]))

    def test_walkin_day_ticket_zero_is_complete(self):
        self.assertEqual(fl.classify_event("単独公演", "¥1,000〜", "当日券 ¥0"), ("complete", []))
        self.assertEqual(fl.classify_event("TASTING PLAY!＋＋#11", "", "当日券 ¥0"), ("complete", []))

    def test_no_free_evidence_is_none(self):
        self.assertIsNone(fl.classify_event("通常の有料公演", "前売 ¥3,000 / 当日 ¥3,500"))
        self.assertIsNone(fl.classify_event("通常の有料公演", ""))

    def test_plus1d_and_amount(self):
        self.assertEqual(fl.detect_plus1d("D代600円"), (True, 600))
        self.assertEqual(fl.detect_plus1d("1ドリンク代￥700別途必要"), (True, 700))
        self.assertEqual(fl.detect_plus1d("AViDAVi大晦日フリーライブ"), (False, None))
        plus1d, yen = fl.detect_plus1d("金曜定期《無銭2D》五反田アイドルライブ D代700円")
        self.assertTrue(plus1d)
        self.assertEqual(yen, 700)


class FreeLiveDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_json("data/idol_free_lives.json")
        cls.html = read("free-live.html")
        cls.ja = read("free-live-ja.html")
        cls.events = cls.doc["events"]
        cls.counts = cls.doc["counts"]

    def test_counts_are_consistent(self):
        c = self.counts
        self.assertEqual(c["total"], len(self.events))
        self.assertEqual(c["complete"] + c["conditional"], c["total"])
        self.assertEqual(c["complete"], sum(1 for e in self.events if e["kind"] == "complete"))
        self.assertEqual(c["conditional"], sum(1 for e in self.events if e["kind"] == "conditional"))
        self.assertEqual(sum(c["byRegion"].values()), c["total"])
        for key in ("tokyo", "osaka", "other"):
            self.assertEqual(c["byRegion"][key],
                             sum(1 for e in self.events if e["regionGroup"] == key))
        self.assertEqual(c["excluded"], len(self.doc["excluded"]))
        # 오탐 제외(中学生以下 무료 등) 건수가 실제로 1건 이상 잡혀 있다
        self.assertGreaterEqual(c["excluded"], 1)
        self.assertTrue(all(x["reason"] == "minor" for x in self.doc["excluded"]))

    def test_events_are_upcoming_and_sorted(self):
        today = self.doc["today"]
        for e in self.events:
            self.assertGreaterEqual(e["end"], today, e["id"])
        keys = [(e["start"], e["t0"] or "99:99") for e in self.events]
        self.assertEqual(keys, sorted(keys))

    def test_kinds_and_conditions(self):
        for e in self.events:
            self.assertIn(e["kind"], ("complete", "conditional"), e["id"])
            self.assertIn(e["regionGroup"], ("tokyo", "osaka", "other"), e["id"])
            if e["kind"] == "complete":
                self.assertEqual(e["conditions"], [], e["id"])
            else:
                self.assertTrue(e["conditions"], e["id"])
                for c in e["conditions"]:
                    self.assertIn(c, fl.CONDITION_LABELS, e["id"])

    def test_excluded_events_never_in_events(self):
        ids = {e["id"] for e in self.events}
        for x in self.doc["excluded"]:
            self.assertNotIn(x["id"], ids)

    def test_every_card_has_type_badges_and_plus1d_when_needed(self):
        for e in self.events:
            card = self.html.split('data-id="%s"' % e["id"], 1)
            self.assertEqual(len(card), 2, e["id"])
            frag = card[1].split("</article>", 1)[0]
            if e["kind"] == "complete":
                self.assertIn('data-ko="완전 무료"', frag, e["id"])
            else:
                self.assertIn('data-ko="조건부 ¥0"', frag, e["id"])
                self.assertIn("fl-cond", frag, e["id"])
            if e["plus1d"]:
                self.assertIn("+1D 별도", frag, e["id"])
        # 이벤트 카드 수 = 전체 건수
        self.assertEqual(self.html.count('<article class="fl-card"'), self.counts["total"])

    def test_deep_links_for_detail_and_share(self):
        first = self.events[0]["id"]
        self.assertIn('href="idol-stay.html?event=%s"' % first, self.html)
        self.assertIn('href="free-live.html?event=%s"' % first, self.html)
        self.assertIn('data-fl-detail="%s"' % first, self.html)
        self.assertIn('data-fl-share="%s"' % first, self.html)
        self.assertIn('idol-stay-ja.html', self.html)  # JA 모드 상세 딥링크
        self.assertIn('focusEvent(queryParam("event"))', self.html)

    def test_page_registered_everywhere(self):
        self.assertIn("Allow: /free-live.html", read("robots.txt"))
        self.assertIn("Allow: /free-live-ja.html", read("robots.txt"))
        self.assertIn("<loc>%sfree-live.html</loc>" % BASE, read("sitemap.xml"))
        pairs = dict(sitemap.DATA_DRIVEN_PAGES)
        self.assertEqual(pairs.get("free-live.html"), str(ROOT / "data" / "idol_free_lives.json"))
        self.assertEqual(sitemap.data_lastmod_dates().get("free-live.html"), self.doc["generatedAt"][:10])
        # 파이프라인 연결 — sync_idol_stay 이 매 동기화마다 free-live 세 파일을 다시 만든다
        src = read("scripts/sync_idol_stay.py")
        self.assertIn("oshiste_free_live.build_all(", src)
        self.assertEqual(src.count("free_live_docs"), src.count("free_live_docs"))
        self.assertGreaterEqual(src.count("free_live_docs"), 4)


class FreeLivePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("free-live.html")
        cls.ja = read("free-live-ja.html")
        cls.doc = load_json("data/idol_free_lives.json")

    def test_head_seo_and_structured_data(self):
        head = head_of(self.html)
        title = re.search(r"<title>(.*?)</title>", head, re.S).group(1)
        desc = meta(head, "name", "description")
        self.assertIn("무료 라이브", title)
        self.assertIsNone(JA.search(title))
        self.assertIsNone(JA.search(desc))
        self.assertTrue(desc and len(desc) >= 40)
        self.assertEqual(meta(head, "property", "og:url"), BASE + "free-live.html")
        self.assertIn('<link rel="canonical" href="%sfree-live.html">' % BASE, head)
        self.assertIn('<link rel="alternate" hreflang="ko" href="%sfree-live.html">' % BASE, head)
        self.assertIn('<link rel="alternate" hreflang="x-default" href="%sfree-live.html">' % BASE, head)
        self.assertNotIn("free-live-ja.html", head)
        blocks = LD_RE.findall(self.html)
        self.assertGreaterEqual(len(blocks), 1)
        graph = json.loads(blocks[0])["@graph"]
        types = [n.get("@type") for n in graph]
        self.assertIn("CollectionPage", types)
        self.assertIn("BreadcrumbList", types)
        self.assertIn("ItemList", types)
        page = next(n for n in graph if n.get("@type") == "CollectionPage")
        self.assertEqual(page["url"], BASE + "free-live.html")
        # KO JSON-LD 문자열에 일본어 0건 (alternateName 제외)
        for node in graph:
            for k, v in node.items():
                if k == "alternateName":
                    continue
                if isinstance(v, str):
                    self.assertIsNone(JA.search(v), (k, v))
        self.assertIn("google-site-verification", head)
        self.assertIn("googletagmanager.com/gtag/js?id=G-G7CJCNWMYN", head)
        self.assertEqual(head.find("<script src="), head.find('<script src="assets/lang-detect.js?v=20261226"></script>'))

    def test_ko_ja_language_purity_and_no_nested_pairs(self):
        ko = simulate("free-live.html", "ko")
        ja = simulate("free-live.html", "ja")
        self.assertEqual(ko.nested, 0)
        self.assertIsNone(JA.search(ko.text), "KO 표시 텍스트에 일본어가 있음")
        self.assertIsNone(HANGUL.search(ja.text), "JA 표시 텍스트에 한글이 있음")
        for a in ko.aria:
            self.assertIsNone(JA.search(a), a)
        for a in ja.aria:
            self.assertIsNone(HANGUL.search(a), a)
        # html 바깥 속성(data-ko/data-ja) 자체도 언어 순수
        for ko_v, ja_v in re.findall(r'data-ko="([^"]*)" data-ja="([^"]*)"', self.html):
            self.assertIsNone(JA.search(ko_v), ko_v)
            self.assertIsNone(HANGUL.search(ja_v), ja_v)

    def test_filters_and_kpi_cards_present(self):
        self.assertIn('data-fl-stat="all"', self.html)
        self.assertIn('data-fl-stat="complete"', self.html)
        self.assertIn('data-fl-stat="conditional"', self.html)
        for key in ("all", "tokyo", "osaka", "other"):
            self.assertIn('data-fl-region-chip="%s"' % key, self.html)
        for key in ("all", "complete", "conditional"):
            self.assertIn('data-fl-kind-chip="%s"' % key, self.html)
        self.assertIn('id="lang-toggle"', self.html)
        self.assertIn('class="home-btn"', self.html)

    def test_ja_stub_redirects_and_canonicalizes_to_ko_page(self):
        head = head_of(self.ja)
        self.assertIn('lang="ja"', self.ja)
        self.assertIn('<link rel="canonical" href="%sfree-live.html">' % BASE, head)
        self.assertIn('<meta property="og:url" content="%sfree-live-ja.html">' % BASE, head)
        self.assertNotIn("hreflang", head)
        self.assertIn('window.location.replace("free-live.html?" + rest.join("&"))', self.ja)
        self.assertIn("free-live.html?lang=ja", self.ja)

    def test_ja_stub_meta_is_japanese_no_hangul(self):
        # 2026-12-29 라운드7 — free-live-ja.html 의 한국어 메타 3줄(og:image:alt · og:site_name · twitter:image:alt)을
        # 다른 -ja 진입 페이지와 같은 일본어 값(landing.JA_ENTRY_ALT · JA_ENTRY_SITE_NAME)으로 바꿨다.
        hits = sorted(set(HANGUL.findall(self.ja)))
        self.assertEqual(hits, [], hits)
        self.assertEqual(len([ln for ln in self.ja.splitlines() if HANGUL.search(ln)]), 0)
        head = head_of(self.ja)
        self.assertEqual(meta(head, "property", "og:image:alt"),
                         "推しステ（オシステ） — アイドル公演日程 × ライブ周辺のおすすめ宿")
        self.assertEqual(meta(head, "name", "twitter:image:alt"),
                         "推しステ（オシステ） — アイドル公演日程 × ライブ周辺のおすすめ宿")
        self.assertEqual(meta(head, "property", "og:site_name"), "推しステ（オシステ）")
        self.assertEqual(fl.render_ja_stub(), self.ja)

    def test_generation_is_deterministic_and_matches_checked_in_files(self):
        now = datetime.datetime.fromisoformat(self.doc["generatedAt"])
        today = datetime.date.fromisoformat(self.doc["today"])
        planner = load_json("data/idol_planner_events.json")
        curated = load_json("data/idol_events.json")["events"]
        auto = load_json("data/idol_events_auto.json")["events"]
        portal = load_json("data/idol_portal_events.json")["events"]
        docs = fl.build_all(planner["events"], curated, auto, portal, today, now)
        self.assertEqual(docs["free-live.html"], self.html)
        self.assertEqual(docs["free-live-ja.html"], self.ja)
        self.assertEqual(docs["data/idol_free_lives.json"], read("data/idol_free_lives.json"))


class FreeLivePatchDeterminismTests(unittest.TestCase):
    """CI(sync_idol_stay) 경로와 단독(oshiete_free_live) 경로의 드리프트 회귀 방지 (2026-12-29).

    sync_idol_stay 는 수집 이벤트에 공식 확인값 EVENT_FIELD_PATCHES 를 적용한 뒤 free-live 를 만들고,
    체크인된 원본 JSON(idol_portal_events.json)에는 보강 전 값(price 빈 값)이 남는다.
    단독 실행·결정성 테스트도 같은 표를 읽어야 147 vs 148 같은 건수 드리프트가 다시 생기지 않는다.
    """

    PATCHED_ID = "portal-idol-d9c5512c05"  # 2027-01-07 アイドル好きで何がわるい — 一般 ¥0（+2D）

    def test_patch_table_is_shared_single_source(self):
        import oshiste_event_patches as patches
        import sync_idol_stay as idol
        self.assertIs(idol.EVENT_FIELD_PATCHES, patches.EVENT_FIELD_PATCHES)
        self.assertIs(idol.apply_event_patches, patches.apply_event_patches)

    def test_raw_price_index_applies_official_patch_without_mutating_source(self):
        portal = load_json("data/idol_portal_events.json")["events"]
        raw = next(e for e in portal if e.get("id") == self.PATCHED_ID)
        # 2026-12-29 라운드10(604adc0 전 포털 가격 자동 추출): TicketDive 상세 캐시 가격이 원본 이벤트에도 채워졌다 —
        #   예전처럼 빈 값이 아니라 자동 추출 최저가 ¥2,000 이 들어 있다(공식 확인 패치가 이 위에 적용).
        self.assertEqual(raw.get("price") or "", "¥2,000")
        idx = fl.raw_price_index([], [], [raw])
        self.assertEqual(idx[self.PATCHED_ID]["price_ja"], "優先 ¥2,000（+1D） / 一般 ¥0（+2D）")
        self.assertEqual(raw.get("price") or "", "¥2,000")  # 원본 dict 는 그대로

    def test_patched_free_event_is_included_identically_to_sync_path(self):
        doc = load_json("data/idol_free_lives.json")
        hit = [e for e in doc["events"] if e["id"] == self.PATCHED_ID]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["kind"], "conditional")
        self.assertIn("一般 ¥0", hit[0]["feeNoteJa"])
        # build_all 은 보강 전 원본 입력만으로도 체크인 파일과 같은 건수를 낸다
        planner = load_json("data/idol_planner_events.json")["events"]
        curated = load_json("data/idol_events.json")["events"]
        auto = load_json("data/idol_events_auto.json")["events"]
        portal = load_json("data/idol_portal_events.json")["events"]
        now = datetime.datetime.fromisoformat(doc["generatedAt"])
        today = datetime.date.fromisoformat(doc["today"])
        docs = fl.build_all(planner, curated, auto, portal, today, now)
        self.assertEqual(json.loads(docs["data/idol_free_lives.json"])["counts"], doc["counts"])


if __name__ == "__main__":
    unittest.main()
