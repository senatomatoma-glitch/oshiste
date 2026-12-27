"""2026-12-28 새 공개 소스 오프라인 테스트 — sync_team_profiles.py.

- idolgenba.com: 기존 공연 detailUrl(이벤트 페이지) → 그룹 페이지(/groups/g-xxxx) 역추적
- TuneCore Japan: 이름 검색 → norm_name 완전 일치 후보 → 아티스트 페이지(핸들 겹침 확인 시만 채택)
- liveidol.blog(地下アイドル戦線): /group-profile/ 목록의 정확 일치 그룹 페이지
- lit.link: 공식 링크(링크허브) 또는 아는 핸들의 슬러그 → 페이지 안 핸들 확인 시만 채택
- X 링크는 X 공식 oEmbed 200만 채택
네트워크 없음. 마크업은 2026-12-28 실측 응답을 줄인 표본이다.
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

try:
    from PIL import Image
    import sync_team_profiles as stp  # noqa: E402
    _DEPS_OK = True
except ImportError:  # pragma: no cover
    Image = None
    stp = None
    _DEPS_OK = False


# --- 실측 응답 표본 ---------------------------------------------------------------

IG_EVENT = (
    '<html><body>'
    '<a class="x" data-ga-group="g-3099f57f59" data-ga-name="Mi’Line Hearts" href="/groups/g-3099f57f59">'
    '<span>Mi’Line Hearts</span></a>'
    '<a class="x" data-ga-group="g-f3e8e5d3d5" data-ga-name="Maison*Lily" href="/groups/g-f3e8e5d3d5">Maison*Lily</a>'
    '<a class="x" data-ga-group="g-0f857e4a25" data-ga-name="Ainsel" href="/groups/g-0f857e4a25">Ainsel</a>'
    '</body></html>'
)

IG_GROUP_AINSEL = (
    '<html><head><title>Ainselのメンバー・ライブスケジュール｜アイドル現場</title>'
    '<meta name="description" content="Ainsel｜東京都を中心に活動するアイドルグループ。次のライブは12/28(月) 渋谷CLUB CAMELOT。">'
    '</head><body><dl><div><dt>活動拠点</dt><dd><span>東京都 出演している会場からの推定です</span></dd></div></dl></body></html>'
)

IG_GROUP = (
    '<html><head><title>Mi’Line Heartsのメンバー・ライブスケジュール｜アイドル現場</title>'
    '<meta name="description" content="Mi’Line Hearts｜東京都を中心に活動するかわいい・王道系のアイドルグループ。'
    'メンバー5人。次のライブは12/30(水) 品川グランドホール。"></head><body>'
    '<dl><div><dt>活動拠点</dt><dd><span>東京都<a href="#edit-prefecture">直す</a></span></dd></div>'
    '<div><dt>ジャンル</dt><dd><span>かわいい・王道 / コンセプト系<a href="#edit-genres">直す</a></span></dd></div></dl>'
    '<a href="https://x.com/MiLineHearts" target="_blank">X<!-- --> ↗</a>'
    '<a href="https://miline-hearts.fanpla.jp/" target="_blank">公式サイト<!-- --> ↗</a>'
    '<script>0:[[\\"$\\",\\"div\\",null,{\\"memberId\\":\\"a\\",\\"memberName\\":\\"Ako Miura\\"}],'
    '[\\"$\\",\\"div\\",null,{\\"memberId\\":\\"b\\",\\"memberName\\":\\"Honoka Honda\\"}],'
    '[\\"$\\",\\"div\\",null,{\\"memberId\\":\\"c\\",\\"memberName\\":\\"Ako Miura\\"}]]</script>'
    '</body></html>'
)

TC_SEARCH = (
    '<html><body><script id="__NEXT_DATA__" type="application/json">'
    '{"props":{"pageProps":{"artistSearch":{"artistList":['
    '{"nameJa":"Lumi7’s","nameEn":"Lumi7s","id":846109,"mainImage":{"small":{"url":"https://tcj.example/l7.png"}}},'
    '{"nameJa":"Lumi7’s Tribute","nameEn":"Tribute","id":999,"mainImage":{"small":{"url":""}}}'
    ']}}}}</script></body></html>'
)

TC_ARTIST = (
    '<html><body><script id="__NEXT_DATA__" type="application/json">'
    '{"props":{"pageProps":{"__superjsonProps":{"json":{"artistDetail":{"profileJa":"4/2 心斎橋BIGCATにてお披露目デビュー！\\n大阪から全国を目指す王道系5人組メンズアイドル",'
    '"nameKana":"ルミナス","genreJa":"アイドル","nameJa":"Lumi7’s","nameEn":"Lumi7s",'
    '"mainImage":{"large":{"url":"https://tcj.example/l7-large.png"}},'
    '"members":[{"nameJa":"新村　衛","nameEn":"Mamoru","position":1},{"nameJa":"立花　璃央","nameEn":"Rio","position":2}],'
    '"sns":{"twitter":{"url":"https://twitter.com/Lumi7s_official"},"instagram":{"url":"https://www.instagram.com/lumi7s_official?igsh=x&utm_source=qr"},'
    '"tiktok":{"url":"https://www.tiktok.com/@lumi7s_official?_t=1"}}}}}}}}</script></body></html>'
)

LIVEIDOL_LIST = (
    '<html><body><ul>'
    '<li class="grp-profile-item" data-grp-card data-kana="りぶす"><a class="grp-profile-card" href="/group-profile/livs_idol/">'
    '<span class="grp-profile-image"><img src="/a.jpg"></span><span class="grp-profile-content">'
    '<span class="grp-profile-name">LiVS</span><span class="grp-profile-meta">東京 / アトリーベ</span></span></a></li>'
    '<li class="grp-profile-item" data-grp-card data-kana="ろり"><a class="grp-profile-card" href="/group-profile/rori/">'
    '<span class="grp-profile-name">ろり</span></a></li>'
    '</ul></body></html>'
)

LIVEIDOL_GROUP = (
    '<html><head><title>LiVS メンバー一覧｜プロフィール・誕生日 | 地下アイドル戦線</title>'
    '<meta property="og:image" content="https://liveidol.blog/wp-content/uploads/2026/06/livs.jpg"></head><body>'
    '<h2 class="mi-title" id="profile-overview">グループ概要</h2><button>♡</button></div>'
    '<div class="mi-box">LiVS（リブス）は、東京を中心にライブを行うガールズグループ。2023年8月にライブデビューした。<br>'
    '「Life is Very Short」をコンセプトに掲げる。</div>'
    '<table><tr><th>活動拠点</th><td>東京</td></tr>'
    '<tr><th>Xアカウント</th><td><a href="https://x.com/livs_idol">@livs_idol</a></td></tr></table>'
    '<h3 id="imi-mem-4159">コンニチハクリニック</h3><table><tr><th>Xアカウント</th><td>'
    '<a href="https://x.com/HELLO_LiVS">@HELLO_LiVS</a></td></tr></table>'
    '<h3 id="imi-mem-4163">ランルウ</h3><table><tr><th>Xアカウント</th><td>'
    '<a href="https://x.com/RUNRUU_LiVS">@RUNRUU_LiVS</a></td></tr></table>'
    '</body></html>'
)

LITLINK = (
    '<html><head><title>Mi&#x27;Line Hearts lit.link(リットリンク)</title>'
    '<meta property="og:description" content="ミラインハーツ｜2026.07.11-12 アニサマ2026 ミニステージでデビュー！｜'
    '物語を歌うアニソンガールズユニット、SNS、画像、音楽、動画、個性とスタイルを１リンクに">'
    '<meta property="og:image" content="https://prd.storage.lit.link/images/creators/x/ogp/ogp_image.jpg"></head>'
    '<body><a href="https://x.com/MiLineHearts">X</a><a href="https://www.instagram.com/miline_hearts/">IG</a>'
    '<a href="https://twitter.com/intent/tweet">share</a></body></html>'
)

LITLINK_OTHER = (
    '<html><head><title>Lily lit.link(リットリンク)</title>'
    '<meta property="og:description" content="趣味"></head><body>'
    '<a href="https://x.com/someone_else">X</a></body></html>'
)


def _png_bytes(size=400, color=(220, 120, 140)):
    im = Image.new("RGB", (size, size), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


PNG = _png_bytes() if _DEPS_OK else b""


def _html(body):
    return {"ok": True, "status": 200, "url": "https://example.test/", "ctype": "text/html", "content": body}


class FakeFetcher:
    def __init__(self, routes, oembed=None):
        self.routes = routes
        self.oembed_ok = set(oembed or ())
        self.calls = []
        self.stats = {"requests": 0}
        self.max_html = 450_000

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

    def x_oembed(self, url):
        h = stp.social_handle(url)
        ok = h in {stp.norm_name(x) for x in self.oembed_ok}
        return {"url": url, "ok": ok, "status": 200 if ok else 404, "method": "oembed"}


def _args(tmp, teams_path, contacts_path, **kw):
    base = dict(out_dir=str(tmp / "state"), teams=str(teams_path), contacts=str(contacts_path),
                delay=0.0, timeout=5.0, retry_days=7.0, force=False, image_size=400, member_image_size=300,
                idolwatch_search=False, idolwatch_rescan=False, links_only=False, profiles_only=False,
                idolgenba_lookup=True, tunecore_lookup=True, liveidol_lookup=True, litlink_lookup=True,
                new_source_rescan=True)
    base.update(kw)
    return SimpleNamespace(**base)


@unittest.skipUnless(_DEPS_OK, "Pillow·requests 필요(sync_team_profiles 의존성)")
class NewSourceParseTests(unittest.TestCase):
    def test_parse_idolgenba_event_groups_uses_data_ga_name(self):
        gs = stp.parse_idolgenba_event_groups(IG_EVENT)
        self.assertEqual([g["name"] for g in gs], ["Mi’Line Hearts", "Maison*Lily", "Ainsel"])
        self.assertEqual(gs[0]["url"], "https://idolgenba.com/groups/g-3099f57f59")

    def test_parse_idolgenba_group_fields_and_members_dedup(self):
        g = stp.parse_idolgenba_group(IG_GROUP)
        self.assertEqual(g["base"], "東京都")
        self.assertEqual(g["genres"], "かわいい・王道 / コンセプト系")
        self.assertEqual(g["members"], ["Ako Miura", "Honoka Honda"])
        self.assertEqual(g["x"], "https://x.com/MiLineHearts")
        self.assertEqual(g["official"], "https://miline-hearts.fanpla.jp/")

    def test_idolgenba_group_base_strips_tail_and_placeholder_genre(self):
        html = IG_GROUP.replace("東京都<a", "東京都 出演している会場からの推定です<a").replace(
            "かわいい・王道 / コンセプト系<a", "まだ入っていません ジャンルを入れる<a")
        g = stp.parse_idolgenba_group(html)
        self.assertEqual(g["base"], "東京都")
        self.assertEqual(g["genres"], "")

    def test_idolgenba_bio_truncates_next_live_and_prefixes_name(self):
        desc = "Mi’Line Hearts｜東京都を中心に活動するかわいい・王道系のアイドルグループ。メンバー5人。次のライブは12/30(水) 品川グランドホール。"
        self.assertEqual(stp.idolgenba_bio(desc, "Mi'Line Hearts"),
                         "Mi'Line Heartsは東京都を中心に活動するかわいい・王道系のアイドルグループ。メンバー5人。")
        # 팀명 뒤에 읽는 법 괄호가 붙어도(리브스) 접두어를 붙인다
        self.assertEqual(stp.idolgenba_bio("LiVS（りぶす）｜東京都を中心に活動するグループ。次のライブは…。", "LiVS"),
                         "LiVSは東京都を中心に活動するグループ。")
        # 형식이 다르면 그대로(다음 라이브 문장만 자름)
        self.assertEqual(stp.idolgenba_bio("東京都のグループ。次のライブは12/30。", "X"), "東京都のグループ。")
        self.assertEqual(stp.idolgenba_bio("", "X"), "")

    def test_tunecore_search_exact_candidates_only(self):
        items = stp.parse_tunecore_search(TC_SEARCH)
        self.assertEqual(len(items), 2)
        cands = stp.pick_tunecore_candidates(items, "Lumi7's")
        # 둘 다 nameJa가 'Lumi7’s'라 완전 일치 → 둘 다 후보(동명·중복 후보는 핸들로 가린다)
        self.assertEqual([c["id"] for c in cands], [846109])
        self.assertEqual(stp.pick_tunecore_candidates(items, "Lumi7’s Tribute")[0]["id"], 999)
        self.assertEqual(stp.pick_tunecore_candidates(items, "없는팀"), [])

    def test_tunecore_artist_parse(self):
        t = stp.parse_tunecore_artist(TC_ARTIST)
        self.assertEqual(t["nameKana"], "ルミナス")
        self.assertTrue(t["profileJa"].startswith("4/2 心斎橋BIGCAT"))
        self.assertEqual([m["name"] for m in t["members"]], ["新村　衛", "立花　璃央"])
        self.assertEqual(t["image"], "https://tcj.example/l7-large.png")
        self.assertIn("twitter", t["sns"])
        self.assertIsNone(stp.parse_tunecore_artist("<html>nope</html>"))

    def test_social_handle_and_clean_social_url(self):
        self.assertEqual(stp.social_handle("https://x.com/LiVS_idol"), "livsidol")
        self.assertEqual(stp.social_handle("https://www.instagram.com/luvless_info?igsh=x"), "luvlessinfo")
        self.assertEqual(stp.clean_social_url("x", "https://twitter.com/Lumi7s_official"),
                         "https://x.com/Lumi7s_official")
        self.assertEqual(stp.clean_social_url("instagram", "https://www.instagram.com/lumi7s_official?igsh=x&utm_source=qr"),
                         "https://www.instagram.com/lumi7s_official/")
        self.assertEqual(stp.clean_social_url("tiktok", "https://www.tiktok.com/@lumi7s_official?_t=1"),
                         "https://www.tiktok.com/@lumi7s_official")
        self.assertEqual(stp.clean_social_url("youtube", "https://www.youtube.com/channel/UC1234567890"),
                         "https://www.youtube.com/channel/UC1234567890")

    def test_liveidol_list_and_group_parse(self):
        idx = stp.parse_liveidol_group_list(LIVEIDOL_LIST)
        self.assertIn("livs", idx)
        self.assertEqual(idx["livs"]["url"], "https://liveidol.blog/group-profile/livs_idol/")
        g = stp.parse_liveidol_group(LIVEIDOL_GROUP)
        self.assertTrue(g["bio"].startswith("LiVS（リブス）は、東京を中心に"))
        self.assertEqual(g["base"], "東京")
        self.assertEqual(g["x"], "https://x.com/livs_idol")
        self.assertEqual(g["ogImage"], "https://liveidol.blog/wp-content/uploads/2026/06/livs.jpg")
        self.assertEqual([m["name"] for m in g["members"]], ["コンニチハクリニック", "ランルウ"])
        self.assertEqual(g["members"][0]["xUrl"], "https://x.com/HELLO_LiVS")

    def test_litlink_page_parse_strips_boilerplate(self):
        p = stp.parse_litlink_page(LITLINK)
        self.assertTrue(p["title"].startswith("Mi'Line Hearts"))
        self.assertEqual(p["description"], "ミラインハーツ｜2026.07.11-12 アニサマ2026 ミニステージでデビュー！｜物語を歌うアニソンガールズユニット")
        self.assertIn("milinehearts", p["handles"])
        self.assertIn("milinehearts", p["handles"])  # instagram miline_hearts → norm
        self.assertNotIn("intent", p["handles"])


@unittest.skipUnless(_DEPS_OK, "Pillow·requests 필요(sync_team_profiles 의존성)")
class NewSourceFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="new-sources-test-"))
        (self.tmp / "state").mkdir(parents=True, exist_ok=True)
        teams = [
            {"name": "Mi'Line Hearts", "eventCount": 13, "category": "underground", "target_type": "idol"},
            {"name": "Lumi7's", "eventCount": 12, "category": "underground", "target_type": "idol"},
            {"name": "Ainsel", "eventCount": 12, "category": "underground", "target_type": "idol"},
        ]
        self.teams_path = self.tmp / "idol_teams.json"
        self.teams_path.write_text(json.dumps({"schema": 1, "teams": teams}, ensure_ascii=False), encoding="utf-8")
        self.contacts_path = self.tmp / "contacts.csv"
        with self.contacts_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["지역", "팀명", "지역(활동거점)", "최근공연일", "6개월공연수", "3개월공연수",
                        "공식X", "공식사이트", "Instagram", "YouTube", "TikTok", "근거URL"])
        # idolgenba 이벤트 인덱스(로컬 데이터) + team_social(Lumi7's 핸들)
        (self.tmp / "idol_portal_events.json").write_text(json.dumps({"events": [
            {"sourceSite": "idolgenba", "detailUrl": "https://idolgenba.com/events/e1",
             "lineup": ["Mi’Line Hearts", "Ainsel"]}]}, ensure_ascii=False), encoding="utf-8")
        (self.tmp / "team_social.json").write_text(json.dumps({"teams": {
            "lumi7s": {"name": "Lumi7’s", "x": "https://x.com/Lumi7s_official", "instagram": "", "youtube": "", "mv": ""}}},
            ensure_ascii=False), encoding="utf-8")
        self.routes = {
            "idolgenba.com/events/e1": _html(IG_EVENT),
            "idolgenba.com/groups/g-3099f57f59": _html(IG_GROUP),
            "idolgenba.com/groups/g-0f857e4a25": _html(IG_GROUP_AINSEL),
            "keyword=Mi%27Line+Hearts": _html("<html>no results</html>"),
            "keyword=Lumi7%27s": _html(TC_SEARCH),
            "tunecore.co.jp/artists?id=846109": _html(TC_ARTIST),
            "keyword=Ainsel": _html(TC_SEARCH.replace("Lumi7’s", "AINSEL").replace("Lumi7s", "AINSEL")),
            "tunecore.co.jp/artists?id=999": _html(TC_ARTIST.replace("Lumi7s_official", "ainsel_official").replace("Lumi7’s", "AINSEL")),
            "liveidol.blog/group-profile/": _html(LIVEIDOL_LIST),
            "liveidol.blog/group-profile/livs_idol/": _html(LIVEIDOL_GROUP),
            "lit.link/milinehearts": _html(LITLINK),
            "lit.link/lumi7s_official": _html(LITLINK_OTHER),
        }
        self.ff = FakeFetcher(self.routes, oembed={"MiLineHearts", "Lumi7s_official"})
        self.sync = stp.Sync(_args(self.tmp, self.teams_path, self.contacts_path))
        self.sync.fetcher = self.ff

    def test_idolgenba_tunecore_litlink_flow_for_miline(self):
        prof, st, errs = self.sync.profile_team({"name": "Mi'Line Hearts", "eventCount": 13})
        self.assertEqual(st, "ok")
        ns = prof["newSourceLookup"]
        self.assertEqual(ns["idolgenba"]["status"], "matched")
        self.assertEqual(ns["idolgenba"]["members"], 2)
        self.assertEqual(prof["base"], "東京")
        self.assertEqual(prof["baseKo"], "도쿄")
        self.assertIn("idolgenba.com", prof["sources"])
        # idolgenba 설명 → bio(Ainsel 등에 쓰임), 여기서는 lit.link 설명이 더 높은 우선순위(2 > 1)
        self.assertEqual(prof["bioJa"], "ミラインハーツ｜2026.07.11-12 アニサマ2026 ミニステージでデビュー！｜物語を歌うアニソンガールズユニット")
        self.assertEqual(prof["bioJaSource"], "https://lit.link/milinehearts")
        self.assertEqual(prof["memberNames"], ["Ako Miura", "Honoka Honda"])
        # X 링크는 oEmbed 200만 채택
        self.assertEqual(prof["links"]["x"], "https://x.com/MiLineHearts")
        self.assertEqual(prof["linkChecks"]["x"]["method"], "oembed")
        self.assertTrue(prof["linkChecks"]["x"]["ok"])
        self.assertIn("lit.link", prof["sources"])

    def test_tunecore_requires_handle_overlap_and_disambiguates(self):
        # Lumi7's: team_social 핸들(lumi7s_official) ↔ TuneCore twitter 일치 → 채택
        prof, st, errs = self.sync.profile_team({"name": "Lumi7's", "eventCount": 12})
        self.assertEqual(st, "ok")
        self.assertEqual(prof["newSourceLookup"]["tunecore"]["status"], "matched")
        self.assertEqual(prof["newSourceLookup"]["tunecore"]["artistId"], 846109)
        self.assertEqual(prof["photo"], "images/lumi7s.webp")
        self.assertTrue(prof["bioJa"].startswith("4/2 心斎橋BIGCAT"))  # 개행은 공백으로
        self.assertEqual(prof["memberNames"], ["新村　衛", "立花　璃央"])
        self.assertEqual(prof["links"]["x"], "https://x.com/Lumi7s_official")
        self.assertEqual(prof["links"]["instagram"], "https://www.instagram.com/lumi7s_official/")
        self.assertEqual(prof["links"]["tiktok"], "https://www.tiktok.com/@lumi7s_official")

    def test_tunecore_same_name_without_handle_overlap_is_rejected(self):
        # Ainsel: TuneCore의 AINSEL은 히로시마 록밴드 — 핸들이 겹치지 않아 unverified로 버린다
        prof, st, errs = self.sync.profile_team({"name": "Ainsel", "eventCount": 12})
        self.assertEqual(prof["newSourceLookup"]["tunecore"]["status"], "unverified")
        self.assertNotIn("tunecore.jp", prof["sources"])
        self.assertNotIn("photo", prof)
        # idolgenba 설명(Ainsel｜…아이돌그룹。次のライブ…)만 bio로 — 접두어 'Ainselは'가 붙는다
        self.assertEqual(prof["bioJa"], "Ainselは東京都を中心に活動するアイドルグループ。")
        self.assertEqual(st, "partial")

    def test_x_oembed_404_drops_x_link(self):
        self.ff.oembed_ok = set()  # 모든 X 검증 실패
        prof, st, errs = self.sync.profile_team({"name": "Lumi7's", "eventCount": 12})
        self.assertNotIn("x", prof.get("links") or {})
        self.assertFalse(prof["linkChecks"]["x"]["ok"])
        self.assertEqual(prof["linkChecks"]["x"]["status"], 404)

    def test_new_source_rescan_selects_and_marks_state(self):
        state_path = self.tmp / "state" / "sync_state.json"
        state = {"version": 1, "teams": {}}
        for name in ("Mi'Line Hearts", "Lumi7's", "Ainsel"):
            state["teams"][stp.norm_name(name)] = {
                "name": name, "lastProfileAttemptAt": stp.now_iso(), "lastProfileStatus": "no_source",
                "attempts": 1, "lastErrors": [], "idolwatchSearchedAt": stp.now_iso()}
        state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        s = stp.Sync(_args(self.tmp, self.teams_path, self.contacts_path, new_source_rescan=False))
        s.fetcher = self.ff
        # 일반 모드(쿨다운)에서는 선택 0, new_source_rescan은 공연 많은 순 전체 선택
        self.assertEqual(s.select(limit=10), [])
        s.args = _args(self.tmp, self.teams_path, self.contacts_path, new_source_rescan=True)
        self.assertEqual([t["name"] for t in s.select(limit=2)], ["Mi'Line Hearts", "Ainsel"])
        s.args = _args(self.tmp, self.teams_path, self.contacts_path, new_source_rescan=True)
        s.run_profiles(limit=1)
        st = json.loads(state_path.read_text(encoding="utf-8"))["teams"]
        myd = st[stp.norm_name("Mi'Line Hearts")]
        self.assertTrue(myd.get("newSourcesSearchedAt"))
        self.assertEqual(myd["newSourceStatuses"]["idolgenba"], "matched")
        nxt = [t["name"] for t in s.select(limit=10)]
        self.assertNotIn("Mi'Line Hearts", nxt)

    def test_new_sources_can_be_disabled(self):
        s = stp.Sync(_args(self.tmp, self.teams_path, self.contacts_path,
                           idolgenba_lookup=False, tunecore_lookup=False, liveidol_lookup=False, litlink_lookup=False))
        s.fetcher = self.ff
        prof, st, errs = s.profile_team({"name": "Mi'Line Hearts", "eventCount": 13})
        self.assertNotIn("newSourceLookup", prof)
        self.assertEqual(self.ff.calls, [])
        self.assertEqual(st, "no_source")


if __name__ == "__main__":
    unittest.main()
