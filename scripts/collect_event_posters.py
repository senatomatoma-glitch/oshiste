#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 이벤트 공식 포스터 수집기 — 사이드카 `data/idol_event_posters.json` 생성.

원칙 (2027-01-02 세나님 승인 A안 · `docs` 대신 이 docstring 이 정본)
  - **P0 경량화 유지**: 메인 JSON(`idol_planner_events.json` · `idol_stay_events_chunk_*.json` ·
    `idol-stay.html`)에는 포스터 데이터를 넣지 않는다. 이 스크립트는 **별도 사이드카**
    `data/idol_event_posters.json` 만 만든다(프론트가 화면 로드 후 비동기 1회, `cache: "no-cache"`).
  - **이미지 레포 저장 금지**: 티켓사 공식 원본 URL(핫링크)만 기록한다. 이미지 파일을 받아
    저장하지 않는다 → 레포·배포 용량 증가 0.
  - **증분 캐시**: `data/idol_event_posters_state.json` — `ok` 확인된 eventId 는 건너뛰고,
    `failed` / `no_poster` / `blocked` 는 재시도 쿨다운(기본 72h, blocked 는 720h) 뒤에만 다시 본다.
  - **도메인별 정확한 추출**(공용 OGP 로고 반드시 필터):
      ticketdive.com / t-dv.com → og:image 가 공용 `storage.googleapis.com/ticketdive/ogp.webp` 이므로
          HTML 안의 `storage.googleapis.com/playyte-ticket-prod_event/<id>.webp`(full) 와
          같은 이름의 `_line.jpeg`(512×725, ~75KB 경량 썸네일)을 뽑는다.
      livepocket.jp → og:image 가 공용 `ogp_image-…` 이면 HTML 의 `/public/event_image/` 로 fallback.
      tiget.net → `/audiences/new?ticket_type_id=` 신청 페이지·공용 `assets/ogimage-…` 는 제외하고 og:image.
      ticketlink.co.kr / world.nol.com / ticket.melon.com / eplus.jp → og:image(공용 로고 제외).
      w.pia.jp → 403 봇 차단 → 요청하지 않고 `blocked`.
  - **핫링크 확인**: 후보 이미지 URL 을 `Referer: https://oshiste.com/` 로 GET(첫 4KB만 읽고 닫기)해
    200 + 이미지 매직 바이트(JPEG/PNG/GIF/WebP/AVIF)인지 확인한 뒤에만 `ok` 로 기록한다.

우선순위(1차 배포 실측 수집)
  ① 오늘 진행 중(오늘 포함 기간) ② 오늘~+7일 ③ K-POP(나머지) ④ 오사카·도쿄(나머지)
  — 같은 순위 안에서는 시작일 빠른 순, 같은 날은 K-POP 먼저.

사용 예
  python3 scripts/collect_event_posters.py                       # 기본: 우선순위 상위 600건(증분)
  python3 scripts/collect_event_posters.py --budget 0            # 전체 이벤트(증분 캐시로 이어 채움)
  python3 scripts/collect_event_posters.py --today 2027-01-02 --dry-run

Sheet Sync 자동 증분 수집(2027-01-02 세나님 "포스터는 계속 넣어줘")
  scripts/sync_idol_stay.py `main()` 이 매 동기화 때 `collect_for_sync()` 를 먼저 불러 **신규 공연**
  포스터만 이어서 채우고, 이어서 `prune_sidecar()` 로 롤오버 이벤트를 정리한다.
  실행당 새 페이지 요청 `SYNC_COLLECT_MAX_FETCH`(12)건 · `SYNC_COLLECT_TIME_BUDGET`(40초) 안으로 제한하며,
  `OSHISTE_SKIP_POSTER_COLLECT=1` 이면 요청·파일 변경 없이 건너뛴다.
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
from collections import OrderedDict
from urllib.parse import urlparse

import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENTS_PATH = os.path.join(BASE, "data", "idol_planner_events.json")
OUT_PATH = os.path.join(BASE, "data", "idol_event_posters.json")
STATE_PATH = os.path.join(BASE, "data", "idol_event_posters_state.json")

JST = datetime.timezone(datetime.timedelta(hours=9))
SCHEMA_OUT = "oshiste-event-posters-v1"
SCHEMA_STATE = "oshiste-event-posters-state-v1"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
REFERER = "https://oshiste.com/"
PAGE_TIMEOUT = (8, 18)
IMG_TIMEOUT = (8, 15)

DEFAULT_DELAY = 1.0        # 티켓 페이지 요청 간격(초) — 순차·예의 있는 속도
DEFAULT_IMG_DELAY = 0.25   # 이미지 핫링크 확인 간격(초)
DEFAULT_COOLDOWN_H = 72.0
BLOCKED_COOLDOWN_H = 720.0
WINDOW_DAYS = 7
DEFAULT_BUDGET = 600

# Sheet Sync(sync_idol_stay.main) 자동 증분 수집 훅의 안전 상한 — 2027-01-02 세나님 "포스터는 계속 넣어줘"
SYNC_COLLECT_MAX_FETCH = 12        # 실행당 새 페이지 요청 상한(5분마다 도는 동기화가 길어지지 않게)
SYNC_COLLECT_TIME_BUDGET = 40.0    # 실행당 시간 예산(초)
SYNC_COLLECT_OPT_OUT_ENV = "OSHISTE_SKIP_POSTER_COLLECT"

# 티켓사 표시 이름 — 모달의 "출처: {source} 공식 포스터" 에 그대로 쓴다.
SOURCE_BY_HOST = {
    "ticketdive.com": "TicketDive",
    "t-dv.com": "TicketDive",
    "livepocket.jp": "LivePocket",
    "tiget.net": "TIGET",
    "ticketlink.co.kr": "Ticketlink",
    "world.nol.com": "NOL World",
    "ticket.melon.com": "Melon Ticket",
    "eplus.jp": "e+",
}
BLOCKED_HOSTS = ("w.pia.jp", "t.pia.jp")
SUPPORTED_HOSTS = tuple(SOURCE_BY_HOST) + BLOCKED_HOSTS

# 공용 OGP 로고(포스터가 아님) 마커 — 소문자 비교
GENERIC_OG_MARKERS = (
    "storage.googleapis.com/ticketdive/ogp.webp",   # ticketdive 공용
    "ogp_image-",                                    # livepocket 공용 ogp_image-7753424e…
    "/assets/ogimage",                               # tiget 공용 ogimage-<hash>.png
    "ogimage-",                                      # tiget 공용(호스트 표기 변형)
    "eplus.jp/s/eplus/img/webclip",                  # eplus 공용 webclip
    "ogp.png", "/ogp/", "og_image.png", "default_og", "no_image",
)
# ticket ページ가 아니라 신청/로그인 페이지로 보내는 tiget URL
TIGET_EXCLUDED_PATTERNS = ("/audiences/new", "ticket_type_id=", "/users/sign_in")

_META_RE = re.compile(r"<meta\b[^>]*>", re.I | re.S)
_ATTR_RE = re.compile(r"""([a-zA-Z][\w:-]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", re.S)

_PLAYTYPE_RE = re.compile(
    r"https://storage\.googleapis\.com/playyte-ticket-prod_event/[A-Za-z0-9_\-.]+\.(?:webp|jpe?g|png)", re.I)
_LIVEPOCKET_EVENT_IMAGE_RE = re.compile(
    r"(?:https?://livepocket\.jp)?/public/event_image/[A-Za-z0-9_\-.%/]+", re.I)
_TOAST_RE = re.compile(r"https://image\.toast\.com/[A-Za-z0-9_\-.%/]+", re.I)
_INTERPARK_RE = re.compile(r"https://ticketimage\.interpark\.com/[A-Za-z0-9_\-.%/]+", re.I)
_MELON_RE = re.compile(r"https://cdnticket\.melon\.co\.kr/[A-Za-z0-9_\-.%/]+", re.I)
_EPLUS_IMG_RE = re.compile(r"https://eplus\.jp/s/image/[A-Za-z0-9_\-.%/]+\.(?:jpe?g|png|webp)", re.I)


# ---------------------------------------------------------------------------
# 순수 함수 — 단위 테스트 대상
# ---------------------------------------------------------------------------

def host_of(url: str) -> str:
    """URL → 소문자 호스트(www. 제거)."""
    try:
        host = (urlparse(str(url or "")).hostname or "").strip().lower()
    except Exception:
        return ""
    return host[4:] if host.startswith("www.") else host


def normalized_url(url: str) -> str:
    """&amp; 해제 · 프로토콜 상대(//…) → https:// · 앞뒤 공백 제거."""
    u = html_lib.unescape(str(url or "")).strip()
    u = u.replace("\\u0026", "&").replace("\\/", "/")
    if u.startswith("//"):
        u = "https:" + u
    return u


def is_generic_og(url: str) -> bool:
    """공용 OGP 로고(사이트 기본 이미지)인가 — 포스터로 쓸 수 없음."""
    u = normalized_url(url).lower()
    if not u:
        return True
    return any(m in u for m in GENERIC_OG_MARKERS)


def parse_meta(html: str) -> dict:
    """<meta property/name=… content=…> 를 {소문자 키: content} 로. 첫 값 우선."""
    out = {}
    for tag in _META_RE.findall(html or ""):
        attrs = {}
        for m in _ATTR_RE.finditer(tag):
            key = m.group(1).lower()
            val = m.group(2) if m.group(2) is not None else (
                m.group(3) if m.group(3) is not None else (m.group(4) or ""))
            attrs[key] = html_lib.unescape(val)
        key = (attrs.get("property") or attrs.get("name") or "").strip().lower()
        content = (attrs.get("content") or "").strip()
        if key and content and key not in out:
            out[key] = content
    return out


def _og_from_metas(metas: dict) -> str:
    for key in ("og:image", "og:image:url", "og:image:secure_url", "og:image:url", "twitter:image"):
        val = normalized_url(metas.get(key) or "")
        if val:
            return val
    return ""


def extract_poster(page_url: str, html: str):
    """티켓 페이지 HTML → (포스터 dict | None, 추출 메모).

    반환 dict: {"thumb": 경량 URL | 원본, "full": 원본 URL, "source": 티켓사 표시명}
    """
    host = host_of(page_url)
    raw = html or ""
    # JSON 안에 이스케이프된 URL(https:\/\/… · \u002F)을 풀어 둔 사본
    flat = (raw.replace("\\/", "/").replace("\\u002F", "/").replace("\\u002f", "/")
               .replace("\\u0026", "&").replace("&amp;", "&"))
    metas = parse_meta(raw)
    og = _og_from_metas(metas)

    if host in ("ticketdive.com", "t-dv.com"):
        m = _PLAYTYPE_RE.search(flat)
        if not m:
            return None, "no_poster_image"
        full = m.group(0)
        stem = re.sub(r"\.(webp|jpe?g|png)$", "", full, flags=re.I)
        lm = re.search(re.escape(stem) + r"_line\.(?:jpeg|jpg|webp|png)", flat, re.I)
        thumb = lm.group(0) if lm else stem + "_line.jpeg"
        return {"thumb": thumb, "full": full, "source": "TicketDive"}, "playyte-ticket-prod_event"

    if host == "livepocket.jp":
        if og and not is_generic_og(og):
            return {"thumb": og, "full": og, "source": "LivePocket"}, "og:image"
        m = _LIVEPOCKET_EVENT_IMAGE_RE.search(flat)
        if m:
            u = m.group(0)
            if u.startswith("/"):
                u = "https://livepocket.jp" + u
            return {"thumb": u, "full": u, "source": "LivePocket"}, "page:event_image"
        return None, "no_poster_image"

    if host == "tiget.net":
        lower_url = str(page_url or "").lower()
        if any(p in lower_url for p in TIGET_EXCLUDED_PATTERNS):
            return None, "audience_page"
        if og and not is_generic_og(og):
            return {"thumb": og, "full": og, "source": "TIGET"}, "og:image"
        return None, "no_poster_image"

    if host == "ticketlink.co.kr":
        if og and not is_generic_og(og):
            return {"thumb": og, "full": og, "source": "Ticketlink"}, "og:image"
        m = _TOAST_RE.search(flat)
        if m:
            u = m.group(0)
            return {"thumb": u, "full": u, "source": "Ticketlink"}, "page:toast"
        return None, "no_poster_image"

    if host == "world.nol.com":
        if og and not is_generic_og(og):
            return {"thumb": og, "full": og, "source": "NOL World"}, "og:image"
        m = _INTERPARK_RE.search(flat)
        if m:
            u = m.group(0)
            return {"thumb": u, "full": u, "source": "NOL World"}, "page:interpark"
        return None, "no_poster_image"

    if host == "ticket.melon.com":
        if og and not is_generic_og(og):
            return {"thumb": og, "full": og, "source": "Melon Ticket"}, "og:image"
        m = _MELON_RE.search(flat)
        if m:
            u = m.group(0)
            return {"thumb": u, "full": u, "source": "Melon Ticket"}, "page:melon"
        return None, "no_poster_image"

    if host == "eplus.jp":
        if og and not is_generic_og(og):
            return {"thumb": og, "full": og, "source": "e+"}, "og:image"
        m = _EPLUS_IMG_RE.search(flat)
        if m:
            u = m.group(0)
            return {"thumb": u, "full": u, "source": "e+"}, "page:image"
        return None, "no_poster_image"

    return None, "unsupported"


def select_targets(events, today, budget=DEFAULT_BUDGET):
    """수집 우선순위대로 이벤트 목록을 정렬해 상위 budget 건을 돌려준다(0=전체).

    ① 오늘 진행 중(기간에 today 포함)
    ② 오늘 ~ +7일(시작일 기준)
    ③ K-POP(나머지)
    ④ 오사카·도쿄(나머지)
    — 그 밖의 다른 지역·비K-POP 이벤트는 1차 범위 밖.
    지원 도메인이 아닌 티켓 URL 은 제외한다.
    """
    if isinstance(today, str):
        today_d = datetime.date.fromisoformat(today)
    else:
        today_d = today
    window_end = (today_d + datetime.timedelta(days=WINDOW_DAYS)).isoformat()
    today_s = today_d.isoformat()

    ranked = []
    for e in events or []:
        url = (e.get("ticketUrl") or "").strip()
        if not url:
            continue
        host = host_of(url)
        if not (host in SOURCE_BY_HOST or host in BLOCKED_HOSTS):
            continue
        start = str(e.get("start") or "")[:10]
        end = str(e.get("end") or start)[:10]
        if start and end < today_s and start < today_s:
            # 이미 종료된 공연은 포스터가 필요 없다
            continue
        if start <= today_s <= end:
            tier = 0
        elif today_s < start <= window_end:
            tier = 1
        elif e.get("cat") == "kpop":
            tier = 2
        elif e.get("region") in ("osaka", "tokyo"):
            tier = 3
        else:
            continue
        cat_rank = 0 if e.get("cat") == "kpop" else 1
        ranked.append(((tier, start or "9999-99-99", cat_rank, str(e.get("id") or "")), e))
    ranked.sort(key=lambda pair: pair[0])
    out = [e for _, e in ranked]
    if budget and budget > 0:
        out = out[:budget]
    return out


def _parse_iso(value):
    try:
        dt = datetime.datetime.fromisoformat(str(value))
    except Exception:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=JST)
    return dt


def entry_cooldown_seconds(entry) -> float:
    status = (entry or {}).get("status")
    if status == "blocked":
        return BLOCKED_COOLDOWN_H * 3600.0
    return DEFAULT_COOLDOWN_H * 3600.0


def needs_check(entry, now, cooldown_hours=None, force=False) -> bool:
    """이 eventId 를 이번 실행에서 다시 확인해야 하는가."""
    if force:
        return True
    if not entry:
        return True
    if entry.get("status") == "ok" and (entry.get("poster") or {}).get("thumb"):
        return False
    checked = _parse_iso(entry.get("checkedAt"))
    if checked is None:
        return True
    cd_s = entry_cooldown_seconds(entry)
    if cooldown_hours is not None:
        cd_s = cooldown_hours * 3600.0
    return (now - checked).total_seconds() >= cd_s


def build_sidecar(state_entries: dict, events, now: datetime.datetime) -> dict:
    """state 에서 `ok` 항목만 추려 공개 사이드카 문서를 만든다(이벤트 id 사전순)."""
    valid_ids = {str(e.get("id")) for e in (events or []) if e.get("id")}
    posters = {}
    for eid in sorted(state_entries or {}):
        if valid_ids and eid not in valid_ids:
            continue
        ent = state_entries[eid] or {}
        if ent.get("status") != "ok":
            continue
        p = ent.get("poster") or {}
        thumb = str(p.get("thumb") or "").strip()
        full = str(p.get("full") or thumb).strip()
        if not thumb or not full:
            continue
        posters[eid] = {
            "thumb": thumb,
            "full": full,
            "source": str(p.get("source") or SOURCE_BY_HOST.get(host_of(ent.get("url") or ""), "")),
        }
    generated = now.astimezone(JST).isoformat(timespec="seconds")
    return {
        "schema": SCHEMA_OUT,
        "generatedAt": generated,
        "count": len(posters),
        "posters": posters,
    }


def _is_image_magic(head: bytes) -> bool:
    b = head or b""
    if len(b) < 12:
        return False
    if b[:3] == b"\xff\xd8\xff":                       # JPEG
        return True
    if b[:8] == b"\x89PNG\r\n\x1a\n":                  # PNG
        return True
    if b[:6] in (b"GIF87a", b"GIF89a"):                # GIF
        return True
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":        # WebP
        return True
    if b[4:8] == b"ftyp":                              # AVIF / HEIC
        return True
    return False


# ---------------------------------------------------------------------------
# 네트워크 — 순차·예의 있는 속도
# ---------------------------------------------------------------------------

def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Accept-Language": "ja,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    })
    return s


def fetch_page(session, url: str) -> dict:
    """티켓 페이지 1건 GET. 반환: {"status": "ok"|"failed", "http": int, "final_url", "html", "reason"}."""
    t0 = time.time()
    try:
        r = session.get(url, timeout=PAGE_TIMEOUT, allow_redirects=True)
        ms = int((time.time() - t0) * 1000)
        ctype = (r.headers.get("content-type") or "").lower()
        if r.status_code != 200:
            return {"status": "failed", "http": r.status_code, "final_url": r.url,
                    "html": None, "reason": "http_%s" % r.status_code, "ms": ms}
        if "html" not in ctype and "text" not in ctype:
            return {"status": "failed", "http": r.status_code, "final_url": r.url,
                    "html": None, "reason": "not_html", "ms": ms}
        return {"status": "ok", "http": r.status_code, "final_url": r.url,
                "html": r.text, "reason": "", "ms": ms}
    except Exception as exc:  # noqa: BLE001 — 개별 실패는 기록하고 계속
        return {"status": "failed", "http": 0, "final_url": url, "html": None,
                "reason": type(exc).__name__, "ms": int((time.time() - t0) * 1000)}


def probe_image(session, url: str) -> dict:
    """핫링크 확인 — Referer https://oshiste.com/ 로 GET, 첫 4KB 만 읽고 닫는다."""
    headers = {
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Referer": REFERER,
    }
    t0 = time.time()
    try:
        r = session.get(url, headers=headers, timeout=IMG_TIMEOUT, stream=True)
        head = b""
        for chunk in r.iter_content(4096):
            head += chunk
            if len(head) >= 4096:
                break
        ctype = (r.headers.get("content-type") or "").lower()
        clen = r.headers.get("content-length")
        status = r.status_code
        try:
            r.close()
        except Exception:
            pass
        size = int(clen) if (clen or "").isdigit() else len(head)
        ok = status == 200 and _is_image_magic(head) and "html" not in ctype
        return {"ok": ok, "status": status, "ctype": ctype, "bytes": size,
                "ms": int((time.time() - t0) * 1000)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": 0, "ctype": "", "bytes": 0,
                "error": type(exc).__name__, "ms": int((time.time() - t0) * 1000)}


def verify_poster(session, poster: dict, img_delay: float = 0.0) -> tuple:
    """후보 포스터의 썸네일·원본 핫링크를 확인한다. (poster | None, note)."""
    thumb = poster.get("thumb") or ""
    full = poster.get("full") or thumb
    if not thumb and not full:
        return None, "empty"
    if thumb == full:
        res = probe_image(session, full)
        if img_delay:
            time.sleep(img_delay)
        if res.get("ok"):
            out = dict(poster)
            out["thumb"] = full
            out["full"] = full
            out["bytes"] = res.get("bytes", 0)
            return out, "ok"
        return None, "image_unreachable"
    # 썸네일(경량) 먼저 → 실패하면 원본으로 대체
    res_t = probe_image(session, thumb)
    if img_delay:
        time.sleep(img_delay)
    res_f = None
    if not res_t.get("ok"):
        res_f = probe_image(session, full)
        if img_delay:
            time.sleep(img_delay)
        if res_f.get("ok"):
            out = dict(poster)
            out["thumb"] = full
            out["full"] = full
            out["bytes"] = res_f.get("bytes", 0)
            return out, "thumb_fallback_full"
        return None, "image_unreachable"
    # 썸네일 확인됨 — 원본도 확인(실패하면 원본=썸네일)
    res_f = probe_image(session, full) if full != thumb else res_t
    if img_delay:
        time.sleep(img_delay)
    out = dict(poster)
    out["thumb"] = thumb
    out["full"] = full if res_f.get("ok") else thumb
    out["bytes"] = res_t.get("bytes", 0)
    return out, "ok"


def resolve_url(session, url: str, img_delay: float = 0.0) -> dict:
    """티켓 URL 1건 → {"status", "poster", "reason"}. 상태: ok / no_poster / failed / blocked."""
    host = host_of(url)
    if host in BLOCKED_HOSTS:
        return {"status": "blocked", "poster": None, "reason": "bot_blocked_%s" % host}
    if host not in SOURCE_BY_HOST:
        return {"status": "no_poster", "poster": None, "reason": "unsupported"}
    page = fetch_page(session, url)
    if page["status"] != "ok":
        return {"status": "failed", "poster": None, "reason": page.get("reason") or "fetch_failed",
                "ms": page.get("ms", 0)}
    final_url = page.get("final_url") or url
    if host_of(final_url) in BLOCKED_HOSTS:
        return {"status": "blocked", "poster": None, "reason": "redirect_blocked"}
    poster, note = extract_poster(final_url, page.get("html") or "")
    if not poster:
        return {"status": "no_poster", "poster": None, "reason": note, "ms": page.get("ms", 0)}
    verified, vnote = verify_poster(session, poster, img_delay=img_delay)
    if not verified:
        return {"status": "failed", "poster": None, "reason": vnote, "extract": note, "ms": page.get("ms", 0)}
    return {"status": "ok", "poster": verified, "reason": note, "ms": page.get("ms", 0)}


# ---------------------------------------------------------------------------
# 상태 저장 · 실행
# ---------------------------------------------------------------------------

def _atomic_write(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def load_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def save_state(path: str, state: dict, now: datetime.datetime) -> None:
    doc = {
        "schema": SCHEMA_STATE,
        "updatedAt": now.astimezone(JST).isoformat(timespec="seconds"),
        "entries": state,
    }
    _atomic_write(path, json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")


def save_sidecar(path: str, doc: dict) -> None:
    _atomic_write(path, json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")


def prune_sidecar(base_dir: str, events, now: datetime.datetime = None) -> bool:
    """동기화(sync_idol_stay) 때 사이드카를 플래너 기준으로 정리한다(0크레딧).

    수집 캐시(state)의 `ok` 항목 중 **현재 플래너에 있는 이벤트만** 사이드카에 남긴다 — 종료·롤오버된
    이벤트가 쌈이면 테스트(플래너 밖 비율 ≤5%)가 깨지고, 열람할 수 없는 공연의 항목이 남는다.
    posters 맵이 그대로면 파일을 다시 쓰지 않는다(generatedAt 유지 → 불필요한 커밋 0).
    반환: 사이드카를 실제로 바꿨는지.
    """
    now = now or datetime.datetime.now(JST)
    state_path = os.path.join(base_dir, "data", "idol_event_posters_state.json")
    out_path = os.path.join(base_dir, "data", "idol_event_posters.json")
    state_doc = load_json(state_path, {})
    state = state_doc.get("entries") if isinstance(state_doc, dict) and "entries" in state_doc else state_doc
    if not isinstance(state, dict) or not state:
        return False
    current = load_json(out_path, None)
    fresh = build_sidecar(state, events, now)
    if (isinstance(current, dict) and current.get("schema") == fresh["schema"]
            and current.get("posters") == fresh["posters"]):
        return False
    save_sidecar(out_path, fresh)
    return True


def apply_result(state: dict, event_id: str, url: str, result: dict, now: datetime.datetime) -> None:
    prev = state.get(event_id) or {}
    entry = {
        "status": result.get("status") or "failed",
        "checkedAt": now.astimezone(JST).isoformat(timespec="seconds"),
        "url": url,
        "attempts": int(prev.get("attempts") or 0) + 1,
    }
    if result.get("poster"):
        entry["poster"] = result["poster"]
    if result.get("reason"):
        entry["reason"] = result["reason"]
    state[event_id] = entry


def plan_groups(targets):
    """같은 ticketUrl 끼리 묶는다(페이지 1회 요청 → 여러 eventId 에 같은 결과)."""
    groups = OrderedDict()
    for e in targets:
        url = (e.get("ticketUrl") or "").strip()
        groups.setdefault(url, []).append(e)
    return groups


def pending_groups(targets, state, now, cooldown_hours=None, force=False):
    """select_targets 결과 중 이번 실행에서 확인이 필요한 묶음만 고른다.

    반환: (pending OrderedDict url→[확인이 필요한 이벤트], 전체 groups 수).
    `needs_check` 가 False 인 이벤트(ok · 쿨다운 중)는 여기서 빠진다.
    """
    groups = plan_groups(targets)
    pending = OrderedDict()
    for url, evs in groups.items():
        need = [e for e in evs if needs_check(state.get(str(e.get("id"))), now,
                                              cooldown_hours=cooldown_hours, force=force)]
        if need:
            pending[url] = need
    return pending, len(groups)


def collect(events, state, session, now, *, budget=DEFAULT_BUDGET, max_fetch=0,
            delay=DEFAULT_DELAY, img_delay=DEFAULT_IMG_DELAY, cooldown_hours=None,
            force=False, on_progress=None, on_state_change=None, time_budget=None):
    """증분 수집 본체. state 를 제자리에서 갱신하고 요약 dict 를 돌려준다.

    max_fetch: 이번 실행 새 페이지 요청 상한(0=없음) · time_budget: 초 단위 시간 예산(None=없음).
    어느 상한에 먼저 닿으면 `stats["stopped"]` 에 `max_fetch` / `time_budget` 을 남기고 멈춘다.
    """
    targets = select_targets(events, now.date(), budget=budget)
    pending_map, total_groups = pending_groups(targets, state, now,
                                               cooldown_hours=cooldown_hours, force=force)
    stats = {"targets": len(targets), "groups": total_groups, "fetched": 0,
             "skipped": total_groups - len(pending_map),
             "ok": 0, "no_poster": 0, "failed": 0, "blocked": 0, "stopped": ""}
    t0 = time.time()
    for url, pending in pending_map.items():
        if max_fetch and stats["fetched"] >= max_fetch:
            stats["stopped"] = "max_fetch"
            break
        if time_budget is not None and (time.time() - t0) >= time_budget:
            stats["stopped"] = "time_budget"
            break
        result = resolve_url(session, url, img_delay=img_delay)
        stats["fetched"] += 1
        stats[result["status"]] = stats.get(result["status"], 0) + 1
        for e in pending:
            apply_result(state, str(e.get("id")), url, result, now)
        if on_progress:
            on_progress(stats["fetched"], total_groups, url, result)
        if on_state_change:
            on_state_change(state)
        if delay:
            time.sleep(delay)
    return stats


def _sidecar_count(out_path: str) -> int:
    doc = load_json(out_path, {})
    if not isinstance(doc, dict):
        return 0
    try:
        return int(doc.get("count") or 0)
    except Exception:  # noqa: BLE001
        return 0


def collect_for_sync(base_dir: str, events, now: datetime.datetime = None, *,
                     max_fetch=None, time_budget=None, delay=None, img_delay=None,
                     session=None, env=None) -> dict:
    """Sheet Sync(`sync_idol_stay.main`) 훅 — 신규 공연 포스터만 증분 수집한다(0크레딧).

    - `OSHISTE_SKIP_POSTER_COLLECT=1` 이면 요청·파일 변경 없이 건너뛴다(단위 테스트·긴급 정지).
    - 이번 실행에서 확인할 이벤트가 없으면 세션을 만들지 않고 파일도 건드리지 않는다
      (state·sidecar 재쓰기 0 · generatedAt 유지).
    - 새 페이지 요청은 `max_fetch`(기본 12)건 · `time_budget`(기본 40초) 안으로 제한한다.
    - state 가 바뀐 경우에만 state·sidecar 를 저장한다(sidecar 는 posters 가 그대로면 다시 쓰지 않는다).
    - 어떤 예외도 밖으로 던지지 않고 `status="error"` 로 돌려준다(메인 동기화를 깨지 않는다).

    반환: {"status": "ok"|"skipped"|"noop"|"error", "reason", "changed", "pending", "groups",
           "stats", "sidecar", "elapsed"}
    """
    env = os.environ if env is None else env
    if str(env.get(SYNC_COLLECT_OPT_OUT_ENV, "") or "").strip() == "1":
        return {"status": "skipped", "reason": "opt_out", "changed": False, "pending": 0,
                "groups": 0, "stats": {}, "sidecar": 0, "elapsed": 0.0}
    if max_fetch is None:
        max_fetch = SYNC_COLLECT_MAX_FETCH
    if time_budget is None:
        time_budget = SYNC_COLLECT_TIME_BUDGET
    if delay is None:
        delay = DEFAULT_DELAY
    if img_delay is None:
        img_delay = DEFAULT_IMG_DELAY
    now = now or datetime.datetime.now(JST)
    out_path = os.path.join(base_dir, "data", "idol_event_posters.json")
    state_path = os.path.join(base_dir, "data", "idol_event_posters_state.json")
    state_doc = load_json(state_path, {})
    state = state_doc.get("entries") if isinstance(state_doc, dict) and "entries" in state_doc else state_doc
    if not isinstance(state, dict):
        state = {}
    events = events or []
    try:
        targets = select_targets(events, now.date(), budget=0)
        pending_map, total_groups = pending_groups(targets, state, now)
        if not pending_map:
            return {"status": "noop", "reason": "nothing_pending", "changed": False, "pending": 0,
                    "groups": total_groups, "stats": {"targets": len(targets), "groups": total_groups,
                                                        "fetched": 0},
                    "sidecar": _sidecar_count(out_path), "elapsed": 0.0}
        if session is None:
            session = make_session()
        t0 = time.time()
        stats = collect(events, state, session, now, budget=0, max_fetch=max_fetch, delay=delay,
                        img_delay=img_delay, time_budget=time_budget)
        elapsed = round(time.time() - t0, 2)
        changed = (stats.get("fetched") or 0) > 0
        if changed:
            save_state(state_path, state, datetime.datetime.now(JST))
            prune_sidecar(base_dir, events, datetime.datetime.now(JST))
        return {"status": "ok", "reason": stats.get("stopped") or "done", "changed": changed,
                "pending": sum(len(v) for v in pending_map.values()), "groups": len(pending_map),
                "stats": stats, "sidecar": _sidecar_count(out_path), "elapsed": elapsed}
    except Exception as exc:  # noqa: BLE001 — 외부 티켓사 오류·타임아웃이 동기화를 깨지 않는다
        return {"status": "error", "reason": type(exc).__name__, "changed": False, "pending": 0,
                "groups": 0, "stats": {}, "sidecar": _sidecar_count(out_path), "elapsed": 0.0}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 이벤트 공식 포스터 수집기(사이드카 생성)")
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                    help="우선순위 상위 N건까지만 대상(0=전체, 기본 %d)" % DEFAULT_BUDGET)
    ap.add_argument("--max-fetch", type=int, default=0, help="이번 실행 새 페이지 요청 상한(0=없음)")
    ap.add_argument("--today", default="", help="기준일 YYYY-MM-DD(기본: 오늘 JST)")
    ap.add_argument("--delay", type=float, default=DEFAULT_DELAY, help="페이지 요청 간격(초)")
    ap.add_argument("--img-delay", type=float, default=DEFAULT_IMG_DELAY, help="이미지 확인 간격(초)")
    ap.add_argument("--cooldown-hours", type=float, default=None, help="실패 재시도 쿨다운 덮어쓰기(시간)")
    ap.add_argument("--force", action="store_true", help="ok 포함 전부 다시 확인")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않음")
    args = ap.parse_args(argv)

    now = datetime.datetime.now(JST)
    if args.today:
        try:
            d = datetime.date.fromisoformat(args.today)
            now = datetime.datetime(d.year, d.month, d.day, now.hour, now.minute, now.second, tzinfo=JST)
        except ValueError:
            print("invalid --today: %s" % args.today, file=sys.stderr)
            return 2

    events_doc = load_json(EVENTS_PATH, {})
    events = events_doc.get("events") if isinstance(events_doc, dict) else events_doc
    if not events:
        print("no events in %s" % EVENTS_PATH, file=sys.stderr)
        return 2
    state_doc = load_json(STATE_PATH, {})
    state = state_doc.get("entries") if isinstance(state_doc, dict) and "entries" in state_doc else (state_doc or {})
    if not isinstance(state, dict):
        state = {}

    session = make_session()

    def on_progress(done, total, url, result):
        poster = result.get("poster") or {}
        print("[%d/%d] %s %s %s%s" % (
            done, total, host_of(url), result.get("status"),
            ("poster=Y " + (poster.get("source") or "")) if poster else ("reason=" + str(result.get("reason") or "")),
            ""), flush=True)

    def on_state_change(cur_state):
        if args.dry_run:
            return
        save_state(STATE_PATH, cur_state, datetime.datetime.now(JST))
        save_sidecar(OUT_PATH, build_sidecar(cur_state, events, datetime.datetime.now(JST)))

    stats = collect(events, state, session, now, budget=args.budget, max_fetch=args.max_fetch,
                    delay=args.delay, img_delay=args.img_delay, cooldown_hours=args.cooldown_hours,
                    force=args.force, on_progress=on_progress, on_state_change=on_state_change)

    sidecar = build_sidecar(state, events, datetime.datetime.now(JST))
    if not args.dry_run:
        save_state(STATE_PATH, state, datetime.datetime.now(JST))
        save_sidecar(OUT_PATH, sidecar)

    print("POSTERS_DONE targets=%d groups=%d fetched=%d skipped=%d ok=%d no_poster=%d failed=%d blocked=%d sidecar=%d%s" % (
        stats["targets"], stats["groups"], stats["fetched"], stats["skipped"],
        stats.get("ok", 0), stats.get("no_poster", 0), stats.get("failed", 0), stats.get("blocked", 0),
        sidecar["count"], " (dry-run)" if args.dry_run else ""), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
