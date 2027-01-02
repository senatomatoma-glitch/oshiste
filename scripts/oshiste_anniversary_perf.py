#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 🎉 기념일(anniversary.html) — 카드별 '팀 공연 보기' 링크용 데이터.

`data/anniversary_team_perf.json` 한 장을 만든다.
- 기념일 데이터(`data/idol_anniversaries.json`)의 팀(teamKey · teamKo · teamJa)이
  **지금 공연 데이터(다음 공연 목록 · data/idol_planner_events.json)** 에 실제로 출연하는 팀일 때만
  항목을 넣는다. 없으면 넣지 않는다(없는 팀에 링크를 걸지 않는다).
- 링크 대상은 오시스테 공통 팀 공연 검색 `idol-stay.html?team=<검색어>` 이고,
  검색어는 공연 카드의 `data-search` 와 같은 규칙(소문자 부분 문자열)으로 매칭되는
  팀 이름(teamJa 우선 · teamKo · teamKey)을 그대로 쓴다.
- 매칭은 오탐을 막기 위해 영문 이름은 글자 경계(`(?<![a-z])…(?![a-z])`)로만 본다
  (예: `IVE` 가 `LIVE` 에 걸리지 않게). 가나·한자·한글 이름은 NFKC 소문자 부분 문자열.
- 표준 라이브러리만 쓴다 · 네트워크 없음 · 결정적(같은 입력 → 같은 출력, generatedAt 만 예외).
"""
from __future__ import annotations

import datetime
import json
import os
import re
import unicodedata

JST = datetime.timezone(datetime.timedelta(hours=9))
OUT_NAME = "anniversary_team_perf.json"
_NORM_RE = re.compile(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+")
_ASCII_NAME_RE = re.compile(r"[0-9a-z=+&.\-\s!?]+")
_FIELDS = ("artistJa", "artistKo", "tourJa", "tourKo")


def now_jst() -> datetime.datetime:
    return datetime.datetime.now(JST).replace(microsecond=0)


def norm_text(text) -> str:
    """부분 문자열 비교용 정규화 — NFKC · 소문자 · 영숫자/가나/한자/한글만."""
    return _NORM_RE.sub("", unicodedata.normalize("NFKC", str(text or "")).lower())


def _raw_text(ev: dict) -> str:
    return " ".join(str(ev.get(k) or "") for k in _FIELDS).lower()


def _norm_blob(ev: dict) -> str:
    return norm_text(" ".join(str(ev.get(k) or "") for k in _FIELDS))


def _is_ascii_name(name: str) -> bool:
    return bool(name) and _ASCII_NAME_RE.fullmatch(name) is not None


def match_events(name: str, events: list, raws: list, norms: list) -> list:
    """이름이 출연하는 다음 공연 이벤트 목록 — 영문은 글자 경계, 그 외는 정규화 부분 문자열."""
    n = str(name or "").strip().lower()
    if not n:
        return []
    if _is_ascii_name(n):
        pat = re.compile(r"(?<![a-z])" + re.escape(n) + r"(?![a-z])")
        return [ev for ev, raw in zip(events, raws) if pat.search(raw)]
    key = norm_text(n)
    if len(key) < 2:
        return []
    return [ev for ev, blob in zip(events, norms) if key in blob]


def build(anniversaries_doc: dict, planner_events: list, now: datetime.datetime | None = None) -> dict:
    now = now or now_jst()
    events = [e for e in (planner_events or []) if isinstance(e, dict)]
    raws = [_raw_text(e) for e in events]
    norms = [_norm_blob(e) for e in events]
    teams: dict = {}
    for a in anniversaries_doc.get("anniversaries") or []:
        tk = str(a.get("teamKey") or "").strip()
        if not tk or tk in teams:
            continue
        for cand in (a.get("teamJa"), a.get("teamKo"), tk):
            hit = match_events(cand, events, raws, norms)
            if not hit:
                continue
            dates = sorted(str(e.get("start") or "") for e in hit if e.get("start"))
            teams[tk] = {
                "search": str(cand),
                "events": len(hit),
                "next": dates[0] if dates else "",
            }
            break
    return {
        "schema": 1,
        "generatedAt": now.isoformat(timespec="seconds"),
        "note": "🎉 기념일 카드의 '팀 공연 보기'(idol-stay.html?team=) 링크 판정용 — 지금 다음 공연 목록(data/idol_planner_events.json)에 출연하는 기념일 팀만 담는다. 공연 데이터에 없으면 항목 없음.",
        "source": "data/idol_planner_events.json + data/idol_anniversaries.json",
        "match": "영문 이름은 글자 경계(?<![a-z])…(?![a-z]) · 가나/한자/한글 이름은 NFKC 소문자 부분 문자열 — teamJa → teamKo → teamKey 순",
        "count": len(teams),
        "teams": teams,
    }


def build_text(planner_events: list, now: datetime.datetime | None = None, base_dir: str | None = None) -> str:
    base = base_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ann_path = os.path.join(base, "data", "idol_anniversaries.json")
    with open(ann_path, encoding="utf-8") as fh:
        ann_doc = json.load(fh)
    doc = build(ann_doc, planner_events, now)
    # 🆔 teamId 복사(가산 필드 · 2027-01-02 Phase 1) — teams{teamKey}.teamId.
    #    레지스트리에 없는 새 teamKey 는 derived_only 로 먼저 등록한다(불변식 b: 파생 teamId ⊆ data/team_ids.json).
    try:
        import build_team_ids
        import team_ids
        reg = build_team_ids.ensure_keys(
            base, [(str((v or {}).get("search") or k), str(k)) for k, v in (doc.get("teams") or {}).items()],
            "anniversary")
        if reg is not None:
            team_ids.stamp_anniversary_doc(doc, reg)
    except Exception as exc:  # noqa: BLE001 — teamId 없이도 기념일 데이터는 만든다
        print("ANNIVERSARY_PERF team_ids skipped %s" % type(exc).__name__)
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def run(base_dir: str, planner_events: list | None = None, now: datetime.datetime | None = None) -> dict:
    """data/anniversary_team_perf.json 갱신 — 바뀌었으면 True."""
    if planner_events is None:
        with open(os.path.join(base_dir, "data", "idol_planner_events.json"), encoding="utf-8") as fh:
            planner_events = (json.load(fh) or {}).get("events") or []
    text = build_text(planner_events, now, base_dir)
    path = os.path.join(base_dir, "data", OUT_NAME)
    old = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            old = fh.read()
    changed = old != text
    if changed:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    doc = json.loads(text)
    return {"changed": changed, "count": doc["count"]}


if __name__ == "__main__":
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print(run(base))
