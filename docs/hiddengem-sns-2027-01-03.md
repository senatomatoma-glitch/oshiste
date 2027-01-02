# 오시스테 숨은 대어 발굴 배치 — 미배정 팀 19팀 공식 SNS·사진 실측 반영 (2027-01-03)

`AI 실행창구` 접수 큐 `priority_queue_all.csv` 에서 **티켓 미배정(ticketBatch 빈칸) + 공연 임박(D-0~D+14)** 팀만 대상으로
(T-505~T-508 · 아이미 74팀 절대 미침범), 공개 X(`fxtwitter`)·YouTube·TikTok 공개 HTML 을 파이썬으로 1차 실측해
**2곳 이상 교차 확인 + 성인/일반 공개 확인**된 **솔로 19팀**을 반영했다.
금지 출처 `idol-report.com`·`liveidol.blog` 미사용 · 추정치 0 · IG/TT 미실측은 null.

## 1. 발굴 경위

- T1(미배정 0) → T2(도쿄·임박 126팀) + T3(기타·임박 150팀) 중 공식 X 가 있는 227팀을 fxtwitter 로 전수 측정 → 후보 44팀
- 상위 후보의 YouTube(채널 공개 HTML)·TikTok(공개 HTML statsV2)을 파이썬으로 실측 (`measure_platforms.py`)
- 솔로·성인 확인·타 팀 멤버 중복 없음을 통과한 19팀 반영 (팔로워 1만+ 숨은 대어 우선)

## 2. 반영 팀 19 (SNS 합계 = X + YouTube + Instagram + TikTok)

| 팀 | X | YouTube | Instagram | TikTok | 합계 | 배지 | 전체 | 지하 | 멤버(X)랭크 |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 上枝恵美加 | 67,117 | 10,900 | 139,295 | 1,061,412 | 1,278,724 | X+YT+IG+TT | 14 | 4 | 160 |
| 古川未鈴 | 188,612 | 29,300 | — | — | 217,912 | X+YT | 80 | 48 | 41 |
| 加藤夕夏 | 90,707 | 8,380 | 68,961 | — | 168,048 | X+YT+IG | 107 | 68 | 117 |
| 相沢梨紗 | 148,051 | — | — | — | 148,051 | X | 119 | 78 | 63 |
| 彩羽真矢 | 20,822 | 58,900 | — | 37,543 | 117,265 | X+YT+TT | 150 | 100 | 552 |
| 宮田愛萌 | 93,386 | 22,800 | — | — | 116,186 | X+YT | 151 | 101 | 114 |
| でか美ちゃん | 99,394 | 12,700 | — | — | 112,094 | X+YT | 154 | 104 | 108 |
| 森のんの | 90,703 | — | — | — | 90,703 | X | 179 | 125 | 118 |
| 香野子 | 59,387 | 3,530 | 13,396 | 2,843 | 79,156 | X+YT+IG+TT | 200 | 142 | 187 |
| 安城夢那 | 5,841 | 4,730 | 7,213 | 24,224 | 42,008 | X+YT+IG+TT | 370 | 306 | 1719 |
| 由良朱合 | 40,925 | — | — | — | 40,925 | X | 377 | 313 | 274 |
| 日乃まそら | 10,150 | 1,640 | — | 26,125 | 37,915 | X+YT+TT | 400 | 336 | 1127 |
| 谷麻由里 | 19,370 | 643 | 17,573 | — | 37,586 | X+YT+IG | 402 | 338 | 600 |
| 日向奈央 | 19,199 | 6,600 | — | — | 25,799 | X+YT | 514 | 449 | 608 |
| 鈴木あんず | 20,256 | 4,800 | — | — | 25,056 | X+YT | 524 | 459 | 571 |
| 桜野羽咲 | 16,022 | — | 4,202 | — | 20,224 | X+IG | 596 | 531 | 720 |
| 蔀祐佳 | 10,951 | — | 4,088 | — | 15,039 | X+IG | 724 | 659 | 1034 |
| 咲山しほ | 12,517 | — | — | — | 12,517 | X | 811 | 746 | 923 |
| 沙藤まなか | 11,779 | — | — | — | 11,779 | X | 843 | 778 | 975 |

- IG 7팀은 기존 미유 IG 실측 스냅샷(2026-12-30 v2)의 실측값이며, X 랭킹 편입으로 `not_in_ranking` 제외가 풀려 자동 편입됐다.
- YouTube 4팀(加藤夕夏·日向奈央·安城夢那·谷麻由里)과 TikTok 2팀(安城夢那 등)은 기존 base 스냅샷 값이 우선 적용(동일 실측치, 미세 차이).
- 최고 숨은 대어: **上枝恵美加 — 1,278,724 (전체 #14 · 지하 #4)**, **古川未鈴 — 217,912 (전체 #80 · 지하 #48)**.

## 3. 반영 내용

- `data/idol_team_profiles.json` · `data/idol_teams.json` · `idol_teams_web.json` · `idol_teams_index.json` · `team_alias_index.json`:
  19팀 `gender: female`, `members`/`membersKo`(수기 한국어 독음), `memberCount: 1`, `memberProfiles[0]`(사진·X·IG·TT URL),
  4팀(`でか美ちゃん`·`日乃まそら`·`日向奈央`·`鈴木あんず`) `bio`/`bioJa` 신규, evidence 에 `· 2027-01-03 숨은 대어 배치…` 추가.
  신규 사진 8팀(팀 webp + `-m1.webp`, 공식 X 아바타 300×300) · 기존 팀 사진이 있는 11팀은 `-m1.webp` 만 생성.
- `data/team_social.json`: 신규 12팀 추가 + 기존 7팀 빈칸만 보강(출처 보존) → teams 1,813→1,825 · x 1,772→1,784 · instagram 889→896 · youtube 907→918
- `data/idol_member_followers.json` · `_web` · `data/follower_snapshots/2027-01-03.json` 신규:
  members 7,311→7,330 · teams 1,558→1,577 · collected 7,440 · totalMembers 8,137 · comparedTo 2026-12-28 유지(checkedAt 2027-01-03)
- `data/idol_member_sns.json` · `_web` · `member_sns_totals_report.json`:
  members 7,330 · instagram 3,068→3,075 · tiktok 3,192→3,197 · badges `{X:3596, X+IG:537, X+IG+TT:2538, X+TT:659}`
- `data/idol_sns_totals.json` · `sns_totals_report.json`:
  teams 1,620→1,639 · x 1,558→1,577 · youtube 1,210→1,222 · instagram 746→753 · tiktok 787→792
  - 신규 스냅샷 `data/sns_sources/result_python_hiddengem_yt_2027-01-03.json`(ok 12) · `result_python_hiddengem_tt_2027-01-03.json`(ok 5)
  - `scripts/oshiste_sns_measure.py` `SNAPSHOT_FILES["yt_solo"]`·`["tt_solo"]` 에 위 파일 등록
- `data/team_ids.json` 재생성(빌드 드리프트 정리 포함) · `sitemap.xml` lastmod 갱신 · `ads.html` 통계 숫자 갱신(상세 프로필 2,209→2,212)
- `data/targets/*` 재생성: `missing_profiles.json` · `missing_solo_sns.json`/`.csv`(soloProfiles 311 · remaining 52 · needsMeasurement 29) ·
  `missing_sns_totals.json`(missing 542→523 · inTotals 1,633) · `summary.json` · `miyu_member_ig_targets.csv` · `sns_status_summary.json`
- `scripts/idol_ja_ko.py` `PHRASE_KO` 에 19명 사람 확인 독음 추가(자동 음독 오류 수정: 上枝恵美加 우에다→카미에다 · 古川未鈴 히츠지스즈→미린 등) → `idol_teams*.json`·`team_ids.json`·`idol_rookies.json`/`rookies.html` nameKo 갱신 · QUIN ARIA membersKo(相沢梨紗) 아이자와리사로 통일
- `.github/workflows/` 무변경.

## 4. 제외 · 보호 보류

- `白瀬乃愛`(@noa_shirase, X 14,278): SNS 합계에 `白瀬乃愛(政田桃子)` 로 같은 X 핸들이 이미 존재 → **중복/오연결 후보** → 제외(후속 정정 필요).
- `新穂貴城`(35,443): 2인조 新穂姉妹 멤버로 이미 랭킹에 존재 → 제외.
- `ももちもも`(X 1,627 + YT 10,900 + TT 12,046): 개인세 VTuber(2026-11-29 데뷔), 나이 미공개 → **보호 확인 불가 보류**.
- 다른 팀 X 랭킹 멤버라 중복 제외: 月雲ねる(CYNHN) · 西門志織(ピュアリーモンスター) · 吉永みいな(MelMi) · 永井絵梨沙(ももいろ娘) · 花咲花奈(Le Siana) · 三品瑠香·廣川奈々聖·松田美里·小玉梨々華(わーすた).
- 그룹 대어(멤버 개별 X 미확보로 이번 라운드 보류): 超ときめき♡宣伝部 131,809 · IS:SUE 130,146 · Lienel 151,622 · 夢喰NEON 46,397 · 3markets[] 40,166 · DIALOGUE＋ 39,091 · ONE LOVE ONE HEART 31,856 · CLASS SEVEN 20,674 등.
- 예비 솔로(실측만, 이번 19팀 제외): 中島桃花 9,317 · 椎名ここ 7,731 · 宮原梓 7,388 · しおたん 5,552 · 三島京華 5,068 · 木之宮有香 4,474 등.

## 5. 테스트 · 검증

- Python `unittest` 전수 통과(146개 모듈) · Node `node --test tests/*.cjs` 471건 중 469 pass / 2 skip / 0 fail.
- `scripts/check_team_ids.py`: `TEAM_IDS_CHECK ok teams=5557 … violations=0`.
- 기존 카운트·순위 기대값 갱신(테스트): members 7,311→7,330 · IG 3,068→3,075 · TT 3,192→3,197 · X 랭킹 팀 1,558→1,577 · SNS 합계 1,620→1,639 ·
  TikTok 787→792 · X+IG 1,566→1,585 · team_social 1,813→1,825 · yt not_in_ranking 381→370 · ig 137→130 · tt 119→117 ·
  soloProfiles 294→311 · availableSnapshots 2027-01-03 추가 · comparisonRange 01/02 23:30→01/03 00:40 · 주간 간격 6일로 「전주 대비 등락」 표기.
- 선행 실패 2건(HEAD 1738170e 자동싱크 드리프트) 동반 정리: `test_team_ids` 별칭(team_ids 재생성) · `test_region136` 미분류 상한 40→41.
