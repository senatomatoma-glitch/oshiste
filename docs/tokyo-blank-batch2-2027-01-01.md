# 오시스테 도쿄 빈 팀 2차 배치 — 검증 기록 (2027-01-01)

도쿄 빈 idol 프로필 160팀(1차 배치 잔여) 중, 공개 공식 출연·발매 페이지와 프로필 members 대조로 확인한 **27팀**을 반영했다(팀명·멤버명 별칭 2건 · 비아이돌 artist 정정 25팀).

- 도쿄 커버리지: **2,766/2,926 (94.53%, 빈 160) → 2,768/2,901 (95.42%, 빈 133)**
  - 분모 −25 = artist 정정 25팀이 도쿄 분모에서 빠짐 · 별칭 2건은 정본 base 상속(東京)으로 도쿄 분모 유지(covered +2).
- 전체(아이돌) 커버리지: **3,497/3,663 (95.47%, 빈 166) → 3,499/3,638 (96.18%, 빈 139 · actionable 137 · holdKids 2)**
- 분모 정직 분리(규칙 25): 미확인은 분모 유지, 공개 공식 근거로 비아이돌 확정된 25팀만 artist 로 정정(전원 blank · 랭킹 팀·멤버명 겹침 0 · artist 사진 0).
- 금지 출처(`idol-report.com` · `liveidol.blog`) 사용 0. 보호 3팀(`MADAMADA`·`YJC妹組`·`奈代るな`) · `Cocotte そら`(#js6) · 오사카 보류 5팀(`Me:voyage`·`みう`·`みちゆ`·`りのん`·`カナちゃん🍑`) 무변경.

> 기준선 메모: 브리프의 `2,767/2,927 94.53% · 3,498/3,664 95.47%`는 1차 배치 보고 시점 수치이고, 그 뒤 자동싱크로 1팀이 정리돼 HEAD(`de1b4a18`) 실측은 `2,766/2,926 · 3,497/3,663`(빈 160 · 166)이었다. 전/후는 모두 푸시 직전 HEAD 기준 실측으로 표기했다.

## 1. 별칭 2건 (정본 프로필 aliases + TEAM_ALIASES 동시 등록)

| 별칭(빈 팀) | 정본 | 근거 |
| --- | --- | --- |
| `ヒトノユメ-Hitonoyume-` | `ヒトノユメ` | 공식 lit.link https://lit.link/en/hitonoyume0402 제목 'ヒトノユメ-Hitonoyume-' · 멤버 5명(空音ふさ·彗羅なごみ·立花みか·鈴宮みり·萌結こゆ) 일치 · 2027-01-02 CHOTTO FES 新春 iDOL LIVE(渋谷ストリームホール) TIGET https://tiget.net/events/550327 라인업 표기 'ヒトノユメ'(idolgenba 표기 'ヒトノユメ-Hitonoyume-' 와 같은 공연) |
| `ダイバーサバイバー日向なつみ` | `ダイバーサバイバー` | TIGET https://tiget.net/events/543365 IDOL Pl@net ちゃんねる NEO #99 (2027-01-11 ワロップ放送局) 출연자 표기 '陽向なつみ（ダイバーサバイバー）' · 정본 프로필 members('陽向なつみ')·memberProfiles(xUrl natsumi_divivor) 일치(2026-12-30 별칭 陽向なつみ → ダイバーサバイバー 의 라인업 표기 변형) |

## 2. 비아이돌 정정 25팀 (artist 25 · character 0)

### ROUND32_GAME_MUSIC_ARTIST — artist 2팀

2027-01-01 도쿄 빈 팀 2차 배치 — 타워레코드渋谷 239380(2027-02-28 5F 「ロマンシング サガ3 デスティニーユナイテッド Original Soundtrack」 발매기념 토크&연주회 — 出演: 伊藤賢治（作曲家） · 演奏 伊藤賢治(キーボード)/土屋玲子(バイオリン)/森空青(ギター)) · SQUARE ENIX 공식 https://www.jp.square-enix.com/music/sem/page/saga_rs3r_ost/ (作曲家·伊藤賢治氏 프로듀스 게임 사운드트랙). 게임 음악(SQUARE ENIX)과 작곡가 → artist. 분모만 −2.

- `伊藤賢治` · `ロマンシング サガ3`

### ROUND32_METAL_FEST_ARTIST — artist 5팀

2027-01-01 도쿄 빈 팀 2차 배치 — TicketDive https://ticketdive.com/event/EhDinpqBGIJhytcluptR Noisy Music Festival VOL.ACT9 全世代メロディックメタルフェス(2027-03-21 下北沢LIVEHOLIC) — 상세 '全バンド40分ステージ' · 밴드 X @seventhson_jp · @aommetal · @Wolves_jpn · @TEAM_VRAIN · 주최자 X @takehiro0819('たけに変わりました。'). 메탈 밴드 4팀 + 주최자 → artist. 분모만 −5.

- `Seventh Son` · `The Art of Mankind` · `The Oath of the Wolves` · `VRAIN` · `たけに変わりました。（主催者）`

### ROUND32_MAIDBAR_VINEYARD_ARTIST — artist 8팀

2027-01-01 도쿄 빈 팀 2차 배치 — LivePocket https://livepocket.jp/e/ue4v_ 「葡萄畑＆ゆうかﾁｬﾝ卒業ライブ〜生まれ変わってもまたメイドになりたい〜」(2027-03-20 大塚MEETS · 販売元 今夜、葡萄畑で) — 공식 숍 https://budoumaid.base.shop/ 'メイドバー 今夜、葡萄畑で'(谷中) · maidcafe-guide https://maidcafe-guide.com/2026/06/26/maidcafe-guide-konyabudoubatakede-20260605/ 'ゆうかチャン=運営主' · 같은 라인업 `葡萄畑バンド` 는 1차 배치에서 artist 처리. 메이드바 캐스트 → artist(라운드30 Cafe Andante メイド `ぷかり`·`みりあ` 와 같은 기준). 분모만 −8.

- `ゆうかﾁｬﾝ` · `コユキ` · `ｷﾞｽｷﾞｽ` · `つくし` · `ねぎぽぽ` · `かのんちゃん` · `西嵜` · `らこ`
- 같은 라인업 `むい` 는 **보류**: 랭킹 멤버 きゅんﾀﾋに一生を!? `むい`(@ne_mui_mui_ · 6212) 와 동명 → 동일인 여부 미확인 → artist 정정하지 않고 분모 유지(규칙 25).

### ROUND32_SINGER_ARTIST — artist 3팀

2027-01-01 도쿄 빈 팀 2차 배치 — 싱어송라이터·가수 확인 → artist:
- `我生` — Eggs/GIGGS https://giggs.eggs.mu/artist/z06Rd1hGQpS8bG0krTf2Ug '我生 TOKYO' · buppan https://buppan.app/events/evergreen-4-loftheaven-2027-01-14 'J-POPシンガーソングライター' · LivePocket https://livepocket.jp/e/270114 evergreen vol.4(2027-01-14 LOFT HEAVEN · 小林柊矢·荒木一仁과 같은 싱어송라이터 라인).
- `音羽-otoha-` — 공식 https://otohaofficial.com/profiles 'シンガーソングライター' · ja.wikipedia '日本の女性シンガーソングライター(キューンミュージック)' · 타워레코드渋谷 238442 리스이벤트(2027-02-11).
- `LOCO` — TIGET https://tiget.net/events/542513 はぴふる×トリモチ 対バンライブ(2027-01-17 クラブドロシー) '江古田ゆかりのリアルシンガー VS バーチャルシンガー … 出演者全員が現地生歌唱' → 歌い手(가상 싱어 初音ミク artist 와 같은 기준).

### ROUND32_BAND_ARTIST — artist 2팀

2027-01-01 도쿄 빈 팀 2차 배치 — 공개 프로필·공연 페이지로 록 밴드 확인 → artist:
- `Have a Nice Day!` — ja.wikipedia '日本のロックバンド(ハバナイ)' · ASOBiZM https://asobizm.co.jp/artists/ · TicketDive https://ticketdive.com/event/DtW2703 RAY presents「Destroy the Wall」(2027-03-01 下北沢シャングリラ · RAY GROOVE SET 과 対バン).
- `MAMA.` — buppan https://buppan.app/artists/MAMA. 'ヴィジュアル系バンド' · TicketDive https://ticketdive.com/event/world-end-14 ギャロ十七周年祭-第捨肆夜-∞MAMA. WORLD'S END 2MAN SHOW(2027-03-05 池袋BlackHole).

### ROUND32_ENKA_ARTIST — artist 3팀

2027-01-01 도쿄 빈 팀 2차 배치 — 日本コロムビア「Neoこぶし」https://columbia.jp/artist-info/mochizukiluca/live/95108.html 電脳演歌祭 Vol.01〜こぶし足りてる？〜(2027-03-07 吉祥寺SHUFFLE) —
LIVE: 呼魂ひかり(AI演歌歌手) · 望月琉叶(演歌歌手 · 日本コロムビア公式 https://columbia.jp/mochizukiluca/ · Wikipedia) · ENKA GIRLS REVOLUTION / DJs: プロハンバーガー巨匠&サイバー凡人 · 御庭番(DJ) → 3팀 artist. TicketDive https://ticketdive.com/event/zlY0s22BH6n6u5N7zzaM 상세에도 'AI演歌歌手・呼魂ひかり、リアル演歌歌手・望月琉叶…' 기재.

- `呼魂ひかり` · `望月琉叶` · `御庭番`

### ROUND32_COMEDIAN_ARTIST — artist 1팀

2027-01-01 도쿄 빈 팀 2차 배치 — TIGET https://tiget.net/events/550687 芸人響の宣伝しまSHOWROOM＆Wallop放送局１月(2027-01-11 ワロップ放送局) 'お笑い芸人響とSHOWROOMERやクリエイター、アイドルが…' → お笑い芸人.

- `響`

### ROUND32_THEATRE_ARTIST — artist 1팀

2027-01-01 도쿄 빈 팀 2차 배치 — `中西彩乃`: 縁劇ユニット流星レトリック 공식 https://ryuseirhetoric.jimdofree.com/reading-live/ 朗読劇 공연 캐스트(2024·2025) · Eventernote https://www.eventernote.com/events/504344 星レト新年会2027(2027-01-17 アルネ543) 출연 → 무대·낭독극 배우(1차 배치 舞台 캐스트 artist 와 같은 기준). 분모만 −1.

## 3. 규칙 29 — 무작위 10% 표본 재검증 (3/27 = 11.1%, seed 20270101) + 전 27팀 라이브 재취득

| 팀 | 종류 | 원문 URL | 재확인 |
| --- | --- | --- | --- |
| `ダイバーサバイバー日向なつみ` | alias → ダイバーサバイバー | https://tiget.net/events/543365 | 라이브 재취득(200) 원문에 '陽向なつみ'·'ダイバーサバイバー' 일치 |
| `ヒトノユメ-Hitonoyume-` | alias → ヒトノユメ | https://lit.link/en/hitonoyume0402 · https://tiget.net/events/550327 | 라이브 재취득(200) 원문에 'ヒトノユメ-Hitonoyume-'·'ヒトノユメ' 일치 |
| `LOCO` | artist(가수) | https://tiget.net/events/542513 | 라이브 재취득(200) 원문에 'LOCO' 일치 |

- 표본 3건 **3/3 원문 재확인 일치**. 추가로 변경 27팀 전원의 근거 URL을 라이브 재취득해 **27/27 이름·이벤트명 일치** 확인(상세 `/workspace/work-tokyo-b2/sample10pct_verify.json`).
- 재취득 중 `buppan.app` 2건이 403 → `我生` 은 Eggs/GIGGS·LivePocket 270114, `MAMA.` 은 TicketDive `world-end-14` 로 교차 확인(buppan 근거는 보조 기록으로 유지).

## 4. 변경하지 않은 것 (보류·기록 — 남은 도쿄 빈 133팀)

- 보호 3팀(`MADAMADA`·`YJC妹組(YJCダンススタジオ)`·`奈代るな(TNG撮影会)`) · `Cocotte そら`(#js6) · 오사카 보류 5팀(`Me:voyage`·`みう`·`みちゆ`·`りのん`·`カナちゃん🍑`) — 무변경(프로필·사진·개인 SNS 생성 0).
- `むい`(大塚MEETS 葡萄畑 라인업) — 랭킹 멤버 きゅんﾀﾋに一生を!? `むい`(@ne_mui_mui_)와 동명 → artist 정정 보류(분모 유지).
- `BLUE PRINCIPAL` 3rd単独公演(2027-03-06 YOANI Live Station · LivePocket `ieq0e`) 출연 21명(さえ·すず·うい·くるたん·つき·なーたん·のあん·はなの·はるる·ほのぴ·まぁぴ·みかん·みりにゃ·めぐ·めろ·もあち·もしも·ゆうこ·るじゅ·ろん·るる) — 青山学院大学 공인 아이돌 커피댄스 서클 공식 lit.link(blueprincipal)로 21명 전원·세대 대조 불가 → 보류(1차 배치 판단 유지 · 분모 유지).
- SAY-LA 12th Anniversary LIVE(2027-01-08 池袋harevutai) 'SAY-LA **OG**' 5명(`白石りか`·`西野葵`·`吉永みいな`·`森咲のどか`·`七聖真祐`) — TicketDive 상세에 OG 표기, 현 SAY-LA 멤버 아님(정본 SAY-LA members 7명과 불일치) → 개인 공식 출처 없어 별칭/프로필 보류.
- `新宿HEIST` 初恋ぱてぃしえーる1周年記念LIVE(2027-01-09) 5명(`あむ`·`まゆ`·`るる`·`みいな`·`もも`) · `BUZZ LIVE 赤坂` もも生誕祭 3명(`ネネ`·`紗愛`·`めろん`) — 그룹 '初恋ぱてぃしえーる' 팀·프로필·공식 계정 미확인 → 보류.
- `西野ふうか`(ON THE AIR 2nd ONEMAN LIVE 2027-01-18 출연) — 株式会社SCOT 'てぃあどろっぷ！' 공식 멤버(SCOT 공식 사이트) · ON THE AIR 정본 members(8명 · 星花すみれ 포함)와 불일치 → ON THE AIR 별칭 아님 · 보류.
- `JJ(Def Class)` — Def Class(Hanabee · 6인 보이그룹 https://defclass.bitfan.id/) 멤버 JJ · 그룹 팀·프로필 미존재 → 보류.
- `いとうあいか`(アミューズLaLa♪ハッピーランド ワンマン 2027-01-10) — 공식 통판 110aika110.thebase.in · 그룹 X @110aika110 과 동일 핸들이나 멤버 명시 근거 없음 → 보류.
- `熊井友理奈`·`須藤茉麻`(Berryz工房 Special Live 2027 · 2027-03-21 ニューピアホール · Eventernote 500448/500449 · 夏焼雅 와 공연) — 元 Berryz工房 멤버 · Berryz工房 팀·프로필 미존재, 개인 공식 출처 미확인 → 보류.
- `由良朱合`(生誕祭2027 · 2027-03-20 東京カルチャーカルチャー) — 声優·DJ·グラビアアイドル(元STU48 · KAMPAI) → 아이돌 솔로 프로필로 볼 근거가 남아 있어 artist 정정 보류.
- `かすみ草とステラ２期生`·`３期生` — かすみ草とステラ(정본 프로필)의 2·3기 단독공연(2027-01-17 SHIBUYA RING) · 하위 유닛 멤버 특정 불가 → 별칭/프로필 보류.
- `RAIVEN歌舞伎町店`·`悪女時代東京支部`·`STORIES）`·`渡邉幸愛`(IDOL Pl@net ちゃんねる NEO #99) — グループ/지부/MC 표기로 실체·공식 출처 미확인 → 보류.
- `狂愛` 4명(`いと`·`ユニ`·`ルウ`·`アオト` · 2027-03-14 SHIBUYA DIVE 1st one-man live) — 株式会社KRFN 주최 · 그룹명·프로필 미확인 → 보류.
- `ぽてと`·`みこたん`(アストロジュエル vol.3 With Band) — 같은 라인업에 idol(小日向雨。·ツキマチ アス)과 artist(波音羊) 혼재 → 보류.
- `レイ：チェル`·`春希`(ジェットストリームアタックLV14) · `えつや`·`かなめ`·`ゆら`(NEXT STAGE Vol.3) · `BEE♾️RIZE`·`LOVEFANG`·`はやぴ`·`晴翔`(Challenge Fes vol.4) · `AI`·`HINA`·`Rina`(BUZZ JAM -2027- · SELENE b2) · `AKINO`·`ししょー`(赤坂ロマン) — 아이돌 이벤트 출연이나 공식 프로필·소속 근거 미확인 → 보류.
- `女性ＭＣ`·`ＳＨＯＷＲＯＯＭイベント上位`(ワロップ放送局 2027-01-11) — 팀 실체가 아닌 역할 표기(플레이스홀더 · `NON_TEAM_NAME_EXACT` 후보) → 미확인 분모 유지 · 다음 정리 후보로 기록.
- 남은 도쿄 빈 팀 **133팀** (목록: `/workspace/work-tokyo-b2/after_stats.json.blanktokyo` · 대부분 eventCount 1~2 · 개인명·동명 다수 · 공식 출처 미확인).
