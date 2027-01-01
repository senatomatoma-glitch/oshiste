#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 빈 시각 자동 보충 훅 — 공식 페이지 HTML/JSON-LD 안전 파서 (0크레딧 · 표준 라이브러리만).

계기 (2027-01-01)
  D-1~D-3 빈 시각 48건을 공식 원문으로 보강하면서, 앞으로 새로 생기는 빈 시각 카드도
  같은 방식(공식 티켓·캘린더 페이지의 OPEN/START)으로 크레딧 0 으로 자동으로 메우게 한다.

무엇을 하나
  1) 공개 이벤트 중 D-0~D-3 · 한국 자동수집 제외 · 시각이 빈 공연을 찾는다.
  2) 그 공연의 detailUrl · ticketLinks, idolgenba 상세 페이지가 가리키는 공식 링크
     (TimeTree · TIGET · LivePocket · TicketDive) 중 아는 형식의 페이지만 정중히(1초 간격) 받아
     HTML 안에 실제로 적힌 開場/開演 · OPEN/START 시각만 읽는다(추정 0).
  3) 페이지의 날짜(JSON-LD startDate · 開催日 · 公演日時 · TimeTree start_at)가 기대 날짜와
     다르면 버리거나, '未定'·'00:00' 같은 자리표시자는 버린다.
  4) 결과는 data/time_autofill.json 에 누적 저장하고, sync_idol_stay.main() 이
     `apply_time_autofill(events)` 로 수동 확인값(EVENT_FIELD_PATCHES) 뒤에 빈 시각 공연에만 적용한다.
     → 수동 패치·소스별 보강이 이미 채운 시각은 절대 덮어쓰지 않는다.
  5) 실패한 공연은 checked[YYYY-MM-DD] 로 하루에 한 번만 다시 시도한다.

사용 예
  python3 scripts/oshiste_time_autofill.py                 # 오늘(JST) 기준 · 갱신
  python3 scripts/oshiste_time_autofill.py --today 2027-01-01 --force
  python3 scripts/oshiste_time_autofill.py --dry-run       # 네트워크 없이 저장소 상태만 요약
"""
from __future__ import annotations

import argparse
import datetime
import html as html_lib
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
JST = datetime.timezone(datetime.timedelta(hours=9))
STORE_REL = "time_autofill.json"
DEFAULT_DAYS = 3
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

# 아는 공식 페이지 형식만 받는다(임의의 사이트를 긁지 않는다).
_URL_TIGET = re.compile(r"^https?://tiget\.net/events/\d+")
_URL_LIVEPOCKET = re.compile(r"^https?://livepocket\.jp/e/[A-Za-z0-9_\-]+")
_URL_TICKETDIVE = re.compile(r"^https?://(?:www\.)?ticketdive\.com/event/[A-Za-z0-9_\-]+")
_URL_TIMETREE = re.compile(r"^https?://(?:timetr\.ee/p/|timetreeapp\.com/public_calendars/)[A-Za-z0-9_\-]+/[0-9]+")
_URL_IDOLGENBA = re.compile(r"^https?://idolgenba\.com/events/")

_HHMM = r"(\d{1,2})\s*[:：]\s*(\d{2})"
_RE_TIGET_OPEN_START = re.compile(r"開場\s*" + _HHMM + r"\s*/\s*開演\s*" + _HHMM)
_RE_TICKETDIVE_OPEN_START = re.compile(r"開場時刻\s*" + _HHMM + r"\s*/\s*開演時刻\s*" + _HHMM)
_RE_TT_JIKAN = re.compile(r"開場\s*" + _HHMM + r"\s*(?:/\s*)?開演\s*" + _HHMM)
_RE_TT_OPEN_MARK_KAIGYO = re.compile(_HHMM + r"\s*開場\s*" + _HHMM + r"\s*開演")
_RE_OPEN_START = re.compile(r"OPEN\s*" + _HHMM + r"\s*[／/]\s*START\s*" + _HHMM, re.I)
_RE_OPEN_START_LOOSE = re.compile(r"OPEN\s*" + _HHMM + r"\s*START\s*" + _HHMM, re.I)
_RE_OPEN_MARK = re.compile(r"(\d{1,2}):(\d{2})\s*開場")
_RE_MIC_START = re.compile(r"🎤\s*(\d{1,2}):(\d{2})")
_RE_LP_START_ONLY = re.compile(r"時間\s*開始\s*" + _HHMM)
_RE_TIME_OPEN_START = re.compile(r"時間\s*OPEN\s*" + _HHMM + r"\s*/\s*START\s*" + _HHMM, re.I)
_RE_DATE_TIGET_LD = re.compile(r'"startDate"\s*:\s*"(\d{4}-\d{2}-\d{2})T')
_RE_DATE_TIGET_TEXT = re.compile(r"開催日\s*(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日")
_RE_DATE_TD = re.compile(r"公演日時\s*(\d{4})/(\d{1,2})/(\d{1,2})")
_RE_DATE_LP = re.compile(r"開催日\s*(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日")
_RE_DATE_LP_LD = re.compile(r'"startDate"\s*:\s*"(\d{4}-\d{2}-\d{2})T')
_RE_TT_START_AT = re.compile(r'"start_at"\s*:\s*(\d{12,14})')
_RE_HTML_TAG = re.compile(r"(?s)<[^>]+>")
_RE_SCRIPT_STYLE = re.compile(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>")
_RE_HREF = re.compile(r'href="([^"]+)"')


def _strip_html(raw: str) -> str:
    s = _RE_SCRIPT_STYLE.sub(" ", raw or "")
    s = _RE_HTML_TAG.sub(" ", s)
    s = html_lib.unescape(s)
    return " ".join(s.split())


def _hm(h: str, m: str) -> str:
    hh, mm = int(h), int(m)
    if not (0 <= hh <= 29 and 0 <= mm <= 59):
        return ""
    return "%02d:%02d" % (hh, mm)


def _minutes(clock: str) -> int:
    h, m = [int(x) for x in clock.split(":")]
    return h * 60 + m


def _valid_time(open_t: str, start_t: str) -> bool:
    """시각 자리표시(00:00/23:59)와 역전(open > start)을 버린다."""
    if not open_t and not start_t:
        return False
    if open_t == "00:00" or (open_t == "00:00" and start_t == "23:59"):
        return False
    if start_t == "00:00":
        return False
    if open_t and start_t and _minutes(open_t) > _minutes(start_t):
        return False
    return True


def _iso_date(y, m, d) -> str:
    try:
        return datetime.date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return ""


def _page_date(raw: str, text: str, kind: str) -> str:
    if kind == "tiget":
        m = _RE_DATE_TIGET_LD.search(raw or "")
        if m:
            return m.group(1)
        m = _RE_DATE_TIGET_TEXT.search(text or "")
        return _iso_date(*m.groups()) if m else ""
    if kind == "ticketdive":
        m = _RE_DATE_TD.search(text or "")
        return _iso_date(*m.groups()) if m else ""
    if kind == "livepocket":
        m = _RE_DATE_LP.search(text or "")
        if m:
            return _iso_date(*m.groups())
        m = _RE_DATE_LP_LD.search(raw or "")
        return m.group(1) if m else ""
    if kind == "timetree":
        m = _RE_TT_START_AT.search(raw or "")
        if m:
            ts = int(m.group(1)) / 1000.0
            return datetime.datetime.fromtimestamp(ts, JST).date().isoformat()
        return ""
    return ""


def _result(kind: str, url: str, open_t: str, start_t: str, evidence: str) -> dict:
    if not _valid_time(open_t, start_t):
        return {}
    if open_t and start_t:
        time_text = "OPEN %s / START %s" % (open_t, start_t)
    elif start_t:
        time_text = "START %s" % start_t
    else:
        time_text = "OPEN %s" % open_t
    return {
        "openTime": open_t,
        "startTime": start_t,
        "timeText": time_text,
        "sourceUrl": url,
        "sourceType": kind,
        "evidence": evidence[:200],
    }


def parse_official_html(url: str, raw: str, expected_date: str = None) -> dict:
    """공식 페이지 HTML → {openTime, startTime, timeText, sourceUrl, sourceType, evidence} 또는 {}.

    expected_date(YYYY-MM-DD)가 주어지면 페이지가 말하는 날짜와 같을 때만 돌려준다(날짜 오기 방지).
    """
    if not raw:
        return {}
    text = _strip_html(raw)
    url = str(url or "")

    if _URL_TIGET.match(url):
        kind = "tiget"
    elif _URL_TICKETDIVE.match(url):
        kind = "ticketdive"
    elif _URL_LIVEPOCKET.match(url):
        kind = "livepocket"
    elif _URL_TIMETREE.match(url):
        kind = "timetree"
    else:
        return {}

    page_date = _page_date(raw, text, kind)
    if expected_date and page_date and page_date != expected_date:
        return {}

    m = None
    if kind == "tiget":
        m = _RE_TIGET_OPEN_START.search(text)
        if m:
            return _result(kind, url, _hm(m.group(1), m.group(2)), _hm(m.group(3), m.group(4)),
                           "%s · date=%s" % (m.group(0), page_date))
    elif kind == "ticketdive":
        m = _RE_TICKETDIVE_OPEN_START.search(text)
        if m:
            return _result(kind, url, _hm(m.group(1), m.group(2)), _hm(m.group(3), m.group(4)),
                           "%s · date=%s" % (m.group(0), page_date))
    elif kind == "livepocket":
        m = _RE_TIME_OPEN_START.search(text) or _RE_OPEN_START.search(text)
        if m:
            return _result(kind, url, _hm(m.group(1), m.group(2)), _hm(m.group(3), m.group(4)),
                           "%s · date=%s" % (m.group(0), page_date))
        m = _RE_TIGET_OPEN_START.search(text)
        if m:
            return _result(kind, url, _hm(m.group(1), m.group(2)), _hm(m.group(3), m.group(4)),
                           "%s · date=%s" % (m.group(0), page_date))
        m = _RE_LP_START_ONLY.search(text)
        if m:
            return _result(kind, url, "", _hm(m.group(1), m.group(2)), "%s · date=%s" % (m.group(0), page_date))
    elif kind == "timetree":
        # TimeTree 공개 이벤트 설명(meta description)에 적힌 시각만 읽는다.
        desc_m = re.search(r'<meta name="description" content="([^"]*)"', raw or "")
        desc = html_lib.unescape(desc_m.group(1)) if desc_m else text
        m = _RE_TT_JIKAN.search(desc)
        if m:
            return _result(kind, url, _hm(m.group(1), m.group(2)), _hm(m.group(3), m.group(4)),
                           "%s · date=%s" % (m.group(0), page_date))
        m = _RE_TT_OPEN_MARK_KAIGYO.search(desc)
        if m:
            return _result(kind, url, _hm(m.group(1), m.group(2)), _hm(m.group(3), m.group(4)),
                           "%s · date=%s" % (m.group(0), page_date))
        m = _RE_OPEN_START.search(desc) or _RE_OPEN_START_LOOSE.search(desc)
        if m:
            return _result(kind, url, _hm(m.group(1), m.group(2)), _hm(m.group(3), m.group(4)),
                           "%s · date=%s" % (m.group(0), page_date))
        m = _RE_OPEN_MARK.search(desc)
        if m:
            open_t = _hm(m.group(1), m.group(2))
            mic = _RE_MIC_START.search(desc, m.end())
            start_t = _hm(mic.group(1), mic.group(2)) if mic else ""
            if start_t and _minutes(start_t) < _minutes(open_t):
                start_t = ""
            return _result(kind, url, open_t, start_t, "%s · date=%s" % (m.group(0), page_date))
    return {}


def _official_links_from_idolgenba(raw: str) -> list:
    """idolgenba 상세 페이지가 가리키는 공식 링크(TimeTree·TIGET·LivePocket·TicketDive)만 뽑는다."""
    out = []
    for m in _RE_HREF.finditer(raw or ""):
        u = html_lib.unescape(m.group(1)).strip()
        if not u or u in out:
            continue
        if (_URL_TIMETREE.match(u) or _URL_TIGET.match(u) or _URL_LIVEPOCKET.match(u)
                or _URL_TICKETDIVE.match(u)):
            out.append(u)
    return out


def _default_fetch(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja,en;q=0.7"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
        return data.decode(charset, errors="ignore")


def _load_json(path, default):
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
        return doc if isinstance(doc, dict) else default
    except Exception:  # noqa: BLE001 - 파일이 없거나 깨져도 훅은 계속
        return default


def _has_time(ev: dict) -> bool:
    if not isinstance(ev, dict):
        return False
    if str(ev.get("openTime") or "").strip() or str(ev.get("startTime") or "").strip():
        return True
    if str(ev.get("timeText") or "").strip():
        return True
    if str(ev.get("t0") or "").strip() or str(ev.get("t1") or "").strip():
        return True
    return bool(re.search(r"\d{1,2}:\d{2}", str(ev.get("time") or "")))


def is_missing_candidate(ev: dict, today_iso: str, days: int = DEFAULT_DAYS) -> bool:
    """D-0~D-3 · 한국 자동수집 제외 · 시각이 빈 공연인가."""
    if not isinstance(ev, dict):
        return False
    eid = str(ev.get("id") or "").strip()
    start = str(ev.get("start") or "").strip()
    if not eid or not start:
        return False
    try:
        today = datetime.date.fromisoformat(today_iso)
        d0 = datetime.date.fromisoformat(start)
    except ValueError:
        return False
    if not (today <= d0 <= today + datetime.timedelta(days=days)):
        return False
    if str(ev.get("region") or "").strip() == "korea":
        return False
    if str(ev.get("cat") or "").strip() == "kpop":
        return False
    return not _has_time(ev)


def discover_candidate_urls(event_id: str, data_dir: str, fetch=None, sleep: float = 0.0) -> list:
    """이벤트의 공개 ticketLinks · (idolgenba 상세가 가리키는) 공식 티켓·캘린더 링크 목록."""
    portal_doc = _load_json(os.path.join(data_dir, "idol_portal_events.json"), {})
    pby = {str(e.get("id") or ""): e for e in (portal_doc.get("events") or []) if isinstance(e, dict)}
    ev = pby.get(event_id) or {}
    urls = []

    def add(u):
        u = str(u or "").strip()
        if not u or u in urls:
            return
        if (_URL_TIGET.match(u) or _URL_LIVEPOCKET.match(u) or _URL_TICKETDIVE.match(u)
                or _URL_TIMETREE.match(u)):
            urls.append(u)

    detail = str(ev.get("detailUrl") or "").strip()
    add(detail)
    for t in ev.get("ticketLinks") or []:
        if isinstance(t, dict):
            add(t.get("url"))
    if _URL_IDOLGENBA.match(detail) and fetch is not None:
        if sleep:
            time.sleep(sleep)
        try:
            raw = fetch(detail) or ""
        except Exception:  # noqa: BLE001 - 상세 페이지를 못 받아도 계속
            raw = ""
        for u in _official_links_from_idolgenba(raw):
            add(u)
    return urls


def load_store(data_dir: str) -> dict:
    doc = _load_json(os.path.join(data_dir, STORE_REL), {})
    entries = doc.get("entries") if isinstance(doc.get("entries"), dict) else {}
    checked = doc.get("checked") if isinstance(doc.get("checked"), dict) else {}
    return {"schema": 1, "note": STORE_NOTE, "entries": entries, "checked": checked}


STORE_NOTE = ("오시스테 빈 시각 자동 보충 저장소 — scripts/oshiste_time_autofill.py 가 공식 페이지"
              " HTML/JSON-LD 에서 파싱한 OPEN/START. sync_idol_stay.apply_time_autofill() 이"
              " 수동 패치 뒤 빈 시각 공연에만 적용한다.")


def save_store(data_dir: str, store: dict) -> bool:
    """정렬된 JSON 으로 저장. 바뀐 게 없으면 쓰지 않는다 → 같은 데이터면 git diff 0."""
    out = {
        "schema": 1,
        "note": STORE_NOTE,
        "entries": {k: store["entries"][k] for k in sorted(store.get("entries") or {})},
        "checked": {k: store["checked"][k] for k in sorted(store.get("checked") or {})},
    }
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    path = os.path.join(data_dir, STORE_REL)
    try:
        with open(path, encoding="utf-8") as handle:
            if handle.read() == text:
                return False
    except FileNotFoundError:
        pass
    os.makedirs(data_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return True


def apply_time_autofill(events: list, entries: dict = None, data_dir: str = None) -> int:
    """자동 보충 저장소의 값을 '시각이 빈 공연'에만 적용한다(제자리 수정). 바뀐 건수 반환.

    수동 확인값(EVENT_FIELD_PATCHES)·소스 보강이 이미 채운 시각은 건드리지 않는다.
    """
    if entries is None:
        if data_dir is None:
            return 0
        entries = load_store(data_dir).get("entries") or {}
    changed = 0
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        eid = str(ev.get("id") or "")
        ent = entries.get(eid)
        if not ent or _has_time(ev):
            continue
        open_t = str(ent.get("openTime") or "").strip()
        start_t = str(ent.get("startTime") or "").strip()
        if not _valid_time(open_t, start_t):
            continue
        text = str(ent.get("timeText") or "").strip()
        if not text:
            text = ("OPEN %s / START %s" % (open_t, start_t)) if (open_t and start_t) else \
                ("START %s" % start_t if start_t else "OPEN %s" % open_t)
        new_vals = {"time": text, "timeJa": text, "openTime": open_t, "startTime": start_t, "timeText": text}
        if any(ev.get(k) != v for k, v in new_vals.items()):
            ev.update(new_vals)
            changed += 1
    return changed


def refresh(events: list, today_iso: str, data_dir: str, fetcher=None, sleep: float = 1.0,
            force: bool = False, days: int = DEFAULT_DAYS, max_events: int = 60) -> dict:
    """빈 시각 공연을 찾아 공식 페이지를 받고 파싱해 저장소에 누적한다. → 요약 dict."""
    fetch = fetcher or _default_fetch
    store = load_store(data_dir)
    entries, checked = store["entries"], store["checked"]
    cands = [ev for ev in (events or []) if is_missing_candidate(ev, today_iso, days=days)]
    cands.sort(key=lambda e: (str(e.get("start") or ""), str(e.get("id") or "")))
    cand_ids = {str(e.get("id")) for e in cands}
    found, tried, stubbed = [], [], []
    for ev in cands:
        eid = str(ev.get("id") or "")
        if eid in entries:
            continue
        if not force and str(checked.get(eid) or "") == today_iso:
            continue
        if len(tried) >= max_events:
            break
        tried.append(eid)
        hit = {}
        for url in discover_candidate_urls(eid, data_dir, fetch=fetch, sleep=sleep):
            if sleep:
                time.sleep(sleep)
            try:
                raw = fetch(url) or ""
            except Exception:  # noqa: BLE001 - 한 페이지 실패는 다음 후보로
                raw = ""
            hit = parse_official_html(url, raw, expected_date=str(ev.get("start") or "") or None)
            if hit:
                break
        if hit:
            hit["start"] = str(ev.get("start") or "")
            entries[eid] = hit
            checked.pop(eid, None)
            found.append(eid)
        else:
            checked[eid] = today_iso
            stubbed.append(eid)
    # 현재 빈 공연 목록에서 빠진 checked(해결됨·종료)는 정리한다 — entries 는 남긴다(적용 유지).
    store["checked"] = {k: v for k, v in checked.items() if k in cand_ids and k not in entries}
    changed = save_store(data_dir, store)
    applied = apply_time_autofill(events, entries)
    return {"candidates": len(cands), "found": found, "tried": len(tried), "unconfirmed": stubbed,
            "applied": applied, "storeChanged": changed, "entries": len(entries)}


def _events_from_planner(data_dir: str) -> list:
    doc = _load_json(os.path.join(data_dir, "idol_planner_events.json"), {})
    out = []
    for e in doc.get("events") or []:
        if not isinstance(e, dict):
            continue
        out.append({"id": e.get("id"), "start": e.get("start"), "region": e.get("region"),
                    "cat": e.get("cat"), "t0": e.get("t0") or "", "t1": e.get("t1") or ""})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 빈 시각 자동 보충 훅 (공식 HTML/JSON-LD 안전 파서)")
    ap.add_argument("--data-dir", default=os.path.join(HERE, "..", "data"))
    ap.add_argument("--today", default=None, help="YYYY-MM-DD (기본: 오늘 JST)")
    ap.add_argument("--force", action="store_true", help="오늘 이미 시도한 공연도 다시 받는다")
    ap.add_argument("--dry-run", action="store_true", help="네트워크 없이 저장소 요약만")
    ap.add_argument("--sleep", type=float, default=1.0)
    args = ap.parse_args(argv)
    today_iso = args.today or datetime.datetime.now(JST).date().isoformat()
    if args.dry_run:
        store = load_store(args.data_dir)
        events = _events_from_planner(args.data_dir)
        cands = [e for e in events if is_missing_candidate(e, today_iso)]
        print("TIME_AUTOFILL dry-run today=%s candidates=%d entries=%d checked=%d" % (
            today_iso, len(cands), len(store["entries"]), len(store["checked"])))
        for e in cands:
            print("  MISSING %s %s" % (e["id"], e["start"]))
        return 0
    events = _events_from_planner(args.data_dir)
    res = refresh(events, today_iso, args.data_dir, sleep=args.sleep, force=args.force)
    print("TIME_AUTOFILL today=%s candidates=%d tried=%d found=%d unconfirmed=%d entries=%d store=%s" % (
        today_iso, res["candidates"], res["tried"], len(res["found"]), len(res["unconfirmed"]),
        res["entries"], "changed" if res["storeChanged"] else "same"))
    for eid in res["found"]:
        print("  FOUND %s" % eid)
    for eid in res["unconfirmed"]:
        print("  UNCONFIRMED %s" % eid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
