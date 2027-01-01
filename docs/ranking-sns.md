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

## 멤버 랭킹 SNS 기준 전환 칩 · 미니 순위 뱃지 · 2×2 그리드 (2027-01-01)

- **전환 칩**: 멤버 패널 상단 `종합 · X · Instagram · TikTok` 4칩 **단일 선택**(`data-rk-msns-mode`, 기본 `X`).
  - **개인 YouTube 는 전환 칩에서 뺀다** — 개인 채널 보유 멤버가 드물어서다. 그룹 랭킹 4칩(`data-rk-sns-plat`)은 그대로.
  - `종합` = `X+Instagram+TikTok` 실측값 합계 순위(3개 모두 ON 과 같은 상태). 결과 문구는 `종합(X+IG+TT)` 기준.
  - `X`(단독) = 기존 멤버 X 랭킹 그대로(증감 ▲/▼ · 기간 탭 주/월/분기/반년/연도 · 지역 순위).
  - `Instagram` · `TikTok` = 그 플랫폼 **실측값(>0)이 있는 멤버만** 후보로 내림차순 재정렬, 순위 번호 `1,2,3…` 도 그 플랫폼 기준.
  - **미수집·미개설(null/undefined/0)은 0 으로 맨 아래에 섞지 않고 제외**한다(가짜 0·가짜 순위 금지).
    안내 1줄: `#rk-member-sns-note` — 종합 "실측값이 없는 플랫폼은 합계에서 빼요" / 단일 "실측값이 있는 멤버만 순위에 넣어요. 미수집·미개설 멤버는 빼요."(KO·JA).
  - 내부 상태(`state.msnsSel`)는 기존 멀티 선택 엔진을 그대로 쓴다(`setMemberSnsSelection`·`toggleMemberSnsPlat` API 유지). 전환 칩 상태는 `memberViewMode()` 하나로 파생한다.
- **카드 안 미니 순위 뱃지**: `memberPlatRank(m, key)` → 각 플랫폼의 실측값 옆에 작은 알약 `#4`(`.sns-mini-rank` · `data-plat` · `data-rank`).
  - 순위 규칙은 그 플랫폼 기준 보드와 같은 번호 — 실측 보유자만 내림차순, 동률은 원래 rank 순(`rankMapByDesc`).
  - `tier` 필터(메이저/지하)가 켜져 있으면 그 안에서 다시 매긴다(보드 `scopedRank` 와 일치 · aria 도 `지하 X 1위`).
  - **미수집 플랫폼은 뱃지를 생략**한다(`0`·`-` 같은 가짜 순위 금지). 값은 `미수집 / 未収集` 그대로.
  - 꺼진(합계 제외) 플랫폼의 뱃지는 회색 톤(`.sns-plat-cell[data-on="0"] .sns-mini-rank`).
- **2×2 SNS 그리드** (`.rank-meta.sns-plat-grid` · `repeat(2, minmax(0, 1fr))`):
  - 멤버 SNS 카드의 `@handle · X · IG · TT` 를 2열 그리드로 정렬 — `[handle | X] / [IG | TT]`. flex-wrap 으로 1+3 으로 갈라지던 줄(IMG_5623)을 없앤다.
  - 좌표 칸은 모두 `min-width: 0` · 값(`.sns-plat`)·뱃지(`.sns-mini-rank`)는 `nowrap` — 좁으면 칸 안에서만 줄을 바꾼다(넘침 0).
  - 멤버 카드 그리드에서는 좁은 칸(320~390px)에 맞게 플랫폼 라벨을 **약칭 `X · IG · TT`** 로 쓴다(`snsPlatHtml(p, v, on, T, { short: true })`, title 은 전체 이름). 그룹 랭킹은 기존 전체 라벨.
  - `@handle` 은 한 칸(2×2)을 쓰고 길면 말줄임(ellipsis, title/aria 에 전체 핸들). `359px` 이하에서는 한 줄 전체(2칸)를 쓴다.
  - 그룹 랭킹(`snsMetaHtml`)은 그리드가 아니다(기존 flex 그대로).
- **에셋 버전**: `ranking.html` → `assets/ranking.css?v=20270101a` · `assets/ranking.js?v=20270101a`.
- **회귀 테스트**: `tests/test_oshiste_member_sns_platform_ranks_20270101.cjs` (전환 칩 정적 마크업 · 플랫폼별 재정렬/미수집 제외 · 미니 뱃지 순위/생략 · tier 재순위 · 2×2 그리드/CSS · JA · 하드코딩 금지).
- **확인 화면(320/360/390 · KO/JA)**: 전환 칩 4개 한 줄(줄바꿈·넘침 0) · `종합`/`Instagram`/`TikTok` 카드 2×2 그리드 · 미니 뱃지 · 320px 뱃지 줄바꿈 0 · 가로 넘침 0.

## 그 밖의 SNS 보드 규칙(요약)

- 멤버 랭킹 전환 칩: `종합` · `X` · `Instagram` · `TikTok` 4개(단일 선택 · 2027-01-01). 그룹 랭킹 칩: `[X]` · `[YouTube]` · `[Instagram]` · `[TikTok]` 4개(멀티 토글).
- 최소 1개 ON 가드(마지막 칩은 안 꺼짐) · 리셋(모두 더하기 ↔ X만 보기).
- 선택한 플랫폼의 **실측값만** 더해 순위를 다시 매기고, `미수집 / 未収集` 은 합계에서 뺀다(0 으로 표기하지 않는다).
- 결과 요약 문구의 `X+IG 기준` / `X+IG 基準` 이 그 카드들의 합계 기준이다.
