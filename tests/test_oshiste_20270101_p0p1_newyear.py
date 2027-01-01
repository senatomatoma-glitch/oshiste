# -*- coding: utf-8 -*-
"""오시스테 — 2027-01-01 새해 4시간 QC/QA(T-447) P0·P1 4종 회귀 테스트.

1) P0 — 초등학생/키즈 보호 3팀 이름 정리:
   idol-stay.html 인라인 JS(출연자 KO/JA 번역 사전 + 이벤트 출연자/검색 문자열)에
   YJC妹組(YJCダンススタジオ) · 奈代るな(TNG撮影会) · MADAMADA 가 0건.
   → 근본 파이프라인(sync_idol_stay.drop_protected_kids_names)에서 출연진·검색 문자열을 정리.
   프로필 0건(hold) 유지 · Cocotte そら #js6 보호 유지(개인만 제외, 팀 사진 유지).
2) P1 — 종료 공연을 '날짜'가 아니라 '실제 종료 시각'(JST) 기준으로 숨김:
   정적 렌더링(main)이 drop_ended_events(events, today, now=now)로 지금 끝난 공연을 바로 뺀다.
   생성된 idol-stay.html 에는 생성 시점에 이미 끝난 공연(2026-12-31 3건 · 새벽 종료분)이 없다.
   과거 날짜 Airbnb checkin=2026-12-31 링크 잔존 0.
3) P1 — ads-ja.html 404 해결: 일본어 진입 셸(ads.html?lang=ja 로 즉시 이동) 이 존재하고 생성기와 일치.
4) P1 — 외부 확정 404 정리: idolgenba 404 링크(f2ad8a24…) 이벤트를 중복 제거 목록으로 빼고
   idol-stay.html·플래너에 그 링크/이벤트가 없다.
"""
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import oshiste_event_end as ev_end            # noqa: E402
import oshiste_landing as landing             # noqa: E402
import sync_idol_stay as idol                 # noqa: E402

JST = ev_end.JST
KIDS_NAMES = ("YJC妹組", "奈代るな", "MADAMADA")
KIDS_FULL = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")
DEAD_LINK_EVENT_ID = "portal-idol-936172a272"
DEAD_LINK_SLUG = "f2ad8a24-8ee5-4363-babd-aeaed54cda1d"


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def card_index():
    page = read("idol-stay.html")
    m = re.search(r'<script type="application/json" id="idol-card-index">([\s\S]*?)</script>', page)
    assert m, "idol-card-index"
    return json.loads(m.group(1).replace("<\\/", "</"))


class ProtectedKidsNamesTests(unittest.TestCase):
    """P0 — 보호 3팀 이름이 idol-stay.html 어디에도 없다."""

    @classmethod
    def setUpClass(cls):
        cls.page = read("idol-stay.html")
        cls.idx = card_index()
        cls.planner = json.loads(read("data/idol_planner_events.json"))
        cls.top = json.loads(read("data/oshiste_top10.json"))

    def test_no_protected_names_anywhere_in_idol_stay_html(self):
        for name in KIDS_NAMES:
            self.assertNotIn(name, self.page, name)
        # KO 번역명(사전 값)도 없다
        self.assertNotIn("나카와루나", self.page)
        self.assertNotIn("YJC이모토조", self.page)

    def test_no_protected_names_in_card_chunks_planner_or_top10(self):
        for path in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
            text = path.read_text(encoding="utf-8")
            for name in KIDS_NAMES:
                self.assertNotIn(name, text, (path.name, name))
        planner_text = read("data/idol_planner_events.json")
        top_text = read("data/oshiste_top10.json")
        for name in KIDS_NAMES:
            self.assertNotIn(name, planner_text, name)
            self.assertNotIn(name, top_text, name)

    def test_card_index_team_translation_dict_has_no_protected_key(self):
        keys = list(self.idx["teams"])
        self.assertFalse(any("妹組" in k or "奈代るな" in k or "madamada" in k.lower() for k in keys),
                         [k for k in keys if "妹組" in k or "奈代るな" in k])

    def test_event_lineup_and_search_are_scrubbed_but_event_kept(self):
        # 아이♥게키 합동 공연 — 공연 자체와 다른 출연진은 유지, 보호 이름만 빠졌다.
        for eid, other in (("portal-tick-25f15bace2", "青空ちなつ"), ("portal-tick-22159066d9", "四葉みるく")):
            row = next((r for r in self.idx["rows"] if r[0] == eid), None)
            self.assertIsNotNone(row, eid)
            for name in KIDS_NAMES:
                self.assertNotIn(name, row[11], (eid, name))
            self.assertTrue(row[11], eid)
            self.assertIn(other, row[11], eid)
            self.assertNotIn("奈代るな", " ".join(row[12]), eid)
        row1 = next(r for r in self.idx["rows"] if r[0] == "portal-tick-25f15bace2")
        self.assertIn("奈代みずき", " ".join(row1[12]))   # 보호 명단에 없는 다른 팀은 유지

    def test_drop_protected_kids_names_unit(self):
        ev = {
            "id": "x",
            "lineup": ["青空ちなつ", "奈代るな(tng撮影会)", "奈代みずき(TNG撮影会)"],
            "lineupJa": ["青空ちなつ", "奈代るな(tng撮影会)", "奈代みずき(TNG撮影会)"],
            "artist": "アイ♥ゲキ 山之内りら 奈代るな(tng撮影会) まあちゃん8歳",
            "search": "abcd 奈代るな(tng撮影会) efg",
        }
        out, changed = idol.drop_protected_kids_names([ev])
        self.assertGreaterEqual(changed, 2)
        self.assertEqual(out[0]["lineup"], ["青空ちなつ", "奈代みずき(TNG撮影会)"])
        self.assertEqual(out[0]["lineupJa"], ["青空ちなつ", "奈代みずき(TNG撮影会)"])
        self.assertEqual(out[0]["artist"], "アイ♥ゲキ 山之内りら まあちゃん8歳")
        self.assertEqual(out[0]["search"], "abcd efg")
        # 변형(전각괄호·소문자·괄호 없음)
        for variant in ("YJC妹組(YJCダンススタジオ)", "yjc妹組（YJCダンススタジオ）", "YJC妹組", "MADAMADA"):
            self.assertTrue(idol.is_protected_kids_name(variant), variant)
        self.assertFalse(idol.is_protected_kids_name("奈代みずき(TNG撮影会)"))
        self.assertFalse(idol.is_protected_kids_name("普通のアイドル"))
        self.assertEqual(idol.scrub_protected_kids_text("A、YJC妹組(YJCダンススタジオ)、B"), "A、B")

    def test_protected_names_match_hold_list_and_no_profiles(self):
        import export_missing_profiles as mp
        self.assertEqual(tuple(idol.PROTECTED_KIDS_TEAM_NAMES), tuple(mp.HOLD_KIDS_TEAM_NAMES))
        self.assertEqual(set(idol.PROTECTED_KIDS_TEAM_NAMES), set(KIDS_FULL))
        profiles = json.loads(read("data/idol_team_profiles.json"))["teams"]
        pnames = {t["name"] for t in profiles}
        for name in KIDS_FULL:
            self.assertNotIn(name, pnames, name)
        teams = json.loads(read("data/idol_teams.json"))["teams"]
        tby = {t["name"]: t for t in teams}
        # hold 행은 남아 있고 프로필·멤버는 0건(별도 프로필 생성 금지)
        for name in KIDS_FULL[1:]:
            self.assertIn(name, tby, name)
            self.assertEqual(tby[name].get("memberProfiles") or [], [], name)
        mf = json.loads(read("data/targets/missing_profiles.json"))
        holds = [i for i in mf["items"] if i["status"] == "hold_kids"]
        self.assertEqual(len(holds), mf["holdKidsCount"])
        self.assertTrue(all(i["name"] in mp.HOLD_KIDS_TEAM_NAMES for i in holds))
        self.assertTrue(all(mp.is_hold_kids(i["name"]) for i in holds))

    def test_cocotte_sora_js6_protection_kept(self):
        profiles = json.loads(read("data/idol_team_profiles.json"))["teams"]
        cocotte = next(t for t in profiles if t["name"] == "Cocotte")
        sora = next(m for m in cocotte["memberProfiles"] if m["name"] == "そら")
        self.assertEqual(sora, {"name": "そら", "nameKo": "소라",
                                "excludeFromRanking": True, "excludeFromPromotion": True})
        self.assertIn("#js6", cocotte.get("evidence", ""))
        # 팀 사진·다른 멤버는 그대로 (혼합 팀 — 팀 단위 제외 아님)
        self.assertTrue(cocotte.get("photo"))
        self.assertGreaterEqual(len(cocotte["memberProfiles"]), 3)


class EndTimeExpiryTests(unittest.TestCase):
    """P1 — 날짜가 아니라 실제 종료 시각 기준으로 만료."""

    @classmethod
    def setUpClass(cls):
        cls.page = read("idol-stay.html")
        cls.idx = card_index()
        cls.planner = json.loads(read("data/idol_planner_events.json"))
        cls.gen = datetime.datetime.fromisoformat(cls.planner["generatedAt"])

    def test_generated_at_parse(self):
        self.assertIsNotNone(self.gen.tzinfo)
        self.assertEqual(self.gen.utcoffset(), datetime.timedelta(hours=9))

    def test_no_event_already_ended_at_generation_time(self):
        """생성 시점에 종료 시각이 지난 공연은 정적 HTML·색인에 0건."""
        for row in self.idx["rows"]:
            end_at = row[13]
            self.assertTrue(end_at, row[0])
            end_dt = datetime.datetime.fromisoformat(end_at)
            self.assertGreater(end_dt, self.gen, "%s endAt=%s gen=%s" % (row[0], end_at, self.gen.isoformat()))

    def test_no_dec31_cards_except_ongoing_multiday(self):
        for row in self.idx["rows"]:
            if row[7] < self.gen.date().isoformat():
                # 어제 시작한 카드는 생성 시점(gen) 기준 아직 안 끝난 공연만 — 여러 날 공연·날짜 변경 없는 深夜(다음 날 새벽 종료) 포함
                end_at = datetime.datetime.fromisoformat(row[13])
                self.assertGreater(end_at, self.gen, row[0])
                self.assertGreaterEqual(end_at.date().isoformat(), self.gen.date().isoformat(), row[0])
        self.assertFalse(any(r[0] in ("portal-idol-4ab6803cd1", "portal-idol-194a8af0c7", "chika-cd-20261231")
                             for r in self.idx["rows"]))

    def test_static_cards_have_no_past_end_at(self):
        """인라인 카드의 data-end-at 도 생성 시점 기준 모두 미래(끝난 새벽 공연 없음)."""
        for m in re.finditer(r'<article class="ticket[^"]*"[^>]*data-end-at="([^"]+)"', self.page):
            end_dt = datetime.datetime.fromisoformat(m.group(1))
            self.assertGreater(end_dt, self.gen, m.group(1))

    def test_no_past_checkin_airbnb_links(self):
        self.assertNotIn("checkin=2026-12-31", self.page)
        for path in ROOT.glob("*.html"):
            self.assertNotIn("checkin=2026-12-31", path.read_text(encoding="utf-8"), path.name)

    def test_drop_ended_events_uses_end_time_not_date(self):
        today = datetime.date(2027, 1, 1)
        morning = {"id": "rising", "start": "2027-01-01", "end": "2027-01-01",
                   "time": "OPEN 01:45 / START 02:00", "openTime": "01:45", "startTime": "02:00"}   # 종료 05:00
        day = {"id": "day", "start": "2027-01-01", "end": "2027-01-01",
               "time": "OPEN 10:00 / START 10:30", "startTime": "10:30"}                              # 종료 12:30
        overnight = {"id": "somo", "start": "2026-12-31", "end": "2026-12-31",
                     "timeText": "OPEN 26:10 / START 26:20 / CLOSE 27:50", "startTime": "26:20",
                     "endTime": "27:50"}
        events = [morning, day, overnight]
        # 05:30 — 새벽 공연(05:00 종료)은 이미 끝, 12/31 26:20~1/1 03:50 은 끝
        kept, dropped = idol.drop_ended_events(events, today, now=datetime.datetime(2027, 1, 1, 5, 30, tzinfo=JST))
        self.assertEqual([e["id"] for e in kept], ["day"])
        self.assertEqual(dropped, 2)
        # 04:30 — 새벽 공연은 끝나기 전이라 유지
        kept2, _ = idol.drop_ended_events(events, today, now=datetime.datetime(2027, 1, 1, 4, 30, tzinfo=JST))
        self.assertEqual(sorted(e["id"] for e in kept2), ["day", "rising"])
        # 12:00 — 10:30 시작(12:30 종료)은 유지, 12:31 — 숨김
        kept3, _ = idol.drop_ended_events([day], today, now=datetime.datetime(2027, 1, 1, 12, 0, tzinfo=JST))
        self.assertEqual([e["id"] for e in kept3], ["day"])
        kept4, dropped4 = idol.drop_ended_events([day], today, now=datetime.datetime(2027, 1, 1, 12, 31, tzinfo=JST))
        self.assertEqual(kept4, [])
        self.assertEqual(dropped4, 1)

    def test_main_passes_now_to_drop_ended_events(self):
        src = read("scripts/sync_idol_stay.py")
        self.assertIn("drop_ended_events(events, today, now=now)", src)
        # 랜딩·무료 라이브·신인도 now(종료 시각)를 받는다
        self.assertIn("ended_by_now(ev, now)", read("scripts/oshiste_landing.py"))
        self.assertIn("now=now", read("scripts/oshiste_free_live.py"))
        self.assertIn("now=now", read("scripts/oshiste_rookies.py"))

    def test_landing_filter_events_respects_now(self):
        morning = {"id": "rising", "cat": "chika", "region": "osaka", "start": "2027-01-01", "end": "2027-01-01",
                   "time": "OPEN 01:45 / START 02:00", "startTime": "02:00", "artistKo": "x", "venueKo": "y"}
        page = {"match": lambda ev: ev.get("region") == "osaka"}
        now = datetime.datetime(2027, 1, 1, 9, 0, tzinfo=JST)
        self.assertEqual(landing.filter_events([morning], page, datetime.date(2027, 1, 1), now=now), [])
        early = datetime.datetime(2027, 1, 1, 4, 0, tzinfo=JST)
        self.assertEqual(len(landing.filter_events([morning], page, datetime.date(2027, 1, 1), now=early)), 1)


class AdsJaEntryTests(unittest.TestCase):
    """P1 — ads-ja.html 404 해결."""

    def test_ads_ja_exists_and_matches_generator(self):
        self.assertTrue((ROOT / "ads-ja.html").exists())
        text = read("ads-ja.html")
        self.assertEqual(text, landing.build_ads_ja_entry())
        self.assertEqual(landing.ADS_JA_FILE, "ads-ja.html")

    def test_ads_ja_is_japanese_entry_shell_redirecting_to_ads(self):
        text = read("ads-ja.html")
        head = text.split("</head>", 1)[0]
        self.assertTrue(text.startswith('<!DOCTYPE html>\n<html lang="ja" data-lang="ja">'))
        self.assertIsNone(re.search(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]", text), "한글 0건")
        self.assertIn('window.location.replace("ads.html?" + rest.join("&"))', text)
        self.assertIn('href="ads.html?lang=ja"', text)
        self.assertIn('<link rel="canonical" href="https://oshiste.com/ads.html">', head)
        self.assertIn('<meta property="og:url" content="https://oshiste.com/ads-ja.html">', head)
        self.assertIn('<meta property="og:title" content="推しステ · 広告・PR・バナー募集">', head)
        self.assertNotIn("noindex", text)
        self.assertNotIn("http-equiv", head)

    def test_ads_html_accepts_lang_ja_and_sync_hooks_ads_ja(self):
        ads = read("ads.html")
        self.assertIn("assets/lang-detect.js", ads)
        self.assertIn("OshisteLang.detect", ads)
        self.assertIn("lang !== \"ja\"", ads)
        src = read("scripts/sync_idol_stay.py")
        self.assertIn("oshiste_landing.ADS_JA_FILE", src)
        self.assertIn("oshiste_landing.build_ads_ja_entry()", src)


class DeadIdolgenbaLinkTests(unittest.TestCase):
    """P1 — 외부 확정 404 링크 정리."""

    def test_404_event_and_slug_gone_from_public_outputs(self):
        self.assertIn(DEAD_LINK_EVENT_ID, idol.DUPLICATE_EVENT_DROP_SET)
        page = read("idol-stay.html")
        self.assertNotIn(DEAD_LINK_SLUG, page)
        self.assertNotIn(DEAD_LINK_EVENT_ID, page)
        planner = read("data/idol_planner_events.json")
        self.assertNotIn(DEAD_LINK_SLUG, planner)
        self.assertNotIn(DEAD_LINK_EVENT_ID, planner)
        self.assertNotIn(DEAD_LINK_SLUG, read("data/oshiste_top10.json"))
        for path in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
            self.assertNotIn(DEAD_LINK_SLUG, path.read_text(encoding="utf-8"), path.name)
        for path in ROOT.glob("*.html"):
            self.assertNotIn(DEAD_LINK_SLUG, path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
