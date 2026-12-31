"""오시스테 EBiDAN NEXT 정정(2026-12-29 · 유키 #114053) + 미성년 멤버 기준 갱신(2026-12-30 · #114969·#114992) 회귀 테스트.

2026-12-29 유키 요청 #114053:
 「EBiDAN NEXT(149명)가 underground로 분류돼 있어. 스타더스트 소속 연구생이라 major가 맞아 보여.
  미성년자가 섞여 있을 수 있으니 랭킹·홍보 노출은 빼 줘.」

2026-12-30 세나님 지시 #114969·#114992 (미성년 멤버 기준 갱신 — 이 파일의 핵심):
 · 중학생 이상(2026年度 기준 2014-04-01 이전 출생)은 랭킹·홍보에 모두 올린다 → 팀 단위 플래그 해제.
 · 초등학생(2014-04-02 이후 출생)만 멤버 개인(memberProfiles)에 excludeFromRanking·excludeFromPromotion=true,
   사진·개인 X 링크 없음.
 · 공식 https://ebidan.com/profiles 149명 전원의 생년월일 확인 → 초등학생 22명 / 중학생 이상 127명.

확인 항목:
 1. 프로필·팀 행 category == major (profile · teams · 별칭 행 'Not Found'·'by standard' 상속)
 2. bioJa 문구 정리 · evidence 정합
 3. 팀 단위 excludeFromRanking·excludeFromPromotion 해제 · 초등학생 22명만 개인 플래그(사진·xUrl 없음)
 4. 랭킹 가드: 초등학생 멤버는 결과가 와도 제외, 중학생 이상 멤버는 포함
 5. 홍보: EBiDAN NEXT 는 더 이상 홍보 제외가 아니다(TOP 10 · 이달의 신인 후보) · 초등학생 팀(天神娘·BABY HEART)은 계속 제외
 6. privacyNotice(JA/KO) — 초등학생 멤버가 1명 이상 있는 팀의 모달 보호 안내 문구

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
PT_JA = "小学生メンバーのプライバシー保護のため、メンバー個人の写真とXリンクは掲載していません。"
PT_KO = "초등학생 멤버의 개인정보 보호를 위해 멤버 개인의 사진과 X 링크는 싣지 않습니다."

ELEMENTARY = ("橘 留加", "二宮 一樹", "蛯原 颯樹", "榊原 優悟", "有泉 律", "神本 恵眞", "許田 結斗",
              "城山 奏", "千葉 悠斗", "吉澤 レイン", "佐藤 想", "安東 勇弥", "森口 智仁", "穴山 和空",
              "平山 湊斗", "石井 秀明", "矢野原 圭吾", "永山 賢", "石山 颯透", "小野 颯斗",
              "丸山 レオン", "杉﨑 奏仁")
MIDDLE_PLUS_SAMPLES = ("相場 凛星", "蒼井 凱斗", "米尾 賢人", "知念英和")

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

    def test_alias_rows_inherit_major_and_privacy_notice(self):
        for alias in ALIASES:
            row = self.tby[NORM(alias)]
            self.assertEqual(row.get("aliasOf"), "EBiDAN NEXT", alias)
            self.assertEqual(row.get("category"), "major", alias)
            self.assertEqual(row.get("target_type"), "idol", alias)
            # 2026-12-30 #114969: 팀 단위 제외 플래그 해제 → 별칭 행에도 없다
            self.assertIsNot(row.get("excludeFromRanking"), True, alias)
            self.assertIsNot(row.get("excludeFromPromotion"), True, alias)
            # 초등학생 멤버가 있는 팀 → 별칭 행 모달에도 보호 안내 문구
            self.assertEqual((row.get("privacyNotice") or {}).get("ja"), PT_JA, alias)
            self.assertEqual((row.get("privacyNotice") or {}).get("ko"), PT_KO, alias)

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
        self.assertIn("#114969", ev)
        self.assertIn("major", ev)
        self.assertIn("excludeFromRanking", ev)

    # ------------------------------------------------------------ 3) 미성년 멤버 기준(#114969)
    def test_team_level_flags_released(self):
        for rec in (self.p, self.row):
            self.assertIsNot(rec.get("excludeFromRanking"), True)
            self.assertIsNot(rec.get("excludeFromPromotion"), True)
            # 혼합 팀은 팀 단위 사진·X 일괄 숨김 아님(초등학생 멤버 개인에게만 적용)
            self.assertIsNot(rec.get("hidePhotosAndMemberX"), True)

    def test_elementary_members_flagged_and_middle_school_released(self):
        for rec in (self.p, self.row):
            mps = {m["name"]: m for m in rec.get("memberProfiles") or []}
            self.assertEqual(len(mps), 149)
            self.assertEqual(set(mps), set(self.p["members"]))
            for nm in ELEMENTARY:
                self.assertIs(mps[nm].get("excludeFromRanking"), True, nm)
                self.assertIs(mps[nm].get("excludeFromPromotion"), True, nm)
                self.assertNotIn("photo", mps[nm], nm)
                self.assertNotIn("xUrl", mps[nm], nm)
            flagged = [n for n, m in mps.items() if m.get("excludeFromRanking") is True]
            self.assertEqual(len(flagged), 22)
            for nm in MIDDLE_PLUS_SAMPLES:
                self.assertIsNot(mps[nm].get("excludeFromRanking"), True, nm)
                self.assertIsNot(mps[nm].get("excludeFromPromotion"), True, nm)
                self.assertIn(nm, mps)
            # 공식 프로필에서 확인한 초등학생 22명 외에 플래그된 멤버가 없다
            self.assertEqual(set(flagged), set(ELEMENTARY))

    def test_privacy_notice_text(self):
        pn = self.p.get("privacyNotice") or {}
        self.assertEqual(pn.get("ja"), PT_JA)
        self.assertEqual(pn.get("ko"), PT_KO)
        self.assertEqual((self.row.get("privacyNotice") or {}).get("ja"), PT_JA)
        self.assertEqual((self.row.get("privacyNotice") or {}).get("ko"), PT_KO)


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
        # 팔로워 수집 전이라 공개 랭킹 데이터에는 EBiDAN NEXT 가 없다(팀·별칭).
        mf = (ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8")
        for name in ("EBiDAN NEXT",) + ALIASES:
            self.assertNotIn(name, mf, name)

    def test_team_is_no_longer_team_level_excluded(self):
        self.assertFalse(followers.is_kpop_or_excluded_team(self.p))
        self.assertFalse(followers.is_kpop_or_excluded_team(self.row))
        for alias in ALIASES:
            self.assertFalse(followers.is_kpop_or_excluded_team(self.tby[NORM(alias)]), alias)

    def test_ranking_guard_blocks_elementary_member_only(self):
        # 초등학생 멤버(橘 留加)는 결과가 와도 제외, 중학생 이상 멤버(相場 凛星)는 들어간다(개인 단위 가드).
        team = json.loads(json.dumps(self.p))
        team["links"] = {}
        by_name = {m["name"]: m for m in team["memberProfiles"]}
        by_name["橘 留加"]["xUrl"] = "https://x.com/ebidan_elem_test"      # 초등학생 플래그 유지
        by_name["相場 凛星"]["xUrl"] = "https://x.com/ebidan_mid_test"
        now = datetime.datetime(2026, 12, 30, 21, 0, tzinfo=JST)
        doc, stats = followers.build_document(
            {"teams": [team]}, None,
            [{"handle": "ebidan_elem_test", "followers": 1234, "team": "EBiDAN NEXT", "name": "橘 留加",
              "checkedAt": "2026-12-30T20:00:00+09:00"},
             {"handle": "ebidan_mid_test", "followers": 4321, "team": "EBiDAN NEXT", "name": "相場 凛星",
              "checkedAt": "2026-12-30T20:00:00+09:00"}],
            "2026-12-30", now)
        self.assertEqual([m["name"] for m in doc["members"]], ["相場 凛星"])
        self.assertEqual(doc["members"][0]["followers"], 4321)
        self.assertEqual(stats["excluded"].get("kpop_guard"), 1)
        self.assertEqual(len(doc["teams"]), 1)
        self.assertEqual(doc["teams"][0]["followersSum"], 4321)
        self.assertEqual(doc["teams"][0]["countedMembers"], 1)


class EbidanNextPromoReleasedTests(unittest.TestCase):
    """2026-12-30 #114969: EBiDAN NEXT 는 중학생 이상 멤버가 있어 홍보 대상으로 되돌린다(초등학생 팀은 계속 제외)."""

    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.pby, cls.tby = _load()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_promo_excluded_team_keys_no_longer_contains_ebidan(self):
        keys = idol.promo_excluded_team_keys(self.teams_doc)
        for name in ("EBiDAN NEXT",) + ALIASES:
            self.assertNotIn(NORM(name), keys, name)
            self.assertNotIn(idol.top10_group_key(name), keys, name)
        # 초등학생 팀(天神娘·BABY HEART)은 계속 홍보 제외
        for name in ("天神娘", "BABY HEART", "野々下璃子(天神娘)"):
            self.assertIn(NORM(name), keys, name)

    def test_top10_builder_now_includes_ebidan(self):
        keys = idol.promo_excluded_team_keys(self.teams_doc)
        today = datetime.date(2026, 12, 30)
        evs = []
        for i, name in enumerate(("EBiDAN NEXT", "Not Found", "by standard")):
            evs.append({"id": "test-ebidan-%d" % i, "artistJa": name, "artistKo": name,
                        "start": "2027-01-10", "end": "2027-01-10", "venueJa": "横浜アリーナ",
                        "venueKo": "요코하마 아레나", "region": "tokyo"})
        ctrl = {"id": "test-ctrl", "artistJa": "M!LK", "artistKo": "M!LK",
                "start": "2027-01-11", "end": "2027-01-11", "venueJa": "横浜アリーナ",
                "venueKo": "요코하마 아레나", "region": "tokyo"}
        docs = idol.build_top10_doc(evs + [ctrl], today, festival_ids=set(), exclude_keys=keys)
        names = {e["artistJa"] for e in docs["events"]}
        self.assertIn("EBiDAN NEXT", names)
        self.assertIn("M!LK", names)

    def test_rookies_builder_now_includes_ebidan(self):
        today = datetime.date(2026, 12, 30)
        ev = {"id": "test-ebidan-debut-0", "artistJa": "EBiDAN NEXT デビューライブ",
              "artistKo": "EBiDAN NEXT 데뷔 라이브", "start": "2027-01-12", "end": "2027-01-12",
              "venueJa": "高田馬場BSホール", "venueKo": "다카다노바바 BS홀", "region": "tokyo",
              "t0": "", "t1": "", "timeKo": "", "timeJa": ""}
        doc, rows = rookies.collect_rookies([ev], today, self.teams_doc, None)
        self.assertTrue(any(e.get("team") == "EBiDAN NEXT" for e in rows), rows)
        # 대조군: 초등학생 팀 BABY HEART 는 계속 빠진다
        bh = dict(ev, id="test-babyheart-debut", artistJa="BABY HEART デビューライブ",
                  artistKo="BABY HEART 데뷔 라이브")
        doc2, rows2 = rookies.collect_rookies([bh], today, self.teams_doc, None)
        self.assertFalse(any(e.get("team") == "BABY HEART" for e in rows2), rows2)


if __name__ == "__main__":
    unittest.main()
