#!/usr/bin/env python3
"""A0(evidence 에만 lit.link 가 있고 links 미연결) 팀에 공식 lit.link·빠진 공식 SNS 링크를 연결한다.

- `evidence` 에 이미 있는 lit.link URL 만 출발점으로 쓴다(새로 검색하지 않음).
- 페이지를 받아 og:title 이 팀 이름과 맞거나(또는 페이지 SNS 핸들/채널이 프로필의 기존 공식 링크와
  겹치면) 그 팀 공식 페이지가 맞는지 확인한 뒤에만 반영한다.
- `links.link` 가 비어 있으면 정규 URL(canonical)을 넣고, `snsIconLinks`·링크 카드에서 확인된
  공식 X/Instagram/YouTube/TikTok 중 아직 없는 키만 보강한다. **기존 값은 절대 덮어쓰지 않는다.**
- 프로필(`data/idol_team_profiles.json`)과 팀 DB(`data/idol_teams.json`)의 links 를 함께 갱신한다
  (사이트가 실제로 읽는 것은 idol_teams.json 이고, 다음 동기화 때 프로필에서 다시 만들어진다).

사용:
  python3 scripts/connect_litlink_links.py --dry-run          # A0 자동 탐지 후 확인만
  python3 scripts/connect_litlink_links.py --apply --sleep 1.2
  python3 scripts/connect_litlink_links.py --apply --only "KAMuRO,Axelight"
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import litlink_parse as lp  # noqa: E402

PROFILES = ROOT / "data" / "idol_team_profiles.json"
TEAMS = ROOT / "data" / "idol_teams.json"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"}

_EVIDENCE_URL_RE = re.compile(r"https?://lit\.link/[A-Za-z0-9_\-/]+", re.I)
_EVIDENCE_SLUG_RE = re.compile(
    r"lit\.link\s*[\(/]\s*(?:[a-z]{2}/)?([A-Za-z0-9_\-]{2,60})", re.I)
_CANONICAL_RE = re.compile(r'<link[^>]+rel="canonical"[^>]+href="(https://lit\.link/[^"]+)"', re.I)


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def extract_litlink_url(evidence: str) -> str:
    """evidence 문자열에서 lit.link URL(또는 슬러그)을 꺼내 후보 URL 로 정규화. 없으면 ''."""
    ev = evidence or ""
    m = _EVIDENCE_URL_RE.search(ev)
    if m:
        return m.group(0).rstrip("/.,;)]")
    m = _EVIDENCE_SLUG_RE.search(ev)
    if not m:
        return ""
    return "https://lit.link/" + m.group(1)


def has_litlink_link(links: dict | None) -> bool:
    for v in (links or {}).values():
        if isinstance(v, str) and "lit.link/" in v:
            return True
    return False


def is_a0(team: dict) -> bool:
    """A0: evidence 에 lit.link 가 있으나 links 에는 lit.link 연결이 없음."""
    return bool(extract_litlink_url(team.get("evidence") or "")) and not has_litlink_link(team.get("links"))


def canonical_url(html: str, fallback: str) -> str:
    m = _CANONICAL_RE.search(html or "")
    return m.group(1).strip() if m else fallback


def add_missing_links(existing: dict | None, parsed: dict, canonical: str):
    """기존 links 를 보존한 채 lit.link(canonical)·빠진 공식 SNS 키만 추가.

    반환: (새 links, added{키: URL}, conflicts[{key, existing, page}])
    """
    links = dict(existing or {})
    added: dict[str, str] = {}
    conflicts: list[dict] = []
    if canonical and not has_litlink_link(links):
        cur_link = (links.get("link") or "").strip()
        if not cur_link:
            links["link"] = canonical
            added["link"] = canonical
        elif lp.norm_name(cur_link) != lp.norm_name(canonical):
            conflicts.append({"key": "link", "existing": cur_link, "page": canonical})
    for kind, url in (parsed.get("sns") or {}).items():
        cur = (links.get(kind) or "").strip()
        if not url:
            continue
        if not cur:
            links[kind] = url
            added[kind] = url
        elif lp.norm_name(cur) != lp.norm_name(url) and kind in lp.SCHEMA_SNS:
            conflicts.append({"key": kind, "existing": cur, "page": url})
    return links, added, conflicts


def http_get(url: str, timeout: int = 30, retries: int = 4, sleep: float = 1.2):
    """순차 GET. 403/429/5xx 는 잠시 쉬었다 재시도 (lit.link 는 연속 요청 시 간헐적 403)."""
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace"), r.geturl()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (403, 429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(sleep * (2 + attempt * 2))
                continue
            raise
        except Exception as e:  # noqa: BLE001
            last = e
            if attempt < retries - 1:
                time.sleep(sleep * (1 + attempt))
                continue
            raise
    raise last  # type: ignore[misc]


def dump_profiles_doc(doc: dict) -> str:
    """idol_team_profiles.json 서식(팀 1개 = 1줄, 2칸 들여쓰기) 유지."""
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


def process_team(team: dict, sleep: float = 1.2) -> dict:
    """A0 팀 1개: evidence URL → 페이지 확인 → 추가할 링크 계산."""
    name = team.get("name") or ""
    evidence_url = extract_litlink_url(team.get("evidence") or "")
    res = {"name": name, "evidenceUrl": evidence_url, "status": "skipped", "reason": None,
           "pageTitle": None, "canonical": None, "identity": None, "added": {}, "conflicts": []}
    if not evidence_url:
        res["reason"] = "no_litlink_in_evidence"
        return res
    try:
        st, html, final_url = http_get(evidence_url, sleep=sleep)
    except urllib.error.HTTPError as e:
        res["status"] = "error"
        res["reason"] = f"http_{e.code}"
        return res
    except Exception as e:  # noqa: BLE001
        res["status"] = "error"
        res["reason"] = f"fetch_error_{type(e).__name__}"
        return res
    time.sleep(sleep)
    parsed = lp.parse_litlink(html)
    canon = canonical_url(html, final_url or evidence_url)
    res["pageTitle"] = parsed.get("title")
    res["canonical"] = canon
    ok = lp.identity_matches(name, team.get("links"), parsed)
    res["identity"] = ok
    if not ok:
        res["status"] = "unverified"
        res["reason"] = "identity_mismatch"
        return res
    links, added, conflicts = add_missing_links(team.get("links"), parsed, canon)
    res["added"] = added
    res["conflicts"] = conflicts
    res["status"] = "ok" if (added or has_litlink_link(links)) else "no_change"
    res["newLinks"] = links
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default=str(PROFILES))
    ap.add_argument("--teams", default=str(TEAMS))
    ap.add_argument("--only", default="", help="쉼표 구분 팀명(비우면 A0 자동 탐지)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sleep", type=float, default=1.2)
    ap.add_argument("--report", default="", help="결과 JSON 저장 경로(선택)")
    args = ap.parse_args(argv)

    prof_path = Path(args.profiles)
    teams_path = Path(args.teams)
    prof_doc = json.loads(prof_path.read_text(encoding="utf-8"))
    teams_doc = json.loads(teams_path.read_text(encoding="utf-8"))
    prof_teams = prof_doc.get("teams") or []
    team_rows = teams_doc.get("teams") or []

    only = [x.strip() for x in args.only.split(",") if x.strip()]
    if only:
        targets = [t for t in prof_teams if t.get("name") in only]
    else:
        targets = [t for t in prof_teams if is_a0(t)]

    results = []
    for t in targets:
        r = process_team(t, sleep=args.sleep)
        results.append(r)
        print(json.dumps({k: r.get(k) for k in ("name", "status", "reason", "pageTitle",
                                                  "canonical", "identity", "added", "conflicts")},
                         ensure_ascii=False), flush=True)
        if args.apply and r.get("status") == "ok" and r.get("newLinks") is not None:
            t["links"] = r["newLinks"]
            row = next((x for x in team_rows if x.get("name") == t.get("name")), None)
            if row is not None:
                row["links"] = dict(r["newLinks"])

    if args.apply and any(r.get("status") == "ok" for r in results):
        prof_path.write_text(dump_profiles_doc(prof_doc), encoding="utf-8")
        teams_path.write_text(json.dumps(teams_doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("[applied] wrote", prof_path.name, "+", teams_path.name, "at", now_iso())

    if args.report:
        Path(args.report).write_text(json.dumps({"at": now_iso(), "results": results},
                                                ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
