#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""data/team_ids.json — 오시스테 팀 정체성 SSOT(불변 teamId) 생성기. 표준 라이브러리만 · 결정적.

무엇을 하나
- 지금 팀 키를 가진 모든 데이터(마스터 + 파생)에서 정규화 키(normKey)를 모아 **키 하나 = teamId 하나**인
  레지스트리를 만든다. teamId = `t` + base32(sha1(normKey))[:6] (scripts/team_ids.py).
- **기존 data/team_ids.json 의 teamId 는 절대 다시 계산하지 않는다(불변)**. 새 키만 해시로 발급하고,
  이미 발급된 키가 어느 원천에서도 안 보이면 지우지 않고 status="retired" 로 남긴다.
- 표시명 정본(name)은 **프로필 마스터(idol_team_profiles) 이름** 우선(없으면 idol_teams 이름).
  표기만 다른 이름(예: `SAI²Rium` ↔ `SAI ²Rium`)은 aliases 로 흡수한다 — 같은 teamId 다.
- 별칭 행(idol_teams.aliasOf · sync_idol_stay.TEAM_ALIASES)은 status="merged" + mergedInto(정본 teamId).
- 보호 플래그(hidePhotosAndMemberX · privacyNotice)가 있는 팀은 `protected: true` 불리언만 싣는다(내용 없음).

호출: sync_idol_stay.main() 에서 oshiste_auto_merge 직후 1회 + build_teams_doc 직후 stamp_teams_doc()
수동: python3 scripts/build_team_ids.py [--check-only]
"""
from __future__ import annotations

import argparse
import ast
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import team_ids as T  # noqa: E402

JST = datetime.timezone(datetime.timedelta(hours=9))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REGISTRY_NOTE = (
    "오시스테 팀 정체성 SSOT — 불변 teamId. teamId = t + base32(sha1(normKey))[:6] · "
    "정규화 키(NFKC 소문자 · 한글/가나/한자/영숫자만)에서만 유도하므로 표기 차이(공백·기호·대소문자)로 "
    "신원이 갈라지지 않는다. 발급한 teamId 는 다시 계산하지 않는다. status= active(idol_teams 행 있음) · "
    "profile_only(프로필 마스터만) · merged(다른 teamId 로 흡수 — aliasOf 류) · retired(과거 발급 유지). "
    "파생 파일은 teamId 를 복사하며, merged 키는 정본 teamId 로 해석해 넣는다."
)

# 원천 파일 이름 → 짧은 source 라벨
FILES = {
    "teams": "idol_teams.json",
    "profiles": "idol_team_profiles.json",
    "sns_totals": "idol_sns_totals.json",
    "followers": "idol_member_followers.json",
    "team_social": "team_social.json",
    "team_videos": "team_videos.json",
    "cheki": "team_cheki_prices.json",
    "anniversary": "anniversary_team_perf.json",
    "rookies": "idol_rookies.json",
}


def _load(base: str, name: str):
    try:
        with open(os.path.join(base, "data", name), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _team_aliases(base: str) -> dict:
    """sync_idol_stay.TEAM_ALIASES(별칭 표시명 → 정본 표시명) — 모듈을 통째로 import 하지 않고 ast 로 읽는다."""
    path = os.path.join(base, "scripts", "sync_idol_stay.py")
    out = {}
    try:
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
    except (OSError, SyntaxError):
        return out
    for node in getattr(tree, "body", []):
        try:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "TEAM_ALIASES" for t in node.targets):
                val = ast.literal_eval(node.value)
                if isinstance(val, dict):
                    out.update({str(k): str(v) for k, v in val.items()})
            elif (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                  and isinstance(node.value.func, ast.Attribute)
                  and getattr(node.value.func.value, "id", None) == "TEAM_ALIASES"
                  and node.value.func.attr == "update" and node.value.args):
                val = ast.literal_eval(node.value.args[0])
                if isinstance(val, dict):
                    out.update({str(k): str(v) for k, v in val.items()})
        except (ValueError, SyntaxError):
            continue
    return out


def collect_facts(base: str) -> dict:
    """원천 파일 전수에서 key → 사실(표시명 후보 · 별칭 · aliasOf · 보호)을 모은다."""
    facts: dict = {}

    def fact(key: str) -> dict:
        return facts.setdefault(key, {"names": {}, "aliases": [], "aliasOf": "", "nameKo": "",
                                      "protected": False, "sources": []})

    def src(key: str, label: str):
        if label not in facts[key]["sources"]:
            facts[key]["sources"].append(label)

    teams_doc = _load(base, FILES["teams"]) or {}
    for row in teams_doc.get("teams") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("name"))
        if not key:
            continue
        f = fact(key)
        src(key, "idol_teams")
        if row.get("name"):
            f["names"].setdefault("idol_teams", str(row["name"]))
        if row.get("nameKo") and not f["nameKo"]:
            f["nameKo"] = str(row["nameKo"])
        for a in row.get("aliases") or []:
            if isinstance(a, str) and a.strip():
                f["aliases"].append(a.strip())
        if row.get("aliasOf"):
            f["aliasOf"] = str(row["aliasOf"])
        if row.get("hidePhotosAndMemberX") is True or row.get("privacyNotice"):
            f["protected"] = True

    prof_doc = _load(base, FILES["profiles"]) or {}
    for row in prof_doc.get("teams") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("name"))
        if not key:
            continue
        f = fact(key)
        src(key, "profiles")
        if row.get("name"):
            f["names"]["profiles"] = str(row["name"])
        if row.get("nameKo") and not f["nameKo"]:
            f["nameKo"] = str(row["nameKo"])
        for a in row.get("aliases") or []:
            if isinstance(a, str) and a.strip():
                f["aliases"].append(a.strip())
        if row.get("hidePhotosAndMemberX") is True or row.get("privacyNotice"):
            f["protected"] = True

    sns_doc = _load(base, FILES["sns_totals"]) or {}
    for row in sns_doc.get("teams") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("teamKey") or row.get("name"))
        if not key:
            continue
        f = fact(key)
        src(key, "sns_totals")
        if row.get("name"):
            f["names"].setdefault("sns_totals", str(row["name"]))

    fol_doc = _load(base, FILES["followers"]) or {}
    for row in fol_doc.get("teams") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("teamKey") or row.get("name"))
        if not key:
            continue
        f = fact(key)
        src(key, "followers")
        if row.get("name"):
            f["names"].setdefault("followers", str(row["name"]))
    for row in fol_doc.get("members") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("teamKey"))
        if not key:
            continue
        f = fact(key)
        src(key, "followers")
        if row.get("team"):
            f["names"].setdefault("followers", str(row["team"]))

    social_doc = _load(base, FILES["team_social"]) or {}
    for k, row in (social_doc.get("teams") or {}).items():
        key = T.norm_key(k)
        if not key:
            continue
        f = fact(key)
        src(key, "team_social")
        if isinstance(row, dict) and row.get("name"):
            f["names"].setdefault("team_social", str(row["name"]))

    videos_doc = _load(base, FILES["team_videos"]) or {}
    for row in videos_doc.get("teams") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("teamKey") or row.get("name"))
        if not key:
            continue
        f = fact(key)
        src(key, "team_videos")
        if row.get("name"):
            f["names"].setdefault("team_videos", str(row["name"]))

    cheki_doc = _load(base, FILES["cheki"]) or {}
    for k, row in (cheki_doc.get("teams") or {}).items():
        key = T.norm_key(k)
        if not key:
            continue
        f = fact(key)
        src(key, "cheki")
        if isinstance(row, dict) and row.get("name"):
            f["names"].setdefault("cheki", str(row["name"]))

    anniv_doc = _load(base, FILES["anniversary"]) or {}
    for k in (anniv_doc.get("teams") or {}):
        key = T.norm_key(k)
        if not key:
            continue
        fact(key)
        src(key, "anniversary")

    rookies_doc = _load(base, FILES["rookies"]) or {}
    for row in rookies_doc.get("events") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("teamKey"))
        if not key:
            continue
        f = fact(key)
        src(key, "rookies")
        if row.get("team"):
            f["names"].setdefault("rookies", str(row["team"]))

    return facts


def _prev_entries(base: str) -> dict:
    doc = T.load_registry(base) or {}
    out = {}
    for e in doc.get("teams") or []:
        if isinstance(e, dict) and e.get("key") and e.get("teamId"):
            out[e["key"]] = e
    return out


def build_document(base: str, facts: dict | None = None, prev: dict | None = None,
                   extra_names: dict | None = None, now: datetime.datetime | None = None) -> tuple[dict, bool]:
    """레지스트리 문서를 만든다. 반환 (doc, content_changed) — 내용이 그대로면 generatedAt 도 그대로 둔다."""
    facts = collect_facts(base) if facts is None else facts
    prev = _prev_entries(base) if prev is None else prev
    old_doc = T.load_registry(base) or {}
    now = now or datetime.datetime.now(JST).replace(microsecond=0)

    # 새로 등록할 키(예: 이번 동기화에서 새로 만든 idol_teams 행)는 extra_names 로 이름을 넘긴다.
    for key, info in (extra_names or {}).items():
        if not key:
            continue
        f = facts.setdefault(key, {"names": {}, "aliases": [], "aliasOf": "", "nameKo": "",
                                   "protected": False, "sources": []})
        if info.get("name"):
            f["names"].setdefault("extra", str(info["name"]))
        if info.get("nameKo") and not f["nameKo"]:
            f["nameKo"] = str(info["nameKo"])
        if info.get("aliasOf"):
            f["aliasOf"] = str(info["aliasOf"])
        if info.get("protected"):
            f["protected"] = True
        if "idol_teams" not in f["sources"]:
            f["sources"].append("idol_teams")

    aliases_map = _team_aliases(base)  # {별칭 표시명: 정본 표시명}
    all_keys = sorted(set(facts) | set(prev))

    # ── 1) teamId 배정 — 기존 키는 그대로(불변), 새 키만 해시.
    used = set()
    team_id_by_key = {}
    for key in all_keys:
        pe = prev.get(key)
        if pe and T.TEAM_ID_RE.match(str(pe.get("teamId") or "")) and pe["teamId"] not in used:
            team_id_by_key[key] = pe["teamId"]
        else:
            team_id_by_key[key] = T.allocate_team_id(key, used)
        used.add(team_id_by_key[key])

    # ── 2) merged(별칭) 매핑 — idol_teams.aliasOf 우선, 없으면 TEAM_ALIASES.
    merged_target: dict = {}
    for key in all_keys:
        f = facts.get(key) or {}
        target = T.norm_key(f.get("aliasOf") or "")
        if not target or target == key:
            target = ""
        merged_target[key] = target
    for alias, canon in aliases_map.items():
        akey, ckey = T.norm_key(alias), T.norm_key(canon)
        if akey and ckey and akey != ckey and akey in team_id_by_key and not merged_target.get(akey):
            merged_target[akey] = ckey

    # ── 3) 별칭 표시명 모으기 — merged 대상 키의 이름과 TEAM_ALIASES 별칭도 정본 엔트리에 싣는다.
    alias_names: dict = {}
    for key in all_keys:
        tgt = merged_target.get(key)
        if not tgt or tgt not in team_id_by_key:
            continue
        nm = (facts.get(key) or {}).get("names", {}).get("idol_teams") or (prev.get(key) or {}).get("name") or ""
        if nm:
            alias_names.setdefault(tgt, []).append(nm)
    for alias, canon in aliases_map.items():
        akey, ckey = T.norm_key(alias), T.norm_key(canon)
        if ckey and ckey in team_id_by_key and akey != ckey:
            alias_names.setdefault(ckey, []).append(str(alias).strip())

    # ── 4) 엔트리 구성.
    entries = []
    counts = {s: 0 for s in T.STATUSES}
    for key in sorted(all_keys, key=lambda k: team_id_by_key[k]):
        tid = team_id_by_key[key]
        f = facts.get(key)
        pe = prev.get(key) or {}
        if f is None:
            # 과거에 발급했지만 지금 어느 원천에도 없는 키 — 지우지 않고 retired 로 유지(불변).
            entry = {"teamId": tid, "key": key, "name": pe.get("name") or key}
            if pe.get("nameKo"):
                entry["nameKo"] = pe["nameKo"]
            if pe.get("aliases"):
                entry["aliases"] = list(pe["aliases"])
            entry["status"] = "retired"
            if pe.get("mergedInto"):
                entry["mergedInto"] = pe["mergedInto"]
            if pe.get("protected"):
                entry["protected"] = True
            entry["sources"] = []
            entries.append(entry)
            counts["retired"] += 1
            continue
        names = f.get("names") or {}
        name = (names.get("profiles") or names.get("idol_teams") or names.get("followers")
                or names.get("sns_totals") or names.get("team_social") or names.get("team_videos")
                or names.get("cheki") or names.get("rookies") or names.get("extra") or pe.get("name") or key)
        tgt = merged_target.get(key)
        if tgt and tgt in team_id_by_key and team_id_by_key[tgt] != tid:
            status = "merged"
            merged_into = team_id_by_key[tgt]
        elif "idol_teams" in f.get("sources", []):
            status = "active"
            merged_into = None
        elif "profiles" in f.get("sources", []):
            status = "profile_only"
            merged_into = None
        else:
            status = "derived_only"
            merged_into = None
        entry = {"teamId": tid, "key": key, "name": name}
        if f.get("nameKo"):
            entry["nameKo"] = f["nameKo"]
        # 별칭 표시명: 원천의 aliases + 다른 표기 이름 + merged 행 이름 + TEAM_ALIASES 별칭(정본명 자신은 뺀다).
        seen, aliases = set(), []
        for cand in list(f.get("aliases") or []):
            if cand and cand != name:
                seen.add(cand)
        for k in ("idol_teams", "profiles", "sns_totals", "followers", "team_social", "team_videos", "cheki", "rookies"):
            v = names.get(k)
            if v and v != name and v not in seen:
                seen.add(v)
        for v in alias_names.get(key, []):
            if v and v != name and v not in seen:
                seen.add(v)
        for v in sorted(seen):
            aliases.append(v)
        if aliases:
            entry["aliases"] = aliases
        entry["status"] = status
        if merged_into:
            entry["mergedInto"] = merged_into
        if f.get("protected"):
            entry["protected"] = True
        entry["sources"] = list(f.get("sources") or [])
        entries.append(entry)
        counts[status] += 1

    doc = {
        "schema": T.REGISTRY_SCHEMA,
        "name": T.REGISTRY_NAME_ID,
        "generatedAt": None,
        "count": len(entries),
        "counts": counts,
        "note": REGISTRY_NOTE,
        "teams": entries,
    }
    # 내용이 이전과 같으면 generatedAt 도 그대로 → 파일을 다시 쓰지 않는다(5분마다 커밋 churn 방지).
    if isinstance(old_doc.get("teams"), list) and old_doc.get("teams") == entries:
        doc["generatedAt"] = old_doc.get("generatedAt") or now.isoformat(timespec="seconds")
        changed = False
    else:
        doc["generatedAt"] = now.isoformat(timespec="seconds")
        changed = True
    return doc, changed


def dump_registry(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def write_registry(base: str, doc: dict, changed: bool) -> bool:
    """data/team_ids.json 기록 — 내용이 바뀐 경우에만. 반환 = 실제로 파일을 바꿨는지."""
    path = T.registry_path(base)
    text = dump_registry(doc)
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


# 파생 파일별 (파일명 · 스탬프 함수 · 이 파일의 기존 JSON 서식) — 서식이 다르면 백필 때 파일 전체가 바뀐다.
#   형식은 2027-01-02 현재 파일과 바이트 동일하게 맞춰 두었다(round-trip 검증).
DERIVED_FILES = (
    ("idol_member_followers.json", T.stamp_followers_doc, {"ensure_ascii": False, "indent": 1}),
    ("idol_sns_totals.json", T.stamp_sns_totals_doc, {"ensure_ascii": False, "separators": (",", ":")}),
    ("team_social.json", T.stamp_team_social_doc, {"ensure_ascii": False, "indent": 1}),
    ("team_videos.json", T.stamp_team_videos_doc, {"ensure_ascii": False, "indent": 1}),
    ("team_cheki_prices.json", T.stamp_cheki_doc, {"ensure_ascii": False, "indent": 2}),
    ("anniversary_team_perf.json", T.stamp_anniversary_doc, {"ensure_ascii": False, "indent": 1}),
    ("idol_rookies.json", T.stamp_rookies_doc, {"ensure_ascii": False, "indent": 1}),
)
SNAPSHOT_JSON_KW = {"ensure_ascii": False, "separators": (",", ":")}


def _write_text_if_changed(path: str, text: str) -> bool:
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


def stamp_derived_files(base: str | None = None, reg: T.Registry | None = None, dry_run: bool = False) -> dict:
    """파생 파일들에 teamId 를 백필한다(멱등 — 이미 맞으면 파일을 쓰지 않는다).

    각 생산 스크립트도 자기 출력에 teamId 를 복사하지만, 이 함수가 5분 동기화마다 한 번 더 확인해
    어떤 경로로든 teamId 가 빠진 레코드를 되메운다(자동 복구). 반환 {파일명: 바뀐 레코드 수}.
    """
    base = base or BASE
    if reg is None:
        reg = T.load(base)
    if reg is None:
        return {}
    data_dir = os.path.join(base, "data")
    changed: dict = {}
    for name, fn, kw in DERIVED_FILES:
        path = os.path.join(data_dir, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        n = fn(doc, reg)
        changed[name] = n
        if n and not dry_run:
            _write_text_if_changed(path, json.dumps(doc, **kw) + "\n")
    # 일자별 팔로워 스냅샷 — members{handle: rec} 는 핸들 키라 handle→teamKey 로 찾는다.
    snap_dir = os.path.join(data_dir, "follower_snapshots")
    if os.path.isdir(snap_dir):
        h2t = {}
        try:
            with open(os.path.join(data_dir, "idol_member_followers.json"), encoding="utf-8") as fh:
                for m in (json.load(fh).get("members") or []):
                    if isinstance(m, dict) and m.get("handle") and m.get("teamKey"):
                        h2t[str(m["handle"]).strip().lower()] = m["teamKey"]
        except (OSError, ValueError):
            pass
        for fname in sorted(os.listdir(snap_dir)):
            if not fname.endswith(".json"):
                continue
            path = os.path.join(snap_dir, fname)
            try:
                with open(path, encoding="utf-8") as fh:
                    snap = json.load(fh)
            except (OSError, ValueError):
                continue
            n = T.stamp_snapshot_doc(snap, reg, handle_team=h2t)
            changed["follower_snapshots/" + fname] = n
            if n and not dry_run:
                _write_text_if_changed(path, json.dumps(snap, **SNAPSHOT_JSON_KW) + "\n")
    return changed


def build(base: str | None = None, now: datetime.datetime | None = None, stamp_derived: bool = True) -> dict:
    """레지스트리 갱신(+ 기본으로 파생 파일 teamId 백필) — 반환 {count, added, changed, counts, stamped}."""
    base = base or BASE
    prev = _prev_entries(base)
    facts = collect_facts(base)
    doc, changed = build_document(base, facts=facts, prev=prev, now=now)
    wrote = write_registry(base, doc, changed)
    added = len([e for e in doc["teams"] if e["key"] not in prev])
    stamped = stamp_derived_files(base, T.Registry(doc)) if stamp_derived else {}
    return {"count": doc["count"], "added": added, "changed": bool(wrote or changed), "counts": doc["counts"],
            "stamped": stamped}


def ensure_keys(base: str | None, items, source: str) -> T.Registry | None:
    """ 파생 생성기가 만든 키 중 레지스트리에 없는 것을 먼저 등록한다(status=derived_only).

    items: [(표시명, teamKey), ...] — teamKey 는 레코드에 쓰인 정규화 키 그대로.
    반환 = 최신 레지스트리(파일이 없으면 만든다). 새 키가 없으면 다시 쓰지 않는다.
    """
    base = base or BASE
    reg = T.load(base)
    facts = collect_facts(base)
    extra = {}
    for name, raw_key in items:
        key = T.norm_key(raw_key or "") or T.norm_key(name or "")
        if not key or (reg is not None and key in reg.by_key) or key in facts:
            continue
        extra[key] = {"names": {"extra": str(name or raw_key)}, "aliases": [], "aliasOf": "",
                      "nameKo": "", "protected": False, "sources": [source]}
    if not extra:
        return reg
    facts.update(extra)
    doc, _changed = build_document(base, facts=facts, prev=_prev_entries(base))
    write_registry(base, doc, True)
    return T.Registry(doc)


def stamp_teams_doc(teams_doc: dict, base: str | None = None, now: datetime.datetime | None = None) -> dict:
    """idol_teams 문서(build_teams_doc 결과)의 모든 행에 teamId 를 복사한다.

    이번 동기화에서 새로 생긴 키가 있으면 레지스트리에 먼저 등록한다(새 키 = 해시 발급 · 결정적).
    반환 {stamped, added, count, missing}.
    """
    base = base or BASE
    if not isinstance(teams_doc, dict):
        return {"stamped": 0, "added": 0, "count": 0, "missing": 0}
    prev = _prev_entries(base)
    facts = collect_facts(base)
    extra = {}
    for row in teams_doc.get("teams") or []:
        if not isinstance(row, dict):
            continue
        key = T.norm_key(row.get("name"))
        if not key or key in facts:
            continue
        extra[key] = {"name": row.get("name"), "nameKo": row.get("nameKo"), "aliasOf": row.get("aliasOf") or "",
                      "protected": bool(row.get("hidePhotosAndMemberX") or row.get("privacyNotice"))}
    facts.update({k: {"names": {"extra": v.get("name") or ""}, "aliases": [], "aliasOf": v.get("aliasOf") or "",
                      "nameKo": v.get("nameKo") or "", "protected": bool(v.get("protected")),
                      "sources": ["idol_teams"]} for k, v in extra.items()})
    doc, changed = build_document(base, facts=facts, prev=prev, extra_names=extra, now=now)
    wrote = write_registry(base, doc, changed)
    reg = T.Registry(doc)
    rows = teams_doc.get("teams") or []
    stamped = T.stamp_records(rows, reg, "name")
    missing = sum(1 for r in rows if isinstance(r, dict) and not r.get("teamId"))
    return {"stamped": stamped, "added": len(extra), "changed": bool(wrote or changed),
            "count": doc["count"], "missing": missing}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="data/team_ids.json 생성(불변 teamId 레지스트리) + 파생 teamId 백필")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--no-stamp-derived", action="store_true", help="파생 파일 teamId 백필은 건너뛴다")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 바뀔 내용만 센다")
    args = ap.parse_args(argv)
    res = build(args.base, stamp_derived=not args.no_stamp_derived)
    print("TEAM_IDS count=%d added=%d changed=%s counts=%s" % (
        res["count"], res["added"], str(res["changed"]).lower(),
        json.dumps(res["counts"], ensure_ascii=False, sort_keys=True)))
    stamped = {k: v for k, v in (res.get("stamped") or {}).items() if v}
    print("TEAM_IDS_DERIVED stamped=%s" % (json.dumps(stamped, ensure_ascii=False) if stamped else "none"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
