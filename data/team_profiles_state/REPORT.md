# 오시스테 팀 프로필 배치 — 스테이징 결과 리포트

- 생성 시각: 2026-12-27T23:27:56+09:00
- 산출물 폴더: `/workspace/work-idolwatch-search/oshiste/data/team_profiles_state` (라이브 data/assets 무수정)
- 스크립트: `scripts/sync_team_profiles.py` (증분 배치, `--limit N`, `sync_state.json`의 `lastProfileAttemptAt`)

## 1. contacts.csv 정확 매칭 → 공식 링크 일괄 보강 (`enriched_links.json`)

| 항목 | 수 |
|---|---:|
| idol_teams.json 전체 팀 | 4,511 |
| 이미 프로필 있음(기존 63) | 1,034 |
| 빈 팀(링크 없음) | 3,477 |
| **정확 매칭으로 링크 새로 채움** | **5** |
| 모호(중복 행 링크 충돌) 보류 | 1 |
| 이름만 확인(링크 없음) | 689 |
| contacts에 없음(매칭 불가) | 2,782 |

규칙: `_norm_name`(NFKC 소문자, 문자·숫자만) 완전 일치만. 부분일치·추측·퍼지 매칭 없음.

### 보류(ambiguous)
- Ill — 동일 정규화 팀명의 contacts 행들이 서로 다른 링크를 가짐 → 자동 채움 보류 variants=[['https://x.com/I_LL2022', '', '', '', 'https://www.tiktok.com/@ill_1015'], ['https://x.com/ill_idol', '', 'https://www.youtube.com/@Ill-chan', 'https://www.instagram.com/ill_idol/', 'https://www.tiktok.com/@ill_idol']]

## 2. 프로필 자동 수집 결과 (`enriched_profiles.json`, `images/*.webp`)

| 항목 | 팀 수 |
|---|---:|
| 수집된 프로필(상태 ok/partial) | 833 |
| 그룹 사진 확보 (`images/*.webp`) | 832 |
| 소개(bioJa) 확보 | 833 |
| 소개(bioKo, 사람 검수) 확보 | 0 |
| 멤버 목록 확보 | 826 |
| 멤버 사진 확보 팀(전원 사진) | 808 |
| 멤버 총원 / 사진 있는 멤버 | 4,304 / 4,286 |
| 공식 링크 1개 이상(확인분) | 675 |

### 상태 분포
ok=833

### 이번 실행
- 대상 5팀 · 성공(ok/partial) 4팀 · 실패/소스없음 1팀

## 3. NO♡AF 결과 (최우선)
- 아직 수집 안 됨 (다음 실행에서 최우선 처리)

## 4. 수집된 팀 목록 (eventCount 순)

| # | 팀 | eventCount | 상태 | 사진 | 소개JA | 소개KO | 멤버(사진/전체) | 링크 |
|---:|---|---:|---|---|---|---|---|---|
| 1 | MyDearDarlin’ | 17 | ok | ✅ | ✅ | — | 7/7 | 3 |
| 2 | マリークラウン | 16 | ok | ✅ | ✅ | — | 7/7 | 5 |
| 3 | My Dresscode | 12 | ok | ✅ | ✅ | — | 9/9 | 3 |
| 4 | BELLRING少女ハート | 11 | ok | — | ✅ | — | 5/5 | 3 |
| 5 | UniTia | 11 | ok | ✅ | ✅ | — | 7/7 | 5 |
| 6 | はいどーも！テラスマです！ | 11 | ok | ✅ | ✅ | — | 5/5 | 1 |
| 7 | SQRRL | 10 | ok | ✅ | ✅ | — | 4/4 | 5 |
| 8 | トウトイナ。 | 10 | ok | ✅ | ✅ | — | 4/5 | 1 |
| 9 | SAISON | 9 | ok | ✅ | ✅ | — | 7/7 | 2 |
| 10 | きゅ〜くる | 9 | ok | ✅ | ✅ | — | 8/8 | 1 |
| 11 | すてねこキャッツ | 9 | ok | ✅ | ✅ | — | 7/7 | 2 |
| 12 | アキシブproject | 9 | ok | ✅ | ✅ | — | 7/7 | 3 |
| 13 | セツナソウ | 9 | ok | ✅ | ✅ | — | 6/6 | 4 |
| 14 | 夜とメルク | 9 | ok | ✅ | ✅ | — | 4/4 | 2 |
| 15 | 擬人化にゃんた | 9 | ok | ✅ | ✅ | — | 1/1 | 5 |
| 16 | Cherie! | 8 | ok | ✅ | ✅ | — | 4/4 | 0 |
| 17 | HEAVENLY | 8 | ok | ✅ | ✅ | — | 6/6 | 3 |
| 18 | SEKAIE☆ | 8 | ok | ✅ | ✅ | — | 9/9 | 3 |
| 19 | めろでぃーぷれいす | 8 | ok | ✅ | ✅ | — | 5/5 | 0 |
| 20 | シュレーディンガーの犬 | 8 | ok | ✅ | ✅ | — | 5/6 | 5 |
| 21 | パラディーク | 8 | ok | ✅ | ✅ | — | 8/8 | 2 |
| 22 | 愛乙女★DOLL | 8 | ok | ✅ | ✅ | — | 8/8 | 2 |
| 23 | 純情のアフィリア | 8 | ok | ✅ | ✅ | — | 7/7 | 4 |
| 24 | LOVE SPEARS | 7 | ok | ✅ | ✅ | — | 4/4 | 1 |
| 25 | べるべっとセンテンス | 7 | ok | ✅ | ✅ | — | 7/7 | 0 |
| 26 | アップアップガールズ(仮) | 7 | ok | ✅ | ✅ | — | 7/7 | 4 |
| 27 | スターチスのラブレター | 7 | ok | ✅ | ✅ | — | 5/5 | 3 |
| 28 | 世界逆転宣言 | 7 | ok | ✅ | ✅ | — | 2/2 | 2 |
| 29 | 仮面女子 | 7 | ok | ✅ | ✅ | — | 9/9 | 1 |
| 30 | 桜かれん | 7 | ok | ✅ | ✅ | — | 1/1 | 1 |
| 31 | 瞬きもせず | 7 | ok | ✅ | ✅ | — | 7/7 | 4 |
| 32 | 空想ロマンス | 7 | ok | ✅ | ✅ | — | 7/7 | 1 |
| 33 | 終末のステラ | 7 | ok | ✅ | ✅ | — | 5/5 | 1 |
| 34 | ACEQUAD | 6 | ok | ✅ | ✅ | — | 4/4 | 1 |
| 35 | Buddha TOKYO | 6 | ok | ✅ | ✅ | — | 3/3 | 2 |
| 36 | COLOR of COLOR | 6 | ok | ✅ | ✅ | — | 7/7 | 1 |
| 37 | Finally | 6 | ok | ✅ | ✅ | — | 6/6 | 4 |
| 38 | Hey!Say!♡Reviver | 6 | ok | ✅ | ✅ | — | 6/6 | 3 |
| 39 | Maison*Lily | 6 | ok | ✅ | ✅ | — | 4/4 | 3 |
| 40 | NEFRALISE | 6 | ok | ✅ | ✅ | — | 5/5 | 3 |
| 41 | NO FRAME | 6 | ok | ✅ | ✅ | — | 6/6 | 1 |
| 42 | PUREMORPH | 6 | ok | ✅ | ✅ | — | 5/5 | 2 |
| 43 | Pastel Closet | 6 | ok | ✅ | ✅ | — | 8/8 | 1 |
| 44 | REMIC | 6 | ok | ✅ | ✅ | — | 5/5 | 2 |
| 45 | RiNCENT♯ | 6 | ok | ✅ | ✅ | — | 8/8 | 5 |
| 46 | UNBS | 6 | ok | ✅ | ✅ | — | 4/5 | 3 |
| 47 | feelNEO | 6 | ok | ✅ | ✅ | — | 4/4 | 3 |
| 48 | unFinale Tokyo | 6 | ok | ✅ | ✅ | — | 7/7 | 5 |
| 49 | じゅじゅ | 6 | ok | ✅ | ✅ | — | 4/4 | 0 |
| 50 | ちあもあ！ | 6 | ok | ✅ | ✅ | — | 5/5 | 4 |
| 51 | れんてつ | 6 | ok | ✅ | ✅ | — | 5/5 | 2 |
| 52 | キングサリ | 6 | ok | ✅ | ✅ | — | 5/5 | 2 |
| 53 | シンダーエラ | 6 | ok | ✅ | ✅ | — | 4/4 | 2 |
| 54 | ピュアリーモンスター | 6 | ok | ✅ | ✅ | — | 5/5 | 0 |
| 55 | フィルフェリーチェ | 6 | ok | ✅ | ✅ | — | 7/7 | 1 |
| 56 | フューチャーサイダー | 6 | ok | ✅ | ✅ | — | 7/7 | 3 |
| 57 | ミスティア！ | 6 | ok | ✅ | ✅ | — | 4/4 | 2 |
| 58 | ミライズ | 6 | ok | ✅ | ✅ | — | 6/6 | 4 |
| 59 | メルクマールメルマール | 6 | ok | ✅ | ✅ | — | 7/7 | 2 |
| 60 | ルージュブック | 6 | ok | ✅ | ✅ | — | 8/8 | 4 |

## 5. 사용법 / GitHub Actions 운영

```bash
pip install requests pillow
python3 scripts/sync_team_profiles.py --limit 40          # 1회 40팀 증분(우선순위 순)
python3 scripts/sync_team_profiles.py --only "NO♡AF" --force
python3 scripts/sync_team_profiles.py --links-only       # 네트워크 없이 링크 매칭만
python3 scripts/sync_team_profiles.py --status
```

- `sync_state.json`에 팀별 `lastProfileAttemptAt`을 기록, 기본 7일(`--retry-days`) 안에는 다시 시도하지 않음.
- GitHub Actions: 하루 1~2회 `--limit 40` → 약 30회 실행이면 1,157팀 전수. 새 팀이 `idol_teams.json`에 추가되면 자동으로 후보에 들어감.
- 호스트별 요청 간격 ≥1초(`--delay`), robots.txt 준수, 실패는 그 팀만 건너뛰고 계속.

### 상태 분류 메모
- `ok`: 사진/멤버/링크/소개 중 2개 이상 + (사진 또는 멤버)
- `partial`: 1개만 확보
- `no_source`: contacts·idolwatch·공식 사이트 어디에도 확인 가능한 소스가 없음(이름만 확인된 팀)
- `failed`: 요청은 했으나 모두 실패(타임아웃 등)

### 확인·검증 메모
- 이미지: ≤6MB, 80px 이상, 1×1/트래커/가로·세로 배너(비율 4배 초과)/SVG/HTML 응답 제외 → PIL로 400×400(멤버 300×300) center-crop 후 WebP(품질 82) 저장. 핫링크 없음(로컬 파일). lit.link 등 링크허브의 og:image(허브 템플릿)는 그룹 사진 후보에서 제외.
- 링크: GET 단발 요청으로 상태 확인(리다이렉트 미추적). 200~399 = ok만 `links`에 반영, 실패(404 등)는 `linkChecks`에만 기록. Instagram은 비로그인 시 로그인 벽(302 → `instagram_login_wall`)이라 이 경우만 302를 생존으로 인정.
- robots.txt: 콘텐츠 크롤링(idolwatch 그룹 페이지·공식 사이트 HTML)은 `robots.txt` Disallow면 건너뛴다. X(x.com)처럼 `User-agent: * Disallow: /`인 호스트는 콘텐츠를 읽지 않고 링크 생존 확인용 단발 GET만 수행(`linkChecks.*.robots = disallowed` 표시).
- 공식 사이트의 og:description은 팀 이름이 들어간 경우에만 소개로 채택(사이트 공통 캐치프레이즈 제외). 공식 사이트 안의 SNS 링크는 팀 공식 X 핸들과 일치/부분일치할 때만 채택(멤버·자매팀 계정 혼입 방지).
- 공식 사이트 페이지 제목이 애니메이션/게임/영화 등으로 확인되면(예: Charlotte → TVアニメ 공식 사이트) 해당 링크를 링크에서 제외하고 `site_suspicious_title`로 기록.
- KO 필드에는 일본어 없음(`has_ja` 검증), JA 필드에는 한글 없음(`has_ko` 검증). bioKo는 사람 검수 번역(`translations.json`)만 채움 — 없는 팀은 `bioKoPending: true`.
- 멤버 `role`/`color`는 공식 확인분이 없으면 null(지어내지 않음). 멤버 사진·X는 idolwatch 멤버 페이지가 공식 프로필에서 수집한 값.

## 6. 병합(배포) 안내 — 이 폴더의 수집 결과는 자동 병합되지 않음

1. `images/*.webp` → `oshiste/assets/teams/`로 복사(팀 사진 `slug.webp`, 멤버 사진 `slug-mN.webp`).
2. `enriched_profiles.json`의 각 팀을 `data/idol_team_profiles.json`·`data/idol_teams.json`에 병합:
   - `photo` 경로는 `assets/teams/…`로 치환.
   - 앱(team-card.js)은 `members`를 문자열 배열로 렌더하므로, 병합 시 `memberNames`(원문 이름)와 `membersKo`를 각각 `members`/`membersKo`로 넣고, 멤버 오브젝트(사진·X)는 별도 필드(`memberProfiles`)나 앱 개편 후 사용.
3. `enriched_links.json`의 `matches[]` → 팀별 `links`에 병합(키: x/official/link/youtube/instagram/tiktok).
4. `sync_state.json`은 다음 증분 실행의 `lastProfileAttemptAt` 기준이므로 스테이징 폴더째 보존(또는 저장소 추적 경로로 이동).
5. GitHub Actions 샘플: `github-actions-sync-team-profiles.yml` (cron 6시간마다 `--limit 40` 증분 + 수동 실행 inputs).

## 7. 한계 / 다음에 사람이 볼 것

- contacts.csv에 링크가 없는 158팀(이름만 확인)과 contacts에 없는 586팀(주로 K-pop·대형 아티스트)은 자동 소스가 없다. 상위 30 중 `ちょこみんと`, `Dusk`, `MYUZAI` 외 일부는 `no_source` — 공식 사이트/공식 X를 사람이 확인해 `manual_sources.json`에 시드로 넣으면 다음 실행부터 자동 수집된다.
- `manual_sources.json` 시드는 공식 사이트/공식 링크허브 HTML에서 직접 확인한 링크만 넣는다(검색결과·추정 금지).
- Instagram은 비로그인 302 로그인 벽이라 HTTP 200 확인이 불가하며, 302를 생존으로 기록한다. X는 robots 상 Disallow라 단발 생존 확인만 한다.
- bioKo는 자동 번역이 아니다(사람 검수 `translations.json`). 새 팀이 수집되면 `bioKoPending: true`로 남고, 검수 번역을 넣어 `--links-only`로 반영하면 된다.

