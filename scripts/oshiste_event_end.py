#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 공연 실제 종료 시각(Asia/Tokyo) — 서버·프론트 공용 단일 규칙.

자정(2027-01-01 00:00 JST)을 넘겨 이어지는 연말 카운트다운·새벽 공연이
자정과 함께 목록에서 사라지지 않도록, '종료일(end)'이 아니라 **실제 종료 시각**으로
종료 여부를 판정한다.

규칙 (프론트 idol-stay.html 의 eventEndMs 와 같은 규칙):
  1) 여러 날 공연(end > start): 마지막 날 23:59:59 (기존 규칙 그대로).
  2) 단발 공연 + 명시된 종료 시각(endTime/closeTime/timeText CLOSE·終演·END·범위, 또는
     플래너의 t1Verified=true 인 t1):
       - '27:30'·'24:30' 처럼 24시 이상 표기 → 그날 00:00 + 분(다음 날 03:30·00:30).
       - 시작보다 이른 종료 시각은 자정 넘김 롤오버로 본다('START 23:00 / CLOSE 00:30',
         'START 26:20 / CLOSE 03:30'). 단 낮 공연(시작 18시 전, 종료 06시 이후)의 모순된 값은
         종료 시각이 없는 것으로 보고 아래 3) 기본 규칙을 쓴다.
  3) 종료 시각 미정:
       - 시작 시각이 심야·새벽(22:00 이후 시작 또는 자정 넘김 표기·새벽 시작) → 시작 + 3시간.
       - 제목에 카운트다운 표기가 있고 18:00 이후 시작 → 시작+3시간과 다음 날 00:30 중 늦은 쪽.
       - 그 밖 → 시작 + 2시간, 단 같은 날 23:59:59 상한(기존 규칙 그대로).
       - 시작 시각 자체가 없으면: 카운트다운 제목이면 다음 날 00:30, 아니면 그날 23:59:59.
"""
from __future__ import annotations

import datetime
import re

JST = datetime.timezone(datetime.timedelta(hours=9))

_EXACT_CLOCK = re.compile(r"^(\d{1,2}):(\d{2})$")
_END_MARK = re.compile(
    r"(?:CLOSE|END|終演(?:予定|時刻|時間)?|終了(?:予定|時刻|時間)?)\s*[:：]?\s*(\d{1,2}):(\d{2})", re.I)
_RANGE_SRC = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*[–—〜~-]\s*(\d{1,2}):(\d{2})\s*$")
_START_MARK = re.compile(r"(?:START|開演(?:時間)?)\s*[:：]?\s*(\d{1,2}):(\d{2})", re.I)
_OVERNIGHT_TITLE = re.compile(r"カウントダウン|ｶｳﾝﾄﾀﾞｳﾝ|countdown|年越し|年越|年またぎ", re.I)


def clock_minutes(value) -> int | None:
    """'HH:MM' (24시 이상 표기 허용: 27:30 → 1650분) → 0시 기준 분. 아니면 None."""
    m = _EXACT_CLOCK.match(str(value or "").strip())
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 47 or mi > 59:
        return None
    return h * 60 + mi


def _fmt_clock(total_minutes: int) -> str:
    return "%02d:%02d" % (total_minutes // 60, total_minutes % 60)


def _is_planner_record(ev: dict) -> bool:
    """planner 색인 레코드(artistKo·t1 보유)인지 — planner 의 t1 은 미검증이면 '시작+2시간 가정'이다."""
    return "artistKo" in ev and "t1" in ev


def start_clock(ev: dict) -> str:
    """공연 시작 시각 'HH:MM' (24시 이상 허용). 없으면 ''."""
    if not isinstance(ev, dict):
        return ""
    for key in ("t0", "startTime", "openTime"):
        m = clock_minutes(ev.get(key))
        if m is not None:
            return _fmt_clock(m)
    src = " ".join(str(ev.get(k) or "").strip() for k in ("timeText", "time", "timeKo", "timeJa") if ev.get(k))
    if not src:
        return ""
    starts = [clock_minutes("%s:%s" % (m.group(1), m.group(2))) for m in _START_MARK.finditer(src)]
    starts = [x for x in starts if x is not None]
    if starts:
        return _fmt_clock(starts[0])
    # 시작 표기 없이 첫 HH:MM 을 시작으로 (ics_clock_range 와 같은 태도)
    times = [clock_minutes("%s:%s" % (m.group(1), m.group(2)))
             for m in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", src)]
    times = [x for x in times if x is not None]
    if times:
        return _fmt_clock(times[0])
    return ""


def explicit_end_clock(ev: dict) -> str:
    """데이터에 **직접 적힌** 종료 시각만 'HH:MM'(24시 이상 허용). 없으면 ''."""
    if not isinstance(ev, dict):
        return ""
    if _is_planner_record(ev):
        # 플래너 레코드는 t1Verified=True 인 t1 만 '데이터에 적힌 종료 시각'.
        if ev.get("t1Verified"):
            m = clock_minutes(ev.get("t1"))
            if m is not None:
                return _fmt_clock(m)
        return ""
    for key in ("endTime", "closeTime", "t1"):
        m = clock_minutes(ev.get(key))
        if m is not None:
            return _fmt_clock(m)
    for src in (str(ev.get("timeText") or "").strip(), str(ev.get("time") or "").strip(),
                str(ev.get("timeJa") or "").strip(), str(ev.get("timeKo") or "").strip()):
        if not src:
            continue
        mm = _END_MARK.search(src)
        if mm:
            m = clock_minutes("%s:%s" % (mm.group(1), mm.group(2)))
            if m is not None:
                return _fmt_clock(m)
        rng = _RANGE_SRC.match(src)
        if rng:
            a = clock_minutes("%s:%s" % (rng.group(1), rng.group(2)))
            b = clock_minutes("%s:%s" % (rng.group(3), rng.group(4)))
            if a is not None and b is not None and b > a:
                return _fmt_clock(b)
    return ""


def is_overnight_title(ev: dict) -> bool:
    """제목·투어명에 카운트다운/연말 카운트다운 표기가 있는지."""
    if not isinstance(ev, dict):
        return False
    parts = [ev.get(k) for k in ("artist", "artistJa", "artistKo", "tour", "tourJa", "tourKo", "title", "name")]
    return any(_OVERNIGHT_TITLE.search(str(p)) for p in parts if p)


def _base(day: datetime.date) -> datetime.datetime:
    return datetime.datetime(day.year, day.month, day.day, tzinfo=JST)


def _day_end(day: datetime.date) -> datetime.datetime:
    return datetime.datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=JST)


def _next_midnight_half(day: datetime.date) -> datetime.datetime:
    nxt = day + datetime.timedelta(days=1)
    return datetime.datetime(nxt.year, nxt.month, nxt.day, 0, 30, 0, tzinfo=JST)


def effective_end_dt(ev: dict) -> datetime.datetime | None:
    """공연의 실제 종료 시각(JST aware datetime). 날짜를 못 읽으면 None."""
    if not isinstance(ev, dict):
        return None
    start_s = str(ev.get("start") or "").strip()[:10]
    end_s = str(ev.get("end") or start_s).strip()[:10] or start_s
    try:
        sd = datetime.date.fromisoformat(start_s)
        ed = datetime.date.fromisoformat(end_s)
    except ValueError:
        return None
    if ed < sd:
        ed = sd
    if ed > sd:
        return _day_end(ed)

    base = _base(sd)
    t0 = clock_minutes(start_clock(ev))
    t1 = clock_minutes(explicit_end_clock(ev))
    start_dt = base + datetime.timedelta(minutes=t0) if t0 is not None else None

    if t1 is not None:
        end_dt = base + datetime.timedelta(minutes=t1)
        if t1 >= 24 * 60:
            return end_dt                       # '27:30' = 다음 날 03:30
        if start_dt is not None:
            if end_dt > start_dt:
                return end_dt
            # 자정 넘김 롤오버('START 23:00 / CLOSE 00:30' · 'START 26:20 / CLOSE 03:30')
            start_h = start_dt.hour
            if (t1 < 6 * 60 or (t0 is not None and t0 // 60 >= 18) or start_h >= 18 or (t0 is not None and t0 >= 24 * 60)) \
                    and end_dt + datetime.timedelta(days=1) > start_dt:
                return end_dt + datetime.timedelta(days=1)
            # 낮 공연의 모순된 종료 시각 — 없는 것으로 보고 기본 규칙으로
        else:
            return end_dt

    cd = is_overnight_title(ev)
    if start_dt is None:
        return _next_midnight_half(sd) if cd else _day_end(sd)
    start_h = start_dt.hour
    if (t0 is not None and t0 >= 22 * 60) or start_h >= 22 or start_h < 6:
        return start_dt + datetime.timedelta(hours=3)      # 심야·새벽 시작 — 안전 종료 시작+3시간
    if cd and start_h >= 18:
        return max(start_dt + datetime.timedelta(hours=3), _next_midnight_half(sd))
    return min(start_dt + datetime.timedelta(hours=2), _day_end(sd))


def effective_end_date(ev: dict) -> datetime.date | None:
    dt = effective_end_dt(ev)
    return dt.date() if dt is not None else None


def effective_end_iso(ev: dict) -> str:
    """'2027-01-01T03:30+09:00' 형식. 날짜를 못 읽으면 ''."""
    dt = effective_end_dt(ev)
    return dt.isoformat(timespec="minutes") if dt is not None else ""


def ended_before_day(ev: dict, today: datetime.date) -> bool:
    """실제 종료일(JST)이 today 보다 이전인가 — 종료된 공연 판정."""
    d = effective_end_date(ev)
    if d is not None:
        return d < today
    end_s = str(ev.get("end") or ev.get("start") or "")
    return bool(end_s) and end_s < today.isoformat()


def ended_by_now(ev: dict, now: datetime.datetime) -> bool:
    """실제 종료 시각이 now(aware JST) 이전인가."""
    dt = effective_end_dt(ev)
    if dt is None:
        return ended_before_day(ev, now.astimezone(JST).date())
    if now.tzinfo is None:
        now = now.replace(tzinfo=JST)
    return now >= dt
