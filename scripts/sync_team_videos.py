#!/usr/bin/env python3
"""오시스테 YouTube MV 0-토큰 자동 수집 (T-385 1단계) — 프로필 `links.youtube` 는 있는데
`data/team_videos.json` 레코드가 없는 팀(설계 시점 도쿄·오사카 합계 214팀)을 대상으로:

    @handle → UC… 채널 ID 해석(캐시) → 채널 RSS 최신 15건 → MV 제목이 없으면
    /videos 탭 HTML(최대 ~30건, Shorts 제외) → MV 정규식(Teaser/Shorts/오프샷 등 제외)
    → YouTube oEmbed(HTTP 200 · 제목 일치 · 채널 일치) 최종 검증 → 검증된 MV 만 반영

원칙
- 지어낸 값 없음. oEmbed 200 + 제목 일치 + 공식 채널 일치(oEmbed author_url)를 모두 통과한 MV 만
  `data/team_videos.json` 에 추가한다(기존 레코드는 절대 덮어쓰지 않음).
- 이 파이프라인은 MV(official_mv·official_live_mv)만 채택한다. 라이브·가사 영상 등 대체 후보는
  채택하지 않는다(기존 collect_team_videos.py 가 하던 일은 그대로 둔다).
- 채널 ID·확인 시각은 `data/team_videos_mv_state.json` 에 쌓아 재실행을 줄인다(채널당 주 1회 재확인).
- 요청은 순차 + 짧은 딜레이, 403/429/5xx 는 백오프 후 재시도.

사용
  python3 scripts/sync_team_videos.py --state data/team_videos_mv_state.json --time-budget 900 --sleep 0.6
  python3 scripts/sync_team_videos.py --only "LØISLOID,Gimme!×Gimme!" --force
  python3 scripts/sync_team_videos.py --summary
"""
from __future__ import annotations

import argparse
import datetime as dt
import html as _html
import json
import re
import sys
import time
import urllib.parse
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_team_videos as cv  # noqa: E402

DATA = ROOT / "data"
PROFILES = DATA / "idol_team_profiles.json"
TEAMS = DATA / "idol_teams.json"
VIDEOS = DATA / "team_videos.json"
STATE = DATA / "team_videos_mv_state.json"

RSS_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
HANDLE_URL = "https://www.youtube.com/{path}"

STATE_NOTE = ("오시스테 YouTube MV 파이프라인(sync_team_videos.py) 상태. "
              "channelIds=@handle→채널ID 캐시, byTeam=팀별 해석 결과, checkedAt=마지막 확인 시각(주 1회 재확인), "
              "pendingRecords=아직 team_videos.json 에 병합 전인 oEmbed 검증 MV 레코드.")

# 설계(T-385) MV 정규식: MV / Music Video / Official Video / ミュージックビデオ / 公式MV
MV_INCLUDE_RE = re.compile(
    r"(?<![a-z])mv(?![a-z])|music\s*video|official\s*video|ミュージックビデオ|ミュージック・ビデオ|公式mv|musicvideo")
SHORT_TITLE_RE = re.compile(r"#shorts?\b|(?<![a-z])shorts?(?![a-z])|ショート動画|ショート")
# 설계 제외 목록 중 collect_team_videos.EXCLUDE_PATTERNS 에 없는 것(감상회·리릭·라이브 영상)
EXTRA_EXCLUDE_PATTERNS = [
    r"鑑賞会", r"리릭", r"リリック", r"lyric", r"歌詞",
    r"ライブ映像", r"live\s*movie", r"ライブmv", r"live\s*mv",
]
CHANNEL_CANON_RE = re.compile(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"')
CHANNEL_EXT_RE = re.compile(r'"externalId":"(UC[\w-]{22})"')
OG_TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]*)"')
OG_URL_CH_RE = re.compile(r'<meta property="og:url" content="https://www\.youtube\.com/channel/(UC[\w-]{22})"')
CHANNEL_PATH_RE = re.compile(r"/channel/(UC[\w-]{22})")
TOPIC_SUFFIX_RE = re.compile(r"\s*-\s*トピック\s*$")

RETRY_DAYS = 7.0


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", str(s or ""))


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def iso_ts(value) -> float:
    try:
        return dt.datetime.fromisoformat(str(value)).timestamp()
    except Exception:  # noqa: BLE001
        return 0.0


# --------------------------------------------------------------------------- URL helpers
def normalize_yt_url(yt: str) -> str:
    u = (yt or "").strip()
    if not re.match(r"^https?://", u):
        u = "https://" + u
    pu = urllib.parse.urlsplit(u)
    path = urllib.parse.unquote(pu.path).rstrip("/")
    if path.endswith("/videos"):
        path = path[: -len("/videos")]
    # 일본어 핸들(@チルミチル 등)은 URL 에 퍼센트 인코딩해야 urllib 이 요청을 보낼 수 있다
    path = urllib.parse.quote(path, safe="/@-._~")
    return "https://www.youtube.com" + path


def url_key(yt: str) -> str:
    """캐시 키: 스킴·www·쿼리·끝 슬래시를 뺀 소문자 경로 (youtube.com/@handle)."""
    u = normalize_yt_url(yt)
    pu = urllib.parse.urlsplit(u)
    host = pu.netloc.lower().replace("www.", "").replace("m.", "")
    return (host + pu.path.rstrip("/")).lower()


def channel_id_from_url(yt: str) -> str:
    m = CHANNEL_PATH_RE.search(yt or "")
    return m.group(1) if m else ""


def handle_from_url(yt: str) -> str:
    m = re.search(r"youtube\.com/@([^/?#]+)", yt or "")
    return urllib.parse.unquote(m.group(1)) if m else ""


# --------------------------------------------------------------------------- RSS
def parse_rss_entries(xml_text: str) -> dict:
    """채널 RSS → {title(채널명), entries:[{videoId,title,link,published,views,isShort}]}."""
    xml = xml_text or ""
    head = xml.split("<entry", 1)[0]
    tm = re.search(r"<title>(.*?)</title>", head, re.S)
    feed_title = _html.unescape(tm.group(1)).strip() if tm else ""
    entries = []
    for m in re.finditer(r"<entry\b[^>]*>(.*?)</entry>", xml, re.S):
        body = m.group(1)
        vid = re.search(r"<yt:videoId>\s*([^<\s]+)\s*</yt:videoId>", body)
        if not vid:
            continue
        t = re.search(r"<title>(.*?)</title>", body, re.S)
        title = _html.unescape(t.group(1)).strip() if t else ""
        lk = re.search(r'<link\s+rel="alternate"\s+href="([^"]+)"', body)
        link = _html.unescape(lk.group(1)).strip() if lk else ""
        pub = re.search(r"<published>\s*([^<\s]+)\s*</published>", body)
        vw = re.search(r'<media:statistics\s+views="(\d+)"', body)
        is_short = ("/shorts/" in link) or bool(SHORT_TITLE_RE.search(nfkc(title).lower()))
        entries.append({
            "videoId": vid.group(1),
            "title": title,
            "link": link,
            "published": pub.group(1) if pub else "",
            "views": int(vw.group(1)) if vw else 0,
            "isShort": is_short,
        })
    return {"title": feed_title, "entries": entries}


# --------------------------------------------------------------------------- MV classify
def mv_kind(title: str):
    """MV 제목이면 'official_mv', 아니면 None.

    Teaser·Shorts·オフショット·リアクション·鑑賞会·리릭·라이브 영상·댄스 프랙티스 등은 제외한다.
    설계(T-385)처럼 라이브 영상(LIVE MOVIE·ライブMV·ライブ映像)은 MV 로 채택하지 않는다(대체 후보 전용).
    """
    t = nfkc(title or "").lower()
    if not t:
        return None
    for pat in cv.EXCLUDE_PATTERNS:
        if re.search(pat, t):
            return None
    for pat in EXTRA_EXCLUDE_PATTERNS:
        if re.search(pat, t):
            return None
    kind = cv.classify(t)
    if kind != "official_mv":
        return None
    if not MV_INCLUDE_RE.search(t):
        return None
    return kind


def _acceptable(name: str, aliases, title: str, team_like: bool, shared: bool) -> bool:
    if cv.title_has_team(name, title, aliases):
        return True
    return bool(team_like and not shared)


def rss_mv_candidates(name: str, aliases, entries: list, team_like: bool, shared: bool) -> list[dict]:
    out = []
    for e in entries or []:
        if e.get("isShort"):
            continue
        kind = mv_kind(e.get("title") or "")
        if not kind:
            continue
        if not _acceptable(name, aliases, e["title"], team_like, shared):
            continue
        out.append({"videoId": e["videoId"], "title": e["title"], "kind": kind,
                    "views": e.get("views", 0), "published": e.get("published", ""),
                    "duration": None, "source": "rss"})
    out.sort(key=lambda c: (cv.RANK.get(c["kind"], 9),
                            0 if cv.title_has_team(name, c["title"], aliases) else 1,
                            -iso_ts(c.get("published")), -c.get("views", 0)))
    return out


def videos_mv_candidates(name: str, aliases, videos: list, team_like: bool, shared: bool) -> list[dict]:
    out = []
    for v in videos or []:
        kind = mv_kind(v.get("title") or "")
        if not kind:
            continue
        if not _acceptable(name, aliases, v["title"], team_like, shared):
            continue
        dur = v.get("duration")
        if dur is not None and dur <= 60:  # Shorts
            continue
        out.append({"videoId": v["videoId"], "title": v["title"], "kind": kind,
                    "views": v.get("views", 0), "published": "", "duration": dur, "source": "videos"})
    out.sort(key=lambda c: (cv.RANK.get(c["kind"], 9),
                            0 if cv.title_has_team(name, c["title"], aliases) else 1,
                            -c.get("views", 0)))
    return out


def verify_candidate(cand: dict, name: str, aliases, channel_id: str, handle: str | None, sleep: float = 0.6):
    """oEmbed HTTP 200 + 제목 일치 + 채널 일치 → team_videos 레코드, 아니면 None."""
    vid = cand["videoId"]
    ost, o = cv.oembed(vid)
    time.sleep(sleep)
    if ost != 200 or not isinstance(o, dict) or "title" not in o:
        return None
    otitle = o.get("title") or ""
    if not cv.title_equal(otitle, cand["title"]):
        return None
    if not cv.oembed_channel_match(o, channel_id, handle):
        return None
    kind = cand["kind"]
    return {
        "teamKey": cv._norm_name(name),
        "name": name,
        "videoId": vid,
        "url": "https://www.youtube.com/watch?v=" + vid,
        "embedUrl": "https://www.youtube.com/embed/" + vid,
        "title": otitle,
        "author": o.get("author_name") or "",
        "verified": True,
        "verifiedAt": now_iso(),
        "videoKind": kind,
        "authorUrl": o.get("author_url") or "",
        "channelId": channel_id,
        "oembedHttp": 200,
        "titleMatch": True,
        "channelMatch": True,
        "titleHasTeamName": bool(cv.title_has_team(name, otitle, aliases)),
        "officialChannelSource": "profile.links.youtube",
        "evidence": None,
        "foundVia": cand.get("source") or "videos",
    }


# --------------------------------------------------------------------------- state
def load_state(path) -> dict:
    p = Path(path)
    if p.exists():
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                doc.setdefault("schema", 1)
                doc.setdefault("note", STATE_NOTE)
                doc.setdefault("channelIds", {})
                doc.setdefault("byTeam", {})
                doc.setdefault("checkedAt", {})
                doc.setdefault("results", {})
                doc.setdefault("pendingRecords", {})
                return doc
        except Exception:  # noqa: BLE001
            pass
    return {"schema": 1, "note": STATE_NOTE, "updatedAt": None, "channelIds": {},
            "byTeam": {}, "checkedAt": {}, "results": {}, "pendingRecords": {}}


def save_state(path, state: dict):
    p = Path(path)
    state["schema"] = 1
    state["note"] = STATE_NOTE
    state["updatedAt"] = now_iso()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def seed_state_from_csv(state: dict, csv_path) -> int:
    """유키 설계 CSV(team,youtube_url,channel_id)의 채널 ID 를 캐시 초기값으로만 심는다."""
    import csv
    n = 0
    try:
        with open(csv_path, encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
    except Exception:  # noqa: BLE001
        return 0
    for r in rows:
        yt = (r.get("youtube_url") or "").strip()
        cid = (r.get("channel_id") or "").strip()
        if not yt or not re.fullmatch(r"UC[\w-]{22}", cid):
            continue
        k = url_key(yt)
        if k not in state["channelIds"]:
            state["channelIds"][k] = {"channelId": cid, "title": None, "handle": handle_from_url(yt) or None,
                                      "resolvedAt": "seed:" + now_iso(), "seed": "youtube_mv_targets.csv"}
            n += 1
    return n


# --------------------------------------------------------------------------- targets
def load_targets(profiles_path=None, teams_path=None, videos_path=None) -> list[dict]:
    """프로필 links.youtube 가 있고 team_videos.json 에 레코드가 없는 팀."""
    profiles_path = Path(profiles_path or PROFILES)
    teams_path = Path(teams_path or TEAMS)
    videos_path = Path(videos_path or VIDEOS)
    profiles = json.loads(profiles_path.read_text(encoding="utf-8")).get("teams") or []
    teams = json.loads(teams_path.read_text(encoding="utf-8")).get("teams") or [] if teams_path.exists() else []
    videos = json.loads(videos_path.read_text(encoding="utf-8")).get("teams") or [] if videos_path.exists() else []
    by_norm = {cv._norm_name(t["name"]): t["name"] for t in teams}
    have = {v.get("teamKey") for v in videos}
    out = []
    for p in profiles:
        yt = ((p.get("links") or {}).get("youtube") or "").strip()
        if not yt:
            continue
        key = cv._norm_name(p.get("name") or "")
        if not key or key in have:
            continue
        aliases = [str(a).strip() for a in (p.get("aliases") or []) if str(a).strip()]
        out.append({"name": by_norm.get(key) or p["name"], "profileName": p["name"],
                    "teamKey": key, "youtube": yt, "aliases": aliases})
    return out


def shared_channel_team_counts(state: dict, videos: list) -> dict:
    """채널 ID → 그 채널을 쓰는 팀(teamKey) 수. 2 이상이면 공용 채널."""
    from collections import defaultdict
    d = defaultdict(set)
    for key, ent in (state.get("byTeam") or {}).items():
        cid = (ent or {}).get("channelId")
        if cid:
            d[cid].add(key)
    for v in videos or []:
        cid = v.get("channelId")
        if cid and v.get("teamKey"):
            d[cid].add(v["teamKey"])
    return d


# --------------------------------------------------------------------------- resolve
def resolve_channel_id(yt: str, state: dict, sleep: float = 0.6) -> dict:
    """프로필 links.youtube → 채널 ID. @handle 이면 핸들 페이지에서 canonical channel/UC… 를 읽어 캐시."""
    direct = channel_id_from_url(yt)
    if direct:
        return {"channelId": direct, "title": None, "handle": None, "via": "url"}
    key = url_key(yt)
    cache = state.setdefault("channelIds", {})
    hit = cache.get(key)
    if isinstance(hit, dict) and re.fullmatch(r"UC[\w-]{22}", str(hit.get("channelId") or "")):
        return hit
    u = normalize_yt_url(yt)
    st, html = cv.http_get(u)
    time.sleep(sleep)
    cid = None
    for rx in (CHANNEL_CANON_RE, CHANNEL_EXT_RE, OG_URL_CH_RE):
        m = rx.search(html or "")
        if m:
            cid = m.group(1)
            break
    if not cid:
        return {"channelId": None, "title": None,
                "handle": handle_from_url(yt) or None, "via": "handle"}
    tm = OG_TITLE_RE.search(html or "")
    entry = {"channelId": cid, "title": _html.unescape(tm.group(1)) if tm else None,
             "handle": handle_from_url(yt) or None, "resolvedAt": now_iso()}
    cache[key] = entry
    return entry


# --------------------------------------------------------------------------- pipeline
def process_team(t: dict, state: dict, videos: list, sleep: float = 0.6) -> dict:
    """1팀: 회원 ID → RSS → (없으면) /videos → MV 후보 → oEmbed 검증."""
    key = t["teamKey"]
    name = t["name"]
    yt = t["youtube"]
    aliases = t.get("aliases") or []
    entry = {"teamKey": key, "name": name, "status": "no_candidate", "reason": None,
             "channelId": None, "channelTitle": None, "handle": None,
             "checkedAt": now_iso(), "record": None}
    try:
        ch = resolve_channel_id(yt, state, sleep=sleep)
    except cv.FetchError as e:
        if getattr(e, "status", None) == 404:
            # 프로필의 핸들이 404 — 이번 주기에서는 확인 불가로 기록(매 실행 재시도 방지)
            entry["status"] = "no_candidate"
            entry["reason"] = "handle_http 404"
            return entry
        entry["status"] = "error"
        entry["reason"] = f"handle_{e}"
        entry["checkedAt"] = None
        return entry
    cid = ch.get("channelId")
    if not cid:
        entry["reason"] = "channel_id_unresolved"
        entry["checkedAt"] = None  # 핸들 실패는 다음 실행에서 재시도
        entry["status"] = "error" if str(ch.get("via")) == "handle" and ch.get("title") is None else "no_candidate"
        return entry
    handle = ch.get("handle") or handle_from_url(yt) or None
    state.setdefault("byTeam", {})[key] = {"channelId": cid, "title": ch.get("title"),
                                            "handle": handle, "url": normalize_yt_url(yt),
                                            "resolvedAt": ch.get("resolvedAt") or now_iso()}
    entry["channelId"] = cid
    entry["handle"] = handle
    entry["channelTitle"] = ch.get("title")
    counts = shared_channel_team_counts(state, videos)
    shared = len(counts.get(cid, set())) > 1
    # --- 1) RSS 최신 15건
    rss_title = None
    entries: list = []
    try:
        st, xml = cv.http_get(RSS_URL.format(cid), timeout=25, retries=2)
        time.sleep(sleep)
        if st == 200:
            rss = parse_rss_entries(xml)
            rss_title = rss["title"]
            entries = rss["entries"]
    except cv.FetchError:
        entries = []
    if rss_title:
        entry["channelTitle"] = entry["channelTitle"] or rss_title
        if TOPIC_SUFFIX_RE.search(rss_title or ""):
            entry["status"] = "no_candidate"
            entry["reason"] = "topic_channel"
            return entry
    feed_title = rss_title or entry.get("channelTitle") or ""
    team_like = cv.looks_like_team(name, feed_title, handle, None, None, aliases)
    cands = []
    if entries:
        cands = rss_mv_candidates(name, aliases, entries, team_like, shared)

    # --- 2) RSS 에 MV 가 없거나(또는 채널 핸들을 아직 모르면) /videos 탭(최대 ~30건, Shorts 제외)
    #     oEmbed 의 author_url 이 @handle 형태라 채널 일치를 확인하려면 handle 이 필요하다.
    if (not cands) or (not handle):
        page_title = feed_title
        try:
            st, html = cv.http_get(f"https://www.youtube.com/channel/{cid}/videos")
            time.sleep(sleep)
            meta, vids = cv.parse_channel_page(html)
        except cv.FetchError as e:
            meta, vids = {}, []
            entry["reason"] = f"videos_page_{e}"
        if meta.get("channelId") and meta["channelId"] != cid:
            meta, vids = {}, []
            entry["reason"] = "channel_id_mismatch"
        if meta.get("handle"):
            # 채널 페이지의 현재 핸들이 프로필 URL 의 핸들보다 정확하다(MØZU-iDOL ← @MOZU-iDOL 등)
            handle = meta["handle"]
            entry["handle"] = handle
            state.setdefault("byTeam", {}).setdefault(key, {})["handle"] = handle
        if meta.get("title"):
            page_title = meta.get("title")
            entry["channelTitle"] = page_title
            state.setdefault("byTeam", {}).setdefault(key, {})["title"] = page_title
        if TOPIC_SUFFIX_RE.search(page_title or ""):
            entry["status"] = "no_candidate"
            entry["reason"] = "topic_channel"
            return entry
        team_like = cv.looks_like_team(name, page_title, handle or meta.get("handle"),
                                       meta.get("description"), meta.get("keywords"), aliases)
        vcands = videos_mv_candidates(name, aliases, vids, team_like, shared) if vids else []
        if cands:
            # RSS 후보 우선, /videos 후보는 중복 제외하고 뒤에 붙인다
            seen = {c["videoId"] for c in cands}
            cands = cands + [c for c in vcands if c["videoId"] not in seen]
        else:
            cands = vcands
        if not cands:
            if vids:
                entry["reason"] = "no_mv_in_rss_or_videos"
            elif not entry.get("reason"):
                entry["reason"] = "rss_empty" if not entries else "no_videos_on_channel"

    if not cands:
        entry["status"] = "no_candidate"
        entry["reason"] = entry.get("reason") or "no_mv_candidate"
        return entry

    # --- 3) oEmbed 최종 검증 (좋은 순으로 최대 5건)
    for c in cands[:5]:
        rec = verify_candidate(c, name, aliases, cid, handle, sleep=sleep)
        if rec:
            entry["record"] = rec
            entry["status"] = "ok"
            entry["reason"] = None
            entry["foundVia"] = c.get("source")
            return entry
    entry["reason"] = "oembed_verify_failed"
    return entry


def merge_pending(state: dict, videos_path=None) -> list:
    """state.pendingRecords 의 검증 MV 를 team_videos.json 에 추가(기존 레코드 불변)."""
    videos_path = Path(videos_path or VIDEOS)
    pending = state.get("pendingRecords") or {}
    if not pending:
        return []
    doc = json.loads(videos_path.read_text(encoding="utf-8"))
    teams = list(doc.get("teams") or [])
    have = {v.get("teamKey") for v in teams}
    added = []
    for key, rec in pending.items():
        if key in have or not cv._valid_record(rec):
            continue
        if rec.get("teamKey") != key:
            continue
        teams.append(rec)
        have.add(key)
        added.append(rec)
    if added:
        doc["teams"] = teams
        doc["count"] = len(teams)
        doc["generatedAt"] = now_iso()
        # 🆔 teamId 복사(가산 필드 · 2027-01-02 Phase 1) — team_videos.teams[].teamId. 레지스트리에 없는 키는 그대로 둔다.
        try:
            import team_ids as _team_ids
            _team_ids.stamp_team_videos_doc(doc, _team_ids.load(str(ROOT)))
        except Exception as exc:  # noqa: BLE001 — teamId 없이도 MV 목록은 쓴다
            print("TEAM_VIDEOS team_ids skipped %s" % type(exc).__name__)
        videos_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    state["pendingRecords"] = {}
    return added


def summarize(state: dict, targets: list) -> dict:
    from collections import Counter
    status = Counter()
    reasons = Counter()
    for t in targets:
        key = t["teamKey"]
        r = (state.get("results") or {}).get(key)
        if not r:
            status["pending"] += 1
            continue
        status[r.get("status")] += 1
        if r.get("status") != "ok":
            reasons[r.get("reason") or "unknown"] += 1
    return {"targets": len(targets), "status": dict(status), "reasons": dict(reasons.most_common())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default=str(STATE))
    ap.add_argument("--profiles", default=str(PROFILES))
    ap.add_argument("--teams", default=str(TEAMS))
    ap.add_argument("--videos", default=str(VIDEOS))
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 처리할 최대 팀 수(0=무제한)")
    ap.add_argument("--time-budget", type=float, default=900.0, help="이번 실행 시간 예산(초)")
    ap.add_argument("--sleep", type=float, default=0.6, help="YouTube 요청 사이 딜레이(초)")
    ap.add_argument("--only", default="", help="쉼표 구분 teamKey(또는 팀명 norm)")
    ap.add_argument("--force", action="store_true", help="최근 확인(7일 이내) 팀도 다시 확인")
    ap.add_argument("--retry-days", type=float, default=RETRY_DAYS)
    ap.add_argument("--seed-csv", default="", help="유키 설계 CSV(team,youtube_url,channel_id)로 채널 ID 캐시 시드")
    ap.add_argument("--no-merge", action="store_true", help="team_videos.json 에 병합하지 않음")
    ap.add_argument("--merge-only", action="store_true")
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args(argv)

    state = load_state(args.state)
    if args.seed_csv:
        seeded = seed_state_from_csv(state, args.seed_csv)
        print("seeded channelIds:", seeded, flush=True)
        save_state(args.state, state)

    videos_doc = json.loads(Path(args.videos).read_text(encoding="utf-8")) if Path(args.videos).exists() else {"teams": []}
    targets = load_targets(args.profiles, args.teams, args.videos)

    if args.summary:
        print(json.dumps(summarize(state, targets), ensure_ascii=False))
        return 0

    if args.merge_only:
        added = merge_pending(state, args.videos)
        save_state(args.state, state)
        print(json.dumps({"merged": len(added), "added_sample": [a["name"] for a in added[:10]]}, ensure_ascii=False))
        return 0

    only = {cv._norm_name(x.strip()) for x in args.only.split(",") if x.strip()}
    if only:
        targets = [t for t in targets if t["teamKey"] in only]
    checked = state.get("checkedAt") or {}
    cutoff = time.time() - args.retry_days * 86400
    todo = []
    for t in targets:
        if not args.force and only == set():
            ts = iso_ts(checked.get(t["teamKey"]))
            if ts and ts > cutoff:
                continue
        todo.append(t)

    started = time.time()
    done = 0
    for t in todo:
        if args.limit and done >= args.limit:
            break
        if time.time() - started > args.time_budget:
            break
        try:
            entry = process_team(t, state, videos_doc.get("teams") or [], sleep=args.sleep)
        except Exception as e:  # noqa: BLE001 - 한 팀 실패로 전체를 멈추지 않는다
            entry = {"teamKey": t["teamKey"], "name": t["name"], "status": "error",
                     "reason": f"exception_{type(e).__name__}", "checkedAt": None, "record": None}
        state.setdefault("results", {})[t["teamKey"]] = {
            "status": entry["status"], "reason": entry.get("reason"),
            "videoId": (entry.get("record") or {}).get("videoId"),
            "videoKind": (entry.get("record") or {}).get("videoKind"),
            "foundVia": entry.get("foundVia"),
            "channelId": entry.get("channelId"),
        }
        if entry.get("checkedAt"):
            state.setdefault("checkedAt", {})[t["teamKey"]] = entry["checkedAt"]
        if entry["status"] == "ok" and entry.get("record"):
            state.setdefault("pendingRecords", {})[t["teamKey"]] = entry["record"]
        save_state(args.state, state)
        done += 1
        r = entry.get("record") or {}
        print(f"[{done}] {t['name']} -> {entry['status']} {entry.get('reason') or ''} "
              f"{r.get('videoKind', '')} {r.get('videoId', '')} {(r.get('title') or '')[:60]}", flush=True)

    added = [] if args.no_merge else merge_pending(state, args.videos)
    save_state(args.state, state)
    print(json.dumps({"processed": done, "merged": len(added),
                      "added_sample": [f"{a['name']}: {a['videoId']} {a['title'][:40]}" for a in added[:10]],
                      **summarize(state, targets)}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
