#!/usr/bin/env python3
"""sitemap.xml 자동 갱신 헬퍼 — 데이터·페이지 변경에 맞춰 <lastmod> 만 올린다.

- 데이터 주도 페이지(idol-stay·top·board·oshi-board·shop·groupbuy·anniversary·rookies·ads)는
  연결된 공개 JSON(data/*.json)의 generatedAt 날짜(JST)로 <lastmod> 를 올린다.
- 이번 동기화에서 HTML 자체가 실제로 바뀐 페이지는 오늘 날짜(JST)로 올린다.
- 날짜는 뒤로 가지 않는다(이미 같거나 더 새 날짜면 그대로).
- 바뀐 게 없으면 파일을 쓰지 않는다 — 0 크레딧, 표준 라이브러리만.
"""
from __future__ import annotations

import datetime
import json
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITEMAP_PATH = os.path.join(BASE_DIR, "sitemap.xml")

JST = datetime.timezone(datetime.timedelta(hours=9))

# 데이터 주도 페이지 → 공개 JSON (generatedAt 을 가진 파일)
DATA_DRIVEN_PAGES = (
    ("idol-stay.html", os.path.join(BASE_DIR, "data", "idol_availability.json")),
    ("top.html", os.path.join(BASE_DIR, "data", "oshiste_top10.json")),
    ("board.html", os.path.join(BASE_DIR, "data", "board.json")),
    ("oshi-board.html", os.path.join(BASE_DIR, "data", "oshi_boards.json")),
    ("shop.html", os.path.join(BASE_DIR, "data", "shop.json")),
    ("groupbuy.html", os.path.join(BASE_DIR, "data", "groupbuys.json")),
    ("anniversary.html", os.path.join(BASE_DIR, "data", "idol_anniversaries.json")),
    ("rookies.html", os.path.join(BASE_DIR, "data", "idol_rookies.json")),
    ("ranking.html", os.path.join(BASE_DIR, "data", "idol_member_followers.json")),
    ("free-live.html", os.path.join(BASE_DIR, "data", "idol_free_lives.json")),
    ("ads.html", os.path.join(BASE_DIR, "data", "idol_availability.json")),
    # SEO 키워드 랜딩(장르 → 지역 → 오늘/주말): 오사카 일정 색인에서 생성된다.
    ("osaka-kpop.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("osaka-jidol.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("osaka-chika-idol.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("osaka-artist.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("osaka-oshi.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("shinsaibashi-idol.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("umeda-idol.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("namba-idol.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("amemura-beyond.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
    ("osaka-today.html", os.path.join(BASE_DIR, "data", "idol_planner_events.json")),
)

URL_BLOCK_RE = re.compile(r"<url>[\s\S]*?</url>")


def page_key_from_loc(loc: str) -> str:
    """<loc> URL → 페이지 키. 루트 URL(https://oshiste.com/)은 본문 페이지 idol-stay.html 의 키로 둔다.

    2026-12-28 GSC 중복 canonical 정리로 사이트맵의 홈 URL 이 idol-stay.html → / 로 바뀌어도
    DATA_DRIVEN_PAGES 의 idol-stay.html (idol_availability.json) lastmod 가 그대로 갱신되게 한다.
    """
    url = str(loc or "").strip()
    if url in ("https://oshiste.com", "https://oshiste.com/", "/"):
        return "idol-stay.html"
    return url.rstrip("/").rsplit("/", 1)[-1]


def page_lastmods(xml_text: str) -> dict:
    """{페이지 파일명: lastmod 문자열} (루트 URL 은 idol-stay.html 키)"""
    out = {}
    for block in URL_BLOCK_RE.findall(xml_text):
        loc = re.search(r"<loc>([^<]+)</loc>", block)
        lm = re.search(r"<lastmod>([^<]+)</lastmod>", block)
        if loc and lm:
            out[page_key_from_loc(loc.group(1))] = lm.group(1)
    return out


def set_page_lastmods(xml_text: str, updates: dict):
    """{page: 'YYYY-MM-DD'} → (새 XML, {page: (이전, 새)}). 없는 페이지·뒤로 가는 날짜는 그대로 둔다."""
    changed = {}

    def repl(match):
        block = match.group(0)
        loc = re.search(r"<loc>([^<]+)</loc>", block)
        lm = re.search(r"<lastmod>([^<]+)</lastmod>", block)
        if not loc or not lm:
            return block
        page = page_key_from_loc(loc.group(1))
        new = (updates or {}).get(page)
        if not new or new == lm.group(1) or lm.group(1) >= new:
            return block
        changed[page] = (lm.group(1), new)
        return block.replace("<lastmod>%s</lastmod>" % lm.group(1), "<lastmod>%s</lastmod>" % new)

    return URL_BLOCK_RE.sub(repl, xml_text), changed


def jst_date_from_iso(value: str):
    """'2026-12-23T18:19:30+09:00' → date(2026, 12, 23) (JST 기준). 시간대가 없으면 JST 로 본다."""
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=JST)
    return dt.astimezone(JST).date()


def data_lastmod_dates(pairs=DATA_DRIVEN_PAGES) -> dict:
    """{page: 'YYYY-MM-DD'} — 공개 JSON 의 generatedAt 날짜."""
    out = {}
    for page, path in pairs:
        try:
            with open(path, encoding="utf-8") as handle:
                doc = json.load(handle)
        except (OSError, ValueError):
            continue
        day = jst_date_from_iso(doc.get("generatedAt") if isinstance(doc, dict) else "")
        if day is not None:
            out[page] = day.isoformat()
    return out


def sync_sitemap(today: datetime.date, changed_pages=(), sitemap_path: str = SITEMAP_PATH,
                 pairs=DATA_DRIVEN_PAGES) -> bool:
    """sitemap.xml 의 <lastmod> 를 갱신한다. 파일이 실제로 바뀌었으면 True."""
    try:
        with open(sitemap_path, encoding="utf-8") as handle:
            xml_text = handle.read()
    except OSError:
        return False
    updates = data_lastmod_dates(pairs)
    for page in changed_pages or ():
        updates[page] = today.isoformat()
    new_xml, _changed = set_page_lastmods(xml_text, updates)
    if new_xml == xml_text:
        return False
    tmp = sitemap_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(new_xml)
    os.replace(tmp, sitemap_path)
    return True
