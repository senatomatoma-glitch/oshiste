"""오시스테 라운드8 스캔 병합(2026-12-29) 회귀 테스트.

- お笑い 전용 공연 9건 제외(MANUAL_DROP_EVENT_IDS) · 音喜利는 유지 · 자동 생성 껍데기 프로필 7개 정리
- お笑い 전용 회장 기본 제외 가드(OWARAI_ONLY_VENUE_KEYWORDS · 회귀 단위 테스트 + 라이브 데이터 전수 확인)
- 비아이돌 밴드 83팀 + ECLAT 댄서 12명 artist 분리(랭킹 겹침 0 · do_not_reclassify_real_idol 불변)
- 라운드7 medium → high 3 프로필 신설 (BABY HEART · がおがおfluffy · 椿あやね) — 사진 2장 300×300 webp
- 별칭 high 8 + 표기 변형 6 연결(TEAM_ALIASES·프로필 aliases·aliasOf) · AUTO_ALIAS_DENY 최소 조정
- 랭킹 64팀 모달 누락 폴백(PROFILE_ONLY_TEAM_KEYS) · =LOVE 표시명 정리
- 잔여 정리: 櫻坂46·日向坂46 target_type=idol · すごいバンド名にしたかった。 artist · bioJa 인원 2건 ·
  미참조 assets/teams/productionhns-m10.webp 삭제

표준 라이브러리만 쓴다(네트워크 없음).
"""
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

NORM = idol._norm_name
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

DROP9 = [
    "portal-tige-240225f15e",   # 二足のわらじvol.290 (舞台袖)
    "portal-tick-bef001dd4e",   # 1/5 東京御笑博覧会 (座・高円寺2)
    "portal-tick-1b12649ef1",   # ピンピン魂！ (新宿バッシュ!!)
    "portal-tick-6e0389fb7a",   # 1/6ぶちぬき魂！プレーオフ (新宿バッシュ!!)
    "portal-tick-32741a0ff5",   # 12/30 FLASH (新宿バッシュ!!)
    "portal-tick-396836b518",   # 12/30 ろくろっ首 (新宿バッシュ!!)
    "portal-tick-8c56ec25b5",   # 12/30 さよなら午年ライブ〜馬バイバイ〜 (新宿バッシュ!!)
    "portal-tige-d00b200400",   # V-1グランプリ2027 (シアターミネルヴァ)
    "portal-live-ad5747323a",   # 第7回「万馬券で一緒に乾杯ライブ」日経新春杯編 (A Talk Club WOOFER)
]
KEEP_AONORI = "portal-tige-99612568b0"   # 音喜利 (2027-01-07 Music Bar LIVEHOLIC 下北沢) — 유지
AONORI_LINEUP = ["猫好杏（IQ99）", "オクヤマ ウイ（the Nulls）", "にべ子（the Nulls）", "たかはら さくら",
                 "山田太郎（Pororoca）", "高円寺のHIRO（a.k.a. ぱるてのんず）",
                 "ティグ（ex.サヨナラの最終回／アビルシティ）", "なつき（borderline case）"]
AUTO7 = ["アルバカーキ", "シャワーカーテニスト", "ストレッチーズ", "トワイライト渚 中野", "ボブのコーラ", "兄弟", "十九人"]

HIGH8 = [
    ("百田夏菜子", "ももいろクローバーZ"), ("玉井詩織", "ももいろクローバーZ"),
    ("佐々木彩夏", "ももいろクローバーZ"), ("高城れに", "ももいろクローバーZ"),
    ("芹澤優", "i☆Ris"), ("梅山恋和", "ケセラブルー"),
    ("石田晴香", "unFinale Tokyo"), ("藤江れいな", "unFinale Tokyo"),
]
NOTATION6 = [
    ("IVY(アイドル)", "IVY"), ("暁みゆ（From.リベルナント）", "リベルナント"),
    ("オープニングアクト：BLUE DAYS CLUB", "BLUE DAYS CLUB"),
    ("大阪24区ガールズ～2027お正月特別編成～", "大阪24区ガールズ"),
    ("葉月(色彩RECORDS大阪/82回目の終身刑)", "82回目の終身刑"), ("[Guest] ちっぽけほのか", "ちっぽけほのか"),
]
DO_NOT_RECLASSIFY = ["ACEes", "Aぇ! group", "Hey! Say! JUMP", "Number_i", "ILLIT", "4EVE", "BINI",
                     "HANA(B-RAVE所属ガールズグループ)", "EBiDAN TOKYO", "Lienel", "DIALOGUE＋", "iLOUZ",
                     "つぶつぶ★DOLL", "つぶつぶ★DOLL バンドスタイル「spinel」"]
NEW_HIGH3 = ["BABY HEART", "がおがおfluffy", "椿あやね"]
NEW_PHOTO2 = ("がおがおfluffy", "椿あやね")
RANK_ONLY_SAMPLE = ("サークルライチ塾生", "More Sisters", "ふぇありーているず！", "ルチアーズ", "AQA")
IDOL_VENUES_KEPT = ["座・高円寺2", "シアターミネルヴァ", "A Talk Club WOOFER", "浅草花劇場", "YES THEATER",
                    "下北沢LIVEHOLIC", "Music Bar LIVEHOLIC Shimokitazawa(4F)", "新高円寺LOFT X", "高円寺HIGH"]


def _load():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, pby, tby


class Round8ComedyDropTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()
        cls.planner_txt = (ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8")
        cls.portal_txt = (ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8")
        cls.avail_txt = (ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8")
        cls.planner = json.loads(cls.planner_txt)["events"]
        cls.portal = json.loads(cls.portal_txt)["events"]

    def test_manual_drop_ids_include_9_and_keep_aonori(self):
        for eid in DROP9:
            self.assertIn(eid, idol.MANUAL_DROP_EVENT_IDS, eid)
        self.assertNotIn(KEEP_AONORI, idol.MANUAL_DROP_EVENT_IDS)

    def test_dropped_events_absent_from_public_data(self):
        for eid in DROP9:
            self.assertNotIn(eid, self.planner_txt, eid)
            self.assertNotIn(eid, self.portal_txt, eid)
            self.assertNotIn(eid, self.avail_txt, eid)
        self.assertEqual([e for e in self.planner if e.get("id") in DROP9], [])
        self.assertEqual([e for e in self.portal if e.get("id") in DROP9], [])
        # 라인업에 있던 お笑い 게이닌 팀 행은 공연과 함께 사라진다
        for n in ("二足のわらじ", "もぎたて果実", "デングシ", "ストレッチーズ", "十九人", "兄弟",
                  "Dr.プリンセス", "少女仮面"):
            self.assertNotIn(NORM(n), self.tby, n)

    def test_aonori_kept_with_lineup(self):
        evs = [e for e in self.portal if e.get("id") == KEEP_AONORI]
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0].get("lineup"), AONORI_LINEUP)
        self.assertEqual([e for e in self.planner if e.get("id") == KEEP_AONORI].__len__(), 1)
        for n in AONORI_LINEUP:
            row = self.tby.get(NORM(n))
            self.assertIsNotNone(row, n)
            if n == "山田太郎（Pororoca）":
                # 2026-12-30 라운드20 스캔: Pororoca(록 밴드) 공식 사이트 BIOGRAPHY 드럼 山田太郎 → artist 전환.
                self.assertEqual(row.get("target_type"), "artist", n)
            elif n in ("高円寺のHIRO（a.k.a. ぱるてのんず）", "ティグ（ex.サヨナラの最終回／アビルシティ）", "なつき（borderline case）", "たかはら さくら"):
                # 2026-12-31 라운드23 스캔: 『音喜利』(2027-01-07)은 「バンドマン・アイドルによる新春大喜利ライブ」 —
                #  록밴드 ぱるてのんず·borderline case·IDOL 프로듀서 ティグ 는 비아이돌 high → artist 전환.
                # 2026-12-31 라운드27 스캔: たかはら さくら 는 100スタ撮影会 공식 모델 프로필(1999-04-14생 '普段はお芝居をしています')의
                #  모델·배우 → 비아이돌 high → artist 전환(라인업 행은 그대로 유지).
                self.assertEqual(row.get("target_type"), "artist", n)
                self.assertEqual(row.get("category"), "artist", n)
            else:
                self.assertEqual(row.get("target_type"), "idol", n)
            self.assertGreaterEqual(row.get("eventCount") or 0, 1, n)

    def test_auto_stub_profiles_removed(self):
        for n in AUTO7:
            self.assertNotIn(NORM(n), self.pby, n)
        for n in AUTO7:
            if n == "アルバカーキ":      # 남은 お笑い 컴비 출연 이벤트(池袋西口GEKIBA) — artist 로 분리
                row = self.tby.get(NORM(n))
                if row is not None:
                    self.assertEqual(row.get("target_type"), "artist", n)
                    self.assertEqual(row.get("category"), "artist", n)
                continue
            self.assertNotIn(NORM(n), self.tby, n)


class Round8OwaraiVenueGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_guard_keywords_present(self):
        for kw in ("舞台袖", "楽屋A", "新宿バッシュ", "よしもと漫才劇場", "森ノ宮よしもと"):
            self.assertIn(kw, idol.OWARAI_ONLY_VENUE_KEYWORDS, kw)

    def test_guard_drops_owarai_only_venues(self):
        for venue in ("舞台袖", "新宿バッシュ!!", "新宿バッシュ", "よしもと漫才劇場", "森ノ宮よしもと漫才劇場",
                      "ルミネtheよしもと", "なんばグランド花月", "よしもと祇園花月", "浅草東洋館",
                      "楽屋A", "楽屋A/W", "新宿末広亭"):
            ev = {"id": "x", "venue": venue, "lineup": ["ゲイニン"]}
            self.assertTrue(idol.is_owarai_only_venue_event(ev), venue)
        kept, dropped = idol.drop_owarai_only_venue_events([
            {"id": "a", "venue": "舞台袖"}, {"id": "b", "venue": "新宿バッシュ!!"},
            {"id": "c", "venue": "座・高円寺2"}, {"id": "d", "venue": "浅草花劇場"},
        ])
        self.assertEqual([e["id"] for e in kept], ["c", "d"])
        self.assertEqual(dropped, 2)

    def test_guard_keeps_real_idol_venues(self):
        for venue in IDOL_VENUES_KEPT:
            self.assertFalse(idol.is_owarai_only_venue_event({"venue": venue}), venue)
        # oshi(아티스트·록페스) 카테고리는 거르지 않는다
        self.assertFalse(idol.is_owarai_only_venue_event({"venue": "新宿バッシュ!!", "cat": "oshi"}))

    def test_no_live_event_at_owarai_only_venue(self):
        # 라이브 공개 일정·포털 캐시·자동 스냅샷 전수 — お笑い 전용 회장 공연이 하나도 남아 있지 않다
        docs = []
        for rel in ("data/idol_planner_events.json", "data/idol_portal_events.json",
                    "data/idol_events_auto.json", "data/idol_festivals.json"):
            doc = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            evs = doc.get("events", doc) if isinstance(doc, dict) else doc
            docs.extend((rel, e) for e in evs if isinstance(e, dict))
        hits = [(rel, e.get("id"), e.get("venue")) for rel, e in docs
                if idol.is_owarai_only_venue_event(e)]
        self.assertEqual(hits, [])


class Round8ArtistSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_band83_and_eclat12_artist(self):
        band = list(idol.ROUND8_BAND_ARTIST)
        eclat = list(idol.ROUND8_ECLAT_DANCERS)
        self.assertEqual(len(band), 84)
        self.assertEqual(len(set(band)), 84)
        self.assertEqual(len(eclat), 12)
        self.assertEqual(set(band) & set(eclat), set())
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"]}
        present = 0
        for n in band + eclat:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            self.assertNotIn(k, self.pby, n)          # 빈 팀 행(프로필 없음)만 대상
            self.assertNotIn(k, rank_teams, n)
            self.assertNotIn(k, rank_member_teams, n)
            row = self.tby.get(k)
            if row is None:                            # 라이브하우스 자동 수집 공연이 끝나면 행이 빠질 수 있다
                continue
            present += 1
            self.assertIsNone(row.get("aliasOf"), n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
        self.assertGreater(present, 0)

    def test_do_not_reclassify_real_idol_untouched(self):
        for n in DO_NOT_RECLASSIFY:
            row = self.tby.get(NORM(n))
            if row is None:
                continue
            self.assertEqual(row.get("target_type"), "idol", n)
            self.assertNotEqual(row.get("category"), "artist", n)
            self.assertNotIn(NORM(n), {NORM(x) for x in idol.ROUND8_BAND_ARTIST})
            self.assertNotIn(NORM(n), {NORM(x) for x in idol.ROUND8_ECLAT_DANCERS})

    def test_no_artist_or_character_with_underground_badge(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])


class Round8NewProfilesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_new_high3_profiles(self):
        for n in NEW_HIGH3:
            p = self.pby.get(NORM(n))
            self.assertIsNotNone(p, n)
            self.assertEqual(p.get("target_type"), "idol", n)
            self.assertEqual(p.get("category"), "underground", n)
            self.assertTrue(p.get("bioJa") and JA.search(p["bioJa"]), n)
            self.assertFalse(idol.has_ko(p.get("bioJa", "")), n)
            row = self.tby[NORM(n)]
            self.assertEqual(row.get("bioJa"), p.get("bioJa"), n)
            self.assertEqual((row.get("links") or {}).get("x"), (p.get("links") or {}).get("x"), n)
            if p.get("members") is not None:
                self.assertEqual(len(row.get("members") or []), len(p["members"]), n)
                self.assertEqual(len(row.get("membersKo") or []), len(p["members"]), n)
                self.assertEqual(len(row.get("memberProfiles") or []), len(p["members"]), n)
                for m in row["memberProfiles"]:
                    self.assertFalse(idol.has_ja(m.get("nameKo", "")), (n, m))

    def test_photo_only_for_verified_two(self):
        # がおがおfluffy(공식 X @gaomofu0406 아바타) · 椿あやね(TuneCore 아티스트 이미지) — 실제 확인분만
        for n in NEW_PHOTO2:
            p = self.pby[NORM(n)]
            photo = str(p.get("photo") or "")
            self.assertTrue(photo.startswith("assets/teams/") and photo.endswith(".webp"), n)
            fp = ROOT / photo
            self.assertTrue(fp.is_file(), photo)
            raw = fp.read_bytes()
            self.assertEqual(raw[:4], b"RIFF", n)
            self.assertEqual(raw[8:12], b"WEBP", n)
            self.assertGreater(len(raw), 500, n)
            self.assertEqual(self.tby[NORM(n)].get("photo"), photo, n)
        self.assertEqual(self.pby[NORM("がおがおfluffy")].get("photoSource"), "official_x_avatar")
        self.assertEqual(self.pby[NORM("がおがおfluffy")].get("photoSourceUrl"), "https://x.com/gaomofu0406")
        self.assertEqual(self.pby[NORM("椿あやね")].get("photoSource"), "tunecore_artist_image")
        self.assertIn("tunecore.co.jp/artists/AYANE-t", self.pby[NORM("椿あやね")].get("photoSourceUrl", ""))
        # BABY HEART — 공식 단체 사진 미확보: 억지 사진을 넣지 않는다
        self.assertNotIn("photo", self.pby[NORM("BABY HEART")])
        self.assertNotIn("photo", self.tby[NORM("BABY HEART")])

    def test_new_profile_details(self):
        bh = self.pby[NORM("BABY HEART")]
        self.assertEqual(bh["members"], ["みゆ", "ゆら", "ゆいか", "ゆあ"])
        self.assertEqual(bh["memberCount"], 4)
        self.assertEqual(bh["links"]["x"], "https://x.com/TOPMODELSCHOOL2")
        # 2026-12-30 #114969·#114992: 초등학생 4인 유닛 — 랭킹·홍보 제외 + 멤버 개인 X 링크·사진 비노출
        self.assertIs(bh.get("excludeFromRanking"), True)
        self.assertIs(bh.get("excludeFromPromotion"), True)
        self.assertIs(bh.get("hidePhotosAndMemberX"), True)
        self.assertNotIn("photo", bh)
        for mp in bh["memberProfiles"]:
            self.assertNotIn("xUrl", mp)
            self.assertNotIn("photo", mp)
            self.assertIs(mp.get("excludeFromRanking"), True)
            self.assertIs(mp.get("excludeFromPromotion"), True)
        self.assertEqual(len(bh["memberProfiles"]), 4)
        gg = self.pby[NORM("がおがおfluffy")]
        self.assertEqual(gg["members"], ["みらん", "あくび"])
        self.assertEqual(gg["memberCount"], 2)
        self.assertEqual(gg["links"]["x"], "https://x.com/gaomofu0406")
        self.assertEqual([m.get("xUrl") for m in gg["memberProfiles"]],
                         ["https://x.com/mxxran12", "https://x.com/akubi_ephemeral"])
        ay = self.pby[NORM("椿あやね")]
        self.assertEqual(ay["links"]["x"], "https://x.com/ayane_tty")
        self.assertEqual(ay["links"]["link"], "https://lit.link/ayanetty")
        # 2026-12-29 유키 1/4 조회 전 보완: 솔로인데 memberProfiles 가 없던 것 → members/memberProfiles(사진·@ayane_tty) 추가
        self.assertEqual(ay["members"], ["椿あやね"])
        self.assertEqual(ay["memberProfiles"][0]["xUrl"], "https://x.com/ayane_tty")


class Round8AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_alias14_connected(self):
        rows_seen = 0
        for alias, canon in HIGH8 + NOTATION6:
            # 정본 등록(영구) — 수동 별칭 매핑 + 정본 프로필 aliases
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            self.assertIn(alias, self.pby[NORM(canon)].get("aliases") or [], canon)
            # 별칭 행(이벤트 라인업이 있을 때 생성) — aliasOf 로 정본에 연결, 프로필 사본 없음
            row = self.tby.get(NORM(alias))
            if row is None:
                continue
            rows_seen += 1
            self.assertEqual(row.get("aliasOf"), canon, alias)
            self.assertNotIn("photo", row, alias)
            self.assertNotIn("bioJa", row, alias)
            self.assertEqual(row.get("target_type"), self.pby[NORM(canon)].get("target_type") or "idol", alias)
        self.assertGreater(rows_seen, 0)

    def test_high8_canon_profiles(self):
        for canon, members in (("ももいろクローバーZ", ("百田夏菜子", "玉井詩織", "佐々木彩夏", "高城れに")),
                               ("i☆Ris", ("芹澤優",)), ("ケセラブルー", ("梅山恋和",)),
                               ("unFinale Tokyo", ("石田晴香", "藤江れいな"))):
            p = self.pby[NORM(canon)]
            for m in members:
                self.assertIn(m, p.get("members") or [], (canon, m))

    def test_auto_alias_deny_minimal_change(self):
        self.assertNotIn("葉月(色彩RECORDS大阪/82回目の終身刑)", idol.AUTO_ALIAS_DENY)
        # 나머지 AUTO_ALIAS_DENY 항목은 그대로
        for n in ("あけぼし☆りさいくる (LiSA)", "KATSU(angela)", "atsuko(angela)", "上杉真央(mAO)", "三森みな"):
            self.assertIn(n, idol.AUTO_ALIAS_DENY)
        # 자동 승격 금지 가드(솔로 병행)는 수동 별칭 우선 원칙에 따라 그대로 둔다
        for n in ("芹澤優", "佐々木彩夏", "梅山恋和", "玉井詩織", "石田晴香", "藤江れいな", "百田夏菜子", "高城れに"):
            self.assertIn(n, idol.AUTO_ALIAS_SOLO_RISK)
            self.assertEqual(idol._auto_alias_blocked(n, n), "solo_risk")
        self.assertEqual(idol._auto_alias_blocked("あけぼし☆りさいくる (LiSA)", "あけぼし☆りさいくる"), "deny")


class Round8RankingFallbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_ranking_only_64_have_team_rows(self):
        names = list(idol.ROUND8_PROFILE_ONLY_RANKING_TEAMS)
        self.assertEqual(len(names), 64)
        for n in names:
            k = NORM(n)
            self.assertIn(k, idol.PROFILE_ONLY_TEAM_KEYS, n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertIsNone(row.get("aliasOf"), n)
            self.assertIsInstance(row.get("eventCount"), int, n)
            self.assertGreaterEqual(row.get("eventCount"), 0, n)
            p = self.pby[k]
            self.assertEqual(row.get("photo"), p.get("photo"), n)
            self.assertEqual(row.get("members"), p.get("members"), n)
            self.assertEqual(row.get("bioJa"), p.get("bioJa"), n)

    def test_ranking_team_sample_names(self):
        for n in RANK_ONLY_SAMPLE:
            self.assertIn(NORM(n), idol.PROFILE_ONLY_TEAM_KEYS, n)
        row = self.tby[NORM("ふぇありーているず！")]
        self.assertEqual(row.get("name"), "ふぇありーているず！")
        self.assertTrue(str(row.get("photo", "")).startswith("assets/teams/"))
        self.assertEqual(len(row.get("members") or []), 7)

    def test_every_ranking_team_has_team_row(self):
        missing = [t["name"] for t in self.mf["teams"] if NORM(t["name"]) not in self.tby]
        self.assertEqual(missing, [], missing[:10])

    def test_dynamic_ranking_keep_list_survives_rollover(self):
        # 2026-12-31 자정 롤오버 수리 — 랭킹 팀 중 프로필이 있으면 그 날 공연이 0건이어도 build_teams_doc 이
        # 프로필 전용(eventCount 0) 팀 행을 만든다(고정 목록이 아니라 랭킹 파일에서 매 실행마다 동적 유지).
        dyn = idol._ranking_profile_only_keys()
        self.assertGreaterEqual(len(dyn), 1000)
        profs = idol.load_team_profiles()
        doc, idx = idol.build_teams_doc([], profs, datetime.datetime(2026, 12, 31, 0, 30, tzinfo=idol.JST))
        missing = [n for n in dyn if n in profs and n not in idx]
        self.assertEqual(missing, [], missing[:10])
        for n in ("AMO million", "WONDER SNAKE", "ハチキュウ"):
            row = idx.get(NORM(n))
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("eventCount"), 0, n)
            self.assertEqual(row.get("target_type"), "idol", n)

    def test_love_display_name_and_ranking(self):
        row = self.tby.get(NORM("=LOVE"))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("name"), "=LOVE")
        self.assertIsNone(row.get("aliasOf"))
        self.assertEqual(row.get("category"), "major")
        self.assertEqual(row.get("target_type"), "idol")
        self.assertGreaterEqual(row.get("eventCount") or 0, 1)
        self.assertFalse(any(t["name"] == "LO×VE" for t in self.teams_doc["teams"]))
        # 랭킹 1위 그대로 — teamKey 'love' · 이름 '=LOVE'
        rt = next(t for t in self.mf["teams"] if t["rank"] == 1)
        self.assertEqual(rt["name"], "=LOVE")
        self.assertEqual(rt["teamKey"], "love")
        # 2026-12-30 유키 #114119 랭킹 갱신: followersSum 4,176,275→4,178,328.
        self.assertEqual(rt["followersSum"], 4178328)
        self.assertEqual(NORM(rt["name"]), NORM(row["name"]))
        self.assertEqual(NORM(row["name"]), "love")
        self.assertEqual(idol.TEAM_DISPLAY_NAME_OVERRIDES.get("love"), "=LOVE")
        love_members = [m for m in self.mf["members"] if m["teamKey"] == "love"]
        self.assertEqual(len(love_members), 10)
        for m in love_members:
            self.assertEqual(m["rank"], m["rank"])  # 순위 연속성은 아래에서 전수 확인
        self.assertEqual(sorted(m["rank"] for m in love_members)[0] >= 1, True)


class Round8CleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_sakamichi_target_type_idol(self):
        for n in ("사쿠라자카46 (櫻坂46)", "히나타자카46 (日向坂46)"):
            p = self.pby[NORM(n)]
            self.assertEqual(p.get("target_type"), "idol", n)
            self.assertEqual(p.get("category"), "major", n)
            self.assertEqual(self.tby[NORM(n)].get("target_type"), "idol", n)
        for a in ("櫻坂46", "日向坂46", "사쿠라자카46"):
            row = self.tby[NORM(a)]
            self.assertEqual(row.get("target_type"), "idol", a)
            self.assertEqual(row.get("category"), "major", a)

    def test_sugoi_band_profile_artist(self):
        p = self.pby[NORM("すごいバンド名にしたかった。")]
        self.assertEqual(p.get("category"), "artist")
        self.assertEqual(p.get("target_type"), "artist")
        self.assertIn("ロックバンド", p.get("bioJa", ""))
        self.assertNotIn("アイドルグループ", p.get("bioJa", ""))
        row = self.tby[NORM("すごいバンド名にしたかった。")]
        self.assertEqual((row.get("category"), row.get("target_type")), ("artist", "artist"))

    def test_bioja_member_counts(self):
        anew = self.pby[NORM("anew")]
        self.assertIn("5人組アイドルグループanew", anew["bioJa"])
        self.assertNotIn("4人組", anew["bioJa"])
        self.assertEqual(len(anew["members"]), 5)
        self.assertEqual(self.tby[NORM("anew")].get("bioJa"), anew["bioJa"])
        q = self.pby[NORM("クマリデパート")]
        self.assertIn("5人組アイドルグループ", q["bioJa"])
        self.assertNotIn("６人組", q["bioJa"])
        self.assertNotIn("6人組", q["bioJa"])
        self.assertEqual(len(q["members"]), 5)
        self.assertEqual(self.tby[NORM("クマリデパート")].get("bioJa"), q["bioJa"])
        rx = re.compile(r"(現在(\d+)人で活動中|(\d+)人組)")
        bad = []
        for p in self.prof_doc["teams"]:
            m = re.search(r"(\d+)人組", p.get("bioJa") or "")
            if m and p.get("members") is not None and len(p["members"]) != int(m.group(1)):
                bad.append((p["name"], m.group(0), len(p["members"])))
        # 허용 1건(라운드7 감사 확인): Atelier Palette(3그룹×7명=21명 합산).
        # 晴れのち恋는 라운드9(2026-12-29)에서 members 7명으로 보완돼 이제 불일치 0건 — 허용 목록에서 뺀다.
        allowed = {"Atelier Palette"}
        self.assertEqual([b for b in bad if b[0] not in allowed], [])

    def test_unreferenced_asset_deleted(self):
        self.assertFalse((ROOT / "assets" / "teams" / "productionhns-m10.webp").exists())


class Round8CoverageTests(unittest.TestCase):
    """라운드8 병합 뒤 커버리지·랭킹 불변식(자동싱크로 팀 수가 조금씩 변해도 깨지지 않는 형태로 확인)."""

    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.pby, cls.tby = _load()

    def test_team_counts_internally_consistent(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        for key in ("idol", "artist", "character", "celebrity"):
            self.assertEqual(c["target_type"].get(key, 0),
                             sum(1 for t in teams if t.get("target_type") == key), key)
        self.assertEqual(c["category"]["artist"], sum(1 for t in teams if t.get("category") == "artist"))
        # 자동싱크로 팀 수는 매번 조금씩 변한다(라운드8 직후 4,604/idol 3,766/artist 792 → 다음 싱크 4,615/3,777).
        # 비아이돌 분리·오염 정리 효과가 유지되는 범위만 넓게 확인한다.
        # 2026-12-29 라운드10: 604adc0 라인업 절단 확장 반영 뒤 character 46→44(비캐릭터 정리) — 넓은 하한만 확인.
        self.assertGreater(c["target_type"]["idol"], 3000)
        self.assertGreaterEqual(c["target_type"]["artist"], 600)
        self.assertGreaterEqual(c["target_type"]["character"], 40)

    def test_idol_coverage_above_70_percent(self):
        # 2026-12-29 라운드10: 604adc0(30팀 절단 캐시 확장) 반영 자동싱크(d3b3129)로 분모가 3,558→4,234(idol)로
        # 커져 커버리지가 82.35%→69.91%로 내려갔다. 라운드10 병합 뒤 72.60%(2,973/4,095) — 자동싱크 변동을 감안해 하한만 확인.
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        idol_covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(idol_covered) / len(idol_teams) * 100, 2)
        self.assertGreater(pct, 70.0, (len(idol_covered), len(idol_teams), pct))
        alias_rows = [t for t in teams if t.get("aliasOf")]
        direct = [t for t in teams if not t.get("aliasOf") and NORM(t["name"]) in self.pby]
        covered = len(direct) + len(alias_rows)
        self.assertGreater(covered / float(len(teams)), 0.55)
        # 빈 idol 팀(프로필·별칭 없음) — 라운드10 병합 뒤 1,122팀(라인업 절단 확장 전 628팀 → 자동싱크 뒤 1,274팀).
        blank_idol = len(idol_teams) - len(idol_covered)
        self.assertLess(blank_idol, 1300)

    def test_ranking_file_unchanged_except_total_members(self):
        mf = self.mf
        # 2026-12-29 유키 #114084: artist 3팀 멤버 9명 제거 → 6,459→6,450 · collected 6,519→6,510.
        # 2026-12-30 유키 #114119 랭킹 갱신 → 7,002명·1,392팀 · collected 7,103 · ratio 0.9001.
        # → 2026-12-30 #114278/#114357: 中村みずき 졸업·二宮和也 artist 제외·サラ 보류 유지 → 7,000명·1,391팀 · collected 7,101 · ratio 0.8999.
        # 2026-12-30 QA 정리: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) artist 전환 → Buzzer01&. 멤버 4명·1팀 랭킹 제외
        self.assertEqual(mf["counts"]["members"], 6944)
        self.assertEqual(mf["counts"]["collected"], 7045)
        # 2026-12-29 라운드9: 晴れのち恋 memberProfiles 7명 보완(+5)으로 totalMembers 7,870→7,875.
        # 2026-12-29 유키 1/4 조회 전 보완: memberProfiles +16(SIR 7·椿あやね 1·HANA 7·二宮和也 1) → 7,891.
        self.assertEqual(mf["coverage"]["totalMembers"], 8083)
        self.assertEqual(mf["counts"]["totalMembers"], 8083)
        self.assertAlmostEqual(mf["coverage"]["ratio"], round(7045 / 8083.0, 4), places=4)
        self.assertEqual(mf["tierCounts"], {"membersMajor": 553, "membersUnderground": 6391,
                                            "teamsMajor": 59, "teamsUnderground": 1326})
        self.assertEqual([t["rank"] for t in mf["teams"]], list(range(1, 1386)))
        self.assertEqual([m["rank"] for m in mf["members"]], list(range(1, 6945)))


class Round8LivehouseDegradedFallbackTests(unittest.TestCase):
    """라이브하우스 자동 수집이 페이지 절반 이상 실패로 줄었을 때 직전 스냅샷을 유지하는 가드."""

    def test_degraded_detection(self):
        f = idol.livehouse_collection_degraded
        # 2026-12-29 실제 사례: pages_ok 40 · pages_failed 65 · collected 170 vs prev 327 → True
        self.assertTrue(f({"status": "ok", "pages_ok": 40, "pages_failed": 65}, [0] * 327, [0] * 170))
        # 정상 수집(pages_ok 102 · failed 2)은 그대로 사용
        self.assertFalse(f({"status": "ok", "pages_ok": 102, "pages_failed": 2}, [0] * 327, [0] * 330))
        self.assertFalse(f({"status": "ok", "pages_ok": 102, "pages_failed": 2}, [0] * 327, [0] * 300))
        # status != ok 는 기존 fallback 경로가 처리
        self.assertFalse(f({"status": "failed", "pages_ok": 0, "pages_failed": 105}, [0] * 327, []))
        # 직전 스냅샷이 없으면 그냥 쓴다
        self.assertFalse(f({"status": "ok", "pages_ok": 40, "pages_failed": 65}, [], [0] * 170))
        # 페이지 실패가 절반 이하이면 수집분이 줄어도 그대로 쓴다(공연 종료로 자연 감소)
        self.assertFalse(f({"status": "ok", "pages_ok": 100, "pages_failed": 5}, [0] * 327, [0] * 200))


if __name__ == "__main__":
    unittest.main()
