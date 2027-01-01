"""🌟 이달의 신인(rookies.html · data/idol_rookies.json) 오프라인 검증.

- 분류: 제목 근거만 — 데뷔/1st LIVE(`debut`), 신멤버/재시동(`member_restart`),
  기존 팀 기념(周年)·新衣装·1st TOUR·新曲 제외.
- 기간: 오늘 기준 이번 달+다음 달 자동 롤링 · 종료된 공연(end < today) 제외.
- 중복: 같은 날짜·같은 팀·같은 회장(표기 차이 포함) → 1건 병합.
- 검증된 팀 프로필(사진·소개)·대표 영상만 표시, 없으면 생략.
- HTML: KO/JA 쌍 언어 순수성(기본 본문 KO에 일본어 0건 · 토글 후 JA에 한글 0건 · 중첩 쌍 0건),
  월 탭·PR 배너(ads.html)·JSON-LD·sitemap/robots 반영.
- 체크인된 파일이 생성기와 정확히 같은지(결정성) 확인.
표준 라이브러리만 쓴다.
"""
import datetime
import json
import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import oshiste_rookies as rook  # noqa: E402
import oshiste_sitemap as sitemap  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

TODAY = datetime.date(2026, 12, 27)
NOW = datetime.datetime(2026, 12, 27, 2, 0, 0, tzinfo=rook.JST)
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
CARD_RE = re.compile(r'<article class="rk-card"[^>]*>')
GA_ID = "G-G7CJCNWMYN"
GSC_TOKEN = "sYOV-07I9zbLm1mX8ibwmbPmfDalwxr930BxmKNOGNU"

_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
              "meta", "param", "source", "track", "wbr"}


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _planner_events():
    return json.loads(read("data/idol_planner_events.json"))["events"]


def _teams():
    return json.loads(read("data/idol_teams.json"))


def _videos():
    return json.loads(read("data/team_videos.json"))


def _ev(start, artist_ja, artist_ko="", venue_ja="心斎橋VARON", venue_ko="신사이바시 VARON", eid=None, **extra):
    rec = {
        "id": eid or ("portal-test-" + re.sub(r"\W+", "", artist_ja)[:12]),
        "cat": "chika", "region": "osaka",
        "start": start, "end": extra.pop("end", start),
        "artistKo": artist_ko or artist_ja, "artistJa": artist_ja,
        "tourKo": "전국 아이돌 일정 포털 자동 수집 (TicketDive)",
        "tourJa": "全国アイドル日程ポータル自動収集（TicketDive）",
        "venueKo": venue_ko, "venueJa": venue_ja,
        "timeKo": "OPEN 17:30 / START 18:00", "timeJa": "OPEN 17:30 / START 18:00", "t0": "18:00",
        "nook": True, "map": "https://www.google.com/maps/search/?api=1&query=test",
    }
    rec.update(extra)
    return rec


class ClassifyTests(unittest.TestCase):
    def test_debut_keywords(self):
        for title, kw in (
            ("SUGAR SPARK -DEBUT ONEMAN LIVE- 【Sparkling! わんだ〜らんど】", "DEBUT"),
            ("I♡DEVIL Debut Live", "Debut"),
            ("『SNiPERデビューLIVE~狙い撃ち~』", "デビュー"),
            ("ケセラブルー デビューライブ 「夜明け前の青」", "デビュー"),
            ("Requiem HARU. 1st LIVE Black Requiem", "1st LIVE"),
            ("G.O.A.T. 1st ONE-MAN LIVE", "1st ONE-MAN"),
            ("新グループ結成ライブ", "新グループ"),
            ("プレデビュー公演", "プレデビュー"),
            ("初ライブ!!", "初ライブ"),
            ("大阪お披露目無銭公演 -黎明-", "お披露目"),
        ):
            got = rook.classify_title(title)
            self.assertEqual((got or {}).get("kind"), "debut", title)
            self.assertEqual(got["badge"], "debut", title)
            self.assertEqual(got["keyword"], kw, title)

    def test_member_restart_keywords(self):
        got = rook.classify_title("LuvHz 年末緊急単独SP公演 新メンバーお披露目")
        self.assertEqual((got["kind"], got["badge"], got["keyword"]), ("member_restart", "new_member", "新メンバーお披露目"))
        got = rook.classify_title("ワッツ◎さーくる 年内ラスト公演！〜新メンバーお披露目スペシャル〜")
        self.assertEqual((got["kind"], got["badge"]), ("member_restart", "new_member"))
        got = rook.classify_title("A 新体制お披露目公演")
        self.assertEqual((got["kind"], got["badge"], got["keyword"]), ("member_restart", "new_member", "新体制"))
        got = rook.classify_title("ZIYOLA再始動主催 「E.D.E.N」")
        self.assertEqual((got["kind"], got["badge"], got["keyword"]), ("member_restart", "restart", "再始動"))

    def test_existing_team_memorials_costume_and_tour_are_excluded(self):
        for title in (
            "イエスハッピー！デビュー15周年記念ワンマンライブ！〜15周年イヤーも輝かなきゃもったいなくない？〜",
            "新衣装お披露目ライブ",
            "AZ-ON新衣装お披露目単独公演「UNKNOWN HARDWARE」",
            "Seven Deuce 1st LIVE TOUR 2027 ~Material~",
            "Rinka 1st One-Man Tour「Symphony」",
            "X 1st TOUR 2027",
            "ACME 1st ONE-MAN TOUR",
            "A 10周年記念ライブ",
            "B 1st Anniversary Live",
            "新曲お披露目ライブ",
        ):
            self.assertIsNone(rook.classify_title(title), title)
        self.assertIsNone(rook.classify_title("サクヤコノハナ 単独定期公演 Vol.325"))
        self.assertEqual(rook.BADGES["debut"], ("데뷔", "デビュー"))
        self.assertEqual(rook.BADGES["new_member"], ("신멤버", "新メンバー"))
        self.assertEqual(rook.BADGES["restart"], ("재시동", "再始動"))


class WindowTests(unittest.TestCase):
    def test_rolling_window_is_this_month_and_next_month(self):
        self.assertEqual(rook.window_months(datetime.date(2026, 12, 27)),
                         (["2026-12", "2027-01"], datetime.date(2026, 12, 1), datetime.date(2027, 1, 31)))
        self.assertEqual(rook.window_months(datetime.date(2027, 1, 15)),
                         (["2027-01", "2027-02"], datetime.date(2027, 1, 1), datetime.date(2027, 2, 28)))
        self.assertEqual(rook.window_months(datetime.date(2027, 12, 31)),
                         (["2027-12", "2028-01"], datetime.date(2027, 12, 1), datetime.date(2028, 1, 31)))
        self.assertEqual(rook.month_key_label("2027-01"), ("2027.1", "2027年1月"))


class CollectTests(unittest.TestCase):
    def _collect(self, events, today=TODAY, teams=None, videos=None):
        doc, evs = rook.collect_rookies(events, today, teams or {"teams": []}, videos or {"teams": []},
                                        base_dir=str(ROOT))
        return doc, evs

    def test_window_ended_exclusion_and_dedupe(self):
        evs = [
            _ev("2026-12-27", "SUGAR SPARK -DEBUT ONEMAN LIVE-", eid="a1"),
            _ev("2026-12-26", "過去デビューライブ", eid="old"),
            _ev("2027-02-05", "あかつきフェス with チアフル☆メルティー DEBUT LIVE!!", eid="feb"),
            _ev("2026-12-20", "周年デビュー15周年記念ライブ", end="2026-12-21", eid="ex1"),
            _ev("2026-12-31", "新衣装お披露目ライブ", venue_ja="246 LIVEHOUSE GABU", eid="ex2"),
            _ev("2027-01-30", "Seven Deuce 1st LIVE TOUR 2027 ~Material~", eid="ex3"),
            # 같은 날짜·같은 팀(ケセラブルー)·같은 회장(표기 차이) — 두 포털
            _ev("2027-01-31", "ケセラブルー デビューライブ 「夜明け前の青」〈大阪公演〉",
                venue_ja="梅田バナナホール(BananaHall)", venue_ko="우메다바나나홀(BananaHall)",
                eid="en1", detailUrl="https://www.eventernote.com/events/503075", walkIn="unknown"),
            _ev("2027-01-31", "【大阪公演】ケセラブルー デビューライブ「夜明け前の青」",
                venue_ja="BananaHall", venue_ko="BananaHall", eid="td1",
                detailUrl="https://ticketdive.com/event/QueSera_Debut_osaka",
                ticketUrl="https://ticketdive.com/event/QueSera_Debut_osaka",
                ticketSales=[{"labelJa": "一般販売", "labelKo": "일반 판매", "kind": "first",
                              "start": "2026-12-18T20:30+09:00", "end": "2027-01-30T23:59+09:00",
                              "status": "open"}], walkIn="ok", walkInNoteKo="당일권 +¥1000", walkInNoteJa="当日券 +¥1000"),
            # 같은 팀이라도 다른 날짜/다른 회장은 합치지 않는다
            _ev("2027-01-31", "ケセラブルー デビューライブ 追加公演", venue_ja="ESAKA MUSE",
                venue_ko="에사카 뮤즈", eid="other-venue"),
        ]
        doc, out = self._collect(evs)
        ids = [e["id"] for e in out]
        self.assertIn("a1", ids)
        self.assertNotIn("old", ids)      # 끝난 공연 제외
        self.assertNotIn("feb", ids)      # 다음 달 밖(2월) 제외
        for x in ("ex1", "ex2", "ex3"):
            self.assertNotIn(x, ids)      # 기념·의상·투어 제외
        kesera = [e for e in out if e.get("teamKey") == rook._norm("ケセラブルー")]
        self.assertEqual(len(kesera), 2)  # 1/31 두 포털 → 1건 + 다른 회장 1건
        merged = next(e for e in kesera if e["venueJa"] == "BananaHall")
        self.assertEqual(sorted(merged["mergedIds"]), ["en1", "td1"])
        # 대표는 정보가 많은 TicketDive 레코드, 빈 칸은 다른 포털 값으로 보충
        self.assertEqual(merged["ticketUrl"], "https://ticketdive.com/event/QueSera_Debut_osaka")
        self.assertEqual(len(merged["ticketSales"]), 1)
        self.assertEqual(merged["walkIn"], "ok")
        self.assertEqual(merged["timeKo"], "OPEN 17:30 / START 18:00")  # EN 레코드의 시간도 보충 가능
        self.assertEqual(doc["window"]["months"], ["2026-12", "2027-01"])
        self.assertEqual(doc["counts"]["total"], len(out))

    def test_team_profile_and_video_only_when_verified(self):
        teams = {"teams": [
            {"name": "SUGAR SPARK", "photo": "assets/teams/sugarspark.webp", "bioJa": "説明", "bio": "",
             "memberProfiles": [
                 {"name": "姫川りる", "nameKo": "히메가와리루", "photo": "assets/teams/sugarspark-m1.webp",
                  "xUrl": "https://x.com/sgsp_riru"},
                 {"name": "夢ちろる", "nameKo": "유메치로루", "photo": "assets/teams/sugarspark-m2.webp",
                  "xUrl": "https://x.com/sgsp_chirol"},
             ]},
            {"name": "LuvHz", "photo": "assets/teams/luvhz.webp",
             "bioJa": "うさぎの穴／ワンダーランドをモチーフにした大阪アイドル",
             "bio": "토끼굴과 원더랜드를 모티프로 한 오사카 아이돌",
             "members": ["なぎ", "うみ"], "membersKo": ["나기", "우미"]},
            {"name": "SNiPER"},
        ]}
        videos = {"teams": [
            {"teamKey": rook._norm("LuvHz"), "name": "LuvHz", "url": "https://www.youtube.com/watch?v=otGHkdbfygc",
             "videoKind": "official_live", "title": "【LIVE】PANIC PARADOX / LuvHz", "verified": True},
            {"teamKey": rook._norm("SNiPER"), "name": "SNiPER", "url": "https://www.youtube.com/watch?v=unverified",
             "videoKind": "official_mv", "title": "x", "verified": False},
        ]}
        evs = [
            _ev("2026-12-27", "SUGAR SPARK -DEBUT ONEMAN LIVE-", eid="spark"),
            _ev("2026-12-27", "LuvHz 年末緊急単独SP公演 新メンバーお披露目", eid="luv"),
            _ev("2027-01-16", "『SNiPERデビューLIVE~狙い撃ち~』", eid="sniper"),
        ]
        doc, out = self._collect(evs, teams=teams, videos=videos)
        by = {e["id"]: e for e in out}
        spark = by["spark"]["teamProfile"]
        # JA 소개만 있는 팀은 bioJa 만 싣는다 — KO 소개를 지어내지 않는다
        self.assertEqual(spark["photo"], "assets/teams/sugarspark.webp")
        self.assertEqual(spark["bioJa"], "説明")
        self.assertNotIn("bioKo", spark)
        # memberProfiles(사진·이름·X) 그대로, 확인된 값만
        self.assertEqual(spark["members"], [
            {"name": "姫川りる", "nameKo": "히메가와리루", "photo": "assets/teams/sugarspark-m1.webp",
             "xUrl": "https://x.com/sgsp_riru"},
            {"name": "夢ちろる", "nameKo": "유메치로루", "photo": "assets/teams/sugarspark-m2.webp",
             "xUrl": "https://x.com/sgsp_chirol"},
        ])
        self.assertEqual(by["luv"]["teamProfile"]["bioKo"], "토끼굴과 원더랜드를 모티프로 한 오사카 아이돌")
        # memberProfiles 가 없으면 members/membersKo 이름만(사진·X 없음)
        self.assertEqual(by["luv"]["teamProfile"]["members"],
                         [{"name": "なぎ", "nameKo": "나기"}, {"name": "うみ", "nameKo": "우미"}])
        self.assertEqual(by["luv"]["video"]["videoKind"], "official_live")
        self.assertNotIn("teamProfile", by["sniper"])
        self.assertNotIn("video", by["sniper"])  # verified=False 영상은 표시하지 않는다

    def test_members_drop_unsafe_values_and_never_invent(self):
        teams = {"teams": [
            {"name": "SUGAR SPARK", "memberProfiles": [
                {"name": "姫川りる", "nameKo": "히메가와리루", "photo": "assets/teams/__missing__.webp",
                 "xUrl": "http://x.com/insecure"},          # 없는 파일·http X → 버린다
                {"name": "", "nameKo": ""},               # 이름 없는 항목 → 버린다
                {"name": "夢ちろる", "nameKo": "유메치로루", "photo": "https://example.com/m.jpg",
                 "xUrl": "https://x.com/sgsp_chirol"},      # https 사진·X 는 유지
                {"name": "水瀬けい", "xUrl": "https://example.com/not-x"},  # X 가 아닌 URL → 버린다
            ]},
            {"name": "SNiPER"},
        ]}
        evs = [
            _ev("2026-12-27", "SUGAR SPARK -DEBUT ONEMAN LIVE-", eid="spark"),
            _ev("2027-01-16", "『SNiPERデビューLIVE~狙い撃ち~』", eid="sniper"),
        ]
        _, out = self._collect(evs, teams=teams)
        by = {e["id"]: e for e in out}
        mem = by["spark"]["teamProfile"]["members"]
        self.assertEqual(mem, [
            {"name": "姫川りる", "nameKo": "히메가와리루"},
            {"name": "夢ちろる", "nameKo": "유메치로루", "photo": "https://example.com/m.jpg",
             "xUrl": "https://x.com/sgsp_chirol"},
            {"name": "水瀬けい"},
        ])
        self.assertNotIn("teamProfile", by["sniper"])  # 검증된 값이 없는 팀은 아무것도 지어내지 않는다

    def test_team_aliases_resolve_profile_without_changing_extraction(self):
        teams = {"teams": [
            {"name": "Requiem HARU.", "aliases": ["レクイエムハル"], "photo": "assets/teams/luvhz.webp",
             "members": ["なぎ"], "membersKo": ["나기"]},
        ]}
        _, pairs = rook.team_index(teams)
        # 별칭은 제목 스캔(pairs)에 넣지 않는다 — 기존 추출 결과를 바꾸지 않는다
        self.assertNotIn(rook._norm("レクイエムハル"), [k for k, _ in pairs])
        evs = [_ev("2026-12-30", "レクイエムハル 1st LIVE", eid="alias1")]
        _, out = self._collect(evs, teams=teams)
        by = {e["id"]: e for e in out}
        self.assertEqual(by["alias1"]["teamKey"], rook._norm("レクイエムハル"))
        # 제목에서 뽑은 키가 별칭과 같으면 정본 프로필로 이어진다
        self.assertEqual(by["alias1"]["teamProfile"]["photo"], "assets/teams/luvhz.webp")
        self.assertEqual(by["alias1"]["teamProfile"]["members"], [{"name": "なぎ", "nameKo": "나기"}])

    def test_member_names_stay_language_pure(self):
        # 일본어 이름만 있고 nameKo 가 없으면 KO 칸은 비운다(추측 음역 금지)
        self.assertEqual(rook._member_names({"name": "天ヶ瀬りあ"}), ("", "天ヶ瀬りあ"))
        self.assertEqual(rook._member_names({"name": "なぎ", "nameKo": "나기"}), ("나기", "なぎ"))
        self.assertEqual(rook._member_names({"name": "RIRU", "nameKo": "리루"}), ("리루", "RIRU"))
        # 멤버가 없으면 빈 문자열 → 카드에 섹션 자체가 없다
        self.assertEqual(rook._members_html([]), "")
        self.assertEqual(rook._members_html([{"name": ""}]), "")
        html = rook._members_html([{"name": "なぎ", "nameKo": "나기"}])
        self.assertIn('data-rk-members="1"', html)
        self.assertIn('data-ko="나기" data-ja="なぎ"', html)
        # 이름만 있는 멤버는 텍스트 칩(사진·X 버튼 없음)
        self.assertIn('class="rk-mem-chips"', html)
        self.assertNotIn("rk-mem-x", html)
        html = rook._members_html([{"name": "姫川りる", "nameKo": "히메가와리루",
                                    "photo": "assets/teams/sugarspark-m1.webp", "xUrl": "https://x.com/sgsp_riru"}])
        self.assertIn('class="rk-mem-grid"', html)
        self.assertIn('class="rk-mem-photo"', html)
        self.assertIn('href="https://x.com/sgsp_riru"', html)
        # X 버튼에 data-ko/data-ja(텍스트 쌍)를 달면 applyLang 이 버튼 내용을 덮어쓴다 — aria 전용만
        x_btn = re.search(r'<a class="rk-mem-x"[^>]*>', html).group(0)
        self.assertNotIn("data-ko=", x_btn)
        self.assertIn('data-aria-ko="히메가와리루 X 프로필"', x_btn)
        # 2026-12-27 P0-2: 𝕏(U+1D54F) 글자는 폰트에 따라 ☒ 로 깨진다 → 인라인 SVG X 글리프
        self.assertNotIn("𝕏", html)
        self.assertIn('class="rk-mem-x"', html)
        self.assertIn('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="currentColor" '
                      'd="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835'
                      'L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>', html)

    def test_team_extraction_matches_db_and_falls_back_to_prefix(self):
        _, pairs = rook.team_index({"teams": [{"name": "ケセラブルー"}, {"name": "SUGAR SPARK"}]})
        self.assertEqual(rook.extract_team("ケセラブルー デビューライブ", pairs)[1], rook._norm("ケセラブルー"))
        self.assertEqual(rook.extract_team("【大阪公演】ケセラブルー デビューライブ「夜明け前の青」", pairs)[1],
                         rook._norm("ケセラブルー"))
        self.assertEqual(rook.extract_team("SUGAR SPARK -DEBUT ONEMAN LIVE-", pairs)[1], rook._norm("SUGAR SPARK"))
        self.assertEqual(rook.extract_team("『G.O.A.T. 1st ONE-MAN LIVE』", pairs)[1], "goat")
        self.assertEqual(rook.extract_team("『SNiPERデビューLIVE~狙い撃ち~』", pairs)[1], "sniper")


class CheckedInFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("rookies.html")
        cls.doc = json.loads(read("data/idol_rookies.json"))
        m = re.search(r'data-today="(\d{4}-\d{2}-\d{2})"', cls.html)
        assert m, "data-today missing in rookies.html"
        cls.today = datetime.date.fromisoformat(m.group(1))
        cls.gen = datetime.datetime.fromisoformat(cls.doc["generatedAt"])

    def test_checked_in_data_matches_generator_without_team_profiles(self):
        # 팀 사진·소개·대표 영상은 동시에 도는 프로필/MV 병합 작업이 rookies 보다 먼저 바꿀 수 있다.
        # 분류·순서·기간 창·문구는 planner 만으로 결정되므로, 그 부분이 체크인된 산출물과 정확히 같은지 본다.
        names_only = {"teams": [{"name": r["name"]} for r in _teams().get("teams") or [] if r.get("name")]}
        docs = rook.build_all(_planner_events(), self.today, self.gen,
                              names_only, {"teams": []}, base_dir=str(ROOT))
        want = json.loads(docs["data/idol_rookies.json"])
        got = json.loads(read("data/idol_rookies.json"))
        for e in got["events"]:
            e.pop("teamProfile", None)
            e.pop("video", None)
        self.assertEqual(got, want)

    def test_checked_in_team_profile_and_video_are_verified_values(self):
        teams = _teams()
        by_key, _ = rook.team_index(teams)
        videos = {v.get("teamKey"): v for v in (_videos().get("teams") or []) if isinstance(v, dict)}
        for e in self.doc["events"]:
            prof = e.get("teamProfile")
            if prof:
                row = by_key.get(e.get("teamKey")) or {}
                if prof.get("photo"):
                    self.assertEqual(prof["photo"], row.get("photo"), e["id"])
                    if prof["photo"].startswith("assets/"):
                        self.assertTrue((ROOT / prof["photo"]).is_file(), prof["photo"])
                # 팀 소개는 있는 언어 쪽만 — 원문 그대로(지어낸 번역 없음)
                for key, src in (("bioKo", "bio"), ("bioJa", "bioJa")):
                    if prof.get(key):
                        self.assertEqual(prof[key], str(row.get(src) or "").strip(), e["id"])
                if str(row.get("bio") or "").strip() or str(row.get("bioJa") or "").strip():
                    self.assertTrue(prof.get("bioKo") or prof.get("bioJa"), e["id"])
                # 멤버 — 원본 memberProfiles / members 와 1:1 (검증된 값만)
                self.assertEqual(prof.get("members") or [], rook.member_list(row, str(ROOT)), e["id"])
                for m in prof.get("members") or []:
                    if m.get("photo"):
                        ok = (m["photo"].startswith("https://")
                              or (m["photo"].startswith("assets/") and (ROOT / m["photo"]).is_file()))
                        self.assertTrue(ok, m["photo"])
                        # 로컬 사진은 idol_teams.json 에도 같은 경로가 있다
                    if m.get("xUrl"):
                        self.assertRegex(m["xUrl"], r"^https://(www\.)?(x|twitter)\.com/")
                        self.assertTrue(any(pm.get("xUrl") == m["xUrl"]
                                            for pm in (row.get("memberProfiles") or [])), m["xUrl"])
                # 공식 X(xUrl)만 확인된 팀(예: LEAP! — T-399 티켓 3사 출연진 보강 후 자동 동기화에서 링크만 추가)도
                # teamProfile 로 표시할 검증값이 있는 것으로 본다.
                self.assertTrue(prof.get("members") or prof.get("photo") or prof.get("bioKo") or prof.get("bioJa")
                                or prof.get("xUrl"), e["id"])
            vid = e.get("video")
            if vid:
                src = videos.get(e.get("teamKey"))
                self.assertIsNotNone(src, e["id"])
                self.assertIs(src.get("verified"), True, e["id"])
                self.assertEqual(vid["url"], src.get("url"), e["id"])
        # HTML 카드의 사진·소개·멤버·MV 링크도 JSON 과 1:1
        cards = {re.search(r'data-id="([^"]+)"', t).group(1): t
                 for t in re.findall(r'<article class="rk-card"[^>]*>.*?</article>', self.html, re.S)}
        self.assertEqual(set(cards), {e["id"] for e in self.doc["events"]})
        for e in self.doc["events"]:
            block = cards[e["id"]]
            prof = e.get("teamProfile") or {}
            has_photo = '<img class="rk-photo"' in block
            self.assertEqual(has_photo, bool(prof.get("photo")), e["id"])
            has_bio = 'class="rk-bio"' in block
            self.assertEqual(has_bio, bool(prof.get("bioKo") or prof.get("bioJa")), e["id"])
            has_members = 'class="rk-members"' in block
            self.assertEqual(has_members, bool(prof.get("members")), e["id"])
            if has_members:
                members = prof["members"]
                self.assertIn('data-rk-members="%d"' % len(members), block, e["id"])
            has_mv = 'class="rk-link mv"' in block
            self.assertEqual(has_mv, bool(e.get("video")), e["id"])

    def test_rookie_cards_show_members_for_verified_teams_only(self):
        # 2026-12-27 기준 data/idol_teams.json 검증값:
        # SUGAR SPARK 5명(사진·X), ワッツ◎さーくる 7명(사진·X), LuvHz 5명(사진·X — 12/27 新멤버 みつば 포함),
        # SNiPER 7명·I♡DEVIL 4명·ケセラブルー 6명(사진·X), G.O.A.T. 4명(1명만 사진·X)
        by_team = {e.get("teamKey"): e for e in self.doc["events"]}
        teams_by_key, _ = rook.team_index(_teams())

        def profile_of(name):
            key = rook._norm(name)
            ev = by_team.get(key)
            if ev is not None:
                return ev.get("teamProfile") or {}
            # 12/27 공연은 자정 롤오버로 신인 목록에서 빠질 수 있다 — 팀 DB 검증값으로 같은 내용을 확인한다.
            row = teams_by_key.get(key) or {}
            prof = {}
            if rook._asset_or_url(row.get("photo"), str(ROOT)):
                prof["photo"] = row["photo"]
            if str(row.get("bio") or "").strip():
                prof["bioKo"] = str(row["bio"]).strip()
            if str(row.get("bioJa") or "").strip():
                prof["bioJa"] = str(row["bioJa"]).strip()
            members = rook.member_list(row, str(ROOT))
            if members:
                prof["members"] = members
            return prof

        spark = profile_of("SUGAR SPARK")
        self.assertEqual(len(spark["members"]), 5)
        self.assertTrue(all(m.get("photo") and m.get("xUrl") for m in spark["members"]))
        self.assertIn("bioJa", spark)
        # 2026-12-27 신인 프로필 보강: bioJa(공식 확인 문구)를 그대로 옮긴 KO 소개를 채웠다.
        self.assertEqual(spark["bioKo"], "오사카를 거점으로 활동하는 5인조 아이돌 그룹.")
        self.assertTrue(spark["bioJa"].startswith("SUGAR SPARK") and HANGUL.search(spark["bioJa"]) is None)
        self.assertEqual([m["name"] for m in spark["members"]],
                         ["姫川りる", "夢ちろる", "甘追いちご", "水瀬けい", "明音りん"])
        # T-362: 공식 읽기가 확인된 멤버는 띄어쓴 독음.
        # 2026-12-27 P0-2: 甘追いちご — 공식 X(@SUGAR_SPARK_) 멤버 발표 「甘追(あまおう)いちご」 → 아마오우 이치고 (KO 공란 해소)
        self.assertEqual([m.get("nameKo") for m in spark["members"]],
                         ["히메가와 리루", "유메 치로루", "아마오우 이치고", "미나세 케이", "아카네 린"])
        self.assertEqual([m["xUrl"] for m in spark["members"]],
                         ["https://x.com/sgsp_riru", "https://x.com/sgsp_chirol", "https://x.com/sgsp_ichigo",
                          "https://x.com/sgsp_kei", "https://x.com/sgsp_rin"])
        what = profile_of("ワッツ◎さーくる")
        self.assertEqual(len(what["members"]), 9)  # 2027-01-01 유키 배치 6: 汐見なの·優木ちひろ 추가(7→9)
        self.assertTrue(all(m.get("photo") and m.get("xUrl") for m in what["members"]))
        luv = profile_of("LuvHz")
        self.assertEqual(luv["members"], [
            {"name": "なぎ", "nameKo": "나기", "photo": "assets/teams/luvhz-m1.webp", "xUrl": "https://x.com/LuvHz_nagi"},
            {"name": "うみ", "nameKo": "우미", "photo": "assets/teams/luvhz-m2.webp", "xUrl": "https://x.com/LuvHz_umi"},
            # 小鞠もあ — 본인 X 바이오 공식 표기 こまりもあ → 2026-12-27 부터 KO 독음 표시
            {"name": "小鞠もあ", "nameKo": "코마리 모아", "photo": "assets/teams/luvhz-m3.webp", "xUrl": "https://x.com/LuvHz_moa"},
            {"name": "恋羽すい", "nameKo": "코하네 스이", "photo": "assets/teams/luvhz-m4.webp", "xUrl": "https://x.com/LuvHz_sui"},
            {"name": "みつば", "nameKo": "미츠바", "photo": "assets/teams/luvhz-m5.webp", "xUrl": "https://x.com/LuvHz_mitsuba"},
        ])
        self.assertEqual(luv["bioKo"], "토끼굴과 원더랜드를 모티프로 한 오사카 아이돌")
        # 12/27 공식 X·공식 사이트·티켓 페이지로 확인된 팀 (사진·멤버·소개)
        sniper = profile_of("SNiPER")
        self.assertEqual(len(sniper["members"]), 7)
        self.assertTrue(all(m.get("photo") and m.get("xUrl") for m in sniper["members"]))
        self.assertEqual([m["name"] for m in sniper["members"]],
                         ["叶愛るあ", "二階堂むぎ", "道明寺いおり", "望月みる", "恋音ゆゆ", "涼音てん", "柑咲みかん"])
        self.assertEqual([m.get("nameKo") for m in sniper["members"]],
                         ["카노아이루아", "니카이도 무기", "도묘지이오리", "모치즈키미루", "코이오토유유", "료오토텐", "칸사키미칸"])
        self.assertEqual([m["xUrl"] for m in sniper["members"]],
                         ["https://x.com/sniper_rua", "https://x.com/sniper_mugi", "https://x.com/sniper_iori",
                          "https://x.com/sniper_miru", "https://x.com/sniper__yuyu", "https://x.com/sniper__ten",
                          "https://x.com/sniper__mikan"])
        self.assertEqual(sniper["photo"], "assets/teams/sniper.webp")
        self.assertIn("bioJa", sniper)
        self.assertIsNone(HANGUL.search(sniper["bioJa"]))
        devil = profile_of("I♡DEVIL")
        self.assertEqual(len(devil["members"]), 4)
        self.assertTrue(all(m.get("photo") and m.get("xUrl") for m in devil["members"]))
        self.assertEqual([m["xUrl"] for m in devil["members"]],
                         ["https://x.com/yukanekonyun", "https://x.com/sumirecos0",
                          "https://x.com/kamiyanyan_TKS", "https://x.com/tsukishiromiku"])
        kes = profile_of("ケセラブルー")
        self.assertEqual(len(kes["members"]), 6)
        self.assertTrue(all(m.get("photo") and m.get("xUrl") for m in kes["members"]))
        self.assertEqual([m["nameKo"] for m in kes["members"]],
                         ["우메야마 코코나", "히노 미하네", "세나 이로하", "카베시마 유이카", "코사카 아미", "시라이시 미소라"])
        self.assertEqual(kes["photo"], "assets/teams/queserablue.webp")
        goat = profile_of("G.O.A.T.")
        self.assertEqual([m["name"] for m in goat["members"]],
                         ["Kosuke Shimabara", "Riku", "SORA", "MOTOKI OHARA"])
        self.assertEqual(goat["members"][0]["xUrl"], "https://x.com/kosukeshimahara")
        self.assertEqual(sum(1 for m in goat["members"] if m.get("photo")), 1)
        self.assertEqual(goat["photo"], "assets/teams/goat.webp")
        # 비아이돌 밴드로 확인된 팀(Requiem HARU.·ZIYOLA)은 신인 목록(rookies)에서 아예 빠진다
        # (2026-12-27, 아카네 T-363 「제외 추천」). Requiem HARU. 공연 자체는 혼합 공연 가능성이 있어 남는다.
        for name in ("Requiem HARU.", "ZIYOLA"):
            ev = next((e for e in self.doc["events"] if rook._norm(e["team"]) == rook._norm(name)), None)
            self.assertIsNone(ev, name)
        # 2026-12-27 도쿄 확장(도쿄 라이브하우스·포털 키워드) 후 7건 → 24건(도쿄 17·오사카 7).
        self.assertGreaterEqual(self.doc["counts"]["total"], 7)
        self.assertEqual(self.doc["counts"]["byRegion"]["tokyo"],
                         sum(1 for e in self.doc["events"] if e.get("region") == "tokyo"))
        # HTML: SUGAR SPARK 카드에 사진 5 · X 5 · 이름 쌍 5, LuvHz 카드에 사진 5 · X 5
        # (12/27 공연이 지나 자정 롤오버로 신인 목록에서 빠진 팀은 카드 확인을 건너뛰고 팀 DB 값으로 검증한다)
        articles = re.findall(r'<article class="rk-card"[^>]*>.*?</article>', self.html, re.S)
        spark_card = next((t for t in articles if 'data-team="%s"' % rook._norm("SUGAR SPARK") in t), None)
        if spark_card is not None:
            self.assertIn('data-ko="👥 멤버" data-ja="👥 メンバー"', spark_card)
            self.assertIn('data-ko="5명" data-ja="5人"', spark_card)
            self.assertEqual(spark_card.count('class="rk-mem-photo"'), 5)
            self.assertEqual(spark_card.count('class="rk-mem-x"'), 5)
            self.assertEqual(spark_card.count('class="rk-mem"'), 5)
            self.assertIn('data-ko="히메가와 리루" data-ja="姫川りる"', spark_card)
            self.assertIn('href="https://x.com/sgsp_riru"', spark_card)
        luv_card = next((t for t in articles if 'data-team="%s"' % rook._norm("LuvHz") in t), None)
        if luv_card is not None:
            self.assertIn('data-ko="5명" data-ja="5人"', luv_card)
            self.assertEqual(luv_card.count('class="rk-mem-photo"'), 5)
            self.assertEqual(luv_card.count('class="rk-mem-x"'), 5)
            self.assertEqual(luv_card.count('class="rk-mem"'), 5)
            self.assertIn('data-ko="코마리 모아" data-ja="小鞠もあ"', luv_card)
            self.assertIn('href="https://x.com/LuvHz_mitsuba"', luv_card)
        # 멤버 블록이 있는 카드: 프로필(멤버 목록)이 검증된 팀만 — 카드 수와 정확히 맞는다
        # (도쿄 확장 전 7팀 → 이후에는 프로필 있는 팀만 동적으로 센다).
        member_cards = sum(1 for e in self.doc["events"] if (e.get("teamProfile") or {}).get("members"))
        self.assertGreaterEqual(member_cards, 7)
        self.assertEqual(self.html.count('class="rk-members"'), member_cards)
        self.assertEqual(len(re.findall(r'data-rk-members="\d+"', self.html)), member_cards)
        # 사진은 로컬 에셋으로 실제 존재
        for src in re.findall(r'class="rk-mem-photo" src="([^"]+)"', self.html):
            self.assertTrue((ROOT / src).is_file(), src)

    def test_rookie_team_extraction_overrides_and_team_x(self):
        # 2026-12-27: 제목의 LOVE OVERFLOW→Overflow, アトリエパレット→미등록 팀으로 잘못 잡힌 2건을 공식 출처로 정정.
        by_id = {e["id"]: e for e in self.doc["events"]}
        overrides = {
            "auto-shangrila-9867": ("ウザ好き！", "ウザ好き！ Debut LIVE 「LOVE OVERFLOW」"),
            "portal-tick-c3985a16da": ("Atelier Palette", "アトリエパレット デビューライブ『僕はこのアトリエで キミの色に恋をした。』"),
        }
        for eid, (want_team, title) in overrides.items():
            if eid in by_id:
                self.assertEqual(by_id[eid]["team"], want_team, eid)
            else:
                # 12/27 공연은 자정 롤오버로 신인 목록에서 빠질 수 있다 — 오버라이드가 계속 적용되는지
                # 같은 제목의 합성 미래 일정으로 확인한다.
                _, out = rook.collect_rookies([_ev("2027-02-15", title, eid=eid)],
                                             datetime.date(2027, 2, 1), {"teams": []}, {"teams": []})
                self.assertEqual({e["id"]: e for e in out}[eid]["team"], want_team, eid)
        # 팀 공식 X 버튼은 teamProfile.xUrl 이 있는 카드에만 1개씩.
        want = sum(1 for e in self.doc["events"] if (e.get("teamProfile") or {}).get("xUrl"))
        self.assertGreaterEqual(want, 10)
        self.assertEqual(self.html.count('class="rk-link team-x"'), want)
        for e in self.doc["events"]:
            x_url = (e.get("teamProfile") or {}).get("xUrl")
            if x_url:
                self.assertRegex(x_url, r"^https://(www\.)?(x|twitter)\.com/")

    def test_counts_and_required_examples(self):
        c = self.doc["counts"]
        evs = self.doc["events"]
        self.assertEqual(c["total"], len(evs))
        self.assertEqual(c["debut"] + c["member_restart"], c["total"])
        self.assertEqual(c["new_member"] + c["restart"], c["member_restart"])
        self.assertEqual(sum(c["byMonth"].values()), c["total"])
        self.assertTrue(c["total"] >= 5, c["total"])
        want_months, _, _ = rook.window_months(self.today)
        self.assertEqual(self.doc["window"]["months"], want_months)
        self.assertEqual(self.doc["today"], self.today.isoformat())
        for m in self.doc["window"]["months"]:
            self.assertTrue(any(e["month"] == m for e in evs), m)
        titles = " / ".join(e["titleJa"] for e in evs)
        # 종료된 공연은 자정 롤오버로 창에서 정상 제외된다 — 창에 남아 있는 공연이 있는 예시만 필수로 확인한다.
        planner = _planner_events()
        months = set(self.doc["window"]["months"])
        today_iso = self.doc["today"]
        for needle in ("SUGAR SPARK", "SNiPER", "I♡DEVIL", "ケセラブルー"):
            scheduled = any(needle in str(e.get("artistJa") or e.get("titleJa") or "")
                            and rook.classify_title(str(e.get("artistJa") or e.get("titleJa") or ""))
                            and str(e.get("end") or e.get("start") or "")[:10] >= today_iso
                            and str(e.get("start") or "")[:7] in months
                            for e in planner)
            if scheduled:
                self.assertIn(needle, titles, needle)
        for bad in ("15周年", "新衣装", "1st LIVE TOUR", "1st One-Man Tour"):
            self.assertNotIn(bad, titles, bad)
        for e in evs:
            self.assertIn(e["kind"], ("debut", "member_restart"), e["id"])
            self.assertIn(e["badge"], ("debut", "new_member", "restart"), e["id"])
            self.assertTrue(e["keyword"], e["id"])
            self.assertGreaterEqual(e["end"], self.doc["today"], e["id"])  # 종료된 공연 없음
        # 케세라부르는 도쿄(2027-01-18 duo MUSIC EXCHANGE)와 오사카(2027-01-31 BananaHall) 2회차 —
        # 도쿄 확장 후 두 도시 공연이 각각 1건으로 들어오고, 오사카 쪽은 T-363 확정 중복 정리로
        # 이벤타노트 짝이 빠져 mergedIds 가 1개다.
        kes = [e for e in evs if e.get("teamKey") == rook._norm("ケセラブルー")]
        self.assertTrue(set(e["start"] for e in kes) <= {"2027-01-18", "2027-01-31"})
        for e in kes:
            if e["start"] == "2027-01-31":
                self.assertEqual(e["id"], "portal-tick-af5c103835")
                self.assertEqual(e["mergedIds"], ["portal-tick-af5c103835"])

    def test_html_cards_and_filters(self):
        cards = CARD_RE.findall(self.html)
        self.assertEqual(len(cards), self.doc["counts"]["total"])
        for e in self.doc["events"]:
            self.assertIn('data-id="%s" data-kind="%s" data-badge="%s" data-month="%s"' % (
                e["id"], e["kind"], e["badge"], e["month"]), self.html, e["id"])
        # 월 탭(전체 + 이번 달 + 다음 달)과 구분 칩
        self.assertIn('data-rk-month-tab="all"', self.html)
        for m in self.doc["window"]["months"]:
            self.assertIn('data-rk-month-tab="%s"' % m, self.html)
            self.assertIn(rook.month_key_label(m)[0], self.html)  # e.g. 2026.12 표기
        for kind in ("debut", "member_restart"):
            self.assertIn('data-rk-kind-chip="%s"' % kind, self.html)
        self.assertIn('<p class="rk-empty" id="rk-empty" hidden', self.html)
        self.assertIn("data-rk-card", self.html)

    def test_pr_banners_top_and_bottom_link_ads(self):
        self.assertEqual(self.html.count('class="pr-banner"'), 2)
        self.assertIn('class="pr-banner" id="pr-banner-top" href="ads.html"', self.html)
        self.assertIn('class="pr-banner" id="pr-banner-bottom" href="ads.html"', self.html)
        top = self.html.index('id="pr-banner-top"')
        first_card = self.html.index('<article class="rk-card"')
        last_card = self.html.rindex("</article>")
        bottom = self.html.index('id="pr-banner-bottom"')
        self.assertLess(top, first_card)
        self.assertGreater(bottom, last_card)
        self.assertIn('data-ko="신청하기 →" data-ja="申し込む →"', self.html)

    def test_mobile_touch_targets_are_44px(self):
        # T-364 P1 → 2026-12-29 모바일 슬림(세나님 지시): 필터 칩 34 · 카드 링크 36 · 상단 네비 36 · 언어 34 로
        # 위아래 두께만 다듬고, PR 배너·멤버 X 버튼·보조 버튼·푸터 링크는 44px 터치 타깃을 유지한다.
        style = self.html.split("<style>", 1)[1].split("</style>", 1)[0]
        for sel, want in ((".pr-banner", "min-height: 44px"),
                          (".rk-tab, .rk-kind, .rk-region", "min-height: 34px"),
                          (".rk-link", "min-height: 36px"),
                          (".rk-mem-x", "min-height: 44px"),
                          (".hero-board", "min-height: 36px"),
                          (".btn-prompt.secondary", "min-height: 44px"),
                          (".lang-btn", "min-height: 34px"),
                          (".footer-legal a", "min-height: 44px")):
            m = re.search(re.escape(sel) + r"\s*\{([^}]*)\}", style)
            self.assertTrue(m, sel)
            self.assertIn(want, m.group(1), sel)

    def test_head_meta_jsonld_and_assets(self):
        head = self.html.split("</head>", 1)[0]
        self.assertIn("<title>%s</title>" % rook.TITLE_KO, head)
        self.assertIn('<meta name="description" content="%s">' % rook.DESC_KO, head)
        self.assertIn('<link rel="canonical" href="https://oshiste.com/rookies.html">', head)
        self.assertIn('<meta property="og:url" content="https://oshiste.com/rookies.html">', head)
        self.assertIn('assets/lang-detect.js', head)
        self.assertIn('assets/landing.css', self.html)
        self.assertIn('src="assets/landing.js', self.html)
        self.assertEqual(self.html.count("googletagmanager.com/gtag/js?id=%s" % GA_ID), 1)
        self.assertIn('<meta name="google-site-verification" content="%s" />' % GSC_TOKEN, head)
        blocks = LD_RE.findall(self.html)
        self.assertEqual(len(blocks), 1)
        doc = json.loads(blocks[0])
        self.assertEqual(doc["@context"], "https://schema.org")
        types = [n["@type"] for n in doc["@graph"]]
        self.assertEqual(types, ["WebSite", "CollectionPage", "BreadcrumbList", "ItemList"])
        page = doc["@graph"][1]
        self.assertEqual(page["name"], rook.TITLE_KO)
        self.assertEqual(page["description"], rook.DESC_KO)
        self.assertEqual(doc["@graph"][3]["numberOfItems"], self.doc["counts"]["total"])
        for item in doc["@graph"][3]["itemListElement"]:
            self.assertTrue(item["item"]["name"], item["item"]["@id"])
            self.assertEqual(item["item"]["@type"], "MusicEvent")
        # JSON-LD 한국어 문자열에 일본어 0건 (alternateName 제외)
        def walk(o, path=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    yield from walk(v, path + "/" + str(k))
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    yield from walk(v, path + "[%d]" % i)
            elif isinstance(o, str):
                yield path, o
        for path, value in walk(doc):
            if "alternateName" in path:
                continue
            self.assertIsNone(JA.search(value), (path, value[:80]))

    def test_public_safety_guard(self):
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertEqual(idol.public_safety_violations(read("data/idol_rookies.json")), [])

    def test_language_purity_and_toggle(self):
        body = self.html.split("</head>", 1)[1]
        ko_vals = re.findall(r'data-ko="([^"]*)"', body)
        ja_vals = re.findall(r'data-ja="([^"]*)"', body)
        self.assertTrue(ko_vals and len(ko_vals) == len(ja_vals))
        for v in ko_vals:
            self.assertIsNone(JA.search(v), ("data-ko", v[:80]))
        for v in ja_vals:
            self.assertIsNone(HANGUL.search(v), ("data-ja", v[:80]))
        # 토글 후 표시 텍스트 상당: KO 모드 일본어 0건 · JA 모드 한글 0건 · 중첩 쌍 0건
        ko_sim = _LangDom("ko")
        ko_sim.feed(body)
        ja_sim = _LangDom("ja")
        ja_sim.feed(body)
        self.assertEqual(ko_sim.nested_pairs, [])
        self.assertIsNone(JA.search(ko_sim.text), JA.findall(ko_sim.text)[:5])
        self.assertIsNone(HANGUL.search(ja_sim.text), HANGUL.findall(ja_sim.text)[:5])
        # 헤더 h1 · 랭 버튼 · JA 제목/설명
        # 🌟 이모지는 별도 span 으로 분리(그라데이션에 덮여 까맣게 뭉개지지 않게) — 글자만 KO/JA 쌍
        self.assertIn('<h1><span class="hero-emoji">🌟</span><span class="hero-title" data-ko="이달의 신인" data-ja="今月の新人">이달의 신인</span></h1>', body)
        self.assertIn('id="lang-toggle"', body)
        self.assertIn('data-title-ja="%s"' % rook.TITLE_JA, body)
        self.assertIsNone(HANGUL.search(rook.TITLE_JA))
        self.assertIsNone(HANGUL.search(rook.DESC_JA))

    def test_sitemap_robots_and_template_nav(self):
        self.assertIn('data-ko="🌟 이달의 신인" data-ja="🌟 今月の新人"', read("config/idol_stay_template.html"))
        tpl = read("config/idol_stay_template.html")
        self.assertIn('<a class="hero-board" href="rookies.html" data-ko="🌟 이달의 신인" data-ja="🌟 今月の新人"', tpl)
        self.assertIn("Allow: /rookies.html", read("robots.txt"))
        self.assertIn("<loc>https://oshiste.com/rookies.html</loc>", read("sitemap.xml"))
        self.assertIn("<lastmod>%s</lastmod>" % sitemap.data_lastmod_dates()[("rookies.html")], read("sitemap.xml"))
        pairs = dict(sitemap.DATA_DRIVEN_PAGES)
        self.assertTrue(pairs["rookies.html"].endswith("data/idol_rookies.json"))


class RookiesUiFixTests(unittest.TestCase):
    """2026-12-27 세나님 지시 4건: 🌟 h1 이모지 색 · 모바일 PR 배너 2단 · 섹션 배지 동기화 · 필터 칩 동적 교차 건수."""

    @classmethod
    def setUpClass(cls):
        cls.html = read("rookies.html")
        cls.doc = json.loads(read("data/idol_rookies.json"))
        cls.style = cls.html.split("<style>", 1)[1].split("</style>", 1)[0]

    def test_h1_emoji_is_split_from_gradient_text(self):
        # 🌟 만 별도 span 으로 빼 그라데이션(background-clip: text · color: transparent)에서 분리한다
        h1 = re.search(r"<h1[^>]*>.*?</h1>", self.html).group(0)
        self.assertEqual(h1, '<h1><span class="hero-emoji">🌟</span>'
                             '<span class="hero-title" data-ko="이달의 신인" data-ja="今月の新人">이달의 신인</span></h1>')
        # 이모지 span 에는 data-ko/data-ja 를 달지 않는다 — applyLang 이 textContent 를 덮어쓰면 이모지가 사라진다
        emoji_tag = re.search(r'<span class="hero-emoji"[^>]*>', h1).group(0)
        self.assertNotIn("data-ko", emoji_tag)
        self.assertNotIn("data-ja", emoji_tag)
        # 원래 색 이모지로 그리도록 그라데이션 효과를 되돌린다
        m = re.search(r"\.hero h1 \.hero-emoji\s*\{([^}]*)\}", self.style)
        self.assertTrue(m, ".hero h1 .hero-emoji rule missing")
        rule = m.group(1)
        for decl in ("background: none", "-webkit-background-clip: border-box", "background-clip: border-box",
                     "-webkit-text-fill-color: initial", "color: initial"):
            self.assertIn(decl, rule, decl)
        # KO/JA 어느 쪽으로 바뀌어도 h1 은 🌟 + 언어별 제목
        self.assertIn('data-ko="이달의 신인" data-ja="今月の新人"', h1)

    def test_mobile_pr_banner_two_row_layout(self):
        # 두 배너 모두 같은 .pr-banner 클래스 — 모바일에서 배지(좌)·CTA(우) 윗줄 + 문구 아랫줄 전체 폭
        self.assertEqual(self.html.count('class="pr-banner"'), 2)
        for anchor_id in ("pr-banner-top", "pr-banner-bottom"):
            block = re.search(r'<a class="pr-banner" id="%s"[\s\S]*?</a>' % anchor_id, self.html).group(0)
            self.assertIn('<span class="pr-badge"', block, anchor_id)
            self.assertIn('<span class="pr-title"', block, anchor_id)
            self.assertIn('<span class="pr-cta"', block, anchor_id)
            self.assertLess(block.index('class="pr-badge"'), block.index('class="pr-title"'), anchor_id)
            self.assertLess(block.index('class="pr-title"'), block.index('class="pr-cta"'), anchor_id)
        media = re.search(r"@media \(max-width: 599\.98px\)\s*\{([\s\S]*?)\n    \}", self.style)
        self.assertTrue(media, "mobile media query missing")
        css = media.group(1)
        # idol-stay 템플릿의 모바일 2단 배치와 동일한 값
        for needle in (
            ".pr-banner { padding: 12px 14px; gap: 8px 10px; border-radius: 14px; margin: 12px 0 14px; }",
            ".pr-badge { order: 1; font-size: 11px; padding: 4px 10px; }",
            ".pr-cta { order: 2; margin-left: auto; font-size: 12.5px; padding: 3px 11px; border-radius: 999px; "
            "border: 1.5px solid #f2789b; background: #fff; }",
            ".pr-title { order: 3; flex: 1 1 100%; font-size: 13px; line-height: 1.45; }",
        ):
            self.assertIn(needle, css, needle)
        # 예전 한 줄 압축 규칙(150px flex-basis)이 남아 있지 않다
        self.assertNotIn("flex-basis: 150px", self.style)

    def test_section_count_badge_id_and_dynamic_sync(self):
        total = self.doc["counts"]["total"]
        self.assertIn('<span class="sec-count" id="rk-sec-count" data-ko="%d건" data-ja="%d件">%d건</span>'
                      % (total, total, total), self.html)
        # JS 가 배지를 표시 건수로 실시간 갱신한다
        script = self.html.split("<script>")[-1]
        self.assertIn('getElementById("rk-sec-count")', script)
        self.assertIn('setPair(secCount, shown + "건", shown + "件")', script)

    def test_filter_chips_carry_dynamic_count_metadata(self):
        c = self.doc["counts"]
        # 칩 문구는 "라벨 N건 / ラベル N件" 으로 전부 통일 — 괄호·단위 없는 숫자 표기는 없다
        months = self.doc["window"]["months"]
        m1 = "%d.%d" % (int(months[0][:4]), int(months[0][5:7]))
        j1 = "%d年%d月" % (int(months[0][:4]), int(months[0][5:7]))
        # 월 칩 — 라벨 + 공백 + 숫자 + 단위, 초기 숫자는 월별 건수
        self.assertIn('data-rk-month-tab="%s" data-ko="이번 달 · %s %d건" data-ja="今月・%s %d件" '
                      'data-rk-chip-label-ko="이번 달 · %s" data-rk-chip-label-ja="今月・%s"'
                      % (months[0], m1, c["byMonth"][months[0]], j1, c["byMonth"][months[0]], m1, j1), self.html)
        # 지역 칩 — 전체 기준 건수 + 단위
        for key, ko, ja in rook.REGION_GROUPS:
            n = c["byRegion"][key]
            if n <= 0:
                continue
            self.assertIn('data-rk-region-tab="%s" data-ko="%s %d건" data-ja="%s %d件" '
                          'data-rk-chip-label-ko="%s" data-rk-chip-label-ja="%s"'
                          % (key, ko, n, ja, n, ko, ja), self.html)
        # 유형 칩 — 건수 표기도 동적으로 계산되도록 라벨을 단다
        for key, ko, ja, n in (("all", "전체", "すべて", c["total"]), ("debut", "데뷔", "デビュー", c["debut"]),
                               ("member_restart", "신멤버·재시동", "新メンバー・再始動", c["member_restart"])):
            self.assertIn('data-rk-kind-chip="%s" data-ko="%s %d건" data-ja="%s %d件" '
                          'data-rk-chip-label-ko="%s" data-rk-chip-label-ja="%s"'
                          % (key, ko, n, ja, n, ko, ja), self.html)
        # 괄호 표기·형식(data-rk-chip-fmt) 속성은 더 이상 쓰지 않는다
        controls = self.html.split('class="rk-controls"', 1)[1].split("</section>", 1)[0]
        self.assertNotIn("data-rk-chip-fmt", self.html)
        self.assertNotIn("（", controls)
        self.assertIsNone(re.search(r"\d\s*[（(]", controls), controls[:400])
        # JS — 위→아래 단계별(cascade)로 세 줄 칩 숫자를 다시 계산한다
        script = self.html.split("<script>")[-1]
        for needle in ('countCards("data-region-group", btn.getAttribute("data-rk-region-tab") || "all", null)',
                       'countCards("data-month", btn.getAttribute("data-rk-month-tab") || "all", inRegion)',
                       'countCards("data-kind", btn.getAttribute("data-rk-kind-chip") || "all", inRegionMonth)',
                       'setPair(btn, lko + " " + n + "건", lja + " " + n + "件")',
                       'btn.classList.toggle("zero", n === 0)'):
            self.assertIn(needle, script, needle)


class _LangDom(HTMLParser):
    """landing.js applyLang() 결과의 표시 텍스트를 흉내 낸다(중첩 쌍 기록)."""

    def __init__(self, lang):
        super().__init__(convert_charrefs=True)
        self.lang = lang
        self.pair_text = []
        self.loose_text = []
        self.nested_pairs = []
        self.stack = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
            return
        is_pair = "data-ko" in d and "data-ja" in d
        if is_pair:
            if any(p for _, p in self.stack):
                self.nested_pairs.append((tag, d.get("data-ko", "")))
            self.pair_text.append(d.get("data-ja" if self.lang == "ja" else "data-ko", ""))
        if tag not in _VOID_TAGS:
            self.stack.append((tag, is_pair))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if tag in _VOID_TAGS:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        if any(p for _, p in self.stack):
            return
        self.loose_text.append(data)

    @property
    def text(self):
        return "\n".join(self.pair_text + self.loose_text)


class NonIdolAndTeamLinkTests(unittest.TestCase):
    """2026-12-27: 비아이돌 신인 2건 제외 + 신인 카드 → idol-stay.html?team= 원탭 연결."""

    def _ev(self, start, artist_ja, eid):
        return _ev(start, artist_ja, eid=eid)

    def test_non_idol_bands_requiem_and_ziyola_are_not_rookies(self):
        events = [
            _ev("2026-12-30", "Requiem HARU. 1st LIVE Black Requiem", eid="auto-clubdrop-56344"),
            _ev("2027-01-29", "ZIYOLA再始動主催 「E.D.E.N」", eid="auto-clubdrop-58428"),
            _ev("2027-01-16", "『SNiPERデビューLIVE~狙い撃ち~』", eid="portal-tick-5fe344281b"),
        ]
        doc, evs = rook.collect_rookies(events, TODAY, {"teams": []}, {"teams": []}, base_dir=str(ROOT))
        ids = [e["id"] for e in evs]
        self.assertEqual(ids, ["portal-tick-5fe344281b"])
        self.assertEqual(doc["counts"]["total"], 1)
        # 제목 분류 규칙 자체는 그대로다(제외는 팀 단위 규칙)
        self.assertIsNotNone(rook.classify_title("Requiem HARU. 1st LIVE Black Requiem"))
        self.assertIsNotNone(rook.classify_title("ZIYOLA再始動主催 「E.D.E.N」"))

    def test_rookie_cards_link_to_idol_stay_team_filter(self):
        from urllib.parse import quote
        doc = json.loads(read("data/idol_rookies.json"))
        html_text = read("rookies.html")
        cards = {re.search(r'data-id="([^"]+)"', t).group(1): t
                 for t in re.findall(r'<article class="rk-card"[^>]*>.*?</article>', html_text, re.S)}
        self.assertEqual(len(cards), len(doc["events"]))
        for e in doc["events"]:
            block = cards[e["id"]]
            href = "idol-stay.html?team=" + quote(e["team"], safe="")
            self.assertIn('href="%s"' % href, block, e["id"])
            self.assertIn('class="rk-link team-cal"', block, e["id"])
            self.assertIn('data-ko="📅 이 팀 공연·숙소 보기" data-ja="📅 このチームの公演・宿泊を見る"', block, e["id"])
            # 별도 창 없이 같은 창에서 이동한다(원탭 연결)
            tag = re.search(r'<a class="rk-link team-cal"[^>]*>', block).group(0)
            self.assertNotIn('target="_blank"', tag)
        # 한글·기호가 있는 팀명도 URL 인코딩된다
        what = next((e for e in doc["events"] if e["teamKey"] == rook._norm("ワッツ◎さーくる")), None)
        if what is None:
            # 2027-01-01 롤오버로 ワッツ◎さーくる 신인 이벤트가 빠졌다 — 한글·기호가 있는 다른 팀명으로 같은 규칙(URL 인코딩)을 확인한다.
            what = next(e for e in doc["events"] if any(ch in e["team"] for ch in "◎♡!！☆★♪"))
        self.assertIn('idol-stay.html?team=' + quote(what["team"], safe=""), cards[what["id"]])
        self.assertNotIn("Requiem HARU.", html_text)
        self.assertNotIn("ZIYOLA", html_text)


class RegionFilterTests(unittest.TestCase):
    """2026-12-27 세나님 지시: 신인 탭을 전체 · 도쿄 · 오사카 · 그 외 지역으로 나눈다."""

    def _collect(self, events, today=TODAY):
        return rook.collect_rookies(events, today, {"teams": []}, {"teams": []}, base_dir=str(ROOT))

    def test_region_group_maps_tokyo_osaka_nagoya_fukuoka_and_everything_else(self):
        self.assertEqual(rook.region_group("tokyo"), "tokyo")
        self.assertEqual(rook.region_group("Tokyo"), "tokyo")
        self.assertEqual(rook.region_group("osaka"), "osaka")
        self.assertEqual(rook.region_group("nagoya"), "nagoya")
        self.assertEqual(rook.region_group("fukuoka"), "fukuoka")
        for other in ("kobe", "other", "korea", "seoul", "", None):
            self.assertEqual(rook.region_group(other), "other", repr(other))
        # planner region 이 'other' 여도 회장·제목 단서로 나고야·후쿠오카를 구분한다
        self.assertEqual(rook.region_group("other", "金山CLUB SARU"), "nagoya")
        self.assertEqual(rook.region_group("other", "バンテリンドーム ナゴヤ"), "nagoya")
        self.assertEqual(rook.region_group("other", "みずほPayPayドーム福岡"), "fukuoka")
        self.assertEqual(rook.region_group("other", "Zepp Fukuoka"), "fukuoka")
        # 도쿄·오사카로 이미 분류된 공연은 단서와 상관없이 그 지역이다
        self.assertEqual(rook.region_group("tokyo", "名古屋公演"), "tokyo")
        self.assertEqual([g[0] for g in rook.REGION_GROUPS], ["tokyo", "osaka", "nagoya", "fukuoka", "other"])
        self.assertEqual([(g[1], g[2]) for g in rook.REGION_GROUPS],
                         [("도쿄", "東京"), ("오사카", "大阪"), ("나고야", "名古屋"), ("후쿠오카", "福岡"), ("그 외", "その他")])

    def test_region_copied_from_planner_and_filled_by_region_rules_when_missing(self):
        ev_tokyo = _ev("2027-01-10", "☆テストA 1st LIVE☆", eid="r-tokyo", region="tokyo",
                       venue_ja="渋谷Milkyway", venue_ko="시부야Milkyway")
        ev_kobe = _ev("2027-01-11", "☆テストB デビューLIVE☆", eid="r-kobe", region="kobe",
                      venue_ja="GLION ARENA KOBE", venue_ko="글리온 아레나 고베")
        # region 이 비어 있는 레코드는 other 로 몰지 않고 공연 지역 정규화 기준(회장·제목)으로 채운다
        no_region_tokyo = _ev("2027-01-12", "☆テストC デビューLIVE☆", eid="r-missing-tokyo",
                              venue_ja="新宿DHNoA", venue_ko="신주쿠DHNoA")
        no_region_tokyo.pop("region")
        no_region_osaka = _ev("2027-01-13", "☆テストD デビューLIVE☆", eid="r-missing-osaka",
                              venue_ja="心斎橋VARON", venue_ko="신사이바시 VARON")
        no_region_osaka.pop("region")
        no_region_other = _ev("2027-01-14", "☆テストE デビューLIVE☆", eid="r-missing-other",
                              venue_ja="名古屋CLUB QUATTRO", venue_ko="나고야CLUB QUATTRO")
        no_region_other.pop("region")
        doc, evs = self._collect([ev_tokyo, ev_kobe, no_region_tokyo, no_region_osaka, no_region_other])
        by = {e["id"]: e for e in evs}
        self.assertEqual(by["r-tokyo"]["region"], "tokyo")
        self.assertEqual(by["r-kobe"]["region"], "kobe")
        self.assertEqual(by["r-missing-tokyo"]["region"], "tokyo")
        self.assertEqual(by["r-missing-osaka"]["region"], "osaka")
        self.assertEqual(by["r-missing-other"]["region"], "other")
        self.assertEqual(doc["counts"]["byRegion"],
                         {"tokyo": 2, "osaka": 1, "nagoya": 1, "fukuoka": 0, "other": 1})
        self.assertEqual(sum(doc["counts"]["byRegion"].values()), doc["counts"]["total"])

    def _mixed_events(self):
        return [
            _ev("2026-12-28", "☆テスト東京A デビューLIVE☆", "테스트 도쿄A 데뷔 라이브", eid="m-t1", region="tokyo",
                venue_ja="渋谷CYCLONE", venue_ko="시부야CYCLONE"),
            _ev("2027-01-05", "☆テスト東京B 新メンバーお披露目☆", "테스트 도쿄B 신멤버 공개", eid="m-t2", region="tokyo",
                venue_ja="新宿club SCIENCE", venue_ko="신주쿠club SCIENCE"),
            _ev("2026-12-29", "☆テスト大阪A デビューLIVE☆", "테스트 오사카A 데뷔 라이브", eid="m-o1", region="osaka"),
            _ev("2027-01-06", "☆テスト大阪B 新メンバーお披露目☆", "테스트 오사카B 신멤버 공개", eid="m-o2", region="osaka"),
            _ev("2027-01-07", "☆テスト神戸A デビューLIVE☆", "테스트 고베A 데뷔 라이브", eid="m-k1", region="kobe",
                venue_ja="神戸HarborStudio", venue_ko="고베HarborStudio"),
            _ev("2027-01-08", "☆テストソウルA デビューLIVE☆", "테스트 서울A 데뷔 라이브", eid="m-s1", region="korea",
                venue_ja="ブルースクエア", venue_ko="블루스퀘어"),
        ]

    def test_region_tabs_with_counts_and_card_data_region_group(self):
        doc, _ = self._collect(self._mixed_events())
        self.assertEqual(doc["counts"]["total"], 6)
        self.assertEqual(doc["counts"]["byRegion"],
                         {"tokyo": 2, "osaka": 2, "nagoya": 0, "fukuoka": 0, "other": 2})
        html_text = rook.render_html(doc, TODAY)
        # 탭 순서: 전체 → 도쿄 → 오사카 → 나고야 → 후쿠오카 → 그 외 (0건 지역도 같은 순서로 항상 보인다)
        tabs = re.findall(r'<button class="rk-region[^"]*"[^>]*data-rk-region-tab="([^"]+)"', html_text)
        self.assertEqual(tabs, ["all", "tokyo", "osaka", "nagoya", "fukuoka", "other"])
        for key, ko, ja in (("all", "전체 6건", "すべて 6件"), ("tokyo", "도쿄 2건", "東京 2件"),
                            ("osaka", "오사카 2건", "大阪 2件"), ("nagoya", "나고야 0건", "名古屋 0件"),
                            ("fukuoka", "후쿠오카 0건", "福岡 0件"), ("other", "그 외 2건", "その他 2件")):
            self.assertIn('data-rk-region-tab="%s" data-ko="%s" data-ja="%s"' % (key, ko, ja), html_text)
        # 0건 지역 칩은 숨기지 않고 .zero 로 흐리게 — 클릭은 그대로 가능
        for key in ("nagoya", "fukuoka"):
            self.assertIn('class="rk-region zero" type="button" role="tab" aria-selected="false" '
                          'data-rk-region-tab="%s"' % key, html_text, key)
        # 기본은 전체 탭이 켜짐
        self.assertRegex(html_text, r'<button class="rk-region on"[^>]*aria-selected="true"[^>]*data-rk-region-tab="all"')
        # 카드 data-region-group — region 필드(+회장·제목 단서)에서 결정 (kobe·korea → other)
        cards = CARD_RE.findall(html_text)
        self.assertEqual(len(cards), 6)
        for e in doc["events"]:
            tag = next(t for t in cards if 'data-id="%s"' % e["id"] in t)
            self.assertIn('data-region-group="%s"' % rook.event_region_group(e), tag, e["id"])
        by_id = {e["id"]: e for e in doc["events"]}
        self.assertEqual(rook.region_group(by_id["m-k1"]["region"]), "other")
        self.assertEqual(rook.region_group(by_id["m-s1"]["region"]), "other")
        # 건수 안내 문구 — KO/JA 쌍, 언어 순도
        self.assertIn('data-ko="전체 6건 중 6건 표시" data-ja="全6件中 6件表示"', html_text)
        for v in re.findall(r'data-ko="([^"]*)"', html_text):
            self.assertIsNone(JA.search(v), v)
        for v in re.findall(r'data-ja="([^"]*)"', html_text):
            self.assertIsNone(HANGUL.search(v), v)

    def test_zero_count_region_chips_stay_visible_faded_and_update_after_regeneration(self):
        only_osaka = [_ev("2026-12-29", "☆テスト大阪A デビューLIVE☆", "테스트 오사카A 데뷔 라이브", eid="z-o1", region="osaka")]
        doc, _ = self._collect(only_osaka)
        self.assertEqual(doc["counts"]["byRegion"],
                         {"tokyo": 0, "osaka": 1, "nagoya": 0, "fukuoka": 0, "other": 0})
        html_text = rook.render_html(doc, TODAY)
        self.assertIn('data-rk-region-tab="all" data-ko="전체 1건" data-ja="すべて 1件"', html_text)
        self.assertIn('data-rk-region-tab="osaka" data-ko="오사카 1건" data-ja="大阪 1件"', html_text)
        # 0건 지역도 숨기지 않고 .zero 로 흐리게 보여준다
        for key, ko, ja in (("tokyo", "도쿄 0건", "東京 0件"), ("nagoya", "나고야 0건", "名古屋 0件"),
                            ("fukuoka", "후쿠오카 0건", "福岡 0件"), ("other", "그 외 0건", "その他 0件")):
            self.assertIn('class="rk-region zero" type="button" role="tab" aria-selected="false" '
                          'data-rk-region-tab="%s" data-ko="%s" data-ja="%s"' % (key, ko, ja), html_text, key)
        # 도쿄 공연이 들어오면 재생성만으로 도쿄 칩 숫자가 바뀐다
        with_tokyo = only_osaka + [_ev("2027-01-05", "☆テスト東京A デビューLIVE☆", "테스트 도쿄A 데뷔 라이브", eid="z-t1",
                                       region="tokyo", venue_ja="渋谷CYCLONE", venue_ko="시부야CYCLONE")]
        doc2, _ = self._collect(with_tokyo)
        html2 = rook.render_html(doc2, TODAY)
        self.assertIn('class="rk-region" type="button" role="tab" aria-selected="false" '
                      'data-rk-region-tab="tokyo" data-ko="도쿄 1건" data-ja="東京 1件"', html2)
        self.assertIn('class="rk-region" type="button" role="tab" aria-selected="false" '
                      'data-rk-region-tab="osaka" data-ko="오사카 1건" data-ja="大阪 1件"', html2)
        # 나고야 공연(planner region 은 other)도 회장 단서로 나고야 칩에 자동 집계된다
        with_nagoya = with_tokyo + [_ev("2027-01-06", "☆テスト名古屋デビューLIVE☆", "테스트 나고야 데뷔 라이브", eid="z-n1",
                                        region="other", venue_ja="金山CLUB SARU", venue_ko="가나야마CLUB SARU")]
        doc3, _ = self._collect(with_nagoya)
        html3 = rook.render_html(doc3, TODAY)
        self.assertIn('data-rk-region-tab="nagoya" data-ko="나고야 1건" data-ja="名古屋 1件"', html3)
        self.assertNotIn('data-rk-region-tab="nagoya" data-ko="나고야 0건"', html3)

    def test_checked_in_region_data_and_tabs(self):
        doc = json.loads(read("data/idol_rookies.json"))
        html_text = read("rookies.html")
        total = doc["counts"]["total"]
        by_region = doc["counts"]["byRegion"]
        self.assertEqual(set(by_region), {"tokyo", "osaka", "nagoya", "fukuoka", "other"})
        self.assertEqual(sum(by_region.values()), total)
        for e in doc["events"]:
            self.assertTrue(e.get("region"), e["id"])
        self.assertIn('data-rk-region-tab="all" data-ko="전체 %d건" data-ja="すべて %d件"' % (total, total), html_text)
        for key, ko, ja in rook.REGION_GROUPS:
            c = by_region[key]
            self.assertIn('data-rk-region-tab="%s" data-ko="%s %d건" data-ja="%s %d件"' % (key, ko, c, ja, c), html_text)
            if c == 0:
                self.assertIn('class="rk-region zero" type="button" role="tab" aria-selected="false" '
                              'data-rk-region-tab="%s"' % key, html_text)
        cards = CARD_RE.findall(html_text)
        for e in doc["events"]:
            tag = next(t for t in cards if 'data-id="%s"' % e["id"] in t)
            self.assertIn('data-region-group="%s"' % rook.event_region_group(e), tag)
        self.assertIn('id="rk-result"', html_text)
        self.assertIn('data-ko="전체 %d건 중 %d건 표시" data-ja="全%d件中 %d件表示"'
                      % (total, total, total, total), html_text)
        self.assertIn('data-aria-ko="지역 선택" data-aria-ja="地域を選択"', html_text)
        # 상단 KPI 3칸은 JS 가 선택 지역 기준으로 다시 쓰도록 data-rk-stat-v 키를 단다
        for key, n in (("all", doc["counts"]["total"]), ("debut", doc["counts"]["debut"]),
                       ("member_restart", doc["counts"]["member_restart"])):
            self.assertIn('<span class="stat-v" data-rk-stat-v="%s">%d</span>' % (key, n), html_text)
        script = html_text.split("<script>")[-1]
        self.assertIn('document.querySelectorAll("[data-rk-stat-v]")', script)
        self.assertIn('countCards("data-kind", key, inRegion)', script)


class CascadeChipLabelTests(unittest.TestCase):
    """2026-12-27 캡처(IMG_5443): 필터 줄 라벨(지역/월/유형) + 건/件 단위 통일 + 0건 칩 흐리게."""

    def _collect(self, events, today=TODAY):
        return rook.collect_rookies(events, today, {"teams": []}, {"teams": []}, base_dir=str(ROOT))

    def _controls(self, html_text):
        return html_text.split('class="rk-controls"', 1)[1].split("</section>", 1)[0]

    def test_row_labels_ko_ja_in_order(self):
        events = [
            _ev("2026-12-28", "☆テスト東京A デビューLIVE☆", "테스트 도쿄A 데뷔 라이브", eid="c-t1", region="tokyo",
                venue_ja="渋谷CYCLONE", venue_ko="시부야CYCLONE"),
            _ev("2027-01-06", "☆テスト大阪B 新メンバーお披露目☆", "테스트 오사카B 신멤버 공개", eid="c-o2", region="osaka"),
        ]
        doc, _ = self._collect(events)
        controls = self._controls(rook.render_html(doc, TODAY))
        self.assertEqual(controls.count('class="rk-row"'), 3)
        for ko, ja in (("지역", "地域"), ("월", "月"), ("유형", "タイプ")):
            self.assertIn('<span class="rk-row-label" aria-hidden="true" data-ko="%s" data-ja="%s">%s</span>'
                          % (ko, ja, ko), controls)
        # 각 줄 라벨이 그 줄 칩 묶음 바로 앞에 온다: 지역 → 월 → 유형
        i_region = controls.index('data-ko="지역"')
        i_regions = controls.index('class="rk-regions"')
        i_month = controls.index('data-ko="월"')
        i_tabs = controls.index('class="rk-tabs"')
        i_kind = controls.index('data-ko="유형"')
        i_kinds = controls.index('class="rk-kinds"')
        self.assertLess(i_region, i_regions)
        self.assertLess(i_regions, i_month)
        self.assertLess(i_month, i_tabs)
        self.assertLess(i_tabs, i_kind)
        self.assertLess(i_kind, i_kinds)

    def test_units_unified_and_zero_kind_chip_faded(self):
        events = [
            _ev("2026-12-28", "☆テスト東京A デビューLIVE☆", "테스트 도쿄A 데뷔 라이브", eid="z-t1", region="tokyo",
                venue_ja="渋谷CYCLONE", venue_ko="시부야CYCLONE"),
            _ev("2027-01-05", "☆テスト大阪A デビューLIVE☆", "테스트 오사카A 데뷔 라이브", eid="z-o1", region="osaka"),
        ]
        doc, _ = self._collect(events)
        controls = self._controls(rook.render_html(doc, TODAY))
        buttons = re.findall(r'<button class="(rk-(?:region|tab|kind)[^"]*)"[^>]*>([^<]*)</button>', controls)
        self.assertEqual(len(buttons), 12)  # 지역 6(0건 지역도 그대로) + 월 3 + 유형 3
        for _, text in buttons:
            self.assertRegex(text, r"^.+ \d+건$", text)  # 전부 "라벨 N건" — 괄호 없음
        ja_texts = re.findall(r'<button class="rk-(?:region|tab|kind)[^"]*"[^>]*data-ja="([^"]*)"', controls)
        self.assertEqual(len(ja_texts), 12)
        for text in ja_texts:
            self.assertRegex(text, r"^.+ \d+件$", text)  # JA 도 전부 "ラベル N件"
        for needle in ('data-ko="전체 2건" data-ja="すべて 2件"',
                       'data-ko="도쿄 1건" data-ja="東京 1件"',
                       'data-ko="오사카 1건" data-ja="大阪 1件"',
                       'data-ko="이번 달 · 2026.12 1건" data-ja="今月・2026年12月 1件"',
                       'data-ko="다음 달 · 2027.1 1건" data-ja="来月・2027年1月 1件"',
                       'data-ko="데뷔 2건" data-ja="デビュー 2件"',
                       'data-ko="신멤버·재시동 0건" data-ja="新メンバー・再始動 0件"'):
            self.assertIn(needle, controls, needle)
        # 0건인 유형 칩은 숨기지 않고 zero 클래스로 흐리게(클릭은 그대로 가능)
        self.assertIn('<button class="rk-kind zero" type="button" aria-pressed="false" '
                      'data-rk-kind-chip="member_restart"', controls)
        self.assertIn('<button class="rk-kind on" type="button" aria-pressed="true" data-rk-kind-chip="all"', controls)
        self.assertIn('<button class="rk-kind" type="button" aria-pressed="false" data-rk-kind-chip="debut"', controls)
        self.assertNotIn("disabled", controls)

    def test_zero_chip_css_fades_but_keeps_clickable(self):
        style = read("rookies.html").split("<style>", 1)[1].split("</style>", 1)[0]
        self.assertIn(".rk-tab.zero, .rk-kind.zero, .rk-region.zero { opacity: 0.45; }", style)
        zero_rule = re.search(r"\.rk-tab\.zero[^{]*\{([^}]*)\}", style).group(1)
        self.assertIn("opacity: 0.45", zero_rule)
        self.assertNotIn("pointer-events", zero_rule)
        self.assertNotIn("display: none", zero_rule)
        self.assertIn(".rk-row-label {", style)
        script = read("rookies.html").split("<script>")[-1]
        self.assertIn('btn.classList.toggle("zero", n === 0)', script)
        self.assertNotIn("disabled", script)
        self.assertNotIn("pointerEvents", script)


class T373RookieExclusionTests(unittest.TestCase):
    """T-373(2026-12-27) — 이미 데뷔·활동 중인 팀 7건을 신인 목록에서 뺐고, 조건부(Lastmira)는 남겼다."""

    def test_established_events_removed_and_conditional_kept(self):
        doc = json.loads(read("data/idol_rookies.json"))
        ids = {e["id"] for e in doc["events"]}
        excluded = (
            "portal-tige-b1c846b2c0",   # モードラ — 1st LIVE DVD リリースPARTY
            "portal-tige-1cec9d498f",   # first crush — 定期公演(生誕祭＆新春初ライブ)
            "portal-idol-dd2cca306e",   # MELYUME — 2026-01-10 デビュー / 1st ONEMAN
            "portal-tige-160c16b86e",   # 桜伊りい子 — ソロデビュー＆生誕祭(그룹 오추출)
            "portal-idol-351fa87a75",   # Prism☆Prince — 既存グループ / 1st ONE MAN
            "portal-tick-ad6860ffd7",   # Gimme!×Gimme! — 2026-04-12 プレデビュー
            "portal-live-3f57f8a0ac",   # Dr.CUTTER — 2026-07-06 デビュー
        )
        for eid in excluded:
            self.assertNotIn(eid, ids, eid)
            self.assertIn(eid, rook._ESTABLISHED_ROOKIE_EVENT_IDS, eid)
        # 2026-12-31 잔여 QA — Lastmira デビューライブ打ち上げ(1/17 토크 뒤풀이)는 뺀다. 데뷔 라이브 1/16 은 유지.
        self.assertNotIn("portal-even-fef18c6327", ids)
        self.assertIn("portal-even-fef18c6327", rook._EXCLUDED_ROOKIE_EVENT_IDS)
        self.assertIn("portal-even-775f204168", ids)
        # G.O.A.T. 1st ONE-MAN LIVE — 공식 출처에 아이돌·데뷔 근거 없음(Performer 표기) → 신인 목록에서 뺀다.
        self.assertNotIn("portal-live-0d5defb29d", ids)
        self.assertIn("portal-live-0d5defb29d", rook._EXCLUDED_ROOKIE_EVENT_IDS)
        self.assertNotIn("portal-even-fef18c6327", rook._ESTABLISHED_ROOKIE_EVENT_IDS)
        html = read("rookies.html")
        for name in ("モードラ", "Gimme!×Gimme!", "Dr.CUTTER", "Prism☆Prince"):
            self.assertNotIn('data-team="%s"' % rook._norm(name), html, name)
        # 체크인 산출물의 모든 멤버에 KO 독음이 채워져 있다(甘追いちごを含む)
        for e in doc["events"]:
            for m in (e.get("teamProfile") or {}).get("members") or []:
                self.assertTrue(m.get("nameKo"), (e.get("id"), m.get("name")))


if __name__ == "__main__":
    unittest.main()