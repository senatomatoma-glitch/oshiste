"""idolwatch.jp 이름 검색 단계 오프라인 테스트 — sync_team_profiles.py, 2026-12-27.

- 검색: GET https://idolwatch.jp/search?idol_q=<이름>&idol_type=group
- 결과 카드 팀명을 norm_name 완전 일치할 때만 채택(동명 복수는 보류).
- 원문 검색 0건이면 구두점·공백 제거 검색어로 1회 재시도(MyDearDarlin’→MyDearDarlin, My Dresscode→MyDresscode).
- 범용 OGP(ogp.webp)는 그룹 사진 후보에서 제외.
- contacts.csv에 groupUrl이 있는 팀은 검색하지 않는다.
네트워크 없음. 검색 카드·그룹 페이지 마크업은 2026-12-27 실측 응답을 줄인 표본이다.
"""
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

# sync_team_profiles.py는 requests·Pillow를 쓴다. 오시스테 Sync CI의 Python 환경에는 둘이 없어(cryptography만 설치)
# 이 모듈만 건너뛴다. 로컬·수집기 환경에서는 그대로 실행된다.
try:
    from PIL import Image
    import sync_team_profiles as stp  # noqa: E402
    _DEPS_OK = True
except ImportError:  # pragma: no cover
    Image = None
    stp = None
    _DEPS_OK = False


# --- 2026-12-27 idolwatch.jp 실제 응답에서 줄인 표본 ---------------------------------

SEARCH_ZERO = (
    '<section class="iw-s-list" id="iw-s-list"><div class="iw-s-head">'
    '<h2 class="iw-s-h"><span class="iw-s-h__ja">「MyDearDarlin’」のグループ <b class="iw-s-num is-pink">0</b>件</span></h2>'
    '</div><p class="iw-s-empty">見つかりませんでした。名前の一部やひらがな・カタカナを変えて探すか、'
    '<a href="https://idolwatch.jp/search">条件をすべて外して</a>ください。</p></section>'
)

SEARCH_CARD_MYD = (
    '<section class="iw-s-list" id="iw-s-list"><div class="iw-s-grid">'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/3126">'
    '<span class="iw-s-circle"><img src="https://idolwatch.jp/wp-content/uploads/2026/09/profile_MyDear_official.webp" '
    'alt="MyDearDarlin\' ロゴ" loading="lazy" decoding="async"></span>'
    "<b>MyDearDarlin&#039;</b><small>東京都・7人</small></a></div></section>"
)

SEARCH_CARD_NANATAKI = (
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/97241">'
    '<span class="iw-s-circle"><img src="https://idolwatch.jp/wp-content/uploads/2026/10/profile_nanataki_info.webp" alt="17秒前の瞬きに光を ロゴ"></span>'
    "<b>17秒前の瞬きに光を</b><small>7人</small></a>"
)

SEARCH_CARD_MYSTAGE = (
    '<a href="https://idolwatch.jp/group/2655" class="iw-s-item is-group">'
    '<span class="iw-s-circle"><img src="https://idolwatch.jp/wp-content/uploads/2026/09/profile_My_Stage_.webp" alt="My_Stage ロゴ"></span>'
    "<b>My_Stage</b><small>東京都・5人</small></a>"
)

SEARCH_LILY = (
    '<div class="iw-s-grid">'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/2574"><b>Lily scale</b><small>東京都・3人</small></a>'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/21080"><b>Lily wonder</b><small>7人</small></a>'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/106641"><b>LILY&amp;YU</b><small>大阪府・1人</small></a>'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/21474"><b>Lily\'s Doll</b><small>3人</small></a>'
    '</div>'
)

SEARCH_AMB = (
    '<div class="iw-s-grid">'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/901"><b>Amb Team</b><small>東京都・4人</small></a>'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/902"><b>Ａｍｂ　Ｔｅａｍ</b><small>大阪府・5人</small></a>'
    '</div>'
)

SEARCH_CONTACT = (
    '<div class="iw-s-grid">'
    '<a class="iw-s-item is-group" href="https://idolwatch.jp/group/555"><b>Contact Team</b><small>4人</small></a>'
    '</div>'
)

GROUP_MYD = (
    '<html><head>'
    '<meta property="og:image" content="https://idolwatch.jp/wp-content/uploads/2026/09/profile_MyDear_official.webp">'
    '<meta property="og:title" content="MyDearDarlin’のメンバー一覧（7人）・プロフィール・ライブ情報 | IDOL Watch">'
    '</head><body>'
    '<p class="iw-g-desc">MyDearDarlin&#8217;は2020年結成、東京都を拠点に活動するアイドルグループ。'
    'ひとことで言うと「王道系」。現在7人で活動中。</p>'
    '<dl><dt>読み</dt><dd>マイディアダーリン</dd><dt>活動拠点</dt><dd>東京都</dd></dl>'
    '<div class="iw-g-links">'
    '<a href="https://x.com/MyDear_official" target="_blank"><span>X<small>@MyDear_official</small></span></a>'
    '<a href="https://www.youtube.com/@mydeardarlinofficial9522" target="_blank"><span>YouTube<small>@mydeardarlinofficial9522</small></span></a>'
    '</div>'
    '<section class="iw-g-card" id="members"><div class="iw-g-card__head">'
    '<h2 class="iw-g-h2"><span class="iw-g-h2__ja">MyDearDarlin&#8217;のメンバー 7人</span></h2></div>'
    '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/10541">'
    '<span class="iw-g-member__icon"><img src="https://idolwatch.jp/wp-content/uploads/2026/03/profile_mydear2020_hiro.jpg" alt="広山楓"></span>'
    '<span class="iw-g-member__name">広山楓</span></a>'
    '<span class="iw-g-member__sns"><a href="https://x.com/mydear2020_hiro">X</a></span></div>'
    '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/10542">'
    '<span class="iw-g-member__icon"><img src="https://idolwatch.jp/wp-content/uploads/2026/03/profile_mydear2020_nana.jpg" alt="濱田菜々"></span>'
    '<span class="iw-g-member__name">濱田菜々</span></a></div>'
    '</section></body></html>'
)

# BELLRING少女ハート(2728): og:image가 사이트 범용 OGP ogp.webp(1200×600) → 그룹 사진 후보에서 제외해야 한다.
GROUP_BELLRING = (
    '<html><head>'
    '<meta property="og:image" content="https://idolwatch.jp/wp-content/uploads/2026/05/ogp.webp">'
    '</head><body>'
    '<p class="iw-g-desc">BELLRING少女ハートは東京都を拠点に活動するアイドルグループ。現在5人で活動中。</p>'
    '<dl><dt>活動拠点</dt><dd>東京都</dd></dl>'
    '<div class="iw-g-links"><a href="https://x.com/BRGHead">X<small>@BRGHead</small></a></div>'
    '<section class="iw-g-card" id="members"><h2><span>BELLRING少女ハートのメンバー 5人</span></h2>'
    '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/8446">'
    '<span class="iw-g-member__icon"><img src="https://idolwatch.jp/wp-content/uploads/2026/03/profile_niko_BRGH.jpg" alt="川相にこ"></span>'
    '<span class="iw-g-member__name">川相にこ</span></a></div>'
    '</section></body></html>'
)

GROUP_CONTACT = (
    '<html><head>'
    '<meta property="og:image" content="https://idolwatch.jp/wp-content/uploads/2026/09/profile_contact.webp">'
    '</head><body>'
    '<p class="iw-g-desc">Contact Teamは大阪を拠点に活動するアイドルグループ。</p>'
    '<section class="iw-g-card" id="members"><h2><span>Contact Teamのメンバー 1人</span></h2>'
    '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/1">'
    '<span class="iw-g-member__icon"><img src="https://idolwatch.jp/wp-content/uploads/2026/03/profile_contact_m1.jpg" alt="멤버"></span>'
    '<span class="iw-g-member__name">멤버</span></a></div>'
    '</section></body></html>'
)


def _png_bytes(size=400, color=(220, 120, 140)):
    im = Image.new("RGB", (size, size), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


PNG = _png_bytes() if _DEPS_OK else b""


class FakeFetcher:
    """requests 없이 PoliteFetcher.get/link_check를 대신한다."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []
        self.stats = {"requests": 0}

    def get(self, url, *, want="html", referer=None):
        self.calls.append((url, want))
        for pat, resp in self.routes.items():
            if pat in url:
                return resp
        if want == "image":
            return {"ok": True, "status": 200, "url": url, "ctype": "image/png", "content": PNG}
        return {"ok": False, "error": "http_404", "status": 404}

    def link_check(self, url):
        return {"url": url, "ok": True, "status": 200}


def _html(body):
    return {"ok": True, "status": 200, "url": "https://idolwatch.jp/", "ctype": "text/html", "content": body}


def _args(tmp, teams_path, contacts_path, **kw):
    base = dict(out_dir=str(tmp / "state"), teams=str(teams_path), contacts=str(contacts_path),
                delay=0.0, timeout=5.0, retry_days=7.0, force=False, image_size=400, member_image_size=300,
                idolwatch_search=True, idolwatch_rescan=False, links_only=False, profiles_only=False,
                # 2026-12-28 새 소스는 이 파일의 idolwatch 경로 테스트와 무관하게 끈다(새 소스 테스트는 test_new_sources.py).
                idolgenba_lookup=False, tunecore_lookup=False, litlink_lookup=False,
                new_source_rescan=False)
    base.update(kw)
    return SimpleNamespace(**base)


@unittest.skipUnless(_DEPS_OK, "Pillow·requests 필요(sync_team_profiles 의존성)")
class IdolwatchSearchParseTests(unittest.TestCase):
    def test_query_variants_original_then_punctuation_space_removed(self):
        self.assertEqual(stp.idolwatch_query_variants("MyDearDarlin’"), ["MyDearDarlin’", "MyDearDarlin"])
        self.assertEqual(stp.idolwatch_query_variants("My Dresscode"), ["My Dresscode", "MyDresscode"])
        self.assertEqual(stp.idolwatch_query_variants("マリークラウン"), ["マリークラウン"])
        self.assertEqual(stp.idolwatch_query_variants("Lily"), ["Lily"])
        # 구두점·공백이 없으면 같은 검색어를 두 번 넣지 않는다
        self.assertEqual(stp.idolwatch_query_variants("あまでじ"), ["あまでじ"])

    def test_parse_search_cards_name_meta_and_href_order(self):
        items = stp.parse_idolwatch_search(SEARCH_CARD_NANATAKI)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://idolwatch.jp/group/97241")
        self.assertEqual(items[0]["groupId"], "97241")
        self.assertEqual(items[0]["name"], "17秒前の瞬きに光を")
        self.assertEqual(items[0]["meta"], "7人")
        # class가 href 앞에 와도, 뒤에 와도 파싱
        items2 = stp.parse_idolwatch_search(SEARCH_CARD_MYSTAGE)
        self.assertEqual(items2[0]["url"], "https://idolwatch.jp/group/2655")
        self.assertEqual(items2[0]["name"], "My_Stage")
        self.assertEqual(items2[0]["meta"], "東京都・5人")
        self.assertEqual(stp.parse_idolwatch_search(SEARCH_ZERO), [])
        self.assertEqual(stp.parse_idolwatch_search(SEARCH_CARD_MYD)[0]["name"], "MyDearDarlin'")

    def test_pick_exact_norm_match_only(self):
        items = stp.parse_idolwatch_search(SEARCH_LILY)
        self.assertEqual(len(items), 4)
        # Lily는 Lily scale/Lily wonder 등 부분일치뿐 → 채택하지 않는다(보류)
        self.assertEqual(stp.pick_idolwatch_match(items, "Lily")["status"], "none")
        # My_Stage ↔ My_stage, MyDearDarlin' ↔ MyDearDarlin’ 은 norm_name 완전 일치
        self.assertEqual(stp.pick_idolwatch_match(stp.parse_idolwatch_search(SEARCH_CARD_MYSTAGE), "My_stage")["status"], "matched")
        self.assertEqual(stp.pick_idolwatch_match(stp.parse_idolwatch_search(SEARCH_CARD_MYD), "MyDearDarlin’")["status"], "matched")
        # 동명 2개(다른 group id)가 모두 완전 일치 → ambiguous(보류)
        amb = stp.pick_idolwatch_match(stp.parse_idolwatch_search(SEARCH_AMB), "Amb Team")
        self.assertEqual(amb["status"], "ambiguous")
        self.assertIsNone(amb["match"])
        self.assertEqual({c["groupId"] for c in amb["candidates"]}, {"901", "902"})
        # 같은 group id 중복 카드는 1건으로 본다
        dup = stp.parse_idolwatch_search(SEARCH_CARD_NANATAKI + SEARCH_CARD_NANATAKI)
        self.assertEqual(stp.pick_idolwatch_match(dup, "17秒前の瞬きに光を")["status"], "matched")

    def test_generic_ogp_webp_is_excluded(self):
        self.assertTrue(stp.is_generic_og_image("https://idolwatch.jp/wp-content/uploads/2026/05/ogp.webp"))
        self.assertFalse(stp.is_generic_og_image("https://idolwatch.jp/wp-content/uploads/2026/09/profile_MyDear_official.webp"))
        # idolwatch가 아닌 다른 사이트의 ogp.webp는 이 규칙 대상이 아니다
        self.assertFalse(stp.is_generic_og_image("https://example.com/assets/ogp.webp"))
        self.assertFalse(stp.is_generic_og_image(""))

    def test_member_icon_badge_class_and_twitter_url_normalized(self):
        # 2026-12-28 회귀 방지: 생일·생탄제 당일 아이콘 span 에 is-celebrating 클래스가 붙어도 사진을 놓치지 않는다.
        # (2026-12-28 스캔에서 吉田菜々世·雪幸ユイ 가 이 클래스 때문에 빈 사진이 됐다)
        html = (
            '<section class="iw-g-card" id="members"><h2><span>テストのメンバー 3人</span></h2>'
            '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/1">'
            '<span class="iw-g-member__icon is-celebrating"><img src="https://idolwatch.jp/wp-content/uploads/2026/03/profile_yalice_himegoto-1.jpg" alt="雪幸ユイ"></span>'
            '<span class="iw-g-member__name">雪幸ユイ</span></a>'
            '<span class="iw-g-member__sns"><a href="https://twitter.com/yalice_himegoto">X</a></span></div>'
            '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/2">'
            '<span class="iw-g-member__icon is-initial" aria-hidden="true">紫</span>'
            '<span class="iw-g-member__name">紫王博士</span></a>'
            '<span class="iw-g-member__sns"><a href="https://x.com/atarayo_hakase">X</a></span></div>'
            '</section>'
        )
        out = stp.parse_idolwatch_group(html)
        by = {m["name"]: m for m in out["members"]}
        self.assertEqual(by["雪幸ユイ"]["photoUrl"],
                         "https://idolwatch.jp/wp-content/uploads/2026/03/profile_yalice_himegoto-1.jpg")
        self.assertEqual(by["雪幸ユイ"]["xUrl"], "https://x.com/yalice_himegoto")  # twitter.com → x.com 정규화
        self.assertEqual(by["紫王博士"]["photoUrl"], "")  # 사진 없는 이니셜 아이콘은 빈 값
        self.assertEqual(by["紫王博士"]["xUrl"], "https://x.com/atarayo_hakase")


@unittest.skipUnless(_DEPS_OK, "Pillow·requests 필요(sync_team_profiles 의존성)")
class IdolwatchSearchFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="idolwatch-search-test-"))
        (self.tmp / "state").mkdir(parents=True, exist_ok=True)
        teams = [
            {"name": "MyDearDarlin’", "eventCount": 17, "category": "underground", "target_type": "idol"},
            {"name": "BELLRING少女ハート", "eventCount": 11, "category": "underground", "target_type": "idol"},
            {"name": "Lily", "eventCount": 13, "category": "underground", "target_type": "idol"},
            {"name": "Amb Team", "eventCount": 5, "category": "underground", "target_type": "idol"},
            {"name": "Contact Team", "eventCount": 9, "category": "underground", "target_type": "idol"},
        ]
        self.teams_path = self.tmp / "idol_teams.json"
        self.teams_path.write_text(json.dumps({"schema": 1, "teams": teams}, ensure_ascii=False), encoding="utf-8")
        self.contacts_path = self.tmp / "contacts.csv"
        with self.contacts_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["지역", "팀명", "지역(활동거점)", "최근공연일", "6개월공연수", "3개월공연수",
                        "공식X", "공식사이트", "Instagram", "YouTube", "TikTok", "근거URL"])
            w.writerow(["오사카", "Contact Team", "오사카", "2026-12-20", "6", "3",
                        "https://x.com/contact_team", "", "", "", "", "https://idolwatch.jp/group/555"])
        self.routes = {
            "idol_q=MyDearDarlin%E2%80%99": _html(SEARCH_ZERO),   # 원문(구두점 포함) 0건
            "idol_q=MyDearDarlin&idol_type=group": _html(SEARCH_CARD_MYD),
            "idolwatch.jp/group/3126": _html(GROUP_MYD),
            "idol_q=BELLRING": _html(SEARCH_CARD_NANATAKI.replace("<b>17秒前の瞬きに光を</b>", "<b>BELLRING少女ハート</b>").replace("/group/97241", "/group/2728")),
            "idolwatch.jp/group/2728": _html(GROUP_BELLRING),
            "idol_q=Lily": _html(SEARCH_LILY),
            "idol_q=Amb": _html(SEARCH_AMB),
            "idolwatch.jp/group/555": _html(GROUP_CONTACT),
            "idol_q=Contact": _html(SEARCH_CONTACT),
        }
        self.ff = FakeFetcher(self.routes)
        self.sync = stp.Sync(_args(self.tmp, self.teams_path, self.contacts_path))
        self.sync.fetcher = self.ff

    def test_original_zero_hits_retries_without_punctuation_and_fills_profile(self):
        team = {"name": "MyDearDarlin’", "eventCount": 17, "category": "underground", "target_type": "idol"}
        prof, st, errs = self.sync.profile_team(team)
        self.assertEqual(errs, [])
        sr = prof["idolwatchSearch"]
        self.assertEqual(sr["status"], "matched")
        self.assertEqual(sr["url"], "https://idolwatch.jp/group/3126")
        self.assertEqual(sr["query"], "MyDearDarlin")
        self.assertEqual(sr["queries"], ["MyDearDarlin’", "MyDearDarlin"])
        # 검색 2회(원문 0건 → 구두점 제거 재시도) + 그룹 페이지 1회
        search_urls = [u for u, w in self.ff.calls if "/search?" in u]
        self.assertEqual(len(search_urls), 2)
        self.assertIn("idol_q=MyDearDarlin%E2%80%99&idol_type=group", search_urls[0])
        self.assertIn("idol_q=MyDearDarlin&idol_type=group", search_urls[1])
        # 그룹 페이지 파싱 결과가 프로필로 이어짐
        self.assertEqual(st, "ok")
        self.assertIn("2020年結成", prof["bioJa"])
        self.assertEqual(prof["bioJaSource"], "https://idolwatch.jp/group/3126")
        self.assertEqual(prof["base"], "東京")
        self.assertTrue(prof["photo"].startswith("images/"))
        self.assertEqual(len(prof["members"]), 2)
        self.assertEqual(prof["memberNames"], ["広山楓", "濱田菜々"])
        self.assertTrue(all(m.get("photo") for m in prof["members"]))
        self.assertEqual(prof["links"]["x"], "https://x.com/MyDear_official")
        self.assertIn("idolwatch.jp 검색", prof["sources"])

    def test_space_removed_retry_matches_mydresscode_style(self):
        self.routes["idol_q=My+Dresscode"] = _html(SEARCH_ZERO)
        self.routes["idol_q=MyDresscode&idol_type=group"] = _html(
            SEARCH_CARD_MYD.replace("MyDearDarlin&#039;", "MyDresscode").replace("/group/3126", "/group/2897"))
        self.routes["idolwatch.jp/group/2897"] = _html(
            GROUP_MYD.replace("profile_MyDear_official.webp", "profile__MyDresscode_.webp").replace("MyDearDarlin&#8217;", "MyDresscode"))
        prof, st, errs = self.sync.profile_team({"name": "My Dresscode", "eventCount": 12})
        self.assertEqual(prof["idolwatchSearch"]["status"], "matched")
        self.assertEqual(prof["idolwatchSearch"]["url"], "https://idolwatch.jp/group/2897")
        self.assertEqual(prof["idolwatchSearch"]["queries"], ["My Dresscode", "MyDresscode"])

    def test_generic_ogp_webp_not_used_as_group_photo(self):
        prof, st, errs = self.sync.profile_team({"name": "BELLRING少女ハート", "eventCount": 11})
        self.assertEqual(prof["idolwatchSearch"]["status"], "matched")
        self.assertEqual(prof["idolwatchSearch"]["url"], "https://idolwatch.jp/group/2728")
        # ogp.webp는 범용 OGP라 그룹 사진으로 쓰지 않는다 — 멤버 사진은 정상 확보
        self.assertNotIn("photo", prof)
        self.assertNotIn("photoSourceUrl", prof)
        self.assertFalse(any("ogp.webp" in u for u, w in self.ff.calls if w == "image"))
        self.assertEqual(len(prof["members"]), 1)
        self.assertTrue(prof["members"][0].get("photo"))
        self.assertIn("東京都", prof["bioJa"])

    def test_non_exact_candidates_are_not_adopted_and_no_retry(self):
        prof, st, errs = self.sync.profile_team({"name": "Lily", "eventCount": 13})
        sr = prof["idolwatchSearch"]
        self.assertEqual(sr["status"], "none")
        self.assertEqual(sr["resultCount"], 4)
        # 결과 카드가 있었으므로(0건 아님) 구두점 제거 재시도 없음
        self.assertEqual(len([u for u, w in self.ff.calls if "idol_q=Lily" in u]), 1)
        self.assertFalse(any("idolwatch.jp/group/" in u for u, w in self.ff.calls))
        self.assertEqual(st, "no_source")
        self.assertEqual(errs, [])

    def test_ambiguous_same_name_is_held(self):
        prof, st, errs = self.sync.profile_team({"name": "Amb Team", "eventCount": 5})
        sr = prof["idolwatchSearch"]
        self.assertEqual(sr["status"], "ambiguous")
        self.assertEqual(set(sr["candidates"]), {"https://idolwatch.jp/group/901", "https://idolwatch.jp/group/902"})
        self.assertFalse(any("idolwatch.jp/group/" in u for u, w in self.ff.calls))
        self.assertEqual(st, "no_source")
        self.assertEqual(errs, [])
        self.assertIn("동명 복수", prof["evidence"])

    def test_contacts_group_url_skips_name_search(self):
        prof, st, errs = self.sync.profile_team({"name": "Contact Team", "eventCount": 9})
        self.assertNotIn("idolwatchSearch", prof)
        self.assertFalse(any("/search?" in u for u, w in self.ff.calls))
        self.assertTrue(any(u == "https://idolwatch.jp/group/555" for u, w in self.ff.calls))
        self.assertEqual(prof["bioJaSource"], "https://idolwatch.jp/group/555")
        self.assertIn("contacts.csv", prof["sources"])

    def test_idolwatch_search_can_be_disabled(self):
        self.sync.args = _args(self.tmp, self.teams_path, self.contacts_path, idolwatch_search=False)
        prof, st, errs = self.sync.profile_team({"name": "MyDearDarlin’", "eventCount": 17})
        self.assertNotIn("idolwatchSearch", prof)
        self.assertEqual(self.ff.calls, [])
        self.assertEqual(st, "no_source")

    def test_rescan_selects_unsearched_blank_teams_by_event_count_and_marks_state(self):
        # 1) 일반 모드: 모든 빈 팀이 방금 시도됨(쿨다운 7일) → 선택 없음
        state_path = self.tmp / "state" / "sync_state.json"
        state = {"version": 1, "teams": {}}
        for name in ("MyDearDarlin’", "BELLRING少女ハート", "Lily", "Amb Team", "Contact Team"):
            state["teams"][stp.norm_name(name)] = {
                "name": name, "lastProfileAttemptAt": stp.now_iso(), "lastProfileStatus": "no_source",
                "attempts": 1, "lastErrors": []}
        state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        s = stp.Sync(_args(self.tmp, self.teams_path, self.contacts_path))
        s.fetcher = self.ff
        self.assertEqual(s.select(limit=10), [])

        # 2) 재스캔 모드: 공연 많은 순(eventCount 17→13→11→9→5)으로 빈 팀 선택(쿨다운 무시)
        s.args = _args(self.tmp, self.teams_path, self.contacts_path, idolwatch_rescan=True)
        picked = [t["name"] for t in s.select(limit=3)]
        self.assertEqual(picked, ["MyDearDarlin’", "Lily", "BELLRING少女ハート"])

        # 3) 실행하면 idolwatchSearchedAt이 남고, 다음 재스캔에서는 그 팀을 건너뛴다
        s.args = _args(self.tmp, self.teams_path, self.contacts_path, idolwatch_rescan=True)
        s.run_profiles(limit=1)
        st = json.loads(state_path.read_text(encoding="utf-8"))["teams"]
        myd = st[stp.norm_name("MyDearDarlin’")]
        self.assertEqual(myd["idolwatchSearchStatus"], "matched")
        self.assertTrue(myd.get("idolwatchSearchedAt"))
        self.assertEqual(myd["lastProfileStatus"], "ok")
        # 프로필이 생겼으므로 빈 팀 후보에서도 빠진다
        nxt = [t["name"] for t in s.select(limit=10)]
        self.assertNotIn("MyDearDarlin’", nxt)
        self.assertEqual(nxt[0], "Lily")

    def test_state_not_marked_on_search_error_so_it_retries(self):
        self.routes["idol_q=MyDearDarlin%E2%80%99"] = {"ok": False, "error": "Timeout"}
        self.sync.routes = self.routes
        self.sync.ff = self.ff
        prof, st, errs = self.sync.profile_team({"name": "MyDearDarlin’", "eventCount": 17})
        self.assertEqual(prof["idolwatchSearch"]["status"], "error")
        self.assertIn("idolwatch_search:Timeout", errs)
        self.assertEqual(self.sync._idolwatch_state_fields(stp.norm_name("MyDearDarlin’"), prof), {})


GROUP_EQUAL_LOVE = (
    '<html><head>'
    '<meta property="og:image" content="https://idolwatch.jp/wp-content/uploads/2026/08/profile_Equal_LOVE_12.webp">'
    '</head><body>'
    '<p class="iw-g-desc">＝LOVEは2017年結成、東京都を拠点に活動するアイドルグループ。現在12人で活動中。</p>'
    '<dl><dt>活動拠点</dt><dd>東京都</dd></dl>'
    '<section class="iw-g-card" id="members"><h2><span>＝LOVEのメンバー 1人</span></h2>'
    '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/1">'
    '<span class="iw-g-member__icon"><img src="https://idolwatch.jp/wp-content/uploads/2026/03/profile_eq_m1.jpg" alt="멤버"></span>'
    '<span class="iw-g-member__name">佐々木舞香</span></a></div>'
    '</section></body></html>'
)

SEARCH_EQUAL_LOVE = (
    '<div class="iw-s-grid"><a class="iw-s-item is-group" href="https://idolwatch.jp/group/777">'
    '<b>＝LOVE</b><small>10人</small></a></div>'
)

SEARCH_LOVE = (
    '<div class="iw-s-grid"><a class="iw-s-item is-group" href="https://idolwatch.jp/group/888">'
    '<b>LOVE</b><small>3人</small></a></div>'
)

GROUP_LOVE = (
    '<html><head>'
    '<meta property="og:image" content="https://idolwatch.jp/wp-content/uploads/2026/07/profile_love.webp">'
    '</head><body>'
    '<p class="iw-g-desc">LOVEは東京都を拠点に活動するアイドルグループ。</p>'
    '<section class="iw-g-card" id="members"><h2><span>LOVEのメンバー 1人</span></h2>'
    '<div class="iw-g-member"><a class="iw-g-member__link" href="https://idolwatch.jp/member/2">'
    '<span class="iw-g-member__icon"><img src="https://idolwatch.jp/wp-content/uploads/2026/03/profile_love_m1.jpg" alt="멤버"></span>'
    '<span class="iw-g-member__name">멤버</span></a></div>'
    '</section></body></html>'
)


@unittest.skipUnless(_DEPS_OK, "Pillow·requests 필요(sync_team_profiles 의존성)")
class SlugCollisionTests(unittest.TestCase):
    """기존 팀 사진 덮어쓰기 방지 — =LOVE(slugify→love) ↔ ギガLOVEアップビート(assets/teams/love.webp)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="idolwatch-slug-test-"))
        (self.tmp / "state").mkdir(parents=True, exist_ok=True)
        teams = [
            {"name": "ギガLOVEアップビート", "eventCount": 5, "photo": "assets/teams/love.webp",
             "members": ["小牟礼愛子"]},
            {"name": "=LOVE", "eventCount": 9, "category": "major", "target_type": "idol"},
        ]
        self.teams_path = self.tmp / "idol_teams.json"
        self.teams_path.write_text(json.dumps({"schema": 1, "teams": teams}, ensure_ascii=False), encoding="utf-8")
        self.contacts_path = self.tmp / "contacts.csv"
        with self.contacts_path.open("w", encoding="utf-8", newline="") as fh:
            csv.writer(fh).writerow(["지역", "팀명", "지역(활동거점)", "최근공연일", "6개월공연수", "3개월공연수",
                                     "공식X", "공식사이트", "Instagram", "YouTube", "TikTok", "근거URL"])
        self.routes = {
            "idol_q=%3DLOVE": _html(SEARCH_EQUAL_LOVE),
            "idolwatch.jp/group/777": _html(GROUP_EQUAL_LOVE),
            "idol_q=LOVE&": _html(SEARCH_LOVE.replace("<b>LOVE</b>", "<b>LOVE</b>")),
            "idolwatch.jp/group/888": _html(GROUP_LOVE),
            # '=LOVE' 검색어의 부분일치 방지(위 라우트 순서상 %3DLOVE가 먼저 잡힌다)
        }
        self.ff = FakeFetcher(self.routes)
        self.sync = stp.Sync(_args(self.tmp, self.teams_path, self.contacts_path))
        self.sync.fetcher = self.ff

    def test_live_slug_collision_uses_photo_filename_token(self):
        prof, st, errs = self.sync.profile_team({"name": "=LOVE", "eventCount": 9})
        self.assertEqual(errs, [])
        # slugify('=LOVE')='love' 는 ギガLOVEアップビート가 쓰는 슬러그 → 사진 파일명 토큰 equallove12 로 고유화
        self.assertEqual(prof["slug"], "equallove12")
        self.assertEqual(prof["photo"], "images/equallove12.webp")
        self.assertEqual(prof["members"][0]["photo"], "images/equallove12-m1.webp")
        self.assertEqual(prof["bioJaSource"], "https://idolwatch.jp/group/777")

    def test_hash_suffix_when_photo_token_also_taken(self):
        # 'LOVE'도 slugify → 'love'(충돌) + 사진 파일명 토큰도 'love'(충돌) → 짧은 해시 접미사
        prof, st, errs = self.sync.profile_team({"name": "LOVE", "eventCount": 9})
        self.assertTrue(prof["slug"].startswith("love-"), prof["slug"])
        self.assertEqual(prof["photo"], f"images/{prof['slug']}.webp")
        self.assertEqual(prof["members"][0]["photo"], f"images/{prof['slug']}-m1.webp")


if __name__ == "__main__":
    unittest.main()
