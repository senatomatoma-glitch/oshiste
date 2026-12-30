"""🌐 오시스테 SNS 합계 랭킹 데이터·정제·화면 검증 (2026-12-30 #116554 · #116625 · #116738).

대상: scripts/build_sns_totals.py · data/idol_sns_totals.json · data/sns_totals_report.json ·
      ranking.html · assets/ranking.css · assets/ranking.js

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_sns_totals as sns  # noqa: E402

HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def team(name, team_key, tier="underground", region="tokyo", x=1000):
    return {"name": name, "teamKey": team_key, "tier": tier, "region": region,
            "followersSum": x, "photo": "", "category": tier, "base": "", "rank": 1}


class BuildSnsTotalsLogicTests(unittest.TestCase):
    """정제 규칙 — 오매칭·소속사 공용 채널·K-POP·excludeFromRanking·미수집(null)"""

    def setUp(self):
        self.members = {"teams": [
            team("Alpha", "alpha", "major", "tokyo", 100000),
            team("Beta", "beta", "underground", "osaka", 5000),
            team("Gamma", "gamma", "underground", "osaka", 3000),
            team("Delta", "delta", "underground", "tokyo", 2000),
            team("Epsilon", "epsilon", "underground", "tokyo", 1000),
            team("Pixy", "pixy", "underground", "tokyo", 1849),
            team("OROCHI", "orochi", "underground", "nagoya", 4389),
            team("愛探眼影", "aisagasu", "underground", "tokyo", 7601),
            team("Outlier", "outlier", "underground", "tokyo", 1000),
            team("UNDO", "undo", "underground", "tokyo", 2319),
            team("Milky Doll", "milkydoll", "underground", "tokyo", 1292),
            team("プラチナリボン", "platinum", "underground", "osaka", 4875),
            team("ウルトラめっちゃ凄く良いグループ", "ultra", "underground", "tokyo", 5528),
        ]}
        self.profiles = {"teams": [{"name": n, "category": "underground"} for n in (
            "Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Pixy", "OROCHI", "愛探眼影",
            "Outlier", "UNDO", "Milky Doll", "プラチナリボン", "ウルトラめっちゃ凄く良いグループ")]}

    def build(self, yt_items, ig_items):
        yt = {"platform": "youtube", "collectedAt": "2026-12-30T14:28:29+09:00", "items": yt_items}
        ig = {"platform": "instagram", "collectedAt": "2026-12-30T19:29:58+09:00", "items": ig_items}
        return sns.build(yt, ig, self.members, self.profiles)

    def by_name(self, doc):
        return {t["name"]: t for t in doc["teams"]}

    def test_uncollected_is_null_never_zero_and_total_only_adds_collected(self):
        doc, report = self.build(
            yt_items=[{"team": "Alpha", "status": "ok", "subscribers": 200000,
                       "channelId": "c1", "channelTitle": "Alpha Official"}],
            ig_items=[{"team": "Alpha", "status": "ok", "handle": "alpha_ig", "followers": 120000}],
        )
        teams = self.by_name(doc)
        a = teams["Alpha"]
        self.assertEqual((a["x"], a["youtube"], a["instagram"], a["tiktok"], a["total"]),
                         (100000, 200000, 120000, None, 420000))
        self.assertEqual(a["platforms"], ["x", "youtube", "instagram"])
        self.assertEqual(a["uncollected"], ["tiktok"])
        self.assertEqual(a["badge"], "X+YT+IG")
        # 아무것도 수집 못 한 팀 — 0 이 아니라 null(미수집)
        b = teams["Beta"]
        self.assertIsNone(b["youtube"])
        self.assertIsNone(b["instagram"])
        self.assertIsNone(b["tiktok"])
        self.assertEqual(b["total"], 5000)
        self.assertEqual(b["badge"], "X")
        self.assertEqual(b["uncollected"], ["youtube", "instagram", "tiktok"])
        # 모든 팀 tiktok 은 null, 0 값 없음
        for t in doc["teams"]:
            self.assertIsNone(t["tiktok"], t["name"])
            for k in ("youtube", "instagram"):
                self.assertTrue(t[k] is None or t[k] > 0, (t["name"], k, t[k]))
        self.assertEqual(doc["counts"]["badges"], {"X": 12, "X+YT+IG": 1})
        self.assertEqual(doc["counts"]["tiktok"], 0)
        # rank/tierRank
        self.assertEqual(doc["teams"][0]["name"], "Alpha")
        self.assertEqual(doc["teams"][0]["rank"], 1)
        self.assertEqual(doc["teams"][0]["tierRank"], 1)

    def test_badges_cover_all_four_combinations(self):
        doc, _ = self.build(
            yt_items=[
                {"team": "Alpha", "status": "ok", "subscribers": 200000, "channelId": "c1", "channelTitle": "Alpha"},
                {"team": "Beta", "status": "ok", "subscribers": 1000, "channelId": "c2", "channelTitle": "Beta"},
            ],
            ig_items=[
                {"team": "Alpha", "status": "ok", "handle": "alpha", "followers": 50000},
                {"team": "Gamma", "status": "ok", "handle": "gamma", "followers": 800},
            ],
        )
        badges = {t["name"]: t["badge"] for t in doc["teams"]}
        self.assertEqual(badges["Alpha"], "X+YT+IG")
        self.assertEqual(badges["Beta"], "X+YT")
        self.assertEqual(badges["Gamma"], "X+IG")
        self.assertEqual(badges["Epsilon"], "X")
        self.assertEqual(doc["counts"]["badges"], {"X": 10, "X+IG": 1, "X+YT": 1, "X+YT+IG": 1})

    def test_youtube_guards_mismatch_shared_channel_kpop_exclude_status(self):
        doc, report = self.build(
            yt_items=[
                {"team": "Delta", "status": "ok", "subscribers": 5000, "channelId": "shared", "channelTitle": "Agency Channel"},
                {"team": "Epsilon", "status": "ok", "subscribers": 5000, "channelId": "shared", "channelTitle": "Agency Channel"},
                {"team": "Alpha", "status": "hidden", "subscribers": None, "channelId": "x1", "channelTitle": "Alpha"},
                {"team": "Beta", "status": "not_found", "subscribers": None, "channelId": "x2", "channelTitle": None},
                {"team": "NotInRanking", "status": "ok", "subscribers": 99, "channelId": "x3", "channelTitle": "NIR"},
                {"team": "BTS", "status": "ok", "subscribers": 9000000, "excludeFromRanking": True,
                 "channelId": "x4", "channelTitle": "BANGTANTV"},
                {"team": "한글팀", "status": "ok", "subscribers": 50, "channelId": "x5", "channelTitle": "한글"},
                {"team": "Pixy", "status": "ok", "subscribers": 355000, "channelId": "x6", "channelTitle": "PIXY"},
                {"team": "UNDO", "status": "ok", "subscribers": 199, "channelId": "x7", "channelTitle": "BOKU-UNDO【公式】"},
                {"team": "ウルトラめっちゃ凄く良いグループ", "status": "ok", "subscribers": 3270000,
                 "channelId": "x8", "channelTitle": "ウルトラマン公式 ULTRAMAN OFFICIAL by TSUBURAYA PROD."},
            ],
            ig_items=[],
        )
        teams = self.by_name(doc)
        # 모두 미수집(숫자 0 아님)
        for n in ("Delta", "Epsilon", "Alpha", "Beta", "Pixy", "UNDO", "ウルトラめっちゃ凄く良いグループ"):
            self.assertIsNone(teams[n]["youtube"], n)
        counts = report["youtube"]["excluded_counts"]
        self.assertEqual(counts.get("shared_agency_channel"), 2)
        self.assertEqual(counts.get("status_hidden"), 1)
        self.assertEqual(counts.get("status_not_found"), 1)
        self.assertEqual(counts.get("not_in_ranking"), 1)
        self.assertEqual(counts.get("exclude_from_ranking"), 1)
        self.assertEqual(counts.get("kpop_guard"), 1)
        self.assertEqual(counts.get("kpop_channel_mismatch"), 1)
        self.assertEqual(counts.get("mismatch_other_group"), 1)
        self.assertEqual(counts.get("mismatch_official_channel"), 1)
        shared = report["youtube"]["shared_channels"]
        self.assertEqual(len(shared), 1)
        self.assertEqual(sorted(shared[0]["teams"]), ["Delta", "Epsilon"])

    def test_instagram_guards_status_mismatch_outlier_verified_ok(self):
        doc, report = self.build(
            yt_items=[],
            ig_items=[
                {"team": "Alpha", "status": "ok", "handle": "alpha_ig", "followers": 120000},
                {"team": "Beta", "status": "failed", "handle": "beta_ig", "followers": None},
                {"team": "Gamma", "status": "private", "handle": "gamma_ig", "followers": None},
                {"team": "NotInRanking", "status": "ok", "handle": "nir", "followers": 10},
                {"team": "OROCHI", "status": "ok", "handle": "orochi", "followers": 8671415},
                {"team": "プラチナリボン", "status": "ok", "handle": "sanrio_ec_official", "followers": 443850},
                {"team": "Pixy", "status": "ok", "handle": "pixy_official_", "followers": 114340},
                {"team": "UNDO", "status": "ok", "handle": "undohairware", "followers": 32885},
                {"team": "Milky Doll", "status": "ok", "handle": "milkiiprincess", "followers": 49736},
                {"team": "Outlier", "status": "ok", "handle": "brand_account", "followers": 500000},
                {"team": "愛探眼影", "status": "ok", "handle": "yukina0000v", "followers": 739917},
            ],
        )
        teams = self.by_name(doc)
        self.assertEqual(teams["Alpha"]["instagram"], 120000)
        self.assertEqual(teams["Alpha"]["badge"], "X+IG")
        for n in ("Beta", "Gamma", "NotInRanking", "OROCHI", "プラチナリボン", "Pixy", "UNDO", "Milky Doll", "Outlier"):
            if n in teams:
                self.assertIsNone(teams[n]["instagram"], n)
        # 웹에서 본인 계정임을 확인한 愛探眼影(@yukina0000v)은 이상치 가드에서 통과
        self.assertEqual(teams["愛探眼影"]["instagram"], 739917)
        self.assertEqual(teams["愛探眼影"]["badge"], "X+IG")
        counts = report["instagram"]["excluded_counts"]
        self.assertEqual(counts.get("status_failed"), 1)
        self.assertEqual(counts.get("status_private"), 1)
        self.assertEqual(counts.get("not_in_ranking"), 1)
        self.assertEqual(counts.get("mismatch_other_account"), 1)
        self.assertEqual(counts.get("corporate_shared_account"), 1)
        self.assertEqual(counts.get("kpop_mismatch"), 1)
        self.assertEqual(counts.get("brand_account_mismatch"), 1)
        self.assertEqual(counts.get("personal_account_mismatch"), 1)
        self.assertEqual(counts.get("ratio_outlier"), 1)
        self.assertEqual(report["instagram"]["verified_ok"][0]["team"], "愛探眼影")


class SnsTotalsCommittedDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(read("data/idol_sns_totals.json"))
        cls.report = json.loads(read("data/sns_totals_report.json"))
        cls.followers = json.loads(read("data/idol_member_followers.json"))
        cls.teams = cls.doc["teams"]

    def test_schema_and_counts(self):
        doc = self.doc
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["version"], 1)
        self.assertIs(doc["isSample"], False)
        self.assertEqual(doc["sources"]["tiktok"], {"status": "uncollected"})
        # X 랭킹의 모든 그룹(1,390팀)이 SNS 합계에도 있다 — X 가 항상 들어간다
        self.assertEqual(len(self.teams), len(self.followers["teams"]))
        self.assertEqual(doc["counts"]["teams"], len(self.teams))
        self.assertEqual(doc["counts"]["x"], len(self.teams))
        self.assertEqual(doc["counts"]["youtube"], sum(1 for t in self.teams if t["youtube"] is not None))
        self.assertEqual(doc["counts"]["instagram"], sum(1 for t in self.teams if t["instagram"] is not None))
        self.assertEqual(doc["counts"]["tiktok"], 0)
        self.assertEqual(sum(doc["counts"]["badges"].values()), len(self.teams))
        self.assertEqual(set(doc["counts"]["badges"]), {"X", "X+YT", "X+IG", "X+YT+IG"})
        # 2026-12-30 실측 커버리지
        self.assertEqual(doc["counts"]["youtube"], 697)
        self.assertEqual(doc["counts"]["instagram"], 642)
        self.assertEqual(doc["counts"]["youtubeAndInstagram"], 443)
        self.assertEqual(doc["counts"]["badges"],
                         {"X": 494, "X+IG": 199, "X+YT": 254, "X+YT+IG": 443})

    def test_every_team_never_fakes_zero_and_total_is_real_sum(self):
        for i, t in enumerate(self.teams, 1):
            self.assertEqual(t["rank"], i, t["name"])
            for k in ("x", "youtube", "instagram"):
                self.assertTrue(t[k] is None or (isinstance(t[k], int) and t[k] > 0), (t["name"], k, t[k]))
            self.assertIsNotNone(t["x"], t["name"])
            self.assertIsNone(t["tiktok"], t["name"])  # TikTok 미수집 — 0 아님
            expect_total = t["x"] + (t["youtube"] or 0) + (t["instagram"] or 0)
            self.assertEqual(t["total"], expect_total, t["name"])
            expect_platforms = ["x"] + (["youtube"] if t["youtube"] is not None else []) + (
                ["instagram"] if t["instagram"] is not None else [])
            self.assertEqual(t["platforms"], expect_platforms, t["name"])
            expect_uncollected = (["youtube"] if t["youtube"] is None else []) + (
                ["instagram"] if t["instagram"] is None else []) + ["tiktok"]
            self.assertEqual(t["uncollected"], expect_uncollected, t["name"])
            label = {"x": "X", "youtube": "YT", "instagram": "IG"}
            self.assertEqual(t["badge"], "+".join(label[p] for p in t["platforms"]), t["name"])
            self.assertIn("tiktok", t["uncollected"])
        # 내림차순 정렬(동률이면 X 큰 순)
        keys = [(-t["total"], -t["x"], t["name"]) for t in self.teams]
        self.assertEqual(keys, sorted(keys))

    def test_teams_match_x_ranking_values_and_guards(self):
        by_key = {t["teamKey"]: t for t in self.teams}
        for ft in self.followers["teams"]:
            st = by_key.get(ft["teamKey"])
            self.assertIsNotNone(st, ft["name"])
            self.assertEqual(st["x"], ft["followersSum"], ft["name"])
            self.assertEqual(st["tier"], ft["tier"], ft["name"])
            self.assertEqual(st["region"], ft["region"], ft["name"])
            self.assertFalse(HANGUL.search(st["name"]), st["name"])  # K-POP 가드 유지
        # 대표 실측값
        love = by_key["love"]
        self.assertEqual((love["x"], love["youtube"], love["instagram"], love["total"]),
                         (4178328, 935000, 1011933, 6125261))
        self.assertEqual(love["badge"], "X+YT+IG")
        cutie = by_key["cutiestreet"]
        self.assertIsNone(cutie["youtube"])  # @cutiestreet 개인 계정(오매칭) 제외 → 미수집
        self.assertEqual(cutie["instagram"], 829506)
        self.assertEqual(cutie["badge"], "X+IG")
        # 정제로 빠진 대표 팀들 — 숫자가 들어가지 않고 미수집(null)
        for key, field in (("orochi", "instagram"), ("pixy", "youtube"), ("pixy", "instagram"),
                           ("undo", "youtube"), ("undo", "instagram"), ("milkydoll", "instagram")):
            self.assertIsNone(by_key[key][field], (key, field))
        self.assertIsNone(by_key["orochi"]["instagram"])
        self.assertEqual(by_key["orochi"]["youtube"], 1840)  # YT 는 정상 채널(OROCHiSM)
        self.assertEqual(by_key["pixy"]["badge"], "X")
        self.assertEqual(by_key["undo"]["badge"], "X")
        # Verified OK — 愛探眼影 유키나 본인 계정은 유지
        aisagasu = [t for t in self.teams if t["name"] == "愛探眼影"][0]
        self.assertEqual(aisagasu["instagram"], 739917)
        self.assertEqual(aisagasu["youtube"], 114000)

    def test_cleaning_report_records_every_exclusion(self):
        yt = self.report["youtube"]
        ig = self.report["instagram"]
        self.assertEqual(yt["total_items"], 913)
        self.assertEqual(yt["valid_teams"], 697)
        self.assertEqual(ig["total_items"], 918)
        self.assertEqual(ig["valid_teams"], 642)
        yc = yt["excluded_counts"]
        self.assertEqual(yc.get("exclude_from_ranking"), 7)
        self.assertEqual(yc.get("mismatch_official_channel"), 1)
        self.assertEqual(yc.get("kpop_channel_mismatch"), 1)
        self.assertEqual(yc.get("mismatch_other_group"), 1)
        self.assertEqual(yc.get("status_hidden"), 6)  # CUTIE STREET 은 개인 계정 오매칭으로 분류
        self.assertEqual(yc.get("mismatch_private_account"), 1)
        self.assertEqual(yc.get("status_not_found"), 17)
        self.assertEqual(yc.get("status_video_url"), 3)
        self.assertEqual(len(yt["shared_channels"]), 14)
        self.assertEqual(sum(len(g["teams"]) for g in yt["shared_channels"]), 33)
        self.assertEqual(yc.get("shared_agency_channel"), 33)
        # 공용 채널 팀들은 youtube 가 전부 null
        by_name = {t["name"]: t for t in self.teams}
        for g in yt["shared_channels"]:
            for name in g["teams"]:
                self.assertIsNone(by_name[name]["youtube"], name)
        # ウルトラ·CUTIE STREET 오매칭 기록
        excluded = {(e["team"], e["reason"]) for e in yt["excluded"]}
        self.assertIn(("ウルトラめっちゃ凄く良いグループ", "mismatch_official_channel"), excluded)
        self.assertIn(("CUTIE STREET", "mismatch_private_account"), excluded)
        ic = ig["excluded_counts"]
        self.assertEqual(ic.get("status_failed"), 22)
        self.assertEqual(ic.get("status_not_found"), 10)
        self.assertEqual(ic.get("status_private"), 2)
        self.assertEqual(ic.get("non_account_handle"), 1)
        for reason in ("mismatch_other_account", "corporate_shared_account", "kpop_mismatch",
                       "brand_account_mismatch", "personal_account_mismatch"):
            self.assertEqual(ic.get(reason), 1, reason)
        # reason 별 합 = 전체 항목 수(빠진 항목 없음)
        self.assertEqual(sum(yc.values()) + yt["valid_teams"], yt["total_items"])
        self.assertEqual(sum(ic.values()) + ig["valid_teams"], ig["total_items"])


class SnsRankingPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("ranking.html")
        cls.js = read("assets/ranking.js")
        cls.css = read("assets/ranking.css")
        cls.ja = read("ranking-ja.html")

    def test_tab_and_panel_markup_ko_ja(self):
        for needle in ('id="rk-panel-sns"', 'id="rk-sns-list"', 'id="rk-sns-result"', 'id="rk-sns-empty"',
                       'data-rk-tab="sns"', 'aria-controls="rk-panel-sns"', 'id="rk-tab-sns"',
                       'data-ko="🌐 SNS 합계" data-ja="🌐 SNS合計"', 'role="tabpanel"'):
            self.assertIn(needle, self.html, needle)
        # 기본 탭은 X 랭킹(멤버) 유지 — SNS 패널은 hidden
        self.assertRegex(self.html, r'<button class="rk-tab active"[^>]*data-rk-tab="members"[^>]*aria-selected="true"')
        self.assertRegex(self.html, r'<section class="rk-panel" id="rk-panel-sns"[^>]*hidden>')
        # 안내문: 미수집(0 아님) · 조합 배지 설명, 한/일 쌍
        self.assertIn("'미수집'으로 표시하고 합계에서 빼요", self.html)
        self.assertIn("「未収集」と表示し、合計には含めません", self.html)
        self.assertIn("X+YT+IG", self.html)
        # 탭 순서: 멤버 → 그룹 합계 → SNS 합계
        order = [self.html.index('data-rk-tab="%s"' % t) for t in ("members", "teams", "sns")]
        self.assertEqual(order, sorted(order))
        # 신규 data-ko/data-ja 짝이 모두 깨끗(한쪽에 다른 언어 0)
        for m in re.finditer(r'data-ko="([^"]*)" data-ja="([^"]*)"', self.html):
            self.assertIsNone(JA.search(m.group(1)), m.group(1))
            self.assertIsNone(HANGUL.search(m.group(2)), m.group(2))

    def test_js_supports_sns_tab_and_region_rank(self):
        for needle in ("SNS_DATA_URL", 'data/idol_sns_totals.json', "snsRowHtml", "snsMetaHtml",
                       "snsBadgeHtml", "visibleSnsTeams", "regionRankActive", "originRankLabel",
                       "noteWrapHtml", "rk-sns-list", "rk-sns-result", "rk-sns-empty",
                       "snsUncollected", "미수집", "未収集", "sns-cov", "rank-subrank",
                       "data-origin-rank", "data-sns-badge", "rankPosHtml(",
                       "tab === \"sns\"", "loadSns", "rk-period-chips"):
            self.assertIn(needle, self.js, needle)
        # SNS 합계 탭에서는 기간 탭·등락 안내를 숨긴다
        self.assertIn("periodChips.hidden = state.tab === \"sns\"", self.js)
        # 안내문 문구 wrap — 東京·す。가 한 span 안에 있어 중간에서 끊기지 않는다
        self.assertIn('"東京・"', self.js)
        self.assertIn('"今後見直す場合があります。"', self.js)
        ko_block = self.js.split("ko: {")[1].split("ja: {")[0]
        ja_block = self.js.split("ja: {")[1]
        self.assertIsNone(HANGUL.search(ja_block.split("\n  };")[0]), "ja STR 에 한글")
        self.assertNotIn("未収集", ko_block)

    def test_css_for_sns_and_region_rank(self):
        for sel in ('.rk-tab[data-rk-tab="sns"]', ".rk-nb", ".rank-pos.regional",
                    ".rank-no.regional", ".rank-subrank", ".rank-badge.sns-cov",
                    ".sns-plat", ".sns-plat.uncollected"):
            self.assertIn(sel, self.css, sel)
        rule = re.search(r"\.rk-nb\s*\{([^}]*)\}", self.css)
        self.assertTrue(rule and "nowrap" in rule.group(1))
        # 랭킹 버전 bump
        self.assertIn("assets/ranking.js?v=20261230e", self.html)
        self.assertIn("assets/ranking.css?v=20261230e", self.html)
        self.assertNotIn("assets/ranking.js?v=20261230d", self.html)

    def test_ja_stub_still_redirects_to_ja_ranking(self):
        self.assertIn('window.location.replace("ranking.html?" + rest.join("&"))', self.ja)
        self.assertIn("ranking.html?lang=ja", self.ja)
        self.assertEqual(HANGUL.findall(self.ja), [])


if __name__ == "__main__":
    unittest.main()
