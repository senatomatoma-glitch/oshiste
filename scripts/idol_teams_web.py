#!/usr/bin/env python3
"""idol_teams.json 파생 웹 사본(idol_teams_web.json) · 오시 보드용 팀 인덱스(idol_teams_index.json).

원본 data/idol_teams.json 은 그대로 둔다 — scripts/connect_litlink_links.py · idol_extra_sources.py ·
idol_korea_sources.py 가 evidence 를 읽고, 테스트·동기화 스크립트가 photoSource·photoSourceUrl 등을 쓴다.
웹 프런트가 실제로 읽는 필드만 담은 파생 사본을 sync_idol_stay.py 가 매 동기화마다 함께 다시 만든다.

- data/idol_teams_web.json   : team-card.js(팀 프로필 모달)가 읽는 필드만 남긴다.
- data/idol_teams_index.json : oshi-board.js(오시 게시판)가 읽는 name · nameKo · photo 3개만.
"""
from __future__ import annotations

import json

import team_ids

# team-card.js 가 읽는 팀 필드 전수(2027-01-02 코드 확인).
#  - 표시: name · nameKo · photo · bioJa · bio · base · baseKo · members · membersKo ·
#          memberProfiles · links · category · gender · genres · target_type
#  - team-card.js 내부 로직: aliases(별칭 매칭) · hidePhotosAndMemberX · privacyNotice(초등학생 보호)
#    · memberCount(1인 솔로 판정) · sources/eventCount(모달 데이터와 함께 유지)
#  - 제외: evidence · photoSource · photoSourceUrl · aliasOf · subUnits ·
#          팀 레코드의 excludeFromRanking/excludeFromPromotion (웹 프런트가 읽지 않음)
WEB_TEAM_FIELDS = (
    "name", "nameKo", "photo", "bioJa", "bio", "base", "baseKo",
    "members", "membersKo", "memberProfiles", "links",
    "category", "gender", "genres", "target_type",
    "sources", "eventCount",
    "aliases", "hidePhotosAndMemberX", "privacyNotice", "memberCount",
)

# memberProfiles 원소에서 team-card.js 가 읽는 필드만(photoSource·photoSourceUrl·role 은 웹 미사용 → 제외).
WEB_MEMBER_FIELDS = (
    "name", "nameKo", "photo", "xUrl", "instagramUrl", "tiktokUrl", "showroomUrl",
    "excludeFromRanking", "excludeFromPromotion",
)

# oshi-board.js 가 읽는 필드 3개(2027-01-02 코드 확인: team.name · team.nameKo · team.photo).
INDEX_TEAM_FIELDS = ("name", "nameKo", "photo")

# planner.js(플래너 페이지)가 실제로 읽는 필드만 — 2027-01-02 grep 전수.
#  읽음: catKo·catJa·regionKo·regionJa(탭) · artistKo/Ja·tourKo/Ja·venueKo/Ja·timeKo/Ja·t0·t1·allday·nook·map·cal·t1Verified.
#  참조 0(뺀다): cat · region · endAt · detailUrl · organizerUrl · organizerName · priceJpy · ticketUrl · saleStart ·
#               ticketSales · saleEnd · validFrom · walkIn · walkInNoteJa · walkInNoteKo · soldOut.
PLANNER_WEB_FIELDS = (
    "id", "catKo", "catJa", "regionKo", "regionJa", "start", "end",
    "artistKo", "artistJa", "tourKo", "tourJa", "venueKo", "venueJa",
    "timeKo", "timeJa", "t0", "t1", "allday", "nook", "map", "cal", "t1Verified",
)


def _copy_fields(src: dict, fields) -> dict:
    """fields 순서대로, src 에 실제로 있는 키만 복사한다(null 값도 그대로 유지 — 표시 의미 보존)."""
    out = {}
    for key in fields:
        if key in src:
            out[key] = src[key]
    return out


def build_teams_web(teams_doc: dict) -> dict:
    """원본 팀 문서 → team-card.js 모달용 사본 문서."""
    teams = []
    for team in teams_doc.get("teams") or []:
        if not isinstance(team, dict):
            continue
        item = _copy_fields(team, WEB_TEAM_FIELDS)
        members = item.get("memberProfiles")
        if isinstance(members, list):
            item["memberProfiles"] = [
                _copy_fields(m, WEB_MEMBER_FIELDS) for m in members if isinstance(m, dict)
            ]
        teams.append(item)
    doc = {"schema": teams_doc.get("schema", 1)}
    if "generatedAt" in teams_doc:
        doc["generatedAt"] = teams_doc["generatedAt"]
    if "note" in teams_doc:
        doc["note"] = teams_doc["note"]
    if "counts" in teams_doc:
        doc["counts"] = teams_doc["counts"]
    doc["teams"] = teams
    return doc


def build_teams_index(teams_doc: dict) -> dict:
    """원본 팀 문서 → oshi-board.js 용 초경량 인덱스(name · nameKo · photo)."""
    teams = []
    for team in teams_doc.get("teams") or []:
        if not isinstance(team, dict) or not team.get("name"):
            continue
        teams.append(_copy_fields(team, INDEX_TEAM_FIELDS))
    doc = {"schema": teams_doc.get("schema", 1)}
    if "generatedAt" in teams_doc:
        doc["generatedAt"] = teams_doc["generatedAt"]
    doc["teams"] = teams
    return doc


def dump_teams_web(teams_doc: dict) -> str:
    return json.dumps(build_teams_web(teams_doc), ensure_ascii=False, separators=(",", ":")) + "\n"


def dump_teams_index(teams_doc: dict) -> str:
    return json.dumps(build_teams_index(teams_doc), ensure_ascii=False, separators=(",", ":")) + "\n"


def build_team_alias_index(teams_doc: dict) -> dict:
    """팀 별칭 정규화 키 → 정본 정규화 키 (2027-01-02 배지 누락 수정).

    team-card.js 의 출연 칩 랭킹 배지(chipRankInfo)는 data/idol_member_followers_web.json 의
    팀 레코드를 정규화 이름(teamKey·name)으로만 찾았다 — 그래서 프로필 aliases/별칭 행(aliasOf)으로
    연결된 카드 라벨(예: 大阪24区ガールズ～2027お正月特別編成～)은 정본 팀(大阪24区ガールズ)의 랭킹이
    있어도 배지가 빠졌다. 무거운 idol_teams_web.json(3.6MB)을 추가로 받지 않도록, 별칭→정본 키만 담은
    작은 인덱스를 teams_doc(idol_teams.json)에서 매 동기화마다 파생 생성한다(원본 불변).

    `〜`(U+301C)·`～`(U+FF5E)·공백·괄호 등은 team_ids.norm_key(NFKC 소문자 + 문자·숫자만)가 같은 키로
    합치므로 물결표·호환 문자 표기 차이는 자동으로 같은 팀으로 이어진다.
    """
    aliases = {}
    for team in teams_doc.get("teams") or []:
        if not isinstance(team, dict):
            continue
        name = team.get("name")
        key = team_ids.norm_key(name)
        if not key:
            continue
        if team.get("aliasOf"):
            ckey = team_ids.norm_key(team.get("aliasOf"))
            if ckey and ckey != key:
                aliases[key] = ckey
        for alias in team.get("aliases") or []:
            akey = team_ids.norm_key(alias)
            if akey and akey != key:
                aliases.setdefault(akey, key)
    doc = {"schema": 1}
    if "generatedAt" in teams_doc:
        doc["generatedAt"] = teams_doc["generatedAt"]
    doc["note"] = ("출연 칩 랭킹 배지 별칭 인덱스 — 별칭 정규화 키 → 정본 정규화 키. "
                   "team-card.js 가 idol_member_followers_web.json 조회 실패 시 정본으로 한 번 더 찾는다.")
    doc["count"] = len(aliases)
    doc["aliases"] = dict(sorted(aliases.items()))
    return doc


def dump_team_alias_index(teams_doc: dict) -> str:
    return json.dumps(build_team_alias_index(teams_doc), ensure_ascii=False, separators=(",", ":")) + "\n"


def build_planner_web(planner_doc: dict) -> dict:
    """원본 data/idol_planner_events.json → planner.js 용 사본(플래너가 읽는 22필드만)."""
    events = []
    for ev in planner_doc.get("events") or []:
        if isinstance(ev, dict):
            events.append(_copy_fields(ev, PLANNER_WEB_FIELDS))
    doc = {"schema": planner_doc.get("schema", 1)}
    if "generatedAt" in planner_doc:
        doc["generatedAt"] = planner_doc["generatedAt"]
    doc["count"] = len(events)
    doc["events"] = events
    return doc


def dump_planner_web(planner_doc: dict) -> str:
    return json.dumps(build_planner_web(planner_doc), ensure_ascii=False, separators=(",", ":")) + "\n"



if __name__ == "__main__":  # 수동 재생성용: python3 scripts/idol_teams_web.py [repo_root]
    import os
    import sys

    root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = os.path.join(root, "data", "idol_teams.json")
    with open(src, encoding="utf-8") as fh:
        doc = json.load(fh)
    for name, text in (("idol_teams_web.json", dump_teams_web(doc)),
                       ("idol_teams_index.json", dump_teams_index(doc)),
                       ("team_alias_index.json", dump_team_alias_index(doc))):
        with open(os.path.join(root, "data", name), "w", encoding="utf-8") as fh:
            fh.write(text)
        print("%s bytes=%d" % (name, len(text.encode("utf-8"))))
