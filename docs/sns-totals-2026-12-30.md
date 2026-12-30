# 🌐 오시스테 SNS 합계(팬파워) 랭킹 — 2026-12-30 정제 리포트

`ranking.html` 의 세 번째 탭 **`🌐 SNS 합계`**(`SNS合計`)가 읽는 `data/idol_sns_totals.json` 을 만든
입력·정제·가드 기록이다. 기계용 전체 내역은 `data/sns_totals_report.json` 에 있다.
재생성: `python3 scripts/build_sns_totals.py --yt <YouTube 결과> --ig <Instagram 결과> --write`

확정 근거: 세나님 `#116554` (탭 추가 + 기본은 X 유지) · 유키 `#116625` (미수집 표기 + 포함 SNS 배지) ·
`#116671` (지역별 1등 순위) · `#116738` (미유 IG 전수 최종본).

## 입력 (모두 실측)

| 소스 | 파일 | 수집 시각 | 원본 건수 |
| --- | --- | --- | ---: |
| X (그룹 합계) | `data/idol_member_followers.json` → `teams[].followersSum` | 2026-12-30 00:06 JST | 1,390팀 |
| YouTube | `result_python_yt_2026-12-30.json` (`python_public_html`) | 2026-12-30 14:28:29 JST | 913항목 (ok 886) |
| Instagram | `result_미유_ig_2026-12-30.json` (`미유` 최종본) | 2026-12-30 19:29:58 JST | 918항목 (ok 884) |
| TikTok | — | 미수집 | 0 (전 팀 `null`, 화면 `미수집 / 未収集`) |

## 규칙

- **0 으로 지어내지 않는다.** 수집하지 못한 플랫폼은 `null`(미수집)이고 `total = x + youtube + instagram`
  (값이 있는 플랫폼만 더함). TikTok 은 모든 팀 `null`.
- 랭킹 대상 팀 = X 랭킹과 같은 1,390팀. X 가 항상 들어가고, 팀마다 `platforms` 로 합계에 실제로 들어간
  플랫폼을 남겨 화면이 **`X` · `X+YT` · `X+IG` · `X+YT+IG`** 배지를 그린다.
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

## Instagram 정제 (ok 884 → 유효 642)

| 사유 | 건수 | 내용 |
| --- | ---: | --- |
| `not_in_ranking` | 220 | X 랭킹(1,390팀) 밖 — K-POP·X 미수집 팀 포함 |
| `status_failed` | 22 | 조회 실패(비공개 아님·일시 오류) |
| `kpop_guard` | 16 | K-POP·비아이돌·랭킹 제외 팀 |
| `status_not_found` | 10 | 계정 없음 |
| `status_private` | 2 | 비공개 계정 (`antares` · `melnoir`) |
| `non_account_handle` | 1 | `なんちゃらアイドル` → `instagram.com/explore/` (계정 아님) |
| `mismatch_other_account` | 1 | `OROCHI` → `@orochi` 867만 (나고야 OROCHI 계정 아님 · 약 1,976배) |
| `corporate_shared_account` | 1 | `プラチナリボン` → `@sanrio_ec_official` (산리오 공식 EC) |
| `kpop_mismatch` | 1 | `Pixy` → `@pixy_official_` (한국 K-POP PIXY 공식 IG) |
| `brand_account_mismatch` | 1 | `UNDO` → `@undohairware` (이탈리아 헤어액세서리 브랜드 · 공식은 `@undo_jpn`) |
| `personal_account_mismatch` | 1 | `Milky Doll` → `@milkiiprincess` (개인 블로거) |
| **유효** | **642** | |

- 이상치 가드: IG 팔로워가 X 합계의 20배 이상이면서 10만 이상이면 오매칭 의심(`ratio_outlier`).
  웹에서 본인 계정임을 확인한 **`愛探眼影` → `@yukina0000v`**(ユキナ 솔로 프로젝트 본인 계정, IG 739,917 · X 7,601)만
  예외 허용(`IG_VERIFIED_OK`).
- 오매칭 5건 + 비계정 1건은 2026-12-30 웹 검색으로 확인했다. `スリジエ @cerisier_rev` · `アクアリウム。 @atoa_kobe` 등
  핸들이 팀과 맞는 나머지 계정은 유효 처리.

## 결과 (1,390팀)

| 합계 배지 | 팀 수 | 뜻 |
| --- | ---: | --- |
| `X+YT+IG` | 443 | 세 플랫폼 모두 실측 |
| `X+YT` | 254 | YouTube 만 추가 실측 (IG 미수집) |
| `X+IG` | 199 | Instagram 만 추가 실측 (YouTube 미수집) |
| `X` | 494 | X 만 실측 (YT·IG 미수집) |

- YouTube 697 · Instagram 642 · 둘 다 443 · TikTok 0(전 팀 미수집).
- 미수집 팀 수: YouTube 693 · Instagram 748 · TikTok 1,390.
- 상위: `=LOVE` 6,125,261 (X 4,178,328 + YT 935,000 + IG 1,011,933) · `AKB48` 5,465,323 · `FRUITS ZIPPER` 3,972,886.
