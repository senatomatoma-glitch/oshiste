"""Offline checks for 오시스테 2순위 체류·바이럴 기능.

- 💗 내 오시(최애 팀) 바 · oshi:v1 · team-card.js 오시 등록 토글
- 🔗 planner.html 원정 일정 링크 공유 (#share=해시, 서버 저장 0)
- ☆ 찜 토글(top.html → fav:<id> 공유)

No network, no Sheets, no iCal. Only repository files.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML (테스트 헬퍼)
    from _oshiste_page import full_idol_stay_html as _full_page
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import full_idol_stay_html as _full_page

HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


class OshiBarTests(unittest.TestCase):
    def setUp(self):
        self.tpl = read("config/idol_stay_template.html")
        self.page = read("idol-stay.html")
        self.team_js = read("assets/team-card.js")
        self.team_css = read("assets/team-card.css")

    def test_oshi_bar_markup_and_wiring_in_template_and_page(self):
        for name, text in (("template", self.tpl), ("idol-stay.html", self.page)):
            for needle in (
                '<section class="oshi-bar" id="oshi-bar" aria-label="내 오시" data-aria-ko="내 오시" data-aria-ja="推し" hidden>',
                'id="oshi-chips"', 'id="oshi-add-btn"',
                'data-ko="💗 내 오시" data-ja="💗 推し"',
                'data-ko="+ 오시 추가" data-ja="+ 推し追加"',
                'const OSHI_KEY = "oshi:v1";',
                'function normTeam(text)', 'function readOshiList()', 'function writeOshiList(list)',
                'function oshiNextLabelFrom(events, todayStr, ja)',
                'function renderOshiBar()',
                'data-oshi-team', 'data-oshi-remove',
                'oshiste:oshi-change',
                'if (activeOshi && !(CARD_TEAM_KEYS.get(card) && CARD_TEAM_KEYS.get(card).has(activeOshi))) return false;',
                'if (typeof renderOshiBar === "function") renderOshiBar();',
                '/* OSHISTE_OSHI_BAR', '/* /OSHISTE_OSHI_BAR */',
            ):
                self.assertIn(needle, text, (name, needle))
            # 0팀이면 깔끔히 숨김 — hidden 속성과 CSS hidden 강제
            self.assertIn(".oshi-bar[hidden] { display: none !important; }", text, name)
            # 390px 줄바꿈 — flex-wrap과 최소 너비 0
            self.assertIn(".oshi-chips { display: flex; flex-wrap: wrap;", text, name)
            self.assertIn(".oshi-bar { display: flex; flex-wrap: wrap;", text, name)
        # 오시 바는 필터(.controls) 위에 있다
        self.assertLess(self.tpl.index('id="oshi-bar"'), self.tpl.index('<section class="controls"'))
        self.assertLess(self.page.index('id="oshi-bar"'), self.page.index('<section class="controls"'))

    def test_template_and_page_oshi_blocks_are_identical(self):
        def grab(s, a, b):
            i = s.index(a)
            j = s.index(b, i)
            return s[i:j]
        for a, b in (
            ("    /* OSHISTE_OSHI_BAR", "    /* /OSHISTE_OSHI_BAR */"),
            ('    <section class="oshi-bar"', '    <section class="controls"'),
            ("    // OSHISTE_OSHI_BAR —", "    function syncFavToggle"),
            ("    {\n      const oshiBar =", "    function currentLang"),
        ):
            self.assertEqual(grab(self.tpl, a, b), grab(self.page, a, b), a[:40])

    def test_team_card_oshi_toggle_and_language_purity(self):
        for needle in (
            'var OSHI_KEY = "oshi:v1";',
            'oshiAdd: "💗 오시 등록"', 'oshiOn: "💗 오시 중"',
            'oshiAdd: "💗 推し登録"', 'oshiOn: "💗 推し中"',
            "function makeOshiToggle(team, name)",
            'btn.setAttribute("data-oshi-team", key);',
            'btn.setAttribute("aria-pressed", on ? "true" : "false");',
            'document.dispatchEvent(new CustomEvent("oshiste:oshi-change"',
            "toggleOshi: toggleOshiKey",
        ):
            self.assertIn(needle, self.team_js, needle)
        ko_block = self.team_js.split("ko: {", 1)[1].split("ja: {", 1)[0]
        ja_block = self.team_js.split("ja: {", 1)[1]
        ko_vals = re.findall(r'oshi(?:Add|On): "([^"]+)"', ko_block)
        ja_vals = re.findall(r'oshi(?:Add|On): "([^"]+)"', ja_block)
        self.assertEqual(len(ko_vals), 2)
        self.assertEqual(len(ja_vals), 2)
        for v in ko_vals:
            self.assertFalse(JA.search(v), v)
        for v in ja_vals:
            self.assertFalse(HANGUL.search(v), v)
        for needle in (".tc-oshi-btn", ".tc-oshi-btn.on"):
            self.assertIn(needle, self.team_css, needle)

    def test_oshi_teamkey_matches_python_norm_name(self):
        for name in ("Mrs. GREEN APPLE", "宇宙∞プラネクシア", "W.ダブルヴィー", "Chance Movement", "みありー"):
            self.assertEqual(idol._norm_name(name), {
                "Mrs. GREEN APPLE": "mrsgreenapple",
                "宇宙∞プラネクシア": "宇宙プラネクシア",
                "W.ダブルヴィー": "wダブルヴィー",
                "Chance Movement": "chancemovement",
                "みありー": "みありー",
            }[name])

    def test_oshi_bar_strings_are_language_clean(self):
        for text, bad, label in (
            ("예정 없음", JA, "ko no-event"),
            ("진행 중", JA, "ko ongoing"),
            ("예정 없음", JA, "ko"),
            ("予定なし", HANGUL, "ja no-event"),
            ("開催中", HANGUL, "ja ongoing"),
            ("💗 내 오시", JA, "ko title"),
            ("+ 오시 추가", JA, "ko add"),
            ("💗 推し", HANGUL, "ja title"),
            ("+ 推し追加", HANGUL, "ja add"),
        ):
            self.assertFalse(bad.search(text), (label, text))


class PlannerShareTests(unittest.TestCase):
    def setUp(self):
        self.html = read("planner.html")
        self.js = read("assets/planner.js")
        self.css = read("assets/planner.css")

    def test_share_ui_regions_and_pairs(self):
        for needle in (
            'id="share-copy"', 'id="share-x"', 'id="share-banner"', 'id="share-banner-meta"',
            'id="share-add-btn"', 'id="toast"',
            'class="share-bar" id="share-bar"',
            'data-ko="🔗 내 원정 링크 복사" data-ja="🔗 参戦予定をシェア"',
            'data-ko="𝕏 공유" data-ja="𝕏 シェア"',
            'data-ko="공유받은 원정 일정" data-ja="共有された参戦予定"',
            'data-ko="내 플래너에 추가하기" data-ja="マイプランナーに追加する"',
        ):
            self.assertIn(needle, self.html, needle)
        # 공유 받은 배너는 초기 숨김
        self.assertRegex(self.html, r'<section id="share-banner" class="share-banner" hidden')
        # 공유 배너는 main 바깥(위)에 있어 빈 미리보기에서도 보인다
        self.assertLess(self.html.index('id="share-banner"'), self.html.index('<main id="planner-app"'))

    def test_share_logic_is_local_only(self):
        for needle in (
            'var SHARE_MAX = 30;',
            'function sanitizeShareIds(list)', 'function parseShareHash(hash)',
            'function buildShareHash(ids)', 'function buildShareUrl(base, ids)',
            'function buildTweetIntent(text, url)', 'function shareIdsToAdd(existing, shared)',
            'function copyShareLink()', 'function addSharedToPlanner()',
            'state.shared = hashIds.length > 0;',
            'localStorage.setItem("fav:" + id, "1")',
            'history.replaceState(null, "", location.pathname + location.search)',
            'window.addEventListener("hashchange"',
            'https://twitter.com/intent/tweet?text=',
        ):
            self.assertIn(needle, self.js, needle)
        # 기존 찜은 삭제하지 않고 병합만 한다 — 추가 함수 안에 removeItem 이 없다
        add_fn = self.js[self.js.index("function addSharedToPlanner()"):self.js.index("function renderOverlapBanner()")]
        self.assertIn('localStorage.setItem("fav:" + id, "1")', add_fn)
        self.assertNotIn("removeItem", add_fn)
        # 보기 전용 — 공유 미리보기에서 체크리스트·일괄 저장을 숨기고 찜 해제 버튼을 뺀다
        self.assertIn('if (chkCard) chkCard.hidden = state.shared;', self.js)
        self.assertIn('if (expCard) expCard.hidden = state.shared;', self.js)
        self.assertIn("if (!state.shared) html += '<button class=\"btn-mini unfav\"", self.js)
        self.assertNotIn("sena-office", self.html + self.js)
        self.assertNotIn("miniapp/", self.html + self.js)

    def test_share_css_regions(self):
        for cls in (".share-bar", ".share-btn", ".share-btn.primary", ".share-btn.x",
                    ".share-banner", ".share-banner[hidden]", ".share-add-btn", ".toast"):
            self.assertIn(cls, self.css, cls)

    def test_share_strings_are_language_clean_in_js(self):
        ko_block = self.js.split("ko: {", 1)[1].split("ja: {", 1)[0]
        ja_block = self.js.split("ja: {", 1)[1].split("  };", 1)[0]
        ko_vals = re.findall(r'(share\w+): "([^"]+)"', ko_block)
        ja_vals = re.findall(r'(share\w+): "([^"]+)"', ja_block)
        ko_keys = {k for k, _ in ko_vals}
        ja_keys = {k for k, _ in ja_vals}
        self.assertEqual(ko_keys, ja_keys)
        self.assertIn("shareCopy", ko_keys)
        self.assertIn("shareBannerTitle", ko_keys)
        for _, v in ko_vals:
            self.assertFalse(JA.search(v), v)
        for _, v in ja_vals:
            self.assertFalse(HANGUL.search(v), v)


class TopFavTests(unittest.TestCase):
    def setUp(self):
        self.html = read("top.html")
        self.js = read("assets/top.js")
        self.css = read("assets/top.css")

    def test_top_ui_has_fav_toggle_and_planner_link(self):
        for needle in (
            'data-ko="🗓️ 내 원정 보기" data-ja="🗓️ 参戦予定を見る"',
            'class="hero-board planner" href="planner.html"',
        ):
            self.assertIn(needle, self.html, needle)
        for needle in (
            'var FAV_PREFIX = "fav:";',
            'function favIdsForEvent(ev)', 'function favKey(id)', 'function favStateForIds(ids)',
            'function updateFavUi()', 'function toggleFavByEventId(eid)',
            'data-fav-toggle', 'fav-btn', 'aria-pressed',
            'writeFavId(id, next)', 'localStorage.setItem(favKey(id), "1")',
        ):
            self.assertIn(needle, self.js, needle)
        for cls in (".fav-btn", '.fav-btn[aria-pressed="true"]', ".top-card.faved", ".hero-board.planner"):
            self.assertIn(cls, self.css, cls)
        # 응원 버튼 옆에 나란히 — 응원/찜 둘 다 같은 줄에 들어가게 flex 조정
        self.assertIn(".cheer-btn { flex: 1 1 auto; }", self.css)

    def test_top_fav_strings_are_language_clean(self):
        ko_block = self.js.split("ko: {", 1)[1].split("ja: {", 1)[0]
        ja_block = self.js.split("ja: {", 1)[1]
        ko_vals = re.findall(r'(fav\w*): "([^"]+)"', ko_block)
        ja_vals = re.findall(r'(fav\w*): "([^"]+)"', ja_block)
        self.assertTrue(ko_vals and ja_vals)
        self.assertEqual({k for k, _ in ko_vals}, {k for k, _ in ja_vals})
        for _, v in ko_vals:
            self.assertFalse(JA.search(v), v)
        for _, v in ja_vals:
            self.assertFalse(HANGUL.search(v), v)
        self.assertIn('fav: "☆ 찜"', self.js)
        self.assertIn('fav: "☆ 保存"', self.js)

    def test_top10_fav_ids_exist_in_planner_and_idol_stay(self):
        top_doc = json.loads(read("data/oshiste_top10.json"))
        planner_ids = {e["id"] for e in json.loads(read("data/idol_planner_events.json"))["events"]}
        page = _full_page()  # ① 인라인 40장 + 지연 로딩 청크 카드 전체
        card_ids = set(re.findall(r'<article class="ticket[^"]*" data-id="([^"]*)"', page))
        for ev in top_doc["events"]:
            ids = [d["eventId"] for d in (ev.get("dates") or []) if d.get("eventId")]
            if ev.get("eventId") and ev["eventId"] not in ids:
                ids.append(ev["eventId"])
            self.assertTrue(ids, ev["eventId"])
            for eid in ids:
                self.assertIn(eid, planner_ids, eid)
                self.assertIn(eid, card_ids, eid)

    def test_new_top_strings_are_clean(self):
        # 상단 링크 라벨 KO/JA 쌍
        self.assertIn('data-ko="🗓️ 내 원정 보기" data-ja="🗓️ 参戦予定を見る"', self.html)
        note = re.search(r'<p class="note" data-ko="([^"]+)" data-ja="([^"]+)"', self.html)
        self.assertIsNotNone(note)
        self.assertFalse(JA.search(note.group(1)))
        self.assertFalse(HANGUL.search(note.group(2)))


class PublicSafetyTests(unittest.TestCase):
    def test_all_changed_files_pass_public_safety_guard(self):
        for name in ("config/idol_stay_template.html", "idol-stay.html",
                     "assets/team-card.js", "assets/team-card.css",
                     "planner.html", "assets/planner.js",
                     "assets/top.js", "assets/top.css", "top.html"):
            self.assertEqual(idol.public_safety_violations(read(name)), [], name)


if __name__ == "__main__":
    unittest.main()
