#!/usr/bin/env python3
"""도쿄 거점 팀 체키 요금 '후보' 매칭 (T-385 1단계) — 토큰 0.

特典会レギュDB(`https://regdb.cheki.workers.dev/api/list`, 공개 JSON 493그룹)은 누구나 편집하는
2차 자료다. 그래서 이 스크립트는:
  1. regdb 전체 페이지를 내려받아
  2. `data/idol_team_profiles.json` 의 도쿄 거점 팀(base 에 東京)과 이름(정규화) 일치·별칭·X 핸들
     일치로 매칭하고
  3. 매칭된 팀의 1차 공식 출처(공식 lit.link → 그 안의 외부 규정 링크 / 공식 사이트 → 규정·물판 링크)의
     텍스트에서 'チェキ·特典券·撮影券·写メ' 문맥 옆 금액을 찾아 regdb 가격과 대조한다.
  4. 결과를 `tokyo_cheki_candidates.json`(팀명 | regdb 가격 | 1차 공식 출처 URL | 매칭 근거 | 검증 상태)로
     저장한다. **2차 자료 가격을 그대로 요금표에 넣지 않는다** — 공식 페이지에서 금액 텍스트가 확인된
     (confirmed) 팀만 사람이 검수해 `data/team_cheki_prices.json` 에 반영한다.

사용
  python3 scripts/tokyo_cheki_candidates.py --out /workspace/oshiste-t385/tokyo_cheki_candidates.json \
      --summary /workspace/oshiste-t385/tokyo_cheki_candidates_summary.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as _html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import litlink_parse as lp  # noqa: E402

PROFILES = ROOT / "data" / "idol_team_profiles.json"
TEAMS = ROOT / "data" / "idol_teams.json"
REGDB_LIST = "https://regdb.cheki.workers.dev/api/list"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"}

PRICE_RE = re.compile(r"[¥￥]\s*([0-9０-９][0-9,，]*)|([0-9０-９][0-9,，]*)\s*円")
CHEKI_RE = re.compile(r"チェキ|特典券|撮影券|写メ")
LINK_HINT_RE = re.compile(
    r"チェキ|特典|レギュレーション|レギュ|ルール|rule|regulation|goods|物販|メニュー|menu|guide|"
    r"はじめて|about|info|price|料金|システム|system|tokuten|privilege", re.I)
EXCLUDE_CONTEXT_RE = re.compile(r"ポイント|毎に")
SNS_HOSTS = ("x.com", "twitter.com", "instagram.com", "youtube.com", "youtu.be", "tiktok.com",
             "lit.link", "linktr.ee", "timetreeapp", "timetr.ee", "music.apple.com", "open.spotify.com",
             "line.me", "lin.ee", "twitcasting.tv", "ticketdive.com", "tiget.net", "livepocket.jp",
             "eplus.jp", "t-dv.com", "zaiko.io", "ticketvillage.jp", "fantia.jp", "fanpla.jp",
             "bitfan.id", "showroom-live.com", "base.shop", "thebase.in", "base.ec", "stores.jp",
             "suzuri.jp", "tunecore.co.jp", "orcd.co", "linkco.re", "my-th.jp", "pia.jp", "l-tike.com",
             "eventernote.com", "idolgenba.com", "idolwatch.jp", "idol-live.net", "calendly.com",
             "google.com", "amazon.co.jp", "rakuten.co.jp")


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def x_handle(url: str) -> str:
    m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]{2,30})", str(url or ""), re.I)
    return m.group(1).lower() if m else ""


def http_get(url: str, timeout: int = 20, sleep: float = 0.8, cache_dir: str | None = None):
    """(status, text) 반환. cache_dir 가 있으면 파일 캐시. HTML 이 아니면 (status, '')."""
    if cache_dir:
        cp = Path(cache_dir) / (re.sub(r"[^0-9a-zA-Z]+", "", url)[:120] + (".json" if "regdb" in url else ".html"))
        if cp.exists():
            try:
                return 200, cp.read_text(encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ctype = r.headers.get("content-type") or ""
            raw = r.read(1_500_000)
            head = raw.lstrip()[:20].lower()
            if not ("html" in ctype or "json" in ctype or "xml" in ctype
                    or head.startswith((b"<!do", b"<html", b"{", b"["))):
                return r.status, ""
            text = raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""
    if cache_dir:
        try:
            Path(cache_dir).mkdir(parents=True, exist_ok=True)
            cp.write_text(text, encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    if sleep:
        time.sleep(sleep)
    return 200, text


def html_text(html: str) -> str:
    s = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html or "")
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", _html.unescape(s)).strip()


# --------------------------------------------------------------------------- regdb
def fetch_regdb(cache_dir: str | None = None, sleep: float = 0.6) -> list[dict]:
    groups: list[dict] = []
    page, pages = 1, 1
    while page <= pages:
        url = REGDB_LIST + (f"?page={page}" if page > 1 else "")
        st, body = http_get(url, sleep=sleep, cache_dir=cache_dir)
        if st != 200 or not body:
            break
        try:
            doc = json.loads(body)
        except Exception:  # noqa: BLE001
            break
        groups.extend(doc.get("groups") or [])
        pages = int(doc.get("pages") or 1)
        page += 1
    return groups


def regdb_price_numbers(group: dict) -> list[int]:
    out = []
    for t in (group.get("tickets") or []):
        s = unicodedata.normalize("NFKC", str(t.get("p") or ""))
        m = re.search(r"[¥￥]\s*([0-9][0-9,，]*)", s) or re.search(r"([0-9][0-9,，]*)\s*円", s)
        if not m and re.fullmatch(r"[0-9,，]+", s.strip()):
            m = re.match(r"([0-9,，]+)", s.strip())
        if m:
            try:
                out.append(int(m.group(1).replace(",", "").replace("，", "")))
            except ValueError:
                pass
    return out


def match_tokyo_teams(groups: list[dict], profiles: list[dict]) -> list[dict]:
    """도쿄 거점 팀(base 에 東京) ↔ regdb 그룹 매칭. 매칭 근거를 함께 남긴다."""
    tokyo = [p for p in profiles if "東京" in str(p.get("base") or "")]
    by_norm: dict[str, dict] = {}
    by_alias: dict[str, dict] = {}
    by_x: dict[str, dict] = {}
    for p in tokyo:
        by_norm.setdefault(norm_name(p.get("name")), p)
        for a in (p.get("aliases") or []):
            by_alias.setdefault(norm_name(a), p)
        h = x_handle((p.get("links") or {}).get("x"))
        if h:
            by_x.setdefault(h, p)
    matched = []
    seen = set()
    for g in groups:
        basis = []
        p = by_norm.get(norm_name(g.get("name")))
        if p:
            basis.append("name_norm")
        if not p:
            p = by_alias.get(norm_name(g.get("name")))
            if p:
                basis.append("alias_norm")
        if not p:
            for sw in ((g.get("meta") or {}).get("searchWords") or []):
                if norm_name(sw) in by_norm:
                    p = by_norm[norm_name(sw)]
                    basis.append(f"searchWord:{sw}")
                    break
        if not p:
            gx = str((g.get("meta") or {}).get("x") or "").lstrip("@").lower()
            if gx and gx in by_x:
                p = by_x[gx]
                basis.append(f"x_handle:@{gx}")
        if p and p.get("name") not in seen:
            seen.add(p.get("name"))
            matched.append({"profile": p, "group": g, "basis": basis})
    return matched


# --------------------------------------------------------------------------- primary source verify
def is_sns_or_ticket(url: str) -> bool:
    host = urllib.parse.urlsplit(url).netloc.lower()
    return any(h in host for h in SNS_HOSTS)


def cheki_price_hits(text: str) -> list[dict]:
    """텍스트에서 '체키 문맥' 옆 금액을 뽑는다. {amount, snippet}"""
    hits = []
    for m in CHEKI_RE.finditer(text or ""):
        window = text[max(0, m.start() - 160): m.start() + 260]
        seg = re.split(r"(?<=[。！？!?])", window)
        for part in seg:
            if not CHEKI_RE.search(part):
                continue
            for pm in PRICE_RE.finditer(part):
                s = (pm.group(1) or pm.group(2)).replace(",", "").replace("，", "")
                try:
                    amt = int(unicodedata.normalize("NFKC", s))
                except ValueError:
                    continue
                if amt <= 0 or EXCLUDE_CONTEXT_RE.search(part[:pm.start()]):
                    continue
                hits.append({"amount": amt, "snippet": part.strip()[:200]})
    # 중복 제거
    out, seen = [], set()
    for h in hits:
        key = (h["amount"], h["snippet"])
        if key in seen:
            continue
        seen.add(key)
        out.append(h)
    return out


def verify_team(profile: dict, group: dict, cache_dir: str | None, sleep: float = 0.8,
                max_pages: int = 8) -> dict:
    """1차 공식 출처(lit.link/공식 사이트)를 읽어 regdb 가격과 대조."""
    links = profile.get("links") or {}
    ll_url = links.get("link") if "lit.link" in str(links.get("link") or "") else None
    site_url = links.get("official") or links.get("site") or None
    res = {"status": "unconfirmed", "primarySourceUrl": None, "primarySourceLabel": None,
           "matchedPrices": [], "snippets": [], "pagesChecked": [], "note": None}
    prices = regdb_price_numbers(group)
    if not prices:
        res["status"] = "no_price"
        res["note"] = "regdb 에 가격 없음"
        return res
    page_urls: list[tuple[str, str]] = []  # (label, url)
    if ll_url:
        page_urls.append(("公式 lit.link", ll_url))
    if site_url:
        page_urls.append(("公式サイト", site_url))
    if not page_urls:
        res["status"] = "unconfirmed_only_x"
        res["primarySourceUrl"] = (links.get("x") or None)
        res["note"] = "공식 X 뿐 — 이 파이프라인에서는 X 게시물 본문을 읽을 수 없음(후보로만 보관)"
        return res

    fetched: list[tuple[str, str, str]] = []  # (label, url, html)
    lit_ext: list[tuple[str, str]] = []
    for label, url in page_urls:
        st, html = http_get(url, sleep=sleep, cache_dir=cache_dir)
        if st == 200 and html:
            fetched.append((label, url, html))
            # lit.link 안의 외부 규정 링크(체키·특典 등)도 따라간다
            if "lit.link" in url:
                parsed = lp.parse_litlink(html)
                for it in parsed.get("links") or []:
                    u = it.get("url") or ""
                    if not u.startswith("http") or is_sns_or_ticket(u) or u.startswith(url):
                        continue
                    if LINK_HINT_RE.search(u) or LINK_HINT_RE.search(it.get("title") or ""):
                        if not any(x[1] == u for x in lit_ext) and u not in [p[1] for p in page_urls]:
                            lit_ext.append((label + " → 외부 링크", u))
    # 규정·물판 링크 찾기(공식 사이트 본문 링크)
    extra: list[tuple[str, str]] = []
    for label, url, html in fetched:
        host = urllib.parse.urlsplit(url).netloc
        for m in re.finditer(r'<a\b[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
            href = _html.unescape(m.group(1))
            text = re.sub(r"<[^>]+>", " ", m.group(2))
            u = urllib.parse.urljoin(url, href)
            if urllib.parse.urlsplit(u).netloc != host:
                continue
            if u == url:
                continue
            if LINK_HINT_RE.search(u) or LINK_HINT_RE.search(text):
                if not any(x[1] == u for x in extra) and not any(x[1] == u for x in page_urls):
                    extra.append((label, u))
    for label, url in (lit_ext + extra)[:max_pages]:
        st, html = http_get(url, sleep=sleep, cache_dir=cache_dir)
        if st == 200 and html:
            fetched.append((label + " 하위", url, html))

    matched: set[int] = set()
    snippets = []
    for label, url, html in fetched:
        res["pagesChecked"].append(url)
        if not html:
            continue
        if "lit.link" in url:
            parsed = lp.parse_litlink(html)
            text = " ".join(parsed.get("texts") or [])
        else:
            text = html_text(html)
        for h in cheki_price_hits(text):
            if h["amount"] in prices:
                matched.add(h["amount"])
                if len(snippets) < 5:
                    snippets.append({"page": url, "amount": h["amount"], "text": h["snippet"]})
    res["matchedPrices"] = sorted(matched)
    res["snippets"] = snippets
    if matched:
        # 확인된 금액이 나온 페이지를 1차 출처 URL 로
        first = snippets[0]["page"] if snippets else res["pagesChecked"][0]
        res["status"] = "confirmed" if len(matched) == len(set(prices)) else "partial"
        res["primarySourceUrl"] = first
        res["primarySourceLabel"] = ("公式 lit.link" if "lit.link" in first else "公式サイト") + \
                                    ("（特典会レギュレーション）" if "lit.link" not in first else "")
    else:
        res["status"] = "unconfirmed_text_not_found"
        res["primarySourceUrl"] = page_urls[0][1]
        res["primarySourceLabel"] = page_urls[0][0]
    return res


def build_candidates(groups: list[dict], profiles: list[dict], cache_dir: str | None = None,
                     sleep: float = 0.8, skip_verify: bool = False) -> dict:
    matched = match_tokyo_teams(groups, profiles)
    rows = []
    for m in matched:
        p, g = m["profile"], m["group"]
        links = p.get("links") or {}
        row = {
            "team": p.get("name"),
            "teamKey": norm_name(p.get("name")),
            "base": p.get("base"),
            "matchBasis": m["basis"],
            "regdb": {
                "name": g.get("name"), "id": g.get("id"), "slug": g.get("slug"),
                "tickets": [{"k": t.get("k"), "p": t.get("p")} for t in (g.get("tickets") or [])],
                "prices": sorted(set(regdb_price_numbers(g))),
                "x": (g.get("meta") or {}).get("x"),
                "sources": (g.get("meta") or {}).get("sources") or [],
                "updatedAt": dt.datetime.fromtimestamp((g.get("updated") or 0) / 1000).astimezone().isoformat(timespec="seconds") if g.get("updated") else None,
            },
            "official": {
                "litlink": links.get("link") if "lit.link" in str(links.get("link") or "") else None,
                "site": links.get("official") or links.get("site") or None,
                "x": links.get("x") or None,
                "instagram": links.get("instagram") or None,
                "youtube": links.get("youtube") or None,
            },
        }
        if not skip_verify:
            row["verify"] = verify_team(p, g, cache_dir, sleep=sleep)
        rows.append(row)
    from collections import Counter
    status = Counter((r.get("verify") or {}).get("status") for r in rows) if not skip_verify else {}
    return {
        "generatedAt": now_iso(),
        "source": REGDB_LIST + " (공개 JSON — 누구나 편집하는 2차 자료)",
        "regdbGroups": len(groups),
        "tokyoTeams": sum(1 for p in profiles if "東京" in str(p.get("base") or "")),
        "matched": len(rows),
        "withPrice": sum(1 for r in rows if r["regdb"]["prices"]),
        "verificationStatus": dict(status),
        "note": ("2차 자료(regdb)를 도쿄 거점 팀과 매칭한 후보 목록. verify.status=confirmed/partial 은 "
                 "1차 공식 출처(lit.link/공식 사이트) 텍스트에서 금액이 확인된 것 — 사람이 검수해 "
                 "data/team_cheki_prices.json 에 반영한다. 나머지는 후보로만 보관."),
        "teams": rows,
    }


def render_summary(doc: dict) -> str:
    L = []
    L.append("# 도쿄 체키 요금 후보 매칭 요약 (T-385 1단계)")
    L.append("")
    L.append(f"- 생성: {doc['generatedAt']}")
    L.append(f"- 출처: `{doc['source']}` — 그룹 {doc['regdbGroups']}개")
    L.append(f"- 도쿄 거점 팀: {doc['tokyoTeams']} · 매칭: {doc['matched']} · regdb 가격 있는 팀: {doc['withPrice']}")
    L.append(f"- 검증 상태: {doc.get('verificationStatus')}")
    L.append("")
    confirmed = [r for r in doc["teams"] if (r.get("verify") or {}).get("status") in ("confirmed", "partial")]
    L.append(f"## 1차 공식 출처에서 금액 확인된 팀 ({len(confirmed)})")
    L.append("")
    L.append("| 팀명 | regdb 가격 | 확인 금액 | 1차 공식 출처 URL | 매칭 근거 |")
    L.append("| --- | --- | --- | --- | --- |")
    for r in confirmed:
        v = r["verify"]
        L.append("| {} | {} | {} | {} | {} |".format(
            r["team"], ", ".join(str(x) for x in r["regdb"]["prices"]),
            ", ".join(str(x) for x in v["matchedPrices"]), v.get("primarySourceUrl"),
            ", ".join(r["matchBasis"])))
    L.append("")
    L.append("## 후보 전체 (상위 40건 표본)")
    L.append("")
    L.append("| 팀명 | regdb 가격 | 검증 | 1차 공식 출처 URL | 매칭 근거 |")
    L.append("| --- | --- | --- | --- | --- |")
    for r in doc["teams"][:40]:
        v = r.get("verify") or {}
        L.append("| {} | {} | {} | {} | {} |".format(
            r["team"], ", ".join(str(x) for x in r["regdb"]["prices"]), v.get("status"),
            v.get("primarySourceUrl") or "", ", ".join(r["matchBasis"])))
    L.append("")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default=str(PROFILES))
    ap.add_argument("--out", default="/workspace/oshiste-t385/tokyo_cheki_candidates.json")
    ap.add_argument("--summary", default="/workspace/oshiste-t385/tokyo_cheki_candidates_summary.md")
    ap.add_argument("--cache-dir", default="")
    ap.add_argument("--sleep", type=float, default=0.8)
    ap.add_argument("--skip-verify", action="store_true")
    args = ap.parse_args(argv)
    cache = args.cache_dir or None

    groups = fetch_regdb(cache_dir=(str(Path(cache) / "regdb") if cache else None))
    profiles = json.loads(Path(args.profiles).read_text(encoding="utf-8")).get("teams") or []
    doc = build_candidates(groups, profiles, cache_dir=(str(Path(cache) / "pages") if cache else None),
                           sleep=args.sleep, skip_verify=args.skip_verify)
    Path(args.out).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.summary:
        Path(args.summary).write_text(render_summary(doc), encoding="utf-8")
    print(json.dumps({k: doc[k] for k in ("regdbGroups", "tokyoTeams", "matched", "withPrice",
                                           "verificationStatus")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
