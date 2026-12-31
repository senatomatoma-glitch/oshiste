#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 빈 프로필 팀 우선순위 큐 — 0크레딧 자동 갱신 (Python 표준 라이브러리만).

`data/idol_teams.json` 의 idol 팀 중 **프로필·별칭 매핑이 없는 빈 팀**을 뽑아,
작업 우선순위 큐(`data/targets/missing_profiles.csv` · `.json`)로 결정론적으로 생성한다.
(AI 호출 0 · 크레딧 0 · GitHub Actions `Oshiste Sheet Sync` 의 sync_idol_stay 훅에서 매 동기화마다 실행)

판정 기준 — 커버리지 계산과 같은 규칙을 그대로 쓴다(중복 판정 로직 0):
  · `target_type == "idol"` 인 팀만 분모에 넣는다.
  · `aliasOf` 가 있거나 `sync_idol_stay._norm_name(name)` 이
    `data/idol_team_profiles.json` 의 프로필 이름 키와 같으면 **커버(covered)**.
  · 둘 다 아니면 **빈 팀(blank)** → 이 큐에 담는다.
  · 커버리지(%) = covered / idol 팀 수 × 100 (소수 둘째 자리 반올림).
    (tests/test_ig_url_clean_and_i18n.py 의 97.17% 기준과 같은 계산식.)

키즈/초등학생 보호 hold 3팀
  · MADAMADA · YJC妹組(YJCダンススタジオ) · 奈代るな(TNG撮影会)
  → 프로필을 만들면 안 되는 팀이라 `status="hold_kids"` 로 분리 표기하고
    작업 큐 맨 아래에 둔다(priority_rank 없음 · actionableCount 에 안 셈).

정렬 (결정론 · 입력 배열 순서 무관)
  1) status — actionable 이 먼저, hold_kids 는 맨 아래
  2) eventCount 내림차순 (공연이 많은 팀부터)
  3) nextEventDate 오름차순 — 다가오는 공연이 가장 빠른 팀(확인 불가 시 맨 뒤)
  4) name 오름차순
  → actionable 항목에만 priority_rank 1,2,3… 을 매긴다.

nextEventDate
  · `data/idol_events*.json` · `idol_portal_events.json` · `idol_2027_h1_events.json` ·
    `idol_festivals.json` · `idol_korea_*.json` 의 출연진(lineup · 큐레이션 artist)을
    `sync_idol_stay.norm_team_key` 로 맞춰, 오늘(JST) 이후 가장 빠른 `start` 날짜.
    (sync_idol_stay.build_teams_doc 과 같은 이름 추출 규칙 — `_team_clean` 재사용.)

신규 감지 (isNew · firstSeenAt)
  · 직전 산출물 `data/targets/missing_profiles.json` 의 items 와 팀 이름으로 비교한다.
  · 직전에 없던 빈 팀 → `isNew=true`, `firstSeenAt=today`.
  · 직전에 있던 팀 → `isNew=false`, 직전 `firstSeenAt` 유지.

출력 (data/targets/)
  · missing_profiles.csv   priority_rank,name,nameKo,base,eventCount,nextEventDate,
                           sources,status,isNew,firstSeenAt,searchXUrl
  · missing_profiles.json  totalEmpty · actionableCount · holdKidsCount · newTodayCount ·
                           coveragePct · updatedAt · items (그 밖의 수치·해시)
  · 검색 URL 은 공식 `https://x.com/search?q=...` 만 쓴다(금지 출처 링크 0).

GITHUB_STEP_SUMMARY
  · `newTodayCount > 0` 이거나 파일 변화가 있을 때만 상위 10팀 표를 덧붙인다.
  · 환경변수 GITHUB_STEP_SUMMARY 가 없으면 아무것도 쓰지 않는다.

사용 예
-------
  python3 scripts/export_missing_profiles.py              # data/targets/missing_profiles.* 갱신
  python3 scripts/export_missing_profiles.py --check      # 변경이 필요하면 exit 1 (CI 검증용)
  python3 scripts/export_missing_profiles.py --today 2026-12-31 --out-dir /tmp/out
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# 기존 모듈 재사용 — 이름 정규화·커버리지 판정 기준·이벤트 이름 추출·CSV writer.
import sync_idol_stay as idol  # noqa: E402
import export_sns_targets as sns_targets  # noqa: E402

JST = datetime.timezone(datetime.timedelta(hours=9))
TEAMS_PATH = os.path.join(ROOT, "data", "idol_teams.json")
PROFILES_PATH = os.path.join(ROOT, "data", "idol_team_profiles.json")
DATA_DIR = os.path.join(ROOT, "data")
OUT_DIR = os.path.join(DATA_DIR, "targets")

CSV_FILE = "missing_profiles.csv"
JSON_FILE = "missing_profiles.json"
FIELDS = [
    "priority_rank", "name", "nameKo", "base", "eventCount", "nextEventDate",
    "sources", "status", "isNew", "firstSeenAt", "searchXUrl",
]

STATUS_ACTIONABLE = "actionable"
STATUS_HOLD_KIDS = "hold_kids"

# 2026-12-31 라운드27 — 초등학생/키즈 보호 hold 3팀(프로필 생성 금지 · 빈 팀 행 유지).
# sync_idol_stay.py 의 ROUND27_NON_TEAM_JUNK 주석과 같은 결정이다.
HOLD_KIDS_TEAM_NAMES = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")

SEARCH_X_PREFIX = "https://x.com/search?q="
FAR_FUTURE_DATE = "9999-12-31"

# nextEventDate 를 뽑을 공개 이벤트 원장(있는 파일만 읽는다 · sync_idol_stay 팀 빌드와 같은 출처).
DEFAULT_EVENT_FILES = (
    "idol_events_auto.json",
    "idol_portal_events.json",
    "idol_events.json",
    "idol_events_user.json",
    "idol_korea_events.json",
    "idol_korea_auto.json",
    "idol_2027_h1_events.json",
    "idol_festivals.json",
)

_HOLD_KIDS_KEYS = frozenset(idol._norm_name(n) for n in HOLD_KIDS_TEAM_NAMES)


def today_jst() -> str:
    """오늘 날짜(JST) — YYYY-MM-DD. updatedAt·firstSeenAt 기준."""
    return datetime.datetime.now(JST).date().isoformat()


def is_hold_kids(name) -> bool:
    """키즈/초등학생 보호 hold 팀이면 True."""
    return idol._norm_name(str(name or "")) in _HOLD_KIDS_KEYS


def _int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _event_team_names(ev: dict) -> list[str]:
    """sync_idol_stay.build_teams_doc 이 팀 이름으로 담는 목록과 같은 규칙.

    · oshi(팝업·오시카츠) 카드는 targetType 이 명시된 경우만.
    · 큐레이션 이벤트는 artist 도 팀명(아이돌 페스티벌 제외) · lineup 은 항상.
    """
    if ev.get("cat") == "oshi" and not ev.get("targetType"):
        return []
    src = "portal" if ev.get("portal") else ("livehouse" if ev.get("auto") else "curated")
    ev_target = str(ev.get("targetType") or "idol").strip().lower()
    if ev_target not in idol.TARGET_TYPES:
        ev_target = "idol"
    names: list[str] = []
    if src == "curated" and ev.get("artist"):
        if not (ev_target == "idol" and idol.event_format(ev) == "fes"):
            names.append(idol._team_clean(ev["artist"]))
    for x in (ev.get("lineup") or []):
        names.append(idol._team_clean(x))
    return names


def next_event_dates(event_lists, today: str) -> dict[str, str]:
    """이벤트 문서들 → {정규화 팀 키: 오늘 이후 가장 빠른 공연 start(YYYY-MM-DD)}.

    같은 팀이 여러 공연이면 가장 빠른 날짜만 남긴다. 지난 공연은 넣지 않는다.
    """
    out: dict[str, str] = {}
    for events in event_lists or []:
        if isinstance(events, dict):
            events = events.get("events") or []
        if not isinstance(events, list):
            continue
        for ev in events:
            if not isinstance(ev, dict):
                continue
            start = str(ev.get("start") or "").strip()[:10]
            if len(start) != 10 or start < today:
                continue
            for nm in _event_team_names(ev):
                if not nm or len(nm) > 40:
                    continue
                if idol.is_placeholder_team_name(nm) or idol.is_excluded_team_name(nm):
                    continue
                key = idol._norm_name(nm)
                if not key:
                    continue
                if key not in out or start < out[key]:
                    out[key] = start
    return out


def _search_x_url(name: str) -> str:
    return SEARCH_X_PREFIX + urllib.parse.quote(name, safe="")


def build_missing_profiles(teams: list, profile_teams: list, next_dates: dict | None = None,
                           prev_items: list | None = None, today: str = "") -> dict:
    """팀 목록 + 프로필 목록 → 빈 프로필 큐 items·요약 통계(순수 함수)."""
    next_dates = next_dates or {}
    today = today or today_jst()
    prev_by_name: dict[str, dict] = {}
    for row in prev_items or []:
        if isinstance(row, dict) and row.get("name"):
            prev_by_name[str(row["name"])] = row

    prof_keys = set()
    for p in profile_teams or []:
        if isinstance(p, dict) and p.get("name"):
            k = idol._norm_name(p["name"])
            if k:
                prof_keys.add(k)

    idol_teams = [t for t in (teams or [])
                  if isinstance(t, dict) and str(t.get("target_type") or "") == "idol"]
    covered = 0
    items: list[dict] = []
    for team in idol_teams:
        name = _text(team.get("name"))
        key = idol._norm_name(name) if name else ""
        if team.get("aliasOf") or (key and key in prof_keys):
            covered += 1
            continue
        if not name:
            continue  # 이름 없는 행은 팀이 아니다(집계·큐에서 제외)
        prev = prev_by_name.get(name)
        if prev is not None:
            is_new = False
            first_seen = _text(prev.get("firstSeenAt")) or today
        else:
            is_new = True
            first_seen = today
        sources = sorted({str(s).strip() for s in (team.get("sources") or []) if str(s).strip()})
        items.append({
            "priority_rank": None,
            "name": name,
            "nameKo": _text(team.get("nameKo")),
            "base": _text(team.get("base")),
            "eventCount": _int(team.get("eventCount")),
            "nextEventDate": next_dates.get(key, ""),
            "sources": sources,
            "status": STATUS_HOLD_KIDS if key in _HOLD_KIDS_KEYS else STATUS_ACTIONABLE,
            "isNew": is_new,
            "firstSeenAt": first_seen,
            "searchXUrl": _search_x_url(name),
        })

    items.sort(key=lambda it: (
        0 if it["status"] == STATUS_ACTIONABLE else 1,
        -it["eventCount"],
        it["nextEventDate"] or FAR_FUTURE_DATE,
        it["name"],
    ))
    rank = 0
    for it in items:
        if it["status"] == STATUS_ACTIONABLE:
            rank += 1
            it["priority_rank"] = rank

    total_idol = len(idol_teams)
    actionable = sum(1 for it in items if it["status"] == STATUS_ACTIONABLE)
    hold_kids = sum(1 for it in items if it["status"] == STATUS_HOLD_KIDS)
    coverage = round(covered / total_idol * 100, 2) if total_idol else 0.0
    return {
        "items": items,
        "totalIdolTeams": total_idol,
        "coveredIdolTeams": covered,
        "coveragePct": coverage,
        "totalEmpty": len(items),
        "actionableCount": actionable,
        "holdKidsCount": hold_kids,
        "newTodayCount": sum(1 for it in items if it["isNew"]),
    }


def csv_rows(items: list[dict]) -> list[dict]:
    """items → CSV 문자열 값 행(list → `;` 결합 · bool → true/false · None → 빈칸)."""
    out = []
    for it in items:
        out.append({
            "priority_rank": "" if it.get("priority_rank") is None else str(it["priority_rank"]),
            "name": it.get("name", ""),
            "nameKo": it.get("nameKo", ""),
            "base": it.get("base", ""),
            "eventCount": str(it.get("eventCount", 0)),
            "nextEventDate": it.get("nextEventDate", ""),
            "sources": ";".join(it.get("sources") or []),
            "status": it.get("status", ""),
            "isNew": "true" if it.get("isNew") else "false",
            "firstSeenAt": it.get("firstSeenAt", ""),
            "searchXUrl": it.get("searchXUrl", ""),
        })
    return out


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def generate(teams_bytes: bytes, profiles_bytes: bytes, event_lists=None,
             prev_bytes: bytes | None = None, today: str | None = None) -> tuple[dict[str, str], dict]:
    """팀·프로필 원문(bytes) + 이벤트 문서 + 직전 산출물 → ({파일명: 내용}, summary)."""
    today = today or today_jst()
    teams_doc = json.loads(teams_bytes.decode("utf-8"))
    teams = teams_doc.get("teams") if isinstance(teams_doc, dict) else teams_doc
    if not isinstance(teams, list):
        raise ValueError("idol_teams.json 에 teams 배열이 없습니다")
    prof_doc = json.loads(profiles_bytes.decode("utf-8"))
    profile_teams = prof_doc.get("teams") if isinstance(prof_doc, dict) else prof_doc
    if not isinstance(profile_teams, list):
        raise ValueError("idol_team_profiles.json 에 teams 배열이 없습니다")

    prev_items = None
    if prev_bytes:
        try:
            prev_doc = json.loads(prev_bytes.decode("utf-8"))
            if isinstance(prev_doc, dict):
                prev_items = prev_doc.get("items")
        except (ValueError, UnicodeDecodeError):
            prev_items = None

    next_dates = next_event_dates(event_lists or [], today)
    built = build_missing_profiles(teams, profile_teams, next_dates, prev_items, today)

    csv_text = sns_targets.render_csv(FIELDS, csv_rows(built["items"]))
    summary = {
        "generator": "scripts/export_missing_profiles.py",
        "schema": 1,
        "updatedAt": today,
        "teamsSha256": hashlib.sha256(teams_bytes).hexdigest(),
        "profilesSha256": hashlib.sha256(profiles_bytes).hexdigest(),
        "totalIdolTeams": built["totalIdolTeams"],
        "coveredIdolTeams": built["coveredIdolTeams"],
        "coveragePct": built["coveragePct"],
        "totalEmpty": built["totalEmpty"],
        "actionableCount": built["actionableCount"],
        "holdKidsCount": built["holdKidsCount"],
        "newTodayCount": built["newTodayCount"],
        "holdKidsTeams": sorted(HOLD_KIDS_TEAM_NAMES),
        "csvFile": CSV_FILE,
        "csvSha256": _sha256_text(csv_text),
        "items": built["items"],
    }
    files = {
        CSV_FILE: csv_text,
        JSON_FILE: json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
    }
    return files, summary


def _md(text) -> str:
    return str(text or "").replace("|", "\\|")


def render_step_summary(summary: dict) -> str:
    """GitHub Actions GITHUB_STEP_SUMMARY 용 마크다운 — 상위 10팀(작업 가능 큐)."""
    lines = [
        "## 🕳 오시스테 빈 프로필 팀 큐 — %s" % summary.get("updatedAt", ""),
        "",
        "- 빈 idol 팀 **%d** · 작업 가능 **%d** · 키즈 hold **%d** · 오늘 신규 **%d** · 커버리지 **%.2f%%** (%d/%d)"
        % (summary.get("totalEmpty", 0), summary.get("actionableCount", 0),
           summary.get("holdKidsCount", 0), summary.get("newTodayCount", 0),
           summary.get("coveragePct", 0.0), summary.get("coveredIdolTeams", 0),
           summary.get("totalIdolTeams", 0)),
        "- `data/targets/%s` · `data/targets/%s`" % (CSV_FILE, JSON_FILE),
        "",
    ]
    top = [it for it in summary.get("items", []) if it.get("status") == STATUS_ACTIONABLE][:10]
    if top:
        lines.append("| # | 팀 | 공연 | 다음 공연 | 출처 | 신규 |")
        lines.append("|---:|---|---:|---|---|---|")
        for it in top:
            lines.append("| %s | %s | %d | %s | %s | %s |" % (
                it.get("priority_rank", ""), _md(it.get("name")), it.get("eventCount", 0),
                it.get("nextEventDate") or "-", _md(", ".join(it.get("sources") or [])) or "-",
                "🆕" if it.get("isNew") else "",
            ))
        lines.append("")
    return "\n".join(lines) + "\n"


def _load_event_lists(paths: list[str]) -> list[list]:
    """이벤트 JSON 파일들 → events 배열 목록(없는 파일·깨진 파일은 건너뛴다)."""
    out = []
    for path in paths:
        if not path or not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        events = doc.get("events") if isinstance(doc, dict) else doc
        if isinstance(events, list):
            out.append(events)
    return out


def default_event_paths(data_dir: str = DATA_DIR) -> list[str]:
    return [os.path.join(data_dir, fn) for fn in DEFAULT_EVENT_FILES]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 빈 프로필 팀 우선순위 큐 자동 갱신(0크레딧)")
    ap.add_argument("--teams", default=TEAMS_PATH, help="idol_teams.json 경로")
    ap.add_argument("--profiles", default=PROFILES_PATH, help="idol_team_profiles.json 경로")
    ap.add_argument("--events", nargs="*", default=None,
                    help="이벤트 JSON 파일들(기본: data/idol_events*.json 등)")
    ap.add_argument("--out-dir", default=OUT_DIR, help="출력 폴더(data/targets)")
    ap.add_argument("--previous", default=None,
                    help="직전 산출물 missing_profiles.json(기본: <out-dir>/missing_profiles.json)")
    ap.add_argument("--today", default=None, help="기준일 YYYY-MM-DD(기본: 오늘 JST)")
    ap.add_argument("--check", action="store_true",
                    help="파일을 쓰지 않고, 달라진 파일이 있으면 exit 1")
    args = ap.parse_args(argv)

    today = args.today or today_jst()
    prev_path = args.previous or os.path.join(args.out_dir, JSON_FILE)
    prev_bytes = None
    if prev_path and os.path.exists(prev_path):
        with open(prev_path, "rb") as fh:
            prev_bytes = fh.read()

    with open(args.teams, "rb") as fh:
        teams_bytes = fh.read()
    with open(args.profiles, "rb") as fh:
        profiles_bytes = fh.read()

    event_paths = args.events if args.events is not None else default_event_paths(
        os.path.dirname(os.path.abspath(args.teams)))
    event_lists = _load_event_lists(event_paths)

    files, summary = generate(teams_bytes, profiles_bytes, event_lists, prev_bytes, today)

    stats = {
        "updatedAt": summary["updatedAt"],
        "totalEmpty": summary["totalEmpty"],
        "actionableCount": summary["actionableCount"],
        "holdKidsCount": summary["holdKidsCount"],
        "newTodayCount": summary["newTodayCount"],
        "coveragePct": summary["coveragePct"],
        "coveredIdolTeams": summary["coveredIdolTeams"],
        "totalIdolTeams": summary["totalIdolTeams"],
    }

    if args.check:
        changed = sns_targets.diff_outputs(args.out_dir, files)
        print(json.dumps({"changed": changed, **stats}, ensure_ascii=False))
        return 1 if changed else 0

    changed = sns_targets.write_outputs(args.out_dir, files)
    top5 = [{"priority_rank": it["priority_rank"], "name": it["name"],
             "eventCount": it["eventCount"], "nextEventDate": it["nextEventDate"]}
            for it in summary["items"] if it["status"] == STATUS_ACTIONABLE][:5]
    print(json.dumps({"changed": changed, **stats, "top5": top5}, ensure_ascii=False))

    step_summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary_path and (summary["newTodayCount"] > 0 or changed):
        try:
            with open(step_summary_path, "a", encoding="utf-8") as fh:
                fh.write(render_step_summary(summary))
        except OSError:
            pass  # 요약 로그 실패가 큐 생성을 막지 않는다
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
