# 팀 모달 공통 UI 규칙 (`assets/team-card.css` · `assets/team-card.js`)

2026-12-31 세나님 지시 **#118216**(IMG_5564) · **#118239**(IMG_5566 `ちっぽけほのか`) 확정 내용.
팀 모달(`OshisteTeamCard`)을 쓰는 전 팀 공통 규칙이고, 개별 팀·`data/` 를 고치지 않고 공통 파일 한 곳만 고친다.

1. **소개글 줄바꿈** — `.tc-bio` 는 `overflow-wrap: break-word` · `word-break: keep-all`(한국어 어절) · `line-break: strict`, 일본어(`html[data-lang="ja"] .tc-bio`)는 `word-break: auto-phrase` 로 文節 단위에서 끊는다. `アイドルグルー / プ` 같은 단어 중간 깨짐 금지(지원하지 않는 브라우저는 `normal` 폴백).
2. **1인 팀 소개 문구** — `memberCount === 1` 인데 소개가 `「〇〇は△△を拠点に活動するアイドルグループ。現在1人で活動中。」` 패턴이면 `「〇〇は△△を拠点に活動するソロアイドル。」` 로 정규화한다(KO 는 `「1인 솔로 아이돌」`). `team-card.js` `soloBioText()` 가 표시 시점에 처리하므로 `data/` 는 그대로다.
3. **멤버 그리드 정렬** — `data-count="1"`·`data-count="2"` 인 `.tc-mp-grid` 는 `justify-content: center` 가운데 정렬(칸 너비는 3열과 같은 `calc((100% - 16px) / 3)`), 3명 이상은 기존 `repeat(auto-fill, minmax(94px, 1fr))` 3열 유지. 인원 수는 `renderMemberProfiles()` 가 `data-count` 로 넘긴다.
4. **메타 행 간격** — `.tc-meta-row` 는 `justify-content: flex-start; gap: 10px`, `.tc-meta-val` 은 `margin: 0`(dd 기본 `margin-inline-start: 40px` 제거), `.tc-meta-key` 는 글자 길이에 맞춘다(과다 `min-width` 제거) → `活動拠点` 과 `東京` 사이 10px.

회귀 테스트: `tests/test_oshiste_team_modal_ui_rules.cjs` — 위 CSS 규칙 + `ARIStoCRAT`(2인) · `ちっぽけほのか`(1인 · `ソロアイドル`) · `絶対少女`(9인 3열) 렌더 단언 + 전 1인 팀의 `1人`+`グループ` 모순 0건.
