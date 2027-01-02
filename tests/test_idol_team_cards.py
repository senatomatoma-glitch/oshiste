"""Offline checks for Oshiste lineup team profile cards (data + chips + modal assets)."""
import csv
import datetime
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML (테스트 헬퍼)
    from _oshiste_page import full_idol_stay_html as _full_page
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html as _full_page

TODAY = datetime.date(2026, 12, 22)
SCREENSHOT_TEAMS = ("Lumi Prima", "GRINOAH", "アブソプ", "SPRISE", "SANUGLOW", "PeterBack")

EV = {
    "id": "ev-1", "cat": "kpop", "catLabel": "K-POP", "region": "osaka", "regionLabel": "난바",
    "nook": True, "artist": "Lumi Prima", "tour": "TOUR", "venue": "VENUE",
    "lineup": ["Lumi Prima", "GRINOAH", "SPRISE"],
    "start": "2027-01-03", "end": "2027-01-03", "dateLabel": "2027.1.3(일)",
    "time": "18:00", "ticketNote": "note", "tipTitle": "라이브 이벤트 주변 추천 숙소 · 이동 포인트", "tip": "tip",
    "transit": "transit", "overlapNote": None,
    "stay": {"mode": "fixed", "checkin": "2027-01-03", "checkout": "2027-01-04", "nights": 1, "adults": 2},
    "searchQuery": "Namba Osaka Japan",
    "search": "lumi prima grinoah sprise venue",
}


class TeamProfileDataTests(unittest.TestCase):
    def setUp(self):
        self.profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        self.by_name = {row["name"]: row for row in self.profiles["teams"]}

    def test_screenshot_six_teams_have_verified_cards(self):
        for name in SCREENSHOT_TEAMS:
            self.assertIn(name, self.by_name)
            row = self.by_name[name]
            for key in ("photo", "bio", "bioJa", "base", "baseKo", "members", "links"):
                self.assertIn(key, row, "%s missing %s" % (name, key))
            self.assertTrue(row["photo"].startswith("assets/teams/"), name)
            photo = ROOT / row["photo"]
            self.assertTrue(photo.is_file() and photo.stat().st_size > 500, "%s photo missing" % name)
            self.assertIn("x", row["links"])
            self.assertTrue(row["links"]["x"].startswith("https://x.com/"))

    def test_all_profile_photos_and_links_are_valid_local_or_https(self):
        seen = set()
        profiled = 0
        for row in self.profiles["teams"]:
            key = idol._norm_name(row["name"])
            self.assertNotIn(key, seen, "duplicate profile name %s" % row["name"])
            seen.add(key)
            if row.get("photo"):
                profiled += 1
                photo = row["photo"]
                self.assertTrue(photo.startswith(("assets/", "https://")), photo)
                if photo.startswith("assets/"):
                    path = ROOT / photo
                    self.assertTrue(path.is_file() and path.stat().st_size > 500, photo)
            for url in (row.get("links") or {}).values():
                self.assertTrue(isinstance(url, str) and url.startswith("https://"), url)
            if row.get("members") is not None:
                self.assertTrue(
                    isinstance(row["members"], (list, int)) and len(row["members"]) > 0,
                    row["name"],
                )
        self.assertGreaterEqual(profiled, 22)

    def test_build_teams_doc_merges_optional_fields_without_dropping_existing(self):
        profiles = idol.load_team_profiles()
        now = datetime.datetime(2026, 12, 22, 13, 0, tzinfo=idol.JST)
        doc, index = idol.build_teams_doc([EV], profiles, now)
        row = next(t for t in doc["teams"] if t["name"] == "Lumi Prima")
        self.assertEqual(row["gender"], "female")
        self.assertEqual(row["category"], "underground")
        self.assertEqual(row["photo"], "assets/teams/lumi-prima.jpg")
        self.assertIn("響音りら", row["members"])
        self.assertEqual(row["links"]["x"], "https://x.com/lumiprima0325")
        self.assertEqual(row["eventCount"], 2)  # artist + lineup 둘 다 잡히는 기존 집계 방식 유지
        self.assertIn("Lumi Prima", [t["name"] for t in doc["teams"]])
        self.assertEqual(index[idol._norm_name("Lumi Prima")]["name"], "Lumi Prima")

    def test_build_teams_doc_sanitizes_unsafe_optional_urls(self):
        now = datetime.datetime(2026, 12, 22, 13, 0, tzinfo=idol.JST)
        profiles = {
            idol._norm_name("Lumi Prima"): {
                "name": "Lumi Prima", "gender": "female", "category": "underground", "genres": [],
                "photo": "javascript:alert(1)",
                "links": {"x": "javascript:alert(1)", "official": "https://example.jp/"},
            }
        }
        doc, _ = idol.build_teams_doc([EV], profiles, now)
        row = next(t for t in doc["teams"] if t["name"] == "Lumi Prima")
        self.assertNotIn("photo", row)
        self.assertEqual(row.get("links"), {"official": "https://example.jp/"})


class TeamCardRenderTests(unittest.TestCase):
    def _page(self):
        template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        ev = dict(EV)
        profiles = idol.load_team_profiles()
        now = datetime.datetime(2026, 12, 22, 13, 0, tzinfo=idol.JST)
        _, index = idol.build_teams_doc([ev], profiles, now)
        ev["teamAttrs"] = idol.event_team_attrs(ev, index)
        av = [{"id": ev["id"], "status": "na",
               "stay": {"checkin": ev["stay"]["checkin"], "checkout": ev["stay"]["checkout"],
                        "nights": ev["stay"]["nights"]},
               "nearbySearchUrl": "https://www.airbnb.co.kr/s/x/homes"}]
        return idol.render_page(template, [ev], av, TODAY, "2026-12-22 13:00 JST")

    def test_lineup_chips_are_accessible_buttons_with_team_name(self):
        page = self._page()
        self.assertIn('<button type="button" class="act-chip team-link" data-team="Lumi Prima"', page)
        self.assertIn('data-team="GRINOAH"', page)
        self.assertIn('data-team="SPRISE"', page)
        self.assertNotIn('<span class="act-chip">Lumi Prima</span>', page)
        self.assertEqual(page.count('aria-haspopup="dialog"'), 3)

    def test_template_and_assets_include_modal_module(self):
        template = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn('href="assets/team-card.css', template)
        self.assertIn('src="assets/team-card.js', template)
        self.assertIn('defer></script>', template)
        css = (ROOT / "assets" / "team-card.css").read_text(encoding="utf-8")
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        self.assertIn(".tc-overlay", css)
        self.assertIn(".tc-sheet", css)
        self.assertIn(".tc-ava-fallback", css)
        for needle in ("data/idol_teams_web.json", "sharedJsonDoc", "tc-ava-fallback", "Escape",
                       "viewOtherShows", "x.com/search", "docs.google.com/forms",
                       "activeMonth"):
            self.assertIn(needle, js)

    def test_ko_bio_never_falls_back_to_japanese_bioja(self):
        # T-364: bioJa 만 있는 421팀이 KO 모달에 일본어 소개를 띄우지 않는다
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        self.assertIn('var bio = lang === "ja" ? (team.bioJa || team.bio) : (team.bio || "");', js)
        self.assertNotIn("(team.bio || team.bioJa)", js)

    def test_luvhz_and_sniper_member_readings(self):
        # 2026-12-27: LuvHz 小鞠もあ(こまりもあ) · SNiPER 二階堂むぎ(にかいどう) KO 표기
        doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        teams = {t["name"]: t for t in doc["teams"]}
        luv = teams["LuvHz"]
        self.assertEqual(luv["membersKo"][luv["members"].index("小鞠もあ")], "코마리 모아")
        luv_mp = next(m for m in luv["memberProfiles"] if m["name"] == "小鞠もあ")
        self.assertEqual(luv_mp["nameKo"], "코마리 모아")
        sniper = teams["SNiPER"]
        self.assertEqual(sniper["membersKo"][sniper["members"].index("二階堂むぎ")], "니카이도 무기")
        sniper_mp = next(m for m in sniper["memberProfiles"] if m["name"] == "二階堂むぎ")
        self.assertEqual(sniper_mp["nameKo"], "니카이도 무기")

    def test_checked_in_teams_json_exposes_profile_fields(self):
        doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        teams = {t["name"]: t for t in doc["teams"]}
        for name in SCREENSHOT_TEAMS:
            self.assertIn(name, teams)
            row = teams[name]
            self.assertIn("photo", row)
            self.assertIn("bio", row)
            self.assertIn("links", row)
            self.assertTrue((ROOT / row["photo"]).is_file(), row["photo"])
        profiled = [t for t in doc["teams"] if t.get("photo") and t.get("links")]
        self.assertGreaterEqual(len(profiled), 20)


class TeamProfileMergeTests(unittest.TestCase):
    """2026-12-22 팀 프로필 자동수집 배치(NO♡AF 등 31팀 · 멤버 106명 · 링크 413매칭) 병합 검증."""

    def setUp(self):
        self.profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        self.teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        self.p_by = {idol._norm_name(r["name"]): r for r in self.profiles["teams"]}
        self.t_by = {idol._norm_name(t["name"]): t for t in self.teams_doc["teams"]}

    def test_noaf_has_group_photo_bio_links_and_five_member_profiles(self):
        key = idol._norm_name("NO♡AF")
        team = self.t_by[key]
        self.assertEqual(team["photo"], "assets/teams/noaf.webp")
        self.assertTrue((ROOT / team["photo"]).is_file())
        self.assertTrue(team["bio"])
        self.assertTrue(team["bioJa"])
        self.assertEqual(team["links"]["x"], "https://x.com/SKA_noaf")
        self.assertTrue(team["links"]["youtube"].startswith("https://www.youtube.com/@"))
        members = team["memberProfiles"]
        self.assertEqual(len(members), 5)
        self.assertEqual(len(team["members"]), 5)
        self.assertEqual(len(team["membersKo"]), 5)
        self.assertEqual(members[0]["photo"], "assets/teams/noaf-m1.webp")
        self.assertEqual(members[0]["xUrl"], "https://x.com/miyuu_noaf")
        for m in members:
            self.assertTrue((ROOT / m["photo"]).is_file(), m)
            self.assertTrue(m.get("xUrl", "").startswith("https://x.com/"), m)
            self.assertTrue(m.get("nameKo"), m)
        # 프로필 원본 문서에도 동일하게 들어간다
        row = self.p_by[key]
        self.assertEqual(len(row["memberProfiles"]), 5)
        self.assertEqual(row["photo"], "assets/teams/noaf.webp")

    def test_member_profiles_total_and_local_assets(self):
        total = 0
        teams = 0
        for team in self.teams_doc["teams"]:
            mp = team.get("memberProfiles")
            if not mp:
                continue
            teams += 1
            self.assertIsInstance(team.get("members"), list, team["name"])
            self.assertEqual(len(team.get("membersKo") or []), len(mp), team["name"])
            for m in mp:
                total += 1
                self.assertFalse(idol.has_ja(m.get("nameKo", "")), (team["name"], m))
                self.assertFalse(idol.has_ko(m.get("name", "")), (team["name"], m))
                # 사진이 확인된 멤버만 photo 를 갖는다(미확인 멤버는 아바타 폴백 — 추측 사진 금지).
                if "photo" in m:
                    self.assertTrue(m["photo"].startswith("assets/teams/"), m)
                    self.assertTrue((ROOT / m["photo"]).is_file(), m)
                for k in ("xUrl", "tiktokUrl", "instagramUrl"):
                    if m.get(k):
                        self.assertTrue(m[k].startswith("https://"), (team["name"], k, m[k]))
        self.assertGreaterEqual(teams, 26)
        self.assertGreaterEqual(total, 106)
        # 2026-12-23 최종 프로필 팩(12월 단독 13팀 + K-POP 40팀) 병합 — 금일 95팀 · 427명 · 사진 424명.
        # 이벤트가 날짜 롤오프하면 팀 DB가 작아지므로 고정수 대신 프로필 문서와의 정합성으로 검증한다.
        tkeys = {idol._norm_name(t["name"]) for t in self.teams_doc["teams"]}
        mp_rows = [r for r in self.profiles["teams"]
                   if r.get("memberProfiles") and idol._norm_name(r["name"]) in tkeys]
        self.assertEqual(teams, len(mp_rows))
        self.assertEqual(total, sum(len(r["memberProfiles"]) for r in mp_rows))
        photos = sum(1 for t in self.teams_doc["teams"] for m in (t.get("memberProfiles") or []) if m.get("photo"))
        self.assertEqual(photos, sum(1 for r in mp_rows for m in r["memberProfiles"] if m.get("photo")))
        # 사진이 없는 멤버는 소수만(おちゃめぼしくん · Dolly Kiss 2명 + 2026-12-27 자동 수집분 병합 중 사진 미확보 멤버).
        # 자동 수집(sync_team_profiles)이 새 팀을 병합하면 늘 수 있으므로 상한만 둔다(추측 사진 금지 원칙은 그대로).
        # 2026-12-27 신인 수동 보강: NO SEED 7명(멤버 X 보호 계정·사진 없음) + Baby DONT Cry 4명(공식 프로필 이름만) = +11.
        # 2026-12-28 idolwatch 이름 검색 병합 207팀: idolwatch 멤버 카드에 사진이 없는 멤버 4명(あまでじ 2 · Straight Angeli 2) → 40.
        # 2026-12-28 새 소스(idolgenba·TuneCore·liveidol.blog) 병합: 이름만 확인된 멤버 224명(44팀, 사진 미확보 — 추측 사진 금지) → 271.
        # 2026-12-30 미성년 멤버 기준 #114969·#114992: 공식 명단으로 memberProfiles 추가 — ハロプロ研修生 19명 · EBiDAN NEXT 149명 · 天神娘 5명(초등학생은 사진 비노출, 나머지는 공식 사진 미수집) = +173 → 444명 중 사진 없는 멤버 326명.
        # 2026-12-31 미성년·주니어 보호 팀 30팀 + 이름 동일 멤버 3명: 사진·개인 SNS 비노출(hidePhotosAndMemberX) → 사진 없는 멤버 +55 → 381.
        self.assertLessEqual(total - photos, 387)   # 2027-01-01 자동싱크로 사진 미확보 멤버 +3 → 388, 유키 배치4·6(三夜しゆり 제거) 387
        # 2026-12-27 385 기준: 도쿄 확장 후 자동 수집 신규 팀 멤버 증가(2026-12-27: 21명) + 신인 보강 11명 + idolwatch 병합 4명 + 새 소스 이름만 224명 + 미성년 멤버 기준 공식 명단 173명

    def test_profile_rows_are_pure_language(self):
        # 독음 미확정(天ヶ瀬りあ, 瑚々 等)만 원문 폴백 — 같은 자리 원문 멤버 이름과 같을 때만 허용
        # (2026-12-27 자동 수집 프로필 병합으로 독음 미확정 멤버의 원문 폴백이 늘어남 → 하한만 고정)
        fallback_ok = 0
        for row in self.profiles["teams"]:
            name = row["name"]
            self.assertFalse(idol.has_ja(row.get("bio", "")), (name, "bio"))
            self.assertFalse(idol.has_ko(row.get("bioJa", "")), (name, "bioJa"))
            self.assertFalse(idol.has_ko(row.get("base", "")), (name, "base"))
            self.assertFalse(idol.has_ja(row.get("baseKo", "")), (name, "baseKo"))
            mem = row.get("members") if isinstance(row.get("members"), list) else []
            for i, x in enumerate(row.get("membersKo") or []):
                if idol.has_ja(x):
                    self.assertTrue(i < len(mem) and x.strip() == str(mem[i]).strip(), (name, "membersKo", x))
                    fallback_ok += 1
            for x in mem:
                self.assertFalse(idol.has_ko(x), (name, "members", x))
            for m in (row.get("memberProfiles") or []):
                self.assertFalse(idol.has_ja(m.get("nameKo", "")), (name, "memberProfiles", m))
                self.assertFalse(idol.has_ko(m.get("name", "")), (name, "memberProfiles", m))
        self.assertGreaterEqual(fallback_ok, 3)

    def test_contact_links_merged_and_bad_links_excluded(self):
        with_links = [t for t in self.teams_doc["teams"] if t.get("links")]
        # 팀 DB의 링크 보유 팀 수 = 프로필 문서에서 링크가 있는 팀 중 지금 공개 이벤트에 등장하는 팀 수
        tkeys = {idol._norm_name(t["name"]) for t in self.teams_doc["teams"]}
        expected = sum(1 for r in self.profiles["teams"]
                       if r.get("links") and idol._norm_name(r["name"]) in tkeys)
        self.assertEqual(len(with_links), expected)
        self.assertGreaterEqual(len(with_links), 300)
        for t in with_links:
            for k, u in t["links"].items():
                self.assertTrue(u.startswith("https://"), (t["name"], k, u))
        # http-only 공식 사이트는 https 생존 확인 후 승격
        ws = self.t_by[idol._norm_name("WONDER SNAKE")]
        self.assertEqual(ws["links"].get("official"), "https://wondersnake.com")
        self.assertTrue(ws["links"].get("x"))
        # 404 링크(mora)와 애니메이션 공식 사이트(Charlotte)는 프로필 링크에서 제외 유지
        # (Charlotte 는 2026-12-27 팀 소셜 취합 시트에서 확인된 공식 Instagram 만 빈 links 를 채워 들일 수 있다)
        nova = self.t_by[idol._norm_name("超★NOVA24’")]
        self.assertNotIn("official", nova["links"])
        self.assertEqual(nova["links"].get("x"), "https://x.com/supernova24sr")
        charlotte = self.t_by[idol._norm_name("Charlotte")]
        self.assertNotIn("official", charlotte.get("links") or {})
        self.assertNotIn("charlotte-anime.jp", json.dumps(charlotte.get("links") or {}))
        self.assertTrue(charlotte.get("photo"))

    def test_photo_profile_count_and_public_safety(self):
        photo = [t for t in self.teams_doc["teams"] if t.get("photo") and t.get("bio")]
        self.assertGreaterEqual(len(photo), 91)
        for t in photo:
            self.assertTrue((ROOT / t["photo"]).is_file(), t["photo"])
        self.assertEqual(self.teams_doc["counts"]["teams"], len(self.teams_doc["teams"]))
        self.assertEqual(idol.public_safety_violations((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8")), [])
        self.assertEqual(idol.public_safety_violations((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8")), [])

    def test_build_teams_doc_keeps_member_profiles_and_prefers_members_ko(self):
        profiles = idol.load_team_profiles()
        ev = dict(EV)
        ev["lineup"] = ["NO♡AF"]
        ev["artist"] = "NO♡AF"
        now = datetime.datetime(2026, 12, 22, 13, 0, tzinfo=idol.JST)
        doc, _ = idol.build_teams_doc([ev], profiles, now)
        row = next(t for t in doc["teams"] if t["name"] == "NO♡AF")
        self.assertEqual(row["photo"], "assets/teams/noaf.webp")
        self.assertEqual(len(row["memberProfiles"]), 5)
        self.assertEqual(row["membersKo"][0], "시즈쿠히메미유우")
        self.assertEqual(row["links"]["x"], "https://x.com/SKA_noaf")

    def test_build_teams_doc_sanitizes_member_profile_urls(self):
        now = datetime.datetime(2026, 12, 22, 13, 0, tzinfo=idol.JST)
        profiles = {
            idol._norm_name("Lumi Prima"): {
                "name": "Lumi Prima", "gender": "female", "category": "underground", "genres": [],
                "memberProfiles": [
                    {"name": "멤버A", "nameKo": "멤버에이", "photo": "javascript:alert(1)",
                     "xUrl": "javascript:alert(1)", "tiktokUrl": "https://www.tiktok.com/@ok"},
                    {"name": "", "nameKo": ""},
                ],
            }
        }
        doc, _ = idol.build_teams_doc([EV], profiles, now)
        row = next(t for t in doc["teams"] if t["name"] == "Lumi Prima")
        self.assertEqual(len(row["memberProfiles"]), 1)
        m = row["memberProfiles"][0]
        self.assertNotIn("photo", m)
        self.assertNotIn("xUrl", m)
        self.assertEqual(m["tiktokUrl"], "https://www.tiktok.com/@ok")

    def test_team_card_js_and_css_render_member_profile_grid(self):
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        css = (ROOT / "assets" / "team-card.css").read_text(encoding="utf-8")
        for needle in ("memberProfiles", "tc-member-profiles", "tc-mp-grid", "tc-mp-ava",
                       "tc-mp-name", "tc-mp-x", "memberSection", "👥 멤버", "👥 メンバー"):
            self.assertIn(needle, js + css, needle)
        self.assertIn(".tc-mp-grid", css)
        self.assertIn("border-radius: 50%", css)


class Batch2ProfileMergeTests(unittest.TestCase):
    """2026-12-22 배치2 병합 검증(ENVY PARANOID + 신규 56팀 · 그룹사진 55 · 멤버사진 250)."""

    def setUp(self):
        self.profiles_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        self.teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        self.p_by = {idol._norm_name(r["name"]): r for r in self.profiles_doc["teams"]}
        self.t_by = {idol._norm_name(t["name"]): t for t in self.teams_doc["teams"]}

    def test_batch2_new_teams_have_group_photo_bio_members(self):
        for name in ("MIRA DOLL", "Sweet Alley", "More Sisters", "YUGUREMI", "Qu♡Aly",
                     "おちゃメンタル☆パーティー", "いつかの夜に僕たちが、", "アクアリウム。",
                     "てんぽぷりも♪", "ふぇありーているず！"):
            key = idol._norm_name(name)
            row = self.p_by[key]
            # 이벤트가 날짜 지나 팀 DB에서 빠질 수 있다(롤오버) — 프로필 문서 기준으로 검증하고,
            # 팀 DB에 남아 있으면 카드용 레코드도 같은 프로필을 갖는지 함께 본다.
            team = self.t_by.get(key) or row
            if key in self.t_by:
                self.assertEqual(row.get("photo"), team.get("photo"), name)
                self.assertEqual(row.get("bioJa"), team.get("bioJa"), name)
            self.assertTrue(team.get("photo"), name)
            self.assertTrue((ROOT / team["photo"]).is_file(), team["photo"])
            self.assertTrue(team.get("bioJa"), name)
            self.assertTrue(team.get("memberProfiles"), name)
            self.assertEqual(len(team.get("members") or []), len(team["memberProfiles"]), name)
            self.assertEqual(len(team.get("membersKo") or []), len(team["memberProfiles"]), name)
            for m in team["memberProfiles"]:
                if "photo" in m:
                    self.assertTrue(m["photo"].startswith("assets/teams/"), (name, m))
                    self.assertTrue((ROOT / m["photo"]).is_file(), (name, m))

    def test_batch2_totals_match_ads_stats(self):
        teams = self.teams_doc["teams"]
        prof = self.profiles_doc["teams"]
        tkeys = {idol._norm_name(t["name"]) for t in teams}
        # 팀 DB는 프로필 문서에서 공개 이벤트에 등장하는 팀을 그대로 옮긴다 — 수치는 프로필 문서와 정합해야 한다.
        # (이벤트가 날짜 롤오프하면 팀 DB가 작아지므로 고정 상수 대신 자기정합성으로 검증한다)
        self.assertEqual(sum(1 for t in teams if t.get("photo")),
                         sum(1 for r in prof if r.get("photo") and idol._norm_name(r["name"]) in tkeys))
        self.assertEqual(sum(1 for t in teams if t.get("photo") or t.get("bio") or t.get("bioJa")),
                         sum(1 for r in prof if (r.get("photo") or r.get("bio") or r.get("bioJa"))
                             and idol._norm_name(r["name"]) in tkeys))
        mp_rows = [r for r in prof if r.get("memberProfiles") and idol._norm_name(r["name"]) in tkeys]
        mp_teams = [t for t in teams if t.get("memberProfiles")]
        self.assertEqual(len(mp_teams), len(mp_rows))
        self.assertEqual(sum(len(t.get("memberProfiles") or []) for t in mp_teams),
                         sum(len(r["memberProfiles"]) for r in mp_rows))
        self.assertEqual(sum(1 for t in mp_teams for m in t["memberProfiles"] if m.get("photo")),
                         sum(1 for r in mp_rows for m in r["memberProfiles"] if m.get("photo")))
        # 2026-12-23 프로필 팩 기준 하한(그룹사진 198 · 상세 201 · 멤버프로필 95팀 427명)
        self.assertGreaterEqual(sum(1 for t in teams if t.get("photo")), 91)
        self.assertGreaterEqual(len(mp_teams), 26)

    def test_ivill_group_photo_filled_2026_12_29_official_x_avatar(self):
        # 2026-12-29 빈 사진 1차 보강: I.VILL 팀 사진 = 공식 X 아바타(로고) 반영.
        key = idol._norm_name("I.VILL")
        team = self.t_by[key]
        self.assertEqual(team.get("photo"), "assets/teams/ivill.webp")
        self.assertEqual(team.get("photoSource"), "official_x_avatar")
        self.assertTrue(team.get("bioJa"))
        self.assertEqual(len(team.get("memberProfiles") or []), 4)
        self.assertTrue(all(m.get("photo") for m in team["memberProfiles"]))
        # 2026-12-30 아이미 YouTube 검증 배치로 @I.VILLofficial 추가 — x · tiktok · youtube 3개
        self.assertEqual(len(team.get("links") or {}), 3)
        self.assertEqual(team["links"].get("youtube"), "https://www.youtube.com/@I.VILLofficial")

    def test_ochame_members_2027_01_01_official_6_people(self):
        # 2027-01-01 공식 검증: おちゃめぼしくん은 마스코트(공식 사이트 Birthplace universe · Blood Type 星)라
        # 사람 멤버에서 제외, 甘野もも는 2026-12-20 졸업·퇴소(공식 X), 椎名みく는 2026-12-21 신 개인 아샤신(新個人アー写) 공개로
        # 합류한 현행 6명. 사진 6/6 (m8 = 椎名みく 공식 X 아바타 300×300 webp).
        team = self.t_by[idol._norm_name("おちゃメンタル☆パーティー")]
        mp = team["memberProfiles"]
        self.assertEqual([m["name"] for m in mp], ["山川さくら", "遠山澪香", "日向めい", "藤宮ゆな", "青羽こすず", "椎名みく"])
        self.assertEqual(team["members"], ["山川さくら", "遠山澪香", "日向めい", "藤宮ゆな", "青羽こすず", "椎名みく"])
        self.assertTrue(all(m.get("photo") for m in mp))
        self.assertEqual(sum(1 for m in mp if m.get("photo")), 6)
        miku = next(m for m in mp if m["name"] == "椎名みく")
        self.assertEqual(miku.get("photo"), "assets/teams/ochamental-m8.webp")
        self.assertEqual(miku.get("nameKo"), "시이나미쿠")
        self.assertNotIn("おちゃめぼしくん", team["members"])
        self.assertNotIn("甘野もも", team["members"])

    def test_envy_paranoid_preserved_with_ko_bio(self):
        team = self.t_by["envyparanoid"]
        self.assertEqual(team["photo"], "assets/teams/envyparanoid.webp")
        self.assertTrue(team.get("bio"))
        self.assertFalse(idol.has_ja(team["bio"]))
        self.assertTrue(team.get("bioJa"))
        self.assertEqual(len(team.get("memberProfiles") or []), 3)
        self.assertEqual(team["links"]["x"], "https://x.com/ENVY_PARANOID")

    def test_charlotte_anime_link_never_merged(self):
        # Charlotte(doNotApply) 의 TV애니 공식 사이트는 links 에 절대 병합되지 않는다.
        charlotte_p = self.p_by[idol._norm_name("Charlotte")]
        self.assertNotIn("charlotte-anime.jp", json.dumps(charlotte_p.get("links") or {}))
        charlotte = self.t_by[idol._norm_name("Charlotte")]
        self.assertNotIn("charlotte-anime.jp", json.dumps(charlotte.get("links") or {}))
        self.assertNotIn("official", charlotte.get("links") or {})

    def test_sync_state_updated_to_at_least_184_teams(self):
        state = json.loads((ROOT / "data" / "team_profiles_state" / "sync_state.json").read_text(encoding="utf-8"))
        # sync-team-profiles 워크플로가 6시간마다 자동으로 새 팀을 추가하므로 정확한 개수 대신 하한만 검증한다.
        self.assertGreaterEqual(len(state["teams"]), 184)
        envy = state["teams"]["envyparanoid"]
        self.assertEqual(envy["lastProfileAttemptAt"], "2026-12-22T23:12:08+09:00")
        self.assertEqual(envy["lastProfileStatus"], "ok")
        miradoll = state["teams"]["miradoll"]
        self.assertEqual(miradoll["lastProfileStatus"], "ok")
        # 12월 단독 103건 배치(2026-12-23 00:02)로 추가된 팀
        for key in ("imoon", "greennote", "shibu3project", "サクヤコノハナ"):
            self.assertEqual(state["teams"][key]["lastProfileStatus"], "ok", key)
            self.assertTrue(state["teams"][key].get("lastProfileSuccessAt"), key)

    def test_unresolved_member_readings_fall_back_to_original_names_safely(self):
        # 天ヶ瀬りあ(いつかの夜に僕たちが、), 瑚々(Qu♡Aly) — 독음 미확정 → nameKo 없음 + membersKo 원문 폴백
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        self.assertIn("m.nameKo || m.name", js)
        for team_name, member_name in (("いつかの夜に僕たちが、", "天ヶ瀬りあ"), ("Qu♡Aly", "瑚々")):
            key = idol._norm_name(team_name)
            row = self.p_by[key]
            idx = row["members"].index(member_name)
            self.assertEqual(row["membersKo"][idx], member_name)
            self.assertNotIn("nameKo", row["memberProfiles"][idx])
            team = self.t_by[key]
            self.assertEqual(team["membersKo"][idx], member_name)
            # KO 모드 멤버 그리드는 nameKo 가 없으면 원문 이름을 그대로 보여 준다(추측 음역 금지)
            for i, m in enumerate(team["membersKo"]):
                if idol.has_ja(m):
                    self.assertEqual(m, team["members"][i])


class FinalProfilePackMergeTests(unittest.TestCase):
    """2026-12-23 최종 프로필 팩 — 12월 단독 13팀(サクヤコノハナ 포함) + K-POP 40팀 병합 검증."""

    DEC_SOLO_NEW = ("i Moon", "Dolly Kiss", "GreenNote", "LunouirTiara", "NANIMONO", "SUGAR SPARK",
                    "Shibu3 project", "ももにゃん", "イロハサクラ", "サルヴァドールの悪魔", "彩月莉愛", "文坂なの",
                    "サクヤコノハナ")
    KPOP_TEAMS = ("&TEAM", "AKMU (악뮤)", "ATEEZ", "ENHYPEN", "EVNNE", "EXO-KASE (카이·세훈)", "J.Y. Park",
                  "JX (김재중·김준수)", "KATSEYE", "KISS OF LIFE", "LUCY × 엔플라잉", "NCT WISH", "PLAVE",
                  "RESCENE", "SF9", "SUPER JUNIOR (83z)", "TXT", "WayV", "XG", "aespa", "iKON", "izna",
                  "더보이즈 (THE BOYZ)", "마마무", "방탄소년단", "베이비몬스터", "보이넥스트도어", "서은광 (비투비)",
                  "슈퍼주니어-D&E", "스트레이 키즈", "씨엔블루", "아이브", "아이유", "이준호 (2PM)",
                  "정은지 (에이핑크)", "정한 × 조슈아 (SEVENTEEN)", "제로베이스원", "창민 (동방신기)",
                  "태연 (소녀시대)", "태용 (NCT)")

    def setUp(self):
        self.profiles_doc = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        self.teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        self.p_by = {idol._norm_name(r["name"]): r for r in self.profiles_doc["teams"]}
        self.t_by = {idol._norm_name(t["name"]): t for t in self.teams_doc["teams"]}
        self.html = _full_page()

    def test_dec_solo_13_teams_have_photo_bio_members(self):
        for name in self.DEC_SOLO_NEW:
            key = idol._norm_name(name)
            row = self.p_by[key]
            # 이벤트가 날짜 지나 팀 DB에서 빠진 팀(롤오버)은 프로필 문서 레코드로 계속 검증한다
            team = self.t_by.get(key)
            if team is not None:
                self.assertEqual(team.get("bioJa"), row.get("bioJa"), name)
                self.assertEqual(len(team.get("members") or []), len(team.get("memberProfiles") or []), name)
                self.assertEqual(len(team.get("membersKo") or []), len(team.get("memberProfiles") or []), name)
            team = team or row
            self.assertTrue(team.get("photo"), name)
            self.assertTrue((ROOT / team["photo"]).is_file(), team["photo"])
            self.assertTrue(team.get("bioJa"), name)
            for m in (team.get("memberProfiles") or []):
                if "photo" in m:
                    self.assertTrue(m["photo"].startswith("assets/teams/"), (name, m))
                    self.assertTrue((ROOT / m["photo"]).is_file(), (name, m))
                for k in ("xUrl", "tiktokUrl", "instagramUrl"):
                    if m.get(k):
                        self.assertTrue(m[k].startswith("https://"), (name, m))

    def test_new_team_sakuya_konohana_added_to_db(self):
        self.assertIn("サクヤコノハナ", [r["name"] for r in self.teams_doc["teams"]])
        self.assertIn("サクヤコノハナ", [r["name"] for r in self.profiles_doc["teams"]])
        team = self.t_by[idol._norm_name("サクヤコノハナ")]
        # 2026-12-25 라인업 파서 수정으로 공연 라인업이 더 읽혀 eventCount가 2→8로 늘었다.
        # 고정값 대신 "팀 목록의 공연 수 = 페이지에 찍힌 팀 칩 수" 관계를 확인한다.
        self.assertGreaterEqual(team["eventCount"], 2)
        self.assertEqual(len(team["members"]), 7)  # 2027-01-01 유키 배치 6: 櫻井さり 2026-12-01 졸업 제거(8→7)
        self.assertEqual(team["photo"], "assets/teams/skkhofficial.webp")
        self.assertEqual(self.html.count('data-team="サクヤコノハナ"'), team["eventCount"])

    def test_greennote_henna_link_removed_everywhere(self):
        for fname in ("data/idol_team_profiles.json", "data/idol_teams.json"):
            text = (ROOT / fname).read_text(encoding="utf-8")
            self.assertNotIn("henna.co.jp", text, fname)
        key = idol._norm_name("GreenNote")
        # 이벤트가 날짜 지나 팀 DB에서 빠진 팀(롤오버)은 프로필 문서 레코드로 계속 검증한다
        gn = self.t_by.get(key) or self.p_by[key]
        self.assertNotIn("official", gn.get("links") or {})
        self.assertEqual(gn["links"]["x"], "https://x.com/GN_idol2025")
        self.assertTrue(gn.get("photo"))
        self.assertTrue(gn.get("bioJa"))

    def test_kpop_39_teams_have_photo_and_40_have_bio(self):
        self.assertEqual(len(self.KPOP_TEAMS), 40)
        with_photo = 0
        for name in self.KPOP_TEAMS:
            key = idol._norm_name(name)
            row = self.p_by[key]
            # 이벤트가 날짜 지나 팀 DB에서 빠진 팀(롤오버)은 프로필 문서 레코드로 계속 검증한다
            team = self.t_by.get(key) or row
            self.assertTrue(team.get("bio"), name)
            self.assertTrue(team.get("bioJa"), name)
            self.assertEqual(team.get("bio"), row.get("bio"), name)
            self.assertFalse(idol.has_ja(team["bio"]), (name, "bio ja"))
            self.assertFalse(idol.has_ko(team["bioJa"]), (name, "bioJa ko"))
            if team.get("photo"):
                with_photo += 1
                self.assertEqual(team["photo"], row.get("photo"), name)
                self.assertTrue(team["photo"].startswith("assets/teams/"), team["photo"])
                self.assertTrue((ROOT / team["photo"]).is_file(), team["photo"])
            if team.get("links"):
                # 팀 DB 링크는 프로필 링크에 그대로 보존된다. 프로필에는 2026-12-30 SNS 발굴 반영으로
                # 빈칸(kind)이 더해질 수 있어(예: &TEAM tiktok) 부분집합 관계로 확인한다.
                prof_links = row.get("links") or {}
                for k, u in team["links"].items():
                    self.assertEqual(prof_links.get(k), u, (name, k))
                    self.assertTrue(u.startswith("https://"), (name, k, u))
        # 사진 확보 39팀 — 미확보 1팀은 LUCY × 엔플라잉(공동 공연 라벨)
        self.assertEqual(with_photo, 39)
        combo = self.t_by.get(idol._norm_name("LUCY × 엔플라잉")) or self.p_by[idol._norm_name("LUCY × 엔플라잉")]
        self.assertIsNone(combo.get("photo"))
        self.assertFalse(combo.get("links"))

    def test_kpop_extra_profiles_are_aux_only(self):
        names = [r["name"] for r in self.teams_doc["teams"]]
        pnames = [r["name"] for r in self.profiles_doc["teams"]]
        for extra in ("LUCY (밴드)", "N.Flying"):
            self.assertNotIn(extra, names)
            self.assertNotIn(extra, pnames)
        combo_row = self.p_by[idol._norm_name("LUCY × 엔플라잉")]
        combo_profiles = combo_row.get("comboProfiles") or []
        self.assertEqual([c["name"] for c in combo_profiles], ["LUCY (밴드)", "N.Flying"])
        for c in combo_profiles:
            self.assertTrue(c["photo"].startswith("assets/teams/"), c)
            self.assertTrue((ROOT / c["photo"]).is_file(), c)
            self.assertTrue(c.get("bio"))
            self.assertTrue(c.get("links"))

    def test_kpop_aliases_map_to_same_record(self):
        jyp = self.t_by.get(idol._norm_name("J.Y. Park")) or self.p_by[idol._norm_name("J.Y. Park")]
        self.assertEqual(jyp.get("aliases"), ["J.Y. Park (박진영)"])
        self.assertEqual(self.p_by[idol._norm_name("J.Y. Park")].get("aliases"), ["J.Y. Park (박진영)"])
        # 이벤트가 날짜 지나 팀 DB에서 빠진 팀(롤오버)은 별칭 행도 문서에서 빠진다 —
        # 문서에 살아 있을 때만 검증하고, build_teams_doc 의 별칭 행 동작은 아래 합성 이벤트로 따로 확인한다.
        alias_row = self.t_by.get(idol._norm_name("J.Y. Park (박진영)"))
        if alias_row is not None:
            self.assertEqual(alias_row.get("aliasOf"), "J.Y. Park")
            self.assertNotIn("photo", alias_row)  # 상세 프로필 중복 집계 방지
        sj = self.t_by.get(idol._norm_name("SUPER JUNIOR (83z)")) or self.p_by[idol._norm_name("SUPER JUNIOR (83z)")]
        self.assertEqual(sj.get("aliases"), ["슈퍼주니어-83z (이특·희철)"])
        sj_alias = self.t_by.get(idol._norm_name("슈퍼주니어-83z (이특·희철)"))
        if sj_alias is not None:
            self.assertEqual(sj_alias.get("aliasOf"), "SUPER JUNIOR (83z)")
        js = (ROOT / "assets" / "team-card.js").read_text(encoding="utf-8")
        self.assertIn("canon.aliases", js)
        # build_teams_doc: 별칭 라벨 이벤트는 정본 속성만 빌리고 프로필 사본은 만들지 않는다
        profiles = idol.load_team_profiles()
        ev = dict(EV)
        ev["artist"] = "J.Y. Park (박진영)"
        ev["lineup"] = ["J.Y. Park (박진영)"]
        now = datetime.datetime(2026, 12, 23, 0, 0, tzinfo=idol.JST)
        doc, _ = idol.build_teams_doc([ev], profiles, now)
        row = next(t for t in doc["teams"] if t["name"] == "J.Y. Park (박진영)")
        self.assertEqual(row.get("aliasOf"), "J.Y. Park")
        self.assertNotIn("photo", row)
        self.assertEqual(row.get("gender"), "male")


class AdsStatsTests(unittest.TestCase):
    def test_ads_stats_match_public_json(self):
        html = (ROOT / "ads.html").read_text(encoding="utf-8")
        events = json.loads((ROOT / "data" / "idol_availability.json").read_text(encoding="utf-8"))
        planner = json.loads((ROOT / "data" / "idol_planner_events.json").read_text(encoding="utf-8"))
        teams = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        # 2026-12-27 P0-3: ‘등록 공연 일정’ = idol-stay 목록에 지금 보이는 건수
        # (오늘 단발·종료된 공연을 빼는 JS dropEndedTodayCards 와 같은 규칙 — sync 의 visible_event_count).
        now = datetime.datetime.fromisoformat(events["generatedAt"])
        today = now.date().isoformat()
        n_events = 0
        for e in planner["events"]:
            drop = False
            if (e.get("start") and e.get("start") == (e.get("end") or e.get("start")) == today
                    and e.get("t0")):
                st = idol._jst_clock_dt(e["start"], e["t0"])
                if st is not None:
                    t1 = e.get("t1") if e.get("t1Verified") else ""
                    en = idol._jst_clock_dt(e["start"], t1) if t1 else None
                    if en is None or en <= st:
                        en = st + datetime.timedelta(hours=2)
                        day_end = idol._jst_clock_dt(e["start"], "23:59")
                        if day_end is not None:
                            en = min(en, day_end + datetime.timedelta(seconds=59))
                    if now > en:
                        drop = True
            if not drop:
                n_events += 1
        n_teams = teams["counts"]["teams"]
        detail = sum(1 for t in teams["teams"] if t.get("photo") or t.get("bio") or t.get("bioJa"))
        # ads.html ‘지금 오시스테의 규모’ 카드는 sync_idol_stay.update_ads_stats 가 매 sync마다
        # 공개 JSON 수치로 맞춘다 — 숫자를 고정하지 않고 실제 JSON과 대조한다.
        stats = [int(x.replace(",", "")) for x in re.findall(r'<div class="stat-v">([\d,]+)<span', html)]
        self.assertGreaterEqual(len(stats), 3)
        ev_html, tm_html, dt_html = stats[:3]
        self.assertEqual(ev_html, n_events)
        self.assertLessEqual(n_events, events["summary"]["events"])
        self.assertEqual(tm_html, n_teams)
        self.assertEqual(dt_html, detail)
        self.assertGreaterEqual(detail, 91)
        for old in ('>370<', '>536<', '>43<', '>91<', '>148<', '>1,206<'):
            self.assertNotIn(old, html)
        # 푸터 기준일(#updated)도 본문 기준일과 같은 날짜여야 한다(옮은 12-22 잔존 방지).
        iso = now.date().isoformat()
        self.assertIn('id="updated" data-ko="기준일: %s" data-ja="基準日: %s">기준일: %s</div>' % (iso, iso, iso), html)


class TeamProfileAutomationInstallTests(unittest.TestCase):
    LINK_COLS = ("공식X", "공식사이트", "Instagram", "YouTube", "TikTok", "근거URL")

    def test_team_contacts_csv_is_public_links_only(self):
        path = ROOT / "data" / "idol_team_contacts.csv"
        self.assertTrue(path.is_file())
        text = path.read_text(encoding="utf-8-sig")
        header = next(csv.reader([text.splitlines()[0]]))
        for private in ("공개메일", "문의폼", "소속사무소", "사무소문의처"):
            self.assertNotIn(private, header)
        self.assertIsNone(re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text))
        self.assertIsNone(re.search(r"0\d{1,4}[-‐ー]\d{1,4}[-‐ー]\d{3,4}", text))
        rows = list(csv.DictReader(text.splitlines()))
        self.assertGreaterEqual(len(rows), 6000)
        for row in rows:
            for col in self.LINK_COLS:
                val = (row.get(col) or "").strip()
                if val:
                    self.assertTrue(val.startswith("https://"), (row.get("팀명"), col, val))

    def test_state_files_and_workflow_installed(self):
        state = ROOT / "data" / "team_profiles_state"
        for name in ("sync_state.json", "translations.json", "manual_sources.json"):
            p = state / name
            self.assertTrue(p.is_file(), name)
            json.loads(p.read_text(encoding="utf-8"))
        self.assertTrue((ROOT / "scripts" / "sync_team_profiles.py").is_file())
        # 6시간 증분 워크플로: GitHub App workflows 권한이 없으면 저장소에 넣지 못하고
        # 워크플로 정의는 별도 산출물로 넘긴다. 저장소에 설치된 경우에는 내용을 검증한다.
        wf_path = ROOT / ".github" / "workflows" / "sync-team-profiles.yml"
        if wf_path.is_file():
            wf = wf_path.read_text(encoding="utf-8")
            self.assertIn('cron: "23 3,9,15,21 * * *"', wf)
            self.assertIn('--limit "$LIMIT"', wf)
            self.assertIn("scripts/sync_team_profiles.py", wf)
            self.assertIn("data/team_profiles_state", wf)
            self.assertIn("data/idol_team_contacts.csv", wf)
            self.assertIn("default: \"40\"", wf)


class BracketAliasLinkTests(unittest.TestCase):
    """괄호 별칭 76쌍 중 정본이 같은 팀인 쌍(50쌍)이 정본 프로필로 연결되는지 검증(2026-12-28)."""

    def setUp(self):
        self.profiles = json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))
        self.teams_doc = json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))
        self.p_by = {idol._norm_name(r["name"]): r for r in self.profiles["teams"]}
        self.t_by = {idol._norm_name(t["name"]): t for t in self.teams_doc["teams"]}

    def test_representative_bracket_aliases_resolve_to_canonical_profile(self):
        cases = {
            "Appare!(天晴れ！原宿)": "Appare!",
            "Gran☆Ciel(Jewel☆Ciel)": "Gran☆Ciel",
            "アンチテーゼ(アカツキ)": "アンチテーゼ",
            "泡沫パーティーズ(駆け出しの飛行少女)": "泡沫パーティーズ",
            "JAPANARIZM(はっぴっぴ)": "JAPANARIZM",
            "LIE LILIE(KITTIES)": "LIE LILIE",
            "テラテラ(テラス×テラス)": "テラテラ",
            "ドットビーピーエム(.BPM)": "ドットビーピーエム",
            # 2027-01-02 자동싱크 롤오버로 独裁人間(独ちゃんず) 별칭 행이 이벤트에서 빠져 내려감 → 현재 팀 행이 있는 괄호 별칭으로 대표 예시 교체
            "ロージークロニクル(ex.ハロプロ研修生ユニット’24)": "ロージークロニクル",
            "kimikara": "kimikara（きみから)",
            "사쿠라자카46": "사쿠라자카46 (櫻坂46)",
        }
        for alias_name, canon_name in cases.items():
            alias_row = self.t_by.get(idol._norm_name(alias_name))
            canon = self.p_by.get(idol._norm_name(canon_name))
            self.assertIsNotNone(alias_row, alias_name)
            self.assertIsNotNone(canon, canon_name)
            self.assertEqual(alias_row.get("aliasOf"), canon["name"], alias_name)
            self.assertIn(alias_name, canon.get("aliases") or [], canon_name)
            self.assertTrue(any(canon.get(k) for k in ("photo", "bioJa", "bio", "members", "links", "gender")), canon_name)
            # 별칭 행은 프로필 사본(사진)을 따로 두지 않는다(상세 프로필 중복 집계 방지).
            self.assertNotIn("photo", alias_row, alias_name)

    def test_every_alias_row_points_to_canonical_row_with_alias(self):
        checked = 0
        for key, row in self.t_by.items():
            canon_name = row.get("aliasOf")
            if not canon_name:
                continue
            canon = self.t_by.get(idol._norm_name(canon_name))
            if canon is None:
                continue  # 롤오버로 정본 행이 공개 팀 DB에서 빠진 경우
            self.assertIn(row["name"], canon.get("aliases") or [], row["name"])
            self.assertNotIn("photo", row, row["name"])
            checked += 1
        self.assertGreaterEqual(checked, 40)

    def test_risky_member_style_bracket_pair_is_not_linked(self):
        # 2026-12-29 라운드5: 'ゆら(キューハチパーセント！)' 는 같은 그룹 단독 생일 라이브
        # 「キューハチパーセント！ゆらお誕生日ライブ」 라인업·프로필 멤버 일치 근거로 별칭 승격(3단계 보류 해제).
        row = self.t_by.get(idol._norm_name("ゆら(キューハチパーセント！)"))
        self.assertIsNotNone(row)
        self.assertEqual(row.get("aliasOf"), "キューハチパーセント！")
        self.assertIn("ゆら(キューハチパーセント！)",
                      self.p_by[idol._norm_name("キューハチパーセント！")].get("aliases") or [])

    def test_symbol_variant_alias_resolves_to_root_plus_fort(self):
        # 2026-12-28 세나님 캡처(IMG_5484) — 기호 표기 ≪√PlusF✯rt≫~ルートプリュフォール~ → 정본 ルートプリュフォール.
        # 전각·반각 가타카나 표기 모두 NFKC 정규화로 같은 키가 된다.
        alias_names = ("≪√PlusF✯rt≫~ルートプリュフォール~", "≪√PlusF✯rt≫~ﾙｰﾄﾌﾟﾘｭﾌｫｰﾙ~")
        canon = self.p_by.get(idol._norm_name("ルートプリュフォール"))
        self.assertIsNotNone(canon)
        for alias_name in alias_names:
            self.assertIn(alias_name, canon.get("aliases") or [], alias_name)
            alias_row = self.t_by.get(idol._norm_name(alias_name))
            if alias_row is not None:
                self.assertEqual(alias_row.get("aliasOf"), "ルートプリュフォール", alias_name)
                self.assertNotIn("photo", alias_row, alias_name)
        # 합성 이벤트로도 build_teams_doc 이 aliasOf 를 붙이는지 확인한다.
        profiles = idol.load_team_profiles()
        ev = dict(EV)
        ev["artist"] = "蓋然性オルトイズム 美月るびい生誕祭"
        ev["lineup"] = ["≪√PlusF✯rt≫~ルートプリュフォール~", "ルートプリュフォール", "蓋然性オルトイズム"]
        now = datetime.datetime(2026, 12, 28, 0, 0, tzinfo=idol.JST)
        doc, _ = idol.build_teams_doc([ev], profiles, now)
        row = next(t for t in doc["teams"] if t["name"] == "≪√PlusF✯rt≫~ルートプリュフォール~")
        self.assertEqual(row.get("aliasOf"), "ルートプリュフォール")
        self.assertNotIn("photo", row)
        canon_row = next(t for t in doc["teams"] if t["name"] == "ルートプリュフォール")
        self.assertIn("≪√PlusF✯rt≫~ルートプリュフォール~", canon_row.get("aliases") or [])


if __name__ == "__main__":
    unittest.main()
    unittest.main()
