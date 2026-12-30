# 🌐 오시스테 SNS 합계(팬파워) 랭킹 — 2026-12-30 정제 리포트 (4대 SNS)

`ranking.html` 의 세 번째 탭 **`🌐 SNS 합계`**(`SNS合計`)가 읽는 `data/idol_sns_totals.json` 을 만든
입력·정제·가드 기록이다. 기계용 전체 내역은 `data/sns_totals_report.json` 에 있다.
재생성: `python3 scripts/build_sns_totals.py --yt <YouTube 결과> --ig <Instagram 결과> --tt <TikTok 결과> --tt-batch2 <TikTok 배치2 결과> --write`

확정 근거: 세나님 `#116554` (탭 추가 + 기본은 X 유지) · 유키 `#116625` (미수집 표기 + 포함 SNS 배지) ·
`#116671` (지역별 1등 순위) · `#116738` (미유 IG 전수) · `#117068` (미유 IG 2차 955팀 최신본) ·
`#117000` (TikTok 배치2 · 신규 64팀 + 오기/오매칭 복구).

## 입력 (모두 실측)

| 소스 | 파일 | 수집 시각 | 원본 건수 |
| --- | --- | --- | ---: |
| X (그룹 합계) | `data/idol_member_followers.json` → `teams[].followersSum` | 2026-12-30 00:06 JST | 1,390팀 |
| YouTube | `result_python_yt_2026-12-30.json` (`python_public_html`) | 2026-12-30 14:28:29 JST | 913항목 (ok 886) |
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

## YouTube 정제 (ok 886 → 유효 697)

| 사유 | 건수 | 내용 |
| --- | ---: | --- |
| `shared_agency_channel` | 33 | 소속사 공용 채널을 여러 팀이 공유 — **14채널 그룹 33팀** 모두 제외 (아래 목록) |
| `not_in_ranking` | 129 | X 랭킹(1,390팀) 밖 — 멤버 X 데이터 없는 팀 |
| `kpop_guard` | 17 | K-POP·비아이돌·랭킹 제외 팀 |
| `exclude_from_ranking` | 7 | `excludeFromRanking=true` (아이유·태연·서은광·이준호·정은지·J.Y. Park·すごいバンド名にしたかった。) |
| `status_not_found` | 17 | 채널 404/삭제 |
| `mismatch_private_account` | 1 | `CUTIE STREET` → `@cutiestreet` (`りー🍒` 개인 계정, hidden) |
| `mismatch_official_channel` | 1 | `ウルトラめっちゃ凄く良いグループ` → `ウルトラマン公式 ULTRAMAN OFFICIAL`(327만) |
| `kpop_channel_mismatch` | 1 | `Pixy` → 한국 K-POP `PIXY` 공식 채널(35.5만, 웹 확인) |
| `mismatch_other_group` | 1 | `UNDO` → `BOKU-UNDO【公式】`(다른 그룹, 웹 확인 · 공식은 `@UNDOOFFICIAL`) |
| `status_hidden` | 6 | 구독자 비공개 |
| `status_video_url` | 3 | 영상/재생목록 링크(채널 아님) |
| **유효** | **697** | |

### 소속사 공용 채널 14개 (33팀 모두 제외)

| 채널 | 구독자 | 공유 팀 |
| --- | ---: | --- |
| Stand-Up!Records | 19,400 | Baby'z Breath · Next☆Rico · 純情のアフィリア · エラバレシ |
| FreeK Channel | 17,600 | アイテムはてるてるのみ · Falench. · KATA☆CHU |
| ArcJewel Channel | 9,360 | 愛乙女★DOLL · Gran☆Ciel · Jewel☆Garden-Sprout!! |
| DIANNAプロジェクト | 2,960 | Piko Rabbit · idy · PRECODE |
| upupgirlsofficial | 44,900 | アップアップガールズ（２） · アップアップガールズ(仮) |
| ANTVOX Official | 12,800 | PRSMIN · YOLOZ |
| O-VER-KiLL公式Channel | 5,200 | XILUX · O-VER-KiLL |
| I LOVE YOU ENTERTAINMENT MUSIC | 3,240 | カイジューバイミー · スパンコールグッドタイムズ |
| Cospanic Entertainment | 4,480 | BANZAI JAPAN · いつだって青い春。 |
| Wicky.Records | 2,030 | kimikara（きみから) · I'mew（あいみゅう） |
| 【アイドル事務所 Neon Sign】 | 1,540 | LuvHz · ハウツー世界征服 |
| 【公式】スマートオブジェクト. | 2,000 | Lonely²＜3 · スマートオブジェクト |
| I-GETチャンネル | 3,260 | READY TO KISS · SAY-LA |
| サークルライチ | 803 | CODE:XIII · サークルライチ塾生三期 |

## Instagram 정제 (ok 917 → 유효 657)

| 사유 | 건수 | 내용 |
| --- | ---: | --- |
| `not_in_ranking` | 238 | X 랭킹(1,390팀) 밖 — K-POP·X 미수집 팀 포함 |
| `status_failed` | 26 | 조회 실패(비공개 아님·일시 오류) |
| `kpop_guard` | 16 | K-POP·비아이돌·랭킹 제외 팀 |
| `status_not_found` | 10 | 계정 없음 |
| `status_private` | 2 | 비공개 계정 (`antares` · `melnoir`) |
| `non_account_handle` | 1 | `なんちゃらアイドル` → `instagram.com/explore/` (계정 아님) |
| `mismatch_other_account` | 1 | `OROCHI` → `@orochi` 867만 (나고야 OROCHI 계정 아님 · 약 1,976배) |
| `corporate_shared_account` | 1 | `プラチナリボン` → `@sanrio_ec_official` (산리오 공식 EC) |
| `kpop_mismatch` | 1 | `Pixy` → `@pixy_official_` (한국 K-POP PIXY 공식 IG) |
| `brand_account_mismatch` | 1 | `UNDO` → `@undohairware` (이탈리아 헤어액세서리 브랜드 · 공식은 `@undo_jpn`) |
| `personal_account_mismatch` | 1 | `Milky Doll` → `@milkiiprincess` (개인 블로거) |
| **유효** | **657** | (2차 955팀 최신본으로 642 → 657, +15팀) |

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
| `X+YT+IG+TT` | 320 | 4대 SNS 모두 실측 |
| `X+YT+IG` | 129 | TikTok 미수집 |
| `X+YT` | 127 | IG·TikTok 미수집 |
| `X+YT+TT` | 121 | IG 미수집 |
| `X+IG+TT` | 107 | YT 미수집 |
| `X+IG` | 101 | YT·TikTok 미수집 |
| `X+TT` | 84 | YT·IG 미수집 |
| `X` | 401 | X 만 실측 (YT·IG·TT 모두 미수집) |

- YouTube 697 · Instagram 657 · TikTok 632 · YouTube+Instagram 449.
- 미수집 팀 수: YouTube 693 · Instagram 733 · TikTok 758 (모두 0 이 아니라 `미수집 / 未収集`).
- 상위: **`=LOVE` 7,145,359** (X 4,178,328 + YT 935,000 + IG 1,011,933 + TT 1,020,098 · `X+YT+IG+TT` · 715만) ·
  `AKB48` 6,455,945 (TT 990,622) · `FRUITS ZIPPER` 4,807,188 (TT 834,302) ·
  `乃木坂46` 3,328,027 (`X+YT+TT` · TT 1,204,861) · `iLiFE!` 3,055,953 ·
  `CUTIE STREET` 2,961,565 (TT 933,490) · `≠ME` 2,685,135 · `CANDY TUNE` 2,313,220 ·
  `Red Radiance` 2,171,603 (TT 2,148,437) · `ふぇありーているず！` 1,894,117.
