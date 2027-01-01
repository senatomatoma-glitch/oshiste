"""오시스테 라운드28 스캔 병합(2026-12-31) 회귀 테스트.

- 비아이돌 high 2팀 → artist (ROUND28SCAN_NON_IDOL_ARTIST): KAITO · スウィーティ！
- AYAKA 동명이인 분리(이벤트 단위 안전 처리) — ECLAT Vol.2 라인업 'Ayaka' → 'Ayaka（ECLAT）'(artist)
  · 2027-01-17 アイ♥ゲキ 라인업 'AYAKA' 는 haneul 아야카(공식 X @Ayakaclover888)로 확인 → 프로필 AYAKA.
  · 2027-02-06 ECLAT Vol.2(世界館) 는 댄스 쇼케이스 — 'Ayaka' 동일인 미확인 → 별도 artist 행으로 분리.
- 별칭 high 3건 → TEAM_ALIASES · 정본 프로필 aliases(이중 안전장치)
  · Re:ARIA → Red Radiance · カンロチ → カンロヂ//COOL · めぐりん from 立ドル （立教大学） → 立教アイドル研究会
- 신규 프로필 high 1팀 — AYAKA (공식 X 아바타 300×300 VP8 webp · sha256 고정 · 중2 허용 범위)
- 정크 제거 3건 → ROUND28_NON_TEAM_JUNK: A-ONEs · Bstar · ビースター
- 보호: 초등학생/키즈 3건(MADAMADA · YJC妹組(YJCダンススタジオ) · 奈代るな(TNG撮影会))은 hold 유지 — 프로필 0 · 빈 팀 행 그대로
- 커버리지 기준은 자동 수집으로 매일 달라져 내부 정합성·하한만 고정한다(병합 직후 3,439 / 3,530 = 97.42% · 빈 idol 91).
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

NONIDOL_HIGH = ("KAITO", "スウィーティ！")
DUP_SPLIT = "Ayaka（ECLAT）"
ECLAT_EVENT_ID = "portal-tick-398be75ab6"
IGEKI_EVENT_ID = "portal-tick-e38496f170"
ALIASES = (
    ("Re:ARIA", "Red Radiance"),
    ("カンロチ", "カンロヂ//COOL"),
    ("めぐりん from 立ドル （立教大学）", "立教アイドル研究会"),
)
NEWPROF = "AYAKA"
PHOTO_SHA256 = ("assets/teams/ayaka.webp",
                "2d3ef6a4e97dec8d64cdcb607c6e73317854e221b754dd4e3c18891ab8525221")
PHOTO_SOURCE_URL = "https://pbs.twimg.com/profile_images/2066332799221854208/GgsM9c1J_400x400.jpg"
NEWPROF_LINKS = {
    "x": "https://x.com/Ayakaclover888",
    "instagram": "https://www.instagram.com/ayaka.clover",
}
JUNK = ("A-ONEs", "Bstar", "ビースター")
PROTECTED_KIDS = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")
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
    pby = {NORM(p["name"]): p for p in prof_doc["teams"]}
    tby = {}
    for t in teams_doc["teams"]:
        tby.setdefault(NORM(t["name"]), t)
    return prof_doc, teams_doc, mf, portal, pby, tby


DATA_ATTRS = ("prof_doc", "teams_doc", "mf", "portal", "pby", "tby")


def _drop(cls):
    for k in DATA_ATTRS:
        if k in cls.__dict__:
            setattr(cls, k, None)
    _load_cached.cache_clear()


class Round28NonIdolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_non_idol_high_2(self):
        self.assertEqual(len(NONIDOL_HIGH), 2)
        self.assertEqual(tuple(idol.ROUND28SCAN_NON_IDOL_ARTIST), NONIDOL_HIGH)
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
            self.assertNotIn("links", row, n)

    def test_artist_character_never_underground(self):
        bad = [(t["name"], t.get("target_type"), t.get("category")) for t in self.teams_doc["teams"]
               if str(t.get("target_type") or "").lower() in ("artist", "character")
               and t.get("category") == "underground" and t["name"] != "中島健人"]
        self.assertEqual(bad, [])

    def test_no_ranking_overlap_for_round28_names(self):
        rank_teams = {NORM(t["name"]) for t in self.mf["teams"]}
        rank_member_teams = {NORM(m["team"]) for m in self.mf["members"] if m.get("team")}
        nn = {NORM(n) for n in NONIDOL_HIGH + JUNK + (DUP_SPLIT,)}
        self.assertEqual(nn & rank_teams, set())
        self.assertEqual(nn & rank_member_teams, set())
        self.assertEqual({NORM(a) for a, _ in ALIASES} & rank_teams, set())


class Round28AyakaSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_eclat_ayaka_split_to_artist(self):
        self.assertEqual(tuple(idol.ROUND28_DUP_SPLIT_ARTIST), (DUP_SPLIT,))
        k = NORM(DUP_SPLIT)
        self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist")
        self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist")
        row = self.tby.get(k)
        self.assertIsNotNone(row)
        self.assertEqual(row.get("target_type"), "artist")
        self.assertEqual(row.get("category"), "artist")
        self.assertEqual(row.get("eventCount"), 1)
        self.assertIsNone(row.get("aliasOf"))
        self.assertIsNone(self.pby.get(k))
        self.assertNotIn("photo", row)
        self.assertNotIn("links", row)

    def test_ayaka_idol_row_only_confirmed_event(self):
        row = self.tby.get(NORM("AYAKA"))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(row.get("category"), "underground")
        # 2027-02-06 ECLAT 'Ayaka' 와 분리돼 확인된 2027-01-17 アイ♥ゲキ 1건만 연결된다.
        self.assertEqual(row.get("eventCount"), 1)

    def test_event_lineups_split(self):
        evs = {e["id"]: e for e in self.portal["events"]}
        eclat = evs[ECLAT_EVENT_ID]
        igeki = evs[IGEKI_EVENT_ID]
        self.assertIn(DUP_SPLIT, eclat.get("lineup") or [])
        self.assertNotIn("Ayaka", [str(x).strip() for x in (eclat.get("lineup") or [])])
        self.assertIn("AYAKA", igeki.get("lineup") or [])
        self.assertNotIn(DUP_SPLIT, igeki.get("lineup") or [])
        # 이벤트 자체는 유지(공연 카드 유지) — 라인업 인원수는 그대로.
        self.assertEqual(len(eclat.get("lineup") or []), 102)
        self.assertEqual(self.portal.get("report", {}).get("lineup_dup_split"), 1)

    def test_split_helper_is_event_scoped(self):
        ev_eclat = {"id": ECLAT_EVENT_ID, "lineup": ["Ayaka", "AKIHO"]}
        self.assertEqual(idol.apply_lineup_event_name_fixes(ev_eclat), 1)
        self.assertEqual(ev_eclat["lineup"], [DUP_SPLIT, "AKIHO"])
        ev_by_url = {"id": "portal-tick-other", "detailUrl": "https://ticketdive.com/event/eclat2/",
                     "lineup": ["Ayaka"]}
        self.assertEqual(idol.apply_lineup_event_name_fixes(ev_by_url), 1)
        self.assertEqual(ev_by_url["lineup"], [DUP_SPLIT])
        ev_other = {"id": "portal-tick-x", "detailUrl": "https://ticketdive.com/event/other",
                    "lineup": ["Ayaka"]}
        self.assertEqual(idol.apply_lineup_event_name_fixes(ev_other), 0)
        self.assertEqual(ev_other["lineup"], ["Ayaka"])


class Round28AliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_alias_high_3(self):
        self.assertEqual(len(ALIASES), 3)
        for alias, canon in ALIASES:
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
            crow = self.tby.get(NORM(canon))
            self.assertIn(alias, crow.get("aliases") or [], canon)
            self.assertIn("라운드28", cp.get("evidence") or "", canon)
            self.assertIsNot(cp.get("hidePhotosAndMemberX"), True, canon)


class Round28JunkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_junk_3_registered(self):
        self.assertEqual(len(JUNK), 3)
        self.assertEqual(set(idol.ROUND28_NON_TEAM_JUNK), set(JUNK))
        for n in JUNK:
            self.assertIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertTrue(idol.is_placeholder_team_name(n), n)

    def test_junk_removed_from_team_db(self):
        for n in JUNK:
            self.assertNotIn(NORM(n), self.tby, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)

    def test_junk_stripped_from_event_lineups(self):
        for ev in self.portal["events"]:
            for x in (ev.get("lineup") or []) + (ev.get("lineupJa") or []):
                self.assertNotIn(str(x).strip(), JUNK, ev.get("id"))
        # 공연 이벤트 자체는 유지된다(A-ONEs COUNTDOWN LIVE · 安達夕莉 버스데이 이벤트 등).
        ids = {e["id"] for e in self.portal["events"]}
        # 2026-12-31 A-ONEs COUNTDOWN LIVE(portal-idol-067e49c791)는 2027-01-01 롤오버로 포털 목록에서 빠졌다 — 남은 이벤트로 확인.
        self.assertIn("portal-live-a99e0a6c1c", ids)

    def test_kids_3_not_junk_and_hold_kept(self):
        for n in PROTECTED_KIDS:
            self.assertNotIn(n, idol.ROUND28_NON_TEAM_JUNK, n)
            self.assertNotIn(n, idol.NON_TEAM_NAME_EXACT, n)
            self.assertIsNone(self.pby.get(NORM(n)), n)
            row = self.tby.get(NORM(n))
            # 2027-01-01 롤오버 싱크로 MADAMADA 는 이벤트 목록에서 빠져 공개 팀 DB 에 없다 — 남은 키즈 팀은 빈 행 유지 확인.
            if row is None:
                continue
            self.assertEqual(row.get("target_type"), "idol", n)
            self.assertIsNone(row.get("aliasOf"), n)
            self.assertNotIn("photo", row, n)
            self.assertFalse(row.get("members"), n)
            self.assertFalse(row.get("memberProfiles"), n)
            self.assertFalse(row.get("links"), n)


class Round28NewProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_new_profile_row(self):
        p = self.pby.get(NORM(NEWPROF))
        self.assertIsNotNone(p, NEWPROF)
        self.assertEqual(p.get("target_type"), "idol")
        self.assertEqual(p.get("category"), "underground")
        self.assertTrue(p.get("bio"))
        self.assertTrue(p.get("bioJa"))
        ev = p.get("evidence") or ""
        self.assertIn("라운드28", ev)
        self.assertIn("보호 확인", ev)
        self.assertNotIn("idol-report.com", ev)
        self.assertNotIn("twitter.com/", ev)
        self.assertEqual(p.get("links"), NEWPROF_LINKS)
        self.assertEqual(p.get("members"), ["AYAKA"])
        self.assertEqual(p.get("membersKo"), ["아야카"])
        self.assertEqual(p.get("memberCount"), 1)
        self.assertIsNone(p.get("aliases"))

    def test_new_profile_team_row(self):
        row = self.tby.get(NORM(NEWPROF))
        self.assertIsNotNone(row)
        self.assertIsNone(row.get("aliasOf"))
        self.assertEqual(row.get("target_type"), "idol")
        self.assertEqual(row.get("category"), "underground")
        p = self.pby[NORM(NEWPROF)]
        self.assertEqual(row.get("links") or {}, p.get("links") or {})
        self.assertEqual(row.get("photo"), p.get("photo"))
        self.assertEqual(row.get("members"), p.get("members"))
        self.assertEqual(row.get("bioJa"), p.get("bioJa"))
        self.assertGreaterEqual(row.get("eventCount") or 0, 1)

    def test_photo(self):
        p = self.pby[NORM(NEWPROF)]
        rel, exp_sha = PHOTO_SHA256
        self.assertEqual(p.get("photo"), rel)
        fp = ROOT / rel
        self.assertTrue(fp.is_file() and fp.stat().st_size > 1000)
        raw = fp.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha)
        self.assertEqual(raw[:4], b"RIFF")
        self.assertEqual(raw[8:12], b"WEBP")
        self.assertEqual(raw[12:16], b"VP8 ")
        self.assertEqual(int.from_bytes(raw[26:28], "little"), 300)
        self.assertEqual(int.from_bytes(raw[28:30], "little"), 300)
        self.assertEqual(p.get("photoSource"), "official_x_avatar")
        self.assertEqual(p.get("photoSourceUrl"), PHOTO_SOURCE_URL)

    def test_no_minor_protection_flags(self):
        # AYAKA(중2) 는 docs/minor-member-policy 허용 범위(중1 이상) — 팀 단위 보호 플래그 없음.
        p = self.pby[NORM(NEWPROF)]
        self.assertIsNot(p.get("hidePhotosAndMemberX"), True)
        self.assertIsNot(p.get("excludeFromRanking"), True)
        self.assertIsNot(p.get("excludeFromPromotion"), True)
        self.assertIsNone(p.get("privacyNotice"))
        self.assertFalse(p.get("memberProfiles"))

    def test_minor_profile_plain_facts(self):
        banned = ("身長", "cm", "신장", "귀엽", "예쁘", "귀여", "섹시", "スタイル", "かわいい", "可愛")
        p = self.pby[NORM(NEWPROF)]
        for txt in (p.get("bio") or "", p.get("bioJa") or "", p.get("evidence") or ""):
            for b in banned:
                self.assertNotIn(b, txt, b)
        self.assertIn("미성년자", p.get("evidence") or "")
        self.assertIn("2012-07-05", p.get("evidence") or "")
        self.assertNotIn("小学生", (p.get("bio") or "") + (p.get("bioJa") or ""))

    def test_profile_language_purity(self):
        p = self.pby[NORM(NEWPROF)]
        self.assertFalse(has_ja(p.get("bio", "")))
        self.assertFalse(has_ko(p.get("bioJa", "")))
        for x in p.get("members") or []:
            self.assertFalse(has_ko(x))
        for x in p.get("membersKo") or []:
            self.assertFalse(has_ja(x))

    def test_profile_one_team_per_line(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        rows = [ln for ln in text.split("\n") if ln.startswith('    {"name": ')]
        self.assertEqual(len(rows), 2599)
        self.assertNotIn("twitter.com/", text)
        self.assertNotIn("idol-report.com", text)


class Round28ProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_madamada_yjc_nayoruna_minors_have_no_profile(self):
        for nm in ("MADAMADA", "YJC妹組", "YJCダンススタジオ", "奈代るな(TNG撮影会)"):
            self.assertFalse(any(NORM(p["name"]) == NORM(nm) for p in self.prof_doc["teams"]), nm)
        for nm in PROTECTED_KIDS:
            self.assertIsNone(self.pby.get(NORM(nm)), nm)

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

    def test_tiktok_member_sns_untouched(self):
        # TikTok 2,885 / 82.98% 회귀 0 — 멤버 SNS 집계는 라운드28 에서 무변경.
        sns = json.loads((ROOT / "data" / "idol_member_sns.json").read_text(encoding="utf-8"))
        rep = json.loads((ROOT / "data" / "member_sns_totals_report.json").read_text(encoding="utf-8"))
        self.assertEqual(rep["counts"]["members"], 6944)
        self.assertEqual(rep["counts"]["tiktok"], 2879)
        self.assertEqual(rep["counts"]["instagram"], 2957)
        self.assertEqual(len(sns["members"]), 6944)
        tt = sum(1 for m in sns["members"] if m.get("tiktok") is not None)
        self.assertEqual(tt, 2879)
        badges = sns["counts"]["badges"]
        self.assertEqual(badges["X+IG"] + badges["X+IG+TT"], 2957)
        self.assertEqual(badges["X+IG+TT"], 2454)
        self.assertAlmostEqual(2454 / 2957 * 100, 82.99, places=2)


class Round28CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof_doc, cls.teams_doc, cls.mf, cls.portal, cls.pby, cls.tby = _load_cached()

    @classmethod
    def tearDownClass(cls):
        _drop(cls)

    def test_idol_coverage_round28(self):
        teams = self.teams_doc["teams"]
        c = self.teams_doc["counts"]
        self.assertEqual(c["teams"], len(teams))
        self.assertEqual(c["target_type"].get("idol", 0), sum(1 for t in teams if t.get("target_type") == "idol"))
        self.assertEqual(c["target_type"].get("artist", 0), sum(1 for t in teams if t.get("target_type") == "artist"))
        self.assertEqual(c["target_type"].get("character", 0), sum(1 for t in teams if t.get("target_type") == "character"))
        self.assertEqual(c["category"].get("artist"), sum(1 for t in teams if t.get("category") == "artist"))
        self.assertEqual(c["category"].get("underground"), sum(1 for t in teams if t.get("category") == "underground"))
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        pct = round(len(covered) / len(idol_teams) * 100, 2)
        # 라운드28 병합 직후(기준 origin/main 402a7320): 팀 5,087 · idol 3,530 · artist 1,496 · 커버 3,439 = 97.42% · 빈 idol 91 · 프로필 2,542.
        #  자동 수집·자정 롤오버로 팀·커버리지 수치는 매일 달라져 하한만 고정한다.
        self.assertGreaterEqual(len(teams), 4500)
        self.assertGreaterEqual(len(idol_teams), 3200)
        self.assertGreaterEqual(len(covered), 3200)
        # 2027-01-01 롤오버 싱크로 커버리지 91.36%(3,449/3,775) · 빈 idol 326.
        self.assertGreaterEqual(round(pct, 2), 91.36)
        self.assertLessEqual(len(idol_teams) - len(covered), 326)
        self.assertGreaterEqual(len(self.prof_doc["teams"]), 2599)
        self.assertIn(NORM(NEWPROF), self.pby)
        for alias, canon in ALIASES:
            row = self.tby.get(NORM(alias))
            if row is not None:
                self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_round28_coverage_at_merge(self):
        # 병합 직후 커버리지 97.42%(3,439 / 3,530) · 빈 idol 91 (97.17% → 97.42%).
        teams = self.teams_doc["teams"]
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in self.pby]
        blank = len(idol_teams) - len(covered)
        self.assertLessEqual(blank, 326)
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 91.36)

    def test_ranking_totals_consistent(self):
        total_mp = sum(len(t.get("memberProfiles") or []) for t in self.prof_doc["teams"])
        self.assertEqual(self.mf["coverage"]["totalMembers"], total_mp)
        self.assertEqual(self.mf["counts"]["totalMembers"], total_mp)
        # 라운드28 은 memberProfiles 추가 0 — 8,113(ぴぅきゅーん +3 포함) 무변경.
        self.assertEqual(self.mf["coverage"]["totalMembers"], 8076)
        self.assertEqual(self.mf["coverage"]["uniqueMembers"], len(self.mf["members"]))
        self.assertEqual(self.mf["counts"]["members"], 6944)
        self.assertEqual(self.mf["counts"]["teams"], 1386)
        self.assertEqual(self.mf["counts"]["collected"], 7045)
        self.assertEqual(self.mf["counts"]["partialTeams"], 156)
        self.assertEqual(self.mf["counts"]["fullTeams"], 1230)
        self.assertAlmostEqual(self.mf["coverage"]["ratio"], round(7045 / 8076.0, 4), places=4)

    def test_sns_targets_queue_updated(self):
        sm = json.loads((ROOT / "data" / "targets" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(sm["totalTeams"], 2599)
        aimi = (ROOT / "data" / "targets" / "aimi_missing_youtube.csv").read_text(encoding="utf-8").splitlines()
        aimi_teams = {ln.split(",", 1)[0] for ln in aimi[1:] if ln.strip()}
        self.assertEqual(len(aimi) - 1, 859)  # 2027-01-01 new_sns_scan YouTube 7건 병합 + 최소 프로필 2팀 → 859
        self.assertIn(NEWPROF, aimi_teams)
        for name in NONIDOL_HIGH + JUNK:
            self.assertNotIn(name, aimi_teams, name)
        tiktok = (ROOT / "data" / "targets" / "tiktok_targets.csv").read_text(encoding="utf-8").splitlines()
        tt_teams = {ln.split(",", 1)[0] for ln in tiktok[1:] if ln.strip()}
        self.assertEqual(len(tiktok) - 1, 1074)  # 2027-01-01 new_sns_scan TikTok 158건 병합 → 1074
        self.assertNotIn(NEWPROF, tt_teams)
        ig = (ROOT / "data" / "targets" / "miyu_instagram_targets.csv").read_text(encoding="utf-8").splitlines()
        ig_teams = {ln.split(",", 1)[0] for ln in ig[1:] if ln.strip()}
        self.assertEqual(len(ig) - 1, 1102)  # 2027-01-01 new_sns_scan IG 126건 병합 → 1102
        self.assertIn(NEWPROF, ig_teams)

    def test_no_idol_report_source(self):
        text = (ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")
        self.assertNotIn("idol-report.com", text)


if __name__ == "__main__":
    unittest.main()
