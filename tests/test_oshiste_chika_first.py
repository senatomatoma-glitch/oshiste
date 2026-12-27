"""지하 아이돌(cat == 'chika') 목록 상단 우선 + 날짜·빠른 시간 순 정렬 회귀 테스트
(2026-12-27 세나님 지시).

- 카드 DOM 순서(idol-stay.html) · data/idol_planner_events.json · data/idol_availability.json 이
  같은 순서여야 한다: chika 먼저 → 나머지, 각 그룹 안에서는 start 오름차순 → 시작 시각(t0) 빠른 순
  (시각이 없으면 '99:99') → id 순.
- 필터/건수 집계·종료 이벤트 제외 로직은 그대로 동작해야 한다.
"""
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

TODAY = datetime.date(2026, 12, 27)

ARTICLE_RE = re.compile(
    r'<article class="ticket[^"]*" data-id="([^"]+)" data-cat="([^"]*)"[^>]*?data-start="([^"]*)" data-end="([^"]*)" data-t0="([^"]*)"')


def _list_key(start, t0, eid):
    """목록 정렬 비교 키 — start 오름차순 → 시작 시각(t0, 없으면 '99:99') → id."""
    return (start, t0 or "99:99", eid)


def _is_group_ordered(items):
    """(start, t0, id) 오름차순인지."""
    return all(items[i - 1] <= items[i] for i in range(1, len(items)))


class ChikaFirstSortUnitTests(unittest.TestCase):
    def test_sort_key_puts_chika_first(self):
        self.assertEqual(idol.event_list_sort_key({"cat": "chika", "start": "2027-01-01", "id": "x"}),
                         (0, "2027-01-01", "99:99", "x"))
        self.assertEqual(idol.event_list_sort_key({"cat": "kpop", "start": "2026-12-27", "id": "k"}),
                         (1, "2026-12-27", "99:99", "k"))
        self.assertEqual(idol.event_list_sort_key({}), (1, "", "99:99", ""))
        # 시작 시각(t0 값이나 time/timeText 의 START 표기)이 있으면 시각이 정렬 키에 들어간다
        self.assertEqual(
            idol.event_list_sort_key({"cat": "chika", "start": "2026-12-27", "id": "a",
                                      "time": "OPEN 10:30 / START 11:00"}),
            (0, "2026-12-27", "11:00", "a"))

    def test_sort_events_for_list_orders_groups_and_sorts_within(self):
        evs = [
            {"id": "o1", "cat": "oshi", "start": "2026-12-27"},
            {"id": "c2", "cat": "chika", "start": "2027-01-05"},
            {"id": "k1", "cat": "kpop", "start": "2026-12-28"},
            {"id": "c1b", "cat": "chika", "start": "2026-12-27"},
            {"id": "c1", "cat": "chika", "start": "2026-12-27"},
            {"id": "j1", "cat": "jidol", "start": "2027-01-02"},
            {"id": "a1", "cat": "chika", "start": "2026-12-27"},
        ]
        out = idol.sort_events_for_list(evs)
        # chika 넷(같은 날은 id 순) → 나머지 셋(start 오름차순: 12/27 oshi → 12/28 kpop → 1/2 jidol)
        self.assertEqual([e["id"] for e in out], ["a1", "c1", "c1b", "c2", "o1", "k1", "j1"])
        # 원본 리스트는 건드리지 않는다
        self.assertEqual(evs[0]["id"], "o1")

    def test_drop_ended_then_sort(self):
        ended_chika = {"id": "old", "cat": "chika", "start": "2026-12-26", "end": "2026-12-26"}
        live_oshi = {"id": "o1", "cat": "oshi", "start": "2026-12-27", "end": "2026-12-27"}
        live_chika = {"id": "c1", "cat": "chika", "start": "2026-12-27", "end": "2026-12-27"}
        kept, dropped = idol.drop_ended_events([ended_chika, live_oshi, live_chika], TODAY)
        self.assertEqual(dropped, 1)
        self.assertEqual([e["id"] for e in kept], ["o1", "c1"])   # drop 은 순서를 바꾸지 않는다
        self.assertEqual([e["id"] for e in idol.sort_events_for_list(kept)], ["c1", "o1"])


class ChikaFirstDataFileTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        self.events = self.doc["events"]
        self.html = _full_page()
        self.arts = ARTICLE_RE.findall(self.html)

    def test_planner_events_chika_first_then_start_order(self):
        ev = self.events
        self.assertGreater(len(ev), 100)
        cats = [e.get("cat") for e in ev]
        n_chika = cats.count("chika")
        self.assertGreater(n_chika, 0)
        self.assertEqual(cats[:n_chika], ["chika"] * n_chika)
        self.assertNotIn("chika", cats[n_chika:])
        head = [_list_key(e["start"], e.get("t0"), e["id"]) for e in ev[:n_chika]]
        tail = [_list_key(e["start"], e.get("t0"), e["id"]) for e in ev[n_chika:]]
        self.assertTrue(_is_group_ordered(head))
        self.assertTrue(_is_group_ordered(tail))
        # 다른 카테고리(oShi·kpop·jidol)도 그 안에서는 start 오름차순
        self.assertEqual(tail[0][0], min(t[0] for t in tail))

    def test_availability_json_same_order_as_planner(self):
        av = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        self.assertEqual([e["id"] for e in av["events"]], [e["id"] for e in self.events])

    def test_html_card_dom_order_matches_planner(self):
        self.assertEqual(len(self.arts), len(self.events))
        self.assertEqual([a[0] for a in self.arts], [e["id"] for e in self.events])
        cats = [a[1] for a in self.arts]
        n_chika = cats.count("chika")
        self.assertEqual(cats[:n_chika], ["chika"] * n_chika)
        self.assertNotIn("chika", cats[n_chika:])
        self.assertTrue(_is_group_ordered([_list_key(a[2], a[4], a[0]) for a in self.arts[:n_chika]]))
        self.assertTrue(_is_group_ordered([_list_key(a[2], a[4], a[0]) for a in self.arts[n_chika:]]))
        # 최상단 카드들은 지하 아이돌
        self.assertEqual(self.arts[0][1], "chika")

    def test_ended_events_still_absent_and_filters_untouched(self):
        today = TODAY.isoformat()
        # 종료일(end)이 오늘보다 이전인 카드는 없다 — 오늘 진행 중인 다일 공연(start < today <= end)은 남는다.
        self.assertEqual([a for a in self.arts if a[3] < today], [])
        # 필터 UI·기능은 그대로 (카테고리 칩, 월 필터 스크립트, JS 카드 재정렬 없음)
        for needle in ('id="cat-filters"', 'id="month-tabs"', 'id="region-filters"',
                       'id="format-filters"', 'id="active-strip"'):
            self.assertIn(needle, self.html, needle)
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertNotIn("cards.sort(", tpl)   # 필터 JS 가 카드 순서를 다시 바꾸지 않는다


if __name__ == "__main__":
    unittest.main()
