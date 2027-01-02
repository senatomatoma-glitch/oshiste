# Red Radiance · 東京CuteCute 겸임 3명 단독 사진 교체 (2027-01-02)

세나님 IMG(2027-01-02 10:01) — `Red Radiance` 멤버 `西萌葉` · `小見山沙空` 의 사진이 **2분할 콜라주**(`東京CuteCute` + `Red Radiance`), `柚谷双葉` 은 흰 옷 단독 컷이었다.
공식 1차 출처 **gceinc.net**(株式会社グッドチョイスエンタテインメント · 공식 사이트) 멤버 페이지의 単独 아ー写(614×960)을 얼굴 중심 300×300 정사각 크롭 → WebP(quality 82, method 5)로 교체했다. 금지 출처(`idol-report.com` · `liveidol.blog`) 0 · 추정 0.

| 팀 | 멤버 | 자산 | 공식 출처 (alt) | 이전 |
|---|---|---|---|---|
| Red Radiance | 柚谷双葉 | `assets/teams/redradiance-m4.webp` | `2025/03/img_red_radiance_futaba_20260512.webp` (Red Radiance 柚谷 双葉) | 흰 의상 단독 컷 |
| Red Radiance | 西萌葉 | `assets/teams/redradiance-m5.webp` | `2025/03/img_red_radiance_moeha_20260512.webp` (Red Radiance 西 萌葉) | 2분할 콜라주 |
| Red Radiance | 小見山沙空 | `assets/teams/redradiance-m6.webp` | `2025/03/img_red_radiance_sara_20260512.webp` (Red Radiance 小見山 沙空) | 2분할 콜라주 |
| 東京CuteCute | 西萌葉 | `assets/teams/cutecute-m4.webp` | `2024/10/img_tcc_talent_20260910_moeha.webp` (西 萌葉) | 2분할 콜라주 |
| 東京CuteCute | 小見山沙空 | `assets/teams/cutecute-m5.webp` | `2024/10/img_tcc_talent_20251010_sara.webp` (小見山 沙空) | 2분할 콜라주 |
| 東京CuteCute | 柚谷双葉 | `assets/teams/cutecute-m6.webp` | `2024/10/img_tcc_talent_20260910_futaba.webp` (柚谷 双葉) | 2분할 콜라주 |

출처 URL 접두사: `https://gceinc.net/wp/wp-content/uploads/` — 멤버 페이지 `https://gceinc.net/talent/tcc-moeha/` · `/tcc-sara/` · `/tcc-yuzutani-futaba/`.

- 크롭: 614×960 원본에서 정사각 600(小見山沙空 TCC 만 614 전폭) · y 오프셋 20~70px (얼굴 중심) → 300×300 LANCZOS.
- 데이터: `memberProfiles` 6명에 `photoSource: "official_site"` · `photoSourceUrl: <위 공식 이미지 URL>` 추가 (`idol_team_profiles.json` · `idol_teams.json` 미러 동일). 경로·순서는 그대로. `data/idol_member_followers.json` 의 `photo` 경로도 기존 m4/m5/m6 그대로라 파일만 교체됨.
- 파생: `data/idol_team_profiles.json` 변경으로 `data/targets/summary.json` 의 `profilesSha256` 재생성(`scripts/export_sns_targets.py`, 변경 파일 1개).
- 나머지 `Red Radiance` 멤버(Chara · 茉音華 · 星宮ほのか)는 이미 같은 공식 아ー写 계열의 빨간 의상 단독 컷, `東京CuteCute` 나머지 4명도 단독 컷이라 손대지 않았다.

## 해시 (교체 전 → 후)

| 자산 | 이전 sha256 | 이후 sha256 |
|---|---|---|
| redradiance-m4.webp | `0ca0f2ee…067df3` | `64c2e06187084f5d5e66fb6fa91244084515bc36c83e6d98103ccd443305183c` |
| redradiance-m5.webp | `9d8a0d30…51dd73` | `180c6ab8478b8771faf0aa4bc68238ea5b96a4bd48ce8455ee829419f19afb04` |
| redradiance-m6.webp | `735ab942…8cdc135` | `77fe7a0e355f8e1d2caddcb972f4952d18bbad0a6f9766b620a81d9f38dac089` |
| cutecute-m4.webp | `86fe002b…bd134e` | `d83127446ab4e844b815d140b83d10f9b0c8638e0c9e31023c04d2c4f0ec804a` |
| cutecute-m5.webp | `607c1902…d9dff` | `9c571238a7c81454c648506a9557be1b76d24ffd10058544520dd4611efb764c` |
| cutecute-m6.webp | `3547fb9f…a76fdb` | `73f369813acaaad4dabfc069acaecbaf0dd07bf9fc859db226ace3ec1b2f7d80` |

회귀 테스트: `tests/test_oshiste_20270102_redradiance_photos_member_sort.cjs` (에셋 300×300 WebP · 해시 · photoSource · 표시 순서).
