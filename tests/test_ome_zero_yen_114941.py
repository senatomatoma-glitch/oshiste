"""#114941 (5) — 〈15周年〉音楽忘年会OME (アメリカ村 BEYOND · auto-beyond-50052) 0엔 잔재 전수 회귀 테스트.

공식 안내: 18歳以上 ¥1,000（1ドリンク付き） / 18歳未満 無料（1ドリンク付き）.
자동 수집 원문의 '18歳未満0円' 을 최저가 0으로 읽어 0엔으로 보이던 문제(#114428 패치)가
모든 산출물(이벤트 JSON · 플래너 · 무료 라이브 · 카드 청크 · HTML · JSON-LD)에서 사라졌는지 전수 확인한다.
"""
import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EID = "auto-beyond-50052"
TITLE_JA = "音楽忘年会OME"


def _path(*parts):
    return os.path.join(ROOT, *parts)


def _load(rel):
    with open(_path(rel), encoding="utf-8") as fh:
        return json.load(fh)


ZERO_TOKENS = ("¥0", "0엔", "0円", "￥0")


class OmeZeroYenTests(unittest.TestCase):
    def test_events_auto_price_is_1000_yen_18_plus(self):
        doc = _load("data/idol_events_auto.json")
        ev = [e for e in doc["events"] if e.get("id") == EID]
        if not ev:
            # 2026-12-31 자정 롤오버로 12/30 공연이 자동 스냅샷에서 빠졌다 — 0엔 표기로 다시 들어오지 않았는지만 확인.
            self.assertNotIn(EID, json.dumps(doc, ensure_ascii=False))
            return
        self.assertEqual(len(ev), 1)
        e = ev[0]
        self.assertIn("¥1,000", e["price"])
        self.assertIn("18세 이상", e["price"])
        self.assertIn("18세 미만 무료", e["price"])
        self.assertIn("¥1,000", e["price_ja"])
        self.assertIn("18歳以上", e["price_ja"])
        self.assertIn("18歳未満 無料", e["price_ja"])
        for tok in ZERO_TOKENS:
            self.assertNotIn(tok, e["price"])
            self.assertNotIn(tok, e["price_ja"])
        self.assertFalse(e["price"].strip().startswith("0"))

    def test_planner_event_price_jpy_is_1000(self):
        doc = _load("data/idol_planner_events.json")
        ev = [e for e in doc["events"] if e.get("id") == EID]
        if not ev:
            # 2026-12-31 자정 롤오버로 12/30 공연은 공개 플래너에서 빠졌다.
            self.assertNotIn(EID, json.dumps(doc, ensure_ascii=False))
            return
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0].get("priceJpy"), 1000)

    def test_free_live_list_does_not_include_ome(self):
        doc = _load("data/idol_free_lives.json")
        self.assertFalse(any(e.get("id") == EID for e in doc["events"]), "OME must not be in free-live events")
        excl = [e for e in doc["excluded"] if e.get("id") == EID]
        if not excl:
            # 2026-12-31 자정 롤오버로 12/30 공연은 무료 라이브 후보에서도 빠졌다 — 무료 목록에 없는 것만 확인.
            self.assertNotIn(EID, json.dumps(doc["events"], ensure_ascii=False))
            return
        self.assertEqual(len(excl), 1)
        self.assertEqual(excl[0].get("reason"), "minor")  # 18세 미만만 무료 — 조건부 ¥0 목록에 올릴 공연이 아니다

    def test_idol_stay_card_chunk_shows_1000_yen_not_zero(self):
        hits = 0
        for f in sorted(glob.glob(_path("data", "idol_stay_events_chunk_*.json"))):
            with open(f, encoding="utf-8") as fh:
                doc = json.load(fh)
            for h in doc.get("html") or []:
                if EID not in h:
                    continue
                hits += 1
                self.assertIn("18세 이상 ¥1,000", h)
                self.assertIn("18歳以上 ¥1,000", h)
                for tok in ZERO_TOKENS:
                    self.assertNotIn(tok, h, f + " card has " + tok)
                # 요금 줄(요금/料金 key 바로 뒤)에 0 이 없다
                m = re.search(r'data-ko="요금"[^>]*>.*?</div>', h, re.S)
                self.assertTrue(m, "price row present")
                for tok in ZERO_TOKENS:
                    self.assertNotIn(tok, m.group(0))
        # 2026-12-31 자정 롤오버로 12/30 공연 카드는 청크에서 빠졌을 수 있다 — 있으면 1장, 없으면 0장(0엔 카드 0건).
        self.assertIn(hits, (0, 1), "OME card appears at most once in chunks")

    def test_html_pages_jsonld_offer_price_is_1000(self):
        checked = 0
        for f in ("osaka-today.html", "osaka-artist.html", "amemura-beyond.html", "shinsaibashi-idol.html"):
            with open(_path(f), encoding="utf-8") as fh:
                text = fh.read()
            for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
                s = m.group(1)
                for mm in re.finditer(EID, s):
                    seg = s[max(0, mm.start() - 800):mm.start() + 300]
                    pm = re.search(r'"price":\s*([0-9.]+)', seg)
                    self.assertIsNotNone(pm, f + " offer price")
                    self.assertEqual(pm.group(1), "1000", f + " offer price")
                    checked += 1
            # 이벤트 카드 구간(±2.5KB)에 0엔 토큰이 없다
            for mm in re.finditer(EID, text):
                if '<script type="application/ld+json">' in text[max(0, mm.start() - 3000):mm.start()] and '"@id"' in text[mm.start():mm.start() + 60]:
                    continue  # JSON-LD 쪽은 위에서 price 로 확인
                seg = text[max(0, mm.start() - 200):mm.start() + 2500]
                for tok in ZERO_TOKENS:
                    self.assertNotIn(tok, seg, f + " card segment has " + tok)
        # 2026-12-31 자정 롤오버로 12/30 공연이 랜딩 JSON-LD·카드에서 빠졌을 수 있다 — 있으면 4페이지 전부 1000엔,
        # 없으면 4페이지 어디에도 이 이벤트가 남지 않았는지 확인한다.
        if checked == 0:
            for f in ("osaka-today.html", "osaka-artist.html", "amemura-beyond.html", "shinsaibashi-idol.html"):
                with open(_path(f), encoding="utf-8") as fh:
                    self.assertNotIn(EID, fh.read(), f)
            return
        self.assertGreaterEqual(checked, 4, "OME JSON-LD checked on 4 pages")

    def test_site_wide_scan_no_ome_zero_yen_pair(self):
        """스크립트(패치 원문 주석 제외) 밖의 산출물에서 音楽忘年会OME/온가쿠망년회OME 문맥에 0엔 표기가 없다."""
        bad = []
        for f in sorted(glob.glob(_path("*.html"))) + sorted(glob.glob(_path("data", "*.json"))):
            base = os.path.basename(f)
            if base == "idol_free_lives.json":
                continue  # excluded 목록(제목만) — 이벤트 아님 · 위 테스트에서 확인
            with open(f, encoding="utf-8") as fh:
                text = fh.read()
            for kw in ("音楽忘年会OME", "온가쿠망년회OME"):
                for m in re.finditer(kw, text):
                    seg = text[max(0, m.start() - 300):m.start() + 600]
                    if any(tok in seg for tok in ZERO_TOKENS) and "18歳未満 無料" not in seg and "18세 미만 무료" not in seg:
                        bad.append((base, m.start(), kw))
        self.assertEqual(bad, [], "0엔 문맥 잔재: %r" % (bad[:5],))


if __name__ == "__main__":
    unittest.main()
