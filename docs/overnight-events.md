# 🌙 자정 넘김 공연(연말 카운트다운·새벽 공연) 유지 규칙

**계기(2026-12-31 ~ 2027-01-01 00:00 JST 버그, 세나님 보고 `#120298`)**
공연 목록이 종료 **날짜**(`data-end`, 예: `2026-12-31`)만 보고 카드를 빼고 있어서, 자정이 지나면
12/31 로 등록된 연말 카운트다운·새벽 공연이 목록에서 통째로 사라졌다.
예) `HEROINES COUNTDOWN 26/27` = 12/31 18:00 ~ **27:30(=1/1 03:30)**, `COUNTDOWN PARTY SOMO` = 12/31 26:20 ~ **27:50(=1/1 03:50)**.

## 단일 규칙 — 실제 종료 시각(Asia/Tokyo)

| 위치 | 구현 |
| --- | --- |
| 서버(파이썬) | [`scripts/oshiste_event_end.py`](../scripts/oshiste_event_end.py) — `effective_end_dt()` · `ended_before_day()` · `ended_by_now()` |
| 프론트(JS) | `idol_stay_template.html` 의 `eventEndMs()` · `cardEffectiveEndMs()` (같은 규칙) |
| 카드 속성 | `data-end-at="2027-01-01T03:30+09:00"` (서버가 계산해 박음) + 날짜 옆 `🌙 1/1 03:30 종료` 칩(`.night-chip`) |

계산 순서:

1. **여러 날 공연**(`end > start`) → 마지막 날 `23:59:59` (기존 규칙 그대로).
2. **단발 공연 + 명시된 종료 시각**(`endTime`/`closeTime`/`CLOSE`·`終演`·`END`·범위 표기, 플래너의 `t1Verified`)
   - `27:30`·`24:30` 처럼 24시 이상 표기 → 그날 00:00 + 분(다음 날 03:30·00:30).
   - 시작보다 이른 종료 시각은 자정 넘김 롤오버(`START 23:00 / CLOSE 00:30`, `START 26:20 / CLOSE 03:30`).
   - 낮 공연의 모순된 값(시작 18시 전·종료 06시 이후)은 없는 것으로 보고 3번 규칙.
3. **종료 시각 미정**
   - 심야·새벽 시작(22:00 이후, 24시+ 표기, 새벽 0~5시) → 시작 + 3시간.
   - 카운트다운 제목(`カウントダウン`·`年越し`·`COUNTDOWN` 등) + 18:00 이후 시작 → `시작+3시간`과 `다음 날 00:30` 중 늦은 쪽.
   - 그 밖 → 시작 + 2시간, 같은 날 `23:59:59` 상한(기존 규칙).
   - 시작 시각 자체가 없으면 → 카운트다운 제목이면 다음 날 `00:30`, 아니면 그날 `23:59:59`.

## 적용 지점(자정 롤백 방지)

- `scripts/sync_idol_stay.py`: `is_ended_event()` / `drop_ended_events()` · 포털 캐시 재사용 필터 ·
  캐리오버(`carry_over_extra_region_events`) · H1·페스티벌 로더 · TOP10 선정.
  **2027-01-01 P1**: `main()` 의 공개 산출물 필터는 `drop_ended_events(events, today, now=now)` —
  날짜가 아니라 **동기화 시점의 종료 시각**으로 뺸다. 포털 캐시·KOREA/H1/페스티벌 로더도 `ended_by_now(now)`.
  (그래서 생성된 `idol-stay.html` 에는 생성 시점에 이미 끝난 공연이 0건 — 12/31 카드·과거 `checkin=2026-12-31` 링크도 없다.)
- `scripts/oshiste_landing.py`: `filter_events(..., now=None)`(`now` 를 주면 `ended_by_now`) · `_overlaps()`·`_upcoming_html()`(진행 중 판정).
- `scripts/oshiste_free_live.py` · `scripts/oshiste_rookies.py`: `collect(..., now=None)` — 종료 판정(`now` 를 주면 `ended_by_now`).
- `idol-stay.html`(템플릿): `dropEndedCards()` · `refreshCountdown()` · `dropEndedTodayCards()` ·
  월 탭(`cardMonthMatches`·`cardMonthKeys` — 1/1 칸에도 잡힘) · 오늘 필터(`cardSpansToday`) ·
  팀 달력(`teamShowDates`·날짜 클릭).
- `assets/top.js`: `ddayInfo(..., endAt)` — `end` 가 지났어도 실제 종료일이 오늘이면 `개최 중`.

## 회귀 테스트(시각 고정)

- `tests/test_oshiste_overnight_end.cjs` — `2027-01-01 00:30 / 02:30 / 03:20 JST` 에 HEROINES·SOMO 가 보이고,
  `03:31` 에 HEROINES(03:30 종료)만 빠지고, `04:00` 에 둘 다 빠진다. 1/1 월 탭·오늘 필터 포함.
- `tests/test_oshiste_overnight_end.py` — 같은 시각으로 서버 판정(`ended_by_now`·`drop_ended_events`),
  카드 색인 14번째 열(`endAt`)·`data-end-at`·`🌙` 칩.
