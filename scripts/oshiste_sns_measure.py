#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 YouTube·TikTok 팔로워 실측 자동 갱신 (무료 공개 HTML · 크레딧 0 · 표준 라이브러리만).

무엇을 하나
-----------
1) `measure()` — `data/idol_sns_totals.json` 에서 **이미 실측값이 있는 팀**(YouTube 1,031 · TikTok 634)의
   공개 페이지(YouTube 채널 HTML · TikTok 프로필 HTML)를 읽어 구독자/팔로워 수를 다시 잰다.
   · 한 번에 오래 안 잰 팀부터(checkedAt 오래된 순) 시간 예산(기본 480초) 안에서 순차·예의 있게.
   · **추정치 금지** — 파싱 실패·비공개·404 는 값을 바꾸지 않는다(기존 값 보존).
   · 이상치 가드 — 새 값이 기존 값의 10배 밖이거나 채널ID(`channelId`)가 바뀌면 거절(로그만).
   · 결과는 `data/team_profiles_state/sns_measure/cache.json` 에만 쓴다(6시간 sync-team-profiles 워크플로가 커밋).
2) `rebuild_totals()` — `data/sns_sources/` 의 실측 스냅샷(2026-12-30 기준)에 cache 값을 덮어씌워
   `scripts/build_sns_totals.py` 의 `build()` 로 `data/idol_sns_totals.json` · `data/sns_totals_report.json`
   을 다시 만든다. 5분 `Oshiste Sheet Sync` 의 `sync_idol_stay` 훅이 매번 호출한다(게이트 통과 시).
   · **유효 팀 수(counts)는 절대 바뀌지 않는다** — 이미 실측값이 있는 팀의 숫자만 갱신한다(신규 유입은
     AI 티켓 몫). counts 가 달라지면 쓰지 않고 중단(기존 파일 보존).
   · 숫자가 그대로면 파일을 쓰지 않는다(generatedAt 만 바뀌는 커밋 방지).

후크
----
- `scripts/sync_team_profiles.py --sns-measure` → `measure()` (6시간 워크플로 · requests 있음 · 예산 내).
- `scripts/sync_idol_stay.py` main() → `rebuild_totals()`.

사용 예
-------
  python3 scripts/oshiste_sns_measure.py --rebuild [--dry-run]
  python3 scripts/oshiste_sns_measure.py --measure --budget 60
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import html as html_lib
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

JST = dt.timezone(dt.timedelta(hours=9))

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEMBERS_PATH = os.path.join(BASE, "data", "idol_member_followers.json")
PROFILES_PATH = os.path.join(BASE, "data", "idol_team_profiles.json")
TOTALS_PATH = os.path.join(BASE, "data", "idol_sns_totals.json")
REPORT_PATH = os.path.join(BASE, "data", "sns_totals_report.json")
SOURCES_DIR = os.path.join(BASE, "data", "sns_sources")
TARGETS_DIR = os.path.join(BASE, "data", "targets")
MEASURE_DIR = os.path.join(BASE, "data", "team_profiles_state", "sns_measure")
CACHE_PATH = os.path.join(MEASURE_DIR, "cache.json")
MEASURE_REPORT_PATH = os.path.join(MEASURE_DIR, "measure_report.json")

# 실측 스냅샷(2026-12-30 · 사람/AI 수집분 원본 그대로). build_sns_totals main() 과 같은 순서.
SNAPSHOT_FILES = {
    "yt": "result_python_yt_2026-12-30.json",
    "yt_batch2": "result_python_yt_batch2_2026-12-30.json",
    "yt_aimi": [
        "result_aimi_yt_batch_2026-12-30.json",
        "result_aimi_yt_batch_2026-12-31.json",
        "result_aimi_yt_delta1_2026-12-31.json",
        "result_aimi_yt_delta2_2026-12-31.json",
        # 2027-01-02 아이미 6칸 상태 분류 v2 실측 24행 중 검증 통과 13팀(공개 HTML 재확인).
        "result_aimi_yt_2027-01-02.json",
    ],
    # 2027-01-01 new_sns_scan.json confirmed 검수·병합으로 새로 확인된 YouTube 채널 실측(공개 HTML).
    "yt_newsns": "result_python_newsns_yt_2027-01-01.json",
    # 2027-01-01 X 미등록 솔로 SNS 복구 — 공식 프로필 YouTube·TikTok 링크 공개 HTML 실측 배치(신규 팀만).
    "yt_solo": ["result_python_solo_yt_2027-01-01.json", "result_python_hiddengem_yt_2027-01-03.json",
                "result_python_hiddengem2_yt_2027-01-03.json"],
    "tt_solo": ["result_python_solo_tt_2027-01-01.json", "result_python_usagimiku_tt_2027-01-02.json",
                "result_python_hiddengem_tt_2027-01-03.json", "result_python_hiddengem2_tt_2027-01-03.json"],
    "ig": "result_miyu_ig_2026-12-30_v2.json",
    "tt": "result_python_tiktok_2026-12-30.json",
    "tt_batch2": "result_python_tiktok_batch2_2026-12-30.json",
}

YT_UA = "oshiste-sns-measure/1.0 (+https://oshiste.com/)"
YT_HEADERS = {
    "User-Agent": YT_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ja-JP,ja;q=0.9,en;q=0.5",
}
TT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "ja-JP,ja;q=0.9,en-US;q=0.8,en;q=0.7",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}

# 새 값이 기존 값 대비 10배 밖이면 오매칭·계정 변경 의심 → 거절(기존 값 보존).
RATIO_JUMP = 10.0


# --------------------------------------------------------------------------- 공통
def now_iso() -> str:
    return dt.datetime.now(JST).isoformat(timespec="seconds")


def load_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return default


def _write_if_changed(path: str, text: str) -> bool:
    old = None
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            old = fh.read()
    if old == text:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


# --------------------------------------------------------------------------- YouTube 파서
_FULLWIDTH = str.maketrans("０１２３４５６７８９．，", "0123456789.,")


def parse_yt_count(text):
    """'1,540人' → 1540 · '1.23万人' → 12300 · '253万人' → 2530000 · '12.3K' → 12300."""
    if text is None:
        return None
    t = str(text).translate(_FULLWIDTH).strip()
    t = t.replace("\u200e", "").replace("\u200f", "").replace("\u202a", "").replace("\u202c", "")
    t = re.sub(r"(?i)\b(subscribers?|登録者|チャンネル登録者数)\b", " ", t).replace("人", " ")
    m = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*([万億KkMmBb]?)", t)
    if not m:
        return None
    try:
        num = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    mult = {"": 1, "k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6, "b": 1e9, "B": 1e9, "万": 1e4, "億": 1e8}[m.group(2)]
    val = int(round(num * mult))
    return val if val > 0 else None


def parse_yt_label(label):
    """'チャンネル登録者数 1,540人、339 本の動画' → (1540, '1,540人')."""
    if not label:
        return None, None
    s = str(label).translate(_FULLWIDTH)
    for ch in ("\u200e", "\u200f", "\u202a", "\u202c"):
        s = s.replace(ch, "")
    m = re.search(r"(?:チャンネル)?登録者数\s*([0-9][0-9,]*(?:\.[0-9]+)?\s*[万億]?\s*人?)", s)
    if not m:
        m = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?\s*[KMB]?)\s+subscribers?\b", s, re.I)
    if not m:
        return None, None
    text = re.sub(r"\s+", "", m.group(1))
    return parse_yt_count(text), text


def _yt_initial_data(html):
    marker = "var ytInitialData = "
    idx = html.find(marker)
    if idx < 0:
        marker = "ytInitialData = "
        idx = html.find(marker)
    if idx < 0:
        return None
    start = html.find("{", idx)
    if start < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(html[start:])
        return obj
    except Exception:  # noqa: BLE001
        return None


def parse_yt_channel(html: str) -> dict:
    """YouTube 채널 공개 HTML → {status, subscribers, subscribersText, channelId, channelTitle, reason}."""
    out = {"status": "failed", "subscribers": None, "subscribersText": None,
           "channelId": None, "channelTitle": None}
    data = _yt_initial_data(html or "")
    if not isinstance(data, dict):
        out["reason"] = "no_ytInitialData"
        return out
    cmr = (data.get("metadata") or {}).get("channelMetadataRenderer") or {}
    ph = None
    try:
        ph = data["header"]["pageHeaderRenderer"]["content"]["pageHeaderViewModel"]
    except Exception:  # noqa: BLE001
        ph = None
    if cmr:
        out["channelTitle"] = cmr.get("title")
        out["channelId"] = cmr.get("externalId")
    if not out["channelTitle"] and isinstance(ph, dict):
        try:
            out["channelTitle"] = ph["title"]["dynamicTextViewModel"]["text"]["content"]
        except Exception:  # noqa: BLE001
            pass
    if not out["channelId"]:
        m = re.search(r'"externalId":"(UC[\w-]+)"', html or "")
        if m:
            out["channelId"] = m.group(1)
    if not cmr and not ph:
        alerts = data.get("alerts") or []
        for a in alerts:
            ar = (a or {}).get("alertRenderer") or {}
            if ar.get("type") == "ERROR":
                out["status"] = "not_found"
                out["reason"] = "error_alert"
                return out
        out["reason"] = "no_channel_metadata"
        return out
    label = None
    if isinstance(ph, dict):
        try:
            rows = ph["metadata"]["contentMetadataViewModel"]["metadataRows"]
        except Exception:  # noqa: BLE001
            rows = []
        for row in rows or []:
            for part in (row or {}).get("metadataParts", []) or []:
                cand = part.get("accessibilityLabel") or ((part.get("text") or {}).get("accessibilityLabel"))
                if cand and ("登録者" in cand or "subscriber" in cand.lower()):
                    label = cand
                    break
            if label:
                break
        if label is None:
            for row in rows or []:
                for part in (row or {}).get("metadataParts", []) or []:
                    txt = ((part or {}).get("text") or {}).get("content") or ""
                    if "非公開" in txt or "登録者" in txt:
                        label = txt
                        break
    if label is None:
        m = re.search(r'"accessibilityLabel":"((?:チャンネル)?登録者数[^"]*)"', html or "")
        if m:
            label = m.group(1)
    if label is None:
        out["status"] = "hidden"
        out["reason"] = "subscriber_label_missing"
        return out
    if "非公開" in label or "hidden" in label.lower() or "not available" in label.lower():
        out["status"] = "hidden"
        return out
    count, text = parse_yt_label(label)
    if not count:
        out["reason"] = "parse_error"
        return out
    out["subscribers"] = count
    out["subscribersText"] = text
    out["status"] = "ok"
    return out


# --------------------------------------------------------------------------- TikTok 파서
_TT_REHYDRATION = re.compile(r'<script[^>]*id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.S)
_TT_CAPTCHA = ("tiktok-verify-page", "verify-bar", "captcha-verify", "secsdk-captcha", "captcha_verify")
TT_NOT_FOUND_CODES = {10201, 10202, 10221, 10223}


def parse_tiktok_profile(html: str, handle: str) -> dict:
    """TikTok 프로필 공개 HTML → {status, followers, uniqueId, nickname, note}."""
    if not html or not html.strip():
        return {"status": "blocked", "followers": None, "note": "empty_response"}
    m = _TT_REHYDRATION.search(html)
    if m:
        try:
            data = json.loads(m.group(1))
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "followers": None, "note": "rehydration_parse_error: %s" % exc}
        ud = (data.get("__DEFAULT_SCOPE__") or {}).get("webapp.user-detail") or {}
        code = ud.get("statusCode")
        user_info = ud.get("userInfo") or {}
        user = user_info.get("user") or {}
        stats_v2 = user_info.get("statsV2") or {}
        raw = stats_v2.get("followerCount")
        followers = None
        if isinstance(raw, int) and not isinstance(raw, bool):
            followers = raw
        elif isinstance(raw, str) and raw.isdigit():
            followers = int(raw)
        if followers is not None and followers > 0:
            uid = user.get("uniqueId") or ""
            if str(uid).lower() != str(handle).lower():
                return {"status": "mismatch", "followers": None, "uniqueId": uid,
                        "note": "uniqueId_mismatch:@%s" % uid}
            return {"status": "ok", "followers": followers, "uniqueId": uid,
                    "nickname": user.get("nickname"), "statusCode": code}
        if code in TT_NOT_FOUND_CODES:
            return {"status": "not_found", "followers": None, "statusCode": code}
        if code == 209002:
            return {"status": "gated", "followers": None, "statusCode": code}
        if not user_info:
            return {"status": "blocked", "followers": None, "statusCode": code, "note": "userInfo_empty"}
        return {"status": "error", "followers": None, "statusCode": code, "note": "statsV2_missing"}
    for marker in _TT_CAPTCHA:
        if marker in html:
            return {"status": "blocked", "followers": None, "note": "captcha_page"}
    return {"status": "error", "followers": None, "note": "no_profile_json"}


# --------------------------------------------------------------------------- HTTP
def http_get(url: str, headers: dict, timeout: float = 20.0, retries: int = 1):
    """(status_code, text) — 실패 시 (None, error). 429/5xx 만 1회 재시도."""
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                return resp.status, body.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            last = exc.code
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2.0 + 2.0 * attempt)
                continue
            return exc.code, None
        except Exception as exc:  # noqa: BLE001
            last = "%s:%s" % (type(exc).__name__, exc)
            if attempt < retries:
                time.sleep(1.5)
    return None, str(last)


def yt_channel_url(url: str) -> str:
    """채널 URL 이면 hl=ja 를 붙인 https URL, 아니면 빈 문자열(영상·재생목록은 재지 않는다)."""
    u = str(url or "").strip()
    m = re.match(r"^https?://(?:www\.|m\.)?youtube\.com/(channel/[\w-]+|@[^/?#]+|c/[^/?#]+|user/[^/?#]+)", u)
    if not m:
        return ""
    path = m.group(1)
    base = "https://www.youtube.com/" + path
    return base + ("&" if "?" in base else "?") + "hl=ja"


def tt_handle(url: str) -> str:
    m = re.match(r"^https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9._-]+)/?$", str(url or "").strip())
    return m.group(1) if m else ""


def tt_profile_url(url: str) -> str:
    h = tt_handle(url)
    return "https://www.tiktok.com/@%s" % h if h else ""


def url_identity(url: str) -> str:
    """정규 URL(핸들·경로 소문자) — 링크가 바뀌었는지 비교용."""
    u = str(url or "").strip().lower()
    u = re.sub(r"^https?://(www\.|m\.)?", "", u)
    u = re.sub(r"^twitter\.com/", "x.com/", u)
    u = u.split("?")[0].rstrip("/")
    return u


def team_key(name: str) -> str:
    return str(name or "").strip()


def iso_newer(a: str, b: str) -> bool:
    try:
        return dt.datetime.fromisoformat(a) > dt.datetime.fromisoformat(b)
    except Exception:  # noqa: BLE001
        return False


# --------------------------------------------------------------------------- 실측 (measure)
def measure(repo_root: str = BASE, *, budget_s: float = 480.0, now: dt.datetime | None = None,
            sleep_fn=time.sleep, http_fn=http_get, verbose: bool = False) -> dict:
    """오래 안 잰 팀부터 YouTube·TikTok 팔로워를 다시 재서 cache.json 에 쌓는다."""
    repo_root = os.path.abspath(repo_root)
    totals = load_json(os.path.join(repo_root, "data", "idol_sns_totals.json"), {}) or {}
    profiles_doc = load_json(os.path.join(repo_root, "data", "idol_team_profiles.json"), {}) or {}
    cache_path = os.path.join(repo_root, "data", "team_profiles_state", "sns_measure", "cache.json")
    report_path = os.path.join(repo_root, "data", "team_profiles_state", "sns_measure", "measure_report.json")
    cache = load_json(cache_path, None) or {"schema": 1, "youtube": {}, "tiktok": {}}
    cache.setdefault("youtube", {})
    cache.setdefault("tiktok", {})
    prof_by_name = {t.get("name"): t for t in (profiles_doc.get("teams") or []) if isinstance(t, dict)}
    teams = [t for t in (totals.get("teams") or []) if isinstance(t, dict)]
    started = time.time()
    deadline = started + max(0.0, float(budget_s))

    yt_queue, tt_queue = [], []
    for t in teams:
        name = t.get("name")
        links = (prof_by_name.get(name) or {}).get("links") or {}
        key = team_key(name)
        if t.get("youtube") is not None:
            u = yt_channel_url(links.get("youtube"))
            if u:
                prev = cache["youtube"].get(key) or {}
                yt_queue.append((prev.get("checkedAt") or "", key, name, u))
        if t.get("tiktok") is not None:
            u = tt_profile_url(links.get("tiktok"))
            if u:
                prev = cache["tiktok"].get(key) or {}
                tt_queue.append((prev.get("checkedAt") or "", key, name, u))
    yt_queue.sort()
    tt_queue.sort()
    report = {"runAt": now_iso(), "budget_s": budget_s, "youtube": {"checked": 0, "ok": 0, "failed": 0, "stale": len(yt_queue)},
              "tiktok": {"checked": 0, "ok": 0, "failed": 0, "stale": len(tt_queue)}, "stopped": None}

    yi = ti = 0
    y_consec_fail = t_consec_block = 0
    yt_stop = tt_stop = False
    while time.time() < deadline and (yi < len(yt_queue) or ti < len(tt_queue)):
        did = False
        # YouTube — 1건
        if not yt_stop and yi < len(yt_queue):
            _, key, name, url = yt_queue[yi]
            yi += 1
            did = True
            code, body = http_fn(url, YT_HEADERS)
            checked_at = now_iso()
            rec = cache["youtube"].get(key) or {"team": name}
            rec.update({"team": name, "url": url, "checkedAt": checked_at, "httpStatus": code})
            if code == 200 and body:
                parsed = parse_yt_channel(body)
                rec["status"] = parsed["status"]
                rec["channelId"] = parsed.get("channelId") or rec.get("channelId")
                rec["channelTitle"] = parsed.get("channelTitle") or rec.get("channelTitle")
                if parsed["status"] == "ok":
                    rec["subscribers"] = parsed["subscribers"]
                    rec["subscribersText"] = parsed.get("subscribersText")
                    rec.pop("lastError", None)
                    report["youtube"]["ok"] += 1
                    y_consec_fail = 0
                else:
                    rec["lastError"] = parsed.get("reason") or parsed["status"]
                    report["youtube"]["failed"] += 1
                    y_consec_fail = 0 if parsed["status"] in ("hidden", "not_found") else y_consec_fail + 1
            else:
                rec["status"] = "http_%s" % code if code else "network_error"
                rec["lastError"] = str(code)
                report["youtube"]["failed"] += 1
                y_consec_fail += 1
            cache["youtube"][key] = rec
            report["youtube"]["checked"] += 1
            if y_consec_fail >= 6:
                yt_stop = True
                report["stopped"] = "youtube_consecutive_failures"
            sleep_fn(0.35)
        # TikTok — 1건 (순차 · 지터)
        if not tt_stop and ti < len(tt_queue) and time.time() < deadline:
            _, key, name, url = tt_queue[ti]
            ti += 1
            did = True
            handle = tt_handle(url)
            code, body = http_fn(url, TT_HEADERS)
            checked_at = now_iso()
            rec = cache["tiktok"].get(key) or {"team": name}
            rec.update({"team": name, "url": url, "handle": handle, "checkedAt": checked_at, "httpStatus": code})
            if code == 200 and body:
                parsed = parse_tiktok_profile(body, handle)
                rec["status"] = parsed["status"]
                if parsed["status"] == "ok":
                    rec["followers"] = parsed["followers"]
                    rec["uniqueId"] = parsed.get("uniqueId")
                    rec["nickname"] = parsed.get("nickname")
                    rec.pop("lastError", None)
                    report["tiktok"]["ok"] += 1
                    t_consec_block = 0
                else:
                    rec["lastError"] = parsed.get("note") or parsed["status"]
                    report["tiktok"]["failed"] += 1
                    if parsed["status"] == "blocked":
                        t_consec_block += 1
                    else:
                        t_consec_block = 0
            else:
                rec["status"] = "http_%s" % code if code else "network_error"
                rec["lastError"] = str(code)
                report["tiktok"]["failed"] += 1
                t_consec_block += 1 if code in (403, 429) else 0
            cache["tiktok"][key] = rec
            report["tiktok"]["checked"] += 1
            if t_consec_block >= 3:
                tt_stop = True
                report["stopped"] = "tiktok_blocked"
            sleep_fn(1.3 + random.random() * 0.6)
        if not did:
            break

    cache["updatedAt"] = now_iso()
    report["elapsed_s"] = round(time.time() - started, 1)
    report["budgetLeft_s"] = round(max(0.0, deadline - time.time()), 1)
    _write_if_changed(cache_path, json.dumps(cache, ensure_ascii=False, indent=1) + "\n")
    _write_if_changed(report_path, json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    return report


# --------------------------------------------------------------------------- 합계 리빌드 (rebuild)
def _src(name: str) -> str:
    return os.path.join(SOURCES_DIR, name)


def _apply_youtube_overlay(yt_items, cache_yt, stats):
    """base YouTube items 를 제자리 갱신. 반환: 갱신 건수."""
    by_team = {}
    for it in yt_items:
        if isinstance(it, dict) and it.get("team"):
            by_team.setdefault(it["team"], it)
    n = 0
    for name, it in by_team.items():
        c = cache_yt.get(team_key(name))
        if not c or c.get("status") != "ok":
            continue
        sub = c.get("subscribers")
        if not isinstance(sub, int) or sub <= 0:
            continue
        if c.get("url") and url_identity(c["url"]) != url_identity(it.get("url") or c["url"]):
            # 링크가 바뀐 팀은 자동 덮어쓰지 않는다(사람 확인 몫)
            stats["url_changed"] += 1
            continue
        old_cid = it.get("channelId")
        new_cid = c.get("channelId")
        if old_cid and new_cid and old_cid != new_cid:
            stats["channel_changed"] += 1
            continue
        old = it.get("subscribers")
        if isinstance(old, (int, float)) and old > 0:
            if sub > old * RATIO_JUMP or sub < old / RATIO_JUMP:
                stats["ratio_jump"] += 1
                continue
        if not iso_newer(c.get("checkedAt") or "", it.get("collectedAt") or it.get("measuredAt") or ""):
            pass
        it["subscribers"] = sub
        it["subscribersText"] = c.get("subscribersText") or it.get("subscribersText")
        it["status"] = "ok"
        if new_cid:
            it["channelId"] = new_cid
        if c.get("channelTitle"):
            it["channelTitle"] = c["channelTitle"]
        it["measuredAt"] = c.get("checkedAt")
        it["measuredBy"] = "oshiste_sns_measure"
        n += 1
    return n


def _apply_tiktok_overlay(tt_results, cache_tt, stats):
    by_team = {}
    for it in tt_results:
        if isinstance(it, dict) and it.get("team"):
            by_team.setdefault(it["team"], it)
    n = 0
    for name, it in by_team.items():
        c = cache_tt.get(team_key(name))
        if not c or c.get("status") != "ok":
            continue
        v = c.get("followers")
        if not isinstance(v, int) or v <= 0:
            continue
        cur = it.get("tiktok_url") or c.get("url") or ""
        if c.get("url") and url_identity(c["url"]) != url_identity(cur):
            stats["url_changed"] += 1
            continue
        old = it.get("followers")
        if isinstance(old, (int, float)) and old > 0:
            if v > old * RATIO_JUMP or v < old / RATIO_JUMP:
                stats["ratio_jump"] += 1
                continue
        it["followers"] = v
        it["status"] = "ok"
        it["measuredAt"] = c.get("checkedAt")
        it["measuredBy"] = "oshiste_sns_measure"
        n += 1
    return n


def _strip_volatile(obj):
    o = copy.deepcopy(obj)
    if isinstance(o, dict):
        o.pop("generatedAt", None)
    return o


def rebuild_totals(repo_root: str = BASE, *, write: bool = True, skip_counts_guard: bool = False) -> dict:
    """data/sns_sources 스냅샷 + cache → idol_sns_totals.json 재빌드. counts 가 달라지면 쓰지 않는다."""
    repo_root = os.path.abspath(repo_root)
    scripts_dir = os.path.join(repo_root, "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import build_sns_totals as bst  # noqa: E402

    cache = load_json(os.path.join(repo_root, "data", "team_profiles_state", "sns_measure", "cache.json"), None)
    out_path = os.path.join(repo_root, "data", "idol_sns_totals.json")
    report_path = os.path.join(repo_root, "data", "sns_totals_report.json")
    result = {"changed": False, "applied": {"youtube": 0, "tiktok": 0}, "stats": {"url_changed": 0, "channel_changed": 0, "ratio_jump": 0}}
    if not cache:
        result["skipped"] = "no_cache"
        return result
    src = os.path.join(repo_root, "data", "sns_sources")
    need = [SNAPSHOT_FILES["yt"], SNAPSHOT_FILES["yt_batch2"], SNAPSHOT_FILES["ig"],
            SNAPSHOT_FILES["tt"], SNAPSHOT_FILES["tt_batch2"], SNAPSHOT_FILES["yt_newsns"]] + SNAPSHOT_FILES["yt_aimi"] \
        + SNAPSHOT_FILES["yt_solo"] + SNAPSHOT_FILES["tt_solo"]
    if not all(os.path.exists(os.path.join(src, n)) for n in need):
        result["skipped"] = "no_sources"
        return result

    yt_doc = load_json(os.path.join(src, SNAPSHOT_FILES["yt"]))
    yt_batch2_doc = load_json(os.path.join(src, SNAPSHOT_FILES["yt_batch2"]))
    yt_aimi_docs = [load_json(os.path.join(src, n)) for n in SNAPSHOT_FILES["yt_aimi"]]
    yt_newsns_docs = [load_json(os.path.join(src, n)) for n in [SNAPSHOT_FILES["yt_newsns"]]]
    yt_solo_docs = [load_json(os.path.join(src, n)) for n in SNAPSHOT_FILES["yt_solo"]]
    tt_solo_docs = [load_json(os.path.join(src, n)) for n in SNAPSHOT_FILES["tt_solo"]]
    ig_doc = load_json(os.path.join(src, SNAPSHOT_FILES["ig"]))
    tt_doc = load_json(os.path.join(src, SNAPSHOT_FILES["tt"]))
    tt_batch2_doc = load_json(os.path.join(src, SNAPSHOT_FILES["tt_batch2"]))

    yt_doc = copy.deepcopy(yt_doc)
    tt_doc = copy.deepcopy(tt_doc)
    yt_aimi_docs = copy.deepcopy(yt_aimi_docs)
    yt_newsns_docs = copy.deepcopy(yt_newsns_docs)
    yt_solo_docs = copy.deepcopy(yt_solo_docs)
    tt_solo_docs = copy.deepcopy(tt_solo_docs)
    yt_batch2_doc = copy.deepcopy(yt_batch2_doc)
    tt_batch2_doc = copy.deepcopy(tt_batch2_doc)

    # base doc 에 없는 팀(배치2·아이미 문서에서 더해진 팀)은 그 문서 안에서 갱신한다.
    stats = result["stats"]
    yt_cache, tt_cache = cache.get("youtube") or {}, cache.get("tiktok") or {}
    yt_applied = _apply_youtube_overlay(yt_doc.get("items") or [], yt_cache, stats)
    rest_yt = [it for it in (yt_doc.get("items") or []) if isinstance(it, dict) and it.get("team")]
    rest_names = {it["team"] for it in rest_yt}
    for doc in [yt_batch2_doc] + yt_aimi_docs + yt_newsns_docs:
        items = doc.get("items") if isinstance(doc, dict) else None
        if isinstance(items, list):
            extra = [it for it in items if isinstance(it, dict) and it.get("team") and it["team"] not in rest_names]
            yt_applied += _apply_youtube_overlay(extra, {k: v for k, v in yt_cache.items() if v.get("team") not in rest_names}, stats)
    # 2027-01-01 솔로 복구 배치 — 이 배치의 팀은 base 스냅샷에 없으므로 자기 문서 안에서 cache 를 덮어씌운다.
    for doc in yt_solo_docs:
        items = doc.get("items") if isinstance(doc, dict) else None
        if isinstance(items, list):
            yt_applied += _apply_youtube_overlay(items, yt_cache, stats)
    tt_applied = _apply_tiktok_overlay(tt_doc.get("results") or [], tt_cache, stats)
    tt_names = {it["team"] for it in (tt_doc.get("results") or []) if isinstance(it, dict) and it.get("team")}
    for doc in (tt_batch2_doc,):
        items = doc.get("results") if isinstance(doc, dict) else None
        if isinstance(items, list):
            extra = [it for it in items if isinstance(it, dict) and it.get("team") and it["team"] not in tt_names]
            tt_applied += _apply_tiktok_overlay(extra, {k: v for k, v in tt_cache.items() if v.get("team") not in tt_names}, stats)
    for doc in tt_solo_docs:
        items = doc.get("results") if isinstance(doc, dict) else None
        if isinstance(items, list):
            tt_applied += _apply_tiktok_overlay(items, tt_cache, stats)
    result["applied"] = {"youtube": yt_applied, "tiktok": tt_applied}

    members_doc = load_json(os.path.join(repo_root, "data", "idol_member_followers.json"), {})
    profiles_doc = load_json(os.path.join(repo_root, "data", "idol_team_profiles.json"), {"teams": []})
    tt_targets_path = os.path.join(repo_root, "data", "targets", "tiktok_targets.csv")
    tt_targets = bst._read_targets_csv(tt_targets_path) if os.path.exists(tt_targets_path) else None
    source_files = {
        "youtube": SNAPSHOT_FILES["yt"], "youtube_batch2": SNAPSHOT_FILES["yt_batch2"],
        "youtube_aimi": SNAPSHOT_FILES["yt_aimi"][-1], "youtube_aimi_files": list(SNAPSHOT_FILES["yt_aimi"]),
        "youtube_newsns": SNAPSHOT_FILES["yt_newsns"], "youtube_newsns_files": [SNAPSHOT_FILES["yt_newsns"]],
        "youtube_solo": SNAPSHOT_FILES["yt_solo"][-1], "youtube_solo_files": list(SNAPSHOT_FILES["yt_solo"]),
        "instagram": SNAPSHOT_FILES["ig"], "tiktok": SNAPSHOT_FILES["tt"], "tiktok_batch2": SNAPSHOT_FILES["tt_batch2"],
        "tiktok_solo": SNAPSHOT_FILES["tt_solo"][-1], "tiktok_solo_files": list(SNAPSHOT_FILES["tt_solo"]),
    }
    doc, report = bst.build(yt_doc, ig_doc, tt_doc, members_doc, profiles_doc, source_files=source_files,
                            tt_targets=tt_targets, tt_batch2_doc=tt_batch2_doc, yt_batch2_doc=yt_batch2_doc,
                            yt_aimi_docs=yt_aimi_docs, yt_newsns_docs=yt_newsns_docs,
                            yt_solo_docs=yt_solo_docs, tt_solo_docs=tt_solo_docs)

    old = load_json(out_path, {}) or {}
    oc, nc = old.get("counts") or {}, doc.get("counts") or {}
    for k in ("teams", "x", "youtube", "instagram", "tiktok"):
        if oc.get(k) != nc.get(k):
            if skip_counts_guard:
                result.setdefault("countsChanged", {})[k] = [oc.get(k), nc.get(k)]
                continue
            result["skipped"] = "counts_drift:%s:%s->%s" % (k, oc.get(k), nc.get(k))
            return result

    # 실측 시각 메타(값이 갱신된 경우에만)
    if yt_applied:
        doc.setdefault("sources", {}).setdefault("youtube", {})["measured"] = {
            "by": "oshiste_sns_measure", "teams": yt_applied,
            "checkedAt": max((c.get("checkedAt") or "" for c in yt_cache.values()), default="")}
        report["youtube"]["measured"] = doc["sources"]["youtube"]["measured"]
    if tt_applied:
        doc.setdefault("sources", {}).setdefault("tiktok", {})["measured"] = {
            "by": "oshiste_sns_measure", "teams": tt_applied,
            "checkedAt": max((c.get("checkedAt") or "" for c in tt_cache.values()), default="")}
        report["tiktok"]["measured"] = doc["sources"]["tiktok"]["measured"]

    new_text = json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"
    new_rep_text = json.dumps(report, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    old_cmp = _strip_volatile(old)
    new_cmp = _strip_volatile(doc)
    old_rep = _strip_volatile(load_json(report_path, {}) or {})
    new_rep = _strip_volatile(report)
    if old_cmp == new_cmp and old_rep == new_rep:
        result["changed"] = False
        result["wouldChange"] = False
        return result
    result["wouldChange"] = True
    if write:
        result["changed"] = _write_if_changed(out_path, new_text)
        _write_if_changed(report_path, new_rep_text)
    result["counts"] = nc
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 YouTube·TikTok 팔로워 실측 자동 갱신 · SNS 합계 리빌드")
    ap.add_argument("--measure", action="store_true", help="공개 HTML 로 팔로워 재실측(cache.json 갱신)")
    ap.add_argument("--budget", type=float, default=480.0, help="실측 시간 예산(초)")
    ap.add_argument("--rebuild", action="store_true", help="cache 를 반영해 idol_sns_totals.json 재빌드")
    ap.add_argument("--dry-run", action="store_true", help="rebuild 를 쓰지 않고 결과만")
    args = ap.parse_args(argv)
    if args.measure:
        rep = measure(BASE, budget_s=args.budget)
        print(json.dumps(rep, ensure_ascii=False))
    if args.rebuild:
        res = rebuild_totals(BASE, write=not args.dry_run)
        print(json.dumps(res, ensure_ascii=False)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
