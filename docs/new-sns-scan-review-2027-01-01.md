# 오시스테 신규 SNS 스캔(`new_sns_scan.json`) confirmed 388건 검수·병합 + 빈 프로필 잔여 마무리 — 2027-01-01

`data/targets/new_sns_scan.json` (`month 2027-01`, `status done`, `confirmed 388`)을 **전수 검수(388/388)** 해
팀 공식으로 확인된 **345건**만 `data/idol_team_profiles.json` `links` 빈칸에 병합하고, **43건**은 억지로 넣지 않고 보류 사유와 함께 기록했다.
잔여 빈 프로필 65팀 중 공식 1차 출처로 결론난 **2팀**(七瀬美澪 · 花園ひまり)만 최소 프로필을 신설했고 나머지 63팀은 안전 보류를 유지했다.
새로 병합된 링크 중 X 랭킹 팀의 YouTube 1팀·TikTok 61팀은 공개 HTML로 즉시 실측해 SNS 합계(`data/idol_sns_totals.json`)까지 리빌드했다.

## 0. 전/후 수치

| 항목 | 전 (3c30df9f 기준) | 후 |
| --- | --- | --- |
| 전체(아이돌) 프로필 커버리지 | 3,574/3,639 = **98.21%** (빈 65) | 3,576/3,639 = **98.27%** (빈 63 · actionable 61 · holdKids 2) |
| 도쿄 커버리지 | 2,841/2,897 = 98.07% (빈 56) | 2,841/2,897 = 98.07% (빈 56 · 변경 없음) |
| 그 외 지역 빈 팀 | 9 | 7 (七瀬美澪 · 花園ひまり 신설) |
| 프로필 수 | 2,597 | 2,599 (+2 최소 프로필) |
| 프로필 링크 보유 팀 (instagram/youtube/tiktok) | 976 / 1,675 / 916 | **1,102 / 1,682 / 1,074** |
| `new_sns_scan` confirmed 388건 | 0 병합 | **345 병합 · 43 보류** |
| SNS 합계 유효 팀 YouTube | 1,031 | **1,032** (+ソロ♨️るる 681명) |
| SNS 합계 유효 팀 TikTok | 634 | **695** (+61팀 실측) |
| SNS 합계 유효 팀 Instagram | 648 | 648 (변경 없음) |

### 플랫폼별 검수 결과

| 플랫폼 | confirmed | 병합 | 보류 |
| --- | ---: | ---: | ---: |
| X | 61 | 54 | 7 |
| Instagram | 139 | 126 | 13 |
| YouTube | 17 | 7 | 10 |
| TikTok | 171 | 158 | 13 |
| **합계** | **388** | **345** | **43** |

## 1. 검수 방법 (전수 388건 · 표본이 아니라 전원)

- 대상 388 URL + 소스 275 URL을 2027-01-01 19:15 JST경 **실제 HTTP GET**(표준 브라우저 UA · X는 `Twitterbot/1.0` · YouTube는 `hl=ja`)으로 다시 받아 대조했다.
- **소스 페이지 실재 확인**: 388/388 모두 살아 있는 소스 페이지(팀 공식 YouTube 설명/링크 · 공식 사이트 · 공식 링크 허브 · 공식 TikTok)에서 해당 URL이 추출됨 (`inSource 388/388`).
- **대상 계정 확인**:
  - YouTube: 채널 페이지 HTTP 200 · `channelTitle`/`channelId`/설명 대조(17/17 200).
  - TikTok: HTTP 200 + `__UNIVERSAL_DATA_FOR_REHYDRATION__` `uniqueId`(핸들 일치)·`nickname`·`signature` 대조(171/171 200, not-found 0).
  - X: `Twitterbot` UA HTTP 200 + `<title>` 표시명(@핸들) · `og:description` 바이오 대조(59 200 · 404 2).
  - Instagram: 2027-01-01 시점 공개 프로필이 로그인 벽(+브라우저 429)으로 열리지 않아, **공식 소스 페이지 실재 + 팀의 다른 공식 계정과 동일 핸들(80건) / 팀명 포함 핸들(15건) / 공식 소스에 공식 SNS로 명시(31건)** 기준으로 판정했다. 핸들·이름 대조가 안 되는 건은 보류.
- 모호·멤버 개인·소속사 공용·타 팀·공연 공용·팬 계정·404는 **병합하지 않고 보류**(아래 표). 금지 출처(`idol-report.com` · `liveidol.blog`) 사용 0.
- 보호 팀(`privacyNotice` · `hidePhotosAndMemberX` · `excludeFromRanking` · artist/character) 해당 confirmed 0건.

## 2. 보류 43건 — 사유

| 플랫폼 | 팀 | 후보 URL | 사유 코드 | 사유 |
| --- | --- | --- | --- | --- |
| x | `ACEes` | https://x.com/jr_official_X | `shared_agency_account` | ジュニア（STARTO）公式アカウント @jr_official_X — 다수 그룹 공용, 팀 전용 아님 |
| x | `Move Next Knot` | https://x.com/at_jam | `shared_event_account` | @JAM 시리즈 공식 계정 @at_jam — 페스티벌 공용 |
| x | `NiziIROぱれっと` | https://x.com/Nizi_Pal | `not_found_404` | X @Nizi_Pal 404 · 공식 YouTube 설명은 @Nizi_Pale_info 표기 |
| x | `なぎさ` | https://x.com/_Nagisa_Shibuya | `different_person` | 渋谷凪咲 개인 계정 @_Nagisa_Shibuya — 팀 なぎさ(2026 결성)와 다른 인물 |
| x | `モモカルテット` | https://x.com/momoca_asia | `member_personal` | 멤버 momoca 개인 계정 @momoca_asia (bio: 밴드 モモカルテット @momoquartet) |
| x | `村田寛奈` | https://x.com/lespros_hirona | `not_found_404` | X @lespros_hirona 404 |
| x | `창민 (동방신기)` | https://x.com/TVXQ | `group_account_not_member` | TVXQ! 그룹 공식 @TVXQ — 멤버 개인 계정 아님 |
| instagram | `6174` | https://www.instagram.com/whitecapsfc/ | `unrelated_source` | 소스 사이트 whitecapsfcyouth.com = 캐나다 Whitecaps FC Youth 축구 — 팀과 무관 |
| instagram | `ACEes` | https://www.instagram.com/jr_official_/ | `shared_agency_account` | ジュニア 공식 @jr_official_ — 다수 그룹 공용 |
| instagram | `Croire Grato-クログラ-` | https://www.instagram.com/ao_fac/ | `staff_account` | @ao_fac — 合同会社NDC PROJECT 제작·일러스트 스태프 계정 |
| instagram | `MaNaMaNa` | https://www.instagram.com/_hnyosm/ | `handle_name_unmatched` | @_hnyosm — MaNaMaNa·林奈緒美 어느 표기와도 핸들 대조 불가 (동일인 확인 근거 부족) |
| instagram | `Starlight Garden` | https://www.instagram.com/irotoridolly_unofficial/ | `other_unit` | @irotoridolly_unofficial — 다른 유닛 iROTORiDOLLY 계정, 소스도 이벤트 페이지 |
| instagram | `ウルトラめっちゃ凄く良いグループ` | https://www.instagram.com/tsuburayaprod/ | `unrelated_company` | @tsuburayaprod — 円谷プロ(울트라맨) 공식 계정 |
| instagram | `メリーミューズ` | https://www.instagram.com/joysound_pr/ | `corporate_account` | @joysound_pr — JOYSOUND 기업 공식 계정 |
| instagram | `大宮I☆DOLL` | https://www.instagram.com/canaa____/ | `member_personal` | @canaa____ — 멤버 九十九かんな 개인 추정 |
| instagram | `白瀬乃愛(政田桃子)` | https://www.instagram.com/noa_shirase/ | `already_used_by_other_team` | @noa_shirase — 다른 정본 팀 白瀬乃愛가 이미 사용 중(중복 링크) |
| instagram | `終音☆眠` | https://www.instagram.com/iveive._.cat/ | `handle_name_unmatched` | @iveive._.cat — 終音☆眠(owarinemin) 표기와 핸들·이름 대조 불가 |
| instagram | `羽生ゆか` | https://www.instagram.com/lyl_band/ | `band_account` | @lyl_band — 밴드 LYL 공식 계정(솔로 羽生ゆか 개인 공식 아님) |
| instagram | `茜紬うた` | https://www.instagram.com/gdl_ent/ | `agency_account` | @gdl_ent — 소속사 株式会社GDL entertainment 공용 |
| instagram | `藍色アステリズム` | https://www.instagram.com/kana._.hosoya/ | `member_personal` | @kana._.hosoya — 멤버 細谷要凪 개인 |
| youtube | `ACEes` | https://www.youtube.com/channel/UC1cHlPIE-kqiPvpyYz2O8rQ | `shared_agency_channel` | ジュニアCHANNEL — ジュニア 다수 그룹 공용 |
| youtube | `Flood Lyrics` | https://www.youtube.com/c/jubileejubilee | `shared_venue_channel` | AZTiC MUSIC — 라이브하우스 AZTiC 공용 채널(jubilee jubilee 등) |
| youtube | `LΛMBDA` | https://www.youtube.com/@official_GBB | `other_team` | Girls be bad 공식 채널(@official_GBB) — 타 팀 |
| youtube | `Move Next Knot` | https://www.youtube.com/user/atjamjamjam | `shared_event_channel` | あっとじゃむ(@JAM) 공용 채널 |
| youtube | `Starlight Garden` | https://www.youtube.com/channel/UCqFbtOAQ399Gk3hJz_CAGeg | `other_unit` | iROTORiDOLLY - トピック — 다른 유닛/자동 토픽 채널 |
| youtube | `micute` | https://www.youtube.com/@CRADLESHINESofficial | `other_team` | CRADLE SHINES official(@CRADLESHINESofficial) — 타 팀 |
| youtube | `僕と契約して狂依存してよ…` | https://www.youtube.com/@BOKURAIOFFICIALCHANNEL | `sister_unit_shared_channel` | 자매 유닛「僕と契約してライヴ信者になってよ。」공식 채널 — 狂依存은 공식 라이벌로 소개(공용) |
| youtube | `田中れいな` | https://www.youtube.com/user/LoVendorChannel | `band_channel_not_solo` | LoVendoЯ 밴드 공식 채널 — 솔로 田中れいな 공식 아님 |
| youtube | `花咲花奈` | https://www.youtube.com/@Sakura-ent | `agency_channel` | 株式会社SAKURA entertainment 소속사 공용 채널 |
| youtube | `鈴木萌花` | https://www.youtube.com/@STARDUSTpro_Inc | `agency_channel` | スターダストプロモーション 소속사 공용 채널 |
| tiktok | `ACEes` | https://www.tiktok.com/@jr_official_tiktok | `shared_agency_account` | ジュニア【公式】 공용 @jr_official_tiktok |
| tiktok | `CleeeaN` | https://www.tiktok.com/@ngy_clears | `not_found` | @ngy_clears statusCode 10221 (not found) |
| tiktok | `KimiTrial` | https://www.tiktok.com/@gachireal_ | `unofficial_sub_account` | @gachireal_ — bio가 공식 계정은 @KimiTrial 이라고 명시 |
| tiktok | `NCT WISH` | https://www.tiktok.com/@official_nct | `shared_group_account` | NCT 전체 공식 @official_nct (NCT WISH 전용 아님) |
| tiktok | `NaNoMoRaL` | https://www.tiktok.com/@amamiyamiku | `member_personal` | 멤버 雨宮未來 개인 계정 @amamiyamiku |
| tiktok | `Vip$` | https://www.tiktok.com/@ikedoku.428 | `not_found` | @ikedoku.428 statusCode 10221 (not found) |
| tiktok | `purette` | https://www.tiktok.com/@skyhono | `member_personal` | 멤버 月詠ほのか 개인 계정 @skyhono (bio가 @tukuyomihonoka 가리킴) |
| tiktok | `おねがい!!フルハウス研究生` | https://www.tiktok.com/@onegai_fullhouse | `parent_group_account` | 모체 그룹 お願い!!フルハウス 공식 @onegai_fullhouse — 研究生 전용 아님 |
| tiktok | `ソロ♨️るる` | https://www.tiktok.com/@mikakoponn | `different_activity_name` | 麻布美佳子(みかこぽん) 명의 계정 @mikakoponn — 활동명 ソロ♨️るる(そら♨️るる)와 불일치 |
| tiktok | `松井珠理奈` | https://www.tiktok.com/@matsui.jurina.offical | `not_found` | @matsui.jurina.offical statusCode 10221 (not found) |
| tiktok | `椿あやね` | https://www.tiktok.com/@ayane_amberrain | `not_found` | @ayane_amberrain statusCode 10221 (not found) |
| tiktok | `永遠のセツナ` | https://www.tiktok.com/@zin1207 | `fan_account` | @zin1207 — ミブ推し 카메라·팬 계정(bio 자칭), 공식 아님 |
| tiktok | `창민 (동방신기)` | https://www.tiktok.com/@tvxq_official | `group_account_not_member` | TVXQ! 그룹 공식 @tvxq_official |

주요 사유 묶음: 소속사·이벤트 공용 계정 6(ジュニア×4 · @JAM×2) · 멤버/개인 계정 7 · 그룹 공식(멤버 단위 아님) 4 · 타 팀·타 유닛·밴드·기업·스태프 계정 11 · 404/not found 7 · 팬·비공식·서브 2 · 활동명 불일치/동일인 미확인 3 · 중복 링크 1 · 기타 2.

## 3. 병합 345건 요약

| 플랫폼 | 병합 | 주요 근거 |
| --- | ---: | --- |
| X | 54 | X 200 표시명 이름 일치 51 · 토큰 일치 3 · 공식 소스 링크 54/54 |
| Instagram | 126 | 공식 소스 기재 + 다른 공식 계정과 동일 핸들 80 · 팀명 포함 핸들 15 · 솔로/개인 공식 사이트 명시 31 |
| YouTube | 7 | `channelTitle` 일치 또는 공식 링크 허브/공식 사이트 명시 — Untitle · やっぱりまかろん。 · ソロ♨️るる · 小日向雨。 · 恋情アークライト · 永久のLovin'Struck（とこらび） · 美広まりな |
| TikTok | 158 | `nickname` 팀명·토큰 일치 132 · `signature`/핸들 일치 16 · 공식 사이트/YouTube 명시 10 |

### 병합한 팀·링크 (345건)

- `1NE-G` — x: https://x.com/1neg_official · instagram: https://www.instagram.com/1neg.official/ · tiktok: https://www.tiktok.com/@1neg_official
- `2xFE` — tiktok: https://www.tiktok.com/@2xfe_official
- `365°` — tiktok: https://www.tiktok.com/@365official_
- `3markets[ ]` — x: https://x.com/3markets · instagram: https://www.instagram.com/3markets_/ · tiktok: https://www.tiktok.com/@3markets
- `A'z LAND` — x: https://x.com/AzLAND_jp · tiktok: https://www.tiktok.com/@azland_jp
- `A.C.E SQUAD` — instagram: https://www.instagram.com/a.c.e_squad_official/ · tiktok: https://www.tiktok.com/@a.c.e.squad.official
- `AKMU (악뮤)` — tiktok: https://www.tiktok.com/@akmu
- `ALL IN` — x: https://x.com/ALLIN_JPN · instagram: https://www.instagram.com/allin_info/ · tiktok: https://www.tiktok.com/@allin_jpn
- `ANOSORA` — tiktok: https://www.tiktok.com/@anosora.official
- `ASH FRAST` — instagram: https://www.instagram.com/ayaka_aizawa/
- `Ac!u Gromov` — instagram: https://www.instagram.com/aciu_gromov/ · tiktok: https://www.tiktok.com/@aciugromov
- `Ainsel` — x: https://x.com/Ainsel_idol
- `ArcanaCharm` — tiktok: https://www.tiktok.com/@arcanacharm
- `ArmaElla` — tiktok: https://www.tiktok.com/@armaella_official
- `BLANC PEARL` — x: https://x.com/blancpearl_jpn · instagram: https://www.instagram.com/blancpearl_info/ · tiktok: https://www.tiktok.com/@blancpearl0617
- `Brave Mental Orchestra` — tiktok: https://www.tiktok.com/@live_bmo
- `CAL&RES` — tiktok: https://www.tiktok.com/@calres_official
- `CHAWCHAW` — x: https://x.com/ChawChaw5050 · instagram: https://www.instagram.com/chawchaw5050/
- `CHEMICAL X` — tiktok: https://www.tiktok.com/@chemicalx_idol
- `CHICKEN BLOW THE IDOL` — instagram: https://www.instagram.com/chicken_blow_the_idol/
- `CLASS SEVEN` — instagram: https://www.instagram.com/c_7_official/ · tiktok: https://www.tiktok.com/@c_7_official
- `COX2` — instagram: https://www.instagram.com/cox2_official/ · tiktok: https://www.tiktok.com/@cox2_official
- `CYNHN` — tiktok: https://www.tiktok.com/@cynhn_ds
- `Chao’s Mall` — instagram: https://www.instagram.com/chaos_mall/ · tiktok: https://www.tiktok.com/@chaos_mall
- `Coloration` — tiktok: https://www.tiktok.com/@coloration_n
- `Cult of ənigma` — instagram: https://www.instagram.com/c_enigma_info/
- `Days,near LAND` — instagram: https://www.instagram.com/daysnearland/
- `Disconnect Cendrillon` — instagram: https://www.instagram.com/zakist_m/ · tiktok: https://www.tiktok.com/@zakist_m
- `Dorothy Little Happy` — instagram: https://www.instagram.com/dorothy_little_happy/
- `ELVA` — instagram: https://www.instagram.com/elva_staff/
- `EMOE` — instagram: https://www.instagram.com/info.emoe/
- `ENHYPEN` — tiktok: https://www.tiktok.com/@enhypen
- `EcruRare` — tiktok: https://www.tiktok.com/@ecrurare
- `FULIT BOX` — tiktok: https://www.tiktok.com/@fulitbox
- `FULL HOUSE PROJECT` — instagram: https://www.instagram.com/fullhouse_info/
- `GAROCKTOKYO` — instagram: https://www.instagram.com/garocktokyo/
- `HUSH HUSH` — x: https://x.com/HUSHHUSHU · instagram: https://www.instagram.com/hushhush_00oo/
- `I'Rink` — tiktok: https://www.tiktok.com/@irink_official
- `IS:SUE` — tiktok: https://www.tiktok.com/@issue_is_coming
- `JAM HEADS` — instagram: https://www.instagram.com/jamheads.official/ · tiktok: https://www.tiktok.com/@jamheads
- `LAST PiECE` — tiktok: https://www.tiktok.com/@lastpiece_0313
- `LUMiRiSE` — instagram: https://www.instagram.com/_lumirise_official/
- `LandScape` — x: https://x.com/LandScape_idol · instagram: https://www.instagram.com/landscape_bmp/ · tiktok: https://www.tiktok.com/@landscape_idol
- `Li-V-RAVE` — instagram: https://www.instagram.com/minori_h1017/
- `LiPAINT` — x: https://x.com/lipaint0215
- `Lienel` — x: https://x.com/Lienel_official
- `LinQ` — instagram: https://www.instagram.com/linq__official/
- `LumiDay` — tiktok: https://www.tiktok.com/@lumiday2025
- `Lunatoi'l` — x: https://x.com/lunatoi_l
- `MAGIC OF LiFE` — x: https://x.com/MAGICOFLiFE_JP
- `MANATY` — instagram: https://www.instagram.com/aishu_manaty/
- `ME:I` — instagram: https://www.instagram.com/official_me_i_/ · tiktok: https://www.tiktok.com/@official_me_i_
- `Magi` — instagram: https://www.instagram.com/magi2026_official/
- `Mashiro Yukiya` — instagram: https://www.instagram.com/yukiya__0101/ · tiktok: https://www.tiktok.com/@usagi_white_y
- `MeltiaDoll` — tiktok: https://www.tiktok.com/@meltia_doll
- `Misty Syrena` — instagram: https://www.instagram.com/mistysyrena/ · tiktok: https://www.tiktok.com/@mistysyrena
- `NEW♡ME (大阪経済大学)` — instagram: https://www.instagram.com/newme_info/
- `NEYM` — instagram: https://www.instagram.com/neym__official/ · tiktok: https://www.tiktok.com/@neym_official_tiktok
- `Next:GEM!` — instagram: https://www.instagram.com/nextgem1105/ · tiktok: https://www.tiktok.com/@nextgem1105
- `OCTPATH` — tiktok: https://www.tiktok.com/@octpath
- `P1QUE` — instagram: https://www.instagram.com/p1que.info/ · tiktok: https://www.tiktok.com/@p1que.info
- `PEDIOPHOBIA` — tiktok: https://www.tiktok.com/@pediophobia_official
- `PIAGRIM` — tiktok: https://www.tiktok.com/@piagrim_o
- `PIGMONZ` — tiktok: https://www.tiktok.com/@pigmonz_idol
- `PPPR!!-ピポパロ-` — instagram: https://www.instagram.com/pppr.official/
- `RE:MODE` — instagram: https://www.instagram.com/remode_info/ · tiktok: https://www.tiktok.com/@remode_info
- `REBUILD-ONE` — x: https://x.com/rb1_official_
- `ROIROM` — tiktok: https://www.tiktok.com/@roirom_official
- `Remi Belle` — x: https://x.com/remibelle_info · instagram: https://www.instagram.com/remibelle_info/ · tiktok: https://www.tiktok.com/@remibelle_info
- `RoLuANGEL` — instagram: https://www.instagram.com/rolu_angel/ · tiktok: https://www.tiktok.com/@roluangel
- `SAWAGE` — instagram: https://www.instagram.com/sawage_1203/ · tiktok: https://www.tiktok.com/@sawage_official
- `SEAF` — x: https://x.com/seaf202306
- `SF9` — tiktok: https://www.tiktok.com/@sf9official
- `SITUASION` — tiktok: https://www.tiktok.com/@situasion
- `SUTEBO` — x: https://x.com/step_up_boys
- `SUZUNE` — instagram: https://www.instagram.com/suzune0110/ · tiktok: https://www.tiktok.com/@suzune_da4
- `Seven Deuce` — instagram: https://www.instagram.com/seven_deuce_official/ · tiktok: https://www.tiktok.com/@seven_deuce_official
- `Since Chou周自從` — instagram: https://www.instagram.com/sincechou/
- `Slimy Morning` — tiktok: https://www.tiktok.com/@slimymorning
- `SugarNote` — tiktok: https://www.tiktok.com/@sugarnote_officia
- `THE+BETH` — x: https://x.com/THE_BETH_JP · instagram: https://www.instagram.com/thebeth_1129/
- `TYRIZ.` — tiktok: https://www.tiktok.com/@tyriz.official
- `Tiara Palette` — tiktok: https://www.tiktok.com/@tiara_palette
- `UNBS` — tiktok: https://www.tiktok.com/@unbs_official
- `Untitle` — instagram: https://www.instagram.com/untitle_info/ · youtube: https://www.youtube.com/@Un.title_official · tiktok: https://www.tiktok.com/@untitle_official
- `VELLE.J` — x: https://x.com/vellej_official · instagram: https://www.instagram.com/velle.j_official/
- `Vip$` — instagram: https://www.instagram.com/vip_s_info/
- `WAIWAI Boy's` — instagram: https://www.instagram.com/waiwai_boys/
- `WASURENA` — tiktok: https://www.tiktok.com/@wasurena_official
- `WITHDOM` — x: https://x.com/withdom_ · instagram: https://www.instagram.com/withdom_/
- `Yo2La` — instagram: https://www.instagram.com/yo2la_official/ · tiktok: https://www.tiktok.com/@yo2la_official
- `aespa` — tiktok: https://www.tiktok.com/@aespa_official
- `chocolat d'ange` — tiktok: https://www.tiktok.com/@chocolat__official
- `i Moon` — instagram: https://www.instagram.com/medicalconcierge_imoon/ · tiktok: https://www.tiktok.com/@medicalconcierge_imoon
- `iCO` — x: https://x.com/icoico_official · instagram: https://www.instagram.com/icoico.music/ · tiktok: https://www.tiktok.com/@icoico.music
- `iKON` — tiktok: https://www.tiktok.com/@ikon_tiktok
- `iLOUZ` — tiktok: https://www.tiktok.com/@ilouz_official
- `iMiN!` — tiktok: https://www.tiktok.com/@imin_official
- `icontinew` — instagram: https://www.instagram.com/icontinew/ · tiktok: https://www.tiktok.com/@icontinew_jp
- `ripple link` — tiktok: https://www.tiktok.com/@ripple_link
- `♮リアスクライブ` — tiktok: https://www.tiktok.com/@reascribe
- `いちか(ピュアフル撮影会)` — instagram: https://www.instagram.com/0801_ichik/
- `うゆさきな` — tiktok: https://www.tiktok.com/@uyu_sakina
- `えのぐ` — instagram: https://www.instagram.com/enogu_vr_idol/ · tiktok: https://www.tiktok.com/@enogu_vr_idol
- `えんどあ。` — x: https://x.com/endoa_ · instagram: https://www.instagram.com/endoa__/
- `しらい` — x: https://x.com/she_is_lie · instagram: https://www.instagram.com/she_is_lie/ · tiktok: https://www.tiktok.com/@she__is__lie
- `しろくまいんど` — tiktok: https://www.tiktok.com/@shirokumind
- `すいーとふりる` — tiktok: https://www.tiktok.com/@sweet_frill
- `たとえばカワウソ34` — instagram: https://www.instagram.com/tatokawa_zeyo/ · tiktok: https://www.tiktok.com/@tatoebakawauso34
- `だてぃが` — x: https://x.com/DATEIGA_ · instagram: https://www.instagram.com/dateiga/ · tiktok: https://www.tiktok.com/@dirtygirl_0426
- `でか美ちゃん` — x: https://x.com/paipaidekami · instagram: https://www.instagram.com/paipaidekami/
- `とわる` — tiktok: https://www.tiktok.com/@towaru_idol
- `なみだ色の消しごむ` — tiktok: https://www.tiktok.com/@kwsk_nmks
- `にちようびのきしかいせい` — instagram: https://www.instagram.com/sunsayrevivag_/
- `にょロボてぃくす` — instagram: https://www.instagram.com/nyorobotics/
- `ふぁんたす！` — tiktok: https://www.tiktok.com/@fantas_idol
- `まちだガールズ・クワイア` — tiktok: https://www.tiktok.com/@mgc_office
- `めいどinみんな！` — tiktok: https://www.tiktok.com/@meimii_official
- `めろでぃーぷれいす` — tiktok: https://www.tiktok.com/@melody.place_official
- `ももちもも` — x: https://x.com/mmcmm01 · instagram: https://www.instagram.com/mmcmm01/ · tiktok: https://www.tiktok.com/@mmcmm01
- `ももねこっ` — instagram: https://www.instagram.com/momonekoidol/ · tiktok: https://www.tiktok.com/@momonekoidol
- `やっぱりまかろん。 (同志社大学)` — youtube: https://www.youtube.com/channel/UCMs60PgxKR5YZxX68CqmCRA
- `りりり工房` — instagram: https://www.instagram.com/ryutan_reiwa/
- `るなっち☆ほし` — instagram: https://www.instagram.com/runaporitan/ · tiktok: https://www.tiktok.com/@runaporitan0610
- `アイドルカレッジ` — tiktok: https://www.tiktok.com/@ic_idolcollege
- `アキストゼネコ` — tiktok: https://www.tiktok.com/@akistozeneco
- `アクリム` — tiktok: https://www.tiktok.com/@fuan_u_u
- `アザミ` — x: https://x.com/azamissw · instagram: https://www.instagram.com/4_z_4_m_1/ · tiktok: https://www.tiktok.com/@azamissw
- `アニノマス` — x: https://x.com/ani_mas1123
- `ウメコマチ` — tiktok: https://www.tiktok.com/@umekomachi_official
- `クレフィー` — x: https://x.com/crefy_official · instagram: https://www.instagram.com/crefy_official/ · tiktok: https://www.tiktok.com/@crefy_official
- `クロノ★ジェネシス` — x: https://x.com/chronogenesis91 · instagram: https://www.instagram.com/chrono.genesis_official/ · tiktok: https://www.tiktok.com/@chrono.genesis_official
- `シープロイド` — x: https://x.com/SHEEP_LROYD · instagram: https://www.instagram.com/sheep_lroyd/
- `スイモアマイモン！` — tiktok: https://www.tiktok.com/@suiama_idol
- `ステミレイツ` — instagram: https://www.instagram.com/stmltytband/
- `センチメンタル喫茶` — instagram: https://www.instagram.com/sentimental_kissa/
- `ソロ♨️るる` — youtube: https://www.youtube.com/@lulu_onnsen
- `タイトル未定` — tiktok: https://www.tiktok.com/@titlemitei
- `チキータ` — instagram: https://www.instagram.com/charandojapan/
- `ツキナミ` — tiktok: https://www.tiktok.com/@tknm_official
- `テンゴクカルテ` — instagram: https://www.instagram.com/tengoku_info/ · tiktok: https://www.tiktok.com/@tengoku_info
- `トラケミスト` — x: https://x.com/trcm_official · tiktok: https://www.tiktok.com/@trachemist_official
- `ハルカエコー` — tiktok: https://www.tiktok.com/@harukaecho
- `ハルニシオン` — instagram: https://www.instagram.com/info_hns/
- `パイナップルクラブ` — instagram: https://www.instagram.com/pinec_official/
- `パピプペポは難しい` — tiktok: https://www.tiktok.com/@ppppphm_official
- `パラレルサイダー` — instagram: https://www.instagram.com/parallel_cider/
- `ピンク・レディー` — x: https://x.com/PinkLady_VICTOR · instagram: https://www.instagram.com/pinklady_victor/ · tiktok: https://www.tiktok.com/@pinklady_victor
- `フマル` — tiktok: https://www.tiktok.com/@fumaric287
- `プリュイの方程式` — tiktok: https://www.tiktok.com/@pluishiki_official
- `ベロティカ` — instagram: https://www.instagram.com/verotica_info/
- `メイビスレーヌ` — instagram: https://www.instagram.com/mavisreine_offi/
- `ユメカウツツカ` — x: https://x.com/info_yumeutsu · tiktok: https://www.tiktok.com/@yumeutsu_0308
- `ラストシーン` — tiktok: https://www.tiktok.com/@lastscene_idol
- `ラムネ商店街` — instagram: https://www.instagram.com/info_ramuket/ · tiktok: https://www.tiktok.com/@info_ramuket
- `リボンのないぷれぜんと` — tiktok: https://www.tiktok.com/@ribonai_idol
- `一条ゆう` — instagram: https://www.instagram.com/yuuichijo/ · tiktok: https://www.tiktok.com/@yuuichijo
- `上枝恵美加` — tiktok: https://www.tiktok.com/@emikakamieda
- `久代梨奈` — instagram: https://www.instagram.com/rina.kushiro_official/
- `伊藤千由李` — x: https://x.com/Chiyuri_ito · instagram: https://www.instagram.com/chiyuri_ito_official/ · tiktok: https://www.tiktok.com/@ito__chiyuri
- `兎月來夢` — instagram: https://www.instagram.com/ramune_idol_7/
- `初音ミク` — instagram: https://www.instagram.com/cfm_miku_official/ · tiktok: https://www.tiktok.com/@hatsunemiku0831
- `別所あみか` — instagram: https://www.instagram.com/amikatanngram/
- `加藤結` — tiktok: https://www.tiktok.com/@ka10san_0717
- `古川未鈴` — instagram: https://www.instagram.com/furukawamirin/
- `叶望立夏` — tiktok: https://www.tiktok.com/@kanonricca
- `名称非公開` — tiktok: https://www.tiktok.com/@meishohiokai
- `吏科帆純` — instagram: https://www.instagram.com/_hozri_/ · tiktok: https://www.tiktok.com/@saba_tabetai
- `君色パティシエ` — tiktok: https://www.tiktok.com/@kmpt_official_
- `嘘吐Grimms。` — instagram: https://www.instagram.com/usogri_official/ · tiktok: https://www.tiktok.com/@usogri
- `土萌まりな` — instagram: https://www.instagram.com/10moe15marina/
- `夏焼雅` — x: https://x.com/miyaaa0825pink
- `夜明けの一番星` — tiktok: https://www.tiktok.com/@hokago_star
- `夜明けの女神` — tiktok: https://www.tiktok.com/@memolan_yoake
- `大福あん` — instagram: https://www.instagram.com/daifuku.ann/
- `大鈴グミ` — instagram: https://www.instagram.com/gumitanman/ · tiktok: https://www.tiktok.com/@gumitanman
- `天下統一やまおかりりこ` — instagram: https://www.instagram.com/riri_1o7/ · tiktok: https://www.tiktok.com/@riri_1o7
- `室田瑞希` — instagram: https://www.instagram.com/mizuki.murota.official/
- `宮本佳林` — x: https://x.com/karin__miyamoto · tiktok: https://www.tiktok.com/@karin_miyamoto
- `寺嶋由芙` — instagram: https://www.instagram.com/yufu_terashima/ · tiktok: https://www.tiktok.com/@yufu_terashima
- `寿々木はるか` — instagram: https://www.instagram.com/happyharu04_26/
- `小日向雨。` — youtube: https://www.youtube.com/@pm0000
- `小関舞` — x: https://x.com/ozeki_mai
- `尾崎礼香` — instagram: https://www.instagram.com/reikaya66/
- `山田菜々` — instagram: https://www.instagram.com/tannana.yamada/
- `山﨑夢羽` — x: https://x.com/yuhane_official · instagram: https://www.instagram.com/_yuhane1105_/ · tiktok: https://www.tiktok.com/@yamazaki_yuhane
- `恋情アークライト` — youtube: https://www.youtube.com/channel/UCLN9xEImWudzlAROvbKYyig
- `戦国抵抗軍` — tiktok: https://www.tiktok.com/@senresi_official
- `戦闘力、たったの3。` — tiktok: https://www.tiktok.com/@sento3_idol
- `手羽先センセーション` — tiktok: https://www.tiktok.com/@tebasen
- `折れないしっぽ` — tiktok: https://www.tiktok.com/@orenai_shippo
- `折原伊桜` — instagram: https://www.instagram.com/io_orihara/
- `日乃まそら` — x: https://x.com/msrir512 · instagram: https://www.instagram.com/msrir512/ · tiktok: https://www.tiktok.com/@msrir512
- `日向奈央` — x: https://x.com/hinao_23ku
- `日川茉伊子` — instagram: https://www.instagram.com/hikawa_maiko/
- `星名美怜` — x: https://x.com/mirei_hoshi7
- `月追う彼方` — tiktok: https://www.tiktok.com/@tsukiou_kanata
- `松井珠理奈` — instagram: https://www.instagram.com/jurinamatsui3/
- `松永天馬` — instagram: https://www.instagram.com/temmaclub/ · tiktok: https://www.tiktok.com/@urbangarde
- `桜木美緒` — instagram: https://www.instagram.com/_iammio__/ · tiktok: https://www.tiktok.com/@hokkegasuki
- `桜花こりす` — x: https://x.com/sb_korisu
- `桜音みゆぃ♪` — instagram: https://www.instagram.com/ounemiyui/
- `気まぐれモンスター` — tiktok: https://www.tiktok.com/@kimaguremonster
- `永久のLovin'Struck（とこらび）` — x: https://x.com/LovinStruck · instagram: https://www.instagram.com/tocolovi_official/ · youtube: https://www.youtube.com/channel/UCQB6G56qoIMhhBOPSD4l7bA · tiktok: https://www.tiktok.com/@tocolovi_official
- `清麗使命女子` — instagram: https://www.instagram.com/seirei_shimei/ · tiktok: https://www.tiktok.com/@211idol
- `燦楽景` — x: https://x.com/sunkakke_info
- `特撮Boyz` — instagram: https://www.instagram.com/tokusatsuboyz/
- `甘酸っぱいリズム` — instagram: https://www.instagram.com/amarizuofficial/
- `由良ゆら` — tiktok: https://www.tiktok.com/@yura_yura0004
- `畑美紗起` — x: https://x.com/misaki_hata · instagram: https://www.instagram.com/miiicha_0327/ · tiktok: https://www.tiktok.com/@hata_misaki
- `白瀬乃愛(政田桃子)` — tiktok: https://www.tiktok.com/@noa.shirase
- `石塚朱莉` — tiktok: https://www.tiktok.com/@macha_cookie_girl
- `石川夏海` — instagram: https://www.instagram.com/iskw_ntm/ · tiktok: https://www.tiktok.com/@natsumikn_kn
- `石川彩楓` — instagram: https://www.instagram.com/ayaka_ishikawa72/
- `空想と妄想とキミの恋した世界。` — instagram: https://www.instagram.com/info_theworldxxi/
- `篠原望` — instagram: https://www.instagram.com/nozomi_920/ · tiktok: https://www.tiktok.com/@nozomi_920
- `篠崎彩奈` — x: https://x.com/ayana18_48 · tiktok: https://www.tiktok.com/@ayana_0108
- `紫桜倖那` — tiktok: https://www.tiktok.com/@siou0103
- `絵恋ちゃん` — instagram: https://www.instagram.com/aiueren125/
- `美広まりな` — youtube: https://www.youtube.com/user/mihiromarinachannel
- `虜なるプレリュード` — tiktok: https://www.tiktok.com/@toriko_staff
- `西村歩乃果` — instagram: https://www.instagram.com/honoka.n28/ · tiktok: https://www.tiktok.com/@honnchan
- `西門志織` — x: https://x.com/xyz__shiori · instagram: https://www.instagram.com/xyz__shiori/ · tiktok: https://www.tiktok.com/@xyz__shiori
- `親不孝Dolls` — tiktok: https://www.tiktok.com/@oyafukodolls
- `透明な栞` — tiktok: https://www.tiktok.com/@toumei_shiori
- `逢沢みゆ` — tiktok: https://www.tiktok.com/@miyu_aizawa
- `遊幻` — x: https://x.com/yugen_interface · instagram: https://www.instagram.com/yugen_interface1/ · tiktok: https://www.tiktok.com/@yugen_interface2
- `遊飛ノドカ` — x: https://x.com/nodocompany · instagram: https://www.instagram.com/nodocompany/ · tiktok: https://www.tiktok.com/@nodocompany
- `鈴木あんず` — x: https://x.com/anzu15_225
- `鈴木萌花` — instagram: https://www.instagram.com/moeka_suzuki_/
- `電脳ヒメカ` — tiktok: https://www.tiktok.com/@dennou_himeca
- `青春のフロンティア` — instagram: https://www.instagram.com/funnyepoch/
- `鮮血A子ちゃん` — x: https://x.com/senketsu37564
- `鹿目凛（ぺろりん先生）` — instagram: https://www.instagram.com/kaname_rin/ · tiktok: https://www.tiktok.com/@perorin0921
- `나니와단시 (なにわ男子)` — x: https://x.com/728_Storm
- `스트레이 키즈` — tiktok: https://www.tiktok.com/@jypestraykids
- `아이브` — tiktok: https://www.tiktok.com/@ive.official
- `제로베이스원` — tiktok: https://www.tiktok.com/@zb1_official
- `히나타자카46 (日向坂46)` — x: https://x.com/hinatazaka46 · instagram: https://www.instagram.com/hinatazaka46/ · tiktok: https://www.tiktok.com/@hinatazakanews
- `＋tic color` — instagram: https://www.instagram.com/hoshina_miku/ · tiktok: https://www.tiktok.com/@hoshina_miku
- `Ｏ₂` — tiktok: https://www.tiktok.com/@idol.o2

## 4. 병합 후 즉시 실측 + SNS 합계 리빌드

- 병합된 YouTube 7건 중 X 랭킹 팀 1(ソロ♨️るる): `@lulu_onnsen` 공개 HTML `ytInitialData` 실측 **681명** → `data/sns_sources/result_python_newsns_yt_2027-01-01.json` 신설 배치 `python_newsns_yt_2027-01-01`.
- 병합된 TikTok 158건 중 X 랭킹 61팀: `statsV2.followerCount` 실측값을 기존 배치2 스냅샷(`result_python_tiktok_batch2_2026-12-30.json`) `results`에 addendum으로 추가(64+4+61=129 신규 행, 전원 `status ok`).
- `scripts/build_sns_totals.py` `build(yt_newsns_docs=...)` 추가(aimi 리포트와 분리된 `newsns` 기록) · `scripts/oshiste_sns_measure.py` `SNAPSHOT_FILES["yt_newsns"]` 등록 · `data/idol_sns_totals.json`·`sns_totals_report.json` 리빌드.
- 결과: YouTube 1,031→**1,032** · TikTok 634→**695** · badges `X+YT` 303→275 · `X+YT+IG` 183→151 · `X+YT+IG+TT` 386→418 · `X+YT+TT` 159→188. `rebuild_totals()` 재실행 멱등 확인.

## 5. 잔여 빈 프로필 65팀 마무리 (도쿄 56 + 그 외 9)

- **신설 2팀(그 외 지역 · 오사카)**:
  - `七瀬美澪` — SAKURA entertainment 공식 프로필 https://sakura-ent.com/talent/nanase-mio/ (200 · GROUPS 青春シロップ·Le Siana·にこっと学園☆アイドル部) + 공식 X https://x.com/mio_nanase2025 (200 · bio에 소속 그룹·SAKURA entertainment 표기). 최소 프로필 `links: {x, official}`.
  - `花園ひまり` — 공식 링크 허브 https://lit.link/en/nkgc_himari (200 · 'ひまり🌸' · Instagram · X · TikTok · SHOWROOM · チェキチャ) + SHOWROOM room 561724 + TicketDive 「花園ひまり -にゃんにゃん祭-」(2027-01-17 梅田BANGBOO 주최). 옛 X·TikTok 핸들은 404/not found여서 `links: {link: lit.link}`만 최소 반영.
- **결론 못 내고 안전 보류 유지 63팀**:
  - 키즈/초등 보호 2: `YJC妹組(YJCダンススタジオ)` · `奈代るな(TNG撮影会)` — 무변경.
  - SAY-LA OG 5: `白石りか` · `西野葵` · `吉永みいな` · `森咲のどか` · `七聖真祐` — 2027-01-08 池袋harevutai 라인업에 SAY-LA와 개인명으로만 표기. 공식 SAY-LA 계정·사이트에서 'SAY-LA OG' 유닛으로 공식 확인되는 원문을 찾지 못해 보류 유지.
  - `ビビラジ` — TicketDive 2027-01-11 池袋リヴォイス 라인업 표기. 활동 중 `ビビラビ`(공식 프로필 존재)와 철자·표기가 달라 동일 그룹 단정 불가 → 보류 유지.
  - `藤沢夕夏` — 尼崎Scope 2027-01-14 라인업 · 개인 블로그/OTOTOY/카라오케 DB는 있으나 공식 1차 SNS·소속 페이지 미확인 → 보류.
  - `めるきゅん` — TicketDive 아티스트 페이지·SHOWROOM room 577852는 있으나 기재된 X(@knm_meru)·Instagram 핸들이 재확인 시 X 404 → 공식 동일인 확인 불가로 보류.
  - 나머지 52팀(동명이인 다수·단독 출연자명·1회성 라인업·표기 변형 후보 등)은 `docs/tokyo-blank-batch3-2027-01-01.md` §4 사유 그대로 보류 — 공식 1차 출처 확인 전 추정 생성 금지.

## 6. 재생성·검증

- 파생 파일: `data/targets/missing_profiles.{json,csv}` (`totalEmpty` 65→63 · `coveragePct` 98.27) · `summary.json` (`totalTeams` 2,599 · `canonicalTeams` 2,541 · links have 1,102/1,682/1,074) · `miyu_instagram_targets.csv` 1,102행 · `aimi_missing_youtube.csv` 859행 · `tiktok_targets.csv` 1,074행.
- `data/idol_teams.json` 링크 동기(프로필 링크 규칙과 동일) + 신설 2팀 행에 bio/base/links 반영 · `ads.html` 상세 프로필 2,140→2,142.
- Python 테스트 129파일 전부 통과(상수 갱신 포함) · Node 테스트 405건(403 pass · 2 skip · 0 fail).
- 기존 배치 테스트의 수치 상수는 새 데이터 기준으로 갱신(§0·§4) — 라운드 병합 테스트의 링크 완전일치 단언은 후속 검증 병합분을 허용하도록 조정.
