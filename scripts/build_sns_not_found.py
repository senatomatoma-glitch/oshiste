#!/usr/bin/env python3
"""🧹 오시스테 죽은 SNS 링크(not_found 확정) 목록 빌더 — data/sns_not_found.json

수집 결과에서 `status == "not_found"` 로 **확정된 URL만** 모아 `data/sns_not_found.json` 을 만든다.
`assets/team-card.js` 가 팀 모달을 열 때 이 목록을 lazy fetch 해서
  · `team`   → 팀 공식 SNS 아이콘 버튼(X · Instagram · YouTube · TikTok, `snsLinksFor`·`renderLinks`)
  · `member` → 멤버 카드 개인 SNS 아이콘(Instagram · TikTok, `memberSnsIconRow`)
에서 같은 URL 의 아이콘을 숨긴다.

원칙 (2026-12-31 세나님 지시 #118766~#118800 · #118821)
- **확정 not_found 만 숨긴다** — ok · pending · failed · private · gated(계정 존재가 확인된 209002) 는 넣지 않는다.
- 오기 교정으로 살아난 URL(팀 TikTok batch2 `corrections` 의 new_status=ok)은 dead 목록에서 뺀다.
- 같은 URL 이 ok 와 not_found 양쪽에 있으면 모순이므로 빌드를 멈춘다.
- URL 은 https://www.instagram.com/<handle>/ · https://www.tiktok.com/@<handle> 형태로 정규화·중복 제거하고,
  team-card.js 의 `snsUrlKey` 와 같은 규칙(소문자 · scheme/www/쿼리/끝 슬래시 제거)으로 비교한다.

입력 (모두 표준 라이브러리 · 네트워크 없음 · 읽기 전용):
  --member-ig  미유 멤버 개인 IG 결과 (items[].name/team/instagram_url/status)
  --member-tt  파이썬 멤버 개인 TikTok 결과 (results[].tiktok_url/status)
  --team-ig    미유 팀 공식 IG 결과 (items[].team/url/status)
  --team-tt    파이썬 팀 공식 TikTok 결과 (results[].team/tiktok_url/status)
  --team-tt-corrections  팀 TikTok batch2 결과(선택) — corrections.results[].old_tiktok_url 중 new_status=ok 제외
  --out        data/sns_not_found.json
  --report     (선택) 검증 요약 JSON
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

JST = datetime.timezone(datetime.timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEAMS = ROOT / "data" / "idol_teams.json"
DEFAULT_SOCIAL = ROOT / "data" / "team_social.json"

SCHEMA = "oshiste-sns-not-found/1"
SCOPES = ("member", "team")
PLATFORMS = ("instagram", "tiktok")   # X · YouTube 는 not_found 판정 수집 대상이 없다


def now_jst() -> str:
    return datetime.datetime.now(JST).isoformat(timespec="seconds")


def norm_key(url: str) -> str:
    """team-card.js `snsUrlKey` 와 같은 규칙 — 비교용 키."""
    s = str(url or "").strip().lower()
    if not re.match(r"^https?://", s):
        return ""
    s = re.sub(r"^https?://", "", s)
    s = re.sub(r"^www\.", "", s)
    s = re.sub(r"[?#].*$", "", s)
    return s.rstrip("/")


def canonical_url(platform: str, url: str) -> str:
    """표시·보관용 정규 URL. 키가 비면 빈 문자열."""
    key = norm_key(url)
    if not key:
        return ""
    if platform == "instagram":
        handle = key.split("instagram.com/", 1)[-1].strip("/")
        return f"https://www.instagram.com/{handle}/" if handle else ""
    if platform == "tiktok":
        handle = key.split("tiktok.com/", 1)[-1].strip("/")
        if handle and not handle.startswith("@"):
            handle = "@" + handle
        return f"https://www.tiktok.com/{handle}" if handle else ""
    return ""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _rows(doc, list_key: str):
    if isinstance(doc, list):
        return doc
    rows = doc.get(list_key)
    if not isinstance(rows, list):
        raise ValueError(f"missing list '{list_key}'")
    return rows


def collect_status_urls(rows, url_field: str, status_field: str = "status"):
    """(not_found_urls, ok_urls, status_counts) — 행 단위."""
    nf, ok, counts = [], set(), Counter()
    for r in rows:
        if not isinstance(r, dict):
            continue
        st = str(r.get(status_field) or "")
        counts[st] += 1
        key = norm_key(r.get(url_field) or "")
        if not key:
            continue
        if st == "not_found":
            nf.append((key, str(r.get(url_field) or "")))
        elif st == "ok":
            ok.add(key)
    return nf, ok, counts


def dedupe_canonical(pairs, platform):
    """key 기준 중복 제거 → 정규 URL 리스트(정렬)."""
    seen = {}
    for key, raw in pairs:
        if key in seen:
            continue
        cu = canonical_url(platform, raw) or canonical_url(platform, "https://" + key)
        if cu:
            seen[key] = cu
    return [seen[k] for k in sorted(seen)]


def repo_link_index(teams_doc: dict, social_doc: dict):
    """현재 레포 데이터에서 실제로 그려지는 멤버·팀 URL 집합(매칭 검증용)."""
    member = {"instagram": set(), "tiktok": set()}
    team = {"instagram": set(), "tiktok": set()}
    social = social_doc.get("teams") or {}
    for t in teams_doc.get("teams") or []:
        for m in (t.get("memberProfiles") or []):
            if m.get("instagramUrl"):
                member["instagram"].add(norm_key(m["instagramUrl"]))
            if m.get("tiktokUrl"):
                member["tiktok"].add(norm_key(m["tiktokUrl"]))
        norm = re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "",
                      str(t.get("name") or "").lower())
        soc = social.get(norm) or {}
        links = t.get("links") or {}
        for plat in ("instagram", "tiktok"):
            u = (soc.get(plat) if isinstance(soc, dict) else "") or links.get(plat) or ""
            if u:
                team[plat].add(norm_key(u))
    return member, team


def build(member_ig_doc, member_tt_doc, team_ig_doc, team_tt_doc, team_tt_corr_doc=None,
          teams_doc=None, social_doc=None):
    sources = {}
    pools = {}   # (scope, plat) -> {"nf": [...], "ok": set(), "excluded": [...]}
    counts_raw = {}

    def add_scope(scope, plat, rows, url_field, source_meta):
        nf, ok, st_counts = collect_status_urls(rows, url_field)
        pools[(scope, plat)] = {"nf": nf, "ok": ok}
        counts_raw[f"{scope}.{plat}"] = dict(st_counts)
        sources[f"{scope}.{plat}"] = source_meta

    # member instagram
    ig_rows = _rows(member_ig_doc, "items")
    add_scope("member", "instagram", ig_rows, "instagram_url", {
        "file": "result_미유_member_ig_2026-12-30.json",
        "collectedAt": member_ig_doc.get("collectedAt"), "source": member_ig_doc.get("source"),
        "rows": len(ig_rows), "status": dict(Counter(str(r.get("status") or "") for r in ig_rows)),
    })
    # member tiktok
    tt_rows = _rows(member_tt_doc, "results")
    add_scope("member", "tiktok", tt_rows, "tiktok_url", {
        "file": (member_tt_doc.get("meta") or {}).get("file") or "result_python_member_tiktok_2026-12-30.json",
        "rows": len(tt_rows), "status": dict(Counter(str(r.get("status") or "") for r in tt_rows)),
    })
    # team instagram
    tig_rows = _rows(team_ig_doc, "items")
    add_scope("team", "instagram", tig_rows, "url", {
        "file": "result_미유_ig_2026-12-30.json",
        "collectedAt": team_ig_doc.get("collectedAt"), "source": team_ig_doc.get("source"),
        "rows": len(tig_rows), "status": dict(Counter(str(r.get("status") or "") for r in tig_rows)),
    })
    # team tiktok (교정으로 살아난 팀 제외)
    ttt_rows = _rows(team_tt_doc, "results")
    fixed = set()
    fixed_teams = []
    if team_tt_corr_doc:
        for c in ((team_tt_corr_doc.get("corrections") or {}).get("results") or []):
            if str(c.get("new_status") or "") == "ok":
                old = norm_key(c.get("old_tiktok_url") or "")
                if old:
                    fixed.add(old)
                    fixed_teams.append({"team": c.get("team"), "old": c.get("old_tiktok_url"),
                                        "new": c.get("new_tiktok_url")})
    add_scope("team", "tiktok", ttt_rows, "tiktok_url", {
        "file": "result_python_tiktok_2026-12-30.json",
        "rows": len(ttt_rows), "status": dict(Counter(str(r.get("status") or "") for r in ttt_rows)),
        "correctionsExcluded": len(fixed_teams),
    })

    # 교정으로 살아난 URL · ok 와 모순되는 URL 제거 + 검증
    out = {s: {p: [] for p in PLATFORMS} for s in SCOPES}
    problems = []
    detail = {}
    for scope in SCOPES:
        for plat in PLATFORMS:
            pool = pools[(scope, plat)]
            pairs, removed_fixed, conflicts = [], [], []
            for key, raw in pool["nf"]:
                if scope == "team" and plat == "tiktok" and key in fixed:
                    removed_fixed.append(raw)
                    continue
                if key in pool["ok"]:
                    conflicts.append(raw)
                    continue
                pairs.append((key, raw))
            if conflicts:
                problems.append(f"{scope}.{plat}: not_found and ok both contain {sorted(set(conflicts))[:5]}")
            out[scope][plat] = dedupe_canonical(pairs, plat)
            detail[f"{scope}.{plat}"] = {
                "not_found_rows": len(pool["nf"]),
                "unique_dead_urls": len(out[scope][plat]),
                "excluded_corrected": len(removed_fixed),
                "conflict_ok": len(conflicts),
            }
            if removed_fixed and scope == "team" and plat == "tiktok":
                detail[f"{scope}.{plat}"]["excluded_corrected_teams"] = fixed_teams

    if problems:
        raise ValueError("; ".join(problems))

    # 레포 데이터(idol_teams.json · team_social.json)와 대조 — 실제로 그려지는 URL 이 몇 개인지
    repo_stats = {}
    if teams_doc is not None and social_doc is not None:
        member_idx, team_idx = repo_link_index(teams_doc, social_doc)
        for scope in SCOPES:
            for plat in PLATFORMS:
                idx = (member_idx if scope == "member" else team_idx)[plat]
                urls = out[scope][plat]
                matched = [u for u in urls if norm_key(u) in idx]
                unmatched = [u for u in urls if norm_key(u) not in idx]
                repo_stats[f"{scope}.{plat}"] = {
                    "dead_urls": len(urls), "inRepoNow": len(matched), "notInRepo": len(unmatched),
                    "notInRepoUrls": unmatched,
                }

    doc = {
        "schema": SCHEMA,
        "version": 1,
        "generatedAt": now_jst(),
        "note": ("🧹 죽은 SNS 링크(not_found 확정) 자동 숨김 목록. 수집 결과에서 status=not_found 로 확정된 URL만 담는다 "
                 "(ok · pending · failed · private · 계정 존재가 확인된 gated 는 넣지 않는다 · 오기 교정으로 살아난 URL 제외). "
                 "team-card.js 가 팀 모달을 열 때 lazy fetch 해서 team=팀 공식 아이콘 버튼, member=멤버 카드 개인 아이콘을 "
                 "같은 URL 이면 숨긴다."),
        "matchRule": "team-card.js snsUrlKey — 소문자 · scheme/www/쿼리/끝 슬래시 제거 후 비교",
        "platforms": list(PLATFORMS),
        "scopes": list(SCOPES),
        "sources": sources,
        "counts": {
            "member": {p: len(out["member"][p]) for p in PLATFORMS},
            "team": {p: len(out["team"][p]) for p in PLATFORMS},
            "total": {p: len(out["member"][p]) + len(out["team"][p]) for p in PLATFORMS},
        },
        "member": out["member"],
        "team": out["team"],
    }
    report = {
        "generatedAt": doc["generatedAt"],
        "counts": doc["counts"],
        "detail": detail,
        "rawStatusCounts": counts_raw,
        "repoMatch": repo_stats,
    }
    return doc, report


def main():
    ap = argparse.ArgumentParser(description="오시스테 죽은 SNS 링크(not_found 확정) 목록 빌더")
    ap.add_argument("--member-ig", required=True)
    ap.add_argument("--member-tt", required=True)
    ap.add_argument("--team-ig", required=True)
    ap.add_argument("--team-tt", required=True)
    ap.add_argument("--team-tt-corrections", default="")
    ap.add_argument("--teams", default=str(DEFAULT_TEAMS))
    ap.add_argument("--social", default=str(DEFAULT_SOCIAL))
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", default="")
    args = ap.parse_args()

    paths = {
        "member_ig": Path(args.member_ig), "member_tt": Path(args.member_tt),
        "team_ig": Path(args.team_ig), "team_tt": Path(args.team_tt),
    }
    corr = Path(args.team_tt_corrections) if args.team_tt_corrections else None
    teams_doc = load_json(Path(args.teams)) if Path(args.teams).exists() else None
    social_doc = load_json(Path(args.social)) if Path(args.social).exists() else None

    doc, report = build(
        load_json(paths["member_ig"]), load_json(paths["member_tt"]),
        load_json(paths["team_ig"]), load_json(paths["team_tt"]),
        load_json(corr) if corr else None, teams_doc, social_doc,
    )
    report["inputs"] = {
        k: {"file": p.name, "bytes": p.stat().st_size, "sha256": sha256_file(p)[:16] + "…"}
        for k, p in paths.items()
    }
    if corr:
        report["inputs"]["team_tt_corrections"] = {
            "file": corr.name, "bytes": corr.stat().st_size, "sha256": sha256_file(corr)[:16] + "…"}

    out_path = Path(args.out)
    out_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.report:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(out_path), "counts": doc["counts"], "detail": report["detail"]},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
