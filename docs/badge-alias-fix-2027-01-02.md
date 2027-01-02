# 오시스테 출연 칩 랭킹 배지 누락 3팀 수정 + SNS 합계 누락 자동 감지 (2027-01-02)

세나님 캡처(IMG_5680 · `超！Lovely 新春 CIRCUIT SP` 2027.1.3 카드)에서 출연 칩 랭킹 배지(`地下 #…`)가 빠진 3팀을 잡아 원인을 고치고, 같은 누락이 다시 생기지 않게 감지 훅을 붙였다.

## 1. 배지 누락 원인과 수정

- **`大阪24区ガールズ～2027お正月特別編成～`**: 프로필 별칭(aliases · aliasOf)이 `大阪24区ガールズ`(rank 689 · 地下 #630)로 매핑돼 있는데,
  `team-card.js` 의 `chipRankInfo()` 는 `idol_member_followers_web.json` teams 를 정규화 이름으로만 찾아 별칭 라벨 칩의 배지가 빠졌다.
  → `data/team_alias_index.json`(별칭 정규화 키 → 정본 정규화 키 · 27KB)을 `idol_teams_web.py` 가 매 동기화마다 `idol_teams.json` 에서 파생 생성하고,
  `team-card.js` `loadFollowers()` 가 랭킹 데이터와 함께(실패해도 무시) 받아 `followerTeamMap` 에 별칭 키를 채운다.
  `∼` U+301C · `～` U+FF5E · 공백 · 괄호 차이는 `normName`(NFKC 소문자 + 문자·숫자만)이 같은 키로 합친다.
  팀 정본 `teamKey`도 정규화 키로 등록해 `新生★大阪24区ガールズ` 같은 표기 차이를 막았다.
- **`Charlotte` · `Love U`**: 프로필에 링크는 있었지만 memberProfiles 가 비어 있어 X 랭킹(`idol_member_followers.json` teams)에 못 들어왔고, 그래서 `idol_sns_totals.json` 에도 없었다.
  - `Charlotte`(大阪 · teamId `tgukcts`): 기존 links 가 도쿄 `シャルロット`(ユースプロダクション) 계정(@Charlotte_ljus_·charlotte_ljus_)과 애니 'Charlotte' 로고 사진으로 잘못 연결돼 있던 것을 공식 X `@Charlote2025`(1,062) · YouTube `@charlotte-0208` · TikTok `@charlotte_debut0208` · lit.link `charlotte00000000` 로 정정하고, 공식·멤버 5명 X 실측(fxtwitter 2027-01-02 · 御伽零夏 1,921 · 綺咲朝香 2,432 · 紫 831 · 有栖雪桜 620 · 城鐘結稀 333)을 반영했다. 합계 6,137 · rank 981 · 地下 #922.
  - `Love U`(大阪 · teamId `tsmnjv5`): 공식 X `@loveu_official_`(281) · 공식 YouTube(34 — 기존 스냅샷) · TimeTree 를 추가, 멤버 2명 X 실측(あい 557 · うゆ 481) 반영. 합계 1,038(+YT 34 = 1,072) · rank 1,494 · 地下 #1,435.
  - `idol_member_followers.json/web` (members 7,303→7,310 · teams 1,555→1,557) · `idol_member_sns.json/web` · `idol_sns_totals.json` (teams 1,617→1,619 · x 1,555→1,557 · youtube 1,208→1,209) · `idol_teams.json/web` · `team_social.json` 재생성.
- **전/후 배지 커버리지(정적 카드 16,214칩 = 인라인 40카드 533칩 + 청크 2,898카드 15,681칩)**
  - 전: 직접 매칭 8,694칩(53.6%) → 후: 10,872칩(67.1%). 별칭 복구 2,178칩 · 고유 칩 이름 822개 · 정본 팀 286팀 · 카드 458장(청크) + 첫 화면 1장.
  - `超！Lovely 新春 CIRCUIT SP`: `大阪24区ガールズ～2027お正月特別編成～` → `地下 #630` · `Charlotte` → `地下 #922` · `Love U` → `地下 #1435`.

## 2. 참고: CIRCUIT 카드 `チーム情報` 칩

`女性 · 地下 · メジャー · ロック · かわいい系 · 王道系` 는 35팀+ 서킷 페스 출연진 전체의 teamAttrs 합집합(성별·구분·장르)이라 정상 동작이다. (수정하지 않음)

## 3. SNS 합계 누락 자동 감지 훅 (세나님 추가 승인)

- `scripts/export_missing_sns_totals.py` → `data/targets/missing_sns_totals.json` (0크레딧 · 표준 라이브러리).
  - 팀 프로필에 공식 X · Instagram · TikTok 링크가 있는데 `idol_sns_totals.json` 에 없는 팀을 `missing` / 가드(K-POP·excludeFromRanking·비아이돌·보호) `guarded` 로 분류해 기록한다.
  - 별칭(aliases · aliasOf · team_ids merged · `〜`/`～` 정규화 키 일치)으로 정본 팀이 이미 합계에 있으면 `aliasMapped` 로 분리해 **오탐하지 않는다**(누락 건수에서 제외). 괄호 접미사 등 이름만 다른 별칭 중복 후보는 `aliasDuplicateCandidates` 로 따로 보고.
  - `sync_idol_stay.py` 의 `MISSING_SOLO_SNS` 바로 뒤에서 매 동기화마다 자동 실행(`MISSING_SNS_TOTALS missing=… guarded=… aliasMapped=…` + `::warning::` 한 줄). `.github/workflows/` 무변경 · 라이브 `https://oshiste.com/data/targets/missing_sns_totals.json`.
  - 현재 요약: **withLinks 2,220 · inTotals 1,613 · missing 542(X 508 · IG 252 · TT 221) · guarded 65 · aliasMapped 0 · aliasDuplicate 0 · youtubeOnly 75**. (Charlotte·Love U 는 반영 후 누락 0)
- 회귀 테스트: `tests/test_export_missing_sns_totals.py`(누락 감지 · `〜/～` 별칭 매핑 오탐 방지 · 가드 · 별칭 중복 후보 · 멱등) · `tests/test_team_alias_index.py`(인덱스 생성·파일 일치·CIRCUIT 별칭) · `tests/test_oshiste_act_chip_rank.cjs`(별칭 칩 배지 · 물결표 3종 · 별칭 인덱스 404 회귀).
