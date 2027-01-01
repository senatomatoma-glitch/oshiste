"""오시스테 라운드5 자동 별칭 규칙(2026-12-29) 회귀 테스트.

`scripts/sync_idol_stay.py` 의 `_compute_auto_aliases` / `_auto_alias_blocked` 규칙 A~E 와
안전장치(라틴 단독·짧은 이름·일반 명사·솔로 겸임·라운드4 보류·수동 별칭 우선·멤버 명단 없는 그룹 제외)를
합성 프로필·이벤트로 검증한다. 네트워크·실데이터 의존 없음.
"""
import datetime
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_idol_stay as idol  # noqa: E402

NORM = idol._norm_name
NOW = datetime.datetime(2026, 12, 29, 12, 0, tzinfo=idol.JST)


def _profile(name, members, target_type="idol", aliases=None):
    return {
        "name": name, "gender": "female", "category": "underground", "genres": [],
        "target_type": target_type, "members": list(members),
        "membersKo": list(members), "memberProfiles": [{"name": m} for m in members],
        "evidence": "test", **({"aliases": list(aliases)} if aliases else {}),
    }


def _profiles(*rows):
    return {NORM(r["name"]): r for r in rows}


def _ev(title, lineup, eid="ev-1", **kw):
    ev = {
        "id": eid, "cat": "chika", "artist": title, "lineup": list(lineup),
        "start": "2027-01-10", "end": "2027-01-10", "portal": True, "venue": "VENUE",
    }
    ev.update(kw)
    return ev


def _build(profiles, events):
    doc, index = idol.build_teams_doc(events, profiles, NOW)
    return {t["name"]: t for t in doc["teams"]}, doc


class AutoAliasRulesTests(unittest.TestCase):
    def setUp(self):
        self.profiles = _profiles(
            _profile("テスト組", ["佐藤はなこ", "鈴木みどり", "高橋さくら"]),
            _profile("別の組", ["田中めい"]),
            _profile("共有組", ["田中めい"]),
            _profile("メンバー未登録組", []),
        )

    # ---- 규칙 A — 이름 괄호가 idol 그룹명 + 괄호 앞 이름이 그 그룹 members 와 일치 ----
    def test_rule_a_paren_group_and_member(self):
        rows, _ = _build(self.profiles, [_ev("イベント", ["テスト組", "佐藤はなこ(テスト組)"])])
        self.assertEqual(rows["佐藤はなこ(テスト組)"].get("aliasOf"), "テスト組")
        self.assertNotIn("photo", rows["佐藤はなこ(テスト組)"])

    def test_rule_a_requires_member_match(self):
        # 괄호 그룹명만 있고 괄호 앞 이름이 그 그룹 members 에 없으면 승격 금지
        rows, _ = _build(self.profiles, [_ev("イベント", ["テスト組", "別の人(テスト組)"])])
        self.assertIsNone(rows["別の人(テスト組)"].get("aliasOf"))

    def test_rule_a_ignores_group_without_member_roster(self):
        # members 명단이 비어 있는 그룹은 괄호 표기만으로 자동 승격하지 않는다
        rows, _ = _build(self.profiles, [_ev("イベント", ["メンバー未登録組", "新人ちゃん(メンバー未登録組)"])])
        self.assertIsNone(rows["新人ちゃん(メンバー未登録組)"].get("aliasOf"))

    # ---- 규칙 B — 괄호 앞 이름이 프로필 멤버(또는 기존 별칭 행) 이름과 일치 ----
    def test_rule_b_paren_base_member(self):
        rows, _ = _build(self.profiles, [_ev("イベント", ["佐藤はなこ(旧名さとこ)", "鈴木みどり(みどり)"]),])
        self.assertEqual(rows["佐藤はなこ(旧名さとこ)"].get("aliasOf"), "テスト組")
        self.assertEqual(rows["鈴木みどり(みどり)"].get("aliasOf"), "テスト組")

    def test_rule_b_multi_group_requires_event_context(self):
        # 같은 이름(田中めい)이 두 그룹에 있으면 이벤트 맥락 없이는 보류
        rows, _ = _build(self.profiles, [_ev("イベント", ["田中めい(旧名)"]),])
        self.assertIsNone(rows["田中めい(旧名)"].get("aliasOf"))
        # 같은 이벤트 라인업에 그룹이 함께 있으면 그 그룹으로 확정
        rows2, _ = _build(self.profiles, [_ev("イベント", ["別の組", "田中めい(旧名)"]),])
        self.assertEqual(rows2["田中めい(旧名)"].get("aliasOf"), "別の組")

    # ---- 규칙 C — 단일 그룹 공연 라인업의 기존 멤버 개별 표기 ----
    def test_rule_c_single_group_event_members(self):
        rows, _ = _build(self.profiles, [_ev("テスト組 定期公演", ["テスト組", "佐藤はなこ", "鈴木みどり"])])
        self.assertEqual(rows["佐藤はなこ"].get("aliasOf"), "テスト組")
        self.assertEqual(rows["鈴木みどり"].get("aliasOf"), "テスト組")

    def test_rule_c_disabled_for_ban_words_and_two_unknowns(self):
        rows, _ = _build(self.profiles, [_ev("テスト組 対バンライブ", ["テスト組", "佐藤はなこ"])])
        self.assertIsNone(rows["佐藤はなこ"].get("aliasOf"))
        # 신멤버(명단에 없는 이름)는 자동 승격 금지 — 기존 멤버만 승격
        rows2, _ = _build(self.profiles, [_ev("テスト組 定期公演", ["テスト組", "佐藤はなこ", "新メンバー花子"])])
        self.assertEqual(rows2["佐藤はなこ"].get("aliasOf"), "テスト組")
        self.assertIsNone(rows2["新メンバー花子"].get("aliasOf"))
        # 모르는 이름이 2명 이상이면 게스트 섞임으로 보고 아무도 승격하지 않는다
        rows3, _ = _build(self.profiles, [_ev("テスト組 定期公演", ["テスト組", "佐藤はなこ", "新メンバー花子", "新メンバー次郎"])])
        self.assertIsNone(rows3["佐藤はなこ"].get("aliasOf"))

    # ---- 규칙 D — 2명 라인업 [그룹, 멤버] + 제목에 그룹/멤버 명기 ----
    def test_rule_d_pair_lineup_title_mention(self):
        rows, _ = _build(self.profiles, [_ev("佐藤はなこ生誕祭2027", ["テスト組", "佐藤はなこ"])])
        self.assertEqual(rows["佐藤はなこ"].get("aliasOf"), "テスト組")

    def test_rule_d_blocks_two_man_context(self):
        rows, _ = _build(self.profiles, [_ev("佐藤はなこ生誕祭 2MAN", ["テスト組", "佐藤はなこ"])])
        self.assertIsNone(rows["佐藤はなこ"].get("aliasOf"))

    # ---- 규칙 E — 제목에 그룹명 + 라인업이 그 그룹 멤버 전원 ----
    def test_rule_e_title_group_all_members(self):
        rows, _ = _build(self.profiles, [_ev("テスト組 お散歩会", ["佐藤はなこ", "鈴木みどり", "高橋さくら"])])
        for n in ("佐藤はなこ", "鈴木みどり", "高橋さくら"):
            self.assertEqual(rows[n].get("aliasOf"), "テスト組", n)

    def test_rule_e_requires_all_lineup_members(self):
        rows, _ = _build(self.profiles, [_ev("テスト組 お散歩会", ["佐藤はなこ", "鈴木みどり", "ゲスト太郎"])])
        self.assertIsNone(rows["佐藤はなこ"].get("aliasOf"))

    # ---- 안전장치 ------------------------------------------------------------
    def test_latin_only_guard(self):
        profiles = _profiles(_profile("ラテン組", ["Yui", "sana"]))
        rows, _ = _build(profiles, [_ev("ラテン組 定期公演", ["ラテン組", "Yui", "sana"])])
        self.assertIsNone(rows["Yui"].get("aliasOf"))
        self.assertIsNone(rows["sana"].get("aliasOf"))

    def test_short_and_common_noun_guard(self):
        profiles = _profiles(_profile("短名組", ["めい", "ことり", "うな"]))
        rows, _ = _build(profiles, [_ev("短名組 定期公演", ["短名組", "めい", "ことり", "うな"])])
        for n in ("めい", "ことり", "うな"):
            self.assertIsNone(rows[n].get("aliasOf"), n)

    def test_solo_risk_and_r4_held_guard(self):
        profiles = _profiles(_profile("ソロ組", ["芹澤優", "ちとせよしの"]))
        rows, _ = _build(profiles, [_ev("ソロ組 定期公演", ["ソロ組", "芹澤優", "ちとせよしの"])])
        self.assertIsNone(rows["芹澤優"].get("aliasOf"))
        self.assertIsNone(rows["ちとせよしの"].get("aliasOf"))

    def test_blocked_reason_helper(self):
        self.assertEqual(idol._auto_alias_blocked("YUI(RAD SUPERIORS)", "YUI"), "latin_only")
        self.assertEqual(idol._auto_alias_blocked("あや(短名組)", "あや"), "short_name")
        self.assertEqual(idol._auto_alias_blocked("ことり(短名組)", "ことり"), "r4_held")
        self.assertEqual(idol._auto_alias_blocked("芹澤優(ソロ組)", "芹澤優"), "solo_risk")
        self.assertEqual(idol._auto_alias_blocked("あけぼし☆りさいくる (LiSA)", "あけぼし☆りさいくる"), "deny")
        self.assertEqual(idol._auto_alias_blocked("佐藤はなこ(新名)", "佐藤はなこ"), "")

    def test_manual_alias_wins_and_own_profile_untouched(self):
        profiles = _profiles(
            _profile("テスト組", ["佐藤はなこ", "鈴木みどり"], aliases=["佐藤はなこ(旧名)"]),
        )
        events = [_ev("イベント", ["テスト組", "佐藤はなこ(旧名)", "鈴木みどり(別表記)"])]
        info = {}
        for ev in events:
            for nm in ev["lineup"]:
                info.setdefault(NORM(nm), {"name": nm, "target_types": {"idol"}, "sources": {"portal"},
                                           "curated_cats": set(), "events": 1})
        alias_map = {NORM("佐藤はなこ(旧名)"): NORM("テスト組")}
        auto, _logs = idol._compute_auto_aliases(info, profiles, events, alias_map)
        # 수동 별칭으로 이미 처리된 행은 자동 맵에 넣지 않는다
        self.assertNotIn(NORM("佐藤はなこ(旧名)"), auto)
        # 수동 별칭이 없는 새 표기만 자동 승격
        self.assertIn(NORM("鈴木みどり(別表記)"), auto)
        rows, _ = _build(profiles, events)
        self.assertEqual(rows["佐藤はなこ(旧名)"].get("aliasOf"), "テスト組")
        self.assertEqual(rows["鈴木みどり(別表記)"].get("aliasOf"), "テスト組")

    def test_artist_row_not_auto_aliased(self):
        # TEAM_TARGET_OVERRIDES 가 artist 인 행은 자동 별칭 대상에서 뺀다
        profiles = _profiles(_profile("テスト組", ["佐藤はなこ"]))
        events = [_ev("イベント", ["テスト組", "佐藤はなこ(旧名)"], targetType="artist")]
        rows, _ = _build(profiles, events)
        self.assertIsNone(rows["佐藤はなこ(旧名)"].get("aliasOf"))


class Round5DataRegressionTests(unittest.TestCase):
    """라운드5 병합 결과(실데이터) 회귀 — hold 191 미병합, high 70 별칭 유지, 비아이돌 22팀 분리."""

    @classmethod
    def setUpClass(cls):
        cls.teams = {}
        for t in json.loads((ROOT / "data" / "idol_teams.json").read_text(encoding="utf-8"))["teams"]:
            cls.teams.setdefault(NORM(t["name"]), t)
        cls.profiles = {NORM(p["name"]): p for p in
                        json.loads((ROOT / "data" / "idol_team_profiles.json").read_text(encoding="utf-8"))["teams"]}

    def test_high_alias_examples(self):
        pairs = [("さほ(W.)", "W.ダブルヴィー"), ("白石ふたば(tune time capsule)", "tune time capsule"),
                 ("一ノ瀬莉里歌", "Bybe物語"), ("七倉さち", "HALO PALLETE"),
                 ("宮尾はる(春野ことは,瀬名ことは)", "NEVER END ROLL"), ("成瀬愛理(藤枝愛理)", "COLOR of COLOR"),
                 ("伊吹うに(青猫くれは)", "UtaGe!"), ("狸々みょん(宮坂美波)", "キングサリ"),
                 ("吉野心春", "≠ME"), ("ちとせよしの", "あまいものつめあわせ"),
                 ("一ノ瀬あんず", "HALO PALLETE"), ("城谷美温(叶井みるか)", "さよならステイチューン"),
                 ("運命かえで", "大スッキ♡新党！")]
        for alias, canon in pairs:
            self.assertIn(alias, self.profiles[NORM(canon)].get("aliases") or [], canon)
            row = self.teams.get(NORM(alias))
            if row is None:
                # 12/30 자정 롤오버로 그 별칭이 라인업에 나왔던 공연이 지나가면 별칭 행이 팀 DB에서 빠진다
                # (예: 城谷美温(叶井みるか) @ さよならステイチューン). 별칭 정의는 프로필 aliases 에 유지.
                continue
            self.assertEqual(row.get("aliasOf"), canon, alias)

    def test_hold_191_names_stay_unmerged(self):
        # 2026-12-29 라운드6: round5 hold 191건 중 5건만 공식 근거(공식 멤버 목록·공식 표기)로 승격됐고 나머지는 그대로다.
        #  · YUI·COCO(RAD SUPERIORS) · sana(Sakur Bloom Superiors): harmonize-company 공식 멤버 목록
        #  · LってなんのLですか？→Lって何のLですか？ · Maid in Maiden→Made in Maiden: 공식 표기 확인
        #  (Lua-flory 는 라운드6에서 정본 행이 되어 aliasOf 없음 — Lua-fllory 가 별칭 행.)
        # 2026-12-29 라운드8: round8 스캔에서 high 8(그룹+멤버 동시 라인업)+표기 변형 6 중 hold 목록에 있던 12건을
        #  수동 별칭(TEAM_ALIASES·프로필 aliases)으로 승격 — 자동 규칙(AUTO_ALIAS_SOLO_RISK·R4_HELD)은 그대로 둔다.
        hold_path = None
        for cand in (ROOT.parent / "oshiste-round5-scan" / "event_member_aliases_round5.json",
                     Path("/workspace/oshiste-round5-scan/event_member_aliases_round5.json")):
            if cand.is_file():
                hold_path = cand
                break
        if hold_path is None:
            self.skipTest("round5 scan JSON not in workspace (CI)")
        hold = json.loads(hold_path.read_text(encoding="utf-8"))["hold"]
        merged = sorted(h["name"] for h in hold
                        if (self.teams.get(NORM(h["name"])) or {}).get("aliasOf"))
        expected = sorted([
            "COCO(RAD SUPERIORS)", "LってなんのLですか？", "Maid in Maiden",
            "YUI(RAD SUPERIORS)", "sana(Sakur Bloom Superiors)",
            # 라운드8 승격 10건 (high 8 + 표기 변형 6 중 round5 hold 목록에 있던 10건.
            #  IVY(アイドル)·大阪24区ガールズ～2027お正月特別編成～ 는 round5 hold 목록에 없던 표기 변형.)
            "百田夏菜子", "玉井詩織", "佐々木彩夏", "高城れに", "芹澤優", "梅山恋和", "石田晴香", "藤江れいな",
            "暁みゆ（From.リベルナント）", "オープニングアクト：BLUE DAYS CLUB",
            "葉月(色彩RECORDS大阪/82回目の終身刑)", "[Guest] ちっぽけほのか",
            # 라운드9 승격 7건 — 라운드4 보류 41건(AUTO_ALIAS_R4_HELD) 중 랭킹 members[].team 근거로 수동 승격.
            # (같은 high 10건 중 나머지 3건 成瀬るな·星奈れい·橘こよい는 이 hold 목록에 없었고, 유일한 출연 공연이
            #  촬영회 드롭으로 빠지며 팀 행이 사라져 aliasOf 행이 없다. 이 목록은 hold 중 aliasOf 행이 있는 이름만 본다.)
            "こんちゃん", "たくみん", "ふゆみ", "み～こ", "めあり", "半澤みよこ", "南歩唯",
            # 2026-12-30 라운드13 승격 4건 — round5 hold 목록에 있던 이름 4건을 스캔 대조(표기 변형 uijn→uijin ·
            #  멤버명(그룹명) 天ヶ瀬なつ·水浦愛心·本田ほのか(深月フユ)→Mi'Line Hearts)로 수동 별칭(TEAM_ALIASES) 승격.
            "uijn", "天ヶ瀬なつ", "水浦愛心", "本田ほのか(深月フユ)",
            # 2026-12-30 라운드17 — おやまLove it♡ 프로필 신설로 라운드13 예약 별칭 중 hold 목록에 있던 Nana(おやまLove it♡)가 연결됐다.
            "Nana(おやまLove it♡)",
            # 2026-12-30 라운드18 — Aurora 멤버 6명(라인업 동시 표기 · idolwatch group/1705 · 개인 X oembed 200) 별칭 승격.
            "天海りん", "小夏ゆめ", "小宵ほたる", "想音みや(想﨑みや)", "愛月ぱう", "柑凪ゆうり",
            # 2026-12-30 라운드19 — 蓼丸いちれん(→幽世脅嚇 · ZKS WORLD TOUR 2027 동시 표기) · 宇佐木にの(→夢みるアドレセンス) ·
            #  陽向なつみ(→ダイバーサバイバー) 별칭 승격.
            "蓼丸いちれん", "宇佐木にの", "陽向なつみ",
            # 2026-12-31 라운드23 — まりなす 멤버 2명(VEXZ 공식 vexz.co.jp 「燈舞りんと…鈴鳴すばるの二人組」 · X @tomarindesu) 별칭 승격.
            "燈舞りん", "鈴鳴すばる",
            # 2027-01-02 새벽 빈 팀 배치 — えつや → らぶしっく(공식 프로필 profile/etsuya · X @etsuya_lvsk) 별칭 승격.
            "えつや",
        ])
        # 2026-12-30 자정 롤오버 — 승격 별칭 중 라인업 공연이 지나간 이름(葉月(色彩RECORDS大阪/82回目の終身刑)·半澤みよこ·南歩唯)은
        # 별칭 행이 팀 DB에서 빠진다. 별칭 정의(정본 프로필 aliases)는 그대로 남아 다시 라인업에 나오면 자동 연결된다.
        rolled = [n for n in expected if n not in merged]
        for n in rolled:
            self.assertIsNone((self.teams.get(NORM(n)) or {}).get("aliasOf"), n)
            self.assertTrue(any(n in (p.get("aliases") or []) for p in self.profiles.values()), n)
        self.assertEqual(merged, sorted(n for n in expected if n not in rolled))

    def test_round5_medium_held_promoted_in_round6(self):
        # 라운드5 medium 보류 9건은 라운드6에서 공식 멤버 목록·표기 근거(high)로 전원 승격됐다.
        promoted = {
            "ANJU(RAD SUPERIORS)": "RAD SUPERIORS", "YURI(RAD SUPERIORS)": "RAD SUPERIORS",
            "SARA(RAD SUPERIORS)": "RAD SUPERIORS", "あかり(スプラウト学園)": "スプラウト学園",
            "いちの(スプラウト学園)": "スプラウト学園", "かな(スプラウト学園)": "スプラウト学園",
            "すいね(スプラウト学園)": "スプラウト学園", "にべ子（the Nulls）": "the Nulls",
            "久保田もも(ハイシーユース)": "ハイシーユース",
        }
        for n, canon in promoted.items():
            row = self.teams.get(NORM(n))
            self.assertIsNotNone(row, n)
            self.assertEqual(row.get("aliasOf"), canon, n)
            self.assertIn(n, self.profiles[NORM(canon)].get("aliases") or [], n)
        # 라운드6 alias medium 1건(A-beck→AIBECK)은 근거 미확인이라 여전히 빈 행이다.
        abeck = self.teams.get(NORM("A-beck"))
        if abeck is not None:
            self.assertIsNone(abeck.get("aliasOf"))

    def test_non_idol_22_artist(self):
        names = ("ug", "あやぽんず＊", "End Paloma", "夕月", "人人オピトピア", "イロムク", "ハタガヤシロメ", "センチネル")
        for n in names:
            k = NORM(n)
            self.assertEqual(idol.TEAM_TARGET_OVERRIDES.get(k), "artist", n)
            self.assertEqual(idol.TEAM_CATEGORY_OVERRIDES.get(k), "artist", n)
            row = self.teams.get(k)
            if row is not None:
                self.assertEqual(row.get("target_type"), "artist", n)
                self.assertEqual(row.get("category"), "artist", n)

    def test_hiatus_bio_and_member_fix(self):
        for n, members in (("藍色アステリズム", ["細谷要凪", "水無月ゆゆ"]),
                           ("恋情アークライト", ["橋本澪莉", "小日向ゆめ"])):
            p = self.profiles[NORM(n)]
            self.assertEqual(p.get("members"), members, n)
            self.assertEqual(p.get("memberCount"), len(members), n)
            self.assertIn("活動休止", p.get("bioJa", ""), n)
            self.assertIn("휴지", p.get("bio", ""), n)
            row = self.teams.get(NORM(n))
            self.assertIn("活動休止", row.get("bioJa", ""), n)
            self.assertIn("휴지", row.get("bio", ""), n)
        self.assertNotIn("三森みな", self.profiles[NORM("藍色アステリズム")].get("members") or [])
        self.assertNotIn("藍川さゆ", self.profiles[NORM("恋情アークライト")].get("members") or [])
        self.assertNotIn("兎乃みみ", self.profiles[NORM("恋情アークライト")].get("members") or [])

    def test_precode_keeps_project_x(self):
        p = self.profiles[NORM("PRECODE")]
        self.assertEqual((p.get("links") or {}).get("x"), "https://x.com/diannapro")


if __name__ == "__main__":
    unittest.main()
