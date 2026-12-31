# 🎵 멤버 개인 TikTok 1차 수집(시트 544명) 검증·병합 — 2026-12-31

유키가 접수 큐 139행 / 💬 라운지 273행에 올린 **`TikTok 1차 수집 544명(지하 483명)`** 시트를
검증해 `data/idol_member_sns.json` · `data/idol_team_profiles.json` · `data/idol_teams.json` 에 반영한 기록이다.
세나님 직접 제보 5명(`#119505` · `#119515` · `#119531`, Top 20 `TikTok 未収集`)도 함께 넣었다.

- 시트: `https://docs.google.com/spreadsheets/d/1Hin-ZVyjggcwr85Rd_AXesoklvKBz__d9ZwOWpecfkw` (`TikTok 미수집` 탭)
  — 스냅샷 2026-12-31 10:30 JST · 1,363행 중 **N열 `✅ TikTok URL` 채워진 행 544개**가 대상
- 반영: **529명** (시트 527 + 세나님 제보 2명), 이 중 팔로워 값 **368명** · `null`(미수집) **161명**

## 1. 시트 544행 처리

| 구분 | 건수 | 내용 |
| --- | ---: | --- |
| N열 URL 있음 | 544 | 지하 483 · メジャー 61 |
| **제외** | **16** | 아래 표 |
| 이미 반영 | 1 | ちとせよしの — 09:25 QA 반영분 **306,383**(statsV2 정확값) 유지, 시트 O `306,400` 은 반올림이라 덮지 않음 |
| **신규 반영** | 527 | + 세나님 제보 2명(篠見星奈 · 眠岸ぷりん — 시트 N 공란) = **529** |

### 제외 16명 (2026-12-31 10:34~10:52 JST TikTok 프로필 직접 GET)

| 사유 | 명단 |
| --- | --- |
| 미성년·주니어 보호 팀 (`hidePhotosAndMemberX`·`privacyNotice`·`excludeFromRanking` — 랭킹 밖) | 如月うづき (caSTORY研究生) — 1 |
| `statusCode 10221` (계정 없음/삭제) | キラナ @kirana1024_1 (Qtwins) · 早川夢菜 @tiktok_yunanan · アヤ・エイトプリンス @ayapri_lucy · 福本れみ @remiland_ · 立華みくる @mikuru_nn · 福田ひなた @kareai_hinata · 永尾梨央 @kareai_rio · 高澤百合愛 @kareai_yuria · 胡蝶みお @mio1212vvibe · 真空せいら @seira__._._ · 兎咲ゆづき @yuzu_ki1215 · 萌崎叶乃 @kano_robin · 星﨑もな @hoshizaki_mona · 水瀬冬花 @minase_toka — 14 |
| 단축 링크 미해석 | 蒼井叶 (Ill) `vt.tiktok.com/ZSJeatmqc` → `302 https://www.tiktok.com/?_r=1` (프로필 확인 불가) — 1 |

- 14명 중 11명은 이미 `data/sns_not_found.json`(`member.tiktok`)에 있던 죽은 링크 — 라이브 재확인 결과 그대로 10221.
- 나머지 3명(キラナ · 早川夢菜 · アヤ・エイトプリンス)은 새로 10221 확인.

### 지정 검증 3건

| 멤버 | 결과 |
| --- | --- |
| 弥山りょう (AKANECLUB.) `@ryo_akanec` | `https://www.tiktok.com/@mymx.com` — **statsV2 11,949**(display 11,900 · nickname 青椒肉絲 · signature `AKANECLUB. 弥山りょうです`) → 시트 O `12,000` 대신 **11,949** 반영 |
| キラナ (Qtwins) `@kirana0717` | `@kirana1024_1` → **10221** → 이번 반영 제외 |
| 山内 祐奈 (HKT48) `@yuna_0706hkt` | 시트 N `@yuna_hkt48` → **10221**(죽음) → 실계정 **`@yuna.y_07`** (statsV2 **1,604** · nickname ゆうな · signature `山内祐奈です！`) 확인 후 반영. `@yuna_hkt48` 은 TikTok URL 로 어디에도 안 들어감(IG 핸들은 그대로) |

### 세나님 직접 제보 5명 (라이브 statsV2 재확인 — 10:38 JST)

| 멤버 (팀) | URL | 팔로워 | 시트 |
| --- | --- | ---: | --- |
| ねこみ (かけっこ！) | `@nekomii_o` | 228,581 (display 228,600) | N·O 있음 → O 228,600 대신 정확값 |
| 田島櫻子 (Onephony) | `@onephony_sakurako` | 233,141 | N 있음 · O 공란 → 정확값 |
| 恋星はるか (のんふぃく！) | `@haruchan__148` | 385,027 | N 있음 · O 공란 → 정확값 |
| 篠見星奈 (あまいものつめあわせ) | `@shinomi_seina` | 565,914 | N 공란 → 신규 |
| 眠岸ぷりん (NANIMONO) | `@purin_oi4` | 276,113 | N 공란 → 신규 |

### 팔로워 값 — `null` 규칙

- 시트 O열 값 그대로 **361명** + 지정 정확값(statsV2) **7명** = **368명**
- O열 공란 **161명** → **0 이 아니라 `null`(미수집)** — 프로필 `tiktokUrl` 만 넣고 `idol_member_sns.json` 의 `tiktok` 은 null
  (`status: ok_url_only` 레코드 — 합계·보유 수에는 안 들어감)
- O열 값은 **정확값과 반올림 표시값 혼재**: 365개 중 75개(20.5%)가 100 단위 = TikTok 표시 반올림값
  (샘플 실측: O 19,400→19,398 · 212,600→212,648 · 56,900→56,883 · 84,600→84,587 · 21,400→21,382 · 27,700→27,659 · 12,000→11,949).
  - 미카 파일럿(공식 사이트·X OG 경유)에서 온 값은 statsV2 정확값(108,525 · 104,261 · 103,837 등)
  - 재기도 있음: O 208→라이브 209, O 2,716→2,681 (수집 시점 차이)
  - **O 공란 161명 중 5명**은 이미 파일럿에서 statsV2 정확값을 확인: 伊藤百花 200,679 · 天野香乃愛 88,323 · 月野もあ 84,393 · 逢田珠里依 54,555 · 大西葵 54,301 (이번엔 브리프대로 null 유지)

## 2. 프로필 (memberProfiles[].tiktokUrl)

- `data/idol_team_profiles.json`: 빈칸 **497명 채움** · 기존 URL 이 죽은 링크/오매칭이던 **28명 교체** · 같은 URL 4명 그대로
- `data/idol_teams.json`(사이트가 실제로 읽는 파일): 빈칸 486 채움 · 28 교체 (프로필에만 있고 이벤트 행이 없는 11개 팀은 `idol_teams.json` 에 행 자체가 없음)
- 교체 28명 — 기존 URL 이 **확인된 죽은 링크(10221) 25명** + **팀 공식 계정 오매칭 2명**(櫻井みお `@suteneko_cats` → `@nyandesukaaa` 11,400 · さたん `@novelnoah1` → `@_satatatan_` 4,981) + **0팔로워 다른 계정 1명**(月詠羽ことり `@kkk_0201` → `@.tsukuha` 208).
  살아있는 정상 URL 은 하나도 덮지 않았다.
- 합계: `idol_team_profiles.json` tiktokUrl 2,282 → **2,779** · `idol_teams.json` 2,281 → **2,767**

## 3. `data/idol_member_sns.json` (build_member_sns_totals.py 재빌드)

| | 변경 전 | 변경 후 |
| --- | ---: | ---: |
| tiktok 값 있는 멤버 | 2,026 | **2,392** (+366) |
| 배지 `X+IG+TT` | 1,539 | **1,905** |
| 배지 `X+IG` | 1,360 | **994** |
| 배지 `X` / `X+TT` | 3,580 / 487 | 3,580 / 487 |
| **X+IG 멤버 중 TikTok 보유율(값 기준)** | **53.09%** (1,539/2,899) | **65.71%** (1,905/2,899) |

- +366 = 반영 529명 중 값 368명 − 가드 2명(月白りか 비율 이상치 · 稲荷めりぃ 공유 핸들).
- URL 확인 기준(값 null 161명 포함)으로 보면 X+IG 멤버 2,899명 중 TikTok URL 보유 2,066명 = **71.3%** (유키 예상 "53%→72%" 와 같은 계산).
- 가드: `tt_team_official` 8→6 (팀 공식 오매칭 2명이 개인 계정으로 바뀜) · `tt_ratio_outlier` 3 (月白りか 등 그대로) · `shared_tiktok_url` 2 · **`tt_ratio_verified_ok` 1→2** — 長池風果(Re:IDOL) 124,900 은 X 2,316 대비 53.9배라 이상치 가드에 걸리지만, X 프로필(@reidol_fuka) OG 바이오의 TikTok 링크(t.co/5WudCfT41E → tiktok.com/@reidol_fuka)와 statsV2 nickname `長池風果【Re:IDOL】` 로 본인 계정 확인 → 통과(euph__kanon 과 같은 규칙).
- `sources.tiktok` 에 `batch1` · `steeringAdds` · `verifiedOk` 표기. `data/member_sns_totals_report.json` 도 같은 해시로 갱신.
- 검증 체크 1건 정비: 09:25 QA 보호 팀 정리로 랭킹(6,966명)에서 빠진 IG numeric 2명(あふたん PINKY ROCKETS · 如月うづき caSTORY研究生)을 IG 기대값에서 제외해 계산(`2899 == 2918 − 2 − 17 shared − 0`).

## 4. `data/sns_not_found.json` 재빌드

- `member.tiktok` 121 → **96** (교체된 죽은 URL 25개 제거 · 새로 추가 0 · `member.instagram` 168 · `team.instagram` 10 · `team.tiktok` 34 그대로)
- 새로 반영한 TikTok URL 중 dead 목록과 겹치는 것 **0건**

## 5. 검증

- 신규 테스트 `tests/test_oshiste_20261231_tiktok544_merge.py` 13건 — counts · 지정 3건 · 제보 5명 · null · 보호 가드 · excluded · sns_not_found 충돌 0 · 프로필/팀 파일
- 기존 테스트 최소 갱신: `tests/test_oshiste_member_sns_ranking.cjs` (tiktok 2,026→2,392 · tt_team_official 8→6 · 핸들 5개) · `tests/test_oshiste_sns_not_found.py` (member.tiktok 121→96)
- Python 1,705건 + Node 383건 통과(잡 1은 기존 skip).

## 6. batch2 — null 161명 + 시트 O 반올림 71명 statsV2 실측 (2026-12-31 11:15~11:26 JST)

무료·읽기 전용 순차 GET(`urllib` + 일반 브라우저 UA + `ja-JP`, 요청 간 1.5~2.0초 sleep, `--resume` 체크포인트)으로 232명의 TikTok 공개 프로필 `statsV2.followerCount` 를 직접 실측했다. 차단(403/429/캡차/빈 응답) 0건 · 연속 차단 중단 없음.

| 구분 | 대상 | 결과 |
| --- | ---: | --- |
| null(O 공란) 161명 | 161 | **statsV2 정확값 128명** 채움 · **죽은 링크 32명**(statusCode 10221 → `sns_not_found` 등재) · **gated 1명** (鳴音すず @suzu2341 — statusCode 209002, 계정 존재 확인 코드라 죽은 링크 아님 → null 유지) |
| 시트 O 100단위 반올림 71명 | 71 | **전원 statsV2 정확값으로 교체** (예 立花琴未 461,500→**461,495** · 松本ももな 393,000→**392,989** · 大信田美月 85,600→**85,574** · 河口夏音 39,200→**39,248** · 長池風果 124,900→**124,874**) |

- 채택 조건: `webapp.user-detail.statusCode == 0` · `statsV2.followerCount` 정수 > 0 · `uniqueId` == 요청 핸들. 10221(계정 없음)은 죽은 링크, 209002 는 계정 존재 gated(제외 목록에도 안 넣음).
- 결과: `tiktok` **2,392 → 2,520**(+128) · `X+IG+TT` 1,905 → **2,033** · `X+IG` 994 → **866** · **X+IG 멤버 2,899명 중 TikTok 보유율 65.71% → 70.13%** · `sns_not_found` member.tiktok 96 → **128** · `member_sns_totals_report.json` `allPass: true`.
- 가드 변동 없음: tt_team_official 6 · tt_ratio_outlier 3 · shared_tiktok_url 2 · tt_ratio_verified_ok 2.

## 7. tiktokUrl 추적 쿼리 정규화 (#119718)

유키 라이브 검증 통과 후 세나님 요청으로 `memberProfiles[].tiktokUrl` 에 남은 추적 쿼리를 제거했다 — **32명**(`idol_team_profiles.json` 23팀 32명 · `idol_teams.json` 32명 · `idol_member_sns.json` tiktokUrl 32명).

- 제거 패턴: `?is_from_webapp=1&sender_device=pc` · `?_t=…&_r=1` · `?lang=ja-JP` · `#`
- 예: 山内瑞葵(AKB48) `https://www.tiktok.com/@zukky_48?is_from_webapp=1&sender_device=pc` → **`https://www.tiktok.com/@zukky_48`**
- 같은 계정 URL 정규화만 — `status`·팔로워 변동 없음(山内瑞葵 56,243 유지). `instagramUrl`·`xUrl` 은 건드리지 않음(참고: instagramUrl 쪽에도 `?igsh=…`/`?utm_source=` 꼬리표 11건이 남아 있음 — 별도 판단 필요).

## 8. batch3 — TikTok 2차(시트 미반영 322명) 채택 261명 병합 (2026-12-31 13:47~14:00 JST)

시트 `TikTok 미수집` 탭(1Hin-ZVyjggcwr85Rd_AXesoklvKBz__d9ZwOWpecfkw, 13:45 JST 스냅샷)에서
**N열 TikTok URL 이 있고 아직 데이터에 값이 없는 322명**을 무료 statsV2 실측(순차 GET · 1.5~2.0초 sleep · 차단 0)으로 확인해
**채택 261명**을 `idol_member_sns.json` · 프로필 · `sns_not_found` 에 반영했다.

| 구분 | 건수 | 내용 |
| --- | ---: | --- |
| 대상 | 322 | 유키 236 · 아이미 61 · 미유 24 · 미카 1 (제외 2: 如月うづき 보호 팀 · 蒼井叶 단축링크 미해석) |
| **채택** | **261** | `statusCode 0` · `uniqueId` 일치 · `followers > 0` — 전원 기존 배지 `X+IG`(TikTok 값 null) |
| 가드 | 2 | 月白りか `tt_ratio_outlier`(263,856 vs X 1,042 = 253.2배) · 稲荷めりぃ `shared_tiktok_url`(중복 X 레코드 2개) → **null 유지** |
| gated | 1 | 鳴音すず `@suzu2341` 209002(계정 존재/제한) → null 유지 · `sns_not_found` 미등재 |
| not_found | 58 | 10221 — 기존 목록 44 + **신규 14**(早川夢菜·中山星香·仁科茉彩·アヤ・エイトプリンス·西尾希美·浅尾桃香·恋瀬ひまり·鈴木恋奈·辺見レナ·小松せな·キラナ·皇死楼·山内春奈·小蓮実咲) |

- 프로필 `memberProfiles[].tiktokUrl`: **빈칸 256 채움 · 죽은/gated URL 5 교체**(長友彩海 `@ayami_48`→`@ayami_akb48` 27,169 · 中畑里捺 `@rinacha1210`→`@riiina_1210` 1,182 · 森乃ゆめは `@yumeha1026`→`@yumeha_mbt` 5,441 · 小田桐ななさ `@kareai_nanasa`→`@kareai_nanasa_official` 36,212 · りた `@wgmm__rita`(gated)→`@wgmm_rita` 96). 살아있는 정상 URL 덮어쓰기 **0**.
  - 표기 변형 중복 팀 행(`MyDresscode` · `Y∀KiN` · `ワガママきいて？？` 등 같은 X 핸들)에도 같은 URL 반영 — `idol_team_profiles.json` 2,779 → **3,037**(+256+2) · `idol_teams.json` 2,778 → **3,036**(+248+10).
- `data/idol_member_sns.json` 재빌드:

| | 변경 전 | 변경 후 |
| --- | ---: | ---: |
| tiktok 값 있는 멤버 | 2,520 | **2,781** (+261) |
| 배지 `X+IG+TT` | 2,096 | **2,357** |
| 배지 `X+IG` | 871 | **610** |
| 배지 `X` / `X+TT` | 3,574 / 424 | 그대로 |
| **X+IG 멤버 중 TikTok 보유율(값 기준)** | 70.64% | **79.44%** (2,357/2,967) |

(멤버 6,965명 · `X+IG` 그룹 2,967명 · 미수집 tiktok 4,184명 · `member_sns_totals_report.json` `checks` 17건 allPass)

- `data/sns_not_found.json` `member.tiktok` 128 → **137**(신규 14 추가 − 교체로 살아난 옛 URL 5 제거). `member.instagram` 154 · `team.*` 그대로. 새로 반영한 261개 URL 중 dead 목록 충돌 **0**.
- `data/member_sns_totals_report.json` `allPass: true` · `sources.tiktok.batch3` 에 대상/채택/가드/교체 이력 기록.
- 검증: 신규 `tests/test_tiktok_batch2_261.py` 12건 · 갱신(tiktok544_merge · tiktok_statsv2_232 · ig66_merge · sns_not_found · member_sns_ranking.cjs) · Python 1,777건 · Node 382 pass.

## 9. batch4 — TikTok 3차(유키 2차 추가분 104명) 채택 104명 병합 (2026-12-31 14:59~15:04 JST)

시트 `TikTok 미수집` 탭(1Hin-ZVyjggcwr85Rd_AXesoklvKBz__d9ZwOWpecfkw, 14:57 JST 스냅샷)에서 유키가 13:56~14:38 `2차`로 새로 채운
**N열 TikTok URL 104명**을 무료 statsV2 실측(순차 GET · 1.5~2.0초 sleep · 차단 0)으로 확인해 **채택 104명**을 `idol_member_sns.json` · 프로필 · `sns_not_found` 에 반영했다.

| 구분 | 건수 | 내용 |
| --- | ---: | --- |
| 대상 | 104 | 전원 유키 `2차` 기입분 (기존 922행 중 미반영 165 = 신규 104 + 기존 dead 58 + 가드 2 + gated 1) |
| **채택** | **104** | `statusCode 0` · `uniqueId` 일치 · `followers > 0` — 전원 기존 배지 `X+IG`(TikTok 값 null) |
| 가드 | 0 | 비율 이상치(최대 21.13배) · 공유 핸들 · 팀 공식 · 보호·K-POP 해당 0 |
| gated | 1 | 鳴音すず `@suzu2341` 209002(계정 존재/제한) → null 유지 · `sns_not_found` 미등재 (1차·2차·3차 동일) |
| not_found | 0 | 신규 죽은 링크 0 (104 전원 생존 계정) |

- 프로필 `memberProfiles[].tiktokUrl`: **빈칸 95 채움 · 죽은 URL 9 교체** — 島田杏南 `@anna.metasen5`→`@anna_metasen` 1,131 · 藤野ゆず `@sophia_yuzu`→`@sophia_yuzu_` 1,544 · 揺みなも `@yurumina_syqsyq`→`@minamo_syqsyq` 149 · 加賀美るい `@ruikagami_sp`→`@ruitankagami` 1,718 · 水城さあら `@sqarq_s2`→`@paralulu_saara` 960 · 向葵あむ `@amuhimeno2nd`→`@hinata_amutan` 263 · かぐや `@noidol_new`→`@noidol_kaguya` 1,388 · 雨咲ゆめ `@yume_amesaki1118`→`@yume_amesaki` 1,513 · 日向ひな `@yoake_hina`→`@hina__vega` 788 (9건 모두 기존 URL 이 10221 죽음 확인). 살아있는 정상 URL 덮어쓰기 **0**.
  - 표기 변형 중복 팀 행(SAKA-SAMA · ワガママきいて？？)에도 같은 URL 반영 — `idol_team_profiles.json` 3,037 → **3,133**(+95+1) · `idol_teams.json` 3,037 → **3,133**(+94+2).
- `data/idol_member_sns.json` 재빌드:

| | 변경 전 | 변경 후 |
| --- | ---: | ---: |
| tiktok 값 있는 멤버 | 2,781 | **2,885** (+104) |
| 배지 `X+IG+TT` | 2,357 | **2,461** |
| 배지 `X+IG` | 610 | **506** |
| 배지 `X` / `X+TT` | 3,574 / 424 | 그대로 |
| **X+IG 멤버 중 TikTok 보유율(값 기준)** | 79.44% | **82.95%** (2,461/2,967) |

(멤버 6,965명 · 미수집 tiktok 4,080명 · `member_sns_totals_report.json` `checks` allPass)

- `data/sns_not_found.json` `member.tiktok` 137 → **128**(교체로 살아난 옛 URL 9개 제거 · 신규 0). `member.instagram` 154 · `team.*` 그대로. 새로 반영한 104개 URL 중 dead 목록 충돌 **0**.
- `data/member_sns_totals_report.json` `allPass: true` · `sources.tiktok.batch4` 에 대상/채택/교체 이력 기록.
- 검증: 신규 `tests/test_tiktok_batch3_104.py` 12건 · 갱신(tiktok544_merge · tiktok_statsv2_232 · ig66_merge · tiktok_batch2_261 · sns_not_found · member_sns_ranking.cjs) · Python 1,818건(스킵 4) · Node 390 pass/1 skip.
