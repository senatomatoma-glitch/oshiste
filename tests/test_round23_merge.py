"""오시스테 라운드23 스캔 병합(2026-12-31) 회귀 테스트.

- 비아이돌 high 11팀 → artist (ROUND23_NON_IDOL_ARTIST: 音喜利 3 · バトルホビー女子部 4 · ももいろ歌合戦 등 4)
- 별칭 high 8건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치) + members 보강
  · イリーガルポップ 5 · キミと青春をもっと 1 · まりなす 2 (bio 4인조→2인조 정정)
- 신규 프로필 high 14팀 — 공식 X 아바타 14장(300×300 VP8 webp · sha256)
- 정크 safeRemove 1건(KRD8 /matatabi) 제거 + 재유입 방지 가드(ROUND23_NON_TEAM_JUNK)
- 아이미 YouTube delta1 — 紫桜倖那 links.youtube(@siou0103 · 구독자 349명) + SNS 합계 report 반영
- 커버리지 기준은 자동 수집으로 매일 달라져 내부 정합성·하한만 고정한다.
표준 라이브러리만 쓴다(네트워크 없음).
"""
import hashlib
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from idol_ja_ko import has_ja, has_ko  # noqa: E402

NORM = idol._norm_name

NONIDOL_HIGH = (
    # 『音喜利』(下北沢 Music Bar LIVEHOLIC 4F 2027-01-07)
    "ティグ（ex.サヨナラの最終回／アビルシティ）", "なつき（borderline case）", "高円寺のHIRO（a.k.a. ぱるてのんず）",
    # 『バトルホビー女子部 Vol.4』(2027-01-30)
    "うさみけP", "せんす", "ゆぼくん(DJ Leeway)", "アオキサトシ",
    # 第10回 ももいろ歌合戦 등
    "MyM", "南野陽子", "inari", "Overflow",
)
ALIASES = (
    ("九條", "イリーガルポップ"), ("塩崎", "イリーガルポップ"), ("ハルト", "イリーガルポップ"),
    ("叶", "イリーガルポップ"), ("いつき", "イリーガルポップ"),
    ("涼凪ゆゆ", "キミと青春をもっと"),
    ("燈舞りん", "まりなす"), ("鈴鳴すばる", "まりなす"),
)
NEWPROF = (
    "鹿目凛（ぺろりん先生）", "ツキマチ アス", "音宮りる", "千愛ももこ", "塚本のべる", "吏科帆純",
    "アイデス", "スーパー・アブソリュート・デス子", "白桜ミキ", "桃崎あやか", "白瀬乃愛(政田桃子)",
    "小日向雨。", "くまま", "羽月みおん",
)
NEWPROF_YOUTUBE = {
    "音宮りる": "https://www.youtube.com/@lillil_0",
    "千愛ももこ": "https://www.youtube.com/@cheermomoCh",
    "塚本のべる": "https://www.youtube.com/channel/UCGsYwogFsaHmYREWUvXAOCA",
    "アイデス": "https://www.youtube.com/channel/UCwrCVLCD5Lm3EKpfiwg9PBA",
    "スーパー・アブソリュート・デス子":
        "https://www.youtube.com/@%E3%82%B9%E3%83%BC%E3%83%91%E3%83%BC%E3%82%A2%E3%83%96%E3%82%BD%E3%83%AA%E3%83%A5%E3%83%BC%E3%83%88%E3%83%87%E3%82%B9%E5%AD%90",
    # 2026-12-31 22:13 아이미 delta2(ok 9팀) — 라운드23 신규 프로필 중 4팀 YouTube 확인
    "鹿目凛（ぺろりん先生）": "https://www.youtube.com/channel/UC7S0hgqh_7uZadf_shmOruQ",
    "ツキマチ アス": "https://www.youtube.com/@tsukimachiasu",
    "桃崎あやか": "https://www.youtube.com/channel/UCA8_dRUq4BZhP8fx3WX3jFg",
    "白瀬乃愛(政田桃子)": "https://www.youtube.com/@NoaShirase",
}
PHOTO_SHA256 = {
    "鹿目凛（ぺろりん先生）": ("assets/teams/ta8406547.webp", "a7f22bc9a91a48d825d666e1da1da2def371e36c09a8ddafc47c16c746fb064a"),
    "ツキマチ アス": ("assets/teams/t0b3c8783.webp", "75197040e41138d2568b66d427d14ebbd5d8c76cd091c60a800505b4ddeba496"),
    "音宮りる": ("assets/teams/t8f7463bf.webp", "368275507a9840ecd810d11ac9b6939d5756b2a0db796381a75aceb8f30c62f5"),
    "千愛ももこ": ("assets/teams/t6ac51447.webp", "a181953011d9a46461d3433b75dcce967ff82a188c88693dd92a5b755be49ddc"),
    "塚本のべる": ("assets/teams/tf38ed213.webp", "259bc634f744f2e851e1c1129401b07145d6aabc77a4d87fbdee3c8344ea833e"),
    "吏科帆純": ("assets/teams/t1dacb273.webp", "ee176d4be35d3acce8a4a92373511a8184868cc7726c70ac34cfa78ba5572dd9"),
    "アイデス": ("assets/teams/td4c32c4e.webp", "aa6b457467c6ef2901857dd335c91487259ba8dd754cb52a022fbb09b688fa64"),
    "スーパー・アブソリュート・デス子": ("assets/teams/t77000756.webp", "f9f68df2a3b6cd4c3ecb4e44153cd9123c73e8e1b0f6ac47f1e6e22993432421"),
    "白桜ミキ": ("assets/teams/tf474b728.webp", "aec21a0901edd4af8bc5935944f463e0139f6d9aab375889bdcf4256c1e7e6a9"),
    "桃崎あやか": ("assets/teams/t9417d91f.webp", "0eafd212f0b9c26ed8c223769682a24a83a3e963013f8aa457876bbacae806ba"),
    "白瀬乃愛(政田桃子)": ("assets/teams/t5743bd09.webp", "94d6780c34dcbc995cb918549cea4f2e8029e83d591d7d3ca5b1961625f11ac9"),
    "小日向雨。": ("assets/teams/t15ab304d.webp", "cdfd319550d16e3a8a774fb2d4cfd6e09c790c41b02b01a48171e634b3ac402c"),
    "くまま": ("assets/teams/t8a0b3da9.webp", "a3cf41d9401ad4e53610d6d88af9497b8c61c2be76733efdab9a30a1eefc1f3c"),
    "羽月みおん": ("assets/teams/tc2767e33.webp", "f934f5d7843296243171b1e1e32d03b7086f90f0bce2aa0229e5649ce673fa6b"),
}
JUNK = ("KRD8 /matatabi",)
SHIOU_YOUTUBE = "https://www.youtube.com/@siou0103"
SNAPSHOT_SHA256 = {
    "2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))
    auto = json.loads((ROOT / "data" / "idol_events_auto.json").read_text(encoding="utf-8"))
    sns = json.loads((ROOT / "data" / "sns_totals_report.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, portal, auto, sns, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "portal", "auto", "sns", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round23NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.sns, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_11(self):
        self.assertEqual(len(NONIDOL_HIGH), 11)
        self.assertEqual(tuple(idol.ROUND23_NON_IDOL_ARTIST), NONIDOL_HIGH)
        for n in NONIDOL_HIGH:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertIsNone(row.get("aliasOf"), n)
            self.assertIsNone(self.pby.get(k), n)
            self.assertNotIn("photo", row, n)

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_for_round23_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL_HIGH + NEWPROF + JUNK}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())
        # 별칭 이름 '叶' 은 다른 팀(あたまのなかは8ビット⁉︎) 멤버 랭킹 레코드와만 정규화 키가 겹친다(동명이인).
        self.assertEqual({NORM(a) for a, _ in ALIASES} & rank_member_names, {NORM("叶"), NORM("涼凪ゆゆ")})


class Round23AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.sns, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def _check_alias(self, alias, canon):
        self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
        row = self.tby.get(NORM(alias))
        self.assertIsNotNone(row, alias)
        self.assertEqual(row.get("aliasOf"), canon, alias)
        self.assertIsNone(row.get("photo"), alias)
        self.assertEqual(row.get("target_type"), "idol", alias)
        cp = self.pby.get(NORM(canon))
        self.assertIsNotNone(cp, canon)
        self.assertIn(alias, cp.get("aliases") or [], alias)
        self.assertEqual((cp.get("aliases") or []).count(alias), 1, alias)
        self.assertIsNone(self.pby.get(NORM(alias)), alias)

    def test_alias_high_8(self):
        self.assertEqual(len(ALIASES), 8)
        for alias, canon in ALIASES:
            if alias == "涼凪ゆゆ":
                # 2026-12-31 아카네 QA Part C — 涼凪ゆゆ 를 유일하게 언급하던 LivePocket '生誕祭カンパ協力' 페이지가
                # 입장권이 아닌 모금 카드(NON_ADMISSION_DROP_IDS·NON_ADMISSION_TITLE_RE)로 빠지면서 별칭 행이 사라졌다.
                # 별칭 매핑(TEAM_ALIASES · 정본 aliases)은 그대로 유지된다.
                self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
                cp = self.pby.get(NORM(canon))
                self.assertIsNotNone(cp, canon)
                self.assertIn(alias, cp.get("aliases") or [], alias)
                self.assertIsNone(self.pby.get(NORM(alias)), alias)
                continue
            self._check_alias(alias, canon)

    def test_illegal_pop_members_augmented(self):
        p = self.pby[NORM("イリーガルポップ")]
        self.assertEqual(p.get("members"), ["九條", "塩崎", "ハルト", "叶", "いつき"])
        self.assertEqual(p.get("membersKo"), ["쿠죠", "시오자키", "하루토", "카네메", "이츠키"])
        self.assertEqual(p.get("memberCount"), 5)
        self.assertFalse(p.get("memberProfiles"))
        self.assertIn("라운드23", p.get("evidence") or "")

    def test_kimi_ao_members_and_member_profiles(self):
        p = self.pby[NORM("キミと青春をもっと")]
        self.assertEqual(len(p.get("members") or []), 6)
        self.assertEqual(len(p.get("membersKo") or []), 6)
        self.assertEqual(len(p.get("memberProfiles") or []), 6)
        self.assertEqual(p.get("memberCount"), 6)
        self.assertEqual(p["members"][-1], "涼凪ゆゆ")
        mp = p["memberProfiles"][-1]
        self.assertEqual(mp.get("name"), "涼凪ゆゆ")
        self.assertEqual(mp.get("xUrl"), "https://x.com/kimiao_yuyu")
        self.assertTrue(mp.get("photo"))
        self.assertTrue((ROOT / mp["photo"]).is_file())
        self.assertEqual(p["members"][:5], ["日向瀬ゆら", "月乃ルナ", "雨宮るか", "朝日奈由莉", "姫翠める"])

    def test_marinasu_members_and_bio_fix(self):
        p = self.pby[NORM("まりなす")]
        self.assertEqual(p.get("members"), ["燈舞りん", "鈴鳴すばる"])
        self.assertEqual(p.get("membersKo"), ["토마린", "스즈나스바루"])
        self.assertEqual(p.get("memberCount"), 2)
        self.assertIn("2인조", p.get("bio") or "")
        self.assertNotIn("4인조", p.get("bio") or "")
        self.assertIn("2人組", p.get("bioJa") or "")
        self.assertNotIn("4人組", p.get("bioJa") or "")
        self.assertIn("二人組", p.get("evidence") or "")

    def test_alias_protection_flags_unchanged(self):
        for canon in ("イリーガルポップ", "キミと青春をもっと", "まりなす"):
            p = self.pby[NORM(canon)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, canon)
            self.assertIsNot(p.get("excludeFromRanking"), True, canon)
            self.assertIsNone(p.get("privacyNotice"), canon)


class Round23NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.sns, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_new_profile_rows(self):
        self.assertEqual(len(NEWPROF), 14)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertIn("라운드23", p.get("evidence") or "", name)
            self.assertIn("보호 확인", p.get("evidence") or "", name)
            links = p.get("links") or {}
            self.assertTrue(links.get("x"), name)
            self.assertTrue(str(links.get("x")).startswith("https://x.com/"), name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            self.assertEqual(p.get("members"), [name], name)
            self.assertEqual(len(p.get("membersKo") or []), 1, name)
            self.assertFalse(has_ja(p["membersKo"][0]), name)
            self.assertEqual(p.get("memberCount"), 1, name)
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), "underground", name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertEqual(row.get("links") or {}, links, name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            self.assertEqual(row.get("members"), [name], name)

    def test_youtube_links_only_verified_five(self):
        for name in NEWPROF:
            links = self.pby[NORM(name)].get("links") or {}
            if name in NEWPROF_YOUTUBE:
                self.assertEqual(links.get("youtube"), NEWPROF_YOUTUBE[name], name)
            elif name == "小日向雨。":
                # 2027-01-01 new_sns_scan 검증 병합: 공식 YouTube(@pm0000) 확인 → youtube 추가.
                self.assertEqual(links.get("youtube"), "https://www.youtube.com/@pm0000", name)
            elif name == "くまま":
                # 2027-01-02 아이미 6칸 분류 실측(48,200) — 공개 HTML 재확인 후 반영.
                self.assertEqual(links.get("youtube"), "https://www.youtube.com/@kumamac2_densetu", name)
            else:
                self.assertNotIn("youtube", links, name)

    def test_photos(self):
        self.assertEqual(len(PHOTO_SHA256), 14)
        for name, (rel, exp_sha) in PHOTO_SHA256.items():
            p = self.pby[NORM(name)]
            self.assertEqual(p.get("photo"), rel, name)
            fp = ROOT / rel
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            raw = fp.read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha, name)
            self.assertEqual(raw[:4], b"RIFF", name)
            self.assertEqual(raw[8:12], b"WEBP", name)
            self.assertEqual(raw[12:16], b"VP8 ", name)
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, name)
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, name)
            self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
            self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://pbs.twimg.com/profile_images/"), name)

    def test_no_minor_protection_flags(self):
        # 성인 확정 3명(鹿目凛·吏科帆純·白瀬乃愛) 외 11명은 연령 미공개 — 초등학생 이하 근거 없음 → 보호 플래그 없음.
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertIsNot(p.get("hidePhotosAndMemberX"), True, name)
            self.assertIsNot(p.get("excludeFromRanking"), True, name)
            self.assertIsNot(p.get("excludeFromPromotion"), True, name)
            self.assertIsNone(p.get("privacyNotice"), name)
            self.assertFalse(p.get("memberProfiles"), name)
        for name in ("鹿目凛（ぺろりん先生）", "吏科帆純", "白瀬乃愛(政田桃子)"):
            ev = self.pby[NORM(name)].get("evidence") or ""
            self.assertIn("성인 확정", ev, name)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), name)
            self.assertFalse(has_ko(p.get("bioJa", "")), name)
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), name)

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2623)
        self.assertNotIn("twitter.com/", text)


class Round23JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.sns, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_removed_and_guarded(self):
        self.assertEqual(idol.ROUND23_NON_TEAM_JUNK, frozenset({"KRD8 /matatabi"}))
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(NORM(n), self.tby, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)
        # KRD8 · matatabi 는 각각 별도 팀으로 남아 있다.
        self.assertEqual(idol._norm_name("KRD8"), NORM("KRD8"))
        self.assertIn(NORM("KRD8"), self.tby)
        self.assertIn(NORM("matatabi"), self.tby)

    def test_no_placeholder_in_lineups(self):
        for src in (self.portal["events"], self.auto["events"]):
            for e in src:
                for x in (e.get("lineup") or []) + (e.get("lineupJa") or []):
                    self.assertFalse(idol.is_placeholder_team_name(x), (e.get("id"), x))
        self.assertNotIn("krd8 /matatabi",
                         json.dumps(self.portal["events"], ensure_ascii=False).lower())


class Round23ShiouYoutubeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.sns, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_shiou_profile_and_team_youtube(self):
        p = self.pby[NORM("紫桜倖那")]
        self.assertEqual((p.get("links") or {}).get("youtube"), SHIOU_YOUTUBE)
        self.assertEqual((p.get("links") or {}).get("x"), "https://x.com/siou0103")
        self.assertIn("delta1", p.get("evidence") or "")
        self.assertIn("UCocSNNcp4NhY3nd6t9MsQLQ", p.get("evidence") or "")
        row = self.tby[NORM("紫桜倖那")]
        self.assertEqual((row.get("links") or {}).get("youtube"), SHIOU_YOUTUBE)

    def test_sns_totals_report_has_delta1(self):
        yt = self.sns["youtube"]
        aimi = yt["aimi"]
        # 2026-12-31 22:13 아이미 delta2(9팀) 병합 뒤 — 마지막 배치는 delta2, delta1 은 앞 배치로 유지
        self.assertEqual(aimi["batches"][-3]["batch"], "aimi_yt_delta1")
        self.assertEqual(aimi["batches"][-3]["rows"], 1)
        self.assertEqual(aimi["batches"][-2]["batch"], "aimi_yt_delta2")
        self.assertEqual(aimi["batches"][-2]["rows"], 9)
        self.assertEqual(aimi["batches"][-1]["batch"], "aimi_yt_20270102")
        self.assertEqual(aimi["batches"][-1]["rows"], 12)
        not_in_ranking = {e["team"] for e in yt["excluded"] if e["reason"] == "not_in_ranking"}
        totals = {t["name"]: t for t in json.loads(
            (ROOT / "data" / "idol_sns_totals.json").read_text(encoding="utf-8"))["teams"]}
        # 2027-01-01 솔로 SNS 복구 — delta1·delta2 의 X 미등록 솔로는 x: null 로 합계에 포함되어
        # not_in_ranking 제외 목록에서 빠진다(YT 실측값 유지). メルギル 만 랭킹 밖으로 남는다.
        for name in ("紫桜倖那", "しゆ。", "はづきちーぬめるてぃーぬ", "ツキマチ アス", "桃崎あやか",
                     "白瀬乃愛(政田桃子)", "石川彩楓", "鹿目凛（ぺろりん先生）", "＋tic color"):
            self.assertIn(name, totals, name)
            self.assertIsNone(totals[name]["x"], name)
            self.assertIsInstance(totals[name]["youtube"], int, name)
            self.assertNotIn(name, not_in_ranking, name)
        self.assertIn("メルギル", not_in_ranking)

    def test_aimi_missing_youtube_csv_dropped_shiou(self):
        lines = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        teams = {ln.split(",", 1)[0] for ln in lines[1:] if ln.strip()}
        self.assertNotIn("紫桜倖那", teams)
        self.assertNotIn("鹿目凛（ぺろりん先生）", teams)  # 2026-12-31 delta2 YouTube 확인 → 수집 큐에서 제거
        self.assertNotIn("くまま", teams)  # 2027-01-02 아이미 실측 12팀 병합으로 수집 큐에서 제거
        for name in NEWPROF_YOUTUBE:
            self.assertNotIn(name, teams, name)


class Round23CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.auto, cls.sns, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round23(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("underground"), sum(1 for t in teams if t.get("category") == "underground"))
        self.assertEqual(c["category"].get("major"), sum(1 for t in teams if t.get("category") == "major"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드23 병합 직후(기준 origin/main 31b67980): 팀 5,039 · idol 3,592 · 커버 3,383 = 94.18% · 빈 idol 209 · 프로필 2,497.
        #  자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정한다.
        self.assertGreaterEqual(len(teams), 4500)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2800)
        self.assertGreaterEqual(round(pct, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 800)
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2623)
        for name in NEWPROF:
            self.assertIn(NORM(name), self.pby, name)
            row = self.tby.get(NORM(name))
            if row is not None:
                self.assertEqual(row.get("target_type"), "idol", name)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_round23_coverage_below_blank_cap(self):
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        blank = len(idol_teams) - len(covered)
        # 라운드23 직후 빈 idol 209 — 롤오버로 늘어도 242(병합 전 기준) 아래는 유지한다.
        # 2026-12-31 11:02 자동싱크로 포털에 새 팀 83팀(빈 idol 65팀 포함)이 들어와 277 — 커버리지 하한(pct>=85%) 가드는 그대로,
        #  상한만 새 라이브 데이터 기준으로 완화한다.
        self.assertLessEqual(blank, 326)  # 2027-01-01 롤오버 싱크로 빈 idol 102→326 (idol 팀 3,541→3,775)

    def test_ranking_untouched(self):
        self.assertEqual(self.mf["counts"]["members"], 7303)  # 2026-12-31 보호 팀·멤버 30명 제외
        self.assertEqual(self.mf["counts"]["teams"], 1555)  # 2026-12-31 보호 5팀 제외
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8110)
        self.assertEqual(self.mf["counts"]["totalMembers"], 8110)
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 559, "membersUnderground": 6744,
                                                 "teamsMajor": 59, "teamsUnderground": 1496})

    def test_protected_items_preserved(self):
        for fn, exp in SNAPSHOT_SHA256.items():
            fp = ROOT / "data" / "follower_snapshots" / fn
            self.assertTrue(fp.is_file(), fn)
            self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest(), exp, fn)
        for nm in ("天神娘", "BABY HEART", "おやまLove it♡", "Alice girl'sＦ4", "Picotte"):
            p = self.pby.get(NORM(nm))
            self.assertIsNotNone(p, nm)
            self.assertIs(p.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(p.get("excludeFromRanking"), True, nm)
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", {t["name"] for t in self.teams_doc["teams"]})
        ap = self.pby[NORM("Atelier Palette")]
        self.assertEqual(len(ap.get("members") or []), 21)


if __name__ == "__main__":
    unittest.main()
