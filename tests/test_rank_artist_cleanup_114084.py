"""오시스테 유키 QA #114084 (2026-12-29) 회귀 테스트 — artist 3팀 랭킹 정리.

유키 원문:
 「QA에서 artist로 분류된 朝練ガールズ(548위), すごいバンド名にしたかった。(584위), 哲誠(1174위)이
  랭킹에 지하아이돌로 남아 있는 걸 찾았어. 이번 팔로워 갱신으로 랭킹을 다시 만들 때 이 3팀(멤버 9명)을
  빼 주고, 朝練ガールズ와 哲誠의 프로필 category도 artist로 맞춰 줘.」

확인 항목:
 1. 프로필: 朝練ガールズ·哲誠 category artist (target_type artist — 리포 가드 'artist·character 는 underground 금지'
    와 일치 · すごいバンド名にしたかった。는 이미 artist/artist) · 3팀 excludeFromRanking=true · memberProfiles 9명 flag
 2. 팀 행: 3팀 category artist · target_type artist · excludeFromRanking=true
 3. 랭킹 데이터: 3팀·9명 제거 · rank 재번호(1..6450 · 1..1264) · counts·coverage·tierCounts 재계산 · kpop_guard 9
 4. 과거 스냅샷 data/follower_snapshots/2026-12-28.json 무변경(원본 유지)
 5. 가드: is_kpop_or_excluded_team — artist/character target_type 자동 제외 · build_document 재빌드에서 9명 제외
 6. ranking.html(정적 페이지)에는 3팀 문자열 0건 · ranking.js 는 data/idol_member_followers.json 로드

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

NORM = idol._norm_name
JST = datetime.timezone(datetime.timedelta(hours=9))

ARTIST3 = {
    "朝練ガールズ": {"members": 3, "handles": {"ufk_yeshappy", "ikuro9", "yamaga_jr_gong"}, "old_rank": 548},
    "すごいバンド名にしたかった。": {"members": 5,
                             "handles": {"bavorock0223", "sugoigasuto", "kousukeusemusic", "boasenpai", "buchi_sugoi_usa"},
                             "old_rank": 584},
    "哲誠": {"members": 1, "handles": {"tsi_999"}, "old_rank": 1174},
}
ALL_HANDLES = set().union(*[v["handles"] for v in ARTIST3.values()])
DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "snap", "pby", "tby")


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    snap = json.loads((ROOT / "data" / "follower_snapshots" / "2026-12-28.json").read_text(encoding="utf-8"))
    pby = {p["name"]: p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(t["name"], []).append(t)
    return prof_doc, teams_doc, mf, snap, pby, tby


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class ArtistRankCleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.snap, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    # ------------------------------------------------------------ 1) 프로필 정합성
    def test_profiles_artist_category_and_exclude_flag(self):
        for n, spec in ARTIST3.items():
            p = self.pby[n]
            self.assertEqual(p.get("target_type"), "artist", n)
            self.assertEqual(p.get("category"), "artist", n)   # 리포 가드: artist 는 category artist (underground 금지)
            self.assertIs(p.get("excludeFromRanking"), True, n)
            mps = p.get("memberProfiles") or []
            self.assertEqual(len(mps), spec["members"], n)
            for m in mps:
                self.assertIs(m.get("excludeFromRanking"), True, (n, m.get("name")))
            self.assertIn("#114084", p.get("evidence", ""), n)
            # memberProfiles 핸들이 실제 랭킹에서 뺀 9명과 같다
            got = {followers.norm_handle(m.get("xUrl")) for m in mps}
            self.assertEqual(got, spec["handles"], n)

    def test_sync_overrides_artist(self):
        for n in ARTIST3:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)

    # ------------------------------------------------------------ 2) 팀 행
    def test_team_rows_artist_and_flagged(self):
        for n, spec in ARTIST3.items():
            rows = [r for r in self.tby.get(n, []) if not r.get("aliasOf")]
            self.assertEqual(len(rows), 1, n)
            r = rows[0]
            self.assertEqual(r.get("category"), "artist", n)
            self.assertEqual(r.get("target_type"), "artist", n)
            self.assertIs(r.get("excludeFromRanking"), True, n)
            self.assertEqual(len(r.get("members") or []), spec["members"], n)

    def test_no_artist_or_character_underground_badge(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    # ------------------------------------------------------------ 3) 랭킹 데이터
    def test_removed_from_ranking_data(self):
        mf = self.mf
        for n in ARTIST3:
            self.assertFalse(any(t.get("name") == n for t in mf["teams"]), n)
            self.assertFalse(any(m.get("team") == n for m in mf["members"]), n)
        for tk in ("朝練ガールズ", "すごいバンド名にしたかった", "哲誠"):
            self.assertFalse(any(t.get("teamKey") == tk for t in mf["teams"]), tk)
        handles = {m.get("handle") for m in mf["members"]}
        self.assertEqual(handles & ALL_HANDLES, set())
        s = json.dumps(mf, ensure_ascii=False)
        for n in ARTIST3:
            self.assertNotIn('"name": "%s"' % n, s, n)

    def test_rank_numbers_contiguous_and_sorted(self):
        # 2026-12-30 유키 #114119 랭킹 갱신: 멤버 6,450→7,002 · 팀 1,264→1,392 (전수 재조회 반영).
        #  → 2026-12-30 #114278/#114357: 中村みずき 졸업 제거(−1) · 二宮和也 artist 제외(−1) · サラ 보류 유지
        #    ⇒ 멤버 7,000 · 팀 1,391.
        # 2026-12-30 QA: Buzzer01&.(artist 전환) 멤버 4명·1팀 제거 → 6,996명 · 1,390팀.
        members, teams = self.mf["members"], self.mf["teams"]
        self.assertEqual(len(members), 6965)
        self.assertEqual(len(teams), 1385)
        self.assertEqual([m["rank"] for m in members], list(range(1, 6966)))
        self.assertEqual([t["rank"] for t in teams], list(range(1, 1386)))
        # 팔로워 내림차순 불변식(동률은 handle·teamKey·name 순)
        fkey = [(-m["followers"], m["handle"], m["teamKey"], m["name"]) for m in members]
        self.assertEqual(fkey, sorted(fkey))
        tkey = [(-t["followersSum"], -t["countedMembers"], t["name"]) for t in teams]
        self.assertEqual(tkey, sorted(tkey))
        # 팀 합계·인원 불변식
        for t in teams:
            self.assertGreater(t["followersSum"], 0, t["name"])
            self.assertGreaterEqual(t["countedMembers"], 1, t["name"])
            self.assertLessEqual(t["countedMembers"], t["memberCount"], t["name"])
            self.assertEqual(t["partial"], t["countedMembers"] < t["memberCount"], t["name"])

    def test_aggregates_recomputed(self):
        mf = self.mf
        # 이전 6,459명·1,267팀·collected 6,519 에서 9명·3팀 제거
        #  → 2026-12-30 유키 #114119 전수 재조회로 7,002명·1,392팀 · collected 7,103 · ratio 0.9001 · quarantine 1명(급변 가드).
        #  → 2026-12-30 #114278/#114357: 中村みずき 졸업(−1) · 二宮和也 artist 제외(−1 · kpop_guard 1) · サラ 보류 유지
        #    ⇒ 7,000명 · 1,391팀 · collected 7,101 · ratio 0.8999 · partialTeams 156 · fullTeams 1,235.
        # 2026-12-30 QA: Buzzer01&. artist 전환(랭킹 제외) → 6,996명 · 1,390팀 · fullTeams 1,233 · collected 7,097 · kpop_guard 5.
        self.assertEqual(mf["counts"]["members"], 6965)
        self.assertEqual(mf["counts"]["teams"], 1385)
        self.assertEqual(mf["counts"]["partialTeams"], 163)
        self.assertEqual(mf["counts"]["fullTeams"], 1222)
        self.assertEqual(mf["counts"]["collected"], 7066)
        self.assertEqual(mf["counts"]["totalMembers"], 8113)
        self.assertEqual(mf["counts"]["quarantined"], 1)
        cov = mf["coverage"]
        self.assertEqual(cov["collected"], 7066)
        self.assertEqual(cov["uniqueMembers"], 6965)
        self.assertEqual(cov["totalMembers"], 8113)
        self.assertEqual(cov["ratio"], round(7066 / 8113.0, 4))
        self.assertEqual(cov["excluded"], {"protected": 61, "no_handle": 573, "not_found": 104,
                                           "suspended": 8, "exclude_from_ranking": 41, "kpop_guard": 35})  # 2026-12-31 보호 팀·멤버 30명 추가
        tc = mf["tierCounts"]
        self.assertEqual(tc, {"membersMajor": 554, "membersUnderground": 6411,
                              "teamsMajor": 59, "teamsUnderground": 1326})
        self.assertEqual(tc["membersMajor"], sum(1 for m in mf["members"] if m["tier"] == "major"))
        self.assertEqual(tc["membersUnderground"], sum(1 for m in mf["members"] if m["tier"] != "major"))
        self.assertEqual(tc["teamsMajor"], sum(1 for t in mf["teams"] if t["tier"] == "major"))
        self.assertEqual(tc["teamsUnderground"], sum(1 for t in mf["teams"] if t["tier"] != "major"))
        # artist 3팀 제거는 그대로 유지 — 새로 수집된 멤버는 사람·팀 모두 +552명 · +128팀
        # (#114357 二宮和也 artist 제외로 major −1)
        # 2026-12-31 #119981 僕が見たかった青空 major 교정(멤버 5명·팀 1팀) → major 549→554 · teamsMajor 58→59
        self.assertEqual(tc["membersMajor"], 554)
        self.assertEqual(tc["teamsMajor"], 59)

    # ------------------------------------------------------------ 4) 과거 스냅샷 무변경
    def test_snapshot_2026_12_28_untouched(self):
        snap = self.snap
        self.assertEqual(len(snap["members"]), 6462)
        self.assertEqual(len(snap["teams"]), 1267)
        # #114941 — 팀 레코드는 rank·followersSum 원본 그대로 + 그때의 팀 멤버 목록(members)이 붙는다.
        for name, rank, total in (("朝練ガールズ", 548, 14133), ("すごいバンド名にしたかった", 584, 12598), ("哲誠", 1174, 1882)):
            rec = snap["teams"][name]
            self.assertEqual((rec["rank"], rec["followersSum"]), (rank, total), name)
            self.assertIsInstance(rec.get("members"), list, name)
        self.assertEqual(snap["members"]["ufk_yeshappy"], {"rank": 1149, "followers": 8427})
        self.assertEqual(snap["members"]["tsi_999"], {"rank": 3326, "followers": 1882})
        for h in ALL_HANDLES:
            self.assertIn(h, snap["members"], h)

    # ------------------------------------------------------------ 5) 가드
    def test_is_kpop_or_excluded_team_blocks_artist_character(self):
        for n in ARTIST3:
            self.assertTrue(followers.is_kpop_or_excluded_team(self.pby[n]), n)
        # flag 없이도 artist·character target_type 은 자동 제외(2026-12-29 #114084 규칙)
        self.assertTrue(followers.is_kpop_or_excluded_team(
            {"name": "SOME BAND", "target_type": "artist"}))
        self.assertTrue(followers.is_kpop_or_excluded_team(
            {"name": "SOME CHARACTER", "target_type": "character"}))
        self.assertFalse(followers.is_kpop_or_excluded_team(
            {"name": "NORMAL IDOL", "target_type": "idol"}))
        self.assertFalse(followers.is_kpop_or_excluded_team({"name": "NORMAL IDOL"}))

    def test_rebuild_guard_drops_the_nine_members(self):
        # 실제 프로필 + 9명 가짜 결과 → build_document 재빌드에서도 9명이 전부 kpop_guard 로 빠진다
        results = [{"handle": h, "followers": 5000, "checkedAt": "2026-12-29T23:00:00+09:00"}
                   for h in sorted(ALL_HANDLES)]
        now = datetime.datetime(2026, 12, 29, 23, 30, tzinfo=JST)
        doc, stats = followers.build_document(self.prof_doc, None, results, "2026-12-29", now)
        self.assertEqual(doc["members"], [])
        self.assertEqual(doc["teams"], [])
        self.assertEqual(stats["matched"], 0)
        self.assertEqual(stats["excluded"].get("kpop_guard"), 9)

    # ------------------------------------------------------------ 6) ranking 정적 페이지
    def test_ranking_page_has_no_dead_listing_and_uses_json(self):
        html = (ROOT / "ranking.html").read_text(encoding="utf-8")
        for n in ARTIST3:
            self.assertNotIn(n, html, n)
        js = (ROOT / "assets" / "ranking.js").read_text(encoding="utf-8")
        self.assertIn('var DATA_URL = "data/idol_member_followers.json";', js)


if __name__ == "__main__":
    unittest.main()
