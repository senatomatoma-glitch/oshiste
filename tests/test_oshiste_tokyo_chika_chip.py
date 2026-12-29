"""⚡ 오늘의 도쿄 지하 원탭 칩 + 모바일 필터 2줄 정렬 회귀 검증.

- config/idol_stay_template.html · idol-stay.html 둘 다에
  「⚡ 오늘의 도쿄 지하 / ⚡ 今日の東京・地下アイドル」(pill-preset-tokyo-chika-today) 와
  cat=chika & region=tokyo & quick=today 3조건 1탭 적용·해제 코드가 있다.
- 딥링크 ?cat=chika&region=tokyo&quick=today&lang=ja 는 applyQueryFilters → syncPresetChip 흐름으로 활성 표시.
- 모바일 390px: 윗줄 프리셋 2개(pill-presets), 아랫줄 드롭다운 4개(地域·形式·時期·詳細)가 한 줄.
- 기존 기능(청크 경량화·𝕏 공유·airbnb.jp·D-Day)은 그대로.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TokyoChikaChipTests(unittest.TestCase):
    def test_tokyo_chip_exists_in_template_and_page(self):
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            text = read(name)
            self.assertEqual(text.count('id="pill-preset-tokyo-chika-today"'), 1, name)
            self.assertEqual(text.count('id="pill-preset-osaka-chika-today"'), 1, name)
            self.assertIn('data-ko="⚡ 오늘의 도쿄 지하" data-ja="⚡ 今日の東京・地下アイドル"', text, name)
            self.assertIn('data-ko="⚡ 오늘의 오사카 지하" data-ja="⚡ 今日の大阪・地下アイドル"', text, name)
            self.assertIn('id="pill-presets"', text, name)
            # JS: 도쿄 = cat=chika · region=tokyo · quick=today, 상호 배타 전환
            self.assertIn("function presetChipActive(region)", text, name)
            self.assertIn('presetChipActive(pair[1])', text, name)
            self.assertIn('applyPresetChip("tokyo")', text, name)
            self.assertIn('applyPresetChip("osaka")', text, name)
            self.assertIn('activeCat = off ? "all" : "chika"', text, name)
            self.assertIn('activeRegion = off ? "all" : "osaka"', text, name)
            self.assertIn('activeRegion = off ? "all" : region', text, name)
            self.assertIn('activeQuick = off ? "" : "today"', text, name)
            # 딥링크 쿼리(region=tokyo) → 초기 동기화에서 칩 표시까지
            self.assertIn('/^(all|osaka|kobe|tokyo|other|korea)$/', text, name)
            self.assertIn("syncPresetChip();", text, name)

    def test_filter_two_row_layout_markup_and_css(self):
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            text = read(name)
            presets = text.index('id="pill-presets"')
            block = text[presets:text.index("</div>", presets)]
            self.assertIn("pill-preset-osaka-chika-today", block, name)
            self.assertIn("pill-preset-tokyo-chika-today", block, name)
            self.assertNotIn("pill-region", block, name)
            # 드롭다운 4개는 pill-dropdowns 래퍼 안 — 통째로 한 줄(nowrap)
            dropdowns = text.index('id="pill-dropdowns"')
            drop_block = text[dropdowns:text.index("</nav>", dropdowns)]
            for pid in ("pill-region", "pill-format", "pill-month", "pill-more"):
                self.assertIn('id="%s"' % pid, drop_block, name)
            # 아랫줄 드롭다운 순서 地域 → 形式 → 時期 → 詳細 (프리셋 그룹 뒤)
            idx = [text.index('id="%s"' % i) for i in ("pill-preset-tokyo-chika-today", "pill-dropdowns", "pill-region", "pill-format", "pill-month", "pill-more")]
            self.assertEqual(idx, sorted(idx), name)
            # 詳細(more)만 따로 떨어지지 않게 모바일에서는 2줄 고정 — 윗줄 프리셋, 아랫줄 드롭다운 nowrap
            self.assertIn(".pill-row { display: flex; flex-direction: column; align-items: stretch; gap: 6px; min-width: 0; }", text, name)
            self.assertIn(".pill-presets { display: flex; align-items: center; gap: 6px; min-width: 0; }", text, name)
            self.assertIn(".pill-presets .pill.preset { flex: 1 1 0; min-width: 0; justify-content: center; padding: 0 8px; }", text, name)
            self.assertIn(".pill-dropdowns { display: flex; align-items: center; gap: 3px; flex-wrap: nowrap; min-width: 0; }", text, name)
            self.assertIn(".pill.more { margin-left: 0; flex: 1 1 auto; justify-content: center; }", text, name)
            self.assertIn(".pill-row .pill { flex: 1 1 auto; justify-content: center; min-width: 0; }", text, name)
            # 데스크톱(≥900px)은 한 줄 필 바로 복귀
            desktop = text[text.index("@media (min-width: 900px) {"):]
            self.assertIn(".pill-row { flex-direction: row; align-items: center; gap: 3px; }", desktop, name)
            self.assertIn(".pill-presets { flex: 0 1 auto; }", desktop, name)
            self.assertIn(".pill-row .pill.more { margin-left: auto; flex: 0 0 auto; }", desktop, name)

    def test_phase2_features_still_present(self):
        tpl = read("config/idol_stay_template.html")
        page = read("idol-stay.html")
        # 경량화 예산(2.4MB급)과 핵심 표식 유지
        # 2026-12-29 라운드10: 604adc0 라인업 절단 확장으로 포털 이벤트가 늘어 2,708,014→2,710,786바이트 — 예산을 3.0MB 로 조정.
        self.assertLess(len(page.encode("utf-8")), 3_000_000)
        self.assertEqual(len(re.findall(r'<article class="ticket', page)), 40)
        for needle in ("share-btn", "airbnb.jp", "refreshCountdown", "refreshDday", ".pill.preset.on"):
            self.assertIn(needle, page, needle)
        self.assertIn("INLINE_CARD_LIMIT = 40", read("scripts/sync_idol_stay.py"))
        self.assertIn("lang-ready", tpl)


if __name__ == "__main__":
    unittest.main()
