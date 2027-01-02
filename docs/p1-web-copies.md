# P1 경량화 — 웹 사본 3종 + 스테이징 이미지 중복 정리 (2027-01-02 · DB 교통정리 Phase 3)

원본 데이터는 그대로 두고, **웹 프런트가 읽는 필드만 남긴 파생 사본**을 `sync_idol_stay` 가 매 동기화마다 다시 만든다.
(P0 의 `idol_teams_web.json` · `idol_teams_index.json` 과 같은 패턴 · 원본 불변, 사본은 compact JSON, `write_if_changed` 멱등.)

| 웹 사본 | 소비자 | 원본 | 뺀 것 | 2027-01-02 실측 raw / gz |
|---|---|---|---|---:|
| `data/idol_planner_events_web.json` (신규) | `assets/planner.js` | `idol_planner_events.json` (38필드) | 16필드: cat · region · endAt · detailUrl · organizerUrl · organizerName · priceJpy · ticketUrl · saleStart · ticketSales · saleEnd · validFrom · walkIn · walkInNoteJa · walkInNoteKo · soldOut | 2,320,051 / 360,788 (원본 3,578,635 / 541,291 → **−1,258,584 raw · −180,503 gz**) |
| `data/idol_member_sns_web.json` (신규) | `assets/ranking.js` · `assets/team-card.js` | `idol_member_sns.json` | members[] 유도 4필드 `total` · `platforms` · `uncollected` · `badge`(프런트 참조 0 · team-card.js 가 직접 합산) | 951,569 / 179,573 (원본 2,130,631 / 220,175 → **−1,179,062 raw · −40,602 gz**) |
| `data/idol_member_followers_web.json` (신규) | `assets/ranking.js` · `assets/team-card.js` | `idol_member_followers.json` | members[] `xUrl`(100% == https://x.com/+handle) · `checkedAt` | 3,757,623 / 661,116 (원본 5,330,032 / 739,517 → **−1,572,409 raw · −78,401 gz**) |

- ★ `idol_member_followers_web.json` 의 members[] `team` · `tier` · `category` · `region` · `base` 는 **절대 빼지 않는다** — `ranking.js` 의
  `filteredMembers()` 가 `tierAllows(m)` · `regionAllows(m)` 로 멤버 행을 직접 거른다(2027-01-02 코드 확인).
- ★ `idol_member_sns.json` 자체엔 teamId 를 넣지 않았다 — `data/member_sns_totals_report.json` 의 sha256 사슬(13개 테스트)을 지키려고.
  웹 사본은 경량화 대상이라 teamId 도 넣지 않았다(멤버→팀은 handle→followers.teamKey 로 이미 연결).
- 캐시 버스터: `planner.html` planner.js `?v=20270102a` · `ranking.html` ranking.js `?v=20270102b` · team-card.js `?v=20270102d`
  (`ranking.html` · `idol-stay.html` · `config/idol_stay_template.html`).
- 안전 가드: `planner_web` 는 `checks`(public_safety_violations)에 넣었다(통과). 멤버 사본 2종은 본문 숫자(팔로워·순위)가
  702·705·802·803·805 와 우연히 같아 호실 번호 패턴에 오탐 → `checks` 에서 제외(주소·방 정보가 없는 랭킹 문서).

## 스테이징 이미지 중복 정리 (−94.3MB)

- `scripts/oshiste_auto_merge.py`: 스테이징 → 라이브 사진을 **copy → move**. 라이브에 성공적으로 쓴 뒤(같은 크기 확인) `os.remove(src_img)`.
- `scripts/prune_profile_staging_images.py` (신규 · 기본 dry-run · `--apply`):
  - 삭제 후보 = `assets/teams/` 에 같은 이름이 있고 **md5 가 같은** `data/team_profiles_state/images/` 파일.
  - 보호: 병합 대기(라이브 프로필에 아직 없는) 스테이징 팀의 사진(`pending_staged_payload`) · md5 가 다른 파일(`md5_differs`) · 라이브에 없는 사진(`not_in_live_assets`).
  - 사후 가드 `dupAfter=0` (pending 보호분 제외 남은 md5 중복 0) · `oshiste_auto_merge --dry-run` 의 `photo_file_missing` 0.
- 1회 실행 2027-01-02: **7,182장 · 94,295,770 B (89.93MiB / 94.3MB) 삭제** · 보존 49장(스테이징 전용 31 · md5 다름 9 · 병합 대기 9) · `dupAfter=0`.
  (설계안의 7,192장은 병합 대기 사진 보호 전 수치 — 보호 후 실측 7,182.)

## 롤백

Phase 3 커밋 revert 1개 — 웹 사본 3종 삭제 + 프런트 fetch URL 원복(캐시 버스터 포함) + `auto_merge` 에서 `os.remove` 제거 + 삭제한 7,182장 복구(git).
`prune_profile_staging_images.py` 는 기본 dry-run 이고 sync 파이프라인에 연결하지 않았다(수동 실행 전용).
