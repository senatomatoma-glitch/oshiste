# 미성년 멤버 기준 · 초등학생 개인정보 보호 규칙 (`minor-member-policy`)

2026-12-30 세나님 지시 **#114969 · #114992** 확정 내용. 오시스테의 팀·멤버 프로필·랭킹·홍보·팀 모달에 적용한다.

## 1. 미성년 멤버 기준 (#114969)

- **중학생 이상 멤버**는 `랭킹`과 `홍보`에 모두 올린다 (`excludeFromRanking` · `excludeFromPromotion` 해제).
- 미성년 멤버는 **공연이나 활동 소식 같은 사실만 담백하게** 다루고, **외모 언급이나 섹시한 연출은 하지 않는다**.
- **초등학생 그룹(`天神娘`, `BABY HEART`)은 계속 제외**한다.
- 미성년 멤버는 **유튜브 협업과 개인에게 출연료를 주는 촬영에서는 제외**한다.
- 앞으로 새 팀을 추가할 때도 이 기준을 적용한다.

### 학년 판정 (2026年度 = 2026-04-01 ~ 2027-03-31 기준)

| 생년월일 | 2026-12-30 기준 학년 | 처리 |
| --- | --- | --- |
| `2014-04-01` 이전 출생 | 中学1年 이상 | 랭킹·홍보 **해제** (중학생 이상) |
| `2014-04-02` 이후 출생 | 小学6年 이하 | 랭킹·홍보 **제외 유지** (초등학생) |

- 생년월일은 **공식 프로필**로만 확인한다. 추정으로 해제하지 않는다.
  - `ハロプロ研修生` — https://helloproject.com/helloprokenshusei/ 멤버 프로필의 生年月日
  - `EBiDAN NEXT` — https://ebidan.com/profiles 각 멤버 페이지의 生年月日
- 공식 생년월일을 확인할 수 없는 멤버는 **미확인 → 안전하게 제외 유지**하고 보고서에 명단을 남긴다.
- 혼합 팀(중학생 이상 + 초등학생)은 **팀 단위 플래그를 해제**하고, **초등학생 멤버 개인**(`memberProfiles` 항목)에만
  `excludeFromRanking: true` · `excludeFromPromotion: true` 를 단다 → `sync_member_followers.is_excluded_member()` 가 개인 단위로 뺀다.
- 초등학생 그룹(전원 초등학생: `天神娘`, `BABY HEART`)은 **팀 단위** `excludeFromRanking: true` · `excludeFromPromotion: true` 를 유지한다.
  - 랭킹: `sync_member_followers.is_kpop_or_excluded_team()` (`kpop_guard`) → 멤버·팀 합계 제외
  - 홍보: `sync_idol_stay.promo_excluded_team_keys()` → 주목 공연 TOP 10 · 이달의 신인(`oshiste_rookies`) 제외
  - 별칭 행(`野々下璃子(天神娘)` · `Not Found` · `by standard`)에도 같은 플래그를 복사한다.

### 2026-12-30 판정 결과

| 팀 | 전체 | 중학생 이상 (해제) | 초등학생 (제외 유지) | 비고 |
| --- | --- | --- | --- | --- |
| `ハロプロ研修生` | 19 | 9 | 10 | 坂本葵花·吉田光里는 2026-12-02 アンジュルム 加入(공식 NEWS 21327). 공식 프로필 生年月日 로 확인(둘 다 중학생 이상) |
| `EBiDAN NEXT` | 149 | 127 | 22 | 공식 프로필 149명 전원 생년월일 확인 |
| `天神娘` | 5 | 0 | 5 (팀 전체) | 초등학생 5인 유닛 — 팀 단위 제외 유지 |
| `BABY HEART` | 4 | 0 | 4 (팀 전체) | 초등학생 4인 유닛 — 팀 단위 제외(이번에 추가) |

## 2. 초등학생 팀·멤버 개인정보 보호 규칙 (#114992)

- 팀 이름과 공연 일정은 **노출한다**.
- **사진과 멤버 개인 X 링크는 빼 준다.** (`image`/`photo`/팀 사진 및 초등학생 멤버 개인 사진·X URL 제거/비표시)
- 랭킹과 홍보에서는 **계속 제외**한다 (`excludeFromRanking: true`, `excludeFromPromotion: true`).
- 팀 모달에 사진과 X 링크를 싣지 않는 이유를 적어 준다.
  - **JA**: `小学生メンバーのプライバシー保護のため、写真とメンバーのXリンクは掲載していません。`
  - **KO**: `초등학생 멤버의 개인정보 보호를 위해 사진과 멤버 X 링크는 싣지 않습니다.`

### 적용 대상

1. **`天神娘`** (`野々下璃子(天神娘)` 별칭 행 포함) — 초등학생 팀 전체 적용
   (팀 사진 `assets/teams/t7b57ba32.webp` 삭제 · `photo`/`photoSource`/`photoSourceUrl` 제거 · 멤버 사진·개인 X 링크 없음 · `hidePhotosAndMemberX: true` · `privacyNotice` · 랭킹/홍보 제외 유지)
2. **`BABY HEART`** — 동일하게 초등학생 팀 전체 적용
   (멤버 개인 X 링크 4건 `xUrl` 삭제 · 팀 사진·멤버 사진 없음 · `hidePhotosAndMemberX: true` · `privacyNotice` · `excludeFromRanking`/`excludeFromPromotion` 추가)
3. **혼합 팀 (`ハロプロ研修生`, `EBiDAN NEXT`)** — **초등학생 멤버 개인에게만** 사진·개인 X 링크 제거 + 랭킹/홍보 제외
   (초등학생 `memberProfiles` 항목은 `photo`·`xUrl` 없음 · `excludeFromRanking: true` · `excludeFromPromotion: true`)
   + 모달 보호 안내 문구(해당 팀에 초등학생 멤버가 1명 이상 있으면 표시 = `privacyNotice`).

### 데이터 스키마 (팀 프로필 → `idol_teams.json` 팀 행·별칭 행)

| 필드 | 위치 | 의미 |
| --- | --- | --- |
| `excludeFromRanking` | 팀(초등학생 그룹)·멤버 개인(초등학생) | 랭킹 제외 |
| `excludeFromPromotion` | 팀(초등학생 그룹)·멤버 개인(초등학생) | 홍보(TOP 10·이달의 신인) 제외 |
| `hidePhotosAndMemberX` | 팀 (초등학생 그룹 전체) | `true` 면 팀 사진·멤버 사진·멤버 X 링크를 모달에서 싣지 않는다 |
| `privacyNotice` | 팀 | `{"ja": "...", "ko": "..."}` — 모달의 보호 안내 문구(초등학생 멤버가 1명 이상 있는 팀) |

- `scripts/sync_idol_stay.py` 의 `TEAM_OPTIONAL_FIELDS` 가 팀 행에 옮기고, 별칭 행에도 복사한다.
  `_clean_member_profiles()` 는 멤버의 `excludeFromRanking`·`excludeFromPromotion` 을 보존한다.
- `assets/team-card.js` (실제 팀 모달 렌더러):
  - `hidePhotosAndMemberX === true` 인 팀은 `team.photo` 를 렌더하지 않는다.
  - `memberProfilesView()` 는 `hidePhotosAndMemberX` 팀이거나 `excludeFromRanking`/`excludeFromPromotion` 이 `true` 인 멤버의 `photo`·`xUrl` 을 비운다.
  - `privacyNoticeText()` 는 `team.privacyNotice[lang]` 을 우선 쓰고, 없으면 초등학생 멤버가 있는 팀에 기본 문구를 돌려준다.
  - `.tc-privacy-notice` 로 모달 본문(소개 아래)에 표시한다.
- 사진 에셋: 초등학생 사진이 참조된 `assets/teams/*.webp` 는 리포에서 삭제해 더 이상 서빙되지 않게 한다(天神娘 `t7b57ba32.webp`).
  팀 로고(EBiDAN NEXT `ebidannext.webp`)·혼합 팀 단체 사진은 유지한다.

## 3. 팔로워 조회 대상

- 랭킹에서 해제된 중학생 이상 멤버 중 아직 X 팔로워 수가 없는 인원은 `1/4(월)` 유키 조회 대상으로 따로 정리해 보고한다.
- 초등학생 멤버는 팔로워 조회 대상에서 제외한다(개인 X 링크 없음).
