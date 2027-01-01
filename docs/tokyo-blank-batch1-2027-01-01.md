# 오시스테 도쿄 빈 팀 1차 배치 — 검증 기록 (2027-01-01)

도쿄 빈 idol 프로필 275팀 중, 공개 공식 출연 페이지·프로필 members 대조로 확인한 **115팀**을 반영했다(멤버명 별칭 27건 · 비아이돌 정정 88팀[artist 87 · character 1]).

- 도쿄 커버리지: **2,749/3,024 (90.91%, 빈 275) → 2,767/2,927 (94.53%, 빈 160)**
  - 별칭 27건 중 9건(いぎなり東北産 멤버 8 · 黎鮫ワナ)은 정본 base 상속(宮城·愛知)으로 도쿄 분모에서 빠지고 도쿄 밖 커버로 잡힌다 — 6fdf0086 별칭 행 base 상속 규칙 그대로.
- 전체(아이돌) 커버리지: **3,471/3,752 (92.51%) → 3,498/3,664 (95.47%)**, 빈 281 → 166 (actionable 164 · holdKids 2)
- 분모 정직 분리(규칙 25): 미확인은 분모 유지, 공개 공식 근거로 비아이돌 확정된 88팀만 artist/character 로 정정(전원 blank · 랭킹 팀·멤버명 겹침 0).
- 금지 출처(`idol-report.com` · `liveidol.blog`) 사용 0. 보호 3팀(`MADAMADA`·`YJC妹組`·`奈代るな`)·`Cocotte そら`(#js6)·오사카 보류 5팀 무변경.

## 1. 멤버명 별칭 27건 (정본 프로필 aliases + TEAM_ALIASES 동시 등록)

| 정본 | 별칭(멤버명) | 근거 |
| --- | --- | --- |
| `MixVeil` | `香久耶ゆね` · `成瀬ほの` · `島津凛々華` · `佐野麗奈` · `加藤玲菜` · `三好麗奈` · `涼掛凛` | TicketDive https://ticketdive.com/event/mixview03 'MixView vol.3' (2027-01-31 Spotify O-nest) 出演 MixVeil / 涼掛凛 / 佐野麗奈 / 三好麗奈 / 成瀬ほの / 加藤玲菜 / 島津凛々華 / 香久耶ゆね — 프로필 members 7명과 정확히 일치 |
| `セツナソウ` | `相楽栞里` · `苑田笑奈` · `結季れおな` · `音羽ひより` · `渋谷とあ` | TicketDive https://ticketdive.com/event/toa-0320 セツナフェス-渋谷とあ生誕祭- (2027-03-20 代々木ミューズホール) 出演 相楽栞里 / 渋谷とあ / 音羽ひより / 苑田笑奈 / 結季れおな · 12:30-13:15 セツナソウ — 프로필 members 일치 |
| `いぎなり東北産` | `橘花怜` · `葉月結菜` · `伊達花彩` · `北美梨寧` · `藤谷美海` · `桜ひなの` · `吉瀬真珠` · `安杜羽加` | Eventernote https://www.eventernote.com/events/506965 いぎなり東北産 3rdシングル「ガチ健気」リリースイベント (2027-02-06 都内某所) 出演 いぎなり東北産 + 律月ひかる·北美梨寧·葉月結菜·安杜羽加·吉瀬真珠·桜ひなの·藤谷美海·伊達花彩·橘花怜 — 프로필 members 9명과 정확히 일치 |
| `ATLEPY` | `石山莉々奈` · `那月仁美` · `桜色ここ` | TIGET https://tiget.net/events/550441 【GGぱーちぃ～新年会特別編～】(2027-01-03 ガイスト-ガジェットスタジオ) 出演者 ATLEPY / はづきちーぬめるてぃーぬ / 来栖れんり / 石山莉々奈 / 那月仁美 / 桜色ここ · 参加メンバー：ちーぬ、れんり、りり、ひとみ、ここ — 프로필 members 일치 |
| `Ma’Scar’Piece` | `甘崎結依梨` · `咲間なぎ` | Eventernote https://www.eventernote.com/events/494765 電音部 5th LIVE「5EED OF LIGHT」DAY2 (2027-02-21 TACHIKAWA STAGE GARDEN) 甘崎結依梨（明前 魅音役）· 咲間なぎ（松蔭 聖那役）· Ma’Scar’Piece from電音部 — 프로필 members 일치 |
| `ジエメイ` | `黎鮫ワナ` | 2027-01-14 表参道GROUND アイドル歌会2027 新春スペシャル 라인업 표기 '黎鮫ワナ'(idol_portal_events.json · detailUrl https://idolgenba.com/events/901cd7d3-8f63-4806-b0d1-7efc7e582300) · 프로필 members 일치(ジエメイ · 동명 후보 없음) |
| `アイオケ` | `根本流風` | Eventernote https://www.eventernote.com/events/499099 舞台『ガールズバンドクライ』(2027-03-21~28 サンシャイン劇場) キャスト '安和すばる役：根本流風（アイオケ）' — 프로필 members 일치(アイオケ) |

## 2. 비아이돌 정정 88팀 (artist 87 · character 1)

### ROUND31_SIDEM_SEIYUU_ARTIST — artist 35팀

2027-01-01 도쿄 빈 팀 1차 배치 — THE IDOLM@STER SideM PRODUCER MEETING ～AJewelholIc!!!～ DAY1/DAY2 (2027-03-13·14 京王アリーナTOKYO, Eventernote 492700/492701) 출연 35명. 공식 프랜차이즈 이벤트의 성우(声優) 캐스트로 아이돌 그룹·멤버가 아님 → artist. 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 · 전원 blank(미커버) → 분모만 −35 · artist+underground 금지 가드 준수(category 도 artist).

- `古畑恵介` · `矢野奨吾` · `中島ヨシキ` · `中田祐矢` · `伊東健人` · `伊瀬結陸` · `児玉卓也` · `千葉翔也` · `増元拓也` · `宮﨑雅也` · `寺島惇太` · `小松昌平` · `小林大紀` · `山谷祥生` · `榎木淳弥` · `比留間俊哉` · `永塚拓馬` · `永野由祐` · `汐谷文康` · `浦尾岳大` · `深町寿成` · `渡辺紘` · `濱健人` · `濱野大輝` · `熊谷健太郎` · `狩野翔` · `白井悠介` · `益山武明` · `神原大地` · `笠間淳` · `菊池勇成` · `野上翔` · `駒田航` · `高塚智人` · `バレッタ裕`

### ROUND31_SIDEM_FRANCHISE_CHARACTER — character 1팀

2027-01-01 도쿄 빈 팀 1차 배치 — アイドルマスターSideM 은 게임·미디어믹스 프랜차이즈(성우 유닛·캐릭터 콘텐츠) — 다른 아이돌마스터/アイカツ 프랜차이즈 행과 같은 기준으로 character(category null). 분모만 −1.

- `アイドルマスターSideM`

### ROUND31_GBC_STAGE_CAST_ARTIST — artist 16팀

2027-01-01 도쿄 빈 팀 1차 배치 — 舞台『ガールズバンドクライ』(2027-03-21~28 サンシャイン劇場, Eventernote 499099) 출연 캐스트 9명 + 애프터토크 게스트 7명(理名·夕莉·朱李·近藤玲奈·松岡美里·漆山ゆうき·宮白桃子 — 같은 페이지 기재). 무대 배우·성우·밴드 보컬 → artist. 랭킹 겹침 0 · 전원 blank → 분모만 −16.

- `七木奏音` · `高瀬くるみ` · `佐當友莉亜` · `十味` · `水野花梨` · `上野未愛` · `斎藤愛莉` · `生田輝` · `平田広明` · `理名` · `夕莉` · `朱李` · `近藤玲奈` · `松岡美里` · `漆山ゆうき` · `宮白桃子`

### ROUND31_AIKATSU_10TH_ARTIST — artist 6팀

2027-01-01 도쿄 빈 팀 1차 배치 — 「アイカツスターズ！10th Live Tour ～アイカツ☆ステップ！～」(2027-03-28 Shibuya LOVEZ, Eventernote 501975/501976) 출연 성우·아티스트. 애니메이션 프랜차이즈의 성우 캐스트·주제가 아티스트 유닛(AIKATSU☆STARS!) → artist. 분모만 −6.

- `藤城リエ` · `未来みき` · `松永あかね` · `木戸衣吹` · `逢来りん` · `AIKATSU☆STARS!`

### ROUND31_SEIYUU_EVENT_ARTIST — artist 12팀

2027-01-01 도쿄 빈 팀 1차 배치 — 성우 이벤트 출연 확인 → artist: 学園アイドルマスター『氷渡香名江 1st Single』リリース記念イベント (2027-03-06 アニメイト秋葉原, Eventernote 500469) 春咲暖 · TVアニメ『生徒会にも穴はある！』Blu-ray&DVDリリースイベント (2027-03-14, Eventernote 502792) 白石晴香·河野ひより · ALiCE Eyez All-Star Live 2027 WHITE DAY (2027-03-14 アニメイトシアター, LivePocket aliceeyez202703 · Marine Entertainment 声優ガールズユニット) 風間万裕子·紫月杏朱彩·田中那実 · タタラの唄姫 桜花妖錬20式部隊 単独ライブ 再結-SAIYUI- (2027-03-22 秋葉原P.A.R.M.S, Eventernote 505476 · 劇団飛行船) 河内美里·佐倉初·鶴見萌·安藤千伽奈·西葉瑞希·中﨑花音. 전원 blank · 랭킹 겹침 0 · 분모만 −12.

- `春咲暖` · `白石晴香` · `河野ひより` · `風間万裕子` · `紫月杏朱彩` · `田中那実` · `河内美里` · `佐倉初` · `鶴見萌` · `安藤千伽奈` · `西葉瑞希` · `中﨑花音`

### ROUND31_AGESTOCK_ARTIST — artist 3팀

2027-01-01 도쿄 빈 팀 1차 배치 — AGESTOCK2027 in 国立代々木競技場第一体育館 (2027-03-07, Eventernote 499543 · 공식 https://2027.agestock.jp/): 井上裕介(NON STYLE)=MC(お笑い芸人) · 岩田絵里奈=フリーアナウンサー MC · 中川紅葉=公式アンバサダー(공식 사이트 nakagawakureha.com 'Artist / Actress / Model') → artist. 분모만 −3.

- `井上裕介(NON STYLE)` · `岩田絵里奈` · `中川紅葉`

### ROUND31_MUSIC_ARTIST — artist 15팀

2027-01-01 도쿄 빈 팀 1차 배치 — 공개 공연 페이지·공식 사이트로 비아이돌 뮤지션·밴드·가수 확인 → artist: UVERworld (Eventernote 501883 LIVE HOUSE TOUR 2027 · uverworld.jp) · GENERATIONS from EXILE TRIBE (LDH dance&vocal group) · 三月のパンタシア (Eventernote 501047 ワンマンライブ 2027-03-27 Spotify O-EAST) · アイナ・ジ・エンド (タワーレコード渋谷 2027-02-23 · 元BiSH 솔로 가수) · 春ねむり (TIGET 544719 ワンマンライブ 2027-01-10 吉祥寺SHUFFLE · harunemuri.love) · オワリカラ (TicketDive owarikara_19 19年目のリクエストワンマンライブ 2027-03-13 下北沢CLUB Que) · NoGoD (TicketDive world-end-16 横浜BAYSIS 2MAN SHOW 2027-03-28) · 五條真由美 (Eventernote 506819 shibuya eggman アニソン 이벤트 · 아티스트) · 田中聖a.k.a.JOKER (idolgenba f7c17218 下北沢Flowers Loft 2027-01-10 · 元KAT-TUN 뮤지션) · ROLLY (TicketDive 新宿グラムシュタイン 2027-02-17 · 록 가수) · ロボット頭 (Eventernote 505292 ワンマンライブ 2027-03-22 渋谷La.mama '歌・アコーディオン') · 葡萄畑バンド (LivePocket ue4v_ 'Vineyard Band' · 밴드) · 片岡あづさ·片岡あづさ 他 (LivePocket pxpm6/p3v13 KATAOKA AZUSA BIRTHDAY LIVE 2027 2027-03-14 · EARLY WING 소속 성우·무대여배우·가수) · HACHI(RK Music) (Eventernote 505745 5th ALBUM『NOCTILICA』릴리스 이벤트 2027-03-23 · 가수). 전원 blank · 랭킹 겹침 0 · 분모만 −15.

- `UVERworld` · `GENERATIONS from EXILE TRIBE` · `三月のパンタシア` · `アイナ・ジ・エンド` · `春ねむり` · `オワリカラ` · `NoGoD` · `五條真由美` · `田中聖a.k.a.JOKER` · `ROLLY` · `ロボット頭` · `葡萄畑バンド` · `片岡あづさ` · `片岡あづさ 他` · `HACHI(RK Music)`

## 3. 규칙 29 — 무작위 10%% 표본 재검증 (12/115 = 10.4%%, seed 20270101)

| 팀 | 종류 | 원문 URL | 재확인 |
| --- | --- | --- | --- |
| `NoGoD` | artist | https://ticketdive.com/event/world-end-16 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `五條真由美` | artist | https://www.eventernote.com/events/506819 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `UVERworld` | artist | https://www.eventernote.com/events/501883 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `三月のパンタシア` | artist | https://www.eventernote.com/events/501047 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `上野未愛` | artist(무대 캐스트) | https://www.eventernote.com/events/499099 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `伊東健人` | artist(SideM 성우) | https://www.eventernote.com/events/492701 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `逢来りん` | artist(アイカツ 성우) | https://www.eventernote.com/events/501975 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `アイドルマスターSideM` | character | https://www.eventernote.com/events/492700 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `春咲暖` | artist(声優) | https://www.eventernote.com/events/500469 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `中﨑花音` | artist(劇団飛行船) | https://www.eventernote.com/events/505476 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `香久耶ゆね` | alias → MixVeil | https://ticketdive.com/event/mixview03 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |
| `春ねむり` | artist | https://tiget.net/events/544719 | 라이브 재취득 원문에 이름·이벤트명 일치 확인 |

- 표본 12건 **12/12 원문 재확인 일치**. 별칭 7그룹은 원문 URL 7곳을 전수 재취득해 멤버명·그룹명 표기 일치를 함께 확인했다(아래).
  - MixVeil 7명: TicketDive mixview03 ✓ · セツナソウ 5명: TicketDive toa-0320 ✓ · いぎなり東北産 8명: Eventernote 506965 ✓ · ATLEPY 3명: TIGET 550441 ✓ · Ma’Scar’Piece 2명: Eventernote 494765 ✓ · アイオケ 根本流風: Eventernote 499099 ✓
  - ジエメイ 黎鮫ワナ: 공개 페이지 HTML 본문에는 라인업이 보이지 않아 근거를 `idol_portal_events.json` 2027-01-14 表参道GROUND 라인업 표기 + 프로필 members 일치(동명 후보 없음)로 정정 기록했다.

## 4. 변경하지 않은 것

- 보호 3팀(`MADAMADA`·`YJC妹組(YJCダンススタジオ)`·`奈代るな(TNG撮影会)`) · `Cocotte そら`(#js6) · 오사카 보류 5팀(`Me:voyage`·`みう`·`みちゆ`·`りのん`·`カナちゃん🍑`) — 무변경(프로필·사진·개인 SNS 생성 0).
- `BLUE PRINCIPAL`(青山学院大学 공인 아이돌 커버댄스 서클) 2027-03-06 YOANI 단독공연 라인업 21명(さえ·すず 등)은 멤버 개인 특정·세대(8期生) 확인 불가 → 별칭/프로필 생성 보류(미확인 분모 유지).
- `大塚MEETS` 2027-03-20(메이드바 「今夜、葡萄畑で」 졸업 라이브 추정) 출연 개인명, `新宿HEIST` 2027-01-09 5인(まゆ·あむ·るる·みいな·もも), `BUZZ JAM -2027-` 개인명 등은 아이돌 활동 실체·공식 계정 미확인 → 보류.
- 남은 도쿄 빈 팀 **160팀** (대부분 eventCount 1~2 · 개인명·동명 다수 · 공식 출처 미확인).

