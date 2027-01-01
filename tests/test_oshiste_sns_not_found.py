"""🧹 오시스테 죽은 SNS 링크(not_found 확정) 자동 숨김 — data/sns_not_found.json · scripts/build_sns_not_found.py 검증.

대상: scripts/build_sns_not_found.py · data/sns_not_found.json · assets/team-card.js · docs/team-modal-ui-rules.md
표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_sns_not_found as bsn  # noqa: E402

DOC = json.loads((ROOT / "data" / "sns_not_found.json").read_text(encoding="utf-8"))
TEAMS = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
SOCIAL = json.loads((ROOT / "data" / "team_social.json").read_text(encoding="utf-8"))
TEAM_CARD = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
UI_RULES = (ROOT / "docs" / "team-modal-ui-rules.md").read_text(encoding="utf-8")

IG_RE = re.compile(r"^https://www\.instagram\.com/[a-z0-9._]+/$")
TT_RE = re.compile(r"^https://www\.tiktok\.com/@[a-z0-9._]+$")


class SnsNotFoundDataTests(unittest.TestCase):
    def test_schema_and_counts(self):
        self.assertEqual(DOC["schema"], "oshiste-sns-not-found/1")
        self.assertEqual(DOC["version"], 1)
        self.assertEqual(DOC["platforms"], ["instagram", "tiktok"])
        self.assertEqual(DOC["scopes"], ["member", "team"])
        for scope in ("member", "team"):
            for plat in ("instagram", "tiktok"):
                urls = DOC[scope][plat]
                self.assertIsInstance(urls, list)
                self.assertGreater(len(urls), 0, f"{scope}.{plat} not empty")
                self.assertEqual(DOC["counts"][scope][plat], len(urls), f"counts {scope}.{plat}")
                keys = [bsn.norm_key(u) for u in urls]
                self.assertEqual(len(keys), len(set(keys)), f"unique {scope}.{plat}")
                for u in urls:
                    if plat == "instagram":
                        self.assertRegex(u, IG_RE, u)
                    else:
                        self.assertRegex(u, TT_RE, u)
        self.assertEqual(DOC["counts"]["total"]["instagram"],
                         DOC["counts"]["member"]["instagram"] + DOC["counts"]["team"]["instagram"])
        self.assertEqual(DOC["counts"]["total"]["tiktok"],
                         DOC["counts"]["member"]["tiktok"] + DOC["counts"]["team"]["tiktok"])
        # 2026-12-31 최종본 기준: member IG 168 → 2026-12-31 미유 IG 미수집 발굴 배치로 죽은 링크 14개가 살아있는 새 URL 로 교체돼 154 URL, member TT 128 (96 → statsV2 실측 32 추가 → TikTok 2차 시트 +14 −교체 5 → TikTok 3차 교체 9 제거), team IG 10, team TT 46행 중 교정 11 제외·중복 1 정리 34
        self.assertEqual(DOC["counts"]["member"]["instagram"], 154)
        self.assertEqual(DOC["counts"]["member"]["tiktok"], 128)
        self.assertEqual(DOC["counts"]["team"]["instagram"], 10)
        self.assertEqual(DOC["counts"]["team"]["tiktok"], 34)

    def test_linq_three_members_ig_not_found(self):
        # 2026-12-31 IG 미수집 발굴 배치: 海月らな의 죽은 kaizukirana → 살아있는 rana_kaizuki 교체(목록에서 빠짐)
        self.assertNotIn("https://www.instagram.com/kaizukirana/", DOC["member"]["instagram"])
        for h in ("orita_rizu0811", "hanayama_akari0602"):
            self.assertIn(f"https://www.instagram.com/{h}/", DOC["member"]["instagram"], h)
        # 같은 세 멤버의 TikTok 은 ok(팔로워 실측) → 숨김 목록에 없다
        self.assertFalse([u for u in DOC["member"]["tiktok"] if re.search("kaizuki|orita_rizu|hanayama", u)])
        # 나머지 LinQ 멤버의 살아있는 IG 는 목록에 없다
        for h in ("meku_0421", "morito_sawa0718", "kuroda_rei1112", "arimura_minami0621", "rana_kaizuki"):
            self.assertNotIn(f"https://www.instagram.com/{h}/", DOC["member"]["instagram"], h)

    def test_team_official_dead_links(self):
        self.assertIn("https://www.instagram.com/florerisa_idol/", DOC["team"]["instagram"])   # FLORERISA IG
        self.assertIn("https://www.tiktok.com/@aisteal_official", DOC["team"]["tiktok"])      # AISTEAL TT
        self.assertIn("https://www.instagram.com/uron0906/", DOC["team"]["instagram"])        # EURO' N NIGHT IG
        self.assertIn("https://www.tiktok.com/@flore__risa", DOC["team"]["tiktok"])           # FLORERISA TT
        self.assertIn("https://www.tiktok.com/@supergirls_tiktok", DOC["team"]["tiktok"])     # SUPER☆GiRLS TT

    def test_corrected_gated_failed_private_are_not_hidden(self):
        # 오기 교정으로 살아난 팀 TikTok URL (batch2 corrections new_status=ok)
        for u in ("https://www.tiktok.com/@cutie_street", "https://www.tiktok.com/@hkt48official",
                  "https://www.tiktok.com/@nogizaka46_official", "https://www.tiktok.com/@poupee2_official",
                  "https://www.tiktok.com/@hakanaistory", "https://www.tiktok.com/@mupuri_official_2",
                  "https://www.tiktok.com/@jiemei.idol", "https://www.tiktok.com/@stainy_official7",
                  "https://www.tiktok.com/@natsumi_tss_v", "https://www.tiktok.com/@chaider_info_",
                  "https://www.tiktok.com/@sophi.la.mode", "https://www.tiktok.com/@uchinoko_kawaii_h2"):
            self.assertNotIn(u, DOC["team"]["tiktok"], "corrected url must stay: " + u)
        # gated(209002, oEmbed 로 계정 존재 확인) W.ダブルヴィー — 확정 죽은 링크가 아니다
        self.assertNotIn("https://www.tiktok.com/@w__official", DOC["team"]["tiktok"])
        # failed · private 팀 IG
        for u in ("https://www.instagram.com/4_star5.official/", "https://www.instagram.com/antares_official0613/",
                  "https://www.instagram.com/melnoir/"):
            self.assertNotIn(u, DOC["team"]["instagram"], "failed/private team IG kept: " + u)
        # failed · private 멤버 IG
        for u in ("https://www.instagram.com/kono.ionpw/", "https://www.instagram.com/cocona_aihara/",
                  "https://www.instagram.com/hinata_nanoda_1214/"):
            self.assertNotIn(u, DOC["member"]["instagram"], "failed/private member IG kept: " + u)

    def test_every_dead_url_is_referenced_by_current_repo_data(self):
        """현재 레포 데이터(idol_teams · team_social)가 실제로 그리는 URL 인지 대조 — 오래된 URL 방지."""
        member_idx, team_idx = bsn.repo_link_index(TEAMS, SOCIAL)
        allow_unused = {"instagram.com/kinjuri_gram", "tiktok.com/@nanase_iroha00",
                        "tiktok.com/@yuina_hns"}   # 수집 당시엔 있었지만 현재 레포 링크 없음(마지막은 2026-12-31 보호 팀 멤버 tiktokUrl 제거)
        # 2026-12-31 TikTok 2차 시트 확인분 — 시트 N열 URL 이 10221(없는 계정)로 확정됐지만 프로필엔 아직 URL 이 없어 그려지지 않는다
        # (같은 죽은 URL 을 다시 넣지 않도록 기록만 유지 · 西尾希美는 기존 죽은 URL 레코드가 따로 있어 시트 URL 만 추가)
        # 2026-12-31 탈퇴·졸업 멤버 10명 정리로 프로필에서 빠진 멤버의 죽은 링크 4건(기록만 유지 · 다시 그리지 않음)
        allow_unused |= {"instagram.com/lumino_minami", "instagram.com/mi73.lx", "instagram.com/tcc_rin",
                         "tiktok.com/@harukaecho_yui"}
        # 2027-01-01 유키 배치 4 졸업 정리로 フィルフェリーチェ 本多りこ 제거 → 그녀의 죽은 IG 링크(instagram.com/honda_rico)는 기록만 유지.
        allow_unused |= {"instagram.com/honda_rico", "tiktok.com/@honda_rico_"}
        allow_unused |= {"tiktok.com/" + h for h in (
            "@tiktok_yunanan", "@seika0705", "@58maaya58", "@ayapri_lucy", "@nozomi_irine",
            "@mochi_mochimochi48", "@himababy__", "@kokochan_557", "@rena_hemmi", "@senachannn1",
            "@kirana1024_1", "@sirocha_s", "@spring__chan", "@kohasudesu")}
        for scope, idx in (("member", member_idx), ("team", team_idx)):
            for plat in ("instagram", "tiktok"):
                for u in DOC[scope][plat]:
                    k = bsn.norm_key(u)
                    if k in idx[plat]:
                        continue
                    self.assertIn(k, allow_unused, f"{scope}.{plat} dead URL not drawn anywhere: {u}")


class BuilderLogicTests(unittest.TestCase):
    @staticmethod
    def _row(**kw):
        return kw

    def _build(self, m_ig, m_tt, t_ig, t_tt, corr=None):
        return bsn.build(
            {"platform": "instagram", "collectedAt": "x", "source": "t", "items": m_ig},
            {"results": m_tt},
            {"platform": "instagram", "collectedAt": "x", "source": "t", "items": t_ig},
            {"results": t_tt},
            corr, None, None,
        )

    def test_only_not_found_is_collected(self):
        doc, rep = self._build(
            [self._row(instagram_url="https://www.instagram.com/a1/", status="not_found"),
             self._row(instagram_url="https://www.instagram.com/a2/", status="ok", followers=10),
             self._row(instagram_url="https://www.instagram.com/a3/", status="failed"),
             self._row(instagram_url="https://www.instagram.com/a4/", status="private"),
             self._row(instagram_url="https://www.instagram.com/a5/", status="pending")],
            [self._row(tiktok_url="https://www.tiktok.com/@b1", status="not_found"),
             self._row(tiktok_url="https://www.tiktok.com/@b2", status="ok", followers=5),
             self._row(tiktok_url="https://www.tiktok.com/@b3", status="private")],
            [self._row(url="https://www.instagram.com/t1/", status="not_found"),
             self._row(url="https://www.instagram.com/t2/", status="failed")],
            [self._row(tiktok_url="https://www.tiktok.com/@tt1", status="not_found"),
             self._row(tiktok_url="https://www.tiktok.com/@tt2", status="ok")],
        )
        self.assertEqual(doc["member"]["instagram"], ["https://www.instagram.com/a1/"])
        self.assertEqual(doc["member"]["tiktok"], ["https://www.tiktok.com/@b1"])
        self.assertEqual(doc["team"]["instagram"], ["https://www.instagram.com/t1/"])
        self.assertEqual(doc["team"]["tiktok"], ["https://www.tiktok.com/@tt1"])
        self.assertEqual(doc["counts"]["total"]["instagram"], 2)
        self.assertEqual(rep["detail"]["member.instagram"]["conflict_ok"], 0)

    def test_corrections_revive_team_tiktok_url(self):
        corr = {"corrections": {"results": [
            {"team": "T", "old_tiktok_url": "https://www.tiktok.com/@old_handle", "new_status": "ok",
             "new_tiktok_url": "https://www.tiktok.com/@new_handle"},
            {"team": "G", "old_tiktok_url": "https://www.tiktok.com/@gated_handle", "new_status": "not_found",
             "new_tiktok_url": "https://www.tiktok.com/@gated_handle"},
        ]}}
        doc, rep = self._build(
            [], [],
            [],
            [self._row(tiktok_url="https://www.tiktok.com/@old_handle", status="not_found"),
             self._row(tiktok_url="https://www.tiktok.com/@gated_handle", status="not_found"),
             self._row(tiktok_url="https://www.tiktok.com/@dead_handle", status="not_found")],
            corr,
        )
        # 교정으로 살아난 @old_handle 만 빠지고, gated(not_found 그대로)·dead 는 남는다
        self.assertEqual(doc["team"]["tiktok"],
                         ["https://www.tiktok.com/@dead_handle", "https://www.tiktok.com/@gated_handle"])
        self.assertEqual(rep["detail"]["team.tiktok"]["excluded_corrected"], 1)

    def test_dedupes_same_handle_with_slash_or_query(self):
        doc, _ = self._build(
            [self._row(instagram_url="https://www.instagram.com/dup_idol/", status="not_found"),
             self._row(instagram_url="https://www.instagram.com/dup_idol", status="not_found"),
             self._row(instagram_url="https://instagram.com/dup_idol/?utm_source=x", status="not_found")],
            [], [], [],
        )
        self.assertEqual(doc["member"]["instagram"], ["https://www.instagram.com/dup_idol/"])

    def test_ok_and_not_found_conflict_fails_build(self):
        with self.assertRaises(ValueError):
            self._build(
                [self._row(instagram_url="https://www.instagram.com/same_idol/", status="not_found"),
                 self._row(instagram_url="https://www.instagram.com/same_idol/", status="ok", followers=1)],
                [], [], [],
            )


class TeamCardWiringTests(unittest.TestCase):
    def test_team_card_js_hides_dead_links_for_team_and_member(self):
        for needle in (
            'var SNS_NOT_FOUND_URL = dataUrl("data/sns_not_found.json")',
            'fetch(SNS_NOT_FOUND_URL, { cache: "no-cache" })',
            'function loadSnsNotFound()', 'function isSnsNotFound(scope, plat, url)',
            'if (isSnsNotFound("team", def.key, url)) return;',      # 팀 공식 아이콘
            'if (isSnsNotFound("team", key, url)) return;',          # 팀 링크 텍스트 버튼
            'if (isSnsNotFound("member", d.key, d.url)) return;',    # 멤버 카드 개인 아이콘
            'MEMBER_TIKTOK_ICON_SVG', 'fill="#111111"',
            '_snsNotFound: { load: loadSnsNotFound, isNotFound: isSnsNotFound }',
        ):
            self.assertIn(needle, TEAM_CARD, needle)

    def test_ui_rules_doc_has_rule_6(self):
        self.assertIn("## 6. `not_found` 확정 SNS 링크 아이콘 자동 숨김", UI_RULES)
        self.assertIn("data/sns_not_found.json", UI_RULES)
        self.assertIn("tests/test_oshiste_team_modal_member_sns.cjs", UI_RULES)


if __name__ == "__main__":
    unittest.main()
