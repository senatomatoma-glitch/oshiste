# 일본어 SEO · OG 정책 (2026-12-31 정리)

유키 QA 파트 D(`접수 큐` 2026-12-31 02:42 · P2)의
「일본어 진입 페이지 canonical 이 한국어 페이지 · hreflang 에 ja 없음 · sitemap 에 -ja 0개」,
「루트 `/` OG 한국어」 지적에 대해 **2026-12-28 T-395(`3df1dec4`) 결정을 다시 확인**하고
실제 상태를 기록해 둔다.

## 1. 사이트의 언어 기본값은 한국어(ko)다

- `assets/lang-detect.js`: `?lang=` → 저장값 → 브라우저 언어(`ja*`→ja, `ko*`→ko) → **④ 기본값 ko**.
  오사카의 한국어 기기 사용자(세나님처럼)를 일본어로 덮어쓰지 않기 위한 정책이다.
- `index.html`·`idol-stay.html` 의 정적 `<html lang="ko">`, `og:locale ko_KR`, canonical 은 루트
  `https://oshiste.com/` 하나뿐이다(홈 표준 URL). `idol-stay.html` 도 canonical 은 루트다.
- 일본어 사용자는 같은 URL 을 브라우저 언어 자동 판별로 일본어 화면으로 보고,
  X 공유는 **`-ja.html` 진입 링크**를 쓴다.

## 2. `-ja.html` 7장은 JS 리다이렉트 스텁이다 (T-395 유지)

| 스텁 | 도착(한국어) 페이지 | canonical |
| --- | --- | --- |
| `idol-stay-ja.html` · `index-ja.html` | `idol-stay.html?lang=ja` | `https://oshiste.com/` |
| `osaka-today-ja.html` | `osaka-today.html?lang=ja` | `…/osaka-today.html` |
| `rookies-ja.html` | `rookies.html?lang=ja` | `…/rookies.html` |
| `venues-ja.html` | `venues.html?lang=ja` | `…/venues.html` |
| `ranking-ja.html` | `ranking.html?lang=ja` | `…/ranking.html` |
| `free-live-ja.html` | `free-live.html?lang=ja` | `…/free-live.html` |

- 각 스텁은 약 4~5KB — `<h1>` 1개 + 안내 문단 1~2개 + `window.location.replace(...)` 뿐으로,
  **서버 사이드 본문이 일본어 전용이라고 할 만한 정적 콘텐츠가 없다**(실본문화 P0-3 전).
  그래서 2026-12-28 GSC 「중복 페이지, Google에서 사용자와 다른 표준을 선택함」 대응으로:
  - 스텁 `canonical` 은 도착(한국어) 페이지 → 위 표. `og:url` 은 스텁 자기 URL(X 카드용).
  - 스텁에는 `hreflang` 을 두지 않고, 한국어 페이지에도 `hreflang="ja"`(스텁 지목)를 두지 않는다.
  - `sitemap.xml` 에 `-ja.html` 을 넣지 않는다(25개 URL 전부 KO).
- 2026-12-31 유키 QA P2 는 "자기 자신 canonical · hreflang 상호 · sitemap -ja 추가"를 제안했지만,
  **스텁 실본문을 확인한 결과 7장 모두 JS 스텁**이라 위 T-395 정책을 그대로 유지한다
  (GSC 중복 경고 재발 방지). JS 스텁은 `robots.txt` Allow 유지(X 카드).
- 진짜 일본어 전용 본문 페이지(실본문화 P0-3)가 생기면 그때 그 페이지에만 self-canonical ·
  `hreflang="ko"` ↔ `hreflang="ja"` 상호 · `x-default` · sitemap 을 연결한다.

## 3. 루트 `/` OG — 정적 기본 KO, JS 가 ja 일 때만 OG 도 일본어 카드로

- `index.html` 정적 `<head>`: `og:title`·`og:description`·`og:locale` 모두 한국어(ko_KR) +
  `og:locale:alternate ja_JP` · `og:image assets/og-image.png`(캐릭터 카드, 1200×630).
  12-24 결정대로 `og-image.png` 두 카드 모두 推しステ 브랜드 카드다.
- `index.html` 인라인 스크립트: `lang === "ja"` 로 판별되면(?lang=ja · 저장값 · 브라우저 언어)
  JS 를 실행하는 쪽에 한해 `og:locale → ja_JP`, `og:locale:alternate → ko_KR`,
  `og:image`/`twitter:image → assets/og-image-ja.png`, `og:image:alt`/`twitter:image:alt` 를 일본어로 바꾼다.
- **정적 GitHub Pages 한계**: X/Twitterbot 같은 SNS 크롤러는 JS 를 실행하지 않으므로
  루트의 정적 KO 메타를 그대로 읽는다. `?lang=ja`·`?tab=sns` 같은 쿼리로 서버 OG 를 바꿀 수 없다.
  → **일본어 공유는 기존대로 `-ja.html` 진입 링크**(`ranking-ja.html?tab=…` 등)를 쓴다.
  언어별 서버 분기는 Cloudflare 전환(IP/언어 헤더) 같은 별도 기반이 필요하다(미도입).
- `?tab=sns` 의 「SNS 합계」 전용 미리보기 문구는 정적 쿼리 분기가 불가능해
  전용 정적 진입 페이지가 필요하다 — **2027-01-02 P2(4) 로 구축**: `ranking-sns.html`(KO) ·
  `ranking-sns-ja.html`(JA) 이 그 역할을 맡는다(아래 5절).

## 4. 검증

- `tests/test_oshiste_qa_partd_p2_20261231.cjs` (Node) — 7장 스텁 canonical→KO · hreflang 없음 ·
  sitemap `-ja` 0건 · 루트 OG 정적 KO + JS ja 분기 · 줄바꿈 공통 CSS 규칙.
- `tests/test_oshiste_seo_canonical_sync.py` (Python) — T-395 정책 기존 그대로.

## 5. `?tab=sns` 전용 정적 OG 진입 페이지 — `ranking-sns.html` · `ranking-sns-ja.html` (2027-01-02 · P2(4))

유키 QA 파트 D P2(4) 「`?tab=sns` 공유 미리보기가 일반 랭킹 문구」 대응. 정적 GitHub Pages 는
쿼리(`?tab=sns`)로 서버 OG 를 바꿀 수 없으므로, SNS 합계 전용 OG 메타를 가진 정적 진입 페이지 2장을 둔다.

| 페이지 | 언어 | og:title | OG 이미지 | 이동 |
| --- | --- | --- | --- | --- |
| `ranking-sns.html` | ko | 오시스테 · 📊 그룹 SNS 합계 랭킹 (X·YouTube·Instagram·TikTok) | `assets/og-image.png` | `ranking.html?tab=sns` |
| `ranking-sns-ja.html` | ja | 推しステ · 📊 グループSNS合計ランキング（X・YouTube・Instagram・TikTok） | `assets/og-image-ja.png` | `ranking.html?tab=sns&lang=ja` |

- 두 페이지 모두 T-395 스텁 정책을 따른다: `canonical` → 도착(한국어) 페이지 `https://oshiste.com/ranking.html`,
  `og:url` → 자기 URL, `hreflang` 없음, `sitemap.xml` 미등재, `robots.txt` Allow(X 카드용), `noindex` 없음.
- 본문은 h1 1개 + 안내 1~2문단 + `window.location.replace(...)` 뿐인 JS 리다이렉트 스텁이며,
  들어온 쿼리(예: `sns=all` 등)는 보존하고 `tab=sns`(+ JA 는 `lang=ja`)를 붙여 보낸다.
- `?tab=sns` 는 2026-12-30 통합 이후 `ranking.html` 의 그룹 랭킹(`teams`) 탭을 여는 호환 값이다.
- 앞으로 SNS 합계(그룹 랭킹) 화면을 X 에 공유할 때는 일반 `ranking.html` 대신 이 두 진입 URL 을 쓴다.
- 회귀 테스트: `tests/test_oshiste_20270102_ranking_sns_og.cjs`.
