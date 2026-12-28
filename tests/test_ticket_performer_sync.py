"""오프라인 단위 테스트: 티켓 3사(TIGET·LivePocket·TicketDive) 출연진 보강 파이프라인(T-399).

- LivePocket 이벤트 HTML 파싱(JSON-LD Event + オフィシャルリンク + 都道府県)
- TicketDive 이벤트(`__NEXT_DATA__`)·아티스트 페이지 파싱
- TIGET performer API 응답 파싱(twitter_accounts → x.com 정규화)
- 회장 이름 → 거점(東京·大阪·愛知·福岡) 분류 · 거점 판정 규칙(2회 이상·80%)
- X handle ↔ 팀명 강한 일치(자동 반영 전용) · 제거된 12개 핸들 차단 · twitter.com→x.com
- 후보 계산(거점·공식 X strong/weak/충돌/미귀속·미등록 tier)
- 빈 칸만 반영(덮어쓰기 0) · 별칭 행→정본 · 랭킹 스냅샷 팀 보류 · 상태 파일 왕복

네트워크는 쓰지 않는다.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ticket_performer_parse as tp  # noqa: E402
import sync_ticket_performers as sp  # noqa: E402
import litlink_parse as lp  # noqa: E402


def _lp_html(name="テストライブ", venue="梅田amHALL", pref="大阪府", performers=("チームA",),
             buttons=(), text_links=(), organizer="主催者A"):
    ld = {
        "@context": "http://schema.org", "@type": "Event", "name": name,
        "startDate": "2026-12-28T00:00", "location": {"@type": "Place", "name": venue},
        "description": "%s|2026年12月28日(月)：%s(%s)：%s" % (name, venue, pref, " / ".join(performers)),
        "performer": {"@type": "PerformingGroup", "name": " / ".join(performers)},
        "organizer": {"@type": "Organization", "name": organizer},
    }
    btns = "".join('<a class="event-detail-link__button" target="_blank" href="%s"><img/></a>' % u
                   for u in buttons)
    tlinks = "".join('<a class="text-link" target="_blank" href="%s">%s</a>' % (u, u) for u in text_links)
    return (
        '<html><head><script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False)
        + '</script></head><body><section id="detail">'
        + '<section class="event-detail-child-section"><div class="event-detail-link">'
        + '<h3 class="event-detail-link__title">オフィシャルリンク</h3>'
        + ('<div class="event-detail-link__button-box">' + btns + '</div>' if btns else '')
        + tlinks + '</div></section></section></body></html>'
    )


def _td_event_html(name="イベント", stages=None):
    if stages is None:
        stages = [{
            "stageName": "梅田amHALL", "venue": {"name": "梅田amHALL"},
            "openVenue": "2026-12-28T00:00:00.000Z", "startStage": "2026-12-28T00:20:00.000Z",
            "artists": [{"id": "a1", "name": "チームA"}, {"id": "a2", "name": "チームB"}],
        }]
    doc = {"props": {"pageProps": {"__superjsonProps": {"json": {
        "eventDetail": {"event": {"name": name}, "stages": stages}}}}}}
    return ('<html><body><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps(doc, ensure_ascii=False) + "</script></body></html>")


def _td_artist_html(artist=None, related=None):
    doc = {"props": {"pageProps": {"__superjsonProps": {"json": {
        "artist": artist or {"id": "a1", "name": "チームA", "createdAt": "2026-12-20T00:00:00.000Z"},
        "artistRelatedEntryNow": related or [
            {"title": "T", "startEventDate": "2026-12-28T00:00:00.000Z", "venueName": "渋谷DESEO"}]}}}}}
    return ('<html><body><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps(doc, ensure_ascii=False) + "</script></body></html>")


def _tiget_payload(accounts=None, desc="", members=None, events=0, name="チームA"):
    return {"status": 200, "data": {"data": {"performer": {
        "id": 1, "name": name, "twitter_accounts": accounts or [],
        "view_customization": {"performer_view_customization": {"description": desc}},
        "members": members or [], "meta": {"events_length": events},
    }}}}


def _team(name, **kw):
    t = {"name": name, "eventCount": 3, "sources": ["portal"], "evidence": ""}
    t.update(kw)
    return t


class ParserTests(unittest.TestCase):
    def test_livepocket_event_parse(self):
        html = _lp_html(
            performers=("チームA", "チームB"), venue="心斎橋VARON", pref="大阪府",
            buttons=("https://x.com/team_a?s=11&t=abc", "https://www.instagram.com/team_a/",
                     "https://www.tiktok.com/@team_a?_t=1", "https://x.com/intent/tweet?url=x"),
            text_links=("https://team-a.example/",),
        )
        ev = tp.parse_livepocket_event(html)
        self.assertEqual(ev["name"], "テストライブ")
        self.assertEqual(ev["venue"], "心斎橋VARON")
        self.assertEqual(ev["pref"], "大阪府")
        self.assertEqual(ev["base"], "大阪")
        self.assertEqual(ev["date"], "2026-12-28")
        self.assertEqual(ev["performers"], ["チームA", "チームB"])
        self.assertEqual(ev["organizer"], "主催者A")
        self.assertEqual(ev["officialLinks"]["x"], ["https://x.com/team_a"])
        self.assertEqual(ev["officialLinks"]["instagram"], ["https://www.instagram.com/team_a/"])
        self.assertEqual(ev["officialLinks"]["tiktok"], ["https://www.tiktok.com/@team_a"])
        self.assertEqual(ev["officialLinks"]["site"], ["https://team-a.example/"])

    def test_livepocket_no_official_links(self):
        ev = tp.parse_livepocket_event(_lp_html(buttons=(), text_links=()))
        self.assertEqual(ev["officialLinks"]["x"], [])
        self.assertEqual(ev["performers"], ["チームA"])

    def test_ticketdive_event_parse(self):
        ev = tp.parse_ticketdive_event(_td_event_html("『プラ祭』"))
        self.assertEqual(ev["name"], "『プラ祭』")
        self.assertEqual(len(ev["stages"]), 1)
        st = ev["stages"][0]
        self.assertEqual(st["venue"], "梅田amHALL")
        self.assertEqual(st["date"], "2026-12-28")
        self.assertEqual(st["artists"], [["a1", "チームA"], ["a2", "チームB"]])

    def test_ticketdive_artist_parse(self):
        pa = tp.parse_ticketdive_artist(_td_artist_html())
        self.assertEqual(pa["artist"]["name"], "チームA")
        self.assertEqual(pa["artist"]["createdAt"], "2026-12-20T00:00:00.000Z")
        self.assertEqual(pa["related"][0]["venue"], "渋谷DESEO")

    def test_tiget_performer_parse_normalizes_x(self):
        p = tp.parse_tiget_performer(_tiget_payload(
            accounts=[{"url": "https://twitter.com/team_a"}, "team_b", "https://x.com/team_a"],
            desc=" 説明 ", members=[{"name": "M1"}], events=12))
        self.assertEqual(p["name"], "チームA")
        self.assertEqual(p["twitterAccounts"], ["https://x.com/team_a", "https://x.com/team_b"])
        self.assertEqual(p["description"], "説明")
        self.assertEqual(p["members"], ["M1"])
        self.assertEqual(p["eventsLength"], 12)

    def test_x_url_helpers(self):
        self.assertEqual(tp.x_handle_from_url("https://twitter.com/Abc_1"), "Abc_1")
        self.assertEqual(tp.x_handle_from_url("https://x.com/intent/tweet?url=x"), "")
        self.assertEqual(tp.x_handle_from_url("https://x.com/abc/status/1"), "")
        self.assertEqual(tp.canonical_x_url("@Abc_1"), "https://x.com/Abc_1")
        self.assertEqual(tp.canonical_x_url("bad handle"), "")

    def test_norm_name_matches_repo_rule(self):
        self.assertEqual(tp.norm_name("ＡＢＣ・テスト！"), "abc・テスト")
        self.assertEqual(tp.norm_name("Ｈｅｌｌｏ　Ｗｏｒｌｄ！"), "helloworld")

    def test_venue_base(self):
        for v, want in (("梅田amHALL", "大阪"), ("心斎橋VARON", "大阪"), ("大阪・堺東Goith", "大阪"),
                        ("渋谷14会場", "東京"), ("Zirco Tokyo", "東京"), ("新宿LOFT", "東京"),
                        ("名古屋RAD HALL", "愛知"), ("HOLIDAY NEXT", "愛知"), ("HeartLand", "愛知"),
                        ("masurao fukuoka", "福岡"), ("DRUM Be-1", "福岡"),
                        ("神戸HarborStudio", "other"), ("", "other")):
            self.assertEqual(tp.venue_base(v), want, v)

    def test_handle_matches_name_strong_only(self):
        yes = [("a_c_e_squad", "A.C.E SQUAD"), ("V2VivaVoyage", "V*2"), ("h_yankeez", "原宿YANKEEZ"),
               ("TOKUSATSU_Boyz", "特撮Boyz"), ("parademia_info", "PARADEMIA"),
               ("sunnycofficial", "SUNNY CIRCLE"), ("seven_deuce_oa", "Seven Deuce"),
               ("___zavage___", "Zavage")]
        no = [("aoni_official", "山根綺"), ("date_joqr", "伊達さゆり"), ("aster_office", "星守紗凪"),
              ("portalgraph", "千愛ももこ"), ("ancientmyth", "Eye"), ("kano_official_k", "香野子"),
              ("hi7_official", "H!☆7"), ("kaito_urahara", "木村海斗")]
        for h, n in yes:
            self.assertTrue(tp.handle_matches_name(h, n), (h, n))
        for h, n in no:
            self.assertFalse(tp.handle_matches_name(h, n), (h, n))

    def test_noise_and_debut_title(self):
        self.assertTrue(tp.is_noise_performer("その他"))
        self.assertTrue(tp.is_noise_performer("シークレットゲスト"))
        self.assertFalse(tp.is_noise_performer("チームA"))
        self.assertTrue(sp.is_debut_title("CHEERiUM デビューライブ「私たち、CHEERiUMです!」"))
        self.assertTrue(sp.is_debut_title("新体制お披露目公演"))
        self.assertFalse(sp.is_debut_title("1st TOUR 大阪公演"))
        self.assertFalse(sp.is_debut_title("デビュー15周年記念ライブ"))
        self.assertFalse(sp.is_debut_title("新衣装お披露目ライブ"))

    def test_derive_base_rule(self):
        from collections import Counter
        self.assertEqual(sp.derive_base(Counter({"東京": 4, "大阪": 1})), ("東京", 4, 5))
        self.assertIsNone(sp.derive_base(Counter({"東京": 1})))            # 1회는 부족
        self.assertIsNone(sp.derive_base(Counter({"東京": 2, "大阪": 2})))  # 혼재
        self.assertIsNone(sp.derive_base(Counter({"京都": 3})))            # 4개 도시 밖
        self.assertIsNone(sp.derive_base(Counter({"東京": 3, "other": 1})))  # 75% < 80%


class CandidateTests(unittest.TestCase):
    def _state(self, lp=None, td=None, artists=None):
        st = sp.load_state(Path("/nonexistent/state.json"))
        st["events"]["livepocket"] = lp or {}
        st["events"]["ticketdive"] = td or {}
        st["artists"]["ticketdive"] = artists or {}
        return st

    def _lp(self, url, performers, x=None, pref="東京都", base="東京", name="EV", venue="渋谷X"):
        return {url: {"fetchedAt": sp.now_iso(), "name": name, "date": "2026-12-28", "venue": venue,
                      "pref": pref, "base": base, "performers": performers, "organizer": "主催",
                      "officialLinks": {"x": x or [], "instagram": [], "tiktok": [],
                                        "youtube": [], "site": []}}}

    def test_base_candidate_and_empty_only(self):
        teams = {"teams": [_team("TeamA"), _team("チームB", base="東京", baseKo="도쿄")]}
        lp = {}
        lp.update(self._lp("https://livepocket.jp/e/a1", ["TeamA"], x=["https://x.com/team_a"]))
        lp.update(self._lp("https://livepocket.jp/e/a2", ["TeamA"]))
        lp.update(self._lp("https://livepocket.jp/e/b1", ["チームB"]))
        lp.update(self._lp("https://livepocket.jp/e/b2", ["チームB"]))
        c = sp.compute_candidates(self._state(lp=lp), teams, {"teams": {}}, [], {})
        names = [x["name"] for x in c["baseCandidates"]]
        self.assertEqual(names, ["TeamA"])          # 이미 base 있는 팀B 는 후보 아님
        self.assertEqual(c["baseCandidates"][0]["base"], "東京")
        self.assertEqual(c["baseCandidates"][0]["baseKo"], "도쿄")
        strong = [x for x in c["xCandidates"] if x["status"] == "candidate-strong"]
        self.assertEqual([x["x"] for x in strong], ["https://x.com/team_a"])

    def test_x_weak_conflict_same_and_unattributed(self):
        teams = {"teams": [_team("あいうえお"), _team("チームB", links={"x": "https://x.com/team_b_old"})]}
        lp = {}
        # 팀은 있지만 handle 이 이름과 약하게만 일치 → weak(자동 반영 안 함)
        lp.update(self._lp("https://livepocket.jp/e/w1", ["あいうえお"], x=["https://x.com/kano_official_k"]))
        lp.update(self._lp("https://livepocket.jp/e/c1", ["チームB"], x=["https://x.com/other_acc"]))
        lp.update(self._lp("https://livepocket.jp/e/s1", ["チームB"], x=["https://x.com/team_b_old"]))
        lp.update(self._lp("https://livepocket.jp/e/m1", ["あいうえお", "チームB"], x=["https://x.com/zzz_unknown"]))
        c = sp.compute_candidates(self._state(lp=lp), teams, {"teams": {}}, [], {})
        weak = [x for x in c["xCandidates"] if x["status"] == "candidate-weak"]
        self.assertEqual([w["name"] for w in weak], ["あいうえお"])
        self.assertEqual(c["xConflicts"][0]["name"], "チームB")
        self.assertEqual(c["xConflicts"][0]["existing"], "https://x.com/team_b_old")
        self.assertEqual(c["xSame"], 1)
        self.assertEqual(c["xUnattributed"], 1)

    def test_multi_performer_handle_attributed_to_one(self):
        teams = {"teams": [_team("TeamA")]}
        lp = self._lp("https://livepocket.jp/e/m2", ["TeamA", "別チーム"], x=["https://x.com/team_a"])
        c = sp.compute_candidates(self._state(lp=lp), teams, {"teams": {}}, [], {})
        self.assertEqual(c["xCandidates"][0]["name"], "TeamA")
        self.assertEqual(c["xCandidates"][0]["status"], "candidate-strong")

    def test_removed_handle_blocked(self):
        teams = {"teams": [_team("0start")]}
        lp = self._lp("https://livepocket.jp/e/r1", ["0start"], x=["https://x.com/0start_u_u"])
        c = sp.compute_candidates(self._state(lp=lp), teams, {"teams": {}}, [], {})
        self.assertEqual(c["xCandidates"], [])
        self.assertEqual(c["xRejectedRemoved"], 1)

    def test_unmatched_team_x_goes_to_unregistered_and_tiers(self):
        teams = {"teams": [_team("チームA")]}
        lp = self._lp("https://livepocket.jp/e/n1", ["Newチーム"], x=["https://x.com/NewTeam"])
        td = {"https://ticketdive.com/event/d1": {
            "fetchedAt": sp.now_iso(), "name": "Newチーム デビューライブ",
            "stages": [{"venue": "渋谷DESEO", "date": "2027-01-10",
                        "artists": [["id1", "Newチーム"]]}]}}
        arts = {"id1": {"createdAt": "2026-12-20T00:00:00+00:00", "name": "Newチーム"}}
        c = sp.compute_candidates(self._state(lp=lp, td=td, artists=arts), teams, {"teams": {}}, [], arts)
        un = c["unregistered"]
        self.assertEqual(len(un), 1)
        self.assertEqual(un[0]["tier"], "debut_event")   # 제목 데뷔 키워드 우선
        self.assertEqual(un[0]["xCandidate"], "https://x.com/NewTeam")
        self.assertEqual(un[0]["baseCandidate"], "東京")
        # 제목에 데뷔 키워드 없고 artist createdAt 최근 → new_artist
        td2 = {"https://ticketdive.com/event/d2": {
            "fetchedAt": sp.now_iso(), "name": "定期公演",
            "stages": [{"venue": "渋谷DESEO", "date": "2027-01-10", "artists": [["id2", "別チーム"]]}]}}
        arts2 = {"id2": {"createdAt": "2026-12-20T00:00:00+00:00", "name": "別チーム"}}
        c2 = sp.compute_candidates(self._state(td=td2, artists=arts2), teams, {"teams": {}}, [], arts2)
        self.assertEqual(c2["unregistered"][0]["tier"], "new_artist")

    def test_alias_row_maps_to_canonical_team(self):
        teams = {"teams": [_team("本名チーム"), _team("別名", aliasOf="本名チーム")]}
        lp = {}
        lp.update(self._lp("https://livepocket.jp/e/x1", ["別名"]))
        lp.update(self._lp("https://livepocket.jp/e/x2", ["本名チーム"]))
        c = sp.compute_candidates(self._state(lp=lp), teams, {"teams": {}}, [], {})
        self.assertEqual(len(c["baseCandidates"]), 1)
        self.assertEqual(c["baseCandidates"][0]["name"], "本名チーム")
        self.assertEqual(c["baseCandidates"][0]["teamKey"], tp.norm_name("本名チーム"))
        self.assertEqual(c["unregistered"], [])


class ApplyTests(unittest.TestCase):
    def _docs(self):
        teams = {"teams": [_team("チームA"), _team("チームB"), _team("ランキング隊")]}
        profiles = {"version": 1, "teams": [{"name": "チームB", "links": {"official": "https://b.example/"}}]}
        social = {"schema": 1, "teams": {}, "counts": {"teams": 0, "x": 0, "instagram": 0, "youtube": 0, "mv": 0}}
        return teams, profiles, social

    def test_apply_fills_empty_only(self):
        teams, profiles, social = self._docs()
        cands = {
            "baseCandidates": [
                {"teamKey": tp.norm_name("チームA"), "name": "チームA", "base": "東京", "baseKo": "도쿄",
                 "top": 3, "total": 3, "sources": ["https://livepocket.jp/e/a1"],
                 "evidence": "출연 회장 분포 東京 3/3 — 東京 3 (LivePocket)"},
                {"teamKey": tp.norm_name("チームB"), "name": "チームB", "base": "大阪", "baseKo": "오사카",
                 "top": 2, "total": 2, "sources": [], "evidence": "x"},
            ],
            "xCandidates": [
                {"teamKey": tp.norm_name("チームA"), "name": "チームA", "x": "https://x.com/team_a",
                 "handle": "team_a", "match": "strong", "status": "candidate-strong",
                 "eventUrl": "https://livepocket.jp/e/a1"},
            ],
            "xConflicts": [],
        }
        state = sp.load_state(Path("/nonexistent/x.json"))
        stats = sp.apply_fills(profiles, teams, social, cands, state, "2026-12-28T13:00:00+09:00")
        self.assertEqual(stats["baseApplied"], 2)
        self.assertEqual(stats["xApplied"], 1)
        ta = next(t for t in teams["teams"] if t["name"] == "チームA")
        tb = next(t for t in teams["teams"] if t["name"] == "チームB")
        self.assertEqual(ta.get("base"), "東京")
        self.assertEqual(ta.get("baseKo"), "도쿄")
        self.assertEqual(ta["links"]["x"], "https://x.com/team_a")
        self.assertEqual(tb.get("base"), "大阪")
        pa = next(p for p in profiles["teams"] if p["name"] == "チームA")
        self.assertEqual(pa["base"], "東京")
        self.assertEqual(pa["links"], {"x": "https://x.com/team_a"})
        # 기존 값(チームB official 링크) 보존
        pb = next(p for p in profiles["teams"] if p["name"] == "チームB")
        self.assertEqual(pb["links"]["official"], "https://b.example/")
        self.assertEqual(social["teams"][tp.norm_name("チームA")]["x"], "https://x.com/team_a")
        self.assertEqual(social["counts"]["x"], 1)

    def test_apply_skips_existing_values_and_held(self):
        teams, profiles, social = self._docs()
        teams["teams"].append(_team("チームC", links={"x": "https://x.com/existing"}, base="東京", baseKo="도쿄"))
        cands = {
            "baseCandidates": [
                {"teamKey": tp.norm_name("ランキング隊"), "name": "ランキング隊", "base": "東京",
                 "baseKo": "도쿄", "top": 3, "total": 3, "sources": [], "evidence": "e"},
            ],
            "xCandidates": [
                {"teamKey": tp.norm_name("チームC"), "name": "チームC", "x": "https://x.com/other",
                 "handle": "other", "match": "strong", "status": "candidate-strong",
                 "eventUrl": "https://livepocket.jp/e/c1"},
            ],
            "xConflicts": [],
        }
        state = sp.load_state(Path("/nonexistent/x.json"))
        hold = {tp.norm_name("ランキング隊")}
        stats = sp.apply_fills(profiles, teams, social, cands, state, "2026-12-28T13:00:00+09:00",
                               hold_keys=hold)
        self.assertEqual(stats["baseApplied"], 0)
        self.assertEqual(stats["baseHeld"], 1)
        self.assertEqual(stats["xApplied"], 0)   # 이미 x 있음 → 덮어쓰지 않음
        self.assertEqual(cands["xCandidates"][0].get("applied"), None)
        tc = next(t for t in teams["teams"] if t["name"] == "チームC")
        self.assertEqual(tc["links"]["x"], "https://x.com/existing")

    def test_dump_profiles_doc_one_team_per_line(self):
        doc = {"version": 1, "note": "n", "teams": [{"name": "A", "base": "東京"},
                                                    {"name": "B", "links": {"x": "https://x.com/b"}}]}
        text = sp.dump_profiles_doc(doc)
        self.assertIn('    {"name": "A", "base": "東京"},', text)
        self.assertEqual(json.loads(text), doc)


class StateAndListTests(unittest.TestCase):
    def test_state_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "state.json"
            st = sp.load_state(p)
            st["events"]["livepocket"]["https://livepocket.jp/e/x"] = {"name": "E", "performers": ["A"]}
            st["applied"]["base"]["a"] = {"base": "東京"}
            sp.save_state(p, st)
            back = sp.load_state(p)
            self.assertEqual(back["events"]["livepocket"]["https://livepocket.jp/e/x"]["name"], "E")
            self.assertEqual(back["applied"]["base"]["a"]["base"], "東京")
            self.assertEqual(back["schema"], 1)

    def test_url_lists_and_tiget_portal(self):
        lp_doc = {"entries": {"https://livepocket.jp/e/abc": {}, "https://other/xx": {}}}
        self.assertEqual(sp.livepocket_urls(lp_doc), ["https://livepocket.jp/e/abc"])
        td_doc = {"entries": {"https://ticketdive.com/event/K1": {}, "https://t-dv.com/K2": {},
                              "https://ticketdive.com/event/K1": {}}}
        self.assertEqual(sp.ticketdive_urls(td_doc),
                         ["https://ticketdive.com/event/K1", "https://ticketdive.com/event/K2"])
        portal = {"events": [
            {"detailUrl": "https://idolgenba.com/x", "ticketLinks": [{"url": "https://tiget.net/events/123"}],
             "venue": "梅田amHALL", "lineup": ["A", "B"], "start": "2026-12-28", "artist": "T"},
            {"detailUrl": "https://livepocket.jp/e/x", "ticketLinks": []},
        ]}
        tg = sp.tiget_events_from_portal(portal)
        self.assertEqual(len(tg), 1)
        self.assertEqual(tg[0]["url"], "https://tiget.net/events/123")
        self.assertEqual(tg[0]["lineup"], ["A", "B"])

    def test_candidates_csv_rows_header(self):
        rows = sp.candidates_csv_rows({"baseCandidates": [], "xCandidates": [], "unregisteredCandidates": []})
        self.assertEqual(rows[0], ["팀명", "구분", "출연 티켓 페이지 URL", "공식 X URL", "거점", "근거"])

    def test_forbidden_domain_and_removed_handle_helpers(self):
        self.assertTrue(lp.is_forbidden_url("https://liveidol.blog/group/1"))
        self.assertTrue(lp.is_forbidden_url("https://idol-report.com/x"))
        self.assertTrue(lp.is_removed_handle("0start_u_u"))
        self.assertTrue(lp.is_removed_handle("https://x.com/ai_festive"))


if __name__ == "__main__":
    unittest.main()
