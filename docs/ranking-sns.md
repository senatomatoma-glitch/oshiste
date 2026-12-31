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

## 그 밖의 SNS 보드 규칙(요약)

- 멤버 랭킹 칩: `[X]`(기본 ON) · `[Instagram]` · `[TikTok]` 3개, 그룹 랭킹 칩: `[X]` · `[YouTube]` · `[Instagram]` · `[TikTok]` 4개.
- 최소 1개 ON 가드(마지막 칩은 안 꺼짐) · 리셋(모두 더하기 ↔ X만 보기).
- 선택한 플랫폼의 **실측값만** 더해 순위를 다시 매기고, `미수집 / 未収集` 은 합계에서 뺀다(0 으로 표기하지 않는다).
- 결과 요약 문구의 `X+IG 기준` / `X+IG 基準` 이 그 카드들의 합계 기준이다.
