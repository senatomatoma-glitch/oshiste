"""오시스테 유키 1/4(월) 팔로워 조회 전 memberProfiles·X·天神娘 제외 보완(2026-12-29) 회귀 테스트.

유키 요청 #113668:
 1. SIR 7명 memberProfiles(개인 X·사진) 보강 — 공식 사이트·공식 X 바이오·X 프로필 일치
 2. 椿あやね(솔로) memberProfiles — 팀 links.x(@ayane_tty)와 본인 X
 3. 晴れのち恋 나머지 5명 개인 X 추가(라스·橘颯祈·一ノ瀬みなと·山本すなお·天翔そら) + 7명 사진
    · CoCoRo学園 白鳥さき는 개인 X 미확인 → 추측으로 넣지 않음
 4. HANA(7명)·二宮和也(major idol) 멤버·X·공식 링크·사진 보강 + HANA 별칭 연결
 5. 天神娘(초등학생 5인 유닛) 랭킹·홍보 제외 마킹 + 랭킹 가드·TOP 10/이달의 신인 필터

표준 라이브러리만 쓴다(네트워크·Pillow 없음).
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

SIR7 = [
    ("安井京香", "930_kyoka"),
    ("島咲舞", "_xOzebraOx_"),
    ("高橋しよは", "shiyoha_448"),
    ("相川仁奈", "Niina_0212"),
    ("桜ののは", "sakuranonoha"),
    ("夢乃ふう", "fuchan__0"),
    ("星科さや", "saya_SIR777"),
]
HAREKOI7 = [
    ("久白れん", "ren_harekoi"),
    ("陽向れお", "reo_harekoi"),
    ("らす", "rasu_harekoi"),
    ("橘颯祈", "soki_harekoi"),
    ("一ノ瀬みなと", "minato_harekoi"),
    ("山本すなお", "sunao_harekoi"),
    ("天翔そら", "sora_harekoi"),
]
HANA7 = ["CHIKA", "NAOKO", "JISOO", "YURI", "MOMOKA", "KOHARU", "MAHINA"]
NEW_PHOTOS = (
    ["assets/teams/sir-m%d.webp" % i for i in range(1, 8)]
    + ["assets/teams/t7c216939-m1.webp"]
    + ["assets/teams/t3c8e77cc-m%d.webp" % i for i in range(1, 8)]
    + ["assets/teams/hana.webp"] + ["assets/teams/hana-m%d.webp" % i for i in range(1, 8)]
    + ["assets/teams/ninomiya-kazunari.webp", "assets/teams/ninomiya-kazunari-m1.webp"]
)


def _load():
    return _load_cached()


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    pby = {p["name"]: p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(t["name"], t)
    return prof_doc, teams_doc, mf, pby, tby


def _assert_webp_300(tc, rel):
    fp = ROOT / rel
    tc.assertTrue(fp.is_file(), rel)
    raw = fp.read_bytes()
    tc.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", rel)
    tc.assertGreater(len(raw), 1000, rel)
    tc.assertEqual(raw[12:16], b"VP8 ", rel)
    tc.assertEqual(raw[23:26], b"\x9d\x01\x2a", rel)
    tc.assertEqual(int.from_bytes(raw[26:28], "little"), 300, rel)
    tc.assertEqual(int.from_bytes(raw[28:30], "little"), 300, rel)


class Yuki14MemberProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    # ---------------------------------------------------------------- 1) SIR
    def test_sir_seven_member_profiles(self):
        p = self.pby["SIR"]
        mp = p.get("memberProfiles") or []
        self.assertEqual([m["name"] for m in mp], [n for n, _ in SIR7])
        self.assertEqual(p.get("members"), [n for n, _ in SIR7])
        for m, (name, handle) in zip(mp, SIR7):
            self.assertEqual(m.get("xUrl"), "https://x.com/" + handle, name)
            self.assertTrue(m.get("nameKo"), name)
            self.assertTrue((m.get("photo") or "").startswith("assets/teams/sir-m"), name)
            _assert_webp_300(self, m["photo"])
        # 팀 데이터에도 그대로 실려야 한다
        row = self.tby["SIR"]
        self.assertEqual([m.get("xUrl") for m in row.get("memberProfiles") or []],
                         ["https://x.com/" + h for _, h in SIR7])

    # ---------------------------------------------------------------- 2) 椿あやね
    def test_ayane_solo_member_profile(self):
        p = self.pby["椿あやね"]
        self.assertEqual(p.get("members"), ["椿あやね"])
        self.assertEqual(p.get("membersKo"), ["츠바키 아야네"])
        self.assertEqual(p.get("memberCount"), 1)
        mp = p.get("memberProfiles") or []
        self.assertEqual(len(mp), 1)
        self.assertEqual(mp[0].get("xUrl"), "https://x.com/ayane_tty")
        self.assertEqual(mp[0].get("name"), "椿あやね")
        _assert_webp_300(self, mp[0]["photo"])
        row = self.tby["椿あやね"]
        self.assertEqual(len(row.get("memberProfiles") or []), 1)
        self.assertEqual(row["memberProfiles"][0].get("xUrl"), "https://x.com/ayane_tty")

    # ---------------------------------------------------------------- 3) 晴れのち恋
    def test_harekoi_seven_member_x_and_photos(self):
        p = self.pby["晴れのち恋"]
        mp = p.get("memberProfiles") or []
        self.assertEqual([m["name"] for m in mp], [n for n, _ in HAREKOI7])
        for m, (name, handle) in zip(mp, HAREKOI7):
            self.assertEqual(m.get("xUrl"), "https://x.com/" + handle, name)
            _assert_webp_300(self, m["photo"])
        row = self.tby["晴れのち恋"]
        self.assertEqual([m.get("xUrl") for m in row.get("memberProfiles") or []],
                         ["https://x.com/" + h for _, h in HAREKOI7])
        for m in row.get("memberProfiles") or []:
            _assert_webp_300(self, m["photo"])

    def test_cocoro_shiratori_no_guessed_x(self):
        # 白鳥さき 개인 X 는 공식 출처에서 확인되지 않아 memberProfiles/xUrl 을 넣지 않는다(공식 X 는 팀 링크뿐).
        p = self.pby["CoCoRo学園"]
        self.assertEqual(p.get("links", {}).get("x"), "https://x.com/cocorogakuen")
        self.assertFalse(p.get("memberProfiles") or [])
        row = self.tby["CoCoRo学園"]
        self.assertFalse(row.get("memberProfiles") or [])
        self.assertNotIn("白鳥さき", json.dumps(row.get("memberProfiles") or [], ensure_ascii=False))
        self.assertIn("白鳥さき（ふるり）", p.get("members") or [])

    # ---------------------------------------------------------------- 4) HANA · 二宮和也
    def test_hana_profile_and_team_row(self):
        p = self.pby["HANA"]
        self.assertEqual(p.get("target_type"), "idol")
        self.assertEqual(p.get("category"), "major")
        self.assertEqual(p.get("gender"), "female")
        self.assertEqual(p.get("members"), HANA7)
        self.assertEqual(len(p.get("membersKo") or []), 7)
        self.assertEqual(p.get("memberCount"), 7)
        self.assertEqual(p.get("links", {}).get("x"), "https://x.com/HANA__BRAVE")
        self.assertEqual(p.get("links", {}).get("official"), "https://hana.b-rave.tokyo/")
        mp = p.get("memberProfiles") or []
        self.assertEqual([m["name"] for m in mp], HANA7)
        for m in mp:
            self.assertNotIn("xUrl", m)   # 공식 X 가 개인 X 없음(2026-08-03)을 명시 — 추측 금지
            _assert_webp_300(self, m["photo"])
        _assert_webp_300(self, p["photo"])
        self.assertIn("HANA(B-RAVE所属ガールズグループ)", p.get("aliases") or [])
        row = self.tby["HANA"]
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(row.get("category"), "major")
        self.assertEqual(row.get("members"), HANA7)
        self.assertEqual(row.get("links", {}).get("x"), "https://x.com/HANA__BRAVE")
        self.assertEqual(len(row.get("memberProfiles") or []), 7)
        alias_row = self.tby["HANA(B-RAVE所属ガールズグループ)"]
        self.assertEqual(alias_row.get("aliasOf"), "HANA")

    def test_ninomiya_profile_and_team_row(self):
        p = self.pby["二宮和也"]
        # 2026-12-30 #114357: 아라시 해체·솔로 가수·배우 → artist·excludeFromRanking=true(팀·멤버)
        self.assertEqual(p.get("target_type"), "artist")
        self.assertEqual(p.get("category"), "artist")
        self.assertIs(p.get("excludeFromRanking"), True)
        self.assertIs((p.get("memberProfiles") or [{}])[0].get("excludeFromRanking"), True)
        self.assertEqual(p.get("members"), ["二宮和也"])
        self.assertEqual(p.get("links", {}).get("x"), "https://x.com/nino_honmono")
        self.assertEqual(p.get("links", {}).get("official"), "https://office-nino.co.jp/")
        mp = p.get("memberProfiles") or []
        self.assertEqual(len(mp), 1)
        self.assertEqual(mp[0].get("xUrl"), "https://x.com/nino_honmono")
        _assert_webp_300(self, mp[0]["photo"])
        _assert_webp_300(self, p["photo"])
        row = self.tby["二宮和也"]
        self.assertEqual(row.get("target_type"), "artist")
        self.assertEqual(row.get("category"), "artist")
        self.assertIs(row.get("excludeFromRanking"), True)
        self.assertEqual(row.get("members"), ["二宮和也"])
        self.assertEqual(row.get("links", {}).get("x"), "https://x.com/nino_honmono")

    def test_major_tier_matches_new_major_profiles(self):
        # 새로 보강한 idol major 2팀 — 랭킹 tier 화이트리스트에서도 「메이저」 로 정합
        self.assertEqual(followers.tier_of("HANA"), "major")
        # 2026-12-30 #114357: 二宮和也는 artist·랭킹 제외 → MAJOR_TEAM_NAMES 에서도 제거(underground 로 떨어져도 랭킹 대상 아님).
        self.assertEqual(followers.tier_of("二宮和也"), "underground")
        self.assertIn("HANA", followers.MAJOR_TEAM_NAMES)
        self.assertNotIn("二宮和也", followers.MAJOR_TEAM_NAMES)
        self.assertNotEqual(self.tby["HANA"].get("category"), "underground")

    # ---------------------------------------------------------------- 5) 天神娘 제외
    def test_tenjinmusume_excluded_flags(self):
        p = self.pby["天神娘"]
        self.assertIs(p.get("excludeFromRanking"), True)
        self.assertIs(p.get("excludeFromPromotion"), True)
        # 프로필·멤버는 삭제하지 않는다(공연 카드·프로필 정보 유지)
        self.assertEqual(len(p.get("members") or []), 5)
        self.assertEqual(p.get("target_type"), "idol")
        row = self.tby["天神娘"]
        self.assertIs(row.get("excludeFromRanking"), True)
        self.assertIs(row.get("excludeFromPromotion"), True)
        self.assertEqual(len(row.get("members") or []), 5)
        alias_row = self.tby["野々下璃子(天神娘)"]
        self.assertEqual(alias_row.get("aliasOf"), "天神娘")
        self.assertIs(alias_row.get("excludeFromRanking"), True)
        self.assertIs(alias_row.get("excludeFromPromotion"), True)

    def test_tenjinmusume_absent_from_ranking(self):
        s = json.dumps(self.mf, ensure_ascii=False)
        self.assertNotIn("天神娘", s)
        self.assertNotIn("小島かえで", s)
        self.assertNotIn("はなぱんまん", s)

    def test_tenjinmusume_ranking_guard_blocks_even_if_collected(self):
        # 天神娘 프로필 그대로에 가짜 memberProfiles X 결과가 들어와도 랭킹·팀 합계에 못 들어간다(이중 방어).
        team = {"name": "天神娘", "excludeFromRanking": True, "excludeFromPromotion": True,
                "category": "underground", "memberCount": 5,
                "members": ["小島かえで"], "links": {},
                "memberProfiles": [{"name": "小島かえで", "xUrl": "https://x.com/tenjin_test"}]}
        now = datetime.datetime(2026, 12, 29, 21, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
        doc, stats = followers.build_document(
            {"teams": [team]}, None,
            [{"handle": "tenjin_test", "followers": 1234, "team": "天神娘", "name": "小島かえで",
              "checkedAt": "2026-12-29T20:00:00+09:00"}],
            "2026-12-29", now)
        self.assertEqual(doc["members"], [])
        self.assertEqual(doc["teams"], [])
        self.assertEqual(stats["excluded"].get("kpop_guard"), 1)

    def test_tenjinmusume_excluded_from_promo_builders(self):
        keys = idol.promo_excluded_team_keys(self.teams_doc)
        self.assertIn(NORM("天神娘"), keys)
        self.assertIn(NORM("野々下璃子(天神娘)"), keys)
        self.assertNotIn(NORM("SIR"), keys)
        today = datetime.date(2026, 12, 29)
        ev = {"id": "test-tenjin", "artistJa": "天神娘", "artistKo": "天神娘",
              "start": "2027-01-10", "end": "2027-01-10", "venueJa": "横浜アリーナ",
              "venueKo": "요코하마 아레나", "region": "tokyo"}
        # 제외 키 없이 세면 TOP 10 후보에 들어오고, 제외 키를 넘기면 빠진다
        base = idol.build_top10_doc([ev], today, festival_ids=set())
        self.assertEqual([e["artistJa"] for e in base["events"]], ["天神娘"])
        filtered = idol.build_top10_doc([ev], today, festival_ids=set(), exclude_keys=keys)
        self.assertEqual(filtered["events"], [])
        # 공개 TOP 10 데이터에도 天神娘 없음
        top_txt = (ROOT / "data" / "oshiste_top10.json").read_text(encoding="utf-8")
        self.assertNotIn("天神娘", top_txt)
        # 이달의 신인: 같은 데뷔 제목 이벤트를 天神娘 으로 넣으면 빠지고, 제외 팀이 아니면 남는다
        debut_ev = {"id": "test-tenjin-debut", "artistJa": "天神娘 デビューライブ", "artistKo": "天神娘 데뷔 라이브",
                    "start": "2027-01-12", "end": "2027-01-12", "venueJa": "高田馬場BSホール",
                    "venueKo": "다카다노바바 BS홀", "region": "tokyo",
                    "t0": "", "t1": "", "timeKo": "", "timeJa": ""}
        doc, evs = rookies.collect_rookies([debut_ev], today, self.teams_doc, None)
        self.assertFalse(any(e.get("team") == "天神娘" for e in evs), evs)
        self.assertNotIn("天神娘", json.dumps(doc, ensure_ascii=False))
        ctrl = dict(debut_ev, artistJa="SIR デビューライブ", artistKo="SIR 데뷔 라이브", id="test-sir-debut")
        doc2, evs2 = rookies.collect_rookies([ctrl], today, self.teams_doc, None)
        self.assertTrue(any(e.get("team") == "SIR" for e in evs2), evs2)
        # 공개 이달의 신인 데이터에도 天神娘 없음
        self.assertNotIn("天神娘", (ROOT / "data" / "idol_rookies.json").read_text(encoding="utf-8"))

    def test_new_photos_are_300_square_webp(self):
        for rel in NEW_PHOTOS:
            _assert_webp_300(self, rel)
        self.assertEqual(len(NEW_PHOTOS), 25)
        # 파일이 겹치지 않고 모두 실제로 존재
        self.assertEqual(len(set(NEW_PHOTOS)), len(NEW_PHOTOS))
        for rel in NEW_PHOTOS:
            self.assertTrue((ROOT / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
