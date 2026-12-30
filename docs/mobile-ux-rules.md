# 모바일 UX 공통 규칙 (390×844 · 2026-12-31)

유키 QA 파트 D(`접수 큐` 2026-12-31 02:42 · P0 0 · P1 2 · P2 6)에서 나온 **P1 2건**을 고친 공통 규칙이다.
개별 팀명·개별 페이지를 하드코딩하지 않고 공통 CSS 한 곳과 템플릿(`config/idol_stay_template.html`)·생성 페이지(`idol-stay.html`)를 함께 고친다. `data/*.json`·`scripts/*.py` 는 건드리지 않는다.

## 1. 활성 조건 칩 스트립 — 「↺ 초기화 / リセット」 잘림 방지 (`idol-stay.html` · `config/idol_stay_template.html`)

- **증상**: 홈 `idol-stay.html` 390px에서 「⚡ 오늘의 오사카 지하」/「⚡ 今日の東京・地下アイドル」 프리셋을 적용하면 활성 조건 칩이 4개(지역·장르·시기·오늘) + 「↺ 초기화/リセット」 = **5개**가 되며, 리셋 칩 오른쪽이 화면 밖에서 잘려 「↺ リセ」만 보였다. 문서 `scrollWidth`는 390이라 가로 스크롤로도 볼 수 없었다(`overflow-x: auto` + 숨김 스크롤바).
- **규칙**: `.active-strip` 은 `display: flex; flex-wrap: wrap; overflow: visible; min-width: 0;` — 한 줄을 넘으면 **줄바꿈을 허용**한다. 가로 스크롤 숨김(`overflow-x: auto`)으로 다시 덮지 않는다.
- `.reset-chip` 은 `flex: 0 0 auto; margin-left: auto; white-space: nowrap;` 유지 — 다음 줄로 내려가면 오른쪽 정렬로 온전히 보인다.
- 칩 렌더(`renderActiveStrip()` · `activeFilterChips()` · `filterUiT().reset`)·문구는 그대로다. 템플릿과 생성 페이지의 CSS 규칙이 동일해야 재생성 때 되돌아가지 않는다.

## 2. 랭킹 팀명 칩 — 팔로워 수 위로 겹침 방지 (`assets/ranking.css`)

- **증상**: 멤버 랭킹 · 지역 東京 · 639위 愛瀬ゆめ 행에서 긴 팀명 칩 「恋に落ちる確率は限りなく低いが0じゃない」가 `white-space: nowrap` 으로 줄어들지 못하고 오른쪽 `.rank-figure` 팔로워 수 「1.5万」 위로 63px 넘쳐 숫자를 가렸다.
- **규칙**: `.rank-team` 은 공통으로 `display: inline-block; box-sizing: border-box; max-width: 100%; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; line-height: 20px; vertical-align: middle;` — `rank-line`(`flex-wrap: wrap`) 안에서 칩 폭을 제한하고 넘치면 말줄임(`…`). 높이는 기존과 같은 22px(20px + 1px 테두리 ×2).
- **모든 긴 팀명에 공통 적용**한다. 개별 이름 하드코딩 금지(`愛瀬ゆめ`·`恋に落ちる…` 를 CSS/HTML에 쓰지 않는다).
- 에셋 버전 쿼리: `ranking.html` → `assets/ranking.css?v=20261231d`(캐시 무효화). 랭킹 리다이렉트 `ranking-ja.html` 은 `ranking.html?lang=ja` 로 이어지므로 별도 수정 없음.

## 3. 확인 화면

- `idol-stay.html?lang=ja` / `idol-stay.html` (KO) 390×844 · 프리셋 大阪·東京 각각 → 활성 칩 5개, 리셋 칩 `resetClipped=false` · `scrollWidth == clientWidth`.
- `ranking.html?lang=ja` / `ranking.html` (KO) 390×844 · 멤버 랭킹 · 東京 → 639위 愛瀬ゆめ 팀명 칩 `ellipsis`, `.rank-team` 오른쪽 ≤ `.rank-figure` 왼쪽(겹침 0px), 東京 전 행 + 大阪 + 전체 행 넘침 0건.

회귀 테스트: `tests/test_oshiste_mobile_ux_p1_20261231.cjs`.
