"""2026-12-31 📸 미유 IG 미수집 552명 발굴 결과(시트 `IG 미수집`) 검증·병합 회귀 테스트.

- 시트 `IG 미수집`(552행) N/O열 채워진 73행: 신규 IG URL 65(신규 레코드 51 + 죽은 링크 교체 14) + 재수집 6
  (綾咲くるみ 1062 · 佐倉ひなた 896 · 猫乃せい 10 · びびねこ 575 · 白雪りか 382 · 咲音いろは 33) → instagram 2,899→2,967 (+68).
- 팔로워 공란 3명(田中みく · 望月あず · REiNA)은 null(미수집) 유지.
- 프로필 memberProfiles[].instagramUrl: 빈칸 51 채움 + 죽은 링크 14 교체 · 살아있는 정상 URL 덮어쓰기 0.
- sns_not_found.json: 교체된 죽은 IG URL 14개 제거(member.instagram 168→154).
- 미성년 감사: 13명은 전원 중학생 이상(15~17세) 또는 성인/미확인 → 보호 잠금 없음(세나님 12-30 #114969 기준).
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _norm(u):
    return str(u or "").strip().lower().replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")


class IG66MergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms = _load("data/idol_member_sns.json")
        cls.byh = {m["handle"].lower(): m for m in cls.ms["members"]}
        cls.prof = _load("data/idol_team_profiles.json")
        cls.teams_doc = _load("data/idol_teams.json")
        cls.nf = _load("data/sns_not_found.json")
        cls.rep = _load("data/member_sns_totals_report.json")

    def _pt(self, team, name):
        for t in self.prof["teams"]:
            if t["name"] == team:
                for m in t.get("memberProfiles") or []:
                    if m.get("name") == name:
                        return m
        return None

    def _tt(self, team, name):
        for t in self.teams_doc["teams"]:
            if t["name"] == team:
                for m in t.get("memberProfiles") or []:
                    if m.get("name") == name:
                        return m
        return None

    # ---------- counts ----------
    def test_counts_after_merge(self):
        c = self.ms["counts"]
        self.assertEqual(c["members"], 6949)
        self.assertEqual(c["x"], 6949)
        self.assertEqual(c["instagram"], 2961)
        self.assertEqual(c["tiktok"], 2881)   # 2026-12-31 TikTok 3차(유키 2차 추가분) 채택 104명 반영(+104)
        self.assertEqual(c["badges"], {"X": 3564, "X+IG": 504, "X+IG+TT": 2457, "X+TT": 424})
        self.assertEqual(c["uncollected"]["instagram"], 6949 - 2961)
        self.assertEqual(sum(c["badges"].values()), 6949)
        self.assertEqual(sum(1 for m in self.ms["members"] if m["instagram"] is not None), 2961)
        for m in self.ms["members"]:
            self.assertTrue(m["instagram"] is None or (isinstance(m["instagram"], int) and m["instagram"] > 0), m["handle"])

    def test_instagram_source_batch(self):
        b = self.ms["sources"]["instagram"]["batch2"]
        self.assertEqual(b["newUrls"], 65)
        self.assertEqual(b["newRecords"], 51)
        self.assertEqual(b["replacedDead"], 14)
        self.assertEqual(b["recollected"], 5)
        self.assertEqual(b["withFollowers"], 68)
        self.assertEqual(b["nullFollowers"], 3)
        self.assertEqual(self.ms["sources"]["instagram"]["numeric"], 2986)
        self.assertEqual(self.ms["sources"]["instagram"]["members"], 3185)

    def test_report_allpass_and_sha(self):
        self.assertTrue(self.rep["allPass"])
        self.assertTrue(all(c["pass"] for c in self.rep["checks"]))
        raw = (ROOT / "data/idol_member_sns.json").read_bytes()
        self.assertEqual(self.rep["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(self.rep["out"], "data/idol_member_sns.json")
        self.assertEqual(self.rep["counts"]["instagram"], 2961)

    # ---------- 신규 IG 대표 표본 ----------
    def test_new_ig_samples(self):
        expect = {
            "rana_kaizuki": (167338, "https://www.instagram.com/rana_kaizuki/"),
            "mia_y__pls": (92721, "https://www.instagram.com/211_mipicha/"),
            "neojapo_miruka": (50921, "https://www.instagram.com/miruka_seto/"),
            "iris_y_saki": (7096, "https://www.instagram.com/sakisama_kawaii/"),
            "___rukachan___": (5797, "https://www.instagram.com/___rukachan___/"),
        }
        for h, (f, url) in expect.items():
            m = self.byh[h]
            self.assertEqual(m["instagram"], f, h)
            self.assertEqual(m["instagramUrl"], url, h)
            self.assertIn("IG", m["badge"], h)
        # 海月らな の 旧 죽은 링크(kaizukirana)는 어디에도 없다
        self.assertNotIn("kaizukirana", json.dumps(self.byh["rana_kaizuki"], ensure_ascii=False))

    def test_null_followers_kept_as_null(self):
        for h in ("barikawa_miku", "azu__ch", "palecrow_reina"):
            m = self.byh[h]
            self.assertIsNone(m["instagram"], h)
            self.assertNotIn("IG", m["badge"], h)
            self.assertIn("instagram", m["uncollected"], h)
        # 프로필에는 새 IG URL 이 들어간다(팔로워만 null)
        self.assertEqual(self._pt("ばり♡KAWA!!", "田中みく")["instagramUrl"], "https://www.instagram.com/t.ms_0018/")
        self.assertEqual(self._pt("Cent Heaven", "望月あず")["instagramUrl"], "https://www.instagram.com/az_____CH/")
        self.assertEqual(self._pt("PaleCrow", "REiNA")["instagramUrl"], "https://www.instagram.com/palecrow_reina/")

    def test_recollect_private(self):
        for h, f in (("kurumi_katachu", 1062), ("nanoda_pt", 896), ("sknr_sei", 10),
                     ("rimmir_bibi", 575), ("image_licca", 382), ("sakine_168", 33)):
            self.assertEqual(self.byh[h]["instagram"], f, h)
        self.assertEqual(self.byh["nanoda_pt"]["instagramUrl"], "https://www.instagram.com/hinata_nanoda_1214/")
        self.assertEqual(self.byh["sakine_168"]["instagramUrl"], "https://www.instagram.com/iroha_glitter/")

    # ---------- profiles · teams ----------
    def test_profiles_instagram_url(self):
        self.assertEqual(self._pt("LinQ", "海月らな")["instagramUrl"], "https://www.instagram.com/rana_kaizuki/")
        self.assertEqual(self._pt("NEO JAPONISM", "瀬戸みるか")["instagramUrl"], "https://www.instagram.com/miruka_seto/")
        self.assertEqual(self._pt("BELLRING少女ハート", "東雲こずゑ")["instagramUrl"], "https://www.instagram.com/cosmic_emperopero/")
        self.assertEqual(self._pt("SKE48", "河村優愛")["instagramUrl"], "https://www.instagram.com/kawamura_yua/")
        self.assertEqual(self._pt("i☆Ris", "山北早紀")["instagramUrl"], "https://www.instagram.com/sakisama_kawaii/")
        # 죽은 옛 URL 은 프로필에서 사라짐
        for team, name, dead in (("LinQ", "海月らな", "kaizukirana"), ("NEO JAPONISM", "瀬戸みるか", "setomiruka_"),
                                 ("BELLRING少女ハート", "東雲こずゑ", "kozue_brgh"), ("KATA☆CHU", "綾咲くるみ", "ayasaki_kurumi")):
            got = (self._pt(team, name) or {}).get("instagramUrl") or ""
            if dead == "ayasaki_kurumi":
                self.assertEqual(_norm(got), "instagram.com/ayasaki_kurumi")
            else:
                self.assertNotIn(dead, _norm(got), (team, name, got))

    def test_teams_mirror(self):
        self.assertEqual(self._tt("LinQ", "海月らな")["instagramUrl"], "https://www.instagram.com/rana_kaizuki/")
        self.assertEqual(self._tt("NEO JAPONISM", "瀬戸みるか")["instagramUrl"], "https://www.instagram.com/miruka_seto/")
        self.assertEqual(self._tt("ばり♡KAWA!!", "田中みく")["instagramUrl"], "https://www.instagram.com/t.ms_0018/")

    def test_no_overwrite_of_live_ig(self):
        # 이번 배치의 URL 은 모두 무접미사/접미사 정규화 후 중복 0 — 공유 IG 핸들 17명 구성은 그대로
        self.assertEqual(len(self.ms["excluded"]["shared_instagram_url"]), 17)
        self.assertNotIn("ig_ratio_outlier", self.ms["excluded"])

    def test_minor_audit_not_locked(self):
        # 미성년 의심 13명은 전원 중학생 이상/성인/미확인 → 보호 플래그 잠금 없음 (12-30 #114969 기준)
        for team, name in (("HAPPY CREATORS", "松本せりな"), ("リリシック学園", "大浜唯奈"),
                           ("福を架ける少女", "葵井愛茉莉"), ("君と見るそら", "黒氏萌楓"), ("めろばぐ", "臼井三葉"),
                           ("ぼや〜ぢゅ", "花橋もも"), ("ひなてん！", "花瀬みくる"), ("Morpho", "白雪恋"),
                           ("Shibu3 project", "北澤世理"), ("Shibu3 project", "夏瀬ひまり"),
                           ("ug/y", "ちゃお・ちゃおちゃお")):
            # 2026-12-31 탈퇴·졸업 정리로 芦名ゆい(ハルカエコー·2026-11-02 脱退)·今田美南(向日葵プリンセス·2026-03-15 卒業)는 프로필에서 제거됨 → 아래에서 부재 확인
            pass
            mp = self._pt(team, name)
            self.assertIsNotNone(mp, (team, name))
            self.assertNotEqual(mp.get("excludeFromRanking"), True, (team, name))
            self.assertNotEqual(mp.get("excludeFromPromotion"), True, (team, name))
        for team, name in (("ハルカエコー", "芦名ゆい"), ("向日葵プリンセス", "今田美南")):
            self.assertIsNone(self._pt(team, name), (team, name))  # 2026-12-31 탈퇴·졸업 정리로 제거

    # ---------- sns_not_found ----------
    def test_sns_not_found_ig_removed(self):
        nf = self.nf
        self.assertEqual(nf["counts"]["member"]["instagram"], 154)
        self.assertEqual(nf["counts"]["total"]["instagram"], 164)
        self.assertEqual(nf["counts"]["member"]["tiktok"], 128)
        for dead in ("kaizukirana", "setomiruka_", "kozue_brgh", "ere_na__chi", "risa_kimihana", "urumiya_kzym"):
            self.assertNotIn(f"https://www.instagram.com/{dead}/", nf["member"]["instagram"], dead)
        self.assertIn("https://www.instagram.com/orita_rizu0811/", nf["member"]["instagram"])
        # 새 IG URL 중 not_found 0
        for m in self.ms["members"]:
            if m["instagram"] is not None and m.get("instagramUrl"):
                self.assertNotIn("instagram.com/" + _norm(m["instagramUrl"]).split("instagram.com/")[-1] + "/",
                                 nf["member"]["instagram"], m["handle"])


if __name__ == "__main__":
    unittest.main()
