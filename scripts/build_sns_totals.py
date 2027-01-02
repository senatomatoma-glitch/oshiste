#!/usr/bin/env python3
"""오시스테 🌐 SNS 합계(팬파워) 랭킹 데이터 빌더 — data/idol_sns_totals.json

`data/idol_member_followers.json` 의 그룹 합계(X = 멤버 X 팔로워 합계 followersSum)에
실측으로 수집된 YouTube 구독자 수 · Instagram 팔로워 수 · TikTok 팔로워 수를 팀 단위로 더해
`ranking.html` 의 「🌐 SNS 합계」 탭이 읽는 `data/idol_sns_totals.json` 을 만든다.

규칙 (2026-12-30 세나님 확정 #116554 · 유키 제안 #116625 · 긴급 갱신 #116738 · TikTok 통합)
- **수집하지 못한 플랫폼은 0 으로 적지 않는다** — 값을 모르면 `null` 로 두고 화면이 `미수집 / 未収集`
  으로 표기한다. 합계(total)에는 실제 값이 있는 플랫폼만 더한다.
- TikTok 은 2026-12-30 전수 수집(831팀 스냅샷 → ok 785) + 배치2(신규 64팀 ok 63 · 오기 수정 13건 중 ok 12)
  를 합친 895항목에서 정제를 통과한 팀만 숫자로 쓴다. not_found·정제 제외·값이 비어 있는 팀은 모두 `tiktok: null`(미수집).
- 팀마다 합계에 실제로 들어간 플랫폼 목록(platforms: x · youtube · instagram · tiktok)을 남긴다.
  화면은 이 목록으로 `X`, `X+YT`, `X+IG`, `X+TT`, `X+YT+IG`, `X+YT+TT`, `X+IG+TT`, `X+YT+IG+TT` 배지를 그린다.
- 랭킹 대상 팀은 X 랭킹과 같은 `idol_member_followers.json` 의 teams(1,385팀)다 — X 가 항상 들어간다.
- 2027-01-01 솔로 SNS 복구: X 랭킹에 없는 **솔로**(`memberCount==1` 또는 `members` 1명)라도 가드
  (K-POP·excludeFromRanking·비아이돌 artist/character·보호 플래그 privacyNotice/hidePhotosAndMemberX/
  excludeFromPromotion·키즈 hold 3팀·개인 보호 Cocotte)를 모두 통과하고 `data/sns_sources/` 에 실측(ok)값이
  있으면 `x: null`(절대 0 금지)로 `idol_sns_totals.json` 에 포함한다. X 가 없는 팀은 X 대비 배수
  이상치 판정이 불가하므로 배수 가드만 적용하지 않는다(명백한 오매칭은 mismatch·공용 핸들/채널/URL 가드).
- 가드 100% 유지: K-POP(팀명 한글)·excludeFromRanking·비아이돌(artist/character)
  ·초등학생 보호로 랭킹에서 빠진 팀/멤버는 넣지 않는다.
- YouTube 정제
  · status ok + subscribers > 0 인 항목만 숫자로 쓴다(hidden·not_found·video_url 은 미수집).
  · excludeFromRanking=true → 제외(excluded["exclude_from_ranking"], 7건).
  · X 랭킹 팀이 아닌 항목 → 제외(excluded["not_in_ranking"] — K-POP·랭킹 밖 팀).
  · 오매칭/개인 계정(검증 목록 YT_MISMATCH) → 제외.
  · 소속사 공용/중복 채널(병합 스냅샷 전체에서 같은 channelId 를 2팀 이상이 공유, 예 @StandUpRecords·@ArcJewel)
    → 어느 팀 몫인지 알 수 없으므로 공유 팀 모두 제외(excluded["shared_agency_channel"]).
    판정은 병합 1,054항목 전체(랭킹 밖 팀 포함)에서 한다 — TikTok 공용 URL 과 같은 원칙.
  · --yt-batch2 로 받은 배치2 결과(신규 141팀 items · 오기 수정 1건 corrections)는 merge_youtube_docs() 가
    기존 913팀 스냅샷과 합친다(수정 팀 buGG 은 @buGG_ido(404) → @buGG_idol(5,950) 레코드로 교체).
- Instagram 정제
  · status ok + followers > 0 만 숫자로 쓴다(not_found·private·failed 는 미수집).
  · X 랭킹 팀이 아닌 항목 → 제외(excluded["not_in_ranking"]).
  · 비계정 핸들(explore 등)·기업/브랜드/개인 계정 오매칭(검증 목록 IG_MISMATCH) → 제외.
  · 공용/중복 핸들(같은 Instagram 핸들을 2팀 이상이 공유 — 예 @official_cindog シンデレラの犬 Project ·
    @upupgirlsofficial アップアップガールズ 공식 · @gmg_nagoya GMG Entertainment) → 어느 팀 몫인지 알 수 없으므로
    공유 팀 모두 제외(excluded["shared_instagram_handle"] — YT 공용 채널·TikTok 공용 URL 과 같은 원칙,
    병합 스냅샷 전체(랭킹 밖 팀 포함)에서 판정).
  · 이상치 가드: IG 팔로워가 X 합계의 20배 이상이면서 10만 이상이면 오매칭 의심
    (excluded["ratio_outlier"]) — 단 웹에서 본인 계정임을 확인한 IG_VERIFIED_OK 는 통과.
- TikTok 정제
  · status ok + followers > 0 만 숫자로 쓴다(not_found·실측 0 은 미수집).
  · 영상 URL(/video/) — 게시자 계정 값을 팀 값으로 쓰지 않는다(video_url_not_profile_url, 3건:
    HyperMelty·idy·Lily wonder).
  · 오매칭(TT_MISMATCH): 乃木坂46(@nogizaka46 → 무관 개인 계정 Steph, 24 — 배치2에서 공식 @nogizaka46_official 로
    복구되기 전까지의 가드) · Pixy(@pixyofficial → 한국 K-POP PIXY) · メリーミューズ(@joysound_pr → JOYSOUND 기업 계정) → 제외.
  · 공용/중복 URL(같은 TikTok URL 을 2팀 이상이 공유, 10그룹) → 어느 팀 몫인지 알 수 없으므로
    공유 팀 모두 제외(excluded["shared_tiktok_url"] — YT 공용 채널과 같은 원칙, 팀 단위 뻥튀기 방지).
  · X 랭킹 팀이 아닌 항목 → 제외(excluded["not_in_ranking"] / kpop_guard).
  · 이상치 가드: TikTok 팔로워가 X 합계의 50배 이상이면서 10만 이상이면 오매칭 의심
    (excluded["ratio_outlier"]) — 단 웹에서 공식 계정임을 확인한 TT_VERIFIED_OK(Red Radiance·愛探眼影)는 통과.
  · --tt-batch2 로 받은 배치2 결과는 merge_tiktok_docs() 가 기존 스냅샷과 합친다(수정 팀은 새 핸들 레코드로 교체).
- 정제 내역은 `data/sns_totals_report.json` 에 남긴다(어떤 팀이 왜 빠졌는지 전부 + 배치2 병합·수정 이력).

표준 라이브러리만 쓴다. 네트워크 요청 없음.

사용 예:
    python3 scripts/build_sns_totals.py \
        --yt /workspace/oshiste-youtube-followers/result_python_yt_2026-12-30.json \
        --yt-batch2 /workspace/oshiste-youtube-followers/result_python_yt_batch2_2026-12-30.json \
        --ig /workspace/work-sns-sum/result_miyu_ig_2026-12-30_v2.json \
        --tt /workspace/oshiste-tiktok-test/result_python_tiktok_2026-12-30.json \
        --tt-batch2 /workspace/oshiste-tiktok-test/result_python_tiktok_batch2_2026-12-30.json --write
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEMBERS_PATH = os.path.join(BASE, "data", "idol_member_followers.json")
PROFILES_PATH = os.path.join(BASE, "data", "idol_team_profiles.json")
OUT_PATH = os.path.join(BASE, "data", "idol_sns_totals.json")
REPORT_PATH = os.path.join(BASE, "data", "sns_totals_report.json")

JST = datetime.timezone(datetime.timedelta(hours=9))
HANGUL = re.compile(r"[\uac00-\ud7a3]")

PLATFORMS = ("x", "youtube", "instagram", "tiktok")
BADGE_LABEL = {"x": "X", "youtube": "YT", "instagram": "IG", "tiktok": "TT"}

# ---- 검증된 오매칭 (2026-12-30 웹 확인 · 정제 리포트에 사유를 그대로 남긴다) ----
# YouTube: 팀 프로필 링크가 다른 계정/다른 그룹/비공개 개인 계정을 가리킨 경우.
YT_MISMATCH = {
    "ウルトラめっちゃ凄く良いグループ": {
        "match": {"channelTitle": "ウルトラマン公式"},
        "reason": "mismatch_official_channel",
        "note": "channelTitle 'ウルトラマン公式 ULTRAMAN OFFICIAL'(327만) — 타 공식 채널 오매칭",
    },
    "Pixy": {
        "match": {"channelTitle": "PIXY"},
        "reason": "kpop_channel_mismatch",
        "note": "channelTitle 'PIXY'(35.5만) — 한국 K-POP PIXY 공식 채널(웹 확인). 팀 프로필 링크 오염",
    },
    "UNDO": {
        "match": {"channelTitle": "BOKU-UNDO"},
        "reason": "mismatch_other_group",
        "note": "channelTitle 'BOKU-UNDO【公式】' — 다른 그룹 채널. UNDO(アンドゥ) 공식은 @UNDOOFFICIAL",
    },
    "CUTIE STREET": {
        "match": {"status": "hidden"},
        "reason": "mismatch_private_account",
        "note": "@cutiestreet — channelTitle 'りー🍒' 개인 계정(비공개 상태 hidden). 숫자 없음",
    },
    "FLORERISA": {
        "match": {"channelTitle": "ペパーミント"},
        "reason": "mismatch_other_group",
        "note": "프로필 YouTube @florerisa → channelTitle 'ペパーミント'(492) — FLORERISA(フロレリーサ) 채널이 아님(2027-01-01 공개 HTML 확인)",
    },
}

# Instagram: 핸들이 다른 계정(브랜드·개인·타 그룹·비계정)을 가리킨 경우.
IG_MISMATCH = {
    "OROCHI": {
        "handle": "orochi",
        "reason": "mismatch_other_account",
        "note": "@orochi 867만 vs X 합계 4,389 (약 1,976배) — 나고야 아이돌 OROCHI(@cult_OROCHI) 계정이 아님",
    },
    "プラチナリボン": {
        "handle": "sanrio_ec_official",
        "reason": "corporate_shared_account",
        "note": "@sanrio_ec_official — 산리오 공식 EC 계정(기업 공용). 팀 프로필 링크 오염",
    },
    "Pixy": {
        "handle": "pixy_official_",
        "reason": "kpop_mismatch",
        "note": "@pixy_official_ (11.4만) — 한국 K-POP PIXY 공식 IG(웹 확인)",
    },
    "UNDO": {
        "handle": "undohairware",
        "reason": "brand_account_mismatch",
        "note": "@undohairware — 이탈리아 헤어액세서리 브랜드 UNDO HAIRWARE(웹 확인). 공식 IG 는 @undo_jpn",
    },
    "Milky Doll": {
        "handle": "milkiiprincess",
        "reason": "personal_account_mismatch",
        "note": "@milkiiprincess (약 5만) — 개인 블로거 milkii princess(웹 확인). X 371명 그룹과 무관",
    },
    "なんちゃらアイドル": {
        "handle": "explore",
        "reason": "non_account_handle",
        "note": "프로필 IG 링크가 instagram.com/explore/ — 계정이 아님(비계정 경로)",
    },
}

# 이상치 가드에서 예외로 통과시킨 계정(웹 확인: 본인·프로젝트 공식 계정)
# 공용/중복 Instagram 핸들 — 웹에서 확인한 계정 성격(2026-12-30 유키 QA #117937 B3 + 같은 원칙으로 스냅샷 전체 판정).
IG_SHARED_HANDLE_NOTES = {
    "@official_cindog": "シンデレラの犬 Project 공용 계정 — bio 에 두 팀(シンデレラ宣言！×シュレーディンガーの犬) 명시 (threads.com/@official_cindog · flinque.com/creators/instagram/official_cindog)",
    "@upupgirlsofficial": "アップアップガールズグループ オフィシャル SNS — 공식 FC SNS 페이지가 アップアップガールズ(仮)·(プロレス) 공용으로 안내 · YouTube 공용 채널도 같은 핸들로 제외됨",
    "@gmg_nagoya": "GMG Entertainment Inc. 공식 계정 — ぜろから☆すた→と·STARRY×NIGHT↗︎ 등 다수 소속 팀을 함께 안내 (gmgentertainment-nagoya.com · X @GMG_nagoya)",
    "@charlotte_ljus_": "Charlotte·シャルロット 동일 그룹 중복 등록 — TikTok·YouTube 공용 판정과 동일",
    "@kumorinochi_official": "クモリノチ。·曇りのち、 동일 그룹 중복 등록 — YouTube·TikTok 공용 판정과 동일",
    "@onefull_official": "お願い!!フルハウス·おねがい!!フルハウス研究生 공용 — YouTube·TikTok 공용 판정과 동일",
    "@lilysicgakuen": "リリシック学園·リリシック学園研修生 공용 — YouTube·TikTok 공용 판정과 동일",
    "@memeq_info": "MeMeQ·±♡（プラマイハート） 공용 — TikTok @hikari_yami_idol 공용 판정과 동일 (둘 다 랭킹 밖)",
}

IG_VERIFIED_OK = {
    "愛探眼影": {
        "handle": "yukina0000v",
        "note": "ユキナ의 솔로 프로젝트 愛探眼影 본인 계정(Threads/X 확인 · 'Instagramフォロワー40万人突破記念' 공지) — 오매칭 아님",
    },
}

RESERVED_IG_HANDLES = {"explore", "p", "reel", "reels", "tv", "stories", "accounts", "directory"}
OUTLIER_MIN_RATIO = 20.0
OUTLIER_MIN_FOLLOWERS = 100000

# ---- TikTok 검증된 오매칭 (2026-12-30 웹 확인) ----
# 프로필 링크의 TikTok 핸들이 다른 계정(개인·K-POP·기업)을 가리킨 경우. handle 일치 시에만 적용한다.
TT_MISMATCH = {
    "乃木坂46": {
        "handle": "nogizaka46",
        "reason": "mismatch_other_account",
        "note": "@nogizaka46 — TikTok 에서는 무관한 개인 계정(Steph, 24명). 공식 X 핸들이 TikTok 칸에 들어간 오기. "
                "공식 TikTok 은 @nogizaka46_official(약 120만, nogizaka46.com·handledex 확인)",
    },
    "Pixy": {
        "handle": "pixyofficial",
        "reason": "kpop_mismatch",
        "note": "@pixyofficial '픽시(PIXY)' (345,296) — 한국 K-POP PIXY 공식 TikTok(웹 확인). "
                "이 Pixy 는 X @kumamoto_pixy 의 일본 지하 아이돌 그룹",
    },
    "メリーミューズ": {
        "handle": "joysound_pr",
        "reason": "corporate_shared_account",
        "note": "@joysound_pr 'JOYSOUND公式' (9,210) — 카라오케 회사 JOYSOUND 공식 계정(웹 확인). 팀 프로필 링크 오염",
    },
}

# TikTok 이상치 가드에서 예외로 통과시킨 계정(웹 확인: 팀 공식 계정)
TT_VERIFIED_OK = {
    "Red Radiance": {
        "handle": "asianz_idol_redradiance",
        "note": "공식 TikTok 약 210만 — GCE 공식 프로필·IDOL Watch·tokranks 모두 동일 핸들(2026-12-30 웹 확인)",
    },
    "愛探眼影": {
        "handle": "aisagasu.es",
        "note": "ユキナ 솔로 프로젝트 愛探眼影 공식 TikTok — 같은 프로젝트 IG @yukina0000v 를 웹에서 본인 계정으로 확인",
    },
    "うさぎみく": {
        "handle": "usagimiku",
        "note": "공식 TikTok 메인 @usagimiku 184,641 — nickname うさぎみく · bioLink → 공식 YouTube 채널 UCfHobanIKvZtFks8CYtaMGw(@うさぎみく, lit.link 연결) · tokgauge 185.2K · X @usagimikuinfo 1,126 대비 164배지만 본인 계정 확인(2027-01-02 공개 HTML)",
    },
}

TT_OUTLIER_MIN_RATIO = 50.0
TT_OUTLIER_MIN_FOLLOWERS = 100000

# TikTok 공용/중복 URL 판정 — 스냅샷 전체(랭킹 밖 팀 포함)에서 같은 URL 을 2팀 이상이 쓰면 공용으로 본다.
# 신규 유입 팀이 수집 스냅샷에 없는 경우는 0 이 아니라 미수집(null)으로 둔다(tt_targets 로 대조).

# team 프로필의 category 가 아이돌이 아니면 랭킹에서 뺀다(비아이돌 가드).
NON_IDOL_CATEGORIES = {"artist", "character", "non_idol", "band", "dancer"}

# 2027-01-01 솔로 SNS 복구 가드 — 초등학생/키즈 보호 hold 3팀(sync_idol_stay.PROTECTED_KIDS_TEAM_NAMES 와 같은 값)과
# 개인 보호(Cocotte)는 X 가 없어도 SNS 합계에 넣지 않는다.
PROTECTED_KIDS_TEAM_NAMES = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")
PROTECTED_PERSONAL_PREFIXES = ("cocotte",)
NAGOYA_KEYS = ("愛知", "名古屋", "아이치", "나고야")
FUKUOKA_KEYS = ("福岡", "博多", "후쿠오카", "하카타")


def norm_name(value):
    """teamKey — sync_member_followers.norm_name 과 같은 규칙(NFKC 소문자, 문자·숫자만)."""
    s = unicodedata.normalize("NFKC", str(value or "")).lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


_KIDS_NAME_KEYS = frozenset(norm_name(n) for n in PROTECTED_KIDS_TEAM_NAMES) \
    | frozenset(norm_name(n.partition("(")[0]) for n in PROTECTED_KIDS_TEAM_NAMES)


def is_solo_profile(profile):
    """팀 프로필이 솔로(memberCount==1 또는 members 1명)인지."""
    if not isinstance(profile, dict):
        return False
    if profile.get("memberCount") == 1:
        return True
    members = profile.get("members")
    return isinstance(members, list) and len(members) == 1


def is_protected_profile(name, profile):
    """초등학생/키즈 보호·개인 보호 팀이면 True — X 미등록 솔로 복구에도 절대 넣지 않는다."""
    if not isinstance(profile, dict):
        profile = {}
    if profile.get("privacyNotice"):
        return True
    if profile.get("hidePhotosAndMemberX") is True:
        return True
    if profile.get("excludeFromPromotion") is True:
        return True
    k = norm_name(name)
    if k in _KIDS_NAME_KEYS:
        return True
    return any(k.startswith(p) for p in PROTECTED_PERSONAL_PREFIXES)


def region_of_base(raw):
    """팀 프로필 base 표기 → 지역(sync_member_followers.region_of 와 같은 규칙)."""
    s = str(raw or "").strip()
    if not s:
        return "unknown"
    s = unicodedata.normalize("NFKC", s)
    if "大阪" in s or "오사카" in s:
        return "osaka"
    if "東京" in s or "도쿄" in s:
        return "tokyo"
    if any(k in s for k in NAGOYA_KEYS):
        return "nagoya"
    if any(k in s for k in FUKUOKA_KEYS):
        return "fukuoka"
    return "other"


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_if_changed(path, text):
    old = None
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            old = fh.read()
    if old == text:
        return False
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


def num(value):
    """양의 유한 숫자만 int 로. 아니면 None (0·음수·문자열·null 은 숫자로 만들지 않는다)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if not (v > 0) or v != v or v in (float("inf"), float("-inf")):
        return None
    return int(v)


def is_blocked_team(name, profile):
    """K-POP(한글 팀명)·excludeFromRanking·비아이돌(artist/character) 이면 True."""
    if HANGUL.search(str(name or "")):
        return True
    if isinstance(profile, dict):
        if profile.get("excludeFromRanking") is True:
            return True
        if str(profile.get("category") or "").strip().lower() in NON_IDOL_CATEGORIES:
            return True
        if str(profile.get("target_type") or "").strip().lower() in ("artist", "character", "non_idol"):
            return True
    return False


def _profile_index(profiles_doc):
    out = {}
    teams = (profiles_doc or {}).get("teams") if isinstance(profiles_doc, dict) else None
    for t in teams or []:
        if isinstance(t, dict) and t.get("name"):
            out[str(t["name"]).strip()] = t
    return out


def _iter_items(doc):
    if isinstance(doc, dict):
        for key in ("items", "results"):
            items = doc.get(key)
            if isinstance(items, list):
                return items
    if isinstance(doc, list):
        return doc
    return []


def _yt_meta(doc):
    if not isinstance(doc, dict):
        return {}
    return {
        "file": doc.get("file"),
        "platform": doc.get("platform"),
        "collectedAt": doc.get("collectedAt") or doc.get("completed_at") or doc.get("generated_at"),
        "source": doc.get("source") or doc.get("source_csv"),
        "stats": doc.get("stats"),
    }


def clean_youtube(yt_doc, members_doc, profiles_doc):
    """YouTube 결과 → (팀명 -> 구독자 수, 정제 리포트 dict)."""
    teams = members_doc.get("teams") or []
    rank_names = {str(t.get("name") or "").strip() for t in teams}
    x_by_name = {str(t.get("name") or "").strip(): num(t.get("followersSum")) or 0 for t in teams}
    profiles = _profile_index(profiles_doc)
    items = _iter_items(yt_doc)

    excluded = []            # [{team, reason, detail}]
    reasons = defaultdict(int)
    candidates = []          # ok + in ranking + not guarded + not mismatch

    def ex(team, reason, detail=""):
        excluded.append({"team": team, "reason": reason, "detail": detail})
        reasons[reason] += 1

    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("team") or "").strip()
        status = str(it.get("status") or "").strip().lower()
        subs = num(it.get("subscribers"))
        if it.get("excludeFromRanking") is True:
            ex(name, "exclude_from_ranking", "excludeFromRanking=true")
            continue
        rule = YT_MISMATCH.get(name)
        if rule:
            cond = rule.get("match", {})
            hit = True
            if "status" in cond and status != str(cond["status"]).strip().lower():
                hit = False
            if "channelTitle" in cond and cond["channelTitle"] not in str(it.get("channelTitle") or ""):
                hit = False
            if hit:
                ex(name, rule["reason"], rule.get("note", "") + " | channelTitle=%s subscribers=%s" % (
                    str(it.get("channelTitle") or ""), it.get("subscribers")))
                continue
        if status != "ok" or subs is None:
            ex(name, "status_" + (status or "null"), "status=%s subscribers=%r" % (status, it.get("subscribers")))
            continue
        if name not in rank_names:
            prof = profiles.get(name)
            if is_blocked_team(name, prof):
                ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀")
                continue
            # 2027-01-01 솔로 SNS 복구 — X 랭킹 밖이어도 가드 통과한 솔로면 x: null 로 포함
            if not (is_solo_profile(prof) and not is_protected_profile(name, prof)):
                ex(name, "not_in_ranking", "X 랭킹(1,385팀) 밖 — 멤버 X 데이터 없음")
                continue
        elif is_blocked_team(name, profiles.get(name)):
            ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀")
            continue
        candidates.append({
            "team": name, "subscribers": subs,
            "channelId": str(it.get("channelId") or it.get("url") or "").strip(),
            "channelTitle": str(it.get("channelTitle") or ""),
            "url": str(it.get("url") or ""),
        })

    # 소속사 공용/중복 채널 — 병합 스냅샷 전체(랭킹 밖 팀 포함)에서 같은 channelId 를 2팀 이상이 공유하면
    # 어느 팀 몫인지 알 수 없으므로(팀 단위 뻥튀기 방지) 랭킹 안 후보를 모두 제외한다.
    # 예: @atelierpalette_official(Atelier Palette + Sugar Lily·Aether Note·Daisy Noir 4팀),
    #     @onefull_official(お願い!!フルハウス + 研究生), リリシック学園(+研修生), クモリノチ。(+曇りのち、 중복),
    #     upupgirlsofficial(3팀), user/spiritwalkerjapan(REBEL REBEL + EVERYTHING IS WONDER), @nagaokatasuku(2팀).
    all_by_channel = defaultdict(list)
    for it in items:
        if not isinstance(it, dict):
            continue
        cid = str(it.get("channelId") or it.get("url") or "").strip()
        nm = str(it.get("team") or "").strip()
        if cid and nm and nm not in all_by_channel[cid]:
            all_by_channel[cid].append(nm)
    shared_channel_teams = {cid: names for cid, names in all_by_channel.items() if len(names) > 1}
    for c in candidates:
        cid = c["channelId"]
        if cid in shared_channel_teams:
            names = shared_channel_teams[cid]
            ex(c["team"], "shared_agency_channel",
               "channel %s '%s' 를 %d팀이 공유: %s" % (
                   cid, c["channelTitle"], len(names), ", ".join(sorted(names))))

    values = {}
    for c in candidates:
        if c["channelId"] in shared_channel_teams:
            continue
        values[c["team"]] = c["subscribers"]
    solo_recovered = sorted(k for k in values if k not in rank_names)

    # 리포트에는 랭킹 안 후보를 하나라도 빼게 한 공용 채널 그룹만 남긴다.
    shared_report = []
    for cid, names in all_by_channel.items():
        if len(names) < 2:
            continue
        cands = [c for c in candidates if c["channelId"] == cid]
        if not cands:
            continue
        shared_report.append({
            "channelId": cid, "channelTitle": cands[0]["channelTitle"],
            "teams": sorted(names),
            "in_ranking_teams": sorted(c["team"] for c in cands),
            "subscribers": cands[0]["subscribers"],
        })
    shared_report.sort(key=lambda g: (-(g["subscribers"] or 0), g["channelTitle"] or ""))

    report = {
        "meta": _yt_meta(yt_doc),
        "total_items": len(items),
        "valid_teams": len(values),
        "excluded_counts": dict(reasons),
        "excluded": excluded,
        "shared_channels": shared_report,
        "shared_channel_rule": ("병합 스냅샷 전체(랭킹 밖·미수집 포함)에서 같은 channelId 를 2팀 이상이 공유하면 "
                                "랭킹 안 팀도 전부 제외(팀 단위 뻥튀기 방지)"),
        "verified_ok_examples": [k for k in values if k in YT_MISMATCH],
        "solo_recovered": solo_recovered,
    }
    return values, report


def count_yt_status(items):
    """YouTube 결과 항목 목록 → 상태별 건수(stats)."""
    st = {"total": len(items), "ok": 0, "hidden": 0, "video_url": 0, "not_found": 0, "failed": 0}
    for it in items:
        if not isinstance(it, dict):
            continue
        s = str(it.get("status") or "").strip().lower()
        if s in st:
            st[s] += 1
    return st


def merge_youtube_docs(yt_doc, yt_batch2_doc):
    """기존 913팀 결과 + 배치2(신규 141팀 · 오기 수정 1건)을 하나의 결과 목록으로 합친다.

    - 배치2 items 는 기존 스냅샷에 없던 신규 팀(겹침 0)이다 그대로 추가한다.
    - corrections.results 의 팀은 기존 레코드를 새 URL 결과로 교체한다
      (buGG: @buGG_ido(404) → @buGG_idol 5,950명. 프로필 URL 오타 교정).
    - 읽어온 값(status·subscribers·channelId)은 그대로 쓰고, 교체 이력만 report 에 남긴다.
    """
    base = [it for it in _iter_items(yt_doc) if isinstance(it, dict)]
    b2 = yt_batch2_doc or {}
    corr = list(((b2.get("corrections") or {}).get("results") or []))
    corrected_teams = {str(r.get("team") or "").strip() for r in corr if isinstance(r, dict)}
    new_teams = [it for it in _iter_items(b2) if isinstance(it, dict)]
    merged = [it for it in base if str(it.get("team") or "").strip() not in corrected_teams]
    merged.extend(it for it in new_teams if str(it.get("team") or "").strip() not in corrected_teams)
    applied = []
    for r in corr:
        if not isinstance(r, dict):
            continue
        team = str(r.get("team") or "").strip()
        rec = {
            "type": "team",
            "team": team,
            "category": r.get("category"),
            "excludeFromRanking": bool(r.get("excludeFromRanking", False)),
            "url": r.get("new_url"),
            "channelId": r.get("new_channelId"),
            "channelTitle": r.get("new_channelTitle"),
            "subscribers": r.get("new_subscribers"),
            "subscribersText": r.get("new_subscribersText"),
            "status": r.get("new_status") or "not_found",
            "corrected_from": r.get("old_url"),
            "correction_evidence": r.get("evidence_url"),
            "targetType": "idol",
        }
        merged.append(rec)
        applied.append({
            "team": team,
            "old_url": r.get("old_url"),
            "new_url": rec["url"],
            "old_subscribers": r.get("old_subscribers"),
            "new_subscribers": rec["subscribers"],
            "status": rec["status"],
            "evidence_url": r.get("evidence_url"),
        })
    info = {
        "rows": len(merged),
        "base_rows": len(base),
        "new_team_rows": len(new_teams),
        "corrections_applied": len(applied),
    }
    return merged, applied, info


def _ig_handle(url):
    m = re.search(r"instagram\.com/([^/?#]+)", str(url or ""), re.I)
    if not m:
        m = re.match(r"@?([A-Za-z0-9._]+)/?$", str(url or "").strip())
    return (m.group(1) if m else "").strip().lower()


def merge_aimi_youtube(merged_items, yt_aimi_doc):
    """기존 병합 스냅샷(913 + 배치2 141)에 아이미 검증 배치(aimi_batch3)를 더한다.

    - 배치의 items 는 이미 교차 검증(HTTP 200 실존 · channelId 실측 · 공용/중복 채널·오매칭 제외)을
      통과한 항목만 담겨 있다(아이미 원본 result_aimi_yt_2026-12-30.json → build_aimi_batch.py).
    - 같은 팀 이름이 이미 스냅샷에 있으면 배치 항목을 쓰지 않는다(덮어쓰기 금지).
    - rejected/review_isolated 목록은 정제 리포트에 그대로 남긴다.
    """
    existing = {str(it.get("team") or "").strip() for it in merged_items}
    added, skipped = [], []
    for it in _iter_items(yt_aimi_doc):
        if not isinstance(it, dict):
            continue
        team = str(it.get("team") or "").strip()
        if not team or team in existing:
            skipped.append(team)
            continue
        rec = {
            "type": "team",
            "team": team,
            "category": it.get("category"),
            "excludeFromRanking": bool(it.get("excludeFromRanking", False)),
            "url": it.get("url"),
            "channelId": it.get("channelId"),
            "channelTitle": it.get("channelTitle"),
            "subscribers": it.get("subscribers"),
            "subscribersText": it.get("subscribersText"),
            "status": it.get("status") or "not_found",
            "source": it.get("source") or "aimi",
            "note": it.get("note") or "",
        }
        added.append(rec)
        existing.add(team)
    info = {"rows": len(added), "skipped_existing": len(skipped)}
    return added, skipped, info


def clean_instagram(ig_doc, members_doc, profiles_doc):
    """Instagram 결과 → (팀명 -> 팔로워 수, 정제 리포트 dict)."""
    teams = members_doc.get("teams") or []
    rank_names = {str(t.get("name") or "").strip() for t in teams}
    x_by_name = {str(t.get("name") or "").strip(): num(t.get("followersSum")) or 0 for t in teams}
    profiles = _profile_index(profiles_doc)
    items = _iter_items(ig_doc)

    excluded = []
    reasons = defaultdict(int)
    candidates = []

    def ex(team, reason, detail=""):
        excluded.append({"team": team, "reason": reason, "detail": detail})
        reasons[reason] += 1

    # 공용/중복 핸들 — 스냅샷 전체(랭킹 밖 팀 포함)에서 같은 Instagram 핸들을 2팀 이상이 쓰면 공용 계정.
    # YT 공용 채널·TikTok 공용 URL 과 같은 원칙: 어느 팀 몫인지 알 수 없으므로 공유 팀 모두 제외.
    by_handle = defaultdict(list)
    for it in items:
        if not isinstance(it, dict):
            continue
        h = str(it.get("handle") or "").strip().lower().lstrip("@") or _ig_handle(it.get("url"))
        if h:
            by_handle[h].append(str(it.get("team") or "").strip())
    shared_handles = {h: sorted(set(names)) for h, names in by_handle.items() if len(set(names)) > 1}

    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("team") or "").strip()
        status = str(it.get("status") or "").strip().lower()
        followers = num(it.get("followers"))
        handle = str(it.get("handle") or "").strip().lower().lstrip("@") or _ig_handle(it.get("url"))
        if it.get("excludeFromRanking") is True:
            ex(name, "exclude_from_ranking", "excludeFromRanking=true")
            continue
        if status != "ok" or followers is None:
            ex(name, "status_" + (status or "null"), "status=%s followers=%r handle=%s" % (status, it.get("followers"), handle))
            continue
        if handle in RESERVED_IG_HANDLES:
            ex(name, "non_account_handle", "@%s 는 계정 경로가 아님" % handle)
            continue
        if name not in rank_names:
            prof = profiles.get(name)
            if is_blocked_team(name, prof):
                ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀 (handle @%s)" % handle)
                continue
            # 2027-01-01 솔로 SNS 복구 — X 랭킹 밖이어도 가드 통과한 솔로면 x: null 로 포함
            if not (is_solo_profile(prof) and not is_protected_profile(name, prof)):
                ex(name, "not_in_ranking", "X 랭킹(1,385팀) 밖 — 멤버 X 데이터 없음 (handle @%s)" % handle)
                continue
        elif is_blocked_team(name, profiles.get(name)):
            ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀 (handle @%s)" % handle)
            continue
        rule = IG_MISMATCH.get(name)
        if rule and rule.get("handle") == handle:
            ex(name, rule["reason"], rule.get("note", "") + " | @%s followers=%s" % (handle, followers))
            continue
        in_x_ranking = name in rank_names
        ok_rule = IG_VERIFIED_OK.get(name)
        if ok_rule and ok_rule.get("handle") == handle:
            candidates.append({"team": name, "handle": handle, "followers": followers,
                               "ratio": followers / float(max(x_by_name.get(name, 0), 1)) if in_x_ranking else None,
                               "verified": True})
            continue
        if not in_x_ranking:
            # X 미수집 팀 — X 대비 배수(outlier) 판정 불가. mismatch·공용 핸들·비계정 가드는 그대로 통과한 항목만.
            candidates.append({"team": name, "handle": handle, "followers": followers, "ratio": None, "verified": False})
            continue
        ratio = followers / float(max(x_by_name.get(name, 0), 1))
        if ratio >= OUTLIER_MIN_RATIO and followers >= OUTLIER_MIN_FOLLOWERS:
            ex(name, "ratio_outlier",
               "IG %s vs X %s (%.1f배) — 이상치 가드(>=%d배 · >=%s) | @%s" % (
                   followers, x_by_name.get(name, 0), ratio, OUTLIER_MIN_RATIO, OUTLIER_MIN_FOLLOWERS, handle))
            continue
        candidates.append({"team": name, "handle": handle, "followers": followers, "ratio": ratio, "verified": False})

    # 공용/중복 핸들 — 어느 팀 몫인지 알 수 없으므로 공유 팀 모두 제외(YT 공용 채널·TikTok 공용 URL 과 같은 원칙).
    shared_groups = []
    for h, names in sorted(shared_handles.items()):
        shared_groups.append({
            "handle": "@" + h,
            "teams": names,
            "in_ranking_teams": sorted(n for n in names if n in rank_names),
        })
    final_candidates = []
    for c in candidates:
        if c["handle"] in shared_handles:
            group = shared_handles[c["handle"]]
            ex(c["team"], "shared_instagram_handle",
               "@%s 를 %d팀이 공유(%s) — 어느 팀 몫인지 알 수 없어 전부 제외 | followers=%s" % (
                   c["handle"], len(group), ", ".join(group), c["followers"]))
            continue
        final_candidates.append(c)

    values = {c["team"]: c["followers"] for c in final_candidates}
    solo_recovered = sorted(k for k in values if k not in rank_names)
    report = {
        "meta": _yt_meta(ig_doc),
        "total_items": len(items),
        "valid_teams": len(values),
        "excluded_counts": dict(reasons),
        "excluded": excluded,
        "shared_handle_groups": shared_groups,
        "verified_ok": [{"team": c["team"], "handle": c["handle"], "followers": c["followers"],
                         "ratio": (round(c["ratio"], 1) if c["ratio"] is not None else None)}
                        for c in final_candidates if c["verified"]],
        "solo_recovered": solo_recovered,
    }
    return values, report


def _tt_handle(url):
    m = re.search(r"tiktok\.com/@([^/?#]+)", str(url or ""), re.I)
    if not m:
        m = re.match(r"@([^/?#]+)", str(url or "").strip())
    return (m.group(1) if m else "").strip().lower()


def _norm_tt_url(url):
    return str(url or "").strip().lower().split("?")[0].split("#")[0].rstrip("/")


def _tt_nickname(note):
    m = re.search(r"nickname=(.*)$", str(note or ""))
    return (m.group(1).strip() if m else "")


def clean_tiktok(tt_doc, members_doc, profiles_doc):
    """TikTok 결과 → (팀명 -> 팔로워 수, 정제 리포트 dict)."""
    teams = members_doc.get("teams") or []
    rank_names = {str(t.get("name") or "").strip() for t in teams}
    x_by_name = {str(t.get("name") or "").strip(): num(t.get("followersSum")) or 0 for t in teams}
    profiles = _profile_index(profiles_doc)
    items = _iter_items(tt_doc)

    excluded = []
    reasons = defaultdict(int)
    candidates = []

    def ex(team, reason, detail=""):
        excluded.append({"team": team, "reason": reason, "detail": detail})
        reasons[reason] += 1

    # 공용/중복 URL — 스냅샷 전체(랭킹 밖 팀 포함)에서 같은 TikTok URL 을 2팀 이상이 쓰면 공용 핸들.
    by_url = defaultdict(list)
    for it in items:
        if not isinstance(it, dict):
            continue
        u = _norm_tt_url(it.get("tiktok_url"))
        if u:
            by_url[u].append(str(it.get("team") or "").strip())
    shared_urls = {u: names for u, names in by_url.items() if len(names) > 1}

    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("team") or "").strip()
        status = str(it.get("status") or "").strip().lower()
        followers = num(it.get("followers"))
        url = str(it.get("tiktok_url") or "").strip()
        handle = _tt_handle(url)
        if it.get("excludeFromRanking") is True:
            ex(name, "exclude_from_ranking", "excludeFromRanking=true")
            continue
        if "/video/" in url.lower():
            ex(name, "video_url_not_profile_url",
               "프로필이 아니라 영상 URL — 게시자 계정 값을 팀 값으로 쓰지 않는다 | %s" % url)
            continue
        rule = TT_MISMATCH.get(name)
        if rule and rule.get("handle") == handle:
            ex(name, rule["reason"], rule.get("note", "") + " | @%s followers=%s" % (handle, it.get("followers")))
            continue
        if status != "ok":
            ex(name, "status_" + (status or "null"), "status=%s followers=%r" % (status, it.get("followers")))
            continue
        if followers is None:
            ex(name, "zero_followers",
               "status=ok followers=%r — 0 은 숫자로 쓰지 않고 미수집 처리(0 표기 금지)" % (it.get("followers"),))
            continue
        if name not in rank_names:
            prof = profiles.get(name)
            if is_blocked_team(name, prof):
                ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀")
                continue
            # 2027-01-01 솔로 SNS 복구 — X 랭킹 밖이어도 가드 통과한 솔로면 x: null 로 포함
            if not (is_solo_profile(prof) and not is_protected_profile(name, prof)):
                ex(name, "not_in_ranking", "X 랭킹(1,385팀) 밖 — 멤버 X 데이터 없음")
                continue
        elif is_blocked_team(name, profiles.get(name)):
            ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀")
            continue
        in_x_ranking = name in rank_names
        candidates.append({
            "team": name, "handle": handle, "followers": followers, "url": url,
            "nickname": _tt_nickname(it.get("note")),
            "ratio": followers / float(max(x_by_name.get(name, 0), 1)) if in_x_ranking else None,
        })

    # 공용/중복 URL — 어느 팀 몫인지 알 수 없으므로 공유 팀 모두 제외(YT 공용 채널과 같은 원칙).
    shared_groups = []
    for u, names in sorted(shared_urls.items()):
        shared_groups.append({
            "tiktok_url": u,
            "handle": "@" + _tt_handle(u) if _tt_handle(u) else "",
            "teams": sorted(names),
            "in_ranking_teams": sorted(n for n in names if n in rank_names),
        })
    final_candidates = []
    for c in candidates:
        u = _norm_tt_url(c["url"])
        if u in shared_urls:
            group = shared_urls[u]
            ex(c["team"], "shared_tiktok_url",
               "@%s 를 %d팀이 공유(%s) — 팀 단위 뻥튀기 방지로 전부 제외 | followers=%s" % (
                   c["handle"], len(group), ", ".join(sorted(group)), c["followers"]))
            continue
        final_candidates.append(c)

    values = {}
    verified_ok = []
    for c in final_candidates:
        ok_rule = TT_VERIFIED_OK.get(c["team"])
        if ok_rule and ok_rule.get("handle") == c["handle"]:
            values[c["team"]] = c["followers"]
            verified_ok.append({"team": c["team"], "handle": c["handle"], "followers": c["followers"],
                                "ratio": (round(c["ratio"], 1) if c["ratio"] is not None else None)})
            continue
        # X 미수집 팀(ratio None)은 X 대비 배수 판정 불가 — mismatch·공용 URL·영상 URL 가드만 통과한 항목.
        if c["ratio"] is not None and c["ratio"] >= TT_OUTLIER_MIN_RATIO and c["followers"] >= TT_OUTLIER_MIN_FOLLOWERS:
            ex(c["team"], "ratio_outlier",
               "TikTok %s vs X %s (%.1f배) — 이상치 가드(>=%d배 · >=%s) | @%s" % (
                   c["followers"], x_by_name.get(c["team"], 0), c["ratio"],
                   TT_OUTLIER_MIN_RATIO, TT_OUTLIER_MIN_FOLLOWERS, c["handle"]))
            continue
        values[c["team"]] = c["followers"]
    solo_recovered = sorted(k for k in values if k not in rank_names)

    tt_meta = _yt_meta(tt_doc)
    tt_meta["platform"] = "tiktok"
    report = {
        "meta": tt_meta,
        "total_items": len(items),
        "valid_teams": len(values),
        "excluded_counts": dict(reasons),
        "excluded": excluded,
        "shared_url_groups": shared_groups,
        "verified_ok": verified_ok,
        "outlier_guard": {"min_ratio": TT_OUTLIER_MIN_RATIO, "min_followers": TT_OUTLIER_MIN_FOLLOWERS},
        "mismatch": {k: {"handle": v["handle"], "reason": v["reason"], "note": v["note"]}
                     for k, v in TT_MISMATCH.items()},
        "solo_recovered": solo_recovered,
    }
    return values, report


def merge_tiktok_docs(tt_doc, tt_batch2_doc):
    """기존 831팀 결과 + 배치2(신규 64팀 · 오기 수정 13건)을 하나의 결과 목록으로 합친다.

    - corrections.results 의 팀은 기존 스냅샷 레코드를 새 핸들 결과로 교체한다.
    - 배치2 최상위 results 는 새로 유입된 64팀(신규)이다.
    - 읽어온 값(status·followers·note)은 그대로 쓰고, 교체 이력만 report 에 남긴다.
    """
    base = [it for it in _iter_items(tt_doc) if isinstance(it, dict)]
    b2 = tt_batch2_doc or {}
    corr = list(((b2.get("corrections") or {}).get("results") or []))
    corrected_teams = {str(r.get("team") or "").strip() for r in corr if isinstance(r, dict)}
    new_teams = [it for it in _iter_items(b2) if isinstance(it, dict)]
    merged = [it for it in base if str(it.get("team") or "").strip() not in corrected_teams]
    applied = []
    for r in corr:
        if not isinstance(r, dict):
            continue
        team = str(r.get("team") or "").strip()
        rec = {
            "team": team,
            "tiktok_url": r.get("new_tiktok_url") or r.get("tiktok_url"),
            "followers": r.get("new_followers"),
            "status": r.get("new_status") or "not_found",
            "http_code": r.get("http_code", 200),
            "note": r.get("new_note") or "",
            "followers_display": r.get("new_followers_display"),
            "fetched_at": r.get("fetched_at"),
            "category": r.get("category"),
            "corrected_from": r.get("old_tiktok_url"),
            "correction_evidence": r.get("evidence_url"),
        }
        merged.append(rec)
        applied.append({
            "team": team,
            "old_url": r.get("old_tiktok_url"),
            "new_url": rec["tiktok_url"],
            "old_followers": r.get("old_followers"),
            "new_followers": rec["followers"],
            "status": rec["status"],
            "evidence_url": r.get("evidence_url"),
        })
    merged.extend(new_teams)
    info = {
        "rows": len(merged),
        "base_rows": len(base),
        "new_team_rows": len(new_teams),
        "corrections_applied": len(applied),
    }
    return merged, applied, info


def merge_tiktok_extra(merged_items, tt_extra_doc):
    """TikTok 추가 배치(2027-01-01 솔로 SNS 복구 실측) — 이미 스냅샷에 있는 팀은 건너뛰고 신규 팀만 더한다."""
    existing = {str(it.get("team") or "").strip() for it in merged_items}
    added, skipped = [], []
    for it in _iter_items(tt_extra_doc):
        if not isinstance(it, dict):
            continue
        team = str(it.get("team") or "").strip()
        if not team or team in existing:
            skipped.append(team)
            continue
        rec = {
            "team": team,
            "tiktok_url": it.get("tiktok_url") or it.get("url"),
            "followers": it.get("followers"),
            "status": it.get("status") or "not_found",
            "http_code": it.get("http_code", 200),
            "note": it.get("note") or "",
            "followers_display": it.get("followers_display"),
            "fetched_at": it.get("fetched_at"),
            "category": it.get("category"),
            "source": it.get("source") or "solo",
        }
        added.append(rec)
        existing.add(team)
    info = {"rows": len(added), "skipped_existing": len(skipped)}
    return added, skipped, info


def pending_tiktok_targets(tt_doc, tt_targets, members_doc):
    """수집 스냅샷에 없던 타깃 팀(신규 유입) — 0 이 아니라 미수집으로 둔다."""
    items = _iter_items(tt_doc)
    collected = {str(it.get("team") or "").strip() for it in items if isinstance(it, dict)}
    teams = members_doc.get("teams") or []
    rank_names = {str(t.get("name") or "").strip() for t in teams}
    target_names = []
    for r in tt_targets or []:
        if isinstance(r, dict):
            n = str(r.get("team") or "").strip()
            if n:
                target_names.append(n)
    pending = [n for n in target_names if n not in collected]
    return {
        "target_rows": len(target_names),
        "collected_rows": len(collected),
        "not_yet_collected": len(pending),
        "in_ranking": sorted(n for n in pending if n in rank_names),
        "teams": sorted(pending),
        "note": ("타깃 목록(data/targets/tiktok_targets.csv)에 있으나 이번 수집 결과에 없는 팀 — "
                 "절대 0 으로 적지 않고 미수집(null)으로 둔다. 랭킹 팀은 SNS 합계에 tiktok: null / 「미수집」으로 보인다."),
    }


def build(yt_doc, ig_doc, tt_doc, members_doc, profiles_doc, now=None, source_files=None, tt_targets=None,
          tt_batch2_doc=None, yt_batch2_doc=None, yt_aimi_doc=None, yt_aimi_docs=None,
          yt_newsns_docs=None, yt_solo_docs=None, tt_solo_docs=None):
    """SNS 합계 문서와 정제 리포트를 만든다."""
    source_files = source_files or {}
    yt_merged = yt_doc
    yt_applied = []
    yt_merge_info = None
    yt_items = [it for it in _iter_items(yt_doc) if isinstance(it, dict)]
    if yt_batch2_doc is not None:
        merged_yt_items, yt_applied, yt_merge_info = merge_youtube_docs(yt_doc, yt_batch2_doc)
        yt_items = merged_yt_items
    yt_aimi_docs = list(yt_aimi_docs or [])
    if not yt_aimi_docs and yt_aimi_doc is not None:
        yt_aimi_docs = [yt_aimi_doc]
    yt_aimi_info = None
    yt_aimi_batches = []
    yt_aimi_agg = None
    if yt_aimi_docs:
        added_total, skipped_total = 0, 0
        counts_total, rejected_all, isolated_all = {}, [], []
        aimi_files = source_files.get("youtube_aimi_files") or []
        for bi, bdoc in enumerate(yt_aimi_docs):
            yt_aimi_added, _yt_aimi_skipped, _binfo = merge_aimi_youtube(yt_items, bdoc)
            yt_items = yt_items + yt_aimi_added
            added_total += _binfo["rows"]
            skipped_total += _binfo["skipped_existing"]
            for k, v in ((bdoc or {}).get("counts") or {}).items():
                counts_total[k] = counts_total.get(k, 0) + v
            rejected_all += list((bdoc or {}).get("rejected") or [])
            isolated_all += list((bdoc or {}).get("review_isolated") or [])
            yt_aimi_batches.append({
                "batch": (bdoc or {}).get("batch"),
                "file": (aimi_files[bi] if bi < len(aimi_files) else None) or source_files.get("youtube_aimi"),
                "collectedAt": (bdoc or {}).get("collectedAt"),
                "verifiedAt": (bdoc or {}).get("verifiedAt"),
                "source": (bdoc or {}).get("source"),
                "rows": _binfo["rows"],
                "skipped_existing": _binfo["skipped_existing"],
                "counts": (bdoc or {}).get("counts") or {},
                "rejected_count": len((bdoc or {}).get("rejected") or []),
                "review_isolated_count": len((bdoc or {}).get("review_isolated") or []),
            })
        yt_aimi_info = {"rows": added_total, "skipped_existing": skipped_total}
        yt_aimi_agg = {"counts": dict(sorted(counts_total.items())), "rejected": rejected_all,
                       "review_isolated": isolated_all}
        yt_aimi_last = yt_aimi_docs[-1] or {}
    # 2027-01-01 new_sns_scan.json confirmed 검수·병합으로 새로 확인된 YouTube 채널 실측(별도 배치 · aimi 리포트와 분리)
    yt_newsns_docs = list(yt_newsns_docs or [])
    yt_newsns_info = None
    yt_newsns_batches = []
    if yt_newsns_docs:
        ns_added_total, ns_skipped_total = 0, 0
        ns_files = source_files.get("youtube_newsns_files") or []
        for ni, bdoc in enumerate(yt_newsns_docs):
            ns_added, _ns_skipped, _nsinfo = merge_aimi_youtube(yt_items, bdoc)
            yt_items = yt_items + ns_added
            ns_added_total += _nsinfo["rows"]
            ns_skipped_total += _nsinfo["skipped_existing"]
            yt_newsns_batches.append({
                "batch": (bdoc or {}).get("batch"),
                "file": (ns_files[ni] if ni < len(ns_files) else None) or source_files.get("youtube_newsns"),
                "collectedAt": (bdoc or {}).get("collectedAt"),
                "verifiedAt": (bdoc or {}).get("verifiedAt"),
                "source": (bdoc or {}).get("source"),
                "rows": _nsinfo["rows"],
                "skipped_existing": _nsinfo["skipped_existing"],
                "counts": (bdoc or {}).get("counts") or {},
            })
        yt_newsns_info = {"rows": ns_added_total, "skipped_existing": ns_skipped_total}
        yt_newsns_last = yt_newsns_docs[-1] or {}
    # 2027-01-01 솔로 SNS 복구 — X 미등록 솔로의 공식 프로필 YouTube 링크 공개 HTML 실측 배치(신규 팀만)
    yt_solo_docs = list(yt_solo_docs or [])
    yt_solo_info = None
    yt_solo_batches = []
    if yt_solo_docs:
        ys_added_total, ys_skipped_total = 0, 0
        ys_files = source_files.get("youtube_solo_files") or []
        for yi, bdoc in enumerate(yt_solo_docs):
            ys_added, _ys_skipped, _ysinfo = merge_aimi_youtube(yt_items, bdoc)
            yt_items = yt_items + ys_added
            ys_added_total += _ysinfo["rows"]
            ys_skipped_total += _ysinfo["skipped_existing"]
            yt_solo_batches.append({
                "batch": (bdoc or {}).get("batch"),
                "file": (ys_files[yi] if yi < len(ys_files) else None) or source_files.get("youtube_solo"),
                "collectedAt": (bdoc or {}).get("collectedAt"),
                "verifiedAt": (bdoc or {}).get("verifiedAt"),
                "source": (bdoc or {}).get("source"),
                "rows": _ysinfo["rows"],
                "skipped_existing": _ysinfo["skipped_existing"],
                "counts": (bdoc or {}).get("counts") or {},
                "rejected": list((bdoc or {}).get("rejected") or []),
            })
        yt_solo_info = {"rows": ys_added_total, "skipped_existing": ys_skipped_total}
        yt_solo_last = yt_solo_docs[-1] or {}
    if yt_batch2_doc is not None or yt_aimi_docs or yt_newsns_docs or yt_solo_docs:
        yt_merged = {
            "platform": "youtube",
            "collectedAt": (yt_batch2_doc or {}).get("collectedAt") or yt_doc.get("collectedAt"),
            "source": yt_doc.get("source"),
            "stats": count_yt_status(yt_items),
            "items": yt_items,
        }
    yt_values, yt_report = clean_youtube(yt_merged, members_doc, profiles_doc)
    if yt_merge_info is not None:
        yt_report["merge"] = yt_merge_info
        yt_report["corrections_applied"] = yt_applied
    if yt_aimi_info is not None:
        yt_report["aimi"] = {
            "rows": yt_aimi_info["rows"],
            "skipped_existing": yt_aimi_info["skipped_existing"],
            "counts": yt_aimi_agg["counts"],
            "rejected": yt_aimi_agg["rejected"],
            "review_isolated": yt_aimi_agg["review_isolated"],
            "batches": yt_aimi_batches,
            "meta": {
                "file": yt_aimi_batches[-1]["file"] if yt_aimi_batches else source_files.get("youtube_aimi"),
                "collectedAt": yt_aimi_last.get("collectedAt"),
                "verifiedAt": yt_aimi_last.get("verifiedAt"),
                "source": yt_aimi_last.get("source"),
            },
        }
    if yt_newsns_info is not None:
        yt_report["newsns"] = {
            "rows": yt_newsns_info["rows"],
            "skipped_existing": yt_newsns_info["skipped_existing"],
            "batches": yt_newsns_batches,
            "meta": {
                "file": yt_newsns_batches[-1]["file"] if yt_newsns_batches else source_files.get("youtube_newsns"),
                "collectedAt": yt_newsns_last.get("collectedAt"),
                "verifiedAt": yt_newsns_last.get("verifiedAt"),
                "source": yt_newsns_last.get("source"),
            },
        }
    if yt_solo_info is not None:
        yt_report["solo"] = {
            "rows": yt_solo_info["rows"],
            "skipped_existing": yt_solo_info["skipped_existing"],
            "batches": yt_solo_batches,
            "meta": {
                "file": yt_solo_batches[-1]["file"] if yt_solo_batches else source_files.get("youtube_solo"),
                "collectedAt": yt_solo_last.get("collectedAt"),
                "verifiedAt": yt_solo_last.get("verifiedAt"),
                "source": yt_solo_last.get("source"),
            },
        }
    ig_values, ig_report = clean_instagram(ig_doc, members_doc, profiles_doc)
    tt_merged = None
    tt_applied = []
    tt_merge_info = None
    tt_solo_docs = list(tt_solo_docs or [])
    tt_solo_info = None
    if tt_doc is not None:
        if tt_batch2_doc is not None:
            merged_items, tt_applied, tt_merge_info = merge_tiktok_docs(tt_doc, tt_batch2_doc)
            tt_merged = {
                "results": merged_items,
                "completed_at": tt_batch2_doc.get("completed_at") or tt_doc.get("completed_at"),
                "source_csv": tt_doc.get("source_csv"),
            }
        else:
            tt_merged = tt_doc
        if tt_solo_docs:
            ts_added_total, ts_skipped_total = 0, 0
            ts_batches = []
            base_items = list(_iter_items(tt_merged))
            for ti, bdoc in enumerate(tt_solo_docs):
                ts_added, _ts_skipped, _tsinfo = merge_tiktok_extra(base_items, bdoc)
                base_items.extend(ts_added)
                ts_added_total += _tsinfo["rows"]
                ts_skipped_total += _tsinfo["skipped_existing"]
                ts_batches.append({
                    "batch": (bdoc or {}).get("batch"),
                    "file": source_files.get("tiktok_solo_files", [None] * len(tt_solo_docs))[ti]
                            if source_files.get("tiktok_solo_files") else source_files.get("tiktok_solo"),
                    "collectedAt": (bdoc or {}).get("collectedAt") or (bdoc or {}).get("completed_at"),
                    "rows": _tsinfo["rows"],
                    "skipped_existing": _tsinfo["skipped_existing"],
                    "counts": (bdoc or {}).get("counts") or {},
                    "rejected": list((bdoc or {}).get("rejected") or []),
                })
            tt_merged = dict(tt_merged)
            tt_merged["results"] = base_items
            tt_solo_info = {"rows": ts_added_total, "skipped_existing": ts_skipped_total,
                            "batches": ts_batches}
        tt_values, tt_report = clean_tiktok(tt_merged, members_doc, profiles_doc)
        if tt_merge_info is not None:
            tt_report["merge"] = tt_merge_info
            tt_report["corrections_applied"] = tt_applied
        if tt_solo_info is not None:
            tt_report["solo"] = tt_solo_info
        tt_report["pending_targets"] = pending_tiktok_targets(tt_merged, tt_targets, members_doc)
    else:
        tt_values, tt_report = {}, None
    now = now or datetime.datetime.now(JST)

    teams = members_doc.get("teams") or []
    rows = []
    for t in teams:
        name = str(t.get("name") or "").strip()
        x = num(t.get("followersSum"))
        if x is None:
            continue  # X 합계가 없는 팀은 X 랭킹에 없으므로 SNS 합계에도 넣지 않는다.
        yt = yt_values.get(name)
        ig = ig_values.get(name)
        tt = tt_values.get(name)
        total = x + (yt or 0) + (ig or 0) + (tt or 0)
        platforms = ["x"]
        if yt is not None:
            platforms.append("youtube")
        if ig is not None:
            platforms.append("instagram")
        if tt is not None:
            platforms.append("tiktok")
        uncollected = []
        if yt is None:
            uncollected.append("youtube")
        if ig is None:
            uncollected.append("instagram")
        if tt is None:
            uncollected.append("tiktok")
        rows.append({
            "name": name,
            "teamKey": t.get("teamKey") or "",
            "photo": t.get("photo") or "",
            "category": t.get("category"),
            "tier": t.get("tier") or "underground",
            "base": t.get("base") or "",
            "region": t.get("region") or "unknown",
            "x": x,
            "youtube": yt,
            "instagram": ig,
            "tiktok": tt,
            "total": total,
            "platforms": platforms,
            "uncollected": uncollected,
        })

    # 2027-01-01 솔로 SNS 복구 — X 랭킹(idol_member_followers teams)에 없는 솔로라도 가드 통과 +
    # sns_sources 실측(ok)이 있으면 x: null 로 포함한다(절대 0 금지 · X 미수집 표시).
    row_names = {r["name"] for r in rows}
    solo_recovered_names = []
    profiles = _profile_index(profiles_doc)
    for prof in (profiles_doc.get("teams") or []):
        if not isinstance(prof, dict):
            continue
        name = str(prof.get("name") or "").strip()
        if not name or name in row_names:
            continue
        if not is_solo_profile(prof):
            continue
        if is_blocked_team(name, prof) or is_protected_profile(name, prof):
            continue
        yt = yt_values.get(name)
        ig = ig_values.get(name)
        tt = tt_values.get(name)
        if yt is None and ig is None and tt is None:
            continue
        vals = {"x": None, "youtube": yt, "instagram": ig, "tiktok": tt}
        platforms = [p for p in PLATFORMS if vals[p] is not None]
        uncollected = [p for p in PLATFORMS if vals[p] is None]
        cat = prof.get("category") if prof.get("category") in ("major", "underground") else "underground"
        base = str(prof.get("base") or "").strip()
        rows.append({
            "name": name,
            "teamKey": norm_name(name),
            "photo": str(prof.get("photo") or ""),
            "category": cat,
            "tier": "major" if cat == "major" else "underground",
            "base": base,
            "region": region_of_base(prof.get("base") or prof.get("baseKo") or ""),
            "x": None,
            "youtube": yt,
            "instagram": ig,
            "tiktok": tt,
            "total": (yt or 0) + (ig or 0) + (tt or 0),
            "platforms": platforms,
            "uncollected": uncollected,
            "soloRecovered": True,
        })
        row_names.add(name)
        solo_recovered_names.append(name)

    rows.sort(key=lambda r: (-r["total"], -(r["x"] or 0), r["name"]))
    tier_count = {"major": 0, "underground": 0}
    out_teams = []
    badge_counts = defaultdict(int)
    for i, r in enumerate(rows, 1):
        tier = "major" if r["tier"] == "major" else "underground"
        tier_count[tier] += 1
        badge = "+".join(BADGE_LABEL[p] for p in r["platforms"])
        badge_counts[badge] += 1
        rec = {"rank": i, "tierRank": tier_count[tier], "badge": badge}
        rec.update(r)
        out_teams.append(rec)

    with_x = sum(1 for r in out_teams if r["x"] is not None)
    with_yt = sum(1 for r in out_teams if r["youtube"] is not None)
    with_ig = sum(1 for r in out_teams if r["instagram"] is not None)
    with_tt = sum(1 for r in out_teams if r["tiktok"] is not None)
    with_both = sum(1 for r in out_teams if r["youtube"] is not None and r["instagram"] is not None)
    yt_source = {"file": yt_report["meta"].get("file") or source_files.get("youtube") or "result_python_yt_2026-12-30.json",
                 "collectedAt": yt_report["meta"].get("collectedAt"),
                 "source": yt_report["meta"].get("source")}
    if yt_batch2_doc is not None:
        yt_source["batch2"] = {
            "file": source_files.get("youtube_batch2") or "result_python_yt_batch2_2026-12-30.json",
            "collectedAt": yt_batch2_doc.get("collectedAt") or yt_batch2_doc.get("generated_at"),
            "newTeamRows": (yt_merge_info or {}).get("new_team_rows"),
            "correctionsApplied": (yt_merge_info or {}).get("corrections_applied"),
        }
    if yt_aimi_docs:
        yt_source["aimi"] = {
            "file": yt_aimi_batches[-1]["file"] or "result_aimi_yt_batch_2026-12-30.json",
            "collectedAt": yt_aimi_last.get("collectedAt"),
            "verifiedAt": yt_aimi_last.get("verifiedAt"),
            "rows": (yt_aimi_info or {}).get("rows"),
            "batches": [{"batch": b["batch"], "file": b["file"], "collectedAt": b["collectedAt"],
                         "rows": b["rows"]} for b in yt_aimi_batches],
        }
    if yt_newsns_docs:
        yt_source["newsns"] = {
            "file": yt_newsns_batches[-1]["file"] or "result_python_newsns_yt_2027-01-01.json",
            "collectedAt": yt_newsns_last.get("collectedAt"),
            "verifiedAt": yt_newsns_last.get("verifiedAt"),
            "rows": (yt_newsns_info or {}).get("rows"),
        }
    if yt_solo_docs:
        yt_source["solo"] = {
            "file": yt_solo_batches[-1]["file"] or "result_python_solo_yt_2027-01-01.json",
            "collectedAt": yt_solo_last.get("collectedAt"),
            "verifiedAt": yt_solo_last.get("verifiedAt"),
            "rows": (yt_solo_info or {}).get("rows"),
        }
    tt_source = {"status": "uncollected"}
    if tt_report is not None:
        tt_source = {"file": tt_report["meta"].get("file") or source_files.get("tiktok") or "result_python_tiktok_2026-12-30.json",
                     "collectedAt": tt_report["meta"].get("collectedAt"),
                     "source": tt_report["meta"].get("source")}
        if tt_batch2_doc is not None:
            tt_source["batch2"] = {
                "file": source_files.get("tiktok_batch2") or "result_python_tiktok_batch2_2026-12-30.json",
                "collectedAt": tt_batch2_doc.get("completed_at") or tt_batch2_doc.get("generated_at"),
                "newTeamRows": (tt_merge_info or {}).get("new_team_rows"),
                "correctionsApplied": (tt_merge_info or {}).get("corrections_applied"),
            }
        if tt_solo_info is not None:
            tt_source["solo"] = {
                "file": tt_solo_info["batches"][-1]["file"] if tt_solo_info.get("batches") else source_files.get("tiktok_solo"),
                "collectedAt": tt_solo_info["batches"][-1].get("collectedAt") if tt_solo_info.get("batches") else None,
                "rows": tt_solo_info.get("rows"),
            }
    # 🆔 teamId 복사(가산 필드 · 2027-01-02 Phase 1) — 불변 teamId 레지스트리(data/team_ids.json).
    #    레지스트리에 없는 키는 건드리지 않는다(다음 동기화의 build_team_ids 가 등록). teamKey 필드는 그대로.
    try:
        import team_ids as _team_ids
        _team_ids.stamp_records(out_teams, _team_ids.load(BASE), "teamKey")
    except Exception as exc:  # noqa: BLE001 — teamId 없이도 SNS 합계는 만든다
        print("SNS_TOTALS team_ids skipped %s" % type(exc).__name__)

    doc = {
        "schema": 1,
        "version": 1,
        "generatedAt": now.astimezone(JST).isoformat(timespec="seconds"),
        "isSample": False,
        "note": ("실측 SNS 합계 — X(그룹 멤버 합계) + YouTube 구독자 + Instagram 팔로워 + TikTok 팔로워. "
                 "수집하지 않은 플랫폼은 0 이 아니라 null(미수집)이며 합계에서 뺀다. "
                 "X 랭킹 밖 솔로도 실측이 있는 플랫폼만으로 포함하며 X 는 null(미수집)로 둔다."),
        "sources": {
            "x": {
                "file": "data/idol_member_followers.json",
                "checkedAt": members_doc.get("checkedAt"),
                "checkedAtLabel": members_doc.get("checkedAtLabel"),
                "generatedAt": members_doc.get("generatedAt"),
            },
            "youtube": yt_source,
            "instagram": {"file": ig_report["meta"].get("file") or source_files.get("instagram") or "result_miyu_ig_2026-12-30.json",
                          "collectedAt": ig_report["meta"].get("collectedAt"),
                          "source": ig_report["meta"].get("source")},
            "tiktok": tt_source,
        },
        "platformLabels": {"x": "X", "youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok"},
        "counts": {
            "teams": len(out_teams),
            "x": with_x,
            "youtube": with_yt,
            "instagram": with_ig,
            "tiktok": with_tt,
            "youtubeAndInstagram": with_both,
            "soloRecovered": len(solo_recovered_names),
            "badges": dict(sorted(badge_counts.items())),
            "uncollectedTeams": {
                "x": len(out_teams) - with_x,
                "youtube": len(out_teams) - with_yt,
                "instagram": len(out_teams) - with_ig,
                "tiktok": len(out_teams) - with_tt,
            },
        },
        "teams": out_teams,
    }

    yt_report["meta"]["file"] = yt_report["meta"].get("file") or source_files.get("youtube")
    ig_report["meta"]["file"] = ig_report["meta"].get("file") or source_files.get("instagram")
    if tt_report is not None:
        tt_report["meta"]["file"] = tt_report["meta"].get("file") or source_files.get("tiktok")
    report = {
        "generatedAt": doc["generatedAt"],
        "rules": {
            "uncollected_is_null_never_zero": True,
            "total_includes_only_collected": ["x", "youtube", "instagram", "tiktok"],
            "outlier_guard": {"min_ratio": OUTLIER_MIN_RATIO, "min_followers": OUTLIER_MIN_FOLLOWERS},
            "verified_ok": IG_VERIFIED_OK,
            "yt_mismatch": {k: {"reason": v["reason"], "note": v["note"]} for k, v in YT_MISMATCH.items()},
            "ig_mismatch": {k: {"handle": v["handle"], "reason": v["reason"], "note": v["note"]}
                            for k, v in IG_MISMATCH.items()},
            "tiktok_outlier_guard": {"min_ratio": TT_OUTLIER_MIN_RATIO, "min_followers": TT_OUTLIER_MIN_FOLLOWERS},
            "tiktok_verified_ok": TT_VERIFIED_OK,
            "tiktok_mismatch": {k: {"handle": v["handle"], "reason": v["reason"], "note": v["note"]}
                                for k, v in TT_MISMATCH.items()},
            "tiktok_video_url_not_profile": ["HyperMelty", "idy", "Lily wonder"],
            "tiktok_shared_url_all_excluded": True,
            "youtube_shared_channel_all_excluded": True,
            "instagram_shared_handle_all_excluded": True,
            "instagram_shared_handle_notes": IG_SHARED_HANDLE_NOTES,
            "solo_recovery": {"x_null_allowed": True, "zero_never": True,
                              "protected_kids_hold": list(PROTECTED_KIDS_TEAM_NAMES),
                              "protected_personal_prefixes": list(PROTECTED_PERSONAL_PREFIXES)},
        },
        "soloRecovery": {
            "rule": ("X 랭킹(idol_member_followers teams) 밖 솔로도 K-POP·excludeFromRanking·비아이돌·"
                     "보호 플래그를 모두 통과하고 sns_sources 실측(ok)이 있으면 x: null 로 포함(0 금지). "
                     "X 미수집 팀은 X 대비 배수(outlier) 판정 미적용 — mismatch·공용 핸들/채널/URL 가드는 유지."),
            "soloProfiles": sum(1 for t in (profiles_doc.get("teams") or [])
                                if isinstance(t, dict) and is_solo_profile(t)),
            "soloMissingFromXRanking": sum(
                1 for t in (profiles_doc.get("teams") or [])
                if isinstance(t, dict) and is_solo_profile(t)
                and str(t.get("name") or "").strip() not in {
                    str(x.get("name") or "").strip() for x in teams}),
            "recoveredTeams": len(solo_recovered_names),
            "recoveredNames": sorted(solo_recovered_names),
            "byPlatform": {
                "youtube": len(yt_report.get("solo_recovered") or []),
                "instagram": len(ig_report.get("solo_recovered") or []),
                "tiktok": (len((tt_report or {}).get("solo_recovered") or []) if tt_report else 0),
            },
            "xNullLargest": sorted(
                [{"team": r["name"], "platform": p, "value": r[p]}
                 for r in out_teams if r["x"] is None
                 for p in ("youtube", "instagram", "tiktok")
                 if r[p] is not None and r[p] >= 100000],
                key=lambda x: -x["value"]),
        },
        "youtube": yt_report,
        "instagram": ig_report,
        "tiktok": tt_report,
        "result_counts": doc["counts"],
    }
    return doc, report


def _read_targets_csv(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def main(argv=None):
    ap = argparse.ArgumentParser(description="오시스테 SNS 합계 랭킹 데이터 빌더")
    ap.add_argument("--yt", required=True, help="YouTube 결과 JSON 경로")
    ap.add_argument("--yt-batch2", default=None,
                    help="YouTube 배치2 결과 JSON(신규 141팀 items + 오기 수정 corrections) — --yt 와 함께 병합")
    ap.add_argument("--yt-aimi", action="append", default=None,
                    help="아이미 YouTube 검증 배치 JSON(aimi_batch3·batch4 … — HTTP 재조회·교차 검증 통과분 items) — --yt·--yt-batch2 와 함께 병합. 여러 번 지정하면 순서대로 합친다")
    ap.add_argument("--ig", required=True, help="Instagram 결과 JSON 경로")
    ap.add_argument("--tt", default=None, help="TikTok 결과 JSON 경로(없으면 TikTok 은 전 팀 미수집)")
    ap.add_argument("--tt-batch2", default=None,
                    help="TikTok 배치2 결과 JSON(신규 64팀 results + 오기 수정 corrections) — --tt 와 함께 병합")
    ap.add_argument("--yt-solo", action="append", default=None,
                    help="X 미등록 솔로 YouTube 실측 배치 JSON(2027-01-01 솔로 복구 — 신규 팀만 병합)")
    ap.add_argument("--tt-solo", action="append", default=None,
                    help="X 미등록 솔로 TikTok 실측 배치 JSON(2027-01-01 솔로 복구 — 신규 팀만 병합)")
    ap.add_argument("--tt-targets", default=os.path.join(BASE, "data", "targets", "tiktok_targets.csv"),
                    help="현재 TikTok 타깃 CSV(신규 유입 미수집 팀 대조용)")
    ap.add_argument("--members", default=MEMBERS_PATH)
    ap.add_argument("--profiles", default=PROFILES_PATH)
    ap.add_argument("--out", default=OUT_PATH)
    ap.add_argument("--report", default=REPORT_PATH)
    ap.add_argument("--write", action="store_true", help="파일을 실제로 쓴다(없으면 요약만 출력)")
    args = ap.parse_args(argv)

    yt_doc = load_json(args.yt)
    yt_batch2_doc = load_json(args.yt_batch2) if args.yt_batch2 else None
    yt_aimi_docs = [load_json(p) for p in (args.yt_aimi or [])]
    yt_solo_docs = [load_json(p) for p in (args.yt_solo or [])]
    ig_doc = load_json(args.ig)
    tt_doc = load_json(args.tt) if args.tt else None
    tt_batch2_doc = load_json(args.tt_batch2) if args.tt_batch2 else None
    tt_solo_docs = [load_json(p) for p in (args.tt_solo or [])]
    members_doc = load_json(args.members)
    profiles_doc = load_json(args.profiles) if os.path.exists(args.profiles) else {"teams": []}
    tt_targets = _read_targets_csv(args.tt_targets) if tt_doc is not None else None
    source_files = {"youtube": os.path.basename(args.yt), "instagram": os.path.basename(args.ig)}
    if args.yt_batch2:
        source_files["youtube_batch2"] = os.path.basename(args.yt_batch2)
    if args.yt_aimi:
        source_files["youtube_aimi"] = os.path.basename(args.yt_aimi[-1])
        source_files["youtube_aimi_files"] = [os.path.basename(p) for p in args.yt_aimi]
    if args.tt:
        source_files["tiktok"] = os.path.basename(args.tt)
    if args.tt_batch2:
        source_files["tiktok_batch2"] = os.path.basename(args.tt_batch2)
    if args.yt_solo:
        source_files["youtube_solo"] = os.path.basename(args.yt_solo[-1])
        source_files["youtube_solo_files"] = [os.path.basename(p) for p in args.yt_solo]
    if args.tt_solo:
        source_files["tiktok_solo"] = os.path.basename(args.tt_solo[-1])
        source_files["tiktok_solo_files"] = [os.path.basename(p) for p in args.tt_solo]
    doc, report = build(yt_doc, ig_doc, tt_doc, members_doc, profiles_doc,
                        source_files=source_files, tt_targets=tt_targets, tt_batch2_doc=tt_batch2_doc,
                        yt_batch2_doc=yt_batch2_doc, yt_aimi_docs=yt_aimi_docs,
                        yt_solo_docs=yt_solo_docs, tt_solo_docs=tt_solo_docs)
    counts = doc["counts"]
    print("teams=%d · youtube=%d · instagram=%d · tiktok=%d · both=%d · badges=%s" % (
        counts["teams"], counts["youtube"], counts["instagram"], counts["tiktok"], counts["youtubeAndInstagram"],
        json.dumps(counts["badges"], ensure_ascii=False, sort_keys=True)))
    if report["youtube"].get("merge"):
        print("youtube merge: %s · corrections=%s" % (
            json.dumps(report["youtube"]["merge"], ensure_ascii=False),
            json.dumps(report["youtube"].get("corrections_applied", []), ensure_ascii=False)))
    if report["youtube"].get("aimi"):
        print("youtube aimi: rows=%s skipped_existing=%s counts=%s" % (
            report["youtube"]["aimi"]["rows"], report["youtube"]["aimi"]["skipped_existing"],
            json.dumps(report["youtube"]["aimi"]["counts"], ensure_ascii=False, sort_keys=True)))
    print("youtube excluded: %s" % json.dumps(report["youtube"]["excluded_counts"], ensure_ascii=False, sort_keys=True))
    print("instagram excluded: %s" % json.dumps(report["instagram"]["excluded_counts"], ensure_ascii=False, sort_keys=True))
    if report.get("tiktok") is not None:
        print("tiktok excluded: %s" % json.dumps(report["tiktok"]["excluded_counts"], ensure_ascii=False, sort_keys=True))
        print("tiktok pending targets: %d (in ranking %d)" % (
            report["tiktok"]["pending_targets"]["not_yet_collected"],
            len(report["tiktok"]["pending_targets"]["in_ranking"])))
    if args.write:
        changed = write_if_changed(args.out, json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
        write_if_changed(args.report, json.dumps(report, ensure_ascii=False, indent=1, sort_keys=False) + "\n")
        print("wrote %s (changed=%s), %s" % (args.out, changed, args.report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
