# 🌐 오시스테 SNS 합계(팬파워) 랭킹 — 2026-12-30 정제 리포트 (4대 SNS · YouTube 배치2 + TikTok 구 핸들 교정)

`ranking.html` 의 세 번째 탭 **`🌐 SNS 합계`**(`SNS合計`)가 읽는 `data/idol_sns_totals.json` 을 만든
입력·정제·가드 기록이다. 기계용 전체 내역은 `data/sns_totals_report.json` 에 있다.

> **2027-01-01 솔로 SNS 복구**: X 랭킹(`idol_member_followers.json` teams) 밖 솔로도 가드 통과 +
> `data/sns_sources/` 실측(ok)이 있으면 **`x: null`**(0 금지)로 포함하도록 바뀌었다 — 169팀 복구(`74a944af` 의 松山あおい X 편입 후 1,386 → 1,555팀),
> 재발 방지 가드 `scripts/export_missing_solo_sns.py` 추가. 상세·명단·전/후 수치는
> [솔로 SNS 복구 + 재발 방지 가드](solo-sns-recovery-2027-01-01.md) 에 있다.
재생성: `python3 scripts/build_sns_totals.py --yt <YouTube 결과> --yt-batch2 <YouTube 배치2 결과> --ig <Instagram 결과> --tt <TikTok 결과> --tt-batch2 <TikTok 배치2 결과> --write`

확정 근거: 세나님 `#116554` (탭 추가 + 기본은 X 유지) · 유키 `#116625` (미수집 표기 + 포함 SNS 배지) ·
`#116671` (지역별 1등 순위) · `#116738` (미유 IG 전수) · `#117068` (미유 IG 2차 955팀 최신본) · `#117000` (TikTok 배치2 · 신규 64팀 + 오기/오매칭 복구) ·
`#117223`·`#117279` (YouTube 배치2 141팀 통합 + TikTok 구 핸들 13건/buGG YouTube URL 오타 프로필 교정).

## 입력 (모두 실측)

| 소스 | 파일 | 수집 시각 | 원본 건수 |
| --- | --- | --- | ---: |
| X (그룹 합계) | `data/idol_member_followers.json` → `teams[].followersSum` | 2026-12-30 00:06 JST | 1,390팀 |
| YouTube | `result_python_yt_2026-12-30.json` (`python_public_html`) | 2026-12-30 14:28:29 JST | 913항목 (ok 886) |
| YouTube 배치2 | `result_python_yt_batch2_2026-12-30.json` — 신규 141팀(`items`) + 오기 수정 1건(`corrections`: buGG) | 2026-12-30 21:31:21 JST | 141 + 1 |
| **YouTube 병합** | 위 둘을 `merge_youtube_docs()` 로 합침 — 신규 141팀 추가, 수정 팀(buGG)은 새 URL 레코드로 교체 | — | **1,054항목 (ok 1,027 · hidden 7 · video_url 3 · not_found 17) → 유효 748** |
| Instagram | `result_미유_ig_2026-12-30.json` 미유 최신본 955팀 (Drive 최상위 · 로컬 사본 `result_miyu_ig_2026-12-30_v2.json`) | 2026-12-30 20:45:29 JST | 955항목 (ok 917 · failed 26 · not_found 10 · private 2) |
| TikTok | `result_python_tiktok_2026-12-30.json` (831행 스냅샷, `statsV2.followerCount` 정확값) | 2026-12-30 20:33:15 JST | 831항목 (ok 785 · not_found 46) |
| TikTok 배치2 | `result_python_tiktok_batch2_2026-12-30.json` — 신규 64팀(`results`) + 오기 수정 13건(`corrections.results`) | 2026-12-30 20:56:28 JST | 64 + 13 = 77항목 (ok 63 + 12 · not_found 1 + 1) |
| **TikTok 병합** | 위 둘을 `merge_tiktok_docs()` 로 합침 — 수정 팀은 새 핸들 레코드로 교체, 신규 64팀 추가 | — | **895항목 (ok 859 · not_found 36) → 유효 632** |

## 규칙

- **0 으로 지어내지 않는다.** 수집하지 못한 플랫폼은 `null`(미수집)이고
  `total = x + youtube + instagram + tiktok` (값이 있는 플랫폼만 더함).
- 랭킹 대상 팀 = X 랭킹과 같은 1,390팀. X 가 항상 들어가고, 팀마다 `platforms` 로 합계에 실제로 들어간
  플랫폼을 남겨 화면이 **`X` · `X+YT` · `X+IG` · `X+TT` · `X+YT+IG` · `X+YT+TT` · `X+IG+TT` · `X+YT+IG+TT`**
  8가지 배지를 그린다.
- 가드 유지: K-POP(한글 팀명)·`excludeFromRanking`·비아이돌(artist/character)·초등학생 보호로 랭킹에서
  빠진 팀은 넣지 않는다. X 랭킹 팀 밖에 있는 결과 항목도 제외(`not_in_ranking` / `kpop_guard`).

## YouTube 정제 (병합 1,054항목 · ok 1,027 → 유효 748)

| 사유 | 건수 | 내용 |
| --- | ---: | --- |
| `not_in_ranking` | 209 | X 랭킹(1,390팀) 밖 — 멤버 X 데이터 없는 팀 (배치2 80팀 포함) |
| `shared_agency_channel` | 40 | 소속사 공용/중복 채널을 여러 팀이 공유 — **19채널 그룹 · 랭킹 팀 40팀** 모두 제외 (아래 목록) |
| `kpop_guard` | 20 | K-POP·비아이돌·랭킹 제외 팀 (배치2: `사쿠라자카46 (櫻坂46)`·`ジグソウ`·`ミスイ`) |
| `status_not_found` | 17 | 채널 404/삭제 |
| `exclude_from_ranking` | 7 | `excludeFromRanking=true` (아이유·태연·서은광·이준호·정은지·J.Y. Park·すごいバンド名にしたかった。) |
| `status_hidden` | 6 | 구독자 비공개 |
| `status_video_url` | 3 | 영상/재생목록 링크(채널 아님) |
| `mismatch_private_account` | 1 | `CUTIE STREET` → `@cutiestreet` (`りー🍒` 개인 계정, hidden) |
| `mismatch_official_channel` | 1 | `ウルトラめっちゃ凄く良いグループ` → `ウルトラマン公式 ULTRAMAN OFFICIAL`(327만) |
| `kpop_channel_mismatch` | 1 | `Pixy` → 한국 K-POP `PIXY` 공식 채널(35.5만, 웹 확인) |
| `mismatch_other_group` | 1 | `UNDO` → `BOKU-UNDO【公式】`(다른 그룹, 웹 확인 · 공식은 `@UNDOOFFICIAL`) |
| **유효** | **748** | 기존 697 → 공용 채널 판정 확대 −5(아래) + 배치2 신규 유효 56 = 748 |

### 소속사 공용/중복 채널 19개 (랭킹 팀 40팀 모두 제외)

공용 채널 판정은 병합 1,054항목 **전체**(랭킹 밖 팀 포함)에서 같은 channelId 를 2팀 이상이 쓰면 공용으로 본다 —
TikTok 공용 URL 과 같은 원칙(어느 팀 몫인지 알 수 없으면 공유 팀 모두 미수집). 그래서 배치2에서 드러난
7그룹(`@atelierpalette_official` 4팀 · `@nagaokatasuku` 2팀 · `@onefull_official` 2팀 · `@upupgirlsofficial` 3팀 ·
`リリシック学園` 2팀 · `曇りのち、` 중복 · `user/spiritwalkerjapan` 2팀)도 이 규칙으로 정리돼,
기존 유효였던 랭킹 팀 `Atelier Palette`·`お願い!!フルハウス`·`リリシック学園`·`クモリノチ。`·`REBEL REBEL` 5팀이 빠졌다(−5).
(`@nagaokatasuku` 의 なんちゃらアイドル·S.B.Q.アイドル部 두 팀은 둘 다 X 랭킹 밖 → `not_in_ranking`)

| 채널 | 구독자 | 랭킹 안 팀(제외) | 이 채널을 공유하는 팀 전체 |
| --- | ---: | --- | --- |
| upupgirlsofficial | 44,900 | アップアップガールズ(仮) · アップアップガールズ（プロレス） · アップアップガールズ（２） | 同左 |
| Stand-Up!Records | 19,400 | Baby'z Breath · Next☆Rico · エラバレシ · 純情のアフィリア | 同左 |
| FreeK Channel | 17,600 | Falench. · KATA☆CHU · アイテムはてるてるのみ | 同左 |
| ANTVOX Official | 12,800 | PRSMIN · YOLOZ | 同左 |
| ArcJewel Channel | 9,360 | Gran☆Ciel · Jewel☆Garden-Sprout!! · 愛乙女★DOLL | 同左 |
| O-VER-KiLL公式Channel | 5,200 | O-VER-KiLL · XILUX | 同左 |
| Cospanic Entertainment | 4,480 | BANZAI JAPAN · いつだって青い春。 | 同左 |
| I-GETチャンネル | 3,260 | READY TO KISS · SAY-LA | 同左 |
| I LOVE YOU ENTERTAINMENT MUSIC | 3,240 | カイジューバイミー · スパンコールグッドタイムズ | 同左 |
| DIANNAプロジェクト | 2,960 | PRECODE · Piko Rabbit · idy | 同左 |
| クモリノチ。 | 2,530 | クモリノチ。 | クモリノチ。 · 曇りのち、(동일 그룹 중복 등록) |
| Wicky.Records | 2,030 | I'mew（あいみゅう） · kimikara（きみから) | 同左 |
| 【公式】スマートオブジェクト. | 2,000 | Lonely²＜3 · スマートオブジェクト | 同左 |
| Spiritwalker Production | 1,630 | EVERYTHING IS WONDER · REBEL REBEL | 同左 |
| 【アイドル事務所 Neon Sign】 | 1,540 | LuvHz · ハウツー世界征服 | 同左 |
| お願い!!フルハウス | 1,100 | お願い!!フルハウス | お願い!!フルハウス · おねがい!!フルハウス研究生 |
| リリシック学園 | 1,080 | リリシック学園 | リリシック学園 · リリシック学園研修生 |
| サークルライチ | 803 | CODE:XIII · サークルライチ塾生三期 | 同左 |
| Atelier Palette公式 | 248 | Atelier Palette | Atelier Palette · Sugar Lily · Aether Note · Daisy Noir |

### YouTube 배치2 병합 (신규 141팀 + 오기 수정 1건)

- **신규 141팀** (`links.youtube` 보유 1,054팀 중 기존 913팀 스냅샷에 없던 팀): ok 140 · not_found 1(`buGG` → 아래 교정으로 ok).
  랭킹 안 58팀 → **유효 56팀** · 공용 채널 2(`アップアップガールズ（プロレス）`·`EVERYTHING IS WONDER`).
  랭킹 밖 83팀 → `not_in_ranking` 80 · `kpop_guard` 3(`사쿠라자카46 (櫻坂46)`·`ジグソウ`·`ミスイ`).
  큰 값 예: `BAD IVY` 427,000 · `XP!A` 88,200 · `Red Radiance` 26,400 · `LilyS/ash` 9,410 · `太陽と踊れ月夜に唄え` 7,980 · `おやすみホログラム` 5,660 · `buGG` 5,950.
  배치2 상위 대형 팀(`ILLIT`·`BINI`·`M!LK`·`King & Prince`·`BE:FIRST`·`사쿠라자카46 (櫻坂46)`·`Hey! Say! JUMP`·`Kis-My-Ft2`·`Aぇ! group`·`ももいろクローバーZ`·`モーニング娘。'27` 등)은
  X 랭킹(1,390팀) 밖이라 SNS 합계 행에는 들어가지 않는다(`not_in_ranking` / `kpop_guard`).
- **오기 수정 1건**: **`buGG`** 프로필 YouTube URL `@buGG_ido`(끝 `l` 누락 · 404) → **`@buGG_idol`** (HTTP 200 · channelTitle `buGG` ·
  `UCNkJoneJlX30bSpZPjI2Etw` · **5,950人**) (2026-12-30 공개 HTML 재조회, 0크레딧). 수정 이력은 `sns_totals_report.json → youtube.corrections_applied`.
- 병합 후 `merge` 기록: `rows 1,054 · base_rows 913 · new_team_rows 141 · corrections_applied 1`.

## Instagram 정제 (ok 917 → 유효 647)

| 사유 | 건수 | 내용 |
| --- | ---: | --- |
| `not_in_ranking` | 238 | X 랭킹(1,390팀) 밖 — K-POP·X 미수집 팀 포함 |
| `status_failed` | 26 | 조회 실패(비공개 아님·일시 오류) |
| `kpop_guard` | 16 | K-POP·비아이돌·랭킹 제외 팀 |
| `status_not_found` | 10 | 계정 없음 |
| `shared_instagram_handle` | 10 | 같은 Instagram 핸들을 2팀 이상이 공유(8그룹) — YT 공용 채널·TikTok 공용 URL 과 같은 원칙으로 전부 제외 (2026-12-30 유키 QA #117937 B3 · 아래 목록) |
| `status_private` | 2 | 비공개 계정 (`antares` · `melnoir`) |
| `non_account_handle` | 1 | `なんちゃらアイドル` → `instagram.com/explore/` (계정 아님) |
| `mismatch_other_account` | 1 | `OROCHI` → `@orochi` 867만 (나고야 OROCHI 계정 아님 · 약 1,976배) |
| `corporate_shared_account` | 1 | `プラチナリボン` → `@sanrio_ec_official` (산리오 공식 EC) |
| `kpop_mismatch` | 1 | `Pixy` → `@pixy_official_` (한국 K-POP PIXY 공식 IG) |
| `brand_account_mismatch` | 1 | `UNDO` → `@undohairware` (이탈리아 헤어액세서리 브랜드 · 공식은 `@undo_jpn`) |
| `personal_account_mismatch` | 1 | `Milky Doll` → `@milkiiprincess` (개인 블로거) |
| **유효** | **647** | 2차 955팀 최신본 657 − 공용 핸들 10팀 제외 = 647 |

### 공용/중복 Instagram 핸들 8그룹 (랭킹 안 팀 10팀 모두 제외)

공용 핸들 판정은 스냅샷 955항목 **전체**(랭킹 밖 팀 포함)에서 같은 핸들을 2팀 이상이 쓰면 공용으로 본다 —
YouTube 공용 채널·TikTok 공용 URL 과 같은 원칙. 유키 QA 가 지적한 3쌍(`@official_cindog`·`@upupgirlsofficial`·`@gmg_nagoya`)은 둘 다 랭킹 안이었고,
나머지 5그룹은 짝이 랭킹 밖(중복 등록·연수생)이라 랭킹 안 한 팀만 빠진다(YT·TikTok 에서는 이미 제외된 팀).

| Instagram | 핸들을 쓰는 팀들 | 랭킹 안 팀(제외) | 계정 성격(웹 확인) |
| --- | --- | --- | --- |
| `@official_cindog` | シンデレラ宣言！ · シュレーディンガーの犬 | シンデレラ宣言！ · シュレーディンガーの犬 | シンデレラの犬 Project 공용(두 팀 공식) |
| `@upupgirlsofficial` | アップアップガールズ(仮) · アップアップガールズ（プロレス） | アップアップガールズ(仮) · アップアップガールズ（プロレス） | アップアップガールズグループ オフィシャル(FC SNS 페이지) |
| `@gmg_nagoya` | STARRY×NIGHT↗︎ · ぜろから☆すた→と | STARRY×NIGHT↗︎ · ぜろから☆すた→と | GMG Entertainment 공식(소속 다수 팀) |
| `@charlotte_ljus_` | Charlotte · シャルロット | シャルロット | 동일 그룹 중복 등록 |
| `@kumorinochi_official` | クモリノチ。 · 曇りのち、 | クモリノチ。 | 동일 그룹 중복 등록 |
| `@onefull_official` | おねがい!!フルハウス研究生 · お願い!!フルハウス | お願い!!フルハウス | 본체·연수생 공용 |
| `@lilysicgakuen` | リリシック学園 · リリシック学園研修生 | リリシック学園 | 본체·연수생 공용 |
| `@memeq_info` | MeMeQ · ±♡（プラマイハート） | (둘 다 랭킹 밖) | — |

- 이상치 가드: IG 팔로워가 X 합계의 20배 이상이면서 10만 이상이면 오매칭 의심(`ratio_outlier`).
  웹에서 본인 계정임을 확인한 **`愛探眼影` → `@yukina0000v`**(ユキナ 솔로 프로젝트 본인 계정, IG 739,917 · X 7,601)만
  예외 허용(`IG_VERIFIED_OK`).
- 2차분에서 새로 붙은 ok 33팀 중 18팀은 X 랭킹 밖(`not_in_ranking`), 나머지 15팀은 유효 처리(이상치 0).

## TikTok 정제 (병합 895항목 · ok 859 → 유효 632)

| 사유 | 건수 | 내용 |
| --- | ---: | --- |
| `not_in_ranking` | 201 | X 랭킹(1,390팀) 밖 — 멤버 X 데이터 없는 팀 |
| `status_not_found` | 36 | 프로필을 읽지 못한 계정(statusCode 10221·209002 등) — 0 아님, 미수집 |
| `shared_tiktok_url` | 11 | 공용/중복 URL 10그룹에 속한 랭킹 팀 — 아래 목록, 팀 단위 뻥튀기 방지로 전부 제외 |
| `video_url_not_profile_url` | 3 | 영상 URL — 게시자 계정 값을 팀 값으로 쓰지 않음: `HyperMelty`(@gamujap)·`idy`(@dp__syuuka)·`Lily wonder`(@lilywonder99) |
| `zero_followers` | 2 | `AMUTA` · `Zinnia` — statsV2 실측 0, 숫자로 쓰지 않고 미수집 처리(0 표기 금지) |
| `kpop_guard` | 8 | K-POP·한글 팀명(더보이즈·마마무·베이비몬스터·보이넥스트도어·사쿠라자카46 (櫻坂46)·슈퍼주니어-D&E·정한×조슈아·태용) |
| `kpop_mismatch` | 1 | **`Pixy`** → `@pixyofficial` (`픽시(PIXY)`, 345,296) — 한국 K-POP PIXY 공식 TikTok(웹 확인). 이 팀은 X `@kumamoto_pixy` 일본 그룹 |
| `corporate_shared_account` | 1 | **`メリーミューズ`** → `@joysound_pr` (`JOYSOUND公式`, 9,210) — 카라오케 회사 JOYSOUND 공식 계정(웹 확인) |
| **유효** | **632** | 배치1 582 − 공유 URL 신규 제외 2(シャルロット·クモリノチ。) + 배치2 신규 유효 41 + 오기 복구 11 = 632 |

### 공용/중복 URL 10그룹 (랭킹 안 팀 전부 제외)

| TikTok | 이 URL 을 쓰는 팀들 | 랭킹 안 팀(제외) |
| --- | --- | --- |
| `@atelierpalette.tk` | Aether Note · Atelier Palette · Daisy Noir · Sugar Lily | Atelier Palette |
| `@charlotte_ljus_` | Charlotte · シャルロット | シャルロット |
| `@cljukusei` | サークルライチ塾生 · サークルライチ塾生三期 | サークルライチ塾生 · サークルライチ塾生三期 |
| `@hifi_morpho` | Hi-Fi GIRLs PROJECT osaka Morpho · Morpho | Hi-Fi GIRLs PROJECT osaka Morpho · Morpho |
| `@hifi_poifull` | Hi-Fi GIRLs PROJECT osaka Poifull · Poifull | Hi-Fi GIRLs PROJECT osaka Poifull · Poifull |
| `@hikari_yami_idol` | MeMeQ · ±♡（プラマイハート） | (둘 다 랭킹 밖) |
| `@htwcjp` | LuvHz · ハウツー世界征服 | LuvHz · ハウツー世界征服 (not_found) |
| `@kumorinochi_official` | クモリノチ。 · 曇りのち、 | クモリノチ。 |
| `@lilysicgakuen` | リリシック学園 · リリシック学園研修生 | リリシック学園 |
| `@new_leiwan` | LEIWAN · 澪・モンスター | LEIWAN |

- 공용 URL 판정은 병합 895행 전체(랭킹 밖 팀 포함)에서 같은 URL 을 2팀 이상이 쓰면 공용으로 본다.
  YT 소속사 공용 채널과 같은 원칙(어느 팀 몫인지 알 수 없으면 공유 팀 모두 미수집)이다.
- 이상치 가드: TikTok 팔로워가 X 합계의 50배 이상이면서 10만 이상이면 오매칭 의심(`ratio_outlier`).
  웹에서 공식 계정임을 확인한 두 팀은 예외 통과(`TT_VERIFIED_OK`):
  **`Red Radiance` → `@asianz_idol_redradiance`**(약 210만 · GCE 공식 프로필·IDOL Watch·tokranks 동일 핸들, 98.4배) ·
  **`愛探眼影` → `@aisagasu.es`**(495,606 · 65.2배, ユキナ 솔로 프로젝트).

### TikTok 배치2 병합 (신규 64팀 + 오기 수정 13건)

- **신규 64팀**(2차 SNS 링크 발굴로 타깃 831 → 895행): ok 63 · not_found 1(`W.ダブルヴィー` @w__official → 209002 열람 제한,
  oEmbed 로 계정 존재만 확인 → 값 없이 미수집). 랭킹 안 43팀 중 **유효 41팀**(예 `MAGICAL SPEC` 113,498 · `INUWASI` 9,784 ·
  `カラフルスクリーム` 10,547 · `参宮橋駅前女子` 11,467 · `LunouirTiara` 11,320) · not_found 1 · 공용 URL 1(`リリシック学園` @lilysicgakuen
  — 랭킹 밖 `リリシック学園研修生` 과 공유). 랭킹 밖 신규 21팀에는 `Charlotte`(9,695) · `曇りのち、`(7,899) 등이 있고, 이 공유 때문에
  기존 유효였던 랭킹 팀 `シャルロット` · `クモリノチ。` 가 `shared_tiktok_url` 로 빠졌다(−2).
- **오기/오매칭 13건 재확인** — 공식 핸들로 교체(수정 이력은 `sns_totals_report.json → tiktok.corrections_applied`):

| 팀 | 구 핸들 → 새 핸들 | 팔로워 |
| --- | --- | ---: |
| 乃木坂46 | `@nogizaka46`(Steph 24, 오매칭) → `@nogizaka46_official` | **1,204,861** |
| CUTIE STREET | `@cutie_street_`(not_found) → `@cutie_street` | **933,490** |
| HKT48 | `@hkt48_official_`(not_found) → `@hkt48official` | **81,366** |
| hakanai | `@hakanai_story` → `@hakanaistory` | 11,978 |
| 彩星夏海 | `@natsumi_tss` → `@natsumi_tss_v` | 4,107 |
| ジエメイ | `@jiemei_idol` → `@jiemei.idol` | 2,037 |
| STAiNY | `@stainy_official` → `@stainy_official7` | 1,270 |
| フューチャーサイダー | `@chaider_info` → `@chaider_info_` | 669 |
| Sophià la Mode | `@sophia_la_mode` → `@sophi.la.mode` | 609 |
| むーぷり | `@mupuri_official` → `@mupuri_official_2` | 412 |
| にちようびのきしかいせい | `@sundayrevival_` → `@uchinoko_kawaii_h2` | 91 |
| Poupée² | `@pp2_official` → `@poupee2_official` | 30 |
| チルミチル | `@chiru_mi_chiru`(동일 핸들 · 209002 열람 제한) | 값 없음(not_found) |

- `ハウツー世界征服`(@htwcjp) 은 공식 계정 미확인(2026-12-02 해산 추정) → 미수집 유지.
- 병합 후 타깃 895행 전부가 수집 결과에 있다 → `pending_targets.not_yet_collected = 0`.

## 결과 (1,390팀)

| 합계 배지 | 팀 수 | 뜻 |
| --- | ---: | --- |
| `X+YT+IG+TT` | 344 | 4대 SNS 모두 실측 |
| `X+YT+IG` | 134 | TikTok 미수집 |
| `X+YT` | 141 | IG·TikTok 미수집 |
| `X+YT+TT` | 129 | IG 미수집 |
| `X+IG+TT` | 83 | YT 미수집 |
| `X+IG` | 96 | YT·TikTok 미수집 |
| `X+TT` | 76 | YT·IG 미수집 |
| `X` | 387 | X 만 실측 (YT·IG·TT 모두 미수집) |

- YouTube 748 · Instagram 657 · TikTok 632 · YouTube+Instagram 478.
- 미수집 팀 수: YouTube 642 · Instagram 733 · TikTok 758 (모두 0 이 아니라 `미수집 / 未収集`).
- 상위: **`=LOVE` 7,145,359** (X 4,178,328 + YT 935,000 + IG 1,011,933 + TT 1,020,098 · `X+YT+IG+TT` · 715만) ·
  `AKB48` 6,455,945 (TT 990,622) · `FRUITS ZIPPER` 4,807,188 (TT 834,302) ·
  `乃木坂46` 3,328,027 (`X+YT+TT` · TT 1,204,861) · `iLiFE!` 3,055,953 ·
  `CUTIE STREET` 2,961,565 (TT 933,490) · `≠ME` 2,685,135 · `CANDY TUNE` 2,313,220 ·
  `Red Radiance` 2,198,003 (`X+YT+IG+TT` · YT 26,400 + TT 2,148,437) · `ふぇありーているず！` 1,894,117.
- 배치2 유입으로 순위가 크게 오른 팀: `BAD IVY` #313→#35 (YT 427,000 · `X+YT`) ·
  `XP!A` #171→#92 (YT 88,200) · `太陽と踊れ月夜に唄え` #920→#622 · `Disconnect Cendrillon` #837→#630 ·
  `buGG` #517→#442 (`X+YT+TT` · YT 5,950) · `LilyS/ash` #442→#359 · `おやすみホログラム` #654→#538.
- 공용 채널 정리로 내려간 팀: `REBEL REBEL` #1082→#1196 · `リリシック学園` #816→#869 ·
  `お願い!!フルハウス` #781→#822 · `クモリノチ。` #447→#478 · `Atelier Palette` #603→#606.

## 프로필 구 핸들 교정 (2026-12-30 · `data/idol_team_profiles.json`)

TikTok 배치2 `corrections` 13건 중 핸들이 바뀐 12건을 프로필 원본 `links.tiktok` 에 반영하고,
`scripts/export_sns_targets.py` 로 `data/targets/tiktok_targets.csv`·`summary.json` 을 재생성했다
(チルミチル은 핸들이 같아 변경 없음 · 209002 열람 제한으로 값 없음).

| 팀 | 구 핸들 → 공식 핸들 |
| --- | --- |
| 乃木坂46 | `@nogizaka46` → `@nogizaka46_official` |
| CUTIE STREET | `@cutie_street_` → `@cutie_street` |
| HKT48 | `@hkt48_official_` → `@hkt48official` |
| hakanai | `@hakanai_story` → `@hakanaistory` |
| 彩星夏海 | `@natsumi_tss` → `@natsumi_tss_v` |
| ジエメイ | `@jiemei_idol` → `@jiemei.idol` |
| STAiNY | `@stainy_official` → `@stainy_official7` |
| フューチャーサイダー | `@chaider_info` → `@chaider_info_` |
| Sophià la Mode | `@sophia_la_mode` → `@sophi.la.mode` |
| むーぷり | `@mupuri_official` → `@mupuri_official_2` |
| にちようびのきしかいせい | `@sundayrevival_` → `@uchinoko_kawaii_h2` |
| Poupée² | `@pp2_official` → `@poupee2_official` |
| buGG (YouTube) | `@buGG_ido` → `@buGG_idol` |

## YouTube 아이미 검증 배치 (2026-12-30 23:24 · `aimi_batch3`)

`아이미`가 `oshiste_aimi_yt_missing.csv`(1,333팀) 전수 조사 결과로 Drive 최상위에 올린 **`result_아이미_yt_2026-12-30.json`**
(최신본 23:24 · ok 536 · 구독자 수 383 · needs_check 28 격리)을 **전수 공개 HTML 재조회(hl=ja)로 교차 검증**한 뒤 배치로 병합했다.
재조회·정제 스크립트는 `/workspace/oshiste-aimi-yt/build_aimi_batch.py`(0크레딧), 배치 파일은 `result_aimi_yt_batch_2026-12-30.json`.
재생성: `python3 scripts/build_sns_totals.py --yt … --yt-batch2 … --yt-aimi result_aimi_yt_batch_2026-12-30.json --ig … --tt … --tt-batch2 … --write`

### 검증 (아이미 ok 536팀 → 재조회)

| 재조회 결과 | 팀 수 | 내용 |
| --- | ---: | --- |
| ok | 531 | 채널 실존(HTTP 200) · channelId · channelTitle · 구독자 수 실측 |
| hidden | 1 | `DOPA!LOVE` — 채널은 있으나 구독자 비공개(숫자 없음 · 프로필 링크만 채택) |
| http_404 | 4 | `アカデミック・ホラー` · `小原涼` · `有栖川かがみ` · `TYRIZ.` — 죽은 링크 |

- 아이미 신고 구독자 수와 재조회 값은 383팀 중 **364팀이 소폭 증가(0.76~1.01배)· 나머지 동일** — 이상값 0.
- 아이미 channelId 4건(`Dolly Kiss`·`LOVEME`·`Lumi7's`·`ももちもも`)은 재조회 channelId 와 달랐고, URL·제목·구독자가 일치하므로 **재조회 channelId 를 정본**으로 썼다.
- 아이미가 구독자 수를 비워 둔 **채택 137팀**은 이 재조회(같은 공개 HTML 방식)에서 읽은 실측값을 썼다.
- 제목이 다른 39건은 상당수가 이모지·개명 등 표기 변화이며, 채널 설명·X 링크로 동일 채널임을 확인했다.

### 정제 (거절 58팀 · 격리 28팀)

| 사유 | 팀 수 | 내용 |
| --- | ---: | --- |
| `occupied_existing_value` | 37 | 프로필에 이미 YouTube 링크가 있는 팀 — 덮어쓰기 안 함(기존 값 유지, 재조회 값도 같은 채널) |
| `shared_channel_with_existing_team` | 6 | 기존 스냅샷의 다른 팀과 같은 channelId — 중복/공용: `大阪24区ガールズ`(新生★大阪24区ガールズ와 공유) · `노기자카46 (乃木坂46)`(乃木坂46) · `Charlotte`(シャルロット) · `Hi-Fi GIRLs PROJECT osaka Morpho`(Morpho) · `Hi-Fi GIRLs PROJECT`(F!ORE) · `水木春花(はるまし)`(水木春花) |
| `shared_channel_in_batch` | 6 | 배치 안 두 팀이 같은 channelId: `Yo2La`·`寄絃-Yo2La` / `ばたんキュン`·`ぱたんキュン` / `Hi-Fi GIRLs PROJECT osaka Poifull`·`Poifull` |
| `http_404` | 4 | `アカデミック・ホラー` · `小原涼` · `有栖川かがみ` · `TYRIZ.` |
| `personal_channel_mismatch` | 3 | `相沢梨紗`(有閑シネマ倶楽部 = 영화 소개 개인 채널) · `YOTAKA`(こむたん = 旧メンバー 중심 채널) · `らいあ→ちゅ→ん`(素直ちゃん🌽 = 멤버 개인 채널 X @oyasu_mi9) |
| `mismatch_same_name_channel` | 1 | `瞬間シネマ` — @shunkancinema(3.58만)는 뉴스·해설 채널, 아이돌 그룹 아님 |
| `shared_agency_channel` | 1 | `リットクロス` — KOKO project 채널("所属… リットクロスxxx、KOKO projectアイドル研修生") = 研修生과 공용 |
| (격리) `review_isolated` | 28 | 아이미 `needs_check`(not_found · 후보 URL만) — **연령 보호 2팀 `CHEERFUL`·`メトロポリス`** 포함. 채택 0 |

### 결과

- YouTube 스냅샷 **1,532항목**(base 913 + 배치2 141 + 아이미 478) · 정제 후 **유효 1,005팀** (748 → **1,005**, +257)
- 병합 후 `excluded_counts`: `not_in_ranking` 209→427 · `kpop_guard` 20→22 · `status_hidden` 6→7, `shared_agency_channel` 40 유지(기존 팀뻥튀기 없음)
- 합계 배지: `X+YT+IG+TT` 343→379 · `X+YT` 143→287 · `X+YT+IG` 132→182 · `X+YT+TT` 130→157 · `X` 389→245 · `X+IG` 94→44 · `X+TT` 81→54 · `X+IG+TT` 78→42
- 프로필 `links.youtube` **1,058 → 1,536팀**(478팀 빈칸만 채움 · 덮어쓰기 0)
- `data/targets/aimi_missing_youtube.csv` 1,407 → **929행** · Drive 고정 CSV `oshiste_aimi_yt_missing.csv`(`1Olz5xhgEDqabQ_ncAcI4bJSmCT1sxdLs`)도 같은 929행(미보유 최신 명단)으로 갱신
- 상위 신규 유효: `メノニューイヤー` 369,000 · `豆柴の大群` 141,000 · `仮面女子` 116,000 · `STU48` 97,900 · `ぜんぶ君のせいだ。` 45,100 · `ギガLOVEアップビート` 40,500 · `iMiN!` 28,200 · `マーキュロ` 23,500

## YouTube 아이미 검증 배치4 (2026-12-31 00:40 · `aimi_batch4`)

`아이미`가 Drive 최상위에 새로 올린 **`result_아이미_yt_2026-12-31_all927.json`**(927팀 중 **ok 139** · subscribers 전부 null)을
**전수 공개 HTML 재조회(hl=ja)로 교차 검증**한 뒤 배치로 병합했다.
재조회·정제 스크립트는 `/workspace/oshiste-aimi-yt-1231/build_aimi_batch_1231.py`(0크레딧), 배치 파일은 `result_aimi_yt_batch_2026-12-31.json`.
재생성: `python3 scripts/build_sns_totals.py --yt … --yt-batch2 … --yt-aimi result_aimi_yt_batch_2026-12-30.json --yt-aimi result_aimi_yt_batch_2026-12-31.json --ig … --tt … --tt-batch2 … --write` (`--yt-aimi` 여러 번 지정 = 순서대로 병합)

### 검증 (아이미 ok 139팀 → 재조회)

| 재조회 결과 | 팀 수 | 내용 |
| --- | ---: | --- |
| ok | 137 | 채널 실존(HTTP 200) · channelId · channelTitle · 구독자 수 실측(전원 값 있음) |
| not_found | 1 | `SEVEN4` — 재조회 'このチャンネルは存在しません。' |
| http_404 | 1 | `NIis` (@niis-official) — 죽은 링크 |

- 아이미 원본 `subscribers` 는 139팀 전부 `null` — 재조회에서 읽은 실측값(137팀)을 썼다.
- 연령 보호 2팀 **`CHEERFUL` · `メトロポリス`** 는 이번 결과 파일 자체에 없음(927팀에 미포함) → **채택 0 · SNS 합계 YT 미수집 유지**.
- 기존 `links.youtube` 보유 팀 덮어쓰기 **0건**(139팀 모두 빈칸이었음).

### 정제 (거절 24팀 · 채택 115팀)

| 사유 | 팀 수 | 내용 |
| --- | ---: | --- |
| `shared_channel_with_existing_team` | 9 | 기존 팀과 같은 channelId: `大阪24区ガールズ`(新生★大阪24区ガールズ) · `노기자카46 (乃木坂46)`(乃木坂46) · `Charlotte`(シャルロット) · `Hi-Fi GIRLs PROJECT`(F!ORE) · `Hi-Fi GIRLs PROJECT osaka Morpho`(Morpho) · `永久のLovin'Struck（とこらび）`(永久のLovin'Struck) · `MELT THE BULLET`(レミニセンスパレード · Prince-Entertainment 공용) · `逆転ねこぱんちっ！`(君に、胸キュン。) · `世ノ果テデ人形ハ唯晒フ`(표기 변형 ↔ 世ノ果テデ人形ハ唯哂フ。) |
| `topic_channel` | 5 | YouTube 자동생성 Topic(음악) 채널 — 공식 채널 아님: `ちょこはち`(공식 'ちょこはち'는 약 4.8만) · `原宿眠眠` · `奥津マリリ` · `FORWAN` · `Will Never Stop` |
| `duplicate_team_variant` | 3 | 표기 변형 동일 팀 — **정본 한쪽만 채택(중복 합산 금지)**: `ぱたんキュン`→`ばたんキュン`(1,670) · `寄絃-Yo2La`→`Yo2La`(304) · `Hi-Fi GIRLs PROJECT osaka Poifull`→`Poifull`(238) |
| `personal_channel_mismatch` | 2 | `相沢梨紗`(有閑シネマ倶楽部 = 영화 소개 취미 채널, 배치3과 동일 사유) · `何芸娜x何芝蓉`(何芸娜 개인 솔로 채널 @TheUnaHo — 두 사람 합작 아님) |
| `fan_channel` | 1 | `田中れいな` — 'Channel 017'(13.3만) 설명이 "本物のチャンネルじゃない… only a fan channel" = 팬 채널 |
| `mismatch_same_name_channel` | 1 | `城田 ゆりあ` — 'じゆりぴ'(404)는 X @jiyuripi · YouTube @user-im6xq2dn1i 의 다른 사람(프로필 X @yurianroll124) |
| `shared_agency_channel` | 1 | `リットクロス` — KOKO project 채널(研修生 공용, 배치3과 동일) |
| `not_found` | 1 | `SEVEN4` |
| `http_404` | 1 | `NIis` |

### 결과

- YouTube 스냅샷 **1,647항목**(base 913 + 배치2 141 + 아이미 배치3 478 + 배치4 115) · 정제 후 **유효 1,032팀** (1,005 → **1,032**, +27 — 랭킹 안 채택 27팀)
- 합계 배지: `X+YT` 287→305 · `X+YT+TT` 157→161 · `X+YT+IG` 182→185 · `X+YT+IG+TT` 379→381 · `X` 245→227 · `X+IG` 44→41 · `X+TT` 54→50 · `X+IG+TT` 42→40 · `youtubeAndInstagram` 561→566
- 프로필 `links.youtube` **1,536 → 1,651팀**(115팀 빈칸만 채움 · 덮어쓰기 0) · `data/idol_teams.json` 링크 동기 96팀
- `data/targets/aimi_missing_youtube.csv` 929 → **814행** · Drive 고정 CSV `oshiste_aimi_yt_missing.csv`(`1Olz5xhgEDqabQ_ncAcI4bJSmCT1sxdLs`)도 814행으로 갱신(원본 스키마 `name,category,x,official,site` · BOM · CRLF 유지)
- 랭킹 안 신규 유효(상위): `ウメコマチ` 4,000 · `わんふぁす！` 1,740 · `ばたんキュン` 1,670 · `ワガママなラストノート` 1,440 · `空想と妄想とキミの恋した世界。` 1,300 · `ミケネコガールズ` 901 · `幻色シアター` 620
- 랭킹 밖 신규 유효(상위): `CLASS SEVEN` 50,500 · `JAM HEADS` 37,500 · `ベッド･イン` 37,700 · `まりなす` 68,600 · `ENKA GIRLS REVOLUTION` 6,970

## YouTube 아이미 delta1 (2026-12-31 01:54 · `aimi_yt_delta1`)

`아이미`가 Drive 최상위에 올린 **`result_아이미_yt_2026-12-31_delta1.json`**(1행: `紫桜倖那` → `https://www.youtube.com/@siou0103`)을
공개 HTML 재조회(hl=ja)로 검증해 배치로 병합했다. 배치 파일은 `result_aimi_yt_delta1_2026-12-31.json`
(`/workspace/work-merge-round23/`), 재생성은 `build_sns_totals.py … --yt-aimi result_aimi_yt_delta1_2026-12-31.json --write`.

| 항목 | 실측 |
| --- | --- |
| URL | https://www.youtube.com/@siou0103 (HTTP 200) |
| channelId | `UCocSNNcp4NhY3nd6t9MsQLQ` |
| channelTitle | `紫桜倖那*SiouYukina*` |
| 구독자 수 | **349人** (status ok) |

- 라운드22 신규 프로필 `紫桜倖那` 의 빈 `links.youtube` 를 채웠다(프로필·`idol_teams.json` 링크 동기).
- `紫桜倖那` 는 X 랭킹(1,390팀) 밖 팀 → SNS 합계 유효 YouTube **1,032팀 그대로**(합계·배지 무변경) · report `youtube.excluded` 에 `not_in_ranking` 1건 추가(515→516).
- `data/targets/aimi_missing_youtube.csv` 815 → **823행**(紫桜倖那 제거 −1 · 라운드23 신규 프로필 중 YouTube 미보유 9팀 추가 +9) · `profilesSha256` 갱신.
- 대조: 라운드23 신규 프로필 14팀 중 YouTube 링크 5팀 확인(音宮りる @lillil_0 · 千愛ももこ @cheermomoCh · 塚本のべる channel/UCGsYwogFsaHmYREWUvXAOCA · アイデス channel/UCwrCVLCD5Lm3EKpfiwg9PBA · スーパー・アブソリュート・デス子 @スーパーアブソリュートデス子) · `くまま` 공식 YouTube 핸들 @kumama_idol 은 404 → 빈칸 유지.

## YouTube 아이미 delta2 (2026-12-31 22:13 · `aimi_yt_delta2`)

`아이미`가 Drive 최상위에 올린 **`result_아이미_yt_2026-12-31_delta2.json`**(45행 = **ok 9팀** + not_found 36팀 · subscribers 전부 null ·
Drive id `1m6K3w2m7Crsk5qGklgcGO0AqpX-iRbD6` · modified 2026-12-31T22:13:50+09:00)을
**ok 9팀 전수 공개 HTML 재조회(hl=ja)로 검증**한 뒤 배치로 병합했다.
재조회·정제 스크립트는 `/workspace/oshiste-aimi-yt-delta2/`(`validate_delta2.py` · `build_delta2_batch.py`), 배치 파일은 `result_aimi_yt_delta2_2026-12-31.json`.
재생성: `build_sns_totals.py … --yt-aimi result_aimi_yt_delta1_2026-12-31.json --yt-aimi result_aimi_yt_delta2_2026-12-31.json --write` (`--yt-aimi` 순서대로 병합).

### 검증 (아이미 ok 9팀 → 재조회 9/9 ok · 래핑 URL 0건)

| 팀 | URL | channelId | channelTitle | 구독자 수 |
| --- | --- | --- | --- | ---: |
| `しゆ。` | https://www.youtube.com/@shiyumarurun | `UC9b76pk9Re-focJF7X5GtKQ` | Shiyu Ch. しゆ。 | **4,020人** |
| `はづきちーぬめるてぃーぬ` | https://www.youtube.com/channel/UCnCC7NNIwe5UGHbj9Odibpg | `UCnCC7NNIwe5UGHbj9Odibpg` | はづきちーぬめるてぃーぬ | **115人** |
| `ツキマチ アス` | https://www.youtube.com/@tsukimachiasu | `UC6zoP-kDA-r-G4hAfk1LnQQ` | ツキマチ アス | **289人** |
| `メルギル` | https://www.youtube.com/@メルギル-mlgl | `UCZ9d5nf8dUBFcYN-kvh2Q9Q` | メルギル-MELGIL- | **65人** |
| `桃崎あやか` | https://www.youtube.com/channel/UCA8_dRUq4BZhP8fx3WX3jFg | `UCA8_dRUq4BZhP8fx3WX3jFg` | 桃崎あやか（あちゃまる） | **321人** |
| `白瀬乃愛(政田桃子)` | https://www.youtube.com/@NoaShirase | `UCtRLssxAg_qDiakcoB-LOyA` | Noa Shirase | **220人** |
| `石川彩楓` | https://www.youtube.com/channel/UC4ZjXe_AUPF_e_GCA7OSzxQ | `UC4ZjXe_AUPF_e_GCA7OSzxQ` | 石川彩楓ちゃんねる | **497人** |
| `鹿目凛（ぺろりん先生）` | https://www.youtube.com/channel/UC7S0hgqh_7uZadf_shmOruQ | `UC7S0hgqh_7uZadf_shmOruQ` | ぺろりんチューブ | **3.99万人** (39,900) |
| `＋tic color` | https://www.youtube.com/@プラカラ公式ちゃんねる | `UCpmo84IgLe_12N52U0pIV_g` | プラカラ公式ちゃんねる | **140人** |

- 아이미 파일은 `subscribers: null` 이었지만 재조회에서 9팀 전원 실측값을 읽었다(추정 0).
- 공식 여부 확인: `メルギル` → 공식 채널 설명 'メンズアイドル メルギル-MELGIL- 公式YouTubeチャンネル' · 公式X @melgil_info (프로필 X 일치) ·
  `＋tic color` → 'プラカラ公式ちゃんねる' (＋tic color = プラスティックカラー 약칭 プラカラ · 프로필 별칭 '＋tic color(プラカラ)') ·
  `鹿目凛（ぺろりん先生）` → 'ぺろりんチューブ' 설명 X @peroperorinko01·IG kaname_rin (프로필 X 일치) ·
  `桃崎あやか` → '桃崎あやか（あちゃまる）' 설명 '新人声優の桃崎あやかです' (프로필 声優) ·
  `石川彩楓` → '石川彩楓ちゃんねる' 高知県出身 (프로필 高知県出身 고치현 솔로 아이돌) ·
  `しゆ。` → 'Shiyu Ch. しゆ。' 설명 X @shiyumarurun (프로필 X 일치) · `白瀬乃愛(政田桃子)` → Noa Shirase (@NoaShirase · 프로필 X @noa_shirase) ·
  `ツキマチ アス` → 설명 '光る猫耳ヘッドフォンのシンガーソングライター' (프로필 일치) · `はづきちーぬめるてぃーぬ` → 설명 'ソロライブアイドルはづきちーぬめるてぃーぬ'.
- 기존 채널 중복(channelId·handle)·덮어쓰기 **0건** — 9팀 모두 빈 `links.youtube` 였다.
- 연령 보호: 이번 ok 9팀에 초등학생 보호 팀(`CHEERFUL` · `メトロポリス` 등) 없음 · 보호 플래그 0 · 미성년/키즈 보호 팀에는 추가 0.
- not_found 36팀(`Pristella` · `奈代みずき(TNG撮影会)` 등 포함)은 **URL 자체가 없음(youtube_url null)** — `data/sns_not_found.json` 은 확정 `not_found` URL(IG·TikTok)만 담는 목록이라
  반영 대상이 아니고, 오탐 위험을 피하기 위해 채택/제외 어느 쪽에도 쓰지 않았다.

### 결과

- 프로필 `links.youtube` **9팀 채움**(빈칸만 · 덮어쓰기 0) · `data/idol_teams.json` 링크 동기 9팀(이름 8 + 별칭 행 `+ticcolor` 1)
- YouTube 스냅샷 **1,648 → 1,657항목**(+9) · 유효 YouTube **1,031팀 그대로**(9팀 전원 X 랭킹 1,385팀 밖 → `excluded.not_in_ranking` 516→525 · 합계·배지 무변경) · aimi 채택 **594→603행** (`accepted_ok` 593→602)
- `data/targets/aimi_missing_youtube.csv` 826 → **817행**(`links.youtube` 보유 1,657→1,666팀) · `profilesSha256` 갱신
