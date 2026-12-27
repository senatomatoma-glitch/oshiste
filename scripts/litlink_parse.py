#!/usr/bin/env python3
"""lit.link 공개 페이지 파서 (Next.js App Router flight payload, 토큰 0·키 불필요).

lit.link 페이지에는 `__NEXT_DATA__` 가 없고, Next.js App Router 의
`self.__next_f.push([1,"..."])` 청크 안에 flight 스트림이 들어 있다.
flight 스트림은 줄(row) 단위이고,
  - `<id>:<json>`           : JSON 문자열/배열/객체 (다음 줄바꿈까지)
  - `<id>:T<hex길이>,<본문>` : UTF-8 바이트 길이가 hex 인 텍스트 청크 (긴 소개글 등)
  - `"$<id>"`               : 다른 row 를 가리키는 참조 (예: `"description":"$40"`)
형식이다. 이 모듈은:
  1. `decode_flight(html)` — push 청크를 이어 붙여 flight 스트림 복원
  2. `parse_rows(flight)` — row id → 값 사전 (T 청크는 텍스트 그대로)
  3. `extract_array(flight, key)` — `snsIconLinks`·`profileLinks` 같은 배열 추출(+`$id` 참조 해소)
  4. `parse_litlink(html)` — 공식 SNS 링크(정규 URL)·링크 카드(제목/본문/URL)·본문 텍스트 목록

공식 사이트·lit.link 의 1차 출처 확인(링크 보강, 체키 가격 대조)에만 쓴다.
추측·생성 없음. 파싱 실패 시 빈 구조를 돌려준다.
"""
from __future__ import annotations

import html as _html
import json
import re
from urllib.parse import unquote

_PUSH_RE = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
_ROW_HEAD_RE = re.compile(r"([0-9a-f]{1,6}):")
_ROW_TEXT_HEAD_RE = re.compile(r"([0-9a-f]{1,6}):T([0-9a-f]{1,6}),")
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+")
_REF_RE = re.compile(r"\$([0-9a-f]{1,6})\b")

SCHEMA_SNS = ("x", "instagram", "youtube", "tiktok")


def nfkc(s: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKC", str(s or ""))


def norm_name(s: str) -> str:
    return _WS_RE.sub("", nfkc(s).lower())


def decode_flight(html: str) -> str:
    """`self.__next_f.push([1,"..."])` 청크를 디코드해 flight 스트림으로 잇는다."""
    chunks = []
    for m in _PUSH_RE.finditer(html or ""):
        try:
            chunks.append(json.loads(m.group(1)))
        except Exception:  # noqa: BLE001 - 깨진 청크는 건너뛴다
            continue
    return "".join(chunks)


def _utf8_prefix_chars(s: str, start: int, byte_len: int) -> int:
    """s[start:] 의 앞부분 중 UTF-8 바이트 길이가 byte_len 인 문자 수."""
    acc = 0
    i = start
    n = len(s)
    while i < n and acc < byte_len:
        acc += len(s[i].encode("utf-8"))
        i += 1
    return i - start


def parse_rows(flight: str) -> dict:
    """flight 스트림 → {row id: 값}. T 청크는 텍스트, 나머지는 원문 문자열."""
    rows: dict[str, str] = {}
    i = 0
    n = len(flight or "")
    while i < n:
        if flight[i] == "\n":
            i += 1
            continue
        m = _ROW_TEXT_HEAD_RE.match(flight, i)
        if m:
            rid = m.group(1)
            blen = int(m.group(2), 16)
            start = m.end()
            cnt = _utf8_prefix_chars(flight, start, blen)
            rows[rid] = flight[start:start + cnt]
            i = start + cnt
            continue
        m = _ROW_HEAD_RE.match(flight, i)
        if not m:
            # 알 수 없는 조각 — 다음 줄로
            j = flight.find("\n", i)
            if j < 0:
                break
            i = j + 1
            continue
        rid = m.group(1)
        start = m.end()
        j = flight.find("\n", start)
        if j < 0:
            j = n
        rows[rid] = flight[start:j]
        i = j + 1
    return rows


def _resolve_value(v, rows: dict):
    """`$id` 참조를 row 값으로 해소(json.loads 한 구조 안에서)."""
    if isinstance(v, str):
        m = _REF_RE.fullmatch(v.strip())
        if m and m.group(1) in rows:
            return rows[m.group(1)]
        if "$" in v:
            def _sub(mm):
                rid = mm.group(1)
                return rows.get(rid, mm.group(0)) if mm.group(0).startswith("$") else mm.group(0)
            return _REF_RE.sub(_sub, v)
        return v
    if isinstance(v, list):
        return [_resolve_value(x, rows) for x in v]
    if isinstance(v, dict):
        return {k: _resolve_value(x, rows) for k, x in v.items()}
    return v


def extract_array(flight: str, key: str, rows: dict | None = None):
    """flight 안의 `"key":[...]` 배열을 꺼내 json.loads 후 `$id` 참조를 해소한다."""
    if rows is None:
        rows = parse_rows(flight)
    m = re.search(r'"' + re.escape(key) + r'"\s*:\s*\[', flight or "")
    if not m:
        return None
    start = m.end() - 1
    depth = 0
    instr = False
    esc = False
    end = None
    for j in range(start, len(flight)):
        c = flight[j]
        if instr:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                instr = False
            continue
        if c == '"':
            instr = True
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                end = j + 1
                break
    if end is None:
        return None
    try:
        data = json.loads(flight[start:end])
    except Exception:  # noqa: BLE001
        return None
    return _resolve_value(data, rows)


def clean_text(s) -> str:
    """HTML 태그 제거·공백 정리·엔티티 해제."""
    t = _TAG_RE.sub(" ", str(s or ""))
    t = _html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def _strip_query(url: str) -> str:
    return re.sub(r"[?&](?:si|feature|pp|utm_[a-z]+)=[^&#]*", "", str(url or "")).strip().rstrip("?")


def clean_sns_url(kind: str, url: str) -> str:
    """SNS URL → 프로필 links 에 넣는 정규 URL. 모르는 형식이면 ''."""
    u = _html.unescape(str(url or "")).strip()
    if not u:
        return ""
    if kind == "x":
        m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})", u)
        return f"https://x.com/{m.group(1)}" if m else ""
    if kind == "instagram":
        m = re.search(r"instagram\.com/([A-Za-z0-9_.]{2,40})", u)
        return f"https://www.instagram.com/{m.group(1)}/" if m else ""
    if kind == "tiktok":
        m = re.search(r"tiktok\.com/@([A-Za-z0-9_.]{2,40})", u)
        return f"https://www.tiktok.com/@{m.group(1)}" if m else ""
    if kind == "youtube":
        m = re.search(r"youtube\.com/(@[A-Za-z0-9_.\-]{2,60}|channel/[A-Za-z0-9_\-]{10,})", u)
        return f"https://www.youtube.com/{m.group(1)}" if m else ""
    return ""


def _sns_kind(type_value: str) -> str:
    t = str(type_value or "").strip().lower()
    if t in ("x", "twitter"):
        return "x"
    if t in SCHEMA_SNS:
        return t
    return ""


def sns_links(parsed: dict) -> dict:
    """snsIconLinks → {x|instagram|youtube|tiktok: 정규 URL}. 첫 값 우선."""
    out: dict[str, str] = {}
    for it in (parsed or []):
        if not isinstance(it, dict):
            continue
        kind = _sns_kind(it.get("type"))
        if not kind or kind in out:
            continue
        url = clean_sns_url(kind, it.get("url") or "")
        if url:
            out[kind] = url
    return out


def flatten_profile_links(parsed) -> list[dict]:
    """profileLinks 배열 → [{kind, title, description, url, urlType}] 평탄화."""
    out: list[dict] = []
    for p in (parsed or []):
        if not isinstance(p, dict):
            continue
        lt = str(p.get("linkType") or "")
        if lt == "button" and isinstance(p.get("buttonLink"), dict):
            b = p["buttonLink"]
            out.append({"kind": "button", "title": clean_text(b.get("title")),
                        "description": clean_text(b.get("description")),
                        "url": str(b.get("url") or "").strip(), "urlType": str(b.get("urlType") or "")})
        elif lt == "text" and isinstance(p.get("textLink"), dict):
            t = p["textLink"]
            out.append({"kind": "text", "title": clean_text(t.get("title")),
                        "description": clean_text(t.get("description")),
                        "url": "", "urlType": ""})
        elif lt == "image" and isinstance(p.get("imageLink"), dict):
            for im in (p["imageLink"].get("profileImages") or []):
                if not isinstance(im, dict):
                    continue
                out.append({"kind": "image", "title": clean_text(im.get("title")),
                            "description": clean_text(im.get("description")),
                            "url": str(im.get("url") or "").strip(),
                            "urlType": str(im.get("urlType") or "")})
        elif lt == "movie" and isinstance(p.get("movieLink"), dict):
            mv = p["movieLink"]
            out.append({"kind": "movie", "title": clean_text(mv.get("title")),
                        "description": clean_text(mv.get("description")),
                        "url": str(mv.get("url") or "").strip(),
                        "urlType": str(mv.get("movieType") or "")})
        elif lt == "music" and isinstance(p.get("musicLink"), dict):
            mu = p["musicLink"]
            out.append({"kind": "music", "title": clean_text(mu.get("title")),
                        "description": "", "url": str(mu.get("url") or "").strip(),
                        "urlType": str(mu.get("musicType") or "")})
        elif lt == "shop" and isinstance(p.get("shopLink"), dict):
            sh = p["shopLink"]
            out.append({"kind": "shop", "title": clean_text(sh.get("title")),
                        "description": "", "url": str(sh.get("url") or "").strip(),
                        "urlType": str(sh.get("shopType") or "")})
        elif lt == "calendar" and isinstance(p.get("calendarLink"), dict):
            ca = p["calendarLink"]
            out.append({"kind": "calendar", "title": clean_text(ca.get("title")),
                        "description": "", "url": str(ca.get("url") or "").strip(),
                        "urlType": str(ca.get("type") or "")})
    return out


def page_title(html: str) -> str:
    """og:title(없으면 <title>)에서 ' lit.link' 꼬리를 뗀 표시 이름."""
    m = re.search(r'<meta\s+property="og:title"\s+content="([^"]*)"', html or "")
    if not m:
        m = re.search(r'<meta\s+content="([^"]*)"\s+property="og:title"', html or "")
    if not m:
        m = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.S)
    if not m:
        return ""
    t = _html.unescape(m.group(1)).strip()
    t = re.sub(r"\s*lit\.link(?:\(リットリンク\))?\s*$", "", t).strip()
    return t


def parse_litlink(html: str) -> dict:
    """lit.link 페이지 HTML → {title, sns, links, texts, errors}."""
    flight = decode_flight(html or "")
    rows = parse_rows(flight) if flight else {}
    sns_arr = extract_array(flight, "snsIconLinks", rows) or []
    pl_arr = extract_array(flight, "profileLinks", rows) or []
    sns = sns_links(sns_arr)
    links = flatten_profile_links(pl_arr)
    texts: list[str] = []
    for it in links:
        for k in ("title", "description"):
            v = it.get(k) or ""
            if v and v not in texts:
                texts.append(v)
    # snsIconLinks 에 없는 공식 SNS 가 버튼/이미지 카드에 있는 경우도 스키마 키로 보강
    for it in links:
        u = it.get("url") or ""
        if not u.startswith("http"):
            continue
        for kind in SCHEMA_SNS:
            if kind in sns:
                continue
            cu = clean_sns_url(kind, u)
            if cu and _looks_like_official_sns_card(it, kind):
                sns[kind] = cu
    return {"title": page_title(html or ""), "sns": sns, "links": links, "texts": texts}


def _looks_like_official_sns_card(it: dict, kind: str) -> bool:
    """버튼/이미지 카드의 URL 이 그 SNS 공식 계정임을 제목·urlType 으로 확인."""
    ut = str(it.get("urlType") or "").lower()
    if ut in ("x", "twitter", "instagram", "youtube", "tiktok"):
        return _sns_kind(ut) == kind
    title = nfkc(it.get("title") or "").lower()
    if kind == "x":
        return bool(re.search(r"(?:^|[^a-z])x(?:[^a-z]|$)|twitter", title))
    if kind == "instagram":
        return "instagram" in title or "インスタ" in title
    if kind == "youtube":
        return "youtube" in title or "ユーチューブ" in title
    if kind == "tiktok":
        return "tiktok" in title or "ティックトック" in title
    return False


def identity_matches(team_name: str, known_links: dict | None, parsed: dict) -> bool:
    """페이지가 그 팀의 공식 lit.link 인지 확인.

    - 표시 이름(og:title)에 팀 이름이 들어가거나,
    - 페이지의 공식 SNS 링크 핸들/채널이 프로필에 이미 아는 공식 링크와 겹치면 통과.
    """
    nn = norm_name(team_name)
    title_n = norm_name((parsed or {}).get("title") or "")
    if nn and title_n and (nn in title_n or title_n in nn):
        return True
    known = known_links or {}
    for kind in SCHEMA_SNS:
        a = clean_sns_url(kind, known.get(kind) or "")
        b = ((parsed or {}).get("sns") or {}).get(kind) or ""
        if a and b and norm_name(a) == norm_name(b):
            return True
    return False
