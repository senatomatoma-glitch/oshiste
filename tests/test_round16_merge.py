"""오시스테 라운드16 스캔 병합(2026-12-30) 회귀 테스트.

- 비아이돌 high 7팀(3클러스터 · 전원 밴드) → artist (target_type·category, artist+underground 금지 가드)
- 신규 프로필 high 17팀 — 대학 아이돌 코피댄스 서클 10 · 그룹/유닛 7 — 공식 사진 17장(300×300 VP8 webp)
  · ベッド･イン 은 UtaTen 공식 아티스트 이미지(utaten_artist_image), 나머지 16팀은 공식 X 아바타(unavatar)
  · 대학 서클 10 + AEN 은 members 비움 · 멤버 개인 X/사진(memberProfiles) 은 17팀 모두 없음
  · AEN 은 K-POP 랭킹 제외 가드(excludeFromRanking=true)
- 정크 safeRemove 1건 — 'wish me luck'(컴필 시리즈명 오분리) 제거 + 재유입 방지 가드(ROUND16_NON_TEAM_JUNK)
- 커버리지 3,286 / 3,744 = 87.77% (빈 idol 458) · 팀 5,122 · 프로필 2,361
- 보호: 과거 스냅샷 2026-12-28.json·2026-12-30.json 무변경 · 天神娘·BABY HEART·EBiDAN NEXT·ハロプロ研修生 설정 무변경 ·
  9時間1500円 0건 · SNS 링크 238건(ae3a2ad3) 보존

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

NONIDOL = (
    "Aporath", "LAST SCREAM DAYZ", "SUBLIMINALS", "THE MAYTH", "WONT", "ixSCREAM CORPSE", "スランプガール",
)
UNIVERSITY = (
    "Snow Milk (K大学)", "ars puella (大阪芸術大学)", "おとめ座のスピカ (武庫川女子大学)",
    "やっぱりまかろん。 (同志社大学)", "恋するPrimel (K大学)", "星空パレット (関西学院大学)",
    "さよならモラトリアム （慶應義塾大学）", "夏目坂46(ユニドル)", "ももキュン☆ （早稲田大学）", "立教アイドル研究会",
)
GROUPS = (
    "ベッド･イン", "AEN", "QUIN ARIA", "a-plan。", "雷華ｰRAIKAｰ", "Not Secured,Loose Ends", "ミライノカケラ",
)
NEWPROF = UNIVERSITY + GROUPS
MAJOR_NEW = ("ベッド･イン", "AEN")
NEWPROF_MEMBERS = {
    "ベッド･イン": ["益子寺かおり", "中尊寺まい"],
    "QUIN ARIA": ["相沢梨紗", "天音みほ", "上花楓裏", "星咲花那", "松岡ななせ"],
    "a-plan。": ["もぐゆうか", "ゆらゆらら"],
    "雷華ｰRAIKAｰ": ["蒼唯あやね", "愛海よしの", "姫乃まりん", "氷針れい"],
    "Not Secured,Loose Ends": ["メイユイメイ", "秘我未也ゆちおみ", "楪おうひ", "如月愛海"],
    "ミライノカケラ": ["緋影アリス", "紫咲みゆ", "水雫瀬 ちなみ"],
}
JUNK = "wish me luck"
SNAPSHOT_SHA256 = {
    "2026-12-28.json": "5c603333bbac1c4cc13420ff715954a78519b01a9b78afdb207bd5e4c18d4490",
    "2026-12-30.json": "2a85b5bb6d4dfda00d8afe1a33eacf55602def7b0b4f2310e2f1e35b5c0d7685",
}
HOLD_NEW = (
    "うたた寝シスギタ byりかち・あんず", "Fuuma＋Sho-ta", "haneul (Ayaka＋みれい)", "みれい+早乙女ゆめ",
    "めゆ×とわねこコラボステージ", "Shin&Minato", "YJC妹組(YJCダンススタジオ)",
)
# 2026-12-30 라운드17 스캔에서 NEW♡ME (大阪経済大学) · LUMiNOX 는 공식 X 확인으로 high 승격 → 프로필 신설(라운드17).
# 2026-12-30 라운드19 스캔: 谷口慶介 (Playwright) 는 Playwright 레이블 디렉터(음악 프로듀서·DJ)로 확인돼 비아이돌 high → artist 승격.
# 2026-12-30 라운드20 스캔: ailly 는 공식 X·공식 사이트·2nd EP「ailly2」 발매기념 이벤트 확인으로 high 승격 → 프로필 신설(라운드20).
# 2026-12-31 라운드23 스캔: ゆぼくん(DJ Leeway) 은 『音喜利』 출연표기·X @yubokun(oembed 200) 「(株)トイプラ取締役 / Leeway 代表 / アイドル運営·イベント制作」로
# 비아이돌(DJ·아이돌 프로듀서) high 승격 → artist. 남은 medium 만 미반영으로 남긴다.
MEDIUM_NEW = ("せちかえ", "フェアリーブーケ")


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


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "planner", "portal", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round16NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_artist_7(self):
        self.assertEqual(len(NONIDOL), 7)
        self.assertEqual(len({NORM(n) for n in NONIDOL}), 7)
        self.assertEqual(tuple(idol.ROUND16_NON_IDOL_ARTIST), NONIDOL)
        for n in NONIDOL:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.tby.get(k)
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("target_type"), "artist", n)
            self.assertEqual(row.get("category"), "artist", n)
            self.assertIsNone(row.get("aliasOf"), n)

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        rank_member_names = {NORM(m["name"]) for m in self.mf["members"] if m.get("name")}
        nn = {NORM(n) for n in NONIDOL + NEWPROF}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual(nn & rank_member_names, set())
        for n in NONIDOL + NEWPROF:
            self.assertFalse(any(NORM(m.get("team") or "") == NORM(n) for m in self.mf["members"]), n)

    def test_medium_hold_not_reflected(self):
        # hold·medium 신규는 이번에도 반영하지 않는다 — 프로필 없음 · artist 전환 없음(팀 행은 blank idol 로 남는다).
        for n in HOLD_NEW + MEDIUM_NEW:
            self.assertIsNone(self.pby.get(NORM(n)), n)
            self.assertNotEqual(idol.TEAM_TARGET_OVERRIDES.get(NORM(n)), "artist", n)
            row = self.tby.get(NORM(n))
            if row is not None:
                self.assertNotEqual(row.get("target_type"), "artist", n)


class Round16JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_guard_registered(self):
        self.assertIn(JUNK, idol.ROUND16_NON_TEAM_JUNK)
        self.assertIn(JUNK, idol.NON_TEAM_NAME_EXACT)
        self.assertTrue(idol.is_placeholder_team_name(JUNK))

    def test_wish_me_luck_removed(self):
        self.assertIsNone(self.tby.get(NORM(JUNK)))
        self.assertIsNone(self.pby.get(NORM(JUNK)))
        names = {t["name"] for t in self.teams_doc["teams"]}
        self.assertNotIn(JUNK, {n.lower() for n in names})
        # 컴필 시리즈명 안의 공연 제목(wish me luck4)은 실제 공연·검색어에 남는다 — 과삭제 0.
        self.assertTrue(any("wish me luck4" in json.dumps(e, ensure_ascii=False).lower() for e in self.portal))

    def test_event_kept_without_junk_lineup(self):
        # 원천 포털 캐시(portal events)에는 원문 lineup 이 남지만(라운드14 Drawry 전례와 동일),
        # 합쳐진 계획(planner) 이벤트·팀 DB·출연 칩에서는 빠진다. 공연 이벤트 자체는 유지.
        ev = [e for e in self.portal if e.get("id") == "portal-towe-2ebed45683"]
        self.assertEqual(len(ev), 1)
        matched = [e for e in self.planner if "wish me luck4" in json.dumps(e, ensure_ascii=False).lower()]
        self.assertTrue(matched, "wish me luck4 이벤트가 planner 에서 사라졌다")
        for e in self.planner:
            for key in ("lineup", "lineupJa"):
                for x in e.get(key) or []:
                    self.assertNotEqual(str(x).strip().lower(), JUNK, e.get("title"))

    def test_chunk_html_has_no_junk_chip(self):
        chunks = sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json"))
        self.assertGreater(len(chunks), 0)
        hits = 0
        for fp in chunks:
            html = json.loads(fp.read_text(encoding="utf-8"))["html"]
            for h in html:
                hits += h.lower().count('data-team="%s"' % JUNK)
        self.assertEqual(hits, 0)


class Round16NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_17_profiles_rows_and_photos(self):
        self.assertEqual(len(NEWPROF), 17)
        for name in NEWPROF:
            p = self.pby.get(NORM(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("target_type"), "idol", name)
            self.assertEqual(p.get("category"), "major" if name in MAJOR_NEW else "underground", name)
            self.assertTrue(p.get("bio"), name)
            self.assertTrue(p.get("bioJa"), name)
            self.assertTrue(p.get("evidence"), name)
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(ベッド･イン 등)은 팀 행이 빠질 수 있다 — 프로필·사진은 그대로 확인.
                fp = ROOT / p["photo"]
                self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
                links = p.get("links") or {}
                self.assertTrue(links.get("x", "").startswith("https://x.com/"), name)
                continue
            self.assertEqual(row.get("target_type"), "idol", name)
            self.assertEqual(row.get("category"), p.get("category"), name)
            self.assertIsNone(row.get("aliasOf"), name)
            self.assertTrue(str(p.get("photo") or "").startswith("assets/teams/"), name)
            self.assertEqual(row.get("photo"), p.get("photo"), name)
            fp = ROOT / p["photo"]
            self.assertTrue(fp.is_file() and fp.stat().st_size > 1000, name)
            links = p.get("links") or {}
            # 팀 DB 링크는 프로필 링크에 그대로 보존된다. 프로필에는 2026-12-30 SNS 발굴 반영으로
            # 빈칸(kind)이 더해질 수 있어(예: Snow Milk (K大学) instagram·tiktok) 부분집합 관계로 확인한다.
            for k, u in (row.get("links") or {}).items():
                self.assertEqual(links.get(k), u, (name, k))
            self.assertTrue(links.get("x", "").startswith("https://x.com/"), name)
            for url in links.values():
                self.assertTrue(str(url).startswith("https://"), (name, url))

    def test_photo_sources(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            if name == "ベッド･イン":
                # unavatar.io/x 는 X 기본 안내 이미지(1202×634)를 돌려줘 사용하지 않는다 → UtaTen 공식 아티스트 이미지.
                self.assertEqual(p.get("photoSource"), "utaten_artist_image", name)
                self.assertEqual(p.get("photoSourceUrl"),
                                 "https://cdn.utaten.com/uploads/images/artist/11664/image.jpeg", name)
            else:
                self.assertEqual(p.get("photoSource"), "official_x_avatar", name)
                self.assertTrue(str(p.get("photoSourceUrl")).startswith("https://unavatar.io/x/"), name)

    def test_photos_are_300_square_webp(self):
        photos = []
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            fp = ROOT / p["photo"]
            raw = fp.read_bytes()
            self.assertTrue(raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", p["photo"])
            self.assertEqual(raw[12:16], b"VP8 ", p["photo"])
            self.assertEqual(int.from_bytes(raw[26:28], "little"), 300, p["photo"])
            self.assertEqual(int.from_bytes(raw[28:30], "little"), 300, p["photo"])
            photos.append(p["photo"])
        self.assertEqual(len(set(photos)), 17)

    def test_members_and_no_member_profiles(self):
        for name in UNIVERSITY + ("AEN",):
            p = self.pby[NORM(name)]
            self.assertFalse(p.get("members"), name)
            self.assertIsNone(p.get("memberCount"), name)
        for name, members in NEWPROF_MEMBERS.items():
            p = self.pby[NORM(name)]
            self.assertEqual(p.get("members"), members, name)
            self.assertEqual(p.get("memberCount"), len(members), name)
            row = self.tby.get(NORM(name))
            if row is not None:
                self.assertEqual(row.get("members"), members, name)
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(p.get("memberProfiles"), name)
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀은 팀 행이 빠질 수 있다 — 프로필은 그대로 확인.
                continue
            self.assertIsNone(row.get("memberProfiles"), name)
            self.assertIsNone(row.get("hidePhotosAndMemberX"), name)

    def test_aen_kpop_ranking_guard(self):
        p = self.pby[NORM("AEN")]
        self.assertIs(p.get("excludeFromRanking"), True)
        self.assertIs(self.tby[NORM("AEN")].get("excludeFromRanking"), True)

    def test_profile_language_purity(self):
        for name in NEWPROF:
            p = self.pby[NORM(name)]
            self.assertFalse(has_ja(p.get("bio", "")), (name, "bio"))
            self.assertFalse(has_ko(p.get("bioJa", "")), (name, "bioJa"))
            for x in p.get("members") or []:
                self.assertFalse(has_ko(x), (name, x))

    def test_links_and_base(self):
        self.assertEqual(self.tby[NORM("QUIN ARIA")].get("links"),
                         {"x": "https://x.com/Quinaria05", "official": "https://quin-aria.com/"})
        self.assertEqual(self.tby[NORM("AEN")].get("links"),
                         {"x": "https://x.com/AEN_offcl", "official": "https://aen-official.jp/"})
        # 공식 사이트가 http 뿐인 NSLE · 위키/티켓 페이지만 있는 a-plan。 는 공식 사이트 없음.
        # 2026-12-31 아이미 YouTube 배치4로 NSLE 에만 youtube 가 더해졌다(@NotSecuredLooseEnds 채널 · 7,990명).
        self.assertEqual(list(self.tby[NORM("Not Secured,Loose Ends")].get("links") or {}), ["x", "youtube"])
        self.assertEqual(list(self.tby[NORM("a-plan。")].get("links") or {}), ["x"])
        # ミライノカケラ 는 2026-12-30 SNS 링크 발굴로 tiktok 이 더해졌고, 공식 사이트는 여전히 없다.
        mirai_links = self.tby[NORM("ミライノカケラ")].get("links") or {}
        self.assertEqual(mirai_links.get("x"), "https://x.com/MirainoKakeraJP")
        self.assertEqual(mirai_links.get("tiktok"), "https://www.tiktok.com/@mirainokakera_jp")
        self.assertNotIn("official", mirai_links)
        self.assertEqual(self.tby[NORM("雷華ｰRAIKAｰ")].get("links"),
                         {"x": "https://x.com/_RAIKA_official", "link": "https://lit.link/en/raika_official"})
        # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(ベッド･イン)은 팀 행이 빠졌을 수 있다 — 행이 있으면 확인하고,
        # 없으면 프로필의 base 로 대신 확인한다.
        bed = self.tby.get(NORM("ベッド･イン"))
        if bed is not None:
            self.assertEqual(bed.get("base"), "東京")
        else:
            self.assertEqual(self.pby[NORM("ベッド･イン")].get("base"), "東京")
        self.assertEqual(self.tby[NORM("雷華ｰRAIKAｰ")].get("base"), "大阪")
        self.assertIsNone(self.tby[NORM("AEN")].get("base"))
        self.assertIsNone(self.tby[NORM("Not Secured,Loose Ends")].get("base"))
        # 프로필 JSON 에 'twitter.com/' 문자열 0 (x.com 으로 정규화 — test_oshiste_ranking 가드).
        self.assertNotIn("twitter.com/", (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2599)


class Round16CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (cls.prof_doc, cls.teams_doc, cls.mf, cls.planner, cls.portal,
         cls.pby, cls.tby) = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round16(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드16 병합 후(기준 origin/main ae3a2ad3 자동싱크 뒤) 3,286 / 3,744 = 87.77% · 빈 idol 458 · 팀 5,122.
        # 라운드17 병합 후(기준 origin/main 247fb7a8): 3,331 / 3,736 = 89.16% · 빈 idol 405 · 팀 5,122 · artist 1,325 · 프로필 2,395.
        # 2026-12-30 SUNNY CIRCLE 프로필 정리 뒤 자동싱크로 공연·팀이 계속 늘고 줄어(팀 5,135 · idol 3,749 · 커버 3,330 = 88.82% ·
        #  빈 idol 419) — 이 수치들은 자동 수집에 따라 매일 달라지므로 **하한**만 고정하고, 라운드가 만든 값(프로필 수·별칭 정의)은 그대로 정확히 본다.
        self.assertGreaterEqual(len(teams), 4500)  # (자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정 — 2026-12-31)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 2800)
        self.assertGreaterEqual(round(pct, 2), 85.0)
        self.assertLessEqual(len(idol_teams) - len(covered), 800)
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("major"), sum(1 for t in teams if t.get("category") == "major"))
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)
        for name in NEWPROF:
            row = self.tby.get(NORM(name))
            if row is None:
                # 2026-12-31 자정 롤오버로 12/30 단발 공연 팀(ベッド･イン 등)은 팀 행이 빠질 수 있다 — 프로필은 보존.
                self.assertIn(NORM(name), self.pby, name)
                continue
            self.assertTrue(row.get("aliasOf") or NORM(name) in self.pby, name)
        names = {t["name"] for t in teams}
        self.assertNotIn(JUNK, {n.lower() for n in names})

    def test_ranking_untouched(self):
        self.assertEqual(self.mf["counts"]["members"], 6944)
        self.assertEqual(self.mf["counts"]["teams"], 1386)
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8076)
        self.assertEqual(self.mf["tierCounts"], {"membersMajor": 555, "membersUnderground": 6389,
                                                 "teamsMajor": 59, "teamsUnderground": 1327})
        self.assertEqual([m for m in self.mf["members"] if m.get("category") is None], [])
        self.assertEqual([t for t in self.mf["teams"] if t.get("category") is None], [])

    def test_protected_items_preserved(self):
        # 과거 스냅샷 2종 무변경(sha256 동일)
        for fn, exp in SNAPSHOT_SHA256.items():
            fp = ROOT / "data" / "follower_snapshots" / fn
            self.assertTrue(fp.is_file(), fn)
            self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest(), exp, fn)
        # 초등학생 보호 규칙(天神娘·BABY HEART) 유지
        for nm in ("天神娘", "BABY HEART"):
            p = self.pby.get(NORM(nm))
            self.assertIsNotNone(p, nm)
            self.assertIs(p.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(p.get("excludeFromPromotion"), True, nm)
            self.assertIs(p.get("excludeFromRanking"), True, nm)
            row = self.tby.get(NORM(nm))
            self.assertIs(row.get("hidePhotosAndMemberX"), True, nm)
            self.assertIs(row.get("excludeFromPromotion"), True, nm)
        # EBiDAN NEXT · ハロプロ研修生 — 설정 무변경(팀 단위 플래그 없음 · 초등학생 멤버 개인 excludeFromRanking 유지)
        ebidan = self.pby.get(NORM("EBiDAN NEXT"))
        self.assertEqual(ebidan.get("category"), "major")
        self.assertIsNot(ebidan.get("excludeFromRanking"), True)
        self.assertEqual(sum(1 for m in ebidan.get("memberProfiles") or [] if m.get("excludeFromRanking") is True), 22)
        hello = self.pby.get(NORM("ハロプロ研修生"))
        self.assertEqual(hello.get("category"), "major")
        self.assertIsNot(hello.get("excludeFromRanking"), True)
        self.assertEqual(sum(1 for m in hello.get("memberProfiles") or [] if m.get("excludeFromRanking") is True), 10)
        # 9時間1500円 제외 가드 유지
        self.assertIn("9時間1500円", idol.EXCLUDED_TEAM_NAMES)
        self.assertNotIn("9時間1500円", {t["name"] for t in self.teams_doc["teams"]})
        self.assertIsNone(self.pby.get(NORM("9時間1500円")))
        # Atelier Palette 정상 21명 유지
        ap = self.pby[NORM("Atelier Palette")]
        self.assertEqual(len(ap.get("members") or []), 21)
        self.assertEqual(ap.get("memberCount"), 21)


if __name__ == "__main__":
    unittest.main()
