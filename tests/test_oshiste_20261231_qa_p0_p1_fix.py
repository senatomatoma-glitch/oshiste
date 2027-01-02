"""2026-12-31 새벽 QA/QC P0·P1 수정 검증 — 아카네 Part C(접수 큐 132행) · 유키 QA(접수 큐 128행) · 아이미 Part B(미성년·주니어 보호) · 세나님 추가(ちとせよしの TikTok).

- 아카네 Part C P0: 심야(자정 넘김) 공연 시각 정정(SOMO 27:50 · PinkySpice 오프회 28:30 · COUNTDOWN LIVE 24:30),
  CreAto 출연진 오기 1쌍 · 나고야 행사 오기 1쌍 · 비입장권(모금/특전企划) 카드 3장 제거.
- 아카네 Part C P1: Klook 제휴 링크 7개(404 5 + 잘못된 도시 2) → 실제 열리는 도시 페이지(destination)로 교체.
- 유키 R128: 도쿄 12/31 地下 동일 공연 중복 11쌍 제거 + 회장 영문/일문 별칭 자동 dedupe · 紫桜倖那 evidence 의 금지 출처 idol-report.com 제거.
- 아이미 Part B: 미성년·주니어 보호 누락 30팀에 보호 플래그 3종·사진/멤버 X 비노출 · SUGAR MINE 공식 링크 제거 · 랭킹 제외.
- 세나님 추가: あまいものつめあわせ ちとせよしの TikTok(@chitose_yoshino · 306,383) 반영 → 멤버 SNS 합계 1,025,915→1,332,298.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sync_idol_stay as idol  # noqa: E402
import oshiste_event_patches as patches  # noqa: E402


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


PROTECTED_30 = (
    "CHEERFUL", "メトロポリス", "PAZ", "SUGAR MINE", "sasanqua(船橋)", "月城みつき", "BISCUIT",
    "DIANNAプロジェクト東京練習生", "PINKY ROCKETS", "PUTIFULL", "caSTORY研究生", "まあちゃん8歳", "めんたい娘",
    "スプラウト学園", "みずいろ(スプラウト学園)", "∀-Chu☆", "ひなぴ", "一ノ瀬ゆな", "宮澤舞雪", "小雛いろは",
    "月咲らん", "RAD SUPERIORS", "Sakura Bloom Superiors", "シロスペ(white superiors)", "Airi（あいり）",
    "とうまくるみ", "真白モカ(ハイシーユース)", "虹花まる(ハイシーユース)", "青空ちなつ", "ハイシーユース",
)
PROTECTED_ALIAS_NAMES = (
    "マチカネアオイ(ハイシーユース)", "華山結名(ハイシーユース)", "まあちゃん8歳+虹花まる(ハイシーユース)",
    "ハイシーユース(ハイシー練習生)", "久保田もも(ハイシーユース)", "桜乃いち葉(ハイシーユース)",
)
# 2026-12-31 유키 R128 ② — 도쿄 12/31 地下 동일 공연 중복 11쌍에서 뺀 쪽 (정본은 티켓 판매처 공식 정보가 풍부한 행).
YUUKI_DROP_IDS = (
    "portal-idol-1475a36f7d", "portal-even-427088b745", "portal-idol-e0824e11ee", "portal-idol-998f5e02fa",
    "portal-idol-a0b5c278c6", "portal-idol-90651c7f11", "portal-idol-3994c96e60", "portal-idol-6fd124e2be",
    "portal-even-fc23b2ca23", "portal-idol-754baaa077", "portal-idol-91d21fd4a5", "portal-idol-ad52489959",
)
YUUKI_KEEP_IDS = (
    # 2026-12-31 13:05 실제 자동싱크에서 TicketDive 검색 캐시가 갱신돼 같은 공연(シュレーディンガーの犬『Metaphysics』 12/31 16:00
    #  渋谷ストリームホール)의 TicketDive 행 portal-tick-1083f62431 이 새로 들어왔고, 별칭 중복 정리(dedupe_alias_duplicate_events —
    #  티켓 링크가 있는 쪽 유지)로 Eventernote 행 portal-even-6590e89c2c 이 빠졌다 → 정본은 TicketDive 행.
    "portal-tick-68e457095f", "portal-tick-7cc7ef79f7", "portal-idol-00e74c1b61", "portal-tick-1083f62431",
    "portal-live-8ab5962925", "portal-idol-1a3c9d998b", "portal-live-01a4095fa4", "portal-tick-3c5bff8733",
    "portal-idol-4891134421", "portal-idol-d1dd763d93", "portal-idol-500ddccff9",
)
# 아카네 Part C — 잘못된 쪽(오기·비입장권)으로 빼는 카드와 정본.
AKANE_DROP_IDS = (
    "portal-live-860d19ed78", "portal-live-61a3390a83", "portal-live-eee105b3cd",  # 비입장권 3장
    "auto-creato-22347",      # CreAto 출연진 오기 (제목이 SCRAMBLE SMILE 로 틀림)
    "portal-idol-d7dfe0e74d",  # 나고야 행사 오기 (자동 수집 · NAGOYA JAMIN · START 16:20)
    "portal-idol-5eb750ecc7",  # 1/4 루이드天国 중복
)
AKANE_KEEP_IDS = ("portal-idol-d7800d8896", "portal-idol-744ddef877", "portal-idol-ef2e7333c3")


class YuukiDuplicateFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = _load("data/idol_planner_events.json")
        cls.by = {e["id"]: e for e in cls.doc["events"]}

    def test_drop_ids_are_in_duplicate_drop_set_and_absent(self):
        for i in YUUKI_DROP_IDS + AKANE_DROP_IDS:
            self.assertIn(i, idol.DUPLICATE_EVENT_DROP_SET | idol.NON_ADMISSION_DROP_IDS, i)
            self.assertNotIn(i, self.by, i)
        # 2026-12-31 공연의 KEEP 행은 자정 롤오버(2027-01-01)로 공개 일정에서 빠질 수 있다 — 드롭 목록에는 없고, 남아 있으면 그대로 유지.
        for i in YUUKI_KEEP_IDS + AKANE_KEEP_IDS:
            self.assertNotIn(i, idol.DUPLICATE_EVENT_DROP_SET | idol.NON_ADMISSION_DROP_IDS, i)

    def test_venue_alias_normalizes_english_and_japanese(self):
        self.assertEqual(idol.venue_alias_key("渋谷duo MUSIC EXCHANGE"), idol.venue_alias_key("duo MUSIC EXCHANGE"))
        self.assertEqual(idol.venue_alias_key("秋葉原TwinBox AKIHABARA"), idol.venue_alias_key("TwinBoxAKIHABARA"))
        self.assertEqual(idol.venue_alias_key("渋谷clubasia"), idol.venue_alias_key("clubasia(クラブエイジア)"))
        self.assertEqual(idol.venue_alias_key("渋谷LOFT HEAVEN"), idol.venue_alias_key("LOFT HEAVEN(ロフトヘヴン)"))
        self.assertNotEqual(idol.venue_alias_key("渋谷duo MUSIC EXCHANGE"), idol.venue_alias_key("大塚FUTURE:"))

    def test_alias_dedupe_keeps_one_card_and_never_merges_different_times(self):
        base = {"start": "2026-12-31", "end": "2026-12-31", "artistJa": "テスト公演", "artistKo": "테스트"}
        a = dict(base, id="a", venueJa="渋谷duo MUSIC EXCHANGE", t0="19:00", ticketUrl="")
        b = dict(base, id="b", venueJa="duo MUSIC EXCHANGE", t0="19:00", ticketUrl="https://ticketdive.com/event/x")
        kept, dropped = idol.dedupe_alias_duplicate_events([a, b])
        self.assertEqual(len(kept), 1)
        self.assertEqual(dropped, ["a"])  # 티켓 링크가 있는 쪽(b)을 남긴다
        # 둘 다 시각이 있고 서로 다르면 다른 회차 — 둘 다 유지
        c = dict(base, id="c", venueJa="渋谷duo MUSIC EXCHANGE", t0="13:00")
        d = dict(base, id="d", venueJa="duo MUSIC EXCHANGE", t0="19:00")
        kept2, dropped2 = idol.dedupe_alias_duplicate_events([c, d])
        self.assertEqual(len(kept2), 2)
        self.assertEqual(dropped2, [])

    def test_planner_has_no_alias_duplicate_left(self):
        # 남은 일정 전체를 같은 규칙으로 다시 훑어도 별칭 중복이 0 이어야 한다(재발 방지 회귀).
        _, dropped = idol.dedupe_alias_duplicate_events(self.doc["events"])
        self.assertEqual(dropped, [])

    def test_124_ruido_duplicate_removed(self):
        ruido = [e for e in self.doc["events"] if e["start"] == "2027-01-04" and "ルイード天国" in e["artistJa"]]
        self.assertEqual([e["id"] for e in ruido], ["portal-idol-ef2e7333c3"])
        self.assertEqual(ruido[0]["endTime"] if "endTime" in ruido[0] else ruido[0]["t1"], "21:05")


class AkanePartCFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = _load("data/idol_planner_events.json")
        cls.by = {e["id"]: e for e in cls.doc["events"]}

    def test_somo_end_time_official(self):
        # 1/1 새벽 공연 — 2027-01-02 오전 싱크에서 종료 시각이 지나 공개 목록(planner)에서 빠졌다.
        # 공식 종료 시각 패치(endTime 27:50)는 상수로 남아 있고, 시간 고정으로 1/2 03:50 JST 종료였음을 확인한다.
        self.assertNotIn("portal-idol-f4560e74e9", self.by)
        patch = patches.EVENT_FIELD_PATCHES["portal-idol-f4560e74e9"]
        self.assertEqual(patch["endTime"], "27:50")
        self.assertEqual(patch["timeText"], "OPEN 26:10 / START 26:20 / CLOSE 27:50")
        ev = {"id": "portal-idol-f4560e74e9", "start": "2027-01-01", "end": "2027-01-01",
              "timeText": patch["timeText"], "endTime": patch["endTime"]}
        self.assertEqual(idol.oshiste_event_end.effective_end_iso(ev), "2027-01-02T03:50+09:00")

    def test_pinkyspice_offkai_and_countdown_end_times(self):
        # 1/1 새벽 오프회 — 공개 목록에서 빠진 뒤에도 공식 패치(endTime 28:30)는 남아 있다(OPEN 26:50 / START 27:00).
        self.assertNotIn("portal-idol-3445c76f76", self.by)
        patch = patches.EVENT_FIELD_PATCHES["portal-idol-3445c76f76"]
        self.assertEqual(patch["endTime"], "28:30")
        self.assertEqual(patch["timeText"], "OPEN 26:50 / START 27:00 / CLOSE 28:30")
        # 12/31 카운트다운 행(portal-idol-cbb55d2595)은 2027-01-01 롤오버로 공개 일정에서 빠졌다.
        self.assertNotIn("portal-idol-cbb55d2595", self.by)

    def test_creato_wrong_row_replaced_by_official(self):
        if "portal-idol-d7800d8896" not in self.by:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        e = self.by["portal-idol-d7800d8896"]
        self.assertIn("Hey!Mommy!", e["artistJa"])
        self.assertNotIn("SCRAMBLE", e["artistJa"])
        self.assertEqual(e["ticketUrl"], "https://tiget.net/events/545223")
        self.assertEqual(e["priceJpy"], 1000)
        # 같은 CreAto 15:30 에 출연진이 틀린 SCRAMBLE SMILE 카드가 남아 있지 않는다
        # (별개의 SCRAMBLE SMILE 11:30 공연 portal-idol-a3a038bcd2 은 정상 유지)
        bad = [x for x in self.doc["events"] if x["start"] == "2026-12-31" and "CreAto" in x["venueJa"]
               and "SCRAMBLE" in x["artistJa"] and x["t0"] == "15:30"]
        self.assertEqual(bad, [])
        self.assertIn("portal-idol-a3a038bcd2", self.by)

    def test_nagoya_event_official(self):
        e = self.by["portal-idol-744ddef877"]
        self.assertEqual(e["artistJa"], "IDOL♡PARTY")
        self.assertEqual(e["venueJa"], "NAGOYA JAMMIN'")
        self.assertEqual((e["t0"], e["t1"]), ("12:50", "14:50"))
        self.assertEqual(e["ticketUrl"], "https://ticketdive.com/event/ip0103")
        self.assertEqual(e["priceJpy"], 1500)
        self.assertIn("IDOL♡PARTY", e["artistKo"] + e["artistJa"])
        patch = idol.EVENT_FIELD_PATCHES["portal-idol-744ddef877"]
        self.assertEqual(len(patch["lineup"]), 17)
        self.assertEqual(patch["lineup"][0], "Lollipop♡CHU")

    def test_metaphysics_venue_and_ticket(self):
        # 2026-12-31 13:05 자동싱크 뒤 정본은 TicketDive 행 portal-tick-1083f62431 (Eventernote 행은 별칭 중복 정리로 빠짐).
        if "portal-tick-1083f62431" not in self.by:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        e = self.by["portal-tick-1083f62431"]
        self.assertEqual(e["venueJa"], "渋谷ストリームホール")
        self.assertEqual(e["ticketUrl"], "https://ticketdive.com/event/Metaphysics")
        self.assertEqual(e["t0"], "16:00")

    def test_non_admission_cards_dropped_and_rule_blocks_future(self):
        dropped_ids = (
            "portal-live-860d19ed78", "portal-live-61a3390a83", "portal-live-eee105b3cd",
            "portal-live-70638ff809", "portal-live-83ad9bb9d9", "portal-live-f113eed246",
            "portal-live-6d236e94c4", "portal-live-fcb6e830c8",
        )
        for i in dropped_ids:
            self.assertNotIn(i, self.by, i)
        # 규칙 단위 회귀 — LivePocket 모금/토토칼초/특전企划 카드는 다시 들어와도 빠진다
        sample = [
            {"id": "x1", "artistJa": "誰か 生誕祭カンパ", "detailUrl": "https://livepocket.jp/e/abc"},
            {"id": "x2", "artistJa": "推しと迎春 トトカルチョ", "detailUrl": "https://livepocket.jp/e/def"},
            {"id": "x3", "artistJa": "入場特典企画", "detailUrl": "https://livepocket.jp/e/ghi"},
            {"id": "x4", "artistJa": "普通のライブ", "detailUrl": "https://livepocket.jp/e/jkl"},
            {"id": "x5", "artistJa": "カンパ", "detailUrl": "https://ticketdive.com/event/zzz"},  # LivePocket 외는 건드리지 않음
        ]
        kept, dropped = idol.drop_non_admission_events(sample)
        self.assertEqual(dropped, 3)
        self.assertEqual([e["id"] for e in kept], ["x4", "x5"])
        # 실제 라이브 데이터에도 비입장권 카드 0건
        _, dropped_live = idol.drop_non_admission_events(self.doc["events"])
        self.assertEqual(dropped_live, 0)


class KlookLinkFixTests(unittest.TestCase):
    # 2026-12-31 브라우저·web_fetch 로 실제 HTTP 200 확인한 Klook 도시 페이지(모두 /destination/ 경로)
    VERIFIED = {
        "https://www.klook.com/ko/activity/599-kansai-airport-namba-train-ticket-osaka/",
        "https://www.klook.com/ja/destination/c29-osaka/4-transport/",
        "https://www.klook.com/ko/japan-rail/kansai-airport-station/29-osaka/",
        "https://www.klook.com/ja/japan-rail/kansai-airport-station/29-osaka/",
        "https://www.klook.com/ko/destination/c29-osaka/3-hotel/",
        "https://www.klook.com/ja/destination/c29-osaka/3-hotel/",
        "https://www.klook.com/ko/destination/c28-tokyo/3-hotel/",
        "https://www.klook.com/ja/destination/c28-tokyo/3-hotel/",
        "https://www.klook.com/ko/destination/c29-osaka/4-transport/",
    }

    def _klook_targets(self):
        from urllib.parse import unquote, urlparse, parse_qs
        out = []
        for strip in idol.AFF_STRIPS.values():
            for key, _cls, _label, ko, ja in strip["links"]:
                for url in (ko, ja):
                    if "klook.com" in url:
                        q = parse_qs(urlparse(url).query)
                        out.append((key, unquote(q["u"][0])))
        return out

    def test_every_klook_link_targets_verified_destination(self):
        targets = self._klook_targets()
        self.assertEqual(len(targets), 10)  # 라피트 KO/JA·하루카 KO/JA·오사카 호텔 KO/JA·도쿄 호텔 KO/JA·오사카 교통 KO/JA = 10
        for key, target in targets:
            self.assertIn(target, self.VERIFIED, (key, target))

    def test_no_broken_legacy_klook_paths(self):
        targets = {t for _, t in self._klook_targets()}
        broken = (
            "https://www.klook.com/ja/activity/599-kansai-airport-namba-train-ticket-osaka/",  # JA 404
            "https://www.klook.com/ko/hotels/city/28-osaka/",  # 도쿄 호텔로 잘못 연결
            "https://www.klook.com/ja/hotels/city/28-osaka/",  # 404
            "https://www.klook.com/ko/hotels/city/26-tokyo/",  # 404
            "https://www.klook.com/ja/hotels/city/26-tokyo/",  # 404
            "https://www.klook.com/ko/city/28-osaka-things-to-do/cate/1-transport/",  # 404
            "https://www.klook.com/ja/city/28-osaka-things-to-do/cate/1-transport/",  # 404
        )
        for b in broken:
            self.assertNotIn(b, targets, b)

    def test_page_keeps_tp_media_wrapper_and_ja_pairs(self):
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        self.assertIn("klook.com%2Fko%2Fdestination%2Fc29-osaka%2F3-hotel", page)
        self.assertIn("klook.com%2Fja%2Fdestination%2Fc28-tokyo%2F3-hotel", page)
        self.assertIn("klook.com%2Fja%2Fdestination%2Fc29-osaka%2F4-transport", page)
        self.assertNotIn("klook.com%2Fko%2Fhotels%2Fcity%2F28-osaka", page)
        self.assertEqual(page.count("marker=810526"), 15)


class ForbiddenSourceTests(unittest.TestCase):
    def test_shioyukina_evidence_has_no_idol_report(self):
        prof = _load("data/idol_team_profiles.json")["teams"]
        row = [t for t in prof if "紫桜倖那" in t["name"]]
        self.assertEqual(len(row), 1)
        ev = row[0].get("evidence") or ""
        self.assertNotIn("idol-report", ev)
        self.assertIn("x.com/siou0103", ev)
        self.assertNotIn("idol-report", json.dumps(row[0], ensure_ascii=False))

    def test_no_idol_report_in_public_data(self):
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json",
                    "data/idol_planner_events.json", "data/idol_member_sns.json", "data/idol_sns_totals.json"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("idol-report.com", text, rel)


class MinorProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles = _load("data/idol_team_profiles.json")["teams"]
        cls.pby = {t["name"]: t for t in cls.profiles}
        cls.teams = _load("data/idol_teams.json")["teams"]
        cls.tby = {t["name"]: t for t in cls.teams}

    def test_all_30_protected_teams_have_three_flags_and_no_photo_or_member_x(self):
        for name in PROTECTED_30:
            p = self.pby.get(name)
            self.assertIsNotNone(p, name)
            for flag in ("hidePhotosAndMemberX", "excludeFromRanking", "excludeFromPromotion"):
                self.assertIs(p.get(flag), True, (name, flag))
            self.assertTrue(p.get("privacyNotice"), name)
            for k in ("photo", "photoSource", "photoSourceUrl", "photoOriginalUrl", "photoCredit", "photoLicense"):
                self.assertNotIn(k, p, (name, k))
            for m in p.get("memberProfiles") or []:
                for k in ("photo", "xUrl", "tiktokUrl", "instagramUrl"):
                    self.assertNotIn(k, m, (name, m.get("name"), k))
                self.assertIs(m.get("excludeFromRanking"), True, (name, m.get("name")))
                self.assertIs(m.get("excludeFromPromotion"), True, (name, m.get("name")))

    def test_derived_alias_rows_inherit_protection(self):
        for nm in PROTECTED_ALIAS_NAMES:
            t = self.tby.get(nm)
            self.assertIsNotNone(t, nm)
            self.assertIs(t.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(t.get("excludeFromRanking"), True, nm)
            self.assertIs(t.get("excludeFromPromotion"), True, nm)
            self.assertIsNone(t.get("photo"), nm)

    def test_sugar_mine_official_link_removed(self):
        p = self.pby["SUGAR MINE"]
        self.assertNotIn("real-asset", json.dumps(p.get("links") or {}, ensure_ascii=False))
        self.assertNotIn("real-asset", json.dumps(self.tby["SUGAR MINE"], ensure_ascii=False))

    def test_namesake_members_in_other_teams_also_protected(self):
        for team, member in (("BAD IVY", "ひなぴ"), ("purette", "一ノ瀬ゆな"), ("おのまとペッペ共和国", "月城みつき")):
            p = self.pby[team]
            m = [x for x in p["memberProfiles"] if x.get("name") == member][0]
            for k in ("photo", "xUrl", "tiktokUrl", "instagramUrl"):
                self.assertNotIn(k, m, (team, member, k))
            self.assertIs(m.get("excludeFromRanking"), True)
            self.assertIs(m.get("excludeFromPromotion"), True)

    def test_ranking_and_sns_data_have_zero_protected_exposure(self):
        mf = _load("data/idol_member_followers.json")
        rank_teams = {t["name"] for t in mf["teams"]}
        for name in PROTECTED_30:
            self.assertNotIn(name, rank_teams, name)
        # 랭킹 멤버 중 보호 팀 소속 or 보호 멤버 핸들 0건
        protected_handles = set()
        for name in PROTECTED_30:
            for m in self.pby[name].get("memberProfiles") or []:
                xu = m.get("xUrl")
                if xu:
                    protected_handles.add(xu.rstrip("/").split("/")[-1].lower())
        handles = {m["handle"].lower() for m in mf["members"]}
        self.assertEqual(protected_handles & handles, set())
        # 이름이 같은 다른 팀 멤버(히나피 BAD IVY 등)도 이번에 보호돼 빠졌다
        self.assertNotIn("hinapi_badivy", handles)
        self.assertNotIn("yuna_purette", handles)
        self.assertNotIn("mitsuki_0207_", handles)
        # SNS 합계(그룹) 에서도 보호 5팀 제외
        st = {t["name"] for t in _load("data/idol_sns_totals.json")["teams"]}
        for name in ("CHEERFUL", "SUGAR MINE", "PINKY ROCKETS", "caSTORY研究生", "ハイシーユース"):
            self.assertNotIn(name, st, name)
        # 멤버 SNS 합계에서도 보호 팀 멤버 핸들 0건
        ms = _load("data/idol_member_sns.json")
        mhandles = {m["handle"].lower() for m in ms["members"]}
        self.assertEqual(protected_handles & mhandles, set())
        self.assertEqual(ms["counts"]["members"], len(ms["members"]))
        self.assertEqual(ms["counts"]["members"], mf["counts"]["members"])

    def test_generated_team_rows_carry_flags_without_photo(self):
        for name in PROTECTED_30:
            t = self.tby.get(name)
            if t is None:
                # 팀 DB 표시명이 다른 경우(PINKY ROCKETS → PinkyRockets 등)는 별칭으로 확인
                alt = [x for x in self.teams if x.get("aliasOf") == name
                       or x["name"].replace(" ", "").upper() == name.replace(" ", "").upper()]
                self.assertTrue(alt, name)
                t = alt[0]
            self.assertIs(t.get("hidePhotosAndMemberX"), True, name)
            self.assertIs(t.get("excludeFromRanking"), True, name)
            self.assertIs(t.get("excludeFromPromotion"), True, name)
            self.assertIsNone(t.get("photo"), name)
            for m in t.get("memberProfiles") or []:
                self.assertNotIn("photo", m, (name, m.get("name")))
                self.assertNotIn("xUrl", m, (name, m.get("name")))


class ChitoseTikTokAdditionTests(unittest.TestCase):
    def test_profile_and_teams_have_tiktok_url(self):
        prof = _load("data/idol_team_profiles.json")["teams"]
        p = [t for t in prof if t["name"] == "あまいものつめあわせ"][0]
        m = [x for x in p["memberProfiles"] if x.get("name") == "ちとせよしの"][0]
        self.assertEqual(m.get("tiktokUrl"), "https://www.tiktok.com/@chitose_yoshino")
        self.assertEqual(m.get("xUrl"), "https://x.com/chitose_yoshino")
        t = [x for x in _load("data/idol_teams.json")["teams"] if x["name"] == "あまいものつめあわせ"][0]
        tm = [x for x in t["memberProfiles"] if x.get("name") == "ちとせよしの"][0]
        self.assertEqual(tm.get("tiktokUrl"), "https://www.tiktok.com/@chitose_yoshino")

    def test_member_sns_total_reflects_tiktok_306383(self):
        ms = _load("data/idol_member_sns.json")
        m = [x for x in ms["members"] if x["handle"] == "chitose_yoshino"][0]
        for k in ("x", "instagram", "tiktok"):
            self.assertIsInstance(m[k], int, k)
            self.assertGreater(m[k], 0, k)
        self.assertEqual(m["total"], m["x"] + m["instagram"] + m["tiktok"])
        self.assertEqual(m["platforms"], ["x", "instagram", "tiktok"])
        self.assertEqual(m["badge"], "X+IG+TT")
        self.assertEqual(m["uncollected"], [])
        # 멤버 SNS 합계 문서는 X 팔로워 랭킹(idol_member_followers) 순서·rank 를 그대로 따른다(total 정렬이 아니다)
        mf = _load("data/idol_member_followers.json")
        self.assertEqual([x["handle"] for x in ms["members"]], [x["handle"].lower() for x in mf["members"]])
        self.assertEqual([x["rank"] for x in ms["members"]], [x["rank"] for x in mf["members"]])
        self.assertEqual(ms["counts"]["tiktok"], sum(1 for x in ms["members"] if x.get("tiktok") is not None))
        self.assertEqual(ms["sources"]["tiktok"]["manualAdds"][0]["handle"], "chitose_yoshino")


if __name__ == "__main__":
    unittest.main()
