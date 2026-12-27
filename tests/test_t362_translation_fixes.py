# -*- coding: utf-8 -*-
"""🛠️ T-362 오시스테 한/일 번역 품질 QA(1~76번) 수정 — 회귀 테스트.

- 공연명·회장명·요금 안내문 오버라이드(자동 sync 가 다시 넣어도 ja_to_ko 가 매번 적용)
- 날짜·요일·丁目·日目 패턴
- 티켓 판매 라벨 labelKo 의 좌석 등급·회차·에리어·지역 보존(#15, #36~#38)
- 당일권 안내문 ADV/DOOR → 예매·당일권 있음(#16) 과 캐시 갱신(refresh_event_ko_fields)
- 팀명·멤버명 공식 읽기 / 독음 미확정 이름은 원문 유지
"""
import sys
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import idol_ja_ko as jk  # noqa: E402
import idol_extra_sources as ex  # noqa: E402
import sync_idol_stay as idol  # noqa: E402


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


class TitleOverrideTests(unittest.TestCase):
    """1~28번(메인) + 29~76번(추가) 대표 오역 수정."""

    CASES = [
        # 1~28
        ("プラ祭超年末SP!!~DAY2~", "플라축제 초연말 SP!!~DAY2~"),
        ("プラ祭超年末SP!!~最終日~", "플라축제 초연말 SP!!~마지막 날~"),
        ("LuvHz 年末緊急単独SP公演 新メンバーお披露目", "LuvHz 연말 긴급 단독 SP 공연 신멤버 공개"),
        ("もあしすと歌い納め大忘年会！ 〜2026年もありがとSP♡〜",
         "모아시스토 노래 마무리 대망년회! ~2026년도 고마워 SP♡~"),
        ("大阪・心斎橋 ※会場詳細は参加者のみにお知らせいたします。",
         "오사카·신사이바시 ※회장 상세는 참가자에게만 안내합니다."),
        ("DIAVEL 皇妃あいる生誕祭-1部主催編-「狂愛中毒」",
         "DIAVEL 황비 아이루 생탄제 -1부 주최편- 「광애중독」"),
        ("your fave 1.5年記念ライブ「この先も、君と。」〜あなたの最高の推しに。まだ見ぬ景色を目指して〜",
         "your fave 1.5주년 기념 라이브 「앞으로도, 너와.」~당신의 최고의 오시로. 아직 못 본 풍경을 향해~"),
        ("FRANK FES 2026-2027 年末年始だヨ！フランク一家でパンパンだ！",
         "FRANK FES 2026-2027 연말연시다! 프랭크 일가로 꽉 찼다!"),
        ("Scramble Song！vol100〜100回記念スペシャル〜", "Scramble Song! vol.100 ~100회 기념 스페셜~"),
        ("新星堂presents iPop fes. in Nagoya＠アスナル金山〜Vol.3〜",
         "신세이도 presents iPop fes. in Nagoya @아스날 카나야마~Vol.3~"),
        ("アスナル金山 明日なる！広場", "아스날 카나야마 아스날! 광장"),
        ("ワッツ◎さーくる 年内ラスト公演！〜新メンバーお披露目スペシャル〜",
         "왓츠◎서클 연내 라스트 공연!~신멤버 공개 스페셜~"),
        ("『SNiPERデビューLIVE~狙い撃ち~』", "『SNiPER 데뷔 LIVE ~저격~』"),
        ("ZIYOLA再始動主催 「E.D.E.N」", "ZIYOLA 재시동 주최 「E.D.E.N」"),
        ("【大阪公演】ケセラブルー デビューライブ「夜明け前の青 〜はじまりは、静かな決意から。〜」",
         "【오사카 공연】케세라블루 데뷔 라이브「새벽 전의 파랑 ~시작은, 조용한 결의로부터.~」"),
        ("疾風〜特別編‼️尼崎ベイベーNight vol.76ありがとう2026 尼崎忘年会ver",
         "하야테~특별편!! 아마가사키 베이비 Night vol.76 고마워 2026 아마가사키 망년회 ver."),
        ("現衣装ラスト！撮可ライブこれ最後やからね！こーへんのやったらもうお母さんしらんからね！"
         "ほなもう明日楽しみにしとき、お母さん先楽しんでくるからね！",
         "현 의상 라스트! 촬영 가능 라이브 이게 마지막이니까! 안 올 거면 이제 엄마 몰라! "
         "그럼 내일 기대해 둬, 엄마가 먼저 즐기고 올게!"),
        ("推し事.Live年末祭2026", "오시고토.Live 연말축제 2026"),
        ("GRAFFY HALL (グラフィーホール) 大阪 住之江", "GRAFFY HALL (그래피 홀) 오사카 스미노에"),
        ("ちょこっと沼ってみませんか？♡", "살짝 빠져보지 않을래요?♡"),
        ("予約で入場無料", "예약 시 입장 무료"),
        # 29~35, 40~43
        ("恋に落ちる確率は限りなく低いが0じゃない", "사랑에 빠질 확률은 한없이 낮지만 0은 아니야"),
        ("僕と契約してライヴ信者になってよ。", "나와 계약하고 라이브 신자가 되어줘"),
        ("僕と契約して狂依存してよ…", "나와 계약하고 미치게 의존해줘"),
        ("戦国アニマル極楽浄土", "센고쿠 애니멀 극락정토"),
        ("リリシック学園研修生", "리리식 학원 연수생"),
        ("二丁目の魁カミングアウト", "니초메노사키가케 커밍아웃"),
        ("バチカン市国に愛されたい", "바티칸 시국에 사랑받고 싶어"),
        ("七人のカリスマ声優", "일곱 명의 카리스마 성우"),
        ("世ノ果テデ人形ハ唯哂フ。", "세상의 끝에서 인형은 그저 웃는다"),
        ("ウルトラめっちゃ凄く良いグループ", "울트라 엄청나게 좋은 그룹"),
        ("すべての瞬間は君だった。", "모든 순간은 너였다"),
        ("ぜんぶ君のせいだ。", "전부 네 탓이야"),
        ("君に、胸キュン。", "너에게, 심쿵"),
        ("ヒロインズ研究生大阪", "히로인즈 연구생 오사카"),
        ("おねがい!!フルハウス研究生", "오네가이!! 풀하우스 연구생"),
        ("絶対少女", "절대소녀"),
        ("姫事絶対値", "히메고토 절대치"),
        ("『東京絶対帝都』 Vol.114", "『도쿄절대제도』 Vol.114"),
        ("Cotton Candy (京都女子大学)", "Cotton Candy (교토 여자대학)"),
        ("NEW♡ME (大阪経済大学)", "NEW♡ME (오사카 경제대학)"),
        ("ars puella (大阪芸術大学)", "ars puella (오사카 예술대학)"),
        ("関西学院大学", "간세이 가쿠인 대학"),
        # 44~49, 76
        ("ヨドバシカメラマルチメディア梅田2F LINKS広場", "요도바시 카메라 멀티미디어 우메다2F LINKS 광장"),
        ("吹田市立内本町コミュニティセンター コミュニティプラザ", "스이타시립 우치혼마치 커뮤니티센터 커뮤니티플라자"),
        ("BPセントラルスペース南船場（大阪府大阪市中央区南船場4丁目8−6 2F）",
         "BP 센트럴스페이스 미나미센바 （오사카시 주오구 미나미센바 4초메 8−6 2F）"),
        ("大阪市中央公会堂", "오사카시 중앙공회당"),
        ("肥後橋アワーズルーム", "히고바시 아워즈룸"),
        ("東京都千代田区北の丸公園2-3", "도쿄도 지요다구 기타노마루 공원 2-3"),
        ("横浜市港北区新横浜3-10", "요코하마시 고호쿠구 신요코하마3-10"),
        ("詳細画像をご確認下さい。", "상세 이미지를 확인해 주세요."),
        ("!_大阪府内各所 (サーキットイベント等)", "!_오사카부 내 각지 (서킷 이벤트 등)"),
        ("山下学園仮校舎", "야마시타학원 임시교사"),
        # 50~51
        ("プレゼント付優先エリアチケット ￥4,000円 / 一般エリアチケット ￥500円 (1D別)",
         "선물 포함 우선 에리어 티켓 ￥4,000엔 / 일반 에리어 티켓 ￥500엔 (1D 별도)"),
        # 52~71
        ("イエスハッピー！デビュー15周年記念ワンマンライブ！〜15周年イヤーも輝かなきゃもったいなくない？〜",
         "예스해피! 데뷔 15주년 기념 원맨 라이브! ~15주년 해도 빛나지 않으면 아깝지 않아?~"),
        ("大阪のたこ焼きは冷めても美味しい", "오사카 타코야키는 식어도 맛있어"),
        ("ボクセカ平日単独公演 -苺羅りい誕生日当日プロデュース公演-",
         "보쿠세카 평일 단독 공연 -이치고라 리이 생일 당일 프로듀스 공연-"),
        ("RAY ONE-MAN SHOW「極北を目指すオルタナティヴアイドル」",
         "RAY ONE-MAN SHOW「극북을 향하는 얼터너티브 아이돌」"),
        ("プリキュアシンガーミニライブ 『名探偵プリキュア！』の主題歌を歌う石井あみさんが、"
         "イオンモール神戸北にやってくる！ 14:00",
         "프리큐어 싱어 미니 라이브 『명탐정 프리큐어!』 주제가를 부르는 이시이 아미가 "
         "이온몰 고베키타에 온다! 14:00"),
        ("山川さくら横浜お散歩会※元町中華街/赤レンガ/横浜駅エリア",
         "야마카와 사쿠라 요코하마 산책회 ※모토마치추카가이/아카렌가/요코하마역 에리어"),
        ("絶望の朝、僕は自由を手に入れてしまった。", "절망의 아침, 나는 자유를 손에 넣고 말았다."),
        ("ポッター平井×竹内義和「アイドル無双〜アイディライトと冬の夜を過ごそう！スペシャル〜」",
         "포터 히라이×다케우치 요시카즈 「아이돌무쌍 ~아이디라이트와 겨울밤을 보내자! 스페셜~」"),
        ("藤咲あみか生誕祭前対バンLIVE", "후지사키 아미카 생탄제 전 타이반 LIVE"),
        ("feelNEO私の妹を紹介します！", "feelNEO 내 여동생을 소개합니다!"),
        ("大阪アイドルパレード新春スペシャル", "오사카 아이돌 퍼레이드 신춘 스페셜"),
        ("クリスマスプレゼント交換会", "크리스마스 선물 교환회"),
        ("あさつゆ大感謝祭〜ふざけるくらいがちょうど良い〜", "아사츠유 대감사제 ~장난칠 정도가 딱 좋아~"),
        ("RRoomレンタルスタジオ大阪梅田", "RRoom 렌탈스튜디오 오사카 우메다"),
        ("くさのね劇場梅田本店", "쿠사노네 극장 우메다 본점"),
        ("花魁道中単独巡業「狐の嫁入り」大阪公演", "오이란도추 단독 순업 「여우의 시집가기」 오사카 공연"),
        ("あおぞらをキミに定期公演（2027/1/20）", "아오조라오키미니(너에게 푸른 하늘을) 정기 공연（2027/1/20）"),
        ("大阪紅牛會ワンマンライブ DEEP RED EVOLUTION VII -OSAKA-",
         "오사카 홍우회 원맨 라이브 DEEP RED EVOLUTION VII -OSAKA-"),
        ("異次元ポケットドール定期公演vol.32", "이차원 포켓돌 정기 공연vol.32"),
        ("パイナップルクラブ定期公演2027vol.1", "파인애플클럽 정기 공연2027vol.1"),
        ("アトリエIF～新春もこもこ迎春会～", "아틀리에IF ~신춘 모코모코 영춘회~"),
        ("colorin'c 1st Anniversary ONEMAN LIVE in OSAKA 「私たちだけのキャンバス」",
         "colorin'c 1st Anniversary ONEMAN LIVE in OSAKA 「우리들만의 캔버스」"),
        ("押忍フェス 5周年記念地方都市ツアー 前半戦ファイナル〜今年も1年ありがとうございました〜",
         "오스페스 5주년 기념 지방도시 투어 전반전 파이널 ~올해도 1년 감사했습니다~"),
        # T-362 3차: 고반도 공통 토큰·회장명
        ("単独公演", "단독 공연"),
        ("初単独公演", "첫 단독 공연"),
        ("平日単独公演", "평일 단독 공연"),
        ("無銭ライブ", "무료 라이브"),
        ("定期公演", "정기 공연"),
        ("Kアリーナ横浜", "K아레나 요코하마"),
        ("横浜アリーナ", "요코하마 아레나"),
        ("大阪城ホール", "오사카조 홀"),
        ("フェスティバルホール", "페스티벌 홀"),
        ("グランキューブ大阪", "그랑큐브 오사카"),
        ("KSPOドーム（オリンピック体操競技場）", "KSPO 돔(올림픽 체조경기장)"),
        ("さいたまスーパーアリーナ", "사이타마 슈퍼 아레나"),
        ("仮面女子シアター", "가면여자 시어터"),
        ("みずほPayPayドーム福岡", "미즈호 PayPay 돔 후쿠오카"),
        ("梅田バナナホール(BananaHall)", "우메다 바나나홀(BananaHall)"),
    ]

    def test_overrides(self):
        for ja, want in self.CASES:
            got = jk.ja_to_ko(ja)
            self.assertEqual(got, want, ja)
            self.assertFalse(jk.has_ja(got), (ja, got))

    def test_luvhz_price_line(self):
        ja = "入場料一般エリア 無料 / 優先エリア 2000円\u200e / 当日+1000円 / (各1D700円別途\u200e必要) / 全編動画静止画撮影 1000円"
        got = jk.ja_to_ko(ja)
        for needle in ("입장료 일반 에리어 무료", "우선 에리어 2,000엔", "당일 +1,000엔",
                       "각 1D 700엔 별도", "전편 동영상·정지화 촬영 1,000엔"):
            self.assertIn(needle, got)

    def test_middle_school_free_notice(self):
        got = jk.ja_to_ko("【中学生以下の方は入場無料】 中学生以下のお客様は入場無料です。")
        self.assertIn("【중학생 이하 입장 무료】", got)
        self.assertIn("중학생 이하 손님은 입장 무료입니다.", got)
        self.assertIn("예약 시 입장 무료", jk.ja_to_ko("予約で入場無料"))


class DatePatternTests(unittest.TestCase):
    def test_month_day_weekday(self):
        self.assertEqual(jk.ja_to_ko("12月31日(木)"), "12월 31일(목)")
        self.assertEqual(jk.ja_to_ko("1月4日(月)"), "1월 4일(월)")
        self.assertEqual(jk.ja_to_ko("1月10日(日)"), "1월 10일(일)")
        self.assertEqual(jk.ja_to_ko("2027年2月19日（金）"), "2027년 2월 19일(금)")

    def test_nichime_and_chome(self):
        self.assertEqual(jk.ja_to_ko("大阪 1日目"), "오사카 1일차")
        self.assertIn("4초메", jk.ja_to_ko("南船場4丁目8−6"))


class TeamNameReadingTests(unittest.TestCase):
    def test_team_names_from_qa_20(self):
        for ja, ko in (("W.ダブルヴィー", "W.더블비"),
                       ("すーぱーぷーばぁー!!", "슈퍼푸바!!"),
                       ("宇宙∞プラネクシア", "우주∞플라넥시아")):
            self.assertEqual(jk.ja_to_ko(ja), ko)

    def test_confirmed_member_readings(self):
        cases = {
            "暁月ヒナタ": "아카츠키 히나타",
            "天羽生茜": "아모우 아카네",
            "藤堂未渚": "토도 미나",
            "夏野乃ノ楓": "카노 노노카",
            "上條奈夏": "가미조 나나",
            "妃奈乃愛莉": "히나노 아이리",
            "恋恋乃春りお": "코코노하 리오",
            "恋羽すい": "코하네 스이",
            "紫雅楽ひとり": "시가라쿠 히토리",
            "皇らんか": "스메루 란카",
            "輝夜なぎさ": "카구야 나기사",
            "輝夜める": "카구야 메루",
            "空澄しえる": "아스미 시에루",
            "森湖己波": "모리코코하",
            "廣川奈々聖": "히로카와 나나세",
        }
        for ja, ko in cases.items():
            self.assertEqual(jk.ja_to_ko(ja), ko, ja)
        self.assertEqual(jk.ja_to_ko("天羽生茜(すーぱーぷーばぁー!!)"), "아모우 아카네(슈퍼푸바!!)")

    def test_unconfirmed_names_keep_original(self):
        # 독음 미확정 이름은 기계 음독 대신 원문 그대로 — KEEP_ORIGINAL_NAMES 메커니즘은 유지된다.
        # (2026-12-27 P0-2: 甘追いちご 는 공식 읽기 확인으로 PHRASE_KO 로 옮겨 목록이 비었다.)
        self.assertEqual(jk.KEEP_ORIGINAL_NAMES, ())
        orig = jk.KEEP_ORIGINAL_NAMES
        try:
            jk.KEEP_ORIGINAL_NAMES = ("未知花子",)
            self.assertEqual(jk.ja_to_ko("未知花子"), "未知花子")
        finally:
            jk.KEEP_ORIGINAL_NAMES = orig

    def test_luvhz_komari_moa_and_sniper_nikaido_mugi(self):
        # 2026-12-27: 小鞠もあ — 본인 X(@LuvHz_moa) 바이오 공식 표기 「こまりもあ」
        self.assertEqual(jk.ja_to_ko("小鞠もあ"), "코마리 모아")
        self.assertEqual(jk.ja_to_ko("小鞠もあ(LuvHz)"), "코마리 모아(LuvHz)")
        # 2026-12-27: 二階堂むぎ — 二階(にかいどう)를 층(층도)으로 읽지 않는다
        self.assertEqual(jk.ja_to_ko("二階堂むぎ"), "니카이도 무기")
        # 2026-12-27 P0-2: SUGAR SPARK 甘追いちご — 공식 X(@SUGAR_SPARK_) 멤버 발표 「甘追(あまおう)いちご」
        self.assertEqual(jk.ja_to_ko("甘追いちご"), "아마오우 이치고")
        self.assertNotIn("小鞠もあ", jk.KEEP_ORIGINAL_NAMES)
        self.assertNotIn("甘追いちご", jk.KEEP_ORIGINAL_NAMES)

    def test_famous_artists_73(self):
        self.assertEqual(jk.ja_to_ko("稲葉浩志"), "이나바 코시")
        self.assertEqual(jk.ja_to_ko("田島貴男(Original Love)"), "다지마 다카오(Original Love)")
        self.assertEqual(jk.ja_to_ko("-TK LEGENDARY WORKS- 小室哲哉"), "-TK LEGENDARY WORKS- 고무로 데쓰야")
        self.assertIn("오부쿠로 나리아키", jk.ja_to_ko("Kazuki Isogai feat. 木村カエラ・小袋成彬・ケンチンメン"))

    def test_sakamichi_duplicates_74(self):
        self.assertEqual(jk.ja_to_ko("노기자카46 (乃木坂46)"), "노기자카46")
        self.assertEqual(jk.ja_to_ko("사쿠라자카46 (櫻坂46)"), "사쿠라자카46")
        self.assertEqual(jk.ja_to_ko("히나타자카46 (日向坂46)"), "히나타자카46")
        self.assertEqual(jk.ja_to_ko("乃木坂46"), "노기자카46")
        self.assertEqual(jk.ja_to_ko("櫻坂46"), "사쿠라자카46")
        self.assertEqual(jk.ja_to_ko("日向坂46"), "히나타자카46")

    def test_taiban_word(self):
        self.assertEqual(jk.ja_to_ko("対バンライブ"), "타이반 라이브")
        self.assertIn("타이반", jk.ja_to_ko("新春対バン"))


class TicketLabelTests(unittest.TestCase):
    """#15, #36~#38 — 좌석 등급·회차·에리어·지역을 날리지 않는다."""

    CASES = [
        ("抽選 SS席", "lottery", "추첨 SS석"),
        ("抽選 S席", "lottery", "추첨 S석"),
        ("抽選 A席", "lottery", "추첨 A석"),
        ("抽選 2次抽選S席", "lottery", "2차 추첨 S석"),
        ("抽選 2次抽選A席", "lottery", "2차 추첨 A석"),
        ("優先エリアチケット", "first", "우선 에리어 티켓"),
        ("一般エリアチケット", "first", "일반 에리어 티켓"),
        ("一般観覧券(後方)", "first", "일반 관람권 (후방)"),
        ("特等観覧券(前方＋特典)【30枚限定】", "first", "특등 관람권 (전방 +특전)【30매 한정】"),
        ("カメラ席", "first", "카메라석"),
        ("愛知 Sチケット", "first", "아이치 S티켓"),
        ("大阪 Sチケット", "first", "오사카 S티켓"),
        ("福岡 Sチケット", "first", "후쿠오카 S티켓"),
        ("SS席（VIP・指定席）", "first", "SS석 (VIP·지정석)"),
        ("A席（一般前方・指定席）", "first", "A석 (일반 전방·지정석)"),
        ("C席（一般後方・自由席）", "first", "C석 (일반 후방·자유석)"),
        ("先着販売受付［大阪・S席］", "first", "선착 판매 접수 [오사카·S석]"),
        ("一次先行（抽選）", "lottery", "1차 선행 (추첨)"),
        ("【大阪1部 / 18歳未満 割引チケット】先着販売受付", "first",
         "【오사카 1부 / 18세 미만 할인 티켓】선착 판매 접수"),
        # T-362 3차: 이전 로직에서 '선착 판매/추첨'으로 뭉개지던 라벨
        ("無銭", "first", "무료"),
        ("抽選 囲み写メ付き優先先行", "lottery", "추첨 단체 사진메일 포함 우선 선행"),
        ("先着 12/28(月)<無銭>１部His ラブホリ", "first", "선착 12/28(월)<무료>1부His 라부호리"),
        ("～元町中華街エリア～", "first", "~모토마치추카가이 에리어~"),
        ("Sチケット先行抽選", "lottery", "S티켓 선행 추첨"),
        ("【一般先着】北海道SPチケット", "first", "【일반 선착】홋카이도 SP티켓"),
        ("抽選 VIP🍽️1次抽選販売受付", "lottery", "VIP🍽️1차 추첨 판매 접수"),
    ]

    def test_seat_grade_and_round_preserved(self):
        for ja, kind, want in self.CASES:
            got = ex.ticket_sales_label_ko(ja, kind)
            self.assertEqual(got, want, ja)
            self.assertFalse(ex._JP_CHAR_RE.search(got), (ja, got))

    def test_existing_simple_labels_unchanged(self):
        for ja, kind, want in (
            ("先行抽選", "lottery", "선행 추첨"),
            ("一般販売", "first", "일반 판매"),
            ("先着販売受付", "first", "선착 판매 접수"),
            ("チケット販売", "general", "티켓 판매"),
            ("前売販売", "first", "사전 판매"),
            ("一般先着", "first", "일반 선착"),
            ("一般前売", "first", "일반 사전"),
            ("追加販売", "first", "추가 판매"),
        ):
            self.assertEqual(ex.ticket_sales_label_ko(ja, kind), want, ja)


class WalkInAdvDoorTests(unittest.TestCase):
    """#16 — ADV/DOOR → 예매·당일권 있음."""

    def test_walkin_note_ko(self):
        st, ja, ko = ex.walkin_from_text("ADV/DOOR ¥3,500/¥4,000(+1D)")
        self.assertEqual((st, ja, ko), ("ok", "ADV/DOOR", "예매·당일권 있음"))

    def test_note_ko_from_ja(self):
        self.assertEqual(idol.walkin_note_ko_from_ja("ADV/DOOR"), "예매·당일권 있음")
        self.assertEqual(idol.walkin_note_ko_from_ja("当日券 +¥1000"), "당일권 +¥1000")
        self.assertEqual(idol.walkin_note_ko_from_ja("当日券 ¥2000"), "당일권 ¥2000")
        self.assertEqual(idol.walkin_note_ko_from_ja("当日券なし"), "당일권 없음")
        self.assertEqual(idol.walkin_note_ko_from_ja(""), "")

    def test_refresh_event_ko_fields_rewrites_stale_cache(self):
        ev = {
            "id": "ev-1",
            "ticketSales": [
                {"labelJa": "抽選 SS席", "labelKo": "추첨", "kind": "lottery"},
                {"labelJa": "一般販売", "labelKo": "일반 판매", "kind": "first"},
            ],
            "walkInNoteJa": "ADV/DOOR", "walkInNoteKo": "당일권 있음",
        }
        changed = idol.refresh_event_ko_fields([ev])
        self.assertEqual(changed, 2)
        self.assertEqual([s["labelKo"] for s in ev["ticketSales"]], ["추첨 SS석", "일반 판매"])
        self.assertEqual(ev["walkInNoteKo"], "예매·당일권 있음")


if __name__ == "__main__":
    unittest.main()
