# 📰 아이돌 뉴스 (`news.html` · `data/idol_news.json`) — 토큰 0 자동 수집

2026-12-28 세나님 지시("오시스테에 아이돌 관련 뉴스를 붙여라 · 기본적으로 시스템도 토큰 0으로 운영").
`scripts/fetch_idol_news.py` 가 공개 RSS/Atom 피드만 읽어 `data/idol_news.json` 을 만들고,
`.github/workflows/update-idol-news.yml` 이 3시간마다(`cron: 0 */3 * * *`) 돌린다.
LLM 요약·번역·유료 API 없음. 소스는 실측 200 OK 인 8곳. 기사 제목·요약은 일본어 원문 그대로 보여 준다.

## 소스 (정식 공개 RSS/Atom 만 · 2026-12-28 robots.txt/공개 여부 확인)

| 매체 | 피드 URL | 성격 | robots.txt / 공개 여부 |
|---|---|---|---|
| IDOL REPORT.com | `https://idol-report.com/feed/` | 아이돌 전문 | `User-agent: *` /wp-admin·관리 파일만 차단 → 피드 허용 |
| GIRLS特区!! | `https://www.girlstokku.jp/rss.xml` | 여성 아티스트·아이돌 전문 | `Allow: /` · robots 주석에 `RSS feed: https://www.girlstokku.jp/rss.xml` 공식 안내 |
| GirlsNews | `https://girlsnews.tv/feed/` | 가희 엔터테인먼트 | /wp-admin·일부 json만 차단 → 허용 |
| ORICON NEWS 芸能 | `https://assets.wor.jp/rss/rdf/oricon/entertainment.rdf` | 연예(일반) | ORICON 이 배포하는 공식 RSS(RDF). `www.oricon.co.jp` 는 Cloudflare 로 robots.txt 조회 불가 |
| BARKS | `https://barks.jp/feed/` | 음악(일반) | `Disallow: /?s=`·관리 경로만 · sitemap.rss 공개 |
| エンタメラッシュ | `https://entamerush.jp/feed/` | 엔터 PR(일반) | WordPress 공개 피드 |
| ザ・テレビジョン | `https://www.tvlife.jp/feed` | TV(일반) | WordPress 공개 피드 |
| MusicVoice | `https://www.musicvoice.jp/feed/` | 음악(일반) | WordPress 공개 피드 |
| 音楽ナタリー | `https://natalie.mu/music/news.rss` | 음악(일반) | 공개 RSS 주소이지만 로컬·GitHub Actions 양쪽에서 AWS WAF `Human Verification` **405** → 소스에서 제외(억지 스크래핑 없음) |

- HTML 스크래핑 없음. 피드가 없거나 막힌 소스는 억지로 긁지 않고 그 소스만 건너뛴다.
- SPICE(`spice-api.eplus.jp`)는 `robots.txt` 가 `Disallow: /` 라 넣지 않았다. まんたんウェブ는 403, ガルポ! 등은 도메인 해석 불가로 제외.
- 일반(연예·음악) 매체는 제목에 **아이돌 키워드**(`IDOL_KEYWORDS`)가 있거나 팀 매칭이 될 때만 싣는다.
  `ライブ`·`グループ`·`メンバー`·`アルバム` 같은 범용어는 키워드에서 뺐다.

## 데이터 (`data/idol_news.json`, version 1)

```json
{"version":1,"updatedAt":"2026-12-28T05:00:00+09:00","items":[
  {"id":"n…","title":"…","url":"https://…","source":"BARKS","publishedAt":"2026-12-28T05:00:00+09:00",
   "summary":"RSS description 평문 140자 이내","image":"https://…(RSS 에 있을 때만)","teams":["乃木坂46"]}
]}
```

- `id` = URL 의 sha1 앞 11자리 + `n`. 중복은 id·URL 둘 다로 막는다.
- 날짜(RFC 822 · ISO 8601) 파싱 실패 항목은 건너뛴다. 시간은 전부 JST(`+09:00`).
- 새 기사 + 기존 기사를 합쳐 최신순 상위 **150건** 유지(`IDOL_NEWS_LIMIT` 로 조정).
- 모든 소스가 실패하면 기존 파일을 그대로 둔다. 내용이 그대로면 `updatedAt` 도 안 바꾸고 커밋하지 않는다.
- 파일을 실제로 바꿨을 때만 `sitemap.xml` 의 `news.html` `<lastmod>` 를 오늘(JST)로 올린다.

## 팀 매칭 (토큰 0)

`data/idol_teams.json` 의 팀 `name` 과 `aliases` 로 제목 문자열만 매칭한다.

- 2자 이하 이름 제외(`MIN_TEAM_NAME_LEN = 3`) · 범용어 제외(`GENERIC_TEAM_NAMES`: 主催ライブ·定期ライブ·ワンマンライブ·その他 등).
- 로마자로 시작·끝나는 이름은 단어 경계(`[0-9A-Za-z_-]`) 확인 — `Blu-ray` 안의 `ray` 는 `RAY` 로 잡지 않는다.
- 긴 이름부터 찾아 마스킹하므로 짧은 이름이 긴 이름 안에서 겹쳐 잡히지 않는다. `aliasOf` 중복 레코드는 뺀다.
- 결과는 `teams` 배열(정본 팀명). `news.html` 은 `idol-stay.html?team=<팀명>` 팀 페이지로 링크한다.

## 페이지 (`news.html`)

- 공통 헤더(hero-meta)·JA/KO 토글(`assets/landing.js`)·`lang-detect.js`·GA4(`G-G7CJCNWMYN`, `site_language` page_view)·JSON-LD(`WebSite` → `CollectionPage` → `BreadcrumbList`) 패턴.
- 상단 `最終更新: YYYY-MM-DD HH:MM JST` · 매체 필터 칩(전체 + 매체별 건수) · 최신순 카드(제목·매체·시각·짧은 설명·팀 칩·썸네일).
- 모바일 390×844 터치 타깃 44px 이상.
- 테스트: `tests/test_idol_news.py`.
