# ⏰ 공연 시간 미확정·휴업 공지 유입 가드 (2027-01-01)

**계기** — 2027-01-01 세나님이 오늘(1/1) `LuvHz新年会` 카드에 시간이 빈 채로 노출된 것을 보고
"이런건 서비스 자체 신뢰도야" · "저런건 빠지면 안되는거야" · "재발방지 해줘"라고 지시했다.
같은 날 전수 스캔에서 오늘자 28건 중 8건이 `t0="" & t1=""` 이었고, 그중 1건은 SHIBUYA DESEO의
휴업 공지가 공연 제목으로 수집된 것이었다.

## 원인

| 원인 | 사례 | 고침 |
| --- | --- | --- |
| 라이브하우스 월간 페이지의 **휴업·휴관 안내문이 `<span class="title">`** 에 들어와 공연 제목으로 파싱 | SHIBUYA DESEO 「1月1日～3日までは休業とさせていただき、4日から通常通り営業いたします。」→ 1/1~1/3 카드 3장 | 월간 파서 5종 + `build_auto_events` + `load_auto_events` + `load_portal_events`(캐시·신규 수집) + `main()` 에 `is_notice_event_title()` / `drop_notice_events()` 영구 필터 |
| 포털(idolgenba·TIGET)이 **시각 미게재** | `LuvHz新年会`(KuRaGe) · `特撮がるず…`(東京ドイツ村) · `松山あおい「あけおね2027」` · `愛野可奈カウントダウンライブ後オフ会` | `EVENT_FIELD_PATCHES` 에 공식 원문 확인값(아래 표) |
| **집계 사이트 날짜 오기**(idol-live.net 이 心斎橋BIGCAT 공연 3건을 1/1 로 표기) | `村山彩希`·`夢喰NEON`·`鳴ル神` (공식 BIGCAT 스케줄에 1/1 공연 없음 — 실제 1/6 · 1/7 · 1/25) | 1/1 행 3장을 `DUPLICATE_EVENT_DROP_IDS` 로 제거. 1/7 夢喰NEON 은 공식 LivePocket 행 2장이 이미 정본. 1/6 村山彩希 · 1/25 鳴ル神 은 팀 프로필·커버리지 등록과 함께 별도 후속으로 올린다(이 핫픽스에서는 팀 커버리지 지표를 건드리지 않으려고 새 행을 넣지 않음) |
| 같은 공연이 포털마다 다른 제목으로 **중복 수집** | `松山あおい「あけおね2027」`(idolgenba, 시각 빈 값) = TIGET 547715(OPEN 23:30 / START 23:55) | idolgenba 중복 행 `portal-idol-e0e68e83a5` 제거, TIGET 행을 정본으로 |

## 2027-01-01 공식 원문 확인 결과

| 공연 | 공식 원문 | 확인값 |
| --- | --- | --- |
| LuvHz新年会 @LIVE HOUSE KuRaGe | NeonSign 공식 온라인숍 PAY ID <https://payid.jp/item/171873327> 「2027 1/1 LuvHz 2027最速新年会 16:00-19:00頃 心斎橋KuRaGe 参加費7000円」 | START 16:00 / CLOSE 19:00 (`portal-idol-597b372c6f`) |
| 特撮がるずフリーライブ＆鳳神ヤツルギ12 ミニアクションショー @東京ドイツ村 | 特撮がるず 공식 <https://t-girlz.jp/schedule/detail.php?id=4102> 타임테이블(11:50 入場開始 · 12:00~12:30 フリーライブ · 12:40~13:00 ミニアクションショー · 13:30~14:30 撮影会) · 東京ドイツ村 <https://t-doitsumura.co.jp/parkevent/huri/> | OPEN 11:50 / START 12:00 / CLOSE 14:30 (`portal-idol-f759285da6`) |
| 松山あおい「あけおね2027」 @秋葉原ハンドレッド7 | TIGET <https://tiget.net/events/547715> (開場 23:30 / 開演 23:55 / 終演後 4:15頃) · 松山あおい 공식 <http://aoi-15days.com/live.html> | OPEN 23:30 / START 23:55 / CLOSE 04:15 (`portal-tige-636d4f9d4d`) |
| 愛野可奈カウントダウンライブ後オフ会 @神楽音/Kagurane | TIGET <https://tiget.net/events/550725> (2027/01/01 01:50開場 · 開場 01:50 / 開演 01:50) | OPEN 01:50 / START 01:50 (`portal-tige-6dcfefa619` · 새벽 공연이라 종료 시각 기준으로 이미 목록에서 빠짐) |
| 村山彩希 5th Fan Meeting @心斎橋BIGCAT | 사운드크리에이터 <https://www.sound-c.co.jp/schedule/detail/10948/> · BIGCAT <https://bigcat-live.com/> | 실제 2027-01-06 · 1部 OPEN 13:00 / START 14:00 · 2部 OPEN 16:30 / START 17:00 (후속 등록 대상) |
| 夢喰NEON FINAL LIVE TOUR 大阪 @心斎橋BIGCAT | 공식 <https://yumekuineon-official.com/live/yumekuineonfinal_live/> | 실제 2027-01-07 — 공식 LivePocket 행 2장(`portal-live-6cd05b04f5`·`portal-live-0c900ac856`)이 이미 정본 |
| 鳴ル神 二周年単独公演『天下泰平』 @心斎橋BIGCAT | TicketDive <https://ticketdive.com/event/narukami-2nd-anniversary-tenkataihei> · BIGCAT <https://bigcat-live.com/> | 실제 2027-01-25 · OPEN 19:00 / START 19:30 (후속 등록 대상) |

## 재발 방지 가드 — `scripts/export_missing_times_near.py`

- 동기화가 끝난 뒤 공개 색인(`data/idol_planner_events.json`)에서
  **D-0~D-3(오늘~3일 뒤) 공연 중 `t0`·`t1` 이 둘 다 빈 공연**과
  **휴업·휴관 안내문 패턴 카드**를 자동으로 찾아 `data/targets/missing_times_near.json` 으로 내보낸다(0크레딧).
  `sync_idol_stay.main()` 이 매 동기화 끝에 `export_missing_times_near.run()` 을 호출하고
  로그에 `MISSING_TIMES_NEAR missing=… today=… notice=…` 를 찍는다.
- 한국 K-POP 자동 수집(`region == "korea"`, Ticketlink 원문에 시각 없음)은 위반으로 세지 않고 `counts.koreaAutoMissing` 로만 센다.
- `--check` 는 **오늘(D-0) 빈 시각** 또는 **안내문 패턴**이 1건 이상이면 exit 1.
- 안내문 패턴(`sync_idol_stay._NOTICE_TITLE_RE`)은 `休業|休館|営業いたし|営業致し|通常通り営業|メンテナンス|ホールレンタル|貸切のみ|貸切営業|貸し切り営業`.
  '営業'·'お知らせ'·'休み' 낱말만으로는 거르지 않는다(`…リリースイベント開催決定のお知らせ！` 같은 실제 공연 제목 오탐 금지).
- 회귀 테스트: `tests/test_oshiste_20270101_times_notice_guard.py`.

## 2027-01-01 15:20 JST 재빌드 결과

- 오늘(1/1) 한국 자동 수집 1건을 뺀 **빈 시각 카드 0건** · 휴업 공지 0건(`idol-stay.html` 에 `休業` 0회).
- 가드 리포트: `missingTimesToday=0`, `noticePattern=0`, D-1~D-3 은 `1/2 11건 · 1/3 21건 · 1/4 16건` 이 남아 있어 다음 보강 대상으로 기록됐다.
