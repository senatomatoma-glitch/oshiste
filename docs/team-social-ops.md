# 오시스테 팀 공식 SNS 취합·동기화 (`team_social`)

지하아이돌 팀의 **공식 X · Instagram · YouTube 공식 채널 · 대표/신곡 MV** 링크를 한 곳에 모으는
반자동 파이프라인이다. **사람(유키·미유·아이미)은 시트에 새 링크를 채우고, 파이썬은 크레딧 0으로 읽어 검증·병합만 한다.**

- 취합 시트(Google Sheets): `오시스테 팀 소셜 취합 (X · Instagram · YouTube MV)`
  - 시트 ID 기본값은 `scripts/merge_team_social.py` 의 `DEFAULT_SHEET_ID` (env `TEAM_SOCIAL_SHEET_ID` 로 덮어쓰기 가능)
- 탭: `X (유키)` · `Instagram (미유)` · `YouTube MV (아이미)` · `안내`(규칙)
- 산출 데이터: `data/team_social.json` (통합 목록) · 프로필 빈 `links.x`/`links.instagram` 보강 · `data/team_videos.json` (oEmbed 검증 MV)

## 구성

| 파일 | 역할 |
| --- | --- |
| `scripts/merge_team_social.py` | 시트 3탭 → `data/team_social.json` 생성 · 프로필 빈 링크 보강 · oEmbed 검증 MV 를 `team_videos.json` 에 추가 · `--export-missing` 으로 빈 팀 목록 출력 |
| `tests/test_merge_team_social.py` | 오프라인 단위 테스트(네트워크·실제 시트 없음, oEmbed mock) |
| `data/team_social.json` | `{ schema: 1, generatedAt, counts, teams: { teamKey: { name, x, instagram, youtube, mv, sources, updatedAt } } }` |
| `data/idol_team_profiles.json` | 빈 `links.x` / `links.instagram` 만 새 공식 URL 로 채움(기존 확인값 불변) |
| `data/team_videos.json` | 아이미가 입력한 MV 중 YouTube oEmbed HTTP 200 통과 건만 새 teamKey 로 추가 |
| `data/idol_teams.json` | 프로필 `links` 보강분을 `links` 필드에만 맞춤(CI `sync_idol_stay` 전체 재생성 전 임시 정합) |

## 역할 분담 (누가 무엇을 하나)

### 1) 수동 검증 단계 — 유키 · 미유 · 아이미 (사람/AI 팀)

각자 **자기 탭만** 편집한다. 시트 `안내` 탭 규칙 그대로:

1. `새 … URL (여기에 입력)` 열에 **전체 주소(https://…)를 한 셀에 하나씩** 적는다.
   - X → `https://x.com/<아이디>` · Instagram → `https://www.instagram.com/<아이디>/` ·
     YouTube MV → `https://www.youtube.com/watch?v=<VIDEOID>`
2. **공식 계정만** 적는다(팬·비공식 계정 금지). 확인 근거는 `메모` 에 짧게: `X 프로필 확인: 표시명 일치`, `공식 YouTube 채널(...) MV「...」` 등.
3. 확인할 수 없으면 비워 두고 `메모` 에 **`미확인`**. 아이돌이 아니면 **`비아이돌`**, 합동·유닛 성격이면 **`합동`**
   (그 밖에 `비공식`·`팬` 도 같은 의미로 자동 제외된다).
4. `기존 … (참고)` 열은 이미 확인된 값이다. 틀린 것 같아도 지우지 말고 `메모` 에 적는다.
5. 팀명이 같은 다른 팀이 의심되면 `teamKey` 열을 보고 구분한다. 확실치 않으면 비워 둔다.
6. 추천 순서: `eventCount` 많은 팀부터 위에서 아래로. 한 번에 다 채우지 않고 주기적으로 나눠 채워도 된다.

### 2) 자동 단계 — 파이썬 (`scripts/merge_team_social.py`, 크레딧 0)

```bash
# 시트를 gog(읽기 전용)로 읽어 바로 병합 (로컬/에이전트 환경)
python3 scripts/merge_team_social.py --fetch-gog

# 이미 내려받은 시트 값 JSON(x.json·ig.json·mv.json)이 있으면
python3 scripts/merge_team_social.py --sheet-dir /path/to/sheet

# 파일을 쓰지 않고 집계만 미리 보기 (oEmbed 호출도 생략)
python3 scripts/merge_team_social.py --sheet-dir /path/to/sheet --dry-run

# 테스트
python3 -m unittest tests.test_merge_team_social -v
```

스크립트가 하는 일:

- **정규 URL 검증**: X(`x.com`/`twitter.com` → `https://x.com/<handle>`) · Instagram(`instagram.com` →
  `https://www.instagram.com/<handle>/`) · YouTube MV(`youtube.com/watch?v=` 또는 `youtu.be/` →
  `https://www.youtube.com/watch?v=<id>`, Shorts 등 거부). 형식이 아니면 건너뛰고 집계에 `invalid` 로 표시.
- **제외 규칙**: `메모` 에 `미확인` · `비아이돌` · `합동` · `비공식` · `팬` 이 있으면 새 URL 이 있어도 반영하지 않는다(`excluded`).
- **중복 행**: 같은 `teamKey` 행이 서로 다른 새 URL 을 가리키면 둘 다 보류하고 `conflicts` 에 보고.
- **우선순위**: 새 시트 URL(검증 통과) → 프로필/`team_videos` 기존 확인값 → `기존 … (참고)` 열.
  기존 확인값과 실제로 다른 새 URL 은 **덮어쓰지 않고** 기존값을 유지하며 `conflicts` 에 남긴다.
  (X·Instagram 핸들의 대소문자만 다른 경우는 같은 계정으로 보고 충돌 아님.)
- **프로필 보강**: 프로필의 **빈** `links.x` / `links.instagram` 만 새 URL 로 채운다. 기존 값은 불변.
  파일의 1팀 1줄 서식도 그대로 유지한다.
- **MV 반영 원칙(YouTube oEmbed 검증)**: 아이미가 입력한 새 MV URL 은 반드시
  `https://www.youtube.com/oembed` **HTTP 200**(제목·작성자 응답)을 받은 건만 `data/team_videos.json` 에 넣는다.
  - 이미 영상이 있는 팀은 건드리지 않는다(기존 레코드 보존, oEmbed 재호출 없음).
  - 404 등 실패 건은 `videos.excludedList` 에 남기고 넣지 않는다.
  - 순차 호출 + `--sleep 0.3` 간격. 실행 결과 JSON 요약을 표준출력으로 돌려준다.
- 내용이 그대로면 `team_social.json` 의 `generatedAt`/팀별 `updatedAt` 도 유지(멱등).

실행 후 바뀐 파일(`data/team_social.json` · `data/idol_team_profiles.json` · `data/idol_teams.json` ·
`data/team_videos.json`)을 커밋·푸시한다. `Oshiste Sheet Sync`(5분 주기·푸시 트리거)가 Python·JS 테스트를
다시 돌리고 `sync_idol_stay.py` 로 `idol_teams.json`·페이지를 재생성한다.

## 비어 있는 팀 목록 뽑기 (`--export-missing`)

`data/idol_teams.json` 의 최신 팀 중 `data/team_social.json` 에 **X/Instagram/MV 가 비어 있는 팀**만
`eventCount` 내림차순으로 JSON·CSV 로 뽑는다. 팀에게 다음 회차 채울 목록을 나눠 줄 때 쓴다.

```bash
# 전체(기본 필드 x,instagram,mv) → team_social_missing.json / team_social_missing.csv
python3 scripts/merge_team_social.py --export-missing team_social_missing

# 저장 위치·필드·개수 지정
python3 scripts/merge_team_social.py --export-missing /tmp/team_social_missing --missing-fields x,instagram --missing-limit 50
```

- JSON: `{ schema: 1, generatedAt, source, fields, counts: { totalTeams, missingAny, missingX, missingInstagram, missingMv, exported }, teams: [...] }`
- CSV 열: `teamKey, name, eventCount, missing, x, instagram, youtube, mv` (`missing` 은 `;` 구분)
- `team_social.json` 에 그 팀이 아예 없으면 x·instagram·mv 가 모두 비어 있는 것으로 본다.

## 운영 주기

| 시점 | 할 일 |
| --- | --- |
| **주 1회 (정례)** | `--export-missing` 으로 빈 팀 목록(우선 `eventCount` 상위)을 뽑아 유키(X)·미유(Instagram)·아이미(YouTube MV)에게 탭별로 나눠 준다 → 팀이 시트에 채움 → `python3 scripts/merge_team_social.py --fetch-gog` → 결과 요약(`sheets.*.valid`, `profiles.filled`, `videos.added`, `conflicts`) 확인 → 커밋·푸시 |
| **신규 팀이 생겼을 때** | 시트가 아니라 `idol_teams.json` 에 먼저 생긴 팀은 `--export-missing` 결과에 자동으로 뜬다. 시트 탭 아래쪽에 행을 추가해 채운 뒤 같은 병합 1회 |
| **수정·정정이 들어왔을 때** | 팀이 시트의 `새 … URL` 셀을 고치면 다음 병합에서 반영된다. 단 프로필/`team_videos` 에 이미 다른 확인값이 있으면 덮어쓰지 않고 `conflicts` 로 보고되므로, 확인 후 필요하면 해당 데이터 파일을 직접 정정한다 |
| **매일 자동** | `sync-team-videos.yml`(03:43 JST) 은 종전대로 공식 채널 기반 MV 를 증분 보강한다. `team_social` 의 `mv` 는 시트 입력·`team_videos` 를 그대로 비춘다 |

## 제외·주의 규칙 요약

- 시트 `메모` 에 **`미확인` · `비아이돌` · `합동`** (추가로 `비공식` · `팬`) → 자동 제외.
- 비공식·팬 계정 URL 금지. 공식 URL 형식이 아니면 `invalid` 로 건너뜀.
- 기존 확인값(프로필 `links.x`/`links.instagram`, `team_videos` 영상)은 **덮어쓰지 않는다**.
- `team_videos.json` 반영은 **YouTube oEmbed HTTP 200 검증 통과 건만**.
- 같은 이름의 다른 팀은 `teamKey` 로 구분. 확실치 않으면 비워 두고 `미확인`.

## 관련 파일

- `scripts/collect_team_videos.py` — 공식 채널 기반 대표곡 MV 증분 수집기(분류·제목 판정 규칙 공유)
- `scripts/sync_team_profiles.py` — 팀 프로필 자동 수집(프로필의 빈 링크와 별개로 동작)
- `.github/workflows/oshiste-sync.yml` — 5분 시트 동기화 + Python·JS 테스트
- `.github/workflows/sync-team-videos.yml` — MV 증분 수집(매일 03:43 JST)
- 시트 `안내` 탭 — 팀이 지켜야 할 입력 규칙 원문
