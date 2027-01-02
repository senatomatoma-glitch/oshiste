# 멤버 SNS URL 자동 동기화 — `idol_member_sns` → `memberProfiles` (2027-01-02 · DB 교통정리 Phase 2)

오늘 `W.ダブルヴィー らん(@w_ran__ · TT 125,900)` 처럼 **실측 수치는 있는데 `memberProfiles` 에 그 플랫폼 URL 이 없어**
뱃지·정렬에서 빠지던 문제를 구조적으로 0건으로 만든다.

## 규칙

- `data/idol_member_sns.json` 레코드에 **실측 수치(Instagram · TikTok > 0)** 가 있고 레코드에 그 플랫폼 URL 이 있는데,
  `data/idol_team_profiles.json` `teams[].memberProfiles[]` 의 같은 필드(`instagramUrl` · `tiktokUrl`)가 **빈 칸**이면 → 그 URL 을 채운다.
- **이미 값이 있으면 절대 덮지 않는다.** 프로필 URL 과 레코드 URL 이 다르면 `conflicts[]` 로 리포트만 하고 그대로 둔다.
  (2027-01-02 현재 TT 충돌 3건: グットクルー 星月れみな · NANIWA NOISE 難波みなみ · Hi-Fi GIRLs PROJECT osaka Morpho 如月 桃花)
- 레코드에 URL 은 있으나 **수치가 null** 인 행은 넣지 않는다 — 리포트 `nullValueUrls` 로만 센다(2027-01-02 현재 49행).
- 조인은 `team-card.js findMemberSnsRecord` 와 같은 규칙: **X 핸들(`xUrl`) 우선 → 없으면 IG URL → TikTok URL**.
- URL 정규형: IG 는 `clean_instagram_url`(추적 쿼리·`@` 제거) · TT 는 `https://www.tiktok.com/@<uniqueId>`.
- 멱등: 채운 뒤 다시 돌리면 `rows 0`.

## 가드 (하나라도 걸리면 스킵하고 `skipped[]` 에 이유)

| 가드 | 이유 코드 |
|---|---|
| 팀 `hidePhotosAndMemberX` · `privacyNotice` (초등학생 보호) | `team_protected` |
| 팀/멤버 `excludeFromRanking` · `excludeFromPromotion` | `team_excludeFromRanking` · `member_excludeFromRanking` … |
| K-POP(한글 팀명·별칭) · 비아이돌(`target_type` artist·character) | `team_kpop` · `team_non_idol` |
| 핸들 ∈ `sync_idol_stay.REMOVED_HANDLES` | `removed_handle` |
| URL ∈ `data/sns_not_found.json` member 확정 죽은 링크 | `sns_not_found` |
| URL 형식이 정규형이 아니다 | `invalid_url` |

## 실행

```
python3 scripts/member_sns_url_sync.py            # dry-run(기본) — 리포트만
python3 scripts/member_sns_url_sync.py --apply    # memberProfiles URL 빈 칸 채움
python3 scripts/member_sns_url_sync.py --json
```

- **5분 파이프라인 연결**: `sync_idol_stay.main()` 이 `oshiste_auto_merge`·`build_team_ids` 직후, `build_teams_doc` 전에
  `member_sns_url_sync.run(BASE, apply=True)` 를 부른다. 같은 실행 안에서 프로필 → `idol_teams` → `idol_teams_web` 까지 반영되고,
  채운 게 있으면 25분 게이트를 건너뛰고 페이지를 다시 만든다. 워크플로 수정은 없다.
- **끄기**: 환경변수 `OSHISTE_MEMBER_SNS_URL_SYNC=0` (기본 1).
- **재발 가드**: `sync_idol_stay` 말미에 `MEMBER_SNS_URL_DRIFT missing=<n> ig=<n> tt=<n> skipped=<n> conflicts=<n>` 를 매 실행 출력.
  0 이 아니면 다음 실행의 자동 sync 가 채운다(보호·충돌·죽은 링크는 스킵이라 세지 않는다).

## 2027-01-02 실측 (적용 전 → 후)

| 항목 | 전 | 후 |
|---|---:|---:|
| 실측>0 인데 `memberProfiles` 에 URL 빈 칸 (플랫폼×행) | **455** (IG 127 + TT 328) | **0** |
| 고유 멤버(핸들) · 행 · 팀 | 363명 · 373행 · 197팀 | — |
| 감춰졌던 팔로워 | TT 1,460,127 · IG 170,579 | 화면·정렬에 반영 |
| 충돌(프로필 값 유지 · 리포트만) | 3 (TT) | 3 |
| 스킵(보호·죽은 링크·제거 핸들 등) | 0 | 0 |
| 값 null + URL 있음(넣지 않음) | 49 | 49 |
| `memberProfiles` 에 tiktokUrl 가진 멤버 | 3,128 | 3,456 (+328) |

- 적용 후 로컬 정합: `export_sns_targets`(data/targets: `miyu_member_ig_targets.csv` −107행 · `summary.json`), `missing_profiles.json` ·
  `missing_solo_sns.json` 의 `profilesSha256` 도 새 프로필 해시로 갱신된다(sync 가 매번 다시 만든다).
- **`idol_member_sns.json` 자체에는 teamId 를 넣지 않았다** — `data/member_sns_totals_report.json` 의 `sha256`·`outBytes` 가
  그 파일의 발행 기록이고 13개 테스트가 그 sha 사슬을 고정한다. `members[].teamId` 는 Phase 3의 새 웹 사본
  `idol_member_sns_web.json` 쪽에서 다룬다(원본은 그대로 — sha 사슬 보존).

## 롤백

커밋 revert 1개(스크립트 + 프로필 URL 455개 + 다시 만든 targets). 또는 즉시 `OSHISTE_MEMBER_SNS_URL_SYNC=0` 으로 신규 채움만 중단.
