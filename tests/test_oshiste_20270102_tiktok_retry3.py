# -*- coding: utf-8 -*-
"""오시스테 TikTok 정상 계정 3명 재반영 (2027-01-02 · 접수 큐 101행 후속).

2026-12-31 TikTok 2차 검수에서 not_found(10221)로 빠졌던 3개 계정을
2027-01-02 12:44~12:46 JST 공개 HTML(`__UNIVERSAL_DATA_FOR_REHYDRATION__` →
`webapp.user-detail.statusCode 0` · `uniqueId` 일치 · `statsV2.followerCount`)로 재실측해 반영했다.

  1. 仁科茉彩 (FES☆TIVE · X @maaya_festive) TikTok @58maaya58 — 20,726
  2. 皇死楼 (Dusk · X @dusk__siro) TikTok @sirocha_s — 1,502
  3. 鈴木恋奈 (SKE48 · X @kokochan_1228) TikTok @kokochan_557 — 1,167

- data/idol_member_sns.json: 3명 tiktok·tiktokUrl 반영 · counts tiktok 3,188→3,191
  · badges X+IG 536→533 · X+IG+TT 2,532→2,535 · uncollected tiktok 4,115→4,112
- data/sns_not_found.json: member.tiktok 에서 같은 3개 URL 제거(128→125 · total 162→159)
- data/idol_team_profiles.json · data/idol_teams.json: 3명 memberProfiles.tiktokUrl 추가(3,125→3,128)
- 추정치 0 · 0 채우기 0 · 금지 출처 0.
"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CASES = {
    "maaya_festive": {
        "name": "仁科茉彩", "team": "FES☆TIVE", "tiktok": 20726,
        "url": "https://www.tiktok.com/@58maaya58",
    },
    "dusk__siro": {
        "name": "皇死楼", "team": "Dusk", "tiktok": 1502,
        "url": "https://www.tiktok.com/@sirocha_s",
    },
    "kokochan_1228": {
        "name": "鈴木恋奈", "team": "SKE48", "tiktok": 1167,
        "url": "https://www.tiktok.com/@kokochan_557",
    },
}


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class TikTokRetry3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms = _load("data/idol_member_sns.json")
        cls.rep = _load("data/member_sns_totals_report.json")
        cls.nf = _load("data/sns_not_found.json")
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams = _load("data/idol_teams.json")
        cls.byh = {m["handle"]: m for m in cls.ms["members"]}
        cls.pby = {t["name"]: t for t in cls.prof["teams"]}
        cls.tby = {t["name"]: t for t in cls.teams["teams"]}

    def test_member_sns_records(self):
        for h, c in CASES.items():
            m = self.byh[h]
            self.assertEqual(m["tiktok"], c["tiktok"], h)
            self.assertEqual(m["tiktokUrl"], c["url"], h)
            self.assertEqual(m["badge"], "X+IG+TT", h)
            self.assertEqual(m["platforms"], ["x", "instagram", "tiktok"], h)
            self.assertEqual(m["uncollected"], [], h)
            self.assertEqual(m["total"], m["x"] + m["instagram"] + m["tiktok"], h)

    def test_counts_and_report(self):
        c = self.ms["counts"]
        # 2027-01-03 숨은 대어 배치 19명(+19 · IG+7 · TT+5) → 같은 날 P0·P1 오연결 정정: Pixy 공용 X 레코드 −1 · 팀 공식 IG 2명 제거(IG−2)
        self.assertEqual((c["members"], c["x"], c["instagram"], c["tiktok"]), (7393, 7393, 3081, 3234))  # 2027-01-03 숨은 대어 배치2 68명 편입
        self.assertEqual(c["badges"], {"X": 3621, "X+IG": 538, "X+IG+TT": 2543, "X+TT": 691})  # 2027-01-03 숨은 대어 배치2 68명 편입  # P2 구 塾生 멤버 4명(X 전용) 제거로 X 3597→3593
        self.assertEqual(c["uncollected"], {"instagram": 4312, "tiktok": 4159})  # 2027-01-03 숨은 대어 배치2 68명 편입  # P2 −4
        self.assertEqual(sum(1 for m in self.ms["members"] if m["tiktok"] is not None), 3234)  # 2027-01-03 숨은 대어 배치2 68명 편입
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.rep["outBytes"], len(raw))
        self.assertEqual(self.rep["counts"], c)
        self.assertTrue(self.rep.get("allPass"))
        src = self.ms["sources"]["tiktok"]["retry3_20270102"]
        self.assertEqual([x["tiktok"] for x in src["added"]], [20726, 1502, 1167])
        self.assertEqual([x["uniqueId"] for x in src["added"]], ["58maaya58", "sirocha_s", "kokochan_557"])
        self.assertEqual([x["statusCode"] for x in src["added"]], [0, 0, 0])

    def test_sns_not_found_removed(self):
        lst = self.nf["member"]["tiktok"]
        for c in CASES.values():
            self.assertNotIn(c["url"], lst, c["url"])
        self.assertEqual(len(lst), 125)
        self.assertEqual(self.nf["counts"]["member"]["tiktok"], 125)
        self.assertEqual(self.nf["counts"]["total"]["tiktok"], 125 + self.nf["counts"]["team"]["tiktok"])
        self.assertEqual(self.nf["sources"]["member.tiktok"]["retry3_20270102"]["removed"],
                         [c["url"] for c in CASES.values()])
        # 살아있는 tiktok 값의 URL 이 죽은 링크 목록에 없어야 한다
        dead = {u.rstrip("/").lower() for u in lst}
        for h, c in CASES.items():
            self.assertNotIn(c["url"].lower(), dead, h)

    def test_profiles_and_teams_tiktok_url(self):
        for h, c in CASES.items():
            p = self.pby[c["team"]]
            mp = next(x for x in p["memberProfiles"] if x["name"] == c["name"])
            self.assertEqual(mp.get("tiktokUrl"), c["url"], h)
            t = self.tby[c["team"]]
            mt = next(x for x in t["memberProfiles"] if x["name"] == c["name"])
            self.assertEqual(mt.get("tiktokUrl"), c["url"], h)
        pc = sum(1 for t in self.prof["teams"] for m in (t.get("memberProfiles") or []) if m.get("tiktokUrl"))
        tc = sum(1 for t in self.teams["teams"] for m in (t.get("memberProfiles") or []) if m.get("tiktokUrl"))
        # 2027-01-02 Phase 2(member_sns_url_sync) 가 idol_member_sns 실측(TT>0)의 빈 칸 tiktokUrl 을 채워
        # 프로필 마스터는 3128 → 3456 로 늘었다. 빈 칸만 채우므로 줄지는 않는다(하한만 둔다).
        # 2027-01-03 P0·P1 오연결 정정으로 팀 공식 TT·동료 TT 21건 제거(乃木坂46 18 · ELEVYZ 2 · 碧原りりか 1) → 3445 → P2 별칭 프로필 10개 삭제 → 3435.
        self.assertGreaterEqual(pc, 3435)  # 2027-01-03 P2: 별칭 프로필 10개 삭제로 3445→3435
        self.assertGreaterEqual(tc, 3128)

    def test_no_forbidden_sources(self):
        for rel in ("data/idol_member_sns.json", "data/sns_not_found.json",
                    "data/idol_team_profiles.json", "data/idol_teams.json"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("idol-report.", text, rel)
            self.assertNotIn("liveidol.", text, rel)


if __name__ == "__main__":
    unittest.main()
