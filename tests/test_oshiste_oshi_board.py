"""오프라인 단위 테스트: 아티스트별 오시 게시판 (게시판장 신청 · 글 · data/oshi_boards.json · 페이지).

실제 Sheets·네트워크는 쓰지 않는다(가짜 워크북). 기존 board.html 기능은 건드리지 않는다.
"""
import datetime
import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_board as sb  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

TODAY = datetime.date(2026, 12, 22)
BASE = "https://senatomatoma-glitch.github.io/oshiste/"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

HANGUL = re.compile(r"[\u1100-\u11FF\u3130-\u318F\uA960-\uA97F\uAC00-\uD7A3]")
JA = re.compile(r"[\u3040-\u309F\u30A0-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF\uFF66-\uFF9F]")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+\s*@\s*[A-Za-z0-9\-]+(?:\s*\.\s*[A-Za-z0-9\-]+)+\s*\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)0\d{1,4}-\d{1,4}-\d{3,4}(?!\d)")

JA_APPS_HEADER = [
    "타임스탬프", "希望チーム名", "申請者ニックネーム", "連絡用 X / SNS ハンドル",
    "掲示板のひとこと紹介・運営計画", "代表の応援メッセージ（任意）", "公開・運営ルールへの同意",
    "status", "team_key", "approved_at", "notice_ko", "notice_ja",
]
KO_APPS_HEADER = [
    "타임스탬프", "희망 팀명", "신청자 닉네임", "연락용 X/SNS 핸들", "게시판 한 줄 소개·운영 계획",
    "대표 응원 메시지(선택)", "공개·운영 규칙 동의", "status", "team_key", "approved_at",
    "notice_ko", "notice_ja",
]
JA_POSTS_HEADER = [
    "타임스탬프", "チーム名", "投稿者ニックネーム", "タイトル", "本文", "投稿の種類", "参考URL（任意）",
    "投稿ルールへの同意", "status", "team_key", "is_pinned",
]
KO_POSTS_HEADER = [
    "타임스탬프", "팀명", "작성자 닉네임", "제목", "본문", "글 종류", "참고 URL(선택)",
    "게시 규칙 동의", "status", "team_key", "is_pinned",
]
CONFIG_ROWS = [
    ["key", "value", "memo"],
    ["expire_days", "14", ""],
    ["oshi_board_app_form_url", "https://docs.google.com/forms/d/e/JA_APPS/viewform", ""],
    ["oshi_board_app_form_url_ko", "https://docs.google.com/forms/d/e/KO_APPS/viewform", ""],
    ["oshi_board_post_form_url", "https://docs.google.com/forms/d/e/JA_POSTS/viewform", ""],
    ["oshi_board_post_form_url_ko", "https://docs.google.com/forms/d/e/KO_POSTS/viewform", ""],
]


def _tel(body: str) -> str:
    """테스트 전용 합성 전화번호 (실제 번호 아님)."""
    return "0" + "80-" + body


def ko_apps_row(ts="2026. 12. 22 오전 10:00:00", team="NO♡AF", nickname="노아 관리인",
                handle="@noaf_manager", intro="매일 응원 글을 올리는 게시판", message="NO♡AF 최고!",
                agree="동의", status="승인", team_key="", approved_at="2026-12-22",
                notice_ko="", notice_ja=""):
    return [ts, team, nickname, handle, intro, message, agree, status, team_key, approved_at,
            notice_ko, notice_ja]


def ja_apps_row(ts="2026. 12. 22 오전 10:00:00", team="みありー", nickname="みあサポ",
                handle="@miary_fan", intro="みありー応援掲示板", message="推せる！",
                agree="同意", status="승인", team_key="", approved_at="2026-12-22",
                notice_ko="", notice_ja="毎日応援しよう"):
    return [ts, team, nickname, handle, intro, message, agree, status, team_key, approved_at,
            notice_ko, notice_ja]


def ko_posts_row(ts="2026. 12. 22 오전 11:00:00", team="NO♡AF", author="노아팬", title="오늘 응원",
                 body="오늘도 화이팅!", kind="응원", url="", agree="동의", status="공개",
                 team_key="", is_pinned=""):
    return [ts, team, author, title, body, kind, url, agree, status, team_key, is_pinned]


def ja_posts_row(ts="2026. 12. 22 오전 11:30:00", team="みありー", author="みあ팬", title="初投稿",
                 body="みありー最高！", kind="応援", url="https://example.com/miary", agree="同意",
                 status="공개", team_key="", is_pinned=""):
    return [ts, team, author, title, body, kind, url, agree, status, team_key, is_pinned]


def workbook(**tabs):
    base = [{"title": "config", "values": CONFIG_ROWS}]
    for name, rows in tabs.items():
        base.append({"title": name, "values": rows})
    return {"timezone": "Asia/Tokyo", "tabs": base}


class OshiBoardDetectTests(unittest.TestCase):
    def test_detect_tables_finds_four_oshi_board_tabs(self):
        wb = workbook(
            oshi_board_apps=[JA_APPS_HEADER], ko_oshi_board_apps=[KO_APPS_HEADER],
            oshi_board_posts=[JA_POSTS_HEADER], ko_oshi_board_posts=[KO_POSTS_HEADER],
        )
        tables = sb.detect_tables(wb)
        for key in ("oshi_board_apps", "ko_oshi_board_apps", "oshi_board_posts", "ko_oshi_board_posts"):
            self.assertIsNotNone(tables.get(key), key)
            self.assertEqual(tables[key]["title"], key)
        # 기존 탭 감지와 섞이지 않는다
        for key in ("posts", "ko_posts", "submissions", "verifications", "reports"):
            self.assertIsNone(tables.get(key), key)

    def test_missing_tabs_produce_empty_doc_without_error(self):
        out = sb.build_all(workbook(), today=TODAY)
        doc = out["oshi_boards_doc"]
        self.assertEqual(doc["boards"], [])
        self.assertEqual(doc["posts"], [])
        self.assertEqual(doc["meta"]["counts"], {"boards": 0, "posts": 0})
        self.assertEqual(doc["meta"]["forms"]["appsKo"], "https://docs.google.com/forms/d/e/KO_APPS/viewform")


class OshiBoardAppsTests(unittest.TestCase):
    def test_only_approved_apps_are_exported(self):
        wb = workbook(
            ko_oshi_board_apps=[KO_APPS_HEADER,
                                ko_apps_row(status="승인"),
                                ko_apps_row(team="대기팀", status="대기"),
                                ko_apps_row(team="거절팀", status="거절")],
            oshi_board_apps=[JA_APPS_HEADER, ja_apps_row(status="승인")],
        )
        doc = sb.build_all(wb, today=TODAY)["oshi_boards_doc"]
        self.assertEqual(len(doc["boards"]), 2)
        by_key = {b["teamKey"]: b for b in doc["boards"]}
        self.assertEqual(set(by_key), {"noaf", "みありー"})
        noaf = by_key["noaf"]
        self.assertEqual(noaf["team"], "NO♡AF")
        self.assertEqual(noaf["manager"]["handle"], "@noaf_manager")
        self.assertEqual(noaf["manager"]["nickname"], "노아 관리인")
        self.assertEqual(noaf["manager"]["links"]["x"], "https://x.com/noaf_manager")
        self.assertEqual(noaf["intro"], "매일 응원 글을 올리는 게시판")
        self.assertEqual(noaf["message"], "NO♡AF 최고!")
        self.assertEqual(noaf["noticeKo"], "")
        self.assertEqual(noaf["approvedAt"], "2026-12-22")
        self.assertEqual(noaf["lang"], "ko")
        miary = by_key["みありー"]
        self.assertEqual(miary["noticeJa"], "毎日応援しよう")
        self.assertEqual(miary["lang"], "ja")
        self.assertEqual(miary["teamKo"], "미아리")  # idol_teams.json 보강
        self.assertIn("teamKo", noaf)
        self.assertIn("photo", noaf)

    def test_team_key_normalization_and_admin_override(self):
        wb = workbook(ko_oshi_board_apps=[KO_APPS_HEADER,
                                          ko_apps_row(team="超★NOVA24’"),
                                          ko_apps_row(team="任意チーム", team_key="custom-key")])
        doc = sb.build_all(wb, today=TODAY)["oshi_boards_doc"]
        keys = {b["teamKey"] for b in doc["boards"]}
        self.assertEqual(keys, {"超nova24", "custom-key"})
        # board_team_key 는 team-card.js normName 과 같은 규칙
        self.assertEqual(sb.board_team_key("NO♡AF"), "noaf")
        self.assertEqual(sb.board_team_key("みありー"), "みありー")
        self.assertEqual(sb.board_team_key("LuvHz"), "luvhz")

    def test_app_requires_agreement_and_valid_public_handle(self):
        wb = workbook(ko_oshi_board_apps=[KO_APPS_HEADER,
                                          ko_apps_row(team="무동의팀", agree=""),
                                          ko_apps_row(team="전화핸들팀", handle=_tel("1111-2222")),
                                          ko_apps_row(team="메일핸들팀", handle="fan@example.com"),
                                          ko_apps_row(team="핸들없음", handle="not a handle!!"),
                                          ko_apps_row(team="XURL팀", handle="https://x.com/url_team")])
        out = sb.build_all(wb, today=TODAY)
        doc = out["oshi_boards_doc"]
        self.assertEqual([b["team"] for b in doc["boards"]], ["XURL팀"])
        self.assertEqual(doc["boards"][0]["manager"]["handle"], "@url_team")
        reasons = out["oshi_board_stats"]["app_reasons"]
        self.assertEqual(reasons.get("no_agree"), 1)
        self.assertEqual(out["oshi_board_stats"]["app_rejected"], 4)

    def test_app_pii_is_blocked_with_nfkc_guard(self):
        # 전각·구분자 섞인 전화번호와 메일은 닉네임·소개·공지 어디에 있어도 행째 차단
        fullwidth_tel = "０９０ー１２３４ー５６７８"
        wb = workbook(ko_oshi_board_apps=[KO_APPS_HEADER,
                                          ko_apps_row(team="PII팀1", nickname="연락 " + fullwidth_tel),
                                          ko_apps_row(team="PII팀2", intro="메일 fan@example.com 으로"),
                                          ko_apps_row(team="PII팀3", notice_ko="전화 " + _tel("9999-0000")),
                                          ko_apps_row(team="PII팀4", message="https://spam.example.com"),
                                          ko_apps_row(team="안전팀", nickname="안전닉", intro="응원해요!")])
        doc = sb.build_all(wb, today=TODAY)["oshi_boards_doc"]
        self.assertEqual([b["team"] for b in doc["boards"]], ["안전팀"])
        blob = json.dumps(doc, ensure_ascii=False)
        self.assertIsNone(EMAIL_RE.search(blob))
        self.assertIsNone(PHONE_RE.search(blob))
        self.assertNotIn("０９０", blob)
        self.assertNotIn("12345678", blob)

    def test_duplicate_team_key_keeps_first(self):
        wb = workbook(ko_oshi_board_apps=[KO_APPS_HEADER,
                                          ko_apps_row(team="NO♡AF", nickname="첫번째"),
                                          ko_apps_row(team="noaf", nickname="두번째")])
        out = sb.build_all(wb, today=TODAY)
        doc = out["oshi_boards_doc"]
        self.assertEqual(len(doc["boards"]), 1)
        self.assertEqual(doc["boards"][0]["manager"]["nickname"], "첫번째")
        self.assertEqual(out["oshi_board_stats"]["app_reasons"].get("duplicate_team"), 1)


class OshiBoardPostsTests(unittest.TestCase):
    def base_wb(self, **extra):
        tabs = dict(
            ko_oshi_board_apps=[KO_APPS_HEADER, ko_apps_row(status="승인")],
            oshi_board_apps=[JA_APPS_HEADER, ja_apps_row(status="승인")],
        )
        tabs.update(extra)
        return workbook(**tabs)

    def test_only_public_and_pinned_posts_are_exported(self):
        wb = self.base_wb(
            ko_oshi_board_posts=[KO_POSTS_HEADER,
                                 ko_posts_row(title="공개글", status="공개"),
                                 ko_posts_row(title="고정글", status="고정", is_pinned="예"),
                                 ko_posts_row(title="숨김글", status="숨김"),
                                 ko_posts_row(title="빈상태글", status="")],
            oshi_board_posts=[JA_POSTS_HEADER, ja_posts_row(status="공개")],
        )
        doc = sb.build_all(wb, today=TODAY)["oshi_boards_doc"]
        titles = [p["title"] for p in doc["posts"]]
        self.assertEqual(set(titles), {"공개글", "고정글", "初投稿"})
        self.assertNotIn("숨김글", titles)
        self.assertNotIn("빈상태글", titles)
        pinned = [p for p in doc["posts"] if p["pinned"]]
        self.assertEqual([p["title"] for p in pinned], ["고정글"])
        # 고정 글은 목록 상단 우선 정렬
        self.assertTrue(doc["posts"][0]["pinned"])
        self.assertEqual(doc["posts"][0]["title"], "고정글")
        noaf = [b for b in doc["boards"] if b["teamKey"] == "noaf"][0]
        self.assertEqual(noaf["postCount"], 2)
        self.assertEqual(noaf["pinnedCount"], 1)
        miary = [b for b in doc["boards"] if b["teamKey"] == "みありー"][0]
        self.assertEqual(miary["postCount"], 1)
        # 최신순: 공개글(11:00) vs 고정글(같은 시각·다른 제목) — 고정 우선 뒤 최신순
        # (is_pinned 만 켠 상태에서 공개 상태인 글도 핀으로 정렬된다)
        wb2 = self.base_wb(ko_oshi_board_posts=[KO_POSTS_HEADER,
                                                ko_posts_row(title="핀", status="공개", is_pinned="1")])
        doc2 = sb.build_all(wb2, today=TODAY)["oshi_boards_doc"]
        self.assertTrue(doc2["posts"][0]["pinned"])

    def test_posts_are_newest_first_within_same_pin_state(self):
        wb = self.base_wb(ko_oshi_board_posts=[KO_POSTS_HEADER,
                                               ko_posts_row(ts="2026. 12. 22 오전 9:00:00", title="아침글"),
                                               ko_posts_row(ts="2026. 12. 22 오후 1:00:00", title="점심글"),
                                               ko_posts_row(ts="2026. 12. 22 오전 11:00:00", title="오전글")])
        doc = sb.build_all(wb, today=TODAY)["oshi_boards_doc"]
        self.assertEqual([p["title"] for p in doc["posts"]], ["점심글", "오전글", "아침글"])
        self.assertEqual(doc["posts"][0]["createdAt"], "2026-12-22 13:00")

    def test_posts_for_unopened_team_are_dropped(self):
        wb = self.base_wb(ko_oshi_board_posts=[KO_POSTS_HEADER,
                                               ko_posts_row(team="게시판없는팀", title="버려질 글")])
        out = sb.build_all(wb, today=TODAY)
        self.assertEqual(out["oshi_boards_doc"]["posts"], [])
        self.assertEqual(out["oshi_board_stats"]["post_reasons"].get("unopened_team"), 1)

    def test_post_kinds_map_ja_ko_and_unknown_becomes_other(self):
        wb = self.base_wb(
            ko_oshi_board_posts=[KO_POSTS_HEADER,
                                 ko_posts_row(title="응원", kind="응원"),
                                 ko_posts_row(title="후기", kind="후기"),
                                 ko_posts_row(title="정보", kind="정보"),
                                 ko_posts_row(title="질문", kind="질문"),
                                 ko_posts_row(title="기타", kind="잡담")],
            oshi_board_posts=[JA_POSTS_HEADER,
                              ja_posts_row(title="応援", kind="応援"),
                              ja_posts_row(title="レポ", kind="レポ"),
                              ja_posts_row(title="情報", kind="情報"),
                              ja_posts_row(title="質問", kind="質問")],
        )
        doc = sb.build_all(wb, today=TODAY)["oshi_boards_doc"]
        kinds = {p["title"]: (p["kind"], p["kindKo"], p["kindJa"]) for p in doc["posts"]}
        self.assertEqual(kinds["응원"], ("cheer", "응원", "応援"))
        self.assertEqual(kinds["応援"], ("cheer", "응원", "応援"))
        self.assertEqual(kinds["후기"][0], "report")
        self.assertEqual(kinds["レポ"][0], "report")
        self.assertEqual(kinds["정보"][0], "info")
        self.assertEqual(kinds["情報"][0], "info")
        self.assertEqual(kinds["질문"][0], "question")
        self.assertEqual(kinds["質問"][0], "question")
        self.assertEqual(kinds["기타"][0], "other")

    def test_post_pii_and_missing_agreement_are_rejected(self):
        wb = self.base_wb(
            ko_oshi_board_posts=[KO_POSTS_HEADER,
                                 ko_posts_row(title="동의없음", agree=""),
                                 ko_posts_row(title="전화본문", body="연락 " + _tel("1234-5678")),
                                 ko_posts_row(title="메일 fan@example.com"),
                                 ko_posts_row(title="안전글", body="좋아요!", url="https://example.com/a")],
            oshi_board_posts=[JA_POSTS_HEADER,
                              ja_posts_row(title="전화", body="電話 ０９０ー１１１１ー２２２２")],
        )
        out = sb.build_all(wb, today=TODAY)
        doc = out["oshi_boards_doc"]
        self.assertEqual([p["title"] for p in doc["posts"]], ["안전글"])
        self.assertEqual(doc["posts"][0]["url"], "https://example.com/a")
        blob = json.dumps(doc, ensure_ascii=False)
        self.assertIsNone(EMAIL_RE.search(blob))
        self.assertIsNone(PHONE_RE.search(blob))
        self.assertIn("no_agree", out["oshi_board_stats"]["post_reasons"])
        # http(s) 가 아닌 참고 URL 은 버린다(글은 유지)
        wb2 = self.base_wb(ko_oshi_board_posts=[KO_POSTS_HEADER,
                                                ko_posts_row(title="이상한URI", url="javascript:alert(1)")])
        doc2 = sb.build_all(wb2, today=TODAY)["oshi_boards_doc"]
        self.assertEqual(len(doc2["posts"]), 1)
        self.assertEqual(doc2["posts"][0]["url"], "")

    def test_doc_meta_counts_and_forms(self):
        wb = self.base_wb(ko_oshi_board_posts=[KO_POSTS_HEADER, ko_posts_row()])
        out = sb.build_all(wb, today=TODAY)
        doc = out["oshi_boards_doc"]
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["meta"]["counts"], {"boards": 2, "posts": 1})
        self.assertEqual(doc["meta"]["forms"], {
            "apps": "https://docs.google.com/forms/d/e/JA_APPS/viewform",
            "appsKo": "https://docs.google.com/forms/d/e/KO_APPS/viewform",
            "post": "https://docs.google.com/forms/d/e/JA_POSTS/viewform",
            "postKo": "https://docs.google.com/forms/d/e/KO_POSTS/viewform",
        })
        # 기존 board.json 동작은 그대로 (게시판 글 0·에러 0)
        self.assertEqual(out["board_doc"]["posts"], [])
        self.assertIsNotNone(out["board_doc"]["meta"]["forms"]["postKo"])


class OshiBoardPublicFilesTests(unittest.TestCase):
    def read(self, name):
        return (ROOT / name).read_text(encoding="utf-8")

    def test_checked_in_oshi_boards_json_shape_and_public_safety(self):
        doc = json.loads(self.read("data/oshi_boards.json"))
        self.assertEqual(doc["schema"], 1)
        self.assertIn("boards", doc)
        self.assertIn("posts", doc)
        for key in ("apps", "appsKo", "post", "postKo"):
            self.assertIn(key, doc["meta"]["forms"])
            self.assertTrue(doc["meta"]["forms"][key].startswith("https://docs.google.com/forms/"))
        blob = json.dumps(doc, ensure_ascii=False)
        self.assertIsNone(EMAIL_RE.search(blob))
        self.assertIsNone(PHONE_RE.search(blob))
        # 승인된 게시판만: 모든 board 는 teamKey·manager.handle 을 가진다
        for b in doc["boards"]:
            self.assertRegex(b["teamKey"], r"^[0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3_-]{1,48}$")
            self.assertTrue(b["manager"]["handle"].startswith("@"))

    def test_page_head_meta_and_brand_tokens(self):
        html = self.read("oshi-board.html")
        head, body = html.split("</head>", 1)
        self.assertIn('<meta name="robots" content="index,follow">', head)
        self.assertIn('<link rel="canonical" href="%soshi-board.html">' % BASE, head)
        self.assertIn('<meta property="og:url" content="%soshi-board.html">' % BASE, head)
        self.assertIn('<meta property="og:type" content="website">', head)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', head)
        desc = re.search(r'<meta name="description" content="([^"]+)">', head)
        self.assertIsNotNone(desc)
        self.assertGreaterEqual(len(desc.group(1)), 40)
        self.assertLessEqual(len(desc.group(1)), 160)
        self.assertIn('src="assets/oshiste-mark.png"', body)
        self.assertIn('id="lang-toggle"', body)
        self.assertIn("assets/oshi-board.css", html)
        self.assertIn("assets/oshi-board.js", html)
        css = self.read("assets/oshi-board.css")
        for token in ("Hiragino Maru Gothic ProN", "ヒラギノ丸ゴ ProN", "#FFFDFB", "#F2789B", "#A8E6CF"):
            self.assertIn(token, css, token)
        self.assertEqual(idol.public_safety_violations(html), [])
        self.assertEqual(idol.public_safety_violations(self.read("assets/oshi-board.js")), [])

    def test_ko_ja_attributes_are_complete_and_language_pure(self):
        html = self.read("oshi-board.html")
        kos = re.findall(r'data-ko="([^"]+)"', html)
        jas = re.findall(r'data-ja="([^"]+)"', html)
        self.assertEqual(len(kos), len(jas))
        self.assertGreater(len(kos), 40)
        for value in kos:
            self.assertIsNone(JA.search(value), value)
        for value in jas:
            self.assertIsNone(HANGUL.search(value), value)
        ko_hrefs = re.findall(r'data-ko-href="([^"]+)"', html)
        ja_hrefs = re.findall(r'data-ja-href="([^"]+)"', html)
        self.assertEqual(len(ko_hrefs), len(ja_hrefs))
        self.assertEqual(len(ko_hrefs), 2)
        for value in ko_hrefs:
            self.assertRegex(value, r"^https://docs\.google\.com/forms/d/e/[^/]+/viewform$")
        for value in ja_hrefs:
            self.assertRegex(value, r"^https://docs\.google\.com/forms/d/e/[^/]+/viewform$")

    def test_footer_links_and_cross_navigation(self):
        html = self.read("oshi-board.html")
        for name in ("idol-stay.html", "planner.html", "venues.html", "top.html", "board.html",
                     "shop.html", "groupbuy.html", "anniversary.html", "ads.html", "legal.html"):
            self.assertIn('href="%s"' % name, html, name)
        for anchor in ("terms", "privacy", "tokushoho"):
            self.assertIn('href="legal.html#%s"' % anchor, html)

    def test_every_public_page_links_to_oshi_board(self):
        for name in ("idol-stay.html", "config/idol_stay_template.html", "planner.html", "venues.html",
                     "top.html", "board.html", "shop.html", "groupbuy.html", "anniversary.html",
                     "ads.html", "legal.html"):
            self.assertIn('href="oshi-board.html"', self.read(name), name)
        board = self.read("board.html")
        self.assertIn('data-i18n="navOshiBoard"', board)
        self.assertIn('navOshiBoard: "👑 오시 게시판"', board)
        self.assertIn('navOshiBoard: "👑 推し掲示板"', board)

    def test_robots_and_sitemap_include_oshi_board(self):
        robots = self.read("robots.txt")
        self.assertIn("Allow: /oshiste/oshi-board.html", robots)
        root = ET.fromstring(self.read("sitemap.xml"))
        locs = [u.findtext("sm:loc", namespaces=NS) for u in root.findall("sm:url", NS)]
        self.assertIn(BASE + "oshi-board.html", locs)
        self.assertEqual(len(locs), len(set(locs)))

    def test_team_card_modal_has_oshi_board_cta(self):
        js = self.read("assets/team-card.js")
        css = self.read("assets/team-card.css")
        for needle in ("data/oshi_boards.json", "?team=", "BOARD_PAGE", "makeBoardCta",
                       "boardOpen: \"💬 오시 게시판\"", "boardApply: \"👑 게시판장 신청\"",
                       "boardOpen: \"💬 推し掲示板\"", "boardApply: \"👑 管理人に申請\""):
            self.assertIn(needle, js, needle)
        self.assertEqual(js.count("body.appendChild(makeBoardCta(name));"), 2)
        self.assertIn(".tc-board-btn", css)
        self.assertIn(".tc-board-btn.is-open", css)
        self.assertEqual(idol.public_safety_violations(js), [])
        self.assertEqual(idol.public_safety_violations(css), [])


if __name__ == "__main__":
    unittest.main()
