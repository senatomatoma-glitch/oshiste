# 🧹 오시스테 P2 — 중복 팀 엔트리 병합 (2027-01-03)

감사 산출물 `duplicate_team_entries.csv`(13쌍) 중 **공식 X/사이트로 같은 팀임이 확실한 11쌍**을 정본으로 병합했다.
방식: 별칭 프로필 삭제 + 정본 프로필 `aliases`/`links` 보강 → `TEAM_ALIASES` 등록 → `sync_idol_stay` 재빌드로 `idol_teams` 별칭 행(`aliasOf`) 생성 → followers·member_sns·sns_totals·targets 재생성.

## 병합 11쌍 (정본 ← 별칭)

| # | 정본 (공식 X 표시명) | 별칭(흡수) | 근거 (2027-01-03 확인) |
| ---: | --- | --- | --- |
| 1 | クモリノチ。 | 曇りのち、 | X @Kumorinochi2024 표시명 'クモリノチ。' · IG/TikTok/YouTube 핸들 동일 · 멤버 おと·かい·みりん 동일 |
| 2 | ±♡（プラマイハート） | MeMeQ | 개명(구명 MeMeQ). X @PMH_info 「10.27 新グループ ±♡(プラマイハート) としてデビュー」 · IG/TikTok/lit.link(memeq_info) 동일 · 멤버 3명 동일 · YouTube 763 이관 |
| 3 | サークルライチ塾生三期 | サークルライチ塾生 | X @CLjukusei 표시명 'サークルライチ塾生三期' · TikTok 동일 · 4명(翡翠·MiMYON·真白なの·アルマゲ・ドン) 동일. 구 명단 전용 4명(@hamu_nemuri·@qu_ua0·@yukimiya_88·@hrnull_)은 랭킹에서 빠짐 |
| 4 | Morpho | Hi-Fi GIRLs PROJECT osaka Morpho | X @HF_Morpho 표시명 'Morpho'(bio 〖Hi-Fi GIRLs PROJECT osaka〗 Morpho公式アカウント) · TikTok @hifi_morpho · 멤버 5명 핸들 동일 |
| 5 | Poifull | Hi-Fi GIRLs PROJECT osaka Poifull | X @HF_Poifull 표시명 'Poifull' · TikTok @hifi_poifull · 멤버 5명 핸들 동일 |
| 6 | ちくわ | ちくわﾁｬﾝ | X @husky_chikuwa(표시명 'ちくわﾁｬﾝﾃﾞｽ') 공유 · YouTube @chikuwa_chandesu(1,590 · 'ちくわチャンネルデス') 정본으로 이관 |
| 7 | OS1 | OS1（オーエスワン） | X @osone0820 표시명 'OS1(オーエスワン)【公式】' · lit.link/osone0820 — 전각 괄호 표기 차이. 멤버 水城みんと·銀牙ゆき · 사진 이관 |
| 8 | RURU:MERRY | ルルメリー | X @RURUMERRY_idol 표시명 'RURU:MERRY' · 같은 X |
| 9 | 泡沫リリックス | 泡沫Lyrics | X @utakatalyrics 표시명 '泡沫リリックス'(うたかたリリックス) · 공식 사이트 utakata.net 동일 |
| 10 | ばたんキュン | ぱたんキュン | X @batakyun_idol 표시명 'ばたんキュン'(2020-11 개설) · 공식 표기 ばたんキュン |
| 11 | Lily's Doll | ꒰ঌ Lily's Doll ໒꒱ (표시명) | `TEAM_DISPLAY_NAME_OVERRIDES['lilysdoll']='Lily's Doll'` — 장식 표기로 굳은 팀 행 이름을 공식 표기로. 'Lily's Dolls' 는 별칭 행(aliasOf) 유지 |

## 보류 2쌍 (임의 병합 안 함)

- **大阪24区ガールズ ↔ 新生★大阪24区ガールズ** — 기존 보류 쌍. 新生★ 은 淀川れいら 1명만 등재된 별개 편성(2027 お正月特別編成 등 별칭 행과 공존) · 공식 X @osaka24girls 공유지만 편성·시기를 나눠 운영 → 자동 병합 보류.
- **白瀬乃愛 ↔ 白瀬乃愛(政田桃子)** — 솔로 활동명 병행(같은 X @noa_shirase·공식 사이트). 활동명 표기 차이로 보이나 본명 표기 팀 행(YouTube 220 · TikTok 1,354)이 따로 실측돼 있어 자동 병합 보류.

## 수치 변화 (전 → 후)

| 항목 | 전 (P0·P1 후) | 후 (P2) |
| --- | ---: | ---: |
| idol_team_profiles 팀 | 2,661 | 2,651 (−10, 별칭 10 프로필 삭제 · Lily's Doll 은 유지) |
| team_ids active / merged | 4,315 / 1,145 | 4,305 / 1,155 |
| idol_teams 별칭 행(aliasOf) | 1,144 | 1,154 |
| followers members · teams · collected | 7,329 · 1,576 · 7,439 | 7,325 · 1,573 · 7,435 |
| followers totalMembers | 8,137 | 8,119 |
| member_sns members (X) · X 배지 | 7,329 · 3,597 | 7,325 · 3,593 |
| sns_totals teams · x · youtube · tiktok | 1,638 · 1,576 · 1,222 · 792 | 1,634 · 1,573 · 1,222 · 792 |
| sns_totals soloRecovered | 62 | 61 (ちくわﾁｬﾝ→ちくわ) |
| team_social 팀 | 1,825 | 1,820 (별칭 키 5 삭제) |
| sns_totals badges | X 261 · X+YT 320 · YT 41 | X 257 · X+YT 321 · YT 40 |

- ちくわ: X 10,126 + **YouTube 1,590** = 11,716 (X+YT) · ±♡（プラマイハート）: X 3,793 + YouTube 763 = 4,556 · Morpho X+YT 3,074 · Poifull X+YT 4,417 · サークルライチ塾生三期 70,370 (6명) — 각 정본 랭크: ちくわ 767, ±♡ 1,195(구 MeMeQ 1,197), Morpho 1,280, Poifull 1,160, 三期 159.
- 제거된 랭킹 팀 4: サークルライチ塾生 · Hi-Fi GIRLs PROJECT osaka Morpho · Hi-Fi GIRLs PROJECT osaka Poifull · MeMeQ(→±♡ 로 개명) · ちくわﾁｬﾝ(soloRecovered).
- 랭킹에서 빠진 멤버 4명: 儚夢はむ @hamu_nemuri · 夜廻あう @qu_ua0 · 雪宮しう @yukimiya_88 · メロ月はる @hrnull_ (구 サークルライチ塾生 명단 전용).

## 검증

- Python 전수 `unittest` 통과 · Node `node --test tests/*.cjs` 471건 (469 pass / 0 fail) · `scripts/check_team_ids.py` `TEAM_IDS_CHECK ok` (violations 0 · warnings 54)
- `.github/workflows/` 무변경 · 금지 출처 0
- 과거 스냅샷 `data/follower_snapshots/2027-01-02.json` 은 `build_team_ids` 스탬프가 병합 teamId 로 재해석(teamId만 변경, 순위·값 그대로)
