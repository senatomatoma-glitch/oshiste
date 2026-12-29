"""오시스테 EBiDAN NEXT 정정(2026-12-29 · 유키 #114053) 회귀 테스트.

유키 요청 #114053:
 「EBiDAN NEXT(149명)가 underground로 분류돼 있어. 스타더스트 소속 연구생이라 major가 맞아 보여.
  bioJa에 「研究生の公式サイト。ebidan.com/profiles 149名。」 문구가 그대로 들어가 있으니 다듬어 주고,
  미성년자가 섞여 있을 수 있으니 랭킹·홍보 노출은 빼 줘.」

확인 항목:
 1. 프로필·팀 행 category == major (profile · teams · 별칭 행 'Not Found'·'by standard' 상속)
 2. bioJa 문구 정리(공식 사이트 캐치프레이즈 기반 자연스러운 소개문 · ebidan.com/profiles 문구 없음) · bio 정합
 3. excludeFromRanking=true · excludeFromPromotion=true 를 프로필·팀 행·별칭 행에 적용, members 149명·target_type idol 유지
 4. 랭킹 가드(sync_member_followers.build_document · is_kpop_or_excluded_team)에서 제외
 5. promo_excluded_team_keys · build_top10_doc(TOP 10) · oshiste_rookies.collect_rookies(이달의 신인)에서 제외
 6. 공개 데이터(idol_member_followers · oshiste_top10 · idol_rookies)에 EBiDAN NEXT 없음

표준 라이브러리만 쓴다(네트워크 없음).
"""
import datetime
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402
import oshiste_rookies as rookies  # noqa: E402

NORM = idol._norm_name
JST = datetime.timezone(datetime.timedelta(hours=9))
ALIASES = ("Not Found", "by standard")


DATA_ATTRS = ("prof_doc", "teams_doc", "pby", "tby", "p", "row")


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, pby, tby


def _load():
    return _load_cached()


def _drop(cls):
    """테스트 클래스가 붙든 대용량 데이터를 다음 모듈로 넘기지 않게 놓아 준다(메모리 4GB 환경 대비)."""
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class EbidanNextProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.pby, cls.tby = _load()
        cls.p = cls.pby[NORM("EBiDAN NEXT")]
        cls.row = cls.tby[NORM("EBiDAN NEXT")]

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    # ------------------------------------------------------------ 1) category major
    def test_profile_is_major_idol_with_members_kept(self):
        p = self.p
        self.assertEqual(p.get("category"), "major")
        self.assertEqual(p.get("target_type"), "idol")
        self.assertEqual(p.get("memberCount"), 149)
        self.assertEqual(len(p.get("members") or []), 149)
        self.assertEqual(len(p.get("membersKo") or []), 149)
        self.assertIn("相場 凛星", p["members"])
        self.assertIn("米尾 賢人", p["members"])
        self.assertEqual(p.get("links"), {"official": "https://ebidan.com/", "x": "https://x.com/ebi_dan"})

    def test_team_row_is_major(self):
        row = self.row
        self.assertEqual(row.get("category"), "major")
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(len(row.get("members") or []), 149)
        self.assertIsNone(row.get("aliasOf"))
        # sync 오버라이드도 major 로 못박는다(프로필 category 가 달라져도 팀 DB 가 major)
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(NORM("EBiDAN NEXT")), "major")
        # 랭킹 tier 화이트리스트도 category=major 와 정합
        self.assertEqual(followers.tier_of("EBiDAN NEXT"), "major")

    def test_alias_rows_inherit_major_and_flags(self):
        for alias in ALIASES:
            row = self.tby[NORM(alias)]
            self.assertEqual(row.get("aliasOf"), "EBiDAN NEXT", alias)
            self.assertEqual(row.get("category"), "major", alias)
            self.assertEqual(row.get("target_type"), "idol", alias)
            self.assertIs(row.get("excludeFromRanking"), True, alias)
            self.assertIs(row.get("excludeFromPromotion"), True, alias)

    # ------------------------------------------------------------ 2) bioJa 문구 정리
    def test_bio_ja_is_natural_intro_without_raw_scrape_phrase(self):
        bio_ja = self.p.get("bioJa") or ""
        self.assertTrue(bio_ja, "bioJa empty")
        # 어색한 스크랩 문구 제거
        self.assertNotIn("ebidan.com/profiles", bio_ja)
        self.assertNotIn("公式サイト。", bio_ja)
        self.assertNotIn("の公式サイト", bio_ja)
        # 공식 캐치프레이즈(研究生) 기반 자연스러운 일본어 소개문
        self.assertIn("EBiDAN NEXT（えびだんネクスト）", bio_ja)
        self.assertIn("STARDUST PROMOTION", bio_ja)
        self.assertIn("研究生", bio_ja)
        self.assertIn("149名", bio_ja)
        # 한/일 언어 순수성(JA 에 한글 0 · KO 에 일본어 0)
        self.assertFalse(idol.has_ko(bio_ja), bio_ja)
        bio = self.p.get("bio") or ""
        self.assertTrue(bio, "bio empty")
        self.assertFalse(idol.has_ja(bio), bio)
        self.assertIn("149명", bio)
        self.assertNotIn("ebidan.com", bio)
        # evidence 도 정정 내용 반영
        ev = self.p.get("evidence") or ""
        self.assertIn("#114053", ev)
        self.assertIn("major", ev)
        self.assertIn("excludeFromRanking", ev)

    # ------------------------------------------------------------ 3) 랭킹·홍보 제외 플래그
    def test_excluded_flags_on_profile_and_team_row(self):
        for rec in (self.p, self.row):
            self.assertIs(rec.get("excludeFromRanking"), True)
            self.assertIs(rec.get("excludeFromPromotion"), True)


class EbidanNextRankingGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.pby, cls.tby = _load()
        cls.p = cls.pby[NORM("EBiDAN NEXT")]
        cls.row = cls.tby[NORM("EBiDAN NEXT")]

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_absent_from_public_ranking_data(self):
        mf = (ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8")
        for name in ("EBiDAN NEXT",) + ALIASES:
            self.assertNotIn(name, mf, name)

    def test_ranking_guard_blocks_even_if_collected(self):
        # 프로필 그대로에 가짜 memberProfiles X 결과가 들어와도 랭킹·팀 합계에 못 들어간다(이중 방어).
        team = dict(self.p)
        team["links"] = {}
        team["memberProfiles"] = [{"name": "相場 凛星", "xUrl": "https://x.com/ebidan_test"}]
        now = datetime.datetime(2026, 12, 29, 21, 0, tzinfo=JST)
        doc, stats = followers.build_document(
            {"teams": [team]}, None,
            [{"handle": "ebidan_test", "followers": 1234, "team": "EBiDAN NEXT", "name": "相場 凛星",
              "checkedAt": "2026-12-29T20:00:00+09:00"}],
            "2026-12-29", now)
        self.assertEqual(doc["members"], [])
        self.assertEqual(doc["teams"], [])
        self.assertEqual(stats["excluded"].get("kpop_guard"), 1)
        # 팀 단위 가드도 직접 확인
        self.assertTrue(followers.is_kpop_or_excluded_team(self.row))
        for alias in ALIASES:
            self.assertTrue(followers.is_kpop_or_excluded_team(self.tby[NORM(alias)]), alias)


class EbidanNextPromoExclusionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.pby, cls.tby = _load()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_promo_excluded_team_keys_contains_canon_and_aliases(self):
        keys = idol.promo_excluded_team_keys(self.teams_doc)
        for name in ("EBiDAN NEXT",) + ALIASES:
            self.assertIn(NORM(name), keys, name)
            self.assertIn(idol.top10_group_key(name), keys, name)
        # 제외 대상이 아닌 다른 신규 프로필은 남는다
        self.assertNotIn(NORM("M!LK"), keys)
        self.assertNotIn(NORM("Lienel"), keys)

    def test_excluded_from_top10_builder(self):
        keys = idol.promo_excluded_team_keys(self.teams_doc)
        today = datetime.date(2026, 12, 29)
        evs = []
        for i, name in enumerate(("EBiDAN NEXT", "Not Found", "by standard")):
            evs.append({"id": "test-ebidan-%d" % i, "artistJa": name, "artistKo": name,
                        "start": "2027-01-10", "end": "2027-01-10", "venueJa": "横浜アリーナ",
                        "venueKo": "요코하마 아레나", "region": "tokyo"})
        ctrl = {"id": "test-ctrl", "artistJa": "M!LK", "artistKo": "M!LK",
                "start": "2027-01-11", "end": "2027-01-11", "venueJa": "横浜アリーナ",
                "venueKo": "요코하마 아레나", "region": "tokyo"}
        base = idol.build_top10_doc(evs + [ctrl], today, festival_ids=set())
        self.assertEqual(sorted(e["artistJa"] for e in base["events"]), ["EBiDAN NEXT", "M!LK", "Not Found", "by standard"])
        filtered = idol.build_top10_doc(evs + [ctrl], today, festival_ids=set(), exclude_keys=keys)
        self.assertEqual([e["artistJa"] for e in filtered["events"]], ["M!LK"])
        # 공개 TOP 10 데이터에도 EBiDAN NEXT 없음
        top_txt = (ROOT / "data" / "oshiste_top10.json").read_text(encoding="utf-8")
        for name in ("EBiDAN NEXT",) + ALIASES:
            self.assertNotIn('"%s"' % name, top_txt, name)

    def test_excluded_from_rookies_builder(self):
        today = datetime.date(2026, 12, 29)
        evs = []
        for i, name in enumerate(("EBiDAN NEXT", "Not Found", "by standard")):
            evs.append({"id": "test-ebidan-debut-%d" % i, "artistJa": name + " デビューライブ",
                        "artistKo": name + " 데뷔 라이브", "start": "2027-01-12", "end": "2027-01-12",
                        "venueJa": "高田馬場BSホール", "venueKo": "다카다노바바 BS홀", "region": "tokyo",
                        "t0": "", "t1": "", "timeKo": "", "timeJa": ""})
        doc, rows = rookies.collect_rookies(evs, today, self.teams_doc, None)
        for name in ("EBiDAN NEXT",) + ALIASES:
            self.assertFalse(any(e.get("team") == name for e in rows), (name, rows))
            self.assertNotIn(name, json.dumps(doc, ensure_ascii=False), name)
        # 대조군: 제외 대상이 아닌 팀은 그대로 들어온다
        ctrl = dict(evs[0], id="test-ebidan-debut-ctrl", artistJa="SIR デビューライブ", artistKo="SIR 데뷔 라이브")
        doc2, rows2 = rookies.collect_rookies([ctrl], today, self.teams_doc, None)
        self.assertTrue(any(e.get("team") == "SIR" for e in rows2), rows2)
        # 공개 이달의 신인 데이터에도 EBiDAN NEXT 없음
        rook_txt = (ROOT / "data" / "idol_rookies.json").read_text(encoding="utf-8")
        for name in ("EBiDAN NEXT",) + ALIASES:
            self.assertNotIn(name, rook_txt, name)


if __name__ == "__main__":
    unittest.main()
