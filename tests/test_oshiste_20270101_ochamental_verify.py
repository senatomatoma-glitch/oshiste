# -*- coding: utf-8 -*-
"""おちゃメンタル☆パーティー 6건 검증·수정 (2027-01-01) 회귀 테스트.

공식 1차 출처만 사용(금지 출처 idol-report.com · liveidol.blog 0건):
1. おちゃめぼしくん — 공식 사이트 https://ochamentalparty.com/ Member 欄 「BirthDay 3.21 · Birthplace universe ·
   Blood Type 星」 = 사람 멤버가 아닌 마스코트 캐릭터. 2026-12-29 빈 사진 보강 때 IDOL Watch 멤버 아이콘으로
   들어온 assets/teams/ochamental-m6.webp 가 青羽こすず(m7)와 같은 사진(픽셀 차이 평균 1.96)이라 오매칭.
   → members · memberProfiles · membersKo 에서 제외하고 m6 파일 삭제.
2. 甘野もも — 공식 X @ochamental 2026-12-20 「甘野もも卒業公演 無事終了… これからも6人の応援を」 +
   공식 lit.link/ochamentalparty 「大阪の6人組アイドルグループ」 → 2026-12-20 졸업·퇴소 확정, 제거.
3. 椎名みく — 공식 X @ochamental 2026-12-21 「新個人アー写公開 椎名みく / ホワイト担当 @ochapa_miku
   出身:兵庫県 身長:160cm 血液型:O型 Instagram https://www.instagram.com/ochapa_miku/ TikTok
   https://www.tiktok.com/@ochapa_miku」 → 현행 정식 멤버로 추가(공식 X 아바타 300×300 webp = m8).
4. 遠山澪香 — 공식 https://www.cdc-production.com/op.html 「遠山澪香 MIOKA TOUYAMA」 → nameKo
   '토야마미오카오리' → '토야마미오카' (프로필·팀·랭킹 데이터 + idol_ja_ko 파이프라인).
5. 青羽こすず — 공식 X 2026-12-21 新個人アー写公開 Instagram https://www.instagram.com/kosuzu_aoba ·
   TikTok https://www.tiktok.com/@ochapa_kosuzu · 공식 사이트 SHOWROOM
   https://www.showroom-live.com/r/kosuzu-room (room_id=572162 「こすずルーム」) → memberProfiles 에 추가.
6. bioJa 「現在7人で活動中」 → 「現在6人で活動中」.
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import idol_ja_ko  # noqa: E402
import sync_idol_stay as idol  # noqa: E402

TEAM = "おちゃメンタル☆パーティー"
MEMBERS = ["山川さくら", "遠山澪香", "日向めい", "藤宮ゆな", "青羽こすず", "椎名みく"]
MEMBERS_KO = ["야마카와사쿠라", "토야마미오카", "히나타메이", "후지미야유나", "아오바코스즈", "시이나미쿠"]  # 日向めい MEI HINATA(cdc-production) → 히나타메이
BIO_JA = "おちゃメンタル☆パーティーは大阪府を拠点に活動するアイドルグループ。ひとことで言うと「楽しいハイテンション元気」。現在6人で活動中。"


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def team_row(rows):
    hit = [t for t in rows if t.get("name") == TEAM]
    assert len(hit) == 1, hit
    return hit[0]


class Ochame6FixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profiles_doc = load("data/idol_team_profiles.json")
        cls.teams_doc = load("data/idol_teams.json")
        cls.followers_doc = load("data/idol_member_followers.json")
        cls.prof = team_row(cls.profiles_doc["teams"])
        cls.team = team_row(cls.teams_doc["teams"])
        cls.mp = cls.prof["memberProfiles"]
        cls.by_name = {m["name"]: m for m in cls.mp}

    # 1. おちゃめぼしくん 마스코트 제거 + m6 오매칭 사진 삭제
    def test_1_mascot_removed_and_photo_misassign_gone(self):
        for row in (self.prof, self.team):
            self.assertNotIn("おちゃめぼしくん", row.get("members") or [])
            self.assertNotIn("おちゃめぼしくん", [m.get("name") for m in row.get("memberProfiles") or []])
            self.assertNotIn("오차메보시쿤", row.get("membersKo") or [])
        self.assertFalse((ROOT / "assets/teams/ochamental-m6.webp").exists(), "mascot 오매칭 m6 삭제")
        self.assertFalse((ROOT / "assets/teams/ochamental-m1.webp").exists(), "졸업 멤버 m1 삭제")
        # 멤버 사진 6장이 모두 서로 다른 이미지(같은 사람 사진 중복 0 — m6==m7 오매칭 재발 방지)
        hashes = [hashlib.sha256((ROOT / m["photo"]).read_bytes()).hexdigest() for m in self.mp]
        self.assertEqual(len(set(hashes)), len(hashes), "멤버 사진 해시 중복 0")

    # 2. 甘野もも 졸업(2026-12-20) 제거
    def test_2_momo_graduated_removed(self):
        for row in (self.prof, self.team):
            self.assertNotIn("甘野もも", row.get("members") or [])
            self.assertNotIn("甘野もも", [m.get("name") for m in row.get("memberProfiles") or []])
            self.assertNotIn("칸노모모", row.get("membersKo") or [])
            self.assertNotIn("아마노모모", row.get("membersKo") or [])
        ft = team_row(self.followers_doc["teams"])
        self.assertEqual(ft.get("memberCount"), 6)
        # 2027-01-01 椎名みく X 공개 실측(383 · fxtwitter) 반영 → countedMembers 5→6 · partial True→False
        self.assertEqual(ft.get("countedMembers"), 6)
        self.assertFalse(ft.get("partial"))

    # 3. 椎名みく 신멤버 추가 (공식 사진·SNS·nameKo)
    def test_3_shiina_miku_added_official(self):
        for row in (self.prof, self.team):
            self.assertEqual(row["members"], MEMBERS)
            self.assertEqual(row["membersKo"], MEMBERS_KO)
            self.assertEqual([m["name"] for m in row["memberProfiles"]], MEMBERS)
        miku = self.by_name["椎名みく"]
        self.assertEqual(miku["nameKo"], "시이나미쿠")
        self.assertEqual(miku["photo"], "assets/teams/ochamental-m8.webp")
        self.assertEqual(miku["xUrl"], "https://x.com/ochapa_miku")
        self.assertEqual(miku["instagramUrl"], "https://www.instagram.com/ochapa_miku/")
        self.assertEqual(miku["tiktokUrl"], "https://www.tiktok.com/@ochapa_miku")
        self.assertEqual(miku.get("photoSource"), "official_x_avatar")
        data = (ROOT / miku["photo"]).read_bytes()
        self.assertEqual(data[:4], b"RIFF")
        self.assertEqual(data[8:12], b"WEBP")
        # 300×300 확인 — CI 에 Pillow 가 없으므로 WebP(VP8) 헤더에서 직접 읽는다(표준 라이브러리만)
        self.assertEqual(data[12:16], b"VP8 ")
        w = int.from_bytes(data[26:28], "little") & 0x3FFF
        h = int.from_bytes(data[28:30], "little") & 0x3FFF
        self.assertEqual((w, h), (300, 300))
        # 6명 전원 사진 보유
        self.assertEqual(sum(1 for m in self.mp if m.get("photo") and (ROOT / m["photo"]).exists()), 6)

    # 4. 遠山澪香 음역 오타 전수 수정 + 파이프라인
    def test_4_touyama_mioka_reading(self):
        self.assertEqual(self.by_name["遠山澪香"]["nameKo"], "토야마미오카")
        self.assertEqual(self.team["membersKo"][1], "토야마미오카")
        self.assertEqual(self.team["memberProfiles"][1]["nameKo"], "토야마미오카")
        fm = [m for m in self.followers_doc["members"] if m.get("team") == TEAM and m.get("name") == "遠山澪香"]
        self.assertEqual(len(fm), 1)
        self.assertEqual(fm[0]["nameKo"], "토야마미오카")
        # 생성 파이프라인(idol_ja_ko) 도 같은 표기
        self.assertEqual(idol_ja_ko.ja_to_ko("遠山澪香"), "토야마미오카")
        self.assertEqual(idol_ja_ko.ja_to_ko("椎名みく"), "시이나미쿠")
        # 日向めい MEI HINATA(cdc-production.com/op.html) → 히나타메이 (기존 기계 음독 '휴우가메이' 교정)
        self.assertEqual(idol_ja_ko.ja_to_ko("日向めい"), "히나타메이")
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json"):
            self.assertNotIn("휴우가메이", (ROOT / rel).read_text(encoding="utf-8"), rel)
        self.assertEqual(idol_ja_ko.ja_to_ko("甘野もも"), "아마노모모")
        # 잘못된 음역이 데이터 어디에도 남지 않는다
        for rel in ("data/idol_team_profiles.json", "data/idol_teams.json", "data/idol_member_followers.json"):
            self.assertNotIn("토야마미오카오리", (ROOT / rel).read_text(encoding="utf-8"), rel)

    # 5. 青羽こすず SNS — IG · TikTok · SHOWROOM 공식 추가
    def test_5_aoba_kosuzu_sns(self):
        k = self.by_name["青羽こすず"]
        self.assertEqual(k["xUrl"], "https://x.com/ochapa_kosuzu")
        self.assertEqual(k["instagramUrl"], "https://www.instagram.com/kosuzu_aoba")
        self.assertEqual(k["tiktokUrl"], "https://www.tiktok.com/@ochapa_kosuzu")
        self.assertEqual(k["showroomUrl"], "https://www.showroom-live.com/r/kosuzu-room")
        self.assertEqual(self.team["memberProfiles"][4], k)
        # sync_idol_stay 정제기가 showroomUrl 을 보존하고 비-https 는 버린다
        cleaned = idol._clean_member_profiles([
            {"name": "青羽こすず", "showroomUrl": "https://www.showroom-live.com/r/kosuzu-room"},
            {"name": "X", "showroomUrl": "http://insecure.example/x"},
        ])
        self.assertEqual(cleaned[0].get("showroomUrl"), "https://www.showroom-live.com/r/kosuzu-room")
        self.assertNotIn("showroomUrl", cleaned[1])

    # 6. bioJa 인원수 + 줄바꿈 공통 규칙 연결
    def test_6_bio_and_linebreak_wiring(self):
        self.assertEqual(self.prof["bioJa"], BIO_JA)
        self.assertEqual(self.team["bioJa"], BIO_JA)
        self.assertNotIn("現在7人", self.prof["bioJa"])
        self.assertIn("現在6人で活動中", self.prof["bioJa"])
        js = (ROOT / "assets/team-card.js").read_text(encoding="utf-8")
        self.assertEqual(js.count("function jaWbrAllowed("), 1)
        self.assertIn("if (grp.wbrAfter) parent.appendChild(el(\"wbr\"));", js)
        self.assertIn("return g.wbrAfter ? html + \"<wbr>\" : html;", js)
        stay_html = (ROOT / "idol-stay.html").read_text(encoding="utf-8")
        self.assertIn("assets/team-card.js?v=20270102b", stay_html)
        self.assertIn("assets/team-card.css?v=20270101b", stay_html)
        tpl = (ROOT / "config/idol_stay_template.html").read_text(encoding="utf-8")
        self.assertIn("assets/team-card.js?v=20270102b", tpl)

    def test_profiles_and_teams_consistent(self):
        for key in ("name", "bioJa", "members", "membersKo", "memberProfiles", "links"):
            self.assertEqual(self.prof.get(key), self.team.get(key), key)


if __name__ == "__main__":
    unittest.main()
