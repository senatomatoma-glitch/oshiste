#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""프로필 스테이징 이미지 중복 정리 — `data/team_profiles_state/images/` ↔ `assets/teams/` (2027-01-02 Phase 3).

배경: `oshiste_auto_merge.py` 가 스테이징 이미지를 `assets/teams/` 로 **복사(copy)** 만 해 왔다(2027-01-02 부터 move).
그래서 라이브 `assets/teams/<f>` 와 **바이트가 완전히 같은 사본**이 스테이징에 수천 장 남아 있었다.

규칙(기본은 dry-run — `--apply` 로만 지운다)
  삭제 후보 = 다음을 **모두** 만족하는 스테이징 파일
    1. 같은 이름의 파일이 `assets/teams/` 에 있다
    2. 크기와 md5 가 같다(바이트 동일 — 라이브 사본이 그대로 남으므로 잃는 정보 0)
    3. 병합 대기(pending) 중인 스테이징 페이로드의 사진이 아니다
       — `enriched_profiles.json` 의 팀 중 `idol_team_profiles.json` 에 아직 없는 팀(= 나중에 병합될 수 있는 팀)의 `photo`.
         이 사진을 지우면 `oshiste_auto_merge.py` 가 `photo_file_missing` 으로 보류하므로 절대 건드리지 않는다.
  그 밖은 보존 목록(`kept`)에 이유와 함께 남긴다:
    - `pending_staged_payload` — 병합 대기 팀의 사진
    - `md5_differs` — 같은 이름이지만 내용이 다르다(라이브 판이 최신 — 스테이징은 손대지 않는다)
    - `not_in_live_assets` — `assets/teams/` 에 같은 이름이 없다(스테이징 전용 사진)

  사후 가드: `--apply` 뒤 스테이징에 남은 「assets 와 md5 동일」 파일은 **pending 보호분뿐** 이어야 한다.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _pending_photos(base: str) -> set:
    """병합 대기(라이브 프로필에 아직 없는) 스테이징 팀의 사진 basename 집합."""
    staged_path = os.path.join(base, "data", "team_profiles_state", "enriched_profiles.json")
    prof_path = os.path.join(base, "data", "idol_team_profiles.json")
    try:
        with open(staged_path, encoding="utf-8") as fh:
            staged = json.load(fh).get("teams") or {}
        with open(prof_path, encoding="utf-8") as fh:
            prof = json.load(fh)
    except (OSError, ValueError):
        return set()
    import unicodedata

    def norm(s):
        return unicodedata.normalize("NFKC", str(s or "")).strip().lower().replace(" ", "").replace("\u3000", "")

    live = {norm(t.get("name")) for t in (prof.get("teams") or []) if isinstance(t, dict)}
    items = staged.values() if isinstance(staged, dict) else staged
    out = set()
    for rec in items:
        if not isinstance(rec, dict) or not rec.get("photo"):
            continue
        if norm(rec.get("name")) in live:
            continue  # 이미 라이브 — 병합 끝, 사진 더 필요 없음
        out.add(os.path.basename(str(rec["photo"])))
    return out


def scan(base: str | None = None) -> dict:
    """삭제 후보/보존 목록 계산(파일 변경 없음)."""
    base = base or BASE
    staging_dir = os.path.join(base, "data", "team_profiles_state", "images")
    assets_dir = os.path.join(base, "assets", "teams")
    report = {"staging": 0, "assets": 0, "candidates": [], "kept": [], "pendingProtected": 0}
    if not os.path.isdir(staging_dir):
        return report
    pending = _pending_photos(base)
    report["assets"] = len(os.listdir(assets_dir)) if os.path.isdir(assets_dir) else 0
    for name in sorted(os.listdir(staging_dir)):
        src = os.path.join(staging_dir, name)
        if not os.path.isfile(src):
            continue
        report["staging"] += 1
        dst = os.path.join(assets_dir, name)
        if not os.path.isfile(dst):
            report["kept"].append({"name": name, "reason": "not_in_live_assets", "bytes": os.path.getsize(src)})
            continue
        same_size = os.path.getsize(src) == os.path.getsize(dst)
        if not same_size or _md5(src) != _md5(dst):
            report["kept"].append({"name": name, "reason": "md5_differs", "bytes": os.path.getsize(src)})
            continue
        if name in pending:
            report["pendingProtected"] += 1
            report["kept"].append({"name": name, "reason": "pending_staged_payload", "bytes": os.path.getsize(src)})
            continue
        report["candidates"].append({"name": name, "bytes": os.path.getsize(src)})
    return report


def dup_after(base: str, pending_only: bool = True) -> int:
    """남은 스테이징 파일 중 assets 와 md5 가 같은 것의 수(pending 보호분 제외)."""
    base = base or BASE
    staging_dir = os.path.join(base, "data", "team_profiles_state", "images")
    assets_dir = os.path.join(base, "assets", "teams")
    pending = _pending_photos(base) if pending_only else set()
    n = 0
    for name in os.listdir(staging_dir):
        if pending_only and name in pending:
            continue
        src, dst = os.path.join(staging_dir, name), os.path.join(assets_dir, name)
        if os.path.isfile(src) and os.path.isfile(dst) and os.path.getsize(src) == os.path.getsize(dst) \
                and _md5(src) == _md5(dst):
            n += 1
    return n


def apply(base: str | None = None) -> dict:
    """후보를 지운다 → 사후 가드(남은 md5 중복 = 0, pending 보호분 제외)."""
    base = base or BASE
    rep = scan(base)
    deleted = 0
    deleted_bytes = 0
    staging_dir = os.path.join(base, "data", "team_profiles_state", "images")
    for c in rep["candidates"]:
        try:
            os.remove(os.path.join(staging_dir, c["name"]))
            deleted += 1
            deleted_bytes += c["bytes"]
        except OSError:
            pass
    rep["deleted"] = deleted
    rep["deletedBytes"] = deleted_bytes
    rep["dupAfter"] = dup_after(base)
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="프로필 스테이징 이미지 중복(assets/teams 와 md5 동일) 정리 — 기본 dry-run")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--apply", action="store_true", help="실제로 삭제")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rep = apply(args.base) if args.apply else scan(args.base)
    reasons = collections.Counter(k["reason"] for k in rep["kept"])
    cand_bytes = sum(c["bytes"] for c in rep["candidates"])
    if args.json:
        out = {k: v for k, v in rep.items()}
        out["candidateBytes"] = cand_bytes
        print(json.dumps(out, ensure_ascii=False))
        return 0
    print("PRUNE_PROFILE_STAGING mode=%s staging=%d assets=%d candidates=%d bytes=%d (%.2fMB) kept=%d %s%s" % (
        "apply" if args.apply else "dry-run", rep["staging"], rep["assets"],
        rep["deleted"] if args.apply else len(rep["candidates"]),
        rep["deletedBytes"] if args.apply else cand_bytes,
        (rep["deletedBytes"] if args.apply else cand_bytes) / 1048576.0,
        len(rep["kept"]), dict(reasons),
        (" dupAfter=%d" % rep["dupAfter"]) if args.apply else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
