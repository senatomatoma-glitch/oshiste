#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""idol_member_sns → memberProfiles URL 자동 동기화 (2027-01-02 DB 교통정리 Phase 2 · 오늘 `란` 사고의 구조적 0건).

무엇을 하나
- `data/idol_member_sns.json` 에 실측 수치(Instagram·TikTok > 0)가 있는데 `data/idol_team_profiles.json`
  `teams[].memberProfiles` 에 그 플랫폼 URL 이 **빈 칸**인 멤버 → 레코드의 URL 을 그 빈 칸에 채운다.
  (예: W.ダブルヴィー らん(@w_ran__, TT 125,900) — memberProfiles 엔 xUrl 만 있고 tiktokUrl 이 없던 케이스)
- **이미 값이 있으면 절대 덮지 않는다.** 프로필 URL 과 레코드 URL 이 다르면 `conflicts[]` 로 리포트만.
- 표준 라이브러리만 · 네트워크 없음 · 결정적.

가드(하나라도 걸리면 스킵하고 skipped[] 에 이유를 남긴다)
- 팀 `hidePhotosAndMemberX` / `privacyNotice`(초등학생 보호) · 팀·멤버 `excludeFromRanking` / `excludeFromPromotion`
- K-POP(한글 팀명·별칭) · 비아이돌(`target_type` artist·character) 팀
- 핸들 ∈ `sync_idol_stay.REMOVED_HANDLES`(영구 제거 핸들)
- URL ∈ `data/sns_not_found.json` 의 member 확정 죽은 링크
- URL 형식 검증(IG `https://www.instagram.com/<handle>/` · TT `https://www.tiktok.com/@<uniqueId>`)
- `rec` 에 URL 은 있으나 수치가 null 인 행은 넣지 않는다(리포트 `nullValueUrls` 로만 센다)

멱등: 채운 뒤 다시 돌리면 `rows 0`.

CLI
  python3 scripts/member_sns_url_sync.py            # dry-run(기본) — 리포트만
  python3 scripts/member_sns_url_sync.py --apply    # 실제로 memberProfiles URL 빈 칸을 채움
  python3 scripts/member_sns_url_sync.py --json

호출: `sync_idol_stay.main()` 이 `oshiste_auto_merge` 직후·`build_teams_doc` 전에 `run(BASE, apply=True)`.
      환경변수 `OSHISTE_MEMBER_SNS_URL_SYNC=0` 으로 끈다(기본 1).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

SNS_JSON = os.path.join("data", "idol_member_sns.json")
PROFILES_JSON = os.path.join("data", "idol_team_profiles.json")
NOT_FOUND_JSON = os.path.join("data", "sns_not_found.json")
FOLLOWERS_JSON = os.path.join("data", "idol_member_followers.json")

# (플랫폼, memberProfiles 필드, 레코드 URL 필드)
PLATFORMS = (("instagram", "instagramUrl", "instagramUrl"), ("tiktok", "tiktokUrl", "tiktokUrl"))
IG_URL_RE = re.compile(r"^https://www\.instagram\.com/([A-Za-z0-9_.]{1,30})/?$")
TT_URL_RE = re.compile(r"^https://www\.tiktok\.com/@([A-Za-z0-9_.]{1,24})/?$")
X_URL_RE = re.compile(r"^https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{1,30})(?:[/?#]|$)", re.I)
_HANGUL_RE = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
NON_IDOL_TARGET_TYPES = ("artist", "character")


def handle_from_x_url(url) -> str:
    """team-card.js handleFromXUrl 과 같은 규칙 — X URL → 소문자 핸들(빈 값·예약어는 '')."""
    s = str(url or "").strip()
    if not s:
        return ""
    m = X_URL_RE.match(s)
    if not m:
        return ""
    h = m.group(1).lower()
    if h in ("i", "intent", "search", "home", "share"):
        return ""
    return h


def sns_url_key(url) -> str:
    """team-card.js snsUrlKey 와 같은 규칙 — 소문자 · scheme/www/쿼리/끝 슬래시 제거."""
    s = str(url or "").strip().lower()
    if not re.match(r"^https?://", s):
        return ""
    return re.sub(r"/+$", "", re.sub(r"[?#].*$", "", re.sub(r"^www\.", "", re.sub(r"^https?://", "", s))))


def has_hangul(text) -> bool:
    return bool(_HANGUL_RE.search(str(text or "")))


def _default_removed_handles() -> frozenset:
    """sync_idol_stay.REMOVED_HANDLES — 순환 import 를 피해 호출 시점에 읽는다(실패하면 빈 집합)."""
    try:
        import sync_idol_stay as _sis
        return frozenset(_sis.REMOVED_HANDLES or ())
    except Exception:  # noqa: BLE001
        return frozenset()


def _clean_ig(url: str) -> str:
    """Instagram URL 정규형 — sync_idol_stay.clean_instagram_url 과 같은 규칙(없으면 같은 일을 직접 한다)."""
    s = str(url or "").strip()
    try:
        import sync_idol_stay as _sis
        return _sis.clean_instagram_url(s)
    except Exception:  # noqa: BLE001
        m = re.match(r"^(https?)://((?:[A-Za-z0-9-]+\.)*instagram\.com)(/[^\s?#]*)?(?:[?#].*)?$", s, re.I)
        if not m:
            return s
        path = (m.group(3) or "").rstrip("/")
        if path.startswith("/@"):
            path = "/" + path[2:]
        return "%s://www.instagram.com%s/" % (m.group(1).lower(), path)


def normalize_url(platform: str, url: str) -> str:
    """레코드 URL → 프로필에 적을 정규형. 형식이 아니면 ''. IG=clean_instagram_url · TT=https://www.tiktok.com/@id."""
    s = str(url or "").strip()
    if not s:
        return ""
    if platform == "instagram":
        c = _clean_ig(s)
        return c if IG_URL_RE.match(c) else ""
    m = TT_URL_RE.match(s)
    if not m:
        # 쿼리 꼬리표만 떼고 다시 본다.
        m = TT_URL_RE.match(re.sub(r"[?#].*$", "", s))
    if not m:
        return ""
    return "https://www.tiktok.com/@" + m.group(1)


def url_handle(platform: str, url: str) -> str:
    rx = IG_URL_RE if platform == "instagram" else TT_URL_RE
    m = rx.match(str(url or ""))
    return m.group(1).lower() if m else ""


def _team_block_reason(team: dict) -> str:
    """팀 단위 가드 — 하나라도 걸리면 이유 문자열, 아니면 ''."""
    if not isinstance(team, dict):
        return ""
    if team.get("hidePhotosAndMemberX") is True or team.get("privacyNotice"):
        return "team_protected"
    if team.get("excludeFromRanking") is True:
        return "team_excludeFromRanking"
    if team.get("excludeFromPromotion") is True:
        return "team_excludeFromPromotion"
    if str(team.get("target_type") or "idol").strip().lower() in NON_IDOL_TARGET_TYPES:
        return "team_non_idol"
    if has_hangul(team.get("name")) or any(has_hangul(a) for a in (team.get("aliases") or [])):
        return "team_kpop"
    return ""


def _member_block_reason(m: dict) -> str:
    if not isinstance(m, dict):
        return ""
    if m.get("excludeFromRanking") is True:
        return "member_excludeFromRanking"
    if m.get("excludeFromPromotion") is True:
        return "member_excludeFromPromotion"
    if m.get("restricted") is True:
        return "member_restricted"
    return ""


def _not_found_index(sns_not_found_doc) -> dict:
    out = {"instagram": set(), "tiktok": set()}
    if not isinstance(sns_not_found_doc, dict):
        return out
    member = sns_not_found_doc.get("member") if isinstance(sns_not_found_doc.get("member"), dict) else {}
    for plat in out:
        for u in member.get(plat) or []:
            k = sns_url_key(u)
            if k:
                out[plat].add(k)
    return out


def plan(profiles_doc: dict, member_sns_doc: dict, sns_not_found_doc=None, removed_handles=None) -> tuple:
    """채울 목록과 리포트를 만든다 — 문서를 바꾸지 않는다. 반환 (report, fills)."""
    if removed_handles is None:
        removed_handles = _default_removed_handles()
    removed = {str(h).strip().lower() for h in (removed_handles or ())}
    not_found = _not_found_index(sns_not_found_doc)
    members = (member_sns_doc or {}).get("members") or []
    by_handle, by_ig, by_tt = {}, {}, {}
    for r in members:
        if not isinstance(r, dict):
            continue
        h = str(r.get("handle") or "").strip().lower()
        if h:
            by_handle[h] = r
        ig = sns_url_key(r.get("instagramUrl"))
        if ig and ig not in by_ig:
            by_ig[ig] = r
        tt = sns_url_key(r.get("tiktokUrl"))
        if tt and tt not in by_tt:
            by_tt[tt] = r

    fills, conflicts, skipped = [], [], []
    fill_counts = {"instagram": 0, "tiktok": 0}
    by_team: dict = {}
    null_value = 0
    joined = join_fail = 0

    for ti, team in enumerate((profiles_doc or {}).get("teams") or []):
        if not isinstance(team, dict):
            continue
        tname = str(team.get("name") or "")
        team_reason = _team_block_reason(team)
        for mi, m in enumerate(team.get("memberProfiles") or []):
            if not isinstance(m, dict):
                continue
            # team-card.js findMemberSnsRecord 와 같은 조인 — X 핸들 우선, 없으면 IG/TikTok URL.
            rec = None
            h = handle_from_x_url(m.get("xUrl"))
            if h and h in by_handle:
                rec = by_handle[h]
            else:
                ig_key = sns_url_key(m.get("instagramUrl"))
                if ig_key and ig_key in by_ig:
                    rec = by_ig[ig_key]
                else:
                    tt_key = sns_url_key(m.get("tiktokUrl"))
                    if tt_key and tt_key in by_tt:
                        rec = by_tt[tt_key]
            if rec is None:
                join_fail += 1
                continue
            joined += 1
            handle = str(rec.get("handle") or "").strip().lower() or h
            member_reason = _member_block_reason(m)
            for plat, field, url_field in PLATFORMS:
                val = rec.get(plat)
                have = str(m.get(field) or "").strip()
                rec_url = str(rec.get(url_field) or "").strip()
                has_value = isinstance(val, int) and not isinstance(val, bool) and val > 0
                if not has_value:
                    # 값이 없거나 null — URL 만 있는 레코드는 채우지 않는다(리포트에만).
                    if not have and rec_url and val is None:
                        null_value += 1
                    continue
                if have:
                    # 이미 값이 있으면 절대 덮지 않는다 — 레코드와 다르면 충돌로만 남긴다.
                    if rec_url and sns_url_key(have) != sns_url_key(rec_url):
                        conflicts.append({"team": tname, "member": m.get("name"), "handle": handle,
                                          "platform": plat, "profileUrl": have, "recordUrl": rec_url})
                    continue
                base_entry = {"team": tname, "teamIndex": ti, "memberIndex": mi,
                              "member": m.get("name"), "handle": handle, "platform": plat,
                              "field": field, "followers": val}
                reason = team_reason or member_reason
                if not reason and handle and handle in removed:
                    reason = "removed_handle"
                final = normalize_url(plat, rec_url) if not reason else ""
                if not reason and not rec_url:
                    reason = "no_record_url"
                if not reason and not final:
                    reason = "invalid_url"
                if not reason:
                    uh = url_handle(plat, final)
                    if uh and uh in removed:
                        reason = "removed_handle"
                    elif sns_url_key(final) in not_found[plat]:
                        reason = "sns_not_found"
                if reason:
                    skipped.append({**base_entry, "reason": reason})
                    continue
                fills.append({**base_entry, "url": final})
                fill_counts[plat] += 1
                bt = by_team.setdefault(tname, {"instagram": 0, "tiktok": 0})
                bt[plat] += 1

    report = {
        "filled": fill_counts,
        "rows": len(fills),
        "members": len({f["handle"] for f in fills}),
        "teams": len(by_team),
        "byTeam": dict(sorted(by_team.items(), key=lambda kv: (-(kv[1]["instagram"] + kv[1]["tiktok"]), kv[0]))),
        "conflicts": conflicts,
        "skipped": skipped,
        "skippedCount": len(skipped),
        "nullValueUrls": null_value,
        "joined": joined,
        "joinFail": join_fail,
        "hiddenFollowers": {
            "instagram": sum(f["followers"] for f in fills if f["platform"] == "instagram"),
            "tiktok": sum(f["followers"] for f in fills if f["platform"] == "tiktok"),
        },
    }
    return report, fills


def _insert_url(member: dict, field: str, url: str) -> dict:
    """memberProfiles 레코드에 URL 필드를 정규 필드 순서(xUrl → tiktokUrl → instagramUrl → showroomUrl)로 끼워 넣는다."""
    if member.get(field):
        return member
    order = ("xUrl", "tiktokUrl", "instagramUrl", "showroomUrl")
    rank = order.index(field)
    before = [k for k in order[:rank] if k in member]
    after_key = None
    if before:
        after_key = before[-1]
    elif "photo" in member:
        after_key = "photo"
    out, inserted = {}, False
    for k, v in member.items():
        out[k] = v
        if after_key is not None and k == after_key and not inserted:
            out[field] = url
            inserted = True
    if not inserted:
        out[field] = url
    return out


def apply_fills(profiles_doc: dict, fills: list) -> int:
    """plan() 의 fills 를 profiles_doc 제자리에 적용. 반환 = 바뀐 멤버 레코드 수."""
    changed_members = set()
    teams = (profiles_doc or {}).get("teams") or []
    for f in fills:
        team = teams[f["teamIndex"]]
        members = team["memberProfiles"]
        members[f["memberIndex"]] = _insert_url(members[f["memberIndex"]], f["field"], f["url"])
        changed_members.add((f["teamIndex"], f["memberIndex"]))
    return len(changed_members)


def _load_json(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def _write_if_changed(path: str, text: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            if fh.read() == text:
                return False
    except OSError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)
    return True


def _dump_profiles(doc: dict) -> str:
    """idol_team_profiles.json 기존 서식(팀 1개 = 1줄) 유지 — merge_team_social 과 같은 함수를 쓴다."""
    try:
        import merge_team_social as _mts
        return _mts.dump_profiles_doc(doc)
    except Exception:  # noqa: BLE001
        return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def run(base: str | None = None, apply: bool = False, removed_handles=None, now_str: str | None = None) -> dict:
    """동기화 1회 — 반환 report(+ applied/changed). apply=False 면 읽기만 한다(dry-run)."""
    base = base or BASE
    profiles_doc = _load_json(os.path.join(base, PROFILES_JSON))
    member_sns_doc = _load_json(os.path.join(base, SNS_JSON))
    if not isinstance(profiles_doc, dict) or not isinstance(member_sns_doc, dict):
        raise RuntimeError("profiles/member_sns json missing")
    sns_not_found_doc = _load_json(os.path.join(base, NOT_FOUND_JSON), {}) or {}
    report, fills = plan(profiles_doc, member_sns_doc, sns_not_found_doc, removed_handles)
    report["applied"] = False
    report["changed"] = False
    if apply:
        if fills:
            n = apply_fills(profiles_doc, fills)
            report["changedMembers"] = n
            report["changed"] = _write_if_changed(os.path.join(base, PROFILES_JSON), _dump_profiles(profiles_doc))
            report["applied"] = bool(report["changed"])
        # 적용 뒤 다시 세면 rows 0 이어야 한다(멱등 확인용).
        recheck, _ = plan(profiles_doc, member_sns_doc, sns_not_found_doc, removed_handles)
        report["missingAfter"] = recheck["rows"]
        report["changedMembers"] = report.get("changedMembers", 0)
    return report


def drift_count(base: str | None = None) -> dict:
    """재발 가드용 — 지금 디스크 상태에서 '실측>0 인데 프로필 URL 빈 칸'(가드 통과분) 개수."""
    base = base or BASE
    profiles_doc = _load_json(os.path.join(base, PROFILES_JSON), {}) or {}
    member_sns_doc = _load_json(os.path.join(base, SNS_JSON), {}) or {}
    sns_not_found_doc = _load_json(os.path.join(base, NOT_FOUND_JSON), {}) or {}
    report, _ = plan(profiles_doc, member_sns_doc, sns_not_found_doc)
    return {"rows": report["rows"], "instagram": report["filled"]["instagram"], "tiktok": report["filled"]["tiktok"],
            "skipped": report["skippedCount"], "conflicts": len(report["conflicts"])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="idol_member_sns → memberProfiles URL 동기화(빈 칸만 · 멱등)")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--apply", action="store_true", help="실제로 memberProfiles URL 을 채운다(기본 dry-run)")
    ap.add_argument("--json", action="store_true", help="리포트 JSON 전체 출력")
    args = ap.parse_args(argv)
    rep = run(args.base, apply=args.apply)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        print("MEMBER_SNS_URL_SYNC mode=%s filled_ig=%d filled_tt=%d rows=%d members=%d teams=%d conflicts=%d skipped=%d null_urls=%d changed=%s" % (
            "apply" if args.apply else "dry-run", rep["filled"]["instagram"], rep["filled"]["tiktok"], rep["rows"],
            rep["members"], rep["teams"], len(rep["conflicts"]), rep["skippedCount"], rep["nullValueUrls"],
            str(rep.get("changed")).lower()))
        for c in rep["conflicts"]:
            print("  CONFLICT %s / %s (%s) %s: profile %s != record %s" % (
                c["team"], c["member"], c["handle"], c["platform"], c["profileUrl"], c["recordUrl"]))
        for s in rep["skipped"]:
            print("  SKIP %s / %s (%s) %s: %s" % (s["team"], s["member"], s["handle"], s["platform"], s["reason"]))
        if args.apply:
            print("  missingAfter=%s" % rep.get("missingAfter"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
