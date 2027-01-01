# -*- coding: utf-8 -*-
"""오시스테 QA 배치 B (2026-12-27) 회귀 방지 테스트.

- T-372/T-374: 王道系→왕도계 · 돔마에치요자키역 · 타워레코드 시부야점 · 시부야 킨미라이 회관 ·
  닛포리 네코 시어터 · 날짜 정규식(12월 31일) · KATA☆CHU 제목
- T-374: board.html 개발자 문구 폐지 · 44px 터치 타깃(시트 닫기 × · 필터 칩/탭 · 카드 버튼)
- T-375: JSON-LD inLanguage (도착 페이지 KO+JA, JA 진입 스텁 WebPage inLanguage=ja)

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import glob
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import idol_ja_ko as jk  # noqa: E402

LD_RE = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S)
JA_ENTRY_FILES = ("osaka-today-ja.html", "idol-stay-ja.html", "rookies-ja.html", "venues-ja.html", "index-ja.html")


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def full_page_html() -> str:
    parts = [read("idol-stay.html")]
    for f in sorted(glob.glob(str(ROOT / "data" / "idol_stay_events_chunk_*.json"))):
        doc = json.loads(Path(f).read_text(encoding="utf-8"))
        parts.extend(doc.get("html") or [])
    return "\n".join(parts)


class TransliterationFixTests(unittest.TestCase):
    def test_wangdokei_kanji_does_not_leak_in_ko(self):
        self.assertEqual(jk.ja_to_ko("王道系"), "왕도계")
        idol_src = read("scripts/sync_idol_stay.py")
        self.assertIn('"王道系": "왕도계"', idol_src)
        team_card = read("assets/team-card.js")
        self.assertIn('"王道系": "왕도계"', team_card)
        # 생성된 카드의 장르 칩은 KO 로 왕도계 — 첫 40장 인라인(날짜 롤오버로 바뀜)뿐 아니라
        # 전체 지연 로딩 카드 청크까지 합쳐 확인한다(장르 칩은 데이터 순서에 따라 인라인에 없을 수 있다).
        page = full_page_html()
        ko_labels = re.findall(r'<span class="act-chip genre-chip"[^>]*>([^<]*)</span>', page)
        self.assertIn("왕도계", ko_labels)
        self.assertNotIn("王道系", ko_labels)

    def test_dome_mae_chiyozaki_station(self):
        self.assertEqual(jk.ja_to_ko("ドーム前千代崎駅"), "돔마에치요자키역")
        guides = json.loads(read("data/venue_guides.json"))
        kyocera = next(v for v in guides["venues"] if v["id"] == "kyocera-dome-osaka")
        self.assertEqual(kyocera["stations"][0]["stationKo"], "돔마에치요자키역")
        raw = read("data/venue_guides.json")
        self.assertNotIn("돔마에센치즈역", raw)
        self.assertIn("돔마에치요자키역", raw)

    def test_t372_representative_venue_names(self):
        self.assertEqual(jk.ja_to_ko("タワーレコード渋谷店"), "타워레코드 시부야점")
        self.assertEqual(jk.ja_to_ko("渋谷近未来会館"), "시부야 킨미라이 회관")
        self.assertEqual(jk.ja_to_ko("日暮里ネコシアター"), "닛포리 네코 시어터")
        # 읽기 좋은 표기는 유지
        self.assertEqual(jk.ja_to_ko("下北沢シャングリラ"), "시모키타자와 샹그리라")

        planner = json.loads(read("data/idol_planner_events.json"))["events"]
        blob = json.dumps(planner, ensure_ascii=False)
        for bad in ("타와레코도시부야미세", "시부야킴미라이카이칸", "니치쿠레사토네코시어터"):
            self.assertNotIn(bad, blob)
        for good in ("타워레코드 시부야점", "시부야 킨미라이 회관", "닛포리 네코 시어터"):
            self.assertIn(good, blob)

        page = full_page_html()
        for bad in ("타와레코도시부야미세", "시부야킴미라이카이칸", "닛치쿠레사토네코시어터",
                    "니치쿠레사토네코시어터"):
            self.assertNotIn(bad, page)

    def test_date_regex_not_machine_transliteration(self):
        cases = {
            "【12月31日】かすみんと年越しそば作り体験♡": "12월 31일",
            "1月27日 ヒナギレオ生誕感謝祭": "1월 27일",
            "2027年2月17日発売": "2027년 2월 17일",
            "12月31日(木) 開催": "12월 31일(목)",
            "夜とメルク年末7日間戦争": "7일간",
            "マンスリー弾き語りワンマンライブ12月編": "12월 편",
        }
        for src, want in cases.items():
            got = jk.ja_to_ko(src)
            self.assertIn(want, got, (src, got))
            self.assertNotIn("가츠", got, (src, got))
        self.assertNotIn("니치", jk.ja_to_ko("【12月31日】"))

        planner = json.loads(read("data/idol_planner_events.json"))["events"]
        for e in planner:
            text = " ".join(str(e.get(k) or "") for k in ("artistKo", "venueKo", "tourKo"))
            self.assertIsNone(re.search(r"\d+가츠\d*니치", text), (e.get("id"), text))
            self.assertIsNone(re.search(r"\d+가츠", text), (e.get("id"), text))

    def test_kata_chu_official_title(self):
        planner = json.loads(read("data/idol_planner_events.json"))["events"]
        ev = next((e for e in planner if e["id"] == "portal-idol-3b86674928"), None)
        if ev is None:
            self.skipTest("2026-12-31 공연 — 2027-01-01 자정 롤오버로 공개 일정에서 빠짐")
        self.assertEqual(ev["artistJa"], "KATA☆CHU ワンマンライブ〜Cherry on top〜")
        self.assertIn("KATA☆CHU", ev["artistKo"])
        self.assertNotEqual(ev["artistJa"], "ワンマン")

    def test_shinomi_seina_ko_name_fix(self):
        # 2026-12-28 세나님 지시: 篠見星奈(あまいものつめあわせ) 기계 음독 '시노켄호시나' → '시노미 세이나'
        self.assertEqual(jk.ja_to_ko("篠見星奈"), "시노미 세이나")
        # 원본 프로필·팀 DB·랭킹 데이터에도 오독이 남아 있지 않다
        self.assertNotIn("시노켄호시나", read("data/idol_team_profiles.json"))
        self.assertNotIn("시노켄호시나", read("data/idol_teams.json"))
        self.assertNotIn("시노켄호시나", read("data/idol_member_followers.json"))
        prof = json.loads(read("data/idol_team_profiles.json"))
        team = next(t for t in prof["teams"] if t["name"] == "あまいものつめあわせ")
        member = next(m for m in team["memberProfiles"] if m["name"] == "篠見星奈")
        self.assertEqual(member["nameKo"], "시노미 세이나")
        self.assertIn("시노미 세이나", team["membersKo"])

    def test_20261229_sanritto_title_misread_fixed(self):
        # 2026-12-29 라이브 캡처 live_ko_expanded_390.png: '2회장사킫토 … 연말다이칸샤 … 아키하바라사킫토유메셈마츠리' 오독 교정
        src = "2会場サーキット【 IDOL CONTENT EXPO～年末大感謝！秋葉原サーキット夢千祭SP!!!～ 】"
        ko = jk.ja_to_ko(src)
        self.assertEqual(ko, "2회장 서킷【 IDOL CONTENT EXPO~연말 대감사！아키하바라 서킷 유메센마츠리SP!!!~ 】")
        for bad in ("사킫토", "다이칸샤", "유메셈"):
            self.assertNotIn(bad, ko)
        # 일반 낱말도 같은 규칙으로 — 기존 大感謝祭→대감사제 치환은 그대로 유지
        self.assertEqual(jk.ja_to_ko("サーキット"), "서킷")
        self.assertEqual(jk.ja_to_ko("年末大感謝祭"), "연말 대감사제")
        self.assertIn("서킷 이벤트", jk.ja_to_ko("サーキットイベント"))
        # 오늘 자동 수집분(플래너 데이터)에 오독이 남아있지 않다
        planner = json.loads(read("data/idol_planner_events.json"))["events"]
        blob = json.dumps(planner, ensure_ascii=False)
        for bad in ("사킫토", "다이칸샤", "유메셈마츠리"):
            self.assertNotIn(bad, blob)


class BoardAndTouchTargetTests(unittest.TestCase):
    def test_board_has_no_developer_wording(self):
        board = read("board.html")
        self.assertNotIn("GitHub Actions", board)
        self.assertNotIn("게시판 데이터 JSON", board)
        self.assertNotIn("掲示板データ JSON", board)
        self.assertNotIn("data/board.json\" ", board)  # 푸터 JSON 링크 칩 제거
        self.assertIn('id="footer-desc"', board)
        # 팬 안내 문구는 KO/JA 모두 존재
        self.assertIn("게시판이 자동으로 업데이트돼요", board)
        self.assertIn("掲示板は自動で更新されます", board)
        self.assertNotIn("jsonLink", board)

    def test_touch_targets_44px(self):
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            text = read(name)
            self.assertIn(".sheet-close { width: 44px; height: 44px; min-width: 44px; min-height: 44px; }", text, name)
            self.assertIn(".sheet-body .chip, .sheet-body .month-tab { min-height: 44px; height: 44px; }", text, name)
            self.assertIn(".pill { min-height: 44px; height: 44px; }", text, name)
        css = read("assets/team-card.css")
        m = re.search(r"\.tc-close\s*\{[^}]*width:\s*44px;\s*\n\s*height:\s*44px;", css)
        self.assertTrue(m, "tc-close 44px")
        # 캐시 버스터: css 버전이 템플릿과 페이지에서 같다
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            self.assertIn("assets/team-card.css?v=20270101a", read(name), name)


class JsonLdInLanguageTests(unittest.TestCase):
    def _graph(self, name):
        blocks = LD_RE.findall(read(name))
        self.assertEqual(len(blocks), 1, name)
        return json.loads(blocks[0]).get("@graph") or []

    def test_destination_pages_are_bilingual(self):
        for name in ("idol-stay.html", "rookies.html", "osaka-today.html"):
            graph = self._graph(name)
            site = next(n for n in graph if n.get("@type") == "WebSite")
            page = next(n for n in graph if n.get("@type") in ("WebPage", "CollectionPage"))
            self.assertEqual(site["inLanguage"], ["ko", "ja"], name)
            self.assertEqual(page["inLanguage"], ["ko", "ja"], name)

    def test_ja_entry_stubs_have_webpage_jsonld_ja(self):
        for name in JA_ENTRY_FILES:
            text = read(name)
            blocks = LD_RE.findall(text)
            self.assertEqual(len(blocks), 1, name)
            doc = json.loads(blocks[0])
            self.assertEqual(doc["@type"], "WebPage", name)
            self.assertEqual(doc["inLanguage"], "ja", name)
            self.assertEqual(doc["url"], "https://oshiste.com/" + name, name)
            self.assertEqual(doc["isPartOf"], {"@id": "https://oshiste.com/idol-stay.html#website"}, name)
            self.assertIn("application/ld+json", head_of(text), name)
            self.assertNotIn("refresh", text, name)
            self.assertIsNone(re.search(r"[\uac00-\ud7a3]", text), name)  # 스텁은 일본어 전용


if __name__ == "__main__":
    unittest.main()
