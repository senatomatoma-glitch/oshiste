"""오시스테 라운드11 스캔 병합(2026-12-29) 회귀 테스트.

- 비아이돌 high 249팀 분리(artist 234 · character 15) — 랭킹 겹침 0 · 실제 아이돌/동명 충돌 보호
- 별칭 high 156건(39그룹) + 신규 프로필 의존 별칭 3건 (TEAM_ALIASES + 정본 프로필 aliases)
- 신규 프로필 high 10그룹: Number_i · 4EVE · BINI · MAX · iLOUZ · つぶつぶ★DOLL · M!LK · DXTEEN ·
  ONE LOVE ONE HEART · EBiDAN NEXT (공식 사진/로고 300×300 webp)
- 캡처 3장(#113874): YEAR END FESTIVAL 드롭 · KEMONO FES 요금 · なんちゃらフェス 시간(OPEN 20:00/START 20:30)
  · 모바일 390px 'i 詳細' 배지 한 줄 CSS
- 커버리지 하한(라운드11 병합 뒤 아이돌 81.7% · 빈 idol 704)

표준 라이브러리만 쓴다(네트워크 없음).
"""
import json
import re
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from oshiste_event_patches import EVENT_FIELD_PATCHES  # noqa: E402

NORM = idol._norm_name

# 라운드11 별칭 high 156건 — 스캔 산출물에서 읽는다(같은 값이 TEAM_ALIASES·프로필 aliases 에 있어야 한다).
ALIAS_SCAN = Path("/workspace/oshiste-round11-scan/alias_candidates.json")


def _alias_pairs():
    if ALIAS_SCAN.is_file():
        doc = json.loads(ALIAS_SCAN.read_text(encoding="utf-8"))
        return [(x["name"], x["canon"]) for x in doc["high"]]
    # 스캔 산출물이 없는 환경(CI)에서는 대표 표본만 확인한다.
    return []


ALIAS_SAMPLE = [
    ("上村麗菜", "ロージークロニクル"),
    ("田村保乃", "사쿠라자카46 (櫻坂46)"),
    ("大坪茉乃", "BEYOOOOONDS"),
    ("入江里咲", "Juice=Juice"),
    ("中山夏月姫", "OCHA NORMA"),
    ("千浜もあな", "SCRAMBLE SMILE"),
    ("口石めぐみ", "マリーメトロノーム*"),
    ("八雲りく", "ももいろプロジェクト"),
    ("葵ふう", "アキシブproject"),
]
ALIAS_NEW3 = [
    ("つぶつぶ★DOLL バンドスタイル「spinel」", "つぶつぶ★DOLL"),
    ("Not Found", "EBiDAN NEXT"),
    ("by standard", "EBiDAN NEXT"),
]

# 신규 프로필 10그룹 — 사진·분류·인원·멤버·링크
NEW10 = {
    "Number_i": {
        "photo": "assets/teams/numberi.webp", "category": "major", "gender": "male",
        "members": ["神宮寺勇太", "平野紫耀", "岸優太"],
        "photoSource": "official_x_avatar",
        "links": {"official": "https://tobe-official.jp/artists/number_i", "x": "https://x.com/number_i_offic"},
        "aliases": [],
    },
    "4EVE": {
        "photo": "assets/teams/4eve.webp", "category": "major", "gender": "female",
        "members": ["Mind", "Jorin", "Taaom", "Hannah", "Fai", "Punch", "Aheye"],
        "photoSource": "official_x_avatar",
        "links": {"x": "https://x.com/4eveOfficial", "youtube": "https://www.youtube.com/4evegroup"},
        "aliases": [],
    },
    "BINI": {
        "photo": "assets/teams/bini.webp", "category": "major", "gender": "female",
        "members": ["Aiah", "Colet", "Maloi", "Gwen", "Stacey", "Mikha", "Jhoanna", "Sheena"],
        "photoSource": "official_site",
        "links": {"official": "https://bini.global/", "x": "https://x.com/BINI_ph"},
        "aliases": [],
    },
    "MAX": {
        "photo": "assets/teams/max.webp", "category": "major", "gender": "female",
        "members": ["NANA", "MINA", "REINA", "LINA"],
        "photoSource": "official_x_avatar",
        "links": {"official": "https://avex.jp/max/", "x": "https://x.com/MAX_4_official"},
        "aliases": [],
    },
    "iLOUZ": {
        "photo": "assets/teams/ilouz.webp", "category": "underground", "gender": "female",
        "members": ["KEY", "NANA", "MIYABI"],
        "photoSource": "official_x_avatar",
        "links": {"x": "https://x.com/ilouz_official", "shop": "https://ilouz.base.shop/"},
        "aliases": [],
    },
    "つぶつぶ★DOLL": {
        "photo": "assets/teams/tubudol.webp", "category": "underground", "gender": "female",
        "members": ["藤田悠花", "平野まゆ", "藤井七音", "小野寺しほ", "一ノ瀬綾", "桜田咲花", "藤堂日向",
                    "早川千歳", "南心結歩", "星乃美琴", "舞原鈴歌"],
        "photoSource": "official_site",
        "links": {"official": "https://www.tubudol.net/"},
        "aliases": ["つぶつぶ★DOLL バンドスタイル「spinel」"],
    },
    "M!LK": {
        "photo": "assets/teams/milk.webp", "category": "major", "gender": "male",
        "members": ["佐野勇斗", "塩﨑太智", "曽野舜太", "山中柔太朗", "吉田仁人"],
        "photoSource": "official_site",
        "links": {"official": "https://sd-milk.com/", "x": "https://x.com/milk_info"},
        "aliases": [],
    },
    "DXTEEN": {
        "photo": "assets/teams/dxteen.webp", "category": "major", "gender": "male",
        "members": ["大久保波留", "田中笑太郎", "谷口太一", "寺尾香信", "平本健", "福田歩汰"],
        "photoSource": "official_site",
        "links": {"official": "https://dxteen.com/", "x": "https://x.com/official_DXTEEN"},
        "aliases": [],
    },
    "ONE LOVE ONE HEART": {
        "photo": "assets/teams/loveone.webp", "category": "major", "gender": "mixed",
        "members": ["ISSHIN AIHARA", "AYUMU KYUSHO", "KOUEI", "HARUMA SASAHARA", "RUNO IIZUKA", "I-CHI",
                    "ANRI SASAKI", "MIU FUJISAKI", "YUNA YAJIMA"],
        "photoSource": "official_x_avatar",
        "links": {"official": "https://oneloveoneheart.jp/", "x": "https://x.com/LOVEONE_staff"},
        "aliases": ["相原一心", "久昌歩夢", "洸瑛", "笹原遼雅", "飯塚瑠乃", "イーチ", "佐々木杏莉", "藤咲碧羽", "矢嶋由菜"],
    },
    "EBiDAN NEXT": {
        # 2026-12-29 유키 #114053: STARDUST PROMOTION 소속 研究生 → major 정정 · 랭킹·홍보 제외(excludeFrom*)
        "photo": "assets/teams/ebidannext.webp", "category": "major", "gender": "male",
        "members": None,   # ebidan.com/profiles 149명 — 아래에서 길이·표본 확인
        "photoSource": "official_site",
        "links": {"official": "https://ebidan.com/", "x": "https://x.com/ebi_dan"},
        # 라운드18: EBiDAN TOKYO → EBiDAN NEXT 별칭 승격(9번째 별칭).
        "aliases": ["Not Found", "by standard", "EBiDAN TOKYO"],
    },
}

# 실제 아이돌·동명 충돌 — artist/character 전환 목록에 있으면 안 된다
PROTECTED = ["EBiDAN TOKYO", "M!LK", "DXTEEN", "EBiDAN NEXT", "ONE LOVE ONE HEART", "ピンク・レディー", "VIBY",
             "MADAMADA", "ROIROM", "スタープラネットアイドルアカデミー", "Not Found", "by standard", "MyM",
             "田中れいな", "松井珠理奈", "後藤萌咲", "山岸理子", "石田みなみ", "湯本亜美", "結城りな", "鈴木萌花",
             "福本大晴", "古川未鈴", "AI", "HINA", "Rina", "hono", "AYAKA", "Momo", "yuna", "はるか", "あむ", "めい",
             "ゆら", "ReNa", "蓼丸いちれん", "岡本聖哉/SEIYA(BUDDiiS)", "関哲汰/TETTA(ONE N' ONLY)", "愛来"]

CHARACTER15 = ["ピカチュウ", "ちいかわ", "くまモン", "ピーチ姫", "ルフィ", "うさぎ(アニメちいかわ)", "ヨッシー",
               "キノピオ", "ルイージ", "にせパンどろぼう", "パンどろぼう", "ウマ娘 プリティーダービー(gal’up!)",
               "ポムポムプリン", "前橋ウィッチーズ", "ヘブンバーンズレッド"]

DROP_IDS = ["auto-deseo-0999f1432b", "auto-beyond-58211", "portal-idol-6c0365eb53",
            "portal-even-08938dc572", "portal-even-143832a9ae", "portal-even-e494b66129", "portal-even-7314e1f22b"]
KEMONO_ID = "portal-idol-cfd078a40c"
NANCHARA_ID = "portal-tige-ec9d857d76"


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "planner", "portal", "tpl", "pby", "tby",
              "planner_by", "portal_by", "pairs")


def _drop(cls):
    """테스트 클래스가 붙든 대용량 데이터를 다음 모듈로 넘기지 않게 놓아 준다(메모리 4GB 환경 대비)."""
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


def _load():
    return _load_cached()


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
    portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))["events"]
    tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, planner, portal, None, tpl, pby, tby


def _chunk_html(eid):
    """idol_stay_events_chunk_*.json 에서 해당 이벤트 카드 HTML."""
    for fp in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
        doc = json.loads(fp.read_text(encoding="utf-8"))
        for h in doc.get("html") or []:
            if ('data-id="%s"' % eid) in h:
                return h
    return ""


class Round11ArtistSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.avail, cls.tpl, cls.pby, cls.tby = _load()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_249_split_artist234_character15(self):
        r11 = list(idol.ROUND11_NON_IDOL_ARTIST)
        chars = list(idol.ROUND11_CHARACTER)
        self.assertEqual(len(r11), 234)
        self.assertEqual(len(chars), 15)
        self.assertEqual(len({NORM(n) for n in r11}), 234)
        self.assertEqual([NORM(n) for n in chars], [NORM(n) for n in CHARACTER15])
        self.assertEqual(set(NORM(n) for n in r11) & set(NORM(n) for n in chars), set())
        present = 0
        for n in r11:
            row = self.tby.get(NORM(n))
            if row is None:      # 이벤트 드롭(Core Change 등)으로 사라진 팀 7개는 건너뛴다
                continue
            present += 1
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
        self.assertGreaterEqual(present, 220)

    def test_character_15_has_character_type_and_no_underground(self):
        for n in CHARACTER15:
            row = self.tby.get(NORM(n))
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "character", n)
            self.assertIsNone(row.get("category"), n)

    def test_no_ranking_overlap_and_real_idols_protected(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        r11n = {NORM(n) for n in list(idol.ROUND11_NON_IDOL_ARTIST) + list(idol.ROUND11_CHARACTER)}
        self.assertEqual(r11n & rank_teams, set())
        self.assertEqual(r11n & rank_member_teams, set())
        self.assertEqual(r11n & rank_member_names, set())
        for n in PROTECTED:
            self.assertNotIn(NORM(n), r11n, n)
        # 실제 아이돌은 여전히 idol
        for n in ("M!LK", "DXTEEN", "EBiDAN NEXT", "ONE LOVE ONE HEART", "Number_i", "4EVE", "BINI", "MAX",
                  "iLOUZ", "つぶつぶ★DOLL"):
            row = self.tby.get(NORM(n))
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "idol", n)
        for hold in ("AI", "HINA", "hono", "Rina", "Ayaka", "古川未鈴", "福本大晴"):
            self.assertNotIn(NORM(hold), r11n, hold)

    def test_artist_and_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])


class Round11AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.avail, cls.tpl, cls.pby, cls.tby = _load()
        cls.pairs = _alias_pairs()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def _check(self, pairs):
        for alias, canon in pairs:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            al = cp.get("aliases") or []
            self.assertIn(alias, al, alias)
            self.assertEqual(al.count(alias), 1, alias)
            row = self.tby.get(NORM(alias))
            if row is None:
                # 12/30 자정 롤오버로 그 별칭이 라인업에 나왔던 공연이 지나가면 별칭 행이 팀 DB에서 빠진다(예: 夏木まいか·千浜もあな).
                # 별칭 정의(TEAM_ALIASES·정본 프로필 aliases)는 위에서 이미 확인했다 — 다시 공연 라인업에 나오면 자동 연결된다.
                continue
            self.assertEqual(row.get("aliasOf"), canon, alias)
            self.assertIsNone(row.get("photo"), alias)   # 별칭 행은 정본 사진 사본을 갖지 않는다

    def test_alias_high_156(self):
        if not self.pairs:
            self.skipTest("스캔 산출물 없음 — 표본 별칭으로 대체 확인")
        self.assertEqual(len(self.pairs), 156)
        self._check(self.pairs)

    def test_alias_sample_always(self):
        self._check(ALIAS_SAMPLE)

    def test_alias_new_profile_3(self):
        self._check(ALIAS_NEW3)

    def test_alias_groups_count_39(self):
        if not self.pairs:
            self.skipTest("스캔 산출물 없음")
        self.assertEqual(len({c for _, c in self.pairs}), 39)


class Round11NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.avail, cls.tpl, cls.pby, cls.tby = _load()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_profiles_and_rows(self):
        for name, spec in NEW10.items():
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), spec["category"], name)
            self.assertEqual(p.get("gender"), spec["gender"], name)
            self.assertEqual(p.get("photo"), spec["photo"], name)
            self.assertEqual(p.get("photoSource"), spec["photoSource"], name)
            # 라운드11 시점에 확인한 링크는 그대로 보존된다(2026-12-30 SNS 발굴 반영으로 빈칸 kind 추가 가능).
            for k, u in spec["links"].items():
                self.assertEqual((p.get("links") or {}).get(k), u, (name, k))
            self.assertEqual(p.get("aliases") or [], spec["aliases"], name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            self.assertTrue(p.get("photoSourceUrl"), name)
            if spec["members"] is not None:
                self.assertEqual(p.get("members"), spec["members"], name)
                self.assertEqual(p.get("memberCount"), len(spec["members"]), name)
            self.assertEqual(len(p.get("membersKo") or []), len(p.get("members") or []), name)
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), spec["category"], name)
            self.assertEqual(row.get("photo"), spec["photo"], name)
            self.assertEqual(row.get("members"), p.get("members"), name)
            # 2026-12-31 — 업커밍 공연이 없어도 정본(프로필) 캐리오버로 팀 행은 유지된다(eventCount 0 허용: M!LK 는 紅白 라인업이
            #  포털에서 빠지며 eventCount 0 이 됐다).
            self.assertIsNone(row.get("aliasOf"), name)

    def test_ebidan_next_149_members(self):
        p = self.pby[NORM("EBiDAN NEXT")]
        mem = p.get("members") or []
        self.assertEqual(len(mem), 149)
        self.assertEqual(p.get("memberCount"), 149)
        self.assertIn("相場 凛星", mem)
        self.assertIn("米尾 賢人", mem)
        self.assertEqual(len(set(mem)), 149)
        # 독음 미확정 149명 — 원문 폴백(기존 관례)
        self.assertEqual(p.get("membersKo"), mem)

    def test_member_aliases_rows(self):
        for alias in NEW10["つぶつぶ★DOLL"]["aliases"]:
            row = self.tby[NORM(alias)]
            self.assertEqual(row.get("aliasOf"), "つぶつぶ★DOLL", alias)
            self.assertEqual(row.get("category"), "underground", alias)
        for alias in NEW10["EBiDAN NEXT"]["aliases"]:
            row = self.tby[NORM(alias)]
            self.assertEqual(row.get("aliasOf"), "EBiDAN NEXT", alias)

    def test_photos_are_300_square_webp(self):
        for name, spec in NEW10.items():
            fp = ROOT / spec["photo"]
            self.assertTrue(fp.is_file(), spec["photo"])
            raw = fp.read_bytes()
            self.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", spec["photo"])
            self.assertGreater(len(raw), 1000, spec["photo"])
            self.assertEqual(raw[12:16], b"VP8 ", spec["photo"])
            self.assertEqual(raw[23:26], b"\x9d\x01\x2a", spec["photo"])
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, spec["photo"])
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, spec["photo"])

    def test_profile_language_purity(self):
        for name in NEW10:
            p = self.pby[NORM(name)]
            self.assertFalse(idol.has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(idol.has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(idol.has_ko(x), (name, x))

    def test_round10_and_yuki_work_preserved(self):
        # d72884f(라운드10 신규 프로필 6) · b7e97104(HANA·二宮和也·天神娘) · 604adc0(LINEUP_MAX)
        for n in ("Aぇ! group", "Hey! Say! JUMP", "ILLIT", "Lienel", "DIALOGUE＋", "ACEes"):
            self.assertIsNotNone(self.pby.get(NORM(n)), n)
        # 2026-12-30 #114357: 二宮和也(아라시 해체 후 솔로 가수·배우) → artist·excludeFromRanking=true
        self.assertEqual(self.tby[NORM("二宮和也")].get("category"), "artist")
        self.assertIs(self.tby[NORM("二宮和也")].get("excludeFromRanking"), True)
        self.assertTrue(self.tby[NORM("天神娘")].get("excludeFromRanking"))
        self.assertTrue(self.tby[NORM("天神娘")].get("excludeFromPromotion"))
        self.assertEqual(idol.LINEUP_MAX, 200)


class Round11CaptureFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.avail, cls.tpl, cls.pby, cls.tby = _load()
        cls.planner_by = {e["id"]: e for e in cls.planner}
        cls.portal_by = {e["id"]: e for e in cls.portal}

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_manual_drop_ids_and_absent(self):
        for eid in DROP_IDS:
            self.assertIn(eid, idol.MANUAL_DROP_EVENT_IDS, eid)
            self.assertNotIn(eid, self.planner_by, eid)
            self.assertNotIn(eid, self.portal_by, eid)
            self.assertNotIn(eid, (ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"), eid)
        # 진짜 지하아이돌 공연은 남긴다
        self.assertNotIn(KEMONO_ID, idol.MANUAL_DROP_EVENT_IDS)
        self.assertNotIn(NANCHARA_ID, idol.MANUAL_DROP_EVENT_IDS)
        # 2026-12-31 공연 두 건은 2027-01-01 자정 롤오버로 공개 일정에서 빠졌다(수동 드롭 목록에는 없음).

    def test_kemono_fes_price_patch(self):
        if KEMONO_ID not in self.planner_by:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        patch = EVENT_FIELD_PATCHES.get(KEMONO_ID) or {}
        self.assertEqual(patch.get("price"), "予約 ¥2,300 / 当日 ¥2,800 (+1D)")
        self.assertEqual(patch.get("price_ja"), "予約 ¥2,300 / 当日 ¥2,800 (+1D)")
        ev = self.planner_by[KEMONO_ID]
        self.assertEqual(ev.get("priceJpy"), 2300)
        self.assertEqual(ev.get("venueJa"), "新宿HEIST")
        # 2026-12-30 라운드12 — 주최 TIGET 538168 기준 OPEN 14:45 정정(포털 idolgenba 의 開場 15:00 은 옛 표기).
        self.assertEqual(ev.get("timeJa"), "OPEN 14:45 / START 15:10")
        html = _chunk_html(KEMONO_ID)
        self.assertIn("予約 ¥2,300 / 当日 ¥2,800 (+1D)", html)
        self.assertIn("예약 ¥2,300 / 당일 ¥2,800 (+1D)", html)
        self.assertIn("data-ja=\"予約 ¥2,300 / 当日 ¥2,800 (+1D)\"", html)

    def test_nanchara_fes_time_patch(self):
        if NANCHARA_ID not in self.planner_by:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        patch = EVENT_FIELD_PATCHES.get(NANCHARA_ID) or {}
        self.assertEqual(patch.get("time"), "OPEN 20:00 / START 20:30")
        self.assertEqual(patch.get("openTime"), "20:00")
        self.assertEqual(patch.get("startTime"), "20:30")
        ev = self.planner_by[NANCHARA_ID]
        self.assertEqual(ev.get("timeJa"), "OPEN 20:00 / START 20:30")
        self.assertEqual(ev.get("t0"), "20:30")
        self.assertFalse(ev.get("allday"))
        self.assertFalse(ev.get("cal", {}).get("allday"))
        self.assertEqual(ev.get("priceJpy"), 3000)
        html = _chunk_html(NANCHARA_ID)
        self.assertIn("OPEN 20:00 / START 20:30", html)
        self.assertNotIn("時間未確認", html)
        self.assertNotIn("시간 미확인", html)
        self.assertIn("¥3,000", html)

    def test_mobile_detail_badge_one_line_css(self):
        # 모바일 ≤599.98px — 칩 슬림화 + 카드 도구 34px 로 5개 배지(詳細 포함)가 한 줄에 들어간다
        self.assertIn("@media (max-width: 599.98px) {\n      .ticket-row-top { gap: 4px; }", self.tpl)
        self.assertIn(".tags { gap: 2px; }", self.tpl)
        self.assertIn(".info-pill, .kw-pill { font-size: 9px; padding: 2.5px 3.5px; }", self.tpl)
        self.assertIn(".card-tools .star-btn, .card-tools .share-btn { width: 34px; height: 34px; min-width: 34px; min-height: 34px; }", self.tpl)
        # 템플릿의 규칙이 생성된 페이지에도 들어간다
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        self.assertIn(".info-pill, .kw-pill { font-size: 9px; padding: 2.5px 3.5px; }", page)
        # 44px 터치 타깃 규칙(데스크톱 포함)은 그대로 남아 있다
        self.assertIn(".star-btn { width: 44px; height: 44px; min-width: 44px; min-height: 44px; }", self.tpl)
        self.assertIn(".share-btn { width: 44px; height: 44px; min-width: 44px; min-height: 44px; }", self.tpl)


class Round11CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.avail, cls.tpl, cls.pby, cls.tby = _load()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_team_counts_and_coverage(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["category"]["artist"], sum(1 for t in teams if t.get("category") == "artist"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드11 병합 직후 3,143 / 3,847 = 81.70% · 빈 idol 704 · 전체 3,152/5,150 = 61.20%
        self.assertGreater(pct, 81.0, (len(covered), len(idol_teams), pct))
        self.assertLessEqual(len(idol_teams) - len(covered), 720)
        alias_rows = [t for t in teams if t.get("aliasOf")]
        direct = [t for t in teams if not t.get("aliasOf") and NORM(t["name"]) in self.pby]
        self.assertGreater((len(direct) + len(alias_rows)) / float(len(teams)), 0.60)
        # 2026-12-30 라운드12 병합으로 신규 프로필 55팀 추가(2241 → 2296) · 같은 날 라운드13 병합으로 28팀 추가(2296 → 2324) · 라운드14 16팀 추가(2324 → 2340).
        # 2026-12-30 QA 정리: 수집 제외 9時間1500円 프로필 제거(2340 → 2339). 라운드15 병합으로 신규 프로필 5팀 추가(2339 → 2344).
        # 라운드16 병합으로 신규 프로필 17팀 추가(2344 → 2361). 라운드17 병합으로 신규 프로필 34팀 추가(2361 → 2395).
        # 라운드18 병합으로 신규 프로필 15팀 추가(2395 → 2410 · 13팀 + さとりモンスター canon 전용 + 石田みなみ).
        # 2026-12-31 아이미 QA 파트 B(남은 P1): 메타 행 3건(衣装：羊コーデ · 東京アイドル劇場（アイゲキ） · お目当て無し) 제거(2497 → 2494).
        # 2026-12-31 라운드24 병합: 신규 프로필 19팀 추가(2494 → 2523).
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)

    def test_ranking_untouched(self):
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8075)
        # 2026-12-29 유키 #114084: artist 3팀(朝練ガールズ·すごいバンド名にしたかった。·哲誠) 멤버 9명 제거
        #  → membersUnderground 5,982→5,973 · teamsUnderground 1,211→1,208.
        # 2026-12-30 유키 #114119 랭킹 갱신: 7,002명·1,392팀 — membersMajor 550 · membersUnderground 6,452 · teamsMajor 59 · teamsUnderground 1,333.
        # → 2026-12-30 #114278/#114357: 7,000명·1,391팀 — membersMajor 549 · membersUnderground 6,451 · teamsMajor 58 · teamsUnderground 1,333.
        # 2026-12-30 QA 정리: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) artist 전환 → Buzzer01&. 멤버 4명·1팀 랭킹 제외
        #   → membersUnderground 6,447 · teamsUnderground 1,332.
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 555, "membersUnderground": 6390,
                                                 "teamsMajor": 59, "teamsUnderground": 1327})
        # 과거 랭킹 스냅샷(2026-12-28.json)은 수정하지 않는다
        snap = json.loads((ROOT / "data" / "follower_snapshots" / "2026-12-28.json").read_text(encoding="utf-8"))
        self.assertTrue(snap)


if __name__ == "__main__":
    unittest.main()
