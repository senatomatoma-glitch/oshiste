#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테(推しステ) 기존 등록 팀의 SNS '미개설 칸' 월간 1차 공개 HTML 스캔 (크레딧 0 · 표준 라이브러리만).

2027 5원칙 ⑤ `기존 멤버 신규 SNS 개설 감지`(매월 1일 12:00 JST)의 **크레딧 0 1차 스캔** 몫이다.

무엇을 하나
-----------
`data/idol_team_profiles.json` 의 정본 아이돌 팀 중 **X·Instagram·YouTube·TikTok 중 하나라도 비어 있는
(미개설 칸)** 팀만 골라, 이미 알고 있는 **공개 공식 페이지**(1차 소스)만 한 번씩 읽어 새로 생긴 공식 SNS
링크가 있는지 살핀다.

  ① `hub`     — 팀 공식 링크 모음(`lit.link` · `linktr.ee` · `timetr.ee` · `1link.jp` · `profcard` …)
  ② `site`    — 팀 공식 웹사이트(`links.official` · `links.site`)
  ③ `youtube` — 팀 공식 YouTube 채널 페이지(이미 YouTube 링크가 있는 팀만 → 다른 플랫폼 링크 탐색)
  ④ `tiktok`  — 팀 공식 TikTok 프로필 페이지(이미 TikTok 링크가 있는 팀만 → 다른 플랫폼 링크 탐색)

X·Instagram 프로필은 로그인 벽·차단 때문에 이 스캔에서 읽지 않는다(스캔 불가 잔여분은 담당 티켓으로 넘긴다).

결과
----
`data/targets/new_sns_scan.json` 한 파일에 진행 상태·확정 후보·집계를 함께 남긴다(리포트 겸 스테이징).

  · `confirmed` — 미개설 칸에서 **정확히 1개의 서로 다른 공식 링크**만 발견된 경우. `{team, platform, url,
                  sourceType, sourceUrl, foundAt}`. 라이브 프로필에는 **자동 반영하지 않는다**(사람/AI 검수 뒤 반영).
  · `conflicts` — 같은 팀·플랫폼에 후보가 2개 이상(또는 다른 팀이 이미 쓰는 링크) → 확정하지 않고 보류.
  · `counts`    — 스캔 전후 미개설 수 · 플랫폼별 확정 수 · 멤버 개인 미개설 수.

스케줄(크레딧 0)
---------------
GitHub App 에 `workflows` 권한이 없어 `.github/workflows/*.yml` 은 못 고치므로, 5분 주기
`Oshiste Sheet Sync` 워크플로가 부르는 `scripts/sync_idol_stay.py` 의 `main()` 맨 앞에서
`maybe_run()` 을 호출한다(6시간 자동 병합 훅과 같은 방식). 실행 게이트가 있어 아무 때나 돌지 않는다.

  · 사이클 `month` = (지금 + 7일)의 `YYYY-MM` — 즉 매월 25일경부터 그 다음 달 1일 정기 점검에 쓸 스캔을
    미리 시작해 **1일 12:00 JST Apps Script 티켓 발급 전에 끝나 있게** 한다.
  · 사이클이 바뀌면 처음부터 다시 스캔한다. 같은 사이클에서는 `done` 이 되는 순간 끝.
  · 한 번의 실행에서 예산(기본 300초 · 동시 8연결) 안에 최대한 처리하고, 남으면 `status='scanning'`
    으로 두어 다음 실행에서 이어서 한다(단위별 완료 해시를 저장 → 중복 요청 없음).

안전 가드
---------
  · 금지 출처(`idol-report.com` · `liveidol.blog`) 링크는 뽑지 않고, 그런 호스트를 소스로도 쓰지 않는다.
  · 보호 팀(초등학생 `hidePhotosAndMemberX`/`privacyNotice`, `excludeFromRanking`, `excludeFromPromotion`)과
    비아이돌(artist/character) · 수집 제외 팀(9時間1500円) 은 대상에서 뺀다.
  · 공식 페이지에 실제로 적힌 링크만 후보로 삼는다(추정·핸들 조합 금지). 라이브 데이터는 건드리지 않는다.
  · X·Instagram 프로필 페이지는 요청하지 않는다. 요청은 팀당 소스당 1회, 동시 8연결 이하.

사용 예
-------
  python3 scripts/oshiste_new_sns_scan.py --dry-run --limit 20     # 20개 단위만 읽어 보고(파일 안 씀)
  python3 scripts/oshiste_new_sns_scan.py --force --limit 200      # 지금 이어서 실행(파일 갱신)
  python3 scripts/oshiste_new_sns_scan.py --status                 # 현재 상태만 출력
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

JST = dt.timezone(dt.timedelta(hours=9))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_PATH = os.path.join(ROOT, "data", "idol_team_profiles.json")
MEMBER_SNS_PATH = os.path.join(ROOT, "data", "idol_member_sns.json")
OUT_PATH = os.path.join(ROOT, "data", "targets", "new_sns_scan.json")

SCHEMA = "oshiste-new-sns-scan/1"
UA = "oshiste-sns-scan/1.0 (+https://oshiste.com/)"
PLATFORMS = ("x", "instagram", "youtube", "tiktok")

# 정본 필터(scripts/export_sns_targets.py 와 같은 기준)
NON_IDOL_TYPES = frozenset({"artist", "character"})
EXCLUDED_TEAM_NAMES = frozenset({"9時間1500円"})
CANON_FLAGS = ("excludeFromRanking", "excludeFromPromotion", "hidePhotosAndMemberX", "privacyNotice")

HUB_HOSTS = ("lit.link", "linktr.ee", "timetr.ee", "1link.jp", "profcard.info", "profcard.jp",
             "linkme.jp", "potofu.me", "picky.link", "vlink.design")
SNS_HOSTS = ("x.com", "twitter.com", "instagram.com", "youtube.com", "youtu.be", "tiktok.com")
FORBIDDEN_HOSTS = ("idol-report.com", "liveidol.blog")

# ── 플랫폼별 URL 패턴·예약어 ────────────────────────────────────────────────
X_RESERVED = frozenset("""
i home search explore hashtag intent share settings login signup logout signin signup i flow download
tos privacy messages notifications compose bookmark to about help en intl account jobs ads business
developers terms policy rules contact careers blog status fonts transmit customers enterprise safety
""".split())
IG_RESERVED = frozenset("""
p reel reels explore accounts stories tv direct about developer legal directory developers terms privacy
press help api graphql web emoji challenge invite blast accounts s web to contact email promotion
""".split())
TT_RESERVED = frozenset("""
video tag discover foryou music live embed search share t upload following explore about legal terms
privacy inbox messages notifications settings stories friends login signup download business creator
analytics web api oembed url tiktok_shop
""".split())
YT_RESERVED = frozenset("""
watch shorts results playlist feed redirect hashtag channel c user @ live premium music gaming
""".split())

_X_RE = re.compile(r"(?:https?:)?//(?:www\.|mobile\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})", re.I)
_IG_RE = re.compile(r"(?:https?:)?//(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})", re.I)
_YT_RE = re.compile(r"(?:https?:)?//(?:www\.|m\.)?youtube\.com/(@[A-Za-z0-9_.\-]+|channel/UC[A-Za-z0-9_\-]{22}|c/[A-Za-z0-9_.\-]+|user/[A-Za-z0-9_.\-]+)", re.I)
_TT_RE = re.compile(r"(?:https?:)?//(?:www\.|m\.)?tiktok\.com/@([A-Za-z0-9_.]{2,32})", re.I)

_ESC_SLASH = re.compile(r"\\/")


def now_jst() -> dt.datetime:
    return dt.datetime.now(JST)


def iso(d: dt.datetime) -> str:
    return d.astimezone(JST).isoformat(timespec="seconds")


def cycle_month(now: dt.datetime) -> str:
    """이번 스캔 사이클의 대상 월(YYYY-MM) — (지금 + 7일)의 달.

    매월 25일경부터 다음 달 1일 정기 점검 몫을 미리 스캔해 둔다.
    """
    return (now.astimezone(JST) + dt.timedelta(days=7)).strftime("%Y-%m")


# ─────────────────────────── 정본·미개설 판정 ───────────────────────────
def is_canonical(team: dict) -> bool:
    if (team.get("target_type") or "idol") != "idol":
        return False
    if str(team.get("category") or "").strip().lower() in NON_IDOL_TYPES:
        return False
    if any(team.get(f) for f in CANON_FLAGS):
        return False
    if str(team.get("name") or "").strip() in EXCLUDED_TEAM_NAMES:
        return False
    return True


def team_links(team: dict) -> dict:
    links = team.get("links") or {}
    return {
        "x": links.get("x") or links.get("twitter") or "",
        "instagram": links.get("instagram") or links.get("ig") or "",
        "youtube": links.get("youtube") or links.get("yt") or "",
        "tiktok": links.get("tiktok") or links.get("tt") or "",
    }


def team_missing(team: dict) -> list:
    links = team_links(team)
    return [p for p in PLATFORMS if not (isinstance(links.get(p), str) and links.get(p).strip())]


def _host(url: str) -> str:
    try:
        return (urllib.parse.urlparse(url).netloc or "").lower()
    except Exception:  # noqa: BLE001
        return ""


def _is_url(v) -> bool:
    return isinstance(v, str) and v.strip().startswith("http")


def source_type_of(url: str) -> str:
    h = _host(url)
    if any(x in h for x in FORBIDDEN_HOSTS):
        return ""
    if any(x in h for x in HUB_HOSTS):
        return "hub"
    if any(h == s or h.endswith("." + s) for s in ("youtube.com", "youtu.be")):
        return "youtube"
    if h == "tiktok.com" or h.endswith(".tiktok.com"):
        return "tiktok"
    if any(h == s or h.endswith("." + s) for s in SNS_HOSTS):
        return ""  # X·Instagram 등 다른 SNS 프로필은 소스로 쓰지 않는다
    return "site"


def build_units(teams: list) -> list:
    """정본 팀의 '미개설 칸'을 채울 수 있는 공개 1차 소스 목록(결정론적 순서)."""
    units = []
    seen = set()
    for team in teams:
        if not is_canonical(team):
            continue
        missing = team_missing(team)
        if not missing:
            continue
        name = str(team.get("name") or "").strip()
        links = team.get("links") or {}
        cand = []
        for k, v in links.items():
            if not _is_url(v):
                continue
            st = source_type_of(v)
            if st:
                cand.append((st, v.strip()))
        for k in ("official", "site"):
            v = links.get(k)
            if _is_url(v):
                st = source_type_of(v)
                if st:
                    cand.append((st, v.strip()))
        out = []
        for st, url in cand:
            if st in ("youtube", "tiktok"):
                # 이미 그 플랫폼 링크가 있는 팀만 이 소스를 읽는다 → 다른 플랫폼 링크 탐색용
                if st not in ("youtube", "tiktok"):
                    continue
                if not links.get(st):
                    continue
            key = "%s|%s|%s" % (name, st, url)
            h = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
            if h in seen:
                continue
            seen.add(h)
            out.append({"key": h, "team": name, "sourceType": st, "url": url, "missing": missing})
        units.extend(out)
    return units


# ─────────────────────────── 링크 추출·정규화 ───────────────────────────
def _norm_text(text: str) -> str:
    s = _ESC_SLASH.sub("/", text)
    s = s.replace("&amp;", "&").replace("\\u002F", "/").replace("\\u002f", "/")
    # lit.link 등이 넣는 URL 인코딩(1회)
    if "%3A%2F%2F" in s or "%3a%2f%2f" in s:
        try:
            s = urllib.parse.unquote(s)
        except Exception:  # noqa: BLE001
            pass
    return s


def canonical_link(platform: str, raw: str):
    """플랫폼별 정규 URL 1개로 정리. 예약어·형식 오류는 None."""
    raw = (raw or "").strip()
    if not raw:
        return None
    if platform == "x":
        m = _X_RE.search(raw if "//" in raw else "https://" + raw)
        if not m:
            return None
        h = m.group(1)
        if h.lower() in X_RESERVED or len(h) < 2:
            return None
        return "https://x.com/%s" % h
    if platform == "instagram":
        m = _IG_RE.search(raw if "//" in raw else "https://" + raw)
        if not m:
            return None
        h = m.group(1).strip(".").lower()
        if h in IG_RESERVED or len(h) < 2:
            return None
        return "https://www.instagram.com/%s/" % h
    if platform == "youtube":
        m = _YT_RE.search(raw if "//" in raw else "https://" + raw)
        if not m:
            return None
        tail = m.group(1).strip(".")
        low = tail.lower()
        if low.startswith("@"):
            h = tail[1:]
            if h.lower() in YT_RESERVED or len(h) < 2:
                return None
            return "https://www.youtube.com/@%s" % h
        return "https://www.youtube.com/%s" % tail
    if platform == "tiktok":
        m = _TT_RE.search(raw if "//" in raw else "https://" + raw)
        if not m:
            return None
        h = m.group(1).strip(".").lower()
        if h in TT_RESERVED or len(h) < 2:
            return None
        return "https://www.tiktok.com/@%s" % h
    return None


def _link_key(url: str) -> str:
    """중복 비교용 키 — 호스트 소문자 + 경로 소문자(끝 슬래시 제거)."""
    try:
        u = urllib.parse.urlparse(url)
        path = (u.path or "").rstrip("/").lower()
        return (u.netloc or "").lower() + path
    except Exception:  # noqa: BLE001
        return url.lower()


def extract_links(text: str, platforms=PLATFORMS) -> dict:
    """HTML(문자열)에서 플랫폼별 공식 링크 후보를 뽑는다. {platform: {url: count}}"""
    s = _norm_text(text or "")
    out = {}
    for p in platforms:
        found = {}
        if p == "x":
            for m in _X_RE.finditer(s):
                u = canonical_link("x", m.group(0))
                if u:
                    found[u] = found.get(u, 0) + 1
        elif p == "instagram":
            for m in _IG_RE.finditer(s):
                u = canonical_link("instagram", m.group(0))
                if u:
                    found[u] = found.get(u, 0) + 1
        elif p == "youtube":
            for m in _YT_RE.finditer(s):
                u = canonical_link("youtube", m.group(0))
                if u:
                    found[u] = found.get(u, 0) + 1
        elif p == "tiktok":
            for m in _TT_RE.finditer(s):
                u = canonical_link("tiktok", m.group(0))
                if u:
                    found[u] = found.get(u, 0) + 1
        out[p] = found
    return out


# ─────────────────────────── HTTP ───────────────────────────
def fetch_html(url: str, timeout: int = 12) -> dict:
    """공개 HTML 1회 GET. {ok, status, text(최대 2.5MB), error}"""
    rec = {"ok": False, "status": None, "text": "", "error": ""}
    if any(h in _host(url) for h in FORBIDDEN_HOSTS):
        rec["error"] = "forbidden_host"
        return rec
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "ja,en;q=0.6",
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            rec["status"] = getattr(resp, "status", None) or resp.getcode()
            raw = resp.read(2_600_000)
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "html" not in ctype and "text" not in ctype and ctype:
                rec["error"] = "not_html:" + ctype[:40]
                return rec
            rec["text"] = raw.decode("utf-8", errors="replace")
            rec["ok"] = rec["status"] == 200
            if not rec["ok"]:
                rec["error"] = "http:%s" % rec["status"]
            return rec
    except urllib.error.HTTPError as exc:  # noqa: PERF203
        rec["status"] = exc.code
        rec["error"] = "http:%s" % exc.code
        return rec
    except Exception as exc:  # noqa: BLE001
        rec["error"] = type(exc).__name__
        return rec


# ─────────────────────────── 상태 파일 ───────────────────────────
def load_state(path: str = OUT_PATH):
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        if isinstance(doc, dict) and doc.get("schema") == SCHEMA:
            return doc
    except FileNotFoundError:
        return None
    except Exception:  # noqa: BLE001
        return None
    return None


def save_state(doc: dict, path: str = OUT_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")
    os.replace(tmp, path)


def _load_profiles(path: str = PROFILES_PATH) -> list:
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    teams = doc.get("teams") if isinstance(doc, dict) else doc
    return teams or []


def _member_counts(teams: list) -> dict:
    """기존 등록 멤버(정본 팀·비보호)의 개인 SNS 미개설 수."""
    out = {"x": 0, "instagram": 0, "tiktok": 0, "members": 0}
    for team in teams:
        if not is_canonical(team):
            continue
        for m in (team.get("memberProfiles") or []):
            if not isinstance(m, dict):
                continue
            if m.get("excludeFromRanking") or m.get("excludeFromPromotion"):
                continue
            out["members"] += 1
            if not m.get("xUrl"):
                out["x"] += 1
            if not m.get("instagramUrl"):
                out["instagram"] += 1
            if not m.get("tiktokUrl"):
                out["tiktok"] += 1
    return out


def _member_uncollected(path: str = MEMBER_SNS_PATH) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        un = ((doc.get("counts") or {}).get("uncollected")) or {}
        return {"instagram": int(un.get("instagram") or 0), "tiktok": int(un.get("tiktok") or 0)}
    except Exception:  # noqa: BLE001
        return {"instagram": 0, "tiktok": 0}


def compute_counts(teams: list, confirmed: list) -> dict:
    canon = [t for t in teams if is_canonical(t)]
    before = {p: 0 for p in PLATFORMS}
    for t in canon:
        for p in team_missing(t):
            before[p] += 1
    by_pl = {p: 0 for p in PLATFORMS}
    for c in confirmed:
        p = c.get("platform")
        if p in by_pl:
            by_pl[p] += 1
    after = {p: max(0, before[p] - by_pl[p]) for p in PLATFORMS}
    return {
        "canonicalTeams": len(canon),
        "teamMissingBefore": before,
        "confirmedByPlatform": by_pl,
        "teamMissingAfter": after,
        "memberMissing": _member_counts(teams),
        "memberUncollected": _member_uncollected(),
    }


# ─────────────────────────── 본체 ───────────────────────────
def _new_state(month: str, now: dt.datetime, units: list) -> dict:
    return {
        "schema": SCHEMA,
        "month": month,
        "status": "scanning",
        "startedAt": iso(now),
        "updatedAt": iso(now),
        "finishedAt": "",
        "unitsTotal": len(units),
        "doneKeys": [],
        "confirmed": [],
        "conflicts": [],
        "errors": [],
        "stats": {"requests": 0, "ok": 0, "httpError": 0, "otherError": 0},
    }


def scan_once(doc: dict, units: list, teams: list, *, max_seconds: float = 300.0,
              workers: int = 8, limit: int = 0, fetch=None, log=print) -> dict:
    """doc(상태)을 제자리에서 갱신하며 아직 안 본 단위를 예산 안에서 처리한다."""
    fetch = fetch or fetch_html
    done = set(doc.get("doneKeys") or [])
    todo = [u for u in units if u["key"] not in done]
    if limit and limit > 0:
        todo = todo[:limit]
    # 다른 팀이 이미 쓰는 링크(충돌 감지용)
    known = {}
    for t in teams:
        if not is_canonical(t):
            continue
        lk = team_links(t)
        for p in PLATFORMS:
            if isinstance(lk.get(p), str) and lk[p]:
                known.setdefault(p, {}).setdefault(_link_key(lk[p]), str(t.get("name") or ""))

    started = time.time()
    confirmed = {(_c["team"], _c["platform"]): _c for _c in (doc.get("confirmed") or [])}
    conflicts = list(doc.get("conflicts") or [])
    conflict_keys = {(c.get("team"), c.get("platform")) for c in conflicts}
    cand_index = {}   # (team, platform) -> {url: evidence}
    for c in list(confirmed.values()):
        cand_index.setdefault((c["team"], c["platform"]), {})[c["url"]] = c

    lock = threading.Lock()

    def work(unit):
        rec = fetch(unit["url"])
        return unit, rec

    stopped_reason = ""
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        futs = {executor.submit(work, u): u for u in todo}
        for fut in concurrent.futures.as_completed(futs):
            unit = futs[fut]
            try:
                unit, rec = fut.result()
            except Exception as exc:  # noqa: BLE001
                rec = {"ok": False, "status": None, "text": "", "error": type(exc).__name__}
            with lock:
                doc["stats"]["requests"] += 1
                if rec.get("ok"):
                    doc["stats"]["ok"] += 1
                    found = extract_links(rec.get("text") or "", unit["missing"])
                    for p in unit["missing"]:
                        for url in (found.get(p) or {}):
                            k2 = (unit["team"], p)
                            other = (known.get(p) or {}).get(_link_key(url))
                            if other and other != unit["team"]:
                                if k2 not in conflict_keys:
                                    conflict_keys.add(k2)
                                    conflicts.append({"team": unit["team"], "platform": p, "url": url,
                                                      "reason": "already_used_by_other_team",
                                                      "otherTeam": other, "sourceType": unit["sourceType"],
                                                      "sourceUrl": unit["url"]})
                                continue
                            slot = cand_index.setdefault(k2, {})
                            if url not in slot:
                                slot[url] = {"team": unit["team"], "platform": p, "url": url,
                                             "sourceType": unit["sourceType"], "sourceUrl": unit["url"],
                                             "foundAt": iso(now_jst())}
                else:
                    err = str(rec.get("error") or "")
                    if err.startswith("http:"):
                        doc["stats"]["httpError"] += 1
                    else:
                        doc["stats"]["otherError"] += 1
                    if len(doc["errors"]) < 80:
                        doc["errors"].append({"url": unit["url"], "error": err[:120]})
                doc["doneKeys"].append(unit["key"])
            if time.time() - started >= max_seconds:
                stopped_reason = "time_budget"
                break
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    # 후보 집계: 슬롯당 확정 1개 / 2개 이상은 충돌 보류
    for (team, p), urls in cand_index.items():
        if len(urls) == 1:
            c = list(urls.values())[0]
            confirmed[(team, p)] = c
        else:
            if (team, p) not in conflict_keys:
                conflict_keys.add((team, p))
                conflicts.append({"team": team, "platform": p, "urls": sorted(urls.keys()),
                                  "reason": "multiple_candidates"})
    # 충돌로 바뀐 슬롯은 confirmed 에서 뺀다
    for k in list(confirmed.keys()):
        if k in conflict_keys:
            del confirmed[k]

    doc["confirmed"] = sorted(confirmed.values(), key=lambda x: (x["team"], x["platform"], x["url"]))
    doc["conflicts"] = conflicts
    doc["updatedAt"] = iso(now_jst())
    doc["counts"] = compute_counts(teams, doc["confirmed"])
    remaining_keys = {u["key"] for u in units} - set(doc["doneKeys"])
    doc["unitsTotal"] = len(units)
    doc["unitsDone"] = len(units) - len(remaining_keys)
    if not remaining_keys:
        doc["status"] = "done"
        doc["finishedAt"] = doc["updatedAt"]
    else:
        doc["status"] = "scanning"
    doc["lastRun"] = {"seconds": round(time.time() - started, 1), "processed": doc["stats"]["requests"],
                      "stopped": stopped_reason or "queue_empty"}
    return doc


def maybe_run(base: str = ROOT, now: dt.datetime | None = None, *, force: bool = False,
              max_seconds: float = 300.0, workers: int = 8, limit: int = 0,
              fetch=None, log=print) -> dict | None:
    """sync_idol_stay.main() 훅 — 게이트를 통과할 때만 스캔을 진행한다.

    반환: 이번 실행 요약 dict 또는 None(게이트 미통과).
    """
    now = now or now_jst()
    profiles = os.path.join(base, "data", "idol_team_profiles.json")
    out_path = os.path.join(base, "data", "targets", "new_sns_scan.json")
    teams = _load_profiles(profiles)
    units = build_units(teams)
    month = cycle_month(now)
    doc = load_state(out_path)
    if doc is not None and doc.get("month") != month:
        doc = None
    if doc is None:
        if not force and not _gate_open(now):
            return None
        doc = _new_state(month, now, units)
        log("NEW_SNS_SCAN start month=%s units=%d" % (month, len(units)))
    elif doc.get("status") == "done" and not force:
        return None
    doc = scan_once(doc, units, teams, max_seconds=max_seconds, workers=workers, limit=limit,
                    fetch=fetch, log=log)
    save_state(doc, out_path)
    log("NEW_SNS_SCAN month=%s status=%s units=%d/%d confirmed=%d conflicts=%d m=%s" % (
        doc["month"], doc["status"], doc.get("unitsDone", 0), doc.get("unitsTotal", 0),
        len(doc.get("confirmed") or []), len(doc.get("conflicts") or []), doc["month"]))
    return doc


def _gate_open(now: dt.datetime, start_day: int = 25) -> bool:
    """새 사이클 시작 가능한 날인가 — 매월 25일 이후 ~ 언제든(사이클은 (now+7일)의 달)."""
    n = now.astimezone(JST)
    return n.day >= start_day or n.day <= 3


# ─────────────────────────── CLI ───────────────────────────
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 신규 SNS 개설 감지 — 공개 HTML 1차 스캔")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 스캔 결과만 집계")
    ap.add_argument("--force", action="store_true", help="게이트와 done 상태를 무시하고 이어서 실행")
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 처리할 최대 단위 수(0=예산까지 전부)")
    ap.add_argument("--max-seconds", type=float, default=300.0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--status", action="store_true", help="현재 상태만 출력")
    ap.add_argument("--now", default=None, help="기준 시각 ISO(테스트용)")
    args = ap.parse_args(argv)

    now = dt.datetime.fromisoformat(args.now).astimezone(JST) if args.now else now_jst()
    if args.status:
        doc = load_state()
        print(json.dumps({
            "schema": SCHEMA, "month": doc.get("month") if doc else None,
            "status": doc.get("status") if doc else None,
            "units": [doc.get("unitsDone"), doc.get("unitsTotal")] if doc else None,
            "confirmed": len(doc.get("confirmed") or []) if doc else 0,
            "conflicts": len(doc.get("conflicts") or []) if doc else 0,
            "counts": doc.get("counts") if doc else None,
        }, ensure_ascii=False, indent=1))
        return 0

    teams = _load_profiles()
    units = build_units(teams)
    if args.dry_run:
        doc = _new_state(cycle_month(now), now, units)
        doc = scan_once(doc, units, teams, max_seconds=args.max_seconds, workers=args.workers,
                        limit=args.limit or 30)
        print(json.dumps({"dryRun": True, "month": doc["month"], "unitsTotal": doc["unitsTotal"],
                          "unitsDone": doc.get("unitsDone"), "status": doc["status"],
                          "stats": doc["stats"], "lastRun": doc.get("lastRun"),
                          "confirmed": doc["confirmed"][:40], "conflicts": doc["conflicts"][:20],
                          "counts": doc["counts"]}, ensure_ascii=False, indent=1))
        return 0

    out = maybe_run(now=now, force=args.force, max_seconds=args.max_seconds, workers=args.workers,
                    limit=args.limit)
    if out is None:
        print("NEW_SNS_SCAN skipped (gate closed or done)")
        return 0
    print(json.dumps({"month": out["month"], "status": out["status"], "units": [out.get("unitsDone"), out.get("unitsTotal")],
                      "confirmed": len(out["confirmed"]), "conflicts": len(out["conflicts"]),
                      "stats": out["stats"], "counts": out["counts"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
