# 同一チーム写真ハッシュの点検記録 (`duplicate-team-photos`)

2026-12-31 소규모 잔여 QA ⑧ — `data/idol_team_profiles.json` 의 팀 `photo` 에셋 12개 팀(4그룹)이
같은 SHA-256 해시였다. 한 팀의 사진 파일이 다른 팀으로 잘못 복제된 것인지 공식 X 계정으로 확인한 결과,
**4그룹 모두 공식 X 계정이 같은 계열(공용 프로젝트 계정)이라 아바타 자체가 같은 것**이었고
잘못 복제(오복제)된 사진은 없었다 → 이미지는 교체·삭제하지 않고 유지한다.

| 그룹 | 팀 | 공용 공식 X | 팀 사진 원본 (`photoSource`) | 판정 |
| --- | --- | --- | --- | --- |
| 1 (2팀 · sha256 `ada83ced…`) | `キミイロプロジェクト` · `キミイロユース` | https://x.com/kimiiro_emg (둘 다 같은 계정) | idolwatch_og · `profile_kimiiro_emg.webp` 계열 | 공식 계정 아바타 동일 — 유지 |
| 2 (2팀 · sha256 `c5cf4f16…`) | `Jewel☆Garden` · `Jewel☆Garden-Sprout!!` | https://x.com/_JewelGarden_ (둘 다 같은 계정) | idolwatch_og · `profile__JewelGarden_.webp` 계열 | 공식 계정 아바타 동일 — 유지 |
| 3 (5팀 · sha256 `fc99172b…`) | `HEROINES SCHOOL A1` · `HEROINES SCHOOL A2` · `HEROINES SCHOOL A3` · `HEROINES SCHOOL B1` · `HEROINES SCHOOL C` | https://x.com/Heroineschool (전 클래스 단일 공식 계정) | official_x_avatar (X 프로필 이미지 `pbs.twimg.com/profile_images/1905217221158420481/…`) | 학교 전체 공식 아바타 동일 — 유지 |
| 4 (3팀 · sha256 `be25d56b…`) | `Sugar Lily` · `Aether Note` · `Daisy Noir` | https://x.com/_AtelierPalette (프로젝트 공용 계정) | official_x_avatar (project shared @_AtelierPalette) | 공용 프로젝트 계정 아바타 동일 — 유지 |

- 근거: `data/idol_team_profiles.json` 각 팀의 `links.x` 가 그룹 안에서 모두 같은 공식 X 를 가리키고,
  `photoSource`/`photoSourceUrl` 도 그 공식 X 아바타(또는 같은 계정의 idolwatch_og 이미지)다.
- 팀 공식 X 아바타가 실제로 같은 경우이므로 한쪽 팀만 다른 사진으로 바꿀 공식 출처가 없다
  (`HEROINES SCHOOL` 은 전 클래스가 같은 학교 공식 계정 하나를 쓴다 — X 검색으로 A1~C2 전 클래스 소개 확인).
- 멤버 사진 해시 중복은 같은 인물이 두 팀에 걸쳐 있을 때(겸임·이적 직후) 같은 사람 사진이 양쪽에 남는 정상 케이스이며
  (예: `키미이로프로젝트`↔`키미이로유스` 멤버 3명 · `僕と契約してライヴ信者になってよ。`↔`僕と契約して狂依存してよ…` 등),
  팀 사진 복제가 아니다. 이번 QA 대상은 **팀 사진(team photo) 해시** 4그룹 12팀이다.

재검사 방법:

```python
import json, hashlib, os
from collections import defaultdict
p = json.load(open("data/idol_team_profiles.json"))["teams"]
g = defaultdict(list)
for t in p:
    ph = t.get("photo") or ""
    if ph.startswith("assets/") and os.path.exists(ph):
        g[hashlib.sha256(open(ph, "rb").read()).hexdigest()].append(t["name"])
print({k[:12]: v for k, v in g.items() if len(v) > 1})
```
