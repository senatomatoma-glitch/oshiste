# 아이돌 공연 × 숙소 — 빈방 자동 갱신 (`idol-stay`)

`아이돌 공연 × 숙소` 미니앱의 **라이브 이벤트 주변 추천 숙소(누쿠하우스 1~5) 빈방 대조**를 GitHub Actions에서
크레딧 0으로 돌리는 파이썬 파이프라인이다. 결과물은 GitHub Pages 정적 페이지로 배포된다.

- 정적 페이지: https://oshiste.com/idol-stay.html
- 기계용 데이터: https://oshiste.com/data/idol_availability.json
- 라이브하우스 자동 수집분: https://oshiste.com/data/idol_events_auto.json

## 구성

| 파일 | 역할 |
| --- | --- |
| `data/idol_events.json` | 손으로 큐레이션한 공연 일정 원장(공개용) |
| `data/idol_events_auto.json` | 아메무라 라이브하우스(DROP · BEYOND) 공식 달력 자동 수집분 (생성물) |
| `config/idol_stay_template.html` | 페이지 틀. `<!--IDOL_CARDS-->` 자리에 카드가 생성된다 |
| `scripts/sync_idol_stay.py` | 빈방 계산 + 라이브하우스 수집 → JSON 2종 · `idol-stay.html` 생성 |
| `tests/test_idol_stay.py` | 오프라인 단위 테스트(Sheets·iCal 접근 없음) |
| `scripts/idol_ja_ko.py` · `scripts/idol_ja_ko_dict.gz` | 일본어 공연명·회장명을 한국어로 옮기는 표시용 사전 |
| `scripts/sync_blog_calendar.py` | ics 모드에서 쓰는 Google 인증·iCal 파싱 헬퍼(`get_token` · `load_ics_map` · `resolve_calendar_name` · `fetch_ics` · `parse_ics`) |
| `.github/workflows/oshiste-sync.yml` | 정기 크론 + 수동 dispatch 로 `sync_board.py` → `sync_idol_stay.py` → `sync_shop.py` 실행 후 바뀐 파일 커밋·푸시 |

갱신 주기는 `IDOL_GATE_MINUTES`(기본 25분) 게이트로 조절한다.

## 동작

1. 게이트: `data/idol_availability.json`의 `generatedAt`이 25분 안이고 입력 지문(`inputHash`)이 그대로면 건너뛴다.
   수동 일정·템플릿·방 설정이 바뀐 경우(`inputHash`가 달라지면) 게이트를 무시하고 바로 다시 만든다.
2. 라이브하우스 자동 수집: `https://www.clubdrop.jp/schedule/calendar/{YYYY}/{MM}/` ·
   `https://www.beyond-osaka.jp/schedule/calendar/{YYYY}/{MM}/` 를 이번 달~수동 일정 마지막 달까지 읽는다.
   - `night` 표시 이벤트는 빼고, **지난 날짜**는 뺀다.
   - 수동 일정(지하아이돌)과 같은 날·같은 공연명이면 자동 수집에서 빼고, 같은 날 같은 공연명은 한 번만 남긴다.
   - 실패(타임아웃·구조 변경)하면 직전 `data/idol_events_auto.json`을 그대로 두고 수동 일정만으로 계속 간다.
   - 끄려면 `IDOL_LIVEHOUSE=0`.
3. 빈방 계산: 아래 두 출처 중 하나.
4. 쓰기 전에 공개 안전 가드를 돌린다(호실 번호·iCal 흔적 탐지 → 있으면 파일을 쓰지 않고 중단).

## 빈방 출처

1. **ics (기본, `GOOGLE_SA_JSON` 비밀값이 있을 때)**
   비공개 시트 `Nook 달력 ics 설정`(시트 ID는 GitHub Actions Secret `ICS_SHEET_ID`)의 `ics` 탭에서
   리스팅별 iCal 주소를 읽어 직접 받는다.
   `scripts/sync_blog_calendar.py`의 `get_token` · `load_ics_map` · `fetch_ics` · `parse_ics`를 그대로 재사용한다.
   시트 창(3개월) 밖의 3~4월 일정까지 정확하다.
   빈 캘린더(VEVENT 0개)는 장애일 수 있으므로 **두 번 확인**한 뒤에만 받아들인다.
2. **csv (대체, 비밀값이 없을 때 또는 `IDOL_SOURCE=csv`)**
   공개 시트 `Nook 예약가능일`의 gviz CSV(링크 열람 전용)를 읽는다.
   시트 창(이번 달 1일~다다음 달 말일) 밖 날짜는 `unknown`으로 남긴다.

`data/idol_events.json`의 `stay.mode`:

- `fixed` — `stay.checkin` → `stay.checkout` 그대로 사용
- `rolling` — 장기 팝업(1박 연동). 체크인 = `max(오늘, start)`, 일정이 끝나면 마지막 날 1박으로 고정

## 상태 값

| status | 뜻 |
| --- | --- |
| `open` | `freeRooms` 순서대로 빈방. `bookingUrl` = 첫 빈방 예약 링크 |
| `full` | 해당 숙박 모든 밤이 5실 모두 예약 마감 |
| `unknown` | 확인 범위 밖(csv 모드에서 시트 창 밖) |
| `ended` | 일정 종료 |
| `na` | 난바 연계 대상 아님(오사카·`nook` 아님, 예: 도쿄·고베) |

한 방에 리스팅이 둘(달빛 테라스 = 기본 + 두 번째 리스팅)이면, 기본이 막힌 날만 두 번째 리스팅으로 연결한다.

## 공개 안전 규칙

- 출력(JSON·HTML)에는 **공개명(누쿠하우스 1~5)·slug·공개 Airbnb URL만** 쓴다.
- 호실 번호는 공개 저장소 어디에도 두지 않는다. `config/nook_listings.json`에는 `room` 키가 없고,
  스크립트가 비공개 ics 시트 URL 안의 공개 리스팅 ID(`/rooms/<id>`)로 calendar 열쇠를 찾는다
  (`sync_blog_calendar.resolve_calendar_name` · `room_calendar_names`).
- `.ics` 주소는 어디에도 쓰지 않는다(시트에서만 읽는다).
- 쓰기 전에 `public_safety_violations()`가 출력 전체를 검사해 위반이면 파일을 쓰지 않고 멈춘다.
- 카드의 캘린더 저장 버튼이 만드는 iCal 헤더 문자열은 이 가드(`BEGIN:VCALENDAR`·`.ics` 흔적 탐지)에 걸리지 않도록
  템플릿 스크립트에서 런타임에 이어 붙여 만든다(문자열을 통째로 적지 말 것).

## 페이지 구성 (최신)

- 공연 카드 3·9·16번째 뒤에 **인라인 제휴 스트립**(공항 특급 / 일본 eSIM / 호텔·패스) 3종이 들어간다.
  미니앱의 검증된 Travelpayouts 링크 7종 그대로(`marker=810526`, `sub_id=idol-stay`,
  `rel="sponsored nofollow noopener"`), 스트립마다 제휴 고지 1줄.
- 카테고리·지역(오사카·고베·도쿄·요코하마·나고야·후쿠오카 4개) 필터와 함께 **자동 수집 토글**이 있다
  (`수동 큐레이션만` ↔ `자동 수집 포함`). 자동 수집 카드는 점선 상단·보라 종이로 구분하고,
  공연명에 아이돌 키워드(生誕·対バン·ワンマン·LIVE·FES·SP·GIRLS 등)가 있으면 강조 표시한다.
- `KO ↔ JA` 전환은 스트립 제목·PR·고지·버튼과 배지·본문까지 동작한다. JA 모드는 둥근 일본어 폰트
  (`Hiragino Maru Gothic ProN`).
- 검색창 아래 **`오늘` / `이번 주말`** 원탭 퀵 필터(JA: `今日` / `今週末`)가 있다. 다시 누르면 해제되고
  지역·카테고리·형식·검색·월별 탭·자동 수집/팬 제보·★ 찜 필터와 AND로 결합한다(월별 탭 건수도 즉시 재계산).
- 상단 카테고리(`#cat-filters`) 한 줄이 단일 체계다: `전체` · `K-POP` · `일본아이돌` · `지하아이돌` · `아티스트` · `애니·2.5D` · `오시카츠`
  (JA: `すべて` · `K-POP` · `日本アイドル` · `地下アイドル` · `アーティスト` · `アニメ・2.5D` · `推し活`). `아티스트`/`애니·2.5D` 는 카드의
  `data-target` 으로, `오시카츠` 는 `data-cat="oshi"` 이면서 `artist`·`character` 가 아닌 카드만 매칭한다(중복 집계 없음).
  `data-cat="artist"` 는 출연진 전원이 비아이돌 아티스트(teamAttrs.targets 에 idol·celebrity 없음)인 공연 — `apply_artist_cat()` 이 포털 자동 수집의 cat="chika" 를 이 값으로 바로잡는다(합동 공연 artist+idol 은 chika 유지 · 2027-01-01 IMG_5611·5612).
  별도의 `대상` 행은 없다. 월별 탭 맨 앞에는 **`전체 (605건)` / `全期間 (605件)`** 탭(`data-month=""`)이 있고 기본 탭은 기존대로 이번 달이다.
  지금 월에 0건인 카테고리 칩을 누르면 자동으로 `전체`/`全期間` 탭으로 전환한다.
  기준은 브라우저 타임존과 무관하게 `Asia/Tokyo`(JST)다. `이번 주말`은 오늘이 무슨 요일이든 다가오거나 진행 중인
  토·일 범위(토=오늘~내일 / 일=어제~오늘 / 월~금=이번 주 토~일)이고, 카드의 `data-start`~`data-end`가
  그 기간과 겹치면 표시한다.
- 각 카드의 `📅 캘린더`(JA: `📅 カレンダー`) 버튼은 외부 서버 호출 없이 브라우저에서 **RFC 5545 `.ics` 파일을 즉석 생성·다운로드**한다
  (iOS Safari·Apple 캘린더·Google 캘린더 호환). `DTSTART`/`DTEND`는 시각이 있으면 Asia/Tokyo 시각을 UTC(`…Z`)로
  (끝 시각이 없으면 기본 2시간, `25:45`·`26:30` 같은 자정 넘김 표기는 다음 날로 계산), 날짜만 있는 공연은
  `VALUE=DATE` 종일 이벤트(종료일 다음 날 = DTEND)로 만든다. `SUMMARY`·`LOCATION`·`DESCRIPTION`(공연·회장·출연진·시간·
  Google Maps 링크)은 카드의 `data-ics-*` 속성에서 KO/JA 표시를 골라 읽는다.
- 날짜·장소 2열(`.meta-grid`)은 카드가 넉넉히 넓을 때만 유지한다(600~759px 단일 컬럼 · 1040px~ 와이드 2컬럼).
  좁은 모바일(≤599px)에서는 날짜·장소가 세로 1열로 쌓이고 `.nw` 날짜 스팬도 필요하면 줄바꿈해
  긴 날짜 범위(예: `PINGU™ × PEZ` 팝업)가 회장 칼럼과 겹치지 않는다.
- **초기 표시 최적화**: 605장 카드는 DOM에 그대로 두고, 필터 결과 상위 40장만 먼저 보여준다(`#pager` ·
  `더 보기 (N건 남음)` / `もっと見る (残りN件)` 버튼이 40장씩 펼침). 검색·월별 탭·카테고리·지역·형식·오시·찜·
  자동 수집/팬 제보 필터가 바뀌면 첫 40장으로 되돌아가고, 제휴 스트립은 보이는 카드 기준 4·10·18번째 뒤에 그대로 배치된다.
  화면 밖 카드는 CSS `content-visibility: auto` + `contain-intrinsic-size: auto 300px`로 레이아웃·페인트를 건너뛴다.
- **PWA**: 루트 `manifest.webmanifest`(standalone · `#FFFDFB` · `#F2789B`)와 `assets/icons/` 의 192·512·apple-touch(180)
  아이콘을 모든 공개 페이지 `<head>`에 연결한다(`rel="manifest"` · `rel="apple-touch-icon"` · `theme-color`).
  GitHub Pages 수시 갱신 사이트라 서비스 워커는 넣지 않는다. 아이콘·공유 썸네일은 `python3 scripts/build_oshiste_assets.py`로 다시 만든다.
- **Airbnb 검색어는 넓은 구(Ward/City)·도시 단위**: 에어비앤비는 `Amerikamura Shinsaibashi Osaka Japan`
  같은 동네·회장 조합이나 `Hatsudai--Tokyo--Japan` 같은 좁은 동네명에 "이 지역에는 숙소가 없습니다"(0건)를 낸다.
  `airbnb_search_query()` 가 동네 → 구 → 도시 순으로 넓힌다 — 오사카 아메무라·신사이바시·난바는 `Chuo-Ward--Osaka--Japan`,
  우메다는 `Kita-Ward--Osaka--Japan`, 기타호리에·교세라돔은 `Nishi-Ward--Osaka--Japan`, 그 밖의 오사카는 `Osaka--Japan`.
  도쿄는 시부야·신주쿠·도시마(`Toshima-City`)·다이토·분쿄·고토 등 구 단위(요코하마·사이타마·치바 등은 도시 단위),
  아직 모르는 오사카 난바 연계 포털 기본값(`Namba Osaka Japan`)은 위치 힌트로 쓰지 않는다.
- **실시간 D-Day 갱신(클라이언트, JST)**: 정적 생성 때 박은 `D-DAY`/`D-N` 배지를 접속 시점의 JST 오늘로
  다시 계산한다(`refreshDday` · `liveDdayLabel` · `cardDateRange`). 지난 단발 공연은 `종료`/`終了`(`.past`),
  오늘은 `D-DAY`(KO)/`今日開催`(JA), 다일 공연은 `진행 중`/`開催中`, 앞으로는 `D-N`(14일 이내 `.soon`)으로
  바뀌고 자정(JST)·탭 복귀·포커스 때 다시 칠한다. `data-end-date` 가 없는 단발 공연은 `data-date`(없으면 `data-start`)로 계산한다.
  언어 전환(`applyLang`) 끝에서도 `refreshDday()` 를 다시 부른다.
- **목록 카드 순서**: 지하 아이돌(`cat == "chika"`)이 맨 위 → 그 안에서도 날짜(`start`) 오름차순 →
  시작 시각(`t0`, 없으면 `99:99`) 오름차순 → `id` 순(`event_list_sort_key` · `sort_events_for_list`).
  `idol-stay.html` 카드 DOM · `data/idol_planner_events.json` · `data/idol_availability.json` 이 같은 순서다.
  시작 시각은 `event_start_clock()` — `startTime` → `openTime` → `time`/`timeText` 의 `START`·`開演` → 첫 `HH:MM`.
- **카드 지연 로딩(경량화, 2026-12-27 유키 점검 ①)**: `idol-stay.html` 에는 첫 화면 카드 40장(`INLINE_CARD_LIMIT`)만 HTML 인라인으로 싣고,
  나머지 카드는 `data/idol_stay_events_chunk_XX.json`(100장/청크, `CARD_CHUNK_SIZE`)으로 나눠 화면에 보일 때만 불러온다
  (`requestChunk` → `inflateChunk` → `onChunkInflated`). 검색·월 탭·칩 건수·팀 달력·D-Day·찜·`?event=` 딥링크는
  `#idol-card-index` 인라인 JSON 색인(`inline`·`chunkSize`·`chunkPrefix`·`teams`·`rows`)만으로 먼저 계산하고,
  화면에 보이는 자리(`PAGE_SIZE` 40장 + 더 보기)의 카드만 청크 HTML 로 통째로 교체한다(교체 뒤 JA 번역·D-Day·카운트다운을 다시 입힌다).
  이벤트가 줄어 청크 수가 줄면 `remove_stale_card_chunks` 가 옜 청크 파일을 지운다.
  테스트는 `tests/_oshiste_page.py` · `tests/oshiste_page_helper.js` 로 인라인+청크를 이어 붙여 읽는다.
- **언어 부트(`<head>`)**: `lang-detect.js` 바로 뒤의 `OSHISTE_LANG_BOOT` 인라인 스크립트가 `html[lang]`·`html[data-lang]`
  을 먼저 칠하고, 일본어(`.lang-ready` 전)는 `body` 를 잠깜 숨겨 한국어 화면 깜빡임(FOUC)을 막는다.
  본문 끝 `applyLang` 이 번역을 끝내고 `.lang-ready` 를 달며(1.5초 안전 타이머도 둠), 지연 로딩 카드는 `window.OshisteApplyLang` 로 같은 언어를 입힌다.
- **접힌 카드 시간 칩**: 상세를 펼치지 않아도 날짜 옆에 시간 문구(`timeKo`/`timeJa`)가 `.time-chip` 으로 보인다
  (`render_time_chip_html`). 시각(`HH:MM`)이 든 문구만 — '공식 스케줄 확인' 같은 안내문·빈 값에는 칩을 띄우지 않는다.
  카드 `article` 의 `data-t0`(시작 시각) · `data-t1`(데이터에 직접 적힌 종료 시각만)은 아래 카운트다운이 읽는다.
- **실시간 카운트다운 배지(클라이언트, JST)**: `data-t0` 가 있는 카드만, 60초마다(`scheduleCountdownTick`) 다시 그린다
  (`refreshCountdown` · `liveCountdownLabel` · `jstClockMs`). 시작 전 72시간 이내 `⏰ 1시간 12분 후 시작` / `⏰ 開始まで 1時間12分`
  (`⏰ 1일 5시간 후` / `⏰ あと 1日5時間`), 시작 시각이 지나고 끝나기 전(당일 t1 또는 시작+2시간·당일 23:59, 다일은 마지막 날까지)
  `🎵 진행 중` / `🎵 開催中`, 그 밖은 `hidden`. `data-t0` 가 없으면 추정하지 않고 아무것도 띄우지 않는다.
- **공유 썸네일 · JSON-LD**: 모든 공개 페이지의 `og:image`/`twitter:image`는 `assets/og-image.png`(1200×630) 하나로 통일한다.
  `idol-stay.html` 은 `WebSite` + 대표 대형 공연 `MusicEvent` 최대 10건, `top.html` 은 `MusicEvent` 10건 `ItemList` 를
  `render_page`·`update_static_jsonld` 가 실제 데이터로 생성한다. `venues.html` 은 회장 35곳 `EventVenue` `ItemList`
  (마커 `<!-- OSHISTE_JSONLD_START:venues -->` 안을 `sync_idol_stay.py` 가 최신 `data/venue_guides.json` 으로 갱신).

## 로컬 실행

```bash
# 비밀값 없이(공개 시트 CSV, 3개월 창) 미리보기
IDOL_SOURCE=csv DRY_RUN=1 python3 scripts/sync_idol_stay.py

# 실제 파일 생성(CSV) · 게이트 무시
IDOL_SOURCE=csv IDOL_GATE_MINUTES=0 python3 scripts/sync_idol_stay.py

# 라이브하우스 수집 끄기
IDOL_LIVEHOUSE=0 IDOL_SOURCE=csv DRY_RUN=1 python3 scripts/sync_idol_stay.py

# 단위 테스트
python3 -m unittest tests.test_idol_stay -v
```

## 공연 일정 갱신

`data/idol_events.json`의 `events` 배열을 고친다(추가·수정·삭제). 주요 필드:

- `id`, `cat`(kpop·jidol·chika·artist·oshi), `catLabel`, `region`(osaka·tokyo·kobe·other), `regionLabel`, `nook`
- `artist`, `tour`, `venue`, `start`, `end`, `dateLabel`, `time`, `ticketNote`
- `tipTitle`(있으면 난바 연계 박스), `tip`, `transit`, `overlapNote`
- `stay`: `{mode, checkin, checkout, nights, adults}`
- `searchQuery`(에어비앤비 검색어), `search`(카드 검색용 문자열)

저장해 main에 올리면 다음 `oshiste-sync.yml` 실행(정기 크론 또는 수동)에서 `inputHash`가 달라져
게이트를 건너뛰고 바로 다시 계산된다.

## 🇰🇷 서울·부산 K-POP 시범 탭 (`data/idol_korea_events.json`)

서울·부산 K-POP 콘서트·팬미팅을 손으로 큐레이션한 시범 목록은 `data/idol_events.json`(미니앱이 덮어씀)과
**분리된 파일** `data/idol_korea_events.json`에 둔다(2026-12-22~2027-03-31 범위 · 확인된 공식 티켓/안내 URL만).

- `region: "korea"`, `regionLabel: "서울" | "부산"`, `nook: false` → `build_availability` 가 자동으로 `status: "na"` 로 둔다.
  난바 숙소 빈방·만실 블록(`nook-status`)과 에어비앤비 버튼(`btn-airbnb`)을 그리지 않고,
  대신 공식 티켓 버튼(`btn-ticket` · 첫 `ticketLinks`)과 지도 칩·`.ics` 만 보여 준다. `연동 숙박` 줄과 `첫날 1박` 버튼도 없다.
- 지역 필터에 **`🇰🇷 서울·부산`**(JA: `🇰🇷 ソウル・釜山`) 칩(`data-region="korea"`). 월별 탭 건수·검색·다른 필터와 AND로 결합.
- 공연장은 `KOREA_VENUE_MASTER`(주소·`address_ja`·`name_ja`·`map_name`)에 등록해 Google Maps 검색어를 주소+회장명으로 만든다.
  JA 표시는 번역표 `data/idol_events_i18n.json`(artist·tour·ticketNote·ticketLabel)에서 온다.
- `IDOL_KOREA_EVENTS=0` 이면 시범 목록을 빼고 생성. `IDOL_USE_SNAPSHOT=1` 은 네트워크 수집 없이 저장된 자동 수집 스냅샷만으로 재생성한다.
- 공개 안전 가드(`public_safety_violations`)는 JSON 의 집계 블록(`counts`·`summary`)을 빼고 호실 번호 패턴을 검사한다
  (예: 성별 미분류 팀 수 `805` 같은 집계값을 호실 번호로 오인하지 않게).

## 🌟 이달의 신인 (`rookies.html` · `data/idol_rookies.json`)

`scripts/oshiste_rookies.py` 가 이번 달·다음 달 공연 제목의 데뷔·신멤버·재시동 키워드만으로 분류해 만든다
(`sync_idol_stay.py` 가 매 동기화마다 `build_all` 로 다시 낸다).

- **필터 3줄 (2026-12-27 캡처 IMG_5443)**: 줄마다 왼쪽 라벨 `지역 / 地域` · `월 / 月` · `유형 / タイプ`(`.rk-row-label`, KO/JA 쌍).
  칩 문구는 괄호 없이 `라벨 N건` / `ラベル N件` 으로 통일(`すべて 43件` · `今月・2026年12月 9件` · `デビュー 30件`).
  숫자는 **위→아래 단계별(cascade)** 로 다시 계산한다 — 1줄 지역 = 전체 기준, 2줄 월 = 선택한 지역 기준,
  3줄 유형 = 선택한 지역+월 기준. 월·유형의 0건 칩은 숨기지 않고 `0건` + `.zero`(`opacity: 0.45`)로 흐리게만 두며 클릭(선택·해제)은 그대로 된다.
- **지역 탭 (2026-12-27)**: `전체 / すべて` · `도쿄 / 東京` · `오사카 / 大阪` · `그 외 / その他` (`data-rk-region-tab`).
  각 탭에 전체 기준 실제 건수(`전체 7건` · `오사카 7건`)를 붙이고, **0건인 지역 탭은 그리지 않는다** — 도쿄 수집이 올라와
  재생성하면 그때 자동으로 나타난다. 월 탭(`이번 달 / 다음 달 / 전체`) · 유형 칩(`전체 / 데뷔 / 신멤버·재시동`)과 AND로 교차 필터된다.
- **지역 그룹**: 이벤트의 `region`(planner 의 공연 지역 정규화 값)이 `tokyo` → `tokyo`, `osaka` → `osaka`,
  그 밖(`kobe`·`other`·`korea` 등)은 모두 `other`. 카드의 `data-region-group` 이 이 값이다.
  `region` 이 빈 레코드는 `other` 로 몰지 않고 `sync_idol_stay.classify_region`(회장·제목 키워드 기준)으로 채운다.
  `counts.byRegion = {"tokyo": n, "osaka": n, "other": n}` (합 = `counts.total`).
- **건수 안내**: 필터 아래 `#rk-result` 가 지금 보이는 건수를 `전체 7건 중 3건 표시` / `全7件中 3件表示` 로 갱신한다.
  KO/JA 전환 때 탭 이름(`data-ko`/`data-ja`)과 함께 즉시 바뀐다.
