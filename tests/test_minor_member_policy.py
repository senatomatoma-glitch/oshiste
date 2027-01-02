"""오시스테 미성년 멤버 기준(#114969) · 초등학생 개인정보 보호(#114992) 회귀 테스트 — 2026-12-30.

세나님 지시:
 · 중학생 이상(2026年度 기준 2014-04-01 이전 출생) 멤버는 랭킹·홍보에 모두 올린다.
 · 초등학생(2014-04-02 이후 출생)은 랭킹·홍보에서 계속 제외(개인 단위 플래그) · 사진·개인 X 링크 비노출.
 · 초등학생 그룹 天神娘 · BABY HEART 는 팀 단위 제외 유지 + 팀 사진·멤버 사진·멤버 X 링크 제거 + 모달 보호 안내.
 · 혼합 팀 ハロプロ研修生 · EBiDAN NEXT 는 팀 단위 플래그 해제, 초등학생 멤버 개인만 제외 + 모달 보호 안내.

확인 범위: 데이터(프로필·팀 행·별칭 행·랭킹·홍보) · sync 코드 · team-card.js/css · 문서.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import json
import re
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402
import oshiste_rookies as rookies  # noqa: E402

NORM = idol._norm_name
PT_JA = "小学生メンバーのプライバシー保護のため、写真とメンバーのXリンクは掲載していません。"
PT_MIX_JA = "小学生メンバーのプライバシー保護のため、メンバー個人の写真とXリンクは掲載していません。"
PT_KO = "초등학생 멤버의 개인정보 보호를 위해 사진과 멤버 X 링크는 싣지 않습니다."
PT_MIX_KO = "초등학생 멤버의 개인정보 보호를 위해 멤버 개인의 사진과 X 링크는 싣지 않습니다."

# 2026-12-30 공식 프로필 생년월일 기준 (2014-04-01 이전 = 중학생 이상 / 2014-04-02 이후 = 초등학생)
HALO_ELEMENTARY = ("染谷彩良", "樋口愛海", "大野愛莉", "宮﨑理帆", "田村梛々",
                   "長井莉依那", "坂田しおり", "佐藤絢音", "苅部咲良", "佐伯詩春")
HALO_MIDDLE_PLUS = ("吉田光里", "鈴木琴美", "斎藤ゆり夏", "山本はな", "服部琉愛",
                    "坂本葵花", "青木優奈", "岸田桃果", "根本花凛")
EBIDAN_ELEMENTARY = ("橘 留加", "二宮 一樹", "蛯原 颯樹", "榊原 優悟", "有泉 律", "神本 恵眞", "許田 結斗",
                     "城山 奏", "千葉 悠斗", "吉澤 レイン", "佐藤 想", "安東 勇弥", "森口 智仁", "穴山 和空",
                     "平山 湊斗", "石井 秀明", "矢野原 圭吾", "永山 賢", "石山 颯透", "小野 颯斗",
                     "丸山 レオン", "杉﨑 奏仁")
TENJIN_MEMBERS = ("小島かえで", "野々下璃子", "宮嶌ひな", "渚ここな", "はなぱんまん")
BABY_MEMBERS = ("みゆ", "ゆら", "ゆいか", "ゆあ")

DATA_ATTRS = ("prof_doc", "teams_doc", "pby", "tby", "mf")


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, pby, tby, mf


def _load():
    return _load_cached()


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class MinorPolicyDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.pby, cls.tby, cls.mf = _load()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    # ------------------------------------------------ ハロプロ研修生 (혼합 · 19명)
    def test_halopro_team_flags_released_member_flags_individual(self):
        for rec in (self.pby[NORM("ハロプロ研修生")], self.tby[NORM("ハロプロ研修生")]):
            self.assertIsNot(rec.get("excludeFromRanking"), True)
            self.assertIsNot(rec.get("excludeFromPromotion"), True)
            mps = {m["name"]: m for m in rec.get("memberProfiles") or []}
            self.assertEqual(len(mps), 19)
            flagged = {n for n, m in mps.items() if m.get("excludeFromRanking") is True}
            self.assertEqual(flagged, set(HALO_ELEMENTARY))
            for nm in HALO_ELEMENTARY:
                self.assertIs(mps[nm].get("excludeFromPromotion"), True, nm)
                self.assertNotIn("photo", mps[nm], nm)
                self.assertNotIn("xUrl", mps[nm], nm)
            for nm in HALO_MIDDLE_PLUS:
                self.assertIsNot(mps[nm].get("excludeFromRanking"), True, nm)
                self.assertIsNot(mps[nm].get("excludeFromPromotion"), True, nm)
            # 초등학생 멤버가 1명 이상 → 모달 보호 안내 문구(혼합 팀: 멤버 개인 사진·X 문구, 2026-12-31 정정)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ja"), PT_MIX_JA)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ko"), PT_MIX_KO)
            self.assertIsNot(rec.get("hidePhotosAndMemberX"), True)

    def test_halopro_evidence_records_birthdates_and_sources(self):
        ev = self.pby[NORM("ハロプロ研修生")].get("evidence") or ""
        self.assertIn("#114969", ev)
        self.assertIn("helloproject.com/helloprokenshusei", ev)
        for b in ("2014-04-01", "2014-04-02"):
            self.assertIn(b, ev)   # 학년 경계 기준
        self.assertIn("중학생 이상 9명", ev)
        self.assertIn("초등학생 10명", ev)
        # 초등학생 개인정보 보호 — 공개 evidence 에는 초등학생 개별 생년월일·명단을 적지 않는다
        self.assertNotIn("2014-05-13", ev)   # 宮﨑理帆
        self.assertNotIn("2015-03-27", ev)   # 佐伯詩春
        self.assertNotIn("染谷彩良", ev)

    # ------------------------------------------------ EBiDAN NEXT (혼합 · 149명)
    def test_ebidan_team_flags_released_member_flags_individual(self):
        for rec in (self.pby[NORM("EBiDAN NEXT")], self.tby[NORM("EBiDAN NEXT")]):
            self.assertIsNot(rec.get("excludeFromRanking"), True)
            self.assertIsNot(rec.get("excludeFromPromotion"), True)
            mps = {m["name"]: m for m in rec.get("memberProfiles") or []}
            self.assertEqual(len(mps), 149)
            flagged = {n for n, m in mps.items() if m.get("excludeFromRanking") is True}
            self.assertEqual(flagged, set(EBIDAN_ELEMENTARY))
            self.assertEqual(len(flagged), 22)
            for nm in EBIDAN_ELEMENTARY:
                self.assertIs(mps[nm].get("excludeFromPromotion"), True, nm)
                self.assertNotIn("photo", mps[nm], nm)
                self.assertNotIn("xUrl", mps[nm], nm)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ja"), PT_MIX_JA)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ko"), PT_MIX_KO)
        ev = self.pby[NORM("EBiDAN NEXT")].get("evidence") or ""
        self.assertIn("ebidan.com/profiles", ev)
        self.assertIn("#114992", ev)
        self.assertIn("127명은 중학생 이상", ev)
        self.assertIn("22명은 초등학생", ev)
        # 초등학생 개별 생년월일은 공개 evidence 에 적지 않는다
        self.assertNotIn("2014-08-01", ev)
        self.assertNotIn("2017-12-21", ev)

    # ------------------------------------------------ 天神娘 (초등학생 팀 전체)
    def test_tenjinmusume_privacy_protection(self):
        p = self.pby[NORM("天神娘")]
        row = self.tby[NORM("天神娘")]
        alias_row = self.tby[NORM("野々下璃子(天神娘)")]
        for rec in (p, row):
            self.assertIs(rec.get("excludeFromRanking"), True)
            self.assertIs(rec.get("excludeFromPromotion"), True)
            self.assertIs(rec.get("hidePhotosAndMemberX"), True)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ja"), PT_JA)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ko"), PT_KO)
            # 팀 사진·사진 출처 제거
            self.assertNotIn("photo", rec)
            self.assertNotIn("photoSource", rec)
            self.assertNotIn("photoSourceUrl", rec)
            mps = rec.get("memberProfiles") or []
            self.assertEqual([m["name"] for m in mps], list(TENJIN_MEMBERS))
            for m in mps:
                self.assertIs(m.get("excludeFromRanking"), True, m["name"])
                self.assertIs(m.get("excludeFromPromotion"), True, m["name"])
                self.assertNotIn("photo", m)
                self.assertNotIn("xUrl", m)
        # 별칭 행에도 같은 보호 필드가 복사된다
        self.assertEqual(alias_row.get("aliasOf"), "天神娘")
        self.assertIs(alias_row.get("excludeFromRanking"), True)
        self.assertIs(alias_row.get("excludeFromPromotion"), True)
        self.assertIs(alias_row.get("hidePhotosAndMemberX"), True)
        self.assertEqual((alias_row.get("privacyNotice") or {}).get("ja"), PT_JA)

    def test_tenjinmusume_photo_asset_deleted_and_unreferenced(self):
        self.assertFalse((ROOT / "assets" / "teams" / "t7b57ba32.webp").exists(), "天神娘 팀 사진 파일은 삭제돼야 한다")
        for fn in ("data/idol_team_profiles.json", "data/idol_teams.json"):
            txt = (ROOT / fn).read_text(encoding="utf-8")
            self.assertNotIn("t7b57ba32", txt, fn)

    # ------------------------------------------------ BABY HEART (초등학생 팀 전체)
    def test_baby_heart_privacy_protection(self):
        p = self.pby[NORM("BABY HEART")]
        row = self.tby[NORM("BABY HEART")]
        for rec in (p, row):
            self.assertIs(rec.get("excludeFromRanking"), True)
            self.assertIs(rec.get("excludeFromPromotion"), True)
            self.assertIs(rec.get("hidePhotosAndMemberX"), True)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ja"), PT_JA)
            self.assertEqual((rec.get("privacyNotice") or {}).get("ko"), PT_KO)
            self.assertNotIn("photo", rec)
            mps = rec.get("memberProfiles") or []
            self.assertEqual([m["name"] for m in mps], list(BABY_MEMBERS))
            for m in mps:
                self.assertIs(m.get("excludeFromRanking"), True, m["name"])
                self.assertIs(m.get("excludeFromPromotion"), True, m["name"])
                self.assertNotIn("xUrl", m)
                self.assertNotIn("photo", m)
        # 멤버 개인 X 링크(4건) 제거 · 학교 공식 X(links.x)는 팀 공식 링크로 유지
        self.assertEqual((p.get("links") or {}).get("x"), "https://x.com/TOPMODELSCHOOL2")
        self.assertNotIn("miyuyun2424", json.dumps(p, ensure_ascii=False))
        self.assertNotIn("y_u_r_a1118", json.dumps(p, ensure_ascii=False))

    # ------------------------------------------------ 랭킹 · 홍보 가드
    def test_ranking_guard_team_and_member_level(self):
        # 초등학생 팀: 팀 단위 가드
        self.assertTrue(followers.is_kpop_or_excluded_team(self.tby[NORM("天神娘")]))
        self.assertTrue(followers.is_kpop_or_excluded_team(self.tby[NORM("BABY HEART")]))
        self.assertTrue(followers.is_kpop_or_excluded_team(self.tby[NORM("野々下璃子(天神娘)")]))
        # 혼합 팀: 팀 단위 가드 해제 · 초등학생 멤버만 개인 가드
        for name in ("ハロプロ研修生", "EBiDAN NEXT"):
            self.assertFalse(followers.is_kpop_or_excluded_team(self.tby[NORM(name)]), name)
            p = self.pby[NORM(name)]
            by = {m["name"]: m for m in p["memberProfiles"]}
            if name == "ハロプロ研修生":
                self.assertTrue(followers.is_excluded_member(by["染谷彩良"]))
                self.assertFalse(followers.is_excluded_member(by["服部琉愛"]))
            else:
                self.assertTrue(followers.is_excluded_member(by["橘 留加"]))
                self.assertFalse(followers.is_excluded_member(by["相場 凛星"]))

    def test_promo_excluded_team_keys(self):
        keys = idol.promo_excluded_team_keys(self.teams_doc)
        for name in ("天神娘", "野々下璃子(天神娘)", "BABY HEART"):
            self.assertIn(NORM(name), keys, name)
        for name in ("ハロプロ研修生", "EBiDAN NEXT", "Not Found", "by standard"):
            self.assertNotIn(NORM(name), keys, name)

        # ハロプロ研修生도 이제 홍보(TOP 10 · 이달의 신인) 후보다
        import datetime
        today = datetime.date(2026, 12, 30)
        ev = {"id": "test-halo-top10", "artistJa": "ハロプロ研修生", "artistKo": "하로푸로연수생",
              "start": "2027-01-20", "end": "2027-01-20", "venueJa": "横浜アリーナ",
              "venueKo": "요코하마 아레나", "region": "tokyo"}
        doc = idol.build_top10_doc([ev], today, festival_ids=set(), exclude_keys=keys)
        self.assertIn("ハロプロ研修生", [e["artistJa"] for e in doc["events"]])
        bh = dict(ev, id="test-bh-top10", artistJa="BABY HEART", artistKo="BABY HEART")
        doc2 = idol.build_top10_doc([bh], today, festival_ids=set(), exclude_keys=keys)
        self.assertEqual(doc2["events"], [])
        debut = {"id": "test-bh-debut", "artistJa": "BABY HEART デビューライブ",
                 "artistKo": "BABY HEART 데뷔 라이브", "start": "2027-01-21", "end": "2027-01-21",
                 "venueJa": "高田馬場BSホール", "venueKo": "다카다노바바 BS홀", "region": "tokyo",
                 "t0": "", "t1": "", "timeKo": "", "timeJa": ""}
        _doc, rows = rookies.collect_rookies([debut], today, self.teams_doc, None)
        self.assertFalse(any(e.get("team") == "BABY HEART" for e in rows), rows)

    def test_ranking_public_data_and_coverage(self):
        s = json.dumps(self.mf, ensure_ascii=False)
        for name in ("天神娘", "BABY HEART", "ハロプロ研修生", "EBiDAN NEXT"):
            self.assertNotIn(name, s, name)
        for nm in list(HALO_ELEMENTARY) + list(EBIDAN_ELEMENTARY):
            self.assertNotIn(nm, s, nm)
        total_profiles = sum(len(t.get("memberProfiles") or []) for t in self.prof_doc["teams"])
        self.assertEqual(self.mf["coverage"]["totalMembers"], total_profiles)
        self.assertEqual(self.mf["counts"]["totalMembers"], total_profiles)
        live.assert_member_followers_invariants(self)
        self.assertAlmostEqual(self.mf["coverage"]["ratio"],
                               round(self.mf["coverage"]["collected"] / float(total_profiles), 4), places=4)

    # ------------------------------------------------ sync 코드 · 문서 · 자산
    def test_sync_code_preserves_member_and_alias_privacy_fields(self):
        self.assertIn("privacyNotice", idol.TEAM_OPTIONAL_FIELDS)
        self.assertIn("hidePhotosAndMemberX", idol.TEAM_OPTIONAL_FIELDS)
        cleaned = idol._clean_member_profiles([
            {"name": "초등생", "excludeFromRanking": True, "excludeFromPromotion": True},
            {"name": "중학생", "xUrl": "https://x.com/ok_member"},
        ])
        self.assertIs(cleaned[0].get("excludeFromRanking"), True)
        self.assertIs(cleaned[0].get("excludeFromPromotion"), True)
        self.assertIsNot(cleaned[1].get("excludeFromPromotion"), True)
        src = (ROOT / "scripts" / "sync_idol_stay.py").read_text(encoding="utf-8")
        # 별칭 행에 hidePhotosAndMemberX · privacyNotice 복사
        self.assertIn('prof.get("hidePhotosAndMemberX") is True', src)
        self.assertIn('prof.get("privacyNotice")', src)

    def test_policy_doc_and_team_card_assets(self):
        doc = (ROOT / "docs" / "minor-member-policy.md").read_text(encoding="utf-8")
        for needle in ("#114969", "#114992", PT_JA, PT_KO, "hidePhotosAndMemberX", "privacyNotice"):
            self.assertIn(needle, doc)
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        for needle in (PT_JA, PT_KO, "tc-privacy-notice", "privacyNoticeText", "hidePhotosAndMemberX",
                       "data-privacy-notice"):
            self.assertIn(needle, js)
        css = (ROOT / "assets" / "team-card.css").read_text(encoding="utf-8")
        self.assertIn(".tc-privacy-notice", css)
        # 캐시 버스터: 템플릿·페이지·랭킹 모두 ≥ 20261230a
        for fn in ("config/idol_stay_template.html", "idol-stay.html", "ranking.html"):
            html = (ROOT / fn).read_text(encoding="utf-8")
            js_v = re.search(r"assets/team-card\.js\?v=([\w-]+)", html)
            css_v = re.search(r"assets/team-card\.css\?v=([\w-]+)", html)
            self.assertTrue(js_v and css_v, fn)
            self.assertGreaterEqual(js_v.group(1), "20261230a", fn)
            self.assertGreaterEqual(css_v.group(1), "20261230a", fn)


if __name__ == "__main__":
    unittest.main()
