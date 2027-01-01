#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 솔로 SNS 누락 자동 감지 가드 (Python 표준 라이브러리만 · 0크레딧).

계기 (2027-01-01)
  `idol_team_profiles.json` 의 솔로 287팀 중 234팀이 X 랭킹(`idol_member_followers.json` teams)에
  없어서, `data/sns_sources/` 에 YouTube·Instagram·TikTok 실측(ok)이 이미 있어도
  `build_sns_totals.py` 의 `not_in_ranking` 규칙으로 전부 버려지고 있었다.
  `build_sns_totals.py` 는 가드 통과 + 실측 ok 인 솔로를 `x: null` 로 포함하도록 고쳤고,
  이 스크립트는 **다시 빠지지 않도록** 감지·리포트·경고를 맡는다.

무엇을 감지하나 (동기화·SNS 합계 리빌드가 끝난 뒤의 공개 산출물)
  1) alarm — `idol_member_followers.json` teams(X 랭킹)에 있는데 `idol_sns_totals.json` 에 빠진 팀
  2) alarm — `data/sns_sources/` 에 ok 실측이 있는 솔로(가드 통과)인데 `idol_sns_totals.json` 에 빠진 팀
  3) report — X 랭킹에 없는 솔로 중 아직 SNS 합계에 못 들어간 팀:
       · needs_measurement — 프로필에 공식 X/YouTube/Instagram/TikTok 링크가 있어 다음 실측 대상
       · guarded — K-POP·excludeFromRanking·비아이돌·보호(초등/개인) 가드로 절대 넣지 않는 팀
       · no_links — 공식 링크가 없어 실측 대상도 아닌 팀
     → `data/targets/missing_solo_sns.json` · `.csv` 로 저장. 예전의 `not_in_ranking` 처럼 조용히
       사라지지 않게 `::warning::` 한 줄을 출력한다.

출력: data/targets/missing_solo_sns.json · data/targets/missing_solo_sns.csv
  (타임스탬프 없음 — 같은 데이터면 git diff 0. 입력 sha256 만 기록)

사용 예
  python3 scripts/export_missing_solo_sns.py                 # JST 오늘 기준 · data/targets 에 기록 + ::warning
  python3 scripts/export_missing_solo_sns.py --check        # alarm 이 1건 이상이면 exit 1
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import build_sns_totals as bst  # noqa: E402

JST = datetime.timezone(datetime.timedelta(hours=9))
CSV_FILE = "missing_solo_sns.csv"
JSON_FILE = "missing_solo_sns.json"
FIELDS = [
    "priority_rank", "name", "status", "reason", "links_x", "links_youtube",
    "links_instagram", "links_tiktok", "measured_youtube", "measured_instagram",
    "measured_tiktok", "category", "base",
]

# build_sns_totals.py 와 같은 가드 (한 곳에서만 정의 — 두 파일이 갈라지지 않게 import).
_is_solo = bst.is_solo_profile
_is_blocked = bst.is_blocked_team
_is_protected = bst.is_protected_profile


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


def _source_files(src_dir):
    """data/sns_sources 의 실측 스냅샷 파일 이름 목록 — oshiste_sns_measure.SNAPSHOT_FILES 와 같은 구성."""
    try:
        import oshiste_sns_measure as sm
        sf = sm.SNAPSHOT_FILES
        names = [sf["yt"], sf["yt_batch2"], sf["ig"], sf["tt"], sf["tt_batch2"], sf["yt_newsns"]]
        names += list(sf["yt_aimi"]) + list(sf["yt_solo"]) + list(sf["tt_solo"])
        return [n for n in names if os.path.exists(os.path.join(src_dir, n))]
    except Exception:  # noqa: BLE001
        return sorted(n for n in os.listdir(src_dir) if n.endswith(".json"))


def collect_source_ok(src_dir):
    """data/sns_sources 전체에서 status=ok + 양수 값인 팀 이름을 플랫폼별로 모은다(정제 전 원본)."""
    ok = {"youtube": {}, "instagram": {}, "tiktok": {}}
    for fname in _source_files(src_dir):
        doc = _load(os.path.join(src_dir, fname), {})
        if not isinstance(doc, dict):
            continue
        low = fname.lower()
        if "tiktok" in low:
            plat, valkey = "tiktok", "followers"
        elif "_ig_" in low or "instagram" in low:
            plat, valkey = "instagram", "followers"
        else:
            plat, valkey = "youtube", "subscribers"
        for it in (doc.get("items") or doc.get("results") or []):
            if not isinstance(it, dict):
                continue
            name = str(it.get("team") or "").strip()
            if not name:
                continue
            if str(it.get("status") or "").strip().lower() != "ok":
                continue
            val = bst.num(it.get(valkey))
            if val is None:
                continue
            ok[plat].setdefault(name, val)
    return ok


def _guard_reason(name, profile):
    """가드로 절대 넣지 않는 팀의 사유(없으면 None)."""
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
    if isinstance(profile, dict) and _is_protected(name, profile):
        return "hold_kids_or_personal"
    return None


def scan(repo_root=ROOT):
    """누락·대상 리포트 dict 를 만든다(파일 쓰기 없음)."""
    repo_root = os.path.abspath(repo_root)
    data = os.path.join(repo_root, "data")
    src_dir = os.path.join(data, "sns_sources")
    profiles_path = os.path.join(data, "idol_team_profiles.json")
    members_path = os.path.join(data, "idol_member_followers.json")
    totals_path = os.path.join(data, "idol_sns_totals.json")

    profiles_doc = _load(profiles_path, {"teams": []}) or {"teams": []}
    members_doc = _load(members_path, {"teams": []}) or {"teams": []}
    totals_doc = _load(totals_path, {"teams": []}) or {"teams": []}
    report_doc = _load(os.path.join(data, "sns_totals_report.json"), {}) or {}
    clean_reason = {}
    for plat in ("youtube", "instagram", "tiktok"):
        for e in ((report_doc.get(plat) or {}).get("excluded") or []):
            if isinstance(e, dict) and e.get("team"):
                clean_reason.setdefault(str(e["team"]), {})[plat] = e.get("reason") or ""
    profiles = [t for t in (profiles_doc.get("teams") or []) if isinstance(t, dict) and t.get("name")]
    prof_by = {str(t.get("name")).strip(): t for t in profiles}
    rank_names = {str(t.get("name") or "").strip() for t in (members_doc.get("teams") or []) if isinstance(t, dict)}
    total_rows = {str(t.get("name") or "").strip(): t for t in (totals_doc.get("teams") or []) if isinstance(t, dict)}
    source_ok = collect_source_ok(src_dir)

    solo_names = []
    seen = set()
    for t in profiles:
        name = str(t.get("name")).strip()
        if name in seen or not _is_solo(t):
            continue
        seen.add(name)
        solo_names.append(name)

    items = []
    recovered = []
    guarded = []
    needs = []
    no_links = []
    quality_excluded = []
    alarms = {"xRankingMissingFromSnsTotals": [], "soloSourceOkNotInTotals": []}

    # alarm 1 — X 랭킹 팀이 SNS 합계에서 빠짐(정상이면 0)
    for name in sorted(rank_names):
        if name and name not in total_rows:
            alarms["xRankingMissingFromSnsTotals"].append(name)

    for name in solo_names:
        prof = prof_by.get(name) or {}
        links = prof.get("links") if isinstance(prof.get("links"), dict) else {}
        link_fields = {k: str(links.get(k) or "") for k in ("x", "youtube", "instagram", "tiktok")}
        measured = {p: source_ok[p].get(name) for p in ("youtube", "instagram", "tiktok")}
        if name in rank_names:
            # X 랭킹 팀 — 정상이면 totals 에도 있다. 빠졌으면 위 alarm 1 에서 잡힌다.
            continue
        if name in total_rows:
            recovered.append({
                "name": name, "x": total_rows[name].get("x"),
                "youtube": total_rows[name].get("youtube"),
                "instagram": total_rows[name].get("instagram"),
                "tiktok": total_rows[name].get("tiktok"),
            })
            continue
        reason = _guard_reason(name, prof)
        if reason:
            status = "guarded"
            guarded.append(name)
        elif any(v is not None for v in measured.values()):
            # 가드 통과 + sns_sources ok 실측이 있는데 SNS 합계에 없음.
            #  · 정제 리포트에서 not_in_ranking 으로 빠졌거나 기록 자체가 없으면 → 회귀 알람!
            #  · mismatch·공용 URL 등 품질 가드로 빠진 팀(FLORERISA @florerisa→ペパーミント 등)은 정상 제외.
            bad = []
            for plat, val in measured.items():
                if val is None:
                    continue
                cr = (clean_reason.get(name) or {}).get(plat)
                if cr is None or cr == "not_in_ranking":
                    bad.append(plat)
            if bad:
                status = "alarm_source_ok_not_in_totals"
                alarms["soloSourceOkNotInTotals"].append({
                    "name": name, "platforms": bad,
                    "measured": {k: v for k, v in measured.items() if v is not None},
                })
            else:
                status = "excluded_by_quality_guard"
                quality_excluded.append(name)
                reason = next(iter((clean_reason.get(name) or {}).values()), "quality_guard")
        elif any(link_fields.values()):
            status = "needs_measurement"
            needs.append(name)
        else:
            status = "no_links"
            no_links.append(name)
        items.append({
            "name": name,
            "teamKey": bst.norm_name(name),
            "status": status,
            "reason": reason or "",
            "links": link_fields,
            "measured": measured,
            "category": prof.get("category") or "",
            "base": prof.get("base") or "",
        })

    # 우선순위 — 실측 대상(링크 많은 팀 먼저) → 알람 → 가드 → 품질 제외 → 무링크
    order = {"needs_measurement": 0, "alarm_source_ok_not_in_totals": 1, "guarded": 2,
             "excluded_by_quality_guard": 3, "no_links": 4}
    items.sort(key=lambda it: (
        order.get(it["status"], 9),
        -sum(1 for v in it["links"].values() if v),
        -sum(1 for v in it["measured"].values() if v is not None),
        it["name"],
    ))

    by_platform = {"youtube": [], "tiktok": [], "instagram": [], "x": []}
    for it in items:
        if it["status"] != "needs_measurement":
            continue
        for plat in by_platform:
            url = it["links"].get(plat)
            if url:
                by_platform[plat].append({"name": it["name"], "url": url})

    # 참고 — 솔로가 아닌 팀 중 랭킹 밖이라 정상 제외된 ok 실측(알람 아님, 원인 분류용)
    non_solo_ok_out = []
    for plat in ("youtube", "instagram", "tiktok"):
        for name in source_ok[plat]:
            if name in total_rows or name in solo_names or name in rank_names:
                continue
            prof = prof_by.get(name)
            if prof is not None and _is_solo(prof):
                continue  # 솔로는 위에서 집계
            if _guard_reason(name, prof):
                continue
            non_solo_ok_out.append(name)
    non_solo_ok_out = sorted(set(non_solo_ok_out))

    counts = {
        "soloProfiles": len(solo_names),
        "soloWithoutXRanking": len(solo_names) - sum(1 for n in solo_names if n in rank_names),
        "recovered": len(recovered),
        "remaining": len(items),
        "needsMeasurement": len(needs),
        "guarded": len(guarded),
        "excludedByQualityGuard": len(quality_excluded),
        "noLinks": len(no_links),
        "alarms": len(alarms["xRankingMissingFromSnsTotals"]) + len(alarms["soloSourceOkNotInTotals"]),
        "nonSoloOkOutsideRanking": len(non_solo_ok_out),
        "byPlatformTargets": {k: len(v) for k, v in by_platform.items()},
    }
    return {
        "generator": "scripts/export_missing_solo_sns.py",
        "schema": 1,
        "today": today_jst(),
        "inputs": {
            "profilesSha256": _sha256(profiles_path),
            "membersSha256": _sha256(members_path),
            "totalsSha256": _sha256(totals_path),
        },
        "csvFile": CSV_FILE,
        "counts": counts,
        "alarms": alarms,
        "byPlatform": by_platform,
        "guardedNames": sorted(guarded),
        "qualityExcludedNames": sorted(quality_excluded),
        "noLinksNames": sorted(no_links),
        "needsMeasurementNames": sorted(needs),
        "items": items,
    }


def _csv_text(items):
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    rank = 0
    for it in items:
        if it["status"] != "needs_measurement":
            continue
        rank += 1
        links = it.get("links") or {}
        measured = it.get("measured") or {}
        w.writerow({
            "priority_rank": rank,
            "name": it["name"],
            "status": it["status"],
            "reason": it.get("reason") or "",
            "links_x": links.get("x") or "",
            "links_youtube": links.get("youtube") or "",
            "links_instagram": links.get("instagram") or "",
            "links_tiktok": links.get("tiktok") or "",
            "measured_youtube": measured.get("youtube") if measured.get("youtube") is not None else "",
            "measured_instagram": measured.get("instagram") if measured.get("instagram") is not None else "",
            "measured_tiktok": measured.get("tiktok") if measured.get("tiktok") is not None else "",
            "category": it.get("category") or "",
            "base": it.get("base") or "",
        })
    # 항목은 실측 대상만 CSV 에 — 나머지는 JSON 에 전체를 남긴다.
    return buf.getvalue()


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
    cpath = os.path.join(out_dir, CSV_FILE)
    changed = []
    if _write_if_changed(jpath, json.dumps(report, ensure_ascii=False, indent=1) + "\n"):
        changed.append(JSON_FILE)
    if _write_if_changed(cpath, _csv_text(report.get("items") or [])):
        changed.append(CSV_FILE)
    return changed


def emit_warnings(report):
    """GitHub Actions 로그에 ::warning 한 줄씩 — 조용히 사라지지 않게 한다."""
    c = report["counts"]
    alarms = report["alarms"]
    lines = []
    if alarms["xRankingMissingFromSnsTotals"]:
        names = alarms["xRankingMissingFromSnsTotals"]
        lines.append("::warning::오시스테 SNS 합계 누락 — X 랭킹 팀 %d곳이 idol_sns_totals.json 에 없습니다: %s"
                     % (len(names), ", ".join(names[:10])))
    if alarms["soloSourceOkNotInTotals"]:
        names = [a["name"] for a in alarms["soloSourceOkNotInTotals"]]
        lines.append("::warning::오시스테 솔로 SNS 누락 — sns_sources 실측(ok)이 있는데 idol_sns_totals.json 에 빠진 솔로 %d팀: %s"
                     % (len(names), ", ".join(names[:10])))
    if c["needsMeasurement"]:
        lines.append("::warning::오시스테 X 미등록 솔로 실측 대상 %d팀 남음 (가드 %d · 품질 제외 %d · 링크 없음 %d · 복구 %d/%d) — data/targets/missing_solo_sns.json"
                     % (c["needsMeasurement"], c["guarded"], c.get("excludedByQualityGuard", 0),
                        c["noLinks"], c["recovered"], c["soloWithoutXRanking"]))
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
    ap = argparse.ArgumentParser(description="오시스테 솔로 SNS 누락 자동 감지 가드")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--check", action="store_true", help="alarm 이 1건 이상이면 exit 1")
    ap.add_argument("--quiet", action="store_true", help="::warning 출력 생략")
    args = ap.parse_args(argv)
    rep = run(args.root, args.out_dir, emit=not args.quiet)
    c = rep["counts"]
    print("SOLO_SNS_MISSING solo=%d withoutX=%d recovered=%d remaining=%d needs=%d guarded=%d qualityExcluded=%d noLinks=%d alarms=%d changed=%s" % (
        c["soloProfiles"], c["soloWithoutXRanking"], c["recovered"], c["remaining"],
        c["needsMeasurement"], c["guarded"], c.get("excludedByQualityGuard", 0), c["noLinks"], c["alarms"],
        ",".join(rep["_changed"]) or "same"))
    if args.check and c["alarms"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
