#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 🎤 6칸 SNS 상태 스냅샷 빌더 — data/targets/sns_status_summary.json

분모(전체 아이돌 팀 3,730 / 총 멤버 8,110)를 6칸으로 나눈다.
  measured(실측 완료) · private(비공개) · suspended(정지) · no_account(계정 없음)
  · unchecked(미확인) · excluded(대상 아님 — 미성년·비아이돌)

- measured = 공개 실측 수치(data/idol_sns_totals.json teams[].{x,youtube,instagram,tiktok} /
  data/idol_member_sns.json members[].{x,instagram,tiktok} 가 null 이 아닌 수).
- 나머지 5칸 = data/sns_status/*.json (6칸 상태 분류 배치: 유키 X · 미유 IG/TT · 아이미 YT)의
  기록을 그대로 센다. 이미 실측된 대상의 기록은 셈에서 뺀다(이중 계산 금지).
- 분류가 닿지 않은 나머지는 전부 미확인(unchecked)으로 둔다 — 0 이나 다른 칸으로 채우지 않는다.
- 지역 분류는 sena-office `run_office_sync.py` 와 같은 규칙(팀 활동 거점 base → 공연 지역 최빈값 → 미분류;
  멤버는 소속 팀 지역).
- 표준 라이브러리만 쓴다 · 네트워크 없음 · 결정적(같은 입력 → 같은 출력, generatedAt 만 예외).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import unicodedata

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JST = datetime.timezone(datetime.timedelta(hours=9))

REGION_ORDER = ("tokyo", "osaka", "nagoya", "fukuoka", "other", "unknown")
REGION_LABELS = {"all": "전체", "tokyo": "도쿄", "osaka": "오사카", "nagoya": "나고야",
                 "fukuoka": "후쿠오카", "other": "기타", "unknown": "미분류"}
STATUS_ORDER = ("measured", "private", "suspended", "no_account", "unchecked", "excluded")
STATUS_LABELS = {"measured": "실측 완료", "private": "비공개", "suspended": "정지",
                 "no_account": "계정 없음", "unchecked": "미확인", "excluded": "대상 아님"}
PLATFORMS = {"team": ("x", "youtube", "instagram", "tiktok"),
             "member": ("x", "instagram", "tiktok")}
SCOPE_LABELS = {"team": "팀(4대 SNS 보유 현황)", "member": "멤버(3대 SNS 보유 현황)"}

_TEAM_NORM_RE = re.compile(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+")
_NAGOYA_KEYS = ("愛知", "名古屋", "아이치", "나고야")
_FUKUOKA_KEYS = ("福岡", "博多", "후쿠오카", "하카타")
_EVENT_REGION = {"tokyo": "tokyo", "osaka": "osaka", "kobe": "other", "other": "other", "korea": "other"}


def load_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return default


def team_key(name) -> str:
    s = unicodedata.normalize("NFKC", str(name or "")).lower()
    return _TEAM_NORM_RE.sub("", s)


def region_from_base(row: dict) -> str:
    raw = (row.get("base") or row.get("baseKo") or "").strip() if isinstance(row, dict) else ""
    if not raw:
        return ""
    s = unicodedata.normalize("NFKC", raw)
    if "大阪" in s or "오사카" in s:
        return "osaka"
    if "東京" in s or "도쿄" in s:
        return "tokyo"
    if any(k in s for k in _NAGOYA_KEYS):
        return "nagoya"
    if any(k in s for k in _FUKUOKA_KEYS):
        return "fukuoka"
    return "other"


def event_regions(docs):
    out = {}
    for doc in docs:
        events = doc.get("events") if isinstance(doc, dict) else None
        if not isinstance(events, list):
            continue
        for ev in events:
            if not isinstance(ev, dict):
                continue
            reg = _EVENT_REGION.get(str(ev.get("region") or "").strip())
            if not reg:
                continue
            lineup = ev.get("lineup")
            if not isinstance(lineup, list):
                continue
            for nm in set(x for x in lineup if isinstance(x, str)):
                k = team_key(nm)
                if not k:
                    continue
                counts = out.setdefault(k, {})
                counts[reg] = counts.get(reg, 0) + 1
    return out


def build_team_index(teams_doc, event_docs):
    teams = teams_doc.get("teams") if isinstance(teams_doc, dict) else None
    if not isinstance(teams, list):
        return None
    idol = [t for t in teams if isinstance(t, dict) and str(t.get("target_type") or "") == "idol" and str(t.get("name") or "").strip()]
    ev = event_regions(event_docs)
    counts = {k: 0 for k in REGION_ORDER}
    by_key, by_name = {}, {}
    for t in idol:
        name = str(t["name"]).strip()
        key = team_key(name)
        region = region_from_base(t)
        if not region:
            cev = ev.get(key)
            if cev:
                region = max(cev.items(), key=lambda kv: (kv[1], -REGION_ORDER.index(kv[0])))[0]
            else:
                region = "unknown"
        counts[region] += 1
        if key and key not in by_key:
            by_key[key] = region
        if name not in by_name:
            by_name[name] = region
    return {"counts": counts, "by_key": by_key, "by_name": by_name, "total": len(idol)}


def lookup_region(index, name="", team_key_value=""):
    if not index:
        return ""
    for k in (team_key(name) if name else "", team_key(team_key_value) if team_key_value else "", team_key_value or ""):
        if k and k in index["by_key"]:
            return index["by_key"][k]
    if name and name in index["by_name"]:
        return index["by_name"][name]
    return ""


def row_region(index, row, name=None):
    nm = str(row.get("name") or "").strip() if name is None else name
    found = lookup_region(index, nm, str(row.get("teamKey") or ""))
    if found:
        return found
    base = region_from_base(row)
    if base:
        return base
    own = str(row.get("region") or "").strip()
    if own in REGION_ORDER:
        return own
    return "unknown"


def empty_cell():
    return {k: 0 for k in STATUS_ORDER}


def build(repo_root: str = BASE, *, now_iso: str = None) -> dict:
    data = os.path.join(repo_root, "data")
    teams_doc = load_json(os.path.join(data, "idol_teams.json"), {})
    portal = load_json(os.path.join(data, "idol_portal_events.json"), {})
    auto = load_json(os.path.join(data, "idol_events_auto.json"), {})
    profiles_doc = load_json(os.path.join(data, "idol_team_profiles.json"), {})
    followers_doc = load_json(os.path.join(data, "idol_member_followers.json"), {})
    member_sns_doc = load_json(os.path.join(data, "idol_member_sns.json"), {})
    totals_doc = load_json(os.path.join(data, "idol_sns_totals.json"), {})

    index = build_team_index(teams_doc, [portal, auto])
    if not index:
        raise RuntimeError("idol_teams.json idol 팀 색인을 만들 수 없다")

    # 지역별 분모
    denom = {}
    denom["team"] = {k: index["counts"].get(k, 0) for k in REGION_ORDER}
    denom["team"]["all"] = index["total"]
    tot_members = {k: 0 for k in REGION_ORDER}
    for team in profiles_doc.get("teams") or []:
        if not isinstance(team, dict):
            continue
        mp = team.get("memberProfiles")
        n = len(mp) if isinstance(mp, list) else 0
        if n:
            tot_members[row_region(index, team)] += n
    denom["member"] = dict(tot_members)
    denom["member"]["all"] = sum(tot_members.values())

    # 멤버 핸들 → 지역 · 실측값
    handle_region = {}
    for m in followers_doc.get("members") or []:
        if not isinstance(m, dict):
            continue
        h = str(m.get("handle") or "").strip().lower()
        if not h:
            continue
        r = lookup_region(index, str(m.get("team") or "").strip(), str(m.get("teamKey") or "").strip())
        if not r:
            own = str(m.get("region") or "").strip()
            r = own if own in REGION_ORDER else (region_from_base(m) or "unknown")
        handle_region[h] = r

    measured = {"team": {r: {p: 0 for p in PLATFORMS["team"]} for r in tuple(REGION_ORDER) + ("all",)},
                "member": {r: {p: 0 for p in PLATFORMS["member"]} for r in tuple(REGION_ORDER) + ("all",)}}
    team_measured_keys = {p: set() for p in PLATFORMS["team"]}
    # 팀 실측
    for row in totals_doc.get("teams") or []:
        if not isinstance(row, dict):
            continue
        r = row_region(index, row)
        k = team_key(row.get("name") or "") or team_key(row.get("teamKey") or "")
        for p in PLATFORMS["team"]:
            v = row.get(p)
            if isinstance(v, int) and not isinstance(v, bool):
                measured["team"][r][p] += 1
                measured["team"]["all"][p] += 1
                team_measured_keys[p].add(k)
    # 멤버 실측
    ms_by_handle = {}
    for m in member_sns_doc.get("members") or []:
        if not isinstance(m, dict):
            continue
        h = str(m.get("handle") or "").strip().lower()
        if not h:
            continue
        ms_by_handle[h] = m
        r = handle_region.get(h, "unknown")
        for p in PLATFORMS["member"]:
            v = m.get(p)
            if isinstance(v, int) and not isinstance(v, bool):
                measured["member"][r][p] += 1
                measured["member"]["all"][p] += 1

    # 분류 배치
    status_dir = os.path.join(data, "sns_status")
    batches = []
    cls = {"team": {r: {p: empty_cell() for p in PLATFORMS["team"]} for r in tuple(REGION_ORDER) + ("all",)},
           "member": {r: {p: empty_cell() for p in PLATFORMS["member"]} for r in tuple(REGION_ORDER) + ("all",)}}
    skipped = {"already_measured": 0, "outside_denominator": 0}
    batch_meta = []
    if os.path.isdir(status_dir):
        for fn in sorted(os.listdir(status_dir)):
            if not fn.endswith(".json"):
                continue
            doc = load_json(os.path.join(status_dir, fn))
            if not isinstance(doc, dict):
                continue
            scope = doc.get("scope")
            platform = doc.get("platform")
            if scope not in PLATFORMS or platform not in PLATFORMS[scope]:
                continue
            cnt = {k: 0 for k in STATUS_ORDER}
            b_meta = {"file": "data/sns_status/" + fn, "batch": doc.get("batch") or fn[:-5],
                      "scope": scope, "platform": platform, "source": doc.get("source") or "",
                      "sourceFile": doc.get("sourceFile") or doc.get("sourceFiles") or "",
                      "collectedAt": doc.get("collectedAt") or "",
                      "records": 0, "counted": 0, "alreadyMeasured": 0, "outsideDenominator": 0}
            for rec in doc.get("records") or []:
                if not isinstance(rec, dict):
                    continue
                b_meta["records"] += 1
                st = rec.get("status")
                if st not in STATUS_ORDER:
                    continue
                if scope == "team":
                    k = team_key(rec.get("team") or "")
                    r = lookup_region(index, str(rec.get("team") or "").strip())
                    if not r or k not in index["by_key"]:
                        # 분모(전체 아이돌팀) 밖 → 이 카드의 6칸에는 넣지 않는다
                        skipped["outside_denominator"] += 1
                        b_meta["outsideDenominator"] += 1
                        continue
                    if k in team_measured_keys[platform]:
                        skipped["already_measured"] += 1
                        b_meta["alreadyMeasured"] += 1
                        continue
                else:
                    h = str(rec.get("handle") or "").strip().lower()
                    if h and h in handle_region:
                        r = handle_region[h]
                    else:
                        r = lookup_region(index, str(rec.get("team") or "").strip())
                        if not r:
                            own = str(rec.get("region") or "").strip()
                            r = own if own in REGION_ORDER else "unknown"
                    if h and h in ms_by_handle:
                        v = ms_by_handle[h].get(platform)
                        if isinstance(v, int) and not isinstance(v, bool):
                            skipped["already_measured"] += 1
                            b_meta["alreadyMeasured"] += 1
                            continue
                cls[scope][r][platform][st] += 1
                cls[scope]["all"][platform][st] += 1
                cnt[st] += 1
                b_meta["counted"] += 1
            b_meta["countedStatuses"] = cnt
            batch_meta.append(b_meta)
            batches.append(doc.get("batch") or fn[:-5])

    # 6칸 완성(나머지 → 미확인)
    out_scopes = {}
    issues = []
    for scope in ("team", "member"):
        reg = {}
        for r in tuple(REGION_ORDER) + ("all",):
            plats = {}
            d = denom[scope].get(r, 0)
            for p in PLATFORMS[scope]:
                cell = empty_cell()
                # 실측 완료 = 공개 실측 수치 + 이번 분류에서 실측 확인 후 반영된 대상(집계 밖 포함)
                cell["measured"] = measured[scope][r][p] + cls[scope][r][p]["measured"]
                for st in STATUS_ORDER[1:]:
                    cell[st] = cls[scope][r][p][st]
                used = sum(cell.values())
                rest = d - used
                if rest < 0:
                    issues.append({"scope": scope, "region": r, "platform": p,
                                   "what": "분류 합계가 분모를 초과", "denom": d, "used": used})
                    # 음수는 만들지 않는다 — 초과분은 unchecked 에서 먼저 깎는다
                    cut = min(cell["unchecked"], -rest)
                    cell["unchecked"] -= cut
                    rest = 0
                cell["unchecked"] += rest
                cell["total"] = sum(cell.values())
                plats[p] = cell
            reg[r] = {"key": r, "label": REGION_LABELS[r], "denom": d, "platforms": plats}
        out_scopes[scope] = reg

    as_of = ""
    for b in batches:
        pass
    return {
        "schema": "oshiste-sns-status-summary/1",
        "version": 1,
        "generatedAt": now_iso or datetime.datetime.now(JST).replace(microsecond=0).isoformat(),
        "note": ("6칸 SNS 상태 스냅샷 — 분모(전체 아이돌팀 / 총 멤버)를 실측 완료 · 비공개 · 정지 · 계정 없음 · 미확인 · 대상 아님으로 나눈 수. "
                 "measured 는 공개 실측 수치(idol_sns_totals·idol_member_sns)가 있는 수, 나머지 5칸은 data/sns_status/*.json 분류 기록. "
                 "분류가 닿지 않은 나머지는 미확인으로 둔다(0 이나 다른 칸으로 채우지 않음)."),
        "statusOrder": list(STATUS_ORDER),
        "statusLabels": STATUS_LABELS,
        "regionOrder": list(REGION_ORDER),
        "platforms": {k: list(v) for k, v in PLATFORMS.items()},
        "scopeLabels": SCOPE_LABELS,
        "denom": {"team": denom["team"], "member": denom["member"]},
        "team": out_scopes["team"],
        "member": out_scopes["member"],
        "batches": batch_meta,
        "skipped": skipped,
        "issues": issues,
    }


def write(repo_root: str, doc: dict) -> bool:
    path = os.path.join(repo_root, "data", "targets", "sns_status_summary.json")
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    old = None
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            old = fh.read()
    if old is not None and old == text:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


def run(repo_root: str = BASE) -> dict:
    """sync_idol_stay 훅용 — 요약을 다시 만들어 바뀌었으면 쓴다."""
    try:
        old = load_json(os.path.join(repo_root, "data", "targets", "sns_status_summary.json"), {})
    except Exception:  # noqa: BLE001
        old = {}
    doc = build(repo_root)
    # 내용이 같으면 generatedAt 만 바뀌어 커밋되지 않게 기존 시각 유지
    a = dict(doc); b = dict(old or {})
    a.pop("generatedAt", None); b.pop("generatedAt", None)
    if a == b and old.get("generatedAt"):
        doc["generatedAt"] = old["generatedAt"]
    changed = write(repo_root, doc)
    return {"changed": changed, "issues": len(doc.get("issues") or []),
            "batches": len(doc.get("batches") or [])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 6칸 SNS 상태 스냅샷 빌더")
    ap.add_argument("--check", action="store_true", help="쓰지 않고 현재 파일과 다른지 확인")
    args = ap.parse_args(argv)
    doc = build(BASE)
    cur = load_json(os.path.join(BASE, "data", "targets", "sns_status_summary.json"), {})
    a = dict(doc); b = dict(cur or {})
    a.pop("generatedAt", None); b.pop("generatedAt", None)
    if args.check:
        print(json.dumps({"same": a == b, "issues": doc["issues"], "batches": len(doc["batches"])}, ensure_ascii=False))
        return 0 if a == b else 1
    if a == b and cur.get("generatedAt"):
        doc["generatedAt"] = cur["generatedAt"]
    changed = write(BASE, doc)
    print(json.dumps({"changed": changed, "issues": doc["issues"], "skipped": doc["skipped"],
                      "batches": [(x["batch"], x["countedStatuses"]) for x in doc["batches"]]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
