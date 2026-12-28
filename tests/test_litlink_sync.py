"""오프라인 단위 테스트: lit.link·linktr.ee 토큰0 공식 파싱 파이프라인(T-398).

- linktr.ee `__NEXT_DATA__` 파서
- 공식 사이트 카드 추출(회사·프로덕션 제외)
- 멤버 섹션(MEMBER 머리글 + SNS 라벨 카드) · 텍스트 카드 @handle 멤버
- 빈 칸만 채우기(기존 값 덮어쓰기 0) · 충돌은 기록만
- 제거된 12개 X 핸들 재유입 차단 · liveidol.blog/idol-report.com 금지
- 프로필 links 는 https 만(테스트 규칙과 동일)
- A0(evidence 에만 lit.link) 대상 탐지 · 상태 파일 왕복
네트워크는 쓰지 않는다.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import litlink_parse as lp  # noqa: E402
import sync_litlink_profiles as sp  # noqa: E402


def _flight_html(title: str, sns: list, profile_links: list) -> str:
    obj = {"snsIconLinks": sns, "profileLinks": profile_links}
    fl = "1:" + json.dumps(obj, ensure_ascii=False)
    return ("<html><head><meta property=\"og:title\" content=\"" + title + " lit.link\" />"
            "</head><body><script>self.__next_f.push([1,"
            + json.dumps(fl, ensure_ascii=False) + "])</script></body></html>")


def _btn(title, url, url_type="others", description=""):
    return {"linkType": "button", "buttonLink": {"title": title, "description": description,
                                                  "url": url, "urlType": url_type}}


def _text(title, description=""):
    return {"linkType": "text", "textLink": {"title": title, "description": description}}


def _img(title, url, url_type="others", description=""):
    return {"linkType": "image", "imageLink": {"profileImages": [
        {"title": title, "description": description, "url": url, "urlType": url_type}]}}


class LinktrParserTests(unittest.TestCase):
    HTML = (
        '<html><head><meta property="og:title" content="sample Official: TikTok, Instagram | Linktree">'
        '</head><body><script id="__NEXT_DATA__" type="application/json">'
        + json.dumps({"props": {"pageProps": {
            "pageTitle": "@sample_idol",
            "account": {"pageTitle": "@sample_idol", "socialLinks": []},
            "links": [
                {"type": "TWITTER_STATUS_LATEST", "title": "Twitter ",
                 "url": "https://mobile.twitter.com/Sample_idol?ref_src=twsrc%5Egoogle"},
                {"type": "CLASSIC", "title": "Instagram",
                 "url": "https://www.instagram.com/sample_idol/?hl=ja"},
                {"type": "CLASSIC", "title": "TikTok",
                 "url": "https://www.tiktok.com/@sample_idol?_t=123"},
                {"type": "YOUTUBE_CHANNEL", "title": "YouTube",
                 "url": "https://youtube.com/@sample_yt?si=abc"},
                {"type": "CLASSIC", "title": "公式HP", "url": "https://sample-idol.jp/"},
            ],
        }}}, ensure_ascii=False)
        + "</script></body></html>"
    )

    def test_parse_linktr_next_data(self):
        p = lp.parse_linktr(self.HTML)
        self.assertEqual(p["title"], "sample_idol")
        self.assertEqual(p["sns"]["x"], "https://x.com/Sample_idol")
        self.assertEqual(p["sns"]["instagram"], "https://www.instagram.com/sample_idol/")
        self.assertEqual(p["sns"]["tiktok"], "https://www.tiktok.com/@sample_idol")
        self.assertEqual(p["sns"]["youtube"], "https://www.youtube.com/@sample_yt")
        self.assertEqual(len(p["links"]), 5)
        self.assertEqual(p["links"][0]["kind"], "link")

    def test_parse_profile_page_routes_by_host(self):
        p = lp.parse_profile_page("https://linktr.ee/sample_idol", self.HTML)
        self.assertEqual(p["sns"]["x"], "https://x.com/Sample_idol")
        html = _flight_html("サンプル", [{"type": "x", "url": "https://twitter.com/sample_x"}], [])
        p2 = lp.parse_profile_page("https://lit.link/sample", html)
        self.assertEqual(p2["sns"]["x"], "https://x.com/sample_x")

    def test_parse_linktr_without_next_data_is_empty(self):
        p = lp.parse_linktr("<html><body>no data</body></html>")
        self.assertEqual(p["sns"], {})
        self.assertEqual(p["links"], [])


class OfficialSiteTests(unittest.TestCase):
    def test_extract_from_labeled_button(self):
        parsed = {"links": [{"kind": "button", "title": "公式サイトはこちら", "description": "",
                             "url": "https://sample-idol.jp/", "urlType": "others"}]}
        self.assertEqual(lp.extract_official_site(parsed), "https://sample-idol.jp/")

    def test_rejects_company_and_production_site(self):
        parsed = {"links": [
            {"kind": "button", "title": "豊国荘クリエイティブ合同会社ホームページ", "description": "",
             "url": "https://www.toyokuniso.co.jp/", "urlType": "others"},
            {"kind": "button", "title": "ハイシープロダクション公式HP", "description": "",
             "url": "https://production-studio-hide-and-seek.com/group/hinaten/", "urlType": "others"},
        ]}
        self.assertEqual(lp.extract_official_site(parsed), "")

    def test_rejects_sns_and_forbidden_hosts(self):
        parsed = {"links": [
            {"kind": "button", "title": "公式X", "description": "", "url": "https://x.com/foo",
             "urlType": "x"},
            {"kind": "button", "title": "公式サイト", "description": "",
             "url": "https://liveidol.blog/group/1", "urlType": "others"},
            {"kind": "button", "title": "Official Web Site", "description": "",
             "url": "https://sample.world/", "urlType": "others"},
        ]}
        self.assertEqual(lp.extract_official_site(parsed), "https://sample.world/")


class MemberExtractionTests(unittest.TestCase):
    def test_member_section_with_sns_label_cards(self):
        profile_links = [
            _text("", "◤◢ SAMPLE MEMBER ◤◢"),
            _img("卯兎りりな", "", "none"),
            _img("X", "https://twitter.com/ririna_sample", "x"),
            _img("Instagram", "https://www.instagram.com/ririna_sample", "instagram"),
            _img("TikTok", "https://www.tiktok.com/@ririna_sample", "tiktok"),
            _img("櫻木まりあ", "", "none"),
            _img("", "https://www.instagram.com/maria_sample", "instagram"),
            _btn("official X", "https://twitter.com/sample_official", "x"),
        ]
        sns = [{"type": "x", "url": "https://twitter.com/sample_official"},
               {"type": "instagram", "url": "https://www.instagram.com/sample_official/"},
               {"type": "youtube", "url": "https://www.youtube.com/@sample_official"},
               {"type": "tiktok", "url": "https://www.tiktok.com/@sample_official"}]
        parsed = lp.parse_litlink(_flight_html("サンプル", sns, profile_links))
        members = lp.extract_members(parsed)
        self.assertEqual([m["name"] for m in members], ["卯兎りりな", "櫻木まりあ"])
        self.assertEqual(members[0]["xUrl"], "https://x.com/ririna_sample")
        self.assertEqual(members[0]["instagramUrl"], "https://www.instagram.com/ririna_sample/")
        self.assertEqual(members[0]["tiktokUrl"], "https://www.tiktok.com/@ririna_sample")
        self.assertEqual(members[1]["instagramUrl"], "https://www.instagram.com/maria_sample/")
        # 팀 공식 X 는 멤버에 붙지 않는다
        self.assertNotIn("xUrl", members[1])

    def test_member_cards_with_x_url_and_team_official_guard(self):
        profile_links = [
            _text("", "MEMBER"),
            _img("高橋よいしょ", "https://twitter.com/yoisho_sample", "x", "X（旧Twitter）"),
            _img("巫ちふみ", "https://twitter.com/chifumi_sample", "x", "X（旧Twitter）"),
            _img("official X", "", "none"),
        ]
        sns = [{"type": "x", "url": "https://twitter.com/sample_official"},
               {"type": "instagram", "url": "https://www.instagram.com/sample_official/"},
               {"type": "youtube", "url": "https://www.youtube.com/@sample_official"},
               {"type": "tiktok", "url": "https://www.tiktok.com/@sample_official"}]
        parsed = lp.parse_litlink(_flight_html("サンプル", sns, profile_links))
        members = lp.extract_members(parsed)
        self.assertEqual([m["name"] for m in members], ["高橋よいしょ", "巫ちふみ"])
        self.assertEqual(members[0]["xUrl"], "https://x.com/yoisho_sample")

    def test_text_card_handle_members(self):
        profile_links = [
            _text("猫宮るい", "ねこみや るい ■@osahoto_rui ■担当カラー：撫子色 ■誕生日：6/11"),
            _text("乙咲ひより", "おとさき ひより ■@osahoto_hiyori ■担当カラー：紫苑色 ■誕生日：8/23"),
            _text("【 物販情報 】", "2026.04.24更新 毎週月曜日 定期公演"),
        ]
        parsed = lp.parse_litlink(_flight_html("サンプル", [], profile_links))
        members = lp.extract_members(parsed)
        self.assertEqual([m["name"] for m in members], ["猫宮るい", "乙咲ひより"])
        self.assertEqual(members[0]["xUrl"], "https://x.com/osahoto_rui")

    def test_recruit_heading_not_a_member_section(self):
        profile_links = [_text("メンバー募集中", "詳細はこちら"), _img("店舗", "https://x.com/shop", "x")]
        parsed = lp.parse_litlink(_flight_html("サンプル", [], profile_links))
        self.assertEqual(lp.extract_members(parsed), [])

    def test_removed_handle_never_becomes_member(self):
        profile_links = [
            _text("猫宮るい", "■@alice_kyunpani ■担当"),
            _text("乙咲ひより", "■@osahoto_hiyori ■担当"),
        ]
        parsed = lp.parse_litlink(_flight_html("サンプル", [], profile_links))
        self.assertEqual(lp.extract_members(parsed), [])  # 1명만 남으면 묶음이 아니므로 빈 목록


class DenylistAndForbiddenTests(unittest.TestCase):
    REMOVED = ("0start_u_u", "alice_kyunpani", "kimikyun_kohana", "kokoha_villain",
               "lastscene_uyu", "nanimono_azusa", "starnote_riosan", "lastscene_azusa",
               "rimu_heroines", "yachirincho", "melnoir_elu", "ai_festive")

    def test_all_twelve_handles_blocked(self):
        self.assertEqual(len(lp.REMOVED_X_HANDLES), 12)
        for h in self.REMOVED:
            self.assertTrue(lp.is_removed_handle(h), h)
            self.assertTrue(lp.is_removed_handle("https://x.com/" + h.upper()))
        self.assertFalse(lp.is_removed_handle("someone_else"))

    def test_forbidden_domains(self):
        self.assertTrue(lp.is_forbidden_url("https://liveidol.blog/group/123"))
        self.assertTrue(lp.is_forbidden_url("https://www.idol-report.com/article"))
        self.assertFalse(lp.is_forbidden_url("https://lit.link/foo"))
        self.assertFalse(lp.is_forbidden_url("https://x.com/foo"))

    def test_removed_x_not_added_by_compute_fills(self):
        profile = {"name": "X", "links": {"link": "https://lit.link/x"}}
        parsed = {"title": "X", "sns": {"x": "https://x.com/0start_u_u",
                                        "instagram": "https://www.instagram.com/ok_idol/"},
                  "links": []}
        new_links, added, conflicts, _ = sp.compute_fills(profile, parsed, "https://lit.link/x")
        self.assertNotIn("x", added)
        self.assertEqual(added.get("instagram"), "https://www.instagram.com/ok_idol/")
        self.assertNotIn("x", new_links or {})


class ComputeFillsTests(unittest.TestCase):
    def setUp(self):
        sns = [
            {"type": "x", "url": "https://twitter.com/sample_official"},
            {"type": "instagram", "url": "https://www.instagram.com/sample_official/"},
            {"type": "youtube", "url": "https://www.youtube.com/@sample_official"},
            {"type": "tiktok", "url": "https://www.tiktok.com/@sample_official"},
        ]
        profile_links = [
            _btn("公式サイト", "https://sample-idol.jp/"),
            _text("", "MEMBER"),
            _img("花村いち", "https://twitter.com/m1_sample", "x"),
            _img("花村にい", "https://twitter.com/m2_sample", "x"),
        ]
        self.parsed = lp.parse_litlink(_flight_html("サンプルガールズ", sns, profile_links))
        self.assertEqual(self.parsed["sns"]["x"], "https://x.com/sample_official")

    def test_only_empty_fields_filled_and_conflicts_reported(self):
        profile = {"name": "サンプルガールズ",
                   "links": {"x": "https://x.com/sample_official",
                             "instagram": "https://www.instagram.com/other_official/"}}
        new_links, added, conflicts, minfo = sp.compute_fills(profile, self.parsed,
                                                              "https://lit.link/sample")
        self.assertEqual(added["link"], "https://lit.link/sample")
        self.assertEqual(added["youtube"], "https://www.youtube.com/@sample_official")
        self.assertEqual(added["tiktok"], "https://www.tiktok.com/@sample_official")
        self.assertEqual(added["official"], "https://sample-idol.jp/")
        self.assertNotIn("x", added)
        self.assertNotIn("instagram", added)
        # 기존 instagram 은 그대로(덮어쓰기 0) + 충돌 기록만
        self.assertEqual(new_links["instagram"], "https://www.instagram.com/other_official/")
        self.assertEqual([c["key"] for c in conflicts], ["instagram"])
        self.assertEqual(minfo["newMembers"], ["花村いち", "花村にい"])

    def test_existing_litlink_not_replaced_and_no_site_when_present(self):
        profile = {"name": "サンプルガールズ",
                   "links": {"link": "https://lit.link/sample",
                             "official": "https://existing.example/",
                             "x": "https://x.com/sample_official",
                             "instagram": "https://www.instagram.com/sample_official/",
                             "youtube": "https://www.youtube.com/@sample_official",
                             "tiktok": "https://www.tiktok.com/@sample_official"},
                   "members": ["花村いち", "花村にい"]}
        new_links, added, conflicts, minfo = sp.compute_fills(profile, self.parsed,
                                                              "https://lit.link/sample")
        self.assertEqual(added, {})
        self.assertIsNone(new_links)
        self.assertEqual(minfo.get("newMembers"), None)
        self.assertEqual(conflicts, [])

    def test_site_key_kept_when_only_site_exists(self):
        profile = {"name": "サンプルガールズ",
                   "links": {"site": "https://existing.example/"}}
        _, added, _, _ = sp.compute_fills(profile, self.parsed, "https://lit.link/sample")
        self.assertNotIn("official", added)

    def test_http_official_site_not_added(self):
        parsed = {"title": "X", "sns": {},
                  "links": [_btn("公式HP", "http://legacy.example/")]}
        profile = {"name": "X", "links": {"link": "https://lit.link/x"}}
        _, added, _, _ = sp.compute_fills(profile, parsed, "https://lit.link/x")
        self.assertNotIn("official", added)

    def test_forbidden_domain_sns_not_added(self):
        parsed = {"title": "X", "sns": {"x": "https://x.com/ok_handle"},
                  "links": [_btn("公式サイト", "https://idol-report.com/x")]}
        profile = {"name": "X", "links": {"link": "https://lit.link/x"}}
        _, added, _, _ = sp.compute_fills(profile, parsed, "https://lit.link/x")
        self.assertEqual(added.get("x"), "https://x.com/ok_handle")
        self.assertNotIn("official", added)

    def test_existing_member_profiles_get_only_empty_sns_by_exact_name(self):
        profile = {"name": "サンプルガールズ",
                   "links": {"link": "https://lit.link/sample",
                             "x": "https://x.com/sample_official",
                             "instagram": "https://www.instagram.com/sample_official/",
                             "youtube": "https://www.youtube.com/@sample_official",
                             "tiktok": "https://www.tiktok.com/@sample_official",
                             "official": "https://sample-idol.jp/"},
                   "members": ["花村いち", "別人"],
                   "memberProfiles": [{"name": "花村いち", "photo": "assets/teams/s-m1.webp"},
                                      {"name": "別人", "xUrl": "https://x.com/other_person"}]}
        _, added, _, minfo = sp.compute_fills(profile, self.parsed, "https://lit.link/sample")
        self.assertEqual(added, {})
        self.assertEqual(minfo["filledMemberFields"], 1)
        mp = minfo["newMemberProfiles"]
        self.assertEqual(mp[0]["xUrl"], "https://x.com/m1_sample")
        self.assertEqual(mp[0]["photo"], "assets/teams/s-m1.webp")      # 기존 필드 보존
        self.assertEqual(mp[1]["xUrl"], "https://x.com/other_person")   # 다른 이름은 손대지 않음

    def test_no_seed_like_profile_keeps_member_profiles(self):
        profile = {"name": "NO SEED",
                   "links": {"x": "https://x.com/noseed_info"},
                   "members": ["花村いち", "花村にい"],
                   "memberProfiles": [{"name": "花村いち", "xUrl": "https://x.com/m1_noseed"},
                                      {"name": "花村にい", "xUrl": "https://x.com/m2_noseed"}]}
        new_links, added, conflicts, minfo = sp.compute_fills(profile, self.parsed,
                                                              "https://lit.link/sample")
        self.assertEqual(set(added), {"link", "instagram", "youtube", "tiktok", "official"})
        self.assertEqual(minfo.get("newMembers"), None)
        self.assertEqual(minfo.get("filledMemberFields") or 0, 0)


class ApplyChangesTests(unittest.TestCase):
    def test_apply_mirrors_to_team_row_and_never_overwrites(self):
        profile = {"name": "A", "links": {"x": "https://x.com/existing"}}
        team_row = {"name": "A", "links": {"x": "https://x.com/existing", "youtube": "https://www.youtube.com/@keep"}}
        fills = {"added": {"instagram": "https://www.instagram.com/new_idol/",
                           "youtube": "https://www.youtube.com/@new"},
                 "newMembers": ["메一", "メ二"], "newMembersKo": ["메일", "메이"],
                 "newMemberProfiles": [{"name": "메一"}, {"name": "メ二", "xUrl": "https://x.com/m2"}]}
        changed = sp.apply_changes(profile, team_row, fills)
        self.assertTrue(changed)
        self.assertEqual(profile["links"]["x"], "https://x.com/existing")
        self.assertEqual(profile["links"]["instagram"], "https://www.instagram.com/new_idol/")
        self.assertEqual(profile["members"], ["메一", "メ二"])
        self.assertEqual(profile["membersKo"], ["메일", "메이"])
        self.assertEqual(team_row["links"]["youtube"], "https://www.youtube.com/@keep")  # 기존 값 보존
        self.assertEqual(team_row["links"]["instagram"], "https://www.instagram.com/new_idol/")
        self.assertEqual(team_row["members"], ["메一", "メ二"])

    def test_apply_refuses_to_overwrite_existing_value(self):
        profile = {"name": "A", "links": {"x": "https://x.com/existing"}}
        from copy import deepcopy
        with self.assertRaises(AssertionError):
            sp.apply_changes(profile, None, {"added": {"x": "https://x.com/other"}})
        self.assertEqual(deepcopy(profile)["links"]["x"], "https://x.com/existing")


class TargetTests(unittest.TestCase):
    def test_extract_profile_url_from_evidence(self):
        self.assertEqual(sp.extract_profile_url_from_evidence("공식 lit.link lit.link/abc_idol"), "https://lit.link/abc_idol")
        self.assertEqual(sp.extract_profile_url_from_evidence("官方 https://linktr.ee/sample"), "https://linktr.ee/sample")
        self.assertEqual(sp.extract_profile_url_from_evidence("lit.link(en/Nyan_love)"), "https://lit.link/Nyan_love")
        self.assertEqual(sp.extract_profile_url_from_evidence("no link"), "")

    def test_collect_targets_priorities_and_sources(self):
        profiles = {"teams": [
            {"name": "通常チーム", "links": {"x": "https://x.com/a", "link": "https://lit.link/normal"},
             "members": ["a", "b"], "memberProfiles": [{"name": "a"}]},
            {"name": "A0チーム", "evidence": "공식 lit.link lit.link/a0team",
             "links": {"x": "https://x.com/a0"}},
            {"name": "빈프로필", "links": {"x": "https://x.com/empty", "link": "https://lit.link/empty"}},
            {"name": "소셜만", "links": {}},
            {"name": "그냥팀", "links": {"x": "https://x.com/plain"}},
        ]}
        social = {"teams": {"소셜만": {"name": "소셜만", "x": "https://lit.link/socialonly"}}}
        teams = {"teams": [{"name": "通常チーム", "eventCount": 5}, {"name": "빈프로필", "eventCount": 9}]}
        targets = sp.collect_targets(profiles, social, teams)
        by = {t["name"]: t for t in targets}
        self.assertNotIn("그냥팀", by)
        self.assertEqual(by["A0チーム"]["source"], "evidence")
        self.assertEqual(by["소셜만"]["source"], "team_social")
        self.assertEqual(by["通常チーム"]["source"], "links")
        self.assertIn("link", by["A0チーム"]["missing"])
        # 우선순위: A0 → 멤버 빈 팀 → 나머지
        self.assertEqual(targets[0]["name"], "A0チーム")
        self.assertEqual(targets[1]["name"], "빈프로필")
        self.assertNotIn("members", by["通常チーム"]["missing"])  # 멤버는 있음

    def test_forbidden_evidence_url_skipped(self):
        profiles = {"teams": [{"name": "X", "evidence": "https://liveidol.blog/group/1",
                               "links": {"x": "https://x.com/x"}}]}
        self.assertEqual(sp.collect_targets(profiles, {}, {}), [])

    def test_missing_fields_complete_team_is_empty(self):
        profile = {"name": "X", "links": {"x": "https://x.com/x", "instagram": "https://www.instagram.com/x/",
                                         "youtube": "https://www.youtube.com/@x",
                                         "tiktok": "https://www.tiktok.com/@x",
                                         "official": "https://x.jp/", "link": "https://lit.link/x"},
                   "members": ["a", "b"], "memberProfiles": [{"name": "a"}]}
        self.assertEqual(sp.missing_fields(profile), [])


class StateTests(unittest.TestCase):
    def test_state_roundtrip_and_summary(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "state.json"
            state = sp.load_state(p)
            self.assertEqual(state["checkedAt"], {})
            state["checkedAt"]["x"] = "2026-12-28T12:00:00+09:00"
            state["results"]["x"] = {"status": "ok", "added": {"x": "https://x.com/x"}}
            sp.save_state(p, state)
            again = sp.load_state(p)
            self.assertEqual(again["checkedAt"]["x"], "2026-12-28T12:00:00+09:00")
            targets = [{"teamKey": "x"}, {"teamKey": "y"}]
            s = sp.summarize(again, targets)
            self.assertEqual(s["targets"], 2)
            self.assertEqual(s["byStatus"], {"ok": 1, "unchecked": 1})

    def test_process_team_identity_mismatch_rejected(self):
        # 남의 페이지(제목·핸들 불일치)는 unverified — 채우지 않는다
        html = _flight_html("Milane Project", [{"type": "x", "url": "https://twitter.com/milaneproject"}], [])
        orig = sp.cl.http_get
        sp.cl.http_get = lambda url, timeout=30, retries=4, sleep=1.0: (200, html, url)
        try:
            r = sp.process_team({"name": "衣笠利世", "links": {"x": "https://x.com/Rize_Lilial"}},
                                "https://lit.link/milaneproject", sleep=0)
        finally:
            sp.cl.http_get = orig
        self.assertEqual(r["status"], "unverified")
        self.assertFalse(r["identity"])
        self.assertEqual(r["added"], {})


class LiveDataGuardTests(unittest.TestCase):
    """현재 데이터에 제거된 12개 X 핸들·금지 도메인이 다시 들어오지 않았는지 가드."""

    def test_removed_handles_absent_from_live_data(self):
        removed = ("0start_u_u", "alice_kyunpani", "kimikyun_kohana", "kokoha_villain",
                   "lastscene_uyu", "nanimono_azusa", "starnote_riosan", "lastscene_azusa",
                   "rimu_heroines", "yachirincho", "melnoir_elu", "ai_festive")
        for name in ("data/idol_team_profiles.json", "data/idol_teams.json"):
            low = (ROOT / name).read_text(encoding="utf-8").lower()
            for h in removed:
                self.assertNotIn("x.com/" + h, low, (name, h))

    def test_forbidden_domains_absent_from_profile_links(self):
        doc = json.loads((ROOT / "data/idol_team_profiles.json").read_text(encoding="utf-8"))
        for t in doc["teams"]:
            for k, v in (t.get("links") or {}).items():
                if isinstance(v, str):
                    self.assertFalse(lp.is_forbidden_url(v), (t["name"], k, v))

    def test_all_profile_links_https(self):
        doc = json.loads((ROOT / "data/idol_team_profiles.json").read_text(encoding="utf-8"))
        for t in doc["teams"]:
            for k, v in (t.get("links") or {}).items():
                self.assertTrue(str(v).startswith("https://"), (t["name"], k, v))


if __name__ == "__main__":
    unittest.main()
