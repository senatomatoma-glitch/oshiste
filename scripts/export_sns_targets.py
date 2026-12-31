#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 SNS 대상 목록 0크레딧 자동 갱신 (Python 표준 라이브러리만).

`data/idol_team_profiles.json` 을 읽어 **정본 아이돌 팀**만 골라, 팀 SNS 조회·발굴 담당
(미유=Instagram · 아이미=YouTube · 유키=TikTok)에게 넘기는 고정 CSV/JSON 을
`data/targets/` 아래에 결정론적으로 생성한다.

정본(canonical) 필터 — 아래에 해당하면 제외한다:
  · `aliasOf` 가 있는 별칭 레코드                                  → alias
  · `target_type` 또는 `category` 가 artist / character (비아이돌)  → nonIdol
  · 초등학생 보호 팀: `hidePhotosAndMemberX === true` 또는 `privacyNotice` → minorProtected
  · `excludeFromRanking === true`                                  → excludeFromRanking
  · `excludeFromPromotion === true`                                → excludeFromPromotion
  · 수집 제외 팀 이름 `9時間1500円` (sync_idol_stay.EXCLUDED_TEAM_NAMES) → excludedTeamName
  (초등학생 보호 팀은 저장소의 보호 가드 merge_discovered_sns_links.is_protected_team 과 같은
   기준으로 privacyNotice 팀까지 함께 뺀다 — 미유·아이미에게 이미 넘긴 명단과 같은 기준.)

출력 (모두 `team` 오름차순 · 타임스탬프 없음 → 프로필이 그대로면 git diff 0):
  · data/targets/miyu_instagram_targets.csv  team,category,instagram_url,x_url     (Instagram 링크 보유 팀)
  · data/targets/aimi_missing_youtube.csv    team,category,x_url,site_url,ig_url    (YouTube 링크 미보유 팀)
  · data/targets/tiktok_targets.csv          team,category,tiktok_url,x_url        (TikTok 링크 보유 팀)
  · data/targets/miyu_member_ig_targets.csv  rank,name,team,x_handle,instagram_url,source
        (멤버 개인 Instagram 링크 보유 멤버 — `data/idol_member_followers.json` members 를 followers 내림차순,
         `idol_team_profiles.json` memberProfiles 의 instagramUrl/instagram/ig 등과 팀·X 핸들로 매칭)
  · data/targets/summary.json                정본 팀 수 · 플랫폼별 보유/미보유 수 · profilesSha256
                                              · memberInstagramTargets(행 수·sha256)

멤버 개인 IG 대상(`miyu_member_ig_targets.csv`) 제외 가드 — 아래에 하나라도 해당하면 뺀다:
  · 팀이 위 정본 필터에 걸림(별칭 · 비아이돌 artist/character · 초등학생 보호 팀
    `hidePhotosAndMemberX`/`privacyNotice` · `excludeFromRanking` · `excludeFromPromotion` · `9時間1500円`)
  · 멤버 개인 `excludeFromRanking === true` 또는 `excludeFromPromotion === true` (초등학생 멤버 등) → memberProtected
  · 프로필 memberProfiles 에 짝을 찾지 못한 멤버 → noProfile
  · Instagram 링크가 없는 멤버는 대상이 아니다.
  `source` 컬럼은 링크 출처 표기이며 지금은 `memberProfile`(idol_team_profiles.json memberProfiles) 하나다.
  2026-12-30 발굴 파일럿에서 새로 찾은 3명(松本ももな · 月野もあ · 大信田美月)의 instagramUrl 도
  같은 프로필 JSON 에 반영되어 있어 같은 출처로 나온다.

컬럼 규칙
  · `category`  : 프로필의 category 원문(major / underground / 없으면 빈칸)
  · `x_url`     : links.x (없으면 links.twitter)
  · `site_url`  : links.official → links.site → links.link (공식 사이트·허브 순)
  · `ig_url`    : links.instagram (없으면 links.ig)

사용 예
-------
  python3 scripts/export_sns_targets.py              # data/targets/* 재생성 (바뀐 파일만 기록)
  python3 scripts/export_sns_targets.py --check      # 변경이 필요하면 exit 1 (CI 검증용)
  python3 scripts/export_sns_targets.py --profiles path/to/idol_team_profiles.json --out-dir /tmp/out
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROFILES_PATH = os.path.join(ROOT, "data", "idol_team_profiles.json")
FOLLOWERS_PATH = os.path.join(ROOT, "data", "idol_member_followers.json")
OUT_DIR = os.path.join(ROOT, "data", "targets")

# sync_idol_stay.EXCLUDED_TEAM_NAMES 와 같은 값(수집 제외 팀). 무거운 모듈 import 없이 여기서 가드한다.
EXCLUDED_TEAM_NAMES = frozenset({"9時間1500円"})
NON_IDOL_TYPES = frozenset({"artist", "character"})

MIYU_FILE = "miyu_instagram_targets.csv"
AIMI_FILE = "aimi_missing_youtube.csv"
TIKTOK_FILE = "tiktok_targets.csv"
MEMBER_IG_FILE = "miyu_member_ig_targets.csv"
SUMMARY_FILE = "summary.json"

FIELDS = {
    MIYU_FILE: ["team", "category", "instagram_url", "x_url"],
    AIMI_FILE: ["team", "category", "x_url", "site_url", "ig_url"],
    TIKTOK_FILE: ["team", "category", "tiktok_url", "x_url"],
}
MEMBER_IG_FIELDS = ["rank", "name", "team", "x_handle", "instagram_url", "source"]
# 멤버 프로필에서 개인 Instagram 링크를 찾을 때 보는 키(순서대로 첫 값 채택)
MEMBER_IG_KEYS = ("instagramUrl", "instagram", "instagram_url", "igUrl", "ig", "insta")
MEMBER_IG_SOURCE = "memberProfile"
EXCLUSION_REASONS = (
    "alias",
    "nonIdol",
    "minorProtected",
    "excludeFromRanking",
    "excludeFromPromotion",
    "excludedTeamName",
)
# 멤버 개인 IG 대상에서 빠진 이유(요약용)
MEMBER_EXCLUSION_REASONS = EXCLUSION_REASONS + ("memberProtected", "noProfile")


def _name_key(value) -> str:
    """팀 이름 비교 키 — 전각·공백·대소문자 차이를 없앤다."""
    s = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return re.sub(r"\s+", "", s)


_EXCLUDED_KEYS = frozenset(_name_key(n) for n in EXCLUDED_TEAM_NAMES)


def is_excluded_team_name(name) -> bool:
    """수집 제외 팀(9時間1500円) 이름이면 True."""
    return _name_key(name) in _EXCLUDED_KEYS


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


_IG_URL_RE = re.compile(
    r"^(https?)://((?:[A-Za-z0-9-]+\.)*instagram\.com)(/[^\s?#]*)?(?:[?#].*)?$", re.I)
_IG_HANDLE_RE = re.compile(r"^[A-Za-z0-9_.]{1,30}$")


def clean_instagram_url(url) -> str:
    """Instagram URL 정규형(https://www.instagram.com/<handle>) — sync_idol_stay.clean_instagram_url 과 같은 규칙.

    추적 쿼리·# 떼기 · 호스트 www.instagram.com 통일 · 경로 앞 @ 제거. 끝 슬래시 유무는 원래대로 둔다.
    인스타그램 URL이 아니면 손대지 않는다."""
    s = str(url or "").strip()
    if not s:
        return s
    m = _IG_URL_RE.match(s)
    if not m:
        return s
    path = m.group(3) or ""
    trailing = path.endswith("/")
    segs = [p for p in path.split("/") if p]
    if len(segs) == 1:
        handle = segs[0].lstrip("@")
        if _IG_HANDLE_RE.match(handle):
            return "https://www.instagram.com/" + handle + ("/" if trailing else "")
    return m.group(1).lower() + "://" + m.group(2) + path


def _link(team: dict, *keys) -> str:
    links = team.get("links")
    if not isinstance(links, dict):
        return ""
    for key in keys:
        val = _text(links.get(key))
        if val:
            return val
    return ""


def exclusion_reason(team) -> str | None:
    """정본 아이돌 팀이면 None, 아니면 제외 사유 코드를 돌려준다."""
    if not isinstance(team, dict):
        return "nonIdol"
    if team.get("aliasOf"):
        return "alias"
    target_type = _text(team.get("target_type")).lower()
    category = _text(team.get("category")).lower()
    if target_type in NON_IDOL_TYPES or category in NON_IDOL_TYPES:
        return "nonIdol"
    if team.get("hidePhotosAndMemberX") is True or team.get("privacyNotice"):
        return "minorProtected"
    if team.get("excludeFromRanking") is True:
        return "excludeFromRanking"
    if team.get("excludeFromPromotion") is True:
        return "excludeFromPromotion"
    if is_excluded_team_name(team.get("name")):
        return "excludedTeamName"
    return None


def is_canonical(team) -> bool:
    return exclusion_reason(team) is None


def _sorted_rows(rows: list[dict], fields: list[str]) -> list[dict]:
    """결정론적 정렬 — team 오름차순(같은 이름이면 나머지 컬럼 순)."""
    return sorted(rows, key=lambda r: tuple(r.get(f, "") for f in fields))


def build_targets(teams: list) -> dict:
    """프로필 teams 배열 → 대상 rows·정본 수·제외 집계·플랫폼별 보유/미보유 수."""
    excluded = {k: 0 for k in EXCLUSION_REASONS}
    miyu: list[dict] = []
    aimi: list[dict] = []
    tiktok: list[dict] = []
    canonical = 0
    have = {"instagram": 0, "youtube": 0, "tiktok": 0}

    for team in teams:
        reason = exclusion_reason(team)
        if reason is not None:
            excluded[reason] += 1
            continue
        canonical += 1
        name = _text(team.get("name"))
        category = _text(team.get("category"))
        x_url = _link(team, "x", "twitter")
        ig_url = clean_instagram_url(_link(team, "instagram", "ig"))
        yt_url = _link(team, "youtube")
        tt_url = _link(team, "tiktok")
        site_url = _link(team, "official", "site", "link")

        if ig_url:
            have["instagram"] += 1
            miyu.append({"team": name, "category": category,
                         "instagram_url": ig_url, "x_url": x_url})
        if yt_url:
            have["youtube"] += 1
        else:
            aimi.append({"team": name, "category": category, "x_url": x_url,
                         "site_url": site_url, "ig_url": ig_url})
        if tt_url:
            have["tiktok"] += 1
            tiktok.append({"team": name, "category": category,
                           "tiktok_url": tt_url, "x_url": x_url})

    rows = {
        MIYU_FILE: _sorted_rows(miyu, FIELDS[MIYU_FILE]),
        AIMI_FILE: _sorted_rows(aimi, FIELDS[AIMI_FILE]),
        TIKTOK_FILE: _sorted_rows(tiktok, FIELDS[TIKTOK_FILE]),
    }
    links = {
        kind: {"have": have[kind], "missing": canonical - have[kind]}
        for kind in ("instagram", "youtube", "tiktok")
    }
    return {
        "rows": rows,
        "totalTeams": len(teams),
        "canonicalTeams": canonical,
        "excluded": excluded,
        "links": links,
    }


def _ig_url(profile: dict) -> str:
    """멤버 프로필의 개인 Instagram 링크(instagramUrl·instagram·ig 등 순)."""
    for key in MEMBER_IG_KEYS:
        val = profile.get(key)
        if isinstance(val, dict):
            val = val.get("url") or val.get("href") or ""
        val = _text(val)
        if val:
            return clean_instagram_url(val)
    return ""


def _x_handle_of(value) -> str:
    """X URL 또는 @핸들 문자열 → 소문자 핸들(비교 키)."""
    s = _text(value)
    if not s:
        return ""
    m = re.search(r"(?:x\.com|twitter\.com)/([^/?#\s]+)", s, re.I)
    if m:
        return m.group(1).lstrip("@").lower()
    return s.lstrip("@").lower().rstrip("/")


def _match_member_profile(profiles: list, name, handle: str):
    """memberProfiles 안에서 이 멤버의 프로필 항목 하나를 찾는다(못 찾으면 None).

    1) X 핸들(xUrl)이 정확히 하나 일치 → 그 항목(동명이인 안전)
    2) 핸들로 못 찾으면 이름이 정확히 하나 일치 → 그 항목
    3) 후보가 없거나 여럿이면 None(추측으로 엮지 않는다)
    """
    items = [p for p in (profiles or []) if isinstance(p, dict)]
    h = (handle or "").lower()
    if h:
        by_handle = [p for p in items if _x_handle_of(p.get("xUrl")) == h]
        if len(by_handle) == 1:
            return by_handle[0]
    nkey = _name_key(name)
    if nkey:
        by_name = [p for p in items if _name_key(p.get("name")) == nkey]
        if len(by_name) == 1:
            return by_name[0]
    return None


def _rank_int(row: dict) -> int:
    try:
        return int(str(row.get("rank", "")).strip())
    except (TypeError, ValueError):
        return 10 ** 9


def build_member_ig_targets(teams: list, followers_members: list) -> dict:
    """프로필 teams + 팔로워 members → 멤버 개인 IG 대상 rows·제외 집계.

    정렬은 followers 내림차순(같으면 rank 오름차순 → team·name·x_handle) 이라
    입력 배열 순서가 달라도 결과가 같다(결정론).
    """
    team_index: dict[str, dict] = {}
    for team in teams:
        if isinstance(team, dict):
            team_index.setdefault(_name_key(team.get("name")), team)

    excluded = {k: 0 for k in MEMBER_EXCLUSION_REASONS}
    rows: list[dict] = []
    seen: set = set()
    for member in followers_members or []:
        if not isinstance(member, dict):
            continue
        team = team_index.get(_name_key(member.get("team")))
        if team is None:
            excluded["noProfile"] += 1
            continue
        reason = exclusion_reason(team)
        if reason is not None:
            excluded[reason] += 1
            continue
        handle = _text(member.get("handle")) or _x_handle_of(member.get("xUrl"))
        profile = _match_member_profile(team.get("memberProfiles"), member.get("name"), handle)
        if profile is None:
            excluded["noProfile"] += 1
            continue
        if profile.get("excludeFromRanking") is True or profile.get("excludeFromPromotion") is True:
            excluded["memberProtected"] += 1
            continue
        ig = _ig_url(profile)
        if not ig:
            continue  # IG 링크 없는 멤버는 대상이 아니다(제외 집계 아님)
        key = (_name_key(member.get("team")), _name_key(member.get("name")), handle.lower())
        if key in seen:
            continue  # 같은 멤버가 두 번 들어온 경우(입력 순서 무관하게 첫 항목만)
        seen.add(key)
        followers = member.get("followers")
        if not isinstance(followers, (int, float)) or isinstance(followers, bool):
            followers = -1
        rows.append({
            "rank": _text(str(member.get("rank"))) if member.get("rank") is not None else "",
            "name": _text(member.get("name")),
            "team": _text(member.get("team")),
            "x_handle": handle,
            "instagram_url": ig,
            "source": MEMBER_IG_SOURCE,
            "_followers": followers,
        })
    rows.sort(key=lambda r: (-r["_followers"], _rank_int(r), r["team"], r["name"], r["x_handle"],
                             r["instagram_url"]))
    for row in rows:
        row.pop("_followers", None)
    return {"rows": rows, "excluded": excluded, "members": len(followers_members or [])}


def render_csv(fields: list[str], rows: list[dict]) -> str:
    """CSV 문자열 — LF 줄바꿈·헤더 1줄·타임스탬프 없음(결정론)."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n",
                            quoting=csv.QUOTE_MINIMAL, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({f: row.get(f, "") for f in fields})
    return buf.getvalue()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_followers_bytes(followers_bytes: bytes | None) -> bytes:
    if followers_bytes is not None:
        return followers_bytes
    if os.path.exists(FOLLOWERS_PATH):
        with open(FOLLOWERS_PATH, "rb") as fh:
            return fh.read()
    return b""


def generate(profiles_bytes: bytes, followers_bytes: bytes | None = None) -> tuple[dict[str, str], dict]:
    """프로필·팔로워 원문(bytes) → ({파일명: 내용}, summary dict).

    followers_bytes 를 생략하면 저장소의 data/idol_member_followers.json 을 읽는다
    (sync_idol_stay 훅이 generate(profiles_bytes) 한 인자로 그대로 호출).
    """
    doc = json.loads(profiles_bytes.decode("utf-8"))
    teams = doc.get("teams") if isinstance(doc, dict) else doc
    if not isinstance(teams, list):
        raise ValueError("idol_team_profiles.json 에 teams 배열이 없습니다")
    built = build_targets(teams)
    files: dict[str, str] = {}
    targets_summary = {}
    for fname in (MIYU_FILE, AIMI_FILE, TIKTOK_FILE):
        text = render_csv(FIELDS[fname], built["rows"][fname])
        files[fname] = text
        targets_summary[fname.split(".")[0]] = {
            "file": fname,
            "rows": len(built["rows"][fname]),
            "sha256": _sha256_text(text),
        }

    followers_raw = _read_followers_bytes(followers_bytes)
    followers_doc = json.loads(followers_raw.decode("utf-8")) if followers_raw else {}
    followers_members = followers_doc.get("members") if isinstance(followers_doc, dict) else followers_doc
    if not isinstance(followers_members, list):
        followers_members = []
    member_built = build_member_ig_targets(teams, followers_members)
    member_text = render_csv(MEMBER_IG_FIELDS, member_built["rows"])
    files[MEMBER_IG_FILE] = member_text
    member_summary = {
        "file": MEMBER_IG_FILE,
        "rows": len(member_built["rows"]),
        "sha256": _sha256_text(member_text),
        "membersConsidered": member_built["members"],
        "excluded": member_built["excluded"],
    }
    targets_summary[MEMBER_IG_FILE.split(".")[0]] = {
        "file": MEMBER_IG_FILE,
        "rows": member_summary["rows"],
        "sha256": member_summary["sha256"],
    }
    summary = {
        "generator": "scripts/export_sns_targets.py",
        "profilesPath": "data/idol_team_profiles.json",
        "profilesSha256": hashlib.sha256(profiles_bytes).hexdigest(),
        "profilesVersion": doc.get("version", 1) if isinstance(doc, dict) else 1,
        "totalTeams": built["totalTeams"],
        "canonicalTeams": built["canonicalTeams"],
        "excluded": built["excluded"],
        "links": built["links"],
        "memberInstagramTargets": member_summary,
        "targets": targets_summary,
    }
    files[SUMMARY_FILE] = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    return files, summary


def diff_outputs(out_dir: str, files: dict[str, str]) -> list[str]:
    """disk 의 현재 파일과 달라진 파일명 목록(없는 파일 포함)."""
    changed = []
    for name, text in files.items():
        path = os.path.join(out_dir, name)
        old = None
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", newline="") as fh:
                old = fh.read()
        if old != text:
            changed.append(name)
    return sorted(changed)


def write_outputs(out_dir: str, files: dict[str, str]) -> list[str]:
    """바뀐 파일만 기록한다(같은 내용이면 손대지 않음 → mtime·diff 0)."""
    os.makedirs(out_dir, exist_ok=True)
    changed = diff_outputs(out_dir, files)
    for name in changed:
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(files[name])
    return changed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 SNS 대상 목록 자동 갱신(0크레딧)")
    ap.add_argument("--profiles", default=PROFILES_PATH, help="idol_team_profiles.json 경로")
    ap.add_argument("--followers", default=FOLLOWERS_PATH, help="idol_member_followers.json 경로")
    ap.add_argument("--out-dir", default=OUT_DIR, help="출력 폴더(data/targets)")
    ap.add_argument("--check", action="store_true",
                    help="파일을 쓰지 않고, 달라진 파일이 있으면 exit 1")
    args = ap.parse_args(argv)

    with open(args.profiles, "rb") as fh:
        raw = fh.read()
    followers_raw = None
    if args.followers and os.path.exists(args.followers):
        with open(args.followers, "rb") as fh:
            followers_raw = fh.read()
    files, summary = generate(raw, followers_raw)

    if args.check:
        changed = diff_outputs(args.out_dir, files)
        print(json.dumps({"changed": changed, "profilesSha256": summary["profilesSha256"],
                          "canonicalTeams": summary["canonicalTeams"],
                          "targets": {k: v["rows"] for k, v in summary["targets"].items()},
                          "memberInstagramTargets": summary["memberInstagramTargets"]["rows"]},
                         ensure_ascii=False))
        return 1 if changed else 0

    changed = write_outputs(args.out_dir, files)
    print(json.dumps({
        "changed": changed,
        "profilesSha256": summary["profilesSha256"],
        "totalTeams": summary["totalTeams"],
        "canonicalTeams": summary["canonicalTeams"],
        "excluded": summary["excluded"],
        "links": summary["links"],
        "targets": {k: v["rows"] for k, v in summary["targets"].items()},
        "memberInstagramTargets": summary["memberInstagramTargets"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
