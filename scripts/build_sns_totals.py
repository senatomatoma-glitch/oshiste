#!/usr/bin/env python3
"""오시스테 🌐 SNS 합계(팬파워) 랭킹 데이터 빌더 — data/idol_sns_totals.json

`data/idol_member_followers.json` 의 그룹 합계(X = 멤버 X 팔로워 합계 followersSum)에
실측으로 수집된 YouTube 구독자 수 · Instagram 팔로워 수를 팀 단위로 더해
`ranking.html` 의 「🌐 SNS 합계」 탭이 읽는 `data/idol_sns_totals.json` 을 만든다.

규칙 (2026-12-30 세나님 확정 #116554 · 유키 제안 #116625 · 긴급 갱신 #116738)
- **수집하지 못한 플랫폼은 0 으로 적지 않는다** — 값을 모르면 `null` 로 두고 화면이 `미수집 / 未収集`
  으로 표기한다. 합계(total)에는 실제 값이 있는 플랫폼만 더한다.
- TikTok 은 아직 수집하지 않는다 → 모든 팀 `tiktok: null`, uncollected 에 `tiktok`.
- 팀마다 합계에 실제로 들어간 플랫폼 목록(platforms: x · youtube · instagram)을 남긴다.
  화면은 이 목록으로 `X`, `X+YT`, `X+IG`, `X+YT+IG` 배지를 그린다.
- 랭킹 대상 팀은 X 랭킹과 같은 `idol_member_followers.json` 의 teams(1,390팀)다 — X 가 항상 들어간다.
- 가드 100% 유지: K-POP(팀명 한글)·excludeFromRanking·비아이돌(artist/character)
  ·초등학생 보호로 랭킹에서 빠진 팀/멤버는 넣지 않는다.
- YouTube 정제
  · status ok + subscribers > 0 인 항목만 숫자로 쓴다(hidden·not_found·video_url 은 미수집).
  · excludeFromRanking=true → 제외(excluded["exclude_from_ranking"], 7건).
  · X 랭킹 팀이 아닌 항목 → 제외(excluded["not_in_ranking"] — K-POP·랭킹 밖 팀).
  · 오매칭/개인 계정(검증 목록 YT_MISMATCH) → 제외.
  · 소속사 공용 채널(같은 channelId 를 2팀 이상이 공유, 예 @StandUpRecords·@ArcJewel)
    → 어느 팀 몫인지 알 수 없으므로 공유 팀 모두 제외(excluded["shared_agency_channel"]).
- Instagram 정제
  · status ok + followers > 0 만 숫자로 쓴다(not_found·private·failed 는 미수집).
  · X 랭킹 팀이 아닌 항목 → 제외(excluded["not_in_ranking"]).
  · 비계정 핸들(explore 등)·기업/브랜드/개인 계정 오매칭(검증 목록 IG_MISMATCH) → 제외.
  · 이상치 가드: IG 팔로워가 X 합계의 20배 이상이면서 10만 이상이면 오매칭 의심
    (excluded["ratio_outlier"]) — 단 웹에서 본인 계정임을 확인한 IG_VERIFIED_OK 는 통과.
- 정제 내역은 `data/sns_totals_report.json` 에 남긴다(어떤 팀이 왜 빠졌는지 전부).

표준 라이브러리만 쓴다. 네트워크 요청 없음.

사용 예:
    python3 scripts/build_sns_totals.py \
        --yt /workspace/oshiste-youtube-followers/result_python_yt_2026-12-30.json \
        --ig /workspace/work-sns-sum/result_miyu_ig_2026-12-30.json
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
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
IG_VERIFIED_OK = {
    "愛探眼影": {
        "handle": "yukina0000v",
        "note": "ユキナ의 솔로 프로젝트 愛探眼影 본인 계정(Threads/X 확인 · 'Instagramフォロワー40万人突破記念' 공지) — 오매칭 아님",
    },
}

RESERVED_IG_HANDLES = {"explore", "p", "reel", "reels", "tv", "stories", "accounts", "directory"}
OUTLIER_MIN_RATIO = 20.0
OUTLIER_MIN_FOLLOWERS = 100000

# team 프로필의 category 가 아이돌이 아니면 랭킹에서 뺀다(비아이돌 가드).
NON_IDOL_CATEGORIES = {"artist", "character", "non_idol", "band", "dancer"}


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
        items = doc.get("items")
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
        "platform": doc.get("platform") or "youtube",
        "collectedAt": doc.get("collectedAt"),
        "source": doc.get("source"),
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
            else:
                ex(name, "not_in_ranking", "X 랭킹(1,390팀) 밖 — 멤버 X 데이터 없음")
            continue
        if is_blocked_team(name, profiles.get(name)):
            ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀")
            continue
        candidates.append({
            "team": name, "subscribers": subs,
            "channelId": str(it.get("channelId") or it.get("url") or "").strip(),
            "channelTitle": str(it.get("channelTitle") or ""),
            "url": str(it.get("url") or ""),
        })

    # 소속사 공용 채널 — 같은 channelId 를 2팀 이상이 공유하면 모두 제외.
    by_channel = defaultdict(list)
    for c in candidates:
        if c["channelId"]:
            by_channel[c["channelId"]].append(c)
    shared_ids = {k: v for k, v in by_channel.items() if len(v) > 1}
    for cid, group in shared_ids.items():
        for c in group:
            ex(c["team"], "shared_agency_channel",
               "channel %s '%s' 를 %d팀이 공유: %s" % (
                   cid, group[0]["channelTitle"], len(group), ", ".join(sorted(g["team"] for g in group))))

    values = {}
    for c in candidates:
        if c["channelId"] in shared_ids:
            continue
        values[c["team"]] = c["subscribers"]

    report = {
        "meta": _yt_meta(yt_doc),
        "total_items": len(items),
        "valid_teams": len(values),
        "excluded_counts": dict(reasons),
        "excluded": excluded,
        "shared_channels": [
            {"channelId": cid, "channelTitle": g[0]["channelTitle"],
             "teams": sorted(x["team"] for x in g), "subscribers": g[0]["subscribers"]}
            for cid, g in shared_ids.items()
        ],
        "verified_ok_examples": [k for k in values if k in YT_MISMATCH],
    }
    return values, report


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

    for it in items:
        if not isinstance(it, dict):
            continue
        name = str(it.get("team") or "").strip()
        status = str(it.get("status") or "").strip().lower()
        followers = num(it.get("followers"))
        handle = str(it.get("handle") or "").strip().lower().lstrip("@")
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
            else:
                ex(name, "not_in_ranking", "X 랭킹(1,390팀) 밖 — 멤버 X 데이터 없음 (handle @%s)" % handle)
            continue
        if is_blocked_team(name, profiles.get(name)):
            ex(name, "kpop_guard", "K-POP·비아이돌·랭킹 제외 팀 (handle @%s)" % handle)
            continue
        rule = IG_MISMATCH.get(name)
        if rule and rule.get("handle") == handle:
            ex(name, rule["reason"], rule.get("note", "") + " | @%s followers=%s" % (handle, followers))
            continue
        ok_rule = IG_VERIFIED_OK.get(name)
        if ok_rule and ok_rule.get("handle") == handle:
            candidates.append({"team": name, "handle": handle, "followers": followers,
                               "ratio": followers / float(max(x_by_name.get(name, 0), 1)), "verified": True})
            continue
        ratio = followers / float(max(x_by_name.get(name, 0), 1))
        if ratio >= OUTLIER_MIN_RATIO and followers >= OUTLIER_MIN_FOLLOWERS:
            ex(name, "ratio_outlier",
               "IG %s vs X %s (%.1f배) — 이상치 가드(>=%d배 · >=%s) | @%s" % (
                   followers, x_by_name.get(name, 0), ratio, OUTLIER_MIN_RATIO, OUTLIER_MIN_FOLLOWERS, handle))
            continue
        candidates.append({"team": name, "handle": handle, "followers": followers, "ratio": ratio, "verified": False})

    values = {c["team"]: c["followers"] for c in candidates}
    report = {
        "meta": _yt_meta(ig_doc),
        "total_items": len(items),
        "valid_teams": len(values),
        "excluded_counts": dict(reasons),
        "excluded": excluded,
        "verified_ok": [{"team": c["team"], "handle": c["handle"], "followers": c["followers"],
                         "ratio": round(c["ratio"], 1)} for c in candidates if c["verified"]],
    }
    return values, report


def build(yt_doc, ig_doc, members_doc, profiles_doc, now=None, source_files=None):
    """SNS 합계 문서와 정제 리포트를 만든다."""
    source_files = source_files or {}
    yt_values, yt_report = clean_youtube(yt_doc, members_doc, profiles_doc)
    ig_values, ig_report = clean_instagram(ig_doc, members_doc, profiles_doc)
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
        total = x + (yt or 0) + (ig or 0)
        platforms = ["x"]
        if yt is not None:
            platforms.append("youtube")
        if ig is not None:
            platforms.append("instagram")
        uncollected = []
        if yt is None:
            uncollected.append("youtube")
        if ig is None:
            uncollected.append("instagram")
        uncollected.append("tiktok")  # TikTok 은 아직 수집하지 않는다.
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
            "tiktok": None,
            "total": total,
            "platforms": platforms,
            "uncollected": uncollected,
        })

    rows.sort(key=lambda r: (-r["total"], -r["x"], r["name"]))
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

    with_yt = sum(1 for r in out_teams if r["youtube"] is not None)
    with_ig = sum(1 for r in out_teams if r["instagram"] is not None)
    with_both = sum(1 for r in out_teams if r["youtube"] is not None and r["instagram"] is not None)
    doc = {
        "schema": 1,
        "version": 1,
        "generatedAt": now.astimezone(JST).isoformat(timespec="seconds"),
        "isSample": False,
        "note": ("실측 SNS 합계 — X(그룹 멤버 합계) + YouTube 구독자 + Instagram 팔로워. "
                 "수집하지 않은 플랫폼은 0 이 아니라 null(미수집)이며 합계에서 뺀다. TikTok 은 아직 미수집."),
        "sources": {
            "x": {
                "file": "data/idol_member_followers.json",
                "checkedAt": members_doc.get("checkedAt"),
                "checkedAtLabel": members_doc.get("checkedAtLabel"),
                "generatedAt": members_doc.get("generatedAt"),
            },
            "youtube": {"file": yt_report["meta"].get("file") or source_files.get("youtube") or "result_python_yt_2026-12-30.json",
                        "collectedAt": yt_report["meta"].get("collectedAt"),
                        "source": yt_report["meta"].get("source")},
            "instagram": {"file": ig_report["meta"].get("file") or source_files.get("instagram") or "result_miyu_ig_2026-12-30.json",
                          "collectedAt": ig_report["meta"].get("collectedAt"),
                          "source": ig_report["meta"].get("source")},
            "tiktok": {"status": "uncollected"},
        },
        "platformLabels": {"x": "X", "youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok"},
        "counts": {
            "teams": len(out_teams),
            "x": len(out_teams),
            "youtube": with_yt,
            "instagram": with_ig,
            "youtubeAndInstagram": with_both,
            "tiktok": 0,
            "badges": dict(sorted(badge_counts.items())),
            "uncollectedTeams": {
                "youtube": len(out_teams) - with_yt,
                "instagram": len(out_teams) - with_ig,
                "tiktok": len(out_teams),
            },
        },
        "teams": out_teams,
    }

    yt_report["meta"]["file"] = yt_report["meta"].get("file") or source_files.get("youtube")
    ig_report["meta"]["file"] = ig_report["meta"].get("file") or source_files.get("instagram")
    report = {
        "generatedAt": doc["generatedAt"],
        "rules": {
            "uncollected_is_null_never_zero": True,
            "total_includes_only_collected": ["x", "youtube", "instagram"],
            "tiktok": "uncollected (null for every team)",
            "outlier_guard": {"min_ratio": OUTLIER_MIN_RATIO, "min_followers": OUTLIER_MIN_FOLLOWERS},
            "verified_ok": IG_VERIFIED_OK,
            "yt_mismatch": {k: {"reason": v["reason"], "note": v["note"]} for k, v in YT_MISMATCH.items()},
            "ig_mismatch": {k: {"handle": v["handle"], "reason": v["reason"], "note": v["note"]}
                            for k, v in IG_MISMATCH.items()},
        },
        "youtube": yt_report,
        "instagram": ig_report,
        "result_counts": doc["counts"],
    }
    return doc, report


def main(argv=None):
    ap = argparse.ArgumentParser(description="오시스테 SNS 합계 랭킹 데이터 빌더")
    ap.add_argument("--yt", required=True, help="YouTube 결과 JSON 경로")
    ap.add_argument("--ig", required=True, help="Instagram 결과 JSON 경로")
    ap.add_argument("--members", default=MEMBERS_PATH)
    ap.add_argument("--profiles", default=PROFILES_PATH)
    ap.add_argument("--out", default=OUT_PATH)
    ap.add_argument("--report", default=REPORT_PATH)
    ap.add_argument("--write", action="store_true", help="파일을 실제로 쓴다(없으면 요약만 출력)")
    args = ap.parse_args(argv)

    yt_doc = load_json(args.yt)
    ig_doc = load_json(args.ig)
    members_doc = load_json(args.members)
    profiles_doc = load_json(args.profiles) if os.path.exists(args.profiles) else {"teams": []}
    doc, report = build(yt_doc, ig_doc, members_doc, profiles_doc,
                        source_files={"youtube": os.path.basename(args.yt), "instagram": os.path.basename(args.ig)})
    counts = doc["counts"]
    print("teams=%d · youtube=%d · instagram=%d · both=%d · badges=%s" % (
        counts["teams"], counts["youtube"], counts["instagram"], counts["youtubeAndInstagram"],
        json.dumps(counts["badges"], ensure_ascii=False, sort_keys=True)))
    print("youtube excluded: %s" % json.dumps(report["youtube"]["excluded_counts"], ensure_ascii=False, sort_keys=True))
    print("instagram excluded: %s" % json.dumps(report["instagram"]["excluded_counts"], ensure_ascii=False, sort_keys=True))
    if args.write:
        changed = write_if_changed(args.out, json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
        write_if_changed(args.report, json.dumps(report, ensure_ascii=False, indent=1, sort_keys=False) + "\n")
        print("wrote %s (changed=%s), %s" % (args.out, changed, args.report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
