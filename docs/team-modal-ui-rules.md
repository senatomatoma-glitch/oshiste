# 팀 모달 공통 UI 규칙 (`assets/team-card.css` · `assets/team-card.js`)

2026-12-31 세나님 지시 **#118216**(IMG_5564) · **#118239**(IMG_5566 `ちっぽけほのか`) 확정 내용.
팀 모달(`OshisteTeamCard`)을 쓰는 전 팀 공통 규칙이고, 개별 팀·`data/` 를 고치지 않고 공통 파일 한 곳만 고친다.

1. **소개글 줄바꿈** — `.tc-bio` 는 `overflow-wrap: break-word` · `word-break: keep-all`(한국어 어절) · `line-break: strict`, 일본어(`html[data-lang="ja"] .tc-bio`)는 `word-break: auto-phrase` 로 文節 단위에서 끊는다. `アイドルグルー / プ` 같은 단어 중간 깨짐 금지(지원하지 않는 브라우저는 `normal` 폴백).
2. **1인 팀 소개 문구** — `memberCount === 1` 인데 소개가 `「〇〇は△△を拠点に活動するアイドルグループ。現在1人で活動中。」` 패턴이면 `「〇〇は△△を拠点に活動するソロアイドル。」` 로 정규화한다(KO 는 `「1인 솔로 아이돌」`). `team-card.js` `soloBioText()` 가 표시 시점에 처리한다. **2026-12-31 추가(아이미 QA 파트 B P1)**: 데이터(`data/idol_team_profiles.json` · `data/idol_teams.json`)와 생성기(`sync_idol_stay.solo_idol_bio_ja/ko` · `sync_team_profiles._solo_idol_bio_ja`)에서도 먼저 정규화하므로 표시 결과는 같고, 1인 근거(`現在1人で活動中` · `メンバー1人` · `1人組アイドルグループ`)가 없는 다인조 그룹(bae<3 · CoCoRo学園 · 千愛ももこ)은 건드리지 않는다. 회귀 테스트: `tests/test_oshiste_20261231_solo_meta_fix.py`.
3. **멤버 그리드 정렬** — `data-count="1"`·`data-count="2"` 인 `.tc-mp-grid` 는 `justify-content: center` 가운데 정렬(칸 너비는 3열과 같은 `calc((100% - 16px) / 3)`), 3명 이상은 기존 `repeat(auto-fill, minmax(94px, 1fr))` 3열 유지. 인원 수는 `renderMemberProfiles()` 가 `data-count` 로 넘긴다.
4. **메타 행 간격** — `.tc-meta-row` 는 `justify-content: flex-start; gap: 10px`, `.tc-meta-val` 은 `margin: 0`(dd 기본 `margin-inline-start: 40px` 제거), `.tc-meta-key` 는 글자 길이에 맞춘다(과다 `min-width` 제거) → `活動拠点` 과 `東京` 사이 10px.

회귀 테스트: `tests/test_oshiste_team_modal_ui_rules.cjs` — 위 CSS 규칙 + `ARIStoCRAT`(2인) · `ちっぽけほのか`(1인 · `ソロアイドル`) · `絶対少女`(9인 3열) 렌더 단언 + 전 1인 팀의 `1人`+`グループ` 모순 0건.

## 5. 멤버 카드 개인 SNS 아이콘 · 플랫폼별 팔로워 순위 (2026-12-31 세나님 `#118426`~`#118445` · `#118458`)

- **개인 SNS 아이콘 버튼** — `memberProfiles` 의 `xUrl` · `instagramUrl` · `tiktokUrl` 중 있는 것만 같은 크기(`26×22`)의 작은 아이콘 버튼으로 한 줄에 나란히 싣는다(`.tc-mp-sns-row` = `flex-wrap: nowrap; gap: 4px; justify-content: center`). 링크가 없는 플랫폼은 버튼도 빈칸도 없고, `hidePhotosAndMemberX` 팀·제외 멤버(`excludeFromRanking` · `excludeFromPromotion`)는 전부 숨긴다.
- **플랫폼별 팔로워·순위 미니 배지** — `data/idol_member_sns.json`(전 멤버 6,996명)을 모달을 열 때 지연 로드해 플랫폼마다 **표준 경쟁 순위**(동률 = 공동 순위, 다음 순위는 건너뜀 `1 · 2 · 2 · 4`)를 계산하고, 한 플랫폼당 한 줄씩 미니 배지로 보여 준다: `X 57.4万 #3` · `IG 107万 #1` · `TT 82.6万 #4`. 수집된 플랫폼만 표시하고 미수집(`null`)은 생략한다. `X` 랭킹에 미수록이어도 링크가 있으면 아이콘 버튼은 보인다. 데이터가 없으면 기존 `idol_member_followers.json` X 랭킹 배지 하나로 폴백한다.
- **3열 `103px` 칸 규칙** — 배지는 `.tc-mp-rank` `9.5px` · 좌우 패딩 `6px` · `white-space: nowrap`, 아이콘 줄은 `gap: 4px` 로 `overflowX > 0` 없이 들어간다.

회귀 테스트: `tests/test_oshiste_team_modal_member_sns.cjs`.

## 6. `not_found` 확정 SNS 링크 아이콘 자동 숨김 (2026-12-31 세나님 `#118766`~`#118800` · `#118821`)

- 수집 결과에서 **`status == "not_found"` 로 확정된 URL만** `data/sns_not_found.json` 에 담아 두고(`scripts/build_sns_not_found.py`), `team-card.js` 가 모달을 열 때 lazy fetch 해서 **팀 공식 SNS 아이콘 버튼(`team`: X·Instagram·YouTube·TikTok, `snsLinksFor`·`renderLinks`)과 멤버 카드 개인 SNS 아이콘(`member`: Instagram·TikTok, `memberSnsIconRow`)을 같은 URL 이면 숨긴다**. `failed`·`private`·`pending`·계정 존재가 확인된 gated(209002)·오기 교정으로 살아난 URL 은 목록에 넣지 않는다(아이콘 유지). 멤버 카드 TikTok 아이콘은 흰 바탕에서 사라지던 흰 음표를 진한 검정 `#111111` 음표로 바꾼 `MEMBER_TIKTOK_ICON_SVG` 를 쓴다.

회귀 테스트: `tests/test_oshiste_team_modal_member_sns.cjs` · `tests/test_oshiste_sns_not_found.py`.

## 7. 줄바꿈 공통 규칙 — 팀명 · 멤버명 · 보호 안내문 · 하단 안내 (2026-12-31 유키 QA 파트D P2 · 390px)

유키 QA 파트D P2 3건. 개별 팀명·개별 이름을 하드코딩하지 않고 `assets/team-card.css` 공통 규칙 한 곳으로 막는다.

- **보호 안내문 `.tc-privacy-notice`** — 「小学生メンバーのプライバシー保護のため、写真とメ / ンバーのXリンクは…」처럼
  카타카나 단어 중간에서 끊기던 것을 `word-break: keep-all; line-break: strict`(KO 어절 유지) +
  `html[data-lang="ja"]` 에서 `word-break: auto-phrase`(文節 단위 · 미지원 브라우저는 keep-all 폴백)로 정리.
- **팀명 `.tc-name`** — 「Croire Grato-クログ / ラ-」 → `Croire Grato-` / `クログラ-`
  (`keep-all` + JA `auto-phrase`, `overflow-wrap: anywhere` 는 한 줄을 넘는 긴 이름의 비상 줄바꿈).
- **멤버명 `.tc-mp-name` · `.tc-member-chip`** — 「吉田 綾乃クリステ / ィー」 → `吉田` / `綾乃クリスティー`.
  같은 공통 규칙을 멤버 카드 이름과 멤버 이름 칩에 함께 적용.
- **하단 안내 `.tc-note`** — 「…確認してくだ / さい。」 「…くださ / い。」 처럼 마지막 줄에 한 글자만 남던 것을
  `text-wrap: balance`(두 줄 길이를 고르게 분배) + 위 공통 줄바꿈 규칙으로 정리.
  → `公開公式情報をもとに掲載・最新情報は` / `公式リンクで確認してください。`
- 캐시 버스터: `assets/team-card.css?v=20261231d` · `assets/team-card.js?v=20261231d`
  (`idol-stay.html` · `config/idol_stay_template.html` · `ranking.html` 같은 버전).

회귀 테스트: `tests/test_oshiste_qa_partd_p2_20261231.cjs`.

## 8. 1인 솔로 본인 팀(멤버명 == 팀명) — 중복 「👥 メンバー 1人」 박스 접기 (2027-01-01 IMG_5640 `松山あおい`)

`松山あおい`처럼 **1인 팀(`memberCount === 1` · `memberProfiles` 1명)이면서 멤버명이 팀명과 같은 팀**은
헤더(프사 · 이름)와 「👥 メンバー 1人」 박스가 **같은 사진 · 같은 이름**을 두 번 그리던 문제.

- `team-card.js` `soloSelfMember(team, list)` — `memberProfiles` 가 1명이고 `team.memberCount === 1` 이며
  `normName(멤버명) === normName(팀명)`(JA 이름이 없을 때만 KO 음역 비교) → **솔로 본인 팀**.
- 이 팀은 `renderMemberProfiles()` 가 `.tc-member-profiles` 박스(제목 · `1人` 칩 · 사진 그리드 · 이름)를 **그리지 않는다**.
- **정보는 잃지 않는다** — `soloSelfExtra()` 가 헤더에 없는 것만 `.tc-solo-extra` 한 줄로 남긴다:
  · 멤버 순위 뱃지(`X 2.7万 #407` · `IG 6.4万 #176` · `TT 23.9万 #62`) — 있으면 그대로
  · 멤버 개인 SNS 링크 — 팀 공식 SNS 아이콘 줄(`snsLinksFor`)에 **같은 URL 이 이미 있으면 반복하지 않고**, 팀 아이콘에 없는 링크만 아이콘으로 남긴다.
  · 남길 것이 하나도 없으면 `.tc-solo-extra` 자체를 그리지 않는다.
- 그대로 두는 것: 2명 이상 그룹 모달 · 1인 팀이지만 멤버명 ≠ 팀명인 팀(예: `ミライスカート*` → `井上由麻`) · 초등학생 보호(`hidePhotosAndMemberX` · 제외 멤버) → `.tc-member-profiles` 기존 그대로.
- 캐시 버스터: `assets/team-card.css?v=20270101b` · `assets/team-card.js?v=20270101b`.

회귀 테스트: `tests/test_oshiste_20270101_solo_self_modal.cjs` · `tests/test_oshiste_team_modal_ui_rules.cjs` · `tests/test_oshiste_team_modal_member_sns.cjs`.

## 9. 멤버 표시 순서 — SNS 팔로워 합계 내림차순 (2027-01-02 세나님 #126910)

「팀안에서도 에스엔에스 숫자 합이 제일 많은 숫자 순으로 앞에 세워줘」 — 팀 모달 「メンバー」 그리드의 **표시 순서만** 바꾼다.

- `team-card.js` `memberSnsTotal(m, team)` — 멤버의 SNS 팔로워 합계(실측값 `>0` 만) =
  `idol_member_sns.json` 레코드에서 **X**(`xUrl` 핸들 일치 시) + **IG**(`instagramUrl` 있을 때) + **TT**(`tiktokUrl` 있을 때).
  레코드가 없으면 `idol_member_followers.json` 의 X `followers` 로 폴백. 숫자가 없으면 `null`(미수집).
- `sortMemberProfilesBySns(list, team)` — 합계 내림차순, **미수집·초등학생 보호(`restricted`)는 뒤로**, **동률·미수집끼리·전부 미수집인 팀은 기존 공식 순서**(안정 정렬).
- 적용 지점: `renderMemberProfiles()` 의 `list = sortMemberProfilesBySns(list, team)` 한 곳(팀 모달). **`data/idol_team_profiles.json` · `idol_teams.json` 의 `memberProfiles` 원본 배열 순서는 바꾸지 않는다** — 표시용 정렬만 한다. 초등학생 보호 팀·솔로 본인 팀 접기(`soloSelfMember`)·1~2인 가운데 정렬(`data-count`)은 그대로.
- 데이터 도착 순서: 모달을 열면 `idol_member_sns.json`(lazy) · `idol_member_followers.json` 이 도착할 때마다 다시 그려지고, 합계가 계산되는 순간부터 정렬된 순서로 보인다(도착 전엔 공식 순서).
- 예: `Red Radiance` → `西萌葉`(131,458) · `Chara`(54,524) · `小見山沙空`(20,854) · `星宮ほのか`(20,139) · `柚谷双葉`(7,539) · `茉音華`(4,248) — 공식 순서(`Chara`·`茉音華`·`星宮ほのか`·`柚谷双葉`·`西萌葉`·`小見山沙空`)는 데이터에 그대로 남는다.
- 캐시 버스터: `assets/team-card.js?v=20270102a` (CSS 변경 없음).

회귀 테스트: `tests/test_oshiste_20270102_redradiance_photos_member_sort.cjs` · `tests/test_oshiste_team_modal_member_sns.cjs` · `tests/test_oshiste_20270101_ochamental_wbr.cjs` (표시 순서 기대값 갱신).
