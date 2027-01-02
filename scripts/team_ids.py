#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 불변 teamId 레지스트리 — 공용 모듈(표준 라이브러리만 · 네트워크 없음).

규칙(2027-01-02 DB 교통정리 Phase 1 설계안 §4):
- `teamId = "t" + base32(sha1(normKey))[:6]` — 7자, `^t[a-z2-7]{6,}$`.
- **정규화 키(normKey)에서만 유도**한다(원문 표시명이 아니다). 그래서 `SAI ²Rium` 과 `SAI²Rium` 은
  같은 normKey `sai2rium` → 같은 teamId `tcd27sa` 다.
- **불변**: 한 번 발급한 teamId 는 절대 다시 계산하지 않는다 — `scripts/build_team_ids.py` 가
  기존 `data/team_ids.json` 을 읽어 유지하고, 새 키만 해시로 발급한다(충돌 시 해시 1글자 확장).
- `normKey` 는 `sync_idol_stay.norm_team_key` 와 같은 규칙 — NFKC 소문자 후 한글·가나·한자·영숫자만.

레지스트리 문서(`data/team_ids.json`):
  {schema, name, generatedAt, count, counts, note, teams: [
     {teamId, key, name, nameKo?, aliases?, status, mergedInto?, protected?, sources[]}, ...]}
  status: active(idol_teams 에 행 있음) · profile_only(프로필 마스터에만) ·
          merged(다른 teamId 로 흡수 — idol_teams.aliasOf · TEAM_ALIASES 류) · retired(과거 발급 유지) ·
          derived_only(파생 파일에만 — 현재 0)
  protected: 초등학생 보호 플래그(hidePhotosAndMemberX · privacyNotice)가 있는 팀이면 true — 내용은 싣지 않는다.

파생 파일 복사(전부 가산 · 기존 `teamKey` 필드는 그대로, 프런트 무변경):
  각 레코드에 `teamId` 를 넣는다. 키가 merged(별칭 행)면 **정본 teamId 로 해석**해서 넣는다
  (`resolve_team_id`) — 같은 팀은 언제나 같은 teamId 다.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import unicodedata

TEAM_ID_RE = re.compile(r"^t[a-z2-7]{6,}$")
_NORM_RE = re.compile(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+")

# teamId 를 처음 넣은 날(2027-01-02). 일자별 팔로워 스냅샷은 **이 날짜 것부터** teamId 를 복사한다 —
# 그 전 스냅샷은 teamId 개념이 생기기 전의 역사 기록이라 소급해서 고치지 않는다(기존 sha256 고정 테스트 보존).
SNAPSHOT_TEAMID_FROM = "2027-01-02"

REGISTRY_NAME = "team_ids.json"
REGISTRY_SCHEMA = 1
REGISTRY_NAME_ID = "oshiste-team-ids/1"
TEAM_ID_MIN_LEN = 6
STATUSES = ("active", "profile_only", "merged", "retired", "derived_only")
# 파생 레코드에 복사해도 되는(정본) 상태 — data/team_ids.json 불변식 (b)
RESOLVED_STATUSES = ("active", "profile_only", "derived_only")


def norm_key(text) -> str:
    """팀 정규화 키 — NFKC 소문자 후 한글·가나·한자·영숫자만 남긴다(sync_idol_stay.norm_team_key 와 같은 규칙)."""
    s = unicodedata.normalize("NFKC", str(text or "")).lower()
    return _NORM_RE.sub("", s)


def team_id_for_key(key: str, length: int = TEAM_ID_MIN_LEN) -> str:
    """normKey → teamId. sha1 → RFC4648 base32(소문자) → 앞 length 자 + 't'."""
    digest = hashlib.sha1(str(key).encode("utf-8")).digest()
    b32 = base64.b32encode(digest).decode("ascii").lower().rstrip("=")
    return "t" + b32[:max(TEAM_ID_MIN_LEN, int(length))]


def allocate_team_id(key: str, used_ids, start: int = TEAM_ID_MIN_LEN) -> str:
    """충돌하지 않는 새 teamId — 6자에서 시작해 충돌하면 1글자씩 늘린다(결정적)."""
    used = used_ids if isinstance(used_ids, (set, dict)) else set(used_ids or [])
    length = max(TEAM_ID_MIN_LEN, int(start))
    while True:
        tid = team_id_for_key(key, length)
        if tid not in used:
            return tid
        length += 1


def registry_path(base_dir: str | None = None) -> str:
    base = base_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "data", REGISTRY_NAME)


def load_registry(base_dir: str | None = None) -> dict | None:
    """data/team_ids.json 문서(없거나 깨졌으면 None)."""
    try:
        with open(registry_path(base_dir), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get("teams"), list) else None


class Registry:
    """레지스트리 조회 도우미 — key → teamId(merged 는 정본으로 해석) · teamId → 엔트리."""

    def __init__(self, doc: dict):
        self.doc = doc if isinstance(doc, dict) else {}
        self.by_key: dict = {}
        self.by_id: dict = {}
        for entry in self.doc.get("teams") or []:
            if not isinstance(entry, dict):
                continue
            tid, key = entry.get("teamId"), entry.get("key")
            if tid:
                self.by_id[tid] = entry
            if key:
                self.by_key[key] = entry

    def own_id(self, key) -> str | None:
        entry = self.by_key.get(key)
        return entry.get("teamId") if entry else None

    def resolve_team_id(self, key) -> str | None:
        """key → 정본 teamId. merged(별칭)면 mergedInto 를 따라가고, 사이클은 안전하게 끊는다."""
        entry = self.by_key.get(key)
        seen = set()
        while entry is not None:
            tid = entry.get("teamId")
            nxt = entry.get("mergedInto")
            if entry.get("status") != "merged" or not nxt or tid in seen:
                return tid
            seen.add(tid)
            entry = self.by_id.get(nxt)
        return None

    def status(self, key) -> str | None:
        entry = self.by_key.get(key)
        return entry.get("status") if entry else None

    def __len__(self) -> int:
        return len(self.by_key)


def load(base_dir: str | None = None) -> Registry | None:
    """편의 함수 — 레지스트리 파일이 없으면 None(스탬프 함수들은 None 이면 조용히 아무것도 안 한다)."""
    doc = load_registry(base_dir)
    return Registry(doc) if doc else None


# --------------------------------------------------------------------------- 레코드 스탬프(팀)

def _put_team_id(rec: dict, tid: str | None, after: str | None = None) -> tuple[dict, bool]:
    """rec 에 teamId 를 넣은 새 dict 를 돌려준다(이미 같은 값이면 그대로). after 필드 뒤에 끼워 넣는다."""
    if not tid or not isinstance(rec, dict):
        return rec, False
    if rec.get("teamId") == tid:
        return rec, False
    out = {}
    inserted = False
    for k, v in rec.items():
        if k == "teamId":
            continue
        out[k] = v
        if after is not None and k == after and not inserted:
            out["teamId"] = tid
            inserted = True
    if not inserted:
        out["teamId"] = tid
    return out, True


def stamp_records(records, reg: Registry | None, key_field: str | None = "teamKey") -> int:
    """리스트 레코드들에 teamId 를 복사한다(제자리 수정). 반환 = 바뀐 레코드 수.

    key_field 가 None 이면 호출자가 key_of 로 지정한 dict 매핑을 써야 한다(아래 stamp_key_dict).
    레지스트리에 없는 키는 건드리지 않는다(호출 측이 build_team_ids 로 먼저 등록한다).
    """
    if reg is None or not isinstance(records, list):
        return 0
    changed = 0
    for i, rec in enumerate(records):
        if not isinstance(rec, dict) or not key_field:
            continue
        key = norm_key(rec.get(key_field) or "")
        if not key:
            continue
        new, did = _put_team_id(rec, reg.resolve_team_id(key), after=key_field if key_field in rec else None)
        if did:
            records[i] = new
            changed += 1
    return changed


def stamp_key_dict(mapping, reg: Registry | None, key_of=None) -> int:
    """{teamKey: record} 딕셔너리의 각 레코드에 teamId 를 복사한다(키 자체는 그대로)."""
    if reg is None or not isinstance(mapping, dict):
        return 0
    changed = 0
    for k, rec in list(mapping.items()):
        if not isinstance(rec, dict):
            continue
        key = norm_key(key_of(k, rec) if key_of else k)
        if not key:
            continue
        new, did = _put_team_id(rec, reg.resolve_team_id(key), after="teamKey" if "teamKey" in rec else None)
        if did:
            mapping[k] = new
            changed += 1
    return changed


# --------------------------------------------------------------------------- 파일별 스탬프

def stamp_followers_doc(doc: dict, reg: Registry | None) -> int:
    """idol_member_followers.json — teams[].teamId · members[].teamId."""
    if not isinstance(doc, dict):
        return 0
    return (stamp_records(doc.get("teams"), reg, "teamKey")
            + stamp_records(doc.get("members"), reg, "teamKey"))


def stamp_sns_totals_doc(doc: dict, reg: Registry | None) -> int:
    """idol_sns_totals.json — teams[].teamId."""
    if not isinstance(doc, dict):
        return 0
    return stamp_records(doc.get("teams"), reg, "teamKey")


def stamp_team_social_doc(doc: dict, reg: Registry | None) -> int:
    """team_social.json — teams{teamKey: rec}.teamId (딕셔너리 키는 teamKey 유지)."""
    if not isinstance(doc, dict):
        return 0
    return stamp_key_dict(doc.get("teams"), reg)


def stamp_team_videos_doc(doc: dict, reg: Registry | None) -> int:
    """team_videos.json — teams[].teamId."""
    if not isinstance(doc, dict):
        return 0
    return stamp_records(doc.get("teams"), reg, "teamKey")


def stamp_cheki_doc(doc: dict, reg: Registry | None) -> int:
    """team_cheki_prices.json — teams{teamKey: rec}.teamId."""
    if not isinstance(doc, dict):
        return 0
    return stamp_key_dict(doc.get("teams"), reg)


def stamp_anniversary_doc(doc: dict, reg: Registry | None) -> int:
    """anniversary_team_perf.json — teams{teamKey: rec}.teamId."""
    if not isinstance(doc, dict):
        return 0
    return stamp_key_dict(doc.get("teams"), reg)


def stamp_rookies_doc(doc: dict, reg: Registry | None) -> int:
    """idol_rookies.json — events[].teamId (teamKey 는 별칭일 수 있어 정본으로 해석)."""
    if not isinstance(doc, dict):
        return 0
    return stamp_records(doc.get("events"), reg, "teamKey")


def snapshot_needs_team_id(snap: dict, date: str | None = None) -> bool:
    """이 스냅샷에 teamId 를 복사해야 하나 — 날짜가 SNAPSHOT_TEAMID_FROM 이상일 때만."""
    d = str(date or (snap or {}).get("date") or "")
    return d >= SNAPSHOT_TEAMID_FROM


def stamp_snapshot_doc(snap: dict, reg: Registry | None, handle_team: dict | None = None,
                       date: str | None = None) -> int:
    """follower_snapshots/<date>.json — teams{teamKey: rec} · members{handle: rec} 에 teamId.

    스냅샷 members 레코드는 핸들 키라 teamKey 가 없다 → handle_team(핸들→teamKey) 로 찾는다.
    handle_team 이 없으면 스냅샷 teams[].members(핸들 목록)로 거꾸로 만든다.
    SNAPSHOT_TEAMID_FROM 이전 날짜 스냅샷은 건드리지 않는다.
    """
    if not isinstance(snap, dict) or reg is None or not snapshot_needs_team_id(snap, date):
        return 0
    changed = stamp_key_dict(snap.get("teams"), reg)
    h2t = {}
    for tk, rec in (snap.get("teams") or {}).items():
        if isinstance(rec, dict):
            for h in rec.get("members") or []:
                h2t.setdefault(str(h).strip().lower(), tk)
    # 스냅샷 자체 teams[].members 로 못 찾는 핸들만 현재 매핑(handle_team)으로 채운다.
    for h, tk in (handle_team or {}).items():
        h2t.setdefault(str(h).strip().lower(), tk)
    changed += stamp_key_dict(snap.get("members"), reg, key_of=lambda h, rec: h2t.get(str(h).strip().lower(), ""))
    return changed
