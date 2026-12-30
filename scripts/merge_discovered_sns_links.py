#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 SNS 링크 무료 발굴 결과(discovered_sns_links_*.json) → `data/idol_team_profiles.json` 빈칸만 반영.

입력
----
`discover_sns_links.py` 가 만든 JSON 의 `discovered` 배열. 각 항목은
`{team_index, team, kind, url, confidence, review_recommended, ...}` 형태다.

반영 규칙 (2026-12-30 세나님 지시)
----------------------------------
- `review_recommended: true` 항목(사람 확인 필요)은 기본적으로 반영하지 않는다.
  단, 브리프에서 수동 확인 후 반영을 지시한 항목(3차 2건 등)은
  `--include-review-recommended` 로만 반영한다(기본값은 종전과 동일하게 제외).
- `links.youtube` / `links.instagram` / `links.tiktok` 이 **비어 있는 칸에만** 채운다.
  기존 값은 절대 덮어쓰지 않는다.
- 초등학생 보호 팀(`privacyNotice` · `hidePhotosAndMemberX === true`)과
  `excludeFromRanking === true` 팀은 건드리지 않는다.
- 비아이돌(`target_type` · `category` 가 artist / character) 팀은 건드리지 않는다.
- 수집 제외 팀(`9時間1500円` — sync_idol_stay.EXCLUDED_TEAM_NAMES)은 건드리지 않는다.
- 팀 인덱스·팀 이름이 프로필과 어긋나면 건너뛴다. URL 은 https + 해당 서비스 호스트만 허용.
- 파일은 1팀 1줄 서식을 그대로 유지해 쓴다.

사용 예
-------
  python3 scripts/merge_discovered_sns_links.py --source /path/discovered_sns_links_2026-12-30.json --dry-run
  python3 scripts/merge_discovered_sns_links.py --source /path/discovered_sns_links_2026-12-30.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    from sync_idol_stay import EXCLUDED_TEAM_NAMES, is_excluded_team_name
except Exception:  # noqa: BLE001 — 무거운 의존성 없이도 동작하도록 최소 폴백
    EXCLUDED_TEAM_NAMES = frozenset({"9時間1500円"})

    def is_excluded_team_name(name: str) -> bool:
        return (name or "").strip() in EXCLUDED_TEAM_NAMES


PROFILES_PATH = os.path.join(ROOT, "data", "idol_team_profiles.json")
SNS_KINDS = ("youtube", "instagram", "tiktok")

# 서비스별 허용 호스트·경로 접두(정규 URL 만 반영).
HOST_RULES = {
    "youtube": (("youtube.com", "www.youtube.com", "m.youtube.com"), ("/@", "/channel/", "/user/", "/c/")),
    "instagram": (("instagram.com", "www.instagram.com"), ("/",)),
    "tiktok": (("tiktok.com", "www.tiktok.com"), ("/@",)),
}


NON_IDOL_TYPES = frozenset({"artist", "character"})


def is_protected_team(team: dict) -> bool:
    """초등학생 보호·랭킹 제외 팀 — SNS 링크를 건드리지 않는다."""
    if team.get("privacyNotice"):
        return True
    if team.get("hidePhotosAndMemberX") is True:
        return True
    if team.get("excludeFromRanking") is True:
        return True
    return False


def is_non_idol_team(team: dict) -> bool:
    """artist / character 비아이돌 팀 — SNS 링크를 건드리지 않는다."""
    for val in (team.get("target_type"), team.get("category")):
        if isinstance(val, str) and val.strip().lower() in NON_IDOL_TYPES:
            return True
    return False


def is_valid_url(kind: str, url) -> bool:
    if not isinstance(url, str) or not url.startswith("https://") or any(c.isspace() for c in url):
        return False
    rest = url[len("https://"):]
    host, _, tail = rest.partition("/")
    path = "/" + tail
    hosts, prefixes = HOST_RULES[kind]
    if host.lower() not in hosts:
        return False
    return any(path.startswith(p) for p in prefixes)


def load_teams(path: str) -> tuple[dict, list]:
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    return doc, doc["teams"]


def dump_profiles(doc: dict, path: str) -> None:
    """기존 파일과 같은 1팀 1줄 서식으로 저장한다."""
    out = "{\n  \"version\": %d,\n  \"note\": %s,\n  \"teams\": [\n" % (
        doc.get("version", 1), json.dumps(doc["note"], ensure_ascii=False))
    out += ",\n".join("    " + json.dumps(t, ensure_ascii=False) for t in doc["teams"])
    out += "\n  ]\n}\n"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(out)


def coverage(teams: list) -> dict:
    have = {k: 0 for k in SNS_KINDS}
    all3 = any1 = 0
    for t in teams:
        links = t.get("links") or {}
        flags = [bool(isinstance(links.get(k), str) and links[k].strip()) for k in SNS_KINDS]
        for k, f in zip(SNS_KINDS, flags):
            have[k] += int(f)
        if all(flags):
            all3 += 1
        if any(flags):
            any1 += 1
    res = dict(have)
    res["all3"] = all3
    res["any1"] = any1
    res["teams"] = len(teams)
    return res


def merge(doc: dict, entries: list, include_review_recommended: bool = False) -> tuple[dict, list]:
    """반환: (stats, applied 목록). doc['teams'] 를 제자리에서 바꾼다."""
    teams = doc["teams"]
    name_index = {}
    for i, t in enumerate(teams):
        name_index.setdefault(t.get("name"), []).append(i)
    stats = {
        "input": len(entries),
        "applied": 0,
        "applied_by_kind": Counter(),
        "applied_by_confidence": Counter(),
        "applied_teams": set(),
        "skipped": Counter(),
    }
    applied = []
    for e in entries:
        kind = e.get("kind")
        if kind not in SNS_KINDS:
            stats["skipped"]["kind"] += 1
            continue
        if e.get("review_recommended") is True and not include_review_recommended:
            stats["skipped"]["review_recommended"] += 1
            continue
        idx = e.get("team_index")
        if not isinstance(idx, int) or not (0 <= idx < len(teams)):
            stats["skipped"]["bad_index"] += 1
            continue
        team = teams[idx]
        if team.get("name") != e.get("team"):
            # 팀 순서가 바뀐 베이스(라운드 병합 뒤 등)에서는 이름으로 다시 찾는다(유일할 때만).
            hits = name_index.get(e.get("team"), [])
            if len(hits) != 1:
                stats["skipped"]["name_mismatch"] += 1
                continue
            idx = hits[0]
            team = teams[idx]
        if is_protected_team(team):
            stats["skipped"]["protected"] += 1
            continue
        if is_non_idol_team(team):
            stats["skipped"]["non_idol"] += 1
            continue
        if is_excluded_team_name(team.get("name", "")):
            stats["skipped"]["excluded_team"] += 1
            continue
        url = e.get("url")
        if not is_valid_url(kind, url):
            stats["skipped"]["invalid_url"] += 1
            continue
        links = team.get("links")
        if not isinstance(links, dict):
            links = {}
            team["links"] = links
        cur = links.get(kind)
        if isinstance(cur, str) and cur.strip():
            stats["skipped"]["occupied"] += 1
            continue
        links[kind] = url
        stats["applied"] += 1
        stats["applied_by_kind"][kind] += 1
        stats["applied_by_confidence"][e.get("confidence") or "unknown"] += 1
        stats["applied_teams"].add(idx)
        applied.append({"team": team["name"], "kind": kind, "url": url,
                        "confidence": e.get("confidence")})
    return stats, applied


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 SNS 발굴 결과 → 프로필 빈칸 반영")
    ap.add_argument("--source", required=True, help="discovered_sns_links_*.json")
    ap.add_argument("--profiles", default=PROFILES_PATH)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--include-review-recommended", action="store_true",
                    help="review_recommended: true 항목도 반영한다(브리프에서 수동 확인 후 지정된 경우만)")
    ap.add_argument("--report", help="결과 JSON 저장 경로(선택)")
    args = ap.parse_args(argv)

    with open(args.source, encoding="utf-8") as fh:
        src = json.load(fh)
    entries = src.get("discovered", src) if isinstance(src, dict) else src

    doc, teams = load_teams(args.profiles)
    before = coverage(teams)
    stats, applied = merge(doc, entries, include_review_recommended=args.include_review_recommended)
    after = coverage(doc["teams"])

    if stats["applied"] and not args.dry_run:
        dump_profiles(doc, args.profiles)

    report = {
        "source": args.source,
        "profiles": args.profiles,
        "dry_run": bool(args.dry_run),
        "include_review_recommended": bool(args.include_review_recommended),
        "input": stats["input"],
        "applied": stats["applied"],
        "applied_by_kind": dict(stats["applied_by_kind"]),
        "applied_by_confidence": dict(stats["applied_by_confidence"]),
        "applied_teams": len(stats["applied_teams"]),
        "skipped": dict(stats["skipped"]),
        "coverage_before": before,
        "coverage_after": after,
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump({"report": report, "applied": applied}, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
