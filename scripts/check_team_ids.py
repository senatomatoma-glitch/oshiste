#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""data/team_ids.json 불변식 검사 — CI 게이트(표준 라이브러리만 · 읽기 전용 · 네트워크 없음).

검사 항목(2027-01-02 DB 교통정리 Phase 1 설계안 §4):
  (a) 레지스트리: teamId 중복 0 · 형식 `^t[a-z2-7]{6,}$` · 엔트리 key 가 name 또는 alias 의 정규화 키와 같다.
  (b) 파생 teamId ⊆ 레지스트리(정본 상태 active·profile_only·derived_only) — 파생 레코드마다 teamId 가 있고,
      그 값이 자기 teamKey(정규화)의 정본 teamId 와 같아야 한다. 위반은 모두 모아서 출력한다.
  (c) idol_teams 모든 행에 teamId 존재.
  (d) 경고만: 프로필 마스터 이름 ↔ idol_teams 이름 표시명 불일치(2027-01-02 현재 55팀).

성공: `TEAM_IDS_CHECK ok teams=<n> violations=0 warnings=<k>` 한 줄, exit 0
실패: `TEAM_IDS_CHECK_FAILED violations=<n> ...` + 위반 목록, exit 1

수동 실행: python3 scripts/check_team_ids.py [--max-print 20] [--quiet]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import team_ids as T  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 파생 파일 → (키 얻는 법). 전부 teamId 가 있어야 하고, 값이 정본 teamId 여야 한다.
DERIVED_CHECKS = (
    ("idol_member_followers.json", "list", ("teams", "members"), "teamKey"),
    ("idol_sns_totals.json", "list", ("teams",), "teamKey"),
    ("team_social.json", "dict", ("teams",), None),
    ("team_videos.json", "list", ("teams",), "teamKey"),
    ("team_cheki_prices.json", "dict", ("teams",), None),
    ("anniversary_team_perf.json", "dict", ("teams",), None),
    ("idol_rookies.json", "list", ("events",), "teamKey"),
)


def _load(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def check(base: str | None = None) -> dict:
    """반환 {ok, violations:[...], warnings:[...], teams, counts, derived_records}."""
    base = base or BASE
    data_dir = os.path.join(base, "data")
    res = {"ok": False, "violations": [], "warnings": [], "teams": 0, "counts": {},
           "derived_records": 0, "derived_checked": 0}
    viol = res["violations"]
    warn = res["warnings"]
    doc = _load(T.registry_path(base))
    if not isinstance(doc, dict) or not isinstance(doc.get("teams"), list):
        viol.append("registry missing or unreadable: data/%s" % T.REGISTRY_NAME)
        return res
    entries = [e for e in doc["teams"] if isinstance(e, dict)]
    res["teams"] = len(entries)

    # (a) 레지스트리 자체 검사
    seen_ids, seen_keys = {}, {}
    counts: dict = {}
    for e in entries:
        tid, key = str(e.get("teamId") or ""), str(e.get("key") or "")
        if not T.TEAM_ID_RE.match(tid):
            viol.append("registry bad teamId format: teamId=%r key=%r" % (tid, key))
        if tid in seen_ids:
            viol.append("registry duplicate teamId %s (keys %s, %s)" % (tid, seen_ids[tid], key))
        seen_ids[tid] = key
        if key in seen_keys:
            viol.append("registry duplicate key %s" % key)
        seen_keys[key] = tid
        names = [str(e.get("name") or "")] + [str(a) for a in (e.get("aliases") or [])]
        if not key or not any(T.norm_key(n) == key for n in names if n):
            viol.append("registry key != norm(name|alias): teamId=%s key=%r name=%r" % (tid, key, e.get("name")))
        st = e.get("status")
        counts[st] = counts.get(st, 0) + 1
        if st not in T.STATUSES:
            viol.append("registry bad status %r: teamId=%s" % (st, tid))
        if st == "merged":
            if not e.get("mergedInto") or e.get("mergedInto") not in seen_ids and e.get("mergedInto"):
                # mergedInto 는 아래에서 by_id 로 다시 확인한다.
                pass
    res["counts"] = counts
    reg = T.Registry(doc)
    for e in entries:
        if e.get("status") == "merged":
            if not e.get("mergedInto") or e.get("mergedInto") not in reg.by_id:
                viol.append("registry merged without target: teamId=%s mergedInto=%r" % (e.get("teamId"), e.get("mergedInto")))
            elif reg.by_id[e["mergedInto"]].get("status") == "merged" and e["mergedInto"] == e.get("teamId"):
                viol.append("registry merged self-loop: teamId=%s" % e.get("teamId"))

    def check_record(fname: str, where: str, rec, key: str, require: bool = True):
        res["derived_records"] += 1
        tid = rec.get("teamId")
        want = reg.resolve_team_id(key)
        if not tid:
            if require:
                viol.append("%s %s: missing teamId (key=%s)" % (fname, where, key))
            return
        entry = reg.by_id.get(tid)
        if entry is None:
            viol.append("%s %s: teamId %s not in registry (key=%s)" % (fname, where, tid, key))
            return
        if entry.get("status") not in T.RESOLVED_STATUSES:
            viol.append("%s %s: teamId %s status=%s not resolved (key=%s)" % (fname, where, tid, entry.get("status"), key))
        if want is None:
            viol.append("%s %s: key %s has no registry entry" % (fname, where, key))
        elif tid != want:
            viol.append("%s %s: teamId %s != registry %s (key=%s)" % (fname, where, tid, want, key))

    # (b) 파생 파일 검사
    for fname, shape, paths, key_field in DERIVED_CHECKS:
        d = _load(os.path.join(data_dir, fname))
        if d is None:
            continue
        res["derived_checked"] += 1
        for p in paths:
            container = d.get(p)
            if shape == "list":
                for i, rec in enumerate(container or []):
                    if not isinstance(rec, dict):
                        continue
                    key = T.norm_key(rec.get(key_field) or "")
                    if not key:
                        viol.append("%s %s[%d]: empty key" % (fname, p, i))
                        continue
                    check_record(fname, "%s[%d]" % (p, i), rec, key)
            else:
                for k, rec in (container or {}).items():
                    if not isinstance(rec, dict):
                        continue
                    key = T.norm_key(k)
                    if not key:
                        viol.append("%s %s[%r]: empty key" % (fname, p, k))
                        continue
                    check_record(fname, "%s[%s]" % (p, k), rec, key)

    # follower_snapshots/<date>.json — teams{teamKey} · members{handle}
    #   SNAPSHOT_TEAMID_FROM(2027-01-02) 이전 스냅샷은 teamId 를 소급하지 않으므로(역사 기록) 있으면 검사만 한다.
    for path in sorted(glob.glob(os.path.join(data_dir, "follower_snapshots", "*.json"))):
        snap = _load(path)
        if not isinstance(snap, dict):
            continue
        fname = "follower_snapshots/" + os.path.basename(path)
        res["derived_checked"] += 1
        require = T.snapshot_needs_team_id(snap, os.path.basename(path)[:-5])
        h2t = {}
        for k, rec in (snap.get("teams") or {}).items():
            if not isinstance(rec, dict):
                continue
            key = T.norm_key(k)
            check_record(fname, "teams[%s]" % k, rec, key, require=require)
            for h in rec.get("members") or []:
                h2t.setdefault(str(h).strip().lower(), key)
        for h, rec in (snap.get("members") or {}).items():
            if not isinstance(rec, dict):
                continue
            key = h2t.get(str(h).strip().lower())
            if not key:
                # 스냅샷에만 있는 핸들 — teamKey 를 알 수 없으니 teamId 가 레지스트리의 정본인지만 본다.
                tid = rec.get("teamId")
                res["derived_records"] += 1
                if not tid:
                    if require:
                        viol.append("%s members[%s]: missing teamId" % (fname, h))
                elif tid not in reg.by_id or reg.by_id[tid].get("status") not in T.RESOLVED_STATUSES:
                    viol.append("%s members[%s]: teamId %s not a resolved registry id" % (fname, h, tid))
                continue
            check_record(fname, "members[%s]" % h, rec, key, require=require)

    # (c) idol_teams 모든 행에 teamId
    teams_doc = _load(os.path.join(data_dir, "idol_teams.json"))
    if isinstance(teams_doc, dict):
        rows = teams_doc.get("teams") or []
        res["derived_checked"] += 1
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            key = T.norm_key(row.get("name") or "")
            check_record("idol_teams.json", "teams[%d]" % i, row, key)

    # (d) 경고만 — 표시명 불일치(프로필 마스터 ↔ idol_teams, 키는 같은데 원문이 다름)
    prof_doc = _load(os.path.join(data_dir, "idol_team_profiles.json")) or {}
    prof_names = {}
    for row in prof_doc.get("teams") or []:
        if isinstance(row, dict) and row.get("name"):
            prof_names[T.norm_key(row["name"])] = str(row["name"])
    if isinstance(teams_doc, dict):
        for row in teams_doc.get("teams") or []:
            if not isinstance(row, dict) or not row.get("name"):
                continue
            k = T.norm_key(row["name"])
            pn = prof_names.get(k)
            if pn and pn != str(row["name"]) and not row.get("aliasOf"):
                warn.append("display name differs: teamId %s | profile %r | idol_teams %r" % (
                    reg.resolve_team_id(k), pn, row["name"]))

    res["ok"] = not viol
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="data/team_ids.json 불변식 검사(CI 게이트)")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--max-print", type=int, default=20)
    args = ap.parse_args(argv)
    r = check(args.base)
    if r["ok"]:
        print("TEAM_IDS_CHECK ok teams=%d records=%d files=%d warnings=%d counts=%s" % (
            r["teams"], r["derived_records"], r["derived_checked"], len(r["warnings"]),
            json.dumps(r["counts"], ensure_ascii=False, sort_keys=True)))
        return 0
    print("TEAM_IDS_CHECK_FAILED violations=%d teams=%d records=%d warnings=%d" % (
        len(r["violations"]), r["teams"], r["derived_records"], len(r["warnings"])))
    for v in r["violations"][:max(1, args.max_print)]:
        print("  VIOLATION " + v)
    if len(r["violations"]) > args.max_print:
        print("  ... %d more" % (len(r["violations"]) - args.max_print))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
