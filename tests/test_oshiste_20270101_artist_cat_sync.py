# -*- coding: utf-8 -*-
"""오시스테 — 2027-01-01 긴급 수리: 아티스트 공연이 地下アイドル 탭(data-cat="chika")에 섞이던 버그 회귀 가드.

세나님 캡처(IMG_5611·5612): `https://oshiste.com/idol-stay.html` 에서 `地下アイドル` 탭을 골랐는데도
`HIROMI`(上原ひろみ · portal-idol-ba5e06d0fc) 같은 `アーティスト` 카드가 그대로 보였다.

근본 원인:
  · 포털 자동 수집(`_portal_to_event`)이 모든 공연을 cat="chika" 로 만든다.
  · 팀 DB 에서 target_type/category 가 artist 로 정정된 공연(출연진 전원 비아이돌 아티스트)도
    cat 은 "chika" 그대로 남아, 地下アイドル 필터(cat === "chika")에 걸렸다.

수리:
  · `sync_idol_stay.apply_artist_cat(events)` — 출연진 전부가 비아이돌 아티스트(teamAttrs.targets 에
    artist 만 / categories 에 underground·major 없음)인 cat="chika" 공연을 cat="artist" 로 바로잡는다.
  · 합동 공연(진짜 地下アイドル + artist)은 targets 에 "idol" 이 남아 chika 유지(오탐 방지).
  · 初音ミク(버추얼 싱어)는 category 만 artist 이고 target_type 이 idol 기본값으로 남아 있던 것을 artist 로 맞췄다.

가드:
  1) 렌더링된 모든 카드(인라인 + 청크)에서 data-cat="chika" 이면서
     · data-target 이 단독 "artist" 이거나 · data-category 가 단독 "artist" 인 카드가 0건.
  2) 인라인 카드 색인(#idol-card-index) 행도 같은 규칙을 만족.
  3) HIROMI 카드(있으면)는 data-cat="artist" · cat-pill "아티스트" — 地下アイドル 필터에 안 보이고
     アーティスト 필터에만 보인다(필터 함수 catMatches 와 같은 판정).
  4) 단위 테스트: 단독 artist → artist · character|artist → artist · idol|artist 합동 → chika 유지.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

try:  # ① 경량화: idol-stay.html + 지연 로딩 카드 청크를 이어 붙인 전체 카드 HTML
    from _oshiste_page import card_chunk_docs, card_index, idol_stay_page
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests._oshiste_page import card_chunk_docs, card_index, idol_stay_page

ARTICLE_RE = re.compile(r'<article\b[^>]*\bdata-id="[^"]+"[^>]*>')
CARD_RE = re.compile(r'<article\b[^>]*\bdata-id="[^"]+"[^>]*>[\s\S]*?</article>')
ATTR_RE = re.compile(r'data-([a-z0-9-]+)="([^"]*)"')
HIROMI_ID = "portal-idol-ba5e06d0fc"


def _attrs(tag: str) -> dict:
    return dict(ATTR_RE.findall(tag))


def _all_cards() -> list:
    """인라인 카드(첫 40장) + 청크 카드 article 태그 전부."""
    tags = ARTICLE_RE.findall(idol_stay_page())
    for doc in card_chunk_docs():
        for html in doc.get("html") or []:
            tags.extend(ARTICLE_RE.findall(html))
    return tags


def _all_card_html() -> list:
    """인라인 + 청크의 카드 article 전체 HTML(여는 태그 ~ </article>)."""
    cards = CARD_RE.findall(idol_stay_page())
    for doc in card_chunk_docs():
        for html in doc.get("html") or []:
            cards.extend(CARD_RE.findall(html))
    return cards


def _cat_matches(attrs: dict, value: str) -> bool:
    """config/idol_stay_template.html 의 catMatches() 와 같은 판정(2027-01-01 기준)."""
    if not value or value == "all":
        return True
    target = attrs.get("target") or "idol"
    if value == "artist":
        return target == "artist"
    if value == "character":
        return target == "character"
    if value == "oshi":
        return attrs.get("cat") == "oshi" and target != "artist" and target != "character"
    return attrs.get("cat") == value


class ArtistCatRuleUnitTests(unittest.TestCase):
    """apply_artist_cat 규칙 — 비아이돌 아티스트만 artist, 합동 공연은 chika 유지."""

    def _ev(self, targets, categories, cat="chika"):
        return {"id": "x", "cat": cat, "catLabel": idol.CAT_LABEL.get(cat, cat),
                "teamAttrs": {"genders": [], "genres": [], "targets": targets, "categories": categories}}

    def test_solo_artist_becomes_artist(self):
        ev = self._ev(["artist"], ["artist"])
        self.assertEqual(idol.apply_artist_cat([ev]), 1)
        self.assertEqual(ev["cat"], "artist")
        self.assertEqual(ev["catLabel"], "아티스트")

    def test_artist_with_no_category_becomes_artist(self):
        ev = self._ev(["artist"], [])
        self.assertEqual(idol.apply_artist_cat([ev]), 1)
        self.assertEqual(ev["cat"], "artist")

    def test_character_artist_becomes_artist(self):
        ev = self._ev(["character", "artist"], ["artist"])
        self.assertEqual(idol.apply_artist_cat([ev]), 1)
        self.assertEqual(ev["cat"], "artist")

    def test_mixed_idol_and_artist_stays_chika(self):
        ev = self._ev(["idol", "artist"], ["underground", "artist"])
        self.assertEqual(idol.apply_artist_cat([ev]), 0)
        self.assertEqual(ev["cat"], "chika")
        self.assertEqual(ev["catLabel"], "지하아이돌")

    def test_plain_idol_stays_chika(self):
        ev = self._ev(["idol"], ["underground"])
        self.assertEqual(idol.apply_artist_cat([ev]), 0)
        self.assertEqual(ev["cat"], "chika")

    def test_non_chika_categories_untouched(self):
        for cat in ("oshi", "kpop", "jidol"):
            ev = self._ev(["artist"], ["artist"], cat=cat)
            self.assertEqual(idol.apply_artist_cat([ev]), 0)
            self.assertEqual(ev["cat"], cat)

    def test_default_target_only_idol_is_not_promoted(self):
        # teamAttrs 가 비어 기본값 ["idol"] 인 카드는 artist 로 올리지 않는다.
        ev = {"id": "x", "cat": "chika", "catLabel": "지하아이돌",
              "teamAttrs": {"targets": ["idol"], "categories": []}}
        self.assertEqual(idol.apply_artist_cat([ev]), 0)
        self.assertEqual(ev["cat"], "chika")

    def test_cat_label_has_artist(self):
        self.assertEqual(idol.CAT_LABEL.get("artist"), "아티스트")
        self.assertEqual(idol._PLANNER_CAT_KO.get("artist"), "아티스트")
        self.assertEqual(idol._PLANNER_CAT_JA.get("artist"), "アーティスト")


class ArtistCatRenderedDataTests(unittest.TestCase):
    """렌더링된 카드 · 청크 · 카드 색인 가드."""

    def setUp(self):
        self.tags = _all_cards()
        self.rows = [(_attrs(t), t) for t in self.tags]

    def test_cards_exist(self):
        self.assertGreater(len(self.rows), 100)

    def test_no_solo_artist_card_under_chika(self):
        bad = []
        for a, _ in self.rows:
            if a.get("cat") != "chika":
                continue
            if a.get("target") == "artist" or a.get("category") == "artist":
                bad.append((a.get("id"), a.get("target"), a.get("category")))
        self.assertEqual(bad, [], "단독 artist 카드가 data-cat=\"chika\" 로 남아 있음: %r" % (bad[:10],))

    def test_no_artist_idol_flag_combination_left(self):
        # data-cat="chika" 인데 target/category 가 artist 로만 이뤄진 카드 0건(위와 같은 규칙의 색인 버전).
        bad = []
        for a, _ in self.rows:
            if a.get("cat") != "chika":
                continue
            targets = set((a.get("target") or "").split("|")) - {""}
            cats = set((a.get("category") or "").split("|")) - {""}
            if targets and targets <= {"artist", "character"} and "artist" in (targets | cats) \
                    and not (cats & {"underground", "major"}):
                bad.append((a.get("id"), a.get("target"), a.get("category")))
        self.assertEqual(bad, [], bad[:10])

    def test_artist_category_cards_exist(self):
        # 수리가 실제로 반영됐는지(공허한 0건이 아닌지) — artist cat 카드가 존재한다.
        self.assertTrue(any(a.get("cat") == "artist" for a, _ in self.rows))

    def test_mixed_joint_performances_stay_chika(self):
        # 진짜 地下アイドル + artist 합동 공연은 chika 유지(오탐 방지).
        mixed = [a for a, _ in self.rows
                 if a.get("cat") == "chika"
                 and "artist" in (a.get("target") or "").split("|")
                 and "idol" in (a.get("target") or "").split("|")]
        self.assertGreater(len(mixed), 0, "합동(artist|idol) 공연이 chika 로 유지돼야 한다")

    def test_card_index_rows_match(self):
        idx = card_index()
        bad = [r[0] for r in idx["rows"] if r[1] == "chika" and r[3] == "artist"]
        self.assertEqual(bad, [], "idol-card-index 에 cat=chika & target=artist 행: %r" % (bad[:10],))

    def test_hiromi_card_is_artist_cat_and_filtered_correctly(self):
        hit = None
        for card in _all_card_html():
            tag = ARTICLE_RE.match(card).group(0)
            a = _attrs(tag)
            if a.get("id") == HIROMI_ID:
                hit = (a, card)
                break
        if hit is None:
            # HIROMI 공연은 2027-01-01 15:00–17:00 단발 — 종료 뒤에는 공개 목록에서 빠진다(규칙은 단위 테스트가 지킨다).
            self.skipTest("HIROMI(portal-idol-ba5e06d0fc) 공연은 종료되어 공개 목록에 없음")
        a, card = hit
        self.assertEqual(a.get("cat"), "artist")
        self.assertEqual(a.get("target"), "artist")
        self.assertIn('<span class="cat-pill artist">아티스트</span>', card)
        self.assertNotIn('<span class="cat-pill chika">지하아이돌</span>', card)
        # 地下アイドル 필터 선택 시 안 보이고, アーティスト 필터에서만 보인다.
        self.assertFalse(_cat_matches(a, "chika"))
        self.assertTrue(_cat_matches(a, "artist"))
        self.assertFalse(_cat_matches(a, "oshi"))
        self.assertFalse(_cat_matches(a, "character"))

    def test_template_has_artist_pill_style_and_filter(self):
        tpl = (ROOT / "config" / "idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn(".cat-pill.artist", tpl)
        self.assertIn('.ticket[data-cat="artist"]', tpl)
        self.assertIn('if (value === "artist") return target === "artist";', tpl)
        self.assertIn("return card.dataset.cat === value;", tpl)
        # JA 전환표에 아티스트 배지 문구가 있다.
        self.assertIn('"아티스트": "アーティスト"', tpl)
        self.assertIn('"アーティスト": "아티스트"', tpl)


if __name__ == "__main__":
    unittest.main()
