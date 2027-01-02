#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""오시스테 프로필 스테이징 → 라이브 자동 병합 (크레딧 0 · 순수 파이썬 · 표준 라이브러리만).

`scripts/sync_team_profiles.py`(sync-team-profiles.yml · 6시간마다 JST 00:23·06:23·12:23·18:23)가
`data/team_profiles_state/` 에만 쌓아 두는 수집 결과(enriched_profiles.json · images/*.webp) 중
**확실한 공식 프로필/SNS 만** 골라 라이브 `data/idol_team_profiles.json` 과 `assets/teams/` 로 옮긴다.

누가 부르나
-----------
`scripts/sync_idol_stay.py` 의 `main()` 맨 앞(게이트 판정 전).
`Oshiste Sheet Sync`(5분 주기) 워크플로가 `Sync idol-stay` 스텝에서 이 파일을 실행하고 `git add -A` 로
커밋·푸시하므로, 별도 워크플로 수정 없이 6시간 수집분이 자동으로 라이브에 반영된다
(GitHub App 에 `workflows` 권한이 없어 `.github/workflows/*.yml` 은 고칠 수 없다).

절대 위반 금지 — 하나라도 걸리면 **보류(held)** 하고 라이브를 건드리지 않는다
----------------------------------------------------------------------------
1. 키즈/초등학생 보호 3팀(`PROTECTED_KIDS_TEAM_NAMES`: MADAMADA · YJC妹組(YJCダンススタジオ) ·
   奈代るな(TNG撮影会) — `sync_idol_stay.PROTECTED_KIDS_TEAM_NAMES` · `export_missing_profiles.HOLD_KIDS_TEAM_NAMES`
   와 같은 값)은 프로필을 만들지 않는다.
2. `Cocotte そら`(`#js6`) 같은 개인 보호는 이미 라이브 프로필에 있는 팀이라 자동 병합 대상이 아니며,
   이 모듈은 **라이브 프로필을 덮어쓰지 않는다**(없던 팀만 새로 넣는다). 보호 플래그가 붙은 팀
   (`privacyNotice` · `hidePhotosAndMemberX` · `excludeFromRanking` · `excludeFromPromotion`)과
   `Cocotte` 도 이름으로 막는다.
3. `idol-report.com` · `liveidol.blog` 은 출처로 쓰지 않는다(문자열이 하나라도 있으면 보류).
4. 동명이인 자동 합치기 금지 — 이름이 라이브 프로필의 별칭/멤버 이름과 겹치거나, 같은 공식 핸들을
   다른 팀이 이미 쓰고 있거나, 다른 스테이징 후보와 같은 핸들을 쓰거나, 팀 행에 이미 다른 공식 링크가
   있으면 보류.
5. 멤버 개인 사진·멤버 개인 X/IG/TikTok 은 자동 병합하지 않는다(초등학생 멤버 보호 — 사람/AI 검수 뒤
   별도 병합). 자동 병합은 팀 단위(그룹 사진 · 소개 · 거점 · 멤버 이름 · 팀 공식 링크)만.

사용 예
-------
  python3 scripts/oshiste_auto_merge.py --dry-run     # 판정만(파일 무수정) — merged/held 요약
  python3 scripts/oshiste_auto_merge.py               # 실제 병합(라이브 프로필 + assets/teams)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import unicodedata

JST = dt.timezone(dt.timedelta(hours=9))

# sync_idol_stay.PROTECTED_KIDS_TEAM_NAMES · export_missing_profiles.HOLD_KIDS_TEAM_NAMES 와 같은 3팀.
PROTECTED_KIDS_TEAM_NAMES = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")
# 이름으로 절대 자동 병합하지 않는 보호 팀(초등학생 멤버 개인 보호가 붙은 팀).
PROTECTED_PERSONAL_TEAMS = ("Cocotte",)

FORBIDDEN_SOURCE_HOSTS = ("idol-report.com", "liveidol.blog")

# 소개(bioJa) 출처로 믿을 수 있는 호스트 — 공개 프로필 DB·공식 링크허브·공식 아티스트 페이지.
BIO_SOURCE_HOSTS = ("idolwatch.jp", "idolgenba.com", "tunecore.co.jp", "lit.link", "linktr.ee")

# 그룹 사진으로 믿을 수 있는 수집 경로(sync_team_profiles 의 photoSource 값).
PHOTO_SOURCES = ("idolwatch_og", "official_site_og", "tunecore_main")

ALLOWED_LINK_KEYS = ("x", "instagram", "youtube", "tiktok", "official", "link")

# 자동 병합에서 제외하는 멤버 관련 필드(팀 단위만 병합 — 멤버 사진·개인 SNS 금지).
MEMBER_PERSONAL_FIELDS = ("photo", "photoSourceUrl", "xUrl", "instagramUrl", "tiktokUrl", "xUrlCheck")


def now_jst() -> str:
    return dt.datetime.now(JST).isoformat(timespec="seconds")


def norm_name(text) -> str:
    """sync_idol_stay._norm_name 과 같은 규칙 — NFKC 소문자 + 문자·숫자만."""
    s = unicodedata.normalize("NFKC", str(text or "")).lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


_KIDS_KEYS = frozenset(norm_name(n) for n in PROTECTED_KIDS_TEAM_NAMES)
_KIDS_BASE_KEYS = frozenset(norm_name(n.partition("(")[0]) for n in PROTECTED_KIDS_TEAM_NAMES)
_PERSONAL_KEYS = frozenset(norm_name(n) for n in PROTECTED_PERSONAL_TEAMS)


def is_protected_kids(name) -> bool:
    k = norm_name(name)
    return bool(k) and (k in _KIDS_KEYS or k in _KIDS_BASE_KEYS)


def is_protected_personal(name) -> bool:
    k = norm_name(name)
    return bool(k) and any(k.startswith(p) for p in _PERSONAL_KEYS if p)


def host_of(url) -> str:
    m = re.match(r"^https?://([^/?#]+)", str(url or "").strip(), re.I)
    return re.sub(r"^www\.", "", m.group(1).lower()) if m else ""


def link_identity(kind: str, url: str):
    """같은 공식 계정인지 비교하기 위한 정규 식별자(핸들·채널ID·호스트). 없으면 None."""
    u = str(url or "").strip()
    if not u:
        return None
    p = re.match(r"^https?://([^/?#]+)(/[^?#]*)?", u, re.I)
    if not p:
        return None
    host = re.sub(r"^www\.", "", p.group(1).lower())
    path = (p.group(2) or "/").strip("/")
    parts = [x for x in path.split("/") if x]
    if kind == "x":
        if host in ("x.com", "twitter.com") and parts:
            return "x:" + parts[0].lower().lstrip("@")
    elif kind == "instagram":
        if host == "instagram.com" and parts:
            return "instagram:" + parts[0].lower()
    elif kind == "tiktok":
        if host == "tiktok.com" and parts:
            return "tiktok:" + parts[0].lower().lstrip("@")
    elif kind == "youtube":
        if host in ("youtube.com", "m.youtube.com") and parts:
            if parts[0].startswith("channel") and len(parts) > 1:
                return "youtube:" + parts[1].lower()
            if parts[0].startswith("@"):
                return "youtube:" + parts[0].lower()
            if parts[0] in ("user", "c") and len(parts) > 1:
                return "youtube:" + parts[0] + "/" + parts[1].lower()
        return "youtube:url:" + u.lower().rstrip("/")
    elif kind in ("official", "link"):
        return "%s:%s/%s" % (kind, host, path.lower())
    return None


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return default


def dump_profiles(doc: dict) -> str:
    """data/idol_team_profiles.json 의 기존 1팀 1줄 서식을 그대로 유지한다."""
    out = "{\n"
    for k in doc:
        if k != "teams":
            out += "  %s: %s,\n" % (json.dumps(k, ensure_ascii=False), json.dumps(doc[k], ensure_ascii=False))
    out += '  "teams": [\n'
    out += ",\n".join("    " + json.dumps(r, ensure_ascii=False) for r in doc.get("teams") or [])
    out += "\n  ]\n}\n"
    return out


def _write_if_changed(path: str, text: str) -> bool:
    old = None
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            old = fh.read()
    if old == text:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return True


def _link_owner_map(live_profiles, teams, team_social):
    """라이브에서 이미 쓰고 있는 공식 링크 식별자 → 소유 팀 키."""
    owners = {}

    def add(kind, url, key):
        ident = link_identity(kind, url)
        if ident:
            owners.setdefault(ident, key)

    for t in live_profiles or []:
        k = norm_name(t.get("name"))
        for kind, url in (t.get("links") or {}).items():
            add(kind, url, k)
    for t in teams or []:
        k = norm_name(t.get("name"))
        for kind, url in (t.get("links") or {}).items():
            add(kind, url, k)
    for tk, rec in (team_social or {}).items():
        for kind in ("x", "instagram", "youtube"):
            url = (rec or {}).get(kind)
            if isinstance(url, str):
                add(kind, url, norm_name((rec or {}).get("name") or tk))
    return owners


def _index_members_and_aliases(live_profiles):
    member_keys, alias_keys = {}, {}
    for t in live_profiles or []:
        tname = t.get("name") or ""
        for m in t.get("members") or []:
            if isinstance(m, str):
                member_keys.setdefault(norm_name(m), tname)
        for mp in t.get("memberProfiles") or []:
            if isinstance(mp, dict) and mp.get("name"):
                member_keys.setdefault(norm_name(mp["name"]), tname)
        for a in t.get("aliases") or []:
            alias_keys.setdefault(norm_name(a), tname)
        if t.get("nameKo"):
            pass
    return member_keys, alias_keys


def evaluate(rec, ctx):
    """스테이징 레코드 1건 → (accept, reason, payload). accept=False 사유는 held 에 그대로 남는다."""
    name = str((rec or {}).get("name") or "").strip()
    if not name:
        return False, "no_name", None
    key = norm_name(name)
    if (rec or {}).get("status") != "ok":
        return False, "status_" + str((rec or {}).get("status") or "none"), None
    if is_protected_kids(name):
        return False, "protected_kids", None
    if is_protected_personal(name):
        return False, "protected_personal", None
    if key in ctx["live_keys"]:
        return False, "already_profile", None
    team = ctx["teams_by_key"].get(key)
    if team is None:
        return False, "no_team_row", None
    if team.get("aliasOf"):
        return False, "alias_row", None
    if team.get("target_type") != "idol":
        return False, "not_idol", None
    if str(team.get("category") or "").strip().lower() in ("artist", "character"):
        return False, "non_idol_category", None
    if (team.get("excludeFromRanking") or team.get("excludeFromPromotion")
            or team.get("hidePhotosAndMemberX") or team.get("privacyNotice")):
        return False, "protected_flags", None
    if key in ctx["alias_keys"]:
        return False, "name_is_alias_of_live_profile", None
    if key in ctx["member_keys"]:
        return False, "name_is_member_of_live_profile", None

    blob = json.dumps(rec, ensure_ascii=False).lower()
    for bad in FORBIDDEN_SOURCE_HOSTS:
        if bad in blob:
            return False, "forbidden_source:" + bad, None

    bio_ja = str(rec.get("bioJa") or "").strip()
    bio_src = str(rec.get("bioJaSource") or "").strip()
    if not bio_ja or not bio_src.startswith("https://"):
        return False, "no_bio", None
    if host_of(bio_src) not in BIO_SOURCE_HOSTS:
        return False, "bio_source_untrusted:" + host_of(bio_src), None

    photo = str(rec.get("photo") or "").strip()
    photo_src = str(rec.get("photoSource") or "").strip()
    if photo:
        if not photo.startswith("images/") or ".." in photo:
            return False, "photo_path_untrusted", None
        if photo_src not in PHOTO_SOURCES:
            return False, "photo_source_untrusted:" + photo_src, None
    members_raw = rec.get("members") or []
    member_names = [str(m.get("name")).strip() for m in members_raw if isinstance(m, dict) and m.get("name")]
    if not photo and not member_names:
        return False, "no_photo_no_members", None

    # 팀 공식 링크 — '검증된(linkChecks.verified) https 링크'만 인정한다.
    links = {}
    checks = rec.get("linkChecks") or {}
    for kind, url in (rec.get("links") or {}).items():
        if kind not in ALLOWED_LINK_KEYS:
            return False, "link_kind_untrusted:" + str(kind), None
        u = str(url or "").strip()
        if not u.startswith("https://"):
            return False, "link_not_https:" + str(kind), None
        if not (checks.get(kind) or {}).get("verified"):
            return False, "link_unverified:" + str(kind), None
        links[kind] = u
    if not links:
        return False, "no_verified_link", None

    # 팀 행(idol_teams)이 이미 가진 링크와 다르면 충돌 → 보류
    for kind, url in links.items():
        ex = (team.get("links") or {}).get(kind)
        if ex and link_identity(kind, ex) != link_identity(kind, url):
            return False, "link_conflict_team_row:" + kind, None
    # 다른 라이브 팀이 같은 공식 핸들을 쓰고 있으면 동명이인 의심 → 보류
    for kind, url in links.items():
        ident = link_identity(kind, url)
        if not ident:
            return False, "link_identity_unknown:" + kind, None
        owner = ctx["link_owners"].get(ident)
        if owner and owner != key:
            return False, "handle_used_by_other_team:" + ident, None

    members_ko = []
    if member_names:
        mko = rec.get("membersKo") or []
        if isinstance(mko, list) and len(mko) == len(member_names):
            members_ko = [str(x) or n for x, n in zip(mko, member_names)]
        else:
            members_ko = [str(m.get("nameKo") or m.get("name") or "").strip() for m in members_raw
                          if isinstance(m, dict) and m.get("name")]

    payload = {
        "name": name,
        "category": str(team.get("category") or rec.get("category") or "underground"),
        "target_type": "idol",
        "bioJa": bio_ja,
        "bioJaSource": bio_src,
        "links": links,
        "photo": photo or None,
        "photoSource": photo_src if photo else None,
        "photoSourceUrl": str(rec.get("photoSourceUrl") or "") or None,
        "base": str(rec.get("base") or "").strip() or None,
        "baseKo": str(rec.get("baseKo") or "").strip() or None,
        "members": member_names,
        "membersKo": members_ko,
        "memberCount": int(rec.get("memberCount") or len(member_names) or 0) if member_names else None,
        "slug": str(rec.get("slug") or "").strip() or None,
        "evidence": str(rec.get("evidence") or "").strip(),
        "sources": list(rec.get("sources") or []),
    }
    return True, "ok", payload


def build_profile_row(payload, *, photo_rel, now_label):
    """라이브 data/idol_team_profiles.json 에 넣을 1행(팀 단위만 · 멤버 개인 사진/X 제외)."""
    row = {"name": payload["name"]}
    if payload.get("photo") and photo_rel:
        row["photo"] = photo_rel
        row["photoSource"] = payload.get("photoSource")
        if payload.get("photoSourceUrl"):
            row["photoSourceUrl"] = payload["photoSourceUrl"]
    row["bioJa"] = payload["bioJa"]
    if payload.get("base"):
        row["base"] = payload["base"]
        if payload.get("baseKo"):
            row["baseKo"] = payload["baseKo"]
    row["category"] = payload["category"]
    row["target_type"] = "idol"
    if payload.get("members"):
        row["members"] = payload["members"]
        row["membersKo"] = payload.get("membersKo") or payload["members"]
        row["memberCount"] = payload.get("memberCount") or len(payload["members"])
    if payload.get("links"):
        row["links"] = payload["links"]
    srcs = " · ".join(x for x in [
        "idolwatch 프로필 " + payload["bioJaSource"] if "idolwatch" in payload["bioJaSource"] else "소개 출처 " + payload["bioJaSource"],
        "사진 " + (payload.get("photoSourceUrl") or "없음"),
    ] if x)
    ev = ("%s 6시간 자동 병합(sync_team_profiles 스테이징 → 라이브 · oshiste_auto_merge) — %s"
          % (now_label, srcs))
    if payload.get("evidence"):
        ev += " · 수집 근거: " + payload["evidence"]
    ev += " · 링크는 linkChecks 검증(HTTP 200/301/302·X oEmbed 200) 통과분만 · 멤버 사진·멤버 개인 X/IG/TikTok 은 자동 병합 제외(스테이징 보류 · 사람/AI 검수 뒤 별도 병합)."
    row["evidence"] = ev
    row["bioKoPending"] = True
    return row


def apply_staged(repo_root: str, staging_dir: str | None = None, *, now_label: str | None = None,
                 dry_run: bool = False) -> dict:
    """스테이징 → 라이브 자동 병합 1회. 리포트 dict 반환."""
    repo_root = os.path.abspath(repo_root)
    staging_dir = staging_dir or os.path.join(repo_root, "data", "team_profiles_state")
    prof_path = os.path.join(repo_root, "data", "idol_team_profiles.json")
    teams_path = os.path.join(repo_root, "data", "idol_teams.json")
    team_social_path = os.path.join(repo_root, "data", "team_social.json")
    assets_dir = os.path.join(repo_root, "assets", "teams")
    log_path = os.path.join(staging_dir, "auto_merge_log.json")

    report = {"generatedAt": now_jst(), "merged": [], "held": [], "changed": False}
    enriched_path = os.path.join(staging_dir, "enriched_profiles.json")
    if not os.path.exists(enriched_path) or not os.path.exists(prof_path) or not os.path.exists(teams_path):
        report["skipped"] = "no_staging_or_live_files"
        return report

    staged_doc = read_json(enriched_path, {}) or {}
    staged = staged_doc.get("teams") or {}
    if isinstance(staged, list):
        staged = {norm_name(t.get("name")): t for t in staged if isinstance(t, dict)}
    prof_doc = read_json(prof_path, None)
    teams_doc = read_json(teams_path, {}) or {}
    if prof_doc is None:
        report["skipped"] = "no_profiles_doc"
        return report
    live_profiles = prof_doc.get("teams") or []
    teams = teams_doc.get("teams") or []
    team_social = (read_json(team_social_path, {}) or {}).get("teams") or {}

    live_keys = {norm_name(t.get("name")) for t in live_profiles}
    teams_by_key = {}
    for t in teams:
        if t.get("name"):
            teams_by_key.setdefault(norm_name(t["name"]), t)
    member_keys, alias_keys = _index_members_and_aliases(live_profiles)
    ctx = {
        "live_keys": live_keys,
        "teams_by_key": teams_by_key,
        "member_keys": member_keys,
        "alias_keys": alias_keys,
        "link_owners": _link_owner_map(live_profiles, teams, team_social),
    }

    # 1차: 규칙 판정 — 후보 수집
    cands = []
    for key, rec in sorted(staged.items(), key=lambda kv: str((kv[1] or {}).get("name") or "")):
        if not isinstance(rec, dict):
            continue
        ok, reason, payload = evaluate(rec, ctx)
        if ok:
            cands.append((key, rec, payload))
        else:
            report["held"].append({"name": (rec or {}).get("name"), "reason": reason})

    # 2차: 스테이징 후보끼리 같은 공식 핸들을 쓰면(동명이인·합동 계정 의심) 전부 보류
    ident_teams = {}
    for key, rec, payload in cands:
        for kind, url in payload["links"].items():
            ident = link_identity(kind, url)
            if ident:
                ident_teams.setdefault(ident, set()).add(key)
    shared_idents = {i for i, ks in ident_teams.items() if len(ks) > 1}
    final = []
    for key, rec, payload in cands:
        clash = [link_identity(k, u) for k, u in payload["links"].items() if link_identity(k, u) in shared_idents]
        if clash:
            report["held"].append({"name": payload["name"], "reason": "shared_handle_in_staging:" + ",".join(sorted(clash))})
            continue
        final.append((key, rec, payload))

    # 3차: 적용
    now_label = now_label or dt.datetime.now(JST).strftime("%Y-%m-%d")
    taken_slugs = set()
    if os.path.isdir(assets_dir):
        taken_slugs = {f[:-5].lower() for f in os.listdir(assets_dir) if f.endswith(".webp")}
    for p in live_profiles:
        m = re.match(r"assets/teams/(.+)\.webp$", str(p.get("photo") or ""))
        if m:
            taken_slugs.add(re.sub(r"-m\d+$", "", m.group(1)).lower())

    new_rows, applied = [], []
    for key, rec, payload in final:
        src_img = None
        dest_rel = None
        if payload.get("photo"):
            src_img = os.path.join(staging_dir, payload["photo"])
            if not os.path.isfile(src_img):
                report["held"].append({"name": payload["name"], "reason": "photo_file_missing"})
                continue
            slug = payload.get("slug") or re.sub(r"[^0-9a-z]+", "", key) or ""
            slug = re.sub(r"[^0-9a-z\-]+", "", slug.lower())[:48]
            if not slug:
                slug = "t" + hashlib.sha1(payload["name"].encode("utf-8")).hexdigest()[:8]
            base_slug = slug
            if slug in taken_slugs:
                h = hashlib.sha1(payload["name"].encode("utf-8")).hexdigest()[:4]
                slug = "%s-%s" % (base_slug[:42], h)
                n = 1
                while slug in taken_slugs:
                    n += 1
                    slug = "%s-%s%d" % (base_slug[:40], h, n)
            taken_slugs.add(slug)
            dest_rel = "assets/teams/%s.webp" % slug
        row = build_profile_row(payload, photo_rel=dest_rel, now_label=now_label)
        new_rows.append(row)
        if src_img and not dry_run:
            os.makedirs(assets_dir, exist_ok=True)
            with open(src_img, "rb") as fh:
                blob = fh.read()
            dest_path = os.path.join(repo_root, dest_rel)
            with open(dest_path, "wb") as fh:
                fh.write(blob)
            # 2027-01-02 Phase 3 — 복사(copy)만 하면 스테이징에 같은 사진이 영원히 남는다(중복 이미지 누적).
            #   라이브에 **성공적으로 쓴 뒤에만** 스테이징 원본을 지운다(move). 이력은 git 에 남는다.
            if os.path.isfile(dest_path) and os.path.getsize(dest_path) == len(blob):
                try:
                    os.remove(src_img)
                except OSError:
                    pass
        applied.append({
            "name": row["name"], "photo": dest_rel, "links": row.get("links"),
            "bioJa": row.get("bioJa"), "members": row.get("members"),
        })

    report["merged"] = applied
    if applied and not dry_run:
        prof_doc["teams"] = list(live_profiles) + new_rows
        report["changed"] = _write_if_changed(prof_path, dump_profiles(prof_doc))

    # 자동 병합 로그 — 병합이 있을 때만 append(매 실행 타임스탬프로 인한 불필요한 커밋 방지)
    if applied and not dry_run:
        log_doc = read_json(log_path, {"schema": 1, "events": []}) or {"schema": 1, "events": []}
        log_doc.setdefault("events", [])
        log_doc["events"].append({"at": now_jst(), "merged": applied})
        log_doc["events"] = log_doc["events"][-200:]
        _write_if_changed(log_path, json.dumps(log_doc, ensure_ascii=False, indent=1) + "\n")
    return report


def main(argv=None) -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="오시스테 프로필 스테이징 → 라이브 자동 병합(크레딧 0)")
    ap.add_argument("--repo", default=os.path.dirname(here))
    ap.add_argument("--staging-dir", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    rep = apply_staged(args.repo, args.staging_dir, dry_run=args.dry_run)
    print(json.dumps({"dryRun": args.dry_run, "merged": [m["name"] for m in rep.get("merged") or []],
                      "heldCount": len(rep.get("held") or []), "changed": rep.get("changed"),
                      "skipped": rep.get("skipped")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
