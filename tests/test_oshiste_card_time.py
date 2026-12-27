"""접힌 카드 시간 칩 + 날짜·빠른 시간 순 정렬 회귀 테스트 (2026-12-27 세나님 지시).

- \"자세히를 펼치지 않고서도 시간은 표시해주고\": 시간 문구(timeKo/timeJa)에 시각(HH:MM)이 있으면
  카드의 접힌 기본 화면 날짜 옆에 시간 칩(.time-chip)이 보인다. 안내 문구('공식 스케줄 확인')만
  있는 카드·빈 시간 카드에는 칩이 없다.
- \"카드 순서도 날짜 그리고 빠른 시간 순서 대로\": chika 먼저 → start 오름차순 →
  시작 시각(t0, 없으면 '99:99') → id 순.
"""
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

JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
CLOCK = re.compile(r"(?<!\d)\d{1,2}:\d{2}(?!\d)")


def _has_clock(ev):
    return bool(CLOCK.search(ev.get("timeKo") or "") or CLOCK.search(ev.get("timeJa") or ""))


class TimeChipUnitTests(unittest.TestCase):
    def test_chip_shows_time_when_clock_present(self):
        html = idol.render_time_chip_html("START 10:15", "START 10:15")
        self.assertIn('class="time-chip"', html)
        self.assertIn('data-ko="START 10:15" data-ja="START 10:15"', html)
        self.assertIn(">START 10:15<", html)

    def test_chip_keeps_ko_ja_pair(self):
        html = idol.render_time_chip_html("개장 18:30 개연 19:00 (요테이)", "開場 18:30 開演 19:00 (予定)")
        self.assertIn('data-ko="개장 18:30 개연 19:00 (요테이)" data-ja="開場 18:30 開演 19:00 (予定)"', html)

    def test_chip_shows_open_and_start_range(self):
        html = idol.render_time_chip_html("OPEN 10:30 / START 11:00", "OPEN 10:30 / START 11:00")
        self.assertIn(">OPEN 10:30 / START 11:00<", html)
        self.assertIn("11:00–21:00", idol.render_time_chip_html("11:00–21:00", "11:00–21:00"))

    def test_no_chip_without_clock(self):
        for ko, ja in (("공식 스케줄 확인", "公式スケジュール確認"),
                       ("공식 안내 확인", "公式案内を確認"),
                       ("예약제 (12/31~1/4 휴무)", "予約制（12/31〜1/4休業）"),
                       ("", "")):
            self.assertEqual(idol.render_time_chip_html(ko, ja), "", (ko, ja))

    def test_start_clock(self):
        self.assertEqual(idol.event_start_clock({"time": "OPEN 10:30 / START 11:00"}), "11:00")
        self.assertEqual(idol.event_start_clock({"time": "START 10:15"}), "10:15")
        self.assertEqual(idol.event_start_clock({"time": "11:00–21:00"}), "11:00")
        self.assertEqual(idol.event_start_clock({"startTime": "18:00", "openTime": "17:30"}), "18:00")
        self.assertEqual(idol.event_start_clock({"openTime": "12:30", "time": "공식 스케줄 확인"}), "12:30")
        self.assertEqual(idol.event_start_clock({"t0": "09:40"}), "09:40")
        self.assertEqual(idol.event_start_clock({"time": "공식 스케줄 확인"}), "")
        self.assertEqual(idol.event_start_clock({}), "")

    def test_card_render_puts_time_chip_before_detail(self):
        ev = {"id": "x1", "cat": "chika", "catLabel": "지하아이돌", "region": "osaka", "regionLabel": "오사카",
              "artist": "테스트", "venue": "GRAFFY HALL", "start": "2026-12-27", "end": "2026-12-27",
              "dateLabel": "2026.12.27(일)", "time": "START 10:15", "ticketNote": "전석 자유", "nook": False}
        av = {"id": "x1", "stay": {"checkin": "2026-12-27", "checkout": "2026-12-28", "nights": 1},
              "status": "na", "nearbySearchUrl": "https://example.test"}
        card = idol.render_card(ev, av, idol.datetime.date(2026, 12, 27))
        main = card.split('<div class="ticket-stub">')[0]
        self.assertIn('<span class="time-chip" data-ko="START 10:15" data-ja="START 10:15">START 10:15</span>', main)
        self.assertIn('data-t0="10:15"', card)
        self.assertIn('<span class="cd-badge" hidden></span>', main)
        # 2026-12-27: 시간이 상단 칩·상세·하단 메모에 3번 반복되던 것을 정리 —
        # 시간 칩과 같은 시간이면 상세의 OPEN/START 줄과 하단 메모의 '시간:' 줄은 넣지 않는다.
        self.assertNotIn('data-ko="시간:"', card)
        self.assertNotIn("<strong>시간:</strong> START 10:15", card)
        self.assertNotIn('data-ko="OPEN/START" data-ja="OPEN/START">OPEN/START</span>', card)
        self.assertIn("연동 숙박:</strong>", card)

    def test_card_render_without_clock_has_no_chip(self):
        ev = {"id": "x2", "cat": "chika", "catLabel": "지하아이돌", "region": "osaka", "regionLabel": "오사카",
              "artist": "테스트", "venue": "GRAFFY HALL", "start": "2026-12-27", "end": "2026-12-27",
              "dateLabel": "2026.12.27(일)", "time": "공식 스케줄 확인", "ticketNote": "전석 자유", "nook": False}
        av = {"id": "x2", "stay": {"checkin": "2026-12-27", "checkout": "2026-12-28", "nights": 1},
              "status": "na", "nearbySearchUrl": "https://example.test"}
        card = idol.render_card(ev, av, idol.datetime.date(2026, 12, 27))
        self.assertNotIn('class="time-chip"', card)
        self.assertIn('data-t0=""', card)
        self.assertIn('<span class="cd-badge" hidden></span>', card)


class TimeFirstSortUnitTests(unittest.TestCase):
    def test_same_day_sorted_by_start_time_then_missing_last(self):
        evs = [
            {"id": "evening", "cat": "chika", "start": "2026-12-27", "time": "OPEN 17:30 / START 18:00"},
            {"id": "morning", "cat": "chika", "start": "2026-12-27", "time": "START 10:15"},
            {"id": "no-time", "cat": "chika", "start": "2026-12-27", "time": "공식 스케줄 확인"},
        ]
        out = idol.sort_events_for_list(evs)
        self.assertEqual([e["id"] for e in out], ["morning", "evening", "no-time"])

    def test_chika_stays_first_and_date_beats_time(self):
        evs = [
            {"id": "next-day", "cat": "chika", "start": "2026-12-28", "time": "START 09:00"},
            {"id": "other-cat", "cat": "kpop", "start": "2026-12-27", "time": "START 09:00"},
            {"id": "chika-late", "cat": "chika", "start": "2026-12-27", "time": "START 20:00"},
            {"id": "chika-no-time", "cat": "chika", "start": "2026-12-27"},
            {"id": "chika-early", "cat": "chika", "start": "2026-12-27", "time": "START 10:15"},
        ]
        out = idol.sort_events_for_list(evs)
        self.assertEqual([e["id"] for e in out],
                         ["chika-early", "chika-late", "chika-no-time", "next-day", "other-cat"])

    def test_tie_on_time_uses_id(self):
        evs = [
            {"id": "b", "cat": "chika", "start": "2026-12-27", "time": "START 11:00"},
            {"id": "a", "cat": "chika", "start": "2026-12-27", "time": "OPEN 10:30 / START 11:00"},
        ]
        self.assertEqual([e["id"] for e in idol.sort_events_for_list(evs)], ["a", "b"])

    def test_undated_clock_missing_uses_99_99(self):
        self.assertEqual(
            idol.event_list_sort_key({"cat": "chika", "start": "2026-12-27", "id": "z", "time": "공식 스케줄 확인"}),
            (0, "2026-12-27", "99:99", "z"))


class CardTimeRenderedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = _full_page()
        cls.doc = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        cls.events = cls.doc["events"]
        cls.cards = re.findall(r'<article class="ticket[\s\S]*?</article>', cls.html)

    def test_chip_count_matches_events_with_clock(self):
        with_clock = [e for e in self.events if _has_clock(e)]
        self.assertGreater(len(with_clock), 100)
        self.assertEqual(self.html.count('class="time-chip"'), len(with_clock))
        self.assertEqual(self.html.count('class="cd-badge"'), len(self.events))
        self.assertEqual(len(self.cards), len(self.events))

    def test_time_chip_sits_next_to_date_on_collapsed_card(self):
        date_item = re.compile(
            r'<div class="meta-item date-item">\s*<div class="meta-lbl">날짜 · 기간</div>\s*'
            r'<div class="meta-val mono">(.*?)</div>(.*?)<span class="cd-badge" hidden></span>', re.S)
        for block in self.cards[:60]:
            m = date_item.search(block)
            self.assertIsNotNone(m, block[:200])
            self.assertEqual('class="time-chip"' in block, 'class="time-chip"' in m.group(2), block[:200])
            if 'class="time-chip"' in block:
                # 접힌 기본 화면(.ticket-main) 안에 있어야 한다 — 상세(.ticket-stub) 밖
                self.assertIn('class="time-chip"', block.split('<div class="ticket-stub">')[0])

    def test_card_without_clock_has_no_time_chip(self):
        checked = 0
        for ev, block in zip(self.events, self.cards):
            self.assertEqual('class="time-chip"' in block, _has_clock(ev), ev["id"])
            if not _has_clock(ev):
                checked += 1
        self.assertGreater(checked, 20)

    def test_chip_matches_event_time_text(self):
        by_id = {}
        for block in self.cards:
            m = re.search(r'data-id="([^"]+)"', block)
            by_id[m.group(1)] = block
        sample = [e for e in self.events if _has_clock(e)][:80]
        for ev in sample:
            m = re.search(r'<span class="time-chip" data-ko="([^"]*)" data-ja="([^"]*)">([^<]*)</span>',
                          by_id[ev["id"]])
            self.assertIsNotNone(m, ev["id"])
            self.assertEqual(m.group(1), ev["timeKo"])
            self.assertEqual(m.group(2), ev["timeJa"])
            self.assertEqual(m.group(3), ev["timeKo"])

    def test_chip_ko_ja_purity(self):
        pairs = re.findall(r'<span class="time-chip" data-ko="([^"]*)" data-ja="([^"]*)">', self.html)
        self.assertEqual(len(pairs), self.html.count('class="time-chip"'))
        for ko, ja in pairs:
            self.assertIsNone(JA.search(ko), ko)
            self.assertIsNone(HANGUL.search(ja), ja)

    def test_cards_have_verified_t0_attribute(self):
        arts = re.findall(r'<article class="ticket[^"]*"[^>]*>', self.html)
        self.assertEqual(len(arts), len(self.events))
        for tag, ev in zip(arts, self.events):
            m = re.search(r'data-t0="([^"]*)"', tag)
            self.assertIsNotNone(m, ev["id"])
            self.assertEqual(m.group(1), ev.get("t0") or "", ev["id"])
            self.assertRegex(m.group(1), r"^(\d{2}:\d{2})?$")

    def test_template_has_time_chip_styles(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        for needle in (".time-chip {", ".cd-badge {", ".cd-badge[hidden]", ".meta-item.date-item",
                       "OSHISTE_CARD_TIME"):
            self.assertIn(needle, tpl)


if __name__ == "__main__":
    unittest.main()
