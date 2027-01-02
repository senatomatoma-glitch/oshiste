# 🛠️ 오시스테 P0·P1 오연결 · 지역 불일치 수정 (2027-01-03)

감사 보고서 `/workspace/work-mislink-audit-20270103/audit_report.md` · `confirmed_mislinks.csv` · `region_mismatch.csv` 의
**확정 P0 + P1** 만 반영했다(P2 중복 팀 엔트리 병합·P3 재검증 건은 별도).

## P0 — 즉시 정정(팀 공식 링크 오연결 4건 + 멤버 1건)

| # | 팀 (teamId) | 필드 | 이전(오연결) | 수정 후 | 1차 출처(2027-01-03 재확인) |
| ---: | --- | --- | --- | --- | --- |
| 1 | Lexari♡R `tvpwxcd` | links.x · team_social.x · followers.officialX | `x.com/PRiYAnCeR_` (별개 그룹 PRiYAnCeR 공식 · 1,864) | `x.com/LexarioR_` (프로필명 'Lexari♡R' · **1,727** 실측) | 운영사 공식 페이지 monipro.org/lexarior.html · fxtwitter 실측 |
| 2 | Lexari♡R `tvpwxcd` | links.youtube · team_social.youtube · sns_totals.youtube | `youtube.com/@morningbell39` (운영사 モニベル チャンネル · 1,110) | `youtube.com/@LexarioR_Official` (Lexari♡R公式 · **234** 실측) | monipro.org/lexarior.html · 공개 HTML ytInitialData |
| 3 | 漆黒ノ協奏曲 `tlxgagu` | links.x · team_social.x · followers.officialX | `x.com/Otogino_Maoi` (멤버 オトギノマオイ 본인 · 5,107) | `x.com/shikkoku_0729` (漆黒ノ協奏曲〜ｺﾝﾁｪﾙﾄ〜【公式】 · **649**) | オトギノマオイ X bio 「漆黒ノ協奏曲(@shikkoku_0729)」 · 공식 사이트 shikkoku.fancy-music.com · fxtwitter |
| 4 | IVY `tfrtmny` | team_social.instagram | `instagram.com/badivyofficial/` (BAD IVY 공식) | `instagram.com/Ivy_tokyo_/` (프로필 links.instagram 과 동일) | 공식 허브 lit.link/ivytokyo |
| 5 | 七瀬いろは `tb47pgp` | team_social.x | `x.com/nanase_iroha008` (404 구 핸들) | `x.com/nanase_iroha821` (프로필과 동일 · 799) | fxtwitter 실측 |
| 6 | 朝練ガールズ `tguxwor` さやか | memberProfiles.xUrl | `x.com/UFK_YesHappy` (イエスハッピー！ 공식 · 8,439) | 제거(개인 X 미확인) | fxtwitter — 프로필명 'イエスハッピー！' |

## P1 — 멤버 개인 링크 정리 · 공용 계정 오탐 · 지역 base 10팀

### 멤버 공용/동료 계정 오연결 제거(14팀 · memberProfiles URL 43개 — P0 朝練ガールズ 1 + P1 13팀 42)

- Pixy `t4f57es`: ディア·スア·リンジ xUrl `@PIXY_offcl_JP`(팀 공식 · 1,849) 제거 → 멤버 랭킹 오염 제거(디아 1,849명 레코드 삭제, 팀 X 합계 0 → X 랭킹·SNS 합계 이탈)
- 無花果とマシンガン 碧原りりか: tiktokUrl `@riku_tukilaby`(동료 碧原りく 본인 821) 제거
- LumiDay 夏目せな: instagramUrl `@lumiday_mio`(동료 佐伯澪 본인) 제거 — `[추정] lumiday_sena` 미채택(공식 확인 불가)
- 終末のアンセム(えめ·かれん) · ParaLulu(椎名みあ·猫音ゆの·蒼羽そあ) · 思い出とプレゼント(望月のん·谷井ほの) ·
  東京トリロジー(堕天ひよこ·心酔のの) · HiSTORY(4명) · 親不孝Dolls(朝霧めぐ·陰気屋なのは) — 팀 공식 IG → 제거
- ELEVYZ(アイアムアム·十代目るたん) — 팀 공식 TikTok `@elevyz_jp` → 제거
- 乃木坂46 18명 — 팀 공식 TikTok `@nogizaka46_official` → 제거
- AIWO 結城めいか — 팀 공식 IG `@aiwo.official` 제거 + member_sns IG 384 제거
- MAGICAL SPEC AIKA — 팀 공식 IG `@magical_spec` 제거 + member_sns IG 2,340 제거
- idy `t7ezvbv`: 팀 links.tiktok 이 개별 영상 URL(`@dp__syuuka/video/7687556632565370119` · 멤버 秋華 영상) → 제거(팀 공식 TikTok 미확인 · 멤버 개인 TikTok 은 유지) → tiktok_targets.csv 1행 감소
- (보류) にょロボてぃくす メルカ/フルカ 공동 계정 `@merufuru67` — 팀 공식이 아닌 **두 멤버 공동 공식 계정**('公式双子アカウント')으로 확인돼 자동 제거하지 않음

### 지역(base) 보정 10팀 (공식 X/사이트 확인분)

| 팀 | 이전 | 수정 후 | 근거 |
| --- | --- | --- | --- |
| ぜろから☆すた→と | 東京 | 愛知 | GMG 공식 사이트 (名古屋のアイドルプロダクション) · X @0start_gmg PRODUCE @GMG_nagoya |
| AIWO | 東京 | 愛知 | X @AIWO_official location 「名古屋 HATENA CREATION」 |
| CYCLONISTA | 東京 | 愛知 | X @CYCLONISTA_jp location 「Top Athlete Records 名古屋」 |
| ELEVYZ | 東京 | 関西 | X @ELEVYZ_jp bio 「関西2025.2.24 DEBUT」 |
| イロハサクラ | 京都 | 大阪 | X @irohaskr location 「日本 大阪」·FC大阪公認サポーター |
| KRD8 | 大阪 | 兵庫 | X @KRD_08 location 「兵庫県姫路市」·姫路ふるさと大使 |
| Arch Angel | 大阪 | 兵庫 | X bio 「公式運営アカウント from神戸」·공식 사이트 「神戸発」 |
| スイモアマイモン！ | 大阪 | 兵庫 | X @suiama_idol bio 「神戸新アイドルグループ」 |
| Cute Robin | 大阪 | 奈良 | X @CuteRobin_2019 location 「奈良」·「奈良県ご当地アイドル」 |
| Girls be bad | 東京 | 福岡 | X @GBB_info location 「福岡 福岡市 中央区」·공식 사이트 「九州出身・福岡在住のメンバー」 |

**스킵(오탐/불명확)**: Cherie!(愛知 유지 — IDOL Watch 活動拠点 愛知県 · アイドルナビ 名古屋 vs X location 東京),
水木春花(東京 유지 — X location 金沢는 출신지, 실제 라이브는 도쿄 · 활동 거점 확인 불가).

## 파생 데이터 재생성

- `idol_member_followers.json` 재빌드(build_document): members 7,330→7,329 · teams 1,577→1,576 · excluded `no_profile_x` 1 · team base/region·officialX 갱신
- `idol_member_sns.json`: pixy_offcl_jp 레코드 삭제 · IG 2명 null(공유 IG 제외 목록 17→19) · rank 재매핑 → members 7,329 · instagram 3,075→3,073 · badges X 3,597 / X+IG 535
- `idol_sns_totals.json`: Lexari♡R youtube 1,110→234(total 8,295→7,419 · rank 990→1,051) · Pixy 제외(teams 1,639→1,638 · x 1,577→1,576) · 10팀 base/region 갱신
- `sns_sources/result_python_yt_2026-12-30.json` + `team_profiles_state/sns_measure/cache.json`: Lexari♡R 항목 새 채널 실측으로 교체
- `data/targets/*` (summary · missing_* · sns_status_summary · targets CSV) 재생성 · `team_social.json` 5필드 정정

## 검증

- Python 전수 `unittest` 146 모듈 통과 · Node `node --test tests/*.cjs` 471건(469 pass · 0 fail) · `scripts/check_team_ids.py` `TEAM_IDS_CHECK ok` (violations 0 · warnings 55 = 기존 표시명 불일치)
- `.github/workflows/` 무변경 · 금지 출처(`idol-report.com`, `liveidol.blog`) 신규 사용 0
