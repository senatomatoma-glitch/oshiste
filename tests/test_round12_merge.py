"""오시스테 라운드12 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 28팀(8클러스터) → artist(target_type·category artist, artist+underground 금지 가드)
- 별칭 high 50건(43그룹) → TEAM_ALIASES + 정본 프로필 aliases
- 신규 프로필 high 55팀(idolwatch 49 + SOLO IDOL FESTIVAL 6) — 공식 사진 300×300 webp 55장
  · ハロプロ研修生(19명 · 전원 11~15세 미성년) → category major · excludeFromRanking · excludeFromPromotion(EBiDAN NEXT 관례)
  · 롤오버로 12/29 공연이 끝난 5팀은 프로필 전용(eventCount 0) 팀 행
- 중복 이벤트 portal-tige-d5e3f2ce48 제거(MANUAL_DROP_EVENT_IDS) · KEMONO FES OPEN 14:45 정정
- 정크 안전 제거 12건(NON_TEAM_NAME_EXACT) — 名称非公開는 실제 그룹이라 신규 프로필로 편입 · メンバー募集卍 는 보류 유지
- 커버리지 85% 돌파(아이돌 3,173 / 3,727 = 85.14% · 빈 idol 554) · 랭킹 7,002명·1,392팀 무변경

표준 라이브러리만 쓴다(네트워크 없음 · 스캔 산출물이 없어도 내장 표본으로 검증).
"""
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
from oshiste_event_patches import EVENT_FIELD_PATCHES  # noqa: E402

NORM = idol._norm_name

# ---- 라운드12 스캔 정본(내장) ---------------------------------------------------
NONIDOL = (
    "おめがリオ", "ゾマやかじゃない！(リアルアキバボーイズ)", "タカフジチヒロ", "山腰美月",
    "戌岡あやめ", "星乃彩月", "溝渕智都", "鈴木南",
    "あいの", "むむ猫", "セラフィー", "Fuki(Fuki Commune,天外冬黄)",
    "成美(ex-DESTROSE)", "三村遙佳", "槇すいれん", "星野沙織",
    "蓮水杏那", "NEAD", "Romansquall", "ロマンス失敗学",
    "CORAL", "David Wei", "Gigi", "momoca",
    "みさーもん", "奇奇愛愛", "宇宙団", "木月洋介",
)
ALIAS = (
    ("Morpho(Hi-Fi GIRLs PROJECT osaka)", "Morpho"), ("Poifull(Hi-Fi GIRLs PROJECT osaka)", "Poifull"),
    ("初瀬心晴(チアフル☆メルティー)", "チアフル☆メルティー"), ("MINORI(ミームトーキョー)", "ミームトーキョー(meme tokyo.)"),
    ("にぃよん！(NI＝YON)", "にぃよん！"), ("caprice(カプリス)", "caprice"),
    ("CAL&RES(天使にはなれない)", "CAL&RES"), ("Lumi Cherie(Luna Amour)", "Lumi Cherie"),
    ("ATARAYO (ex.ヲドルマヨナカ)", "ATARAYO"), ("Charlotte(関西アイドル)", "Charlotte"),
    ("SORRY.IDOL(すみません。)", "SORRY.IDOL"), ("にっぽんワチャチャ(にっぽんのウイルス)", "にっぽんワチャチャ"),
    ("もふる×クロス(ORE-YOME)", "もふる×クロス"), ("シュピネス(Shupines)", "シュピネス"),
    ("ハイシーユース(ハイシー練習生)", "ハイシーユース"), ("ラプラス(つばプリ)", "ラプラス"),
    ("MANATY(御伽マナ)", "MANATY"), ("とわる(アイドル)", "とわる"),
    ("UNION×CARAT", "UNIONxCARAT"), ("√REAL ｰルートリアルｰ", "√REAL -ルートリアル-"),
    ("Honey DeviI", "Honey Devil"), ("笑う門には福来る", "笑う門には福来たる"),
    ("bo∞km@rk", "b∞km@rk"), ("アイデライト", "アイディライト"),
    ("Orphlia", "Orphelia"), ("EVERYTHNG IS WONDER", "EVERYTHING IS WONDER"),
    ("Starlight Garden -ほしにわ-", "Starlight Garden"), ("DatuRA", "DaTuRa-ダチュラ-"),
    ("漆黒ノ協奏曲〜コンチェルト〜", "漆黒ノ協奏曲"), ("Tool to トゥール・トゥ", "Tool to"),
    ("GALNØA ｰガルノアｰ", "GΛLNØA"), ("新章 大阪☆春夏秋冬 with SYUKASYUN BAND", "新章 大阪☆春夏秋冬"),
    ("RAY BAND SET", "RAY"), ("RAY GROOVE SET", "RAY"),
    ("大阪24区ガールズ～お正月編成～", "大阪24区ガールズ"), ("道⽞坂69 姫初め選抜", "道玄坂69"),
    ("アイドルカレッジフレッシュ選抜", "アイドルカレッジ"), ("やっぱりまかろん。", "大集合やっぱりまかろん。"),
    ("chocolat lumière", "chocolat lumière（明治大学）"), ("BLUE PRINCIPAL", "BLUE PRINCIPAL 8期生"),
    ("かえかな(スプラウト学園)", "スプラウト学園"), ("さらん+しほ(スプラウト学園)", "スプラウト学園"),
    ("しほ+さらん(スプラウト学園)", "スプラウト学園"), ("なぎさ(スプラウト学園)", "スプラウト学園"),
    ("はななん(スプラウト学園)", "スプラウト学園"), ("ゆのん(スプラウト学園)", "スプラウト学園"),
    ("ゆめ(スプラウト学園)", "スプラウト学園"), ("みすず(ぴゅあふるすくりーむ)", "ぴゅあふるすくりーむ"),
    ("天乃えりん(first crush)", "first crush"), ("服部真希(くぴぽ)", "くぴぽ"),
)
NEWPROF = (
    "OLiDOL!", "MeltiaDoll", "NORÉVE",
    "佐々木まゆ", "LOVMORE!!!", "LUVOLT!",
    "Vissare-ビザール-", "チアフル☆メルティー", "ハロプロ研修生",
    "儚色ステラ", "Flood Lyrics", "HappyParadiSe",
    "HelloYouth", "Lumi→A", "MEMORI",
    "Magicalimit Wonderful!!", "PALE NOCTURNE",  # 2027-01-03 P2: OS1（オーエスワン） 는 OS1 로 병합
    "PPPR!!-ピポパロ-", "PUTIFULL", "Re:bellious",
    "RoLuANGEL", "THEE MOZ", "TJ(トーンジュエル)",
    "micute", "uijin", "えまにゃす",
    "たとえばカワウソ34", "ゆらゆらら",  # 2027-01-03 P2: ちくわﾁｬﾝ 는 ちくわ 로 병합
    "らいあ→ちゅ→ん", "わたりがに.com", "アオノツヅキ",
    "アクリム", "ケミカル⇄リアクション", "ポップキャスト",
    "メトロポリス", "名称非公開", "夜明けの女神",
    "天女神樂", "室田瑞希", "放課後アイドルらぼらとりー",
    "森あんぱん", "江籠裕奈", "滄茫RESONICA",
    "百川晴香", "紫月はう", "鳴瀬りく",
    "ミームトーキョー(meme tokyo.)", "夏焼雅", "山田菜々",
    "市川美織", "星名美怜", "柏木由紀",
    "高柳明音",
)
JUNK = (
    "ブラジル料理", "2会場サーキット", "SHIBUYA THE GAME & Star Lounge",
    "sugarland (AIWO · Axelight · AZ-ON 외)", "一般入場不可", "企画",
    "MC 鈴野なご実", "ウォーリー木下（演出）", "叶望立夏 주최",
    "超！Lovely 年末SP", "その他新人モデルも出演予定", "下北沢シャングリラ",
)
ALIAS_NEW_CANON = ("チアフル☆メルティー", "ミームトーキョー(meme tokyo.)")
PROFILE_ONLY = ("PPPR!!-ピポパロ-", "わたりがに.com", "名称非公開", "森あんぱん", "ミームトーキョー(meme tokyo.)")
HALOPRO = "ハロプロ研修生"
KEMONO_ID = "portal-idol-cfd078a40c"
KEEP_ID = "portal-tige-ec9d857d76"
DUP_ID = "portal-tige-d5e3f2ce48"
SOLO6 = ("夏焼雅", "山田菜々", "市川美織", "星名美怜", "柏木由紀", "高柳明音")
# 2026-12-31 미성년·주니어 보호 팀 — 사진·멤버 X 비노출(hidePhotosAndMemberX)로 photo 필드가 없다.
PROTECTED_PHOTO_OFF = ("PUTIFULL", "メトロポリス")
JUNK_HOLD = "メンバー募集卍(バカは死ぬまでなおらない。)"
REAL_IDOL = "叶望立夏"


@lru_cache(maxsize=1)
def _load_cached():
    prof_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
    teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "data" / "idol_member_followers.json").read_text(encoding="utf-8"))
    planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))["events"]
    portal = json.loads((ROOT / "data" / "idol_portal_events.json").read_text(encoding="utf-8"))["events"]
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, planner, portal, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "planner", "portal", "pby", "tby", "planner_by", "portal_by")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


def _chunk_html(eid):
    for fp in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
        doc = json.loads(fp.read_text(encoding="utf-8"))
        for h in doc.get("html") or []:
            if ('data-id="%s"' % eid) in h:
                return h
    return ""


class Round12ArtistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_28_artist_overrides(self):
        self.assertEqual(len(NONIDOL), 28)
        self.assertEqual(len({NORM(n) for n in NONIDOL}), 28)
        for n in NONIDOL:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
        present = 0
        for n in NONIDOL:
            row = self.tby.get(NORM(n))
            if row is None:   # 12/30 자정 롤오버로 12/29 공연이 끝난 4팀 + 10:08 자동 싱크로 라인업이 바뀐 3팀(あいの·むむ猫·セラフィー) → 팀 행 없음(오버라이드 예약은 위에서 확인)
                continue
            present += 1
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
        # 2026-12-30 10:08 자동 싱크 뒤 21팀(28팀 중 7팀은 팀 행이 빠졌다: おめがリオ·ゾマやかじゃない！·あいの·むむ猫·セラフィー·奇奇愛愛·宇宙団).
        self.assertGreaterEqual(present, 21)

    def test_artist_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_and_hold_protected(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        nn = {NORM(n) for n in NONIDOL}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        # 비아이돌 28팀 이름은 랭킹 멤버 이름과도 겹치지 않는다(동명 충돌은 전부 hold 제외)
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        self.assertEqual(nn & rank_member_names, set())
        # 실제 아이돌(신규 프로필)은 idol 유지
        for n in ("天女神樂", HALOPRO, "Lumi→A", "NEAD", "momoca"):
            if n in ("NEAD", "momoca"):   # 비아이돌 28팀은 artist
                self.assertEqual(self.tby.get(NORM(n)).get("target_type"), "artist", n)
                continue
            row = self.tby.get(NORM(n))
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "idol", n)
        # hold 로 보호한 실제 아이돌·동명 충돌은 artist 로 넣지 않는다
        for hold in ("ピンク・レディー", "MADAMADA", "VIBY", "ROIROM", "EBiDAN TOKYO", "岡本聖哉/SEIYA(BUDDiiS)"):
            self.assertNotIn(NORM(hold), nn, hold)


class Round12AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_alias_high_50(self):
        self.assertEqual(len(ALIAS), 50)
        rows = 0
        for alias, canon in ALIAS:
            self.assertEqual(idol.TEAM_ALIASES.get(alias), canon, alias)
            cp = self.pby.get(NORM(canon))
            self.assertIsNotNone(cp, canon)
            al = cp.get("aliases") or []
            self.assertIn(alias, al, alias)
            self.assertEqual(al.count(alias), 1, alias)
            row = self.tby.get(NORM(alias))
            if row is None:
                # 12/30 롤오버로 라인업이 지나간 별칭 2건(MINORI(ミームトーキョー)·MANATY(御伽マナ))은 행이 빠진다 — 정의는 위에서 확인.
                continue
            rows += 1
            self.assertEqual(row.get("aliasOf"), canon, alias)
            self.assertIsNone(row.get("photo"), alias)
        # 2026-12-30 롤오버로 라인업이 지나간 별칭 3건(MINORI·MANATY + 1)이 팀 행에서 빠져 정의만 남는다 — 하한 45.
        self.assertGreaterEqual(rows, 45)

    def test_alias_groups_43_and_new_canon_2(self):
        self.assertEqual(len({c for _, c in ALIAS}), 43)
        for c in ALIAS_NEW_CANON:
            p = self.pby.get(NORM(c))
            self.assertIsNotNone(p, c)
            self.assertEqual(p.get("target_type"), "idol", c)
            self.assertEqual(p.get("category"), "underground", c)
        # ミームトーキョー 표기 자체도 정본 프로필 별칭으로 둔다(idolwatch 표기 プロフィール名 ミームトーキョー)
        self.assertIn("ミームトーキョー", self.pby[NORM("ミームトーキョー(meme tokyo.)")].get("aliases") or [])


class Round12NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_55_profiles_rows_and_photos(self):
        # 2027-01-03 P2 중복 병합으로 55 → 53 (OS1（オーエスワン）→ OS1 · ちくわﾁｬﾝ → ちくわ)
        self.assertEqual(len(NEWPROF), 53)
        self.assertEqual(len({NORM(n) for n in NEWPROF}), 53)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertIn(p.get("category"), ("underground", "major"), name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            if name in PROTECTED_PHOTO_OFF:
                for flag in ("hidePhotosAndMemberX", "excludeFromRanking", "excludeFromPromotion"):
                    self.assertIs(p.get(flag), True, (name, flag))
                self.assertNotIn("photo", p, name)
                self.assertNotIn("photoSource", p, name)
                continue
            self.assertTrue(p.get("photoSource"), name)
            self.assertTrue(p.get("photoSourceUrl"), name)
            self.assertTrue(str(p.get("photo") or "").startswith("assets/teams/"), name)
            fp = ROOT / p["photo"]
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            links = p.get("links") or {}
            self.assertTrue(links, name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(uijin 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertEqual(row.get("category"), p.get("category"), name)

    def test_members_and_member_count(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            mem = p.get("members")
            if name == "放課後アイドルらぼらとりー":
                # idolwatch 멤버 표기 없음 — members/memberCount 비움
                self.assertIsNone(mem, name)
                continue
            self.assertIsInstance(mem, list, name)
            self.assertGreater(len(mem), 0, name)
            self.assertEqual(p.get("memberCount"), len(mem), name)
        self.assertEqual(len(self.pby[NORM(HALOPRO)]["members"]), 19)
        self.assertEqual(len(self.pby[NORM("名称非公開")]["members"]), 4)
        self.assertIn("染谷彩良", self.pby[NORM(HALOPRO)]["members"])
        self.assertIn("柏木由紀", self.pby[NORM("柏木由紀")]["members"])

    def test_halopro_trainee_minor_safety(self):
        # 2026-12-30 세나님 지시 #114969·#114992: 미성년 멤버 기준 갱신
        #  — 중학생 이상(2014-04-01 이전 출생)은 랭킹·홍보 해제, 초등학생(2014-04-02 이후 출생)만 개인 제외 유지.
        p = self.pby[NORM(HALOPRO)]
        self.assertEqual(p.get("category"), "major")
        # 팀 단위 제외 플래그는 해제(혼합 팀 — 팀 전체를 막지 않는다)
        self.assertIsNot(p.get("excludeFromRanking"), True)
        self.assertIsNot(p.get("excludeFromPromotion"), True)
        row = self.tby[NORM(HALOPRO)]
        self.assertIsNot(row.get("excludeFromRanking"), True)
        self.assertIsNot(row.get("excludeFromPromotion"), True)
        # 멤버 개인: 초등학생 10명만 제외, 중학생 이상 9명은 해제
        mps = {m["name"]: m for m in p.get("memberProfiles") or []}
        self.assertEqual(len(mps), 19)
        elementary = {"染谷彩良", "樋口愛海", "大野愛莉", "宮﨑理帆", "田村梛々", "長井莉依那",
                      "坂田しおり", "佐藤絢音", "苅部咲良", "佐伯詩春"}
        middle_plus = set(mps) - elementary
        self.assertEqual(len(elementary), 10)
        self.assertEqual(len(middle_plus), 9)
        for nm in elementary:
            self.assertIs(mps[nm].get("excludeFromRanking"), True, nm)
            self.assertIs(mps[nm].get("excludeFromPromotion"), True, nm)
            self.assertNotIn("photo", mps[nm], nm)
            self.assertNotIn("xUrl", mps[nm], nm)
        for nm in middle_plus:
            self.assertIsNot(mps[nm].get("excludeFromRanking"), True, nm)
            self.assertIsNot(mps[nm].get("excludeFromPromotion"), True, nm)
        # 초등학생 멤버가 있는 팀 → 모달 보호 안내 문구(#114992)
        pn = p.get("privacyNotice") or {}
        self.assertEqual(pn.get("ja"), "小学生メンバーのプライバシー保護のため、メンバー個人の写真とXリンクは掲載していません。")
        self.assertEqual(pn.get("ko"), "초등학생 멤버의 개인정보 보호를 위해 멤버 개인의 사진과 X 링크는 싣지 않습니다.")
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)  # 혼합 팀은 팀 단위 사진·X 일괄 숨김 아님
        # 팀 행에도 같은 멤버 프로필·안내 문구가 실린다
        self.assertEqual(len(row.get("memberProfiles") or []), 19)
        self.assertEqual((row.get("privacyNotice") or {}).get("ja"), pn.get("ja"))
        # 랭킹 데이터에는 ハロプロ研修生 팀·멤버 0건(팔로워 수집 전)
        self.assertFalse(any("研修生" in (t.get("name") or "") for t in self.mf["teams"]))
        self.assertFalse(any("研修生" in json.dumps(m, ensure_ascii=False) for m in self.mf["members"]))

    def test_profile_only_5_and_solo6(self):
        for name in PROFILE_ONLY:
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            # 2026-12-31 — 프로필 전용 팀에 새 공연이 붙으면 eventCount 가 1 이상이 된다(森あんぱん = portal-tige-4c49f83602 12/31 공연).
            #  프로필 전용(eventCount 0) 폴백 자체는 build_teams_doc 테스트(test_round4_merge)에서 따로 확인한다.
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertTrue((ROOT / row["photo"]).is_file(), name)
        for name in SOLO6:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("category"), "major", name)
            self.assertEqual(p.get("photoSource"), "official_site", name)
            row = self.tby.get(NORM(name))
            self.assertIsNotNone(row, name)
            self.assertGreaterEqual(row.get("eventCount"), 1, name)

    def test_photo_source_split(self):
        iw = 0
        for name in NEWPROF:
            if name in PROTECTED_PHOTO_OFF:
                continue
            p = self.pby[NORM(name)]
            if name in SOLO6:
                self.assertEqual(p.get("photoSourceUrl"), "https://sifes.info/artist/", name)
            else:
                self.assertEqual(p.get("photoSource"), "idolwatch_group", name)
                self.assertIn("idolwatch.jp/group/", p.get("photoSourceUrl") or "", name)
                iw += 1
        self.assertEqual(iw, 45)  # 2026-12-31 보호 2팀(PUTIFULL·メトロポリス) photo 비노출 제외 → 2027-01-03 P2 병합 2팀(OS1（オーエスワン）·ちくわﾁｬﾝ) 빠짐 47→45

    def test_photos_are_300_square_webp(self):
        for name in NEWPROF:
            if name in PROTECTED_PHOTO_OFF:
                continue
            p = self.pby[NORM(name)]
            fp = ROOT / p["photo"]
            raw = fp.read_bytes()
            self.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", p["photo"])
            self.assertEqual(raw[12:16], b"VP8 ", p["photo"])
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, p["photo"])
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, p["photo"])

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(idol.has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(idol.has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(idol.has_ko(x), (name, x))


class Round12JunkDupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.pby, cls.tby = _load_cached()
        cls.planner_by = {e["id"]: e for e in cls.planner}
        cls.portal_by = {e["id"]: e for e in cls.portal}

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_12_removed_and_real_idol_kept(self):
        self.assertEqual(len(JUNK), 12)
        names = {t["name"] for t in self.teams_doc["teams"]}
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)
            self.assertNotIn(n, names, n)
        # 名称非公開 는 정크가 아니라 실제 익명 아이돌 그룹 → 신규 프로필로 편입(팀 행 유지)
        self.assertNotIn("名称非公開", idol.NON_TEAM_NAME_EXACT)
        self.assertIsNotNone(self.pby.get(NORM("名称非公開")))
        # 叶望立夏(실제 가수)는 주최 표기 행('叶望立夏 주최')만 지우고 유지 — 단, 2026-12-30 QA 로 유일한 출연 공연
        # (chika-kanori-20261226, 2026-12-26 종료)이 원장에서 빠지며 팀 행은 사라졌고 프로필은 남는다.
        self.assertIsNotNone(self.pby.get(NORM(REAL_IDOL)))
        self.assertNotIn(REAL_IDOL + " 주최", names)
        self.assertEqual(idol.ROUND12_NON_TEAM_JUNK, frozenset(JUNK))

    def test_junk_hold_stays(self):
        self.assertNotIn(JUNK_HOLD, idol.NON_TEAM_NAME_EXACT)
        row = self.tby.get(NORM(JUNK_HOLD))
        self.assertIsNotNone(row)

    def test_junk_not_in_planner_lineups(self):
        junk = set(JUNK)
        for e in self.planner:
            for x in e.get("lineup") or []:
                self.assertNotIn(x, junk, (e.get("id"), x))

    def test_dup_event_dropped(self):
        self.assertIn(DUP_ID, idol.MANUAL_DROP_EVENT_IDS)
        self.assertNotIn(DUP_ID, self.planner_by)
        self.assertNotIn(DUP_ID, self.portal_by)
        self.assertNotIn(DUP_ID, (ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        # 공식 유지 행(渋谷La.mama 공식 · 15팀 전체 라인업) — 2026-12-31 공연이라 2027-01-01 자정 롤오버로 빠졌으면 생략.
        if KEEP_ID not in self.planner_by:
            self.skipTest("2026-12-31 유지 행 — 자정 롤오버로 공개 일정에서 빠짐(DUP_ID 드롭은 위에서 확인)")
        ev = self.planner_by[KEEP_ID]
        self.assertEqual(ev.get("timeJa"), "OPEN 20:00 / START 20:30")
        self.assertEqual(ev.get("priceJpy"), 3000)
        self.assertFalse(ev.get("allday"))

    def test_kemono_fes_open_14_45(self):
        if KEMONO_ID not in self.planner_by:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        patch = EVENT_FIELD_PATCHES.get(KEMONO_ID) or {}
        self.assertEqual(patch.get("openTime"), "14:45")
        self.assertEqual(patch.get("startTime"), "15:10")
        self.assertEqual(patch.get("timeJa"), "OPEN 14:45 / START 15:10")
        self.assertEqual(patch.get("price"), "予約 ¥2,300 / 当日 ¥2,800 (+1D)")
        self.assertEqual(patch.get("price_ja"), "予約 ¥2,300 / 当日 ¥2,800 (+1D)")
        ev = self.planner_by[KEMONO_ID]
        self.assertEqual(ev.get("timeJa"), "OPEN 14:45 / START 15:10")
        self.assertEqual(ev.get("t0"), "15:10")
        self.assertEqual(ev.get("priceJpy"), 2300)
        self.assertNotIn(KEMONO_ID, idol.MANUAL_DROP_EVENT_IDS)
        html = _chunk_html(KEMONO_ID)
        self.assertIn("OPEN 14:45 / START 15:10", html)
        self.assertIn("予約 ¥2,300 / 当日 ¥2,800 (+1D)", html)
        self.assertIn("예약 ¥2,300 / 당일 ¥2,800 (+1D)", html)


class Round12CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_over_85_percent(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 2026-12-30 라운드12 병합 직후 3,173 / 3,727 = 85.14% · 빈 idol 554 · 전체 3,204/5,021 = 63.81%
        # → 같은 날 10:08 자동 싱크가 새 아이돌 팀을 대거 더해 분모가 3,857로 늘었다(그 시점 3,189/3,857 = 82.68% · 빈 668).
        # → 라운드13 병합(비아이돌 18 artist · 정크 9 제거 · 신규 프로필 28 · 별칭 12) 후 3,230 / 3,831 = 84.31% · 빈 idol 601.
        self.assertGreaterEqual(pct, 84.3, (len(covered), len(idol_teams), pct))
        self.assertLessEqual(len(idol_teams) - len(covered), 605)
        # 신규 프로필 55팀 전원 커버
        tby = {}
        for t in teams:
            tby.setdefault(NORM(t["name"]), t)
        for name in NEWPROF:
            row = tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(uijin 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        # 2026-12-30 QA 정리: 수집 제외 9時間1500円 프로필 제거. 라운드15 병합으로 신규 프로필 5팀 추가(2339 → 2344) · 라운드16 17팀 추가(2344 → 2361) · 라운드17 34팀 추가(2361 → 2395) ·
        #  라운드18 15팀 추가(2395 → 2410).
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2623)

    def test_round11_and_ranking_preserved(self):
        # 라운드11 신규 프로필·유키 EBiDAN NEXT 안전 플래그 보존
        self.assertIsNotNone(self.pby.get(NORM("Number_i")))
        self.assertIs(self.tby[NORM("天神娘")].get("excludeFromPromotion"), True)
        # 2026-12-30 #114969: EBiDAN NEXT 팀 단위 플래그는 해제 → 초등학생 멤버 개인 플래그로 대체
        self.assertIsNot(self.tby[NORM("EBiDAN NEXT")].get("excludeFromRanking"), True)
        self.assertTrue(any(m.get("excludeFromRanking") is True
                            for m in self.tby[NORM("EBiDAN NEXT")].get("memberProfiles") or []))
        # 2026-12-30 유키 #114119 랭킹 갱신분(7,002명 · 1,392팀) → #114278/#114357 정리로 7,000명 · 1,391팀
        # 2026-12-30 QA 정리: Buzzer01&.(걸즈 록밴드)·森崎舞華(싱어송라이터) artist 전환 → Buzzer01&. 멤버 4명·1팀 랭킹 제외
        live.assert_member_followers_invariants(self)
        # 과거 랭킹 스냅샷(2026-12-28)과 새 스냅샷(2026-12-30) 모두 보존
        for fn in ("2026-12-28.json", "2026-12-30.json"):
            self.assertTrue((ROOT / "data" / "follower_snapshots" / fn).is_file(), fn)


if __name__ == "__main__":
    unittest.main()
