#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 팀 공식 SNS 취합 시트 → `data/team_social.json` + 프로필·MV 병합 (크레딧 0, 재실행 가능).

원천
----
Google Sheet `오시스테 팀 소셜 취합 (X · Instagram · YouTube MV)` 의 3개 탭:
  - `X (유키)`           → 새 X URL (여기에 입력)  · 기존 X 링크 (참고)       · 메모
  - `Instagram (미유)`   → 새 인스타 URL (여기에 입력) · 기존 인스타 링크 (참고) · 메모
  - `YouTube MV (아이미)` → 새 MV URL (여기에 입력) · 기존 공식 YouTube (참고) · 기존 대표 MV (참고) · 메모

산출
----
1) `data/team_social.json` — teamKey(_norm_name) 기준 통합 목록.
   `{ schema: 1, generatedAt, counts, teams: { teamKey: { name, x, instagram, youtube, mv, sources, updatedAt } } }`
   값 우선순위(새 시트 입력 > 기존 확인값 > 참고 열):
     x / instagram : 새 URL(검증 통과) → 프로필 links → 참고 열
     youtube       : 프로필 links.youtube → 참고 열(기존 공식 YouTube)
     mv            : 새 MV URL(검증 통과) → team_videos.json → 참고 열(기존 대표 MV)
   기존 확인값(프로필 links·team_videos)과 실제로 다른 새 URL 이 들어오면 덮어쓰지 않고 충돌로 보고한다.
2) `data/idol_team_profiles.json` — 빈 `links.x` / `links.instagram` 만 검증 통과한 새 공식 URL 로 보강.
   (기존 확인값은 절대 덮어쓰지 않는다. 파일의 1팀 1줄 서식을 그대로 유지해 쓴다.)
3) `data/team_videos.json` — 아이미가 입력한 `mv` URL 중 **YouTube oEmbed HTTP 200 검증 통과 건만**
   새 teamKey 로 추가한다(이미 영상이 있는 팀은 건드리지 않는다).

제외·검증 규칙
--------------
- 정규 URL 검증: X → `https://x.com/<handle>` (x.com / twitter.com) · Instagram →
  `https://www.instagram.com/<handle>/` · YouTube MV → `https://www.youtube.com/watch?v=<id>`
  (youtube.com/watch?v= 또는 youtu.be/). 형식이 아니면 건너뛴다.
- 메모에 `미확인` · `비아이돌` · `합동` · `비공식` · `팬` 이 있으면 새 URL 도 자동 제외(건너뜀).
- 같은 teamKey 행이 서로 다른 새 URL 을 가리키면 둘 다 보류(충돌 보고).
- teamKey 는 앱(sync_idol_stay.py·collect_team_videos.py)과 같은 `_norm_name` 규칙.

반자동 반복 운영
----------------
1. 유키·미유·아이미가 시트의 자기 탭에 새 URL 을 채운다(검증·메모 규칙은 시트 안내 탭).
2. 아래 한 줄로 시트를 읽어 병합한다(로컬: gog CLI, 크레딧 0):
     python3 scripts/merge_team_social.py --fetch-gog
   이미 내려받은 시트 값(JSON)이 있으면 `--sheet-dir <디렉터리>`(x.json·ig.json·mv.json)로도 읽는다.
3. `python3 scripts/merge_team_social.py --export-missing missing/team_social_missing` 로
   X/IG/MV 가 비어 있는 팀 목록(JSON·CSV, eventCount 내림차순)을 뽑아 팀에 다시 나눠 줄 수 있다.

사용 예
-------
  python3 scripts/merge_team_social.py --fetch-gog
  python3 scripts/merge_team_social.py --sheet-dir /tmp/team_social_sheet --dry-run
  python3 scripts/merge_team_social.py --export-missing team_social_missing
  python3 scripts/merge_team_social.py --export-missing /tmp/missing --missing-fields x,instagram
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:  # 분류·팀명 판정은 MV 수집기와 같은 규칙을 재사용한다.
    import collect_team_videos as ctv  # noqa: E402
except Exception:  # noqa: BLE001
    ctv = None

JST = dt.timezone(dt.timedelta(hours=9))

DATA_DIR = os.path.join(ROOT, "data")
TEAMS_JSON = os.path.join(DATA_DIR, "idol_teams.json")
PROFILES_JSON = os.path.join(DATA_DIR, "idol_team_profiles.json")
VIDEOS_JSON = os.path.join(DATA_DIR, "team_videos.json")
SOCIAL_JSON = os.path.join(DATA_DIR, "team_social.json")

# 팀 소셜 취합 시트(공개 팀명·공식 SNS 주소만 있는 취합표). 필요하면 TEAM_SOCIAL_SHEET_ID 로 덮는다.
DEFAULT_SHEET_ID = "1iCEkTgh6Etch3yNEcSzz0WLNmJmJWjMSyDkNcpHJlyY"
DEFAULT_MAX_ROW = 5000

TAB_TITLES = {
    "x": "X (유키)",
    "instagram": "Instagram (미유)",
    "mv": "YouTube MV (아이미)",
}
OWNERS = {"x": "유키", "instagram": "미유", "mv": "아이미"}
DEFAULT_FIELDS = ("x", "instagram", "mv")
FIELD_NAMES = ("x", "instagram", "youtube", "mv")

# 메모에 이 단어가 있으면 새 URL 이 있어도 반영하지 않는다(시트 규칙: 공식만, 불확실하면 비워 두고 메모).
EXCLUDE_MEMO_TOKENS = ("미확인", "비아이돌", "합동", "비공식", "팬")

SOURCE_SHEET_NEW = {
    "x": "sheet:X (유키)",
    "instagram": "sheet:Instagram (미유)",
    "mv": "sheet:YouTube MV (아이미)",
}
SOURCE_SHEET_REF = {
    "x": "sheet:기존 X 링크 (참고)",
    "instagram": "sheet:기존 인스타 링크 (참고)",
    "mv": "sheet:기존 대표 MV (참고)",
    "youtube": "sheet:기존 공식 YouTube (참고)",
}
SOURCE_PROFILE = "profile:idol_team_profiles"
SOURCE_VIDEOS = "team_videos"

SOCIAL_NOTE = (
    "오시스테 팀 공식 SNS 통합 목록. 원천: Google Sheet '오시스테 팀 소셜 취합' "
    "(X (유키) · Instagram (미유) · YouTube MV (아이미)) + data/idol_team_profiles.json + "
    "data/team_videos.json. teamKey = 앱과 같은 _norm_name 규칙. 새 시트 URL 은 정규 URL 검증을 "
    "통과한 것만, 메모에 미확인·비아이돌·합동·비공식·팬 이 있으면 제외. 기존 확인값은 덮어쓰지 않는다. "
    "scripts/merge_team_social.py 가 생성한다."
)

UA = "Mozilla/5.0 (compatible; oshiste-team-social-sync/1.0; +https://oshiste.com/)"

# --------------------------------------------------------------------------- 공통


def _norm_name(text) -> str:
    """sync_idol_stay.py·collect_team_videos.py 와 동일한 팀키 규칙(NFKC 소문자, 문자·숫자만)."""
    s = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def now_iso() -> str:
    return dt.datetime.now(JST).replace(microsecond=0).isoformat()


def _text(value) -> str:
    return str(value).strip() if value is not None else ""


def memo_excluded(memo) -> bool:
    """메모에 제외 키워드(미확인·비아이돌·합동·비공식·팬)가 있으면 True."""
    m = _norm_memo(memo)
    return any(tok in m for tok in EXCLUDE_MEMO_TOKENS)


def _norm_memo(memo) -> str:
    return unicodedata.normalize("NFKC", _text(memo))


# --------------------------------------------------------------------------- URL 검증·정규화

_X_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com", "mobile.x.com"}
_X_RESERVED = {"i", "home", "search", "intent", "share", "hashtag", "settings", "messages", "explore",
               "login", "signup", "notifications", "account", "tos", "privacy", "download", "jobs"}
_IG_HOSTS = {"instagram.com", "www.instagram.com", "m.instagram.com"}
_IG_RESERVED = {"p", "reel", "reels", "explore", "stories", "tv", "direct", "accounts", "developer",
                "legal", "about", "privacy", "terms", "api", "graphql", "emails", "session", "challenge"}
_YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
_YT_VOD_HOSTS = {"youtu.be", "www.youtu.be"}
_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YT_CHANNEL_PATH_RE = re.compile(r"^/(?:@[^/?#]+|channel/UC[A-Za-z0-9_-]{22}|c/[^/?#]+|user/[^/?#]+)/?$")


def _split_url(raw):
    u = _text(raw)
    if not u:
        return None
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u.lstrip("/")
    try:
        p = urllib.parse.urlsplit(u)
    except ValueError:
        return None
    if p.scheme.lower() not in ("http", "https"):
        return None
    return p


def norm_x_url(raw) -> str | None:
    """X URL → `https://x.com/<handle>` (정규). twitter.com·mobile·쿼리·끝슬래시 정리. 아니면 None."""
    p = _split_url(raw)
    if not p or p.netloc.lower() not in _X_HOSTS:
        return None
    seg = [s for s in p.path.split("/") if s]
    if len(seg) != 1:
        return None
    handle = urllib.parse.unquote(seg[0]).lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", handle):
        return None
    if handle.lower() in _X_RESERVED:
        return None
    return "https://x.com/" + handle


def norm_instagram_url(raw) -> str | None:
    """Instagram URL → `https://www.instagram.com/<handle>/` (정규). 아니면 None."""
    p = _split_url(raw)
    if not p or p.netloc.lower() not in _IG_HOSTS:
        return None
    seg = [s for s in p.path.split("/") if s]
    if len(seg) != 1:
        return None
    handle = urllib.parse.unquote(seg[0])
    if not re.fullmatch(r"[A-Za-z0-9_.]{1,30}", handle) or handle in (".", ".."):
        return None
    if handle.lower() in _IG_RESERVED:
        return None
    return "https://www.instagram.com/" + handle + "/"


def mv_video_id(raw) -> str | None:
    """YouTube MV URL(watch?v= 또는 youtu.be/) → 11자리 영상 ID. 아니면 None(Shorts 등 거부)."""
    p = _split_url(raw)
    if not p:
        return None
    host = p.netloc.lower()
    if host in _YT_HOSTS:
        if p.path.rstrip("/") != "/watch":
            return None
        q = urllib.parse.parse_qs(p.query)
        v = (q.get("v") or [""])[0].strip()
    elif host in _YT_VOD_HOSTS:
        seg = [s for s in p.path.split("/") if s]
        v = seg[0] if len(seg) == 1 else ""
    else:
        return None
    v = urllib.parse.unquote(v)
    return v if _YT_ID_RE.fullmatch(v or "") else None


def norm_mv_url(raw) -> str | None:
    vid = mv_video_id(raw)
    return ("https://www.youtube.com/watch?v=" + vid) if vid else None


def norm_youtube_channel(raw) -> str | None:
    """공식 YouTube 채널 URL(/@handle·/channel/UC…·/c/…·/user/…) → 정규형. 아니면 None."""
    p = _split_url(raw)
    if not p or p.netloc.lower() not in _YT_HOSTS:
        return None
    path = p.path.rstrip("/")
    if not _YT_CHANNEL_PATH_RE.fullmatch(path):
        return None
    return "https://www.youtube.com" + path


VALIDATORS = {
    "x": norm_x_url,
    "instagram": norm_instagram_url,
    "mv": norm_mv_url,
}


def same_canonical_url(field: str, a: str, b: str) -> bool:
    """같은 계정·같은 영상을 가리키는지. X·Instagram 핸들은 대소문자 구분 없음(대소문자만 다른 값은 충돌 아님)."""
    if not a or not b:
        return False
    if field in ("x", "instagram"):
        return a.lower() == b.lower()
    return a == b


# --------------------------------------------------------------------------- 시트 값 읽기·파싱


def _strip_markers(raw: str) -> str:
    """gog 출력에 붙는 외부 콘텐츠 마커(헤더/푸터)를 떼고 JSON 본문만 남긴다."""
    s = (raw or "").strip()
    s = re.sub(r"^<<<EXTERNAL_UNTRUSTED_CONTENT[^>]*>>>\s*", "", s)
    s = re.sub(r"\s*<<<END_EXTERNAL_UNTRUSTED_CONTENT[^>]*>>>\s*$", "", s)
    if "Source: gog\n---\n" in s:
        s = s.split("Source: gog\n---\n", 1)[1].lstrip()
    return s.strip()


def _find_saved_file(saved_to: str, base_dirs=None) -> str | None:
    """gog 가 큰 결과를 저장한 경로(data.saved_to, 워크스페이스 상대경로)를 찾는다."""
    if not saved_to:
        return None
    if os.path.isabs(saved_to) and os.path.exists(saved_to):
        return saved_to
    cands = [os.path.join(os.getcwd(), saved_to), os.path.join(ROOT, saved_to)]
    for base in base_dirs or []:
        if base:
            cands.append(os.path.join(base, saved_to))
    cur = os.getcwd()
    for _ in range(6):
        cands.append(os.path.join(cur, saved_to))
        nxt = os.path.dirname(cur)
        if nxt == cur:
            break
        cur = nxt
    for c in cands:
        if os.path.exists(c):
            return c
    return None


def _values_from_envelope(obj, base_dirs=None):
    """gog envelope(또는 저장 파일) → values 2D 배열. values 가 omitted 면 saved_to 파일을 이어 읽는다."""
    if isinstance(obj, list):
        return obj
    if not isinstance(obj, dict):
        raise ValueError("unexpected sheet json")
    data = obj.get("data") if isinstance(obj.get("data"), dict) else obj
    values = data.get("values")
    if isinstance(values, list):
        return values
    if isinstance(values, dict) and data.get("saved_to"):
        path = _find_saved_file(str(data["saved_to"]), base_dirs)
        if not path:
            raise FileNotFoundError("saved_to not found: %s" % data["saved_to"])
        with open(path, encoding="utf-8") as fh:
            inner = json.loads(_strip_markers(fh.read()))
        return _values_from_envelope(inner, base_dirs + [os.path.dirname(path)])
    raise ValueError("sheet json has no values")


def load_values_file(path: str):
    """로컬 파일(값 배열 또는 gog envelope) → values 2D 배열."""
    with open(path, encoding="utf-8") as fh:
        obj = json.loads(_strip_markers(fh.read()))
    return _values_from_envelope(obj, [os.path.dirname(os.path.abspath(path))])


def fetch_tab_with_gog(sheet_id: str, tab_title: str, gog_bin: str = "gog",
                       max_row: int = DEFAULT_MAX_ROW, timeout: int = 180):
    """`gog --readonly sheets get` 로 탭 값(2D 배열)을 읽는다."""
    rng = "'%s'!A1:Z%d" % (tab_title, max_row)
    cmd = [gog_bin, "--readonly", "sheets", "get", sheet_id, rng]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    out = _strip_markers(proc.stdout or "")
    if proc.returncode != 0 or not out:
        raise RuntimeError("gog failed (%s): %s" % (proc.returncode, (proc.stderr or "")[:300]))
    obj = json.loads(out)
    if isinstance(obj, dict) and obj.get("ok") is False:
        raise RuntimeError("gog error: %s" % (obj.get("message") or "")[:300])
    return _values_from_envelope(obj, [os.getcwd()])


def detect_columns(header, kind: str) -> dict:
    """헤더 행에서 열 위치를 찾는다(열 순서가 바뀌어도 견딘다)."""
    heads = [_text(c) for c in (header or [])]
    lows = [h.lower() for h in heads]

    def find(pred):
        for i, (h, l) in enumerate(zip(heads, lows)):
            if pred(h, l):
                return i
        return None

    cols = {
        "name": find(lambda h, l: "팀명" in h),
        "teamKey": find(lambda h, l: "teamkey" in l),
        "new": find(lambda h, l: "새" in h and "url" in l),
        "memo": find(lambda h, l: "메모" in h),
    }
    if kind == "mv":
        cols["refYoutube"] = find(lambda h, l: "기존" in h and "youtube" in l)
        cols["refMv"] = find(lambda h, l: "기존" in h and "mv" in l)
    else:
        cols["ref"] = find(lambda h, l: "기존" in h)
    missing = [k for k in ("name", "new") if cols.get(k) is None]
    if missing:
        raise ValueError("sheet header missing columns %s for %s: %r" % (missing, kind, heads[:8]))
    return cols


def _cell(row, idx) -> str:
    if idx is None or not isinstance(row, (list, tuple)) or idx >= len(row):
        return ""
    return _text(row[idx])


def parse_tab(values, kind: str) -> dict:
    """한 탭의 values(2D 배열) → {rows: {teamKey: parsed}, stats: {...}}."""
    if not isinstance(values, list) or not values:
        raise ValueError("empty sheet values for %s" % kind)
    cols = detect_columns(values[0], kind)
    validator = VALIDATORS[kind]
    rows: dict[str, dict] = {}
    stats = Counter()
    conflicts: list[dict] = []
    for raw in values[1:]:
        if not isinstance(raw, (list, tuple)):
            continue
        key = _norm_name(_cell(raw, cols.get("teamKey"))) or _norm_name(_cell(raw, cols.get("name")))
        if not key:
            stats["blankRows"] += 1
            continue
        stats["rows"] += 1
        name = _cell(raw, cols.get("name"))
        memo = _cell(raw, cols.get("memo"))
        new_raw = _cell(raw, cols.get("new"))
        refs = {}
        if kind == "mv":
            yt_raw = _cell(raw, cols.get("refYoutube"))
            mv_ref_raw = _cell(raw, cols.get("refMv"))
            if yt_raw:
                refs["youtube"] = norm_youtube_channel(yt_raw)
            if mv_ref_raw:
                refs["mv"] = norm_mv_url(mv_ref_raw)
        else:
            ref_raw = _cell(raw, cols.get("ref"))
            if ref_raw:
                refs[kind] = validator(ref_raw)

        rec = {"teamKey": key, "name": name, "new": None, "newRaw": new_raw, "memo": memo,
               "refs": refs, "excluded": False, "invalid": None}
        if new_raw:
            stats["filled"] += 1
            if memo_excluded(memo):
                rec["excluded"] = True
                stats["excluded"] += 1
            else:
                url = validator(new_raw)
                if url:
                    rec["new"] = url
                    stats["valid"] += 1
                else:
                    rec["invalid"] = new_raw
                    stats["invalid"] += 1

        prev = rows.get(key)
        if prev is None:
            rows[key] = rec
            continue
        stats["duplicateRows"] += 1
        # 중복 행: 서로 다른 새 URL 이면 둘 다 보류(추측 금지), 아니면 있는 값을 합친다.
        if prev["new"] and rec["new"] and prev["new"] != rec["new"]:
            conflicts.append({"teamKey": key, "name": name or prev["name"],
                              "kind": kind, "urls": [prev["new"], rec["new"]], "reason": "duplicate_rows"})
            prev["new"] = None
            rec["new"] = None
            stats["duplicateConflicts"] += 1
        elif rec["new"] and not prev["new"]:
            prev["new"] = rec["new"]
            prev["newRaw"] = rec["newRaw"]
            prev["excluded"] = rec["excluded"]
        elif prev["new"] and not rec["new"] and rec["excluded"] and not prev["excluded"]:
            # 한 행에는 URL 이 있고 다른 행 메모에 제외 표시가 있으면 안전하게 보류
            conflicts.append({"teamKey": key, "name": name or prev["name"], "kind": kind,
                              "urls": [prev["new"]], "reason": "duplicate_row_excluded_memo"})
            prev["new"] = None
        for k, v in (rec.get("refs") or {}).items():
            if v and not (prev.get("refs") or {}).get(k):
                prev.setdefault("refs", {})[k] = v
        if rec.get("memo") and not prev.get("memo"):
            prev["memo"] = rec["memo"]
        rows[key] = prev
    return {"kind": kind, "tab": TAB_TITLES.get(kind, kind), "rows": rows,
            "stats": dict(stats), "conflicts": conflicts}


# --------------------------------------------------------------------------- oEmbed 검증


class FetchError(Exception):
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


def http_get_json(url: str, timeout: int = 25, retries: int = 2):
    """순차 GET JSON. 429/5xx 는 잠깐 쉬고 재시도. (status, dict) 반환."""
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode("utf-8", "replace")
                return r.status, json.loads(body)
        except urllib.error.HTTPError as e:  # 404 등은 그대로 반환
            last = FetchError("http %s" % e.code, e.code)
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(4 + attempt * 6)
                continue
            return e.code, {"error": "http %s" % e.code}
        except Exception as e:  # noqa: BLE001
            last = FetchError("error %s: %s" % (type(e).__name__, str(e)[:120]))
            time.sleep(2 + attempt * 3)
    if last and last.status:
        return last.status, {"error": str(last)}
    return 0, {"error": str(last) if last else "error"}


def oembed_check(video_id: str) -> tuple[int, dict]:
    """YouTube oEmbed(https://www.youtube.com/oembed) 로 영상 존재·제목·작성자를 검증한다."""
    url = ("https://www.youtube.com/oembed?url="
           + urllib.parse.quote("https://www.youtube.com/watch?v=" + video_id, safe="")
           + "&format=json")
    return http_get_json(url, timeout=25, retries=2)


def _youtube_handle(url: str) -> str | None:
    m = re.search(r"youtube\.com/@([^/?#]+)", url or "")
    return urllib.parse.unquote(m.group(1)).lower() if m else None


# --------------------------------------------------------------------------- 병합


def _load_json(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default


def dump_profiles_doc(doc: dict) -> str:
    """idol_team_profiles.json 의 기존 서식(팀 1개 = 1줄, 2칸 들여쓰기)을 유지해 직렬화한다."""
    out = ["{"]
    keys = list(doc.keys())
    for i, k in enumerate(keys):
        comma = "," if i < len(keys) - 1 else ""
        if k == "teams" and isinstance(doc[k], list):
            out.append('  "teams": [')
            items = doc[k]
            for j, t in enumerate(items):
                out.append("    " + json.dumps(t, ensure_ascii=False) + ("," if j < len(items) - 1 else ""))
            out.append("  ]" + comma)
        else:
            out.append("  " + json.dumps(k, ensure_ascii=False) + ": "
                       + json.dumps(doc[k], ensure_ascii=False) + comma)
    out.append("}")
    return "\n".join(out) + "\n"


def _video_url_of(rec) -> str | None:
    if not isinstance(rec, dict):
        return None
    url = norm_mv_url(rec.get("url"))
    if url:
        return url
    vid = _text(rec.get("videoId"))
    return ("https://www.youtube.com/watch?v=" + vid) if _YT_ID_RE.fullmatch(vid) else None


def merge_social(parsed_tabs: dict, teams_doc: dict, profiles_doc: dict, videos_doc: dict,
                 existing_social: dict | None, now: str) -> dict:
    """시트 3탭 + 프로필 + 영상 → team_social 문서와 충돌·집계."""
    teams_by_key = {}
    for t in (teams_doc or {}).get("teams") or []:
        k = _norm_name(t.get("name"))
        if k:
            teams_by_key[k] = t
    profiles_by_key = {}
    for p in (profiles_doc or {}).get("teams") or []:
        k = _norm_name(p.get("name"))
        if k:
            profiles_by_key[k] = p
    videos_by_key = {}
    for v in (videos_doc or {}).get("teams") or []:
        k = _text(v.get("teamKey")) or _norm_name(v.get("name"))
        if k and k not in videos_by_key:
            videos_by_key[k] = v
    old_teams = ((existing_social or {}).get("teams") or {}) if isinstance(existing_social, dict) else {}

    keys = set()
    for kind in ("x", "instagram", "mv"):
        keys.update((parsed_tabs.get(kind) or {}).get("rows", {}).keys())
    keys.update(profiles_by_key.keys())
    keys.update(videos_by_key.keys())
    keys.update(old_teams.keys())

    x_tab = (parsed_tabs.get("x") or {}).get("rows", {})
    ig_tab = (parsed_tabs.get("instagram") or {}).get("rows", {})
    mv_tab = (parsed_tabs.get("mv") or {}).get("rows", {})

    conflicts: list[dict] = []
    teams_out: dict[str, dict] = {}
    for key in sorted(keys):
        team = teams_by_key.get(key) or {}
        profile = profiles_by_key.get(key) or {}
        links = profile.get("links") if isinstance(profile.get("links"), dict) else {}
        video = videos_by_key.get(key)
        x_rec = x_tab.get(key) or {}
        ig_rec = ig_tab.get(key) or {}
        mv_rec = mv_tab.get(key) or {}

        name = (_text(team.get("name")) or _text(x_rec.get("name")) or _text(ig_rec.get("name"))
                or _text(mv_rec.get("name")) or _text(profile.get("name")) or _text((video or {}).get("name"))
                or _text((old_teams.get(key) or {}).get("name")) or key)

        values = {"x": "", "instagram": "", "youtube": "", "mv": ""}
        sources = {}

        # X · Instagram: 새 시트 URL → 프로필 기존값 → 참고 열. 기존 확인값과 다르면 기존값 유지 + 충돌 보고.
        for field, rec in (("x", x_rec), ("instagram", ig_rec)):
            validator = VALIDATORS[field]
            pval = validator(links.get(field)) if links.get(field) else None
            new = rec.get("new")
            ref = (rec.get("refs") or {}).get(field)
            if new and pval and not same_canonical_url(field, new, pval):
                conflicts.append({"teamKey": key, "name": name, "kind": field,
                                  "sheetNew": new, "existing": pval, "reason": "kept_existing"})
                values[field], sources[field] = pval, SOURCE_PROFILE
            elif new:
                values[field], sources[field] = new, SOURCE_SHEET_NEW[field]
            elif pval:
                values[field], sources[field] = pval, SOURCE_PROFILE
            elif ref:
                values[field], sources[field] = ref, SOURCE_SHEET_REF[field]

        # YouTube 공식 채널: 프로필 links.youtube → 참고 열.
        py = norm_youtube_channel(links.get("youtube")) if links.get("youtube") else None
        ref_yt = (mv_rec.get("refs") or {}).get("youtube")
        if py:
            values["youtube"], sources["youtube"] = py, SOURCE_PROFILE
        elif ref_yt:
            values["youtube"], sources["youtube"] = ref_yt, SOURCE_SHEET_REF["youtube"]

        # MV: 새 시트 MV → team_videos 기존값 → 참고 열. 기존 영상과 다르면 기존값 유지 + 충돌 보고.
        tv = _video_url_of(video)
        new_mv = mv_rec.get("new")
        ref_mv = (mv_rec.get("refs") or {}).get("mv")
        if new_mv and tv and not same_canonical_url("mv", new_mv, tv):
            conflicts.append({"teamKey": key, "name": name, "kind": "mv",
                              "sheetNew": new_mv, "existing": tv, "reason": "kept_existing"})
            values["mv"], sources["mv"] = tv, SOURCE_VIDEOS
        elif new_mv:
            values["mv"], sources["mv"] = new_mv, SOURCE_SHEET_NEW["mv"]
        elif tv:
            values["mv"], sources["mv"] = tv, SOURCE_VIDEOS
        elif ref_mv:
            values["mv"], sources["mv"] = ref_mv, SOURCE_SHEET_REF["mv"]

        if not any(values.values()):
            continue
        old = old_teams.get(key) if isinstance(old_teams.get(key), dict) else None
        unchanged = old is not None and all(_text(old.get(f)) == values[f] for f in FIELD_NAMES)
        updated_at = _text(old.get("updatedAt")) if (unchanged and old) else now
        if not updated_at:
            updated_at = now
        teams_out[key] = {
            "name": name,
            "x": values["x"],
            "instagram": values["instagram"],
            "youtube": values["youtube"],
            "mv": values["mv"],
            "sources": sources,
            "updatedAt": updated_at,
        }

    counts = {
        "teams": len(teams_out),
        "x": sum(1 for t in teams_out.values() if t["x"]),
        "instagram": sum(1 for t in teams_out.values() if t["instagram"]),
        "youtube": sum(1 for t in teams_out.values() if t["youtube"]),
        "mv": sum(1 for t in teams_out.values() if t["mv"]),
    }
    doc = {
        "schema": 1,
        "generatedAt": now,
        "note": SOCIAL_NOTE,
        "counts": counts,
        "teams": teams_out,
    }
    return {"doc": doc, "counts": counts, "conflicts": conflicts}


def augment_profiles(profiles_doc: dict, parsed_tabs: dict, now: str) -> dict:
    """프로필의 빈 links.x / links.instagram 만 새 시트 URL(검증 통과)로 채운다. 기존 값은 불변."""
    by_key = {}
    for p in profiles_doc.get("teams") or []:
        k = _norm_name(p.get("name"))
        if k:
            by_key[k] = p
    filled = {"x": [], "instagram": []}
    kept = {"x": 0, "instagram": 0}
    conflicts = []
    for field in ("x", "instagram"):
        rows = ((parsed_tabs.get(field) or {}).get("rows") or {})
        for key, rec in rows.items():
            new = rec.get("new")
            if not new:
                continue
            prof = by_key.get(key)
            if prof is None:
                continue
            links = prof.get("links")
            if not isinstance(links, dict):
                links = {}
                prof["links"] = links
            existing_raw = _text(links.get(field))
            if existing_raw:
                kept[field] += 1
                existing = VALIDATORS[field](existing_raw)
                if existing and not same_canonical_url(field, existing, new):
                    conflicts.append({"teamKey": key, "name": prof.get("name"), "kind": field,
                                      "sheetNew": new, "existing": existing_raw, "reason": "kept_existing"})
                continue
            links[field] = new
            filled[field].append({"teamKey": key, "name": prof.get("name"), "url": new})
    return {"filled": filled, "keptExisting": kept, "conflicts": conflicts,
            "filledCounts": {k: len(v) for k, v in filled.items()}}


def sync_idol_team_links(teams_doc: dict, profiles_doc: dict) -> int:
    """프로필 links 와 idol_teams.json 레코드 links 를 같은 규칙(build_teams_doc)으로 맞춘다.

    idol_teams.json 은 CI(sync_idol_stay)가 프로필에서 다시 만들지만, 병합 직후 단위 테스트
    (idol_teams.json 의 링크 보유 팀 수 == 프로필 링크 팀 수)가 바로 통과하도록 여기서도 맞춰 둔다.
    프로필 레코드가 있는 팀만, links 필드만 갱신한다(다른 필드는 건드리지 않는다).
    """
    by_key = {_norm_name(p.get("name")): p for p in profiles_doc.get("teams") or []}
    updated = 0
    for t in teams_doc.get("teams") or []:
        k = _norm_name(t.get("name"))
        prof = by_key.get(k)
        if prof is None:
            continue
        links = prof.get("links") if isinstance(prof.get("links"), dict) else {}
        want = {kk: v.strip() for kk, v in links.items()
                if isinstance(v, str) and v.strip().startswith(("https://", "http://"))}
        cur = t.get("links") if isinstance(t.get("links"), dict) else {}
        if cur == want:
            continue
        if want:
            t["links"] = want
        else:
            t.pop("links", None)
        updated += 1
    return updated


def _valid_video_record(rec) -> bool:
    return (isinstance(rec, dict) and rec.get("verified") is True and rec.get("oembedHttp") == 200
            and rec.get("videoKind") in getattr(ctv, "RANK", {"official_mv": 1})
            and bool(rec.get("teamKey")) and bool(rec.get("name"))
            and re.fullmatch(r"[A-Za-z0-9_-]{6,20}", str(rec.get("videoId") or "")) is not None)


def build_video_record(key: str, name: str, mv_url: str, memo: str, oembed: dict,
                       profile: dict | None, now: str) -> dict:
    """oEmbed 200 응답으로 team_videos.json 레코드를 만든다."""
    vid = mv_video_id(mv_url)
    title = _text(oembed.get("title"))
    author = _text(oembed.get("author_name"))
    author_url = _text(oembed.get("author_url"))
    if ctv is not None:
        kind = ctv.classify(title) or "official_mv"
        aliases = [str(a).strip() for a in ((profile or {}).get("aliases") or []) if str(a).strip()]
        has_name = bool(ctv.title_has_team(name, title, aliases))
    else:  # noqa: SIM108 - collect_team_videos import 실패 시 최소 폴백
        kind = "official_mv"
        has_name = _norm_name(name) in _norm_name(title)
    links = (profile or {}).get("links") if isinstance((profile or {}).get("links"), dict) else {}
    py = norm_youtube_channel(links.get("youtube")) if links.get("youtube") else None
    channel_match = None
    if py:
        ph = _youtube_handle(py)
        ah = _youtube_handle(author_url)
        if ph and ah:
            channel_match = (ph == ah)
    return {
        "teamKey": key,
        "name": name,
        "videoId": vid,
        "url": "https://www.youtube.com/watch?v=" + vid,
        "embedUrl": "https://www.youtube.com/embed/" + vid,
        "title": title,
        "author": author,
        "verified": True,
        "verifiedAt": now,
        "videoKind": kind,
        "authorUrl": author_url,
        "channelId": None,
        "oembedHttp": 200,
        "titleMatch": None,
        "channelMatch": channel_match,
        "titleHasTeamName": has_name,
        "officialChannelSource": "team_social sheet:YouTube MV (아이미)",
        "evidence": _text(memo) or None,
    }


def merge_videos(videos_doc: dict, parsed_mv: dict, teams_doc: dict, profiles_doc: dict,
                 now: str, oembed_fn=None, sleep_s: float = 0.3, do_oembed: bool = True) -> dict:
    """새 MV URL 을 oEmbed 200 검증 후 team_videos.json 에 추가(기존 팀·기존 레코드 불변)."""
    oembed_fn = oembed_fn or oembed_check
    doc = videos_doc if isinstance(videos_doc, dict) else {"schema": 1, "count": 0, "teams": []}
    existing = list(doc.get("teams") or [])
    index = {v.get("teamKey"): i for i, v in enumerate(existing) if isinstance(v, dict)}
    teams_by_key = {}
    for t in (teams_doc or {}).get("teams") or []:
        k = _norm_name(t.get("name"))
        if k:
            teams_by_key[k] = t
    profiles_by_key = {}
    for p in (profiles_doc or {}).get("teams") or []:
        k = _norm_name(p.get("name"))
        if k:
            profiles_by_key[k] = p

    rows = (parsed_mv or {}).get("rows") or {}
    stats = {"candidates": 0, "alreadyPresent": 0, "oembedVerified": 0, "oembedExcluded": 0,
             "skippedUnknownTeam": 0, "added": 0, "excluded": [], "addedTeams": []}
    new_records = []
    for key, rec in rows.items():
        url = rec.get("new")
        if not url:
            continue
        stats["candidates"] += 1
        if key in index:
            stats["alreadyPresent"] += 1
            continue
        team = teams_by_key.get(key)
        profile = profiles_by_key.get(key)
        if team is None and profile is None:
            stats["skippedUnknownTeam"] += 1
            stats["excluded"].append({"teamKey": key, "name": rec.get("name"), "url": url,
                                      "http": None, "reason": "unknown_team"})
            continue
        name = _text((team or {}).get("name")) or _text((profile or {}).get("name")) or _text(rec.get("name")) or key
        if not do_oembed:
            stats["oembedVerified"] += 0  # dry-run: 검증은 하지 않음
            continue
        vid = mv_video_id(url)
        http, data = oembed_fn(vid)
        if sleep_s:
            time.sleep(sleep_s)
        if http != 200 or not isinstance(data, dict) or not _text(data.get("title")):
            stats["oembedExcluded"] += 1
            stats["excluded"].append({"teamKey": key, "name": name, "url": url, "http": http,
                                      "reason": "oembed_failed"})
            continue
        record = build_video_record(key, name, url, rec.get("memo") or "", data, profile, now)
        if not _valid_video_record(record):
            stats["oembedExcluded"] += 1
            stats["excluded"].append({"teamKey": key, "name": name, "url": url, "http": http,
                                      "reason": "invalid_record"})
            continue
        new_records.append(record)
        index[key] = len(existing) + len(new_records) - 1
        stats["oembedVerified"] += 1
        stats["addedTeams"].append({"teamKey": key, "name": name, "videoId": vid,
                                    "videoKind": record["videoKind"], "title": record["title"],
                                    "author": record["author"]})

    changed = False
    if new_records and do_oembed:
        doc["teams"] = existing + new_records
        doc["count"] = len(doc["teams"])
        doc["generatedAt"] = now
        changed = True
        stats["added"] = len(new_records)
    return {"doc": doc, "changed": changed, "stats": stats}


# --------------------------------------------------------------------------- 내보내기: 비어 있는 팀


def collect_missing(teams_doc: dict, social_doc: dict | None, fields=DEFAULT_FIELDS) -> tuple[list[dict], dict]:
    """idol_teams.json 최신 팀 중 team_social.json 에 X/IG/MV 가 비어 있는 팀을 eventCount 내림차순으로."""
    social_teams = ((social_doc or {}).get("teams") or {}) if isinstance(social_doc, dict) else {}
    fields = tuple(fields)
    out = []
    per_field = {f: 0 for f in fields}
    for t in (teams_doc or {}).get("teams") or []:
        key = _norm_name(t.get("name"))
        if not key:
            continue
        entry = social_teams.get(key) if isinstance(social_teams.get(key), dict) else {}
        missing = [f for f in fields if not _text(entry.get(f))]
        if not missing:
            continue
        for f in missing:
            per_field[f] += 1
        rec = {"teamKey": key, "name": _text(t.get("name")), "eventCount": int(t.get("eventCount") or 0),
               "missing": missing}
        for f in FIELD_NAMES:
            rec[f] = _text(entry.get(f))
        out.append(rec)
    out.sort(key=lambda r: (-r["eventCount"], r["name"], r["teamKey"]))
    counts = {"totalTeams": len((teams_doc or {}).get("teams") or []), "missingAny": len(out)}
    for f in fields:
        counts["missing" + "".join(w.capitalize() for w in f.split("_"))] = per_field[f]
    return out, counts


def write_missing_exports(teams_doc: dict, social_doc: dict | None, prefix: str,
                          fields=DEFAULT_FIELDS, limit: int = 0, now: str | None = None) -> dict:
    """비어 있는 팀 목록을 JSON + CSV 로 저장. prefix.json / prefix.csv"""
    now = now or now_iso()
    rows, counts = collect_missing(teams_doc, social_doc, fields)
    total_all = len(rows)
    if limit and limit > 0:
        rows = rows[:limit]
    out_dir = os.path.dirname(os.path.abspath(prefix))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    json_path, csv_path = prefix + ".json", prefix + ".csv"
    doc = {
        "schema": 1,
        "generatedAt": now,
        "source": "data/idol_teams.json × data/team_social.json",
        "fields": list(fields),
        "counts": dict(counts, exported=len(rows)),
        "teams": rows,
    }
    with open(json_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["teamKey", "name", "eventCount", "missing", "x", "instagram", "youtube", "mv"])
        for r in rows:
            w.writerow([r["teamKey"], r["name"], r["eventCount"], ";".join(r["missing"]),
                        r["x"], r["instagram"], r["youtube"], r["mv"]])
    return {"json": json_path, "csv": csv_path, "counts": counts, "exported": len(rows),
            "totalMatching": total_all}


# --------------------------------------------------------------------------- main


def _load_sheet_tabs(args) -> dict:
    """--sheet-dir / --x-json... / --fetch-gog 중 하나로 3개 탭의 values 를 읽는다."""
    values = {}
    sheet_dir = args.sheet_dir or os.environ.get("TEAM_SOCIAL_SHEET_DIR", "").strip()
    explicit = {"x": args.x_json, "instagram": args.ig_json, "mv": args.mv_json}
    for kind in ("x", "instagram", "mv"):
        path = explicit.get(kind)
        if path:
            values[kind] = load_values_file(path)
        elif sheet_dir:
            cand = os.path.join(sheet_dir, "%s.json" % ("ig" if kind == "instagram" else kind))
            if not os.path.exists(cand):
                cand = os.path.join(sheet_dir, "%s.json" % kind)
            values[kind] = load_values_file(cand)
    if len(values) == 3:
        return values
    if not args.fetch_gog and (sheet_dir or any(explicit.values())):
        missing = [k for k in ("x", "instagram", "mv") if k not in values]
        raise SystemExit("시트 값이 부족합니다: %s (--sheet-dir 안에 x.json·ig.json·mv.json 필요)" % ", ".join(missing))
    sheet_id = args.sheet_id or os.environ.get("TEAM_SOCIAL_SHEET_ID", "").strip() or DEFAULT_SHEET_ID
    for kind in ("x", "instagram", "mv"):
        if kind not in values:
            values[kind] = fetch_tab_with_gog(sheet_id, TAB_TITLES[kind], gog_bin=args.gog,
                                              max_row=args.max_row)
    return values


def run_merge(args, oembed_fn=None) -> dict:
    tabs_values = _load_sheet_tabs(args)
    parsed = {kind: parse_tab(tabs_values[kind], kind) for kind in ("x", "instagram", "mv")}

    teams_doc = _load_json(TEAMS_JSON, {}) or {}
    profiles_doc = _load_json(PROFILES_JSON, {}) or {}
    videos_doc = _load_json(VIDEOS_JSON, {}) or {}
    social_doc = _load_json(SOCIAL_JSON)
    now = now_iso()

    social_res = merge_social(parsed, teams_doc, profiles_doc, videos_doc, social_doc, now)
    profiles_res = augment_profiles(profiles_doc, parsed, now)
    changed_profile_keys = [x["teamKey"] for f in ("x", "instagram") for x in profiles_res["filled"][f]]
    teams_links_updated = sync_idol_team_links(teams_doc, profiles_doc)
    videos_res = merge_videos(videos_doc, parsed["mv"], teams_doc, profiles_doc, now,
                              oembed_fn=oembed_fn, sleep_s=args.sleep, do_oembed=not args.dry_run)

    # 🆔 teamId 복사(가산 필드 · 2027-01-02 Phase 1) — team_social.teams{teamKey}.teamId · team_videos.teams[].teamId.
    #    same_social 비교보다 먼저 넣어야 teamId 차이도 변경으로 잡힌다. 레지스트리에 없는 키는 건드리지 않는다.
    try:
        import team_ids as _team_ids
        _team_reg = _team_ids.load(ROOT)
        if _team_reg is not None:
            _team_ids.stamp_team_social_doc(social_res["doc"], _team_reg)
            _team_ids.stamp_team_videos_doc(videos_res["doc"], _team_reg)
    except Exception as exc:  # noqa: BLE001 — teamId 없이도 병합은 계속
        print("TEAM_SOCIAL team_ids skipped %s" % type(exc).__name__)

    changed = {"team_social": False, "profiles": False, "idol_teams": False, "videos": False}
    if not args.dry_run:
        old_social = social_doc if isinstance(social_doc, dict) else None
        new_social_text = json.dumps(social_res["doc"], ensure_ascii=False, indent=1) + "\n"
        old_social_text = (json.dumps(old_social, ensure_ascii=False, indent=1) + "\n") if old_social else None
        same_social = (old_social is not None
                       and old_social.get("schema") == 1
                       and old_social.get("teams") == social_res["doc"]["teams"]
                       and old_social.get("counts") == social_res["doc"]["counts"])
        if same_social:
            social_res["doc"] = old_social  # 내용 동일 → generatedAt 유지, 파일도 그대로
        elif new_social_text != old_social_text:
            with open(SOCIAL_JSON, "w", encoding="utf-8") as fh:
                fh.write(new_social_text)
            changed["team_social"] = True
        if profiles_res["filled"]["x"] or profiles_res["filled"]["instagram"]:
            with open(PROFILES_JSON, "w", encoding="utf-8") as fh:
                fh.write(dump_profiles_doc(profiles_doc))
            changed["profiles"] = True
        if teams_links_updated:
            with open(TEAMS_JSON, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(teams_doc, ensure_ascii=False, indent=1) + "\n")
            changed["idol_teams"] = True
        if videos_res["changed"]:
            with open(VIDEOS_JSON, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(videos_res["doc"], ensure_ascii=False, indent=1) + "\n")
            changed["videos"] = True

    sheets_summary = {}
    for kind in ("x", "instagram", "mv"):
        st = parsed[kind]["stats"]
        sheets_summary[kind] = {
            "tab": TAB_TITLES[kind],
            "rows": st.get("rows", 0),
            "filled": st.get("filled", 0),
            "valid": st.get("valid", 0),
            "invalid": st.get("invalid", 0),
            "excluded": st.get("excluded", 0),
            "duplicateRows": st.get("duplicateRows", 0),
            "duplicateConflicts": st.get("duplicateConflicts", 0),
        }
    conflicts = list(social_res["conflicts"])
    for kind in ("x", "instagram", "mv"):
        conflicts.extend(parsed[kind]["conflicts"])
    conflicts.extend(profiles_res["conflicts"])
    seen_conf = set()
    uniq_conflicts = []
    for c in conflicts:
        sig = json.dumps(c, ensure_ascii=False, sort_keys=True)
        if sig in seen_conf:
            continue
        seen_conf.add(sig)
        uniq_conflicts.append(c)
    conflicts = uniq_conflicts
    return {
        "ok": True,
        "dryRun": bool(args.dry_run),
        "generatedAt": now,
        "sheets": sheets_summary,
        "teamSocial": dict(social_res["counts"], changed=changed["team_social"], path="data/team_social.json"),
        "profiles": {"filled": profiles_res["filledCounts"],
                     "keptExisting": profiles_res["keptExisting"], "changed": changed["profiles"]},
        "idolTeams": {"linksUpdated": teams_links_updated, "changed": changed["idol_teams"]},
        "videos": dict({k: v for k, v in videos_res["stats"].items()
                        if k not in ("excluded", "addedTeams")},
                       excludedList=videos_res["stats"]["excluded"],
                       addedTeams=videos_res["stats"]["addedTeams"],
                       changed=changed["videos"]),
        "conflicts": conflicts,
    }


def _parse_fields(text: str) -> tuple[str, ...]:
    out = []
    for f in (text or "").split(","):
        f = f.strip().lower()
        if f == "ig":
            f = "instagram"
        if f in DEFAULT_FIELDS and f not in out:
            out.append(f)
    return tuple(out) or DEFAULT_FIELDS


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 팀 공식 SNS 취합 시트 → data/team_social.json 병합")
    ap.add_argument("--sheet-id", default="", help="팀 소셜 취합 시트 ID (기본: env TEAM_SOCIAL_SHEET_ID 또는 내장 값)")
    ap.add_argument("--fetch-gog", action="store_true", help="gog CLI(--readonly sheets get)로 시트를 읽는다")
    ap.add_argument("--gog", default="gog", help="gog 실행 파일 경로")
    ap.add_argument("--max-row", type=int, default=DEFAULT_MAX_ROW, help="시트에서 읽을 최대 행(기본 5000)")
    ap.add_argument("--sheet-dir", default="", help="x.json·ig.json·mv.json 이 있는 디렉터리(값 배열 또는 gog envelope)")
    ap.add_argument("--x-json", default="", help="X (유키) 탭 값 JSON 경로")
    ap.add_argument("--ig-json", default="", help="Instagram (미유) 탭 값 JSON 경로")
    ap.add_argument("--mv-json", default="", help="YouTube MV (아이미) 탭 값 JSON 경로")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 집계만 출력(oEmbed 호출도 생략)")
    ap.add_argument("--sleep", type=float, default=0.3, help="oEmbed 요청 사이 간격(초, 기본 0.3)")
    ap.add_argument("--export-missing", nargs="?", const="team_social_missing", default=None, metavar="PREFIX",
                    help="team_social.json 에 X/IG/MV 가 비어 있는 팀 목록을 PREFIX.json·PREFIX.csv 로 뽑고 종료")
    ap.add_argument("--missing-fields", default="x,instagram,mv", help="비어 있음 판정 필드(기본 x,instagram,mv)")
    ap.add_argument("--missing-limit", type=int, default=0, help="내보낼 최대 팀 수(0=전체)")
    args = ap.parse_args(argv)

    if args.export_missing is not None:
        teams_doc = _load_json(TEAMS_JSON, {}) or {}
        social_doc = _load_json(SOCIAL_JSON)
        res = write_missing_exports(teams_doc, social_doc, args.export_missing,
                                    fields=_parse_fields(args.missing_fields), limit=args.missing_limit)
        print(json.dumps({"ok": True, **res}, ensure_ascii=False, indent=1))
        return 0

    summary = run_merge(args)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
