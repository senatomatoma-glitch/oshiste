"""✂️ 문장부호 외톨이 줄바꿈 방지 · 숙박 괄호 nw 묶음 · 來未あい 음역 · 微睡ねむ 프사 (2027-01-01)

- `oshiste_landing.protect_punct_html` — 앞 낱말 + 문장부호(。 、 ！ ？ ! ? ） )) 를 <span class="nw"> 로.
- `sync_idol_stay.py` — 숙박 줄 괄호 짝 `（1泊・大人2名基本）`·`(1박, 성인 2명 기본)` 을 nw 로 묶어 `基本）` 외톨이 방지(IMG_5624).
- `idol_ja_ko.py` — 舊字體 來未あい → `쿠루미아이` (공식 X @kurumiS2ai · 来未あい).
- `assets/teams/villainnookite-m6.webp` — 微睡ねむ(@nemu_villain) 공식 X 프사로 교체(인형 오매칭).
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import idol_ja_ko  # noqa: E402
import oshiste_landing as landing  # noqa: E402


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


class PunctNowrapTests(unittest.TestCase):
    def test_protect_punct_html_wraps_word_and_punctuation(self):
        html = landing.protect_punct_html("アイドルグループ。ひとことで言うと「悪魔闇」。")
        self.assertIn('<span class="nw">アイドルグループ。</span>', html)
        self.assertIn("」。</span>", html)
        # 태그를 벗기면 원문 그대로
        self.assertEqual(re.sub(r"</?span[^>]*>", "", html), "アイドルグループ。ひとことで言うと「悪魔闇」。")

    def test_english_and_other_punctuation(self):
        self.assertIn('<span class="nw">LIVE!!</span>', landing.protect_punct_html("DEBUT LIVE!!"))
        self.assertIn('<span class="nw">本当に？</span>', landing.protect_punct_html("本当に？"))
        self.assertIn('<span class="nw">東京、</span>', landing.protect_punct_html("東京、大阪"))
        self.assertIn("）</span>", landing.protect_punct_html("大人2名基本）"))
        # 문장 맨 앞 구두점은 그대로
        self.assertEqual(landing.protect_punct_html("。はじめ"), "。はじめ")
        # HTML 이스케이프 · 빈 값
        esc = landing.protect_punct_html("A&B<C>！")
        self.assertIn("&amp;", esc)
        self.assertNotIn("<C>", esc)
        self.assertEqual(landing.protect_punct_html(""), "")
        self.assertEqual(landing.protect_punct_html(None), "")
        # 구두점 없으면 span 0
        self.assertNotIn("nw", landing.protect_punct_html("ヴィランの掟は東京都を拠点に活動するアイドルグループ"))
        # 긴 앞 낱말은 잘라서 묶는다(반각 24 단위 상한)
        wrapped = re.search(r'<span class="nw">([^<]*)</span>', landing.protect_punct_html("あ" * 40 + "。")).group(1)
        self.assertLessEqual(len(wrapped), 12)
        self.assertTrue(wrapped.endswith("。"))


class StayParentheticalTests(unittest.TestCase):
    def test_generator_wraps_stay_parens_in_nw(self):
        src = read("scripts/sync_idol_stay.py")
        self.assertIn("stay_ko_html = '%s <span class=\"nw\">%s</span>' %", src)
        self.assertIn("stay_ja_html = '%s<span class=\"nw\">%s</span>' %", src)
        self.assertIn("box_ja = '<strong>宿泊日程：</strong> %s' % stay_ja_html", src)

    def test_idol_stay_html_has_nw_stay_and_no_plain(self):
        html = read("idol-stay.html")
        escaped_ja = html.count("&lt;span class=&quot;nw&quot;&gt;（1泊・大人2名基本）&lt;/span&gt;")
        self.assertGreater(escaped_ja, 0)
        self.assertEqual(len(re.findall(r'data-ja-html="[^"]*（\d+泊・大人2名基本）"', html)), 0,
                         "data-ja-html 안에 nw 없는 숙박 괄호가 남으면 안 된다")
        self.assertEqual(len(re.findall(r'data-ko-html="[^"]*\(\d+박, 성인 2명 기본\)"', html)), 0)
        self.assertIn('<span class="nw">(1박, 성인 2명 기본)</span>', html)
        # 페이지 CSS 에 .nw nowrap 규칙
        self.assertIn(".nw { white-space: nowrap; }", html)

    def test_chunks_have_nw_stay(self):
        total_ja, total_plain = 0, 0
        for p in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
            doc = json.loads(p.read_text(encoding="utf-8"))
            blob = "\n".join(doc.get("html") or [])
            total_ja += len(re.findall(r'data-ja-html="[^"]*&lt;span class=&quot;nw&quot;&gt;（\d+泊・大人2名基本）&lt;/span&gt;"', blob))
            total_plain += len(re.findall(r'data-ja-html="[^"]*（\d+泊・大人2名基本）"', blob))
        self.assertGreater(total_ja, 2000)
        self.assertEqual(total_plain, 0)


class NemuNameAndPhotoTests(unittest.TestCase):
    def test_kurumi_ai_transliteration(self):
        self.assertEqual(idol_ja_ko.ja_to_ko("來未あい"), "쿠루미아이")
        self.assertEqual(idol_ja_ko.ja_to_ko("来未あい"), "쿠루미아이")
        teams = json.loads(read("data/idol_teams.json"))["teams"]
        alias = [t for t in teams if t.get("name") == "來未あい"]
        # 2027-01-02 자동 동기화가 별칭 행을 정본(来未あい)의 aliases 로 합쳤다 — 별칭 행이 있으면 정본 연결을,
        # 없으면 정본 aliases 에 來未あい 가 남아 있는지 확인한다(음역·링크 회귀 가드는 그대로).
        if alias:
            self.assertEqual(len(alias), 1)
            self.assertEqual(alias[0].get("aliasOf"), "来未あい")
            self.assertEqual(alias[0].get("nameKo"), "쿠루미아이")
        canon = [t for t in teams if t.get("name") == "来未あい"][0]
        self.assertEqual(canon.get("nameKo"), "쿠루미아이")
        self.assertIn("來未あい", canon.get("aliases") or [])
        # 라이브 HTML 에 깨진 음역 0건
        self.assertNotIn("키히츠지아이", read("idol-stay.html"))

    def test_nemu_profile_photo_replaced_with_official_avatar(self):
        profiles = json.loads(read("data/idol_team_profiles.json"))["teams"]
        villain = [t for t in profiles if t.get("name") == "ヴィランの掟"][0]
        mem = [m for m in villain.get("memberProfiles") or [] if m.get("name") == "微睡ねむ"]
        self.assertEqual(len(mem), 1)
        self.assertEqual(mem[0].get("xUrl"), "https://x.com/nemu_villain")
        self.assertEqual(mem[0].get("photo"), "assets/teams/villainnookite-m6.webp")
        data = (ROOT / "assets/teams/villainnookite-m6.webp").read_bytes()
        self.assertEqual(data[:4], b"RIFF")
        self.assertEqual(data[8:12], b"WEBP")
        # 인형 오매칭(구 ~4.6KB)이 아니라 공식 X 프사(300×300) 로 교체된 크기
        self.assertGreater(len(data), 15000, "微睡ねむ 사진이 공식 X 프사(용량 큰 원본)로 교체됐는지")


class PunctHelperWiringTests(unittest.TestCase):
    def test_team_card_uses_helper_for_bio(self):
        js = read("assets/team-card.js")
        self.assertEqual(js.count("function protectJaPunctHtml("), 1)
        self.assertIn("appendJaPunct(bioEl, bio)", js)
        self.assertIn("appendJaPunct(pn, privacyNotice)", js)
        for page in ("idol-stay.html", "ranking.html", "config/idol_stay_template.html"):
            text = read(page)
            self.assertIn("assets/team-card.js?v=20270102e", text, page)
            self.assertIn("assets/team-card.css?v=20270101b", text, page)


if __name__ == "__main__":
    unittest.main()
