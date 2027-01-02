#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""멤버 랭킹 웹 사본 2종 — data/idol_member_sns_web.json · data/idol_member_followers_web.json (2027-01-02 Phase 3).

원본은 그대로 둔다.
  · data/idol_member_sns.json — 발행 리포트(data/member_sns_totals_report.json)의 sha256 사슬이 걸려 있고 작성자가 저장소 밖.
  · data/idol_member_followers.json — 팀 랭킹·스냅샷·스크립트(export_sns_targets·build_sns_totals 등) 입력.
웹 프런트(ranking.js · team-card.js)가 읽는 필드만 남긴 **파생 웹 사본**을 sync_idol_stay 가 매 동기화마다 다시 만든다.
P0(idol_teams_web.json · idol_teams_index.json)와 같은 패턴 — 원본 불변, 사본은 compact JSON.

- idol_member_sns_web.json: members[] 에서 **유도 필드 4개 제거** — `total`(=x+ig+tt) · `platforms`(비null에서 유도) ·
  `uncollected` · `badge`. 프런트 참조 0(team-card.js 는 합계를 직접 계산). 나머지(handle·rank·x·instagram·tiktok·
  instagramUrl·tiktokUrl …)와 상위 메타(counts·platformLabels·excluded·notes …)는 그대로.
- idol_member_followers_web.json: members[] 에서 `xUrl`(100% == https://x.com/+handle) · `checkedAt` 제거.
  ★ `team` · `tier` · `category` · `region` · `base` 는 ranking.js 가 멤버 행 필터·렌더에 직접 읽으므로 남긴다(제거 금지).
  teams[] 는 그대로.

바이트 수(report): 웹 사본은 compact separators 로 쓴다.
"""
from __future__ import annotations

import argparse
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# idol_member_sns.json members[] → 웹 사본에서 빼는 유도 필드(프런트 참조 0)
SNS_MEMBER_DROP = ("total", "platforms", "uncollected", "badge")
# idol_member_followers.json members[] → 웹 사본에서 빼는 필드
#   ★ team · tier · category · region · base 는 절대 빼지 않는다(ranking.js 가 직접 읽음).
FOLLOWERS_MEMBER_DROP = ("xUrl", "checkedAt")
FOLLOWERS_MEMBER_KEEP_STRICT = ("team", "tier", "category", "region", "base", "handle", "name", "nameKo", "followers", "photo", "rank", "teamKey")


def _strip(rec: dict, drop) -> dict:
    """레코드에서 drop 필드만 뺀 새 dict(순서 유지)."""
    return {k: v for k, v in rec.items() if k not in drop}


def build_member_sns_web(doc: dict) -> dict:
    """원본 idol_member_sns.json → ranking.js·team-card.js 용 웹 사본(유도 4필드 제거)."""
    out = {}
    for k, v in (doc or {}).items():
        if k == "members" and isinstance(v, list):
            out["members"] = [_strip(m, SNS_MEMBER_DROP) if isinstance(m, dict) else m for m in v]
        else:
            out[k] = v
    return out


def build_member_followers_web(doc: dict) -> dict:
    """원본 idol_member_followers.json → 웹 사본(members[].xUrl · checkedAt 제거 · team/tier/category/region/base 유지)."""
    out = {}
    for k, v in (doc or {}).items():
        if k == "members" and isinstance(v, list):
            out["members"] = [_strip(m, FOLLOWERS_MEMBER_DROP) if isinstance(m, dict) else m for m in v]
        else:
            out[k] = v
    return out


def dump_member_sns_web(doc: dict) -> str:
    return json.dumps(build_member_sns_web(doc), ensure_ascii=False, separators=(",", ":")) + "\n"


def dump_member_followers_web(doc: dict) -> str:
    return json.dumps(build_member_followers_web(doc), ensure_ascii=False, separators=(",", ":")) + "\n"


def _load(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def dump_all(base: str | None = None) -> dict:
    """{파일명: 텍스트} — 원본이 없으면 그 파일은 건너뛴다(빈 dict)."""
    base = base or BASE
    data = os.path.join(base, "data")
    out = {}
    sns = _load(os.path.join(data, "idol_member_sns.json"))
    if isinstance(sns, dict):
        out["idol_member_sns_web.json"] = dump_member_sns_web(sns)
    fol = _load(os.path.join(data, "idol_member_followers.json"))
    if isinstance(fol, dict):
        out["idol_member_followers_web.json"] = dump_member_followers_web(fol)
    return out


def write_all(base: str | None = None) -> list:
    """웹 사본 2종을 data/ 에 쓴다(바뀐 파일 이름 목록 반환 · 멱등)."""
    base = base or BASE
    changed = []
    for name, text in dump_all(base).items():
        path = os.path.join(base, "data", name)
        try:
            with open(path, encoding="utf-8") as fh:
                if fh.read() == text:
                    continue
        except OSError:
            pass
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
        changed.append(name)
    return changed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="멤버 랭킹 웹 사본 2종 생성(idol_member_sns_web · idol_member_followers_web)")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--check", action="store_true", help="파일에 쓰지 않고 크기만 출력")
    args = ap.parse_args(argv)
    texts = dump_all(args.base)
    for name, text in texts.items():
        print("MEMBER_WEB %s bytes=%d gz=%d" % (name, len(text.encode("utf-8")),
                                                len(__import__("gzip").compress(text.encode("utf-8"), 9))))
    if not args.check:
        changed = write_all(args.base)
        print("MEMBER_WEB_WRITTEN changed=%s" % (",".join(changed) if changed else "none"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
