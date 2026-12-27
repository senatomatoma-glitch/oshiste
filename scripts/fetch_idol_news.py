#!/usr/bin/env python3
"""오시스테 아이돌 뉴스 — 공개 RSS/Atom 피드만 모아 data/idol_news.json 을 만든다 (토큰 0).

원칙 (2026-12-28 세나님 지시: "기본적으로 시스템도 토큰 0으로 운영")
  - LLM 요약·번역·유료 API 없음. 표준 라이브러리(urllib·xml.etree·email.utils)만 쓴다.
  - 각 언론사가 공개한 정식 RSS/Atom 주소만 읽는다(HTML 스크래핑 없음).
    피드가 죽어 있거나 막혀 있으면 그 소스만 건너뛰고 나머지로 계속한다.
  - 모든 소스가 실패하면 기존 data/idol_news.json 을 그대로 둔다(성공 종료).
  - 기사 제목·요약은 일본어 원문 그대로. 번역하지 않는다.
  - 팀 매칭은 idol_teams.json 의 팀 이름·별칭 단순 문자열 매칭(토큰 0).
    2자 이하 이름·범용어는 제외하고, 로마자 이름은 단어 경계를 확인한다.

출력 data/idol_news.json (스키마 version 1)
  {"version":1, "updatedAt":"2026-12-28T05:00:00+09:00",
   "items":[{"id","title","url","source","publishedAt","summary","image"?,"teams":[]}]}

소스와 robots.txt 확인 (2026-12-28)
  IDOL REPORT.com     https://idol-report.com/feed/          robots: /wp-admin·관리 경로만 차단 → 공개 피드 허용
  GIRLS特区!!          https://www.girlstokku.jp/rss.xml     robots: Allow / · 주석에 RSS feed 주소를 공식 안내
  GirlsNews           https://girlsnews.tv/feed/             robots: /wp-admin·일부 json만 차단 → 허용
  ORICON NEWS 芸能     https://assets.wor.jp/rss/rdf/oricon/entertainment.rdf   공식 RSS 배포 호스트(assets.wor.jp)
  BARKS               https://barks.jp/feed/                 robots: 검색·관리 경로만 차단 → 허용(WP 공개 피드)
  エンタメラッシュ      https://entamerush.jp/feed/            공개 WP 피드(robots 기본 허용)
  ザ・テレビジョン      https://www.tvlife.jp/feed             공개 WP 피드(robots 기본 허용)
  MusicVoice          https://www.musicvoice.jp/feed/        공개 WP 피드(robots 기본 허용)
  音楽ナタリー          https://natalie.mu/music/news.rss      공개 RSS 주소이지만 해외 IP 에서 AWS WAF(Human Verification)
                                                            405 이 나올 수 있음 → 실패하면 이 소스만 건너뛴다.

환경변수
  IDOL_NEWS_LIMIT   유지할 최대 기사 수(기본 150)
  IDOL_NEWS_NOW     updatedAt 강제 지정(오프라인 테스트용, ISO 8601)
  IDOL_NEWS_DRY=1   파일을 쓰지 않고 결과 요약만 출력
  IDOL_NEWS_OFFLINE_DIR  지정하면 URL 대신 그 폴더의 <key>.xml 을 읽는다(오프라인 재현용)
"""
from __future__ import annotations

import datetime
import email.utils
import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEWS_PATH = os.path.join(BASE, "data", "idol_news.json")
TEAMS_PATH = os.path.join(BASE, "data", "idol_teams.json")
SITEMAP_PATH = os.path.join(BASE, "sitemap.xml")

JST = datetime.timezone(datetime.timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; oshiste-news/1.0; +https://oshiste.com/news.html)"
DEFAULT_LIMIT = 150
SUMMARY_LIMIT = 140
TIMEOUT = 20

# 소스 표 — kind="general" 은 제목에 아이돌 키워드(또는 팀명)가 있을 때만 싣는다.
SOURCES = (
    {"key": "idolreport", "name": "IDOL REPORT.com", "url": "https://idol-report.com/feed/", "kind": "idol"},
    {"key": "girlstokku", "name": "GIRLS特区!!", "url": "https://www.girlstokku.jp/rss.xml", "kind": "idol"},
    {"key": "girlsnews", "name": "GirlsNews", "url": "https://girlsnews.tv/feed/", "kind": "general"},
    {"key": "natalie", "name": "音楽ナタリー", "url": "https://natalie.mu/music/news.rss", "kind": "general"},
    {"key": "oricon", "name": "ORICON NEWS", "url": "https://assets.wor.jp/rss/rdf/oricon/entertainment.rdf",
     "kind": "general"},
    {"key": "barks", "name": "BARKS", "url": "https://barks.jp/feed/", "kind": "general"},
    {"key": "entamerush", "name": "エンタメラッシュ", "url": "https://entamerush.jp/feed/", "kind": "general"},
    {"key": "tvlife", "name": "ザ・テレビジョン", "url": "https://www.tvlife.jp/feed", "kind": "general"},
    {"key": "musicvoice", "name": "MusicVoice", "url": "https://www.musicvoice.jp/feed/", "kind": "general"},
)

# 일반 연예·음악 피드에서 '아이돌 기사' 를 고르는 제목 키워드.
# ライブ·グループ·メンバー·アルバム 같은 범용어는 넣지 않는다(오매칭 방지).
IDOL_KEYWORDS = (
    "アイドル", "坂道", "乃木坂", "日向坂", "櫻坂", "欅坂",
    "AKB", "SKE48", "NMB48", "HKT48", "NGT48", "STU48",
    "モーニング娘", "ハロプロ", "ハロー！プロジェクト", "アンジュルム", "Juice=Juice",
    "つばきファクトリー", "BEYOOOOONDS", "OCHA NORMA", "ロージークロニクル",
    "ももいろクローバー", "私立恵比寿中学", "でんぱ組", "BiSH", "=LOVE", "＝LOVE", "≠ME", "≒JOY",
    "K-POP", "TWICE", "NewJeans", "LE SSERAFIM", "aespa", "SEVENTEEN", "Stray Kids", "ENHYPEN",
    "ILLIT", "ME:I",
    "Snow Man", "SixTONES", "King & Prince", "King ＆ Prince", "なにわ男子", "timelesz", "SUPER EIGHT",
    "WEST.", "Number_i", "INI", "JO1", "BE:FIRST", "超特急", "M!LK", "EBiDAN", "Travis Japan",
    "Aぇ! group", "Aぇ！group",
    "生誕祭", "生誕ライブ", "卒業公演", "卒業ライブ", "ファンミーティング", "推し活",
)

# 팀 이름으로 쓰면 안 되는 범용어(팀 DB 에 섞여 들어온 공연명 조각 포함).
GENERIC_TEAM_NAMES = frozenset({
    "その他", "など", "ほか", "不明", "ゲスト", "シークレットゲスト",
    "主催ライブ", "定期ライブ", "ワンマンライブ", "2会場サーキット",
    "公式", "スタッフ", "運営", "事務所",
})
MIN_TEAM_NAME_LEN = 3  # 2자 이하 이름은 제외


# --------------------------------------------------------------------------- 공통 유틸
def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def strip_html(raw) -> str:
    """RSS description 의 HTML 조각 → 평문 한 줄."""
    s = str(raw or "")
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def clean_summary(raw, limit: int = SUMMARY_LIMIT) -> str:
    s = strip_html(raw)
    # IDOL REPORT.com 피드 꼬리: "The post <a…>…</a> appeared first on IDOL REPORT.com."
    s = re.split(r"\s*The post\b.*$", s)[0].strip()
    if len(s) > limit:
        s = s[: limit - 1].rstrip() + "…"
    return s


def parse_published(value):
    """RFC 822 · ISO 8601 문자열 → JST aware datetime. 실패하면 None."""
    v = str(value or "").strip()
    if not v:
        return None
    dt = None
    try:
        dt = email.utils.parsedate_to_datetime(v)
    except (TypeError, ValueError, IndexError):
        dt = None
    if dt is None:
        try:
            dt = datetime.datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=JST)
    return dt.astimezone(JST)


def iso_jst(dt: datetime.datetime) -> str:
    return dt.astimezone(JST).replace(microsecond=0).isoformat()


def make_id(url: str) -> str:
    return "n" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:11]


def is_idol_title(title: str) -> bool:
    t = unicodedata.normalize("NFKC", title or "")
    return any(unicodedata.normalize("NFKC", k) in t for k in IDOL_KEYWORDS)


# --------------------------------------------------------------------------- 팀 매칭 (토큰 0)
def build_team_matcher(teams):
    """idol_teams.json 팀 목록 → 제목에서 팀 이름을 찾는 함수.

    - 별칭(aliases) 포함, aliasOf 중복 레코드·2자 이하 이름·범용어 제외.
    - 로마자로 시작/끝나는 이름은 단어 경계([0-9A-Za-z_-])를 확인한다(예: Blu-ray ≠ RAY).
    - 긴 이름부터 찾아 치환(마스킹)하므로 짧은 이름이 긴 이름 속에서 겹쳐 잡히지 않는다.
    """
    entries = []
    for team in teams or []:
        if not isinstance(team, dict) or team.get("aliasOf"):
            continue
        canon = str(team.get("name") or "").strip()
        if not canon:
            continue
        names = {canon}
        for alias in team.get("aliases") or []:
            alias = str(alias).strip()
            if alias:
                names.add(alias)
        for nm in names:
            if len(nm) < MIN_TEAM_NAME_LEN or nm in GENERIC_TEAM_NAMES:
                continue
            entries.append((nm, canon))
    # 긴 이름 우선(같은 길이는 사전순으로 고정)
    entries.sort(key=lambda pair: (-len(pair[0]), pair[0]))
    compiled = []
    seen = set()
    for nm, canon in entries:
        norm = unicodedata.normalize("NFKC", nm)
        key = (norm, canon)
        if key in seen:
            continue
        seen.add(key)
        pattern = re.escape(norm)
        if norm[0].isascii() and norm[0].isalnum():
            pattern = r"(?<![0-9A-Za-z_\-])" + pattern
        if norm[-1].isascii() and norm[-1].isalnum():
            pattern = pattern + r"(?![0-9A-Za-z_\-])"
        flags = re.IGNORECASE if norm.isascii() else 0
        compiled.append((re.compile(pattern, flags), canon))

    def match(text: str):
        s = unicodedata.normalize("NFKC", str(text or ""))
        found = []
        for rx, canon in compiled:
            m = rx.search(s)
            if not m:
                continue
            if canon not in found:
                found.append(canon)
            # 이미 잡힌 구간은 다른 이름이 다시 잡지 못하게 가린다
            s = s[: m.start()] + ("\u25a1" * (m.end() - m.start())) + s[m.end():]
        return found

    return match


def load_team_matcher(path: str = TEAMS_PATH):
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
    except (OSError, ValueError):
        return build_team_matcher([])
    teams = doc.get("teams") if isinstance(doc, dict) else doc
    return build_team_matcher(teams or [])


# --------------------------------------------------------------------------- 피드 파싱
def _first_link(item_el) -> str:
    """RSS <link>텍스트 · Atom <link rel=alternate href> · guid 폴백."""
    fallback = ""
    for child in list(item_el):
        name = _local(child.tag)
        if name == "link":
            href = (child.get("href") or "").strip()
            rel = (child.get("rel") or "alternate").strip().lower()
            text = (child.text or "").strip()
            if href and rel in ("alternate", ""):
                return href
            if href and not fallback:
                fallback = href
            if text:
                return text
        elif name == "guid":
            text = (child.text or "").strip()
            if text.startswith("http") and not fallback:
                fallback = text
    return fallback


def _first_image(item_el, description: str = "") -> str:
    """RSS enclosure · media:content · media:thumbnail 중 이미지 URL 하나만."""
    for child in item_el.iter():
        name = _local(child.tag)
        if name == "enclosure":
            url = (child.get("url") or "").strip()
            typ = (child.get("type") or "").lower()
            if url.startswith("http") and (not typ or typ.startswith("image")):
                return url
        elif name in ("content", "thumbnail"):
            url = (child.get("url") or "").strip()
            medium = (child.get("medium") or "").lower()
            typ = (child.get("type") or "").lower()
            if url.startswith("http") and (medium == "image" or typ.startswith("image")
                                           or (name == "thumbnail" and not medium and not typ)):
                return url
    return ""


def parse_feed(raw, source: dict):
    """피드 원문(bytes|str) → 기사 후보 목록. 형식이 아니면 ValueError."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    root = ET.fromstring(raw)
    items = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        title = ""
        description = ""
        date_text = ""
        for child in list(el):
            name = _local(child.tag)
            text = (child.text or "").strip()
            if name == "title" and text and not title:
                title = text
            elif name in ("description", "summary", "content", "encoded") and text and not description:
                description = text
            elif name in ("pubDate", "published", "updated", "date") and text and not date_text:
                date_text = text
        title = re.sub(r"\s+", " ", html.unescape(strip_html(title))).strip()
        url = _first_link(el)
        published = parse_published(date_text)
        if not title or not url.startswith("http") or published is None:
            continue  # 날짜·제목·링크가 없는 항목은 건너뛴다
        item = {
            "id": make_id(url),
            "title": title,
            "url": url,
            "source": source["name"],
            "publishedAt": iso_jst(published),
            "summary": clean_summary(description),
        }
        image = _first_image(el)
        if image:
            item["image"] = image
        items.append(item)
    return items


# --------------------------------------------------------------------------- 합치기
def _sort_key(item: dict):
    return (str(item.get("publishedAt") or ""), str(item.get("id") or ""))


def merge_items(existing, fresh, limit: int = DEFAULT_LIMIT):
    """새 기사 + 기존 기사 → 중복(URL·id) 제거, 최신순, 상위 limit 건.

    같은 기사가 새 수집본과 기존 데이터 양쪽에 있으면 새 수집본을 남긴다.
    """
    seen_ids = set()
    seen_urls = set()
    merged = []
    for item in list(fresh or []) + list(existing or []):
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        item_id = str(item.get("id") or "").strip() or make_id(url)
        if item_id in seen_ids or url in seen_urls:
            continue
        seen_ids.add(item_id)
        seen_urls.add(url)
        merged.append(dict(item, id=item_id))
    merged.sort(key=_sort_key, reverse=True)
    return merged[:limit]


def build_doc(fresh_by_source: dict, existing_items, now: datetime.datetime, limit: int = DEFAULT_LIMIT):
    """소스별 신규 기사 + 기존 기사 → (문서, 통계)."""
    fresh = []
    counts = {}
    for source in SOURCES:
        items = fresh_by_source.get(source["name"]) or []
        counts[source["name"]] = len(items)
        fresh.extend(items)
    items = merge_items(existing_items, fresh, limit=limit)
    doc = {"version": 1, "updatedAt": iso_jst(now), "items": items}
    return doc, counts


# --------------------------------------------------------------------------- 수집
def fetch_bytes(url: str, offline_dir: str = "", key: str = "") -> bytes:
    if offline_dir and key:
        with open(os.path.join(offline_dir, key + ".xml"), "rb") as handle:
            return handle.read()
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
        return res.read()


def collect(offline_dir: str = "", sleep: float = 0.4):
    """모든 소스 수집 → ({소스명: [기사]}, {소스명: 상태})."""
    matcher = load_team_matcher()
    by_source = {}
    report = {}
    for idx, source in enumerate(SOURCES):
        name = source["name"]
        try:
            if idx and not offline_dir:
                time.sleep(sleep)  # 같은 사이트에 연속 요청을 몰아 보내지 않는다
            raw = fetch_bytes(source["url"], offline_dir=offline_dir, key=source["key"])
            parsed = parse_feed(raw, source)
            kept = []
            for item in parsed:
                teams = matcher(item["title"])
                if source["kind"] == "general" and not teams and not is_idol_title(item["title"]):
                    continue
                item["teams"] = teams
                kept.append(item)
            by_source[name] = kept
            report[name] = {"status": "ok", "items": len(kept), "parsed": len(parsed)}
        except Exception as exc:  # noqa: BLE001 - 소스 하나가 죽어도 나머지로 계속
            by_source[name] = []
            report[name] = {"status": "error", "items": 0, "error": "%s: %s" % (type(exc).__name__, exc)}
            print("IDOL_NEWS source_error %s %s" % (name, report[name]["error"]))
    return by_source, report


# --------------------------------------------------------------------------- 사이트맵
def update_sitemap_lastmod(sitemap_path: str, day: str) -> bool:
    """sitemap.xml 의 news.html <lastmod> 를 day(YYYY-MM-DD)로 올린다(뒤로는 안 감)."""
    try:
        with open(sitemap_path, encoding="utf-8") as handle:
            xml_text = handle.read()
    except OSError:
        return False

    def repl(match):
        block = match.group(0)
        if "<loc>https://oshiste.com/news.html</loc>" not in block:
            return block
        found = re.search(r"<lastmod>(\d{4}-\d{2}-\d{2})</lastmod>", block)
        if not found or found.group(1) >= day:
            return block
        return block.replace("<lastmod>%s</lastmod>" % found.group(1), "<lastmod>%s</lastmod>" % day)

    new_xml = re.sub(r"<url>[\s\S]*?</url>", repl, xml_text)
    if new_xml == xml_text:
        return False
    tmp = sitemap_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(new_xml)
    os.replace(tmp, sitemap_path)
    return True


def load_existing(path: str = NEWS_PATH):
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
        return None
    return doc


def main(argv=None) -> int:
    dry = os.environ.get("IDOL_NEWS_DRY", "") == "1"
    offline_dir = os.environ.get("IDOL_NEWS_OFFLINE_DIR", "").strip()
    try:
        limit = int(os.environ.get("IDOL_NEWS_LIMIT", str(DEFAULT_LIMIT)))
    except ValueError:
        limit = DEFAULT_LIMIT
    now_raw = os.environ.get("IDOL_NEWS_NOW", "").strip()
    if now_raw:
        now = parse_published(now_raw)
        if now is None:
            now = datetime.datetime.now(JST)
    else:
        now = datetime.datetime.now(JST)

    existing = load_existing()
    existing_items = existing.get("items", []) if existing else []

    by_source, report = collect(offline_dir=offline_dir)
    ok_sources = sum(1 for r in report.values() if r["status"] == "ok")
    if ok_sources == 0:
        print("IDOL_NEWS all_sources_failed keep_existing=%d" % len(existing_items))
        return 0

    doc, counts = build_doc(by_source, existing_items, now, limit=limit)
    fresh_total = sum(counts.values())
    print("IDOL_NEWS sources_ok=%d/%d fresh_kept=%d total=%d" % (
        ok_sources, len(SOURCES), fresh_total, len(doc["items"])))

    unchanged = bool(existing) and existing.get("items") == doc["items"]
    if unchanged:
        print("IDOL_NEWS no_changes")
        return 0
    if dry:
        print("IDOL_NEWS dry_run would_write=%d items" % len(doc["items"]))
        return 0

    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    tmp = NEWS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(tmp, NEWS_PATH)
    print("IDOL_NEWS wrote %s items=%d updatedAt=%s" % (NEWS_PATH, len(doc["items"]), doc["updatedAt"]))
    if update_sitemap_lastmod(SITEMAP_PATH, now.astimezone(JST).date().isoformat()):
        print("IDOL_NEWS sitemap_lastmod news.html=%s" % now.astimezone(JST).date().isoformat())
    return 0


if __name__ == "__main__":
    sys.exit(main())
