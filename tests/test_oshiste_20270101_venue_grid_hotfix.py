"""2027-01-01 긴급 핫픽스(IMG_5609) — idol-stay 회장명이 한 글자씩 세로로 무너지던 버그 회귀 가드.

원인: `05bf52f1` 에서 모바일(≤599.98px) `.meta-item.venue-item .meta-val { flex: 1 1 0 }` 를 넣었는데,
`.meta-item` 은 flex-wrap: wrap 이고 라벨 `.meta-lbl { flex: 1 0 100% }` 이 첫 줄을 꽉 채운다.
flex-basis 0 인 회장 칸은 "폭 0" 이라 라벨과 같은 줄에 그대로 들어가 버리고(줄바꿈이 안 일어남),
그 줄의 남는 공간이 0 이라 flex-grow 도 0 → 회장명이 폭 0 칸 안에서 overflow-wrap:anywhere 로
한 글자씩 세로로 쌓였다(카드 높이 400px). 지도 칩만 다음 줄로 밀렸다.

수정: 회장 줄을 2열 그리드로 — 회장 칸(1열, minmax(0,1fr))은 남는 너비를 가득 쓰고 그 안에서만 줄바꿈,
지도/가이드 칩은 2열(오른쪽) 같은 줄. 아주 좁은 화면(≤359.98px)에서는 회장명만 12px·줄간격 1.3.

1) 정적 검사 — 템플릿·생성 페이지의 CSS 규칙 + 템플릿/생성 페이지 style 블록 동일성.
2) 실제 브라우저 검사(Playwright, 있을 때만) — 390×844 · 320×844, KO/JA 모든 `.venue-item` 카드에서
   회장 칸 폭 ≥ 100px · 높이 ≤ 60px(세로 1글자 폭발 0건), 지도 칩은 회장 칸 오른쪽 같은 줄.
   Playwright/브라우저가 없는 CI 에서는 건너뛴다(skip).
"""
import contextlib
import functools
import http.server
import re
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEMPLATE = (ROOT / "config/idol_stay_template.html").read_text(encoding="utf-8")
PAGE = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
VENUE = "渋谷duo MUSIC EXCHANGE"          # IMG_5609 의 문제 회장명(JA)
VENUE_KO = "시부야duo MUSIC EXCHANGE"      # 같은 카드의 KO 표시
MAX_VENUE_HEIGHT = 60.0                    # 세로 1글자 폭발(≈400px) 가드
MIN_VENUE_WIDTH = 100.0


def style_block(html: str) -> str:
    return re.search(r"<style[^>]*>(.*?)</style>", html, re.S).group(1)


def css_rule(css: str, selector: str) -> str:
    """첫 번째 `selector { ... }` 규칙 본문(없으면 빈 문자열). 괄호 안 내용은 무시하는 단순 매치."""
    m = re.search(r"(?:^|\n)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return m.group(1) if m else ""


def compact(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


class VenueGridCssTests(unittest.TestCase):
    """정적 가드 — 템플릿과 생성 페이지가 같은 그리드 규칙을 갖는다(자동싱크가 되돌리지 못하게)."""

    def test_style_blocks_identical(self):
        self.assertEqual(style_block(TEMPLATE), style_block(PAGE),
                         "config/idol_stay_template.html 과 idol-stay.html 의 <style> 이 달라졌다")

    def test_venue_item_is_two_column_grid_not_basis_zero(self):
        for name, css in (("template", style_block(TEMPLATE)), ("page", style_block(PAGE))):
            with self.subTest(name=name):
                # 다시 `flex: 1 1 0` 으로 돌아가면 회장 칸이 폭 0 으로 무너진다(IMG_5609).
                self.assertNotRegex(css, r"venue-item[^{}]*\{[^}]*flex:\s*1\s+1\s+0\s*;")
                item = compact(css_rule(css, ".meta-item.venue-item"))
                self.assertIn("display: grid", item)
                self.assertRegex(item, r"grid-template-columns:\s*minmax\(0,\s*1fr\)\s+auto")
                self.assertIn("column-gap", item)
                lbl = compact(css_rule(css, ".meta-item.venue-item .meta-lbl"))
                self.assertRegex(lbl, r"grid-column:\s*1\s*/\s*-1")
                val = compact(css_rule(css, ".meta-item.venue-item .meta-val"))
                self.assertIn("grid-column: 1", val)
                self.assertIn("grid-row: 2", val)
                self.assertIn("min-width: 0", val)
                chips = compact(css_rule(
                    css, ".meta-item.venue-item > .venue-map-link.meta-map, .meta-item.venue-item > .venue-guide-link.meta-map"))
                self.assertIn("justify-self: end", chips)
                self.assertIn("grid-row: 2", chips)
                self.assertIn("margin-left: 0", chips)

    def test_narrow_screen_venue_font_rule(self):
        # ≤389.98px 전용 — 좁은 폰에서 긴 회장명이 3줄로 부풀지 않게 회장명 12px(JA 11px)·줄간격 1.3, 칩 9px
        css = style_block(TEMPLATE)
        m = re.search(r"@media \(max-width: 389\.98px\)\s*\{(.*?)\n    \}", css, re.S)
        self.assertIsNotNone(m, "max-width: 389.98px 미디어 쿼리 없음")
        rule = compact(m.group(1))
        self.assertIn(".meta-item.venue-item .meta-val { font-size: 12px; line-height: 1.3; }", rule)
        self.assertIn("column-gap: 4px", rule)
        self.assertIn("font-size: 9px; padding: 2px 6px", rule)
        # JA 지도 칩(`🗺️ Googleマップ`)은 KO `📍 지도` 보다 넓어 회장명을 한 단계 더 줄인다
        self.assertIn('html[data-lang="ja"] .meta-item.venue-item .meta-val { font-size: 11px; }', rule)

    def test_venue_grid_rule_lives_in_mobile_block(self):
        # 데스크톱 규칙은 그대로 두고 모바일(≤599.98px) 블록 안에서만 바뀐다.
        css = style_block(TEMPLATE)
        mobile = css[css.index("@media (max-width: 599.98px)"):]
        mobile = mobile[:mobile.index("@media (min-width: 900px)")]
        self.assertIn(".meta-item.venue-item { display: grid;", mobile)
        # 그리드보다 먼저 나오는 공통 flex 규칙(라벨 100% 등)은 그대로 유지된다
        self.assertIn(".meta-item .meta-lbl { flex: 1 0 100%; }", mobile)
        self.assertIn(".meta-item .meta-val { flex: 1 1 auto; min-width: 0; }", mobile)


def _serve_repo():
    class _Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):  # noqa: D401 - 조용히
            pass

    handler = functools.partial(_Quiet, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


MEASURE_JS = r"""
() => {
  const rows = [];
  document.querySelectorAll('.meta-item.venue-item').forEach((it) => {
    const v = it.querySelector('.meta-val');
    if (!v) return;
    const chips = Array.from(it.querySelectorAll('.venue-map-link, .venue-guide-link'));
    const r = it.getBoundingClientRect();
    const vr = v.getBoundingClientRect();
    const cs = getComputedStyle(v);
    const lineH = parseFloat(cs.lineHeight) || vr.height || 1;
    rows.push({
      text: (v.textContent || '').trim(),
      itemW: r.width, itemH: r.height, itemTop: r.top, itemRight: r.right,
      valW: vr.width, valH: vr.height, valRight: vr.right, valTop: vr.top,
      lineH: lineH, fs: parseFloat(cs.fontSize),
      lines: Math.round(vr.height / lineH),
      overflow: it.scrollWidth > it.clientWidth + 1,
      chips: chips.map(c => { const cr = c.getBoundingClientRect(); return {w: cr.width, h: cr.height, x: cr.x, right: cr.right, top: cr.top, bottom: cr.bottom}; })
    });
  });
  const de = document.documentElement;
  return {rows: rows, docOverflow: de.scrollWidth - de.clientWidth, vw: de.clientWidth};
}
"""


class VenueLayoutBrowserTests(unittest.TestCase):
    """실제 브라우저(Chromium) 레이아웃 가드 — 390×844 · 320×844, KO/JA 전 카드."""

    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
        except Exception as exc:  # Playwright 없는 CI
            raise unittest.SkipTest(f"playwright 없음: {exc}")
        cls.pw_mod = sys.modules["playwright.sync_api"]
        cls.httpd = _serve_repo()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.results = {}
        try:
            cls._run_all()
        finally:
            cls.httpd.shutdown()
            cls.httpd.server_close()

    @classmethod
    def _run_all(cls):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except Exception as exc:
                raise unittest.SkipTest(f"chromium 실행 불가: {str(exc).splitlines()[0][:160]}")
            try:
                for width in (390, 320):
                    for lang in ("ko", "ja"):
                        ctx = browser.new_context(viewport={"width": width, "height": 844},
                                                  device_scale_factor=2, is_mobile=True, has_touch=True)
                        page = ctx.new_page()
                        url = cls.base + "/idol-stay.html" + ("?lang=ja" if lang == "ja" else "")
                        page.goto(url, wait_until="load", timeout=60000)
                        page.wait_for_selector(".meta-item.venue-item", timeout=30000)
                        page.wait_for_timeout(400)
                        res = page.evaluate(MEASURE_JS)
                        res["langAttr"] = page.evaluate("document.documentElement.getAttribute('data-lang')")
                        cls.results[(width, lang)] = res
                        ctx.close()
            finally:
                browser.close()

    def test_all_venue_cards_horizontal(self):
        self.assertTrue(self.results, "측정 결과 없음")
        for (width, lang), res in sorted(self.results.items()):
            rows = res["rows"]
            self.assertGreater(len(rows), 0, f"{width}px {lang}: venue-item 카드 0개")
            self.assertEqual(res["docOverflow"], 0, f"{width}px {lang}: 가로 스크롤 발생")
            for row in rows:
                with self.subTest(width=width, lang=lang, venue=row["text"][:24]):
                    # 1) 회장 칸이 세로 1글자로 무너지지 않는다
                    self.assertGreaterEqual(row["itemW"], MIN_VENUE_WIDTH)
                    self.assertGreaterEqual(row["valW"], MIN_VENUE_WIDTH)
                    self.assertLessEqual(row["itemH"], MAX_VENUE_HEIGHT,
                                         f"venue-item 높이 {row['itemH']:.1f}px > {MAX_VENUE_HEIGHT}")
                    self.assertLessEqual(row["valH"], MAX_VENUE_HEIGHT,
                                         f"venue-val 높이 {row['valH']:.1f}px > {MAX_VENUE_HEIGHT}")
                    # 세로 1글자 폭발이면 줄 수가 글자 수만큼(20줄+) 나온다. 최대 3줄(아주 좁은 320px JA 2칩 카드)까지 허용.
                    self.assertLessEqual(row["lines"], 3, f"회장명이 {row['lines']}줄")
                    # 글자 크기는 그대로 — 칸 폭이 좁다고 글자가 1글자 폭으로 쪼그려들지 않았는지(회장명 최소 50px)
                    self.assertGreaterEqual(row["valW"], 50.0)
                    self.assertGreaterEqual(row["fs"], 11.0)
                    self.assertFalse(row["overflow"], "venue-item 가로 넘침")
                    # 2) 지도/가이드 칩은 회장 칸 오른쪽 같은 줄에 있고, 회장 칸과 겹치지 않는다
                    for chip in row["chips"]:
                        self.assertGreaterEqual(chip["w"], 30, "칩이 찌그러짐")
                        self.assertGreaterEqual(chip["x"] + 0.5, row["valRight"],
                                                f"칩이 회장 칸과 겹침 (chip.x={chip['x']:.1f} < val.right={row['valRight']:.1f})")
                        self.assertLessEqual(chip["right"], row["itemRight"] + 0.5)
                        self.assertGreaterEqual(chip["top"] + 0.5, row["itemTop"])

    def test_imgs5609_card_is_one_line_with_map_chip_on_right(self):
        # 세나님 캡처(IMG_5609)의 카드: 390px JA → `渋谷duo MUSIC EXCHANGE` 가 가로 1줄, 지도 칩은 오른쪽 같은 줄
        for (width, lang), res in self.results.items():
            want = VENUE if lang == "ja" else VENUE_KO
            hits = [r for r in res["rows"] if r["text"] == want]
            if width != 390:
                continue
            with self.subTest(width=width, lang=lang):
                self.assertTrue(hits, f"'{want}' 카드 없음")
                for row in hits:
                    self.assertEqual(row["lines"], 1, f"{want}: {row['lines']}줄")
                    self.assertGreaterEqual(row["valW"], 200)
                    for chip in row["chips"]:
                        self.assertGreaterEqual(chip["x"], row["valRight"])
                    self.assertEqual(res["docOverflow"], 0, "가로 스크롤 발생")


if __name__ == "__main__":
    unittest.main()
