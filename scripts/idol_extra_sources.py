# -*- coding: utf-8 -*-
"""오시스테(推しステ) 추가 자동 수집 소스 — 티켓 플랫폼 + 주요 회장 공식 스케줄.

GitHub Actions(크레딧 0)에서 plain HTTP GET만으로 파싱 가능한 공개 페이지만 다룬다.
- 로그인·CAPTCHA·헤드리스 브라우저가 필요한 사이트(LivePocket, e+, ローチケ, ぴあ,
  Tower Records, HMV 등)는 넣지 않는다.
- 소스 하나가 실패해도 나머지로 계속 진행한다(소스 단위 try/except).
- 수집 결과는 sync_idol_stay.collect_portal_sources 가 기존 포털과 같은 rec 형식으로 합쳐
  build_portal_events 의 중복 제거를 거친다.
"""
from __future__ import annotations

import datetime
import html
import json
import os
import re
import time
import unicodedata
import urllib.request

JST = datetime.timezone(datetime.timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; oshiste-sync/1.0; +https://oshiste.com/)"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- 아이돌 판별(관련 팀명 또는 키워드) -----------------------------------------
_IDOL_KW = re.compile(
    r"アイドル|対バン|対バンライブ|定期公演|生誕祭|生誕ライブ|生誕公演|生誕|学園|ガールズ|"
    r"女子|フェス|FES|フェスティバル|サーキット|CIRCUIT|推し|卒業公演|卒業ライブ|"
    r"ワンマンライブ|ワンマンLIVE|ワンマン公演|お披露目|"
    r"デビューライブ|デビュー公演|デビューLIVE|IDOL|Idol|idol|TIF|mini ?TIF|乙女|少女|♡|"
    r"BIRTHDAY|バースデー|撮影会|チェキ|アイドルフェス|はばフェス|推し活"
)
# 오탐(개그·연극·세미나)을 막는 반대 신호 — 키워드가 있어도 이 단어가 제목에 있으면 뺀다.
_NOT_IDOL = re.compile(r"お笑い|演劇|ミュージカル|落語|コメディ|芝居|セミナー|商談会|見本市|展示会|スポーツ|公式戦|プロレス|格闘技|花火大会|マラソン")


def _load_team_names() -> set:
    """data/idol_teams.json 의 아이돌 팀명(target_type=idol) 집합 — 출연진 매칭용.
    아티스트·밴드(target_type=artist) 행은 넣지 않는다(록 밴드가 아이돌 이벤트로 새지 않게).
    """
    out = set()
    try:
        with open(os.path.join(BASE, "data", "idol_teams.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        for t in (doc.get("teams") or []):
            if not isinstance(t, dict):
                continue
            if str(t.get("target_type") or "").strip().lower() != "idol":
                continue
            for k in ("name", "nameKo"):
                v = str(t.get(k) or "").strip()
                if len(v) >= 3:
                    out.add(v)
    except Exception:  # noqa: BLE001
        pass
    return out


def _team_in_text(nm: str, text: str) -> bool:
    if nm.isascii():
        return re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(nm), text, re.I) is not None
    return nm in text


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def is_idol_relevant(text: str, team_names: set, strict: bool = False) -> bool:
    """아이돌 관련 공연인지 판정. strict=True(회장 공식 스케줄)이면 ASCII 팀명은
    우연히 겹치기 쉬워(예: 'Unity') 쓰지 않고 일본어 팀명·강한 키워드만 쓴다."""
    t = text or ""
    if _NOT_IDOL.search(t):
        return False
    if _IDOL_KW.search(t):
        return True
    if team_names:
        for nm in team_names:
            if strict and nm.isascii():
                continue
            if _team_in_text(nm, t):
                return True
    return False


def _clean(fragment: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment or "", flags=re.S)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def http_get(url: str, timeout: int = 20, encoding: str | None = None) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "ja"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    if encoding:
        return raw.decode(encoding, "replace")
    return raw.decode("utf-8", "replace")


def _hhmm(s: str) -> str:
    m = re.search(r"(\d{1,2})[:：](\d{2})", s or "")
    if not m:
        return ""
    h, mi = int(m.group(1)), m.group(2)
    if 0 <= h <= 29:
        return "%02d:%s" % (h % 24 if h < 24 else h, mi) if h < 24 else "24+%02d:%s" % (h - 24, mi)
    return ""


def _iso(d: datetime.date) -> str:
    return d.isoformat()


# --------------------------------------------------------------------------- TicketDive
def ticketdive_venues() -> dict:
    """TicketDive 상세 페이지(공식 티켓 페이지) 표시용 — 이벤트 URL → 확정 필드."""
    return {}


def parse_ticketdive_search(text: str, today: datetime.date, horizon: int, regions=("osaka", "kobe")) -> list:
    """ticketdive.com/search?q=… 의 __NEXT_DATA__(SSR JSON) → rec 목록."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', text or "", re.S)
    if not m:
        return []
    try:
        doc = json.loads(m.group(1))
        pp = doc["props"]["pageProps"]["__superjsonProps"]["json"]
        events = pp.get("eventList") or []
    except Exception:  # noqa: BLE001
        return []
    out = []
    last = today + datetime.timedelta(days=horizon)
    for e in events:
        try:
            url_key = str(e.get("url") or "").strip()
            title = _clean(str(e.get("title") or ""))
            venue = _clean(str(e.get("venueName") or ""))
            if not url_key or not title or not venue:
                continue
            if any(w in venue for w in ("付近", "非公開", "会場詳細", "オンライン")):
                continue
            sd = str(e.get("startEventDate") or "")
            if not sd:
                continue
            dt = datetime.datetime.fromisoformat(sd.replace("Z", "+00:00")).astimezone(JST)
            d = dt.date()
            if d < today or d > last:
                continue
            region = classify_region_local(venue + " " + title)
            if regions and region not in regions:
                continue
            performers = [str(p.get("name") or "").strip() for p in (e.get("performers") or [])
                          if isinstance(p, dict) and p.get("name")]
            rec = {
                "source": "ticketdive",
                "date": _iso(d),
                "detailUrl": "https://ticketdive.com/event/%s" % url_key,
                "title": title,
                "venue": venue,
                "startTime": dt.strftime("%H:%M") if dt.strftime("%H:%M") != "00:00" else "",
                "lineup": performers[:30],
                "ticketLinks": [{"label": "티켓", "url": "https://ticketdive.com/event/%s" % url_key}],
                "region": region,
                "long": True,
                "salesStatus": str(e.get("salesStatus") or ""),
            }
            if rec["startTime"]:
                rec["timeText"] = "START %s" % rec["startTime"]
            out.append(rec)
        except Exception:  # noqa: BLE001
            continue
    return out


def fetch_ticketdive_detail(url: str, timeout: int = 20) -> dict:
    """TicketDive 이벤트 상세(__NEXT_DATA__) → 확정된 판매 개시일 등."""
    text = http_get(url, timeout=timeout)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', text, re.S)
    if not m:
        return {}
    try:
        pp = json.loads(m.group(1))["props"]["pageProps"]["__superjsonProps"]["json"]
        ed = pp.get("eventDetail") or {}
    except Exception:  # noqa: BLE001
        return {}
    infos = ed.get("ticketInfoList") or []
    first_starts = []
    for ti in infos:
        if not isinstance(ti, dict):
            continue
        if str(ti.get("receptionType") or "") != "first":
            continue
        sa = str(ti.get("startApply") or "")
        if sa:
            try:
                dt = datetime.datetime.fromisoformat(sa.replace("Z", "+00:00")).astimezone(JST)
                first_starts.append(dt.date().isoformat())
            except Exception:  # noqa: BLE001
                pass
    stages = []
    for st in (ed.get("stages") or []):
        if not isinstance(st, dict):
            continue
        stages.append({
            "name": str(st.get("stageName") or ""),
            "open": str(st.get("openVenue") or ""),
            "start": str(st.get("startStage") or ""),
            "venue": _clean(str((st.get("venue") or {}).get("name") or "")),
        })
    return {
        "saleStart": min(first_starts) if first_starts else "",
        "stages": stages,
        "name": _clean(str((ed.get("event") or {}).get("name") or "")),
    }


def apply_ticketdive_enrichment(events: list, today: datetime.date, now: datetime.datetime,
                                cache_path: str, budget: int = 10, ttl_hours: float = 24.0) -> tuple:
    """TicketDive 링크가 있는 이벤트에 확정된 판매 개시일(ticketSaleStart)을 보강한다.

    - 상세 페이지 JSON의 일반 선착 판매(receptionType=first) startApply(일본 시간 날짜)만 사용.
    - lottery(추첨) 시작일은 일반 판매 개시일이 아니므로 쓰지 않는다.
    - 결과는 cache_path 에 저장해 24시간 재사용(같은 페이지 반복 요청 금지).
    """
    try:
        with open(cache_path, encoding="utf-8") as fh:
            cache = json.load(fh)
        if not isinstance(cache, dict):
            cache = {}
    except Exception:  # noqa: BLE001
        cache = {}
    entries = cache.get("entries") if isinstance(cache.get("entries"), dict) else {}
    out = {"enriched": 0, "fetched": 0, "failed": 0, "cached": 0, "budget_left": budget}
    last = today + datetime.timedelta(days=30)
    candidates = []
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        start = str(ev.get("start") or "")
        if not start or start < today.isoformat() or start > last.isoformat():
            continue
        if ev.get("ticketSaleStart"):
            continue
        url = _ticketdive_url(ev)
        if not url:
            continue
        candidates.append((ev, url))
    for ev, url in candidates:
        ent = entries.get(url)
        fresh = False
        if isinstance(ent, dict) and ent.get("fetchedAt"):
            try:
                at = datetime.datetime.fromisoformat(ent["fetchedAt"])
                if at.tzinfo is None:
                    at = at.replace(tzinfo=JST)
                fresh = (now - at).total_seconds() < ttl_hours * 3600
            except Exception:  # noqa: BLE001
                fresh = False
        if not fresh and out["fetched"] < budget:
            out["fetched"] += 1
            try:
                info = fetch_ticketdive_detail(url, timeout=15)
                ent = {"fetchedAt": now.isoformat(timespec="seconds"),
                       "saleStart": info.get("saleStart") or ""}
                entries[url] = ent
                time.sleep(0.6)
            except Exception:  # noqa: BLE001
                out["failed"] += 1
                continue
        if isinstance(ent, dict) and ent.get("saleStart") and re.match(r"^\d{4}-\d{2}-\d{2}", ent["saleStart"]):
            ev["ticketSaleStart"] = ent["saleStart"][:10]
            out["enriched"] += 1
            out["cached" if fresh else "fetched"] += 0
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    return out, text


def _ticketdive_url(ev: dict) -> str:
    urls = []
    for l in (ev.get("ticketLinks") or []):
        if isinstance(l, dict) and l.get("url"):
            urls.append(str(l["url"]))
    for k in ("ticketUrl", "ticketURL"):
        if ev.get(k):
            urls.append(str(ev[k]))
    for u in urls:
        if "ticketdive.com/event/" in u:
            return u.split("#")[0].split("?")[0]
        if "t-dv.com/" in u:
            return u
    return ""


# --------------------------------------------------------------------------- TIGET
def parse_tiget_list(text: str, today: datetime.date, horizon: int, regions=("osaka", "kobe")) -> list:
    """tiget.net/events?q[words]=… 카드(서버 렌더 HTML) → rec 목록(회장은 상세에서 채움)."""
    out = []
    last = today + datetime.timedelta(days=horizon)
    for m in re.finditer(r'<a class="c-event-card[^"]*pg-events-index__card" href="/events/(\d+)">(.*?)</a>', text or "", re.S):
        eid, blk = m.group(1), m.group(2)
        try:
            title_m = re.search(r'c-event-card__title">(.*?)</div>', blk, re.S)
            date_m = re.search(r'c-event-card__meta-label">開催</div><div class="c-event-card__meta-value">(.*?)</div>', blk, re.S)
            place_m = re.search(r'c-event-card__meta-label">場所</div><div class="c-event-card__meta-value">(.*?)</div>', blk, re.S)
            perf_m = re.search(r'c-event-card__meta-label">出演</div><div class="c-event-card__meta-value">(.*?)</div>', blk, re.S)
            title = _clean(title_m.group(1)) if title_m else ""
            dtext = _clean(date_m.group(1)) if date_m else ""
            place = _clean(place_m.group(1)) if place_m else ""
            perf = _clean(perf_m.group(1)) if perf_m else ""
            dm = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", dtext)
            if not title or not dm:
                continue
            d = datetime.date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
            if d < today or d > last:
                continue
            if place and place not in ("大阪府", "兵庫県"):
                continue
            region = "kobe" if place == "兵庫県" else ("osaka" if place == "大阪府" else classify_region_local(title + " " + perf))
            if regions and region not in regions:
                continue
            out.append({
                "source": "tiget",
                "date": _iso(d),
                "detailUrl": "https://tiget.net/events/%s" % eid,
                "title": title,
                "venue": "",
                "venuePrefecture": place,
                "lineup": [x.strip() for x in perf.split(" / ") if x.strip()][:30],
                "region": region,
                "long": True,
                "tigetId": eid,
            })
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_tiget_detail(text: str) -> dict:
    """TIGET 이벤트 상세: JSON-LD Event(회장·시작시각) + 'HH:MM開場 / HH:MM開演'."""
    out = {}
    for m in re.finditer(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', text or "", re.S):
        try:
            doc = json.loads(m.group(1), strict=False)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(doc, dict) and doc.get("@type") == "Event":
            loc = doc.get("location") or {}
            out["title"] = _clean(str(doc.get("name") or ""))
            out["venue"] = _clean(str(loc.get("name") or "")) if isinstance(loc, dict) else ""
            out["startDate"] = str(doc.get("startDate") or "")
            break
    t = _clean(text)
    om = re.search(r"(\d{1,2}):(\d{2})\s*開場\s*/?\s*(\d{1,2}):(\d{2})\s*開演", t)
    if om:
        out["openTime"] = "%02d:%s" % (int(om.group(1)), om.group(2))
        out["startTime"] = "%02d:%s" % (int(om.group(3)), om.group(4))
    else:
        om2 = re.search(r"(\d{1,2}):(\d{2})\s*開演", t)
        if om2:
            out["startTime"] = "%02d:%s" % (int(om2.group(1)), om2.group(2))
    return out


# --------------------------------------------------------------------------- 회장 공식 스케줄
def parse_gorilla_month(text: str, y: int, m: int) -> list:
    out = []
    for m_ in re.finditer(r'<li id="post-(\d+)"[^>]*article-schedule_lists__item[^>]*>(.*?)(?=<li id="post-|</ul>|\Z)', text or "", re.S):
        pid, blk = m_.group(1), m_.group(2)
        try:
            dm = re.search(r'<time class="date">\s*(\d{4})\.(\d{1,2})\.(\d{1,2})', blk)
            tm = re.search(r'<h3 class="post_title">\s*<a href="([^"]+)">(.*?)</a>', blk, re.S)
            if not dm or not tm:
                continue
            d = datetime.date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
            href = html.unescape(tm.group(1))
            inner = tm.group(2)
            span = re.search(r"<span>(.*?)</span>", inner, re.S)
            lineup = [x.strip() for x in _clean(span.group(1)).split(" / ") if x.strip()] if span else []
            title = _clean(re.sub(r"<span>.*?</span>", "", inner, flags=re.S))
            open_t = start_t = ""
            om = re.search(r'<dt[^>]*>OPEN</dt>\s*<dd[^>]*>([^<]+)</dd>', blk)
            sm = re.search(r'<dt[^>]*>START</dt>\s*<dd[^>]*>([^<]+)</dd>', blk)
            if om:
                open_t = _hhmm(om.group(1))
            if sm:
                start_t = _hhmm(sm.group(1))
            out.append({"source": "gorilla", "date": _iso(d), "detailUrl": href, "title": title,
                        "venue": "GORILLA HALL OSAKA", "openTime": open_t, "startTime": start_t,
                        "lineup": lineup[:30], "region": "osaka", "long": True, "_text": _clean(blk)})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_zepp_month(text: str, venue: str, source: str = "zepp") -> list:
    out = []
    blocks = re.split(r'(?=<a class="sch-content[^"]*" href=)', text or "")
    for blk in blocks:
        if not blk.startswith('<a class="sch-content'):
            continue
        try:
            hm = re.match(r'<a class="sch-content[^"]*" href="([^"]+)"', blk)
            if not hm:
                continue
            href = html.unescape(hm.group(1))
            ym = re.search(r'sch-content-date__year">\s*(\d{4})', blk)
            mm = re.search(r'sch-content-date__month">\s*(\d{1,2})\.(\d{1,2})', blk)
            if not ym or not mm:
                continue
            d = datetime.date(int(ym.group(1)), int(mm.group(1)), int(mm.group(2)))
            perf_m = re.search(r'sch-content-text__performer">(.*?)</h2>', blk, re.S)
            ttl_m = re.search(r'sch-content-text__ttl">(.*?)</h3>', blk, re.S)
            performer = _clean(perf_m.group(1)) if perf_m else ""
            title = _clean(ttl_m.group(1)) if ttl_m else ""
            full_title = (performer + " — " + title).strip(" —") if performer and title and performer != title else (title or performer)
            if not full_title:
                continue
            opens = re.findall(r'sch-content-text-date__open">\s*([\d:]+)', blk)
            starts = re.findall(r'sch-content-text-date__start">\s*([\d:]+)', blk)
            out.append({"source": source, "date": _iso(d), "detailUrl": href, "title": full_title,
                        "venue": venue, "openTime": _hhmm(opens[0]) if opens else "",
                        "startTime": _hhmm(starts[0]) if starts else "",
                        "lineup": [performer] if performer else [], "region": "osaka", "long": True,
                        "_text": _clean(blk)})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_namba_hatch(text: str, y: int, m: int) -> list:
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", text or "", re.S):
        try:
            dm = re.search(r"<th>\s*(\d{1,2})/(\d{1,2})<br>", tr)
            if not dm:
                continue
            d = datetime.date(y, int(dm.group(1)), int(dm.group(2)))
            am = re.search(r'eventArtist">(.*?)</div>', tr, re.S)
            tm = re.search(r'eventTitle">(.*?)</div>', tr, re.S)
            artist = _clean(am.group(1)) if am else ""
            title = _clean(tm.group(1)) if tm else ""
            full = (artist + " " + title).strip() if artist and title and artist != title else (artist or title)
            if not full or full in ("FC公演", "PRIVATE"):
                continue
            om = re.search(r"eventOpen\">(.*?)</div>", tr, re.S)
            otext = _clean(om.group(1)) if om else ""
            op = _hhmm(re.search(r"([\d:]+)\s*Open", otext).group(1)) if re.search(r"([\d:]+)\s*Open", otext) else ""
            st = _hhmm(re.search(r"([\d:]+)\s*Start", otext).group(1)) if re.search(r"([\d:]+)\s*Start", otext) else ""
            adv = re.search(r'eventAdvance">(.*?)</div>', tr, re.S)
            out.append({"source": "namba_hatch", "date": _iso(d),
                        "detailUrl": "https://www.namba-hatch.com/schedule.php",
                        "title": full, "venue": "なんばHatch", "openTime": op, "startTime": st,
                        "lineup": [], "region": "osaka", "long": True,
                        "_text": _clean(tr) + (" " + _clean(adv.group(1)) if adv else "")})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_sunhall(text: str) -> list:
    out = []
    for art in re.findall(r'<article id="post-\d+"[^>]*itemtype="http://schema\.org/Event"[^>]*>(.*?)</article>', text or "", re.S):
        try:
            ym = re.search(r'yaer_text">(\d{4})</span>', art)
            md = re.search(r'month_text">(\d{1,2})/(\d{1,2})</span>', art)
            tm = re.search(r'<h1 class="entry-title[^"]*">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', art, re.S)
            if not ym or not md or not tm:
                continue
            title = _clean(tm.group(2)) or _clean(html.unescape(tm.group(1)).split("/")[-2])
            if "ホールレンタル" in title or "レンタル" in title:
                continue
            d = datetime.date(int(ym.group(1)), int(md.group(1)), int(md.group(2)))
            txt = _clean(art)
            op = st = ""
            om = re.search(r"(?:開場|OPEN)\s*[:：]?\s*(\d{1,2}:\d{2})", txt, re.I)
            sm = re.search(r"(?:開演|START)\s*[:：]?\s*(\d{1,2}:\d{2})", txt, re.I)
            if om:
                op = _hhmm(om.group(1))
            if sm:
                st = _hhmm(sm.group(1))
            out.append({"source": "sunhall", "date": _iso(d), "detailUrl": html.unescape(tm.group(1)),
                        "title": title, "venue": "心斎橋SUNHALL", "openTime": op, "startTime": st,
                        "lineup": [], "region": "osaka", "long": True, "_text": txt})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_esaka_muse(text: str, y: int, m: int, venue: str = "ESAKA MUSE",
                     base_url: str = "https://www.muse-live.com/esaka/schedule.html",
                     source: str = "esaka_muse", region: str = "osaka") -> list:
    out = []
    for blk in re.split(r'(?=<div class="schedule")', text or ""):
        if not blk.startswith('<div class="schedule'):
            continue
        try:
            dm = re.search(r'<p class="day">\s*(\d{1,2})', blk)
            if not dm:
                continue
            d = datetime.date(y, m, int(dm.group(1)))
            hm = re.search(r"<h3>(.*?)</h3>", blk, re.S)
            if not hm:
                continue
            title = _clean(hm.group(1))
            hm4 = re.search(r"<h4>(.*?)</h4>", blk, re.S)
            lineup = [x.strip() for x in _clean(hm4.group(1)).split(" / ") if x.strip()] if hm4 else []
            pm = re.search(r"<p>(.*?)</p>", blk, re.S)
            ptxt = _clean(pm.group(1)) if pm else ""
            op = st = ""
            om = re.search(r"open[：:]\s*(\d{1,2}:\d{2})", ptxt, re.I)
            sm = re.search(r"start[：:]\s*(\d{1,2}:\d{2})", ptxt, re.I)
            if om:
                op = _hhmm(om.group(1))
            if sm:
                st = _hhmm(sm.group(1))
            out.append({"source": source, "date": _iso(d),
                        "detailUrl": "%s?year=%d&month=%02d" % (base_url, y, m),
                        "title": title, "venue": venue, "openTime": op, "startTime": st,
                        "lineup": lineup[:30], "region": region, "long": True, "_text": title + " " + " / ".join(lineup) + " " + ptxt})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_kobe_world(text: str, y: int, m: int) -> list:
    """神戸ワールド記念ホール 월별 이벤트 캘린더(ul>li) → rec. 음악·아이돌 키워드만 나중에 거른다."""
    out = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", text or "", re.S):
        try:
            first = re.search(r"<span[^>]*>(.*?)</span>", li, re.S)
            if not first:
                continue
            name = _clean(first.group(1))
            rest_html = li[first.end():]
            if not name or "イベント名" in name:
                continue
            rest = _clean(rest_html)
            dm = re.search(r"(\d{1,2})月(\d{1,2})日", rest)
            if not dm:
                continue
            d = datetime.date(y, int(dm.group(1)), int(dm.group(2)))
            sm = re.search(r"(\d{1,2}):(\d{2})\s*～", rest)
            out.append({"source": "kobe_world", "date": _iso(d),
                        "detailUrl": "https://www.kobe-spokyo.jp/world-kobe/cal_event?ym=%04d%02d" % (y, m),
                        "title": name, "venue": "神戸ワールド記念ホール",
                        "openTime": "", "startTime": ("%02d:%s" % (int(sm.group(1)), sm.group(2))) if sm else "",
                        "lineup": [], "region": "kobe", "long": True, "_text": name + " " + rest})
        except Exception:  # noqa: BLE001
            continue
    return out


# --------------------------------------------------------------------------- region helper
_REGION_RULES = (
    ("kobe", re.compile(r"神戸|三宮|元町|灘区|六甲|ポートアイランド|芦屋|西宮|尼崎")),
    ("osaka", re.compile(r"大阪|梅田|心斎橋|難波|なんば|アメ村|アメリカ村|堺|天王寺|本町|中崎|江坂|北堀江|京セラ|枚方|東大阪|阿倍野|西九条|弁天町|福島|十三|淡路|大正|南堀江|日本橋|恵美須|動物園前|天下茶屋|吹田|豊中|谷町|長堀|四ツ橋|淀屋橋|天満|扇町|ドーム前|守口|門真|八尾|高槻|茨木|寝屋川|交野|堺筋|OSAKA|Namba|Bayside|SUNHALL|amHALL|Panhead|CLAPPER|SHOVEL|VARON|Zeela|BANGBOO|SOMALI|CONPASS|ODYSSEY")),
    ("tokyo", re.compile(r"東京|渋谷|新宿|池袋|下北沢|秋葉原|上野|品川|代官山|中野|高円寺|吉祥寺|横浜|川崎|幕張")),
)


def classify_region_local(text: str) -> str:
    t = text or ""
    for region, rx in _REGION_RULES:
        if rx.search(t):
            return region
    return "other"


# --------------------------------------------------------------------------- 수집 오케스트레이션
TD_KEYWORDS = ("梅田", "心斎橋", "なんば", "難波", "大阪", "堺", "アメリカ村", "京セラドーム", "新大阪", "江坂", "十三")
TIGET_KEYWORDS = ("アイドル", "対バン", "生誕", "定期公演", "ワンマン", "アイドルフェス")


def collect(today: datetime.date, regions=("osaka", "kobe"), long_horizon: int = 45,
            tiget_detail_budget: int = 18) -> tuple:
    """추가 소스 전체 수집. (records, report) — 소스별 실패 격리."""
    records = []
    report = {"sources": {}}
    team_names = _load_team_names()
    last = today + datetime.timedelta(days=long_horizon)

    # 1) TicketDive 검색(SSR JSON) — 11개 키워드, 결과 20건/키워드 상한
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
    try:
        import urllib.parse as _up
        for kw in TD_KEYWORDS:
            try:
                text = http_get("https://ticketdive.com/search?q=" + _up.quote(kw), timeout=20)
                got = parse_ticketdive_search(text, today, long_horizon, regions)
                st["pages_ok"] += 1
                st["records"] += len(got)
                for r in got:
                    if is_idol_relevant(r["title"] + " " + " ".join(r.get("lineup") or []), team_names):
                        records.append(r)
                        st["kept"] += 1
            except Exception as exc:  # noqa: BLE001
                st["pages_failed"] += 1
                st.setdefault("errors", []).append("%s %s" % (kw, type(exc).__name__))
            time.sleep(0.7)
    except Exception as exc:  # noqa: BLE001
        st["error"] = type(exc).__name__
    report["sources"]["ticketdive"] = st

    # 2) TIGET 검색(HTML) + 상세(회장·시간) — 키워드당 3페이지까지
    st = {"pages_ok": 0, "pages_failed": 0, "cards": 0, "candidates": 0, "detail_ok": 0, "records": 0}
    try:
        import urllib.parse as _up
        cands = {}
        for kw in TIGET_KEYWORDS:
            for page in (1, 2, 3):
                url = "https://tiget.net/events?q%%5Bwords%%5D=%s&sort=play_date%s" % (
                    _up.quote(kw), ("&page=%d" % page) if page > 1 else "")
                try:
                    text = http_get(url, timeout=20)
                    got = parse_tiget_list(text, today, long_horizon, regions)
                    st["pages_ok"] += 1
                    st["cards"] += len(got)
                except Exception as exc:  # noqa: BLE001
                    st["pages_failed"] += 1
                    st.setdefault("errors", []).append("%s p%d %s" % (kw, page, type(exc).__name__))
                    break
                for r in got:
                    if is_idol_relevant(r["title"] + " " + " ".join(r.get("lineup") or []), team_names):
                        cands.setdefault(r["tigetId"], r)
                if got and max(x["date"] for x in got) > last.isoformat():
                    break
                time.sleep(0.7)
        st["candidates"] = len(cands)
        for r in list(cands.values())[:tiget_detail_budget]:
            if not r.get("date"):
                continue
            try:
                dtext = http_get(r["detailUrl"], timeout=20)
                info = parse_tiget_detail(dtext)
                st["detail_ok"] += 1
            except Exception as exc:  # noqa: BLE001
                st.setdefault("errors", []).append("detail %s %s" % (r["tigetId"], type(exc).__name__))
                time.sleep(0.5)
                continue
            if info.get("venue"):
                r["venue"] = info["venue"]
            if info.get("openTime"):
                r["openTime"] = info["openTime"]
            if info.get("startTime"):
                r["startTime"] = info["startTime"]
                r["timeText"] = "START %s" % info["startTime"]
            if not r.get("venue"):
                continue
            if _NOT_IDOL.search(r["venue"]):
                continue
            records.append(r)
            st["records"] += 1
            time.sleep(0.5)
    except Exception as exc:  # noqa: BLE001
        st["error"] = type(exc).__name__
    report["sources"]["tiget"] = st

    # 3) 회장 공식 스케줄
    ym = []
    y, m = today.year, today.month
    for _ in range(3):
        ym.append((y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1

    def _run(key, fn, label):
        s = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
        for rec in fn(s):
            s["records"] += 1
            if is_idol_relevant(rec.get("_text", "") + " " + rec.get("title", ""), team_names, strict=True):
                rec.pop("_text", None)
                records.append(rec)
                s["kept"] += 1
        if s["kept"] or s["records"]:
            s["venue"] = label
        report["sources"][key] = s

    def gorilla(s):
        got = []
        for (yy, mm) in ym:
            try:
                t = http_get("https://gorillahall.jp/archives/schedule-date/%d-%d" % (yy, mm), timeout=20)
                s["pages_ok"] += 1
                got.extend(parse_gorilla_month(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("gorilla", gorilla, "GORILLA HALL OSAKA")

    def zepp(slug, venue, source):
        def _f(s):
            got = []
            for (yy, mm) in ym:
                try:
                    t = http_get("https://www.zepp.co.jp/hall/%s/schedule/?_y=%d&_m=%d" % (slug, yy, mm), timeout=20)
                    s["pages_ok"] += 1
                    got.extend(parse_zepp_month(t, venue, source=source))
                except Exception:  # noqa: BLE001
                    s["pages_failed"] += 1
                time.sleep(0.7)
            return got
        return _f
    _run("zepp_namba", zepp("namba", "Zepp Namba(OSAKA)", "zepp_namba"), "Zepp Namba")
    _run("zepp_bayside", zepp("osakabayside", "Zepp Osaka Bayside", "zepp_bayside"), "Zepp Osaka Bayside")

    def hatch(s):
        got = []
        for idx, (yy, mm) in enumerate(ym):
            try:
                t = http_get("https://www.namba-hatch.com/schedule.php?add=%d" % idx, timeout=20)
                s["pages_ok"] += 1
                got.extend(parse_namba_hatch(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("namba_hatch", hatch, "なんばHatch")

    def sunhall(s):
        try:
            t = http_get("https://sunhall.jp/events/event/", timeout=20)
            s["pages_ok"] += 1
            return parse_sunhall(t)
        except Exception:  # noqa: BLE001
            s["pages_failed"] += 1
            return []
    _run("sunhall", sunhall, "心斎橋SUNHALL")

    def esaka(s):
        got = []
        for (yy, mm) in ym:
            try:
                t = http_get("http://www.muse-live.com/esaka/schedule.html?year=%d&month=%02d" % (yy, mm),
                             timeout=20, encoding="shift_jis")
                s["pages_ok"] += 1
                got.extend(parse_esaka_muse(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("esaka_muse", esaka, "ESAKA MUSE")

    def kyoto_muse(s):
        got = []
        for (yy, mm) in ym:
            try:
                t = http_get("http://www.muse-live.com/kyoto/liveschedule.html?year=%d&month=%02d" % (yy, mm),
                             timeout=20, encoding="shift_jis")
                s["pages_ok"] += 1
                got.extend(parse_esaka_muse(
                    t, yy, mm, venue="KYOTO MUSE", source="kyoto_muse", region="other",
                    base_url="http://www.muse-live.com/kyoto/liveschedule.html"))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("kyoto_muse", kyoto_muse, "KYOTO MUSE")

    def kobe_world(s):
        got = []
        for (yy, mm) in ym:
            try:
                t = http_get("https://www.kobe-spokyo.jp/world-kobe/cal_event?ym=%04d%02d" % (yy, mm), timeout=20)
                s["pages_ok"] += 1
                got.extend(parse_kobe_world(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("kobe_world", kobe_world, "神戸ワールド記念ホール")

    report["records_total"] = len(records)
    return records, report


# --------------------------------------------------------------------------- idolgenba ほかN組 상세 확장
def parse_idolgenba_detail_lineup(text: str) -> list:
    """idolgenba.com/events/<uuid> JSON-LD MusicEvent.performer → 전체 출연진 목록."""
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', text or "", re.S):
        try:
            doc = json.loads(m.group(1))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(doc, dict) and doc.get("@type") == "MusicEvent":
            perf = doc.get("performer") or []
            names = []
            for p in perf if isinstance(perf, list) else [perf]:
                if isinstance(p, dict) and p.get("name"):
                    nm = _clean(str(p["name"]))
                    if nm and nm not in names:
                        names.append(nm)
            return names[:60]
    return []


def expand_idolgenba_lineups(records: list, budget: int = 40) -> dict:
    """카드에 'ほかN組 →' 로 잘린 출연진을 상세 페이지 JSON-LD 로 확장한다."""
    st = {"truncated": 0, "fetched": 0, "failed": 0, "expanded": 0}
    for rec in records:
        url = rec.get("moreLineupUrl")
        if not url:
            continue
        st["truncated"] += 1
        if st["fetched"] >= budget:
            continue
        try:
            text = http_get(url, timeout=20)
            names = parse_idolgenba_detail_lineup(text)
            st["fetched"] += 1
            if names and len(names) > len(rec.get("lineup") or []):
                rec["lineup"] = names[:30]
                st["expanded"] += 1
        except Exception:  # noqa: BLE001
            st["failed"] += 1
        time.sleep(0.8)
    return st
