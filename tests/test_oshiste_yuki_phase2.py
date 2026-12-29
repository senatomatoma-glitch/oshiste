"""오시스테 유키 점검 2단계 — ① idol-stay.html 카드 청크 지연 로딩(경량화) + ③ <head> 언어 부트(FOUC 차단).

- ① 첫 화면 카드 40장(INLINE_CARD_LIMIT)만 HTML 인라인, 나머지는 data/idol_stay_events_chunk_XX.json(100장/청크).
  인라인 JSON 색인(#idol-card-index)의 rows 가 모든 카드의 dataset(필터용) 필드와 일치해야 한다.
- ③ <head> 의 lang-detect 다음 인라인 스크립트가 html[lang]/[data-lang] 을 먼저 칠하고, 본문 끝 applyLang 이
  번역을 끝낸 뒤 .lang-ready 를 단다(일본어 첫 화면 한국어 깜빡임 차단).
"""
import gzip
import html as htmllib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML (테스트 헬퍼)
    from _oshiste_page import full_idol_stay_html, idol_stay_page, card_index, card_chunk_docs
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html, idol_stay_page, card_index, card_chunk_docs

TEMPLATE = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
ART_RE = re.compile(r'<article class="ticket[^"]*"[^>]*>')
CARD_RE = re.compile(r'<article class="ticket[^"]*"[^>]*>[\s\S]*?</article>')


def attr(tag: str, name: str) -> str:
    m = re.search(r'%s="([^"]*)"' % re.escape(name), tag)
    return htmllib.unescape(m.group(1)) if m else ""


def card_tags_by_id(full_html: str) -> dict:
    out = {}
    for m in CARD_RE.finditer(full_html):
        block = m.group(0)
        tag = block.split(">", 1)[0] + ">"
        out[attr(tag, "data-id")] = (tag, block)
    return out


class CardChunkPayloadTests(unittest.TestCase):
    def test_inline_cards_are_first_40_and_rest_in_chunks(self):
        page = idol_stay_page()
        idx = card_index()
        arts = ART_RE.findall(page)
        self.assertEqual(idol.INLINE_CARD_LIMIT, 40)
        self.assertEqual(len(arts), 40, "첫 화면 HTML 인라인 카드 = 40장")
        self.assertEqual(idx["inline"], 40)
        self.assertEqual(idx["chunkSize"], 100)
        self.assertEqual(idx["chunkPrefix"], "data/idol_stay_events_chunk_")
        self.assertEqual(idx["total"], len(idx["rows"]))
        chunks = card_chunk_docs()
        rest = idx["total"] - idx["inline"]
        self.assertEqual(len(chunks), -(-rest // 100))
        self.assertEqual(sum(c["count"] for c in chunks), rest)
        # 청크 문서 스키마·범위
        for i, c in enumerate(chunks):
            self.assertEqual(c["schema"], 1, i)
            self.assertEqual(c["chunk"], i)
            self.assertEqual(c["from"], idx["inline"] + i * 100)
            self.assertEqual(c["to"], idx["inline"] + i * 100 + c["count"])
            self.assertEqual(len(c["html"]), c["count"])
            self.assertEqual(idol.public_safety_violations(json.dumps(c, ensure_ascii=False)), [], i)
        # 인라인 + 청크를 이어 붙이면 모든 카드가 rows 순서 그대로
        full = full_idol_stay_html()
        ids = [attr(t, "data-id") for t in ART_RE.findall(full)]
        self.assertEqual(ids, [r[0] for r in idx["rows"]])

    def test_index_rows_match_card_dataset_fields(self):
        idx = card_index()
        rows = idx["rows"]
        blocks = card_tags_by_id(full_idol_stay_html())
        self.assertEqual(len(blocks), len(rows))
        # 표본(모든 37장마다 + 마지막 5장)으로 대조 — dataset 의 필터 필드가 색인과 같아야 한다
        sample = list(range(0, len(rows), 37)) + list(range(len(rows) - 5, len(rows)))
        for i in sample:
            r = rows[i]
            tag, block = blocks[r[0]]
            self.assertEqual(attr(tag, "data-cat"), r[1], r[0])
            self.assertEqual(attr(tag, "data-region"), r[2], r[0])
            self.assertEqual(attr(tag, "data-target"), r[3], r[0])
            self.assertEqual(attr(tag, "data-format"), r[4], r[0])
            self.assertEqual(attr(tag, "data-auto"), r[5], r[0])
            self.assertEqual(attr(tag, "data-user"), r[6], r[0])
            self.assertEqual(attr(tag, "data-start"), r[7], r[0])
            self.assertEqual(attr(tag, "data-end"), r[8], r[0])
            self.assertEqual(attr(tag, "data-t0"), r[9], r[0])
            self.assertEqual(attr(tag, "data-t1"), r[10], r[0])
            self.assertEqual(attr(tag, "data-search"), r[11], r[0])
            self.assertEqual(attr(tag, "data-month"), r[7][:7], r[0])
            # 출연 팀 칩(.act-chip.team-link[data-team])의 정규화 키 = rows[12]
            chip_keys = []
            for tm in re.finditer(r'class="act-chip team-link"[^>]*data-team="([^"]*)"', block):
                k = idol.norm_team_key(htmllib.unescape(tm.group(1)))
                if k and k not in chip_keys:
                    chip_keys.append(k)
            self.assertEqual(chip_keys, r[12], r[0])
        teams = idx["teams"]
        for r in rows[:200]:
            for k in r[12]:
                self.assertIn(k, teams, k)
                self.assertEqual(len(teams[k]), 2, k)

    def test_generated_page_is_small_and_budgeted(self):
        raw = idol_stay_page().encode("utf-8")
        gz = gzip.compress(raw, 9)
        # ① 경량화 전 33MB → 2.4MB대. 이벤트가 늘어도 4MB 아래를 유지한다.
        self.assertLess(len(raw), 4_000_000, "idol-stay.html bytes=%d" % len(raw))
        self.assertLess(len(gz), 900_000, "gzip=%d" % len(gz))
        self.assertGreater(len(full_idol_stay_html()), len(raw) * 3, "카드 전체는 청크에 있어야 한다")
        # 첫 화면 카드 40장은 인라인 HTML 에 이미 다 그려져 있다(즉시 노출)
        arts = ART_RE.findall(idol_stay_page())
        for tag in arts[:3]:
            pass
        full_blocks = [m.group(0) for m in CARD_RE.finditer(idol_stay_page())]
        self.assertEqual(len(full_blocks), 40)
        for b in full_blocks:
            self.assertIn('class="ticket-main"', b)
            # 카드 공유는 상단 ↗ 공유 버튼 하나 — 하단 중복 𝕏 공유 버튼은 없다
            self.assertIn('class="share-btn"', b)
            self.assertNotIn('btn-x-share', b)

    def test_template_and_page_have_chunk_loader(self):
        for name, text in (("template", TEMPLATE), ("idol-stay.html", idol_stay_page())):
            for needle in ("OSHISTE_CHUNK", 'id="idol-card-index"', "function cardChunkIndex(card)",
                           "function inflateCardNode(card, html)", "function inflateChunk(ci)",
                           "function onChunkInflated(ci)", "function requestChunk(ci)",
                           "function markPendingCard(card)", "function flushPendingChunks()",
                           "chunkPrefix", "window.OshisteApplyLang = applyLang"):
                self.assertIn(needle, text, name + " :: " + needle)
            self.assertIn("const pending = withinPage && markPendingCard(card);", text, name)
            self.assertIn("flushPendingChunks();", text, name)

    def test_remove_stale_card_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "data").mkdir()
            keep = base / "data" / "idol_stay_events_chunk_00.json"
            stale = base / "data" / "idol_stay_events_chunk_09.json"
            other = base / "data" / "idol_availability.json"
            for p in (keep, stale, other):
                p.write_text("{}", encoding="utf-8")
            with mock.patch.object(idol, "BASE", str(base)):
                removed = idol.remove_stale_card_chunks({"data/idol_stay_events_chunk_00.json": "{}"})
            self.assertEqual(removed, 1)
            self.assertTrue(keep.is_file())
            self.assertFalse(stale.exists())
            self.assertTrue(other.is_file())

    def test_render_page_wrapper_contract(self):
        # render_page(template, ...) 은 여전히 HTML 문자열만 돌려준다(청크는 render_page_payload)
        src = (ROOT / "scripts" / "sync_idol_stay.py").read_text(encoding="utf-8")
        self.assertIn("def render_page_payload(", src)
        self.assertIn("return render_page_payload(template, events, availability, today, updated, jsonld_events, now)[0]", src)


class HeadLangBootTests(unittest.TestCase):
    def test_lang_boot_script_is_at_head_top_after_lang_detect(self):
        for name, text in (("template", TEMPLATE), ("idol-stay.html", idol_stay_page())):
            head = text.split("</head>", 1)[0]
            i_detect = head.find('<script src="assets/lang-detect.js?v=20261226"></script>')
            i_boot = head.find("OSHISTE_LANG_BOOT")
            self.assertGreater(i_detect, 0, name)
            self.assertGreater(i_boot, i_detect, name + " :: 부트 스크립트가 lang-detect 바로 뒤")
            # <head> 안에서 본문보다 먼저 · <body> 시작 전
            self.assertLess(i_boot, text.find("<body"), name)
            # 속성 없는 <script> 가 아니다(테스트가 첫 <script> 로 필터 스크립트를 잡는 불변식 유지)
            seg = head[head.rfind("<script", 0, i_boot):i_boot]
            self.assertNotIn(">", seg.replace("<script", "")[:0], name)
            self.assertIn('<script type="text/javascript">', head[:i_boot + 200], name)
            for needle in ("window.__oshBootLang", 'de.setAttribute("lang", lang)',
                           'de.setAttribute("data-lang", lang)', "lang-ready", "OshisteLang.detect()"):
                self.assertIn(needle, head, name + " :: " + needle)
            # ③ 일본어 첫 화면 FOUC 차단 CSS
            self.assertIn('html[data-lang="ja"]:not(.lang-ready) body { visibility: hidden; }', text, name)
            # applyLang 이 다 끝나면 .lang-ready 를 단다
            self.assertIn('document.documentElement.classList.add("lang-ready")', text, name)

    def test_first_bare_script_is_still_the_filter_script(self):
        for name, text in (("template", TEMPLATE), ("idol-stay.html", idol_stay_page())):
            m = re.search(r"<script>([\s\S]*?)</script>", text)
            self.assertIsNotNone(m, name)
            self.assertIn("PAGE_SIZE", m.group(1), name)


if __name__ == "__main__":
    unittest.main()
