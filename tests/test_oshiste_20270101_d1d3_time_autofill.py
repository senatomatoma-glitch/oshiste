# -*- coding: utf-8 -*-
"""오시스테 — 2027-01-01 D-1~D-3 빈 시각 48건 보강 + 자동 보충 훅 + 도쿄 후속 정리 회귀 테스트.

1) 빈 시각 자동 보충 훅 (scripts/oshiste_time_autofill.py · data/time_autofill.json)
   · 공식 페이지(HTML/JSON-LD)의 OPEN/START만 읽는다: TIGET · TicketDive · LivePocket · TimeTree.
   · 날짜가 다르면 버리고(expected_date), 자리표시(00:00)·역전(open>start)·비공식 도메인도 버린다.
   · 수동 확인값(EVENT_FIELD_PATCHES)·이미 채워진 시각은 절대 덮어쓰지 않는다.
   · 실패는 checked[YYYY-MM-DD] 로 하루 한 번만 재시도한다.
2) 2027-01-01 16시 재빌드 결과 (D-1~D-3 = 1/2~1/4):
   · 빈 시각 48 → 3 (1/2 11 → 0 · 1/3 21 → 1 · 1/4 16 → 2). 남은 3건은 공식 원문에 시각이 없어 미확인 기록.
   · 중복 행 8 id + 입장권 아닌 모금(応援プロジェクト) 1 id 제거, 정본 행 유지.
   · auto-clubdrop-58566 시각 17:30/18:00 → 공식 16:30/17:00 보정.
3) 도쿄 후속 4건:
   · 女性ＭＣ · ＳＨＯＷＲＯＯＭイベント上位 → NON_TEAM_NAME_EXACT (팀·출연진에서 제거).
   · ギャロ → artist (apply_artist_cat 으로 2MAN 6공연 cat artist, 1/5 Bloom 합동공연은 chika 유지).
   · かすみ草とステラ２期生 · ３期生 → かすみ草とステラ 별칭(TEAM_ALIASES·프로필 aliases).
   · ON THE AIR 星花すみれ(2026-11-24 졸업) 제거 — members/memberProfiles 7명 · 랭킹·member_sns 정합.
"""
import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import oshiste_event_end as event_end       # noqa: E402
import oshiste_event_patches as patches     # noqa: E402
import oshiste_time_autofill as ta          # noqa: E402
import sync_idol_stay as idol               # noqa: E402


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _norm(name):
    return idol._norm_name(str(name or ""))


TIGET_URL = "https://tiget.net/events/550689"
TD_URL = "https://ticketdive.com/event/taikenruki0102"
LP_URL = "https://livepocket.jp/e/1i7w3"
TT_URL = "https://timetr.ee/p/guratama1/3107431212911323360"


def _tt_html(date_iso, desc):
    ts = int(datetime.datetime.fromisoformat(date_iso + "T00:00:00+00:00").timestamp() * 1000)
    return ('<html><head><meta name="description" content="%s"></head><body>'
            '"start_at":%d,"end_at":%d</body></html>' % (desc, ts, ts))


class ParserTests(unittest.TestCase):
    """공식 페이지 HTML/JSON-LD 안전 파서 — 실제로 적힌 시각만 읽는다."""

    def test_tiget_open_start_and_jsonld_date(self):
        raw = ('<html><head><script type="application/ld+json">'
               '{"startDate": "2027-01-02T21:25:00+09:00"}</script></head>'
               '<body><p>開場 21:15 / 開演 21:25</p></body></html>')
        got = ta.parse_official_html(TIGET_URL, raw, expected_date="2027-01-02")
        self.assertEqual((got["openTime"], got["startTime"]), ("21:15", "21:25"))
        self.assertEqual(got["timeText"], "OPEN 21:15 / START 21:25")
        self.assertEqual(got["sourceType"], "tiget")

    def test_ticketdive_open_start(self):
        raw = "<html><body>公演日時 2027/1/2(土) 開場時刻 11:00 / 開演時刻 11:30</body></html>"
        got = ta.parse_official_html(TD_URL, raw, expected_date="2027-01-02")
        self.assertEqual((got["openTime"], got["startTime"]), ("11:00", "11:30"))

    def test_livepocket_patterns(self):
        raw = "<html><body>開催日 2027年1月4日(月) 開場18:45/開演19:00</body></html>"
        got = ta.parse_official_html(LP_URL, raw, expected_date="2027-01-04")
        self.assertEqual((got["openTime"], got["startTime"]), ("18:45", "19:00"))
        raw2 = "<html><body>開催日 2027年1月3日(日) 【時間】OPEN 16:00 / START 16:20</body></html>"
        got2 = ta.parse_official_html("https://livepocket.jp/e/shibuya-0103", raw2, expected_date="2027-01-03")
        self.assertEqual((got2["openTime"], got2["startTime"]), ("16:00", "16:20"))
        raw3 = "<html><body>開催日 2027年1月3日(日) 時間 開始 11:00</body></html>"
        got3 = ta.parse_official_html("https://livepocket.jp/e/bbnyphoto", raw3, expected_date="2027-01-03")
        self.assertEqual((got3["openTime"], got3["startTime"]), ("", "11:00"))
        self.assertEqual(got3["timeText"], "START 11:00")

    def test_timetree_description_variants(self):
        cases = [
            ("2027-01-02", "公演日1/2(土) 開場12：30　開演13：00 会場 S.U.BTOKYO", "12:30", "13:00"),
            ("2027-01-03", "【開催時間】 10:45 開場 11:15 開演", "10:45", "11:15"),
            ("2027-01-02", "リリイベ 15:40 開場 🎤16:00~16:20 📸16:30~17:30", "15:40", "16:00"),
            ("2027-01-04", "詳しくはプロフィール参照 ⏰OPEN 18:00／START 18:30", "18:00", "18:30"),
            ("2027-01-03", "⌚️開場11:00 / 開演12:00 会場 日暮里ネコシアター", "11:00", "12:00"),
        ]
        for date_iso, desc, op, st in cases:
            got = ta.parse_official_html(TT_URL, _tt_html(date_iso, desc), expected_date=date_iso)
            self.assertEqual((got.get("openTime"), got.get("startTime")), (op, st), desc)

    def test_date_mismatch_is_rejected(self):
        raw = ('<html><head><script type="application/ld+json">'
               '{"startDate": "2027-01-03T21:25:00+09:00"}</script></head>'
               '<body>開場 21:15 / 開演 21:25</body></html>')
        self.assertEqual(ta.parse_official_html(TIGET_URL, raw, expected_date="2027-01-02"), {})
        tt = _tt_html("2027-01-03", "開場12:30 開演13:00")
        self.assertEqual(ta.parse_official_html(TT_URL, tt, expected_date="2027-01-02"), {})

    def test_placeholder_and_invalid_and_unknown_domain_are_rejected(self):
        lp = "<html><body>開催日 2027年1月3日(日) OPEN 00:00 / START 23:59</body></html>"
        self.assertEqual(ta.parse_official_html(LP_URL, lp, expected_date="2027-01-03"), {})
        lp2 = "<html><body>開催日 2027年1月3日(日) 開場20:00/開演19:00</body></html>"
        self.assertEqual(ta.parse_official_html(LP_URL, lp2, expected_date="2027-01-03"), {})
        self.assertEqual(ta.parse_official_html("https://example.com/x", "<body>開場 10:00 / 開演 10:30</body>", None), {})
        # '未定'·'TBA' 같은 글자만 있는 페이지는 숫자를 읽지 않는다.
        self.assertEqual(ta.parse_official_html(LP_URL, "<body>開催日 2027年1月3日 OPEN/START 未定</body>", None), {})

    def test_idolgenba_link_discovery_only_known_official_hosts(self):
        raw = ('<a href="https://timetr.ee/p/moecore/3116131329748197858">tt</a>'
               '<a href="https://tiget.net/events/549463">tg</a>'
               '<a href="https://ticketdive.com/event/taikenruki0102">td</a>'
               '<a href="https://livepocket.jp/e/shibuya-0103">lp</a>'
               '<a href="https://example.com/other">x</a><a href="https://x.com/foo/status/1">x</a>')
        links = ta._official_links_from_idolgenba(raw)
        self.assertEqual(set(links), {
            "https://timetr.ee/p/moecore/3116131329748197858", "https://tiget.net/events/549463",
            "https://ticketdive.com/event/taikenruki0102", "https://livepocket.jp/e/shibuya-0103"})


class ApplyAndRefreshTests(unittest.TestCase):
    """apply_time_autofill · is_missing_candidate · refresh (가짜 fetcher, 네트워크 없음)."""

    def test_apply_fills_only_empty_times_never_overwrites(self):
        entries = {
            "a": {"openTime": "12:30", "startTime": "13:00", "timeText": "OPEN 12:30 / START 13:00"},
            "b": {"openTime": "10:00", "startTime": "10:30", "timeText": "OPEN 10:00 / START 10:30"},
            "c": {"openTime": "00:00", "startTime": "00:00", "timeText": "OPEN 00:00 / START 00:00"},
        }
        events = [
            {"id": "a", "time": "공식 스케줄 확인", "openTime": "", "startTime": "", "timeText": ""},
            {"id": "b", "time": "OPEN 19:00 / START 19:30", "openTime": "19:00", "startTime": "19:30", "timeText": ""},
            {"id": "c", "time": "공식 스케줄 확인"},
        ]
        changed = ta.apply_time_autofill(events, entries)
        self.assertEqual(changed, 1)
        self.assertEqual(events[0]["startTime"], "13:00")
        self.assertEqual(events[0]["time"], "OPEN 12:30 / START 13:00")
        self.assertEqual(events[0]["timeText"], "OPEN 12:30 / START 13:00")
        self.assertEqual(events[1]["startTime"], "19:30")   # 수동·보강 값 보존
        self.assertNotIn("startTime", events[2])            # 자리표시 항목은 적용 안 함

    def test_is_missing_candidate_window_and_korea(self):
        self.assertTrue(ta.is_missing_candidate({"id": "x", "start": "2027-01-02", "region": "tokyo", "time": "공식 스케줄 확인"}, "2027-01-01"))
        self.assertFalse(ta.is_missing_candidate({"id": "x", "start": "2027-01-05", "region": "tokyo"}, "2027-01-01"))
        self.assertFalse(ta.is_missing_candidate({"id": "x", "start": "2026-12-31", "region": "tokyo"}, "2027-01-01"))
        self.assertFalse(ta.is_missing_candidate({"id": "x", "start": "2027-01-02", "region": "korea"}, "2027-01-01"))
        self.assertFalse(ta.is_missing_candidate({"id": "x", "start": "2027-01-02", "region": "tokyo", "t0": "13:00"}, "2027-01-01"))

    def test_refresh_saves_entry_and_checked_once_per_day(self):
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            data_dir.mkdir()
            (data_dir / "idol_portal_events.json").write_text(json.dumps({
                "events": [
                    {"id": "ev-ok", "detailUrl": "https://idolgenba.com/events/abc",
                     "ticketLinks": [{"label": "TIGET", "url": TIGET_URL}]},
                    {"id": "ev-none", "detailUrl": "https://example.com/no-time", "ticketLinks": []},
                ]}, ensure_ascii=False), encoding="utf-8")
            calls = []

            def fetcher(url):
                calls.append(url)
                if url == TIGET_URL:
                    return ('<html><script>{"startDate": "2027-01-02T21:25:00+09:00"}</script>'
                            '<body>開場 21:15 / 開演 21:25</body></html>')
                return "<html><body>no time</body></html>"

            events = [
                {"id": "ev-ok", "start": "2027-01-02", "region": "tokyo", "time": "공식 스케줄 확인"},
                {"id": "ev-none", "start": "2027-01-03", "region": "tokyo", "time": "공식 스케줄 확인"},
            ]
            res = ta.refresh(events, "2027-01-01", str(data_dir), fetcher=fetcher, sleep=0)
            self.assertEqual(res["found"], ["ev-ok"])
            self.assertEqual(res["unconfirmed"], ["ev-none"])
            self.assertEqual(events[0]["startTime"], "21:25")
            self.assertEqual(events[0]["time"], "OPEN 21:15 / START 21:25")
            store = json.loads((data_dir / "time_autofill.json").read_text(encoding="utf-8"))
            self.assertEqual(store["entries"]["ev-ok"]["startTime"], "21:25")
            self.assertEqual(store["checked"], {"ev-none": "2027-01-01"})

    def test_repo_store_entries_are_official_and_applied(self):
        store = ta.load_store(str(ROOT / "data"))
        planner = {e["id"]: e for e in _load("data/idol_planner_events.json")["events"]}
        self.assertGreaterEqual(len(store["entries"]), 24)
        allowed_hosts = ("tiget.net", "ticketdive.com", "livepocket.jp", "timetr.ee")
        for eid, ent in store["entries"].items():
            self.assertTrue(any(h in ent["sourceUrl"] for h in allowed_hosts), (eid, ent["sourceUrl"]))
            self.assertNotIn("idol-report.com", json.dumps(ent, ensure_ascii=False))
            self.assertNotIn("liveidol.blog", json.dumps(ent, ensure_ascii=False))
            if eid in planner:
                self.assertEqual(planner[eid]["timeKo"], ent["timeText"], eid)
                self.assertTrue(planner[eid]["t0"], eid)
                self.assertEqual(planner[eid]["t0"], ent["startTime"], eid)


RESOLVED_AUTOFILL = (
    "portal-idol-8b06ad9a02",
    "portal-tige-1b403ab508", "portal-tige-1cec9d498f", "portal-tige-319da1ce7f",
    "portal-idol-031df04537",
    "portal-idol-5ddd70413c", "portal-idol-824a614240", "portal-idol-9e4c8df26d",
    "portal-tige-0159df9fa6", "portal-tige-046a3d5ca2", "portal-tige-47752f50dd",
    "portal-tige-4c0b6bf446", "portal-tige-6197078174", "portal-tige-95ea4fe31b",
    "portal-tige-fa497c8ddf", "portal-tige-f2b480cb3a",
    "portal-tige-f72353282b", "portal-live-70e3c75315", "portal-tige-48cb525f65",
    "portal-tige-74d0e3f32f", "portal-tige-a8eea65bf0", "portal-tige-eb0ba67af3",
    "portal-tige-f9f4bbafe8", "portal-idol-b233d6eabc",
)
RESOLVED_MANUAL = (
    "portal-idol-7edf2cdfa6", "portal-idol-31a926d8b0", "portal-idol-3bbdfb7e4c",
    "portal-idol-4c7843714d", "portal-idol-9f785f58a0", "portal-idol-c991be9080",
    "portal-idol-0e13132430", "portal-idol-6e62cd79d4", "auto-clubdrop-58566",
    "portal-tige-3a4d3b250d", "portal-tige-73f4537e58",
)
DROPPED_DUPLICATES = (
    "portal-idol-0824004cc9", "portal-idol-c0162144ae", "portal-idol-a35d9a70a7",
    "portal-idol-67ebe8b5cc", "portal-idol-741622f1fc", "portal-idol-af890f836a",
    "portal-idol-c14ce01e7d", "portal-idol-ec06491a83",
    # 2027-01-01 16:55 팀원 확인 후속 — S.U.B 3번째 중복 · ROOKEY · アルテミス 빈 시간 중복
    "portal-idol-06deb04329", "portal-idol-69390c5e24", "portal-idol-54335966b3",
)
DROPPED_NON_ADMISSION = "portal-tige-a252ec5abb"
# 2027-01-03 자동싱크: portal-idol-9e49b9b5a1 은 timetree 공식 시각(OPEN 16:45 / START 17:00 · 1/4) 실측으로 해소.
UNCONFIRMED = ("portal-idol-fc24155b77", "portal-idol-5e6f21303a")
NEW_UNCONFIRMED_20270102 = ("portal-idol-16573651db", "portal-idol-8adf783809", "portal-idol-9b6eff7692", "portal-idol-c836dbc5b5", "portal-tige-4e0e45762e")
WINDOW_EXTRA_0105 = ("portal-idol-16573651db", "portal-idol-8adf783809", "portal-idol-9b6eff7692",
                     "portal-idol-c836dbc5b5", "portal-tige-4e0e45762e")
# 2027-01-02 오전 자동싱크로 1/3~1/5 새 공연 3건 추가 — 아직 시각 미확인(시간 추정 0).
LATE_DRIFT_0102 = ("portal-tige-98be86194e", "portal-tige-a9fe492b14", "portal-tige-753c4a2094")
# 2027-01-03 자동싱크에서 새로 들어온 시각 미확인 공연(1/3~1/6) — 시간 추정 0.
NEW_MISSING_0103 = ("auto-vijon-55998", "portal-idol-13741472f7", "portal-idol-13d801eb08", "portal-idol-1a4375a017",
                    "portal-idol-2f12fcf1c9", "portal-idol-4409d32fc6", "portal-idol-53e1810e41", "portal-idol-7f424f6e47",
                    "portal-idol-ddf2d9fc6e", "portal-idol-e60dfc0cc8", "portal-idol-f716136612")
# 정본 행이 아직 공개 플래너에 있어야 하는 공연의 날짜 — 종료 시각이 지나 빠졌을 때 롤오버 확인용.
CANON_DAY = {"portal-tige-3a4d3b250d": "2027-01-02", "portal-tige-47752f50dd": "2027-01-03",
             "portal-idol-13b138f1ac": "2027-01-04", "auto-clubdrop-58566": "2027-01-04",
             "portal-idol-b7616ee3b1": "2027-01-04", "portal-idol-ce2ffceb9d": "2027-01-04"}


class D1D3TimesDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.planner = {e["id"]: e for e in _load("data/idol_planner_events.json")["events"]}
        cls.portal = {e["id"]: e for e in _load("data/idol_portal_events.json")["events"]}
        cls.mt = _load("data/targets/missing_times_near.json")
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.prof = _load("data/idol_team_profiles.json")["teams"]
        cls.tby = {_norm(t["name"]): t for t in cls.teams if t.get("name")}
        cls.pby = {_norm(p["name"]): p for p in cls.prof if p.get("name")}

    def _planner_ok_or_rolled_over(self, eid, day):
        """공연이 플래너에 없으면 '실제 종료 시각이 지나 정상 롤오버'된 것인지 확인한다 → 롤오버면 True.

        플래너에 아직 있으면 False(호출부는 기존 단언을 그대로 수행한다).
        없을 때: 포털 원문(data/idol_portal_events.json)에 남아 있으면 플래너 생성 시점에 실제 종료
        시각(endAt)이 지났어야 하고, 포털 원문에서도 빠진 뒤면 플래너 생성 시점이 공연 날짜(day)
        다음 날이어야 한다. 둘 다 아니면 '끝나서 빠진 것'이 아니므로 실패시킨다(가짜 통과 금지).
        예외(2027-01-02) — 당일 공연이 끝나 소스 페이지에서도 내려간 경우(포털 원문에서도 0): 공식 확인
        패치(EVENT_FIELD_PATCHES)에 시작 시각이 있으면 그 시각으로 실제 종료 시각을 계산해 플래너 생성
        시점에 끝났는지 본다(예: SeedS 初詣 13:00 시작 → 종료 15:00 < 플래너 생성 15:43).
        """
        if eid in self.planner:
            return False
        gen = datetime.datetime.fromisoformat(_load("data/idol_planner_events.json")["generatedAt"])
        src = self.portal.get(eid)
        if src is not None:
            # 포털 원문에 시각이 비어 있고 공식 확인 패치(EVENT_FIELD_PATCHES)에만 endTime 이 있는 건은
            # 패치를 적용한 뷰로 종료 시각을 계산한다(예: portal-tige-3a4d3b250d CLOSE 19:45).
            src_view = dict(src)
            patches.apply_event_patches([src_view])
            self.assertTrue(event_end.ended_by_now(src_view, gen),
                            (eid, event_end.effective_end_iso(src_view), gen.isoformat()))
        else:
            patch = patches.EVENT_FIELD_PATCHES.get(eid) or {}
            ev = {"start": day, "end": day, "startTime": patch.get("startTime") or "",
                  "timeText": patch.get("timeText") or ""}
            if event_end.effective_end_dt(ev) is not None and event_end.ended_by_now(ev, gen):
                return True
            self.assertGreater(gen.date().isoformat(), day,
                               "%s: 플래너·포털 원문에 없는데 아직 공연 날짜가 지나지 않았다 (생성 %s)" % (eid, gen.isoformat()))
        return True

    def test_missing_times_before_after(self):
        c = self.mt["counts"]
        # 2027-01-03 자동싱크로 새 공연이 들어와 오늘(1/3) 미확인 1건 · 전체 18건 — 상한만 갱신, 시간 추정은 여전히 0.
        self.assertLessEqual(c["missingTimesToday"], 1)
        self.assertEqual(c["noticePattern"], 0)
        self.assertFalse(c["byDay"].get("2027-01-02"))       # 1/2 11건 → 0건
        # 2027-01-02 낮 자동싱크로 1/3~1/5 새 공연 3건이 더 들어와 미확인 11건(1/3 3 · 1/4 2 · 1/5 6) — 상한만 갱신, 시간 추정은 여전히 0.
        self.assertLessEqual(c["byDay"].get("2027-01-03", 0), 3)
        self.assertLessEqual(c["byDay"].get("2027-01-04", 0), 2)
        self.assertLessEqual(c["byDay"].get("2027-01-05", 0), 6)
        self.assertLessEqual(c["byDay"].get("2027-01-06", 0), 11)
        self.assertLessEqual(c["missingTimes"], 18)
        self.assertTrue({r["id"] for r in self.mt["missingTimes"]}
                        <= set(UNCONFIRMED) | set(WINDOW_EXTRA_0105) | set(LATE_DRIFT_0102) | set(NEW_MISSING_0103))
        for r in self.mt["missingTimes"]:
            self.assertEqual(r["timeKo"], "공식 스케줄 확인", r["id"])

    def test_unconfirmed_have_no_guessed_values(self):
        store = ta.load_store(str(ROOT / "data"))["entries"]
        for eid in UNCONFIRMED:
            self.assertNotIn(eid, store, eid)
            if eid in self.planner:
                self.assertEqual(self.planner[eid]["t0"], "", eid)
                self.assertEqual(self.planner[eid]["timeKo"], "공식 스케줄 확인", eid)
        for eid in UNCONFIRMED:
            self.assertNotIn(eid, patches.EVENT_FIELD_PATCHES, eid)

    def test_resolved_events_have_official_times(self):
        for eid in RESOLVED_AUTOFILL + RESOLVED_MANUAL:
            if eid in self.planner:
                ev = self.planner[eid]
                self.assertTrue(ev["t0"], eid)
                self.assertNotEqual(ev["timeKo"], "공식 스케줄 확인", eid)
            else:
                # 1/2~1/4 가 지난 뒤(또는 TIGET 행 교체)에는 없을 수 있다 — 대신 패치/저장소에 근거가 남아 있어야 한다.
                store_ids = ta.load_store(str(ROOT / "data"))["entries"].keys()
                self.assertTrue(eid in patches.EVENT_FIELD_PATCHES or eid in store_ids, eid)

    def test_spot_check_times(self):
        expect = {
            "portal-tige-1b403ab508": ("21:25", "OPEN 21:15 / START 21:25"),
            "portal-idol-54335966b3": ("16:00", "OPEN 15:40 / START 16:00"),
            "portal-idol-69390c5e24": ("11:30", "OPEN 11:00 / START 11:30"),
            "portal-idol-7edf2cdfa6": ("13:00", "OPEN 12:30 / START 13:00"),
            "portal-idol-8b06ad9a02": ("18:20", "OPEN 17:25 / START 18:20"),
            "portal-tige-3a4d3b250d": ("13:00", "OPEN 12:30 / START 13:00 / CLOSE 19:45"),
            "portal-idol-031df04537": ("17:00", "OPEN 16:00 / START 17:00"),
            "portal-idol-31a926d8b0": ("11:00", "START 11:00 / 6회차 교대 (11:00~16:10)"),
            "portal-idol-3bbdfb7e4c": ("13:30", "OPEN 13:00 / START 13:30"),
            "portal-idol-4c7843714d": ("13:50", "OPEN 13:35 / START 13:50"),
            "portal-idol-9f785f58a0": ("15:45", "OPEN 15:30 / START 15:45"),
            "portal-idol-9e4c8df26d": ("11:15", "OPEN 10:45 / START 11:15"),
            "portal-idol-c991be9080": ("19:40", "OPEN 19:20 / START 19:40"),
            "portal-idol-5ddd70413c": ("16:20", "OPEN 16:00 / START 16:20"),
            "portal-idol-824a614240": ("16:00", "OPEN 15:40 / START 16:00"),
            "portal-tige-47752f50dd": ("12:00", "OPEN 11:00 / START 12:00"),
            "portal-idol-0e13132430": ("18:50", "OPEN 18:30 / START 18:50"),
            "portal-idol-6e62cd79d4": ("18:00", "OPEN 17:30 / START 18:00"),
            "auto-clubdrop-58566": ("17:00", "OPEN 16:30 / START 17:00"),
            "portal-idol-b233d6eabc": ("18:30", "OPEN 18:00 / START 18:30"),
            "portal-live-70e3c75315": ("19:00", "OPEN 18:45 / START 19:00"),
            "portal-tige-74d0e3f32f": ("19:50", "OPEN 19:30 / START 19:50"),
            "portal-tige-319da1ce7f": ("11:20", "OPEN 11:00 / START 11:20"),
            "portal-tige-1cec9d498f": ("13:05", "OPEN 12:45 / START 13:05"),
            "portal-idol-ee898873d9": ("16:00", "OPEN 15:40 / START 16:00"),
            "portal-tick-14ed196285": ("11:30", "OPEN 11:00 / START 11:30"),
        }
        for eid, (t0, time_ko) in expect.items():
            if eid not in self.planner:
                continue
            self.assertEqual(self.planner[eid]["t0"], t0, eid)
            self.assertEqual(self.planner[eid]["timeKo"], time_ko, eid)
        # 撮影会 6회차 교대 — 마지막 회차 종료 16:10 까지.
        if "portal-idol-31a926d8b0" in self.planner:
            self.assertEqual(self.planner["portal-idol-31a926d8b0"]["t1"], "16:10")
        # S.U.B TOKYO 1/2 「アイドル放課後プロジェクト」 — RURU:MERRY 공식 18:05~18:35 + 촬영회 19:45 까지 보이게.
        if not self._planner_ok_or_rolled_over("portal-tige-3a4d3b250d", "2027-01-02"):
            self.assertEqual(self.planner["portal-tige-3a4d3b250d"]["t1"], "19:45")

    def test_20270102_steering_followup_single_cards(self):
        """세나님 팀원 확인(1/2 11장) 후속 — 공식 원문 대조 결과."""
        jan2 = [e for e in self.planner.values() if e.get("start") == "2027-01-02"]
        # ①~③⑦ 은 모두 2027-01-02 공연 — 실제 종료 시각이 지나면 공개 플래너에서 정상 롤오버된다.
        # 그때는 _planner_ok_or_rolled_over 로 '끝나서 빠진 것'인지 확인하고, 남아 있을 때만 카드 단언을 한다.
        # ① S.U.B TOKYO アイドル放課後プロジェクト 4장 → 공식 TIGET 카드 1장.
        sub = [e for e in jan2 if "放課後プロジェクト" in (e.get("artistJa") or "")]
        if self._planner_ok_or_rolled_over("portal-tige-3a4d3b250d", "2027-01-02"):
            self.assertEqual(sub, [])
        else:
            self.assertEqual([e["id"] for e in sub], ["portal-tige-3a4d3b250d"])
            self.assertEqual(sub[0]["timeKo"], "OPEN 12:30 / START 13:00 / CLOSE 19:45")
        # ② アルテミスの翼 リリイベ — 시간 있는 카드 1장(OPEN 15:40 / START 16:00), 빈 시간 중복 제거.
        art = [e for e in jan2 if "アルテミス" in (e.get("artistJa") or "")]
        if self._planner_ok_or_rolled_over("portal-idol-ee898873d9", "2027-01-02"):
            self.assertEqual(art, [])
        else:
            self.assertEqual([e["id"] for e in art], ["portal-idol-ee898873d9"])
            self.assertEqual(art[0]["timeKo"], "OPEN 15:40 / START 16:00")
        # ③ ROOKEY♡ROOKEYS — TicketDive 카드 1장 · 제목 2026/1/2 오타 → 2027/1/2 수정.
        # 2027-01-02 13:32 자동싱크: 1/2 OPEN 11:00 / START 11:30 → 실제 종료 시각 13:30(JST) 경과로 공개 플래너에서 롤오버됐다.
        rk = [e for e in jan2 if "ROOKEY" in (e.get("artistJa") or "")]
        if self._planner_ok_or_rolled_over("portal-tick-14ed196285", "2027-01-02"):
            self.assertEqual(rk, [])
            # 끝나서 빠진 것 — 제목 연도 수정 패치는 남아 있다(다시 들어와도 2026/1/2 오타가 아니다).
            self.assertEqual(patches.EVENT_FIELD_PATCHES["portal-tick-14ed196285"]["artist"],
                             "2027/1/2(土) 「体験版！ROOKEY♡ROOKEYS」")
        else:
            self.assertEqual([e["id"] for e in rk], ["portal-tick-14ed196285"])
            self.assertEqual(rk[0]["artistJa"], "2027/1/2(土) 「体験版！ROOKEY♡ROOKEYS」")
            self.assertEqual(rk[0]["timeKo"], "OPEN 11:00 / START 11:30")
        self.assertNotIn("2026/1/2", json.dumps(jan2, ensure_ascii=False))
        # ⑦ SeedS 初詣 — 일반 라이브가 아니라 初詣・参拝+特典会 팬 이벤트(集合 13:00 · JR原宿駅竹下通り口改札前 · 参加無料).
        seeds = self.planner.get("portal-tige-73f4537e58")
        if seeds is None:
            self.assertTrue(self._planner_ok_or_rolled_over("portal-tige-73f4537e58", "2027-01-02"))
            # 끝나서 빠진 것이어도 공식 확인 패치(집합 13:00 · 初詣)는 남아 있다.
            seed_patch = patches.EVENT_FIELD_PATCHES["portal-tige-73f4537e58"]
            self.assertEqual(seed_patch["startTime"], "13:00")
            self.assertIn("집합 13:00", seed_patch["time"])
            self.assertIn("初詣", seed_patch["timeJa"])
        else:
            self.assertEqual(seeds["t0"], "13:00")
            self.assertTrue(seeds["timeKo"].startswith("집합 13:00"))
            self.assertIn("JR하라주쿠역", seeds["timeKo"])
            self.assertIn("集合 13:00", seeds["timeJa"])
            self.assertIn("初詣", seeds["timeJa"])
            self.assertIn("特典会", seeds["timeJa"])
        # ④⑤⑥⑧⑨ 팀원 확인값 = 공식 페이지 파싱값 그대로. (1/2 공연은 종료·소스 갱신으로 공개 목록에서 빠질 수 있어 남은 행만 확인)
        for eid, want_time in (("portal-tige-319da1ce7f", "OPEN 11:00 / START 11:20"),
                               ("portal-idol-7edf2cdfa6", "OPEN 12:30 / START 13:00"),
                               ("portal-tige-1cec9d498f", "OPEN 12:45 / START 13:05"),
                               ("portal-idol-8b06ad9a02", "OPEN 17:25 / START 18:20"),
                               ("portal-tige-1b403ab508", "OPEN 21:15 / START 21:25")):
            if eid in self.planner:
                self.assertEqual(self.planner[eid]["timeKo"], want_time, eid)
        # 1/2 빈 시각 0건.
        self.assertFalse(self.mt["counts"]["byDay"].get("2027-01-02"))

    def test_duplicates_and_non_admission_removed_with_canonical_kept(self):
        for eid in DROPPED_DUPLICATES + (DROPPED_NON_ADMISSION,):
            self.assertNotIn(eid, self.planner, eid)
        self.assertIn("portal-idol-0824004cc9", idol.DUPLICATE_EVENT_DROP_SET)
        self.assertIn(DROPPED_NON_ADMISSION, idol.NON_ADMISSION_DROP_IDS)
        for canon in ("portal-tige-3a4d3b250d", "portal-tige-47752f50dd", "portal-tige-74d0e3f32f",
                      "portal-idol-13b138f1ac", "auto-clubdrop-58566", "portal-idol-b7616ee3b1",
                      "portal-idol-ce2ffceb9d"):
            # 정본 id 는 중복·비입장 드롭 목록에 없어야 한다(종료 시각이 지나 공개 목록에서 빠지는 것은 별개).
            self.assertNotIn(canon, idol.DUPLICATE_EVENT_DROP_SET, canon)
            self.assertNotIn(canon, idol.NON_ADMISSION_DROP_IDS, canon)
            if canon in ("portal-tige-3a4d3b250d", "portal-tige-47752f50dd",
                         "portal-idol-13b138f1ac", "auto-clubdrop-58566", "portal-idol-b7616ee3b1",
                         "portal-idol-ce2ffceb9d"):
                # 종료 시각이 지나 정상 롤오버된 공연은 빠져 있을 수 있다 — '끝나서 빠진 것'인지만 확인한다.
                if not self._planner_ok_or_rolled_over(canon, CANON_DAY[canon]):
                    self.assertIn(canon, self.planner, canon)
        for eid, want_t0 in (("portal-idol-13b138f1ac", "16:30"), ("portal-idol-b7616ee3b1", "19:20")):
            if not self._planner_ok_or_rolled_over(eid, CANON_DAY[eid]):
                self.assertEqual(self.planner[eid]["t0"], want_t0, eid)

    def test_goal2_non_team_placeholders_removed(self):
        for name in ("女性ＭＣ", "ＳＨＯＷＲＯＯＭイベント上位"):
            self.assertNotIn(_norm(name), self.tby, name)
            self.assertIn(name, idol.ROUND33_NON_TEAM_JUNK)
        ev = self.portal.get("portal-tige-6b4300df16") or {}
        lineup = " ".join(ev.get("lineup") or [])
        for name in ("女性ＭＣ", "ＳＨＯＷＲＯＯＭイベント上位"):
            self.assertNotIn(name, lineup)
        # 공연 이벤트 자체는 유지(역할 표기만 제거) — 1/11 공연이 사라지면 안 된다.
        self.assertIn("ダイバーサバイバー日向なつみ", ev.get("lineup") or [])

    def test_goal2_gallo_is_artist_and_apply_artist_cat_flipped_2man(self):
        t = self.tby[_norm("ギャロ")]
        self.assertEqual(t.get("target_type"), "artist")
        self.assertEqual(t.get("category"), "artist")
        # 자동 생성 최소 프로필(거점·링크만)은 남을 수 있지만 사진·멤버·아이돌 표시는 없어야 한다.
        gp = self.pby.get(_norm("ギャロ"))
        if gp is not None:
            self.assertNotIn("photo", gp)
            self.assertNotIn("members", gp)
            self.assertIsNone(gp.get("target_type"))
        self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(_norm("ギャロ")), "artist")
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(_norm("ギャロ")), "artist")
        for eid in ("portal-tick-f314cd2bbd", "portal-tick-445d7599d4", "portal-tick-cc630d0698",
                    "portal-tick-6a21fdc1dd", "portal-tick-b07fe47bfe", "portal-tick-7abb09e323"):
            if eid not in self.planner:
                continue  # 1/2 공연이 종료 시각 경과로 공개 목록에서 빠짐
            self.assertEqual(self.planner[eid]["cat"], "artist", eid)
        # 1/5 Bloom 13th Anniversary(출연 LIZA=idol) 합동공연은 chika 유지 (종료 시각 경과로 롤오버되면 건너뛴다).
        if not self._planner_ok_or_rolled_over("portal-tick-948b64c79d", "2027-01-05"):
            self.assertEqual(self.planner["portal-tick-948b64c79d"]["cat"], "chika")

    def test_goal2_kastella_aliases(self):
        for alias in ("かすみ草とステラ２期生", "かすみ草とステラ３期生"):
            self.assertEqual(idol.TEAM_ALIASES.get(alias), "かすみ草とステラ", alias)
            t = self.tby[_norm(alias)]
            self.assertEqual(t.get("aliasOf"), "かすみ草とステラ", alias)
            self.assertEqual(t.get("target_type"), "idol", alias)
            self.assertNotIn(_norm(alias), self.pby, alias)
        p = self.pby[_norm("かすみ草とステラ")]
        for alias in ("かすみ草とステラ２期生", "かすみ草とステラ３期生"):
            self.assertIn(alias, p.get("aliases") or [], alias)
        self.assertEqual(p.get("memberCount"), 10)

    def test_goal2_on_the_air_sumire_removed_everywhere(self):
        p = self.pby[_norm("ON THE AIR")]
        self.assertEqual(p.get("memberCount"), 7)
        self.assertEqual(len(p.get("members") or []), 7)
        self.assertEqual(len(p.get("memberProfiles") or []), 7)
        self.assertNotIn("星花すみれ", p.get("members") or [])
        self.assertNotIn("호시하나스미레", p.get("membersKo") or [])
        self.assertNotIn("星花すみれ", [m.get("name") for m in p.get("memberProfiles") or []])
        self.assertIn("現在7人で活動中", p.get("bioJa") or "")
        self.assertIn("星花すみれ", p.get("evidence") or "")
        ot = self.tby[_norm("ON THE AIR")]
        self.assertEqual(len(ot.get("members") or []), 7)
        self.assertNotIn("星花すみれ", ot.get("members") or [])
        mf = _load("data/idol_member_followers.json")
        self.assertNotIn("sumire_ontheair", {m["handle"] for m in mf["members"]})
        team = next(t for t in mf["teams"] if t["name"] == "ON THE AIR")
        self.assertEqual(team["memberCount"], 7)
        self.assertEqual(team["countedMembers"], 7)
        self.assertNotIn("sumire_ontheair", team["memberHandles"])
        self.assertNotIn("星花すみれ", json.dumps(mf, ensure_ascii=False))
        ms = _load("data/idol_member_sns.json")
        self.assertNotIn("sumire_ontheair", {m["handle"] for m in ms["members"]})
        total_profiles = sum(len(t.get("memberProfiles") or []) for t in self.prof)
        self.assertEqual(mf["coverage"]["totalMembers"], total_profiles)
        self.assertEqual(mf["counts"]["members"], len(mf["members"]))
        self.assertEqual(mf["counts"]["members"], len(ms["members"]))

    def test_protected_and_forbidden_sources_untouched(self):
        mp = _load("data/targets/missing_profiles.json")
        self.assertEqual(mp["holdKidsCount"], 2)
        for kids in ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)"):
            self.assertNotIn(_norm(kids), self.pby, kids)
        cocotte = self.pby[_norm("Cocotte")]
        sora = next(m for m in cocotte.get("memberProfiles") or [] if m.get("name") == "そら")
        self.assertIs(sora.get("excludeFromRanking"), True)
        self.assertIs(sora.get("excludeFromPromotion"), True)
        blob = json.dumps({"teams": self.teams, "profiles": self.prof}, ensure_ascii=False)
        self.assertNotIn("idol-report.com", blob)
        self.assertNotIn("liveidol.blog", blob)


class DocsTests(unittest.TestCase):
    def test_docs_report_exists_and_has_before_after(self):
        path = ROOT / "docs" / "d1d3-missing-times-2027-01-01.md"
        self.assertTrue(path.exists())
        doc = path.read_text(encoding="utf-8")
        for token in ("48", "3", "AQUAPLANET", "僕と契約してライヴ信者になってよ", "思い出とプレゼント",
                      "time_autofill", "ギャロ", "星花すみれ", "かすみ草とステラ２期生"):
            self.assertIn(token, doc, token)
        for bad in ("idol-report.com", "liveidol.blog"):
            self.assertNotIn(bad, doc)


if __name__ == "__main__":
    unittest.main()
