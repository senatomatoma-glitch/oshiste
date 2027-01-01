#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 이벤트 공식 확인값 보강표 — `scripts/sync_idol_stay.py` · `scripts/oshiste_free_live.py` 공용 단일 출처.

- EVENT_FIELD_PATCHES: 자동 수집 이벤트를 공식 페이지에서 확인한 값으로 덮어쓰는 표(재수집돼도 매번 적용).
- apply_event_patches(events): 표에 있는 id 의 이벤트 필드를 제자리에서 덮어쓰고 바뀐 건수를 돌려준다.

왜 따로 뺐나: 종전에는 이 표가 sync_idol_stay.py 안에만 있어서, 무료 라이브(free-live) 생성이
  · CI(sync_idol_stay) 경로: 보강된(price 포함) 이벤트로 분류 → 148건
  · 로컬 단독(`python3 scripts/oshiste_free_live.py`)·결정성 테스트: 체크인된 원본 JSON(price 빈 값)으로 분류 → 147건
  으로 갈렸다(2026-12-29). oshiste_free_live 도 같은 표를 읽어 어느 경로든 같은 결과를 내게 한다.
"""
from __future__ import annotations

# 공식 확인값 수동 보강 (2026-12-27) — 라이브하우스 자동 수집이 대표 회장 1곳 기준 표기로
# 덮어쓰는 공연을 공식 페이지에서 확인한 값으로 다시 덮어쓴다(재수집돼도 매번 적용).
# · auto-zeela-50854 = OSAKA GIRLS GIRLS circuit!! (2027-02-21) — Zeela 상세 페이지는 회장을
#   '梅田 Zeela' 한 곳으로만 안내하지만 공식 티켓 페이지(TicketDive https://t-dv.com/ogg_0221)와
#   Zeela 상세 본문의 会場 표기는 4개 회장 서킷: BANANA HALL / amhall / BANGBOO / Zeela.
#   출연진 16팀도 TicketDive 공식 페이지의 出演 목록과 idol_teams.json 정본 이름에 맞춘다
#   (Zeela 원문의 '【第一弾】AQUAPLANET'·'FIlle mimi' 표기를 정본 이름으로 정리).
EVENT_FIELD_PATCHES = {
    "auto-zeela-50854": {
        "venue": "BANANA HALL · amhall · BANGBOO · Zeela",
        "venueJa": "BANANA HALL / amhall / BANGBOO / Zeela",
        "tour": "우메다 4개 회장 서킷 · 전방 ¥10,000 / 일반 ¥4,000 (+1D ¥700)",
        "tourJa": "梅田4会場サーキット · 前方 ¥10,000 / 通常 ¥4,000（+1D ¥700）",
        "lineup": [
            "AQUAPLANET", "君に、胸キュン。", "サクヤコノハナ", "シンデレラ宣言！",
            "SPRISE", "W.ダブルヴィー", "NANIWA NOISE", "虹色の飛行少女",
            "ヒロインズ研究生大阪", "Fille mimi", "メイビーME", "metarium",
            "Melty BeaR", "RAViDAVi", "ルルネージュ", "ワッツ◎さーくる",
        ],
        "search": ("osaka girls girls circuit!! banana hall amhall bangboo zeela 우메다 "
                   "4개 회장 서킷 osaka 2027-02-21 지하아이돌 "
                   "aquaplanet 君に、胸キュン。 サクヤコノハナ シンデレラ宣言！ sprise "
                   "w.ダブルヴィー naniwa noise 虹色の飛行少女 ヒロインズ研究生大阪 "
                   "fille mimi メイビーme metarium meltybear ravidavi ルルネージュ ワッツ◎さーくる"),
    },
    # AIR FES OSAKA 2027 -新春SP- (2027-01-03, なんばHatch) — 세나님 지시(2026-12-27, 공식 플라이어 이미지).
    # 공식 플라이어: OPEN 10:50 / START 11:20 · 優先 ¥5,000 / 一般 ¥2,500 · 当日 各+¥500（1D別途+drink）
    # (うぃるめり！ 공식 X @willmerry_idol 2027-01-03 포스트 · TicketDive 상세 stage open 10:50 / start 11:20 과도 일치).
    # 아이돌현장 포털이 OPEN 11:00 / START 11:30(옛 표기)으로 넘겨서 패치로 공식 값 고정 — 내부 자동수집 문구도 정리.
    "portal-idol-1dc6d74210": {
        "time": "OPEN 10:50 / START 11:20",
        "timeJa": "OPEN 10:50 / START 11:20",
        "openTime": "10:50",
        "startTime": "11:20",
        "timeText": "OPEN 10:50 / START 11:20",
        "price": "우선 ¥5,000 / 일반 ¥2,500 (+1D)",
        "price_ja": "優先 ¥5,000 / 一般 ¥2,500（+1D）",
        "tour": "신춘 SP · 우선 ¥5,000 / 일반 ¥2,500 (+1D)",
        "tourJa": "新春SP · 優先 ¥5,000 / 一般 ¥2,500（+1D）",
        "walkIn": "ok",
        "walkInNoteKo": "당일권 +¥500",
        "walkInNoteJa": "当日券 +¥500",
    },
    # 2027-01-07 「アイドル好きで何がわるい」 — 세나님 직접 요청(2026-12-27).
    # 공식 TicketDive https://ticketdive.com/event/u7f7dK1geSPr6c :
    #   会場 アメリカ村 FANJ twice + ナンバーゲート / 優先 ¥2,000（+1D）· 一般 ¥0（+2D）/ OPEN 18:00 / START 18:20.
    # 아이돌현장 포털이 회장을 'FANJ twice' 한 곳으로, 요금을 빈 값으로 넘겨서 공식 확인값으로 고정한다.
    # (내부 자동수집 문구 '全国アイドル日程ポータル自動収集（アイドル現場）' 도 tour 빈 값으로 뺀다.)
    "portal-idol-d9c5512c05": {
        "venue": "アメリカ村 FANJ twice & NUMBER GATE",
        "venueJa": "アメリカ村 FANJ twice & NUMBER GATE",
        "price": "우선 ¥2,000 (+1D) / 일반 ¥0 (+2D)",
        "price_ja": "優先 ¥2,000（+1D） / 一般 ¥0（+2D）",
        "tour": "",
        "tourJa": "",
    },
    # 2026-12-29(화) IDOORLOVES -2026終わらせへんでぇ祭- (心斎橋Music Club JANUS) — 세나님 추가 요청(2026-12-27).
    # 공식 LivePocket https://livepocket.jp/e/261229id : OPEN 14:30 / START 14:50 /
    #   一般前売 ¥390 / 一般当日 ¥2,000（+1D ¥700）/ 当日券 ¥2,000.
    # 아이돌현장 포털은 START 14:50 만 넘기고 요금이 빈 값 → 공식 확인값으로 고정. 옛 '자동수집' tour 문구도 요금 안내로 교체.
    "portal-idol-34f213e799": {
        "time": "OPEN 14:30 / START 14:50",
        "timeJa": "OPEN 14:30 / START 14:50",
        "openTime": "14:30",
        "startTime": "14:50",
        "timeText": "OPEN 14:30 / START 14:50",
        "price": "일반 예매 ¥390 / 일반 당일 ¥2,000 (+1D ¥700)",
        "price_ja": "一般前売 ¥390 / 一般当日 ¥2,000（+1D ¥700）",
        "tour": "일반 예매 ¥390 / 일반 당일 ¥2,000 (+1D ¥700)",
        "tourJa": "一般前売 ¥390 / 一般当日 ¥2,000（+1D ¥700）",
        "walkIn": "ok",
        "walkInNoteKo": "당일권 ¥2,000",
        "walkInNoteJa": "当日券 ¥2,000",
    },
    # T-373 시간 역전/불일치 3건(2026-12-27, 공식 페이지 직접 확인) — 매 sync 재적용.
    # · 12/30 IDOL REINE 2026 year end — TIGET https://tiget.net/events/546090 : OPEN 11:30 / START 11:50 (DB 11:50/11:30 역전)
    "portal-even-34890f3c3b": {
        "time": "OPEN 11:30 / START 11:50",
        "timeJa": "OPEN 11:30 / START 11:50",
        "openTime": "11:30",
        "startTime": "11:50",
        "timeText": "OPEN 11:30 / START 11:50",
    },
    # · 12/31 KATA☆CHU ワンマンライブ〜Cherry on top〜 — TicketDive https://ticketdive.com/event/katachuoneman_cherryontop1231 :
    #   SHIBUYA DIVE · OPEN 10:55 / START 11:15 (DB OPEN 15:10 / START 11:15 역전)
    "portal-idol-3b86674928": {
        "time": "OPEN 10:55 / START 11:15",
        "timeJa": "OPEN 10:55 / START 11:15",
        "openTime": "10:55",
        "startTime": "11:15",
        "timeText": "OPEN 10:55 / START 11:15",
    },
    # · 12/27 ワチャチャライブ 12月東京定期 — 공식 TicketDive https://ticketdive.com/event/vLoGFrA5Czx0iXcVpQ6k :
    #   秋葉原Galaxy · OPEN 12:15 / START 12:45. 중복인 idolgenba 쪽(portal-idol-83d5cea311, 13:00/13:30)은
    #   DUPLICATE_EVENT_DROP_IDS 에서 빼고 TicketDive 쪽(portal-tick-b2c15c51be)을 남긴다.
    "portal-tick-b2c15c51be": {
        "time": "OPEN 12:15 / START 12:45",
        "timeJa": "OPEN 12:15 / START 12:45",
        "openTime": "12:15",
        "startTime": "12:45",
        "timeText": "OPEN 12:15 / START 12:45",
    },
    # 2026-12-28 T-375 (아카네 QA) — 오늘(12/28) 【東京×大阪】過去衣装特典会.
    # 아이돌현장 포털이 제목의 '大阪'을 보고 region=osaka·nook=true 로 오연결 → 도쿄(시부야 하라주쿠) 숙소·빈방 연계가 잘못 붙었다.
    # 공식 TicketDive https://ticketdive.com/event/L8Q8ku6veWDVvoztiMm4 기준:
    #   회장 原宿AF GALLERY (東京都渋谷区神宮前3-21-8 ASOBI FACTORY) · OPEN 10:50 / START 11:00
    #   4부 구성 11:00-12:30 / 13:00-14:30 / 15:00-16:30 / 17:00-18:30 → 종료 18:30
    #   특전권 ¥1,000 / 動画券 ¥1,500 / グループ写真券 ¥2,000 / ペアチェキ券 ¥3,000（각부 티켓 ¥500）
    # 중복 행(ASOBIFACTORY 표기 portal-idol-210306936e)은 DUPLICATE_EVENT_DROP_IDS 에서 뺀다.
    "portal-idol-145ae55f55": {
        "region": "tokyo",
        "regionLabel": "도쿄·요코하마",
        "nook": False,
        "venue": "原宿AF GALLERY",
        "venueJa": "原宿AF GALLERY（東京都渋谷区神宮前3-21-8 ASOBI FACTORY）",
        "venueQuery": "原宿AF GALLERY 渋谷区神宮前3-21-8 ASOBI FACTORY 東京",
        "time": "OPEN 10:50 / START 11:00",
        "timeJa": "OPEN 10:50 / START 11:00",
        "timeText": "OPEN 10:50 / START 11:00 / CLOSE 18:30",
        "openTime": "10:50",
        "startTime": "11:00",
        "endTime": "18:30",
        "price": "특전권 ¥1,000 / 동영상권 ¥1,500 / 그룹사진권 ¥2,000 / 페어체키권 ¥3,000",
        "price_ja": "特典券 ¥1,000 / 動画券 ¥1,500 / グループ写真券 ¥2,000 / ペアチェキ券 ¥3,000",
        "searchQuery": "Shibuya--Tokyo--Japan",
        "ticketLinks": [{"label": "TicketDive", "url": "https://ticketdive.com/event/L8Q8ku6veWDVvoztiMm4"}],
    },
    # 2026-12-31 HEROINES COUNTDOWN 26/27 (Kanadevia Hall · 도쿄) — 세나님 승인 타임테이블 보강(근거: IMG_5468).
    # 18:00 개연 → 18:30~23:00 유닛 라이브(A/B블록) · 23:00 お年玉企画 · 23:30 카운트다운 → 00:00~ HEROINES LEAGUE
    # 순위 발표 라이브(のんふぃく！ → iON! → AdamLilith → TENRIN → MEGAFON → 夜光性アミューズ → iLiFE! 02:50~),
    # 특전회 포함 03:30경까지. 자정 넘김 공연 관례(같은 날짜 + 27:xx 시각 표기)에 맞춰 end=2026-12-31 유지,
    # CLOSE 27:30 (= 2027-01-01 03:30 JST, cal.end 20261231T183000Z)로 고정한다.
    # 출연진은 IMG_5468 타임테이블에서 실제 확인되는 28팀만 반영(기존 포털 21팀 + 누락 7팀 보강).
    "portal-idol-ce2b554019": {
        "time": "OPEN 17:00 / START 18:00",
        "timeJa": "OPEN 17:00 / START 18:00",
        "timeText": "OPEN 17:00 / START 18:00 / CLOSE 27:30",
        "openTime": "17:00",
        "startTime": "18:00",
        "endTime": "27:30",
        "lineup": [
            "iLiFE!", "夜光性アミューズ", "MEGAFON", "TENRIN", "AdamLilith", "iON!", "のんふぃく！",
            "LADYBABY", "chuLa", "ZUTTOMOTTO", "パラディーク", "Pastel Closet", "アキシブproject",
            "パラレルサイダー", "ポンコツコンポ", "ナナコロビヤオキ", "ラストシーン", "ドレスコード",
            "テンシンランマン", "III", "フルコース", "CAL&RES", "ウメコマチ", "ハルカエコー",
            "ガガピエロ", "iMiN!", "なう♡すとれーじ", "あんふぃる！",
        ],
        "search": ("heroines countdown 26/27 kanadevia hall ilife! 夜光性アミューズ megafon tenrin adamlilith ion! "
                   "のんふぃく！ ladybaby chula zuttomotto パラディーク pastel closet アキシブproject "
                   "パラレルサイダー ポンコツコンポ ナナコロビヤオキ ラストシーン ドレスコード "
                   "テンシンランマン iii フルコース cal&res ウメコマチ ハルカエコー ガガピエロ imin! "
                   "なう♡すとれーじ あんふぃる！"),
        "tour": "18:00 개연 · 23:30 카운트다운 · 00:00~ HEROINES LEAGUE 순위 발표 라이브(최종 iLiFE! 02:50~ · 03:30경 종료)",
        "tourJa": "18:00 開演・23:30 カウントダウン・00:00〜 HEROINES LEAGUE ランキング発表ライブ（ラスト iLiFE! 02:50〜・3:30頃終了）",
    },
    # ASTROFES 2027 -OSAKA- (2027-01-31, 心斎橋JANUS / OSAKA MUSE / THE LIVE HOUSE soma / 心斎橋CLAPPER)
    # — 세나님 승인 #113475 (2026-12-29). 공식 TicketDive https://ticketdive.com/event/20270131_astrofes
    #   · 공식 페이지 【出演者】 55팀(meta description) — 포털 자동수집이 lineup[:30] 하드캡으로 앞 30팀에서
    #     잘려 있던 것을 공식 55팀 전체로 고정한다(KAMuRO〜Charlotte 누락 25팀 포함).
    #   · 공식 페이지 前売券 ¥4,500・ドリンク代別（+1Drink ¥700）확인. 当日券 ¥5,500 은 세나님 지시값.
    "portal-tick-79adf683fc": {
        "lineup": ["MAPA", "FOKALITE", "KRD8", "雨模様のソラリス", "WT☆Egret", "lonlium", "MAGMAZ", "NO♡AF", "8°世界が変われば、", "ゆるめるモ！", "ChanceMovement", "新章 大阪☆春夏秋冬", "シンセカイヒーロー", "AIMIA", "開歌-かいか-", "感情線は時をこえて", "イロハサクラ", "YUGUREMI", "tune time capsule", "Rebel Rebel", "EVERYTHING IS WONDER", "メリーミューズ", "キューハチパーセント", "PULSAR_CLIMAX", "天色のメロディー", "il pleut", "ELEVYZ", "Squall Line", "POLARIS", "sus-tain", "KAMuRO", "LΩPARA", "YOUR ADVISORY BOARD", "プラチナリボン", "matatabi", "fille mimi", "Twilight BlooM.", "LØISLOID", "わんだふる×ぱにっく", "ParaMilia", "Arch Angel", "CLANCROWN", "BE≠CAN", "bae<3", "ひろいんあっぷでーと", "狂鳴-ｷｮｳﾒｲ-", "リリシック学園", "リボンのないぷれぜんと", "スキトオルアオ", "AIWO", "すいーとふりる", "セツナフロート", "うぃるめり！", "berliner filling wish", "Charlotte"],
        "price": "前売 ¥4,500 / 当日 ¥5,500 (+1D ¥700)",
        "price_ja": "前売券 ¥4,500 / 当日券 ¥5,500（+1D ¥700）",
        "tour": "신사이바시 4개장 55조+ 대형 페스 · 전매 ¥4,500 / 당일 ¥5,500 (+1D ¥700)",
        "tourJa": "心斎橋4会場 55組+ 大型フェス · 前売 ¥4,500 / 当日 ¥5,500（+1D ¥700）",
        "walkIn": "ok",
        "walkInNoteKo": "당일권 ¥5,500",
        "walkInNoteJa": "当日券 ¥5,500",
        "search": "infinity live presents『astrofes 2027 -osaka-』 心斎橋janus muse soma clapper mapa fokalite krd8 雨模様のソラリス wt☆egret lonlium magmaz no♡af 8°世界が変われば、 ゆるめるモ！ chancemovement 新章 大阪☆春夏秋冬 シンセカイヒーロー aimia 開歌-かいか- 感情線は時をこえて イロハサクラ yuguremi tune time capsule rebel rebel everything is wonder メリーミューズ キューハチパーセント pulsar_climax 天色のメロディー il pleut elevyz squall line polaris sus-tain kamuro lωpara your advisory board プラチナリボン matatabi fille mimi twilight bloom. løisloid わんだふる×ぱにっく paramilia arch angel clancrown be≠can bae<3 ひろいんあっぷでーと 狂鳴-ｷｮｳﾒｲ- リリシック学園 リボンのないぷれぜんと スキトオルアオ aiwo すいーとふりる セツナフロート うぃるめり！ berliner filling wish charlotte",
    },
    # 2026-12-29 라운드11 (#113874 세나님 캡처) — KEMONO FES -ゆく年くる年- (新宿HEIST) 요금 누락 보강.
    # 2026-12-30 라운드12 — 개장 시각 정정: 주최 TIGET 538168 기준 OPEN 14:45 / START 15:10.
    #  (포털 idolgenba 3bfc9f4d 는 開場 15:00 — 주최가 직접 넣은 TIGET 538168 값이 정본.)
    # 진짜 지하아이돌 공연 → 제외 금지. 공식 TIGET https://tiget.net/events/538168
    #   「料金：予約￥2300/当日￥2800(各+1D)」· 2026-12-31 OPEN 14:45 / START 15:10.
    # 포털(idolgenba · portal-idol-cfd078a40c)은 price 가 빈 값이라 카드 料金 줄이 안 떴다 → 공식 확인값으로 고정.
    # KO 표시는 ja_to_ko 로 만든다: 예약 ¥2,300 / 당일 ¥2,800 (+1D) · JA: 予約 ¥2,300 / 当日 ¥2,800 (+1D).
    "portal-idol-cfd078a40c": {
        "time": "OPEN 14:45 / START 15:10",
        "timeJa": "OPEN 14:45 / START 15:10",
        "timeText": "OPEN 14:45 / START 15:10",
        "openTime": "14:45",
        "startTime": "15:10",
        "price": "予約 ¥2,300 / 当日 ¥2,800 (+1D)",
        "price_ja": "予約 ¥2,300 / 当日 ¥2,800 (+1D)",
    },
    # 2026-12-29 라운드11 (#113874 세나님 캡처) — なんちゃらアイドル主催 2026年～2027年 年越しなんちゃらフェス！ (渋谷La.mama)
    # 진짜 지하아이돌 주최 공연 → 제외 금지. 포털(TIGET 550190 · portal-tige-ec9d857d76)이 time='공식 스케줄 확인'·openTime/startTime
    # 없음 → 時間未確認(allday) 로 뜨던 것을 공식 https://www.lamama.net/article/s-20261231-n/ (200) 값으로 고정:
    #   OPEN/START 20:00/20:30 ※CLOSE 29:00 · TICKET ¥3,000(+D). 요금(¥3,000)은 이미 맞아 그대로 둔다.
    "portal-tige-ec9d857d76": {
        "time": "OPEN 20:00 / START 20:30",
        "timeJa": "OPEN 20:00 / START 20:30",
        "timeText": "OPEN 20:00 / START 20:30",
        "openTime": "20:00",
        "startTime": "20:30",
    },
    # 2026-12-30 라이브 QA (#114428 세나님) — 〈15周年〉音楽忘年会OME (アメリカ村 BEYOND · auto-beyond-50052, 2026-12-30).
    # 공식 스케줄 https://www.beyond-osaka.jp/schedule/detail/50052 料金: 18歳以上1000円（ﾜﾝﾄﾞﾘ付き） 18歳未満0円（ﾜﾝﾄﾞﾘ付き）.
    # 자동 수집 원문에 '18歳未満0円'이 함께 있어 최저가를 0으로 읽음(priceJpy 0 → JSON-LD Offer price 0) → 오시스테에 0엔으로 보임.
    # 18세 이상 ¥1,000(1드링크 포함) · 18세 미만만 무료(1드링크 포함) — 1D 등 추가 조건은 공식 문구(ワンドリ付き) 그대로.
    # free-live 분류는 제외(minor) 유지 — '18세 미만 무료'는 조건부 ¥0 목록에 올릴 무료 라이브가 아니다.
    "auto-beyond-50052": {
        "price": "18세 이상 ¥1,000 (1드링크 포함) / 18세 미만 무료 (1드링크 포함)",
        "price_ja": "18歳以上 ¥1,000（1ドリンク付き） / 18歳未満 無料（1ドリンク付き）",
    },
    # ── 2026-12-30 유키 18:30 X 게시물 사전 검수(접수 큐 116행) — 2026-12-31 오사카 중복 3쌍 + 같은 날 추가 2건 + 가격 오류 2건.
    # ② ｢サウドノート年末わっしょい！フェアテやけど！｣ (idolgenba portal-idol-4aa8858f7a 정본 — 중복 idolwatch 행 portal-idol-d8d574ee62 는
    #    DUPLICATE_EVENT_DROP_IDS). 공식 TIGET 550539 https://tiget.net/events/550539 — 会場 Fairy-Tales大阪 · 料金 ¥1,000+1D(当日会場払い) ·
    #    12:45 OPEN / 13:00 START. (TIGET ページの JSON-LD location 은 サウンドノート大阪 로 잘못 적혀 있고, 説明 본문이 Fairy-Tales大阪.)
    #    포털은 会場 FairyTalesOsaka · 時間未確認 · 価格空 이었다. 회장 표기는 사이트의 다른 フェアリーテイルズ大阪 이벤트와 같은 이름으로 맞춘다.
    "portal-idol-4aa8858f7a": {
        "artist": "｢サウドノート年末わっしょい！フェアテやけど！｣",
        "venue": "フェアリーテイルズ大阪",
        "venueJa": "フェアリーテイルズ大阪",
        "time": "OPEN 12:45 / START 13:00",
        "timeJa": "OPEN 12:45 / START 13:00",
        "timeText": "OPEN 12:45 / START 13:00",
        "openTime": "12:45",
        "startTime": "13:00",
        "price": "¥1,000 (+1D, 당일 지불)",
        "price_ja": "¥1,000（+1D・当日支払い）",
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/550539"}],
    },
    # ③ 少女再生~柊ゆう復活祭~ (idolgenba portal-idol-e5085d5b98 정본 — 중복 idol_live 행 portal-idol-be33bde798 는 DUPLICATE_EVENT_DROP_IDS).
    #    공식 TIGET 547725 https://tiget.net/events/547725: 一般 ¥1,300+1D / 復活祭来場特典付優先入場 ¥3,000+1D · OPEN 14:15 / START 14:30
    #    (포털 시간·TIGET 링크와 일치. 포털 가격은 '¥1,300〜' 뿐이라 券種 둘 다 적는다).
    "portal-idol-e5085d5b98": {
        "price": "일반 ¥1,300 / 우선 ¥3,000 (+1D)",
        "price_ja": "一般 ¥1,300 / 優先 ¥3,000（+1D）",
    },
    # ① 心斎橋VARON 11:30 風神・雷神年末SP (auto-varon-57584 정본 — 포털 중복 portal-idol-80d12d0c7d 는 DUPLICATE_EVENT_DROP_IDS).
    #    뺀 중복 행이 갖고 있던 공식 TIGET 546003 링크(前売￥2500 当日￥3000 1D別 · https://tiget.net/events/546003)를 정본에 넘긴다.
    "auto-varon-57584": {
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/546003"}],
    },
    # ④ 추가 발견 — 大阪ルイード 12/31 さんきゅー2026→うぇるかむ2027 (idolgenba portal-idol-1c1e398670 정본 — idol_live 중복 행
    #    portal-idol-91b253f3e4 는 DUPLICATE_EVENT_DROP_IDS). 공식 RUIDO 스케줄 https://ruido.org/osaka/2026/sche-12/12-31mn.html ·
    #    TIGET 540402 https://tiget.net/events/540402: OPEN 21:45 / START 22:15 · 前売 ¥4,000 / 当日 ¥4,500 (+各2Drink別途) ·
    #    イエスハッピー！/ スワンスワンズ / ミライスカート⁺ / LILY&YU. 포털은 時間未確認·価格空·3チーム分だけだった。
    "portal-idol-1c1e398670": {
        "time": "OPEN 21:45 / START 22:15",
        "timeJa": "OPEN 21:45 / START 22:15",
        "timeText": "OPEN 21:45 / START 22:15",
        "openTime": "21:45",
        "startTime": "22:15",
        "price": "前売 ¥4,000 / 当日 ¥4,500 (+2D 별도)",
        "price_ja": "前売 ¥4,000 / 当日 ¥4,500（+2D 別途）",
        "lineup": ["イエスハッピー！", "ミライスカート*", "スワンスワンズ", "LILY&YU"],
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/540402"}],
        "walkIn": "ok",
        "walkInNoteJa": "当日券 ¥4,500",
        "walkInNoteKo": "당일권 ¥4,500",
    },
    # 2026-12-30 가격 오류 — ANIMA LIVE vol.5 (portal-tige-090d3b948f · 2027-01-14 小劇場 シアターマーキュリー新宿).
    # TIGET https://tiget.net/events/543013 공식: OPEN 17:50 / START 18:10 · 前方 ¥3,500 / 後方 ¥3,000 / 手売り ¥2,300 /
    # 中学生以下 ¥230 / 当日 ¥4,000 (+1D). 사이트 '¥450〜' 는 TIGET JSON-LD offers[].price 가 システム利用料 220円/枚을 더한
    # 금액(中学生以下 230+220=450)이라 생긴 것 — 파서 수정(tiget_ticket_list_prices · 券種 목록의 額面을 읽고 할인券種은 최저가에서 제외)과
    # 함께 이 이벤트는 공식 料金으로 고정한다. 中学生以下 ¥230 은 할인 券種이라 일반 최저가(手売り ¥2,300)에서 뺐다.
    "portal-tige-090d3b948f": {
        "time": "OPEN 17:50 / START 18:10",
        "timeJa": "OPEN 17:50 / START 18:10",
        "timeText": "OPEN 17:50 / START 18:10",
        "openTime": "17:50",
        "startTime": "18:10",
        "price": "전방 ¥3,500 / 후방 ¥3,000 / 현장 ¥2,300 / 당일 ¥4,000 (+1D)",
        "price_ja": "前方 ¥3,500 / 後方 ¥3,000 / 手売り ¥2,300 / 当日 ¥4,000（+1D）",
    },
    # 2026-12-31 02:00 자동싱크가 TicketDive(idolegion157 · fetchedAt 2026-12-31T02:00:27+09:00)에서 채운
    # 공식 요금 ¥2,000〜 · 当日券 +¥500 이 체크인된 원본 포털(idol_portal_events.json, price 빈 값)에는 없어
    # free-live 결정성 테스트(싱크 경로 HTML ≠ 단독 재생성 HTML)가 갈라졌다 → 공식 확인값 표로 고정.
    # 『NEO IDOLEGION FREELIVE Vol.157』NEW YEAR スペシャルSP (2027-01-06 新宿DHNoA · idolgenba c373a8cd).
    "portal-idol-d47f0ed98e": {
        "price": "¥2,000〜",
        "price_ja": "¥2,000〜",
        "walkIn": "ok",
        "walkInNoteKo": "당일권 +¥500",
        "walkInNoteJa": "当日券 +¥500",
    },
    # ── 2026-12-31 08:30 아카네 4시간 QA Part C (접수 큐 132행 · P0) — 심야(자정 넘김) 공연 시각 정정·종료 확인.
    # ① COUNTDOWN PARTY SOMO (portal-idol-f4560e74e9 · 12/31深夜 = 2027-01-01 02:20 四谷LOTUS).
    #    공식 TicketDive https://ticketdive.com/event/MINNADEWAIWAI : 2027/1/1 開場 2:10 / 開演 2:20 ·
    #    【各終了時間（予定）】イベント終了 03:50 · 終演後物販終了 05:00. 종료 03:50 = 27:50 (시작 26:20 + 90분).
    #    포털 추정 종료(26:20+2h=28:20)를 공식 종료 시각 27:50 으로 고정한다.
    "portal-idol-f4560e74e9": {
        "endTime": "27:50",
        "timeText": "OPEN 26:10 / START 26:20 / CLOSE 27:50",
        "tour": "2027-01-01 02:20 개연 · 03:50 종료 예정 · 종연 후 물판 05:00까지",
        "tourJa": "2027-01-01 2:20 開演・3:50 終了予定・終演後物販 5:00まで",
    },
    # ② PinkySpice 新年あけましておめでとうオフ会 (portal-idol-3445c76f76 · 2027-01-01 03:00 AOHARIUM TOKYO).
    #    공식 TicketDive https://ticketdive.com/event/WKVnkoHKcvhlLU9VEj1v : 開場 2:50 / オフ会 3:00〜4:30.
    #    종료 04:30 = 28:30 (포털 추정 29:00 에서 정정).
    "portal-idol-3445c76f76": {
        "endTime": "28:30",
        "timeText": "OPEN 26:50 / START 27:00 / CLOSE 28:30",
        "tour": "2027-01-01 03:00~04:30 오프회(오프카이) · OPEN 02:50",
        "tourJa": "2027-01-01 3:00〜4:30 オフ会・OPEN 2:50",
    },
    # ③ PinkySpice COUNTDOWN LIVE ～紅白歌合戦～ (portal-idol-cbb55d2595 · 12/31 23:00 AOHARIUM TOKYO).
    #    공식 TicketDive https://ticketdive.com/event/PinkySpice_COUNTDOWNLIVE2026 : 公演時間 90分 (23:00~00:30) ·
    #    物販時間 24:30~26:00. 종료 00:30 = 24:30 (포털 추정 25:00 에서 정정).
    "portal-idol-cbb55d2595": {
        "endTime": "24:30",
        "timeText": "OPEN 22:30 / START 23:00 / CLOSE 24:30",
    },
    # ④ Hey!Mommy!大晦日31ライブ2026 (portal-idol-d7800d8896 · 12/31 15:30 恵比寿CreAto) — 아카네 P0 CreAto 출연진 오기.
    #    공식 CreAto https://www.creato.bz/schedule/events/index.html?r=22347 : Hey!Mommy! / オープニングアクト：BLUE DAYS CLUB ·
    #    15:00/15:30 · 前売 ¥1,000 / 当日 ¥2,000 / + drink ¥700 · TIGET https://tiget.net/events/545223.
    #    제목이 틀린 auto-creato-22347('SCRAMBLE SMILE…')은 DUPLICATE_EVENT_DROP_IDS 에서 빼고, 가격·TIGET 링크를 이 카드로 옮긴다.
    "portal-idol-d7800d8896": {
        "price": "전매 ¥1,000 / 당일 ¥2,000 (+1D ¥700)",
        "price_ja": "前売 ¥1,000 / 当日 ¥2,000（+1D ¥700）",
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/545223"}],
    },
    # ⑤ IDOL♡PARTY (portal-idol-744ddef877 · 2027-01-03 NAGOYA JAMMIN') — 아카네 P0 나고야 행사 오기.
    #    공식 TicketDive https://ticketdive.com/event/ip0103 : 開場 12:30 / 開演 12:50 · 前方 ¥4,000 / 一般 ¥1,500 (+1D) ·
    #    출연 17팀(Lollipop♡CHU / なないろ∞ミルキーウェイ / きっずりたーん！ / AMO million / NO❤AF / みありー / CleeeaN /
    #    アイアール / Re:bellious / IDOL★ST∀R MINE / dela / グランダルメ / tzmiki / リンカ / 輝きぱにっく / TZTZ / ミラクルファンファーレ！).
    #    수동 보강 행 portal-idol-744ddef877 이 정본(시각 12:30/12:50·TicketDive 링크는 맞으나 제목이 회장명 'NAGOYA JAMMIN'' 으로, 출연진 10팀만 들어 있음).
    #    자동 수집 행 portal-idol-d7dfe0e74d('IDOL♡PARTY' · NAGOYA JAMIN · START 16:20)은 시각이 틀려 DUPLICATE_EVENT_DROP_IDS 에서 뺀다.
    "portal-idol-744ddef877": {
        "artist": "IDOL♡PARTY",
        "venue": "NAGOYA JAMMIN'",
        "venueJa": "NAGOYA JAMMIN'",
        "time": "OPEN 12:30 / START 12:50",
        "timeJa": "OPEN 12:30 / START 12:50",
        "timeText": "OPEN 12:30 / START 12:50",
        "openTime": "12:30",
        "startTime": "12:50",
        "price": "전방 ¥4,000 / 일반 ¥1,500 (+1D)",
        "price_ja": "前方 ¥4,000 / 一般 ¥1,500（+1D）",
        "lineup": ["Lollipop♡CHU", "なないろ∞ミルキーウェイ", "きっずりたーん！", "AMO million", "NO♡AF", "みありー",
                   "CleeeaN", "アイアール", "Re:bellious", "IDOL★ST∀R MINE", "dela", "グランダルメ", "tzmiki", "リンカ",
                   "輝きぱにっく", "TZTZ", "ミラクルファンファーレ！"],
        "ticketLinks": [{"label": "TicketDive", "url": "https://ticketdive.com/event/ip0103"}],
        "walkIn": "unknown",
    },
    # ⑥ シュレーディンガーの犬 6th anniversary LIVE『Metaphysics』 (portal-even-6590e89c2c · 12/31 16:00 渋谷ストリームホール) —
    #    공식 TicketDive https://ticketdive.com/event/Metaphysics : 開場 15:00 / 開演 16:00 · 出演 シュレーディンガーの犬 ·
    #    VIP ¥30,000 / カメラエリア ¥10,000 / 前方 ¥6,000 / 一般 ¥3,000 / 女性 ¥2,000 / ご招待 ¥1,000 (+1D).
    "portal-even-6590e89c2c": {
        "venue": "渋谷ストリームホール",
        "venueJa": "渋谷ストリームホール",
        "price": "VIP ¥30,000 / 카메라 ¥10,000 / 전방 ¥6,000 / 일반 ¥3,000 / 여성 ¥2,000 / 초대 ¥1,000 (+1D)",
        "price_ja": "VIP ¥30,000 / カメラエリア ¥10,000 / 前方 ¥6,000 / 一般 ¥3,000 / 女性 ¥2,000 / ご招待 ¥1,000（+1D）",
        "ticketLinks": [{"label": "TicketDive", "url": "https://ticketdive.com/event/Metaphysics"}],
    },
    # ⑦ ルイード天国 新年SP～ひ・つ・じ ですよ！～ (portal-idol-ef2e7333c3 · 2027-01-04 大阪ルイード) — 유키 QA ⑫ 중복 정본.
    #    공식 TIGET https://tiget.net/events/544466 : OPEN 19:00 / START 19:20 · ADV ¥3,000 / DOOR ¥3,500 (+1D ¥700) ·
    #    타임테이블 21:05 ENDING(21:10~22:10 物販). 종료 21:05.
    "portal-idol-ef2e7333c3": {
        "endTime": "21:05",
        "timeText": "OPEN 19:00 / START 19:20 / CLOSE 21:05",
        "price": "전매 ¥3,000 / 당일 ¥3,500 (+1D ¥700)",
        "price_ja": "前売 ¥3,000 / 当日 ¥3,500（+1D ¥700）",
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/544466"}],
    },
    # 2027-01-01 신뢰도 수리 — 오늘(1/1) 시간이 비어 있던 공연 4건의 공식 원문 확인값.
    # ① LuvHz新年会 (portal-idol-597b372c6f · 2027-01-01 LIVE HOUSE KuRaGe) — 공식 판매 페이지
    #    NeonSign 공식 온라인숍 PAY ID https://payid.jp/item/171873327 「2027 1/1 LuvHz 2027最速新年会
    #    16:00-19:00頃 心斎橋KuRaGe 参加費7000円」. idolgenba 는 시각 미게재(출처: LuvHz 공식 TimeTree).
    #    KuRaGe 공식 사이트 월간 목록에는 1/1 게재 없음 → 시각 근거는 공식 판매 페이지(16:00 시작, 19:00頃 종료).
    "portal-idol-597b372c6f": {
        "time": "16:00~19:00경",
        "timeJa": "16:00〜19:00頃",
        "startTime": "16:00",
        "endTime": "19:00",
        "timeText": "START 16:00 / CLOSE 19:00",
        "price": "참가 ¥7,000",
        "price_ja": "参加 ¥7,000",
        "ticketLinks": [{"label": "PAY ID", "url": "https://payid.jp/item/171873327"}],
    },
    # ② 特撮がるずフリーライブ＆鳳神ヤツルギ12 ミニアクションショー (portal-idol-f759285da6 · 2027-01-01 東京ドイツ村)
    #    공식 特撮がるず https://t-girlz.jp/schedule/detail.php?id=4102 타임테이블:
    #    11:00 優先入場整理券配布 / 11:50 入場開始 / 12:00~12:30 特撮がるず フリーライブ /
    #    12:40~13:00 鳳神ヤツルギ12 ミニアクションショー / 13:30~14:30 合同チェキ・撮影会 (관람무료).
    #    도쿄ドイツ村 공식 https://t-doitsumura.co.jp/parkevent/huri/ 도 1/1(金) マルクトプラッツおかの上ステージ 로 게재.
    "portal-idol-f759285da6": {
        "time": "OPEN 11:50 / START 12:00",
        "timeJa": "OPEN 11:50 / START 12:00",
        "openTime": "11:50",
        "startTime": "12:00",
        "endTime": "14:30",
        "timeText": "OPEN 11:50 / START 12:00 / CLOSE 14:30",
        "ticketLinks": [{"label": "公式", "url": "https://t-girlz.jp/schedule/detail.php?id=4102"}],
    },
    # ③ 2027年1月1日(金)深夜 松山あおいの深夜新年会「あけおね2027」 (portal-tige-636d4f9d4d · TIGET 547715)
    #    공식 TIGET https://tiget.net/events/547715 : 開場 23:30 / 開演 23:55 / 終演後 4:15頃
    #    (タイムテーブル 4:00~4:15 ライブ③, 4:15~ 片づけ). 松山あおい 공식 http://aoi-15days.com/live.html 도 같은 TIGET 링크.
    #    같은 공연을 제목만 다르게 받아온 idolgenba 행 portal-idol-e0e68e83a5 는 중복 제거 목록에서 뺐다.
    "portal-tige-636d4f9d4d": {
        "time": "OPEN 23:30 / START 23:55",
        "timeJa": "OPEN 23:30 / START 23:55",
        "openTime": "23:30",
        "startTime": "23:55",
        "endTime": "04:15",
        "timeText": "OPEN 23:30 / START 23:55 / CLOSE 04:15",
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/547715"}],
    },
    # ④ 愛野可奈カウントダウンライブ後オフ会 (portal-tige-6dcfefa619 · TIGET 550725 · 2027-01-01 神楽音/Kagurane)
    #    공식 TIGET https://tiget.net/events/550725 : 2027年01月01日(金祝) 01:50開場 / 開場 01:50 / 開演 01:50
    #    (1:50頃~ 初詣, 2:45~5:45 オフ会, 参加費 ¥5,500).
    "portal-tige-6dcfefa619": {
        "time": "OPEN 01:50 / START 01:50",
        "timeJa": "OPEN 01:50 / START 01:50",
        "openTime": "01:50",
        "startTime": "01:50",
        "timeText": "OPEN 01:50 / START 01:50",
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/550725"}],
    },
    # 2027-01-01 D-1~D-3 빈 시각 보강 — 자동 파서(data/time_autofill.json · scripts/oshiste_time_autofill.py)로
    #  읽을 수 없는 회장 공식 스케줄·검색으로 찾은 공식 티켓 페이지 확인값 8건 + DROP 자동행 시각 보정 1건.
    # ① SOULJAPAN & ANTIKNOCK pre. 日本男児 vol.68 (portal-idol-7edf2cdfa6 · 2027-01-02 新宿ANTIKNOCK) — idol_live/eventernote 499905 는 OPEN/START TBA,
    #    공식 LivePocket https://livepocket.jp/e/danji68 「2027年1月2日(土) 時間 START 13:00 OPEN 12:30 会場 新宿ANTIKNOCK」.
    "portal-idol-7edf2cdfa6": {
        "time": "OPEN 12:30 / START 13:00",
        "timeJa": "OPEN 12:30 / START 13:00",
        "openTime": "12:30",
        "startTime": "13:00",
        "timeText": "OPEN 12:30 / START 13:00",
        "ticketLinks": [{"label": "LivePocket", "url": "https://livepocket.jp/e/danji68"}],
    },
    # ② 新春着物個別撮影会 (portal-idol-31a926d8b0 · 2027-01-03 新宿御苑 · ブルベア) — 공식 LivePocket https://livepocket.jp/e/bbnyphoto
    #    「時間 開始 11:00」· 詳細 11:00-11:40 / 11:50-12:30 / 12:40-13:20 / 13:30-14:10 / 14:20-15:00 / 15:10-16:10 6회차 교대(각 ¥12,000 · 최종회 ¥15,000).
    #    ブルベア 공식 TimeTree https://timetr.ee/p/bluebare/3126080304733984036 도 같은 6회차(①11:00〜11:40 … ⑥15:10〜16:10).
    "portal-idol-31a926d8b0": {
        "time": "START 11:00 / 6회차 교대 (11:00~16:10)",
        "timeJa": "START 11:00 / 6回入れ替え制（11:00〜16:10）",
        "openTime": "",
        "startTime": "11:00",
        "endTime": "16:10",
        "timeText": "START 11:00 / 6회차 교대 (11:00~16:10)",
    },
    # ③ 【LEIWAN 新年初暴れワンマン】 (portal-idol-3bbdfb7e4c · 2027-01-03 渋谷音楽堂) — 회장 공식 https://shibuya-ongakudo.com/2027/01/03/1-3（日）/
    #    「【LEIWAN 新年初暴れワンマン】 OPEN 13:00 / START 13:30 前売り￥2000/当日￥3000（1ドリンク￥700別）」.
    "portal-idol-3bbdfb7e4c": {
        "time": "OPEN 13:00 / START 13:30",
        "timeJa": "OPEN 13:00 / START 13:30",
        "openTime": "13:00",
        "startTime": "13:30",
        "timeText": "OPEN 13:00 / START 13:30",
    },
    # ④ アイテムはてるてるのみ2027年単独公演 (portal-idol-4c7843714d · 2027-01-03 渋谷近未来会館) — 회장 공식 https://kinmirai-kaikan.com/2027/01/
    #    「1/3(日) アイテムはてるてるのみ2027年単独公演 あなたの今年を開運しちゃいます アイテムはてるてるのみ OPEN 13:35/START 13:50」.
    "portal-idol-4c7843714d": {
        "time": "OPEN 13:35 / START 13:50",
        "timeJa": "OPEN 13:35 / START 13:50",
        "openTime": "13:35",
        "startTime": "13:50",
        "timeText": "OPEN 13:35 / START 13:50",
    },
    # ⑤ ぱふちゃーじ！ 出演 (portal-idol-9f785f58a0 · 2027-01-03 GOTANDA G2) — 같은 공연 공식 TIGET https://tiget.net/events/549463
    #    「Lily's Doll 新春公演 2027あけおめぇ〜今年もよろしくね♡」 1/3 五反田G2 開場 15:30 / 開演 15:45 · 出演 Lily's Doll / ぱふちゃーじ！(凛.巳緒).
    "portal-idol-9f785f58a0": {
        "time": "OPEN 15:30 / START 15:45",
        "timeJa": "OPEN 15:30 / START 15:45",
        "openTime": "15:30",
        "startTime": "15:45",
        "timeText": "OPEN 15:30 / START 15:45",
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/549463"}],
    },
    # ⑥ ミヤコワスレ 出演 (portal-idol-c991be9080 · 2027-01-03 池袋SOUND PEACE) — 같은 공연 공식 TIGET https://tiget.net/events/550492
    #    「『氷華戦乱 -新春四番勝負-』」 1/3 池袋SOUND PEACE OPEN 19:20 / START 19:40 · 出演 CURE RiS / ミヤコワスレ / Meteorite of the huge ICE / 戦国アニマル.
    "portal-idol-c991be9080": {
        "time": "OPEN 19:20 / START 19:40",
        "timeJa": "OPEN 19:20 / START 19:40",
        "openTime": "19:20",
        "startTime": "19:40",
        "timeText": "OPEN 19:20 / START 19:40",
        "ticketLinks": [{"label": "TIGET", "url": "https://tiget.net/events/550492"}],
    },
    # ⑦ 神田F#2027初商い千円祭り (portal-idol-0e13132430 · 2027-01-04 CLUB F# KANDA) — 회장 공식 https://clubfsharp.jp/schedule.php?ym=2027-01
    #    「04 mon 神田F#2027初商い千円祭り ACT HUSH HUSH idoress 幾星霜を彷徨った君と希望を翳して。 Rociena URAなかC OPEN 18:30 START 18:50」.
    "portal-idol-0e13132430": {
        "time": "OPEN 18:30 / START 18:50",
        "timeJa": "OPEN 18:30 / START 18:50",
        "openTime": "18:30",
        "startTime": "18:50",
        "timeText": "OPEN 18:30 / START 18:50",
    },
    # ⑧ V.I.P - vol.46 - (portal-idol-6e62cd79d4 · 2027-01-04 新宿ReNY) — 회장 공식 https://ruido.org/reny/2027/1/jan/4.html
    #    「1/4(月) V.I.P - vol.46 - ACT AXXX1S／BLACK IRIS／GENTLE GUM／POP HOPPER／しょたてゃん／V NEXT ［OPEN / START］ 17:30 / 18:00」.
    "portal-idol-6e62cd79d4": {
        "time": "OPEN 17:30 / START 18:00",
        "timeJa": "OPEN 17:30 / START 18:00",
        "openTime": "17:30",
        "startTime": "18:00",
        "timeText": "OPEN 17:30 / START 18:00",
    },
    # ⑨ NEW YEAR, MORE Jäger! (auto-clubdrop-58566 · 2027-01-04 アメリカ村 DROP) — 자동 수집이 잡은 옛 표기 OPEN 17:30 / START 18:00 은
    #    공식 DROP 상세 https://www.clubdrop.jp/schedule/detail/58566 「[OPEN/START] 16:30/17:00」 · TicketDive https://ticketdive.com/event/newyeardrop2027
    #    「開場時刻 16:30 / 開演時刻 17:00 ※当初の予定よりOP/Stが30min早くなりました」 로 30분 앞당겨진 공식값으로 맞춘다.
    "auto-clubdrop-58566": {
        "time": "OPEN 16:30 / START 17:00",
        "timeJa": "OPEN 16:30 / START 17:00",
        "openTime": "16:30",
        "startTime": "17:00",
        "timeText": "OPEN 16:30 / START 17:00",
    },
    # 2027-01-01 16:55 JST 세나님 팀원 확인 후속(1/2) — 공식 원문 재대조 후 4건 보강.
    # A. 「アイドル放課後プロジェクト」中野坂上☆新春ライブ絵巻編 (portal-tige-3a4d3b250d · TIGET 550778 · 1/2 S.U.B TOKYO) — 4장 중복을 이 TIGET 카드 1장으로 통합.
    #    TIGET https://tiget.net/events/550778 「2027年01月02日(土) 開場12:30 開演13:00予定」 · 出演 RURU:MERRY 포함.
    #    RURU:MERRY 공식 TimeTree https://timetr.ee/p/guratama1/3107431212911323360 「開場12：30 開演13：00 ┈ RURU:MERRY 🎤18:05-18:35 📸18:45-19:45」
    #    → 공연·촬영회가 19:45 까지 이어지므로 CLOSE 19:45 (기본 +120분 15:00 종료 표시를 고침).
    "portal-tige-3a4d3b250d": {
        "time": "OPEN 12:30 / START 13:00 / CLOSE 19:45",
        "timeJa": "OPEN 12:30 / START 13:00 / CLOSE 19:45",
        "openTime": "12:30",
        "startTime": "13:00",
        "endTime": "19:45",
        "timeText": "OPEN 12:30 / START 13:00 / CLOSE 19:45",
    },
    # B. アルテミスの翼 リリイベ (portal-idol-ee898873d9 · 1/2 ヴィレッジヴァンガード 渋谷本店) — 시간 있는 카드가 정본, 빈 시간 중복(portal-idol-54335966b3)은 중복 제거 목록으로.
    #    アルテミス 공식 TimeTree https://timetr.ee/p/artemis_official/3127568573977332847 「15:40 開場 🎤16:00~16:20 📸16:30~17:30」 → OPEN 15:40 / START 16:00 (idol_live 'START 16:00' 보강).
    "portal-idol-ee898873d9": {
        "time": "OPEN 15:40 / START 16:00",
        "timeJa": "OPEN 15:40 / START 16:00",
        "openTime": "15:40",
        "startTime": "16:00",
        "timeText": "OPEN 15:40 / START 16:00",
    },
    # C. ROOKEY♡ROOKEYS 체험 라이브 (portal-tick-14ed196285 · TicketDive https://ticketdive.com/event/taikenruki0102) — 제목 오타 연도 수정.
    #    TicketDive 페이지 제목이 「2026/1/2(土) 「体験版！ROOKEY♡ROOKEYS」」 로 2026 년 오타, 같은 페이지 公演日時 2027/1/2(土) 開場時刻 11:00 / 開演時刻 11:30 · 本文 OPEN11:00/START11:30
    #    → 표시 제목을 2027/1/2(土) 로 고친다(시각은 이미 11:00/11:30 정확).
    "portal-tick-14ed196285": {
        "artist": "2027/1/2(土) 「体験版！ROOKEY♡ROOKEYS」",
    },
    # D. そうだ！SeedSと一緒に初詣に行こう！ (portal-tige-73f4537e58 · TIGET 551232 · 1/2 東郷神社) — 일반 라이브가 아닌 팬 이벤트(初詣・参拝+おみくじ+参拝後特典会 · 参加無料).
    #    TIGET https://tiget.net/events/551232 本文 「時間：13:00 場所：JR原宿駅竹下通り口改札前 集合 参加費：無料 【内容】SeedSと一緒に神社の列に並び参拝をしておみくじを引くだけのイベントです！参拝後は特典会を実施します！」
    #    → '開場13:00/開演13:00' 대신 '집합 13:00 (JR하라주쿠역 다케시타구치 개찰구 앞)' 로 표기(시각 13:00 기준은 동일).
    "portal-tige-73f4537e58": {
        "time": "집합 13:00 (JR하라주쿠역 다케시타구치 개찰구 앞) · 새해 참배+특전회",
        "timeJa": "集合 13:00（JR原宿駅竹下通り口改札前） · 初詣・参拝＋特典会",
        "openTime": "",
        "startTime": "13:00",
        "timeText": "MEET 13:00 / JR Harajuku Sta. Takeshita-guchi",
    },
}


def apply_event_patches(events: list) -> int:
    """EVENT_FIELD_PATCHES 의 공식 확인값으로 이벤트 필드를 덮어쓴다(제자리 수정). 바뀐 건수 반환."""
    changed = 0
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        patch = EVENT_FIELD_PATCHES.get(ev.get("id"))
        if not patch:
            continue
        if any(ev.get(k) != v for k, v in patch.items()):
            ev.update(patch)
            changed += 1
    return changed
