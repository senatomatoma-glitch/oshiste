"""오프라인 단위 테스트: lit.link flight 파서 + A0 링크 연결 로직.

- `$<id>` 참조 해소(텍스트 청크 T: UTF-8 바이트 길이)
- snsIconLinks → 정규 SNS URL(x/instagram/youtube/tiktok, 추적 파라미터 제거)
- 기존 links 값은 절대 덮어쓰지 않는다(충돌은 conflicts 로만 보고)
- evidence 에서 lit.link URL 추출(슬러그·(en/slug)·전체 URL)
네트워크는 쓰지 않는다.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import litlink_parse as lp  # noqa: E402
import connect_litlink_links as cl  # noqa: E402


def _flight_html(rows: list[str]) -> str:
    fl = "\n".join(rows)
    return ("<html><head><meta property=\"og:title\" content=\"サンプルガールズ lit.link\" />"
            "</head><body><script>self.__next_f.push([1,"
            + json.dumps(fl, ensure_ascii=False) + "])</script></body></html>")


def _t_row(rid: str, text: str) -> str:
    return f"{rid}:T{len(text.encode('utf-8')):x},{text}"


class FlightParserTests(unittest.TestCase):
    def setUp(self):
        body_text = "<p>レギュレーション</p><p>チェキ券 1,500円</p>"
        obj = {
            "snsIconLinks": [
                {"id": "1", "type": "x", "url": "https://twitter.com/sample_official"},
                {"id": "2", "type": "instagram", "url": "https://www.instagram.com/sample_official"},
                {"id": "3", "type": "youtube", "url": "https://youtube.com/@sample_official?si=TRACK"},
                {"id": "4", "type": "tiktok", "url": "https://www.tiktok.com/@sample_official"},
                {"id": "5", "type": "twicas", "url": "https://twitcasting.tv/sample"},
            ],
            "profileLinks": [
                {"linkType": "text", "textLink": {"title": "Regulation", "description": "$40"}},
                {"linkType": "button", "buttonLink": {"title": "公式YouTube", "url": "https://youtube.com/@other", "urlType": "youtube"}},
                {"linkType": "image", "imageLink": {"profileImages": [
                    {"title": "X", "description": None, "url": "https://x.com/sample_official", "urlType": "x"}]}},
            ],
        }
        rows = ["1:" + json.dumps(obj, ensure_ascii=False), _t_row("40", body_text)]
        self.html = _flight_html(rows)
        self.parsed = lp.parse_litlink(self.html)

    def test_title_and_sns_normalized(self):
        p = self.parsed
        self.assertEqual(p["title"], "サンプルガールズ")
        self.assertEqual(p["sns"]["x"], "https://x.com/sample_official")
        self.assertEqual(p["sns"]["instagram"], "https://www.instagram.com/sample_official/")
        self.assertEqual(p["sns"]["youtube"], "https://www.youtube.com/@sample_official")
        self.assertEqual(p["sns"]["tiktok"], "https://www.tiktok.com/@sample_official")
        self.assertNotIn("twicas", p["sns"])

    def test_text_chunk_reference_resolved_utf8_len(self):
        texts = self.parsed["texts"]
        self.assertTrue(any("チェキ券 1,500円" in t for t in texts), texts)
        self.assertFalse(any("$40" in t for t in texts), texts)

    def test_flatten_profile_links(self):
        kinds = [x["kind"] for x in self.parsed["links"]]
        self.assertEqual(kinds, ["text", "button", "image"])
        img = self.parsed["links"][2]
        self.assertEqual(img["url"], "https://x.com/sample_official")

    def test_identity_match_by_title_or_known_sns(self):
        parsed = {"title": "サンプルガールズ", "sns": {}}
        self.assertTrue(lp.identity_matches("サンプルガールズ", {"x": "https://x.com/sample_official"}, parsed))
        # 제목이 UUID 여도 아는 공식 SNS 핸들이 겹치면 통과
        uuid_parsed = {"title": "93f8637b-13ac-4aa3-82d5-e63b3bfbaf26",
                       "sns": {"x": "https://x.com/yu_pnkt", "youtube": "https://www.youtube.com/channel/UCxxxxxxxxxxxxxxxxxxxxxx"}}
        self.assertTrue(lp.identity_matches("柊ゆう", {"x": "https://x.com/yu_pnkt"}, uuid_parsed))
        # 남의 페이지(제목도 핸들도 다름)는 거부
        self.assertFalse(lp.identity_matches("衣笠利世", {"x": "https://x.com/Rize_Lilial"},
                                             {"title": "Milane Project", "sns": {"x": "https://x.com/milaneproject"}}))


class EvidenceUrlTests(unittest.TestCase):
    def test_extract_forms(self):
        self.assertEqual(cl.extract_litlink_url("공식 lit.link lit.link/KAMuROofficial(개인 X @a)"),
                         "https://lit.link/KAMuROofficial")
        self.assertEqual(cl.extract_litlink_url("공식 lit.link(en/Nyan_love)에 YouTube 없음"),
                         "https://lit.link/Nyan_love")
        self.assertEqual(cl.extract_litlink_url("공식 lit.link(https://lit.link/en/bankuruwase) 公式YouTube"),
                         "https://lit.link/en/bankuruwase")
        self.assertEqual(cl.extract_litlink_url("공식 lit.link(https://lit.link/en/MVHKVlHcAsVRcPqeqcpSxwspvuA2) YouTube"),
                         "https://lit.link/en/MVHKVlHcAsVRcPqeqcpSxwspvuA2")
        self.assertEqual(cl.extract_litlink_url("lit.link 없음"), "")


class AddMissingLinksTests(unittest.TestCase):
    def test_never_overwrites_existing_and_reports_conflict(self):
        parsed = {"sns": {"x": "https://x.com/axlt_official",
                          "instagram": "https://www.instagram.com/axlt_official/",
                          "tiktok": "https://www.tiktok.com/@axelight_official"}}
        existing = {"x": "https://x.com/axlt_official",
                    "instagram": "https://www.instagram.com/axelight_official/"}
        links, added, conflicts = cl.add_missing_links(existing, parsed, "https://lit.link/axlt")
        self.assertEqual(links["x"], "https://x.com/axlt_official")          # 그대로
        self.assertEqual(links["instagram"], "https://www.instagram.com/axelight_official/")  # 덮어쓰지 않음
        self.assertEqual(links["link"], "https://lit.link/axlt")
        self.assertEqual(links["tiktok"], "https://www.tiktok.com/@axelight_official")
        self.assertEqual(set(added), {"link", "tiktok"})
        self.assertEqual([c["key"] for c in conflicts], ["instagram"])

    def test_existing_litlink_is_not_replaced(self):
        parsed = {"sns": {"x": "https://x.com/iconiq_official"}}
        existing = {"x": "https://x.com/iCONiQ_official", "link": "https://lit.link/iconiq"}
        links, added, conflicts = cl.add_missing_links(existing, parsed, "https://lit.link/iconiq")
        self.assertEqual(added, {})
        self.assertEqual(links["link"], "https://lit.link/iconiq")
        self.assertEqual(conflicts, [])

    def test_is_a0_detection(self):
        t = {"name": "X", "evidence": "공식 lit.link lit.link/foo", "links": {"x": "https://x.com/foo"}}
        self.assertTrue(cl.is_a0(t))
        t2 = {"name": "X", "evidence": "공식 lit.link lit.link/foo", "links": {"link": "https://lit.link/foo"}}
        self.assertFalse(cl.is_a0(t2))
        t3 = {"name": "X", "evidence": "IDOL Watch", "links": {}}
        self.assertFalse(cl.is_a0(t3))


if __name__ == "__main__":
    unittest.main()
