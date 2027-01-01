# -*- coding: utf-8 -*-
"""🌙 자정 넘김 연말 공연 — 실제 종료 시각(Asia/Tokyo)까지 유지되는지 검증한다.

2027-01-01 00:00 JST 버그 회귀 테스트:
  · 예전엔 종료 '날짜'(end)만 보고 12/31 공연을 자정과 함께 지웠다.
  · 이제는 실제 종료 시각(oshiste_event_end.effective_end_dt)으로 판정한다.
      - HEROINES COUNTDOWN 26/27 (12/31 18:00 ~ 27:30 = 1/1 03:30)
      - COUNTDOWN PARTY SOMO     (12/31 26:20 ~ 27:50 = 1/1 03:50)

시뮬레이션(시각 고정):
  00:30 · 02:30 · 03:20 JST → 둘 다 남는다
  04:00 JST → HEROINES(03:30 종료) 숨김, SOMO(03:50 종료)도 숨김
"""
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import oshiste_event_end as ev_end          # noqa: E402
import sync_idol_stay as idol                # noqa: E402

JST = ev_end.JST


def jst(y, m, d, hh=0, mm=0, ss=0):
    return datetime.datetime(y, m, d, hh, mm, ss, tzinfo=JST)


HEROINES = {
    "id": "portal-idol-ce2b554019",
    "artist": "HEROINES COUNTDOWN 26/27",
    "start": "2026-12-31", "end": "2026-12-31",
    "time": "OPEN 17:00 / START 18:00",
    "timeText": "OPEN 17:00 / START 18:00 / CLOSE 27:30",
    "openTime": "17:00", "startTime": "18:00", "endTime": "27:30",
}
SOMO = {
    "id": "portal-idol-f4560e74e9",
    "artist": "COUNTDOWN PARTY SOMO",
    "start": "2026-12-31", "end": "2026-12-31",
    "time": "OPEN 26:10 / START 26:20",
    "timeText": "OPEN 26:10 / START 26:20 / CLOSE 27:50",
    "openTime": "26:10", "startTime": "26:20", "endTime": "27:50",
}


class EffectiveEndTests(unittest.TestCase):
    def test_heroines_and_somo_effective_end(self):
        self.assertEqual(ev_end.effective_end_dt(HEROINES), jst(2027, 1, 1, 3, 30))
        self.assertEqual(ev_end.effective_end_dt(SOMO), jst(2027, 1, 1, 3, 50))

    def test_midnight_rollover_notations(self):
        # 'START 23:00 / CLOSE 00:30' → 다음 날 00:30 (자정 넘김)
        a = {"start": "2026-12-31", "end": "2026-12-31", "startTime": "23:00", "endTime": "00:30"}
        self.assertEqual(ev_end.effective_end_dt(a), jst(2027, 1, 1, 0, 30))
        # 'START 26:20 / CLOSE 03:30' → 다음 날 03:30
        b = {"start": "2026-12-31", "end": "2026-12-31", "startTime": "26:20", "endTime": "03:30"}
        self.assertEqual(ev_end.effective_end_dt(b), jst(2027, 1, 1, 3, 30))
        # 종료 시각 미정 + 심야 시작(22:00 이후) → 시작+3시간
        c = {"start": "2026-12-31", "end": "2026-12-31", "startTime": "23:30"}
        self.assertEqual(ev_end.effective_end_dt(c), jst(2027, 1, 1, 2, 30))
        # 종료 시각 미정 + 24시+ 표기 시작(27:15) → 시작+3시간
        d = {"start": "2026-12-31", "end": "2026-12-31", "startTime": "27:15"}
        self.assertEqual(ev_end.effective_end_dt(d), jst(2027, 1, 1, 6, 15))
        # 낮 공연 + 종료 시각 미정 → 시작+2시간(기존 규칙)
        e = {"start": "2026-12-31", "end": "2026-12-31", "startTime": "14:00"}
        self.assertEqual(ev_end.effective_end_dt(e), jst(2026, 12, 31, 16, 0))
        # 여러 날 공연 → 마지막 날 23:59:59
        f = {"start": "2026-12-30", "end": "2027-01-02", "startTime": "18:00"}
        self.assertEqual(ev_end.effective_end_dt(f), jst(2027, 1, 2, 23, 59, 59))
        # 시각 단서가 전혀 없는 당일 공연 → 종료일 23:59:59 (기존 end < today 규칙과 같다)
        g = {"start": "2026-12-31", "end": "2026-12-31"}
        self.assertEqual(ev_end.effective_end_dt(g), jst(2026, 12, 31, 23, 59, 59))

    def test_card_countdown_at_fixed_times(self):
        """00:30 · 02:30 · 03:20 JST 에는 둘 다 남고, 04:00 에는 둘 다 끝난다."""
        cases = [(jst(2027, 1, 1, 0, 30), True, True),
                 (jst(2027, 1, 1, 2, 30), True, True),
                 (jst(2027, 1, 1, 3, 20), True, True),
                 (jst(2027, 1, 1, 3, 30) + datetime.timedelta(minutes=1), False, True),
                 (jst(2027, 1, 1, 4, 0), False, False)]
        for now, heroines_alive, somo_alive in cases:
            self.assertEqual(not ev_end.ended_by_now(HEROINES, now), heroines_alive, now)
            self.assertEqual(not ev_end.ended_by_now(SOMO, now), somo_alive, now)

    def test_drop_ended_events_keeps_overnight_shows(self):
        events = [dict(HEROINES), dict(SOMO),
                  {"id": "day-show", "start": "2026-12-30", "end": "2026-12-30", "startTime": "14:00"}]
        kept, dropped = idol.drop_ended_events(events, datetime.date(2026, 12, 31),
                                               now=jst(2026, 12, 31, 14, 0))
        self.assertEqual([e["id"] for e in kept], [HEROINES["id"], SOMO["id"]])
        self.assertEqual(dropped, 1)
        # 1/1 00:30 에도 둘 다 남는다(종료일 기준 드롭 — 실제 시각 기준의 서버 빌드 보조 방어)
        kept2, _ = idol.drop_ended_events(events, datetime.date(2027, 1, 1), now=jst(2027, 1, 1, 0, 30))
        self.assertEqual([e["id"] for e in kept2], [HEROINES["id"], SOMO["id"]])
        # 1/1 04:00 에는 둘 다 빠진다
        kept3, dropped3 = idol.drop_ended_events(events, datetime.date(2027, 1, 1), now=jst(2027, 1, 1, 4, 0))
        self.assertEqual(kept3, [])
        self.assertEqual(dropped3, 3)


class GeneratedPageTests(unittest.TestCase):
    def _index(self):
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="idol-card-index">([\s\S]*?)</script>', page)
        self.assertTrue(m, "idol-card-index")
        return json.loads(m.group(1).replace("<\\/", "</"))

    def test_card_index_has_effective_end_column(self):
        idx = self._index()
        self.assertEqual(len(idx["rows"][0]), 14)
        # 2027-01-01 09:46 싱크: 12/31→1/1 HEROINES(portal-idol-ce2b554019)는 03:30 종료 뒤 드롭, SOMO(f4560e74e9)는 1/1 26:20~27:50 → 1/2 03:50 회차.
        self.assertFalse(any(r[0] == HEROINES["id"] for r in idx["rows"]))
        row2 = next(r for r in idx["rows"] if r[0] == SOMO["id"])
        self.assertEqual(row2[13], "2027-01-02T03:50+09:00")

    def test_planner_records_carry_end_at(self):
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        by_id = {e["id"]: e for e in planner["events"]}
        self.assertNotIn(HEROINES["id"], by_id)   # 12/31→1/1 03:30 종료 → 1/1 오전 싱크에서 드롭
        self.assertEqual(by_id[SOMO["id"]]["endAt"], "2027-01-02T03:50+09:00")

    def test_card_html_has_end_at_and_night_chip(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import _oshiste_page  # noqa: E402 - 테스트 전용 헬퍼
        page = _oshiste_page.full_idol_stay_html()
        block = re.search(r'<article[^>]*data-id="%s"[\s\S]*?</article>' % SOMO["id"], page)
        self.assertTrue(block, "SOMO 카드")
        self.assertIn('data-end-at="2027-01-02T03:50+09:00"', block.group(0))
        self.assertIn('class="night-chip"', block.group(0))
        self.assertIn("🌙 1/2 03:50 종료", block.group(0))


if __name__ == "__main__":
    unittest.main()
