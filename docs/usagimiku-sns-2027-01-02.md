# うさぎみく(Usagi Miku) 공식 SNS · 프로필 사진 실측 반영 (2027-01-02)

세나님 캡처(IMG_5684 · 오시스테 팀 모달 `うさぎみく` / `Usagi Miku` · 東京 · 地下 솔로)에서
팀 사진 없음(`うさ` 플레이스홀더) · 공식 SNS 가 YouTube 버튼 1개뿐 · 랭킹 배지 없음이 확인돼
공식 1차 출처로 링크·사진·팔로워를 실측해 반영했다. (금지 출처 `idol-report.com`·`liveidol.blog` 미사용 · 추정치 0)

## 1. 공식 링크 (교차 확인)

| 항목 | URL | 확인 근거 |
| --- | --- | --- |
| lit.link | https://lit.link/usagimiku | 공식 허브 `Usagi Miku─うさぎ みく─` 「ソロアイドル」 · Instagram/TikTok/X/YouTube/公式通販/TuneCore 버튼 |
| X | https://x.com/usagimikuinfo | fxtwitter 실측 **1,126** · bio 「ダークでゴシックな世界観をお届けするソロアイドル…」· website lit.link/usagimiku |
| YouTube | https://www.youtube.com/@うさぎみく | 공개 HTML 실측 **16,300** · channelId `UCfHobanIKvZtFks8CYtaMGw` · channelTitle `うさぎみく` (기존 링크 유지) |
| TikTok (메인) | https://www.tiktok.com/@usagimiku | 공개 HTML statsV2 실측 **184,641** · nickname `うさぎみく` · bioLink → 공식 YouTube 채널 `UCfHobanIKvZtFks8CYtaMGw` · tokgauge 185.2K |
| TikTok (부계) | https://www.tiktok.com/@usatan_mokyu | 공개 HTML 실측 **7,201** · nickname `うさてゃん` · bioLink → lit.link/usagimiku · lit.link 의 'Tik Tok' 버튼은 이 계정 |
| Instagram | https://www.instagram.com/nemu_usa03/ | lit.link 공식 연결 · 2027-01-02 공개 페이지 HTTP 429 로 팔로워 미실측(null) |
| 공식 통판 | https://usagimiku.booth.pm/ | lit.link「公式通販」 |
| TuneCore | https://www.tunecore.co.jp/artists/usagimiku | lit.link「サブスク」· ROCK.POPS.GOTHIC |

- TikTok 은 본인 공식 계정 두 개(@usagimiku 184,641 · @usatan_mokyu 7,201)를 모두 확인해,
  **랭킹 합계에는 메인 @usagimiku** 를 반영하고 부계는 evidence 에 남겼다.
- 동명이인/오연결 확인: X `@usagimiku`(다른 개인 美久☆, 4명) · 구 X `@usatan_mokyu`(404) 는 다른 계정/없는 계정 —
  링크하지 않았다. X bio·lit.link·YouTube 채널 ID·TikTok bioLink 로 서로 교차 확인.
- 성인 확인: CHEERZ 인터뷰 「栃木出身の18才、高3」(2019-07-10 데뷔 전후) 기준 2027년 성인 · X bio 에 미성년·학교 표시 없음 → 보호 플래그 무변경.

## 2. 반영 내용

- `data/idol_team_profiles.json` · `data/idol_teams.json` · `idol_teams_web.json` · `idol_teams_index.json` · `team_alias_index.json`:
  `gender: female`, `bio`/`bioJa`, `members: ["うさぎみく"]`, `membersKo`, `memberCount: 1`, `memberProfiles`(사진·X·Instagram·TikTok URL),
  `links`(x · instagram · tiktok · youtube · link), `photo: assets/teams/usagimiku.webp`(공식 X 아바타 300×300 webp), `memberProfiles[0].photo: assets/teams/usagimiku-m1.webp`
- `data/team_social.json`: `うさぎみく` 항목 추가 (x · instagram · youtube · tiktok)
- `data/idol_member_followers.json` · `_web`: X 1,126 · 멤버 1명 · **멤버 rank 4,730 · 팀 rank 1,482 · 팀 tierRank 1,423** (new)
- `data/idol_member_sns.json` · `_web` · `member_sns_totals_report.json`: 멤버 SNS 행 추가 — X 1,126 · TikTok 184,641 · IG null · **badge X+TT · total 185,767**
  (ratio guard 통과: `excluded.tt_ratio_verified_ok` 에 `usagimikuinfo` 기록)
- `data/idol_sns_totals.json` · `sns_totals_report.json`: `うさぎみく` = X 1,126 + YT 16,300 + TT 184,641 = **202,067 · rank 87 · tierRank 52 (지하 #52) · badge X+YT+TT**
  - TikTok 실측 스냅샷 `data/sns_sources/result_python_usagimiku_tt_2027-01-02.json` 추가 · `scripts/oshiste_sns_measure.py` `SNAPSHOT_FILES["tt_solo"]` 등록
  - `scripts/build_sns_totals.py` `TT_VERIFIED_OK["うさぎみく"]`(handle `usagimiku`) — 공식 YouTube 채널 ID 로 교차 확인된 본인 계정
  - counts: teams 1,619→1,620 · x 1,557→1,558 · youtube 1,209→1,210 · tiktok 786→787 · badge X+YT+TT 196→197
- `data/targets/*`: `missing_solo_sns`(soloProfiles 294) · `missing_sns_totals`(inTotals 1,614 · missing 542 그대로) · `summary.json`/CSV · `sns_status_summary.json` · `missing_profiles.json`(sha 만 갱신) 재생성
- `.github/workflows/` 무변경.

## 3. 테스트 · 검증

- Python `unittest` 전수 통과(146개 모듈) · Node `node --test tests/*.cjs` 471건 중 469 pass / 2 skip / 0 fail.
- `scripts/check_team_ids.py`: `TEAM_IDS_CHECK ok teams=5557 ... violations=0`.
- 시간 의존 테스트 보정: `_planner_ok_or_rolled_over` 가 공식 확인 패치(EVENT_FIELD_PATCHES)의 종료 시각을 보도록 수정
  (`portal-tige-3a4d3b250d` CLOSE 19:45) · `LATE_DRIFT_0102` id drift(portal-tige-f05c61098e → portal-tige-a9fe492b14) 반영 ·
  `サクヤコノハナ` eventCount 11→10 (1/2 종료 공연이 페이지 렌더 전 drop_ended 로 빠져 칩 10개).
- 기존 카운트·순위 기대값 갱신: members 7,310→7,311 · x 7,310→7,311 · tiktok 3,191→3,192 · X+TT badge 656→657 ·
  X 랭킹 팀 1,557→1,558 · SNS 합계 팀 1,619→1,620 · TikTok 786→787 · X+IG 1,565→1,566 · yt not_in_ranking 382→381.
