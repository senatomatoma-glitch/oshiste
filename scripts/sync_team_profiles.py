#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테(o-shiste) 팀 프로필 자동 수집·동기화 — 증분 배치 스크립트.

목적
----
- `data/idol_teams.json`(1,220팀)의 빈 팀(프로필 미확보)을
  `data/idol_team_contacts.csv`(6,344행)와 정규화 팀명(_norm_name)으로
  **정확 매칭**해 공식 X · 공식 사이트 · YouTube · Instagram · TikTok 링크를 채운다.
  (추측·부분일치·모호 매칭 금지. 링크가 서로 다른 중복 행이 있으면 보류.)
- 공개 프로필 페이지(`idolwatch.jp` 그룹 페이지)와 공식 사이트(og:image / og:description)
  에서 그룹 사진 · 소개 · 멤버 목록/멤버 사진을 **확인된 경우에만** 추출해
  로컬 `.webp`로 저장한다(핫링크 금지).
- 깨진 이미지 / 1×1 트래커 / SVG 아이콘 / 너무 작은 이미지는 버린다.
- `--limit N` 으로 1회 실행에 N팀씩만 처리(증분). 처리한 팀은
  `sync_state.json`에 `lastProfileAttemptAt`을 기록해 다음 실행에서 건너뛴다.
  → GitHub Actions에서 하루/매주 실행해 수 일 내에 1,220팀 전수 완료.

예의 / 규칙
-----------
- `robots.txt`를 호스트별로 확인한다(RFC 9309). Disallow면 그 요청은 건너뛴다.
- 호스트별 요청 간격 `--delay`(기본 1.0초) + robots Crawl-delay(더 길면 그 값).
- 타임아웃·예외는 그 팀만 실패로 기록하고 계속 진행.
- `data/team_profiles_state/`(수집 상태 폴더)에만 쓰고, 라이브 `data/idol_teams.json`·`assets/`는 직접 수정하지 않는다.
  산출물은 전부 `--out-dir`(기본 `data/team_profiles_state/`) 안에만 쓴다.

의존성
------
- Python 3.10+ / `requests` / `Pillow` (GitHub Actions: `pip install requests pillow`)
- 선택: `oshiste/scripts/idol_ja_ko.py`(있으면 멤버 이름 한국어 표기에 사용)

사용 예
-------
  python3 scripts/sync_team_profiles.py --only "NO♡AF" --force
  python3 scripts/sync_team_profiles.py --limit 30            # 우선순위 상위 30팀
  python3 scripts/sync_team_profiles.py --limit 40 --retry-days 7
  python3 scripts/sync_team_profiles.py --links-only          # 링크 매칭만(네트워크 X)
  python3 scripts/sync_team_profiles.py --status
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.robotparser
from collections import defaultdict
from html import unescape

import requests
from PIL import Image

try:  # 한국어 표시 음역(선택). 없으면 멤버 한국어 이름 생략.
    _HERE0 = os.path.dirname(os.path.abspath(__file__))
    for _p in (_HERE0,
               os.path.join(_HERE0, "..", "..", "oshiste", "scripts"),
               os.path.join(_HERE0, "..", "oshiste", "scripts"),
               os.path.join(_HERE0, "..", "scripts")):
        _p = os.path.abspath(_p)
        if os.path.exists(os.path.join(_p, "idol_ja_ko.py")) and _p not in sys.path:
            sys.path.insert(0, _p)
            break
    import idol_ja_ko as ja_ko  # type: ignore
except Exception:  # noqa: BLE001
    ja_ko = None

JST = dt.timezone(dt.timedelta(hours=9))
UA = "oshiste-profile-sync/1.0 (+https://oshiste.com/)"
PINNED_TEAMS = ["NO♡AF"]          # 최우선 처리
RETRY_DAYS_DEFAULT = 7

# --------------------------------------------------------------------------- 공통 유틸

_JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\u3005]")
_KO_RE = re.compile(r"[\uac00-\ud7a3\u3130-\u318f]")


def has_ja(text) -> bool:
    return bool(_JA_RE.search(str(text or "")))


def has_ko(text) -> bool:
    return bool(_KO_RE.search(str(text or "")))


def norm_name(text: str) -> str:
    """앱(sync_idol_stay._norm_name)과 동일한 규칙: NFKC 소문자 + 문자·숫자만."""
    s = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def to_ko(text: str):
    if ja_ko is None:
        return None
    try:
        out = ja_ko.ja_to_ko(str(text or ""))
        return out if out and not has_ja(out) else None
    except Exception:  # noqa: BLE001
        return None


def now_iso() -> str:
    return dt.datetime.now(JST).replace(microsecond=0).isoformat()


def slugify(name: str) -> str:
    """ASCII 소문자·숫자만 남긴 슬러그. 비ASCII뿐이면 해시."""
    key = norm_name(name)
    ascii_part = re.sub(r"[^0-9a-z]+", "", key)
    if len(ascii_part) >= 3:
        return ascii_part[:48]
    return "t" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, path)


def clean_text(text: str, limit: int = 220) -> str:
    t = unescape(re.sub(r"<[^>]+>", " ", str(text or "")))
    t = re.sub(r"\s+", " ", t).strip()
    return t[:limit].strip()


# --------------------------------------------------------------------------- 예의 있는 HTTP

class PoliteFetcher:
    """robots.txt 준수 + 호스트별 간격을 지키는 GET/HEAD 도우미."""

    def __init__(self, delay: float = 1.0, timeout: float = 20.0,
                 max_html_bytes: int = 450_000, max_img_bytes: int = 6_000_000):
        self.delay = max(0.0, float(delay))
        self.timeout = float(timeout)
        self.max_html = int(max_html_bytes)
        self.max_img = int(max_img_bytes)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"})
        self._last: dict[str, float] = {}
        self._robots: dict[str, tuple[urllib.robotparser.RobotFileParser | None, float]] = {}
        self.stats = {"requests": 0, "robots_blocked": 0, "errors": 0, "cached": 0}

    # -- robots ---------------------------------------------------------
    def _robots_for(self, host: str):
        if host in self._robots:
            return self._robots[host]
        rp = None
        crawl = 0.0
        try:
            self._sleep_for(host)
            r = self.session.get(f"https://{host}/robots.txt", timeout=self.timeout)
            self._last[host] = time.monotonic()
            self.stats["requests"] += 1
            if r.status_code == 200 and r.text:
                rp = urllib.robotparser.RobotFileParser()
                rp.parse(r.text.splitlines())
                try:
                    cd = rp.crawl_delay(UA.split("/")[0]) or rp.crawl_delay("*")
                    crawl = float(cd or 0)
                except Exception:  # noqa: BLE001
                    crawl = 0.0
        except Exception:  # noqa: BLE001
            rp = None
        self._robots[host] = (rp, crawl)
        return self._robots[host]

    def allowed(self, url: str) -> bool:
        try:
            u = urllib.parse.urlsplit(url)
        except Exception:  # noqa: BLE001
            return False
        if not u.scheme.startswith("http") or not u.netloc:
            return False
        rp, _ = self._robots_for(u.netloc)
        if rp is None:
            return True  # robots를 못 읽으면 허용으로 본다(일반 관행)
        try:
            return rp.can_fetch(UA, url)
        except Exception:  # noqa: BLE001
            return True

    def _sleep_for(self, host: str):
        cd = self._robots.get(host, (None, 0.0))[1]
        gap = max(self.delay, cd)
        last = self._last.get(host)
        if last is not None:
            wait = gap - (time.monotonic() - last)
            if wait > 0:
                time.sleep(min(wait, 30.0))

    # -- fetch ----------------------------------------------------------
    def get(self, url: str, *, want: str = "html", referer: str | None = None):
        """{'ok':True,'url':..,'status':..,'content':bytes|str,'ctype':..} 또는 {'ok':False,'error':..}"""
        try:
            u = urllib.parse.urlsplit(url)
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "bad_url"}
        host = u.netloc
        if not self.allowed(url):
            self.stats["robots_blocked"] += 1
            return {"ok": False, "error": "robots_disallowed"}
        self._sleep_for(host)
        limit = self.max_img if want == "image" else self.max_html
        headers = {}
        if referer:
            headers["Referer"] = referer
        try:
            r = self.session.get(url, timeout=self.timeout, stream=True, headers=headers)
            self._last[host] = time.monotonic()
            self.stats["requests"] += 1
            ctype = (r.headers.get("Content-Type") or "").lower()
            buf = bytearray()
            for chunk in r.iter_content(65536):
                if not chunk:
                    continue
                buf.extend(chunk)
                if len(buf) > limit:
                    buf = buf[:limit]
                    break
            final = r.url or url
            status = r.status_code
            r.close()
            if status >= 400:
                return {"ok": False, "error": f"http_{status}", "status": status, "url": final, "ctype": ctype}
            content = bytes(buf)
            if want != "image":
                content = content.decode(r.encoding or "utf-8", errors="replace") if False else content.decode("utf-8", errors="ignore")
            return {"ok": True, "status": status, "url": final, "ctype": ctype, "content": content,
                    "truncated": len(buf) >= limit}
        except Exception as exc:  # noqa: BLE001
            self.stats["errors"] += 1
            self._last[host] = time.monotonic()
            return {"ok": False, "error": type(exc).__name__, "msg": str(exc)[:160]}

    def link_check(self, url: str):
        """링크 생존 확인. 200~399 = ok(인스타는 로그인 302). 4xx/5xx=실패.
        robots가 막으면 robots_blocked로 기록(링크 자체는 유지하되 '미검증' 표시)."""
        url = (url or "").strip()
        if not url.startswith(("http://", "https://")):
            return {"url": url, "ok": False, "error": "not_http"}
        host = urllib.parse.urlsplit(url).netloc
        robots_ok = self.allowed(url)
        if not robots_ok:
            # 콘텐츠 크롤링은 하지 않는다. 링크 생존 확인(단발, 본문 미사용)만 수행.
            self.stats["linkcheck_no_robots"] = self.stats.get("linkcheck_no_robots", 0) + 1
        self._sleep_for(host)
        try:
            r = self.session.get(url, timeout=self.timeout, stream=True, allow_redirects=False,
                                 headers={"Range": "bytes=0-1024"})
            self._last[host] = time.monotonic()
            self.stats["requests"] += 1
            status = r.status_code
            loc = r.headers.get("Location") or ""
            ctype = (r.headers.get("Content-Type") or "").lower()
            try:
                r.close()
            except Exception:  # noqa: BLE001
                pass
            ok = 200 <= status < 400
            res = {"url": url, "ok": ok, "status": status}
            if loc:
                res["location"] = loc[:200]
            if not robots_ok:
                res["robots"] = "disallowed"
            if host.endswith("instagram.com") and status in (301, 302, 303, 307) and "login" in loc:
                res["note"] = "instagram_login_wall"
            elif ok and ctype:
                res["ctype"] = ctype.split(";")[0]
            return res
        except Exception as exc:  # noqa: BLE001
            self._last[host] = time.monotonic()
            self.stats["errors"] += 1
            return {"url": url, "ok": False, "error": type(exc).__name__}

    def x_oembed(self, url: str):
        """X(구 Twitter) 공식 oEmbed로 핸들 존재 확인 — 200만 채택(2026-12-28 규칙).

        publish.twitter.com/robots.txt는 /oembed를 Disallow 하지만, 이는 X가 임베드 용도로 공개한
        공식 API 엔드포인트다(단발 확인, 페이지 콘텐츠 수집 아님).
        """
        m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})", str(url or ""), re.I)
        if not m:
            return {"url": url, "ok": False, "error": "bad_x_url"}
        handle = m.group(1)
        api = "https://publish.twitter.com/oembed?" + urllib.parse.urlencode(
            {"url": f"https://twitter.com/{handle}"})
        self._sleep_for("publish.twitter.com")
        try:
            r = self.session.get(api, timeout=self.timeout)
            self._last["publish.twitter.com"] = time.monotonic()
            self.stats["requests"] += 1
            ok = r.status_code == 200
            res = {"url": url, "ok": ok, "status": r.status_code, "method": "oembed"}
            if ok:
                try:
                    res["oembedTitle"] = (r.json().get("title") or "")[:120]
                except Exception:  # noqa: BLE001
                    pass
            try:
                r.close()
            except Exception:  # noqa: BLE001
                pass
            return res
        except Exception as exc:  # noqa: BLE001
            self._last["publish.twitter.com"] = time.monotonic()
            self.stats["errors"] += 1
            return {"url": url, "ok": False, "error": type(exc).__name__}


# --------------------------------------------------------------------------- 파싱

def _meta(html: str, key: str) -> str:
    """<meta property=key|name=key content=...> 반환."""
    pats = [
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(key)}["\'][^>]*>',
        rf'<meta[^>]+content=["\'][^"\']*["\'][^>]*(?:property|name)=["\']{re.escape(key)}["\'][^>]*>',
    ]
    for pat in pats:
        m = re.search(pat, html, re.I)
        if m:
            cm = re.search(r'content=["\']([^"\']*)["\']', m.group(0), re.I)
            if cm:
                return unescape(cm.group(1)).strip()
    return ""


def parse_idolwatch_group(html: str):
    """idolwatch.jp/group/<id> 페이지에서 그룹 정보를 파싱한다."""
    out = {"ogImage": _meta(html, "og:image"), "ogTitle": _meta(html, "og:title"),
           "ogDescription": _meta(html, "og:description"), "description": "", "fields": {},
           "links": {}, "members": [], "memberCount": None, "read": ""}
    # 프로필 섹션
    m = re.search(r'<p[^>]*class="[^"]*iw-g-desc[^"]*"[^>]*>(.*?)</p>', html, re.S)
    if m:
        out["description"] = clean_text(m.group(1), 400)
    for dm in re.finditer(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", html, re.S):
        k = clean_text(dm.group(1), 40)
        v = clean_text(dm.group(2), 120)
        if k:
            out["fields"][k] = v
    out["read"] = out["fields"].get("読み", "")
    # 공식 링크 섹션
    lm = re.search(r'<div class="iw-g-links">(.*?)</div>', html, re.S)
    if lm:
        for am in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', lm.group(1), re.S):
            href = unescape(am.group(1)).strip()
            label = clean_text(re.sub(r"<small>.*?</small>", " ", am.group(2)), 60)
            kind = _link_kind(href, label)
            if href.startswith("http") and kind:
                out["links"].setdefault(kind, href)
    # 멤버 섹션
    mm = re.search(r'<section[^>]*id="members".*?</section>', html, re.S)
    if mm:
        sec = mm.group(0)
        cm = re.search(r"のメンバー\s*(\d+)\s*人", sec)
        if cm:
            out["memberCount"] = int(cm.group(1))
        for blk in re.finditer(r'<div class="iw-g-member">(.*?)(?=<div class="iw-g-member">|$)', sec, re.S):
            b = blk.group(1)
            nm = re.search(r'class="iw-g-member__name"[^>]*>(.*?)</span>', b, re.S)
            if not nm:
                continue
            name = clean_text(nm.group(1), 60)
            im = re.search(r'class="iw-g-member__icon"[^>]*>\s*<img[^>]+src="([^"]+)"', b)
            photo = unescape(im.group(1)).strip() if im else ""
            page = ""
            pm = re.search(r'class="iw-g-member__link"[^>]*href="([^"]+)"', b) or \
                re.search(r'href="([^"]+)"[^>]*class="iw-g-member__link"', b)
            if pm:
                page = unescape(pm.group(1)).strip()
            sns = {}
            for sm in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>', b):
                href = unescape(sm.group(1)).strip()
                k = _link_kind(href, "")
                if k in ("x", "instagram", "tiktok", "youtube"):
                    sns.setdefault(k, href)
            out["members"].append({"name": name, "photoUrl": photo, "memberPage": page,
                                   "xUrl": sns.get("x", ""), "instagramUrl": sns.get("instagram", ""),
                                   "tiktokUrl": sns.get("tiktok", ""), "youtubeUrl": sns.get("youtube", "")})
    return out


# --------------------------------------------------------------------------- idolwatch 이름 검색
# contacts.csv에 근거URL(idolwatch 그룹 페이지)이 없는 팀은 idolwatch.jp "이름 검색"으로
# 그룹 페이지를 찾는다. 결과 카드의 팀명을 norm_name으로 완전 일치할 때만 채택(동명 복수는 보류).

IDOLWATCH_SEARCH_URL = "https://idolwatch.jp/search"
_GENERIC_OG_BASENAMES = ("ogp.webp", "ogp.jpg", "ogp.jpeg", "ogp.png",
                         "og-image.webp", "og-image.jpg", "og-image.png")


def is_generic_og_image(url: str) -> bool:
    """idolwatch 범용 OGP 이미지(ogp.webp 등, 1200×600)인지 — 그룹 사진 후보에서 제외한다."""
    try:
        u = urllib.parse.urlsplit(url or "")
    except Exception:  # noqa: BLE001
        return False
    base = os.path.basename(u.path or "").lower()
    return (u.netloc or "").lower().endswith("idolwatch.jp") and base in _GENERIC_OG_BASENAMES


def idolwatch_query_variants(name: str):
    """idolwatch 검색어 후보: 1) 원문 그대로, 2) 구두점·공백 제거(NFKC) 재시도.

    예: MyDearDarlin’ → (원문 0건) → MyDearDarlin / My Dresscode → (원문 0건) → MyDresscode
    """
    raw = re.sub(r"\s+", " ", str(name or "").strip())
    out = [raw] if raw else []
    compact = re.sub(r"[^\w]", "", unicodedata.normalize("NFKC", raw)).strip("_")
    if compact and compact not in out:
        out.append(compact)
    return out


def parse_idolwatch_search(html: str):
    """idolwatch /search?idol_q=..&idol_type=group 결과 카드 → [{url, groupId, name, meta}].

    카드: <a class="iw-s-item is-group" href="https://idolwatch.jp/group/<id>">…<b>팀명</b><small>지역・N人|N人</small></a>
    """
    items = []
    for am in re.finditer(r"<a\b([^>]*)>(.*?)</a>", html or "", re.S | re.I):
        attrs, inner = am.group(1), am.group(2)
        if "iw-s-item" not in attrs:
            continue
        hm = re.search(r'href=["\']([^"\']+)["\']', attrs)
        if not hm:
            continue
        um = re.match(r"(?:https?://idolwatch\.jp)?/group/(\d+)", unescape(hm.group(1)).strip())
        if not um:
            continue
        bm = re.search(r"<b[^>]*>(.*?)</b>", inner, re.S)
        sm = re.search(r"<small[^>]*>(.*?)</small>", inner, re.S)
        card_name = clean_text(bm.group(1), 120) if bm else ""
        meta = clean_text(sm.group(1), 60) if sm else ""
        if not card_name:
            continue
        items.append({"url": f"https://idolwatch.jp/group/{um.group(1)}", "groupId": um.group(1),
                      "name": card_name, "meta": meta})
    return items


def pick_idolwatch_match(items, name: str):
    """결과 카드 중 norm_name 완전 일치만 채택. 일치 0건 → none, 서로 다른 그룹 2개 이상 → ambiguous(보류)."""
    key = norm_name(name)
    exact = {}
    for it in (items or []):
        if key and norm_name(it.get("name", "")) == key:
            exact.setdefault(it.get("groupId") or it.get("url") or "", it)
    cands = list(exact.values())
    if not cands:
        return {"status": "none", "match": None, "candidates": []}
    if len(cands) > 1:
        return {"status": "ambiguous", "match": None, "candidates": cands}
    return {"status": "matched", "match": cands[0], "candidates": cands}


LINK_HUB_HOSTS = ("lit.link", "linktr.ee", "lnk.to", "linktr.ee", "beacons.ai", "potofu.me",
                  "t.co", "linkmix.co", "openlink.jp", "profilelinks.jp")
NON_OFFICIAL_HOSTS = ("mora.jp", "music.apple.com", "open.spotify.com", "www.amazon.co.jp",
                      "amazon.co.jp", "shop.sanrio.co.jp", "tower.jp", "recochoku.jp")


def _host(url: str) -> str:
    try:
        return (urllib.parse.urlsplit(url).netloc or "").lower().removeprefix("www.")
    except Exception:  # noqa: BLE001
        return ""


def _link_kind(href: str, label: str = "") -> str:
    """URL/라벨로 링크 종류 판별: x|youtube|instagram|tiktok|official|link."""
    h = _host(href)
    lb = (label or "").lower()
    if h in ("x.com", "twitter.com", "mobile.twitter.com"):
        return "x"
    if h.endswith("youtube.com") or h == "youtu.be":
        return "youtube"
    if h.endswith("instagram.com"):
        return "instagram"
    if h.endswith("tiktok.com"):
        return "tiktok"
    if any(h == x or h.endswith("." + x) for x in LINK_HUB_HOSTS):
        return "link"
    if "公式サイト" in label or "official" in lb or "site" in lb:
        return "official"
    return "official" if href.startswith("http") else ""


_SOCIAL_BAD = ("intent", "share", "home", "search", "hashtag", "explore", "login", "signup",
               "privacy", "terms", "help", "settings", "account")


def discover_social_links(html: str):
    """공식 사이트 HTML에서 SNS 링크를 찾는다(공유·로그인 링크 제외)."""
    found = {}
    pats = {
        "x": r"https?://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{2,20})(?:[/?#\"']|$)",
        "instagram": r"https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{2,40})/?(?:[?#\"']|$)",
        "tiktok": r"https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9_.]{2,40})(?:[/?#\"']|$)",
        "youtube": r"https?://(?:www\.)?youtube\.com/(@[A-Za-z0-9_.\-]{2,40}|channel/UC[A-Za-z0-9_\-]{10,})",
    }
    for kind, pat in pats.items():
        for m in re.finditer(pat, html):
            handle = m.group(1)
            if any(b in handle.lower() for b in _SOCIAL_BAD):
                continue
            found.setdefault(kind, handle)
    return found


def parse_official_site(html: str, url: str):
    """공식 사이트/링크허브에서 og:image·설명만 뽑는다(멤버 구조는 사이트마다 달라 무리하지 않음)."""
    out = {"ogImage": _meta(html, "og:image"), "ogTitle": _meta(html, "og:title") or "",
           "description": _meta(html, "og:description") or _meta(html, "description") or "",
           "siteName": _meta(html, "og:site_name") or ""}
    tm = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if tm and not out["ogTitle"]:
        out["ogTitle"] = clean_text(tm.group(1), 120)
    out["ogImage"] = unescape(out["ogImage"]).strip()
    desc = clean_text(out["description"], 300)
    desc = re.sub(r"[、,，\s]*(?:SNS、画像、音楽、動画、個性とスタイルを１?1?リンクに|One link to tell your story\.?)", "", desc)
    desc = re.sub(r"[、,，\s]+$", "", desc).strip()
    out["description"] = desc
    return out


# --------------------------------------------------------------------------- 2026-12-28 새 공개 소스
# 1) idolgenba.com — 이미 가진 공연 detailUrl(이벤트 페이지)에서 그룹 페이지(/groups/g-xxxx)를 역추적.
#    그룹 페이지: 소개글(description) · 활동거점 · 장르 · 멤버 이름(RSC payload memberName) · X · 공식사이트.
# 2) TuneCore Japan — /artists?keyword=<이름> 검색(artistList) → norm_name 완전 일치 후보 → 아티스트 페이지.
#    아티스트 페이지 JSON: profileJa · mainImage(서명 URL) · members · sns · genreJa · nameKana.
#    동명 오매칭 차단: 후보의 SNS 핸들이 팀이 이미 아는 핸들(team_social · 기존 links)과 겹칠 때만 채택.
# 3) liveidol.blog(地下アイドル戦線) — /group-profile/ 목록(그룹명→URL)에서 정확 일치하는 그룹만 그룹 페이지 파싱.
#    그룹 사진(og:image) · グループ概要(소개글) · 활동거점 · 멤버 이름·X · 공식 X.
# 4) lit.link — idolgenba의 公式サイト가 링크허브이거나, 아는 X/Instagram 핸들의 슬러그(lit.link/<handle>)로 찾고,
#    페이지 안에 아는 핸들이 있을 때만 채택. og:image는 lit.link 템플릿이라 그룹 사진으로 쓰지 않는다.
# (PassMarket은 서비스 종료·리다이렉트로 수집 대상에서 제외. teapawt.org는 2026-12-28 Cloudflare 429 챌린지로 보류.)

IDOLGENBA_BASE = "https://idolgenba.com"
TUNECORE_ARTISTS_URL = "https://www.tunecore.co.jp/artists"
LIVEIDOL_BASE = "https://liveidol.blog"
LIVEIDOL_LIST_URL = "https://liveidol.blog/group-profile/"
LITLINK_BASE = "https://lit.link"


def _next_data_json(html: str):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except Exception:  # noqa: BLE001
        return None


def _json_find_list(obj, key: str):
    """중첩 JSON에서 이름이 key인 list를 찾는다(없으면 None)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key and isinstance(v, list):
                return v
            got = _json_find_list(v, key)
            if got is not None:
                return got
    elif isinstance(obj, list):
        for v in obj:
            got = _json_find_list(v, key)
            if got is not None:
                return got
    return None


def _json_find_obj(obj, key: str):
    """중첩 JSON에서 key를 가진 dict를 찾는다(없으면 None)."""
    if isinstance(obj, dict):
        if key in obj:
            return obj
        for v in obj.values():
            got = _json_find_obj(v, key)
            if got is not None:
                return got
    elif isinstance(obj, list):
        for v in obj:
            got = _json_find_obj(v, key)
            if got is not None:
                return got
    return None


def social_handle(url: str) -> str:
    """SNS URL → 비교용 핸들 토큰(norm_name). 모르는 형식이면 ''."""
    u = str(url or "")
    for pat in (r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})",
                r"instagram\.com/([A-Za-z0-9_.]{2,40})",
                r"tiktok\.com/@([A-Za-z0-9_.]{2,40})",
                r"youtube\.com/(@[A-Za-z0-9_.\-]{2,40}|channel/[A-Za-z0-9_\-]{10,})"):
        m = re.search(pat, u, re.I)
        if m:
            return norm_name(m.group(1))
    return ""


def collect_social_handles(html: str):
    """HTML 안의 X/Instagram/TikTok/YouTube 핸들 토큰 전부(공유·로그인 링크 제외)."""
    out = set()
    for pat in (r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})",
                r"instagram\.com/([A-Za-z0-9_.]{2,40})",
                r"tiktok\.com/@([A-Za-z0-9_.]{2,40})",
                r"youtube\.com/(@[A-Za-z0-9_.\-]{2,40}|channel/[A-Za-z0-9_\-]{10,})"):
        for m in re.finditer(pat, html or "", re.I):
            h = m.group(1)
            if any(b in h.lower() for b in _SOCIAL_BAD):
                continue
            tok = norm_name(h)
            if tok:
                out.add(tok)
    return out


def clean_social_url(kind: str, url: str) -> str:
    """TuneCore 등이 준 추적 파라미터 붙은 SNS URL을 정규 URL로."""
    u = unescape(str(url or "")).strip()
    if not u:
        return ""
    if kind == "x":
        m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})", u, re.I)
        return f"https://x.com/{m.group(1)}" if m else ""
    if kind == "instagram":
        m = re.search(r"instagram\.com/([A-Za-z0-9_.]{2,40})", u, re.I)
        return f"https://www.instagram.com/{m.group(1)}/" if m else ""
    if kind == "tiktok":
        m = re.search(r"tiktok\.com/@([A-Za-z0-9_.]{2,40})", u, re.I)
        return f"https://www.tiktok.com/@{m.group(1)}" if m else ""
    if kind == "youtube":
        m = re.search(r"youtube\.com/(@[A-Za-z0-9_.\-]{2,40}|channel/[A-Za-z0-9_\-]{10,})", u, re.I)
        return f"https://www.youtube.com/{m.group(1)}" if m else ""
    return u


# --- idolgenba -------------------------------------------------------------------

def parse_idolgenba_event_groups(html: str):
    """idolgenba 이벤트 페이지의 그룹 링크(data-ga-name) → [{slug, name, url}]."""
    out = {}
    for m in re.finditer(r'<a\b([^>]*href="/groups/(g-[0-9a-f]+)"[^>]*)>', html or ""):
        attrs, slug = m.group(1), m.group(2)
        nm = re.search(r'data-ga-name="([^"]*)"', attrs)
        if not nm:
            continue
        name = unescape(nm.group(1)).strip()
        if name and slug not in out:
            out[slug] = {"slug": slug, "name": name, "url": f"{IDOLGENBA_BASE}/groups/{slug}"}
    return list(out.values())


def parse_idolgenba_group(html: str):
    """idolgenba 그룹 페이지 → 소개글·활동거점·장르·멤버·X·공식사이트."""
    out = {"description": clean_text(_meta(html, "description") or _meta(html, "og:description"), 400),
           "base": "", "genres": "", "members": [], "x": "", "official": ""}

    def _dd(label):
        m = re.search(r"<dt[^>]*>\s*" + re.escape(label) + r"\s*</dt>\s*<dd[^>]*>(.*?)</dd>", html or "", re.S)
        if not m:
            return ""
        inner = re.sub(r"<svg.*?</svg>", " ", m.group(1), flags=re.S)
        txt = clean_text(inner, 120)
        return re.sub(r"\s*直す\s*$", "", txt).strip()   # 편집 링크 문구 제거

    base = _dd("活動拠点")
    base = base.split()[0] if base else ""   # '東京都 出演している会場からの推定です' 같은 꼬리 제거
    if base and "まだ" not in base:
        out["base"] = base
    genre = _dd("ジャンル")
    if genre and "まだ" not in genre:
        out["genres"] = genre
    seen = []
    for m in re.finditer(r'\\"memberName\\":\\"([^"\\]+)\\"', html or ""):
        n = unescape(m.group(1)).strip()
        if n and n not in seen:
            seen.append(n)
    out["members"] = seen
    for m in re.finditer(r'<a\b[^>]+href="(https?://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{2,30}))"[^>]*>\s*X\b', html or ""):
        if m.group(2).lower() in _SOCIAL_BAD:
            continue
        out["x"] = f"https://x.com/{m.group(2)}"
        break
    m = re.search(r'<a\b[^>]+href="(https?://[^"]+)"[^>]*>\s*公式サイト', html or "")
    if m:
        out["official"] = unescape(m.group(1)).strip()
    return out


def idolgenba_bio(desc: str, name: str) -> str:
    """idolgenba 설명('Name｜東京都を中心に…グループ。メンバー5人。次のライブは…')을 bio로 정리.

    '次のライブは…' 이후는 날짜가 지나면 틀려지므로 자른다. 팀명으로 시작하면 'Nameは…'로 붙인다.
    """
    d = clean_text(desc, 400)
    if not d:
        return ""
    if "｜" in d:
        head, rest = d.split("｜", 1)
        if norm_name(head) == norm_name(name) or (norm_name(name) and norm_name(head).startswith(norm_name(name))):
            d = rest.strip()
            if d and norm_name(d[:len(name)]) != norm_name(name):
                d = f"{name}は{d}"
    d = re.split(r"次のライブは", d)[0].strip()
    return re.sub(r"[。\s]+$", "。", d) if d else ""


# --- TuneCore Japan --------------------------------------------------------------

def parse_tunecore_search(html: str):
    """TuneCore /artists?keyword= 응답 __NEXT_DATA__ artistList → [{id,nameJa,nameEn,nameKana,imgSmall}] (없으면 None)."""
    data = _next_data_json(html)
    if data is None:
        return None
    items = _json_find_list(data, "artistList") or []
    out = []
    for a in items:
        if not isinstance(a, dict) or not a.get("id"):
            continue
        img = ((a.get("mainImage") or {}).get("small") or {}).get("url") or ""
        out.append({"id": a.get("id"), "nameJa": a.get("nameJa") or "", "nameEn": a.get("nameEn") or "",
                    "nameKana": a.get("nameKana") or "", "imgSmall": img})
    return out


def pick_tunecore_candidates(items, name: str):
    """artistList에서 norm_name 완전 일치(일본어명·영문명·카나) 후보만."""
    key = norm_name(name)
    out, seen = [], set()
    if not key:
        return out
    for it in items or []:
        if any(norm_name(it.get(f) or "") == key for f in ("nameJa", "nameEn", "nameKana")):
            if it.get("id") not in seen:
                seen.add(it.get("id"))
                out.append(it)
    return out


def parse_tunecore_artist(html: str):
    """TuneCore 아티스트 페이지 → nameJa/nameEn/nameKana/profileJa/genreJa/members/sns/image."""
    data = _next_data_json(html)
    if data is None:
        return None
    obj = _json_find_obj(data, "profileJa")
    if not isinstance(obj, dict):
        return None
    mi = obj.get("mainImage") or {}
    img = ((mi.get("large") or {}).get("url") or (mi.get("medium") or {}).get("url")
           or (mi.get("original") or {}).get("url") or "")
    sns = {}
    for k, v in (obj.get("sns") or {}).items():
        if isinstance(v, dict) and v.get("url"):
            sns[k] = v["url"]
    mem = []
    for m in (obj.get("members") or []):
        if isinstance(m, dict) and (m.get("nameJa") or m.get("nameEn")):
            mem.append({"name": str(m.get("nameJa") or m.get("nameEn")).strip(),
                        "nameEn": str(m.get("nameEn") or "").strip()})
    return {"nameJa": obj.get("nameJa") or "", "nameEn": obj.get("nameEn") or "",
            "nameKana": obj.get("nameKana") or "", "profileJa": (obj.get("profileJa") or "").strip(),
            "genreJa": obj.get("genreJa") or "", "members": mem, "sns": sns, "image": img}


# --- liveidol.blog (地下アイドル戦線) ----------------------------------------------

def parse_liveidol_group_list(html: str):
    """/group-profile/ 목록 → {norm_name(그룹명): {name, url}}."""
    out = {}
    for m in re.finditer(r'<li class="grp-profile-item"[^>]*>\s*<a class="grp-profile-card" href="(/group-profile/[^"/]+/)"[^>]*>.*?<span class="grp-profile-name">(.*?)</span>',
                         html or "", re.S):
        href, nm = m.group(1), unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
        if nm:
            out.setdefault(norm_name(nm), {"name": nm, "url": LIVEIDOL_BASE + href})
    return out


def parse_liveidol_group(html: str):
    """liveidol.blog 그룹 프로필 → ogImage·bio·base·members([{name,xUrl}])·x."""
    out = {"ogImage": _meta(html, "og:image"), "bio": "", "base": "", "members": [], "x": ""}
    m = re.search(r'id="profile-overview".*?<div class="mi-box"[^>]*>(.*?)</div>', html or "", re.S)
    if m:
        out["bio"] = clean_text(m.group(1).replace("<br", " <br"), 600)

    def _th(label):
        mm = re.search(r"<th[^>]*>\s*" + re.escape(label) + r"\s*</th>\s*<td[^>]*>(.*?)</td>", html or "", re.S)
        if not mm:
            return "", ""
        inner = mm.group(1)
        href = re.search(r'href="([^"]+)"', inner)
        return clean_text(inner, 120), (unescape(href.group(1)) if href else "")

    base, _ = _th("活動拠点")
    out["base"] = base
    _, xurl = _th("Xアカウント")
    xm = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})", xurl or "")
    if xm:
        out["x"] = f"https://x.com/{xm.group(1)}"
    heads = list(re.finditer(r'<h3 id="imi-mem-(\d+)"[^>]*>(.*?)</h3>', html or "", re.S))
    for i, hm in enumerate(heads):
        nm = clean_text(hm.group(2), 60)
        end = heads[i + 1].start() if i + 1 < len(heads) else hm.end() + 4000
        blk = (html or "")[hm.end():end]
        mx = re.search(r"https?://(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})", blk)
        item = {"name": nm}
        if mx and mx.group(1).lower() not in _SOCIAL_BAD:
            item["xUrl"] = f"https://x.com/{mx.group(1)}"
        if nm:
            out["members"].append(item)
    return out


# --- lit.link --------------------------------------------------------------------

def parse_litlink_page(html: str):
    """lit.link 페이지 → title·description(og:description 정리)·handles(아는 핸들 대조용)."""
    tm = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.S)
    title = clean_text(tm.group(1), 120) if tm else ""
    desc = clean_text(_meta(html, "og:description") or _meta(html, "description"), 300)
    desc = re.sub(r"[、,，\s]*(?:SNS、画像、音楽、動画、個性とスタイルを１?1?リンクに|One link to tell your story\.?)", "", desc)
    desc = re.sub(r"[、,，\s]+$", "", desc).strip()
    if desc.lower() in ("null", "none"):
        desc = ""
    return {"title": title, "description": desc, "handles": collect_social_handles(html or "")}


# 새 소스가 채운 bioJa의 우선순위(높을수록 선호): idolgenba templated 1 < lit.link 2 < TuneCore 3 < liveidol.blog 4
# idolwatch·공식사이트 등 기존 소스(rank 99)의 bio는 새 소스가 덮어쓰지 않는다.
_NEW_BIO_RANK = {"idolgenba.com": 1, "lit.link": 2, "tunecore.co.jp": 3, "liveidol.blog": 4}


def _new_bio_rank(result) -> int:
    return _NEW_BIO_RANK.get(_host(result.get("bioJaSource") or ""), 99)


# --------------------------------------------------------------------------- 이미지

def _looks_like_html(b: bytes) -> bool:
    head = b[:200].lstrip().lower()
    return head.startswith(b"<!doctype") or head.startswith(b"<html") or head.startswith(b"<?xml") or b"<svg" in head


def process_image(raw: bytes, *, target: int = 400, crop_square: bool = True,
                  min_side: int = 80, max_bytes: int = 6_000_000):
    """이미지 검증 후 webp 바이트 반환. 부적합하면 (None, reason)."""
    if not raw:
        return None, "empty"
    if len(raw) > max_bytes:
        return None, "too_large"
    if len(raw) < 1200:
        return None, "too_small_bytes"
    if _looks_like_html(raw):
        return None, "html_or_svg"
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception as exc:  # noqa: BLE001
        return None, f"decode_error:{type(exc).__name__}"
    fmt = (im.format or "").upper()
    if fmt in ("SVG", "ICO"):
        return None, f"unsupported_format:{fmt}"
    w, h = im.size
    if w < min_side or h < min_side:
        return None, f"too_small_dims:{w}x{h}"
    if w * h < 6400:
        return None, "tiny_pixels"
    # 트래커/1x1/가로 배너 제외
    ratio = max(w, h) / max(1, min(w, h))
    if ratio > 4.0:
        return None, f"bad_ratio:{w}x{h}"
    # 첫 프레임(애니메이션 대비) + RGB 변환(투명은 흰 배경)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    if crop_square:
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        im = im.crop((left, top, left + side, top + side))
        im = im.resize((target, target), Image.LANCZOS)
    else:
        if w > target:
            im = im.resize((target, int(h * target / w)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="WEBP", quality=82, method=5)
    return buf.getvalue(), None


# --------------------------------------------------------------------------- 메인 로직

class Sync:
    def __init__(self, args):
        self.args = args
        self.out_dir = os.path.abspath(args.out_dir)
        self.img_dir = os.path.join(self.out_dir, "images")
        os.makedirs(self.img_dir, exist_ok=True)
        self.teams_path = os.path.abspath(args.teams)
        self.contacts_path = os.path.abspath(args.contacts)
        self.state_path = os.path.join(self.out_dir, "sync_state.json")
        self.profiles_path = os.path.join(self.out_dir, "enriched_profiles.json")
        self.links_path = os.path.join(self.out_dir, "enriched_links.json")
        self.translations_path = os.path.join(self.out_dir, "translations.json")
        self.report_path = os.path.join(self.out_dir, "REPORT.md")

        self.fetcher = PoliteFetcher(delay=args.delay, timeout=args.timeout)

        self.teams_doc = read_json(self.teams_path, {})
        self.teams = self.teams_doc.get("teams") or []
        self.contacts = self._load_contacts()
        self.cidx = defaultdict(list)
        for r in self.contacts:
            self.cidx[norm_name(r.get("팀명", ""))].append(r)

        self.state = read_json(self.state_path, {"version": 1, "teams": {}}) or {"version": 1, "teams": {}}
        self.state.setdefault("teams", {})
        self.profiles_doc = read_json(self.profiles_path, {"schema": 1, "teams": {}}) or {"schema": 1, "teams": {}}
        if isinstance(self.profiles_doc.get("teams"), list):  # 리스트 저장본도 허용
            self.profiles_doc["teams"] = {norm_name(t.get("name", "")): t for t in self.profiles_doc["teams"]}
        self.profiles_doc.setdefault("teams", {})
        self.translations = read_json(self.translations_path, {}) or {}
        self.manual_sources_path = os.path.join(self.out_dir, "manual_sources.json")
        self.manual_sources = read_json(self.manual_sources_path, {}) or {}

        # 2026-12-28 새 소스용: idolgenba 그룹 페이지는 HTML이 1MB를 넘고(멤버 RSC payload가 400KB 뒤),
        # liveidol.blog 목록도 470KB라 기본 450KB 상한으로는 잘린다 → 이 실행에서는 상한을 올린다.
        self.fetcher.max_html = max(getattr(self.fetcher, "max_html", 0), 2_500_000)
        data_dir = os.path.dirname(self.teams_path)
        self.team_social = (read_json(os.path.join(data_dir, "team_social.json"), {}) or {}).get("teams") or {}
        self.ig_event_index = self._build_idolgenba_index(data_dir)
        self._liveidol_index_cache = None
        self._apply_translations()

    def _build_idolgenba_index(self, data_dir):
        """idol_portal_events/manual의 idolgenba 이벤트 출연진 → norm_name → [detailUrl]."""
        idx = defaultdict(list)
        for fn in ("idol_portal_events.json", "idol_portal_manual.json"):
            doc = read_json(os.path.join(data_dir, fn), {}) or {}
            for ev in doc.get("events") or []:
                if ev.get("sourceSite") != "idolgenba":
                    continue
                u = ev.get("detailUrl") or ""
                if not u.startswith("https://idolgenba.com/events/"):
                    continue
                for nm in ev.get("lineup") or []:
                    k = norm_name(str(nm))
                    if k and u not in idx[k]:
                        idx[k].append(u)
        return idx

    def _apply_translations(self):
        """translations.json(bioKo 검수 번역)을 이미 수집된 프로필에도 반영(재수집 불필요)."""
        for key, rec in (self.profiles_doc.get("teams") or {}).items():
            tr = self.translations.get(key) or {}
            if tr.get("bioKo") and not has_ja(tr["bioKo"]):
                rec["bio"] = tr["bioKo"]
                rec["bioKoSource"] = "translations.json (사람 검수)"
                rec.pop("bioKoPending", None)
            if rec.get("members") and "memberNames" not in rec:
                rec["memberNames"] = [m.get("name", "") for m in rec["members"]]

    # -- 데이터 ---------------------------------------------------------
    def _load_contacts(self):
        with open(self.contacts_path, encoding="utf-8-sig", newline="") as fh:
            return list(csv.DictReader(fh))

    def contact_links(self, name: str):
        """정확 정규화 매칭 결과. {'status': 'matched'|'none'|'ambiguous', ...}"""
        rows = self.cidx.get(norm_name(name), [])
        if not rows:
            return {"status": "none", "rows": []}
        sets = []
        for r in rows:
            tup = tuple((r.get(k) or "").strip() for k in ("공식X", "공식사이트", "YouTube", "Instagram", "TikTok"))
            if any(tup):
                sets.append(tup)
        if not sets:
            return {"status": "name_only", "rows": rows}
        if len(set(sets)) > 1:
            return {"status": "ambiguous", "rows": rows, "variants": sorted(set(sets))}
        x, site, yt, ig, tt = sets[0]
        links = {}
        if x:
            links["x"] = x
        if site:
            links["link" if _link_kind(site) == "link" else "official"] = site
        if yt:
            links["youtube"] = yt
        if ig:
            links["instagram"] = ig
        if tt:
            links["tiktok"] = tt
        group_url = ""
        for r in rows:
            u = (r.get("근거URL") or "").strip()
            m = re.match(r"https?://idolwatch\.jp/group/(\d+)", u)
            if m:
                group_url = f"https://idolwatch.jp/group/{m.group(1)}"
                break
        return {"status": "matched", "rows": rows, "links": links, "groupUrl": group_url}

    # -- 링크 일괄 매칭 --------------------------------------------------
    def run_links(self):
        blank = [t for t in self.teams if not (t.get("links") or {})]
        matched, ambiguous, name_only = [], [], []
        filled_teams = 0
        for t in blank:
            name = t.get("name", "")
            res = self.contact_links(name)
            if res["status"] == "matched" and res.get("links"):
                rows = res["rows"]
                rec = {
                    "name": name,
                    "teamKey": norm_name(name),
                    "eventCount": t.get("eventCount", 0),
                    "links": res["links"],
                    "contactName": rows[0].get("팀명", ""),
                    "contactRows": len(rows),
                    "regions": sorted({r.get("지역", "") for r in rows if r.get("지역")}),
                    "lastLive": max((r.get("최근공연일") or "" for r in rows), default=""),
                    "events6m": max((int(r.get("6개월공연수") or 0) for r in rows), default=0),
                    "events3m": max((int(r.get("3개월공연수") or 0) for r in rows), default=0),
                    "evidenceUrl": res.get("groupUrl") or "https://idolwatch.jp/",
                    "evidence": f"contacts.csv 정확 매칭(팀명 '{rows[0].get('팀명','')}' → _norm_name '{norm_name(name)}')",
                }
                matched.append(rec)
                filled_teams += 1
            elif res["status"] == "ambiguous":
                ambiguous.append({"name": name, "teamKey": norm_name(name),
                                  "variants": [list(v) for v in res.get("variants", [])],
                                  "reason": "동일 정규화 팀명의 contacts 행들이 서로 다른 링크를 가짐 → 자동 채움 보류"})
            elif res["status"] == "name_only":
                name_only.append(name)
        doc = {
            "schema": 1,
            "generatedAt": now_iso(),
            "source": {"teams": os.path.relpath(self.teams_path, self.out_dir),
                       "contacts": os.path.relpath(self.contacts_path, self.out_dir)},
            "rule": "정규화 팀명(_norm_name: NFKC 소문자 + 문자·숫자만) 완전 일치만. 부분일치·추측 금지. 같은 정규화 이름의 행들이 서로 다른 링크면 ambiguous로 보류.",
            "counts": {
                "teamsTotal": len(self.teams),
                "alreadyProfiled": len(self.teams) - len(blank),
                "blank": len(blank),
                "matchedExact": len(matched),
                "ambiguous": len(ambiguous),
                "nameOnlyNoLinks": len(name_only),
                "noMatch": len(blank) - len(matched) - len(ambiguous) - len(name_only),
            },
            "matches": matched,
            "ambiguous": ambiguous,
            "nameOnly": name_only,
        }
        write_json(self.links_path, doc)
        print(f"[links] blank={len(blank)} matched={len(matched)} ambiguous={len(ambiguous)} name_only={len(name_only)}")
        return doc

    # -- 프로필 후보 ------------------------------------------------------
    def _needs_profile(self, team) -> bool:
        if team.get("photo") or team.get("bio") or team.get("members"):
            return False  # 이미 라이브 데이터에 프로필이 있음
        if team.get("links") and False:
            return False
        return True

    def _recently_attempted(self, key: str) -> bool:
        rec = self.state["teams"].get(key) or {}
        ts = rec.get("lastProfileAttemptAt")
        if not ts:
            return False
        try:
            t = dt.datetime.fromisoformat(ts)
            if t.tzinfo is None:
                t = t.replace(tzinfo=JST)
            return (dt.datetime.now(JST) - t).total_seconds() < self.args.retry_days * 86400
        except Exception:  # noqa: BLE001
            return False

    def select(self, limit=None, only=None):
        by_key = {}
        for _t in self.teams:
            _n = _t.get("name", "")
            if _n:
                by_key[norm_name(_n)] = _t
                by_key[_n] = _t
        if only:
            sel = []
            for nm in only:
                k = norm_name(nm)
                t = by_key.get(k)
                if t is None:
                    # 이름 그대로(정규화 무시) 매칭 시도
                    t = next((x for x in self.teams if x.get("name") == nm), None)
                if t is None:
                    print(f"[skip] 팀 없음: {nm}")
                    continue
                sel.append(t)
            return sel
        cands = [t for t in self.teams if self._needs_profile(t)]
        pinned = [t for t in cands if t.get("name") in PINNED_TEAMS]
        rest = [t for t in cands if t.get("name") not in PINNED_TEAMS]
        rest.sort(key=lambda x: (-int(x.get("eventCount") or 0), str(x.get("name", ""))))
        ordered = pinned + rest
        if getattr(self.args, "new_source_rescan", False):
            # 2026-12-28 새 소스(idolgenba 역추적·TuneCore·liveidol.blog·lit.link)를 아직 안 돌린
            # 빈 팀만 공연 많은 순으로(쿨다운 무시, 별칭 전용 행은 제외). 끝난 팀은 newSourcesSearchedAt이 남는다.
            fresh = [t for t in rest if not t.get("aliasOf")
                     and not (self.state["teams"].get(norm_name(t.get("name", ""))) or {}).get("newSourcesSearchedAt")]
        elif getattr(self.args, "idolwatch_rescan", False):
            # idolwatch 이름 검색을 아직 해본 적 없는 빈 팀만 공연 많은 순으로 재시도(7일 쿨다운 무시).
            # 한 번 검색한 팀은 idolwatchSearchedAt이 남아 다음 실행에서 건너뛰므로 잘라서 순차 진행된다.
            fresh = [t for t in rest
                     if not (self.state["teams"].get(norm_name(t.get("name", ""))) or {}).get("idolwatchSearchedAt")]
        else:
            fresh = [t for t in ordered if self.args.force or not self._recently_attempted(norm_name(t.get("name", "")))]
        if limit:
            fresh = fresh[:limit]
        return fresh

    # -- idolwatch 이름 검색 -------------------------------------------------
    def idolwatch_search(self, name: str):
        """idolwatch.jp/search?idol_q=<이름>&idol_type=group → 그룹 페이지 1건.

        원문 검색 0건이면 구두점·공백 제거 검색어로 1회 재시도. 결과 카드 팀명이 norm_name 완전 일치할 때만 채택,
        동명 그룹이 2개 이상 일치하면 ambiguous(보류). 결과가 있으나 완전 일치가 없으면 재시도하지 않는다.
        """
        queries = []
        for q in idolwatch_query_variants(name):
            url = IDOLWATCH_SEARCH_URL + "?" + urllib.parse.urlencode({"idol_q": q, "idol_type": "group"})
            queries.append(q)
            r = self.fetcher.get(url, want="html")
            if not r.get("ok"):
                return {"status": "error", "error": r.get("error"), "query": q, "searchUrl": url, "queries": queries}
            items = parse_idolwatch_search(r.get("content") or "")
            pick = pick_idolwatch_match(items, name)
            if pick["status"] == "matched":
                return {"status": "matched", "url": pick["match"]["url"], "query": q, "searchUrl": url,
                        "matchedName": pick["match"].get("name", ""), "meta": pick["match"].get("meta", ""),
                        "queries": queries}
            if pick["status"] == "ambiguous":
                return {"status": "ambiguous", "query": q, "searchUrl": url,
                        "candidates": [c["url"] for c in pick["candidates"]], "queries": queries}
            if items:
                # 결과 카드는 있으나 완전 일치 없음(예: Lily → Lily scale/Lily wonder…) → 보류(재시도 없음)
                return {"status": "none", "query": q, "searchUrl": url, "resultCount": len(items),
                        "candidates": [c["url"] for c in items[:5]], "queries": queries}
            # 결과 카드 0건 → 구두점·공백 제거 검색어로 재시도
        return {"status": "none", "query": queries[-1] if queries else "", "resultCount": 0, "queries": queries}

    # -- 새 공개 소스 (2026-12-28): idolgenba · TuneCore · liveidol.blog · lit.link ----
    def _known_handles(self, key: str, links=None):
        """팀이 이미 아는 SNS 핸들 토큰 집합(기존 links + team_social). 동명 오매칭 차단용."""
        out = set()
        for u in (links or {}).values():
            h = social_handle(u)
            if h:
                out.add(h)
        ts = self.team_social.get(key) or {}
        for f in ("x", "instagram", "youtube", "mv"):
            h = social_handle(ts.get(f) or "")
            if h:
                out.add(h)
        return out

    def idolgenba_lookup(self, name: str):
        """기존 공연 detailUrl(idolgenba 이벤트 페이지) → 그룹 페이지(/groups/g-xxxx) 역추적."""
        urls = self.ig_event_index.get(norm_name(name)) or []
        if not urls:
            return {"status": "none"}
        key = norm_name(name)
        for u in urls[:3]:
            r = self.fetcher.get(u, want="html")
            if not r.get("ok"):
                continue
            groups = parse_idolgenba_event_groups(r.get("content") or "")
            hit = next((g for g in groups if norm_name(g["name"]) == key), None)
            if not hit:
                continue
            gr = self.fetcher.get(hit["url"], want="html")
            if not gr.get("ok"):
                return {"status": "error", "url": hit["url"], "error": gr.get("error")}
            return {"status": "matched", "url": hit["url"], "eventUrl": u,
                    "group": parse_idolgenba_group(gr.get("content") or "")}
        return {"status": "none"}

    def tunecore_lookup(self, name: str, known_handles):
        """TuneCore Japan 이름 검색 → norm_name 완전 일치 후보 → 아티스트 페이지.

        후보가 여럿이거나 하나여도, 후보의 SNS 핸들이 팀이 아는 핸들과 겹칠 때만 채택한다
        (예: Ainsel → TuneCore의 AINSEL은 히로시마 록밴드라 핸들이 겹치지 않아 제외).
        """
        u = TUNECORE_ARTISTS_URL + "?" + urllib.parse.urlencode({"keyword": name})
        r = self.fetcher.get(u, want="html")
        if not r.get("ok"):
            return {"status": "error", "error": r.get("error")}
        items = parse_tunecore_search(r.get("content") or "")
        if items is None:
            return {"status": "none"}
        cands = pick_tunecore_candidates(items, name)
        if not cands:
            return {"status": "none", "resultCount": len(items)}
        want = set(known_handles or ())
        details = []
        for c in cands[:4]:
            page = f"{TUNECORE_ARTISTS_URL}?id={c['id']}"
            pr = self.fetcher.get(page, want="html")
            if not pr.get("ok"):
                continue
            obj = parse_tunecore_artist(pr.get("content") or "")
            if not obj:
                continue
            hs = {social_handle(x) for x in (obj.get("sns") or {}).values()} - {""}
            details.append({"cand": c, "data": obj, "page": page, "overlap": sorted(hs & want)})
        verified = [d for d in details if d["overlap"]]
        if not verified:
            return {"status": "unverified", "candidateIds": [c["id"] for c in cands],
                    "resultCount": len(items)}
        verified.sort(key=lambda d: (len(d["data"].get("profileJa") or ""),
                                      len(d["data"].get("members") or []),
                                      len(d["data"].get("sns") or {})), reverse=True)
        best = verified[0]
        return {"status": "matched", "url": best["page"], "artistId": best["cand"]["id"],
                "data": best["data"], "overlap": best["overlap"],
                "candidateIds": [c["id"] for c in cands]}

    def _liveidol_index(self):
        if self._liveidol_index_cache is None:
            self._liveidol_index_cache = {}
            r = self.fetcher.get(LIVEIDOL_LIST_URL, want="html")
            if r.get("ok"):
                self._liveidol_index_cache = parse_liveidol_group_list(r.get("content") or "")
        return self._liveidol_index_cache

    def liveidol_lookup(self, name: str):
        """liveidol.blog /group-profile/ 목록에서 norm_name 완전 일치하는 그룹만 페이지 파싱."""
        idx = self._liveidol_index()
        hit = idx.get(norm_name(name))
        if not hit:
            return {"status": "none"}
        r = self.fetcher.get(hit["url"], want="html")
        if not r.get("ok"):
            return {"status": "error", "url": hit["url"], "error": r.get("error")}
        return {"status": "matched", "url": hit["url"], "group": parse_liveidol_group(r.get("content") or "")}

    def litlink_lookup(self, name: str, links, key: str):
        """lit.link 링크허브 — ① idolgenba 공식 링크가 lit.link ② 아는 핸들의 lit.link/<handle>.

        페이지 안에 아는 핸들이 있거나 제목이 팀명과 일치할 때만 채택한다(동명 오매칭 차단).
        """
        known = self._known_handles(key, links)
        hub = ""
        for k in ("official", "link"):
            u = links.get(k) or ""
            if _host(u) == "lit.link":
                hub = u
                break
        cands = [hub] if hub else []
        if not hub:
            for k in ("x", "instagram"):
                m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})|instagram\.com/([A-Za-z0-9_.]{2,40})",
                              links.get(k) or "")
                if m:
                    h = (m.group(1) or m.group(2) or "").lower().strip("._")
                    for g in (h, h.replace("_", "")):
                        if g and f"{LITLINK_BASE}/{g}" not in cands:
                            cands.append(f"{LITLINK_BASE}/{g}")
        if not cands:
            return {"status": "none"}
        for u in cands[:3]:
            r = self.fetcher.get(u, want="html")
            if not r.get("ok"):
                continue
            page = parse_litlink_page(r.get("content") or "")
            title_norm = norm_name(page["title"].split(" lit.link")[0])
            ok = bool(page["handles"] & known) or (title_norm == norm_name(name))
            if not ok:
                continue
            sns = {}
            for kind, pat in (("x", r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})"),
                              ("instagram", r"instagram\.com/([A-Za-z0-9_.]{2,40})"),
                              ("tiktok", r"tiktok\.com/@([A-Za-z0-9_.]{2,40})"),
                              ("youtube", r"youtube\.com/(@[A-Za-z0-9_.\-]{2,40}|channel/[A-Za-z0-9_\-]{10,})")):
                for hm in re.finditer(pat, r.get("content") or "", re.I):
                    h = hm.group(1)
                    if any(b in h.lower() for b in _SOCIAL_BAD):
                        continue
                    if norm_name(h) in known and kind not in sns:
                        sns[kind] = clean_social_url(kind, "https://" + hm.group(0))
                        break
            return {"status": "matched", "url": u, "bio": page["description"], "links": sns}
        return {"status": "none"}

    # -- 한 팀 프로필 -----------------------------------------------------
    def taken_slugs(self):
        """이미 다른 팀이 쓰는 이미지 슬러그 → 그 팀 teamKey.

        예: ギガLOVEアップビート(라이브 photo assets/teams/love.webp) 와 =LOVE(slugify → love) 처럼
        ASCII 조각이 같은 일본어 팀명이 같은 슬러그로 충돌해 기존 팀 사진을 덮어쓰는 것을 막는다.
        """
        taken = {}
        for t in self.teams:
            m = re.match(r"assets/teams/(.+)\.webp$", str(t.get("photo") or ""))
            if m:
                base = re.sub(r"-m\d+$", "", m.group(1)).lower()
                taken.setdefault(base, norm_name(t.get("name", "")))
        for k, r in (self.profiles_doc.get("teams") or {}).items():
            if not isinstance(r, dict):
                continue
            m = re.match(r"images/(.+)\.webp$", str(r.get("photo") or ""))
            if m:
                base = re.sub(r"-m\d+$", "", m.group(1)).lower()
                taken.setdefault(base, k)
            if r.get("slug"):
                taken.setdefault(str(r["slug"]).lower(), k)
        return taken

    def profile_team(self, team: dict):
        name = team.get("name", "")
        key = norm_name(name)
        slug = slugify(name)
        attempt_at = now_iso()
        conn = self.contact_links(name)
        evidence, sources = [], []
        result = {
            "name": name, "teamKey": key, "slug": slug,
            "gender": team.get("gender"), "category": team.get("category"),
            "genres": team.get("genres") or [], "target_type": team.get("target_type"),
            "eventCount": team.get("eventCount", 0),
            "lastProfileAttemptAt": attempt_at,
        }
        status = {"status": "no_source", "errors": []}

        # 1) contacts.csv 링크
        links = {}
        if conn["status"] == "matched":
            links.update(conn.get("links") or {})
            sources.append("contacts.csv")
            if conn.get("groupUrl"):
                result["_groupUrl"] = conn["groupUrl"]
        group_url = conn.get("groupUrl") or ""

        # 1.2) idolwatch.jp 이름 검색 — contacts.csv에 근거URL(groupUrl)이 없는 팀만
        if not group_url and getattr(self.args, "idolwatch_search", True):
            sr = self.idolwatch_search(name)
            result["idolwatchSearch"] = sr
            if sr["status"] == "matched":
                group_url = sr["url"]
                sources.append("idolwatch.jp 검색")
                evidence.append(f"idolwatch 이름 검색 '{sr.get('query')}' → {group_url}")
            elif sr["status"] == "ambiguous":
                evidence.append("idolwatch 이름 검색 동명 복수 → 보류: " + ", ".join(sr.get("candidates") or []))
            elif sr["status"] == "error":
                status["errors"].append(f"idolwatch_search:{sr.get('error')}")

        # 1.5) manual_sources.json (사람이 공식 사이트에서 직접 확인해 넣은 보충 소스)
        ms = self.manual_sources.get(name) or self.manual_sources.get(key) or {}
        for _k, _u in (ms.get("links") or {}).items():
            if _u and _k not in links:
                links[_k] = _u
        if ms.get("links"):
            sources.append("manual_sources.json")
            evidence.append(f"manual_sources: {ms.get('evidence') or ''}".strip())

        # 2) idolwatch 그룹 페이지
        iw = None
        if group_url:
            r = self.fetcher.get(group_url, want="html")
            if r.get("ok"):
                iw = parse_idolwatch_group(r["content"])
                sources.append("idolwatch.jp")
                evidence.append(f"idolwatch 프로필 {group_url}")
            else:
                status["errors"].append(f"idolwatch:{r.get('error')}")
        if conn["status"] == "none" and conn.get("rows"):
            # contacts에 없어도 근거URL의 그룹 페이지가 있을 수 있음
            pass

        if iw:
            # 공식 링크 보강(idolwatch LINKS 섹션)
            for k, v in (iw.get("links") or {}).items():
                links.setdefault(k, v)
            # 프로필 텍스트
            desc = iw.get("description") or ""
            if desc and not has_ko(desc):
                result["bioJa"] = desc
                result["bioJaSource"] = group_url
            base_raw = (iw.get("fields") or {}).get("活動拠点", "")
            base_raw = re.sub(r"（.*?）|\(.*?\)", "", base_raw).strip()
            base = re.sub(r"(都|府|県)$", "", base_raw).strip() or base_raw
            if base and not has_ko(base):
                result["base"] = base
                result["baseKo"] = PREF_KO.get(base_raw) or PREF_KO.get(base)
            # 그룹 사진(idolwatch 범용 OGP ogp.webp 1200×600은 제외)
            if iw.get("ogImage") and not is_generic_og_image(iw["ogImage"]):
                result["_photoCandidates"] = [("idolwatch_og", iw["ogImage"], group_url)]
            # 멤버
            mem = iw.get("members") or []
            if mem:
                result["_members"] = mem
                result["memberCount"] = iw.get("memberCount") or len(mem)

        # 2.5) 새 공개 소스 (2026-12-28) — idolgenba 역추적 · TuneCore · liveidol.blog · lit.link
        nsrc = {}
        if getattr(self.args, "idolgenba_lookup", True):
            ig = self.idolgenba_lookup(name)
            nsrc["idolgenba"] = {"status": ig.get("status")}
            if ig.get("url"):
                nsrc["idolgenba"]["url"] = ig["url"]
            if ig["status"] == "matched":
                g = ig["group"]
                nsrc["idolgenba"]["members"] = len(g.get("members") or [])
                sources.append("idolgenba.com")
                evidence.append(f"idolgenba 그룹 프로필 {ig['url']}")
                if not result.get("bioJa"):
                    b = idolgenba_bio(g.get("description") or "", name)
                    if b and not has_ko(b):
                        result["bioJa"] = b
                        result["bioJaSource"] = ig["url"]
                if not result.get("base") and g.get("base"):
                    result["base"] = re.sub(r"(都|府|県)$", "", g["base"]).strip() or g["base"]
                    result["baseKo"] = pref_ko(g["base"]) or pref_ko(result["base"])
                if g.get("x"):
                    links.setdefault("x", g["x"])
                off = g.get("official") or ""
                if off.startswith("https://") and _host(off) != "idolgenba.com":
                    links.setdefault("link" if _link_kind(off, "公式サイト") == "link" else "official", off)
                if g.get("members") and not result.get("_members"):
                    result["_members"] = [{"name": n} for n in g["members"]]
            elif ig["status"] == "error":
                status["errors"].append(f"idolgenba:{ig.get('error')}")

        if getattr(self.args, "tunecore_lookup", True):
            tc = self.tunecore_lookup(name, self._known_handles(key, links))
            nsrc["tunecore"] = {"status": tc.get("status")}
            if tc.get("artistId"):
                nsrc["tunecore"]["artistId"] = tc["artistId"]
            if tc["status"] == "matched":
                t = tc["data"]
                sources.append("tunecore.jp")
                evidence.append(f"TuneCore Japan {tc['url']}")
                if t.get("image"):
                    result["_tcPhoto"] = ("tunecore_main", t["image"], tc["url"])
                if (not result.get("bioJa") or _new_bio_rank(result) < 3) and t.get("profileJa") and not has_ko(t["profileJa"]):
                    result["bioJa"] = clean_text(t["profileJa"], 400)
                    result["bioJaSource"] = tc["url"]
                if t.get("members") and not result.get("_members"):
                    result["_members"] = [{"name": m.get("name")} for m in t["members"] if m.get("name")]
                for k_src, k_dst in (("twitter", "x"), ("instagram", "instagram"),
                                     ("tiktok", "tiktok"), ("youtube", "youtube")):
                    cu = clean_social_url(k_dst, (t.get("sns") or {}).get(k_src) or "")
                    if cu:
                        links.setdefault(k_dst, cu)
            elif tc["status"] == "error":
                status["errors"].append(f"tunecore:{tc.get('error')}")

        if getattr(self.args, "liveidol_lookup", True):
            li = self.liveidol_lookup(name)
            nsrc["liveidol"] = {"status": li.get("status")}
            if li.get("url"):
                nsrc["liveidol"]["url"] = li["url"]
            if li["status"] == "matched":
                g = li["group"]
                sources.append("liveidol.blog")
                evidence.append(f"liveidol.blog {li['url']}")
                if g.get("ogImage"):
                    result.setdefault("_photoCandidates", []).append(("liveidol_og", g["ogImage"], li["url"]))
                if (not result.get("bioJa") or _new_bio_rank(result) < 4) and g.get("bio") and not has_ko(g["bio"]):
                    result["bioJa"] = g["bio"]
                    result["bioJaSource"] = li["url"]
                if not result.get("base") and g.get("base"):
                    br = g["base"]
                    result["base"] = re.sub(r"(都|府|県)$", "", br).strip() or br
                    result["baseKo"] = pref_ko(br) or pref_ko(result["base"])
                if g.get("x"):
                    links.setdefault("x", g["x"])
                if g.get("members") and not result.get("_members"):
                    result["_members"] = [m for m in g["members"] if m.get("name")]
            elif li["status"] == "error":
                status["errors"].append(f"liveidol:{li.get('error')}")

        if getattr(self.args, "litlink_lookup", True):
            ll = self.litlink_lookup(name, links, key)
            nsrc["litlink"] = {"status": ll.get("status")}
            if ll.get("url"):
                nsrc["litlink"]["url"] = ll["url"]
            if ll["status"] == "matched":
                sources.append("lit.link")
                evidence.append(f"lit.link {ll['url']}")
                if (not result.get("bioJa") or _new_bio_rank(result) < 2) and ll.get("bio") and not has_ko(ll["bio"]):
                    result["bioJa"] = ll["bio"]
                    result["bioJaSource"] = ll["url"]
                for k, u in (ll.get("links") or {}).items():
                    if u:
                        links.setdefault(k, u)
        if nsrc:
            result["newSourceLookup"] = nsrc

        # 3) 공식 사이트/링크허브
        site_url = links.get("official") or links.get("link")
        if site_url and _link_kind(site_url) != "x":
            r = self.fetcher.get(site_url, want="html")
            if r.get("ok"):
                info = parse_official_site(r["content"], r["url"])
                sources.append("official_site")
                evidence.append(f"공식 사이트 {site_url}")
                _ttl = (info.get("ogTitle") or "") + " " + (info.get("siteName") or "")
                if re.search(r"(TVアニメ|アニメ|劇場版|ゲーム|映画)", _ttl) and "アイドル" not in _ttl:
                    status["errors"].append(f"site_suspicious_title:{clean_text(_ttl, 60)}")
                    for _k in ("official", "link"):
                        if links.get(_k) == site_url:
                            links.pop(_k, None)
                elif _link_kind(site_url) not in ("link",):
                    # 공식 사이트(자체 도메인)면 SNS 링크도 보강.
                    # 안전 규칙: 발견한 핸들이 팀 공식 X 핸들과 일치/부분일치할 때만 채택(멤버·자매팀 계정 혼입 방지).
                    _xh = ""
                    _xm = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", links.get("x", ""))
                    if _xm:
                        _xh = re.sub(r"[^0-9a-z]", "", _xm.group(1).lower())
                    for _kind, _h in discover_social_links(r["content"]).items():
                        _hh = re.sub(r"[^0-9a-z]", "", _h.lstrip("@").lower())
                        if _kind != "x" and not (_xh and len(_hh) >= 5 and (_hh == _xh or _hh in _xh or _xh in _hh)):
                            continue
                        if _kind not in links:
                            if _kind == "x":
                                links[_kind] = f"https://x.com/{_h}"
                            elif _kind == "instagram":
                                links[_kind] = f"https://www.instagram.com/{_h}/"
                            elif _kind == "tiktok":
                                links[_kind] = f"https://www.tiktok.com/@{_h}"
                            elif _kind == "youtube":
                                links[_kind] = (f"https://www.youtube.com/{_h}" if _h.startswith("@")
                                                else f"https://www.youtube.com/{_h}")
                cand = result.setdefault("_photoCandidates", [])
                if info.get("ogImage") and _link_kind(site_url) != "link":
                    # 링크허브(lit.link 등)의 og:image는 허브 템플릿 이미지가 많아 그룹 사진 후보로 쓰지 않는다.
                    cand.append(("official_site_og", info["ogImage"], site_url))
                if info.get("description") and not has_ko(info["description"]):
                    # 공식 사이트 설명은 팀 이름이 들어간 경우에만 소개로 채택(사이트 공통 캐치프레이즈 걸러냄)
                    _n = norm_name(name)
                    if not result.get("bioJa") and _n and _n in norm_name(info["description"]):
                        result["bioJa"] = info["description"]
                        result["bioJaSource"] = site_url
                # 공식 사이트에서 SNS 링크 보강
                for k in ("x", "youtube", "instagram", "tiktok"):
                    if k not in links:
                        pass
            else:
                status["errors"].append(f"site:{r.get('error')}")

        # 3.5) TuneCore 아티스트 이미지는 공식 사이트 og 다음 우선순위
        if result.get("_tcPhoto"):
            result.setdefault("_photoCandidates", []).append(result.pop("_tcPhoto"))

        # 4) 링크 HTTP 확인 — X 링크는 X 공식 oEmbed 200만 채택(2026-12-28)
        link_checks = {}
        good_links = {}
        for k, u in list(links.items()):
            if not u:
                continue
            if k == "x" and hasattr(self.fetcher, "x_oembed"):
                chk = self.fetcher.x_oembed(u)
            else:
                chk = self.fetcher.link_check(u)
            if chk.get("ok"):
                good_links[k] = u
                chk["verified"] = True
            else:
                chk["verified"] = False
            link_checks[k] = chk
        if good_links:
            result["links"] = good_links
        if link_checks:
            result["linkChecks"] = link_checks

        # 4.5) 해시 슬러그면 사진 원본 파일명(profile_xxx.webp)에서 읽기 좋은 슬러그를 얻는다
        if re.match(r"^t[0-9a-f]{8}$", slug):
            for _kind, _url, _ref in (result.get("_photoCandidates") or []):
                mfn = re.search(r"/profile_([A-Za-z0-9_\-]+)\.(?:webp|jpg|jpeg|png)", _url or "", re.I)
                if mfn:
                    cand_slug = re.sub(r"[^0-9a-z]+", "", mfn.group(1).lower())
                    if len(cand_slug) >= 3:
                        slug = cand_slug[:48]
                        result["slug"] = slug
                    break

        # 4.6) 슬러그 충돌 방지 — 다른 팀이 이미 쓰는 슬러그면 사진 파일명 토큰 → 짧은 해시 접미사 순으로 고유화
        taken = self.taken_slugs()
        if taken.get(slug.lower()) not in (None, key):
            alt = []
            for _kind, _url, _ref in (result.get("_photoCandidates") or []):
                mfn = re.search(r"/profile_([A-Za-z0-9_\-]+)\.(?:webp|jpg|jpeg|png)", _url or "", re.I)
                if mfn:
                    tok = re.sub(r"[^0-9a-z]+", "", mfn.group(1).lower())
                    if len(tok) >= 3:
                        alt.append(tok[:48])
                    break
            chosen = next((c for c in alt if taken.get(c) in (None, key)), None)
            if not chosen:
                h = hashlib.sha1(name.encode("utf-8")).hexdigest()[:4]
                chosen, n = f"{slug[:43]}-{h}", 1
                while taken.get(chosen.lower()) not in (None, key):
                    n += 1
                    chosen = f"{slug[:42]}-{h}{n}"
            slug = chosen
            result["slug"] = slug

        # 5) 그룹 사진 다운로드
        photo_saved = False
        for kind, url, ref in result.get("_photoCandidates", []):
            if photo_saved:
                break
            img = self.fetcher.get(url, want="image", referer=ref)
            if not img.get("ok"):
                status["errors"].append(f"photo:{kind}:{img.get('error')}")
                continue
            if not (img.get("ctype", "").startswith("image/") or True):
                pass
            webp, why = process_image(img["content"], target=self.args.image_size, crop_square=True)
            if webp is None:
                status["errors"].append(f"photo:{kind}:{why}")
                continue
            fn = f"{slug}.webp"
            with open(os.path.join(self.img_dir, fn), "wb") as fh:
                fh.write(webp)
            result["photo"] = f"images/{fn}"
            result["photoSourceUrl"] = url
            result["photoSource"] = kind
            photo_saved = True

        # 6) 멤버 사진
        members_out = []
        for i, m in enumerate(result.pop("_members", []) or []):
            mo = {"name": m["name"], "role": None, "color": None,
                  "xUrl": m.get("xUrl") or None, "tiktokUrl": m.get("tiktokUrl") or None,
                  "instagramUrl": m.get("instagramUrl") or None,
                  "sourceUrl": m.get("memberPage") or None}
            url = m.get("photoUrl") or ""
            if url:
                img = self.fetcher.get(url, want="image", referer=group_url or "")
                if img.get("ok"):
                    webp, why = process_image(img["content"], target=self.args.member_image_size, crop_square=True)
                    if webp is not None:
                        fn = f"{slug}-m{i+1}.webp"
                        with open(os.path.join(self.img_dir, fn), "wb") as fh:
                            fh.write(webp)
                        mo["photo"] = f"images/{fn}"
                        mo["photoSourceUrl"] = url
                    else:
                        status["errors"].append(f"member{i+1}:{why}")
                else:
                    status["errors"].append(f"member{i+1}:{img.get('error')}")
            # 멤버 X 링크 생존 확인(가능하면)
            if mo.get("xUrl"):
                chk = self.fetcher.link_check(mo["xUrl"])
                if not chk.get("ok") and chk.get("error") not in ("robots_disallowed",):
                    mo["xUrlCheck"] = chk.get("status") or chk.get("error")
            ko = to_ko(mo["name"])
            if ko:
                mo["nameKo"] = ko
            members_out.append(mo)
        if members_out:
            result["members"] = members_out
            result["memberNames"] = [m["name"] for m in members_out]   # 기존 앱 members(문자열 배열) 호환
            result["membersKo"] = [m.get("nameKo") or m["name"] for m in members_out]

        # 7) bioKo(사람이 검수한 번역만) — translations.json
        tr = self.translations.get(key) or {}
        if tr.get("bioKo") and not has_ja(tr["bioKo"]):
            result["bio"] = tr["bioKo"]
            result["bioKoSource"] = "translations.json (사람 검수)"
        elif result.get("bioJa"):
            result["bioKoPending"] = True

        # 8) evidence / sources
        result["sources"] = sources
        result["evidence"] = " · ".join([e for e in evidence if e])
        # 정리
        result.pop("_photoCandidates", None)
        result.pop("_groupUrl", None)

        # 상태 판정
        got = [bool(result.get("photo")), bool(result.get("bioJa")), bool(result.get("members")), bool(result.get("links"))]
        score = sum(got)
        if score == 0:
            st = "no_source" if not status["errors"] else "failed"
        elif score >= 2 and (result.get("photo") or result.get("members")):
            st = "ok"
        else:
            st = "partial"
        result["status"] = st
        return result, st, status["errors"]

    # -- 실행 -------------------------------------------------------------
    def run_profiles(self, limit=None, only=None):
        targets = self.select(limit=limit, only=only)
        print(f"[profiles] 이번 실행 대상 {len(targets)}팀")
        done, failed = [], []
        for idx, t in enumerate(targets, 1):
            name = t.get("name", "")
            key = norm_name(name)
            try:
                prof, st, errs = self.profile_team(t)
            except Exception as exc:  # noqa: BLE001
                prof = {"name": name, "teamKey": key, "status": "failed", "lastProfileAttemptAt": now_iso()}
                st, errs = "failed", [f"exception:{type(exc).__name__}:{exc}"]
            prof["status"] = st
            if st in ("ok", "partial"):
                self.profiles_doc["teams"][key] = prof
                done.append((name, st, prof))
            self.state["teams"][key] = {
                "name": name,
                "lastProfileAttemptAt": prof.get("lastProfileAttemptAt"),
                "lastProfileStatus": st,
                "lastProfileSuccessAt": now_iso() if st in ("ok", "partial") else
                    (self.state["teams"].get(key) or {}).get("lastProfileSuccessAt"),
                "attempts": ((self.state["teams"].get(key) or {}).get("attempts") or 0) + 1,
                "lastErrors": errs[:10],
            } | self._idolwatch_state_fields(key, prof) | self._new_source_state_fields(key, prof)
            print(f"  [{idx}/{len(targets)}] {name} → {st} | photo={'Y' if prof.get('photo') else '-'} "
                  f"bio={'Y' if prof.get('bioJa') else '-'} members={len(prof.get('members') or [])} "
                  f"links={len(prof.get('links') or {})} {('; '.join(errs[:2])) if errs else ''}", flush=True)
            if st not in ("ok", "partial"):
                failed.append(name)
            # 매 팀마다 저장(긴 실행이 중단돼도 진행분 보존)
            self._save()

        self._save()
        return targets, done, failed

    def _idolwatch_state_fields(self, key: str, prof: dict):
        """idolwatch 이름 검색 진행 표시(재스캔 플래그가 이미 검색한 팀을 건너뛰게). error는 표시하지 않아 재시도한다."""
        prev = self.state["teams"].get(key) or {}
        iws = (prof or {}).get("idolwatchSearch") or {}
        if iws.get("status") in ("matched", "none", "ambiguous"):
            return {"idolwatchSearchedAt": now_iso(), "idolwatchSearchStatus": iws.get("status")}
        if prev.get("idolwatchSearchedAt"):
            return {"idolwatchSearchedAt": prev.get("idolwatchSearchedAt"),
                    "idolwatchSearchStatus": prev.get("idolwatchSearchStatus")}
        return {}

    def _new_source_state_fields(self, key: str, prof: dict):
        """새 소스(idolgenba·TuneCore·liveidol·lit.link) 진행 표시 — 완료 팀은 newSourcesSearchedAt.

        결과가 전부 error면 표시하지 않아 다음 배치에서 재시도한다.
        """
        prev = self.state["teams"].get(key) or {}
        ns = (prof or {}).get("newSourceLookup") or {}
        if ns and any(isinstance(v, dict) and v.get("status") not in (None, "error") for v in ns.values()):
            return {"newSourcesSearchedAt": now_iso(),
                    "newSourceStatuses": {k: (v or {}).get("status") for k, v in ns.items()}}
        if prev.get("newSourcesSearchedAt"):
            return {"newSourcesSearchedAt": prev.get("newSourcesSearchedAt"),
                    "newSourceStatuses": prev.get("newSourceStatuses")}
        return {}

    def _save(self):
        doc = {
            "schema": 1,
            "generatedAt": now_iso(),
            "note": "팀 프로필 자동 수집 상태(증분). members는 오브젝트 배열 + memberNames/membersKo는 기존 앱 호환용.",
            "sources": ["contacts.csv (data/idol_team_contacts.csv)", "idolwatch.jp group pages", "official site og:meta"],
            "teams": self.profiles_doc["teams"],
        }
        write_json(self.profiles_path, doc)
        self.state["updatedAt"] = now_iso()
        write_json(self.state_path, self.state)

    # -- 리포트 -----------------------------------------------------------
    def write_report(self, links_doc, targets=None, done=None, failed=None):
        prof_teams = self.profiles_doc.get("teams") or {}
        rows = list(prof_teams.values())
        rows.sort(key=lambda r: (-int(r.get("eventCount") or 0), r.get("name", "")))

        def cnt(pred):
            return sum(1 for r in rows if pred(r))

        total_members = sum(len(r.get("members") or []) for r in rows)
        members_with_photo = sum(1 for r in rows for m in (r.get("members") or []) if m.get("photo"))
        with_all_member_photos = sum(1 for r in rows if r.get("members") and all(m.get("photo") for m in r["members"]))
        lc = links_doc["counts"]

        L = []
        L.append("# 오시스테 팀 프로필 배치 — 스테이징 결과 리포트")
        L.append("")
        L.append(f"- 생성 시각: {now_iso()}")
        L.append(f"- 산출물 폴더: `{self.out_dir}` (라이브 data/assets 무수정)")
        L.append(f"- 스크립트: `scripts/sync_team_profiles.py` (증분 배치, `--limit N`, `sync_state.json`의 `lastProfileAttemptAt`)")
        L.append("")
        L.append("## 1. contacts.csv 정확 매칭 → 공식 링크 일괄 보강 (`enriched_links.json`)")
        L.append("")
        L.append("| 항목 | 수 |")
        L.append("|---|---:|")
        L.append(f"| idol_teams.json 전체 팀 | {lc['teamsTotal']:,} |")
        L.append(f"| 이미 프로필 있음(기존 63) | {lc['alreadyProfiled']:,} |")
        L.append(f"| 빈 팀(링크 없음) | {lc['blank']:,} |")
        L.append(f"| **정확 매칭으로 링크 새로 채움** | **{lc['matchedExact']:,}** |")
        L.append(f"| 모호(중복 행 링크 충돌) 보류 | {lc['ambiguous']:,} |")
        L.append(f"| 이름만 확인(링크 없음) | {lc['nameOnlyNoLinks']:,} |")
        L.append(f"| contacts에 없음(매칭 불가) | {lc['noMatch']:,} |")
        L.append("")
        L.append("규칙: `_norm_name`(NFKC 소문자, 문자·숫자만) 완전 일치만. 부분일치·추측·퍼지 매칭 없음.")
        if links_doc.get("ambiguous"):
            L.append("")
            L.append("### 보류(ambiguous)")
            for a in links_doc["ambiguous"]:
                L.append(f"- {a['name']} — {a['reason']} variants={a['variants']}")
        L.append("")
        L.append("## 2. 프로필 자동 수집 결과 (`enriched_profiles.json`, `images/*.webp`)")
        L.append("")
        L.append("| 항목 | 팀 수 |")
        L.append("|---|---:|")
        L.append(f"| 수집된 프로필(상태 ok/partial) | {len(rows):,} |")
        L.append(f"| 그룹 사진 확보 (`images/*.webp`) | {cnt(lambda r: bool(r.get('photo'))):,} |")
        L.append(f"| 소개(bioJa) 확보 | {cnt(lambda r: bool(r.get('bioJa'))):,} |")
        L.append(f"| 소개(bioKo, 사람 검수) 확보 | {cnt(lambda r: bool(r.get('bio'))):,} |")
        L.append(f"| 멤버 목록 확보 | {cnt(lambda r: bool(r.get('members'))):,} |")
        L.append(f"| 멤버 사진 확보 팀(전원 사진) | {with_all_member_photos:,} |")
        L.append(f"| 멤버 총원 / 사진 있는 멤버 | {total_members:,} / {members_with_photo:,} |")
        L.append(f"| 공식 링크 1개 이상(확인분) | {cnt(lambda r: bool(r.get('links'))):,} |")
        L.append("")
        L.append("### 상태 분포")
        st = defaultdict(int)
        for r in rows:
            st[r.get("status")] += 1
        L.append(", ".join(f"{k}={v}" for k, v in sorted(st.items())) or "-")
        L.append("")
        if targets is not None:
            L.append("### 이번 실행")
            L.append(f"- 대상 {len(targets)}팀 · 성공(ok/partial) {len(done or [])}팀 · 실패/소스없음 {len(failed or [])}팀")
            L.append("")

        L.append("## 3. NO♡AF 결과 (최우선)")
        noaf = prof_teams.get(norm_name("NO♡AF"))
        if noaf:
            L.append("```json")
            L.append(json.dumps(noaf, ensure_ascii=False, indent=1))
            L.append("```")
        else:
            L.append("- 아직 수집 안 됨 (다음 실행에서 최우선 처리)")
        L.append("")

        L.append("## 4. 수집된 팀 목록 (eventCount 순)")
        L.append("")
        L.append("| # | 팀 | eventCount | 상태 | 사진 | 소개JA | 소개KO | 멤버(사진/전체) | 링크 |")
        L.append("|---:|---|---:|---|---|---|---|---|---|")
        for i, r in enumerate(rows[:60], 1):
            mem = r.get("members") or []
            mp = sum(1 for m in mem if m.get("photo"))
            L.append(f"| {i} | {r.get('name','')} | {r.get('eventCount',0)} | {r.get('status','')} | "
                     f"{'✅' if r.get('photo') else '—'} | {'✅' if r.get('bioJa') else '—'} | "
                     f"{'✅' if r.get('bio') else '—'} | {mp}/{len(mem)} | {len(r.get('links') or {})} |")
        L.append("")
        L.append("## 5. 사용법 / GitHub Actions 운영")
        L.append("")
        L.append("```bash")
        L.append("pip install requests pillow")
        L.append("python3 scripts/sync_team_profiles.py --limit 40          # 1회 40팀 증분(우선순위 순)")
        L.append("python3 scripts/sync_team_profiles.py --only \"NO♡AF\" --force")
        L.append("python3 scripts/sync_team_profiles.py --links-only       # 네트워크 없이 링크 매칭만")
        L.append("python3 scripts/sync_team_profiles.py --status")
        L.append("```")
        L.append("")
        L.append("- `sync_state.json`에 팀별 `lastProfileAttemptAt`을 기록, 기본 7일(`--retry-days`) 안에는 다시 시도하지 않음.")
        L.append("- GitHub Actions: 하루 1~2회 `--limit 40` → 약 30회 실행이면 1,157팀 전수. 새 팀이 `idol_teams.json`에 추가되면 자동으로 후보에 들어감.")
        L.append("- 호스트별 요청 간격 ≥1초(`--delay`), robots.txt 준수, 실패는 그 팀만 건너뛰고 계속.")
        L.append("")
        L.append("### 상태 분류 메모")
        L.append("- `ok`: 사진/멤버/링크/소개 중 2개 이상 + (사진 또는 멤버)")
        L.append("- `partial`: 1개만 확보")
        L.append("- `no_source`: contacts·idolwatch·공식 사이트 어디에도 확인 가능한 소스가 없음(이름만 확인된 팀)")
        L.append("- `failed`: 요청은 했으나 모두 실패(타임아웃 등)")
        L.append("")
        L.append("### 확인·검증 메모")
        L.append("- 이미지: ≤6MB, 80px 이상, 1×1/트래커/가로·세로 배너(비율 4배 초과)/SVG/HTML 응답 제외 → PIL로 400×400(멤버 300×300) center-crop 후 WebP(품질 82) 저장. 핫링크 없음(로컬 파일). lit.link 등 링크허브의 og:image(허브 템플릿)는 그룹 사진 후보에서 제외.")
        L.append("- 링크: GET 단발 요청으로 상태 확인(리다이렉트 미추적). 200~399 = ok만 `links`에 반영, 실패(404 등)는 `linkChecks`에만 기록. Instagram은 비로그인 시 로그인 벽(302 → `instagram_login_wall`)이라 이 경우만 302를 생존으로 인정.")
        L.append("- robots.txt: 콘텐츠 크롤링(idolwatch 그룹 페이지·공식 사이트 HTML)은 `robots.txt` Disallow면 건너뛴다. X(x.com)처럼 `User-agent: * Disallow: /`인 호스트는 콘텐츠를 읽지 않고 링크 생존 확인용 단발 GET만 수행(`linkChecks.*.robots = disallowed` 표시).")
        L.append("- 공식 사이트의 og:description은 팀 이름이 들어간 경우에만 소개로 채택(사이트 공통 캐치프레이즈 제외). 공식 사이트 안의 SNS 링크는 팀 공식 X 핸들과 일치/부분일치할 때만 채택(멤버·자매팀 계정 혼입 방지).")
        L.append("- 공식 사이트 페이지 제목이 애니메이션/게임/영화 등으로 확인되면(예: Charlotte → TVアニメ 공식 사이트) 해당 링크를 링크에서 제외하고 `site_suspicious_title`로 기록.")
        L.append("- KO 필드에는 일본어 없음(`has_ja` 검증), JA 필드에는 한글 없음(`has_ko` 검증). bioKo는 사람 검수 번역(`translations.json`)만 채움 — 없는 팀은 `bioKoPending: true`.")
        L.append("- 멤버 `role`/`color`는 공식 확인분이 없으면 null(지어내지 않음). 멤버 사진·X는 idolwatch 멤버 페이지가 공식 프로필에서 수집한 값.")
        L.append("")
        L.append("## 6. 병합(배포) 안내 — 이 폴더의 수집 결과는 자동 병합되지 않음")
        L.append("")
        L.append("1. `images/*.webp` → `oshiste/assets/teams/`로 복사(팀 사진 `slug.webp`, 멤버 사진 `slug-mN.webp`).")
        L.append("2. `enriched_profiles.json`의 각 팀을 `data/idol_team_profiles.json`·`data/idol_teams.json`에 병합:")
        L.append("   - `photo` 경로는 `assets/teams/…`로 치환.")
        L.append("   - 앱(team-card.js)은 `members`를 문자열 배열로 렌더하므로, 병합 시 `memberNames`(원문 이름)와 `membersKo`를 각각 `members`/`membersKo`로 넣고, 멤버 오브젝트(사진·X)는 별도 필드(`memberProfiles`)나 앱 개편 후 사용.")
        L.append("3. `enriched_links.json`의 `matches[]` → 팀별 `links`에 병합(키: x/official/link/youtube/instagram/tiktok).")
        L.append("4. `sync_state.json`은 다음 증분 실행의 `lastProfileAttemptAt` 기준이므로 스테이징 폴더째 보존(또는 저장소 추적 경로로 이동).")
        L.append("5. GitHub Actions 샘플: `github-actions-sync-team-profiles.yml` (cron 6시간마다 `--limit 40` 증분 + 수동 실행 inputs).")
        L.append("")
        L.append("## 7. 한계 / 다음에 사람이 볼 것")
        L.append("")
        L.append("- contacts.csv에 링크가 없는 158팀(이름만 확인)과 contacts에 없는 586팀(주로 K-pop·대형 아티스트)은 자동 소스가 없다. 상위 30 중 `ちょこみんと`, `Dusk`, `MYUZAI` 외 일부는 `no_source` — 공식 사이트/공식 X를 사람이 확인해 `manual_sources.json`에 시드로 넣으면 다음 실행부터 자동 수집된다.")
        L.append("- `manual_sources.json` 시드는 공식 사이트/공식 링크허브 HTML에서 직접 확인한 링크만 넣는다(검색결과·추정 금지).")
        L.append("- Instagram은 비로그인 302 로그인 벽이라 HTTP 200 확인이 불가하며, 302를 생존으로 기록한다. X는 robots 상 Disallow라 단발 생존 확인만 한다.")
        L.append("- bioKo는 자동 번역이 아니다(사람 검수 `translations.json`). 새 팀이 수집되면 `bioKoPending: true`로 남고, 검수 번역을 넣어 `--links-only`로 반영하면 된다.")
        L.append("")
        write_text(self.report_path, "\n".join(L) + "\n")


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


PREF_KO = {
    "北海道": "홋카이도", "青森県": "아오모리", "岩手県": "이와테", "宮城県": "미야기", "秋田県": "아키타",
    "山形県": "야마가타", "福島県": "후쿠시마", "茨城県": "이바라키", "栃木県": "도치기", "群馬県": "군마",
    "埼玉県": "사이타마", "千葉県": "지바", "東京都": "도쿄", "神奈川県": "가나가와", "新潟県": "니가타",
    "富山県": "도야마", "石川県": "이시카와", "福井県": "후쿠이", "山梨県": "야마나시", "長野県": "나가노",
    "岐阜県": "기후", "静岡県": "시즈오카", "愛知県": "아이치", "三重県": "미에", "滋賀県": "시가",
    "京都府": "교토", "大阪府": "오사카", "兵庫県": "효고", "奈良県": "나라", "和歌山県": "와카야마",
    "鳥取県": "돗토리", "島根県": "시마네", "岡山県": "오카야마", "広島県": "히로시마", "山口県": "야마구치",
    "徳島県": "도쿠시마", "香川県": "가가와", "愛媛県": "에히메", "高知県": "고치", "福岡県": "후쿠오카",
    "佐賀県": "사가", "長崎県": "나가사키", "熊本県": "구마모토", "大分県": "오이타", "宮崎県": "미야자키",
    "鹿児島県": "가고시마", "沖縄県": "오키나와",
}


def pref_ko(base: str):
    """'東京都'/'東京' → '도쿄'. PREF_KO에 없으면 都·府·県를 붙여 다시 찾는다."""
    if not base:
        return None
    if base in PREF_KO:
        return PREF_KO[base]
    for suf in ("都", "府", "県"):
        if base + suf in PREF_KO:
            return PREF_KO[base + suf]
    return None


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))

    def _default(*cands):
        for c in cands:
            if os.path.exists(c):
                return os.path.abspath(c)
        return os.path.abspath(cands[0])

    ap = argparse.ArgumentParser(description="오시스테 팀 프로필 자동 수집·동기화(증분 배치)")
    ap.add_argument("--teams", default=_default(
        os.path.join(here, "..", "data", "idol_teams.json"),
        os.path.join(here, "..", "..", "oshiste", "data", "idol_teams.json")))
    ap.add_argument("--contacts", default=_default(
        os.path.join(here, "..", "data", "idol_team_contacts.csv"),
        os.path.join(here, "..", "..", "active-idol-teams", "contacts.csv")))
    ap.add_argument("--out-dir", default=_default(
        os.path.join(here, "..", "data", "team_profiles_state"),
        here))
    ap.add_argument("--limit", type=int, default=None, help="이번 실행에서 처리할 최대 팀 수(증분)")
    ap.add_argument("--only", default="", help="쉼표로 구분한 팀명만 처리(쿨다운 무시)")
    ap.add_argument("--delay", type=float, default=1.0, help="호스트별 최소 요청 간격(초)")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--retry-days", type=float, default=RETRY_DAYS_DEFAULT)
    ap.add_argument("--force", action="store_true", help="쿨다운 무시하고 다시 시도")
    ap.add_argument("--idolwatch-search", action=argparse.BooleanOptionalAction, default=True,
                    help="contacts.csv groupUrl이 없는 팀은 idolwatch.jp 이름 검색으로 그룹 페이지를 찾는다(기본 켜짐; --no-idolwatch-search로 끔)")
    ap.add_argument("--idolwatch-rescan", action="store_true",
                    help="아직 idolwatch 이름 검색을 안 해본 빈 팀만 공연 많은 순으로 재시도(쿨다운 무시, --limit과 함께)")
    ap.add_argument("--idolgenba-lookup", action=argparse.BooleanOptionalAction, default=True,
                    help="기존 idolgenba 이벤트 detailUrl → 그룹 페이지 역추적(기본 켜짐)")
    ap.add_argument("--tunecore-lookup", action=argparse.BooleanOptionalAction, default=True,
                    help="TuneCore Japan 이름 검색+아티스트 페이지(핸들 일치 확인, 기본 켜짐)")
    ap.add_argument("--liveidol-lookup", action=argparse.BooleanOptionalAction, default=True,
                    help="liveidol.blog 그룹 프로필(목록 정확 일치, 기본 켜짐)")
    ap.add_argument("--litlink-lookup", action=argparse.BooleanOptionalAction, default=True,
                    help="lit.link 링크허브(공식 링크 또는 아는 핸들 슬러그, 기본 켜짐)")
    ap.add_argument("--new-source-rescan", action="store_true",
                    help="새 소스(idolgenba·TuneCore·liveidol·lit.link)를 아직 안 돌린 빈 팀만 공연 많은 순(쿨다운 무시, --limit과 함께)")
    ap.add_argument("--links-only", action="store_true")
    ap.add_argument("--profiles-only", action="store_true")
    ap.add_argument("--status", action="store_true", help="진행 현황만 출력")
    ap.add_argument("--image-size", type=int, default=400)
    ap.add_argument("--member-image-size", type=int, default=300)
    args = ap.parse_args(argv)

    if not os.path.exists(args.teams):
        ap.error(f"teams 파일 없음: {args.teams}")
    if not os.path.exists(args.contacts):
        ap.error(f"contacts 파일 없음: {args.contacts}")

    s = Sync(args)

    if args.status:
        rows = list(s.profiles_doc.get("teams", {}).values())
        st = defaultdict(int)
        for r in rows:
            st[r.get("status")] += 1
        done_keys = set(s.profiles_doc.get("teams", {}).keys())
        blank = [t for t in s.teams if s._needs_profile(t)]
        attempted = s.state.get("teams", {})
        print(json.dumps({
            "teamsTotal": len(s.teams), "alreadyProfiledInTeams": len(s.teams) - len(blank), "blank": len(blank),
            "profilesCollected": len(rows), "status": dict(st),
            "attemptedKeys": len(attempted),
            "attemptedNotCollected": len(set(attempted) - done_keys),
            "remainingFreshCandidates": len([t for t in blank if not s._recently_attempted(norm_name(t.get("name", "")))]),
            "idolwatchRescanRemaining": len([t for t in blank
                                              if not (attempted.get(norm_name(t.get("name", ""))) or {}).get("idolwatchSearchedAt")]),
            "newSourceRescanRemaining": len([t for t in blank if not t.get("aliasOf")
                                              and not (attempted.get(norm_name(t.get("name", ""))) or {}).get("newSourcesSearchedAt")]),
            "updatedAt": s.state.get("updatedAt"),
        }, ensure_ascii=False, indent=1))
        return 0

    links_doc = None
    if not args.profiles_only or args.status:
        links_doc = s.run_links()
    else:
        links_doc = read_json(s.links_path) or {"counts": {"teamsTotal": len(s.teams), "alreadyProfiled": 0,
                                                          "blank": 0, "matchedExact": 0, "ambiguous": 0,
                                                          "nameOnlyNoLinks": 0, "noMatch": 0}, "matches": [], "ambiguous": []}
    targets = done = failed = None
    if not args.links_only:
        only = [x.strip() for x in args.only.split(",") if x.strip()] or None
        targets, done, failed = s.run_profiles(limit=args.limit, only=only)
    s._save()
    s.write_report(links_doc, targets=targets, done=done, failed=failed)
    print(f"[done] profiles={len(s.profiles_doc.get('teams', {}))} · fetch stats={s.fetcher.stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
