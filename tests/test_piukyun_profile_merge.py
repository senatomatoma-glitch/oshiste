# -*- coding: utf-8 -*-
"""ぴぅきゅーん 공식 프로필·멤버 3명·4대 SNS·공식 X 아바타 병합(2026-12-31) 회귀 테스트.

- data/idol_team_profiles.json 의 기존 T-399 스텁 행(name/base/baseKo/evidence)을 같은 자리에서 보강.
  · 공식 X @piukyun_idol · 공식 숍 https://piukyun0000.base.shop/categories/7770088 (4대 SNS 중 확인된 것은 X 만 — 추측 0)
  · 멤버 3명: 美月もか(@Piukyun_moka) · 海老茶まいる(@Piukyun_mairu) · 姫宮希乃花(@Piukyun_nonoka)
  · memberProfiles 3명: X · Instagram · TikTok · 공식 X 아바타(300×300 VP8 webp · sha256)
- 프로필 수 무변경(2,541) · 새 행 0 · totalMembers 8,110 → 8,113 (Σ memberProfiles +3).
- ぴゅきゅーん은 T-399 스텁 프로필이 이미 있어 커버리지 3,435 / 3,535 = 97.17% 그대로(≥ 97.17%).
- 보호: 멤버 3명 모두 성인(2006년생 20세 2명 + 최연소 20세 확인으로 20세 이상 1명) → 보호 플래그 0.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import re
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name
TEAM = "ぴぅきゅーん"
LINKS = {
    "x": "https://x.com/piukyun_idol",
    "shop": "https://piukyun0000.base.shop/categories/7770088",
}
MEMBERS = ["美月もか", "海老茶まいる", "姫宮希乃花"]
MEMBERS_KO = ["미즈키 모카", "에비차 마이루", "히메미야 노노카"]
MEMBER_PROFILES = (
    ("美月もか", "미즈키 모카", "https://x.com/Piukyun_moka", "https://www.instagram.com/m_moka616/",
     "https://www.tiktok.com/@m_moka616", "assets/teams/te7131935-m1.webp"),
    ("海老茶まいる", "에비차 마이루", "https://x.com/Piukyun_mairu", "https://www.instagram.com/ebie_252/",
     "https://www.tiktok.com/@awawa_252", "assets/teams/te7131935-m2.webp"),
    ("姫宮希乃花", "히메미야 노노카", "https://x.com/Piukyun_nonoka", "https://www.instagram.com/3x0ce0/",
     "https://www.tiktok.com/@pyonnno", "assets/teams/te7131935-m3.webp"),
)
PHOTOS = {
    "assets/teams/te7131935.webp": "ddace2f3640c6d95aaa4aad6627a4769cc5ce33f1e3d4789be5a94334167a6e0",
    "assets/teams/te7131935-m1.webp": "9a7e972bdc31b9ff53a94f7fa6948f348b4c5ebb1398f8fd685e0f1bce979259",
    "assets/teams/te7131935-m2.webp": "94bbf8b96956f0cfb5c1f70e3d5090724891d6542ea2e9b5a2f23444e495684e",
    "assets/teams/te7131935-m3.webp": "eb71e7a2072bd44c457cbdd2cc6f804d47e45601f6d80ff0d21a59afa1314267",
}
TEAM_PHOTO = "assets/teams/te7131935.webp"
KIDS = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    ms = json.loads((ROOT / "data" / "idol_member_sns.json").read_text(encoding="utf-8"))
    summary = json.loads((ROOT / "data" / "targets" / "summary.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, ms, summary, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "ms", "summary", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class PiukyunProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.ms, cls.summary,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_profile_row(self):
        p = self.pby.get(NORM(TEAM))
        self.assertIsNotNone(p)
        self.assertEqual(p.get("category"), "underground")
        self.assertEqual(p.get("target_type"), "idol")
        self.assertEqual(p.get("links"), LINKS)
        self.assertEqual(p.get("members"), MEMBERS)
        self.assertEqual(p.get("membersKo"), MEMBERS_KO)
        self.assertEqual(p.get("memberCount"), 3)
        self.assertEqual(p.get("photo"), TEAM_PHOTO)
        self.assertEqual(p.get("photoSource"), "official_x_avatar")
        self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"))
        self.assertTrue(p.get("bio"))
        self.assertTrue(p.get("bioJa"))
        ev = p.get("evidence") or ""
        self.assertIn("piukyun_idol", ev)
        self.assertIn("piukyun0000.base.shop", ev)
        self.assertIn("초등학생 이하 의심 0건", ev)
        self.assertNotIn("idol-report.com", ev)
        # 팀 단위 4대 SNS — 확인된 X 만(YouTube·Instagram·TikTok 키 없음 · 추측 0)
        for k in ("youtube", "instagram", "tiktok"):
            self.assertNotIn(k, p.get("links") or {}, k)

    def test_member_profiles(self):
        p = self.pby[NORM(TEAM)]
        mps = p.get("memberProfiles") or []
        self.assertEqual(len(mps), 3)
        for mp, (name, nameko, x, ig, tt, photo) in zip(mps, MEMBER_PROFILES):
            self.assertEqual(mp.get("name"), name)
            self.assertEqual(mp.get("nameKo"), nameko)
            self.assertEqual(mp.get("xUrl"), x)
            self.assertEqual(mp.get("instagramUrl"), ig)
            self.assertEqual(mp.get("tiktokUrl"), tt)
            self.assertEqual(mp.get("photo"), photo)
            self.assertEqual(mp.get("photoSource"), "official_x_avatar")
            self.assertTrue(str(mp.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"))
            self.assertIn(name, p.get("members") or [])
            for k in ("xUrl", "instagramUrl", "tiktokUrl"):
                self.assertTrue(str(mp.get(k)).startswith("https://"), (name, k))
            # IG 추적 쿼리 금지
            self.assertNotIn("?", mp.get("instagramUrl") or "")
        # 보호 플래그 0 (전원 성인)
        for mp in mps:
            self.assertIsNot(mp.get("excludeFromRanking"), True, mp.get("name"))
            self.assertIsNot(mp.get("excludeFromPromotion"), True, mp.get("name"))
        for k in ("hidePhotosAndMemberX", "excludeFromRanking", "excludeFromPromotion", "privacyNotice"):
            self.assertFalse(p.get(k), k)

    def test_photos(self):
        self.assertEqual(len(PHOTOS), 4)
        for rel, exp_sha in PHOTOS.items():
            fp = ROOT / rel
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, rel)
            raw = fp.read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha, rel)
            self.assertEqual(raw[:4], b"RIFF", rel)
            self.assertEqual(raw[8:12], b"WEBP", rel)
            self.assertEqual(raw[12:16], b"VP8 ", rel)
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, rel)
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, rel)

    def test_team_row(self):
        row = self.tby.get(NORM(TEAM))
        self.assertIsNotNone(row)
        self.assertIsNone(row.get("aliasOf"))
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(row.get("category"), "underground")
        p = self.pby[NORM(TEAM)]
        self.assertEqual(row.get("photo"), p.get("photo"))
        self.assertEqual(row.get("links") or {}, p.get("links") or {})
        self.assertEqual(row.get("members"), p.get("members"))
        self.assertEqual(row.get("membersKo"), p.get("membersKo"))
        self.assertEqual(len(row.get("memberProfiles") or []), 3)
        self.assertEqual(row.get("bioJa"), p.get("bioJa"))
        self.assertGreaterEqual(row.get("eventCount") or 0, 1)

    def test_profile_language_purity(self):
        p = self.pby[NORM(TEAM)]
        self.assertFalse(has_ja(p.get("bio", "")))
        self.assertFalse(has_ko(p.get("bioJa", "")))
        for x in p.get("members") or []:
            self.assertFalse(has_ko(x))
        for x in p.get("membersKo") or []:
            self.assertFalse(has_ja(x))

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("{") and '"name": "ぴぅきゅーん"' in s:
                row = json.loads(s.rstrip(","))
                self.assertEqual(row.get("name"), TEAM)
                break
        else:
            self.fail("ぴぅきゅーん 행이 한 줄 JSON 으로 없다")

    def test_sns_targets_queue_updated(self):
        # 2026-12-31 라운드28 병합 뒤 + 아이미 delta2 9팀 → aimi 817 · miyu_instagram 968.
        self.assertEqual(self.summary["totalTeams"], 2599)
        self.assertEqual(self.summary["canonicalTeams"], 2541)  # 2027-01-01 new_sns_scan 후속 최소 프로필 2팀(七瀬美澪·花園ひまり) → 2539→2541
        self.assertEqual(self.summary["targets"]["aimi_missing_youtube"]["rows"], 859)  # 2027-01-01 new_sns_scan 반영 + 최소 프로필 2팀(YouTube 없음) → 859
        self.assertEqual(self.summary["targets"]["miyu_instagram_targets"]["rows"], 1102)  # 2027-01-01 new_sns_scan IG 126건 병합 → 1102
        self.assertEqual(self.summary["targets"]["tiktok_targets"]["rows"], 1074)  # 2027-01-01 new_sns_scan TikTok 158건 병합 → 1074
        self.assertEqual(self.summary["targets"]["miyu_member_ig_targets"]["rows"], 3167)
        rows = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        hit = [r for r in rows if r.startswith(TEAM + ",")]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0], "ぴぅきゅーん,underground,https://x.com/piukyun_idol,,")
        # profilesSha256 = 현재 프로필 파일 sha256
        sha = hashlib.sha256((ROOT / "data" / "idol_team_profiles.json").read_bytes()).hexdigest()
        self.assertEqual(self.summary["profilesSha256"], sha)

    def test_ranking_totals_consistent(self):
        total_mp = sum(len(t.get("memberProfiles") or []) for t in self.prof_doc["teams"])
        self.assertEqual(total_mp, 8076)
        self.assertEqual(self.mf["coverage"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["counts"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["coverage"]["ratio"], round(7045 / 8076.0, 4))
        self.assertEqual(self.mf["coverage"]["collected"], 7045)
        self.assertEqual(self.mf["counts"]["members"], 6944)
        self.assertEqual(self.mf["counts"]["teams"], 1386)
        self.assertEqual(self.mf["counts"]["partialTeams"], 156)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1230)

    def test_idol_coverage_floor(self):
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        # 2026-12-31 22:29 자동싱크로 신규 idol 팀 11개 추가(3,530→3,541) → 커버 3,439 = 97.12% · 빈 idol 102 · 팀 5,097 · 프로필 2,541.
        self.assertEqual(len(self.prof_doc["teams"]), 2599)
        # 2027-01-01 자정 롤오버 자동싱크: 신규 idol 팀 234개(3,541→3,775) · 팀 5,324 · 커버 3,449 = 91.36% · 빈 idol 326.
        # 팀 목록은 자동싱크마다 늘 수 있다(2027-01-01 10:21 싱크: 팀 5,324→5,325) — missing_profiles 계약 데이터와 정합성으로 확인한다.
        mp = json.loads((ROOT / "data" / "targets" / "missing_profiles.json").read_text(encoding="utf-8"))
        self.assertEqual(len(teams), self.teams_doc["counts"]["teams"])
        self.assertEqual(len(idol_teams), mp["totalIdolTeams"])
        self.assertEqual(len(covered), mp["coveredIdolTeams"])
        self.assertEqual(round(len(covered) / len(idol_teams) * 100, 2), mp["coveragePct"])
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 91.3)
        self.assertEqual(len(idol_teams) - len(covered), mp["totalEmpty"])

    def test_tiktok_and_protected_regressions(self):
        self.assertEqual(self.ms["counts"]["tiktok"], 2879)
        xig = [m for m in self.ms["members"] if m.get("x") is not None and m.get("instagram") is not None]
        with_tt = [m for m in xig if m.get("tiktok") is not None]
        self.assertEqual(round(len(with_tt) / len(xig) * 100, 2), 82.99)
        # 키즈 3팀 프로필 0건 · 빈 팀 행 그대로
        for k in KIDS:
            self.assertNotIn(NORM(k), self.pby, k)
        # 금지 출처 0건
        for fn in ("idol_team_profiles.json", "idol_teams.json"):
            txt = (ROOT / "data" / fn).read_text(encoding="utf-8")
            self.assertNotIn("idol-report.com", txt, fn)

    def test_vol629_regressions(self):
        # 257cba26 회귀 0 — kw-mark 같은 키워드 반복 0 · 会場+Googleマップ 중복 0 · 公式ページでご確認 2회+ 0
        kw_re = re.compile(r'<mark class="kw-mark">(.*?)</mark>')
        kw_dup = 0
        venue_dup = 0
        confirm_dup = 0
        docs = []
        for fp in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
            docs.append(json.loads(fp.read_text(encoding="utf-8")))
        for doc in docs:
            for h in doc.get("html") or []:
                seen = set()
                for m in kw_re.finditer(h):
                    key = m.group(1).strip().lower()
                    if key in seen:
                        kw_dup += 1
                        break
                    seen.add(key)
                if h.count('class="venue-map-link') > 1:
                    venue_dup += 1
                if h.count("公式ページでご確認") > 1:
                    confirm_dup += 1
        self.assertEqual(kw_dup, 0)
        self.assertEqual(venue_dup, 0)
        self.assertEqual(confirm_dup, 0)


if __name__ == "__main__":
    unittest.main()
