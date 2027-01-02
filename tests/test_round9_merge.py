"""오시스테 라운드9 스캔 병합(2026-12-29) 회귀 테스트.

- 비아이돌 high 212팀 artist 분리(정크 2건 제외 · 랭킹 겹침 0 · 실제 아이돌 보호)
- 별칭 high 10건(TEAM_ALIASES·프로필 aliases·AUTO_ALIAS_R4_HELD 10건 해제)
- 신규 프로필 high 3그룹(SIR·天神娘·CoCoRo学園) + 멤버 별칭 행 + 300×300 webp 사진
- 재발 방지 가드: NON_IDOL_VENUE_KEYWORDS(スタジオエコロ·STUDIO ECOLO) · 제목 "撮影会" 미차단 ·
  순수 촬영회 11건 + DJ/踊ってみた 3건 MANUAL_DROP_EVENT_IDS
- 보너스 4건: YOASOBI artist · HANA idol major · 二宮和也 category major 유지 · 晴れのち恋 bioJa 7人組 정합
- ASTROFES 2027 -OSAKA- 55팀 + 가격 보강 · lineup 30팀 하드캡 제거(LINEUP_MAX=200) 회귀

표준 라이브러리만 쓴다(네트워크 없음).
"""
import glob
import io
import json
import os
import re
import sys
import tokenize
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import idol_extra_sources as extra  # noqa: E402

NORM = idol._norm_name

JUNK = ("受付：みおり", "特になし")
HIGH10 = [
    ("こんちゃん", "MØZU"), ("たくみん", "diabell"), ("ふゆみ", "#Luvless"),
    ("み～こ", "終幕劇場"), ("めあり", "ゆるめるモ！"), ("半澤みよこ", "レプスルプス"),
    ("南歩唯", "アイビーの咲く頃に"), ("成瀬るな", "ステラリオン"), ("星奈れい", "すてねこキャッツ"),
    ("橘こよい", "4次元コンパス"),
]
HIGH10_ALIAS_ROWS = ["こんちゃん", "たくみん", "ふゆみ", "み～こ", "めあり", "半澤みよこ", "南歩唯"]
HIGH10_DROPPED_ROWS = ["成瀬るな", "星奈れい", "橘こよい"]   # 유일한 출연 공연이 촬영회 드롭 → 팀 행 소멸(별칭 정의는 유지)

REAL_IDOLS = ["EBiDAN TOKYO", "ILLIT", "HANA", "Number_i", "Aぇ! group", "Hey! Say! JUMP", "ACEes", "4EVE", "BINI",
              "DIALOGUE＋", "Lienel", "iLOUZ", "つぶつぶ★DOLL", "つぶつぶ★DOLL バンドスタイル「spinel」", "S"]

NEW3 = {
    "SIR": {
        "photo": "assets/teams/sir.webp", "members": 7, "photoSource": "official_x_avatar",
        "aliases": ["安井京香(SIR)", "島咲舞(SIR)", "高橋しよは(SIR)", "相川仁奈(SIR)", "桜ののは(SIR)", "夢乃ふう(SIR)", "星科さや(SIR)"],
    },
    "天神娘": {
        # 2026-12-30 #114992: 초등학생 5인 유닛 — 개인정보 보호 규칙으로 팀 사진(assets/teams/t7b57ba32.webp) 삭제
        "members": 5,
        "aliases": ["野々下璃子(天神娘)"],
    },
    "CoCoRo学園": {
        "photo": "assets/teams/cocoro.webp", "members": 1, "photoSource": "official_x_avatar",
        "aliases": ["白鳥さき(CoCoRo学園)"],
    },
}

DROP14 = [
    # 순수 사진 촬영회 11
    "portal-tick-7edb2b13ab", "portal-tick-fe850c10ab", "portal-tige-044d3b25b9", "portal-tige-0a81a5082f",
    "portal-tige-0f1b2a4d79", "portal-tige-317a887ed4", "portal-tige-8038640eba", "portal-tige-b9e6e96ae1",
    "portal-tige-192ff4a07c", "portal-tige-d883c1815e", "portal-tick-604e6da199",
    # 순수 클럽 DJ·踊ってみた 3
    "portal-even-b088659b37", "portal-tige-638895b2fe", "portal-tige-0f4c06243c",
]

ASTRO_MISSING25 = [
    "KAMuRO", "LΩPARA", "YOUR ADVISORY BOARD", "プラチナリボン", "matatabi", "fille mimi", "Twilight BlooM.",
    "LØISLOID", "わんだふる×ぱにっく", "ParaMilia", "Arch Angel", "CLANCROWN", "BE≠CAN", "bae<3",
    "ひろいんあっぷでーと", "狂鳴-ｷｮｳﾒｲ-", "リリシック学園", "リボンのないぷれぜんと", "スキトオルアオ", "AIWO",
    "すいーとふりる", "セツナフロート", "うぃるめり！", "berliner filling wish", "Charlotte",
]


def _load():
    return _load_cached()


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, pby, tby


class Round9ArtistSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_212_teams_artist_and_junk_excluded(self):
        r9 = list(idol.ROUND9_NON_IDOL_ARTIST)
        self.assertEqual(len(r9), 212)
        self.assertEqual(len({NORM(n) for n in r9}), 212)
        for j in JUNK:
            self.assertNotIn(j, r9, j)
            self.assertNotIn(NORM(j), idol.TEAM_TARGET_OVERRIDES, j)
        self.assertEqual(tuple(idol.ROUND9_NON_IDOL_JUNK), JUNK)
        present = [n for n in r9 if NORM(n) in self.tby]
        # 촬영회·DJ·종료 공연 드롭으로 팀 행이 사라진다(라운드10 시점 137 · 2026-12-30 11:47 CI 자동 싱크 4615cdce 롤오버 후 119)
        self.assertGreaterEqual(len(present), 115)
        for n in present:
            row = self.tby[NORM(n)]
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)

    def test_ranking_overlap_zero_and_real_idols_protected(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        r9n = {NORM(n) for n in idol.ROUND9_NON_IDOL_ARTIST}
        self.assertEqual(r9n & rank_teams, set())
        self.assertEqual(r9n & rank_member_teams, set())
        self.assertEqual(r9n & rank_member_names, set())
        for n in REAL_IDOLS:
            self.assertNotIn(NORM(n), r9n, n)
            row = self.tby.get(NORM(n))
            if row is not None:
                self.assertNotEqual(row.get("target_type"), "artist", n)

    def test_junk_and_dropped_teams_absent(self):
        for j in JUNK:
            self.assertNotIn(NORM(j), self.tby, j)
        for n in ("三森みな", "大内真佑花", "9W3R7Y", "DJ 眠眠", "重音テト"):
            self.assertNotIn(NORM(n), self.tby, n)


class Round9AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_alias_map_and_profile_aliases(self):
        for alias, canon in HIGH10:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            self.assertIn(alias, cp.get("aliases") or [], alias)

    def test_auto_alias_r4_held_released_for_ten_only(self):
        for alias, _ in HIGH10:
            self.assertNotIn(alias, idol.AUTO_ALIAS_R4_HELD, alias)
        # 라운드4 보류 중 해제하지 않은 다른 이름들은 그대로 남는다
        for keep in ("芹澤優", "あむ", "めい", "ゆら", "ReNa", "ot"):
            self.assertIn(keep, idol.AUTO_ALIAS_R4_HELD, keep)
        self.assertEqual(len(idol.AUTO_ALIAS_R4_HELD), 31)

    def test_alias_rows_linked(self):
        for alias in HIGH10_ALIAS_ROWS:
            row = self.tby.get(NORM(alias))
            if row is None:
                # 12/30 자정 롤오버로 그 별칭이 라인업에 나왔던 공연이 지나가면 별칭 행이 팀 DB에서 빠진다(半澤みよこ·南歩唯).
                # 별칭 정의는 프로필 aliases 에 유지(아래 확인) — 다시 공연 라인업에 나오면 자동 연결된다.
                canon = dict(HIGH10)[alias]
                self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
                self.assertIn(alias, self.pby[NORM(canon)].get("aliases") or [], alias)
                continue
            self.assertEqual(row.get("aliasOf"), dict(HIGH10)[alias], alias)
        # 유일한 공연이 촬영회 드롭으로 빠진 3명은 팀 행이 없다(별칭 정의는 프로필 aliases 에 남아 다음 출연 때 자동 연결).
        for alias in HIGH10_DROPPED_ROWS:
            self.assertNotIn(NORM(alias), self.tby, alias)
            canon = dict(HIGH10)[alias]
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            self.assertIn(alias, self.pby[NORM(canon)].get("aliases") or [], alias)


class Round9NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_profiles_and_rows(self):
        for name, spec in NEW3.items():
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            if "photo" in spec:
                self.assertEqual(p.get("photo"), spec["photo"], name)
                self.assertEqual(p.get("photoSource"), spec["photoSource"], name)
            else:
                # 2026-12-30 #114992: 초등학생 팀 天神娘은 사진 미노출(팀 사진·photoSource 없음)
                self.assertNotIn("photo", p, name)
                self.assertNotIn("photoSource", p, name)
                self.assertIs(p.get("hidePhotosAndMemberX"), True, name)
            self.assertEqual(len(p.get("members") or []), spec["members"], name)
            self.assertEqual(p.get("aliases"), spec["aliases"], name)
            self.assertTrue(p.get("bioJa"), name)
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            # 2027-01-02 자동싱크로 SIR 공연 1건이 새로 붙었다(eventCount 1) — 프로필 전용 팀 행도 공연이 생기면 오른다.
            self.assertLessEqual(row.get("eventCount"), 1, name)
            if "photo" in spec:
                self.assertEqual(row.get("photo"), spec["photo"], name)
            else:
                self.assertNotIn("photo", row, name)

    def test_photos_are_300_square_webp(self):
        for name, spec in NEW3.items():
            if "photo" not in spec:
                continue
            fp = ROOT / spec["photo"]
            self.assertTrue(fp.is_file(), spec["photo"])
            raw = fp.read_bytes()
            self.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", spec["photo"])
            self.assertGreater(len(raw), 1000, spec["photo"])
            # VP8 로스실 WebP 헤더: start code 9d 01 2a 뒤 16비트 리틀엔디언 가로·세로 = 300(0x012c)
            self.assertEqual(raw[12:16], b"VP8 ", spec["photo"])
            self.assertEqual(raw[23:26], b"\x9d\x01\x2a", spec["photo"])
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, spec["photo"])
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, spec["photo"])

    def test_member_alias_rows(self):
        for name, spec in NEW3.items():
            for alias in spec["aliases"]:
                row = self.tby.get(NORM(alias))
                self.assertIsNotNone(row, alias)
                self.assertEqual(row.get("aliasOf"), name, alias)


class Round9VenueGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()
        cls.portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))["events"]
        cls.planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
        cls.portal_txt = (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8")
        cls.planner_txt = (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8")

    def test_guard_keywords(self):
        self.assertEqual(tuple(idol.NON_IDOL_VENUE_KEYWORDS), ("スタジオエコロ", "STUDIO ECOLO"))
        self.assertNotIn("撮影会", idol.NON_IDOL_VENUE_KEYWORDS)

    def test_guard_drops_ecolo_venues(self):
        f = idol.is_non_idol_venue_event
        self.assertTrue(f({"venue": "スタジオエコロ"}))
        self.assertTrue(f({"venue": "スタジオエコロ(東京都大田区東糀谷5-20-15)"}))
        self.assertTrue(f({"venue": "STUDIO ECOLO 2F SKY"}))
        self.assertTrue(f({"venue": "studio　ecolo"}))
        self.assertFalse(f({"venue": "スタジオエコロ", "cat": "oshi"}))   # oshi(아티스트)는 유지

    def test_title_shashinka_is_never_guarded(self):
        f = idol.is_non_idol_venue_event
        self.assertFalse(f({"venue": "渋谷O-EAST", "title": "新春撮影会&チェキ会"}))
        self.assertFalse(f({"venue": "某ライブハウス", "artist": "撮影会イベント"}))
        kept = [e for e in self.portal if "撮影会" in ((e.get("artist") or "") + (e.get("title") or ""))]
        self.assertGreaterEqual(len(kept), 5)   # 실제 아이돌 사진회·체키회 제목은 계속 남는다

    def test_no_ecolo_venues_left_in_public_data(self):
        self.assertEqual([e for e in self.portal if idol.is_non_idol_venue_event(e)], [])
        self.assertEqual([e for e in self.planner if idol.is_non_idol_venue_event(e)], [])
        self.assertNotIn("スタジオエコロ", self.portal_txt)
        self.assertNotIn("STUDIO ECOLO", self.planner_txt)

    def test_manual_drop_14_absent(self):
        for eid in DROP14:
            self.assertIn(eid, idol.MANUAL_DROP_EVENT_IDS, eid)
            self.assertNotIn(eid, self.portal_txt, eid)
            self.assertNotIn(eid, self.planner_txt, eid)
        self.assertEqual([e for e in self.portal if e.get("id") in DROP14], [])
        self.assertEqual([e for e in self.planner if e.get("id") in DROP14], [])


class Round9BonusFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_yoasobi_artist(self):
        row = self.tby[NORM("YOASOBI")]
        self.assertEqual((row.get("target_type"), row.get("category")), ("artist", "artist"))

    def test_hana_idol_major(self):
        row = self.tby[NORM("HANA")]
        self.assertEqual((row.get("target_type"), row.get("category")), ("idol", "major"))

    def test_ninomiya_artist_excluded_114357(self):
        # 2026-12-30 세나님 지시 #114357 — 아라시 해체 후 솔로 가수·배우 → idol·major 에서 artist 로 정정, 랭킹 제외.
        row = self.tby[NORM("二宮和也")]
        self.assertEqual(row.get("target_type"), "artist")
        self.assertEqual(row.get("category"), "artist")
        self.assertIs(row.get("excludeFromRanking"), True)

    def test_harenochikoi_bioja_matches_members(self):
        p = self.pby[NORM("晴れのち恋")]
        self.assertEqual(len(p["members"]), 7)
        self.assertEqual(len(p["membersKo"]), 7)
        self.assertEqual(len(p["memberProfiles"]), 7)
        self.assertIn("7人組", p["bioJa"])
        self.assertEqual(p["members"][:2], ["久白れん", "陽向れお"])
        for nm in ("らす", "橘颯祈", "一ノ瀬みなと", "山本すなお", "天翔そら"):
            self.assertIn(nm, p["members"])
        self.assertEqual(self.tby[NORM("晴れのち恋")].get("members"), p["members"])
        bad = []
        for row in self.prof_doc["teams"]:
            m = re.search(r"(\d+)人組", row.get("bioJa") or "")
            if m and row.get("members") is not None and len(row["members"]) != int(m.group(1)):
                bad.append((row["name"], m.group(0), len(row["members"])))
        self.assertEqual([b for b in bad if b[0] not in ("Atelier Palette", "織原レイ", "宮原梓")], [])  # 織原レイ·宮原梓 = 유닛·그룹 겸활 서술(솔로 프로필 · 2027-01-03 숨은 대어 배치2)


class Round9CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_team_counts_and_coverage(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["category"]["artist"], sum(1 for t in teams if t.get("category") == "artist"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드9: 아이돌 커버리지 77.50% → 82%대(80% 돌파). 자동싱크 변동을 감안해 하한만 확인한다.
        # 2026-12-29 라운드10: 604adc0 라인업 절단 확장 반영 자동싱크(d3b3129)로 분모가 4,234(idol)로 커져
        #   커버리지 69.91% → 라운드10 병합 뒤 72.60%(2,973/4,095). 확장 전 분모(3,417) 기준으로는 86.07%.
        self.assertGreater(pct, 70.0, (len(covered), len(idol_teams), pct))
        self.assertLess(len(idol_teams) - len(covered), 1300)
        alias_rows = [t for t in teams if t.get("aliasOf")]
        direct = [t for t in teams if not t.get("aliasOf") and NORM(t["name"]) in self.pby]
        self.assertGreater((len(direct) + len(alias_rows)) / float(len(teams)), 0.55)


class Round9AstrofesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))["events"]
        cls.planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
        cls.curated = json.loads((ROOT / "data" / "idol_events.json").read_text(encoding="utf-8"))["events"]

    def test_portal_astrofes_lineup_55_and_price(self):
        ev = [e for e in self.portal if e.get("id") == "portal-tick-79adf683fc"][0]
        self.assertEqual(len(ev["lineup"]), 55)
        self.assertEqual(ev["lineup"][0], "MAPA")
        self.assertEqual(ev["lineup"][-1], "Charlotte")
        for n in ASTRO_MISSING25:
            self.assertIn(n, ev["lineup"], n)
        self.assertEqual(len(set(ev["lineup"])), 55)
        self.assertIn("¥4,500", ev["price"])
        self.assertIn("¥5,500", ev["price"])
        self.assertIn("1D", ev["price"])
        self.assertEqual(ev.get("walkIn"), "ok")
        self.assertIn("5,500", ev.get("walkInNoteKo", ""))

    def test_curated_and_planner_astrofes(self):
        ev = [e for e in self.curated if e.get("id") == "chika-astrofes-20270131"][0]
        self.assertEqual(len(ev["lineup"]), 55)
        self.assertIn("当日 ¥5,500", ev["price"])
        self.assertIn("当日 ¥5,500", ev["price_ja"])
        pe = [e for e in self.planner if e.get("id") == "chika-astrofes-20270131"][0]
        self.assertEqual(pe.get("priceJpy"), 4500)
        self.assertEqual(pe.get("walkIn"), "ok")
        self.assertIn("5,500", pe.get("walkInNoteKo", ""))
        # planner 색인은 모든 이벤트에 lineup 필드를 두지 않는다(경량 색인 스키마) — 카드 본문은 별도 청크 HTML.
        self.assertEqual(sum(1 for e in self.planner if "lineup" in e), 0)

    def test_card_html_contains_all_55(self):
        blob = ""
        for f in sorted(glob.glob(str(ROOT / "data" / "idol_stay_events_chunk_*.json"))):
            d = json.loads(Path(f).read_text(encoding="utf-8"))
            for h in d.get("html") or []:
                if "ASTROFES" in h and "KAMuRO" in h:
                    blob = h
                    break
            if blob:
                break
        self.assertTrue(blob)
        self.assertIn("Charlotte", blob)


class Round9LineupCapTests(unittest.TestCase):
    """lineup 30팀 하드캡 재도입 방지 — 라운드9(ASTROFES 55팀 절단) 회귀."""

    def test_lineup_max_constant(self):
        self.assertEqual(extra.LINEUP_MAX, 200)
        self.assertEqual(idol.LINEUP_MAX, 200)
        self.assertGreaterEqual(extra.LINEUP_MAX, 120)

    def test_no_small_numeric_lineup_slices_in_collectors(self):
        pat = re.compile(r"\[\s*:\s*(\d{1,3})\s*\]")
        offenders = []
        for rel in ("scripts/idol_extra_sources.py", "scripts/sync_idol_stay.py"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            # 주석(COMMENT)·문자열(STRING) 토큰은 코드가 아니므로 제외
            pieces = []
            for tok in tokenize.generate_tokens(io.StringIO(src).readline):
                if tok.type in (tokenize.COMMENT, tokenize.STRING, tokenize.NL, tokenize.NEWLINE):
                    pieces.append(" ")
                else:
                    pieces.append(tok.string)
            code = " ".join(pieces)
            for m in pat.finditer(code):
                n = int(m.group(1))
                if n <= 100:
                    ctx = code[max(0, m.start() - 60):m.end() + 10]
                    if re.search(r"lineup|performers|actors|tags|names|performer", ctx, re.I):
                        offenders.append((rel, n, ctx.strip()))
        self.assertEqual(offenders, [])

    def test_portal_to_event_keeps_55_lineup(self):
        names = ["MAPA", "FOKALITE"] + ["チーム%d" % i for i in range(52)] + ["Charlotte"]
        self.assertEqual(len(names), 55)
        rec = {"source": "ticketdive", "date": "2027-01-31", "detailUrl": "https://ticketdive.com/event/x",
               "title": "ASTROFES", "venue": "心斎橋JANUS", "lineup": names}
        ev = idol._portal_to_event(rec)
        self.assertEqual(len(ev["lineup"]), 55)
        self.assertEqual(ev["lineup"][-1], "Charlotte")

    def test_idolgenba_detail_lineup_keeps_55(self):
        perf = [{"@type": "MusicGroup", "name": "チーム%d" % i} for i in range(55)]
        html = '<script type="application/ld+json">' + json.dumps(
            {"@type": "MusicEvent", "performer": perf}, ensure_ascii=False) + "</script>"
        names = extra.parse_idolgenba_detail_lineup(html)
        self.assertEqual(len(names), 55)
        self.assertEqual(names[-1], "チーム54")


if __name__ == "__main__":
    unittest.main()
