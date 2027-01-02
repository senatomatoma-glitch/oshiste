"""🏆 오시스테 멤버·그룹 X 팔로워 랭킹 오프라인 검증.

대상: data/idol_member_followers.json · ranking.html · ranking-ja.html ·
      assets/ranking.css · assets/ranking.js · scripts/sync_member_followers.py · 상단 네비 링크.

표준 라이브러리만 쓴다(네트워크·브라우저 없음).
"""
import datetime
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:  # 자동 갱신 라이브 데이터 불변식 헬퍼 (테스트 전용)
    import _live_invariants as live
except ImportError:  # python3 -m unittest tests.xxx 로 실행할 때
    from tests import _live_invariants as live
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402
import sync_member_followers as followers  # noqa: E402

HANGUL = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3131-\u318f]")
JA = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
LD_RE = re.compile(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>')
JST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime(2026, 12, 28, 5, 30, tzinfo=JST)


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def head_of(text: str) -> str:
    return text.split("</head>", 1)[0]


def meta(head: str, attr: str, name: str):
    m = re.search(r'<meta %s="%s" content="([^"]*)">' % (attr, re.escape(name)), head)
    return m.group(1) if m else None


class MemberFollowersDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(read("data/idol_member_followers.json"))
        cls.members = cls.doc["members"]
        cls.teams = cls.doc["teams"]
        cls.profiles = json.loads(read("data/idol_team_profiles.json"))
        cls.by_team = {t["name"]: t for t in cls.profiles["teams"] if t.get("name")}
        cls.total_profiles = sum(len(t.get("memberProfiles") or []) for t in cls.profiles["teams"])

    def test_file_is_real_collected_data_not_sample(self):
        doc = self.doc
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["version"], 1)
        self.assertIs(doc["isSample"], False)
        self.assertEqual(doc["note"], followers.REAL_NOTE)
        self.assertNotIn("샘플", doc["note"])
        self.assertRegex(doc["checkedAt"], r"^\d{4}-\d{2}-\d{2}$")
        # 기준 시각은 YYYY-MM-DD HH:MM JST 로 고정 표기
        self.assertRegex(doc["checkedAtLabel"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2} JST$")
        self.assertRegex(doc["checkedAtLatest"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+09:00$")
        self.assertEqual(doc["checkedAt"], doc["checkedAtLabel"][:10])
        self.assertEqual(doc["checkedAt"], doc["checkedAtLatest"][:10])
        self.assertRegex(doc["generatedAt"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+09:00$")
        # 실제 수집분(6,483/7,072) — 사실값과 카운트가 서로 맞는다
        # (2026-12-28 새 소스 병합으로 memberProfiles 233명 증가: 6,854→7,087 → 7,104)
        # (2026-12-28 아카네 전수 QA 별칭 병합 8팀: 같은 팀의 별칭 프로필에 중복돼 있던 memberProfiles 32명을
        #  정본 프로필로 합쳐 7,104→7,072. 수집된 멤버 랭킹(6,439명)은 그대로.)
        # (2026-12-28 T-398 lit.link 멤버 파싱: MYUZAI 6명 · 推さめなら推させてみようホトトギス 4명 = +10 → 7,082.
        #  팔로워 미수집 멤버라 collected 6,216 · ratio 0.8777 로만 반영.)
        # (2026-12-28 T-397 유키 95팀 병합: 확실한 멤버 48명(21팀) 추가 → 7,130 · ratio 0.8718.
        #  보류(오연결 6·불확실 멤버 5·CleeeaN·アレキサンドライト·JiggyJade·K-pop 솔로 6)는 제외. 팔로워 미수집.)
        # (2026-12-28 T-400 유키 신규 멤버 317명 팔로워 2차 병합: 성공 306명 반영 → 6,462명·1,267팀 · collected 6,522 ·
        #  ratio 0.9147. protected 2 · not_found 9 는 상태값만 보존.)
        # (2026-12-28 T-397 실사 확정분 + K-POP 솔로 6팀: 확정 멤버 20명 + K-POP 6명 = +26 → 7,156 · ratio 0.9114.
        #  K-POP 솔로 6팀은 excludeFromRanking=true(팀·멤버) 로 랭킹 제외, 月深乃絢 은 AVAM 별칭으로 통합.)
        # (2026-12-28 T-402 テディアンドロイド 7명 + V계 밴드 5팀 23명(ジグソウ 4·月時雨に花束を 4·FUR 5·蜈蚣 5·ミスイ 5) = +30 → 7,186.
        #  새 멤버는 유키 팔로워 미조회 라 팔로워 숫자는 넣지 않음(가짜 숫자 금지) — collected 6,522 그대로, ratio 0.9076.)
        # (2026-12-29 라운드2 스캔 병합: 신규 43팀 멤버 43명 + 기존 빈칸 보강 19명(Sucré･Box! 5·WAAARZ 7·ネロ 7) = +62 → 7,734.
        # (2026-12-29 Historia·Love Holic(Sugar Fairy) 공식 프로필 보강: Historia 3명 + Love Holic 6명 = +9 → 7,743.
        #  팔로워 미수집이라 collected 6,522 그대로 — ratio 0.8501→0.8433.)
        # (2026-12-29 佐伯七海 → AVAM 별칭 통합: 정본 AVAM memberProfiles 에 있는 6명 사본 제거 → 7,737 · ratio 0.8430.)
        # (2026-12-29 라운드3 스캔 병합: 신규 18팀 중 Morpho 5 + Poifull 5 + ぱっちわーく 9 = +19 → 7,756.
        #  HFGP osaka 상위 레코드는 subUnits 만 두고 memberProfiles 없음(중복 집계 금지). 팔로워 미수집 — collected 6,522 그대로, ratio 0.8409.)
        # (2026-12-29 라운드4 스캔 병합: 신규 4팀 ゆるっと革命団 8·藍色アステリズム 3·恋情アークライト 4·PRECODE 3
        #  + Bybe物語 멤버 4 보강 = +22 → 7,778. 팔로워 미수집 — collected 6,522 그대로, ratio 0.8385.)
        # (2026-12-29 라운드5 스캔 병합: ≠ME 신멤버 3명(林澪花·宮野陽菜·吉野心春) + 大スッキ♡新党！ 運命かえで = +4,
        #  藍色アステリズム 三森みな -1 · 恋情アークライト 藍川さゆ·兎乃みみ -2 → 7,779 · ratio 0.8384.
        #  ≠ME 팀 memberCount 12→15(partialTeams 131→132), collected 6,522 그대로.)
        # (2026-12-29 라운드6 스캔 병합: members 보강 = the Nulls にべ子 +1 · ハイシーユース 久保田もも +1 ·
        #  RAD SUPERIORS 5 · Sakura Bloom Superiors 5 · スプラウト学園 5 = +17 → 7,796 · ratio 0.8366.
        #  팔로워 미수집이라 collected 6,522 그대로, partialTeams 133→135(the Nulls 3→4 · ハイシーユース 10→11).)
        # (2026-12-29 라운드6 커밋2 — ≠ME 菅波 美玲(rank 61 · 138,093) 졸업 정리: members 6,462→6,461 · collected 6,522→6,521 ·
        #  totalMembers 7,796→7,795 · ratio 0.8366 · membersMajor 146→145 · ≠ME counted 12→11 · followersSum 1,946,114→1,808,021 ·
        #  팀 랭킹 3위→4위(FRUITS ZIPPER 에 역전). partialTeams 135 그대로.)
        # (2026-12-29 라운드7 스캔 병합 — 島村嬉唄(きゅるりんってしてみて · rank 75 · 120,918) 탈퇴 ·
        #  エンジェルリリア(ハイシーユース · rank 6130 · 255) 제외: members 6,461→6,459 · collected 6,521→6,519 ·
        #  totalMembers 7,795→7,864(신규 프로필 high 23팀 memberProfiles +70 · 島村 −1) · ratio 0.829 ·
        #  membersMajor 145→477(B 42팀 312 + i☆Ris 5 + iLiFE! 7 + 高嶺のなでしこ 8) · teamsMajor 11→56 ·
        #  팀 랭킹 きゅるりんってしてみて 12→13위 · ハイシーユース 372→375위. partialTeams 135 그대로.)
        # (2026-12-29 라운드8 스캔 병합: 신규 프로필 high 3 중 がおがおfluffy 2명 · BABY HEART 4명 = +6 → 7,870 ·
        #  ratio 0.829→0.8283. 팔로워 미수집이라 collected 6,519 · 랭킹 tierCounts 그대로.)
        # (2026-12-29 라운드9: 晴れのち恋 공식 X 근거로 members 7명·memberProfiles 7명 보완 = +5 → 7,875 ·
        #  ratio 0.8283→0.8278. 팔로워 미수집이라 collected 6,519·랭킹 순위 그대로.)
        # (2026-12-29 유키 1/4 조회 전 보완: SIR 7·椿あやね 1·HANA 7·二宮和也 1 memberProfiles +16 → 7,891 ·
        #  ratio 0.8278→0.8261. 팔로워 미수집이라 collected 6,519·랭킹 순위 그대로.)
        live.assert_member_followers_invariants(self)
        self.assertEqual(doc["coverage"]["totalMembers"], self.total_profiles)
        self.assertEqual(doc["coverage"]["uniqueMembers"], len(self.members))
        self.assertEqual(doc["counts"]["members"], len(self.members))
        self.assertEqual(doc["counts"]["teams"], len(self.teams))
        self.assertEqual(doc["counts"]["collected"], doc["coverage"]["collected"])
        self.assertEqual(doc["counts"]["totalMembers"], doc["coverage"]["totalMembers"])
        self.assertGreaterEqual(doc["coverage"]["collected"], 1000)
        self.assertLessEqual(doc["coverage"]["collected"], doc["coverage"]["totalMembers"])
        self.assertAlmostEqual(doc["coverage"]["ratio"],
                               round(doc["coverage"]["collected"] / doc["coverage"]["totalMembers"], 4), places=4)
        # followers null 등 제외 건수는 상태별로만 기록(null 을 0으로 바꾸지 않는다)
        self.assertIsInstance(doc["coverage"]["excluded"], dict)
        # 2026-12-28 10:18 JST 유키 전수 재수집(result_유키_2026-12-28.json, 6,796행) + 13:08 JST T-400 신규 317행 반영
        #   성공 6,522행 / 실패 95행(not_found 88 · suspended 7) / 예외 496행(protected 55 · no_handle 441)
        #   (T-400: 성공 306 · protected 2 · not_found 9)
        # 2026-12-29 유키 #114084: artist 3팀(朝練ガールズ·すごいバンド名にしたかった。·哲誠) 멤버 9명 제외 → kpop_guard 9.
        # 2026-12-30 유키 #114119 전수 재조회(result_유키_2026-12-29.json, 7,891행) — 성공 7,145 · 실패 112(not_found 104·suspended 8) ·
        #  예외 634(no_handle 573·protected 61). excludeFromRanking 53명(artist 32·NO SEED 7·K-POP 6·BABY HEART 4·Baby DONT Cry 4) 중
        #  41명은 숫자가 있어 exclude_from_ranking, 12명(protected 7·no_handle 5)은 followers null 이라 상태값으로 먼저 분류된다.
        #  artist 3팀 9명도 결과 파일에 excludeFromRanking=true(artist) 로 들어와 kpop_guard 대신 exclude_from_ranking 에 잡힌다.
        # 2026-12-30 #114357 二宮和也(ARASHI 해체 후 솔로 가수·배우)를 artist·excludeFromRanking=true 로 정정 → kpop_guard 1
        #  (프로필이 artist·제외 플래그라 결과 파일의 excludeFromRanking=false 보다 팀·멤버 가드가 먼저 작동).
        self.assertEqual(doc["coverage"]["excluded"], {
            "exclude_from_ranking": 41, "no_handle": 573, "not_found": 104, "suspended": 8, "protected": 61,
            "kpop_guard": 36, "no_profile_x": 1})  # 2026-12-30 QA: Buzzer01&. 4명 artist 제외 추가(1→5) · 2026-12-31 미성년·주니어 보호 팀·멤버 30명 제외(+30) · 2027-01-03 P0·P1 Pixy 공용 X(팀 공식 계정) 멤버 레코드 제거 → no_profile_x 1
        self.assertIsNone(doc["coverage"]["excluded"].get("zero_or_invalid"))  # 공개 0명 0
        # (2026-12-29 라운드6 커밋2 ≠ME 菅波 美玲 제거로 6,522→6,521 — uniqueMembers 6,462→6,461)
        # (2026-12-29 라운드7 島村嬉唄 · エンジェルリリア 제거로 6,521→6,519 — uniqueMembers 6,461→6,459)
        # (2026-12-29 유키 #114084 artist 3팀 멤버 9명 제거로 6,519→6,510 — uniqueMembers 6,459→6,450)
        # (2026-12-30 유키 #114119 전수 재조회로 collected 6,510→7,103 · uniqueMembers 6,450→7,002 · teams 1,264→1,392 ·
        #  ratio 0.825→0.9001. 급변 가드 quarantine 1명(ic_usagi サラ 262→366, +39.7%).)
        # (2026-12-30 #114278/#114280/#114296: あまいものつめあわせ 中村みずき(22,131) 졸업 제거 → collected 7,103→7,102 · members −1.
        #  #114357 二宮和也 artist·랭킹 제외 → collected −1 · members −1 · teams −1 · teamsMajor −1.
        #  ⇒ collected 7,101 · members 7,000 · teams 1,391 · ratio 0.8999 · quarantine 1(ic_usagi, 보류 유지).)
        # 2026-12-30 QA: Buzzer01&. artist 제외 → collected 7,097 · members 6,996 · teams 1,390.
        # 2026-12-31 미성년·주니어 보호 팀 5팀·멤버 30명 랭킹 제외 → collected 7,067 · members 6,966 · teams 1,385.
        self.assertEqual(doc["coverage"]["uniqueMembers"], len(self.members))
        self.assertEqual(doc["counts"]["quarantined"], len(doc["quarantine"]))
        self.assertGreaterEqual(len(self.members), 1000)
        self.assertGreaterEqual(len(self.teams), 100)
        # 전체 / 메이저 / 지하 필터용 tier — 확실한 메이저 목록만 major, 나머지는 자동 underground
        self.assertEqual(doc["tierNote"], followers.TIER_NOTE)
        self.assertIn("오시스테 자체 기준", doc["tierNote"])
        self.assertIn("추후 보정", doc["tierNote"])
        self.assertGreater(doc["tierCounts"]["membersMajor"], 0)
        self.assertGreater(doc["tierCounts"]["membersUnderground"], doc["tierCounts"]["membersMajor"])
        self.assertGreater(doc["tierCounts"]["teamsMajor"], 0)
        self.assertGreater(doc["tierCounts"]["teamsUnderground"], 0)
        self.assertEqual(doc["tierCounts"]["membersMajor"], sum(1 for m in self.members if m["tier"] == "major"))
        self.assertEqual(doc["tierCounts"]["membersUnderground"], sum(1 for m in self.members if m["tier"] == "underground"))
        self.assertEqual(doc["tierCounts"]["teamsMajor"], sum(1 for x in self.teams if x["tier"] == "major"))
        self.assertEqual(doc["tierCounts"]["teamsUnderground"], sum(1 for x in self.teams if x["tier"] == "underground"))

    def test_photo_coverage_top100_and_explicit_exceptions_only(self):
        """📷 빈 사진 규칙(2026-12-30): 랭킹 멤버 7,000/7,000 전원 사진 보유 — 빈 사진 예외 0."""
        gaps = followers.photo_gaps(self.doc)
        self.assertEqual(gaps["top"], [])
        # TOP 100 안에서는 예외도 불허
        self.assertEqual(gaps["unexpected"], [])  # 명시 예외 밖의 빈 사진 0
        self.assertEqual(gaps["empty"], [])      # 2026-12-29 あまでじ 마지막 2명 보강 → 빈 사진 0 · 예외 목록 비움
        # 2026-12-30 유키 #114119 랭킹 갱신으로 새로 들어온 멤버 17명(TOP100 #91 兎遊 포함) → 공식 X 아바타로 보강
        # (fxtwitter 400x400 5명 · unavatar 12명, 300x300 webp) → 빈 사진 0 유지.
        self.assertEqual(set(followers.PHOTO_EMPTY_EXCEPTIONS), set())
        top100 = [m for m in self.members if m["rank"] <= 100]
        self.assertEqual(len(top100), 100)
        for m in top100:
            self.assertTrue(str(m.get("photo") or "").strip(), (m["rank"], m["name"]))
            p = ROOT / m["photo"]
            self.assertTrue(p.is_file() and p.stat().st_size > 500, m["photo"])
        # 2026-12-28 공식 보강: #4 ちとせよしの 포함 21명 사진 채움(빈 사진 23 → 2)
        #  → 2026-12-30 랭킹 갱신으로 二宮和也(2,966,783) 1위 진입, ちとせよしの 5위.
        #  → 2026-12-30 #114357 二宮和也를 artist·랭킹 제외 → 1위는 =LOVE 佐々木舞香(585,807), ちとせよしの 4위.
        by_rank = {m["rank"]: m for m in self.members}
        self.assertEqual(by_rank[1]["name"], "佐々木舞香")
        self.assertEqual(by_rank[1]["team"], "=LOVE")
        self.assertEqual(by_rank[4]["name"], "ちとせよしの")
        self.assertEqual(by_rank[4]["photo"], "assets/teams/amatsume111-m4.webp")
        self.assertTrue((ROOT / by_rank[4]["photo"]).is_file())
        # 2027-01-03 숨은 대어 배치 19명 편입으로 #90 은 汐見まとい(사진 보유 · 로컬 파일 존재) — 모든 랭크 사진 채움 확인
        self.assertEqual(by_rank[90]["name"], "汐見まとい")
        self.assertTrue(by_rank[90].get("photo"))
        self.assertTrue((ROOT / by_rank[90]["photo"]).is_file())
        self.assertNotIn("二宮和也", {m["name"] for m in self.members})
        self.assertLessEqual(len(gaps["empty"]), 2)

    def test_photo_gaps_flags_new_empty_photo_and_top100_violation(self):
        # 새로 빈 사진이 생기면(명시 예외 밖) unexpected 로 잡히고, TOP 100 안이면 top 으로도 잡힌다.
        doc = {"members": [
            {"rank": 1, "team": "=LOVE", "name": "A", "photo": "assets/teams/a.webp"},
            {"rank": 2, "team": "=LOVE", "name": "B", "photo": ""},
            {"rank": 150, "team": "あまでじ", "name": "ねむ", "photo": ""},
            {"rank": 151, "team": "あまでじ", "name": "しの"},
            {"rank": 152, "team": "新チーム", "name": "C", "photo": " "},
        ]}
        gaps = followers.photo_gaps(doc)
        self.assertEqual([m["rank"] for m in gaps["empty"]], [2, 150, 151, 152])
        self.assertEqual([m["rank"] for m in gaps["top"]], [2])
        # 2026-12-29 あまでじ 2명 보강으로 예외 목록이 비었다 → 빈 사진은 모두 unexpected 로 잡힌다.
        self.assertEqual([m["rank"] for m in gaps["unexpected"]], [2, 150, 151, 152])
        self.assertEqual(followers.PHOTO_TOP_REQUIRED, 100)

    def test_x_url_normalized_twitter_to_x(self):
        # 2026-12-28 규칙: twitter.com/<handle> → x.com/<handle> 정규화
        self.assertEqual(followers.valid_x_url("https://twitter.com/chitose_yoshino"),
                         "https://x.com/chitose_yoshino")
        self.assertEqual(followers.valid_x_url("https://mobile.twitter.com/Some_One/?s=20"),
                         "https://x.com/Some_One")
        self.assertEqual(followers.valid_x_url("https://www.twitter.com/Abc_1/"), "https://x.com/Abc_1")
        self.assertEqual(followers.valid_x_url("http://twitter.com/foo"), "https://x.com/foo")
        self.assertEqual(followers.valid_x_url("https://x.com/Someone/status/123"),
                         "https://x.com/Someone/status/123")
        self.assertEqual(followers.valid_x_url("https://instagram.com/foo"), "")
        self.assertEqual(followers.valid_x_url(""), "")
        # 라이브 프로필에 옛 twitter.com 링크가 남아 있지 않는다(멤버 개인 X 전수)
        raw = read("data/idol_team_profiles.json")
        self.assertNotIn("twitter.com/", raw)
        for t in self.profiles["teams"]:
            for m in t.get("memberProfiles") or []:
                if m.get("xUrl"):
                    self.assertRegex(m["xUrl"], r"^https://x\.com/[A-Za-z0-9_]{1,30}$", (t.get("name"), m.get("name")))

    def test_members_unique_ranked_and_profile_linked(self):
        ranks = [m["rank"] for m in self.members]
        self.assertEqual(ranks, list(range(1, len(self.members) + 1)))
        followers_seq = [m["followers"] for m in self.members]
        self.assertEqual(followers_seq, sorted(followers_seq, reverse=True))
        handles = [m["handle"] for m in self.members]
        self.assertEqual(len(handles), len(set(handles)))  # 멤버 탭은 사람(handle) 단위 중복 정리
        for m in self.members:
            for key in ("name", "nameKo", "team", "handle", "followers", "photo", "category"):
                self.assertIn(key, m, m.get("handle"))
            self.assertIsInstance(m["followers"], int)  # null·문자열이 0으로 바뀌어 들어오지 않는다
            self.assertGreater(m["followers"], 0)  # 0명(점거·비활성)은 랭킹에 올리지 않는다
            self.assertNotEqual(m["xUrl"], "https://x.com/0start_u_u")  # 점거 계정 링크 제거
            self.assertRegex(m["handle"], r"^[a-z0-9_]{1,30}$")
            self.assertEqual(m["xUrl"], "https://x.com/" + m["handle"])
            self.assertIn(m["category"], ("major", "underground", None))
            self.assertIn(m["tier"], ("major", "underground"))
            self.assertIsNone(JA.search(m["nameKo"]), m["nameKo"])
            self.assertIsNone(HANGUL.search(m["handle"]), m["handle"])
            # 사진 커버리지 규칙(2026-12-28): 빈 사진은 명시 예외만, 사진이 있으면 로컬 파일이 실제로 있어야 한다.
            if str(m.get("photo") or "").strip():
                self.assertTrue((ROOT / m["photo"]).is_file(), m["photo"])
            else:
                self.assertIn((m["team"], m["name"]), followers.PHOTO_EMPTY_EXCEPTIONS, (m["team"], m["name"]))
            team = self.by_team.get(m["team"])
            self.assertIsNotNone(team, m["team"])
            team_handles = {followers.norm_handle(p.get("xUrl")) for p in (team.get("memberProfiles") or [])}
            self.assertIn(m["handle"], team_handles, (m["team"], m["handle"]))
        # 상위권에 메이저(=LOVE·FRUITS ZIPPER 등)와 지하가 함께 있다 — tier 가 명시 메이저 목록대로 붙는다
        self.assertIn("=LOVE", {m["team"] for m in self.members[:15]})
        self.assertEqual({m["tier"] for m in self.members[:15]}, {"major", "underground"})
        by_team_tier = {m["team"]: m["tier"] for m in self.members}
        for name in ("=LOVE", "≠ME", "≒JOY", "FRUITS ZIPPER", "CUTIE STREET", "CANDY TUNE", "AKB48", "STU48",
                     "iLiFE!", "i☆Ris", "高嶺のなでしこ"):  # 2026-12-29 라운드7 배지 정합화로 C·i☆Ris 도 major
            self.assertEqual(by_team_tier[name], "major", name)
        for name in ("KAWAII LAB. MATES",):  # 모호한 팀은 억지로 major 에 넣지 않는다
            self.assertEqual(by_team_tier[name], "underground", name)

    def test_ranking_team_photos_all_filled_2026_12_29(self):
        # 2026-12-29 빈 사진 1차 보강: 랭킹 팀(1,267팀) 빈 사진 18 → 0.
        # 2026-12-30 랭킹 갱신(1,392팀): 새로 들어온 PRECODE(다이안나프로젝트)만 사진이 없다 — 유닛 단독 공식 X·아티스트 사진 미발견(합류 공식 계정 @diannapro 는 fxtwitter 404).
        # 2027-01-02 유키 T-460/463 으로 SnowDream 이 X 랭킹에 편입 — 유닛 공식 사진은 확인 전이라 빈칸 유지(추측 사진 금지).
        empty = [t["name"] for t in self.teams if not str(t.get("photo") or "").strip()]
        self.assertEqual(empty, ["PRECODE", "SnowDream"])
        for name in ("LYSLIY", "BELLRING少女ハート", "開歌-かいか-", "I.VILL", "MANATY", "MYUZAI"):
            t = next(x for x in self.teams if x["name"] == name)
            self.assertTrue((ROOT / t["photo"]).is_file(), (name, t["photo"]))

    def test_team_partial_rule_and_aggregation(self):
        self.assertEqual([t["rank"] for t in self.teams], list(range(1, len(self.teams) + 1)))
        sums = [t["followersSum"] for t in self.teams]
        self.assertEqual(sums, sorted(sums, reverse=True))
        members_by_team = {}
        for m in self.members:
            members_by_team.setdefault(m["teamKey"], []).append(m)
        total_counted = 0
        for t in self.teams:
            for key in ("name", "photo", "followersSum", "memberCount", "countedMembers",
                        "partial", "officialX", "officialXFollowers", "category", "tier"):
                self.assertIn(key, t, t["name"])
            rows = members_by_team.get(t["teamKey"], [])
            self.assertIsInstance(t["followersSum"], int)
            self.assertGreaterEqual(t["followersSum"], 0)
            self.assertGreaterEqual(t["countedMembers"], len(rows), t["name"])
            self.assertGreaterEqual(t["memberCount"], t["countedMembers"], t["name"])
            self.assertEqual(t["partial"], t["countedMembers"] < t["memberCount"], t["name"])
            # 대표 팀으로 표시된 멤버 합계는 팀 합계 이하(두 팀 등록 멤버는 합계에 양쪽 다 들어감)
            self.assertGreaterEqual(t["followersSum"], sum(m["followers"] for m in rows), t["name"])
            self.assertIn(t["category"], ("major", "underground", None))
            self.assertIn(t["tier"], ("major", "underground"))
            # 2026-12-29 빈 사진 1차 보강: 랭킹 팀 사진 18→0 — photo 가 있으면 로컬 파일이 실제로 있어야 한다.
            if str(t.get("photo") or "").strip():
                self.assertTrue((ROOT / t["photo"]).is_file(), t["photo"])
            prof = self.by_team[t["name"]]
            total = prof.get("memberCount") or len(prof.get("members") or []) or len(prof.get("memberProfiles") or [])
            self.assertEqual(t["memberCount"], max(total, len(prof.get("memberProfiles") or [])), t["name"])
            if t["officialX"] is not None:
                self.assertRegex(t["officialX"], r"^https://x\.com/")
            self.assertIsNone(t["officialXFollowers"])  # 아직 공식 X 팔로워 수집값 없음(null)
            total_counted += t["countedMembers"]
        # 각 수집 행은 한 팀 버킷에만 들어가고, 중복 정리된 멤버 수보다는 많거나 같다
        self.assertLessEqual(total_counted, self.doc["coverage"]["collected"])
        self.assertGreaterEqual(total_counted, self.doc["counts"]["members"])
        # 두 표시 규칙(전체 집계·일부 집계)을 모두 보여 준다.
        self.assertGreaterEqual(sum(1 for t in self.teams if t["partial"]), 1)
        self.assertGreaterEqual(sum(1 for t in self.teams if not t["partial"]), 1)
        self.assertEqual(self.doc["counts"]["partialTeams"], sum(1 for t in self.teams if t["partial"]))
        self.assertEqual(self.doc["counts"]["fullTeams"], sum(1 for t in self.teams if not t["partial"]))

    def test_region_tagged_from_base_only(self):
        # 지역 필터 — 팀 프로필의 활동 거점(base) 표기만으로 분류(추측 금지)
        self.assertEqual(self.doc["regionNote"], followers.REGION_NOTE)
        self.assertEqual(followers.region_of({"base": "東京"}), "tokyo")
        self.assertEqual(followers.region_of({"base": "大阪"}), "osaka")
        self.assertEqual(followers.region_of({"base": "名古屋、大阪"}), "osaka")
        # 2026-12-28 세나님 확정: 나고야(愛知·名古屋)·후쿠오카(福岡·博多) 별도 지역
        self.assertEqual(followers.region_of({"base": "愛知"}), "nagoya")
        self.assertEqual(followers.region_of({"base": "名古屋"}), "nagoya")
        self.assertEqual(followers.region_of({"baseKo": "아이치"}), "nagoya")
        self.assertEqual(followers.region_of({"baseKo": "나고야"}), "nagoya")
        self.assertEqual(followers.region_of({"base": "福岡"}), "fukuoka")
        self.assertEqual(followers.region_of({"base": "博多"}), "fukuoka")
        self.assertEqual(followers.region_of({"baseKo": "후쿠오카"}), "fukuoka")
        self.assertEqual(followers.region_of({"baseKo": "하카타"}), "fukuoka")
        self.assertEqual(followers.region_of({"base": "関西"}), "other")
        self.assertEqual(followers.region_of({"baseKo": "도쿄"}), "tokyo")
        self.assertEqual(followers.region_of({}), "unknown")
        self.assertEqual(followers.region_of({"base": "  "}), "unknown")
        self.assertEqual(followers.REGIONS, ("osaka", "tokyo", "nagoya", "fukuoka", "other", "unknown"))
        for t in self.teams:
            prof = self.by_team[t["name"]]
            self.assertIn(t["region"], followers.REGIONS, t["name"])
            self.assertEqual(t["region"], followers.region_of(prof), t["name"])
            self.assertEqual(t.get("base"), str(prof.get("base") or "").strip())
            if not (prof.get("base") or "").strip():
                self.assertEqual(t["region"], "unknown", t["name"])  # 미기재는 추측하지 않는다
        team_region = {t["teamKey"]: t["region"] for t in self.teams}
        for m in self.members:
            self.assertEqual(m["region"], team_region[m["teamKey"]], m["handle"])
        counts = {r: sum(1 for t in self.teams if t["region"] == r) for r in followers.REGIONS}
        self.assertGreater(counts["tokyo"], 0)
        self.assertGreater(counts["osaka"], 0)
        self.assertGreater(counts["nagoya"], 0)    # 愛知·名古屋 팀
        self.assertGreater(counts["fukuoka"], 0)   # 福岡·博多 팀
        self.assertGreater(counts["other"], 0)
        self.assertEqual(sum(counts.values()), len(self.teams))

    def test_kpop_solo_excluded_from_ranking_and_flagged(self):
        # 2026-12-28 세나님 확정: K-POP 솔로 6팀은 excludeFromRanking=true(팀·멤버 모두) — 랭킹에 절대 넣지 않는다.
        kpop = ("태연 (소녀시대)", "서은광 (비투비)", "아이유", "이준호 (2PM)", "정은지 (에이핑크)", "J.Y. Park")
        for name in kpop:
            prof = self.by_team[name]
            self.assertIs(prof.get("excludeFromRanking"), True, name)
            mp = prof.get("memberProfiles") or []
            self.assertTrue(mp, name)
            for m in mp:
                self.assertIs(m.get("excludeFromRanking"), True, (name, m.get("name")))
        ranked_member_teams = {m["team"] for m in self.members}
        ranked_team_names = {t["name"] for t in self.teams}
        kpop_keys = {followers.norm_name(n) for n in kpop}
        for n in kpop:
            self.assertNotIn(n, ranked_member_teams, n)
            self.assertNotIn(n, ranked_team_names, n)
        self.assertFalse(any(m["teamKey"] in kpop_keys for m in self.members))
        self.assertFalse(any(t["teamKey"] in kpop_keys for t in self.teams))
        # 한글 팀명(K-POP)은 프로필에 있어도 랭킹 팀·멤버에 섞이지 않는다
        for t in self.teams:
            self.assertIsNone(HANGUL.search(t["name"]), t["name"])
        # K-POP 멤버 프로필 핸들도 랭킹 멤버 handle 집합에 없다
        ranked_handles = {m["handle"] for m in self.members}
        for h in ("taeyeonsmtown", "btob_sekwang", "_iuofficial", "dlwnsghek", "apinkjej", "followjyp"):
            self.assertNotIn(h, ranked_handles)

    def test_removed_x_links_are_gone_and_no_seed_kept(self):
        # 점거·미확인 12명 X 링크 제거 — 프로필·랭킹 데이터 어디에도 남지 않는다
        removed = ("0start_u_u", "alice_kyunpani", "kimikyun_kohana", "kokoha_villain",
                   "lastscene_uyu", "nanimono_azusa", "starnote_riosan", "lastscene_azusa",
                   "rimu_heroines", "yachirincho", "melnoir_elu", "ai_festive")
        for name in ("data/idol_team_profiles.json", "data/idol_teams.json",
                     "data/team_profiles_state/enriched_profiles.json", "data/idol_member_followers.json"):
            low = read(name).lower()
            for handle in removed:
                self.assertNotIn("x.com/" + handle, low, (name, handle))
        # NO SEED 7명 링크는 그대로 유지
        noseed = next(t for t in self.profiles["teams"] if t["name"] == "NO SEED")
        kept = {followers.norm_handle(m.get("xUrl")) for m in noseed["memberProfiles"]}
        self.assertEqual(kept, {"airu_noseed", "kao_noseed", "mina_noseed", "miubu_noseed",
                                "rina_noseed", "sato_noseed", "yuika_noseed"})
        # 12명은 멤버 랭킹에서도 빠지고, NO SEED 7명은 X 링크·핸들은 프로필에 유지하되
        # 2026-12-28 10:18 결과에서 protected · excludeFromRanking=true → 랭킹에서는만 제외된다.
        ranked = {m["handle"] for m in self.members}
        self.assertFalse(ranked & set(removed))
        noseed_handles = {"airu_noseed", "kao_noseed", "mina_noseed", "miubu_noseed",
                          "rina_noseed", "sato_noseed", "yuika_noseed"}
        self.assertEqual(ranked & noseed_handles, set())
        # 신규 미존재 1명: 菫川みお(@RiMMiR_mio, 오전 196명 → not_found) — 랭킹에서 빠진다
        self.assertNotIn("rimmir_mio", ranked)
        self.assertNotIn("菫川みお", {m["name"] for m in self.members})
        self.assertGreaterEqual(self.doc["coverage"]["excluded"].get("protected", 0), 0)  # 비공개 61명 상태값 보존(2026-12-30 유키 #114119 전수 재조회 7,891행 기준)
        self.assertGreaterEqual(self.doc["coverage"]["excluded"].get("not_found", 0), 0)   # 미존재 104명(같은 재조회 — 실패 112 = not_found 104 + suspended 8)
        # 2027-01-03 P0·P1: Pixy 공용 X(@PIXY_offcl_JP · 팀 공식) 멤버 레코드 삭제 → 프로필에 개인 X 가 없어 랭킹에서 제외(no_profile_x 1)
        self.assertEqual(self.doc["coverage"]["excluded"].get("no_profile_x"), 1)

    def test_public_safety_clean(self):
        # rank·followers 같은 숫자 필드는 평가 대상에서 빼고(702·802 처럼 호실 번호 패턴과 겹치므로),
        # 이름·팀명·핸들·사진 경로 같은 문자열에 호실 번호·iCal 흔적이 없는지만 본다.
        raw = read("data/idol_member_followers.json")
        masked = re.sub(
            r'"(rank|rankDelta|followers|followersDelta|followersSum|memberCount|countedMembers|officialXFollowers|collected|'
            r'uniqueMembers|totalMembers|ratio|quarantined|previous|current|delta|deltaPct|tierRank|tierRankDelta|partialTeams|'
            r'fullTeams|members|teams|schema|version)":\s*-?[0-9.]+',
            r'"\1": 0', raw)
        self.assertEqual(idol.public_safety_violations(masked), [])


class SyncScriptTests(unittest.TestCase):
    def _profiles(self):
        return {"teams": [
            {"name": "ALPHA", "photo": "assets/teams/alpha.webp", "memberCount": 3,
             "links": {"x": "https://x.com/alpha_off"},
             "members": ["A One", "A Two", "A Three"],
             "memberProfiles": [
                 {"name": "A One", "nameKo": "에이원", "photo": "assets/teams/a1.webp", "xUrl": "https://x.com/aa1"},
                 {"name": "A Two", "nameKo": "에이투", "photo": "assets/teams/a2.webp", "xUrl": "https://x.com/aa2"},
                 {"name": "A Three", "nameKo": "에이쓰리", "photo": "assets/teams/a3.webp", "xUrl": "https://x.com/aa3"},
             ]},
            {"name": "BETA", "photo": "assets/teams/beta.webp", "memberCount": 4,
             "members": ["B One", "B Two", "B Three", "B Four"],
             "memberProfiles": [
                 {"name": "B One", "nameKo": "비원", "photo": "assets/teams/b1.webp", "xUrl": "https://x.com/bb1"},
                 {"name": "Bee Two", "nameKo": "비투", "photo": "assets/teams/b2.webp", "xUrl": "https://x.com/bb2"},
             ]},
            {"name": "GAMMA", "photo": "assets/teams/gamma.webp", "memberCount": 1,
             "members": ["G One"],
             "memberProfiles": [
                 {"name": "G One", "nameKo": "지원", "photo": "assets/teams/g1.webp", "xUrl": "https://x.com/gg1"},
             ]},
        ]}

    def _social(self):
        return {"teams": {
            "alpha": {"name": "ALPHA", "x": "https://x.com/alpha_social"},
            "beta": {"name": "BETA", "x": "https://x.com/beta_social"},
        }}

    def test_merge_rule_handle_match_dedupe_partial_and_unmatched(self):
        results = [
            {"handle": "@AA1", "followers": 1200, "checkedAt": "2026-12-27"},
            {"handle": "https://x.com/aa1", "followers": 1500, "checkedAt": "2026-12-28"},  # 최신값 승리
            {"handle": "aa2", "followers": "2.3万"},
            {"handle": "aa3", "followers": "12,345"},
            {"handle": "bb1", "followers": 500},
            {"name": "Bee Two", "team": "BETA", "followers": 700},  # handle 없이 team+name 매칭
            {"handle": "unknown999", "followers": 99999},           # 프로필에 없음 → 버림
            {"handle": "bb2", "followers": "N/A"},                  # 숫자 아님 → 버림
            {"handle": "bb2", "followers": -5},                     # 음수 → 버림
        ]
        doc, stats = followers.build_document(self._profiles(), self._social(), results, "2026-12-28", NOW)
        self.assertIs(doc["isSample"], False)
        self.assertEqual(doc["note"], followers.REAL_NOTE)
        self.assertEqual(doc["checkedAt"], "2026-12-28")
        self.assertEqual(stats["raw"], 9)
        self.assertEqual(stats["invalid"], 2)
        self.assertEqual(stats["unmatched"], 1)
        self.assertEqual(stats["duplicates"], 1)
        self.assertEqual(stats["matched"], 5)
        self.assertEqual(stats["quarantined"], 0)
        self.assertEqual(stats["excluded"], {"null": 1, "zero_or_invalid": 1})  # N/A 는 null, 음수는 zero_or_invalid 로 제외

        by_handle = {m["handle"]: m for m in doc["members"]}
        self.assertEqual(by_handle["aa1"]["followers"], 1500)
        self.assertEqual(by_handle["aa2"]["followers"], 23000)
        self.assertEqual(by_handle["aa3"]["followers"], 12345)
        self.assertEqual(by_handle["bb1"]["followers"], 500)
        self.assertEqual(by_handle["bb2"]["followers"], 700)
        self.assertNotIn("unknown999", by_handle)
        self.assertEqual([m["rank"] for m in doc["members"]], [1, 2, 3, 4, 5])
        self.assertEqual(doc["members"][0]["handle"], "aa2")

        teams = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(set(teams), {"ALPHA", "BETA"})  # GAMMA 는 수집 0명 → 빠짐
        self.assertEqual(teams["ALPHA"]["followersSum"], 1500 + 23000 + 12345)
        self.assertEqual(teams["ALPHA"]["countedMembers"], 3)
        self.assertEqual(teams["ALPHA"]["memberCount"], 3)
        self.assertIs(teams["ALPHA"]["partial"], False)
        self.assertEqual(teams["ALPHA"]["officialX"], "https://x.com/alpha_off")  # 프로필 공식 X 우선
        self.assertEqual(teams["BETA"]["followersSum"], 1200)
        self.assertEqual(teams["BETA"]["countedMembers"], 2)
        self.assertEqual(teams["BETA"]["memberCount"], 4)
        self.assertIs(teams["BETA"]["partial"], True)
        self.assertEqual(teams["BETA"]["officialX"], "https://x.com/beta_social")  # 팀 소셜에서 보완
        self.assertEqual([t["name"] for t in doc["teams"]], ["ALPHA", "BETA"])
        self.assertEqual(doc["counts"], {"members": 5, "teams": 2, "partialTeams": 1, "fullTeams": 1,
                                         "collected": 6, "totalMembers": 6, "quarantined": 0})
        # 수집 커버리지 · 기준 시각 라벨
        self.assertEqual(doc["coverage"]["collected"], 6)       # 유효 수집 행(중복 행 포함)
        self.assertEqual(doc["coverage"]["uniqueMembers"], 5)   # 중복 정리된 멤버
        self.assertEqual(doc["coverage"]["totalMembers"], 6)    # 프로필 전체 멤버(3+2+1)
        self.assertEqual(doc["quarantine"], [])

    def test_duplicate_handle_two_teams_counts_both_team_sums_but_one_member_row(self):
        # 같은 멤버가 두 팀에 등록된 경우(실측 데이터의 중복 핸들 10명과 같은 상황)
        profiles = {"teams": [{"name": "T1", "memberCount": 1, "members": ["X"], "memberProfiles": [
            {"name": "X", "nameKo": "엑스", "xUrl": "https://x.com/shared"}]},
            {"name": "T2", "memberCount": 1, "members": ["Y"], "memberProfiles": [
                {"name": "Y", "nameKo": "와이", "xUrl": "https://x.com/shared"}]}]}
        doc, stats = followers.build_document(profiles, {}, [
            {"handle": "shared", "followers": 100, "team": "T1", "checkedAt": "2026-12-28T05:13:00+09:00"},
            {"handle": "shared", "followers": 100, "team": "T2", "checkedAt": "2026-12-28T05:14:00+09:00"},
        ], "2026-12-28", NOW)
        # 멤버 랭킹은 한 줄(중복 정리)
        self.assertEqual(len(doc["members"]), 1)
        self.assertEqual(doc["members"][0]["handle"], "shared")
        self.assertEqual(doc["coverage"]["collected"], 2)
        self.assertEqual(doc["coverage"]["uniqueMembers"], 1)
        self.assertEqual(stats["duplicates"], 1)
        # 그룹 합계는 두 팀 모두에 이 멤버의 팔로워가 들어간다
        teams = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(set(teams), {"T1", "T2"})
        for name in ("T1", "T2"):
            self.assertEqual(teams[name]["followersSum"], 100, name)
            self.assertEqual(teams[name]["countedMembers"], 1, name)
            self.assertIs(teams[name]["partial"], False, name)

    def test_parse_followers_formats(self):
        self.assertEqual(followers.parse_followers("12.3万"), 123000)
        self.assertEqual(followers.parse_followers("1,234"), 1234)
        self.assertEqual(followers.parse_followers("1.2K"), 1200)
        self.assertEqual(followers.parse_followers(0), 0)
        self.assertIsNone(followers.parse_followers("N/A"))
        self.assertIsNone(followers.parse_followers(-1))
        self.assertIsNone(followers.parse_followers(True))
        self.assertEqual(followers.norm_handle("https://x.com/@Some_One/"), "some_one")
        self.assertEqual(followers.norm_handle("@Some_One"), "some_one")
        self.assertEqual(followers.norm_handle("https://x.com/Someone/status/123"), "someone")

    def test_tier_tagging_explicit_major_list_only(self):
        self.assertEqual(followers.tier_of("=LOVE"), "major")
        self.assertEqual(followers.tier_of("FRUITS ZIPPER"), "major")
        self.assertEqual(followers.tier_of("AKB48"), "major")
        self.assertEqual(followers.tier_of("사쿠라자카46 (櫻坂46)"), "major")
        self.assertEqual(followers.tier_of("Juice=Juice"), "major")
        # 2026-12-29 라운드7 배지 정합화 — C 10팀 · i☆Ris · B 42팀을 명시 메이저 목록에 추가
        self.assertEqual(followers.tier_of("iLiFE!"), "major")
        self.assertEqual(followers.tier_of("i☆Ris"), "major")
        self.assertEqual(followers.tier_of("高嶺のなでしこ"), "major")
        self.assertEqual(followers.tier_of("Hey! Say! JUMP"), "major")
        self.assertEqual(followers.tier_of("Root mimi"), "major")
        self.assertEqual(followers.tier_of("かすみ草とステラ"), "major")
        self.assertEqual(followers.tier_of("KAWAII LAB. MATES"), "underground")
        self.assertEqual(followers.tier_of("어떤 지하 팀"), "underground")
        profiles = {"teams": [
            {"name": "=LOVE", "memberCount": 1, "members": ["M"], "memberProfiles": [
                {"name": "M", "nameKo": "엠", "xUrl": "https://x.com/mm1"}]},
            {"name": "LOCAL IDOL", "memberCount": 1, "members": ["L"], "memberProfiles": [
                {"name": "L", "nameKo": "엘", "xUrl": "https://x.com/ll1"}]}]}
        doc, _ = followers.build_document(profiles, {}, [
            {"handle": "mm1", "followers": 1000}, {"handle": "ll1", "followers": 500}], "2026-12-28", NOW)
        teams = {x["name"]: x for x in doc["teams"]}
        self.assertEqual(teams["=LOVE"]["tier"], "major")
        self.assertEqual(teams["LOCAL IDOL"]["tier"], "underground")
        members = {m["handle"]: m for m in doc["members"]}
        self.assertEqual(members["mm1"]["tier"], "major")
        self.assertEqual(members["ll1"]["tier"], "underground")
        self.assertEqual(doc["tierCounts"], {"membersMajor": 1, "membersUnderground": 1,
                                             "teamsMajor": 1, "teamsUnderground": 1})
        self.assertEqual(doc["tierNote"], followers.TIER_NOTE)

    def test_sample_builder_on_live_profiles_marks_sample(self):
        profiles = json.loads(read("data/idol_team_profiles.json"))
        social = json.loads(read("data/team_social.json"))
        doc, _ = followers.build_sample_document(profiles, social, "2026-12-28", NOW)
        self.assertIs(doc["isSample"], True)
        self.assertEqual(doc["note"], "샘플 데이터 — 수집 중")
        self.assertGreaterEqual(len(doc["members"]), 20)
        self.assertLessEqual(len(doc["members"]), 30)
        self.assertGreaterEqual(doc["counts"]["partialTeams"], 1)
        self.assertGreaterEqual(doc["counts"]["fullTeams"], 1)
        # 같은 입력은 같은 샘플 숫자(재현 가능)
        doc2, _ = followers.build_sample_document(profiles, social, "2026-12-28", NOW)
        self.assertEqual(doc, doc2)

    def test_promote_html_flips_robots_only_for_real_data(self):
        html = '<meta name="robots" content="noindex,follow">'
        self.assertEqual(followers.promote_html(html, True), html)
        promoted = followers.promote_html(html, False)
        self.assertIn('<meta name="robots" content="index,follow">', promoted)
        self.assertNotIn("noindex", promoted)
        # 현재 ranking.html 은 실제 데이터 배포 상태 = index,follow
        self.assertIn('<meta name="robots" content="index,follow">', read("ranking.html"))

    def test_null_followers_never_turn_into_zero_and_status_is_recorded(self):
        results = [
            {"handle": "aa1", "followers": None, "status": "protected"},
            {"handle": "aa2", "followers": None, "status": "suspended"},
            {"handle": "aa3", "followers": None, "status": "not_found"},
            {"handle": "bb1", "followers": None},
        ]
        doc, stats = followers.build_document(self._profiles(), {}, results, "2026-12-28", NOW)
        self.assertEqual(stats["excluded"], {"protected": 1, "suspended": 1, "not_found": 1, "null": 1})
        # null 이었던 계정은 랭킹·그룹 합계 어디에도 0 으로 들어가지 않는다
        self.assertEqual(doc["members"], [])
        self.assertEqual(doc["teams"], [])
        for handle in ("aa1", "aa2", "aa3", "bb1"):
            self.assertNotIn(handle, [m["handle"] for m in doc["members"]])

    def test_no_handle_status_and_exclude_from_ranking_flag(self):
        # status 가 no_handle(핸들 없음)도 null 로 뭉개지 않고 상태 그대로 counts 된다.
        # excludeFromRanking=true 는 followers 숫자가 있어도 랭킹·합계에서만 뺀다(NO SEED 규칙).
        results = [
            {"handle": None, "followers": None, "name": "A Three", "team": "ALPHA", "status": "no_handle"},
            {"handle": "aa1", "followers": 1300, "status": "ok", "excludeFromRanking": True},
            {"handle": "aa2", "followers": None, "status": "protected", "excludeFromRanking": True},
            {"handle": "bb1", "followers": 400, "status": "ok", "excludeFromRanking": False},
        ]
        doc, stats = followers.build_document(self._profiles(), {}, results, "2026-12-28", NOW)
        self.assertEqual(stats["excluded"], {"no_handle": 1, "exclude_from_ranking": 1, "protected": 1})
        self.assertEqual([m["handle"] for m in doc["members"]], ["bb1"])
        self.assertEqual({t["name"]: t["countedMembers"] for t in doc["teams"]}, {"BETA": 1})
        for handle in ("aa1", "aa2"):
            self.assertNotIn(handle, [m["handle"] for m in doc["members"]])

    def test_kpop_guard_blocks_hangul_team_and_exclude_flags(self):
        # 한글 팀명(K-POP)·excludeFromRanking 팀/멤버는 숫자 결과가 와도 랭킹·그룹 합계에 들어가지 않는다.
        profiles = {"teams": [
            {"name": "태연 (소녀시대)", "memberCount": 1, "members": ["TAEYEON"], "memberProfiles": [
                {"name": "TAEYEON", "nameKo": "태연", "xUrl": "https://x.com/TAEYEONsmtown"}]},
            {"name": "J.Y. Park", "excludeFromRanking": True, "memberCount": 1, "members": ["J.Y. Park"],
             "memberProfiles": [{"name": "J.Y. Park", "nameKo": "박진영", "xUrl": "https://x.com/followjyp",
                                 "excludeFromRanking": True}]},
            {"name": "NORMAL IDOL", "memberCount": 2, "members": ["A", "B"], "memberProfiles": [
                {"name": "A", "nameKo": "에이", "xUrl": "https://x.com/aa1"},
                {"name": "B", "nameKo": "비", "xUrl": "https://x.com/bb1", "excludeFromRanking": True}]},
        ]}
        results = [
            {"handle": "TAEYEONsmtown", "followers": 247893},
            {"handle": "followjyp", "followers": 788591},
            {"handle": "aa1", "followers": 1000},
            {"handle": "bb1", "followers": 50000},
        ]
        self.assertIs(followers.is_kpop_or_excluded_team(profiles["teams"][0]), True)
        self.assertIs(followers.is_kpop_or_excluded_team(profiles["teams"][1]), True)
        self.assertIs(followers.is_kpop_or_excluded_team(profiles["teams"][2]), False)
        doc, stats = followers.build_document(profiles, {}, results, "2026-12-28", NOW)
        self.assertEqual([m["handle"] for m in doc["members"]], ["aa1"])
        self.assertEqual([t["name"] for t in doc["teams"]], ["NORMAL IDOL"])
        self.assertEqual(doc["teams"][0]["followersSum"], 1000)
        self.assertEqual(doc["teams"][0]["countedMembers"], 1)
        self.assertEqual(stats["excluded"].get("kpop_guard"), 3)
        self.assertEqual(stats["matched"], 1)

    def test_zero_followers_excluded_from_ranking_and_sums(self):
        # followers <= 0(0명 점거·비활성·수집 오류)은 랭킹·팀 합계 어디에도 올리지 않는다
        results = [
            {"handle": "aa1", "followers": 0},
            {"handle": "aa2", "followers": 1200},
            {"handle": "bb1", "followers": "0"},
            {"handle": "bb2", "followers": -3},
        ]
        doc, stats = followers.build_document(self._profiles(), {}, results, "2026-12-28", NOW)
        self.assertEqual(stats["excluded"], {"zero_or_invalid": 3})
        self.assertEqual(doc["coverage"]["excluded"], {"zero_or_invalid": 3})
        self.assertEqual([m["handle"] for m in doc["members"]], ["aa2"])
        self.assertTrue(all(m["followers"] > 0 for m in doc["members"]))
        self.assertEqual([m["rank"] for m in doc["members"]], [1])
        teams = {t["name"]: t for t in doc["teams"]}
        self.assertEqual(set(teams), {"ALPHA"})  # BETA 는 전원 0명 → 팀 랭킹에서도 빠짐
        self.assertEqual(teams["ALPHA"]["followersSum"], 1200)
        self.assertEqual(teams["ALPHA"]["countedMembers"], 1)
        self.assertIs(teams["ALPHA"]["partial"], True)

    def test_member_without_profile_x_is_not_revived_by_team_name_match(self):
        # xUrl 을 지운 멤버는 결과(handle+team+name)가 와도 team+name 매칭으로 링크를 되살리지 않는다
        profiles = {"teams": [{"name": "GAMMA", "memberCount": 1, "members": ["G One"], "memberProfiles": [
            {"name": "G One", "nameKo": "지원", "photo": "assets/teams/g1.webp"}]}]}
        doc, stats = followers.build_document(profiles, {}, [
            {"handle": "gg1", "followers": 50, "name": "G One", "team": "GAMMA"},
        ], "2026-12-28", NOW)
        self.assertEqual(stats["excluded"], {"no_profile_x": 1})
        self.assertEqual(doc["members"], [])
        self.assertEqual(doc["teams"], [])

    def test_quarantine_guard_holds_sudden_jumps(self):
        self.assertFalse(followers.is_quarantine(1200, 1000))      # +20% 통과
        self.assertFalse(followers.is_quarantine(1300, 1000))      # +30% 경계 통과
        self.assertTrue(followers.is_quarantine(1301, 1000))       # +30.1% 보류
        self.assertTrue(followers.is_quarantine(699, 1000))
        # -30.1% 보류
        self.assertTrue(followers.is_quarantine(6001, 1000))       # +5,001명 보류
        self.assertTrue(followers.is_quarantine(26000, 20000))     # 비율 30%·절대 +6,000명 보류
        self.assertFalse(followers.is_quarantine(25000, 20000))    # +25%, +5,000명 경계 통과
        self.assertFalse(followers.is_quarantine(500, None))       # 직전 값 없음 → 비교 안 함
        prev_doc = {"isSample": False, "members": [{"handle": "aa1", "followers": 1000}]}
        results = [
            {"handle": "aa1", "followers": 5000},   # +400% → 보류
            {"handle": "aa2", "followers": 23000},  # 직전 값 없음 → 통과
        ]
        doc, stats = followers.build_document(self._profiles(), {}, results, "2026-12-28", NOW, prev_doc=prev_doc)
        self.assertEqual(stats["quarantined"], 1)
        self.assertEqual(doc["counts"]["quarantined"], 1)
        self.assertEqual(doc["quarantine"][0]["handle"], "aa1")
        self.assertEqual(doc["quarantine"][0]["previous"], 1000)
        self.assertEqual(doc["quarantine"][0]["current"], 5000)
        self.assertEqual([m["handle"] for m in doc["members"]], ["aa2"])
        self.assertEqual(sum(t["countedMembers"] for t in doc["teams"]), 1)
        # 가드는 끌 수 있다(명시적으로 넘긴 경우)
        doc2, stats2 = followers.build_document(self._profiles(), {}, results, "2026-12-28", NOW,
                                                prev_doc=prev_doc, quarantine_enabled=False)
        self.assertEqual(stats2["quarantined"], 0)
        self.assertEqual(len(doc2["members"]), 2)
        # 샘플 스냅샷은 비교 대상으로 쓰지 않는다
        self.assertEqual(followers.prev_follower_map({"isSample": True, "members": [{"handle": "aa1", "followers": 1000}]}), {})

    def test_cli_reads_result_files_and_writes_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "result_a.json").write_text(json.dumps([
                {"handle": "aa1", "followers": 1111, "checkedAt": "2026-12-28"},
                {"handle": "bb1", "followers": 2222, "checkedAt": "2026-12-28"},
            ]), encoding="utf-8")
            (tmp_path / "result_b.json").write_text(json.dumps([
                {"handle": "aa2", "followers": 3333, "checkedAt": "2026-12-28"},
            ]), encoding="utf-8")
            profiles_path = tmp_path / "profiles.json"
            profiles_path.write_text(json.dumps(self._profiles(), ensure_ascii=False), encoding="utf-8")
            out_path = tmp_path / "out.json"
            html_path = tmp_path / "ranking.html"
            html_path.write_text('<meta name="robots" content="noindex,follow">', encoding="utf-8")
            code = followers.main([
                "--results", str(tmp_path),
                "--profiles", str(profiles_path),
                "--team-social", str(tmp_path / "none.json"),
                "--out", str(out_path),
                "--html", str(html_path),
                "--checked-at", "2026-12-28",
                "--now", "2026-12-28T05:30:00+09:00",
            ])
            self.assertEqual(code, 0)
            doc = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertIs(doc["isSample"], False)
            self.assertEqual(doc["counts"]["members"], 3)
            self.assertEqual({t["name"] for t in doc["teams"]}, {"ALPHA", "BETA"})
            self.assertIn('content="index,follow"', html_path.read_text(encoding="utf-8"))
            # 결과 파일이 없으면 지어내지 않고 실패한다 — 실제 ranking.html 도 건드리지 않는다
            self.assertEqual(followers.main([
                "--results", str(tmp_path / "empty"), "--profiles", str(profiles_path),
                "--out", str(out_path)],), 2)
            self.assertIn('<meta name="robots" content="index,follow">', read("ranking.html"))
            # 직전 스냅샷 대비 급변이면 CLI 도 자동 보류한다
            prev = json.loads(out_path.read_text(encoding="utf-8"))
            for m in prev["members"]:
                if m["handle"] == "aa1":
                    m["followers"] = 100
            out_path.write_text(json.dumps(prev, ensure_ascii=False), encoding="utf-8")
            (tmp_path / "result_jump.json").write_text(json.dumps([
                {"handle": "aa1", "followers": 5000, "checkedAt": "2026-12-28"},
                {"handle": "aa2", "followers": 3333, "checkedAt": "2026-12-28"}]), encoding="utf-8")
            self.assertEqual(followers.main([
                "--results", str(tmp_path / "result_jump.json"), "--profiles", str(profiles_path),
                "--team-social", str(tmp_path / "none.json"), "--out", str(out_path),
                "--html", str(html_path), "--now", "2026-12-28T05:30:00+09:00"]), 0)
            jumped = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(jumped["counts"]["quarantined"], 1)
            self.assertEqual([q["handle"] for q in jumped["quarantine"]], ["aa1"])
            self.assertNotIn("aa1", [m["handle"] for m in jumped["members"]])


class RankDeltaTests(unittest.TestCase):
    """📈 전주 대비 등락 — 스냅샷 보관 · 이전 스냅샷 자동 선택 · rankDelta/followersDelta/isNew · 기준 없음."""

    def _profiles(self):
        return {"teams": [
            {"name": "ALPHA", "photo": "assets/teams/alpha.webp", "memberCount": 3,
             "members": ["A One", "A Two", "A Three"],
             "memberProfiles": [
                 {"name": "A One", "nameKo": "에이원", "photo": "assets/teams/a1.webp", "xUrl": "https://x.com/aa1"},
                 {"name": "A Two", "nameKo": "에이투", "photo": "assets/teams/a2.webp", "xUrl": "https://x.com/aa2"},
                 {"name": "A Three", "nameKo": "에이쓰리", "photo": "assets/teams/a3.webp", "xUrl": "https://x.com/aa3"},
             ]},
            {"name": "BETA", "photo": "assets/teams/beta.webp", "memberCount": 2,
             "members": ["B One", "B Two"],
             "memberProfiles": [
                 {"name": "B One", "nameKo": "비원", "photo": "assets/teams/b1.webp", "xUrl": "https://x.com/bb1"},
                 {"name": "B Two", "nameKo": "비투", "photo": "assets/teams/b2.webp", "xUrl": "https://x.com/bb2"},
             ]},
        ]}

    def test_apply_deltas_up_down_same_new(self):
        # 이전 스냅샷(2026-12-21): aa1 1위·aa2 2위·aa3 3위, ALPHA 2위 — bb1·BETA 는 없음(신규)
        prev = {
            "date": "2026-12-21",
            "members": {
                "aa1": {"rank": 1, "followers": 20000},
                "aa2": {"rank": 2, "followers": 15000},
                "aa3": {"rank": 3, "followers": 10000},
            },
            "teams": {
                "alpha": {"rank": 2, "followersSum": 45000},
            },
        }
        results = [
            {"handle": "aa1", "followers": 21000},   # 1→2 ▼1, +1,000
            {"handle": "aa2", "followers": 25000},   # 2→1 ▲1, +10,000
            {"handle": "aa3", "followers": 10000},   # 3→3 유지, 0
            {"handle": "bb1", "followers": 500},     # 이전 스냅샷에 없음 → NEW
        ]
        doc, _ = followers.build_document(self._profiles(), {}, results, "2026-12-28", NOW, prev_snapshot=prev)
        self.assertEqual(doc["comparedTo"], "2026-12-21")
        self.assertEqual(doc["prevSnapshot"], "2026-12-21")
        self.assertEqual([x["handle"] for x in doc["members"]], ["aa2", "aa1", "aa3", "bb1"])
        m = {x["handle"]: x for x in doc["members"]}
        self.assertEqual(m["aa2"]["rank"], 1)
        self.assertEqual(m["aa2"]["rankDelta"], 1)       # 상승 ▲
        self.assertEqual(m["aa2"]["followersDelta"], 10000)
        self.assertIs(m["aa2"]["isNew"], False)
        self.assertEqual(m["aa1"]["rank"], 2)
        self.assertEqual(m["aa1"]["rankDelta"], -1)      # 하락 ▼
        self.assertEqual(m["aa1"]["followersDelta"], 1000)
        self.assertEqual(m["aa3"]["rankDelta"], 0)       # 유지 —
        self.assertEqual(m["aa3"]["followersDelta"], 0)
        self.assertIs(m["bb1"]["isNew"], True)           # 신규 NEW
        self.assertIsNone(m["bb1"]["rankDelta"])
        self.assertIsNone(m["bb1"]["followersDelta"])
        t = {x["teamKey"]: x for x in doc["teams"]}
        self.assertEqual(t["alpha"]["rank"], 1)
        self.assertEqual(t["alpha"]["rankDelta"], 1)     # 2위 → 1위 상승
        self.assertEqual(t["alpha"]["followersDelta"], (25000 + 21000 + 10000) - 45000)
        self.assertIs(t["alpha"]["isNew"], False)
        self.assertIs(t["beta"]["isNew"], True)          # 이전 스냅샷에 없던 팀
        self.assertIsNone(t["beta"]["rankDelta"])
        self.assertIsNone(t["beta"]["followersDelta"])

    def test_no_prev_snapshot_never_invents_deltas(self):
        # 기준 스냅샷이 없으면(최초 기준일) 가짜 ▲/▼ 나 NEW 를 지어내지 않는다
        results = [{"handle": "aa1", "followers": 21000}, {"handle": "aa2", "followers": 25000}]
        doc, _ = followers.build_document(self._profiles(), {}, results, "2026-12-28", NOW)
        self.assertIsNone(doc["comparedTo"])
        self.assertIsNone(doc["prevSnapshot"])
        for rec in doc["members"] + doc["teams"]:
            label = rec.get("handle") or rec.get("name")
            self.assertIsNone(rec["rankDelta"], label)
            self.assertIsNone(rec["followersDelta"], label)
            self.assertIs(rec["isNew"], False, label)

    def test_snapshot_shape_save_and_find_prev_latest_earlier_only(self):
        base_results = [{"handle": "aa1", "followers": 21000}, {"handle": "aa2", "followers": 15000}]
        doc, _ = followers.build_document(self._profiles(), {}, base_results, "2026-12-21", NOW)
        snap = followers.make_snapshot(doc, "2026-12-21")
        self.assertEqual(snap["date"], "2026-12-21")
        self.assertEqual(set(snap["members"]), {"aa1", "aa2"})
        # 2026-12-30 #114452 — 같은 tier 안 순위 등락(tierRankDelta)을 위해 스냅샷 항목에 tier 도 담는다
        self.assertEqual(snap["members"]["aa1"], {"rank": 1, "followers": 21000, "tier": "underground"})
        self.assertEqual(snap["teams"]["alpha"]["rank"], 1)
        self.assertEqual(snap["teams"]["alpha"]["followersSum"], 36000)
        self.assertEqual(snap["teams"]["alpha"].get("tier"), "underground")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "follower_snapshots"
            followers.save_snapshot(str(d), "2026-12-21", doc)
            followers.save_snapshot(str(d), "2026-12-28", {**doc, "checkedAt": "2026-12-28"})
            self.assertEqual(followers.list_snapshot_dates(str(d)), ["2026-12-21", "2026-12-28"])
            self.assertTrue((d / "2026-12-21.json").exists())
            saved = json.loads((d / "2026-12-21.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["members"]["aa1"], {"rank": 1, "followers": 21000, "tier": "underground"})
            # 현재 날짜보다 이전 날짜 중 가장 최근 스냅샷을 고른다
            date, prev = followers.find_prev_snapshot(str(d), "2026-12-29")
            self.assertEqual(date, "2026-12-28")
            self.assertEqual(prev["date"], "2026-12-28")
            # 같은 날짜·미래 날짜는 비교 대상에서 빠진다 → 이전이 없으면 (None, None)
            self.assertEqual(followers.find_prev_snapshot(str(d), "2026-12-21"), (None, None))
            self.assertEqual(followers.find_prev_snapshot(str(d), "2026-12-28")[0], "2026-12-21")
            self.assertEqual(followers.find_prev_snapshot(str(d / "nope"), "2026-12-29"), (None, None))
            # 샘플 문서는 스냅샷으로 보관하지 않는다
            self.assertEqual(followers.archive_snapshot(str(d), {
                "isSample": True, "checkedAt": "2026-12-29", "members": [], "teams": []}), "")

    def test_cli_archives_snapshot_and_compares_with_previous_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            profiles_path = tmp_path / "profiles.json"
            profiles_path.write_text(json.dumps(self._profiles(), ensure_ascii=False), encoding="utf-8")
            out_path = tmp_path / "out.json"
            html_path = tmp_path / "ranking.html"
            html_path.write_text('<meta name="robots" content="index,follow">', encoding="utf-8")
            snaps = tmp_path / "follower_snapshots"

            def run(results, checked_at, name):
                f = tmp_path / name
                f.write_text(json.dumps(results), encoding="utf-8")
                return followers.main([
                    "--results", str(f), "--profiles", str(profiles_path),
                    "--team-social", str(tmp_path / "none.json"), "--out", str(out_path),
                    "--html", str(html_path), "--checked-at", checked_at,
                    "--now", checked_at + "T05:30:00+09:00"])

            # 1일차(2026-12-28) — 기준 스냅샷만 만들고 등락은 지어내지 않는다
            self.assertEqual(run([
                {"handle": "aa1", "followers": 20000}, {"handle": "aa2", "followers": 19000},
                {"handle": "aa3", "followers": 10000},
            ], "2026-12-28", "r1.json"), 0)
            day1 = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertIsNone(day1["comparedTo"])
            # 2026-12-30 #114489·#114494 — 기간 탭(주/월/분기/반년/연도)용 실제 스냅샷 날짜 목록
            self.assertEqual(day1["availableSnapshots"], ["2026-12-28"])
            self.assertTrue((snaps / "2026-12-28.json").exists())
            self.assertTrue(all(m["rankDelta"] is None and m["followersDelta"] is None and m["isNew"] is False
                                for m in day1["members"]))
            # 2일차(2026-12-29) — 전날 스냅샷과 비교한다 (급변 가드 ±30% 안쪽 변화)
            self.assertEqual(run([
                {"handle": "aa1", "followers": 17000}, {"handle": "aa2", "followers": 22000},
                {"handle": "aa3", "followers": 10000}, {"handle": "bb1", "followers": 800},
            ], "2026-12-29", "r2.json"), 0)
            day2 = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(day2["comparedTo"], "2026-12-28")
            self.assertEqual(day2["prevSnapshot"], "2026-12-28")
            self.assertEqual(day2["availableSnapshots"], ["2026-12-28", "2026-12-29"])
            m = {x["handle"]: x for x in day2["members"]}
            self.assertEqual(m["aa2"]["rank"], 1)
            self.assertEqual(m["aa2"]["rankDelta"], 1)
            self.assertEqual(m["aa2"]["followersDelta"], 3000)
            self.assertEqual(m["aa1"]["rank"], 2)
            self.assertEqual(m["aa1"]["rankDelta"], -1)
            self.assertEqual(m["aa1"]["followersDelta"], -3000)
            self.assertEqual(m["aa3"]["rankDelta"], 0)
            self.assertEqual(m["aa3"]["followersDelta"], 0)
            self.assertIs(m["bb1"]["isNew"], True)
            self.assertIsNone(m["bb1"]["rankDelta"])
            self.assertTrue((snaps / "2026-12-29.json").exists())
            self.assertEqual(followers.list_snapshot_dates(str(snaps)), ["2026-12-28", "2026-12-29"])
            self.assertEqual(day2["counts"]["quarantined"], 0)


class RankDeltaLiveDataTests(unittest.TestCase):
    """실제 배포 데이터 — 기준 스냅샷이 있고 comparedTo 와 레코드 델타가 실제로 맞는다."""

    def test_live_doc_delta_fields_and_baseline_snapshot(self):
        doc = json.loads(read("data/idol_member_followers.json"))
        for key in ("comparedTo", "prevSnapshot"):
            self.assertIn(key, doc)
        self.assertEqual(doc["comparedTo"], doc["prevSnapshot"])
        for m in doc["members"]:
            for key in ("rankDelta", "followersDelta", "isNew"):
                self.assertIn(key, m, m.get("handle"))
            self.assertIsInstance(m["isNew"], bool)
            if m["rankDelta"] is not None:
                self.assertIsInstance(m["rankDelta"], int)
            if m["followersDelta"] is not None:
                self.assertIsInstance(m["followersDelta"], int)
            if m["isNew"]:
                self.assertIsNone(m["rankDelta"])
                self.assertIsNone(m["followersDelta"])
        for t in doc["teams"]:
            for key in ("rankDelta", "followersDelta", "isNew"):
                self.assertIn(key, t, t.get("name"))
            self.assertIsInstance(t["isNew"], bool)
        snaps = ROOT / "data" / "follower_snapshots"
        self.assertTrue((snaps / "2026-12-28.json").exists())  # 2026-12-28 최초 기준 스냅샷
        if doc["comparedTo"] is None:
            # 최초 기준일 — 등락을 지어내지 않는다
            self.assertTrue(all(m["rankDelta"] is None and m["followersDelta"] is None and m["isNew"] is False
                                for m in doc["members"]))
            self.assertTrue(all(t["rankDelta"] is None and t["followersDelta"] is None and t["isNew"] is False
                                for t in doc["teams"]))
            # 기준 스냅샷(2026-12-28)은 과거 원본 그대로 — 그 뒤 수동 정리로 현재 doc 은 보정본이다.
            #  · 라운드6 커밋2: ≠ME 菅波 美玲(스냅샷 rank 61 · 138,093) 졸업 → 제거.
            #  · 라운드7: 島村嬉唄(きゅるりんってしてみて · 스냅샷 rank 76 · 120,918) 탈퇴 ·
            #    エンジェルリリア(ハイシーユース · 스냅샷 rank 6131 · 255) 활동휴지 → 제거.
            #  · 2026-12-29 유키 #114084: artist 3팀 朝練ガールズ(548위) · すごいバンド名にしたかった。(584위) ·
            #    哲誠(1174위) = 멤버 9명(handles: ufk_yeshappy·ikuro9·yamaga_jr_gong·bavorock0223·sugoigasuto·
            #    kousukeusemusic·boasenpai·buchi_sugoi_usa·tsi_999) → 제거(팀 3팀도 함께).
            #    · 멤버: 스냅샷에서 위 12명을 뺀 전원이 같은 팔로워, 순서·rank 는 스냅샷 순서대로 다시 매긴 값.
            #    · 팀: ≠ME 1,946,114→1,808,021 · きゅるりんってしてみて 649,615→528,697 ·
            #      ハイシーユース 24,103→23,848. 팀 순위는 새 followersSum 으로 다시 정렬한 값.
            snap = json.loads((snaps / "2026-12-28.json").read_text(encoding="utf-8"))
            self.assertEqual(snap["members"]["suganami_mirei"], {"rank": 61, "followers": 138093})
            self.assertEqual(snap["members"]["uta__0624"], {"rank": 76, "followers": 120918})
            self.assertEqual(snap["members"]["lilia_hns"], {"rank": 6131, "followers": 255})
            # artist 3팀 9명 (#114084) — 스냅샷에는 원본 그대로 남아 있다(과거 스냅샷 무변경)
            self.assertEqual(snap["members"]["ufk_yeshappy"], {"rank": 1149, "followers": 8427})
            self.assertEqual(snap["members"]["tsi_999"], {"rank": 3326, "followers": 1882})
            self.assertEqual(snap["teams"]["朝練ガールズ"], {"rank": 548, "followersSum": 14133})
            self.assertEqual(snap["teams"]["すごいバンド名にしたかった"], {"rank": 584, "followersSum": 12598})
            self.assertEqual(snap["teams"]["哲誠"], {"rank": 1174, "followersSum": 1882})
            removed = {"suganami_mirei", "uta__0624", "lilia_hns",
                       "ufk_yeshappy", "ikuro9", "yamaga_jr_gong", "bavorock0223", "sugoigasuto",
                       "kousukeusemusic", "boasenpai", "buchi_sugoi_usa", "tsi_999"}
            removed_teams = {"朝練ガールズ", "すごいバンド名にしたかった", "哲誠"}
            self.assertEqual(len(snap["members"]) - len(removed), len(doc["members"]))
            self.assertEqual(len(snap["teams"]) - len(removed_teams), len(doc["teams"]))
            self.assertEqual({m["handle"] for m in doc["members"]} & removed, set())
            self.assertEqual({t["teamKey"] for t in doc["teams"]} & removed_teams, set())
            exp_members = sorted([(h, v) for h, v in snap["members"].items() if h not in removed],
                                 key=lambda kv: kv[1]["rank"])
            for i, (h, v) in enumerate(exp_members, 1):
                m = doc["members"][i - 1]
                self.assertEqual(m["handle"], h, i)
                self.assertEqual(m["followers"], v["followers"], h)
                self.assertEqual(m["rank"], i, h)
            team_over = {"me": 1809621, "きゅるりんってしてみて": 528697, "ハイシーユース": 23848}
            exp_teams = sorted([(tk, team_over.get(tk, v["followersSum"]), v["rank"])
                                for tk, v in snap["teams"].items() if tk not in removed_teams],
                               key=lambda x: (-x[1], x[2]))
            for i, (tk, s, _) in enumerate(exp_teams, 1):
                t = doc["teams"][i - 1]
                self.assertEqual(t["teamKey"], tk, i)
                self.assertEqual(t["followersSum"], s, tk)
                self.assertEqual(t["rank"], i, tk)
        else:
            # 비교 기준일이 있으면 그 스냅샷에서 계산한 값과 정확히 같아야 한다
            prev_path = snaps / (doc["comparedTo"] + ".json")
            self.assertTrue(prev_path.exists(), doc["comparedTo"])
            prev = json.loads(prev_path.read_text(encoding="utf-8"))
            for m in doc["members"]:
                p = prev["members"].get(m["handle"])
                if p is None:
                    self.assertIs(m["isNew"], True, m["handle"])
                else:
                    self.assertEqual(m["rankDelta"], p["rank"] - m["rank"], m["handle"])
                    self.assertEqual(m["followersDelta"], m["followers"] - p["followers"], m["handle"])
            for t in doc["teams"]:
                p = prev["teams"].get(t["teamKey"])
                if p is None:
                    self.assertIs(t["isNew"], True, t["teamKey"])
                else:
                    self.assertEqual(t["rankDelta"], p["rank"] - t["rank"], t["teamKey"])
                    # 2026-12-30 #114941 — 팀 증감은 양쪽 스냅샷 모두에 있던 공통 멤버(both snapshots) 기준.
                    #  졸업·이탈 멤버의 팔로워를 빼지 않는다. 스냅샷에 members 목록이 없을 때만 예전 공식.
                    if isinstance(p.get("members"), list):
                        common = [h for h in t["memberHandles"] if h in set(p["members"])]
                        if common:
                            exp = (sum(m["followers"] for m in doc["members"] if m["handle"] in common)
                                   - sum(prev["members"][h]["followers"] for h in common))
                            self.assertEqual(t["followersDelta"], exp, t["teamKey"])
                        else:
                            self.assertIsNone(t["followersDelta"], t["teamKey"])
                        added = len(set(t["memberHandles"]) - set(p["members"]))
                        removed = len(set(p["members"]) - set(t["memberHandles"]))
                        self.assertEqual(t["membersAddedCount"], added, t["teamKey"])
                        self.assertEqual(t["membersRemovedCount"], removed, t["teamKey"])
                        self.assertEqual(t["membersComparedCount"], len(common), t["teamKey"])
                        self.assertIs(t["memberCompositionChanged"], bool(added or removed), t["teamKey"])
                    else:
                        self.assertEqual(t["followersDelta"], t["followersSum"] - p["followersSum"], t["teamKey"])

    def test_team_delta_counts_only_common_members_between_snapshots(self):
        """#114941 — ≠ME ・ きゅるりん ・ あまいものつめあわせ 의 폭락(졸업 멤버 포함 차이)이 사라지고 공통 멤버 증감만 남는다."""
        doc = json.loads(read("data/idol_member_followers.json"))
        snap = json.loads(read("data/follower_snapshots/2026-12-28.json"))
        teams = {t["name"]: t for t in doc["teams"]}
        # ≠ME — 菅波 美玲(138,093) 졸업 · 공통 11명 +1,763 (예전 표시 -136,330)
        me = teams["≠ME"]
        self.assertEqual(me["followersDelta"], 1763)
        self.assertIs(me["memberCompositionChanged"], True)
        self.assertEqual((me["membersAddedCount"], me["membersRemovedCount"], me["membersComparedCount"]), (3, 1, 11))
        self.assertNotIn("suganami_mirei", me["memberHandles"])
        self.assertIn("suganami_mirei", snap["teams"]["me"]["members"])
        # きゅるりんってしてみて — うた(120,918) 졸업 · 공통 3명 +342 (예전 표시 -120,576)
        kyuru = teams["きゅるりんってしてみて"]
        self.assertEqual(kyuru["followersDelta"], 342)
        self.assertIs(kyuru["memberCompositionChanged"], True)
        self.assertEqual((kyuru["membersAddedCount"], kyuru["membersRemovedCount"], kyuru["membersComparedCount"]), (0, 1, 3))
        # あまいものつめあわせ — 13mizuki_5 이탈 · 공통 4명 -155
        ama = teams["あまいものつめあわせ"]
        self.assertEqual(ama["followersDelta"], -155)
        self.assertIs(ama["memberCompositionChanged"], True)
        self.assertEqual((ama["membersAddedCount"], ama["membersRemovedCount"], ama["membersComparedCount"]), (1, 1, 4))
        # 구성 변경이 없는 팀은 플래그 false · 예전과 같은 증감
        love = teams["=LOVE"]
        self.assertIs(love["memberCompositionChanged"], False)
        self.assertEqual(love["membersAddedCount"], 0)
        self.assertEqual(love["membersRemovedCount"], 0)
        self.assertEqual(love["followersDelta"], love["followersSum"] - snap["teams"]["love"]["followersSum"])
        # 스냅샷 teams[tk].members 합은 followersSum 과 정확히 같고, 인원은 countedMembers 와 같다
        doc_by_handle = {m["handle"]: m for m in doc["members"]}
        for tk, rec in snap["teams"].items():
            hs = rec.get("members")
            self.assertIsInstance(hs, list, tk)
            self.assertEqual(len(hs), len(set(hs)), tk)
            self.assertEqual(sum(snap["members"][h]["followers"] for h in hs), rec["followersSum"], tk)
        for t in doc["teams"]:
            self.assertIsInstance(t.get("memberHandles"), list, t["teamKey"])
            self.assertEqual(len(t["memberHandles"]), t["countedMembers"], t["teamKey"])
            self.assertEqual(sum(doc_by_handle[h]["followers"] for h in t["memberHandles"]), t["followersSum"], t["teamKey"])

    def test_common_member_team_delta_helper_and_fallback(self):
        """헬퍼: 공통 멤버만 비교 · 추가/제외 수 · 공통 0명이면 None · 목록 없으면 None(폴백 신호)."""
        prev_members = {"a": {"rank": 1, "followers": 100}, "b": {"rank": 2, "followers": 50}, "gone": {"rank": 3, "followers": 900}}
        curr = {"a": 110, "b": 40, "new": 30}
        self.assertEqual(followers.common_member_team_delta(curr, ["a", "b", "gone"], prev_members), (0, 1, 1, 2))
        # 공통 멤버가 없으면 숫자를 지어내지 않는다
        self.assertEqual(followers.common_member_team_delta({"new": 30}, ["gone"], prev_members), (None, 1, 1, 0))
        # members 목록이 없는 옛 스냅샷은 폴백 신호 None
        self.assertIsNone(followers.common_member_team_delta(curr, None, prev_members))
        # 반환 (delta, added, removed, common) — delta = (110+40) - (100+50) = 0

    def test_apply_deltas_team_common_members_when_snapshot_has_members_list(self):
        doc = {"comparedTo": None, "members": [
            {"rank": 1, "handle": "a", "name": "A", "followers": 110, "teamKey": "t1", "tier": "underground"},
            {"rank": 2, "handle": "b", "name": "B", "followers": 40, "teamKey": "t1", "tier": "underground"},
        ], "teams": [
            {"rank": 1, "name": "T1", "teamKey": "t1", "followersSum": 150, "memberCount": 2, "countedMembers": 2,
             "tier": "underground", "memberHandles": ["a", "b"]},
        ]}
        prev = {"date": "2026-12-21",
                "members": {"a": {"rank": 1, "followers": 100}, "b": {"rank": 2, "followers": 50}, "gone": {"rank": 3, "followers": 900}},
                "teams": {"t1": {"rank": 1, "followersSum": 1050, "members": ["a", "b", "gone"]}}}
        followers.apply_deltas(doc, prev)
        t = doc["teams"][0]
        self.assertEqual(t["followersDelta"], 0)          # 110+40 − (100+50) · gone 900 은 빼고
        self.assertIs(t["memberCompositionChanged"], True)
        self.assertEqual((t["membersAddedCount"], t["membersRemovedCount"], t["membersComparedCount"]), (0, 1, 2))

    def test_live_doc_exposes_available_snapshots_for_period_tabs(self):
        """기간 탭(주/월/분기/반년/연도) — 문서의 availableSnapshots 가 실제 스냅샷 파일 목록과 일치한다."""
        doc = json.loads(read("data/idol_member_followers.json"))
        snaps = ROOT / "data" / "follower_snapshots"
        on_disk = sorted(p.name[:-5] for p in snaps.glob("*.json")
                         if followers.SNAPSHOT_DATE_RE.match(p.name))
        self.assertIn("availableSnapshots", doc)
        self.assertEqual(doc["availableSnapshots"], on_disk)
        self.assertIn("2026-12-28", doc["availableSnapshots"])
        self.assertIn(doc["checkedAt"], doc["availableSnapshots"])


class RankingPageTests(unittest.TestCase):
    def setUp(self):
        self.html = read("ranking.html")
        self.head = head_of(self.html)
        self.js = read("assets/ranking.js")
        self.css = read("assets/ranking.css")
        self.landing_css = read("assets/landing.css")
        self.ja = read("ranking-ja.html")

    def test_static_ko_ja_pairs_are_clean(self):
        ko = re.findall(r'data-ko="([^"]+)"', self.html)
        ja = re.findall(r'data-ja="([^"]+)"', self.html)
        self.assertEqual(len(ko), len(ja))
        self.assertGreater(len(ko), 20)
        for v in ko:
            self.assertFalse(JA.search(v), v)
        for v in ja:
            self.assertFalse(HANGUL.search(v), v)

    def test_required_tabs_regions_and_status_banner(self):
        for needle in ('id="rk-panel-members"', 'id="rk-panel-teams"', 'id="rk-member-list"',
                       'id="rk-team-list"', 'id="rk-search"', 'id="rk-team-filter"',
                       'id="rk-member-result"', 'id="rk-team-result"', 'id="rk-member-empty"',
                       'id="rk-team-empty"', 'id="lang-toggle"', 'id="loading"',
                       'id="load-error"', 'id="retry-btn"', 'id="rk-checked-at"',
                       'id="rk-member-count"', 'id="rk-team-count"', 'id="rk-partial-count"',
                       'id="ranking-status-banner"', 'id="rk-asof"', 'id="rk-stale-badge"',
                       'data-rk-tab="members"', 'data-rk-tab="teams"', 'role="tablist"',
                       'role="tab"', 'role="tabpanel"', 'aria-selected="true"', 'aria-selected="false"',
                       'aria-current="page"', 'data-page="ranking.html"',
                       # 전체 / 메이저 / 지하 필터 칩 + 분류 기준 안내
                       'data-rk-tier="all"', 'data-rk-tier="major"', 'data-rk-tier="underground"',
                       'aria-pressed="true"', 'class="rk-tier-chips"', 'class="rk-tier-note"'):
            self.assertIn(needle, self.html, needle)
        # 상단 안내는 가짜 샘플 문구가 아니라 사실 표기(집계 완료 · 기준 시각과 게재 인원은 JS 가 데이터에서 채운다)
        self.assertNotIn("샘플 데이터", self.html)
        self.assertNotIn("실제 수치가 아닙니다", self.html)
        self.assertIn("📊 집계 완료 · 팔로워 수는 집계 시점 기준", self.html)
        self.assertIn("📊 集計済み・フォロワー数は集計時点基準", self.html)
        self.assertNotIn("집계 중", self.html)
        self.assertNotIn("集計中", self.html)
        # 기준 시각은 YYYY-MM-DD HH:MM JST 형식으로 상단에 고정 표기
        self.assertIn("집계 시점: 2026-12-28 05:16 JST", self.html)
        self.assertIn("集計時点: 2026-12-28 05:16 JST", self.html)
        # 7일 이상 지나면 보이는 오래됨 배지(기본 숨김)
        self.assertIn('id="rk-stale-badge" hidden data-ko="오래됨" data-ja="更新が古い"', self.html)
        # 탭 이름 — 2026-12-30 #117724·#117732 `그룹 합계` + `🌐 SNS 합계` 통합으로 2탭
        self.assertIn("data-ko=\"👤 멤버 랭킹\" data-ja=\"👤 メンバーランキング\"", self.html)
        self.assertIn("data-ko=\"👥 그룹 랭킹\" data-ja=\"👥 グループランキング\"", self.html)
        self.assertNotIn('data-rk-tab="sns"', self.html)
        self.assertNotIn('id="rk-panel-sns"', self.html)
        # 🐼 2탭 50:50 한 줄 그리드 (세 번째 SNS 탭 제거)
        tabs_rule = re.search(r"\.rk-tabs\s*\{([^}]*)\}", self.css, re.S).group(1)
        self.assertIn("repeat(2, minmax(0, 1fr))", tabs_rule)
        # 통합 그룹 랭킹 패널 안에 SNS 플랫폼 토글 칩·리스트·결과가 모두 있다
        panel = self.html.split('id="rk-panel-teams"', 1)[1].split("</section>", 1)[0]
        for needle in ('id="rk-sns-plat-bar"', 'data-rk-sns-plat="x"', 'data-rk-sns-plat="youtube"',
                       'data-rk-sns-plat="instagram"', 'data-rk-sns-plat="tiktok"',
                       'id="rk-sns-plat-reset"', 'id="rk-team-note"', 'id="rk-sns-note"',
                       'id="rk-team-result"', 'id="rk-team-list"', 'id="rk-team-empty"'):
            self.assertIn(needle, panel, needle)
        # 1줄 소개 문구(#117806) — 🌐·그룹합계·SNS합계 언급 제거
        self.assertIn('data-ko="아이돌·그룹의 SNS 팔로워 랭킹을 한눈에 확인하세요."', self.html)
        self.assertIn('data-ja="アイドル・グループのSNSフォロワー数をランキングでチェック！"', self.html)
        self.assertNotIn("🌐 SNS 합계", self.html)
        self.assertNotIn("🌐 SNS合計", self.html)
        self.assertIn("데이터는 참고값입니다", self.html)
        self.assertIn("データは参考値です", self.html)
        self.assertIn("일부 집계", self.html)
        self.assertIn("一部集計", self.html)
        # 필터 칩 문구(한/일)와 분류 기준 안내 문구
        self.assertIn('data-rk-tier="all" aria-pressed="true" data-ko="전체" data-ja="すべて">전체</button>', self.html)
        self.assertIn('data-rk-tier="major" aria-pressed="false" data-ko="메이저" data-ja="メジャー">메이저</button>', self.html)
        self.assertIn('data-rk-tier="underground" aria-pressed="false" data-ko="지하" data-ja="地下">지하</button>', self.html)
        self.assertIn("메이저 분류 기준은 오시스테 자체 기준이며 추후 보정될 수 있어요", self.html)
        self.assertIn("メジャー分類の基準は推しステ独自の基準で、今後見直す場合があります", self.html)

    def test_nav_and_footer_links(self):
        hero = self.html.split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
        for href in ("idol-stay.html", "venues.html", "planner.html", "top.html", "ranking.html"):
            self.assertIn('href="%s"' % href, hero, href)
        for href in ('idol-stay.html', 'venues.html', 'planner.html', 'top.html', 'rookies.html',
                     'board.html', 'shop.html', 'groupbuy.html', 'ads.html', 'anniversary.html',
                     'oshi-board.html', 'legal.html'):
            self.assertIn('href="%s' % href, self.html, href)
        self.assertIn('id="lang-toggle"', self.html)

    def test_seo_head_jsonld_and_ga4_follow_existing_rules(self):
        head = self.head
        title = re.search(r"<title>(.*?)</title>", head, re.S).group(1)
        desc = meta(head, "name", "description")
        self.assertEqual(title, "오시스테 · 🏆 멤버·그룹 X 팔로워 랭킹")
        self.assertTrue(desc and len(desc) >= 40)
        self.assertIsNone(JA.search(desc))
        self.assertIsNone(JA.search(title))
        self.assertEqual(meta(head, "property", "og:site_name"), "오시스테 (推しステ)")
        self.assertEqual(meta(head, "property", "og:locale"), "ko_KR")
        self.assertEqual(meta(head, "property", "og:locale:alternate"), "ja_JP")
        self.assertEqual(meta(head, "property", "og:title"), title)
        self.assertEqual(meta(head, "name", "twitter:title"), title)
        self.assertEqual(meta(head, "property", "og:description"), desc)
        self.assertEqual(meta(head, "name", "twitter:description"), desc)
        self.assertEqual(meta(head, "name", "author"), "오시스테 (Oshiste)")
        self.assertEqual(meta(head, "property", "og:url"), "https://oshiste.com/ranking.html")
        self.assertIn('<link rel="canonical" href="https://oshiste.com/ranking.html">', head)
        self.assertIn('<link rel="alternate" hreflang="ko" href="https://oshiste.com/ranking.html">', head)
        self.assertIn('<link rel="alternate" hreflang="x-default" href="https://oshiste.com/ranking.html">', head)
        # 2026-12-28 GSC 중복 canonical 정리 — ‑ja 스텁을 지목하는 hreflang ja 는 뺐다
        self.assertNotIn('hreflang="ja"', head)
        # 실제 수집 데이터가 반영된 상태 — 검색 색인 허용(샘플 동안은 sync 스크립트가 noindex 로 둔다)
        self.assertEqual(meta(head, "name", "robots"), "index,follow")
        self.assertIn('<meta name="color-scheme" content="dark light">', head)
        self.assertIn("G-G7CJCNWMYN", head)
        self.assertEqual(head.count("G-G7CJCNWMYN"), 2)  # script src + gtag('config')
        self.assertIn("gtag('set', 'send_page_view', false);", head)
        self.assertIn("gtag('event', 'page_view', { site_language:", head)
        self.assertEqual(head.count("googletagmanager.com/gtag/js?id=G-G7CJCNWMYN"), 1)
        self.assertIn('<script src="assets/ga4-events.js?v=20261227" defer></script>', head)
        self.assertEqual(head.count('<meta name="google-site-verification" content="sYOV-07I9zbLm1mX8ibwmbPmfDalwxr930BxmKNOGNU" />'), 1)
        # JSON-LD 1블록 · WebSite + CollectionPage + BreadcrumbList · 샘플 팔로워 숫자는 구조화 데이터에 넣지 않는다
        blocks = LD_RE.findall(self.html)
        self.assertEqual(len(blocks), 1)
        doc = json.loads(blocks[0])
        self.assertEqual(doc["@context"], "https://schema.org")
        graph = doc["@graph"]
        self.assertEqual([n["@type"] for n in graph], ["WebSite", "CollectionPage", "BreadcrumbList"])
        site, page, crumb = graph
        self.assertEqual(site["@id"], "https://oshiste.com/idol-stay.html#website")
        self.assertEqual(page["@id"], "https://oshiste.com/ranking.html#webpage")
        self.assertEqual(page["url"], "https://oshiste.com/ranking.html")
        self.assertEqual(page["name"], title)
        self.assertEqual(page["description"], desc)
        self.assertEqual(page["isPartOf"], {"@id": "https://oshiste.com/idol-stay.html#website"})
        self.assertEqual(crumb["itemListElement"][0]["item"], "https://oshiste.com/idol-stay.html")
        self.assertEqual(crumb["itemListElement"][1]["item"], "https://oshiste.com/ranking.html")
        self.assertNotIn("followers", blocks[0].lower())
        real = json.loads(read("data/idol_member_followers.json"))
        top = real["members"][0]["followers"]
        self.assertNotIn(str(top), blocks[0])
        self.assertNotIn("{:,}".format(top), blocks[0])
        # 샘플 숫자가 JSON-LD 에 새지 않도록 문자열이 정밀하게 한국어만 포함하는지 확인
        def walk_str(obj):
            if isinstance(obj, dict):
                for v in obj.values():
                    yield from walk_str(v)
            elif isinstance(obj, list):
                for v in obj:
                    yield from walk_str(v)
            elif isinstance(obj, str):
                yield obj
        for s in walk_str(doc):
            if "alternateName" in s:
                continue
            if s in ("推しステ",):
                continue
            self.assertIsNone(JA.search(s.replace("推しステ", "")), s)

    def test_scripts_loading_order_and_shared_design(self):
        # lang-detect 가 head 첫 script
        first = self.head.find("<script src=")
        self.assertNotEqual(first, -1)
        self.assertTrue(self.head[first:].startswith('<script src="assets/lang-detect.js?v=20261226"></script>'))
        self.assertIn('<link rel="stylesheet" href="assets/landing.css?v=20261230a">', self.head)
        self.assertIn('<link rel="stylesheet" href="assets/ranking.css?v=20270101b">', self.head)
        self.assertIn('<script src="assets/landing.js?v=20261226" defer></script>', self.html)
        self.assertIn('<script src="assets/ranking.js?v=20270102b" defer></script>', self.html)
        self.assertIn('<link rel="stylesheet" href="assets/team-card.css?v=20270101b">', self.head)
        self.assertIn('<script src="assets/team-card.js?v=20270102e" defer></script>', self.html)
        self.assertIn("OshisteLang.detect", self.js)

    def test_js_reads_data_and_renders_both_rankings(self):
        self.assertIn('DATA_URL = "data/idol_member_followers_web.json"', self.js)
        for needle in ("filteredMembers", "rk-team-filter", "rk-search", "data-rk-tab",
                       "rk-member-list", "rk-team-list", "isSample", "checkedAt",
                       "일부 집계", "一部集計", "공식 X", "公式X", "handle", "teamKey",
                       "OshisteGA4", "idol-stay.html?team=",
                       "target=\"_blank\"", "rel=\"noopener noreferrer\"",
                       # 기준 시각 고정 표기 · 7일 이상 오래됨 배지
                       "checkedAtLabel", "rk-stale-badge", "STALE_DAYS = 7", "isStale",
                       # 수집 커버리지 사실 표기
                       "coverage", "ranking-status-banner", "statusDone", "uniqueMembers",
                       # 배너는 카드와 같은 게재 인원(uniqueMembers) · 진행 중 문구 없음
                       "集計済み", "人掲載", "집계 완료", "명 게재",
                       # null/paused 계정 제외(0 으로 바꾸지 않음) · 상태값 확장
                       "followers === null", "protected", "suspended", "not_found",
                       # 전체 / 메이저 / 지하 필터 — 두 탭 공통, 필터 결과 기준 재랭킹
                       "tierAllows", "tierOf", "data-rk-tier", "data-tier", "ranking_tier",
                       "i + 1", "syncTierChips", "setTier", "major", "underground",
                       # 행 클릭 → 팀 카드 팝업 · ?team= 파라미터 · team-card 자산 연결
                       "data-team-card", "OshisteTeamCard", "resolveTeamKey", "queryParam(\"team\")",
                       "a.rank-handle", "rank-name-btn"):
            self.assertIn(needle, self.js, needle)
        self.assertIn('suffix: "만"', self.js)
        self.assertIn('suffix: "万"', self.js)
        self.assertIn('(lang === "ja" ? "万" : "만")', self.js)
        # 배너에서 게재 인원 외의 수집 원본 수 표기와 '수집 중' 문구는 사라졌다
        for gone in ("収集中", "収集完了", "수집 완료", "수집 중", "수집이 진행 중"):
            self.assertNotIn(gone, self.js, gone)
        # 외부 링크는 새 탭 + noopener, HTML 은 escape
        self.assertIn("function esc(", self.js)
        self.assertNotIn("innerHTML = state", self.js)
        self.assertNotIn("eval(", self.js)
        self.assertNotIn("miniapp/", self.html + self.js)
        self.assertNotIn("sena-office", self.html + self.js)
        self.assertEqual(idol.public_safety_violations(self.html), [])
        self.assertEqual(idol.public_safety_violations(self.js), [])

    def test_tier_badge_and_kpi_balance_markup(self):
        # 멤버·그룹 행 공통 작은 메이저·지하 배지 + 왼쪽 포인트 선
        for needle in ("tierBadgeHtml", "rank-tier", "tierMajor", "tierUnderground"):
            self.assertIn(needle, self.js, needle)
        ko_block = self.js.split("ko: {")[1].split("ja: {")[0]
        ja_block = self.js.split("ja: {")[1]
        self.assertNotIn("メジャー", ko_block)
        self.assertIn('tierMajor: "메이저"', ko_block)
        self.assertIn('tierUnderground: "지하"', ko_block)
        self.assertIn('tierMajor: "メジャー"', ja_block)
        self.assertIn('tierUnderground: "地下"', ja_block)
        self.assertIsNone(HANGUL.search(ja_block.split("\n  };")[0]))
        for sel in (".rank-tier", ".rank-tier.major", ".rank-tier.underground",
                    '.rank-row[data-tier="major"]', '.rank-row[data-tier="underground"]'):
            self.assertIn(sel, self.css, sel)
        # 상단 KPI — 첫 카드는 연도(작은 줄)+월·일(큰 숫자), 4카드 flex 중앙 정렬, 천단위 쉼표
        self.assertIn('id="rk-checked-year"', self.html)
        self.assertIn('id="rk-checked-at"', self.html)
        self.assertIn('rk-stat-year', self.html)
        for needle in ("rk-stat-year", "flex-direction: column", "align-items: center",
                       "justify-content: center", "min-height: 88px"):
            self.assertIn(needle, self.css, needle)
        self.assertIn('dm[2] + "/" + dm[3]', self.js)
        for needle in ("exactNumber(counts.members", "exactNumber(counts.teams", "exactNumber(partial)"):
            self.assertIn(needle, self.js, needle)

    def test_region_filter_and_sort_ui(self):
        # 지역 필터 칩 — 전체/오사카/도쿄/기타 (JA: すべて/大阪/東京/その他)
        for value, ko, ja in (("all", "전체", "すべて"), ("osaka", "오사카", "大阪"),
                              ("tokyo", "도쿄", "東京"), ("nagoya", "나고야", "名古屋"),
                              ("fukuoka", "후쿠오카", "福岡"), ("other", "기타", "その他")):
            self.assertIn('data-rk-region="%s"' % value, self.html, value)
            self.assertIn('data-ko="%s" data-ja="%s"' % (ko, ja), self.html, value)
        # 칩 순서: 전체 / 오사카 / 도쿄 / 나고야 / 후쿠오카 / 기타
        idx = [self.html.index('data-rk-region="%s"' % v) for v in ("all", "osaka", "tokyo", "nagoya", "fukuoka", "other")]
        self.assertEqual(idx, sorted(idx))
        for needle in ("REGION_KEYS", "nagoya", "fukuoka"):
            self.assertIn(needle, self.js, needle)
        # 정렬 셀렉트 — 많은 순 / 적은 순 두 개만 (JA: 多い順 / 少ない順)
        self.assertIn('id="rk-sort"', self.html)
        self.assertIn('data-ko="많은 순" data-ja="多い順"', self.html)
        self.assertIn('data-ko="적은 순" data-ja="少ない順"', self.html)
        self.assertNotIn("이름순", self.html)
        self.assertNotIn("名前順", self.html)
        for needle in ("regionAllows", "regionOf", "ranking_region", "data-rk-region",
                       "rk-sort", "ranking_sort", "rankMapByDesc", "state.sort === \"asc\""):
            self.assertIn(needle, self.js, needle)
        for cls in (".rk-region-chips", ".rk-region-chip", ".rk-region-chip.active", ".rk-sort-bar", ".rk-sort-select"):
            self.assertIn(cls, self.css, cls)

    def test_css_mobile_tab_target_44px_and_design_tokens(self):
        # 탭 칩 44px 이상 (모바일 390x844)
        tab_rule = re.search(r"\.rk-tab\s*\{([^}]*)\}", self.css, re.S).group(1)
        heights = [int(x) for x in re.findall(r"(?:min-height|height)\s*:\s*(\d+)px", tab_rule)]
        self.assertTrue(heights and all(h >= 44 for h in heights), heights)
        # 기존 팔레트·폰트 토큰을 그대로 쓴다(새 디자인 체계 없음)
        for token in ("var(--accent)", "var(--pink-soft)", "var(--mint-soft)", "var(--amber-soft)", "var(--line)"):
            self.assertIn(token, self.css)
        self.assertIn("Hiragino Maru Gothic ProN", self.landing_css)
        self.assertIn("ヒラギノ丸ゴ ProN", self.landing_css)
        for color in ("#FFFDFB", "#F2789B", "#A8E6CF"):
            self.assertIn(color, self.landing_css)
        # 필터 칩(전체/메이저/지하)도 모바일 44px 이상
        chip_rule = re.search(r"\.rk-tier-chip\s*\{([^}]*)\}", self.css, re.S).group(1)
        chip_heights = [int(x) for x in re.findall(r"(?:min-height|height)\s*:\s*(\d+)px", chip_rule)]
        self.assertTrue(chip_heights and all(h >= 44 for h in chip_heights), chip_heights)
        for cls in (".rk-tier-chips", ".rk-tier-chip", ".rk-tier-chip.active", ".rk-tier-note"):
            self.assertIn(cls, self.css, cls)
        # JA 탭 글자가 넘치지 않도록 언어별 크기 조정이 있다
        self.assertIn('html[data-lang="ja"] .rk-tab', self.css)
        # 순위 행·배지 스타일
        for cls in (".rank-list", ".rank-row", ".rank-no", ".rank-ava", ".rank-name",
                    ".rank-team", ".rank-badge.partial", ".rank-badge.full", ".rank-count",
                    ".rank-exact", ".rk-status-banner", ".rk-asof", ".rk-stale-badge",
                    ".rk-controls", ".rk-search"):
            self.assertIn(cls, self.css, cls)

    def test_rank_delta_note_markup_js_and_styles(self):
        # comparedTo 가 없을 때 상단에 안내 한 줄만(D-KO/JA) — 화살표는 JS 가 comparedTo 있을 때만 그린다
        self.assertIn('id="rk-delta-note"', self.html)
        self.assertIn('data-ko="📈 다음 주 갱신부터 전주 대비 등락 표시"', self.html)
        self.assertIn('data-ja="📈 次回更新から前週比を表示"', self.html)
        for needle in ("comparedTo", "rankDelta", "followersDelta", "isNew",
                       "다음 주 갱신부터 전주 대비 등락 표시", "次回更新から前週比を表示",
                       "rank-delta up", "rank-delta down", "rank-delta same", "rank-delta new",
                       "rank-fdelta up", "rank-fdelta down", "rk-delta-note", "▲ ", "▼ ", "NEW",
                       "rankDeltaBadge", "followersDeltaHtml", "rankPosHtml", "compactDelta",
                       "delta: { rank: rankDeltaBadge, followers: followersDeltaHtml, compact: compactDelta }"):
            self.assertIn(needle, self.js, needle)
        for sel in (".rk-delta-note", ".rank-pos", ".rank-delta", ".rank-delta.up", ".rank-delta.down",
                    ".rank-delta.same", ".rank-delta.new", ".rank-fdelta", ".rank-fdelta.up", ".rank-fdelta.down"):
            self.assertIn(sel, self.css, sel)
        # 기존 그리드에서 첫 열이 등락 배지 폭만큼 늘어날 수 있어야 한다(모바일 줄바꿈 보호)
        self.assertIn("minmax(30px, max-content)", self.css)

    def test_ja_stub_entry_is_japanese_only_and_redirects(self):
        self.assertTrue(self.ja.startswith('<!DOCTYPE html>\n<html lang="ja" data-lang="ja">'))
        self.assertEqual(HANGUL.findall(self.ja), [])
        # 2026-12-28 GSC 중복 canonical 정리 — 스텁은 색인 대상이 아니라 도착 KO 페이지로 canonical 을 모은다
        self.assertIn('<link rel="canonical" href="https://oshiste.com/ranking.html">', self.ja)
        self.assertNotIn('<link rel="canonical" href="https://oshiste.com/ranking-ja.html">', self.ja)
        self.assertNotIn("hreflang", self.ja)
        self.assertNotIn("http-equiv", self.ja)  # meta refresh 금지(X 카드 크롤러)
        self.assertIn('window.location.replace("ranking.html?" + rest.join("&"))', self.ja)
        self.assertIn('href="ranking.html?lang=ja"', self.ja)
        self.assertIn('window.OshisteLang.save("ja")', self.ja)
        self.assertIn('<script src="assets/lang-detect.js?v=20261226"></script>', self.ja)
        self.assertIn("og-image-ja.png", self.ja)


class RankingNavTests(unittest.TestCase):
    PAGE_TARGETS = (
        "venues.html", "top.html", "anniversary.html", "planner.html", "oshi-board.html",
        "rookies.html", "idol-stay.html", "config/idol_stay_template.html",
        "osaka-kpop.html", "osaka-jidol.html", "osaka-chika-idol.html", "osaka-artist.html",
        "osaka-oshi.html", "shinsaibashi-idol.html", "umeda-idol.html", "namba-idol.html",
        "amemura-beyond.html", "osaka-today.html",
    )
    ANCHOR = '<a class="hero-board" href="ranking.html" data-ko="🏆 랭킹" data-ja="🏆 ランキング">🏆 랭킹</a>'

    def test_every_page_nav_has_ranking_link_in_hero(self):
        for name in self.PAGE_TARGETS:
            text = read(name)
            hero = text.split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
            self.assertIn(self.ANCHOR, hero.replace("\n", "").replace("        ", "").replace("      ", ""), name)
            self.assertEqual(idol.public_safety_violations(text), [], name)

    def test_ranking_link_keeps_existing_nav_order(self):
        # 2026-12-28 승인 순서: ① 랭킹 → ② 이달의 신인 → ③ 뉴스 → ④ 기념일 → ⑤ 주목 TOP 10 → ⑥ 회장 가이드 → ⑦ 내 원정
        #   → ⑧ 광고·홍보·배너 → ⑨ 게시판 → ⑩ 굿즈·체키 주문 → ⑪ 공동구매 → ⑫ 오시 게시판 → (끝) 공연 일정
        for name in ("config/idol_stay_template.html", "idol-stay.html"):
            hero = read(name).split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
            idx = [hero.index('href="%s"' % h) for h in (
                "ranking.html", "rookies.html", "news.html", "anniversary.html", "top.html",
                "venues.html", "planner.html", "ads.html", "board.html", "shop.html",
                "groupbuy.html", "oshi-board.html")]
            self.assertEqual(idx, sorted(idx), name)
            self.assertLess(hero.index('href="ranking.html"'), hero.index('href="ads.html"'), name)
        # 랜딩도 같은 순서: 랭킹이 맨 앞, 주목 TOP 10·회장 가이드·내 원정 뒤
        for name in ("osaka-kpop.html", "osaka-today.html"):
            hero = read(name).split('class="hero-meta"', 1)[1].split("</div>", 1)[0]
            self.assertLess(hero.index('href="ranking.html"'), hero.index('href="top.html"'), name)
            self.assertLess(hero.index('href="top.html"'), hero.index('href="venues.html"'), name)
            self.assertLess(hero.index('href="venues.html"'), hero.index('href="planner.html"'), name)
        # rookies: 현재 페이지(rookies) 앞에 랭킹
        text = read("rookies.html")
        self.assertLess(text.index('href="ranking.html"'), text.index('href="rookies.html"'), "rookies.html")

    def test_robots_allows_ranking_pages(self):
        robots = read("robots.txt")
        self.assertIn("Allow: /ranking.html", robots)
        self.assertIn("Allow: /ranking-ja.html", robots)

    def test_sitemap_includes_ranking_and_lastmod_follows_data(self):
        import xml.etree.ElementTree as ET
        import oshiste_sitemap as sitemap
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        root = ET.fromstring(read("sitemap.xml"))
        urls = root.findall("sm:url", ns)
        locs = [u.findtext("sm:loc", namespaces=ns) for u in urls]
        self.assertIn("https://oshiste.com/ranking.html", locs)
        # 2026-12-28 GSC 정리 — ranking-ja.html 스텁은 sitemap 에서 빠졌다
        self.assertNotIn("https://oshiste.com/ranking-ja.html", locs)
        pairs = dict(sitemap.DATA_DRIVEN_PAGES)
        self.assertEqual(pairs.get("ranking.html"), str(ROOT / "data" / "idol_member_followers.json"))
        last = sitemap.data_lastmod_dates()[("ranking.html")]
        block = next(u for u in urls if u.findtext("sm:loc", namespaces=ns) == "https://oshiste.com/ranking.html")
        self.assertEqual(block.findtext("sm:lastmod", namespaces=ns), last)


if __name__ == "__main__":
    unittest.main()
