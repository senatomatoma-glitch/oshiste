"""오시스테 자동 갱신 라이브 데이터 불변식 검증 헬퍼 (테스트 전용, 표준 라이브러리만).

왜: `idol_teams.json` · `idol_member_sns.json` · `idol_member_followers.json` · `idol_sns_totals.json` ·
    `data/targets/missing_profiles.json` 같은 자동 갱신 데이터는 싱크/수집/병합으로 매일 숫자가 바뀐다.
    특정 시점의 절대 숫자(팀 수·멤버 수·팔로워 합계·커버리지 등)를 테스트에 박아 두면
    데이터가 늘어날 때마다 CI 가 깨진다(2027-01-01 #527 팀수 고정값 · #544 팔로워 합계 고정값).

원칙:
    - 여기서는 '합계 == 실제 항목 수', '분모 == 구성 합', '음수 없음', '스키마', '중복 없음', '정렬' 같은
      불변식/정합성만 검증한다.
    - 진짜 회귀 가드(보호 대상 Cocotte そら #js6 · 금지 출처 · 특정 버그 픽스 로직)는 각 테스트가 그대로 유지한다.
    - 실패 메시지에는 어느 항목이 어긋났는지 남겨 원인 추적이 되게 한다.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(rel: str):
    """라이브 데이터 문서를 읽는다(문서 단위 캐시)."""
    return _load(rel)


@lru_cache(maxsize=None)
def _load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def teams_doc():
    return _load("data/idol_teams.json")


def profiles_doc():
    return _load("data/idol_team_profiles.json")


def followers_doc():
    return _load("data/idol_member_followers.json")


def member_sns_doc():
    return _load("data/idol_member_sns.json")


def member_sns_report():
    return _load("data/member_sns_totals_report.json")


def sns_totals_doc():
    return _load("data/idol_sns_totals.json")


def missing_profiles_doc():
    return _load("data/targets/missing_profiles.json")


def targets_summary_doc():
    return _load("data/targets/summary.json")


def sns_status_summary_doc():
    return _load("data/targets/sns_status_summary.json")


def _csv_bytes(rel: str) -> bytes:
    return (ROOT / rel).read_bytes()


def _csv_rows(rel: str) -> list[dict]:
    text = _csv_bytes(rel).decode("utf-8")
    return list(csv.DictReader(io.StringIO(text)))


# ---------------------------------------------------------------------------
# 1) idol_teams.json — 팀 DB
# ---------------------------------------------------------------------------
def assert_teams_invariants(tc, doc=None):
    doc = doc or teams_doc()
    teams = doc["teams"]
    c = doc["counts"]
    tc.assertEqual(c["teams"], len(teams), "counts.teams == 실제 팀 수")
    names = [t["name"] for t in teams]
    tc.assertEqual(len(set(names)), len(names), "팀 이름 중복 없음")
    # target_type / category / gender: 합 == 전체, 각 값 == 실제 집계 (None 은 'null' 칸)
    for field in ("target_type", "category", "gender"):
        dist = c[field]
        tc.assertEqual(sum(dist.values()), len(teams), f"{field} 합 == 팀 수")
        tc.assertTrue(all(v >= 0 for v in dist.values()), f"{field} 음수 없음")
        for key, val in dist.items():
            got = sum(1 for t in teams if (t.get(field) or "null") == key)
            tc.assertEqual(val, got, f"{field}[{key}] == 실제 집계")
    # genres: with_genres == 장르가 하나라도 있는 팀 수, 장르별 집계 일치
    tc.assertEqual(c["with_genres"], sum(1 for t in teams if t.get("genres")), "with_genres")
    for g, val in c["genres"].items():
        tc.assertEqual(val, sum(1 for t in teams if g in (t.get("genres") or [])), f"genres[{g}]")
    # target_type 값은 스키마에 정의된 것만
    tc.assertTrue(set(c["target_type"]) <= {"idol", "artist", "character", "celebrity"}, "target_type 키")


# ---------------------------------------------------------------------------
# 2) idol_member_followers.json — X(트위터) 멤버/팀 팔로워 랭킹
# ---------------------------------------------------------------------------
def assert_followers_team_invariant(tc, team, doc=None):
    """팀 레코드 하나의 합계 정합성 — followersSum == 소속 멤버 팔로워 합."""
    doc = doc or followers_doc()
    by_handle = {m["handle"]: m for m in doc["members"]}
    expect = sum(by_handle[h]["followers"] for h in team.get("memberHandles", []) if h in by_handle)
    tc.assertEqual(team["followersSum"], expect, f"{team['name']} followersSum == 멤버 합")
    tc.assertEqual(team["countedMembers"], len(team.get("memberHandles", [])), f"{team['name']} countedMembers")
    tc.assertIs(bool(team.get("partial")), team["countedMembers"] < team["memberCount"], f"{team['name']} partial")


def assert_member_followers_invariants(tc, doc=None, profiles=None):
    doc = doc or followers_doc()
    c = doc["counts"]
    cov = doc["coverage"]
    members = doc["members"]
    teams = doc["teams"]

    tc.assertEqual(c["members"], len(members), "counts.members == 실제 멤버 수")
    tc.assertEqual(cov["uniqueMembers"], len(members), "coverage.uniqueMembers == 실제 멤버 수")
    tc.assertEqual(c["teams"], len(teams), "counts.teams == 실제 팀 수")
    tc.assertEqual(c["partialTeams"], sum(1 for t in teams if t.get("partial")), "partialTeams")
    tc.assertEqual(c["fullTeams"], sum(1 for t in teams if not t.get("partial")), "fullTeams")
    tc.assertEqual(c["partialTeams"] + c["fullTeams"], len(teams), "partial + full == 팀 수")
    tc.assertEqual(c["collected"], cov["collected"], "counts.collected == coverage.collected")
    tc.assertEqual(c["totalMembers"], cov["totalMembers"], "counts.totalMembers == coverage.totalMembers")
    tc.assertGreater(cov["totalMembers"], 0)
    tc.assertEqual(cov["ratio"], round(cov["collected"] / cov["totalMembers"], 4), "coverage.ratio")
    tc.assertEqual(c["quarantined"], len(doc.get("quarantine", [])), "quarantined == quarantine 길이")
    # 제외 사유별 합은 (분모 − 랭킹 멤버) 이상이어야 한다(같은 이름이 여러 팀에 있어 겹칠 수 있음)
    tc.assertGreaterEqual(sum(cov["excluded"].values()), cov["totalMembers"] - len(members), "제외 합 >= 분모 − 랭킹 멤버")
    tc.assertTrue(all(v >= 0 for v in cov["excluded"].values()), "excluded 음수 없음")

    # 순위: 1..N 연속, 핸들 중복 없음, 팔로워는 양수
    tc.assertEqual([m["rank"] for m in members], list(range(1, len(members) + 1)), "멤버 rank 1..N")
    tc.assertEqual([t["rank"] for t in teams], list(range(1, len(teams) + 1)), "팀 rank 1..N")
    handles = [m["handle"] for m in members]
    tc.assertEqual(len(set(handles)), len(handles), "멤버 핸들 중복 없음")
    tc.assertTrue(all(isinstance(m["followers"], int) and m["followers"] > 0 for m in members), "팔로워 양수")

    # 팀 합계 == 소속 멤버 팔로워 합, countedMembers == memberHandles 길이, partial == (counted < memberCount)
    by_handle = {m["handle"]: m for m in members}
    for t in teams:
        hands = t.get("memberHandles", [])
        expect = sum(by_handle[h]["followers"] for h in hands if h in by_handle)
        tc.assertEqual(t["followersSum"], expect, f"{t['name']} followersSum == 멤버 합")
        tc.assertEqual(t["countedMembers"], len(hands), f"{t['name']} countedMembers")
        tc.assertIs(bool(t.get("partial")), t["countedMembers"] < t["memberCount"], f"{t['name']} partial")

    # tierCounts == 실제 tier 집계
    tc_ = doc.get("tierCounts") or {}
    tc.assertEqual(tc_.get("membersMajor"), sum(1 for m in members if m.get("tier") == "major"), "membersMajor")
    tc.assertEqual(tc_.get("membersUnderground"), sum(1 for m in members if m.get("tier") == "underground"), "membersUnderground")
    tc.assertEqual(tc_.get("teamsMajor"), sum(1 for t in teams if t.get("tier") == "major"), "teamsMajor")
    tc.assertEqual(tc_.get("teamsUnderground"), sum(1 for t in teams if t.get("tier") == "underground"), "teamsUnderground")

    # 랭킹 정렬: followersSum 내림차순(동률 허용)
    sums = [t["followersSum"] for t in teams]
    tc.assertEqual(sums, sorted(sums, reverse=True), "팀 followersSum 내림차순")

    # 분모(totalMembers) == 팀 프로필 memberProfiles 총합
    prof = profiles or profiles_doc()
    total_mp = sum(len(t.get("memberProfiles") or []) for t in prof["teams"])
    tc.assertEqual(cov["totalMembers"], total_mp, "totalMembers == memberProfiles 총합")


# ---------------------------------------------------------------------------
# 3) idol_member_sns.json — 멤버 SNS(X·Instagram·TikTok) 실측 랭킹
# ---------------------------------------------------------------------------
_MEMBER_PLATS = ("x", "instagram", "tiktok")


def assert_member_sns_invariants(tc, doc=None, report=None):
    doc = doc or member_sns_doc()
    c = doc["counts"]
    members = doc["members"]

    tc.assertEqual(c["members"], len(members), "counts.members == 실제 멤버 수")
    for p in _MEMBER_PLATS:
        measured = sum(1 for m in members if m.get(p) is not None)
        tc.assertEqual(c[p], measured, f"counts.{p} == 실측 보유 수")
        if p != "x":
            tc.assertEqual(c["uncollected"][p], len(members) - measured, f"uncollected.{p} == 분모 − 실측")
            tc.assertEqual(c[p] + c["uncollected"][p], len(members), f"{p} + uncollected == 분모")
    # 배지: 합 == 멤버 수, 각 배지 == 실제 집계
    tc.assertEqual(sum(c["badges"].values()), len(members), "badges 합 == 멤버 수")
    for badge, n in c["badges"].items():
        tc.assertEqual(n, sum(1 for m in members if m.get("badge") == badge), f"badge[{badge}]")
    # 멤버 불변식: 중복 핸들 없음, rank 1..N, 값은 None 또는 양수, total == 합, platforms/uncollected/badge 일치
    handles = [m["handle"] for m in members]
    tc.assertEqual(len(set(handles)), len(handles), "멤버 핸들 중복 없음")
    tc.assertEqual([m["rank"] for m in members], list(range(1, len(members) + 1)), "멤버 rank 1..N")
    badge_label = {"x": "X", "instagram": "IG", "tiktok": "TT"}
    for m in members:
        for p in _MEMBER_PLATS:
            v = m.get(p)
            tc.assertTrue(v is None or (isinstance(v, int) and v > 0), f"{m['handle']} {p} 양수/None")
        tc.assertEqual(m["total"], sum((m.get(p) or 0) for p in _MEMBER_PLATS), f"{m['handle']} total == 합")
        expect_plats = [p for p in _MEMBER_PLATS if m.get(p) is not None]
        tc.assertEqual(m["platforms"], expect_plats, f"{m['handle']} platforms")
        tc.assertEqual(m["uncollected"], [p for p in _MEMBER_PLATS if m.get(p) is None], f"{m['handle']} uncollected")
        tc.assertEqual(m["badge"], "+".join(badge_label[p] for p in expect_plats), f"{m['handle']} badge")
    tc.assertTrue(set(c["badges"]) <= {"X", "X+IG", "X+TT", "X+IG+TT"}, "멤버 배지 키")
    # X 랭킹 순서(핸들= X 핸들, 소문자) — rank 는 X 팔로워 내림차순
    xs = [m.get("x") or 0 for m in members]
    tc.assertEqual(xs, sorted(xs, reverse=True), "멤버 X 팔로워 내림차순")

    if report is not None:
        tc.assertEqual(report["counts"], c, "member_sns_totals_report.counts == idol_member_sns.counts")


def targets_csv_rows(filename: str) -> int:
    """data/targets/<filename> CSV 의 데이터 행 수(헤더 제외)."""
    return len(_csv_rows("data/targets/" + filename))


def assert_sns_totals_report_invariants(tc, report=None):
    """data/sns_totals_report.json — 제외 사유 합·대상 큐·유효 팀 수의 정합성."""
    r = report or _load("data/sns_totals_report.json")
    tot = sns_totals_doc()
    for plat in ("youtube", "instagram", "tiktok"):
        blk = r[plat]
        tc.assertEqual(sum(blk["excluded_counts"].values()) + blk["valid_teams"], blk["total_items"],
                       f"{plat} 제외 합 + valid == total_items")
        tc.assertEqual(blk["valid_teams"], tot["counts"][plat], f"{plat} valid_teams == sns_totals counts")
    tt = r["tiktok"]
    pt = tt["pending_targets"]
    tc.assertEqual(pt["target_rows"], targets_csv_rows("tiktok_targets.csv"),
                   "pending target_rows == tiktok_targets.csv 행 수")
    tc.assertEqual(pt["collected_rows"], tt["total_items"], "collected_rows == tiktok total_items")
    tc.assertEqual(pt["not_yet_collected"], len(pt.get("teams", [])), "not_yet_collected == teams 길이")
    tc.assertLessEqual(pt["collected_rows"], pt["target_rows"], "collected <= target")


# ---------------------------------------------------------------------------
# 4) idol_sns_totals.json — 팀 SNS 4대 합계 랭킹
# ---------------------------------------------------------------------------
_TEAM_PLATS = ("x", "youtube", "instagram", "tiktok")


def assert_sns_totals_invariants(tc, doc=None, followers=None):
    doc = doc or sns_totals_doc()
    c = doc["counts"]
    teams = doc["teams"]

    tc.assertEqual(c["teams"], len(teams), "counts.teams == 실제 팀 수")
    for p in _TEAM_PLATS:
        measured = sum(1 for t in teams if t.get(p) is not None)
        tc.assertEqual(c[p], measured, f"counts.{p} == 실측 보유 팀 수")
        tc.assertEqual(c["uncollectedTeams"][p], len(teams) - measured, f"uncollectedTeams.{p} == 분모 − 실측")
        tc.assertEqual(c[p] + c["uncollectedTeams"][p], len(teams), f"{p} + uncollectedTeams == 분모")
    tc.assertEqual(sum(c["badges"].values()), len(teams), "badges 합 == 팀 수")
    for badge, n in c["badges"].items():
        tc.assertEqual(n, sum(1 for t in teams if t.get("badge") == badge), f"badge[{badge}]")
    tc.assertEqual(c["soloRecovered"], sum(1 for t in teams if t.get("soloRecovered")), "soloRecovered")
    tc.assertEqual(c["x"] + c["soloRecovered"], len(teams), "X 랭킹 + 솔로 복구 == 전체 팀")
    tc.assertEqual(c["youtubeAndInstagram"],
                   sum(1 for t in teams if t.get("youtube") is not None and t.get("instagram") is not None),
                   "youtubeAndInstagram")
    tc.assertTrue(all(v >= 0 for v in c["uncollectedTeams"].values()), "uncollectedTeams 음수 없음")

    names = [t["name"] for t in teams]
    tc.assertEqual(len(set(names)), len(names), "팀 이름 중복 없음")
    tc.assertEqual([t["rank"] for t in teams], list(range(1, len(teams) + 1)), "rank 1..N")
    label = {"x": "X", "youtube": "YT", "instagram": "IG", "tiktok": "TT"}
    for t in teams:
        for p in _TEAM_PLATS:
            v = t.get(p)
            tc.assertTrue(v is None or (isinstance(v, int) and v > 0), f"{t['name']} {p} 양수/None")
        tc.assertEqual(t["total"], sum((t.get(p) or 0) for p in _TEAM_PLATS), f"{t['name']} total == 합")
        expect_plats = [p for p in _TEAM_PLATS if t.get(p) is not None]
        tc.assertEqual(t["platforms"], expect_plats, f"{t['name']} platforms")
        tc.assertEqual(t["uncollected"], [p for p in _TEAM_PLATS if t.get(p) is None], f"{t['name']} uncollected")
        tc.assertEqual(t["badge"], "+".join(label[p] for p in expect_plats), f"{t['name']} badge")
        if t.get("soloRecovered"):
            tc.assertIsNone(t["x"], f"{t['name']} soloRecovered 는 x:null")
        else:
            tc.assertIsNotNone(t["x"], f"{t['name']} X 랭킹 팀은 x 값 있음")
    # 정렬: total 내림차순(동률이면 x 큰 순, x 없음은 0 취급)
    keys = [(-t["total"], -(t["x"] or 0), t["name"]) for t in teams]
    tc.assertEqual(keys, sorted(keys), "total 내림차순 정렬")

    if followers is not None:
        tc.assertEqual(len(followers["teams"]), c["x"], "X 랭킹 팀 수 == followers.teams 길이")
        by_key = {t["teamKey"]: t for t in teams}
        for ft in followers["teams"]:
            st = by_key.get(ft["teamKey"])
            tc.assertIsNotNone(st, f"{ft['name']} 이 sns_totals 에 있음")
            tc.assertEqual(st["x"], ft["followersSum"], f"{ft['name']} x == followersSum")


# ---------------------------------------------------------------------------
# 5) data/targets/missing_profiles.json — 빈 프로필 팀 큐
# ---------------------------------------------------------------------------
def assert_missing_profiles_invariants(tc, doc=None, teams=None):
    doc = doc or missing_profiles_doc()
    td = teams or teams_doc()
    idol = [t for t in td["teams"] if t.get("target_type") == "idol"]
    items = doc["items"]

    tc.assertEqual(doc["totalIdolTeams"], len(idol), "totalIdolTeams == idol 팀 수")
    tc.assertEqual(doc["coveredIdolTeams"] + doc["totalEmpty"], doc["totalIdolTeams"], "커버 + 빈 == 전체 idol")
    tc.assertGreater(doc["totalIdolTeams"], 0)
    tc.assertEqual(doc["coveragePct"], round(doc["coveredIdolTeams"] / doc["totalIdolTeams"] * 100, 2), "coveragePct")
    tc.assertEqual(len(items), doc["totalEmpty"], "items 길이 == totalEmpty")
    tc.assertEqual(doc["actionableCount"], sum(1 for i in items if i.get("status") == "actionable"), "actionableCount")
    tc.assertEqual(doc["holdKidsCount"], sum(1 for i in items if i.get("status") == "hold_kids"), "holdKidsCount")
    tc.assertEqual(doc["actionableCount"] + doc["holdKidsCount"], doc["totalEmpty"], "actionable + holdKids == 빈 팀")
    tc.assertEqual(doc["newTodayCount"], sum(1 for i in items if i.get("isNew")), "newTodayCount == isNew 수")
    ranked = sorted(i["priority_rank"] for i in items if i.get("priority_rank") is not None)
    tc.assertEqual(ranked, list(range(1, len(ranked) + 1)), "priority_rank 1..N (보호 아동 hold_kids 는 None)")
    tc.assertTrue(all(i.get("priority_rank") is None for i in items if i.get("status") == "hold_kids"),
                  "hold_kids 는 우선순위 없음")
    names = [i["name"] for i in items]
    tc.assertEqual(len(set(names)), len(names), "빈 팀 이름 중복 없음")
    # CSV 파일도 같은 행 수 · 같은 해시
    csv_rel = "data/targets/" + doc.get("csvFile", "missing_profiles.csv")
    rows = _csv_rows(csv_rel)
    tc.assertEqual(len(rows), doc["totalEmpty"], "CSV 행 수 == totalEmpty")
    tc.assertEqual(hashlib.sha256(_csv_bytes(csv_rel)).hexdigest(), doc["csvSha256"], "CSV sha256")


# ---------------------------------------------------------------------------
# 6) data/targets/summary.json — SNS 타깃 발굴 요약
# ---------------------------------------------------------------------------
def assert_targets_summary_invariants(tc, summary=None, profiles=None, ms=None):
    s = summary or targets_summary_doc()
    prof = profiles or profiles_doc()
    ms_doc = ms or member_sns_doc()

    tc.assertEqual(s["totalTeams"], len(prof["teams"]), "totalTeams == 프로필 팀 수")
    tc.assertLessEqual(s["canonicalTeams"], s["totalTeams"], "canonicalTeams <= totalTeams")
    tc.assertEqual(s["totalTeams"] - s["canonicalTeams"], sum(s["excluded"].values()), "제외 합 == 전체 − canonical")
    tc.assertTrue(all(v >= 0 for v in s["excluded"].values()), "excluded 음수 없음")
    for plat in ("instagram", "youtube", "tiktok"):
        links = s["links"][plat]
        tc.assertEqual(links["have"] + links["missing"], s["canonicalTeams"], f"links.{plat} 합 == canonical 팀")
    # 각 타깃 CSV: 요약의 rows · sha256 과 실제 파일이 일치, 이름 중복 없음
    for key, meta in s["targets"].items():
        rel = "data/targets/" + meta["file"]
        rows = _csv_rows(rel)
        tc.assertEqual(meta["rows"], len(rows), f"{meta['file']} rows == 실제 CSV 행 수")
        tc.assertEqual(meta["sha256"], hashlib.sha256(_csv_bytes(rel)).hexdigest(), f"{meta['file']} sha256")
        names = [next(iter(r.values())) for r in rows]
        tc.assertEqual(len(set(names)), len(names), f"{meta['file']} 이름 중복 없음")
    mit = s["memberInstagramTargets"]
    tc.assertEqual(mit["membersConsidered"], len(ms_doc["members"]), "membersConsidered == 멤버 SNS 분모")
    tc.assertEqual(mit["rows"], len(_csv_rows("data/targets/" + mit["file"])), "member IG 타깃 rows")


# ---------------------------------------------------------------------------
# 7) data/targets/sns_status_summary.json — 6칸 SNS 상태 스냅샷
# ---------------------------------------------------------------------------
def assert_sns_status_summary_invariants(tc, doc=None):
    doc = doc or sns_status_summary_doc()
    order = doc["statusOrder"]
    for scope in ("team", "member"):
        denom = doc["denom"][scope]
        regions = [r for r in doc["regionOrder"]]
        tc.assertEqual(sum(denom[r] for r in regions), denom["all"], f"{scope} 지역 분모 합 == all")
        tc.assertEqual(doc[scope]["all"]["denom"], denom["all"], f"{scope}.all.denom")
        for region in regions + ["all"]:
            blk = doc[scope][region]
            tc.assertEqual(blk["denom"], denom[region], f"{scope}.{region}.denom")
            for plat, st in blk["platforms"].items():
                tc.assertEqual(sum(st[k] for k in order), blk["denom"], f"{scope}.{region}.{plat} 6칸 합 == 분모")
                tc.assertEqual(st["total"], blk["denom"], f"{scope}.{region}.{plat}.total == 분모")
                tc.assertTrue(all(st[k] >= 0 for k in order), f"{scope}.{region}.{plat} 음수 없음")
    # 분모 == 실제 라이브 데이터: 팀 = idol 팀 수, 멤버 = 총 멤버(memberProfiles)
    idol = sum(1 for t in teams_doc()["teams"] if t.get("target_type") == "idol")
    tc.assertEqual(doc["denom"]["team"]["all"], idol, "team all 분모 == idol 팀 수")
    tc.assertEqual(doc["denom"]["member"]["all"], followers_doc()["coverage"]["totalMembers"], "member all 분모 == 총 멤버")
    # measured 칸은 공개 실측 수치를 넘지 않는다
    st_team = doc["team"]["all"]["platforms"]
    tot = sns_totals_doc()["counts"]
    for p in ("x", "youtube", "instagram", "tiktok"):
        tc.assertGreaterEqual(st_team[p]["measured"], tot[p], f"team.measured[{p}] >= sns_totals")
        tc.assertLessEqual(st_team[p]["measured"], tot[p] + 32, f"team.measured[{p}] 는 공개 실측과 근접")
    ms = member_sns_doc()["counts"]
    st_member = doc["member"]["all"]["platforms"]
    for p in ("x", "instagram", "tiktok"):
        tc.assertEqual(st_member[p]["measured"], ms[p], f"member.measured[{p}] == member_sns")
