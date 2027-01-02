"""2026-12-27 오시스테 QA 배치 A 회귀 테스트.

- P0-1 제휴 스트립: target/_blank · rel · JA /ja/ 링크(상세는 test_idol_stay.py)
- P0-2 甘追いちご 독음·𝕏 인라인 SVG(상세는 test_oshiste_rookies.py)
- P0-3 ads.html 기준일·보이는 건수(상세는 test_idol_team_cards.py)
- 1/7 アイドル好きで何がわるい · 12/29 IDOORLOVES 보강, T-373 시간 역전 3건·중복 1건
- #107877 '자동 수집' 문구 폐지 → 출처 표기(출처: X / 出典：X · {회장} 공식 스케줄)
- T-375 카드 청크 ?v= 캐시 버스터 · JA aria-label/alt 쌍
"""
import glob
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
try:
    from _oshiste_page import full_idol_stay_html as _full_page
except ImportError:
    from tests._oshiste_page import full_idol_stay_html as _full_page


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class CollectorTourWordingTests(unittest.TestCase):
    """#107877 — 옛 '자동 수집' 문구를 출처 표기로 전면 정리."""

    def test_normalize_collector_tours_portal_and_livehouse(self):
        evs = [
            {"id": "p1", "tour": "전국 아이돌 일정 포털 자동 수집 (アイドル現場)",
             "search": "artist venue osaka 2026-12-27 지하아이돌 자동수집 lineup"},
            {"id": "p2", "tour": "전국 아이돌 일정 포털 자동 수집 (LivePocket)"},
            {"id": "p3", "tour": "전국 아이돌 일정 포털 자동 수집 (TicketDive)"},
            {"id": "p4", "tour": "전국 아이돌 일정 포털 자동 수집 (イベンターノート)"},
            {"id": "p5", "tour": "전국 아이돌 일정 포털 자동 수집 (TIGET)"},
            {"id": "p6", "tour": "전국 아이돌 일정 포털 자동 수집 (アイドルライブポータル)"},
            {"id": "l1", "tour": "梅田BANGBOO 공식 스케줄 자동 수집"},
            {"id": "l2", "tour": "시부야 DESEO 공식 스케줄 자동 수집",
             "tourJa": "SHIBUYA DESEO 公式スケジュール自動収集"},
            # 이미 요금·메모가 붙은 tour(EVENT_FIELD_PATCHES 결과)는 건드리지 않는다
            {"id": "air", "tour": "신춘 SP · 우선 ¥5,000 / 일반 ¥2,500 (+1D)",
             "tourJa": "新春SP · 優先 ¥5,000 / 一般 ¥2,500（+1D）"},
        ]
        n = idol.normalize_collector_tours(evs)
        self.assertEqual(n, 8)
        by = {e["id"]: e for e in evs}
        self.assertEqual(by["p1"]["tour"], "출처: 아이돌 현장")
        self.assertEqual(by["p1"]["tourJa"], "出典：アイドル現場")
        self.assertNotIn("자동수집", by["p1"]["search"])
        self.assertTrue(by["p1"]["search"].endswith("lineup"))
        self.assertEqual(by["p2"]["tour"], "출처: LivePocket")
        self.assertEqual(by["p2"]["tourJa"], "出典：LivePocket")
        self.assertEqual(by["p3"]["tour"], "출처: TicketDive")
        self.assertEqual(by["p4"]["tour"], "출처: 이벤터노트")
        self.assertEqual(by["p4"]["tourJa"], "出典：イベンターノート")
        self.assertEqual(by["p5"]["tour"], "출처: TIGET")
        self.assertEqual(by["p6"]["tour"], "출처: 아이돌 라이브 포털")
        self.assertEqual(by["p6"]["tourJa"], "出典：アイドルライブポータル")
        self.assertEqual(by["l1"]["tour"], "梅田BANGBOO 공식 스케줄")
        self.assertNotIn("tourJa", by["l1"])
        self.assertEqual(by["l2"]["tour"], "시부야 DESEO 공식 스케줄")
        self.assertEqual(by["l2"]["tourJa"], "SHIBUYA DESEO 公式スケジュール")
        # 요금·메모가 붙은 tour 는 그대로
        self.assertEqual(by["air"]["tour"], "신춘 SP · 우선 ¥5,000 / 일반 ¥2,500 (+1D)")
        self.assertEqual(by["air"]["tourJa"], "新春SP · 優先 ¥5,000 / 一般 ¥2,500（+1D）")
        # 같은 값을 다시 적용해도 바뀌지 않는다
        self.assertEqual(idol.normalize_collector_tours(evs), 0)

    def test_outputs_have_zero_auto_collect_phrases(self):
        banned = ("자동 수집", "자동수집", "自動収集")
        targets = ["idol-stay.html", "data/idol_planner_events.json"]
        targets += sorted(str(Path(f).relative_to(ROOT))
                          for f in glob.glob(str(ROOT / "data" / "idol_stay_events_chunk_*.json")))
        self.assertGreater(len(targets), 20)
        for rel in targets:
            text = read(rel)
            for bad in banned:
                self.assertEqual(text.count(bad), 0, (rel, bad))

    def test_checked_in_planner_events_use_source_wording(self):
        doc = json.loads(read("data/idol_planner_events.json"))
        src = sum(1 for e in doc["events"] if str(e.get("tourKo") or "").startswith("출처: ")
                  and str(e.get("tourJa") or "").startswith("出典："))
        self.assertGreater(src, 2000)
        self.assertTrue(any(str(e.get("tourKo") or "").endswith(" 공식 스케줄") for e in doc["events"]))
        # KO 출처명에 기계 음차(아이돌라이브포타루 등)가 남지 않는다
        all_ko = " ".join(str(e.get("tourKo") or "") for e in doc["events"])
        for bad in ("아이돌라이브포타루", "이벤타노토", "아이돌현장"):
            self.assertNotIn(bad, all_ko)


class EventPatchTests(unittest.TestCase):
    """세나님 추가 요청 1/7 アイドル好き · 12/29 IDOORLOVES + T-373 시간 역전/중복."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(read("data/idol_planner_events.json"))
        cls.by = {e["id"]: e for e in cls.doc["events"]}

    def test_jan7_idol_suki_ga_warui(self):
        e = self.by["portal-idol-d9c5512c05"]
        self.assertEqual(e["venueJa"], "アメリカ村 FANJ twice & NUMBER GATE")
        self.assertEqual(e["venueKo"], "아메리카무라 FANJ twice & NUMBER GATE")
        self.assertEqual(e["timeKo"], "OPEN 18:00 / START 18:20")
        self.assertEqual(e["tourKo"], "")
        self.assertEqual(e["tourJa"], "")
        self.assertEqual(e["priceJpy"], 2000)
        page = _full_page()
        self.assertIn('data-ko="우선 ¥2,000 (+1D) / 일반 ¥0 (+2D)" data-ja="優先 ¥2,000（+1D） / 一般 ¥0（+2D）"', page)
        self.assertIn('data-ko="아메리카무라 FANJ twice &amp; NUMBER GATE"', page)

    def test_dec29_idoorloves(self):
        # 2026-12-29 공연은 12-30 자정 롤오버로 공개 일정(idol_planner_events.json)에서 빠졌다 —
        # 패치(EVENT_FIELD_PATCHES · 공식 LivePocket https://livepocket.jp/e/261229id 확인값)는 합성 이벤트로 날짜와 무관하게 검증하고,
        # 공개 일정에 남아 있으면 실제 값도 함께 확인한다.
        ev = {"id": "portal-idol-34f213e799", "start": "2026-12-29", "time": "START 14:50", "timeJa": "START 14:50",
              "openTime": "14:50", "startTime": "14:50", "timeText": "START 14:50", "price": "", "price_ja": "",
              "tour": "출처: 아이돌 현장", "tourJa": "出典：アイドル現場", "walkIn": "unknown",
              "venueJa": "心斎橋Music Club JANUS"}
        self.assertEqual(idol.apply_event_patches([ev]), 1)
        self.assertEqual(ev["openTime"], "14:30")
        self.assertEqual(ev["startTime"], "14:50")
        self.assertEqual(ev["time"], "OPEN 14:30 / START 14:50")
        self.assertEqual(ev["price"], "일반 예매 ¥390 / 일반 당일 ¥2,000 (+1D ¥700)")
        self.assertEqual(ev["price_ja"], "一般前売 ¥390 / 一般当日 ¥2,000（+1D ¥700）")
        self.assertEqual(ev["tourJa"], "一般前売 ¥390 / 一般当日 ¥2,000（+1D ¥700）")
        self.assertEqual(ev["walkIn"], "ok")
        self.assertEqual(ev["walkInNoteJa"], "当日券 ¥2,000")
        self.assertEqual(ev["walkInNoteKo"], "당일권 ¥2,000")
        live = self.by.get("portal-idol-34f213e799")
        if live is not None:
            self.assertEqual(live["start"], "2026-12-29")
            self.assertEqual(live["timeKo"], "OPEN 14:30 / START 14:50")
            self.assertEqual(live["timeJa"], "OPEN 14:30 / START 14:50")
            self.assertEqual(live["t0"], "14:50")
            self.assertEqual(live["priceJpy"], 390)
            self.assertEqual(live["tourJa"], "一般前売 ¥390 / 一般当日 ¥2,000（+1D ¥700）")
            self.assertEqual(live["tourKo"], "일반 예매 ¥390 / 일반 당일 ¥2,000 (+1D ¥700)")
            self.assertEqual(live["walkIn"], "ok")
            self.assertEqual(live["walkInNoteJa"], "当日券 ¥2,000")
            self.assertEqual(live["walkInNoteKo"], "당일권 ¥2,000")
            self.assertEqual(live["venueJa"], "心斎橋Music Club JANUS")

    def test_t373_time_fixes(self):
        # 날짜가 지난 공연(12/27 ワチャチャライブ 등)은 자정 롤오버로 공개 일정에서 빠질 수 있다 —
        # 패치는 합성 이벤트로 날짜와 무관하게 검증하고, 공개 일정에 남아 있으면 실제 값도 함께 확인한다.
        time_fixes = {
            "portal-even-34890f3c3b": ("11:30", "11:50", "OPEN 11:30 / START 11:50", "11:50"),
            "portal-idol-3b86674928": ("10:55", "11:15", "OPEN 10:55 / START 11:15", "11:15"),
            "portal-tick-b2c15c51be": ("12:15", "12:45", "OPEN 12:15 / START 12:45", "12:45"),
        }
        for eid, (open_time, start_time, time_ko, t0) in time_fixes.items():
            ev = {"id": eid, "time": "00:00", "timeJa": "00:00", "openTime": "00:00", "startTime": "00:00",
                  "timeText": "00:00", "timeKo": "00:00", "t0": "00:00"}
            self.assertEqual(idol.apply_event_patches([ev]), 1, eid)
            self.assertEqual(ev["openTime"], open_time, eid)
            self.assertEqual(ev["startTime"], start_time, eid)
            live = self.by.get(eid)
            if live is not None:
                self.assertEqual(live["timeKo"], time_ko, eid)
                self.assertEqual(live["t0"], t0, eid)
        waccha = self.by.get("portal-tick-b2c15c51be")
        if waccha is not None:
            self.assertEqual(waccha["venueJa"], "秋葉原Galaxy")
        self.assertNotIn("portal-idol-83d5cea311", self.by)
        self.assertIn("portal-idol-83d5cea311", idol.DUPLICATE_EVENT_DROP_IDS)

    def test_patch_helper_reapplies_on_auto_event(self):
        ev = {"id": "portal-idol-34f213e799", "time": "START 14:50", "price": "",
              "tour": "출처: 아이돌 현장", "walkIn": "unknown"}
        self.assertEqual(idol.apply_event_patches([ev]), 1)
        self.assertEqual(ev["openTime"], "14:30")
        self.assertEqual(ev["startTime"], "14:50")
        self.assertEqual(ev["price"], "일반 예매 ¥390 / 일반 당일 ¥2,000 (+1D ¥700)")
        self.assertEqual(ev["tour"], "일반 예매 ¥390 / 일반 당일 ¥2,000 (+1D ¥700)")
        self.assertEqual(ev["walkIn"], "ok")


class AriaAndChunkCacheTests(unittest.TestCase):
    """T-372 JA aria-label/alt 누수 + T-375 청크 ?v= 캐시 버스터."""

    def test_every_korean_aria_label_has_ja_pair(self):
        tpl = read("config/idol_stay_template.html")
        page = read("idol-stay.html")
        tag_re = re.compile(r'<[a-zA-Z][^>]*\baria-label="[^"]*[\uac00-\ud7a3][^"]*"[^>]*>')
        for name, text in (("template", tpl), ("idol-stay.html", page)):
            tags = tag_re.findall(text)
            self.assertGreater(len(tags), 20 if name == "template" else 60, name)
            missing = [t for t in tags if "data-aria-ja=" not in t]
            self.assertEqual(missing, [], name)
        self.assertEqual(page.count('data-aria-ja="お気に入りに追加"'), 40)
        self.assertIn('aria-label="언어 전환" data-aria-ko="언어 전환" data-aria-ja="言語切替"', page)

    def test_template_has_aria_and_alt_swap_in_applylang(self):
        tpl = read("config/idol_stay_template.html")
        page = read("idol-stay.html")
        for name, text in (("template", tpl), ("idol-stay.html", page)):
            self.assertIn('document.querySelectorAll("[data-aria-ko][data-aria-ja]")', text, name)
            self.assertIn('el.setAttribute("aria-label", v)', text, name)
            self.assertIn('document.querySelectorAll("img[data-alt-ko][data-alt-ja]")', text, name)
            self.assertIn('data-alt-ko="오시스테" data-alt-ja="推しステ"', text, name)

    def test_chunk_index_has_cache_buster_ver(self):
        page = read("idol-stay.html")
        tpl = read("config/idol_stay_template.html")
        m = re.search(r'"chunkPrefix":"data/idol_stay_events_chunk_","ver":"(\d{12})","total":', page)
        self.assertIsNotNone(m)
        for name, text in (("template", tpl), ("idol-stay.html", page)):
            self.assertIn('CARD_META.chunkPrefix + num + ".json" + (CARD_META.ver ? "?v=" + encodeURIComponent(CARD_META.ver) : "")',
                          text, name)
            self.assertIn('fetch(chunkUrl(ci), { cache: "no-cache" })', text, name)

    def test_data_json_fetches_use_no_cache_or_nostore(self):
        for rel, url in (("assets/team-card.js", "DATA_URL"), ("assets/team-card.js", "VIDEOS_URL"),
                         ("assets/team-card.js", "CHEKI_URL"), ("assets/team-card.js", "SOCIAL_URL")):
            self.assertIn("fetch(%s, { cache: \"no-cache\" })" % url, read(rel), (rel, url))
        # 2027-01-02 P0-2 — oshi_boards.json 도 no-store(매번 전체 다운로드) → no-cache(ETag 재검증) 통일
        self.assertIn('fetch(BOARDS_URL, { cache: "no-cache" })', read("assets/team-card.js"))
        self.assertIn('fetch(DATA_URL, { cache: "no-store" })', read("assets/oshi-board.js"))
        self.assertIn('fetch(DATA_URL, { cache: "no-cache" })', read("assets/venues.js"))


if __name__ == "__main__":
    unittest.main()
