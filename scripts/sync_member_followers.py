#!/usr/bin/env python3
"""오시스테 멤버·그룹 X 팔로워 랭킹 데이터 빌더 — data/idol_member_followers.json

수집 담당(AI 팀원)이 워크스페이스 `oshiste-followers/result_<담당>.json` 에 남긴
[{handle, followers, name?, team?, checkedAt?}] 결과 파일을 읽어
`data/idol_member_followers.json` 한 파일로 합친다.
`ranking.html` 은 이 JSON 하나만 읽어 멤버 랭킹 · 그룹 합계 랭킹을 그린다.

사용 예:
    python3 scripts/sync_member_followers.py --results /workspace/oshiste-followers
    python3 scripts/sync_member_followers.py --results result_a.json result_b.json
    python3 scripts/sync_member_followers.py --sample   # UI 목업용 샘플(27명) — 실제 수치 아님

규칙
- 결과의 handle(@ 제거·소문자)을 data/idol_team_profiles.json 의 멤버 xUrl handle 과 맞춘다.
- handle 이 없거나 안 맞으면 team + (name 또는 nameKo) 정확 일치로만 맞춘다(추측 매칭 금지).
- 같은 handle 결과가 여러 번이면 checkedAt 이 가장 늦은 값을 쓴다.
- followers 가 숫자가 아니거나 null 이면 0으로 바꾸지 않고 랭킹·합계에서 제외한다.
  (status: protected / suspended / not_found / no_handle 등도 같은 이유로 제외 — status 별 건수만 기록)
- 결과 행의 excludeFromRanking 이 true 이면 followers 숫자가 있어도 랭킹·합계에서 제외한다
  (NO SEED 처럼 X 핸들·프로필 링크는 유지하되 랭킹에서만 빼는 계정 — excluded["exclude_from_ranking"]).
- followers 가 0 이하(0명·음수)이면 점거·비활성·수집 오류로 보고 랭킹·합계에서 제외한다(excluded["zero_or_invalid"]).
  0명을 0 으로도 랭킹에 올리지 않는다.
- 팀+이름으로만 매칭됐는데 프로필에 확인된 X 링크(xUrl)가 없는 멤버는 결과의 handle 로 링크를 되살리지 않고
  제외한다(excluded["no_profile_x"] — 점거·미확인 계정).
- K-POP 가드(2026-12-28 세나님 확정): 팀명·별칭에 한글이 있는 팀(K-POP)이거나 팀·멤버 프로필에
  excludeFromRanking=true 가 붙은 팀/멤버는 팔로워 결과가 숫자로 와도 일본 아이돌 랭킹(members·teams 합계)에
  절대 올리지 않는다(excluded["kpop_guard"]). 프로필·링크는 유지하되 랭킹에서만 뺀다.
- 미성년 멤버 기준(2026-12-30 세나님 지시 #114969·#114992):
  · 중학생 이상 멤버(2026年度 기준 2014-04-01 이전 출생)는 랭킹·홍보에 모두 올린다.
  · 초등학생 멤버(2014-04-02 이후 출생)는 멤버 개인(memberProfiles 항목)에 excludeFromRanking=true·
    excludeFromPromotion=true 를 달아 개인 단위로 랭킹에서 뺀다(is_excluded_member) — 혼합 팀(ハロプロ研修生·EBiDAN NEXT)은
    팀 단위 플래그를 해제하고 초등학생 멤버 개인만 제외한다.
  · 초등학생 그룹(天神娘·BABY HEART)은 팀 단위 excludeFromRanking=true·excludeFromPromotion=true 를 유지한다.
  · 초등학생 멤버는 사진·개인 X 링크를 싣지 않는다(사진 없음 · xUrl 없음 → 결과 매칭돼도 no_profile_x / no photo).
- 급변 가드(quarantine): 직전 스냅샷(data/idol_member_followers.json) 대비 ±30% 또는 ±5,000명을 넘게
  달라진 값은 자동 보류한다(랭킹에 반영하지 않고 quarantine 목록에만 남김, --no-quarantine 로 해제).
- 그룹 합계(followersSum)는 **팔로워 수가 확인된 멤버만 더한 값**이고,
  countedMembers < memberCount 이면 partial=true(화면에 `일부 집계` 표시)로 남긴다.
  같은 멤버가 두 팀에 등록돼 있으면 그 멤버의 팔로워는 두 팀 합계에 모두 들어간다(멤버 랭킹은 한 줄).
  팀 레코드의 memberHandles 가 그 합계에 실제로 더해진 멤버 핸들 목록이다.
- 그룹 합계 증감(followersDelta, 2026-12-30 #114941): **양쪽 스냅샷 모두에 있던 공통 멤버(both snapshots)** 만
  지금 팔로워 − 그때 팔로워로 비교한다. 졸업·이탈로 멤버가 빠진 팀(≠ME 菅波 美玲 · きゅるりんってしてみて うた 등)은
  남은 공통 멤버의 실제 증감만 보이고, memberCompositionChanged=true · membersAddedCount ·
  membersRemovedCount · membersComparedCount 를 남겨 UI 가 「구성 변경 제외 / メンバー変動除く」 로 구분한다.
  이전 스냅샷 team 레코드에 members(핸들 목록)가 없는 옛 파일일 때만 예전 공식(followersSum 차이)으로 폴백한다.
- 공식 X 팔로워(officialXFollowers)는 수집 결과에 있을 때만 넣고, 없으면 null.
- 전주 대비 등락: 실행할 때마다 data/follower_snapshots/<YYYY-MM-DD>.json 에 그 날짜의 기준 스냅샷
  (멤버 handle→{rank, followers} · 팀 teamKey→{rank, followersSum})을 보관하고, 저장할 랭킹 문서는
  현재 날짜보다 이전 날짜의 가장 최근 스냅샷과 비교한다. 각 멤버·팀 레코드에
  rankDelta(양수=상승 ▲ · 음수=하락 ▼ · 0=유지 · 비교 없음/신규=null) · followersDelta(팀은 followersSum 기준) ·
  isNew(이전 스냅샷에 없던 멤버/팀)를, 루트에 comparedTo(비교 기준일 YYYY-MM-DD, 없으면 null)를 남긴다.
  비교할 이전 스냅샷이 없으면(null) 등락을 지어내지 않고 모두 null / isNew=false 로 둔다.
- 기간 탭(주/월/분기/반년/연도 — 2026-12-30 세나님 확정 #114489·#114494): data/follower_snapshots/ 에
  실제로 있는 스냅샷 날짜 목록을 문서 루트 `availableSnapshots`(["YYYY-MM-DD", ...])에 노출한다.
  ranking.html 의 JS 는 이 목록에서 기간에 맞는 스냅샷을 골라 그 JSON 을 동적으로 읽어 등락을 다시 계산한다.
  (원본 스냅샷이 없는 기간은 숫자를 지어내지 않고 「데이터 축적 중」 안내만 보여 준다.)
- 실제 수집 결과가 반영되면(비샘플) ranking.html 의 robots 메타를 index,follow 로 바꾼다.

표준 라이브러리만 쓴다. 네트워크 요청 없음.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata
from urllib.parse import urlparse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_PATH = os.path.join(BASE, "data", "idol_team_profiles.json")
TEAM_SOCIAL_PATH = os.path.join(BASE, "data", "team_social.json")
OUT_PATH = os.path.join(BASE, "data", "idol_member_followers.json")
RANKING_HTML = os.path.join(BASE, "ranking.html")
SNAPSHOTS_DIR = os.path.join(BASE, "data", "follower_snapshots")
SNAPSHOT_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")

JST = datetime.timezone(datetime.timedelta(hours=9))

SAMPLE_NOTE = "샘플 데이터 — 수집 중"
REAL_NOTE = ("실제 수집값 — oshiste-followers/result_*.json 을 scripts/sync_member_followers.py 로 합친 값. "
             "X 팔로워 수는 수집 시점 기준이며 이후 달라질 수 있다.")

# followers 가 없을 때의 상태값(수집 담당이 result 파일에 status 로 적어 보낼 수 있다).
# null 은 절대 0 으로 바꾸지 않는다 — 랭킹·그룹 합계에서 제외한다.
EXCLUDED_STATUSES = ("protected", "suspended", "not_found", "no_handle")
# 급변 자동 보류(quarantine): 직전 스냅샷 대비 이 비율 또는 절대 인원을 넘으면 보류.
QUARANTINE_PCT = 0.30
QUARANTINE_ABS = 5000

# 전체 / 메이저 / 지하 필터 — **확실한 메이저만** 명시적 목록으로 tier="major", 나머지는 자동 "underground".
# 데이터에 실제 있는 팀만 태그되며(없는 이름은 무시), 목록에 없는 모호한 팀은 억지로 메이저에 넣지 않는다.
# 메이저 분류 기준은 오시스테 자체 기준이며 추후 보정될 수 있다.
MAJOR_TEAM_NAMES = (
    # KYA / ＝LOVE 계열
    "=LOVE", "≠ME", "≒JOY",
    # KAWAII LAB.
    "FRUITS ZIPPER", "CUTIE STREET", "CANDY TUNE", "SWEET STEADY",
    # 스타더스트(超ときめき♡宣伝部·私立恵比寿中学·ももいろクローバーZ)
    "超ときめき♡宣伝部", "私立恵比寿中学", "ももいろクローバーZ", "超特急",
    # 사카미치(프로필 표기 별칭 포함)
    "乃木坂46", "櫻坂46", "日向坂46",
    "노기자카46 (乃木坂46)", "사쿠라자카46 (櫻坂46)", "히나타자카46 (日向坂46)",
    # 48그룹
    "AKB48", "SKE48", "NMB48", "HKT48", "NGT48", "STU48",
    # 하로프로
    "モーニング娘。", "アンジュルム", "Juice=Juice", "つばきファクトリー", "BEYOOOOONDS", "OCHA NORMA",
    # 2026-12-29 라운드7 배지 정합화(tier_badge_audit.json) — C 10팀 + i☆Ris.
    #  · 하로프로 7팀의 현행 팀 DB 표기(モーニング娘。'27 · アンジュルム(ex.スマイレージ) · ロージークロニクル) +
    #    STARTO(Hey! Say! JUMP) · iLiFE!(2026 日本コロムビア → 2027 Sony Music 메이저) ·
    #    高嶺のなでしこ(ビクター 2024-02-21 메이저) · i☆Ris(エイベックス×81プロデュース 声優アイドル 유닛).
    "モーニング娘。'27", "アンジュルム(ex.スマイレージ)", "ロージークロニクル", "Hey! Say! JUMP",
    "iLiFE!", "高嶺のなでしこ", "i☆Ris",
    # 2026-12-29 유키 1/4 조회 전 보완 — 새로 idol major 프로필을 보강한 HANA 를 랭킹 tier 에서도 「메이저」 로 맞춘다.
    # (二宮和也는 2026-12-30 세나님 지시 #114357 로 artist·excludeFromRanking=true — 랭킹 대상에서 뺐다.)
    "HANA",
    # 2026-12-29 유키 #114053 — EBiDAN NEXT(149명) category=major 정합(랭킹·홍보 제외 플래그로 순위 데이터에는 들어가지 않는다).
    "EBiDAN NEXT",
    # 2026-12-29 라운드7 배지 정합화 — teams·profile category=major 와 랭킹 tier 를 맞춘 B 42팀
    #  (category=major 인데 화이트리스트 누락으로 랭킹에서 「地下」 로 표시되던 팀).
    "Root mimi", "fav me", "JamsCollection", "わーすた", "Sweet Alley", "Rain Tree", "虹のコンキスタドール",
    "THE ORCHESTRA TOKYO", "MORE STAR", "ラフ×ラフ", "FES☆TIVE", "NEO JAPONISM", "WHITE SCORPION",
    "Peel the Apple", "AOAO", "INUWASI", "ドラマチックレコード", "MyDearDarlin’", "RE-GE", "メイビーME",
    "Appare!", "UtaGe!", "タイトル未定", "Task have Fun", "Devil ANTHEM.", "カラフルスクリーム",
    "衛星とカラテア", "マジカル・パンチライン", "なみだ色の消しごむ", "CYNHN", "SUPER☆GiRLS", "fishbowl",
    "Palette Parade", "ほくりくアイドル部", "アイドルカレッジ", "アップアップガールズ（２）", "AsIs",
    "手羽先センセーション", "二丁目の魁カミングアウト", "まねきケチャ", "@onefive", "かすみ草とステラ",
    # 2026-12-31 세나님 확정 #119981 — 지하 TOP25(IMG_5577~5579) 점검에서 僕が見たかった青空 이 地下(underground)로
    #  잘못 분류돼 있던 것을 발견. 秋元康 프로듀스 · 乃木坂46 공식 라이벌 메이저 그룹(avex trax) → major 로 교정.
    "僕が見たかった青空",
)
TIER_NOTE = "메이저 분류 기준은 오시스테 자체 기준이며 추후 보정될 수 있다."

# 지역 필터 — 팀 프로필에 실제로 적힌 활동 거점(base)만으로 분류한다(추측 금지).
# 大阪 → osaka · 東京 → tokyo · 그 외 기재값 → other · 미기재(빈 값) → unknown
# UI 의 '기타' 칩은 other + unknown 을 함께 보여 준다.
REGION_NOTE = "지역은 팀 프로필에 적힌 활동 거점 표기 기준이며 추측으로 채우지 않는다."
REGIONS = ("osaka", "tokyo", "nagoya", "fukuoka", "other", "unknown")
NAGOYA_KEYS = ("愛知", "名古屋", "아이치", "나고야")
FUKUOKA_KEYS = ("福岡", "博多", "후쿠오카", "하카타")


def region_of(team) -> str:
    """팀 프로필의 base(없으면 baseKo) 표기만으로 지역을 정한다.

    2026-12-28 세나님 확정: 오사카·도쿄 외에 나고야(愛知·名古屋)와 후쿠오카(福岡·博多)를 별도 지역으로 둔다.
    복수 표기('名古屋、大阪')는 기존처럼 오사카를 먼저 본다.
    """
    raw = str((team or {}).get("base") or (team or {}).get("baseKo") or "").strip()
    if not raw:
        return "unknown"
    s = unicodedata.normalize("NFKC", raw)
    if "大阪" in s or "오사카" in s:
        return "osaka"
    if "東京" in s or "도쿄" in s:
        return "tokyo"
    if any(k in s for k in NAGOYA_KEYS):
        return "nagoya"
    if any(k in s for k in FUKUOKA_KEYS):
        return "fukuoka"
    return "other"


def tier_of(team_name: str, team_key: str = "") -> str:
    """확실한 메이저 목록에 있으면 "major", 그 외는 자동 "underground"."""
    key = team_key or norm_name(team_name)
    major_keys = {norm_name(n) for n in MAJOR_TEAM_NAMES}
    return "major" if (team_name in MAJOR_TEAM_NAMES or key in major_keys) else "underground"

# UI 목업용 샘플 구성: (팀명, 뽑을 멤버 수, 팔로워 하한, 상한)
# 앞 팀들은 전원 집계(full), 뒤 팀들은 일부만 집계(partial)해 두 표시 규칙을 모두 보여 준다.
SAMPLE_PLAN = (
    ("AKB48", 3, 60000, 420000),
    ("=LOVE", 4, 30000, 320000),
    ("≒JOY", 3, 20000, 160000),
    ("異次元ポケットドール", 3, 8000, 95000),
    ("可憐なアイボリー", 3, 9000, 88000),
    ("ウメコマチ", 2, 2000, 32000),
    ("AZ-ON", 5, 1200, 26000),       # 전원(5/5) — 전체 집계 예시
    ("GRINOAH", 4, 800, 16000),      # 전원(4/4) — 전체 집계 예시
)

HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,30}$")
X_HOSTS = ("x.com", "twitter.com", "www.x.com", "www.twitter.com", "mobile.twitter.com")

# 랭킹 사진 커버리지 규칙(2026-12-28 세나님 지시):
# - 랭킹에 오른 멤버의 photo 는 비어 있으면 안 된다. 공식 1차 출처에서 본인 사진을 못 찾은 멤버만
#   (팀명, 이름)으로 명시 예외를 둔다. 예외가 아닌 빈 사진이 생기면 테스트·CI 가 바로 잡는다.
# - TOP PHOTO_TOP_REQUIRED 안에는 예외도 두지 않는다 — 전원 사진 보유.
PHOTO_TOP_REQUIRED = 100
PHOTO_EMPTY_EXCEPTIONS = frozenset({
    # 2026-12-29: 마지막 2명(あまでじ ねむ·しの)도 공식 X @amadeji_info 미디어(official_x_media)에서
    # 실제 사진을 받아 보강 → 예외 목록 비움. 랭킹 멤버 6,462/6,462 (100.00%) · 팀 1,267/1,267 (100%).
})

# K-POP 가드 — 한글 팀명·별칭(예: 태연 (소녀시대)·서은광 (비투비)·아이유) 또는
# 프로필/멤버 프로필의 excludeFromRanking=true(예: J.Y. Park)면 일본 아이돌 랭킹에 넣지 않는다.
HANGUL_RE = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")


def has_hangul(text) -> bool:
    return bool(HANGUL_RE.search(str(text or "")))


def is_kpop_or_excluded_team(team) -> bool:
    """팀이 K-POP(한글 팀명/별칭)이거나 excludeFromRanking=true, 또는 비아이돌(artist·character)이면 랭킹에서 뺀다."""
    if not isinstance(team, dict):
        return False
    if team.get("excludeFromRanking") is True:
        return True
    # 2026-12-29 유키 #114084 — artist·character 로 분류된 팀은 아이돌 랭킹 대상이 아니다(오분류 잔여 방지).
    if str(team.get("target_type") or "idol").strip().lower() in ("artist", "character"):
        return True
    if has_hangul(team.get("name") or ""):
        return True
    return any(has_hangul(a) for a in (team.get("aliases") or []))


def is_excluded_member(profile, team_blocked: bool = False) -> bool:
    """멤버 프로필의 excludeFromRanking=true 또는 K-POP 팀 소속이면 랭킹에서 뺀다.

    2026-12-30 #114969·#114992: 초등학생 멤버 개인에도 excludeFromRanking=true 를 달아 혼합 팀에서 개인 단위로 뺀다.
    """
    if team_blocked:
        return True
    return isinstance(profile, dict) and profile.get("excludeFromRanking") is True


# --------------------------------------------------------------------------- 유틸

def norm_name(value: str) -> str:
    """팀 키 — sync_idol_stay._norm_name 과 같은 규칙(NFKC 소문자, 문자·숫자만)."""
    s = unicodedata.normalize("NFKC", value or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def norm_handle(value: str) -> str:
    """'@Name' · 'https://x.com/Name' · 'x.com/Name/' → 'name'."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if "://" in raw or raw.lower().startswith(("x.com/", "twitter.com/", "www.x.com/")):
        url = raw if "://" in raw else "https://" + raw
        try:
            parsed = urlparse(url)
            host = (parsed.hostname or "").lower()
            if host in X_HOSTS:
                path = (parsed.path or "").strip("/").split("/")
                if path and path[0] and path[0].lower() not in ("i", "intent", "search", "home", "share"):
                    return path[0].lstrip("@").lower()
        except ValueError:
            return ""
        return ""
    return raw.lstrip("@").strip().lower()


def is_handle(handle: str) -> bool:
    return bool(HANDLE_RE.match(handle or ""))


def parse_followers(value):
    """숫자 · '12,345' · '12.3万' · '1.2万' → int. 못 읽으면 None(지어내지 않는다)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            n = int(value)
        except (ValueError, OverflowError):
            return None
        return n if n >= 0 else None
    s = str(value or "").strip().replace(",", "").replace(" ", "")
    if not s:
        return None
    mult = 1
    if s.endswith("万") or s.endswith("萬"):
        mult, s = 10000, s[:-1]
    elif s.endswith("만"):
        mult, s = 10000, s[:-1]
    elif s.endswith("K") or s.endswith("k"):
        mult, s = 1000, s[:-1]
    elif s.endswith("M") or s.endswith("m"):
        mult, s = 1000000, s[:-1]
    try:
        n = int(round(float(s) * mult))
    except ValueError:
        return None
    return n if n >= 0 else None


def canonical_x_url(url: str) -> str:
    """X/Twitter URL → 정규형 `https://x.com/<handle>`. 옛 twitter.com·mobile·쿼리·끝슬래시 정리.

    2026-12-28 세나님 규칙: `twitter.com/<handle>` 는 `x.com/<handle>` 으로 통일한다(핸들 표기는 원문 대소문자 유지).
    X 호스트가 아니거나 프로필 핸들 경로가 아니면 ""(수동 경로 URL 은 원문 유지).
    """
    s = str(url or "").strip()
    if not s:
        return ""
    try:
        parsed = urlparse(s)
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https") or (parsed.hostname or "").lower() not in X_HOSTS:
        return ""
    segs = [seg for seg in (parsed.path or "").split("/") if seg]
    if not segs:
        return s
    handle = segs[0].lstrip("@")
    if not is_handle(handle):
        return s
    tail = "/" + "/".join(segs[1:]) if len(segs) > 1 else ""
    return "https://x.com/" + handle + tail


def valid_x_url(url: str) -> str:
    return canonical_x_url(url)


def photo_gaps(doc: dict, top_n: int = PHOTO_TOP_REQUIRED, allowed=PHOTO_EMPTY_EXCEPTIONS) -> dict:
    """빈 사진(photo "") 멤버 감사 — {"empty", "unexpected", "top"} (rank 오름차순)."""
    members = [m for m in (doc or {}).get("members") or [] if isinstance(m, dict)]
    members.sort(key=lambda m: m.get("rank") or 0)
    empty = [m for m in members if not str(m.get("photo") or "").strip()]
    unexpected = [m for m in empty if (m.get("team"), m.get("name")) not in allowed]
    top = [m for m in empty if (m.get("rank") or 0) <= top_n]
    return {"empty": empty, "unexpected": unexpected, "top": top}


def today_jst(now: datetime.datetime) -> str:
    return now.astimezone(JST).date().isoformat()


# --------------------------------------------------------------------------- 프로필

def load_json(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def index_profiles(profiles_doc: dict):
    """(members, by_handle, teams) — 멤버 프로필 레코드와 팀별 전체 인원."""
    teams = []
    members = []
    by_handle = {}
    for t in (profiles_doc or {}).get("teams") or []:
        if not isinstance(t, dict) or not t.get("name"):
            continue
        name = str(t["name"]).strip()
        team_key = norm_name(name)
        links = t.get("links") if isinstance(t.get("links"), dict) else {}
        profiles = [m for m in (t.get("memberProfiles") or []) if isinstance(m, dict) and m.get("name")]
        stated = t.get("memberCount")
        total = 0
        if isinstance(stated, int) and stated > 0:
            total = stated
        if isinstance(t.get("members"), list):
            total = max(total, len(t["members"]))
        total = max(total, len(profiles))
        cat = t.get("category")
        team_blocked = is_kpop_or_excluded_team(t)
        team = {
            "name": name,
            "teamKey": team_key,
            "photo": str(t.get("photo") or ""),
            # 2026-12-30 라운드15 — 프로필에 category 가 비어 있어도(누락·null) 랭킹 멤버·팀의 category 가 null 이 되지 않게
            #   tier_of() 로 폴백한다(기본 underground · MAJOR_TEAM_NAMES 만 major). QA4 category null 49건(10팀) 재발 방지.
            "category": cat if cat in ("major", "underground") else tier_of(name, team_key),
            "memberCount": total,
            "officialX": valid_x_url(links.get("x") or ""),
            "base": str(t.get("base") or "").strip(),
            "region": region_of(t),
            "excludeFromRanking": team_blocked,
        }
        teams.append(team)
        for m in profiles:
            x_url = valid_x_url(m.get("xUrl") or "")
            handle = norm_handle(x_url)
            rec = {
                "name": str(m.get("name") or "").strip(),
                "nameKo": str(m.get("nameKo") or "").strip(),
                "team": name,
                "teamKey": team_key,
                "base": team.get("base", ""),
                "region": team.get("region", "unknown"),
                "xUrl": x_url,
                "handle": handle if is_handle(handle) else "",
                "photo": str(m.get("photo") or ""),
                "excludeFromRanking": is_excluded_member(m, team_blocked),
            }
            members.append(rec)
            if rec["handle"]:
                by_handle.setdefault(rec["handle"], []).append(rec)
    return members, by_handle, teams


def pick_member(candidates, handle, entry):
    """같은 handle 이 여러 멤버 프로필에 걸릴 때 team·name 으로 좁힌다(추측 확장 금지)."""
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    team = norm_name(entry.get("team") or "")
    name = str(entry.get("name") or "").strip()
    if team:
        by_team = [c for c in candidates if c["teamKey"] == team or norm_name(c["team"]) == team]
        if len(by_team) == 1:
            return by_team[0]
        if by_team:
            candidates = by_team
    if name:
        by_name = [c for c in candidates if name in (c["name"], c["nameKo"])]
        if by_name:
            return by_name[0]
    return candidates[0]


def match_result(entry: dict, members: list, by_handle: dict):
    """결과 1건 → 프로필 멤버 레코드 또는 None."""
    if not isinstance(entry, dict):
        return None
    handle = norm_handle(entry.get("handle") or entry.get("xUrl") or entry.get("url") or "")
    if handle and is_handle(handle) and handle in by_handle:
        return pick_member(by_handle[handle], handle, entry)
    team = str(entry.get("team") or "").strip()
    name = str(entry.get("name") or "").strip()
    if not (team and name):
        return None
    tkey = norm_name(team)
    hits = [m for m in members if (m["teamKey"] == tkey or norm_name(m["team"]) == tkey) and name in (m["name"], m["nameKo"])]
    if len(hits) == 1:
        return hits[0]
    return None


def collect_result_files(inputs) -> list:
    """디렉터리·파일·glob 문자열 목록 → 결과 JSON 문서 목록."""
    docs = []
    for item in inputs or ():
        path = str(item)
        if os.path.isdir(path):
            files = sorted(glob.glob(os.path.join(path, "result_*.json")))
        elif any(ch in path for ch in "*?["):
            files = sorted(glob.glob(path))
        else:
            files = [path] if os.path.exists(path) else []
        for f in files:
            doc = load_json(f)
            if doc is None:
                print("FOLLOWERS skip unreadable result: %s" % f, file=sys.stderr)
                continue
            if isinstance(doc, dict):
                doc = doc.get("results") or doc.get("members") or []
            if isinstance(doc, list):
                docs.extend(doc)
    return docs


# --------------------------------------------------------------------------- 빌더

def _checked_label(latest_iso: str, fallback_date: str):
    """최신 checkedAt(ISO) → (날짜, 라벨 'YYYY-MM-DD HH:MM JST'). 없으면 fallback."""
    raw = str(latest_iso or "").strip()
    if raw and "T" not in raw and " " not in raw:
        return raw, raw
    if raw:
        try:
            dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=JST)
            dt = dt.astimezone(JST)
            return dt.date().isoformat(), dt.strftime("%Y-%m-%d %H:%M JST")
        except ValueError:
            pass
    return fallback_date, fallback_date


def is_nonpositive_raw(value) -> bool:
    """parse_followers 가 None 을 돌려준 원본값이 0 이하 숫자인지(음수 등) — zero_or_invalid 로 분류."""
    if isinstance(value, bool):
        return False
    try:
        return float(str(value).replace(",", "").strip()) <= 0
    except (TypeError, ValueError):
        return False


def is_quarantine(new_val: int, prev_val) -> bool:
    """직전 스냅샷 대비 ±30% 또는 ±5,000명 초과 급변이면 자동 보류."""
    if prev_val is None:
        return False
    try:
        prev_val = int(prev_val)
    except (TypeError, ValueError):
        return False
    delta = abs(int(new_val) - prev_val)
    if delta > QUARANTINE_ABS:
        return True
    if prev_val == 0:
        return int(new_val) > 0
    return (delta / float(prev_val)) > QUARANTINE_PCT


# --------------------------------------------------------------------------- 전주 대비 등락 (스냅샷)

def _snapshot_member_index(doc: dict) -> dict:
    """랭킹 문서 → {handle: {rank, followers, tier}} (스냅샷에 필요한 값만).

    tier 는 「메이저/지하」 필터 탭에서 같은 tier 안 순위 등락(tierRankDelta)을 다시 매기는 기준이다
    (2026-12-30 #114452 — 지하/메이저 1위에 ▼1 같은 모순 배지가 뜨던 문제).
    """
    out = {}
    for m in (doc or {}).get("members") or []:
        if not isinstance(m, dict):
            continue
        handle = str(m.get("handle") or "").strip().lower().lstrip("@")
        rank, total = m.get("rank"), m.get("followers")
        if not handle or not isinstance(rank, int) or isinstance(rank, bool):
            continue
        if not isinstance(total, int) or isinstance(total, bool):
            continue
        rec = {"rank": rank, "followers": total}
        if m.get("tier") in ("major", "underground"):
            rec["tier"] = m["tier"]
        out[handle] = rec
    return out


def _snapshot_team_index(doc: dict) -> dict:
    """랭킹 문서 → {teamKey: {rank, followersSum, tier, members}}.

    2026-12-30 #114941 — 그룹 합계 증감은 **양쪽 스냅샷 모두에 있던 공통 멤버("both snapshots") 기준**으로
    계산한다. 그래야 ≠ME(菅波 美玲 졸업) · きゅるりんってしてみて(うた 졸업)처럼 멤버가 나간 팀이
    졸업 멤버의 팔로워까지 빠진 것처럼 "폭락"으로 보이지 않는다. 그 공통 멤버를 다시 계산하려면
    스냅샷 시점의 팀별 멤버 목록이 필요하므로 teams 레코드에 members(핸들 목록)를 함께 남긴다.
    (멤버 → 팔로워 수는 같은 스냅샷의 members[handle].followers 를 본다.)
    목록은 팀 레코드의 memberHandles(빌더가 팀 버킷에서 그대로 넘긴 목록)를 쓰고, 없으면
    doc.members 의 teamKey 로 묶어 대체한다.
    """
    members_by_team = {}
    for m in (doc or {}).get("members") or []:
        if not isinstance(m, dict):
            continue
        tk = str(m.get("teamKey") or "").strip()
        h = str(m.get("handle") or "").strip().lower().lstrip("@")
        f = m.get("followers")
        if not tk or not h or not isinstance(f, int) or isinstance(f, bool):
            continue
        members_by_team.setdefault(tk, {})[h] = f
    out = {}
    for t in (doc or {}).get("teams") or []:
        if not isinstance(t, dict):
            continue
        key = str(t.get("teamKey") or "").strip()
        rank, total = t.get("rank"), t.get("followersSum")
        if not key or not isinstance(rank, int) or isinstance(rank, bool):
            continue
        if not isinstance(total, int) or isinstance(total, bool):
            continue
        rec = {"rank": rank, "followersSum": total}
        if t.get("tier") in ("major", "underground"):
            rec["tier"] = t["tier"]
        bucket = members_by_team.get(key) or {}
        handles = [str(h).strip().lower().lstrip("@") for h in (t.get("memberHandles") or [])
                   if isinstance(h, str) and h.strip()]
        if not handles and bucket:
            handles = [h for h, _ in sorted(bucket.items(), key=lambda kv: (-kv[1], kv[0]))]
        # 같은 스냅샷 members 에 팔로워가 있는 핸들만 남긴다(중복 제거·순서 유지).
        clean = []
        for h in handles:
            if h in bucket and h not in clean:
                clean.append(h)
        if clean:
            rec["members"] = clean
        out[key] = rec
    return out


def make_snapshot(doc: dict, date: str) -> dict:
    """현재 랭킹 문서 → 전주 대비 비교용 기준 스냅샷."""
    snap = {
        "schema": 1,
        "date": date,
        "checkedAt": (doc or {}).get("checkedAt"),
        "generatedAt": (doc or {}).get("generatedAt"),
        "members": _snapshot_member_index(doc),
        "teams": _snapshot_team_index(doc),
    }
    # 🆔 teamId 복사(가산 · 2027-01-02 Phase 1) — teams{teamKey}.teamId · members{handle}.teamId.
    #    스냅샷 members 는 핸들 키라 teamKey 가 없다 → 현재 문서의 handle→teamKey 로 찾는다(스냅샷 teams[].members 우선).
    try:
        import team_ids as _team_ids
        reg = _team_ids.load(BASE)
        if reg is not None:
            h2t = {str(m.get("handle") or "").strip().lower(): m.get("teamKey")
                   for m in (doc or {}).get("members") or [] if isinstance(m, dict) and m.get("teamKey")}
            _team_ids.stamp_snapshot_doc(snap, reg, handle_team=h2t)
    except Exception as exc:  # noqa: BLE001 — teamId 없이도 스냅샷은 만든다
        print("FOLLOWERS snapshot team_ids skipped %s" % type(exc).__name__)
    return snap


def save_snapshot(snapshots_dir: str, date: str, doc: dict) -> str:
    """스냅샷 저장 — 같은 날짜 파일은 최신 상태로 덮어쓴다(내용이 같으면 쓰지 않는다)."""
    os.makedirs(snapshots_dir, exist_ok=True)
    path = os.path.join(snapshots_dir, str(date) + ".json")
    text = json.dumps(make_snapshot(doc, date), ensure_ascii=False, separators=(",", ":")) + "\n"
    write_if_changed(path, text)
    return path


def list_snapshot_dates(snapshots_dir: str) -> list:
    try:
        names = os.listdir(snapshots_dir)
    except OSError:
        return []
    dates = []
    for name in names:
        m = SNAPSHOT_DATE_RE.match(name)
        if m:
            dates.append(m.group(1))
    return sorted(dates)


def find_prev_snapshot(snapshots_dir: str, before_date: str):
    """before_date('YYYY-MM-DD') 보다 이전 날짜 중 가장 최근 스냅샷 → (date, snapshot) 또는 (None, None)."""
    before = str(before_date or "").strip()
    if not before:
        return None, None
    for d in reversed([x for x in list_snapshot_dates(snapshots_dir) if x < before]):
        snap = load_json(os.path.join(snapshots_dir, d + ".json"))
        if isinstance(snap, dict) and isinstance(snap.get("members"), dict) and isinstance(snap.get("teams"), dict):
            snap = dict(snap)
            snap["date"] = d
            return d, snap
    return None, None


def archive_snapshot(snapshots_dir: str, doc) -> str:
    """현재 데이터(비샘플)를 그 문서의 기준일(checkedAt) 스냅샷으로 보관한다. 샘플·날짜 없음은 건너뛴다."""
    if not isinstance(doc, dict) or doc.get("isSample"):
        return ""
    date = str(doc.get("checkedAt") or "").strip()
    if not SNAPSHOT_DATE_RE.match(date + ".json"):
        return ""
    return save_snapshot(snapshots_dir, date, doc)


def _tier_of_record(rec) -> str:
    """레코드의 tier — major 만 major, 나머지(underground·미기재)는 underground."""
    if isinstance(rec, dict) and rec.get("tier") == "major":
        return "major"
    if isinstance(rec, dict) and rec.get("tier") == "underground":
        return "underground"
    return ""


# 2026-12-28 스냅샷(data/follower_snapshots/2026-12-28.json)에는 tier 필드가 없다(그때 스냅샷 서식에 없었음).
# 그 주 랭킹 문서(커밋 300b1e2d · generatedAt 2026-12-28T13:59:05+09:00 · 6,462명/1,267팀 — 스냅샷과 순위·값 전수 일치)에서
# 확인한 tier 를 보완표로 둔다. 이후 스냅샷(2026-12-30~)은 tier 를 직접 담으므로 이 표는 2026-12-28 에만 쓰인다.
SNAPSHOT_TIER_HINTS = {
    "2026-12-28": {
        "members": {
            "suganami_mirei": "major", "13mizuki_5": "underground", "uta__0624": "underground", "ufk_yeshappy": "underground",
            "jiemei_tsumugi": "underground", "bavorock0223": "underground", "ikuro9": "underground",
            "yamaga_jr_gong": "underground", "arisa_rabbitbit": "underground", "sugoigasuto": "underground",
            "kousukeusemusic": "underground", "boasenpai": "underground", "mby_ruru_": "underground",
            "momose_sena": "underground", "tsi_999": "underground", "livreal_fuyumu": "underground",
            "more_mio_m": "underground", "buchi_sugoi_usa": "underground", "mby_mei": "underground",
            "mint_icenuts": "underground", "yokoyama_hiyori": "underground", "asagiri_s2": "underground",
            "ic_usagi": "underground", "lilia_hns": "underground", "melnoir_nana": "underground",
        },
        "teams": {
            "朝練ガールズ": "underground", "すごいバンド名にしたかった": "underground", "哲誠": "underground",
        },
    },
}


def _tier_rank_index(ordered_items, key_of, tier_of):
    """이미 rank 순서인 레코드 목록 → {key: 같은 tier 안에서의 순번(1..N)}."""
    counters = {}
    out = {}
    for item in ordered_items:
        key, tier = key_of(item), tier_of(item)
        if not key or tier not in ("major", "underground"):
            continue
        counters[tier] = counters.get(tier, 0) + 1
        out[key] = counters[tier]
    return out


def common_member_team_delta(curr_map: dict, prev_handles, prev_members: dict):
    """그룹 합계 증감을 **양쪽 스냅샷 모두에 있는 공통 멤버(both snapshots)** 로만 계산한다.

    curr_map: {handle: followers} 지금 팀 멤버
    prev_handles: 이전 스냅샷 teams[tk].members (핸들 목록)
    prev_members: 이전 스냅샷 members ({handle: {rank, followers, ...}})
    → (delta, added, removed, common) · prev_handles 가 목록이 아니면 None(옛 스냅샷 → 호출부가 예전 공식으로 폴백).
    공통 멤버가 0명이면 delta=None(숫자를 지어내지 않는다).
    """
    if not isinstance(prev_handles, list) or not isinstance(curr_map, dict) or not curr_map:
        return None
    prev_followers = {}
    for h in prev_handles:
        hh = str(h or "").strip().lower().lstrip("@")
        rec = prev_members.get(hh) if isinstance(prev_members, dict) else None
        if not hh or not isinstance(rec, dict):
            continue
        f = rec.get("followers")
        if isinstance(f, int) and not isinstance(f, bool):
            prev_followers[hh] = f
    common = sorted(set(curr_map) & set(prev_followers))
    added = sorted(set(curr_map) - set(prev_followers))
    removed = sorted(set(prev_followers) - set(curr_map))
    delta = (sum(int(curr_map[h]) for h in common) - sum(prev_followers[h] for h in common)) if common else None
    return delta, len(added), len(removed), len(common)


def apply_deltas(doc: dict, prev_snapshot, prev_doc=None) -> dict:
    """doc 의 멤버·팀 레코드에 rankDelta · followersDelta · isNew, 루트에 comparedTo · prevSnapshot 을 기록한다.

    - rankDelta = prevRank - currRank  (양수 = 순위 상승 ▲ · 음수 = 하락 ▼ · 0 = 유지)
    - followersDelta = currFollowers - prevFollowers (팀은 followersSum 기준)
    - isNew = 이전 스냅샷에 없던 멤버/팀
    - 비교할 이전 스냅샷이 없으면(comparedTo null) 등락을 지어내지 않고 모두 null / isNew=false 로 둔다.

    2026-12-30 #114941 — 팀 followersDelta 는 **양쪽 스냅샷 모두에 있던 공통 멤버 기준**으로 계산한다.
    이전 스냅샷 team 레코드에 members(핸들 목록)가 있으면 그 멤버 중 지금도 팀에 있는 멤버만
    지금 팔로워 − 그때 팔로워로 비교한다(졸업·이탈 멤버의 팔로워를 빼서 폭락처럼 보이던 문제 수정).
    구성이 바뀐 팀은 memberCompositionChanged=true · membersAddedCount · membersRemovedCount ·
    membersComparedCount 를 남겨 UI 가 「구성 변경 제외 / メンバー変動除く」 로 정직하게 구분한다.
    members 목록이 없는 옛 스냅샷일 때만 예전 공식(followersSum 차이)으로 폴백한다.

    2026-12-30 #114452 — 「메이저/지하」 필터 탭에서도 전체 기준 rankDelta 를 그대로 써서
    '지하 1위 ▼1' 같은 모순 배지가 뜨던 문제: 같은 tier 안 순번(tierRank)과 그 등락(tierRankDelta)을 따로
    기록한다. 이전 스냅샷에 tier 가 없으면(2026-12-28.json) 직전 라이브 문서(prev_doc) 또는 현재 문서의 tier 로
    이전 tier 순번을 다시 매긴다.
    """
    prev_date = None
    prev_members = {}
    prev_teams = {}
    if isinstance(prev_snapshot, dict):
        cand = str(prev_snapshot.get("date") or "").strip()
        if cand:
            prev_date = cand
            prev_members = prev_snapshot.get("members") if isinstance(prev_snapshot.get("members"), dict) else {}
            prev_teams = prev_snapshot.get("teams") if isinstance(prev_snapshot.get("teams"), dict) else {}
    doc["comparedTo"] = prev_date
    doc["prevSnapshot"] = prev_date

    members = [m for m in (doc.get("members") or []) if isinstance(m, dict)]
    teams = [t for t in (doc.get("teams") or []) if isinstance(t, dict)]
    mkey = lambda m: str(m.get("handle") or "").strip().lower().lstrip("@")
    tkey = lambda t: str(t.get("teamKey") or "").strip()
    curr_member_tier_rank = _tier_rank_index(sorted(members, key=lambda m: m.get("rank") or 0),
                                             mkey, lambda m: _tier_of_record(m))
    curr_team_tier_rank = _tier_rank_index(sorted(teams, key=lambda t: t.get("rank") or 0),
                                           tkey, lambda t: _tier_of_record(t))
    # 이전 tier 순번: 스냅샷 tier → (없으면) 직전 라이브 문서 tier → (그래도 없으면) 현재 문서 tier
    prev_doc_member_tier = {}
    prev_doc_team_tier = {}
    if isinstance(prev_doc, dict) and not prev_doc.get("isSample"):
        for m in prev_doc.get("members") or []:
            if isinstance(m, dict) and m.get("handle"):
                prev_doc_member_tier[mkey(m)] = _tier_of_record(m)
        for t in prev_doc.get("teams") or []:
            if isinstance(t, dict) and t.get("teamKey"):
                prev_doc_team_tier[tkey(t)] = _tier_of_record(t)
    curr_member_tier = {mkey(m): _tier_of_record(m) for m in members if mkey(m)}
    curr_team_tier = {tkey(t): _tier_of_record(t) for t in teams if tkey(t)}
    # 지금 팀별 멤버 지도 {teamKey: {handle: followers}} — 공통 멤버 기준 팀 증감 계산용(#114941).
    #   팀 레코드의 memberHandles(그 팀 합계에 실제로 더해진 핸들)가 우선이고,
    #   없으면(옛 문서) doc.members 의 teamKey 로 묶어 대체한다.
    member_followers = {}
    curr_team_members = {}
    for m in members:
        tk, h, f = str(m.get("teamKey") or "").strip(), mkey(m), m.get("followers")
        if not h or not isinstance(f, int) or isinstance(f, bool):
            continue
        member_followers[h] = int(f)
        if tk:
            curr_team_members.setdefault(tk, {})[h] = int(f)

    def _curr_team_map(team_rec):
        hs = team_rec.get("memberHandles") if isinstance(team_rec.get("memberHandles"), list) else None
        if hs:
            return {str(h).strip().lower().lstrip("@"): member_followers[str(h).strip().lower().lstrip("@")]
                    for h in hs if str(h).strip().lower().lstrip("@") in member_followers}
        return curr_team_members.get(tkey(team_rec))

    def _prev_tier_ranks(entries, prev_doc_tier, curr_tier, hint_map):
        ordered = sorted([(k, v) for k, v in entries.items() if isinstance(v, dict)],
                         key=lambda kv: kv[1].get("rank") if isinstance(kv[1].get("rank"), int) else 10 ** 9)
        counters = {}
        out = {}
        for k, rec in ordered:
            # 2026-12-31: assets/ranking.js snapshotTierRankMap 과 동일 규칙(rec.tier → 보완표 → 현재 문서 tier).
            # 이전 문서(prev_doc_tier) fallback 을 쓰면 이번에 랭킹에서 빠진 보호 멤버·팀(현재 문서에 없음)의 tier 가
            # 되살아나 이전 tier 순번이 JS 재계산과 1씩 어긋난다(tierRankDelta -7 vs -6).
            tier = _tier_of_record(rec) or hint_map.get(k) or curr_tier.get(k) or ""
            if tier not in ("major", "underground"):
                continue
            counters[tier] = counters.get(tier, 0) + 1
            out[k] = counters[tier]
        return out

    hints = SNAPSHOT_TIER_HINTS.get(prev_date or "") or {}
    prev_member_tier_rank = _prev_tier_ranks(prev_members, prev_doc_member_tier, curr_member_tier,
                                             hints.get("members") or {}) if prev_date else {}
    prev_team_tier_rank = _prev_tier_ranks(prev_teams, prev_doc_team_tier, curr_team_tier,
                                           hints.get("teams") or {}) if prev_date else {}

    for m in members:
        if prev_date is None:
            m["rankDelta"], m["followersDelta"], m["isNew"] = None, None, False
            m["tierRank"] = curr_member_tier_rank.get(mkey(m))
            m["tierRankDelta"] = None
            continue
        handle = mkey(m)
        prev = prev_members.get(handle) if handle else None
        tr, ptr = curr_member_tier_rank.get(handle), prev_member_tier_rank.get(handle)
        m["tierRank"] = tr
        m["tierRankDelta"] = (ptr - tr) if (tr is not None and ptr is not None) else None
        if (not isinstance(prev, dict)
                or not isinstance(prev.get("rank"), int) or isinstance(prev.get("rank"), bool)
                or not isinstance(prev.get("followers"), int) or isinstance(prev.get("followers"), bool)):
            m["rankDelta"], m["followersDelta"], m["isNew"] = None, None, True
            continue
        m["rankDelta"] = prev["rank"] - int(m["rank"])
        m["followersDelta"] = int(m["followers"]) - prev["followers"]
        m["isNew"] = False
    for t in teams:
        if prev_date is None:
            t["rankDelta"], t["followersDelta"], t["isNew"] = None, None, False
            t["tierRank"] = curr_team_tier_rank.get(tkey(t))
            t["tierRankDelta"] = None
            t["memberCompositionChanged"] = False
            t["membersAddedCount"], t["membersRemovedCount"], t["membersComparedCount"] = None, None, None
            continue
        key = tkey(t)
        prev = prev_teams.get(key) if key else None
        tr, ptr = curr_team_tier_rank.get(key), prev_team_tier_rank.get(key)
        t["tierRank"] = tr
        t["tierRankDelta"] = (ptr - tr) if (tr is not None and ptr is not None) else None
        if (not isinstance(prev, dict)
                or not isinstance(prev.get("rank"), int) or isinstance(prev.get("rank"), bool)
                or not isinstance(prev.get("followersSum"), int) or isinstance(prev.get("followersSum"), bool)):
            t["rankDelta"], t["followersDelta"], t["isNew"] = None, None, True
            t["memberCompositionChanged"] = False
            t["membersAddedCount"], t["membersRemovedCount"], t["membersComparedCount"] = None, None, None
            continue
        t["rankDelta"] = prev["rank"] - int(t["rank"])
        common = common_member_team_delta(_curr_team_map(t), prev.get("members"), prev_members)
        if common is not None:
            delta, added_n, removed_n, compared_n = common
            t["followersDelta"] = delta
            t["memberCompositionChanged"] = bool(added_n or removed_n)
            t["membersAddedCount"], t["membersRemovedCount"], t["membersComparedCount"] = added_n, removed_n, compared_n
        else:
            # members 목록이 없는 옛 스냅샷 — 예전 공식(followersSum 차이)으로 폴백. 구성 변경 여부는 알 수 없다.
            t["followersDelta"] = int(t["followersSum"]) - prev["followersSum"]
            t["memberCompositionChanged"] = False
            t["membersAddedCount"], t["membersRemovedCount"], t["membersComparedCount"] = None, None, None
        t["isNew"] = False
    return doc


def prev_follower_map(prev_doc) -> dict:
    """직전 data/idol_member_followers.json → {handle: followers}. 샘플 스냅샷은 비교 대상에서 뺀다."""
    if not isinstance(prev_doc, dict) or prev_doc.get("isSample"):
        return {}
    out = {}
    for m in prev_doc.get("members") or []:
        if not isinstance(m, dict):
            continue
        handle = str(m.get("handle") or "").lower().lstrip("@")
        val = parse_followers(m.get("followers"))
        if handle and val is not None:
            out[handle] = val
    return out


def build_document(profiles_doc: dict, team_social_doc: dict, results: list,
                   checked_at: str, now: datetime.datetime,
                   is_sample: bool = False, prev_doc=None,
                   quarantine_enabled: bool = True, prev_snapshot=None) -> tuple:
    """(document, stats). results: [{handle, followers, name?, team?, checkedAt?, status?}, ...]

    - 멤버 랭킹은 사람(handle) 단위로 중복을 정리한다 — 같은 멤버가 두 팀에 등록돼 두 결과가 와도 한 줄.
    - 그룹 합계는 그 멤버가 속한 **각 팀에 모두** 더한다(팀의 실제 멤버 합산).
    - 팔로워 수가 확인된 멤버만 더하고, countedMembers < memberCount 면 partial=true(일부 집계).
    - followers null(status: protected/suspended/not_found 포함)은 0 으로 바꾸지 않고 제외한다.
    - followers <= 0 은 랭킹·팀 합계에서 제외한다(excluded["zero_or_invalid"]).
    - 직전 스냅샷 대비 ±30% 또는 ±5,000명 급변은 자동 보류(quarantine)한다.
    """
    members_prof, by_handle, teams_prof = index_profiles(profiles_doc)
    social = (team_social_doc or {}).get("teams") if isinstance(team_social_doc, dict) else {}
    if not isinstance(social, dict):
        social = {}
    team_cat = {t["teamKey"]: t.get("category") for t in teams_prof}
    team_region = {t["teamKey"]: t.get("region", "unknown") for t in teams_prof}
    prev_map = prev_follower_map(prev_doc) if quarantine_enabled else {}
    if (quarantine_enabled and isinstance(prev_doc, dict) and not prev_doc.get("isSample")
            and isinstance(prev_snapshot, dict) and isinstance(prev_snapshot.get("members"), dict)):
        # 직전 확정 랭킹 스냅샷(지난주)에만 있는 핸들은 그 값과 비교한다 — 지난 갱신에서 급변 보류돼
        # 라이브 문서(members)에서 빠진 계정(예: ic_usagi サラ 262→366)이 다시 조용히 복귀하지 않게.
        for h, rec in prev_snapshot["members"].items():
            hh = str(h or "").lower().lstrip("@")
            if hh and hh not in prev_map and isinstance(rec, dict):
                v = parse_followers(rec.get("followers"))
                if v is not None:
                    prev_map[hh] = v

    # 결과 정리 — 유효한 숫자이면서 프로필에 맞는 멤버만 남긴다(지어내지 않는다).
    matched = []
    quarantined = []
    excluded = {}
    stats = {"raw": len(results or []), "invalid": 0, "unmatched": 0, "duplicates": 0,
             "matched": 0, "quarantined": 0, "excluded": excluded}
    for entry in results or []:
        if not isinstance(entry, dict):
            stats["invalid"] += 1
            continue
        status = str(entry.get("status") or "").strip().lower()
        followers = parse_followers(entry.get("followers"))
        if followers is None:
            stats["invalid"] += 1
            reason = status if status in EXCLUDED_STATUSES else "null"
            if reason == "null" and is_nonpositive_raw(entry.get("followers")):
                reason = "zero_or_invalid"
            excluded[reason] = excluded.get(reason, 0) + 1
            continue
        if status in EXCLUDED_STATUSES:
            stats["invalid"] += 1
            excluded[status] = excluded.get(status, 0) + 1
            continue
        if followers <= 0:
            # 0명(점거·비활성·수집 오류 의심)은 랭킹에도 팀 합계에도 올리지 않는다.
            stats["invalid"] += 1
            excluded["zero_or_invalid"] = excluded.get("zero_or_invalid", 0) + 1
            continue
        if entry.get("excludeFromRanking") is True:
            # NO SEED 등 — X 핸들·프로필 링크는 유지하되 랭킹·합계에서만 빼는 계정.
            stats["invalid"] += 1
            excluded["exclude_from_ranking"] = excluded.get("exclude_from_ranking", 0) + 1
            continue
        handle = norm_handle(entry.get("handle") or entry.get("xUrl") or entry.get("url") or "")
        member = match_result(entry, members_prof, by_handle)
        if member is None:
            stats["unmatched"] += 1
            continue
        if member.get("excludeFromRanking") is True:
            # K-POP(한글 팀명) 또는 excludeFromRanking 팀/멤버 — 숫자가 있어도 랭킹·합계에 넣지 않는다.
            stats["invalid"] += 1
            excluded["kpop_guard"] = excluded.get("kpop_guard", 0) + 1
            continue
        if not member["handle"]:
            # 팀·이름만으로 걸린 멤버 — 프로필에 확인된 X 링크가 없으면 결과의 handle 로 링크를 되살리지 않는다.
            stats["invalid"] += 1
            excluded["no_profile_x"] = excluded.get("no_profile_x", 0) + 1
            continue
        clean_handle = handle if is_handle(handle) else member["handle"]
        prev_val = prev_map.get(clean_handle)
        if quarantine_enabled and prev_val is not None and is_quarantine(followers, prev_val):
            stats["quarantined"] += 1
            # ranking.html 상단 뉴스 배너가 그대로 읽는 기록 — 이름·팀명·핸들·이전/새 팔로워·증감(명·%)·사유.
            quarantined.append({
                "handle": clean_handle,
                "name": member["name"],
                "nameKo": member.get("nameKo") or "",
                "team": member["team"],
                "teamKey": member["teamKey"],
                "previous": prev_val,
                "current": followers,
                "delta": followers - prev_val,
                "deltaPct": round((followers - prev_val) / float(prev_val or 1), 4),
                "reason": "sudden_change_guard",
                "reasonNote": "직전 대비 ±30% 또는 ±5,000명 초과 — 급변 자동 보류(랭킹 미반영)",
                "checkedAt": str(entry.get("checkedAt") or "").strip() or checked_at,
            })
            continue
        matched.append({
            "member": member,
            "handle": clean_handle,
            "followers": followers,
            "checkedAt": str(entry.get("checkedAt") or "").strip(),
            "key": member["handle"] or ("%s|%s" % (member["teamKey"], member["name"])),
        })

    # 멤버 랭킹 — 같은 사람(handle)은 한 줄로 중복 정리. checkedAt 이 가장 늦은 값(같으면 먼저 온 팀)을 남긴다.
    people = {}
    for rec in matched:
        prev = people.get(rec["key"])
        if prev is None:
            people[rec["key"]] = rec
        else:
            stats["duplicates"] += 1
            if rec["checkedAt"] > prev["checkedAt"]:
                people[rec["key"]] = rec
    rows = sorted(people.values(), key=lambda r: (-r["followers"], r["member"]["handle"], r["member"]["teamKey"], r["member"]["name"]))

    out_members = []
    for i, r in enumerate(rows, 1):
        m = r["member"]
        out_members.append({
            "rank": i,
            "name": m["name"],
            "nameKo": m["nameKo"],
            "team": m["team"],
            "teamKey": m["teamKey"],
            "category": team_cat.get(m["teamKey"]),
            "tier": tier_of(m["team"], m["teamKey"]),
            "region": team_region.get(m["teamKey"], "unknown"),
            "base": m.get("base", ""),
            "handle": r["handle"],
            "xUrl": ("https://x.com/" + r["handle"]) if r["handle"] else m["xUrl"],
            "followers": r["followers"],
            "photo": m["photo"],
            "checkedAt": r["checkedAt"] or checked_at,
        })
    stats["matched"] = len(out_members)

    # 그룹 합계 — 그 멤버가 속한 팀마다 더한다(두 팀 등록 멤버는 양쪽 팀 합계에 들어간다).
    team_buckets = {}
    for rec in matched:
        tk = rec["member"]["teamKey"]
        bucket = team_buckets.setdefault(tk, {})
        prev = bucket.get(rec["key"])
        if prev is None or rec["checkedAt"] > prev["checkedAt"]:
            bucket[rec["key"]] = rec

    out_teams = []
    for t in teams_prof:
        if t.get("excludeFromRanking") is True:
            continue  # K-POP·랭킹 제외 팀은 그룹 합계 랭킹에도 넣지 않는다(이중 방어).
        bucket = team_buckets.get(t["teamKey"])
        if not bucket:
            continue
        rows_t = list(bucket.values())
        soc = social.get(t["teamKey"]) if isinstance(social.get(t["teamKey"]), dict) else {}
        official_x = t["officialX"] or valid_x_url((soc or {}).get("x") or "")
        soc_followers = (soc or {}).get("xFollowers")
        counted = len(rows_t)
        out_teams.append({
            "name": t["name"],
            "teamKey": t["teamKey"],
            "photo": t["photo"],
            "category": t.get("category"),
            "tier": tier_of(t["name"], t["teamKey"]),
            "base": t.get("base", ""),
            "region": t.get("region", "unknown"),
            "followersSum": sum(r["followers"] for r in rows_t),
            "memberCount": t["memberCount"],
            "countedMembers": counted,
            "partial": counted < t["memberCount"],
            "officialX": official_x or None,
            "officialXFollowers": parse_followers(soc_followers) if soc_followers is not None else None,
            # 2026-12-30 #114941 — 이 팀 합계에 실제로 더해진 멤버 핸들(팔로워 많은 순).
            #   스냅샷(teams[tk].members)이 이 목록으로 저장돼 다음 갱신의 「공통 멤버 기준」 증감 계산에 쓴다.
            "memberHandles": [r["handle"] for r in sorted(rows_t, key=lambda r: (-r["followers"], r["handle"])) if r["handle"]],
        })
    out_teams.sort(key=lambda t: (-t["followersSum"], -t["countedMembers"], t["name"]))
    out_teams = [{"rank": i, "name": t["name"], "teamKey": t["teamKey"], "photo": t["photo"],
                  "category": t["category"], "tier": t["tier"], "base": t.get("base", ""),
                  "region": t.get("region", "unknown"), "followersSum": t["followersSum"],
                  "memberCount": t["memberCount"], "countedMembers": t["countedMembers"],
                  "partial": t["partial"], "officialX": t["officialX"],
                  "officialXFollowers": t["officialXFollowers"],
                  "memberHandles": t["memberHandles"]} for i, t in enumerate(out_teams, 1)]

    # 집계 시점 · 수집 커버리지(사실값만)
    latest = max((r["checkedAt"] for r in matched if r["checkedAt"]), default="")
    checked_date, checked_label = _checked_label(latest, checked_at)
    total_profiles = sum(len(t.get("memberProfiles") or []) for t in (profiles_doc or {}).get("teams") or [] if isinstance(t, dict))
    collected = len(matched)
    doc = {
        "schema": 1,
        "version": 1,
        "generatedAt": now.astimezone(JST).isoformat(timespec="seconds"),
        "checkedAt": checked_date,
        "checkedAtLatest": latest or None,
        "checkedAtLabel": checked_label,
        "isSample": bool(is_sample),
        "comparedTo": None,
        "prevSnapshot": None,
        "availableSnapshots": [],
        "note": SAMPLE_NOTE if is_sample else REAL_NOTE,
        "coverage": {
            "collected": collected,
            "uniqueMembers": len(out_members),
            "totalMembers": total_profiles,
            "ratio": round(collected / total_profiles, 4) if total_profiles else 0,
            "excluded": dict(excluded),
        },
        "counts": {
            "members": len(out_members),
            "teams": len(out_teams),
            "partialTeams": sum(1 for t in out_teams if t["partial"]),
            "fullTeams": sum(1 for t in out_teams if not t["partial"]),
            "collected": collected,
            "totalMembers": total_profiles,
            "quarantined": len(quarantined),
        },
        "quarantine": quarantined,
        "tierNote": TIER_NOTE,
        "regionNote": REGION_NOTE,
        "tierCounts": {
            "membersMajor": sum(1 for m in out_members if m["tier"] == "major"),
            "membersUnderground": sum(1 for m in out_members if m["tier"] != "major"),
            "teamsMajor": sum(1 for t in out_teams if t["tier"] == "major"),
            "teamsUnderground": sum(1 for t in out_teams if t["tier"] != "major"),
        },
        "members": out_members,
        "teams": out_teams,
    }
    apply_deltas(doc, prev_snapshot, prev_doc)
    # 🆔 teamId 복사(가산 필드 · 2027-01-02 Phase 1) — teams[].teamId · members[].teamId. teamKey 필드는 그대로.
    try:
        import team_ids as _team_ids
        _team_ids.stamp_followers_doc(doc, _team_ids.load(BASE))
    except Exception as exc:  # noqa: BLE001 — teamId 없이도 랭킹 문서는 만든다
        print("FOLLOWERS team_ids skipped %s" % type(exc).__name__)
    return doc, stats


def _sample_followers(handle: str, lo: int, hi: int) -> int:
    digest = hashlib.sha256(("oshiste-sample:" + handle.lower()).encode("utf-8")).hexdigest()
    span = max(1, hi - lo + 1)
    return lo + int(digest[:8], 16) % span


def build_sample_document(profiles_doc: dict, team_social_doc: dict,
                          checked_at: str, now: datetime.datetime) -> tuple:
    """UI 목업용 샘플 문서 — 실제 수집값이 아니다(isSample=true, note='샘플 데이터 — 수집 중')."""
    teams_by_name = {}
    for t in (profiles_doc or {}).get("teams") or []:
        if isinstance(t, dict) and t.get("name"):
            teams_by_name[str(t["name"])] = t
    results = []
    for team_name, take, lo, hi in SAMPLE_PLAN:
        t = teams_by_name.get(team_name)
        if not t:
            continue
        good = [m for m in (t.get("memberProfiles") or [])
                if m.get("name") and m.get("nameKo") and m.get("photo") and valid_x_url(m.get("xUrl") or "")]
        for m in good[:take]:
            handle = norm_handle(m.get("xUrl") or "")
            if not is_handle(handle):
                continue
            results.append({
                "handle": handle,
                "followers": _sample_followers(handle, lo, hi),
                "name": m["name"],
                "team": team_name,
                "checkedAt": checked_at,
            })
    return build_document(profiles_doc, team_social_doc, results, checked_at, now, is_sample=True)


# --------------------------------------------------------------------------- 출력

def promote_html(html_text: str, is_sample: bool) -> str:
    """샘플 동안 noindex,follow — 실제 데이터가 들어오면 index,follow 로 바꾼다."""
    if is_sample:
        return html_text
    return html_text.replace('<meta name="robots" content="noindex,follow">',
                             '<meta name="robots" content="index,follow">')


def write_if_changed(path: str, content: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            if fh.read() == content:
                return False
    except OSError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(content)
    os.replace(tmp, path)
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build data/idol_member_followers.json for ranking.html")
    ap.add_argument("--results", nargs="+", default=None,
                    help="oshiste-followers 디렉터리 · result_*.json · 파일 경로(여러 개 가능)")
    ap.add_argument("--profiles", default=PROFILES_PATH)
    ap.add_argument("--team-social", default=TEAM_SOCIAL_PATH)
    ap.add_argument("--out", default=OUT_PATH)
    ap.add_argument("--html", default=RANKING_HTML, help="robots 메타를 바꿀 ranking.html 경로")
    ap.add_argument("--checked-at", default=None, help="집계 시점 YYYY-MM-DD (기본: 오늘 JST)")
    ap.add_argument("--now", default=None, help="generatedAt 용 ISO 시각(테스트·재현용)")
    ap.add_argument("--sample", action="store_true", help="UI 목업용 샘플 데이터 생성(실제 수치 아님)")
    ap.add_argument("--no-quarantine", action="store_true",
                    help="직전 스냅샷 대비 ±30%%·±5,000명 급변 자동 보류를 끈다(명시적으로 확인한 경우만)")
    ap.add_argument("--snapshots-dir", default=None,
                    help="전주 대비 등락 스냅샷 폴더(기본: <out 폴더>/follower_snapshots)")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 요약만 출력")
    args = ap.parse_args(argv)

    snapshots_dir = args.snapshots_dir or os.path.join(os.path.dirname(os.path.abspath(args.out)), "follower_snapshots")

    now = datetime.datetime.fromisoformat(args.now) if args.now else datetime.datetime.now(JST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=JST)
    checked_at = args.checked_at or today_jst(now)

    profiles_doc = load_json(args.profiles) or {}
    team_social_doc = load_json(args.team_social) or {}
    if not profiles_doc.get("teams"):
        print("FOLLOWERS error: no teams in %s" % args.profiles, file=sys.stderr)
        return 2

    if args.sample:
        doc, stats = build_sample_document(profiles_doc, team_social_doc, checked_at, now)
    else:
        if not args.results:
            print("FOLLOWERS error: --results 가 필요하다(--sample 로 목업 데이터만 만들 수 있다).", file=sys.stderr)
            return 2
        results = collect_result_files(args.results)
        if not results:
            print("FOLLOWERS error: 결과 레코드가 0건이다 — 기존 데이터·페이지를 덮어쓰지 않는다.", file=sys.stderr)
            return 2
        prev_doc = load_json(args.out)
        # 1) 지금까지의 라이브 문서(비샘플)를 그 기준일 스냅샷으로 보관한다.
        if not args.dry_run:
            archive_snapshot(snapshots_dir, prev_doc)
        # 2) 오늘(checked_at)보다 이전 날짜의 가장 최근 스냅샷과 비교한다 — 없으면 comparedTo null.
        _prev_snap_date, prev_snapshot = find_prev_snapshot(snapshots_dir, checked_at)
        doc, stats = build_document(profiles_doc, team_social_doc, results, checked_at, now,
                                     is_sample=False, prev_doc=prev_doc,
                                     quarantine_enabled=not args.no_quarantine,
                                     prev_snapshot=prev_snapshot)
        if doc["counts"]["members"] == 0:
            print("FOLLOWERS error: 매칭된 멤버가 0명이다 — 기존 데이터·페이지를 덮어쓰지 않는다.", file=sys.stderr)
            return 3

    if not doc.get("isSample"):
        # 기간 탭(주/월/분기/반년/연도) — 실제 스냅샷 목록을 문서에 노출한다(이번 기준일 스냅샷은 아래에서 저장된다).
        snap_dates = list_snapshot_dates(snapshots_dir)
        snap_checked = str(doc.get("checkedAt") or "").strip()
        if SNAPSHOT_DATE_RE.match(snap_checked + ".json") and snap_checked not in snap_dates:
            snap_dates.append(snap_checked)
            snap_dates.sort()
        doc["availableSnapshots"] = snap_dates

    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    changed = False
    html_changed = False
    snapshot_changed = False
    if not args.dry_run:
        changed = write_if_changed(args.out, text)
        if not doc.get("isSample"):
            # 오늘 기준 스냅샷도 보관 — 다음 갱신 때 이 스냅샷과 비교한다.
            snap_date = str(doc.get("checkedAt") or "").strip()
            if SNAPSHOT_DATE_RE.match(snap_date + ".json"):
                snap_path = save_snapshot(snapshots_dir, snap_date, doc)
                snapshot_changed = bool(snap_path)
        if args.html and os.path.exists(args.html):
            try:
                with open(args.html, encoding="utf-8") as fh:
                    old_html = fh.read()
                new_html = promote_html(old_html, doc["isSample"])
                if new_html != old_html:
                    html_changed = write_if_changed(args.html, new_html)
            except OSError:
                pass
        # 🪶 멤버 랭킹 웹 사본 2종(2027-01-02 Phase 3) — 2출력. sync_idol_stay 도 매 동기화마다 다시 만들지만
        #    수동 실행 직후에도 ranking.js 가 읽는 idol_member_followers_web.json 이 같이 갱신되게 한다.
        try:
            import idol_member_web as _member_web
            # 웹 사본은 --out 이 가리키는 data/ 옆에 쓴다(테스트가 tmp 경로로 돌릴 때 저장소를 건드리지 않게).
            _mw = _member_web.write_all(os.path.dirname(os.path.dirname(os.path.abspath(args.out))))
            print("MEMBER_WEB written=%s" % (",".join(_mw) if _mw else "none"))
        except Exception as exc:  # noqa: BLE001 — 웹 사본 실패가 랭킹 본문 갱신을 막지 않는다
            print("MEMBER_WEB error %s" % type(exc).__name__)
    if not doc.get("isSample"):
        gaps = photo_gaps(doc)
        if gaps["unexpected"] or gaps["top"]:
            shown = ", ".join("#%s %s(%s)" % (m.get("rank"), m.get("name"), m.get("team"))
                             for m in gaps["empty"][:10])
            print("FOLLOWERS warning: 빈 사진 멤버 %d명 · 명시 예외 %d · 미등록 %d · TOP%d %d — %s" % (
                len(gaps["empty"]), len(gaps["empty"]) - len(gaps["unexpected"]),
                len(gaps["unexpected"]), PHOTO_TOP_REQUIRED, len(gaps["top"]), shown), file=sys.stderr)
    print("FOLLOWERS members=%d teams=%d partial=%d full=%d checkedAt=%s comparedTo=%s sample=%s changed=%s html_changed=%s raw=%d unmatched=%d invalid=%d dup=%d quarantined=%d"
          % (doc["counts"]["members"], doc["counts"]["teams"], doc["counts"]["partialTeams"],
             doc["counts"]["fullTeams"], doc["checkedAt"], doc.get("comparedTo") or "-",
             str(doc["isSample"]).lower(),
             "yes" if changed else "no", "yes" if html_changed else "no",
             stats["raw"], stats["unmatched"], stats["invalid"], stats["duplicates"],
             stats.get("quarantined", 0)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
