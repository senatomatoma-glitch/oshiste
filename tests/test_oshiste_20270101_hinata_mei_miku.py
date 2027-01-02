# -*- coding: utf-8 -*-
"""오시스테 — 日向めい 한국어 음역 교정 + 椎名みく 팔로워 실측·랭킹 반영 (2027-01-01).

① 日向めい 음역 교정 (おちゃメンタル☆パーティー)
   공식 https://www.cdc-production.com/op.html 「日向めい MEI HINATA」 → nameKo '휴우가메이' → '히나타메이'.
   data/idol_team_profiles.json · data/idol_teams.json · data/idol_member_followers.json (재빌드에서 PHRASE_KO 적용)
   · scripts/idol_ja_ko.py PHRASE_KO. 같은 日向 라도 공식 로마자 근거가 없는 다른 멤버(日向すい 등)는 손대지 않는다.

② 椎名みく(@ochapa_miku) 공개 실측 — 추정치 0 · 0 으로 채우지 않음
   · X  383 = https://api.fxtwitter.com/ochapa_miku 공개 실측 (2027-01-01 21:47 JST · screen_name ochapa_miku ·
     protected false · 팔로워 383)
   · TikTok 90 = https://www.tiktok.com/@ochapa_miku 공개 HTML 의 __UNIVERSAL_DATA_FOR_REHYDRATION__
     webapp.user-detail (statusCode 0 · uniqueId ochapa_miku · nickname 椎名みく · statsV2.followerCount "90")
   · Instagram = https://www.instagram.com/ochapa_miku/ 는 로그인 벽(HTTP 429 → accounts/login 리다이렉트)으로
     실측 불가 → 0 이 아니라 null(미수집) 유지 · uncollected ["instagram"] · badge "X+TT".

③ 재빌드
   · data/idol_member_followers.json: 멤버 6,944→7,211 (椎名みく 6,195위 · X 383) · 팀 おちゃメンタル☆パーティー
     followersSum 37,939→38,322 · countedMembers 5→6 · partial True→False. collected 7,045→7,323 · ratio 0.9069→0.9069.
   · data/idol_member_sns.json: 멤버 1행 추가(X 383 · IG null · TT 90 · total 473) · counts tiktok 2,879→2,880 ·
     X+TT 425→426 · uncollected instagram 3,987→3,988 · sources.tiktok.manualAdds 에 실측 근거 · report sha256 갱신.
   · data/idol_sns_totals.json: おちゃメンタル☆パーティー x 37,939→38,322 · total 51,203→51,586 · 272→271위
     (counts 불변 — 팀 수·플랫폼 실측 팀 수 그대로).
   · 금지 출처(idol-report.com · liveidol.blog) 0건.

표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
import sys  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import idol_ja_ko  # noqa: E402

TEAM = "おちゃメンタル☆パーティー"
TEAM_KEY = "おちゃメンタルパーティー"
MEI_HANDLE = "ochapa_mei"
MIKU_HANDLE = "ochapa_miku"
MIKU_NAME = "椎名みく"
MIKU_KO = "시이나미쿠"
X = 383
IG = 97    # 2027-01-02 미유 신규 IG 실측(97) — 로그인 벽 우회 수집
TT = 90
TOTAL = X + IG + TT


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class HinataMeiMikuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.mf = _load("data/idol_member_followers.json")
        cls.ms = _load("data/idol_member_sns.json")
        cls.tot = _load("data/idol_sns_totals.json")
        cls.ms_rep = _load("data/member_sns_totals_report.json")
        cls.snap = _load("data/follower_snapshots/2027-01-01.json")
        cls.pby = {t["name"]: t for t in cls.prof["teams"]}
        cls.tby = {t["name"]: t for t in cls.teams["teams"]}
        cls.mf_member = {m["handle"]: m for m in cls.mf["members"]}
        cls.mf_team = {t["name"]: t for t in cls.mf["teams"]}
        cls.ms_by = {m["handle"]: m for m in cls.ms["members"]}
        cls.tot_by = {t["name"]: t for t in cls.tot["teams"]}

    # ---------- ① 日向めい → 히나타메이 ----------
    def test_hinata_mei_nameko(self):
        p = self.pby[TEAM]
        t = self.tby[TEAM]
        mei_p = next(m for m in p["memberProfiles"] if m["name"] == "日向めい")
        self.assertEqual(mei_p["nameKo"], "히나타메이")
        self.assertEqual(p["membersKo"][p["members"].index("日向めい")], "히나타메이")
        self.assertEqual(t["membersKo"][t["members"].index("日向めい")], "히나타메이")
        mei_t = next(m for m in t["memberProfiles"] if m["name"] == "日向めい")
        self.assertEqual(mei_t["nameKo"], "히나타메이")
        # 랭킹 데이터(재빌드)도 같은 표기 · 나머지 5명 표기는 그대로
        mf_m = self.mf_member[MEI_HANDLE]
        self.assertEqual(mf_m["name"], "日向めい")
        self.assertEqual(mf_m["nameKo"], "히나타메이")
        self.assertEqual(p["membersKo"], ["야마카와사쿠라", "토야마미오카", "히나타메이",
                                          "후지미야유나", "아오바코스즈", "시이나미쿠"])
        # 생성 파이프라인(PHRASE_KO)
        self.assertEqual(idol_ja_ko.ja_to_ko("日向めい"), "히나타메이")
        # 잘못된 음역이 팀·프로필·랭킹 데이터에 남지 않는다
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json"):
            self.assertNotIn("휴우가메이", (ROOT / rel).read_text(encoding="utf-8"), rel)
        # 日向 의 다른 읽기(로마자 근거 있는 그대로)는 건드리지 않았다 — 日向すい 휴우가스이
        self.assertEqual(idol_ja_ko.ja_to_ko("日向すい"), "휴우가스이")

    # ---------- ② 椎名みく X 실측 → 멤버·팀 랭킹 ----------
    def test_x_member_and_team_in_followers(self):
        m = self.mf_member[MIKU_HANDLE]
        self.assertEqual(m["name"], MIKU_NAME)
        self.assertEqual(m["nameKo"], MIKU_KO)
        self.assertEqual(m["team"], TEAM)
        self.assertEqual(m["teamKey"], TEAM_KEY)
        self.assertEqual(m["followers"], X)
        self.assertEqual(m["xUrl"], "https://x.com/ochapa_miku")
        self.assertEqual(m["photo"], "assets/teams/ochamental-m8.webp")
        self.assertTrue((ROOT / m["photo"]).is_file())
        self.assertEqual(m["checkedAt"], "2027-01-01T21:47:00+09:00")
        self.assertEqual(m["rank"], 6581)  # 2027-01-03 숨은 대어 배치2 68명 편입으로 6514→6581
        self.assertEqual(m["tierRank"], 6024)  # 2027-01-03 숨은 대어 배치2 68명 편입으로 5957→6024
        self.assertTrue(m["isNew"])
        self.assertIsNone(m["rankDelta"])
        self.assertIsNone(m["followersDelta"])
        t = self.mf_team[TEAM]
        live.assert_followers_team_invariant(self, t)
        self.assertEqual(t["memberCount"], 6)
        self.assertEqual(t["countedMembers"], 6)         # 5 → 6
        self.assertFalse(t["partial"])                   # partial True → False
        self.assertEqual(t["memberHandles"], ["ochapa_yuna2", "ochapa_mioka", "ochapa_sakura",
                                              "ochapa_mei", "ochapa_kosuzu", "ochapa_miku"])
        self.assertEqual(t["memberHandles"].count(MIKU_HANDLE), 1)
        self.assertEqual(t["rank"], 309)  # 2027-01-03 숨은 대어 배치2 68명 편입으로 287→309
        self.assertEqual(t["tierRank"], 255)  # 2027-01-03 숨은 대어 배치2 68명 편입으로 233→255
        self.assertTrue(t["memberCompositionChanged"])   # 신멤버 1명 추가 — 공통 멤버 5명 기준 증감
        self.assertEqual(t["membersAddedCount"], 1)
        self.assertEqual(t["membersRemovedCount"], 0)
        self.assertEqual(t["membersComparedCount"], 5)

    def test_followers_counts_and_snapshot(self):
        c = self.mf["counts"]
        live.assert_member_followers_invariants(self)
        self.assertEqual([m["rank"] for m in self.mf["members"]], list(range(1, len(self.mf["members"]) + 1)))
        self.assertIn("ochapa_miku", self.snap["members"])
        self.assertEqual(self.snap["members"]["ochapa_miku"], {"rank": 6195, "followers": X, "tier": "underground"})
        st = self.snap["teams"][TEAM_KEY]
        self.assertEqual(st["followersSum"], 38322)
        self.assertEqual(st["members"], ["ochapa_yuna2", "ochapa_mioka", "ochapa_sakura",
                                         "ochapa_mei", "ochapa_kosuzu", "ochapa_miku"])
        self.assertEqual(len(self.snap["members"]), 6945)   # 2027-01-01 스냅샷(그날 6,945명)

    # ---------- ③ 멤버 SNS(멀티 토글) — IG 미수집은 null ----------
    def test_member_sns_record(self):
        rec = self.ms_by[MIKU_HANDLE]
        self.assertEqual(rec["rank"], 6581)  # 2027-01-03 숨은 대어 배치2 68명 편입으로 6514→6581
        self.assertEqual(rec["x"], X)
        self.assertEqual(rec["instagram"], IG)           # 2027-01-02 미유 신규 IG 실측 97
        self.assertEqual(rec["tiktok"], TT)
        self.assertEqual(rec["total"], TOTAL)            # 570 = 383 + 97 + 90
        self.assertEqual(rec["platforms"], ["x", "instagram", "tiktok"])
        self.assertEqual(rec["uncollected"], [])
        self.assertEqual(rec["badge"], "X+IG+TT")
        self.assertEqual(rec["instagramUrl"], "https://www.instagram.com/ochapa_miku/")
        self.assertEqual(rec["tiktokUrl"], "https://www.tiktok.com/@ochapa_miku")
        self.assertEqual(rec["rank"], self.mf_member[MIKU_HANDLE]["rank"])
        c = self.ms["counts"]
        live.assert_member_sns_invariants(self)
        self.assertEqual([m["rank"] for m in self.ms["members"]], list(range(1, len(self.ms["members"]) + 1)))
        for m in self.ms["members"]:
            self.assertEqual(m["rank"], self.mf_member[m["handle"]]["rank"], m["handle"])

    def test_member_sns_report_sha_and_source(self):
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.ms_rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.ms_rep["outBytes"], len(raw))
        self.assertTrue(self.ms_rep.get("allPass"))
        live.assert_member_sns_invariants(self)
        self.assertEqual(self.ms["sources"]["x"]["checkedAtLabel"], "2027-01-03 02:40 JST")  # 숨은 대어 배치2 X 실측(2027-01-03 02:40) 반영
        man = [m for m in self.ms["sources"]["tiktok"].get("manualAdds", []) if m.get("handle") == MIKU_HANDLE]
        self.assertEqual(len(man), 1)
        self.assertEqual(man[0]["followers"], TT)
        self.assertEqual(man[0]["url"], "https://www.tiktok.com/@ochapa_miku")
        self.assertEqual(man[0]["verifiedAt"], "2027-01-01")
        self.assertIn("statsV2", man[0]["source"])

    # ---------- ④ SNS 합계 랭킹 ----------
    def test_sns_totals_team(self):
        t = self.tot_by[TEAM]
        # 실측 수치는 자동 재실측으로 변동 → 양수 정수 여부와 합계 불변식만 확인
        for k in ("x", "youtube", "tiktok"):
            self.assertIsInstance(t[k], int, k)
            self.assertGreater(t[k], 0, k)
        self.assertIsNone(t["instagram"])
        self.assertEqual(t["total"], sum(t.get(k) or 0 for k in ("x", "youtube", "instagram", "tiktok")))
        self.assertEqual(t["badge"], "X+YT+TT")
        self.assertEqual(t["platforms"], ["x", "youtube", "tiktok"])
        self.assertEqual(t["uncollected"], ["instagram"])
        self.assertIsInstance(t["rank"], int)
        self.assertIsInstance(t["tierRank"], int)
        self.assertIn("GANGDEMIC", self.tot_by)
        c = self.tot["counts"]
        live.assert_sns_totals_invariants(self)
        self.assertEqual([r["rank"] for r in self.tot["teams"]], list(range(1, len(self.tot["teams"]) + 1)))

    # ---------- ⑤ 정직성 가드 ----------
    def test_honesty_no_guess_no_forbidden_sources(self):
        # 미수집을 0 으로 채우지 않았다 — IG 는 2027-01-02 미유 실측 97(양수 정수)로 들어왔고 합계에 포함
        rec = self.ms_by[MIKU_HANDLE]
        self.assertEqual(rec["instagram"], IG)
        self.assertIn("instagram", rec["platforms"])
        self.assertEqual(rec["total"], rec["x"] + rec["instagram"] + rec["tiktok"])
        # 값은 실측 스냅샷(양수 정수) 그대로
        self.assertIsInstance(rec["x"], int)
        self.assertGreater(rec["x"], 0)
        self.assertIsInstance(rec["tiktok"], int)
        self.assertGreater(rec["tiktok"], 0)
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json",
                    "data/idol_member_sns.json", "data/idol_sns_totals.json",
                    "data/member_sns_totals_report.json", "scripts/idol_ja_ko.py"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for bad in ("idol-report.com", "liveidol.blog"):
                self.assertNotIn(bad, text, rel)


if __name__ == "__main__":
    unittest.main()
