# D-1~D-3 빈 시각 48건 보강 + 도쿄 후속 4건 정리 (2027-01-01)

## 결과 요약 (전 → 후)

| 구분 | 전 | 후 |
|---|---:|---:|
| `1/2` 빈 시각 | 11 | **0** |
| `1/3` 빈 시각 | 21 | **1** |
| `1/4` 빈 시각 | 16 | **2** |
| 합계(`missing_times_near.json` · 1/1~1/4 창) | **48** | **3** |
| `windowEvents` | 297 | 285 |
| `noticePattern` | 0 | 0 |
| `missingTimesToday`(1/1) | 0 | 0 |

`data/targets/missing_times_near.json` 재집계: `missingTimes 48→3` · `byDay {1/2:11, 1/3:21, 1/4:16} → {1/3:1, 1/4:2}`.
남은 3건은 공식 원문에 시각이 없어 **추정하지 않고 미확인 사유·URL 을 아래에 기록**한다.

해소 45건 = 공식 페이지 자동 파싱 24건(`data/time_autofill.json`) + 수동 확인 패치 10건(`EVENT_FIELD_PATCHES`) + 중복 행 정리 10건 + 입장권 아닌 모금 카드 1건. (중복 정리 목록은 원 48건 밖 S.U.B 3번째 중복 1장을 더해 총 11장 제거.)

프로필 커버리지 (`data/targets/missing_profiles.json`): 아이돌 3,499/3,638 = 96.18% → **3,503/3,641 = 96.21%** · 빈 팀 139→138 · 보호 3팀·Cocotte そら 무변경.

## 재발 방지 — 빈 시각 자동 보충 훅 (0크레딧)

- `scripts/oshiste_time_autofill.py` (표준 라이브러리만) · 저장소 `data/time_autofill.json`.
- `sync_idol_stay.main()` 이 `apply_event_patches`(수동 확인값) 뒤에 `refresh_and_apply` 를 호출한다.
  - D-0~D-3(기본 3일) · 한국 자동수집 제외 · 시각이 빈 공연만 후보.
  - 공개 이벤트의 `detailUrl` · `ticketLinks`, idolgenba 상세가 가리키는 공식 링크(TimeTree·TIGET·LivePocket·TicketDive)만 1초 간격으로 받아
    HTML/meta/JSON-LD 에 실제로 적힌 `開場/開演 · OPEN/START · 開場時刻/開演時刻 · 時間 開始` 만 읽는다.
  - 안전장치: 페이지의 날짜(JSON-LD `startDate` · `開催日` · `公演日時` · TimeTree `start_at`)가 기대 날짜와 다르면 버림 ·
    `00:00/23:59` 같은 자리표시·`open > start` 역전·아는 공식 도메인 밖은 버림 · 추정 0.
  - 실패는 `checked[YYYY-MM-DD]` 로 **하루 한 번만** 재시도 · 한 페이지 실패는 다음 후보로 계속 · 예외가 메인 동기화를 막지 않음.
  - 적용은 **시각이 빈 공연에만**(수동 패치·소스 보강이 이미 채운 값은 절대 덮어쓰지 않음).
  - 환경변수: `IDOL_TIME_AUTOFILL=0` 이면 네트워크 갱신 없이 저장소 값만 적용 · `IDOL_TIME_AUTOFILL_FORCE=1` · `IDOL_TIME_AUTOFILL_SLEEP`.
  - CLI: `python3 scripts/oshiste_time_autofill.py [--dry-run] [--today 2027-01-01] [--force]`.
- 이번 45건 중 24건이 이 훅으로 저장소에 쌓였다(나머지 10건은 수동 확인 패치 · 10건 중복 · 1건 모금 카드).

## 48건 원문 확인표

| # | 날짜 | 공연 · 회장 | 결과 | 근거(공식 원문) |
|---:|---|---|---|---|
| 1 | 1/2 | RURU:MERRY 出演 @中野坂上 | 중복 제거 | TIGET 550778 `portal-tige-3a4d3b250d` 정본 · RURU:MERRY TimeTree https://timetr.ee/p/guratama1/3107431212911323360 (公演名「アイドル放課後プロジェクト」· 開場12:30/開演13:00 · 会場 S.U.BTOKYO · 티켓 tiget.net/events/550778). S.U.B 1/2 4장 중복은 TIGET 카드 1장으로 통합(CLOSE 19:45 · 아래 16:55 후속) |
| 2 | 1/2 | リリイベ アルテミス @VV Shibuya | 중복 제거 (시간 있는 카드 유지) | 빈 시간 idolgenba 행 `portal-idol-54335966b3` 제거 · 정본 `portal-idol-ee898873d9` 「アルテミスの翼 リリイベ」를 アルテミス 공식 TimeTree https://timetr.ee/p/artemis_official/3127568573977332847 「15:40 開場 🎤16:00~16:20」 로 OPEN 15:40 / START 16:00 보강 |
| 3 | 1/2 | ROOKEY♡ROOKEYS @渋谷DAIA | 중복 제거 + 제목 오타 수정 | 빈 시간 idolgenba 행 `portal-idol-69390c5e24` 제거 · 정본 `portal-tick-14ed196285` (TicketDive https://ticketdive.com/event/taikenruki0102 · 公演日時 2027/1/2(土) 開場時刻 11:00 / 開演時刻 11:30 · OPEN11:00/START11:30) 제목 「2026/1/2(土)…」→「2027/1/2(土) 「体験版！ROOKEY♡ROOKEYS」」 |
| 4 | 1/2 | SOULJAPAN & ANTIKNOCK pre. 日本男児 vol.68 @新宿ANTIKNOCK | 수동 · OPEN 12:30 / START 13:00 | LivePocket https://livepocket.jp/e/danji68 「2027年1月2日(土) 時間 START 13:00 OPEN 12:30 会場 新宿ANTIKNOCK」 (eventernote 499905 는 OPEN/START TBA) |
| 5 | 1/2 | あけおめSP！燃えこれ学園主催公演！ @秋葉原COSMICLAB | 자동 · OPEN 17:25 / START 18:20 | 燃えこれ学園 공식 TimeTree https://timetr.ee/p/moecore/3116131329748197858 「開場17:25 開演18:20」 |
| 6 | 1/2 | WONDARIA 出演 @中野坂上 | 중복 제거 | = #1 TIGET 550778 정본 · WONDARIA TimeTree https://timetr.ee/p/wondaria_schedule/3106003731022271718 (開場12:30/開演13:00 · 会場 S.U.BTOKYO · 티켓 tiget.net/events/550778) · idolgenba 3번째 중복 `portal-idol-06deb04329` 도 제거 |
| 7 | 1/2 | TIGET 550689 | 자동 · OPEN 21:15 / START 21:25 | https://tiget.net/events/550689 「開場 21:15 / 開演 21:25」 |
| 8 | 1/2 | TIGET 545324 | 자동 · OPEN 12:45 / START 13:05 | https://tiget.net/events/545324 |
| 9 | 1/2 | TIGET 549645 | 자동 · OPEN 11:00 / START 11:20 | https://tiget.net/events/549645 |
| 10 | 1/2 | TIGET 550778 『アイドル放課後プロジェクト』 @S.U.B TOKYO | 수동 · OPEN 12:30 / START 13:00 / CLOSE 19:45 | https://tiget.net/events/550778 「開場12:30 開演13:00予定」 + RURU:MERRY 공식 TimeTree https://timetr.ee/p/guratama1/3107431212911323360 「🎤18:05-18:35 📸18:45-19:45」 → 19:45 종료 |
| 11 | 1/2 | そうだ！SeedSと一緒に初詣に行こう！ (TIGET 551232 · 東郷神社) | 수동 · 집합 13:00 (JR하라주쿠역 다케시타구치 개찰구 앞) | https://tiget.net/events/551232 「時間：13:00 場所：JR原宿駅竹下通り口改札前 集合 参加費：無料 … 参拝をしておみくじを引くだけのイベント・参拝後は特典会」 → 일반 라이브가 아닌 팬 이벤트(初詣・参拝+特典会) |
| 12 | 1/3 | Once Upon a Dress @Kanadevia Hall | 자동 · OPEN 16:00 / START 17:00 | TicketDive https://ticketdive.com/event/DressCode_20270103 |
| 13 | 1/3 | 新春着物個別撮影会 @新宿御苑 (ブルベア) | 수동 · START 11:00 / 6회차 교대 11:00~16:10 | LivePocket https://livepocket.jp/e/bbnyphoto 「時間 開始 11:00」· 6회차 ①②③④⑤⑥ 11:00-11:40 … 15:10-16:10 (공식 TimeTree 도 같은 6회차) |
| 14 | 1/3 | 【LEIWAN 新年初暴れワンマン】 @渋谷音楽堂 | 수동 · OPEN 13:00 / START 13:30 | 회장 공식 https://shibuya-ongakudo.com/2027/01/03/1-3（日）/ |
| 15 | 1/3 | アイテムはてるてるのみ2027年単独公演 @渋谷近未来会館 | 수동 · OPEN 13:35 / START 13:50 | 회장 공식 https://kinmirai-kaikan.com/2027/01/ |
| 16 | 1/3 | すこフェス2027年 謹賀新年 @渋谷近未来会館 | 자동 · OPEN 16:00 / START 16:20 | LivePocket https://livepocket.jp/e/shibuya-0103 · 회장 공식 https://kinmirai-kaikan.com/2027/01/ 동일 |
| 17 | 1/3 | リリイベ アルテミス @VV Shibuya | 자동 · OPEN 15:40 / START 16:00 | アルテミス 공식 TimeTree https://timetr.ee/p/artemis_official/3127569106494558163 |
| 18 | 1/3 | IDOL PARTY 正月特別編 @東京カルチャーカルチャー | 자동 · OPEN 10:45 / START 11:15 | IDOL PARTY 공식 TimeTree https://timetr.ee/p/idogl_official/3116068776375926714 「10:45 開場 11:15 開演」 |
| 19 | 1/3 | ぱふちゃーじ！ 出演 @GOTANDA G2 | 수동 · OPEN 15:30 / START 15:45 | TIGET https://tiget.net/events/549463 「Lily's Doll 新春公演 2027あけおめぇ〜今年もよろしくね♡」 출연 ぱふちゃーじ！(凛.巳緒) |
| 20 | 1/3 | 花衣結羽 生誕ライブ @日暮里ネコシアター | 중복 제거 | TIGET 545336 `portal-tige-47752f50dd` 정본 (ミライサガシ 공식 TimeTree https://timetr.ee/p/mirasaga/3087866724717297878 開場11:00/開演12:00) |
| 21 | 1/3 | ミヤコワスレ 出演 @池袋SOUND PEACE | 수동 · OPEN 19:20 / START 19:40 | TIGET https://tiget.net/events/550492 『氷華戦乱 -新春四番勝負-』 |
| 22 | 1/3 | AQUAPLANET 出演 @福岡ライブハウス秘密 | **미확인** | AQUAPLANET 공식 TimeTree https://timetr.ee/p/aquaplanet7/3045093405363997005 = 404 · 秘密 공식 1월 스케줄에 1/3 AQUAPLANET 없음(1/3 「NEW YEAR KOTATSU STREAM」만) · idolgenba 에 시각 없음 → 시각 미기재 |
| 23 | 1/3 | TIGET 549320 (奏羽みき 新年浅草撮影会) | 자동 · OPEN 12:00 / START 12:00 | https://tiget.net/events/549320 |
| 24 | 1/3 | TIGET 551025 (蒼野杏 東京新年撮影会) | 자동 · OPEN 10:00 / START 10:00 | https://tiget.net/events/551025 |
| 25 | 1/3 | TIGET 545336 (花衣結羽 生誕祭) | 자동 · OPEN 11:00 / START 12:00 | https://tiget.net/events/545336 (#20 정본) |
| 26 | 1/3 | TIGET 550440 (神薙ネットチェキ 秋葉原COSMIC LAB) | 자동 · OPEN 12:20 / START 12:40 | https://tiget.net/events/550440 |
| 27 | 1/3 | TIGET 550441 (GGぱーちぃ) | 자동 · OPEN 16:30 / START 16:30 | https://tiget.net/events/550441 |
| 28 | 1/3 | TIGET 545634 (紫桜倖那生誕祭) | 자동 · OPEN 18:30 / START 19:00 | https://tiget.net/events/545634 |
| 29 | 1/3 | 花衣 結羽 生誕祭応援プロジェクト (TIGET 539111) | 입장권 아님 제거 | TIGET https://tiget.net/events/539111 = 応援プロジェクト(支援コース 3,000~20,000円 · リターン 前物販/郵送) — 입장권 아님. 정본 공연은 #25 |
| 30 | 1/3 | TIGET 551024 → 551411 (藤田あずさ 東京新年撮影会) | 자동 · OPEN 10:00 / START 10:00 | TIGET 이 자동싱크 중 551411 로 교체 → https://tiget.net/events/551411 「開場 10:00 / 開演 10:00」 로 저장소 갱신 |
| 31 | 1/3 | TIGET 550054 (小原涼と新年会2027) | 자동 · OPEN 17:00 / START 17:05 | https://tiget.net/events/550054 |
| 32 | 1/3 | TIGET 544394 (神薙ネットチェキ Spotify O-WEST) | 자동 · OPEN 08:35 / START 09:00 | https://tiget.net/events/544394 |
| 33 | 1/4 | 神田F#2027初商い千円祭り @CLUB F# KANDA | 수동 · OPEN 18:30 / START 18:50 | 회장 공식 https://clubfsharp.jp/schedule.php?ym=2027-01 |
| 34 | 1/4 | 僕と契約してライヴ信者になってよ。 出演 @大塚Deepa | **미확인** | 공식 TimeTree https://timetr.ee/p/bokuli_official/3131770166486485641 은 제목·개요만(시각 없음) · Deepa 공식 1월 캘린더 https://www.deepa.jp/ 에 1/4 공연 없음 · 공개 목록에 시각 없음 → 시각 미기재 |
| 35 | 1/4 | LuvHz 出演 @LIVE HOUSE KuRaGe | 중복 제거 | TIGET 551244 `portal-tige-74d0e3f32f` 정본 「LuvHz Pre.午後5時のお茶会 Vol.65」 開場19:30/開演19:50 |
| 36 | 1/4 | V.I.P - vol.46 - @新宿ReNY | 수동 · OPEN 17:30 / START 18:00 | 회장 공식 https://ruido.org/reny/2027/1/jan/4.html 「［OPEN / START］ 17:30 / 18:00」 |
| 37 | 1/4 | ENVY PARANOID 出演 @心斎橋Live House ANIMA | 중복 제거 | `portal-idol-13b138f1ac` 「IDOORLOVES -NEW YEAR PARTY-」 @心斎橋SUNHALL (START 16:30) 정본 — SUNHALL 공식 https://sunhall.jp/events/event/on/2027/01/ 「会場：SUNHALL/Live House ANIMA 開場 16:00 / 開演 16:30」 출연 ENVY PARANOID |
| 38 | 1/4 | 思い出とプレゼント 出演 @SHIBUYA VIDENT | **미확인** | 공식 TimeTree https://timetr.ee/p/omoidetopresent/3130957902362872618 은 제목뿐(시각 없음) · SHIBUYA VIDENT 공식·공개 목록에 시각 없음 → 시각 미기재 |
| 39 | 1/4 | AMERICAMURA DROP NEW YEAR PARTY @アメリカ村 DROP | 중복 제거 + auto 시각 보정 | 자동 수집 `auto-clubdrop-58566` 「NEW YEAR, MORE Jäger!」 정본 — DROP 공식 https://www.clubdrop.jp/schedule/detail/58566 「[OPEN/START] 16:30/17:00」 · TicketDive https://ticketdive.com/event/newyeardrop2027 「開場時刻 16:30 / 開演時刻 17:00 ※当初の予定よりOP/Stが30min早く」 로 17:30/18:00 → 16:30/17:00 보정 |
| 40 | 1/4 | 5⃣Tool to ワンマンツアーFINAL東京 @OtsukaFUTURE | 자동 · OPEN 18:00 / START 18:30 | Tool to 공식 TimeTree https://timetr.ee/p/toolto_idol/3042668666761050985 「OPEN 18:00／START 18:30」 |
| 41 | 1/4 | おのまとペッペ共和国 出演 @秋葉原ZEST | 중복 제거 | `portal-idol-b7616ee3b1` 「Bety定期公演 BLT vol.55」 (OPEN 18:30/START 19:20) 정본 — おのまとペッペ共和国 공식 X https://x.com/pepeonomato/status/2135680574887244065 「1/4(月)『Bety定期公演 BLT vol.55』📍秋葉原ZEST」 |
| 42 | 1/4 | グミグループ新年会ライブ @新宿HEAD POWER | 중복 제거 | `portal-idol-ce2ffceb9d` 「新年会2027」 (START 19:50) 정본 — IDOL Watch https://idolwatch.jp/event/197541 「1/4 19:30開場 19:50開演 新宿HEAD POWER · RUN WiTH YOU / LOVE SPEARS / pu☆chi / mi☆mi」 |
| 43 | 1/4 | セカプロ合同公演 @仮面女子シアター | 자동 · OPEN 18:45 / START 19:00 | LivePocket https://livepocket.jp/e/1i7w3 |
| 44 | 1/4 | TIGET 536044 (新章 大阪☆春夏秋冬) | 자동 · OPEN 18:30 / START 19:00 | https://tiget.net/events/536044 |
| 45 | 1/4 | TIGET 551244 (LuvHz 午後5時のお茶会 Vol.65) | 자동 · OPEN 19:30 / START 19:50 | https://tiget.net/events/551244 (#35 정본) |
| 46 | 1/4 | TIGET 550586 (紡希るるBIRTHDAY撮影会) | 자동 · OPEN 12:00 / START 12:00 | https://tiget.net/events/550586 |
| 47 | 1/4 | TIGET 549589 (神薙ネットチェキ 心斎橋SUN HALL) | 자동 · OPEN 16:00 / START 16:30 | https://tiget.net/events/549589 |
| 48 | 1/4 | TIGET 550496 (七福♡アイドル福袋 池袋SOUND PEACE) | 자동 · OPEN 17:35 / START 17:55 | https://tiget.net/events/550496 |

## 도쿄 후속 4건

1. **`女性ＭＣ` · `ＳＨＯＲＯＯＭイベント上位`** → `ROUND33_NON_TEAM_JUNK` · `NON_TEAM_NAME_EXACT` 등록.
   - ワロップ放送局 2027-01-11 「芸人響の宣伝しまSHOWROOM＆Wallop放送局１月」(TIGET 550687) 출연 칸의 역할(여성 MC)·플랫폼 순위(SHOWROOM 이벤트 상위) 표기 — 팀 아님. 팀 DB·출연진에서 제거, 공연 이벤트 자체는 유지.
2. **`ギャロ`(THE GALLO)** → `ROUND33_VISUAL_KEI_BAND_ARTIST` · `TEAM_TARGET_OVERRIDES`/`TEAM_CATEGORY_OVERRIDES` `"artist"`.
   - 공식 http://9allo.jp/ (ギャロ十七周年祭 WORLD'S END 2MAN SHOW 1/9 東高円寺二万電圧·1/21 池袋BlackHole·2/11 上野音横丁·3/5 池袋BlackHole·3/10 HOLIDAY SHINJUKU·3/28 横浜BAYSIS) · Vif https://vif-music.com/2026/05/27/9allo-5/ 「バンド・ギャロ」 · buppan 「別名：THE GALLO ヴィジュアル系ロックパンク・メロコア・ハードコア」.
   - `apply_artist_cat()` 자동 반영: 2MAN 6공연(Redo·ミスイ·KING·MAMA.·DazzlingBAD·NoGoD) `cat=artist` 전환 (`IDOL_ARTIST_CAT fixed 177→183`, +6). 1/5 Bloom 13th Anniversary(출연 LIZA=idol) 합동공연은 `chika` 유지.
3. **`かすみ草とステラ２期生` · `かすみ草とステラ３期生`** → `TEAM_ALIASES` + 정본 프로필 `aliases` 등록.
   - 공식 SHIBUYA RING 2期生単独公演(2026-11-15「交換日記 」)· 3期生単独公演(2026-10-17「四つ葉の栞」-VOL.4) 모두 ▼出演：かすみ草とステラ · 2027-01-17 두 공연 TicketDive `Kastella_2nd_0117` 「かすみ草とステラ 2027!!! ２期生単独公演」· `Kastella_3rd_0117` 「かすみ草とステラ３期生単独公演〜市川こころプロデュース〜『夢のつづき公演』」· 문의처 かすみ草とステラ → 같은 그룹 기수별 공연. 별칭 행은 정본 base/category 상속.
4. **ON THE AIR — `星花すみれ` 졸업(2026-11-24) 정리**.
   - 멤버 공식 X @sena_ONTHEAIR https://x.com/sena_ONTHEAIR/status/2125339455951380638 · @hime_ONTHEAIR https://x.com/hime_ONTHEAIR/status/2125566465244057996 「公式から発表があったように、すみれちゃんが卒業することとなりました…7人体制となります」 · jpop-idol.live 2026-11-24 脱退・卒業 캘린더 · 2027-01-18 2nd ONEMAN LIVE『AIR AGE』 공식 TicketDive https://ticketdive.com/event/ONTHEAIR_AIRAGE 출연 7명(星花すみれ 없음). *(공식 @ONTHEAIR_info 원문 게시물 URL 은 실시간 검색으로 직접 찾지 못해 멤버 공식 X·티켓 출연진·DB 로 교차 확인.)*
   - 프로필: members/membersKo/memberProfiles 8→7 · `memberCount 7` · `bioJa 現在7人で活動中` · evidence 갱신.
   - 랭킹 `data/idol_member_followers.json` 재빌드(수집값 불변 · 星花すみれ 1명 제거): members 6,944→6,943 · collected 7,045→7,044 · totalMembers 8,077→8,076 · ratio 0.8722 유지 · membersUnderground 6,389→6,388 · ON THE AIR followersSum 20,171→19,129 · memberCount·countedMembers 7.
   - `data/idol_member_sns.json` 정합: members·x 6,944→6,943 · badges X 3,563→3,562 · instagram 2,956·tiktok 2,878 그대로 · rank 재매핑 · `member_sns_totals_report.json` sha256 갱신.
   - `data/follower_snapshots/` 무변경(비교 기준 2026-12-28 유지).

## 16:55 JST 후속 — 세나님 팀원 확인(1/2 11장) 공식 원문 재대조

9개 항목 모두 공식 원문(캐시 페이지)에서 직접 재확인해 팀원 확인값과 일치함을 확인했다.
- ① S.U.B TOKYO `アイドル放課後プロジェクト` — TIGET 550778 開場12:30/開演13:00予定 + RURU:MERRY 공식 TimeTree 🎤18:05-18:35 📸18:45-19:45 → 4장(`3a4d3b250d`·`0824004cc9`·`c0162144ae`·`06deb04329`)을 TIGET 카드 1장으로 통합, `CLOSE 19:45` (기존 15:00 종료 표시 수정).
- ② `アルテミスの翼 リリイベ` — TimeTree `15:40 開場 🎤16:00~16:20` → 시간 있는 카드 `portal-idol-ee898873d9` 1장(OPEN 15:40 / START 16:00), 빈 시간 중복 `portal-idol-54335966b3` 제거.
- ③ `ROOKEY♡ROOKEYS` — TicketDive `公演日時 2027/1/2(土) 開場時刻 11:00 / 開演時刻 11:30` → TicketDive 카드 `portal-tick-14ed196285` 1장, 제목 오타 `2026/1/2(土)` → `2027/1/2(土)`, 빈 시간 중복 `portal-idol-69390c5e24` 제거.
- ④ `新春！大感謝祭LIVE 2027！` — TIGET 549645 `OPEN 11:00／START 11:20` ✓.
- ⑤ `日本男児 vol.68` — LivePocket `danji68` `START 13:00 OPEN 12:30` ✓.
- ⑥ `first crush` 정기 공연 — TIGET 545324 `⏰開場12:45 / 開演13:05` ✓.
- ⑦ `SeedS` 첫 참배 — TIGET 551232 `時間：13:00 場所：JR原宿駅竹下通り口改札前 集合 参加費：無料` · 내용은 `SeedSと一緒に神社の列に並び参拝をしておみくじを引くだけのイベント・参拝後は特典会` → **일반 라이브가 아닌 팬 이벤트(初詣・参拝+특전회)**. 시각은 `집합 13:00 (JR하라주쿠역 다케시타구치 개찰구 앞) · 새해 참배+특전회` 로 표기(이벤트 자체는 유지).
- ⑧ `燃えこれ学園` 주최 공연 — 공식 TimeTree `開場17:25 開演18:20` ✓.
- ⑨ `津崎真希` 무료 공연 — TIGET 550689 `OPEN 21:15／START 21:25` (21:25-22:00 라이브 · 22:00-22:40 종연후물판) ✓.

결과: 1/2 카드 47장 · 빈 시각 **0건** (48건 중 1/2 11건 → 전부 해소).

## 기타

- free-live 단독 실행·결정성 테스트 드리프트 방지: `sync_idol_stay` 가 소스별 보강(캐시 가격 주입) **전** 포털 이벤트 사본으로 free-live 를 만들도록 고침(`free_live_portal_raw`). 이전에는 보강된 가격이 free-live HTML 에만 실려 체크인된 원본 JSON 으로 재현되지 않았다(`超無銭-お正月SP-` 1/7 사례).
- 새 테스트 `tests/test_oshiste_20270101_d1d3_time_autofill.py` (파서·적용·저장소·48건 결과·도쿄 후속 4건·보호/금지 출처).
- 기존 테스트 기대값 갱신: 랭킹 총원(8,076 · 6,943 · 7,044 · 6,388 · range 1,6944) · 라운드32 빈 팀 138 · 라운드30 신규 포털 오사카 빈 팀 3(七瀬美澪·めるきゅん·花園ひまり) HOLDS 추가(오사카 98.18% · 보호·미확인 제외 실질 100%).
