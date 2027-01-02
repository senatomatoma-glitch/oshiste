# 랭킹 · SNS 플랫폼 표시 규칙 (멤버 랭킹 · 그룹 랭킹)

`ranking.html` 의 두 탭(`👤 멤버 랭킹` · `👥 그룹 랭킹`)이 공유하는 SNS 표시 규칙이다.
공통 CSS(`assets/ranking.css`) 한 곳 + 공통 JS 함수(`assets/ranking.js` `snsPlatHtml`) 하나로 막는다.
개별 멤버·팀 이름은 하드코딩하지 않는다.

## 꺼진(비선택) 플랫폼 표시 — #119238 (2026-12-31)

- **문제**: 상단에 `X+IG 基準` 처럼 선택된 플랫폼 기준이 뜨는데, 카드 안에는 꺼진 플랫폼(예: TikTok) 수치도 그대로 보여 합계가 헷갈렸다
  (예: 꺼진 TikTok 값을 더하면 순위가 바뀌는 멤버가 보임).
- **규칙**: `X` / `Instagram` / `TikTok`(멤버) · `X` / `YouTube` / `Instagram` / `TikTok`(그룹) 중 **꺼진 플랫폼**은
  - 값이 있으면: `.sns-plat.off` **흐림**(`opacity: 0.36`) + **회색 톤**(`filter: grayscale(1)` · `#9C9096`) +
    작은 **`합계 제외`(KO) / `合計外`(JA)** 태그(`.sns-off-tag`) — 합계에 들어가지 않음을 한눈에 보여 준다.
  - 미수집이면: `.sns-plat.off.uncollected` + `미수집 / 未収集` (이미 합계 밖 표기라 태그는 생략).
  - 꺼진 플랫폼의 값+태그는 `.sns-plat-unit` 으로 묶어 다른 줄로 떨어지지 않게 한다(`inline-flex` · `white-space: nowrap`).
  - 태그는 `.sns-plat` 의 형제라서 `opacity: 0.36` 에 묻히지 않는다(읽힌다).
- **켜진 플랫폼**은 `.sns-plat.on` — 진하게, 태그 없음, 합계에 포함.
- **일관성**: 멤버 랭킹(`memberSnsMetaHtml`)과 그룹 랭킹(`snsMetaHtml`) 모두 같은 `snsPlatHtml(p, v, on, T)` 를 호출한다.
  그룹 랭킹도 이전에는 흐림만 있고 라벨이 없어서 이 규칙으로 함께 맞췄다.
- **X 단독 ON**(각 탭의 기본·레거시 행)에서는 플랫폼 값 줄 자체가 없다(기존 행 그대로).
- **라벨 STR**: `STR.ko.snsExcluded = "합계 제외"`, `STR.ja.snsExcluded = "合計外"`.
- **에셋 버전**: `ranking.html` → `assets/ranking.css?v=20261231e` · `assets/ranking.js?v=20261231b`.
- **회귀 테스트**: `tests/test_oshiste_ranking_excluded_119238.cjs`
  (공통 함수 1곳 · 이름 하드코딩 없음 · KO/JA 라벨 · X+IG / X 단독 / 3개 모두 ON · 그룹 랭킹 · 미수집 예외).
- **확인 화면(390×844)**: KO·JA 각각 `X+IG ON`(TikTok 흐림+합계 제외) · `X 단독`(레거시 행) · `3개 모두 ON`(태그 0) ·
  그룹 랭킹 `X+IG`(YouTube·TikTok 흐림+합계 제외), 가로 넘침 0.

## 멤버 랭킹 SNS 멀티 토글 복원 · 미니 순위 뱃지 · 2×2 그리드 · 合計外 미꺾임 · 뱃지 색 (2027-01-01)

- **멀티 토글 칩 복원 (#125440~)**: 8245c3af 가 `종합 · X · Instagram · TikTok` 단일 선택(radio)으로 덮어썼던 것을
  2026-12-31 #118129 그대로 되돌렸다 — `X` · `Instagram` · `TikTok` 3개 **자유 ON/OFF 토글** + **`3개 모두 더하기` 리셋**(`#rk-msns-plat-reset`).
  - 개인 YouTube 는 멤버 칩에서 제외(그룹 랭킹 4칩은 그대로).
  - `[X]` 단독 = 기존 멤버 X 랭킹 그대로(증감 ▲/▼ · 기간 탭 · 지역 순위) / `[IG]`·`[TT]` 단독 = 그 플랫폼 실측값(>0)이 있는 멤버만 후보로 내림차순 / 2개 이상 ON = 선택한 플랫폼 실측값 합산·재순위.
  - `X+IG`, `X+TT`, `IG+TT`, `X+IG+TT` 조합 전부 가능 — 결과 문구 라벨은 `memberSnsSelectionLabel()` 그대로(`X+IG` · `Instagram` …).
  - 미수집·미개설(null/undefined/0)은 0 으로 맨 아래에 섞지 않고 후보에서 제외(가짜 0·가짜 순위 금지).
  - 유지: 최소 1개 ON 가드(마지막 칩은 안 꺼짐) · `#rk-msns-plat-hint` · 리셋 라벨 `3개 모두 더하기 ↔ X만 보기`.
- **안내문 (#rk-member-sns-note)** — X 단독이면 숨김, 그 외 표시:
  - 단독(IG/TT): `Instagram 실측값이 있는 멤버만 순위에 넣어요. 미수집·미개설 멤버는 빼요.` / `Instagramの実測値があるメンバーだけをランキングに掲載します。未収集・未開設のメンバーは除きます。`(KO·JA)
  - 조합(2개 이상): `선택한 SNS 실측값만 더해 순위를 계산해요. '미수집'은 합계에서 빠져요.` / `選んだSNSの実測値だけを合計して順位を計算します。「未収集」は合計外です。`
  - **IMG_5634 줄바꿈 수정**: 동적 안내문도 `noteWrapHtml(text)` 문구 단위 `<span class="rk-nb">` 로 그려 `掲載しま / す。` 외톨이 줄바꿈을 막는다(`NOTE_PHRASES` 에 IG/TT 단독 문구 4종 등록).
- **카드 안 미니 순위 뱃지**: `memberPlatRank(m, key)` → 각 플랫폼 실측값 옆에 작은 알약 `#N`(`.sns-mini-rank` · `data-plat` · `data-rank`).
  - 순위 규칙은 그 플랫폼 기준 보드와 같은 번호 — 실측 보유자만 내림차순, 동률은 원래 rank 순(`rankMapByDesc`). `tier` 필터 안에서 다시 매기고 aria 도 `지하 X 1위`.
  - **미수집 플랫폼은 뱃지 생략**(`0`·`-` 같은 가짜 순위 금지).
  - **플랫폼별 파스텔 색 (#125506~)**: `X`=슬레이트(`#EEF2F6`·`#3E4F63`) · `Instagram`=로즈 핑크(`#FFE9F0`·`#AE2A5C`) · `TikTok`=민트/틸(`#E4F7F2`·`#126B58`) — 글자 명암비 ≥ 4.5.
  - 꺼진(비활성) 칸의 뱃지는 `filter: grayscale(1); opacity: 0.55` 로 채도를 낮춰, 켜진 플랫폼 뱃지가 또렷하게 돋보인다.
- **`合計外` 알약 미꺾임 (IMG_5634)**: 멤버 카드 2×2 칸에서는 꺼진 플랫폼의 `합계 제외 / 合計外` 알약을 **붙이지 않는다**(알약이 `#3`·`#4` 를 다음 줄로 밀어내던 원인).
  - 공통 함수 `snsPlatHtml(p, v, on, T, { short: true, noTag: true })` — 흐림(`.sns-plat.off`) + `title`/`aria-label` 에 `합계 제외 / 合計外` 를 넣어 알린다. 예: `title="X 574,381 · 합계 제외"`.
  - 그룹 랭킹(`snsMetaHtml`, opts 없음)은 기존처럼 `.sns-plat-unit` + `.sns-off-tag` 알약 유지.
  - `.sns-plat-cell` 은 `flex-wrap: nowrap` · `white-space: nowrap` · `min-height: 15px` — 값과 `#N` 뱃지가 절대 다른 줄로 꺾이지 않고, 미수집(뱃지 없는) 칸도 같은 높이.
  - 미수집 점선 밑줄은 `border-bottom` 대신 배경 점선(`repeating-linear-gradient`) — 1px 테두리 때문에 카드 높이가 48/49px 로 엇갈리던 것을 막아 2×2 그리드 높이를 칼정렬.
- **2×2 SNS 그리드** (`.rank-meta.sns-plat-grid` · `repeat(2, minmax(0, 1fr))`): `[handle | X] / [IG | TT]`, 모든 칸 `min-width: 0`.
  - 라벨은 약칭 `X · IG · TT`(title 은 전체 이름). `@handle` 은 한 칸(길면 ellipsis), 359px 이하에서는 한 줄 전체(2칸).
  - 그룹 랭킹(`snsMetaHtml`)은 그리드가 아니다(기존 flex 그대로).
- **에셋 버전**: `ranking.html` → `assets/ranking.css?v=20270101b` · `assets/ranking.js?v=20270102a`.
- **회귀 테스트**:
  - `tests/test_oshiste_member_sns_ranking.cjs` — 멀티 토글 조합·리셋·가드·지연 로드·지역 순위(2026-12-31 스펙 복원).
  - `tests/test_oshiste_member_sns_platform_ranks_20270101.cjs` — 멀티 토글 복원 · 조합 합산 · 미니 뱃지/tier · 2×2 그리드 · `合計外` 미꺾임(noTag·nowrap·title/aria) · 안내문 문구 단위 nowrap · 뱃지 3색·명암비 · JA.
  - `tests/test_oshiste_ranking_excluded_119238.cjs` — 그룹 알약 유지 · 멤버 카드 알약 0.
- **확인 화면(320/360/390 · KO/JA)**: 320/360/390 전 조합(X+IG · X+TT · IG+TT · X+IG+TT · IG 단독 · TT 단독)에서 값+뱃지 줄바꿈 0 · 가로 넘침 0 · 카드 높이 균일(390/360 = 48px, 320 = 66px) · JA 안내문 `掲載します。` 문구 단위 줄바꿈 · 뱃지 색 3종.

## 그 밖의 SNS 보드 규칙(요약)

- 멤버 랭킹 칩: `[X]` · `[Instagram]` · `[TikTok]` 3개(멀티 토글 · 2026-12-31 #118129 그대로 · 2027-01-01 복원). 그룹 랭킹 칩: `[X]` · `[YouTube]` · `[Instagram]` · `[TikTok]` 4개(멀티 토글).
- 최소 1개 ON 가드(마지막 칩은 안 꺼짐) · 리셋(모두 더하기 ↔ X만 보기).
- 선택한 플랫폼의 **실측값만** 더해 순위를 다시 매기고, `미수집 / 未収集` 은 합계에서 뺀다(0 으로 표기하지 않는다).
- 결과 요약 문구의 `X+IG 기준` / `X+IG 基準` 이 그 카드들의 합계 기준이다.
