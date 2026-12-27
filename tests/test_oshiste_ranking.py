"""🏆 오시스테 멤버·그룹 X 팔로워 랭킹 오프라인 검증.

대상: data/idol_member_followers.json · ranking.html · ranking-ja.html ·
      assets/ranking.css · assets/ranking.js · scripts/sync_member_followers.py · 상단 네비 링크.

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import datetime
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402

HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
JST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime(2026, 12, 28, 5, 30, tzinfo=JST)


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


class MemberFollowersDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(read("data/idol_member_followers.json"))
        cls.members = cls.doc["members"]
        cls.teams = cls.doc["teams"]
        cls.profiles = json.loads(read("data/idol_team_profiles.json"))
        cls.by_team = {t["name"]: t for t in cls.profiles["teams"] if t.get("name")}

    def test_sample_file_is_marked_as_sample_not_real(self):
        doc = self.doc
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["version"], 1)
        self.assertIs(doc["isSample"], True)
        self.assertEqual(doc["note"], "샘플 데이터 — 수집 중")
        self.assertIn("샘플", doc["note"])
        self.assertRegex(doc["checkedAt"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertRegex(doc["generatedAt"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+09:00$")
        # 목업용 샘플은 20~30명 범위
        self.assertGreaterEqual(len(self.members), 20)
        self.assertLessEqual(len(self.members), 30)
        self.assertGreaterEqual(len(self.teams), 2)
        self.assertEqual(doc["counts"]["members"], len(self.members))
        self.assertEqual(doc["counts"]["teams"], len(self.teams))

    def test_members_have_required_fields_and_real_profile_links(self):
        ranks = [m["rank"] for m in self.members]
        self.assertEqual(ranks, list(range(1, len(self.members) + 1)))
        followers_seq = [m["followers"] for m in self.members]
        self.assertEqual(followers_seq, sorted(followers_seq, reverse=True))
        handles = [m["handle"] for m in self.members]
        self.assertEqual(len(handles), len(set(handles)))
        for m in self.members:
            for key in ("name", "nameKo", "team", "handle", "followers", "photo"):
                self.assertIn(key, m, m.get("handle"))
            self.assertIsInstance(m["followers"], int)
            self.assertGreater(m["followers"], 0)
            self.assertRegex(m["handle"], r"^[a-z0-9_]{1,30}$")
            self.assertEqual(m["xUrl"].lower(), "https://x.com/" + m["handle"])
            self.assertIsNone(JA.search(m["nameKo"]), m["nameKo"])
            self.assertIsNone(HANGUL.search(m["handle"]), m["handle"])
            self.assertTrue((ROOT / m["photo"]).exists(), m["photo"])
            # 팀 프로필이 실제 라이브 데이터에 있고, 그 팀 안에 같은 X 핸들 멤버가 있다.
            team = self.by_team.get(m["team"])
            self.assertIsNotNone(team, m["team"])
            team_handles = {followers.norm_handle(p.get("xUrl")) for p in (team.get("memberProfiles") or [])}
            self.assertIn(m["handle"], team_handles, (m["team"], m["handle"]))

    def test_team_sums_follow_partial_rule_and_match_members(self):
        self.assertEqual([t["rank"] for t in self.teams], list(range(1, len(self.teams) + 1)))
        sums = [t["followersSum"] for t in self.teams]
        self.assertEqual(sums, sorted(sums, reverse=True))
        members_by_team = {}
        for m in self.members:
            members_by_team.setdefault(m["teamKey"], []).append(m)
        for t in self.teams:
            for key in ("name", "photo", "followersSum", "memberCount", "countedMembers",
                        "partial", "officialX", "officialXFollowers"):
                self.assertIn(key, t, t["name"])
            rows = members_by_team.get(t["teamKey"], [])
            self.assertEqual(t["countedMembers"], len(rows), t["name"])
            self.assertEqual(t["followersSum"], sum(m["followers"] for m in rows), t["name"])
            self.assertGreaterEqual(t["memberCount"], t["countedMembers"], t["name"])
            self.assertEqual(t["partial"], t["countedMembers"] < t["memberCount"], t["name"])
            # 프로필의 전체 인원수와 일치(적어도 counted 보다 작지 않음)
            prof = self.by_team[t["name"]]
            total = prof.get("memberCount") or len(prof.get("members") or []) or len(prof.get("memberProfiles") or [])
            self.assertEqual(t["memberCount"], max(total, len(prof.get("memberProfiles") or [])), t["name"])
            if t["officialX"] is not None:
                self.assertRegex(t["officialX"], r"^https://x\.com/")
            self.assertIsNone(t["officialXFollowers"])  # 아직 공식 X 팔로워 수집값 없음(null)
        # 두 표시 규칙(전체 집계·일부 집계)을 모두 보여 준다.
        self.assertGreaterEqual(sum(1 for t in self.teams if t["partial"]), 1)
        self.assertGreaterEqual(sum(1 for t in self.teams if not t["partial"]), 1)
        self.assertEqual(self.doc["counts"]["partialTeams"], sum(1 for t in self.teams if t["partial"]))
        self.assertEqual(self.doc["counts"]["fullTeams"], sum(1 for t in self.teams if not t["partial"]))

    def test_public_safety_clean(self):
        self.assertEqual(idol.public_safety_violations(read("data/idol_member_followers.json")), [])


class SyncScriptTests(unittest.TestCase):
    def _profiles(self):
        return {"teams": [
            {"name": "ALPHA", "photo": "assets/teams/alpha.webp", "memberCount": 3,
             "links": {"x": "https://x.com/alpha_off"},
             "members": ["A One", "A Two", "A Three"],
             "memberProfiles": [
                 {"name": "A One", "nameKo": "에이원", "photo": "assets/teams/a1.webp", "xUrl": "https://x.com/aa1"},
                 {"name": "A Two", "nameKo": "에이투", "photo": "assets/teams/a2.webp", "xUrl": "https://x.com/aa2"},
                 {"name": "A Three", "nameKo": "에이쓰리", "photo": "assets/teams/a3.webp", "xUrl": "https://x.com/aa3"},
             ]},
            {"name": "BETA", "photo": "assets/teams/beta.webp", "memberCount": 4,
             "members": ["B One", "B Two", "B Three", "B Four"],
             "memberProfiles": [
                 {"name": "B One", "nameKo": "비원", "photo": "assets/teams/b1.webp", "xUrl": "https://x.com/bb1"},
                 {"name": "Bee Two", "nameKo": "비투", "photo": "assets/teams/b2.webp", "xUrl": "https://x.com/bb2"},
             ]},
            {"name": "GAMMA", "photo": "assets/teams/gamma.webp", "memberCount": 1,
             "members": ["G One"],
             "memberProfiles": [
                 {"name": "G One", "nameKo": "지원", "photo": "assets/teams/g1.webp", "xUrl": "https://x.com/gg1"},
             ]},
        ]}

    def _social(self):
        return {"teams": {
            "alpha": {"name": "ALPHA", "x": "https://x.com/alpha_social"},
            "beta": {"name": "BETA", "x": "https://x.com/beta_social"},
        }}

    def test_merge_rule_handle_match_dedupe_partial_and_unmatched(self):
        results = [
            {"handle": "@AA1", "followers": 1200, "checkedAt": "2026-12-27"},
            {"handle": "https://x.com/aa1", "followers": 1500, "checkedAt": "2026-12-28"},  # 최신값 승리
            {"handle": "aa2", "followers": "2.3万"},
            {"handle": "aa3", "followers": "12,345"},
            {"handle": "bb1", "followers": 500},
            {"name": "Bee Two", "team": "BETA", "followers": 700},  # handle 없이 team+name 매칭
            {"handle": "unknown999", "followers": 99999},           # 프로필에 없음 → 버림
            {"handle": "bb2", "followers": "N/A"},                  # 숫자 아님 → 버림
            {"handle": "bb2", "followers": -5},                     # 음수 → 버림
        ]
        doc, stats = followers.build_document(self._profiles(), self._social(), results, "2026-12-28", NOW)
        self.assertIs(doc["isSample"], False)
        self.assertEqual(doc["note"], followers.REAL_NOTE)
        self.assertEqual(doc["checkedAt"], "2026-12-28")
        self.assertEqual(stats["raw"], 9)
        self.assertEqual(stats["invalid"], 2)
        self.assertEqual(stats["unmatched"], 1)
        self.assertEqual(stats["duplicates"], 1)
        self.assertEqual(stats["matched"], 5)

        by_handle = {m["handle"]: m for m in doc["members"]}
        self.assertEqual(by_handle["aa1"]["followers"], 1500)
        self.assertEqual(by_handle["aa2"]["followers"], 23000)
        self.assertEqual(by_handle["aa3"]["followers"], 12345)
        self.assertEqual(by_handle["bb1"]["followers"], 500)
        self.assertEqual(by_handle["bb2"]["followers"], 700)
        self.assertNotIn("unknown999", by_handle)
        self.assertEqual([m["rank"] for m in doc["members"]], [1, 2, 3, 4, 5])
        self.assertEqual(doc["members"][0]["handle"], "aa2")

        teams = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(set(teams), {"ALPHA", "BETA"})  # GAMMA 는 수집 0명 → 빠짐
        self.assertEqual(teams["ALPHA"]["followersSum"], 1500 + 23000 + 12345)
        self.assertEqual(teams["ALPHA"]["countedMembers"], 3)
        self.assertEqual(teams["ALPHA"]["memberCount"], 3)
        self.assertIs(teams["ALPHA"]["partial"], False)
        self.assertEqual(teams["ALPHA"]["officialX"], "https://x.com/alpha_off")  # 프로필 공식 X 우선
        self.assertEqual(teams["BETA"]["followersSum"], 1200)
        self.assertEqual(teams["BETA"]["countedMembers"], 2)
        self.assertEqual(teams["BETA"]["memberCount"], 4)
        self.assertIs(teams["BETA"]["partial"], True)
        self.assertEqual(teams["BETA"]["officialX"], "https://x.com/beta_social")  # 팀 소셜에서 보완
        self.assertEqual([t["name"] for t in doc["teams"]], ["ALPHA", "BETA"])
        self.assertEqual(doc["counts"], {"members": 5, "teams": 2, "partialTeams": 1, "fullTeams": 1})

    def test_duplicate_handle_picks_matching_team_member(self):
        profiles = {"teams": [{"name": "T1", "memberCount": 1, "members": ["X"], "memberProfiles": [
            {"name": "X", "nameKo": "엑스", "xUrl": "https://x.com/shared"}]},
            {"name": "T2", "memberCount": 1, "members": ["Y"], "memberProfiles": [
                {"name": "Y", "nameKo": "와이", "xUrl": "https://x.com/shared"}]}]}
        doc, _ = followers.build_document(profiles, {}, [
            {"handle": "shared", "followers": 100, "team": "T2"}], "2026-12-28", NOW)
        self.assertEqual(len(doc["members"]), 1)
        self.assertEqual(doc["members"][0]["team"], "T2")

    def test_parse_followers_formats(self):
        self.assertEqual(followers.parse_followers("12.3万"), 123000)
        self.assertEqual(followers.parse_followers("1,234"), 1234)
        self.assertEqual(followers.parse_followers("1.2K"), 1200)
        self.assertEqual(followers.parse_followers(0), 0)
        self.assertIsNone(followers.parse_followers("N/A"))
        self.assertIsNone(followers.parse_followers(-1))
        self.assertIsNone(followers.parse_followers(True))
        self.assertEqual(followers.norm_handle("https://x.com/@Some_One/"), "some_one")
        self.assertEqual(followers.norm_handle("@Some_One"), "some_one")
        self.assertEqual(followers.norm_handle("https://x.com/Someone/status/123"), "someone")

    def test_sample_builder_on_live_profiles_marks_sample(self):
        profiles = json.loads(read("data/idol_team_profiles.json"))
        social = json.loads(read("data/team_social.json"))
        doc, _ = followers.build_sample_document(profiles, social, "2026-12-28", NOW)
        self.assertIs(doc["isSample"], True)
        self.assertEqual(doc["note"], "샘플 데이터 — 수집 중")
        self.assertGreaterEqual(len(doc["members"]), 20)
        self.assertLessEqual(len(doc["members"]), 30)
        self.assertGreaterEqual(doc["counts"]["partialTeams"], 1)
        self.assertGreaterEqual(doc["counts"]["fullTeams"], 1)
        # 같은 입력은 같은 샘플 숫자(재현 가능)
        doc2, _ = followers.build_sample_document(profiles, social, "2026-12-28", NOW)
        self.assertEqual(doc, doc2)

    def test_promote_html_flips_robots_only_for_real_data(self):
        html = read("ranking.html")
        self.assertIn('<meta name="robots" content="noindex,follow">', html)
        self.assertEqual(followers.promote_html(html, True), html)
        promoted = followers.promote_html(html, False)
        self.assertIn('<meta name="robots" content="index,follow">', promoted)
        self.assertNotIn("noindex", promoted)

    def test_cli_reads_result_files_and_writes_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "result_a.json").write_text(json.dumps([
                {"handle": "aa1", "followers": 1111, "checkedAt": "2026-12-28"},
                {"handle": "bb1", "followers": 2222, "checkedAt": "2026-12-28"},
            ]), encoding="utf-8")
            (tmp_path / "result_b.json").write_text(json.dumps([
                {"handle": "aa2", "followers": 3333, "checkedAt": "2026-12-28"},
            ]), encoding="utf-8")
            profiles_path = tmp_path / "profiles.json"
            profiles_path.write_text(json.dumps(self._profiles(), ensure_ascii=False), encoding="utf-8")
            out_path = tmp_path / "out.json"
            html_path = tmp_path / "ranking.html"
            html_path.write_text('<meta name="robots" content="noindex,follow">', encoding="utf-8")
            code = followers.main([
                "--results", str(tmp_path),
                "--profiles", str(profiles_path),
                "--team-social", str(tmp_path / "none.json"),
                "--out", str(out_path),
                "--html", str(html_path),
                "--checked-at", "2026-12-28",
                "--now", "2026-12-28T05:30:00+09:00",
            ])
            self.assertEqual(code, 0)
            doc = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertIs(doc["isSample"], False)
            self.assertEqual(doc["counts"]["members"], 3)
            self.assertEqual({t["name"] for t in doc["teams"]}, {"ALPHA", "BETA"})
            self.assertIn('content="index,follow"', html_path.read_text(encoding="utf-8"))
            # 결과 파일이 없으면 지어내지 않고 실패한다 — 실제 ranking.html 도 건드리지 않는다
            self.assertEqual(followers.main([
                "--results", str(tmp_path / "empty"), "--profiles", str(profiles_path),
                "--out", str(out_path)],), 2)
            self.assertIn('<meta name="robots" content="noindex,follow">', read("ranking.html"))


class RankingPageTests(unittest.TestCase):
    def setUp(self):
        self.html = read("ranking.html")
        self.head = head_of(self.html)
        self.js = read("assets/ranking.js")
        self.css = read("assets/ranking.css")
        self.landing_css = read("assets/landing.css")
        self.ja = read("ranking-ja.html")

    def test_static_ko_ja_pairs_are_clean(self):
        ko = re.findall(r'data-ko="([^"]+)"', self.html)
        ja = re.findall(r'data-ja="([^"]+)"', self.html)
        self.assertEqual(len(ko), len(ja))
        self.assertGreater(len(ko), 20)
        for v in ko:
            self.assertFalse(JA.search(v), v)
        for v in ja:
            self.assertFalse(HANGUL.search(v), v)

    def test_required_tabs_regions_and_sample_banner(self):
        for needle in ('id="rk-panel-members"', 'id="rk-panel-teams"', 'id="rk-member-list"',
                       'id="rk-team-list"', 'id="rk-search"', 'id="rk-team-filter"',
                       'id="rk-member-result"', 'id="rk-team-result"', 'id="rk-member-empty"',
                       'id="rk-team-empty"', 'id="lang-toggle"', 'id="loading"',
                       'id="load-error"', 'id="retry-btn"', 'id="rk-checked-at"',
                       'id="rk-member-count"', 'id="rk-team-count"', 'id="rk-partial-count"',
                       'id="ranking-sample-banner"', 'id="rk-asof"',
                       'data-rk-tab="members"', 'data-rk-tab="teams"', 'role="tablist"',
                       'role="tab"', 'role="tabpanel"', 'aria-selected="true"', 'aria-selected="false"',
                       'aria-current="page"', 'data-page="ranking.html"'):
            self.assertIn(needle, self.html, needle)
        # 샘플 표시는 화면에 눈에 보이게(숨김 아님) + 문구
        banner = self.html.split('id="ranking-sample-banner"', 1)[1].split(">", 1)[1]
        self.assertNotIn("hidden", self.html.split('id="ranking-sample-banner"', 1)[1].split(">", 1)[0])
        self.assertIn("샘플 데이터 — 수집 중", banner)
        self.assertIn("실제 수치가 아닙니다", banner)
        # 탭 이름 · 집계 시점 · 하단 참고값 안내
        self.assertIn("data-ko=\"👤 멤버 랭킹\" data-ja=\"👤 メンバーランキング\"", self.html)
        self.assertIn("data-ko=\"👥 그룹 합계 랭킹\" data-ja=\"👥 グループ合計ランキング\"", self.html)
        self.assertIn("집계 시점: 2026-12-28", self.html)
        self.assertIn("데이터는 참고값입니다", self.html)
        self.assertIn("データは参考値です", self.html)
        self.assertIn("일부 집계", self.html)
        self.assertIn("一部集計", self.html)

    def test_nav_and_footer_links(self):
        hero = self.html.split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
        for href in ("idol-stay.html", "venues.html", "planner.html", "top.html", "ranking.html"):
            self.assertIn('href="%s"' % href, hero, href)
        for href in ('idol-stay.html', 'venues.html', 'planner.html', 'top.html', 'rookies.html',
                     'board.html', 'shop.html', 'groupbuy.html', 'ads.html', 'anniversary.html',
                     'oshi-board.html', 'legal.html'):
            self.assertIn('href="%s' % href, self.html, href)
        self.assertIn('id="lang-toggle"', self.html)

    def test_seo_head_jsonld_and_ga4_follow_existing_rules(self):
        head = self.head
        title = re.search(r"<title>(.*?)</title>", head, re.S).group(1)
        desc = meta(head, "name", "description")
        self.assertEqual(title, "오시스테 · 🏆 멤버·그룹 X 팔로워 랭킹")
        self.assertTrue(desc and len(desc) >= 40)
        self.assertIsNone(JA.search(desc))
        self.assertIsNone(JA.search(title))
        self.assertEqual(meta(head, "property", "og:site_name"), "오시스테 (推しステ)")
        self.assertEqual(meta(head, "property", "og:locale"), "ko_KR")
        self.assertEqual(meta(head, "property", "og:locale:alternate"), "ja_JP")
        self.assertEqual(meta(head, "property", "og:title"), title)
        self.assertEqual(meta(head, "name", "twitter:title"), title)
        self.assertEqual(meta(head, "property", "og:description"), desc)
        self.assertEqual(meta(head, "name", "twitter:description"), desc)
        self.assertEqual(meta(head, "name", "author"), "오시스테 (Oshiste)")
        self.assertEqual(meta(head, "property", "og:url"), "https://oshiste.com/ranking.html")
        self.assertIn('<link rel="canonical" href="https://oshiste.com/ranking.html">', head)
        self.assertIn('<link rel="alternate" hreflang="ko" href="https://oshiste.com/ranking.html">', head)
        self.assertIn('<link rel="alternate" hreflang="ja" href="https://oshiste.com/ranking-ja.html">', head)
        self.assertIn('<link rel="alternate" hreflang="x-default" href="https://oshiste.com/ranking.html">', head)
        # 샘플 데이터 동안은 검색 색인을 막는다(실제 데이터가 들어오면 sync 스크립트가 index 로 바꾼다).
        self.assertEqual(meta(head, "name", "robots"), "noindex,follow")
        self.assertIn('<meta name="color-scheme" content="dark light">', head)
        self.assertIn("G-G7CJCNWMYN", head)
        self.assertEqual(head.count("G-G7CJCNWMYN"), 2)  # script src + gtag('config')
        self.assertIn("gtag('set', 'send_page_view', false);", head)
        self.assertIn("gtag('event', 'page_view', { site_language:", head)
        self.assertEqual(head.count("googletagmanager.com/gtag/js?id=G-G7CJCNWMYN"), 1)
        self.assertIn('<script src="assets/ga4-events.js?v=20261227" defer></script>', head)
        self.assertEqual(head.count('<meta name="google-site-verification" content="sYOV-07I9zbLm1mX8ibwmbPmfDalwxr930BxmKNOGNU" />'), 1)
        # JSON-LD 1블록 · WebSite + CollectionPage + BreadcrumbList · 샘플 팔로워 숫자는 구조화 데이터에 넣지 않는다
        blocks = LD_RE.findall(self.html)
        self.assertEqual(len(blocks), 1)
        doc = json.loads(blocks[0])
        self.assertEqual(doc["@context"], "https://schema.org")
        graph = doc["@graph"]
        self.assertEqual([n["@type"] for n in graph], ["WebSite", "CollectionPage", "BreadcrumbList"])
        site, page, crumb = graph
        self.assertEqual(site["@id"], "https://oshiste.com/idol-stay.html#website")
        self.assertEqual(page["@id"], "https://oshiste.com/ranking.html#webpage")
        self.assertEqual(page["url"], "https://oshiste.com/ranking.html")
        self.assertEqual(page["name"], title)
        self.assertEqual(page["description"], desc)
        self.assertEqual(page["isPartOf"], {"@id": "https://oshiste.com/idol-stay.html#website"})
        self.assertEqual(crumb["itemListElement"][0]["item"], "https://oshiste.com/idol-stay.html")
        self.assertEqual(crumb["itemListElement"][1]["item"], "https://oshiste.com/ranking.html")
        self.assertNotIn("followers", blocks[0].lower())
        for value in ("954423", "954,423", "412430", "412,430"):
            self.assertNotIn(value, blocks[0])
        # 샘플 숫자가 JSON-LD 에 새지 않도록 문자열이 정밀하게 한국어만 포함하는지 확인
        def walk_str(obj):
            if isinstance(obj, dict):
                for v in obj.values():
                    yield from walk_str(v)
            elif isinstance(obj, list):
                for v in obj:
                    yield from walk_str(v)
            elif isinstance(obj, str):
                yield obj
        for s in walk_str(doc):
            if "alternateName" in s:
                continue
            if s in ("推しステ",):
                continue
            self.assertIsNone(JA.search(s.replace("推しステ", "")), s)

    def test_scripts_loading_order_and_shared_design(self):
        # lang-detect 가 head 첫 script
        first = self.head.find("<script src=")
        self.assertNotEqual(first, -1)
        self.assertTrue(self.head[first:].startswith('<script src="assets/lang-detect.js?v=20261226"></script>'))
        self.assertIn('<link rel="stylesheet" href="assets/landing.css?v=20261224">', self.head)
        self.assertIn('<link rel="stylesheet" href="assets/ranking.css?v=20261228">', self.head)
        self.assertIn('<script src="assets/landing.js?v=20261226" defer></script>', self.html)
        self.assertIn('<script src="assets/ranking.js?v=20261228" defer></script>', self.html)
        self.assertIn("OshisteLang.detect", self.js)

    def test_js_reads_data_and_renders_both_rankings(self):
        self.assertIn('DATA_URL = "data/idol_member_followers.json"', self.js)
        for needle in ("filteredMembers", "rk-team-filter", "rk-search", "data-rk-tab",
                       "rk-member-list", "rk-team-list", "isSample", "checkedAt",
                       "일부 집계", "一部集計", "공식 X", "公式X", "handle", "teamKey",
                       "localStorage", "OshisteGA4", "idol-stay.html?team=",
                       "target=\"_blank\"", "rel=\"noopener noreferrer\""):
            self.assertIn(needle, self.js, needle)
        self.assertIn('suffix: "만"', self.js)
        self.assertIn('suffix: "万"', self.js)
        self.assertIn('(lang === "ja" ? "万" : "만")', self.js)
        # 외부 링크는 새 탭 + noopener, HTML 은 escape
        self.assertIn("function esc(", self.js)
        self.assertNotIn("innerHTML = state", self.js)
        self.assertNotIn("eval(", self.js)
        self.assertNotIn("miniapp/", self.html + self.js)
        self.assertNotIn("sena-office", self.html + self.js)
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertEqual(idol.public_safety_violations(self.js), [])

    def test_css_mobile_tab_target_44px_and_design_tokens(self):
        # 탭 칩 44px 이상 (모바일 390x844)
        tab_rule = re.search(r"\.rk-tab\s*\{([^}]*)\}", self.css, re.S).group(1)
        heights = [int(x) for x in re.findall(r"(?:min-height|height)\s*:\s*(\d+)px", tab_rule)]
        self.assertTrue(heights and all(h >= 44 for h in heights), heights)
        # 기존 팔레트·폰트 토큰을 그대로 쓴다(새 디자인 체계 없음)
        for token in ("var(--accent)", "var(--pink-soft)", "var(--mint-soft)", "var(--amber-soft)", "var(--line)"):
            self.assertIn(token, self.css)
        self.assertIn("Hiragino Maru Gothic ProN", self.landing_css)
        self.assertIn("ヒラギノ丸ゴ ProN", self.landing_css)
        for color in ("#FFFDFB", "#F2789B", "#A8E6CF"):
            self.assertIn(color, self.landing_css)
        # JA 탭 글자가 넘치지 않도록 언어별 크기 조정이 있다
        self.assertIn('html[data-lang="ja"] .rk-tab', self.css)
        # 순위 행·배지 스타일
        for cls in (".rank-list", ".rank-row", ".rank-no", ".rank-ava", ".rank-name",
                    ".rank-team", ".rank-badge.partial", ".rank-badge.full", ".rank-count",
                    ".rank-exact", ".rk-sample-banner", ".rk-asof", ".rk-controls", ".rk-search"):
            self.assertIn(cls, self.css, cls)

    def test_ja_stub_entry_is_japanese_only_and_redirects(self):
        self.assertTrue(self.ja.startswith('<!DOCTYPE html>\n<html lang="ja" data-lang="ja">'))
        self.assertEqual(HANGUL.findall(self.ja), [])
        self.assertIn('<link rel="canonical" href="https://oshiste.com/ranking-ja.html">', self.ja)
        self.assertIn('<link rel="alternate" hreflang="ko" href="https://oshiste.com/ranking.html">', self.ja)
        self.assertNotIn("http-equiv", self.ja)  # meta refresh 금지(X 카드 크롤러)
        self.assertIn('window.location.replace("ranking.html?" + rest.join("&"))', self.ja)
        self.assertIn('href="ranking.html?lang=ja"', self.ja)
        self.assertIn('window.OshisteLang.save("ja")', self.ja)
        self.assertIn('<script src="assets/lang-detect.js?v=20261226"></script>', self.ja)
        self.assertIn("og-image-ja.png", self.ja)


class RankingNavTests(unittest.TestCase):
    PAGE_TARGETS = (
        "venues.html", "top.html", "anniversary.html", "planner.html", "oshi-board.html",
        "rookies.html", "idol-stay.html", "config/idol_stay_template.html",
        "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html", "osaka-artist.html",
        "osaka-oshi.html", "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html",
        "amemura-beyond.html", "osaka-today.html",
    )
    ANCHOR = '<a class="hero-board" href="ranking.html" data-ko="🏆 랭킹" data-ja="🏆 ランキング">🏆 랭킹</a>'

    def test_every_page_nav_has_ranking_link_in_hero(self):
        for name in self.PAGE_TARGETS:
            text = read(name)
            hero = text.split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
            self.assertIn(self.ANCHOR, hero.replace("\n", "").replace("        ", "").replace("      ", ""), name)
            self.assertEqual(idol.public_safety_violations(text), [], name)

    def test_ranking_link_keeps_existing_nav_order(self):
        # idol-stay 계열: 기념일 뒤, 0건 메뉴(게시판…) 앞
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            text = read(name)
            i_ann = text.index('href="anniversary.html"')
            i_rk = text.index('href="ranking.html"')
            i_ads = text.index('href="ads.html"')
            self.assertLess(i_ann, i_rk, name)
            self.assertLess(i_rk, i_ads, name)
        # 랜딩: top.html 뒤
        for name in ("osaka-kpop.html", "osaka-today.html"):
            text = read(name)
            self.assertLess(text.index('href="top.html"'), text.index('href="ranking.html"'), name)
        # rookies: 현재 페이지(rookies) 앞
        text = read("rookies.html")
        self.assertLess(text.index('href="ranking.html"'), text.index('href="rookies.html"'), "rookies.html")

    def test_robots_allows_ranking_pages(self):
        robots = read("robots.txt")
        self.assertIn("Allow: /ranking.html", robots)
        self.assertIn("Allow: /ranking-ja.html", robots)


if __name__ == "__main__":
    unittest.main()
