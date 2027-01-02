#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 SNS 합계 누락 자동 감지 훅 (2027-01-02 · 표준 라이브러리만 · 0크레딧).

계기
  2027-01-02 세나님 캡처(IMG_5680)에서 `超！Lovely 新春 CIRCUIT SP` 카드의 `Charlotte` · `Love U`
  출연 칩에 랭킹 배지가 빠졌다. 팀 프로필에는 공식 SNS 링크가 있는데도 `idol_sns_totals.json`
  (SNS 합계 랭킹)에 없어서였다 — 그런 팀이 다시 조용히 생기지 않게 매 동기화마다 자동으로 감지한다.

무엇을 감지하나
  · `data/idol_team_profiles.json` 팀 프로필에 공식 X · Instagram · TikTok 링크가 있는데
    `data/idol_sns_totals.json` teams 에 없는 팀을 `data/targets/missing_sns_totals.json` 으로 남긴다.
  · 별칭(aliases · aliasOf · team_ids merged · 〜/～ 물결표 등 정규화 키 일치)으로 정본 팀이
    이미 합계에 들어 있으면 **누락이 아니다** — `aliasMapped` 로 분리하고 누락 건수에서 뺀다(오탐 방지).
  · 이름이 정본 팀과 거의 같은 별칭 중복 후보(괄호 접미사 제거 등)는 `aliasDuplicateCandidates` 로 따로
    보고한다(누락 알람 아님 — 별칭 등록 후보).
  · K-POP(한글 팀명) · excludeFromRanking · 비아이돌 · 보호 플래그 팀은 `guarded` 로 분류한다.

출력: data/targets/missing_sns_totals.json (타임스탬프 없음 — 같은 데이터면 git diff 0 · 입력 sha256 만 기록)

사용 예
  python3 scripts/export_missing_sns_totals.py            # 기록 + ::warning 한 줄
  python3 scripts/export_missing_sns_totals.py --check     # 누락(가드 제외)이 1건 이상이면 exit 1
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import build_sns_totals as bst  # noqa: E402

JST = datetime.timezone(datetime.timedelta(hours=9))
JSON_FILE = "missing_sns_totals.json"
LINK_PLATFORMS = ("x", "instagram", "tiktok")
EXTRA_LINK_PLATFORMS = ("youtube", "official", "site", "link", "shop")
_PAREN_SUFFIX = re.compile(r"\s*[（(][^（()）]*[）)]\s*$")


def today_jst() -> str:
    return datetime.datetime.now(JST).date().isoformat()


def _load(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _sha256(path):
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        return ""


def _norm(text) -> str:
    """team-card.js normName · team_ids.norm_key 와 같은 규칙(NFKC 소문자 · 문자·숫자만)."""
    return bst.norm_name(text)


def _guard_reason(name, profile):
    """가드로 랭킹 합계에 넣지 않는 팀의 사유(없으면 빈 문자열)."""
    if bst.HANGUL.search(str(name or "")):
        return "kpop"
    if isinstance(profile, dict):
        if profile.get("excludeFromRanking") is True:
            return "exclude_from_ranking"
        if str(profile.get("category") or "").strip().lower() in bst.NON_IDOL_CATEGORIES:
            return "non_idol_category"
        if str(profile.get("target_type") or "").strip().lower() in ("artist", "character", "non_idol"):
            return "non_idol_type"
        if profile.get("privacyNotice"):
            return "privacy_notice"
        if profile.get("hidePhotosAndMemberX") is True:
            return "hide_photos_member_x"
        if profile.get("excludeFromPromotion") is True:
            return "exclude_from_promotion"
        if bst.is_protected_profile(name, profile):
            return "hold_kids_or_personal"
    return ""


def _link_platforms(links):
    return [k for k in LINK_PLATFORMS if str((links or {}).get(k) or "").strip()]


def _alias_candidates(name):
    """정본과 겹칠 수 있는 별칭 중복 후보 키(보수적)."""
    out = []
    s = str(name or "").strip()
    if not s:
        return out
    base = _norm(s)
    if base:
        out.append(base)
    stripped = _PAREN_SUFFIX.sub("", s).strip()
    if stripped and stripped != s:
        k = _norm(stripped)
        if k and k not in out:
            out.append(k)
    # 물결표/기호로 감싼 부제(〜…〜 등) 제거형: 앞쪽 토막이 정본과 같을 때만 후보로 쓴다.
    m = re.match(r"^([^〜～~]+?)[〜～~].+$", s)
    if m:
        k = _norm(m.group(1))
        if k and k not in out:
            out.append(k)
    return out


def _build_alias_map(teams_doc, profiles, team_ids_doc):
    """별칭 정규화 키 → 정본 이름."""
    alias = {}
    for t in (teams_doc.get("teams") or []):
        if not isinstance(t, dict):
            continue
        name = str(t.get("name") or "").strip()
        if not name:
            continue
        if t.get("aliasOf"):
            akey, ckey = _norm(name), str(t.get("aliasOf")).strip()
            if akey and ckey and akey != _norm(ckey):
                alias.setdefault(akey, ckey)
        for a in (t.get("aliases") or []):
            akey = _norm(a)
            if akey and akey != _norm(name):
                alias.setdefault(akey, name)
    for t in profiles:
        name = str(t.get("name") or "").strip()
        for a in (t.get("aliases") or []):
            akey = _norm(a)
            if akey and akey != _norm(name):
                alias.setdefault(akey, name)
    # team_ids 레지스트리의 merged(다른 teamId 로 흡수) 도 별칭으로 본다.
    if isinstance(team_ids_doc, dict) and isinstance(team_ids_doc.get("teams"), list):
        by_id = {}
        for e in team_ids_doc["teams"]:
            if isinstance(e, dict) and e.get("teamId"):
                by_id[str(e["teamId"])] = e
        for e in team_ids_doc["teams"]:
            if not isinstance(e, dict) or str(e.get("status") or "") != "merged":
                continue
            target = by_id.get(str(e.get("mergedInto") or ""))
            if not target:
                continue
            cname = str(target.get("name") or target.get("key") or "").strip()
            for nm in [e.get("name")] + list(e.get("aliases") or []) + [e.get("key")]:
                akey = _norm(nm)
                if akey and cname and akey != _norm(cname):
                    alias.setdefault(akey, cname)
    return alias


def scan(repo_root=ROOT):
    """누락 리포트 dict 를 만든다(파일 쓰기 없음)."""
    repo_root = os.path.abspath(repo_root)
    data = os.path.join(repo_root, "data")
    profiles_path = os.path.join(data, "idol_team_profiles.json")
    totals_path = os.path.join(data, "idol_sns_totals.json")
    teams_path = os.path.join(data, "idol_teams.json")
    team_ids_path = os.path.join(data, "team_ids.json")

    profiles_doc = _load(profiles_path, {"teams": []}) or {"teams": []}
    totals_doc = _load(totals_path, {"teams": []}) or {"teams": []}
    teams_doc = _load(teams_path, {"teams": []}) or {"teams": []}
    team_ids_doc = _load(team_ids_path, None)
    profiles = [t for t in (profiles_doc.get("teams") or []) if isinstance(t, dict) and t.get("name")]
    totals = [t for t in (totals_doc.get("teams") or []) if isinstance(t, dict) and t.get("name")]

    totals_keys = set()
    totals_name_by_key = {}
    for t in totals:
        for nm in (t.get("name"), t.get("teamKey")):
            k = _norm(nm)
            if k:
                totals_keys.add(k)
                totals_name_by_key.setdefault(k, str(t.get("name")))
    alias_map = _build_alias_map(teams_doc, profiles, team_ids_doc)

    items = []
    alias_mapped = []
    alias_dup = []
    with_links = 0
    in_totals = 0
    youtube_only = 0
    for t in profiles:
        name = str(t.get("name")).strip()
        links = t.get("links") if isinstance(t.get("links"), dict) else {}
        plats = _link_platforms(links)
        if not plats:
            if str(links.get("youtube") or "").strip():
                youtube_only += 1
            continue
        with_links += 1
        key = _norm(name)
        if not key:
            continue
        if key in totals_keys:
            in_totals += 1
            continue
        # ① 별칭으로 정본 팀이 이미 합계에 있으면 누락이 아니다(오탐 방지 — 〜/～ 정규화 키 포함).
        canon = alias_map.get(key)
        if canon and _norm(canon) in totals_keys:
            alias_mapped.append({
                "name": name, "mappedTo": canon,
                "mappedToKey": _norm(canon),
                "links": {k: str(links[k]) for k in plats},
            })
            continue
        # ② 별칭 중복 후보(이름만 살짝 다름) — 누락 알람과 분리해 보고.
        hit = None
        for cand in _alias_candidates(name):
            if cand != key and cand in totals_keys:
                hit = totals_name_by_key.get(cand) or cand
                break
        if hit:
            alias_dup.append({"name": name, "candidateOf": hit, "links": {k: str(links[k]) for k in plats}})
            continue
        guard = _guard_reason(name, t)
        items.append({
            "name": name,
            "teamKey": _norm(name),
            "status": "guarded" if guard else "missing",
            "guard": guard,
            "links": {k: str(links[k]) for k in plats},
            "linkPlatforms": plats,
            "otherLinks": {k: str(links[k]) for k in EXTRA_LINK_PLATFORMS
                           if str((links or {}).get(k) or "").strip()},
            "category": t.get("category") or "",
            "base": t.get("base") or "",
        })

    items.sort(key=lambda it: (it["guard"] != "", -len(it["linkPlatforms"]), it["name"]))
    missing = [it for it in items if it["status"] == "missing"]
    guarded = [it for it in items if it["status"] == "guarded"]
    by_platform = {p: sum(1 for it in missing if p in it["linkPlatforms"]) for p in LINK_PLATFORMS}
    counts = {
        "profilesWithXigTtLinks": with_links,
        "inTotals": in_totals,
        "missing": len(missing),
        "guarded": len(guarded),
        "aliasMapped": len(alias_mapped),
        "aliasDuplicateCandidates": len(alias_dup),
        "youtubeOnlyProfiles": youtube_only,
        "missingByPlatform": by_platform,
        "totalListed": len(items),
    }
    return {
        "generator": "scripts/export_missing_sns_totals.py",
        "schema": 1,
        "today": today_jst(),
        "inputs": {
            "profilesSha256": _sha256(profiles_path),
            "totalsSha256": _sha256(totals_path),
            "teamsSha256": _sha256(teams_path),
        },
        "counts": counts,
        "items": items,
        "missingNames": [it["name"] for it in missing],
        "guardedNames": [it["name"] for it in guarded],
        "aliasMapped": alias_mapped,
        "aliasDuplicateCandidates": alias_dup,
    }


def _write_if_changed(path, text):
    old = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            old = fh.read()
    if old == text:
        return False
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


def write_outputs(out_dir, report):
    os.makedirs(out_dir, exist_ok=True)
    jpath = os.path.join(out_dir, JSON_FILE)
    changed = []
    if _write_if_changed(jpath, json.dumps(report, ensure_ascii=False, indent=1) + "\n"):
        changed.append(JSON_FILE)
    return changed


def emit_warnings(report):
    c = report["counts"]
    lines = []
    if c["missing"] or c["guarded"] or c["aliasMapped"]:
        lines.append(
            "::warning::오시스테 SNS 합계 누락 후보 — 공식 X/IG/TT 링크가 있는데 idol_sns_totals.json 에 없는 팀 "
            "%d곳 (가드 %d · 별칭 매핑 %d · 별칭 중복 후보 %d) — data/targets/missing_sns_totals.json"
            % (c["missing"], c["guarded"], c["aliasMapped"], c["aliasDuplicateCandidates"]))
    for line in lines:
        print(line)
    return lines


def run(repo_root=ROOT, out_dir=None, emit=True):
    report = scan(repo_root)
    out_dir = out_dir or os.path.join(os.path.abspath(repo_root), "data", "targets")
    changed = write_outputs(out_dir, report)
    warnings = emit_warnings(report) if emit else []
    report["_changed"] = changed
    report["_warnings"] = warnings
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description="오시스테 SNS 합계 누락 자동 감지 훅")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--check", action="store_true", help="누락(가드 제외)이 1건 이상이면 exit 1")
    ap.add_argument("--quiet", action="store_true", help="::warning 출력 생략")
    args = ap.parse_args(argv)
    rep = run(args.root, args.out_dir, emit=not args.quiet)
    c = rep["counts"]
    print("MISSING_SNS_TOTALS withLinks=%d inTotals=%d missing=%d guarded=%d aliasMapped=%d aliasDup=%d changed=%s" % (
        c["profilesWithXigTtLinks"], c["inTotals"], c["missing"], c["guarded"], c["aliasMapped"],
        c["aliasDuplicateCandidates"], ",".join(rep["_changed"]) or "same"))
    if args.check and c["missing"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
