# 오시스테 숨은 대어 2차 배치 — 미배정 솔로 70팀 공식 SNS·사진 실측 반영 (2027-01-03)

1차 배치(`docs/hiddengem-sns-2027-01-03.md`, 19팀)에 이어, `priority_queue_all.csv` 의 **티켓 미배정(ticketBatch 빈칸) +
공연 임박(D-0~D+14)** 잔여 솔로 후보를 공개 X(`fxtwitter`)·YouTube·TikTok 공개 HTML·기존 미유 IG 스냅샷으로 실측해
**솔로 70팀**을 반영했다. 티켓 T-505~T-508(아이미 74팀) **침범 0** · 금지 출처 `idol-report.com`·`liveidol.blog` 0 ·
추정치 0 · 미실측은 null. 선행 `🛠️ 오시스테 P0·P1 오연결·지역 불일치 수정 + P2 중복 팀 병합` 커밋 위에 그대로 얹었다.

## 1. 반영 팀 상위 15 (SNS 합계 = X + YouTube + Instagram + TikTok)

| 팀 | X | YouTube | Instagram | TikTok | 합계 | 배지 | 전체 | 지하 | 멤버(X)랭크 |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 西村歩乃果 | 161,598 | 107,000 | — | 931,166 | 1,199,764 | X+YT+TT | 16 | 6 | 61 |
| 田中れいな | 143,781 | — | — | 687,027 | 830,808 | X+TT | 22 | 9 | 72 |
| 畑美紗起 | 34,440 | 9,930 | — | 296,686 | 341,056 | X+YT+TT | 62 | 35 | 340 |
| 福本大晴 | 167,601 | 82,000 | — | 50,592 | 300,193 | X+YT+TT | 67 | 38 | 51 |
| 松井珠理奈 | 230,861 | 29,500 | — | — | 260,361 | X+YT | 75 | 45 | 26 |
| 逢沢みゆ | 215,435 | 5,450 | — | 24,709 | 245,594 | X+YT+TT | 77 | 46 | 28 |
| 夢眠ねむ | 209,937 | — | — | — | 209,937 | X | 90 | 57 | 31 |
| 宮本佳林 | 76,637 | 47,100 | — | 69,522 | 193,259 | X+YT+TT | 99 | 63 | 155 |
| 安達夕莉 | 163,213 | — | — | — | 163,213 | X | 118 | 78 | 54 |
| 石塚朱莉 | 68,564 | 92,400 | — | 1,098 | 162,062 | X+YT+TT | 120 | 80 | 171 |
| 篠崎彩奈 | 69,348 | 18,900 | — | 68,564 | 156,812 | X+YT+TT | 122 | 82 | 166 |
| 加藤結 | 36,059 | 28,700 | — | 82,777 | 147,536 | X+YT+TT | 132 | 91 | 327 |
| 平松可奈子 | 123,004 | 5,320 | — | 17,565 | 145,889 | X+YT+TT | 135 | 94 | 85 |
| 一条ゆう | 6,069 | 63,200 | — | 76,090 | 145,359 | X+YT+TT | 137 | 96 | 1719 |
| 小鳥遊るい | 114,062 | 181 | — | — | 114,243 | X+YT | 166 | 116 | 93 |

- 이어서 16~20위: 水湊まり花 110,524 (#173/121) · 恋汐りんご(汐りんくりーむ) 104,020 (#181/129) · 川本紗矢 82,480 (#212/155) ·
  後藤萌咲 75,133 (#234/176) · 百川晴香 71,567 (#247/188).
- 최고 숨은 대어: **西村歩乃果 1,199,764 (전체 #16 · 지하 #6)** · **田中れいな 830,808 (전체 #22 · 지하 #9)** · **畑美紗起 341,056 (전체 #62 · 지하 #35)**.
- 70팀 중 68팀이 X 랭킹에 신규 편입(멤버 랭킹 +68명). 松永天馬·上西 萌々 2팀은 X 계정 없음 → `x: null` 솔로 복구(YouTube 실측).
- 신규 IG 실측 8팀 · TikTok 실측 38팀(기존 base 스냅샷 우선 5팀) · YouTube 실측 30팀(기존 스냅샷 우선 26팀).
- 기존 배치1 규칙과 동일하게 기존 스냅샷 값이 이미 있으면 그 값을 우선한다(예: 逢沢みゆ YT 5,450 · 一条ゆう YT 63,200).

## 2. 반영 내용

- `data/idol_team_profiles.json` · `data/idol_teams.json` · `idol_teams_web.json` · `idol_teams_index.json` · `team_alias_index.json`:
  70팀 `gender`, `category: underground`(빈칸만), `members`/`membersKo`(사람 확인 독음), `memberCount: 1`, `memberProfiles[0]`,
  빈 링크 보강, evidence 에 `· 2027-01-03 숨은 대어 2차 배치…` 추가.
  - 신규 사진 13팀(팀 webp + `-m1.webp`, 300×300 · 공식 X 아바타 10 · 一条ゆう unavatar X 아바타 · 松永天馬 공식 TikTok 아바타 ·
    上西 萌々 공식 YouTube 아바타) · 기존 팀 사진이 있는 57팀은 `-m1.webp` 만 생성.
  - `idol_teams.json` 에 없던 5팀(加藤結 · 篠原望 · 小松みゆ · 七海しあち。 · 四葉あみ)은 프로필 전용(eventCount 0) 정본 행을 추가하고
    `(-eventCount, name)` 정렬 후 counts 재계산: teams 5,460→5,465 · female 164→230 · male 52→56 · underground 3,223→3,229 · idol 3,736→3,741.
- `data/team_social.json`: `_norm_name` 키로 신규 57팀 추가 + 빈칸 보강 → teams 1,820→**1,877** · x 1,779→1,834 · instagram 895→919 · youtube 918→947.
- `data/idol_member_followers.json` · `_web` · `data/follower_snapshots/2027-01-03.json`:
  members 7,325→**7,393** · teams 1,573→1,641 · collected 7,435→7,489 · totalMembers 8,119→8,188 · ratio 0.9158→0.9146.
- `data/idol_member_sns.json` · `_web` · `member_sns_totals_report.json`:
  members 7,393 · instagram 3,073→**3,081** · tiktok 3,197→**3,234** · badges `{X:3621, X+IG:538, X+IG+TT:2543, X+TT:691}`.
- `data/idol_sns_totals.json` · `sns_totals_report.json`:
  teams 1,634→**1,704** · x 1,573→1,641 · youtube 1,222→1,252 · instagram 753→761 · tiktok 792→830 · soloRecovered 61→63 ·
  badges `{TT:5, X:277, X+IG:51, X+IG+TT:53, X+TT:66, X+YT:329, X+YT+IG:173, X+YT+IG+TT:476, X+YT+TT:216, YT:41, YT+IG:3, YT+IG+TT:5, YT+TT:9}`.
  - 신규 스냅샷 `data/sns_sources/result_python_hiddengem2_yt_2027-01-03.json`(ok 30) · `result_python_hiddengem2_tt_2027-01-03.json`(ok 38)
  - `scripts/oshiste_sns_measure.py` `SNAPSHOT_FILES["yt_solo"]`·`["tt_solo"]` 에 위 파일 등록
- `data/team_ids.json` 재생성(5,557팀) · `ads.html` 통계 갱신(출연 팀 DB 5,460→5,465 · 상세 프로필 2,202→2,213) · `sitemap.xml` 변동 없음(이미 2027-01-03).
- `data/targets/*` 재생성: `missing_profiles.json`(totalEmpty 56 · coverage 98.5%) · `missing_solo_sns.json`/`.csv`(soloProfiles 367 · remaining 39 ·
  needsMeasurement 16) · `missing_sns_totals.json`(**missing 518→449** · inTotals 1,628→1,697 · guarded 65) · `summary.json` · `tiktok_targets.csv` ·
  `miyu_member_ig_targets.csv` · `sns_status_summary.json`.
- `scripts/idol_ja_ko.py` `PHRASE_KO` 에 70명 사람 확인 독음 추가 — 자동 음독 오류 차단
  (畑美紗起 하타미사키 · 逢沢みゆ 아이자와미유 · 宮本佳林 미야모토카린 · 松井珠理奈 마츠이주리나 · 小鳥遊るい 타카나시루이 ·
  山﨑夢羽 야마자키유하네 · 長月翠 나가츠키미도리 · 白桜ミキ 시라사쿠라미키 · 辻本達規 츠지모토타츠노리 · 一条ゆう 이치조유 등).
- `data/idol_rookies.json`/`rookies.html` 재생성(total 47) · `.github/workflows/` 무변경.

## 3. 제외 · 미실측 (0으로 채우지 않음)

- YouTube: 宮内桃子 (status not_found) · 恋汐りんご (status hidden) → base 스냅샷 값 유지/미수집 null.
- Instagram: 七海しあち。 · 宮内桃子 실측 실패 → null.
- 松永天馬 · 上西 萌々: X 계정 미확인 → X 랭킹 미편입, `x: null` 솔로 복구(YouTube). 上西 萌々 은 실측 IG 9,630 · 松永天馬 TT 5,450.

## 4. 테스트 · 검증

- Python `unittest` 전수 통과(0 fail) · Node `node --test tests/*.cjs` 471건 중 **469 pass / 2 skip / 0 fail**.
- `scripts/check_team_ids.py`: `TEAM_IDS_CHECK ok teams=5557 … warnings=54`(위반 0).
- 기존 카운트·순위 기대값 갱신(테스트): members 7,325→7,393 · IG 3,073→3,081 · TT 3,197→3,234 · X 랭킹 팀 1,573→1,641 ·
  SNS 합계 1,634→1,704 · TikTok 792→830 · X+IG 1,581→1,649 · team_social 1,820→1,877 · yt not_in_ranking 370→344 · ig 131→123 ·
  tt 120→115 · soloProfiles 310→367 · 라운드17~33 팀 보강분(HIDDENGEM2_20270103) 예외 처리.
- `missing_sns_totals` 518→449 (계획서의 523은 선행 P0/P1/P2 커밋 전 기준값) · `snsStatusSummary`·`missing_solo_sns` 갱신.
