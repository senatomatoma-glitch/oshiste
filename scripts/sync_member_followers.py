#!/usr/bin/env python3
"""오시스테 멤버·그룹 X 팔로워 랭킹 데이터 빌더 — data/idol_member_followers.json

수집 담당(AI 팀원)이 워크스페이스 `oshiste-followers/result_<담당>.json` 에 남긴
[{handle, followers, name?, team?, checkedAt?}] 결과 파일을 읽어
`data/idol_member_followers.json` 한 파일로 합친다.
`ranking.html` 은 이 JSON 하나만 읽어 멤버 랭킹 · 그룹 합계 랭킹을 그린다.

사용 예:
    python3 scripts/sync_member_followers.py --results /workspace/oshiste-followers
    python3 scripts/sync_member_followers.py --results result_a.json result_b.json
    python3 scripts/sync_member_followers.py --sample   # UI 목업용 샘플(27명) — 실제 수치 아님

규칙
- 결과의 handle(@ 제거·소문자)을 data/idol_team_profiles.json 의 멤버 xUrl handle 과 맞춘다.
- handle 이 없거나 안 맞으면 team + (name 또는 nameKo) 정확 일치로만 맞춘다(추측 매칭 금지).
- 같은 handle 결과가 여러 번이면 checkedAt 이 가장 늦은 값을 쓴다.
- followers 가 숫자가 아니거나 0 미만이면 지어내지 않고 버린다(미수집으로 둔다).
- 그룹 합계(followersSum)는 **팔로워 수가 확인된 멤버만 더한 값**이고,
  countedMembers < memberCount 이면 partial=true(화면에 `일부 집계` 표시)로 남긴다.
- 공식 X 팔로워(officialXFollowers)는 수집 결과에 있을 때만 넣고, 없으면 null.
- 실제 수집 결과가 반영되면(비샘플) ranking.html 의 robots 메타를 index,follow 로 바꾼다.

표준 라이브러리만 쓴다. 네트워크 요청 없음.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata
from urllib.parse import urlparse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_PATH = os.path.join(BASE, "data", "idol_team_profiles.json")
TEAM_SOCIAL_PATH = os.path.join(BASE, "data", "team_social.json")
OUT_PATH = os.path.join(BASE, "data", "idol_member_followers.json")
RANKING_HTML = os.path.join(BASE, "ranking.html")

JST = datetime.timezone(datetime.timedelta(hours=9))

SAMPLE_NOTE = "샘플 데이터 — 수집 중"
REAL_NOTE = ("실제 수집값 — oshiste-followers/result_*.json 을 scripts/sync_member_followers.py 로 합친 값. "
             "X 팔로워 수는 수집 시점 기준이며 이후 달라질 수 있다.")

# UI 목업용 샘플 구성: (팀명, 뽑을 멤버 수, 팔로워 하한, 상한)
# 앞 팀들은 전원 집계(full), 뒤 팀들은 일부만 집계(partial)해 두 표시 규칙을 모두 보여 준다.
SAMPLE_PLAN = (
    ("AKB48", 3, 60000, 420000),
    ("=LOVE", 4, 30000, 320000),
    ("≒JOY", 3, 20000, 160000),
    ("異次元ポケットドール", 3, 8000, 95000),
    ("可憐なアイボリー", 3, 9000, 88000),
    ("ウメコマチ", 2, 2000, 32000),
    ("AZ-ON", 5, 1200, 26000),       # 전원(5/5) — 전체 집계 예시
    ("GRINOAH", 4, 800, 16000),      # 전원(4/4) — 전체 집계 예시
)

HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,30}$")
X_HOSTS = ("x.com", "twitter.com", "www.x.com", "www.twitter.com", "mobile.twitter.com")


# --------------------------------------------------------------------------- 유틸

def norm_name(value: str) -> str:
    """팀 키 — sync_idol_stay._norm_name 과 같은 규칙(NFKC 소문자, 문자·숫자만)."""
    s = unicodedata.normalize("NFKC", value or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def norm_handle(value: str) -> str:
    """'@Name' · 'https://x.com/Name' · 'x.com/Name/' → 'name'."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if "://" in raw or raw.lower().startswith(("x.com/", "twitter.com/", "www.x.com/")):
        url = raw if "://" in raw else "https://" + raw
        try:
            parsed = urlparse(url)
            host = (parsed.hostname or "").lower()
            if host in X_HOSTS:
                path = (parsed.path or "").strip("/").split("/")
                if path and path[0] and path[0].lower() not in ("i", "intent", "search", "home", "share"):
                    return path[0].lstrip("@").lower()
        except ValueError:
            return ""
        return ""
    return raw.lstrip("@").strip().lower()


def is_handle(handle: str) -> bool:
    return bool(HANDLE_RE.match(handle or ""))


def parse_followers(value):
    """숫자 · '12,345' · '12.3万' · '1.2万' → int. 못 읽으면 None(지어내지 않는다)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            n = int(value)
        except (ValueError, OverflowError):
            return None
        return n if n >= 0 else None
    s = str(value or "").strip().replace(",", "").replace(" ", "")
    if not s:
        return None
    mult = 1
    if s.endswith("万") or s.endswith("萬"):
        mult, s = 10000, s[:-1]
    elif s.endswith("만"):
        mult, s = 10000, s[:-1]
    elif s.endswith("K") or s.endswith("k"):
        mult, s = 1000, s[:-1]
    elif s.endswith("M") or s.endswith("m"):
        mult, s = 1000000, s[:-1]
    try:
        n = int(round(float(s) * mult))
    except ValueError:
        return None
    return n if n >= 0 else None


def valid_x_url(url: str) -> str:
    s = str(url or "").strip()
    if not s:
        return ""
    try:
        parsed = urlparse(s)
    except ValueError:
        return ""
    if parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in X_HOSTS:
        return s
    return ""


def today_jst(now: datetime.datetime) -> str:
    return now.astimezone(JST).date().isoformat()


# --------------------------------------------------------------------------- 프로필

def load_json(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def index_profiles(profiles_doc: dict):
    """(members, by_handle, teams) — 멤버 프로필 레코드와 팀별 전체 인원."""
    teams = []
    members = []
    by_handle = {}
    for t in (profiles_doc or {}).get("teams") or []:
        if not isinstance(t, dict) or not t.get("name"):
            continue
        name = str(t["name"]).strip()
        team_key = norm_name(name)
        links = t.get("links") if isinstance(t.get("links"), dict) else {}
        profiles = [m for m in (t.get("memberProfiles") or []) if isinstance(m, dict) and m.get("name")]
        stated = t.get("memberCount")
        total = 0
        if isinstance(stated, int) and stated > 0:
            total = stated
        if isinstance(t.get("members"), list):
            total = max(total, len(t["members"]))
        total = max(total, len(profiles))
        team = {
            "name": name,
            "teamKey": team_key,
            "photo": str(t.get("photo") or ""),
            "memberCount": total,
            "officialX": valid_x_url(links.get("x") or ""),
        }
        teams.append(team)
        for m in profiles:
            x_url = valid_x_url(m.get("xUrl") or "")
            handle = norm_handle(x_url)
            rec = {
                "name": str(m.get("name") or "").strip(),
                "nameKo": str(m.get("nameKo") or "").strip(),
                "team": name,
                "teamKey": team_key,
                "xUrl": x_url,
                "handle": handle if is_handle(handle) else "",
                "photo": str(m.get("photo") or ""),
            }
            members.append(rec)
            if rec["handle"]:
                by_handle.setdefault(rec["handle"], []).append(rec)
    return members, by_handle, teams


def pick_member(candidates, handle, entry):
    """같은 handle 이 여러 멤버 프로필에 걸릴 때 team·name 으로 좁힌다(추측 확장 금지)."""
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    team = norm_name(entry.get("team") or "")
    name = str(entry.get("name") or "").strip()
    if team:
        by_team = [c for c in candidates if c["teamKey"] == team or norm_name(c["team"]) == team]
        if len(by_team) == 1:
            return by_team[0]
        if by_team:
            candidates = by_team
    if name:
        by_name = [c for c in candidates if name in (c["name"], c["nameKo"])]
        if by_name:
            return by_name[0]
    return candidates[0]


def match_result(entry: dict, members: list, by_handle: dict):
    """결과 1건 → 프로필 멤버 레코드 또는 None."""
    if not isinstance(entry, dict):
        return None
    handle = norm_handle(entry.get("handle") or entry.get("xUrl") or entry.get("url") or "")
    if handle and is_handle(handle) and handle in by_handle:
        return pick_member(by_handle[handle], handle, entry)
    team = str(entry.get("team") or "").strip()
    name = str(entry.get("name") or "").strip()
    if not (team and name):
        return None
    tkey = norm_name(team)
    hits = [m for m in members if (m["teamKey"] == tkey or norm_name(m["team"]) == tkey) and name in (m["name"], m["nameKo"])]
    if len(hits) == 1:
        return hits[0]
    return None


def collect_result_files(inputs) -> list:
    """디렉터리·파일·glob 문자열 목록 → 결과 JSON 문서 목록."""
    docs = []
    for item in inputs or ():
        path = str(item)
        if os.path.isdir(path):
            files = sorted(glob.glob(os.path.join(path, "result_*.json")))
        elif any(ch in path for ch in "*?["):
            files = sorted(glob.glob(path))
        else:
            files = [path] if os.path.exists(path) else []
        for f in files:
            doc = load_json(f)
            if doc is None:
                print("FOLLOWERS skip unreadable result: %s" % f, file=sys.stderr)
                continue
            if isinstance(doc, dict):
                doc = doc.get("results") or doc.get("members") or []
            if isinstance(doc, list):
                docs.extend(doc)
    return docs


# --------------------------------------------------------------------------- 빌더

def build_document(profiles_doc: dict, team_social_doc: dict, results: list,
                   checked_at: str, now: datetime.datetime,
                   is_sample: bool = False) -> tuple:
    """(document, stats). results: [{handle, followers, name?, team?, checkedAt?}, ...]"""
    members_prof, by_handle, teams_prof = index_profiles(profiles_doc)
    social = (team_social_doc or {}).get("teams") if isinstance(team_social_doc, dict) else {}
    if not isinstance(social, dict):
        social = {}

    # 결과 정리 — handle 키 기준으로 checkedAt 이 가장 늦은 값만 남긴다.
    cleaned = {}
    stats = {"raw": len(results or []), "invalid": 0, "unmatched": 0, "duplicates": 0, "matched": 0}
    for entry in results or []:
        if not isinstance(entry, dict):
            stats["invalid"] += 1
            continue
        followers = parse_followers(entry.get("followers"))
        if followers is None:
            stats["invalid"] += 1
            continue
        handle = norm_handle(entry.get("handle") or entry.get("xUrl") or entry.get("url") or "")
        member = match_result(entry, members_prof, by_handle)
        if member is None:
            stats["unmatched"] += 1
            continue
        key = member["handle"] or ("%s|%s" % (member["teamKey"], member["name"]))
        c_at = str(entry.get("checkedAt") or "").strip()
        prev = cleaned.get(key)
        if prev and prev["checkedAt"] >= c_at:
            stats["duplicates"] += 1
            continue
        if prev:
            stats["duplicates"] += 1
        cleaned[key] = {
            "member": member,
            "followers": followers,
            "checkedAt": c_at,
            "handle": handle if is_handle(handle) else member["handle"],
        }

    # 멤버 목록 (팔로워 내림차순 → 동률이면 핸들·팀명·이름)
    rows = list(cleaned.values())
    rows.sort(key=lambda r: (-r["followers"], r["member"]["handle"], r["member"]["teamKey"], r["member"]["name"]))
    out_members = []
    for i, r in enumerate(rows, 1):
        m = r["member"]
        out_members.append({
            "rank": i,
            "name": m["name"],
            "nameKo": m["nameKo"],
            "team": m["team"],
            "teamKey": m["teamKey"],
            "handle": r["handle"],
            "xUrl": m["xUrl"] or ("https://x.com/" + r["handle"] if r["handle"] else ""),
            "followers": r["followers"],
            "photo": m["photo"],
            "checkedAt": r["checkedAt"] or checked_at,
        })
    stats["matched"] = len(out_members)

    # 팀 합계 — 팔로워가 확인된 멤버만 더하고, 덜 찼으면 partial=true
    sums = {}
    for r in rows:
        tk = r["member"]["teamKey"]
        bucket = sums.setdefault(tk, {"sum": 0, "counted": 0})
        bucket["sum"] += r["followers"]
        bucket["counted"] += 1
    out_teams = []
    for t in teams_prof:
        bucket = sums.get(t["teamKey"])
        if not bucket or not bucket["counted"]:
            continue
        soc = social.get(t["teamKey"]) if isinstance(social.get(t["teamKey"]), dict) else {}
        official_x = t["officialX"] or valid_x_url((soc or {}).get("x") or "")
        soc_followers = (soc or {}).get("xFollowers")
        out_teams.append({
            "name": t["name"],
            "teamKey": t["teamKey"],
            "photo": t["photo"],
            "followersSum": bucket["sum"],
            "memberCount": t["memberCount"],
            "countedMembers": bucket["counted"],
            "partial": bucket["counted"] < t["memberCount"],
            "officialX": official_x or None,
            "officialXFollowers": parse_followers(soc_followers) if soc_followers is not None else None,
        })
    out_teams.sort(key=lambda t: (-t["followersSum"], -t["countedMembers"], t["name"]))
    for i, t in enumerate(out_teams, 1):
        t["rank"] = i
    # 키 순서를 natural display order 로 정리
    out_teams = [{"rank": t["rank"], "name": t["name"], "teamKey": t["teamKey"], "photo": t["photo"],
                  "followersSum": t["followersSum"], "memberCount": t["memberCount"],
                  "countedMembers": t["countedMembers"], "partial": t["partial"],
                  "officialX": t["officialX"], "officialXFollowers": t["officialXFollowers"]} for t in out_teams]

    doc = {
        "schema": 1,
        "version": 1,
        "generatedAt": now.astimezone(JST).isoformat(timespec="seconds"),
        "checkedAt": checked_at,
        "isSample": bool(is_sample),
        "note": SAMPLE_NOTE if is_sample else REAL_NOTE,
        "counts": {
            "members": len(out_members),
            "teams": len(out_teams),
            "partialTeams": sum(1 for t in out_teams if t["partial"]),
            "fullTeams": sum(1 for t in out_teams if not t["partial"]),
        },
        "members": out_members,
        "teams": out_teams,
    }
    return doc, stats


def _sample_followers(handle: str, lo: int, hi: int) -> int:
    digest = hashlib.sha256(("oshiste-sample:" + handle.lower()).encode("utf-8")).hexdigest()
    span = max(1, hi - lo + 1)
    return lo + int(digest[:8], 16) % span


def build_sample_document(profiles_doc: dict, team_social_doc: dict,
                          checked_at: str, now: datetime.datetime) -> tuple:
    """UI 목업용 샘플 문서 — 실제 수집값이 아니다(isSample=true, note='샘플 데이터 — 수집 중')."""
    teams_by_name = {}
    for t in (profiles_doc or {}).get("teams") or []:
        if isinstance(t, dict) and t.get("name"):
            teams_by_name[str(t["name"])] = t
    results = []
    for team_name, take, lo, hi in SAMPLE_PLAN:
        t = teams_by_name.get(team_name)
        if not t:
            continue
        good = [m for m in (t.get("memberProfiles") or [])
                if m.get("name") and m.get("nameKo") and m.get("photo") and valid_x_url(m.get("xUrl") or "")]
        for m in good[:take]:
            handle = norm_handle(m.get("xUrl") or "")
            if not is_handle(handle):
                continue
            results.append({
                "handle": handle,
                "followers": _sample_followers(handle, lo, hi),
                "name": m["name"],
                "team": team_name,
                "checkedAt": checked_at,
            })
    return build_document(profiles_doc, team_social_doc, results, checked_at, now, is_sample=True)


# --------------------------------------------------------------------------- 출력

def promote_html(html_text: str, is_sample: bool) -> str:
    """샘플 동안 noindex,follow — 실제 데이터가 들어오면 index,follow 로 바꾼다."""
    if is_sample:
        return html_text
    return html_text.replace('<meta name="robots" content="noindex,follow">',
                             '<meta name="robots" content="index,follow">')


def write_if_changed(path: str, content: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            if fh.read() == content:
                return False
    except OSError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(content)
    os.replace(tmp, path)
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build data/idol_member_followers.json for ranking.html")
    ap.add_argument("--results", nargs="+", default=None,
                    help="oshiste-followers 디렉터리 · result_*.json · 파일 경로(여러 개 가능)")
    ap.add_argument("--profiles", default=PROFILES_PATH)
    ap.add_argument("--team-social", default=TEAM_SOCIAL_PATH)
    ap.add_argument("--out", default=OUT_PATH)
    ap.add_argument("--html", default=RANKING_HTML, help="robots 메타를 바꿀 ranking.html 경로")
    ap.add_argument("--checked-at", default=None, help="집계 시점 YYYY-MM-DD (기본: 오늘 JST)")
    ap.add_argument("--now", default=None, help="generatedAt 용 ISO 시각(테스트·재현용)")
    ap.add_argument("--sample", action="store_true", help="UI 목업용 샘플 데이터 생성(실제 수치 아님)")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 요약만 출력")
    args = ap.parse_args(argv)

    now = datetime.datetime.fromisoformat(args.now) if args.now else datetime.datetime.now(JST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=JST)
    checked_at = args.checked_at or today_jst(now)

    profiles_doc = load_json(args.profiles) or {}
    team_social_doc = load_json(args.team_social) or {}
    if not profiles_doc.get("teams"):
        print("FOLLOWERS error: no teams in %s" % args.profiles, file=sys.stderr)
        return 2

    if args.sample:
        doc, stats = build_sample_document(profiles_doc, team_social_doc, checked_at, now)
    else:
        if not args.results:
            print("FOLLOWERS error: --results 가 필요하다(--sample 로 목업 데이터만 만들 수 있다).", file=sys.stderr)
            return 2
        results = collect_result_files(args.results)
        if not results:
            print("FOLLOWERS error: 결과 레코드가 0건이다 — 기존 데이터·페이지를 덮어쓰지 않는다.", file=sys.stderr)
            return 2
        doc, stats = build_document(profiles_doc, team_social_doc, results, checked_at, now, is_sample=False)
        if doc["counts"]["members"] == 0:
            print("FOLLOWERS error: 매칭된 멤버가 0명이다 — 기존 데이터·페이지를 덮어쓰지 않는다.", file=sys.stderr)
            return 3

    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    changed = False
    html_changed = False
    if not args.dry_run:
        changed = write_if_changed(args.out, text)
        if args.html and os.path.exists(args.html):
            try:
                with open(args.html, encoding="utf-8") as fh:
                    old_html = fh.read()
                new_html = promote_html(old_html, doc["isSample"])
                if new_html != old_html:
                    html_changed = write_if_changed(args.html, new_html)
            except OSError:
                pass
    print("FOLLOWERS members=%d teams=%d partial=%d full=%d checkedAt=%s sample=%s changed=%s html_changed=%s raw=%d unmatched=%d invalid=%d dup=%d"
          % (doc["counts"]["members"], doc["counts"]["teams"], doc["counts"]["partialTeams"],
             doc["counts"]["fullTeams"], doc["checkedAt"], str(doc["isSample"]).lower(),
             "yes" if changed else "no", "yes" if html_changed else "no",
             stats["raw"], stats["unmatched"], stats["invalid"], stats["duplicates"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
