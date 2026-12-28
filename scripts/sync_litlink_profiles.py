#!/usr/bin/env python3
"""오시스테 팀 공식 lit.link·linktr.ee 공개 페이지 파싱으로 빈 칸만 보강 (토큰 0·표준 Python).

목적
----
- `data/idol_team_profiles.json` 팀 중 `links`·`evidence`·`data/team_social.json` 에
  lit.link / linktr.ee 가 있는 팀(evidence 에만 있어 links 미연결인 A0 포함)의 공개 페이지를
  파싱해 **비어 있는 칸만** 채운다:
  · `links.link` (lit.link/linktr.ee 정규 URL — 미연결이면)
  · `links.x` · `links.instagram` · `links.youtube` · `links.tiktok` (snsIconLinks·카드)
  · `links.official` (公式サイト·OFFICIAL SITE·ホームページ 라벨 카드 — 회사·프로덕션 제외)
  · `members`·`membersKo`·`memberProfiles` (MEMBER 머리글 섹션·이름+@handle 텍스트 카드; 빈 팀만)
  · 기존 memberProfiles 의 빈 xUrl·instagramUrl·tiktokUrl (이름이 정확히 같을 때만)
- **기존 값은 절대 덮어쓰지 않는다**(다른 값이면 conflicts 로만 기록). 추측·생성 없음.

규칙
----
- 출처: 팀이 이미 연결한 lit.link/linktr.ee 공개 페이지만. `liveidol.blog`·`idol-report.com` 금지(T-388).
- 동일성: og:title 이 팀명과 맞거나, 기존 공식 SNS 핸들/채널이 페이지와 겹칠 때만 반영.
- 점거·죽은 12개 X 핸들(REMOVED_X_HANDLES)은 어떤 경로로도 다시 넣지 않는다.
- 상태: `data/litlink_sync_state.json` (checkedAt·results). 최근 확인한 팀은 retry-days 동안 건너뛴다.
- 결과는 프로필(`data/idol_team_profiles.json`)과 팀 DB(`data/idol_teams.json`)에 함께 반영한다
  (사이트가 읽는 것은 idol_teams.json 이고, 다음 동기화 때 프로필에서 다시 만들어진다).

사용
----
  python3 scripts/sync_litlink_profiles.py                    # 확인만(쓰기 없음)
  python3 scripts/sync_litlink_profiles.py --apply --limit 80
  python3 scripts/sync_litlink_profiles.py --apply --only "MYUZAI,推さめなら推させてみようホトトギス"
  python3 scripts/sync_litlink_profiles.py --summary
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import litlink_parse as lp  # noqa: E402
import connect_litlink_links as cl  # noqa: E402

try:
    from idol_ja_ko import ja_to_ko, has_ja  # type: ignore
except Exception:  # noqa: BLE001 - 없으면 membersKo 를 만들지 않는다
    ja_to_ko = None
    has_ja = None

PROFILES = ROOT / "data" / "idol_team_profiles.json"
TEAMS = ROOT / "data" / "idol_teams.json"
SOCIAL = ROOT / "data" / "team_social.json"
STATE = ROOT / "data" / "litlink_sync_state.json"

STATE_NOTE = (
    "오시스테 팀 공식 lit.link·linktr.ee 파싱 상태(sync_litlink_profiles.py). "
    "checkedAt=마지막 확인 시각(기본 14일 후 재확인), results=팀별 결과(status·reason·url·added·conflicts·membersAdded). "
    "A0(evidence 에만 lit.link)도 여기에 기록한다."
)
RETRY_DAYS = 14
FILL_KEYS = ("x", "instagram", "youtube", "tiktok")

_LITLINK_URL_RE = re.compile(r"https?://(?:www\.)?(?:lit\.link|linktr\.ee)/[^\s\"'<>)\]]+", re.I)
_LITLINK_SLUG_RE = re.compile(r"(?:lit\.link|linktr\.ee)\s*[\(/]\s*(?:[a-z]{2}/)?([A-Za-z0-9_.\-]{2,60})", re.I)
_CANONICAL_RE = re.compile(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', re.I)


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def iso_ts(value) -> float:
    if not value:
        return 0.0
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except Exception:  # noqa: BLE001
        return 0.0


# --------------------------------------------------------------------------- 대상
def extract_profile_url_from_evidence(evidence: str) -> str:
    """evidence 문자열에서 lit.link/linktr.ee URL(또는 슬러그)을 꺼내 후보 URL 로 정규화. 없으면 ''."""
    ev = evidence or ""
    m = _LITLINK_URL_RE.search(ev)
    if m:
        return _https(m.group(0).rstrip("/.,;)]"))
    m = _LITLINK_SLUG_RE.search(ev)
    if not m:
        return ""
    host = "linktr.ee" if "linktr.ee" in ev.lower() else "lit.link"
    return f"https://{host}/{m.group(1)}"


def _https(url: str) -> str:
    """lit.link/linktr.ee 후보 URL 을 https 로 정규화(프로필 links 는 https 만 허용)."""
    u = str(url or "").strip()
    if u.startswith("http://") and lp.is_profile_link_url(u):
        return "https://" + u[len("http://"):]
    return u


def links_profile_url(links: dict | None) -> str:
    """links 안의 lit.link/linktr.ee URL(어느 키든). 없으면 ''."""
    for v in (links or {}).values():
        if isinstance(v, str) and lp.is_profile_link_url(v.strip()):
            return v.strip()
    return ""


def social_profile_url(entry) -> str:
    """team_social 레코드 안의 lit.link/linktr.ee URL(문자열 필드 중). 없으면 ''."""
    if isinstance(entry, dict):
        for v in entry.values():
            if isinstance(v, str) and lp.is_profile_link_url(v.strip()):
                return v.strip()
    return ""


def missing_fields(profile: dict) -> list[str]:
    """파서가 채울 수 있는 빈 칸 목록. 비어 있으면 '할 일 없음'."""
    lk = profile.get("links") or {}
    miss = [k for k in FILL_KEYS if not (lk.get(k) or "").strip()]
    if not ((lk.get("official") or "").strip() or (lk.get("site") or "").strip()):
        miss.append("official")
    if not profile.get("members"):
        miss.append("members")
    elif not profile.get("memberProfiles"):
        miss.append("memberProfiles")
    if not links_profile_url(lk) and extract_profile_url_from_evidence(profile.get("evidence") or ""):
        miss.append("link")
    return miss


def collect_targets(profiles_doc: dict, social_doc: dict | None = None,
                    teams_doc: dict | None = None) -> list[dict]:
    """lit.link·linktr.ee 후보 팀 목록(우선순위 정렬).

    우선순위: A0(evidence 에만 lit.link → links 미연결) → 멤버 빈 프로필 → 그 외(공연 수 많은 순).
    """
    social_teams = (social_doc or {}).get("teams") or {}
    event_counts = {lp.norm_name(t.get("name") or ""): int(t.get("eventCount") or 0)
                    for t in ((teams_doc or {}).get("teams") or [])}
    out = []
    for p in (profiles_doc.get("teams") or []):
        if not isinstance(p, dict) or not p.get("name"):
            continue
        key = lp.norm_name(p["name"])
        url = links_profile_url(p.get("links"))
        source = "links" if url else ""
        if not url:
            s_entry = social_teams.get(key)
            url = social_profile_url(s_entry)
            if url:
                source = "team_social"
        if not url:
            url = extract_profile_url_from_evidence(p.get("evidence") or "")
            if url:
                source = "evidence"
        url = _https(url)
        if not url or lp.is_forbidden_url(url):
            continue
        out.append({"name": p["name"], "teamKey": key, "url": url, "source": source,
                    "missing": missing_fields(p), "eventCount": event_counts.get(key, 0),
                    "profile": p})
    out.sort(key=lambda t: (0 if t["source"] == "evidence" else 1,
                            0 if "members" in t["missing"] else 1,
                            -t["eventCount"], t["name"]))
    return out


# --------------------------------------------------------------------------- 채울 값 계산
def compute_fills(profile: dict, parsed: dict, canonical: str):
    """빈 칸만 채울 값 계산. 반환 (new_links, added, conflicts, members_info).

    - 기존 값은 절대 덮어쓰지 않는다(다른 값이면 conflicts 로만).
    - 새 값이 하나도 없으면 new_links 는 None.
    """
    existing = profile.get("links") if isinstance(profile.get("links"), dict) else {}
    links = dict(existing)
    added: dict[str, str] = {}
    conflicts: list[dict] = []

    # 1) lit.link/linktr.ee 정규 URL — 아직 프로필 링크가 없을 때만
    if canonical and not links_profile_url(links):
        cur = (links.get("link") or "").strip()
        if not cur:
            links["link"] = canonical
            added["link"] = canonical
        elif lp.norm_name(cur) != lp.norm_name(canonical):
            conflicts.append({"key": "link", "existing": cur, "page": canonical})

    # 2) 공식 SNS — 페이지 SNS 중 비어 있는 키만
    for kind in FILL_KEYS:
        u = ((parsed.get("sns") or {}).get(kind) or "").strip()
        if not u or lp.is_forbidden_url(u):
            continue
        if kind == "x" and lp.is_removed_handle(lp.x_handle_from_url(u)):
            continue
        cur = (links.get(kind) or "").strip()
        if not cur:
            links[kind] = u
            added[kind] = u
        elif lp.norm_name(cur) != lp.norm_name(u):
            conflicts.append({"key": kind, "existing": cur, "page": u})

    # 3) 공식 사이트 — official·site 둘 다 비었을 때만
    if not ((existing.get("official") or "").strip() or (existing.get("site") or "").strip()):
        site = lp.extract_official_site(parsed)
        # 프로필 links 는 https:// 만 허용(test_idol_team_cards) — http 전용 사이트는 넣지 않는다
        if site.startswith("https://") and not lp.is_forbidden_url(site) and site not in links.values():
            links["official"] = site
            added["official"] = site

    # 4) 멤버 — members 가 빈 팀만 새로 채우고, 이미 있으면 빈 멤버 SNS 만 이름 정확 일치 시
    minfo = {"added": [], "newMembers": None, "newMembersKo": None,
             "newMemberProfiles": None, "filledMemberFields": 0}
    ext = lp.extract_members(parsed)
    if ext:
        cur_members = profile.get("members") or []
        cur_mp = profile.get("memberProfiles") or []
        if not cur_members and len(ext) >= 2:
            names = [m["name"] for m in ext]
            mps = []
            for m in ext:
                item = {"name": m["name"]}
                for fld in ("xUrl", "instagramUrl", "tiktokUrl"):
                    if m.get(fld):
                        item[fld] = m[fld]
                mps.append(item)
            minfo["newMembers"] = names
            minfo["newMemberProfiles"] = mps
            if ja_to_ko is not None and has_ja is not None and any(has_ja(n) for n in names):
                minfo["newMembersKo"] = [ja_to_ko(n) for n in names]
            else:
                minfo["newMembersKo"] = list(names)
        elif cur_members and cur_mp:
            by_name = {lp.norm_name(m.get("name") or ""): m for m in ext}
            new_mp = [dict(x) for x in cur_mp]
            filled = 0
            for mp in new_mp:
                src = by_name.get(lp.norm_name(mp.get("name") or ""))
                if not src:
                    continue
                for fld in ("xUrl", "instagramUrl", "tiktokUrl"):
                    if not (mp.get(fld) or "").strip() and src.get(fld):
                        mp[fld] = src[fld]
                        filled += 1
            if filled:
                minfo["filledMemberFields"] = filled
                minfo["newMemberProfiles"] = new_mp

    new_links = links if added else None
    return new_links, added, conflicts, minfo


# --------------------------------------------------------------------------- 적용
def apply_changes(profile: dict, team_row: dict | None, fills: dict) -> bool:
    """profile(·team_row)에 빈 칸만 반영. 기존 비어 있지 않은 값이 바뀔 일이 있으면 AssertionError."""
    changed = False
    added = fills.get("added") or {}
    if added:
        old = profile.get("links") if isinstance(profile.get("links"), dict) else {}
        merged = dict(old)
        for k, v in added.items():
            cur = (merged.get(k) or "").strip()
            if cur and cur != v:
                raise AssertionError(f"기존 links.{k} 덮어쓰기 차단: {cur!r} -> {v!r}")
            if not cur:
                merged[k] = v
        for k, v in old.items():
            if v and merged.get(k) != v:
                raise AssertionError(f"기존 links.{k} 덮어쓰기 차단: {v!r} -> {merged.get(k)!r}")
        profile["links"] = merged
        if team_row is not None:
            old_t = team_row.get("links") if isinstance(team_row.get("links"), dict) else {}
            merged_t = dict(old_t)
            for k, v in added.items():
                if not (merged_t.get(k) or "").strip():
                    merged_t[k] = v
            team_row["links"] = merged_t
        changed = True

    if fills.get("newMembers"):
        if profile.get("members"):
            raise AssertionError("members 가 이미 있는데 새로 채우려 함")
        profile["members"] = list(fills["newMembers"])
        profile["memberProfiles"] = [dict(m) for m in fills["newMemberProfiles"]]
        if fills.get("newMembersKo"):
            profile["membersKo"] = list(fills["newMembersKo"])
        if team_row is not None:
            team_row["members"] = list(fills["newMembers"])
            team_row["memberProfiles"] = [dict(m) for m in fills["newMemberProfiles"]]
            if fills.get("newMembersKo"):
                team_row["membersKo"] = list(fills["newMembersKo"])
        changed = True

    if fills.get("filledMemberFields") and fills.get("newMemberProfiles"):
        profile["memberProfiles"] = fills["newMemberProfiles"]
        if team_row is not None and team_row.get("memberProfiles"):
            by_name = {lp.norm_name(m.get("name") or ""): m for m in fills["newMemberProfiles"]}
            t_mp = []
            for m in team_row["memberProfiles"]:
                src = by_name.get(lp.norm_name(m.get("name") or ""))
                mm = dict(m)
                if src:
                    for fld in ("xUrl", "instagramUrl", "tiktokUrl"):
                        if not (mm.get(fld) or "").strip() and src.get(fld):
                            mm[fld] = src[fld]
                t_mp.append(mm)
            team_row["memberProfiles"] = t_mp
        changed = True
    return changed


# --------------------------------------------------------------------------- 상태
def load_state(path) -> dict:
    p = Path(path)
    if p.exists():
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                doc.setdefault("schema", 1)
                doc.setdefault("note", STATE_NOTE)
                doc.setdefault("checkedAt", {})
                doc.setdefault("results", {})
                return doc
        except Exception:  # noqa: BLE001
            pass
    return {"schema": 1, "note": STATE_NOTE, "updatedAt": None, "checkedAt": {}, "results": {}}


def save_state(path, state: dict) -> None:
    p = Path(path)
    state["schema"] = 1
    state["note"] = STATE_NOTE
    state["updatedAt"] = now_iso()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def summarize(state: dict, targets: list[dict]) -> dict:
    results = state.get("results") or {}
    by_status: dict[str, int] = {}
    for t in targets:
        r = results.get(t["teamKey"]) or {}
        st = r.get("status") or "unchecked"
        by_status[st] = by_status.get(st, 0) + 1
    return {"targets": len(targets), "byStatus": by_status,
            "checked": sum(1 for t in targets if (state.get("checkedAt") or {}).get(t["teamKey"]))}


# --------------------------------------------------------------------------- 처리
def canonical_profile_url(html: str, fallback: str) -> str:
    m = _CANONICAL_RE.search(html or "")
    u = m.group(1).strip() if m else ""
    if u and lp.is_profile_link_url(u):
        return u.rstrip("/")
    return (fallback or "").strip().rstrip("/")


def process_team(profile: dict, url: str, sleep: float = 1.0) -> dict:
    """팀 1개: 페이지 GET → 파싱 → 동일성 확인 → 빈 칸 계산."""
    name = profile.get("name") or ""
    res = {"name": name, "url": url, "status": "skipped", "reason": None,
           "pageTitle": None, "canonical": None, "identity": None,
           "added": {}, "conflicts": [], "newLinks": None,
           "newMembers": None, "newMembersKo": None, "newMemberProfiles": None,
           "filledMemberFields": 0}
    if not url or lp.is_forbidden_url(url):
        res["reason"] = "forbidden_or_missing_url"
        return res
    try:
        st, html, final_url = cl.http_get(url, timeout=30, retries=4, sleep=sleep)
    except urllib.error.HTTPError as e:
        res["status"] = "error"
        res["reason"] = f"http_{e.code}"
        return res
    except Exception as e:  # noqa: BLE001
        res["status"] = "error"
        res["reason"] = f"fetch_error_{type(e).__name__}"
        return res
    time.sleep(sleep)
    parsed = lp.parse_profile_page(url, html)
    canon = canonical_profile_url(html, final_url or url)
    res["pageTitle"] = parsed.get("title")
    res["canonical"] = canon
    ok = lp.identity_matches(name, profile.get("links"), parsed)
    res["identity"] = ok
    if not ok:
        res["status"] = "unverified"
        res["reason"] = "identity_mismatch"
        return res
    new_links, added, conflicts, minfo = compute_fills(profile, parsed, canon)
    res["added"] = added
    res["conflicts"] = conflicts
    res["newLinks"] = new_links
    res["newMembers"] = minfo.get("newMembers")
    res["newMembersKo"] = minfo.get("newMembersKo")
    res["newMemberProfiles"] = minfo.get("newMemberProfiles")
    res["filledMemberFields"] = minfo.get("filledMemberFields") or 0
    res["status"] = "ok" if (added or minfo.get("newMembers") or minfo.get("filledMemberFields")) else "no_change"
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default=str(PROFILES))
    ap.add_argument("--teams", default=str(TEAMS))
    ap.add_argument("--social", default=str(SOCIAL))
    ap.add_argument("--state", default=str(STATE))
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 처리할 최대 팀 수(0=무제한)")
    ap.add_argument("--time-budget", type=float, default=900.0, help="이번 실행 시간 예산(초)")
    ap.add_argument("--sleep", type=float, default=1.0, help="요청 사이 딜레이(초)")
    ap.add_argument("--only", default="", help="쉼표 구분 teamKey 또는 팀명")
    ap.add_argument("--force", action="store_true", help="최근 확인(빈 칸 없음 포함) 팀도 다시 확인")
    ap.add_argument("--retry-days", type=float, default=RETRY_DAYS)
    ap.add_argument("--apply", action="store_true", help="결과를 프로필·팀 DB·상태 파일에 반영")
    ap.add_argument("--report", default="", help="결과 JSON 저장 경로(선택)")
    ap.add_argument("--summary", action="store_true", help="상태 요약만 출력")
    args = ap.parse_args(argv)

    profiles_path = Path(args.profiles)
    teams_path = Path(args.teams)
    social_path = Path(args.social)
    prof_doc = json.loads(profiles_path.read_text(encoding="utf-8"))
    teams_doc = json.loads(teams_path.read_text(encoding="utf-8")) if teams_path.exists() else {"teams": []}
    social_doc = json.loads(social_path.read_text(encoding="utf-8")) if social_path.exists() else {}
    state = load_state(args.state)

    targets = collect_targets(prof_doc, social_doc, teams_doc)
    if args.summary:
        print(json.dumps(summarize(state, targets), ensure_ascii=False))
        return 0

    only = {lp.norm_name(x.strip()) for x in args.only.split(",") if x.strip()}
    if only:
        targets = [t for t in targets if t["teamKey"] in only]

    checked = state.get("checkedAt") or {}
    cutoff = time.time() - args.retry_days * 86400
    todo = []
    for t in targets:
        if only or args.force:
            todo.append(t)
            continue
        if not t["missing"] and not args.force:
            continue  # 채울 빈 칸이 없으면 다시 확인하지 않는다
        ts = iso_ts(checked.get(t["teamKey"]))
        if ts and ts > cutoff:
            continue
        todo.append(t)

    team_rows = {lp.norm_name(t.get("name") or ""): t for t in (teams_doc.get("teams") or [])}

    started = time.time()
    done = 0
    results = []
    changed_any = False
    for t in todo:
        if args.limit and done >= args.limit:
            break
        if time.time() - started > args.time_budget:
            break
        profile = t["profile"]
        try:
            r = process_team(profile, t["url"], sleep=args.sleep)
        except Exception as e:  # noqa: BLE001 - 한 팀 실패로 전체를 멈추지 않는다
            r = {"name": t["name"], "url": t["url"], "status": "error",
                 "reason": f"exception_{type(e).__name__}", "added": {}, "conflicts": []}
        r["teamKey"] = t["teamKey"]
        r["source"] = t["source"]
        r["checkedAt"] = now_iso()

        if args.apply:
            changed_any = apply_changes(profile, team_rows.get(t["teamKey"]), r) or changed_any
            state.setdefault("checkedAt", {})[t["teamKey"]] = r["checkedAt"]
            state.setdefault("results", {})[t["teamKey"]] = {
                "status": r.get("status"), "reason": r.get("reason"), "url": t["url"],
                "pageTitle": r.get("pageTitle"), "identity": r.get("identity"),
                "added": r.get("added") or {}, "conflicts": r.get("conflicts") or [],
                "membersAdded": len(r.get("newMembers") or []),
                "filledMemberFields": r.get("filledMemberFields") or 0,
                "checkedAt": r["checkedAt"],
            }
            save_state(args.state, state)
        results.append(r)
        done += 1
        print(f"[{done}] {t['name']} -> {r.get('status')} {r.get('reason') or ''} "
              f"added={json.dumps(r.get('added') or {}, ensure_ascii=False)} "
              f"members+={len(r.get('newMembers') or [])} mfields={r.get('filledMemberFields') or 0} "
              f"conflicts={len(r.get('conflicts') or [])}", flush=True)

    if args.apply and changed_any:
        profiles_path.write_text(cl.dump_profiles_doc(prof_doc), encoding="utf-8")
        teams_path.write_text(json.dumps(teams_doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("[applied] wrote", profiles_path.name, "+", teams_path.name, "at", now_iso(), flush=True)

    out = {"at": now_iso(), "processed": done, "applied": bool(args.apply),
           "changed": changed_any, "results": results}
    if args.report:
        Path(args.report).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"processed": done, "changed": changed_any,
                      "ok": sum(1 for r in results if r.get("status") == "ok"),
                      "unverified": sum(1 for r in results if r.get("status") == "unverified"),
                      "errors": sum(1 for r in results if r.get("status") == "error"),
                      "no_change": sum(1 for r in results if r.get("status") == "no_change"),
                      **summarize(state, targets)}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
