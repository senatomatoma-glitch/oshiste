"""오시스테 SNS 링크 무료 발굴 결과 반영(2026-12-30) 회귀 테스트.

정본: discovered_sns_links_2026-12-30.json 의 `discovered` 245건 중 안전 238건
      (verified 132 · high 55 · medium 51)을 data/idol_team_profiles.json 빈칸에만 반영 (129팀).
- review_recommended 7건(전부 Instagram 후보)은 미반영.
- 기존 links.youtube / instagram / tiktok 값은 절대 덮어쓰지 않는다.
- 초등학생 보호 팀(privacyNotice · hidePhotosAndMemberX) · excludeFromRanking 팀 · 9時間1500円 무변경.
- 커버리지: youtube 913→1,000 · instagram 860→928 · tiktok 750→833
  · 3종 모두 436→498 · 하나 이상 1,238→1,330.
- 과거 스냅샷(data/follower_snapshots/2026-12-28.json · 2026-12-30.json) 무변경.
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

APPLIED_238 = """\
EVNNE	tiktok	https://www.tiktok.com/@evnne_official
TXT	tiktok	https://www.tiktok.com/@txt.bighitent
&TEAM	tiktok	https://www.tiktok.com/@andteam_official
XG	tiktok	https://www.tiktok.com/@xg.official
izna	tiktok	https://www.tiktok.com/@izna_offcl
사쿠라자카46 (櫻坂46)	youtube	https://www.youtube.com/@sakurazaka46SMEJ
사쿠라자카46 (櫻坂46)	instagram	https://www.instagram.com/sakurazaka46jp/
사쿠라자카46 (櫻坂46)	tiktok	https://www.tiktok.com/@sakurazaka46.officialtk
EVERYTHING IS WONDER	youtube	https://www.youtube.com/user/spiritwalkerjapan
CleeeaN	youtube	https://www.youtube.com/@clears134
CleeeaN	instagram	https://www.instagram.com/ngy_clears/
マイフェアガ→ル	youtube	https://www.youtube.com/@mfg211_official
新章 大阪☆春夏秋冬	tiktok	https://www.tiktok.com/@osaka_syukasyun
HiMEMENT	instagram	https://www.instagram.com/himementofficial/
HiMEMENT	tiktok	https://www.tiktok.com/@himement_official
MAD JAMIE	youtube	https://www.youtube.com/channel/UClkN1nBu8_0op9-kNeyMVyg
MAD JAMIE	instagram	https://www.instagram.com/akubi_madjamie/
PLAVE	tiktok	https://www.tiktok.com/@plave_official
RESCENE	tiktok	https://www.tiktok.com/@rescene_official
더보이즈 (THE BOYZ)	tiktok	https://www.tiktok.com/@theboyz_officl
마마무	tiktok	https://www.tiktok.com/@official_mamamoo
베이비몬스터	tiktok	https://www.tiktok.com/@babymonster_yg_tiktok
정한 × 조슈아 (SEVENTEEN)	tiktok	https://www.tiktok.com/@seventeen17_official
XP!A	youtube	https://www.youtube.com/@XPIA_official
おやすみホログラム	youtube	https://www.youtube.com/channel/UCveSveFTZhXzYV6UFl3eh4g
LOVE PANIC!	youtube	https://www.youtube.com/@LOVEPANIC0506
シュピネス	youtube	https://www.youtube.com/channel/UCJQDBsGjj6v16XKgWHOjDeA
ヤギヌマメイ	youtube	https://www.youtube.com/channel/UC0U3iVHvh6mN18TfnbGh8mA
ヤギヌマメイ	instagram	https://www.instagram.com/ygnm_730/
ヤギヌマメイ	tiktok	https://www.tiktok.com/@ygnm_730
GrrrDoll	youtube	https://www.youtube.com/@grrrdoll_official
絵恋ちゃん	youtube	https://www.youtube.com/@絵恋ちゃんねる
遥か、彼方	instagram	https://www.instagram.com/harukana_michan/
遥か、彼方	tiktok	https://www.tiktok.com/@harukana_official
diabell	instagram	https://www.instagram.com/diabell_info/
diabell	tiktok	https://www.tiktok.com/@diabell_info
太陽と踊れ月夜に唄え	youtube	https://www.youtube.com/channel/UC_fvQXSuCvliRg7oaEMdXmw
LUNARISE	youtube	https://www.youtube.com/channel/UCqlvC_H1Bdw1M4dPMVYtAbQ
LUNARISE	instagram	https://www.instagram.com/lunarise_info/
Mill Project	youtube	https://www.youtube.com/channel/UC-RZPAdwtxHvPMmatMOoNAw
Re:♡【りらいく】	youtube	https://www.youtube.com/@ReLIKE_Tube
おねがい!!フルハウス研究生	youtube	https://www.youtube.com/@onefull_official
おねがい!!フルハウス研究生	instagram	https://www.instagram.com/onefull_official/
±♡（プラマイハート）	instagram	https://www.instagram.com/MeMeQ_info/
±♡（プラマイハート）	tiktok	https://www.tiktok.com/@hikari_yami_idol
TJP	youtube	https://www.youtube.com/c/TJPROJECT
Disconnect Cendrillon	youtube	https://www.youtube.com/channel/UCzuO3deMsf-5jQoAl5_-JWg
なんちゃらアイドル	youtube	https://www.youtube.com/@nagaokatasuku
Floomie's	instagram	https://www.instagram.com/floomies_official/
Floomie's	tiktok	https://www.tiktok.com/@floomies.official
Melo＊Traum	youtube	https://www.youtube.com/@melotraum_official
Melo＊Traum	tiktok	https://www.tiktok.com/@melotraum_info
Aurora	youtube	https://www.youtube.com/@Aurora_OFC1124
Aurora	instagram	https://www.instagram.com/aurora_ofc____/
Aurora	tiktok	https://www.tiktok.com/@aurora_ofc__
Cotton Candy	youtube	https://www.youtube.com/@cottoncandy
Cotton Candy	instagram	https://www.instagram.com/cottoncandy_kwu/
Cotton Candy	tiktok	https://www.tiktok.com/@cottoncandy_kwu
TYRIZ.	instagram	https://www.instagram.com/tyriz_official/
Zavage	youtube	https://www.youtube.com/@zavage-p9p
Zavage	instagram	https://www.instagram.com/___zavage___/
Bybe物語	youtube	https://www.youtube.com/channel/UCjY4rhSdBfTA74D6U6grH1Q
Bybe物語	instagram	https://www.instagram.com/bybe_romance/
Bybe物語	tiktok	https://www.tiktok.com/@bybe_romance
IVYJCT	youtube	https://www.youtube.com/@ivyjctofficial4680
IVYJCT	instagram	https://www.instagram.com/ivyjct_official/
IVYJCT	tiktok	https://www.tiktok.com/@ivyjct_official
原宿YANKEEZ	youtube	https://www.youtube.com/@H_YANKEEZ
ON FLEEK	youtube	https://www.youtube.com/@ONFLEEK_youtube
ON FLEEK	instagram	https://www.instagram.com/onfleek_staff/
ON FLEEK	tiktok	https://www.tiktok.com/@onfleek_info
kolme	youtube	https://www.youtube.com/c/kolmeCH
kolme	instagram	https://www.instagram.com/kolme_offcial/
kolme	tiktok	https://www.tiktok.com/@kolme.official
ジグソウ	youtube	https://www.youtube.com/channel/UCQDvOy1MTCKhO5FeoNRhmIw
ジグソウ	instagram	https://www.instagram.com/jigsaw_offi/
ジグソウ	tiktok	https://www.tiktok.com/@jigsaw.0404
ミスイ	youtube	https://www.youtube.com/@misui-official
SixTONES	tiktok	https://www.tiktok.com/@sixtones_sme
BE:FIRST	youtube	https://www.youtube.com/@BEFIRSTOfficial
BE:FIRST	tiktok	https://www.tiktok.com/@befirst_official
King & Prince	youtube	https://www.youtube.com/@kp_official_523
King & Prince	tiktok	https://www.tiktok.com/@kingandprince_um
MIRIAH	instagram	https://www.instagram.com/miriah_official_/
MIRIAH	tiktok	https://www.tiktok.com/@miriah_official_
TiiL	instagram	https://www.instagram.com/tiil_official/
TiiL	tiktok	https://www.tiktok.com/@tiil_official
ももいろクローバーZ	youtube	https://www.youtube.com/user/MCZofficial
ももいろクローバーZ	instagram	https://www.instagram.com/mcz517_official/
ももいろクローバーZ	tiktok	https://www.tiktok.com/@mcz517_official
永井絵梨沙(Rhyz Beat)	youtube	https://www.youtube.com/channel/UCjzELUo9T-j-09rZl5RIz0g
永井絵梨沙(Rhyz Beat)	instagram	https://www.instagram.com/nagai.erisa/
永井絵梨沙(Rhyz Beat)	tiktok	https://www.tiktok.com/@erisa.nagai
ASH FRAST	youtube	https://www.youtube.com/channel/UCZHM54-895Jw4sYQtgwNZ5A
BAD IVY	youtube	https://www.youtube.com/@bad_ivy
Kaho	youtube	https://www.youtube.com/user/kahoSMEJ
MANACLE	youtube	https://www.youtube.com/@MANACLEOFFICIAL
MANACLE	instagram	https://www.instagram.com/manacleofficial0913/
MANACLE	tiktok	https://www.tiktok.com/@manacleofficial
Mikoto	youtube	https://www.youtube.com/@Mikoto-wc2hm
Mikoto	tiktok	https://www.tiktok.com/@mikoto_idol
NUAGE MIE	instagram	https://www.instagram.com/nuagemie_official/
RICEMOSH!?	tiktok	https://www.tiktok.com/@gohanism1
Whimey	youtube	https://www.youtube.com/@whimey_staff
Whimey	tiktok	https://www.tiktok.com/@whimey_staff
dream pochette	youtube	https://www.youtube.com/@dreampochette
dream pochette	instagram	https://www.instagram.com/kyokodelafr/
あかぎ団	instagram	https://www.instagram.com/akagidan_gunma/
あかぎ団	tiktok	https://www.tiktok.com/@akagidan_gunma
るみのん°	instagram	https://www.instagram.com/lumino_info/
るみのん°	tiktok	https://www.tiktok.com/@lumino_official
ジョナゴールド	youtube	https://www.youtube.com/channel/UCG3lkDTY5K_SpvkzR_C0F3Q
七海しあち。	instagram	https://www.instagram.com/shiatinanami/
新穂貴城	instagram	https://www.instagram.com/niibo_kishiro/
新穂貴城	tiktok	https://www.tiktok.com/@__kiichan0415__
月丘つかさ	youtube	https://www.youtube.com/channel/UC7q0XW0HlDScDz4-ShaN-pw
月丘つかさ	instagram	https://www.instagram.com/tsu_ka_sa_0801/
木之宮有香	youtube	https://www.youtube.com/@official-yuka426
木之宮有香	instagram	https://www.instagram.com/yuka426_/
木之宮有香	tiktok	https://www.tiktok.com/@yukachan426
江口いちご	instagram	https://www.instagram.com/ichigo_eguchi/
江口いちご	tiktok	https://www.tiktok.com/@eguchiichigo
藍河あおい	tiktok	https://www.tiktok.com/@aotamu_
透明シンフォニア	youtube	https://www.youtube.com/@toumeisymphonia
雷都少女	youtube	https://www.youtube.com/channel/UCwfQ61ZlMsIgz1xQLBh2dlQ
アンジュルム(ex.スマイレージ)	youtube	https://www.youtube.com/@angerme
アンジュルム(ex.スマイレージ)	tiktok	https://www.tiktok.com/@angerme_uf
モーニング娘。'27	youtube	https://www.youtube.com/@morningmusume
モーニング娘。'27	tiktok	https://www.tiktok.com/@morningmusume_uf
Re:CØRE	instagram	https://www.instagram.com/recore_staff/
Re:CØRE	tiktok	https://www.tiktok.com/@recore_staff
20SI.	tiktok	https://www.tiktok.com/@20si.official6
WAAARZ	youtube	https://www.youtube.com/@waaarz4080
WAAARZ	instagram	https://www.instagram.com/waaarz_official/
WAAARZ	tiktok	https://www.tiktok.com/@waaarz_official
なにわらいん	instagram	https://www.instagram.com/naniwaline_jp/
なにわらいん	tiktok	https://www.tiktok.com/@naniwaline_jp
リリシック学園研修生	youtube	https://www.youtube.com/channel/UCJHSxAm3RUMAgBkg76QzpaA
リリシック学園研修生	instagram	https://www.instagram.com/lilysicgakuen/
リリシック学園研修生	tiktok	https://www.tiktok.com/@lilysicgakuen
香野子	instagram	https://www.instagram.com/kanoko_amatou/
香野子	tiktok	https://www.tiktok.com/@kanoko_amato_u
Kis-My-Ft2	youtube	https://www.youtube.com/channel/UCwVX4BFoELC1lfOFMzbJlOg
Kis-My-Ft2	tiktok	https://www.tiktok.com/@kismyft2_mentrecording
STARGLOW	youtube	https://www.youtube.com/@starglow_bmsg
STARGLOW	instagram	https://www.instagram.com/starglow_bmsg/
STARGLOW	tiktok	https://www.tiktok.com/@starglow_bmsg
木村海斗	youtube	https://www.youtube.com/@URAHARA-BROTHERZ
幽獄パレード	instagram	https://www.instagram.com/yugoku_official/
幽獄パレード	tiktok	https://www.tiktok.com/@yugoku_official
19Si.	youtube	https://www.youtube.com/@19si._official
19Si.	instagram	https://www.instagram.com/19si._official/
19Si.	tiktok	https://www.tiktok.com/@19si.official
Mashiro Yukiya	youtube	https://www.youtube.com/@yukiya_0101
安城夢那	youtube	https://www.youtube.com/channel/UCd3eUzEbg_tNrVzbg5F9cRw
安城夢那	instagram	https://www.instagram.com/anjouyuna_0101/
安城夢那	tiktok	https://www.tiktok.com/@superyuna.0724
月とソーダ	youtube	https://www.youtube.com/@月とソーダ公式チャンネル
SIR	tiktok	https://www.tiktok.com/@sir_7777777
Aぇ! group	youtube	https://www.youtube.com/@Aegroup_official
Aぇ! group	instagram	https://www.instagram.com/aegroup_official_0515/
Aぇ! group	tiktok	https://www.tiktok.com/@aegroup_official
Hey! Say! JUMP	youtube	https://www.youtube.com/channel/UCFzXU6-djdXlDvXI3-2Appw
Hey! Say! JUMP	instagram	https://www.instagram.com/heysayjump_official/
Hey! Say! JUMP	tiktok	https://www.tiktok.com/@heysayjump_storm
ILLIT	youtube	https://www.youtube.com/@ILLIT_official
ILLIT	instagram	https://www.instagram.com/ILLIT_official/
ILLIT	tiktok	https://www.tiktok.com/@illit_official
Lienel	youtube	https://www.youtube.com/@LienelOfficial
Lienel	instagram	https://www.instagram.com/lienel_official/
Lienel	tiktok	https://www.tiktok.com/@lienel_official
DIALOGUE＋	youtube	https://www.youtube.com/channel/UCHds7LkFqXgM7s2usAyzi7g
DIALOGUE＋	instagram	https://www.instagram.com/dialogue_staff/
DIALOGUE＋	tiktok	https://www.tiktok.com/@dialogue_official
BINI	youtube	https://www.youtube.com/channel/UCtOcDBKgyr-f50SgbMErFkQ
BINI	instagram	https://www.instagram.com/bini_ph/
BINI	tiktok	https://www.tiktok.com/@bini_ph
M!LK	youtube	https://www.youtube.com/channel/UCHqQCpqvSOcHQr6Oqa4_5wg
M!LK	instagram	https://www.instagram.com/milk_official_2014/
M!LK	tiktok	https://www.tiktok.com/@milk_official
DXTEEN	youtube	https://www.youtube.com/@DXTEEN
DXTEEN	instagram	https://www.instagram.com/dxteen_official/
DXTEEN	tiktok	https://www.tiktok.com/@official_dxteen
ONE LOVE ONE HEART	instagram	https://www.instagram.com/oneloveoneheart_official/
ONE LOVE ONE HEART	tiktok	https://www.tiktok.com/@oneloveoneheart_official
Flood Lyrics	instagram	https://www.instagram.com/floodlyrics/
micute	instagram	https://www.instagram.com/micute_official/
micute	tiktok	https://www.tiktok.com/@micute_official
天女神樂	youtube	https://www.youtube.com/@amanekagura
天女神樂	instagram	https://www.instagram.com/amanekaguram/
天女神樂	tiktok	https://www.tiktok.com/@amanekagura_tiktok
滄茫RESONICA	youtube	https://www.youtube.com/@SB.RESONICA
滄茫RESONICA	instagram	https://www.instagram.com/sb.resonica/
滄茫RESONICA	tiktok	https://www.tiktok.com/@sb.resonica
夏焼雅	youtube	https://www.youtube.com/channel/UCbeZ7dS_yPSwswkalup9p0g
夏焼雅	instagram	https://www.instagram.com/miyaaa0825/
夏焼雅	tiktok	https://www.tiktok.com/@miyamiya0825
市川美織	youtube	https://www.youtube.com/channel/UCYnB7Y3zFSCBeQp-95C0Gxg
星名美怜	instagram	https://www.instagram.com/hoshina_mirei_official/
星名美怜	tiktok	https://www.tiktok.com/@hoshina_mirei_official
高柳明音	youtube	https://www.youtube.com/@AkaneTakayanagi.churi_official
高柳明音	instagram	https://www.instagram.com/akane_o8o/
高柳明音	tiktok	https://www.tiktok.com/@akanetakayanagi_official
悪女時代	youtube	https://www.youtube.com/channel/UCU4ovQ962a8RQvbxd5i9Cew
Zinnia	youtube	https://www.youtube.com/@Zinnia218official
Zinnia	instagram	https://www.instagram.com/_zinniaofficial/
Zinnia	tiktok	https://www.tiktok.com/@_zinniaofficial
X3NA	youtube	https://www.youtube.com/@x3naofficial
X3NA	instagram	https://www.instagram.com/x3na_official/
X3NA	tiktok	https://www.tiktok.com/@x3na_official
ハレの日チャイム	instagram	https://www.instagram.com/harecham_/
R.I.P.研究所	youtube	https://www.youtube.com/@rip_labo
esola	youtube	https://www.youtube.com/@esola_ch
esola	instagram	https://www.instagram.com/e.n.o__i/
esola	tiktok	https://www.tiktok.com/@eno_i
you/17	youtube	https://www.youtube.com/@you17tokyo
you/17	tiktok	https://www.tiktok.com/@you17_tokyo
カンロヂ//COOL	youtube	https://www.youtube.com/channel/UC1qGvR_5B_p9fbhMTteAhrA
寿々木はるか	youtube	https://www.youtube.com/channel/UClGVg_5lKJwD-25AH2GX_NQ
Sugar Lily	youtube	https://www.youtube.com/@atelierpalette_official
Sugar Lily	tiktok	https://www.tiktok.com/@atelierpalette.tk
Aether Note	youtube	https://www.youtube.com/@atelierpalette_official
Aether Note	tiktok	https://www.tiktok.com/@atelierpalette.tk
Daisy Noir	youtube	https://www.youtube.com/@atelierpalette_official
Daisy Noir	tiktok	https://www.tiktok.com/@atelierpalette.tk
CØDE:LOVER	instagram	https://www.instagram.com/codelover_info/
CØDE:LOVER	tiktok	https://www.tiktok.com/@cdelover_info
WinkU	youtube	https://www.youtube.com/channel/UCecgsvUJsnBLlfR1nGba9EQ
WinkU	instagram	https://www.instagram.com/winku_pinks/
WinkU	tiktok	https://www.tiktok.com/@winku_pinks
あまたてみこ	youtube	https://www.youtube.com/@tatemingohan
あまたてみこ	instagram	https://www.instagram.com/tatemiyyy/
Bless Orchestra	instagram	https://www.instagram.com/blessorchestra/
相沢瞳	youtube	https://www.youtube.com/@aizawa_hitomi0
相沢瞳	instagram	https://www.instagram.com/aizawa_hitomi0/
相沢瞳	tiktok	https://www.tiktok.com/@myan_mas
姫野リオ	youtube	https://www.youtube.com/@linaria1929
"""

# review_recommended: true 7건 — 전부 Instagram 후보(반영 금지).
REVIEW_7 = (
    ("GrrrDoll", "https://www.instagram.com/harmilia_official_idol/"),
    ("絵恋ちゃん", "https://www.instagram.com/aiueren125/"),
    ("透明な栞", "https://www.instagram.com/idol_base_official/"),
    ("Disconnect Cendrillon", "https://www.instagram.com/zakist_m/"),
    ("ACEes", "https://www.instagram.com/jr_official_/"),
    ("市川美織", "https://www.instagram.com/miori_ichikawa/"),
    ("柏木由紀", "https://www.instagram.com/yukikashiwagi_official/"),
)

SNAPSHOT_SHA = {
    "data/follower_snapshots/2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "data/follower_snapshots/2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


class SnsDiscoveryMergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        cls.doc = json.loads(cls.raw)
        cls.teams = cls.doc["teams"]
        cls.by_name = {t["name"]: t for t in cls.teams}
        cls.applied = [tuple(line.split("\t")) for line in APPLIED_238.strip().split("\n")]

    def test_238_entries_present(self):
        # 2027-01-03 P2: MeMeQ → ±♡（プラマイハート） 병합으로 MeMeQ youtube 1행 빠짐 238→237 (정본에 같은 YouTube 링크 남음)
        self.assertEqual(len(self.applied), 237)
        kinds = {k: 0 for k in msns.SNS_KINDS}
        for name, kind, url in self.applied:
            kinds[kind] += 1
            team = self.by_name.get(name)
            self.assertIsNotNone(team, name)
            links = team.get("links") or {}
            self.assertEqual(links.get(kind), url, (name, kind))
        self.assertEqual(kinds, {"youtube": 86, "instagram": 68, "tiktok": 83})

    def test_no_duplicate_targets(self):
        keys = [(n, k) for n, k, _ in self.applied]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len({n for n, _, _ in self.applied}), 128)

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
        self.assertGreaterEqual(have["youtube"], 1000)
        self.assertGreaterEqual(have["instagram"], 928)
        self.assertGreaterEqual(have["tiktok"], 833)
        self.assertGreaterEqual(all3, 498)
        self.assertGreaterEqual(any1, 1330)
        self.assertGreaterEqual(len(self.teams), 2339)

    # 2027-01-01 new_sns_scan.json confirmed 검수·병합에서 공식 출처로 재확인되어 반영된 2건.
    REVIEW_7_LATER_VERIFIED = {
        "絵恋ちゃん": "https://www.instagram.com/aiueren125/",
        "Disconnect Cendrillon": "https://www.instagram.com/zakist_m/",
    }

    def test_review_recommended_7_not_reflected(self):
        for name, url in REVIEW_7:
            team = self.by_name.get(name)
            self.assertIsNotNone(team, name)
            links = team.get("links") or {}
            if self.REVIEW_7_LATER_VERIFIED.get(name) == url:
                # 2027-01-01 new_sns_scan 검증 병합으로 공식 확인 후 반영됨.
                self.assertEqual(links.get("instagram"), url, name)
                continue
            self.assertNotEqual(links.get("instagram"), url, name)
            self.assertNotIn(url, self.raw, name)

    def test_review_teams_other_safe_links_allowed(self):
        # 絵恋ちゃん·柏木由紀 등은 review 후보가 Instagram 뿐이고, 다른 종류(YouTube 등)의
        # 안전 항목은 반영될 수 있다. 단 review 후보 URL 자체는 없어야 한다
        # (2027-01-01 new_sns_scan 검증 병합으로 공식 확인된 2건은 예외).
        for name, url in REVIEW_7:
            if self.REVIEW_7_LATER_VERIFIED.get(name) == url:
                self.assertIn(url, json.dumps(self.by_name[name].get("links") or {}))
                continue
            self.assertNotIn(url, json.dumps(self.by_name[name].get("links") or {}))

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
        # 이번에 반영한 238건은 모두 https + 해당 서비스 호스트의 정규 URL 이다.
        # (기존에 있던 youtu.be·playlist 등 다른 형식의 링크는 이번 검증 대상이 아니다.)
        for name, kind, url in self.applied:
            self.assertTrue(msns.is_valid_url(kind, url), (name, kind, url))

    def test_merge_guards_synthetic(self):
        doc = {"version": 1, "note": "n", "teams": [
            {"name": "A", "links": {"youtube": "https://www.youtube.com/@keep"}},
            {"name": "B", "links": {}},
            {"name": "C", "links": {}, "privacyNotice": {"ja": "x"}},
            {"name": "D", "links": {}, "hidePhotosAndMemberX": True},
            {"name": "E", "links": {}, "excludeFromRanking": True},
            {"name": "9時間1500円", "links": {}},
        ]}
        entries = [
            {"team_index": 0, "team": "A", "kind": "youtube", "url": "https://www.youtube.com/@new", "confidence": "verified", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "tiktok", "url": "https://www.tiktok.com/@b", "confidence": "high", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "instagram", "url": "https://www.instagram.com/b/", "confidence": "medium", "review_recommended": True},
            {"team_index": 2, "team": "C", "kind": "youtube", "url": "https://www.youtube.com/@c", "confidence": "verified", "review_recommended": False},
            {"team_index": 3, "team": "D", "kind": "youtube", "url": "https://www.youtube.com/@d", "confidence": "verified", "review_recommended": False},
            {"team_index": 4, "team": "E", "kind": "youtube", "url": "https://www.youtube.com/@e", "confidence": "verified", "review_recommended": False},
            {"team_index": 5, "team": "9時間1500円", "kind": "youtube", "url": "https://www.youtube.com/@x", "confidence": "verified", "review_recommended": False},
            {"team_index": 1, "team": "B", "kind": "youtube", "url": "https://example.com/not-youtube", "confidence": "high", "review_recommended": False},
            {"team_index": 1, "team": "WRONG", "kind": "youtube", "url": "https://www.youtube.com/@b2", "confidence": "high", "review_recommended": False},
            {"team_index": 99, "team": "X", "kind": "youtube", "url": "https://www.youtube.com/@x", "confidence": "high", "review_recommended": False},
        ]
        stats, applied = msns.merge(doc, entries)
        teams = doc["teams"]
        self.assertEqual(teams[0]["links"]["youtube"], "https://www.youtube.com/@keep")  # 덮어쓰기 금지
        self.assertEqual(teams[1]["links"], {"tiktok": "https://www.tiktok.com/@b"})
        self.assertEqual(teams[2]["links"], {})
        self.assertEqual(teams[3]["links"], {})
        self.assertEqual(teams[4]["links"], {})
        self.assertEqual(teams[5]["links"], {})
        self.assertEqual(stats["applied"], 1)
        self.assertEqual(stats["skipped"]["occupied"], 1)
        self.assertEqual(stats["skipped"]["review_recommended"], 1)
        self.assertEqual(stats["skipped"]["protected"], 3)
        self.assertEqual(stats["skipped"]["excluded_team"], 1)
        self.assertEqual(stats["skipped"]["invalid_url"], 1)
        self.assertEqual(stats["skipped"]["name_mismatch"], 1)
        self.assertEqual(stats["skipped"]["bad_index"], 1)
        self.assertEqual(len(applied), 1)


if __name__ == "__main__":
    unittest.main()
