# 오시스테 X 미수집 멤버 전수 스캔·실측 (2027-01-02)

`oshiste.com` (`senatomatoma-glitch/oshiste`) — `idol_team_profiles.json` 전체 멤버프로필 8,075명 vs X 랭킹 `idol_member_followers.json` 6,945명을 전수 대조해, **X 미수집 멤버 1,130명**을 크레딧 0(공개 HTML·공개 `api.fxtwitter.com` 실측)으로 최대한 채웠다.
세나님 요청(`#126434`): `"x최대한 채우거 싶어"`.

- 금지 출처(`idol-report.com`·`liveidol.blog`) 미사용 · 추정치 0 · `0` 채우기 0 · 미수집은 그대로 null.
- 미성년·보호 대상(`hidePhotosAndMemberX`·`privacyNotice`·초등학생 등)·`Cocotte そら(#js6)`·`excludeFromRanking`/`excludeFromPromotion`·비아이돌·K-POP은 무변경.
- 동명이인 오매칭 방지: X 표시 이름·바이오 또는 팀 공식 페이지의 멤버 링크로 대조(불일치 1건 `satsuki_ax`는 보류).

## 1) 전수 분류 (8,075행)

| 분류 | 행 수 | 내용 |
|---|---:|---|
| RANKED | 7,046 | 이미 X 랭킹(고유 핸들 6,945) |
| A — 프로필에 `xUrl` 있는데 랭킹 밖 | 205 | 우선 `api.fxtwitter.com/<handle>` 실측 |
| B — `xUrl` 없음 | 539 | 팀 공식 사이트·lit.link·profcard·linktree·링크허브 → 멤버 개인 X 링크 스캔(팀 122개) |
| C — 보호·미성년 | 243 | 검색·노출 대상 아님(무변경) |
| C — 비아이돌·K-POP 등 차단 | 42 | 무변경 |

## 2) 실측 결과 (추가 277행 · 고유 핸들 275개 → 신규 랭킹 멤버 266명)

- **A(프로필 X 핸들 204개 실측)**: ok 51 → 이름/팀 일치 50 채택 · **protected 59**(팔로워 비공개) · **suspended 5** · **not found 89**(fxtwitter 404, 재시도 6회 수렴) · 이름 불일치 보류 1(`satsuki_ax`) · 기존 격리 `ic_usagi`(サラ, 262→383, +46.2%)는 급변 가드로 계속 격리(랭킹 미반영, 격리 레코드만 383으로 갱신).
- **B(팀 공식 사이트·링크 스캔 335명/501페이지 → 후보 핸들 232개 실측)**: ok 208 → 팀·이름 일치 채택(멀티팀 111행) · protected 5 · suspended 2 · not found 17.
- **B 솔로(1인 팀) 공식 X 151개 실측**: ok 143 → X 표시 이름에 멤버명 일치 111 + 닉네임 2(`yuzurinpurin`·`ophelia20mg`) + 수동 확인 3(`natsumi_tss_v` 彩星夏海 · `didi_usetsu_co` ウセツ · `soka_ryuji` そうかりゅうじ) = 116.
- 채택 멤버에게는 X 공개 아바타(`avatar_url`)로 **300×300 webp 사진 42명분**도 채워 랭킹 사진 공백 0(파일: `assets/teams/<팀사진>-mN.webp`, `photoSource: official_x_avatar`).
- X 랭킹 밖이라 랭킹에서 빠지던 팀 46개(프로필 보유)가 X 랭킹에 새로 들어왔다(예: MyDearDarlin’ 81위 · SAI ²Rium 285위 · Re:CØRE 152위 · MONODOLL 1,258위). 팀 DB(`idol_teams.json`)에도 정상 반영.

### 전/후 수치 (`idol_member_followers.json`)

| 항목 | 전 (2027-01-01 21:47) | 후 (2027-01-02 01:00) |
|---|---:|---:|
| 랭킹 멤버(고유) | 6,945 | **7,211** (+266) |
| collected(행) | 7,046 | **7,323** (+277) |
| 커버리지 비율 | 87.26% | **90.69%** |
| X 랭킹 팀 | 1,386 | **1,534** (+148) |
| partial / full 팀 | 155 / 1,231 | **157 / 1,377** |
| 오사카 멤버(지역) | 763 | **791** (+28) |
| 도쿄 멤버(지역) | 5,277 | **5,453** (+176) |
| 오사카 팀 | 174 | **199** (+25) |
| 도쿄 팀 | 1,050 | **1,150** (+100) |
| tierCounts | major 555 · underground 6,390 · 팀 59/1,327 | **major 559 · underground 6,652 · 팀 59/1,475** |

- `idol_member_sns.json`: members 7,211 · x 7,211 · instagram 2,957 · tiktok 2,880 · badges X 3,562→**3,828** · uncollected IG 3,988→**4,254** · tiktok 4,065→**4,331** (신규 멤버 IG/TT는 미실측 → null 유지). 기존 멤버 8명(솔로·그룹 겸팀 중복 핸들)은 최신 실측값으로 x·total 동기화.
- `idol_sns_totals.json` 재빌드: teams 1,555→**1,601** · x 1,386→**1,534** · youtube 1,182→**1,202** · instagram 729→**743** · tiktok 771→**785** · youtubeAndInstagram 637→**647** · soloRecovered 169→**67**(X 실측으로 102팀이 X 랭킹으로 편입).
- 스냅샷 `data/follower_snapshots/2027-01-02.json` 신규 저장, `availableSnapshots`에 `2027-01-02` 추가, `comparedTo`는 2026-12-28 그대로.
- `data/targets/` 재생성: `miyu_member_ig_targets.csv`(3,172) · `missing_solo_sns.*`(복구 67/117 · 대상 31) · `summary.json`(profilesSha256 갱신).

## 3) 남은 미수집 (랭킹 밖 752행)

| 사유 | 행 수 | 비고 |
|---|---:|---|
| 공식 사이트/링크 스캔했으나 멤버 X 못 찾음 | 159 | `site_scanned_no_member_x` |
| 공식 사이트 없음 · 팀 공식 X만 있음 | 147 | `no_site_only_team_x` |
| X 핸들 404(재시도 후) — 변경·삭제 가능 | 90 | `x_handle_not_found` |
| X 비공개(보호) 계정 | 59 | `x_protected` (팔로워 비공개) |
| 솔로 팀 공식 X 비공개 | 4 | `solo_team_x_protected` |
| X 정지 계정 | 5 | `x_suspended` |
| 솔로 팀 공식 X 404 | 2 | `solo_team_x_not_found` |
| 핸들 이름 불일치 보류 | 1 | `satsuki_ax`(革命-DOPENESS- さつき) |
| 미성년·보호 | 243 | 대상 아님(무변경) |
| 비아이돌·K-POP 제외 | 42 | 대상 아님 |

**유키가 실시간 X로 마저 확인할 명단**: `data/targets/member_x_missing.csv` (405행 · 미성년 보호/비아이돌 제외) · 요약 `data/targets/member_x_missing_summary.json`
- 2027-01-02 09:27 유키 X 확인 62명은 랭킹에 반영돼 명단에서 빠졌다(467→405행).
- priority 1: 62행 — 프로필 X 핸들이 404·이름 불일치 → 핸들 변경/계정 이전 가능성(최우선).
- priority 2: 275행 — X 링크를 못 찾은 멤버 → 팀명+멤버명으로 X 검색.
- priority 3: 63행 — X 비공개(보호) 계정 · priority 4: 5행 — 정지 계정.
- 지역: 도쿄 237 · unknown 65 · 오사카 34 · other 38 · 나고야 24 · 후쿠오카 7.

## 4) 남긴 메모

- `彩星夏海`(Tan.San.Sui.-VIVID!-) 프로필의 팀 `links.x`는 옛 핸들 `https://x.com/natsumi_tss`(ID 이전됨) 그대로 두고, 멤버 `xUrl`만 새 `https://x.com/natsumi_tss_v`(1,411)로 반영.
- `ic_usagi`(アイコノクラズム サラ)는 급변 가드(직전 262→383, +46.2%)로 랭킹 계속 제외 — quarantine 레코드만 최신 실측으로 갱신.
- 8명(言葉ことね · 岩村 華 · 澪・モンスター · nem仔 · 菅原ひな · キラナ · 鈴原優美 · 黒咲りの)은 그룹·솔로 겸팀 중복 핸들로 멤버 행의 팀 라벨이 솔로 팀으로 이동하고 최신 실측값으로 갱신됐다(양 팀 합계에는 모두 반영).
- `idol_teams.json`의 memberProfiles에도 xUrl/photo를 반영하고, 자동 파이프라인(`sync_idol_stay.py`)을 로컬 실행해 프로필 전용 랭킹 팀 46개 · 오늘 중 갱신된 공연 데이터를 반영했다(자정 롤오버로 메인에서 실패하던 시간 의존 테스트 3건도 이때 갱신).
