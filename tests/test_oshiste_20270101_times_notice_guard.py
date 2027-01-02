# -*- coding: utf-8 -*-
"""오시스테 — 2027-01-01 신뢰도 수리: 오늘 공연 시간 빈 8건 보강·휴업공지 제거·재발방지 가드 회귀 테스트.

세나님 지시(2027-01-01): 오늘(1/1) `LuvHz新年会` 시간 미확정 카드를 보고
  "이런건 서비스 자체 신뢰도야" · "저런건 빠지면 안되는거야" · "재발방지 해줘".

1) 휴업·휴관 안내문 영구 필터:
   · SHIBUYA DESEO 「1月1日～3日までは休業とさせていただき、4日から通常通り営業いたします。」가
     월간 스케줄 파서(parse_deseo_month)·build_auto_events·drop_notice_events 어디에서도 공연으로 남지 않는다.
   · 실제 공연 제목('…開催決定のお知らせ！'·'営業'가 들어간 제목 등)은 오탐으로 빼지 않는다.
   · 공개 데이터(idol_events_auto.json·idol_portal_events.json·idol_planner_events.json·idol-stay.html)에
     휴업 공지 0건 · SHIBUYA DESEO '休業' 0건.
2) 오늘(2027-01-01) 빈 시간 8건의 공식 원문 확인 결과:
   · LuvHz新年会 → 공식 판매 페이지(PAY ID 171873327) 16:00~19:00頃 → START 16:00 / CLOSE 19:00.
   · 特撮がるず…東京ドイツ村 → 공식 타임테이블 11:50 入場開始 / 12:00~12:30 フリーライブ → OPEN 11:50 / START 12:00 / CLOSE 14:30.
   · 松山あおい「あけおね2027」 → 공식 TIGET 547715 OPEN 23:30 / START 23:55 / CLOSE 04:15 (idolgenba 중복 행은 제거).
   · 愛野可奈…オフ会 → TIGET 550725 OPEN 01:50 / START 01:50 (새벽 공연 — 종료 시각 기준으로 이미 빠짐).
   · 村山彩希·夢喰NEON·鳴ル神 心斎橋BIGCAT 3건 → idol-live.net 날짜 오기. 공식 BIGCAT 스케줄에 1/1 공연 없음
     (실제 1/6 · 1/7 · 1/25) → 1/1 행 제거. 1/7 夢喰NEON 은 공식 LivePocket 행이 이미 정본.
     (1/6 村山彩希 · 1/25 鳴ル神 은 팀 프로필·커버리지 등록과 함께 별도로 다시 올리는 후속 작업)
3) 재발 방지 가드(scripts/export_missing_times_near.py):
   · D-0~D-3 공연 중 t0·t1 이 둘 다 빈 공연과 휴업·휴관 안내문 패턴을 자동 탐지해
     data/targets/missing_times_near.json 으로 내보낸다(한국 자동 수집 region=korea 는 별도 카운트).
"""
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import export_missing_times_near as guard   # noqa: E402
import oshiste_event_patches as patches     # noqa: E402
import sync_idol_stay as idol               # noqa: E402

DESEO_NOTICE = "1月1日～3日までは休業とさせていただき、4日から通常通り営業いたします。"
DESEO_NOTICE_IDS = ("auto-deseo-80359af440", "auto-deseo-453f1af69c", "auto-deseo-7fcd2213d2")
BIGCAT_MISDATE_IDS = ("portal-idol-27ad3ec292", "portal-idol-b31665e0e1", "portal-idol-e2585e615b")
MORIYAMA_DUP_ID = "portal-idol-e0e68e83a5"
DROPPED_IDS = DESEO_NOTICE_IDS + BIGCAT_MISDATE_IDS + (MORIYAMA_DUP_ID,)


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def load(rel):
    return json.loads(read(rel))


DESEO_MONTH = (
    '<h2>2027.1 Live Schedule</h2>'
    '<article class="schedule-box"><h3>1/1(FRI)</h3><section class="schedule-inner">'
    '<section class="sched-width-100"><h4><span class="title">' + DESEO_NOTICE + '</span></h4>'
    '<p></p><p class="schedule-detail">4日から通常通り営業いたします。</p>'
    '</section></section></article>'
    '<article class="schedule-box"><h3>1/2(SAT)</h3><section class="schedule-inner">'
    '<section class="sched-width-100"><h4><span class="title">NEW YEAR IDOL FES</span></h4>'
    '<p>チームA/チームB</p><p class="schedule-detail">Open/Start:11:30/12:00<br />\n'
    'Ticket:adv 3,000YEN/door 3,500YEN<br />\n'
    '<a href="https://t-dv.com/nyf" target="_blank">https://t-dv.com/nyf</a></p>'
    '</section></section></article>'
)


class NoticeFilterTests(unittest.TestCase):
    """휴업·휴관 안내문은 공연이 아니다 — 오탐 없이 거른다."""

    def test_notice_titles_are_detected(self):
        for title in (
            DESEO_NOTICE,
            "年末年始休業のお知らせ",
            "1月1日は休館日です",
            "臨時休業いたします",
            "メンテナンスのため休業",
            "ホールレンタル",
            "貸切のみ",
        ):
            self.assertTrue(idol.is_notice_event_title(title), title)

    def test_real_event_titles_are_not_flagged(self):
        for title in (
            "リリースイベント開催決定のお知らせ！",
            "【Dragon Pony】Single 「Calling back」発売記念 リリースイベント開催決定のお知らせ！",
            "超！Lovely 新春 CIRCUIT SP",
            "新春！営業スマイルライブ",      # '営業' 낱말만으로는 거르지 않는다
            "休み明けワンマン",                # '休み' 낱말만으로는 거르지 않는다
            "アイドル甲子園 in 神田スクエアホール",
            "村山彩希 5th Fan Meeting",
        ):
            self.assertFalse(idol.is_notice_event_title(title), title)

    def test_parse_deseo_month_skips_holiday_notice_keeps_real_event(self):
        got = idol.parse_deseo_month(DESEO_MONTH, 2027, 1, "deseo", "http://www.deseo.co.jp/schedule/2027-01")
        titles = [g["title"] for g in got]
        self.assertEqual(titles, ["NEW YEAR IDOL FES"])
        self.assertEqual(got[0]["date"], "2027-01-02")
        self.assertEqual(got[0]["detail"]["startTime"], "12:00")

    def test_drop_notice_events_removes_only_notice_rows(self):
        rows = [
            {"id": "a", "artist": DESEO_NOTICE},
            {"id": "b", "artist": "リリースイベント開催決定のお知らせ！"},
            {"id": "c", "artistJa": "年末年始休業のお知らせ"},
            {"id": "d", "artist": "超！Lovely 新春 CIRCUIT SP"},
        ]
        kept, dropped = idol.drop_notice_events(rows)
        self.assertEqual([k["id"] for k in kept], ["b", "d"])
        self.assertEqual(dropped, 2)

    def test_build_auto_events_drops_notice_entry(self):
        today = datetime.date(2027, 1, 1)
        now = datetime.datetime(2027, 1, 1, 15, 0, tzinfo=idol.JST)
        entries = [
            {"site": "deseo", "date": "2027-01-01", "title": DESEO_NOTICE,
             "detailUrl": "http://www.deseo.co.jp/schedule/2027-01", "detailId": "deadbeef01", "detail": {}},
            {"site": "deseo", "date": "2027-01-02", "title": "NEW YEAR IDOL FES",
             "detailUrl": "http://www.deseo.co.jp/schedule/2027-01", "detailId": "deadbeef02",
             "detail": {"lineup": [], "openTime": "11:30", "startTime": "12:00", "timeText": "", "price": "",
                        "ticketLinks": [], "goodsPrices": []}},
        ]
        events, stats = idol.build_auto_events(entries, [], today, now)
        self.assertEqual([e["artist"] for e in events], ["NEW YEAR IDOL FES"])
        self.assertEqual(stats.get("dropped_notice"), 1)


class TodayOfficialTimesTests(unittest.TestCase):
    """2027-01-01 빈 시간 공연 — 공식 원문 확인값이 패치·공개 데이터에 반영된다."""

    def test_patches_have_official_times(self):
        expected = {
            "portal-idol-597b372c6f": ("16:00", "19:00"),   # LuvHz新年会 (PAY ID 171873327)
            "portal-idol-f759285da6": ("12:00", "14:30"),   # 特撮がるず @東京ドイツ村 (공식 타임테이블)
            "portal-tige-636d4f9d4d": ("23:55", "04:15"),   # 松山あおい あけおね2027 (TIGET 547715)
            "portal-tige-6dcfefa619": ("01:50", ""),        # 愛野可奈カウントダウンライブ後オフ会 (TIGET 550725)
        }
        for eid, (start_t, end_t) in expected.items():
            patch = patches.EVENT_FIELD_PATCHES.get(eid)
            self.assertIsNotNone(patch, eid)
            self.assertEqual(patch.get("startTime"), start_t, eid)
            self.assertEqual(patch.get("endTime") or "", end_t, eid)
            self.assertTrue(patch.get("time"), eid)
            self.assertTrue(patch.get("timeText"), eid)

    def test_apply_event_patches_fills_blank_times(self):
        rows = [{"id": eid, "time": "공식 스케줄 확인", "openTime": "", "startTime": "", "timeText": ""}
                for eid in ("portal-idol-597b372c6f", "portal-idol-f759285da6",
                            "portal-tige-636d4f9d4d", "portal-tige-6dcfefa619")]
        changed = patches.apply_event_patches(rows)
        self.assertEqual(changed, 4)
        by_id = {r["id"]: r for r in rows}
        self.assertEqual(by_id["portal-idol-597b372c6f"]["startTime"], "16:00")
        self.assertEqual(by_id["portal-idol-597b372c6f"]["endTime"], "19:00")
        self.assertEqual(by_id["portal-idol-f759285da6"]["openTime"], "11:50")
        self.assertEqual(by_id["portal-idol-f759285da6"]["startTime"], "12:00")
        self.assertEqual(by_id["portal-tige-636d4f9d4d"]["openTime"], "23:30")
        self.assertEqual(by_id["portal-tige-636d4f9d4d"]["startTime"], "23:55")
        self.assertEqual(by_id["portal-tige-636d4f9d4d"]["endTime"], "04:15")
        self.assertEqual(by_id["portal-tige-6dcfefa619"]["openTime"], "01:50")
        self.assertEqual(by_id["portal-tige-6dcfefa619"]["startTime"], "01:50")

    def test_auto_snapshot_and_public_data_have_zero_deseo_notice(self):
        auto = load("data/idol_events_auto.json")["events"]
        portal = load("data/idol_portal_events.json")["events"]
        curated = load("data/idol_events.json")["events"]
        planner = load("data/idol_planner_events.json")["events"]
        for name, evs in (("auto", auto), ("portal", portal), ("curated", curated), ("planner", planner)):
            self.assertEqual([e.get("id") for e in evs if idol.is_notice_event(e)], [], name)
            self.assertFalse(any("休業とさせていただき" in json.dumps(e, ensure_ascii=False) for e in evs), name)
        self.assertFalse(any("休業" in (e.get("artist") or "") and "DESEO" in (e.get("venueJa") or e.get("venue") or "")
                             for e in auto), "SHIBUYA DESEO 휴업 공지가 스냅샷에 남아 있다")
        page = read("idol-stay.html")
        self.assertNotIn("休業とさせていただき", page)
        self.assertEqual(page.count("SHIBUYA DESEO 休業"), 0)

    def test_wrong_rows_are_dropped_and_fixed_data_present(self):
        planner_doc = load("data/idol_planner_events.json")
        planner = {e["id"]: e for e in planner_doc["events"]}
        for eid in DESEO_NOTICE_IDS + BIGCAT_MISDATE_IDS + (MORIYAMA_DUP_ID,):
            self.assertNotIn(eid, planner, eid)
        for eid in BIGCAT_MISDATE_IDS + (MORIYAMA_DUP_ID,):
            self.assertIn(eid, idol.DUPLICATE_EVENT_DROP_SET, eid)
        # 오늘(1/1) 확인된 공식 시간이 공개 색인에 실제로 박혀 있다.
        #   공개 색인(planner)은 **만든 시점(generatedAt)** 에 실제 종료 시각(endAt)이 지난 공연을 뺀 스냅샷이다.
        #   벽시계 now 로 비교하면 스냅샷이 오래된 동안(예: 2027-01-02 06:46 CI #53204118761 — 04:15 종료 뒤
        #   02:59 생성 스냅샷) 테스트가 실패해 동기화 자체가 막힌다. 그래서 스냅샷 시각 기준으로 확인하고,
        #   종료 판정(endAt) 규칙 자체는 시간을 고정해 따로 검증한다.
        gen = datetime.datetime.fromisoformat(planner_doc["generatedAt"])
        self.assertEqual(gen.utcoffset(), datetime.timedelta(hours=9))
        luv_end = datetime.datetime(2027, 1, 1, 19, 0, tzinfo=idol.JST)
        luv = planner.get("portal-idol-597b372c6f")
        if gen < luv_end:
            self.assertIsNotNone(luv)
            self.assertEqual(luv["start"], "2027-01-01")
            self.assertEqual(luv["t0"], "16:00")
            self.assertEqual(luv["t1"], "19:00")
        else:
            self.assertIsNone(luv, "종료(1/1 19:00 JST) 전에 만든 스냅샷에만 남는다")
        # 特撮がるず(東京ドイツ村 · 12:00~14:30)는 공식 타임테이블이 패치로 들어갔고, 이미 종료돼 공개 목록엔 없다.
        self.assertEqual(patches.EVENT_FIELD_PATCHES["portal-idol-f759285da6"]["startTime"], "12:00")
        self.assertNotIn("portal-idol-f759285da6", planner)
        mori_end = datetime.datetime(2027, 1, 2, 4, 15, tzinfo=idol.JST)
        mori = planner.get("portal-tige-636d4f9d4d")
        if gen < mori_end:
            self.assertIsNotNone(mori)
            self.assertEqual(mori["t0"], "23:55")
            self.assertEqual(mori["t1"], "04:15")
            self.assertEqual(mori["endAt"], "2027-01-02T04:15+09:00")
        else:
            self.assertIsNone(mori, "종료(1/2 04:15 JST) 뒤에 만든 스냅샷에는 빠진다")
        # 종료 판정은 시간 고정 — 松山あおい あけおね2027(endAt 1/2 04:15 JST)을 공개 빌드가 언제 빼는지.
        mori_rec = mori or {"id": "portal-tige-636d4f9d4d", "start": "2027-01-01", "end": "2027-01-01",
                            "artistKo": "松山あおい あけおね2027", "t0": "23:55", "t1": "04:15", "t1Verified": True}
        self.assertEqual(idol.oshiste_event_end.effective_end_iso(mori_rec), "2027-01-02T04:15+09:00")
        kept, dropped = idol.drop_ended_events([mori_rec], datetime.date(2027, 1, 2), now=mori_end - datetime.timedelta(minutes=1))
        self.assertEqual((len(kept), dropped), (1, 0))
        kept, dropped = idol.drop_ended_events([mori_rec], datetime.date(2027, 1, 2), now=mori_end)
        self.assertEqual((len(kept), dropped), (0, 1))
        # 새벽 오프회(01:50 시작)는 종료 시각 기준으로 이미 빠졌다.
        self.assertNotIn("portal-tige-6dcfefa619", planner)
        # 1/7 夢喰NEON 공식 LivePocket 행(2부)은 그대로 있다.
        self.assertIn("portal-live-0c900ac856", planner)


class MissingTimesGuardTests(unittest.TestCase):
    """D-0~D-3 시간 미확정 + 휴업공지 안내문 자동 탐지 가드."""

    def test_scan_flags_missing_times_in_window_and_excludes_korea(self):
        events = [
            {"id": "jp-today", "start": "2027-01-01", "region": "osaka", "cat": "chika", "t0": "", "t1": "",
             "artistKo": "LuvHz신년회", "venueKo": "KuRaGe", "timeKo": "공식 스케줄 확인"},
            {"id": "jp-d3", "start": "2027-01-04", "region": "tokyo", "cat": "chika", "t0": "", "t1": "",
             "artistKo": "공연", "venueKo": "회장", "timeKo": "공식 스케줄 확인"},
            {"id": "jp-ok", "start": "2027-01-01", "region": "osaka", "cat": "chika", "t0": "16:00", "t1": "19:00"},
            {"id": "jp-d4", "start": "2027-01-05", "region": "osaka", "cat": "chika", "t0": "", "t1": ""},
            {"id": "kr-auto", "start": "2027-01-01", "region": "korea", "cat": "kpop", "t0": "", "t1": ""},
        ]
        doc = guard.scan(events, "2027-01-01")
        self.assertEqual(doc["window"], {"from": "2027-01-01", "to": "2027-01-04"})
        self.assertEqual([r["id"] for r in doc["missingTimes"]], ["jp-today", "jp-d3"])
        self.assertEqual(doc["counts"]["missingTimes"], 2)
        self.assertEqual(doc["counts"]["missingTimesToday"], 1)
        self.assertEqual(doc["counts"]["byDay"], {"2027-01-01": 1, "2027-01-04": 1})
        self.assertEqual(doc["counts"]["koreaAutoMissing"], 1)
        self.assertEqual(doc["counts"]["noticePattern"], 0)

    def test_scan_flags_notice_pattern_any_date(self):
        planner = [{"id": "auto-deseo-x", "start": "2027-01-02", "region": "tokyo", "t0": "", "t1": "",
                    "artistKo": DESEO_NOTICE, "artistJa": DESEO_NOTICE}]
        raw = {"id": "auto-deseo-x", "artist": DESEO_NOTICE}
        doc = guard.scan(planner, "2027-01-01", notice_scan=[("planner", planner), ("idol_events_auto", [raw])])
        self.assertEqual(doc["counts"]["noticePattern"], 2)
        self.assertEqual({r["source"] for r in doc["noticePattern"]}, {"planner", "idol_events_auto"})

    def test_repo_data_has_zero_notice_pattern(self):
        data_dir = ROOT / "data"
        doc = guard.scan(load("data/idol_planner_events.json")["events"], "2027-01-01",
                         notice_scan=guard.collect_notice_sources(str(data_dir)))
        self.assertEqual(doc["noticePattern"], [])

    def test_report_file_contract(self):
        path = ROOT / "data" / "targets" / "missing_times_near.json"
        self.assertTrue(path.exists(), "data/targets/missing_times_near.json")
        doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], 1)
        self.assertIn("today", doc)
        self.assertIn("window", doc)
        self.assertEqual(doc["counts"]["noticePattern"], 0)
        self.assertRegex(doc["today"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(doc["window"]["from"], doc["today"])
        self.assertEqual(doc["window"]["to"],
                         (datetime.date.fromisoformat(doc["today"]) + datetime.timedelta(days=3)).isoformat())


if __name__ == "__main__":
    unittest.main()
