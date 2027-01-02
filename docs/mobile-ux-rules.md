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

## 4. 카드 제목 줄바꿈 · 회장/지도 줄 · 액션 버튼 줄 (2027-01-01 · IMG_5602)

세나님 모바일 캡처(`rookies.html` 390px)에서 나온 4곳을 공통 규칙으로 정리해 같은 카드 패턴을 쓰는 페이지에 함께 적용했다.

- **제목 끝 `!`/`!!` 한 글자 줄바꿈 금지**: 제목 CSS 는 `word-break: keep-all; overflow-wrap: break-word;` (`overflow-wrap: anywhere` 금지 — `DEBUT LIVE!` 의 끝 `!` 가 다음 줄로 떨어지던 원인).
  - **1차(속성 문자열)**: 공통 헬퍼 `oshiste_landing.protect_title()` — `!`/`！` 앞에 WORD JOINER(U+2060)를 넣고, 제목이 `!`/`!!` 로 끝나며 마지막 두 낱말이 영문·숫자면 그 사이 공백을 NBSP 로 바꿔 `data-ko`/`data-ja` 속성에 넣는다.
  - **2차(Safari 대응 · IMG_5606)**: iOS Safari(WKWebView)는 `overflow-wrap: break-word` 에서 U+2060 을 무시하고 `LIVE!!` 사이를 쪼개 마지막 `!` 만 다음 줄로 떨어뜨렸다. 그래서 공통 헬퍼 `oshiste_landing.protect_title_html()` 로 `DEBUT LIVE!!` 같은 마무리 구와 `!`/`！` 가 붙은 낱말 토막(`UP!!`, `무료！`, `あんすっ!`)을 `<span class="nw">…</span>`(`white-space: nowrap`)로 묶어 `data-ko-html`/`data-ja-html` 속성과 제목 안쪽 HTML 에 넣는다. `assets/landing.js` `applyLang()` 은 `data-ko-html`/`data-ja-html` 이 있으면 `textContent` 대신 `innerHTML` 로 바꿔 언어 토글 뒤에도 nowrap span 을 유지한다. 한 줄을 넘을 만큼 긴 토막(대략 전각 12자 초과)은 묶지 않아 가로 넘침을 막는다. 원본 데이터 JSON 은 바꾸지 않는다.
  - 적용: `rookies.html`(생성기 `oshiste_rookies.py`) · `free-live.html`(`oshiste_free_live.py`) · 랜딩 카드(`assets/landing.css` `.ev-artist` `.nw` · `oshiste_landing.py`) · `idol-stay.html` 카드 제목(`sync_idol_stay.py` `render_card` — 키워드 `<mark>` 와 nowrap span 을 함께 그리는 `highlight_idol_keyword_nowrap()`, 템플릿 `.nw` 기존 규칙 사용, 자동싱크가 청크를 다시 만들 때 반영).
- **회장 + Googleマップ 배치 통일**: `rookies.html` 카드 `.rk-meta` 는 세로 2줄 — ① 회장(`.rk-venue`) 자기 줄 ② 보조 줄(`.rk-meta-sub`) 왼쪽 시간/`공식 스케줄 확인`(`.rk-time`) + 오른쪽 `Googleマップ` 미니 칩(`.rk-meta .rk-link.map`, `margin-left: auto`, 32px). 카드 썸네일·회장명 길이와 상관없이 모든 카드가 같은 구조다. `idol-stay.html` 카드는 장소 줄을 2열 그리드로 둔다(아래 5번 · 2027-01-01 핫픽스 IMG_5609 로 `flex: 1 1 0` 을 대체) — 긴 회장명은 회장 칸 안에서만 줄바꿈되고 지도 칩은 오른쪽 같은 줄에 남는다.
- **액션 버튼 줄 가득 채우기**: `.rk-links` 의 각 버튼은 `flex: 1 1 auto; justify-content: center; padding: 0 10px; font-size: 11px; min-height: 36px` — 줄이 넘치면 각 줄을 가득 채워 마지막 버튼 하나만 왼쪽에 작게 남지 않는다. `venues.html` 의 `.venue-link` 도 모바일(≤599.98px)에서 같은 `flex: 1 1 auto` 컴팩트 규칙. `free-live.html` `.fl-links` 는 3버튼이 390px 한 줄에 들어가 그대로 둔다.
- **팀 CTA 문구 통일**: `rookies.html` `📅 이 팀 공연·숙소 보기` / `📅 このチームの公演・宿泊を見る` — 링크 `idol-stay.html?team=<팀명>` 이 팀 공연과 그 공연의 숙소 빈방을 함께 보여 주므로 JA 도 숙박을 포함한다. `ranking.js` 팀 링크 aria 도 `공연·숙소 보기` / `の公演・宿泊を見る` 로 맞췄다(팀 모달의 「다른 공연 보기」는 JA/KO 서로 일치해 유지).
- **점검 결과 실제 문제가 없던 곳**: `anniversary.html` · `ranking.html` · `news.html` · `top.html`(액션 줄이 flex-grow 로 이미 가득 참) 은 390px JA/KO 에서 제목 외톨이 줄·야경 문구 옆 지도·버튼 외톨이 없음. `free-live.html` · 랜딩 페이지는 `공식 스케줄 확인` 이 이미 회장 옆 일반 메타 톤(`.ev-time`/`.fl-time`)이고 지도는 별도 액션 줄이라 2·3번 문제 없음 — 1번(제목)과 free-live 버튼은 공통 규칙으로 점검만 했다.

회귀 테스트: `tests/test_oshiste_20270101_rookies_mobile_ui.py`.

## 5. 🚨 핫픽스 — 회장 + 지도 줄: `flex: 1 1 0` 금지, 2열 그리드 (2027-01-01 · IMG_5609)

- **증상**: 세나님 모바일 캡처(`idol-stay.html` 390px · `上月せれな NEW YEAR LIVE 2027` 카드)에서 `渋谷duo MUSIC EXCHANGE` 가 **한 글자씩 세로로 쌓여** 카드가 거대한 빈 공간(높이 ≈400px)으로 부풀고, `会場` 라벨은 가운데, `🗺️ Googleマップ` 칩만 아래 줄로 밀렸다. 40장 전 카드에서 같은 붕괴(회장 칸 폭 0px).
- **원인**: 4번에서 넣은 모바일(≤599.98px) `.meta-item.venue-item .meta-val { flex: 1 1 0 }`. `.meta-item` 은 `flex-wrap: wrap` 이고 라벨 `.meta-lbl { flex: 1 0 100% }` 이 첫 줄을 꽉 채우는데, **flex-basis 0 인 회장 칸은 "폭 0" 이라 라벨과 같은 줄에 그대로 들어가 버린다**(줄바꿈이 일어나지 않음). 그 줄의 남는 공간이 0 이라 flex-grow 도 0 → 회장명이 폭 0 칸 안에서 `overflow-wrap: anywhere` 로 한 글자씩 세로로 쌓임. 지도 칩은 다음 줄로 밀렸다. (iOS Safari·Chromium 둘 다 같은 계산.)
- **규칙**: 회장 줄을 **2열 그리드**로 둔다.
  - `.meta-item.venue-item { display: grid; grid-template-columns: minmax(0, 1fr) auto; column-gap: 6px; align-items: center; }`
  - `.meta-item.venue-item .meta-lbl { grid-column: 1 / -1; }` (라벨은 윗줄 전체)
  - `.meta-item.venue-item .meta-val { grid-column: 1; grid-row: 2; min-width: 0; }` (회장 칸이 남는 너비를 가득 쓰고 그 안에서만 줄바꿈)
  - `.meta-item.venue-item > .venue-map-link.meta-map, .meta-item.venue-item > .venue-guide-link.meta-map { grid-row: 2; margin-left: 0; justify-self: end; }` (지도·가이드 칩은 2열 오른쪽 같은 줄. 칩이 2개면 6px 간격으로 3열에 나란히 — auto 열)
  - **`flex-basis: 0` 금지** — `flex: 1 1 0` 계열 규칙을 다시 넣지 않는다. 라벨과 같은 줄로 넘어가 폭 0 이 된다.
- **좁은 폰(≤389.98px)**: 회장 칸이 좁아져 긴 회장명이 3줄로 부풀지 않게 회장명만 `12px·줄간격 1.3`, 칩 `9px·padding 2px 6px`, `column-gap: 4px`. JA 지도 칩(`🗺️ Googleマップ`)은 KO(`📍 지도`)보다 약 2배 넓어(≈89px vs ≈43px) `html[data-lang="ja"]` 회장명은 `11px`. 390px 이상은 기존 13px 그대로.
- **확인(실브라우저 · Chromium 390×844 · 320×844 · KO/JA · 전 40장)**: `.venue-item` 폭 336/266px · 높이 최대 55.9px(390 JA 2칩 카드), 최소 회장 칸 폭 112.9px(320 JA 2칩 카드) · 회장명 최대 3줄 · 가로 넘침 0. `渋谷duo MUSIC EXCHANGE` 는 390px 1줄. 데스크톱 규칙은 손대지 않는다.
- 생성 페이지(`idol-stay.html`) `<style>` 은 템플릿(`config/idol_stay_template.html`)과 바이트 동일하게 맞춘다(자동싱크가 템플릿으로 다시 그린다).

회귀 테스트: `tests/test_oshiste_20270101_venue_grid_hotfix.py` (정적 CSS 규칙 + Playwright 실브라우저 390/320 · KO/JA 전 카드 `width ≥ 100px · height ≤ 60px`, Playwright 없는 CI 는 skip).

## 6. 2027-01-02 T-380 잔여 — 5개 페이지 44px 터치 보완 실측 (390×844 · KO/JA)

유키 QA `T-374` P1 「5개 페이지(venues·anniversary·board·ads·shop) 44px 미만 터치 타깃」을 Chromium 390×844 로 다시 실측하고, 공통 CSS 를 덮지 않는 **페이지별 모바일(≤899.98px) 보완 규칙**을 각 CSS 끝에 넣었다(데스크톱 규칙 그대로).

| 페이지 | 실측 전(<44px) | 보완 후 | 주요 보완 |
| --- | ---: | ---: | --- |
| `venues.html` | 143 | **0** | `.venue-link` 38→44 · `.chip` 32→44 · `.hero-meta .hero-board` 36→44 · `.btn-prompt.secondary` 42→44 · `.home-btn` 40→44 · `.lang-btn` 38→44 · `.hero-brand.hero-home-link` 38→44 · `.footer-legal a` 18→44 · `.stay-airbnb` 신규(44) |
| `anniversary.html` | 71 | **0** | `.month-tab` 34→44 · `.btn-add`/`.btn-gb` 40→44 · `.btn-mini` 32→44 · `.link-src`/`.link-perf` 17→44 · 나머지 공통 항목 동일 |
| `board.html` | 49 | **0** | `.chip` 32→44 · `.link-chip` 34→44 · `.tab-btn` 41→44 · `.search-clear` 34→44 · 공통 항목 동일 |
| `ads.html` | 30 | **0** | `.nav > .nav-btn` 36→44 · `.lang-btn` 28→44 · `.foot a` 12→44 · `.home-btn` 40→44 |
| `shop.html` | 30 | **0** | `ads.html` 과 동일 |

- 측정: Playwright Chromium 390×844 · `?lang=ko`/`?lang=ja` · 보이는 `a[href]·button·input·select·textarea·[role=button]·[role=tab]·summary` 전수, 가로 넘침 `scrollWidth 390 == innerWidth 390` 전 페이지 0.
- 상단 네비 통일은 코드 검증(`tests/test_oshiste_nav_order.py` — 22개 페이지 탭 순서·`data-ko`/`data-ja` 쌍·3×2 모바일 그리드)이 통과한다.
- 회귀 테스트: `tests/test_oshiste_20270102_t380_touch44.py`.
