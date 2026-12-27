"""오프라인 단위 테스트: 도쿄 체키 후보 매칭(tokyo_cheki_candidates).

- regdb(2차 자료) ↔ 도쿄 거점 팀 매칭(이름 정규화·별칭·X 핸들)
- 1차 공식 출처(공식 사이트·lit.link) 텍스트에서 '체키 문맥' 옆 금액만 뽑는다
- 가격이 확인된 팀만 confirmed/partial, X 뿐이면 unconfirmed_only_x (후보로만 보관)
네트워크는 쓰지 않는다(http_get mock).
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tokyo_cheki_candidates as tc  # noqa: E402


def group(name, tickets=None, x="", sources=None, search=None):
    return {"id": "g_test", "name": name, "slug": "test",
            "tickets": [{"k": k, "p": p} for k, p in (tickets or [])],
            "meta": {"x": x, "sources": sources or [], "searchWords": search or []},
            "updated": 1798115397163}


def profile(name, base="東京", links=None, aliases=None):
    return {"name": name, "base": base, "links": links or {}, "aliases": aliases or []}


class NormalizeAndMatchTests(unittest.TestCase):
    def test_norm_and_handle(self):
        self.assertEqual(tc.norm_name("ＬＯＶＥ ＰＡＮＩＣ!"), "lovepanic")
        self.assertEqual(tc.norm_name("あ！恋見つけちゃいました…♡"), "あ恋見つけちゃいました")
        self.assertEqual(tc.x_handle("https://x.com/YOLOZ_official"), "yoloz_official")
        self.assertEqual(tc.x_handle("https://twitter.com/yoloz_official"), "yoloz_official")

    def test_regdb_price_numbers(self):
        g = group("X", [("サインなしチェキ", "1000"), ("サインあり", "特典券2枚(¥2000)"), ("", ""), ("券", "1,500円")])
        self.assertEqual(tc.regdb_price_numbers(g), [1000, 2000, 1500])

    def test_match_only_tokyo_and_by_name_alias_x(self):
        profiles = [
            profile("YOLOZ", links={"x": "https://x.com/yoloz_official"}),
            profile("絶対少女"),
            profile("大阪チーム", base="大阪"),
            profile("別名チーム", aliases=["別名チーム（本名）"]),
            profile("ハンドルだけチーム", links={"x": "https://x.com/handle_only"}),
        ]
        groups = [
            group("ＹＯＬＯＺ"),
            group("絶対少女", [("チェキ券", "1000")]),
            group("大阪チーム"),
            group("別名チーム（本名）"),
            group("違う表記", x="@handle_only"),
            group("該当なし"),
        ]
        matched = tc.match_tokyo_teams(groups, profiles)
        names = {m["profile"]["name"]: m["basis"] for m in matched}
        self.assertIn("YOLOZ", names)
        self.assertIn("絶対少女", names)
        self.assertNotIn("大阪チーム", names)
        self.assertEqual(names["別名チーム"], ["alias_norm"])
        self.assertEqual(names["ハンドルだけチーム"], ["x_handle:@handle_only"])


class ChekiPriceHitTests(unittest.TestCase):
    def test_price_next_to_cheki_term(self):
        text = "■サインありチェキ券(1500円) ・サイン&コメントを入れます。 ■サインなしチェキ券(1000円) ・サインなし。"
        amounts = sorted({h["amount"] for h in tc.cheki_price_hits(text)})
        self.assertEqual(amounts, [1000, 1500])

    def test_point_or_other_context_is_ignored(self):
        text = "チェキ券は1枚1000円。ポイントカード10ポイントでチェキ1枚 500円分。"
        amounts = sorted({h["amount"] for h in tc.cheki_price_hits(text)})
        self.assertEqual(amounts, [1000])

    def test_no_cheki_term_no_hit(self):
        self.assertEqual(tc.cheki_price_hits("前売チケット 2,500円 当日券 3,000円"), [])


class VerifyTests(unittest.TestCase):
    def _verify(self, prof, grp, pages):
        def fake_get(url, timeout=20, sleep=0.8, cache_dir=None):
            for prefix, body in pages.items():
                if url.startswith(prefix):
                    return 200, body
            return 404, ""
        with mock.patch.object(tc, "http_get", side_effect=fake_get):
            return tc.verify_team(prof, grp, cache_dir=None, sleep=0)

    def test_confirmed_on_official_site(self):
        prof = profile("絶対少女", links={"official": "https://zettaisyo-jo.com/", "x": "https://x.com/z"})
        grp = group("絶対少女", [("チェキ券", "1000")])
        html = "<html><body><h1>特典会の流れ</h1><p>特典券1枚：¥1,000</p></body></html>"
        v = self._verify(prof, grp, {"https://zettaisyo-jo.com/": html})
        self.assertEqual(v["status"], "confirmed")
        self.assertEqual(v["matchedPrices"], [1000])
        self.assertEqual(v["primarySourceUrl"], "https://zettaisyo-jo.com/")

    def test_partial_when_only_some_prices_confirmed(self):
        prof = profile("LOVE PANIC!", links={"official": "https://lovepanic.info/"})
        grp = group("LOVE PANIC!", [("サインチェキ", "1500"), ("写メ", "1000")])
        html = "<html><body><p>特典会レギュレーション サインチェキ ¥1,500</p></body></html>"
        v = self._verify(prof, grp, {"https://lovepanic.info/": html})
        self.assertEqual(v["status"], "partial")
        self.assertEqual(v["matchedPrices"], [1500])

    def test_only_x_stays_candidate(self):
        prof = profile("Xのみ", links={"x": "https://x.com/xonly"})
        grp = group("Xのみ", [("チェキ", "1000")])
        v = self._verify(prof, grp, {})
        self.assertEqual(v["status"], "unconfirmed_only_x")

    def test_no_price_in_regdb(self):
        prof = profile("A", links={"official": "https://a.example/"})
        grp = group("A", [])
        v = self._verify(prof, grp, {})
        self.assertEqual(v["status"], "no_price")

    def test_official_site_without_price_text(self):
        prof = profile("A", links={"official": "https://a.example/"})
        grp = group("A", [("チェキ券", "1500")])
        html = "<html><body><p>ようこそ</p></body></html>"
        v = self._verify(prof, grp, {"https://a.example/": html})
        self.assertEqual(v["status"], "unconfirmed_text_not_found")
        # 2차 자료 가격은 반영하지 않는다(후보로만)
        self.assertEqual(v["matchedPrices"], [])

    def test_litlink_text_and_external_regulation_link(self):
        # lit.link 안의 외부 규정 링크(lit.link 페이지 텍스트에는 금액 없음)까지 1단계 따라간다
        lit_html = ('<html><head><meta property="og:title" content="YOLOZ lit.link"></head><body>'
                    '<script>self.__next_f.push([1,"1:{' + json_escape('"snsIconLinks":[{"type":"x","url":"https://x.com/yoloz"}],'
                    '"profileLinks":[{"linkType":"button","buttonLink":{"title":"ライブレギュレーション/特典会・物販について","url":"https://yoloz.tokyo/news/reg"}}]}') + '}"])</script></body></html>')
        reg_html = "<html><body><p>■サインありチェキ券(1500円) ■サインなしチェキ券(1000円)</p></body></html>"
        prof = profile("YOLOZ", links={"link": "https://lit.link/yoloz"})
        grp = group("YOLOZ", [("サインなしチェキ", "1000"), ("サインありチェキ", "1500")])
        v = self._verify(prof, grp, {"https://lit.link/yoloz": lit_html, "https://yoloz.tokyo/news/reg": reg_html})
        self.assertEqual(v["status"], "confirmed")
        self.assertEqual(v["matchedPrices"], [1000, 1500])
        self.assertEqual(v["primarySourceUrl"], "https://yoloz.tokyo/news/reg")


def json_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


if __name__ == "__main__":
    unittest.main()
