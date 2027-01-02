"""2027-01-01 오시스테 지역별 프로필 커버리지 — 미분류 136팀 지역 근거 분류 회귀 테스트.

- MINT Office 지역 판정 규칙(base/baseKo → 공연 출연 region 최빈값 → 미분류)으로 미분류 136팀을 추렸고,
  공개 출처(idolwatch·idolgenba·공식 사이트·공식 X·TuneCore·lit.link·ja/en.wikipedia·Melon)에서
  활동 거점이 확인된 팀만 base/baseKo 를 채웠다.
- 별칭 행도 정본 프로필의 base/baseKo 를 상속한다(2027-01-01 sync_idol_stay.py 별칭 분기).
- 추정·임의 배정 금지: 근거가 없는 팀은 미분류 유지. 금지 출처(idol-report.com·liveidol.blog) 0.
"""
import json
import re
import sys
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

ADDED = {
    "IDOL★ST∀R MINE": ("愛知", "아이치"),
    "きっずりたーん！": ("愛知", "아이치"),
    "輝きぱにっく": ("愛知", "아이치"),
    "CoCoRo学園": ("群馬", "군마"),
    "PPPR!!-ピポパロ-": ("東京", "도쿄"),
    "SIR": ("東京", "도쿄"),
    "わたりがに.com": ("大阪", "오사카"),
    "ソラマチユズキ": ("大阪", "오사카"),
    "ミームトーキョー(meme tokyo.)": ("東京", "도쿄"),
    "丑03": ("東京", "도쿄"),
    "元祖☆令嬢倶楽部": ("東京", "도쿄"),
    "千慄レベリオ": ("東京", "도쿄"),
    "名称非公開": ("東京", "도쿄"),
    "土萌まりな": ("東京", "도쿄"),
    "天神娘": ("福岡", "후쿠오카"),
    "宮内桃子": ("東京", "도쿄"),
    "恋情アークライト": ("東京", "도쿄"),
    "森あんぱん": ("東京", "도쿄"),
    "玉樹凜久": ("東京", "도쿄"),
    "百川晴香": ("東京", "도쿄"),
    "盛りたかった千里": ("東京", "도쿄"),
    "相沢瞳": ("東京", "도쿄"),
    "神楽ひまり": ("東京", "도쿄"),
    "美広まりな": ("東京", "도쿄"),
    "藍色アステリズム": ("東京", "도쿄"),
    "SEEK US NEED": ("東京", "도쿄"),
    "松永天馬": ("東京", "도쿄"),
    "辻本達規": ("愛知", "아이치"),
    "S.B.Q.アイドル部": ("東京", "도쿄"),
    "姫矢ゆず": ("東京", "도쿄"),
    "노기자카46 (乃木坂46)": ("東京", "도쿄"),
    "사쿠라자카46 (櫻坂46)": ("東京", "도쿄"),
    "히나타자카46 (日向坂46)": ("東京", "도쿄"),
    "ME:I": ("東京", "도쿄"),
    "나니와단시 (なにわ男子)": ("大阪", "오사카"),
    "KISS OF LIFE": ("韓国", "한국"),
    "방탄소년단": ("韓国", "한국"),
    "스트레이 키즈": ("韓国", "한국"),
    "창민 (동방신기)": ("韓国", "한국"),
    "AKMU (악뮤)": ("韓国", "한국"),
    "베이비몬스터": ("韓国", "한국"),
    "태연 (소녀시대)": ("韓国", "한국"),
    "태용 (NCT)": ("韓国", "한국"),
    "TXT": ("韓国", "한국"),
    "ATEEZ": ("韓国", "한국"),
    "ENHYPEN": ("韓国", "한국"),
    "EXO-KASE (카이·세훈)": ("韓国", "한국"),
    "JX (김재중·김준수)": ("韓国", "한국"),
    "KATSEYE": ("アメリカ", "미국"),
    "PLAVE": ("韓国", "한국"),
    "RESCENE": ("韓国", "한국"),
    "XG": ("韓国", "한국"),
    "iKON": ("韓国", "한국"),
    "마마무": ("韓国", "한국"),
    "보이넥스트도어": ("韓国", "한국"),
    "서은광 (비투비)": ("韓国", "한국"),
    "슈퍼주니어-D&E": ("韓国", "한국"),
    "씨엔블루": ("韓国", "한국"),
    "아이브": ("韓国", "한국"),
    "이준호 (2PM)": ("韓国", "한국"),
    "정한 × 조슈아 (SEVENTEEN)": ("韓国", "한국"),
    "제로베이스원": ("韓国", "한국"),
    "4EVE": ("タイ", "태국"),
    "BINI": ("フィリピン", "필리핀"),
    "J.Y. Park": ("韓国", "한국"),
    "SF9": ("韓国", "한국"),
    "WayV": ("中国", "중국"),
    "izna": ("韓国", "한국"),
    "ILLIT": ("韓国", "한국"),
    "정은지 (에이핑크)": ("韓国", "한국"),
    "SUPER JUNIOR (83z)": ("韓国", "한국")
}

ADDED_CANON_ONLY = ("SUPER JUNIOR (83z)",)  # 정본 프로필만 있음(팀 행 없음 · 별칭 행 '슈퍼주니어-83z (이특·희철)' 이 상속)

LEFT_UNKNOWN = [
    "SixTONES",
    "ACEes",
    "BE:FIRST",
    "King & Prince",
    "Kis-My-Ft2",
    "Travis Japan",
    "Number_i",
    "DXTEEN",
    "EBiDAN NEXT",
    "EBiDAN TOKYO",
    "Not Found",
    "by standard",
    "M!LK",
    "ROIROM",
    "VIBY",
    "くまま",
    "スタープラネットアイドルアカデミー",
    "ピンク・レディー",
    "一条ゆう",
    "佐藤遥",
    "後藤萌咲",
    "愛来",
    "松井珠理奈",
    "田中れいな",
    "椿あやね",
    "永久のLovin'Struck（とこらび）",
    "もんしゅしゅ",
    "にょいず",
    "Akago hims",
    "LUCY × 엔플라잉",
    "日野美羽"
]

OS_REGION_ORDER = ("tokyo", "osaka", "nagoya", "fukuoka", "other", "unknown")
_TEAM_NORM_RE = re.compile(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+")
_EVENT_REGION = {"tokyo": "tokyo", "osaka": "osaka", "kobe": "other", "other": "other", "korea": "other"}


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _norm(name):
    return idol._norm_name(str(name or ""))


def _team_key(name):
    return _TEAM_NORM_RE.sub("", unicodedata.normalize("NFKC", str(name or "")).lower())


def _region_from_base(team):
    raw = (team.get("base") or "").strip() or (team.get("baseKo") or "").strip()
    if not raw:
        return ""
    s = unicodedata.normalize("NFKC", raw)
    if "大阪" in s or "오사카" in s:
        return "osaka"
    if "東京" in s or "도쿄" in s:
        return "tokyo"
    if any(k in s for k in ("愛知", "名古屋", "아이치", "나고야")):
        return "nagoya"
    if any(k in s for k in ("福岡", "博多", "후쿠오카", "하카타")):
        return "fukuoka"
    return "other"


def _idol_region_counts(teams_doc, portal, auto):
    """MINT Office build_oshiste_board 지역 판정과 같은 규칙의 미분류 집계(읽기 전용)."""
    ev = {}
    for doc in (portal, auto):
        for e in doc.get("events") or []:
            r = _EVENT_REGION.get(str(e.get("region") or "").strip())
            if not r:
                continue
            for nm in e.get("lineup") or []:
                if not isinstance(nm, str):
                    continue
                k = _team_key(nm)
                if k:
                    ev.setdefault(k, {})
                    ev[k][r] = ev[k].get(r, 0) + 1
    out = Counter()
    unknown = []
    for t in teams_doc.get("teams") or []:
        if t.get("target_type") != "idol":
            continue
        r = _region_from_base(t)
        if r:
            out[r] += 1
            continue
        c = ev.get(_team_key(t.get("name")))
        if c:
            out[max(c.items(), key=lambda kv: (kv[1], -OS_REGION_ORDER.index(kv[0])))[0]] += 1
        else:
            out["unknown"] += 1
            unknown.append(t.get("name"))
    return out, unknown


class Region136BaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = _load("data/idol_team_profiles.json")["teams"]
        cls.teams_doc = _load("data/idol_teams.json")
        cls.teams = cls.teams_doc["teams"]
        cls.pby = {_norm(p["name"]): p for p in cls.prof if p.get("name")}
        cls.tby = {_norm(t["name"]): t for t in cls.teams if t.get("name")}

    def test_direct_bases_recorded_in_profiles(self):
        for name, (base, base_ko) in ADDED.items():
            p = self.pby.get(_norm(name))
            self.assertIsNotNone(p, name)
            self.assertEqual(p.get("base"), base, name)
            self.assertEqual(p.get("baseKo"), base_ko, name)
            self.assertIn("2027-01-01 지역(base) 보강", p.get("evidence") or "", name)
            self.assertFalse(idol.has_ko(p.get("base") or ""), name)
            self.assertFalse(idol.has_ja(p.get("baseKo") or ""), name)

    def test_direct_bases_visible_on_team_rows(self):
        for name, (base, base_ko) in ADDED.items():
            if name in ADDED_CANON_ONLY:
                continue
            t = self.tby.get(_norm(name))
            self.assertIsNotNone(t, name)
            self.assertEqual(t.get("base"), base, name)
            self.assertEqual(t.get("baseKo"), base_ko, name)

    def test_alias_rows_inherit_canonical_base(self):
        # 정본 프로필 base 를 별칭 행이 상속한다.
        for alias, exp in (("모모이로 클로버 Z", "東京"), ("초토키메키♡센덴부", "東京"),
                           ("三浦翠", "東京"), ("八雲りく", "東京"), ("鎮卓半", "東京"),
                           ("大阪24区ガールズ～お正月編成～", "大阪"), ("ぼや〜じゅ", "大阪"),
                           ("슈퍼주니어-83z (이특·희철)", "韓国"), ("사쿠라자카46", "東京"),
                           ("日向坂46", "東京"), ("HANA(B-RAVE所属ガールズグループ)", "東京")):
            t = self.tby.get(_norm(alias))
            if t is None:
                continue  # 롤오버로 팀 행이 빠질 수 있음
            self.assertEqual(t.get("aliasOf") is not None, True, alias)
            self.assertEqual(t.get("base"), exp, alias)

    def test_alias_base_inherited_by_generator(self):
        profiles = {_norm("地域テスト本体"): {
            "name": "地域テスト本体", "category": "underground", "target_type": "idol",
            "base": "東京", "baseKo": "도쿄", "aliases": ["地域テスト別名"],
        }}
        ev = {"id": "ev-region-1", "cat": "chika", "artist": "地域テスト本体",
              "lineup": ["地域テスト本体", "地域テスト別名"], "venue": "TEST", "start": "2027-01-03",
              "end": "2027-01-03", "region": "osaka"}
        import datetime
        now = datetime.datetime(2027, 1, 1, 0, 0, tzinfo=idol.JST)
        doc, _ = idol.build_teams_doc([ev], profiles, now)
        alias_row = next(t for t in doc["teams"] if t["name"] == "地域テスト別名")
        self.assertEqual(alias_row.get("aliasOf"), "地域テスト本体")
        self.assertEqual(alias_row.get("base"), "東京")
        self.assertEqual(alias_row.get("baseKo"), "도쿄")

    def test_no_evidence_teams_stay_unclassified(self):
        for name in LEFT_UNKNOWN:
            p = self.pby.get(_norm(name))
            if p is not None and p.get("name") == name and not self._is_alias(name):
                self.assertFalse(p.get("base") or p.get("baseKo"), name)
        for name in ("SixTONES", "EBiDAN NEXT", "EBiDAN TOKYO", "Not Found", "by standard", "日野美羽"):
            t = self.tby.get(_norm(name))
            if t is not None:
                self.assertFalse(t.get("base") or t.get("baseKo"), name)

    def _is_alias(self, name):
        t = self.tby.get(_norm(name))
        return bool(t and t.get("aliasOf"))

    def test_unknown_region_count_dropped_from_136(self):
        portal = _load("data/idol_portal_events.json")
        auto = _load("data/idol_events_auto.json")
        counts, unknown = _idol_region_counts(self.teams_doc, portal, auto)
        # 2027-01-01 분류 직후 미분류 136 → 31 (분류 105 = 직접 70 + 별칭 상속 35). 이후 자동싱크로 늘 수 있어 상한만 둔다.
        # 2027-01-01 저녁 자동싱크로 미분류 1팀 늘어 32 — 상한만 32로 갱신.
        # 2027-01-02 오후 자동싱크로 미분류 1팀 더 늘어 38 — 상한만 갱신.
        # 2027-01-02 저녁 빈 팀 배치 후 신규 유입 asteria(base 없음) 1팀 + 기존 미분류 38 → 39 — 상한만 갱신.
        # 2027-01-03 자동싱크로 미분류 1팀 늘어 41 — 상한만 갱신.
        self.assertLessEqual(counts["unknown"], 45, unknown)  # 2027-01-03 숨은 대어 배치2 프로필 전용 5팀(지역 미상 4팀) 편입으로 41→45
        for name in ("SixTONES", "EBiDAN NEXT", "日野美羽"):
            self.assertIn(name, unknown)

    def test_no_forbidden_sources_in_new_evidence(self):
        for name in ADDED:
            ev = self.pby[_norm(name)].get("evidence") or ""
            self.assertNotIn("idol-report.com", ev, name)
            self.assertNotIn("liveidol.blog", ev, name)


if __name__ == "__main__":
    unittest.main()
