"""🌐 오시스테 SNS 합계 랭킹 데이터·정제·화면 검증 (2026-12-30 #116554 · #116625 · #116738 · TikTok 통합).

대상: scripts/build_sns_totals.py · data/idol_sns_totals.json · data/sns_totals_report.json ·
      ranking.html · assets/ranking.css · assets/ranking.js

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import csv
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


def tt_item(name, followers, url, status="ok", note="", **extra):
    rec = {"team": name, "tiktok_url": url, "followers": followers, "status": status, "note": note}
    rec.update(extra)
    return rec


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

    def build(self, yt_items, ig_items, tt_items=None):
        yt = {"platform": "youtube", "collectedAt": "2026-12-30T14:28:29+09:00", "items": yt_items}
        ig = {"platform": "instagram", "collectedAt": "2026-12-30T20:45:29+09:00", "items": ig_items}
        tt = {"platform": "tiktok", "completed_at": "2026-12-30T20:33:15+09:00",
              "source_csv": "tiktok_targets.csv", "results": tt_items or []}
        return sns.build(yt, ig, tt, self.members, self.profiles)

    def by_name(self, doc):
        return {t["name"]: t for t in doc["teams"]}

    def test_uncollected_is_null_never_zero_and_total_only_adds_collected(self):
        doc, report = self.build(
            yt_items=[{"team": "Alpha", "status": "ok", "subscribers": 200000,
                       "channelId": "c1", "channelTitle": "Alpha Official"}],
            ig_items=[{"team": "Alpha", "status": "ok", "handle": "alpha_ig", "followers": 120000}],
            tt_items=[tt_item("Alpha", 30000, "https://www.tiktok.com/@alpha_official")],
        )
        teams = self.by_name(doc)
        a = teams["Alpha"]
        self.assertEqual((a["x"], a["youtube"], a["instagram"], a["tiktok"], a["total"]),
                         (100000, 200000, 120000, 30000, 450000))
        self.assertEqual(a["platforms"], ["x", "youtube", "instagram", "tiktok"])
        self.assertEqual(a["uncollected"], [])
        self.assertEqual(a["badge"], "X+YT+IG+TT")
        # 아무것도 수집 못 한 팀 — 0 이 아니라 null(미수집)
        b = teams["Beta"]
        self.assertIsNone(b["youtube"])
        self.assertIsNone(b["instagram"])
        self.assertIsNone(b["tiktok"])
        self.assertEqual(b["total"], 5000)
        self.assertEqual(b["badge"], "X")
        self.assertEqual(b["uncollected"], ["youtube", "instagram", "tiktok"])
        # 모든 팀 — 수집된 값은 양수, 미수집은 null (0 값 없음)
        for t in doc["teams"]:
            for k in ("youtube", "instagram", "tiktok"):
                self.assertTrue(t[k] is None or t[k] > 0, (t["name"], k, t[k]))
        self.assertEqual(doc["counts"]["badges"], {"X": 12, "X+YT+IG+TT": 1})
        self.assertEqual(doc["counts"]["tiktok"], 1)
        self.assertEqual(doc["counts"]["uncollectedTeams"]["tiktok"], 12)
        self.assertEqual(doc["sources"]["tiktok"]["collectedAt"], "2026-12-30T20:33:15+09:00")
        self.assertEqual(doc["sources"]["tiktok"]["source"], "tiktok_targets.csv")
        # rank/tierRank
        self.assertEqual(doc["teams"][0]["name"], "Alpha")
        self.assertEqual(doc["teams"][0]["rank"], 1)
        self.assertEqual(doc["teams"][0]["tierRank"], 1)

    def test_badges_cover_all_eight_combinations(self):
        doc, _ = self.build(
            yt_items=[
                {"team": "Alpha", "status": "ok", "subscribers": 200000, "channelId": "c1", "channelTitle": "Alpha"},
                {"team": "Beta", "status": "ok", "subscribers": 1000, "channelId": "c2", "channelTitle": "Beta"},
                {"team": "Epsilon", "status": "ok", "subscribers": 1000, "channelId": "c3", "channelTitle": "Epsilon"},
                {"team": "Outlier", "status": "ok", "subscribers": 500, "channelId": "c4", "channelTitle": "Outlier"},
            ],
            ig_items=[
                {"team": "Alpha", "status": "ok", "handle": "alpha", "followers": 50000},
                {"team": "Gamma", "status": "ok", "handle": "gamma", "followers": 800},
                {"team": "愛探眼影", "status": "ok", "handle": "yukina0000v", "followers": 739917},
                {"team": "Outlier", "status": "ok", "handle": "outlier_ig", "followers": 3000},
            ],
            tt_items=[
                tt_item("Alpha", 30000, "https://www.tiktok.com/@alpha"),
                tt_item("Beta", 500, "https://www.tiktok.com/@beta"),
                tt_item("Gamma", 300, "https://www.tiktok.com/@gamma"),
                tt_item("Delta", 400, "https://www.tiktok.com/@delta"),
                tt_item("愛探眼影", 495606, "https://www.tiktok.com/@aisagasu.es"),
            ],
        )
        badges = {t["name"]: t["badge"] for t in doc["teams"]}
        self.assertEqual(badges["Alpha"], "X+YT+IG+TT")
        self.assertEqual(badges["Beta"], "X+YT+TT")
        self.assertEqual(badges["Gamma"], "X+IG+TT")
        self.assertEqual(badges["Delta"], "X+TT")
        self.assertEqual(badges["Epsilon"], "X+YT")
        self.assertEqual(badges["愛探眼影"], "X+IG+TT")
        self.assertEqual(badges["Outlier"], "X+YT+IG")
        self.assertEqual(badges["Pixy"], "X")
        self.assertEqual(doc["counts"]["badges"], {
            "X": 6, "X+IG+TT": 2, "X+TT": 1, "X+YT": 1, "X+YT+IG": 1, "X+YT+IG+TT": 1, "X+YT+TT": 1,
        })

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
        for n in ("Delta", "Epsilon", "Alpha", "Beta", "Pixy", "UNDO", "ウルトラめっちゃ凄く良いグループ"):
            self.assertIsNone(teams[n]["youtube"], n)
            self.assertIsNone(teams[n]["tiktok"], n)  # TikTok 항목 없음 → 미수집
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
        self.assertEqual(sorted(shared[0]["in_ranking_teams"]), ["Delta", "Epsilon"])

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

    def test_tiktok_guards_mismatch_video_shared_status_kpop_outlier(self):
        names = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "乃木坂46", "メリーミューズ", "Pixy",
                 "ShareA", "ShareB", "OutlierTik", "Red Radiance", "愛探眼影"]
        xs = {"Alpha": 100000, "Beta": 5000, "Gamma": 3000, "Delta": 2000, "Epsilon": 1000,
              "乃木坂46": 383166, "メリーミューズ": 15277, "Pixy": 1849, "ShareA": 1000, "ShareB": 1000,
              "OutlierTik": 1000, "Red Radiance": 21828, "愛探眼影": 7601}
        members = {"teams": [team(n, n.lower().replace(" ", ""), "underground", "tokyo", xs[n]) for n in names]}
        profiles = {"teams": [{"name": n, "category": "underground"} for n in names]}
        tt_items = [
            tt_item("Alpha", 5000, "https://www.tiktok.com/@alpha_official", note="nickname=Alpha"),
            tt_item("Beta", None, "https://www.tiktok.com/@beta_missing", status="not_found"),
            tt_item("Gamma", 0, "https://www.tiktok.com/@gamma_zero", note="nickname=Gamma"),
            tt_item("Delta", 297, "https://www.tiktok.com/@gamujap/video/7659366324786777364",
                    note="nickname=ComecomeMELON"),
            tt_item("乃木坂46", 24, "https://www.tiktok.com/@nogizaka46", note="nickname=Steph"),
            tt_item("メリーミューズ", 9210, "https://www.tiktok.com/@joysound_pr", note="nickname=JOYSOUND公式"),
            tt_item("Pixy", 345296, "https://www.tiktok.com/@pixyofficial", note="nickname=픽시(PIXY)"),
            tt_item("ShareA", 1004, "https://www.tiktok.com/@shared_handle/", note="nickname=Shared"),
            tt_item("ShareB", 1004, "https://www.tiktok.com/@Shared_Handle", note="nickname=Shared"),
            tt_item("OutlierTik", 500000, "https://www.tiktok.com/@outlier_tik", note="nickname=Outlier"),
            tt_item("Red Radiance", 2148437, "https://www.tiktok.com/@asianz_idol_redradiance",
                    note="nickname=Red Radiance"),
            tt_item("愛探眼影", 495606, "https://www.tiktok.com/@aisagasu.es", note="nickname=愛探眼影"),
            tt_item("NotInRanking", 99, "https://www.tiktok.com/@nir_tiktok"),
            tt_item("BTS", 9000000, "https://www.tiktok.com/@bts_official_bighit", excludeFromRanking=True),
            tt_item("한글팀", 50, "https://www.tiktok.com/@hangul_team"),
        ]
        doc, report = sns.build(
            {"items": []}, {"items": []},
            {"platform": "tiktok", "completed_at": "2026-12-30T20:33:15+09:00", "results": tt_items},
            members, profiles)

        teams = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(teams["Alpha"]["tiktok"], 5000)
        self.assertEqual(teams["Red Radiance"]["tiktok"], 2148437)
        self.assertEqual(teams["愛探眼影"]["tiktok"], 495606)
        for n in ("Beta", "Gamma", "Delta", "乃木坂46", "メリーミューズ", "Pixy", "ShareA", "ShareB", "OutlierTik"):
            self.assertIsNone(teams[n]["tiktok"], n)

        tr = report["tiktok"]
        self.assertEqual(tr["total_items"], 15)
        self.assertEqual(tr["valid_teams"], 3)
        c = tr["excluded_counts"]
        self.assertEqual(c.get("status_not_found"), 1)
        self.assertEqual(c.get("zero_followers"), 1)
        self.assertEqual(c.get("video_url_not_profile_url"), 1)
        self.assertEqual(c.get("mismatch_other_account"), 1)   # 乃木坂46 @nogizaka46
        self.assertEqual(c.get("corporate_shared_account"), 1)  # メリーミューズ @joysound_pr
        self.assertEqual(c.get("kpop_mismatch"), 1)             # Pixy @pixyofficial
        self.assertEqual(c.get("shared_tiktok_url"), 2)         # ShareA + ShareB (대소문자·끝슬래시만 다름)
        self.assertEqual(c.get("ratio_outlier"), 1)             # OutlierTik 500배
        self.assertEqual(c.get("not_in_ranking"), 1)
        self.assertEqual(c.get("exclude_from_ranking"), 1)
        self.assertEqual(c.get("kpop_guard"), 1)
        # 모든 항목이 정확히 한 사유로만 빠진다
        self.assertEqual(sum(c.values()) + tr["valid_teams"], tr["total_items"])
        # 공유 URL 그룹 기록
        self.assertEqual(len(tr["shared_url_groups"]), 1)
        self.assertEqual(sorted(tr["shared_url_groups"][0]["teams"]), ["ShareA", "ShareB"])
        # 웹 확인 공식 계정은 이상치 가드 통과
        self.assertEqual(sorted(v["team"] for v in tr["verified_ok"]), ["Red Radiance", "愛探眼影"])
        # 오매칭 내역이 리포트에 남는다
        excluded_pairs = {(e["team"], e["reason"]) for e in tr["excluded"]}
        self.assertIn(("乃木坂46", "mismatch_other_account"), excluded_pairs)
        self.assertIn(("Pixy", "kpop_mismatch"), excluded_pairs)
        self.assertIn(("メリーミューズ", "corporate_shared_account"), excluded_pairs)
        self.assertIn(("Delta", "video_url_not_profile_url"), excluded_pairs)
        self.assertEqual(set(tr["mismatch"]), {"乃木坂46", "Pixy", "メリーミューズ"})

    def test_tiktok_pending_targets_stay_uncollected(self):
        members = {"teams": [team("Alpha", "alpha", "underground", "tokyo", 1000),
                             team("NewTeam", "newteam", "underground", "tokyo", 2000)]}
        profiles = {"teams": [{"name": "Alpha", "category": "underground"},
                              {"name": "NewTeam", "category": "underground"}]}
        doc, report = sns.build(
            {"items": []}, {"items": []},
            {"platform": "tiktok", "results": [tt_item("Alpha", 500, "https://www.tiktok.com/@alpha")]},
            members, profiles,
            tt_targets=[{"team": "Alpha", "tiktok_url": "https://www.tiktok.com/@alpha"},
                        {"team": "NewTeam", "tiktok_url": "https://www.tiktok.com/@newteam"}])
        teams = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(teams["Alpha"]["tiktok"], 500)
        self.assertIsNone(teams["NewTeam"]["tiktok"])  # 신규 유입 — 0 아님, 미수집
        self.assertIn("tiktok", teams["NewTeam"]["uncollected"])
        pt = report["tiktok"]["pending_targets"]
        self.assertEqual((pt["target_rows"], pt["collected_rows"], pt["not_yet_collected"]), (2, 1, 1))
        self.assertEqual(pt["in_ranking"], ["NewTeam"])
        self.assertEqual(pt["teams"], ["NewTeam"])

    def test_youtube_batch2_merges_new_teams_corrections_and_shared_channel(self):
        members = {"teams": [team("Alpha", "alpha", "underground", "tokyo", 1000),
                             team("Beta", "beta", "underground", "tokyo", 2000),
                             team("Gamma", "gamma", "underground", "osaka", 3000),
                             team("Delta", "delta", "underground", "tokyo", 4000)]}
        profiles = {"teams": [{"name": n, "category": "underground"}
                              for n in ("Alpha", "Beta", "Gamma", "Delta")]}
        yt = {"platform": "youtube", "collectedAt": "2026-12-30T14:28:29+09:00", "source": "python_public_html",
              "items": [
                  {"type": "team", "team": "Alpha", "status": "ok", "subscribers": 5000,
                   "channelId": "c_alpha", "channelTitle": "Alpha"},
                  {"type": "team", "team": "Beta", "status": "ok", "subscribers": 7000,
                   "channelId": "c_beta", "channelTitle": "Beta"},
                  {"type": "team", "team": "Delta", "status": "not_found", "subscribers": None,
                   "url": "https://www.youtube.com/@delta_ido", "channelId": None, "channelTitle": None},
                  {"type": "team", "team": "NotInRanking", "status": "ok", "subscribers": 99,
                   "channelId": "c_nir", "channelTitle": "NIR"},
              ]}
        yt2 = {"platform": "youtube", "collectedAt": "2026-12-30T21:31:21+09:00", "source": "python_public_html",
               "items": [
                   {"type": "team", "team": "Gamma", "status": "ok", "subscribers": 9000,
                    "channelId": "c_gamma", "channelTitle": "Gamma"},
                   # 랭킹 밖 신규 팀이 기존 랭킹 팀 Alpha 와 같은 공용 채널을 쓴다 → Alpha 도 제외(뻥튀기 방지)
                   {"type": "team", "team": "OutOfRank", "status": "ok", "subscribers": 4500,
                    "channelId": "c_alpha", "channelTitle": "Alpha"},
               ],
               "corrections": {"results": [{
                   "team": "Delta", "category": "underground",
                   "old_url": "https://www.youtube.com/@delta_ido", "old_status": "not_found", "old_subscribers": None,
                   "new_url": "https://www.youtube.com/@delta_idol", "new_channelId": "c_delta",
                   "new_channelTitle": "Delta", "new_status": "ok", "new_subscribers": 5950,
                   "new_subscribersText": "5,950人", "evidence_url": "https://www.youtube.com/@delta_idol",
               }]}}
        doc, report = sns.build(
            yt, {"items": []}, {"platform": "tiktok", "results": []}, members, profiles,
            source_files={"youtube": "result_python_yt_2026-12-30.json",
                          "youtube_batch2": "result_python_yt_batch2_2026-12-30.json"},
            yt_batch2_doc=yt2)
        teams = {t["name"]: t for t in doc["teams"]}
        # 오기 수정 — 404 였던 @delta_ido 대신 @delta_idol 5,950 이 들어간다
        self.assertEqual(teams["Delta"]["youtube"], 5950)
        self.assertEqual(teams["Delta"]["badge"], "X+YT")
        self.assertEqual(teams["Beta"]["youtube"], 7000)
        # 배치2 신규 팀도 합쳐진다
        self.assertEqual(teams["Gamma"]["youtube"], 9000)
        # 병합 스냅샷 전체에서 공용 채널(랭킹 밖 팀 포함)을 공유하면 랭킹 팀도 제외
        self.assertIsNone(teams["Alpha"]["youtube"])
        yt_report = report["youtube"]
        self.assertEqual(yt_report["total_items"], 6)
        self.assertEqual(yt_report["valid_teams"], 3)
        self.assertEqual(yt_report["excluded_counts"], {"shared_agency_channel": 1, "not_in_ranking": 2})
        self.assertEqual(yt_report["merge"], {"rows": 6, "base_rows": 4, "new_team_rows": 2, "corrections_applied": 1})
        self.assertEqual(yt_report["corrections_applied"][0]["team"], "Delta")
        self.assertEqual(yt_report["corrections_applied"][0]["new_url"], "https://www.youtube.com/@delta_idol")
        self.assertEqual(yt_report["corrections_applied"][0]["new_subscribers"], 5950)
        self.assertEqual(len(yt_report["shared_channels"]), 1)
        self.assertEqual(sorted(yt_report["shared_channels"][0]["teams"]), ["Alpha", "OutOfRank"])
        self.assertEqual(yt_report["shared_channels"][0]["in_ranking_teams"], ["Alpha"])
        self.assertEqual(doc["counts"]["youtube"], 3)
        self.assertEqual(doc["sources"]["youtube"]["collectedAt"], "2026-12-30T21:31:21+09:00")
        self.assertEqual(doc["sources"]["youtube"]["batch2"]["newTeamRows"], 2)
        self.assertEqual(doc["sources"]["youtube"]["batch2"]["correctionsApplied"], 1)

    def test_youtube_aimi_batch_merges_new_teams_only_never_overwrites(self):
        """아이미 검증 배치(aimi_batch3) — 새 팀만 더하고 이미 있는 팀은 덮어쓰지 않는다."""
        members = {"teams": [team("Alpha", "alpha", "underground", "tokyo", 1000),
                             team("Beta", "beta", "underground", "tokyo", 2000),
                             team("Gamma", "gamma", "underground", "osaka", 3000)]}
        profiles = {"teams": [{"name": n, "category": "underground"} for n in ("Alpha", "Beta", "Gamma")]}
        yt = {"platform": "youtube", "collectedAt": "2026-12-30T14:28:29+09:00", "source": "python_public_html",
              "items": [
                  {"type": "team", "team": "Alpha", "status": "ok", "subscribers": 5000,
                   "channelId": "c_alpha", "channelTitle": "Alpha"},
                  {"type": "team", "team": "Beta", "status": "ok", "subscribers": 7000,
                   "channelId": "c_beta", "channelTitle": "Beta"},
              ]}
        aimi = {"platform": "youtube", "source": "아이미", "batch": "aimi_batch3",
                "collectedAt": "2026-12-30T23:24:00+09:00", "verifiedAt": "2026-12-30T23:42:05+09:00",
                "counts": {"accepted_ok": 1},
                "items": [
                    {"type": "team", "team": "Gamma", "status": "ok", "subscribers": 1234,
                     "channelId": "c_gamma", "channelTitle": "Gamma", "url": "https://www.youtube.com/@gamma"},
                    # 이미 스냅샷에 있는 Alpha — 배치에 들어 있어도 덮어쓰지 않는다
                    {"type": "team", "team": "Alpha", "status": "ok", "subscribers": 9999,
                     "channelId": "c_other", "channelTitle": "Alpha 2", "url": "https://www.youtube.com/@alpha2"},
                ],
                "rejected": [{"team": "Rejected", "reason": "http_404", "detail": "404", "url": "x"}],
                "review_isolated": [{"team": "Held", "status": "not_found", "reviewStatus": "needs_check"}]}
        doc, report = sns.build(
            yt, {"items": []}, {"platform": "tiktok", "results": []}, members, profiles,
            source_files={"youtube": "result_python_yt_2026-12-30.json",
                          "youtube_aimi": "result_aimi_yt_batch_2026-12-30.json"},
            yt_aimi_doc=aimi)
        teams = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(teams["Gamma"]["youtube"], 1234)
        self.assertEqual(teams["Gamma"]["badge"], "X+YT")
        self.assertEqual(teams["Alpha"]["youtube"], 5000)  # 기존 값 유지
        yt_report = report["youtube"]
        self.assertEqual(yt_report["total_items"], 3)
        self.assertEqual(yt_report["valid_teams"], 3)
        self.assertEqual(yt_report["aimi"]["rows"], 1)
        self.assertEqual(yt_report["aimi"]["skipped_existing"], 1)
        self.assertEqual(yt_report["aimi"]["rejected"][0]["reason"], "http_404")
        self.assertEqual(yt_report["aimi"]["review_isolated"][0]["team"], "Held")
        self.assertEqual(doc["sources"]["youtube"]["aimi"]["rows"], 1)
        self.assertEqual(doc["sources"]["youtube"]["aimi"]["collectedAt"], "2026-12-30T23:24:00+09:00")
        self.assertEqual(doc["counts"]["youtube"], 3)

    def test_tiktok_batch2_merges_new_teams_and_corrections(self):
        members = {"teams": [team("乃木坂46", "nogizaka46", "major", "tokyo", 383166),
                             team("Alpha", "alpha", "underground", "tokyo", 1000),
                             team("NewTeam", "newteam", "underground", "tokyo", 2000)]}
        profiles = {"teams": [{"name": "乃木坂46", "category": "major"},
                              {"name": "Alpha", "category": "underground"},
                              {"name": "NewTeam", "category": "underground"}]}
        tt = {"platform": "tiktok", "completed_at": "2026-12-30T20:33:15+09:00",
              "source_csv": "tiktok_targets.csv",
              "results": [
                  tt_item("乃木坂46", 24, "https://www.tiktok.com/@nogizaka46", note="nickname=Steph"),
                  tt_item("Alpha", 500, "https://www.tiktok.com/@alpha"),
              ]}
        tt2 = {"completed_at": "2026-12-30T20:56:28+09:00",
               "results": [tt_item("NewTeam", 700, "https://www.tiktok.com/@newteam")],
               "corrections": {"results": [{
                   "team": "乃木坂46",
                   "old_tiktok_url": "https://www.tiktok.com/@nogizaka46",
                   "new_tiktok_url": "https://www.tiktok.com/@nogizaka46_official",
                   "new_followers": 1204861, "new_status": "ok",
                   "new_note": "universal_data_rehydration(statsV2); uniqueId=@nogizaka46_official; nickname=乃木坂46(nogizaka46)",
                   "evidence_url": "https://www.nogakarta.example",
               }]}}
        doc, report = sns.build(
            {"items": []}, {"items": []}, tt, members, profiles,
            source_files={"tiktok": "result_python_tiktok_2026-12-30.json",
                          "tiktok_batch2": "result_python_tiktok_batch2_2026-12-30.json"},
            tt_targets=[{"team": "Alpha"}, {"team": "NewTeam"}, {"team": "乃木坂46"}],
            tt_batch2_doc=tt2)
        teams = {t["name"]: t for t in doc["teams"]}
        # 오기 수정 — 옛 @nogizaka46(24) 이 아니라 새 @nogizaka46_official(1,204,861) 이 들어간다
        self.assertEqual(teams["乃木坂46"]["tiktok"], 1204861)
        self.assertEqual(teams["乃木坂46"]["badge"], "X+TT")
        self.assertEqual(teams["Alpha"]["tiktok"], 500)
        # 배치2 신규 팀도 합쳐진다
        self.assertEqual(teams["NewTeam"]["tiktok"], 700)
        tr = report["tiktok"]
        self.assertEqual(tr["total_items"], 3)  # 기존 2(乃木坂46 교체 · Alpha) + 신규 1
        self.assertEqual(tr["valid_teams"], 3)
        self.assertEqual(tr["excluded_counts"], {})  # 옛 오매칭 레코드는 교체돼 사라진다
        self.assertEqual(tr["merge"], {"rows": 3, "base_rows": 2, "new_team_rows": 1, "corrections_applied": 1})
        self.assertEqual(tr["corrections_applied"][0]["team"], "乃木坂46")
        self.assertEqual(tr["corrections_applied"][0]["new_followers"], 1204861)
        self.assertEqual(tr["pending_targets"]["not_yet_collected"], 0)
        self.assertEqual(doc["sources"]["tiktok"]["batch2"]["correctionsApplied"], 1)
        self.assertEqual(doc["sources"]["tiktok"]["batch2"]["newTeamRows"], 1)
        self.assertEqual(doc["sources"]["tiktok"]["collectedAt"], "2026-12-30T20:56:28+09:00")


class SnsTotalsCommittedDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(read("data/idol_sns_totals.json"))
        cls.report = json.loads(read("data/sns_totals_report.json"))
        cls.followers = json.loads(read("data/idol_member_followers.json"))
        cls.teams = cls.doc["teams"]
        cls.by_name = {t["name"]: t for t in cls.teams}
        cls.by_key = {t["teamKey"]: t for t in cls.teams}

    def test_schema_and_counts(self):
        doc = self.doc
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["version"], 1)
        self.assertIs(doc["isSample"], False)
        # TikTok 실측 소스 3종 세트 (YouTube·Instagram·TikTok)
        self.assertEqual(doc["sources"]["tiktok"]["file"], "result_python_tiktok_2026-12-30.json")
        self.assertEqual(doc["sources"]["tiktok"]["collectedAt"], "2026-12-31T12:56:15+09:00")  # 2026-12-31 #119981 TikTok 4팀 추가
        self.assertEqual(doc["sources"]["tiktok"]["batch2"]["file"], "result_python_tiktok_batch2_2026-12-30.json")
        self.assertEqual(doc["sources"]["tiktok"]["batch2"]["newTeamRows"], 129)  # 64 + 2026-12-31 #119981 4팀 + 2027-01-01 new_sns_scan 61팀
        self.assertEqual(doc["sources"]["tiktok"]["batch2"]["correctionsApplied"], 13)
        self.assertEqual(doc["sources"]["instagram"]["collectedAt"], "2026-12-31T12:54:20+09:00")  # 2026-12-31 #119981 IG 4팀 추가 · IVY 오매칭 교정
        self.assertEqual(doc["sources"]["youtube"]["collectedAt"], "2026-12-30T21:31:21+09:00")
        self.assertEqual(doc["sources"]["youtube"]["batch2"]["file"], "result_python_yt_batch2_2026-12-30.json")
        self.assertEqual(doc["sources"]["youtube"]["batch2"]["newTeamRows"], 141)
        self.assertEqual(doc["sources"]["youtube"]["batch2"]["correctionsApplied"], 1)
        # X 랭킹 팀 1,534 전부 + X 미등록 솔로 복구 169팀(x: null) = 1,601팀
        # 2027-01-01 솔로 SNS 복구: profiles 솔로 287팀 중 X 랭킹 밖 233팀을 전수 대조,
        #   가드 통과 + sns_sources 실측(ok)이 있는 169팀을 x: null 로 포함(0 금지).
        self.assertEqual(len(self.followers["teams"]), 1555)
        self.assertEqual(len(self.teams), 1617)
        self.assertEqual(doc["counts"]["teams"], len(self.teams))
        self.assertEqual(doc["counts"]["x"], 1555)
        self.assertEqual(doc["counts"]["soloRecovered"], 62)
        self.assertEqual(doc["counts"]["youtube"], sum(1 for t in self.teams if t["youtube"] is not None))
        self.assertEqual(doc["counts"]["instagram"], sum(1 for t in self.teams if t["instagram"] is not None))
        self.assertEqual(doc["counts"]["tiktok"], sum(1 for t in self.teams if t["tiktok"] is not None))
        self.assertEqual(sum(doc["counts"]["badges"].values()), len(self.teams))
        self.assertEqual(set(doc["counts"]["badges"]), {
            "TT", "YT", "YT+IG", "YT+IG+TT", "YT+TT",
            "X", "X+IG", "X+IG+TT", "X+TT", "X+YT", "X+YT+IG", "X+YT+IG+TT", "X+YT+TT"})
        # 2026-12-30 실측 커버리지 (YT 913+배치2 141+아이미 검증 배치3 478 + 배치4 115 + delta1 1 + delta2 9 = 1,657항목·IG 955항목 최신본·TikTok 831+배치2 64 = 895항목)
        # 2026-12-30 23:15 유키 QA #117937 B3 — 공용 Instagram 핸들 8그룹(랭킹 안 10팀) 제외로 IG 657→647.
        # 2026-12-30 23:45 아이미 YouTube 검증 배치3(채택 478팀) — YT 748→1,005.
        # 2026-12-31 00:40 아이미 YouTube 검증 배치4(ok 139 재조회 → 채택 115팀) — YT 1,005→1,032.
        # 2026-12-31 01:54 아이미 YouTube delta1(紫桜倖那 @siou0103 1팀 · 공개 HTML 실측 349명) — 랭킹 밖 → YT 유효 1,032 그대로.
        # 2026-12-31 22:13 아이미 YouTube delta2(ok 9팀 · 공개 HTML 재조회 실측) — 전원 랭킹 밖 → YT 유효 1,031 그대로.
        self.assertEqual(doc["sources"]["youtube"]["aimi"]["rows"], 615)
        self.assertEqual(doc["sources"]["youtube"]["aimi"]["collectedAt"], "2027-01-02T09:59:33+09:00")
        self.assertEqual([b["batch"] for b in doc["sources"]["youtube"]["aimi"]["batches"]], ["aimi_batch3", "aimi_batch4", "aimi_yt_delta1", "aimi_yt_delta2", "aimi_yt_20270102"])
        self.assertEqual([b["rows"] for b in doc["sources"]["youtube"]["aimi"]["batches"]], [478, 115, 1, 9, 12])
        # 2026-12-31 미성년·주니어 보호 팀 30팀+이름 동일 멤버 3명 랭킹 제외 → 랭킹 팀 1,390→1,385로 SNS 합계도 -
        # 보호 5팀(CHEERFUL·SUGAR MINE·PINKY ROCKETS·caSTORY研究生·ハイシーユース) 제외로 YT 1,032→1,031 · IG 647→644 · TikTok 632→630.
        # 2027-01-01 솔로 SNS 복구 — X 랭킹 밖 솔로 169팀(x: null) 포함:
        #   기존 실측 스냅샷 구제 YT 125 · IG 80 · TT 61 + 공개 HTML 추가 실측 YT 24 · TT 14.
        self.assertEqual(doc["sources"]["youtube"]["solo"]["file"], "result_python_solo_yt_2027-01-01.json")
        self.assertEqual(doc["sources"]["youtube"]["solo"]["rows"], 24)
        self.assertEqual(doc["sources"]["tiktok"]["solo"]["file"], "result_python_solo_tt_2027-01-01.json")
        self.assertEqual(doc["sources"]["tiktok"]["solo"]["rows"], 14)
        self.assertEqual(doc["counts"]["youtube"], 1208)  # 1206 + にょロボてぃくす + くまま(2027-01-02 아이미 실측)
        self.assertEqual(doc["counts"]["instagram"], 746)  # 649 + 솔로 복구 80
        self.assertEqual(doc["counts"]["tiktok"], 786)  # 696 + 솔로 복구 75 (61 + 추가 실측 14)
        self.assertEqual(doc["counts"]["youtubeAndInstagram"], 649)
        self.assertEqual(doc["counts"]["badges"], {
            "TT": 5, "YT": 41, "YT+IG": 3, "YT+IG+TT": 5, "YT+TT": 8,
            "X": 256, "X+IG": 47, "X+IG+TT": 50, "X+TT": 51,
            "X+YT": 314, "X+YT+IG": 170, "X+YT+IG+TT": 471, "X+YT+TT": 196})
        self.assertEqual(doc["counts"]["uncollectedTeams"]["x"], 62)
        self.assertEqual(doc["counts"]["uncollectedTeams"]["youtube"], 1617 - 1208)
        self.assertEqual(doc["counts"]["uncollectedTeams"]["tiktok"], 1617 - 786)

    def test_every_team_never_fakes_zero_and_total_is_real_sum(self):
        for i, t in enumerate(self.teams, 1):
            self.assertEqual(t["rank"], i, t["name"])
            for k in ("x", "youtube", "instagram", "tiktok"):
                self.assertTrue(t[k] is None or (isinstance(t[k], int) and t[k] > 0), (t["name"], k, t[k]))
            if t.get("soloRecovered"):
                # X 미등록 솔로 복구 — X 는 반드시 null(0 금지), 다른 플랫폼 실측이 1개 이상
                self.assertIsNone(t["x"], t["name"])
                self.assertTrue(any(t[k] is not None for k in ("youtube", "instagram", "tiktok")), t["name"])
                self.assertNotIn("x", t["platforms"], t["name"])
            else:
                self.assertIsNotNone(t["x"], t["name"])
            expect_total = (t["x"] or 0) + (t["youtube"] or 0) + (t["instagram"] or 0) + (t["tiktok"] or 0)
            self.assertEqual(t["total"], expect_total, t["name"])
            expect_platforms = [p for p in ("x", "youtube", "instagram", "tiktok") if t[p] is not None]
            self.assertEqual(t["platforms"], expect_platforms, t["name"])
            expect_uncollected = [p for p in ("x", "youtube", "instagram", "tiktok") if t[p] is None]
            self.assertEqual(t["uncollected"], expect_uncollected, t["name"])
            label = {"x": "X", "youtube": "YT", "instagram": "IG", "tiktok": "TT"}
            self.assertEqual(t["badge"], "+".join(label[p] for p in t["platforms"]), t["name"])
        # 내림차순 정렬(동률이면 X 큰 순, X 없음은 0 취급)
        keys = [(-t["total"], -(t["x"] or 0), t["name"]) for t in self.teams]
        self.assertEqual(keys, sorted(keys))

    def test_teams_match_x_ranking_values_and_guards(self):
        for ft in self.followers["teams"]:
            st = self.by_key.get(ft["teamKey"])
            self.assertIsNotNone(st, ft["name"])
            self.assertEqual(st["x"], ft["followersSum"], ft["name"])
            self.assertEqual(st["tier"], ft["tier"], ft["name"])
            self.assertEqual(st["region"], ft["region"], ft["name"])
            self.assertFalse(HANGUL.search(st["name"]), st["name"])  # K-POP 가드 유지
        # 대표 실측값 — =LOVE X+YT+IG+TT (YouTube·TikTok·Instagram 숫자는 자동 실측(oshiste_sns_measure)으로
        #   갱신될 수 있어 값 자체가 아니라 구조(합계 = 실제 값의 합 · 배지 · 미수집 없음)를 고정한다).
        love = self.by_key["love"]
        self.assertEqual(love["x"], 4178328)  # X = idol_member_followers(자동 실측 대상 아님)
        for k in ("youtube", "instagram", "tiktok"):
            self.assertIsInstance(love[k], int, k)
            self.assertGreater(love[k], 0, k)
        self.assertEqual(love["total"], love["x"] + love["youtube"] + love["instagram"] + love["tiktok"])
        self.assertEqual(love["badge"], "X+YT+IG+TT")
        self.assertEqual(love["uncollected"], [])
        cutie = self.by_key["cutiestreet"]
        self.assertIsNone(cutie["youtube"])  # @cutiestreet 개인 계정(오매칭) 제외 → 미수집
        self.assertIsInstance(cutie["instagram"], int)
        self.assertIsInstance(cutie["tiktok"], int)  # 오기 핸들(@cutie_street_) → 공식(@cutie_street) 복구
        self.assertEqual(cutie["total"], cutie["x"] + cutie["instagram"] + cutie["tiktok"])
        self.assertEqual(cutie["badge"], "X+IG+TT")
        # 정제로 빠진 대표 팀들 — 숫자가 들어가지 않고 미수집(null)
        for key, field in (("orochi", "instagram"), ("pixy", "youtube"), ("pixy", "instagram"),
                           ("pixy", "tiktok"), ("undo", "youtube"), ("undo", "instagram"),
                           ("milkydoll", "instagram")):
            self.assertIsNone(self.by_key[key][field], (key, field))
        self.assertIsInstance(self.by_key["orochi"]["youtube"], int)  # YT 는 정상 채널(OROCHiSM)
        self.assertGreater(self.by_key["orochi"]["youtube"], 0)
        self.assertEqual(self.by_key["pixy"]["badge"], "X")
        self.assertEqual(self.by_key["undo"]["badge"], "X")
        # TikTok 정제: 영상 URL 3건 · 공용 URL 10그룹 · メリーミューズ(JOYSOUND) · K-POP Pixy
        for name in ("メリーミューズ", "HyperMelty", "idy", "Lily wonder", "Pixy",
                     "Atelier Palette", "Morpho", "Hi-Fi GIRLs PROJECT osaka Morpho",
                     "Poifull", "Hi-Fi GIRLs PROJECT osaka Poifull", "LEIWAN",
                     "サークルライチ塾生", "サークルライチ塾生三期", "LuvHz",
                     "シャルロット", "クモリノチ。", "リリシック学園", "W.ダブルヴィー", "チルミチル"):
            self.assertIsNone(self.by_name[name]["tiktok"], name)
            self.assertIn("tiktok", self.by_name[name]["uncollected"], name)
        # 오기 핸들 복구 12건 — 공식 핸들로 실측값이 들어간다(숫자는 자동 실측으로 갱신 → 값이 있음만 확인)
        for name in ("乃木坂46", "HKT48", "Poupée²", "hakanai", "むーぷり", "ジエメイ", "STAiNY",
                     "フューチャーサイダー", "Sophià la Mode", "MAGICAL SPEC", "INUWASI", "カラフルスクリーム"):
            self.assertIsInstance(self.by_name[name]["tiktok"], int, name)
            self.assertGreater(self.by_name[name]["tiktok"], 0, name)
        # Verified OK — Red Radiance(공식) · 愛探眼影(유키나 프로젝트)는 유지
        rr = self.by_name["Red Radiance"]
        self.assertIsInstance(rr["tiktok"], int)
        self.assertIsInstance(rr["youtube"], int)
        self.assertEqual(rr["badge"], "X+YT+IG+TT")
        # 배치2 신규 유효 56팀 — BAD IVY · XP!A · buGG(오기 @buGG_ido → @buGG_idol 교정)
        for name in ("BAD IVY", "XP!A", "buGG"):
            self.assertIsInstance(self.by_name[name]["youtube"], int, name)
            self.assertGreater(self.by_name[name]["youtube"], 0, name)
        self.assertEqual(self.by_name["buGG"]["badge"], "X+YT+TT")
        # 배치2 공용/중복 채널 7그룹(팀 뻥튀기 방지) — 랭킹 팀은 YT 미수집으로 빠진다
        for name in ("Atelier Palette", "お願い!!フルハウス", "リリシック学園", "クモリノチ。",
                     "REBEL REBEL", "EVERYTHING IS WONDER", "アップアップガールズ（プロレス）",
                     "アップアップガールズ(仮)", "アップアップガールズ（２）"):
            self.assertIsNone(self.by_name[name]["youtube"], name)
        # X 랭킹(1,390팀) 밖 대형 팀은 SNS 합계 행에 넣지 않는다 (M!LK·King & Prince·BE:FIRST·櫻坂46 등)
        for name in ("M!LK", "King & Prince", "BE:FIRST", "사쿠라자카46 (櫻坂46)", "ILLIT", "BINI"):
            self.assertNotIn(name, self.by_name, name)
        aisagasu = self.by_name["愛探眼影"]
        for k in ("instagram", "youtube", "tiktok"):
            self.assertIsInstance(aisagasu[k], int, k)
            self.assertGreater(aisagasu[k], 0, k)
        self.assertEqual(aisagasu["badge"], "X+YT+IG+TT")
        # TikTok 실측 상위: AKB48 · FRUITS ZIPPER (값은 자동 실측으로 갱신)
        for key in ("akb48", "fruitszipper"):
            self.assertIsInstance(self.by_key[key]["tiktok"], int, key)
            self.assertGreater(self.by_key[key]["tiktok"], 0, key)
        self.assertEqual(self.by_key["love"]["tiktok"], love["tiktok"])
        # 2027-01-01 솔로 SNS 복구 — X 미등록 솔로가 x: null 로 들어오고 0 은 없다(값은 자동 실측으로 갱신 가능)
        miyabi = self.by_name["夏焼雅"]
        self.assertIsNone(miyabi["x"])
        self.assertTrue(miyabi.get("soloRecovered"))
        self.assertEqual(miyabi["badge"], "YT+IG+TT")
        self.assertEqual(miyabi["platforms"], ["youtube", "instagram", "tiktok"])
        self.assertEqual(miyabi["uncollected"], ["x"])
        for k in ("youtube", "instagram", "tiktok"):
            self.assertIsInstance(miyabi[k], int, k)
            self.assertGreater(miyabi[k], 0, k)
        self.assertEqual(miyabi["total"], miyabi["youtube"] + miyabi["instagram"] + miyabi["tiktok"])
        # 2027-01-02 X 실측으로 X 랭킹 편입된 솔로 — 水木春花(X 17,132)
        mizuki = self.by_name["水木春花"]
        self.assertEqual(mizuki["x"], 17132)
        self.assertEqual(mizuki["badge"], "X+YT+IG+TT")
        yuki = self.by_name["柏木由紀"]
        self.assertIsNone(yuki["x"])
        self.assertEqual(yuki["badge"], "YT")
        self.assertIsInstance(yuki["youtube"], int)
        self.assertGreater(yuki["youtube"], 0)
        # 74a944af 에서 X 랭킹으로 편입된 松山あおい 는 X 포함 4대 배지(솔로 복구 행이 아니다)
        aoi = self.by_name["松山あおい"]
        self.assertTrue(aoi["x"] > 0)
        self.assertEqual(aoi["badge"], "X+YT+IG+TT")
        self.assertIsNone(aoi.get("soloRecovered"))
        # 가드된 솔로는 들어오지 않는다 — K-POP·excludeFromRanking·보호
        for name in ("태연 (소녀시대)", "J.Y. Park", "まあちゃん8歳", "二宮和也"):
            self.assertNotIn(name, self.by_name, name)
        # 배치2 신규 64팀이 모두 합쳐져 타깃 895팀이 수집 결과에 있다 — 미수집 신규 0
        # (2026-12-30 5c25acec SNS 링크 3차 발굴로 타깃 CSV 에 TikTok +6행 → 901행, 그 6팀은 아직 미수집·랭킹 밖)
        pt = self.report["tiktok"]["pending_targets"]
        # 2026-12-31 #119981 4팀 추가 → 타깃 902행 · 수집 899팀 (보호 3팀은 타깃에서 빠져 있으나 수집 스냅샷에는 남음)
        self.assertEqual((pt["target_rows"], pt["collected_rows"]), (1076, 974))  # 2027-01-02 새벽 빈 팀 배치 tiktok 링크 신규 2팀
        self.assertEqual(pt["not_yet_collected"], 105)  # 2027-01-02 새벽 빈 팀 배치 +2 → 1076/974/105
        self.assertEqual(pt["in_ranking"], ["Next:GEM!", "テンゴクカルテ"])  # 2027-01-02 유키 X 확인으로 X 랭킹 편입된 2팀(타깃엔 남아 있음)
        # 대신 값이 비어 있는 팀(not_found·정제 제외)은 0 이 아니라 미수집
        for name in ("W.ダブルヴィー", "チルミチル", "ハウツー世界征服"):
            self.assertIsNone(self.by_name[name]["tiktok"], name)
            self.assertIn("tiktok", self.by_name[name]["uncollected"], name)
            self.assertEqual(self.by_name[name]["total"], self.by_name[name]["x"]
                             + (self.by_name[name]["youtube"] or 0)
                             + (self.by_name[name]["instagram"] or 0), name)

    def test_aimi_youtube_batch_verified_and_merged(self):
        """아이미 검증 배치(aimi_batch3 478 + batch4 115 + delta1 1 + delta2 9) — 제외 사유별 58+24 · needs_check 28격리."""
        doc = self.doc
        yt = self.report["youtube"]
        aimi = yt["aimi"]
        self.assertEqual(aimi["rows"], 615)
        self.assertEqual(aimi["skipped_existing"], 0)
        self.assertEqual([b["batch"] for b in aimi["batches"]], ["aimi_batch3", "aimi_batch4", "aimi_yt_delta1", "aimi_yt_delta2", "aimi_yt_20270102"])
        self.assertEqual(aimi["batches"][0]["file"], "result_aimi_yt_batch_2026-12-30.json")
        self.assertEqual(aimi["batches"][0]["rows"], 478)
        self.assertEqual(aimi["batches"][1]["file"], "result_aimi_yt_batch_2026-12-31.json")
        self.assertEqual(aimi["batches"][1]["rows"], 115)
        self.assertEqual(aimi["batches"][1]["collectedAt"], "2026-12-31T00:40:07+09:00")
        # delta1 — 라운드22 신규 프로필 紫桜倖那 의 YouTube(@siou0103 · 공개 HTML 실측 349명)
        self.assertEqual(aimi["batches"][2]["file"], "result_aimi_yt_delta1_2026-12-31.json")
        self.assertEqual(aimi["batches"][2]["rows"], 1)
        self.assertEqual(aimi["batches"][2]["collectedAt"], "2026-12-31T01:54:09+09:00")
        self.assertEqual(aimi["batches"][2]["counts"], {"accepted_ok": 1})
        # delta2 — 아이미 result_아이미_yt_2026-12-31_delta2.json(ok 9팀 · not_found 36팀은 URL 없음 → 미반영)
        self.assertEqual(aimi["batches"][3]["file"], "result_aimi_yt_delta2_2026-12-31.json")
        self.assertEqual(aimi["batches"][3]["rows"], 9)
        self.assertEqual(aimi["batches"][3]["collectedAt"], "2026-12-31T22:13:50+09:00")
        self.assertEqual(aimi["batches"][3]["counts"], {"accepted_ok": 9})
        self.assertEqual(aimi["meta"]["file"], "result_aimi_yt_2027-01-02.json")
        self.assertEqual(aimi["meta"]["collectedAt"], "2027-01-02T09:59:33+09:00")
        self.assertEqual(aimi["counts"], {
            "accepted_hidden": 1, "accepted_ok": 614, "duplicate_team_variant": 7, "fan_channel": 1,
            "http_404": 5, "mismatch_same_name_channel": 3, "not_found": 1,
            "occupied_existing_value": 37, "personal_channel_mismatch": 6, "shared_agency_channel": 2,
            "shared_channel_in_batch": 6, "shared_channel_with_existing_team": 21, "topic_channel": 5,
        })
        rej = aimi["rejected"]
        self.assertEqual(len(rej), 94)
        by_reason = {}
        for r in rej:
            by_reason.setdefault(r["reason"], set()).add(r["team"])
        self.assertEqual(by_reason["http_404"], {"アカデミック・ホラー", "小原涼", "有栖川かがみ", "TYRIZ.", "NIis"})
        self.assertEqual(by_reason["not_found"], {"SEVEN4"})
        self.assertEqual(by_reason["shared_channel_with_existing_team"], {
            "大阪24区ガールズ", "노기자카46 (乃木坂46)", "Charlotte",
            "Hi-Fi GIRLs PROJECT osaka Morpho", "Hi-Fi GIRLs PROJECT", "水木春花(はるまし)",
            "永久のLovin'Struck（とこらび）", "MELT THE BULLET", "逆転ねこぱんちっ！", "世ノ果テデ人形ハ唯晒フ"})
        self.assertEqual(by_reason["shared_channel_in_batch"], {
            "Yo2La", "寄絃-Yo2La", "ばたんキュン", "ぱたんキュン",
            "Hi-Fi GIRLs PROJECT osaka Poifull", "Poifull"})
        self.assertEqual(by_reason["duplicate_team_variant"], {
            "ぱたんキュン", "寄絃-Yo2La", "Hi-Fi GIRLs PROJECT osaka Poifull", "白瀬乃愛"})
        self.assertEqual(by_reason["personal_channel_mismatch"], {"相沢梨紗", "YOTAKA", "らいあ→ちゅ→ん", "何芸娜x何芝蓉"})
        self.assertEqual(by_reason["mismatch_same_name_channel"], {"瞬間シネマ", "城田 ゆりあ"})
        self.assertEqual(by_reason["fan_channel"], {"田中れいな"})
        self.assertEqual(by_reason["topic_channel"], {"ちょこはち", "原宿眠眠", "奥津マリリ", "FORWAN", "Will Never Stop"})
        self.assertEqual(by_reason["shared_agency_channel"], {"リットクロス"})
        self.assertEqual(len(aimi["review_isolated"]), 28)
        self.assertTrue(all(r["reviewStatus"] == "needs_check" for r in aimi["review_isolated"]))
        # 연령 보호 2팀(CHEERFUL · メトロポリス)은 needs_check 격리 — 채택 0 · 후보 URL 만 남는다
        iso = {r["team"]: r for r in aimi["review_isolated"]}
        self.assertIn("CHEERFUL", iso)
        self.assertIn("メトロポリス", iso)
        self.assertTrue(iso["CHEERFUL"].get("candidateYoutubeUrl"))
        self.assertTrue(iso["メトロポリス"].get("candidateYoutubeUrl"))
        for name in ("CHEERFUL", "メトロポリス"):
            if name in self.by_name:
                self.assertIsNone(self.by_name[name]["youtube"], name)
        # 채택분은 숫자가 들어가고 — 상위 대형 팀(숫자는 자동 실측으로 갱신 → 값이 있음만 확인)
        for name in ("メノニューイヤー", "豆柴の大群", "仮面女子", "STU48"):
            self.assertIsInstance(self.by_name[name]["youtube"], int, name)
            self.assertGreater(self.by_name[name]["youtube"], 0, name)
        self.assertIsInstance(self.by_name["ミスティア！"]["youtube"], int)
        self.assertGreater(self.by_name["ミスティア！"]["youtube"], 0)
        # 제외분은 숫자가 없다(미수집) — 랭킹 안에서 공유/중복 · 개인/팬 채널로 빠진 팀
        for name in ("瞬間シネマ", "大阪24区ガールズ", "YOTAKA", "Hi-Fi GIRLs PROJECT",
                     "Hi-Fi GIRLs PROJECT osaka Morpho", "逆転ねこぱんちっ！"):
            self.assertIsNone(self.by_name[name]["youtube"], name)
        # 표기 변형 3쌍 — 정본 한쪽만 채택(중복 합산 금지)
        self.assertIsInstance(self.by_name["ばたんキュン"]["youtube"], int)
        self.assertEqual(self.by_name["ばたんキュン"]["badge"], "X+YT+TT")
        self.assertIsInstance(self.by_name["Poifull"]["youtube"], int)
        self.assertEqual(self.by_name["Poifull"]["badge"], "X+YT")
        # 배치4 채택 27팀(재조회 실측 구독자 수) — 랭킹 안 채택분
        for name in ("ウメコマチ", "わんふぁす！", "空想と妄想とキミの恋した世界。", "ミケネコガールズ",
                     "アカデミック・ホラー", "空色Glitter"):
            self.assertIsInstance(self.by_name[name]["youtube"], int, name)
            self.assertGreater(self.by_name[name]["youtube"], 0, name)
        self.assertEqual(self.by_name["アカデミック・ホラー"]["badge"], "X+YT+IG+TT")
        # 기존 유효 팀은 그대로 유지(공유 채널로 빠지지 않는다)
        self.assertIsInstance(self.by_name["乃木坂46"]["youtube"], int)
        self.assertIsInstance(self.by_name["新生★大阪24区ガールズ"]["youtube"], int)
        # 이미 YouTube 값이 있던 팀은 덮어쓰지 않는다(값 유지)
        self.assertIsInstance(self.by_name["buGG"]["youtube"], int)
        self.assertIsInstance(self.by_name["Red Radiance"]["youtube"], int)

    def test_cleaning_report_records_every_exclusion(self):
        yt = self.report["youtube"]
        ig = self.report["instagram"]
        tt = self.report["tiktok"]
        self.assertEqual(yt["total_items"], 1694)  # 1682 + 2027-01-02 아이미 실측 12
        # 2026-12-31 보호 팀·멤버 랭킹 제외 반영: YT 1,032→1,031 · IG 647→644 · TT 632→630
        # 2027-01-01 솔로 SNS 복구 — X 랭킹 밖 솔로 169팀(x: null)을 포함해 유효 팀 수가 늘었다
        self.assertEqual(yt["valid_teams"], 1208)  # 1206 + にょロボてぃくす + くまま
        self.assertEqual(ig["total_items"], 959)   # 955 + 2026-12-31 #119981 4팀
        self.assertEqual(ig["valid_teams"], 746)   # 649 + 솔로 80
        self.assertEqual(tt["total_items"], 974)   # 960 + 솔로 복구 실측 14팀
        self.assertEqual(tt["valid_teams"], 786)   # 696 + 솔로 75
        yc = yt["excluded_counts"]
        self.assertEqual(yc.get("exclude_from_ranking"), 7)
        self.assertEqual(yc.get("mismatch_official_channel"), 1)
        self.assertEqual(yc.get("kpop_channel_mismatch"), 1)
        self.assertEqual(yc.get("mismatch_other_group"), 2)  # UNDO + 2027-01-01 솔로 복구 검수 FLORERISA(@florerisa → ペパーミント)
        self.assertEqual(yc.get("status_hidden"), 7)  # CUTIE STREET 은 개인 계정 오매칭 · DOPA!LOVE(아이미 배치·구독자 비공개)
        self.assertEqual(yc.get("mismatch_private_account"), 1)
        self.assertEqual(yc.get("status_not_found"), 17)
        self.assertEqual(yc.get("status_video_url"), 3)
        self.assertEqual(yc.get("kpop_guard"), 23)  # 20 + 아이미 배치 2 + 2026-12-31 보호 팀 재분류(−1 not_in_ranking → +1)
        self.assertEqual(yc.get("not_in_ranking"), 383)  # 373 + 2027-01-02 아이미 비랭킹 10
        self.assertEqual(len(yt.get("solo_recovered") or []), 57)
        # 공용/중복 채널 — 병합 스냅샷 전체 판정: 19그룹 · 랭킹 팀 40팀 제외 (기존 14그룹 33팀 + 배치2 7팀)
        self.assertEqual(len(yt["shared_channels"]), 20)
        self.assertEqual(sum(len(g["in_ranking_teams"]) for g in yt["shared_channels"]), 41)
        self.assertEqual(yc.get("shared_agency_channel"), 41)
        # 공용 채널로 빠진 랭킹 팀들은 youtube 가 전부 null
        for g in yt["shared_channels"]:
            for name in g["in_ranking_teams"]:
                self.assertIsNone(self.by_name[name]["youtube"], name)
        # 배치2 병합·오기 수정 기록 — buGG @buGG_ido(404) → @buGG_idol 5,950
        self.assertEqual(yt["merge"], {"rows": 1054, "base_rows": 913, "new_team_rows": 141, "corrections_applied": 1})
        self.assertEqual(yt["corrections_applied"][0]["team"], "buGG")
        self.assertEqual(yt["corrections_applied"][0]["new_url"], "https://www.youtube.com/@buGG_idol")
        self.assertEqual(yt["corrections_applied"][0]["new_subscribers"], 5950)
        self.assertEqual(yt["meta"]["stats"], {"total": 1694, "ok": 1666, "hidden": 8, "video_url": 3,
                                                "not_found": 17, "failed": 0})
        shared_teams = {e["team"] for e in yt["excluded"] if e["reason"] == "shared_agency_channel"}
        for name in ("Atelier Palette", "お願い!!フルハウス", "リリシック学園", "クモリノチ。",
                     "REBEL REBEL", "EVERYTHING IS WONDER", "アップアップガールズ（プロレス）"):
            self.assertIn(name, shared_teams)
        # ウルトラ·CUTIE STREET 오매칭 기록
        excluded = {(e["team"], e["reason"]) for e in yt["excluded"]}
        self.assertIn(("ウルトラめっちゃ凄く良いグループ", "mismatch_official_channel"), excluded)
        self.assertIn(("CUTIE STREET", "mismatch_private_account"), excluded)
        ic = ig["excluded_counts"]
        self.assertEqual(ic.get("status_failed"), 26)
        self.assertEqual(ic.get("status_not_found"), 10)
        self.assertEqual(ic.get("status_private"), 2)
        self.assertEqual(ic.get("non_account_handle"), 1)
        for reason in ("mismatch_other_account", "corporate_shared_account", "kpop_mismatch",
                       "brand_account_mismatch", "personal_account_mismatch"):
            self.assertEqual(ic.get(reason), 1, reason)
        # 공용 Instagram 핸들 8그룹(랭킹 안 10팀) 제외 — 2026-12-30 유키 QA #117937 B3
        self.assertEqual(ic.get("shared_instagram_handle"), 10)
        self.assertEqual(len(ig["shared_handle_groups"]), 8)
        self.assertEqual(ic.get("not_in_ranking"), 138)  # 2027-01-02 유키 X 병합으로 랭킹 편입된 팀이 빠져 141→138
        self.assertEqual(len(ig.get("solo_recovered") or []), 8)
        # TikTok 정제 내역 (831 스냅샷 + 배치2 신규 64 + 오기 수정 13 = 895항목)
        tc = tt["excluded_counts"]
        self.assertEqual(tc.get("status_not_found"), 36)
        self.assertEqual(tc.get("video_url_not_profile_url"), 3)
        self.assertNotIn("mismatch_other_account", tc)           # 乃木坂46 은 배치2에서 공식 핸들로 복구됨
        self.assertEqual(tc.get("kpop_mismatch"), 1)             # Pixy (K-POP PIXY)
        self.assertEqual(tc.get("corporate_shared_account"), 1)  # メリーミューズ (JOYSOUND)
        self.assertEqual(tc.get("shared_tiktok_url"), 13)  # 12 + 2027-01-02 유키 병합 팀 1(공용 TikTok URL)
        self.assertEqual(tc.get("zero_followers"), 2)            # AMUTA · Zinnia (statsV2=0 → 미수집)
        self.assertEqual(tc.get("not_in_ranking"), 120)  # 2027-01-02 유키 병합으로 랭킹 편입된 팀이 빠져 123→120
        self.assertEqual(tc.get("kpop_guard"), 11)  # 8 + 2026-12-31 보호 팀 재분류 3
        self.assertNotIn("exclude_from_ranking", tc)
        self.assertEqual(len(tt["shared_url_groups"]), 10)
        self.assertEqual(tt["outlier_guard"], {"min_ratio": 50.0, "min_followers": 100000})
        self.assertEqual(sorted(v["team"] for v in tt["verified_ok"]), ["Red Radiance", "愛探眼影"])
        self.assertEqual(set(tt["mismatch"]), {"乃木坂46", "Pixy", "メリーミューズ"})
        tt_excl = {(e["team"], e["reason"]) for e in tt["excluded"]}
        for name in ("HyperMelty", "idy", "Lily wonder"):
            self.assertIn((name, "video_url_not_profile_url"), tt_excl)
        self.assertIn(("Pixy", "kpop_mismatch"), tt_excl)
        self.assertIn(("メリーミューズ", "corporate_shared_account"), tt_excl)
        for name in ("Atelier Palette", "Morpho", "Hi-Fi GIRLs PROJECT osaka Morpho",
                     "Poifull", "Hi-Fi GIRLs PROJECT osaka Poifull", "LEIWAN",
                     "サークルライチ塾生", "サークルライチ塾生三期",
                     "シャルロット", "クモリノチ。", "リリシック学園"):
            self.assertIn((name, "shared_tiktok_url"), tt_excl)
        self.assertNotIn(("乃木坂46", "mismatch_other_account"), tt_excl)
        # 배치2 병합 기록
        self.assertEqual(tt["merge"], {"rows": 960, "base_rows": 831, "new_team_rows": 129, "corrections_applied": 13})
        self.assertEqual(len(tt["corrections_applied"]), 13)
        corr = {c["team"]: c for c in tt["corrections_applied"]}
        self.assertEqual(corr["乃木坂46"]["new_followers"], 1204861)
        self.assertEqual(corr["乃木坂46"]["old_followers"], 24)
        self.assertEqual(corr["チルミチル"]["status"], "not_found")
        self.assertIsNone(corr["チルミチル"]["new_followers"])
        pt = tt["pending_targets"]
        self.assertEqual((pt["target_rows"], pt["collected_rows"], pt["not_yet_collected"]), (1076, 974, 105))  # 2027-01-02 새벽 빈 팀 배치 +2
        # reason 별 합 = 전체 항목 수(빠진 항목 없음)
        self.assertEqual(sum(yc.values()) + yt["valid_teams"], yt["total_items"])
        self.assertEqual(sum(ic.values()) + ig["valid_teams"], ig["total_items"])
        self.assertEqual(sum(tc.values()) + tt["valid_teams"], tt["total_items"])


class SnsProfileHandleCorrectionTests(unittest.TestCase):
    """TikTok 구 핸들 12건 + buGG YouTube 오타 1건 — 프로필 원본·대상 CSV 교정(2026-12-30)."""

    TT_EXPECTED = {
        "乃木坂46": "https://www.tiktok.com/@nogizaka46_official",
        "CUTIE STREET": "https://www.tiktok.com/@cutie_street",
        "HKT48": "https://www.tiktok.com/@hkt48official",
        "hakanai": "https://www.tiktok.com/@hakanaistory",
        "彩星夏海": "https://www.tiktok.com/@natsumi_tss_v",
        "ジエメイ": "https://www.tiktok.com/@jiemei.idol",
        "STAiNY": "https://www.tiktok.com/@stainy_official7",
        "フューチャーサイダー": "https://www.tiktok.com/@chaider_info_",
        "Sophià la Mode": "https://www.tiktok.com/@sophi.la.mode",
        "むーぷり": "https://www.tiktok.com/@mupuri_official_2",
        "にちようびのきしかいせい": "https://www.tiktok.com/@uchinoko_kawaii_h2",
        "Poupée²": "https://www.tiktok.com/@poupee2_official",
        "チルミチル": "https://www.tiktok.com/@chiru_mi_chiru",  # 동일 핸들(209002 열람 제한)
    }

    @classmethod
    def setUpClass(cls):
        cls.profiles = json.loads(read("data/idol_team_profiles.json"))
        cls.by_name = {t["name"]: t for t in cls.profiles["teams"]}
        with open(ROOT / "data" / "targets" / "tiktok_targets.csv", encoding="utf-8-sig", newline="") as fh:
            cls.targets = {r["team"]: r for r in csv.DictReader(fh)}

    def test_tiktok_profile_links_use_official_handles(self):
        self.assertEqual(len(self.TT_EXPECTED), 13)
        for name, url in self.TT_EXPECTED.items():
            links = self.by_name[name].get("links") or {}
            self.assertEqual(links.get("tiktok"), url, name)

    def test_bugg_youtube_typo_fixed_in_profile(self):
        links = self.by_name["buGG"]["links"]
        self.assertEqual(links["youtube"], "https://www.youtube.com/@buGG_idol")
        self.assertNotIn("@buGG_ido\"", read("data/idol_team_profiles.json"))

    def test_tiktok_targets_csv_follows_profile(self):
        for name, url in self.TT_EXPECTED.items():
            self.assertEqual(self.targets[name]["tiktok_url"], url, name)
        csv_text = read("data/targets/tiktok_targets.csv")
        for old in ("@nogizaka46,", "@nogizaka46\n", "@cutie_street_,", "@hkt48_official_", "@pp2_official",
                    "@hakanai_story", "@sundayrevival_", "@mupuri_official,", "@jiemei_idol",
                    "@stainy_official,", "@natsumi_tss,", "@chaider_info,", "@sophia_la_mode"):
            self.assertNotIn(old, csv_text, old)
        # 2026-12-30 SNS 발굴 3차 반영으로 TikTok 프로필 링크 +6 → tiktok_targets 895→901행
        # 2026-12-31 미성년·주니어 보호 팀(SUGAR MINE·まあちゃん8歳·ハイシーユース) 제외(−3) = 898행
        self.assertEqual(len(self.targets), 1076)  # 2027-01-02 새벽 빈 팀 배치 tiktok 링크 신규 2팀 → 1076행


class SnsRankingPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("ranking.html")
        cls.js = read("assets/ranking.js")
        cls.css = read("assets/ranking.css")
        cls.ja = read("ranking-ja.html")

    def test_tab_and_panel_markup_ko_ja(self):
        # 2026-12-30 #117724·#117732 — `그룹 합계 랭킹` + `🌐 SNS 합계` → `👥 그룹 랭킹` 1탭 통합(2탭 구조)
        for needle in ('id="rk-panel-teams"', 'id="rk-team-list"', 'id="rk-team-result"', 'id="rk-team-empty"',
                       'data-rk-tab="members"', 'data-rk-tab="teams"',
                       'aria-controls="rk-panel-teams"', 'id="rk-tab-teams"',
                       'data-ko="👥 그룹 랭킹" data-ja="👥 グループランキング"', 'role="tabpanel"'):
            self.assertIn(needle, self.html, needle)
        # 구 SNS 합계 탭·전용 패널 제거 (🌐 버튼 완전 삭제)
        for gone in ('data-rk-tab="sns"', 'id="rk-tab-sns"', 'id="rk-panel-sns"',
                     'id="rk-sns-list"', 'id="rk-sns-result"', 'id="rk-sns-empty"',
                     '🌐 SNS 합계', '🌐 SNS合計', '🌐 SNS 합계는', '🌐 SNS合計は'):
            self.assertNotIn(gone, self.html, gone)
        # 기본 탭은 X 랭킹(멤버) 유지 — 통합 그룹 패널은 hidden
        self.assertRegex(self.html, r'<button class="rk-tab active"[^>]*data-rk-tab="members"[^>]*aria-selected="true"')
        self.assertRegex(self.html, r'<section class="rk-panel" id="rk-panel-teams"[^>]*hidden>')
        # 통합 그룹 패널 = 플랫폼 멀티 토글 칩(X 기본 ON) + 안내문 2종 + 하나의 목록
        panel = self.html.split('id="rk-panel-teams"', 1)[1].split("</section>", 1)[0]
        for needle in ('id="rk-sns-plat-bar"', 'data-rk-sns-plat="x"', 'data-rk-sns-plat="youtube"',
                       'data-rk-sns-plat="instagram"', 'data-rk-sns-plat="tiktok"',
                       'id="rk-sns-plat-reset"', 'id="rk-sns-plat-hint"',
                       'id="rk-team-note"', 'id="rk-sns-note"'):
            self.assertIn(needle, panel, needle)
        self.assertRegex(self.html, r'<button class="rk-sns-plat-chip active"[^>]*data-rk-sns-plat="x"[^>]*aria-pressed="true"')
        # 안내문: 2026-12-30 #117523 2줄 문구로 축약 · #117536 🌐 이모지 제거 — 한/일 쌍
        self.assertIn("선택한 SNS 실측값만 더해 순위를 계산해요. '미수집'은 합계에서 빠져요.", self.html)
        self.assertIn("選んだSNSの実測値だけを合計して順位を計算します。「未収集」は合計外です。", self.html)
        self.assertNotIn("4대 SNS 실측값을 그대로", self.html)
        self.assertNotIn("4大SNSの実測値をそのまま", self.html)
        # '아직 미수집' 이라는 낡은 TikTok 문구 제거
        self.assertNotIn("TikTok은 아직 미수집이에요", self.html)
        self.assertNotIn("TikTokはまだ未収集です", self.html)
        # 히어로 소개문 1줄 (#117806) — 2탭 통합에 맞춰 🌐·グループ合計·SNS合計 언급 없이 깔끔하게
        self.assertIn("아이돌·그룹의 SNS 팔로워 랭킹을 한눈에 확인하세요.", self.html)
        self.assertIn("アイドル・グループのSNSフォロワー数をランキングでチェック！", self.html)
        self.assertNotIn("YouTube·Instagram·TikTok 실측값까지", self.html)
        self.assertNotIn("YouTube・Instagram・TikTokの実測値", self.html)
        # 탭 순서: 멤버 → 그룹 랭킹 (2탭)
        order = [self.html.index('data-rk-tab="%s"' % t) for t in ("members", "teams")]
        self.assertEqual(order, sorted(order))
        # 신규 data-ko/data-ja 짝이 모두 깨끗(한쪽에 다른 언어 0)
        for m in re.finditer(r'data-ko="([^"]*)" data-ja="([^"]*)"', self.html):
            self.assertIsNone(JA.search(m.group(1)), m.group(1))
            self.assertIsNone(HANGUL.search(m.group(2)), m.group(2))

    def test_js_supports_sns_tab_and_region_rank(self):
        for needle in ("SNS_DATA_URL", 'data/idol_sns_totals.json', "snsRowHtml", "snsMetaHtml",
                       "snsBadgeHtml", "visibleSnsTeams", "regionRankActive", "originRankLabel",
                       "noteWrapHtml", "rk-team-list", "rk-team-result", "rk-team-empty",
                       "snsUncollected", "미수집", "未収集", "sns-cov", "rank-subrank",
                       "data-origin-rank", "data-sns-badge", "rankPosHtml(",
                       "normalizeTab", "groupIsXOnly", "groupResultText", "syncGroupNotes",
                       "rk-team-note", "rk-sns-note", "loadSns", "rk-period-chips",
                       "선택한 SNS 실측값만", "実測値だけを", "合計外です。"):
            self.assertIn(needle, self.js, needle)
        # 구 `?tab=sns` · `#sns` · `#rk-panel-sns` 링크는 통합 그룹 랭킹(teams)으로 폴백
        self.assertIn('t === "sns"', self.js)
        self.assertIn('t === "rk-panel-sns"', self.js)
        self.assertIn('t === "rk-panel-groups"', self.js)
        # 그룹 랭킹에서 YT/IG/TT 를 켜면 기간 탭·등락 안내를 숨긴다 (X 단독이면 유지 · #118129 멤버 랭킹도 IG/TT 켜면 숨김)
        self.assertIn("function periodControlsVisible() { return state.tab === \"members\" ? memberIsXOnly() : groupIsXOnly(); }", self.js)
        self.assertIn("periodChips.hidden = !periodControlsVisible()", self.js)
        # X 단독 모드에서는 기존 그룹 합계 보드(증감·구성 변경 제외·멤버 수)를 그대로 유지
        self.assertIn("teamRowHtml(t, displayRankOf(t))", self.js)
        self.assertIn("memberCompositionChanged", self.js)
        self.assertIn("T.counted(counted, total)", self.js)
        # 안내문 문구 wrap — 東京·す。가 한 span 안에 있어 중간에서 끊기지 않는다
        self.assertIn('"東京・"', self.js)
        self.assertIn('"今後見直す場合があります。"', self.js)
        # 배지 fallback 에도 TikTok(TT) 포함 — 2026-12-30 #117315~#117365 멀티 토글 칩: 선택 플랫폼 중 실측값 있는 것만 배지로
        self.assertIn('SNS_PLAT_SHORT = { x: "X", youtube: "YT", instagram: "IG", tiktok: "TT" }', self.js)
        self.assertIn("snsSelectedBadge", self.js)
        for needle in ("data-rk-sns-plat", "rk-sns-plat-reset", "rk-sns-plat-hint",
                       "snsSelectedTotal", "snsBoard", "snsResultDyn", "toggleSnsPlat",
                       "setSnsSelection", "snsMinOne", "snsResetAll", "snsResetXOnly"):
            self.assertIn(needle, self.js, needle)
        # 기본은 X만 ON (#117365) · 4개 칩은 HTML 에 있다
        for key in ("x", "youtube", "instagram", "tiktok"):
            self.assertIn('data-rk-sns-plat="%s"' % key, self.html, key)
        self.assertIn('snsSel: { x: true, youtube: false, instagram: false, tiktok: false }', self.js)
        ko_block = self.js.split("ko: {")[1].split("ja: {")[0]
        ja_block = self.js.split("ja: {")[1]
        self.assertIsNone(HANGUL.search(ja_block.split("\n  };")[0]), "ja STR 에 한글")
        self.assertNotIn("未収集", ko_block)

    def test_css_for_sns_and_region_rank(self):
        # 2탭 50:50 한 줄 그리드 · 구 SNS 탭 전용 규칙 제거
        tabs_rule = re.search(r"\.rk-tabs\s*\{([^}]*)\}", self.css, re.S)
        self.assertTrue(tabs_rule and "repeat(2, minmax(0, 1fr))" in tabs_rule.group(1))
        self.assertNotIn('.rk-tab[data-rk-tab="sns"]', self.css)
        for sel in (".rk-nb", ".rank-pos.regional",
                    ".rank-no.regional", ".rank-subrank", ".rank-badge.sns-cov",
                    ".sns-plat", ".sns-plat.uncollected", ".sns-plat.off", ".rk-sns-plat-chip",
                    ".rk-sns-plat-bar", ".rk-sns-plat-reset"):
            self.assertIn(sel, self.css, sel)
        rule = re.search(r"\.rk-nb\s*\{([^}]*)\}", self.css)
        self.assertTrue(rule and "nowrap" in rule.group(1))
        # 랭킹 버전 bump (2026-12-30 #117724·#117732 2탭 통합 → #117937 ?tab=sns 직행 링크 → #118129 멤버 랭킹 SNS 칩)
        self.assertIn("assets/ranking.js?v=20270101b", self.html)
        self.assertIn("assets/ranking.css?v=20270101b", self.html)
        self.assertNotIn("assets/ranking.js?v=20261230j", self.html)
        self.assertNotIn("assets/ranking.css?v=20261230i", self.html)

    def test_ja_stub_still_redirects_to_ja_ranking(self):
        self.assertIn('window.location.replace("ranking.html?" + rest.join("&"))', self.ja)
        self.assertIn("ranking.html?lang=ja", self.ja)
        self.assertEqual(HANGUL.findall(self.ja), [])


if __name__ == "__main__":
    unittest.main()
