# 🔎 오시스테 기존 멤버 신규 SNS 개설 감지 — 크레딧 0 1차 공개 HTML 스캔

2027 5원칙 ⑤(`기존 멤버 신규 SNS 개설 감지` · 매월 1일 12:00 JST)의 **크레딧 0 1차 스캔** 몫이다.
AI 예약·유료 API 없이 GitHub Actions(5분 주기 `Oshiste Sheet Sync` 의 `sync_idol_stay` 스텝)에서
공개 HTML 만 읽어, 미개설 칸(SNS 링크가 비어 있는 칸)에 새로 생긴 공식 계정 후보를 모은다.

## 무엇을 언제 하나

| 항목 | 내용 |
| --- | --- |
| 스크립트 | `scripts/oshiste_new_sns_scan.py` (표준 라이브러리만 · 크레딧 0) |
| 호출 위치 | `scripts/sync_idol_stay.py` `main()` 맨 앞 훅 (6시간 자동 병합 훅과 같은 자리 · `OSHISTE_NEW_SNS_SCAN=0` 으로 끔) |
| 결과 파일 | `data/targets/new_sns_scan.json` (진행 상태 · 확정 후보 · 집계 — 리포트 겸 스테이징) |
| 사이클 | `month` = **(지금 + 7일)의 달** — 매월 25일경부터 다음 달 1일 정기 점검 몫을 미리 스캔해 1일 12:00 JST Apps Script 티켓 발급 전에 끝나 둔다 |
| 게이트 | 사이클이 바뀌면 새로 시작(`status=scanning`), 끝나면 `done` → 같은 사이클에서는 다시 안 돈다. 월 25일 이후(또는 1~3일)에만 새 사이클 시작 |
| 예산 | 한 실행 300초 · 동시 8연결. `doneKeys`(단위별 완료 해시)로 이어 하기 → 이미 본 단위는 다시 요청하지 않는다 |

## 대상 — '미개설 칸'만

`data/idol_team_profiles.json` 의 **정본 아이돌 팀** 중 X·Instagram·YouTube·TikTok 중 하나라도 비어 있는 팀만.

- 제외: 비아이돌(`artist`/`character`) · 초등학생 보호(`hidePhotosAndMemberX`·`privacyNotice`) ·
  `excludeFromRanking` · `excludeFromPromotion` · 수집 제외 팀(`9時間1500円`)
- 소스(팀당 소스당 1회 GET):
  - `hub` — 팀 공식 링크 모음(`lit.link` · `linktr.ee` · `timetr.ee` · `1link.jp` · `profcard` …)
  - `site` — 팀 공식 웹사이트(`links.official` · `links.site`)
  - `youtube` — 팀 공식 YouTube 채널(이미 YouTube 링크가 있는 팀만 → 다른 플랫폼 링크 탐색)
  - `tiktok` — 팀 공식 TikTok 프로필(이미 TikTok 링크가 있는 팀만 → 다른 플랫폼 링크 탐색)
- **X·Instagram 프로필 페이지는 읽지 않는다**(로그인 벽·차단). 그 잔여분은 담당 티켓(`유키`=X · `아이미`=YT · `미유`=IG·TT)으로 넘긴다.

## 결과 읽는 법 (`data/targets/new_sns_scan.json`)

```
{
  "schema": "oshiste-new-sns-scan/1",
  "month": "2027-02",             // 어느 달 1일 정기 점검 몫인지
  "status": "done",               // scanning | done
  "unitsTotal": 1816, "unitsDone": 1816,
  "confirmed": [                  // 미개설 칸에 공식 페이지에서 정확히 1개만 발견 → 확정 후보(스테이징)
    {"team": "...", "platform": "tiktok", "url": "https://www.tiktok.com/@...",
     "sourceType": "youtube", "sourceUrl": "https://www.youtube.com/@...", "foundAt": "..."}
  ],
  "conflicts": [                  // 후보 2개 이상 · 다른 팀이 이미 쓰는 링크 → 확정 보류
    {"team": "...", "platform": "instagram", "urls": ["...","..."], "reason": "multiple_candidates"}
  ],
  "counts": {
    "teamMissingBefore":  {"x": 450, "instagram": 1527, "youtube": 822, "tiktok": 1583},
    "confirmedByPlatform":{"x": 0, "instagram": 0, "youtube": 0, "tiktok": 0},
    "teamMissingAfter":   { ... },  // 잔여 = before − confirmed
    "memberMissing": {"x": 550, "instagram": 4432, "tiktok": 4679, "members": 7799},
    "memberUncollected": {"instagram": 3988, "tiktok": 4066}
  }
}
```

- `confirmed` 는 **자동 반영하지 않는다** — 사람/AI 검수 뒤 `idol_team_profiles.json` 에 반영한다.
- 안전 가드: 금지 출처(`idol-report.com` · `liveidol.blog`)는 소스로도 링크로도 쓰지 않는다 ·
  공식 페이지에 실제로 적힌 링크만(추정·핸들 조합 없음) · 라이브 데이터는 건드리지 않는다.

## 이어서 하는 일 (크레딧 0)

`MINT 자동화` Apps Script 의 `OshisteAuto.gs` 가 매월 1일 12:00 JST 에 이 리포트를 읽어,
스캔으로 못 채운 잔여분을 담당별 티켓으로 `AI 실행창구` `접수 큐`·`💬 라운지`·`실행 로그`에 발급한다.
리포트가 없거나 이번 달 것이 아니면 프로필에서 직접 잔여분을 계산(확정 0)해 발급한다.

## 로컬 실행

```bash
python3 scripts/oshiste_new_sns_scan.py --dry-run --limit 20   # 20개 단위만 읽어 결과 확인(파일 안 씀)
python3 scripts/oshiste_new_sns_scan.py --force                # 게이트 무시하고 이어서 실행(파일 갱신)
python3 scripts/oshiste_new_sns_scan.py --status               # 현재 상태만 출력
python3 -m unittest tests.test_oshiste_new_sns_scan -v         # 회귀 테스트(네트워크 없음)
```
