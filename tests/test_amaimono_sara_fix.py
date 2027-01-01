"""✨ あまいものつめあわせ 멤버 교체 · サラ 급변 보류 · 二宮和也 artist 제외 · tier 등락 · 音楽忘年会OME 가격 — 회귀 테스트.

2026-12-30 세나님 지시:
  · #114278/#114280 あまいものつめあわせ: 中村みずき 졸업 제거 + 白石ふみか 추가(5명)
  · #114296/#114310/#114322/#114380/#114399 サラ(ic_usagi 262→366) 급변 가드 유지 + ranking.html 최상단 뉴스 배너(JS 쪽은 node 테스트)
  · #114357 二宮和也 artist·랭킹 제외 → 佐々木舞香(=LOVE) 1위 복귀
  · #114452 tier(메이저/지하) 필터 안에서 순위 등락(tierRankDelta) 재계산
  · #114428 アメリカ村 BEYOND 〈15周年〉音楽忘年会OME 가격 정정(0엔 → 18세 이상 ¥1,000 / 18세 미만 무료)

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_event_patches as patches  # noqa: E402
import oshiste_free_live as free_live  # noqa: E402
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402

LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def load_json(name: str):
    return json.loads(read(name))


def assert_webp_300(tc, rel: str):
    fp = ROOT / rel
    tc.assertTrue(fp.is_file(), rel)
    raw = fp.read_bytes()
    tc.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", rel)
    tc.assertGreater(len(raw), 1000, rel)
    tc.assertEqual(raw[12:16], b"VP8 ", rel)
    tc.assertEqual(raw[23:26], b"\x9d\x01\x2a", rel)
    tc.assertEqual(int.from_bytes(raw[26:28], "little"), 300, rel)
    tc.assertEqual(int.from_bytes(raw[28:30], "little"), 300, rel)


_CACHE = {}


def _shared():
    """큰 JSON(프로필·팀 DB·랭킹)은 한 번만 읽어 모든 테스트 클래스가 같이 쓴다(전체 스위트 메모리 절약)."""
    if not _CACHE:
        prof = load_json("data/idol_team_profiles.json")
        teams_db = load_json("data/idol_teams.json")
        mf = load_json("data/idol_member_followers.json")
        _CACHE.update({
            "prof": prof,
            "teams_db": teams_db,
            "mf": mf,
            "pby": {t["name"]: t for t in prof["teams"] if t.get("name")},
            "tby": {t["name"]: t for t in teams_db["teams"] if t.get("name")},
            "mby_handle": {m["handle"]: m for m in mf["members"]},
            "team_by_key": {t["teamKey"]: t for t in mf["teams"]},
            "snap28": load_json("data/follower_snapshots/2026-12-28.json"),
            "snap30": load_json("data/follower_snapshots/2026-12-30.json"),
        })
    return _CACHE


def tearDownModule():
    # 전체 스위트 메모리 절약 — 이 파일이 끝나면 큰 JSON 캐시를 놓아 준다.
    _CACHE.clear()


class _Base(unittest.TestCase):
    # 클래스 속성으로 붙잡지 않고 매번 캐시에서 읽는다 — tearDownModule 의 _CACHE.clear() 로 바로 놓아 준다.
    prof = property(lambda self: _shared()["prof"])
    teams_db = property(lambda self: _shared()["teams_db"])
    mf = property(lambda self: _shared()["mf"])
    pby = property(lambda self: _shared()["pby"])
    tby = property(lambda self: _shared()["tby"])
    mby_handle = property(lambda self: _shared()["mby_handle"])
    team_by_key = property(lambda self: _shared()["team_by_key"])
    snap28 = property(lambda self: _shared()["snap28"])
    snap30 = property(lambda self: _shared()["snap30"])


class AmaimonoSwapTests(_Base):
    TEAM = "あまいものつめあわせ"
    OLD = "中村みずき"
    NEW = "白石ふみか"

    def test_profile_replaced_mizuki_with_fumika(self):
        p = self.pby[self.TEAM]
        self.assertEqual(p["members"], ["篠見星奈", "高橋桃子", "西緒りり", "ちとせよしの", "白石ふみか"])
        self.assertEqual(p["membersKo"], ["시노미 세이나", "타카하시모모코", "니시오리리", "치토세요시노", "시라이시 후미카"])
        self.assertEqual(p["memberCount"], 5)
        self.assertIn("現在5人で活動中", p["bioJa"])
        names = [m["name"] for m in p["memberProfiles"]]
        self.assertEqual(names, p["members"])
        self.assertNotIn(self.OLD, names)
        self.assertNotIn("13mizuki_5", read("data/idol_team_profiles.json"))
        fumika = next(m for m in p["memberProfiles"] if m["name"] == self.NEW)
        self.assertEqual(fumika["nameKo"], "시라이시 후미카")
        self.assertEqual(fumika["xUrl"], "https://x.com/shiraishifumika")
        self.assertEqual(fumika["photo"], "assets/teams/amatsume111-m6.webp")
        self.assertEqual(fumika.get("photoSource"), "official_x_avatar")
        self.assertEqual(fumika.get("photoSourceUrl"), "https://unavatar.io/x/shiraishifumika")
        assert_webp_300(self, fumika["photo"])
        # 공식 근거(졸업 2026-11-21 · 신규 멤버 12-05 加入発表 / 12-23 プレデビューライブ)를 evidence 에 남긴다
        self.assertIn("中村みずき 졸업", p["evidence"])
        self.assertIn("白石ふみか", p["evidence"])

    def test_team_db_row_replaced_too(self):
        t = self.tby[self.TEAM]
        self.assertEqual(t["members"], ["篠見星奈", "高橋桃子", "西緒りり", "ちとせよしの", "白石ふみか"])
        self.assertEqual(t["membersKo"], ["시노미 세이나", "타카하시모모코", "니시오리리", "치토세요시노", "시라이시 후미카"])
        self.assertEqual([m["name"] for m in t["memberProfiles"]], t["members"])
        fumika = next(m for m in t["memberProfiles"] if m["name"] == self.NEW)
        self.assertEqual(fumika["xUrl"], "https://x.com/shiraishifumika")
        self.assertNotIn("13mizuki_5", read("data/idol_teams.json"))

    def test_ranking_removed_mizuki_and_recomputed_team(self):
        self.assertNotIn("13mizuki_5", self.mby_handle)
        self.assertNotIn(self.OLD, {m["name"] for m in self.mf["members"]})
        # 2027-01-02 X 미수집 멤버 실측 — 白石ふみか @shiraishifumika 공개 실측 3,898(공개 아바타 사진 포함) → 랭킹 편입
        self.assertIn("shiraishifumika", self.mby_handle)
        self.assertEqual(self.mby_handle["shiraishifumika"]["followers"], 3898)
        self.assertIn(self.NEW, {m["name"] for m in self.mf["members"]})
        t = self.team_by_key[self.TEAM]
        self.assertEqual(t["followersSum"], 672793)      # 668,895 + 3,898(白石ふみか)
        self.assertEqual(t["countedMembers"], 5)
        self.assertEqual(t["memberCount"], 5)
        self.assertIs(t["partial"], False)
        self.assertEqual(t["rank"], 12)                  # 13 → 12 (二宮和也 제외 + 자체 합계 하락)
        self.assertEqual(t["tierRank"], 2)
        self.assertEqual(t["tierRankDelta"], 0)          # 12-28 스냅샷에서도 지하 2위
        # #114941 — 팀 증감은 양쪽 스냅샷 공통 멤버 기준: 13mizuki_5 를 뺀 공통 4명의 증감 -155
        self.assertEqual(t["followersDelta"], -155)
        self.assertIs(t["memberCompositionChanged"], True)
        self.assertEqual((t["membersAddedCount"], t["membersRemovedCount"], t["membersComparedCount"]), (1, 1, 4))
        self.assertNotIn("13mizuki_5", t["memberHandles"])
        ranks = [m["rank"] for m in self.mf["members"]]
        self.assertEqual(ranks, list(range(1, len(self.mf["members"]) + 1)))

    def test_underground_top10_order_unchanged(self):
        # 지하 그룹 TOP10 순서: 2026-12-28 → 2026-12-30 그대로 (あまいものつめあわせ 합계만 668,895 로 하락)
        ug = [t for t in self.mf["teams"] if t["tier"] != "major"][:10]
        self.assertEqual([t["name"] for t in ug], [
            "ZOCX", "あまいものつめあわせ", "#よーよーよー", "きゅるりんってしてみて", "のんふぃく！",
            "unFinale Tokyo", "#Mooove!", "夜光性アミューズ", "最終未来少女", "AVAM"])
        self.assertEqual([t["followersSum"] for t in ug], [
            693182, 672793, 557501, 529039, 521301, 517499, 481518, 433178, 426899, 398544])

    def test_snapshots_today_updated_past_untouched(self):
        # 2026-12-28 과거 스냅샷은 원본 무변경(中村みずき 22,140 그대로 · tier 필드 없음)
        self.assertEqual(self.snap28["members"]["13mizuki_5"], {"rank": 467, "followers": 22140})
        rec28 = self.snap28["teams"]["あまいものつめあわせ"]
        self.assertEqual((rec28["rank"], rec28["followersSum"]), (11, 691190))
        # #114941 — 스냅샷 팀 레코드에 그때의 팀 멤버 목록(members)을 함께 남긴다(공통 멤버 증감용)
        self.assertEqual(len(rec28["members"]), 5)
        self.assertIn("13mizuki_5", rec28["members"])
        self.assertNotIn("tier", self.snap28["members"]["13mizuki_5"])
        # 2026-12-30 스냅샷은 재계산 반영(中村みずき·二宮和也·サラ 없음 · tier 포함)
        self.assertNotIn("13mizuki_5", self.snap30["members"])
        self.assertNotIn("nino_honmono", self.snap30["members"])
        self.assertNotIn("ic_usagi", self.snap30["members"])
        self.assertNotIn("二宮和也", self.snap30["teams"])
        rec30 = self.snap30["teams"]["あまいものつめあわせ"]
        self.assertEqual((rec30["rank"], rec30["followersSum"], rec30["tier"]), (12, 668895, "underground"))
        self.assertEqual(len(rec30["members"]), 4)
        self.assertEqual(len(self.snap30["members"]), 6966)  # 2026-12-31 보호 팀·멤버 30명 제외 재계산
        self.assertEqual(len(self.snap30["teams"]), 1385)  # 2026-12-31 보호 5팀 제외 재계산 (2027-01-01 松山あおい 1팀은 2027-01-01 스냅샷부터)


class SaraQuarantineTests(_Base):
    def test_sara_stays_quarantined_with_full_record(self):
        self.assertEqual(self.mf["counts"]["quarantined"], 1)
        self.assertEqual(len(self.mf["quarantine"]), 1)
        q = self.mf["quarantine"][0]
        self.assertEqual(q["handle"], "ic_usagi")
        self.assertEqual(q["name"], "サラ")
        self.assertEqual(q["nameKo"], "사라")
        self.assertEqual(q["team"], "アイコノクラズム")
        self.assertEqual(q["teamKey"], "アイコノクラズム")
        self.assertEqual(q["previous"], 262)
        self.assertEqual(q["current"], 383)   # 2027-01-01 23:23 재실측 383
        self.assertEqual(q["delta"], 121)
        self.assertEqual(q["deltaPct"], 0.4618)
        self.assertEqual(q["reason"], "sudden_change_guard")
        self.assertTrue(q.get("reasonNote"))
        self.assertTrue(q.get("checkedAt"))
        # 내역: 이름·팀명·핸들·이전/새 팔로워·증감률·사유 모두 기록
        for key in ("name", "team", "handle", "previous", "current", "deltaPct", "reason"):
            self.assertIn(key, q)

    def test_sara_not_in_ranking_and_team_counts_unchanged(self):
        self.assertNotIn("ic_usagi", self.mby_handle)
        t = self.team_by_key["アイコノクラズム"]
        self.assertEqual(t["countedMembers"], 3)
        self.assertEqual(t["memberCount"], 5)
        self.assertIs(t["partial"], True)
        self.assertEqual(t["followersSum"], 2317)
        # 2026-12-30 QA: Buzzer01&. artist 제외(4명) → collected 7,097.
        self.assertEqual(self.mf["counts"]["collected"], 7323)  # 2026-12-31 보호 팀·멤버 30명 제외

    def test_guard_keeps_hold_when_prev_doc_lacks_quarantined_handle(self):
        # 직전 라이브 문서(members)에서 빠진 급변 보류 계정도 직전 스냅샷(지난주 확정 랭킹) 값과 비교해 계속 보류한다.
        profiles = {"teams": [{
            "name": "ALPHA", "photo": "assets/teams/alpha.webp", "memberCount": 2,
            "members": ["A One", "A Two"],
            "memberProfiles": [
                {"name": "A One", "nameKo": "에이원", "photo": "assets/teams/a1.webp", "xUrl": "https://x.com/aa1"},
                {"name": "A Two", "nameKo": "에이투", "photo": "assets/teams/a2.webp", "xUrl": "https://x.com/aa2"},
            ]}]}
        prev_doc = {"isSample": False, "members": [{"handle": "aa2", "followers": 900}]}   # aa1 없음(지난주 보류)
        prev_snapshot = {"date": "2026-12-28", "members": {"aa1": {"rank": 9, "followers": 262}, "aa2": {"rank": 1, "followers": 900}},
                         "teams": {}}
        results = [{"handle": "aa1", "followers": 366, "checkedAt": "2026-12-30T00:00:00+09:00"},
                   {"handle": "aa2", "followers": 900, "checkedAt": "2026-12-30T00:00:00+09:00"}]
        now = __import__("datetime").datetime(2026, 12, 30, 9, 0, tzinfo=__import__("datetime").timezone.utc)
        doc, stats = followers.build_document(profiles, {}, results, "2026-12-30", now,
                                               prev_doc=prev_doc, prev_snapshot=prev_snapshot)
        self.assertEqual(stats["quarantined"], 1)
        self.assertEqual([q["handle"] for q in doc["quarantine"]], ["aa1"])
        q = doc["quarantine"][0]
        self.assertEqual((q["previous"], q["current"], q["delta"]), (262, 366, 104))
        self.assertEqual(q["deltaPct"], 0.3969)
        self.assertEqual(q["reason"], "sudden_change_guard")
        self.assertNotIn("aa1", [m["handle"] for m in doc["members"]])


class NinomiyaArtistTests(_Base):
    NAME = "二宮和也"

    def test_profile_and_team_row_are_artist_and_excluded(self):
        p = self.pby[self.NAME]
        self.assertEqual(p.get("target_type"), "artist")
        self.assertEqual(p.get("category"), "artist")
        self.assertIs(p.get("excludeFromRanking"), True)
        self.assertIs(p["memberProfiles"][0].get("excludeFromRanking"), True)
        self.assertIn("114357", p.get("evidence", ""))
        row = self.tby[self.NAME]
        self.assertEqual(row.get("target_type"), "artist")
        self.assertEqual(row.get("category"), "artist")
        self.assertIs(row.get("excludeFromRanking"), True)
        self.assertIs(row["memberProfiles"][0].get("excludeFromRanking"), True)

    def test_sync_idol_stay_overrides(self):
        key = idol._norm_name(self.NAME)
        self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(key), "artist")
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(key), "artist")
        self.assertNotIn(self.NAME, followers.MAJOR_TEAM_NAMES)

    def test_removed_from_ranking_and_sasaki_is_back_at_no_1(self):
        self.assertNotIn("nino_honmono", self.mby_handle)
        self.assertNotIn(self.NAME, {m["name"] for m in self.mf["members"]})
        self.assertNotIn(self.NAME, {t["name"] for t in self.mf["teams"]})
        top = self.mf["members"][0]
        self.assertEqual(top["name"], "佐々木舞香")
        self.assertEqual(top["team"], "=LOVE")
        self.assertEqual(top["followers"], 585807)
        self.assertEqual(top["tierRank"], 1)
        self.assertEqual(top["tierRankDelta"], 0)
        self.assertEqual(self.mf["teams"][0]["name"], "=LOVE")
        self.assertEqual(self.mf["coverage"]["excluded"].get("kpop_guard"), 36)  # 二宮和也 + Buzzer01&. 4명 artist 가드 + 2026-12-31 보호 팀·멤버 30명

    def test_counts_recomputed(self):
        c, cov, tc = self.mf["counts"], self.mf["coverage"], self.mf["tierCounts"]
        # 2026-12-30 QA: Buzzer01&. artist 제외(4명·1팀) → members 6,996 · teams 1,390 · collected 7,097 · fullTeams 1,233.
        self.assertEqual(c["members"], 7211)  # 2026-12-31 보호 팀·멤버 30명 제외
        self.assertEqual(c["teams"], 1534)  # 2026-12-31 보호 5팀 제외
        self.assertEqual(c["collected"], 7323)
        # 2026-12-30 라운드18: ワンダーウィード 天 에 柏木あずさ 추가(memberCount 5→6 · partial true) → totalMembers 8,096→8,097 ·
        #  partialTeams 157→158 · fullTeams 1,233→1,232 · ratio 0.8765.
        self.assertEqual(c["totalMembers"], 8075)
        self.assertEqual(c["partialTeams"], 157)
        self.assertEqual(c["fullTeams"], 1377)
        self.assertEqual(cov["uniqueMembers"], 7211)
        self.assertEqual(cov["ratio"], round(7323 / 8075.0, 4))
        self.assertEqual(tc, {"membersMajor": 559, "membersUnderground": 6652,
                              "teamsMajor": 59, "teamsUnderground": 1475})
        # idol_teams.json counts 도 함께 정합(artist +1 · idol −1)
        # 2026-12-30 10:08 자동 싱크로 새 아이돌 팀이 들어와 기준이 바뀌었다(artist 1,236→1,225 · idol 3,733→3,857 · major 464→472 ·
        #  artist(category) 1,046→1,035). → 같은 날 라운드13 병합(비아이돌 18 artist · 정크 9 제거 · 신규 프로필 28) 후 값.
        # 2026-12-30 11:47 CI 자동 싱크(4615cdce, 공연 롤오버로 팀 6개 감소) → artist 1,243→1,237 · idol 3,831→3,826 · artist(category) 1,053→1,047 · major 472 그대로.
        # 2026-12-30 QA 정리 뒤: 팀 5,108 · artist 1,291(유지: Buzzer01&.·DJタマキ·森崎舞華 +3 · 정크·종료공연 정리로 −3) ·
        #  idol 3,771→3,758 · major 482→480(종료 공연 전용 팀 정리) · artist(category) 1,101 그대로.
        # 2026-12-30 라운드15 병합(기준 origin/main 4c4e7797 자동싱크 뒤): 비아이돌 high 16팀(artist 14 · character 2) 전환 ·
        #  ug → ug/y 병합(−1 artist) · 신규 프로필 5(ROIROM major) → 팀 5,123 · artist 1,310 · idol 3,752 · character 61 ·
        #  major 481 · artist(category) 1,120 · null 250(character 61 + artist 189).
        # 2026-12-30 라운드16 병합(기준 origin/main ae3a2ad3): 비아이돌 밴드 high 7팀 → artist · 정크 'wish me luck' 제거(−1) ·
        #  신규 프로필 17(ベッド･イン·AEN major) → 팀 5,122 · artist 1,317 · idol 3,744 · character 61 ·
        #  major 483 · artist(category) 1,127 · null 250 그대로.
        # 2026-12-30 라운드17 병합: 비아이돌 high 8팀 → artist · 별칭 4건 · 신규 프로필 34팀 → 팀 5,122 · artist 1,325 · idol 3,736 ·
        #  major 483 · artist(category) 1,135 · null 250.
        # 2026-12-30 라운드18 병합: 비아이돌 high 2팀 + 자동싱크 드리프트 비아이돌 13팀 → artist · 신규 프로필 15(石田みなみ 포함) ·
        #  EBiDAN TOKYO 별칭(major) → artist 1,325→1,337 · major 483→484 · artist(category) 1,135→1,147.
        # 2026-12-30 20:13 JST 자동싱크 뒤: artist 1,340 · artist(category) 1,150 · major 484 그대로 · idol 3,742.
        # 2026-12-30 라운드19 병합: 비아이돌 high 5팀(吉田裕·谷口慶介 (Playwright)·高崎"ヘラクライスト"竜爾·omeme tenten·へなぎ) → artist ·
        #  별칭 8건(ラフ×ラフ 齋藤有紗 = major) · 신규 프로필 41팀 → artist 1,340→1,345 · major 484→485 · artist(category) 1,150→1,155.
        # 2026-12-30 라운드20 병합: 비아이돌 high 5팀(Turtle Frog·山田太郎（Pororoca）·ティンカーベル初野·kikato(色々な十字架)·ささかまリス子(安藤紗々)) → artist ·
        #  별칭 3건(THE ORCHESTRA TOKYO クスノキロア(楠ろあ) = major) · 정크 MOSAiC 제거 · 신규 프로필 25팀 → artist 1,332→1,337 · major 485→486 · artist(category) 1,142→1,147.
        # 2026-12-30 라운드21 병합: 비아이돌 high 49팀 → artist · 정크 1·2Diary 제거 · 신규 프로필 6팀 · 별칭 14건 →
        #  artist 1,337→1,534 · artist(category) 1,148→1,197 · idol 3,792→3,741 · major 486 그대로.
        # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(비아이돌 아티스트 포함)이 팀 DB 에서 빠져 artist 1,534→1,348 등으로 줄었다 —
        # 날짜에 따라 매일 달라지는 수치는 정확한 값 대신 "counts == 실제 팀 행 집계" 정합성과 넓은 하한만 고정한다.
        teams = self.teams_db["teams"]
        tc = self.teams_db["counts"]
        for k in ("idol", "artist", "character", "celebrity"):
            self.assertEqual(tc["target_type"].get(k, 0), sum(1 for t in teams if t.get("target_type") == k), k)
        for k in ("underground", "major", "artist"):
            self.assertEqual(tc["category"].get(k), sum(1 for t in teams if t.get("category") == k), k)
        self.assertEqual(tc["teams"], len(teams))
        self.assertGreaterEqual(tc["target_type"]["artist"], 1200)
        self.assertGreaterEqual(tc["target_type"]["idol"], 3200)
        self.assertGreaterEqual(tc["category"]["major"], 400)
        self.assertGreaterEqual(tc["category"]["artist"], 1000)


class TierRankDeltaTests(_Base):
    def test_tier_top_never_shows_negative_delta(self):
        for field, items in (("members", self.mf["members"]), ("teams", self.mf["teams"])):
            for tier in ("major", "underground"):
                top = sorted([x for x in items if x["tier"] == tier], key=lambda x: x["rank"])[0]
                self.assertEqual(top["tierRank"], 1, (field, tier, top.get("name")))
                self.assertIsInstance(top["tierRankDelta"], int, (field, tier, top.get("name")))
                self.assertGreaterEqual(top["tierRankDelta"], 0, (field, tier, top.get("name")))
            # 같은 tier 1위인데 음수 등락이 붙은 레코드 0건
            bad = [x.get("name") for x in items if x.get("tierRank") == 1 and (x.get("tierRankDelta") or 0) < 0]
            self.assertEqual(bad, [], field)
            self.assertEqual([x for x in items if not isinstance(x.get("tierRank"), int)], [], field)

    def test_specific_first_places(self):
        ug_m = next(m for m in self.mf["members"] if m["tier"] == "underground")
        self.assertEqual(ug_m["name"], "ちとせよしの")
        self.assertEqual((ug_m["tierRank"], ug_m["tierRankDelta"], ug_m["rank"], ug_m["rankDelta"]), (1, 0, 4, 0))
        # 전체 1위(major) 佐々木舞香 · 지하 1위 팀 ZOCX · 메이저 1위 팀 =LOVE
        self.assertEqual(self.mf["members"][0]["tierRankDelta"], 0)
        zocx = next(t for t in self.mf["teams"] if t["name"] == "ZOCX")
        self.assertEqual((zocx["tier"], zocx["tierRank"], zocx["tierRankDelta"], zocx["rank"]), ("underground", 1, 0, 11))
        love = next(t for t in self.mf["teams"] if t["name"] == "=LOVE")
        self.assertEqual((love["tierRank"], love["tierRankDelta"], love["rank"]), (1, 0, 1))
        # 메이저 안 등락도 실제 순서대로: FRUITS ZIPPER 3위(+1) · ≠ME 4위(−1) — 12-28 메이저 순서 =LOVE·AKB48·≠ME·FRUITS ZIPPER
        fz = next(t for t in self.mf["teams"] if t["name"] == "FRUITS ZIPPER")
        self.assertEqual((fz["tierRank"], fz["tierRankDelta"]), (3, 1))
        neqme = next(t for t in self.mf["teams"] if t["name"] == "≠ME")
        self.assertEqual((neqme["tierRank"], neqme["tierRankDelta"]), (4, -1))

    def test_major_tier_is_scoped_separately_from_overall(self):
        # 전체 기준 rankDelta 와 tier 기준 tierRankDelta 가 다른 레코드가 실제로 존재한다(그래서 따로 기록)
        diff = [m for m in self.mf["members"] if m.get("rankDelta") is not None and m.get("tierRankDelta") is not None
                and m["rankDelta"] != m["tierRankDelta"]]
        self.assertGreater(len(diff), 0)


class OmePricePatchTests(unittest.TestCase):
    EID = "auto-beyond-50052"

    def test_patch_entry_official_price(self):
        p = patches.EVENT_FIELD_PATCHES[self.EID]
        self.assertIn("18歳以上 ¥1,000", p["price_ja"])
        self.assertIn("18歳未満 無料", p["price_ja"])
        self.assertIn("1ドリンク付き", p["price_ja"])
        self.assertIn("18세 이상 ¥1,000", p["price"])
        self.assertIn("18세 미만 무료", p["price"])
        # 공식 페이지: 18歳以上1000円（ﾜﾝﾄﾞﾘ付き） 18歳未満0円（ﾜﾝﾄﾞﾘ付き） → 최저가 1,000엔(0엔 아님)
        self.assertEqual(idol.parse_min_jpy_price(p["price_ja"]), 1000)
        self.assertEqual(idol.parse_min_jpy_price(p["price"]), 1000)

    def test_event_price_jpy_is_1000_not_zero(self):
        auto = load_json("data/idol_events_auto.json")
        events = auto if isinstance(auto, list) else auto.get("events") or []
        ev = next((e for e in events if e.get("id") == self.EID), None)
        # 2026-12-31 자정 롤오버로 12/30 공연(音楽忘年会OME)은 자동 스냅샷에서도 빠졌을 수 있다 — 있을 때만 원문을 확인한다.
        if ev is not None:
            # 2026-12-30 자동 싱크가 보강된 가격 문구(18歳以上 ¥1,000 / 18歳未満 無料)를 원문에도 반영했다 —
            # 이제 원문 그대로도 0엔이 아니라 1,000엔으로 읽혀야 한다(최저가가 18歳未満 0円으로 떨어지지 않는다).
            self.assertEqual(idol.event_price_jpy(ev), 1000)
            patched = dict(ev)
            patched.update(patches.EVENT_FIELD_PATCHES[self.EID])
            self.assertEqual(idol.event_price_jpy(patched), 1000)
        # 회귀 가드: 보강 전 원문(18歳未満0円만)이라면 0으로 읽혔다는 사실은 그대로다.
        legacy = {"price_ja": "18歳未満0円（ﾜﾝﾄﾞﾘ付き）", "price": "", "priceJa": "", "priceKo": ""}
        self.assertEqual(idol.event_price_jpy(legacy), 0)
        # 패치 원문은 날짜와 무관하게 항상 최저가 1,000엔으로 읽힌다.
        patched = dict(legacy)
        patched.update(patches.EVENT_FIELD_PATCHES[self.EID])
        self.assertEqual(idol.event_price_jpy(patched), 1000)

    def test_planner_events_pricejpy(self):
        doc = load_json("data/idol_planner_events.json")
        ev = next((e for e in doc["events"] if e.get("id") == self.EID), None)
        if ev is None:
            # 2026-12-31 자정 롤오버로 12/30 공연은 공개 플래너에서 빠졌다 — 0엔으로 다시 들어오지 않았는지만 확인.
            self.assertNotIn(self.EID, [e.get("id") for e in doc["events"]])
            return
        self.assertEqual(ev["priceJpy"], 1000)

    def _jsonld_event(self, page: str):
        html = read(page)
        target = "#event-" + self.EID
        found = []

        def walk(node):
            if isinstance(node, dict):
                if str(node.get("@id") or "").endswith(target):
                    found.append(node)
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        for block in LD_RE.findall(html):
            walk(json.loads(block))
        return found[0] if found else None

    def test_landing_pages_jsonld_offer_price_is_1000(self):
        checked = 0
        for page in ("osaka-today.html", "osaka-artist.html", "amemura-beyond.html"):
            ev = self._jsonld_event(page)
            if ev is None:
                # 2026-12-31 자정 롤오버로 12/30 공연은 랜딩 JSON-LD 에서 빠졌다 — 0엔으로 남지 않았는지만 확인.
                self.assertNotIn(self.EID, read(page), page)
                continue
            checked += 1
            offers = ev.get("offers") or {}
            self.assertEqual(offers.get("price"), 1000, page)
            self.assertEqual(offers.get("priceCurrency"), "JPY", page)
        # 공연이 아직 공개 중이면 3페이지 모두에 있어야 한다.
        if checked:
            self.assertEqual(checked, 3)

    def test_free_live_excludes_conditional_minor_not_zero_won(self):
        doc = load_json("data/idol_free_lives.json")
        self.assertNotIn(self.EID, [e["id"] for e in doc["events"]])
        ex = next((e for e in doc["excluded"] if e["id"] == self.EID), None)
        if ex is not None:
            self.assertEqual(ex["reason"], "minor")
            self.assertEqual(doc["counts"]["excluded"], 2)
        p = patches.EVENT_FIELD_PATCHES[self.EID]
        self.assertEqual(free_live.classify_price(p["price_ja"]), ("excluded", ["minor"]))
        self.assertEqual(free_live.classify_price(p["price"]), ("excluded", ["minor"]))
        self.assertEqual(free_live.classify_event("〈15周年〉音楽忘年会OME", p["price"], ""), ("excluded", ["minor"]))
        # osaka-today.html 에 0엔/무료 로 잘못 분류된 카드가 없다(이 이벤트는 아티스트 공연 카드)
        self.assertNotIn('id="ev-' + self.EID + '"', read("osaka-today.html"))

    def test_idol_stay_chunk_card_price_text(self):
        chunk = load_json("data/idol_stay_events_chunk_00.json")
        cards = [h for h in chunk["html"] if isinstance(h, str) and self.EID in h]
        if not cards:
            # 2026-12-31 자정 롤오버로 12/30 공연 카드는 청크에서 빠졌다 — 전체 청크에 0엔으로 남지 않았는지 확인.
            for i in range(0, 40):
                try:
                    ck = load_json("data/idol_stay_events_chunk_%02d.json" % i)
                except (OSError, ValueError):
                    break
                self.assertFalse(any(self.EID in h for h in ck.get("html") or [] if isinstance(h, str)), i)
            return
        self.assertEqual(len(cards), 1)
        card = cards[0]
        self.assertIn("18세 이상 ¥1,000 (1드링크 포함) / 18세 미만 무료 (1드링크 포함)", card)
        self.assertIn("18歳以上 ¥1,000（1ドリンク付き） / 18歳未満 無料（1ドリンク付き）", card)
        self.assertNotIn("18토시미만0엔", card)
        self.assertNotIn("18歳未満0円", card)


if __name__ == "__main__":
    unittest.main()
