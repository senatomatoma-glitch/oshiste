#!/usr/bin/env python3
"""오시스테 T-399 — 티켓 3사(TIGET·LivePocket·TicketDive) 출연진에서 거점·공식 X·미등록(신인) 팀 후보 보강.

토큰 0 · 표준 라이브러리 · GitHub Actions 에서 실행 가능.

무엇을 하나
----------
1) 티켓 3사 공개 페이지에서 **출연진**을 모은다.
   · LivePocket `/e/{id}` HTML — JSON-LD Event(출연진·회장·都道府県) + `オフィシャルリンク`(X/Instagram/TikTok/사이트)
   · TicketDive `/event/{key}` (`__NEXT_DATA__`) — stages[].artists[](id·이름)·회장·날짜
     (+ 미등록 팀용 `ticketdive.com/artist/{id}` — artist.createdAt)
   · TIGET — `data/idol_portal_events.json` 의 TIGET 티켓 이벤트(lineup·venue·시작일).
     (TIGET performer API 는 AWS WAF 로 과다 요청 시 405 → 기본 경로로 쓰지 않는다.)
2) 출연진 이름을 `data/idol_teams.json` 팀 DB(이름·aliases, `_norm_name` 규칙)와 맞춘다.
3) **빈 칸만** 안전하게 보강한다(기존 값 절대 덮어쓰기 0).
   · 거점 base/baseKo — 티켓 3사 출연 회장 분포: 총 2회 이상 & 한 도시(東京/大阪/愛知/福岡) 80% 이상
     (`data/idol_team_profiles.json` 에 없으면 최소 프로필 레코드를 만들어 함께 기록)
   · 공식 X links.x — LivePocket `オフィシャルリンク` 의 X 링크가 **한 팀에만** 귀속되고
     handle 이 팀명과 강하게 일치(`handle_matches_name`)할 때만 자동 반영.
     (LivePocket オフィシャルリンク는 이벤트 주최 기준이라 portalgraph·aoni_official·date_joqr
      같은 플랫폼·소속사·방송국 계정일 수 있다 → 이름 일치가 약하면 후보(확인 필요)로만 남긴다.)
   · team_social.json — 위 X 를 같은 값으로 함께 기록.
4) **미등록 팀 후보**(신인) — 팀 DB 와 이름이 맞지 않는 출연진(안내문·플레이스홀더 제외)을
   티켓 페이지 URL·공식 X 후보·거점 후보·근거와 함께 후보 파일로 저장한다.
   tier: debut_event(제목에 데뷔·お披露目·新体制 등 — oshiste_rookies 와 같은 키워드) /
         new_artist(TicketDive artist createdAt 60일 이내) / unregistered.

규칙
----
- liveidol.blog · idol-report.com 사용 금지(T-388) — `litlink_parse.is_forbidden_url` 로 차단.
- 점거·죽은 12개 X 핸들 재유입 차단 — `litlink_parse.is_removed_handle`.
- twitter.com/<handle> → x.com/<handle> 정규화.
- 추측 금지: 회장 이름 분류는 공개 상호 목록(`ticket_performer_parse.venue_base`)만, 이름이
  약하게만 맞는 공식 X·1회 공연 거점은 자동 반영하지 않고 후보로만.
- 상태/캐시: `data/ticket_performer_state.json` (파싱한 이벤트·아티스트 캐시 + 반영 기록 + 요약).
- 후보: `data/ticket_performer_candidates.json` (+ CSV).

사용
----
  python3 scripts/sync_ticket_performers.py                 # 확인만(네트워크 없음, 상태 요약)
  python3 scripts/sync_ticket_performers.py --fetch         # 공개 페이지 갱신(캐시 TTL 7일)
  python3 scripts/sync_ticket_performers.py --fetch --apply # 빈 칸 반영 + 후보 파일 갱신
  python3 scripts/sync_ticket_performers.py --offline --candidates-only  # 캐시만으로 후보 생성
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ticket_performer_parse as tp  # noqa: E402
import litlink_parse as lp  # noqa: E402

JST = dt.timezone(dt.timedelta(hours=9))

TEAMS = ROOT / "data" / "idol_teams.json"
PROFILES = ROOT / "data" / "idol_team_profiles.json"
SOCIAL = ROOT / "data" / "team_social.json"
STATE = ROOT / "data" / "ticket_performer_state.json"
CANDIDATES = ROOT / "data" / "ticket_performer_candidates.json"
LP_CACHE = ROOT / "data" / "idol_livepocket_cache.json"
TD_CACHE = ROOT / "data" / "idol_ticketdive_cache.json"
PORTAL = ROOT / "data" / "idol_portal_events.json"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124 Safari/537.36")
TTL_HOURS = 168.0          # 7일
MIN_EVENTS = 2             # 거점 판정 최소 출연 횟수
DOMINANT = 0.8             # 한 도시 비율 하한
NOVICE_DAYS = 60           # TicketDive artist createdAt 신규 판정
X_SOURCES_LABEL = "ticket:livepocket_official_link"
SITE_LABEL = {"livepocket": "LivePocket", "ticketdive": "TicketDive", "tiget": "TIGET"}

STATE_NOTE = (
    "오시스테 티켓 3사(TIGET·LivePocket·TicketDive) 출연진 보강 상태(sync_ticket_performers.py). "
    "events=파싱 캐시(TTL 7일), artists=TD 아티스트 페이지 캐시, applied=빈 칸 반영 기록, "
    "lastSummary=마지막 실행 요약. 후보 목록은 data/ticket_performer_candidates.json."
)

# oshiste_rookies.py 와 같은 신인 키워드(제목 근거만) — 기존 팀의 기념·의상·투어는 뺀다.
DEBUT_RE = re.compile(
    r"デビュー|Debut|DEBUT|プレデビュー|初ライブ|1st\s*ONE[\s\-–—]?MAN|1st\s*LIVE|新グループ|結成|"
    r"お披露目|新メンバー|新体制|再始動",
    re.I,
)
ROOKIE_EXCLUDE_RE = re.compile(
    r"周年|anniversary|アニバーサリー|新衣装|衣装お披露目|新曲|新アルバム|ベストアルバム|半年記念|"
    r"全曲お披露目|1st\s*(?:(?:ONE[\s\-–—]?MAN|LIVE)\s*)*TOUR|FIRST\s*TOUR|初ツアー",
    re.I,
)


def now_iso() -> str:
    return dt.datetime.now(JST).isoformat(timespec="seconds")


def iso_ts(value) -> float:
    if not value:
        return 0.0
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except Exception:  # noqa: BLE001
        return 0.0


def is_debut_title(title: str) -> bool:
    t = str(title or "")
    if not t or ROOKIE_EXCLUDE_RE.search(t):
        return False
    return bool(DEBUT_RE.search(t))


# --------------------------------------------------------------------------- 파일 입출력
def load_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def load_state(path=None) -> dict:
    doc = load_json(path or STATE, None)
    if not isinstance(doc, dict):
        doc = {}
    doc.setdefault("schema", 1)
    doc.setdefault("note", STATE_NOTE)
    doc.setdefault("updatedAt", None)
    ev = doc.setdefault("events", {})
    ev.setdefault("livepocket", {})
    ev.setdefault("ticketdive", {})
    arts = doc.setdefault("artists", {})
    arts.setdefault("ticketdive", {})
    ap = doc.setdefault("applied", {})
    ap.setdefault("base", {})
    ap.setdefault("x", {})
    doc.setdefault("lastSummary", None)
    return doc


def save_state(path, state: dict) -> None:
    state["schema"] = 1
    state["note"] = STATE_NOTE
    state["updatedAt"] = now_iso()
    Path(path).write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")) + "\n",
                          encoding="utf-8")


def dump_profiles_doc(doc: dict) -> str:
    """idol_team_profiles.json 기존 서식(팀 1개 = 1줄) 유지."""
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


# --------------------------------------------------------------------------- HTTP
def http_get(url: str, timeout: int = 20, retries: int = 2) -> str:
    last = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept-Language": "ja,en;q=0.8", "Accept": "text/html,application/xhtml+xml",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 500, 502, 503, 504):
                time.sleep(1.0 + attempt)
                continue
            raise
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.8 + attempt)
    if last is not None:
        raise last
    return ""


# --------------------------------------------------------------------------- 이벤트 URL 목록
def livepocket_urls(lp_cache_doc) -> list:
    entries = (lp_cache_doc or {}).get("entries") or {}
    return [u for u in entries.keys() if isinstance(u, str) and "livepocket.jp/e/" in u]


def ticketdive_urls(td_cache_doc) -> list:
    """ticketdive.com/event/{key} 로 정규화(t-dv.com 단축 URL 은 301 → /event/{key})."""
    entries = (td_cache_doc or {}).get("entries") or {}
    out = []
    seen = set()
    for u in entries.keys():
        if not isinstance(u, str):
            continue
        canon = ""
        m = re.search(r"ticketdive\.com/event/([^/?#]+)", u)
        if m:
            canon = "https://ticketdive.com/event/" + m.group(1)
        else:
            m = re.search(r"t-dv\.com/([^/?#]+)", u)
            if m:
                canon = "https://ticketdive.com/event/" + m.group(1)
        if canon and canon not in seen:
            seen.add(canon)
            out.append(canon)
    return out


def tiget_events_from_portal(portal_doc) -> list:
    """portal 이벤트 중 TIGET 티켓 링크가 있는 것 → {url, venue, lineup, date, title}."""
    out = []
    seen = set()
    for e in (portal_doc or {}).get("events") or []:
        if not isinstance(e, dict):
            continue
        urls = [str(e.get("detailUrl") or "")]
        for l in (e.get("ticketLinks") or []):
            if isinstance(l, dict) and l.get("url"):
                urls.append(str(l["url"]))
        m = None
        for u in urls:
            m = re.search(r"tiget\.net/events/(\d+)", u)
            if m:
                break
        if not m:
            continue
        url = "https://tiget.net/events/" + m.group(1)
        if url in seen:
            continue
        seen.add(url)
        lineup = [str(x).strip() for x in (e.get("lineup") or []) if str(x).strip()]
        out.append({"url": url, "venue": str(e.get("venue") or "").strip(),
                    "lineup": lineup, "date": str(e.get("start") or "")[:10],
                    "title": str(e.get("artist") or "").strip()})
    return out


# --------------------------------------------------------------------------- 관측 집계
def collect_observations(state: dict, tiget_events: list) -> dict:
    """출연진 이름(norm) → {name, sites, events[], bases Counter}.

    events 항목: {site, url, date, title, base}
    """
    obs = {}

    def add(name, site, url, date, title, base):
        key = tp.norm_name(name)
        if not key:
            return
        o = obs.get(key)
        if o is None:
            o = obs[key] = {"name": name, "sites": [], "events": [], "bases": Counter(),
                            "names": Counter()}
        o["names"][name] += 1
        if site not in o["sites"]:
            o["sites"].append(site)
        o["events"].append({"site": site, "url": url, "date": date, "title": title, "base": base})
        if base:
            o["bases"][base] += 1

    lp_events = (state.get("events") or {}).get("livepocket") or {}
    for url, ev in lp_events.items():
        if not isinstance(ev, dict):
            continue
        for name in ev.get("performers") or []:
            add(name, "livepocket", url, ev.get("date") or "", ev.get("name") or "",
                ev.get("base") or "other")
    td_events = (state.get("events") or {}).get("ticketdive") or {}
    for url, ev in td_events.items():
        if not isinstance(ev, dict):
            continue
        seen_names = set()
        for st in ev.get("stages") or []:
            base = tp.venue_base(st.get("venue") or "")
            for a in st.get("artists") or []:
                nm = a[1] if isinstance(a, (list, tuple)) and len(a) > 1 else (a if isinstance(a, str) else "")
                if not nm or tp.norm_name(nm) in seen_names:
                    continue
                seen_names.add(tp.norm_name(nm))
                add(nm, "ticketdive", url, st.get("date") or "", ev.get("name") or "", base)
    for te in tiget_events:
        for nm in te.get("lineup") or []:
            add(nm, "tiget", te["url"], te.get("date") or "", te.get("title") or "",
                tp.venue_base(te.get("venue") or ""))
    return obs


def team_index(teams: list) -> dict:
    """norm 이름 → team row. 별칭 행(aliasOf)·aliases 배열 모두 정본(canonical) row 로 연결.

    alias 행(aliasOf 가 있는 팀 DB 레코드)에 따로 base 나 프로필을 만들면 정본과 분리돼
    테스트(별칭 중복 프로필 금지)가 깨진다 → 여기서 정본 row 만 가리키게 한다.
    """
    by_key = {}
    rows = [t for t in teams if isinstance(t, dict)]
    for t in rows:
        if t.get("aliasOf"):
            continue
        k = tp.norm_name(t.get("name") or "")
        if k:
            by_key.setdefault(k, t)
    for t in rows:
        if not t.get("aliasOf"):
            continue
        k = tp.norm_name(t.get("name") or "")
        canon = by_key.get(tp.norm_name(t.get("aliasOf") or ""))
        if k and canon is not None:
            by_key.setdefault(k, canon)
        elif k:
            by_key.setdefault(k, t)
    for t in rows:
        if t.get("aliasOf"):
            continue
        for a in (t.get("aliases") or []):
            k = tp.norm_name(a)
            if k and k not in by_key:
                by_key[k] = t
    return by_key


def derive_base(bases: Counter):
    """회장 분포 → (base, top_count, total) 또는 None. 총 2회 이상 & 한 도시 80% 이상."""
    total = sum(bases.values())
    if total < MIN_EVENTS:
        return None
    top, n = bases.most_common(1)[0]
    if top in tp.TARGET_BASES and (n / total) >= DOMINANT:
        return top, n, total
    return None


# --------------------------------------------------------------------------- 후보 계산
def compute_candidates(state: dict, teams_doc: dict, social_doc: dict,
                       tiget_events: list, artist_pages: dict) -> dict:
    teams = (teams_doc or {}).get("teams") or []
    by_key = team_index(teams)
    obs = collect_observations(state, tiget_events)
    social_teams = (social_doc or {}).get("teams") or {}

    def existing_x(team: dict) -> str:
        link_x = ((team.get("links") or {}).get("x") or "").strip()
        if link_x:
            return link_x
        rec = social_teams.get(tp.norm_name(team.get("name") or "")) or {}
        return str(rec.get("x") or "").strip()

    # 매칭되는 관측은 정본 팀키로 합친다 — 별칭 표기(예: 中夢結（なかゆめり）)로 갈라진
    # 출연 횟수·회장 분포를 한 팀으로 모아야 거점 판정이 맞는다.
    merged = {}
    unmatched_keys = []
    for key, o in obs.items():
        team = by_key.get(key)
        if not team:
            unmatched_keys.append(key)
            continue
        ck = tp.norm_name(team.get("name") or "") or key
        m = merged.get(ck)
        if m is None:
            merged[ck] = {"team": team, "sites": list(o["sites"]), "events": list(o["events"]),
                          "bases": Counter(o["bases"]), "names": Counter(o["names"])}
        else:
            for sm in o["sites"]:
                if sm not in m["sites"]:
                    m["sites"].append(sm)
            m["events"].extend(o["events"])
            m["bases"].update(o["bases"])
            m["names"].update(o["names"])

    base_candidates = []
    x_candidates = []
    x_conflicts = []
    x_same = 0
    x_unattributed = 0
    x_rejected_removed = 0

    for ck, o in merged.items():
        team = o["team"]
        bc = derive_base(o["bases"])
        if bc and not (team.get("base") or "").strip():
            base, n, total = bc
            srcs = sorted({e["url"] for e in o["events"] if e.get("base") == base})[:5]
            labels = "/".join(SITE_LABEL.get(sm, sm) for sm in o["sites"])
            base_candidates.append({
                "teamKey": ck,
                "name": team.get("name") or o["names"].most_common(1)[0][0], "base": base,
                "baseKo": tp.BASE_KO.get(base), "top": n, "total": total,
                "bases": dict(o["bases"]), "sites": list(o["sites"]),
                "sources": srcs,
                "evidence": "출연 회장 분포 %s %d/%d — %s (%s)" % (
                    base, n, total, ", ".join("%s %d" % (k, v) for k, v in o["bases"].most_common(4)),
                    labels),
            })

    # ---- LivePocket オフィシャルリンク(X) 귀속
    lp_events = (state.get("events") or {}).get("livepocket") or {}
    for url, ev in lp_events.items():
        if not isinstance(ev, dict):
            continue
        xs = (ev.get("officialLinks") or {}).get("x") or []
        if not xs:
            continue
        perfs = [p for p in (ev.get("performers") or []) if tp.norm_name(p)]
        for xurl in xs:
            handle = tp.x_handle_from_url(xurl)
            if not handle:
                continue
            if lp.is_removed_handle(handle):
                x_rejected_removed += 1
                continue
            if lp.is_forbidden_url(xurl):
                continue
            # 귀속: 출연진이 1명이면 그 팀. 여러 명이면 handle 이 이름과 강하게 맞는 1명만.
            cand_names = []
            if len(perfs) == 1:
                cand_names = [perfs[0]]
            else:
                hits = [p for p in perfs if tp.handle_matches_name(handle, p)]
                if len(hits) == 1:
                    cand_names = hits
            if not cand_names:
                x_unattributed += 1
                continue
            name = cand_names[0]
            key = tp.norm_name(name)
            team = by_key.get(key)
            strong = tp.handle_matches_name(handle, name)
            rec = {
                "teamKey": (tp.norm_name(team.get("name") or "") or key) if team else key,
                "name": (team or {}).get("name") or name,
                "x": "https://x.com/" + handle, "handle": handle,
                "match": "strong" if strong else "weak",
                "eventUrl": url, "eventTitle": ev.get("name") or "",
                "eventDate": ev.get("date") or "", "venue": ev.get("venue") or "",
                "pref": ev.get("pref") or "", "organizer": ev.get("organizer") or "",
                "performerCount": len(perfs),
            }
            if team is None:
                rec["status"] = "unmatched-team"
                x_candidates.append(rec)
                continue
            cur = existing_x(team)
            if cur:
                if tp.x_handle_from_url(cur) and tp.x_handle_from_url(cur).lower() == handle.lower():
                    x_same += 1
                else:
                    x_conflicts.append(dict(rec, existing=cur, status="conflict-kept-existing"))
                continue
            rec["status"] = "candidate-strong" if strong else "candidate-weak"
            x_candidates.append(rec)

    # ---- 미등록(신인) 후보
    unregistered = []
    noise_dropped = 0
    for key in unmatched_keys:
        o = obs[key]
        disp = o["names"].most_common(1)[0][0]
        if tp.is_noise_performer(disp):
            noise_dropped += 1
            continue
        events = o["events"]
        dates = sorted(e["date"] for e in events if e.get("date"))
        debut_titles = []
        for e in events:
            if e.get("title") and is_debut_title(e["title"]) and e["title"] not in debut_titles:
                debut_titles.append(e["title"])
        arts = []
        artist_created = ""
        artist_url = ""
        for e in events:
            if e.get("site") != "ticketdive":
                continue
            for a in (((state.get("events") or {}).get("ticketdive") or {}).get(e["url"]) or {}).get("stages", []) or []:
                for ar in a.get("artists") or []:
                    if isinstance(ar, (list, tuple)) and len(ar) > 1 and tp.norm_name(ar[1]) == key:
                        arts.append(str(ar[0]))
        for aid in arts:
            ap = artist_pages.get(aid) or {}
            if ap.get("createdAt") and (not artist_created or ap["createdAt"] < artist_created):
                artist_created = ap["createdAt"]
                artist_url = "https://ticketdive.com/artist/" + aid
        tier = "unregistered"
        if debut_titles:
            tier = "debut_event"
        elif artist_created:
            ts = iso_ts(artist_created)
            if ts and (time.time() - ts) <= NOVICE_DAYS * 86400:
                tier = "new_artist"
        bc = derive_base(o["bases"])
        urls = []
        for e in events:
            if e["url"] not in urls:
                urls.append(e["url"])
        x_urls = [c["x"] for c in x_candidates if c.get("teamKey") == key and c.get("status") == "unmatched-team"]
        unregistered.append({
            "teamKey": key, "name": disp, "tier": tier,
            "sites": list(o["sites"]), "eventCount": len(events),
            "firstDate": dates[0] if dates else "", "lastDate": dates[-1] if dates else "",
            "bases": dict(o["bases"]),
            "baseCandidate": (bc[0] if bc else ""),
            "ticketUrls": urls[:5],
            "xCandidate": x_urls[0] if x_urls else "",
            "debutTitles": debut_titles[:3],
            "artistCreatedAt": artist_created,
            "artistUrl": artist_url,
            "memberLike": tp.looks_like_guest_or_member(disp),
        })
    unregistered.sort(key=lambda r: ({"debut_event": 0, "new_artist": 1, "unregistered": 2}.get(r["tier"], 3),
                                     -r["eventCount"], r["name"]))

    return {
        "observations": len(obs), "noiseDropped": noise_dropped,
        "baseCandidates": base_candidates,
        "xCandidates": x_candidates, "xConflicts": x_conflicts,
        "xSame": x_same, "xUnattributed": x_unattributed, "xRejectedRemoved": x_rejected_removed,
        "unregistered": unregistered,
    }


# --------------------------------------------------------------------------- 반영
def _profile_evidence(base_info: dict) -> str:
    return "티켓3사 출연 회장 분포 — %s" % base_info.get("evidence", "")


def apply_fills(profiles_doc: dict, teams_doc: dict, social_doc: dict, cands: dict,
                state: dict, now: str, hold_keys: set | None = None) -> dict:
    """빈 칸만 반영. 기존 값이 비어 있지 않으면 절대 건드리지 않는다.

    hold_keys — idol_member_followers.json(랭킹 스냅샷)에 있는 팀. 랭킹 문서의 base·region 이
    스냅샷 기준이라 여기서 프로필 base 만 바꾸면 두 문서가 어긋난다(테스트가 대조) → 자동 반영 보류.
    """
    profiles = profiles_doc.get("teams") or []
    teams = teams_doc.get("teams") or []
    p_by_key = {tp.norm_name(p.get("name") or ""): p for p in profiles if isinstance(p, dict)}
    # 별칭 행(aliasOf)은 정본 row 로 연결 — 별칭 이름으로 프로필·base 를 따로 만들지 않는다
    t_by_key = team_index(teams)
    social_teams = social_doc.setdefault("teams", {})
    hold_keys = hold_keys or set()

    def _canon_key(key: str, team: dict) -> str:
        """candidate teamKey(별칭일 수 있음) → 정본 팀키(프로필·team_social 키)."""
        return tp.norm_name(team.get("name") or "") or key

    stats = {"baseApplied": 0, "baseSkipped": 0, "baseHeld": 0, "xApplied": 0, "xSkipped": 0,
             "profilesCreated": 0, "socialUpdated": 0, "conflicts": len(cands.get("xConflicts") or [])}

    applied_base = state.setdefault("applied", {}).setdefault("base", {})
    applied_x = state["applied"].setdefault("x", {})

    # ---- 거점(base/baseKo)
    for c in cands.get("baseCandidates") or []:
        key = c["teamKey"]
        team = t_by_key.get(key)
        if team is not None:
            key = _canon_key(key, team)
        prof = p_by_key.get(key)
        if key in hold_keys:
            c["held"] = "ranking-snapshot"
            stats["baseHeld"] += 1
            continue
        if team is None:
            stats["baseSkipped"] += 1
            continue
        if (team.get("base") or "").strip() or (prof or {}).get("base"):
            stats["baseSkipped"] += 1
            continue
        if prof is None:
            prof = {"name": team.get("name") or c["name"], "base": c["base"],
                    "baseKo": c["baseKo"], "evidence": _profile_evidence(c)}
            profiles.append(prof)
            p_by_key[key] = prof
            stats["profilesCreated"] += 1
        else:
            prof["base"] = c["base"]
            prof["baseKo"] = c["baseKo"]
            if not (prof.get("evidence") or "").strip():
                prof["evidence"] = _profile_evidence(c)
        team["base"] = c["base"]
        team["baseKo"] = c["baseKo"]
        c["applied"] = True
        applied_base[key] = {"name": c["name"], "base": c["base"], "top": c["top"],
                             "total": c["total"], "at": now}
        stats["baseApplied"] += 1

    # ---- 공식 X (strong 만)
    for c in cands.get("xCandidates") or []:
        if c.get("status") != "candidate-strong":
            continue
        key = c["teamKey"]
        team = t_by_key.get(key)
        if team is not None:
            key = _canon_key(key, team)
        prof = p_by_key.get(key)
        if team is None:
            stats["xSkipped"] += 1
            continue
        soc = social_teams.get(key) or {}
        cur_link = ((team.get("links") or {}).get("x") or "").strip()
        cur_soc = str(soc.get("x") or "").strip()
        if cur_link or cur_soc:
            stats["xSkipped"] += 1
            continue
        url = c["x"]
        if lp.is_removed_handle(c["handle"]):
            stats["xSkipped"] += 1
            continue
        if prof is None:
            prof = {"name": team.get("name") or c["name"], "evidence": "티켓3사 출연진 — " + c.get("eventUrl", ""),
                    "links": {"x": url}}
            profiles.append(prof)
            p_by_key[key] = prof
            stats["profilesCreated"] += 1
        else:
            links = prof.get("links") if isinstance(prof.get("links"), dict) else {}
            if not (links.get("x") or "").strip():
                links["x"] = url
                prof["links"] = links
        team_links = team.get("links") if isinstance(team.get("links"), dict) else {}
        if not (team_links.get("x") or "").strip():
            team_links["x"] = url
            team["links"] = team_links
        if soc:
            soc["x"] = url
            (soc.setdefault("sources", {}))["x"] = X_SOURCES_LABEL
            soc["updatedAt"] = now
        else:
            social_teams[key] = {"name": team.get("name") or c["name"], "x": url,
                                 "instagram": "", "youtube": "", "mv": "",
                                 "sources": {"x": X_SOURCES_LABEL}, "updatedAt": now}
        stats["socialUpdated"] += 1
        c["applied"] = True
        applied_x[key] = {"name": c["name"], "x": url, "handle": c["handle"],
                          "eventUrl": c.get("eventUrl"), "at": now}
        stats["xApplied"] += 1

    # team_social counts 재계산
    if stats["socialUpdated"]:
        vals = list(social_teams.values())
        social_doc["counts"] = {
            "teams": len(vals),
            "x": sum(1 for t in vals if t.get("x")),
            "instagram": sum(1 for t in vals if t.get("instagram")),
            "youtube": sum(1 for t in vals if t.get("youtube")),
            "mv": sum(1 for t in vals if t.get("mv")),
        }
        social_doc["generatedAt"] = now
    return stats


# --------------------------------------------------------------------------- 요약·후보 파일
def build_candidates_doc(cands: dict, stats: dict, state: dict, source_counts: dict, now: str) -> dict:
    def by_base(rows):
        c = Counter(r["base"] for r in rows)
        return {k: c.get(k, 0) for k in tp.TARGET_BASES} | {"other": sum(v for k, v in c.items() if k not in tp.TARGET_BASES)}

    un = cands.get("unregistered") or []
    tiers = Counter(r["tier"] for r in un)
    xc = cands.get("xCandidates") or []
    strong = [r for r in xc if r.get("status") == "candidate-strong"]
    weak = [r for r in xc if r.get("status") == "candidate-weak"]
    unmatched_x = [r for r in xc if r.get("status") == "unmatched-team"]
    return {
        "schema": 1,
        "generatedAt": now,
        "note": ("T-399 티켓 3사(TIGET·LivePocket·TicketDive) 출연진 보강 후보. "
                 "baseCandidates=빈 거점 후보(자동 반영 가능), xCandidates=공식 X 후보(strong 만 자동 반영·"
                 "weak 는 확인 필요), unregistered=팀 DB 미등록 출연진(신인·미등록 팀 후보)."),
        "sources": source_counts,
        "counts": {
            "observations": cands.get("observations"),
            "noiseDropped": cands.get("noiseDropped"),
            "base": {"candidates": len(cands.get("baseCandidates") or []),
                     "byBase": by_base(cands.get("baseCandidates") or []),
                     "applied": (stats or {}).get("baseApplied", 0)},
            "x": {"strong": len(strong), "weak": len(weak), "unmatched": len(unmatched_x),
                  "conflicts": len(cands.get("xConflicts") or []), "same": cands.get("xSame", 0),
                  "unattributed": cands.get("xUnattributed", 0),
                  "rejectedRemoved": cands.get("xRejectedRemoved", 0),
                  "applied": (stats or {}).get("xApplied", 0)},
            "unregistered": {"total": len(un), "byTier": dict(tiers)},
        },
        "baseCandidates": cands.get("baseCandidates") or [],
        "xCandidates": xc,
        "xConflicts": cands.get("xConflicts") or [],
        "unregisteredCandidates": un,
    }


def candidates_csv_rows(doc: dict) -> list:
    """CSV 열: 팀명 | 구분 | 출연 티켓 페이지 URL | 공식 X URL | 거점 | 근거."""
    rows = [["팀명", "구분", "출연 티켓 페이지 URL", "공식 X URL", "거점", "근거"]]
    for c in doc.get("baseCandidates") or []:
        rows.append([c["name"], "거점 후보", (c.get("sources") or [""])[0], "", c["base"], c["evidence"]])
    for c in doc.get("xCandidates") or []:
        rows.append([c["name"], "공식 X 후보(%s)" % c.get("match"), c.get("eventUrl", ""), c.get("x", ""),
                     c.get("pref", ""), "%s / %s" % (c.get("eventTitle", ""), c.get("eventDate", ""))])
    for r in doc.get("unregisteredCandidates") or []:
        rows.append([r["name"], "미등록(%s)" % r["tier"], (r.get("ticketUrls") or [""])[0],
                     r.get("xCandidate", ""), r.get("baseCandidate", ""),
                     "출연 %d회 · %s~%s · %s" % (r["eventCount"], r.get("firstDate", ""), r.get("lastDate", ""),
                                              ",".join(r.get("sites") or []))])
    return rows


def _csv_cell(x) -> str:
    s = str(x if x is not None else "")
    if any(ch in s for ch in ',"\n'):
        s = '"' + s.replace('"', '""') + '"'
    return s


def write_candidates(path_json, path_csv, doc: dict) -> None:
    Path(path_json).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if path_csv:
        rows = candidates_csv_rows(doc)
        Path(path_csv).write_text("\n".join(",".join(_csv_cell(c) for c in r) for r in rows) + "\n",
                                  encoding="utf-8")


# --------------------------------------------------------------------------- 네트워크 갱신
def refresh_state(state: dict, lp_urls: list, td_urls: list, *,
                  teams_doc: dict | None = None, tiget_events: list | None = None,
                  ttl_hours: float = TTL_HOURS, workers: int = 5, sleep: float = 0.2,
                  time_budget: float = 840.0, max_fetch: int = 0) -> dict:
    """캐시가 오래된 LivePocket·TicketDive 이벤트(및 TD artist)만 골라 갱신."""
    now = time.time()
    cutoff = now - ttl_hours * 3600
    lp_cache = state["events"]["livepocket"]
    td_cache = state["events"]["ticketdive"]
    art_cache = state["artists"]["ticketdive"]

    todo_lp = [u for u in lp_urls if iso_ts((lp_cache.get(u) or {}).get("fetchedAt")) < cutoff]
    todo_td = [u for u in td_urls if iso_ts((td_cache.get(u) or {}).get("fetchedAt")) < cutoff]

    started = time.time()
    lock = threading.Lock()
    counters = {"lp": 0, "td": 0, "artist": 0, "lpErr": 0, "tdErr": 0, "artistErr": 0}

    def budget_left():
        if time_budget and (time.time() - started) > time_budget:
            return False
        if max_fetch and sum(counters[k] for k in ("lp", "td", "artist")) >= max_fetch:
            return False
        return True

    def do_lp(url):
        try:
            html = http_get(url)
            ev = tp.parse_livepocket_event(html)
            ev["fetchedAt"] = now_iso()
            with lock:
                lp_cache[url] = ev
                counters["lp"] += 1
        except urllib.error.HTTPError as exc:
            with lock:
                counters["lpErr"] += 1
                if exc.code == 404:   # 삭제된 이벤트 — TTL 동안 재시도하지 않는다
                    lp_cache[url] = {"fetchedAt": now_iso(), "error": "http_404"}
        except Exception:  # noqa: BLE001
            with lock:
                counters["lpErr"] += 1
        finally:
            time.sleep(sleep)

    def do_td(url):
        try:
            html = http_get(url)
            ev = tp.parse_ticketdive_event(html)
            ev["fetchedAt"] = now_iso()
            with lock:
                td_cache[url] = ev
                counters["td"] += 1
        except urllib.error.HTTPError as exc:
            with lock:
                counters["tdErr"] += 1
                if exc.code == 404:   # 삭제된 이벤트 — TTL 동안 재시도하지 않는다
                    td_cache[url] = {"fetchedAt": now_iso(), "error": "http_404"}
        except Exception:  # noqa: BLE001
            with lock:
                counters["tdErr"] += 1
        finally:
            time.sleep(sleep)

    def do_artist(aid):
        try:
            html = http_get("https://ticketdive.com/artist/" + aid)
            pa = tp.parse_ticketdive_artist(html)
            a = pa.get("artist") or {}
            rec = {"fetchedAt": now_iso(), "name": a.get("name") or "",
                   "createdAt": a.get("createdAt") or "",
                   "related": [[r.get("date", ""), r.get("venue", "")] for r in (pa.get("related") or [])][:20]}
            with lock:
                art_cache[aid] = rec
                counters["artist"] += 1
        except Exception:  # noqa: BLE001
            with lock:
                counters["artistErr"] += 1
        finally:
            time.sleep(sleep)

    def run(pool, fn, items):
        it = iter(items)
        pending = {}
        with cf.ThreadPoolExecutor(max_workers=workers) as ex:
            while True:
                while len(pending) < workers and budget_left():
                    try:
                        u = next(it)
                    except StopIteration:
                        break
                    pending[ex.submit(fn, u)] = u
                if not pending:
                    break
                done, _ = cf.wait(list(pending), return_when=cf.FIRST_COMPLETED)
                for d in done:
                    pending.pop(d, None)

    run(None, do_lp, todo_lp)
    run(None, do_td, todo_td)
    # TD 이벤트 갱신 뒤 미등록 출연진의 artist id 를 모아 artist 페이지만 갱신(createdAt 신호)
    art_ids = artist_ids_for_unmatched(state, tiget_events or [], teams_doc or {})
    todo_art = [a for a in art_ids if iso_ts((art_cache.get(a) or {}).get("fetchedAt")) < cutoff]
    run(None, do_artist, todo_art)

    # 캐시 정리 — 현재 목록에 없는 이벤트는 버린다(작은 상태 유지)
    lp_keep = set(lp_urls)
    td_keep = set(td_urls)
    state["events"]["livepocket"] = {k: v for k, v in lp_cache.items() if k in lp_keep}
    state["events"]["ticketdive"] = {k: v for k, v in td_cache.items() if k in td_keep}
    art_keep = set(art_ids)
    if art_keep:
        state["artists"]["ticketdive"] = {k: v for k, v in art_cache.items() if k in art_keep}
    return {"pending": len(todo_lp) + len(todo_td) + len(todo_art), **counters}


def artist_ids_for_unmatched(state: dict, tiget_events: list, teams_doc: dict) -> list:
    """TD 이벤트에서 미등록 출연진의 artist id 만 모은다(artist.createdAt 신인 신호용)."""
    by_key = team_index((teams_doc or {}).get("teams") or [])
    ids = []
    seen = set()
    for url, ev in ((state.get("events") or {}).get("ticketdive") or {}).items():
        if not isinstance(ev, dict):
            continue
        for st in ev.get("stages") or []:
            for a in st.get("artists") or []:
                if not (isinstance(a, (list, tuple)) and len(a) > 1):
                    continue
                aid, nm = str(a[0]), a[1]
                if not aid or aid in seen:
                    continue
                if tp.norm_name(nm) in by_key:
                    continue
                seen.add(aid)
                ids.append(aid)
    return ids


# --------------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="오시스테 티켓 3사 출연진 보강(T-399)")
    ap.add_argument("--teams", default=str(TEAMS))
    ap.add_argument("--profiles", default=str(PROFILES))
    ap.add_argument("--social", default=str(SOCIAL))
    ap.add_argument("--state", default=str(STATE))
    ap.add_argument("--candidates", default=str(CANDIDATES))
    ap.add_argument("--candidates-csv", default=str(CANDIDATES.with_suffix(".csv")))
    ap.add_argument("--lp-cache", default=str(LP_CACHE))
    ap.add_argument("--td-cache", default=str(TD_CACHE))
    ap.add_argument("--portal", default=str(PORTAL))
    ap.add_argument("--followers", default=str(ROOT / "data" / "idol_member_followers.json"))
    ap.add_argument("--fetch", action="store_true", help="공개 페이지 갱신(네트워크)")
    ap.add_argument("--apply", action="store_true", help="빈 칸 반영 + 상태·후보 파일 쓰기")
    ap.add_argument("--offline", action="store_true", help="네트워크 없이 캐시만 사용")
    ap.add_argument("--candidates-only", action="store_true", help="반영 없이 후보 파일만 갱신")
    ap.add_argument("--summary", action="store_true", help="상태 요약만 출력")
    ap.add_argument("--ttl-hours", type=float, default=TTL_HOURS)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--sleep", type=float, default=0.2)
    ap.add_argument("--time-budget", type=float, default=840.0)
    ap.add_argument("--max-fetch", type=int, default=0)
    args = ap.parse_args(argv)

    state = load_state(args.state)
    teams_doc = load_json(args.teams, {"teams": []})
    profiles_doc = load_json(args.profiles, {"teams": []})
    social_doc = load_json(args.social, {"teams": {}})
    portal_doc = load_json(args.portal, {"events": []})
    tiget_events = tiget_events_from_portal(portal_doc)

    if args.summary:
        print(json.dumps(state.get("lastSummary") or {"message": "no summary yet"}, ensure_ascii=False))
        return 0

    lp_urls = livepocket_urls(load_json(args.lp_cache, {}))
    td_urls = ticketdive_urls(load_json(args.td_cache, {}))
    source_counts = {"lpEvents": len(lp_urls), "tdEvents": len(td_urls), "tigetEvents": len(tiget_events)}

    fetch_rep = None
    if args.fetch and not args.offline:
        fetch_rep = refresh_state(state, lp_urls, td_urls, teams_doc=teams_doc,
                                  tiget_events=tiget_events, ttl_hours=args.ttl_hours,
                                  workers=args.workers, sleep=args.sleep,
                                  time_budget=args.time_budget, max_fetch=args.max_fetch)
        # 중간 취소(시간 초과)로도 캐시가 남도록 fetch 직후 상태를 저장한다
        save_state(args.state, state)
        print("[fetch]", json.dumps(fetch_rep, ensure_ascii=False), flush=True)

    cands = compute_candidates(state, teams_doc, social_doc, tiget_events,
                               state["artists"]["ticketdive"])
    now = now_iso()
    stats = {"baseApplied": 0, "baseHeld": 0, "xApplied": 0, "xSkipped": 0, "baseSkipped": 0,
             "profilesCreated": 0, "socialUpdated": 0, "conflicts": len(cands.get("xConflicts") or [])}

    if args.apply and not args.candidates_only:
        fdoc = load_json(args.followers, {}) or {}
        hold_keys = {tp.norm_name(t.get("name") or "") for t in (fdoc.get("teams") or [])
                     if isinstance(t, dict)}
        stats = apply_fills(profiles_doc, teams_doc, social_doc, cands, state, now,
                            hold_keys=hold_keys)
        if stats["baseApplied"] or stats["xApplied"]:
            Path(args.profiles).write_text(dump_profiles_doc(profiles_doc), encoding="utf-8")
            Path(args.teams).write_text(json.dumps(teams_doc, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8")
            # 🆔 teamId 복사(가산 · 2027-01-02 Phase 1) — team_social.teams{teamKey}.teamId (레지스트리에 없는 키는 그대로).
            try:
                import team_ids as _team_ids
                _team_ids.stamp_team_social_doc(social_doc, _team_ids.load(str(ROOT)))
            except Exception as exc:  # noqa: BLE001 — teamId 없이도 반영은 계속
                print("TICKET_PERFORMERS team_ids skipped %s" % type(exc).__name__)
            Path(args.social).write_text(json.dumps(social_doc, ensure_ascii=False, indent=1) + "\n",
                                         encoding="utf-8")

    doc = build_candidates_doc(cands, stats, state, source_counts, now)
    if args.apply or args.candidates_only:
        write_candidates(args.candidates, args.candidates_csv, doc)
    if args.apply:
        state["lastSummary"] = {**doc["counts"], "stats": stats, "fetch": fetch_rep, "at": now}
        save_state(args.state, state)

    print(json.dumps({"at": now, "sources": source_counts, "counts": doc["counts"], "stats": stats,
                      "fetch": fetch_rep}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
