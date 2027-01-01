#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 '당일~D-3 공연 시간 미확정 + 휴업·휴관 안내문' 가드 (Python 표준 라이브러리만 · 0크레딧).

계기(2027-01-01 세나님 지시)
  오늘(1/1) `LuvHz新年会` 카드에 공연 시간이 빈 채로 노출된 것을 보고
  "이런건 서비스 자체 신뢰도야" · "저런건 빠지면 안되는거야" · "재발방지 해줘".
  같은 날 SHIBUYA DESEO 휴업 공지가 공연 카드 3장(1/1~1/3)으로 수집돼 있었고,
  `村山彩希`·`夢喰NEON`·`鳴ル神` 도 아이돌 라이브 포털(idol-live.net) 날짜 오기로 1/1 心斎橋BIGCAT 행이 들어와 있었다.

무엇을 검사하나 (동기화가 끝난 뒤의 공개 산출물)
  · data/idol_planner_events.json — 공개 카드와 같은 값(t0 · t1 · allday · endAt)을 가진 최종 일정 색인.
  1) missingTimes — start 가 오늘~오늘+3일(D-0~D-3) 안이고 t0·t1 이 둘 다 비어 있는 공연.
     · 한국 K-POP 자동 수집(region == "korea")은 Ticketlink 원문에 시각이 없어 위반으로 세지 않고
       `counts.koreaAutoMissing` 으로만 따로 센다(2027-01-01 세나님 스캔과 같은 기준: 오늘 28건 중 8건).
  2) noticePattern — 제목이 휴업·휴관·운영 안내문 패턴(sync_idol_stay._NOTICE_TITLE_RE)에 걸리는 카드.
     공개 산출물(data/idol_planner_events.json · data/idol_events_auto.json · data/idol_portal_events.json ·
     data/idol_events.json)에서 원칙적으로 0건이어야 한다.

출력: data/targets/missing_times_near.json  (타임스탬프 없음 → 같은 날 같은 데이터면 git diff 0)
  {
    "schema": 1, "today": "YYYY-MM-DD", "window": {"from": ..., "to": ...},
    "counts": {"windowEvents": n, "missingTimes": n, "missingTimesToday": n, "byDay": {...},
               "koreaAutoMissing": n, "noticePattern": 0},
    "missingTimes": [{"id","start","dday","cat","region","artistKo","artistJa","venueKo","timeKo","detailUrl"}...],
    "noticePattern": [{"source": "planner|idol_events_auto|idol_portal_events|idol_events", "id","title"}...]
  }

사용 예
  python3 scripts/export_missing_times_near.py                      # 오늘(JST) 기준 · data/targets/ 에 기록
  python3 scripts/export_missing_times_near.py --today 2027-01-01 --data-dir data
  python3 scripts/export_missing_times_near.py --check              # 오늘(D-0) 빈 시각 또는 안내문 > 0 이면 exit 1
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

JST = datetime.timezone(datetime.timedelta(hours=9))
DEFAULT_DAYS = 3
OUT_REL = os.path.join("targets", "missing_times_near.json")

# 안내문 패턴은 sync_idol_stay 와 같은 단일 출처를 쓴다(수집 필터와 가드가 갈라지지 않게).
NOTICE_SOURCES = (
    ("planner", "idol_planner_events.json"),
    ("idol_events_auto", "idol_events_auto.json"),
    ("idol_portal_events", "idol_portal_events.json"),
    ("idol_events", "idol_events.json"),
)


def _load_events(path):
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    if isinstance(doc, dict):
        evs = doc.get("events")
        return evs if isinstance(evs, list) else []
    return doc if isinstance(doc, list) else []


def _event_title(ev):
    for key in ("artist", "artistJa", "title", "name"):
        val = ev.get(key)
        if val:
            return str(val)
    return ""


def scan(events, today_iso: str, days: int = DEFAULT_DAYS, notice_scan=None) -> dict:
    """공개 일정 색인(planner events) → 가드 리포트 dict.

    notice_scan: [(source_name, [event dict...]), ...] — 주면 제목이 휴업·휴관 안내문 패턴인 행을 모은다.
    """
    from sync_idol_stay import is_notice_event_title  # 단일 출처(수집 필터와 같은 정규식)

    today = datetime.date.fromisoformat(today_iso)
    last = today + datetime.timedelta(days=days)
    window = []
    missing = []
    korea_missing = 0
    by_day = {}
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        start = str(ev.get("start") or "")
        if not start or not (today_iso <= start <= last.isoformat()):
            continue
        window.append(ev)
        if str(ev.get("t0") or "").strip() or str(ev.get("t1") or "").strip():
            continue
        if str(ev.get("region") or "") == "korea":
            korea_missing += 1
            continue
        dday = (datetime.date.fromisoformat(start) - today).days
        by_day[start] = by_day.get(start, 0) + 1
        missing.append({
            "id": str(ev.get("id") or ""),
            "start": start,
            "dday": dday,
            "cat": str(ev.get("cat") or ""),
            "region": str(ev.get("region") or ""),
            "artistKo": str(ev.get("artistKo") or ""),
            "artistJa": str(ev.get("artistJa") or ""),
            "venueKo": str(ev.get("venueKo") or ""),
            "venueJa": str(ev.get("venueJa") or ""),
            "timeKo": str(ev.get("timeKo") or ""),
            "detailUrl": str(ev.get("detailUrl") or ""),
        })
    missing.sort(key=lambda r: (r["start"], r["id"]))

    notice = []
    seen = set()
    for source, evs in (notice_scan or []):
        for ev in evs or []:
            if not isinstance(ev, dict):
                continue
            title = _event_title(ev)
            if not title or not is_notice_event_title(title):
                continue
            key = (source, str(ev.get("id") or ""), title)
            if key in seen:
                continue
            seen.add(key)
            notice.append({"source": source, "id": str(ev.get("id") or ""), "title": title})
    notice.sort(key=lambda r: (r["source"], r["id"], r["title"]))

    return {
        "schema": 1,
        "today": today_iso,
        "window": {"from": today_iso, "to": last.isoformat()},
        "counts": {
            "windowEvents": len(window),
            "missingTimes": len(missing),
            "missingTimesToday": sum(1 for r in missing if r["dday"] == 0),
            "byDay": dict(sorted(by_day.items())),
            "koreaAutoMissing": korea_missing,
            "noticePattern": len(notice),
        },
        "missingTimes": missing,
        "noticePattern": notice,
    }


def collect_notice_sources(data_dir: str):
    """공개 색인 밖의 원본 캐시까지 휴업·휴관 안내문 제목이 남아 있는지 함께 본다."""
    out = []
    for source, name in NOTICE_SOURCES:
        path = os.path.join(data_dir, name)
        if not os.path.isfile(path):
            continue
        try:
            out.append((source, _load_events(path)))
        except Exception:  # noqa: BLE001 — 원본 하나가 깨져도 가드 리포트는 계속
            continue
    return out


def run(data_dir: str, today_iso: str = None, days: int = DEFAULT_DAYS):
    """data_dir 전체를 읽어 리포트를 만들고 data_dir/targets/missing_times_near.json 에 기록한다."""
    if not today_iso:
        today_iso = datetime.datetime.now(JST).date().isoformat()
    planner_path = os.path.join(data_dir, "idol_planner_events.json")
    events = _load_events(planner_path)
    doc = scan(events, today_iso, days=days, notice_scan=collect_notice_sources(data_dir))
    out_dir = os.path.join(data_dir, "targets")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "missing_times_near.json")
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    try:
        with open(out_path, encoding="utf-8") as handle:
            if handle.read() == text:
                return doc
    except FileNotFoundError:
        pass
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 D-0~D-3 공연 시간 미확정·휴업공지 가드 리포트")
    ap.add_argument("--data-dir", default=os.path.join(HERE, "..", "data"))
    ap.add_argument("--today", default=None, help="YYYY-MM-DD (기본: 오늘 JST)")
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS)
    ap.add_argument("--check", action="store_true", help="오늘 빈 시각 또는 안내문 > 0 이면 exit 1")
    args = ap.parse_args(argv)
    doc = run(args.data_dir, args.today, args.days)
    c = doc["counts"]
    print("MISSING_TIMES_NEAR today=%s window=%s~%s missing=%d today_missing=%d by_day=%s korea_auto=%d notice=%d" % (
        doc["today"], doc["window"]["from"], doc["window"]["to"], c["missingTimes"], c["missingTimesToday"],
        ",".join("%s:%d" % kv for kv in c["byDay"].items()), c["koreaAutoMissing"], c["noticePattern"]))
    for row in doc["missingTimes"]:
        print("  MISSING %s D-%d %s | %s | %s" % (row["id"], row["dday"], row["start"], row["artistKo"], row["venueKo"]))
    for row in doc["noticePattern"]:
        print("  NOTICE %s %s | %s" % (row["source"], row["id"], row["title"][:80]))
    if args.check and (c["missingTimesToday"] > 0 or c["noticePattern"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
