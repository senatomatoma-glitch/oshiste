"""오시스테 SNS 링크 2차 무료 발굴 결과 반영(2026-12-30) 회귀 테스트.

정본: discovered_sns_links_batch2_2026-12-30.json 의 `discovered` 150건
      (verified 83 · high 46 · medium 21 · review_recommended 0)을
      data/idol_team_profiles.json 빈칸에만 반영 (97팀 · YouTube +53 · Instagram +33 · TikTok +64).
- 기존 links.youtube / instagram / tiktok 값은 절대 덮어쓰지 않는다.
- 초등학생 보호 팀(privacyNotice · hidePhotosAndMemberX) · excludeFromRanking ·
  artist/character(비아이돌) · 9時間1500円 무변경.
- 커버리지(프로필 전체 2,410팀): youtube 1,001→1,054 · instagram 932→965 · tiktok 833→897
  · 3종 모두 498→547 · 하나 이상 1,334→1,382.
- data/targets/* 4파일(summary.json 포함)이 같은 프로필 sha256 기준으로 최신화된다.
- 과거 스냅샷(data/follower_snapshots/2026-12-28.json · 2026-12-30.json) 무변경.
- 단, buGG YouTube 링크는 2026-12-30 오기 교정(@buGG_ido 404 → @buGG_idol 5,950)으로 교체됨.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import merge_discovered_sns_links as msns  # noqa: E402
import export_sns_targets as ex  # noqa: E402

APPLIED_150 = """\
W.ダブルヴィー	tiktok	https://www.tiktok.com/@w__official
カラフルスクリーム	tiktok	https://www.tiktok.com/@colorfulscream
丑03-USHIMITSU-	tiktok	https://www.tiktok.com/@ushimitsu_03
Charlotte	tiktok	https://www.tiktok.com/@charlotte_debut0208
いつかの夜に僕たちが、	youtube	https://www.youtube.com/@ITSUYORU-official
NaNiYoRi	youtube	https://www.youtube.com/@naniyori3119
文坂なの	youtube	https://www.youtube.com/@ayasaka_nano
文坂なの	tiktok	https://www.tiktok.com/@ayasaka_nano
4Ø4.	youtube	https://www.youtube.com/@4o4.official-info
4Ø4.	instagram	https://www.instagram.com/404_information/
4Ø4.	tiktok	https://www.tiktok.com/@404.info
INUWASI	tiktok	https://www.tiktok.com/@inuwasi_official
MAGMAZ	tiktok	https://www.tiktok.com/@magmaz_jp
THE EUPHORIA	instagram	https://www.instagram.com/euph__info/
amini	youtube	https://www.youtube.com/@amini_official
amini	tiktok	https://www.tiktok.com/@amini_official_
グデイ	instagram	https://www.instagram.com/gday_official/
リリシック学園	tiktok	https://www.tiktok.com/@lilysicgakuen
FiDZ	youtube	https://www.youtube.com/@fidz3216
FiDZ	tiktok	https://www.tiktok.com/@fidz_official7
INSRiA	youtube	https://www.youtube.com/@insria_jpn
INSRiA	tiktok	https://www.tiktok.com/@insria_0203
LunouirTiara	tiktok	https://www.tiktok.com/@lunouir_tiara
MELYUME	youtube	https://www.youtube.com/@melyume-offical
MELYUME	tiktok	https://www.tiktok.com/@melyume.info
PHiZZ	youtube	https://www.youtube.com/channel/UCJRqNM9hI7qGoOdZpSH4iFw
QunQun	youtube	https://www.youtube.com/@qun
Quubi	tiktok	https://www.tiktok.com/@quubi_o
ばり♡KAWA!!	instagram	https://www.instagram.com/barikawa092/
マイノリティアラート	youtube	https://www.youtube.com/@MINORITYALERT
神様の言う通り	youtube	https://www.youtube.com/@kamisama_jp
サクヤコノハナ	youtube	https://www.youtube.com/@サクハナちゃんねるサクヤコノハナ公式
Cosmoslay	youtube	https://www.youtube.com/@cosmoslayofficial
iMiN!	instagram	https://www.instagram.com/imin_idol/
LilyS/ash	youtube	https://www.youtube.com/@lilsla_official
Ringwanderung	tiktok	https://www.tiktok.com/@ringwanderung_official
Tohkei	youtube	https://www.youtube.com/@tohkei_info
UPローチ	tiktok	https://www.tiktok.com/@uproach
LOOPARADE	youtube	https://www.youtube.com/@looparade_official
LOOPARADE	tiktok	https://www.tiktok.com/@looparade5
buGG	youtube	https://www.youtube.com/@buGG_idol
buGG	tiktok	https://www.tiktok.com/@bugg_idol
アルテミスの翼	instagram	https://www.instagram.com/wingsofartemis/
ハニースパイスRe.	tiktok	https://www.tiktok.com/@honeyspice_tiktok
ポラリスマイル	youtube	https://www.youtube.com/@polarismile-idol
ポラリスマイル	tiktok	https://www.tiktok.com/@polarismile
KAIJU ON THE STAGE	youtube	https://www.youtube.com/@KAIJUONTHESTAGE
きゅ〜くる	youtube	https://www.youtube.com/@cu_clu
きゅ〜くる	tiktok	https://www.tiktok.com/@cu_clu
COLOR of COLOR	tiktok	https://www.tiktok.com/@color_of_color_official
Loulouchouchou	tiktok	https://www.tiktok.com/@llcc_tiktok
Red Radiance	youtube	https://www.youtube.com/@redradianceofficial
空想ロマンス	youtube	https://www.youtube.com/channel/UC4d3yIgfLvqtdPUAeV6neOw
空想ロマンス	instagram	https://www.instagram.com/kuuso_info/
フィルフェリーチェ	tiktok	https://www.tiktok.com/@fulufuli.official
ミニワチャ	youtube	https://www.youtube.com/@miniwacha
MAGICAL SPEC	instagram	https://www.instagram.com/magical_spec/
MAGICAL SPEC	tiktok	https://www.tiktok.com/@magispe._.japan
東京CuteCute	instagram	https://www.instagram.com/gce_tcc/
参宮橋駅前女子	youtube	https://www.youtube.com/channel/UCCzRSCXPOgpif-iWzMfOJYw
参宮橋駅前女子	instagram	https://www.instagram.com/sanjo_idol/
参宮橋駅前女子	tiktok	https://www.tiktok.com/@sangubashi
DRAWCY	youtube	https://www.youtube.com/@DRAWCY_official
ki.o.ku	tiktok	https://www.tiktok.com/@ki.o.ku
パピマシェ	youtube	https://www.youtube.com/channel/UCxHXc4aP7Pl_qqlQRbkUHOQ
パピマシェ	instagram	https://www.instagram.com/papi_mache/
パピマシェ	tiktok	https://www.tiktok.com/@papillon_marche
ゼンゼロランカー	tiktok	https://www.tiktok.com/@zenzero_ranker
Gran☆Ciel	tiktok	https://www.tiktok.com/@gran_ciel_0320
MAPA	tiktok	https://www.tiktok.com/@lovepiiiiii
センチメンタル喫茶	youtube	https://www.youtube.com/@sentimentalkissa
KAMAITACI	youtube	https://www.youtube.com/@kamaitaci_o
KAMAITACI	tiktok	https://www.tiktok.com/@KAMAITACI_O
KATACOTO＊BANK	tiktok	https://www.tiktok.com/@katacotobank.new
めろばぐ	youtube	https://www.youtube.com/@melo__bug
めろばぐ	tiktok	https://www.tiktok.com/@melo__bug
KACHIDOKI	instagram	https://www.instagram.com/kachidoki_hnk/
KACHIDOKI	tiktok	https://www.tiktok.com/@kachidoki_official
あいどっぐる	instagram	https://www.instagram.com/idogl.official/
玉響storage	youtube	https://www.youtube.com/@goat_official_2025
玉響storage	instagram	https://www.instagram.com/tamayurastorage/
玉響storage	tiktok	https://www.tiktok.com/@tamayurastorage
Lilite tune	tiktok	https://www.tiktok.com/@lilitetune
NØVEL	youtube	https://www.youtube.com/@NØVELofficial2026
NØVEL	tiktok	https://www.tiktok.com/@novel__info
ug/y	youtube	https://www.youtube.com/@ug_y_official
ug/y	instagram	https://www.instagram.com/ug_y_official/
ug/y	tiktok	https://www.tiktok.com/@ug_y_official
めろぐらびてぃ	tiktok	https://www.tiktok.com/@mrgr._.official
兎アイズ	youtube	https://www.youtube.com/@eyes_official_moon
兎アイズ	tiktok	https://www.tiktok.com/@_eyes_official_
Lumi Cherie	instagram	https://www.instagram.com/lumicherie_group/
Lumi Cherie	tiktok	https://www.tiktok.com/@lumi_cherie
アイアイタイガー	youtube	https://www.youtube.com/@aiaitigerTV
月森楓	youtube	https://www.youtube.com/@kae_m00n
月森楓	instagram	https://www.instagram.com/kae_m00n/
月森楓	tiktok	https://www.tiktok.com/@negitama_gyudon
愛原まな	youtube	https://www.youtube.com/@aimn
愛原まな	instagram	https://www.instagram.com/mana_aihara/
愛原まな	tiktok	https://www.tiktok.com/@mana_aihara
Lumi7's	youtube	https://www.youtube.com/@Lumi7s_official
Babyinspire	instagram	https://www.instagram.com/Baby_inspire_staff/
Babyinspire	tiktok	https://www.tiktok.com/@baby_inspire_
Gekk_o	youtube	https://www.youtube.com/channel/UCzwKtb71CfCkUMJC63tgvNA
Gekk_o	tiktok	https://www.tiktok.com/@gekk_o_official
BAGUUU！	youtube	https://www.youtube.com/@公式BAGUUU
REI	instagram	https://www.instagram.com/rei.official.0203/
REI	tiktok	https://www.tiktok.com/@r.e.i.official
三品瑠香	youtube	https://www.youtube.com/@ruka_mishina
三品瑠香	tiktok	https://www.tiktok.com/@ruka_mishina_
小玉梨々華	tiktok	https://www.tiktok.com/@ririkakodama
アップアップガールズ（プロレス）	youtube	https://www.youtube.com/@upupgirlsofficial
FUN×FUN	instagram	https://www.instagram.com/funfun_idol/
Lumi→A	instagram	https://www.instagram.com/lumi_a_insta/
室田瑞希	tiktok	https://www.tiktok.com/@mizukimurota.official
武岡あや乃	instagram	https://www.instagram.com/ayano_takeoka_97/
ROIROM	youtube	https://www.youtube.com/@ROIROM_Official
VIBY	youtube	https://www.youtube.com/@Official_VIBY
VIBY	instagram	https://www.instagram.com/official_viby/
VIBY	tiktok	https://www.tiktok.com/@official_viby
Snow Milk (K大学)	instagram	https://www.instagram.com/snowmilk__kwu/
Snow Milk (K大学)	tiktok	https://www.tiktok.com/@snowmilk_kwu
やっぱりまかろん。 (同志社大学)	instagram	https://www.instagram.com/yappari_makaron/
星空パレット (関西学院大学)	youtube	https://www.youtube.com/channel/UCX_IveT1RwoC2mkXETxPEHw
星空パレット (関西学院大学)	tiktok	https://www.tiktok.com/@hoshipale_uni
夏目坂46(ユニドル)	youtube	https://www.youtube.com/channel/UClCytaCChGNVUKpJjBMQhRw
夏目坂46(ユニドル)	instagram	https://www.instagram.com/_natsume46/
夏目坂46(ユニドル)	tiktok	https://www.tiktok.com/@_natsume46
ミライノカケラ	tiktok	https://www.tiktok.com/@mirainokakera_jp
わがなま	youtube	https://www.youtube.com/channel/UC5g7nK69rd_oTLWR4LhSeCg
曇りのち、	youtube	https://www.youtube.com/channel/UCerO3k7VOaqXcINVcdzKnFQ
曇りのち、	instagram	https://www.instagram.com/kumorinochi_official/
曇りのち、	tiktok	https://www.tiktok.com/@kumorinochi_official
ベイビーウルフ	youtube	https://www.youtube.com/channel/UC_NEJbJ8lgW3yLaeo_YQbYw
ベイビーウルフ	tiktok	https://www.tiktok.com/@babywolf____
BISCODE	youtube	https://www.youtube.com/@biscode_idol
BISCODE	instagram	https://www.instagram.com/biscode_idol/
BISCODE	tiktok	https://www.tiktok.com/@biscode_idol
ENKA GIRLS REVOLUTION	instagram	https://www.instagram.com/enkagirls2/
ENKA GIRLS REVOLUTION	tiktok	https://www.tiktok.com/@enka.girls.revolut
Hug Blue Gau	youtube	https://www.youtube.com/@HugBlueGau
Hug Blue Gau	instagram	https://www.instagram.com/HugBlueGau/
Hug Blue Gau	tiktok	https://www.tiktok.com/@hug.blue.gau
S.B.Q.アイドル部	youtube	https://www.youtube.com/@nagaokatasuku
S.B.Q.アイドル部	tiktok	https://www.tiktok.com/@sbq_idol_
マドロミ・サイドエフェクト	youtube	https://www.youtube.com/@madoromi_sideeffect
マドロミ・サイドエフェクト	instagram	https://www.instagram.com/madoromi_sideeffect/
マドロミ・サイドエフェクト	tiktok	https://www.tiktok.com/@madoromi_sideeffect
文瀬朱	instagram	https://www.instagram.com/bun_0719/
文瀬朱	tiktok	https://www.tiktok.com/@bun_0719
"""

SNAPSHOT_SHA = {
    "data/follower_snapshots/2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "data/follower_snapshots/2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


class SnsDiscoveryMergeBatch2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        cls.doc = json.loads(cls.raw)
        cls.teams = cls.doc["teams"]
        cls.by_name = {t["name"]: t for t in cls.teams}
        cls.applied = [tuple(line.split("\t")) for line in APPLIED_150.strip().split("\n")]

    def test_150_entries_present(self):
        self.assertEqual(len(self.applied), 150)
        kinds = {k: 0 for k in msns.SNS_KINDS}
        for name, kind, url in self.applied:
            kinds[kind] += 1
            team = self.by_name.get(name)
            self.assertIsNotNone(team, name)
            links = team.get("links") or {}
            self.assertEqual(links.get(kind), url, (name, kind))
        self.assertEqual(kinds, {"youtube": 53, "instagram": 33, "tiktok": 64})

    def test_no_duplicate_targets(self):
        keys = [(n, k) for n, k, _ in self.applied]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len({n for n, _, _ in self.applied}), 97)

    def test_coverage_after_merge(self):
        have = {k: 0 for k in msns.SNS_KINDS}
        all3 = any1 = 0
        for t in self.teams:
            links = t.get("links") or {}
            f = [bool((links.get(k) or "").strip()) if isinstance(links.get(k), str) else False for k in msns.SNS_KINDS]
            for k, x in zip(msns.SNS_KINDS, f):
                have[k] += int(x)
            all3 += int(all(f))
            any1 += int(any(f))
        self.assertGreaterEqual(have["youtube"], 1054)
        self.assertGreaterEqual(have["instagram"], 965)
        self.assertGreaterEqual(have["tiktok"], 897)
        self.assertGreaterEqual(all3, 547)
        self.assertGreaterEqual(any1, 1382)
        self.assertGreaterEqual(len(self.teams), 2410)

    def test_applied_teams_never_protected_or_non_idol(self):
        for name, kind, url in self.applied:
            team = self.by_name[name]
            self.assertFalse(msns.is_protected_team(team), name)
            self.assertFalse(msns.is_non_idol_team(team), name)
            self.assertFalse(msns.is_excluded_team_name(name), name)

    def test_protected_and_excluded_untouched(self):
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", self.raw)
        self.assertEqual((self.by_name["天神娘"].get("links") or {}), {"official": "https://spiral-w.jp/tenjinmusume/"})
        self.assertEqual((self.by_name["BABY HEART"].get("links") or {}), {"x": "https://x.com/TOPMODELSCHOOL2"})
        self.assertEqual((self.by_name["EBiDAN NEXT"].get("links") or {}), {"official": "https://ebidan.com/", "x": "https://x.com/ebi_dan"})
        self.assertEqual((self.by_name["ハロプロ研修生"].get("links") or {}), {"x": "https://x.com/kenshusei_uf"})

    def test_one_team_per_line_format_preserved(self):
        lines = self.raw.split("\n")
        self.assertEqual(len(lines), len(self.teams) + 7)
        self.assertEqual(lines[0], "{")
        self.assertEqual(lines[-3], "  ]")
        self.assertEqual(lines[-2], "}")
        self.assertEqual(lines[-1], "")

    def test_snapshots_unchanged(self):
        for rel, sha in SNAPSHOT_SHA.items():
            got = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
            self.assertEqual(got, sha, rel)

    def test_applied_urls_valid(self):
        for name, kind, url in self.applied:
            self.assertTrue(msns.is_valid_url(kind, url), (name, kind, url))

    def test_targets_export_in_sync_with_profiles(self):
        raw = (ROOT / "data" / "idol_team_profiles.json").read_bytes()
        files, summary = ex.generate(raw)
        sha = hashlib.sha256(raw).hexdigest()
        self.assertEqual(summary["profilesSha256"], sha)
        for fname, text in files.items():
            committed = (ROOT / "data" / "targets" / fname).read_text(encoding="utf-8")
            self.assertEqual(committed, text, fname)
        self.assertGreaterEqual(summary["canonicalTeams"], 2384)
        self.assertGreaterEqual(summary["links"]["youtube"]["have"], 1044)
        self.assertGreaterEqual(summary["links"]["instagram"]["have"], 955)
        self.assertGreaterEqual(summary["links"]["tiktok"]["have"], 895)

    def test_merge_guards_synthetic(self):
        doc = {"version": 1, "note": "n", "teams": [
            {"name": "A", "target_type": "idol", "links": {"youtube": "https://www.youtube.com/@keep"}},
            {"name": "B", "target_type": "idol", "links": {}},
            {"name": "C", "target_type": "idol", "links": {}, "privacyNotice": {"ja": "x"}},
            {"name": "D", "target_type": "idol", "links": {}, "hidePhotosAndMemberX": True},
            {"name": "E", "target_type": "idol", "links": {}, "excludeFromRanking": True},
            {"name": "9時間1500円", "target_type": "idol", "links": {}},
            {"name": "F", "target_type": "artist", "links": {}},
            {"name": "G", "target_type": "idol", "category": "character", "links": {}},
        ]}
        entries = [
            {"team_index": 0, "team": "A", "kind": "youtube", "url": "https://www.youtube.com/@new", "confidence": "verified", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "tiktok", "url": "https://www.tiktok.com/@b", "confidence": "high", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "instagram", "url": "https://www.instagram.com/b/", "confidence": "medium", "review_recommended": True},
            {"team_index": 2, "team": "C", "kind": "youtube", "url": "https://www.youtube.com/@c", "confidence": "verified", "review_recommended": False},
            {"team_index": 3, "team": "D", "kind": "youtube", "url": "https://www.youtube.com/@d", "confidence": "verified", "review_recommended": False},
            {"team_index": 4, "team": "E", "kind": "youtube", "url": "https://www.youtube.com/@e", "confidence": "verified", "review_recommended": False},
            {"team_index": 5, "team": "9時間1500円", "kind": "youtube", "url": "https://www.youtube.com/@x", "confidence": "verified", "review_recommended": False},
            {"team_index": 6, "team": "F", "kind": "youtube", "url": "https://www.youtube.com/@f", "confidence": "verified", "review_recommended": False},
            {"team_index": 7, "team": "G", "kind": "youtube", "url": "https://www.youtube.com/@g", "confidence": "verified", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "youtube", "url": "https://example.com/not-youtube", "confidence": "high", "review_recommended": False},
            {"team_index": 1, "team": "WRONG", "kind": "youtube", "url": "https://www.youtube.com/@b2", "confidence": "high", "review_recommended": False},
            {"team_index": 99, "team": "X", "kind": "youtube", "url": "https://www.youtube.com/@x", "confidence": "high", "review_recommended": False},
        ]
        stats, applied = msns.merge(doc, entries)
        teams = doc["teams"]
        self.assertEqual(teams[0]["links"]["youtube"], "https://www.youtube.com/@keep")  # 덮어쓰기 금지
        self.assertEqual(teams[1]["links"], {"tiktok": "https://www.tiktok.com/@b"})
        for i in (2, 3, 4, 5, 6, 7):
            self.assertEqual(teams[i]["links"], {})
        self.assertEqual(stats["applied"], 1)
        self.assertEqual(stats["skipped"]["occupied"], 1)
        self.assertEqual(stats["skipped"]["review_recommended"], 1)
        self.assertEqual(stats["skipped"]["protected"], 3)
        self.assertEqual(stats["skipped"]["non_idol"], 2)
        self.assertEqual(stats["skipped"]["excluded_team"], 1)
        self.assertEqual(stats["skipped"]["invalid_url"], 1)
        self.assertEqual(stats["skipped"]["name_mismatch"], 1)
        self.assertEqual(stats["skipped"]["bad_index"], 1)
        self.assertEqual(len(applied), 1)


if __name__ == "__main__":
    unittest.main()
