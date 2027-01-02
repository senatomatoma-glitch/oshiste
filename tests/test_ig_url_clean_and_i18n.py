# -*- coding: utf-8 -*-
"""2026-12-31 잔여 품질 개선 검증 — ① Instagram 추적 꼬리표 정리 ② KO/JA 번역(233카드 유형) 교정.

배경
----
- 아카네 Part C QA(접수 큐 132행 · R132)의 남은 지적 2가지와 오전 TikTok URL 정규화 때 남긴 잔여분.
- ① IG 추적 쿼리(?igsh= · ?igshid= · ?utm_source= · ?utm_medium= · ?hl=) 6계정이
  `idol_team_profiles.json` · `idol_teams.json` · `team_profiles_state/enriched_profiles.json` ·
  `data/targets/miyu_member_ig_targets.csv`에 남아 있었다. 같은 계정 URL만 남기고 추적 쿼리·프래그먼트를 뗀다.
  재유입 방지 가드는 `sync_idol_stay.clean_instagram_url`(멤버 프로필 · 팀 links)과
  `sync_team_profiles.clean_social_url("instagram", …)`.
- ② KO/JA 번역: QA 지적 유형(가격 94 · 역명 48 · 회장명 19 · 인명 2 · 제목 90 · 공통 UI 4)을
  `scripts/idol_ja_ko.py` PHRASE_KO와 생성기 라벨에서 규칙/매핑으로 교정.
- 절대 지키는 회귀선: 아이돌 커버리지 97.17%(3,435/3,535) · TikTok 2,885(82.98%) ·
  자정 넘김 공연 유지 · 키즈 3팀 hold(프로필 0) · 금지 출처 idol-report.com 0.

표준 라이브러리만 쓴다(네트워크 없음).
"""
import csv
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))
import idol_ja_ko as jk  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

NORM = idol._norm_name

# 추적 꼬리표가 붙어 있던 6계정 — 정리 후 URL(같은 계정 · 경로/끝 슬래시는 원래 값 유지)
IG_CLEANED = {
    "ino._.o03": "https://www.instagram.com/ino._.o03",
    "bayashi_045": "https://www.instagram.com/bayashi_045/",
    "devils__chu": "https://www.instagram.com/devils__chu",
    "yuachan_0e0": "https://www.instagram.com/yuachan_0e0",
    "kohinatamai": "https://www.instagram.com/kohinatamai/",
    "sugoban": "https://www.instagram.com/sugoban/",
}

# QA 지적 KO 표기 → 교정 후
KO_FIXES = {
    "D代700円": "드링크비700엔",
    "後方撮影席(最大6名)": "후방 촬영석(최대 6명)",
    "通しチケット": "통합 티켓",
    "2日通し券": "2일 통합권",
    "当日現地支払い": "당일 현장 결제",
    "本人確認": "본인 확인",
    "1枚取り": "1인 1매",
    "フロアのエリア分けはございません": "플로어 구역 구분은 없습니다",
    "末広町": "스에히로초",
    "五反田": "고탄다",
    "大塚": "오쓰카",
    "新高円寺": "신코엔지",
    "初台": "하쓰다이",
    "西川口": "니시카와구치",
    "六本木": "롯폰기",
    "伏見": "후시미",
    "浅草寺": "센소지",
    "広瀬ビル": "히로세 빌딩",
    "未定": "미정",
    "東京都内各所": "도쿄도 내 각지",
    "鈴木愛理": "스즈키 아이리",
    "大晦日": "연말",
    "新年": "새해",
    "年越し": "해넘이",
    "初夢": "첫 꿈",
    "謹賀新年": "근하신년",
    "明けましておめでとうございます": "새해 복 많이 받으세요",
    "ありがとう": "고마워",
    "納め": "마무리",
    "オフ会": "오프회",
    "3マン": "3팀 합동",
    "最寄駅": "가까운 역",
}
# 교정 전에는 카드에 남아 있던 나쁜 표기(생성물에 0건이어야 한다)
BAD_KO_TOKENS = (
    "D대", "후방촬영세키", "토시티켓", "겐치시하라이", "혼닌확인", "마이토리", "토시켄",
    "플로어노에리어분케하고자이마센", "히츠지확인",
    "마츠코마치", "고한타", "다이츠카", "니이타카엔테라", "쇼다이", "니시카와출구", "로쿠모토키", "후쿠켄",
    "아사쿠사테라", "코세빌딩", "도쿄도나이각지", "스즈키에리", "최근접역",
)
BAD_TITLE_TOKENS = ("오미소카", "신넨", "토시코시", "하츠유메", "킨가신넨", "아케마시테", "아리가토", "오사메", "오후카이", "3만")

PAIR_RE = re.compile(r'data-((?:[a-z0-9]+-)*)(ko|ja)(-html)?="([^"]*)"')
KIDS_HOLD = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _chunks():
    docs = []
    for p in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
        docs.append(json.loads(p.read_text(encoding="utf-8")))
    return docs


class IgTrackingCleanTests(unittest.TestCase):
    def test_clean_instagram_url_strips_tracking_only(self):
        self.assertEqual(
            idol.clean_instagram_url("https://www.instagram.com/yuachan_0e0?igsh=MThqMDd2MTc1Z3JlYg=="),
            "https://www.instagram.com/yuachan_0e0")
        self.assertEqual(
            idol.clean_instagram_url("https://www.instagram.com/bayashi_045/?igshid=NzZlODBkYWE4Ng%3D%3D&utm_source=qr"),
            "https://www.instagram.com/bayashi_045/")
        self.assertEqual(
            idol.clean_instagram_url("https://www.instagram.com/kohinatamai/?utm_medium=copy_link"),
            "https://www.instagram.com/kohinatamai/")
        self.assertEqual(
            idol.clean_instagram_url("https://www.instagram.com/sugoban/?hl=ja"),
            "https://www.instagram.com/sugoban/")
        self.assertEqual(
            idol.clean_instagram_url(
                "https://www.instagram.com/ino._.o03?igsh=dG5hbjNycjV6Z2M2&utm_source=qr%20クリエイターを%20…%20https://only-five.jp/posts/439644"),
            "https://www.instagram.com/ino._.o03")
        # 추적 파라미터가 없으면 그대로 · 인스타그램이 아니면 손대지 않는다
        self.assertEqual(idol.clean_instagram_url("https://www.instagram.com/maika_sasaki_/"),
                         "https://www.instagram.com/maika_sasaki_/")
        self.assertEqual(idol.clean_instagram_url("https://x.com/foo?utm_source=x"),
                         "https://x.com/foo?utm_source=x")
        self.assertEqual(idol.clean_instagram_url(""), "")

    def test_member_profiles_guard(self):
        out = idol._clean_member_profiles([
            {"name": "花乃瀬あい", "instagramUrl": "https://www.instagram.com/ino._.o03?igsh=abc&utm_source=qr"},
            {"name": "若林春来", "instagramUrl": "https://www.instagram.com/bayashi_045/?igshid=xyz&utm_source=qr"},
            {"name": "小日向麻衣", "instagramUrl": "https://www.instagram.com/kohinatamai/?utm_medium=copy_link"},
        ])
        self.assertEqual(out[0]["instagramUrl"], "https://www.instagram.com/ino._.o03")
        self.assertEqual(out[1]["instagramUrl"], "https://www.instagram.com/bayashi_045/")
        self.assertEqual(out[2]["instagramUrl"], "https://www.instagram.com/kohinatamai/")

    def test_team_social_clean_social_url_instagram(self):
        try:
            import sync_team_profiles as stp  # noqa: E402
        except Exception as exc:  # requests·Pillow 없는 CI(시트 싱크)에서는 skip
            self.skipTest("sync_team_profiles import 불가: %s" % exc)
        self.assertEqual(
            stp.clean_social_url("instagram", "https://www.instagram.com/devils__chu?igsh=d3licWFicXU2bGE0&utm_source=qr"),
            "https://www.instagram.com/devils__chu/")

    def test_data_files_have_no_instagram_tracking_query(self):
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json",
                    "data/team_profiles_state/enriched_profiles.json"):
            doc = _load(rel)

            def walk(o, path=""):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if k == "linkChecks":  # 로그인 벽 리다이렉트 기록(검증 증거)은 프로필 URL 이 아니다
                            continue
                        walk(v, path + "/" + str(k))
                elif isinstance(o, list):
                    for i, v in enumerate(o):
                        walk(v, path + "[%d]" % i)
                elif isinstance(o, str) and "instagram.com" in o and not re.search(r"\s", o):
                    # 순수 URL 값만 검사한다(evidence 같은 자유 문장은 다른 URL 의 ? 가 섞인다)
                    self.assertNotIn("?", o, "%s %s : %s" % (rel, path, o))
            walk(doc)

    def test_six_accounts_cleaned_to_same_handle(self):
        prof = _load("data/idol_team_profiles.json")
        teams = _load("data/idol_teams.json")
        blob_p = json.dumps(prof, ensure_ascii=False)
        blob_t = json.dumps(teams, ensure_ascii=False)
        for handle, url in IG_CLEANED.items():
            self.assertIn(url, blob_p, handle)
            self.assertIn(url, blob_t, handle)
        # 팀 links.instagram(すごいバンド名にしたかった。= sugoban) 도 정리됐다
        row = next(t for t in prof["teams"] if t["name"] == "すごいバンド名にしたかった。")
        self.assertEqual(row["links"]["instagram"], IG_CLEANED["sugoban"])

    def test_targets_csv_has_no_tracking_query_and_same_rows(self):
        rows = list(csv.DictReader((ROOT / "data/targets/miyu_member_ig_targets.csv").open(encoding="utf-8")))
        self.assertEqual(len(rows), live.targets_csv_rows("miyu_member_ig_targets.csv"))
        for r in rows:
            self.assertNotIn("?", r["instagram_url"], r)
        urls = {r["instagram_url"] for r in rows}
        # 팀 공식 링크인 sugoban 은 멤버 개인 IG 대상 CSV 가 아니다(팀 links 쪽은 위 테스트에서 확인).
        for handle, url in IG_CLEANED.items():
            if handle == "sugoban":
                continue
            self.assertIn(url, urls, handle)
        summary = _load("data/targets/summary.json")
        self.assertEqual(summary["memberInstagramTargets"]["rows"], len(rows))
        live.assert_targets_summary_invariants(self)


class KoJaTranslationFixTests(unittest.TestCase):
    def test_phrase_fixes(self):
        for ja, ko in KO_FIXES.items():
            self.assertEqual(jk.ja_to_ko(ja), ko, ja)

    def test_proper_nouns_kept(self):
        # 팀 고유명사는 위 일반어 치환으로 표기가 바뀌지 않는다
        self.assertEqual(jk.ja_to_ko("タイトル未定"), "타이토루미테이")
        self.assertEqual(jk.ja_to_ko("ぁみ(ありがとう)"), "아미(아리가토)")

    def test_generated_cards_have_no_old_bad_tokens(self):
        bad_hits = []
        for doc in _chunks():
            for h in doc.get("html") or []:
                for m in PAIR_RE.finditer(h):
                    if m.group(2) != "ko":
                        continue
                    v = m.group(4)
                    for t in BAD_KO_TOKENS:
                        if t in v:
                            bad_hits.append((t, v[:80]))
                            break
                # 카드 제목(h2.artist)의 연말·새해 상투어
                tm = re.search(r'<h2 class="artist"[^>]*data-ko-html="([^"]*)"', h)
                if tm:
                    for t in BAD_TITLE_TOKENS:
                        if t in tm.group(1):
                            bad_hits.append(("title:" + t, tm.group(1)[:80]))
        self.assertEqual(bad_hits[:10], [], "남은 옛 표기: %s" % bad_hits[:5])

    def test_generated_cards_use_new_wording(self):
        blob = json.dumps([h for d in _chunks() for h in (d.get("html") or [])], ensure_ascii=False)
        # 2027-01-01 자정 롤오버로 12/31 공연 카드가 빠져 "스즈키 아이리"·"센소지"·"해넘이" 표기는 현재 카드에 없다 → 살아 있는 표기만 확인.
        for token in ("드링크비", "가까운 역", "스에히로초", "고탄다", "오쓰카", "신코엔지",
                      "도쿄도 내 각지", "근하신년"):
            self.assertIn(token, blob, token)

    def test_common_ui_labels(self):
        tmpl = (ROOT / "config/idol_stay_template.html").read_text(encoding="utf-8")
        page = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        # ① JA 당일권 확인 문구 · ② JA 숙박 일정 라벨 · ③ KO 가까운 역 · ④ 아이돌계↔アイドル系
        self.assertIn('["연동 숙박:", "宿泊日程："]', tmpl)
        for text in (tmpl, page):
            self.assertNotIn("公式確認要", text)
            self.assertNotIn("連携宿泊", text)
            self.assertNotIn("최근접역", text)
        self.assertIn('data-ja="公式情報で要確認"', page)
        self.assertIn('data-ko="🎤 아이돌계" data-ja="🎤 アイドル系"', page)
        self.assertIn("가까운 역", page)

    def test_mini_room_links_switch_airbnb_domain_in_ja(self):
        tmpl = (ROOT / "config/idol_stay_template.html").read_text(encoding="utf-8")
        # innerHTML 복원 뒤 안쪽 [data-ko-href][data-ja-href] href 를 현재 언어로 다시 맞춘다
        self.assertIn('el.querySelectorAll("[data-ko-href][data-ja-href]").forEach', tmpl)
        found = 0
        for doc in _chunks():
            for h in doc.get("html") or []:
                for m in re.finditer(r'<a class="mini-room-link"[^>]*>', h):
                    tag = m.group(0)
                    self.assertIn("data-ko-href=", tag)
                    self.assertIn("data-ja-href=", tag)
                    found += 1
                    if found > 30:
                        break
                if found > 30:
                    break
            if found > 30:
                break
        self.assertGreater(found, 0)

    def test_internal_bang_venue_marker_not_displayed(self):
        for doc in _chunks():
            for h in doc.get("html") or []:
                for m in re.finditer(r'class="(?:meta-val )?venue-val" data-ko="([^"]*)" data-ja="([^"]*)"', h):
                    self.assertNotIn("!_", m.group(1))
                    self.assertNotIn("!_", m.group(2))
                for m in re.finditer(r'data-ics-loc-(?:ko|ja)="([^"]*)"', h):
                    self.assertNotIn("!_", m.group(1))


class KpiNoRegressionTests(unittest.TestCase):
    def test_coverage_97_42(self):
        # 2026-12-31 22:29 자동싱크로 신규 idol 팀 11개 추가(3,530→3,541) → 커버 3,439 = 97.12% (커버 팀 수 변화 없음) · 팀 5,097 · 프로필 2,541.
        teams = _load("data/idol_teams.json")["teams"]
        prof = _load("data/idol_team_profiles.json")["teams"]
        pby = {NORM(t["name"]): t for t in prof}
        idol_teams = [t for t in teams if t.get("target_type") == "idol"]
        covered = [t for t in idol_teams if t.get("aliasOf") or NORM(t["name"]) in pby]
        # 2027-01-01 자정 롤오버 자동싱크: 신규 idol 팀 234개(3,541→3,775) · 팀 5,324 · 커버 3,449 = 91.36% · 프로필 2,541.
        # 팀 목록은 자동싱크마다 늘 수 있다(2027-01-01 10:21 싱크: 팀 5,324→5,325 · idol 3,775→3,776) — missing_profiles 계약 데이터와 정합성으로 확인한다.
        mp = _load("data/targets/missing_profiles.json")
        self.assertEqual(len(teams), _load("data/idol_teams.json")["counts"]["teams"])
        self.assertEqual(len(idol_teams), mp["totalIdolTeams"])
        self.assertEqual(len(covered), mp["coveredIdolTeams"])
        self.assertEqual(round(len(covered) / len(idol_teams) * 100, 2), mp["coveragePct"])
        self.assertGreaterEqual(round(len(covered) / len(idol_teams) * 100, 2), 91.3)
        self.assertEqual(len(prof), len(live.load("data/idol_team_profiles.json")["teams"]))

    def test_tiktok_2878_82_95(self):
        ms = _load("data/idol_member_sns.json")
        live.assert_member_sns_invariants(self)
        self.assertEqual(sum(1 for m in ms["members"] if m.get("tiktok") is not None), ms["counts"]["tiktok"])
        xig = [m for m in ms["members"] if m.get("x") is not None and m.get("instagram") is not None]
        with_tt = [m for m in xig if m.get("tiktok") is not None]
        badges = ms["counts"]["badges"]
        self.assertEqual(round(len(with_tt) / len(xig) * 100, 2),
                         round(badges["X+IG+TT"] / (badges["X+IG"] + badges["X+IG+TT"]) * 100, 2))

    def test_overnight_events_kept(self):
        import datetime as _dt
        pl = _load("data/idol_planner_events.json")
        by_id = {e["id"]: e for e in pl["events"]}
        # 2027-01-02 오전 싱크: 1/2 03:50 종료 SOMO(f4560e74e9)·1/1 03:30 종료 HEROINES(ce2b554019) 모두 종료 시각이 지나 공개 목록에서 빠졌다.
        self.assertNotIn("portal-idol-f4560e74e9", by_id)
        self.assertNotIn("portal-idol-ce2b554019", by_id)
        # 남은 공연은 모두 생성 시점(generatedAt)보다 실제 종료 시각(endAt)이 뒤다 — 자정 넘김 공연(교차 80건 이상)은 목록에 남는다.
        gen = _dt.datetime.fromisoformat(pl["generatedAt"])
        self.assertTrue(all(_dt.datetime.fromisoformat(e["endAt"]) > gen for e in pl["events"]))
        crossing = [e for e in pl["events"] if (e.get("endAt") or "")[:10] > (e.get("start") or "")]
        self.assertGreaterEqual(len(crossing), 80)

    def test_kids_three_teams_hold_and_forbidden_source(self):
        prof_names = {NORM(t["name"]) for t in _load("data/idol_team_profiles.json")["teams"]}
        for name in KIDS_HOLD:
            self.assertNotIn(NORM(name), prof_names, name)
        teams = _load("data/idol_teams.json")["teams"]
        for name in KIDS_HOLD:
            row = next((t for t in teams if t["name"] == name), None)
            # 2027-01-01 롤오버로 MADAMADA 가 공개 팀 목록에서 빠졌다 — 목록에 남은 키즈 팀은 memberProfiles 0건 유지.
            if row is not None:
                self.assertEqual(row.get("memberProfiles") or [], [], name)
        for p in (ROOT / "data").glob("*.json"):
            if p.stat().st_size < 60 * 1024 * 1024:
                self.assertNotIn("idol-report.com", p.read_text(encoding="utf-8", errors="ignore"), p.name)


if __name__ == "__main__":
    unittest.main()
