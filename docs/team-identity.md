# 팀 정체성 — 불변 `teamId` (2027-01-02 · DB 교통정리 Phase 1)

오시스테는 지금까지 팀의 신원을 **표시명에서 유도한 `teamKey`**(NFKC 소문자, 문자·숫자만) 하나로만 잡았다.
그래서 이름 표기가 갈리면(`SAI²Rium` ↔ `SAI ²Rium`, 55팀) 같은 팀이 두 팀으로 갈라지거나 조인이 끊길 수 있었다.
Phase 1은 **팀의 신원을 표시명이 아니라 불변 ID(`teamId`)** 로 고정한다.

## 규칙 5개

1. **`teamId = "t" + base32(sha1(normKey))[:6]`** — 7자, `^t[a-z2-7]{6,}$`.
   - `normKey` = NFKC 소문자 후 한글·가나·한자·영숫자만 남긴 것(`team_ids.norm_key` = `sync_idol_stay.norm_team_key` 와 같은 규칙).
   - **원문 표시명이 아니라 정규화 키에서만 유도**한다 → `SAI²Rium` 과 `SAI ²Rium` 은 둘 다 `tcd27sa`.
   - 예: `W.ダブルヴィー` → `tfzkhve` · `乃木坂46` → `t34zcpp` · `姫野リオ` → `tvy5ehm` · `＋tic color` → `toqx4fy`.
2. **불변(immutable)** — 한 번 발급한 teamId 는 절대 다시 계산하지 않는다.
   `scripts/build_team_ids.py` 가 기존 `data/team_ids.json` 을 읽어 유지하고, **새 키만** 해시로 발급한다.
   이미 발급된 키가 어느 원천에서도 안 보이게 되면 지우지 않고 `status="retired"` 로 남긴다.
   해시가 충돌하면 해시를 1글자 늘린다(결정적).
3. **이름이 바뀌면 alias 에 옛 이름을 append** — 정본 표시명(`name`)은 프로필 마스터(`idol_team_profiles`) 이름,
   표기만 다른 이름은 `aliases[]` 에 흡수한다. `name`·`aliases` 어느 것으로 불러도 같은 `teamId` 다.
4. **별칭 행은 merged** — `idol_teams.aliasOf`(예: `らん(W.)` → `W.ダブルヴィー`)와 `sync_idol_stay.TEAM_ALIASES` 매핑은
   `status="merged"`, `mergedInto=<정본 teamId>`. 파생 레코드에는 **정본 teamId 로 해석해서** 복사한다
   (`team_ids.resolve_team_id`). 그래서 같은 팀은 언제나 같은 teamId 하나다.
5. **보호 플래그는 불리언만** — 초등학생 보호(`hidePhotosAndMemberX` · `privacyNotice`)가 있는 팀은 `protected: true` 만 싣는다.
   보호 안내 문구·내용은 레지스트리에 넣지 않는다.

## `data/team_ids.json` (정체성 SSOT · 프런트 fetch 0)

```json
{"schema":1,"name":"oshiste-team-ids/1","generatedAt":"2027-01-02T16:30:00+09:00",
 "count":5522,"counts":{"active":4308,"profile_only":89,"merged":1121,"derived_only":4,"retired":0},
 "teams":[{"teamId":"tcd27sa","key":"sai2rium","name":"SAI ²Rium","aliases":["SAI²Rium", "..."],"status":"active","sources":["idol_teams","profiles","sns_totals","followers","team_social","team_videos"]}]}
```

| status | 뜻 | 2027-01-02 |
|---|---|---:|
| `active` | `idol_teams` 에 행이 있음 | 4,308 (+merged 1,121 = idol_teams 5,429행) |
| `profile_only` | 프로필 마스터에만 있음(idol_teams 행 없음) | 89 |
| `merged` | 다른 teamId 로 흡수(aliasOf · TEAM_ALIASES 류) | 1,121 |
| `derived_only` | 파생 파일에만 있음(마스터에 없는 경계 팀 — ini·jo1·seventeen·アトリエパレット) | 4 |
| `retired` | 과거 발급 유지(현재 0) | 0 |

- `sources[]` = 이 키가 보이는 원천: `idol_teams` · `profiles` · `sns_totals` · `followers` · `team_social` · `team_videos` · `cheki` · `anniversary` · `rookies`.
- 내용이 이전과 같으면 `generatedAt` 도 그대로 → 5분마다 파일을 다시 쓰지 않는다(커밋 churn 0).

## 파생 복사(전부 가산 — 기존 `teamKey` 필드는 그대로, 프런트 무변경)

| 파일 | 어디에 | 생산 스크립트 |
|---|---|---|
| `idol_teams.json` | `teams[].teamId` (5,429/5,429) | `sync_idol_stay.build_teams_doc` 직후 `build_team_ids.stamp_teams_doc` |
| `idol_member_followers.json` | `teams[].teamId` · `members[].teamId` | `sync_member_followers.build_document` |
| `follower_snapshots/<date>.json` | `teams{teamKey}.teamId` · `members{handle}.teamId` | `sync_member_followers.make_snapshot` |
| `idol_sns_totals.json` | `teams[].teamId` | `build_sns_totals.build` |
| `team_social.json` | `teams{teamKey}.teamId` (딕셔너리 키는 teamKey 유지) | `merge_team_social.run_merge` · `sync_ticket_performers` |
| `team_videos.json` | `teams[].teamId` | `collect_team_videos.merge` · `sync_team_videos.merge_pending` · `merge_team_social.run_merge` |
| `team_cheki_prices.json` | `teams{teamKey}.teamId` | 수동 편집 + `build_team_ids` 백필 |
| `anniversary_team_perf.json` | `teams{teamKey}.teamId` | `oshiste_anniversary_perf.build_text` |
| `idol_rookies.json` | `events[].teamId` | `oshiste_rookies.build_all` |

- **스냅샷은 2027-01-02(`SNAPSHOT_TEAMID_FROM`) 것부터** teamId 를 복사한다. 그 전 스냅샷은 teamId 개념이 생기기 전의
  역사 기록이라 소급하지 않는다(기존 sha256 고정 테스트 보존).
- **자동 백필**: `sync_idol_stay.main()` 이 `oshiste_auto_merge` 직후 `build_team_ids.build()` 를 불러
  레지스트리를 갱신하고, 파생 파일에서 teamId 가 빠진 레코드를 되메운다(멱등 · 바뀐 게 있을 때만 씀).
- `merged` 키를 가진 파생 레코드(예: `team_videos` 의 `grancieljewelciel`, `team_social` 의 `らん` 류)는 정본 teamId 를 받는다.

## CI 불변식 — `scripts/check_team_ids.py`

1. (a) 레지스트리: teamId 중복 0 · 형식 `^t[a-z2-7]{6,}$` · `key == norm(name 또는 alias)` · merged 는 대상이 있음.
2. (b) 파생 `teamId ⊆` 레지스트리(정본 상태 `active`·`profile_only`·`derived_only`) — 파생 레코드마다 teamId 가 있고,
   그 값이 자기 키의 정본 teamId 와 같아야 한다. 2027-01-02 기준 **레코드 60,261 · 파일 13 · 위반 0**.
3. (c) `idol_teams` 모든 행에 teamId 존재.
4. (d) 경고만: 프로필 마스터 이름 ↔ idol_teams 이름 표시명 불일치(현재 55팀 — Phase 2 이후 0 목표).

- `sync_idol_stay.main()` 이 쓰기 뒤에 검사를 돌려 `TEAM_IDS_CHECK ok=true …` 를 찍는다. 위반이면 `FAIL TEAM_IDS_CHECK violations=…` 로
  종료코드 2 → 워크플로가 실패해 **그 산출물을 커밋·푸시하지 않는다**.
- `tests/test_team_ids.py`(19개)가 같은 불변식을 CI 의 Python 테스트 스텝에서 다시 확인한다.
- 수동: `python3 scripts/check_team_ids.py` (성공 `TEAM_IDS_CHECK ok teams=5522 records=60261 files=13 warnings=55 …`, exit 0 / 위반 exit 1).

## 수동 실행

```
python3 scripts/build_team_ids.py            # 레지스트리 갱신 + 파생 teamId 백필(멱등)
python3 scripts/check_team_ids.py            # 불변식 검사
python3 -m unittest discover -s tests -p 'test_team_ids.py'
```

## 롤백

커밋 1개 `git revert`. 프런트 변경 0 — `teamId` 필드를 아무도 읽지 않으므로 되돌리면 즉시 이전 상태다.
